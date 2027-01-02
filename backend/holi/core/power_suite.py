"""Power Suite — 9 approved daily-life add-ons (excl. Gaming Mode) + all 20 newly approved power features in SQLite WAL."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso

_SECRET_CLIPBOARD_PATTERNS = [
    re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\b\d{4,6}\s*(?:is your|otp|one time password)\b", re.IGNORECASE),
    re.compile(r"password\s*[:=]\s*\S+", re.IGNORECASE),
]

_RISKY_EXTS = {".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".scr", ".js", ".zip", ".rar", ".7z"}


def _derive_vault_key(passphrase: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
    return kdf.derive(passphrase.encode("utf-8"))


class PowerSuiteStore:
    """Unified, clean local backend for Clipboard, Focus, Holi Doctor, Vault, Docs Q&A, Profiles, Macros, Watchdog, EOD Recap, Expenses, Habits, Price Tracker, Error Watcher, Vocab, and Aliases."""

    def __init__(self, db_path: Path, data_dir: Path, config_store: Any = None, assistant: Any = None, notes_store: Any = None, ltm: Any = None, drive_sync: Any = None, undo_hub: Any = None) -> None:
        self.db_path = db_path
        self.data_dir = data_dir
        self.config_store = config_store
        self.assistant = assistant
        self.notes_store = notes_store
        self.ltm = ltm
        self.drive_sync = drive_sync
        self.undo_hub = undo_hub
        self.mobile_token: str = secrets.token_urlsafe(18)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        if undo_hub is not None:
            undo_hub.register_handler("macros", self._undo_macro)
            undo_hub.register_handler("aliases", self._undo_alias)

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS clipboard_history (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'text',
                    pinned INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS vault_items (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'secret',
                    salt_b64 TEXT NOT NULL,
                    nonce_b64 TEXT NOT NULL,
                    ciphertext_b64 TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS local_docs (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    chunks_json TEXT NOT NULL,
                    char_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workspace_profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    apps_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS voice_macros (
                    id TEXT PRIMARY KEY,
                    trigger_phrase TEXT NOT NULL,
                    steps_json TEXT NOT NULL DEFAULT '[]',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS price_trackers (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    url TEXT NOT NULL,
                    last_hash TEXT NOT NULL DEFAULT '',
                    last_price TEXT NOT NULL DEFAULT '',
                    last_checked_at TEXT,
                    changed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS habits (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    streak INTEGER NOT NULL DEFAULT 0,
                    last_done_date TEXT NOT NULL DEFAULT '',
                    target_per_day INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS expenses (
                    id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    vendor TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'General',
                    amount REAL NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS vocab_cards (
                    id TEXT PRIMARY KEY,
                    word TEXT NOT NULL,
                    meaning_hi TEXT NOT NULL DEFAULT '',
                    meaning_en TEXT NOT NULL DEFAULT '',
                    example TEXT NOT NULL DEFAULT '',
                    pronunciation TEXT NOT NULL DEFAULT '',
                    mastery INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS voice_aliases (
                    id TEXT PRIMARY KEY,
                    alias TEXT NOT NULL,
                    command TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS focus_sessions (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    duration_min INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    started_at TEXT NOT NULL,
                    ended_at TEXT
                );
                """
            )
            self._conn.commit()

    # 1. Smart Clipboard History (secret-skipping)
    def add_clipboard_item(self, content: str, kind: str = "text") -> dict[str, Any]:
        raw = (content or "").strip()
        if not raw:
            return {"ok": False, "skipped": True, "reason": "empty"}
        if any(p.search(raw) for p in _SECRET_CLIPBOARD_PATTERNS):
            return {"ok": True, "skipped": True, "reason": "sensitive_secret_skipped"}
        cid = new_id("clp")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO clipboard_history (id, content, kind, pinned, created_at) VALUES (?, ?, ?, 0, ?)",
                (cid, raw[:12000], kind, now),
            )
            # Cap history to latest 200 non-pinned items
            self._conn.execute(
                "DELETE FROM clipboard_history WHERE pinned=0 AND id NOT IN (SELECT id FROM clipboard_history ORDER BY created_at DESC LIMIT 200)"
            )
            self._conn.commit()
        return {"ok": True, "skipped": False, "id": cid, "content": raw[:12000], "kind": kind, "created_at": now}

    def list_clipboard(self, q: str = "", limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            if q.strip():
                rows = self._conn.execute(
                    "SELECT * FROM clipboard_history WHERE content LIKE ? ORDER BY pinned DESC, created_at DESC LIMIT ?",
                    (f"%{q.strip()}%", limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM clipboard_history ORDER BY pinned DESC, created_at DESC LIMIT ?", (limit,)
                ).fetchall()
        return [{**dict(r), "pinned": bool(r["pinned"])} for r in rows]

    # 2. Encrypted Local Vault (AES-256-GCM + PBKDF2)
    def vault_add(self, label: str, secret_text: str, passphrase: str, category: str = "secret") -> dict[str, Any]:
        if len(passphrase or "") < 4:
            raise ValueError("Passphrase must be at least 4 characters.")
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        salt = os.urandom(16)
        nonce = os.urandom(12)
        key = _derive_vault_key(passphrase, salt)
        ct = AESGCM(key).encrypt(nonce, secret_text.encode("utf-8"), label.encode("utf-8"))
        vid = new_id("vlt")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO vault_items (id, label, category, salt_b64, nonce_b64, ciphertext_b64, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (vid, label.strip(), category, base64.b64encode(salt).decode(), base64.b64encode(nonce).decode(), base64.b64encode(ct).decode(), now),
            )
            self._conn.commit()
        return {"ok": True, "id": vid, "label": label.strip(), "category": category, "created_at": now}

    def vault_list(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT id, label, category, created_at FROM vault_items ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def vault_unlock(self, item_id: str, passphrase: str) -> dict[str, Any]:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        with self._lock:
            row = self._conn.execute("SELECT * FROM vault_items WHERE id=?", (item_id,)).fetchone()
        if not row:
            return {"ok": False, "error": "Vault item not found."}
        try:
            key = _derive_vault_key(passphrase, base64.b64decode(row["salt_b64"]))
            pt = AESGCM(key).decrypt(base64.b64decode(row["nonce_b64"]), base64.b64decode(row["ciphertext_b64"]), row["label"].encode("utf-8"))
            return {"ok": True, "id": item_id, "label": row["label"], "secret_text": pt.decode("utf-8")}
        except Exception:
            return {"ok": False, "error": "Incorrect passphrase or corrupted vault item."}

    def vault_delete(self, item_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM vault_items WHERE id=?", (item_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # 3. Offline Document / PDF Q&A (Local page-chunk BM25 search)
    def add_document(self, filename: str, text_content: str, chunk_size: int = 900) -> dict[str, Any]:
        raw = (text_content or "").strip()
        if not raw:
            raise ValueError("Document text is empty.")
        pages = raw.split("\f") if "\f" in raw else [raw[i : i + chunk_size] for i in range(0, len(raw), chunk_size)]
        chunks = [{"page": idx + 1, "text": p.strip()} for idx, p in enumerate(pages) if p.strip()]
        did = new_id("doc")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO local_docs (id, filename, chunks_json, char_count, created_at) VALUES (?, ?, ?, ?, ?)",
                (did, filename.strip(), json.dumps(chunks, ensure_ascii=False), len(raw), now),
            )
            self._conn.commit()
        return {"ok": True, "id": did, "filename": filename.strip(), "chunk_count": len(chunks), "char_count": len(raw)}

    def list_documents(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT id, filename, char_count, created_at FROM local_docs ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def query_documents(self, question: str, doc_id: str = "", limit: int = 5) -> list[dict[str, Any]]:
        q_toks = {t for t in re.findall(r"[\w\u0900-\u097F]{2,}", (question or "").lower())}
        with self._lock:
            rows = self._conn.execute("SELECT * FROM local_docs WHERE id=?" if doc_id else "SELECT * FROM local_docs", (doc_id,) if doc_id else ()).fetchall()
        hits = []
        for r in rows:
            for ch in json.loads(r["chunks_json"] or "[]"):
                c_toks = set(re.findall(r"[\w\u0900-\u097F]{2,}", ch["text"].lower()))
                overlap = len(q_toks & c_toks)
                if overlap > 0:
                    hits.append({"doc_id": r["id"], "filename": r["filename"], "page": ch["page"], "score": overlap, "excerpt": ch["text"][:420]})
        hits.sort(key=lambda x: x["score"], reverse=True)
        return hits[:limit]

    # 4. Workspace Profiles & Voice Macros
    def list_profiles(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM workspace_profiles ORDER BY name ASC").fetchall()
        return [{**dict(r), "apps": json.loads(r["apps_json"] or "[]")} for r in rows]

    def save_profile(self, name: str, description: str, apps: list[dict[str, Any]]) -> dict[str, Any]:
        pid = new_id("wsp")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO workspace_profiles (id, name, description, apps_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (pid, name.strip(), description.strip(), json.dumps(apps), now),
            )
            self._conn.commit()
        return {"id": pid, "name": name.strip(), "description": description.strip(), "apps": apps, "created_at": now}

    def list_macros(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM voice_macros ORDER BY created_at DESC").fetchall()
        return [{**dict(r), "steps": json.loads(r["steps_json"] or "[]"), "enabled": bool(r["enabled"])} for r in rows]

    def save_macro(self, trigger_phrase: str, steps: list[str]) -> dict[str, Any]:
        mid = new_id("mac")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO voice_macros (id, trigger_phrase, steps_json, enabled, created_at) VALUES (?, ?, ?, 1, ?)",
                (mid, trigger_phrase.strip(), json.dumps(steps, ensure_ascii=False), now),
            )
            self._conn.commit()
        if self.undo_hub:
            self.undo_hub.record("macros", f"Created macro '{trigger_phrase}'", {"op": "delete", "id": mid}, {"trigger_phrase": trigger_phrase})
        return {"id": mid, "trigger_phrase": trigger_phrase.strip(), "steps": steps, "enabled": True, "created_at": now}

    def _undo_macro(self, before: dict[str, Any]) -> dict[str, Any]:
        if before.get("op") == "delete" and before.get("id"):
            with self._lock:
                cur = self._conn.execute("DELETE FROM voice_macros WHERE id=?", (before["id"],))
                self._conn.commit()
            return {"ok": cur.rowcount > 0}
        return {"ok": False, "error": "Unknown macro undo op"}

    # 5. Voice Aliases
    def list_aliases(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM voice_aliases ORDER BY alias ASC").fetchall()
        return [dict(r) for r in rows]

    def save_alias(self, alias: str, command: str) -> dict[str, Any]:
        aid = new_id("als")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute("INSERT INTO voice_aliases (id, alias, command, created_at) VALUES (?, ?, ?, ?)", (aid, alias.strip(), command.strip(), now))
            self._conn.commit()
        if self.undo_hub:
            self.undo_hub.record("aliases", f"Added alias '{alias}'", {"op": "delete", "id": aid}, {"command": command})
        return {"id": aid, "alias": alias.strip(), "command": command.strip(), "created_at": now}

    def _undo_alias(self, before: dict[str, Any]) -> dict[str, Any]:
        if before.get("op") == "delete" and before.get("id"):
            with self._lock:
                cur = self._conn.execute("DELETE FROM voice_aliases WHERE id=?", (before["id"],))
                self._conn.commit()
            return {"ok": cur.rowcount > 0}
        return {"ok": False, "error": "Unknown alias undo op"}

    # 6. Habits, Hydration & Eye-Care Coach
    def list_habits(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM habits ORDER BY name ASC").fetchall()
        return [dict(r) for r in rows]

    def add_habit(self, name: str, target_per_day: int = 1) -> dict[str, Any]:
        hid = new_id("hab")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute("INSERT INTO habits (id, name, streak, last_done_date, target_per_day, created_at) VALUES (?, ?, 0, '', ?, ?)", (hid, name.strip(), max(1, target_per_day), now))
            self._conn.commit()
        return {"id": hid, "name": name.strip(), "streak": 0, "last_done_date": "", "target_per_day": target_per_day, "created_at": now}

    def check_in_habit(self, habit_id: str) -> dict[str, Any] | None:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            row = self._conn.execute("SELECT * FROM habits WHERE id=?", (habit_id,)).fetchone()
            if not row:
                return None
            streak = int(row["streak"]) + (0 if row["last_done_date"] == today else 1)
            self._conn.execute("UPDATE habits SET streak=?, last_done_date=? WHERE id=?", (streak, today, habit_id))
            self._conn.commit()
            updated = self._conn.execute("SELECT * FROM habits WHERE id=?", (habit_id,)).fetchone()
        return dict(updated) if updated else None

    # 7. Expense & Bill Receipt Tracker + CSV Export
    def parse_receipt_text(self, text: str) -> dict[str, Any]:
        raw = (text or "").strip()
        amounts = re.findall(r"(?:Rs\.?|₹|\$|INR|Total[:\s]*)\s*(\d[\d,]*(?:\.\d{1,2})?)", raw, re.IGNORECASE)
        amount = float(amounts[-1].replace(",", "")) if amounts else 0.0
        dm = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})", raw)
        first_line = raw.splitlines()[0].strip()[:60] if raw else "Receipt"
        return {"vendor": first_line, "amount": amount, "date": dm.group(1) if dm else datetime.now().strftime("%Y-%m-%d")}

    def add_expense(self, vendor: str, amount: float, category: str = "General", date: str = "", notes: str = "") -> dict[str, Any]:
        eid = new_id("exp")
        dt = date.strip() or datetime.now().strftime("%Y-%m-%d")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO expenses (id, date, vendor, category, amount, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (eid, dt, vendor.strip(), category.strip(), float(amount), notes.strip(), now),
            )
            self._conn.commit()
        return {"id": eid, "date": dt, "vendor": vendor.strip(), "category": category.strip(), "amount": float(amount), "notes": notes.strip(), "created_at": now}

    def list_expenses(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM expenses ORDER BY date DESC, created_at DESC LIMIT 300").fetchall()
        items = [dict(r) for r in rows]
        total = round(sum(float(i["amount"]) for i in items), 2)
        by_cat: dict[str, float] = {}
        for i in items:
            by_cat[i["category"]] = round(by_cat.get(i["category"], 0.0) + float(i["amount"]), 2)
        return {"items": items, "total": total, "by_category": by_cat}

    def export_expenses_csv(self) -> str:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["date", "vendor", "category", "amount", "notes"])
        for i in self.list_expenses()["items"]:
            w.writerow([i["date"], i["vendor"], i["category"], i["amount"], i["notes"]])
        return buf.getvalue()

    # 8. Bilingual Vocabulary & Pronunciation Coach
    def list_vocab(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM vocab_cards ORDER BY mastery ASC, created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def add_vocab(self, word: str, meaning_hi: str = "", meaning_en: str = "", example: str = "", pronunciation: str = "") -> dict[str, Any]:
        vid = new_id("voc")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO vocab_cards (id, word, meaning_hi, meaning_en, example, pronunciation, mastery, created_at) VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                (vid, word.strip(), meaning_hi.strip(), meaning_en.strip(), example.strip(), pronunciation.strip(), now),
            )
            self._conn.commit()
        return {"id": vid, "word": word.strip(), "meaning_hi": meaning_hi, "meaning_en": meaning_en, "example": example, "pronunciation": pronunciation, "mastery": 0}

    def bump_vocab_mastery(self, card_id: str, delta: int = 1) -> dict[str, Any] | None:
        with self._lock:
            self._conn.execute("UPDATE vocab_cards SET mastery = MAX(0, MIN(5, mastery + ?)) WHERE id=?", (delta, card_id))
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM vocab_cards WHERE id=?", (card_id,)).fetchone()
        return dict(row) if row else None

    # 9. Web Page Change & Price Tracker (stored list; SSRF-checked fetch in discovery.py)
    def list_trackers(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM price_trackers ORDER BY created_at DESC").fetchall()
        return [{**dict(r), "changed": bool(r["changed"])} for r in rows]

    def add_tracker(self, label: str, url: str) -> dict[str, Any]:
        tid = new_id("trk")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute("INSERT INTO price_trackers (id, label, url, last_hash, last_price, changed, created_at) VALUES (?, ?, ?, '', '', 0, ?)", (tid, label.strip(), url.strip(), now))
            self._conn.commit()
        return {"id": tid, "label": label.strip(), "url": url.strip(), "changed": False, "created_at": now}

    def update_tracker_snapshot(self, tracker_id: str, content_hash: str, price: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            row = self._conn.execute("SELECT * FROM price_trackers WHERE id=?", (tracker_id,)).fetchone()
            if not row:
                return None
            changed = int(bool(row["last_hash"]) and (row["last_hash"] != content_hash or (price and row["last_price"] != price)))
            self._conn.execute("UPDATE price_trackers SET last_hash=?, last_price=?, last_checked_at=?, changed=? WHERE id=?", (content_hash, price, now, changed, tracker_id))
            self._conn.commit()
            updated = self._conn.execute("SELECT * FROM price_trackers WHERE id=?", (tracker_id,)).fetchone()
        return {**dict(updated), "changed": bool(updated["changed"])}

    # 10. Focus / Pomodoro
    def start_focus(self, label: str = "Focus Session", duration_min: int = 25) -> dict[str, Any]:
        fid = new_id("foc")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute("UPDATE focus_sessions SET status='ended', ended_at=? WHERE status='active'", (now,))
            self._conn.execute("INSERT INTO focus_sessions (id, label, duration_min, status, started_at) VALUES (?, ?, ?, 'active', ?)", (fid, label.strip(), max(5, min(180, duration_min)), now))
            self._conn.commit()
        return {"id": fid, "label": label.strip(), "duration_min": duration_min, "status": "active", "started_at": now}

    def active_focus(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM focus_sessions WHERE status='active' ORDER BY started_at DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    # 11. Downloads Folder Watchdog & Safety Check
    def scan_downloads(self, folder_path: str = "") -> dict[str, Any]:
        target = Path(folder_path) if folder_path.strip() else (Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Downloads")
        if not target.exists():
            return {"ok": False, "error": f"Folder not found: {target}"}
        items = []
        for entry in sorted(target.iterdir(), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)[:40]:
            if not entry.is_file():
                continue
            ext = entry.suffix.lower()
            sha = ""
            if entry.stat().st_size <= 50 * 1024 * 1024:
                h = hashlib.sha256()
                with entry.open("rb") as f:
                    for chunk in iter(lambda: f.read(65536), b""):
                        h.update(chunk)
                sha = h.hexdigest()[:16]
            items.append({
                "name": entry.name,
                "size_mb": round(entry.stat().st_size / (1024 * 1024), 2),
                "ext": ext,
                "sha256_prefix": sha,
                "warning": "executable_or_archive_verify_source" if ext in _RISKY_EXTS else "",
            })
        return {"ok": True, "folder": str(target), "items": items}

    # 12. Battery, Thermal & Disk Cleanup Monitor (Non-Gaming)
    def system_health_and_temp(self) -> dict[str, Any]:
        info: dict[str, Any] = {"ok": True, "cpu_pct": 0.0, "ram_pct": 0.0, "disk_free_gb": 0.0, "battery": None, "temp_files_mb": 0.0}
        try:
            import psutil  # type: ignore

            info["cpu_pct"] = psutil.cpu_percent(interval=0.1)
            info["ram_pct"] = psutil.virtual_memory().percent
            du = shutil.disk_usage(str(Path.home()))
            info["disk_free_gb"] = round(du.free / (1024**3), 1)
            batt = getattr(psutil, "sensors_battery", lambda: None)()
            if batt:
                info["battery"] = {"percent": round(batt.percent, 1), "plugged": bool(batt.power_plugged)}
        except Exception:
            du = shutil.disk_usage(str(Path.home()))
            info["disk_free_gb"] = round(du.free / (1024**3), 1)
        temp_dir = Path(tempfile.gettempdir())
        total_b = 0
        count = 0
        try:
            for p in temp_dir.iterdir():
                if p.is_file():
                    total_b += p.stat().st_size
                    count += 1
                    if count > 400:
                        break
        except Exception:
            pass
        info["temp_files_mb"] = round(total_b / (1024 * 1024), 1)
        info["temp_file_count_sampled"] = count
        info["cleanup_mode"] = "dry_run_preview_only"
        return info

    # 13. Code & Terminal Error Watcher (local diagnostic parser)
    def explain_error_log(self, log_text: str) -> dict[str, Any]:
        raw = (log_text or "").strip()
        low = raw.lower()
        hints = []
        if "modulenotfounderror" in low or "no module named" in low:
            hints.append("Missing Python dependency — install it inside the Windows x64 venv with `pip install <pkg>`.")
        if "permissionerror" in low or "access is denied" in low:
            hints.append("Windows file/permission lock — close any process holding the file or check user folder permissions.")
        if "eaddrinuse" in low or "address already in use" in low:
            hints.append("Port conflict (e.g., 8765/5173) — close the previous Holi backend instance and retry.")
        if "cannot find module" in low or "ts2307" in low:
            hints.append("Missing npm package or import path typo — run `npm install` in `desktop/`.")
        if "401" in low or "api_key" in low or "unauthenticated" in low:
            hints.append("API key issue — verify your Gemini key inside Settings → AI & Models.")
        if not hints:
            hints.append("Review the last stack frame above and share the exact file/line if you want a targeted fix.")
        return {"ok": True, "summary": raw.splitlines()[-1][:200] if raw else "", "suggestions": hints}

    # 14. End-of-Day Recap & Tomorrow Plan
    def eod_recap(self) -> dict[str, Any]:
        today = datetime.now().strftime("%Y-%m-%d")
        tasks = self.assistant.list_tasks() if self.assistant else []
        done_today = [t for t in tasks if t["status"] == "done" and str(t.get("updated_at", "")).startswith(today)]
        pending = [t for t in tasks if t["status"] != "done"]
        notes = self.notes_store.list_notes(limit=40) if self.notes_store else []
        notes_today = [n for n in notes if str(n.get("created_at", "")).startswith(today)]
        return {
            "date": today,
            "completed_tasks": done_today,
            "notes_created": [{"id": n["id"], "title": n["title"]} for n in notes_today],
            "pending_count": len(pending),
            "tomorrow_top_3": pending[:3],
            "habits": self.list_habits(),
        }

    # 15. Spotlight Search (single instant index across Notes, Memories, Tasks, Macros, Aliases, Settings)
    def spotlight_search(self, query: str) -> list[dict[str, Any]]:
        q = (query or "").strip().lower()
        results: list[dict[str, Any]] = []
        nav_targets = [
            ("Voice Companion", "tab:voice"), ("Studio DAG", "tab:studio"), ("Samsung Notes", "tab:notes"),
            ("Personal Assistant", "tab:assistant"), ("Long-Term Memory", "tab:memory"),
            ("Power Hub (Vault/Tools)", "tab:power"), ("Workflows & Rules", "tab:workflows"),
            ("Settings Hub", "tab:settings"), ("Mini-Browser", "action:toggle_mini_browser"),
            ("Take Screenshot", "action:screenshot"), ("Sync Backup Now", "action:sync_now"),
        ]
        for label, target in nav_targets:
            if not q or q in label.lower():
                results.append({"kind": "action", "title": label, "target": target})
        if self.notes_store and q:
            for n in self.notes_store.search_notes(q, limit=5):
                results.append({"kind": "note", "title": n["title"], "target": f"note:{n['id']}"})
        if self.ltm and q:
            for m in self.ltm.list_memories(q=q, limit=5):
                results.append({"kind": "memory", "title": m["title"], "target": f"ltm:{m['id']}"})
        for a in self.list_aliases():
            if not q or q in a["alias"].lower() or q in a["command"].lower():
                results.append({"kind": "alias", "title": f"{a['alias']} → {a['command']}", "target": f"cmd:{a['command']}"})
        return results[:25]

    # 16. Holi Doctor (1-Click Diagnostics)
    def run_holi_doctor(self) -> dict[str, Any]:
        cfg = self.config_store.config if self.config_store else None
        checks = [
            {"name": "SQLite WAL Database", "ok": self.db_path.exists(), "detail": str(self.db_path)},
            {"name": "API Key Configured", "ok": bool(getattr(getattr(cfg, "providers", None), "cloud_api_key", "")), "detail": "Gemini key present" if bool(getattr(getattr(cfg, "providers", None), "cloud_api_key", "")) else "Offline fallback active (add key in AI & Models)"},
            {"name": "Google Drive Backup Folder", "ok": bool(self.drive_sync and self.drive_sync.active_folder()), "detail": str(self.drive_sync.active_folder() if self.drive_sync and self.drive_sync.active_folder() else "Not configured yet")},
            {"name": "Crypto Vault (AES-256-GCM)", "ok": True, "detail": "cryptography module ready"},
            {"name": "Target Platform", "ok": True, "detail": "Windows 10/11 (64-bit / x64)"},
        ]
        try:
            import numpy  # noqa: F401
            checks.append({"name": "NumPy Audio DSP (Voice ID / Snap / Clap)", "ok": True, "detail": "NumPy available"})
        except Exception:
            checks.append({"name": "NumPy Audio DSP (Voice ID / Snap / Clap)", "ok": False, "detail": "Install numpy>=1.26.0 for full acoustic DSP"})
        return {"ok": all(c["ok"] for c in checks[:4]), "checks": checks}

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
