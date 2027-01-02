"""Emotional Intelligence Engine — 11-capability probabilistic empathy model (zero quota drain)."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from collections import Counter
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso

EMOTION_STATES = [
    "excited", "happy", "calm", "neutral", "frustrated",
    "sad", "confused", "curious", "stressed", "tired",
]

ANTI_CLICHE_BANNED = [
    "stay positive", "you got this", "everything happens for a reason",
    "sab theek ho jayega", "himmat mat haro", "सब ठीक हो जाएगा", "हिम्मत मत हारो",
    "don't worry be happy", "believe in yourself",
]

_LEXICON: dict[str, list[str]] = {
    "excited": ["excited", "awesome", "amazing", "yay", "finally", "mast", "zabardast", "kamaal", "मस्त", "कमाल", "खुश", "बढ़िया"],
    "happy": ["happy", "great", "good", "love", "nice", "thanks", "accha", "badiya", "khush", "अच्छा", "धन्यवाद"],
    "calm": ["calm", "peaceful", "relaxed", "fine", "okay", "shaant", "शांत", "ठीक है"],
    "frustrated": ["broken", "stuck", "error", "bug", "annoying", "hate", "again", "bakwas", "pareshan", "kharab", "nahi chal raha", "काम नहीं", "परेशान", "गुस्सा", "बकवास", "झंझट"],
    "sad": ["sad", "down", "lonely", "hurt", "cry", "upset", "dukhi", "udaas", "bura lag", "दुखी", "उदास", "बुरा लग"],
    "confused": ["confused", "how", "why", "unclear", "samajh nahi", "kya matlab", "समझ नहीं", "कैसे करूं", "कन्फ्यूज़"],
    "curious": ["curious", "wonder", "tell me", "interesting", "batao", "kya hota", "जानना", "बताओ", "दिलचस्प"],
    "stressed": ["stressed", "deadline", "overwhelmed", "anxious", "panic", "too much", "tension", "तनाव", "टेंशन", "जल्दी है"],
    "tired": ["tired", "sleepy", "exhausted", "drain", "thak", "neend", "थक गया", "थक गई", "नींद"],
}

_VENTING_HINTS = ["bas sun lo", "just venting", "vent", "listen only", "advice mat do", "बस सुन लो", "सिर्फ सुनो"]
_SARCASM_HINTS = ["/s", "wah kya baat", "oh great, broken", "just great", "brilliant, failed", "🤦", "🙄", "badiya, toot gaya"]


def contains_banned_cliche(text: str) -> bool:
    low = (text or "").lower()
    return any(p in low for p in ANTI_CLICHE_BANNED)


class EmotionalIntelligenceEngine:
    """Contextual, strictly probabilistic emotion & empathy tracker stored in SQLite WAL."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._recent_probs: list[dict[str, float]] = []
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ei_observations (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL DEFAULT '',
                    mood_label TEXT NOT NULL DEFAULT 'neutral',
                    probs_json TEXT NOT NULL DEFAULT '{}',
                    confidence REAL NOT NULL DEFAULT 0.4,
                    valence REAL NOT NULL DEFAULT 0.0,
                    energy REAL NOT NULL DEFAULT 0.4,
                    support_mode TEXT NOT NULL DEFAULT 'balanced',
                    nuance_flags_json TEXT NOT NULL DEFAULT '[]',
                    trigger_tags_json TEXT NOT NULL DEFAULT '[]',
                    source TEXT NOT NULL DEFAULT 'text_heuristic',
                    user_corrected_label TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def analyze_text(
        self,
        text: str,
        session_id: str = "",
        prosody: dict[str, Any] | None = None,
        trigger_tags: list[str] | None = None,
    ) -> dict[str, Any]:
        raw = (text or "").strip()
        low = raw.lower()
        scores: dict[str, float] = {k: 0.08 for k in EMOTION_STATES}
        scores["neutral"] = 0.42

        nuance_flags: list[str] = []
        is_sarcasm = any(h in low for h in _SARCASM_HINTS) or (
            re.search(r"\b(great|awesome|wonderful|वाह)\b", low)
            and re.search(r"\b(broken|failed|crash|again|error|बंद|खराब)\b", low)
        )
        if is_sarcasm:
            nuance_flags.append("sarcasm")
            scores["frustrated"] += 0.85
            scores["happy"] = max(0.02, scores["happy"] - 0.15)
        if any(h in low for h in ("haha", "lol", "😂", "😄", "joke", "mazak", "मज़ाक")):
            nuance_flags.append("humor")
            scores["happy"] += 0.4
        if any(h in low for h in _VENTING_HINTS):
            nuance_flags.append("venting")

        for state, kws in _LEXICON.items():
            hits = sum(1 for kw in kws if kw in low)
            if hits:
                scores[state] += hits * 0.45

        if "?" in raw and scores["frustrated"] < 0.6:
            scores["curious"] += 0.25

        # Gentle blend with voice prosody cues when technically supported
        source = "text_heuristic"
        if prosody and prosody.get("supported"):
            source = "blended"
            energy_p = float(prosody.get("energy_norm", 0.5))
            if energy_p > 0.78:
                scores["excited"] += 0.18
                scores["frustrated"] += 0.12
            elif energy_p < 0.22:
                scores["tired"] += 0.20
                scores["sad"] += 0.12

        # Smooth across last 3 turns for contextual stability
        total = sum(scores.values()) or 1.0
        probs = {k: v / total for k, v in scores.items()}
        self._recent_probs.append(probs)
        self._recent_probs = self._recent_probs[-3:]
        blended = {k: sum(p[k] for p in self._recent_probs) / len(self._recent_probs) for k in EMOTION_STATES}
        # Re-normalize
        bt = sum(blended.values()) or 1.0
        blended = {k: round(v / bt, 3) for k, v in blended.items()}
        top_label, top_prob = max(blended.items(), key=lambda x: x[1])

        # Strictly probabilistic confidence capped below 0.92 (never claim certainty!)
        confidence = round(min(0.92, max(0.25, top_prob * 1.15)), 3)
        valence = round(
            (blended["excited"] + blended["happy"] + blended["calm"]) - (blended["frustrated"] + blended["sad"] + blended["stressed"]),
            3,
        )
        energy = round(min(1.0, max(0.05, blended["excited"] * 1.0 + blended["frustrated"] * 0.8 + blended["stressed"] * 0.75 + 0.25)), 3)

        # Support mode: venting -> listen; clear task question -> solve; else balanced
        if "venting" in nuance_flags or (top_label in {"sad", "tired"} and "?" not in raw):
            support_mode = "listen"
        elif "?" in raw or any(w in low for w in ("fix", "solve", "help me", "kaise", "error", "build", "create")):
            support_mode = "solve"
        else:
            support_mode = "balanced"

        obs = {
            "id": new_id("ei"),
            "session_id": session_id,
            "mood_label": top_label,
            "probs": blended,
            "confidence": confidence,
            "valence": valence,
            "energy": energy,
            "support_mode": support_mode,
            "nuance_flags": nuance_flags,
            "trigger_tags": trigger_tags or [],
            "source": source,
            "uncertainty_note": "Probabilistic cue only — never assume or state emotion as certain fact.",
            "created_at": utc_now_iso(),
        }
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO ei_observations
                    (id, session_id, mood_label, probs_json, confidence, valence, energy, support_mode, nuance_flags_json, trigger_tags_json, source, user_corrected_label, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                """,
                (
                    obs["id"], session_id, top_label, json.dumps(blended), confidence, valence, energy,
                    support_mode, json.dumps(nuance_flags), json.dumps(trigger_tags or []), source, obs["created_at"],
                ),
            )
            self._conn.commit()
        return obs

    def current_state(self) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM ei_observations ORDER BY created_at DESC LIMIT 1").fetchone()
        if not row:
            return {"mood_label": "neutral", "confidence": 0.4, "support_mode": "balanced", "probs": {}, "nuance_flags": [], "uncertainty_note": "Probabilistic cue only."}
        return {
            "id": row["id"],
            "mood_label": row["user_corrected_label"] or row["mood_label"],
            "probs": json.loads(row["probs_json"] or "{}"),
            "confidence": row["confidence"],
            "valence": row["valence"],
            "energy": row["energy"],
            "support_mode": row["support_mode"],
            "nuance_flags": json.loads(row["nuance_flags_json"] or "[]"),
            "trigger_tags": json.loads(row["trigger_tags_json"] or "[]"),
            "source": row["source"],
            "uncertainty_note": "Probabilistic cue only — never state emotions as certainty.",
            "created_at": row["created_at"],
        }

    def patterns(self, limit: int = 200) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM ei_observations ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        counts = Counter((r["user_corrected_label"] or r["mood_label"]) for r in rows)
        triggers: Counter[str] = Counter()
        for r in rows:
            for t in json.loads(r["trigger_tags_json"] or "[]"):
                triggers[f"{r['mood_label']}:{t}"] += 1
        return {
            "sample_count": len(rows),
            "distribution": dict(counts.most_common()),
            "top_triggers": [{"key": k, "count": v} for k, v in triggers.most_common(10)],
        }

    def record_feedback(self, obs_id: str, corrected_label: str) -> dict[str, Any]:
        lbl = (corrected_label or "").strip().lower()
        if lbl not in EMOTION_STATES:
            return {"ok": False, "error": f"Invalid label. Allowed: {', '.join(EMOTION_STATES)}"}
        with self._lock:
            cur = self._conn.execute("UPDATE ei_observations SET user_corrected_label=? WHERE id=?", (lbl, obs_id))
            self._conn.commit()
        return {"ok": cur.rowcount > 0, "obs_id": obs_id, "corrected_label": lbl}

    def build_prompt_cue(self) -> str:
        st = self.current_state()
        return (
            "[EMOTIONAL INTELLIGENCE — STRICTLY PROBABILISTIC]\n"
            f"- Tentative mood signal: ~{st['mood_label']} (conf={st.get('confidence', 0.4):.2f}), mode={st.get('support_mode', 'balanced')}.\n"
            "- Never claim certainty about the user's feelings (use gentle tentative phrasing).\n"
            "- If mode=listen, offer brief warm acknowledgment + 1 gentle question; no unsolicited fix-it lecture.\n"
            "- NEVER use cliché platitudes like 'Stay positive!', 'You got this!', or 'सब ठीक हो जाएगा, हिम्मत मत हारो'.\n"
        )

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
