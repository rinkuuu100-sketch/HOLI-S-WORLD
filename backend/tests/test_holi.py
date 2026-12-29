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
    for idx, t in enumerate(payload["tools"]):
        assert t.get("type") in {"google_search", "function"}, f"tools[{idx}] missing valid 'type': {t}"
        if t["type"] == "function":
            assert t.get("name") and t.get("description") and isinstance(t.get("parameters"), dict), f"tools[{idx}] invalid function schema: {t}"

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


def _synth_voice_pcm16_b64(freq_hz: float = 180.0, duration_s: float = 1.2, sr: int = 16000) -> str:
    """Create a harmonic voiced-like 16 kHz mono int16 PCM signal (deterministic for CI)."""
    import base64
    import numpy as np

    t = np.linspace(0.0, duration_s, int(sr * duration_s), endpoint=False, dtype=np.float32)
    sig = (
        0.35 * np.sin(2.0 * np.pi * freq_hz * t)
        + 0.22 * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t)
        + 0.14 * np.sin(2.0 * np.pi * (freq_hz * 3.0) * t)
        + 0.08 * np.sin(2.0 * np.pi * (freq_hz * 5.0) * t)
    )
    # Amplitude modulation mimicking speech syllable envelope
    env = 0.55 + 0.45 * np.sin(2.0 * np.pi * 4.0 * t)
    pcm = np.clip(sig * env * 32767.0, -32768, 32767).astype(np.int16)
    return base64.b64encode(pcm.tobytes()).decode("ascii")


