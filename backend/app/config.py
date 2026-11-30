"""Env -> settings and provider detection. Model IDs are pinned here (verify against provider docs)."""
import os
from pathlib import Path


def _load_dotenv():
    # Local runs without Docker: read ../.env if present. Docker passes env via env_file.
    p = Path(__file__).resolve().parents[2] / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.split(" #")[0].strip().strip("\"'"))


_load_dotenv()
env = os.environ.get

OLA_MAPS_KEY = env("OLA_MAPS_KEY", "")
SARVAM_API_KEY = env("SARVAM_API_KEY", "")
GEMINI_API_KEY = env("GEMINI_API_KEY", "")
UMAMI_WEBSITE_ID = env("UMAMI_WEBSITE_ID", "")  # not a secret, it ships in the page

OSRM_URL = env("OSRM_URL", "https://routing.openstreetmap.de")
PHOTON_URL = env("PHOTON_URL", "https://photon.komoot.io")
NOMINATIM_URL = env("NOMINATIM_URL", "https://nominatim.openstreetmap.org")
OVERPASS_URL = env("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
OLLAMA_URL = env("OLLAMA_URL", "http://ollama:11434")
OLLAMA_MODEL = env("OLLAMA_MODEL", "qwen2.5:7b")
DEFAULT_CITY = env("DEFAULT_CITY", "Ahmedabad")
FRONTEND_DIR = env("FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend"))

USER_AGENT = "VoiceMap/1.0"
LANGS = ["en", "hi", "gu"]

# pinned model ids, checked live on 29 nov
SARVAM_STT_MODEL = "saaras:v4"
SARVAM_TTS_MODEL = "bulbul:v4-flash"  # v2 is deprecated (400)
GEMINI_MODEL = "gemini-3.5-flash-lite"  # ~1 s json intents; 2.5-flash took ~5 s


def _pick(setting, options):
    choice = env(setting, "auto")
    if choice != "auto":
        return choice
    return next((name for name, ok in options if ok), options[-1][0])


MAPS = _pick("MAPS_PROVIDER", [("ola", bool(OLA_MAPS_KEY)), ("osm", True)])
STT = _pick("STT_PROVIDER", [("sarvam", bool(SARVAM_API_KEY)), ("gemini", bool(GEMINI_API_KEY)), ("browser", True)])
TTS = "sarvam" if SARVAM_API_KEY else "browser"
LLM = _pick("LLM_PROVIDER", [("gemini", bool(GEMINI_API_KEY)), ("none", True)])

MISSING_KEYS = [k for k, v in [("OLA_MAPS_KEY", OLA_MAPS_KEY), ("SARVAM_API_KEY", SARVAM_API_KEY),
                               ("GEMINI_API_KEY", GEMINI_API_KEY)] if not v]
