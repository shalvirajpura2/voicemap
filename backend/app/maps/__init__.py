"""Provider choice per call (PLAN §2): Ola when configured, OSM on any error/timeout/429. Owner: agent A."""
import logging
import time

from .. import config
from . import ola, osm

log = logging.getLogger("maps")
DAY = 24 * 3600
_cache: dict = {}


def _r(x, nd=4):
    return round(x, nd)


async def _cached(key, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < DAY:
        return hit[1]
    val = await fn()
    _cache[key] = (time.time(), val)
    if len(_cache) > 5000:  # shortcut: crude eviction, fine for a demo box
        _cache.clear()
    return val


async def _either(name, *args):
    if config.MAPS == "ola":
        try:
            return await getattr(ola, name)(*args)
        except Exception as e:
            log.warning("ola %s failed, using osm: %r", name, e)
    return await getattr(osm, name)(*args)


async def route(origin, dest, mode, lang, heading=None):
    return await _either("route", origin, dest, mode, lang, heading)


async def search(query, near, lang):
    if config.MAPS == "ola":
        try:
            found = await ola.search(query, near, lang)
            if found:
                return found
        except Exception as e:
            log.warning("ola search failed, using osm: %r", e)
    return await osm.search(query, near, lang)


async def reverse(lat, lon, lang):
    return await _either("reverse", lat, lon, lang)


async def nearby(lat, lon, radius, lang, types=None):
    """ola only (no coords); [] without ola so callers lean on overpass"""
    if config.MAPS != "ola":
        return []
    return await _cached(("nearby", _r(lat), _r(lon), radius, types),
                         lambda: ola.nearby(lat, lon, radius, lang, types))


async def details(place_id):
    return await _cached(("details", place_id), lambda: ola.details(place_id))


async def overpass(maneuvers, corridor, want_pois=True):
    key = ("overpass", want_pois, tuple((_r(a), _r(b)) for a, b in maneuvers),
           tuple((_r(a, 3), _r(b, 3)) for a, b in corridor))
    return await _cached(key, lambda: osm.overpass(maneuvers, corridor, want_pois))
