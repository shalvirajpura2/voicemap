"""Landmark pick, side/position, bridges, corridor POIs (PLAN §5.4). Owner: agent A."""
from .schemas import Route

RANK = {"fuel": 100, "place_of_worship": 90, "hospital": 85, "police": 80, "bank": 70, "school": 65,
        "college": 65, "cinema": 60, "bus_station": 60, "brand_shop": 55, "shop": 40, "hotel": 35}


async def enrich(route: Route, lang: str) -> Route:
    """Fill Step.landmark, Step.bridge_hint, Route.bridges. Never fails the route: on error add a warning."""
    raise NotImplementedError("landmarks.enrich")


async def around(route: Route, at_m: float, category, lang: str) -> list:
    """Corridor POIs ahead for whats_around (lazy, cached). -> [Poi]"""
    raise NotImplementedError("landmarks.around")
