"""Speech-to-text: sarvam | gemini (PLAN §5.7). Owner: agent C."""


async def transcribe(wav: bytes, lang_hint: str):
    """-> (text, lang in en|hi|gu). 4 s timeout."""
    raise NotImplementedError("stt.transcribe")
