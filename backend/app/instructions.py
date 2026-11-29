"""Step text in en/hi/gu (PLAN §5.5). Owner: agent B."""
import re
from typing import Optional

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


PREPARE_M = 300   # nominal; the announcer re-words the distance live
CHAIN_M = 120
CONTINUE_M = 1000

TYPES = {"depart", "turn", "uturn", "continue", "fork", "ramp", "merge", "roundabout", "arrive"}
TYPE_ALIASES = {
    "u-turn": "uturn", "u turn": "uturn", "end of road": "turn", "new name": "continue",
    "on ramp": "ramp", "off ramp": "ramp", "rotary": "roundabout", "roundabout turn": "roundabout",
    "exit roundabout": "roundabout", "keep": "fork",
}
MODS = {"left", "right", "slight left", "slight right", "sharp left", "sharp right", "straight", None}

# per lang: turn phrases, short turn words (for chaining), and the rest of the maneuvers.
# L/R in templates = the side word for that lang.
T = {
    "en": {
        "turn": {"left": "turn left", "right": "turn right", "slight left": "take a slight left",
                 "slight right": "take a slight right", "sharp left": "take a sharp left",
                 "sharp right": "take a sharp right", "straight": "go straight", None: "go straight"},
        "short": {"left": "left", "right": "right", "slight left": "slightly left",
                  "slight right": "slightly right", "sharp left": "sharp left",
                  "sharp right": "sharp right", "straight": "straight", None: "straight"},
        "side": {"left": "left", "right": "right"},      # keep left
        "lmside": {"left": "on your left", "right": "on your right"},
        "continue": ("keep {S}", "continue straight"),
        "fork": ("keep {S} at the fork", "keep straight at the fork"),
        "ramp": ("take the ramp on the {S}", "take the ramp ahead"),
        "merge": ("merge {S} onto the main road", "merge onto the main road"),
        "rb_exit": "take the {N} exit at the roundabout",
        "rb": ("turn {S} at the roundabout", "go straight through the roundabout"),
        "uturn": "make a U-turn when safe",
        "arrive_pre": ("your destination will be on your {S}", "you'll reach your destination"),
        "arrive_now": ("You have arrived. Your destination is on your {S}.", "You have arrived."),
        "depart": ("Let's go. Head out along {R}.", "Let's go. Head out along this road."),
        "prepare": "In {D}, {L}{A}.",
        "approach": "{A} now{L}{C}.",
        "now": "{A}{C}.",
        "chain": ", then immediately {X}",
        "lm_pre": {"before": "after the {X} {S}, ", "after": "just before the {X} {S}, ",
                   "at": "at the {X} {S}, "},
        "lm_app": {"before": ", just after the {X}", "after": ", just before the {X}",
                   "at": ", right at the {X}"},
        "bridge": {"up": "go up the flyover",
                   "below": "stay below on the service road, don't take the flyover"},
        "then": "Then {B}.",
        "cont": ("Keep going on {R} for {D}.", "Keep going on this road for {D}."),
        "follow": "Follow the road.",
        "fuel": "petrol pump",
    },
    "hi": {
        "turn": {"left": "बाएँ मुड़िए", "right": "दाएँ मुड़िए", "slight left": "हल्का बाएँ लीजिए",
                 "slight right": "हल्का दाएँ लीजिए", "sharp left": "एकदम बाएँ मुड़िए",
                 "sharp right": "एकदम दाएँ मुड़िए", "straight": "सीधे चलिए", None: "सीधे चलिए"},
        "short": {"left": "बाएँ", "right": "दाएँ", "slight left": "हल्का बाएँ",
                  "slight right": "हल्का दाएँ", "sharp left": "एकदम बाएँ",
                  "sharp right": "एकदम दाएँ", "straight": "सीधे", None: "सीधे"},
        "side": {"left": "बाईं", "right": "दाईं"},
        "lmside": {"left": "बाईं ओर", "right": "दाईं ओर"},
        "continue": ("{S} तरफ़ ही रहिए", "सीधे चलते रहिए"),
        "fork": ("{T} वाला रास्ता लीजिए", "सीधे वाला रास्ता लीजिए"),
        "ramp": ("{T} वाला रैंप लीजिए", "आगे वाला रैंप लीजिए"),
        "merge": ("{T} होकर मेन रोड पर आ जाइए", "मेन रोड पर आ जाइए"),
        "rb_exit": "गोल चक्कर से {N} रास्ता लीजिए",
        "rb": ("गोल चक्कर से {T} मुड़िए", "गोल चक्कर से सीधे निकलिए"),
        "uturn": "मौका देखकर यू-टर्न ले लीजिए",
        "arrive_pre": ("आपकी मंज़िल {S} ओर आएगी", "आपकी मंज़िल आ जाएगी"),
        "arrive_now": ("आप पहुँच गए। आपकी मंज़िल {S} ओर है।", "आप पहुँच गए।"),
        "depart": ("चलिए, निकलते हैं। {R} पर आगे बढ़िए।", "चलिए, निकलते हैं। सीधे आगे बढ़िए।"),
        "prepare": "{D} बाद, {L}{A}।",
        "approach": "{L}अब {A}{C}।",
        "now": "{A}{C}।",
        "chain": ", फिर तुरंत {X}",
        "lm_pre": {"before": "{S} {X} के बाद ", "after": "{S} {X} से पहले ",
                   "at": "{S} {X} के पास "},
        "lm_app": {"before": "{X} के ठीक बाद, ", "after": "{X} से ठीक पहले, ",
                   "at": "{X} के पास, "},
        "bridge": {"up": "फ्लाईओवर के ऊपर चढ़ जाइए",
                   "below": "नीचे सर्विस रोड पर ही रहिए, फ्लाईओवर पर मत चढ़िए"},
        "then": "फिर {B}।",
        "cont": ("{R} पर {D} तक सीधे चलते रहिए।", "इसी सड़क पर {D} तक सीधे चलते रहिए।"),
        "follow": "सड़क पर आगे चलते रहिए।",
        "fuel": "पेट्रोल पंप",
    },
    "gu": {
        "turn": {"left": "ડાબે વળો", "right": "જમણે વળો", "slight left": "થોડા ડાબે વળો",
                 "slight right": "થોડા જમણે વળો", "sharp left": "એકદમ ડાબે વળો",
                 "sharp right": "એકદમ જમણે વળો", "straight": "સીધા જાઓ", None: "સીધા જાઓ"},
        "short": {"left": "ડાબે", "right": "જમણે", "slight left": "થોડા ડાબે",
                  "slight right": "થોડા જમણે", "sharp left": "એકદમ ડાબે",
                  "sharp right": "એકદમ જમણે", "straight": "સીધા", None: "સીધા"},
        "side": {"left": "ડાબી", "right": "જમણી"},
        "lmside": {"left": "ડાબી બાજુ", "right": "જમણી બાજુ"},
        "continue": ("{S} બાજુ જ રહો", "સીધા જતા રહો"),
        "fork": ("{S} બાજુનો રસ્તો લો", "સીધો રસ્તો લો"),
        "ramp": ("{S} બાજુનો રેમ્પ લો", "આગળનો રેમ્પ લો"),
        "merge": ("{S} બાજુથી મેઈન રોડ પર આવી જાઓ", "મેઈન રોડ પર આવી જાઓ"),
        # gujarat calls roundabouts "circle"
        "rb_exit": "સર્કલ પરથી {N} રસ્તો લો",
        "rb": ("સર્કલ પરથી {T} વળો", "સર્કલ પરથી સીધા નીકળો"),
        "uturn": "મોકો જોઈને યુ-ટર્ન લઈ લો",
        "arrive_pre": ("તમારી મંઝિલ {S} બાજુ આવશે", "તમારી મંઝિલ આવી જશે"),
        "arrive_now": ("તમે પહોંચી ગયા. તમારી મંઝિલ {S} બાજુ છે.", "તમે પહોંચી ગયા."),
        "depart": ("ચાલો, નીકળીએ. {R} પર આગળ વધો.", "ચાલો, નીકળીએ. સીધા આગળ વધો."),
        "prepare": "{D} પછી, {L}{A}.",
        "approach": "{L}હવે {A}{C}.",
        "now": "{A}{C}.",
        "chain": ", પછી તરત {X}",
        "lm_pre": {"before": "{S} {X} પછી ", "after": "{S} {X} પહેલાં ", "at": "{S} {X} પાસે "},
        "lm_app": {"before": "{X} પછી તરત, ", "after": "{X} પહેલાં જ, ", "at": "{X} પાસે જ, "},
        "bridge": {"up": "ફ્લાયઓવર ઉપર ચઢી જાઓ",
                   "below": "નીચે સર્વિસ રોડ પર જ રહો, ફ્લાયઓવર પર ના ચઢશો"},
        "then": "પછી {B}.",
        "cont": ("{R} પર {D} સુધી સીધા જતા રહો.", "આ જ રસ્તે {D} સુધી સીધા જતા રહો."),
        "follow": "રસ્તા પર આગળ ચાલતા રહો.",
        "fuel": "પેટ્રોલ પંપ",
    },
}
ORD = {
    "hi": ["पहला", "दूसरा", "तीसरा", "चौथा", "पाँचवाँ", "छठा", "सातवाँ", "आठवाँ"],
    "gu": ["પહેલો", "બીજો", "ત્રીજો", "ચોથો", "પાંચમો", "છઠ્ઠો", "સાતમો", "આઠમો"],
}
FUEL_RE = re.compile(r"petrol|pump|fuel|पेट्रोल|પેટ્રોલ|cng", re.I)


