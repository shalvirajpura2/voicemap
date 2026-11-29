"""dialog: fast path, addressee check, answers."""
import asyncio

import pytest

from app import dialog, landmarks, routing, store
from app.providers import llm
from app.schemas import Bridge, Candidate, Poi, Progress, Route, Step, StepText, TurnReq

# ---------------------------------------------------------------- fast path

FAST = [
    # english
    ("yes", "confirm", {}), ("ok let's go", "confirm", {}), ("no", "deny", {}),
    ("am I going the right way?", "on_route_check", {}), ("how far is it", "eta", {}),
    ("how long will it take", "eta", {}), ("say that again", "repeat", {}),
    ("which way at the flyover", "flyover_which_way", {}), ("stop navigation", "stop_navigation", {}),
    ("where am i", "where_am_i", {}), ("any petrol pump nearby", "whats_around", {"category": "fuel"}),
    ("is there an ATM", "whats_around", {"category": "atm"}), ("be quiet", "mute_voice", {}),
    ("speak in gujarati", "set_language", {"lang": "gu"}), ("what's next", "next_turn", {}),
    ("take me to ISKCON temple", "set_destination", {"query": "iskcon temple"}),
    ("the second one", "confirm", {"choice": 2}),
    # hindi, devanagari + hinglish
    ("हाँ", "confirm", {}), ("haan ji chalo", "confirm", {}), ("nahi", "deny", {}), ("नहीं भाई", "deny", {}),
    ("sahi raste pe hoon?", "on_route_check", {}), ("सही जा रहे हैं ना", "on_route_check", {}),
    ("kitna door hai", "eta", {}), ("अभी कितना दूर है", "eta", {}), ("phir se bolo", "repeat", {}),
    ("flyover ke upar jaana hai ya niche", "flyover_which_way", {}), ("navigation band karo", "stop_navigation", {}),
    ("band karo", "stop_navigation", {}), ("main kahan hoon", "where_am_i", {}), ("हम कहाँ हैं", "where_am_i", {}),
    ("paas mein hospital hai kya", "whats_around", {"category": "hospital"}),
    ("kya hai aas paas", "whats_around", {"category": None}), ("toilet kahan milega", "whats_around", {"category": "toilets"}),
    ("hindi mein bolo", "set_language", {"lang": "hi"}), ("kam bolo", "quiet", {}),
    ("chup ho jao", "mute_voice", {}), ("mute", "mute_voice", {}), ("ચૂપ થઈ જા", "mute_voice", {}),
    ("आवाज़ बंद करो", "mute_voice", {}), ("unmute", "unmute_voice", {}), ("bolna shuru karo", "unmute_voice", {}),
    ("બોલવાનું ચાલુ કર", "unmute_voice", {}), ("where am i going", "destination_info", {}),
    ("kahan ja rahe hain", "destination_info", {}), ("ક્યાં જઈ રહ્યા છીએ", "destination_info", {}),
    ("ISKCON mandir jaana hai", "set_destination", {"query": "iskcon mandir"}),
    ("mujhe kalupur station jana hai", "set_destination", {"query": "kalupur station"}),
    ("मुझे कांकरिया जाना है", "set_destination", {"query": "कांकरिया"}), ("पहला वाला", "confirm", {"choice": 1}),
    # gujarati, script + romanized
    ("હા", "confirm", {}), ("ha barabar", "confirm", {}), ("ના", "deny", {}), ("nako", "deny", {}),
    ("ketlu dur che", "eta", {}), ("કેટલું દૂર છે", "eta", {}), ("barabar chhu ne?", "on_route_check", {}),
    ("હું સાચા રસ્તે છું?", "on_route_check", {}), ("fari bolo", "repeat", {}), ("ફરીથી બોલો", "repeat", {}),
    ("ફ્લાયઓવર ઉપર જવાનું?", "flyover_which_way", {}), ("navigation bandh karo", "stop_navigation", {}),
    ("હું ક્યાં છું", "where_am_i", {}), ("kya chhu", "where_am_i", {}),
    ("shu che aaju baju", "whats_around", {"category": None}),
    ("નજીકમાં પેટ્રોલ પંપ છે?", "whats_around", {"category": "fuel"}), ("ગુજરાતીમાં બોલો", "set_language", {"lang": "gu"}),
    ("gujarati ma bolo", "set_language", {"lang": "gu"}), ("iskcon mandir javu che", "set_destination", {"query": "iskcon mandir"}),
    ("ઇસ્કોન મંદિર જવું છે", "set_destination", {"query": "ઇસ્કોન મંદિર"}), ("બીજું", "confirm", {"choice": 2}),
]


