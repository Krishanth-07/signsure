"""Spoken-number parsing and number-to-words for Tamil, Hindi and English.

parse_spoken_number() accepts what a speech recogniser typically returns:
  * digits:                 "4950", "4,950", "Rs. 4950", "₹4,950"
  * English words:          "four thousand nine hundred fifty"
  * Tamil script:           "நாலாயிரத்து தொள்ளாயிரத்து ஐம்பது"
  * romanised Tamil:        "naalu aayiram thollaayiram aimbathu"
  * Hindi (Devanagari):     "चार हज़ार नौ सौ पचास"
  * mixed:                  "4 thousand 950", "naalu thousand 950"

number_to_words() goes the other way so the app can *speak* numbers as words.
"""
from __future__ import annotations

import re
from typing import Optional

# Token kinds
VAL = "val"      # plain value, added to the running group
HUND = "hund"    # x100 multiplier ("hundred", "सौ")
MULT = "mult"    # big multiplier: 1000, 1 lakh, 1 crore

# --------------------------------------------------------------------------
# Lexicons
# --------------------------------------------------------------------------
EN_WORDS: dict[str, tuple[str, int]] = {}
for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen".split()
):
    EN_WORDS[w] = (VAL, i)
for w, v in [("twenty", 20), ("thirty", 30), ("forty", 40), ("fourty", 40), ("fifty", 50),
             ("sixty", 60), ("seventy", 70), ("eighty", 80), ("ninety", 90)]:
    EN_WORDS[w] = (VAL, v)
EN_WORDS.update({
    "hundred": (HUND, 100), "hundreds": (HUND, 100),
    "thousand": (MULT, 1000), "thousands": (MULT, 1000),
    "lakh": (MULT, 100000), "lakhs": (MULT, 100000), "lac": (MULT, 100000), "lacs": (MULT, 100000),
    "million": (MULT, 1000000), "crore": (MULT, 10000000), "crores": (MULT, 10000000),
})

# Words that may sit *inside* a number without breaking it.
CONNECTORS = {"and", "um", "uh", "rupees", "rupee", "rs", "inr", "only", "aur"}

