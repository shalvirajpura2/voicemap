"""FastAPI app: API routes + static frontend. Lead-owned wiring; logic lives in the modules."""
import asyncio

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, dialog, instructions, routing, store
from .maps import tiles
from .providers import stt, tts
from .schemas import (GeocodeReq, GeocodeResp, Health, Route, RouteReq, RouteTextResp, SttResp,
                      TtsReq, TurnReq, TurnResp, WhereReq, WhereResp)

app = FastAPI(title="VoiceMap")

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
    )


@app.post("/api/geocode", response_model=GeocodeResp)
async def geocode(req: GeocodeReq):
    return GeocodeResp(candidates=await routing.geocode(req.query, req.near, req.lang))


@app.post("/api/route", response_model=Route, response_model_by_alias=True)
async def route(req: RouteReq):
    r = await routing.build_route(req)
    store.put(r)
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


_warming: set = set()


async def _warm(req: RouteReq):
    try:
        await routing.build_route(req)
    except Exception:
        pass
    finally:
        _warming.discard(asyncio.current_task())


@app.post("/api/turn", response_model=TurnResp, response_model_by_alias=True)
async def turn(req: TurnReq):
    resp = await dialog.handle(req)
    # while the user says "haan", build the offered route so overpass is cached by confirm time
    offered = next((a.candidates for a in resp.actions if getattr(a, "type", "") == "set_candidates"), None)
    if offered and req.position:
        warm = RouteReq(origin=req.position, destination=offered[0], lang=req.settings_lang)
        _warming.add(asyncio.create_task(_warm(warm)))
    return resp


@app.get("/api/map/style.json")
async def map_style(request: Request, lang: str = "en"):
    return JSONResponse(await tiles.style(lang, str(request.base_url).rstrip("/")))


@app.get("/api/map/proxy/{path:path}")
async def map_proxy(path: str, request: Request):
    body, media_type = await tiles.proxy(path, dict(request.query_params))
    return Response(body, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})


app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
