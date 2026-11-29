"""Text-to-speech: sarvam bulbul, LRU 500 (PLAN §5.7). Owner: agent C."""
import base64
from collections import OrderedDict

from .. import config
from . import llm

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
TIMEOUT = 4.0
# bulbul:v2 now returns 400 "deprecated"; the speaker below is a bulbul:v3 voice
MODEL = "bulbul:v3" if config.SARVAM_TTS_MODEL == "bulbul:v2" else config.SARVAM_TTS_MODEL
SPEAKER = "priya"  # one voice so chiku sounds the same in every language
LANG_CODE = {"en": "en-IN", "hi": "hi-IN", "gu": "gu-IN"}
MAX = 500
_cache: "OrderedDict[tuple, bytes]" = OrderedDict()


async def synthesize(text: str, lang: str) -> bytes:
    """-> wav bytes."""
    lang = lang if lang in LANG_CODE else "en"
    key = (text, lang)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    r = await llm.http().post(SARVAM_URL, timeout=TIMEOUT,
                              headers={"api-subscription-key": config.SARVAM_API_KEY},
                              json={"text": text[:2500], "language_code": LANG_CODE[lang],
                                    "model": MODEL, "speaker": SPEAKER})
    r.raise_for_status()
    wav = base64.b64decode(r.json()["audios"][0])
    _cache[key] = wav
    while len(_cache) > MAX:
        _cache.popitem(last=False)
    return wav
