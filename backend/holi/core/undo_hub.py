"""Central Undo Time-Machine — tracks reversible changes across Holi v4.13.0."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Callable

from holi.core.models import new_id, utc_now_iso


class UndoHub:
    """Chronological SQLite ledger of reversible edits (Notes, Settings, Rules, Macros, Files)."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS undo_timeline (
                    id TEXT PRIMARY KEY,
                    domain TEXT NOT NULL,
                    label TEXT NOT NULL,
                    before_json TEXT NOT NULL,
                    after_json TEXT NOT NULL DEFAULT '{}',
                    rolled_back INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def register_handler(self, domain: str, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self._handlers[domain] = handler

    def record(self, domain: str, label: str, before: dict[str, Any], after: dict[str, Any] | None = None) -> dict[str, Any]:
        uid = new_id("undo")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO undo_timeline (id, domain, label, before_json, after_json, rolled_back, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (uid, domain, label[:240], json.dumps(before, ensure_ascii=False), json.dumps(after or {}, ensure_ascii=False), now),
            )
            self._conn.commit()
        return {"id": uid, "domain": domain, "label": label[:240], "rolled_back": False, "created_at": now}

    def list_entries(self, domain: str = "", limit: int = 80) -> list[dict[str, Any]]:
        with self._lock:
            if domain.strip():
                rows = self._conn.execute(
                    "SELECT * FROM undo_timeline WHERE domain = ? ORDER BY created_at DESC LIMIT ?",
                    (domain.strip(), max(1, min(300, limit))),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM undo_timeline ORDER BY created_at DESC LIMIT ?",
                    (max(1, min(300, limit)),),
                ).fetchall()
        out = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "domain": r["domain"],
                    "label": r["label"],
                    "before": json.loads(r["before_json"] or "{}"),
                    "after": json.loads(r["after_json"] or "{}"),
                    "rolled_back": bool(r["rolled_back"]),
                    "created_at": r["created_at"],
                }
            )
        return out

    def rollback(self, entry_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM undo_timeline WHERE id = ?", (entry_id,)).fetchone()
        if not row:
            return {"ok": False, "error": f"Undo entry not found: {entry_id}"}
        if row["rolled_back"]:
            return {"ok": False, "error": "Entry was already rolled back."}
        domain = str(row["domain"])
        handler = self._handlers.get(domain)
        if not handler:
            return {"ok": False, "error": f"No rollback handler registered for domain '{domain}'."}
        before = json.loads(row["before_json"] or "{}")
        result = handler(before)
        if result.get("ok"):
            with self._lock:
                self._conn.execute("UPDATE undo_timeline SET rolled_back = 1 WHERE id = ?", (entry_id,))
                self._conn.commit()
        return {"ok": bool(result.get("ok")), "domain": domain, "detail": result}

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
