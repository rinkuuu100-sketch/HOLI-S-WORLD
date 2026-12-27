import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Eye,
  Globe,
  Languages,
  Mic,
  OctagonX,
  Plug,
  RotateCcw,
  Settings,
  Sparkles,
  Terminal,
  Workflow,
} from "lucide-react";
import { api, wsUrl } from "./lib/api";
import { copy, type Lang } from "./lib/i18n";
import { Badge, riskTone } from "./components/Badge";
import { LiveView } from "./views/LiveView";
import { StudioView } from "./views/StudioView";
import { GroundingView } from "./views/GroundingView";
import { WorkflowsView } from "./views/WorkflowsView";
import { BrowserView, CodeView, McpView, MemoryView, SettingsView } from "./views/ToolsViews";
import type {
  ActionReceipt,
  ApprovalRequest,
  CompiledWorkflow,
  EvalResult,
  ExecutionBackend,
  MemoryEntry,
  ParsedScreen,
  RouterPolicy,
  RunState,
  SystemStatus,
} from "./types/holi";

type TabId = "live" | "studio" | "grounding" | "workflows" | "code" | "browser" | "memory" | "mcp" | "settings";

export default function App() {
  const [lang, setLang] = useState<Lang>("hi");
  const [tab, setTab] = useState<TabId>("live");
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [settings, setSettings] = useState<Record<string, any> | null>(null);
  const [runs, setRuns] = useState<RunState[]>([]);
  const [activeRun, setActiveRun] = useState<RunState | null>(null);
  const [parsedScreen, setParsedScreen] = useState<ParsedScreen | null>(null);
  const [windows, setWindows] = useState<any[]>([]);
  const [workflows, setWorkflows] = useState<CompiledWorkflow[]>([]);
  const [receipts, setReceipts] = useState<ActionReceipt[]>([]);
  const [memories, setMemories] = useState<MemoryEntry[]>([]);
  const [evals, setEvals] = useState<EvalResult[]>([]);
  const [mcpManifest, setMcpManifest] = useState<any | null>(null);
  const [pendingApproval, setPendingApproval] = useState<ApprovalRequest | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [toast, setToast] = useState<string>("");
  const wsRef = useRef<WebSocket | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const loadAll = async () => {
    try {
      const [st, cfg, rList, wList, rcp, mem, ev, mcp, wins] = await Promise.all([
        api.status(),
        api.getSettings(),
        api.listRuns(),
        api.listWorkflows(),
        api.listReceipts(),
        api.listMemory(),
        api.listEvals(),
        api.mcpTools(),
        api.listWindows(),
      ]);
      setStatus(st);
      setLang((st.app_language as Lang) || "hi");
      setSettings(cfg);
      setRuns(rList);
      if (rList.length > 0 && !activeRun) setActiveRun(rList[0]);
      setWorkflows(wList);
      setReceipts(rcp);
      setMemories(mem);
      setEvals(ev);
      setMcpManifest(mcp);
      setWindows(wins.windows ?? []);
    } catch (err) {
      console.error("Holi initial load error:", err);
    }
  };

  useEffect(() => {
    loadAll();
    // Initial SoM preview
    api.parseScreen({ prefer_synthetic: true, include_uia: true }).then(setParsedScreen).catch(() => {});

    // WebSocket live event stream
    const connect = () => {
      const ws = new WebSocket(wsUrl());
      wsRef.current = ws;
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => {
        setWsConnected(false);
        setTimeout(connect, 2500);
      };
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "run_created" || msg.type === "run_updated") {
            const run = msg.payload as RunState;
            setActiveRun(run);
            setRuns((prev) => {
              const filtered = prev.filter((x) => x.id !== run.id);
              return [run, ...filtered].slice(0, 40);
            });
            if (run.pending_approval) setPendingApproval(run.pending_approval);
            if (run.status === "completed") {
              api.listMemory().then(setMemories).catch(() => {});
              api.status().then(setStatus).catch(() => {});
            }
          } else if (msg.type === "screen_update") {
            setParsedScreen(msg.payload as ParsedScreen);
          } else if (msg.type === "approval_required") {
            setPendingApproval(msg.payload as ApprovalRequest);
          } else if (msg.type === "emergency_stop") {
            setPendingApproval(null);
            api.status().then(setStatus).catch(() => {});
            showToast("Emergency Stop triggered!");
          }
        } catch {}
      };
    };
    connect();

    return () => {
      wsRef.current?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const t = copy[lang];

  const handleStartRun = async (goal: string, mode: string, policy: RouterPolicy, backend: ExecutionBackend) => {
    const run = await api.createRun({ goal, mode, router_policy: policy, backend });
    setActiveRun(run);
    setTab("studio");
  };

  const handlePauseResume = async (run: RunState) => {
    const updated = run.status === "paused" ? await api.resumeRun(run.id) : await api.pauseRun(run.id);
    setActiveRun(updated);
  };

  const handleCompile = async (run: RunState) => {
    const wf = await api.compileWorkflow({ run_id: run.id, name: run.goal.slice(0, 48) });
    setWorkflows((prev) => [wf, ...prev]);
    api.mcpTools().then(setMcpManifest).catch(() => {});
    showToast(`Compiled "${wf.name}" (0 LLM calls on replay)`);
  };

  const handleToggleLang = async () => {
    const next: Lang = lang === "hi" ? "en" : "hi";
    setLang(next);
    await api.updateSettings({ app_language: next }).catch(() => {});
  };

  const handleKill = async () => {
    await api.killAll();
    api.status().then(setStatus).catch(() => {});
    showToast(lang === "hi" ? "सभी टास्क तुरंत रोक दिए गए!" : "All active runs stopped!");
  };

  const handleResetKill = async () => {
    await api.resetKill();
    api.status().then(setStatus).catch(() => {});
  };

  const handleApproval = async (decision: "approved" | "denied", remember = false) => {
    if (!pendingApproval) return;
    await api.decideApproval(pendingApproval.id, decision, remember);
    setPendingApproval(null);
  };

  const navItems: Array<{ id: TabId; label: string; icon: React.FC<{ className?: string }> }> = [
    { id: "live", label: t.nav.live, icon: Mic },
    { id: "studio", label: t.nav.studio, icon: Sparkles },
    { id: "grounding", label: t.nav.grounding, icon: Eye },
    { id: "workflows", label: t.nav.workflows, icon: Workflow },
    { id: "code", label: t.nav.code, icon: Terminal },
    { id: "browser", label: t.nav.browser, icon: Globe },
    { id: "memory", label: t.nav.memory, icon: BookOpen },
    { id: "mcp", label: t.nav.mcp, icon: Plug },
    { id: "settings", label: t.nav.settings, icon: Settings },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-[#0B0D14] text-slate-100">
      {/* Subtle Holi ambient glow */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-32 -top-32 h-96 w-96 rounded-full bg-orange-500/10 blur-3xl" />
        <div className="absolute right-0 top-12 h-96 w-96 rounded-full bg-pink-500/10 blur-3xl" />
        <div className="absolute bottom-0 left-1/3 h-80 w-80 rounded-full bg-cyan-500/10 blur-3xl" />
      </div>

      {/* Sidebar */}
      <aside className="relative z-10 flex w-64 shrink-0 flex-col border-r border-slate-800/80 bg-[#0E111B]/90 px-3 py-4 backdrop-blur-xl">
        <div className="mb-5 flex items-center gap-3 px-2">
          <div className="holi-gradient-bg flex h-10 w-10 items-center justify-center rounded-2xl text-lg font-black text-white shadow-lg shadow-pink-500/25">
            हो
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight">
              <span className="holi-gradient-text">Holi</span> <span className="text-sm text-slate-300">(होली)</span>
            </div>
            <div className="text-[10px] font-medium text-slate-400">{t.brandSubtitle}</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-gradient-to-r from-pink-500/20 via-violet-500/15 to-cyan-500/10 text-white ring-1 ring-pink-500/35"
                    : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-100"
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? "text-pink-300" : "text-slate-500"}`} />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="mt-4 space-y-2 rounded-xl border border-slate-800 bg-[#0B0E17] p-3 text-[11px] text-slate-400">
          <div className="flex items-center justify-between">
            <span>Target</span>
            <span className="font-mono text-cyan-300">win32-x64</span>
          </div>
          <div className="flex items-center justify-between">
            <span>Live Stream</span>
            <span className={`font-semibold ${wsConnected ? "text-emerald-400" : "text-amber-400"}`}>
              {wsConnected ? "● Connected" : "○ Reconnecting"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Sources</span>
            <span className="text-pink-300">{status?.sources_synthesized ?? 14} Combined</span>
          </div>
          {status && (
            <div className="flex items-center justify-between">
              <span>RAM / CPU</span>
              <span className="font-mono text-slate-300">{status.memory_percent}% / {status.cpu_percent}%</span>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="flex items-center justify-between border-b border-slate-800/80 bg-[#0E111B]/75 px-6 py-3 backdrop-blur-xl">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="emerald">v{status?.version ?? "1.0.0"}</Badge>
            <Badge tone={status?.llm_cloud_ready ? "cyan" : "slate"}>
              Cloud VLM: {status?.llm_cloud_ready ? "Ready" : "Offline Demo"}
            </Badge>
            <Badge tone={status?.llm_local_ready ? "violet" : "slate"}>
              Edge VLA: {status?.llm_local_ready ? "Active" : "Standby"}
            </Badge>
            <Badge tone="saffron">Kill Hotkey: Alt+Shift+Q</Badge>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleToggleLang}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800/70 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <Languages className="h-3.5 w-3.5 text-cyan-300" />
              {lang === "hi" ? "English" : "हिन्दी"}
            </button>
            {status?.is_killed ? (
              <button
                onClick={handleResetKill}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-semibold text-emerald-200"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                {t.resetSafety}
              </button>
            ) : (
              <button
                onClick={handleKill}
                className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-1.5 text-xs font-bold text-white shadow-lg shadow-rose-600/25 transition hover:bg-rose-500"
              >
                <OctagonX className="h-3.5 w-3.5" />
                {t.emergencyStop}
              </button>
            )}
          </div>
        </header>

        {/* Scrollable View */}
        <main className="flex-1 overflow-y-auto p-6">
          {tab === "live" && (
            <LiveView
              lang={lang}
              onConfigChanged={() => {
                api.status().then(setStatus).catch(() => {});
                api.getSettings().then(setSettings).catch(() => {});
              }}
            />
          )}
          {tab === "studio" && (
            <StudioView
              lang={lang}
              activeRun={activeRun}
              recentRuns={runs}
              parsedScreen={parsedScreen}
              onStartRun={handleStartRun}
              onSelectRun={setActiveRun}
              onPauseResume={handlePauseResume}
              onCompileWorkflow={handleCompile}
              onRefreshScreen={async () => {
                setParsedScreen(await api.parseScreen({ prefer_synthetic: true, include_uia: true }));
              }}
            />
          )}
          {tab === "grounding" && (
            <GroundingView
              parsedScreen={parsedScreen}
              windows={windows}
              onParse={async (preferSynthetic, includeUia) => {
                const res = await api.parseScreen({ prefer_synthetic: preferSynthetic, include_uia: includeUia });
                setParsedScreen(res);
              }}
            />
          )}
          {tab === "workflows" && (
            <WorkflowsView
              workflows={workflows}
              receipts={receipts}
              evals={evals}
              onReplay={async (wfId, backend) => {
                const res = await api.replayWorkflow(wfId, { backend });
                api.listWorkflows().then(setWorkflows).catch(() => {});
                api.listReceipts().then(setReceipts).catch(() => {});
                return res;
              }}
              onDelete={async (wfId) => {
                await api.deleteWorkflow(wfId);
                setWorkflows((prev) => prev.filter((w) => w.id !== wfId));
                api.mcpTools().then(setMcpManifest).catch(() => {});
              }}
              onRunEval={async () => {
                const res = await api.runEval();
                setEvals((prev) => [res, ...prev]);
              }}
            />
          )}
          {tab === "code" && (
            <CodeView onExec={(command, shell, backend) => api.execCode({ command, shell, backend })} />
          )}
          {tab === "browser" && (
            <BrowserView onInspect={(url, backend) => api.inspectBrowser({ url, backend })} />
          )}
          {tab === "memory" && (
            <MemoryView
              memories={memories}
              onAdd={async (p) => {
                const entry = await api.addMemory(p);
                setMemories((prev) => [entry, ...prev]);
              }}
            />
          )}
          {tab === "mcp" && <McpView manifest={mcpManifest} />}
          {tab === "settings" && (
            <SettingsView
              settings={settings}
              onSave={async (patch) => {
                const updated = await api.updateSettings(patch);
                setSettings(updated);
                api.status().then(setStatus).catch(() => {});
              }}
            />
          )}
        </main>
      </div>

      {/* Human-in-the-Loop Safety Approval Modal */}
      {pendingApproval && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-orange-500/40 bg-[#121622] p-5 shadow-2xl">
            <div className="flex items-center gap-2 text-orange-300">
              <AlertTriangle className="h-5 w-5" />
              <h3 className="text-base font-bold">{t.safetyModalTitle}</h3>
            </div>
            <p className="mt-2 text-sm text-slate-200">{pendingApproval.summary}</p>
            <div className="mt-2 flex gap-2">
              <Badge tone={riskTone(pendingApproval.risk_level)}>Risk: {pendingApproval.risk_level.toUpperCase()}</Badge>
              <Badge tone="cyan">{pendingApproval.modality}</Badge>
            </div>
            <pre className="mt-3 max-h-40 overflow-auto rounded-xl bg-[#080A10] p-3 font-mono text-[11px] text-slate-300">
              {JSON.stringify(pendingApproval.details, null, 2)}
            </pre>
            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <button
                onClick={() => handleApproval("denied")}
                className="rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200"
              >
                {t.deny}
              </button>
              <button
                onClick={() => handleApproval("approved", true)}
                className="rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 text-xs font-medium text-cyan-200"
              >
                {t.approveRemember}
              </button>
              <button
                onClick={() => handleApproval("approved", false)}
                className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white"
              >
                {t.approveOnce}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded-xl border border-pink-500/40 bg-[#171C2B] px-4 py-2.5 text-xs font-medium text-white shadow-2xl">
          {toast}
        </div>
      )}
    </div>
  );
}
