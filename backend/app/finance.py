"""Loan maths: effective interest (IRR via Newton's method) and red flags.

The red-flag THRESHOLDS below are EXAMPLE DEMO THRESHOLDS, NOT LEGAL LIMITS.
They exist to show how SignSure warns a borrower; a real deployment would take
them from a regulator or a partner NGO.
"""
from __future__ import annotations

from typing import Optional

# EXAMPLE DEMO THRESHOLDS — NOT LEGAL LIMITS.
THRESHOLDS = {
    "max_yearly_rate_pct": 26.0,      # effective yearly interest (APR incl. fees)
    "max_penalty_pct_of_emi": 5.0,    # late penalty as % of the monthly payment
    "max_fee_pct_of_loan": 3.0,       # processing fee as % of the loan
}

# Fields the borrower must know about. If the paper is silent, we warn.
MUST_KNOW = ["principal", "emi", "tenure_months", "late_penalty", "default_consequence", "prepayment"]


def monthly_irr(amount_received: float, emi: float, months: int, guess: float = 0.02) -> Optional[float]:
    """Monthly rate r such that amount_received = sum(emi / (1+r)^t, t=1..months).

    Newton's method. Returns None if inputs are invalid or it doesn't converge.
    """
    if not amount_received or not emi or not months or amount_received <= 0 or emi <= 0 or months <= 0:
        return None
    if emi * months <= amount_received:
        return 0.0
    r = guess
    for _ in range(100):
        f = -amount_received
        df = 0.0
        for t in range(1, months + 1):
            disc = (1 + r) ** -t
            f += emi * disc
            df += -t * emi * disc / (1 + r)
        if df == 0:
            return None
        step = f / df
        r -= step
        if r <= -0.99:
            r = 0.0001
        if abs(step) < 1e-12:
            return r
    return None


def compute(v: dict) -> dict:
    """Derived numbers from flat field values."""
    p, emi, n = v.get("principal"), v.get("emi"), v.get("tenure_months")
    fee = v.get("processing_fee") or 0
    out = {"total_repaid": None, "extra_cost": None, "monthly_rate_pct": None,
           "yearly_rate_pct": None, "yearly_rate_without_fees_pct": None, "effective_annual_pct": None}
    if emi and n:
        out["total_repaid"] = round(emi * n)
    if p and emi and n:
        out["extra_cost"] = round(emi * n + fee - p)
        r = monthly_irr(p - fee, emi, int(n))
        r0 = monthly_irr(p, emi, int(n))
        if r is not None:
            out["monthly_rate_pct"] = round(r * 100, 2)
            out["yearly_rate_pct"] = round(r * 12 * 100, 1)               # APR, fees included
            out["effective_annual_pct"] = round(((1 + r) ** 12 - 1) * 100, 1)  # compounded
        if r0 is not None:
            out["yearly_rate_without_fees_pct"] = round(r0 * 12 * 100, 1)
    return out


def red_flags(v: dict, derived: dict) -> list[dict]:
    flags: list[dict] = []
    rate = derived.get("yearly_rate_pct")
    if rate is not None and rate > THRESHOLDS["max_yearly_rate_pct"]:
        flags.append({"code": "high_interest", "value": rate, "threshold": THRESHOLDS["max_yearly_rate_pct"]})
    emi, pen = v.get("emi"), v.get("late_penalty")
    if emi and pen:
        pct = pen / emi * 100
        if pct > THRESHOLDS["max_penalty_pct_of_emi"]:
            flags.append({"code": "high_penalty", "value": round(pct, 1),
                          "threshold": THRESHOLDS["max_penalty_pct_of_emi"], "amount": pen})
    p, fee = v.get("principal"), v.get("processing_fee")
    if p and fee:
        pct = fee / p * 100
        if pct > THRESHOLDS["max_fee_pct_of_loan"] + 1e-9:
            flags.append({"code": "high_fee", "value": round(pct, 1),
                          "threshold": THRESHOLDS["max_fee_pct_of_loan"], "amount": fee})
    for k in MUST_KNOW:
        if v.get(k) in (None, 0, ""):
            flags.append({"code": "missing", "field": k})
    return flags
