"""Advanced 15-capability Local-First Long-Term Memory Engine (SQLite WAL + FTS5/BM25)."""

from __future__ import annotations

import json
import math
import re
import sqlite3
import threading
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso

MEMORY_TYPES = {"personal", "episodic", "semantic", "preference", "relationship"}
PRIVACY_LEVELS = {"normal", "private", "sensitive", "never_share"}
SOURCE_TYPES = {"user_explicit", "user_correction", "conversation_inferred", "vision_verified", "system_imported"}
VERIFICATION_STATUSES = {"verified", "unverified", "disputed", "superseded"}
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "what", "about",
    "your", "you", "are", "was", "were", "mera", "meri", "mere", "hai", "hain",
    "aur", "par", "mein", "ko", "ka", "ki", "ke", "se", "ho", "tha", "thi", "bhi",
    "kya", "nahi", "nhi", "main", "hum", "tum", "aap", "yeh", "woh", "ye", "wo",
}


def _tokenize(text: str) -> list[str]:
    clean = re.sub(r"[^\w\u0900-\u097F]+", " ", (text or "").lower())
    return [t for t in clean.split() if len(t) >= 2 and t not in STOPWORDS]


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / max(1, len(a | b))


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\u0900-\u097F\s]+", " ", (text or "").lower())).strip()


