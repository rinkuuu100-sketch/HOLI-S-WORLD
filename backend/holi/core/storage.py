"""SQLite WAL persistence store for runs, workflows, receipts, memory, and evals."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from holi.core.models import (
    ActionReceipt,
    CompiledWorkflow,
    EvalResult,
    MemoryEntry,
    ModalityLayer,
    RunState,
    WorkflowStep,
)


class HoliStorage:
    """Lightweight, zero-server SQLite WAL database (Windows x64 friendly)."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed_defaults()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    goal TEXT NOT NULL,
                    status TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    surface TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS receipts (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    sha256_hash TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    app_context TEXT NOT NULL,
                    keywords TEXT NOT NULL,
                    playbook TEXT NOT NULL,
                    success_count INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS eval_results (
                    id TEXT PRIMARY KEY,
                    suite_name TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pinned_notes (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    domain TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT 'web',
                    snippet TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS run_checkpoints (
                    run_id TEXT NOT NULL,
                    node_id TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (run_id, node_id)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_instructions (
                    key TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS known_speakers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    relationship TEXT NOT NULL DEFAULT '',
                    gender_hint TEXT NOT NULL DEFAULT 'auto',
                    voiceprint_json TEXT NOT NULL DEFAULT '[]',
                    custom_instructions TEXT NOT NULL DEFAULT '',
                    is_owner INTEGER NOT NULL DEFAULT 0,
                    privacy_tier TEXT NOT NULL DEFAULT 'guest',
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def _seed_defaults(self) -> None:
        """Populate starter Agent S playbooks and sample OpenAdapt workflow on first launch."""
        if not self.list_memories():
            starters = [
                MemoryEntry(
                    title="Windows Settings & Display Scaling",
                    app_context="windows_settings",
                    keywords="display resolution scaling settings windows",
                    playbook=(
                        "1. Open Windows Settings via Start or PowerShell `Start-Process ms-settings:display`.\n"
                        "2. Prefer UIA control-tree lookup over raw pixels for ComboBox/Slider elements.\n"
                        "3. Capture post-action screenshot and verify scale percentage text."
                    ),
                    success_count=7,
                ),
                MemoryEntry(
                    title="Fast Web Form Entry (DOM-Indexed)",
                    app_context="browser",
                    keywords="web form fill login browser playwright search",
                    playbook=(
                        "1. Route to Browser DOM indexer first (browser-use style) instead of pixel clicks.\n"
                        "2. Use resilient selector fallback: ARIA role -> label -> placeholder -> visual SoM.\n"
                        "3. Require human approval before final form submission."
                    ),
                    success_count=12,
                ),
                MemoryEntry(
                    title="System Health Report via PowerShell",
                    app_context="powershell",
                    keywords="cpu ram disk process battery health status system",
                    playbook=(
                        "1. Prefer read-only PowerShell (`CODE` layer) over opening Task Manager GUI.\n"
                        "2. Format output as JSON/table for exact verification.\n"
                        "3. Route locally with zero cloud image tokens required."
                    ),
                    success_count=15,
                ),
            ]
            for entry in starters:
                self.save_memory(entry)

        if not self.list_workflows():
            sample_wf = CompiledWorkflow(
                id="wf_starter_healthcheck",
                name="Windows System Health Snapshot",
                description="Deterministic zero-LLM workflow that collects CPU, RAM, and disk status with receipt verification.",
                surface="windows_desktop",
                parameters=["export_name"],
                steps=[
                    WorkflowStep(
                        step_index=0,
                        action_type="run_code",
                        modality=ModalityLayer.CODE,
                        target_label="PowerShell System Probe",
                        anchor_text="Get-ComputerInfo / Memory",
                        value_template="Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free,Used",
                        expected_readback="Name",
                        params={"shell": "powershell", "label": "Inspect Windows drives"},
                    ),
                    WorkflowStep(
                        step_index=1,
                        action_type="parse_screen",
                        modality=ModalityLayer.GUI_SOM,
                        target_label="Verify Desktop State",
                        anchor_text="Desktop",
                        expected_readback="elements",
                        params={"mode": "som"},
                    ),
                ],
                verified_runs=3,
            )
            self.save_workflow(sample_wf)

    # Runs
    def save_run(self, run: RunState) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO runs (id, goal, status, data_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    data_json=excluded.data_json,
                    updated_at=excluded.updated_at
                """,
                (run.id, run.goal, run.status.value, run.model_dump_json(), run.updated_at),
            )
            self._conn.commit()

    def get_run(self, run_id: str) -> RunState | None:
        with self._lock:
            row = self._conn.execute("SELECT data_json FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return None
        return RunState.model_validate_json(row["data_json"])

    def list_runs(self, limit: int = 30) -> list[RunState]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT data_json FROM runs ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [RunState.model_validate_json(r["data_json"]) for r in rows]

    # Workflows
    def save_workflow(self, wf: CompiledWorkflow) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO workflows (id, name, surface, data_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    surface=excluded.surface,
                    data_json=excluded.data_json
                """,
                (wf.id, wf.name, wf.surface, wf.model_dump_json(), wf.created_at),
            )
            self._conn.commit()

    def get_workflow(self, wf_id: str) -> CompiledWorkflow | None:
        with self._lock:
            row = self._conn.execute("SELECT data_json FROM workflows WHERE id = ?", (wf_id,)).fetchone()
        if not row:
            return None
        return CompiledWorkflow.model_validate_json(row["data_json"])

    def list_workflows(self) -> list[CompiledWorkflow]:
        with self._lock:
            rows = self._conn.execute("SELECT data_json FROM workflows ORDER BY created_at DESC").fetchall()
        return [CompiledWorkflow.model_validate_json(r["data_json"]) for r in rows]

    def delete_workflow(self, wf_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM workflows WHERE id = ?", (wf_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # Receipts
    def save_receipt(self, receipt: ActionReceipt) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO receipts (id, workflow_id, run_id, sha256_hash, data_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt.id,
                    receipt.workflow_id,
                    receipt.run_id,
                    receipt.sha256_hash,
                    receipt.model_dump_json(),
                    receipt.timestamp,
                ),
            )
            self._conn.commit()

    def list_receipts(self, workflow_id: str | None = None, limit: int = 100) -> list[ActionReceipt]:
        with self._lock:
            if workflow_id:
                rows = self._conn.execute(
                    "SELECT data_json FROM receipts WHERE workflow_id = ? ORDER BY created_at DESC LIMIT ?",
                    (workflow_id, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT data_json FROM receipts ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [ActionReceipt.model_validate_json(r["data_json"]) for r in rows]

    # Memory (Agent S Knowledge Base)
    def save_memory(self, mem: MemoryEntry) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO memories (id, title, app_context, keywords, playbook, success_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    keywords=excluded.keywords,
                    playbook=excluded.playbook,
                    success_count=excluded.success_count
                """,
                (
                    mem.id,
                    mem.title,
                    mem.app_context,
                    mem.keywords,
                    mem.playbook,
                    mem.success_count,
                    mem.created_at,
                ),
            )
            self._conn.commit()

    def list_memories(self, query: str = "") -> list[MemoryEntry]:
        with self._lock:
            if query.strip():
                like = f"%{query.strip()}%"
                rows = self._conn.execute(
                    """
                    SELECT * FROM memories
                    WHERE title LIKE ? OR keywords LIKE ? OR playbook LIKE ? OR app_context LIKE ?
                    ORDER BY success_count DESC, created_at DESC
                    """,
                    (like, like, like, like),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM memories ORDER BY success_count DESC, created_at DESC"
                ).fetchall()
        return [
            MemoryEntry(
                id=r["id"],
                title=r["title"],
                app_context=r["app_context"],
                keywords=r["keywords"],
                playbook=r["playbook"],
                success_count=r["success_count"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # Evals (OpenCUA AgentNetBench-style)
    def save_eval(self, result: EvalResult) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO eval_results (id, suite_name, data_json, created_at) VALUES (?, ?, ?, ?)",
                (result.id, result.suite_name, result.model_dump_json(), result.created_at),
            )
            self._conn.commit()

    def list_evals(self, limit: int = 20) -> list[EvalResult]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT data_json FROM eval_results ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [EvalResult.model_validate_json(r["data_json"]) for r in rows]

    # Pinned Notes (Discovery / Mini-Browser)
    def list_notes(self, category: str = "") -> list[dict]:
        with self._lock:
            if category.strip():
                rows = self._conn.execute(
                    "SELECT * FROM pinned_notes WHERE category = ? ORDER BY created_at DESC",
                    (category.strip(),),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM pinned_notes ORDER BY created_at DESC"
                ).fetchall()
        return [dict(r) for r in rows]

    def add_note(self, title: str, url: str, domain: str = "", category: str = "web", snippet: str = "") -> dict:
        from holi.core.models import new_id, utc_now_iso

        nid = new_id("pnote")
        now = utc_now_iso()
        clean_url = url.strip()
        with self._lock:
            existing = self._conn.execute("SELECT * FROM pinned_notes WHERE url = ?", (clean_url,)).fetchone()
            if existing:
                return dict(existing)
            self._conn.execute(
                """
                INSERT INTO pinned_notes (id, title, url, domain, category, snippet, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (nid, title.strip() or clean_url, clean_url, domain.strip(), category.strip() or "web", snippet.strip(), now),
            )
            self._conn.commit()
        return {
            "id": nid,
            "title": title.strip() or clean_url,
            "url": clean_url,
            "domain": domain.strip(),
            "category": category.strip() or "web",
            "snippet": snippet.strip(),
            "created_at": now,
        }

    def delete_note(self, note_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM pinned_notes WHERE id = ?", (note_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # Cross-Session Run Checkpoints (Autonomous Interruption Resume)
    def save_checkpoint(self, run_id: str, node_id: str, state: dict) -> None:
        from holi.core.models import utc_now_iso

        with self._lock:
            self._conn.execute(
                """
                INSERT INTO run_checkpoints (run_id, node_id, state_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(run_id, node_id) DO UPDATE SET
                    state_json=excluded.state_json,
                    updated_at=excluded.updated_at
                """,
                (run_id, node_id, json.dumps(state, ensure_ascii=False), utc_now_iso()),
            )
            self._conn.commit()

    def list_checkpoints(self, run_id: str) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM run_checkpoints WHERE run_id = ? ORDER BY updated_at ASC",
                (run_id,),
            ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            try:
                item["state"] = json.loads(item.pop("state_json"))
            except Exception:
                item["state"] = {}
            out.append(item)
        return out

    def list_interrupted_runs(self, limit: int = 30) -> list[RunState]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT data_json FROM runs WHERE status IN ('interrupted', 'running', 'paused') ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [RunState.model_validate_json(r["data_json"]) for r in rows]

    # User Custom Instructions Mirror (synced to Drive, zero secrets)
    def set_user_instruction(self, key: str, content: str) -> dict:
        from holi.core.models import utc_now_iso

        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO user_instructions (key, content, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET content=excluded.content, updated_at=excluded.updated_at
                """,
                (key, content, now),
            )
            self._conn.commit()
        return {"key": key, "content": content, "updated_at": now}

    def get_user_instruction(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self._conn.execute(
                "SELECT content FROM user_instructions WHERE key = ?", (key,)
            ).fetchone()
        return str(row["content"]) if row else default

    # Known Speakers (Owner + Optional Family/Friends)
    def list_known_speakers(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM known_speakers ORDER BY is_owner DESC, created_at ASC"
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["voiceprint"] = json.loads(d.pop("voiceprint_json") or "[]")
            except Exception:
                d["voiceprint"] = []
            d["is_owner"] = bool(d.get("is_owner"))
            out.append(d)
        return out

    def save_known_speaker(
        self,
        name: str,
        relationship: str = "",
        gender_hint: str = "auto",
        voiceprint: list[float] | None = None,
        custom_instructions: str = "",
        is_owner: bool = False,
        privacy_tier: str = "guest",
        speaker_id: str | None = None,
    ) -> dict:
        from holi.core.models import new_id, utc_now_iso

        sid = speaker_id or new_id("spk")
        now = utc_now_iso()
        vp_json = json.dumps(voiceprint or [])
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO known_speakers
                    (id, name, relationship, gender_hint, voiceprint_json, custom_instructions, is_owner, privacy_tier, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    relationship=excluded.relationship,
                    gender_hint=excluded.gender_hint,
                    voiceprint_json=excluded.voiceprint_json,
                    custom_instructions=excluded.custom_instructions,
                    is_owner=excluded.is_owner,
                    privacy_tier=excluded.privacy_tier
                """,
                (sid, name.strip(), relationship.strip(), gender_hint, vp_json, custom_instructions, int(bool(is_owner)), privacy_tier, now),
            )
            self._conn.commit()
        return {
            "id": sid,
            "name": name.strip(),
            "relationship": relationship.strip(),
            "gender_hint": gender_hint,
            "voiceprint": voiceprint or [],
            "custom_instructions": custom_instructions,
            "is_owner": bool(is_owner),
            "privacy_tier": privacy_tier,
            "created_at": now,
        }

    def delete_known_speaker(self, speaker_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM known_speakers WHERE id = ?", (speaker_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def backup_to(self, target_path: Path) -> None:
        """WAL-safe SQLite atomic online backup."""
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            dest = sqlite3.connect(str(target_path))
            try:
                self._conn.backup(dest)
            finally:
                dest.close()

