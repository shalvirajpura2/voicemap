"""Pure geometry helpers (PLAN §5.1). Owner: agent A. Points are (lat, lon) tuples."""
import bisect
import math

R = 6371008.8


def haversine(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def bearing(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def angle_diff(a: float, b: float) -> float:
    """signed smallest b - a in -180..180"""
    return (b - a + 180) % 360 - 180


def _xy(p, ref):
    # local equirectangular metres around ref, fine at city scale
    k = math.cos(math.radians(ref[0]))
    return (math.radians(p[1] - ref[1]) * R * k, math.radians(p[0] - ref[0]) * R)


def _seg_proj(p, a, b):
    """-> (t in 0..1, metres) of p onto segment a-b"""
    px, py = _xy(p, a)
    bx, by = _xy(b, a)
    L2 = bx * bx + by * by
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, (px * bx + py * by) / L2))
    return t, math.hypot(px - t * bx, py - t * by)


def project_to_polyline(p, geometry, cum_m, i_from=0, i_to=None):
    """-> (at_m, off_m, seg_i): nearest point on geometry[i_from:i_to]."""
    n = len(geometry)
    if n == 1:
        return 0.0, haversine(p, geometry[0]), 0
    i_from = max(0, min(i_from, n - 2))
    i_to = n if i_to is None else max(i_from + 2, min(i_to, n))
    best = (0.0, float("inf"), i_from)
    for i in range(i_from, i_to - 1):
        t, d = _seg_proj(p, geometry[i], geometry[i + 1])
        if d < best[1]:
            best = (cum_m[i] + t * (cum_m[i + 1] - cum_m[i]), d, i)
    return best


def side_of(maneuver, bearing_before: float, poi) -> str:
    rel = (bearing(maneuver, poi) - bearing_before + 360) % 360
    return "right" if 0 < rel < 180 else "left"


def along(maneuver, bearing_before: float, poi) -> float:
    """signed metres maneuver->poi along the approach direction, negative = before the junction"""
    return haversine(maneuver, poi) * math.cos(math.radians(bearing(maneuver, poi) - bearing_before))


def cumulative(geometry) -> list:
    out = [0.0]
    for a, b in zip(geometry, geometry[1:]):
        out.append(out[-1] + haversine(a, b))
    return out


def simplify(geometry, tol_m: float):
    """douglas-peucker"""
    pts = list(geometry)
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        s, e = stack.pop()
        idx, dmax = -1, tol_m
        for i in range(s + 1, e):
            d = _seg_proj(pts[i], pts[s], pts[e])[1]
            if d > dmax:
                idx, dmax = i, d
        if idx >= 0:
            keep[idx] = True
            stack += [(s, idx), (idx, e)]
    return [p for p, k in zip(pts, keep) if k]


def point_at(geometry, cum_m, at_m):
    """-> (lat, lon, seg_i) at distance at_m along the line"""
    i = max(0, min(bisect.bisect_right(cum_m, at_m) - 1, len(geometry) - 2))
    seg = cum_m[i + 1] - cum_m[i]
    t = 0.0 if seg <= 0 else max(0.0, min(1.0, (at_m - cum_m[i]) / seg))
    a, b = geometry[i], geometry[i + 1]
    return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), i
