from app.explain import explain, fmt_inr
from app.extract import extract_fields, missing_key_fields, values
from app.finance import compute
from app.qa import answer_offline, check_answer, detect_intent
from app.sample_loan import SAMPLE_FALLBACK_VALUES, SAMPLES


def test_microfinance_sample_fully_extracted():
    f = extract_fields(SAMPLES["microfinance"])
    v = values(f)
    for k, expected in SAMPLE_FALLBACK_VALUES["microfinance"].items():
        assert v[k] == expected, k
    assert v["default_consequence"]["after_missed"] == 3
    assert v["default_consequence"]["credit_bureau"] is True
    assert v["prepayment"] is None                      # not in the paper -> null, not a guess
    assert f["emi"]["source_text"] and "4,950" in f["emi"]["source_text"]
    assert 0 < f["emi"]["confidence"] <= 1


def test_gold_sample_fully_extracted():
    v = values(extract_fields(SAMPLES["gold"]))
    for k, expected in SAMPLE_FALLBACK_VALUES["gold"].items():
        assert v[k] == expected, k
    assert v["default_consequence"]["auction"] is True
    assert v["default_consequence"]["after_missed"] == 2
    assert v["prepayment"]["charge"] == 0


def test_noisy_ocr_variants():
    text = """ABC FINANCE LTD
    Loan amount Rs 25,000/-
    Repayment in twelve monthly instalments of Rs.2,350
    Processing fee: 2% of loan amount
    Late fee Rs 200 per delayed EMI"""
    v = values(extract_fields(text))
    assert v["principal"] == 25000
    assert v["emi"] == 2350
    assert v["tenure_months"] == 12
    assert v["processing_fee"] == 500
    assert v["late_penalty"] == 200


def test_bad_photo_reports_missing_fields():
    f = extract_fields("blurry ... loan ... sign here")
    assert set(missing_key_fields(f)) == {"principal", "emi", "tenure_months"}


def test_explain_all_languages_and_missing_said_aloud():
    v = values(extract_fields(SAMPLES["microfinance"]))
    d = compute(v)
    for lang in ("ta", "hi", "en"):
        cards = explain(v, d, lang)
        assert [c["key"] for c in cards][:3] == ["principal", "emi", "tenure_months"]
        pre = next(c for c in cards if c["key"] == "prepayment")
        assert pre["missing"] is True and pre["spoken_text"]
        assert all(c["spoken_text"] for c in cards)
        # spoken text uses words, not digits
        assert not any(ch.isdigit() for c in cards for ch in c["spoken_text"])
    assert fmt_inr(123456) == "₹1,23,456"


def test_offline_qa():
    v = values(extract_fields(SAMPLES["microfinance"]))
    d = compute(v)
    assert detect_intent("What if I miss one payment?")[0] == "late"
    assert detect_intent("ஒரு தவணை கட்டாவிட்டால் என்ன ஆகும்?")[0] == "late"
    assert detect_intent("how many months")[0] == "months"
    assert detect_intent("total how much")[0] == "total"
    a = answer_offline(v, d, "What if I miss one payment?", "en")
    assert "five hundred" in a["answer"] and a["grounded_fields"] == ["late_penalty"]
    # not in the paper -> say so
    a = answer_offline(v, d, "Can I pay early?", "en")
    assert "does not say" in a["answer"]
    a = answer_offline(v, d, "What colour is the sky?", "en")
    assert "does not say" in a["answer"]


def test_check_answers():
    v = values(extract_fields(SAMPLES["microfinance"]))
    assert check_answer(v, 0, "naalu aayiram thollaayiram aimbathu", "ta")["correct"]
    assert check_answer(v, 0, "5000", "en")["correct"]            # within 5%
    assert not check_answer(v, 0, "4000", "en")["correct"]
    assert check_answer(v, 1, "பன்னிரண்டு மாதம்", "ta")["correct"]
    assert check_answer(v, 2, "I have to pay a fine", "en")["correct"]
    assert check_answer(v, 2, "அபராதம் கட்டணும்", "ta")["correct"]
    assert check_answer(v, 2, "पाँच सौ रुपये", "hi")["correct"]  # penalty amount
    r = check_answer(v, 2, "nothing", "en")
    assert not r["correct"] and "five hundred" in r["feedback_spoken"]


def test_wrapped_lines_like_ocr():
    """OCR returns the sample image line by line (wrapped at ~70 chars)."""
    import textwrap
    for kind in ("microfinance", "gold"):
        wrapped = "\n".join("\n".join(textwrap.wrap(p, 70)) if p.strip() else ""
                            for p in SAMPLES[kind].split("\n"))
        v = values(extract_fields(wrapped))
        for k, expected in SAMPLE_FALLBACK_VALUES[kind].items():
            assert v[k] == expected, (kind, k)


def test_offline_qa_more_questions():
    from app.finance import red_flags
    v = values(extract_fields(SAMPLES["microfinance"]))
    d = compute(v)
    flags = red_flags(v, d)
    ask = lambda q, lang="en": answer_offline(v, d, q, lang, flags)["answer"]
    assert "fifty thousand" in ask("How much is the loan?")
    assert "fifty thousand" in ask("How much money will I get?")
    assert "ஐம்பது" in ask("லோன் எவ்வளவு?", "ta")
    assert "Sample Microfinance" in ask("Who is giving the loan?")
    assert "Sample Microfinance" in ask("Which company is this?")
    assert "gold or any property" in ask("Will they take my house?")
    assert "bad borrower" in ask("Will my credit score be affected?")
    a = ask("Is this loan safe?")
    assert "three warnings" in a and "cannot decide" in a and "safe" not in a.lower()
    # still honest when the paper is silent
    assert "does not say" in ask("Can I close the loan early?")