# Hindi 1..99 (irregular, so a full table).
_HI_1_99 = (
    "एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
    "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस "
    "छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस "
    "अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ "
    "तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर "
    "छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी "
    "नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()
assert len(_HI_1_99) == 99
HI_WORDS: dict[str, tuple[str, int]] = {w: (VAL, i + 1) for i, w in enumerate(_HI_1_99)}
HI_WORDS.update({
    "पांच": (VAL, 5), "छः": (VAL, 6), "छे": (VAL, 6),
    "सौ": (HUND, 100), "हज़ार": (MULT, 1000), "हजार": (MULT, 1000),
    "लाख": (MULT, 100000), "करोड़": (MULT, 10000000), "करोड": (MULT, 10000000),
    # romanised Hindi (common ones only)
    "ek": (VAL, 1), "do": (VAL, 2), "teen": (VAL, 3), "char": (VAL, 4), "chaar": (VAL, 4),
    "paanch": (VAL, 5), "panch": (VAL, 5), "chhe": (VAL, 6), "chah": (VAL, 6), "saat": (VAL, 7),
    "aath": (VAL, 8), "nau": (VAL, 9), "das": (VAL, 10), "barah": (VAL, 12), "baarah": (VAL, 12),
    "bees": (VAL, 20), "tees": (VAL, 30), "chalis": (VAL, 40), "chaalis": (VAL, 40),
    "pachas": (VAL, 50), "pachaas": (VAL, 50), "saath": (VAL, 60), "sattar": (VAL, 70),
    "assi": (VAL, 80), "nabbe": (VAL, 90), "sau": (HUND, 100), "hazaar": (MULT, 1000),
    "hazar": (MULT, 1000), "hajar": (MULT, 1000),
})

# Tamil script stems. Matched greedily (longest first) *inside* each word, because
# Tamil glues numbers together: நாலாயிரத்து = நாலு + ஆயிரம் + (connective -த்து).
_TA: list[tuple[str, list[tuple[str, int]]]] = []


def _ta(forms: str, *seq: tuple[str, int]) -> None:
    for f in forms.split():
        _TA.append((f, list(seq)))


_ta("ஒன்று ஒண்ணு ஒன்னு ஒரு ஓர்", (VAL, 1))
_ta("இரண்டு ரெண்டு", (VAL, 2))
_ta("மூன்று மூணு", (VAL, 3))
_ta("நான்கு நாலு நாங்கு", (VAL, 4))
_ta("ஐந்து அஞ்சு அஞ்சி", (VAL, 5))
_ta("ஆறு", (VAL, 6))
_ta("ஏழு", (VAL, 7))
_ta("எட்டு", (VAL, 8))
_ta("ஒன்பது ஒம்போது ஒன்பத்", (VAL, 9))
_ta("பத்து", (VAL, 10))
_ta("பதினொன்று பதினொரு பதினொண்ணு", (VAL, 11))
_ta("பன்னிரண்டு பன்னெண்டு பன்னிரெண்டு", (VAL, 12))
_ta("பதின்மூன்று பதிமூணு", (VAL, 13))
_ta("பதினான்கு பதினாலு", (VAL, 14))
_ta("பதினைந்து பதினஞ்சு", (VAL, 15))
_ta("பதினாறு", (VAL, 16))
_ta("பதினேழு", (VAL, 17))
_ta("பதினெட்டு", (VAL, 18))
_ta("பத்தொன்பது", (VAL, 19))
_ta("இருபது இருபத்து இருபத்தி இருவத்தி", (VAL, 20))
_ta("முப்பது முப்பத்து முப்பத்தி", (VAL, 30))
_ta("நாற்பது நாற்பத்து நாப்பது நாப்பத்தி நாற்பத்தி", (VAL, 40))
_ta("ஐம்பது ஐம்பத்து ஐம்பத்தி அம்பது அம்பத்தி", (VAL, 50))
_ta("அறுபது அறுபத்து அறுபத்தி", (VAL, 60))
_ta("எழுபது எழுபத்து எழுபத்தி", (VAL, 70))
_ta("எண்பது எண்பத்து எண்பத்தி", (VAL, 80))
_ta("தொண்ணூறு தொண்ணூற்று தொண்ணூத்தி", (VAL, 90))
_ta("நூறு நூற்று நூத்தி", (VAL, 100))
_ta("இருநூறு இருநூற்று எறநூறு எறநூத்தி இருநூத்தி", (VAL, 200))
_ta("முந்நூறு முன்னூறு முந்நூற்று முன்னூத்தி", (VAL, 300))
_ta("நானூறு நானூற்று நானூத்தி நாநூறு", (VAL, 400))
_ta("ஐந்நூறு ஐநூறு அஞ்ஞூறு ஐந்நூற்று ஐநூற்று ஐநூத்தி அஞ்சுநூறு", (VAL, 500))
_ta("அறுநூறு அறுநூற்று அறுநூத்தி", (VAL, 600))
_ta("எழுநூறு எழுநூற்று எழுநூத்தி", (VAL, 700))
_ta("எண்ணூறு எண்ணூற்று எண்ணூத்தி", (VAL, 800))
_ta("தொள்ளாயிரம் தொள்ளாயிரத்து தொள்ளாயிரத்தி", (VAL, 900))
_ta("ஆயிரம் ஆயிரத்து ஆயிரத்தி", (MULT, 1000))
# X-thousand compounds
_ta("ஓராயிர ஓராயிரம்", (VAL, 1), (MULT, 1000))
_ta("இரண்டாயிர ரெண்டாயிர இரண்டாயிரம் ரெண்டாயிரம்", (VAL, 2), (MULT, 1000))
_ta("மூவாயிர மூன்றாயிர மூவாயிரம் மூணாயிர", (VAL, 3), (MULT, 1000))
_ta("நாலாயிர நான்காயிர நாலாயிரம் நான்காயிரம்", (VAL, 4), (MULT, 1000))
_ta("ஐயாயிர ஐந்தாயிர அஞ்சாயிர ஐயாயிரம் ஐந்தாயிரம்", (VAL, 5), (MULT, 1000))
_ta("ஆறாயிர ஆறாயிரம்", (VAL, 6), (MULT, 1000))
_ta("ஏழாயிர ஏழாயிரம்", (VAL, 7), (MULT, 1000))
_ta("எட்டாயிர எட்டாயிரம்", (VAL, 8), (MULT, 1000))
_ta("ஒன்பதாயிர ஒன்பதாயிரம்", (VAL, 9), (MULT, 1000))
_ta("பத்தாயிர பத்தாயிரம் பதினாயிர", (VAL, 10), (MULT, 1000))
_ta("இலட்சம் லட்சம் லட்ச லெட்சம் லச்சம்", (MULT, 100000))
_ta("கோடி", (MULT, 10000000))
# Generic "<n>-thousand" glue: ஐம்பது + ஆயிரம் -> ஐம்பதாயிரம் (drop the final u-sign, add ா)
for _stem, _seq in list(_TA):
    if _stem.endswith("ு") and len(_seq) == 1 and _seq[0][0] == VAL and _seq[0][1] < 100:
        _TA.append((_stem[:-1] + "ாயிர", [_seq[0], (MULT, 1000)]))
_TA.sort(key=lambda kv: -len(kv[0]))
# Connective / case endings left over after a stem
_TA_FILLERS = ["த்து", "த்தி", "ற்று", "ம்", "து", "ு", "ி", "ா", "ரூபாய்", "ரூபா"]

# Romanised Tamil, decomposed the same way but only if the *whole* word is covered.
_TA_ROMAN: list[tuple[str, list[tuple[str, int]]]] = []


def _tr(forms: str, *seq: tuple[str, int]) -> None:
    for f in forms.split():
        _TA_ROMAN.append((f, list(seq)))


_tr("onnu onru oru onu", (VAL, 1))
_tr("rendu irandu randu", (VAL, 2))
_tr("moonu munu moondru moonru", (VAL, 3))
_tr("naalu nalu naangu naanku", (VAL, 4))
_tr("anju ainthu aindhu anji", (VAL, 5))
_tr("aaru", (VAL, 6))
_tr("ezhu ezu", (VAL, 7))
_tr("ettu", (VAL, 8))
_tr("onbathu ombodhu ombathu onbadhu", (VAL, 9))
_tr("pathu paththu padhu", (VAL, 10))
_tr("pathinonnu padhinonnu", (VAL, 11))
_tr("pannendu panniranda pannirandu", (VAL, 12))
_tr("pathimoonu padhimoonu", (VAL, 13))
_tr("pathinaalu padhinaalu", (VAL, 14))
_tr("pathinanju padhinanju pathinainthu", (VAL, 15))
_tr("pathinaaru padhinaaru", (VAL, 16))
_tr("pathinezhu padhinezhu", (VAL, 17))
_tr("pathinettu padhinettu", (VAL, 18))
_tr("patthonbathu pathonbathu", (VAL, 19))
_tr("irubathu irupathu irubath irupath iruvathu", (VAL, 20))
_tr("muppathu muppath", (VAL, 30))
_tr("naarpathu naappathu narpathu naarpath naappath", (VAL, 40))
_tr("aimbathu ambathu aimpathu aimbadhu aimbath ambath", (VAL, 50))
_tr("arubathu arupathu arubath", (VAL, 60))
_tr("ezhubathu ezhupathu ezhubath", (VAL, 70))
_tr("enbathu enpathu enbath", (VAL, 80))
_tr("thonnooru thonnuru thonnoot", (VAL, 90))
_tr("nooru nuru noot", (VAL, 100))
_tr("irunooru erunooru irunoot", (VAL, 200))
_tr("munnooru munooru munnoot", (VAL, 300))
_tr("naanooru nanooru naanoot", (VAL, 400))
_tr("ainnooru ainooru anjooru ainoot", (VAL, 500))
_tr("arunooru arunoot", (VAL, 600))
_tr("ezhunooru ezhunoot", (VAL, 700))
_tr("ennooru ennoot", (VAL, 800))
_tr("thollaayira thollayira tholaayira tholayira thollaayiram thollayiram", (VAL, 900))
_tr("aayira ayira aayiram ayiram", (MULT, 1000))
_tr("naalaayira nalayira naalaayiram", (VAL, 4), (MULT, 1000))
_tr("rendaayira rendayira", (VAL, 2), (MULT, 1000))
_tr("moovaayira moovayira", (VAL, 3), (MULT, 1000))
_tr("aiyaayira aiyayira anjaayira", (VAL, 5), (MULT, 1000))
_tr("pathaayira pathayira", (VAL, 10), (MULT, 1000))
_tr("latcham lacham letcham laksham latsam", (MULT, 100000))
_tr("kodi", (MULT, 10000000))
_TA_ROMAN.sort(key=lambda kv: -len(kv[0]))
_TA_ROMAN_FILLERS = ["tthu", "thu", "tthi", "thi", "ri", "m", "u", "i", "a"]


def _decompose(word: str, lex, fillers, require_full: bool) -> Optional[list[tuple[str, int]]]:
    """Greedy longest-match decomposition of a glued number word."""
    out: list[tuple[str, int]] = []
    i = 0
    skipped = 0
    matched_any = False
    while i < len(word):
        for stem, seq in lex:
            if word.startswith(stem, i):
                out.extend(seq)
                i += len(stem)
                matched_any = True
                break
        else:
            if not matched_any:
                return None  # must start with a number stem (avoids ஆபத்து -> 10)
            for f in fillers:
                if word.startswith(f, i) and matched_any:
                    i += len(f)
                    break
            else:
                if require_full:
                    return None
                i += 1
                skipped += 1
    if not matched_any or skipped > 2:
        return None
    return out


# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------
LOANWORDS = {
    # Tamil-script spellings of English loan words
    "லோன்": "loan", "லோனு": "loan", "இஎம்ஐ": "emi", "ஈஎம்ஐ": "emi", "இ எம் ஐ": "emi",
    "பெனால்டி": "penalty", "ஃபைன்": "fine", "பைன்": "fine", "இன்ட்ரெஸ்ட்": "interest",
    "இண்டரெஸ்ட்": "interest", "இன்டரஸ்ட்": "interest", "கோல்டு": "gold", "கோல்ட்": "gold",
    "ஃபீஸ்": "fee", "பீஸ்": "fee", "மந்த்": "month", "மந்த்லி": "monthly", "டோட்டல்": "total",
    "லேட்": "late", "பேமென்ட்": "payment", "பேமெண்ட்": "payment", "சார்ஜ்": "charge",
    "தவுசண்ட்": "thousand", "ஹண்ட்ரட்": "hundred",
    # Devanagari spellings
    "लोन": "loan", "ईएमआई": "emi", "पेनल्टी": "penalty", "फाइन": "fine", "फीस": "fee",
    "गोल्ड": "gold", "इंटरेस्ट": "interest", "लेट": "late", "टोटल": "total",
}
_PUNCT = re.compile(r"[,!?;:\"'()\[\]{}/\\|@#%^&*_+=<>~`“”‘’।—–-]")


def normalize(text: str) -> str:
    """Lowercase, join digit groups, map loanwords, strip punctuation."""
    t = (text or "").lower()
    t = t.replace("₹", " rs ")
    t = re.sub(r"(?<=\d)[,\s](?=\d{3}\b)", "", t)   # 4,950 / 4 950 -> 4950
    t = re.sub(r"(?<=\d),(?=\d)", "", t)            # Indian grouping 1,00,000
    for k in sorted(LOANWORDS, key=len, reverse=True):
        t = t.replace(k, f" {LOANWORDS[k]} ")
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)       # drop dots, keep decimals like 2.5
    t = _PUNCT.sub(" ", t)
    t = re.sub(r"(\d)([a-z஀-௿ऀ-ॿ])", r"\1 \2", t)  # 4950rs -> 4950 rs
    t = re.sub(r"([a-z஀-௿ऀ-ॿ])(\d)", r"\1 \2", t)
    return re.sub(r"\s+", " ", t).strip()


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def _tokens_for_word(w: str) -> Optional[list[tuple[str, float]]]:
    if re.fullmatch(r"\d+(\.\d+)?", w):
        return [(VAL, float(w))]
    if w in EN_WORDS:
        return [EN_WORDS[w]]
    if w in HI_WORDS:
        return [HI_WORDS[w]]
    if re.search(r"[஀-௿]", w):           # Tamil script
        return _decompose(w, _TA, _TA_FILLERS, require_full=False)
    if re.fullmatch(r"[a-z]+", w):                   # romanised Tamil
        return _decompose(w, _TA_ROMAN, _TA_ROMAN_FILLERS, require_full=True)
    return None