def _ordinal(n: int, lang: str) -> str:
    if lang in ORD:
        return ORD[lang][n - 1] if 1 <= n <= 8 else f"{n}{'वाँ' if lang == 'hi' else 'મો'}"
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def _norm(step: Step):
    """-> (type, modifier) in our vocabulary, or None when we can't phrase it."""
    typ = (step.type or "").lower().replace("_", " ").replace("-", " ").strip()
    typ = TYPE_ALIASES.get(typ, typ.replace(" ", ""))
    mod = (step.modifier or "").lower().replace("_", " ").replace("-", " ").strip() or None
    if mod == "uturn":
        typ, mod = "uturn", None
    if typ not in TYPES or (mod not in MODS and typ not in ("uturn", "depart", "arrive")):
        return None
    return typ, mod


def _side(mod):
    return "left" if mod and "left" in mod else "right" if mod and "right" in mod else None


def _pick(pair, t, mod, **kw):
    side = _side(mod)
    tpl = pair[0] if side else pair[1]
    return tpl.format(S=t["side"][side] if side else "", T=t["short"][side] if side else "", **kw)


def _action(typ, mod, step: Step, t, lang):
    if typ == "turn":
        return t["turn"][mod]
    if typ == "uturn":
        return t["uturn"]
    if typ == "roundabout":
        if step.exit:
            return t["rb_exit"].format(N=_ordinal(step.exit, lang))
        return _pick(t["rb"], t, mod)
    if typ == "continue" and step.bridge_hint:
        return t["bridge"][step.bridge_hint]
    return _pick(t[typ], t, mod)


