"""Built-in understanding engine for Hakku.

Works with no API keys. It reads Telugu script, romanised Telugu and English,
because people mix all three when they speak ("maa oori transformer
kaalipoyindi"). Speech-to-text may return any of these, so every keyword list
carries all three forms.
"""
from __future__ import annotations

import re
import unicodedata

TE = "ఀ-౿"  # Telugu Unicode block
_ZERO_WIDTH = dict.fromkeys([0x200B, 0x200C, 0x200D, 0xFEFF], None)


def normalize(text: str) -> str:
    """Lower-case, drop zero-width joiners and punctuation, squeeze spaces."""
    text = unicodedata.normalize("NFC", text or "").translate(_ZERO_WIDTH).lower()
    text = re.sub(rf"[^\w{TE}\s₹]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_telugu(word: str) -> bool:
    return bool(re.search(rf"[{TE}]", word))


def find(text: str, words: list[str]) -> list[str]:
    """Return the keywords that occur in already-normalised text.

    Telugu keywords match as substrings, because Telugu attaches suffixes to
    words. Latin keywords match on word boundaries; a trailing '*' allows any
    ending (so 'kaali*' matches 'kaalipoyindi').
    """
    hits = []
    for word in words:
        stem = word.endswith("*")
        key = normalize(word.rstrip("*"))
        if not key:
            continue
        if _is_telugu(key):
            found = key in text
        else:
            tail = "" if stem else r"(?![a-z0-9])"
            found = re.search(rf"(?<![a-z0-9]){re.escape(key)}{tail}", text) is not None
        if found:
            hits.append(word.rstrip("*"))
    return hits


# ---------------------------------------------------------------- keywords
ELECTRIC_CUES = [
    "current", "karent*", "power", "electricity", "electric*", "apspdcl", "1912",
    "lineman", "line man", "substation", "sub station", "light", "lights", "fan",
    "కరెంట్", "కరెంటు", "విద్యుత్", "పవర్", "లైన్మెన్", "లైన్ మెన్", "సబ్ స్టేషన్",
    "సబ్స్టేషన్", "లైట్", "ఫ్యాన్",
]
TRANSFORMER = ["transformer*", "transfarmer*", "trans former", "transfor*", "ట్రాన్స్ఫార్మ", "ట్రాన్స్ ఫార్మ", "ట్రాన్సుఫార్మ"]
FUSE = ["fuse*", "fuze*", "mcb", "trip*", "ఫ్యూజ్", "ఫ్యూస్", "ఫ్యూజు"]
LINE = [
    "line", "lines", "wire*", "cable*", "pole*", "snapped", "broken", "tegi*",
    "padipoy*", "తీగ", "వైర్", "వైరు", "లైను", "లైన్ తెగ", "స్తంభ", "తెగి", "తెగింది", "పడిపో",
]
METER = ["meter*", "మీటర్", "మీటరు"]
BILL = ["bill*", "charges", "units", "బిల్లు", "బిల్", "యూనిట్"]
VOLTAGE = ["voltage*", "voltej*", "low power", "dim", "fan slow*", "వోల్టేజ", "వోల్టేజి", "తక్కువ కరెంట్"]
SCHEDULED = [
    "scheduled", "schedule", "shutdown", "shut down", "maintenance", "line clear",
    "notice", "announce*", "ముందుగా", "ప్రకటించ", "మెయింటెనెన్స్",
]
NO_SUPPLY = [
    "current poy*", "current ledu", "current pothundi", "karent poy*", "power ledu",
    "power poy*", "power cut*", "power off", "no power", "no current", "no supply",
    "light ledu", "lights ledu",
    "కరెంట్ పో", "కరెంటు పో", "కరెంట్ లేదు", "కరెంటు లేదు", "పవర్ లేదు", "పవర్ పో",
    "లైట్ లేదు", "లైట్లు లేవు", "కరెంట్ కోత", "కరెంటు కోత", "కరెంట్ కట్", "కరెంటు కట్", "చీకటి",
]
FRAUD = [
    "fraud*", "scam*", "cheat*", "otp", "upi", "debited", "debit", "deducted", "kyc",
    "fake call", "fake", "cyber*", "clicked", "link", "stole*", "hack*", "money gone",
    "money lost", "lost money", "money taken", "took my money", "from my account",
    "మోసం", "మోసపో", "ఓటీపీ", "లింక్", "డబ్బులు పోయ", "డబ్బు పోయ", "డబ్బులు కట్", "అకౌంట్ నుండి",
    "కొట్టేశా", "తీసేశా",
]
MONEY = [
    "money", "rupees", "rs", "₹", "dabbu*", "account", "bank", "upi", "phonepe", "gpay",
    "google pay", "paytm", "డబ్బు", "డబ్బులు", "రూపాయ", "అకౌంట్", "బ్యాంక్",
]
CONSUMER = [
    "service cent*", "showroom", "shop", "dealer*", "company", "warranty", "guarantee",
    "refund*", "repair*", "replace*", "amazon", "flipkart", "meesho", "swiggy", "zomato",
    "order*", "delivery", "product", "bike", "car", "scooter", "mobile", "phone", "tv",
    "fridge", "ktm", "invoice", "courier",
    "సర్వీస్ సెంటర్", "షోరూమ్", "షాప్", "డీలర్", "కంపెనీ", "వారంటీ", "గ్యారంటీ", "రీఫండ్",
    "రిపేర్", "ఆర్డర్", "డెలివరీ", "బైక్", "కారు", "మొబైల్", "ఫోన్",
]
# Civic problems that are the village panchayat's or municipality's job.
CIVIC = {
    "streetlight": ["street light*", "streetlight*", "street lamp*", "veedhi light*", "veedi light*",
                    "వీధి లైట్", "వీధి దీప", "స్ట్రీట్ లైట్", "స్ట్రీట్లైట్"],
    "garbage": ["garbage", "waste", "trash", "dustbin*", "dump*", "clean*", "dirty", "sanitation", "sweep*",
                "chetta*", "cheththa*", "chettha*", "chetha*", "subhram*", "shubhram*",
                "చెత్త", "శుభ్ర", "మురికి", "ఊడ్చ", "పారిశుద్ధ్య", "పారిశుధ్య"],
    "drainage": ["drain*", "sewage", "sewer*", "gutter*", "overflow*", "stagnant", "mosquito*",
                 "kaluva*", "kaaluva*", "murugu*", "domalu", "dhomalu",
                 "కాలువ", "డ్రైనేజ", "మురుగు", "దోమ"],
    "water": ["drinking water", "tap water", "water supply", "water ledu", "water raa*", "neellu*", "neeru", "neeti",
              "manchineellu", "kulaayi", "kulai", "pipeline", "borewell*",
              "నీళ్ళు", "నీళ్లు", "నీరు", "నీటి", "మంచినీ", "కుళాయి", "కొళాయి", "పైప్ లైన్", "బోరు"],
    "road": ["road*", "pothole*", "gunta*", "guntalu", "రోడ్డు", "రోడ్", "రహదారి", "గుంత"],
    "animals": ["dog*", "kukka*", "monkey*", "kothulu", "కుక్క", "కోతు"],
}

# Signs that a sentence is a complaint at all ("not given", "not working", "problem", "bribe").
COMPLAINT_CUES = [
    "ledu", "levu", "raaledu", "raledu", "kaledu", "kaaledu", "ivvaledu", "cheyyaledu", "cheyyadam ledu",
    "problem*", "issue*", "complain*", "not", "no", "never", "broken", "damage*", "delay*", "pending",
    "bribe*", "lancham", "samasya", "ibbandi",
    "లేదు", "లేవు", "రాలేదు", "కాలేదు", "ఇవ్వలేదు", "చేయలేదు", "సమస్య", "ఇబ్బంది", "ఫిర్యాదు", "లంచం", "పాడై", "ఆలస్యం",
]

SECRET_WORDS = ["otp", "pin", "password", "cvv", "ఓటీపీ", "పిన్", "పాస్వర్డ్", "పాస్ వర్డ్"]
HOUSE = ["house", "home", "only mine", "only my", "illu", "intlo", "inti*", "maatrame", "ఇల్లు", "ఇంట్లో", "ఇంటికి", "మాత్రమే"]
STREET = [
    "street", "village", "colony", "area", "everyone", "all houses", "whole",
    "veedhi", "ooru", "oorantha", "andariki", "andaru",
    "వీధి", "ఊరు", "ఊరంతా", "అందరికీ", "అందరి", "కాలనీ", "గ్రామం",
]
YES = ["yes", "yeah", "yep", "ok", "okay", "correct", "right", "sure", "avunu", "aunu", "haa", "ha", "sare", "pampandi", "cheyyandi",
       "అవును", "ఔను", "సరే", "కరెక్ట్", "పంపండి", "చేయండి", "హా"]
NO = ["no", "nope", "wrong", "not", "kaadu", "ledu", "vaddu", "కాదు", "లేదు", "వద్దు", "తప్పు"]

# Villages and towns around Tirupati for the pilot. Anything else is asked for.
PLACES = {
    "Yerpedu": (["yerpedu", "erpedu", "yerpeedu", "ఏర్పేడు", "యెర్పేడు", "యేర్పేడు", "ఎర్పేడు", "యర్పేడు"], "rural", "ఏర్పేడు"),
    "Srikalahasti": (["srikalahasti", "kalahasti", "శ్రీకాళహస్తి", "కాళహస్తి"], "town", "శ్రీకాళహస్తి"),
    "Renigunta": (["renigunta", "రేణిగుంట"], "rural", "రేణిగుంట"),
    "Tirupati": (["tirupati", "tirupathi", "తిరుపతి"], "town", "తిరుపతి"),
    "Chandragiri": (["chandragiri", "చంద్రగిరి"], "rural", "చంద్రగిరి"),
    "Thottambedu": (["thottambedu", "tottambedu", "తొట్టంబేడు"], "rural", "తొట్టంబేడు"),
    "Satyavedu": (["satyavedu", "సత్యవేడు"], "rural", "సత్యవేడు"),
    "Pakala": (["pakala", "పాకాల"], "rural", "పాకాల"),
    "Puttur": (["puttur", "పుత్తూరు"], "town", "పుత్తూరు"),
    "Nagari": (["nagari", "నగరి"], "town", "నగరి"),
    "Naidupeta": (["naidupeta", "నాయుడుపేట"], "town", "నాయుడుపేట"),
    "Gudur": (["gudur", "గూడూరు"], "town", "గూడూరు"),
    "Venkatagiri": (["venkatagiri", "వెంకటగిరి"], "town", "వెంకటగిరి"),
    "Chittoor": (["chittoor", "చిత్తూరు"], "town", "చిత్తూరు"),
    "Nellore": (["nellore", "నెల్లూరు"], "town", "నెల్లూరు"),
    "Kadapa": (["kadapa", "కడప"], "town", "కడప"),
    "Madanapalle": (["madanapalle", "మదనపల్లె"], "town", "మదనపల్లె"),
}

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "twelve": 12,
    "oka": 1, "okka": 1, "okati": 1, "rendu": 2, "moodu": 3, "mudu": 3, "naalugu": 4,
    "nalugu": 4, "aidu": 5, "aaru": 6, "edu": 7, "enimidi": 8, "tommidi": 9, "padi": 10,
    "pannendu": 12,
    "ఒకటి": 1, "ఒక్క": 1, "ఒక": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5,
    "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "పన్నెండు": 12,
}
DIGIT_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "oh": "0",
    "sunna": "0", "okati": "1", "rendu": "2", "moodu": "3", "mudu": "3", "naalugu": "4",
    "nalugu": "4", "aidu": "5", "aaru": "6", "edu": "7", "enimidi": "8", "tommidi": "9",
    "సున్నా": "0", "ఒకటి": "1", "రెండు": "2", "మూడు": "3", "నాలుగు": "4", "ఐదు": "5",
    "అయిదు": "5", "ఆరు": "6", "ఏడు": "7", "ఎనిమిది": "8", "తొమ్మిది": "9",
}
RELATIVE_TIMES = [  # (keywords, hours ago)
    (["just now", "ippude", "ఇప్పుడే"], 0.5),
    (["morning", "poddun*", "udayam", "పొద్దున", "ఉదయం"], 6),
    (["last night", "night", "ratri", "రాత్రి"], 12),
    (["day before yesterday", "monna", "మొన్న"], 48),
    (["yesterday", "ninna", "నిన్న"], 24),
]

