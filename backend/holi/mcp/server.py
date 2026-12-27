"""Exposes Holi desktop tools and compiled OpenAdapt workflows as MCP tool definitions."""

from __future__ import annotations

from typing import Any

from holi.core.storage import HoliStorage


def build_mcp_manifest(storage: HoliStorage) -> dict[str, Any]:
    """Generate an MCP-compatible JSON-RPC tool registry for external AI agents."""
    tools: list[dict[str, Any]] = [
        {
            "name": "holi_parse_screen",
            "description": "Capture Windows desktop and parse interactive elements via OmniParser SoM + UFO3 UIA.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "include_uia": {"type": "boolean", "default": True},
                    "prefer_synthetic": {"type": "boolean", "default": False},
                },
            },
        },
        {
            "name": "holi_run_code",
            "description": "Execute PowerShell, CMD, or Python snippet through Holi Safety Gate (Open Interpreter style).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "shell": {"type": "string", "enum": ["powershell", "cmd", "python"]},
                    "command": {"type": "string"},
                },
                "required": ["command"],
            },
        },
        {
            "name": "holi_browser_inspect",
            "description": "DOM-index a URL with browser-use style numeric IDs and resilient multi-strategy selectors.",
            "inputSchema": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
            },
        },
    ]

    for wf in storage.list_workflows():
        props = {p: {"type": "string", "description": f"Parameter `{p}`"} for p in wf.parameters}
        tools.append(
            {
                "name": f"holi_workflow_{wf.id}",
                "description": f"[0-LLM Compiled Workflow] {wf.name}: {wf.description}",
                "inputSchema": {"type": "object", "properties": props},
            }
        )

    return {
        "protocol": "mcp/2025-06",
        "server": {"name": "holi-windows-x64", "version": "1.0.0"},
        "tools": tools,
    }