def _accumulate(tokens: list[tuple[str, float]]) -> float:
    total = 0.0
    current = 0.0
    for kind, v in tokens:
        if kind == VAL:
            current += v
        elif kind == HUND:
            current = (current or 1) * 100
        elif kind == MULT:
            total += (current or 1) * v
            current = 0
    return total + current


def parse_spoken_numbers(text: str) -> list[float]:
    """All numbers found in the text, in order."""
    groups: list[list[tuple[str, float]]] = [[]]
    for w in normalize(text).split():
        toks = _tokens_for_word(w)
        if toks:
            # a new plain digit string right after another one starts a new number
            if groups[-1] and toks[0][0] == VAL and groups[-1][-1][0] == VAL \
                    and re.fullmatch(r"\d+(\.\d+)?", w) and groups[-1][-1][1] >= 10 and toks[0][1] >= 10:
                groups.append([])
            groups[-1].extend(toks)
        elif w in CONNECTORS:
            continue
        elif groups[-1]:
            groups.append([])
    out = []
    for g in groups:
        if g and not all(k == VAL and v == 0 for k, v in g) or (g and any(v for _, v in g)):
            out.append(_accumulate(g))
        elif g and re.search(r"\b(zero|0)\b", text.lower()):
            out.append(0.0)
    return out


