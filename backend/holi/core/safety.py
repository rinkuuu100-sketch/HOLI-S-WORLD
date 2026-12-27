"""Safety guardrails, risk classification, and global emergency kill-switch."""

from __future__ import annotations

import re
import threading
from typing import Any

from holi.core.models import ModalityLayer, RiskLevel

_RISK_ORDER = {
    RiskLevel.LOW: 1,
    RiskLevel.MEDIUM: 2,
    RiskLevel.HIGH: 3,
    RiskLevel.CRITICAL: 4,
}

_CRITICAL_PATTERNS = [
    r"\bformat\s+[a-z]:",
    r"\bdiskpart\b",
    r"\bbcdedit\b",
    r"\breg\s+delete\b",
    r"\bremove-item\b.*(-recurse|-r).*(c:\\|\\windows|\\system32)",
    r"\bremove-item\b.*(c:\\|\\windows|\\system32).*(-recurse|-r)",
    r"\brm\s+-rf\s+[/\\]",
    r"\bdel\s+/[sfq].*c:\\",
    r"\bshutdown\b\s+/s",
    r"\bstop-computer\b",
    r"\bcipher\s+/w",
    r"\bvssadmin\s+delete",
]

_HIGH_PATTERNS = [
    r"\bremove-item\b",
    r"\bdel\s+",
    r"\brmdir\b",
    r"\brd\s+/",
    r"\btaskkill\b",
    r"\bstop-process\b",
    r"\bnetsh\b",
    r"\bset-executionpolicy\b",
    r"\breg\s+add\b",
    r"\bwinget\s+uninstall\b",
    r"\bpip\s+uninstall\b",
    r"\bcurl\b.*\|\s*(iex|powershell|pwsh|bash|sh)",
    r"\binvoke-expression\b",
    r"\biex\s+",
    r"\bchmod\b",
    r"\bchown\b",
]

_MEDIUM_PATTERNS = [
    r"\bnew-item\b",
    r"\bset-content\b",
    r"\bout-file\b",
    r"\bmove-item\b",
    r"\bcopy-item\b",
    r"\bwinget\s+install\b",
    r"\bpip\s+install\b",
    r"\bnpm\s+install\b",
    r"\bstart-process\b",
    r"\bgit\s+push\b",
]


def classify_action_risk(
    modality: ModalityLayer,
    action_type: str,
    params: dict[str, Any] | None = None,
) -> RiskLevel:
    """Classify action risk to enforce human-in-the-loop safety gates."""
    params = params or {}
    if modality == ModalityLayer.CODE:
        text = str(params.get("command", "") or params.get("code", "")).lower()
        for pat in _CRITICAL_PATTERNS:
            if re.search(pat, text, flags=re.IGNORECASE):
                return RiskLevel.CRITICAL
        for pat in _HIGH_PATTERNS:
            if re.search(pat, text, flags=re.IGNORECASE):
                return RiskLevel.HIGH
        for pat in _MEDIUM_PATTERNS:
            if re.search(pat, text, flags=re.IGNORECASE):
                return RiskLevel.MEDIUM
        return RiskLevel.LOW

    if action_type in {"delete_file", "format_disk", "registry_write", "system_shutdown"}:
        return RiskLevel.CRITICAL

    if action_type in {"submit_form", "browser_submit", "send_email", "hotkey"}:
        combo = str(params.get("keys", "")).lower()
        if "alt+f4" in combo or "ctrl+alt+del" in combo or "win+x" in combo:
            return RiskLevel.HIGH
        if action_type in {"submit_form", "browser_submit", "send_email"}:
            return RiskLevel.HIGH
        return RiskLevel.MEDIUM

    if action_type in {"type_text", "write_file", "click_element", "browser_type"}:
        return RiskLevel.LOW

    return RiskLevel.LOW


def requires_approval(risk: RiskLevel, threshold: str) -> bool:
    """Return True if action risk meets or exceeds configured approval threshold."""
    threshold_map = {
        "medium": RiskLevel.MEDIUM,
        "high": RiskLevel.HIGH,
        "critical": RiskLevel.CRITICAL,
    }
    target = threshold_map.get(threshold, RiskLevel.HIGH)
    return _RISK_ORDER[risk] >= _RISK_ORDER[target]


class SafetyGate:
    """Global kill-switch and allowlist memory for Holi runs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._kill_event = threading.Event()
        self._remembered_rules: set[str] = set()

    def trigger_kill(self) -> None:
        with self._lock:
            self._kill_event.set()

    def reset_kill(self) -> None:
        with self._lock:
            self._kill_event.clear()

    def is_killed(self) -> bool:
        return self._kill_event.is_set()

    def remember_approval(self, signature: str) -> None:
        with self._lock:
            self._remembered_rules.add(signature)

    def is_remembered(self, signature: str) -> bool:
        with self._lock:
            return signature in self._remembered_rules

    def clear_remembered(self) -> None:
        with self._lock:
            self._remembered_rules.clear()
