"""Live smoke for sarvam stt/tts + gemini intent. Not collected by pytest; costs a few paise.

cd backend && python tests/live_smoke.py
"""
import asyncio
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app import config, dialog  # noqa: E402
from app.providers import llm, stt, tts  # noqa: E402
from app.schemas import TurnReq  # noqa: E402

# try the ids we recommend for config.py without editing it
config.GEMINI_MODEL = os.environ.get("SMOKE_GEMINI_MODEL", "gemini-3.5-flash-lite")
config.SARVAM_STT_MODEL = os.environ.get("SMOKE_STT_MODEL", "saaras:v4")
tts.MODEL = os.environ.get("SMOKE_TTS_MODEL", "bulbul:v4-flash")
config.STT, config.LLM = "sarvam", "gemini"

LINES = {"en": "how far is it now?", "hi": "क्या मैं सही रास्ते पर हूं?", "gu": "પેટ્રોલ પંપ કેટલું દૂર છે?"}
INTENT = [("IDLE", "ઇસ્કોન મંદિર લઈ જાઓ ને"), ("IDLE", "mujhe railway station pahunchna hai jaldi"),
          ("NAVIGATING", "yaar wo match dekha kal, kya khela kohli ne"),
          ("NAVIGATING", "haan mummy bas pahunch raha hoon, das minute"),
          ("NAVIGATING", "is this the road for the airport?"),
          ("NAVIGATING", "aagal signal pachhi kai baju javanu"),
          ("AWAITING_CONFIRM", "haan wahi wala, chalo")]


async def timed(coro):
    t = time.perf_counter()
    out = await coro
    return out, (time.perf_counter() - t) * 1000


async def main():
    print(f"models: stt={config.SARVAM_STT_MODEL} tts={tts.MODEL} llm={config.GEMINI_MODEL}")
    for lang, line in LINES.items():
        wav, ms_tts = await timed(tts.synthesize(line, lang))
        (text, got), ms_stt = await timed(stt.transcribe(wav, "en"))
        print(f"tts {lang} {ms_tts:5.0f} ms {len(wav) // 1024} KB | stt {ms_stt:5.0f} ms -> {got} {text!r}")
    _, ms = await timed(tts.synthesize(LINES["en"], "en"))
    print(f"tts cache hit {ms:.1f} ms")
    for phase, text in INTENT:
        req = TurnReq(text=text, phase=phase, last_app_lines=["kahan jaana hai?"] if phase != "NAVIGATING" else [])
        try:
            out, ms = await timed(dialog.llm_intent(text, req, False, None))
        except llm.LLMUnavailable as e:
            out, ms = f"UNAVAILABLE {e}", 0
        print(f"llm {ms:5.0f} ms {phase:16} {text!r} -> {out}")
    resp, ms = await timed(dialog.handle(TurnReq(text="ISKCON mandir jaana hai", phase="IDLE")))
    print(f"handle {ms:.0f} ms -> {resp.intent} (geocode is agent A's, so a search_down reply is expected here)")


asyncio.run(main())
