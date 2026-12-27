import React, { useState } from "react";
import { BookOpen, Globe, Loader2, Play, Plus, Plug, Save, Terminal } from "lucide-react";
import { Badge, riskTone } from "../components/Badge";
import type { MemoryEntry } from "../types/holi";

/* ---------- Open Interpreter Code Console ---------- */
export function CodeView({ onExec }: { onExec: (cmd: string, shell: string, backend: string) => Promise<any> }) {
  const [shell, setShell] = useState("powershell");
  const [backend, setBackend] = useState("dry_run_sandbox");
  const [cmd, setCmd] = useState("Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free,Used");
  const [result, setResult] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    try {
      setResult(await onExec(cmd, shell, backend));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="glass-panel space-y-4 rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-white">
            <Terminal className="h-4 w-4 text-orange-400" />
            Code & PowerShell Console (Open Interpreter Engine)
          </h2>
          <p className="text-xs text-slate-400">
            Natural-language / direct PowerShell, CMD & Python execution with live risk classification.
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <select value={shell} onChange={(e) => setShell(e.target.value)} className="rounded-lg border border-slate-700 bg-[#0F131F] px-2.5 py-1.5 text-slate-200">
            <option value="powershell">PowerShell (pwsh)</option>
            <option value="cmd">Windows CMD</option>
            <option value="python">Python 3 (x64)</option>
          </select>
          <select value={backend} onChange={(e) => setBackend(e.target.value)} className="rounded-lg border border-slate-700 bg-[#0F131F] px-2.5 py-1.5 text-slate-200">
            <option value="dry_run_sandbox">Safe Sandbox</option>
            <option value="local_windows">Live Windows x64</option>
          </select>
        </div>
      </div>

      <textarea
        rows={4}
        value={cmd}
        onChange={(e) => setCmd(e.target.value)}
        className="w-full rounded-xl border border-slate-700 bg-[#080A10] p-3 font-mono text-xs text-emerald-300 focus:border-orange-500 focus:outline-none"
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          {[
            { l: "Disk Check", c: "Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free,Used" },
            { l: "Top CPU", c: "Get-Process | Sort-Object CPU -Descending | Select-Object -First 8 Name,CPU" },
            { l: "Risk Test (High)", c: "Stop-Process -Name notepad" },
          ].map((q) => (
            <button
              key={q.l}
              onClick={() => setCmd(q.c)}
              className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 hover:border-orange-500/40"
            >
              {q.l}
            </button>
          ))}
        </div>
        <button onClick={run} disabled={busy} className="holi-gradient-bg inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold text-white">
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
          Execute
        </button>
      </div>

      {result && (
        <div className="space-y-2 rounded-xl border border-slate-800 bg-[#07090F] p-4">
          <div className="flex items-center gap-2 text-xs">
            <Badge tone={riskTone(result.risk_level)}>Risk: {String(result.risk_level).toUpperCase()}</Badge>
            <Badge tone={result.exit_code === 0 ? "emerald" : "red"}>Exit: {result.exit_code}</Badge>
            <span className="font-mono text-slate-500">{result.latency_ms} ms</span>
          </div>
          <pre className="overflow-x-auto font-mono text-xs text-slate-200">{result.stdout || "(empty stdout)"}</pre>
          {result.stderr && <pre className="overflow-x-auto font-mono text-xs text-rose-300">{result.stderr}</pre>}
        </div>
      )}
    </div>
  );
}

