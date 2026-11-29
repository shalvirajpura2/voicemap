"""test_instructions: required cases in PLAN.md §10."""
import pytest

from app.instructions import distance_words


@pytest.mark.parametrize("m,lang,want", [
    (0, "en", "10 metres"),
    (44, "en", "40 metres"),
    (45, "en", "50 metres"),
    (95, "en", "100 metres"),
    (310, "en", "300 metres"),
    (325, "en", "350 metres"),
    (300, "hi", "300 मीटर"),
    (300, "gu", "300 મીટર"),
    (980, "en", "1 kilometre"),
    (1049, "en", "1 kilometre"),
    (1230, "en", "1.2 kilometres"),
    (1500, "hi", "डेढ़ किलोमीटर"),
    (1480, "gu", "દોઢ કિલોમીટર"),
    (2500, "gu", "અઢી કિલોમીટર"),
    (2500, "en", "2.5 kilometres"),
    (12340, "hi", "12.3 किलोमीटर"),
])
def test_distance_rounding(m, lang, want):
    assert distance_words(m, lang) == want
