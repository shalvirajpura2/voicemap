"""Provider-neutral raw types returned by maps/ola.py and maps/osm.py. Owner: agent A."""
import re
from dataclasses import dataclass, field
from typing import Optional

# ola files ev chargers and lpg agencies under gas_station; nobody calls those a petrol pump
NOT_FUEL = re.compile(r"charg|ev|gas agency|lpg|indane|bharat gas|hp gas", re.I)


@dataclass
class RawStep:
    lat: float
    lon: float
    maneuver: str              # provider string, mapped to type/modifier in routing.py
    bearing_before: float
    bearing_after: float
    distance_m: float
    road_name: str = ""
    instructions: str = ""     # provider's localized text -> Step.fallback_text
    road_ref: str = ""
    exit: Optional[int] = None


@dataclass
class RawRoute:
    provider: str              # "ola" | "osm"
    geometry: list             # [(lat, lon)]
    distance_m: float
    duration_s: float
    steps: list = field(default_factory=list)


@dataclass
class Place:
    name: str
    kind: str                  # shared vocabulary: fuel, place_of_worship, hospital, ...
    lat: Optional[float] = None
    lon: Optional[float] = None
    dist_m: Optional[float] = None
    place_id: str = ""
    address: str = ""

    def __post_init__(self):
        if self.kind == "fuel" and NOT_FUEL.search(self.name or ""):
            self.kind = "shop"


# tests swap this for httpx.MockTransport
TRANSPORT = None


def client(timeout: float, **kw):
    import httpx
    from .. import config
    return httpx.AsyncClient(timeout=timeout, transport=TRANSPORT,
                             headers={"User-Agent": config.USER_AGENT}, **kw)


KINDS = {
    "gas_station": "fuel", "fuel": "fuel", "petrol_pump": "fuel",
    "place_of_worship": "place_of_worship", "hindu_temple": "place_of_worship", "temple": "place_of_worship",
    "mosque": "place_of_worship", "church": "place_of_worship", "gurudwara": "place_of_worship",
    "hospital": "hospital", "clinic": "hospital", "police": "police", "bank": "bank", "atm": "atm",
    "school": "school", "college": "college", "university": "college",
    "cinema": "cinema", "movie_theater": "cinema", "bus_station": "bus_station",
    "lodging": "hotel", "hotel": "hotel", "restaurant": "restaurant", "cafe": "cafe",
    "toilets": "toilets", "shopping_mall": "shop", "pharmacy": "pharmacy",
}


def kind_of(types) -> str:
    """provider types -> shared vocabulary, first match wins"""
    for t in types or []:
        if t in KINDS:
            return KINDS[t]
    for t in types or []:
        if t.endswith("_store") or t in ("store", "shop", "supermarket"):
            return "shop"
    return (types or ["other"])[0]
