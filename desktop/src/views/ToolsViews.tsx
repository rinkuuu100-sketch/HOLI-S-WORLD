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

/* ---------- Settings & Providers ---------- */
export function SettingsView({
  settings,
  onSave,
}: {
  settings: Record<string, any> | null;
  onSave: (patch: Record<string, any>) => Promise<void>;
}) {
  const [cloudProvider, setCloudProvider] = useState(settings?.providers?.cloud_provider ?? "none");
  const [cloudModel, setCloudModel] = useState(settings?.providers?.cloud_model ?? "gemini-2.5-flash");
  const [cloudKey, setCloudKey] = useState(settings?.providers?.cloud_api_key ?? "");
  const [localEnabled, setLocalEnabled] = useState(Boolean(settings?.providers?.local_enabled));
  const [localUrl, setLocalUrl] = useState(settings?.providers?.local_base_url ?? "http://127.0.0.1:11434/v1");
  const [localModel, setLocalModel] = useState(settings?.providers?.local_model ?? "qwen2.5-vl:7b");
  const [omniUrl, setOmniUrl] = useState(settings?.omniparser_endpoint ?? "");
  const [e2bUrl, setE2bUrl] = useState(settings?.e2b_sandbox_url ?? "");
  const [useNut, setUseNut] = useState(Boolean(settings?.use_nut_bridge));
  const [savedMsg, setSavedMsg] = useState("");

  const save = async () => {
    await onSave({
      omniparser_endpoint: omniUrl,
      e2b_sandbox_url: e2bUrl,
      use_nut_bridge: useNut,
      providers: {
        cloud_provider: cloudProvider,
        cloud_model: cloudModel,
        cloud_api_key: cloudKey,
        local_enabled: localEnabled,
        local_base_url: localUrl,
        local_model: localModel,
      },
    });
    setSavedMsg("Settings saved to %APPDATA%\\Holi\\config.json");
    setTimeout(() => setSavedMsg(""), 3000);
  };

  return (
    <div className="glass-panel max-w-3xl space-y-5 rounded-2xl p-5">
      <h2 className="text-base font-semibold text-white">Providers, Local Edge (Mano-P), OmniParser & E2B</h2>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="text-xs text-slate-300">
          Cloud VLM Provider
          <select value={cloudProvider} onChange={(e) => setCloudProvider(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-slate-100">
            <option value="none">None (Offline Demo)</option>
            <option value="gemini">Google Gemini</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic Claude</option>
            <option value="custom">Custom OpenAI-Compatible</option>
          </select>
        </label>
        <label className="text-xs text-slate-300">
          Cloud Model Name
          <input value={cloudModel} onChange={(e) => setCloudModel(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-slate-100" />
        </label>
        <label className="text-xs text-slate-300 sm:col-span-2">
          Cloud API Key (stored locally only)
          <input type="password" value={cloudKey} onChange={(e) => setCloudKey(e.target.value)} placeholder="Paste key or leave blank for Offline Demo" className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-slate-100" />
        </label>
      </div>

      <div className="border-t border-slate-800 pt-4">
        <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-200">
          <input type="checkbox" checked={localEnabled} onChange={(e) => setLocalEnabled(e.target.checked)} />
          Enable Local Edge GUI-VLA (Mano-P / Ollama / llama.cpp / vLLM)
        </label>
        <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <input value={localUrl} onChange={(e) => setLocalUrl(e.target.value)} placeholder="http://127.0.0.1:11434/v1" className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100" />
          <input value={localModel} onChange={(e) => setLocalModel(e.target.value)} placeholder="qwen2.5-vl:7b" className="rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-slate-100" />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 border-t border-slate-800 pt-4 sm:grid-cols-2">
        <label className="text-xs text-slate-300">
          External OmniParser V2 Endpoint (optional)
          <input value={omniUrl} onChange={(e) => setOmniUrl(e.target.value)} placeholder="http://127.0.0.1:8000" className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-slate-100" />
        </label>
        <label className="text-xs text-slate-300">
          Remote E2B Sandbox Endpoint (optional)
          <input value={e2bUrl} onChange={(e) => setE2bUrl(e.target.value)} placeholder="https://your-sandbox-endpoint" className="mt-1 w-full rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-slate-100" />
        </label>
      </div>

      <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-200">
        <input type="checkbox" checked={useNut} onChange={(e) => setUseNut(e.target.checked)} />
        Route mouse/keyboard through TypeScript nut.js Bridge (http://127.0.0.1:8788)
      </label>

      <div className="flex items-center gap-3">
        <button onClick={save} className="holi-gradient-bg inline-flex items-center gap-2 rounded-xl px-5 py-2 text-xs font-semibold text-white">
          <Save className="h-3.5 w-3.5" /> Save Settings
        </button>
        {savedMsg && <span className="text-xs text-emerald-300">{savedMsg}</span>}
      </div>
    </div>
  );
}
