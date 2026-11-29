"""providers with httpx.MockTransport: no network, no keys."""
import asyncio
import base64
import json

import httpx
import pytest

from app import config
from app.providers import llm, stt, tts


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def mock(monkeypatch):
    """mock(handler) installs a fake http client; returns the list of seen requests."""
    seen = []

    def install(handler):
        def wrapped(request):
            seen.append(request)
            return handler(request)
        monkeypatch.setattr(llm, "_client", httpx.AsyncClient(transport=httpx.MockTransport(wrapped)))
        return seen
    yield install
    monkeypatch.setattr(llm, "_client", None)


def gemini_reply(obj):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}}]})


def test_sarvam_stt_maps_lang(mock, monkeypatch):
    monkeypatch.setattr(config, "STT", "sarvam")
    seen = mock(lambda r: httpx.Response(200, json={"transcript": " कितना दूर है ", "language_code": "hi-IN",
                                                     "language_probability": 0.9}))
    assert run(stt.transcribe(b"RIFF", "en")) == ("कितना दूर है", "hi")
    req = seen[0]
    assert req.headers["api-subscription-key"] == config.SARVAM_API_KEY
    body = req.content.decode("utf-8", "ignore")
    assert 'name="language_code"' in body and "unknown" in body and config.SARVAM_STT_MODEL in body


@pytest.mark.parametrize("code,prob,hint,want", [("ta-IN", 0.9, "gu", "gu"), (None, None, "hi", "hi"),
                                                 ("en-IN", 0.3, "gu", "gu"), ("gu-IN", None, "xx", "gu"),
                                                 ("ta-IN", 0.9, "xx", "en")])
def test_sarvam_stt_falls_back_to_hint(mock, monkeypatch, code, prob, hint, want):
    monkeypatch.setattr(config, "STT", "sarvam")
    mock(lambda r: httpx.Response(200, json={"transcript": "x", "language_code": code,
                                             "language_probability": prob}))
    assert run(stt.transcribe(b"RIFF", hint))[1] == want


def test_sarvam_stt_error_raises(mock, monkeypatch):
    monkeypatch.setattr(config, "STT", "sarvam")
    mock(lambda r: httpx.Response(429, json={"error": {"message": "slow down"}}))
    with pytest.raises(httpx.HTTPStatusError):
        run(stt.transcribe(b"RIFF", "en"))


def test_gemini_stt_sends_inline_audio(mock, monkeypatch):
    monkeypatch.setattr(config, "STT", "gemini")
    seen = mock(lambda r: gemini_reply({"text": "કેટલું દૂર છે", "lang": "gu"}))
    assert run(stt.transcribe(b"RIFFdata", "en")) == ("કેટલું દૂર છે", "gu")
    part = json.loads(seen[0].content)["contents"][0]["parts"][0]
    assert base64.b64decode(part["inline_data"]["data"]) == b"RIFFdata"


def test_tts_decodes_and_caches(mock, monkeypatch):
    tts._cache.clear()
    wav = b"RIFF....WAVEfmt "
    seen = mock(lambda r: httpx.Response(200, json={"audios": [base64.b64encode(wav).decode()]}))
    assert run(tts.synthesize("आगे बाएँ", "hi")) == wav
    assert run(tts.synthesize("आगे बाएँ", "hi")) == wav
    assert len(seen) == 1
    body = json.loads(seen[0].content)
    assert body["language_code"] == "hi-IN" and body["model"] == tts.MODEL and body["speaker"] == tts.SPEAKERS[tts.MODEL]["hi"]
    assert tts.MODEL != "bulbul:v2"


def test_tts_lru_evicts_oldest(mock, monkeypatch):
    tts._cache.clear()
    monkeypatch.setattr(tts, "MAX", 2)
    mock(lambda r: httpx.Response(200, json={"audios": [base64.b64encode(b"w").decode()]}))
    for t in ["a", "b", "c"]:
        run(tts.synthesize(t, "en"))
    assert list(tts._cache) == [("b", "en"), ("c", "en")]


def test_gemini_json_complete(mock, monkeypatch):
    monkeypatch.setattr(config, "LLM", "gemini")
    seen = mock(lambda r: gemini_reply({"intent": "eta"}))
    assert run(llm.json_complete("sys", "how far", {"type": "OBJECT"}, 2.5)) == {"intent": "eta"}
    body = json.loads(seen[0].content)
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["generationConfig"]["responseSchema"] == {"type": "OBJECT"}
    assert body["systemInstruction"]["parts"][0]["text"] == "sys"
    assert config.GEMINI_MODEL in str(seen[0].url) and "key=" not in str(seen[0].url)


def test_ollama_json_complete(mock, monkeypatch):
    monkeypatch.setattr(config, "LLM", "ollama")
    seen = mock(lambda r: httpx.Response(200, json={"message": {"content": '{"intent": "quiet"}'}}))
    assert run(llm.json_complete("sys", "chup", {}, 2.5)) == {"intent": "quiet"}
    assert seen[0].url.path == "/api/chat" and json.loads(seen[0].content)["format"] == "json"


def test_llm_none_raises(monkeypatch):
    monkeypatch.setattr(config, "LLM", "none")
    with pytest.raises(llm.LLMUnavailable):
        run(llm.json_complete("s", "u", {}, 1))


@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(500, text="boom"),
    lambda r: httpx.Response(200, json={"candidates": []}),
    lambda r: gemini_reply("just a string"),
    lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow")),
])
def test_llm_failures_become_unavailable(mock, monkeypatch, handler):
    monkeypatch.setattr(config, "LLM", "gemini")
    mock(handler)
    with pytest.raises(llm.LLMUnavailable):
        run(llm.json_complete("s", "u", {}, 1))
