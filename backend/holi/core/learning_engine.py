"""Learning & Personalization Engine — declarative SQLite data ONLY (NEVER modifies application source code)."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from holi.core.models import new_id, utc_now_iso


class LearningEngine:
    """Tracks corrections, solution/mistake patterns, reusable skill reliability, and versioned user-approved rules."""

    def __init__(self, db_path: Path, undo_hub: Any = None) -> None:
        self.db_path = db_path
        self.undo_hub = undo_hub
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        if undo_hub is not None:
            undo_hub.register_handler("rules", self._undo_rule)

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS learned_signals (
                    id TEXT PRIMARY KEY,
                    signal_type TEXT NOT NULL,
                    context_key TEXT NOT NULL,
                    detail_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS solution_patterns (
                    id TEXT PRIMARY KEY,
                    problem_signature TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    tool TEXT NOT NULL DEFAULT '',
                    successes INTEGER NOT NULL DEFAULT 0,
                    failures INTEGER NOT NULL DEFAULT 0,
                    avg_latency_ms REAL NOT NULL DEFAULT 0.0,
                    last_seen_at TEXT NOT NULL,
                    UNIQUE(problem_signature, strategy, tool)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS learned_skills (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    workflow_id TEXT NOT NULL DEFAULT '',
                    runs INTEGER NOT NULL DEFAULT 0,
                    verified_passes INTEGER NOT NULL DEFAULT 0,
                    failures INTEGER NOT NULL DEFAULT 0,
                    reliability_score REAL NOT NULL DEFAULT 1.0,
                    avg_latency_ms REAL NOT NULL DEFAULT 0.0,
                    needs_review INTEGER NOT NULL DEFAULT 0,
                    last_verified_at TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS learned_rules (
                    id TEXT PRIMARY KEY,
                    rule_key TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    rule_text TEXT NOT NULL,
                    scope TEXT NOT NULL DEFAULT 'general',
                    status TEXT NOT NULL DEFAULT 'proposed',
                    evidence_count INTEGER NOT NULL DEFAULT 1,
                    approved_at TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def record_correction(self, context_key: str, detail: dict[str, Any]) -> dict[str, Any]:
        sid = new_id("sig")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO learned_signals (id, signal_type, context_key, detail_json, created_at) VALUES (?, 'user_correction', ?, ?, ?)",
                (sid, context_key, json.dumps(detail, ensure_ascii=False), now),
            )
            self._conn.commit()
        return {"id": sid, "context_key": context_key, "created_at": now}

    def record_outcome(self, problem_signature: str, strategy: str, tool: str, succeeded: bool, latency_ms: float = 0.0) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM solution_patterns WHERE problem_signature=? AND strategy=? AND tool=?",
                (problem_signature, strategy, tool),
            ).fetchone()
            if row:
                succ = int(row["successes"]) + (1 if succeeded else 0)
                fail = int(row["failures"]) + (0 if succeeded else 1)
                total = max(1, succ + fail)
                avg_lat = (float(row["avg_latency_ms"]) * (total - 1) + float(latency_ms)) / total
                self._conn.execute(
                    "UPDATE solution_patterns SET successes=?, failures=?, avg_latency_ms=?, last_seen_at=? WHERE id=?",
                    (succ, fail, round(avg_lat, 1), now, row["id"]),
                )
                pid = row["id"]
            else:
                pid = new_id("pat")
                succ = 1 if succeeded else 0
                fail = 0 if succeeded else 1
                self._conn.execute(
                    "INSERT INTO solution_patterns (id, problem_signature, strategy, tool, successes, failures, avg_latency_ms, last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (pid, problem_signature, strategy, tool, succ, fail, round(latency_ms, 1), now),
                )
            self._conn.commit()
        return {"id": pid, "successes": succ, "failures": fail}

    def best_strategy(self, problem_signature: str) -> dict[str, Any] | None:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM solution_patterns WHERE problem_signature=?", (problem_signature,)).fetchall()
        if not rows:
            return None
        scored = []
        for r in rows:
            total = int(r["successes"]) + int(r["failures"])
            rate = (int(r["successes"]) + 1) / (total + 2)
            scored.append((rate, -float(r["avg_latency_ms"]), dict(r)))
        scored.sort(reverse=True)
        return scored[0][2]

    def list_patterns(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM solution_patterns ORDER BY (successes + failures) DESC LIMIT 60").fetchall()
        return [dict(r) for r in rows]

    # Reusable Skills & Reliability Scoring
    def register_skill(self, name: str, workflow_id: str = "") -> dict[str, Any]:
        sid = new_id("skl")
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "INSERT INTO learned_skills (id, name, workflow_id, runs, verified_passes, failures, reliability_score, avg_latency_ms, needs_review, created_at) VALUES (?, ?, ?, 0, 0, 0, 1.0, 0.0, 0, ?)",
                (sid, name.strip(), workflow_id, now),
            )
            self._conn.commit()
        return {"id": sid, "name": name.strip(), "workflow_id": workflow_id, "reliability_score": 1.0, "needs_review": False}

    def evaluate_skill(self, skill_id: str, passed: bool, latency_ms: float = 0.0) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            row = self._conn.execute("SELECT * FROM learned_skills WHERE id=?", (skill_id,)).fetchone()
            if not row:
                return None
            runs = int(row["runs"]) + 1
            vp = int(row["verified_passes"]) + (1 if passed else 0)
            fails = int(row["failures"]) + (0 if passed else 1)
            score = round(vp / max(1, runs), 3)
            needs_review = int(runs >= 3 and score < 0.7)
            avg_lat = round((float(row["avg_latency_ms"]) * (runs - 1) + latency_ms) / runs, 1)
            self._conn.execute(
                "UPDATE learned_skills SET runs=?, verified_passes=?, failures=?, reliability_score=?, avg_latency_ms=?, needs_review=?, last_verified_at=? WHERE id=?",
                (runs, vp, fails, score, avg_lat, needs_review, now if passed else row["last_verified_at"], skill_id),
            )
            self._conn.commit()
            updated = self._conn.execute("SELECT * FROM learned_skills WHERE id=?", (skill_id,)).fetchone()
        return {**dict(updated), "needs_review": bool(updated["needs_review"])}

    def list_skills(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM learned_skills ORDER BY reliability_score ASC, runs DESC").fetchall()
        return [{**dict(r), "needs_review": bool(r["needs_review"])} for r in rows]

    # Versioned User-Approved Rules (declarative only)
    def propose_rule(self, rule_key: str, rule_text: str, scope: str = "general", evidence_count: int = 1) -> dict[str, Any]:
        with self._lock:
            mx = self._conn.execute("SELECT MAX(version) AS mv FROM learned_rules WHERE rule_key=?", (rule_key,)).fetchone()
            ver = int((mx["mv"] if mx and mx["mv"] else 0)) + 1
            rid = new_id("rul")
            now = utc_now_iso()
            self._conn.execute(
                "INSERT INTO learned_rules (id, rule_key, version, rule_text, scope, status, evidence_count, approved_at, created_at) VALUES (?, ?, ?, ?, ?, 'proposed', ?, NULL, ?)",
                (rid, rule_key.strip(), ver, rule_text.strip(), scope, evidence_count, now),
            )
            self._conn.commit()
        return {"id": rid, "rule_key": rule_key.strip(), "version": ver, "rule_text": rule_text.strip(), "scope": scope, "status": "proposed", "evidence_count": evidence_count, "created_at": now}

    def list_rules(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM learned_rules ORDER BY created_at DESC LIMIT 100").fetchall()
        return [dict(r) for r in rows]

    def set_rule_status(self, rule_id: str, action: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            row = self._conn.execute("SELECT * FROM learned_rules WHERE id=?", (rule_id,)).fetchone()
            if not row:
                return None
            before = dict(row)
            if action == "approve":
                self._conn.execute("UPDATE learned_rules SET status='superseded' WHERE rule_key=? AND status='approved' AND id!=?", (row["rule_key"], rule_id))
                self._conn.execute("UPDATE learned_rules SET status='approved', approved_at=? WHERE id=?", (now, rule_id))
            elif action == "disable":
                self._conn.execute("UPDATE learned_rules SET status='disabled' WHERE id=?", (rule_id,))
            elif action == "rollback":
                prev = self._conn.execute(
                    "SELECT * FROM learned_rules WHERE rule_key=? AND version < ? ORDER BY version DESC LIMIT 1",
                    (row["rule_key"], row["version"]),
                ).fetchone()
                self._conn.execute("UPDATE learned_rules SET status='superseded' WHERE id=?", (rule_id,))
                if prev:
                    self._conn.execute("UPDATE learned_rules SET status='approved', approved_at=? WHERE id=?", (now, prev["id"]))
            else:
                return None
            self._conn.commit()
            updated = self._conn.execute("SELECT * FROM learned_rules WHERE id=?", (rule_id,)).fetchone()
        if self.undo_hub is not None:
            self.undo_hub.record("rules", f"Rule '{before['rule_key']}' -> {action}", {"id": rule_id, "prev_status": before["status"]}, {"status": updated["status"]})
        return dict(updated) if updated else None

    def _undo_rule(self, before: dict[str, Any]) -> dict[str, Any]:
        rid = before.get("id")
        prev = before.get("prev_status", "proposed")
        if not rid:
            return {"ok": False, "error": "Missing rule id"}
        with self._lock:
            cur = self._conn.execute("UPDATE learned_rules SET status=? WHERE id=?", (prev, rid))
            self._conn.commit()
        return {"ok": cur.rowcount > 0, "id": rid, "status": prev}

    def suggestions(self) -> list[dict[str, Any]]:
        out = []
        for s in self.list_skills():
            if s["needs_review"]:
                out.append({"kind": "skill_review", "title": f"Review low-reliability skill: {s['name']}", "detail": f"Reliability {s['reliability_score']:.0%} across {s['runs']} runs."})
        for r in self.list_rules():
            if r["status"] == "proposed":
                out.append({"kind": "rule_proposal", "title": f"Approve learned rule: {r['rule_key']} v{r['version']}", "detail": r["rule_text"]})
        return out

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
