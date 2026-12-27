const API_BASE =
  typeof window !== "undefined" && window.location.protocol === "file:"
    ? "http://127.0.0.1:8765"
    : "";

export function wsUrl(): string {
  if (typeof window === "undefined") return "ws://127.0.0.1:8765/api/ws";
  if (window.location.protocol === "file:") return "ws://127.0.0.1:8765/api/ws";
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/api/ws`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    const txt = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${txt}`);
  }
  return (await res.json()) as T;
}

export const api = {
  status: () => request<import("../types/holi").SystemStatus>("/api/status"),
  getSettings: () => request<Record<string, any>>("/api/settings"),
  updateSettings: (patch: Record<string, any>) =>
    request<Record<string, any>>("/api/settings", { method: "PATCH", body: JSON.stringify(patch) }),

  listRuns: () => request<import("../types/holi").RunState[]>("/api/runs"),
  createRun: (payload: {
    goal: string;
    mode: string;
    router_policy: string;
    backend: string;
  }) => request<import("../types/holi").RunState>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  pauseRun: (id: string) => request<import("../types/holi").RunState>(`/api/runs/${id}/pause`, { method: "POST" }),
  resumeRun: (id: string) => request<import("../types/holi").RunState>(`/api/runs/${id}/resume`, { method: "POST" }),
  decideApproval: (id: string, decision: "approved" | "denied", remember = false) =>
    request(`/api/approvals/${id}`, { method: "POST", body: JSON.stringify({ decision, remember }) }),
  killAll: () => request("/api/safety/kill", { method: "POST" }),
  resetKill: () => request("/api/safety/reset", { method: "POST" }),

  listWindows: () => request<{ windows: any[]; uia_live: boolean }>("/api/grounding/windows"),
  parseScreen: (payload: { prefer_synthetic?: boolean; include_uia?: boolean; image_b64?: string }) =>
    request<import("../types/holi").ParsedScreen>("/api/grounding/parse", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  execCode: (payload: { command: string; shell: string; backend: string }) =>
    request<any>("/api/code/exec", { method: "POST", body: JSON.stringify(payload) }),

  inspectBrowser: (payload: { url: string; backend: string }) =>
    request<any>("/api/browser/inspect", { method: "POST", body: JSON.stringify(payload) }),

  listWorkflows: () => request<import("../types/holi").CompiledWorkflow[]>("/api/workflows"),
  compileWorkflow: (payload: { run_id: string; name: string; description?: string }) =>
    request<import("../types/holi").CompiledWorkflow>("/api/workflows/compile", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  replayWorkflow: (id: string, payload: { variables?: Record<string, string>; backend: string }) =>
    request<any>(`/api/workflows/${id}/replay`, { method: "POST", body: JSON.stringify(payload) }),
  deleteWorkflow: (id: string) => request(`/api/workflows/${id}`, { method: "DELETE" }),
  listReceipts: () => request<import("../types/holi").ActionReceipt[]>("/api/receipts"),

  listMemory: (q = "") =>
    request<import("../types/holi").MemoryEntry[]>(`/api/memory${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  addMemory: (payload: { title: string; app_context: string; keywords: string; playbook: string }) =>
    request<import("../types/holi").MemoryEntry>("/api/memory", { method: "POST", body: JSON.stringify(payload) }),

  listEvals: () => request<import("../types/holi").EvalResult[]>("/api/eval"),
  runEval: () => request<import("../types/holi").EvalResult>("/api/eval/run", { method: "POST" }),

  mcpTools: () => request<any>("/api/mcp/tools"),
};
