"""routing.py: maneuver mapping, step cleanup, full build from recorded fixtures (ola + osm)."""
import asyncio

import httpx
import pytest

from app import config, landmarks, maps, routing
from app.maps import base
from app.schemas import LatLon, RouteReq
from tests.replay import route_fixture, transport

TYPES = {"depart", "turn", "uturn", "continue", "fork", "ramp", "merge", "roundabout", "arrive"}
MODS = {"left", "right", "slight left", "slight right", "sharp left", "sharp right", "straight", None}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(config, "OLA_MAPS_KEY", "TESTKEY")
    maps._cache.clear()
    yield
    base.TRANSPORT = None


def build(provider, name="shivranjani", monkeypatch=None, responses=None):
    fx = route_fixture(name)
    config.MAPS = provider
    base.TRANSPORT = transport(responses if responses is not None else fx["runs"][provider])
    req = RouteReq(origin=LatLon(lat=fx["origin"][0], lon=fx["origin"][1]),
                   destination={"name": "d", "lat": fx["dest"][0], "lon": fx["dest"][1]})
    return asyncio.run(routing.build_route(req))


@pytest.mark.parametrize("raw,want", [
    ("turn-left", ("turn", "left")), ("turn-slight-right", ("turn", "slight right")),
    ("turn-sharp-left", ("turn", "sharp left")), ("u-turn", ("uturn", None)), ("depart", ("depart", None)),
    ("fork-right", ("fork", "right")), ("keep-left", ("fork", "left")), ("ramp-left", ("ramp", "left")),
    ("roundabout-right", ("roundabout", "right")), ("merge", ("merge", None)), ("arrive", ("arrive", None)),
    ("new-name-straight", ("continue", "straight")), ("end-of-road-left", ("turn", "left")),
    ("on-ramp-slight-right", ("ramp", "slight right")), ("continue-uturn", ("uturn", None)),
    ("exit-rotary-right", ("roundabout", "right")), ("turn-straight", ("continue", "straight")), ("weird-thing", ("continue", None)),
])
def test_map_maneuver(raw, want):
    assert routing.map_maneuver(raw) == want


def test_cleanup_drops_name_changes_and_tiny_continues():
    s = lambda t, at, bb=0, ba=0, mod=None: dict(type=t, modifier=mod, at_m=at, bearing_before=bb, bearing_after=ba)
    out = routing.cleanup([s("depart", 0), s("continue", 100, 10, 12), s("continue", 300, 0, 50),
                           s("continue", 400, 0, 90), s("turn", 420, mod="left"), s("arrive", 900)])
    assert [(x["type"], x["at_m"], x["modifier"]) for x in out] == [
        ("depart", 0, None), ("continue", 300, "slight right"), ("turn", 420, "left"), ("arrive", 900, None)]


@pytest.mark.parametrize("provider", ["ola", "osm"])
def test_build_route_contract(provider):
    r = build(provider)
    assert r.provider == provider and len(r.route_id) == 32
    assert len(r.cum_m) == len(r.geometry) and r.cum_m[0] == 0
    assert r.steps[0].type == "depart" and r.steps[-1].type == "arrive"
    assert [s.i for s in r.steps] == list(range(len(r.steps)))
    assert all(a.at_m <= b.at_m for a, b in zip(r.steps, r.steps[1:]))
    assert all(s.type in TYPES and s.modifier in MODS for s in r.steps)
    assert all(s.text.prepare and s.text.approach for s in r.steps)
    assert r.steps[-1].at_m == pytest.approx(r.cum_m[-1])
    assert "landmarks_unavailable" not in r.warnings
    assert any(b.relation == "on_route" and "Shivranjani" in b.name for b in r.bridges)
    assert any(s.bridge_hint == "up" for s in r.steps)
    assert any(s.landmark for s in r.steps)
    dumped = r.model_dump(by_alias=True)
    assert "continue" in dumped["steps"][0]["text"]


def test_ola_steps_keep_localized_fallback_and_bearings():
    r = build("ola")
    t = next(s for s in r.steps if s.type == "turn")
    assert t.fallback_text.startswith("Turn left") and t.bearing_before == 255 and t.bearing_after == 194
    assert 200 < t.at_m < 300  # first left is ~243 m in


def test_ola_down_falls_back_to_osm():
    fx = route_fixture("shivranjani")
    r = build("ola", responses=fx["runs"]["osm"])  # every ola call 404s
    assert r.provider == "osm" and r.steps


def test_overpass_down_still_returns_route():
    fx = route_fixture("shivranjani")
    runs = {k: v for k, v in fx["runs"]["osm"].items() if k != "overpass"}
    r = build("osm", responses=runs)
    assert "landmarks_unavailable" in r.warnings and r.steps[-1].type == "arrive"
    # the city snapshot keeps the up/below calls alive without live overpass
    got = {(b.name, b.relation) for b in r.bridges}
    assert ("Pakwan Flyover", "beside_route") in got and ("Shivranjani Flyover", "on_route") in got


def test_render_falls_back_when_not_ready(monkeypatch):
    def boom(step, nxt, lang):
        raise NotImplementedError("instructions.render")
    monkeypatch.setattr(routing.instructions, "render", boom)
    r = build("osm")
    assert all(s.text.prepare == s.fallback_text for s in r.steps)


def test_geocode_and_where(fixture):
    config.MAPS = "ola"

    def h(req):
        if "autocomplete" in req.url.path:
            return httpx.Response(200, json=fixture("ola_autocomplete.json"))
        return httpx.Response(200, json=fixture("ola_reverse_hi.json"))
    base.TRANSPORT = httpx.MockTransport(h)
    c = asyncio.run(routing.geocode("iskcon mandir", LatLon(lat=23.0497, lon=72.5117), "en"))
    assert 1 <= len(c) <= 3 and c[0].name == "ISKCON Mandir" and 2000 < c[0].dist_m < 3500
    assert asyncio.run(routing.where(23.0497, 72.5117, "hi"))


def test_geocode_raises_when_everything_fails():
    config.MAPS = "osm"
    base.TRANSPORT = httpx.MockTransport(lambda req: httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(routing.geocode("nowhere", None, "en"))


def test_near_duplicate_places_collapse(monkeypatch):
    import asyncio
    from app.maps.base import Place
    from app.schemas import LatLon

    async def search(q, near, lang):
        return [Place("ISKCON Temple, Ahmedabad", "place_of_worship", 23.0273, 72.5082),
                Place("ISKCON Temple", "place_of_worship", 23.0275, 72.5085),
                Place("ISKCON Temple", "place_of_worship", 23.0290, 72.5070),
                Place("ISKCON Temple Surat", "place_of_worship", 21.17, 72.83)]
    monkeypatch.setattr(routing.maps, "search", search)
    out = asyncio.run(routing.geocode("iskcon", LatLon(lat=23.05, lon=72.51), "en"))
    assert [c.name for c in out] == ["ISKCON Temple, Ahmedabad", "ISKCON Temple Surat"]
