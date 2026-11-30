"""intents, the "was that for chiku?" check, and the answers."""
import difflib
import json
import re
import unicodedata

from . import config, landmarks, maps, routing, store
from .providers import llm
from .schemas import (ActSetCandidates, ActSetLang, ActSetVerbosity, ActSetVoice, ActSimple, ActStartRoute, Candidate, LatLon,
                      Reply, TurnReq, TurnResp)

INTENTS = ["set_destination", "confirm", "deny", "on_route_check", "next_turn", "flyover_which_way",
           "whats_around", "where_am_i", "eta", "repeat", "change_destination", "stop_navigation",
           "set_language", "quiet", "mute_voice", "unmute_voice", "destination_info", "other_landmark", "chat", "not_for_me", "unknown"]
LLM_TIMEOUT = 2.5
GPS_WEAK_M = 40
ON_ROUTE_M = 30

# ---------------------------------------------------------------- text helpers


def _chars(s: str) -> str:
    # nukta and chandrabindu vary a lot between stt engines, so fold them away
    s = unicodedata.normalize("NFC", s)  # nfc also splits precomposed ड़ into ड + nukta
    return s.replace("़", "").replace("઼", "").replace("ँ", "ं").replace("ઁ", "ં")


def norm(text: str) -> str:
    t = re.sub(r"['’‘]", "", _chars(text.lower()))
    t = re.sub(r"[.,!?;:\"()\[\]\-–—/।॥|]+", " ", t)
    return " ".join(t.split())


def rx(*alts: str):
    return re.compile(r"(?:^|\s)(?:" + "|".join(_chars(a) for a in alts) + r")(?=\s|$)")


NAMES = ["chiku", "chikoo", "cheeku", "chikku", "चीकू", "चिकू", "ચીકુ", "ચિકુ", "ચીકૂ"]
GREET = {"hey", "hi", "hello", "ok", "okay", "arre", "are", "oye", "o"}


def strip_name(text: str):
    """-> (text without the buddy name, named?). fuzzy on the first 3 tokens and the last one."""
    toks = norm(text).split()
    named = False
    for idx in [*range(min(3, len(toks))), len(toks) - 1]:
        if 0 <= idx < len(toks) and toks[idx] and max(difflib.SequenceMatcher(None, toks[idx], n).ratio() for n in NAMES) >= 0.75:
            toks[idx] = None
            named = True
    toks = [t for t in toks if t is not None]
    if named:
        while toks and toks[0] in GREET:
            toks.pop(0)
    return " ".join(toks), named


GU_MARK = {"che", "chhe", "chhu", "chu", "chhiye", "ketlu", "ketli", "ketlo", "javu", "jaavu", "jawu", "shu",
           "kyan", "nathi", "aaju", "baju", "ma", "pahelu", "biju", "kai", "valvanu", "aagal", "mane", "amne",
           "hatu", "bolo", "saachu", "sachu", "barabar", "nako", "lai", "karo", "fari", "pachhi", "thi", "javanu", "jaavanu", "valvu"}
HI_MARK = {"hai", "hoon", "hu", "hain", "kitna", "kitni", "kya", "kahan", "kaha", "sahi", "jaana", "jana",
           "nahi", "nahin", "haan", "mujhe", "mein", "raste", "rasta", "pe", "par", "kab", "kidhar", "aage",
           "agla", "phir", "dobara", "theek", "thik", "band", "batao", "hum", "chahiye", "aas", "paas", "kaun",
           "wala", "karo", "bolo", "le", "chalo", "door", "der", "galat", "jao", "jaao", "raho", "ruko"}


def detect_lang(text: str, stt_lang: str, settings_lang: str) -> str:
    if re.search(r"[઀-૿]", text):
        return "gu"
    if re.search(r"[ऀ-ॿ]", text):
        return "hi"
    toks = set(norm(text).split())
    gu, hi = len(toks & GU_MARK), len(toks & HI_MARK)
    if gu or hi:
        return "gu" if gu > hi else "hi" if hi > gu else (stt_lang if stt_lang in ("hi", "gu") else "hi")
    if len(toks) <= 2 and stt_lang in ("hi", "gu"):
        return stt_lang  # "haa", "ok" carry no language of their own
    if re.search(r"[a-z]", text.lower()):
        return "en"
    return stt_lang if stt_lang in config.LANGS else settings_lang

# ---------------------------------------------------------------- fast path tables


YES = set(_chars(w) for w in (
    "yes yeah yep yup ok okay okk sure haan han haa ha hanji haanji ji ho barabar chalo chal theek thik "
    "sahi right correct perfect done go start shuru proceed fine haa हां हा जी चलो ठीक सही हांजी "
    "હા હાં હો બરાબર ચાલો ઠીક સારું").split())
NO = set(_chars(w) for w in (
    "no nope nah nahi nahin nai na nako mat cancel not wrong नहीं नही ना मत गलत ના નહીં નહિ નથી nathi "
    "khotu ખોટું").split())
FILLER = set(_chars(w) for w in (
    "please pls plz hai he h che chhe let's lets let us do it karo kar de bhai ben ji kardo ho gaya jao "
    "jaiye yaar ne ya that the one this thanks thank you dhanyavad sir madam is it's its fine good "
    "है करो कर दो भाई छे છે કરો ભાઈ જાઓ wala wali vala vadu valu walu वाला वाली વાળું વાળો").split())
ORD = [(1, "first 1st pehla pehli pahla pahli pahela pehle pahelu pahelo paheli पहला पहली પહેલું પહેલો પહેલી"),
       (2, "second 2nd doosra dusra doosri dusri doosre dusre biju bijo biji दूसरा दूसरी બીજું બીજો બીજી"),
       (3, "third 3rd teesra tisra teesri tisri trijo triju triji तीसरा तीसरी ત્રીજું ત્રીજો ત્રીજી")]
ORD = {_chars(w): n for n, ws in ORD for w in ws.split()}

