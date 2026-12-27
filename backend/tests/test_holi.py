"""Automated unit & API integration tests for Holi (होली)."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from holi.agents.router import select_modality, select_model_tier
from holi.api.main import create_app
from holi.core.models import ExecutionBackend, ModalityLayer, RiskLevel, RouterPolicy
from holi.core.safety import classify_action_risk, requires_approval
from holi.grounding.capture import norm_to_pixel
from holi.workflows.engine import compute_receipt_hash


def test_risk_classification() -> None:
    assert classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "Get-Process"}) == RiskLevel.LOW
    assert classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "New-Item test.txt"}) == RiskLevel.MEDIUM
    assert classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "Stop-Process -Name notepad"}) == RiskLevel.HIGH
    assert (
        classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "Remove-Item C:\\Windows\\System32 -Recurse"})
        == RiskLevel.CRITICAL
    )
    assert requires_approval(RiskLevel.CRITICAL, "high") is True
    assert requires_approval(RiskLevel.LOW, "high") is False


def test_router_and_modality() -> None:
    assert select_modality("Inspect https://example.com login page") == ModalityLayer.BROWSER
    assert select_modality("Run PowerShell script to check CPU health") == ModalityLayer.CODE
    assert select_modality("सिस्टम हेल्थ रिपोर्ट निकालो") == ModalityLayer.CODE
    assert select_modality("Open Windows Settings") == ModalityLayer.GUI_UIA
    assert select_model_tier(ModalityLayer.WORKFLOW, "complex", RouterPolicy.HYBRID, True, True)[0] == "deterministic"
    assert select_model_tier(ModalityLayer.GUI_SOM, "simple", RouterPolicy.LOCAL_FIRST, True, True)[1] is True
    assert select_model_tier(ModalityLayer.CODE, "complex", RouterPolicy.HYBRID, True, True)[0] == "slow_cloud"


def test_coordinate_mapping_and_receipt_hash() -> None:
    assert norm_to_pixel(500, 500, 1920, 1080) == (960, 540)
    assert norm_to_pixel(1000, 1000, 1280, 720) == (1279, 719)
    h1 = compute_receipt_hash({"a": 1, "b": 2})
    h2 = compute_receipt_hash({"b": 2, "a": 1})
    assert h1 == h2 and len(h1) == 64


def test_api_end_to_end() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=Path(tmp))
        try:
            with TestClient(app) as client:
                # Status
                st = client.get("/api/status")
                assert st.status_code == 200
                data = st.json()
                assert data["target_platform"] == "windows-x64"
                assert data["sources_synthesized"] == 14

                # SoM + UIA Screen Grounding
                parsed = client.post("/api/grounding/parse", json={"prefer_synthetic": True, "include_uia": True})
                assert parsed.status_code == 200
                pjson = parsed.json()
                assert len(pjson["elements"]) >= 6
                assert pjson["annotated_image_b64"]

                # Browser DOM Indexing
                dom = client.post(
                    "/api/browser/inspect",
                    json={"url": "https://example.com", "backend": ExecutionBackend.DRY_RUN_SANDBOX.value},
                )
                assert dom.status_code == 200
                assert len(dom.json()["elements"]) >= 4

                # Code Runner (Sandbox dry-run)
                code = client.post(
                    "/api/code/exec",
                    json={
                        "command": "Get-Process | Select-Object -First 3",
                        "shell": "powershell",
                        "backend": ExecutionBackend.DRY_RUN_SANDBOX.value,
                    },
                )
                assert code.status_code == 200
                assert code.json()["risk_level"] == "low"
                assert code.json()["status"] == "simulated"

                # Workflows & zero-LLM replay with SHA-256 receipts
                wfs = client.get("/api/workflows").json()
                assert len(wfs) >= 1
                replay = client.post(
                    f"/api/workflows/{wfs[0]['id']}/replay",
                    json={"backend": ExecutionBackend.DRY_RUN_SANDBOX.value},
                )
                assert replay.status_code == 200
                rjson = replay.json()
                assert rjson["llm_calls"] == 0
                assert len(rjson["receipts"]) >= 1

                # Offline CoreBench Evaluator (OpenCUA style)
                ev = client.post("/api/eval/run")
                assert ev.status_code == 200
                evjson = ev.json()
                assert evjson["passed_tasks"] == evjson["total_tasks"]
                assert evjson["action_accuracy"] == 100.0

                # MCP Tool Manifest
                mcp = client.get("/api/mcp/tools")
                assert mcp.status_code == 200
                tool_names = {t["name"] for t in mcp.json()["tools"]}
                assert "holi_parse_screen" in tool_names
                assert "holi_run_code" in tool_names
                assert "holi_browser_inspect" in tool_names
        finally:
            app.state.holi.storage.close()
