import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  OctagonX,
  Orbit,
  Pin,
  RotateCcw,
  Settings,
} from "lucide-react";
import { api, apiV413, wsUrl } from "./lib/api";
import { copy, type Lang } from "./lib/i18n";
import type { CaptionLang } from "./lib/captionScript";
import { Badge, riskTone } from "./components/Badge";
import { getHologramMeta, type HologramState } from "./components/HoliHologram";
import { AvatarCustomizer } from "./components/AvatarCustomizer";
import { OrbitCustomizer } from "./components/OrbitCustomizer";
import { CameraFaceTracker, type GazeMode } from "./components/CameraFaceTracker";
import { MiniBrowserPanel } from "./components/MiniBrowserPanel";
import { HoliNotesPanel } from "./components/HoliNotesPanel";
import { SpotlightModal } from "./components/SpotlightModal";
import { OrganizedSettingsHub } from "./components/OrganizedSettingsHub";
import { PrismHomeView } from "./views/PrismHomeView";
import { DesignPreviewsView } from "./views/DesignPreviewsView";
import { StudioView } from "./views/StudioView";
import { GroundingView } from "./views/GroundingView";
import { WorkflowsView } from "./views/WorkflowsView";
import { AssistantView } from "./views/AssistantView";
import { PowerHubView } from "./views/PowerHubView";
import { BrowserView, CodeView, McpView, MemoryView, SettingsView } from "./views/ToolsViews";
import { IssueLogView } from "./views/IssueLogView";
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

type TabId =
  | "voice"
  | "studio"
  | "notes"
  | "assistant"
  | "power"
  | "grounding"
  | "workflows"
  | "code"
  | "browser"
  | "logs"
  | "memory"
  | "mcp"
  | "settings"
  | "previews";

export type GlassVariant = "aurora" | "crystal" | "mercury" | "prism_sync" | "sunset" | "emerald" | "midnight";
export type OverlayMode = "orbit" | "companion";

const GLASS_VARIATIONS: Array<{ id: GlassVariant; labelHi: string; labelEn: string; swatch: string; accentHex: string }> = [
  { id: "aurora", labelHi: "ऑरोरा ग्लास", labelEn: "Aurora Glass", swatch: "linear-gradient(135deg,#0D9488,#E97817)", accentHex: "#0D9488" },
  { id: "crystal", labelHi: "क्रिस्टल मिस्ट", labelEn: "Crystal Mist", swatch: "linear-gradient(135deg,#E0F2FE,#FBCFE8)", accentHex: "#38BDF8" },
  { id: "mercury", labelHi: "मर्करी डार्क", labelEn: "Obsidian Mercury", swatch: "linear-gradient(135deg,#94A3B8,#1E293B)", accentHex: "#94A3B8" },
  { id: "prism_sync", labelHi: "प्रिज्म सिंक", labelEn: "Prism Sync", swatch: "linear-gradient(135deg,#E1306C,#4F46E5,#0D9488)", accentHex: "#E1306C" },
  { id: "sunset", labelHi: "सनसेट एम्बर", labelEn: "Sunset", swatch: "linear-gradient(135deg,#F97316,#F43F5E)", accentHex: "#F97316" },
  { id: "emerald", labelHi: "एमरल्ड", labelEn: "Emerald", swatch: "linear-gradient(135deg,#10B981,#06B6D4)", accentHex: "#10B981" },
  { id: "midnight", labelHi: "मिडनाइट", labelEn: "Midnight", swatch: "linear-gradient(135deg,#6366F1,#A855F7)", accentHex: "#8B5CF6" },
];

