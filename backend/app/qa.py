"""Grounded question answering + the 3-question understanding check.

Answers come ONLY from extracted fields. If the paper doesn't say, we say so.
"""
from __future__ import annotations

import re
from typing import Optional

from . import explain as ex
from .numbers import normalize, parse_spoken_number

# (intent, card key, keyword regex). Order matters: first match wins.
# "advice" and "lender" have no card; they are answered from the red flags / lender name.
INTENTS: list[tuple[str, str, str]] = [
    ("advice", "",
     r"\bsafe|should i sign|can i sign|is it (good|ok|okay|fair)|is this (good|ok|okay|fair)|good loan|trust|cheat|fraud|"
     r"பாதுகாப்பா|நல்லதா|கையெழுத்து போடலாமா|நம்பலாமா|ஏமாற்று|"
     r"सुरक्षित|ठीक है|साइन कर|भरोसा|धोखा"),
    ("late", "late_penalty",
     r"late|miss|delay|penalt|fine|overdue|skip|தாமத|கட்டலை|கட்டாவிட்|கட்டவில்லை|தவறி|அபராத|லேட்|"
     r"देर|चूक|जुर्मान|छूट|नहीं दे पा|kattala|thamatham|abaratham"),
    ("gold", "collateral",
     r"gold|pledge|collateral|security|ornament|jewel|auction|house|property|land|"
     r"தங்க|நகை|அடமான|ஏல|வீடு|நிலம்|சொத்து|सोना|गहन|गिरवी|नीलाम|घर|ज़मीन|जमीन|संपत्ति|thangam|nagai"),
    ("prepay", "prepayment",
     r"early|prepay|pre pay|foreclos|close the loan|finish early|before time|முன்கூட்டி|சீக்கிரம்|முன்னாடியே|"
     r"जल्दी|पहले चुका|seekiram|munnadiye"),
    ("fees", "processing_fee",
     r"\bfee|processing|charge|கட்டணம்|ஃபீஸ்|शुल्क|फीस|प्रोसेसिंग|kattanam"),
    ("interest", "extra_cost",
     r"interest|rate|percent|extra|more than|வட்டி|சதவீத|கூடுதல்|ब्याज|प्रतिशत|ज़्यादा|vatti"),
    ("total", "total_repaid",
     r"total|altogether|in all|pay back|overall|மொத்த|திருப்பி|कुल|वापस|mottham|mothama"),
    ("emi", "emi",
     r"\bemi\b|monthly|every month|each month|per month|instal|மாதத் தவணை|மாதம் எவ்வளவு|மாசம் எவ்வளவு|தவணை|"
     r"किस्त|हर महीने|महीने का|maasam evvalavu|thavanai"),
    ("months", "tenure_months",
     r"how many months|how long|months|tenure|period|எத்தனை மாத|எத்தனை மாச|எவ்வளவு காலம்|कितने महीने|कब तक|"
     r"ethana maasam|ethanai maatham"),
    ("default", "default_consequence",
     r"default|cannot pay|can't pay|cant pay|stop paying|unable|no money|credit|cibil|score|blacklist|court|police|"
     r"கட்ட முடியல|கட்ட முடியா|பணம் இல்ல|கோர்ட்|போலீஸ்|नहीं चुका|पैसे नहीं|अदालत|पुलिस|katta mudiyala"),
    ("lender", "",
     r"\bwho\b|company|lender|which bank|bank name|name of|யார்|கம்பெனி|நிறுவனம்|வங்கி|कौन|कंपनी|बैंक"),
    ("amount", "principal",
     r"how much (is|was) (the|my|this) loan|how much (money )?will i (get|receive)|how much money|how much loan|"
     r"loan amount|amount of (the )?loan|borrow|loan எவ்வளவு|எவ்வளவு கடன்|கடன் எவ்வளவு|கடன் தொகை|கிடைக்கும்|"
     r"कितना कर्ज़|कर्ज़ कितना|कितना मिलेगा|loan kitna|loan evvalavu"),
]

LENDER = {
    "en": "This loan is from {name}.",
    "ta": "இந்தக் கடன் {name} நிறுவனத்திடமிருந்து.",
    "hi": "यह कर्ज़ {name} से है.",
}
ADVICE_FLAGS = {
    "en": "SignSure found {n} warnings: {titles}. SignSure cannot decide for you. Ask the officer about these before you sign.",
    "ta": "SignSure {n} எச்சரிக்கைகளைக் கண்டது: {titles}. முடிவு உங்களுடையது. கையெழுத்து போடும் முன் இவற்றைப் பற்றி அலுவலரிடம் கேளுங்கள்.",
    "hi": "SignSure को {n} चेतावनियाँ मिलीं: {titles}. फ़ैसला आपका है. दस्तख़त से पहले इनके बारे में अधिकारी से पूछें.",
}
ADVICE_CLEAR = {
    "en": "SignSure found no big warnings in this paper. Still, only sign when you understand every point.",
    "ta": "இந்தக் காகிதத்தில் பெரிய எச்சரிக்கை எதுவும் இல்லை. இருந்தாலும், எல்லாம் புரிந்த பிறகே கையெழுத்து போடுங்கள்.",
    "hi": "इस कागज़ में कोई बड़ी चेतावनी नहीं मिली. फिर भी, सब समझने के बाद ही दस्तख़त करें.",
}


def detect_intent(question: str) -> Optional[tuple[str, str]]:
    q = normalize(question)
    for intent, key, pat in INTENTS:
        if re.search(pat, q, re.I):
            return intent, key
    return None


