import { useCallback, useEffect, useImperativeHandle, useRef, useState, forwardRef } from "react";
import { Camera, Eye, MousePointer, Sparkles } from "lucide-react";
import { apiV413 } from "../lib/api";
import { pickDefaultCameraDevice } from "../utils/cameraPicker";

export type GazeMode = "off" | "cursor" | "eye" | "auto";

export interface CameraFaceTrackerHandle {
  captureAndIdentify: (question: string, lang?: string) => Promise<string>;
}

interface Props {
  gazeMode: GazeMode;
  activeGazeSource: string;
  onGazeModeChange: (mode: GazeMode) => void;
  onVisionAnswer?: (answer: string) => void;
  speakerGender?: string;
}

export const CameraFaceTracker = forwardRef<CameraFaceTrackerHandle, Props>(
  function CameraFaceTracker({ gazeMode, activeGazeSource, onGazeModeChange, onVisionAnswer, speakerGender = "auto" }, ref) {
    const videoRef = useRef<HTMLVideoElement | null>(null);
    const streamRef = useRef<MediaStream | null>(null);
    const releaseTimerRef = useRef<number | null>(null);
    const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
    const [selectedLabel, setSelectedLabel] = useState<string>(() => localStorage.getItem("holi_camera_label_v1") || "");
    const [status, setStatus] = useState<string>("Idle");
    const [busy, setBusy] = useState(false);

    const stopStream = useCallback(() => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (videoRef.current) videoRef.current.srcObject = null;
      setStatus("Camera off");
    }, []);

    const ensureStream = useCallback(async () => {
      if (streamRef.current) return true;
      try {
        let all = await navigator.mediaDevices.enumerateDevices();
        setDevices(all.filter((d) => d.kind === "videoinput"));
        let best = pickDefaultCameraDevice(all, selectedLabel);
        const stream = await navigator.mediaDevices.getUserMedia({
          video: best?.deviceId
            ? { deviceId: { exact: best.deviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }
            : { width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        });
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }
        // Re-check labels after auto-granted stream opens so HP Wide Vision beats virtual/IR cams
        all = await navigator.mediaDevices.enumerateDevices();
        const cams = all.filter((d) => d.kind === "videoinput");
        setDevices(cams);
        const currentTrack = stream.getVideoTracks()[0];
        const reBest = pickDefaultCameraDevice(all, selectedLabel);
        if (reBest && currentTrack && currentTrack.label !== reBest.label && !selectedLabel) {
          setSelectedLabel(reBest.label);
        }
        setStatus(`Warm: ${currentTrack?.label || "Main Camera"}`);
        return true;
      } catch (err: any) {
        setStatus(`Camera error: ${err?.message || "unavailable"}`);
        return false;
      }
    }, [selectedLabel]);

    // Keep webcam warm ONLY for eye or auto mode (never stop/start when grabbing mouse in auto!)
    useEffect(() => {
      if (gazeMode === "eye" || gazeMode === "auto") {
        void ensureStream();
      } else if (!releaseTimerRef.current) {
        stopStream();
      }
      (window as any).holiDesktop?.setGazeMode?.(gazeMode);
    }, [gazeMode, ensureStream, stopStream]);

    useEffect(() => () => {
      if (releaseTimerRef.current) window.clearTimeout(releaseTimerRef.current);
      stopStream();
    }, [stopStream]);

    const captureAndIdentify = useCallback(
      async (question: string, lang = "hinglish"): Promise<string> => {
        setBusy(true);
        try {
          const ok = await ensureStream();
          if (!ok || !videoRef.current) return "Camera access unavailable right now.";
          // Allow ~450 ms auto-exposure settle so the first frame is never black
          await new Promise((r) => setTimeout(r, 450));
          const v = videoRef.current;
          const canvas = document.createElement("canvas");
          canvas.width = Math.min(640, v.videoWidth || 640);
          canvas.height = Math.round((canvas.width * (v.videoHeight || 480)) / (v.videoWidth || 640));
          const ctx = canvas.getContext("2d");
          if (!ctx) return "Could not read camera frame.";
          ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
          const b64 = canvas.toDataURL("image/jpeg", 0.8);
          const res = await apiV413.visionIdentify({ image_b64: b64, question, lang, speaker_gender: speakerGender });
          const ans = res?.answer || "No vision response received.";
          onVisionAnswer?.(ans);
          // Auto-release camera after 8 s idle ONLY if user didn't leave eye/auto mode ON
          if (gazeMode === "off" || gazeMode === "cursor") {
            if (releaseTimerRef.current) window.clearTimeout(releaseTimerRef.current);
            releaseTimerRef.current = window.setTimeout(() => {
              releaseTimerRef.current = null;
              stopStream();
            }, 8000);
          }
          return ans;
        } finally {
          setBusy(false);
        }
      },
      [ensureStream, gazeMode, onVisionAnswer, speakerGender, stopStream]
    );

    useImperativeHandle(ref, () => ({ captureAndIdentify }), [captureAndIdentify]);

    return (
      <div className="liquid-glass rounded-2xl p-4 space-y-3 border border-white/10">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Camera className="w-4 h-4 text-cyan-400" />
            Camera, Gaze & Live Vision
          </div>
          <span className="text-[11px] px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-400/20">
            {gazeMode === "auto" ? `Auto · ${activeGazeSource === "cursor" ? "Cursor" : "Eye"}` : status}
          </span>
        </div>

        <div className="grid grid-cols-4 gap-1.5 text-xs">
          {([
            ["off", "Off", null],
            ["cursor", "Cursor", MousePointer],
            ["eye", "Eye", Eye],
            ["auto", "Auto", Sparkles],
          ] as const).map(([m, label, Icon]) => (
            <button
              key={m}
              onClick={() => onGazeModeChange(m)}
              className={`py-1.5 rounded-lg border flex items-center justify-center gap-1 transition ${
                gazeMode === m
                  ? "bg-cyan-500/25 border-cyan-400 text-white"
                  : "bg-white/5 border-white/10 text-slate-300 hover:bg-white/10"
              }`}
            >
              {Icon && <Icon className="w-3.5 h-3.5" />}
              {label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 text-xs">
          <select
            value={selectedLabel}
            onChange={(e) => {
              setSelectedLabel(e.target.value);
              localStorage.setItem("holi_camera_label_v1", e.target.value);
              stopStream();
            }}
            className="flex-1 rounded-lg bg-slate-900/70 border border-white/10 px-2 py-1.5 text-white"
          >
            <option value="">Auto Default (HP Wide Vision HD)</option>
            {devices.map((d) => (
              <option key={d.deviceId} value={d.label}>
                {d.label || "Camera"}
              </option>
            ))}
          </select>
          <button
            disabled={busy}
            onClick={() => void captureAndIdentify("Main kaisa dikh raha hoon aur mere haath mein kya hai?")}
            className="px-3 py-1.5 rounded-lg bg-pink-500/25 hover:bg-pink-500/35 border border-pink-400/30 text-white whitespace-nowrap"
          >
            {busy ? "Looking..." : "Look Now"}
          </button>
        </div>

        <video ref={videoRef} muted playsInline className={`w-full rounded-xl bg-black/50 max-h-40 object-cover ${streamRef.current ? "block" : "hidden"}`} />
      </div>
    );
  }
);
