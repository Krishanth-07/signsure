"""SQLite storage. Tables are created automatically on startup."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any, Optional

DB_PATH = os.environ.get("DB_PATH", "/data/signsure.db")
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    source TEXT NOT NULL,
    fields_json TEXT NOT NULL,
    derived_json TEXT NOT NULL,
    red_flags_json TEXT NOT NULL,
    ocr_text TEXT
);
CREATE TABLE IF NOT EXISTS consents (
    reference TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    document_id TEXT,
    language TEXT,
    transcript TEXT,
    attempts_json TEXT,
    passed INTEGER,
    red_flags_json TEXT,
    audio BLOB,
    audio_mime TEXT
);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    global DB_PATH
    DB_PATH = os.environ.get("DB_PATH", DB_PATH)
    d = os.path.dirname(DB_PATH)
    if d:
        os.makedirs(d, exist_ok=True)
    with _lock, _connect() as c:
        c.executescript(SCHEMA)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_document(doc_id: str, source: str, fields: dict, derived: dict, flags: list, ocr_text: str) -> None:
    with _lock, _connect() as c:
        c.execute(
            "INSERT INTO documents VALUES (?,?,?,?,?,?,?)",
            (doc_id, now(), source, json.dumps(fields, ensure_ascii=False), json.dumps(derived),
             json.dumps(flags, ensure_ascii=False), ocr_text),
        )


def get_document(doc_id: str) -> Optional[dict[str, Any]]:
    with _lock, _connect() as c:
        r = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not r:
        return None
    return {"id": r["id"], "source": r["source"], "fields": json.loads(r["fields_json"]),
            "derived": json.loads(r["derived_json"]), "red_flags": json.loads(r["red_flags_json"]),
            "ocr_text": r["ocr_text"]}


def save_consent(ref: str, document_id: str, language: str, transcript: str, attempts: Any, passed: bool,
                 red_flags: list, audio: Optional[bytes], audio_mime: Optional[str]) -> None:
    with _lock, _connect() as c:
        c.execute(
            "INSERT INTO consents VALUES (?,?,?,?,?,?,?,?,?,?)",
            (ref, now(), document_id, language, transcript, json.dumps(attempts), int(passed),
             json.dumps(red_flags, ensure_ascii=False), audio, audio_mime),
        )


def list_consents() -> list[dict]:
    with _lock, _connect() as c:
        rows = c.execute(
            "SELECT reference, created_at, document_id, language, transcript, attempts_json, passed, "
            "red_flags_json, audio IS NOT NULL AND length(audio) > 0 AS has_audio FROM consents "
            "ORDER BY created_at DESC"
        ).fetchall()
    return [{
        "reference": r["reference"], "created_at": r["created_at"], "document_id": r["document_id"],
        "language": r["language"], "transcript": r["transcript"],
        "attempts": json.loads(r["attempts_json"] or "[]"), "passed": bool(r["passed"]),
        "red_flags": json.loads(r["red_flags_json"] or "[]"), "has_audio": bool(r["has_audio"]),
    } for r in rows]


def reference_exists(ref: str) -> bool:
    with _lock, _connect() as c:
        return c.execute("SELECT 1 FROM consents WHERE reference=?", (ref,)).fetchone() is not None


def get_audio(ref: str) -> Optional[tuple[bytes, str]]:
    with _lock, _connect() as c:
        r = c.execute("SELECT audio, audio_mime FROM consents WHERE reference=?", (ref,)).fetchone()
    if not r or not r["audio"]:
        return None
    return r["audio"], r["audio_mime"] or "audio/webm"
