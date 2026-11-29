"""Provider-neutral route building (PLAN §5.3) + geocode/where facades over maps/. Owner: agent A."""
from .schemas import Route, RouteReq


async def geocode(query: str, near, lang: str) -> list:
    """-> [Candidate] (max 3)."""
    raise NotImplementedError("routing.geocode")


async def build_route(req: RouteReq) -> Route:
    """RawRoute -> Route: cum_m, at_m, step cleanup, landmarks.enrich(), instructions.render()."""
    raise NotImplementedError("routing.build_route")


async def where(lat: float, lon: float, lang: str) -> str:
    raise NotImplementedError("routing.where")