/* ---------- DOM-Indexed Browser Agent ---------- */
export function BrowserView({ onInspect }: { onInspect: (url: string, backend: string) => Promise<any> }) {
  const [url, setUrl] = useState("https://example.com");
  const [backend, setBackend] = useState("dry_run_sandbox");
  const [data, setData] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);

  const inspect = async () => {
    setBusy(true);
    try {
      setData(await onInspect(url, backend));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="glass-panel space-y-4 rounded-2xl p-5">
      <div>
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <Globe className="h-4 w-4 text-cyan-400" />
          DOM-Indexed Browser Agent (browser-use + Resilient Strategy)
        </h2>
        <p className="text-xs text-slate-400">
          Numeric DOM element indexing with clean-room multi-strategy selector fallbacks (ARIA → Label → CSS → SoM).
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          className="min-w-[260px] flex-1 rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
        />
        <select value={backend} onChange={(e) => setBackend(e.target.value)} className="rounded-xl border border-slate-700 bg-[#0F131F] px-3 py-2 text-xs text-slate-200">
          <option value="dry_run_sandbox">Safe Preview</option>
          <option value="local_windows">Live Playwright</option>
        </select>
        <button onClick={inspect} disabled={busy} className="holi-gradient-bg inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold text-white">
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Globe className="h-3.5 w-3.5" />}
          Index DOM
        </button>
      </div>
      {data && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-300">
            <Badge tone="cyan">{data.mode}</Badge>
            <span>{data.title}</span>
            <span className="font-mono text-slate-500">({data.latency_ms} ms)</span>
          </div>
          <div className="space-y-2">
            {(data.elements ?? []).map((el: any) => (
              <div key={el.id} className="rounded-xl border border-slate-800 bg-[#0D111C] p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <span className="mr-2 font-mono font-bold text-cyan-300">[{el.id}]</span>
                    <span className="font-medium text-white">{el.label}</span>
                  </div>
                  <Badge tone="violet">{el.role}</Badge>
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">Fallback chain: {el.selector}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/* ---------- Agent S Experience Memory ---------- */
export function MemoryView({
  memories,
  onAdd,
}: {
  memories: MemoryEntry[];
  onAdd: (p: { title: string; app_context: string; keywords: string; playbook: string }) => Promise<void>;
}) {
  const [title, setTitle] = useState("");
  const [playbook, setPlaybook] = useState("");

  const add = async () => {
    if (!title.trim() || !playbook.trim()) return;
    await onAdd({ title, app_context: "windows", keywords: title, playbook });
    setTitle("");
    setPlaybook("");
  };

  return (
    <div className="space-y-4">
      <div className="glass-panel rounded-2xl p-5">
        <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
          <BookOpen className="h-4 w-4 text-violet-400" />
          Experience Memory & Playbooks (Agent S Knowledge Base)
        </h2>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Playbook title..."
            className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-white"
          />
          <input
            value={playbook}
            onChange={(e) => setPlaybook(e.target.value)}
            placeholder="Best steps to remember..."
            className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-white sm:col-span-2"
          />
        </div>
        <button onClick={add} className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-violet-500/20 px-3 py-1.5 text-xs font-medium text-violet-200 ring-1 ring-violet-500/40">
          <Plus className="h-3.5 w-3.5" /> Add Playbook
        </button>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {memories.map((m) => (
          <div key={m.id} className="glass-panel rounded-2xl p-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-white">{m.title}</h3>
              <Badge tone="emerald">{m.success_count}× used</Badge>
            </div>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-xs text-slate-300">{m.playbook}</pre>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ---------- MCP Manifest & nut.js Bridge ---------- */
export function McpView({ manifest }: { manifest: any | null }) {
  return (
    <div className="glass-panel space-y-4 rounded-2xl p-5">
      <div>
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <Plug className="h-4 w-4 text-emerald-400" />
          MCP Tool Registry & Optional nut.js TypeScript Bridge
        </h2>
        <p className="text-xs text-slate-400">
          Built-in Holi tools and every compiled workflow are automatically exposed as MCP tools (UFO³ + OpenAdapt pattern).
        </p>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {(manifest?.tools ?? []).map((tool: any) => (
          <div key={tool.name} className="rounded-xl border border-slate-800 bg-[#0D111C] p-3">
            <div className="font-mono text-xs font-semibold text-emerald-300">{tool.name}</div>
            <p className="mt-1 text-xs text-slate-400">{tool.description}</p>
          </div>
        ))}
      </div>
      <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-4 text-xs text-slate-300">
        <div className="font-semibold text-cyan-200">Optional TypeScript nut.js Bridge (Windows x64)</div>
        <pre className="mt-2 font-mono text-[11px] text-slate-200">{`cd bridges\\nut-bridge\nnpm install\nnpm run build\nnpm start`}</pre>
      </div>
    </div>
  );
}

/* ---------- Settings & Providers (v3.0 — Dropdown Models + Real API Test + Reliable Key Save) ---------- */
const PROVIDER_MODELS: Record<string, string[]> = {
  gemini: [
    "gemini-live-1",
    "gemini-live-duplex-1",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
    "gemini-3.8-flash",
  ],
  openai: ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini"],
  anthropic: ["claude-sonnet-4-20250514", "claude-3-7-sonnet-20250219", "claude-3-5-haiku-20241022"],
  custom: [],
  none: [],
};

export function SettingsView({
  settings,
  onSave,
  onTest,
  compact = false,
}: {
  settings: Record<string, any> | null;
  onSave: (patch: Record<string, any>) => Promise<Record<string, any> | void>;
  onTest: (payload: { provider: string; api_key?: string; base_url?: string; model?: string }) => Promise<{
    ok: boolean;
    latency_ms?: number;
    models?: string[];
    message?: string;
    error?: string;
  }>;
  compact?: boolean;
}) {
  const [cloudProvider, setCloudProvider] = useState<string>("gemini");
  const [cloudModel, setCloudModel] = useState<string>("gemini-live-1");
  const [customModel, setCustomModel] = useState<string>("");
  const [cloudKeyInput, setCloudKeyInput] = useState<string>("");
  const [showKey, setShowKey] = useState<boolean>(false);
  const [hasSavedKey, setHasSavedKey] = useState<boolean>(false);
  const [keyPreview, setKeyPreview] = useState<string>("");
  const [liveModel, setLiveModel] = useState<string>("gemini-live-1");
  const [liveVoice, setLiveVoice] = useState<string>("Fola");
  const [liveLang, setLiveLang] = useState<string>("hi-IN");
  const [defaultBackend, setDefaultBackend] = useState<string>("local_windows");
  const [availableModels, setAvailableModels] = useState<string[]>(PROVIDER_MODELS.gemini);

  const [localEnabled, setLocalEnabled] = useState<boolean>(false);
  const [localUrl, setLocalUrl] = useState<string>("http://127.0.0.1:11434/v1");
  const [localModel, setLocalModel] = useState<string>("qwen2.5-vl:7b");
  const [omniUrl, setOmniUrl] = useState<string>("");
  const [e2bUrl, setE2bUrl] = useState<string>("");
  const [useNut, setUseNut] = useState<boolean>(false);

  const [saving, setSaving] = useState<boolean>(false);
  const [testing, setTesting] = useState<boolean>(false);
  const [savedMsg, setSavedMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [testResult, setTestResult] = useState<{ ok: boolean; text: string } | null>(null);

  React.useEffect(() => {
    if (!settings) return;
    const p = settings.providers ?? {};
    const prov = p.cloud_provider || "gemini";
    setCloudProvider(prov);
    const savedModel = p.cloud_model || PROVIDER_MODELS[prov]?.[0] || "gemini-live-1";
    const baseList = PROVIDER_MODELS[prov] ?? [];
    setAvailableModels((prev) => {
      const merged = Array.from(new Set([...baseList, savedModel, ...prev.filter((x) => baseList.length === 0)]));
      return merged.filter(Boolean);
    });
    setCloudModel(savedModel);
    setHasSavedKey(Boolean(p.has_cloud_key));
    setKeyPreview(p.cloud_key_preview || "");
    setLiveModel(p.live_model || "gemini-live-1");
    setLiveVoice(p.live_voice || "Fola");
    setLiveLang(p.live_language || "hi-IN");
    setDefaultBackend(settings.default_backend || "local_windows");
    setLocalEnabled(Boolean(p.local_enabled));
    setLocalUrl(p.local_base_url || "http://127.0.0.1:11434/v1");
    setLocalModel(p.local_model || "qwen2.5-vl:7b");
    setOmniUrl(settings.omniparser_endpoint || "");
    setE2bUrl(settings.e2b_sandbox_url || "");
    setUseNut(Boolean(settings.use_nut_bridge));
  }, [settings]);

  const handleProviderChange = (prov: string) => {
    setCloudProvider(prov);
    const list = PROVIDER_MODELS[prov] ?? [];
    setAvailableModels(list);
    if (list.length > 0 && !list.includes(cloudModel)) {
      setCloudModel(list[0]);
    }
    setTestResult(null);
  };

  const finalModel = cloudModel === "__custom__" ? customModel.trim() || "gemini-live-1" : cloudModel;

  const save = async () => {
    setSaving(true);
    setErrorMsg("");
    setSavedMsg("");
    try {
      const patch: Record<string, any> = {
        default_backend: defaultBackend,
        omniparser_endpoint: omniUrl.trim(),
        e2b_sandbox_url: e2bUrl.trim(),
        use_nut_bridge: useNut,
        providers: {
          cloud_provider: cloudProvider,
          cloud_model: finalModel,
          live_model: liveModel,
          live_voice: liveVoice,
          live_language: liveLang,
          local_enabled: localEnabled,
          local_base_url: localUrl.trim(),
          local_model: localModel.trim(),
        },
      };
      if (cloudKeyInput.trim()) {
        patch.providers.cloud_api_key = cloudKeyInput.trim();
      }
      const updated = await onSave(patch);
      if (updated?.providers) {
        setHasSavedKey(Boolean(updated.providers.has_cloud_key));
        setKeyPreview(updated.providers.cloud_key_preview || "");
      } else if (cloudKeyInput.trim()) {
        setHasSavedKey(true);
      }
      setCloudKeyInput("");
      setSavedMsg("✓ Settings और API Key सफलतापूर्वक सेव हो गईं!");
      setTimeout(() => setSavedMsg(""), 4000);
    } catch (err: any) {
      setErrorMsg(`Save failed: ${err?.message || err}`);
    } finally {
      setSaving(false);
    }
  };

  const clearSavedKey = async () => {
    setSaving(true);
    setErrorMsg("");
    try {
      await onSave({ providers: { clear_cloud_key: true } });
      setHasSavedKey(false);
      setKeyPreview("");
      setCloudKeyInput("");
      setTestResult(null);
      setSavedMsg("Saved API Key हटा दी गई।");
      setTimeout(() => setSavedMsg(""), 3000);
    } catch (err: any) {
      setErrorMsg(String(err?.message || err));
    } finally {
      setSaving(false);
    }
  };

  const testApi = async () => {
    setTesting(true);
    setTestResult(null);
    setErrorMsg("");
    try {
      // Save entered key automatically so user never loses it after a successful test
      const res = await onTest({
        provider: cloudProvider === "none" ? "gemini" : cloudProvider,
        api_key: cloudKeyInput.trim(),
        model: finalModel,
      });
      if (res.ok) {
        if (res.models && res.models.length > 0) {
          setAvailableModels(res.models);
          if (!res.models.includes(cloudModel) && cloudModel !== "__custom__") {
            setCloudModel(res.models[0]);
          }
        }
        setTestResult({
          ok: true,
          text: `✓ ${res.message || "Connected"} (${res.latency_ms ?? 0}ms)`,
        });
      } else {
        setTestResult({ ok: false, text: `✕ ${res.error || "Connection failed"}` });
      }
    } catch (err: any) {
      setTestResult({ ok: false, text: `✕ ${err?.message || err}` });
    } finally {
      setTesting(false);
    }
  };

  const dropdownList =
    availableModels.length > 0 ? availableModels : PROVIDER_MODELS[cloudProvider] ?? ["gemini-live-1"];

  return (
    <div className={`glass-panel space-y-4 rounded-2xl ${compact ? "p-4" : "max-w-3xl p-5"}`}>
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold text-white">AI Provider, Model & API Settings</h2>
        {hasSavedKey ? (
          <Badge tone="emerald">✓ Key Saved ({keyPreview || "active"})</Badge>
        ) : (
          <Badge tone="amber">API Key Required</Badge>
        )}
      </div>

      {/* Cloud Provider & Model Dropdown */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="text-xs text-slate-300">
          Cloud Provider
          <select
            value={cloudProvider}
            onChange={(e) => handleProviderChange(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100 focus:border-pink-500 focus:outline-none"
          >
            <option value="gemini">Google Gemini (Recommended)</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic Claude</option>
            <option value="custom">Custom OpenAI-Compatible</option>
            <option value="none">None (Offline Only)</option>
          </select>
        </label>

        <label className="text-xs text-slate-300">
          Cloud Model Name
          {cloudProvider === "custom" || cloudModel === "__custom__" ? (
            <div className="mt-1 flex gap-1.5">
              <input
                value={cloudModel === "__custom__" ? customModel : cloudModel}
                onChange={(e) =>
                  cloudModel === "__custom__" ? setCustomModel(e.target.value) : setCloudModel(e.target.value)
                }
                placeholder="e.g. gemini-2.5-flash"
                className="w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
              />
              {cloudModel === "__custom__" && (
                <button
                  onClick={() => setCloudModel(dropdownList[0] || "gemini-live-1")}
                  className="rounded-xl border border-slate-700 px-2 text-[10px] text-slate-300"
                >
                  List
                </button>
              )}
            </div>
          ) : (
            <select
              value={dropdownList.includes(cloudModel) ? cloudModel : dropdownList[0] || ""}
              onChange={(e) => setCloudModel(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
            >
              {dropdownList.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
              <option value="__custom__">Custom model name...</option>
            </select>
          )}
        </label>
      </div>

      {/* API Key Input + Show/Hide + Clear */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs text-slate-300">
          <span>API Key (सिर्फ़ आपके Windows PC पर सेव होती है)</span>
          {hasSavedKey && (
            <button onClick={clearSavedKey} className="text-[11px] text-rose-300 hover:underline">
              Remove Saved Key
            </button>
          )}
        </div>
        <div className="flex gap-2">
          <input
            type={showKey ? "text" : "password"}
            value={cloudKeyInput}
            onChange={(e) => setCloudKeyInput(e.target.value)}
            placeholder={
              hasSavedKey
                ? `Saved: ${keyPreview} — नई key बदलने के लिए यहाँ पेस्ट करें`
                : "AIza... (Google AI Studio API Key यहाँ पेस्ट करें)"
            }
            className="flex-1 rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />
          <button
            onClick={() => setShowKey((s) => !s)}
            className="rounded-xl border border-slate-700 bg-slate-800/80 px-3 text-[11px] text-slate-200"
          >
            {showKey ? "Hide" : "Show"}
          </button>
        </div>
      </div>

      {/* Test + Save Buttons */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={save}
          disabled={saving}
          className="holi-gradient-bg inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
        >
          {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
          {saving ? "Saving..." : "Save Settings"}
        </button>
        <button
          onClick={testApi}
          disabled={testing}
          className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
        >
          {testing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
          {testing ? "Testing..." : "Test API & Load Models"}
        </button>
      </div>

      {savedMsg && <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">{savedMsg}</div>}
      {errorMsg && <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">{errorMsg}</div>}
      {testResult && (
        <div
          className={`rounded-xl border px-3 py-2 text-xs ${
            testResult.ok
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
              : "border-rose-500/30 bg-rose-500/10 text-rose-200"
          }`}
        >
          {testResult.text}
        </div>
      )}

      {/* Live Voice Preferences */}
      <div className="grid grid-cols-1 gap-3 border-t border-slate-800 pt-3 sm:grid-cols-2">
        <label className="text-xs text-slate-300">
          Live Voice Model
          <select
            value={liveModel}
            onChange={(e) => setLiveModel(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
          >
            <option value="gemini-live-1">gemini-live-1 (Hindi + 70 langs)</option>
            <option value="gemini-live-duplex-1">gemini-live-duplex-1 (Preview)</option>
          </select>
        </label>
        <label className="text-xs text-slate-300">
          Voice Name
          <select
            value={liveVoice}
            onChange={(e) => setLiveVoice(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
          >
            {["Fola", "Sulafat", "Aoede", "Zephyr", "Puck", "Charon", "Kore", "Leda", "Orus", "Callirrhoe"].map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs text-slate-300">
          Spoken Language
          <select
            value={liveLang}
            onChange={(e) => setLiveLang(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
          >
            <option value="hi-IN">हिन्दी / Hinglish (India)</option>
            <option value="en-IN">English (India)</option>
            <option value="en-US">English (US)</option>
          </select>
        </label>
        <label className="text-xs text-slate-300">
          Default PC Control Mode
          <select
            value={defaultBackend}
            onChange={(e) => setDefaultBackend(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
          >
            <option value="local_windows">Live Windows PC (Real Control)</option>
            <option value="dry_run_sandbox">Safe Sandbox (Test Only)</option>
          </select>
        </label>
      </div>

      {/* Collapsible Advanced Options */}
      <details className="rounded-xl border border-slate-800 bg-[#0D111C] p-3 text-xs text-slate-300">
        <summary className="cursor-pointer font-semibold text-slate-200">
          Advanced (Local Ollama, OmniParser, E2B, nut.js Bridge)
        </summary>
        <div className="mt-3 space-y-3">
          <label className="flex cursor-pointer items-center gap-2">
            <input type="checkbox" checked={localEnabled} onChange={(e) => setLocalEnabled(e.target.checked)} />
            Enable Local Edge GUI-VLA (Ollama / LM Studio)
          </label>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input
              value={localUrl}
              onChange={(e) => setLocalUrl(e.target.value)}
              placeholder="http://127.0.0.1:11434/v1"
              className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={localModel}
              onChange={(e) => setLocalModel(e.target.value)}
              placeholder="qwen2.5-vl:7b"
              className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={omniUrl}
              onChange={(e) => setOmniUrl(e.target.value)}
              placeholder="OmniParser V2 URL (optional)"
              className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={e2bUrl}
              onChange={(e) => setE2bUrl(e.target.value)}
              placeholder="E2B Sandbox URL (optional)"
              className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <label className="flex cursor-pointer items-center gap-2">
            <input type="checkbox" checked={useNut} onChange={(e) => setUseNut(e.target.checked)} />
            Route control through TypeScript nut.js Bridge (127.0.0.1:8788)
          </label>
        </div>
      </details>
    </div>
  );
}
