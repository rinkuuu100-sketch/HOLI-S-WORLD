export type ModalityLayer = "gui_uia" | "gui_som" | "code" | "browser" | "mcp" | "workflow";
export type RouterPolicy = "hybrid" | "local_first" | "cloud_only" | "offline_demo";
export type ExecutionBackend = "dry_run_sandbox" | "local_windows" | "remote_e2b";
export type RiskLevel = "low" | "medium" | "high" | "critical";
export type RunStatus =
  | "pending"
  | "running"
  | "paused"
  | "awaiting_approval"
  | "completed"
  | "failed"
  | "stopped";

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
  norm_x: number;
  norm_y: number;
  norm_w: number;
  norm_h: number;
}

export interface GroundedElement {
  id: number;
  label: string;
  role: string;
  source: "som" | "uia" | "ocr" | "dom";
  bbox: BoundingBox;
  confidence: number;
  interactable: boolean;
  anchor_text: string;
  selector?: string | null;
}

export interface ParsedScreen {
  width: number;
  height: number;
  elements: GroundedElement[];
  annotated_image_b64?: string | null;
  raw_image_b64?: string | null;
  parser_backend: string;
  latency_ms: number;
  timestamp: string;
}

export interface PlanNode {
  id: string;
  title: string;
  description: string;
  modality: ModalityLayer;
  depends_on: string[];
  status: "pending" | "running" | "completed" | "failed" | "skipped";
  model_tier: "fast_local" | "slow_cloud" | "deterministic";
  result_summary?: string | null;
}

export interface ActionRecord {
  id: string;
  step_index: number;
  thought: string;
  modality: ModalityLayer;
  action_type: string;
  params: Record<string, unknown>;
  model_used: string;
  risk_level: RiskLevel;
  status: "ok" | "simulated" | "blocked" | "error" | "pending_approval";
  observation: string;
  latency_ms: number;
  anchor_text: string;
  receipt_hash?: string | null;
  timestamp: string;
}

export interface ApprovalRequest {
  id: string;
  run_id: string;
  action_type: string;
  modality: ModalityLayer;
  risk_level: RiskLevel;
  summary: string;
  details: Record<string, unknown>;
  status: "pending" | "approved" | "denied";
}

export interface RunState {
  id: string;
  goal: string;
  mode: string;
  router_policy: RouterPolicy;
  backend: ExecutionBackend;
  status: RunStatus;
  plan: PlanNode[];
  actions: ActionRecord[];
  pending_approval?: ApprovalRequest | null;
  final_summary?: string | null;
  error?: string | null;
  llm_calls: number;
  local_calls: number;
  cloud_calls: number;
  created_at: string;
  updated_at: string;
}

export interface CompiledWorkflow {
  id: string;
  name: string;
  description: string;
  surface: string;
  parameters: string[];
  steps: Array<{
    step_index: number;
    action_type: string;
    modality: ModalityLayer;
    target_label: string;
    anchor_text: string;
    value_template: string;
  }>;
  version: number;
  verified_runs: number;
  created_at: string;
}

export interface ActionReceipt {
  id: string;
  workflow_id: string;
  run_id: string;
  step_index: number;
  action_type: string;
  anchor_verified: boolean;
  readback_verified: boolean;
  payload_preview: string;
  sha256_hash: string;
  status: string;
  timestamp: string;
}

export interface MemoryEntry {
  id: string;
  title: string;
  app_context: string;
  keywords: string;
  playbook: string;
  success_count: number;
  created_at: string;
}

export interface EvalResult {
  id: string;
  suite_name: string;
  total_tasks: number;
  passed_tasks: number;
  action_accuracy: number;
  grounding_hit_rate: number;
  avg_latency_ms: number;
  llm_call_reduction_pct: number;
  details: Array<{
    task: string;
    source_inspo: string;
    passed: boolean;
    score: number;
    latency_ms: number;
    note: string;
  }>;
  created_at: string;
}

export interface SystemStatus {
  app_name: string;
  version: string;
  target_platform: string;
  host_platform: string;
  python_version: string;
  cpu_percent: number;
  memory_percent: number;
  is_killed: boolean;
  uia_live: boolean;
  llm_cloud_ready: boolean;
  llm_local_ready: boolean;
  default_backend: ExecutionBackend;
  default_router_policy: RouterPolicy;
  app_language: "hi" | "en";
  sources_synthesized: number;
  counts: {
    runs: number;
    workflows: number;
    memories: number;
    receipts: number;
    evals: number;
  };
}