def _label(lm, t):
    if not lm:
        return None
    name = (lm.name or "").strip()
    if lm.kind == "fuel" and not FUEL_RE.search(name):
        return f"{name} {t['fuel']}".strip()
    return name or None


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _chain(step: Step, next_step, t, lang) -> str:
    if not next_step or next_step.at_m - step.at_m > CHAIN_M:
        return ""
    nm = _norm(next_step)
    if not nm or nm[0] in ("depart", "arrive") or (nm[0] == "continue" and not _side(nm[1])):
        return ""
    x = t["short"][nm[1]] if nm[0] == "turn" else _action(*nm, next_step, t, lang)
    return t["chain"].format(X=x)


def _fallback(step: Step, lang: str) -> StepText:
    fb = (step.fallback_text or "").strip() or T[lang]["follow"]
    if fb[-1] not in ".!?।":
        fb += "।" if lang == "hi" else "."  # tts needs the full stop
    return StepText(prepare=fb, approach=fb)


def _render(step: Step, next_step, lang: str, dist_m) -> StepText:
    nm = _norm(step)
    if nm is None:
        return _fallback(step, lang)
    typ, mod = nm
    t = T[lang]
    d = distance_words(dist_m if dist_m else PREPARE_M, lang)
    cont = None
    if next_step and typ != "arrive" and next_step.at_m - step.at_m > CONTINUE_M:
        rest = distance_words(next_step.at_m - step.at_m, lang)
        road = (step.road_name or step.road_ref or "").strip()
        cont = t["cont"][0 if road else 1].format(R=road, D=rest)

    if typ == "depart":
        road = (step.road_name or step.road_ref or "").strip()
        line = t["depart"][0 if road else 1].format(R=road)
        if step.bridge_hint:
            line += " " + t["then"].format(B=t["bridge"][step.bridge_hint])
        return StepText(prepare=line, approach=line, now=None, continue_=cont)
    if typ == "arrive":
        side = _side(mod)
        pre = t["prepare"].format(D=d, L="", A=_pick(t["arrive_pre"], t, mod))
        now = t["arrive_now"][0 if side else 1].format(S=t["side"][side] if side else "")
        return StepText(prepare=_cap(pre), approach=now, now=now)

    act = _action(typ, mod, step, t, lang)
    label = _label(step.landmark, t)
    lm = step.landmark
    pos = lm.position if lm and lm.position in ("before", "after", "at") else "at"
    lpre = t["lm_pre"][pos].format(X=label, S=t["lmside"][lm.side]) if label else ""
    lapp = t["lm_app"][pos].format(X=label) if label else ""
    chain = _chain(step, next_step, t, lang)
    pre = _cap(t["prepare"].format(D=d, L=lpre, A=act))
    app = _cap(t["approach"].format(L=lapp, A=act, C=chain))
    now = _cap(t["now"].format(A=act, C=chain))
    if lang == "en" and typ == "uturn":
        app = app.replace(" when safe now", " now, when it's safe")
    elif lang == "en" and "," in act:
        app = f"Now, {act}{lapp}{chain}."
    if step.bridge_hint and typ != "continue":
        b = " " + t["then"].format(B=t["bridge"][step.bridge_hint])
        pre, app = pre + b, app + b
    return StepText(prepare=pre, approach=app, now=now, continue_=cont)


def render(step: Step, next_step, lang: str, dist_m: Optional[float] = None) -> StepText:
    """Template lines, landmark-first. Never fails: unknown maneuver -> step.fallback_text."""
    lang = lang if lang in T else "en"
    try:
        return _render(step, next_step, lang, dist_m)
    except Exception:
        return _fallback(step, lang)


def validate(polished: str, step: Step, lang: str, stage: str) -> bool:
    """A polished line must keep the direction word, landmark name and distance number."""
    raise NotImplementedError("instructions.validate")


async def polish(route: Route, lang: str) -> Route:
    """Optional LLM polish, 5 s budget, validator-gated."""
    raise NotImplementedError("instructions.polish")


async def rephrase(route: Route, lang: str) -> list:
    """For GET /api/route/{id}/text: [{i, text: StepText}] in a new language."""
    raise NotImplementedError("instructions.rephrase")
