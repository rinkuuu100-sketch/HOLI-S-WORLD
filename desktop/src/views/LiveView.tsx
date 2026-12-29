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
  ShieldCheck,
  Sparkles,
  Subtitles,
  Volume2,
  XCircle,
  Zap,
} from "lucide-react";
import { api, liveWsUrl } from "../lib/api";
import { copy, type Lang } from "../lib/i18n";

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
    const s = Math.max(-1, Math.min(1, samples[i]));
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

export function LiveView({ lang, compact = true, onOpenSettings, onConfigChanged }: Props) {
  const t = copy[lang].live;

  const [liveReady, setLiveReady] = useState(false);
  const [liveModel, setLiveModel] = useState("gemini-live-1");
  const [voice, setVoice] = useState("Fola");
  // Strictly decoupled from UI `lang`: "auto" enables all languages automatically!
  const [aiLanguage, setAiLanguage] = useState("auto");
  const [backend, setBackend] = useState<"local_windows" | "dry_run_sandbox">("local_windows");
  const [shareScreen, setShareScreen] = useState(false);
  const [captionsEnabled, setCaptionsEnabled] = useState(true);
  const [speakerVerifyEnabled, setSpeakerVerifyEnabled] = useState(false);
  const [wakeWordEnabled, setWakeWordEnabled] = useState(false);
  const [speakerBadge, setSpeakerBadge] = useState<string>("");
  const [ttfaMs, setTtfaMs] = useState<number | null>(null);
  const [muted, setMuted] = useState(false);
  const [showKeyboard, setShowKeyboard] = useState(false);
  const [mode, setMode] = useState<"idle" | "gemini_live" | "quick_voice">("idle");
  const [orbState, setOrbState] = useState<"idle" | "listening" | "speaking" | "acting" | "connecting">("idle");
  const [connectStep, setConnectStep] = useState("");
  const [connectElapsed, setConnectElapsed] = useState(0);
  const [diagnosing, setDiagnosing] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);
  const [textInput, setTextInput] = useState("");
  const [lines, setLines] = useState<ChatLine[]>([]);
  const [errorMsg, setErrorMsg] = useState("");

  const wsRef = useRef<WebSocket | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const micCtxRef = useRef<AudioContext | null>(null);
  const workletRef = useRef<AudioWorkletNode | null>(null);
  const procRef = useRef<ScriptProcessorNode | null>(null);
  const playCtxRef = useRef<AudioContext | null>(null);
  const nextPlayTimeRef = useRef<number>(0);
  const activeSourcesRef = useRef<AudioBufferSourceNode[]>([]);
  const recognitionRef = useRef<any>(null);
  const connectTimerRef = useRef<number | null>(null);
  const connectTickRef = useRef<number | null>(null);
  const mutedRef = useRef(false);
  const modeRef = useRef<"idle" | "gemini_live" | "quick_voice">("idle");
  const orbStateRef = useRef<"idle" | "listening" | "speaking" | "acting" | "connecting">("idle");
  const liveReadyRef = useRef(false);
  const endRef = useRef<HTMLDivElement | null>(null);

  mutedRef.current = muted;
  modeRef.current = mode;
  orbStateRef.current = orbState;
  liveReadyRef.current = liveReady;

  // Broadcast live hologram overlay state + audio level to transparent floating window
  useEffect(() => {
    const labelMap: Record<string, string> = {
      idle: "Holi • Ready",
      connecting: t.connecting,
      listening: muted ? t.muted : t.listening,
      speaking: t.speaking,
      acting: t.acting,
    };
    (window as any).holiDesktop?.sendOverlayState?.({
      state: orbState,
      level: audioLevel,
      label: labelMap[orbState] || "Holi",
    });
  }, [orbState, audioLevel, muted, t]);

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
        if (cfg.default_language) setAiLanguage(cfg.default_language);
        if (cfg.default_backend) setBackend(cfg.default_backend);
        if (typeof cfg.live_captions_enabled === "boolean") setCaptionsEnabled(cfg.live_captions_enabled);
        if (typeof cfg.speaker_verification_enabled === "boolean") setSpeakerVerifyEnabled(cfg.speaker_verification_enabled);
        if (typeof cfg.wake_word_enabled === "boolean") setWakeWordEnabled(cfg.wake_word_enabled);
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
    if (captionsEnabled) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [lines, captionsEnabled]);

  // Pre-warm playback AudioContext inside user gesture to eliminate TTS start lag!
  const ensurePlaybackCtx = () => {
    if (!playCtxRef.current || playCtxRef.current.state === "closed") {
      playCtxRef.current = new AudioContext({ sampleRate: 24000, latencyHint: "interactive" });
      nextPlayTimeRef.current = playCtxRef.current.currentTime;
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
    if (playCtxRef.current) nextPlayTimeRef.current = playCtxRef.current.currentTime;
  };

  const enqueuePcm24k = (b64: string) => {
    const ctx = ensurePlaybackCtx();
    const floatData = pcm24kB64ToFloat32(b64);
    setAudioLevel(computeRms(floatData, 4.8));
    const buffer = ctx.createBuffer(1, floatData.length, 24000);
    buffer.copyToChannel(floatData, 0);
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(ctx.destination);
    // Tight 5ms lead-in for near-instant playback sync alongside live text captions
    const now = ctx.currentTime;
    if (nextPlayTimeRef.current < now || nextPlayTimeRef.current - now > 1.2) {
      nextPlayTimeRef.current = now + 0.005;
    }
    src.start(nextPlayTimeRef.current);
    nextPlayTimeRef.current += buffer.duration;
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
      if (aiLanguage && aiLanguage !== "auto") u.lang = aiLanguage;
      u.rate = 1.06;
      setOrbState("speaking");
      u.onend = () => setOrbState(modeRef.current !== "idle" ? "listening" : "idle");
      window.speechSynthesis.speak(u);
    } catch {
      setOrbState(modeRef.current !== "idle" ? "listening" : "idle");
    }
  };

  const withTimeout = <T,>(promise: Promise<T>, ms: number, label: string): Promise<T> =>
    new Promise<T>((resolve, reject) => {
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

  const clearConnectTimer = () => {
    if (connectTimerRef.current !== null) {
      window.clearTimeout(connectTimerRef.current);
      connectTimerRef.current = null;
    }
    if (connectTickRef.current !== null) {
      window.clearInterval(connectTickRef.current);
      connectTickRef.current = null;
    }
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

  const stopAll = () => {
    clearConnectTimer();
    flushPlayback();
    try {
      window.speechSynthesis?.cancel();
    } catch {}
    if (wsRef.current) {
      const oldWs = wsRef.current;
      wsRef.current = null;
      oldWs.onclose = null;
      oldWs.onerror = null;
      oldWs.onmessage = null;
      try {
        if (oldWs.readyState === WebSocket.OPEN) {
          oldWs.send(JSON.stringify({ type: "stop" }));
        }
      } catch {}
      try {
        oldWs.close();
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
    setMode("idle");
    setOrbState("idle");
    setConnectStep("");
    setConnectElapsed(0);
    setAudioLevel(0);
    setSpeakerBadge("");
  };

  const startGeminiLive = async () => {
    if (orbStateRef.current === "connecting" || modeRef.current !== "idle") {
      stopAll();
      return;
    }
    setErrorMsg("");
    setTtfaMs(null);
    setConnectElapsed(0);
    setOrbState("connecting");
    setConnectStep(lang === "hi" ? "माइक शुरू हो रहा है..." : "Requesting mic...");
    ensurePlaybackCtx(); // Pre-warm audio output immediately inside click gesture

    const startedAt = Date.now();
    clearConnectTimer();
    connectTickRef.current = window.setInterval(() => {
      setConnectElapsed(Math.floor((Date.now() - startedAt) / 1000));
    }, 1000);

    let gotReady = false;
    let sawServerError = false;

    try {
      const stream = await withTimeout(
        navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
            channelCount: 1,
          },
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
          backend,
          screen: shareScreen,
          model: liveModel,
          speakerVerify: speakerVerifyEnabled,
          wakeWord: wakeWordEnabled,
        })
      );
      wsRef.current = ws;

      // Backend REST timeout is 10s (max 18s with fallback); 25s UI guard ensures backend error always arrives first
      connectTimerRef.current = window.setTimeout(() => {
        if (!gotReady) {
          setErrorMsg(
            lang === "hi"
              ? "कनेक्ट टाइमआउट (25s)। नीचे 'Diagnose' दबाकर सटीक कारण देखें।"
              : "Connection timed out after 25s. Click 'Diagnose' below to see the exact error."
          );
          stopAll();
        }
      }, 25000);

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "status" && msg.status === "creating_session") {
            setConnectStep(lang === "hi" ? "Gemini सेशन बन रहा है..." : "Creating Gemini session...");
          } else if (msg.type === "session_starting") {
            setConnectStep(
              msg.message || (lang === "hi" ? "लाइव ऑडियो स्ट्रीम खुल रही है..." : "Opening live audio stream...")
            );
          } else if (msg.type === "ready") {
            gotReady = true;
            clearConnectTimer();
            setConnectStep("");
            setMode("gemini_live");
            setOrbState("listening");
            if (wakeWordEnabled) setSpeakerBadge(t.wakeWaiting);
          } else if (msg.type === "audio") {
            setOrbState("speaking");
            enqueuePcm24k(msg.data);
          } else if (msg.type === "ttfa" && typeof msg.ms === "number") {
            setTtfaMs(msg.ms);
          } else if (msg.type === "interrupted") {
            flushPlayback();
            setAudioLevel(0);
            setOrbState("listening");
          } else if (msg.type === "transcript" && msg.text) {
            appendStreamingTranscript(msg.transcript_id || "", msg.source === "user" ? "user" : "holi", msg.text);
          } else if (msg.type === "wake_detected") {
            setSpeakerBadge(`Wake: ${msg.word} (${Math.round((msg.score || 0) * 100)}%)`);
          } else if (msg.type === "speaker_verify") {
            setSpeakerBadge(
              msg.verified
                ? `${t.ownerLocked} (${Math.round((msg.score || 0) * 100)}%)`
                : `${t.otherVoiceIgnored} (${Math.round((msg.score || 0) * 100)}%)`
            );
          } else if (msg.type === "status" && msg.status === "reconnecting") {
            setOrbState("connecting");
            setConnectStep("Reconnecting...");
          } else if (msg.type === "tool_start") {
            setOrbState("acting");
          } else if (msg.type === "tool_result") {
            pushLine("action", `${msg.name}: ${msg.result?.message || msg.result?.error || "done"}`, {
              tool: msg.name,
              ok: Boolean(msg.result?.ok),
            });
            setOrbState("listening");
          } else if (msg.type === "error") {
            sawServerError = true;
            clearConnectTimer();
            setErrorMsg(msg.message || "Live voice error");
            stopAll();
          }
        } catch {}
      };

      ws.onerror = async () => {
        if (sawServerError) return;
        clearConnectTimer();
        try {
          await api.status();
          setErrorMsg("Live WebSocket error. Open Settings → Test API & Load Models.");
        } catch {
          setErrorMsg("Local Holi backend (127.0.0.1:8765) is not responding. Restart Holi.");
        }
        stopAll();
      };

      ws.onclose = (ev) => {
        clearConnectTimer();
        if (!gotReady && !sawServerError && orbStateRef.current === "connecting") {
          setErrorMsg(
            `Live connection closed before ready (code ${ev.code}${ev.reason ? `: ${ev.reason}` : ""}). Check Settings → Test API & Load Models.`
          );
          stopAll();
          return;
        }
        if (modeRef.current === "gemini_live" || orbStateRef.current === "connecting") {
          stopAll();
        }
      };

      // Low-latency AudioWorklet (~32ms PCM chunks), with strict timeout so file:// Electron can never hang
      const audioCtx = new AudioContext({ latencyHint: "interactive" });
      if (audioCtx.state === "suspended") {
        await withTimeout(audioCtx.resume(), 1500, "AudioContext resume").catch(() => {});
      }
      micCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);

      try {
        await withTimeout(audioCtx.audioWorklet.addModule("./pcm-worklet.js"), 1500, "AudioWorklet load");
        if (wsRef.current !== ws) return; // cancelled while loading
        const worklet = new AudioWorkletNode(audioCtx, "holi-pcm-capture");
        workletRef.current = worklet;
        worklet.port.onmessage = (ev) => {
          if (mutedRef.current || ws.readyState !== WebSocket.OPEN) return;
          const { pcm, rms } = ev.data as { pcm: ArrayBuffer; rms: number };
          if (activeSourcesRef.current.length === 0) setAudioLevel(rms);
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
          if (activeSourcesRef.current.length === 0) setAudioLevel(computeRms(input, 5.5));
          ws.send(JSON.stringify({ type: "audio", data: downsampleToPcm16kB64(input, audioCtx.sampleRate) }));
        };
        source.connect(processor);
        processor.connect(audioCtx.destination);
      }
    } catch (err: any) {
      clearConnectTimer();
      setErrorMsg(`Mic/Connect error: ${err?.message || err}`);
      stopAll();
    }
  };

  const startQuickVoice = () => {
    setErrorMsg("");
    ensurePlaybackCtx();
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setErrorMsg(t.addKeyBanner);
      return;
    }
    const rec = new SR();
    rec.lang = aiLanguage === "auto" ? "en-IN" : aiLanguage;
    rec.continuous = true;
    rec.interimResults = false;
    recognitionRef.current = rec;
    setMode("quick_voice");
    setOrbState("listening");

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
    if (mode !== "idle" || orbState === "connecting") stopAll();
    else if (liveReady) startGeminiLive();
    else startQuickVoice();
  };

  const toggleCaptions = async () => {
    const next = !captionsEnabled;
    setCaptionsEnabled(next);
    await api.updateSettings({ live_captions_enabled: next }).catch(() => {});
  };

  const toggleScreen = () => {
    const next = !shareScreen;
    setShareScreen(next);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "toggle_screen", enabled: next }));
    }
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
      ? t.connecting
      : orbState === "speaking"
      ? t.speaking
      : orbState === "acting"
      ? t.acting
      : orbState === "listening"
      ? muted
        ? t.muted
        : t.listening
      : t.tapToTalk;

  return (
    <div className={`flex h-full flex-col justify-between gap-3 ${compact ? "" : "mx-auto max-w-2xl"}`}>
      {!liveReady && (
        <button
          onClick={() => {
            onConfigChanged?.();
            onOpenSettings?.();
          }}
          className="flex w-full items-center justify-between gap-2 rounded-2xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2 text-left text-xs text-amber-100 transition hover:bg-amber-500/15"
        >
          <span className="flex items-center gap-2 font-medium">
            <KeyRound className="h-4 w-4 text-amber-300" />
            {t.addKeyBanner}
          </span>
        </button>
      )}

      {/* Center Audio-Reactive Voice Orb */}
      <div className="flex flex-col items-center justify-center pt-1">
        <button
          onClick={handleToggleTalk}
          style={{
            transform: mode !== "idle" ? `scale(${(1 + audioLevel * 0.2).toFixed(3)})` : undefined,
          }}
          className={`flex h-36 w-36 items-center justify-center rounded-full bg-gradient-to-tr transition-all duration-75 ${orbColor}`}
        >
          <div className="flex h-28 w-28 flex-col items-center justify-center rounded-full bg-[#0B0E17]/82 backdrop-blur-md">
            {orbState === "speaking" ? (
              <Volume2 className="h-9 w-9 text-pink-200" />
            ) : orbState === "acting" ? (
              <Zap className="h-9 w-9 text-orange-300" />
            ) : orbState === "listening" ? (
              <Mic className="h-9 w-9 text-cyan-200" />
            ) : (
              <Sparkles className="h-9 w-9 text-white" />
            )}
            <span className="mt-1 text-[11px] font-semibold text-slate-100">{statusText}</span>
          </div>
        </button>

        {/* Live Mic / Voice Level Bar */}
        <div className="mt-3 h-1.5 w-40 overflow-hidden rounded-full bg-slate-800/90">
          <div
            className="h-full rounded-full bg-gradient-to-r from-cyan-400 via-pink-500 to-orange-400 transition-all duration-75"
            style={{ width: `${mode !== "idle" ? Math.max(5, Math.round(audioLevel * 100)) : 0}%` }}
          />
        </div>

        <div className="mt-1.5 flex flex-wrap items-center justify-center gap-2 text-[10px] text-slate-400">
          <span>
            {orbState === "connecting" && connectStep
              ? `${connectStep} (${connectElapsed}s)`
              : mode === "idle"
              ? t.hotkeyHint
              : `${liveReady ? voice : "Quick Voice"} • ${backend === "local_windows" ? "Live PC" : "Sandbox"}`}
          </span>
          {ttfaMs !== null && mode === "gemini_live" && (
            <span className="rounded-full bg-emerald-500/15 px-1.5 py-0.5 font-mono text-emerald-300">
              {t.ttfaLabel}: {ttfaMs}ms
            </span>
          )}
          {speakerBadge && (
            <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/15 px-2 py-0.5 text-cyan-200">
              <ShieldCheck className="h-3 w-3" /> {speakerBadge}
            </span>
          )}
        </div>
      </div>

      {/* Live Captions / Subtitles Area (Toggleable via CC button!) */}
      {captionsEnabled ? (
        <div className="glass-panel flex min-h-[140px] flex-1 flex-col rounded-2xl p-3">
          <div className="flex-1 space-y-2 overflow-y-auto pr-1">
            {lines.length === 0 ? (
              <div className="flex h-full items-center justify-center text-center text-[11px] text-slate-500">
                {t.emptyHint}
              </div>
            ) : (
              lines.slice(-14).map((line) => (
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
      ) : (
        <div className="flex flex-1 items-center justify-center rounded-2xl border border-dashed border-slate-800 px-4 text-center text-[11px] text-slate-500">
          {t.captionsHidden}
        </div>
      )}

      {errorMsg && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-[11px] text-rose-200">
          <span className="min-w-0 flex-1 break-words">{errorMsg}</span>
          <button
            type="button"
            disabled={diagnosing}
            onClick={runDiagnose}
            className="shrink-0 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-2 py-1 text-[10px] font-semibold text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
          >
            {diagnosing ? "Testing..." : "Diagnose"}
          </button>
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
            placeholder={t.typePlaceholder}
            className="flex-1 rounded-xl border border-slate-700 bg-[#0B0E17] px-3 py-2 text-xs text-white focus:border-pink-500 focus:outline-none"
          />
          <button onClick={sendText} className="holi-gradient-bg rounded-xl px-3 text-white">
            <Send className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Minimal Bottom Controls: Talk/End, Mute, Screen, CC Captions Toggle, Keyboard */}
      <div className="flex items-center justify-center gap-1.5 pb-1">
        {mode === "idle" && orbState === "connecting" ? (
          <button
            onClick={stopAll}
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-2xl bg-amber-600/90 px-4 py-2.5 text-sm font-bold text-white hover:bg-amber-500"
          >
            <PhoneOff className="h-4 w-4" />
            {lang === "hi" ? "रद्द करें (Cancel)" : "Cancel Connecting"}
          </button>
        ) : mode === "idle" ? (
          <button
            onClick={handleToggleTalk}
            className="holi-gradient-bg inline-flex flex-1 items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-bold text-white shadow-lg shadow-pink-500/20"
          >
            <Mic className="h-4 w-4" />
            {t.startTalking}
          </button>
        ) : (
          <>
            <button
              onClick={() => setMuted((m) => !m)}
              title={muted ? t.unmute : t.mute}
              className={`rounded-xl border p-2.5 ${
                muted ? "border-amber-500/50 bg-amber-500/15 text-amber-200" : "border-slate-700 bg-slate-800/80 text-slate-200"
              }`}
            >
              {muted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
            <button
              onClick={toggleScreen}
              title={shareScreen ? t.screenOn : t.screen}
              className={`rounded-xl border p-2.5 ${
                shareScreen ? "border-cyan-500/50 bg-cyan-500/15 text-cyan-200" : "border-slate-700 bg-slate-800/80 text-slate-300"
              }`}
            >
              {shareScreen ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
            </button>
            <button
              onClick={stopAll}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-2xl bg-rose-600 px-3 py-2.5 text-xs font-bold text-white hover:bg-rose-500"
            >
              <PhoneOff className="h-4 w-4" />
              {t.endCall}
            </button>
          </>
        )}

        {/* Dedicated Live Captions / Subtitles Toggle Button */}
        <button
          onClick={toggleCaptions}
          title={captionsEnabled ? t.captionsOn : t.captionsOff}
          className={`rounded-xl border p-2.5 transition ${
            captionsEnabled
              ? "border-emerald-500/50 bg-emerald-500/15 text-emerald-200"
              : "border-slate-700 bg-slate-800/70 text-slate-400 hover:text-slate-200"
          }`}
        >
          <Subtitles className="h-4 w-4" />
        </button>

        <button
          onClick={() => setShowKeyboard((k) => !k)}
          title={t.keyboardTooltip}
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
