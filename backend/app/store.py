"""In-memory LRU: route_id -> Route (max 200)."""
from collections import OrderedDict

from .schemas import Route

_routes: "OrderedDict[str, Route]" = OrderedDict()
MAX = 200


def put(route: Route) -> None:
    _routes[route.route_id] = route
    _routes.move_to_end(route.route_id)
    while len(_routes) > MAX:
        _routes.popitem(last=False)


def get(route_id: str):
    return _routes.get(route_id)
