import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  Image as ImageIcon,
  KeyRound,
  Mic,
  MicOff,
  PhoneOff,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Square,
  Subtitles,
  WifiOff,
  X,
  XCircle,
} from "lucide-react";
import { api, liveWsUrl, type GeminiQuota, type ProactiveReport } from "../lib/api";
import { copy, type Lang } from "../lib/i18n";
import { CAPTION_LANG_OPTIONS, formatCaptionForLang, type CaptionLang } from "../lib/captionScript";
import { HoliHologram, HOLOGRAM_STATES, type HologramState } from "../components/HoliHologram";
import type { OverlayMode } from "../App";
import type { ExecutionBackend, ParsedScreen, RunState } from "../types/holi";

interface TranscriptItem {
  id: string;
  role: "user" | "holi" | "action";
  text: string;
  ok?: boolean;
}

interface CaptionImageItem {
  url: string;
  prompt: string;
  model?: string;
}

interface Props {
  lang: Lang;
  captionLang: CaptionLang;
  onCaptionLangChange: (next: CaptionLang) => void;
  overlayMode: OverlayMode;
  onOverlayModeChange: (next: OverlayMode) => void;
  hologramState: HologramState;
  hologramCaption: string;
  onChangeState: (state: HologramState, caption?: string) => void;
  activeRun: RunState | null;
  parsedScreen: ParsedScreen | null;
  defaultBackend: ExecutionBackend;
  captionsEnabled: boolean;
  onToggleCaptions: (next?: boolean) => void;
  onOpenSettings: () => void;
  onConfigChanged?: () => void;
  onSendCommand: (text: string) => Promise<{ reply: string; matched: boolean; tool?: string | null; result?: any }>;
  onRunGoal: (goal: string) => Promise<void>;
  onScanScreen: () => Promise<void>;
  onOpenStudio: () => void;
  onSyncOverlay: (payload: {
    state: HologramState;
    level: number;
    label: string;
    micActive: boolean;
    captionsEnabled: boolean;
    captionText: string;
    captionImageUrl?: string;
    errorText?: string;
  }) => void;
  onSendLipSync?: (payload: {
    active?: boolean;
    reset?: boolean;
    source?: "gemini" | "tts";
    speechId?: string;
    delta?: string;
    text?: string;
    pace?: number;
    boundaryChar?: number;
    rms?: number;
    peak?: number;
    micLevel?: number;
    low?: number;
    mid?: number;
    high?: number;
    errorText?: string;
  }) => void;
}

const DEMO_SEQUENCE: Array<{ state: HologramState; hi: string; en: string; ms: number }> = [
  { state: "listening", hi: "सुन रही हूँ: “डिस्प्ले सेटिंग्स खोलो और हेल्थ चेक करो”", en: "Listening: “Open Display Settings and check system health”", ms: 1600 },
  { state: "thinking", hi: "प्लानिंग: सबसे सुरक्षित 3-स्टेप DAG बना रही हूँ...", en: "Thinking: Building safest 3-step DAG plan...", ms: 1600 },
  { state: "vision", hi: "स्क्रीन स्कैन: OmniParser SoM + UIA से एलिमेंट्स देख रही हूँ...", en: "Vision: Scanning elements via OmniParser SoM + UIA...", ms: 1700 },
  { state: "acting", hi: "एक्शन: Windows पर सुरक्षित स्टेप चला रही हूँ...", en: "Executing: Running verified action on Windows...", ms: 1700 },
  { state: "approval", hi: "अनुमति: संवेदनशील बदलाव से पहले आपकी मंज़ूरी चाहिए", en: "Approval: Paused before sensitive change", ms: 1600 },
  { state: "done", hi: "पूरा हुआ: सभी स्टेप्स SHA-256 रसीद के साथ वेरीफाइड", en: "Done: Verified with SHA-256 receipt", ms: 1800 },
];

function bytesToB64(bytes: Uint8Array): string {
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i]);
  return btoa(binary);
}

function downsampleToPcm16kB64(input: Float32Array, inputSampleRate: number): string {
  const targetRate = 16000;
  let samples: Float32Array;
  if (inputSampleRate === targetRate) {
    samples = input;
  } else {
    const ratio = inputSampleRate / targetRate;
    const outLen = Math.max(1, Math.round(input.length / ratio));
    samples = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) {
      samples[i] = input[Math.min(input.length - 1, Math.floor(i * ratio))];
    }
  }
  const pcm = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    // Soft tanh limiter avoids digital clipping on rapid/loud dictation (LOG-0004)
    const raw = samples[i];
    const limited = Math.abs(raw) > 0.72 ? Math.tanh(raw * 1.12) : raw;
    const s = Math.max(-1, Math.min(1, limited));
    pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return bytesToB64(new Uint8Array(pcm.buffer));
}

function pcm24kB64ToFloat32(b64: string): Float32Array<ArrayBuffer> {
  const binary = atob(b64);
  const len = binary.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) bytes[i] = binary.charCodeAt(i);
  const view = new DataView(bytes.buffer);
  const count = Math.floor(len / 2);
  const out = new Float32Array(new ArrayBuffer(count * 4));
  for (let i = 0; i < count; i++) out[i] = view.getInt16(i * 2, true) / 32768;
  return out;
}

function computeRms(samples: Float32Array, gain = 4.5): number {
  let sum = 0;
  const step = Math.max(1, Math.floor(samples.length / 256));
  let count = 0;
  for (let i = 0; i < samples.length; i += step) {
    sum += samples[i] * samples[i];
    count++;
  }
  return count > 0 ? Math.min(1, Math.sqrt(sum / count) * gain) : 0;
}

function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const id = window.setTimeout(() => reject(new Error(`${label} timed out after ${ms}ms`)), ms);
    promise.then(
      (v) => {
        window.clearTimeout(id);
        resolve(v);
      },
      (e) => {
        window.clearTimeout(id);
        reject(e);
      }
    );
  });
}