LANG_NAMES = [("en", rx(r"english\S*", "angrezi", "angreji", r"इंग्लिश\S*", r"अंग्रेजी\S*", r"અંગ્રેજી\S*",
                        r"ઇંગ્લિશ\S*")),
              ("hi", rx(r"hindi\S*", r"हिंदी\S*", r"हिन्दी\S*", r"હિન્દી\S*", r"હિંદી\S*")),
              ("gu", rx(r"gujarati\S*", r"gujrati\S*", r"गुजराती\S*", r"ગુજરાતી\S*"))]
SPEAK = rx("speak", "talk", "say", "bolo", "bol", "boliye", "bolie", "bolna", "mein", "me", "ma", "maa", "in",
           "language", "bhasha", "baat", "vaat", "में", r"बोल\S*", "भाषा", "माં", "માં", r"બોલ\S*", "ભાષા", "વાત")

STOP = rx(r"stop (?:the )?(?:navigation|navigating|route|directions)", r"end (?:the )?(?:navigation|route|trip)",
          r"cancel (?:the )?(?:navigation|route|trip)", r"navigation (?:band|bandh|stop|off|khatam)\S*",
          r"नेविगेशन बंद\S*", r"નેવિગેશન બંધ\S*")
STOP_BARE = re.compile(_chars(r"^(?:band|bandh|बंद|બંધ) (?:karo|kar do|kari do|kar dijiye|karo ji|kar|करो|कर दो|"
                              r"कर दीजिए|કરો|કરી દો|કર)$"))

CATS = [("fuel", rx(r"petrol(?: pump)?", "diesel", "fuel", "gas station", "cng", r"पेट्रोल\S*", "डीजल",
                    r"પેટ્રોલ\S*", "ડીઝલ")),
        ("atm", rx("atm", "a t m", "cash machine", "एटीएम", "એટીએમ")),
        ("hospital", rx(r"hospital\S*", "aspatal", "haspatal", "dawakhana", "davakhanu", "davakhana", "clinic",
                        "अस्पताल", "हॉस्पिटल", "दवाखाना", r"દવાખાન\S*", "હોસ્પિટલ", "હૉસ્પિટલ")),
        ("toilets", rx(r"toilets?", "washroom", "restroom", "bathroom", "loo", "shauchalay", "sauchalay", "शौचालय",
                       "टॉयलेट", "टोयलेट", "વોશરૂમ", "ટોઇલેટ", "ટોયલેટ", "શૌચાલય"))]
AROUND = rx(r"what'?s around", "what is around", r"anything (?:around|nearby)", "nearby", "near by", "near me",
            r"aas ?paas", r"aaju ?baju", "najik", "nazdeek", "nazdik", r"paas (?:me|mein)", "आसपास", "आस पास",
            "नजदीक", "આજુબાજુ", "આજુ બાજુ", "આસપાસ", "નજીક", r"kya hai aas ?paas", r"shu che aaju ?baju")
WHERE = rx("where am i", "where are we", r"what(?:s| is) this (?:place|area|road)",
           r"kaha+n? (?:hoon|hu|hun|hai hum|hain|par hain|pe hain|hu main)", r"(?:hum|main|mai) kaha+n?",
           r"ky?a+n? chh?u", r"ky?a+n? chh?iye", r"kaun ?si jagah", r"kon ?si jagah", r"kayi jagya",
           "कहां हूं", "कहां हूँ", "कहां हैं", "कहां हु", "हम कहां", "मैं कहां", "कौन सी जगह",
           "ક્યાં છું", "કયાં છું", "ક્યાં છુ", "કયાં છુ", "ક્યાં છીએ", "કયાં છીએ", "કઈ જગ્યા")
ETA = rx("how far", "how long", r"how much (?:longer|more|time|further|distance)",
         r"how many (?:minutes|km|kms|kilometres|kilometers)", r"when (?:will|do|shall) we (?:reach|get there|arrive)",
         r"time (?:left|remaining)", r"distance (?:left|remaining)", "eta",
         r"kitn[ae]e? (?:door|dur|time|der|samay|waqt)", r"kitni (?:door|dur|der)", r"kab (?:tak )?pa?hu?n?ch\S*",
         r"kab pohoch\S*", r"ketl[uoa]+ (?:door|dur|time|var|vaar|samay|km)", r"ketli (?:var|vaar)",
         r"kyare (?:pahonch|pohch|pahoch|pochi)\S*",
         "कितना दूर", "कितनी दूर", "कितना समय", "कितनी देर", "कितना टाइम", r"कब (?:तक )?पहुंच\S*",
         "કેટલું દૂર", "કેટલુ દૂર", "કેટલે દૂર", "કેટલી વાર", "કેટલો સમય", r"ક્યારે પહોંચ\S*")
FLYOVER = rx(r"fly ?overs?", r"over ?bridge", "bridge", "pul", "upar", "uper", "oopar", "niche", "neeche", "nichhe",
             "ऊपर", "उपर", "नीचे", "फ्लाईओवर", "फ्लायओवर", "पुल", "ब्रिज",
             "ઉપર", "નીચે", "ફ્લાયઓવર", "ફ્લાઈઓવર", "પુલ", "બ્રિજ")
ON_ROUTE = rx(r"right (?:way|road|direction|route|track|path)", r"correct (?:way|road|direction|route|path)",
              r"wrong (?:way|road|direction|route|turn)", r"on (?:the )?(?:right )?(?:track|route)",
              r"going (?:the )?right", r"sahi\S*", r"galat (?:raste|rasta|road|jagah|disha|turn)\S*",
              r"th?ee?k ja (?:raha|rahe|rahi)", r"barabar (?:chhu|chu|chiye|chhiye|jau|jaau|jaiye|jaie)",
              r"sa+ch[ou]", "correct",
              "सही", "ठीक जा", r"गलत (?:रास्त|रोड)\S*",
              r"સાચ\S*", r"બરાબર (?:છું|છુ|છીએ|જાઉં|જાઉ|જઈએ)", r"ખોટ\S* (?:રસ્ત|રોડ)\S*")
