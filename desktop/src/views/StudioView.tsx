import React, { useState } from "react";
import {
  CheckCircle2,
  Clock,
  Cpu,
  Globe,
  Layers,
  Loader2,
  Monitor,
  Pause,
  Play,
  Save,
  ShieldCheck,
  Sparkles,
  Terminal,
  Workflow,
  XCircle,
} from "lucide-react";
import { Badge, modalityTone, riskTone } from "../components/Badge";
import { copy, type Lang } from "../lib/i18n";
import type { ExecutionBackend, ParsedScreen, RouterPolicy, RunState } from "../types/holi";

interface Props {
  lang: Lang;
  activeRun: RunState | null;
  recentRuns: RunState[];
  parsedScreen: ParsedScreen | null;
  onStartRun: (goal: string, mode: string, policy: RouterPolicy, backend: ExecutionBackend) => Promise<void>;
  onSelectRun: (run: RunState) => void;
  onPauseResume: (run: RunState) => Promise<void>;
  onCompileWorkflow: (run: RunState) => Promise<void>;
  onRefreshScreen: () => Promise<void>;
}

const SAMPLE_PROMPTS = [
  { label: "CPU / RAM Health (PowerShell)", goal: "Check Windows CPU, RAM and drive health report", mode: "code" },
  { label: "Desktop SoM Grounding", goal: "Capture desktop and find Save and Export Report buttons", mode: "desktop" },
  { label: "Browser DOM Index", goal: "Inspect https://example.com and map form controls", mode: "browser" },
  { label: "सिस्टम रिपोर्ट (Hindi)", goal: "विंडोज सिस्टम की हेल्थ रिपोर्ट निकालो और वेरीफाई करो", mode: "auto" },
];

