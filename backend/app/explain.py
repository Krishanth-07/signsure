"""Spoken explanations in Tamil / Hindi / English, built ONLY from extracted fields.

Rules: one simple point per card (< 20 s spoken), everyday words, no legal jargon.
Numbers are displayed as digits and spoken as words.
"""
from __future__ import annotations

from typing import Optional

from .numbers import number_to_words

LANGS = ["ta", "hi", "en"]


def fmt_inr(n: Optional[float]) -> str:
    """Indian digit grouping: 123456 -> ₹1,23,456."""
    if n is None:
        return "—"
    n = int(round(n))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups) + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


def W(n: Optional[float], lang: str) -> str:
    """Number spoken as words."""
    if n is None:
        return ""
    if isinstance(n, float) and not n.is_integer():
        n = round(n, 1)
    return number_to_words(n, lang)


TITLES = {
    "principal":      {"en": "Loan amount", "ta": "கடன் தொகை", "hi": "कर्ज़ की रकम"},
    "emi":            {"en": "Monthly payment", "ta": "மாதத் தவணை", "hi": "महीने की किस्त"},
    "tenure_months":  {"en": "Number of payments", "ta": "எத்தனை தவணைகள்", "hi": "कितनी किस्तें"},
    "total_repaid":   {"en": "Total you will repay", "ta": "மொத்தம் திருப்பிக் கட்டுவது", "hi": "कुल वापसी"},
    "extra_cost":     {"en": "Extra cost of this loan", "ta": "இந்தக் கடனின் கூடுதல் செலவு", "hi": "इस कर्ज़ का अतिरिक्त खर्च"},
    "processing_fee": {"en": "Processing fee", "ta": "கட்டணம் (ஃபீஸ்)", "hi": "फीस"},
    "late_penalty":   {"en": "Late payment fine", "ta": "தாமத அபராதம்", "hi": "देरी का जुर्माना"},
    "collateral":     {"en": "Gold or security", "ta": "தங்கம் / அடமானம்", "hi": "सोना / गिरवी"},
    "default_consequence": {"en": "If you cannot pay", "ta": "கட்ட முடியாவிட்டால்", "hi": "अगर नहीं चुका पाए"},
    "prepayment":     {"en": "Paying early", "ta": "முன்கூட்டியே கட்டுதல்", "hi": "जल्दी चुकाना"},
}

ICONS = {
    "principal": "💰", "emi": "📅", "tenure_months": "🔢", "total_repaid": "🧮", "extra_cost": "➕",
    "processing_fee": "🧾", "late_penalty": "⏰", "collateral": "🪙", "default_consequence": "⚠️",
    "prepayment": "⏩",
}

# "This paper does not say <what>" phrases
WHAT = {
    "principal":      {"en": "the loan amount", "ta": "கடன் தொகை பற்றி", "hi": "कर्ज़ की रकम"},
    "emi":            {"en": "the monthly payment", "ta": "மாதத் தவணை பற்றி", "hi": "महीने की किस्त"},
    "tenure_months":  {"en": "how many months you must pay", "ta": "எத்தனை மாதம் கட்ட வேண்டும் என்று", "hi": "कितने महीने देना है, यह"},
    "total_repaid":   {"en": "the total you will repay", "ta": "மொத்தத் தொகை பற்றி", "hi": "कुल रकम"},
    "extra_cost":     {"en": "the full cost of the loan", "ta": "கடனின் முழுச் செலவு பற்றி", "hi": "कर्ज़ का पूरा खर्च"},
    "processing_fee": {"en": "any fee", "ta": "கட்டணம் பற்றி", "hi": "कोई फीस"},
    "late_penalty":   {"en": "the fine for paying late", "ta": "தாமத அபராதம் பற்றி", "hi": "देरी का जुर्माना"},
    "collateral":     {"en": "whether you must give gold or property", "ta": "தங்கம் அல்லது அடமானம் பற்றி", "hi": "सोना या गिरवी के बारे में"},
    "default_consequence": {"en": "what happens if you cannot pay", "ta": "கட்ட முடியாவிட்டால் என்ன ஆகும் என்று", "hi": "न चुका पाने पर क्या होगा, यह"},
    "prepayment":     {"en": "what happens if you pay early", "ta": "முன்கூட்டியே கட்டினால் என்ன ஆகும் என்று", "hi": "जल्दी चुकाने पर क्या होगा, यह"},
}

