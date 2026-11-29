"""Optional LLM mode (Anthropic). Every function returns None on ANY problem,
and the caller falls back to offline mode. The app never needs a key.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Optional

try:
    import anthropic
except Exception:  # pragma: no cover - SDK missing means offline mode only
    anthropic = None

log = logging.getLogger("signsure.llm")

DEFAULT_MODEL = "claude-opus-5-5"
# Models that accept server-side refusal fallbacks (fallbacks="default").
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1", "claude-sonnet-5-5"}
LANG_NAMES = {"ta": "Tamil", "hi": "Hindi", "en": "English"}

_client = None


def enabled() -> bool:
    return anthropic is not None and bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())


def model() -> str:
    return os.environ.get("ANTHROPIC_MODEL", "").strip() or DEFAULT_MODEL


def _get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic(timeout=30.0, max_retries=1)
    return _client


def _call_json(system: str, user: str, schema: dict, max_tokens: int = 4000) -> Optional[dict]:
    if not enabled() or anthropic is None:
        return None
    try:
        client = _get_client()
        kwargs: dict[str, Any] = dict(
            model=model(),
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        )
        if model() in _FALLBACK_MODELS:
            resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
        else:
            resp = client.messages.create(**kwargs)
        if resp.stop_reason in ("refusal", "max_tokens"):
            log.warning("LLM stop_reason=%s, using offline mode", resp.stop_reason)
            return None
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), None)
        return json.loads(text) if text else None
    except anthropic.APIConnectionError as e:
        log.warning("LLM network error, using offline mode: %s", e)
    except anthropic.RateLimitError as e:
        log.warning("LLM rate limited, using offline mode: %s", e)
    except anthropic.APIStatusError as e:
        log.warning("LLM API error %s, using offline mode: %s", getattr(e, "status_code", "?"), e)
    except Exception as e:  # bad JSON, SDK missing, anything else
        log.warning("LLM failed, using offline mode: %s", e)
    return None


# ------------------------------------------------------------------ extraction
_NUM_OR_NULL = {"type": ["number", "null"]}
_STR_OR_NULL = {"type": ["string", "null"]}
EXTRACT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["lender", "principal", "emi", "tenure_months", "processing_fee", "late_penalty",
                 "overdue_interest_pct_month", "collateral_type", "gold_grams", "default_auction",
                 "default_after_missed", "default_full_due", "default_credit_bureau", "default_legal",
                 "prepayment_mentioned", "prepayment_allowed", "prepayment_charge", "evidence"],
    "properties": {
        "lender": _STR_OR_NULL,
        "principal": _NUM_OR_NULL,
        "emi": _NUM_OR_NULL,
        "tenure_months": {"type": ["integer", "null"]},
        "processing_fee": _NUM_OR_NULL,
        "late_penalty": _NUM_OR_NULL,
        "overdue_interest_pct_month": _NUM_OR_NULL,
        "collateral_type": {"type": ["string", "null"], "enum": ["none", "gold", "other", None]},
        "gold_grams": _NUM_OR_NULL,
        "default_auction": {"type": ["boolean", "null"]},
        "default_after_missed": {"type": ["integer", "null"]},
        "default_full_due": {"type": ["boolean", "null"]},
        "default_credit_bureau": {"type": ["boolean", "null"]},
        "default_legal": {"type": ["boolean", "null"]},
        "prepayment_mentioned": {"type": "boolean"},
        "prepayment_allowed": {"type": ["boolean", "null"]},
        "prepayment_charge": _NUM_OR_NULL,
        "evidence": {
            "type": "array",
            "items": {"type": "object", "additionalProperties": False, "required": ["field", "quote"],
                      "properties": {"field": {"type": "string"}, "quote": {"type": "string"}}},
        },
    },
}


def extract_fields(text: str) -> Optional[dict]:
    """Returns fields in the same shape as extract.extract_fields, or None."""
    data = _call_json(
        "You extract loan terms from (possibly noisy OCR of) loan agreements in India. "
        "Use ONLY what the text states. If a value is not clearly stated, return null. Never guess. "
        "Amounts are in rupees as plain numbers. late_penalty is the fixed fine per late/missed instalment. "
        "For each non-null field, add an evidence item quoting the exact words from the text.",
        f"Agreement text:\n<<<\n{text[:20000]}\n>>>",
        EXTRACT_SCHEMA,
    )
    if not data:
        return None
    ev = {e["field"]: e["quote"] for e in data.get("evidence", []) if isinstance(e, dict)}

    def f(key, value, src_key=None):
        if value is None:
            return {"value": None, "confidence": 0.0, "source_text": None}
        return {"value": value, "confidence": 0.8, "source_text": (ev.get(src_key or key) or "")[:200] or None}

    collateral = None
    if data.get("collateral_type"):
        collateral = {"type": data["collateral_type"], "gold_grams": data.get("gold_grams")}
    default = None
    if any(data.get(k) is not None for k in ("default_auction", "default_after_missed", "default_full_due",
                                              "default_credit_bureau", "default_legal")):
        default = {"auction": bool(data.get("default_auction")), "after_missed": data.get("default_after_missed"),
                   "full_due": bool(data.get("default_full_due")),
                   "credit_bureau": bool(data.get("default_credit_bureau")), "legal": bool(data.get("default_legal"))}
    prepay = None
    if data.get("prepayment_mentioned"):
        prepay = {"allowed": data.get("prepayment_allowed") is not False,
                  "charge": data.get("prepayment_charge"), "charge_pct": None}
    return {
        "lender": f("lender", data.get("lender")),
        "principal": f("principal", data.get("principal")),
        "emi": f("emi", data.get("emi")),
        "tenure_months": f("tenure_months", data.get("tenure_months")),
        "processing_fee": f("processing_fee", data.get("processing_fee")),
        "late_penalty": f("late_penalty", data.get("late_penalty")),
        "overdue_interest_pct_month": f("overdue_interest_pct_month", data.get("overdue_interest_pct_month"), "late_penalty"),
        "interest_rate": {"value": None, "confidence": 0.0, "source_text": None},
        "collateral": f("collateral", collateral, "collateral_type"),
        "default_consequence": f("default_consequence", default, "default_auction"),
        "prepayment": f("prepayment", prepay, "prepayment_allowed"),
    }


# ------------------------------------------------------------------ explanation
def explain(cards: list[dict], values: dict, derived: dict, lang: str) -> Optional[list[dict]]:
    """Rewrite each card's spoken_text in simpler words. Keeps keys, numbers, order."""
    schema = {
        "type": "object", "additionalProperties": False, "required": ["items"],
        "properties": {"items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["key", "spoken_text"],
            "properties": {"key": {"type": "string"}, "spoken_text": {"type": "string"}}}}},
    }
    data = _call_json(
        f"You explain loan terms out loud to a borrower in rural Tamil Nadu with primary-school education. "
        f"Write in simple, everyday spoken {LANG_NAMES[lang]}. No legal words. One or two short sentences per item "
        f"(under 20 seconds spoken). Speak every number as words, not digits. Use ONLY the facts given in the JSON; "
        f"never add a term, number or promise that is not there. If an item says the paper does not say something, "
        f"keep that meaning.",
        json.dumps({"loan_fields": values, "computed": derived,
                    "items": [{"key": c["key"], "draft": c["spoken_text"]} for c in cards]}, ensure_ascii=False),
        schema,
    )
    if not data or not isinstance(data.get("items"), list):
        return None
    by_key = {i.get("key"): i.get("spoken_text") for i in data["items"] if isinstance(i, dict)}
    out = []
    for c in cards:
        t = by_key.get(c["key"])
        out.append({**c, "spoken_text": t.strip()} if isinstance(t, str) and t.strip() else c)
    return out


# ------------------------------------------------------------------ Q&A
def answer(values: dict, derived: dict, question: str, lang: str) -> Optional[dict]:
    schema = {
        "type": "object", "additionalProperties": False,
        "required": ["answer_found", "answer", "grounded_fields"],
        "properties": {"answer_found": {"type": "boolean"}, "answer": {"type": "string"},
                       "grounded_fields": {"type": "array", "items": {"type": "string"}}},
    }
    data = _call_json(
        f"You answer a borrower's question about their loan in simple spoken {LANG_NAMES[lang]}, in 1-2 short "
        f"sentences, speaking numbers as words. Answer ONLY from the loan JSON. If the JSON does not contain the "
        f"answer, set answer_found=false. grounded_fields lists the JSON keys you used. The question may mix Tamil, "
        f"Hindi and English words.",
        json.dumps({"loan_fields": values, "computed": derived, "question": question}, ensure_ascii=False),
        schema, max_tokens=2000,
    )
    if not data or not isinstance(data.get("answer"), str):
        return None
    allowed = set(values) | set(derived)
    return {"answer_found": bool(data.get("answer_found")), "answer": data["answer"].strip(),
            "grounded_fields": [g for g in data.get("grounded_fields", []) if g in allowed]}