def test_dpi_multi_monitor_coordinate_mapping() -> None:
    from holi.grounding.capture import norm_to_physical_pixel, physical_to_virtual_absolute

    # Single 1080p @ 100% / 125% / 150% / 200% physical resolutions
    for w, h in [(1920, 1080), (2400, 1350), (2880, 1620), (3840, 2160)]:
        rect = {"left": 0, "top": 0, "width": w, "height": h}
        px, py = norm_to_physical_pixel(500, 500, rect)
        assert abs(px - (w // 2)) <= 2
        assert abs(py - (h // 2)) <= 2
        ax, ay = physical_to_virtual_absolute(px, py, rect)
        assert 32000 <= ax <= 33500
        assert 32000 <= ay <= 33500

    # Negative multi-monitor left origin (-1920..1920 => width 3840)
    left_mon = {"left": -1920, "top": 0, "width": 1920, "height": 1080}
    virt = {"left": -1920, "top": 0, "width": 3840, "height": 1080}
    px, py = norm_to_physical_pixel(500, 500, left_mon)
    assert -962 <= px <= -958
    assert 538 <= py <= 542
    ax, ay = physical_to_virtual_absolute(px, py, virt)
    # (-960 - (-1920)) / 3839 * 65535 ~= 16388
    assert 16000 <= ax <= 16800
    assert 32000 <= ay <= 33500


def test_multilingual_auto_payload_and_minimal_thinking() -> None:
    from holi.live.session import build_live_interaction_payload

    auto_p = build_live_interaction_payload(voice="Fola", language="auto")
    assert auto_p["generation_config"]["thinking_level"] == "minimal"
    speech_cfg = auto_p["generation_config"]["speech_config"][0]
    assert speech_cfg["voice"] == "Fola"
    assert "language" not in speech_cfg  # True multilingual auto-detect

    tool_names = {t.get("name") for t in auto_p["tools"] if "name" in t}
    assert "inspect_screen_elements" in tool_names
    assert "click_element" in tool_names


def test_vad_and_speaker_verification_local() -> None:
    import numpy as np
    from holi.voice.security import OwnerSpeakerVerifier, VoiceActivityDetector, pcm16_b64_to_float

    vad = VoiceActivityDetector()
    silence = np.zeros(1600, dtype=np.float32)
    is_sp, _ = vad.is_speech(silence)
    assert is_sp is False

    owner_b64 = _synth_voice_pcm16_b64(freq_hz=165.0)
    owner_audio = pcm16_b64_to_float(owner_b64)
    is_sp_voice, score_voice = vad.is_speech(owner_audio)
    assert is_sp_voice is True and score_voice > 0.2

    other_audio = pcm16_b64_to_float(_synth_voice_pcm16_b64(freq_hz=680.0))

    with tempfile.TemporaryDirectory() as tmp:
        verifier = OwnerSpeakerVerifier(data_dir=Path(tmp), threshold=0.72)
        assert verifier.is_enrolled is False

        # Enroll 3 samples of owner voice
        for _ in range(3):
            res = verifier.add_enrollment_sample(owner_audio)
            assert res["ok"] is True
            assert res["enrolled"] is True

        assert verifier.enrolled_samples_count == 3
        ok_owner, sim_owner = verifier.verify(owner_audio)
        ok_other, sim_other = verifier.verify(other_audio)
        assert ok_owner is True and sim_owner >= 0.95
        assert ok_other is False and sim_other < sim_owner

        verifier.clear_enrollment()
        assert verifier.is_enrolled is False


def test_v4_api_monitor_grounding_voice_and_decoupled_settings() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=Path(tmp))
        try:
            with TestClient(app) as client:
                # 1. Monitor DPI info
                mon = client.get("/api/grounding/monitor")
                assert mon.status_code == 200
                mj = mon.json()
                assert mj["primary"]["width"] > 0 and mj["primary"]["height"] > 0
                assert mj["dpi"] >= 72 and mj["scale_percent"] >= 50

                # 2. Grounded screen inspection + element click via live tool executor
                insp = client.post(
                    "/api/live/tool",
                    json={
                        "name": "inspect_screen_elements",
                        "args": {"query": "save"},
                        "backend": ExecutionBackend.DRY_RUN_SANDBOX.value,
                    },
                )
                assert insp.status_code == 200
                ij = insp.json()
                assert ij["ok"] is True and ij["count"] >= 1
                first_el = ij["elements"][0]

                clk_id = client.post(
                    "/api/live/tool",
                    json={
                        "name": "click_element",
                        "args": {"element_id": first_el["id"]},
                        "backend": ExecutionBackend.DRY_RUN_SANDBOX.value,
                    },
                )
                assert clk_id.status_code == 200
                assert clk_id.json()["ok"] is True

                clk_lbl = client.post(
                    "/api/live/tool",
                    json={
                        "name": "click_element",
                        "args": {"label": first_el["label"]},
                        "backend": ExecutionBackend.DRY_RUN_SANDBOX.value,
                    },
                )
                assert clk_lbl.status_code == 200
                assert clk_lbl.json()["ok"] is True

                # 3. Voice status + enroll + test-verify + clear
                vs = client.get("/api/voice/status")
                assert vs.status_code == 200
                assert vs.json()["speaker"]["enrolled"] is False

                owner_b64 = _synth_voice_pcm16_b64(freq_hz=175.0)
                enr = client.post("/api/voice/enroll/sample", json={"pcm16k_b64": owner_b64})
                assert enr.status_code == 200
                assert enr.json()["ok"] is True and enr.json()["sample_count"] == 1

                tv = client.post("/api/voice/test-verify", json={"pcm16k_b64": owner_b64})
                assert tv.status_code == 200
                assert tv.json()["verified"] is True

                clr = client.delete("/api/voice/enroll")
                assert clr.status_code == 200 and clr.json()["enrolled"] is False

                # 4. UI language strictly decoupled from AI voice language + captions/overlay persistence
                patch_r = client.patch(
                    "/api/settings",
                    json={
                        "app_language": "hi",
                        "live_captions_enabled": False,
                        "hologram_overlay_enabled": True,
                    },
                )
                assert patch_r.status_code == 200
                pj = patch_r.json()
                assert pj["app_language"] == "hi"
                assert pj["providers"]["live_language"] == "auto"
                assert pj["live_captions_enabled"] is False
                assert pj["hologram_overlay_enabled"] is True

                lc = client.get("/api/live/config").json()
                assert lc["default_language"] == "auto"
                assert lc["live_captions_enabled"] is False
                assert lc["hologram_overlay_enabled"] is True
                assert any(x["code"] == "auto" for x in lc["languages"])

                # 5. Diagnose endpoint reports clean JSON when key is missing
                dg = client.get("/api/live/diagnose")
                assert dg.status_code == 200
                assert dg.json()["ok"] is False
                assert dg.json()["step"] == "api_key"
        finally:
            app.state.holi.storage.close()


def test_extract_gemini_rest_error() -> None:
    from holi.live.session import _extract_gemini_rest_error

    msg = _extract_gemini_rest_error(400, '[{"error":{"code":400,"message":"API key not valid."}}]')
    assert "API Key" in msg or "400" in msg
    msg429 = _extract_gemini_rest_error(429, '{"error":{"code":429,"message":"quota exceeded"}}')
    assert "rate limit" in msg429.lower()