MISSING = {
    "en": "This paper does not say {what}. Please ask the officer and get it in writing.",
    "ta": "இந்தக் காகிதம் {what} சொல்லவில்லை. அலுவலரிடம் கேட்டு, எழுத்தில் வாங்குங்கள்.",
    "hi": "इस कागज़ में {what} नहीं लिखा है. अधिकारी से पूछें और लिखित में लें.",
}

NOT_IN_DOC = {
    "en": "This paper does not say. Please ask the officer and get it in writing.",
    "ta": "இந்தக் காகிதம் இதைச் சொல்லவில்லை. அலுவலரிடம் கேட்டு, எழுத்தில் வாங்குங்கள்.",
    "hi": "इस कागज़ में यह नहीं लिखा है. अधिकारी से पूछें और लिखित में लें.",
}

S = {  # spoken templates
    "principal": {
        "en": "You will get a loan of {w} rupees.",
        "ta": "உங்களுக்கு {w} ரூபாய் கடன் கிடைக்கும்.",
        "hi": "आपको {w} रुपये का कर्ज़ मिलेगा.",
    },
    "emi": {
        "en": "Every month you must pay {w} rupees.",
        "ta": "ஒவ்வொரு மாதமும் நீங்கள் {w} ரூபாய் கட்ட வேண்டும்.",
        "hi": "हर महीने आपको {w} रुपये देने होंगे.",
    },
    "tenure_months": {
        "en": "You must pay {w} times, once every month.",
        "ta": "நீங்கள் {w} மாதங்கள், மாதம் ஒரு முறை கட்ட வேண்டும்.",
        "hi": "आपको {w} महीने, हर महीने एक बार देना होगा.",
    },
    "total_repaid": {
        "en": "In total you will pay back {w} rupees.",
        "ta": "மொத்தமாக நீங்கள் {w} ரூபாய் திருப்பிக் கட்டுவீர்கள்.",
        "hi": "कुल मिलाकर आप {w} रुपये वापस देंगे.",
    },
    "extra_cost": {
        "en": "You will pay {w} rupees more than you borrow. That is the interest and fees.",
        "ta": "நீங்கள் வாங்குவதை விட {w} ரூபாய் கூடுதலாகக் கட்டுவீர்கள். இது வட்டியும் கட்டணமும் சேர்ந்தது.",
        "hi": "आप जितना लेते हैं, उससे {w} रुपये ज़्यादा देंगे. यह ब्याज और फीस मिलाकर है.",
    },
    "rate": {
        "en": " That is about {r} percent a year.",
        "ta": " இது வருடத்திற்கு சுமார் {r} சதவீதம் வட்டி.",
        "hi": " यह साल का लगभग {r} प्रतिशत ब्याज है.",
    },
    "processing_fee": {
        "en": "They will take a fee of {w} rupees at the start.",
        "ta": "ஆரம்பத்திலேயே {w} ரூபாய் கட்டணம் எடுத்துக்கொள்வார்கள்.",
        "hi": "शुरू में ही {w} रुपये फीस ली जाएगी.",
    },
    "late_penalty": {
        "en": "If you pay late, you must pay {w} rupees extra as a fine, each time.",
        "ta": "தாமதமாகக் கட்டினால், ஒவ்வொரு முறையும் {w} ரூபாய் அபராதம் கட்ட வேண்டும்.",
        "hi": "देर से देने पर हर बार {w} रुपये जुर्माना देना होगा.",
    },
    "overdue": {
        "en": " Also, {o} percent extra interest every month on the late amount.",
        "ta": " மேலும், தாமதமான தொகைக்கு மாதம் {o} சதவீதம் கூடுதல் வட்டி.",
        "hi": " साथ ही, बकाया रकम पर हर महीने {o} प्रतिशत अतिरिक्त ब्याज.",
    },
    "coll_none": {
        "en": "You do not need to give gold or any property for this loan.",
        "ta": "இந்தக் கடனுக்கு தங்கமோ சொத்தோ கொடுக்க வேண்டியதில்லை.",
        "hi": "इस कर्ज़ के लिए सोना या संपत्ति नहीं देनी है.",
    },
    "coll_gold": {
        "en": "You must give your gold{g} to the lender. They keep it until you finish paying.",
        "ta": "உங்கள் தங்கத்தை{g} கடன் கொடுப்பவரிடம் கொடுக்க வேண்டும். முழுவதும் கட்டும் வரை அவர்கள் வைத்திருப்பார்கள்.",
        "hi": "आपको अपना सोना{g} देना होगा. पूरा पैसा चुकाने तक वे इसे रखेंगे.",
    },
    "grams": {"en": ", {w} grams,", "ta": " ({w} கிராம்)", "hi": " ({w} ग्राम)"},
    "coll_other": {
        "en": "This loan needs some security. Ask the officer what you must give.",
        "ta": "இந்தக் கடனுக்கு ஏதோ அடமானம் தேவை. என்ன கொடுக்க வேண்டும் என்று அலுவலரிடம் கேளுங்கள்.",
        "hi": "इस कर्ज़ के लिए कुछ गिरवी चाहिए. अधिकारी से पूछें कि क्या देना है.",
    },
    "def_auction_n": {
        "en": "If you miss {n} payments, they can sell your gold.",
        "ta": "{n} தவணை கட்டாவிட்டால், உங்கள் தங்கத்தை ஏலம் விடலாம்.",
        "hi": "{n} किस्तें न देने पर वे आपका सोना नीलाम कर सकते हैं.",
    },
    "def_auction": {
        "en": "If you stop paying, they can sell your gold.",
        "ta": "கட்டுவதை நிறுத்தினால், உங்கள் தங்கத்தை ஏலம் விடலாம்.",
        "hi": "पैसे देना बंद करने पर वे आपका सोना नीलाम कर सकते हैं.",
    },
    "def_full_n": {
        "en": "If you miss {n} payments in a row, you must pay the whole remaining loan at once.",
        "ta": "தொடர்ந்து {n} தவணை கட்டாவிட்டால், மீதி முழுக் கடனையும் ஒரே நேரத்தில் கட்ட வேண்டும்.",
        "hi": "लगातार {n} किस्तें न देने पर बाकी पूरा कर्ज़ एक साथ देना होगा.",
    },
    "def_full": {
        "en": "If you stop paying, you must pay the whole remaining loan at once.",
        "ta": "கட்டுவதை நிறுத்தினால், மீதி முழுக் கடனையும் ஒரே நேரத்தில் கட்ட வேண்டும்.",
        "hi": "पैसे देना बंद करने पर बाकी पूरा कर्ज़ एक साथ देना होगा.",
    },
    "def_generic": {
        "en": "If you stop paying, the lender can take action against you.",
        "ta": "கட்டுவதை நிறுத்தினால், கடன் கொடுப்பவர் நடவடிக்கை எடுக்கலாம்.",
        "hi": "पैसे देना बंद करने पर कर्ज़ देने वाला कार्रवाई कर सकता है.",
    },
    "def_bureau": {
        "en": " Your name can be marked as a bad borrower, so new loans become hard.",
        "ta": " உங்கள் பெயர் கெட்ட கடனாளி பட்டியலில் சேரலாம். பிறகு கடன் கிடைப்பது கடினம்.",
        "hi": " आपका नाम खराब कर्ज़दार की सूची में जा सकता है, फिर कर्ज़ मिलना मुश्किल होगा.",
    },
    "def_legal": {
        "en": " They can also go to court.",
        "ta": " அவர்கள் நீதிமன்றத்துக்கும் போகலாம்.",
        "hi": " वे अदालत भी जा सकते हैं.",
    },
    "pre_free": {
        "en": "You can close the loan early with no extra charge.",
        "ta": "கூடுதல் கட்டணம் இல்லாமல் கடனை முன்கூட்டியே முடிக்கலாம்.",
        "hi": "बिना अतिरिक्त फीस के कर्ज़ जल्दी चुका सकते हैं.",
    },
    "pre_charge": {
        "en": "You can close the loan early, but they charge {w} rupees for it.",
        "ta": "கடனை முன்கூட்டியே முடிக்கலாம், ஆனால் அதற்கு {w} ரூபாய் கட்டணம்.",
        "hi": "कर्ज़ जल्दी चुका सकते हैं, पर इसके लिए {w} रुपये फीस है.",
    },
    "pre_pct": {
        "en": "You can close the loan early, but they charge {w} percent for it.",
        "ta": "கடனை முன்கூட்டியே முடிக்கலாம், ஆனால் அதற்கு {w} சதவீதம் கட்டணம்.",
        "hi": "कर्ज़ जल्दी चुका सकते हैं, पर इसके लिए {w} प्रतिशत फीस है.",
    },
    "pre_no": {
        "en": "This paper says you cannot close the loan early.",
        "ta": "கடனை முன்கூட்டியே முடிக்க முடியாது என்று இந்தக் காகிதம் சொல்கிறது.",
        "hi": "इस कागज़ के अनुसार कर्ज़ जल्दी नहीं चुका सकते.",
    },
    "pre_unclear": {
        "en": "You can close the loan early. The paper does not say the charge. Ask the officer.",
        "ta": "கடனை முன்கூட்டியே முடிக்கலாம். கட்டணம் எவ்வளவு என்று சொல்லவில்லை. அலுவலரிடம் கேளுங்கள்.",
        "hi": "कर्ज़ जल्दी चुका सकते हैं. फीस कितनी है, यह नहीं लिखा. अधिकारी से पूछें.",
    },
}

