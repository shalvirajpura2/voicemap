"""Ola Maps client (PLAN §5.2, probed facts). Owner: agent A.
Every call: query api_key + header X-Request-Id: uuid4. Raise on any error so maps/__init__ falls back to OSM."""
from .base import Place, RawRoute

BASE = "https://api.olamaps.io"


async def route(origin, dest, mode: str, lang: str, heading=None) -> RawRoute:
    raise NotImplementedError("ola.route")


async def search(query: str, near, lang: str) -> list:
    """Autocomplete first, then Text Search. -> [Place]"""
    raise NotImplementedError("ola.search")


async def nearby(lat: float, lon: float, radius: int, lang: str, types=None) -> list:
    """-> [Place] without coordinates; see details()."""
    raise NotImplementedError("ola.nearby")


async def details(place_id: str) -> Place:
    raise NotImplementedError("ola.details")


async def reverse(lat: float, lon: float, lang: str) -> str:
    raise NotImplementedError("ola.reverse")
