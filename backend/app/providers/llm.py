"""LLM JSON completion: gemini | ollama | none (PLAN §5.7). Owner: agent C."""
import json

import httpx

from .. import config

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_client = None  # shared by stt/tts too; tests swap in one with a MockTransport


class LLMUnavailable(Exception):
    pass


def http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(headers={"User-Agent": config.USER_AGENT})
    return _client


async def gemini(system: str, parts: list, schema: dict, timeout: float) -> dict:
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema,
                             "temperature": 0},
    }
    # thinking adds latency; 2.5 takes a budget, 3.x rejects that and takes a level instead
    body["generationConfig"]["thinkingConfig"] = ({"thinkingBudget": 0} if config.GEMINI_MODEL.startswith("gemini-2")
                                                  else {"thinkingLevel": "minimal"})
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    r = await http().post(GEMINI_URL.format(model=config.GEMINI_MODEL), json=body, timeout=timeout,
                          headers={"x-goog-api-key": config.GEMINI_API_KEY})
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])


async def _ollama(system: str, user: str, schema: dict, timeout: float) -> dict:
    body = {"model": config.OLLAMA_MODEL, "format": "json", "stream": False,
            "options": {"temperature": 0},
            "messages": [{"role": "system", "content": f"{system}\nJSON schema: {json.dumps(schema)}"},
                         {"role": "user", "content": user}]}
    r = await http().post(f"{config.OLLAMA_URL}/api/chat", json=body, timeout=timeout)
    r.raise_for_status()
    return json.loads(r.json()["message"]["content"])


async def json_complete(system: str, user: str, schema: dict, timeout: float) -> dict:
    """Raise LLMUnavailable when the provider is none or the call fails / times out."""
    try:
        if config.LLM == "gemini":
            out = await gemini(system, [{"text": user}], schema, timeout)
        elif config.LLM == "ollama":
            out = await _ollama(system, user, schema, timeout)
        else:
            raise LLMUnavailable("no llm provider")
    except LLMUnavailable:
        raise
    except Exception as e:  # timeout, http error, bad json: all mean "no llm this turn"
        raise LLMUnavailable(f"{config.LLM}: {type(e).__name__}") from e
    if not isinstance(out, dict):
        raise LLMUnavailable("llm returned non-object json")
    return out
