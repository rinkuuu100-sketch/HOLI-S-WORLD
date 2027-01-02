import { useState, useEffect } from "react";
import { RotateCcw, Sparkles } from "lucide-react";

export interface AvatarCustomConfig {
  bindiStyle: "dot" | "drop" | "star" | "none";
  bindiColor: string;
  jhumkaSwing: number;
  hairSway: number;
  glowStrength: number;
  scalePct: number;
}

const DEFAULT_CFG: AvatarCustomConfig = {
  bindiStyle: "dot",
  bindiColor: "#ec4899",
  jhumkaSwing: 1.0,
  hairSway: 0.7,
  glowStrength: 0.65,
  scalePct: 100,
};

const STORAGE_KEY = "holi_avatar_custom_v1";

export function AvatarCustomizer({ onChange }: { onChange?: (cfg: AvatarCustomConfig) => void }) {
  const [cfg, setCfg] = useState<AvatarCustomConfig>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? { ...DEFAULT_CFG, ...JSON.parse(saved) } : DEFAULT_CFG;
    } catch {
      return DEFAULT_CFG;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(cfg));
    } catch {}
    onChange?.(cfg);
    (window as any).holiDesktop?.sendOverlayCustomize?.(cfg);
    (window as any).holiDesktop?.sendOverlayHairSway?.({ strength: cfg.hairSway });
  }, [cfg, onChange]);

  const set = <K extends keyof AvatarCustomConfig>(key: K, val: AvatarCustomConfig[K]) =>
    setCfg((prev) => ({ ...prev, [key]: val }));

  return (
    <div className="liquid-glass rounded-2xl p-4 space-y-3 border border-white/10">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Sparkles className="w-4 h-4 text-pink-400" />
          Avatar Customizer
        </div>
        <button
          onClick={() => setCfg(DEFAULT_CFG)}
          className="text-xs px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 flex items-center gap-1"
        >
          <RotateCcw className="w-3 h-3" /> Reset
        </button>
      </div>
      <div className="grid grid-cols-2 gap-3 text-xs">
        <label className="space-y-1 text-slate-300">
          <span>Bindi Style</span>
          <select
            value={cfg.bindiStyle}
            onChange={(e) => set("bindiStyle", e.target.value as AvatarCustomConfig["bindiStyle"])}
            className="w-full rounded-lg bg-slate-900/70 border border-white/10 px-2 py-1.5 text-white"
          >
            <option value="dot">Classic Dot</option>
            <option value="drop">Teardrop</option>
            <option value="star">Star</option>
            <option value="none">None</option>
          </select>
        </label>
        <label className="space-y-1 text-slate-300">
          <span>Bindi Color</span>
          <input
            type="color"
            value={cfg.bindiColor}
            onChange={(e) => set("bindiColor", e.target.value)}
            className="w-full h-8 rounded-lg bg-transparent border border-white/10 cursor-pointer"
          />
        </label>
        <label className="space-y-1 text-slate-300">
          <span>Jhumka Swing ({cfg.jhumkaSwing.toFixed(1)}x)</span>
          <input type="range" min={0} max={2} step={0.1} value={cfg.jhumkaSwing} onChange={(e) => set("jhumkaSwing", Number(e.target.value))} className="w-full accent-pink-500" />
        </label>
        <label className="space-y-1 text-slate-300">
          <span>Hair Sway ({Math.round(cfg.hairSway * 100)}%)</span>
          <input type="range" min={0} max={1.5} step={0.05} value={cfg.hairSway} onChange={(e) => set("hairSway", Number(e.target.value))} className="w-full accent-cyan-400" />
        </label>
        <label className="space-y-1 text-slate-300">
          <span>Aura Glow ({Math.round(cfg.glowStrength * 100)}%)</span>
          <input type="range" min={0} max={1} step={0.05} value={cfg.glowStrength} onChange={(e) => set("glowStrength", Number(e.target.value))} className="w-full accent-purple-400" />
        </label>
        <label className="space-y-1 text-slate-300">
          <span>Scale ({cfg.scalePct}%)</span>
          <input type="range" min={60} max={180} step={5} value={cfg.scalePct} onChange={(e) => set("scalePct", Number(e.target.value))} className="w-full accent-emerald-400" />
        </label>
      </div>
    </div>
  );
}