NEXT = rx("next turn", r"next (?:direction|instruction|step|move)", "which way", r"where (?:do|should) i turn",
          "where to turn", r"what(?:s| is) next", r"agla (?:mod|turn)", r"aage (?:kahan|kidhar|kaha)",
          r"kidhar (?:mudna|jana|turn)", "kis taraf", "kaun sa turn", r"kai (?:baju|taraf)", r"kya+n? val\S*",
          r"aagal (?:shu|kya)", "अगला मोड", "आगे कहां", r"किधर मुड\S*", "किस तरफ",
          "કઈ બાજુ", "કઈ તરફ", r"ક્યાં વળ\S*", r"કયાં વળ\S*", "આગળ શું")
REPEAT = rx("again", "repeat", "come again", "what did you say", "pardon", r"phir ?se", r"fir ?se", "dobara",
            "dubara", r"kya (?:bola|kaha)", r"fari\S*", r"phari\S*", r"shu kahyu", "फिर से", "फिरसे", "दोबारा",
            r"क्या (?:बोला|कहा)", r"ફરી\S*", "શું કહ્યું", "શુ કહ્યુ")
QUIET = rx("talk less", "speak less", "less talking", r"kam bol\S*", r"o?chh?u bol\S*", r"कम बोल\S*",
           r"ઓછું બોલ\S*", r"ઓછુ બોલ\S*")
# full silence: the rider just wants to ride, the screen carries on
MUTE = rx("be quiet", "quiet", "stop talking", "shut up", "silent", "silence", r"(?<!un)mute", "no voice",
          r"chup (?:raho|rahiye|ho ja\S*|kar|re|thai ja)", r"^chup$", "shant", "shaant", r"mat bol\S*",
          r"(?:awaa?z|avaa?j) (?:band|bandh)\S*", r"bol\S* (?:band|bandh)\S*",
          r"चुप (?:रहो|रहिए|हो\S*)", "^चुप$", "शांत", r"मत बोल\S*", r"आवाज़? बंद\S*", r"बोलना बंद\S*",
          "ચૂપ", "ચુપ", "શાંત", r"અવાજ બંધ\S*", r"બોલવાનું બંધ\S*", r"ના બોલ\S*")
UNMUTE = rx("unmute", "speak again", "talk again", "start talking", "voice on", "sound on", r"talk to me",
            r"(?:awaa?z|avaa?j) (?:chalu|on|shuru)\S*", r"bol\S* (?:chalu|shuru)\S*", r"wapas bolo",
            r"आवाज़? (?:चालू|ऑन)\S*", r"बोलना (?:शुरू|चालू)\S*", r"અવાજ ચાલુ\S*", r"બોલવાનું (?:ચાલુ|શરૂ)\S*")
OTHER_LM = rx(r"(?:other|another|different|any|one more|some) (?:landmark|sign|marker|place to look)",
              r"landmark", r"(?:koi )?(?:aur|dusr\S*|doosr\S*) (?:nishani|nishan|nishaani|landmark|jagah)",
              r"(?:biju|bijo|biji) (?:koi )?(?:nishani|nishan|landmark)", r"nishani", r"nishaani",
              r"(?:और|दूसर\S*) (?:निशानी|निशान|लैंडमार्क)", "निशानी", "लैंडमार्क",
              r"(?:બીજુ|બીજું|બીજો|બીજી) (?:કોઈ )?(?:નિશાની|લેન્ડમાર્ક)", "નિશાની", "લેન્ડમાર્ક")
DEST_INFO = rx(r"where (?:am i|are we) (?:going|headed|heading)", r"what(?:'?s| is) (?:my|the|our) destination",
               r"which (?:place|destination)", r"kaha+n? ja (?:rahe|raha|rahi)\S*", r"ky?a+n? ja(?:i|y)? ?(?:rahya|raheya|che|chhe|iye)\S*",
               r"manzil", r"destination (?:kya|kaun|shu|kai)\S*", "मंज़िल", "मंजिल", r"कहाँ जा रहे\S*", r"कहां जा रहे\S*",
               r"ક્યાં જઈ રહ્યા\S*", r"ક્યાં જઈએ\S*", r"કયાં જઈ રહ્યા\S*")

PRONOUN = r"(?:mujhe|muje|mereko|mere ko|humein|hame|hamein|hum|main|mai|i|mane|amne|ame|hu|मुझे|हमें|हम|મને|અમને|અમે|હું)"
DEST = [re.compile(_chars(p)) for p in (
    r"^(?:please )?(?:take me to|go to|navigate to|drive to|directions to|route to|i want to go to|i wanna go to|"
    r"let'?s go to|i need to go to|bring me to|show me the way to|how do i get to|how to (?:go|get) to) (.+)$",
    rf"^(?:{PRONOUN} )?(.+?) (?:jaana|jana|jaanaa) (?:hai|he|h|hain|tha|chahta hu|chahiye)$",
    rf"^(?:{PRONOUN} )?(.+?) (?:le chalo|lechalo|le chal|le jao|le chaliye|chalo|chaliye|chalna hai|pahunchana hai|pahuchna hai)$",
    rf"^(?:{PRONOUN} )?(.+?) (?:javu|jaavu|jawu|javanu|jaavanu) (?:che|chhe|chhu|hatu)$",
    rf"^(?:{PRONOUN} )?(.+?) (?:lai jao|lai chalo|lai jaa|lai lo)$",
    rf"^(?:{PRONOUN} )?(.+?) (?:जाना है|जाना हैं|जाना|ले चलो|चलो|चलिए|पहुंचना है)$",
    rf"^(?:{PRONOUN} )?(.+?) (?:જવું છે|જવુ છે|જાવું છે|જાવુ છે|જવું|લઈ જાઓ|લઇ જાઓ|લઈ ચાલો|ચાલો)$",
)]
TRAIL = re.compile(_chars(r"\s+(?:please|pls|plz|ji|जी|જી)$"))


