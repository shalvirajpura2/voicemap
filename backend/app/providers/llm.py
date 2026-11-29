"""LLM JSON completion: gemini | ollama | none (PLAN §5.7). Owner: agent C."""


class LLMUnavailable(Exception):
    pass


async def json_complete(system: str, user: str, schema: dict, timeout: float) -> dict:
    """Raise LLMUnavailable when the provider is none or the call fails / times out."""
    raise NotImplementedError("llm.json_complete")