FLAG_TITLES = {
    "high_interest": {"en": "Very high interest", "ta": "மிக அதிக வட்டி", "hi": "बहुत ज़्यादा ब्याज"},
    "high_penalty": {"en": "High late fine", "ta": "அதிக தாமத அபராதம்", "hi": "ज़्यादा देरी जुर्माना"},
    "high_fee": {"en": "High fee", "ta": "அதிக கட்டணம்", "hi": "ज़्यादा फीस"},
    "missing": {"en": "Not written in the paper", "ta": "காகிதத்தில் இல்லை", "hi": "कागज़ में नहीं लिखा"},
}
FLAG_TEXT = {
    "high_interest": {
        "en": "The interest is very high: about {r} percent a year. This is higher than usual. Ask the officer about it before you sign.",
        "ta": "வட்டி மிக அதிகம்: வருடத்திற்கு சுமார் {r} சதவீதம். இது வழக்கத்தை விட அதிகம். கையெழுத்து போடும் முன் அலுவலரிடம் கேளுங்கள்.",
        "hi": "ब्याज बहुत ज़्यादा है: साल का लगभग {r} प्रतिशत. यह आम से ज़्यादा है. दस्तख़त से पहले अधिकारी से पूछें.",
    },
    "high_penalty": {
        "en": "The late fine of {w} rupees is higher than usual. Ask the officer about it before you sign.",
        "ta": "{w} ரூபாய் தாமத அபராதம் வழக்கத்தை விட அதிகம். கையெழுத்து போடும் முன் அலுவலரிடம் கேளுங்கள்.",
        "hi": "{w} रुपये का देरी जुर्माना आम से ज़्यादा है. दस्तख़त से पहले अधिकारी से पूछें.",
    },
    "high_fee": {
        "en": "The fee of {w} rupees is higher than usual. Ask the officer about it before you sign.",
        "ta": "{w} ரூபாய் கட்டணம் வழக்கத்தை விட அதிகம். கையெழுத்து போடும் முன் அலுவலரிடம் கேளுங்கள்.",
        "hi": "{w} रुपये की फीस आम से ज़्यादा है. दस्तख़त से पहले अधिकारी से पूछें.",
    },
}

