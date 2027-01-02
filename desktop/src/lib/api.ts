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

export function liveWsUrl(params: {
  voice: string;
  language: string;
  backend: string;
  screen: boolean;
  model?: string;
  speakerVerify?: boolean;
  wakeWord?: boolean;
}): string {
  const qs = new URLSearchParams({
    voice: params.voice,
    language: params.language || "auto",
    backend: params.backend,
    screen: params.screen ? "1" : "0",
    model: params.model || "gemini-live-1",
    speaker_verify: params.speakerVerify ? "1" : "0",
    wake_word: params.wakeWord ? "1" : "0",
  }).toString();
  const base =
    typeof window !== "undefined" && window.location.protocol === "file:"
      ? "ws://127.0.0.1:8765"
      : `${typeof window !== "undefined" && window.location.protocol === "https:" ? "wss:" : "ws:"}//${
          typeof window !== "undefined" ? window.location.host : "127.0.0.1:8765"
        }`;
  return `${base}/api/live/ws?${qs}`;
}

export const api = {
  status: () => request<import("../types/holi").SystemStatus>("/api/status"),
  getSettings: () => request<Record<string, any>>("/api/settings"),
  updateSettings: (patch: Record<string, any>) =>
    request<Record<string, any>>("/api/settings", { method: "PATCH", body: JSON.stringify(patch) }),
  testConnection: (payload: { provider: string; api_key?: string; base_url?: string; model?: string }) =>
    request<{ ok: boolean; provider?: string; latency_ms?: number; models?: string[]; message?: string; error?: string }>(
      "/api/settings/test",
      { method: "POST", body: JSON.stringify(payload) }
    ),

  monitorInfo: () =>
    request<{ primary: { left: number; top: number; width: number; height: number }; dpi: number; scale_percent: number }>(
      "/api/grounding/monitor"
    ),

  voiceStatus: () =>
    request<{
      vad: { backend: string; threshold: number };
      speaker: { enrolled: boolean; sample_count: number; threshold: number; backend: string; enabled: boolean };
      wake_word: { available: boolean; backend: string; model_name: string; custom_onnx_path: string; enabled: boolean; builtin_models: string[] };
      live_captions_enabled: boolean;
      hologram_overlay_enabled: boolean;
    }>("/api/voice/status"),
  voiceEnrollSample: (pcm16k_b64: string) =>
    request<{ ok: boolean; sample_count?: number; enrolled?: boolean; backend?: string; error?: string }>(
      "/api/voice/enroll/sample",
      { method: "POST", body: JSON.stringify({ pcm16k_b64 }) }
    ),
  voiceEnrollClear: () => request<{ ok: boolean; enrolled: boolean }>("/api/voice/enroll", { method: "DELETE" }),

  liveConfig: () =>
    request<{
      gemini_live_ready: boolean;
      model: string;
      models?: string[];
      default_voice: string;
      default_language?: string;
      default_backend?: "local_windows" | "dry_run_sandbox";
      live_captions_enabled?: boolean;
      hologram_overlay_enabled?: boolean;
      speaker_verification_enabled?: boolean;
      speaker_enrolled?: boolean;
      wake_word_enabled?: boolean;
      voices: string[];
      voice_options?: Array<{ name: string; style: string }>;
      languages: Array<{ code: string; label: string }>;
      tools: string[];
      tool_count: number;
    }>("/api/live/config"),
  liveDiagnose: () =>
    request<{ ok: boolean; step: string; model?: string; elapsed_ms?: number; message?: string; error?: string }>(
      "/api/live/diagnose"
    ),
  liveCommand: (payload: { text: string; backend: string }) =>
    request<{ matched: boolean; tool: string | null; args?: Record<string, any>; reply: string; result: any }>(
      "/api/live/command",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  liveTool: (payload: { name: string; args?: Record<string, any>; backend: string }) =>
    request<any>("/api/live/tool", { method: "POST", body: JSON.stringify(payload) }),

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

  listIssueLog: (params?: { kind?: string; status?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.kind && params.kind !== "all") qs.set("kind", params.kind);
    if (params?.status && params.status !== "all") qs.set("status", params.status);
    if (params?.limit) qs.set("limit", String(params.limit));
    const tail = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ entries: IssueLogEntry[]; stats: IssueLogStats }>(`/api/issue-log${tail}`);
  },
  addIssueLog: (payload: {
    title: string;
    details?: string;
    kind?: IssueLogEntry["kind"];
    severity?: IssueLogEntry["severity"];
    source?: string;
    context?: Record<string, any>;
  }) => request<{ ok: boolean; entry: IssueLogEntry; stats: IssueLogStats }>("/api/issue-log", { method: "POST", body: JSON.stringify(payload) }),
  updateIssueLogStatus: (id: string, status: IssueLogEntry["status"], note = "") =>
    request<{ ok: boolean; entry: IssueLogEntry; stats: IssueLogStats }>(`/api/issue-log/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ status, note }),
    }),
  deleteIssueLog: (id: string) =>
    request<{ ok: boolean; stats: IssueLogStats }>(`/api/issue-log/${encodeURIComponent(id)}`, { method: "DELETE" }),
  clearIssueLog: (resolvedOnly = true) =>
    request<{ ok: boolean; removed: number; stats: IssueLogStats }>(
      `/api/issue-log?resolved_only=${resolvedOnly ? "1" : "0"}`,
      { method: "DELETE" }
    ),
  exportIssueLogMarkdown: (status = "") =>
    request<{ markdown: string; stats: IssueLogStats }>(
      `/api/issue-log/export${status ? `?status=${encodeURIComponent(status)}` : ""}`
    ),
  exportIssueLogJson: (status = "") =>
    request<{ schema_version: string; format: string; entries: IssueLogEntry[]; stats: IssueLogStats }>(
      `/api/issue-log/export?format=json${status ? `&status=${encodeURIComponent(status)}` : ""}`
    ),
  getIssueLogHistory: () =>
    request<{
      schema_version: string;
      app_version: string;
      entries: IssueLogEntry[];
      stats: IssueLogStats;
      background_tasks: BackgroundTask[];
      quota: GeminiQuota;
    }>("/api/issue-log/history"),

  listTasks: (status = "", limit = 80) =>
    request<{ tasks: BackgroundTask[] }>(
      `/api/tasks?limit=${limit}${status ? `&status=${encodeURIComponent(status)}` : ""}`
    ),
  clearTasks: () => request<{ ok: boolean; removed: number }>("/api/tasks", { method: "DELETE" }),

  getProactivePredictions: (includeDismissed = false) =>
    request<ProactiveReport>(`/api/proactive/predictions?include_dismissed=${includeDismissed ? "1" : "0"}`),
  applyPreventiveFix: (action_id: string, prediction_id = "") =>
    request<{ ok: boolean; action_id: string; message: string; report: ProactiveReport }>("/api/proactive/prevent", {
      method: "POST",
      body: JSON.stringify({ action_id, prediction_id }),
    }),
  dismissPrediction: (prediction_id: string) =>
    request<{ ok: boolean; dismissed: string; report: ProactiveReport }>("/api/proactive/dismiss", {
      method: "POST",
      body: JSON.stringify({ prediction_id }),
    }),
  resetDismissedPredictions: () =>
    request<{ ok: boolean; reset: number; report: ProactiveReport }>("/api/proactive/reset-dismissed", {
      method: "POST",
    }),

  getQuota: () => request<GeminiQuota>("/api/quota"),

  getConversation: (limit = 40) => request<{ turns: ConversationTurn[] }>(`/api/conversation?limit=${limit}`),
  appendConversation: (role: "user" | "assistant", text: string) =>
    request<{ ok: boolean; entry: ConversationTurn | null }>("/api/conversation", {
      method: "POST",
      body: JSON.stringify({ role, text }),
    }),
  clearConversation: () => request<{ ok: boolean; cleared: number }>("/api/conversation", { method: "DELETE" }),

  getClipboard: () => request<{ ok: boolean; text: string }>("/api/clipboard"),
  setClipboard: (text: string) =>
    request<{ ok: boolean; length: number }>("/api/clipboard", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  checkUpdates: () =>
    request<{
      ok: boolean;
      offline?: boolean;
      current_version: string;
      latest_version?: string;
      update_available?: boolean;
      release_url?: string;
      error?: string;
    }>("/api/updates/check"),

  generateCaptionImage: (prompt: string, aspect_ratio = "1:1") =>
    request<{
      ok: boolean;
      model?: string;
      prompt?: string;
      mime_type?: string;
      image_data_url?: string;
      message?: string;
      error?: string;
    }>("/api/images/generate", {
      method: "POST",
      body: JSON.stringify({ prompt, aspect_ratio }),
    }),
};

export interface ProactivePrediction {
  id: string;
  severity: "low" | "medium" | "high";
  category: string;
  title: string;
  reason: string;
  metric: string;
  confidence: number;
  preventive_action_id: string;
  preventive_label: string;
  auto_fix_safe: boolean;
}

export interface ProactiveReport {
  enabled: boolean;
  checked_at: string;
  health_score: number;
  risk_level: "low" | "moderate" | "high";
  prediction_count: number;
  predictions: ProactivePrediction[];
  dismissed_count: number;
  recent_actions: Array<{ timestamp: string; action_id: string; ok: boolean; message: string; detail?: string }>;
  toolchain: Record<string, boolean>;
  windows_build: number;
}

export interface BackgroundTask {
  id: string;
  name: string;
  command: string;
  category: string;
  status: "running" | "completed" | "failed" | "simulated" | "interrupted";
  progress: number;
  started_at: string;
  updated_at: string;
  ended_at?: string | null;
  duration_ms?: number;
  output_tail?: string;
  error?: string;
}

export interface GeminiQuota {
  rpm_used: number;
  rpm_limit: number;
  rpd_used: number;
  rpd_limit: number;
  rpm_reset_in_s?: number;
  rpd_reset_in_s?: number;
  rate_limited: boolean;
  retry_after_s: number;
  reason?: string;
  day_key?: string;
}

export interface ConversationTurn {
  role: "user" | "assistant" | string;
  text: string;
  timestamp: string;
}

export interface IssueLogEntry {
  id: string;
  created_at: string;
  updated_at: string;
  kind: "ui_error" | "command_failure" | "issue" | "upgrade" | "feature_request";
  status: "open" | "reviewing" | "resolved" | "dismissed";
  severity: "low" | "medium" | "high";
  source: string;
  title: string;
  details: string;
  occurrences: number;
  resolution_note?: string;
  context?: Record<string, any>;
}

export interface IssueLogStats {
  total: number;
  open: number;
  reviewing: number;
  resolved: number;
  ui_errors_open: number;
  command_failures_open: number;
  upgrades_open: number;
}

export const apiV413 = {
  // Discovery & Mini-Browser
  discoverySearch: (query: string, mode = "all") =>
    request<any>("/api/discovery/search", { method: "POST", body: JSON.stringify({ query, mode }) }),
  discoveryReader: (url: string) => request<any>(`/api/discovery/reader?url=${encodeURIComponent(url)}`),
  listPinnedNotes: () => request<{ notes: any[] }>("/api/notes"),
  addPinnedNote: (note: { title: string; url: string; domain?: string; category?: string; snippet?: string }) =>
    request<any>("/api/notes", { method: "POST", body: JSON.stringify(note) }),
  deletePinnedNote: (id: string) => request<any>(`/api/notes/${id}`, { method: "DELETE" }),

  // Vision & Sentiment
  visionIdentify: (payload: { image_b64: string; question: string; lang?: string; speaker_gender?: string }) =>
    request<any>("/api/vision/identify", { method: "POST", body: JSON.stringify(payload) }),
  analyzeSentiment: (text: string) =>
    request<any>("/api/sentiment/analyze", { method: "POST", body: JSON.stringify({ text }) }),

  // Voice Identity, Gender, Custom Instructions & Triggers
  voiceIdentity: () => request<any>("/api/voice/identity"),
  setSpeakerGender: (gender: "auto" | "male" | "female") =>
    request<any>("/api/voice/gender-override", { method: "POST", body: JSON.stringify({ gender }) }),
  saveOwnerProfile: (body: Record<string, any>) =>
    request<any>("/api/voice/owner-profile", { method: "POST", body: JSON.stringify(body) }),
  soundTriggers: () => request<any>("/api/voice/sound-triggers"),
  saveSoundTriggers: (body: Record<string, any>) =>
    request<any>("/api/voice/sound-triggers", { method: "POST", body: JSON.stringify(body) }),
  getCustomInstructions: () => request<{ ok: boolean; content: string; length: number }>("/api/settings/custom-instructions"),
  saveCustomInstructions: (content: string, mode: "replace" | "append" | "clear" = "replace") =>
    request<any>("/api/settings/custom-instructions", { method: "POST", body: JSON.stringify({ content, mode }) }),
  offlineVoiceStatus: () => request<any>("/api/voice/offline-status"),

  // Dictation & Screenshots
  dictationPolish: (raw_text: string, use_ai = false, active_app = "") =>
    request<any>("/api/dictation/polish", { method: "POST", body: JSON.stringify({ raw_text, use_ai, active_app }) }),
  takeScreenshot: (scope = "fullscreen", target_title = "") =>
    request<any>("/api/capture/screenshot", { method: "POST", body: JSON.stringify({ scope, target_title }) }),
  listScreenshots: () => request<{ screenshots: any[] }>("/api/capture/screenshots"),
  uiControlAck: (payload: Record<string, any>) =>
    request<any>("/api/ui-control/ack", { method: "POST", body: JSON.stringify(payload) }),

  // LTM & Drive Sync
  ltmList: (q = "", type = "") => request<{ memories: any[] }>(`/api/ltm/memories?q=${encodeURIComponent(q)}&type=${encodeURIComponent(type)}`),
  ltmAdd: (body: Record<string, any>) => request<any>("/api/ltm/memories", { method: "POST", body: JSON.stringify(body) }),
  ltmForget: (id: string, forgotten = true) => request<any>(`/api/ltm/memories/${id}/forget`, { method: "POST", body: JSON.stringify({ forgotten }) }),
  ltmDelete: (id: string) => request<any>(`/api/ltm/memories/${id}`, { method: "DELETE" }),
  ltmConsolidate: () => request<any>("/api/ltm/consolidate", { method: "POST" }),
  ltmEntities: () => request<{ entities: any[] }>("/api/ltm/entities"),
  ltmPatterns: () => request<{ patterns: any[] }>("/api/ltm/patterns"),
  syncStatus: () => request<any>("/api/ltm/sync/status"),
  syncNow: (passphrase = "") => request<any>("/api/ltm/sync/now", { method: "POST", body: JSON.stringify({ passphrase }) }),
  syncConfig: (body: Record<string, any>) => request<any>("/api/ltm/sync/config", { method: "POST", body: JSON.stringify(body) }),
  syncSnapshots: () => request<{ snapshots: any[] }>("/api/ltm/sync/snapshots"),
  syncRestore: (snapshot_name: string, mode = "merge", passphrase = "") =>
    request<any>("/api/ltm/sync/restore", { method: "POST", body: JSON.stringify({ snapshot_name, mode, passphrase }) }),

  // EI, Context & Personality
  eiState: () => request<any>("/api/ei/state"),
  eiPatterns: () => request<any>("/api/ei/patterns"),
  ctxSnapshot: () => request<any>("/api/context/snapshot"),
  ctxRoutines: () => request<{ routines: any[] }>("/api/context/routines"),
  ctxCalendar: () => request<{ events: any[] }>("/api/context/calendar"),
  getPersonality: () => request<any>("/api/personality"),
  patchPersonality: (body: Record<string, any>) => request<any>("/api/personality", { method: "PATCH", body: JSON.stringify(body) }),
  personalityProposals: () => request<{ proposals: any[] }>("/api/personality/proposals"),
  decideProposal: (id: string, decision: "approve" | "reject") =>
    request<any>(`/api/personality/proposals/${id}/${decision}`, { method: "POST" }),

  // Samsung Notes-Style Notepad
  npFolders: () => request<{ folders: any[] }>("/api/notepad/folders"),
  npCreateFolder: (name: string, parent_id?: string | null, color = "#38bdf8") =>
    request<any>("/api/notepad/folders", { method: "POST", body: JSON.stringify({ name, parent_id, color }) }),
  npListNotes: (folder_id = "", in_trash = false, q = "") =>
    request<{ notes: any[] }>(`/api/notepad/notes?folder_id=${encodeURIComponent(folder_id)}&in_trash=${in_trash ? 1 : 0}&q=${encodeURIComponent(q)}`),
  npCreateNote: (body: Record<string, any>) => request<any>("/api/notepad/notes", { method: "POST", body: JSON.stringify(body) }),
  npUpdateNote: (id: string, body: Record<string, any>) => request<any>(`/api/notepad/notes/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  npTrashNote: (id: string, permanent = false) => request<any>(`/api/notepad/notes/${id}?permanent=${permanent ? 1 : 0}`, { method: "DELETE" }),
  npRestoreNote: (id: string) => request<any>(`/api/notepad/notes/${id}/restore`, { method: "POST" }),
  npExport: (id: string, fmt = "md") => request<any>(`/api/notepad/export/${id}?fmt=${fmt}`),

  // Assistant & Learning
  dailyPlan: () => request<any>("/api/assistant/daily-plan"),
  paTasks: () => request<{ tasks: any[] }>("/api/assistant/tasks"),
  paAddTask: (body: Record<string, any>) => request<any>("/api/assistant/tasks", { method: "POST", body: JSON.stringify(body) }),
  paUpdateTask: (id: string, body: Record<string, any>) => request<any>(`/api/assistant/tasks/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  paReminders: () => request<{ reminders: any[] }>("/api/assistant/reminders"),
  paAddReminder: (body: Record<string, any>) => request<any>("/api/assistant/reminders", { method: "POST", body: JSON.stringify(body) }),
  paGoals: () => request<{ goals: any[] }>("/api/assistant/goals"),
  paAddGoal: (body: Record<string, any>) => request<any>("/api/assistant/goals", { method: "POST", body: JSON.stringify(body) }),
  paEmailDraft: (thread_text: string, goal = "", tone = "polite") =>
    request<any>("/api/assistant/email/draft", { method: "POST", body: JSON.stringify({ thread_text, goal, tone }) }),
  paFilesPlan: (directory: string) => request<any>("/api/assistant/files/plan", { method: "POST", body: JSON.stringify({ directory }) }),
  paFilesApply: (directory: string) => request<any>("/api/assistant/files/apply", { method: "POST", body: JSON.stringify({ directory }) }),
  learningSkills: () => request<{ skills: any[] }>("/api/learning/skills"),
  learningRules: () => request<{ rules: any[] }>("/api/learning/rules"),
  learningRuleAction: (id: string, action: "approve" | "disable" | "rollback") =>
    request<any>(`/api/learning/rules/${id}/${action}`, { method: "POST" }),

  // Power Suite (20 New Features), Undo & Doctor
  clipboard: (q = "") => request<{ items: any[] }>(`/api/power/clipboard?q=${encodeURIComponent(q)}`),
  vaultList: () => request<{ items: any[] }>("/api/power/vault"),
  vaultAdd: (label: string, secret_text: string, passphrase: string) =>
    request<any>("/api/power/vault", { method: "POST", body: JSON.stringify({ label, secret_text, passphrase }) }),
  vaultUnlock: (id: string, passphrase: string) =>
    request<any>(`/api/power/vault/${id}/unlock`, { method: "POST", body: JSON.stringify({ passphrase }) }),
  vaultDelete: (id: string) => request<any>(`/api/power/vault/${id}`, { method: "DELETE" }),
  spotlight: (q: string) => request<{ results: any[] }>(`/api/power/spotlight?q=${encodeURIComponent(q)}`),
  mobileCompanion: () => request<any>("/api/power/mobile-companion"),
  docsList: () => request<{ docs: any[] }>("/api/power/docs"),
  docAdd: (filename: string, text_content: string) =>
    request<any>("/api/power/docs", { method: "POST", body: JSON.stringify({ filename, text_content }) }),
  docQuery: (question: string, doc_id = "") =>
    request<{ hits: any[] }>("/api/power/docs/query", { method: "POST", body: JSON.stringify({ question, doc_id }) }),
  profiles: () => request<{ profiles: any[] }>("/api/power/profiles"),
  saveProfile: (name: string, description: string, apps: any[]) =>
    request<any>("/api/power/profiles", { method: "POST", body: JSON.stringify({ name, description, apps }) }),
  macros: () => request<{ macros: any[] }>("/api/power/macros"),
  saveMacro: (trigger_phrase: string, steps: string[]) =>
    request<any>("/api/power/macros", { method: "POST", body: JSON.stringify({ trigger_phrase, steps }) }),
  aliases: () => request<{ aliases: any[] }>("/api/power/aliases"),
  saveAlias: (alias: string, command: string) =>
    request<any>("/api/power/aliases", { method: "POST", body: JSON.stringify({ alias, command }) }),
  downloadsScan: (folder = "") => request<any>(`/api/power/downloads-scan?folder=${encodeURIComponent(folder)}`),
  systemMonitor: () => request<any>("/api/power/system-monitor"),
  errorExplain: (log_text: string) =>
    request<any>("/api/power/error-explain", { method: "POST", body: JSON.stringify({ log_text }) }),
  eodRecap: () => request<any>("/api/power/eod-recap"),
  habits: () => request<{ habits: any[] }>("/api/power/habits"),
  addHabit: (name: string) => request<any>("/api/power/habits", { method: "POST", body: JSON.stringify({ name }) }),
  checkinHabit: (id: string) => request<any>(`/api/power/habits/${id}/checkin`, { method: "POST" }),
  expenses: () => request<any>("/api/power/expenses"),
  addExpense: (body: Record<string, any>) => request<any>("/api/power/expenses", { method: "POST", body: JSON.stringify(body) }),
  parseReceipt: (text: string) => request<any>("/api/power/expenses/parse", { method: "POST", body: JSON.stringify({ text }) }),
  vocab: () => request<{ cards: any[] }>("/api/power/vocab"),
  addVocab: (body: Record<string, any>) => request<any>("/api/power/vocab", { method: "POST", body: JSON.stringify(body) }),
  bumpVocab: (id: string, delta = 1) => request<any>(`/api/power/vocab/${id}/mastery`, { method: "POST", body: JSON.stringify({ delta }) }),
  trackers: () => request<{ trackers: any[] }>("/api/power/trackers"),
  addTracker: (label: string, url: string) => request<any>("/api/power/trackers", { method: "POST", body: JSON.stringify({ label, url }) }),
  checkTracker: (id: string) => request<any>(`/api/power/trackers/${id}/check`, { method: "POST" }),
  focusStart: (label: string, duration_min: number) =>
    request<any>("/api/power/focus/start", { method: "POST", body: JSON.stringify({ label, duration_min }) }),
  focusActive: () => request<any>("/api/power/focus/active"),
  undoTimeline: () => request<{ entries: any[] }>("/api/undo/timeline"),
  undoRollback: (id: string) => request<any>(`/api/undo/${id}/rollback`, { method: "POST" }),
  doctor: () => request<any>("/api/doctor"),
};