def fast_path(text: str):
    """Regex intents for en/hi/gu, no LLM. -> (intent, slots) or None."""
    t = norm(text)
    if not t:
        return None
    toks = t.split()

    for code, pat in LANG_NAMES:
        if pat.search(t) and (SPEAK.search(t) or len(toks) <= 2):
            return "set_language", {"lang": code}
    if STOP.search(t) or STOP_BARE.match(t):
        return "stop_navigation", {}

    words = set(toks)
    if words <= YES | NO | FILLER | {"na"}:
        if words & NO:
            return "deny", {}
        if words & YES:
            return "confirm", {}
    picks = [ORD[w] for w in toks if w in ORD]
    if picks and len(toks) <= 4 and set(toks) <= YES | FILLER | set(ORD):
        return "confirm", {"choice": picks[0]}

    for cat, pat in CATS:
        if pat.search(t):
            return "whats_around", {"category": cat}
    if AROUND.search(t):
        return "whats_around", {"category": None}
    for intent, pat in (("other_landmark", OTHER_LM), ("unmute_voice", UNMUTE), ("mute_voice", MUTE), ("destination_info", DEST_INFO),
                        ("where_am_i", WHERE), ("eta", ETA), ("flyover_which_way", FLYOVER),
                        ("on_route_check", ON_ROUTE), ("next_turn", NEXT), ("repeat", REPEAT), ("quiet", QUIET)):
        if pat.search(t):
            return intent, {}

    for pat in DEST:
        m = pat.match(t)
        if m:
            q = TRAIL.sub("", m.group(1)).strip()
            if q and q not in YES and not re.fullmatch(PRONOUN, q):
                return "set_destination", {"query": q}
    return None

# ---------------------------------------------------------------- reply templates


