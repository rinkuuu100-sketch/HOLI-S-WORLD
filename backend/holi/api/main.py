"""FastAPI application and WebSocket event stream for Holi (होली)."""

from __future__ import annotations

import asyncio
import platform
import sys
from pathlib import Path
from typing import Any

import psutil
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from holi import __display_name__, __target_platform__, __version__
from holi.agents.orchestrator import HoliOrchestrator
from holi.control.browser_agent import BrowserAgentEngine
from holi.control.code_runner import CodeRunner
from holi.control.desktop_driver import DesktopDriver
from holi.control.sandbox import ExecutionSandboxManager
from holi.core.config import ConfigStore
from holi.core.conversation_store import ConversationMemoryStore
from holi.core.events import EventBus
from holi.core.issue_log import IssueTaskLogStore
from holi.core.llm import UnifiedLLMClient
from holi.core.proactive_guard import ProactiveGuard
from holi.core.rate_limiter import GeminiRateLimiter
from holi.core.task_tracker import BackgroundTaskTracker
from holi.core.models import ExecutionBackend, MemoryEntry, RouterPolicy
from holi.core.safety import SafetyGate, classify_action_risk
from holi.core.models import ModalityLayer
from holi.core.storage import HoliStorage
from holi.grounding.capture import b64_to_image, get_monitor_info
from holi.grounding.som_parser import OmniSetOfMarkParser
from holi.grounding.windows_uia import WindowsUIAInspector
from holi.control.pc_actions import (
    LIVE_PC_TOOL_DECLARATIONS,
    LivePCActionExecutor,
    parse_direct_voice_command,
)
from holi.live.session import (
    CURATED_VOICES,
    DEFAULT_LIVE_MODEL,
    DEFAULT_VOICE,
    SUPPORTED_LIVE_MODELS,
    LiveVoiceBridge,
    create_live_interaction,
)
from holi.voice.security import (
    OwnerSpeakerVerifier,
    VoiceActivityDetector,
    WakeWordEngine,
    pcm16_b64_to_float,
)
from holi.mcp.server import build_mcp_manifest
from holi.workflows.engine import OfflineEvaluator, WorkflowReplayer, compile_run_to_workflow


# Request schemas
class CreateRunRequest(BaseModel):
    goal: str = Field(..., min_length=2, max_length=2000)
    mode: str = "auto"
    router_policy: RouterPolicy | None = None
    backend: ExecutionBackend | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: str  # "approved" | "denied"
    remember: bool = False


class ParseScreenRequest(BaseModel):
    image_b64: str | None = None
    prefer_synthetic: bool = False
    include_uia: bool = True


class CodeExecRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=8000)
    shell: str = "powershell"
    backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX


class BrowserInspectRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=1000)
    backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX


class CompileWorkflowRequest(BaseModel):
    run_id: str
    name: str = ""
    description: str = ""


class ReplayWorkflowRequest(BaseModel):
    variables: dict[str, str] = Field(default_factory=dict)
    backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX


class CreateMemoryRequest(BaseModel):
    title: str
    app_context: str = "windows"
    keywords: str = ""
    playbook: str


class LiveCommandRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS


class LiveToolRequest(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)
    backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS


class LiveSessionRequest(BaseModel):
    voice: str = DEFAULT_VOICE
    language: str = "auto"
    thinking_level: str = "minimal"


class TestConnectionRequest(BaseModel):
    provider: str = "gemini"
    api_key: str = ""
    base_url: str = ""
    model: str = ""


class VoiceSampleRequest(BaseModel):
    pcm16k_b64: str = Field(..., min_length=4)


