# SignSure ✍️

**Hear your loan before you sign it.**

Many borrowers in rural Tamil Nadu (self-help-group members, gold-loan customers) sign or thumbprint loan
agreements written in English that they cannot read. SignSure is a voice-first web app that:

1. Reads a photo of the loan agreement (OCR) — or loads a built-in sample.
2. Explains every key term **out loud in Tamil, Hindi or English**, one simple point at a time.
3. Speaks **red-flag warnings** (very high interest, harsh penalties, missing terms).
4. Answers the borrower's **own spoken questions**, only from what the paper says.
5. Runs a **spoken understanding check** (3 questions, accepts Tamil / English / mixed speech and Tamil number words).
6. Records a short **spoken consent** with a timestamp and a reference code (e.g. `SS-7K3Q`) as proof.

A read-only **lender view** (`/lender`) lists every consent record with audio playback.

---

## Run it

```bash
docker compose up
```

Then open **http://localhost:3000**

That's all. No `.env`, no keys, no `npm install`, no migrations. The SQLite database is created automatically
on a named Docker volume (`signsure-data`).

> **Use `http://localhost:3000`, not your machine's IP address.** Browsers only allow the microphone on
> `localhost` or HTTPS. Use **Chrome or Edge** for voice input.

Run the tests inside the container:

```bash
docker compose exec app pytest -q
```

---

## Try the demo in 60 seconds

1. Open http://localhost:3000. The app starts in **English**; tap **தமிழ்** or **हिंदी** to switch. The button speaks its name and the welcome line.
2. Under *Try a sample loan*, tap **Microfinance loan** (₹50,000 microfinance loan, 12 × ₹4,950). It loads instantly, with no OCR and no key.
3. **Explain:** listen to each card. Tap or say **repeat / slower / next / back**
   (Tamil: *marupadiyum / mella / adutthu / pinnaal*).
4. **Warnings:** you'll hear a warning sound and *"The interest is very high: about 39 percent a year…"*
   plus the late-fine and "paper does not say what happens if you pay early" warnings.
5. **Ask anything:** hold the mic and ask *"What if I miss one payment?"* (or type it).
6. **Quick check:** answer 3 questions by voice. Try *"naalu aayiram thollaayiram aimbathu"* or *"4950"* for
   the monthly payment, *"பன்னிரண்டு"* for months, and *"அபராதம்"* / *"fine"* for late payment.
   Say something wrong to hear the simpler re-explanation.
7. **Family:** optionally send a WhatsApp summary.
8. **Consent:** tap record, say *"I understand this loan"*, and get the green **Understood ✓** badge and a reference code.
9. Open **http://localhost:3000/lender** to see the record and play the audio.

Also try the **Gold loan** sample (₹40,000 against 20 g of gold), and **Test photo reading with a sample image**,
which runs the real OCR pipeline on `samples/gold_loan.png`.

---

## Environment variables (all optional)

| Variable | Default | What it does |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(empty)* | If set, turns on **LLM mode**. If empty, the app runs in **offline mode** and shows "AI key not set — using offline mode". |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | Anthropic model used in LLM mode. |

Copy `.env.example` to `.env` to set them. Compose loads `.env` only if it exists (`required: false`).

---

## Voice tools and AI services used

| Part | Technology | Key needed? |
|---|---|---|
| Speech-to-text | Browser **Web Speech API** (`SpeechRecognition` / `webkitSpeechRecognition`), `ta-IN` / `hi-IN` / `en-IN` | No |
| Text-to-speech | Browser **`speechSynthesis`**, voice chosen by language (falls back to an English voice + on-screen Tamil text if no Tamil voice is installed) | No |
| Volume meter / noise detection | Web Audio **`AnalyserNode`** | No |
| Consent recording | **`MediaRecorder`** | No |
| OCR | **Tesseract** (`tesseract-ocr-eng`, `tesseract-ocr-tam`) via `pytesseract`, inside the container | No |
| Field extraction, explanations, Q&A | **Offline:** rule-based (regex + keywords) and templates written for this project | No |
| (optional) LLM mode | **Anthropic API** (`anthropic` Python SDK, structured JSON outputs), for extraction from arbitrary agreements, simpler explanations and free-form Q&A | `ANTHROPIC_API_KEY` |

### Offline vs LLM mode

| | Offline (default) | LLM mode |
|---|---|---|
| Sample loans | ✅ | ✅ (always use the rule-based path, so the demo is deterministic) |
| Extraction from photos | Regex and keyword rules | LLM extraction merged with rules. Every LLM number must appear literally in the OCR text, otherwise it is discarded. |
| Explanations | Hand-written templates (ta / hi / en) | LLM rewrites each card in simpler words, given only the extracted fields |
| Q&A | Keyword/intent matching (late payment, total, months, gold, prepayment, fees, interest, default) | LLM, constrained to the fields JSON; "not in the paper" → fixed safe answer |
| Red flags, interest maths, understanding check | Always deterministic code | Same |

