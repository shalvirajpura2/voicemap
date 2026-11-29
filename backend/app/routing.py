"""Provider-neutral route building (PLAN §5.3) + geocode/where facades over maps/. Owner: agent A."""
import difflib
import uuid

from . import geo, instructions, landmarks, maps
from .schemas import Candidate, Route, RouteReq, Step, StepText

MODS = ["sharp-left", "sharp-right", "slight-left", "slight-right", "uturn", "left", "right", "straight"]
TYPES = {"depart": "depart", "arrive": "arrive", "turn": "turn", "end-of-road": "turn",
         "u-turn": "uturn", "uturn": "uturn", "continue": "continue", "new-name": "continue", "": "continue",
         "notification": "continue", "use-lane": "continue", "straight": "continue",
         "fork": "fork", "keep": "fork", "ramp": "ramp", "on-ramp": "ramp", "off-ramp": "ramp",
         "merge": "merge", "roundabout": "roundabout", "rotary": "roundabout", "roundabout-turn": "roundabout",
         "exit-roundabout": "roundabout", "exit-rotary": "roundabout"}


def map_maneuver(m: str):
    """'turn-slight-left' (ola) / 'end-of-road-right' (osrm) -> (type, modifier)"""
    s = (m or "").lower().replace("_", "-").replace(" ", "-")
    head, mod = s, None
    for x in MODS:
        if s == x or s.endswith("-" + x):
            head, mod = s[: -len(x)].rstrip("-"), x
            break
    typ = TYPES.get(head, "continue")
    if mod == "uturn":
        typ, mod = "uturn", None
    if typ == "uturn":
        mod = None
    if typ == "turn" and mod == "straight":
        typ = "continue"
    return typ, mod.replace("-", " ") if mod else None


def _fallback(typ, mod, road, exit_):
    # osrm has no text; plain english, instructions.render normally replaces it
    if typ == "arrive":
        return "You have arrived at your destination"
    if typ == "roundabout":
        return f"At the roundabout, take exit {exit_ or 1}" + (f" onto {road}" if road else "")
    verb = {"depart": "Head", "uturn": "Make a U-turn", "continue": "Continue",
            "fork": "Keep", "ramp": "Take the ramp", "merge": "Merge"}.get(typ, "Turn")
    words = " ".join(x for x in (verb, mod if typ not in ("uturn", "depart") else "") if x)
    return words + (f" onto {road}" if road else "")


def _locate(p, geom, cum, expect):
    """at_m of maneuver p; near-ties (loops, u-turns) go to the one closest to the provider's distance"""
    hits = []
    for i in range(len(geom) - 1):
        if abs(cum[i] - expect) > 2000 and abs(cum[i + 1] - expect) > 2000:
            continue
        at, off, _ = geo.project_to_polyline(p, geom, cum, i, i + 2)
        hits.append((off, at))
    if not hits:
        return geo.project_to_polyline(p, geom, cum)[0]
    best = min(h[0] for h in hits)
    return min((h for h in hits if h[0] <= best + 10), key=lambda h: abs(h[1] - expect))[1]


def build_steps(raw, geom, cum) -> list:
    steps, expect = [], 0.0
    for k, s in enumerate(raw.steps):
        typ, mod = map_maneuver(s.maneuver)
        if k == 0:
            typ = "depart"
        elif k == len(raw.steps) - 1:
            typ = "arrive"
        at = 0.0 if typ == "depart" else cum[-1] if typ == "arrive" else _locate((s.lat, s.lon), geom, cum, expect)
        expect = at + s.distance_m
        steps.append(dict(type=typ, modifier=mod, exit=s.exit, lat=s.lat, lon=s.lon, at_m=round(at, 1),
                          bearing_before=s.bearing_before, bearing_after=s.bearing_after,
                          road_name=s.road_name, road_ref=s.road_ref,
                          fallback_text=s.instructions or _fallback(typ, mod, s.road_name, s.exit)))
    return steps


def flyover_hints(steps) -> list:
    """[(start_m, end_m, name)] for legs whose provider text names a flyover"""
    out = []
    for a, b in zip(steps, steps[1:]):
        text = a["fallback_text"] + " " + a["road_name"]
        if landmarks.FLYOVER_RE.search(text):
            out.append((a["at_m"], b["at_m"], a["road_name"]))
    return out


def cleanup(steps):
    out = []
    for k, s in enumerate(steps):
        if s["type"] == "continue":
            nxt = steps[k + 1]["at_m"] if k + 1 < len(steps) else s["at_m"] + 1e9
            straight = abs(geo.angle_diff(s["bearing_before"], s["bearing_after"])) < 30
            # name changes with no turn, and tiny continue legs, are noise when spoken
            if straight or nxt - s["at_m"] < 30:
                continue
            if not s["modifier"]:
                d = geo.angle_diff(s["bearing_before"], s["bearing_after"])
                s["modifier"] = ("slight " if abs(d) < 60 else "") + ("right" if d > 0 else "left")
        out.append(s)
    return out


def _render(step, nxt, lang):
    try:
        return instructions.render(step, nxt, lang)
    except NotImplementedError:
        return StepText(prepare=step.fallback_text, approach=step.fallback_text)


def render_all(route: Route, lang: str) -> None:
    for k, s in enumerate(route.steps):
        s.text = _render(s, route.steps[k + 1] if k + 1 < len(route.steps) else None, lang)


async def geocode(query: str, near, lang: str) -> list:
    """-> [Candidate] (max 3)"""
    nearp = (near.lat, near.lon) if near else None
    out = []
    for p in await maps.search(query, nearp, lang):
        # "ISKCON Temple" x3 within a few hundred metres is one place to a rider
        if any(geo.haversine((c.lat, c.lon), (p.lat, p.lon)) < 600 and _same_name(c.name, p.name) for c in out):
            continue
        d = geo.haversine(nearp, (p.lat, p.lon)) if nearp else p.dist_m
        out.append(Candidate(name=p.name, address=p.address, lat=p.lat, lon=p.lon,
                             dist_m=round(d) if d is not None else None))
        if len(out) == 3:
            break
    return out


def _same_name(a: str, b: str) -> bool:
    a, b = a.lower().split(",")[0].strip(), b.lower().split(",")[0].strip()
    return a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


async def build_route(req: RouteReq) -> Route:
    o, d = (req.origin.lat, req.origin.lon), (req.destination.lat, req.destination.lon)
    raw = await maps.route(o, d, req.mode, req.lang, req.heading)
    geom = [(round(a, 6), round(b, 6)) for a, b in raw.geometry]
    cum = [round(x, 1) for x in geo.cumulative(geom)]
    raw_steps = build_steps(raw, geom, cum)
    steps = [Step(i=i, text=StepText(prepare=s["fallback_text"], approach=s["fallback_text"]),
                  **s)
             for i, s in enumerate(cleanup(raw_steps))]
    dest_side = None
    if len(geom) >= 2 and geo.haversine(geom[-1], d) > 5:
        dest_side = geo.side_of(geom[-1], geo.bearing(geom[-2], geom[-1]), d)
    route = Route(route_id=uuid.uuid4().hex, mode=req.mode, provider=raw.provider, distance_m=raw.distance_m,
                  duration_s=raw.duration_s, geometry=geom, cum_m=cum, steps=steps, dest_side=dest_side)
    route = await landmarks.enrich(route, req.lang, flyover_hints(raw_steps))
    render_all(route, req.lang)
    return route


async def where(lat: float, lon: float, lang: str) -> str:
    return await maps.reverse(lat, lon, lang)
