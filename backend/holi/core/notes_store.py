"""Samsung Notes-style Notepad Store — unlimited nested folders, Trash, rich blocks, attachments, lock, FTS5, and Smart Voice Filing."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso


def _hash_pin(pin: str) -> str:
    salt = "holi_note_lock_v1"
    return hashlib.sha256(f"{salt}:{pin}".encode("utf-8")).hexdigest()


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name or "file")
    return cleaned[:80] or "file"


class NotesStore:
    """SQLite WAL Samsung Notes-style hierarchical notepad with smart voice filing (`manage_note`)."""

    def __init__(self, db_path: Path, attachments_dir: Path | None = None, undo_hub: Any = None) -> None:
        self.db_path = db_path
        self.attachments_dir = attachments_dir or (db_path.parent / "note_attachments")
        self.attachments_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._has_fts5 = False
        self._undo_hub = undo_hub
        self._on_change_callbacks: list[Any] = []
        self._init_schema()
        self._seed_default_folders()
        if undo_hub is not None:
            undo_hub.register_handler("notes", self._handle_undo)

    def register_on_change(self, cb: Any) -> None:
        self._on_change_callbacks.append(cb)

    def _emit_change(self) -> None:
        for cb in list(self._on_change_callbacks):
            try:
                cb()
            except Exception:
                pass

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS note_folders (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    parent_id TEXT,
                    color TEXT NOT NULL DEFAULT '#38bdf8',
                    icon TEXT NOT NULL DEFAULT 'folder',
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS rich_notes (
                    id TEXT PRIMARY KEY,
                    folder_id TEXT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL DEFAULT '',
                    checklist_json TEXT NOT NULL DEFAULT '[]',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    template TEXT NOT NULL DEFAULT 'blank',
                    color TEXT NOT NULL DEFAULT '',
                    pinned INTEGER NOT NULL DEFAULT 0,
                    favorite INTEGER NOT NULL DEFAULT 0,
                    is_locked INTEGER NOT NULL DEFAULT 0,
                    lock_hash TEXT NOT NULL DEFAULT '',
                    in_trash INTEGER NOT NULL DEFAULT 0,
                    trashed_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS note_attachments (
                    id TEXT PRIMARY KEY,
                    note_id TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'image',
                    filename TEXT NOT NULL,
                    rel_path TEXT NOT NULL,
                    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
                    size_bytes INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            try:
                cur.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS rich_notes_fts
                    USING fts5(id UNINDEXED, title, content, tokenize='unicode61')
                    """
                )
                self._has_fts5 = True
            except Exception:
                self._has_fts5 = False
            self._conn.commit()

    def _seed_default_folders(self) -> None:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS c FROM note_folders").fetchone()
            if row and int(row["c"]) > 0:
                return
            now = utc_now_iso()
            defaults = [
                ("fld_personal", "Personal", None, "#a855f7", "user", 0),
                ("fld_work", "Work", None, "#38bdf8", "briefcase", 1),
                ("fld_ideas", "Ideas", None, "#f59e0b", "lightbulb", 2),
            ]
            for fid, name, pid, color, icon, order in defaults:
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO note_folders (id, name, parent_id, color, icon, sort_order, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (fid, name, pid, color, icon, order, now, now),
                )
            self._conn.commit()

    def _fts_sync(self, note_id: str, title: str, content: str, is_locked: bool) -> None:
        if not self._has_fts5:
            return
        try:
            self._conn.execute("DELETE FROM rich_notes_fts WHERE id = ?", (note_id,))
            if not is_locked:
                self._conn.execute(
                    "INSERT INTO rich_notes_fts (id, title, content) VALUES (?, ?, ?)",
                    (note_id, title, content),
                )
        except Exception:
            pass

    def _note_dict(self, r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "folder_id": r["folder_id"],
            "title": r["title"],
            "content": r["content"],
            "checklist": json.loads(r["checklist_json"] or "[]"),
            "tags": json.loads(r["tags_json"] or "[]"),
            "template": r["template"],
            "color": r["color"],
            "pinned": bool(r["pinned"]),
            "favorite": bool(r["favorite"]),
            "is_locked": bool(r["is_locked"]),
            "in_trash": bool(r["in_trash"]),
            "trashed_at": r["trashed_at"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    # Folder CRUD (unlimited nesting)
    def list_folders(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM note_folders ORDER BY sort_order ASC, name ASC"
            ).fetchall()
        by_id = {r["id"]: dict(r) for r in rows}

        def path_of(fid: str | None) -> str:
            parts: list[str] = []
            seen: set[str] = set()
            cur = fid
            while cur and cur in by_id and cur not in seen:
                seen.add(cur)
                parts.append(by_id[cur]["name"])
                cur = by_id[cur].get("parent_id")
            return "/".join(reversed(parts))

        out = []
        for r in rows:
            d = dict(r)
            d["path"] = path_of(r["id"])
            out.append(d)
        return out

    def create_folder(self, name: str, parent_id: str | None = None, color: str = "#38bdf8", icon: str = "folder") -> dict[str, Any]:
        clean = (name or "").strip()
        if not clean:
            raise ValueError("Folder name is required.")
        fid = new_id("fld")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO note_folders (id, name, parent_id, color, icon, sort_order, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (fid, clean, parent_id or None, color, icon, now, now),
            )
            self._conn.commit()
        self._emit_change()
        return {"id": fid, "name": clean, "parent_id": parent_id or None, "color": color, "icon": icon, "sort_order": 0, "created_at": now, "updated_at": now}

    def update_folder(self, folder_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {"name", "parent_id", "color", "icon", "sort_order"}
        updates = {k: v for k, v in patch.items() if k in allowed}
        if not updates:
            return None
        updates["updated_at"] = utc_now_iso()
        with self._lock:
            cur = self._conn.execute("SELECT * FROM note_folders WHERE id=?", (folder_id,)).fetchone()
            if not cur:
                return None
            sets = ", ".join(f"{k}=?" for k in updates.keys())
            self._conn.execute(f"UPDATE note_folders SET {sets} WHERE id=?", (*updates.values(), folder_id))
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM note_folders WHERE id=?", (folder_id,)).fetchone()
        self._emit_change()
        return dict(row) if row else None

    def delete_folder(self, folder_id: str) -> bool:
        with self._lock:
            # Reparent sub-folders and notes up to parent so nothing is silently lost
            row = self._conn.execute("SELECT parent_id FROM note_folders WHERE id=?", (folder_id,)).fetchone()
            if not row:
                return False
            parent_id = row["parent_id"]
            self._conn.execute("UPDATE note_folders SET parent_id=? WHERE parent_id=?", (parent_id, folder_id))
            self._conn.execute("UPDATE rich_notes SET folder_id=? WHERE folder_id=?", (parent_id, folder_id))
            self._conn.execute("DELETE FROM note_folders WHERE id=?", (folder_id,))
            self._conn.commit()
        self._emit_change()
        return True

    def resolve_folder_path(self, folder_path: str, create_missing: bool = False) -> tuple[str | None, str]:
        raw = (folder_path or "").strip()
        if not raw:
            return (None, "")
        parts = [p.strip() for p in re.split(r"[/\\>]+", raw) if p.strip()]
        if not parts:
            return (None, "")
        parent_id: str | None = None
        built: list[str] = []
        for part in parts:
            folders = self.list_folders()
            match = next((f for f in folders if f.get("parent_id") == parent_id and f["name"].lower() == part.lower()), None)
            if not match:
                # Fuzzy contains match at same parent level
                match = next((f for f in folders if f.get("parent_id") == parent_id and part.lower() in f["name"].lower()), None)
            if not match and parent_id is None:
                # Fallback anywhere by name
                match = next((f for f in folders if f["name"].lower() == part.lower()), None)
            if match:
                parent_id = match["id"]
                built.append(match["name"])
            elif create_missing:
                created = self.create_folder(part, parent_id=parent_id)
                parent_id = created["id"]
                built.append(created["name"])
            else:
                return (None, "")
        return (parent_id, "/".join(built))

    # Note CRUD
    def create_note(
        self,
        title: str,
        content: str = "",
        folder_id: str | None = None,
        checklist: list[dict] | None = None,
        tags: list[str] | None = None,
        template: str = "blank",
        color: str = "",
        pinned: bool = False,
        favorite: bool = False,
    ) -> dict[str, Any]:
        nid = new_id("note")
        now = utc_now_iso()
        clean_title = (title or "Untitled Note").strip()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO rich_notes (
                    id, folder_id, title, content, checklist_json, tags_json, template, color,
                    pinned, favorite, is_locked, lock_hash, in_trash, trashed_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '', 0, NULL, ?, ?)
                """,
                (
                    nid, folder_id or None, clean_title, content or "",
                    json.dumps(checklist or [], ensure_ascii=False),
                    json.dumps(tags or [], ensure_ascii=False),
                    template or "blank", color or "",
                    int(bool(pinned)), int(bool(favorite)), now, now,
                ),
            )
            self._fts_sync(nid, clean_title, content or "", False)
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM rich_notes WHERE id=?", (nid,)).fetchone()
        self._emit_change()
        return self._note_dict(row)

    def get_note(self, note_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM rich_notes WHERE id=?", (note_id,)).fetchone()
        if not row:
            return None
        d = self._note_dict(row)
        d["attachments"] = self.list_attachments(note_id)
        return d

    def list_notes(
        self,
        folder_id: str | None = None,
        in_trash: bool = False,
        q: str = "",
        tag: str = "",
        favorites_only: bool = False,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        self._purge_expired_trash()
        clauses = ["in_trash = ?"]
        params: list[Any] = [int(bool(in_trash))]
        if folder_id == "__root__":
            clauses.append("folder_id IS NULL")
        elif folder_id:
            clauses.append("folder_id = ?")
            params.append(folder_id)
        if favorites_only:
            clauses.append("favorite = 1")
        if q.strip():
            like = f"%{q.strip()}%"
            clauses.append("(title LIKE ? OR content LIKE ? OR tags_json LIKE ?)")
            params.extend([like, like, like])
        if tag.strip():
            clauses.append("tags_json LIKE ?")
            params.append(f'%"{tag.strip()}"%')
        sql = f"SELECT * FROM rich_notes WHERE {' AND '.join(clauses)} ORDER BY pinned DESC, updated_at DESC LIMIT ?"
        params.append(max(1, min(500, limit)))
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._note_dict(r) for r in rows]

    def search_notes(self, query: str, include_locked: bool = False, limit: int = 40) -> list[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return self.list_notes(limit=limit)
        with self._lock:
            ids: list[str] = []
            if self._has_fts5:
                try:
                    safe_q = re.sub(r'["\'*]+', " ", q)
                    rows = self._conn.execute(
                        "SELECT id FROM rich_notes_fts WHERE rich_notes_fts MATCH ? LIMIT ?",
                        (safe_q, limit),
                    ).fetchall()
                    ids = [r["id"] for r in rows]
                except Exception:
                    ids = []
            if ids:
                ph = ",".join("?" for _ in ids)
                extra = "" if include_locked else " AND is_locked = 0"
                rows = self._conn.execute(
                    f"SELECT * FROM rich_notes WHERE id IN ({ph}) AND in_trash = 0{extra}", ids
                ).fetchall()
                return [self._note_dict(r) for r in rows]
        results = self.list_notes(q=q, limit=limit)
        return results if include_locked else [n for n in results if not n.get("is_locked")]

    def update_note(self, note_id: str, patch: dict[str, Any], record_undo: bool = True) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute("SELECT * FROM rich_notes WHERE id=?", (note_id,)).fetchone()
            if not cur:
                return None
            before = self._note_dict(cur)
            updates: dict[str, Any] = {"updated_at": now}
            if "title" in patch:
                updates["title"] = str(patch["title"]).strip() or before["title"]
            if "content" in patch:
                updates["content"] = str(patch["content"])
            if "folder_id" in patch:
                updates["folder_id"] = patch["folder_id"] or None
            if "checklist" in patch:
                updates["checklist_json"] = json.dumps(patch["checklist"] or [], ensure_ascii=False)
            if "tags" in patch:
                updates["tags_json"] = json.dumps(patch["tags"] or [], ensure_ascii=False)
            if "template" in patch:
                updates["template"] = str(patch["template"])
            if "color" in patch:
                updates["color"] = str(patch["color"])
            if "pinned" in patch:
                updates["pinned"] = int(bool(patch["pinned"]))
            if "favorite" in patch:
                updates["favorite"] = int(bool(patch["favorite"]))
            if "lock_pin" in patch:
                pin = str(patch["lock_pin"] or "").strip()
                if pin:
                    updates["is_locked"] = 1
                    updates["lock_hash"] = _hash_pin(pin)
                else:
                    updates["is_locked"] = 0
                    updates["lock_hash"] = ""
            sets = ", ".join(f"{k}=?" for k in updates.keys())
            self._conn.execute(f"UPDATE rich_notes SET {sets} WHERE id=?", (*updates.values(), note_id))
            row = self._conn.execute("SELECT * FROM rich_notes WHERE id=?", (note_id,)).fetchone()
            self._fts_sync(note_id, row["title"], row["content"], bool(row["is_locked"]))
            self._conn.commit()
            after = self._note_dict(row)
        if record_undo and self._undo_hub is not None:
            self._undo_hub.record("notes", f"Updated note '{after['title']}'", {"op": "restore_note", "note": before}, {"id": note_id})
        self._emit_change()
        return after

    def _handle_undo(self, before: dict[str, Any]) -> dict[str, Any]:
        if before.get("op") == "restore_note" and isinstance(before.get("note"), dict):
            n = before["note"]
            restored = self.update_note(n["id"], {
                "title": n["title"],
                "content": n["content"],
                "folder_id": n["folder_id"],
                "checklist": n["checklist"],
                "tags": n["tags"],
                "pinned": n["pinned"],
                "favorite": n["favorite"],
            }, record_undo=False)
            return {"ok": restored is not None, "note": restored}
        return {"ok": False, "error": "Unsupported note undo op."}

    def verify_pin(self, note_id: str, pin: str) -> bool:
        with self._lock:
            row = self._conn.execute("SELECT is_locked, lock_hash FROM rich_notes WHERE id=?", (note_id,)).fetchone()
        if not row or not row["is_locked"]:
            return True
        return row["lock_hash"] == _hash_pin(pin or "")

    def trash_note(self, note_id: str, permanent: bool = False) -> bool:
        now = utc_now_iso()
        with self._lock:
            if permanent:
                cur = self._conn.execute("DELETE FROM rich_notes WHERE id=?", (note_id,))
                self._conn.execute("DELETE FROM note_attachments WHERE note_id=?", (note_id,))
                if self._has_fts5:
                    self._conn.execute("DELETE FROM rich_notes_fts WHERE id=?", (note_id,))
                self._conn.commit()
                ok = cur.rowcount > 0
            else:
                cur = self._conn.execute("UPDATE rich_notes SET in_trash=1, trashed_at=?, updated_at=? WHERE id=?", (now, now, note_id))
                self._conn.commit()
                ok = cur.rowcount > 0
        if ok:
            self._emit_change()
        return ok

    def restore_note(self, note_id: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute("UPDATE rich_notes SET in_trash=0, trashed_at=NULL, updated_at=? WHERE id=?", (now, note_id))
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            row = self._conn.execute("SELECT * FROM rich_notes WHERE id=?", (note_id,)).fetchone()
        self._emit_change()
        return self._note_dict(row) if row else None

    def _purge_expired_trash(self) -> None:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        with self._lock:
            self._conn.execute("DELETE FROM rich_notes WHERE in_trash=1 AND trashed_at IS NOT NULL AND trashed_at < ?", (cutoff,))
            self._conn.commit()

    # Attachments (images, sketches, voice memos)
    def save_attachment(self, note_id: str, filename: str, data_b64: str, kind: str = "image", mime_type: str = "image/png") -> dict[str, Any]:
        raw_b64 = data_b64.split(",", 1)[1] if "," in data_b64 else data_b64
        data = base64.b64decode(raw_b64)
        aid = new_id("att")
        safe = f"{aid}_{_safe_filename(filename)}"
        out_path = self.attachments_dir / safe
        out_path.write_bytes(data)
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO note_attachments (id, note_id, kind, filename, rel_path, mime_type, size_bytes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (aid, note_id, kind, filename, safe, mime_type, len(data), now),
            )
            self._conn.commit()
        self._emit_change()
        return {"id": aid, "note_id": note_id, "kind": kind, "filename": filename, "rel_path": safe, "mime_type": mime_type, "size_bytes": len(data), "created_at": now}

    def list_attachments(self, note_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM note_attachments WHERE note_id=? ORDER BY created_at ASC", (note_id,)).fetchall()
        return [dict(r) for r in rows]

    def export_note(self, note_id: str, fmt: str = "md") -> dict[str, Any] | None:
        note = self.get_note(note_id)
        if not note:
            return None
        lines = [f"# {note['title']}" if fmt == "md" else note["title"], ""]
        if note.get("content"):
            lines.append(note["content"])
        if note.get("checklist"):
            lines.append("")
            for item in note["checklist"]:
                mark = "x" if item.get("done") else " "
                lines.append(f"- [{mark}] {item.get('text', '')}")
        text = "\n".join(lines).strip() + "\n"
        return {"ok": True, "format": fmt, "filename": f"{_safe_filename(note['title'])}.{fmt}", "content": text}

    # Smart Voice Filing (`manage_note` tool) with disambiguation + verified readback
    def manage_note_smart(
        self,
        action: str = "create",
        content: str = "",
        folder_path: str = "",
        title: str = "",
        section_heading: str = "",
        create_missing_folder: bool = True,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        act = (action or "create").lower().strip()
        target_folder_id: str | None = None
        resolved_folder_path = ""
        if folder_path:
            target_folder_id, resolved_folder_path = self.resolve_folder_path(folder_path, create_missing=create_missing_folder)
            if target_folder_id is None and not create_missing_folder:
                return {"ok": False, "verified": False, "status": "needs_clarification", "error": f"Folder '{folder_path}' not found."}

        if act == "create":
            created = self.create_note(
                title=title or (content[:40] if content else "New Note"),
                content=content,
                folder_id=target_folder_id,
                tags=tags or [],
            )
            check = self.get_note(created["id"])
            ok = check is not None
            return {
                "ok": ok,
                "verified": ok,
                "status": "completed_verified" if ok else "failed",
                "action": "create",
                "evidence": {
                    "note_id": created["id"],
                    "folder_path": resolved_folder_path or "Root",
                    "title": check["title"] if check else "",
                    "char_count": len((check or {}).get("content", "")),
                },
            }

        # Find existing note by title across folder (with disambiguation if ambiguous!)
        all_notes = self.list_notes(folder_id=target_folder_id, q=title, limit=50)
        exact = [n for n in all_notes if n["title"].lower() == title.lower()] if title else []
        candidates = exact if exact else [n for n in all_notes if title.lower() in n["title"].lower()] if title else all_notes[:1]
        if len(candidates) > 1 and not target_folder_id:
            folders_map = {f["id"]: f["path"] for f in self.list_folders()}
            options = [f"{folders_map.get(c['folder_id'] or '', 'Root')}/{c['title']}" for c in candidates[:5]]
            return {
                "ok": False,
                "verified": False,
                "status": "needs_clarification",
                "message": f"Multiple notes match '{title}': {', '.join(options)}. Which folder should I use?",
                "candidates": options,
            }
        if not candidates:
            # Create cleanly if appending/checklist target doesn't exist yet
            if act in {"append", "prepend", "add_checklist", "insert_under_section"}:
                checklist = [{"text": content, "done": False}] if act == "add_checklist" else []
                body = "" if act == "add_checklist" else (f"## {section_heading}\n{content}" if section_heading else content)
                created = self.create_note(title=title or "Quick Note", content=body, folder_id=target_folder_id, checklist=checklist, tags=tags or [])
                return {
                    "ok": True,
                    "verified": True,
                    "status": "completed_verified",
                    "action": f"created_and_{act}",
                    "evidence": {"note_id": created["id"], "folder_path": resolved_folder_path or "Root", "title": created["title"], "char_count": len(created["content"])},
                }
            return {"ok": False, "verified": False, "status": "failed", "error": f"Note '{title}' not found."}

        target = candidates[0]
        if act == "append":
            new_body = (target["content"].rstrip() + "\n" + content).strip() if target["content"] else content
            updated = self.update_note(target["id"], {"content": new_body})
        elif act == "prepend":
            new_body = (content + "\n" + target["content"].lstrip()).strip() if target["content"] else content
            updated = self.update_note(target["id"], {"content": new_body})
        elif act == "replace":
            updated = self.update_note(target["id"], {"content": content})
        elif act == "move":
            updated = self.update_note(target["id"], {"folder_id": target_folder_id})
        elif act == "add_checklist":
            items = list(target.get("checklist") or [])
            for line in [l.strip() for l in content.splitlines() if l.strip()]:
                items.append({"text": line, "done": False})
            updated = self.update_note(target["id"], {"checklist": items})
        elif act == "insert_under_section":
            heading = (section_heading or "Notes").strip()
            body = target["content"] or ""
            pat = re.compile(rf"(^#+\s*{re.escape(heading)}\s*$)", re.IGNORECASE | re.MULTILINE)
            m = pat.search(body)
            if m:
                idx = m.end()
                new_body = body[:idx] + f"\n{content}" + body[idx:]
            else:
                new_body = (body.rstrip() + f"\n\n## {heading}\n{content}").strip()
            updated = self.update_note(target["id"], {"content": new_body})
        else:
            return {"ok": False, "verified": False, "status": "failed", "error": f"Unknown manage_note action: {act}"}

        verified = self.get_note(target["id"])
        folders_map = {f["id"]: f["path"] for f in self.list_folders()}
        return {
            "ok": updated is not None and verified is not None,
            "verified": verified is not None,
            "status": "completed_verified" if verified is not None else "failed",
            "action": act,
            "evidence": {
                "note_id": target["id"],
                "folder_path": folders_map.get((verified or {}).get("folder_id") or "", "Root"),
                "title": (verified or {}).get("title", ""),
                "char_count": len((verified or {}).get("content", "")),
                "checklist_count": len((verified or {}).get("checklist") or []),
            },
        }

    def export_all(self, include_locked: bool = False) -> dict[str, Any]:
        with self._lock:
            folders = [dict(r) for r in self._conn.execute("SELECT * FROM note_folders").fetchall()]
            if include_locked:
                notes = [self._note_dict(r) for r in self._conn.execute("SELECT * FROM rich_notes").fetchall()]
            else:
                notes = [self._note_dict(r) for r in self._conn.execute("SELECT * FROM rich_notes WHERE is_locked = 0").fetchall()]
            atts = [dict(r) for r in self._conn.execute("SELECT * FROM note_attachments").fetchall()]
        return {"note_folders": folders, "rich_notes": notes, "note_attachments": atts}

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
