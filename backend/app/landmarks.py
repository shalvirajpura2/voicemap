"""Landmark pick, side/position, bridges, corridor POIs (PLAN §5.4). Owner: agent A."""
import asyncio
import difflib
import json
import logging
import pathlib
import re

from . import geo, maps
from .maps.base import Place
from .schemas import Bridge, Landmark, Poi, Route, Step, StepText

log = logging.getLogger("landmarks")

# city bridge snapshots (tools/snapshot_bridges.py), used when live overpass is slow or down
SNAPSHOTS = [w for f in sorted((pathlib.Path(__file__).parent / "data").glob("bridges_*.json"))
             for w in json.loads(f.read_text(encoding="utf-8"))]


def snapshot_bridges(route: Route, pad: float = 0.003) -> list:
    lats, lons = [p[0] for p in route.geometry], [p[1] for p in route.geometry]
    s, n, w, e = min(lats) - pad, max(lats) + pad, min(lons) - pad, max(lons) + pad
    return [b for b in SNAPSHOTS if any(s <= a <= n and w <= o <= e for a, o in b["geometry"])]

RANK = {"fuel": 100, "place_of_worship": 90, "hospital": 85, "police": 80, "bank": 70, "school": 65,
        "college": 65, "cinema": 60, "bus_station": 60, "brand_shop": 55, "shop": 40, "hotel": 35}
KNOWN = set(RANK) | {"restaurant", "cafe", "atm", "toilets", "pharmacy"}  # skips street addresses etc.
STRONG = 60          # a candidate this good from overpass means we skip the paid ola call
OVERPASS_BUDGET_S = 4  # bridges have a city snapshot, landmarks fall back to ola
FLYOVER_RE = re.compile(r"flyover|over ?bridge|\bROB\b|bridge|ફ્લાયઓવર|फ्लाईओवर", re.I)
OLA_TYPES = {"fuel": "gas_station", "hospital": "hospital", "atm": "atm", "bank": "bank", "restaurant": "restaurant",
             "cafe": "cafe", "place_of_worship": "place_of_worship", "police": "police", "pharmacy": "pharmacy"}
CATS = {"petrol": "fuel", "petrol pump": "fuel", "petrol_pump": "fuel", "pump": "fuel", "gas_station": "fuel",
        "cng": "fuel", "toilet": "toilets", "washroom": "toilets", "temple": "place_of_worship",
        "mandir": "place_of_worship", "mosque": "place_of_worship", "food": "restaurant", "medical": "pharmacy"}


def _score(p: Place, m, step) -> float:
    d = geo.haversine(m, (p.lat, p.lon)) if p.lat is not None else (p.dist_m or 80)
    s = RANK.get(p.kind, 20) - d
    turn = next((x for x in ("left", "right") if x in (step.modifier or "")), None)
    if p.lat is not None and turn and geo.side_of(m, step.bearing_before, (p.lat, p.lon)) == turn \
            and geo.along(m, step.bearing_before, (p.lat, p.lon)) < 0:
        s += 15  # visible before the junction, on the side we turn to
    return s


def _dedupe(places):
    out = []
    for p in places:
        if not any(difflib.SequenceMatcher(None, p.name.lower(), q.name.lower()).ratio() >= 0.8
                   for q in out if p.name and q.name):
            out.append(p)
    return out


async def _ola_candidates(m, lang, step):
    # cost: 1 nearby + up to 2 details calls, only for turns overpass left weak
    found = await maps.nearby(m[0], m[1], 80, lang)
    found = [p for p in found if p.kind in KNOWN and (p.name or p.kind == "fuel")]
    found.sort(key=lambda p: -_score(p, m, step))
    top = await asyncio.gather(*(maps.details(p.place_id) for p in found[:2]), return_exceptions=True)
    return [Place(name=p.name, kind=p.kind, lat=d.lat, lon=d.lon, place_id=p.place_id)
            for p, d in zip(found, top) if not isinstance(d, Exception)]


def _landmark(p: Place, m, step) -> Landmark:
    a = geo.along(m, step.bearing_before, (p.lat, p.lon))
    return Landmark(name=p.name, kind=p.kind, lat=p.lat, lon=p.lon,
                    side=geo.side_of(m, step.bearing_before, (p.lat, p.lon)),
                    position="before" if a < -10 else "after" if a > 10 else "at",
                    dist_m=round(geo.haversine(m, (p.lat, p.lon)), 1))