_NUM_ALT = "|".join(sorted((re.escape(w) for w in NUMBER_WORDS), key=len, reverse=True))
_DURATION = re.compile(
    rf"(?P<num>\d+(?:\.\d+)?|{_NUM_ALT})\s*"
    rf"(?P<unit>days?|rojul[a-z{TE}]*|roju[a-z{TE}]*|రోజు[{TE}]*|weeks?|vaaram|వారం|వారాలు|"
    rf"hours?|hrs?|gantal[a-z{TE}]*|ganta[a-z{TE}]*|గంట[{TE}]*)"
)


# ---------------------------------------------------------------- parsers
def parse_hours_ago(text: str) -> float | None:
    """How long ago the problem started, in hours, or None if not said."""
    t = normalize(text)
    m = _DURATION.search(t)
    if m:
        raw = m.group("num")
        n = float(raw) if raw[0].isdigit() else float(NUMBER_WORDS[raw])
        unit = m.group("unit")
        if unit.startswith(("day", "roj", "రోజు")):
            return n * 24
        if unit.startswith(("week", "vaaram", "వార")):
            return n * 168
        return n
    for words, hours in RELATIVE_TIMES:
        if find(t, words):
            return float(hours)
    return None


def parse_digits(text: str, min_len: int = 4) -> str | None:
    """Longest run of digits, accepting spoken digit words ('rendu moodu' -> '23')."""
    best, run = "", ""
    for token in normalize(text).split():
        if token.isdigit():
            run += token
        elif token in DIGIT_WORDS:
            run += DIGIT_WORDS[token]
        else:
            best, run = max(best, run, key=len), ""
    best = max(best, run, key=len)
    return best if len(best) >= min_len else None


