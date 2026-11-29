"""offline replay of recorded api responses (tools/record_fixture.py writes them)."""
import json
import pathlib

import httpx

FIX = pathlib.Path(__file__).parent / "fixtures"


def key(req: httpx.Request) -> str:
    """stable lookup key without the api key"""
    if "overpass" in req.url.host or "overpass" in req.url.path:
        return "overpass"
    q = sorted((k, v) for k, v in req.url.params.multi_items() if k != "api_key")
    return f"{req.method} {req.url.host}{req.url.path}?" + "&".join(f"{k}={v}" for k, v in q)


def transport(responses: dict, seen: list = None):
    def handle(req):
        if seen is not None:
            seen.append(req)
        k = key(req)
        if k in responses:
            return httpx.Response(200, json=responses[k])
        return httpx.Response(404, json={"error": "not recorded", "key": k})
    return httpx.MockTransport(handle)


def route_fixture(name):
    return json.loads((FIX / f"route_{name}.json").read_text(encoding="utf-8"))
