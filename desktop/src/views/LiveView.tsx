import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  Eye,
  EyeOff,
  Keyboard,
  KeyRound,
  Mic,
  MicOff,
  PhoneOff,
  Send,
  Sparkles,
  Volume2,
  XCircle,
  Zap,
} from "lucide-react";
import { api, liveWsUrl } from "../lib/api";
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
  compact?: boolean;
  onOpenSettings?: () => void;
  onConfigChanged?: () => void;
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
    const s = Math.max(-1, Math.min(1, samples[i]));
    pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  const bytes = new Uint8Array(pcm.buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i]);
  return btoa(binary);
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

export function LiveView({ lang, compact = true, onOpenSettings, onConfigChanged }: Props) {
  const [liveReady, setLiveReady] = useState(false);
  const [liveModel, setLiveModel] = useState("gemini-live-1");
  const [voice, setVoice] = useState("Fola");
  const [language, setLanguage] = useState(lang === "hi" ? "hi-IN" : "en-IN");
  const [backend, setBackend] = useState<"local_windows" | "dry_run_sandbox">("local_windows");
  const [shareScreen, setShareScreen] = useState(false);
  const [muted, setMuted] = useState(false);
  const [showKeyboard, setShowKeyboard] = useState(false);
  const [mode, setMode] = useState<"idle" | "gemini_live" | "quick_voice">("idle");
  const [orbState, setOrbState] = useState<"idle" | "listening" | "speaking" | "acting" | "connecting">("idle");
  const [audioLevel, setAudioLevel] = useState(0);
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
  const liveReadyRef = useRef(false);
  const endRef = useRef<HTMLDivElement | null>(null);

  mutedRef.current = muted;
  modeRef.current = mode;
  liveReadyRef.current = liveReady;

  const pushLine = (role: ChatLine["role"], text: string, extra?: { tool?: string; ok?: boolean }) => {
    setLines((prev) => [
      ...prev.slice(-40),
      {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role,
        text,
        tool: extra?.tool,
        ok: extra?.ok,
        ts: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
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
        ...prev.slice(-40),
        {
          id: key || `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
          role,
          text: delta,
          ts: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ];
    });
  };

  const loadLiveCfg = () => {
    api
      .liveConfig()
      .then((cfg) => {
        setLiveReady(cfg.gemini_live_ready);
        if (cfg.model) setLiveModel(cfg.model);
        if (cfg.default_voice) setVoice(cfg.default_voice);
        if (cfg.default_language) setLanguage(cfg.default_language);
        if (cfg.default_backend) setBackend(cfg.default_backend);
      })
      .catch(() => {});
  };

  useEffect(() => {
    loadLiveCfg();
    const unsub = (window as any).holiDesktop?.onToggleVoice?.(() => {
      if (modeRef.current === "idle") {
        if (liveReadyRef.current) startGeminiLive();
        else startQuickVoice();
      } else {
        stopAll();
      }
    });
    return () => {
      unsub?.();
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
    if (playCtxRef.current) nextPlayTimeRef.current = playCtxRef.current.currentTime;
  };

  const enqueuePcm24k = (b64: string) => {
    if (!playCtxRef.current) {
      playCtxRef.current = new AudioContext({ sampleRate: 24000 });
      nextPlayTimeRef.current = playCtxRef.current.currentTime;
    }
    const ctx = playCtxRef.current;
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    const floatData = pcm24kB64ToFloat32(b64);
    setAudioLevel(computeRms(floatData, 4.8));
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
      const u = new SpeechSynthesisUtterance(text);
      u.lang = language;
      u.rate = 1.05;
      setOrbState("speaking");
      u.onend = () => setOrbState(modeRef.current !== "idle" ? "listening" : "idle");
      window.speechSynthesis.speak(u);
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
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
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
            pushLine("holi", lang === "hi" ? `नमस्ते! मैं सुन रही हूँ — बोलिए।` : `Hi! I'm listening — go ahead.`);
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
          } else if (msg.type === "tool_result") {
            pushLine("action", `${msg.name}: ${msg.result?.message || msg.result?.error || "done"}`, {
              tool: msg.name,
              ok: Boolean(msg.result?.ok),
            });
            setOrbState("listening");
          } else if (msg.type === "error") {
            setErrorMsg(msg.message || "Live voice error");
            if (["missing_api_key", "create_failed", "ws_connect_failed", "reconnect_exhausted"].includes(msg.code)) {
              stopAll();
            }
          }
        } catch {}
      };

      ws.onerror = () => {
        setErrorMsg("Connection failed. Settings में जाकर 'Test API & Load Models' से API Key जाँचें।");
        stopAll();
      };

      ws.onclose = () => {
        if (modeRef.current === "gemini_live") {
          setMode("idle");
          setOrbState("idle");
          setAudioLevel(0);
        }
      };

      const audioCtx = new AudioContext();
      if (audioCtx.state === "suspended") await audioCtx.resume();
      micCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      procRef.current = processor;

      processor.onaudioprocess = (e) => {
        if (mutedRef.current || ws.readyState !== WebSocket.OPEN) return;
        const input = e.inputBuffer.getChannelData(0);
        if (activeSourcesRef.current.length === 0) {
          setAudioLevel(computeRms(input, 5.5));
        }
        ws.send(JSON.stringify({ type: "audio", data: downsampleToPcm16kB64(input, audioCtx.sampleRate) }));
      };
      source.connect(processor);
      processor.connect(audioCtx.destination);
    } catch (err: any) {
      setErrorMsg(`Mic/Live error: ${err?.message || err}. Windows Settings → Privacy → Microphone चेक करें।`);
      stopAll();
    }
  };

  const startQuickVoice = () => {
    setErrorMsg("");
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setErrorMsg(
        lang === "hi"
          ? "लाइव वॉइस के लिए ऊपर Settings आइकन दबाकर Gemini API Key सेव करें — फिर सीधा बोलकर पूरा PC कंट्रोल होगा।"
          : "Add a Gemini API Key in Settings for native hardware-grade Live Voice PC control."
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
    pushLine("holi", lang === "hi" ? "Quick Voice चालू — बोलिए!" : "Quick Voice ready — speak!");

    rec.onresult = async (ev: any) => {
      const spoken = String(ev.results[ev.results.length - 1][0].transcript || "").trim();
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
      if (ev.error === "network" || ev.error === "not-allowed") {
        setErrorMsg("Quick Voice में mic/network समस्या है — Settings में Gemini API Key जोड़कर असली Gemini Live चलाएँ।");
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
    if (mode !== "idle") stopAll();
    else if (liveReady) startGeminiLive();
    else startQuickVoice();
  };

  const sendText = async () => {
    const txt = textInput.trim();
    if (!txt) return;
    setTextInput("");
    pushLine("user", txt);
    if (mode === "gemini_live" && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "text", text: txt, mode: "immediate" }));
      return;
    }
    const res = await api.liveCommand({ text: txt, backend });
    if (res.matched && res.tool) {
      pushLine("action", `${res.tool}: ${res.result?.message || "done"}`, { tool: res.tool, ok: Boolean(res.result?.ok) });
    }
    pushLine("holi", res.reply);
    speakBrowser(res.reply);
  };

  const toggleScreen = () => {
    const next = !shareScreen;
    setShareScreen(next);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "toggle_screen", enabled: next }));
    }
  };

  const orbColor =
    orbState === "speaking"
      ? "from-pink-500 via-orange-400 to-cyan-400 shadow-[0_0_80px_rgba(236,72,153,0.65)]"
      : orbState === "listening"
      ? "from-cyan-400 via-violet-500 to-pink-500 shadow-[0_0_65px_rgba(6,182,212,0.55)]"
      : orbState === "acting"
      ? "from-orange-500 via-amber-400 to-emerald-400 shadow-[0_0_70px_rgba(255,122,24,0.65)]"
      : "from-orange-500 via-pink-500 to-cyan-500 shadow-[0_0_40px_rgba(139,92,246,0.3)]";

  const statusText =
    orbState === "connecting"
      ? lang === "hi"
        ? "कनेक्ट हो रही हूँ..."
        : "Connecting..."
      : orbState === "speaking"
      ? lang === "hi"
        ? "बोल रही हूँ"
        : "Speaking"
      : orbState === "acting"
      ? lang === "hi"
        ? "PC कंट्रोल..."
        : "Controlling PC"
      : orbState === "listening"
      ? muted
        ? lang === "hi"
          ? "म्यूट है"
          : "Muted"
        : lang === "hi"
        ? "सुन रही हूँ"
        : "Listening"
      : lang === "hi"
      ? "बोलने के लिए दबाएँ"
      : "Tap to Talk";

  return (
    <div className={`flex h-full flex-col justify-between gap-3 ${compact ? "" : "mx-auto max-w-2xl"}`}>
      {/* Compact API key prompt if missing */}
      {!liveReady && (
        <button
          onClick={() => {
            onConfigChanged?.();
            onOpenSettings?.();
          }}
          className="flex w-full items-center justify-between gap-2 rounded-2xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 text-left text-xs text-amber-100 transition hover:bg-amber-500/15"
        >
          <span className="flex items-center gap-2 font-medium">
            <KeyRound className="h-4 w-4 text-amber-300" />
            {lang === "hi" ? "लाइव वॉइस के लिए Gemini API Key सेट करें →" : "Add Gemini API Key for Live Voice →"}
          </span>
        </button>
      )}

      {/* Center Voice Orb + Mic Level Meter */}
      <div className="flex flex-col items-center justify-center pt-2">
        <button
          onClick={handleToggleTalk}
          style={{
            transform: mode !== "idle" ? `scale(${(1 + audioLevel * 0.22).toFixed(3)})` : undefined,
          }}
          className={`flex h-40 w-40 items-center justify-center rounded-full bg-gradient-to-tr transition-all duration-100 ${orbColor}`}
        >
          <div className="flex h-32 w-32 flex-col items-center justify-center rounded-full bg-[#0B0E17]/80 backdrop-blur-md">
            {orbState === "speaking" ? (
              <Volume2 className="h-10 w-10 text-pink-200" />
            ) : orbState === "acting" ? (
              <Zap className="h-10 w-10 text-orange-300" />
            ) : orbState === "listening" ? (
              <Mic className="h-10 w-10 text-cyan-200" />
            ) : (
              <Sparkles className="h-10 w-10 text-white" />
            )}
            <span className="mt-1.5 text-[11px] font-semibold text-slate-100">{statusText}</span>
          </div>
        </button>

        {/* Live Mic / Voice Level Bar */}
        <div className="mt-4 h-1.5 w-44 overflow-hidden rounded-full bg-slate-800/90">
          <div
            className="h-full rounded-full bg-gradient-to-r from-cyan-400 via-pink-500 to-orange-400 transition-all duration-75"
            style={{ width: `${mode !== "idle" ? Math.max(6, Math.round(audioLevel * 100)) : 0}%` }}
          />
        </div>

        <p className="mt-2 text-[11px] text-slate-400">
          {mode === "idle"
            ? lang === "hi"
              ? "Ctrl+Shift+Space कहीं से भी बोलने के लिए"
              : "Press Ctrl+Shift+Space anywhere to talk"
            : `${liveReady ? voice : "Quick Voice"} • ${backend === "local_windows" ? "Live PC" : "Sandbox"}`}
        </p>
      </div>

      {/* Compact Live Transcript + PC Actions */}
      <div className="glass-panel flex min-h-[150px] flex-1 flex-col rounded-2xl p-3">
        <div className="flex-1 space-y-2 overflow-y-auto pr-1">
          {lines.length === 0 ? (
            <div className="flex h-full items-center justify-center text-center text-[11px] text-slate-500">
              {lang === "hi"
                ? "ऑर्ब दबाकर बोलें: \"नया टैब खोलो\", \"लिंक कॉपी करो\", \"पेस्ट करो\", \"यूट्यूब पर गाना चलाओ\""
                : "Tap the orb & say: \"open a new tab\", \"copy link\", \"paste\", \"open notepad\""}
            </div>
          ) : (
            lines.slice(-12).map((line) => (
              <div
                key={line.id}
                className={`rounded-xl px-2.5 py-1.5 text-[11px] leading-relaxed ${
                  line.role === "user"
                    ? "ml-6 bg-cyan-500/15 text-cyan-100"
                    : line.role === "action"
                    ? "flex items-center gap-1.5 bg-emerald-500/10 font-mono text-[10px] text-emerald-200"
                    : "mr-6 bg-pink-500/12 text-slate-100"
                }`}
              >
                {line.role === "action" &&
                  (line.ok === false ? (
                    <XCircle className="h-3 w-3 shrink-0 text-rose-400" />
                  ) : (
                    <CheckCircle2 className="h-3 w-3 shrink-0 text-emerald-400" />
                  ))}
                <span>{line.text}</span>
              </div>
            ))
          )}
          <div ref={endRef} />
        </div>
      </div>

      {errorMsg && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-[11px] text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* Optional Collapsed Text Input */}
      {showKeyboard && (
        <div className="flex gap-1.5">
          <input
            autoFocus
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") sendText();
            }}
            placeholder={lang === "hi" ? "टाइप करके कमांड दें..." : "Type a command..."}
            className="flex-1 rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-white focus:border-pink-500 focus:outline-none"
          />
          <button onClick={sendText} className="holi-gradient-bg rounded-xl px-3 text-white">
            <Send className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Clean Minimal Bottom Voice Controls */}
      <div className="flex items-center justify-center gap-2 pb-1">
        {mode === "idle" ? (
          <button
            onClick={handleToggleTalk}
            className="holi-gradient-bg inline-flex flex-1 items-center justify-center gap-2 rounded-2xl px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-pink-500/20"
          >
            <Mic className="h-4 w-4" />
            {lang === "hi" ? "बोलना शुरू करें" : "Start Talking"}
          </button>
        ) : (
          <>
            <button
              onClick={() => setMuted((m) => !m)}
              title="Mute / Unmute"
              className={`rounded-xl border p-2.5 ${
                muted ? "border-amber-500/50 bg-amber-500/15 text-amber-200" : "border-slate-700 bg-slate-800/80 text-slate-200"
              }`}
            >
              {muted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
            <button
              onClick={toggleScreen}
              title="Toggle Screen Vision"
              className={`inline-flex items-center gap-1 rounded-xl border px-3 py-2.5 text-[11px] font-medium ${
                shareScreen ? "border-cyan-500/50 bg-cyan-500/15 text-cyan-200" : "border-slate-700 bg-slate-800/80 text-slate-300"
              }`}
            >
              {shareScreen ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              {shareScreen ? "Screen ON" : "Screen"}
            </button>
            <button
              onClick={stopAll}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-2xl bg-rose-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-rose-500"
            >
              <PhoneOff className="h-4 w-4" />
              {lang === "hi" ? "बंद करें" : "End"}
            </button>
          </>
        )}
        <button
          onClick={() => setShowKeyboard((k) => !k)}
          title="Type instead of speaking"
          className={`rounded-xl border p-2.5 transition ${
            showKeyboard
              ? "border-pink-500/50 bg-pink-500/15 text-pink-200"
              : "border-slate-700 bg-slate-800/70 text-slate-400 hover:text-slate-200"
          }`}
        >
          <Keyboard className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
