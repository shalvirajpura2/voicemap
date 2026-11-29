"""Ola Maps client (PLAN §5.2, probed facts). Owner: agent A.
Every call: query api_key + header X-Request-Id: uuid4. Raise on any error so maps/__init__ falls back to OSM."""
import re
import uuid

from .. import config
from . import base, polyline
from .base import Place, RawRoute, RawStep

BASE = "https://api.olamaps.io"
MODES = {"car": "driving", "two_wheeler": "driving", "foot": "walking"}


async def _call(method, path, params, timeout=3.0):
    if not config.OLA_MAPS_KEY:
        raise RuntimeError("ola key not set")
    async with base.client(timeout) as c:
        r = await c.request(method, BASE + path, params={**params, "api_key": config.OLA_MAPS_KEY},
                            headers={"X-Request-Id": str(uuid.uuid4())})
        r.raise_for_status()
        return r.json()


def _ll(p):
    return f"{p[0]},{p[1]}"


def _road(text):
    m = re.search(r"\b(?:onto|on) (.+?)$", text or "")
    return m.group(1) if m and not m.group(1).lower().startswith(("the ", "your ")) else ""


async def route(origin, dest, mode: str, lang: str, heading=None) -> RawRoute:
    # ola has no heading/bearings param, so a reroute may suggest a u-turn
    d = await _call("POST", "/routing/v1/directions",
                    {"origin": _ll(origin), "destination": _ll(dest), "mode": MODES.get(mode, "driving"),
                     "language": lang, "steps": "true", "overview": "full"}, timeout=6.0)
    r = d["routes"][0]
    steps = []
    for leg in r["legs"]:
        for s in leg["steps"]:
            loc = s["start_location"]
            steps.append(RawStep(lat=loc["lat"], lon=loc["lng"], maneuver=s.get("maneuver", ""),
                                 bearing_before=float(s.get("bearing_before", 0)),
                                 bearing_after=float(s.get("bearing_after", 0)),
                                 distance_m=float(s.get("distance", 0)),
                                 road_name=_road(s.get("instructions")) if lang == "en" else "",
                                 instructions=s.get("instructions", "")))
    geom = polyline.decode(r["overview_polyline"])
    if len(geom) < 2:
        raise ValueError("ola route without geometry")
    return RawRoute("ola", geom, float(sum(l["distance"] for l in r["legs"])),
                    float(sum(l["duration"] for l in r["legs"])), steps)


async def search(query: str, near, lang: str) -> list:
    """autocomplete first, then text search -> [Place]"""
    loc = {"location": _ll(near)} if near else {}
    d = await _call("GET", "/places/v1/autocomplete", {"input": query, "language": lang, **loc})
    out = [Place(name=p.get("structured_formatting", {}).get("main_text") or p["description"],
                 kind=base.kind_of(p.get("types")), lat=p["geometry"]["location"]["lat"],
                 lon=p["geometry"]["location"]["lng"], dist_m=p.get("distance_meters"),
                 place_id=p.get("place_id", ""), address=p.get("description", ""))
           for p in d.get("predictions", []) if p.get("geometry")]
    if out:
        return out
    d = await _call("GET", "/places/v1/textsearch", {"input": query, "radius": 30000, **loc})
    return [Place(name=p["name"], kind=base.kind_of(p.get("types")), lat=p["geometry"]["location"]["lat"],
                  lon=p["geometry"]["location"]["lng"], place_id=p.get("place_id", ""),
                  address=p.get("formatted_address", ""))
            for p in d.get("predictions", []) if p.get("geometry")]


async def nearby(lat: float, lon: float, radius: int, lang: str, types=None) -> list:
    """-> [Place] without coordinates; see details()"""
    params = {"layers": "venue", "location": f"{lat},{lon}", "radius": radius, "limit": 10}
    if types:
        params["types"] = types
    d = await _call("GET", "/places/v1/nearbysearch", params)
    return [Place(name=p.get("structured_formatting", {}).get("main_text") or p.get("description", ""),
                  kind=base.kind_of(p.get("types")), dist_m=p.get("distance_meters"),
                  place_id=p.get("place_id", ""), address=p.get("description", ""))
            for p in d.get("predictions", [])]


async def details(place_id: str) -> Place:
    r = (await _call("GET", "/places/v1/details", {"place_id": place_id}))["result"]
    loc = r["geometry"]["location"]
    return Place(name=r.get("name", ""), kind=base.kind_of(r.get("types")), lat=loc["lat"], lon=loc["lng"],
                 place_id=place_id, address=r.get("formatted_address", ""))


async def reverse(lat: float, lon: float, lang: str) -> str:
    d = await _call("GET", "/places/v1/reverse-geocode", {"latlng": f"{lat},{lon}", "language": lang})
    r = d["results"][0]
    parts = [p.strip() for p in r.get("formatted_address", "").split(",")]
    # address ends "..., locality, city, state"; keep the place and its locality
    loc = parts[-3] if len(parts) >= 4 else ""
    return ", ".join(dict.fromkeys(x for x in (r.get("name", ""), loc) if x))