T = {
    "didnt_catch": ("sorry, I didn't catch that.", "माफ़ कीजिए, ठीक से सुनाई नहीं दिया।",
                    "માફ કરજો, બરાબર સંભળાયું નહીં."),
    "yes_q": ("yes, tell me.", "हां, बताइए।", "હા, બોલો."),
    "where_to": ("where do you want to go?", "कहां जाना है?", "ક્યાં જવું છે?"),
    "starting": ("okay, let's go.", "ठीक है, चलते हैं।", "સારું, ચાલો જઈએ."),
    "deny": ("okay. where to, then?", "ठीक है। तो कहां जाना है?", "સારું. તો ક્યાં જવું છે?"),
    "one_place": ("{name}, {dist} away. shall we go?", "{name}, {dist} दूर है। चलें?", "{name}, {dist} દૂર છે. જઈએ?"),
    "one_place_nodist": ("{name}. shall we go?", "{name}। चलें?", "{name}. જઈએ?"),
    "many": ("I found {n} places. {items}. which one?", "{n} जगहें मिलीं। {items}। कौन सी?",
             "{n} જગ્યા મળી. {items}. કઈ?"),
    "item": ("{ord}, {name}, {dist}", "{ord}, {name}, {dist}", "{ord}, {name}, {dist}"),
    "not_found": ("I couldn't find that. can you say a nearby landmark?",
                  "वह जगह नहीं मिली। आसपास का कोई लैंडमार्क बताइए?",
                  "એ જગ્યા ન મળી. નજીકનું કોઈ જાણીતું સ્થળ કહેશો?"),
    "search_down": ("I can't search right now. please try again in a moment.",
                    "अभी खोज नहीं हो पा रही, थोड़ी देर में फिर कहिए।",
                    "અત્યારે શોધી શકાતું નથી, થોડી વારમાં ફરી કહો."),
    "no_route": ("we haven't started a route yet. where do you want to go?",
                 "अभी कोई रास्ता शुरू नहीं हुआ है। कहां जाना है?",
                 "હજી કોઈ રસ્તો શરૂ નથી થયો. ક્યાં જવું છે?"),
    "no_fix": ("I don't have your location yet.", "अभी आपकी लोकेशन नहीं मिली है।", "હજી તમારું લોકેશન મળ્યું નથી."),
    "gps_weak": ("GPS is weak right now, please follow the road signs.",
                 "अभी GPS कमज़ोर है, सड़क के बोर्ड देखते रहिए।",
                 "અત્યારે GPS નબળું છે, રસ્તાના બોર્ડ જોતા રહો."),
    "on_route": ("yes, you're on the right road.", "हां, आप सही रास्ते पर हैं।", "હા, તમે સાચા રસ્તે છો."),
    "off_route": ("you're about {d} off the route. I'm finding a new way.",
                  "आप रास्ते से करीब {d} दूर हैं। नया रास्ता ढूंढा जा रहा है।",
                  "તમે રસ્તાથી આશરે {d} દૂર છો. નવો રસ્તો શોધું છું."),
    "next": ("next, in {d}, {move}{lm}.", "अगला, {d} बाद{lm} {move}।", "આગળ, {d} પછી{lm} {move}."),
    "lm": (" near {name}", " {name} के पास", " {name} પાસે"),
    "eta": ("about {d} left, around {t}.", "करीब {d} बाकी है, लगभग {t}।", "આશરે {d} બાકી છે, લગભગ {t}."),
    "almost": ("you're almost there.", "बस पहुंच ही गए।", "બસ, પહોંચી જ ગયા."),
    "fly_up": ("in {d}, go up the flyover.", "{d} बाद फ्लाईओवर के ऊपर जाइए।", "{d} પછી ફ્લાયઓવર પર ચઢી જાઓ."),
    "fly_below": ("in {d}, don't take the flyover, stay below on the service road.",
                  "{d} बाद फ्लाईओवर पर मत चढ़िए, नीचे सर्विस रोड पर रहिए।",
                  "{d} પછી ફ્લાયઓવર પર ન ચઢો, નીચે સર્વિસ રોડ પર રહો."),
    "fly_on": ("you're on the flyover now, stay on it.", "आप अभी फ्लाईओवर पर हैं, उसी पर चलते रहिए।",
               "તમે અત્યારે ફ્લાયઓવર પર છો, એના પર જ રહો."),
    "fly_under": ("stay below on the service road.", "नीचे सर्विस रोड पर ही रहिए।", "નીચે સર્વિસ રોડ પર જ રહો."),
    "fly_none": ("there's no flyover on your route in the next kilometre.",
                 "अगले एक किलोमीटर में आपके रास्ते पर कोई फ्लाईओवर नहीं है।",
                 "આગળના એક કિલોમીટરમાં તમારા રસ્તે કોઈ ફ્લાયઓવર નથી."),
    "poi": ("{name} in {d}{side}", "{d} बाद{side} {name}", "{d} પછી{side} {name}"),
    "poi_behind": ("{name} just behind you", "{name} ठीक पीछे", "{name} બસ પાછળ"),
    "poi_none": ("I don't see {cat} on the road ahead.", "आगे रास्ते पर {cat} नहीं दिख रहा।",
                 "આગળ રસ્તા પર {cat} દેખાતું નથી."),
    "stopped": ("okay, navigation stopped.", "ठीक है, नेविगेशन बंद कर दिया।", "સારું, નેવિગેશન બંધ કર્યું."),
    "lang_set": ("okay, I'll speak English now.", "ठीक है, अब हिंदी में बात करते हैं।",
                 "સારું, હવે ગુજરાતીમાં વાત કરીએ."),
    "muted": ("okay, riding in silence. say 'talk to me' when you want me back.",
              "ठीक है, अब चुप रहूँगी। वापस सुनना हो तो कहिए, बोलना शुरू करो।",
              "સારું, હવે ચૂપ રહીશ. પાછું સાંભળવું હોય તો કહો, બોલવાનું ચાલુ કરો."),
    "unmuted": ("i'm back.", "मैं वापस आ गई।", "હું પાછી આવી ગઈ."),
    "heading_to": ("we're heading to {name}. {d} to go, about {t}.", "हम {name} जा रहे हैं। {d} बाकी, लगभग {t}।",
                   "આપણે {name} જઈ રહ્યા છીએ. {d} બાકી, લગભગ {t}."),
    "other_lm": ("sure, also look for {name} near the next turn.", "ज़रूर, अगले मोड़ के पास {name} भी दिखेगा।",
                 "હા, આગળના વળાંક પાસે {name} પણ દેખાશે."),
    "no_other_lm": ("that's the only clear landmark there. just {move} in {d}.",
                    "वहाँ बस यही साफ़ निशानी है। {d} बाद {move}।", "ત્યાં બસ આ જ સાફ નિશાની છે. {d} પછી {move}."),
    "help": ("i can tell you the next turn, a landmark to look for, how far it is, or what's nearby. just ask.",
             "मैं अगला मोड़, कोई निशानी, कितना दूर है, या आसपास क्या है, बता सकती हूँ। बस पूछिए।",
             "હું આગળનો વળાંક, કોઈ નિશાની, કેટલું દૂર છે, કે આજુબાજુ શું છે, કહી શકું. બસ પૂછો."),
    "quiet": ("okay, I'll only speak at the turns.", "ठीक है, अब सिर्फ़ मोड़ों पर ही बताया जाएगा।",
              "સારું, હવે ફક્ત વળાંક પર જ બોલીશ."),
}
LI = {"en": 0, "hi": 1, "gu": 2}
SIDE = {"left": (" on your left", " बाईं ओर", " ડાબી બાજુ"), "right": (" on your right", " दाईं ओर", " જમણી બાજુ")}
ORDW = (("first", "second", "third"), ("पहला", "दूसरा", "तीसरा"), ("પહેલી", "બીજી", "ત્રીજી"))
CAT_WORD = {"fuel": ("a petrol pump", "कोई पेट्रोल पंप", "કોઈ પેટ્રોલ પંપ"), "atm": ("an ATM", "कोई ATM", "કોઈ ATM"),
            "hospital": ("a hospital", "कोई अस्पताल", "કોઈ હોસ્પિટલ"), "toilets": ("a toilet", "कोई शौचालय", "કોઈ શૌચાલય"),
            None: ("anything useful", "कोई खास जगह", "કોઈ ખાસ જગ્યા")}
CAT_QUERY = {"fuel": "petrol pump", "atm": "atm", "hospital": "hospital", "toilets": "public toilet"}
MOVE = {
    "left": ("turn left", "बाएं मुड़िए", "ડાબે વળો"), "right": ("turn right", "दाएं मुड़िए", "જમણે વળો"),
    "slight left": ("keep slightly left", "हल्का बाएं रहिए", "થોડું ડાબે રહો"),
    "slight right": ("keep slightly right", "हल्का दाएं रहिए", "થોડું જમણે રહો"),
    "sharp left": ("turn sharp left", "तेज़ बाएं मुड़िए", "તીવ્ર ડાબે વળો"),
    "sharp right": ("turn sharp right", "तेज़ दाएं मुड़िए", "તીવ્ર જમણે વળો"),
    "straight": ("go straight", "सीधे चलिए", "સીધા જાઓ"),
    "uturn": ("make a U-turn when safe", "सुरक्षित हो तो यू-टर्न लीजिए", "સલામત હોય ત્યારે યુ-ટર્ન લો"),
    "roundabout": ("take exit {exit} at the roundabout", "गोल चक्कर से {exit} नंबर एग्ज़िट लीजिए",
                   "સર્કલ પરથી {exit} નંબરનો એક્ઝિટ લો"),
    "arrive": ("you'll reach your destination", "आपकी मंज़िल आ जाएगी", "તમારું સ્થળ આવી જશે"),
}


def t(key: str, lang: str, **kw) -> str:
    return T[key][LI[lang]].format(**kw)


