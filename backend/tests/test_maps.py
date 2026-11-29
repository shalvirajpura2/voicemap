"""maps/*: polyline, provider parsing, fallback, tile proxy."""
import pytest

from app import geo
from app.maps import polyline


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