async def pick_landmarks(route: Route, turn_idx, ov_pois, lang):
    async def one(k, si):
        step = route.steps[si]
        m = (step.lat, step.lon)
        cands = [p for p in ov_pois.get(k, []) if p.lat is not None]
        if not any(RANK.get(p.kind, 0) >= STRONG for p in cands):
            try:
                cands += await _ola_candidates(m, lang, step)
            except Exception as e:
                log.info("ola nearby skipped: %r", e)
        cands = _dedupe(sorted(cands, key=lambda p: -_score(p, m, step)))
        if cands:
            step.landmark = _landmark(cands[0], m, step)

    await asyncio.gather(*(one(k, si) for k, si in enumerate(turn_idx)))


def _ranges_overlap(a, b, slack=30):
    return a[0] - slack <= b[1] and b[0] - slack <= a[1]


def classify_bridges(route: Route, ways) -> list:
    g, cum = route.geometry, route.cum_m
    on, beside = [], []
    for w in ways:
        pts = w["geometry"]
        if len(pts) < 2:
            continue
        proj = [geo.project_to_polyline(p, g, cum) for p in pts]
        share = sum(1 for _, off, _ in proj if off <= 12) / len(proj)
        ats = [at for at, off, _ in proj if off <= 25]
        if share >= 0.6:
            rng = (min(ats), max(ats))
            if rng[1] - rng[0] >= 40:
                on.append([rng[0], rng[1], w.get("name", "")])
        elif ats and geo.haversine(pts[0], pts[-1]) >= 60:
            mid = proj[len(proj) // 2]
            seg = mid[2]
            rb = geo.bearing(g[seg], g[seg + 1]) if seg + 1 < len(g) else 0
            d = abs(geo.angle_diff(rb, geo.bearing(pts[0], pts[-1])))
            # either direction counts as parallel: a flyover way may be drawn against us
            if min(d, 180 - d) < 25 and min(o for _, o, _ in proj) <= 25:
                beside.append([min(at for at, _, _ in proj), max(at for at, _, _ in proj), w.get("name", "")])
    on = _merge(on)
    # the other carriageway of a flyover we're on is not a "stay below" flyover
    beside = [b for b in _merge(beside) if not any(_ranges_overlap(b, o) for o in on)]
    out = [Bridge(start_m=round(s, 1), end_m=round(e, 1), name=n, relation="on_route") for s, e, n in on]
    out += [Bridge(start_m=round(s, 1), end_m=round(e, 1), name=n, relation="beside_route") for s, e, n in beside]
    return sorted(out, key=lambda b: b.start_m)


def _merge(rs):
    rs = sorted(rs)
    out = []
    for r in rs:
        if out and r[0] <= out[-1][1] + 30:
            out[-1][1] = max(out[-1][1], r[1])
            out[-1][2] = out[-1][2] or r[2]
        else:
            out.append(list(r))
    return out


def text_flyovers(route: Route, hints) -> list:
    """bridges from provider step text ('continue onto shivranjani flyover') when osm has none there"""
    out = []
    for s, e, name in hints:
        if e - s >= 40 and not any(_ranges_overlap((s, e), (b.start_m, b.end_m)) for b in route.bridges):
            out.append(Bridge(start_m=s, end_m=e, name=name, relation="on_route"))
    return out


def apply_bridge_hints(route: Route) -> None:
    for b in route.bridges:
        hint = "up" if b.relation == "on_route" else "below"
        near = [s for s in route.steps if b.start_m - 300 <= s.at_m <= b.start_m and s.type != "arrive"]
        if near:
            if not near[-1].bridge_hint:
                near[-1].bridge_hint = hint
            continue
        at = max(0.0, b.start_m - 250)
        lat, lon, seg = geo.point_at(route.geometry, route.cum_m, at)
        br = geo.bearing(route.geometry[seg], route.geometry[seg + 1])
        txt = "Continue straight"
        route.steps.append(Step(i=0, at_m=round(at, 1), type="continue", modifier="straight", lat=lat, lon=lon,
                                bearing_before=br, bearing_after=br, bridge_hint=hint, fallback_text=txt,
                                text=StepText(prepare=txt, approach=txt)))
    route.steps.sort(key=lambda s: (s.at_m, s.type != "depart", s.type == "arrive"))
    for i, s in enumerate(route.steps):
        s.i = i


def corridor_pois(route: Route, places) -> list:
    out = []
    for p in places:
        at, off, seg = geo.project_to_polyline((p.lat, p.lon), route.geometry, route.cum_m)
        if off > 150:
            continue
        g = route.geometry
        b = geo.bearing(g[seg], g[seg + 1])
        out.append(Poi(name=p.name, kind=p.kind, lat=p.lat, lon=p.lon, at_m=round(at, 1), offset_m=round(off, 1),
                       side=geo.side_of(geo.point_at(g, route.cum_m, at)[:2], b, (p.lat, p.lon))))
    return sorted(out, key=lambda p: p.at_m)


def _corridor_line(geom):
    tol = 15
    line = geo.simplify(geom, tol)
    while len(line) > 250:  # keep the overpass query small on long routes
        tol *= 2
        line = geo.simplify(geom, tol)
    return line


async def enrich(route: Route, lang: str, flyover_hints=()) -> Route:
    """Fill Step.landmark, Step.bridge_hint, Route.bridges. Never fails the route: on error add a warning."""
    turn_idx = [i for i, s in enumerate(route.steps) if s.type not in ("depart", "arrive")][:60]
    mpts = [(route.steps[i].lat, route.steps[i].lon) for i in turn_idx]
    # cost: overpass first (free), ola nearby only where overpass found nothing strong
    task = asyncio.ensure_future(maps.overpass(mpts, _corridor_line(route.geometry), True))
    task.add_done_callback(lambda t: t.cancelled() or t.exception())
    try:
        # not cancelled on timeout: a late answer still lands in the cache for the next reroute
        done, _ = await asyncio.wait({task}, timeout=OVERPASS_BUDGET_S)
        if not done:
            raise TimeoutError(f"overpass over {OVERPASS_BUDGET_S}s")
        ov = task.result()
    except Exception as e:
        log.warning("overpass unavailable: %r", e)
        route.warnings.append("landmarks_unavailable")
        ov = {"pois": {}, "corridor": [], "bridges": snapshot_bridges(route)}
    try:
        await pick_landmarks(route, turn_idx, ov["pois"], lang)
        route.bridges = classify_bridges(route, ov["bridges"])
        route.bridges = sorted(route.bridges + text_flyovers(route, flyover_hints), key=lambda b: b.start_m)
        route.pois = corridor_pois(route, ov["corridor"])
        apply_bridge_hints(route)
    except Exception as e:
        log.exception("enrich failed")
        route.warnings.append(f"enrich_failed: {type(e).__name__}")
    return route


def _cat(category):
    c = (category or "").strip().lower()
    return CATS.get(c, c) or None


async def around(route: Route, at_m: float, category, lang: str) -> list:
    """Corridor POIs ahead for whats_around (lazy, cached). -> [Poi]"""
    kind = _cat(category)
    hi = at_m + 1500
    out = [p for p in route.pois if at_m - 100 <= p.at_m <= hi and (not kind or p.kind == kind)]
    if kind and kind not in OLA_TYPES:
        return out
    for ahead in (250, 1000):
        a = min(at_m + ahead, route.cum_m[-1])
        lat, lon, _ = geo.point_at(route.geometry, route.cum_m, a)
        try:
            found = await maps.nearby(round(lat, 4), round(lon, 4), 400, lang, OLA_TYPES.get(kind))
        except Exception:
            if not out:
                raise  # dialog handles it; partial results beat an error
            break
        for p in found:
            if not p.name or any(difflib.SequenceMatcher(None, p.name.lower(), q.name.lower()).ratio() >= 0.8
                                 for q in out):
                continue
            # no coords from ola nearby; distance from the sample point is close enough to speak
            out.append(Poi(name=p.name, kind=p.kind, at_m=round(a, 1), offset_m=float(p.dist_m or 0)))
    return sorted(out, key=lambda p: p.at_m + p.offset_m)