Any LLM error (no network, rate limit, bad JSON, refusal) is logged and the app silently falls back to offline mode.

---

## How it works

```
Browser (React + Vite + TS)                 FastAPI (Python 3.11) on :3000
  Web Speech API  ── transcript ──►  /api/documents/{id}/check  → numbers.parse_spoken_number()
  speechSynthesis ◄── spoken text ── /api/documents/{id}/explain → explain.py templates (ta/hi/en)
  camera / upload ── image ───────►  /api/documents             → ocr.py (Tesseract) → extract.py → finance.py
  MediaRecorder   ── audio ───────►  /api/consents              → SQLite (/data/signsure.db)
```

* **Effective interest:** monthly IRR solved with Newton's method from (loan − fees), EMI and tenure, then
  ×12 for a yearly rate (APR, fees included). The sample comes out at **~39%/yr with the ₹1,500 fee**
  (~33%/yr without it), well above the 26% demo threshold.
* **Red flags** (`backend/app/finance.py`): yearly rate > 26%, late penalty > 5% of EMI, processing fee > 3% of
  the loan, or a must-know field missing (amount, EMI, months, late fine, default, prepayment).
  **These are example demo thresholds, not legal limits.**
* **Spoken numbers** (`backend/app/numbers.py`): digits, English words, Hindi, **Tamil script and romanised
  Tamil**, including glued forms like *நாலாயிரத்து தொள்ளாயிரத்து ஐம்பது*. Numbers are shown as digits and
  spoken as words. Tests check that every spoken number parses back to the same value.
* **Never invents terms:** explanations and answers only use extracted fields; missing fields are said aloud
  ("This paper does not say… ask the officer and get it in writing").

### Voice robustness

* Push-to-talk: hold the mic, or tap to start and tap to stop. Nothing is always on.
* Live volume meter. If the mic stays too quiet or nothing is recognised: *"It is noisy. Please hold the phone closer…"*
* Low recognition confidence (< 0.6): *"Did you say four thousand nine hundred fifty?"* with Yes / No buttons that
  also accept spoken *aamaa / illai / haan / nahi / yes / no*.
* Silence: after 8 s the question is repeated once. After a second silence, tappable answers appear.
* Tamil-script loanwords (லோன், இஎம்ஐ, பெனால்டி…) are normalised before matching.
* Bad photo: says which part is unclear and offers **Retake** with an on-screen guide frame.

---

## Project layout

```
backend/app/   main.py (API + static) · db.py · ocr.py · extract.py · finance.py · explain.py
               qa.py · numbers.py · llm.py · sample_loan.py · make_samples.py
backend/tests/ pytest: numbers, finance, extraction/Q&A/check, API flow
frontend/src/  App.tsx · screens/ (8 screens) · pages/Lender.tsx · voice/ (useSpeech, useTTS, useVolume)
               i18n/{ta,hi,en}.json
samples/       microfinance_loan.png, gold_loan.png (rendered from the sample text for the OCR demo)
```

Local development without Docker: `cd backend && pip install -r requirements.txt && DB_PATH=./data/signsure.db uvicorn app.main:app --port 3000`,
then `cd frontend && npm ci && npm run dev` (Vite on :5173 proxies `/api` to :3000).

---

## Prototype limitations

* **Thresholds are illustrative**, not regulatory limits. Interest is reported as APR (monthly IRR × 12, fees included).
* **Rule-based extraction expects English agreements** with common wording (Rs./₹ amounts, "instalments",
  "processing fee", "penalty"…). Unusual layouts need LLM mode. Weekly-repayment loans are not supported.
* **OCR quality depends on the photo.** No deskew or perspective correction. A Tamil OCR model is installed,
  but extraction rules only read English terms.
* **Speech recognition and voices depend on the browser and device.** Web Speech recognition works in Chrome/Edge
  (it uses the browser vendor's online service). Many desktops have no Tamil TTS voice; the app then speaks
  English and shows Tamil text. Android Chrome usually has Tamil.
* **Recognition confidence** is not reported by every browser. When it is missing, the low-confidence confirm step
  only triggers when no number is understood.
* **Lender view has no login** and consent audio is stored in SQLite: prototype only, not for real personal data.
* The Hindi and Tamil wording was written for this prototype and should be reviewed by native speakers from the
  target community.
* Spec said the sample's yearly rate should be "around 33%". That is the rate without the processing fee. With
  the fee included (as specified), it is ~39%. Both fire the >26% red flag.