def parse_yes_no(text: str) -> bool | None:
    t = normalize(text)
    no, yes = find(t, NO), find(t, YES)
    if no and not yes:
        return False
    if yes and not no:
        return True
    return None


def parse_scope(text: str) -> str | None:
    """'single' if only this house is affected, 'many' if the street or village is."""
    t = normalize(text)
    if find(t, STREET):
        return "many"
    if find(t, HOUSE):
        return "single"
    return None


def parse_street_kind(text: str) -> str | None:
    t = normalize(text)
    if find(t, TRANSFORMER):
        return "transformer_failure"
    if find(t, LINE):
        return "line_breakdown"
    return None


def find_place(text: str) -> dict | None:
    t = normalize(text)
    for name, (aliases, area, name_te) in PLACES.items():
        if find(t, aliases):
            return {"name": name, "name_te": name_te, "area": area}
    return None


_FILLER = ["maa ooru", "maa oori", "ma ooru", "my village", "village", "gramam", "ooru", "lo", "is", "name",
           "మా ఊరు", "మా ఊరి", "ఊరు", "గ్రామం", "పేరు", "లో"]


def parse_place(text: str) -> dict | None:
    """Village from a direct answer: a known place, or the words the person said."""
    known = find_place(text)
    if known:
        return known
    words = [w for w in normalize(text).split() if w not in {normalize(f) for f in _FILLER}]
    if not words:
        return None
    name = " ".join(words[:3])
    nice = name.title() if not _is_telugu(name) else name
    return {"name": nice, "name_te": nice, "area": None}


