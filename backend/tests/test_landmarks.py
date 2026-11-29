"""test_landmarks: required cases in PLAN.md §10."""
import asyncio

import pytest

from app import geo, landmarks, maps
from app.maps.base import Place
from app.schemas import Route, Step, StepText
from tests.test_routing import build, offline  # noqa: F401  (offline fixture resets config/cache)

M = (23.0300, 72.5300)
D = 0.0003  # ~33 m


def step(i, at, typ="turn", mod="left", bb=0.0, lat=M[0], lon=M[1]):
    return Step(i=i, at_m=at, type=typ, modifier=mod, lat=lat, lon=lon, bearing_before=bb, bearing_after=bb,
                text=StepText(prepare="x", approach="x"))


def north_route(km=2.0):
    # straight north, turn at M
    n = int(km * 10)
    g = [(M[0] - 0.0045 + i * 0.0009, M[1]) for i in range(n + 1)]
    cum = geo.cumulative(g)
    at_m = geo.project_to_polyline(M, g, cum)[0]
    steps = [step(0, 0, "depart", None, lat=g[0][0]), step(1, at_m), step(2, cum[-1], "arrive", None, lat=g[-1][0])]
    return Route(route_id="r", mode="car", provider="osm", distance_m=cum[-1], duration_s=100,
                 geometry=g, cum_m=cum, steps=steps)


@pytest.fixture
def no_ola(monkeypatch):
    calls = []

    async def nearby(*a, **k):
        calls.append(a)
        return []
    monkeypatch.setattr(maps, "nearby", nearby)
    return calls


def pick(pois, route=None):
    r = route or north_route()
    asyncio.run(landmarks.pick_landmarks(r, [1], {0: pois}, "en"))
    return r.steps[1].landmark


def test_fuel_beats_closer_shop(no_ola):
    lm = pick([Place("Big Bazaar", "shop", M[0] + D / 3, M[1] + D / 3), Place("", "fuel", M[0] - D, M[1] - D)])
    assert lm.kind == "fuel" and lm.name == ""  # unnamed fuel is still "the petrol pump"


def test_side_and_position(no_ola):
    lm = pick([Place("HP", "fuel", M[0] - D, M[1] + D)])  # behind-right while heading north
    assert lm.side == "right" and lm.position == "before" and 40 < lm.dist_m < 55
    lm = pick([Place("HP", "fuel", M[0] + D, M[1] - D)])
    assert lm.side == "left" and lm.position == "after"
    assert pick([Place("HP", "fuel", M[0], M[1] + D)]).position == "at"


def test_turn_side_before_bonus(no_ola):
    # turning left: a temple before the junction on the left beats one after it on the right
    lm = pick([Place("A", "place_of_worship", M[0] + D, M[1] + D), Place("B", "place_of_worship", M[0] - D, M[1] - D)])
    assert lm.name == "B"


def test_fuzzy_dedupe():
    out = landmarks._dedupe([Place("Indian Oil Petrol Pump", "fuel"), Place("Indian Oil Petrol Pmp", "fuel"),
                             Place("HP Petrol Pump", "fuel")])
    assert [p.name for p in out] == ["Indian Oil Petrol Pump", "HP Petrol Pump"]


def test_ola_only_called_when_overpass_is_weak(no_ola):
    pick([Place("Shree Temple", "place_of_worship", M[0] + D, M[1])])
    assert no_ola == []
    pick([Place("Tiny Shop", "shop", M[0] + D, M[1])])
    assert len(no_ola) == 1


def test_ola_candidates_get_coords_from_details(monkeypatch):
    async def nearby(*a, **k):
        return [Place("Some Road", "street_address", dist_m=5, place_id="p0"),
                Place("City Hospital", "hospital", dist_m=30, place_id="p1"),
                Place("Chai", "cafe", dist_m=10, place_id="p2"), Place("ATM", "atm", dist_m=60, place_id="p3")]
    asked = []

    async def details(pid):
        asked.append(pid)
        return Place("City Hospital", "hospital", M[0] + D, M[1] + D, place_id=pid)
    monkeypatch.setattr(maps, "nearby", nearby)
    monkeypatch.setattr(maps, "details", details)
    lm = pick([])
    assert lm.name == "City Hospital" and lm.lat == M[0] + D
    assert len(asked) == 2 and "p0" not in asked


def _way(points):
    return {"id": 1, "name": "Test Flyover", "geometry": points}


def test_bridge_on_route_and_hint():
    r = north_route()
    r.bridges = landmarks.classify_bridges(r, [_way([(M[0] + 0.001 * k, M[1] + 0.00002) for k in range(6)])])
    assert [b.relation for b in r.bridges] == ["on_route"]
    assert r.bridges[0].end_m - r.bridges[0].start_m == pytest.approx(555, abs=15)
    landmarks.apply_bridge_hints(r)
    assert r.steps[1].bridge_hint == "up"  # the turn is right where the flyover starts


