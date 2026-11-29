"""FROZEN CONTRACT (PLAN.md §4). Change PLAN.md first, then this file, then tell the other agents."""
from typing import Literal, Optional, Union

from pydantic import BaseModel

Lang = Literal["en", "hi", "gu"]
Mode = Literal["car", "two_wheeler", "foot"]
Side = Literal["left", "right"]
Phase = Literal["IDLE", "AWAITING_CONFIRM", "NAVIGATING", "ARRIVED"]


class LatLon(BaseModel):
    lat: float
    lon: float


class Candidate(BaseModel):
    name: str
    address: str = ""
    lat: float
    lon: float
    dist_m: Optional[float] = None


class Landmark(BaseModel):
    name: str
    kind: str                       # shared vocabulary: fuel, place_of_worship, hospital, bank, ...
    lat: float
    lon: float
    side: Side
    position: Literal["before", "after", "at"]
    dist_m: float


class StepText(BaseModel):
    prepare: str
    approach: str
    now: Optional[str] = None
    continue_: Optional[str] = None  # serialized as "continue"

    model_config = {"populate_by_name": True,
                    "alias_generator": lambda f: "continue" if f == "continue_" else f}


class Step(BaseModel):
    i: int
    at_m: float                     # distance along route where the maneuver happens
    type: str                       # depart, turn, uturn, fork, ramp, merge, roundabout, continue, arrive
    modifier: Optional[str] = None  # left, right, slight left, sharp right, straight ...
    exit: Optional[int] = None
    lat: float
    lon: float
    bearing_before: float
    bearing_after: float
    road_name: str = ""
    road_ref: str = ""
    landmark: Optional[Landmark] = None
    bridge_hint: Optional[Literal["up", "below"]] = None
    fallback_text: str = ""         # provider's own localized instruction
    text: StepText


class Bridge(BaseModel):
    start_m: float
    end_m: float
    name: str = ""
    relation: Literal["on_route", "beside_route"]


class Poi(BaseModel):
    name: str
    kind: str
    lat: Optional[float] = None
    lon: Optional[float] = None
    at_m: float
    offset_m: float
    side: Optional[Side] = None


class Route(BaseModel):
    route_id: str
    mode: Mode
    provider: Literal["ola", "osm"]
    distance_m: float
    duration_s: float
    geometry: list[tuple[float, float]]   # [lat, lon]
    cum_m: list[float]                     # same length as geometry
    steps: list[Step]
    bridges: list[Bridge] = []
    pois: list[Poi] = []
    dest_side: Optional[Side] = None
    warnings: list[str] = []


class Progress(BaseModel):
    at_m: float
    off_m: float
    seg_i: int
    step_i: int
    speed_mps: Optional[float] = None
    heading: Optional[float] = None
    accuracy_m: Optional[float] = None
    lat: float
    lon: float
    t: float


# ---- requests / responses ----

class GeocodeReq(BaseModel):
    query: str
    near: Optional[LatLon] = None
    lang: Lang = "en"


class GeocodeResp(BaseModel):
    candidates: list[Candidate]


class RouteReq(BaseModel):
    origin: LatLon
    heading: Optional[float] = None
    destination: Candidate
    mode: Mode = "car"
    lang: Lang = "en"


class RouteTextResp(BaseModel):
    steps: list[dict]               # [{i, text: StepText}]


class WhereReq(BaseModel):
    lat: float
    lon: float
    lang: Lang = "en"


class WhereResp(BaseModel):
    text: str


class SttResp(BaseModel):
    text: str
    lang: str
    provider: str


class TtsReq(BaseModel):
    text: str
    lang: Lang = "en"


class Reply(BaseModel):
    text: str
    lang: Lang


class ActStartRoute(BaseModel):
    type: Literal["start_route"] = "start_route"
    destination: Candidate


class ActSetCandidates(BaseModel):
    type: Literal["set_candidates"] = "set_candidates"
    candidates: list[Candidate]


class ActSimple(BaseModel):
    type: Literal["stop_route", "repeat_last"]


class ActSetLang(BaseModel):
    type: Literal["set_lang"] = "set_lang"
    lang: Lang


class ActSetVerbosity(BaseModel):
    type: Literal["set_verbosity"] = "set_verbosity"
    level: Literal["normal", "quiet"]


class ActSetVoice(BaseModel):
    type: Literal["set_voice"] = "set_voice"
    muted: bool


Action = Union[ActStartRoute, ActSetCandidates, ActSimple, ActSetLang, ActSetVerbosity, ActSetVoice]


class TurnReq(BaseModel):
    text: str
    lang: str = "en"
    phase: Phase = "IDLE"
    route_id: Optional[str] = None
    progress: Optional[Progress] = None
    candidates: Optional[list[Candidate]] = None
    position: Optional[LatLon] = None
    settings_lang: Lang = "en"
    last_app_lines: list[str] = []


class TurnResp(BaseModel):
    intent: str
    reply: Optional[Reply] = None     # None when intent == not_for_me (stay silent)
    expect_followup: bool = False
    actions: list[Action] = []


class Health(BaseModel):
    stt: str
    tts: str
    llm: str
    maps: str
    map_style_url: str
    langs: list[str]
    default_city: str
    missing_keys: list[str]
