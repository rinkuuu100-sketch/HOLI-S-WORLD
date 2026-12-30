"""Open Interpreter-inspired PowerShell / CMD / Python code execution engine.

Hardened for Windows 10/11 (64-bit / x64):
  - `-ExecutionPolicy Bypass` + UTF-8 console encoding (fixes LOG-0042..0044 run_powershell failures)
  - Auto-enriched PATH (`nodejs`, `%APPDATA%\\npm`, `.opencode\\bin`, `WinGet\\Links`) + `.cmd` shim normalization
    (fixes LOG-0037 JavaScript/npm script execution errors in OpenCode)
  - `CREATE_NO_WINDOW` (0x08000000) so background checks never flash windows or steal focus (LOG-0038)
  - Integrated `BackgroundTaskTracker` for live progress & output tail monitoring (LOG-0041)
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import sys
import time
from typing import Any

from holi.core.models import ExecutionBackend, ModalityLayer
from holi.core.safety import classify_action_risk

_CREATE_NO_WINDOW = 0x08000000
_PS_UTF8_PREFIX = (
    "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
    "$OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
    "$ErrorActionPreference = 'Continue'; "
)


def _build_windows_env() -> dict[str, str]:
    """Return subprocess environment with UTF-8 + common Node/npm/OpenCode/WinGet paths."""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["NO_COLOR"] = "1"
    env["FORCE_COLOR"] = "0"
    if sys.platform == "win32":
        extra_dirs = [
            os.path.expandvars(r"%ProgramFiles%\nodejs"),
            os.path.expandvars(r"%APPDATA%\npm"),
            os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links"),
            os.path.expandvars(r"%USERPROFILE%\.opencode\bin"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\bin"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\OpenCode"),
            os.path.expandvars(r"%USERPROFILE%\scoop\shims"),
            os.path.expandvars(r"%ProgramData%\chocolatey\bin"),
        ]
        cur_path = env.get("PATH", "")
        cur_parts = {p.strip().lower() for p in cur_path.split(";") if p.strip()}
        additions = [d for d in extra_dirs if d and d.lower() not in cur_parts and os.path.isdir(d)]
        if additions:
            env["PATH"] = ";".join(additions) + (";" + cur_path if cur_path else "")
    return env


def normalize_windows_command(command: str) -> str:
    """Rewrite bare `npm`/`npx`/`opencode` invocations to `.cmd` shims on Windows to bypass `.ps1` blocks."""
    cmd = (command or "").strip()
    if sys.platform != "win32" or not cmd:
        return cmd
    cmd = re.sub(r"(^|[;&|\n]\s*)(npm|npx|opencode|yarn|pnpm)(?=\s|$)", r"\1\2.cmd", cmd, flags=re.IGNORECASE)
    return cmd


class CodeRunner:
    """Executes shell & Python snippets with timeout guards, task tracking, and risk classification."""

    def __init__(self, timeout_seconds: int = 60, task_tracker: Any | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.task_tracker = task_tracker

    def _resolve_shell(self, shell: str) -> list[str]:
        s = shell.lower().strip()
        if s in {"powershell", "pwsh", "ps1"}:
            exe = shutil.which("pwsh") or shutil.which("powershell") or "powershell.exe"
            return [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command"]
        if s == "cmd":
            exe = shutil.which("cmd.exe") or "cmd.exe"
            return [exe, "/D", "/C"]
        if s == "python":
            return [sys.executable, "-c"]
        if sys.platform == "win32":
            exe = shutil.which("pwsh") or shutil.which("powershell") or "powershell.exe"
            return [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command"]
        return [sys.executable, "-c"]

    async def execute(
        self,
        command: str,
        shell: str = "powershell",
        backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX,
        cwd: str | None = None,
        timeout_seconds: int | None = None,
        task_name: str = "",
        category: str = "command",
    ) -> dict[str, Any]:
        risk = classify_action_risk(ModalityLayer.CODE, "run_code", {"command": command, "shell": shell})
        t0 = time.perf_counter()
        effective_timeout = max(5, min(300, int(timeout_seconds or self.timeout_seconds)))

        task_id = ""
        if self.task_tracker is not None:
            try:
                t_obj = self.task_tracker.start_task(
                    name=task_name or f"{shell}: {command.strip()[:60]}",
                    command=command,
                    category=category,
                )
                task_id = str(t_obj.get("id", ""))
            except Exception:
                task_id = ""

        def _finish_task(status: str, stdout: str = "", stderr: str = "") -> None:
            if self.task_tracker is not None and task_id:
                try:
                    self.task_tracker.update_task(
                        task_id,
                        status=status,
                        output_tail=(stdout or stderr)[:1600],
                        error=stderr[:800] if status == "failed" else "",
                    )
                except Exception:
                    pass

        if backend == ExecutionBackend.DRY_RUN_SANDBOX:
            out = (
                f"[SANDBOX DRY-RUN | {shell}] Executed safely without modifying Windows OS.\n"
                f"Command: {command}\n"
                f"Classified Risk: {risk.value.upper()}\n"
            )
            _finish_task("simulated", stdout=out)
            return {
                "status": "simulated",
                "task_id": task_id,
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": 0,
                "stdout": out,
                "stderr": "",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        # On non-Windows hosts trying to run powershell/cmd without pwsh installed, simulate safely
        if sys.platform != "win32" and shell.lower() in {"powershell", "pwsh", "ps1", "cmd"}:
            exe = shutil.which("pwsh")
            if not exe:
                out = f"[Windows x64 target command queued] Switch to Windows 10/11 x64 host to execute `{shell}` natively:\n{command}"
                _finish_task("simulated", stdout=out)
                return {
                    "status": "simulated",
                    "task_id": task_id,
                    "shell": shell,
                    "command": command,
                    "risk_level": risk.value,
                    "exit_code": 0,
                    "stdout": out,
                    "stderr": "",
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

        run_cmd = normalize_windows_command(command)
        if shell.lower().strip() in {"powershell", "pwsh", "ps1"} and sys.platform == "win32":
            run_cmd = _PS_UTF8_PREFIX + run_cmd

        cmd_args = [*self._resolve_shell(shell), run_cmd]
        kwargs: dict[str, Any] = {
            "stdout": asyncio.subprocess.PIPE,
            "stderr": asyncio.subprocess.PIPE,
            "cwd": cwd if cwd and os.path.isdir(cwd) else None,
            "env": _build_windows_env(),
        }
        if sys.platform == "win32":
            kwargs["creationflags"] = _CREATE_NO_WINDOW

        try:
            proc = await asyncio.create_subprocess_exec(*cmd_args, **kwargs)
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=effective_timeout)
            stdout = stdout_b.decode("utf-8", errors="replace")[:16000]
            stderr = stderr_b.decode("utf-8", errors="replace")[:8000]
            ok = proc.returncode == 0
            _finish_task("completed" if ok else "failed", stdout=stdout, stderr=stderr)
            return {
                "status": "ok" if ok else "error",
                "task_id": task_id,
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": proc.returncode,
                "stdout": stdout,
                "stderr": stderr,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        except asyncio.TimeoutError:
            msg = f"Command timed out after {effective_timeout}s."
            _finish_task("failed", stderr=msg)
            return {
                "status": "error",
                "task_id": task_id,
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": -1,
                "stdout": "",
                "stderr": msg,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        except Exception as exc:
            msg = str(exc)
            _finish_task("failed", stderr=msg)
            return {
                "status": "error",
                "task_id": task_id,
                "shell": shell,
                "command": command,
                "risk_level": risk.value,
                "exit_code": -1,
                "stdout": "",
                "stderr": msg,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
