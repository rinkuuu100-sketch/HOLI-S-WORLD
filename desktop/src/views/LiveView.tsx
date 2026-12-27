import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  ClipboardCopy,
  Eye,
  EyeOff,
  KeyRound,
  Mic,
  MicOff,
  Monitor,
  PhoneOff,
  Send,
  Sparkles,
  Volume2,
  XCircle,
  Zap,
} from "lucide-react";
import { api, liveWsUrl } from "../lib/api";
import { Badge } from "../components/Badge";
import type { Lang } from "../lib/i18n";

interface ChatLine {
  id: string;
  role: "user" | "holi" | "action";
  text: string;
  tool?: string;
  ok?: boolean;
  ts: string;
}

interface Props {
  lang: Lang;
  onConfigChanged?: () => void;
}

// Convert Float32 microphone samples (any rate) -> 16 kHz Int16 PCM base64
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
      const idx = Math.min(input.length - 1, Math.floor(i * ratio));
      samples[i] = input[idx];
    }
  }
  const pcm = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  const bytes = new Uint8Array(pcm.buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

// Decode base64 Int16 24 kHz PCM chunk -> Float32Array<ArrayBuffer>
function pcm24kB64ToFloat32(b64: string): Float32Array<ArrayBuffer> {
  const binary = atob(b64);
  const len = binary.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) bytes[i] = binary.charCodeAt(i);
  const view = new DataView(bytes.buffer);
  const sampleCount = Math.floor(len / 2);
  const out = new Float32Array(new ArrayBuffer(sampleCount * 4));
  for (let i = 0; i < sampleCount; i++) {
    out[i] = view.getInt16(i * 2, true) / 32768;
  }
  return out;
}

const QUICK_ACTIONS = [
  { labelHi: "नया टैब", labelEn: "New Tab", tool: "new_tab", args: {} },
  { labelHi: "टैब बंद", labelEn: "Close Tab", tool: "close_tab", args: {} },
  { labelHi: "लिंक कॉपी", labelEn: "Copy Link", tool: "copy_current_url", args: {} },
  { labelHi: "कॉपी (Ctrl+C)", labelEn: "Copy", tool: "copy_selection", args: {} },
  { labelHi: "पेस्ट (Ctrl+V)", labelEn: "Paste", tool: "paste_text", args: {} },
  { labelHi: "नोटपैड खोलो", labelEn: "Notepad", tool: "open_app", args: { app_name: "notepad" } },
  { labelHi: "खुली विंडो", labelEn: "Windows", tool: "list_windows", args: {} },
  { labelHi: "डेस्कटॉप", labelEn: "Desktop", tool: "window_control", args: { action: "show_desktop" } },
  { labelHi: "नीचे स्क्रॉल", labelEn: "Scroll Down", tool: "scroll_screen", args: { direction: "down", amount: 5 } },
];

