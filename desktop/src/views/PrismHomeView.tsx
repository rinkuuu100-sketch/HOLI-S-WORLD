import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, Mic, MicOff, Play, Sparkles, Square } from "lucide-react";
import { HoliHologram, HOLOGRAM_STATES, type HologramState } from "../components/HoliHologram";
import type { Lang } from "../lib/i18n";
import type { ParsedScreen, RunState } from "../types/holi";

interface TranscriptItem {
  id: string;
  role: "user" | "holi";
  text: string;
  state: HologramState;
}

interface Props {
  lang: Lang;
  hologramState: HologramState;
  hologramCaption: string;
  onChangeState: (state: HologramState, caption?: string) => void;
  activeRun: RunState | null;
  parsedScreen: ParsedScreen | null;
  onSendCommand: (text: string) => Promise<{ reply: string; matched: boolean }>;
  onRunGoal: (goal: string) => Promise<void>;
  onScanScreen: () => Promise<void>;
  onOpenStudio: () => void;
}

const DEMO_SEQUENCE: Array<{ state: HologramState; hi: string; en: string; ms: number }> = [
  {
    state: "listening",
    hi: "सुन रहा हूँ: “डिस्प्ले सेटिंग्स खोलो और हेल्थ चेक करो”",
    en: "Listening: “Open Display Settings and check system health”",
    ms: 1700,
  },
  {
    state: "thinking",
    hi: "प्लानिंग: सबसे सुरक्षित 3-स्टेप DAG बना रहा हूँ...",
    en: "Thinking: Building safest 3-step DAG plan...",
    ms: 1800,
  },
  {
    state: "vision",
    hi: "स्क्रीन स्कैन: OmniParser SoM से 7 एलिमेंट पहचान रहा हूँ...",
    en: "Vision: Scanning 7 elements via OmniParser SoM + UIA...",
    ms: 1900,
  },
  {
    state: "acting",
    hi: "एक्शन: सुरक्षित सैंडबॉक्स में स्टेप्स चला रहा हूँ...",
    en: "Executing: Running verified steps in safe sandbox...",
    ms: 1900,
  },
  {
    state: "approval",
    hi: "अनुमति: संवेदनशील बदलाव से पहले आपकी मंज़ूरी चाहिए",
    en: "Approval: Paused before sensitive change for confirmation",
    ms: 1800,
  },
  {
    state: "done",
    hi: "पूरा हुआ: सभी स्टेप्स SHA-256 रसीद के साथ वेरीफाइड",
    en: "Done: All steps verified with SHA-256 receipt",
    ms: 2200,
  },
];

