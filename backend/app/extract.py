"""Rule-based field extraction from English loan agreements (offline mode).

Every field is returned as {"value": ..., "confidence": 0..1, "source_text": "..."}.
A field that is not found has value None, and the app says so out loud.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from .numbers import parse_spoken_number

FIELD_KEYS = [
    "lender", "principal", "emi", "tenure_months", "processing_fee", "late_penalty",
    "overdue_interest_pct_month", "interest_rate", "collateral", "default_consequence", "prepayment",
]
KEY_FIELDS = ["principal", "emi", "tenure_months"]  # without these the photo is "unclear"

_AMT = r"(?:rs\.?|r5\.?|inr|₹|rupees)\s*[:\-]?\s*([0-9][0-9,]*(?:\.\d{1,2})?)"
_AMT_RE = re.compile(_AMT, re.I)
_AMT_SUFFIX_RE = re.compile(r"\b([0-9][0-9,]{2,}(?:\.\d{1,2})?)\s*(?:/-|rupees|rs\b|inr\b)", re.I)
_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(p\.?\s?a\.?|per\s+annum|per\s+year|a\s+year|yearly|annual(?:ly)?|"
                     r"per\s+month|a\s+month|monthly|p\.?\s?m\.?)?", re.I)
_NUM_WORDS = r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|eighteen|twenty[\s-]?four|twenty|thirty[\s-]?six|forty[\s-]?eight|sixty"
_TENURE_RE = re.compile(
    rf"\b(\d{{1,3}}|{_NUM_WORDS})\s*(?:\(\s*[a-z\s-]+\s*\)\s*)?(?:equal\s+)?(?:monthly\s+)?"
    r"(months?|instal{1,2}ments?|emis?|weeks?)\b",
    re.I,
)
_GRAMS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:g|gm|gms|grams?)\b", re.I)
_LENDER_RE = re.compile(
    r"([A-Z][A-Za-z&\.]*(?:\s+[A-Z][A-Za-z&\.]*){0,5}\s+(?:PVT\.?\s*LTD\.?|PRIVATE\s+LIMITED|LTD\.?|LIMITED|BANK|FINANCE))",
    re.I,
)


def _f(value: Any = None, confidence: float = 0.0, source: Optional[str] = None) -> dict:
    return {"value": value, "confidence": round(confidence, 2) if value is not None else 0.0,
            "source_text": source.strip()[:200] if (source and value is not None) else None}


def _to_num(s: str) -> Optional[float]:
    try:
        v = float(s.replace(",", ""))
        return int(v) if v.is_integer() else v
    except ValueError:
        return None


_NEW_ITEM = re.compile(r"^\s*(?:\d{1,2}\s*[\.\)]|[A-Z][A-Za-z /&]{2,40}:|[-•*]\s)")


def _unwrap(text: str) -> str:
    """OCR breaks long sentences across lines. Re-join a line onto the previous one
    unless it looks like a new numbered item / 'Heading:' or the previous line ended a sentence."""
    out: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            out.append("")
            continue
        prev = out[-1] if out else ""
        continues = bool(prev) and not _NEW_ITEM.match(s) and not prev.isupper() and (
            s[0].islower()
            or bool(re.match(r"^[\d₹(]", s))
            or bool(re.search(r"(?:\b(?:of|the|a|an|to|in|at|for|and|or|by|with|on|is|are|be|will|may|rs\.?|inr)"
                              r"|[,\-–(₹])\s*$", prev, re.I))
        )
        if continues:
            out[-1] = prev + " " + s
        else:
            out.append(s)
    return "\n".join(out)


def _sentences(text: str) -> list[str]:
    # split on new lines and on full stops that end a sentence (not "Rs." / decimals)
    parts = re.split(r"\n+|(?<![Rr]s)(?<!\d)\.(?=\s+[A-Z0-9])", _unwrap(text))
    return [p.strip() for p in parts if p and p.strip()]


def _amounts(s: str) -> list[float]:
    vals = [_to_num(m.group(1)) for m in _AMT_RE.finditer(s)]
    vals += [_to_num(m.group(1)) for m in _AMT_SUFFIX_RE.finditer(s)]
    return [v for v in vals if v is not None and v > 0]


def _find(sents: list[str], include: str, exclude: Optional[str] = None) -> list[str]:
    inc = re.compile(include, re.I)
    exc = re.compile(exclude, re.I) if exclude else None
    return [s for s in sents if inc.search(s) and not (exc and exc.search(s))]


def extract_fields(text: str) -> dict:
    text = (text or "").replace("₹", "Rs. ")
    sents = _sentences(text)
    fields: dict[str, dict] = {k: _f() for k in FIELD_KEYS}

    # Lender
    m = _LENDER_RE.search(text)
    if m:
        name = re.sub(r"\s+", " ", m.group(1)).strip()
        fields["lender"] = _f(name.title().replace("Pvt Ltd", "Pvt Ltd"), 0.7, m.group(0))

    # Principal
    for s in _find(sents, r"loan\s+amount|sum\s+of|principal|amount\s+of\s+(?:the\s+)?loan|loan\s+of|sanctioned"):
        a = _amounts(s)
        if a:
            fields["principal"] = _f(a[0], 0.9, s)
            break

    # EMI
    for s in _find(sents, r"\bemi\b|instal{1,2}ment|monthly\s+payment|per\s+month|each\s+month|every\s+month",
                   r"penalt|late|overdue|fee|charge"):
        a = [v for v in _amounts(s) if v != fields["principal"]["value"]]
        if a:
            fields["emi"] = _f(a[0], 0.85, s)
            break

    # Tenure
    for s in _find(sents, r"month|instal{1,2}ment|tenure|period|emi"):
        for tm in _TENURE_RE.finditer(s):
            raw, unit = tm.group(1), tm.group(2).lower()
            n = _to_num(raw) if raw[0].isdigit() else parse_spoken_number(raw.replace("-", " "))
            if not n or n > 120:
                continue
            if unit.startswith("week"):
                continue  # weekly loans: prototype only supports monthly
            # "fails to pay 3 consecutive instalments" is not the tenure
            if re.search(r"fail|miss|default|consecutive|overdue", s[max(0, tm.start() - 40):tm.end()], re.I):
                continue
            fields["tenure_months"] = _f(int(n), 0.85 if unit.startswith("month") or "tenure" in s.lower() else 0.7, s)
            break
        if fields["tenure_months"]["value"]:
            break

    # Processing fee
    for s in _find(sents, r"processing\s+(?:fee|charge)|documentation\s+(?:fee|charge)|admin(?:istrative)?\s+(?:fee|charge)"):
        a = _amounts(s)
        if a:
            fields["processing_fee"] = _f(a[0], 0.9, s)
            break
        pm = _PCT_RE.search(s)
        if pm and fields["principal"]["value"]:
            fee = round(float(pm.group(1)) / 100 * fields["principal"]["value"])
            fields["processing_fee"] = _f(fee, 0.7, s)
            break

    # Late penalty + overdue interest
    for s in _find(sents, r"penalt|late\s+(?:fee|payment|charge)|delay|overdue|bounce|missed"):
        a = _amounts(s)
        if a and fields["late_penalty"]["value"] is None:
            fields["late_penalty"] = _f(a[0], 0.85, s)
        for pm in _PCT_RE.finditer(s):
            period = (pm.group(2) or "").lower()
            if re.search(r"overdue|penal|late|delay", s, re.I):
                pct = float(pm.group(1))
                if "annum" in period or "year" in period or "p.a" in period or "pa" == period.replace(".", "").replace(" ", ""):
                    pct = pct / 12
                fields["overdue_interest_pct_month"] = _f(round(pct, 2), 0.75, s)
                break

    # Stated interest rate (not overdue interest)
    for s in _find(sents, r"interest|rate", r"overdue|penal|late|delay"):
        pm = _PCT_RE.search(s)
        if pm:
            period = (pm.group(2) or "").lower().replace(".", "").replace(" ", "")
            per = "month" if ("month" in period or period == "pm") else "year"
            fields["interest_rate"] = _f({"pct": float(pm.group(1)), "per": per}, 0.8, s)
            break

    # Collateral
    csents = _find(sents, r"gold|pledge|collateral|security|secured|ornament|mortgage|guarant",
                   r"finance\s+(?:ltd|limited|pvt)|^\s*gold\s+loan\s+agreement\s*$")
    none_s = [s for s in csents if re.search(
        r"unsecured|no\s+collateral|no\s+security|not\s+required|without\s+(?:any\s+)?collateral", s, re.I)]
    gold_s = [s for s in csents if re.search(r"gold|ornament", s, re.I)]
    if none_s:
        fields["collateral"] = _f({"type": "none", "gold_grams": None}, 0.85, none_s[0])
    elif gold_s:
        best = next((s for s in gold_s if _GRAMS_RE.search(s)), gold_s[0])
        g = _GRAMS_RE.search(best)
        fields["collateral"] = _f({"type": "gold", "gold_grams": float(g.group(1)) if g else None}, 0.85, best)
    elif csents:
        s = csents[0]
        fields["collateral"] = _f({"type": "other", "gold_grams": None, "text": s.strip()[:120]}, 0.6, s)

    # Default consequences
    dsents = _find(sents, r"default|fails?\s+to\s+pay|miss(?:es|ed)?\s+\d|auction|recover|legal|seiz")
    if dsents:
        s = " ".join(dsents)
        low = s.lower()
        mm = re.search(r"(\d+|two|three|four|five|six)\s*(?:consecutive\s+)?(?:missed\s+)?(?:instal{1,2}ments?|emis?|payments?)", low)
        after = None
        if mm:
            after = int(_to_num(mm.group(1)) or parse_spoken_number(mm.group(1)) or 0) or None
        fields["default_consequence"] = _f({
            "auction": "auction" in low or "sell" in low,
            "after_missed": after,
            "full_due": bool(re.search(r"entire|whole|full|immediately\s+payable|outstanding", low)),
            "credit_bureau": bool(re.search(r"credit\s+bureau|cibil|credit\s+score", low)),
            "legal": bool(re.search(r"legal|court|recovery\s+action", low)),
        }, 0.75, dsents[0])

    # Prepayment
    for s in _find(sents, r"prepay|pre-pay|fore-?clos|close[ds]?\s+early|early\s+closure|part\s+payment|before\s+(?:the\s+)?due"):
        low = s.lower()
        no_charge = bool(re.search(r"without\s+(?:any\s+)?(?:charge|fee|penalty)|no\s+(?:charge|fee|penalty)|free", low))
        a = _amounts(s)
        pm = _PCT_RE.search(s)
        fields["prepayment"] = _f({
            "allowed": not re.search(r"not\s+(?:be\s+)?(?:allowed|permitted)", low),
            "charge": 0 if no_charge else (a[0] if a else None),
            "charge_pct": None if no_charge or not pm else float(pm.group(1)),
        }, 0.75, s)
        break

    return fields


def missing_key_fields(fields: dict) -> list[str]:
    return [k for k in KEY_FIELDS if fields.get(k, {}).get("value") in (None, 0)]


def values(fields: dict) -> dict:
    """Flatten {key: {value,...}} -> {key: value}."""
    return {k: (v or {}).get("value") for k, v in fields.items()}
