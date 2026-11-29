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
    assert "અને તરત જ જમણે" in render(mk(), near, "gu").approach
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


import asyncio

from app import instructions
from app.instructions import rephrase, validate
from app.schemas import Route


@pytest.mark.parametrize("lang,good,no_landmark,no_dist,wrong_dir", [
    ("en", "In 300 metres, once you pass the HP petrol pump on your right, turn left.",
     "In 300 metres, after the petrol pump on your right, turn left.",
     "Soon, after the HP petrol pump on your right, turn left.",
     "In 300 metres, after the HP petrol pump, turn.."),
    ("hi", "300 मीटर बाद, दाईं तरफ़ HP पेट्रोल पंप के बाद बाएं मुड़ जाइए।",
     "300 मीटर बाद, दाईं ओर पेट्रोल पंप के बाद बाएँ मुड़िए।",
     "थोड़ा आगे, दाईं ओर HP पेट्रोल पंप के बाद बाएँ मुड़िए।",
     "300 मीटर बाद, HP पेट्रोल पंप के बाद मुड़िए।"),
    ("gu", "300 મીટર પછી, જમણી બાજુના HP પેટ્રોલ પંપ પછી ડાબી બાજુ વળી જજો.",
     "300 મીટર પછી, જમણી બાજુ પેટ્રોલ પંપ પછી ડાબે વળો.",
     "થોડે આગળ, જમણી બાજુ HP પેટ્રોલ પંપ પછી ડાબે વળો.",
     "300 મીટર પછી, HP પેટ્રોલ પંપ પછી વળો."),
])
def test_validator(lang, good, no_landmark, no_dist, wrong_dir):
    s = mk(landmark=fuel())
    assert validate(good, s, lang, "prepare")
    assert not validate(no_landmark, s, lang, "prepare")
    assert not validate(no_dist, s, lang, "prepare")
    assert not validate(wrong_dir, s, lang, "prepare")


def test_validator_rejects_name_and_junk():
    s = mk(landmark=fuel())
    assert not validate("Chiku says turn left now, just after the HP petrol pump.", s, "en", "approach")
    assert not validate("", s, "en", "approach")
    assert not validate(None, s, "en", "approach")
    assert not validate("In 3000 metres, after the HP petrol pump on your right, turn left.", s, "en", "prepare")


def route(*steps):
    return Route(route_id="r1", mode="car", provider="osm", distance_m=3000, duration_s=400,
                 geometry=[(23.0, 72.5), (23.01, 72.5)], cum_m=[0, 1100], steps=list(steps))


def demo_route():
    steps = [mk(i=0, at=0, typ="depart", mod=None, road_name="SG Highway"),
             mk(i=1, at=400, landmark=fuel()),
             mk(i=2, at=480, mod="right"),
             mk(i=3, at=3000, typ="arrive", mod="left")]
    for k, s in enumerate(steps):
        s.text = instructions.render(s, steps[k + 1] if k + 1 < len(steps) else None, "en")
    return route(*steps)


def test_rephrase_keys_and_language():
    out = asyncio.run(rephrase(demo_route(), "gu"))
    assert [x["i"] for x in out] == [0, 1, 2, 3]
    for x in out:
        assert set(x["text"]) == {"prepare", "approach", "now", "continue"}
        assert GUJ.search(x["text"]["prepare"])
    assert "અને તરત જ જમણે" in out[1]["text"]["approach"]


def test_polish_without_llm_keeps_templates(monkeypatch):
    from app.providers import llm

    async def down(*a, **k):
        raise llm.LLMUnavailable()
    monkeypatch.setattr(llm, "json_complete", down)
    r = demo_route()
    assert asyncio.run(instructions.polish(r, "en")) == r


def test_polish_takes_only_valid_lines(monkeypatch):
    async def fake(system, user, schema, timeout):
        assert "Chiku" in system and "English" in system and timeout <= 5
        return {"lines": [
            {"i": 1, "prepare": "In 300 metres, once you pass the HP petrol pump on your right, turn left.",
             "approach": "Turn now."},                       # lost landmark + direction -> rejected
            {"i": 2, "prepare": "In 300 metres, make a right.", "approach": "Right now, take a right."},
        ]}
    import app.providers.llm as llm
    monkeypatch.setattr(llm, "json_complete", fake)
    r = demo_route()
    out = asyncio.run(instructions.polish(r, "en"))
    assert out.steps[1].text.prepare.startswith("In 300 metres, once you pass")
    assert out.steps[1].text.approach == r.steps[1].text.approach
    assert out.steps[2].text.prepare == "In 300 metres, make a right."
    assert out.steps[0].text == r.steps[0].text


def test_polish_times_out_quietly(monkeypatch):
    async def slow(*a, **k):
        await asyncio.sleep(10)
    import app.providers.llm as llm
    monkeypatch.setattr(llm, "json_complete", slow)
    monkeypatch.setattr(instructions, "POLISH_S", 0.05)
    r = demo_route()
    assert asyncio.run(instructions.polish(r, "hi")) == r