export function StudioView({
  lang,
  activeRun,
  recentRuns,
  parsedScreen,
  onStartRun,
  onSelectRun,
  onPauseResume,
  onCompileWorkflow,
  onRefreshScreen,
}: Props) {
  const t = copy[lang];
  const [goal, setGoal] = useState("");
  const [mode, setMode] = useState("auto");
  const [policy, setPolicy] = useState<RouterPolicy>("hybrid");
  const [backend, setBackend] = useState<ExecutionBackend>("dry_run_sandbox");
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    if (!goal.trim() || busy) return;
    setBusy(true);
    try {
      await onStartRun(goal.trim(), mode, policy, backend);
      setGoal("");
    } finally {
      setBusy(false);
    }
  };

  const isRunning = activeRun?.status === "running" || activeRun?.status === "paused";

  return (
    <div className="space-y-5">
      {/* Composer Card */}
      <div className="glass-panel rounded-2xl p-5 shadow-2xl shadow-black/30">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-holiMagenta" />
            <span className="text-sm font-semibold text-slate-200">
              {lang === "hi" ? "यूनिफाइड कंप्यूटर-यूज़ कमांड सेंटर" : "Unified Computer-Use Command Center"}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={policy}
              onChange={(e) => setPolicy(e.target.value as RouterPolicy)}
              className="rounded-lg border border-slate-700/80 bg-[#0F131F] px-2.5 py-1.5 text-slate-200 focus:border-cyan-500 focus:outline-none"
              title="Mano-P Fast/Slow Router"
            >
              <option value="hybrid">Router: Hybrid (Local → Cloud)</option>
              <option value="local_first">Router: Local Edge First (Mano-P)</option>
              <option value="cloud_only">Router: Cloud VLM Only</option>
              <option value="offline_demo">Router: Offline Demo (0 API Key)</option>
            </select>
            <select
              value={backend}
              onChange={(e) => setBackend(e.target.value as ExecutionBackend)}
              className="rounded-lg border border-slate-700/80 bg-[#0F131F] px-2.5 py-1.5 text-slate-200 focus:border-pink-500 focus:outline-none"
              title="E2B Execution Backend"
            >
              <option value="dry_run_sandbox">Backend: Safe Dry-Run Sandbox</option>
              <option value="local_windows">Backend: Live Windows 10/11 x64</option>
              <option value="remote_e2b">Backend: Remote E2B Sandbox</option>
            </select>
          </div>
        </div>

        <textarea
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter") submit();
          }}
          rows={2}
          placeholder={t.composerPlaceholder}
          className="w-full resize-none rounded-xl border border-slate-700/80 bg-[#0B0E17] px-4 py-3 text-sm text-slate-100 placeholder-slate-500 focus:border-pink-500/70 focus:outline-none focus:ring-2 focus:ring-pink-500/20"
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          {/* OpenGCUA 5-layer modality pills */}
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: "auto", label: "Auto Hybrid", icon: Layers },
              { id: "desktop", label: "Desktop GUI", icon: Monitor },
              { id: "browser", label: "Browser", icon: Globe },
              { id: "code", label: "PowerShell / Py", icon: Terminal },
            ].map((item) => {
              const Icon = item.icon;
              const active = mode === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setMode(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "bg-pink-500/20 text-pink-200 ring-1 ring-pink-500/50"
                      : "bg-slate-800/60 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              );
            })}
          </div>

          <button
            onClick={submit}
            disabled={busy || !goal.trim()}
            className="holi-gradient-bg inline-flex items-center gap-2 rounded-xl px-5 py-2 text-sm font-semibold text-white shadow-lg shadow-pink-500/20 transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-45"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {busy ? t.running : t.runBtn}
          </button>
        </div>

        {/* Quick prompts */}
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-800/70 pt-3">
          <span className="text-[11px] uppercase tracking-wider text-slate-500">Quick try:</span>
          {SAMPLE_PROMPTS.map((sp) => (
            <button
              key={sp.label}
              onClick={() => {
                setGoal(sp.goal);
                setMode(sp.mode);
              }}
              className="rounded-lg border border-slate-800 bg-slate-900/70 px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-cyan-500/40 hover:text-cyan-200"
            >
              {sp.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Split Workspace */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* Left: DAG Plan + Thought->Action Timeline */}
        <div className="space-y-5 xl:col-span-7">
          {!activeRun ? (
            <div className="glass-panel flex flex-col items-center justify-center rounded-2xl p-10 text-center">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-500/20 via-pink-500/20 to-cyan-500/20 ring-1 ring-white/10">
                <Sparkles className="h-6 w-6 text-pink-300" />
              </div>
              <p className="max-w-md text-sm text-slate-300">{t.noRunYet}</p>
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                <Badge tone="saffron">UI-TARS + Open Interpreter</Badge>
                <Badge tone="magenta">Agent S + OmniParser</Badge>
                <Badge tone="cyan">browser-use + UFO³</Badge>
                <Badge tone="emerald">OpenAdapt + OpenCUA</Badge>
              </div>
            </div>
          ) : (
            <>
              {/* Active Run Header */}
              <div className="glass-panel rounded-2xl p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge tone={activeRun.status === "completed" ? "emerald" : activeRun.status === "stopped" ? "red" : "cyan"}>
                        {activeRun.status.toUpperCase()}
                      </Badge>
                      <span className="font-mono text-xs text-slate-500">{activeRun.id}</span>
                      <Badge tone="violet">{activeRun.backend}</Badge>
                    </div>
                    <h3 className="mt-1.5 text-base font-semibold text-white">{activeRun.goal}</h3>
                  </div>
                  <div className="flex items-center gap-2">
                    {isRunning && (
                      <button
                        onClick={() => onPauseResume(activeRun)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                      >
                        {activeRun.status === "paused" ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                        {activeRun.status === "paused" ? "Resume" : "Pause"}
                      </button>
                    )}
                    {activeRun.status === "completed" && (
                      <button
                        onClick={() => onCompileWorkflow(activeRun)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-medium text-emerald-200 hover:bg-emerald-500/25"
                      >
                        <Save className="h-3.5 w-3.5" />
                        {t.compileBtn}
                      </button>
                    )}
                  </div>
                </div>
                {activeRun.final_summary && (
                  <p className="mt-2 rounded-lg bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200 ring-1 ring-emerald-500/20">
                    {activeRun.final_summary}
                  </p>
                )}
              </div>

              {/* DAG Plan */}
              <div className="glass-panel rounded-2xl p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                    <Workflow className="h-4 w-4 text-cyan-400" />
                    {t.dagTitle}
                  </h4>
                  <span className="text-[11px] text-slate-500">
                    Local: {activeRun.local_calls} • Cloud: {activeRun.cloud_calls}
                  </span>
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {activeRun.plan.map((node) => (
                    <div
                      key={node.id}
                      className={`rounded-xl border p-3 transition ${
                        node.status === "running"
                          ? "border-cyan-500/50 bg-cyan-500/10"
                          : node.status === "completed"
                          ? "border-emerald-500/30 bg-emerald-500/5"
                          : node.status === "failed"
                          ? "border-rose-500/40 bg-rose-500/10"
                          : "border-slate-800 bg-[#0F131F]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Badge tone={modalityTone(node.modality)}>{node.modality}</Badge>
                        {node.status === "completed" && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                        {node.status === "running" && <Loader2 className="h-4 w-4 animate-spin text-cyan-400" />}
                        {node.status === "failed" && <XCircle className="h-4 w-4 text-rose-400" />}
                        {node.status === "pending" && <Clock className="h-4 w-4 text-slate-500" />}
                      </div>
                      <p className="mt-2 text-xs font-semibold text-slate-100">{node.title}</p>
                      <p className="mt-0.5 text-[11px] text-slate-400">{node.description}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Action Timeline */}
              <div className="glass-panel rounded-2xl p-4">
                <h4 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
                  <Cpu className="h-4 w-4 text-orange-400" />
                  {t.timelineTitle}
                </h4>
                <div className="space-y-2.5">
                  {activeRun.actions.map((act) => (
                    <div key={act.id} className="rounded-xl border border-slate-800/90 bg-[#0E121D] p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-[11px] text-slate-500">#{act.step_index + 1}</span>
                          <Badge tone={modalityTone(act.modality)}>{act.modality}</Badge>
                          <Badge tone={riskTone(act.risk_level)}>risk: {act.risk_level}</Badge>
                          <span className="font-mono text-[11px] text-slate-400">{act.model_used}</span>
                        </div>
                        <span className="font-mono text-[11px] text-slate-500">{act.latency_ms}ms</span>
                      </div>
                      <p className="mt-2 text-xs text-slate-200">
                        <span className="font-semibold text-pink-300">Thought:</span> {act.thought}
                      </p>
                      <pre className="mt-1.5 overflow-x-auto rounded-lg bg-[#080A10] px-3 py-2 font-mono text-[11px] text-emerald-300/90">
                        {act.observation || "(no output)"}
                      </pre>
                      {act.receipt_hash && (
                        <div className="mt-1.5 flex items-center gap-1.5 font-mono text-[10px] text-slate-500">
                          <ShieldCheck className="h-3 w-3 text-emerald-400" />
                          SHA-256: {act.receipt_hash.slice(0, 24)}...
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Right: Screen SoM Preview + Recent Runs */}
        <div className="space-y-5 xl:col-span-5">
          <div className="glass-panel rounded-2xl p-4">
            <div className="mb-3 flex items-center justify-between">
              <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                <Monitor className="h-4 w-4 text-pink-400" />
                {t.screenPreview}
              </h4>
              <button
                onClick={onRefreshScreen}
                className="rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-700"
              >
                Parse Screen
              </button>
            </div>
            {parsedScreen?.annotated_image_b64 ? (
              <div className="space-y-2">
                <img
                  src={`data:${parsedScreen.annotated_image_b64.startsWith("PHN2Zy") ? "image/svg+xml" : "image/png"};base64,${parsedScreen.annotated_image_b64}`}
                  alt="OmniParser Set-of-Mark Preview"
                  className="w-full rounded-xl border border-slate-700/70"
                />
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>{parsedScreen.elements.length} elements • {parsedScreen.parser_backend}</span>
                  <span>{parsedScreen.latency_ms} ms</span>
                </div>
              </div>
            ) : (
              <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-slate-700 bg-[#0B0E17] text-xs text-slate-500">
                Click "Parse Screen" to run OmniParser SoM + UFO³ UIA preview
              </div>
            )}
          </div>

          <div className="glass-panel rounded-2xl p-4">
            <h4 className="mb-3 text-sm font-semibold text-slate-200">
              {lang === "hi" ? "हाल के टास्क (Recent Runs)" : "Recent Runs"}
            </h4>
            <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
              {recentRuns.length === 0 ? (
                <p className="text-xs text-slate-500">No runs yet.</p>
              ) : (
                recentRuns.map((r) => (
                  <button
                    key={r.id}
                    onClick={() => onSelectRun(r)}
                    className={`w-full rounded-xl border p-2.5 text-left transition ${
                      activeRun?.id === r.id
                        ? "border-pink-500/50 bg-pink-500/10"
                        : "border-slate-800 bg-[#0F131F] hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-medium text-slate-200">{r.goal}</span>
                      <Badge tone={r.status === "completed" ? "emerald" : r.status === "stopped" ? "red" : "cyan"}>
                        {r.status}
                      </Badge>
                    </div>
                    <p className="mt-1 font-mono text-[10px] text-slate-500">
                      {r.actions.length} steps • {r.backend}
                    </p>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