export function PrismHomeView({
  lang,
  hologramState,
  hologramCaption,
  onChangeState,
  activeRun,
  parsedScreen,
  onSendCommand,
  onRunGoal,
  onScanScreen,
  onOpenStudio,
}: Props) {
  const [command, setCommand] = useState("");
  const [demoRunning, setDemoRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [micNotice, setMicNotice] = useState("");
  const [barLevels, setBarLevels] = useState<number[]>(() => Array(16).fill(0.08));

  const demoTimerRef = useRef<number | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const freqDataRef = useRef<Float32Array | null>(null);
  const audioLevelRef = useRef<number>(0);
  const meterRafRef = useRef<number>(0);

  const [messages, setMessages] = useState<TranscriptItem[]>([
    {
      id: "m1",
      role: "user",
      text: lang === "hi" ? "डिस्प्ले सेटिंग्स खोलकर स्केल चेक करो।" : "Open Display Settings and check display scale.",
      state: "listening",
    },
    {
      id: "m2",
      role: "holi",
      text:
        lang === "hi"
          ? "माइक दबाकर बोलिए — आपकी आवाज़ के साथ होलोग्राम लाइव वेव्स बनाएगा।"
          : "Tap the mic and speak — the hologram waves react live to your voice.",
      state: "idle",
    },
  ]);

  const stopMic = () => {
    if (meterRafRef.current) cancelAnimationFrame(meterRafRef.current);
    meterRafRef.current = 0;
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((tr) => tr.stop());
      micStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
    freqDataRef.current = null;
    audioLevelRef.current = 0;
    setMicActive(false);
    setBarLevels(Array(16).fill(0.08));
  };

  const startMic = async () => {
    stopDemo();
    setMicNotice("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 128;
      analyser.smoothingTimeConstant = 0.72;
      source.connect(analyser);

      micStreamRef.current = stream;
      audioCtxRef.current = ctx;
      analyserRef.current = analyser;
      const bins = new Uint8Array(analyser.frequencyBinCount);
      const floatBins = new Float32Array(16);
      freqDataRef.current = floatBins;

      setMicActive(true);
      onChangeState(
        "listening",
        lang === "hi"
          ? "माइक चालू है — कुछ बोलकर देखिए, वेव्स लाइव हिलेंगी!"
          : "Microphone live — speak now to watch the hologram react!"
      );

      let lastUiUpdate = 0;
      const tick = (now: number) => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(bins);
        let sum = 0;
        for (let i = 0; i < bins.length; i++) sum += bins[i];
        const avg = sum / (bins.length * 255);
        const boosted = Math.min(1, avg * 3.1);
        audioLevelRef.current = boosted;

        const step = Math.max(1, Math.floor(bins.length / 16));
        for (let i = 0; i < 16; i++) {
          floatBins[i] = Math.min(1, (bins[i * step] / 255) * 1.45);
        }

        if (now - lastUiUpdate > 55) {
          lastUiUpdate = now;
          setBarLevels(Array.from(floatBins, (v) => Math.max(0.08, v)));
        }
        meterRafRef.current = requestAnimationFrame(tick);
      };
      meterRafRef.current = requestAnimationFrame(tick);
    } catch {
      setMicActive(false);
      setMicNotice(
        lang === "hi"
          ? "ब्राउज़र ने माइक की अनुमति नहीं दी — एड्रेस बार में Allow Microphone करके फिर दबाएँ।"
          : "Microphone permission blocked — allow microphone access in your browser and try again."
      );
      onChangeState(
        "listening",
        lang === "hi"
          ? "माइक अनुमति नहीं मिली (प्रीव्यू वेव चल रही है)"
          : "No mic access yet — previewing wave motion"
      );
    }
  };

  const toggleMic = () => {
    if (micActive) {
      stopMic();
      onChangeState("idle");
    } else {
      startMic();
    }
  };

  useEffect(() => {
    return () => {
      if (demoTimerRef.current) window.clearTimeout(demoTimerRef.current);
      stopMic();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const stopDemo = () => {
    if (demoTimerRef.current) window.clearTimeout(demoTimerRef.current);
    demoTimerRef.current = null;
    setDemoRunning(false);
  };

  const runDemoSequence = () => {
    if (micActive) stopMic();
    if (demoRunning) {
      stopDemo();
      onChangeState("idle");
      return;
    }
    setDemoRunning(true);
    let idx = 0;
    const step = () => {
      if (idx >= DEMO_SEQUENCE.length) {
        setDemoRunning(false);
        return;
      }
      const item = DEMO_SEQUENCE[idx];
      onChangeState(item.state, lang === "hi" ? item.hi : item.en);
      idx += 1;
      demoTimerRef.current = window.setTimeout(step, item.ms);
    };
    step();
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const text = command.trim();
    if (!text || busy) return;
    stopDemo();
    if (micActive) stopMic();
    setBusy(true);
    setCommand("");
    setMessages((prev) => [...prev.slice(-6), { id: `u_${Date.now()}`, role: "user", text, state: "listening" }]);
    try {
      onChangeState("thinking", lang === "hi" ? `समझ रहा हूँ: “${text}”` : `Thinking about: “${text}”`);
      const res = await onSendCommand(text);
      if (res.matched) {
        onChangeState("acting", res.reply);
        setMessages((prev) => [...prev.slice(-6), { id: `h_${Date.now()}`, role: "holi", text: res.reply, state: "acting" }]);
        setTimeout(() => onChangeState("done", res.reply), 850);
      } else {
        onChangeState("vision", lang === "hi" ? "स्क्रीन संदर्भ व DAG प्लान तैयार कर रहा हूँ..." : "Inspecting screen & planning DAG...");
        await onScanScreen();
        await onRunGoal(text);
        const reply =
          lang === "hi"
            ? `सैंडबॉक्स DAG प्लान पूरा हुआ: “${text.slice(0, 42)}”`
            : `Sandbox DAG plan completed for “${text.slice(0, 42)}”`;
        setMessages((prev) => [...prev.slice(-6), { id: `h_${Date.now()}`, role: "holi", text: reply, state: "done" }]);
        onChangeState("done", reply);
      }
    } finally {
      setBusy(false);
    }
  };

  const stepsToShow =
    activeRun?.plan && activeRun.plan.length > 0
      ? activeRun.plan.map((n, i) => ({
          idx: String(i + 1).padStart(2, "0"),
          title: n.title,
          detail: n.result_summary || n.description,
          color: n.modality === "gui_som" || n.modality === "gui_uia" ? "#4F46E5" : n.modality === "code" ? "#E1306C" : "#059669",
        }))
      : [
          {
            idx: "01",
            title: lang === "hi" ? "स्क्रीन एलिमेंट्स देखें (Vision)" : "Inspect screen elements (Vision)",
            detail: lang === "hi" ? "OmniParser SoM + UIA · इंडिगो रंग" : "OmniParser SoM + UIA · Indigo",
            color: "#4F46E5",
          },
          {
            idx: "02",
            title: lang === "hi" ? "सबसे तेज़ प्लान चुनें (Thinking)" : "Select safest DAG plan (Thinking)",
            detail: lang === "hi" ? "Hybrid Local/Cloud · केसरिया रंग" : "Hybrid Local/Cloud · Saffron",
            color: "#E97817",
          },
          {
            idx: "03",
            title: lang === "hi" ? "सुरक्षित एक्शन और रसीद (Verified)" : "Execute & verify receipt (Done)",
            detail: lang === "hi" ? "SHA-256 सत्यापन · पन्ना हरा रंग" : "SHA-256 receipt · Emerald",
            color: "#059669",
          },
        ];

  const activeSwatch = HOLOGRAM_STATES.find((s) => s.id === hologramState)?.swatch ?? "#0D9488";

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left Dominant Liquid Glass Hologram Chamber */}
      <section className="liquid-glass flex flex-col items-center justify-between rounded-3xl p-6 lg:col-span-7">
        <div className="flex w-full flex-wrap items-center justify-between gap-2 text-xs opacity-80">
          <span>
            {micActive
              ? lang === "hi"
                ? "लाइव माइक सक्रिय — आपकी आवाज़ से वेव्स चल रही हैं"
                : "Live Microphone Active — reacting to your voice"
              : lang === "hi"
                ? "कलर-कोडेड लिक्विड होलोग्राम"
                : "Color-Coded Liquid Hologram"}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleMic}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-medium whitespace-nowrap transition ${
                micActive
                  ? "border-teal-400/60 bg-teal-600 text-white shadow-lg shadow-teal-600/25"
                  : "liquid-glass-subtle hover:opacity-100"
              }`}
            >
              {micActive ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
              {micActive
                ? lang === "hi"
                  ? "माइक बंद करें"
                  : "Stop Mic"
                : lang === "hi"
                  ? "माइक चालू करें"
                  : "Start Mic"}
            </button>
            <button
              type="button"
              onClick={runDemoSequence}
              className="liquid-glass-subtle inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium whitespace-nowrap transition hover:opacity-100"
            >
              {demoRunning ? <Square className="h-3 w-3 text-rose-400" /> : <Play className="h-3 w-3" />}
              {demoRunning
                ? lang === "hi"
                  ? "डेमो रोकें"
                  : "Stop Demo"
                : lang === "hi"
                  ? "रंग डेमो"
                  : "Color Demo"}
            </button>
          </div>
        </div>

        <div className="my-5 flex flex-1 flex-col items-center justify-center">
          <HoliHologram
            state={hologramState}
            caption={hologramCaption}
            lang={lang}
            size="lg"
            freqRef={freqDataRef}
            audioLevelRef={audioLevelRef}
            micActive={micActive}
            onClick={toggleMic}
          />

          {/* 16-bar live voice equalizer */}
          <div className="mt-4 flex h-8 items-center justify-center gap-1" aria-hidden="true">
            {barLevels.map((lvl, i) => (
              <span
                key={i}
                className={`w-1 rounded-full transition-all duration-75 ${micActive ? "" : "bg-current"}`}
                style={{
                  height: `${micActive ? Math.round(6 + lvl * 26) : 5}px`,
                  backgroundColor: micActive ? activeSwatch : undefined,
                  opacity: micActive ? 0.55 + lvl * 0.45 : 0.22,
                }}
              />
            ))}
          </div>

          {micNotice && (
            <p className="mt-2 max-w-md text-center text-xs text-amber-500 dark:text-amber-300">
              {micNotice}
            </p>
          )}
        </div>

        {/* Interactive Color Language Grid */}
        <div className="w-full border-t pt-4" style={{ borderColor: "var(--holi-border)" }}>
          <div className="mb-2.5 text-[11px] opacity-70">
            {lang === "hi"
              ? "हर रंग का मतलब (क्लिक करके लाइव देखें)"
              : "Color language (click any stage to preview)"}
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {HOLOGRAM_STATES.map((s) => {
              const active = hologramState === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => {
                    stopDemo();
                    if (s.id !== "listening" && micActive) stopMic();
                    onChangeState(s.id, lang === "hi" ? s.whyHi : s.whyEn);
                  }}
                  className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs transition ${
                    active
                      ? "border-white/45 bg-white/20 shadow-sm dark:bg-white/15"
                      : "liquid-glass-subtle opacity-80 hover:opacity-100"
                  }`}
                >
                  <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: s.swatch }} />
                  <span className="truncate font-medium">{lang === "hi" ? s.labelHi : s.labelEn}</span>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* Right Liquid Glass Side Column */}
      <aside className="flex flex-col gap-5 lg:col-span-5">
        {/* Workflow Steps Panel */}
        <div className="liquid-glass rounded-3xl p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold opacity-75">
              {lang === "hi" ? "सक्रिय वर्कफ़्लो चरण" : "Active Workflow Steps"}
            </h2>
            <button
              type="button"
              onClick={onOpenStudio}
              className="text-xs font-medium underline underline-offset-4 opacity-80 hover:opacity-100"
            >
              {lang === "hi" ? "स्टूडियो खोलें" : "Open Studio"}
            </button>
          </div>
          <div className="divide-y divide-slate-900/10 dark:divide-white/10">
            {stepsToShow.map((st) => (
              <div key={st.idx} className="flex items-start justify-between gap-4 py-3 first:pt-1 last:pb-0">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 text-sm font-medium">
                    <span className="font-mono text-xs opacity-60">{st.idx}.</span>
                    <span className="truncate">{st.title}</span>
                  </div>
                  <p className="mt-0.5 pl-7 text-xs opacity-70">{st.detail}</p>
                </div>
                <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: st.color }} />
              </div>
            ))}
          </div>
        </div>

        {/* Vision Grounding Glass Card */}
        <div className="liquid-glass flex items-center gap-4 rounded-3xl p-4">
          <div className="h-24 w-40 shrink-0 overflow-hidden rounded-2xl border border-white/15 bg-[#0B1020]">
            {parsedScreen?.annotated_image_b64 ? (
              <img
                src={`data:${parsedScreen.annotated_image_b64.startsWith("PHN2Zy") ? "image/svg+xml" : "image/png"};base64,${parsedScreen.annotated_image_b64}`}
                alt="Screen grounding preview"
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full w-full flex-col items-center justify-center gap-1 px-2 text-center text-[10px] text-slate-300">
                <Sparkles className="h-3.5 w-3.5 text-amber-300" />
                <span>{lang === "hi" ? "स्क्रीन प्रीव्यू" : "Screen preview"}</span>
              </div>
            )}
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-sm font-medium">
              {lang === "hi" ? "विज़न ग्राउंडिंग स्नैपशॉट" : "Vision Grounding Snapshot"}
            </div>
            <p className="mt-0.5 text-xs opacity-70">
              {parsedScreen
                ? `${parsedScreen.elements.length} elements · ${parsedScreen.latency_ms} ms`
                : lang === "hi"
                  ? "स्क्रीन स्कैन करके इंडिगो विज़न स्टेट देखें।"
                  : "Scan screen to trigger Indigo vision state."}
            </p>
            <button
              type="button"
              onClick={async () => {
                stopDemo();
                if (micActive) stopMic();
                onChangeState("vision", lang === "hi" ? "स्क्रीन के सभी UI एलिमेंट्स स्कैन हो रहे हैं..." : "Scanning all visible UI elements...");
                await onScanScreen();
                setTimeout(() => onChangeState("done", lang === "hi" ? "7 एलिमेंट्स पहचाने गए" : "7 elements grounded"), 700);
              }}
              className="liquid-glass-subtle mt-2 inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-medium hover:opacity-100"
            >
              {lang === "hi" ? "स्क्रीन स्कैन करें" : "Scan Screen"}
            </button>
          </div>
        </div>

        {/* Live Conversation + Floating Glass Command Input */}
        <div className="liquid-glass flex flex-1 flex-col justify-between rounded-3xl p-5">
          <div>
            <h3 className="mb-3 text-xs font-semibold opacity-75">
              {lang === "hi" ? "लाइव संवाद" : "Live Conversation"}
            </h3>
            <div className="max-h-36 space-y-2.5 overflow-y-auto pr-1 text-sm">
              {messages.map((m) => (
                <div key={m.id} className="flex items-baseline justify-between gap-3">
                  <p className={m.role === "user" ? "font-medium" : "opacity-75"}>{m.text}</p>
                  <span className="shrink-0 text-[11px] opacity-55">
                    {m.role === "user" ? (lang === "hi" ? "आप" : "You") : "होली"}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <form
            onSubmit={handleSubmit}
            className="liquid-glass-subtle mt-4 flex items-center gap-2 rounded-2xl p-1.5"
          >
            <button
              type="button"
              onClick={toggleMic}
              title={micActive ? (lang === "hi" ? "माइक बंद करें" : "Stop microphone") : (lang === "hi" ? "माइक चालू करें" : "Start microphone")}
              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition ${
                micActive
                  ? "bg-teal-600 text-white shadow-md shadow-teal-600/30"
                  : "hover:bg-white/10"
              }`}
            >
              {micActive ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
            <input
              value={command}
              onChange={(e) => setCommand(e.target.value)}
              placeholder={
                lang === "hi"
                  ? "होली को कमांड लिखें (जैसे: List windows)..."
                  : "Ask Holi anything (e.g. List windows)..."
              }
              className="h-9 flex-1 bg-transparent px-1 text-sm placeholder:opacity-55 focus:outline-none"
            />
            <button
              type="submit"
              disabled={busy || !command.trim()}
              className="holi-gradient-bg inline-flex h-9 items-center gap-1.5 rounded-xl px-4 text-xs font-semibold text-white shadow-md transition hover:opacity-95 disabled:opacity-40"
            >
              <span>{lang === "hi" ? "चलाएँ" : "Run"}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </form>
        </div>
      </aside>
    </div>
  );
}
