"""OSM fallback: OSRM, Photon/Nominatim, Overpass, Nominatim reverse (PLAN §5.2b, §5.4). Owner: agent A.
All calls send User-Agent config.USER_AGENT."""
from .base import RawRoute


async def route(origin, dest, mode: str, lang: str, heading=None) -> RawRoute:
    raise NotImplementedError("osm.route")


async def search(query: str, near, lang: str) -> list:
    raise NotImplementedError("osm.search")


async def overpass(maneuvers: list, corridor: list, want_pois: bool) -> dict:
    """-> {"pois": {maneuver_index: [Place]}, "bridges": [way dicts with geometry]}"""
    raise NotImplementedError("osm.overpass")


async def reverse(lat: float, lon: float, lang: str) -> str:
    raise NotImplementedError("osm.reverse")
