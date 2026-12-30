"""
Persistent Conversation Memory across restarts with instant context reset
(LOG-0016, LOG-0003).
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ConversationMemoryStore:
    """Stores recent live user/assistant turns on disk so Holi remembers context after restart."""

    def __init__(self, data_dir: Path | None = None, max_turns: int = 80) -> None:
        base_dir = Path(data_dir) if data_dir is not None else (Path.home() / ".holi")
        base_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = base_dir / "conversation_history.json"
        self.max_turns = max_turns
        self._lock = threading.RLock()
        self._turns: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.file_path.exists():
                return
            try:
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._turns = [t for t in raw.get("turns", []) if isinstance(t, dict)]
                elif isinstance(raw, list):
                    self._turns = [t for t in raw if isinstance(t, dict)]
            except Exception:
                self._turns = []

    def _save(self) -> None:
        with self._lock:
            try:
                payload = {
                    "updated_at": _utc_now(),
                    "turns": self._turns[-self.max_turns :],
                }
                tmp = self.file_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
                tmp.replace(self.file_path)
            except Exception:
                pass

    def append_turn(self, role: str, text: str) -> dict[str, Any] | None:
        clean = (text or "").strip()
        if not clean:
            return None
        r = "user" if str(role).lower() == "user" else "assistant"
        entry = {"role": r, "text": clean[:1200], "timestamp": _utc_now()}
        with self._lock:
            self._turns.append(entry)
            if len(self._turns) > self.max_turns:
                self._turns = self._turns[-self.max_turns :]
            self._save()
        return entry

    def recent_turns(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(t) for t in self._turns[-max(1, min(self.max_turns, limit)) :]]

    def build_context_snippet(self, max_turns: int = 8, max_chars: int = 1200) -> str:
        turns = self.recent_turns(limit=max_turns)
        if not turns:
            return ""
        lines = []
        for t in turns:
            speaker = "User" if t.get("role") == "user" else "Holi"
            txt = str(t.get("text", "")).replace("\n", " ").strip()[:180]
            lines.append(f"- {speaker}: {txt}")
        snippet = "\n".join(lines)
        return snippet[-max_chars:]

    def clear(self) -> int:
        with self._lock:
            count = len(self._turns)
            self._turns = []
            self._save()
            return count
