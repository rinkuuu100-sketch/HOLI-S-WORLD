import React, { useState } from "react";
import { Check, Eye, LayoutGrid, Maximize2, Mic, OctagonX, Play, Sparkles, X } from "lucide-react";
import spatialGlassImg from "../assets/images/holi_ui_spatial_glass_1798527063394.jpg";
import neoHardwareImg from "../assets/images/holi_ui_neo_hardware_1798527065208.jpg";
import avionicsMonolithImg from "../assets/images/holi_ui_avionics_monolith_1798527064695.jpg";
import prismEditorialImg from "../assets/images/holi_ui_prism_editorial_1798527066809.jpg";
import type { Lang } from "../lib/i18n";
import type { GlassVariant } from "../App";

type DesignId = "spatial_glass" | "neo_hardware" | "avionics_monolith" | "prism_editorial";

const DESIGN_TO_GLASS: Record<DesignId, GlassVariant> = {
  spatial_glass: "midnight",
  neo_hardware: "sunset",
  avionics_monolith: "mercury",
  prism_editorial: "crystal",
};

interface DesignConcept {
  id: DesignId;
  num: string;
  name: string;
  subtitleHi: string;
  subtitleEn: string;
  bestForHi: string;
  bestForEn: string;
  palette: Array<{ label: string; hex: string }>;
  image: string;
}

const CONCEPTS: DesignConcept[] = [
  {
    id: "spatial_glass",
    num: "01",
    name: "Spatial Glass Instrument",
    subtitleHi: "फ्लोटिंग फ्रॉस्टेड ग्लास / VisionOS लुक",
    subtitleEn: "Floating frosted glass / VisionOS aesthetic",
    bestForHi: "शांत, प्रीमियम और मॉडर्न डेस्कटॉप असिस्टेंट फील",
    bestForEn: "Calm, luxury desktop assistant experience",
    palette: [
      { label: "Canvas", hex: "#0D1117" },
      { label: "Glass", hex: "#1F2633" },
      { label: "Amber", hex: "#E6A960" },
      { label: "Stop", hex: "#DC2626" },
    ],
    image: spatialGlassImg,
  },
  {
    id: "neo_hardware",
    num: "02",
    name: "Neo-Hardware Console",
    subtitleHi: "Dieter Rams / Teenage Engineering इंडस्ट्रियल लुक",
    subtitleEn: "Tactile Dieter Rams / Teenage Engineering instrument",
    bestForHi: "सबसे अलग और यादगार हार्डवेयर-जैसा डिज़ाइन",
    bestForEn: "Distinctive, daylight industrial precision UI",
    palette: [
      { label: "Aluminum", hex: "#EAE7E1" },
      { label: "OLED", hex: "#0E0F12" },
      { label: "Signal", hex: "#FF4F00" },
      { label: "Ink", hex: "#1D1F22" },
    ],
    image: neoHardwareImg,
  },
  {
    id: "avionics_monolith",
    num: "03",
    name: "Obsidian Precision Monolith",
    subtitleHi: "एयरोस्पेस कॉकपिट / 1px हेयरलाइन कमांड कंसोल",
    subtitleEn: "Aerospace cockpit / 1px hairline command console",
    bestForHi: "पावर यूज़र्स, डेवलपर्स और हाई-स्पीड ऑटोमेशन",
    bestForEn: "Power users, developers, and fast automation",
    palette: [
      { label: "Carbon", hex: "#090A0D" },
      { label: "Hairline", hex: "#22262F" },
      { label: "Gold", hex: "#E5A93B" },
      { label: "Crimson", hex: "#DC2626" },
    ],
    image: avionicsMonolithImg,
  },
  {
    id: "prism_editorial",
    num: "04",
    name: "Chromatic Prism Editorial",
    subtitleHi: "सिग्नेचर 'होली' आइवरी मिनिमलिस्ट + सिल्क ऑर्ब",
    subtitleEn: "Signature Holi ivory minimalism + fluid pigment orb",
    bestForHi: "ब्रांड-फोकस्ड, आइकॉनिक और कलात्मक पहचान",
    bestForEn: "Iconic, memorable brand identity true to Holi",
    palette: [
      { label: "Ivory", hex: "#F7F6F2" },
      { label: "Rule", hex: "#E2DFD7" },
      { label: "Saffron", hex: "#F59E0B" },
      { label: "Teal", hex: "#0F766E" },
    ],
    image: prismEditorialImg,
  },
];

