"""Shared Pydantic data models for Holi (होली)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str = "holi") -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class ModalityLayer(str, Enum):
    """OpenGCUA-inspired 5-layer unified generalist action space."""

    GUI_UIA = "gui_uia"
    GUI_SOM = "gui_som"
    CODE = "code"
    BROWSER = "browser"
    MCP = "mcp"
    WORKFLOW = "workflow"


class RouterPolicy(str, Enum):
    """Mano-P Fast/Slow Dual-System Router modes."""

    HYBRID = "hybrid"
    LOCAL_FIRST = "local_first"
    CLOUD_ONLY = "cloud_only"
    OFFLINE_DEMO = "offline_demo"


class ExecutionBackend(str, Enum):
    """E2B Open Computer Use-inspired backend selector."""

    DRY_RUN_SANDBOX = "dry_run_sandbox"
    LOCAL_WINDOWS = "local_windows"
    REMOTE_E2B = "remote_e2b"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"
    INTERRUPTED = "interrupted"


class ActionLifecycleStatus(str, Enum):
    """Strict honesty lifecycle for every proposed, attempted, and verified action."""

    PROPOSED = "proposed"
    ATTEMPTED = "attempted"
    COMPLETED_UNVERIFIED = "completed_unverified"
    COMPLETED_VERIFIED = "completed_verified"
    SIMULATED = "simulated"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    SKIPPED = "skipped"


class BoundingBox(BaseModel):
    """Pixel and normalized (0..1000) bounding box for grounding."""

    x: int
    y: int
    width: int
    height: int
    norm_x: float = 0.0
    norm_y: float = 0.0
    norm_w: float = 0.0
    norm_h: float = 0.0

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)


class GroundedElement(BaseModel):
    """Single element detected by OmniParser SoM, Windows UIA, OCR, or Browser DOM."""

    id: int
    label: str
    role: str = "control"
    source: Literal["som", "uia", "ocr", "dom"] = "som"
    bbox: BoundingBox
    confidence: float = 1.0
    interactable: bool = True
    anchor_text: str = ""
    selector: str | None = None


class ParsedScreen(BaseModel):
    """Output of the Mixture-of-Grounding screen parser."""

    width: int
    height: int
    elements: list[GroundedElement] = Field(default_factory=list)
    annotated_image_b64: str | None = None
    raw_image_b64: str | None = None
    parser_backend: str = "builtin_som"
    latency_ms: float = 0.0
    timestamp: str = Field(default_factory=utc_now_iso)


class PlanNode(BaseModel):
    """Single DAG node in Agent S / UFO3 hierarchical task plan."""

    id: str
    title: str
    description: str
    modality: ModalityLayer
    depends_on: list[str] = Field(default_factory=list)
    status: Literal["pending", "running", "completed", "failed", "skipped", "interrupted"] = "pending"
    action_status: ActionLifecycleStatus = ActionLifecycleStatus.PROPOSED
    model_tier: Literal["fast_local", "slow_cloud", "deterministic"] = "fast_local"
    priority: int = 50
    agent_role: Literal["planner", "researcher", "coder", "verifier", "browser_worker", "gui_worker"] = "planner"
    verification_spec: str = "post_state_check"
    fallback_strategy: str = ""
    max_retries: int = 1
    attempt_history: list[dict[str, Any]] = Field(default_factory=list)
    replan_reason: str = ""
    evidence: dict[str, Any] = Field(default_factory=dict)
    result_summary: str | None = None


class ActionRecord(BaseModel):
    """Single step captured in Thought -> Action timeline & OpenCUA trajectories."""

    id: str = Field(default_factory=lambda: new_id("act"))
    step_index: int
    thought: str
    modality: ModalityLayer
    action_type: str
    params: dict[str, Any] = Field(default_factory=dict)
    model_used: str = "offline-demo"
    risk_level: RiskLevel = RiskLevel.LOW
    status: Literal["ok", "simulated", "blocked", "error", "pending_approval"] = "ok"
    observation: str = ""
    latency_ms: float = 0.0
    anchor_text: str = ""
    receipt_hash: str | None = None
    timestamp: str = Field(default_factory=utc_now_iso)


class ApprovalRequest(BaseModel):
    """Human-in-the-loop safety confirmation request."""

    id: str = Field(default_factory=lambda: new_id("apr"))
    run_id: str
    action_type: str
    modality: ModalityLayer
    risk_level: RiskLevel
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    status: Literal["pending", "approved", "denied"] = "pending"
    created_at: str = Field(default_factory=utc_now_iso)


class RunState(BaseModel):
    """Full state of an agent task run."""

    id: str = Field(default_factory=lambda: new_id("run"))
    goal: str
    mode: str = "auto"
    router_policy: RouterPolicy = RouterPolicy.HYBRID
    backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX
    status: RunStatus = RunStatus.PENDING
    plan: list[PlanNode] = Field(default_factory=list)
    actions: list[ActionRecord] = Field(default_factory=list)
    pending_approval: ApprovalRequest | None = None
    final_summary: str | None = None
    error: str | None = None
    llm_calls: int = 0
    local_calls: int = 0
    cloud_calls: int = 0
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class WorkflowStep(BaseModel):
    """Deterministic OpenAdapt-style compiled workflow step."""

    step_index: int
    action_type: str
    modality: ModalityLayer
    target_label: str = ""
    anchor_text: str = ""
    selector: str | None = None
    bbox: BoundingBox | None = None
    value_template: str = ""
    expected_readback: str = ""
    surface: str = "windows_desktop"
    params: dict[str, Any] = Field(default_factory=dict)


class CompiledWorkflow(BaseModel):
    """Zero-LLM replayable workflow compiled from a demo or successful run."""

    id: str = Field(default_factory=lambda: new_id("wf"))
    name: str
    description: str = ""
    surface: str = "windows_desktop"
    parameters: list[str] = Field(default_factory=list)
    steps: list[WorkflowStep] = Field(default_factory=list)
    version: int = 1
    verified_runs: int = 0
    created_at: str = Field(default_factory=utc_now_iso)


class ActionReceipt(BaseModel):
    """Cryptographic SHA-256 receipt emitted for verified workflow writes."""

    id: str = Field(default_factory=lambda: new_id("rcp"))
    workflow_id: str
    run_id: str
    step_index: int
    action_type: str
    anchor_verified: bool
    readback_verified: bool
    payload_preview: str
    sha256_hash: str
    status: Literal["verified", "refused_anchor_mismatch", "failed_readback", "simulated"] = "verified"
    timestamp: str = Field(default_factory=utc_now_iso)


class MemoryEntry(BaseModel):
    """Agent S episodic knowledge-base entry."""

    id: str = Field(default_factory=lambda: new_id("mem"))
    title: str
    app_context: str = "windows"
    keywords: str = ""
    playbook: str
    success_count: int = 1
    created_at: str = Field(default_factory=utc_now_iso)


class EvalResult(BaseModel):
    """OpenCUA AgentNetBench-style offline benchmark evaluation result."""

    id: str = Field(default_factory=lambda: new_id("eval"))
    suite_name: str
    total_tasks: int
    passed_tasks: int
    action_accuracy: float
    grounding_hit_rate: float
    avg_latency_ms: float
    llm_call_reduction_pct: float
    details: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