def dist(m: float, lang: str) -> str:
    m = max(0.0, m)
    if m < 1000:
        n = int(round(m / (10 if m < 100 else 50)) * (10 if m < 100 else 50))
        return f"{max(n, 10)} " + ("metres", "मीटर", "મીટર")[LI[lang]]
    km = f"{m / 1000:.1f}".removesuffix(".0")
    return f"{km} " + ("kilometre" if km == "1" else "kilometres", "किलोमीटर", "કિલોમીટર")[LI[lang]]


def duration(s: float, lang: str) -> str:
    mins = max(1, round(s / 60))
    h, mm = divmod(mins, 60)
    unit_m = ("minutes" if mins != 1 else "minute", "मिनट", "મિનિટ")[LI[lang]]
    if not h:
        return f"{mins} {unit_m}"
    unit_h = ("hour" if h == 1 else "hours", "घंटे", "કલાક")[LI[lang]]
    return f"{h} {unit_h}" + (f" {mm} {('minutes', 'मिनट', 'મિનિટ')[LI[lang]]}" if mm else "")


def move_words(step, lang: str) -> str:
    mod = (step.modifier or "").lower()
    key = ("arrive" if step.type == "arrive" else "roundabout" if step.type in ("roundabout", "rotary") and step.exit
           else "uturn" if step.type == "uturn" or "uturn" in mod or "u-turn" in mod else mod)
    words = MOVE.get(key) or MOVE.get(mod.split()[-1] if mod else "straight", MOVE["straight"])
    return words[LI[lang]].format(exit=step.exit)

# ---------------------------------------------------------------- llm intent + addressee check


SYSTEM = """You route spoken requests for a navigation assistant used in India while driving.
The user may speak English, Hindi, Gujarati or a mix, in any script.
Return JSON {{"intent", "slots": {{"query", "choice", "category", "lang"}}, "lang", "addressed"}}.
intent is one of {intents}.
For set_destination/change_destination, put the place in slots.query in English/Latin script
("ઇસ્કોન મંદિર" -> "ISKCON Temple"), and add the city if implied (default city: {city}).
slots.choice is 1-based when the user picks one of several offered places. slots.category is one of
fuel, atm, hospital, toilets or null. slots.lang is the language the user asks the assistant to speak.
lang is the language the user spoke: en, hi or gu.
addressed: is the speaker asking the navigation assistant about the trip, or talking to someone else,
on a phone call, or singing? During IDLE or AWAITING_CONFIRM speech is addressed unless clearly
unrelated (a phone call, a song). During NAVIGATING, when unsure, addressed=false and intent=not_for_me,
because a wrong answer is worse than silence while driving. If named is true the user called the
assistant by name, so addressed=true.
last_app_lines are the assistant's last spoken lines; a short reply right after a question is addressed.
Anything phrased to an assistant ("can you", "tell me", "kya tum", "bata", "kaho") about the trip, the road,
landmarks, places or the assistant itself is addressed. other_landmark: the user wants a different landmark
for the next turn. chat: thanks, greetings, "who are you" and other small talk aimed at the assistant; put a
short warm reply (max 15 words, in lang, no directions, no numbers, never say a name) in slots.reply,
spoken by a woman: in Hindi and Gujarati always use feminine first-person forms (e.g. सकती, आ गई, પાછી),
written in Devanagari for hi and Gujarati script for gu.
unknown: addressed to the assistant but nothing above fits, including things it can't do
("play music", "call mummy" said to the assistant); never use not_for_me for those."""

SCHEMA = {"type": "OBJECT", "required": ["intent", "slots", "lang", "addressed"], "properties": {
    "intent": {"type": "STRING", "enum": INTENTS},
    "slots": {"type": "OBJECT", "properties": {
        "query": {"type": "STRING", "nullable": True},
        "choice": {"type": "INTEGER", "nullable": True},
        "category": {"type": "STRING", "nullable": True, "enum": ["fuel", "atm", "hospital", "toilets"]},
        "lang": {"type": "STRING", "nullable": True, "enum": ["en", "hi", "gu"]},
        "reply": {"type": "STRING", "nullable": True}}},
    "lang": {"type": "STRING", "enum": ["en", "hi", "gu"]},
    "addressed": {"type": "BOOLEAN"}}}


async def llm_intent(text: str, req: TurnReq, named: bool, route) -> dict:
    nxt = None
    if route and req.progress and req.progress.step_i < len(route.steps):
        nxt = move_words(route.steps[req.progress.step_i], "en")
    user = json.dumps({"text": text, "phase": req.phase, "settings_lang": req.settings_lang, "named": named,
                       "last_app_lines": req.last_app_lines[-2:], "next_step": nxt}, ensure_ascii=False)
    system = SYSTEM.format(intents=", ".join(INTENTS), city=config.DEFAULT_CITY)
    return await llm.json_complete(system, user, SCHEMA, LLM_TIMEOUT)

# ---------------------------------------------------------------- answer builders


class Ctx:
    def __init__(self, req: TurnReq, lang: str, slots: dict):
        self.req, self.lang, self.slots = req, lang, slots
        self.route = store.get(req.route_id) if req.route_id else None
        self.p = req.progress

    def resp(self, intent, key=None, text=None, followup=False, actions=(), **kw):
        text = text if text is not None else (t(key, self.lang, **kw) if key else None)
        return TurnResp(intent=intent, reply=Reply(text=text, lang=self.lang) if text else None,
                        expect_followup=followup, actions=list(actions))

    def weak(self, text: str) -> str:
        acc = self.p.accuracy_m if self.p else None
        return f"{t('gps_weak', self.lang)} {text}" if acc is not None and acc > GPS_WEAK_M else text

    def here(self):
        if self.p:
            return self.p.lat, self.p.lon
        if self.req.position:
            return self.req.position.lat, self.req.position.lon
        return None


def _strong(query: str, name: str) -> bool:
    q = query.lower().replace(config.DEFAULT_CITY.lower(), "").strip(" ,")
    n = name.lower()
    return bool(q) and (q in n or n in q or difflib.SequenceMatcher(None, q, n).ratio() >= 0.6)


