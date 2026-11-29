import pytest

from app.numbers import normalize, number_to_words, parse_spoken_number, parse_spoken_numbers


@pytest.mark.parametrize("text,expected", [
    # digits
    ("4950", 4950), ("4,950", 4950), ("Rs. 4950 only", 4950), ("₹4,950", 4950), ("1,00,000", 100000),
    ("4950rs", 4950), ("2.5 percent", 2.5),
    # English words
    ("four thousand nine hundred fifty", 4950),
    ("four thousand nine hundred and fifty rupees", 4950),
    ("twelve months", 12), ("fifty thousand", 50000), ("one lakh", 100000), ("a thousand", 1000),
    ("five hundred", 500), ("twenty-one", 21),
    # Tamil script
    ("நாலாயிரத்து தொள்ளாயிரத்து ஐம்பது", 4950),
    ("நான்காயிரத்து தொள்ளாயிரத்து ஐம்பது", 4950),
    ("நாலாயிரம் தொள்ளாயிரம் ஐம்பது", 4950),
    ("பன்னிரண்டு மாதம்", 12), ("பன்னெண்டு", 12), ("ஐம்பதாயிரம்", 50000), ("ஐநூறு ரூபாய்", 500),
    ("இருபத்து ஒன்று", 21), ("ஆறு மாசம்", 6), ("ஒரு லட்சம்", 100000),
    # romanised Tamil
    ("naalu aayiram thollaayiram aimbathu", 4950),
    ("naalaayirathu thollaayirathu aimbathu", 4950),
    ("pannendu maasam", 12), ("ainnooru", 500),
    # Hindi
    ("चार हज़ार नौ सौ पचास", 4950), ("बारह महीने", 12), ("पाँच सौ", 500), ("char hazaar nau sau pachaas", 4950),
    # mixed
    ("4 thousand 950", 4950), ("naalu thousand 950", 4950), ("EMI 4950 rupees", 4950),
    ("மாசம் 4950 கட்டணும்", 4950),
])
def test_parse(text, expected):
    assert parse_spoken_number(text) == expected


@pytest.mark.parametrize("text", ["", "I don't know", "pay a fine", "ஆபத்து", "தெரியாது", "नहीं पता"])
def test_no_number(text):
    assert parse_spoken_number(text) is None


def test_multiple_numbers():
    assert parse_spoken_numbers("12 months of 4950") == [12, 4950]


def test_normalize_loanwords():
    assert "loan" in normalize("லோன் எவ்வளவு")
    assert "emi" in normalize("இஎம்ஐ எவ்வளவு")
    assert "penalty" in normalize("பெனால்டி")


@pytest.mark.parametrize("n", [1, 7, 12, 19, 21, 99, 100, 101, 500, 999, 1000, 1500, 4950, 7200, 10900, 40000,
                               50000, 59400, 123456])
@pytest.mark.parametrize("lang", ["en", "ta", "hi"])
def test_round_trip(n, lang):
    """Words we speak must parse back to the same number."""
    assert parse_spoken_number(number_to_words(n, lang)) == n


def test_words_examples():
    assert number_to_words(4950, "en") == "four thousand nine hundred fifty"
    assert number_to_words(4950, "hi") == "चार हज़ार नौ सौ पचास"
    assert number_to_words(12, "ta") == "பன்னிரண்டு"
