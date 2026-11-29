import pytest

from app.finance import THRESHOLDS, compute, monthly_irr, red_flags


def test_irr_known_annuity():
    # 1% per month, 12 months: EMI for 10,000 is 888.49
    r = monthly_irr(10000, 888.49, 12)
    assert r == pytest.approx(0.01, abs=1e-5)


def test_irr_zero_interest():
    assert monthly_irr(1200, 100, 12) == 0.0


def test_irr_invalid():
    assert monthly_irr(0, 100, 12) is None
    assert monthly_irr(1000, 0, 12) is None


def test_sample_microfinance_numbers():
    v = {"principal": 50000, "emi": 4950, "tenure_months": 12, "processing_fee": 1500}
    d = compute(v)
    assert d["total_repaid"] == 59400
    assert d["extra_cost"] == 10900                  # 59400 + 1500 - 50000
    assert d["yearly_rate_without_fees_pct"] == pytest.approx(33, abs=0.5)
    assert d["yearly_rate_pct"] == pytest.approx(39.2, abs=0.5)   # fees included
    assert d["yearly_rate_pct"] > THRESHOLDS["max_yearly_rate_pct"]


def test_red_flags_sample():
    v = {"principal": 50000, "emi": 4950, "tenure_months": 12, "processing_fee": 1500, "late_penalty": 500,
         "default_consequence": {"auction": False}, "prepayment": None}
    codes = [f["code"] if f["code"] != "missing" else "missing:" + f["field"] for f in red_flags(v, compute(v))]
    assert "high_interest" in codes
    assert "high_penalty" in codes          # 500 is 10% of 4950
    assert "high_fee" not in codes          # exactly 3% is not "above"
    assert "missing:prepayment" in codes


def test_no_flags_for_fair_loan():
    v = {"principal": 50000, "emi": 4400, "tenure_months": 12, "processing_fee": 500, "late_penalty": 100,
         "default_consequence": {"auction": False}, "prepayment": {"allowed": True, "charge": 0}}
    assert red_flags(v, compute(v)) == []
