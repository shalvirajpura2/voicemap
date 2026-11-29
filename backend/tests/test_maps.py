"""maps/*: polyline, provider parsing, fallback, tile proxy."""
import asyncio
import json

import httpx
import pytest

from app import config, geo, maps
from app.maps import base, ola, osm, polyline, tiles


def test_polyline_google_sample():
    pts = polyline.decode("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
    assert pts == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def test_polyline_ola_fixture(fixture):
    r = fixture("ola_directions_driving.json")["routes"][0]
    pts = polyline.decode(r["overview_polyline"])
    steps = r["legs"][0]["steps"]
    assert geo.haversine(pts[0], (steps[0]["start_location"]["lat"], steps[0]["start_location"]["lng"])) < 20
    assert geo.haversine(pts[-1], (steps[-1]["start_location"]["lat"], steps[-1]["start_location"]["lng"])) < 20
    assert geo.cumulative(pts)[-1] == pytest.approx(r["legs"][0]["distance"], rel=0.05)


KEY = "SECRETKEY1234567890abcd"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(config, "OLA_MAPS_KEY", KEY)
    monkeypatch.setattr(config, "MAPS", "ola")
    maps._cache.clear()
    tiles._cache.clear()
    yield
    base.TRANSPORT = None


def mock(handler):
    base.TRANSPORT = httpx.MockTransport(handler)


def test_ola_route_parses_fixture(fixture):
    seen = []

    def h(req):
        seen.append(req)
        return httpx.Response(200, json=fixture("ola_directions_gu.json"))
    mock(h)
    r = asyncio.run(ola.route((23.0497, 72.5117), (23.0237, 72.5302), "two_wheeler", "gu"))
    assert r.provider == "ola" and r.distance_m == 6054 and len(r.geometry) > 100
    assert r.steps[1].maneuver == "turn-left" and r.steps[1].instructions == "ડાબે વળો"
    assert r.steps[1].bearing_before == 255
    q = seen[0].url.params
    assert seen[0].method == "POST" and q["mode"] == "driving" and q["language"] == "gu" and q["api_key"] == KEY
    assert len(seen[0].headers["X-Request-Id"]) == 36


def test_ola_search_autocomplete_first(fixture):
    mock(lambda req: httpx.Response(200, json=fixture("ola_autocomplete.json")))
    found = asyncio.run(ola.search("iskcon mandir", (23.0497, 72.5117), "en"))
    assert found[0].name == "ISKCON Mandir" and found[0].lat == 23.0273 and found[0].dist_m == 2519


def test_ola_search_falls_to_textsearch(fixture):
    def h(req):
        if "autocomplete" in req.url.path:
            return httpx.Response(200, json={"predictions": []})
        return httpx.Response(200, json=fixture("ola_textsearch2.json"))
    mock(h)
    found = asyncio.run(ola.search("iskcon", None, "en"))
    assert any("ISKCON" in p.name for p in found) and found[0].lat is not None


def test_ola_nearby_and_reverse(fixture):
    mock(lambda req: httpx.Response(200, json=fixture("ola_nearby_any.json")))
    near = asyncio.run(ola.nearby(23.0497, 72.5117, 80, "en"))
    assert near[0].name == "Shatayu Hospital" and near[0].kind == "hospital" and near[0].lat is None
    mock(lambda req: httpx.Response(200, json=fixture("ola_reverse_hi.json")))
    assert asyncio.run(ola.reverse(23.0497, 72.5117, "hi")) == "पारकर मोबाइल, Thaltej"


def test_ola_429_falls_back_to_osm(fixture):
    hosts = []

    def h(req):
        hosts.append(req.url.host)
        if req.url.host == "api.olamaps.io":
            return httpx.Response(429, json={"error": "rate limited"})
        return httpx.Response(200, json={"code": "Ok", "routes": [{
            "distance": 100.0, "duration": 20.0, "geometry": {"coordinates": [[72.5, 23.0], [72.501, 23.0]]},
            "legs": [{"steps": [{"maneuver": {"type": "depart", "location": [72.5, 23.0]}, "distance": 100},
                                {"maneuver": {"type": "arrive", "location": [72.501, 23.0]}, "distance": 0}]}]}]})
    mock(h)
    r = asyncio.run(maps.route((23.0, 72.5), (23.0, 72.501), "car", "en", 90))
    assert r.provider == "osm" and hosts == ["api.olamaps.io", "routing.openstreetmap.de"]


def test_osrm_sends_bearings_and_profile():
    seen = []

    def h(req):
        seen.append(req)
        return httpx.Response(200, json={"code": "NoRoute"})
    mock(h)
    with pytest.raises(ValueError):
        asyncio.run(osm.route((23.0, 72.5), (23.0, 72.501), "foot", "en", 93.6))
    assert "/routed-foot/" in seen[0].url.path and seen[0].url.params["bearings"] == "94,45;"
    assert seen[0].headers["User-Agent"] == config.USER_AGENT


def test_overpass_parse_bridges_and_pois():
    data = {"elements": [
        {"type": "node", "id": 1, "lat": 23.0301, "lon": 72.5301, "tags": {"amenity": "fuel"}},
        {"type": "way", "id": 2, "center": {"lat": 23.0302, "lon": 72.5299}, "tags": {"shop": "x", "name": "A"}},
        {"type": "way", "id": 3, "tags": {"highway": "primary", "bridge": "yes", "name": "F"},
         "geometry": [{"lat": 23.0, "lon": 72.5}, {"lat": 23.01, "lon": 72.5}]},
        {"type": "node", "id": 4, "lat": 23.04, "lon": 72.54, "tags": {"amenity": "atm"}},  # unnamed atm: dropped
    ]}
    out = osm.parse_overpass(data, [(23.03, 72.53)])
    assert [p.kind for p in out["pois"][0]] == ["fuel", "shop"]
    assert out["bridges"][0]["name"] == "F" and len(out["bridges"][0]["geometry"]) == 2
    assert [p.kind for p in out["corridor"]] == ["fuel"]


def test_style_hides_key_and_points_at_proxy(fixture):
    style = {"version": 8, "sources": {"s": {"type": "vector", "url": "https://api.olamaps.io/tiles/vector/v1/data/planet.json"}},
             "sprite": "https://api.olamaps.io/tiles/vector/v1/styles/default-dark-standard/sprite",
             "glyphs": "https://api.olamaps.io/tiles/vector/v1/fonts/{fontstack}/{range}.pbf", "layers": []}
    tilejson = {"tiles": [f"https://api.olamaps.io/tiles/vector/v1/data/planet/{{z}}/{{x}}/{{y}}.pbf?api_key={KEY}"],
                "minzoom": 0, "maxzoom": 14}

    def h(req):
        assert req.url.params["api_key"] == KEY
        return httpx.Response(200, json=tilejson if req.url.path.endswith("planet.json") else style)
    mock(h)
    out = asyncio.run(tiles.style())
    text = json.dumps(out)
    assert KEY not in text and "olamaps.io" not in text
    assert out["sources"]["s"]["tiles"][0].startswith("/api/map/proxy/tiles/vector/v1/data/planet/")
    assert out["sprite"] == "/api/map/proxy/tiles/vector/v1/styles/default-dark-standard/sprite"
    assert json.dumps(asyncio.run(tiles.style("en", "https://x.test"))).count("https://x.test/api/map/proxy") == 3


def test_proxy_adds_key_caches_and_blocks_other_apis():
    calls = []

    def h(req):
        calls.append(req)
        return httpx.Response(200, content=b"pbf", headers={"content-type": "application/x-protobuf"})
    mock(h)
    body, media = asyncio.run(tiles.proxy("tiles/vector/v1/data/planet/1/2/3.pbf", {"api_key": "evil"}))
    asyncio.run(tiles.proxy("tiles/vector/v1/data/planet/1/2/3.pbf", {}))
    assert body == b"pbf" and media == "application/x-protobuf" and len(calls) == 1
    assert calls[0].url.params["api_key"] == KEY
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        asyncio.run(tiles.proxy("routing/v1/directions", {}))


def test_proxy_json_never_leaks_key():
    mock(lambda req: httpx.Response(200, json={"tiles": [f"https://api.olamaps.io/t/{{z}}.pbf?api_key={KEY}"]}))
    body, _ = asyncio.run(tiles.proxy("tiles/vector/v1/data/street.json", {}))
    assert KEY.encode() not in body and b"/api/map/proxy/t/" in body


def test_ev_chargers_and_lpg_agencies_are_not_petrol_pumps():
    from app.maps.base import Place
    assert Place(name="TaTa Charging Station", kind="fuel").kind == "shop"
    assert Place(name="Indane - Munikrupa Gas Agency", kind="fuel").kind == "shop"
    assert Place(name="HP Petrol Pump", kind="fuel").kind == "fuel"