def answer_offline(v: dict, d: dict, question: str, lang: str, flags: Optional[list] = None) -> dict:
    hit = detect_intent(question)
    if not hit:
        return {"answer": ex.NOT_IN_DOC[lang], "grounded_fields": [], "intent": None, "mode": "offline"}
    intent, key = hit
    if intent == "advice":
        # Never says a loan is "safe": it reports the warnings and leaves the decision to the borrower.
        flags = flags or []
        if not flags:
            return {"answer": ADVICE_CLEAR[lang], "grounded_fields": [], "intent": intent, "mode": "offline"}
        titles = ", ".join(ex.FLAG_TITLES[f["code"]][lang] for f in flags)
        return {"answer": ADVICE_FLAGS[lang].format(n=ex.W(len(flags), lang), titles=titles),
                "grounded_fields": ["red_flags"], "intent": intent, "mode": "offline"}
    if intent == "lender":
        name = v.get("lender")
        if not name:
            return {"answer": ex.NOT_IN_DOC[lang], "grounded_fields": [], "intent": intent, "mode": "offline"}
        return {"answer": LENDER[lang].format(name=name), "grounded_fields": ["lender"], "intent": intent,
                "mode": "offline"}
    card = ex.card_for(key, v, d, lang)
    if card["missing"]:
        return {"answer": ex.NOT_IN_DOC[lang], "grounded_fields": [], "intent": intent, "mode": "offline"}
    grounded = [key]
    answer = card["spoken_text"]
    # gold questions: also say what happens to the gold if they can't pay
    if intent == "gold" and (v.get("collateral") or {}).get("type") == "gold" and v.get("default_consequence"):
        answer += " " + ex.card_for("default_consequence", v, d, lang)["spoken_text"]
        grounded.append("default_consequence")
    return {"answer": answer, "grounded_fields": grounded, "intent": intent, "mode": "offline"}


# ---------------------------------------------------------------- check
PENALTY_WORDS = (
    r"penalt|fine|late fee|extra|charge|pay more|அபராத|தண்ட|ஃபைன்|பைன்|கூடுதல்|அதிகம்|"
    r"जुर्मान|दंड|पेनल्टी|ज़्यादा|abaratham|abaradham|fine|kattanam"
)


def _within(a: Optional[float], b: Optional[float], tol: float = 0.05) -> bool:
    return a is not None and b is not None and b != 0 and abs(a - b) <= tol * abs(b)


def check_answer(v: dict, question_index: int, transcript: str, lang: str) -> dict:
    lang = lang if lang in ex.LANGS else "en"
    parsed = parse_spoken_number(transcript)
    if question_index == 0:
        expected = v.get("emi")
        correct = _within(parsed, expected)
        wrong = ex.CHECK["wrong_0"][lang].format(w=ex.W(expected, lang))
    elif question_index == 1:
        expected = v.get("tenure_months")
        correct = _within(parsed, expected)
        wrong = ex.CHECK["wrong_1"][lang].format(w=ex.W(expected, lang))
    elif question_index == 2:
        expected = v.get("late_penalty")
        norm = normalize(transcript)
        correct = bool(re.search(PENALTY_WORDS, norm, re.I)) or _within(parsed, expected)
        if expected:
            wrong = ex.CHECK["wrong_2"][lang].format(w=ex.W(expected, lang), e=ex.W(v.get("emi"), lang))
        else:
            wrong = ex.CHECK["wrong_2_generic"][lang]
    else:
        raise ValueError("question_index must be 0, 1 or 2")

    return {
        "correct": bool(correct),
        "parsed_value": parsed,
        "expected_value": expected,
        "feedback_spoken": ex.CHECK["correct"][lang] if correct else wrong,
        # used by the frontend for low-confidence "Did you say ...?" prompts
        "confirm_spoken": ex.CHECK["confirm"][lang].format(w=ex.W(parsed, lang)) if parsed is not None else None,
    }


def answer_choices(v: dict, question_index: int, lang: str) -> list[dict]:
    """Tappable fallback answers after two silences. One is right."""
    if question_index == 0 and v.get("emi"):
        e = v["emi"]
        vals = [e, round(e * 0.5 / 50) * 50, round(e * 1.6 / 50) * 50]
        return [{"label": ex.fmt_inr(x), "transcript": str(x)} for x in sorted(set(vals))]
    if question_index == 1 and v.get("tenure_months"):
        n = v["tenure_months"]
        vals = sorted({n, max(1, n // 2), n * 2})
        unit = {"en": "months", "ta": "மாதம்", "hi": "महीने"}[lang]
        return [{"label": f"{x} {unit}", "transcript": str(x)} for x in vals]
    if question_index == 2:
        opts = {
            "en": [("I pay a fine", "fine"), ("Nothing happens", "nothing"), ("The loan is cancelled", "cancelled")],
            "ta": [("அபராதம் கட்ட வேண்டும்", "அபராதம்"), ("ஒன்றும் ஆகாது", "ஒன்றும் ஆகாது"), ("கடன் ரத்து ஆகும்", "ரத்து")],
            "hi": [("जुर्माना देना होगा", "जुर्माना"), ("कुछ नहीं होगा", "कुछ नहीं"), ("कर्ज़ रद्द होगा", "रद्द")],
        }[lang]
        return [{"label": a, "transcript": b} for a, b in opts]
    return []
