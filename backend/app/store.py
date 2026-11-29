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


_dest: "OrderedDict[str, str]" = OrderedDict()


def name_destination(route_id: str, name: str) -> None:
    _dest[route_id] = name
    while len(_dest) > MAX:
        _dest.popitem(last=False)


def destination(route_id: str):
    return _dest.get(route_id)
