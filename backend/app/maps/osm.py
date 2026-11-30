"""osm fallback: OSRM, Photon/Nominatim, Overpass, Nominatim reverse.
All calls send User-Agent config.USER_AGENT."""
import asyncio
import time

from .. import config, geo
from . import base
from .base import Place, RawRoute, RawStep

OVERPASS_MIRRORS = ["https://overpass.kumi.systems/api/interpreter",
                    "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
OVERPASS_TIMEOUT_S = 12.0
POI_RE = "^(fuel|place_of_worship|hospital|bank|school|college|police|bus_station|cinema)$"
CORRIDOR_KINDS = ("fuel", "hospital", "atm", "bank", "toilets", "restaurant", "cafe")
CORRIDOR_RE = f"^({'|'.join(CORRIDOR_KINDS)})$"


async def route(origin, dest, mode: str, lang: str, heading=None) -> RawRoute:
    prof = "foot" if mode == "foot" else "car"
    url = (f"{config.OSRM_URL}/routed-{prof}/route/v1/driving/"
           f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}")
    params = {"overview": "full", "geometries": "geojson", "steps": "true"}
    if heading is not None:
        params["bearings"] = f"{round(heading) % 360},45;"
    async with base.client(8.0) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        d = r.json()
    if d.get("code") != "Ok" or not d.get("routes"):
        raise ValueError(f"osrm: {d.get('code')}")
    rt = d["routes"][0]
    steps = []
    for leg in rt["legs"]:
        for s in leg["steps"]:
            m = s["maneuver"]
            mv = "-".join(x for x in (m["type"], m.get("modifier")) if x).replace(" ", "-")
            steps.append(RawStep(lat=m["location"][1], lon=m["location"][0], maneuver=mv,
                                 bearing_before=float(m.get("bearing_before", 0)),
                                 bearing_after=float(m.get("bearing_after", 0)),
                                 distance_m=float(s.get("distance", 0)), road_name=s.get("name", ""),
                                 road_ref=s.get("ref", ""), exit=m.get("exit")))
    geom = [(lat, lon) for lon, lat in rt["geometry"]["coordinates"]]
    return RawRoute("osm", geom, float(rt["distance"]), float(rt["duration"]), steps)


_last_nominatim = 0.0
_nom_lock = asyncio.Lock()


async def _nominatim(path, params):
    # nominatim policy: max 1 request per second
    global _last_nominatim
    async with _nom_lock:
        wait = 1.0 - (time.monotonic() - _last_nominatim)
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            async with base.client(5.0) as c:
                r = await c.get(config.NOMINATIM_URL + path, params={**params, "format": "jsonv2"})
                r.raise_for_status()
                return r.json()
        finally:
            _last_nominatim = time.monotonic()


async def search(query: str, near, lang: str) -> list:
    params = {"q": query, "limit": 6}
    if near:
        params.update(lat=near[0], lon=near[1])
    try:
        async with base.client(4.0) as c:
            r = await c.get(config.PHOTON_URL + "/api", params=params)
            r.raise_for_status()
            feats = [f for f in r.json().get("features", []) if f["properties"].get("countrycode") == "IN"]
    except Exception:
        feats = []
    out = []
    for f in feats:
        p = f["properties"]
        addr = ", ".join(dict.fromkeys(x for x in (p.get("street"), p.get("district"), p.get("city"),
                                                   p.get("state")) if x))
        out.append(Place(name=p.get("name") or addr, kind=base.kind_of([p.get("osm_value")]),
                         lat=f["geometry"]["coordinates"][1], lon=f["geometry"]["coordinates"][0], address=addr))
    if out:
        return out
    q = {"q": query, "countrycodes": "in", "limit": 5, "accept-language": lang}
    d = []
    if near:
        # nominatim has no soft bias, so look within ~50 km first
        box = f"{near[1] - .5},{near[0] + .5},{near[1] + .5},{near[0] - .5}"
        d = await _nominatim("/search", {**q, "viewbox": box, "bounded": 1})
    d = d or await _nominatim("/search", q)
    return [Place(name=x.get("name") or x["display_name"].split(",")[0], kind=base.kind_of([x.get("type")]),
                  lat=float(x["lat"]), lon=float(x["lon"]), address=x.get("display_name", ""))
            for x in d]


def _poi_place(el):
    t = el.get("tags", {})
    c = el.get("center") or el
    if "lat" not in c:
        return None
    if "amenity" in t:
        kind = base.kind_of([t["amenity"]])
    elif "shop" in t:
        kind = "brand_shop" if t.get("brand") else "shop"
    elif "tourism" in t:
        kind = "hotel" if t["tourism"] == "hotel" else t["tourism"]
    else:
        return None
    name = t.get("name:en") or t.get("name") or t.get("brand") or ""
    if not name and kind != "fuel":
        return None
    return Place(name=name, kind=kind, lat=c["lat"], lon=c["lon"], place_id=f"osm:{el['type']}/{el['id']}")


def _query(maneuvers, corridor, want_pois):
    line = ",".join(f"{lat:.6f},{lon:.6f}" for lat, lon in corridor)
    q = ["[out:json][timeout:15];", "("]
    if want_pois:
        for lat, lon in maneuvers[:60]:
            a = f"around:70,{lat:.6f},{lon:.6f}"
            q += [f'nwr({a})[amenity~"{POI_RE}"];', f"nwr({a})[shop][name];",
                  f'nwr({a})[tourism~"^(hotel|attraction)$"][name];']
        q.append(f'nwr(around:150,{line})[amenity~"{CORRIDOR_RE}"];')
    q += [")->.p;", f"way(around:25,{line})[highway][bridge=yes]->.b;", ".p out center tags;", ".b out geom tags;"]
    return "\n".join(q)


async def overpass(maneuvers: list, corridor: list, want_pois: bool) -> dict:
    """-> {"pois": {maneuver_index: [Place]}, "corridor": [Place], "bridges": [{name, geometry}]}"""
    q = _query(maneuvers, corridor, want_pois)

    async def one(url):
        async with base.client(OVERPASS_TIMEOUT_S) as c:
            r = await c.post(url, data={"data": q})
            r.raise_for_status()
            d = r.json()
            if "runtime error" in d.get("remark", ""):
                raise RuntimeError(d["remark"][:120])
            return d

    # public mirrors are slow and flaky, so race them and keep the first good answer
    tasks = [asyncio.ensure_future(one(u)) for u in [config.OVERPASS_URL] + OVERPASS_MIRRORS]
    err = None
    try:
        for fut in asyncio.as_completed(tasks):
            try:
                data = await fut
                break
            except Exception as e:
                err = e
        else:
            raise RuntimeError(f"overpass failed: {err!r}")
    finally:
        for t in tasks:
            t.cancel()
    return parse_overpass(data, maneuvers)


def parse_overpass(data, maneuvers):
    pois, corridor, bridges = {}, [], []
    for el in data.get("elements", []):
        t = el.get("tags", {})
        if el["type"] == "way" and t.get("bridge") == "yes" and "geometry" in el:
            bridges.append({"id": el["id"], "name": t.get("name", ""), "highway": t.get("highway", ""),
                            "geometry": [(g["lat"], g["lon"]) for g in el["geometry"]]})
            continue
        p = _poi_place(el)
        if not p:
            continue
        for k, m in enumerate(maneuvers):
            if geo.haversine(m, (p.lat, p.lon)) <= 80:
                pois.setdefault(k, []).append(p)
        if p.kind in CORRIDOR_KINDS:
            corridor.append(p)
    return {"pois": pois, "corridor": corridor, "bridges": bridges}


async def reverse(lat: float, lon: float, lang: str) -> str:
    d = await _nominatim("/reverse", {"lat": lat, "lon": lon, "zoom": 17, "accept-language": lang})
    a = d.get("address", {})
    road = a.get("road") or a.get("pedestrian") or d.get("name", "")
    area = a.get("suburb") or a.get("neighbourhood") or a.get("city_district") or a.get("city", "")
    return ", ".join(dict.fromkeys(x for x in (road, area) if x))
