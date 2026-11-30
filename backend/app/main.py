"""fastapi app: api routes + the static frontend."""
import asyncio
import time

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, dialog, geo, instructions, routing, store
from .maps import tiles
from .providers import stt, tts
from .schemas import (GeocodeReq, GeocodeResp, Health, Route, RouteReq, RouteTextResp, StepText, SttResp,
                      TtsReq, TurnReq, TurnResp, WhereReq, WhereResp)

app = FastAPI(title="VoiceMap")


@app.middleware("http")
async def _revalidate_frontend(request: Request, call_next):
    resp = await call_next(request)
    # without this browsers guess a cache time and keep running old js after an update
    if not request.url.path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-cache")
    return resp

# requests per minute, per person and for everyone together. these are the calls that spend
# our sarvam / gemini / ola quota, so one tab (or a bot) can't burn it for everybody
LIMITS = {  # path prefix: (per ip, all ips)
    "/api/stt": (30, 600), "/api/tts": (60, 1200), "/api/turn": (30, 600),
    "/api/route": (10, 200), "/api/geocode": (30, 600), "/api/where": (20, 400),
    "/api/map/style.json": (10, 200), "/api/map/proxy": (600, 20000),
}
_hits: dict = {}


def _allow(rules, now) -> bool:
    for key, limit in rules:
        q = _hits.setdefault(key, [])
        q[:] = [t for t in q if now - t < 60]
        if len(q) >= limit:
            return False
    for key, _ in rules:  # only count requests that actually go through
        _hits[key].append(now)
    return True


@app.middleware("http")
async def _rate_limit(request: Request, call_next):
    path = request.url.path
    rule = next(((p, lim) for p, lim in LIMITS.items() if path.startswith(p)), None)
    if rule:
        prefix, (per_ip, total) = rule
        # behind the hosting proxy the real client is the first forwarded address.
        # shortcut: x-forwarded-for can be faked to dodge the per-ip limit; the all-ips cap still holds
        ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or getattr(request.client, "host", "?")
        now = time.monotonic()
        if len(_hits) > 50000:
            _hits.clear()  # shortcut: crude memory cap, fine for one small instance
        if not _allow([((prefix, ip), per_ip), ((prefix, "*"), total)], now):
            return JSONResponse({"error": "slow down", "retry_after_s": 60}, status_code=429,
                                headers={"Retry-After": "60"})
    return await call_next(request)


OPENFREEMAP_STYLE = "https://tiles.openfreemap.org/styles/dark"


@app.exception_handler(NotImplementedError)
async def _not_implemented(_req: Request, exc: NotImplementedError):
    return JSONResponse({"error": "not implemented", "where": str(exc)}, status_code=501)


class KeyNotSet(Exception):
    pass


@app.exception_handler(KeyNotSet)
async def _key_not_set(_req: Request, exc: KeyNotSet):
    return JSONResponse({"error": "key not set", "provider": str(exc)}, status_code=503)


@app.get("/api/health", response_model=Health)
def health():
    return Health(
        stt=config.STT, tts=config.TTS, llm=config.LLM, maps=config.MAPS,
        map_style_url="/api/map/style.json" if config.MAPS == "ola" else OPENFREEMAP_STYLE,
        langs=config.LANGS, default_city=config.DEFAULT_CITY, missing_keys=config.MISSING_KEYS,
        umami_id=config.UMAMI_WEBSITE_ID or None,
    )


@app.post("/api/geocode", response_model=GeocodeResp)
async def geocode(req: GeocodeReq):
    return GeocodeResp(candidates=await routing.geocode(req.query, req.near, req.lang))


@app.post("/api/route", response_model=Route, response_model_by_alias=True)
async def route(req: RouteReq):
    r = await _from_warm(req) or await routing.build_route(req)
    store.put(r)
    store.name_destination(r.route_id, req.destination.name)
    return r


@app.get("/api/route/{route_id}/text", response_model=RouteTextResp)
async def route_text(route_id: str, lang: str = "en"):
    r = store.get(route_id)
    if not r:
        raise HTTPException(404, "route not found")
    return RouteTextResp(steps=await instructions.rephrase(r, lang))


@app.post("/api/where", response_model=WhereResp)
async def where(req: WhereReq):
    return WhereResp(text=await routing.where(req.lat, req.lon, req.lang))


@app.post("/api/stt", response_model=SttResp)
async def speech_to_text(audio: UploadFile = File(...), lang_hint: str = Form("en")):
    if config.STT == "browser":
        raise KeyNotSet("stt")
    try:
        text, lang = await stt.transcribe(await audio.read(), lang_hint)
    except Exception as e:
        # 502 = this one failed, try again later (503 means no key at all)
        raise HTTPException(502, f"stt failed: {type(e).__name__}")
    return SttResp(text=text, lang=lang, provider=config.STT)


@app.post("/api/tts")
async def text_to_speech(req: TtsReq):
    if config.TTS == "browser":
        raise KeyNotSet("tts")
    try:
        audio = await tts.synthesize(req.text, req.lang)
    except Exception as e:
        raise HTTPException(502, f"tts failed: {type(e).__name__}")
    return Response(audio, media_type="audio/wav")


# while the user says "haan", the offered route is already being built
_warm: dict = {}  # (dest lat, dest lon) -> (RouteReq, task)


def _key(c) -> tuple:
    return (round(c.lat, 4), round(c.lon, 4))


async def _from_warm(req: RouteReq):
    req0, task = _warm.pop(_key(req.destination), (None, None))
    if not task or req.mode == "foot" or req0.mode == "foot":
        return None
    if geo.haversine((req.origin.lat, req.origin.lon), (req0.origin.lat, req0.origin.lon)) > 300:
        return None
    try:
        r = await task
    except Exception:
        return None
    r.mode = req.mode
    if req.lang != req0.lang:
        by_i = {s.i: s for s in r.steps}
        for x in await instructions.rephrase(r, req.lang):
            by_i[x["i"]].text = StepText(**x["text"])
    return r


@app.post("/api/turn", response_model=TurnResp, response_model_by_alias=True)
async def turn(req: TurnReq):
    resp = await dialog.handle(req)
    offered = next((a.candidates for a in resp.actions if getattr(a, "type", "") == "set_candidates"), None)
    if offered and req.position:
        lang = resp.reply.lang if resp.reply else req.settings_lang
        _warm.clear()  # only the latest offer matters
        for c in offered[:2]:
            w = RouteReq(origin=req.position, destination=c, lang=lang)
            _warm[_key(c)] = (w, asyncio.create_task(routing.build_route(w)))
    return resp


@app.get("/api/map/style.json")
async def map_style(request: Request, lang: str = "en"):
    return JSONResponse(await tiles.style(lang, str(request.base_url).rstrip("/")))


@app.get("/api/map/proxy/{path:path}")
async def map_proxy(path: str, request: Request):
    body, media_type = await tiles.proxy(path, dict(request.query_params))
    return Response(body, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})


app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
