import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  Bug,
  CheckCircle2,
  ClipboardCopy,
  Download,
  FileJson,
  Mic,
  MicOff,
  Plus,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import { api, type BackgroundTask, type IssueLogEntry, type IssueLogStats, type ProactiveReport } from "../lib/api";
import type { Lang } from "../lib/i18n";

interface IssueLogViewProps {
  lang: Lang;
  onStatsChange?: (stats: IssueLogStats) => void;
}

const KIND_META: Record<
  IssueLogEntry["kind"],
  { labelEn: string; labelHi: string; cls: string; icon: React.ComponentType<{ className?: string }> }
> = {
  ui_error: {
    labelEn: "UI Error",
    labelHi: "UI त्रुटि",
    cls: "bg-rose-500/20 text-rose-200 border-rose-400/30",
    icon: AlertCircle,
  },
  command_failure: {
    labelEn: "Command Fail",
    labelHi: "कमांड विफल",
    cls: "bg-amber-500/20 text-amber-200 border-amber-400/30",
    icon: Bug,
  },
  issue: {
    labelEn: "Bug / Issue",
    labelHi: "बग / समस्या",
    cls: "bg-orange-500/20 text-orange-200 border-orange-400/30",
    icon: Bug,
  },
  upgrade: {
    labelEn: "Upgrade",
    labelHi: "अपग्रेड",
    cls: "bg-cyan-500/20 text-cyan-200 border-cyan-400/30",
    icon: Wrench,
  },
  feature_request: {
    labelEn: "Request",
    labelHi: "नया फ़ीचर",
    cls: "bg-violet-500/20 text-violet-200 border-violet-400/30",
    icon: Sparkles,
  },
};

const STATUS_CLS: Record<IssueLogEntry["status"], string> = {
  open: "bg-sky-500/20 text-sky-200 border-sky-400/30",
  reviewing: "bg-amber-500/20 text-amber-200 border-amber-400/30",
  resolved: "bg-emerald-500/20 text-emerald-200 border-emerald-400/30",
  dismissed: "bg-slate-500/20 text-slate-300 border-slate-400/25",
};

