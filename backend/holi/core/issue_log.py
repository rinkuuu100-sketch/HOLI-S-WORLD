"""
Persistent local Automated Issue & Task Log for Holi (Windows 10/11 x64).

Automatically records UI tracking errors, COM/UIA failures, and failed commands
with full OS/DPI/UIA context, and lets the user dictate or type system upgrades
and feature requests into a single centralized list for batch review.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from holi.grounding.capture import get_windows_diagnostics

IssueKind = Literal["ui_error", "command_failure", "issue", "upgrade", "feature_request"]
IssueStatus = Literal["open", "reviewing", "resolved", "dismissed"]
IssueSeverity = Literal["low", "medium", "high"]
IssueSource = Literal["auto_pc_tool", "auto_live_session", "auto_api", "voice", "manual"]

_VALID_KINDS = {"ui_error", "command_failure", "issue", "upgrade", "feature_request"}
_VALID_STATUSES = {"open", "reviewing", "resolved", "dismissed"}
_VALID_SEVERITIES = {"low", "medium", "high"}
_VALID_SOURCES = {"auto_pc_tool", "auto_live_session", "auto_api", "voice", "manual"}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class IssueTaskLogStore:
    """Thread-safe JSON-backed Issue, Bug, Upgrade & Feature Request log."""

    def __init__(self, data_dir: Path | None = None, max_entries: int = 2000) -> None:
        base_dir = Path(data_dir) if data_dir is not None else (Path.home() / ".holi")
        base_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = base_dir / "issue_task_log.json"
        self.max_entries = max_entries
        self._lock = threading.RLock()
        self._entries: list[dict[str, Any]] = []
        self._counter: int = 0
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.file_path.exists():
                self._entries = []
                self._counter = 0
                return
            try:
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._entries = [e for e in raw.get("entries", []) if isinstance(e, dict)]
                    self._counter = int(raw.get("counter", len(self._entries)))
                elif isinstance(raw, list):
                    self._entries = [e for e in raw if isinstance(e, dict)]
                    self._counter = len(self._entries)
            except Exception:
                self._entries = []
                self._counter = 0

    def _save(self) -> None:
        with self._lock:
            payload = {
                "counter": self._counter,
                "updated_at": _utc_now_iso(),
                "entries": self._entries[: self.max_entries],
            }
            tmp = self.file_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.file_path)

    def record_entry(
        self,
        title: str,
        details: str = "",
        kind: str = "issue",
        severity: str = "medium",
        source: str = "manual",
        context: dict[str, Any] | None = None,
        attach_os_diagnostics: bool = True,
        dedupe_auto: bool = True,
    ) -> dict[str, Any]:
        """Add an issue, UI error, command failure, upgrade, or feature request."""
        clean_title = (title or "").strip()[:160] or "Untitled Log Entry"
        clean_details = (details or "").strip()[:2400]
        clean_kind = kind if kind in _VALID_KINDS else "issue"
        clean_sev = severity if severity in _VALID_SEVERITIES else "medium"
        clean_src = source if source in _VALID_SOURCES else "manual"

        ctx_dict: dict[str, Any] = dict(context or {})
        if attach_os_diagnostics:
            try:
                os_diag = get_windows_diagnostics()
                for k, v in os_diag.items():
                    ctx_dict.setdefault(k, v)
            except Exception:
                pass

        now = _utc_now_iso()
        with self._lock:
            # Collapse rapid duplicate automatic failures into one entry with occurrences counter
            if dedupe_auto and clean_src.startswith("auto_"):
                for existing in self._entries[:25]:
                    if (
                        existing.get("status") == "open"
                        and existing.get("kind") == clean_kind
                        and existing.get("title") == clean_title
                        and existing.get("details") == clean_details
                    ):
                        existing["occurrences"] = int(existing.get("occurrences", 1)) + 1
                        existing["updated_at"] = now
                        if ctx_dict:
                            existing["context"] = {**(existing.get("context") or {}), **ctx_dict}
                        self._save()
                        return dict(existing)

            self._counter += 1
            entry: dict[str, Any] = {
                "id": f"LOG-{self._counter:04d}",
                "created_at": now,
                "updated_at": now,
                "kind": clean_kind,
                "status": "open",
                "severity": clean_sev,
                "source": clean_src,
                "title": clean_title,
                "details": clean_details,
                "occurrences": 1,
                "context": ctx_dict,
            }
            self._entries.insert(0, entry)
            if len(self._entries) > self.max_entries:
                self._entries = self._entries[: self.max_entries]
            self._save()
            return dict(entry)

    def list_entries(
        self,
        kind: str = "",
        status: str = "",
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        k = (kind or "").strip().lower()
        s = (status or "").strip().lower()
        with self._lock:
            out: list[dict[str, Any]] = []
            for e in self._entries:
                if k and k != "all" and e.get("kind") != k:
                    continue
                if s and s != "all" and e.get("status") != s:
                    continue
                out.append(dict(e))
                if len(out) >= limit:
                    break
            return out

    def stats(self) -> dict[str, int]:
        with self._lock:
            total = len(self._entries)
            open_cnt = sum(1 for e in self._entries if e.get("status") == "open")
            reviewing_cnt = sum(1 for e in self._entries if e.get("status") == "reviewing")
            resolved_cnt = sum(1 for e in self._entries if e.get("status") in ("resolved", "dismissed"))
            ui_err_cnt = sum(1 for e in self._entries if e.get("kind") == "ui_error" and e.get("status") == "open")
            cmd_fail_cnt = sum(1 for e in self._entries if e.get("kind") == "command_failure" and e.get("status") == "open")
            upgrade_cnt = sum(
                1 for e in self._entries
                if e.get("kind") in ("upgrade", "feature_request") and e.get("status") == "open"
            )
            return {
                "total": total,
                "open": open_cnt,
                "reviewing": reviewing_cnt,
                "resolved": resolved_cnt,
                "ui_errors_open": ui_err_cnt,
                "command_failures_open": cmd_fail_cnt,
                "upgrades_open": upgrade_cnt,
            }

    def update_status(self, entry_id: str, status: str, note: str = "") -> dict[str, Any] | None:
        if status not in _VALID_STATUSES:
            return None
        with self._lock:
            for e in self._entries:
                if e.get("id") == entry_id:
                    e["status"] = status
                    e["updated_at"] = _utc_now_iso()
                    if note.strip():
                        e["resolution_note"] = note.strip()[:500]
                    self._save()
                    return dict(e)
        return None

    def delete_entry(self, entry_id: str) -> bool:
        with self._lock:
            before = len(self._entries)
            self._entries = [e for e in self._entries if e.get("id") != entry_id]
            if len(self._entries) < before:
                self._save()
                return True
            return False

    def clear_entries(self, resolved_only: bool = True) -> int:
        with self._lock:
            before = len(self._entries)
            if resolved_only:
                self._entries = [e for e in self._entries if e.get("status") not in ("resolved", "dismissed")]
            else:
                self._entries = []
            removed = before - len(self._entries)
            if removed > 0:
                self._save()
            return removed

    def export_markdown(self, status: str = "") -> str:
        """Render a clean Markdown report ready for batch review / pasting into chat."""
        items = self.list_entries(status=status, limit=500)
        st = self.stats()
        lines = [
            "# Holi Automated Issue & Task Log",
            f"- **Exported (UTC):** {_utc_now_iso()}",
            f"- **Summary:** {st['open']} open ({st['ui_errors_open']} UI errors, {st['command_failures_open']} command failures, {st['upgrades_open']} upgrades/requests), {st['reviewing']} reviewing, {st['resolved']} resolved/dismissed",
            "",
        ]
        if not items:
            lines.append("_No entries recorded yet._")
            return "\n".join(lines)

        for e in items:
            occ = int(e.get("occurrences", 1))
            occ_txt = f" (x{occ})" if occ > 1 else ""
            lines.append(f"## [{e.get('id')}] {e.get('title')}{occ_txt}")
            lines.append(
                f"- **Type:** `{e.get('kind')}` | **Status:** `{e.get('status')}` | "
                f"**Severity:** `{e.get('severity')}` | **Source:** `{e.get('source')}` | "
                f"**Created:** {e.get('created_at')}"
            )
            if e.get("details"):
                lines.append(f"- **Details:** {e['details']}")
            ctx = e.get("context") or {}
            ctx_parts = [f"`{k}={v}`" for k, v in ctx.items() if v not in ("", None, {})]
            if ctx_parts:
                lines.append(f"- **Context:** {', '.join(ctx_parts[:10])}")
            lines.append("")
        return "\n".join(lines)
