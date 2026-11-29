"""Step text in en/hi/gu (PLAN §5.5). Owner: agent B."""
from .schemas import Route, Step, StepText


def distance_words(m: float, lang: str) -> str:
    raise NotImplementedError("instructions.distance_words")


def render(step: Step, next_step, lang: str) -> StepText:
    """Template lines, landmark-first. Never fails: unknown maneuver -> step.fallback_text."""
    raise NotImplementedError("instructions.render")


def validate(polished: str, step: Step, lang: str, stage: str) -> bool:
    """A polished line must keep the direction word, landmark name and distance number."""
    raise NotImplementedError("instructions.validate")


async def polish(route: Route, lang: str) -> Route:
    """Optional LLM polish, 5 s budget, validator-gated."""
    raise NotImplementedError("instructions.polish")


async def rephrase(route: Route, lang: str) -> list:
    """For GET /api/route/{id}/text: [{i, text: StepText}] in a new language."""
    raise NotImplementedError("instructions.rephrase")
