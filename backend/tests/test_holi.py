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

                # Live Voice config & Quick Commands (v2.0)
                lcfg = client.get("/api/live/config")
                assert lcfg.status_code == 200
                assert lcfg.json()["model"] == "gemini-live-1"
                assert lcfg.json()["tool_count"] >= 15

                for phrase, expected_tool in [
                    ("नया टैब खोलो", "new_tab"),
                    ("टैब बंद करो", "close_tab"),
                    ("लिंक कॉपी करो", "copy_current_url"),
                    ("पेस्ट करो", "paste_text"),
                    ("नोटपैड खोलो", "open_app"),
                    ("यूट्यूब पर अरिजीत सिंह चलाओ", "search_web"),
                    ("टाइप करो नमस्ते दुनिया", "type_text"),
                    ("खुली विंडो दिखाओ", "list_windows"),
                    ("focus Notepad", "focus_window"),
                ]:
                    resp = client.post(
                        "/api/live/command",
                        json={"text": phrase, "backend": ExecutionBackend.DRY_RUN_SANDBOX.value},
                    )
                    assert resp.status_code == 200
                    body = resp.json()
                    assert body["matched"] is True, f"Failed to match: {phrase}"
                    assert body["tool"] == expected_tool, f"Expected {expected_tool} for '{phrase}', got {body['tool']}"
                    assert body["result"]["ok"] is True

                # Direct critical command blocked by safety guard in run_powershell
                crit = client.post(
                    "/api/live/tool",
                    json={
                        "name": "run_powershell",
                        "args": {"command": "Remove-Item C:\\Windows\\System32 -Recurse"},
                        "backend": ExecutionBackend.DRY_RUN_SANDBOX.value,
                    },
                )
                assert crit.status_code == 200
                assert crit.json()["ok"] is False
                assert crit.json()["blocked"] is True

                # Sensitive path blocked in file_search
                sblk = client.post(
                    "/api/live/tool",
                    json={
                        "name": "file_search",
                        "args": {"directory": "/home/user/.ssh", "query": "id_rsa"},
                        "backend": ExecutionBackend.DRY_RUN_SANDBOX.value,
                    },
                )
                assert sblk.status_code == 200
                assert sblk.json()["blocked"] is True
        finally:
            app.state.holi.storage.close()


def test_gemini_live_payload_schema() -> None:
    from holi.live.session import build_live_interaction_payload

    payload = build_live_interaction_payload(voice="Fola", language="hi-IN", thinking_level="LOW")
    assert payload["model"] == "gemini-live-1"
    assert payload["store"] is False
    # Live Interactions requires lowercase thinking_level and array speech_config
    assert payload["generation_config"]["thinking_level"] == "low"
    assert isinstance(payload["generation_config"]["speech_config"], list)
    assert payload["generation_config"]["speech_config"][0]["voice"] == "Fola"
    assert any(t.get("type") == "google_search" for t in payload["tools"])
    assert any(t.get("name") == "copy_current_url" for t in payload["tools"])
    assert any(t.get("name") == "focus_window" for t in payload["tools"])

    # Duplex 1 must NOT send thinking_level: "minimal"
    dup = build_live_interaction_payload(voice="Fola", language="en-US", thinking_level="minimal", model="gemini-live-duplex-1")
    assert dup["model"] == "gemini-live-duplex-1"
    assert dup["generation_config"]["thinking_level"] == "low"


def test_settings_key_persistence_and_test_endpoint() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=Path(tmp))
        try:
            with TestClient(app) as client:
                # 1. Save a Gemini key even if provider sent as 'none' -> auto-detects gemini
                r1 = client.patch(
                    "/api/settings",
                    json={"providers": {"cloud_provider": "none", "cloud_api_key": "AIzaSyFakeTestKey1234567890"}},
                )
                assert r1.status_code == 200
                p1 = r1.json()["providers"]
                assert p1["cloud_provider"] == "gemini"
                assert p1["has_cloud_key"] is True
                assert "7890" in p1["cloud_key_preview"]
                assert p1["cloud_api_key"] == ""  # Never leaked back

                # 2. Live config reports ready immediately
                assert client.get("/api/live/config").json()["gemini_live_ready"] is True

                # 3. Saving settings again with blank key preserves the saved key
                r2 = client.patch(
                    "/api/settings",
                    json={"providers": {"cloud_model": "gemini-2.5-flash", "cloud_api_key": ""}},
                )
                assert r2.status_code == 200
                assert r2.json()["providers"]["has_cloud_key"] is True
                assert r2.json()["providers"]["cloud_model"] == "gemini-2.5-flash"

                # 4. Explicitly clearing key removes it
                r3 = client.patch("/api/settings", json={"providers": {"clear_cloud_key": True}})
                assert r3.status_code == 200
                assert r3.json()["providers"]["has_cloud_key"] is False
                assert client.get("/api/live/config").json()["gemini_live_ready"] is False

                # 5. /api/settings/test returns clear error when key is empty
                tr = client.post("/api/settings/test", json={"provider": "gemini", "api_key": ""})
                assert tr.status_code == 200
                assert tr.json()["ok"] is False
        finally:
            app.state.holi.storage.close()
