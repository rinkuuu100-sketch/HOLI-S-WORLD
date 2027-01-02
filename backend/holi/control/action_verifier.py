"""Strict Post-Action Verification Gate — Zero Fake 'Done!' Truth Contract."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any


def make_verified_result(
    ok: bool,
    verified: bool,
    status: str,
    evidence: dict[str, Any] | None = None,
    error: str = "",
    simulated: bool = False,
    **extra: Any,
) -> dict[str, Any]:
    """Build a standardized truthful tool response enforced across Holi v4.13.0."""
    if simulated:
        return {
            "ok": bool(ok),
            "verified": False,
            "simulated": True,
            "status": "simulated",
            "evidence": evidence or {"note": "Dry-run sandbox simulation; no real OS state changed."},
            "error": error,
            **extra,
        }
    return {
        "ok": bool(ok),
        "verified": bool(verified),
        "simulated": False,
        "status": status,  # completed_verified | completed_unverified | failed | blocked
        "evidence": evidence or {},
        "error": error,
        **extra,
    }


def verify_file_exists(path: str | Path, min_bytes: int = 0) -> dict[str, Any]:
    p = Path(path)
    if p.exists() and p.is_file() and p.stat().st_size >= min_bytes:
        return make_verified_result(True, True, "completed_verified", {"path": str(p), "size_bytes": p.stat().st_size})
    return make_verified_result(False, False, "failed", {"path": str(p)}, error="Expected file not created or empty.")


def verify_process_running(name_hint: str, timeout_s: float = 3.0) -> dict[str, Any]:
    """Poll running Windows/OS processes to prove an app actually opened before saying 'Done!'."""
    needle = (name_hint or "").lower().strip()
    if not needle:
        return make_verified_result(True, False, "completed_unverified", {"reason": "No app name provided to verify."})
    deadline = time.monotonic() + max(0.2, timeout_s)
    try:
        import psutil  # type: ignore

        while time.monotonic() <= deadline:
            for proc in psutil.process_iter(["pid", "name"]):
                pname = str(proc.info.get("name") or "").lower()
                if needle in pname:
                    return make_verified_result(True, True, "completed_verified", {"pid": proc.info["pid"], "process": proc.info["name"]})
            time.sleep(0.25)
        return make_verified_result(True, False, "completed_unverified", {"searched": needle}, error=f"Process matching '{needle}' did not appear within {timeout_s:.1f}s.")
    except Exception as exc:
        return make_verified_result(True, False, "completed_unverified", {"searched": needle}, error=f"psutil verification unavailable: {exc}")


def verify_clipboard_delta(before: str, after: str, expected_substr: str = "") -> dict[str, Any]:
    if expected_substr and expected_substr in (after or ""):
        return make_verified_result(True, True, "completed_verified", {"length": len(after), "matched": True})
    if (after or "") != (before or "") and (after or "").strip():
        return make_verified_result(True, True, "completed_verified", {"length": len(after), "changed": True})
    return make_verified_result(False, False, "completed_unverified", {"length": len(after or "")}, error="Clipboard did not change.")


def verify_shell_result(exit_code: int, stdout: str = "", stderr: str = "", expected_file: str = "") -> dict[str, Any]:
    if exit_code != 0:
        return make_verified_result(False, False, "failed", {"exit_code": exit_code}, error=(stderr or stdout)[:300])
    if expected_file:
        return verify_file_exists(expected_file)
    return make_verified_result(True, True, "completed_verified", {"exit_code": 0, "stdout_len": len(stdout or "")})
