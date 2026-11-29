"""Ola map style + tile/sprite/glyph proxy, so the key never reaches the browser (PLAN §2). Owner: agent A."""
import json
import uuid

from fastapi import HTTPException

from .. import config
from . import base

OLA = "https://api.olamaps.io"
PREFIX = "/api/map/proxy"
STYLES = {"en": "default-dark-standard", "hi": "default-dark-standard-hi", "gu": "default-light-standard-gu"}
_cache: dict = {}


async def _fetch(path: str, params: dict):
    if not config.OLA_MAPS_KEY:
        raise HTTPException(503, "ola key not set")
    async with base.client(10.0) as c:
        r = await c.get(f"{OLA}/{path}", params={**params, "api_key": config.OLA_MAPS_KEY},
                        headers={"X-Request-Id": str(uuid.uuid4())})
    if r.status_code != 200:
        raise HTTPException(r.status_code, "ola tiles error")
    return r.content, r.headers.get("content-type", "application/octet-stream").split(";")[0]


def _rewrite(text: str, base_url: str = "") -> str:
    out = text.replace(OLA, base_url.rstrip("/") + PREFIX)
    return out.replace(config.OLA_MAPS_KEY, "") if config.OLA_MAPS_KEY else out


async def style(lang: str = "en", base_url: str = "") -> dict:
    """ola style json with every api.olamaps.io url pointed at our proxy.
    base_url makes the urls absolute (maplibre workers can't fetch relative tile urls)."""
    sid = STYLES.get(lang, STYLES["en"])
    if (sid, base_url) in _cache:
        return _cache[(sid, base_url)]
    st = json.loads((await _fetch(f"tiles/vector/v1/styles/{sid}/style.json", {}))[0])
    # inline the tilejson so tile urls get the same absolute base
    for src in st.get("sources", {}).values():
        if src.get("url", "").startswith(OLA):
            tj = json.loads((await _fetch(src.pop("url")[len(OLA) + 1:], {}))[0])
            src.update({k: tj[k] for k in ("tiles", "minzoom", "maxzoom", "bounds", "attribution") if k in tj})
    out = json.loads(_rewrite(json.dumps(st), base_url))
    _cache[(sid, base_url)] = out
    return out


async def proxy(path: str, params: dict):
    """forward to api.olamaps.io/<path> adding api_key; in-memory cache -> (body bytes, media_type)"""
    # only map assets, so the proxy can't be used to spend our key on other ola apis
    if not path.startswith("tiles/vector/v1/") or ".." in path:
        raise HTTPException(404, "not a map asset")
    params = {k: v for k, v in params.items() if k != "api_key"}
    key = (path, tuple(sorted(params.items())))
    if key in _cache:
        return _cache[key]
    body, media = await _fetch(path, params)
    if "json" in media:
        body = _rewrite(body.decode("utf-8")).encode("utf-8")
    if len(_cache) > 3000:  # shortcut: crude eviction (~100 MB worst case), fine for a demo box
        _cache.clear()
    _cache[key] = (body, media)
    return body, media
