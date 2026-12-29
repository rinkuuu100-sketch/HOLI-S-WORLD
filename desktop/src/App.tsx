import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Eye,
  Globe,
  Maximize2,
  Mic,
  Minimize2,
  OctagonX,
  Orbit,
  Pin,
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
  const [lang, setLang] = useState<Lang>("en");
  const [expanded, setExpanded] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [overlayEnabled, setOverlayEnabled] = useState(false);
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
  const [toast, setToast] = useState<string>("");
  const wsRef = useRef<WebSocket | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3000);
  };

  const refreshSettings = async () => {
    try {
      const [st, cfg] = await Promise.all([api.status(), api.getSettings()]);
      setStatus(st);
      setSettings(cfg);
      if (st.app_language === "hi" || st.app_language === "en") {
        setLang(st.app_language);
      }
      if (typeof cfg.hologram_overlay_enabled === "boolean") {
        setOverlayEnabled(cfg.hologram_overlay_enabled);
      }
    } catch {}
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
      setLang(st.app_language === "hi" ? "hi" : "en");
      setSettings(cfg);
      const ov = Boolean(cfg?.hologram_overlay_enabled);
      setOverlayEnabled(ov);
      if (ov) {
        (window as any).holiDesktop?.setOverlay?.(true);
      }
      setRuns(rList);
      if (rList.length > 0 && !activeRun) setActiveRun(rList[0]);
      setWorkflows(wList);
      setReceipts(rcp);
      setMemories(mem);
      setEvals(ev);
      setMcpManifest(mcp);
      setWindows(wins.windows ?? []);
    } catch {}
  };

  useEffect(() => {
    loadAll();
    const connect = () => {
      const ws = new WebSocket(wsUrl());
      wsRef.current = ws;
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "run_created" || msg.type === "run_updated") {
            const run = msg.payload as RunState;
            setActiveRun(run);
            setRuns((prev) => [run, ...prev.filter((x) => x.id !== run.id)].slice(0, 40));
            if (run.pending_approval) setPendingApproval(run.pending_approval);
          } else if (msg.type === "screen_update") {
            setParsedScreen(msg.payload as ParsedScreen);
          } else if (msg.type === "approval_required") {
            setPendingApproval(msg.payload as ApprovalRequest);
          } else if (msg.type === "emergency_stop") {
            setPendingApproval(null);
            refreshSettings();
            showToast("STOP!");
          }
        } catch {}
      };
      ws.onclose = () => setTimeout(connect, 2500);
    };
    connect();
    return () => wsRef.current?.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const t = copy[lang];

  const handleToggleExpand = async () => {
    const next = !expanded;
    setExpanded(next);
    await (window as any).holiDesktop?.setWindowMode?.(next ? "expanded" : "compact");
  };

  const handleTogglePin = async () => {
    const res = await (window as any).holiDesktop?.togglePin?.();
    if (typeof res === "boolean") setPinned(res);
  };

  const handleToggleOverlay = async (nextVal?: boolean) => {
    const next = typeof nextVal === "boolean" ? nextVal : !overlayEnabled;
    setOverlayEnabled(next);
    try {
      await (window as any).holiDesktop?.setOverlay?.(next);
    } catch {}
    try {
      const updated = await api.updateSettings({ hologram_overlay_enabled: next });
      setSettings(updated);
    } catch {}
  };

  const handleLangChange = async (nextLang: Lang) => {
    setLang(nextLang);
    try {
      // Strictly changes UI language ONLY — never modifies providers.live_language
      const updated = await api.updateSettings({ app_language: nextLang });
      setSettings(updated);
      const st = await api.status();
      setStatus(st);
    } catch {}
  };

  const handleSaveSettings = async (patch: Record<string, any>) => {
    const updated = await api.updateSettings(patch);
    setSettings(updated);
    if (patch.app_language === "hi" || patch.app_language === "en") {
      setLang(patch.app_language);
    }
    if (typeof patch.hologram_overlay_enabled === "boolean") {
      setOverlayEnabled(patch.hologram_overlay_enabled);
      try {
        await (window as any).holiDesktop?.setOverlay?.(patch.hologram_overlay_enabled);
      } catch {}
    }
    const st = await api.status();
    setStatus(st);
    return updated;
  };

  const handleKill = async () => {
    await api.killAll();
    refreshSettings();
    showToast(lang === "hi" ? "रोक दिया गया!" : "Stopped!");
  };

  const handleResetKill = async () => {
    await api.resetKill();
    refreshSettings();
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

  /* ---------- DEFAULT COMPACT MODE (Sleek 440×690 Floating Voice Companion) ---------- */
  if (!expanded) {
    return (
      <div className="flex h-screen flex-col overflow-hidden bg-[#0B0D14] text-slate-100">
        <div className="pointer-events-none fixed inset-0 overflow-hidden">
          <div className="absolute -left-24 -top-24 h-64 w-64 rounded-full bg-orange-500/12 blur-3xl" />
          <div className="absolute -right-24 top-10 h-64 w-64 rounded-full bg-pink-500/12 blur-3xl" />
          <div className="absolute bottom-0 left-1/3 h-64 w-64 rounded-full bg-cyan-500/12 blur-3xl" />
        </div>

        {/* Ultra-slim Top Bar */}
        <header className="relative z-10 flex items-center justify-between border-b border-slate-800/70 bg-[#0E111B]/85 px-4 py-2.5 backdrop-blur-xl">
          <div className="flex items-center gap-2">
            {tab === "settings" ? (
              <button
                onClick={() => setTab("live")}
                className="rounded-lg p-1 text-slate-300 hover:bg-slate-800 hover:text-white"
                title={t.backToVoice}
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
            ) : (
              <div className="holi-gradient-bg flex h-7 w-7 items-center justify-center rounded-xl text-xs font-black text-white">
                हो
              </div>
            )}
            <span className="text-sm font-bold">
              <span className="holi-gradient-text">Holi</span>{" "}
              <span className="text-[11px] font-normal text-slate-400">v{status?.version ?? "4.0.0"}</span>
            </span>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={() => handleToggleOverlay()}
              title={t.overlayBtn}
              className={`rounded-lg p-1.5 transition ${
                overlayEnabled ? "bg-violet-500/25 text-violet-200 ring-1 ring-violet-400/40" : "text-slate-400 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Orbit className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={handleTogglePin}
              title={pinned ? t.unpin : t.pinOnTop}
              className={`rounded-lg p-1.5 transition ${
                pinned ? "bg-pink-500/20 text-pink-300" : "text-slate-400 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Pin className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setTab(tab === "settings" ? "live" : "settings")}
              title={t.settingsTitle}
              className={`rounded-lg p-1.5 transition ${
                tab === "settings" ? "bg-cyan-500/20 text-cyan-200" : "text-slate-400 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Settings className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={handleToggleExpand}
              title={t.expandStudio}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <Maximize2 className="h-3.5 w-3.5" />
            </button>
            {status?.is_killed ? (
              <button
                onClick={handleResetKill}
                title={t.resetSafety}
                className="ml-1 rounded-lg bg-emerald-500/20 p-1.5 text-emerald-300"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                onClick={handleKill}
                title={`${t.emergencyStop} (Alt+Shift+Q)`}
                className="ml-1 rounded-lg bg-rose-600 p-1.5 text-white hover:bg-rose-500"
              >
                <OctagonX className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </header>

        {/* Compact Body: Voice Home OR Clean Settings */}
        <main className="relative z-10 flex-1 overflow-y-auto p-4">
          {tab === "settings" ? (
            <SettingsView
              compact
              lang={lang}
              onLangChange={handleLangChange}
              overlayEnabled={overlayEnabled}
              onToggleOverlay={handleToggleOverlay}
              settings={settings}
              onSave={handleSaveSettings}
              onTest={(payload) => api.testConnection(payload)}
            />
          ) : (
            <LiveView
              compact
              lang={lang}
              onOpenSettings={() => setTab("settings")}
              onConfigChanged={refreshSettings}
            />
          )}
        </main>

        {toast && (
          <div className="fixed bottom-3 right-3 z-50 rounded-lg border border-pink-500/40 bg-[#171C2B] px-3 py-1.5 text-[11px] font-medium text-white shadow-xl">
            {toast}
          </div>
        )}
      </div>
    );
  }

  /* ---------- EXPANDED FULL STUDIO MODE (On Demand Only) ---------- */
  return (
    <div className="flex h-screen overflow-hidden bg-[#0B0D14] text-slate-100">
      <aside className="flex w-60 shrink-0 flex-col border-r border-slate-800/80 bg-[#0E111B]/95 px-3 py-4">
        <div className="mb-4 flex items-center justify-between px-2">
          <div className="flex items-center gap-2">
            <div className="holi-gradient-bg flex h-8 w-8 items-center justify-center rounded-xl text-sm font-black text-white">
              हो
            </div>
            <div className="text-base font-bold">
              <span className="holi-gradient-text">Holi</span>
            </div>
          </div>
          <button
            onClick={handleToggleExpand}
            title={t.miniMode}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <Minimize2 className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium transition ${
                  active ? "bg-pink-500/20 text-white ring-1 ring-pink-500/40" : "text-slate-400 hover:bg-slate-800/60"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </button>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800/80 bg-[#0E111B]/80 px-5 py-2.5">
          <div className="flex items-center gap-2">
            <Badge tone="emerald">v{status?.version ?? "4.0.0"}</Badge>
            <Badge tone="cyan">Alt+Space • Ctrl+Shift+Space</Badge>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => handleToggleOverlay()}
              title={t.overlayBtn}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs transition ${
                overlayEnabled
                  ? "border-violet-500/50 bg-violet-500/20 text-violet-200"
                  : "border-slate-700 text-slate-300 hover:bg-slate-800"
              }`}
            >
              <Orbit className="h-3.5 w-3.5" /> {t.overlayBtn}
            </button>
            <button onClick={handleToggleExpand} className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800">
              {t.miniMode}
            </button>
            <button onClick={handleKill} className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1 text-xs font-bold text-white">
              <OctagonX className="h-3.5 w-3.5" /> {t.emergencyStop}
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-5">
          {tab === "live" && (
            <LiveView compact={false} lang={lang} onOpenSettings={() => setTab("settings")} onConfigChanged={refreshSettings} />
          )}
          {tab === "studio" && (
            <StudioView
              lang={lang}
              activeRun={activeRun}
              recentRuns={runs}
              parsedScreen={parsedScreen}
              onStartRun={async (goal, mode, policy: RouterPolicy, backend: ExecutionBackend) => {
                setActiveRun(await api.createRun({ goal, mode, router_policy: policy, backend }));
              }}
              onSelectRun={setActiveRun}
              onPauseResume={async (run) => {
                setActiveRun(run.status === "paused" ? await api.resumeRun(run.id) : await api.pauseRun(run.id));
              }}
              onCompileWorkflow={async (run) => {
                const wf = await api.compileWorkflow({ run_id: run.id, name: run.goal.slice(0, 48) });
                setWorkflows((p) => [wf, ...p]);
                showToast(`Compiled "${wf.name}"`);
              }}
              onRefreshScreen={async () => {
                setParsedScreen(await api.parseScreen({ prefer_synthetic: true, include_uia: true }));
              }}
            />
          )}
          {tab === "grounding" && (
            <GroundingView
              parsedScreen={parsedScreen}
              windows={windows}
              onParse={async (ps, iu) => setParsedScreen(await api.parseScreen({ prefer_synthetic: ps, include_uia: iu }))}
            />
          )}
          {tab === "workflows" && (
            <WorkflowsView
              workflows={workflows}
              receipts={receipts}
              evals={evals}
              onReplay={async (wfId, b) => {
                const res = await api.replayWorkflow(wfId, { backend: b });
                api.listReceipts().then(setReceipts).catch(() => {});
                return res;
              }}
              onDelete={async (wfId) => {
                await api.deleteWorkflow(wfId);
                setWorkflows((p) => p.filter((w) => w.id !== wfId));
              }}
              onRunEval={async () => {
                const res = await api.runEval();
                setEvals((p) => [res, ...p]);
              }}
            />
          )}
          {tab === "code" && <CodeView onExec={(c, s, b) => api.execCode({ command: c, shell: s, backend: b })} />}
          {tab === "browser" && <BrowserView onInspect={(u, b) => api.inspectBrowser({ url: u, backend: b })} />}
          {tab === "memory" && (
            <MemoryView
              memories={memories}
              onAdd={async (p) => {
                const entry = await api.addMemory(p);
                setMemories((m) => [entry, ...m]);
              }}
            />
          )}
          {tab === "mcp" && <McpView manifest={mcpManifest} />}
          {tab === "settings" && (
            <SettingsView
              lang={lang}
              onLangChange={handleLangChange}
              overlayEnabled={overlayEnabled}
              onToggleOverlay={handleToggleOverlay}
              settings={settings}
              onSave={handleSaveSettings}
              onTest={(payload) => api.testConnection(payload)}
            />
          )}
        </main>
      </div>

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
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button onClick={() => handleApproval("denied")} className="rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-200">
                {t.deny}
              </button>
              <button onClick={() => handleApproval("approved", true)} className="rounded-xl bg-cyan-600/30 px-3 py-2 text-xs text-cyan-200">
                {t.approveRemember}
              </button>
              <button onClick={() => handleApproval("approved", false)} className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white">
                {t.approveOnce}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

