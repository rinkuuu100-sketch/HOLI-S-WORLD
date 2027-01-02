import { useState, useEffect } from "react";
import { Orbit, RotateCcw } from "lucide-react";

export interface OrbitCustomConfig {
  shape: "sphere" | "ring" | "halo" | "prism";
  primaryColor: string;
  accentColor: string;
  speed: number;
  glow: number;
}

const DEFAULT_ORBIT: OrbitCustomConfig = {
  shape: "halo",
  primaryColor: "#22d3ee",
  accentColor: "#a855f7",
  speed: 1.0,
  glow: 0.75,
};

const STORAGE_KEY = "holi_orbit_custom_v1";

export function OrbitCustomizer({ onChange }: { onChange?: (cfg: OrbitCustomConfig) => void }) {
  const [cfg, setCfg] = useState<OrbitCustomConfig>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? { ...DEFAULT_ORBIT, ...JSON.parse(saved) } : DEFAULT_ORBIT;
    } catch {
      return DEFAULT_ORBIT;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(cfg));
    } catch {}
    onChange?.(cfg);
    (window as any).holiDesktop?.sendOverlayOrbitCustomize?.(cfg);
  }, [cfg, onChange]);

  const set = <K extends keyof OrbitCustomConfig>(k: K, v: OrbitCustomConfig[K]) =>
    setCfg((p) => ({ ...p, [k]: v }));

  return (
    <div className="liquid-glass rounded-2xl p-4 space-y-3 border border-white/10">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Orbit className="w-4 h-4 text-cyan-400" />
          Orbit Customizer
        </div>
        <button
          onClick={() => setCfg(DEFAULT_ORBIT)}
          className="text-xs px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 flex items-center gap-1"
        >
          <RotateCcw className="w-3 h-3" /> Reset
        </button>
      </div>
      <div className="grid grid-cols-2 gap-3 text-xs">
        <label className="space-y-1 text-slate-300">
          <span>Shape</span>
          <select
            value={cfg.shape}
            onChange={(e) => set("shape", e.target.value as OrbitCustomConfig["shape"])}
            className="w-full rounded-lg bg-slate-900/70 border border-white/10 px-2 py-1.5 text-white"
          >
            <option value="halo">Halo</option>
            <option value="sphere">Sphere</option>
            <option value="ring">Ring</option>
            <option value="prism">Prism</option>
          </select>
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="space-y-1 text-slate-300">
            <span>Core</span>
            <input type="color" value={cfg.primaryColor} onChange={(e) => set("primaryColor", e.target.value)} className="w-full h-8 rounded bg-transparent border border-white/10" />
          </label>
          <label className="space-y-1 text-slate-300">
            <span>Accent</span>
            <input type="color" value={cfg.accentColor} onChange={(e) => set("accentColor", e.target.value)} className="w-full h-8 rounded bg-transparent border border-white/10" />
          </label>
        </div>
        <label className="space-y-1 text-slate-300">
          <span>Speed ({cfg.speed.toFixed(1)}x)</span>
          <input type="range" min={0.2} max={2.5} step={0.1} value={cfg.speed} onChange={(e) => set("speed", Number(e.target.value))} className="w-full accent-cyan-400" />
        </label>
        <label className="space-y-1 text-slate-300">
          <span>Glow ({Math.round(cfg.glow * 100)}%)</span>
          <input type="range" min={0} max={1} step={0.05} value={cfg.glow} onChange={(e) => set("glow", Number(e.target.value))} className="w-full accent-purple-400" />
        </label>
      </div>
    </div>
  );
}
