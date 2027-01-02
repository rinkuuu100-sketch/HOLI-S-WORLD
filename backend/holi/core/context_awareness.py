"""Context Awareness & Privacy Broker — data-minimized time, tasks, window, projects, routines, local calendar/.ics, and opt-in location."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso


def parse_ics_events(ics_text: str) -> list[dict[str, str]]:
    """Minimal stdlib RFC 5545 `.ics` VEVENT parser (offline, zero external deps)."""
    events: list[dict[str, str]] = []
    blocks = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", ics_text or "", re.DOTALL | re.IGNORECASE)
    for blk in blocks:
        def _field(name: str) -> str:
            m = re.search(rf"^{name}(?:;[^:]*)?:(.*)$", blk, re.MULTILINE | re.IGNORECASE)
            return m.group(1).strip() if m else ""

        title = _field("SUMMARY") or "Untitled Event"
        start = _field("DTSTART")
        end = _field("DTEND")
        notes = _field("DESCRIPTION")
        events.append({"title": title, "start_at": start, "end_at": end, "notes": notes})
    return events


class ContextAwarenessBroker:
    """Enforces per-source privacy toggles, sensitive-window redaction, and hard prompt budgets."""

    def __init__(self, db_path: Path, config_store: Any = None, storage: Any = None, uia: Any = None) -> None:
        self.db_path = db_path
        self.config_store = config_store
        self.storage = storage
        self.uia = uia
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS routines (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    days_json TEXT NOT NULL DEFAULT '["mon","tue","wed","thu","fri"]',
                    start_time TEXT NOT NULL DEFAULT '09:00',
                    end_time TEXT NOT NULL DEFAULT '10:00',
                    action_hint TEXT NOT NULL DEFAULT '',
                    approved INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS calendar_events (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    start_at TEXT NOT NULL,
                    end_at TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'local',
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS registered_projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    root_path TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def redact_window_title(self, title: str) -> str:
        raw = (title or "").strip()
        if not raw:
            return ""
        patterns = getattr(self.config_store.config, "sensitive_window_patterns", []) if self.config_store else [
            "incognito", "inprivate", "1password", "bitwarden", "keepass", "netbanking", "password", "otp", "upi",
        ]
        low = raw.lower()
        if any(str(p).lower() in low for p in patterns if p):
            return "[redacted sensitive window]"
        return raw[:140]

    def snapshot(self) -> dict[str, Any]:
        cfg = self.config_store.config if self.config_store else None
        out: dict[str, Any] = {}
        if getattr(cfg, "ctx_share_time", True):
            now = datetime.now().astimezone()
            hr = now.hour
            part = "morning" if 5 <= hr < 12 else "afternoon" if 12 <= hr < 17 else "evening" if 17 <= hr < 21 else "night"
            out["time"] = {
                "iso": now.isoformat(),
                "date": now.strftime("%Y-%m-%d"),
                "day": now.strftime("%A"),
                "part_of_day": part,
                "tz": str(now.tzinfo or "local"),
            }
        if getattr(cfg, "ctx_share_tasks", True) and self.storage:
            runs = self.storage.list_runs(limit=5)
            out["ongoing_tasks"] = [{"id": r.id, "goal": r.goal[:100], "status": r.status.value} for r in runs if r.status.value in {"running", "paused", "interrupted", "awaiting_approval"}]
        if getattr(cfg, "ctx_share_active_window", True) and self.uia:
            try:
                fg = getattr(self.uia, "get_active_window_info", lambda: {})() or {}
                out["active_window"] = {
                    "title": self.redact_window_title(str(fg.get("title", ""))),
                    "app": str(fg.get("process_name", "") or fg.get("app", ""))[:60],
                }
            except Exception:
                out["active_window"] = {"title": "", "app": ""}
        if getattr(cfg, "ctx_share_projects", True):
            out["projects"] = self.list_projects()[:8]
        if getattr(cfg, "ctx_share_routines", True):
            out["routines"] = [r for r in self.list_routines() if r["approved"] and r["enabled"]][:6]
        if getattr(cfg, "ctx_share_calendar", True):
            out["calendar"] = self.list_events(limit=8)
        # Strict opt-in location: NEVER silently query GPS or IP
        if getattr(cfg, "ctx_share_location", False) and str(getattr(cfg, "location_manual_label", "")).strip():
            out["location"] = {"manual": str(cfg.location_manual_label).strip(), "source": "user_manual_opt_in"}
        return out

    def build_prompt_context(self, max_chars: int = 900) -> str:
        snap = self.snapshot()
        if not snap:
            return ""
        parts = ["[CONTEXT AWARENESS — MINIMIZED]"]
        if "time" in snap:
            t = snap["time"]
            parts.append(f"- Local time: {t['day']} {t['date']} ({t['part_of_day']}, {t['tz']})")
        if snap.get("active_window", {}).get("title"):
            parts.append(f"- Active window: {snap['active_window']['title']}")
        if snap.get("ongoing_tasks"):
            parts.append("- Active runs: " + "; ".join(f"{r['goal']} ({r['status']})" for r in snap["ongoing_tasks"][:3]))
        if snap.get("location"):
            parts.append(f"- Location (opt-in): {snap['location']['manual']}")
        text = "\n".join(parts)
        return text[:max_chars] + "\n"

    # Routines
    def list_routines(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM routines ORDER BY start_time ASC").fetchall()
        return [{**dict(r), "days": json.loads(r["days_json"] or "[]"), "approved": bool(r["approved"]), "enabled": bool(r["enabled"])} for r in rows]

    def save_routine(self, name: str, start_time: str = "09:00", end_time: str = "10:00", days: list[str] | None = None, action_hint: str = "", approved: bool = False, enabled: bool = False) -> dict[str, Any]:
        rid = new_id("rtn")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO routines (id, name, days_json, start_time, end_time, action_hint, approved, enabled, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (rid, name.strip(), json.dumps(days or ["mon", "tue", "wed", "thu", "fri"]), start_time, end_time, action_hint, int(bool(approved)), int(bool(enabled and approved)), now),
            )
            self._conn.commit()
        return {"id": rid, "name": name.strip(), "days": days or ["mon", "tue", "wed", "thu", "fri"], "start_time": start_time, "end_time": end_time, "action_hint": action_hint, "approved": bool(approved), "enabled": bool(enabled and approved), "created_at": now}

    def delete_routine(self, routine_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM routines WHERE id=?", (routine_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # Calendar
    def list_events(self, limit: int = 40) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM calendar_events ORDER BY start_at ASC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def add_event(self, title: str, start_at: str, end_at: str = "", notes: str = "", source: str = "local") -> dict[str, Any]:
        eid = new_id("evt")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO calendar_events (id, title, start_at, end_at, notes, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (eid, title.strip(), start_at.strip(), end_at.strip(), notes.strip(), source, now),
            )
            self._conn.commit()
        return {"id": eid, "title": title.strip(), "start_at": start_at.strip(), "end_at": end_at.strip(), "notes": notes.strip(), "source": source, "created_at": now}

    def delete_event(self, event_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM calendar_events WHERE id=?", (event_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def import_ics(self, ics_text: str) -> dict[str, Any]:
        parsed = parse_ics_events(ics_text)
        added = [self.add_event(e["title"], e["start_at"], e["end_at"], e["notes"], source="ics_import") for e in parsed]
        return {"ok": True, "imported_count": len(added), "events": added}

    # Registered Projects
    def list_projects(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM registered_projects ORDER BY name ASC").fetchall()
        return [dict(r) for r in rows]

    def add_project(self, name: str, root_path: str, notes: str = "") -> dict[str, Any]:
        pid = new_id("prj")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO registered_projects (id, name, root_path, notes, created_at) VALUES (?, ?, ?, ?, ?)",
                (pid, name.strip(), root_path.strip(), notes.strip(), now),
            )
            self._conn.commit()
        return {"id": pid, "name": name.strip(), "root_path": root_path.strip(), "notes": notes.strip(), "created_at": now}

    def delete_project(self, project_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM registered_projects WHERE id=?", (project_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
