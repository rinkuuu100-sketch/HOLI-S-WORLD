import React, { useState } from "react";
import { Eye, Layers, Loader2, RefreshCw } from "lucide-react";
import { Badge } from "../components/Badge";
import type { GroundedElement, ParsedScreen } from "../types/holi";

interface Props {
  parsedScreen: ParsedScreen | null;
  windows: any[];
  onParse: (preferSynthetic: boolean, includeUia: boolean) => Promise<void>;
}

export function GroundingView({ parsedScreen, windows, onParse }: Props) {
  const [showOverlay, setShowOverlay] = useState(true);
  const [includeUia, setIncludeUia] = useState(true);
  const [synthetic, setSynthetic] = useState(true);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<GroundedElement | null>(null);

  const runParse = async () => {
    setLoading(true);
    try {
      await onParse(synthetic, includeUia);
    } finally {
      setLoading(false);
    }
  };

  const imgB64 = showOverlay ? parsedScreen?.annotated_image_b64 : parsedScreen?.raw_image_b64;

  return (
    <div className="space-y-5">
      <div className="glass-panel flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4">
        <div>
          <h2 className="text-base font-semibold text-white">OmniParser V2 SoM + Microsoft UFO³ UIA Lab</h2>
          <p className="text-xs text-slate-400">
            Mixture-of-Grounding: numbered bounding boxes + Windows UI Automation control tree.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <label className="flex cursor-pointer items-center gap-1.5 text-slate-300">
            <input type="checkbox" checked={showOverlay} onChange={(e) => setShowOverlay(e.target.checked)} />
            SoM Overlay
          </label>
          <label className="flex cursor-pointer items-center gap-1.5 text-slate-300">
            <input type="checkbox" checked={includeUia} onChange={(e) => setIncludeUia(e.target.checked)} />
            UFO³ UIA Tree
          </label>
          <label className="flex cursor-pointer items-center gap-1.5 text-slate-300">
            <input type="checkbox" checked={synthetic} onChange={(e) => setSynthetic(e.target.checked)} />
            Sandbox Frame
          </label>
          <button
            onClick={runParse}
            disabled={loading}
            className="holi-gradient-bg inline-flex items-center gap-1.5 rounded-xl px-4 py-2 font-semibold text-white"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
            Parse Now
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-4 xl:col-span-8">
          <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <Eye className="h-3.5 w-3.5 text-cyan-400" />
              {parsedScreen ? `${parsedScreen.width}×${parsedScreen.height} • ${parsedScreen.parser_backend}` : "No frame parsed yet"}
            </span>
            {parsedScreen && <Badge tone="emerald">{parsedScreen.latency_ms} ms</Badge>}
          </div>
          {imgB64 ? (
            <img
              src={`data:${imgB64.startsWith("PHN2Zy") ? "image/svg+xml" : "image/png"};base64,${imgB64}`}
              alt="Screen grounding"
              className="w-full rounded-xl border border-slate-700"
            />
          ) : (
            <div className="flex h-80 items-center justify-center rounded-xl border border-dashed border-slate-700 bg-[#0B0E17] text-sm text-slate-500">
              Click "Parse Now" to inspect Windows controls and Set-of-Mark IDs.
            </div>
          )}
        </div>

        <div className="space-y-4 xl:col-span-4">
          <div className="glass-panel rounded-2xl p-4">
            <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-white">
              <Layers className="h-4 w-4 text-pink-400" />
              Detected Elements ({parsedScreen?.elements.length ?? 0})
            </h3>
            <div className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
              {(parsedScreen?.elements ?? []).map((el) => (
                <button
                  key={el.id}
                  onClick={() => setSelected(el)}
                  className={`flex w-full items-center justify-between rounded-lg border px-2.5 py-2 text-left text-xs transition ${
                    selected?.id === el.id
                      ? "border-pink-500/60 bg-pink-500/15"
                      : "border-slate-800 bg-[#0F131F] hover:border-slate-700"
                  }`}
                >
                  <div className="min-w-0">
                    <span className="mr-2 font-mono font-bold text-orange-300">[{el.id}]</span>
                    <span className="truncate text-slate-200">{el.label}</span>
                  </div>
                  <Badge tone={el.source === "uia" ? "violet" : "magenta"}>{el.source}</Badge>
                </button>
              ))}
            </div>
            {selected && (
              <div className="mt-3 rounded-xl border border-slate-700 bg-[#090C14] p-3 font-mono text-[11px] text-slate-300">
                <div>label: {selected.label}</div>
                <div>role: {selected.role} • conf: {selected.confidence}</div>
                <div>px: ({selected.bbox.x}, {selected.bbox.y}) {selected.bbox.width}×{selected.bbox.height}</div>
                <div>norm[0-1000]: ({selected.bbox.norm_x}, {selected.bbox.norm_y})</div>
              </div>
            )}
          </div>

          <div className="glass-panel rounded-2xl p-4">
            <h3 className="mb-2 text-sm font-semibold text-white">Active Windows (UFO³ HostAgent)</h3>
            <div className="space-y-1.5 text-xs">
              {windows.map((w, i) => (
                <div key={i} className="rounded-lg border border-slate-800 bg-[#0F131F] px-3 py-2">
                  <div className="font-medium text-slate-200">{w.title}</div>
                  <div className="font-mono text-[10px] text-slate-500">{w.class_name} • {w.source}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
