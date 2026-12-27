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
from holi.core.events import EventBus
from holi.core.llm import UnifiedLLMClient
from holi.core.models import ExecutionBackend, MemoryEntry, RouterPolicy
from holi.core.safety import SafetyGate, classify_action_risk
from holi.core.models import ModalityLayer
from holi.core.storage import HoliStorage
from holi.grounding.capture import b64_to_image
from holi.grounding.som_parser import OmniSetOfMarkParser
from holi.grounding.windows_uia import WindowsUIAInspector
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
        self.code_runner = CodeRunner()
        self.browser = BrowserAgentEngine()
        self.sandbox = ExecutionSandboxManager(cfg)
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

    def refresh_config_dependents(self) -> None:
        cfg = self.config_store.config
        self.llm.update_config(cfg)
        self.parser.set_endpoint(cfg.omniparser_endpoint)
        self.driver.smooth_mouse = cfg.smooth_mouse_enabled
        self.driver.duration_ms = cfg.mouse_duration_ms
        self.driver.use_nut_bridge = cfg.use_nut_bridge
        self.driver.nut_bridge_url = cfg.nut_bridge_url
        self.sandbox.update_config(cfg)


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

    @app.post("/api/grounding/parse")
    async def parse_screen(req: ParseScreenRequest) -> dict[str, Any]:
        img = b64_to_image(req.image_b64) if req.image_b64 else None
        parsed = await ctx.parser.parse(
            image=img,
            prefer_synthetic=req.prefer_synthetic,
            include_uia=req.include_uia,
        )
        return parsed.model_dump()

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
