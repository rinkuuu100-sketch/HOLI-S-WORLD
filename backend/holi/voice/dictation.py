"""Wispr Flow-Style Smart Voice Dictation — pause-aware cleaner for Hindi, Hinglish, and English."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso

_FILLER_PATTERNS = [
    r"\b(?:um+|uh+|erm+|hmm+|ah+|ahh+)\b",
    r"\b(?:you know|i mean|sort of|kind of)\b",
    r"(?:^|\s)(?:हम्म+|अम्म+|उं+|हं+)(?=\s|$)",
    r"(?:^|\s)(?:वो क्या बोलते हैं|मतलब\s+मतलब|हां\s+हां)(?=\s|$)",
]

_SPOKEN_PUNCTUATION = [
    (r"\b(?:full stop|period)\b|पूर्ण\s*विराम", "."),
    (r"\bcomma\b|कॉमा", ","),
    (r"\bquestion mark\b|प्रश्न\s*चिह्न", "?"),
    (r"\bexclamation mark\b|विस्मयादिबोधक", "!"),
    (r"\bnew paragraph\b|नया\s*पैराग्राफ", "\n\n"),
    (r"\bnew line\b|नई\s*लाइन", "\n"),
    (r"\bcolon\b", ":"),
]


def clean_dictation_stage1(raw_text: str, custom_dict: dict[str, str] | None = None) -> str:
    """Stage 1 instant offline disfluency, stutter, filler, and self-correction cleaner (0 ms, 0 quota)."""
    text = (raw_text or "").strip()
    if not text:
        return ""

    # 1) Spoken punctuation replacement
    for pat, repl in _SPOKEN_PUNCTUATION:
        text = re.sub(pat, repl, text, flags=re.IGNORECASE)

    # 2) Strip fillers (Hindi + Hinglish + English)
    for pat in _FILLER_PATTERNS:
        text = re.sub(pat, " ", text, flags=re.IGNORECASE)

    # 3) Resolve simple inline self-corrections: "5 baje, nahi nahi 6 baje" / "no wait"
    text = re.sub(
        r"\b\S+(?:\s+\S+)?\s*,?\s*(?:नहीं\s+नहीं|nahi\s+nahi|no\s+wait|actually\s+no|sorry)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    )

    # 4) Collapse consecutive duplicated stutter words ("main main kal kal" -> "main kal")
    text = re.sub(r"\b([\w\u0900-\u097F]+)(?:\s+\1\b)+", r"\1", text, flags=re.IGNORECASE)

    # 5) Apply personal dictionary exact spellings
    if custom_dict:
        for wrong, right in custom_dict.items():
            if wrong.strip():
                text = re.sub(rf"\b{re.escape(wrong.strip())}\b", right, text, flags=re.IGNORECASE)

    # 6) Normalize whitespace and punctuation spacing
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+([.,?!:])", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"^[,\s]+", "", text).strip()

    # Capitalize leading ASCII letter cleanly
    if text and text[0].isascii() and text[0].isalpha():
        text = text[0].upper() + text[1:]
    return text


class DictationEngine:
    """Two-stage Wispr Flow-style dictation with personal dictionary and last-entry Undo."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.last_raw: str = ""
        self.last_polished: str = ""
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dictation_dictionary (
                    id TEXT PRIMARY KEY,
                    spoken_term TEXT UNIQUE NOT NULL,
                    replacement TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def list_dictionary(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM dictation_dictionary ORDER BY spoken_term ASC").fetchall()
        return [dict(r) for r in rows]

    def add_dictionary_term(self, spoken_term: str, replacement: str) -> dict[str, Any]:
        st = spoken_term.strip()
        rp = replacement.strip()
        if not st or not rp:
            raise ValueError("Both spoken_term and replacement are required.")
        did = new_id("dct")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO dictation_dictionary (id, spoken_term, replacement, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(spoken_term) DO UPDATE SET replacement=excluded.replacement
                """,
                (did, st, rp, now),
            )
            self._conn.commit()
        return {"id": did, "spoken_term": st, "replacement": rp, "created_at": now}

    def polish(self, raw_text: str, use_ai: bool = False, api_key: str = "", active_app: str = "") -> dict[str, Any]:
        dmap = {r["spoken_term"]: r["replacement"] for r in self.list_dictionary()}
        stage1 = clean_dictation_stage1(raw_text, custom_dict=dmap)
        final_text = stage1
        provider = "offline_stage1"
        if use_ai and api_key and stage1:
            try:
                from google import genai  # type: ignore

                client = genai.Client(api_key=api_key)
                prompt = (
                    "Clean punctuation and flow of this dictated message while STRICTLY keeping the original language, "
                    "meaning, and tone (never translate). "
                    f"Context app: {active_app or 'general'}.\nText: {stage1}\nReturn ONLY the polished text."
                )
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
                cand = (getattr(resp, "text", "") or "").strip()
                if cand:
                    final_text = cand
                    provider = "gemini_stage2"
            except Exception:
                provider = "offline_stage1_fallback"
        self.last_raw = raw_text
        self.last_polished = final_text
        return {"ok": True, "raw": raw_text, "stage1": stage1, "polished": final_text, "provider": provider}

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