def test_bridge_beside_route_gets_synthetic_step():
    r = north_route(3.0)
    # parallel ~20 m east, starting ~800 m after the turn, drawn against travel direction
    side = _way([(M[0] + 0.0072 + 0.001 * k, M[1] + 0.0002) for k in range(5, -1, -1)])
    r.bridges = landmarks.classify_bridges(r, [side])
    assert [b.relation for b in r.bridges] == ["beside_route"]
    landmarks.apply_bridge_hints(r)
    syn = [s for s in r.steps if s.bridge_hint]
    assert len(syn) == 1 and syn[0].type == "continue" and syn[0].bridge_hint == "below"
    assert syn[0].at_m == pytest.approx(r.bridges[0].start_m - 250, abs=1)
    assert [s.i for s in r.steps] == list(range(len(r.steps))) and r.steps[-1].type == "arrive"


def test_crossing_bridge_is_ignored():
    cross = _way([(M[0], M[1] - 0.003 + 0.001 * k) for k in range(7)])  # east-west over the route
    assert landmarks.classify_bridges(north_route(), [cross]) == []


def test_other_carriageway_of_our_flyover_is_not_below():
    on = _way([(M[0] + 0.001 * k, M[1] + 0.00002) for k in range(6)])
    twin = _way([(M[0] + 0.001 * k, M[1] + 0.00018) for k in range(5, -1, -1)])
    assert [b.relation for b in landmarks.classify_bridges(north_route(), [on, twin])] == ["on_route"]


def test_recorded_sg_highway_stays_below_pakwan_goes_up_shivranjani():
    r = build("osm")
    rel = {b.name: b.relation for b in r.bridges}
    assert rel["Pakwan Flyover"] == "beside_route" and rel["Shivranjani Flyover"] == "on_route"
    hints = [s.bridge_hint for s in r.steps if s.bridge_hint]
    assert "below" in hints and "up" in hints
    fuel = [s.landmark for s in r.steps if s.landmark and s.landmark.kind == "fuel"]
    assert fuel and fuel[0].name == "Indian Oil Petrol Pump"


@pytest.mark.parametrize("provider", ["ola", "osm"])
def test_recorded_iskcon_route(provider):
    r = build(provider, "iskcon")
    rel = {b.name: b.relation for b in r.bridges}
    assert rel.get("Pakwan Flyover") == "on_route"
    if provider == "osm":  # osrm takes the service road past iskcon, then turns onto satellite road
        assert rel["ISKCON Flyover"] == "beside_route"
        below = next(s for s in r.steps if s.bridge_hint == "below")
        assert below.type == "turn" and below.at_m < r.bridges[-1].start_m
    assert any(s.bridge_hint == "up" for s in r.steps)
    assert sum(1 for s in r.steps if s.landmark) >= 3


def test_around_filters_category_and_uses_ola_types(monkeypatch):
    seen = []

    async def nearby(lat, lon, radius, lang, types=None):
        seen.append(types)
        return [Place("HP Pump", "fuel", dist_m=120)]
    monkeypatch.setattr(maps, "nearby", nearby)
    r = north_route()
    r.pois = landmarks.corridor_pois(r, [Place("IOC", "fuel", M[0] + 0.002, M[1] + 0.0005),
                                         Place("Cafe", "cafe", M[0] + 0.002, M[1] - 0.0005),
                                         Place("Far", "fuel", M[0] + 0.002, M[1] + 0.01)])
    assert [p.name for p in r.pois] == ["IOC", "Cafe"] and r.pois[0].side == "right"
    out = asyncio.run(landmarks.around(r, 400, "fuel", "en"))
    assert {p.name for p in out} == {"IOC", "HP Pump"} and all(p.kind == "fuel" for p in out)
    assert seen == ["gas_station", "gas_station"]
    seen.clear()
    assert asyncio.run(landmarks.around(r, 400, "toilets", "en")) == [] and seen == []


def test_around_raises_when_nothing_and_ola_fails(monkeypatch):
    async def nearby(*a, **k):
        raise RuntimeError("429")
    monkeypatch.setattr(maps, "nearby", nearby)
    with pytest.raises(RuntimeError):
        asyncio.run(landmarks.around(north_route(), 0, "atm", "en"))


def test_enrich_never_fails(monkeypatch, no_ola):
    async def overpass(*a, **k):
        raise TimeoutError
    monkeypatch.setattr(maps, "overpass", overpass)
    r = asyncio.run(landmarks.enrich(north_route(), "en"))
    assert r.warnings == ["landmarks_unavailable"] and r.steps

