import React from "react";

const toneStyle: Record<string, React.CSSProperties> = {
  saffron: { backgroundColor: "rgba(233,120,23,0.14)", color: "var(--badge-saffron)", borderColor: "rgba(233,120,23,0.32)" },
  magenta: { backgroundColor: "rgba(225,48,108,0.14)", color: "var(--badge-magenta)", borderColor: "rgba(225,48,108,0.32)" },
  cyan: { backgroundColor: "rgba(13,148,136,0.14)", color: "var(--badge-cyan)", borderColor: "rgba(13,148,136,0.32)" },
  emerald: { backgroundColor: "rgba(5,150,105,0.14)", color: "var(--badge-emerald)", borderColor: "rgba(5,150,105,0.32)" },
  violet: { backgroundColor: "rgba(79,70,229,0.14)", color: "var(--badge-violet)", borderColor: "rgba(79,70,229,0.32)" },
  red: { backgroundColor: "rgba(220,38,38,0.14)", color: "var(--badge-red)", borderColor: "rgba(220,38,38,0.32)" },
  amber: { backgroundColor: "rgba(217,119,6,0.14)", color: "var(--badge-amber)", borderColor: "rgba(217,119,6,0.32)" },
  slate: { backgroundColor: "rgba(100,116,139,0.14)", color: "var(--badge-slate)", borderColor: "rgba(100,116,139,0.3)" },
};

export function Badge({
  children,
  tone = "slate",
}: {
  children: React.ReactNode;
  tone?: keyof typeof toneStyle;
}) {
  return (
    <span
      style={toneStyle[tone] ?? toneStyle.slate}
      className="inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-normal whitespace-nowrap"
    >
      {children}
    </span>
  );
}

export function modalityTone(mod: string): keyof typeof toneStyle {
  if (mod === "code") return "saffron";
  if (mod === "browser") return "cyan";
  if (mod === "gui_uia") return "violet";
  if (mod === "gui_som") return "magenta";
  if (mod === "workflow") return "emerald";
  return "slate";
}

export function riskTone(risk: string): keyof typeof toneStyle {
  if (risk === "critical") return "red";
  if (risk === "high") return "saffron";
  if (risk === "medium") return "amber";
  return "emerald";
}
