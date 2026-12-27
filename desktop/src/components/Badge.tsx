import React from "react";

const toneMap: Record<string, string> = {
  saffron: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  magenta: "bg-pink-500/15 text-pink-300 border-pink-500/30",
  cyan: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  emerald: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  violet: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  red: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  amber: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  slate: "bg-slate-500/15 text-slate-300 border-slate-500/30",
};

export function Badge({
  children,
  tone = "slate",
}: {
  children: React.ReactNode;
  tone?: keyof typeof toneMap;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium tracking-wide ${
        toneMap[tone] ?? toneMap.slate
      }`}
    >
      {children}
    </span>
  );
}

export function modalityTone(mod: string): keyof typeof toneMap {
  if (mod === "code") return "saffron";
  if (mod === "browser") return "cyan";
  if (mod === "gui_uia") return "violet";
  if (mod === "gui_som") return "magenta";
  if (mod === "workflow") return "emerald";
  return "slate";
}

export function riskTone(risk: string): keyof typeof toneMap {
  if (risk === "critical") return "red";
  if (risk === "high") return "saffron";
  if (risk === "medium") return "amber";
  return "emerald";
}
