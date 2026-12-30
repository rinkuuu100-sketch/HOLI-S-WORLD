"""
Proactive Issue Prediction & Preventive Guardrails Engine (LOG-0046).

100% local, zero-API-cost, Windows 10/11 (64-bit / x64) aware predictor that monitors
real runtime telemetry inside Holi:
  - Issue & Task Log error recurrence / spike patterns (UI errors, PowerShell/npm/OpenCode)
  - Gemini RPM / RPD quota exhaustion & cooldown trajectory
  - Background task stalls, failures, and interrupted runs
  - Windows x64 toolchain & PowerShell / OpenCode readiness
  - API key & Live Voice readiness
  - Conversation memory & log storage growth before rotation/truncation

Offers safe, allowlisted one-click preventive remediations with persistent audit history.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _windows_build_number() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)  # type: ignore[attr-defined]
    except Exception:
        try:
            ver = platform.version()
            parts = [int(p) for p in ver.split(".") if p.isdigit()]
            return parts[-1] if parts else 0
        except Exception:
            return 0


class ProactiveGuard:
    """Thread-safe local issue predictor and safe preventive remediation manager."""

    SAFE_ACTIONS = {
        "prune_resolved_logs",
        "clear_finished_tasks",
        "export_log_backup",
        "compact_conversation_memory",
        "dismiss_prediction",
    }

    def __init__(
        self,
        data_dir: Path | None = None,
        *,
        issue_log: Any | None = None,
        task_tracker: Any | None = None,
        rate_limiter: Any | None = None,
        conversation_store: Any | None = None,
        config_store: Any | None = None,
    ) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else (Path.home() / ".holi")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.data_dir / "proactive_guard.json"
        self.backup_dir = self.data_dir / "backups"
        self.issue_log = issue_log
        self.task_tracker = task_tracker
        self.rate_limiter = rate_limiter
        self.conversation_store = conversation_store
        self.config_store = config_store
        self._lock = threading.RLock()
        self._dismissed: set[str] = set()
        self._history: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.state_path.exists():
                return
            try:
                raw = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._dismissed = {str(x) for x in raw.get("dismissed", []) if x}
                    self._history = [h for h in raw.get("history", []) if isinstance(h, dict)][-40:]
            except Exception:
                self._dismissed = set()
                self._history = []

    def _save(self) -> None:
        with self._lock:
            try:
                payload = {
                    "updated_at": _utc_now(),
                    "dismissed": sorted(self._dismissed),
                    "history": self._history[-40:],
                }
                tmp = self.state_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
                tmp.replace(self.state_path)
            except Exception:
                pass

    def _record_action(self, action_id: str, ok: bool, message: str, detail: str = "") -> dict[str, Any]:
        entry = {
            "timestamp": _utc_now(),
            "action_id": action_id,
            "ok": ok,
            "message": message,
            "detail": detail[:240],
        }
        with self._lock:
            self._history.insert(0, entry)
            self._history = self._history[:40]
            self._save()
        return entry

    def _check_toolchain(self) -> dict[str, Any]:
        """Fast local check for Windows x64 shell & dev CLI readiness."""
        tools = {
            "pwsh": bool(shutil.which("pwsh")),
            "powershell": bool(shutil.which("powershell") or shutil.which("powershell.exe")),
            "node": bool(shutil.which("node")),
            "npm": bool(shutil.which("npm") or shutil.which("npm.cmd")),
            "opencode": bool(shutil.which("opencode") or shutil.which("opencode.cmd")),
            "winget": bool(shutil.which("winget")),
        }
        if sys.platform == "win32":
            extra = [
                os.path.expandvars(r"%ProgramFiles%\nodejs\node.exe"),
                os.path.expandvars(r"%APPDATA%\npm\npm.cmd"),
                os.path.expandvars(r"%USERPROFILE%\.opencode\bin\opencode.cmd"),
                os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\opencode.exe"),
            ]
            if not tools["node"] and os.path.isfile(extra[0]):
                tools["node"] = True
            if not tools["npm"] and os.path.isfile(extra[1]):
                tools["npm"] = True
            if not tools["opencode"] and (os.path.isfile(extra[2]) or os.path.isfile(extra[3])):
                tools["opencode"] = True
        return tools

    def analyze(self, include_dismissed: bool = False) -> dict[str, Any]:
        """Run local predictive diagnostics and return risk score + preventive recommendations."""
        cfg = self.config_store.config if self.config_store is not None else None
        enabled = bool(getattr(cfg, "proactive_guard_enabled", True))
        predictions: list[dict[str, Any]] = []
        penalty = 0

        def _add(
            pid: str,
            severity: str,
            category: str,
            title: str,
            reason: str,
            metric: str = "",
            confidence: float = 0.8,
            preventive_action_id: str = "",
            preventive_label: str = "",
            auto_fix_safe: bool = False,
            points: int = 8,
        ) -> None:
            nonlocal penalty
            with self._lock:
                if not include_dismissed and pid in self._dismissed:
                    return
            predictions.append(
                {
                    "id": pid,
                    "severity": severity,  # low | medium | high
                    "category": category,  # quota | ui_tracking | powershell | tasks | storage | config | os
                    "title": title,
                    "reason": reason,
                    "metric": metric,
                    "confidence": round(max(0.1, min(0.99, confidence)), 2),
                    "preventive_action_id": preventive_action_id,
                    "preventive_label": preventive_label,
                    "auto_fix_safe": auto_fix_safe,
                }
            )
            penalty += points

        # 1. Gemini RPM / RPD quota exhaustion prediction
        quota_snap: dict[str, Any] = {}
        if self.rate_limiter is not None:
            try:
                quota_snap = self.rate_limiter.status() or {}
                rpm_u = int(quota_snap.get("rpm_used", 0))
                rpm_l = max(1, int(quota_snap.get("rpm_limit", 5)))
                rpd_u = int(quota_snap.get("rpd_used", 0))
                rpd_l = max(1, int(quota_snap.get("rpd_limit", 20)))
                if quota_snap.get("rate_limited"):
                    wait_s = int(round(float(quota_snap.get("retry_after_s", 0))))
                    _add(
                        "PRED-QUOTA-ACTIVE",
                        "high",
                        "quota",
                        "Gemini Live quota cooldown active",
                        f"API requests are currently paused ({rpm_u}/{rpm_l} RPM, {rpd_u}/{rpd_l} RPD). Auto-resume keeps the mic armed; use Quick Voice offline for instant PC commands meanwhile.",
                        metric=f"{wait_s}s left",
                        confidence=0.98,
                        points=18,
                    )
                elif rpm_u / rpm_l >= 0.7 or rpd_u / rpd_l >= 0.8:
                    _add(
                        "PRED-QUOTA-SOON",
                        "medium",
                        "quota",
                        "Approaching Gemini RPM/RPD rate limit",
                        "Current usage trajectory predicts an imminent HTTP 429 cooldown. Pace live reconnects or raise limits in Settings if on a paid tier.",
                        metric=f"{rpm_u}/{rpm_l} RPM · {rpd_u}/{rpd_l} RPD",
                        confidence=0.86,
                        points=10,
                    )
            except Exception:
                pass

        # 2. Issue Log recurrence & spike prediction
        log_stats: dict[str, Any] = {}
        if self.issue_log is not None:
            try:
                log_stats = self.issue_log.stats() or {}
                entries = self.issue_log.list_entries(kind="all", status="open", limit=200) or []
                total = int(log_stats.get("total", 0))
                resolved = int(log_stats.get("resolved", 0))
                ui_open = int(log_stats.get("ui_errors_open", 0))
                cmd_open = int(log_stats.get("command_failures_open", 0))
                max_occ = max((int(e.get("occurrences", 1)) for e in entries), default=0)

                if cmd_open >= 2 or max_occ >= 3:
                    _add(
                        "PRED-CMD-RECUR",
                        "high" if cmd_open >= 3 else "medium",
                        "powershell",
                        "Recurring PowerShell / CLI command failures predicted",
                        "Multiple open command failures indicate a missing PATH tool, blocked script policy, or syntax mismatch. Verify Node/npm/OpenCode paths and keep .cmd shim normalization active.",
                        metric=f"{cmd_open} open cmd fails",
                        confidence=0.84,
                        preventive_action_id="export_log_backup",
                        preventive_label="Backup Log Snapshot",
                        auto_fix_safe=True,
                        points=12 if cmd_open >= 3 else 7,
                    )
                if ui_open >= 2:
                    _add(
                        "PRED-UIA-RECUR",
                        "medium",
                        "ui_tracking",
                        "Repeated UI grounding / element-not-found risk",
                        "Open UI errors suggest dynamic WebView/Electron elements (e.g. WhatsApp) may fail clicks. Prefer inspect_screen_elements with query filter and non-intrusive focus_window=false.",
                        metric=f"{ui_open} open UI errors",
                        confidence=0.79,
                        points=9,
                    )
                if total >= 1600:
                    _add(
                        "PRED-LOG-CAP",
                        "medium",
                        "storage",
                        "Issue log approaching 2,000-entry rotation cap",
                        "Export a JSON backup now and prune resolved entries so older diagnostic history is never rotated out silently.",
                        metric=f"{total}/2000 entries",
                        confidence=0.95,
                        preventive_action_id="export_log_backup",
                        preventive_label="Save Backup JSON",
                        auto_fix_safe=True,
                        points=8,
                    )
                elif resolved >= 25:
                    _add(
                        "PRED-LOG-CLEAN",
                        "low",
                        "storage",
                        "Resolved log entries ready for cleanup",
                        "Archiving or clearing resolved items keeps the Issue & Task Log snappy and easier to audit.",
                        metric=f"{resolved} resolved",
                        confidence=0.75,
                        preventive_action_id="prune_resolved_logs",
                        preventive_label="Prune Resolved",
                        auto_fix_safe=True,
                        points=4,
                    )
            except Exception:
                pass

        # 3. Background task stalls & failure rate prediction
        if self.task_tracker is not None:
            try:
                tasks = self.task_tracker.list_tasks(status="all", limit=60) or []
                now_ts = datetime.now(timezone.utc)
                stalled = 0
                failed = 0
                finished = 0
                for t in tasks:
                    st = str(t.get("status", ""))
                    if st == "running":
                        started = str(t.get("started_at", ""))
                        if started:
                            try:
                                dt = datetime.fromisoformat(started.replace("Z", "+00:00"))
                                if (now_ts - dt).total_seconds() >= 45:
                                    stalled += 1
                            except Exception:
                                pass
                    elif st in ("failed", "interrupted"):
                        failed += 1
                        finished += 1
                    elif st in ("completed", "simulated"):
                        finished += 1
                if stalled > 0:
                    _add(
                        "PRED-TASK-STALL",
                        "high",
                        "tasks",
                        "Long-running background task stall risk",
                        "One or more background scripts have been running for 45s+. Inspect output tails in Background Tasks before queueing dependent commands.",
                        metric=f"{stalled} running >45s",
                        confidence=0.82,
                        points=12,
                    )
                if failed >= 3:
                    _add(
                        "PRED-TASK-FAIL",
                        "medium",
                        "tasks",
                        "Elevated background task failure trend",
                        "Multiple failed/interrupted commands were recorded recently. Clearing stale entries and reviewing stderr tails reduces repeat failures.",
                        metric=f"{failed} failed/interrupted",
                        confidence=0.78,
                        preventive_action_id="clear_finished_tasks",
                        preventive_label="Clear Stale Tasks",
                        auto_fix_safe=True,
                        points=8,
                    )
                elif finished >= 30:
                    _add(
                        "PRED-TASK-CLEAN",
                        "low",
                        "tasks",
                        "Background task history can be compacted",
                        "Clearing completed tasks keeps live polling fast during heavy sessions.",
                        metric=f"{finished} finished",
                        confidence=0.72,
                        preventive_action_id="clear_finished_tasks",
                        preventive_label="Clear Finished",
                        auto_fix_safe=True,
                        points=3,
                    )
            except Exception:
                pass

        # 4. Conversation memory growth guard
        if self.conversation_store is not None:
            try:
                turns = self.conversation_store.recent_turns(limit=120) or []
                max_turns = int(getattr(self.conversation_store, "max_turns", 80))
                if len(turns) >= int(max_turns * 0.8):
                    _add(
                        "PRED-MEM-CAP",
                        "low",
                        "storage",
                        "Persistent conversation memory nearing limit",
                        "Compacting keeps the latest 20 turns so Holi stays fast without abruptly losing recent context.",
                        metric=f"{len(turns)}/{max_turns} turns",
                        confidence=0.88,
                        preventive_action_id="compact_conversation_memory",
                        preventive_label="Compact to 20 Turns",
                        auto_fix_safe=True,
                        points=5,
                    )
            except Exception:
                pass

        # 5. Config & API readiness check
        if cfg is not None:
            has_key = bool((cfg.providers.cloud_api_key or "").strip())
            if not has_key and cfg.providers.cloud_provider == "gemini":
                _add(
                    "PRED-KEY-MISSING",
                    "medium",
                    "config",
                    "Gemini Live API key not configured",
                    "Live multimodal voice sessions will fall back to offline Quick Voice until a Google AI Studio key is saved in Settings.",
                    metric="Offline fallback",
                    confidence=0.99,
                    points=10,
                )

        # 6. Windows x64 toolchain & Insider Preview awareness
        toolchain = self._check_toolchain()
        win_build = _windows_build_number()
        if sys.platform == "win32":
            if not toolchain.get("node") or not toolchain.get("npm"):
                _add(
                    "PRED-TOOLCHAIN-NODE",
                    "low",
                    "powershell",
                    "Node.js / npm not detected on PATH",
                    "JavaScript or OpenCode npm scripts will fail unless Node.js x64 is installed and available on PATH.",
                    metric="node/npm missing",
                    confidence=0.85,
                    points=6,
                )
            if win_build >= 27000:
                _add(
                    "PRED-WIN-INSIDER",
                    "low",
                    "os",
                    f"Windows Insider Preview build detected ({win_build})",
                    "Experimental builds can change UIA trees and foreground focus locks. Holi automatically uses AUMID launching and non-intrusive background checks.",
                    metric=f"build {win_build}",
                    confidence=0.92,
                    points=3,
                )

        # Sort highest severity first
        sev_rank = {"high": 0, "medium": 1, "low": 2}
        predictions.sort(key=lambda p: (sev_rank.get(p["severity"], 9), -float(p["confidence"])))

        score = max(0, min(100, 100 - penalty))
        if any(p["severity"] == "high" for p in predictions) or score < 65:
            risk_level = "high"
        elif any(p["severity"] == "medium" for p in predictions) or score < 88:
            risk_level = "moderate"
        else:
            risk_level = "low"

        with self._lock:
            history_copy = list(self._history[:12])
            dismissed_count = len(self._dismissed)

        return {
            "enabled": enabled,
            "checked_at": _utc_now(),
            "health_score": score,
            "risk_level": risk_level,
            "prediction_count": len(predictions),
            "predictions": predictions,
            "dismissed_count": dismissed_count,
            "recent_actions": history_copy,
            "toolchain": toolchain,
            "windows_build": win_build,
        }

    def dismiss_prediction(self, prediction_id: str) -> dict[str, Any]:
        pid = (prediction_id or "").strip()
        if not pid:
            return {"ok": False, "error": "Missing prediction_id"}
        with self._lock:
            self._dismissed.add(pid)
            self._save()
        self._record_action("dismiss_prediction", True, f"Dismissed advisory {pid}")
        return {"ok": True, "dismissed": pid, "report": self.analyze()}

    def reset_dismissed(self) -> dict[str, Any]:
        with self._lock:
            count = len(self._dismissed)
            self._dismissed.clear()
            self._save()
        return {"ok": True, "reset": count, "report": self.analyze()}

    def apply_prevention(self, action_id: str, prediction_id: str = "") -> dict[str, Any]:
        """Execute a strictly allowlisted, non-destructive preventive action."""
        act = (action_id or "").strip()
        if act not in self.SAFE_ACTIONS:
            return {"ok": False, "error": f"Unknown or disallowed preventive action: {act}"}

        if act == "dismiss_prediction":
            return self.dismiss_prediction(prediction_id)

        if act == "prune_resolved_logs":
            if self.issue_log is None:
                return {"ok": False, "error": "Issue log store unavailable"}
            removed = int(self.issue_log.clear_entries(resolved_only=True))
            msg = f"Pruned {removed} resolved issue log entries."
            self._record_action(act, True, msg)
            if prediction_id:
                with self._lock:
                    self._dismissed.discard(prediction_id)
                    self._save()
            return {"ok": True, "action_id": act, "removed": removed, "message": msg, "report": self.analyze()}

        if act == "clear_finished_tasks":
            if self.task_tracker is None:
                return {"ok": False, "error": "Task tracker unavailable"}
            removed = int(self.task_tracker.clear_finished())
            msg = f"Cleared {removed} finished/failed background tasks."
            self._record_action(act, True, msg)
            if prediction_id:
                with self._lock:
                    self._dismissed.discard(prediction_id)
                    self._save()
            return {"ok": True, "action_id": act, "removed": removed, "message": msg, "report": self.analyze()}

        if act == "export_log_backup":
            if self.issue_log is None:
                return {"ok": False, "error": "Issue log store unavailable"}
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            out_path = self.backup_dir / f"issue_log_backup_{stamp}.json"
            payload = {
                "exported_at": _utc_now(),
                "stats": self.issue_log.stats(),
                "entries": self.issue_log.list_entries(kind="all", status="all", limit=2000),
            }
            out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            msg = f"Saved log backup ({len(payload['entries'])} entries) to {out_path.name}."
            self._record_action(act, True, msg, detail=str(out_path))
            return {
                "ok": True,
                "action_id": act,
                "backup_path": str(out_path),
                "entry_count": len(payload["entries"]),
                "message": msg,
                "report": self.analyze(),
            }

        if act == "compact_conversation_memory":
            if self.conversation_store is None:
                return {"ok": False, "error": "Conversation memory unavailable"}
            turns = self.conversation_store.recent_turns(limit=20)
            self.conversation_store.clear()
            for t in turns:
                self.conversation_store.append_turn(str(t.get("role", "user")), str(t.get("text", "")))
            msg = f"Compacted conversation memory to the latest {len(turns)} turns."
            self._record_action(act, True, msg)
            return {"ok": True, "action_id": act, "kept_turns": len(turns), "message": msg, "report": self.analyze()}

        return {"ok": False, "error": f"Unhandled action: {act}"}

    def build_prompt_advisory(self) -> str:
        """Compact advisory injected into Gemini Live context when risk_level != low."""
        report = self.analyze()
        if not report.get("enabled") or report.get("risk_level") == "low":
            return ""
        top = report.get("predictions", [])[:3]
        if not top:
            return ""
        lines = [f"- [{p['severity'].upper()}] {p['title']} ({p['metric']})" for p in top]
        return f"Proactive system health score: {report['health_score']}/100 ({report['risk_level']} risk).\n" + "\n".join(lines)