@pytest.mark.parametrize("text,intent,slots", FAST)
def test_fast_path(text, intent, slots):
    got = dialog.fast_path(text)
    assert got is not None, text
    assert got[0] == intent, text
    for k, v in slots.items():
        assert got[1].get(k) == v, (text, got)


@pytest.mark.parametrize("text", ["haan bhai main pahunch gaya, bas paanch minute", "mummy ko call karo",
                                  "kal office mein meeting hai", "aaje jamvanu shu che", "AC band karo",
                                  "I know right", "gana chalao yaar"])
def test_fast_path_ignores_chatter(text):
    assert dialog.fast_path(text) is None


@pytest.mark.parametrize("text,clean,named", [("chiku kitna door hai", "kitna door hai", True),
                                              ("hey cheeku where am i", "where am i", True),
                                              ("चीकू, सही जा रहे हैं?", "सही जा रहे हैं", True),
                                              ("ચીકુ કેટલું દૂર છે", "કેટલું દૂર છે", True),
                                              ("ok chikoo", "", True), ("chalo bhai", "chalo bhai", False)])
def test_strip_name(text, clean, named):
    assert dialog.strip_name(text) == (clean, named)


@pytest.mark.parametrize("text,lang", [("ISKCON mandir jaana hai", "hi"), ("ketlu dur che", "gu"),
                                       ("how far is it", "en"), ("कितना दूर है", "hi"), ("કેટલું દૂર છે", "gu")])
def test_detect_lang(text, lang):
    assert dialog.detect_lang(text, "en", "en") == lang

# ---------------------------------------------------------------- handle() with fakes


def step(i, at_m, type_="turn", modifier="left", landmark=None):
    return Step(i=i, at_m=at_m, type=type_, modifier=modifier, lat=23.0, lon=72.5, bearing_before=0,
                bearing_after=90, text=StepText(prepare=f"prepare {i}", approach=f"approach {i}"))


ROUTE = Route(route_id="r1", mode="car", provider="osm", distance_m=5000, duration_s=600,
              geometry=[(23.0, 72.5), (23.05, 72.5)], cum_m=[0, 5000],
              steps=[step(0, 0, "depart", None), step(1, 1200, "turn", "left"), step(2, 3000, "turn", "right"),
                     step(3, 5000, "arrive", None)],
              bridges=[Bridge(start_m=1500, end_m=1900, relation="on_route"),
                       Bridge(start_m=3500, end_m=3900, relation="beside_route")],
              pois=[Poi(name="HP petrol pump", kind="fuel", at_m=1400, offset_m=20, side="left"),
                    Poi(name="SBI ATM", kind="atm", at_m=1100, offset_m=10, side="right")])


def prog(at_m=1000, off_m=5, acc=8):
    return Progress(at_m=at_m, off_m=off_m, seg_i=0, step_i=1, speed_mps=10, heading=0, accuracy_m=acc,
                    lat=23.01, lon=72.5, t=0)


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    store.put(ROUTE)
    calls = {"llm": 0}

    async def geocode(query, near, lang):
        assert near is None or hasattr(near, "lat")  # real routing.geocode reads near.lat
        return {"iskcon temple": [Candidate(name="ISKCON Temple", lat=23.03, lon=72.51, dist_m=4200)],
                "kankaria": [Candidate(name="Kankaria Lake", lat=23.0, lon=72.6, dist_m=6100),
                             Candidate(name="Kankaria Zoo", lat=23.0, lon=72.6, dist_m=6400),
                             Candidate(name="Kankaria Railway Colony", lat=23.0, lon=72.6, dist_m=6900)]
                }.get(query.lower(), [])

    async def where(lat, lon, lang):
        return "You're on SG Highway, near Thaltej."

    async def around(route, at_m, category, lang):
        return route.pois

    monkeypatch.setattr(routing, "geocode", geocode)
    monkeypatch.setattr(routing, "where", where)
    monkeypatch.setattr(landmarks, "around", around)

    def set_llm(result):
        async def fake(system, user, schema, timeout):
            calls["llm"] += 1
            if isinstance(result, Exception):
                raise result
            return result
        monkeypatch.setattr(llm, "json_complete", fake)
    set_llm(llm.LLMUnavailable("none"))
    return set_llm, calls


