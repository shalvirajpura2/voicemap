"""Step text in en/hi/gu (PLAN §5.5). Owner: agent B."""
from .schemas import Route, Step, StepText

UNITS = {
    "en": ("metres", "kilometre", "kilometres"),
    "hi": ("मीटर", "किलोमीटर", "किलोमीटर"),
    "gu": ("મીટર", "કિલોમીટર", "કિલોમીટર"),
}
# how people actually say these
KM_WORDS = {
    "hi": {1.5: "डेढ़", 2.5: "ढाई"},
    "gu": {1.5: "દોઢ", 2.5: "અઢી"},
}


def _round(x: float, to: int) -> int:
    return int(x / to + 0.5) * to  # half-up, python's round() is banker's


def distance_words(m: float, lang: str) -> str:
    metres, km1, kms = UNITS.get(lang, UNITS["en"])
    m = max(float(m or 0), 0.0)
    n = _round(m, 10) if m < 100 else _round(m, 50)
    if n < 1000:
        return f"{max(n, 10)} {metres}"
    km = _round(m, 100) / 1000
    word = KM_WORDS.get(lang, {}).get(km)
    if word:
        return f"{word} {kms}"
    return f"{km:g} {km1 if km == 1 else kms}"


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