export const IssueLogView: React.FC<IssueLogViewProps> = ({ lang, onStatsChange }) => {
  const hi = lang === "hi";
  const [entries, setEntries] = useState<IssueLogEntry[]>([]);
  const [tasks, setTasks] = useState<BackgroundTask[]>([]);
  const [proactive, setProactive] = useState<ProactiveReport | null>(null);
  const [busyActionId, setBusyActionId] = useState<string>("");
  const [stats, setStats] = useState<IssueLogStats>({
    total: 0,
    open: 0,
    reviewing: 0,
    resolved: 0,
    ui_errors_open: 0,
    command_failures_open: 0,
    upgrades_open: 0,
  });
  const [filterKind, setFilterKind] = useState<string>("all");
  const [activeSection, setActiveSection] = useState<"pending" | "resolved" | "all">("pending");
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState<string>("");

  // Quick-add / voice dictation form
  const [newKind, setNewKind] = useState<IssueLogEntry["kind"]>("upgrade");
  const [newSeverity, setNewSeverity] = useState<IssueLogEntry["severity"]>("medium");
  const [newTitle, setNewTitle] = useState("");
  const [newDetails, setNewDetails] = useState("");
  const [dictating, setDictating] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const flash = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [res, taskRes, proRes] = await Promise.all([
        api.listIssueLog({ kind: filterKind, status: "all", limit: 2000 }),
        api.listTasks("", 40).catch(() => ({ tasks: [] as BackgroundTask[] })),
        api.getProactivePredictions(false).catch(() => null),
      ]);
      setEntries(res.entries || []);
      setTasks(taskRes.tasks || []);
      if (proRes) setProactive(proRes);
      if (res.stats) {
        setStats(res.stats);
        onStatsChange?.(res.stats);
      }
    } catch (err: any) {
      flash(err?.message || (hi ? "लॉग लोड नहीं हो सका" : "Failed to load issue log"));
    } finally {
      setLoading(false);
    }
  }, [filterKind, hi, onStatsChange]);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 4000);
    return () => clearInterval(timer);
  }, [refresh]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    try {
      await api.addIssueLog({
        title: newTitle.trim(),
        details: newDetails.trim(),
        kind: newKind,
        severity: newSeverity,
        source: dictating ? "voice" : "manual",
      });
      setNewTitle("");
      setNewDetails("");
      flash(hi ? "लॉग में जोड़ दिया गया!" : "Added to Issue & Task Log");
      await refresh();
    } catch (err: any) {
      flash(err?.message || "Failed to save entry");
    }
  };

  const handleDictate = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      flash(hi ? "यहाँ वॉइस डिक्टेशन उपलब्ध नहीं है — सीधे लिखें या लाइव वॉइस में बोलें।" : "Browser SpeechRecognition unavailable — type here or speak in Live Voice.");
      return;
    }
    const rec = new SR();
    rec.lang = hi ? "hi-IN" : "en-US";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    setDictating(true);
    rec.onresult = (ev: any) => {
      const txt = ev.results?.[0]?.[0]?.transcript || "";
      if (txt) {
        setNewTitle((prev) => (prev ? `${prev} ${txt}` : txt).slice(0, 140));
        setNewDetails((prev) => (prev ? `${prev}\n${txt}` : txt));
      }
      setDictating(false);
    };
    rec.onerror = () => setDictating(false);
    rec.onend = () => setDictating(false);
    try {
      rec.start();
    } catch {
      setDictating(false);
    }
  };

  const handleStatus = async (id: string, status: IssueLogEntry["status"]) => {
    try {
      await api.updateIssueLogStatus(id, status);
      await refresh();
    } catch (err: any) {
      flash(err?.message || "Status update failed");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteIssueLog(id);
      await refresh();
    } catch (err: any) {
      flash(err?.message || "Delete failed");
    }
  };

  const exportStatusParam = () => {
    if (filterStatus !== "all") return filterStatus;
    if (activeSection === "pending") return "open";
    if (activeSection === "resolved") return "resolved";
    return "";
  };

  const handleCopyMarkdown = async () => {
    try {
      const res = await api.exportIssueLogMarkdown(exportStatusParam());
      await navigator.clipboard.writeText(res.markdown);
      flash(hi ? "बैच रिव्यू Markdown कॉपी हो गया!" : "Batch review Markdown copied!");
    } catch (err: any) {
      flash(err?.message || "Copy failed");
    }
  };

  const handleDownloadMarkdown = async () => {
    try {
      const res = await api.exportIssueLogMarkdown(exportStatusParam());
      const blob = new Blob([res.markdown], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `holi-issue-task-log-${activeSection}-${new Date().toISOString().slice(0, 10)}.md`;
      a.click();
      URL.revokeObjectURL(url);
      flash(hi ? "Markdown फ़ाइल डाउनलोड हो गई!" : "Markdown exported!");
    } catch (err: any) {
      flash(err?.message || "Export failed");
    }
  };

  const handleDownloadJson = async () => {
    try {
      const res = await api.getIssueLogHistory();
      const blob = new Blob([JSON.stringify(res, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `holi-full-log-history-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      flash(hi ? "पूरा लॉग इतिहास JSON डाउनलोड हो गया!" : "Full log history JSON exported!");
    } catch (err: any) {
      flash(err?.message || "JSON export failed");
    }
  };

  const handleClearTasks = async () => {
    try {
      const r = await api.clearTasks();
      flash(hi ? `${r.removed} पुराने टास्क हटाए गए` : `Cleared ${r.removed} finished tasks`);
      await refresh();
    } catch (err: any) {
      flash(err?.message || "Clear tasks failed");
    }
  };

  const handleApplyPrevention = async (actionId: string, predictionId = "") => {
    setBusyActionId(`${actionId}:${predictionId}`);
    try {
      const res = await api.applyPreventiveFix(actionId, predictionId);
      if (res.report) setProactive(res.report);
      flash(res.message || (hi ? "रोकथाम सुधार लागू किया गया!" : "Preventive fix applied!"));
      await refresh();
    } catch (err: any) {
      flash(err?.message || "Preventive action failed");
    } finally {
      setBusyActionId("");
    }
  };

  const handleDismissPrediction = async (predictionId: string) => {
    setBusyActionId(`dismiss:${predictionId}`);
    try {
      const res = await api.dismissPrediction(predictionId);
      if (res.report) setProactive(res.report);
      flash(hi ? "सुझाव हटाया गया" : "Advisory dismissed");
    } catch (err: any) {
      flash(err?.message || "Dismiss failed");
    } finally {
      setBusyActionId("");
    }
  };

  const handleResetDismissed = async () => {
    try {
      const res = await api.resetDismissedPredictions();
      if (res.report) setProactive(res.report);
      flash(hi ? "सभी सुझाव वापस दिखाए गए" : `Restored ${res.reset} dismissed advisories`);
    } catch (err: any) {
      flash(err?.message || "Restore failed");
    }
  };

  const handleClearResolved = async () => {
    try {
      const r = await api.clearIssueLog(true);
      flash(hi ? `${r.removed} पुराने आइटम हटाए गए` : `Cleared ${r.removed} resolved items`);
      await refresh();
    } catch (err: any) {
      flash(err?.message || "Clear failed");
    }
  };

  const pendingEntries = entries.filter((item) => item.status === "open" || item.status === "reviewing");
  const resolvedEntries = entries.filter((item) => item.status === "resolved" || item.status === "dismissed");
  const sectionBase =
    activeSection === "pending"
      ? pendingEntries
      : activeSection === "resolved"
        ? resolvedEntries
        : entries;
  const displayedEntries =
    filterStatus === "all"
      ? sectionBase
      : sectionBase.filter((item) => item.status === filterStatus);
  const statusOptions =
    activeSection === "pending"
      ? ["all", "open", "reviewing"]
      : activeSection === "resolved"
        ? ["all", "resolved", "dismissed"]
        : ["all", "open", "reviewing", "resolved", "dismissed"];

  return (
    <div className="space-y-4 text-slate-100">
      {/* Header & Summary */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold tracking-tight">
            {hi ? "ऑटोमेटेड इश्यू और टास्क लॉग" : "Automated Issue & Task Log"}
          </h2>
          <p className="text-xs text-slate-300/80">
            {hi
              ? "UI ट्रैकिंग त्रुटियाँ और विफल कमांड अपने आप यहाँ जुड़ती हैं — अपने नए अपग्रेड भी बोलकर या लिखकर जोड़ें।"
              : "UI tracking errors & failed commands auto-record here with Windows build/DPI/UIA context. Dictate upgrades & requests for batch review."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopyMarkdown}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-medium hover:bg-white/15"
          >
            <ClipboardCopy className="h-3.5 w-3.5" />
            {hi ? "कॉपी Markdown" : "Copy Review (.md)"}
          </button>
          <button
            type="button"
            onClick={handleDownloadMarkdown}
            className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-400/30 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-100 hover:bg-cyan-500/25"
          >
            <Download className="h-3.5 w-3.5" />
            {hi ? "डाउनलोड .md" : "Export .md"}
          </button>
          <button
            type="button"
            onClick={handleDownloadJson}
            className="inline-flex items-center gap-1.5 rounded-xl border border-violet-400/30 bg-violet-500/15 px-3 py-1.5 text-xs font-medium text-violet-100 hover:bg-violet-500/25"
          >
            <FileJson className="h-3.5 w-3.5" />
            {hi ? "पूरा इतिहास JSON" : "Full History JSON"}
          </button>
          <button
            type="button"
            onClick={handleClearResolved}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-white/10"
          >
            <Trash2 className="h-3.5 w-3.5" />
            {hi ? "सुलझे हटाएँ" : "Clear Resolved"}
          </button>
          <button
            type="button"
            onClick={refresh}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-2.5 py-1.5 text-xs hover:bg-white/10"
            title="Refresh"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {toast && (
        <div className="flex items-center gap-2 rounded-xl border border-cyan-400/30 bg-cyan-500/15 px-3 py-2 text-xs text-cyan-100">
          <Sparkles className="h-3.5 w-3.5 shrink-0 text-cyan-300" />
          <span className="min-w-0 flex-1">{toast}</span>
        </div>
      )}

      {/* Stat Cards */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        {[
          { label: hi ? "ओपन कुल" : "Open Total", val: stats.open, cls: "text-sky-300" },
          { label: hi ? "UI त्रुटियाँ" : "UI Errors", val: stats.ui_errors_open, cls: "text-rose-300" },
          { label: hi ? "विफल कमांड" : "Cmd Failures", val: stats.command_failures_open, cls: "text-amber-300" },
          { label: hi ? "अपग्रेड / रिक्वेस्ट" : "Upgrades", val: stats.upgrades_open, cls: "text-violet-300" },
          { label: hi ? "सुलझे हुए" : "Resolved", val: stats.resolved, cls: "text-emerald-300" },
        ].map((c) => (
          <div key={c.label} className="rounded-2xl border border-white/10 bg-white/5 px-3.5 py-2.5 backdrop-blur-md">
            <div className="text-[11px] text-slate-300/75">{c.label}</div>
            <div className={`text-xl font-bold ${c.cls}`}>{c.val}</div>
          </div>
        ))}
      </div>

      {/* Proactive Issue Prediction & Preventive Guardrails (LOG-0046) */}
      {proactive && (
        <div className="rounded-2xl border border-violet-400/25 bg-slate-950/40 p-3.5 backdrop-blur-md">
          <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-violet-200">
              {proactive.risk_level === "low" ? (
                <ShieldCheck className="h-4 w-4 text-emerald-300" />
              ) : (
                <ShieldAlert className={`h-4 w-4 ${proactive.risk_level === "high" ? "text-rose-300" : "text-amber-300"}`} />
              )}
              <span>{hi ? "प्रोएक्टिव इश्यू प्रेडिक्शन और रोकथाम (LOG-0046)" : "Proactive Issue Prediction & Prevention (LOG-0046)"}</span>
              <span
                className={`rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${
                  proactive.risk_level === "high"
                    ? "border-rose-400/40 bg-rose-500/20 text-rose-200"
                    : proactive.risk_level === "moderate"
                      ? "border-amber-400/40 bg-amber-500/20 text-amber-200"
                      : "border-emerald-400/40 bg-emerald-500/20 text-emerald-200"
                }`}
              >
                {proactive.health_score}/100 · {proactive.risk_level.toUpperCase()}
              </span>
            </div>
            <div className="flex items-center gap-2">
              {proactive.dismissed_count > 0 && (
                <button
                  type="button"
                  onClick={handleResetDismissed}
                  className="rounded-lg border border-white/15 bg-white/5 px-2.5 py-1 text-[10.5px] text-slate-300 hover:bg-white/10"
                >
                  {hi ? `छिपे सुझाव (${proactive.dismissed_count})` : `Restore Dismissed (${proactive.dismissed_count})`}
                </button>
              )}
            </div>
          </div>

          {proactive.predictions.length === 0 ? (
            <div className="flex items-center gap-2 py-2 text-[11px] text-emerald-200/90">
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-300" />
              <span>
                {hi
                  ? "कोई संभावित समस्या नहीं मिली — कोटा, बैकग्राउंड टास्क और लॉग स्टोरेज सुरक्षित हैं।"
                  : "All systems healthy — no imminent quota, PowerShell, UIA, task-stall, or storage risks predicted."}
              </span>
            </div>
          ) : (
            <div className="space-y-2">
              {proactive.predictions.map((p) => {
                const sevCls =
                  p.severity === "high"
                    ? "border-rose-400/35 bg-rose-500/15 text-rose-200"
                    : p.severity === "medium"
                      ? "border-amber-400/35 bg-amber-500/15 text-amber-200"
                      : "border-cyan-400/35 bg-cyan-500/15 text-cyan-200";
                const busyFix = busyActionId === `${p.preventive_action_id}:${p.id}`;
                return (
                  <div key={p.id} className="rounded-xl border border-white/10 bg-white/5 p-2.5 text-xs">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${sevCls}`}>
                            {p.severity}
                          </span>
                          <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
                            {p.category}
                          </span>
                          {p.metric && (
                            <span className="font-mono text-[10px] text-cyan-200">{p.metric}</span>
                          )}
                          <span className="font-mono text-[10px] text-slate-400">
                            {Math.round(p.confidence * 100)}% conf
                          </span>
                        </div>
                        <div className="font-medium text-white">{p.title}</div>
                        <div className="text-[11px] leading-relaxed text-slate-300/85">{p.reason}</div>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        {p.auto_fix_safe && p.preventive_action_id && (
                          <button
                            type="button"
                            disabled={busyFix}
                            onClick={() => handleApplyPrevention(p.preventive_action_id, p.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-emerald-400/35 bg-emerald-500/20 px-2.5 py-1 text-[10.5px] font-semibold text-emerald-100 hover:bg-emerald-500/30 disabled:opacity-50"
                          >
                            <Wrench className="h-3 w-3" />
                            {busyFix ? (hi ? "लागू..." : "Fixing...") : p.preventive_label || (hi ? "रोकें" : "Prevent Now")}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDismissPrediction(p.id)}
                          className="rounded-lg border border-white/10 bg-white/5 p-1 text-slate-300 hover:bg-white/15 hover:text-white"
                          title={hi ? "सुझाव हटाएँ" : "Dismiss advisory"}
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {proactive.recent_actions?.length > 0 && (
            <div className="mt-2.5 border-t border-white/10 pt-2 text-[10.5px] text-slate-300/80">
              <span className="font-semibold text-slate-200">{hi ? "हालिया रोकथाम:" : "Recent preventive actions:"}</span>{" "}
              {proactive.recent_actions
                .slice(0, 2)
                .map((a) => `${a.message}`)
                .join(" · ")}
            </div>
          )}
        </div>
      )}

      {/* Live Background Tasks Progress Panel (LOG-0041) */}
      <div className="rounded-2xl border border-cyan-400/20 bg-slate-950/35 p-3.5 backdrop-blur-md">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-cyan-200">
            <Activity className="h-4 w-4 text-cyan-300" />
            <span>{hi ? "बैकग्राउंड टास्क प्रोग्रेस लॉग" : "Background Tasks Live Progress"}</span>
            <span className="rounded-full bg-white/10 px-2 py-0.5 font-mono text-[10px] text-slate-200">
              {tasks.filter((t) => t.status === "running").length} {hi ? "सक्रिय" : "active"} / {tasks.length}
            </span>
          </div>
          {tasks.some((t) => t.status !== "running") && (
            <button
              type="button"
              onClick={handleClearTasks}
              className="rounded-lg border border-white/15 bg-white/5 px-2.5 py-1 text-[10.5px] text-slate-300 hover:bg-white/10"
            >
              {hi ? "पुराने टास्क हटाएँ" : "Clear Finished"}
            </button>
          )}
        </div>
        {tasks.length === 0 ? (
          <div className="py-2 text-center text-[11px] text-slate-400">
            {hi
              ? "कोई बैकग्राउंड कमांड/इंस्टॉल टास्क नहीं चल रहा है। PowerShell, npm या OpenCode चलने पर प्रोग्रेस यहाँ दिखेगी।"
              : "No background commands or installs tracked yet. PowerShell, npm, OpenCode & winget tasks stream live progress here without stealing focus."}
          </div>
        ) : (
          <div className="max-h-52 space-y-2 overflow-y-auto pr-1">
            {tasks.map((t) => {
              const badgeCls =
                t.status === "running"
                  ? "bg-cyan-500/20 text-cyan-200 border-cyan-400/35"
                  : t.status === "completed"
                    ? "bg-emerald-500/20 text-emerald-200 border-emerald-400/35"
                    : t.status === "failed"
                      ? "bg-rose-500/20 text-rose-200 border-rose-400/35"
                      : "bg-amber-500/20 text-amber-200 border-amber-400/35";
              const pct = Math.max(0, Math.min(100, Math.round(t.progress ?? (t.status === "completed" ? 100 : t.status === "running" ? 45 : 100))));
              return (
                <div key={t.id} className="rounded-xl border border-white/10 bg-white/5 p-2.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex min-w-0 flex-1 items-center gap-2">
                      <span className="font-mono text-[10px] text-slate-400">{t.id}</span>
                      <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium capitalize ${badgeCls}`}>
                        {t.status}
                      </span>
                      <span className="truncate font-medium text-white">{t.name || t.command}</span>
                    </div>
                    <span className="font-mono text-[10px] text-slate-300">
                      {typeof t.duration_ms === "number" ? `${t.duration_ms}ms` : ""} {pct}%
                    </span>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                    <div
                      className={`h-full transition-all duration-300 ${
                        t.status === "failed"
                          ? "bg-rose-500"
                          : t.status === "completed"
                            ? "bg-emerald-400"
                            : "bg-cyan-400"
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  {(t.output_tail || t.error) && (
                    <pre className="mt-1.5 max-h-16 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-slate-950/60 p-1.5 font-mono text-[10px] text-slate-300">
                      {t.error ? `ERR: ${t.error}` : t.output_tail}
                    </pre>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Add / Dictate Form */}
      <form onSubmit={handleAdd} className="space-y-2.5 rounded-2xl border border-white/12 bg-white/5 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            {(["upgrade", "feature_request", "issue", "ui_error"] as const).map((k) => {
              const meta = KIND_META[k];
              return (
                <button
                  key={k}
                  type="button"
                  onClick={() => setNewKind(k)}
                  className={`rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                    newKind === k ? meta.cls : "border-white/10 bg-white/5 text-slate-300 hover:bg-white/10"
                  }`}
                >
                  {hi ? meta.labelHi : meta.labelEn}
                </button>
              );
            })}
          </div>
          <select
            value={newSeverity}
            onChange={(e) => setNewSeverity(e.target.value as IssueLogEntry["severity"])}
            className="rounded-lg border border-white/15 bg-slate-900/70 px-2.5 py-1 text-[11px] text-slate-200 outline-none"
          >
            <option value="low">{hi ? "कम प्राथमिकता" : "Low Priority"}</option>
            <option value="medium">{hi ? "सामान्य" : "Medium Priority"}</option>
            <option value="high">{hi ? "उच्च प्राथमिकता" : "High Priority"}</option>
          </select>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder={
              hi
                ? "अपना नया अपग्रेड, फ़ीचर या बग लिखें (या माइक दबाकर बोलें)..."
                : "Describe a system upgrade, feature request, or bug (or click Mic to dictate)..."
            }
            className="flex-1 rounded-xl border border-white/15 bg-slate-950/60 px-3 py-2 text-xs text-white placeholder:text-slate-400 outline-none focus:border-cyan-400/60"
          />
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleDictate}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
                dictating
                  ? "border-rose-400/60 bg-rose-500/25 text-rose-100 animate-pulse"
                  : "border-white/15 bg-white/10 text-slate-100 hover:bg-white/15"
              }`}
              title={hi ? "बोलकर जोड़ें" : "Dictate entry"}
            >
              {dictating ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
              {dictating ? (hi ? "सुन रही हूँ..." : "Listening...") : hi ? "डिक्टेट" : "Dictate"}
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-500 px-3.5 py-2 text-xs font-semibold text-white shadow hover:opacity-95"
            >
              <Plus className="h-3.5 w-3.5" />
              {hi ? "जोड़ें" : "Add"}
            </button>
          </div>
        </div>

        <textarea
          value={newDetails}
          onChange={(e) => setNewDetails(e.target.value)}
          rows={2}
          placeholder={hi ? "वैकल्पिक संदर्भ / विवरण (ऐप का नाम, स्क्रीन, स्टेप्स)..." : "Optional context / details (app name, screen, reproduction steps)..."}
          className="w-full resize-none rounded-xl border border-white/10 bg-slate-950/45 px-3 py-1.5 text-xs text-slate-100 placeholder:text-slate-400 outline-none focus:border-cyan-400/40"
        />
      </form>

      {/* Pending vs Resolved Separation Tabs (LOG-0049) */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-white/12 bg-slate-950/45 p-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              {
                id: "pending" as const,
                label: hi ? "लंबित (Pending)" : "Pending",
                count: pendingEntries.length,
                activeCls: "bg-sky-500/25 border-sky-400/45 text-sky-100 shadow-sm",
                badgeCls: "bg-sky-400/25 text-sky-100",
              },
              {
                id: "resolved" as const,
                label: hi ? "सुलझे हुए (Resolved)" : "Resolved",
                count: resolvedEntries.length,
                activeCls: "bg-emerald-500/25 border-emerald-400/45 text-emerald-100 shadow-sm",
                badgeCls: "bg-emerald-400/25 text-emerald-100",
              },
              {
                id: "all" as const,
                label: hi ? "सभी (All)" : "All",
                count: entries.length,
                activeCls: "bg-violet-500/25 border-violet-400/45 text-violet-100 shadow-sm",
                badgeCls: "bg-violet-400/25 text-violet-100",
              },
            ]
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setActiveSection(tab.id);
                setFilterStatus("all");
              }}
              className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                activeSection === tab.id
                  ? tab.activeCls
                  : "border-transparent bg-white/5 text-slate-300 hover:bg-white/10"
              }`}
            >
              <span>{tab.label}</span>
              <span
                className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                  activeSection === tab.id ? tab.badgeCls : "bg-white/10 text-slate-200"
                }`}
              >
                {tab.count}
              </span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-1">
          {statusOptions.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setFilterStatus(s)}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-medium capitalize transition ${
                filterStatus === s ? "bg-cyan-500/30 text-cyan-100" : "bg-white/5 text-slate-300/80 hover:bg-white/10"
              }`}
            >
              {s === "all" ? (hi ? "सभी स्थिति" : "All") : s}
            </button>
          ))}
        </div>
      </div>

      {/* Type Filters */}
      <div className="flex flex-wrap items-center gap-1">
        {["all", "ui_error", "command_failure", "upgrade", "feature_request", "issue"].map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => setFilterKind(k)}
            className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
              filterKind === k ? "bg-white/20 text-white" : "bg-white/5 text-slate-300/80 hover:bg-white/10"
            }`}
          >
            {k === "all" ? (hi ? "सभी प्रकार" : "All Types") : hi ? KIND_META[k as IssueLogEntry["kind"]].labelHi : KIND_META[k as IssueLogEntry["kind"]].labelEn}
          </button>
        ))}
      </div>

      {/* Log List */}
      <div className="space-y-2">
        {displayedEntries.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-white/15 bg-white/5 px-6 py-8 text-center text-xs text-slate-300/75">
            {activeSection === "pending"
              ? hi
                ? "कोई लंबित लॉग एंट्री नहीं है। शानदार!"
                : "No pending items — everything in this filter is resolved!"
              : activeSection === "resolved"
                ? hi
                  ? "अभी कोई सुलझी हुई एंट्री नहीं है।"
                  : "No resolved or dismissed items yet."
                : hi
                  ? "अभी कोई लॉग एंट्री नहीं है। कोई भी UI त्रुटि या विफल कमांड यहाँ अपने आप दिखेगी।"
                  : "No entries yet. UI errors & failed commands auto-appear here, or dictate an upgrade above (or by voice in Live Talk)."}
          </div>
        ) : (
          displayedEntries.map((item) => {
            const meta = KIND_META[item.kind] || KIND_META.issue;
            const Icon = meta.icon;
            const expanded = expandedId === item.id;
            const isResolved = item.status === "resolved" || item.status === "dismissed";
            return (
              <div
                key={item.id}
                className={`rounded-2xl border p-3 transition hover:border-white/20 ${
                  isResolved ? "border-emerald-400/15 bg-emerald-950/15" : "border-white/10 bg-white/5"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => setExpandedId(expanded ? null : item.id)}
                    className="flex min-w-0 flex-1 items-start gap-2.5 text-left"
                  >
                    <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${isResolved ? "text-emerald-300" : "text-cyan-300"}`} />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono text-[10px] text-slate-400">{item.id}</span>
                        <span className={`rounded-md border px-1.5 py-0.5 text-[10px] font-medium ${meta.cls}`}>
                          {hi ? meta.labelHi : meta.labelEn}
                        </span>
                        <span className={`rounded-md border px-1.5 py-0.5 text-[10px] capitalize ${STATUS_CLS[item.status]}`}>
                          {item.status}
                        </span>
                        {item.occurrences > 1 && (
                          <span className="rounded-md bg-white/10 px-1.5 py-0.5 text-[10px] font-semibold text-amber-200">
                            ×{item.occurrences}
                          </span>
                        )}
                      </div>
                      <div className={`mt-1 text-sm font-medium ${isResolved ? "text-slate-200" : "text-white"}`}>{item.title}</div>
                      {item.details && (
                        <div className={`mt-0.5 text-xs text-slate-300/85 ${expanded ? "" : "line-clamp-2"}`}>
                          {item.details}
                        </div>
                      )}
                    </div>
                  </button>

                  <div className="flex shrink-0 items-center gap-1">
                    {isResolved ? (
                      <button
                        type="button"
                        onClick={() => handleStatus(item.id, "open")}
                        className="rounded-lg border border-sky-400/30 bg-sky-500/15 p-1.5 text-sky-200 hover:bg-sky-500/25"
                        title={hi ? "फिर से खोलें (Reopen)" : "Reopen to Pending"}
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleStatus(item.id, "resolved")}
                        className="rounded-lg border border-emerald-400/30 bg-emerald-500/15 p-1.5 text-emerald-200 hover:bg-emerald-500/25"
                        title={hi ? "सुलझा चिह्नित करें" : "Mark Resolved"}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                    <select
                      value={item.status}
                      onChange={(e) => handleStatus(item.id, e.target.value as IssueLogEntry["status"])}
                      className="rounded-lg border border-white/15 bg-slate-900/75 px-2 py-1 text-[10.5px] text-slate-200 outline-none"
                    >
                      <option value="open">Open</option>
                      <option value="reviewing">Reviewing</option>
                      <option value="resolved">Resolved</option>
                      <option value="dismissed">Dismissed</option>
                    </select>
                    <button
                      type="button"
                      onClick={() => handleDelete(item.id)}
                      className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-slate-300 hover:border-rose-400/40 hover:bg-rose-500/15 hover:text-rose-200"
                      title="Delete"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {expanded && item.context && Object.keys(item.context).length > 0 && (
                  <div className="mt-2.5 rounded-xl border border-white/10 bg-slate-950/60 p-2.5 font-mono text-[10.5px] text-slate-300">
                    <div className="mb-1 text-[10px] font-sans font-semibold uppercase tracking-wide text-slate-400">
                      Captured Context ({item.source} · {item.created_at})
                    </div>
                    <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words">
                      {JSON.stringify(item.context, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
