import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { apiV413 } from "../lib/api";

export function SpotlightModal({ open, onClose, onSelect }: { open: boolean; onClose: () => void; onSelect: (target: string) => void }) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<any[]>([]);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    void apiV413.spotlight(q).then((r) => alive && setItems(r.results || [])).catch(() => {});
    return () => { alive = false; };
  }, [open, q]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-start justify-center pt-24 px-4" onClick={onClose}>
      <div className="w-full max-w-lg liquid-glass rounded-2xl border border-white/20 bg-[#0b101b]/95 p-3 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-white/10 pb-2">
          <Search className="w-4 h-4 text-cyan-400" />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Jump to tab, note, memory, vault, or action... (Esc to close)"
            onKeyDown={(e) => e.key === "Escape" && onClose()}
            className="flex-1 bg-transparent text-sm text-white outline-none"
          />
          <button onClick={onClose} className="p-1 text-slate-400 hover:text-white"><X className="w-4 h-4" /></button>
        </div>
        <div className="max-h-72 overflow-y-auto pt-2 space-y-1">
          {items.map((it, i) => (
            <button
              key={i}
              onClick={() => { onSelect(it.target); onClose(); }}
              className="w-full text-left px-3 py-2 rounded-xl hover:bg-white/10 flex items-center justify-between text-xs text-white"
            >
              <span>{it.title}</span>
              <span className="text-[10px] uppercase text-cyan-300 bg-cyan-500/15 px-1.5 py-0.5 rounded">{it.kind}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
