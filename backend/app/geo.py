"""Pure geometry helpers (PLAN §5.1). Owner: agent A. Unit-tested in tests/test_geo.py."""


def haversine(a, b) -> float:
    """Metres between (lat, lon) points."""
    raise NotImplementedError("geo.haversine")


def bearing(a, b) -> float:
    """Initial bearing a->b, degrees 0..360."""
    raise NotImplementedError("geo.bearing")


def angle_diff(a: float, b: float) -> float:
    """Signed smallest difference b-a in -180..180."""
    raise NotImplementedError("geo.angle_diff")


def project_to_polyline(p, geometry, cum_m, i_from=0, i_to=None):
    """-> (at_m, off_m, seg_i): nearest point on geometry[i_from:i_to]."""
    raise NotImplementedError("geo.project_to_polyline")


def side_of(maneuver, bearing_before: float, poi) -> str:
    """'left' | 'right' of the travel direction."""
    raise NotImplementedError("geo.side_of")


def along(maneuver, bearing_before: float, poi) -> float:
    """Signed metres maneuver->poi along the approach direction (negative = before the junction)."""
    raise NotImplementedError("geo.along")


def simplify(geometry, tol_m: float):
    """Douglas-Peucker, for Overpass corridor queries."""
    raise NotImplementedError("geo.simplify")
