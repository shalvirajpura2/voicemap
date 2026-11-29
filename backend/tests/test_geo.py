"""test_geo: required cases in PLAN.md §10."""
import pytest

from app import geo

M = (23.0300, 72.5300)
D = 0.0005  # ~55 m


def test_haversine_and_bearing():
    assert geo.haversine(M, M) == 0
    assert geo.haversine((23.0, 72.5), (23.01, 72.5)) == pytest.approx(1112, rel=0.01)
    assert geo.bearing(M, (M[0] + D, M[1])) == pytest.approx(0, abs=0.5)
    assert geo.bearing(M, (M[0], M[1] + D)) == pytest.approx(90, abs=0.5)
    assert geo.bearing(M, (M[0] - D, M[1])) == pytest.approx(180, abs=0.5)
    assert geo.bearing(M, (M[0], M[1] - D)) == pytest.approx(270, abs=0.5)


def test_angle_diff():
    assert geo.angle_diff(350, 10) == 20
    assert geo.angle_diff(10, 350) == -20
    assert abs(geo.angle_diff(0, 180)) == 180
    assert geo.angle_diff(90, 45) == -45


# heading north: ne/se are right, nw/sw are left
@pytest.mark.parametrize("heading,dlat,dlon,side", [
    (0, D, D, "right"), (0, -D, D, "right"), (0, D, -D, "left"), (0, -D, -D, "left"),
    (90, D, D, "left"), (90, -D, D, "right"), (180, D, D, "left"), (180, -D, -D, "right"),
    (270, D, -D, "right"), (270, -D, -D, "left"), (350, D, D, "right"), (10, D, -D, "left"),
])
def test_side_of_all_quadrants(heading, dlat, dlon, side):
    assert geo.side_of(M, heading, (M[0] + dlat, M[1] + dlon)) == side


def test_along_sign():
    ahead, behind = (M[0] + D, M[1]), (M[0] - D, M[1])
    assert geo.along(M, 0, ahead) == pytest.approx(55.6, rel=0.02)
    assert geo.along(M, 0, behind) < -50
    assert geo.along(M, 180, ahead) < -50
    assert abs(geo.along(M, 0, (M[0], M[1] + D))) < 1  # pure side offset


def test_projection_on_bent_polyline():
    # north ~1 km, then east ~1 km
    g = [(23.0, 72.5), (23.009, 72.5), (23.009, 72.5098)]
    cum = geo.cumulative(g)
    at, off, seg = geo.project_to_polyline((23.0045, 72.5002), g, cum)
    assert seg == 0 and off == pytest.approx(20.5, abs=1) and at == pytest.approx(500, abs=5)
    at, off, seg = geo.project_to_polyline((23.0092, 72.5049), g, cum)
    assert seg == 1 and off == pytest.approx(22, abs=1.5) and at == pytest.approx(cum[1] + 502, abs=5)
    at, off, seg = geo.project_to_polyline((23.009, 72.52), g, cum)
    assert at == pytest.approx(cum[-1]) and seg == 1
    _, _, seg = geo.project_to_polyline((23.0045, 72.5002), g, cum, i_from=1)
    assert seg == 1


def test_cumulative_same_length():
    g = [(23.0, 72.5), (23.001, 72.5), (23.002, 72.5)]
    c = geo.cumulative(g)
    assert len(c) == 3 and c[0] == 0 and c[2] == pytest.approx(222.4, rel=0.01)


def test_simplify():
    line = [(23.0, 72.5 + i * 0.0001) for i in range(50)]
    assert geo.simplify(line, 5) == [line[0], line[-1]]
    bent = [(23.0, 72.5), (23.0, 72.501), (23.0, 72.502), (23.001, 72.502), (23.002, 72.502)]
    assert geo.simplify(bent, 5) == [bent[0], bent[2], bent[4]]
    assert geo.simplify(bent[:2], 5) == bent[:2]
