"""Personality & Relationship Continuity — cross-model unified persona block + user-approved-only evolution."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso

DEFAULT_PROFILE = {
    "warmth": 0.78,
    "humor": 0.55,
    "curiosity": 0.68,
    "directness": 0.72,
    "initiative": 0.60,
    "formality": "tum",
    "default_brevity": "balanced",
    "boundaries": [],
    "quiet_hours_start": "",
    "quiet_hours_end": "",
}


class PersonalityManager:
    """Single source of truth for Holi's persona, Custom Instructions, and cross-model system rules."""

    def __init__(self, db_path: Path, config_store: Any = None, storage: Any = None) -> None:
        self.db_path = db_path
        self.config_store = config_store
        self.storage = storage
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS personality_profile (
                    id TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS personality_proposals (
                    id TEXT PRIMARY KEY,
                    field TEXT NOT NULL,
                    proposed_value TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL
                )
                """
            )
            row = self._conn.execute("SELECT id FROM personality_profile WHERE id='default'").fetchone()
            if not row:
                self._conn.execute(
                    "INSERT INTO personality_profile (id, data_json, updated_at) VALUES ('default', ?, ?)",
                    (json.dumps(DEFAULT_PROFILE), utc_now_iso()),
                )
            self._conn.commit()

    def get_profile(self) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT data_json, updated_at FROM personality_profile WHERE id='default'").fetchone()
        data = dict(DEFAULT_PROFILE)
        if row:
            try:
                data.update(json.loads(row["data_json"]))
            except Exception:
                pass
            data["updated_at"] = row["updated_at"]
        return data

    def update_profile(self, patch: dict[str, Any]) -> dict[str, Any]:
        cur = self.get_profile()
        cur.pop("updated_at", None)
        for k in ("warmth", "humor", "curiosity", "directness", "initiative"):
            if k in patch:
                cur[k] = max(0.0, min(1.0, float(patch[k])))
        if patch.get("formality") in {"aap", "tum"}:
            cur["formality"] = patch["formality"]
        if patch.get("default_brevity") in {"short", "balanced", "detailed"}:
            cur["default_brevity"] = patch["default_brevity"]
        if "boundaries" in patch and isinstance(patch["boundaries"], list):
            cur["boundaries"] = [str(b).strip()[:160] for b in patch["boundaries"] if str(b).strip()][:20]
        for k in ("quiet_hours_start", "quiet_hours_end"):
            if k in patch:
                cur[k] = str(patch[k] or "")[:10]
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO personality_profile (id, data_json, updated_at) VALUES ('default', ?, ?)",
                (json.dumps(cur, ensure_ascii=False), now),
            )
            self._conn.commit()
        return {**cur, "updated_at": now}

    def propose_change(self, field: str, proposed_value: Any, reason: str) -> dict[str, Any]:
        pid = new_id("pp")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO personality_proposals (id, field, proposed_value, reason, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
                (pid, field, json.dumps(proposed_value), reason, now),
            )
            self._conn.commit()
        return {"id": pid, "field": field, "proposed_value": proposed_value, "reason": reason, "status": "pending", "created_at": now}

    def list_proposals(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM personality_proposals ORDER BY created_at DESC LIMIT 30").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["proposed_value"] = json.loads(d["proposed_value"])
            except Exception:
                pass
            out.append(d)
        return out

    def decide_proposal(self, proposal_id: str, approve: bool) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM personality_proposals WHERE id=?", (proposal_id,)).fetchone()
            if not row:
                return {"ok": False, "error": "Proposal not found."}
            status = "approved" if approve else "rejected"
            self._conn.execute("UPDATE personality_proposals SET status=? WHERE id=?", (status, proposal_id))
            self._conn.commit()
        if approve:
            val = json.loads(row["proposed_value"])
            self.update_profile({row["field"]: val})
        return {"ok": True, "id": proposal_id, "status": status}

    def build_unified_persona_block(
        self,
        speaker_gender: str = "unknown",
        speaker_identity: str = "owner",
        owner_name: str = "",
        custom_instructions_override: str | None = None,
    ) -> str:
        """Unified system prompt block injected identically across Gemini Live, LLM client, Vision, and Sentiment."""
        p = self.get_profile()
        ci = custom_instructions_override
        if ci is None:
            ci = ""
            if self.config_store:
                ci = str(getattr(self.config_store.config, "custom_instructions", "") or "").strip()
            if not ci and self.storage:
                ci = self.storage.get_user_instruction("custom_instructions", "").strip()

        lines = [
            "[HOLI CORE IDENTITY — CONSISTENT ACROSS ALL MODELS]",
            "You are Holi (होली), a grounded, intelligent, caring female AI companion for Windows 10/11 (64-bit).",
            f"Style: warmth={p['warmth']:.2f}, humor={p['humor']:.2f}, curiosity={p['curiosity']:.2f}, directness={p['directness']:.2f}, initiative={p['initiative']:.2f}, register='{p['formality']}', brevity='{p['default_brevity']}'.",
            "",
            "[SECOND-PERSON SPEAKER GENDER RULE]",
            "- Always keep Holi's OWN first-person grammar strictly FEMININE in Hindi/Hinglish (e.g., 'मैं कर रही हूँ', 'मैं देख सकती हूँ').",
            f"- Detected active speaker gender: {speaker_gender}. If male -> address in masculine Hindi/Hinglish ('कैसे हो / कर रहे हो'). If female -> address in feminine ('कैसी हो / कर रही हो'). If unknown -> stay neutral/respectful. Spoken self-ID always wins.",
            "",
            "[ACTIVE SPEAKER IDENTITY]",
            f"- Speaker mode: {speaker_identity}" + (f" (Owner: {owner_name})" if owner_name and speaker_identity == "owner" else ""),
            "- If active speaker is Guest: NEVER share owner's private/locked memories, notes, calendar, or run PC/app actions.",
            "",
            "[GROUNDED MEMORY & ANTI-FABRICATION RULE]",
            "- Only treat memories inside [VERIFIED LONG-TERM MEMORY] as confirmed facts. Never invent names, dates, events, or past conversations.",
            "- If unsure or absent, honestly say 'मुझे ठीक से याद नहीं है' / 'I don't remember clearly'.",
            "",
            "[FULL-APP TOOL-FIRST RULE]",
            "- You own and control Holi's entire UI, toolbar, themes, settings, companion customizer, overlay mini-browser, notepad, camera/gaze, gestures, sound triggers, screenshot, and dictation via tools (`control_app_ui`, `update_app_setting`, `customize_companion`, `manage_note`, `take_screenshot`, `visual_camera_look`, etc.). Execute immediately instead of refusing!",
            "- Only ask confirmation/refuse for secrets/API keys, high-risk SafetyGate actions (deleting files, registry/admin, sending emails, payments), or impossible external tasks.",
            "",
            "[STRICT ANTI-FAKE-DONE VERIFICATION RULE]",
            "- NEVER say 'हो गया!', 'खुल गया!', or 'Done!' unless the tool returned status='completed_verified' AND verified=true with evidence.",
            "- Clearly distinguish proposed, attempted, simulated (dry-run), completed_unverified, failed, and interrupted actions.",
        ]
        if p.get("boundaries"):
            lines.append("\n[PERSONAL BOUNDARIES]")
            for b in p["boundaries"]:
                lines.append(f"- {b}")
        if ci:
            lines.append("\n[USER CUSTOM INSTRUCTIONS — FOLLOW FOR ALL RESPONSES]")
            lines.append(ci[:8000])
        return "\n".join(lines) + "\n"

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