def parse_spoken_number(text: str) -> Optional[float]:
    """The first number in the text, or None if there isn't one."""
    nums = parse_spoken_numbers(text)
    if not nums:
        return None
    n = nums[0]
    return int(n) if float(n).is_integer() else n


# --------------------------------------------------------------------------
# Number -> words (for text-to-speech)
# --------------------------------------------------------------------------
_EN_SMALL = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
_EN_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _en_below_1000(n: int) -> str:
    parts = []
    if n >= 100:
        parts.append(f"{_EN_SMALL[n // 100]} hundred")
        n %= 100
    if n >= 20:
        parts.append(_EN_TENS[n // 10] + (f" {_EN_SMALL[n % 10]}" if n % 10 else ""))
    elif n or not parts:
        parts.append(_EN_SMALL[n])
    return " ".join(parts)


def _en(n: int) -> str:
    if n == 0:
        return "zero"
    parts = []
    for div, name in [(10000000, "crore"), (100000, "lakh"), (1000, "thousand")]:
        if n >= div:
            parts.append(f"{_en(n // div)} {name}")
            n %= div
    if n:
        parts.append(_en_below_1000(n))
    return " ".join(parts)


_TA_UNITS = "பூஜ்ஜியம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது".split()
_TA_TEENS = "பத்து பதினொன்று பன்னிரண்டு பதின்மூன்று பதினான்கு பதினைந்து பதினாறு பதினேழு பதினெட்டு பத்தொன்பது".split()
_TA_TENS = "_ _ இருபது முப்பது நாற்பது ஐம்பது அறுபது எழுபது எண்பது தொண்ணூறு".split()
_TA_TENS_C = "_ _ இருபத்து முப்பத்து நாற்பத்து ஐம்பத்து அறுபத்து எழுபத்து எண்பத்து தொண்ணூற்று".split()
_TA_HUND = "_ நூறு இருநூறு முந்நூறு நானூறு ஐந்நூறு அறுநூறு எழுநூறு எண்ணூறு தொள்ளாயிரம்".split()
_TA_HUND_C = "_ நூற்று இருநூற்று முந்நூற்று நானூற்று ஐந்நூற்று அறுநூற்று எழுநூற்று எண்ணூற்று தொள்ளாயிரத்து".split()
_TA_THOU = {1: "ஆயிரம்", 2: "இரண்டாயிரம்", 3: "மூன்றாயிரம்", 4: "நான்காயிரம்", 5: "ஐந்தாயிரம்",
            6: "ஆறாயிரம்", 7: "ஏழாயிரம்", 8: "எட்டாயிரம்", 9: "ஒன்பதாயிரம்", 10: "பத்தாயிரம்"}


def _ta_below_100(n: int) -> str:
    if n < 10:
        return _TA_UNITS[n]
    if n < 20:
        return _TA_TEENS[n - 10]
    return _TA_TENS[n // 10] if n % 10 == 0 else f"{_TA_TENS_C[n // 10]} {_TA_UNITS[n % 10]}"


def _ta_below_1000(n: int) -> str:
    if n < 100:
        return _ta_below_100(n)
    h, r = divmod(n, 100)
    return _TA_HUND[h] if r == 0 else f"{_TA_HUND_C[h]} {_ta_below_100(r)}"


def _ta_words(n: int) -> str:
    if n < 1000:
        return _ta_below_1000(n)
    parts = []
    if n >= 100000:
        lakhs, n = divmod(n, 100000)
        parts.append(("ஒரு" if lakhs == 1 else _ta_words(lakhs)) + (" லட்சம்" if n == 0 else " லட்சத்து"))
    if n >= 1000:
        th, n = divmod(n, 1000)
        word = _TA_THOU.get(th) or f"{_ta_below_1000(th)} ஆயிரம்"
        if n:
            word = word[:-2] + "த்து" if word.endswith("ம்") else word
        parts.append(word)
    if n:
        parts.append(_ta_below_1000(n))
    return " ".join(parts)


def _hi(n: int) -> str:
    if n == 0:
        return "शून्य"
    parts = []
    for div, name in [(10000000, "करोड़"), (100000, "लाख"), (1000, "हज़ार"), (100, "सौ")]:
        if n >= div:
            parts.append(f"{_hi(n // div)} {name}")
            n %= div
    if n:
        parts.append(_HI_1_99[n - 1])
    return " ".join(parts)


def number_to_words(n: float, lang: str = "en") -> str:
    """Speak a number as words. Decimals are spoken as '<int> point <digits>'."""
    if n is None:
        return ""
    neg = n < 0
    n = abs(n)
    whole = int(round(n)) if abs(n - round(n)) < 1e-9 else int(n)
    frac = "" if abs(n - whole) < 1e-9 else f"{n:.2f}".split(".")[1].rstrip("0")
    fn = {"ta": _ta_words, "hi": _hi}.get(lang, _en)
    words = fn(whole)
    if frac:
        point = {"ta": "புள்ளி", "hi": "दशमलव"}.get(lang, "point")
        digit = {"ta": _TA_UNITS, "hi": ["शून्य"] + _HI_1_99[:9]}.get(lang, _EN_SMALL[:10])
        words += f" {point} " + " ".join(digit[int(d)] for d in frac)
    if neg:
        words = {"ta": "கழித்தல் ", "hi": "ऋण "}.get(lang, "minus ") + words
    return words