async def b_destination(c: Ctx, intent: str):
    query = (c.slots.get("query") or "").strip()
    if not query:
        return c.resp(intent, "where_to", followup=True)
    here = c.here()
    try:
        cands = await routing.geocode(query, LatLon(lat=here[0], lon=here[1]) if here else None, c.lang)
    except Exception:
        return c.resp(intent, "search_down", followup=True)
    cands = [x if isinstance(x, Candidate) else Candidate(**x) for x in cands or []]
    if not cands:
        return c.resp(intent, "not_found", followup=True)
    strong = [_strong(query, x.name) for x in cands]
    if len(cands) == 1 or (strong[0] and sum(strong) == 1):
        top = cands[0]
        if top.dist_m is None:
            return c.resp(intent, "one_place_nodist", followup=True, actions=[ActSetCandidates(candidates=[top])],
                          name=top.name)
        return c.resp(intent, "one_place", followup=True, actions=[ActSetCandidates(candidates=[top])],
                      name=top.name, dist=dist(top.dist_m, c.lang))
    top = cands[:3]
    items = "; ".join(t("item", c.lang, ord=ORDW[LI[c.lang]][i], name=x.name,
                        dist=dist(x.dist_m, c.lang) if x.dist_m is not None else "").rstrip(", ")
                      for i, x in enumerate(top))
    return c.resp(intent, "many", followup=True, actions=[ActSetCandidates(candidates=top)], n=len(top), items=items)


async def b_confirm(c: Ctx, intent: str):
    phase = c.req.phase
    if phase == "NAVIGATING":
        return c.resp("not_for_me")  # a bare "ok" mid-drive is almost always chatter
    if phase != "AWAITING_CONFIRM" or not c.req.candidates:
        return c.resp(intent, "where_to", followup=True)
    choice = c.slots.get("choice") or 1
    pick = c.req.candidates[min(max(int(choice), 1), len(c.req.candidates)) - 1]
    return c.resp(intent, "starting", actions=[ActStartRoute(destination=pick)])


async def b_deny(c: Ctx, intent: str):
    if c.req.phase == "NAVIGATING":
        return c.resp("not_for_me")
    return c.resp(intent, "deny", followup=True, actions=[ActSetCandidates(candidates=[])])


def _no_route(c: Ctx, intent: str):
    if not c.route:
        return c.resp(intent, "no_route", followup=True)
    if not c.p:
        return c.resp(intent, "no_fix")
    return None


def _next_line(c: Ctx) -> str:
    steps = [s for s in c.route.steps if s.at_m > c.p.at_m]
    if not steps:
        return ""
    s = steps[0]
    lm = t("lm", c.lang, name=s.landmark.name) if s.landmark else ""
    return t("next", c.lang, d=dist(s.at_m - c.p.at_m, c.lang), move=move_words(s, c.lang), lm=lm)


async def b_on_route(c: Ctx, intent: str):
    if r := _no_route(c, intent):
        return r
    if c.p.off_m >= ON_ROUTE_M:
        return c.resp(intent, text=c.weak(t("off_route", c.lang, d=dist(c.p.off_m, c.lang))))
    return c.resp(intent, text=c.weak(f"{t('on_route', c.lang)} {_next_line(c)}".strip()))


async def b_next_turn(c: Ctx, intent: str):
    if r := _no_route(c, intent):
        return r
    return c.resp(intent, text=c.weak(_next_line(c) or t("almost", c.lang)))


async def b_flyover(c: Ctx, intent: str):
    if r := _no_route(c, intent):
        return r
    at = c.p.at_m
    ahead = sorted((b for b in c.route.bridges if b.end_m > at and b.start_m - at <= 1000), key=lambda b: b.start_m)
    if not ahead:
        return c.resp(intent, text=c.weak(t("fly_none", c.lang)))
    b = ahead[0]
    if b.start_m <= at:
        key = "fly_on" if b.relation == "on_route" else "fly_under"
    else:
        key = "fly_up" if b.relation == "on_route" else "fly_below"
    return c.resp(intent, text=c.weak(t(key, c.lang, d=dist(b.start_m - at, c.lang))))


async def b_around(c: Ctx, intent: str):
    cat = c.slots.get("category")
    if not c.route and cat in CAT_QUERY:
        # no trip yet: "petrol pump nearby?" is really a destination search
        c.slots["query"] = CAT_QUERY[cat]
        return await b_destination(c, "set_destination")
    if r := _no_route(c, intent):
        return r
    at = c.p.at_m
    try:
        pois = await landmarks.around(c.route, at, cat, c.lang)
    except Exception:
        pois = c.route.pois
    pois = [p for p in pois if at - 100 <= p.at_m <= at + 1500 and (cat is None or p.kind == cat)]
    pois.sort(key=lambda p: abs(p.at_m - at))
    if not pois:
        return c.resp(intent, text=c.weak(t("poi_none", c.lang, cat=CAT_WORD.get(cat, CAT_WORD[None])[LI[c.lang]])))
    parts = []
    for p in pois[:3]:
        if p.at_m < at:
            parts.append(t("poi_behind", c.lang, name=p.name))
        else:
            side = SIDE[p.side][LI[c.lang]] if p.side in SIDE else ""
            parts.append(t("poi", c.lang, name=p.name, d=dist(p.at_m - at, c.lang), side=side))
    end = "।" if c.lang == "hi" else "."
    return c.resp(intent, text=c.weak(", ".join(parts) + end))


async def b_where(c: Ctx, intent: str):
    here = c.here()
    if not here:
        return c.resp(intent, "no_fix")
    try:
        text = await routing.where(here[0], here[1], c.lang)
    except Exception:
        text = ""
    return c.resp(intent, text=c.weak(text) if text else t("search_down", c.lang))


