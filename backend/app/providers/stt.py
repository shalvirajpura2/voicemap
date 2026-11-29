"""Speech-to-text: sarvam | gemini (PLAN §5.7). Owner: agent C."""
import base64

from .. import config
from . import llm

SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
TIMEOUT = 4.0
LANG_MAP = {"en-IN": "en", "hi-IN": "hi", "gu-IN": "gu"}

GEMINI_PROMPT = ("Transcribe this speech verbatim in the script it was spoken in "
                 "(Hindi in Devanagari, Gujarati in Gujarati script, English in Latin). "
                 "lang is the main language: en, hi, gu, or other.")
GEMINI_SCHEMA = {"type": "OBJECT", "required": ["text", "lang"],
                 "properties": {"text": {"type": "STRING"},
                                "lang": {"type": "STRING", "enum": ["en", "hi", "gu", "other"]}}}


def _hint(lang_hint: str) -> str:
    return lang_hint if lang_hint in config.LANGS else "en"


async def _sarvam(wav: bytes, lang_hint: str):
    r = await llm.http().post(SARVAM_URL, timeout=TIMEOUT,
                              headers={"api-subscription-key": config.SARVAM_API_KEY},
                              files={"file": ("speech.wav", wav, "audio/wav")},
                              data={"model": config.SARVAM_STT_MODEL, "language_code": "unknown"})
    r.raise_for_status()
    j = r.json()
    lang = LANG_MAP.get(j.get("language_code") or "")
    prob = j.get("language_probability")
    if lang is None or (prob is not None and prob < 0.5):
        lang = _hint(lang_hint)
    return (j.get("transcript") or "").strip(), lang


async def _gemini(wav: bytes, lang_hint: str):
    parts = [{"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}},
             {"text": GEMINI_PROMPT}]
    j = await llm.gemini("", parts, GEMINI_SCHEMA, TIMEOUT)
    lang = j.get("lang")
    return (j.get("text") or "").strip(), lang if lang in config.LANGS else _hint(lang_hint)


async def transcribe(wav: bytes, lang_hint: str):
    """-> (text, lang in en|hi|gu). 4 s timeout."""
    if config.STT == "gemini":
        return await _gemini(wav, lang_hint)
    return await _sarvam(wav, lang_hint)
