"""test_instructions: required cases in PLAN.md §10."""
import re

import pytest

from app.instructions import distance_words, render
from app.schemas import Landmark, Step, StepText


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


LANGS = ["en", "hi", "gu"]
TYPES = ["depart", "turn", "uturn", "continue", "fork", "ramp", "merge", "roundabout", "arrive"]
MODS = ["left", "right", "slight left", "slight right", "sharp left", "sharp right", "straight", None]
DEVA, GUJ = re.compile(r"[ऀ-ॿ]"), re.compile(r"[઀-૿]")


def mk(i=1, at=500, typ="turn", mod="left", **kw):
    return Step(i=i, at_m=at, type=typ, modifier=mod, lat=23.0, lon=72.5, bearing_before=0,
                bearing_after=90, text=StepText(prepare="", approach=""), **kw)


def fuel(side="right", position="before", name="HP"):
    return Landmark(name=name, kind="fuel", lat=23.0, lon=72.5, side=side, position=position, dist_m=20)


def right_script(line, lang):
    if lang == "en":
        return not DEVA.search(line) and not GUJ.search(line)
    own, other = (DEVA, GUJ) if lang == "hi" else (GUJ, DEVA)
    return bool(own.search(line)) and not other.search(line)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("typ", TYPES)
@pytest.mark.parametrize("mod", MODS)
def test_every_combo_speaks(lang, typ, mod):
    st = render(mk(typ=typ, mod=mod, exit=2 if typ == "roundabout" else None,
                   fallback_text="FALLBACK"), mk(i=2, at=2000), lang)
    for line in (st.prepare, st.approach):
        assert line.strip() and line != "FALLBACK"
        assert right_script(line, lang), line
        assert line.rstrip()[-1] in ".?!।"
        assert "chiku" not in line.lower() and "voicemap" not in line.lower()


@pytest.mark.parametrize("lang,side_word,turn_word", [
    ("en", "on your right", "turn left"),
    ("hi", "दाईं ओर", "बाएँ मुड़िए"),
    ("gu", "જમણી બાજુ", "ડાબે વળો"),
])
def test_landmark_clause_has_side(lang, side_word, turn_word):
    st = render(mk(landmark=fuel()), None, lang)
    assert "HP" in st.prepare and side_word in st.prepare and turn_word in st.prepare.lower()
    assert "HP" in st.approach


def test_landmark_examples_match_plan():
    s = mk(landmark=fuel())
    assert render(s, None, "en").prepare == "In 300 metres, after the HP petrol pump on your right, turn left."
    assert render(s, None, "hi").prepare == "300 मीटर बाद, दाईं ओर HP पेट्रोल पंप के बाद बाएँ मुड़िए।"
    assert render(s, None, "gu").prepare == "300 મીટર પછી, જમણી બાજુ HP પેટ્રોલ પંપ પછી ડાબે વળો."


def test_landmark_position_and_left_side():
    en = render(mk(landmark=fuel(side="left", position="after", name="Indian Oil Petrol Pump")), None, "en")
    assert "just before the Indian Oil Petrol Pump on your left" in en.prepare
    assert "petrol pump petrol pump" not in en.prepare.lower()
    assert "બાજુ" in render(mk(landmark=fuel(side="left", position="at")), None, "gu").prepare


def test_unnamed_petrol_pump():
    st = render(mk(landmark=fuel(name="")), None, "en")
    assert "after the petrol pump on your right" in st.prepare


def test_chaining_close_turns():
    near = mk(i=2, at=580, mod="right")
    assert render(mk(), near, "en").approach == "Turn left now, then immediately right."
    assert "फिर तुरंत दाएँ" in render(mk(), near, "hi").approach
    assert "પછી તરત જમણે" in render(mk(), near, "gu").approach
    assert "then" not in render(mk(), mk(i=2, at=700, mod="right"), "en").approach


def test_continue_line_only_for_long_legs():
    assert render(mk(road_name="SG Highway"), mk(i=2, at=2600), "en").continue_ == \
        "Keep going on SG Highway for 2.1 kilometres."
    assert render(mk(), mk(i=2, at=1200), "en").continue_ is None


@pytest.mark.parametrize("lang,up,below", [
    ("en", "go up the flyover", "stay below"),
    ("hi", "ऊपर", "नीचे"),
    ("gu", "ઉપર", "નીચે"),
])
def test_bridge_lines(lang, up, below):
    assert up in render(mk(bridge_hint="up"), None, lang).approach.lower()
    assert below in render(mk(typ="continue", mod="straight", bridge_hint="below"), None, lang).prepare.lower()


def test_roundabout_exit_and_arrive_side():
    assert "2nd exit" in render(mk(typ="roundabout", exit=2), None, "en").prepare
    assert "બીજો" in render(mk(typ="roundabout", exit=2), None, "gu").prepare
    assert render(mk(typ="arrive", mod="right"), None, "hi").approach == "आप पहुँच गए। आपकी मंज़िल दाईं ओर है।"


def test_unknown_maneuver_uses_provider_text():
    st = render(mk(typ="notification", mod=None, fallback_text="ડાબે વળો"), None, "gu")
    assert st.prepare == st.approach == "ડાબે વળો."
    assert render(mk(typ="turn", mod="sideways", fallback_text="x."), None, "en").prepare == "x."
    assert render(mk(typ="??", fallback_text=""), None, "hi").prepare  # still says something


def test_continue_key_serialises():
    assert "continue" in render(mk(), mk(i=2, at=3000), "en").model_dump(by_alias=True)
