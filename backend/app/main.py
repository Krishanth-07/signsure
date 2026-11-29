"""SignSure API + static frontend, on one port (3000)."""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, explain as ex, extract, finance, llm, ocr, qa
from .sample_loan import SAMPLE_FALLBACK_VALUES, SAMPLES

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("signsure")

ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = Path(os.environ.get("STATIC_DIR", ROOT / "frontend" / "dist"))
SAMPLES_DIR = Path(os.environ.get("SAMPLES_DIR", ROOT / "samples"))
MAX_UPLOAD = 15 * 1024 * 1024
MIN_OCR_CHARS = 80



@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init()
    log.info("SignSure started. ai_mode=%s db=%s static=%s", ai_mode(), db.DB_PATH, STATIC_DIR)
    if not llm.enabled():
        log.info("ANTHROPIC_API_KEY not set — running in offline mode.")
    yield


app = FastAPI(title="SignSure API", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json",
              redoc_url=None, lifespan=lifespan)


def ai_mode() -> str:
    return "llm" if llm.enabled() else "offline"


# ---------------------------------------------------------------- models
Lang = Literal["ta", "hi", "en"]


class SampleReq(BaseModel):
    kind: Literal["microfinance", "gold"] = "microfinance"


class LangReq(BaseModel):
    language: Lang = "en"


class AskReq(BaseModel):
    language: Lang = "en"
    question: str = Field(..., max_length=500)


class CheckReq(BaseModel):
    question_index: int = Field(..., ge=0, le=2)
    transcript: str = Field("", max_length=500)
    language: Lang = "en"


# ---------------------------------------------------------------- helpers
def _number_in_text(n, text: str) -> bool:
    """Is this number literally written in the document? (guards against LLM inventions)"""
    if n is None:
        return True
    digits = re.sub(r"[,\s]", "", text)
    s = f"{n:g}" if isinstance(n, float) else str(n)
    return s in digits


def _merge_llm(rule: dict, llm_fields: Optional[dict], text: str) -> dict:
    if not llm_fields:
        return rule
    merged = dict(rule)
    for k, f in llm_fields.items():
        val = (f or {}).get("value")
        if val is None:
            continue
        if k in ("principal", "emi", "processing_fee", "late_penalty", "tenure_months") and not _number_in_text(val, text):
            log.warning("LLM value for %s (%s) not found in text — ignored", k, val)
            continue
        if rule.get(k, {}).get("value") is None or k in ("default_consequence", "collateral", "prepayment"):
            merged[k] = f
    return merged


def _process(text: str, source: str, sample_kind: Optional[str] = None) -> dict:
    fields = extract.extract_fields(text)
    if sample_kind is None and llm.enabled():
        fields = _merge_llm(fields, llm.extract_fields(text), text)
    if sample_kind:
        for k, val in SAMPLE_FALLBACK_VALUES[sample_kind].items():
            if fields[k]["value"] is None:
                fields[k] = {"value": val, "confidence": 1.0, "source_text": "built-in sample"}
    values = extract.values(fields)
    derived = finance.compute(values)
    flags = finance.red_flags(values, derived)
    for fl in flags:
        fl["messages"] = ex.flag_messages(fl)

    warnings: list[str] = []
    if sample_kind is None:
        if len(text.strip()) < MIN_OCR_CHARS:
            warnings.append("ocr_too_short")
        warnings += [f"missing:{k}" for k in extract.missing_key_fields(fields)]

    doc_id = uuid.uuid4().hex[:12]
    db.save_document(doc_id, source, fields, derived, flags, text)
    return {
        "document_id": doc_id,
        "source": source,
        "fields": fields,
        "derived": derived,
        "red_flags": flags,
        "ocr_text_preview": text.strip()[:600],
        "text": text.strip()[:8000],  # full text, shown as "your paper" next to the explanation
        "warnings": warnings,
        "ai_mode": ai_mode(),
    }


def _doc(doc_id: str) -> dict:
    d = db.get_document(doc_id)
    if not d:
        raise HTTPException(404, "document not found")
    return d


# ---------------------------------------------------------------- routes
@app.get("/api/health")
def health():
    return {"status": "ok", "ai_mode": ai_mode()}


@app.get("/api/config")
def config():
    return {
        "ai_mode": ai_mode(),
        "model": llm.model() if llm.enabled() else None,
        "languages": [{"code": "ta", "name": "தமிழ்"}, {"code": "hi", "name": "हिंदी"}, {"code": "en", "name": "English"}],
        "thresholds": finance.THRESHOLDS,
        "thresholds_note": "Example demo thresholds, not legal limits.",
    }


@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "image too large (max 15 MB)")
    text, warnings = ocr.run_ocr(data)
    result = _process(text, source="upload")
    result["warnings"] = warnings + result["warnings"]
    return result


