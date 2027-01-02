"""Personal Assistant & Digital-Life Management — tasks, reminders, draft-only email, dry-run file organizer w/ SHA-256 undo, research, PKM, meeting prep, goals & daily plan."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso

_BLOCKED_SYS_PREFIXES = (
    "c:\\windows", "c:\\program files", "c:\\program files (x86)", "c:\\programdata",
    "/etc", "/usr", "/bin", "/sbin", "/system", "/lib",
)

_EXT_CATEGORIES = {
    "Images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".ico"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".csv", ".xlsx", ".pptx"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "Audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a"},
    "Archives": {".zip", ".7z", ".rar", ".tar", ".gz"},
    "Code": {".py", ".ts", ".tsx", ".js", ".jsx", ".json", ".yaml", ".yml", ".ps1", ".bat", ".cs", ".cpp"},
    "Installers": {".exe", ".msi", ".msix"},
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class PersonalAssistantManager:
    """Unified SQLite WAL assistant hub with dry-run-first safety and zero auto-send."""

    def __init__(self, db_path: Path, context_broker: Any = None, notes_store: Any = None, undo_hub: Any = None) -> None:
        self.db_path = db_path
        self.context_broker = context_broker
        self.notes_store = notes_store
        self.undo_hub = undo_hub
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        if undo_hub is not None:
            undo_hub.register_handler("files", self._undo_file_batch)

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pa_tasks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    project_id TEXT NOT NULL DEFAULT '',
                    priority INTEGER NOT NULL DEFAULT 50,
                    status TEXT NOT NULL DEFAULT 'todo',
                    due_at TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pa_reminders (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    trigger_at TEXT NOT NULL,
                    context_tag TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    repeat_rule TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pa_goals (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    target_date TEXT NOT NULL DEFAULT '',
                    progress_pct INTEGER NOT NULL DEFAULT 0,
                    milestones_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pa_followups (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    person TEXT NOT NULL DEFAULT '',
                    due_at TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pa_knowledge_items (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'brief',
                    summary TEXT NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pa_file_batches (
                    id TEXT PRIMARY KEY,
                    directory TEXT NOT NULL,
                    moves_json TEXT NOT NULL,
                    undone INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    # Tasks
    def list_tasks(self, status: str = "") -> list[dict[str, Any]]:
        with self._lock:
            if status:
                rows = self._conn.execute("SELECT * FROM pa_tasks WHERE status=? ORDER BY priority DESC, updated_at DESC", (status,)).fetchall()
            else:
                rows = self._conn.execute("SELECT * FROM pa_tasks ORDER BY priority DESC, updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def create_task(self, title: str, project_id: str = "", priority: int = 50, due_at: str = "", notes: str = "") -> dict[str, Any]:
        tid = new_id("tsk")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO pa_tasks (id, title, project_id, priority, status, due_at, notes, created_at, updated_at) VALUES (?, ?, ?, ?, 'todo', ?, ?, ?, ?)",
                (tid, title.strip(), project_id, max(1, min(100, int(priority))), due_at, notes, now, now),
            )
            self._conn.commit()
        return {"id": tid, "title": title.strip(), "project_id": project_id, "priority": priority, "status": "todo", "due_at": due_at, "notes": notes, "created_at": now, "updated_at": now}

    def update_task(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {"title", "project_id", "priority", "status", "due_at", "notes"}
        updates = {k: v for k, v in patch.items() if k in allowed}
        if not updates:
            return None
        updates["updated_at"] = utc_now_iso()
        with self._lock:
            sets = ", ".join(f"{k}=?" for k in updates.keys())
            cur = self._conn.execute(f"UPDATE pa_tasks SET {sets} WHERE id=?", (*updates.values(), task_id))
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            row = self._conn.execute("SELECT * FROM pa_tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def delete_task(self, task_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM pa_tasks WHERE id=?", (task_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # Reminders
    def list_reminders(self, status: str = "") -> list[dict[str, Any]]:
        with self._lock:
            if status:
                rows = self._conn.execute("SELECT * FROM pa_reminders WHERE status=? ORDER BY trigger_at ASC", (status,)).fetchall()
            else:
                rows = self._conn.execute("SELECT * FROM pa_reminders ORDER BY trigger_at ASC").fetchall()
        return [dict(r) for r in rows]

    def create_reminder(self, title: str, trigger_at: str, context_tag: str = "", repeat_rule: str = "") -> dict[str, Any]:
        rid = new_id("rem")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO pa_reminders (id, title, trigger_at, context_tag, status, repeat_rule, created_at) VALUES (?, ?, ?, ?, 'pending', ?, ?)",
                (rid, title.strip(), trigger_at.strip(), context_tag, repeat_rule, now),
            )
            self._conn.commit()
        return {"id": rid, "title": title.strip(), "trigger_at": trigger_at.strip(), "context_tag": context_tag, "status": "pending", "repeat_rule": repeat_rule, "created_at": now}

    def update_reminder_status(self, rem_id: str, status: str, trigger_at: str | None = None) -> dict[str, Any] | None:
        if status not in {"pending", "fired", "snoozed", "done"}:
            return None
        with self._lock:
            if trigger_at:
                cur = self._conn.execute("UPDATE pa_reminders SET status=?, trigger_at=? WHERE id=?", (status, trigger_at, rem_id))
            else:
                cur = self._conn.execute("UPDATE pa_reminders SET status=? WHERE id=?", (status, rem_id))
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            row = self._conn.execute("SELECT * FROM pa_reminders WHERE id=?", (rem_id,)).fetchone()
        return dict(row) if row else None

    # Goals
    def list_goals(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM pa_goals ORDER BY created_at DESC").fetchall()
        return [{**dict(r), "milestones": json.loads(r["milestones_json"] or "[]")} for r in rows]

    def create_goal(self, title: str, target_date: str = "", milestones: list[str] | None = None) -> dict[str, Any]:
        gid = new_id("goal")
        now = utc_now_iso()
        ms = [{"text": m, "done": False} for m in (milestones or []) if str(m).strip()]
        with self._lock:
            self._conn.execute(
                "INSERT INTO pa_goals (id, title, target_date, progress_pct, milestones_json, status, created_at) VALUES (?, ?, ?, 0, ?, 'active', ?)",
                (gid, title.strip(), target_date, json.dumps(ms, ensure_ascii=False), now),
            )
            self._conn.commit()
        return {"id": gid, "title": title.strip(), "target_date": target_date, "progress_pct": 0, "milestones": ms, "status": "active", "created_at": now}

    # Follow-ups
    def list_followups(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM pa_followups ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def create_followup(self, title: str, person: str = "", due_at: str = "") -> dict[str, Any]:
        fid = new_id("fup")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO pa_followups (id, title, person, due_at, status, created_at) VALUES (?, ?, ?, ?, 'open', ?)",
                (fid, title.strip(), person.strip(), due_at, now),
            )
            self._conn.commit()
        return {"id": fid, "title": title.strip(), "person": person.strip(), "due_at": due_at, "status": "open", "created_at": now}

    # PKM / Knowledge Briefs
    def list_knowledge(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM pa_knowledge_items ORDER BY created_at DESC").fetchall()
        return [{**dict(r), "sources": json.loads(r["sources_json"] or "[]"), "tags": json.loads(r["tags_json"] or "[]")} for r in rows]

    def add_knowledge(self, title: str, summary: str, kind: str = "brief", sources: list[str] | None = None, tags: list[str] | None = None) -> dict[str, Any]:
        kid = new_id("pkm")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO pa_knowledge_items (id, title, kind, summary, sources_json, tags_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (kid, title.strip(), kind, summary.strip(), json.dumps(sources or []), json.dumps(tags or []), now),
            )
            self._conn.commit()
        return {"id": kid, "title": title.strip(), "kind": kind, "summary": summary.strip(), "sources": sources or [], "tags": tags or [], "created_at": now}

    # Draft-only Email Assistance (NEVER sends automatically)
    def draft_email_reply(self, thread_text: str, tone: str = "polite", goal: str = "") -> dict[str, Any]:
        raw = (thread_text or "").strip()
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        subject_line = next((l for l in lines if l.lower().startswith("subject:")), "Re: Your message")
        action_hints = [l for l in lines if any(k in l.lower() for k in ("please", "deadline", "send", "share", "review", "meeting", "tomorrow", "by "))][:4]
        greeting = "Hi," if tone != "formal" else "Dear Sir/Madam,"
        closing = "Best regards," if tone == "formal" else "Thanks,"
        body_core = goal.strip() or "Thank you for your message. I have reviewed the details and will follow up shortly."
        draft = f"{subject_line}\n\n{greeting}\n\n{body_core}\n\n{closing}\n"
        return {
            "ok": True,
            "draft_only": True,
            "auto_sent": False,
            "subject": subject_line,
            "action_items": action_hints,
            "draft": draft,
            "note": "Draft only — explicit user approval is required before sending any email.",
        }

    # Dry-run-first File Organizer with SHA-256 Undo Receipt
    def _is_safe_dir(self, directory: str) -> tuple[bool, Path | None, str]:
        if not directory.strip():
            return (False, None, "Directory path is required.")
        norm = directory.strip().lower().replace("/", "\\")
        if any(norm.startswith(p.replace("/", "\\")) for p in _BLOCKED_SYS_PREFIXES):
            return (False, None, "Refusing to organize a protected Windows/system directory.")
        p = Path(directory).expanduser().resolve()
        if not p.exists() or not p.is_dir():
            return (False, None, f"Directory does not exist: {p}")
        return (True, p, "")

    def plan_file_organization(self, directory: str) -> dict[str, Any]:
        ok, base, err = self._is_safe_dir(directory)
        if not ok or base is None:
            return {"ok": False, "error": err}
        plan: list[dict[str, str]] = []
        for entry in sorted(base.iterdir()):
            if not entry.is_file():
                continue
            ext = entry.suffix.lower()
            bucket = "Other"
            for cat, exts in _EXT_CATEGORIES.items():
                if ext in exts:
                    bucket = cat
                    break
            dest = base / bucket / entry.name
            if dest != entry:
                plan.append({"src": str(entry), "dest": str(dest), "category": bucket})
        return {"ok": True, "dry_run": True, "directory": str(base), "move_count": len(plan), "moves": plan}

    def apply_file_organization(self, directory: str, moves: list[dict[str, str]] | None = None) -> dict[str, Any]:
        ok, base, err = self._is_safe_dir(directory)
        if not ok or base is None:
            return {"ok": False, "error": err}
        if moves is None:
            moves = self.plan_file_organization(directory).get("moves", [])
        applied: list[dict[str, str]] = []
        for mv in moves:
            src = Path(mv["src"]).resolve()
            dest = Path(mv["dest"]).resolve()
            if not str(src).startswith(str(base)) or not str(dest).startswith(str(base)):
                continue
            if not src.exists() or not src.is_file():
                continue
            digest = _sha256(src)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            applied.append({"src": str(src), "dest": str(dest), "sha256": digest})
        bid = new_id("fbat")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO pa_file_batches (id, directory, moves_json, undone, created_at) VALUES (?, ?, ?, 0, ?)",
                (bid, str(base), json.dumps(applied), now),
            )
            self._conn.commit()
        if self.undo_hub is not None and applied:
            self.undo_hub.record("files", f"Organized {len(applied)} files in {base.name}", {"batch_id": bid}, {"move_count": len(applied)})
        return {"ok": True, "batch_id": bid, "applied_count": len(applied), "moves": applied}

    def undo_file_batch(self, batch_id: str) -> dict[str, Any]:
        return self._undo_file_batch({"batch_id": batch_id})

    def _undo_file_batch(self, before: dict[str, Any]) -> dict[str, Any]:
        bid = str(before.get("batch_id", ""))
        with self._lock:
            row = self._conn.execute("SELECT * FROM pa_file_batches WHERE id=?", (bid,)).fetchone()
        if not row or row["undone"]:
            return {"ok": False, "error": "Batch not found or already undone."}
        moves = json.loads(row["moves_json"] or "[]")
        restored = 0
        for mv in reversed(moves):
            src = Path(mv["src"])
            dest = Path(mv["dest"])
            if dest.exists():
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dest), str(src))
                restored += 1
        with self._lock:
            self._conn.execute("UPDATE pa_file_batches SET undone=1 WHERE id=?", (bid,))
            self._conn.commit()
        return {"ok": True, "batch_id": bid, "restored_count": restored}

    # Meeting Prep & Daily Plan
    def meeting_prep(self, topic: str) -> dict[str, Any]:
        events = self.context_broker.list_events(limit=10) if self.context_broker else []
        matching_events = [e for e in events if topic.lower() in e["title"].lower() or topic.lower() in e.get("notes", "").lower()]
        notes = self.notes_store.search_notes(topic, limit=5) if self.notes_store else []
        open_tasks = [t for t in self.list_tasks() if t["status"] != "done" and (not topic or topic.lower() in t["title"].lower() or topic.lower() in t.get("notes", "").lower())]
        return {
            "ok": True,
            "topic": topic,
            "events": matching_events,
            "related_notes": [{"id": n["id"], "title": n["title"]} for n in notes],
            "open_tasks": open_tasks[:6],
            "suggested_agenda": [f"Review current status on {topic or 'project'}", "Discuss blockers & open tasks", "Confirm next owners & due dates"],
        }

    def daily_plan(self) -> dict[str, Any]:
        today = datetime.now().strftime("%Y-%m-%d")
        tasks = [t for t in self.list_tasks() if t["status"] != "done"]
        reminders = [r for r in self.list_reminders() if r["status"] in {"pending", "snoozed"}]
        goals = [g for g in self.list_goals() if g["status"] == "active"]
        followups = [f for f in self.list_followups() if f["status"] == "open"]
        events = self.context_broker.list_events(limit=10) if self.context_broker else []
        routines = [r for r in (self.context_broker.list_routines() if self.context_broker else []) if r["approved"] and r["enabled"]]
        return {
            "date": today,
            "top_tasks": tasks[:6],
            "reminders": reminders[:6],
            "calendar_events": events[:6],
            "active_goals": goals[:4],
            "open_followups": followups[:5],
            "active_routines": routines[:5],
        }

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
