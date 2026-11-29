import os
import tempfile

import pytest

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.pop("ANTHROPIC_API_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_offline(client):
    assert client.get("/api/health").json() == {"status": "ok", "ai_mode": "offline"}
    cfg = client.get("/api/config").json()
    assert cfg["ai_mode"] == "offline" and cfg["thresholds"]["max_yearly_rate_pct"] == 26


def test_full_sample_flow(client):
    doc = client.post("/api/documents/sample", json={"kind": "microfinance"}).json()
    did = doc["document_id"]
    codes = [f["code"] for f in doc["red_flags"]]
    assert "high_interest" in codes
    assert doc["red_flags"][0]["messages"]["ta"]["spoken_text"]

    cards = client.post(f"/api/documents/{did}/explain", json={"language": "ta"}).json()
    assert cards[0]["key"] == "principal" and cards[0]["display_value"] == "₹50,000"

    a = client.post(f"/api/documents/{did}/ask", json={"language": "en", "question": "What if I miss one payment?"}).json()
    assert "five hundred" in a["answer"]

    r = client.post(f"/api/documents/{did}/check",
                    json={"question_index": 0, "transcript": "4950", "language": "en"}).json()
    assert r["correct"] and r["choices"]

    res = client.post("/api/consents", data={
        "document_id": did, "language": "ta", "transcript": "எனக்கு புரிந்தது",
        "attempts": "[1,2,1]", "passed": "true"},
        files={"audio": ("c.webm", b"fakeaudio", "audio/webm")}).json()
    ref = res["reference"]
    assert ref.startswith("SS-") and len(ref) == 7
    rows = client.get("/api/consents").json()
    assert rows[0]["reference"] == ref and rows[0]["attempts"] == [1, 2, 1]
    assert client.get(f"/api/consents/{ref}/audio").content == b"fakeaudio"


def test_gold_sample(client):
    doc = client.post("/api/documents/sample", json={"kind": "gold"}).json()
    assert doc["fields"]["collateral"]["value"]["gold_grams"] == 20


def test_unknown_document(client):
    assert client.post("/api/documents/nope/explain", json={"language": "en"}).status_code == 404


def test_spa_fallback(client):
    r = client.get("/lender")
    assert r.status_code == 200 and "html" in r.headers["content-type"]
    assert client.get("/api/nothing").status_code == 404