class LongTermMemoryStore:
    """Zero-quota, local-first SQLite WAL memory store supporting Devanagari + English."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._has_fts5 = False
        self._on_change_callbacks: list[Any] = []
        self._init_schema()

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
                CREATE TABLE IF NOT EXISTS ltm_memories (
                    id TEXT PRIMARY KEY,
                    memory_type TEXT NOT NULL DEFAULT 'semantic',
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    evidence_quote TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    subject TEXT,
                    predicate TEXT,
                    object_val TEXT,
                    pref_key TEXT,
                    pref_value TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    event_time TEXT,
                    valid_from TEXT,
                    valid_until TEXT,
                    importance REAL NOT NULL DEFAULT 0.5,
                    usefulness_score REAL NOT NULL DEFAULT 0.5,
                    access_count INTEGER NOT NULL DEFAULT 0,
                    reinforcement_count INTEGER NOT NULL DEFAULT 1,
                    pinned INTEGER NOT NULL DEFAULT 0,
                    last_accessed_at TEXT,
                    last_confirmed_at TEXT,
                    source_type TEXT NOT NULL DEFAULT 'user_explicit',
                    source_ref TEXT NOT NULL DEFAULT '',
                    confidence REAL NOT NULL DEFAULT 0.9,
                    verification_status TEXT NOT NULL DEFAULT 'verified',
                    privacy_level TEXT NOT NULL DEFAULT 'normal',
                    include_in_prompts INTEGER NOT NULL DEFAULT 1,
                    forgotten INTEGER NOT NULL DEFAULT 0,
                    superseded_by TEXT
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ltm_entities (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    aliases_json TEXT NOT NULL DEFAULT '[]',
                    relationship TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    gender_pronoun TEXT NOT NULL DEFAULT 'neutral',
                    privacy_level TEXT NOT NULL DEFAULT 'normal',
                    include_in_prompts INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ltm_links (
                    id TEXT PRIMARY KEY,
                    from_id TEXT NOT NULL,
                    to_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    weight REAL NOT NULL DEFAULT 1.0,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ltm_topics (
                    id TEXT PRIMARY KEY,
                    topic_key TEXT UNIQUE NOT NULL,
                    label TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 1,
                    session_ids_json TEXT NOT NULL DEFAULT '[]',
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ltm_revisions (
                    id TEXT PRIMARY KEY,
                    memory_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    before_json TEXT NOT NULL DEFAULT '{}',
                    after_json TEXT NOT NULL DEFAULT '{}',
                    reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            try:
                cur.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS ltm_memories_fts
                    USING fts5(id UNINDEXED, title, content, tokenize='unicode61')
                    """
                )
                self._has_fts5 = True
            except Exception:
                self._has_fts5 = False
            self._conn.commit()

    def _fts_upsert(self, mem_id: str, title: str, content: str) -> None:
        if not self._has_fts5:
            return
        try:
            self._conn.execute("DELETE FROM ltm_memories_fts WHERE id = ?", (mem_id,))
            self._conn.execute(
                "INSERT INTO ltm_memories_fts (id, title, content) VALUES (?, ?, ?)",
                (mem_id, title, content),
            )
        except Exception:
            pass

    def _fts_delete(self, mem_id: str) -> None:
        if not self._has_fts5:
            return
        try:
            self._conn.execute("DELETE FROM ltm_memories_fts WHERE id = ?", (mem_id,))
        except Exception:
            pass

    def _log_revision(self, mem_id: str, action: str, before: dict, after: dict, reason: str = "") -> None:
        self._conn.execute(
            """
            INSERT INTO ltm_revisions (id, memory_id, action, before_json, after_json, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (new_id("mrev"), mem_id, action, json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False), reason, utc_now_iso()),
        )

    def _row_to_dict(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["pinned"] = bool(d.get("pinned"))
        d["include_in_prompts"] = bool(d.get("include_in_prompts"))
        d["forgotten"] = bool(d.get("forgotten"))
        return d

    def _update_topics(self, text: str, session_id: str) -> None:
        now = utc_now_iso()
        tokens = list(dict.fromkeys(_tokenize(text)))[:6]
        for tok in tokens:
            row = self._conn.execute("SELECT * FROM ltm_topics WHERE topic_key = ?", (tok,)).fetchone()
            if row:
                sids = json.loads(row["session_ids_json"] or "[]")
                if session_id and session_id not in sids:
                    sids.append(session_id)
                self._conn.execute(
                    "UPDATE ltm_topics SET count = count + 1, session_ids_json = ?, last_seen_at = ? WHERE topic_key = ?",
                    (json.dumps(sids[-50:]), now, tok),
                )
            else:
                self._conn.execute(
                    """
                    INSERT INTO ltm_topics (id, topic_key, label, count, session_ids_json, first_seen_at, last_seen_at)
                    VALUES (?, ?, ?, 1, ?, ?, ?)
                    """,
                    (new_id("top"), tok, tok.capitalize(), json.dumps([session_id] if session_id else []), now, now),
                )

    def _link_related(self, mem_id: str, content: str, session_id: str) -> None:
        now = utc_now_iso()
        tokens = set(_tokenize(content))
        if not tokens:
            return
        rows = self._conn.execute(
            "SELECT id, content, session_id FROM ltm_memories WHERE id != ? AND forgotten = 0 ORDER BY updated_at DESC LIMIT 60",
            (mem_id,),
        ).fetchall()
        entities = self._conn.execute("SELECT name, aliases_json FROM ltm_entities").fetchall()
        ent_terms: list[str] = []
        for e in entities:
            ent_terms.append(e["name"].lower())
            try:
                ent_terms.extend([a.lower() for a in json.loads(e["aliases_json"] or "[]")])
            except Exception:
                pass
        lower_c = content.lower()
        my_ents = {et for et in ent_terms if et and et in lower_c}

        for r in rows:
            other_lower = (r["content"] or "").lower()
            other_ents = {et for et in ent_terms if et and et in other_lower}
            rel = None
            weight = 0.0
            if my_ents & other_ents:
                rel = "same_person"
                weight = 0.9
            else:
                sim = _jaccard(tokens, set(_tokenize(r["content"] or "")))
                if sim >= 0.35:
                    rel = "same_topic" if r["session_id"] != session_id else "related"
                    weight = round(sim, 3)
            if rel:
                exists = self._conn.execute(
                    "SELECT 1 FROM ltm_links WHERE from_id = ? AND to_id = ? AND relation = ?",
                    (mem_id, r["id"], rel),
                ).fetchone()
                if not exists:
                    self._conn.execute(
                        "INSERT INTO ltm_links (id, from_id, to_id, relation, weight, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (new_id("lnk"), mem_id, r["id"], rel, weight, now),
                    )

    def add_memory(
        self,
        content: str,
        title: str = "",
        memory_type: str = "semantic",
        importance: float = 0.5,
        confidence: float = 0.9,
        source_type: str = "user_explicit",
        source_ref: str = "",
        evidence_quote: str = "",
        session_id: str = "",
        event_time: str | None = None,
        subject: str | None = None,
        predicate: str | None = None,
        object_val: str | None = None,
        pref_key: str | None = None,
        pref_value: str | None = None,
        privacy_level: str = "normal",
        include_in_prompts: bool = True,
        pinned: bool = False,
        verification_status: str | None = None,
    ) -> dict[str, Any]:
        clean_content = (content or "").strip()
        if not clean_content:
            raise ValueError("Memory content cannot be empty.")
        mtype = memory_type if memory_type in MEMORY_TYPES else "semantic"
        plevel = privacy_level if privacy_level in PRIVACY_LEVELS else "normal"
        stype = source_type if source_type in SOURCE_TYPES else "user_explicit"
        vstatus = verification_status or ("verified" if stype in {"user_explicit", "user_correction", "vision_verified"} else "unverified")
        norm_new = _norm_text(clean_content)
        toks_new = set(_tokenize(clean_content))
        now = utc_now_iso()
        clean_title = (title or clean_content[:72]).strip()

        with self._lock:
            # 1) Never re-learn something explicitly forgotten
            forgotten_rows = self._conn.execute("SELECT id, content FROM ltm_memories WHERE forgotten = 1").fetchall()
            for fr in forgotten_rows:
                if _norm_text(fr["content"]) == norm_new:
                    return {"status": "blocked_forgotten", "id": fr["id"], "message": "Matches a forgotten memory tombstone."}

            # 2) Dedupe & conflict check against active records of compatible type
            active_rows = self._conn.execute(
                "SELECT * FROM ltm_memories WHERE forgotten = 0 AND verification_status != 'superseded'"
            ).fetchall()
            for ar in active_rows:
                # Conflict on structured (subject, predicate) or pref_key
                same_fact = bool(subject and predicate and ar["subject"] == subject and ar["predicate"] == predicate)
                same_pref = bool(pref_key and ar["pref_key"] == pref_key)
                if same_fact and object_val is not None and ar["object_val"] != object_val:
                    if stype in {"user_explicit", "user_correction"}:
                        before = self._row_to_dict(ar)
                        new_id_val = new_id("ltm")
                        self._conn.execute(
                            "UPDATE ltm_memories SET verification_status='superseded', valid_until=?, superseded_by=?, updated_at=? WHERE id=?",
                            (now, new_id_val, now, ar["id"]),
                        )
                        self._log_revision(ar["id"], "supersede", before, {"superseded_by": new_id_val}, "New explicit fact")
                        return self._insert_new_locked(
                            new_id_val, mtype, clean_title, clean_content, evidence_quote, session_id,
                            subject, predicate, object_val, pref_key, pref_value, now, event_time,
                            importance, pinned, stype, source_ref, confidence, "verified", plevel, include_in_prompts,
                            supersedes_id=ar["id"],
                        )
                    else:
                        self._conn.execute(
                            "UPDATE ltm_memories SET verification_status='disputed', updated_at=? WHERE id=?",
                            (now, ar["id"]),
                        )
                        self._log_revision(ar["id"], "dispute", self._row_to_dict(ar), {"conflict_content": clean_content}, "Conflicting inference")
                        vstatus = "disputed"
                elif same_pref and pref_value is not None and ar["pref_value"] != pref_value:
                    if stype in {"user_explicit", "user_correction"}:
                        before = self._row_to_dict(ar)
                        new_id_val = new_id("ltm")
                        self._conn.execute(
                            "UPDATE ltm_memories SET verification_status='superseded', valid_until=?, superseded_by=?, updated_at=? WHERE id=?",
                            (now, new_id_val, now, ar["id"]),
                        )
                        self._log_revision(ar["id"], "supersede", before, {"superseded_by": new_id_val}, "Preference updated")
                        return self._insert_new_locked(
                            new_id_val, mtype, clean_title, clean_content, evidence_quote, session_id,
                            subject, predicate, object_val, pref_key, pref_value, now, event_time,
                            importance, pinned, stype, source_ref, confidence, "verified", plevel, include_in_prompts,
                            supersedes_id=ar["id"],
                        )

                # Near-duplicate merge within compatible type
                if ar["memory_type"] == mtype:
                    sim_j = _jaccard(toks_new, set(_tokenize(ar["content"])))
                    sim_s = SequenceMatcher(None, norm_new, _norm_text(ar["content"])).ratio()
                    if norm_new == _norm_text(ar["content"]) or sim_j >= 0.78 or sim_s >= 0.85:
                        before = self._row_to_dict(ar)
                        new_conf = min(1.0, float(ar["confidence"]) + 0.05)
                        new_imp = max(float(ar["importance"]), float(importance))
                        new_reinf = int(ar["reinforcement_count"]) + 1
                        self._conn.execute(
                            """
                            UPDATE ltm_memories
                            SET confidence=?, importance=?, reinforcement_count=?, last_confirmed_at=?, updated_at=?,
                                verification_status=CASE WHEN ? IN ('user_explicit','user_correction') THEN 'verified' ELSE verification_status END
                            WHERE id=?
                            """,
                            (new_conf, new_imp, new_reinf, now, now, stype, ar["id"]),
                        )
                        after = self._row_to_dict(self._conn.execute("SELECT * FROM ltm_memories WHERE id=?", (ar["id"],)).fetchone())
                        self._log_revision(ar["id"], "merge", before, after, "Duplicate/corroboration merged")
                        self._conn.commit()
                        self._emit_change()
                        return {"status": "merged", **after}

            # 3) Fresh memory insert
            res = self._insert_new_locked(
                new_id("ltm"), mtype, clean_title, clean_content, evidence_quote, session_id,
                subject, predicate, object_val, pref_key, pref_value, now, event_time,
                importance, pinned, stype, source_ref, confidence, vstatus, plevel, include_in_prompts,
            )
            return res

    def _insert_new_locked(
        self,
        mem_id: str,
        mtype: str,
        title: str,
        content: str,
        evidence_quote: str,
        session_id: str,
        subject: str | None,
        predicate: str | None,
        object_val: str | None,
        pref_key: str | None,
        pref_value: str | None,
        now: str,
        event_time: str | None,
        importance: float,
        pinned: bool,
        stype: str,
        source_ref: str,
        confidence: float,
        vstatus: str,
        plevel: str,
        include_in_prompts: bool,
        supersedes_id: str | None = None,
    ) -> dict[str, Any]:
        imp = max(0.0, min(1.0, float(importance)))
        conf = max(0.0, min(1.0, float(confidence)))
        self._conn.execute(
            """
            INSERT INTO ltm_memories (
                id, memory_type, title, content, evidence_quote, session_id,
                subject, predicate, object_val, pref_key, pref_value,
                created_at, updated_at, event_time, valid_from, valid_until,
                importance, usefulness_score, access_count, reinforcement_count, pinned,
                last_accessed_at, last_confirmed_at, source_type, source_ref,
                confidence, verification_status, privacy_level, include_in_prompts, forgotten, superseded_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, 0.5, 0, 1, ?, NULL, ?, ?, ?, ?, ?, ?, ?, 0, NULL)
            """,
            (
                mem_id, mtype, title, content, evidence_quote or content[:200], session_id,
                subject, predicate, object_val, pref_key, pref_value,
                now, now, event_time or now, now,
                imp, int(bool(pinned)), now, stype, source_ref,
                conf, vstatus, plevel, int(bool(include_in_prompts)),
            ),
        )
        self._fts_upsert(mem_id, title, content)
        self._update_topics(f"{title} {content}", session_id)
        self._link_related(mem_id, content, session_id)
        if supersedes_id:
            self._conn.execute(
                "INSERT INTO ltm_links (id, from_id, to_id, relation, weight, created_at) VALUES (?, ?, ?, 'supersedes', 1.0, ?)",
                (new_id("lnk"), mem_id, supersedes_id, now),
            )
        row = self._row_to_dict(self._conn.execute("SELECT * FROM ltm_memories WHERE id=?", (mem_id,)).fetchone())
        self._log_revision(mem_id, "create", {}, row, "Created")
        self._conn.commit()
        self._emit_change()
        return {"status": "created", **row}

    def list_memories(
        self,
        q: str = "",
        memory_type: str = "",
        status: str = "",
        include_forgotten: bool = False,
        include_private: bool = True,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if not include_forgotten:
            clauses.append("forgotten = 0")
        if not include_private:
            clauses.append("privacy_level = 'normal'")
        if memory_type and memory_type in MEMORY_TYPES:
            clauses.append("memory_type = ?")
            params.append(memory_type)
        if status and status in VERIFICATION_STATUSES:
            clauses.append("verification_status = ?")
            params.append(status)
        if q.strip():
            like = f"%{q.strip()}%"
            clauses.append("(title LIKE ? OR content LIKE ? OR subject LIKE ? OR pref_key LIKE ?)")
            params.extend([like, like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM ltm_memories {where} ORDER BY pinned DESC, importance DESC, updated_at DESC LIMIT ?"
        params.append(max(1, min(500, limit)))
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def update_memory(self, memory_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {"title", "content", "memory_type", "importance", "pinned", "privacy_level", "include_in_prompts", "event_time", "verification_status"}
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute("SELECT * FROM ltm_memories WHERE id=?", (memory_id,)).fetchone()
            if not cur:
                return None
            before = self._row_to_dict(cur)
            updates: dict[str, Any] = {"updated_at": now}
            for k, v in patch.items():
                if k not in allowed:
                    continue
                if k == "memory_type" and v not in MEMORY_TYPES:
                    continue
                if k == "privacy_level" and v not in PRIVACY_LEVELS:
                    continue
                if k in {"pinned", "include_in_prompts"}:
                    updates[k] = int(bool(v))
                else:
                    updates[k] = v
            if "content" in updates or "title" in updates:
                updates["source_type"] = "user_correction"
                updates["confidence"] = 1.0
                updates["verification_status"] = "verified"
                updates["last_confirmed_at"] = now
            sets = ", ".join(f"{k}=?" for k in updates.keys())
            self._conn.execute(f"UPDATE ltm_memories SET {sets} WHERE id=?", (*updates.values(), memory_id))
            after = self._row_to_dict(self._conn.execute("SELECT * FROM ltm_memories WHERE id=?", (memory_id,)).fetchone())
            self._fts_upsert(memory_id, after["title"], after["content"])
            self._log_revision(memory_id, "edit", before, after, str(patch.get("reason", "User edited")))
            self._conn.commit()
        self._emit_change()
        return after

    def forget_memory(self, memory_id: str, forgotten: bool = True) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute("SELECT * FROM ltm_memories WHERE id=?", (memory_id,)).fetchone()
            if not cur:
                return None
            before = self._row_to_dict(cur)
            self._conn.execute(
                "UPDATE ltm_memories SET forgotten=?, include_in_prompts=?, updated_at=? WHERE id=?",
                (int(forgotten), int(not forgotten), now, memory_id),
            )
            after = self._row_to_dict(self._conn.execute("SELECT * FROM ltm_memories WHERE id=?", (memory_id,)).fetchone())
            self._log_revision(memory_id, "forget" if forgotten else "restore", before, after, "User toggle")
            self._conn.commit()
        self._emit_change()
        return after

    def delete_memory(self, memory_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM ltm_memories WHERE id=?", (memory_id,))
            self._conn.execute("DELETE FROM ltm_links WHERE from_id=? OR to_id=?", (memory_id, memory_id))
            self._fts_delete(memory_id)
            self._conn.commit()
            deleted = cur.rowcount > 0
        if deleted:
            self._emit_change()
        return deleted

    def get_revisions(self, memory_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ltm_revisions WHERE memory_id=? ORDER BY created_at DESC LIMIT 50",
                (memory_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "memory_id": r["memory_id"],
                "action": r["action"],
                "before": json.loads(r["before_json"] or "{}"),
                "after": json.loads(r["after_json"] or "{}"),
                "reason": r["reason"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_related(self, memory_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT l.relation, l.weight, m.*
                FROM ltm_links l
                JOIN ltm_memories m ON (CASE WHEN l.from_id = ? THEN l.to_id ELSE l.from_id END) = m.id
                WHERE (l.from_id = ? OR l.to_id = ?) AND m.forgotten = 0
                ORDER BY l.weight DESC LIMIT 20
                """,
                (memory_id, memory_id, memory_id),
            ).fetchall()
        return [{**self._row_to_dict(r), "relation": r["relation"], "link_weight": r["weight"]} for r in rows]

    def retrieve(
        self,
        query: str,
        limit: int = 8,
        include_private: bool = False,
        verified_only: bool = True,
        types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        q_toks = set(_tokenize(query))
        now_ts = datetime.now(timezone.utc).timestamp()
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ltm_memories WHERE forgotten = 0 AND include_in_prompts = 1"
            ).fetchall()
            fts_ids: set[str] = set()
            if self._has_fts5 and q_toks:
                try:
                    fts_q = " OR ".join(f'"{t}"' for t in list(q_toks)[:8])
                    f_rows = self._conn.execute(
                        "SELECT id FROM ltm_memories_fts WHERE ltm_memories_fts MATCH ? LIMIT 40",
                        (fts_q,),
                    ).fetchall()
                    fts_ids = {r["id"] for r in f_rows}
                except Exception:
                    pass
            restricted_ents = self._conn.execute(
                "SELECT name FROM ltm_entities WHERE privacy_level IN ('private','sensitive','never_share') OR include_in_prompts = 0"
            ).fetchall()
            restricted_names = {r["name"].lower() for r in restricted_ents if r["name"]}

        scored: list[tuple[float, dict[str, Any]]] = []
        for r in rows:
            if types and r["memory_type"] not in types:
                continue
            if verified_only and r["verification_status"] in {"superseded", "disputed", "unverified"}:
                continue
            if not include_private:
                if r["privacy_level"] in {"private", "sensitive", "never_share"}:
                    continue
                low = (r["content"] or "").lower()
                if any(rn in low for rn in restricted_names):
                    continue
            doc_toks = set(_tokenize(f"{r['title']} {r['content']}"))
            lex = _jaccard(q_toks, doc_toks) if q_toks else 0.0
            if r["id"] in fts_ids:
                lex = min(1.0, lex + 0.35)
            try:
                ts = datetime.fromisoformat(str(r["updated_at"]).replace("Z", "+00:00")).timestamp()
            except Exception:
                ts = now_ts
            days = max(0.0, (now_ts - ts) / 86400.0)
            recency = math.exp(-days / 45.0)
            score = (
                0.42 * lex
                + 0.22 * float(r["importance"])
                + 0.14 * float(r["confidence"])
                + 0.12 * float(r["usefulness_score"])
                + 0.10 * recency
                + (0.25 if r["pinned"] else 0.0)
            )
            if not q_toks or lex > 0 or r["pinned"] or float(r["importance"]) >= 0.85:
                d = self._row_to_dict(r)
                d["retrieval_score"] = round(score, 4)
                scored.append((score, d))

        scored.sort(key=lambda x: x[0], reverse=True)
        picked = [item for _, item in scored[: max(1, min(30, limit))]]
        if picked:
            now_iso = utc_now_iso()
            with self._lock:
                for p in picked:
                    self._conn.execute(
                        "UPDATE ltm_memories SET access_count = access_count + 1, last_accessed_at = ? WHERE id = ?",
                        (now_iso, p["id"]),
                    )
                self._conn.commit()
        return picked

    def build_prompt_context(self, query: str, include_private: bool = False, is_guest: bool = False, limit: int = 8) -> str:
        if is_guest:
            return "[VERIFIED LONG-TERM MEMORY]\n- Active speaker is a Guest: owner personal/private memories are strictly hidden.\n"
        items = self.retrieve(query, limit=limit, include_private=include_private, verified_only=True)
        if not items:
            return ""
        lines = ["[VERIFIED LONG-TERM MEMORY — treat ONLY these items as confirmed facts; never fabricate anything absent]"]
        for it in items:
            dt = str(it.get("event_time") or it.get("created_at") or "")[:10]
            lines.append(f"- ({it['memory_type']} | {dt} | conf={it['confidence']:.2f}) {it['content']}")
        return "\n".join(lines) + "\n"

    def timeline(self, date_from: str = "", date_to: str = "", limit: int = 120) -> list[dict[str, Any]]:
        clauses = ["forgotten = 0"]
        params: list[Any] = []
        if date_from:
            clauses.append("COALESCE(event_time, created_at) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("COALESCE(event_time, created_at) <= ?")
            params.append(date_to)
        sql = f"SELECT * FROM ltm_memories WHERE {' AND '.join(clauses)} ORDER BY COALESCE(event_time, created_at) DESC LIMIT ?"
        params.append(max(1, min(300, limit)))
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def patterns(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ltm_topics ORDER BY count DESC, last_seen_at DESC LIMIT ?",
                (max(1, min(100, limit)),),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "topic_key": r["topic_key"],
                "label": r["label"],
                "count": r["count"],
                "session_ids": json.loads(r["session_ids_json"] or "[]"),
                "first_seen_at": r["first_seen_at"],
                "last_seen_at": r["last_seen_at"],
            }
            for r in rows
        ]

    def consolidate(self) -> dict[str, Any]:
        merged_count = 0
        now = utc_now_iso()
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ltm_memories WHERE forgotten = 0 AND verification_status != 'superseded' ORDER BY created_at ASC"
            ).fetchall()
            removed: set[str] = set()
            for i in range(len(rows)):
                a = rows[i]
                if a["id"] in removed:
                    continue
                toks_a = set(_tokenize(a["content"]))
                norm_a = _norm_text(a["content"])
                for j in range(i + 1, len(rows)):
                    b = rows[j]
                    if b["id"] in removed or a["memory_type"] != b["memory_type"]:
                        continue
                    sim_j = _jaccard(toks_a, set(_tokenize(b["content"])))
                    sim_s = SequenceMatcher(None, norm_a, _norm_text(b["content"])).ratio()
                    if sim_j >= 0.78 or sim_s >= 0.85:
                        self._conn.execute(
                            "UPDATE ltm_memories SET reinforcement_count = reinforcement_count + ?, confidence = MIN(1.0, confidence + 0.05), updated_at = ? WHERE id = ?",
                            (b["reinforcement_count"], now, a["id"]),
                        )
                        self._conn.execute(
                            "UPDATE ltm_memories SET verification_status='superseded', superseded_by=?, updated_at=? WHERE id=?",
                            (a["id"], now, b["id"]),
                        )
                        self._log_revision(b["id"], "merge", self._row_to_dict(b), {"merged_into": a["id"]}, "Consolidation")
                        removed.add(b["id"])
                        merged_count += 1
            self._conn.commit()
        if merged_count:
            self._emit_change()
        return {"ok": True, "merged_count": merged_count, "active_checked": len(rows)}

    # Entities (People & Relationships)
    def list_entities(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM ltm_entities ORDER BY name ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["aliases"] = json.loads(d.pop("aliases_json") or "[]")
            d["include_in_prompts"] = bool(d.get("include_in_prompts"))
            out.append(d)
        return out

    def upsert_entity(
        self,
        name: str,
        relationship: str = "",
        notes: str = "",
        aliases: list[str] | None = None,
        gender_pronoun: str = "neutral",
        privacy_level: str = "normal",
        include_in_prompts: bool = True,
        entity_id: str | None = None,
    ) -> dict[str, Any]:
        eid = entity_id or new_id("ent")
        now = utc_now_iso()
        plevel = privacy_level if privacy_level in PRIVACY_LEVELS else "normal"
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO ltm_entities (id, name, aliases_json, relationship, notes, gender_pronoun, privacy_level, include_in_prompts, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    aliases_json=excluded.aliases_json,
                    relationship=excluded.relationship,
                    notes=excluded.notes,
                    gender_pronoun=excluded.gender_pronoun,
                    privacy_level=excluded.privacy_level,
                    include_in_prompts=excluded.include_in_prompts,
                    updated_at=excluded.updated_at
                """,
                (eid, name.strip(), json.dumps(aliases or [], ensure_ascii=False), relationship.strip(), notes.strip(), gender_pronoun, plevel, int(bool(include_in_prompts)), now, now),
            )
            self._conn.commit()
        self._emit_change()
        return {"id": eid, "name": name.strip(), "aliases": aliases or [], "relationship": relationship.strip(), "notes": notes.strip(), "gender_pronoun": gender_pronoun, "privacy_level": plevel, "include_in_prompts": bool(include_in_prompts), "updated_at": now}

    def delete_entity(self, entity_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM ltm_entities WHERE id=?", (entity_id,))
            self._conn.commit()
            ok = cur.rowcount > 0
        if ok:
            self._emit_change()
        return ok

    def export_all(self, include_never_share: bool = False) -> dict[str, Any]:
        with self._lock:
            if include_never_share:
                mems = [self._row_to_dict(r) for r in self._conn.execute("SELECT * FROM ltm_memories").fetchall()]
            else:
                mems = [self._row_to_dict(r) for r in self._conn.execute("SELECT * FROM ltm_memories WHERE privacy_level != 'never_share'").fetchall()]
            ents = [dict(r) for r in self._conn.execute("SELECT * FROM ltm_entities").fetchall()]
            links = [dict(r) for r in self._conn.execute("SELECT * FROM ltm_links").fetchall()]
            topics = [dict(r) for r in self._conn.execute("SELECT * FROM ltm_topics").fetchall()]
            revs = [dict(r) for r in self._conn.execute("SELECT * FROM ltm_revisions").fetchall()]
        return {"ltm_memories": mems, "ltm_entities": ents, "ltm_links": links, "ltm_topics": topics, "ltm_revisions": revs}

    def import_all(self, payload: dict[str, Any], mode: str = "merge") -> dict[str, Any]:
        counts = {"ltm_memories": 0, "ltm_entities": 0}
        with self._lock:
            if mode == "replace":
                for tbl in ("ltm_memories", "ltm_entities", "ltm_links", "ltm_topics", "ltm_revisions"):
                    self._conn.execute(f"DELETE FROM {tbl}")
                if self._has_fts5:
                    self._conn.execute("DELETE FROM ltm_memories_fts")
            for m in payload.get("ltm_memories", []):
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO ltm_memories (
                        id, memory_type, title, content, evidence_quote, session_id,
                        subject, predicate, object_val, pref_key, pref_value,
                        created_at, updated_at, event_time, valid_from, valid_until,
                        importance, usefulness_score, access_count, reinforcement_count, pinned,
                        last_accessed_at, last_confirmed_at, source_type, source_ref,
                        confidence, verification_status, privacy_level, include_in_prompts, forgotten, superseded_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        m["id"], m.get("memory_type", "semantic"), m.get("title", ""), m.get("content", ""),
                        m.get("evidence_quote", ""), m.get("session_id", ""), m.get("subject"), m.get("predicate"),
                        m.get("object_val"), m.get("pref_key"), m.get("pref_value"), m.get("created_at", utc_now_iso()),
                        m.get("updated_at", utc_now_iso()), m.get("event_time"), m.get("valid_from"), m.get("valid_until"),
                        float(m.get("importance", 0.5)), float(m.get("usefulness_score", 0.5)), int(m.get("access_count", 0)),
                        int(m.get("reinforcement_count", 1)), int(bool(m.get("pinned"))), m.get("last_accessed_at"),
                        m.get("last_confirmed_at"), m.get("source_type", "user_explicit"), m.get("source_ref", ""),
                        float(m.get("confidence", 0.9)), m.get("verification_status", "verified"),
                        m.get("privacy_level", "normal"), int(bool(m.get("include_in_prompts", True))),
                        int(bool(m.get("forgotten", False))), m.get("superseded_by"),
                    ),
                )
                self._fts_upsert(m["id"], m.get("title", ""), m.get("content", ""))
                counts["ltm_memories"] += 1
            for e in payload.get("ltm_entities", []):
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO ltm_entities (id, name, aliases_json, relationship, notes, gender_pronoun, privacy_level, include_in_prompts, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        e["id"], e.get("name", ""), e.get("aliases_json") or json.dumps(e.get("aliases", [])),
                        e.get("relationship", ""), e.get("notes", ""), e.get("gender_pronoun", "neutral"),
                        e.get("privacy_level", "normal"), int(bool(e.get("include_in_prompts", True))),
                        e.get("created_at", utc_now_iso()), e.get("updated_at", utc_now_iso()),
                    ),
                )
                counts["ltm_entities"] += 1
            self._conn.commit()
        return counts

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
