import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RESUMES_PDF_DIR = DATA_DIR / "resumes"
DB_PATH = DATA_DIR / "resumes.db"


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESUMES_PDF_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS generated_resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT,
                phone TEXT,
                email TEXT,
                city TEXT,
                template TEXT,
                accent TEXT,
                skills TEXT,
                payload_json TEXT NOT NULL,
                pdf_path TEXT
            )
            """
        )
        conn.commit()


def save_generated_resume(payload: dict, pdf_bytes: bytes, safe_name: str) -> int:
    init_db()
    created_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO generated_resumes (
                created_at, name, role, phone, email, city,
                template, accent, skills, payload_json, pdf_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                payload.get("name") or "Candidate",
                payload.get("role") or "",
                payload.get("phone") or "",
                payload.get("email") or "",
                payload.get("city") or "",
                payload.get("template") or "classic",
                payload.get("accent") or "#15803d",
                payload.get("skills") or "",
                json.dumps(payload, ensure_ascii=False),
                "",
            ),
        )
        record_id = cur.lastrowid
        pdf_filename = f"{record_id}_{safe_name}_Resume.pdf"
        full_pdf_path = RESUMES_PDF_DIR / pdf_filename
        full_pdf_path.write_bytes(pdf_bytes)
        rel_pdf_path = str(Path("data") / "resumes" / pdf_filename)
        conn.execute(
            "UPDATE generated_resumes SET pdf_path = ? WHERE id = ?",
            (rel_pdf_path, record_id),
        )
        conn.commit()
    return int(record_id)


def list_generated_resumes(limit: int = 50) -> list[dict]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, created_at, name, role, phone, email, city, template, skills, pdf_path
            FROM generated_resumes
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_resume_record(record_id: int) -> Optional[dict]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM generated_resumes WHERE id = ?",
            (record_id,),
        ).fetchone()
    if not row:
        return None
    record = dict(row)
    record["payload"] = json.loads(record["payload_json"])
    return record