CHECK = {
    "correct": {"en": "Correct!", "ta": "சரி!", "hi": "सही!"},
    "confirm": {"en": "Did you say {w}?", "ta": "நீங்கள் {w} என்று சொன்னீர்களா?", "hi": "क्या आपने {w} कहा?"},
    "wrong_0": {
        "en": "Not quite. Every month you pay {w} rupees. For example, in the first month you pay {w}, and in the second month again {w}. Let me ask again.",
        "ta": "சரியில்லை. ஒவ்வொரு மாதமும் {w} ரூபாய் கட்டுவீர்கள். உதாரணமாக, முதல் மாதம் {w}, இரண்டாம் மாதம் மீண்டும் {w}. மறுபடி கேட்கிறேன்.",
        "hi": "पूरी तरह सही नहीं. हर महीने आप {w} रुपये देंगे. जैसे, पहले महीने {w}, दूसरे महीने फिर {w}. फिर से पूछते हैं.",
    },
    "wrong_1": {
        "en": "Not quite. You pay {w} times, once every month. If you start this month, you finish after {w} months. Let me ask again.",
        "ta": "சரியில்லை. நீங்கள் {w} மாதங்கள் கட்ட வேண்டும். இந்த மாதம் தொடங்கினால், {w} மாதம் கழித்து முடியும். மறுபடி கேட்கிறேன்.",
        "hi": "पूरी तरह सही नहीं. आपको {w} महीने देना है. इस महीने शुरू करें तो {w} महीने बाद खत्म होगा. फिर से पूछते हैं.",
    },
    "wrong_2": {
        "en": "Not quite. If you pay late, you pay a fine of {w} rupees. For example, if your {e} rupee payment is one week late, you pay {e} plus {w}. Let me ask again.",
        "ta": "சரியில்லை. தாமதமாகக் கட்டினால் {w} ரூபாய் அபராதம். உதாரணமாக, ஒரு வாரம் தாமதமானால், {e} உடன் {w} சேர்த்துக் கட்ட வேண்டும். மறுபடி கேட்கிறேன்.",
        "hi": "पूरी तरह सही नहीं. देर से देने पर {w} रुपये जुर्माना है. जैसे, एक हफ़्ता देर होने पर {e} के साथ {w} और देने होंगे. फिर से पूछते हैं.",
    },
    "wrong_2_generic": {
        "en": "Not quite. If you pay late, you must pay extra as a fine. Let me ask again.",
        "ta": "சரியில்லை. தாமதமாகக் கட்டினால், கூடுதலாக அபராதம் கட்ட வேண்டும். மறுபடி கேட்கிறேன்.",
        "hi": "पूरी तरह सही नहीं. देर से देने पर जुर्माना देना होगा. फिर से पूछते हैं.",
    },
}