export default function App() {
  const [lang, setLang] = useState<Lang>("en");
  const [captionLang, setCaptionLang] = useState<CaptionLang>(() => {
    try {
      const s = localStorage.getItem("holi_caption_lang");
      if (s === "hinglish" || s === "en" || s === "hi") return s;
    } catch {}
    return "hinglish";
  });
  const [overlayMode, setOverlayMode] = useState<OverlayMode>(() => {
    try {
      const m = localStorage.getItem("holi_overlay_avatar_mode");
      if (m === "orbit" || m === "companion") return m;
    } catch {}
    return "companion";
  });
  const [glass, setGlass] = useState<GlassVariant>(() => {
    try {
      const saved = localStorage.getItem("holi_glass_variant");
      if (
        saved === "aurora" ||
        saved === "crystal" ||
        saved === "mercury" ||
        saved === "prism_sync" ||
        saved === "sunset" ||
        saved === "emerald" ||
        saved === "midnight"
      ) {
        return saved;
      }
    } catch {}
    return "aurora";
  });
  const [tab, setTab] = useState<TabId>("voice");
  const [pinned, setPinned] = useState(false);
  const [overlayEnabled, setOverlayEnabled] = useState(true);
  const [captionsEnabled, setCaptionsEnabled] = useState(true);
  const [hologramState, setHologramState] = useState<HologramState>("idle");
  const [hologramCaption, setHologramCaption] = useState<string>("");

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
  const [studioOpen, setStudioOpen] = useState(false);
  const [gazeMode, setGazeMode] = useState<GazeMode>("auto");
  const [activeGazeSource, setActiveGazeSource] = useState<string>("eye");
  const [speakerGender, setSpeakerGender] = useState<"auto" | "male" | "female">("auto");
  const [spotlightOpen, setSpotlightOpen] = useState(false);
  const [classicSettings, setClassicSettings] = useState(false);
  const [miniQuery, setMiniQuery] = useState("");
  const isMiniBrowserWindow = typeof window !== "undefined" && window.location.hash.includes("mini-browser");

  useEffect(() => {
    const desk = (window as any).holiDesktop;
    if (!desk) return;
    const unGaze = desk.onGazeState?.((st: any) => {
      if (st?.mode) setGazeMode(st.mode);
      if (st?.activeSource) setActiveGazeSource(st.activeSource);
    });
    const unShort = desk.onShortcutAction?.((p: any) => {
      if (p?.action === "spotlight") setSpotlightOpen((v) => !v);
      else if (p?.action === "clipboard") setTab("power");
      else if (p?.action === "mini_browser_search" && p?.query) setMiniQuery(String(p.query));
      else if (p?.action === "screenshot") void apiV413.takeScreenshot("fullscreen");
    });
    const unAct = desk.onOverlayAction?.((act: string) => {
      if (act === "toggle-notes") setTab((prev) => (prev === "notes" ? "voice" : "notes"));
    });
    return () => { unGaze?.(); unShort?.(); unAct?.(); };
  }, []);

  const isDarkGlass = glass !== "crystal";
  const activeAccentHex = GLASS_VARIATIONS.find((v) => v.id === glass)?.accentHex ?? "#0D9488";
  const defaultBackend: ExecutionBackend = (status?.default_backend as ExecutionBackend) || "local_windows";

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2800);
  };

  useEffect(() => {
    document.documentElement.setAttribute("data-glass", glass);
    document.documentElement.classList.toggle("dark", isDarkGlass);
    try {
      localStorage.setItem("holi_glass_variant", glass);
    } catch {}
    // Immediately push main interface theme accent to floating overlay (LOG-0059)
    (window as any).holiDesktop?.sendOverlayState?.({ themeAccentHex: activeAccentHex });
  }, [glass, isDarkGlass, activeAccentHex]);

  useEffect(() => {
    const meta = getHologramMeta(hologramState);
    const [r1, g1, b1] = meta.rgb[0];
    const [r2, g2, b2] = meta.rgb[2];
    document.documentElement.style.setProperty("--holi-sync-color", `rgba(${r1}, ${g1}, ${b1}, 0.42)`);
    document.documentElement.style.setProperty("--holi-sync-color-2", `rgba(${r2}, ${g2}, ${b2}, 0.34)`);
  }, [hologramState]);

  const setHolo = useCallback((next: HologramState, caption?: string) => {
    setHologramState(next);
    setHologramCaption(caption ?? "");
  }, []);

  const syncOverlay = useCallback((payload: {
    state: HologramState;
    level: number;
    label: string;
    micActive: boolean;
    captionsEnabled: boolean;
    captionText: string;
    captionImageUrl?: string;
    errorText?: string;
  }) => {
    (window as any).holiDesktop?.sendOverlayState?.({
      ...payload,
      themeAccentHex: activeAccentHex,
      overlayMode,
      captionLang,
    });
  }, [activeAccentHex, overlayMode, captionLang]);

  const syncOverlayLip = useCallback((payload: {
    active?: boolean;
    reset?: boolean;
    source?: "gemini" | "tts";
    speechId?: string;
    delta?: string;
    text?: string;
    pace?: number;
    boundaryChar?: number;
    rms?: number;
    peak?: number;
    micLevel?: number;
    low?: number;
    mid?: number;
    high?: number;
    errorText?: string;
  }) => {
    (window as any).holiDesktop?.sendOverlayLip?.(payload);
  }, []);

  const handleToggleCaptions = useCallback(async (nextVal?: boolean) => {
    setCaptionsEnabled((prev) => {
      const next = typeof nextVal === "boolean" ? nextVal : !prev;
      api.updateSettings({ live_captions_enabled: next }).catch(() => {});
      return next;
    });
  }, []);

  const refreshSettings = async () => {
    try {
      const [st, cfg] = await Promise.all([api.status(), api.getSettings()]);
      setStatus(st);
      setSettings(cfg);
      if (st.app_language === "hi" || st.app_language === "en") setLang(st.app_language);
      if (typeof cfg.live_captions_enabled === "boolean") setCaptionsEnabled(cfg.live_captions_enabled);
      if (typeof cfg.hologram_overlay_enabled === "boolean") setOverlayEnabled(cfg.hologram_overlay_enabled);
      if (st.is_killed) setHolo("stopped");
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
      if (typeof cfg?.live_captions_enabled === "boolean") setCaptionsEnabled(cfg.live_captions_enabled);
      const ov = cfg?.hologram_overlay_enabled !== false;
      setOverlayEnabled(ov);
      (window as any).holiDesktop?.setOverlay?.(ov);
      if (st.is_killed) setHolo("stopped");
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
            if (run.pending_approval) {
              setPendingApproval(run.pending_approval);
              setHolo("approval", run.pending_approval.summary);
            } else if (run.status === "completed") {
              setHolo("done", run.final_summary || undefined);
            } else if (run.status === "stopped") {
              setHolo("stopped");
            }
          } else if (msg.type === "screen_update") {
            setParsedScreen(msg.payload as ParsedScreen);
          } else if (msg.type === "approval_required") {
            const req = msg.payload as ApprovalRequest;
            setPendingApproval(req);
            setHolo("approval", req.summary);
          } else if (msg.type === "emergency_stop") {
            setPendingApproval(null);
            setHolo("stopped");
            refreshSettings();
            showToast(lang === "hi" ? "रोक दिया गया!" : "Emergency stop engaged");
          }
        } catch {}
      };
      ws.onclose = () => setTimeout(connect, 2500);
    };
    connect();

    const unsubOverlay = (window as any).holiDesktop?.onOverlayAction?.((action: string) => {
      if (action === "open-settings") setTab("settings");
      else if (action === "open-main") setTab("voice");
      else if (action === "hide-overlay") {
        setOverlayEnabled(false);
        api.updateSettings({ hologram_overlay_enabled: false }).catch(() => {});
      } else if (action === "mode:orbit" || action === "mode:companion") {
        const nextMode: OverlayMode = action === "mode:orbit" ? "orbit" : "companion";
        setOverlayMode(nextMode);
        try { localStorage.setItem("holi_overlay_avatar_mode", nextMode); } catch {}
        api.updateSettings({ overlay_mode: nextMode }).catch(() => {});
      } else if (action.startsWith("caption-lang:")) {
        const code = action.split(":")[1];
        if (code === "hinglish" || code === "en" || code === "hi") {
          setCaptionLang(code);
          try { localStorage.setItem("holi_caption_lang", code); } catch {}
          api.updateSettings({ caption_language: code }).catch(() => {});
        }
      }
    });

    return () => {
      unsubOverlay?.();
      wsRef.current?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCaptionLangChange = useCallback((next: CaptionLang) => {
    setCaptionLang(next);
    try { localStorage.setItem("holi_caption_lang", next); } catch {}
    api.updateSettings({ caption_language: next }).catch(() => {});
    (window as any).holiDesktop?.sendOverlayState?.({ captionLang: next });
  }, []);

  const handleOverlayModeChange = useCallback((next: OverlayMode) => {
    setOverlayMode(next);
    try { localStorage.setItem("holi_overlay_avatar_mode", next); } catch {}
    api.updateSettings({ overlay_mode: next }).catch(() => {});
    (window as any).holiDesktop?.sendOverlayState?.({ overlayMode: next });
  }, []);

  const t = copy[lang];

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
      const updated = await api.updateSettings({ app_language: nextLang });
      setSettings(updated);
      setStatus(await api.status());
    } catch {}
  };

  const handleSaveSettings = async (patch: Record<string, any>) => {
    const updated = await api.updateSettings(patch);
    setSettings(updated);
    if (patch.app_language === "hi" || patch.app_language === "en") setLang(patch.app_language);
    if (typeof patch.live_captions_enabled === "boolean") setCaptionsEnabled(patch.live_captions_enabled);
    if (typeof patch.hologram_overlay_enabled === "boolean") {
      setOverlayEnabled(patch.hologram_overlay_enabled);
      try {
        await (window as any).holiDesktop?.setOverlay?.(patch.hologram_overlay_enabled);
      } catch {}
    }
    setStatus(await api.status());
    return updated;
  };

  const handleKill = async () => {
    await api.killAll();
    setHolo("stopped");
    refreshSettings();
    showToast(lang === "hi" ? "सभी कार्य रोक दिए गए" : "Stopped all actions");
  };

  const handleResetKill = async () => {
    await api.resetKill();
    setHolo("idle");
    refreshSettings();
  };

  const handleApproval = async (decision: "approved" | "denied", remember = false) => {
    if (!pendingApproval) return;
    await api.decideApproval(pendingApproval.id, decision, remember);
    setPendingApproval(null);
    setHolo(decision === "approved" ? "acting" : "idle");
  };

  const primaryNav: Array<{ id: TabId; label: string }> = [
    { id: "voice", label: lang === "hi" ? "वॉइस" : "Voice" },
    { id: "studio", label: lang === "hi" ? "स्टूडियो" : "Studio" },
    { id: "notes", label: lang === "hi" ? "नोटपैड" : "Notes" },
    { id: "assistant", label: lang === "hi" ? "असिस्टेंट" : "Assistant" },
    { id: "power", label: lang === "hi" ? "पावर हब" : "Power Hub" },
    { id: "memory", label: lang === "hi" ? "मेमोरी" : "Memory" },
    { id: "settings", label: lang === "hi" ? "सेटिंग्स" : "Settings" },
  ];

  const secondaryTabs: Array<{ id: TabId; label: string }> = [
    { id: "grounding", label: lang === "hi" ? "विज़न" : "Vision" },
    { id: "workflows", label: lang === "hi" ? "वर्कफ़्लो" : "Flows" },
    { id: "code", label: lang === "hi" ? "कोड" : "Code" },
    { id: "browser", label: lang === "hi" ? "ब्राउज़र" : "Browser" },
    { id: "logs", label: lang === "hi" ? "लॉग" : "Logs" },
    { id: "mcp", label: "MCP" },
    { id: "previews", label: lang === "hi" ? "थीम गैलरी" : "Design Gallery" },
  ];

  if (isMiniBrowserWindow) {
    return (
      <MiniBrowserPanel
        compact
        initialQuery={miniQuery}
        onClose={() => (window as any).holiDesktop?.toggleOverlayBrowser?.({ open: false })}
      />
    );
  }

  return (
    <div className="relative min-h-screen overflow-x-hidden text-[var(--holi-ink)]">
      {/* Live Atmospheric Optical Mesh Backdrop */}
      <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
        <div
          className="liquid-blob absolute -left-24 -top-24 h-[520px] w-[520px] rounded-full blur-[110px]"
          style={{ backgroundColor: "var(--holi-blob-1)" }}
        />
        <div
          className="liquid-blob-delay absolute -right-28 top-12 h-[560px] w-[560px] rounded-full blur-[120px]"
          style={{ backgroundColor: "var(--holi-blob-2)" }}
        />
        <div
          className="liquid-blob absolute bottom-[-160px] left-1/3 h-[540px] w-[540px] rounded-full blur-[120px]"
          style={{ backgroundColor: "var(--holi-blob-3)" }}
        />
      </div>

      {/* Floating Liquid Glass Top Header */}
      <header className="sticky top-0 z-30 px-4 pt-3 sm:px-6">
        <div className="liquid-glass mx-auto flex max-w-[1440px] items-center justify-between gap-4 rounded-2xl px-5 py-3">
          <button
            type="button"
            onClick={() => setTab("voice")}
            className="flex shrink-0 items-center gap-2.5 whitespace-nowrap text-left focus-visible:outline-none"
          >
            <img src="./holi-logo.png" alt="Holi Logo" className="h-8 w-8 rounded-full object-cover ring-1 ring-white/25" />
            <span className="flex items-baseline gap-2">
              <span className="holi-gradient-text text-xl font-bold tracking-tight">Holi</span>
              <span className="text-sm opacity-65">होली</span>
              <span className="hidden text-[11px] opacity-45 sm:inline">v{status?.version ?? "4.13.0"}</span>
            </span>
          </button>

          <nav
            className="hidden items-center gap-1 rounded-xl p-1 md:flex"
            style={{ background: "var(--holi-surface-soft)" }}
          >
            {primaryNav.map((item) => {
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  className={`shrink-0 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-sm transition ${
                    active
                      ? isDarkGlass
                        ? "bg-white/15 font-semibold text-white shadow-sm"
                        : "bg-white/85 font-semibold text-slate-900 shadow-sm"
                      : "opacity-75 hover:opacity-100"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>

          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => handleToggleOverlay()}
              className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition ${
                overlayEnabled
                  ? "border-violet-400/60 bg-violet-500/25 text-violet-200"
                  : "liquid-glass-subtle hover:opacity-90"
              }`}
              title={t.overlayBtn}
              aria-label={t.overlayBtn}
            >
              <Orbit className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={handleTogglePin}
              className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition ${
                pinned
                  ? "border-pink-400/60 bg-pink-500/25 text-pink-200"
                  : "liquid-glass-subtle hover:opacity-90"
              }`}
              title={pinned ? t.unpin : t.pinOnTop}
              aria-label={pinned ? t.unpin : t.pinOnTop}
            >
              <Pin className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => handleLangChange(lang === "hi" ? "en" : "hi")}
              className="liquid-glass-subtle whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-medium transition hover:opacity-90"
              title="Switch UI language (AI voice stays multilingual)"
            >
              {lang === "hi" ? "EN" : "हि"}
            </button>
            <button
              type="button"
              onClick={() => setTab(tab === "settings" ? "voice" : "settings")}
              className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition ${
                tab === "settings" ? "border-white/40 bg-white/25" : "liquid-glass-subtle hover:opacity-90"
              }`}
              title={t.settingsTitle}
              aria-label="Settings"
            >
              <Settings className="h-4 w-4" />
            </button>
            {status?.is_killed ? (
              <button
                type="button"
                onClick={handleResetKill}
                className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                {lang === "hi" ? "रीसेट" : "Reset"}
              </button>
            ) : (
              <button
                type="button"
                onClick={handleKill}
                className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg bg-[#DC2626] px-3 py-1.5 text-xs font-semibold text-white shadow-lg shadow-red-600/20 transition hover:bg-red-700"
                title={`${t.emergencyStop} (Alt+Shift+Q)`}
              >
                <OctagonX className="h-3.5 w-3.5" />
                {lang === "hi" ? "रोकें" : "Stop"}
              </button>
            )}
          </div>
        </div>

        {/* Mobile Nav */}
        <div className="mx-auto mt-2 flex max-w-[1440px] items-center gap-2 overflow-x-auto pb-1 md:hidden">
          {primaryNav.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`liquid-glass-subtle shrink-0 whitespace-nowrap rounded-lg px-3 py-1 text-xs ${
                tab === item.id ? "font-semibold ring-1 ring-white/40" : "opacity-75"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </header>

      {/* Instant 4-Variation Liquid Glass Switcher Strip */}
      <div className="relative z-20 mx-auto mt-3 flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 sm:px-6">
        <div className="text-xs opacity-75">
          {lang === "hi"
            ? "लिक्विड ग्लास वेरिएशन चुनें (पूरे सिस्टम पर तुरंत लाइव बदलेगा):"
            : "Choose a Liquid Glass variation (switches the entire UI live):"}
        </div>
        <div className="liquid-glass inline-flex flex-wrap items-center gap-1 rounded-xl p-1">
          {GLASS_VARIATIONS.map((v) => {
            const active = glass === v.id;
            return (
              <button
                key={v.id}
                type="button"
                onClick={() => setGlass(v.id)}
                className={`inline-flex items-center gap-2 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? isDarkGlass
                      ? "bg-white/20 text-white shadow-sm"
                      : "bg-white/90 text-slate-900 shadow-sm"
                    : "opacity-75 hover:opacity-100"
                }`}
              >
                <span className="h-3 w-3 rounded-full border border-white/50" style={{ background: v.swatch }} />
                <span>{lang === "hi" ? v.labelHi : v.labelEn}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Content — Single Unified Liquid Glass Design */}
      <main className="relative z-10 mx-auto max-w-[1440px] px-4 py-5 sm:px-6">
        {/* Keep PrismHomeView permanently mounted so live voice & overlay stay active across Settings/tabs (Item #14) */}
        <div className={tab === "voice" ? "space-y-3" : "hidden"}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button
                onClick={() => setStudioOpen((v) => !v)}
                className={`px-3 py-1.5 rounded-xl border transition ${studioOpen ? "bg-cyan-500/25 border-cyan-400 text-white" : "liquid-glass-subtle hover:opacity-90"}`}
              >
                {studioOpen ? "Hide Companion Studio" : "Companion Studio (Avatar · Orbit · Camera)"}
              </button>
              <button
                onClick={() => (window as any).holiDesktop?.toggleOverlayBrowser?.({ open: true })}
                className="px-3 py-1.5 rounded-xl liquid-glass-subtle hover:opacity-90"
              >
                Mini-Browser
              </button>
              <button
                onClick={() => setSpotlightOpen(true)}
                className="px-3 py-1.5 rounded-xl liquid-glass-subtle hover:opacity-90"
              >
                Spotlight (Alt+Space)
              </button>
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              <span className="text-slate-400">Speaker:</span>
              {(["auto", "male", "female"] as const).map((g) => (
                <button
                  key={g}
                  onClick={async () => {
                    setSpeakerGender(g);
                    await apiV413.setSpeakerGender(g).catch(() => {});
                  }}
                  className={`px-2 py-1 rounded-lg capitalize border ${speakerGender === g ? "bg-pink-500/25 border-pink-400 text-white" : "bg-white/5 border-white/10 text-slate-300"}`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>

          {studioOpen && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <AvatarCustomizer />
              <OrbitCustomizer />
              <CameraFaceTracker
                gazeMode={gazeMode}
                activeGazeSource={activeGazeSource}
                onGazeModeChange={setGazeMode}
                speakerGender={speakerGender}
                onVisionAnswer={(ans) => showToast(ans.slice(0, 90))}
              />
            </div>
          )}

          <PrismHomeView
            lang={lang}
            captionLang={captionLang}
            onCaptionLangChange={handleCaptionLangChange}
            overlayMode={overlayMode}
            onOverlayModeChange={handleOverlayModeChange}
            hologramState={hologramState}
            hologramCaption={hologramCaption}
            onChangeState={setHolo}
            activeRun={activeRun}
            parsedScreen={parsedScreen}
            defaultBackend={defaultBackend}
            captionsEnabled={captionsEnabled}
            onToggleCaptions={handleToggleCaptions}
            onOpenSettings={() => setTab("settings")}
            onConfigChanged={refreshSettings}
            onSendCommand={(text) => api.liveCommand({ text, backend: defaultBackend })}
            onRunGoal={async (goal) => {
              const run = await api.createRun({
                goal,
                mode: "auto",
                router_policy: "hybrid",
                backend: defaultBackend,
              });
              setActiveRun(run);
              setRuns((prev) => [run, ...prev.filter((r) => r.id !== run.id)].slice(0, 40));
            }}
            onScanScreen={async () => {
              setParsedScreen(
                await api.parseScreen({
                  prefer_synthetic: defaultBackend === "dry_run_sandbox",
                  include_uia: true,
                })
              );
            }}
            onOpenStudio={() => setTab("studio")}
            onSyncOverlay={syncOverlay}
            onSendLipSync={syncOverlayLip}
          />
        </div>

        {tab === "studio" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <StudioView
              lang={lang}
              activeRun={activeRun}
              recentRuns={runs}
              parsedScreen={parsedScreen}
              onStartRun={async (goal, mode, policy: RouterPolicy, backend: ExecutionBackend) => {
                setHolo("thinking", `Planning: ${goal}`);
                const run = await api.createRun({ goal, mode, router_policy: policy, backend });
                setActiveRun(run);
                setHolo("done", run.final_summary || undefined);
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
                setHolo("vision");
                setParsedScreen(await api.parseScreen({ prefer_synthetic: true, include_uia: true }));
                setHolo("done");
              }}
            />
          </div>
        )}

        {tab === "grounding" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <GroundingView
              parsedScreen={parsedScreen}
              windows={windows}
              onParse={async (ps, iu) => {
                setHolo("vision");
                setParsedScreen(await api.parseScreen({ prefer_synthetic: ps, include_uia: iu }));
                setHolo("done");
              }}
            />
          </div>
        )}

        {tab === "workflows" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <WorkflowsView
              workflows={workflows}
              receipts={receipts}
              evals={evals}
              onReplay={async (wfId, b) => {
                setHolo("acting");
                const res = await api.replayWorkflow(wfId, { backend: b });
                api.listReceipts().then(setReceipts).catch(() => {});
                setHolo("done");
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
          </div>
        )}

        {tab === "code" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <CodeView onExec={(c, s, b) => api.execCode({ command: c, shell: s, backend: b })} />
          </div>
        )}

        {tab === "browser" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <BrowserView onInspect={(u, b) => api.inspectBrowser({ url: u, backend: b })} />
          </div>
        )}

        {tab === "memory" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <MemoryView
              memories={memories}
              onAdd={async (p) => {
                const entry = await api.addMemory(p);
                setMemories((m) => [entry, ...m]);
              }}
            />
          </div>
        )}

        {tab === "logs" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <IssueLogView lang={lang} />
          </div>
        )}

        {tab === "mcp" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <McpView manifest={mcpManifest} />
          </div>
        )}

        {tab === "notes" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <HoliNotesPanel />
          </div>
        )}

        {tab === "assistant" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <AssistantView />
          </div>
        )}

        {tab === "power" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <PowerHubView />
          </div>
        )}

        {tab === "settings" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            {classicSettings ? (
              <div className="space-y-3">
                <button
                  onClick={() => setClassicSettings(false)}
                  className="px-3 py-1.5 rounded-xl bg-cyan-500/20 border border-cyan-400/40 text-xs text-cyan-200"
                >
                  ← Back to Organized Settings Hub
                </button>
                <SettingsView
                  lang={lang}
                  onLangChange={handleLangChange}
                  overlayEnabled={overlayEnabled}
                  onToggleOverlay={handleToggleOverlay}
                  settings={settings}
                  onSave={handleSaveSettings}
                  onTest={(payload) => api.testConnection(payload)}
                />
              </div>
            ) : (
              <OrganizedSettingsHub
                settings={settings}
                onSave={async (patch) => {
                  await handleSaveSettings(patch);
                }}
                onOpenClassic={() => setClassicSettings(true)}
              />
            )}
          </div>
        )}

        {tab === "previews" && (
          <div className={isDarkGlass ? "" : "holi-dark-island rounded-2xl bg-[#0D1117]/90 p-5 backdrop-blur-xl"}>
            <DesignPreviewsView
              lang={lang}
              activeGlass={glass}
              onApplyGlass={(variant, label) => {
                setGlass(variant);
                api.updateSettings({ ui_theme: variant }).catch(() => {});
                showToast(lang === "hi" ? `थीम लागू हो गई: ${label}` : `Applied theme: ${label}`);
              }}
            />
          </div>
        )}
      </main>

      <SpotlightModal
        open={spotlightOpen}
        onClose={() => setSpotlightOpen(false)}
        onSelect={(target) => {
          if (target.startsWith("tab:")) setTab(target.slice(4) as TabId);
          else if (target === "action:toggle_mini_browser") (window as any).holiDesktop?.toggleOverlayBrowser?.({ open: true });
          else if (target === "action:screenshot") void apiV413.takeScreenshot("fullscreen");
          else if (target === "action:sync_now") void apiV413.syncNow().then((r) => showToast(r.ok ? "Drive backup synced!" : r.error));
        }}
      />

      {/* Floating Glass Footer */}
      <footer className="relative z-10 mx-auto max-w-[1440px] px-4 pb-5 pt-1 sm:px-6">
        <div className="liquid-glass flex flex-wrap items-center justify-between gap-4 rounded-2xl px-5 py-3 text-xs opacity-90">
          <span>
            Holi v{status?.version ?? "4.13.0"} · {GLASS_VARIATIONS.find((v) => v.id === glass)?.[lang === "hi" ? "labelHi" : "labelEn"]} · {defaultBackend === "local_windows" ? "Live Windows PC" : "Sandbox"}
          </span>
          <div className="flex flex-wrap items-center gap-5">
            {secondaryTabs.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`transition hover:opacity-100 ${tab === item.id ? "font-semibold opacity-100" : "opacity-70"}`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      </footer>

      {/* Approval Modal */}
      {pendingApproval && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md">
          <div className="liquid-glass w-full max-w-md rounded-2xl p-5 shadow-2xl">
            <div className="flex items-center gap-2 text-amber-400">
              <AlertTriangle className="h-5 w-5" />
              <h3 className="text-base font-bold">{t.safetyModalTitle}</h3>
            </div>
            <p className="mt-2 text-sm opacity-90">{pendingApproval.summary}</p>
            <div className="mt-2 flex gap-2">
              <Badge tone={riskTone(pendingApproval.risk_level)}>Risk: {pendingApproval.risk_level.toUpperCase()}</Badge>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button onClick={() => handleApproval("denied")} className="liquid-glass-subtle rounded-lg px-3 py-2 text-xs">
                {t.deny}
              </button>
              <button onClick={() => handleApproval("approved", true)} className="rounded-lg bg-teal-600/25 px-3 py-2 text-xs font-medium text-teal-200">
                {t.approveRemember}
              </button>
              <button onClick={() => handleApproval("approved", false)} className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white">
                {t.approveOnce}
              </button>
            </div>
          </div>
        </div>
      )}

      {toast && (
        <div className="liquid-glass fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-medium shadow-2xl">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-cyan-300" />
          <span className="min-w-0 leading-snug">{toast}</span>
        </div>
      )}
    </div>
  );
}
