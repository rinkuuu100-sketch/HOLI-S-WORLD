"""
Persistent Background Task Progress Tracker for Holi (Windows 10/11 x64).

Tracks PowerShell commands, npm/OpenCode scripts, winget/pip installs, and background
checks without bringing windows to the foreground (LOG-0041, LOG-0038).
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class BackgroundTaskTracker:
    """Thread-safe tracker storing active & recent background task progress."""

    def __init__(self, data_dir: Path | None = None, max_tasks: int = 120) -> None:
        base_dir = Path(data_dir) if data_dir is not None else (Path.home() / ".holi")
        base_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = base_dir / "background_tasks.json"
        self.max_tasks = max_tasks
        self._lock = threading.RLock()
        self._tasks: list[dict[str, Any]] = []
        self._counter = 0
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.file_path.exists():
                return
            try:
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._tasks = [t for t in raw.get("tasks", []) if isinstance(t, dict)]
                    self._counter = int(raw.get("counter", len(self._tasks)))
                    # Mark any stale "running" tasks from a previous crash as interrupted
                    for t in self._tasks:
                        if t.get("status") == "running":
                            t["status"] = "interrupted"
                            t["updated_at"] = _utc_now()
            except Exception:
                self._tasks = []
                self._counter = 0

    def _save(self) -> None:
        with self._lock:
            try:
                payload = {
                    "counter": self._counter,
                    "updated_at": _utc_now(),
                    "tasks": self._tasks[: self.max_tasks],
                }
                tmp = self.file_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
                tmp.replace(self.file_path)
            except Exception:
                pass

    def start_task(
        self,
        name: str,
        command: str = "",
        category: str = "command",
    ) -> dict[str, Any]:
        with self._lock:
            self._counter += 1
            now = _utc_now()
            task: dict[str, Any] = {
                "id": f"TASK-{self._counter:04d}",
                "name": (name or "Background task")[:120],
                "command": (command or "")[:400],
                "category": category,
                "status": "running",
                "progress": 10,
                "started_at": now,
                "updated_at": now,
                "ended_at": None,
                "duration_ms": 0,
                "output_tail": "",
                "error": "",
                "_t0": time.perf_counter(),
            }
            self._tasks.insert(0, task)
            if len(self._tasks) > self.max_tasks:
                self._tasks = self._tasks[: self.max_tasks]
            self._save()
            return self._public(task)

    def update_task(
        self,
        task_id: str,
        *,
        status: str | None = None,
        progress: int | None = None,
        output_tail: str | None = None,
        error: str | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            for t in self._tasks:
                if t.get("id") != task_id:
                    continue
                now = _utc_now()
                t["updated_at"] = now
                if status:
                    t["status"] = status
                if progress is not None:
                    t["progress"] = max(0, min(100, int(progress)))
                if output_tail is not None:
                    t["output_tail"] = str(output_tail)[-1600:]
                if error is not None:
                    t["error"] = str(error)[:1000]
                t0 = t.get("_t0")
                if isinstance(t0, (int, float)):
                    t["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
                if status in ("completed", "failed", "simulated", "interrupted"):
                    t["ended_at"] = now
                    t["progress"] = 100 if status in ("completed", "simulated") else t.get("progress", 100)
                self._save()
                return self._public(t)
        return None

    def list_tasks(self, status: str = "", limit: int = 80) -> list[dict[str, Any]]:
        st = (status or "").strip().lower()
        with self._lock:
            out: list[dict[str, Any]] = []
            for t in self._tasks:
                if st and st != "all" and t.get("status") != st:
                    continue
                out.append(self._public(t))
                if len(out) >= limit:
                    break
            return out

    def clear_finished(self) -> int:
        with self._lock:
            before = len(self._tasks)
            self._tasks = [t for t in self._tasks if t.get("status") == "running"]
            removed = before - len(self._tasks)
            if removed > 0:
                self._save()
            return removed

    @staticmethod
    def _public(t: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in t.items() if not k.startswith("_")}