class HoliAppContext:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.config_store = ConfigStore(data_dir=data_dir)
        cfg = self.config_store.config
        self.storage = HoliStorage(self.config_store.data_dir / "holi.db")
        self.event_bus = EventBus()
        self.safety_gate = SafetyGate()
        self.llm = UnifiedLLMClient(cfg)
        self.uia = WindowsUIAInspector()
        self.parser = OmniSetOfMarkParser(uia=self.uia, omniparser_endpoint=cfg.omniparser_endpoint)
        self.driver = DesktopDriver(
            smooth_mouse=cfg.smooth_mouse_enabled,
            duration_ms=cfg.mouse_duration_ms,
            use_nut_bridge=cfg.use_nut_bridge,
            nut_bridge_url=cfg.nut_bridge_url,
        )
        self.task_tracker = BackgroundTaskTracker(data_dir=self.config_store.data_dir)
        self.rate_limiter = GeminiRateLimiter(
            data_dir=self.config_store.data_dir,
            rpm_limit=cfg.gemini_rpm_limit,
            rpd_limit=cfg.gemini_rpd_limit,
        )
        self.conversation_store = ConversationMemoryStore(data_dir=self.config_store.data_dir)
        self.code_runner = CodeRunner(task_tracker=self.task_tracker)
        self.browser = BrowserAgentEngine()
        self.sandbox = ExecutionSandboxManager(cfg)
        self.vad = VoiceActivityDetector(silero_onnx_path=cfg.silero_vad_onnx_path)
        self.speaker_verifier = OwnerSpeakerVerifier(
            data_dir=self.config_store.data_dir,
            model_path=cfg.speaker_model_path,
            threshold=cfg.speaker_threshold,
        )
        self.wake_word = WakeWordEngine(
            model_name=cfg.wake_word_model,
            custom_onnx_path=cfg.custom_wake_word_path,
        )
        self.issue_log = IssueTaskLogStore(data_dir=self.config_store.data_dir)
        self.proactive_guard = ProactiveGuard(
            data_dir=self.config_store.data_dir,
            issue_log=self.issue_log,
            task_tracker=self.task_tracker,
            rate_limiter=self.rate_limiter,
            conversation_store=self.conversation_store,
            config_store=self.config_store,
        )
        self.pc_executor = LivePCActionExecutor(
            self.driver,
            self.code_runner,
            self.safety_gate,
            parser=self.parser,
            issue_log=self.issue_log,
            conversation_store=self.conversation_store,
            task_tracker=self.task_tracker,
            config_store=self.config_store,
            proactive_guard=self.proactive_guard,
        )
        self.live_bridge = LiveVoiceBridge(
            self.pc_executor,
            vad=self.vad,
            speaker_verifier=self.speaker_verifier,
            wake_word=self.wake_word,
            rate_limiter=self.rate_limiter,
            conversation_store=self.conversation_store,
            proactive_guard=self.proactive_guard,
        )
        self.replayer = WorkflowReplayer(self.storage, self.parser, self.driver, self.code_runner, self.browser)
        self.evaluator = OfflineEvaluator(self.storage, self.parser, self.browser)
        self.orchestrator = HoliOrchestrator(
            config_store=self.config_store,
            storage=self.storage,
            event_bus=self.event_bus,
            safety_gate=self.safety_gate,
            llm=self.llm,
            uia=self.uia,
            parser=self.parser,
            driver=self.driver,
            code_runner=self.code_runner,
            browser=self.browser,
            sandbox=self.sandbox,
        )
        # v4.13.0 Unified Intelligence, Memory, Notes, Sync, Dictation & Power Suite
        from holi.core.assistant import PersonalAssistantManager
        from holi.core.context_awareness import ContextAwarenessBroker
        from holi.core.conversation_state import ConversationStateTracker
        from holi.core.drive_sync import DriveSyncManager
        from holi.core.emotional_intelligence import EmotionalIntelligenceEngine
        from holi.core.learning_engine import LearningEngine
        from holi.core.long_term_memory import LongTermMemoryStore
        from holi.core.notes_store import NotesStore
        from holi.core.personality import PersonalityManager
        from holi.core.power_suite import PowerSuiteStore
        from holi.core.undo_hub import UndoHub
        from holi.voice.dictation import DictationEngine

        db_path = self.config_store.data_dir / "holi.db"
        self.undo_hub = UndoHub(db_path)
        self.undo_hub.register_handler(
            "settings",
            lambda before: {"ok": bool(self.config_store.apply_patch(before))} if isinstance(before, dict) else {"ok": False},
        )
        self.ltm = LongTermMemoryStore(db_path)
        self.notes_store = NotesStore(db_path, attachments_dir=self.config_store.data_dir / "note_attachments", undo_hub=self.undo_hub)
        self.drive_sync = DriveSyncManager(self.config_store.data_dir, self.storage, self.ltm, self.notes_store, self.config_store)
        self.ltm.register_on_change(self.drive_sync.schedule_debounced_sync)
        self.notes_store.register_on_change(self.drive_sync.schedule_debounced_sync)
        self.ei = EmotionalIntelligenceEngine(db_path)
        self.context_broker = ContextAwarenessBroker(db_path, config_store=self.config_store, storage=self.storage, uia=self.uia)
        self.conversation_state = ConversationStateTracker()
        self.personality = PersonalityManager(db_path, config_store=self.config_store, storage=self.storage)
        self.assistant = PersonalAssistantManager(db_path, context_broker=self.context_broker, notes_store=self.notes_store, undo_hub=self.undo_hub)
        self.learning = LearningEngine(db_path, undo_hub=self.undo_hub)
        self.dictation = DictationEngine(db_path)
        self.power = PowerSuiteStore(
            db_path, self.config_store.data_dir, config_store=self.config_store,
            assistant=self.assistant, notes_store=self.notes_store, ltm=self.ltm,
            drive_sync=self.drive_sync, undo_hub=self.undo_hub,
        )

    def refresh_config_dependents(self) -> None:
        cfg = self.config_store.config
        self.llm.update_config(cfg)
        self.parser.set_endpoint(cfg.omniparser_endpoint)
        self.driver.smooth_mouse = cfg.smooth_mouse_enabled
        self.driver.duration_ms = cfg.mouse_duration_ms
        self.driver.use_nut_bridge = cfg.use_nut_bridge
        self.driver.nut_bridge_url = cfg.nut_bridge_url
        self.sandbox.update_config(cfg)
        self.rate_limiter.update_limits(cfg.gemini_rpm_limit, cfg.gemini_rpd_limit)
        self.speaker_verifier.update_settings(
            model_path=cfg.speaker_model_path,
            threshold=cfg.speaker_threshold,
        )
        self.wake_word.update_settings(
            model_name=cfg.wake_word_model,
            custom_onnx_path=cfg.custom_wake_word_path,
        )

    def close(self) -> None:
        """Close all SQLite WAL handles and background timers cleanly (prevents WinError 32 on Windows)."""
        if getattr(self, "drive_sync", None) is not None:
            t = getattr(self.drive_sync, "_debounce_timer", None)
            if t is not None:
                try:
                    t.cancel()
                except Exception:
                    pass
        for attr in (
            "power",
            "dictation",
            "learning",
            "assistant",
            "personality",
            "context_broker",
            "ei",
            "notes_store",
            "ltm",
            "undo_hub",
            "storage",
        ):
            obj = getattr(self, attr, None)
            if obj is not None and hasattr(obj, "close"):
                try:
                    obj.close()
                except Exception:
                    pass