def _card(key: str, lang: str, spoken: str, display: str) -> dict:
    return {"key": key, "title": TITLES[key][lang], "spoken_text": spoken.strip(),
            "display_value": display, "icon": ICONS[key], "missing": False}


def _missing(key: str, lang: str) -> dict:
    return {"key": key, "title": TITLES[key][lang], "spoken_text": MISSING[lang].format(what=WHAT[key][lang]),
            "display_value": "?", "icon": "❓", "missing": True}


def card_for(key: str, v: dict, d: dict, lang: str) -> dict:
    """One explanation card. Uses only extracted values `v` and derived numbers `d`."""
    if key in ("principal", "emi", "processing_fee"):
        n = v.get(key)
        if n in (None, 0) and not (key == "processing_fee" and n == 0):
            return _missing(key, lang)
        return _card(key, lang, S[key][lang].format(w=W(n, lang)), fmt_inr(n))
    if key == "tenure_months":
        n = v.get(key)
        if not n:
            return _missing(key, lang)
        return _card(key, lang, S[key][lang].format(w=W(n, lang)), str(n))
    if key == "total_repaid":
        n = d.get("total_repaid")
        if not n:
            return _missing(key, lang)
        return _card(key, lang, S[key][lang].format(w=W(n, lang)), fmt_inr(n))
    if key == "extra_cost":
        n = d.get("extra_cost")
        if n is None:
            return _missing(key, lang)
        spoken = S[key][lang].format(w=W(n, lang))
        rate = d.get("yearly_rate_pct")
        disp = fmt_inr(n)
        if rate is not None:
            spoken += S["rate"][lang].format(r=W(round(rate), lang))
            disp += f"  (~{round(rate)}% / yr)"
        return _card(key, lang, spoken, disp)
    if key == "late_penalty":
        n = v.get(key)
        o = v.get("overdue_interest_pct_month")
        if not n and not o:
            return _missing(key, lang)
        spoken = S[key][lang].format(w=W(n, lang)) if n else ""
        disp = fmt_inr(n) if n else ""
        if o:
            spoken += S["overdue"][lang].format(o=W(o, lang))
            disp += f" + {o:g}%/month"
        return _card(key, lang, spoken, disp.strip(" +"))
    if key == "collateral":
        c = v.get(key)
        if not c:
            return _missing(key, lang)
        if c.get("type") == "none":
            return _card(key, lang, S["coll_none"][lang], "✗")
        if c.get("type") == "gold":
            g = c.get("gold_grams")
            gtxt = S["grams"][lang].format(w=W(g, lang)) if g else ""
            card = _card(key, lang, S["coll_gold"][lang].format(g=gtxt), f"{g:g} g" if g else "🪙")
            return card
        return _card(key, lang, S["coll_other"][lang], "!")
    if key == "default_consequence":
        dc = v.get(key)
        if not dc:
            return _missing(key, lang)
        n = dc.get("after_missed")
        if dc.get("auction"):
            spoken = (S["def_auction_n"][lang].format(n=W(n, lang)) if n else S["def_auction"][lang])
        elif dc.get("full_due"):
            spoken = (S["def_full_n"][lang].format(n=W(n, lang)) if n else S["def_full"][lang])
        else:
            spoken = S["def_generic"][lang]
        if dc.get("credit_bureau"):
            spoken += S["def_bureau"][lang]
        if dc.get("legal"):
            spoken += S["def_legal"][lang]
        return _card(key, lang, spoken, "⚠️")
    if key == "prepayment":
        p = v.get(key)
        if not p:
            return _missing(key, lang)
        if not p.get("allowed", True):
            return _card(key, lang, S["pre_no"][lang], "✗")
        if p.get("charge") == 0:
            return _card(key, lang, S["pre_free"][lang], "✓ ₹0")
        if p.get("charge"):
            return _card(key, lang, S["pre_charge"][lang].format(w=W(p["charge"], lang)), fmt_inr(p["charge"]))
        if p.get("charge_pct"):
            return _card(key, lang, S["pre_pct"][lang].format(w=W(p["charge_pct"], lang)), f"{p['charge_pct']:g}%")
        return _card(key, lang, S["pre_unclear"][lang], "?")
    raise KeyError(key)


CARD_ORDER = ["principal", "emi", "tenure_months", "total_repaid", "extra_cost", "processing_fee",
              "late_penalty", "collateral", "default_consequence", "prepayment"]


def explain(v: dict, d: dict, lang: str) -> list[dict]:
    lang = lang if lang in LANGS else "en"
    return [card_for(k, v, d, lang) for k in CARD_ORDER]


def flag_messages(flag: dict) -> dict:
    """{lang: {title, spoken_text}} for one red flag."""
    out = {}
    for lang in LANGS:
        code = flag["code"]
        if code == "missing":
            text = MISSING[lang].format(what=WHAT[flag["field"]][lang])
        elif code == "high_interest":
            text = FLAG_TEXT[code][lang].format(r=W(round(flag["value"]), lang))
        else:
            text = FLAG_TEXT[code][lang].format(w=W(flag.get("amount"), lang))
        out[lang] = {"title": FLAG_TITLES[code][lang], "spoken_text": text}
    return out