/* ---- Compact Live Interactive HTML/CSS Mini-Previews for each theme ---- */
function LiveThemePreview({ id, activeVoice, onToggleVoice }: { id: DesignId; activeVoice: boolean; onToggleVoice: () => void }) {
  if (id === "spatial_glass") {
    return (
      <div className="relative h-64 w-full overflow-hidden rounded-xl border border-slate-700/70 bg-[#0D1117] p-3 text-slate-100">
        <div className="pointer-events-none absolute -left-8 top-6 h-40 w-40 rounded-full bg-amber-500/15 blur-3xl" />
        <div className="pointer-events-none absolute right-6 top-10 h-44 w-44 rounded-full bg-slate-400/10 blur-3xl" />
        <div className="relative flex items-center justify-between border-b border-white/10 pb-2">
          <span className="text-xs font-semibold tracking-wide text-white">Holi</span>
          <div className="flex gap-1 rounded-lg bg-white/5 p-0.5 text-[10px]">
            <span className="rounded-md bg-white/15 px-2 py-0.5 text-white">Voice</span>
            <span className="px-2 py-0.5 text-slate-400">Studio</span>
            <span className="px-2 py-0.5 text-slate-400">Vision</span>
          </div>
          <span className="rounded-md bg-red-600 px-2 py-0.5 text-[10px] font-semibold text-white">Stop</span>
        </div>
        <div className="relative mt-3 grid h-[175px] grid-cols-12 gap-2.5">
          <div className="col-span-8 flex flex-col justify-between rounded-xl border border-white/10 bg-white/[0.04] p-2.5 backdrop-blur-md">
            <div className="flex justify-between text-[10px] text-slate-400">
              <span>Screen Grounding</span>
              <span>4 targets</span>
            </div>
            <div className="relative my-1.5 flex-1 rounded-lg border border-white/10 bg-black/30">
              <div className="absolute left-3 top-3 h-7 w-20 rounded border border-amber-300/70 bg-amber-300/10 px-1 text-[9px] text-amber-200">1 Settings</div>
              <div className="absolute right-4 top-8 h-6 w-16 rounded border border-sky-300/60 bg-sky-300/10 px-1 text-[9px] text-sky-200">2 Apply</div>
              <div className="absolute bottom-3 left-1/3 h-6 w-24 rounded border border-white/40 bg-white/10 px-1 text-[9px] text-white">3 Scale 125%</div>
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-black/30 px-2 py-1 text-[10px] text-slate-400">
              <button onClick={onToggleVoice} className={`rounded-full p-1 transition ${activeVoice ? "bg-amber-400 text-slate-950" : "bg-white/10 text-white"}`}>
                <Mic className="h-3 w-3" />
              </button>
              <span className="flex-1 truncate">Open Display Settings...</span>
              <span className="rounded bg-white/15 px-1.5 py-0.5 text-white">Run</span>
            </div>
          </div>
          <div className="col-span-4 flex flex-col items-center justify-center rounded-xl border border-white/10 bg-white/[0.04] p-2 backdrop-blur-md">
            <button
              onClick={onToggleVoice}
              className={`flex h-16 w-16 items-center justify-center rounded-full border-2 transition ${
                activeVoice
                  ? "scale-105 border-amber-200 shadow-[0_0_28px_rgba(251,191,36,0.45)]"
                  : "border-white/60 shadow-[0_0_16px_rgba(255,255,255,0.2)]"
              }`}
            >
              <div className="h-10 w-10 rounded-full border border-white/40" />
            </button>
            <div className="mt-3 flex h-4 items-center gap-0.5">
              {[4, 10, 6, 14, 9, 16, 8, 12, 5].map((h, i) => (
                <span key={i} className="w-0.5 rounded-full bg-amber-200/80" style={{ height: activeVoice ? `${h}px` : "3px" }} />
              ))}
            </div>
            <p className="mt-2 text-center text-[10px] text-slate-300">
              {activeVoice ? "सुन रही हूँ..." : "Tap ring to speak"}
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (id === "neo_hardware") {
    return (
      <div className="h-64 w-full overflow-hidden rounded-xl border border-[#C9C4B8] bg-[#EAE7E1] p-3 text-[#1D1F22]">
        <div className="flex items-center justify-between border-b border-[#C9C4B8] pb-2">
          <span className="font-mono text-xs font-black tracking-wider">HOLI</span>
          <div className="flex border border-[#B5AFA2] bg-[#F4F2EE] font-mono text-[9px]">
            <span className="bg-[#1D1F22] px-2 py-0.5 text-[#F4F2EE]">LIVE</span>
            <span className="border-l border-[#B5AFA2] px-2 py-0.5">STUDIO</span>
            <span className="border-l border-[#B5AFA2] px-2 py-0.5">VISION</span>
            <span className="border-l border-[#B5AFA2] px-2 py-0.5">FLOWS</span>
          </div>
          <span className="rounded bg-[#FF4F00] px-2.5 py-0.5 font-mono text-[10px] font-bold text-white">STOP</span>
        </div>
        <div className="mt-3 grid h-[175px] grid-cols-12 gap-3">
          <div className="col-span-6 flex flex-col gap-2">
            <div className="relative flex-1 rounded-md border-2 border-[#26282B] bg-[#0E0F12] p-2">
              <div className="absolute left-3 top-3 h-8 w-16 border border-[#FF4F00] font-mono text-[9px] text-[#FF4F00]"> 1</div>
              <div className="absolute left-12 top-7 h-10 w-24 border border-amber-400 font-mono text-[9px] text-amber-300"> 2</div>
              <div className="absolute bottom-3 right-3 h-8 w-14 border border-white/70 font-mono text-[9px] text-white"> 3</div>
              <div className="absolute inset-x-0 top-1/2 h-px bg-white/15" />
              <div className="absolute inset-y-0 left-1/2 w-px bg-white/15" />
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={onToggleVoice}
                className={`h-10 w-10 shrink-0 rounded-full border-2 border-[#2B2D30] bg-[#191A1D] transition ${activeVoice ? "ring-2 ring-[#FF4F00]" : ""}`}
                title="Toggle voice"
              />
              <div className="flex h-10 flex-1 items-center justify-center gap-1 rounded-md bg-[#0E0F12] px-2">
                {[2, 4, 3, 5, 4, 6, 3, 5, 2, 4, 3, 2].map((n, i) => (
                  <div key={i} className="flex flex-col gap-0.5">
                    {Array.from({ length: activeVoice ? n : 1 }).map((_, j) => (
                      <span key={j} className="h-1 w-1 rounded-full bg-white" />
                    ))}
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="col-span-6 flex flex-col justify-between border-l border-[#C9C4B8] pl-3 font-mono text-[10px]">
            <div className="space-y-1.5">
              {[
                { step: "Start Trigger", t: "0.02s", m: "0 LLM" },
                { step: "Read UIA Tree", t: "0.18s", m: "LOCAL" },
                { step: "Click Control #2", t: "0.42s", m: "0 LLM" },
                { step: "Verify Receipt", t: "0.09s", m: "SHA256" },
              ].map((row, idx) => (
                <div key={idx} className="flex items-center justify-between border border-[#B5AFA2] bg-[#F4F2EE] px-2 py-1.5">
                  <span className="truncate font-medium">{row.step}</span>
                  <span className="ml-2 shrink-0 text-[9px] text-[#5B5850]">{row.t} · {row.m}</span>
                </div>
              ))}
            </div>
            <div className="flex items-center gap-1.5">
              <button onClick={onToggleVoice} className="border border-[#B5AFA2] bg-[#F4F2EE] px-2 py-1 text-[9px] font-bold">
                MIC
              </button>
              <div className="flex-1 border border-[#B5AFA2] bg-white px-2 py-1 text-[9px] text-[#6E6A61]">Command input...</div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (id === "avionics_monolith") {
    return (
      <div className="h-64 w-full overflow-hidden border border-[#22262F] bg-[#090A0D] p-2.5 text-slate-100">
        <div className="flex items-center justify-between border-b border-[#22262F] pb-2">
          <span className="text-xs font-semibold tracking-tight text-white">Holi</span>
          <div className="flex gap-3 text-[10px] text-slate-400">
            <span className="border-b border-[#E5A93B] pb-0.5 text-white">Live</span>
            <span>Studio</span>
            <span>Grounding</span>
            <span>Workflows</span>
            <span>Terminal</span>
          </div>
          <span className="bg-[#DC2626] px-2.5 py-0.5 text-[10px] font-semibold text-white">STOP</span>
        </div>
        <div className="mt-2 grid h-[178px] grid-cols-12 border border-[#22262F]">
          <div className="col-span-3 flex flex-col justify-between border-r border-[#22262F] p-2 font-mono text-[9px]">
            <div className="space-y-1.5">
              <div className="text-slate-400">Execution DAG</div>
              <div className="border border-[#22262F] px-1.5 py-1 text-slate-300">01 Ground Frame</div>
              <div className="border border-[#E5A93B] bg-[#E5A93B]/10 px-1.5 py-1 text-[#E5A93B]">02 Route Action</div>
              <div className="border border-[#22262F] px-1.5 py-1 text-slate-400">03 Verify Anchor</div>
              <div className="border border-[#22262F] px-1.5 py-1 text-slate-400">04 Log Receipt</div>
            </div>
            <div className="space-y-0.5 text-slate-400">
              <div className="flex justify-between"><span>Grounding</span><span className="text-white">0.18s</span></div>
              <div className="flex justify-between"><span>Replay</span><span className="text-white">0 LLM</span></div>
            </div>
          </div>
          <div className="col-span-6 relative flex items-center justify-center border-r border-[#22262F] bg-[#050608]">
            <div className="absolute inset-y-0 left-1/2 w-px bg-[#1E222A]" />
            <div className="absolute inset-x-0 top-1/2 h-px bg-[#1E222A]" />
            <div className="relative h-16 w-24 border border-[#E5A93B]/80">
              <span className="absolute -top-4 left-0 bg-[#E5A93B] px-1 font-mono text-[9px] font-bold text-black">3</span>
              <div className="absolute inset-2 border border-white/25" />
            </div>
            <span className="absolute left-3 top-3 border border-[#2C313C] px-1 font-mono text-[9px] text-slate-300">1</span>
            <span className="absolute right-3 top-4 border border-[#2C313C] px-1 font-mono text-[9px] text-slate-300">2</span>
          </div>
          <div className="col-span-3 flex flex-col justify-between p-2 font-mono text-[9px]">
            <div>
              <div className="mb-1 text-slate-400">Voice Transcript</div>
              <p className="text-[9px] leading-relaxed text-slate-300">
                User: Open Display Settings<br />
                Holi: Target #3 locked at 125%.
              </p>
            </div>
            <div className="border-t border-[#22262F] pt-1.5">
              <div className="text-slate-500">SHA-256 Ledger</div>
              <div className="mt-0.5 truncate text-[8px] text-[#E5A93B]">8816263612352e6445a667...</div>
              <div className="truncate text-[8px] text-slate-500">a379386c7901251b826679...</div>
            </div>
          </div>
        </div>
        <div className="mt-2 flex items-center gap-2 font-mono text-[9px]">
          <button onClick={onToggleVoice} className={`border px-2 py-0.5 ${activeVoice ? "border-[#E5A93B] text-[#E5A93B]" : "border-[#22262F] text-slate-400"}`}>
            {activeVoice ? "MIC ON" : "MIC"}
          </button>
          <div className="flex-1 border-b border-[#22262F] pb-0.5 text-slate-500">Enter command...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-64 w-full overflow-hidden rounded-xl border border-[#E2DFD7] bg-[#F7F6F2] p-3 text-[#141518]">
      <div className="flex items-center justify-between border-b border-[#E2DFD7] pb-2">
        <div className="flex items-baseline gap-1.5">
          <span className="text-sm font-bold tracking-tight">Holi</span>
          <span className="text-xs text-[#6B6A65]">होली</span>
        </div>
        <div className="flex gap-3 text-[10px] text-[#575652]">
          <span className="font-semibold text-[#141518]">Voice</span>
          <span>Studio</span>
          <span>Vision</span>
          <span>Flows</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="rounded-lg bg-[#141518] px-2 py-0.5 text-[10px] font-medium text-white">Run</span>
          <span className="text-[10px] font-semibold text-red-700">Stop</span>
        </div>
      </div>
      <div className="mt-3 grid h-[175px] grid-cols-12 gap-3">
        <div className="col-span-6 flex flex-col items-center justify-center">
          <button
            onClick={onToggleVoice}
            className={`relative flex h-28 w-28 items-center justify-center rounded-full border border-[#E2DFD7] transition duration-300 ${
              activeVoice ? "scale-105" : "hover:scale-[1.03]"
            }`}
            style={{
              background:
                "radial-gradient(circle at 30% 30%, rgba(251,146,60,0.85), transparent 58%), radial-gradient(circle at 70% 35%, rgba(244,63,94,0.72), transparent 60%), radial-gradient(circle at 55% 75%, rgba(15,118,110,0.82), transparent 62%), #fff",
            }}
            title="Tap to toggle voice state"
          >
            <span className="sr-only">Toggle voice orb</span>
          </button>
          <span className="mt-2 text-[10px] text-[#6B6A65]">
            {activeVoice ? "सुन रही हूँ · Live" : "बोलने के लिए टैप करें"}
          </span>
        </div>
        <div className="col-span-6 flex flex-col justify-between border-l border-[#E2DFD7] pl-3">
          <div className="divide-y divide-[#E2DFD7] text-[10px]">
            <div className="py-1.5">
              <div className="font-medium">01. Inspect screen elements</div>
              <div className="text-[9px] text-[#6B6A65]">7 anchors ready</div>
            </div>
            <div className="py-1.5">
              <div className="font-medium">02. Open Display Settings</div>
              <div className="text-[9px] text-[#6B6A65]">Verified · 0 LLM</div>
            </div>
            <div className="py-1.5 text-[10px] text-[#4B4A46]">
              “हाँ, सेटिंग्स खोल दी हैं।”
            </div>
          </div>
          <div className="flex items-center justify-between border-t border-[#E2DFD7] pt-2 text-[10px] text-[#6B6A65]">
            <span>Ask Holi anything...</span>
            <Play className="h-3 w-3 text-[#141518]" />
          </div>
        </div>
      </div>
    </div>
  );
}

export function DesignPreviewsView({
  lang,
  activeGlass,
  onApplyGlass,
}: {
  lang: Lang;
  activeGlass?: GlassVariant;
  onApplyGlass?: (variant: GlassVariant, label: string) => void;
}) {
  const [selectedId, setSelectedId] = useState<DesignId | null>(null);
  const [viewMode, setViewMode] = useState<"mockup" | "interactive">("mockup");
  const [activeVoiceMap, setActiveVoiceMap] = useState<Record<string, boolean>>({});
  const [zoomImg, setZoomImg] = useState<DesignConcept | null>(null);
  const [appliedId, setAppliedId] = useState<DesignId | null>(null);

  const handleApply = (concept: DesignConcept) => {
    const targetGlass = DESIGN_TO_GLASS[concept.id];
    setAppliedId(concept.id);
    onApplyGlass?.(targetGlass, concept.name);
    setTimeout(() => setAppliedId((cur) => (cur === concept.id ? null : cur)), 2400);
  };

  const toggleVoice = (id: DesignId) => {
    setActiveVoiceMap((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const visibleConcepts = selectedId ? CONCEPTS.filter((c) => c.id === selectedId) : CONCEPTS;

  return (
    <div className="space-y-5">
      {/* Header Toolbar */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-xl font-bold text-white">
            {lang === "hi" ? "Holi के लिए 4 यूनिक UI डिज़ाइन प्रीव्यूज" : "4 Unique UI Design Previews for Holi"}
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            {lang === "hi"
              ? "हर डिज़ाइन का हाई-रेज़ोल्यूशन कॉन्सेप्ट मॉकअप और लाइव इंटरैक्टिव प्रीव्यू देखें। ज़ूम करने के लिए किसी भी इमेज पर क्लिक करें।"
              : "Compare high-resolution concept mockups alongside interactive live previews. Click any mockup to zoom."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg bg-slate-900 p-1 text-xs">
            <button
              onClick={() => setViewMode("mockup")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition ${
                viewMode === "mockup" ? "bg-slate-700 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              <Eye className="h-3.5 w-3.5" />
              {lang === "hi" ? "मॉकअप इमेज" : "Concept Mockup"}
            </button>
            <button
              onClick={() => setViewMode("interactive")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition ${
                viewMode === "interactive" ? "bg-slate-700 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              {lang === "hi" ? "लाइव प्रीव्यू" : "Interactive Live"}
            </button>
          </div>

          {selectedId && (
            <button
              onClick={() => setSelectedId(null)}
              className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
            >
              {lang === "hi" ? "सभी 4 देखें" : "Show All 4"}
            </button>
          )}
        </div>
      </div>

      {/* Filter Row */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setSelectedId(null)}
          className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
            selectedId === null ? "bg-white text-slate-950" : "border border-slate-800 text-slate-300 hover:bg-slate-800"
          }`}
        >
          {lang === "hi" ? "सभी 4 डिज़ाइन" : "All 4 Designs"}
        </button>
        {CONCEPTS.map((c) => (
          <button
            key={c.id}
            onClick={() => setSelectedId(c.id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              selectedId === c.id ? "bg-white text-slate-950" : "border border-slate-800 text-slate-300 hover:bg-slate-800"
            }`}
          >
            {c.num}. {c.name}
          </button>
        ))}
      </div>

      {/* Cards Grid */}
      <div className={`grid grid-cols-1 gap-5 ${selectedId ? "xl:grid-cols-1" : "xl:grid-cols-2"}`}>
        {visibleConcepts.map((c) => (
          <div key={c.id} className="glass-panel flex flex-col gap-4 rounded-2xl p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="text-xs text-slate-400">
                  {c.num} · {lang === "hi" ? c.subtitleHi : c.subtitleEn}
                </div>
                <h3 className="mt-0.5 text-base font-semibold text-white">{c.name}</h3>
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                {onApplyGlass && (
                  <button
                    type="button"
                    onClick={() => handleApply(c)}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                      appliedId === c.id || activeGlass === DESIGN_TO_GLASS[c.id]
                        ? "border border-emerald-400/50 bg-emerald-500/25 text-emerald-100"
                        : "bg-gradient-to-r from-cyan-500 to-violet-500 text-white shadow hover:opacity-95"
                    }`}
                  >
                    {appliedId === c.id || activeGlass === DESIGN_TO_GLASS[c.id] ? (
                      <>
                        <Check className="h-3 w-3" />
                        {lang === "hi" ? "लागू है" : "Applied"}
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3 w-3" />
                        {lang === "hi" ? "लागू करें" : "Apply Theme"}
                      </>
                    )}
                  </button>
                )}
                <button
                  onClick={() => setZoomImg(c)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-[11px] text-slate-300 hover:bg-slate-800 hover:text-white"
                  title={lang === "hi" ? "बड़ा देखें" : "Open fullscreen"}
                >
                  <Maximize2 className="h-3 w-3" />
                  {lang === "hi" ? "बड़ा देखें" : "Zoom"}
                </button>
              </div>
            </div>

            {viewMode === "mockup" ? (
              <button
                onClick={() => setZoomImg(c)}
                className="group relative block overflow-hidden rounded-xl border border-slate-800 text-left"
              >
                <img
                  src={c.image}
                  alt={`${c.name} UI design preview for Holi`}
                  referrerPolicy="no-referrer"
                  className="aspect-video w-full object-cover transition duration-300 group-hover:scale-[1.015]"
                />
              </button>
            ) : (
              <LiveThemePreview
                id={c.id}
                activeVoice={Boolean(activeVoiceMap[c.id])}
                onToggleVoice={() => toggleVoice(c.id)}
              />
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-800/80 pt-3 text-xs">
              <div className="text-slate-300">
                <span className="text-slate-500">{lang === "hi" ? "सबसे बेहतर: " : "Best for: "}</span>
                {lang === "hi" ? c.bestForHi : c.bestForEn}
              </div>
              <div className="flex items-center gap-2">
                {c.palette.map((p) => (
                  <div key={p.hex} className="flex items-center gap-1 text-[11px] text-slate-400">
                    <span
                      className="h-3 w-3 rounded-sm border border-white/20"
                      style={{ backgroundColor: p.hex }}
                    />
                    <span className="font-mono">{p.hex}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Fullscreen Lightbox Modal */}
      {zoomImg && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4 backdrop-blur-sm"
          onClick={() => setZoomImg(null)}
        >
          <div className="relative w-full max-w-6xl space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold text-white">
                  {zoomImg.num}. {zoomImg.name}
                </h3>
                <p className="text-xs text-slate-400">{lang === "hi" ? zoomImg.subtitleHi : zoomImg.subtitleEn}</p>
              </div>
              <div className="flex items-center gap-2">
                {onApplyGlass && (
                  <button
                    type="button"
                    onClick={() => handleApply(zoomImg)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-cyan-500 to-violet-500 px-3 py-1.5 text-xs font-semibold text-white shadow hover:opacity-95"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {activeGlass === DESIGN_TO_GLASS[zoomImg.id]
                      ? lang === "hi" ? "लागू है" : "Applied"
                      : lang === "hi" ? "यह थीम लागू करें" : "Apply This Theme"}
                  </button>
                )}
                <button
                  onClick={() => setZoomImg(null)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white hover:bg-slate-800"
                >
                  <X className="h-4 w-4" />
                  {lang === "hi" ? "बंद करें" : "Close"}
                </button>
              </div>
            </div>
            <img
              src={zoomImg.image}
              alt={`${zoomImg.name} full preview`}
              referrerPolicy="no-referrer"
              className="w-full rounded-xl border border-slate-700 shadow-2xl"
            />
            <div className="flex items-center justify-end gap-2 text-xs text-slate-400">
              <OctagonX className="h-3.5 w-3.5 text-slate-500" />
              <span>{lang === "hi" ? zoomImg.bestForHi : zoomImg.bestForEn}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