def create_app(data_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Holi (होली) Computer-Use Agent API", version=__version__)
    ctx = HoliAppContext(data_dir=data_dir)
    app.state.holi = ctx

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from holi.api.routes_intelligence import create_intelligence_router
    from holi.api.routes_notes_and_power import create_notes_and_power_router
    from holi.api.routes_v413 import create_v413_router

    app.include_router(create_v413_router(ctx))
    app.include_router(create_intelligence_router(ctx))
    app.include_router(create_notes_and_power_router(ctx))

    @app.get("/api/status")
    async def get_status() -> dict[str, Any]:
        cfg = ctx.config_store.config
        mem = psutil.virtual_memory()
        return {
            "app_name": __display_name__,
            "version": __version__,
            "target_platform": __target_platform__,
            "host_platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
            "python_version": sys.version.split()[0],
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": mem.percent,
            "is_killed": ctx.safety_gate.is_killed(),
            "uia_live": ctx.uia.available,
            "llm_cloud_ready": ctx.llm.has_cloud_key(),
            "llm_local_ready": ctx.llm.has_local_endpoint(),
            "default_backend": cfg.default_backend.value,
            "default_router_policy": cfg.default_router_policy.value,
            "app_language": cfg.app_language,
            "backends": ctx.sandbox.list_backends(),
            "counts": {
                "runs": len(ctx.storage.list_runs(limit=100)),
                "workflows": len(ctx.storage.list_workflows()),
                "memories": len(ctx.storage.list_memories()),
                "receipts": len(ctx.storage.list_receipts(limit=200)),
                "evals": len(ctx.storage.list_evals()),
                "issue_log_open": ctx.issue_log.stats()["open"],
            },
            "sources_synthesized": 14,
        }

    # Config
    @app.get("/api/settings")
    async def get_settings() -> dict[str, Any]:
        return ctx.config_store.public_dict()

    @app.patch("/api/settings")
    async def update_settings(patch: dict[str, Any]) -> dict[str, Any]:
        ctx.config_store.apply_patch(patch)
        ctx.refresh_config_dependents()
        return ctx.config_store.public_dict()

    @app.post("/api/settings/test")
    async def test_connection(req: TestConnectionRequest) -> dict[str, Any]:
        import time
        import httpx

        t0 = time.perf_counter()
        p = ctx.config_store.config.providers
        provider = (req.provider or p.cloud_provider or "gemini").lower()
        key = (req.api_key or "").strip()
        if not key or key.startswith("***") or "•••" in key:
            key = p.local_api_key if provider == "ollama" else p.cloud_api_key
        key = (key or "").strip()

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                if provider == "gemini":
                    if not key:
                        return {"ok": False, "error": "Gemini API Key खाली है। पहले key पेस्ट करें।"}
                    r = await client.get(
                        "https://generativelanguage.googleapis.com/v1beta/models",
                        params={"key": key, "pageSize": 50},
                    )
                    if r.status_code != 200:
                        return {
                            "ok": False,
                            "status_code": r.status_code,
                            "error": f"Gemini HTTP {r.status_code}: API Key गलत या अस्वीकार हुई।",
                        }
                    data = r.json()
                    models = sorted(
                        {
                            str(m.get("name", "")).replace("models/", "")
                            for m in data.get("models", [])
                            if m.get("name")
                        }
                    )
                    # Put recommended live & fast models at top
                    priority = ["gemini-live-1", "gemini-live-duplex-1", "gemini-2.5-flash", "gemini-2.5-pro", "gemini-3.8-flash"]
                    ordered = [m for m in priority if m in models] + [m for m in models if m not in priority]
                    if "gemini-live-1" not in ordered:
                        ordered.insert(0, "gemini-live-1")
                    return {
                        "ok": True,
                        "provider": "gemini",
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "models": ordered[:40],
                        "message": f"Connected! {len(ordered)} Gemini models ready.",
                    }

                if provider == "openai":
                    if not key:
                        return {"ok": False, "error": "OpenAI API Key खाली है।"}
                    url = (req.base_url or p.cloud_base_url or "https://api.openai.com/v1").rstrip("/") + "/models"
                    r = await client.get(url, headers={"Authorization": f"Bearer {key}"})
                    if r.status_code != 200:
                        return {"ok": False, "status_code": r.status_code, "error": f"OpenAI HTTP {r.status_code}"}
                    models = sorted([str(m.get("id", "")) for m in r.json().get("data", []) if m.get("id")])
                    return {
                        "ok": True,
                        "provider": "openai",
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "models": models[:40],
                        "message": f"Connected! {len(models)} OpenAI models ready.",
                    }

                if provider == "anthropic":
                    if not key:
                        return {"ok": False, "error": "Anthropic API Key खाली है।"}
                    r = await client.get(
                        "https://api.anthropic.com/v1/models",
                        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                    )
                    if r.status_code != 200:
                        return {"ok": False, "status_code": r.status_code, "error": f"Anthropic HTTP {r.status_code}"}
                    models = [str(m.get("id", "")) for m in r.json().get("data", []) if m.get("id")]
                    return {
                        "ok": True,
                        "provider": "anthropic",
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "models": models[:30],
                        "message": f"Connected! {len(models)} Anthropic models ready.",
                    }

                if provider in {"ollama", "local", "custom"}:
                    base = (req.base_url or p.local_base_url or "http://127.0.0.1:11434/v1").rstrip("/")
                    r = await client.get(f"{base}/models", headers={"Authorization": f"Bearer {key or 'ollama'}"})
                    if r.status_code != 200:
                        return {"ok": False, "status_code": r.status_code, "error": f"Endpoint HTTP {r.status_code}"}
                    models = [str(m.get("id", "")) for m in r.json().get("data", []) if m.get("id")]
                    return {
                        "ok": True,
                        "provider": provider,
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "models": models[:30],
                        "message": f"Connected! {len(models)} models ready.",
                    }

                return {"ok": False, "error": f"Unsupported provider: {provider}"}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:220]}

    # Runs & Orchestration
    @app.get("/api/runs")
    async def list_runs() -> list[dict[str, Any]]:
        return [r.model_dump() for r in ctx.storage.list_runs(limit=40)]

    @app.post("/api/runs")
    async def create_run(req: CreateRunRequest) -> dict[str, Any]:
        run = await ctx.orchestrator.start_run(
            goal=req.goal,
            mode=req.mode,
            router_policy=req.router_policy,
            backend=req.backend,
        )
        return run.model_dump()

    @app.get("/api/runs/{run_id}")
    async def get_run(run_id: str) -> dict[str, Any]:
        run = ctx.orchestrator.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        return run.model_dump()

    @app.post("/api/runs/{run_id}/pause")
    async def pause_run(run_id: str) -> dict[str, Any]:
        run = await ctx.orchestrator.pause_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Active run not found")
        return run.model_dump()

    @app.post("/api/runs/{run_id}/resume")
    async def resume_run(run_id: str) -> dict[str, Any]:
        run = await ctx.orchestrator.resume_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Active run not found")
        return run.model_dump()

    @app.post("/api/approvals/{approval_id}")
    async def decide_approval(approval_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
        ok = await ctx.orchestrator.resolve_approval(approval_id, req.decision, req.remember)
        if not ok:
            raise HTTPException(status_code=404, detail="Approval request not found")
        return {"ok": True, "decision": req.decision}

    @app.post("/api/safety/kill")
    async def emergency_kill() -> dict[str, Any]:
        await ctx.orchestrator.stop_all()
        return {"killed": True}

    @app.post("/api/safety/reset")
    async def reset_kill() -> dict[str, Any]:
        ctx.safety_gate.reset_kill()
        return {"killed": False}

    # Grounding (OmniParser SoM + UFO3 UIA)
    @app.get("/api/grounding/windows")
    async def list_windows() -> dict[str, Any]:
        return {"windows": ctx.uia.list_windows(), "uia_live": ctx.uia.available}

    @app.get("/api/grounding/monitor")
    async def grounding_monitor() -> dict[str, Any]:
        return get_monitor_info()

    @app.post("/api/grounding/parse")
    async def parse_screen(req: ParseScreenRequest) -> dict[str, Any]:
        img = b64_to_image(req.image_b64) if req.image_b64 else None
        parsed = await ctx.parser.parse(
            image=img,
            prefer_synthetic=req.prefer_synthetic,
            include_uia=req.include_uia,
        )
        return parsed.model_dump()

    # Local Voice Security (100% offline VAD + Owner Speaker Verification + OpenWakeWord)
    @app.get("/api/voice/status")
    async def voice_status() -> dict[str, Any]:
        cfg = ctx.config_store.config
        sp = ctx.speaker_verifier.status()
        sp["enabled"] = bool(cfg.speaker_verification_enabled)
        ww = ctx.wake_word.status()
        ww["enabled"] = bool(cfg.wake_word_enabled)
        return {
            "vad": {"backend": ctx.vad.backend, "threshold": ctx.vad.threshold},
            "speaker": sp,
            "wake_word": ww,
            "live_captions_enabled": bool(cfg.live_captions_enabled),
            "hologram_overlay_enabled": bool(cfg.hologram_overlay_enabled),
        }

    @app.post("/api/voice/enroll/sample")
    async def voice_enroll_sample(req: VoiceSampleRequest) -> dict[str, Any]:
        try:
            audio = pcm16_b64_to_float(req.pcm16k_b64)
        except Exception as exc:
            return {"ok": False, "error": f"Invalid PCM audio: {exc}"}
        return ctx.speaker_verifier.add_enrollment_sample(audio)

    @app.delete("/api/voice/enroll")
    async def voice_enroll_clear() -> dict[str, Any]:
        ctx.speaker_verifier.clear_enrollment()
        return {"ok": True, "enrolled": False}

    @app.post("/api/voice/test-verify")
    async def voice_test_verify(req: VoiceSampleRequest) -> dict[str, Any]:
        try:
            audio = pcm16_b64_to_float(req.pcm16k_b64)
        except Exception as exc:
            return {"ok": False, "error": f"Invalid PCM audio: {exc}"}
        is_speech, vad_score = ctx.vad.is_speech(audio)
        verified, similarity = ctx.speaker_verifier.verify(audio)
        return {
            "ok": True,
            "is_speech": is_speech,
            "vad_score": vad_score,
            "verified": verified,
            "similarity": similarity,
            "threshold": ctx.speaker_verifier.threshold,
            "enrolled": ctx.speaker_verifier.is_enrolled,
        }

    # Code Execution (Open Interpreter style)
    @app.post("/api/code/classify")
    async def classify_code(req: CodeExecRequest) -> dict[str, Any]:
        risk = classify_action_risk(ModalityLayer.CODE, "run_code", {"command": req.command})
        return {"risk_level": risk.value, "shell": req.shell}

    @app.post("/api/code/exec")
    async def exec_code(req: CodeExecRequest) -> dict[str, Any]:
        res = await ctx.code_runner.execute(command=req.command, shell=req.shell, backend=req.backend)
        return res

    # Browser Agent (browser-use + resilient selector strategy)
    @app.post("/api/browser/inspect")
    async def inspect_browser(req: BrowserInspectRequest) -> dict[str, Any]:
        return await ctx.browser.inspect_url(url=req.url, backend=req.backend)

    # Workflows & Receipts (OpenAdapt + OpenCUA)
    @app.get("/api/workflows")
    async def list_workflows() -> list[dict[str, Any]]:
        return [w.model_dump() for w in ctx.storage.list_workflows()]

    @app.post("/api/workflows/compile")
    async def compile_workflow(req: CompileWorkflowRequest) -> dict[str, Any]:
        run = ctx.orchestrator.get_run(req.run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Source run not found")
        wf = compile_run_to_workflow(run, req.name, req.description)
        ctx.storage.save_workflow(wf)
        return wf.model_dump()

    @app.post("/api/workflows/{wf_id}/replay")
    async def replay_workflow(wf_id: str, req: ReplayWorkflowRequest) -> dict[str, Any]:
        wf = ctx.storage.get_workflow(wf_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return await ctx.replayer.replay(wf, variables=req.variables, backend=req.backend)

    @app.delete("/api/workflows/{wf_id}")
    async def delete_workflow(wf_id: str) -> dict[str, Any]:
        deleted = ctx.storage.delete_workflow(wf_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return {"deleted": True}

    @app.get("/api/receipts")
    async def list_receipts(workflow_id: str | None = None) -> list[dict[str, Any]]:
        return [r.model_dump() for r in ctx.storage.list_receipts(workflow_id=workflow_id, limit=100)]

    # Memory (Agent S Knowledge Base)
    @app.get("/api/memory")
    async def list_memory(q: str = "") -> list[dict[str, Any]]:
        return [m.model_dump() for m in ctx.storage.list_memories(query=q)]

    @app.post("/api/memory")
    async def add_memory(req: CreateMemoryRequest) -> dict[str, Any]:
        entry = MemoryEntry(
            title=req.title,
            app_context=req.app_context,
            keywords=req.keywords,
            playbook=req.playbook,
        )
        ctx.storage.save_memory(entry)
        return entry.model_dump()

    # Benchmarks / Eval (OpenCUA AgentNetBench style)
    @app.get("/api/eval")
    async def list_evals() -> list[dict[str, Any]]:
        return [e.model_dump() for e in ctx.storage.list_evals()]

    @app.post("/api/eval/run")
    async def run_eval() -> dict[str, Any]:
        res = await ctx.evaluator.run_benchmark()
        return res.model_dump()

    # MCP Tool Manifest
    @app.get("/api/mcp/tools")
    async def mcp_tools() -> dict[str, Any]:
        return build_mcp_manifest(ctx.storage)

    # Live Voice + Real Windows PC Control (Gemini Live 1 + Instant Hindi/English Parser)
    def _resolve_gemini_key() -> str:
        p = ctx.config_store.config.providers
        raw = p.cloud_api_key.strip()
        if raw and (p.cloud_provider == "gemini" or raw.startswith("AIza")):
            return raw
        import os

        return os.environ.get("GEMINI_API_KEY", "").strip()

    @app.get("/api/live/config")
    async def live_config() -> dict[str, Any]:
        cfg = ctx.config_store.config
        p = cfg.providers
        key = _resolve_gemini_key()
        return {
            "gemini_live_ready": bool(key),
            "model": p.live_model or DEFAULT_LIVE_MODEL,
            "models": SUPPORTED_LIVE_MODELS,
            "default_voice": p.live_voice or DEFAULT_VOICE,
            "default_language": p.live_language or "auto",
            "default_backend": cfg.default_backend.value,
            "live_captions_enabled": bool(cfg.live_captions_enabled),
            "hologram_overlay_enabled": bool(cfg.hologram_overlay_enabled),
            "speaker_verification_enabled": bool(cfg.speaker_verification_enabled),
            "speaker_enrolled": ctx.speaker_verifier.is_enrolled,
            "wake_word_enabled": bool(cfg.wake_word_enabled),
            "voices": [v[0] for v in CURATED_VOICES],
            "voice_options": [{"name": n, "style": s} for n, s in CURATED_VOICES],
            "languages": [
                {"code": "auto", "label": "Auto-Detect (All Languages)"},
                {"code": "hi-IN", "label": "हिन्दी / Hinglish (India)"},
                {"code": "en-IN", "label": "English (India)"},
                {"code": "en-US", "label": "English (US)"},
            ],
            "tools": [t["name"] for t in LIVE_PC_TOOL_DECLARATIONS],
            "tool_count": len(LIVE_PC_TOOL_DECLARATIONS),
        }

    @app.get("/api/live/diagnose")
    async def live_diagnose() -> dict[str, Any]:
        from holi.live.session import _create_interaction_rest, build_live_interaction_payload

        key = _resolve_gemini_key()
        p = ctx.config_store.config.providers
        if not key:
            return {"ok": False, "step": "api_key", "error": "No Gemini API key saved in Settings."}
        try:
            payload = build_live_interaction_payload(
                voice=p.live_voice or DEFAULT_VOICE,
                language=p.live_language or "auto",
                thinking_level="minimal",
                model=p.live_model or DEFAULT_LIVE_MODEL,
            )
            iid, ms = await _create_interaction_rest(api_key=key, payload=payload, timeout_s=10.0)
            return {
                "ok": True,
                "step": "interactions_create",
                "model": payload["model"],
                "interaction_id": iid[:24] + "...",
                "elapsed_ms": ms,
                "message": f"Session created OK in {ms} ms!",
            }
        except Exception as exc:
            return {
                "ok": False,
                "step": "interactions_create",
                "model": p.live_model or DEFAULT_LIVE_MODEL,
                "error": f"{type(exc).__name__}: {str(exc)[:260]}",
            }

    @app.post("/api/live/session")
    async def live_create_session(req: LiveSessionRequest) -> dict[str, Any]:
        key = _resolve_gemini_key()
        if not key:
            raise HTTPException(
                status_code=400,
                detail="Gemini API key not set. Add it under Settings (or the Live tab) to start Gemini Live 1 voice.",
            )
        try:
            return await create_live_interaction(
                api_key=key,
                voice=req.voice,
                language=req.language,
                thinking_level=req.thinking_level,
                mint_auth_token=True,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Gemini Live API error: {exc}")

    @app.post("/api/live/tool")
    async def live_run_tool(req: LiveToolRequest) -> dict[str, Any]:
        res = await ctx.pc_executor.execute_tool(req.name, req.args, backend=req.backend)
        await ctx.event_bus.emit("live_action", {"name": req.name, "args": req.args, "result": res})
        return res

    @app.post("/api/live/command")
    async def live_quick_command(req: LiveCommandRequest) -> dict[str, Any]:
        tool_name, args, reply = parse_direct_voice_command(req.text)
        if tool_name is None:
            return {
                "matched": False,
                "tool": None,
                "reply": reply,
                "result": None,
            }
        res = await ctx.pc_executor.execute_tool(tool_name, args, backend=req.backend)
        await ctx.event_bus.emit("live_action", {"name": tool_name, "args": args, "result": res})
        final_reply = reply if res.get("ok", False) else f"माफ़ करना, यह काम नहीं हो पाया: {res.get('error', 'unknown error')}"
        if tool_name == "copy_current_url" and res.get("clipboard"):
            final_reply = f"हाँ, लिंक कॉपी कर लिया है: {str(res['clipboard'])[:80]}"
        elif tool_name == "list_windows" and res.get("windows"):
            final_reply = "खुली हुई विंडो: " + ", ".join(res["windows"][:6])
        return {
            "matched": True,
            "tool": tool_name,
            "args": args,
            "reply": final_reply,
            "result": res,
        }

    @app.post("/api/images/generate")
    async def api_generate_caption_image(body: dict[str, Any]) -> dict[str, Any]:
        prompt = str(body.get("prompt") or "").strip()
        aspect_ratio = str(body.get("aspect_ratio") or "1:1").strip() or "1:1"
        if not prompt:
            raise HTTPException(status_code=400, detail="prompt is required")
        api_key = (ctx.config_store.config.providers.cloud_api_key or "").strip()
        if not api_key:
            return {"ok": False, "error": "Add your Google AI Studio API Key in Settings to generate images."}
        from holi.control.pc_actions import _generate_gemini_image
        return await _generate_gemini_image(api_key=api_key, prompt=prompt, aspect_ratio=aspect_ratio)

    @app.websocket("/api/live/ws")
    async def live_voice_ws(websocket: WebSocket) -> None:
        await websocket.accept()
        qp = websocket.query_params
        cfg = ctx.config_store.config
        voice = qp.get("voice", DEFAULT_VOICE)
        language = qp.get("language", "auto")
        model = qp.get("model", DEFAULT_LIVE_MODEL)
        thinking_level = qp.get("thinking", "minimal")
        raw_backend = qp.get("backend", ExecutionBackend.LOCAL_WINDOWS.value)
        share_screen = qp.get("screen", "0") in {"1", "true", "yes"}
        speaker_verify_enabled = (
            qp.get("speaker_verify", "1" if cfg.speaker_verification_enabled else "0") in {"1", "true", "yes"}
        )
        wake_word_enabled = (
            qp.get("wake_word", "1" if cfg.wake_word_enabled else "0") in {"1", "true", "yes"}
        )
        try:
            backend = ExecutionBackend(raw_backend)
        except ValueError:
            backend = ExecutionBackend.LOCAL_WINDOWS
        key = _resolve_gemini_key()
        try:
            await ctx.live_bridge.handle_client_ws(
                client_ws=websocket,
                api_key=key,
                voice=voice,
                language=language,
                backend=backend,
                share_screen=share_screen,
                model=model,
                thinking_level=thinking_level,
                speaker_verify_enabled=speaker_verify_enabled,
                wake_word_enabled=wake_word_enabled,
            )
        except Exception as exc:
            try:
                ctx.issue_log.record_entry(
                    title="Live voice WebSocket error",
                    details=str(exc)[:1000],
                    kind="issue",
                    severity="high",
                    source="auto_live_session",
                    context={"endpoint": "/api/live/ws", "model": model},
                )
            except Exception:
                pass
            try:
                await websocket.send_json(
                    {"type": "error", "code": "backend_error", "message": f"Backend error: {str(exc)[:220]}"}
                )
            except Exception:
                pass
            try:
                await websocket.close(code=1011)
            except Exception:
                pass

    # Automated Issue & Task Log (full history retrieval + external API JSON/Markdown access, LOG-0045)
    @app.get("/api/issue-log")
    async def list_issue_log(kind: str = "", status: str = "", limit: int = 2000) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "entries": ctx.issue_log.list_entries(kind=kind, status=status, limit=max(1, min(2000, limit))),
            "stats": ctx.issue_log.stats(),
        }

    @app.get("/api/issue-log/history")
    async def full_issue_log_history() -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "app_version": __version__,
            "entries": ctx.issue_log.list_entries(kind="all", status="all", limit=2000),
            "stats": ctx.issue_log.stats(),
            "background_tasks": ctx.task_tracker.list_tasks(status="all", limit=120),
            "quota": ctx.rate_limiter.status(),
        }

    @app.get("/api/issue-log/export")
    async def export_issue_log(status: str = "", format: str = "markdown") -> dict[str, Any]:
        fmt = (format or "markdown").strip().lower()
        if fmt == "json":
            return {
                "schema_version": "1.0",
                "format": "json",
                "entries": ctx.issue_log.list_entries(status=status, limit=2000),
                "stats": ctx.issue_log.stats(),
            }
        return {
            "format": "markdown",
            "markdown": ctx.issue_log.export_markdown(status=status),
            "stats": ctx.issue_log.stats(),
        }

    # Background Task Progress Tracker (LOG-0041)
    @app.get("/api/tasks")
    async def list_background_tasks(status: str = "", limit: int = 80) -> dict[str, Any]:
        return {"tasks": ctx.task_tracker.list_tasks(status=status, limit=max(1, min(200, limit)))}

    @app.delete("/api/tasks")
    async def clear_background_tasks() -> dict[str, Any]:
        return {"ok": True, "removed": ctx.task_tracker.clear_finished()}

    # Proactive Issue Prediction & Preventive Guardrails (LOG-0046)
    @app.get("/api/proactive/predictions")
    async def get_proactive_predictions(include_dismissed: int = 0) -> dict[str, Any]:
        return ctx.proactive_guard.analyze(include_dismissed=bool(include_dismissed))

    @app.post("/api/proactive/prevent")
    async def apply_proactive_prevention(body: dict[str, Any]) -> dict[str, Any]:
        action_id = str(body.get("action_id", "")).strip()
        prediction_id = str(body.get("prediction_id", "")).strip()
        res = ctx.proactive_guard.apply_prevention(action_id, prediction_id=prediction_id)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Preventive action failed"))
        return res

    @app.post("/api/proactive/dismiss")
    async def dismiss_proactive_prediction(body: dict[str, Any]) -> dict[str, Any]:
        prediction_id = str(body.get("prediction_id", "")).strip()
        res = ctx.proactive_guard.dismiss_prediction(prediction_id)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Missing prediction_id"))
        return res

    @app.post("/api/proactive/reset-dismissed")
    async def reset_proactive_dismissed() -> dict[str, Any]:
        return ctx.proactive_guard.reset_dismissed()

    # Gemini API RPM/RPD Quota Tracker (LOG-0018, LOG-0019, LOG-0020)
    @app.get("/api/quota")
    async def get_gemini_quota() -> dict[str, Any]:
        return ctx.rate_limiter.status()

    # Persistent Conversation Memory across restarts (LOG-0016, LOG-0003)
    @app.get("/api/conversation")
    async def get_conversation(limit: int = 40) -> dict[str, Any]:
        return {"turns": ctx.conversation_store.recent_turns(limit=max(1, min(120, limit)))}

    @app.post("/api/conversation")
    async def append_conversation(body: dict[str, Any]) -> dict[str, Any]:
        entry = ctx.conversation_store.append_turn(str(body.get("role", "user")), str(body.get("text", "")))
        return {"ok": entry is not None, "entry": entry}

    @app.delete("/api/conversation")
    async def clear_conversation() -> dict[str, Any]:
        return {"ok": True, "cleared": ctx.conversation_store.clear()}

    # Fast Clipboard Sync (LOG-0008)
    @app.get("/api/clipboard")
    async def api_get_clipboard() -> dict[str, Any]:
        from holi.control.pc_actions import win32_get_clipboard

        return {"ok": True, "text": win32_get_clipboard() if sys.platform == "win32" else ""}

    @app.post("/api/clipboard")
    async def api_set_clipboard(body: dict[str, Any]) -> dict[str, Any]:
        from holi.control.pc_actions import win32_set_clipboard

        text = str(body.get("text", ""))
        ok = win32_set_clipboard(text) if sys.platform == "win32" else True
        return {"ok": ok, "length": len(text)}

    # Background Auto-Update Check (LOG-0009)
    @app.get("/api/updates/check")
    async def check_updates() -> dict[str, Any]:
        import httpx

        def _parse_ver(v: str) -> tuple[int, ...]:
            parts = []
            for p in v.lstrip("vV").split("."):
                try:
                    parts.append(int(p))
                except Exception:
                    parts.append(0)
            return tuple(parts)

        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(
                    "https://api.github.com/repos/rinkuuu100-sketch/oneblended/releases/latest",
                    headers={"Accept": "application/vnd.github+json"},
                )
            if r.status_code != 200:
                return {"ok": False, "offline": True, "current_version": __version__, "error": f"GitHub HTTP {r.status_code}"}
            data = r.json()
            latest = str(data.get("tag_name") or __version__).lstrip("vV")
            has_update = _parse_ver(latest) > _parse_ver(__version__)
            return {
                "ok": True,
                "current_version": __version__,
                "latest_version": latest,
                "update_available": has_update,
                "release_url": str(data.get("html_url") or ""),
            }
        except Exception as exc:
            return {"ok": False, "offline": True, "current_version": __version__, "error": str(exc)[:180]}

    @app.post("/api/issue-log")
    async def add_issue_log(body: dict[str, Any]) -> dict[str, Any]:
        title = str(body.get("title", "")).strip()
        if not title:
            raise HTTPException(status_code=400, detail="title is required")
        entry = ctx.issue_log.record_entry(
            title=title,
            details=str(body.get("details", "")),
            kind=str(body.get("kind", "upgrade")),
            severity=str(body.get("severity", "medium")),
            source=str(body.get("source", "manual")),
            context=body.get("context") if isinstance(body.get("context"), dict) else None,
        )
        return {"ok": True, "entry": entry, "stats": ctx.issue_log.stats()}

    @app.patch("/api/issue-log/{entry_id}")
    async def patch_issue_log(entry_id: str, body: dict[str, Any]) -> dict[str, Any]:
        updated = ctx.issue_log.update_status(
            entry_id=entry_id,
            status=str(body.get("status", "open")),
            note=str(body.get("note", "")),
        )
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Log entry not found or invalid status: {entry_id}")
        return {"ok": True, "entry": updated, "stats": ctx.issue_log.stats()}

    @app.delete("/api/issue-log/{entry_id}")
    async def delete_issue_log_entry(entry_id: str) -> dict[str, Any]:
        removed = ctx.issue_log.delete_entry(entry_id)
        if not removed:
            raise HTTPException(status_code=404, detail=f"Log entry not found: {entry_id}")
        return {"ok": True, "stats": ctx.issue_log.stats()}

    @app.delete("/api/issue-log")
    async def clear_issue_log(resolved_only: int = 1) -> dict[str, Any]:
        removed = ctx.issue_log.clear_entries(resolved_only=bool(resolved_only))
        return {"ok": True, "removed": removed, "stats": ctx.issue_log.stats()}


    # WebSocket Event Stream
    @app.websocket("/api/ws")
    async def ws_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        queue = ctx.event_bus.subscribe()
        try:
            await websocket.send_json({"type": "connected", "payload": {"app": __display_name__, "version": __version__}})
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    await websocket.send_json(msg)
                except asyncio.TimeoutError:
                    await websocket.send_json({"type": "heartbeat", "payload": {}})
        except WebSocketDisconnect:
            pass
        finally:
            ctx.event_bus.unsubscribe(queue)

    # Optionally serve built frontend static assets (for standalone web/PyInstaller mode)
    dist_dir = Path(__file__).resolve().parents[3] / "desktop" / "dist"
    if dist_dir.exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str) -> Any:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found")
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
