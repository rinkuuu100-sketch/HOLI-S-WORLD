"""E2B Open Computer Use-inspired execution backend switcher."""

from __future__ import annotations

from typing import Any

import httpx

from holi.core.config import HoliConfig
from holi.core.models import ExecutionBackend


class ExecutionSandboxManager:
    """Reports health and proxies remote E2B/HTTP sandbox calls when configured."""

    def __init__(self, config: HoliConfig) -> None:
        self.config = config

    def update_config(self, config: HoliConfig) -> None:
        self.config = config

    def list_backends(self) -> list[dict[str, Any]]:
        e2b_configured = bool(self.config.e2b_sandbox_url.strip())
        return [
            {
                "id": ExecutionBackend.DRY_RUN_SANDBOX.value,
                "name": "Safe Dry-Run Sandbox",
                "description": "Zero-risk simulation of Windows GUI, PowerShell, and Browser actions.",
                "available": True,
                "recommended": True,
            },
            {
                "id": ExecutionBackend.LOCAL_WINDOWS.value,
                "name": "Live Windows 10/11 x64 Desktop",
                "description": "Real Win32 SendInput + UI Automation + PowerShell/CMD execution on this PC.",
                "available": True,
                "recommended": False,
            },
            {
                "id": ExecutionBackend.REMOTE_E2B.value,
                "name": "Remote E2B / HTTP Sandbox",
                "description": "Forward desktop/code steps to an isolated remote sandbox endpoint.",
                "available": e2b_configured,
                "recommended": False,
            },
        ]

    async def forward_remote_action(self, action_type: str, params: dict[str, Any]) -> dict[str, Any]:
        if not self.config.e2b_sandbox_url.strip():
            return {
                "status": "error",
                "message": "Remote E2B Sandbox URL is not configured in Settings.",
            }
        headers = {"Content-Type": "application/json"}
        if self.config.e2b_api_key:
            headers["Authorization"] = f"Bearer {self.config.e2b_api_key}"
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(
                self.config.e2b_sandbox_url.rstrip("/") + "/actions",
                json={"action_type": action_type, "params": params},
                headers=headers,
            )
            r.raise_for_status()
            return r.json()
