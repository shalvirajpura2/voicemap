"""Record real API responses for a demo route into backend/tests/fixtures/ (PLAN.md §10). Owner: agent A.

Usage: python tools/record_fixture.py <name> <origin lat,lon> <dest lat,lon>
Records: ola + osrm route, overpass (pois + bridges) for the route, so tests and the simulator run offline.
Writes route_<name>.json: {origin, dest, runs: {ola: {key: body}, osm: {key: body}}}. api_key is never stored.
"""
import asyncio
import json
import pathlib
import sys

import httpx

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import config, landmarks, routing  # noqa: E402
from app.maps import base, osm  # noqa: E402
from app.schemas import RouteReq  # noqa: E402
from tests.replay import key  # noqa: E402

OUT = ROOT / "backend" / "tests" / "fixtures"


def shrink(k, body):
    # keep only what the parsers read, so fixtures stay small
    if "nearbysearch" in k:
        body["predictions"] = [{"structured_formatting": {"main_text": (p.get("structured_formatting") or {})
                                                          .get("main_text", "")},
                                **{f: p.get(f) for f in ("types", "distance_meters", "place_id", "description")}}
                               for p in body.get("predictions", [])]
    elif "details" in k:
        r = body["result"]
        body = {"result": {f: r.get(f) for f in ("name", "types", "geometry", "formatted_address")}}
    elif k == "overpass":
        body = {"elements": body.get("elements", [])}
    return body


class Recorder(httpx.AsyncBaseTransport):
    def __init__(self):
        self.real = httpx.AsyncHTTPTransport()
        self.seen = {}

    async def handle_async_request(self, request):
        resp = await self.real.handle_async_request(request)
        content = await resp.aread()  # already decoded
        if resp.status_code == 200 and "json" in resp.headers.get("content-type", ""):
            k = key(request)
            self.seen[k] = shrink(k, json.loads(content))
        headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-encoding", "content-length")}
        return httpx.Response(resp.status_code, headers=headers, content=content)


async def run(provider, origin, dest):
    config.MAPS = provider
    landmarks.OVERPASS_BUDGET_S = osm.OVERPASS_TIMEOUT_S = 90
    rec = Recorder()
    base.TRANSPORT = rec
    req = RouteReq(origin={"lat": origin[0], "lon": origin[1]},
                   destination={"name": "dest", "lat": dest[0], "lon": dest[1]})
    r = await routing.build_route(req)
    print(provider, r.provider, f"{r.distance_m:.0f} m", "warnings:", r.warnings)
    for b in r.bridges:
        print("  bridge", b.relation, b.name, b.start_m, b.end_m)
    for s in r.steps:
        lm = s.landmark and f"{s.landmark.name} ({s.landmark.kind}, {s.landmark.side}, {s.landmark.position})"
        print(f"  {s.i} {s.at_m:.0f} {s.type} {s.modifier or ''} {s.bridge_hint or ''} | {s.road_name} | {lm or ''}")
    if r.provider != provider or "landmarks_unavailable" in r.warnings:
        raise SystemExit(f"{provider}: incomplete recording, try again")
    return rec.seen


async def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    name, o, d = sys.argv[1], sys.argv[2], sys.argv[3]
    origin, dest = [tuple(map(float, x.split(","))) for x in (o, d)]
    runs = {p: await run(p, origin, dest) for p in ("ola", "osm")}
    blob = json.dumps({"origin": origin, "dest": dest, "runs": runs}, ensure_ascii=False, separators=(",", ":"))
    assert not config.OLA_MAPS_KEY or config.OLA_MAPS_KEY not in blob
    (OUT / f"route_{name}.json").write_text(blob, encoding="utf-8")
    print("wrote", OUT / f"route_{name}.json", len(blob) // 1024, "KB")


if __name__ == "__main__":
    asyncio.run(main())
