"""Provider-neutral raw types returned by maps/ola.py and maps/osm.py. Owner: agent A."""
from dataclasses import dataclass, field
from typing import Optional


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
