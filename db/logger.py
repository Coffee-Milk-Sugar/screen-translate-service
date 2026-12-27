import json
import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path("/app/data/translations.db")


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS captures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                latency_ms REAL,
                ocr_warning TEXT,
                raw_json TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS units (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                capture_id INTEGER NOT NULL,
                unit_index INTEGER NOT NULL,
                reconstructed_jp TEXT,
                kana TEXT,
                romaji TEXT,
                literal_en TEXT,
                natural_en TEXT,
                intuition_notes TEXT,
                FOREIGN KEY (capture_id) REFERENCES captures (id)
            )
        """)
        conn.commit()


def log_translation(response: Any, latency_ms: float | None = None) -> int | None:
    """Save an EnrichedTranslationResponse to SQLite and return the capture_id."""
    data = response.model_dump() if hasattr(response, "model_dump") else response

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO captures (latency_ms, ocr_warning, raw_json)
            VALUES (?, ?, ?)
            """,
            (
                latency_ms,
                data.get("ocr_warning"),
                json.dumps(data, ensure_ascii=False),
            ),
        )
        capture_id = cur.lastrowid

        units = data.get("units", [])
        for idx, u in enumerate(units, start=1):
            notes = u.get("intuition_notes") or []
            if isinstance(notes, list):
                notes_str = "\n".join(notes)
            else:
                notes_str = str(notes)

            conn.execute(
                """
                INSERT INTO units (
                    capture_id, unit_index, reconstructed_jp,
                    kana, romaji, literal_en, natural_en, intuition_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    capture_id,
                    idx,
                    u.get("reconstructed_jp", ""),
                    u.get("hiragana", ""),
                    u.get("romaji", ""),
                    u.get("literal_en", ""),
                    u.get("natural_en", ""),
                    notes_str,
                ),
            )
        conn.commit()
    return capture_id