export function PrismHomeView({
  lang,
  captionLang,
  onCaptionLangChange,
  overlayMode,
  onOverlayModeChange,
  hologramState,
  hologramCaption,
  onChangeState,
  activeRun,
  parsedScreen,
  defaultBackend,
  captionsEnabled,
  onToggleCaptions,
  onOpenSettings,
  onConfigChanged,
  onSendCommand,
  onRunGoal,
  onScanScreen,
  onOpenStudio,
  onSyncOverlay,
  onSendLipSync,
}: Props) {
  const tl = copy[lang].live;

  // Live Gemini Voice settings loaded from backend
  const [liveReady, setLiveReady] = useState(false);
  const [liveModel, setLiveModel] = useState("gemini-live-1");
  const [voice, setVoice] = useState("Fola");
  const [aiLanguage, setAiLanguage] = useState("auto");
  const [speakerVerifyEnabled, setSpeakerVerifyEnabled] = useState(false);
  const [wakeWordEnabled, setWakeWordEnabled] = useState(false);

  // Runtime voice session state
  const [mode, setMode] = useState<"idle" | "gemini_live" | "quick_voice">("idle");
  const [connecting, setConnecting] = useState(false);
  const [connectStep, setConnectStep] = useState("");
  const [connectElapsed, setConnectElapsed] = useState(0);
  const [muted, setMuted] = useState(false);
  const [shareScreen, setShareScreen] = useState(false);
  const [speakerBadge, setSpeakerBadge] = useState("");
  const [ttfaMs, setTtfaMs] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState("");
  const [diagnosing, setDiagnosing] = useState(false);
  const [quota, setQuota] = useState<GeminiQuota | null>(null);
  const [healthReport, setHealthReport] = useState<ProactiveReport | null>(null);
  const [retryCountdown, setRetryCountdown] = useState<number>(0);
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== "undefined" ? !navigator.onLine : false
  );

  // Captions Inline Image Generation (Item #16)
  const [captionImage, setCaptionImage] = useState<CaptionImageItem | null>(null);
  const [imgPrompt, setImgPrompt] = useState("");
  const [imgBusy, setImgBusy] = useState(false);
  const [imgModalOpen, setImgModalOpen] = useState(false);

  // UI state
  const [command, setCommand] = useState("");
  const [demoRunning, setDemoRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [barLevels, setBarLevels] = useState<number[]>(() => Array(16).fill(0.08));
  const [messages, setMessages] = useState<TranscriptItem[]>([]);

  // Refs for low-latency audio loops
  const wsRef = useRef<WebSocket | null>(null);
  const demoTimerRef = useRef<number | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const micCtxRef = useRef<AudioContext | null>(null);
  const workletRef = useRef<AudioWorkletNode | null>(null);
  const procRef = useRef<ScriptProcessorNode | null>(null);
  const playCtxRef = useRef<AudioContext | null>(null);
  const playAnalyserRef = useRef<AnalyserNode | null>(null);
  const lipPumpRafRef = useRef<number>(0);
  const lipLastSendRef = useRef<number>(0);
  const nextPlayTimeRef = useRef<number>(0);
  const activeSourcesRef = useRef<AudioBufferSourceNode[]>([]);
  const pcmCarryRef = useRef<Uint8Array>(new Uint8Array(0));
  const hollyAwakeUntilRef = useRef<number>(0);
  const recognitionRef = useRef<any>(null);
  const connectTimerRef = useRef<number | null>(null);
  const connectTickRef = useRef<number | null>(null);
  const autoResumeTickRef = useRef<number | null>(null);
  const audioLevelRef = useRef<number>(0);
  const freqDataRef = useRef<Float32Array | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const meterRafRef = useRef<number>(0);
  const endRef = useRef<HTMLDivElement | null>(null);

  const mutedRef = useRef(false);
  const modeRef = useRef<"idle" | "gemini_live" | "quick_voice">("idle");
  const connectingRef = useRef(false);
  const liveReadyRef = useRef(false);
  const retryArmedRef = useRef(false);

  mutedRef.current = muted;
  modeRef.current = mode;
  connectingRef.current = connecting;
  liveReadyRef.current = liveReady;

  const rawLastCaption = messages.length > 0 ? messages[messages.length - 1].text : "";
  const lastCaption = formatCaptionForLang(rawLastCaption, captionLang);

  const applyOverlayControlCmd = (cmd: Record<string, any>) => {
    if (!cmd || typeof cmd !== "object") return;
    const act = String(cmd.action || "").toLowerCase();
    if (act === "mic_off") setMuted(true);
    else if (act === "mic_on") setMuted(false);
    else if (act === "toggle_mic") setMuted((prev) => !prev);
    else if (act === "captions_off") onToggleCaptions(false);
    else if (act === "captions_on") onToggleCaptions(true);
    else if (act === "toggle_captions") onToggleCaptions();
    else if (act === "set_mode" && (cmd.mode === "orbit" || cmd.mode === "companion")) {
      onOverlayModeChange(cmd.mode);
    } else if (act === "set_caption_lang" && (cmd.caption_lang === "hinglish" || cmd.caption_lang === "en" || cmd.caption_lang === "hi")) {
      onCaptionLangChange(cmd.caption_lang);
    }
    (window as any).holiDesktop?.controlOverlay?.(cmd);
  };

  const handleGenerateImage = async (promptOverride?: string) => {
    const pr = (promptOverride ?? imgPrompt).trim();
    if (!pr || imgBusy) return;
    setImgBusy(true);
    setErrorMsg("");
    onChangeState("thinking", captionLang === "hi" ? "इमेज बना रही हूँ..." : "Generating image...");
    try {
      const res = await api.generateCaptionImage(pr);
      if (res.ok && res.image_data_url) {
        setCaptionImage({ url: res.image_data_url, prompt: pr, model: res.model });
        setImgPrompt("");
        pushMsg("action", `Image generated: ${pr}`, true);
        onChangeState("done", pr);
      } else {
        const err = res.error || "Image generation failed.";
        setErrorMsg(err);
        onChangeState("stopped", err);
      }
    } catch (err: any) {
      const msg = String(err?.message || err);
      setErrorMsg(msg);
      onChangeState("stopped", msg);
    } finally {
      setImgBusy(false);
    }
  };

  // Push live state + formatted captions + inline image + RMS level to floating overlay
  useEffect(() => {
    const labelMap: Record<HologramState, string> = {
      idle: isOffline ? "Holi • Offline" : "Holi • Ready",
      listening: muted
        ? tl.muted
        : retryCountdown > 0
          ? `Cooldown • ${retryCountdown}s`
          : mode === "gemini_live"
            ? tl.listening
            : "Listening",
      thinking: connecting && connectStep ? `${connectStep} (${connectElapsed}s)` : "Thinking",
      vision: "Scanning Screen",
      acting: "Executing",
      approval: "Needs Approval",
      done: "Done",
      stopped: "Stopped",
    };
    onSyncOverlay({
      state: hologramState,
      level: audioLevelRef.current,
      label: labelMap[hologramState] || "Holi",
      micActive: mode !== "idle" || connecting || retryCountdown > 0,
      captionsEnabled,
      captionText: lastCaption,
      captionImageUrl: captionImage?.url || "",
    });
  }, [hologramState, mode, connecting, connectStep, connectElapsed, muted, retryCountdown, isOffline, captionsEnabled, lastCaption, captionImage, overlayMode, tl, onSyncOverlay]);

  const loadLiveCfg = () => {
    api
      .liveConfig()
      .then((cfg) => {
        setLiveReady(cfg.gemini_live_ready);
        if (cfg.model) setLiveModel(cfg.model);
        if (cfg.default_voice) setVoice(cfg.default_voice);
        if (cfg.default_language) setAiLanguage(cfg.default_language);
        if (typeof cfg.speaker_verification_enabled === "boolean") setSpeakerVerifyEnabled(cfg.speaker_verification_enabled);
        if (typeof cfg.wake_word_enabled === "boolean") setWakeWordEnabled(cfg.wake_word_enabled);
      })
      .catch(() => {});
    api.getQuota().then(setQuota).catch(() => {});
    api.getProactivePredictions(false).then(setHealthReport).catch(() => {});
  };

  useEffect(() => {
    loadLiveCfg();
    const quotaTimer = window.setInterval(() => {
      api.getQuota().then(setQuota).catch(() => {});
      api.getProactivePredictions(false).then(setHealthReport).catch(() => {});
    }, 12000);
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);

    const unsubKey = (window as any).holiDesktop?.onToggleVoice?.(() => {
      handleToggleTalk();
    });
    const unsubMute = (window as any).holiDesktop?.onToggleMute?.(() => {
      if (modeRef.current !== "idle" || connectingRef.current || retryArmedRef.current) {
        setMuted((m) => {
          const next = !m;
          mutedRef.current = next;
          return next;
        });
      } else {
        handleToggleTalk();
      }
    });
    const unsubOverlay = (window as any).holiDesktop?.onOverlayAction?.((action: string) => {
      if (action === "toggle-voice") handleToggleTalk();
      else if (action === "toggle-captions") onToggleCaptions();
    });
    return () => {
      window.clearInterval(quotaTimer);
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      if (autoResumeTickRef.current !== null) window.clearInterval(autoResumeTickRef.current);
      unsubKey?.();
      unsubMute?.();
      unsubOverlay?.();
      stopAllVoice();
      stopDemo();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (captionsEnabled) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, captionsEnabled]);

  const pushMsg = (role: TranscriptItem["role"], text: string, ok?: boolean) => {
    setMessages((prev) => [
      ...prev.slice(-30),
      { id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`, role, text, ok },
    ]);
  };

  const appendStreamingTranscript = (tid: string, role: "user" | "holi", delta: string) => {
    if (!delta) return;
    if (role === "holi") {
      onSendLipSync?.({ active: true, source: "gemini", speechId: tid || undefined, delta });
    }
    const key = tid ? `tr_${role}_${tid}` : "";
    setMessages((prev) => {
      if (key) {
        const idx = prev.findIndex((m) => m.id === key);
        if (idx >= 0) {
          const copyArr = [...prev];
          copyArr[idx] = { ...copyArr[idx], text: copyArr[idx].text + delta };
          return copyArr;
        }
      }
      return [...prev.slice(-30), { id: key || `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`, role, text: delta }];
    });
  };

  const clearConnectTimers = () => {
    if (connectTimerRef.current !== null) {
      window.clearTimeout(connectTimerRef.current);
      connectTimerRef.current = null;
    }
    if (connectTickRef.current !== null) {
      window.clearInterval(connectTickRef.current);
      connectTickRef.current = null;
    }
  };

  const stopDemo = () => {
    if (demoTimerRef.current) window.clearTimeout(demoTimerRef.current);
    demoTimerRef.current = null;
    setDemoRunning(false);
  };

  const stopLipPump = (reset = false) => {
    if (lipPumpRafRef.current) {
      cancelAnimationFrame(lipPumpRafRef.current);
      lipPumpRafRef.current = 0;
    }
    onSendLipSync?.({ active: false, reset, source: "gemini", rms: 0, low: 0, mid: 0, high: 0 });
  };

  const startLipPump = () => {
    if (lipPumpRafRef.current) return;
    const analyser = playAnalyserRef.current;
    if (!analyser) return;
    const freqBins = new Uint8Array(analyser.frequencyBinCount);
    const timeBins = new Uint8Array(analyser.fftSize);
    const avgRange = (lo: number, hi: number) => {
      const a = Math.max(0, lo);
      const b = Math.min(freqBins.length, hi);
      if (b <= a) return 0;
      let sum = 0;
      for (let i = a; i < b; i++) sum += freqBins[i];
      return Math.min(1, (sum / ((b - a) * 255)) * 1.35);
    };
    const tick = (now: number) => {
      if (!playAnalyserRef.current || activeSourcesRef.current.length === 0) {
        stopLipPump(false);
        return;
      }
      if (now - lipLastSendRef.current >= 28) {
        lipLastSendRef.current = now;
        playAnalyserRef.current.getByteFrequencyData(freqBins);
        playAnalyserRef.current.getByteTimeDomainData(timeBins);
        let sq = 0;
        let maxAbs = 0;
        for (let i = 0; i < timeBins.length; i++) {
          const v = (timeBins[i] - 128) / 128;
          sq += v * v;
          const av = Math.abs(v);
          if (av > maxAbs) maxAbs = av;
        }
        const rawRms = Math.sqrt(sq / timeBins.length);
        // Un-clipped dynamic curve: silence -> 0, whisper ~0.12, normal ~0.42-0.58, shout -> 0.90-1.0
        const rms = rawRms <= 0.008 ? 0 : Math.min(1, Math.pow((rawRms - 0.008) / 0.34, 0.88));
        const peak = maxAbs <= 0.02 ? 0 : Math.min(1, Math.pow((maxAbs - 0.02) / 0.82, 0.92));
        // 24 kHz / 256 FFT = 93.75 Hz per bin
        const low = avgRange(1, 5);   // ~120–470 Hz
        const mid = avgRange(5, 17);  // ~470–1600 Hz
        const high = avgRange(17, 56);// ~1600–5250 Hz
        audioLevelRef.current = rms;
        onSendLipSync?.({ active: true, source: "gemini", rms, peak, low, mid, high });
      }
      lipPumpRafRef.current = requestAnimationFrame(tick);
    };
    lipPumpRafRef.current = requestAnimationFrame(tick);
  };

  const ensurePlaybackCtx = () => {
    if (!playCtxRef.current || playCtxRef.current.state === "closed") {
      const ctx = new AudioContext({ sampleRate: 24000, latencyHint: "interactive" });
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.38;
      analyser.connect(ctx.destination);
      playCtxRef.current = ctx;
      playAnalyserRef.current = analyser;
      nextPlayTimeRef.current = ctx.currentTime;
    }
    if (playCtxRef.current.state === "suspended") {
      playCtxRef.current.resume().catch(() => {});
    }
    return playCtxRef.current;
  };

  const flushPlayback = () => {
    for (const src of activeSourcesRef.current) {
      try {
        src.stop();
      } catch {}
    }
    activeSourcesRef.current = [];
    pcmCarryRef.current = new Uint8Array(0);
    stopLipPump(true);
    if (playCtxRef.current) nextPlayTimeRef.current = playCtxRef.current.currentTime;
  };

  const enqueuePcm24k = (b64: string) => {
    const ctx = ensurePlaybackCtx();
    // Decode chunk and concatenate any odd carry byte from the previous chunk (prevents 8-bit shifted alien distortion!)
    const binary = atob(b64);
    const prevCarry = pcmCarryRef.current;
    const totalLen = prevCarry.length + binary.length;
    const merged = new Uint8Array(totalLen);
    if (prevCarry.length > 0) merged.set(prevCarry, 0);
    for (let i = 0; i < binary.length; i++) merged[prevCarry.length + i] = binary.charCodeAt(i);

    const usableLen = totalLen - (totalLen % 2);
    pcmCarryRef.current = totalLen % 2 === 1 ? merged.slice(usableLen) : new Uint8Array(0);
    const sampleCount = usableLen / 2;
    if (sampleCount <= 0) return;

    const view = new DataView(merged.buffer, merged.byteOffset, usableLen);
    const floatData = new Float32Array(new ArrayBuffer(sampleCount * 4));
    for (let i = 0; i < sampleCount; i++) {
      floatData[i] = Math.max(-1, Math.min(1, view.getInt16(i * 2, true) / 32768));
    }
    // Gentle 4ms fade-in/out edge ramp to prevent boundary clicks
    const ramp = Math.min(96, Math.floor(sampleCount / 4));
    for (let i = 0; i < ramp; i++) {
      const g = i / ramp;
      floatData[i] *= g;
      floatData[sampleCount - 1 - i] *= g;
    }

    const rms = computeRms(floatData, 4.8);
    audioLevelRef.current = rms;
    setBarLevels((prev) => prev.map((_, i) => Math.max(0.12, Math.min(1, rms * (0.65 + 0.6 * Math.abs(Math.sin(Date.now() / 90 + i)))))));

    const buffer = ctx.createBuffer(1, floatData.length, 24000);
    buffer.copyToChannel(floatData, 0);
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    if (playAnalyserRef.current) {
      src.connect(playAnalyserRef.current);
    } else {
      src.connect(ctx.destination);
    }
    const now = ctx.currentTime;
    // Only add jitter cushion when underrun — NEVER reset mid-sentence ahead-queued buffers (prevents overlapping alien phasing!)
    if (nextPlayTimeRef.current < now + 0.008) {
      nextPlayTimeRef.current = now + 0.04;
    }
    src.start(nextPlayTimeRef.current);
    nextPlayTimeRef.current += buffer.duration;
    activeSourcesRef.current.push(src);
    startLipPump();
    src.onended = () => {
      activeSourcesRef.current = activeSourcesRef.current.filter((x) => x !== src);
      if (activeSourcesRef.current.length === 0 && modeRef.current === "gemini_live") {
        audioLevelRef.current = 0;
        stopLipPump(false);
        onChangeState("listening", lang === "hi" ? "सुन रही हूँ — बोलिए" : "Listening — go ahead");
      }
    };
  };

  const speakBrowser = (text: string) => {
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      if (aiLanguage && aiLanguage !== "auto") u.lang = aiLanguage;
      const pace = 1.05;
      u.rate = pace;
      const speechId = `tts_${Date.now()}`;
      onChangeState("acting", text);
      onSendLipSync?.({ active: true, reset: true, source: "tts", speechId, text, pace });
      u.onboundary = (ev) => {
        if (typeof ev.charIndex === "number") {
          onSendLipSync?.({ active: true, source: "tts", speechId, boundaryChar: ev.charIndex });
        }
      };
      const done = () => {
        onSendLipSync?.({ active: false, reset: true, source: "tts", rms: 0, low: 0, mid: 0, high: 0 });
        onChangeState(modeRef.current !== "idle" ? "listening" : "idle");
      };
      u.onend = done;
      u.onerror = done;
      window.speechSynthesis.speak(u);
    } catch {
      onSendLipSync?.({ active: false, reset: true, source: "tts", rms: 0, low: 0, mid: 0, high: 0 });
      onChangeState(modeRef.current !== "idle" ? "listening" : "idle");
    }
  };

  const clearAutoResume = () => {
    if (autoResumeTickRef.current !== null) {
      window.clearInterval(autoResumeTickRef.current);
      autoResumeTickRef.current = null;
    }
    retryArmedRef.current = false;
    setRetryCountdown(0);
  };

  const stopAllVoice = (preserveRetry = false) => {
    clearConnectTimers();
    if (!preserveRetry) clearAutoResume();
    if (meterRafRef.current) cancelAnimationFrame(meterRafRef.current);
    meterRafRef.current = 0;
    flushPlayback();
    try {
      window.speechSynthesis?.cancel();
    } catch {}
    if (wsRef.current) {
      const old = wsRef.current;
      wsRef.current = null;
      old.onclose = null;
      old.onerror = null;
      old.onmessage = null;
      try {
        if (old.readyState === WebSocket.OPEN) old.send(JSON.stringify({ type: "stop" }));
      } catch {}
      try {
        old.close();
      } catch {}
    }
    if (workletRef.current) {
      try {
        workletRef.current.disconnect();
      } catch {}
      workletRef.current = null;
    }
    if (procRef.current) {
      try {
        procRef.current.disconnect();
      } catch {}
      procRef.current = null;
    }
    analyserRef.current = null;
    freqDataRef.current = null;
    if (micCtxRef.current) {
      try {
        micCtxRef.current.close();
      } catch {}
      micCtxRef.current = null;
    }
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((tr) => tr.stop());
      micStreamRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {}
      recognitionRef.current = null;
    }
    audioLevelRef.current = 0;
    setBarLevels(Array(16).fill(0.08));
    setConnecting(false);
    setConnectStep("");
    setConnectElapsed(0);
    if (!preserveRetry) {
      setMode("idle");
      setSpeakerBadge("");
      onChangeState("idle");
    }
  };

  const scheduleAutoResume = (seconds: number, reasonMsg?: string) => {
    const waitSec = Math.max(5, Math.min(180, Math.ceil(seconds || 20)));
    clearAutoResume();
    retryArmedRef.current = true;
    setRetryCountdown(waitSec);
    setErrorMsg(
      reasonMsg ||
        (lang === "hi"
          ? `Gemini कोटा लिमिट — माइक सक्रिय है, ${waitSec}s में अपने आप फिर जुड़ रही हूँ…`
          : `Gemini quota cooling down — mic stays armed, auto-resuming in ${waitSec}s…`)
    );
    onChangeState("listening", lang === "hi" ? `प्रतीक्षा (${waitSec}s)` : `Cooldown (${waitSec}s)`);
    stopAllVoice(true);

    let remaining = waitSec;
    autoResumeTickRef.current = window.setInterval(() => {
      remaining -= 1;
      if (!retryArmedRef.current) {
        clearAutoResume();
        return;
      }
      if (remaining <= 0) {
        clearAutoResume();
        setErrorMsg("");
        if (!navigator.onLine) {
          startQuickVoice();
        } else {
          startGeminiLive();
        }
      } else {
        setRetryCountdown(remaining);
      }
    }, 1000);
  };

  const startAnalyserMeter = (audioCtx: AudioContext, source: MediaStreamAudioSourceNode) => {
    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 128;
    analyser.smoothingTimeConstant = 0.72;
    source.connect(analyser);
    analyserRef.current = analyser;
    const bins = new Uint8Array(analyser.frequencyBinCount);
    const floatBins = new Float32Array(16);
    freqDataRef.current = floatBins;

    let lastUi = 0;
    let lastMicPush = 0;
    const tick = (now: number) => {
      if (!analyserRef.current) return;
      analyserRef.current.getByteFrequencyData(bins);
      let sum = 0;
      for (let i = 0; i < bins.length; i++) sum += bins[i];
      const avg = sum / (bins.length * 255);
      const micLvl = Math.min(1, avg * 3.2);
      if (activeSourcesRef.current.length === 0) {
        audioLevelRef.current = micLvl;
      }
      if (!mutedRef.current && now - lastMicPush >= 32) {
        lastMicPush = now;
        onSendLipSync?.({ micLevel: micLvl });
      }
      const step = Math.max(1, Math.floor(bins.length / 16));
      for (let i = 0; i < 16; i++) {
        floatBins[i] = Math.min(1, (bins[i * step] / 255) * 1.45);
      }
      if (now - lastUi > 55 && activeSourcesRef.current.length === 0) {
        lastUi = now;
        setBarLevels(Array.from(floatBins, (v) => Math.max(0.08, v)));
      }
      meterRafRef.current = requestAnimationFrame(tick);
    };
    meterRafRef.current = requestAnimationFrame(tick);
  };

  const startGeminiLive = async () => {
    stopDemo();
    if (connectingRef.current || modeRef.current !== "idle") {
      stopAllVoice();
      return;
    }
    if (!navigator.onLine) {
      setErrorMsg(
        lang === "hi"
          ? "ऑफ़लाइन मोड: नेटवर्क नहीं है, लोकल Quick Voice चालू कर रही हूँ।"
          : "Offline fallback: No internet detected, switching to local Quick Voice."
      );
      startQuickVoice();
      return;
    }
    clearAutoResume();
    setErrorMsg("");
    setTtfaMs(null);
    setConnectElapsed(0);
    setConnecting(true);
    setConnectStep(lang === "hi" ? "माइक शुरू हो रहा है..." : "Requesting mic...");
    onChangeState("thinking", lang === "hi" ? "माइक और Gemini सेशन जुड़ रहा है..." : "Connecting mic & Gemini Live...");
    ensurePlaybackCtx();

    const startedAt = Date.now();
    clearConnectTimers();
    connectTickRef.current = window.setInterval(() => {
      setConnectElapsed(Math.floor((Date.now() - startedAt) / 1000));
    }, 1000);

    let gotReady = false;
    let sawServerError = false;

    try {
      const stream = await withTimeout(
        navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
        }),
        10000,
        "Microphone permission"
      );
      micStreamRef.current = stream;

      setConnectStep(lang === "hi" ? "Holi बैकएंड से कनेक्ट..." : "Connecting to Holi...");
      const ws = new WebSocket(
        liveWsUrl({
          voice,
          language: aiLanguage,
          backend: defaultBackend,
          screen: shareScreen,
          model: liveModel,
          speakerVerify: speakerVerifyEnabled,
          wakeWord: wakeWordEnabled,
        })
      );
      wsRef.current = ws;

      connectTimerRef.current = window.setTimeout(() => {
        if (!gotReady) {
          setErrorMsg(
            lang === "hi"
              ? "कनेक्ट टाइमआउट (25s)। नीचे 'Diagnose' दबाकर सटीक कारण देखें।"
              : "Connection timed out after 25s. Click 'Diagnose' below to see the exact error."
          );
          stopAllVoice();
        }
      }, 25000);

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "status" && msg.status === "creating_session") {
            const label = lang === "hi" ? "Gemini सेशन बन रहा है..." : "Creating Gemini session...";
            setConnectStep(label);
            onChangeState("thinking", label);
          } else if (msg.type === "session_starting") {
            const label = msg.message || (lang === "hi" ? "लाइव ऑडियो स्ट्रीम खुल रही है..." : "Opening live audio stream...");
            setConnectStep(label);
            onChangeState("thinking", label);
          } else if (msg.type === "quota" && msg.quota) {
            setQuota(msg.quota as GeminiQuota);
          } else if (msg.type === "rate_limit") {
            // Keep mic armed & auto-resume seamlessly when quota window resets (LOG-0019, LOG-0020)
            sawServerError = true;
            if (msg.quota) setQuota(msg.quota as GeminiQuota);
            clearConnectTimers();
            scheduleAutoResume(Number(msg.retry_after_s) || 20, msg.message);
            return;
          } else if (msg.type === "ready") {
            gotReady = true;
            clearConnectTimers();
            setConnecting(false);
            setConnectStep("");
            setMode("gemini_live");
            onChangeState("listening", lang === "hi" ? "सुन रही हूँ — कुछ भी बोलिए!" : "Listening — speak in any language!");
            if (wakeWordEnabled) setSpeakerBadge(tl.wakeWaiting);
          } else if (msg.type === "audio") {
            onChangeState("acting", lang === "hi" ? "बोल रही हूँ..." : "Speaking...");
            enqueuePcm24k(msg.data);
          } else if (msg.type === "ttfa" && typeof msg.ms === "number") {
            setTtfaMs(msg.ms);
          } else if (msg.type === "interrupted") {
            flushPlayback();
            audioLevelRef.current = 0;
            onChangeState("listening");
          } else if (msg.type === "transcript" && msg.text) {
            if (msg.source === "user" && /\b(holly|holi)\b|हॉली|होली/i.test(String(msg.text))) {
              hollyAwakeUntilRef.current = Date.now() + 20000;
              setSpeakerBadge("Awake: Holly");
            }
            appendStreamingTranscript(msg.transcript_id || "", msg.source === "user" ? "user" : "holi", msg.text);
          } else if (msg.type === "overlay_control") {
            applyOverlayControlCmd(msg);
          } else if (msg.type === "caption_image" && msg.image_data_url) {
            setCaptionImage({ url: String(msg.image_data_url), prompt: String(msg.prompt || ""), model: String(msg.model || "") });
          } else if (msg.type === "wake_detected") {
            hollyAwakeUntilRef.current = Date.now() + 20000;
            setSpeakerBadge(`Wake: ${msg.word} (${Math.round((msg.score || 0) * 100)}%)`);
          } else if (msg.type === "speaker_verify") {
            setSpeakerBadge(
              msg.verified
                ? `${tl.ownerLocked} (${Math.round((msg.score || 0) * 100)}%)`
                : `${tl.otherVoiceIgnored} (${Math.round((msg.score || 0) * 100)}%)`
            );
          } else if (msg.type === "status" && msg.status === "reconnecting") {
            onChangeState("thinking", "Reconnecting...");
          } else if (msg.type === "tool_start") {
            onChangeState("vision", `${msg.name}...`);
          } else if (msg.type === "tool_result") {
            const ok = Boolean(msg.result?.ok);
            const detail = msg.result?.message || msg.result?.error || (ok ? "done" : "Action failed");
            if (msg.result?.overlay_control) {
              applyOverlayControlCmd(msg.result.overlay_control);
            }
            if (ok && msg.result?.image_data_url) {
              setCaptionImage({ url: String(msg.result.image_data_url), prompt: String(msg.result.prompt || ""), model: String(msg.result.model || "") });
            }
            pushMsg("action", `${msg.name}: ${detail}`, ok);
            if (!ok) {
              setErrorMsg(`${msg.name}: ${detail}`);
              onSendLipSync?.({ errorText: `${msg.name}: ${detail}` });
              onChangeState("stopped", detail);
            } else {
              onChangeState("done", detail);
            }
            setTimeout(() => {
              if (modeRef.current === "gemini_live") onChangeState("listening");
            }, ok ? 900 : 2200);
          } else if (msg.type === "error") {
            sawServerError = true;
            clearConnectTimers();
            const errText = msg.message || "Live voice error";
            if (/429|rate limit|quota|too many requests/i.test(errText)) {
              scheduleAutoResume(20, errText);
              return;
            }
            setErrorMsg(errText);
            onSendLipSync?.({ errorText: errText });
            stopAllVoice();
          }
        } catch {}
      };

      ws.onerror = async () => {
        if (sawServerError) return;
        clearConnectTimers();
        let errText = "Live WebSocket error. Click Diagnose or check Settings.";
        try {
          await api.status();
        } catch {
          errText = "Local Holi backend (127.0.0.1:8765) is not responding.";
        }
        setErrorMsg(errText);
        onSendLipSync?.({ errorText: errText });
        stopAllVoice();
      };

      ws.onclose = (ev) => {
        clearConnectTimers();
        if (retryArmedRef.current) return;
        if (!gotReady && !sawServerError && connectingRef.current) {
          const errText = `Live connection closed before ready (code ${ev.code}${ev.reason ? `: ${ev.reason}` : ""}).`;
          setErrorMsg(errText);
          onSendLipSync?.({ errorText: errText });
          stopAllVoice();
          return;
        }
        if (modeRef.current === "gemini_live" || connectingRef.current) {
          stopAllVoice();
        }
      };

      const audioCtx = new AudioContext({ latencyHint: "interactive" });
      if (audioCtx.state === "suspended") {
        await withTimeout(audioCtx.resume(), 1500, "AudioContext resume").catch(() => {});
      }
      micCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      startAnalyserMeter(audioCtx, source);

      // Instant client-side barge-in with dual-audio echo-ducking threshold (LOG-0012)
      let bargeHits = 0;
      const maybeBargeIn = (micRms: number) => {
        const isAiSpeaking = activeSourcesRef.current.length > 0 || Boolean(window.speechSynthesis?.speaking);
        if (!isAiSpeaking || mutedRef.current) {
          bargeHits = 0;
          return;
        }
        // Higher threshold during active speaker playback prevents self-echo interruption
        if (micRms > 0.145) {
          bargeHits += 1;
          if (bargeHits >= 4) {
            bargeHits = 0;
            flushPlayback();
            try {
              window.speechSynthesis?.cancel();
            } catch {}
            audioLevelRef.current = 0;
            onChangeState("listening", lang === "hi" ? "सुन रही हूँ — बोलिए" : "Listening — go ahead");
            if (ws.readyState === WebSocket.OPEN) {
              try {
                ws.send(JSON.stringify({ type: "interrupt" }));
              } catch {}
            }
          }
        } else {
          bargeHits = Math.max(0, bargeHits - 1);
        }
      };

      try {
        await withTimeout(audioCtx.audioWorklet.addModule("./pcm-worklet.js"), 1500, "AudioWorklet load");
        if (wsRef.current !== ws) return;
        const worklet = new AudioWorkletNode(audioCtx, "holi-pcm-capture");
        workletRef.current = worklet;
        worklet.port.onmessage = (ev) => {
          if (mutedRef.current || ws.readyState !== WebSocket.OPEN) return;
          const { pcm, rms } = ev.data as { pcm: ArrayBuffer; rms: number };
          const isAiSpeaking = activeSourcesRef.current.length > 0 || Boolean(window.speechSynthesis?.speaking);
          maybeBargeIn(typeof rms === "number" ? rms : 0);
          // Echo ducking: suppress quiet speaker bleed while Holi is talking (LOG-0012)
          if (isAiSpeaking && (typeof rms === "number" ? rms : 0) < 0.095) return;
          ws.send(JSON.stringify({ type: "audio", data: bytesToB64(new Uint8Array(pcm)) }));
        };
        source.connect(worklet);
        worklet.connect(audioCtx.destination);
      } catch {
        if (wsRef.current !== ws) return;
        const processor = audioCtx.createScriptProcessor(1024, 1, 1);
        procRef.current = processor;
        processor.onaudioprocess = (e) => {
          if (mutedRef.current || ws.readyState !== WebSocket.OPEN) return;
          const input = e.inputBuffer.getChannelData(0);
          const rms = computeRms(input, 2.2);
          const isAiSpeaking = activeSourcesRef.current.length > 0 || Boolean(window.speechSynthesis?.speaking);
          maybeBargeIn(rms);
          if (isAiSpeaking && rms < 0.095) return;
          ws.send(JSON.stringify({ type: "audio", data: downsampleToPcm16kB64(input, audioCtx.sampleRate) }));
        };
        source.connect(processor);
        processor.connect(audioCtx.destination);
      }
    } catch (err: any) {
      clearConnectTimers();
      const errText = `Mic/Connect error: ${err?.message || err}`;
      setErrorMsg(errText);
      onSendLipSync?.({ errorText: errText });
      stopAllVoice();
    }
  };

  const startQuickVoice = () => {
    stopDemo();
    setErrorMsg("");
    ensurePlaybackCtx();
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setErrorMsg(tl.addKeyBanner);
      return;
    }
    const rec = new SR();
    rec.lang = aiLanguage === "auto" ? "en-IN" : aiLanguage;
    rec.continuous = true;
    rec.interimResults = false;
    recognitionRef.current = rec;
    setMode("quick_voice");
    onChangeState("listening", lang === "hi" ? "Quick Voice चालू है — बोलिए!" : "Quick Voice active — speak now!");

    rec.onresult = async (ev: any) => {
      const spoken = String(ev.results[ev.results.length - 1][0].transcript || "").trim();
      if (!spoken) return;
      // Silence-idle wake gate: stay quiet until hearing 'Holly' / 'Holi' / 'हॉली' / 'होली' (Item #15)
      if (wakeWordEnabled) {
        const hasWake = /\b(holly|holi)\b|हॉली|होली/i.test(spoken);
        if (hasWake) {
          hollyAwakeUntilRef.current = Date.now() + 20000;
          setSpeakerBadge("Awake: Holly");
        } else if (Date.now() > hollyAwakeUntilRef.current) {
          setSpeakerBadge("Idle (say 'Holly' to wake)");
          return;
        }
      }
      pushMsg("user", spoken);
      onChangeState("thinking", spoken);
      try {
        const res = await onSendCommand(spoken);
        if (res.result?.overlay_control) applyOverlayControlCmd(res.result.overlay_control);
        if (res.result?.ok && res.result?.image_data_url) {
          setCaptionImage({ url: String(res.result.image_data_url), prompt: String(res.result.prompt || spoken), model: String(res.result.model || "") });
        }
        if (res.matched && res.tool) {
          pushMsg("action", `${res.tool}: ${res.result?.message || "done"}`, Boolean(res.result?.ok));
        }
        pushMsg("holi", res.reply);
        speakBrowser(res.reply);
      } catch (e: any) {
        setErrorMsg(String(e?.message || e));
        onChangeState("listening");
      }
    };
    rec.onerror = (ev: any) => {
      if (ev.error === "network" || ev.error === "not-allowed") {
        setErrorMsg(`Quick Voice error: ${ev.error}`);
      }
    };
    rec.onend = () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.start();
        } catch {}
      }
    };
    rec.start();
  };

  const handleToggleTalk = () => {
    if (modeRef.current !== "idle" || connectingRef.current || retryArmedRef.current) stopAllVoice(false);
    else if (liveReadyRef.current && navigator.onLine) startGeminiLive();
    else startQuickVoice();
  };

  const toggleScreen = () => {
    const next = !shareScreen;
    setShareScreen(next);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "toggle_screen", enabled: next }));
    }
    if (next) onChangeState("vision", lang === "hi" ? "स्क्रीन शेयरिंग ON है" : "Live screen vision enabled");
  };

  const runDiagnose = async () => {
    setDiagnosing(true);
    try {
      const res = await api.liveDiagnose();
      if (res.ok) {
        setErrorMsg(`✓ Diagnose OK: ${res.message || "Session ready"} (${res.model || liveModel})`);
      } else {
        setErrorMsg(`✕ Diagnose [${res.step}]: ${res.error || "failed"}`);
      }
    } catch (e: any) {
      setErrorMsg(`✕ Diagnose error: ${e?.message || e}`);
    } finally {
      setDiagnosing(false);
    }
  };

  const runDemoSequence = () => {
    if (mode !== "idle" || connecting) stopAllVoice();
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
    setCommand("");
    pushMsg("user", text);
    api.appendConversation("user", text).catch(() => {});

    if (mode === "gemini_live" && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "text", text, mode: "immediate" }));
      return;
    }

    setBusy(true);
    try {
      onChangeState("thinking", lang === "hi" ? `समझ रही हूँ: “${text}”` : `Thinking about: “${text}”`);
      const res = await onSendCommand(text);
      if (res.result?.overlay_control) applyOverlayControlCmd(res.result.overlay_control);
      if (res.result?.ok && res.result?.image_data_url) {
        setCaptionImage({ url: String(res.result.image_data_url), prompt: String(res.result.prompt || text), model: String(res.result.model || "") });
      }
      if (res.matched) {
        if (res.tool) pushMsg("action", `${res.tool}: ${res.result?.message || res.result?.error || "done"}`, Boolean(res.result?.ok));
        if (res.result && res.result.ok === false) {
          const errDetail = res.result?.error || res.result?.message || "Action failed";
          setErrorMsg(errDetail);
          onSendLipSync?.({ errorText: errDetail });
          onChangeState("stopped", errDetail);
        } else {
          onChangeState("acting", res.reply);
          pushMsg("holi", res.reply);
          api.appendConversation("assistant", res.reply).catch(() => {});
          setTimeout(() => onChangeState("done", res.reply), 850);
        }
      } else {
        onChangeState("vision", lang === "hi" ? "स्क्रीन संदर्भ व DAG प्लान तैयार कर रही हूँ..." : "Inspecting screen & planning DAG...");
        await onScanScreen();
        await onRunGoal(text);
        const reply =
          lang === "hi"
            ? `टास्क पूरा हुआ: “${text.slice(0, 42)}”`
            : `Task completed for “${text.slice(0, 42)}”`;
        pushMsg("holi", reply);
        api.appendConversation("assistant", reply).catch(() => {});
        onChangeState("done", reply);
      }
    } catch (err: any) {
      const errDetail = `Error: ${err?.message || err}`;
      setErrorMsg(errDetail);
      pushMsg("action", errDetail, false);
      onSendLipSync?.({ errorText: errDetail });
      onChangeState("stopped", errDetail);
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
  const micActive = mode !== "idle" || retryCountdown > 0;

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left Dominant Liquid Glass Hologram Chamber (IS the real Gemini Live Voice UI!) */}
      <section className="liquid-glass flex flex-col items-center justify-between rounded-3xl p-6 lg:col-span-7">
        {!liveReady && (
          <button
            type="button"
            onClick={() => {
              onConfigChanged?.();
              onOpenSettings();
            }}
            className="mb-3 flex w-full items-center justify-between gap-2 rounded-2xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2 text-left text-xs text-amber-200 transition hover:bg-amber-500/15"
          >
            <span className="flex items-center gap-2 font-medium">
              <KeyRound className="h-4 w-4 text-amber-300" />
              {tl.addKeyBanner}
            </span>
          </button>
        )}

        {/* Top Live Controls Row */}
        <div className="flex w-full flex-wrap items-center justify-between gap-2 text-xs opacity-90">
          <div className="flex flex-wrap items-center gap-2">
            <span>
              {connecting
                ? `${connectStep || tl.connecting} (${connectElapsed}s)`
                : retryCountdown > 0
                  ? (lang === "hi" ? `माइक सक्रिय • ${retryCountdown}s में रीकनेक्ट` : `Mic Armed • Reconnecting in ${retryCountdown}s`)
                  : micActive
                    ? `${liveReady ? voice : "Quick Voice"} · ${defaultBackend === "local_windows" ? "Live PC" : "Sandbox"}`
                    : lang === "hi"
                      ? "कलर-कोडेड लिक्विड होलोग्राम"
                      : "Color-Coded Liquid Hologram"}
            </span>
            {isOffline && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] font-medium text-amber-200">
                <WifiOff className="h-3 w-3" /> {lang === "hi" ? "ऑफ़लाइन मोड" : "Offline"}
              </span>
            )}
            {quota && (
              <span
                className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
                  quota.rate_limited || retryCountdown > 0
                    ? "bg-amber-500/25 text-amber-200"
                    : "bg-white/10 text-slate-200"
                }`}
                title="Gemini API RPM / RPD usage tracker"
              >
                {quota.rpm_used}/{quota.rpm_limit} RPM · {quota.rpd_used}/{quota.rpd_limit} RPD
              </span>
            )}
            {healthReport && healthReport.enabled && healthReport.risk_level !== "low" && (
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-mono text-[10px] ${
                  healthReport.risk_level === "high"
                    ? "bg-rose-500/25 text-rose-200"
                    : "bg-amber-500/20 text-amber-200"
                }`}
                title={healthReport.predictions.map((p) => `[${p.severity}] ${p.title}`).join(" | ")}
              >
                <AlertTriangle className="h-3 w-3" />
                {healthReport.prediction_count} {lang === "hi" ? "चेतावनी" : "risk"} · {healthReport.health_score}%
              </span>
            )}
            {retryCountdown > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/20 px-2 py-0.5 font-mono text-[10px] text-cyan-200">
                <RefreshCw className="h-3 w-3 animate-spin" /> {retryCountdown}s
              </span>
            )}
            {ttfaMs !== null && mode === "gemini_live" && (
              <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
                {tl.ttfaLabel}: {ttfaMs}ms
              </span>
            )}
            {speakerBadge && (
              <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/20 px-2 py-0.5 text-[10px] text-cyan-200">
                <ShieldCheck className="h-3 w-3" /> {speakerBadge}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {connecting ? (
              <button
                type="button"
                onClick={() => stopAllVoice(false)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-amber-500"
              >
                <PhoneOff className="h-3.5 w-3.5" />
                {lang === "hi" ? "रद्द करें" : "Cancel"}
              </button>
            ) : (
              <button
                type="button"
                onClick={handleToggleTalk}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold whitespace-nowrap transition ${
                  micActive
                    ? "border-rose-400/60 bg-rose-600 text-white shadow-lg shadow-rose-600/25"
                    : "holi-gradient-bg border-white/25 text-white shadow-lg shadow-pink-500/20"
                }`}
              >
                {micActive ? <PhoneOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                {micActive ? tl.endCall : tl.startTalking}
              </button>
            )}

            {micActive && (
              <>
                <button
                  type="button"
                  onClick={() => setMuted((m) => !m)}
                  title={`${muted ? tl.unmute : tl.mute} (Ctrl+Shift+M)`}
                  className={`inline-flex h-8 w-8 items-center justify-center rounded-xl border transition ${
                    muted ? "border-amber-500/60 bg-amber-500/20 text-amber-200" : "liquid-glass-subtle"
                  }`}
                >
                  {muted ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={toggleScreen}
                  title={shareScreen ? tl.screenOn : tl.screen}
                  className={`inline-flex h-8 w-8 items-center justify-center rounded-xl border transition ${
                    shareScreen ? "border-cyan-500/60 bg-cyan-500/20 text-cyan-200" : "liquid-glass-subtle"
                  }`}
                >
                  {shareScreen ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                </button>
              </>
            )}

            <button
              type="button"
              onClick={() => onToggleCaptions()}
              title={captionsEnabled ? tl.captionsOn : tl.captionsOff}
              className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1.5 text-[11px] font-semibold transition ${
                captionsEnabled
                  ? "border-emerald-500/50 bg-emerald-500/20 text-emerald-200"
                  : "liquid-glass-subtle opacity-70"
              }`}
            >
              <Subtitles className="h-3.5 w-3.5" />
              CC
            </button>

            <button
              type="button"
              onClick={runDemoSequence}
              className="liquid-glass-subtle inline-flex items-center gap-1 rounded-xl px-2.5 py-1.5 text-[11px] font-medium whitespace-nowrap transition hover:opacity-100"
            >
              {demoRunning ? <Square className="h-3 w-3 text-rose-400" /> : <Play className="h-3 w-3" />}
              {demoRunning ? (lang === "hi" ? "रोकें" : "Stop") : lang === "hi" ? "डेमो" : "Demo"}
            </button>
          </div>
        </div>

        {/* Center 8-State Audio-Reactive Liquid Hologram Orb */}
        <div className="my-4 flex flex-1 flex-col items-center justify-center">
          <HoliHologram
            state={hologramState}
            caption={hologramCaption}
            lang={lang}
            size="lg"
            freqRef={freqDataRef}
            audioLevelRef={audioLevelRef}
            micActive={micActive || connecting}
            onClick={handleToggleTalk}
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

          {errorMsg && (
            <div className="mt-3 flex max-w-md items-center justify-between gap-2 rounded-xl border border-rose-500/40 bg-rose-500/15 px-3 py-2 text-xs text-rose-200">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-300" />
              <span className="min-w-0 flex-1 break-words leading-snug">{errorMsg}</span>
              <button
                type="button"
                disabled={diagnosing}
                onClick={runDiagnose}
                className="shrink-0 rounded-lg border border-cyan-500/40 bg-cyan-500/20 px-2.5 py-1 text-[10px] font-semibold text-cyan-200 hover:bg-cyan-500/30 disabled:opacity-50"
              >
                {diagnosing ? "Testing..." : "Diagnose"}
              </button>
            </div>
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
                onChangeState("vision", lang === "hi" ? "स्क्रीन के सभी UI एलिमेंट्स स्कैन हो रहे हैं..." : "Scanning all visible UI elements...");
                await onScanScreen();
                setTimeout(() => onChangeState("done"), 700);
              }}
              className="liquid-glass-subtle mt-2 inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-medium hover:opacity-100"
            >
              {lang === "hi" ? "स्क्रीन स्कैन करें" : "Scan Screen"}
            </button>
          </div>
        </div>

        {/* Live Conversation / Captions + Inline Image Generation + Floating Glass Command Input */}
        <div className="liquid-glass flex flex-1 flex-col justify-between rounded-3xl p-5">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold opacity-75">
                {lang === "hi" ? "लाइव संवाद और कैप्शन" : "Live Conversation & Captions"}
              </h3>
              <div className="flex flex-wrap items-center gap-1.5">
                {/* Caption Script Selector: Hinglish / English / Hindi (Item #18) */}
                <div className="inline-flex rounded-lg border border-white/15 bg-black/20 p-0.5 text-[9.5px] font-semibold">
                  {CAPTION_LANG_OPTIONS.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => onCaptionLangChange(opt.id)}
                      className={`rounded-md px-1.5 py-0.5 transition ${
                        captionLang === opt.id
                          ? "bg-cyan-500/35 text-cyan-100"
                          : "opacity-65 hover:opacity-100"
                      }`}
                    >
                      {opt.short}
                    </button>
                  ))}
                </div>
                {/* Quick Orbit / Companion Toggle (Item #17) */}
                <button
                  type="button"
                  onClick={() => onOverlayModeChange(overlayMode === "companion" ? "orbit" : "companion")}
                  className="rounded-md border border-violet-400/35 bg-violet-500/20 px-2 py-0.5 text-[10px] font-semibold text-violet-100 hover:bg-violet-500/30"
                  title="Switch floating overlay between AI Companion and Orbit"
                >
                  {overlayMode === "companion" ? "Companion" : "Orbit"}
                </button>
                <button
                  type="button"
                  onClick={() => onToggleCaptions()}
                  className={`rounded-md px-2 py-0.5 text-[10px] font-semibold transition ${
                    captionsEnabled ? "bg-emerald-500/20 text-emerald-300" : "opacity-60 hover:opacity-100"
                  }`}
                >
                  {captionsEnabled ? "CC ON" : "CC OFF"}
                </button>
              </div>
            </div>

            {captionsEnabled ? (
              <div className="space-y-2.5">
                {/* Inline Generated Image Preview inside Captions (Item #16) */}
                {captionImage && (
                  <div className="relative overflow-hidden rounded-2xl border border-cyan-400/30 bg-slate-950/55 p-2">
                    <div className="mb-1.5 flex items-center justify-between gap-2 text-[10px]">
                      <span className="inline-flex min-w-0 items-center gap-1 truncate font-medium text-cyan-200">
                        <ImageIcon className="h-3 w-3 shrink-0" />
                        <span className="truncate">{captionImage.prompt}</span>
                      </span>
                      <div className="flex shrink-0 items-center gap-1">
                        <a
                          href={captionImage.url}
                          download={`holi-caption-image-${Date.now()}.png`}
                          className="rounded bg-white/10 p-1 text-slate-200 hover:bg-white/20"
                          title="Download image"
                        >
                          <Download className="h-3 w-3" />
                        </a>
                        <button
                          type="button"
                          onClick={() => setCaptionImage(null)}
                          className="rounded bg-white/10 p-1 text-slate-200 hover:bg-rose-500/30"
                          title="Dismiss preview"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => setImgModalOpen(true)}
                      className="block w-full overflow-hidden rounded-xl"
                    >
                      <img
                        src={captionImage.url}
                        alt={captionImage.prompt}
                        className="max-h-44 w-full rounded-xl object-contain transition hover:scale-[1.01]"
                      />
                    </button>
                  </div>
                )}

                <div className="max-h-36 space-y-2 overflow-y-auto pr-1 text-xs">
                  {messages.length === 0 ? (
                    <p className="py-3 text-center opacity-55">{tl.emptyHint}</p>
                  ) : (
                    messages.map((m) => (
                      <div
                        key={m.id}
                        className={`rounded-xl px-2.5 py-1.5 leading-relaxed ${
                          m.role === "user"
                            ? "ml-6 bg-cyan-500/15"
                            : m.role === "action"
                              ? "flex items-center gap-1.5 bg-emerald-500/12 font-mono text-[11px]"
                              : "mr-6 bg-white/10"
                        }`}
                      >
                        {m.role === "action" &&
                          (m.ok === false ? (
                            <XCircle className="h-3.5 w-3.5 shrink-0 text-rose-400" />
                          ) : (
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                          ))}
                        <span>{m.role === "action" ? m.text : formatCaptionForLang(m.text, captionLang)}</span>
                      </div>
                    ))
                  )}
                  <div ref={endRef} />
                </div>

                {/* Quick Image Generation Bar inside Captions (Item #16) */}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleGenerateImage();
                  }}
                  className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-black/20 px-2 py-1"
                >
                  <ImageIcon className="h-3.5 w-3.5 shrink-0 text-cyan-300/80" />
                  <input
                    value={imgPrompt}
                    onChange={(e) => setImgPrompt(e.target.value)}
                    placeholder={
                      captionLang === "hi"
                        ? "कैप्शन में इमेज बनाएँ (प्रॉम्प्ट लिखें)..."
                        : captionLang === "hinglish"
                          ? "Caption mein image banayein (prompt likhein)..."
                          : "Generate image inside captions..."
                    }
                    className="h-7 flex-1 bg-transparent text-[11px] placeholder:opacity-50 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={imgBusy || !imgPrompt.trim()}
                    className="rounded-lg bg-cyan-500/25 px-2.5 py-1 text-[10px] font-semibold text-cyan-100 hover:bg-cyan-500/35 disabled:opacity-40"
                  >
                    {imgBusy ? "..." : lang === "hi" ? "बनाएँ" : "Gen"}
                  </button>
                </form>
              </div>
            ) : (
              <p className="py-4 text-center text-xs opacity-55">{tl.captionsHidden}</p>
            )}
          </div>

          <form
            onSubmit={handleSubmit}
            className="liquid-glass-subtle mt-4 flex items-center gap-2 rounded-2xl p-1.5"
          >
            <button
              type="button"
              onClick={handleToggleTalk}
              title={micActive ? tl.endCall : tl.startTalking}
              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition ${
                micActive ? "bg-teal-600 text-white shadow-md shadow-teal-600/30" : "hover:bg-white/10"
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

      {/* Fullscreen Lightbox for Generated Caption Image */}
      {imgModalOpen && captionImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4"
          onClick={() => setImgModalOpen(false)}
        >
          <div className="relative max-w-3xl space-y-2 rounded-2xl border border-white/15 bg-slate-950/95 p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between gap-4 text-xs text-slate-200">
              <span className="truncate font-medium">{captionImage.prompt}</span>
              <button
                type="button"
                onClick={() => setImgModalOpen(false)}
                className="rounded-lg border border-white/15 p-1 hover:bg-white/10"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <img src={captionImage.url} alt={captionImage.prompt} className="max-h-[75vh] w-full rounded-xl object-contain" />
          </div>
        </div>
      )}
    </div>
  );
}
