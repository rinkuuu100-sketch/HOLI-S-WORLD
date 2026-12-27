"""Open Interpreter-inspired PowerShell / CMD / Python code execution engine."""

from __future__ import annotations

import asyncio
import shutil
import sys
import time
from typing import Any

from holi.core.models import ExecutionBackend, ModalityLayer
from holi.core.safety import classify_action_risk


class CodeRunner:
    """Executes shell & Python snippets with timeout guards and risk classification."""

    def __init__(self, timeout_seconds: int = 25) -> None:
        self.timeout_seconds = timeout_seconds

    def _resolve_shell(self, shell: str) -> list[str]:
        s = shell.lower().strip()
        if s in {"powershell", "pwsh", "ps1"}:
            exe = shutil.which("pwsh") or shutil.which("powershell")
            if exe:
                return [exe, "-NoProfile", "-NonInteractive", "-Command"]
            return ["pwsh", "-NoProfile", "-Command"]
        if s == "cmd":
            exe = shutil.which("cmd.exe") or "cmd.exe"
            return [exe, "/C"]
        if s == "python":
            return [sys.executable, "-c"]
        # Default to PowerShell on Windows
        if sys.platform == "win32":
            exe = shutil.which("pwsh") or shutil.which("powershell") or "powershell.exe"
            return [exe, "-NoProfile", "-NonInteractive", "-Command"]
        return [sys.executable, "-c"]

    async def execute(
        self,
        command: str,
        shell: str = "powershell",
        backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX,
        cwd: str | None = None,
    ) -> dict[str, Any]:
        risk = classify_action_risk(ModalityLayer.CODE, "run_code", {"command": command, "shell": shell})
        t0 = time.perf_counter()

        if backend == ExecutionBackend.DRY_RUN_SANDBOX:
            return {
                "status": "simulated",
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": 0,
                "stdout": (
                    f"[SANDBOX DRY-RUN | {shell}] Executed safely without modifying Windows OS.\n"
                    f"Command: {command}\n"
                    f"Classified Risk: {risk.value.upper()}\n"
                ),
                "stderr": "",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        # On non-Windows hosts trying to run powershell/cmd without pwsh installed, simulate safely
        if sys.platform != "win32" and shell.lower() in {"powershell", "pwsh", "ps1", "cmd"}:
            exe = shutil.which("pwsh")
            if not exe:
                return {
                    "status": "simulated",
                    "shell": shell,
                    "command": command,
                    "risk_level": risk.value,
                    "exit_code": 0,
                    "stdout": f"[Windows x64 target command queued] Switch to Windows 10/11 x64 host to execute `{shell}` natively:\n{command}",
                    "stderr": "",
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

        cmd_args = [*self._resolve_shell(shell), command]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
            )
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=self.timeout_seconds)
            return {
                "status": "ok" if proc.returncode == 0 else "error",
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": proc.returncode,
                "stdout": stdout_b.decode("utf-8", errors="replace")[:16000],
                "stderr": stderr_b.decode("utf-8", errors="replace")[:8000],
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        except asyncio.TimeoutError:
            return {
                "status": "error",
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Command timed out after {self.timeout_seconds}s.",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        except Exception as exc:
            return {
                "status": "error",
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": -1,
                "stdout": "",
                "stderr": str(exc),
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