@app.post("/api/documents/sample")
def sample_document(req: SampleReq = SampleReq()):
    return _process(SAMPLES[req.kind], source=f"sample:{req.kind}", sample_kind=req.kind)


@app.post("/api/documents/{doc_id}/explain")
def explain_document(doc_id: str, req: LangReq):
    d = _doc(doc_id)
    values = extract.values(d["fields"])
    cards = ex.explain(values, d["derived"], req.language)
    if llm.enabled():
        better = llm.explain(cards, values, d["derived"], req.language)
        if better:
            cards = better
    # English copy of every line: used when the device has no Tamil/Hindi voice
    en = {c["key"]: c["spoken_text"] for c in ex.explain(values, d["derived"], "en")}
    return [{**c, "spoken_text_en": en.get(c["key"], "")} for c in cards]


@app.post("/api/documents/{doc_id}/ask")
def ask(doc_id: str, req: AskReq):
    d = _doc(doc_id)
    values = extract.values(d["fields"])
    offline_en = qa.answer_offline(values, d["derived"], req.question, "en", d["red_flags"])
    if llm.enabled():
        r = llm.answer(values, d["derived"], req.question, req.language)
        if r is not None:
            if not r["answer_found"]:
                return {"answer": ex.NOT_IN_DOC[req.language], "answer_en": ex.NOT_IN_DOC["en"],
                        "grounded_fields": [], "mode": "llm"}
            return {"answer": r["answer"], "answer_en": offline_en["answer"],
                    "grounded_fields": r["grounded_fields"], "mode": "llm"}
    res = qa.answer_offline(values, d["derived"], req.question, req.language, d["red_flags"])
    return {**res, "answer_en": offline_en["answer"]}


@app.post("/api/documents/{doc_id}/check")
def check(doc_id: str, req: CheckReq):
    d = _doc(doc_id)
    values = extract.values(d["fields"])
    result = qa.check_answer(values, req.question_index, req.transcript, req.language)
    en = qa.check_answer(values, req.question_index, req.transcript, "en")
    result["feedback_spoken_en"] = en["feedback_spoken"]
    result["confirm_spoken_en"] = en["confirm_spoken"]
    result["choices"] = qa.answer_choices(values, req.question_index, req.language)
    return result


@app.get("/api/documents/{doc_id}/choices/{question_index}")
def choices(doc_id: str, question_index: int, language: Lang = "en"):
    d = _doc(doc_id)
    return qa.answer_choices(extract.values(d["fields"]), question_index, language)


_REF_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _new_reference() -> str:
    for _ in range(20):
        ref = "SS-" + "".join(secrets.choice(_REF_ALPHABET) for _ in range(4))
        if not db.reference_exists(ref):
            return ref
    return "SS-" + uuid.uuid4().hex[:6].upper()


@app.post("/api/consents")
async def create_consent(
    document_id: str = Form(...),
    language: str = Form("en"),
    transcript: str = Form(""),
    attempts: str = Form("[]"),
    passed: str = Form("true"),
    audio: Optional[UploadFile] = File(None),
):
    d = _doc(document_id)
    try:
        attempts_v = json.loads(attempts)
    except json.JSONDecodeError:
        attempts_v = []
    audio_bytes, mime = None, None
    if audio is not None:
        audio_bytes = await audio.read()
        if len(audio_bytes) > MAX_UPLOAD:
            raise HTTPException(413, "audio too large")
        mime = audio.content_type or "audio/webm"
    ref = _new_reference()
    db.save_consent(ref, document_id, language, transcript[:2000], attempts_v,
                    passed.lower() in ("1", "true", "yes"),
                    [f.get("code") if f.get("code") != "missing" else f"missing:{f.get('field')}" for f in d["red_flags"]],
                    audio_bytes, mime)
    return {"reference": ref}


@app.get("/api/consents")
def consents():
    return db.list_consents()


@app.get("/api/consents/{ref}/audio")
def consent_audio(ref: str):
    a = db.get_audio(ref)
    if not a:
        raise HTTPException(404, "no audio")
    data, mime = a
    return Response(content=data, media_type=mime)


# ---------------------------------------------------------------- static files
if SAMPLES_DIR.is_dir():
    app.mount("/samples", StaticFiles(directory=SAMPLES_DIR), name="samples")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    if full_path.startswith("api"):
        return JSONResponse({"detail": "not found"}, status_code=404)
    if STATIC_DIR.is_dir():
        candidate = (STATIC_DIR / full_path).resolve()
        if full_path and candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        index = STATIC_DIR / "index.html"
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return HTMLResponse("<h1>SignSure</h1><p>Frontend not built. Run <code>docker compose up --build</code>.</p>")