def has_secret(text: str) -> bool:
    return bool(find(normalize(text), SECRET_WORDS))


def redact_secrets(text: str) -> str:
    """Mask any number that follows OTP, PIN, password or CVV."""
    pattern = r"(otp|pin|password|cvv|ఓటీపీ|పిన్)([^0-9]{0,15})(\d[\d ]{2,10}\d)"
    return re.sub(pattern, lambda m: m.group(1) + m.group(2) + "••••", text, flags=re.IGNORECASE)


# ---------------------------------------------------------------- understanding
def understand(text: str) -> dict:
    """Route a spoken complaint and pull out whatever details it already contains."""
    t = normalize(text)
    hits = {
        "electric": find(t, ELECTRIC_CUES), "transformer": find(t, TRANSFORMER), "fuse": find(t, FUSE),
        "line": find(t, LINE), "meter": find(t, METER), "bill": find(t, BILL), "voltage": find(t, VOLTAGE),
        "scheduled": find(t, SCHEDULED), "no_supply": find(t, NO_SUPPLY), "fraud": find(t, FRAUD),
        "money": find(t, MONEY), "consumer": find(t, CONSUMER),
    }
    hours_ago = parse_hours_ago(text)
    strong_fraud = any(w in hits["fraud"] for w in ("fraud", "scam", "otp", "మోసం", "ఓటీపీ", "debited", "deducted"))

    wiring = hits["electric"] or any(w in hits["line"] for w in ("wire", "pole", "తీగ", "స్తంభ", "వైర్", "వైరు", "లైను"))
    electric_score = sum(len(hits[k]) for k in ("transformer", "fuse", "meter", "voltage", "no_supply", "electric"))
    if wiring:
        electric_score += len(hits["line"]) + len(hits["bill"])
    consumer_score = len(hits["consumer"])

    civic_hits = {kind: find(t, words) for kind, words in CIVIC.items()}
    civic_type = next((kind for kind, found in civic_hits.items() if found), None)
    outage = any(hits[k] for k in ("no_supply", "transformer", "fuse", "meter", "voltage"))
    if civic_type == "streetlight" and not outage:
        electric_score = 0          # a street light is the panchayat's or municipality's job, not APSPDCL's

    if hits["fraud"] and (hits["money"] or strong_fraud):
        route = "fraud"
    elif electric_score and electric_score >= consumer_score:
        route = "electricity"
    elif consumer_score:
        route = "consumer"
    elif civic_type:
        route = "civic"
    elif len(t.split()) >= 3 and find(t, COMPLAINT_CUES):
        route = "general"           # any other complaint: the state grievance system takes it
    else:
        route = "unknown"

    problem = None
    if route == "electricity":
        if hits["transformer"]:
            problem = "transformer_failure"
        elif hits["meter"]:
            problem = "meter"
        elif hits["bill"]:
            problem = "bill"
        elif hits["voltage"]:
            problem = "voltage"
        elif hits["scheduled"]:
            problem = "scheduled_outage"
        elif hits["fuse"]:
            problem = "fuse_off"
        elif hits["line"] and wiring:
            problem = "line_breakdown"
        else:
            problem = "no_supply"  # the agent asks: only your house, or the whole street?

    scope = parse_scope(text)
    if scope is None and problem in ("transformer_failure", "line_breakdown", "scheduled_outage"):
        scope = "many"
    complaint = parse_digits(text, 5) if find(t, ["complaint", "docket", "number", "ఫిర్యాదు", "నంబర్"]) else None
    place = find_place(text)
    matched = sorted({w for k, v in hits.items() if v for w in v})
    return {
        "route": route,
        "problem_type": problem,
        "civic_type": civic_type if route == "civic" else None,
        "place": place,
        "hours_ago": hours_ago,
        "affected": scope,
        "complaint_number": complaint,
        "secret_warning": has_secret(text),
        "matched": matched,
        "engine": "built-in",
    }