def turn(text, phase="NAVIGATING", **kw):
    kw.setdefault("route_id", "r1" if phase == "NAVIGATING" else None)
    kw.setdefault("progress", prog() if phase == "NAVIGATING" else None)
    return asyncio.run(dialog.handle(TurnReq(text=text, phase=phase, **kw)))


def test_not_for_me_is_silent(fakes):
    set_llm, _ = fakes
    set_llm({"intent": "unknown", "slots": {}, "lang": "hi", "addressed": False})
    r = turn("haan mummy, main raste mein hoon, aata hoon")
    assert r.intent == "not_for_me" and r.reply is None and not r.actions


def test_name_forces_addressed(fakes):
    set_llm, _ = fakes
    set_llm({"intent": "not_for_me", "slots": {}, "lang": "en", "addressed": False})
    r = turn("chiku what's the weather")
    assert r.intent == "unknown" and r.reply


def test_name_alone_gets_a_prompt():
    r = turn("chiku")
    assert r.intent == "unknown" and r.reply.text == "yes, tell me." and r.expect_followup


def test_llm_failure_navigating_is_silent():
    r = turn("did you see that match yesterday")
    assert r.intent == "not_for_me" and r.reply is None


def test_llm_failure_idle_says_sorry_in_user_lang():
    r = turn("कुछ समझ नहीं आया भाई", phase="IDLE")
    assert r.intent == "unknown" and r.reply.lang == "hi" and "सुनाई" in r.reply.text


def test_fast_path_skips_llm(fakes):
    _, calls = fakes
    turn("kitna door hai")
    assert calls["llm"] == 0


def test_confirm_flow(fakes):
    set_llm, _ = fakes
    set_llm({"intent": "set_destination", "slots": {"query": "ISKCON Temple"}, "lang": "hi", "addressed": True})
    r = turn("ISKCON mandir jaana hai", phase="IDLE", position={"lat": 23.0, "lon": 72.5})
    assert r.intent == "set_destination" and r.expect_followup
    assert r.reply.lang == "hi" and "ISKCON Temple" in r.reply.text and "4.2 किलोमीटर" in r.reply.text
    cands = r.actions[0].candidates
    assert r.actions[0].type == "set_candidates" and len(cands) == 1
    r2 = turn("haan", phase="AWAITING_CONFIRM", candidates=cands)
    assert r2.intent == "confirm" and r2.actions[0].type == "start_route"
    assert r2.actions[0].destination.name == "ISKCON Temple"


def test_destination_without_llm_uses_raw_query():
    r = turn("take me to iskcon temple", phase="IDLE")
    assert "ISKCON Temple, 4.2 kilometres away" in r.reply.text


def test_several_candidates_read_out_then_pick_second(fakes):
    set_llm, _ = fakes
    set_llm({"intent": "set_destination", "slots": {"query": "Kankaria"}, "lang": "en", "addressed": True})
    r = turn("take me to kankaria", phase="IDLE")
    assert "first, Kankaria Lake" in r.reply.text and "second, Kankaria Zoo" in r.reply.text
    cands = r.actions[0].candidates
    r2 = turn("the second one", phase="AWAITING_CONFIRM", candidates=cands)
    assert r2.actions[0].destination.name == "Kankaria Zoo"


def test_nothing_found_asks_for_landmark():
    r = turn("take me to zzqx nagar", phase="IDLE")
    assert "landmark" in r.reply.text and r.expect_followup


def test_deny_goes_back_to_where_to():
    r = turn("nahi", phase="AWAITING_CONFIRM", candidates=[Candidate(name="x", lat=0, lon=0)])
    assert r.intent == "deny" and r.reply.lang == "hi" and r.actions[0].candidates == []


def test_bare_ok_while_driving_is_silent():
    assert turn("ok").reply is None


def test_on_route_yes():
    r = turn("am I on the right road", progress=prog(off_m=10))
    assert r.reply.text.startswith("yes, you're on the right road.")
    assert "in 200 metres, turn left" in r.reply.text


def test_on_route_no():
    r = turn("sahi raste pe hoon?", progress=prog(off_m=80))
    assert r.reply.lang == "hi" and "80 मीटर" in r.reply.text and "नया रास्ता" in r.reply.text


def test_gps_weak_prefix():
    r = turn("am I on the right road", progress=prog(acc=60))
    assert r.reply.text.startswith("GPS is weak right now")