async def b_eta(c: Ctx, intent: str):
    if r := _no_route(c, intent):
        return r
    left = max(0.0, c.route.distance_m - c.p.at_m)
    if left < 30:
        return c.resp(intent, "almost")
    secs = left * c.route.duration_s / c.route.distance_m if c.route.distance_m else 0
    return c.resp(intent, text=c.weak(t("eta", c.lang, d=dist(left, c.lang), t=duration(secs, c.lang))))


async def b_repeat(c: Ctx, intent: str):
    return c.resp(intent, actions=[ActSimple(type="repeat_last")])  # the client replays its own last line


async def b_stop(c: Ctx, intent: str):
    return c.resp(intent, "stopped", actions=[ActSimple(type="stop_route")])


async def b_lang(c: Ctx, intent: str):
    new = c.slots.get("lang")
    if new not in LI:
        return c.resp("unknown", "didnt_catch", followup=True)
    c.lang = new
    return c.resp(intent, "lang_set", actions=[ActSetLang(lang=new)])


async def b_quiet(c: Ctx, intent: str):
    return c.resp(intent, "quiet", actions=[ActSetVerbosity(level="quiet")])


async def b_mute(c: Ctx, intent: str):
    return c.resp(intent, "muted", actions=[ActSetVoice(muted=True)])


async def b_unmute(c: Ctx, intent: str):
    return c.resp(intent, "unmuted", actions=[ActSetVoice(muted=False)])


async def b_dest_info(c: Ctx, intent: str):
    if r := _no_route(c, intent):
        return r
    name = store.destination(c.route.route_id) or "your destination"
    left = max(0.0, c.route.distance_m - c.p.at_m) if c.p else c.route.distance_m
    secs = left * c.route.duration_s / c.route.distance_m if c.route.distance_m else 0
    return c.resp(intent, text=t("heading_to", c.lang, name=name, d=dist(left, c.lang), t=duration(secs, c.lang)))


async def b_other_landmark(c: Ctx, intent: str):
    if r := _no_route(c, intent):
        return r
    ahead = [s for s in c.route.steps if s.at_m > c.p.at_m and s.type not in ("depart", "continue")]
    if not ahead:
        return c.resp(intent, "almost")
    s = ahead[0]
    used = (s.landmark.name if s.landmark else "").lower()
    names = []
    try:
        found = await maps.nearby(round(s.lat, 4), round(s.lon, 4), 120, c.lang)
        names += [p.name for p in sorted(found, key=lambda p: p.dist_m or 0) if p.name and p.kind in landmarks.KNOWN]
    except Exception:
        pass
    names += [p.name for p in c.route.pois if p.name and abs(p.at_m - s.at_m) <= 150]
    for n in names:
        if n.lower() != used and difflib.SequenceMatcher(None, n.lower(), used).ratio() < 0.8:
            return c.resp(intent, text=t("other_lm", c.lang, name=n))
    return c.resp(intent, text=t("no_other_lm", c.lang, move=move_words(s, c.lang), d=dist(s.at_m - c.p.at_m, c.lang)))


# small talk can be worded by the llm, but never with anything that sounds like a direction
NOT_SMALLTALK = re.compile(r"\d|left|right|turn|straight|u-turn|metre|meter|km|बाए|बाएं|दाए|दाएं|मुड़|મીટર|ડાબ|જમણ|વળ|સીધ")


async def b_chat(c: Ctx, intent: str):
    line = (c.slots.get("reply") or "").strip()
    if line and len(line) <= 140 and not NOT_SMALLTALK.search(line.lower()):
        return c.resp(intent, text=line)
    return c.resp(intent, "help")


async def b_unknown(c: Ctx, intent: str):
    if c.slots.get("misheard"):
        return c.resp("unknown", "didnt_catch", followup=True)
    # understood, just not something chiku does: say what it can, like a person would
    return c.resp("unknown", "help", followup=True)


BUILDERS = {"set_destination": b_destination, "change_destination": b_destination, "confirm": b_confirm,
            "deny": b_deny, "on_route_check": b_on_route, "next_turn": b_next_turn,
            "flyover_which_way": b_flyover, "whats_around": b_around, "where_am_i": b_where, "eta": b_eta,
            "repeat": b_repeat, "stop_navigation": b_stop, "set_language": b_lang, "quiet": b_quiet,
            "mute_voice": b_mute, "unmute_voice": b_unmute, "destination_info": b_dest_info,
            "other_landmark": b_other_landmark, "chat": b_chat,
            "unknown": b_unknown}


async def handle(req: TurnReq) -> TurnResp:
    """not_for_me -> reply None (silent). LLM failure during NAVIGATING -> not_for_me."""
    text, named = strip_name(req.text)
    lang = detect_lang(text or req.text, req.lang, req.settings_lang)
    if not text:
        return Ctx(req, lang, {}).resp("unknown", "yes_q", followup=True) if named else TurnResp(intent="not_for_me")

    hit = fast_path(text)
    intent, slots = hit if hit else (None, {})
    if hit is None or intent == "set_destination":
        route = store.get(req.route_id) if req.route_id else None
        try:
            out = await llm_intent(text, req, named, route)
            li, ls = out.get("intent"), {k: v for k, v in (out.get("slots") or {}).items() if v is not None}
            if hit:  # keyword already proved it's a trip; the llm only cleans up the place name
                if li in ("set_destination", "change_destination") and ls.get("query"):
                    slots["query"] = ls["query"]
            elif (out.get("addressed") is False or li == "not_for_me") and not named:
                intent = "not_for_me"
            elif li in BUILDERS:
                intent, slots = li, ls
            else:
                intent = "unknown"
        except llm.LLMUnavailable:
            if hit is None:
                intent = "not_for_me" if req.phase == "NAVIGATING" and not named else "unknown"
                slots = {"misheard": True}

    if intent == "not_for_me":
        return TurnResp(intent="not_for_me")
    if intent == "set_destination" and req.phase == "NAVIGATING":
        intent = "change_destination"
    c = Ctx(req, lang, dict(slots))
    try:
        return await BUILDERS[intent](c, intent)
    except Exception:
        return c.resp("unknown", "didnt_catch", followup=True)