export function LiveView({ lang, onConfigChanged }: Props) {
  const [liveReady, setLiveReady] = useState(false);
  const [models, setModels] = useState<string[]>(["gemini-live-1", "gemini-live-duplex-1"]);
  const [liveModel, setLiveModel] = useState("gemini-live-1");
  const [voiceOptions, setVoiceOptions] = useState<Array<{ name: string; style: string }>>([
    { name: "Fola", style: "Default — Natural & Balanced" },
    { name: "Sulafat", style: "Warm" },
    { name: "Aoede", style: "Breezy" },
    { name: "Puck", style: "Upbeat" },
  ]);
  const [voice, setVoice] = useState("Fola");
  const [language, setLanguage] = useState(lang === "hi" ? "hi-IN" : "en-IN");
  const [backend, setBackend] = useState<"local_windows" | "dry_run_sandbox">("local_windows");
  const [shareScreen, setShareScreen] = useState(false);
  const [muted, setMuted] = useState(false);
  const [mode, setMode] = useState<"idle" | "gemini_live" | "quick_voice">("idle");
  const [orbState, setOrbState] = useState<"idle" | "listening" | "speaking" | "acting" | "connecting">("idle");
  const [audioLevel, setAudioLevel] = useState(0);
  const [toolCount, setToolCount] = useState(20);
  const [apiKeyDraft, setApiKeyDraft] = useState("");
  const [savingKey, setSavingKey] = useState(false);
  const [textInput, setTextInput] = useState("");
  const [lines, setLines] = useState<ChatLine[]>([]);
  const [errorMsg, setErrorMsg] = useState("");

  const wsRef = useRef<WebSocket | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const micCtxRef = useRef<AudioContext | null>(null);
  const procRef = useRef<ScriptProcessorNode | null>(null);
  const playCtxRef = useRef<AudioContext | null>(null);
  const nextPlayTimeRef = useRef<number>(0);
  const activeSourcesRef = useRef<AudioBufferSourceNode[]>([]);
  const recognitionRef = useRef<any>(null);
  const mutedRef = useRef(false);
  const modeRef = useRef<"idle" | "gemini_live" | "quick_voice">("idle");
  const endRef = useRef<HTMLDivElement | null>(null);

  mutedRef.current = muted;
  modeRef.current = mode;

  const pushLine = (role: ChatLine["role"], text: string, extra?: { tool?: string; ok?: boolean; id?: string }) => {
    setLines((prev) => [
      ...prev.slice(-80),
      {
        id: extra?.id || `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role,
        text,
        tool: extra?.tool,
        ok: extra?.ok,
        ts: new Date().toLocaleTimeString(),
      },
    ]);
  };

  const appendStreamingTranscript = (tid: string, role: "user" | "holi", delta: string) => {
    if (!delta) return;
    const key = tid ? `tr_${role}_${tid}` : "";
    setLines((prev) => {
      if (key) {
        const idx = prev.findIndex((l) => l.id === key);
        if (idx >= 0) {
          const updated = [...prev];
          updated[idx] = { ...updated[idx], text: updated[idx].text + delta };
          return updated;
        }
      }
      return [
        ...prev.slice(-80),
        {
          id: key || `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
          role,
          text: delta,
          ts: new Date().toLocaleTimeString(),
        },
      ];
    });
  };

  useEffect(() => {
    api
      .liveConfig()
      .then((cfg) => {
        setLiveReady(cfg.gemini_live_ready);
        if (cfg.models?.length) setModels(cfg.models);
        if (cfg.voice_options?.length) setVoiceOptions(cfg.voice_options);
        if (cfg.tool_count) setToolCount(cfg.tool_count);
        setVoice(cfg.default_voice || "Fola");
      })
      .catch(() => {});
    return () => {
      stopAll();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [lines]);

  const flushPlayback = () => {
    for (const src of activeSourcesRef.current) {
      try {
        src.stop();
      } catch {}
    }
    activeSourcesRef.current = [];
    if (playCtxRef.current) {
      nextPlayTimeRef.current = playCtxRef.current.currentTime;
    }
  };

  const computeRms = (samples: Float32Array, gain = 4.2): number => {
    let sum = 0;
    const step = Math.max(1, Math.floor(samples.length / 256));
    let count = 0;
    for (let i = 0; i < samples.length; i += step) {
      sum += samples[i] * samples[i];
      count++;
    }
    return count > 0 ? Math.min(1, Math.sqrt(sum / count) * gain) : 0;
  };

  const enqueuePcm24k = (b64: string) => {
    if (!playCtxRef.current) {
      playCtxRef.current = new AudioContext({ sampleRate: 24000 });
      nextPlayTimeRef.current = playCtxRef.current.currentTime;
    }
    const ctx = playCtxRef.current;
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    const floatData = pcm24kB64ToFloat32(b64);
    setAudioLevel(computeRms(floatData, 4.5));
    const buffer = ctx.createBuffer(1, floatData.length, 24000);
    buffer.copyToChannel(floatData, 0);
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(ctx.destination);
    const startAt = Math.max(ctx.currentTime + 0.02, nextPlayTimeRef.current);
    src.start(startAt);
    nextPlayTimeRef.current = startAt + buffer.duration;
    activeSourcesRef.current.push(src);
    src.onended = () => {
      activeSourcesRef.current = activeSourcesRef.current.filter((x) => x !== src);
      if (activeSourcesRef.current.length === 0 && modeRef.current === "gemini_live") {
        setOrbState("listening");
        setAudioLevel(0);
      }
    };
  };

  const speakBrowser = (text: string) => {
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = language;
      utter.rate = 1.04;
      setOrbState("speaking");
      utter.onend = () => setOrbState(modeRef.current !== "idle" ? "listening" : "idle");
      window.speechSynthesis.speak(utter);
    } catch {
      setOrbState(modeRef.current !== "idle" ? "listening" : "idle");
    }
  };

  const stopAll = () => {
    flushPlayback();
    try {
      window.speechSynthesis?.cancel();
    } catch {}
    if (wsRef.current) {
      try {
        wsRef.current.send(JSON.stringify({ type: "stop" }));
      } catch {}
      wsRef.current.close();
      wsRef.current = null;
    }
    if (procRef.current) {
      try {
        procRef.current.disconnect();
      } catch {}
      procRef.current = null;
    }
    if (micCtxRef.current) {
      try {
        micCtxRef.current.close();
      } catch {}
      micCtxRef.current = null;
    }
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((t) => t.stop());
      micStreamRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {}
      recognitionRef.current = null;
    }
    setMode("idle");
    setOrbState("idle");
    setAudioLevel(0);
  };

  const startGeminiLive = async () => {
    setErrorMsg("");
    setOrbState("connecting");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      });
      micStreamRef.current = stream;

      const ws = new WebSocket(liveWsUrl({ voice, language, backend, screen: shareScreen, model: liveModel }));
      wsRef.current = ws;

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "ready") {
            setMode("gemini_live");
            setOrbState("listening");
            pushLine(
              "holi",
              lang === "hi"
                ? `नमस्ते! मैं होली हूँ (${voice}) — बोलिए, मैं सुन रही हूँ और आपका PC कंट्रोल करने के लिए तैयार हूँ।`
                : `Hi! I'm Holi Live (${voice}) — speak naturally, I'm listening and ready to control your PC.`
            );
          } else if (msg.type === "audio") {
            setOrbState("speaking");
            enqueuePcm24k(msg.data);
          } else if (msg.type === "interrupted") {
            flushPlayback();
            setAudioLevel(0);
            setOrbState("listening");
          } else if (msg.type === "transcript" && msg.text) {
            appendStreamingTranscript(msg.transcript_id || "", msg.source === "user" ? "user" : "holi", msg.text);
          } else if (msg.type === "status" && msg.status === "reconnecting") {
            setOrbState("connecting");
          } else if (msg.type === "tool_start") {
            setOrbState("acting");
            pushLine("action", `Running ${msg.name}(${JSON.stringify(msg.args ?? {})})`, { tool: msg.name });
          } else if (msg.type === "tool_result") {
            const ok = Boolean(msg.result?.ok);
            const summary = msg.result?.message || msg.result?.error || "done";
            pushLine("action", `${msg.name}: ${summary}`, { tool: msg.name, ok });
            setOrbState("listening");
          } else if (msg.type === "error") {
            setErrorMsg(msg.message || "Gemini Live connection error");
            if (
              msg.code === "missing_api_key" ||
              msg.code === "create_failed" ||
              msg.code === "ws_connect_failed" ||
              msg.code === "reconnect_exhausted"
            ) {
              stopAll();
            }
          }
        } catch {}
      };

      ws.onerror = () => {
        setErrorMsg("Live WebSocket connection failed. Check your Gemini API key & internet.");
        stopAll();
      };

      ws.onclose = () => {
        if (modeRef.current === "gemini_live") {
          setMode("idle");
          setOrbState("idle");
          setAudioLevel(0);
        }
      };

      // Start streaming 16 kHz PCM from microphone
      const audioCtx = new AudioContext();
      micCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      procRef.current = processor;

      processor.onaudioprocess = (e) => {
        if (mutedRef.current || ws.readyState !== WebSocket.OPEN) return;
        const input = e.inputBuffer.getChannelData(0);
        if (activeSourcesRef.current.length === 0) {
          setAudioLevel(computeRms(input, 5.2));
        }
        const b64 = downsampleToPcm16kB64(input, audioCtx.sampleRate);
        ws.send(JSON.stringify({ type: "audio", data: b64 }));
      };
      source.connect(processor);
      processor.connect(audioCtx.destination);
    } catch (err: any) {
      setErrorMsg(String(err?.message || err));
      stopAll();
    }
  };

  const startQuickVoice = () => {
    setErrorMsg("");
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setErrorMsg(
        lang === "hi"
          ? "ब्राउज़र SpeechRecognition उपलब्ध नहीं है — नीचे टेक्स्ट बॉक्स में कमांड लिखें या Gemini API Key जोड़कर असली Gemini Live शुरू करें।"
          : "SpeechRecognition unavailable here — type commands below or add a Gemini API key for full Gemini Live voice."
      );
      return;
    }
    const rec = new SR();
    rec.lang = language;
    rec.continuous = true;
    rec.interimResults = false;
    recognitionRef.current = rec;
    setMode("quick_voice");
    setOrbState("listening");
    pushLine("holi", lang === "hi" ? "Quick Voice चालू है! बोलिए: नया टैब खोलो, टैब बंद करो, लिंक कॉपी करो, पेस्ट करो, नोटपैड खोलो..." : "Quick Voice ready! Try: new tab, close tab, copy link, paste, open notepad...");

    rec.onresult = async (ev: any) => {
      const idx = ev.results.length - 1;
      const spoken = String(ev.results[idx][0].transcript || "").trim();
      if (!spoken) return;
      pushLine("user", spoken);
      setOrbState("acting");
      try {
        const res = await api.liveCommand({ text: spoken, backend });
        if (res.matched && res.tool) {
          pushLine("action", `${res.tool}: ${res.result?.message || "done"}`, { tool: res.tool, ok: Boolean(res.result?.ok) });
        }
        pushLine("holi", res.reply);
        speakBrowser(res.reply);
      } catch (e: any) {
        setErrorMsg(String(e?.message || e));
        setOrbState("listening");
      }
    };
    rec.onerror = (ev: any) => {
      if (ev.error !== "no-speech") {
        setErrorMsg(`Voice error: ${ev.error}. Add a Gemini API Key for direct hardware-grade Gemini Live.`);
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

  const handleStart = () => {
    if (liveReady) {
      startGeminiLive();
    } else {
      startQuickVoice();
    }
  };

  const handleSaveKey = async () => {
    if (!apiKeyDraft.trim()) return;
    setSavingKey(true);
    setErrorMsg("");
    try {
      await api.updateSettings({
        providers: {
          cloud_provider: "gemini",
          cloud_model: "gemini-2.5-flash",
          cloud_api_key: apiKeyDraft.trim(),
        },
      });
      setApiKeyDraft("");
      setLiveReady(true);
      onConfigChanged?.();
      pushLine("holi", lang === "hi" ? "Gemini API Key सेव हो गई! अब 'बात शुरू करें' दबाकर असली Gemini Live वॉइस इस्तेमाल करें।" : "Gemini API key saved! Press Start Live Talk to connect to Gemini Live 1.");
    } catch (err: any) {
      setErrorMsg(String(err?.message || err));
    } finally {
      setSavingKey(false);
    }
  };

  const sendTextCommand = async () => {
    const txt = textInput.trim();
    if (!txt) return;
    setTextInput("");
    pushLine("user", txt);

    if (mode === "gemini_live" && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "text", text: txt, mode: "immediate" }));
      return;
    }

    setOrbState("acting");
    try {
      const res = await api.liveCommand({ text: txt, backend });
      if (res.matched && res.tool) {
        pushLine("action", `${res.tool}: ${res.result?.message || "done"}`, { tool: res.tool, ok: Boolean(res.result?.ok) });
      }
      pushLine("holi", res.reply);
      speakBrowser(res.reply);
    } catch (err: any) {
      setErrorMsg(String(err?.message || err));
      setOrbState("idle");
    }
  };

  const runQuickTool = async (tool: string, args: Record<string, any>) => {
    setOrbState("acting");
    try {
      const res = await api.liveTool({ name: tool, args, backend });
      pushLine("action", `${tool}: ${res?.message || res?.error || "done"}`, { tool, ok: Boolean(res?.ok) });
      setOrbState(mode !== "idle" ? "listening" : "idle");
    } catch (err: any) {
      setErrorMsg(String(err?.message || err));
      setOrbState("idle");
    }
  };

  const toggleScreenShare = () => {
    const next = !shareScreen;
    setShareScreen(next);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "toggle_screen", enabled: next }));
    }
  };

  const orbClasses =
    orbState === "speaking"
      ? "scale-110 shadow-[0_0_90px_rgba(236,72,153,0.7)] from-pink-500 via-orange-400 to-cyan-400"
      : orbState === "listening"
      ? "scale-105 shadow-[0_0_70px_rgba(6,182,212,0.6)] from-cyan-400 via-violet-500 to-pink-500 animate-pulse"
      : orbState === "acting"
      ? "scale-105 shadow-[0_0_75px_rgba(255,122,24,0.7)] from-orange-500 via-amber-400 to-emerald-400"
      : orbState === "connecting"
      ? "scale-100 opacity-85 animate-pulse from-violet-500 via-pink-500 to-cyan-500"
      : "scale-100 shadow-[0_0_40px_rgba(139,92,246,0.3)] from-orange-500 via-pink-500 to-cyan-500";

  return (
    <div className="space-y-5">
      {/* Inline Gemini API Key Banner (if not set) */}
      {!liveReady && (
        <div className="glass-panel flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-cyan-500/35 bg-cyan-500/5 p-4">
          <div className="min-w-[260px] flex-1">
            <div className="flex items-center gap-2 text-sm font-semibold text-cyan-200">
              <KeyRound className="h-4 w-4" />
              {lang === "hi"
                ? "असली Gemini Live 1 (लाइव बातचीत + स्क्रीन देखकर PC कंट्रोल) के लिए Free Gemini API Key जोड़ें"
                : "Add a Free Gemini API Key for Full Gemini Live 1 Voice + Screen Vision"}
            </div>
            <p className="mt-1 text-xs text-slate-400">
              {lang === "hi"
                ? "AI Studio से फ्री key लेकर यहाँ सेव करें। बिना key के भी Quick Voice और नीचे के बटन तुरंत काम करते हैं।"
                : "Stored locally only in %APPDATA%\\Holi\\config.json. Quick Voice & action buttons work even without a key."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="password"
              value={apiKeyDraft}
              onChange={(e) => setApiKeyDraft(e.target.value)}
              placeholder="AIza... Gemini API Key"
              className="w-60 rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            />
            <button
              onClick={handleSaveKey}
              disabled={savingKey || !apiKeyDraft.trim()}
              className="holi-gradient-bg rounded-xl px-4 py-2 text-xs font-semibold text-white disabled:opacity-40"
            >
              {savingKey ? "..." : "Save Key"}
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* Left: Gemini-Live Style Voice Orb + Controls */}
        <div className="glass-panel flex flex-col items-center justify-between rounded-3xl p-6 xl:col-span-6">
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Badge tone={liveReady ? "emerald" : "amber"}>
                {liveReady ? "Gemini Live 1 Ready" : "Quick Voice Mode"}
              </Badge>
              <Badge tone={backend === "local_windows" ? "saffron" : "cyan"}>
                {backend === "local_windows" ? "Live PC Control" : "Safe Sandbox"}
              </Badge>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <select
                value={liveModel}
                onChange={(e) => setLiveModel(e.target.value)}
                disabled={mode !== "idle"}
                className="rounded-lg border border-slate-700 bg-[#0F131F] px-2 py-1 text-slate-200"
              >
                {models.map((m) => (
                  <option key={m} value={m}>
                    {m === "gemini-live-1" ? "Live 1 (Hindi+70)" : "Duplex 1 (Beta)"}
                  </option>
                ))}
              </select>
              <select
                value={voice}
                onChange={(e) => setVoice(e.target.value)}
                disabled={mode !== "idle"}
                className="rounded-lg border border-slate-700 bg-[#0F131F] px-2 py-1 text-slate-200"
              >
                {voiceOptions.map((v) => (
                  <option key={v.name} value={v.name}>
                    {v.name} — {v.style}
                  </option>
                ))}
              </select>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                disabled={mode !== "idle"}
                className="rounded-lg border border-slate-700 bg-[#0F131F] px-2 py-1 text-slate-200"
              >
                <option value="hi-IN">हिन्दी / Hinglish</option>
                <option value="en-IN">English (India)</option>
                <option value="en-US">English (US)</option>
              </select>
              <select
                value={backend}
                onChange={(e) => {
                  const b = e.target.value as "local_windows" | "dry_run_sandbox";
                  setBackend(b);
                  if (wsRef.current?.readyState === WebSocket.OPEN) {
                    wsRef.current.send(JSON.stringify({ type: "set_backend", backend: b }));
                  }
                }}
                className="rounded-lg border border-slate-700 bg-[#0F131F] px-2 py-1 text-slate-200"
              >
                <option value="local_windows">Live Windows PC</option>
                <option value="dry_run_sandbox">Safe Sandbox</option>
              </select>
            </div>
          </div>

          {/* Audio-Reactive Optical Voice Orb */}
          <div className="my-8 flex flex-col items-center">
            <button
              onClick={mode === "idle" ? handleStart : stopAll}
              style={{
                transform: mode !== "idle" ? `scale(${(1 + audioLevel * 0.22).toFixed(3)})` : undefined,
              }}
              className={`relative flex h-44 w-44 items-center justify-center rounded-full bg-gradient-to-tr transition-all duration-100 ${orbClasses}`}
            >
              <div className="flex h-36 w-36 flex-col items-center justify-center rounded-full bg-[#0C0F18]/75 backdrop-blur-md">
                {orbState === "speaking" ? (
                  <Volume2 className="h-12 w-12 text-pink-200" />
                ) : orbState === "acting" ? (
                  <Zap className="h-12 w-12 text-orange-300" />
                ) : orbState === "listening" ? (
                  <Mic className="h-12 w-12 text-cyan-200" />
                ) : (
                  <Sparkles className="h-12 w-12 text-white" />
                )}
                <span className="mt-2 text-xs font-bold uppercase tracking-widest text-slate-100">
                  {orbState === "idle"
                    ? lang === "hi"
                      ? "शुरू करें"
                      : "Start"
                    : orbState === "connecting"
                    ? "Connecting..."
                    : orbState === "speaking"
                    ? lang === "hi"
                      ? "बोल रही हूँ"
                      : "Speaking"
                    : orbState === "acting"
                    ? lang === "hi"
                      ? "PC कंट्रोल..."
                      : "Controlling PC"
                    : lang === "hi"
                    ? "सुन रही हूँ"
                    : "Listening"}
                </span>
              </div>
            </button>
            <p className="mt-4 max-w-sm text-center text-xs text-slate-300">
              {mode === "idle"
                ? lang === "hi"
                  ? "ऑर्ब दबाएँ और सीधे बात करें — 'नया टैब खोलो', 'लिंक कॉपी करो', 'पेस्ट करो', 'नोटपैड खोलो', 'यूट्यूब पर गाना चलाओ'"
                  : "Tap the orb and talk naturally — 'open a new tab', 'copy link', 'paste', 'open notepad', 'search YouTube'"
                : lang === "hi"
                ? "बीच में कभी भी बोलकर रोक सकते हैं (Barge-in) • रोकने के लिए Alt+Shift+Q"
                : "Speak anytime to interrupt (Barge-in) • Emergency stop: Alt+Shift+Q"}
            </p>
          </div>

          {/* Primary Call Controls */}
          <div className="flex flex-wrap items-center justify-center gap-3">
            {mode === "idle" ? (
              <button
                onClick={handleStart}
                className="holi-gradient-bg inline-flex items-center gap-2 rounded-2xl px-6 py-3 text-sm font-bold text-white shadow-xl shadow-pink-500/25 transition hover:opacity-95"
              >
                <Mic className="h-4 w-4" />
                {liveReady
                  ? lang === "hi"
                    ? "Gemini Live बात शुरू करें"
                    : "Start Gemini Live Talk"
                  : lang === "hi"
                  ? "Quick Voice शुरू करें"
                  : "Start Quick Voice"}
              </button>
            ) : (
              <>
                <button
                  onClick={() => setMuted((m) => !m)}
                  className={`inline-flex items-center gap-2 rounded-2xl border px-4 py-2.5 text-xs font-semibold ${
                    muted
                      ? "border-amber-500/50 bg-amber-500/15 text-amber-200"
                      : "border-slate-700 bg-slate-800 text-slate-100"
                  }`}
                >
                  {muted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  {muted ? "Unmute" : "Mute"}
                </button>
                <button
                  onClick={toggleScreenShare}
                  className={`inline-flex items-center gap-2 rounded-2xl border px-4 py-2.5 text-xs font-semibold ${
                    shareScreen
                      ? "border-cyan-500/50 bg-cyan-500/15 text-cyan-200"
                      : "border-slate-700 bg-slate-800 text-slate-300"
                  }`}
                >
                  {shareScreen ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                  {shareScreen ? "Screen Vision: ON" : "Screen Vision: OFF"}
                </button>
                <button
                  onClick={stopAll}
                  className="inline-flex items-center gap-2 rounded-2xl bg-rose-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-rose-500"
                >
                  <PhoneOff className="h-4 w-4" />
                  End Talk
                </button>
              </>
            )}
          </div>

          {errorMsg && (
            <div className="mt-4 w-full rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}

          {/* One-Click Quick PC Control Bar */}
          <div className="mt-5 w-full border-t border-slate-800 pt-4">
            <div className="mb-2 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <Monitor className="h-3.5 w-3.5 text-pink-400" />
              {lang === "hi" ? "तुरंत PC कंट्रोल बटन" : "Instant PC Actions"}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {QUICK_ACTIONS.map((qa) => (
                <button
                  key={qa.tool + qa.labelEn}
                  onClick={() => runQuickTool(qa.tool, qa.args)}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-700/80 bg-[#0F131F] px-3 py-1.5 text-[11px] font-medium text-slate-200 transition hover:border-pink-500/50 hover:text-white"
                >
                  {qa.tool === "copy_current_url" ? <ClipboardCopy className="h-3 w-3 text-cyan-300" /> : null}
                  {lang === "hi" ? qa.labelHi : qa.labelEn}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Right: Live Transcript + Real-Time PC Action Log */}
        <div className="glass-panel flex h-[580px] flex-col rounded-3xl p-5 xl:col-span-6">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">
              {lang === "hi" ? "लाइव बातचीत और PC एक्शन लॉग" : "Live Transcript & PC Action Log"}
            </h3>
            <span className="text-[11px] text-slate-500">{toolCount} PC Tools Connected</span>
          </div>

          <div className="flex-1 space-y-2.5 overflow-y-auto pr-1">
            {lines.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center text-xs text-slate-500">
                <Sparkles className="mb-2 h-6 w-6 text-pink-400/60" />
                {lang === "hi"
                  ? "यहाँ आपकी आवाज़, होली के लाइव जवाब और PC पर किए गए हर क्लिक/टैब/कॉपी-पेस्ट एक्शन दिखेंगे।"
                  : "Your voice, Holi's live spoken answers, and every real PC click/tab/copy-paste action appear here."}
              </div>
            ) : (
              lines.map((line) => (
                <div
                  key={line.id}
                  className={`rounded-2xl border px-3.5 py-2.5 text-xs ${
                    line.role === "user"
                      ? "ml-8 border-cyan-500/30 bg-cyan-500/10 text-cyan-100"
                      : line.role === "action"
                      ? "border-emerald-500/30 bg-emerald-500/10 font-mono text-[11px] text-emerald-200"
                      : "mr-8 border-pink-500/30 bg-pink-500/10 text-slate-100"
                  }`}
                >
                  <div className="mb-0.5 flex items-center justify-between text-[10px] opacity-70">
                    <span className="flex items-center gap-1 font-semibold uppercase">
                      {line.role === "action" &&
                        (line.ok === false ? (
                          <XCircle className="h-3 w-3 text-rose-400" />
                        ) : (
                          <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                        ))}
                      {line.role === "user" ? "You" : line.role === "action" ? `PC Action • ${line.tool}` : "Holi Live"}
                    </span>
                    <span>{line.ts}</span>
                  </div>
                  <div className="whitespace-pre-wrap">{line.text}</div>
                </div>
              ))
            )}
            <div ref={endRef} />
          </div>

          {/* Direct Text Input (works in both Gemini Live & Quick Voice) */}
          <div className="mt-3 flex gap-2 border-t border-slate-800 pt-3">
            <input
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") sendTextCommand();
              }}
              placeholder={
                lang === "hi"
                  ? "लिखकर भी कमांड दें... जैसे: 'नया टैब खोलो', 'टाइप करो नमस्ते', 'यूट्यूब पर अरिजीत सिंह चलाओ'"
                  : "Or type a live command... e.g. 'open new tab', 'copy link', 'type hello', 'search YouTube lo-fi'"
              }
              className="flex-1 rounded-xl border border-slate-700 bg-[#0B0E17] px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:border-pink-500 focus:outline-none"
            />
            <button
              onClick={sendTextCommand}
              className="holi-gradient-bg inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold text-white"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