def test_eta_math():
    r = turn("how far is it", progress=prog(at_m=2000))
    # 3000 m of 5000 m left -> 600 s * 0.6 = 6 minutes
    assert r.reply.text == "about 3 kilometres left, around 6 minutes."
    assert "બાકી" in turn("ketlu dur che", progress=prog(at_m=2000)).reply.text


def test_flyover_up_and_below():
    assert turn("flyover", progress=prog(at_m=1000)).reply.text == "in 500 metres, go up the flyover."
    assert "stay below" in turn("flyover", progress=prog(at_m=3000)).reply.text
    assert "no flyover" in turn("flyover", progress=prog(at_m=4200)).reply.text


def test_whats_around_filters_category():
    r = turn("any petrol pump nearby", progress=prog(at_m=1000))
    assert r.reply.text == "HP petrol pump in 400 metres on your left."


def test_petrol_pump_before_a_trip_searches(fakes):
    r = turn("petrol pump", phase="IDLE")
    assert r.intent == "set_destination" and "couldn't find" in r.reply.text


def test_where_am_i():
    assert turn("where am i").reply.text == "You're on SG Highway, near Thaltej."


def test_route_question_without_route():
    r = turn("how far is it", phase="IDLE")
    assert "haven't started" in r.reply.text


def test_actions():
    assert turn("stop navigation").actions[0].type == "stop_route"
    assert turn("gujarati ma bolo").actions[0].lang == "gu"
    assert turn("gujarati ma bolo").reply.lang == "gu"
    assert turn("kam bolo").actions[0].level == "quiet"
    assert turn("be quiet").actions[0].muted is True
    assert turn("bolna shuru karo").actions[0].muted is False
    r = turn("where am i going")
    assert r.intent == "destination_info" and r.reply.text.startswith("we're heading to")
    r = turn("phir se bolo")
    assert r.actions[0].type == "repeat_last" and r.reply is None


def test_llm_intent_navigating(fakes):
    set_llm, _ = fakes
    set_llm({"intent": "next_turn", "slots": {}, "lang": "en", "addressed": True})
    assert "turn left" in turn("so what do I do after this signal").reply.text


def test_builder_crash_is_not_a_500(monkeypatch):
    async def boom(*a):
        raise NotImplementedError("routing.where")
    monkeypatch.setattr(routing, "where", boom)
    r = turn("where am i")
    assert r.reply.text


def test_turn_endpoint_round_trip(fakes):
    from fastapi.testclient import TestClient
    from app.main import app
    set_llm, _ = fakes
    set_llm({"intent": "not_for_me", "slots": {}, "lang": "hi", "addressed": False})
    client = TestClient(app)
    silent = client.post("/api/turn", json={"text": "kal movie chalein?", "phase": "NAVIGATING"}).json()
    assert silent == {"intent": "not_for_me", "reply": None, "expect_followup": False, "actions": []}
    r = client.post("/api/turn", json={"text": "kitna door hai", "phase": "NAVIGATING", "route_id": "r1",
                                       "progress": prog(at_m=2000).model_dump()}).json()
    assert r["intent"] == "eta" and r["reply"]["lang"] == "hi"


def test_other_landmark_names_a_different_place(monkeypatch):
    from app import maps
    from app.maps.base import Place
    from app.schemas import Landmark
    ahead = [s for s in ROUTE.steps if s.at_m > prog().at_m and s.type not in ("depart", "continue")]
    used = "HP Petrol Pump"
    monkeypatch.setattr(ahead[0], "landmark", Landmark(name=used, kind="fuel", lat=23.0, lon=72.5, side="right",
                                                       position="before", dist_m=20))

    async def nearby(*a, **k):
        return [Place(name=used, kind="fuel", dist_m=10), Place(name="Shiv Mandir", kind="place_of_worship", dist_m=40)]
    monkeypatch.setattr(maps, "nearby", nearby)
    r = turn("can you give me any other landmark")
    assert r.intent == "other_landmark" and "Shiv Mandir" in r.reply.text


def test_small_talk_never_carries_directions(fakes):
    set_llm, _ = fakes
    set_llm({"intent": "chat", "slots": {"reply": "always happy to ride with you."}, "lang": "en", "addressed": True})
    assert turn("thank you yaar").reply.text == "always happy to ride with you."
    set_llm({"intent": "chat", "slots": {"reply": "turn left in 200 metres"}, "lang": "en", "addressed": True})
    assert "next turn" in turn("thanks").reply.text  # falls back to the help line
