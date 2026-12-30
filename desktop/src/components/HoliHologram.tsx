import React, { useEffect, useRef } from "react";
import type { Lang } from "../lib/i18n";

export type HologramState =
  | "idle"
  | "listening"
  | "thinking"
  | "vision"
  | "acting"
  | "approval"
  | "done"
  | "stopped";

export interface HologramMeta {
  id: HologramState;
  colorNameHi: string;
  colorNameEn: string;
  labelHi: string;
  labelEn: string;
  whyHi: string;
  whyEn: string;
  swatch: string;
  rgb: [[number, number, number], [number, number, number], [number, number, number]];
  speed: number;
  ampBase: number;
  ringColor: string;
  glow: string;
}

export const HOLOGRAM_STATES: HologramMeta[] = [
  {
    id: "idle",
    colorNameHi: "प्रिज्म सिल्क",
    colorNameEn: "Prism Silk",
    labelHi: "तैयार है",
    labelEn: "Ready",
    whyHi: "बोलने या कमांड लिखने के लिए तैयार — सभी रंग शांत संतुलन में",
    whyEn: "Standing by for voice or text command — all pigments resting",
    swatch: "#E97817",
    rgb: [
      [245, 158, 11],
      [244, 63, 94],
      [13, 148, 136],
    ],
    speed: 0.75,
    ampBase: 0.16,
    ringColor: "rgba(226, 223, 215, 0.95)",
    glow: "rgba(245, 158, 11, 0.16)",
  },
  {
    id: "listening",
    colorNameHi: "मोरपंखी नील",
    colorNameEn: "Peacock Teal",
    labelHi: "सुन रही है",
    labelEn: "Listening",
    whyHi: "माइक सक्रिय है — आपके बोलने पर होलोग्राम की वेव्स लाइव चल रही हैं",
    whyEn: "Microphone active — waves respond live as you speak",
    swatch: "#0D9488",
    rgb: [
      [13, 148, 136],
      [6, 182, 212],
      [20, 184, 166],
    ],
    speed: 1.5,
    ampBase: 0.28,
    ringColor: "rgba(13, 148, 136, 0.55)",
    glow: "rgba(13, 148, 136, 0.28)",
  },
  {
    id: "thinking",
    colorNameHi: "केसरिया स्वर्ण",
    colorNameEn: "Saffron Gold",
    labelHi: "सोच रही है",
    labelEn: "Thinking",
    whyHi: "टास्क के लिए सबसे सुरक्षित और तेज़ DAG स्टेप्स तय कर रही है",
    whyEn: "Planning the safest multi-step DAG execution path",
    swatch: "#E97817",
    rgb: [
      [249, 115, 22],
      [245, 158, 11],
      [234, 88, 12],
    ],
    speed: 1.9,
    ampBase: 0.34,
    ringColor: "rgba(233, 120, 23, 0.55)",
    glow: "rgba(245, 158, 11, 0.30)",
  },
  {
    id: "vision",
    colorNameHi: "इंडिगो प्रिज्म",
    colorNameEn: "Indigo Prism",
    labelHi: "स्क्रीन देख रही है",
    labelEn: "Scanning Screen",
    whyHi: "Set-of-Mark और UIA ट्री से स्क्रीन के बटन व टेक्स्ट पहचान रही है",
    whyEn: "Ground-scanning buttons and UI controls via SoM + UIA",
    swatch: "#4F46E5",
    rgb: [
      [79, 70, 229],
      [99, 102, 241],
      [14, 165, 233],
    ],
    speed: 2.15,
    ampBase: 0.38,
    ringColor: "rgba(79, 70, 229, 0.55)",
    glow: "rgba(79, 70, 229, 0.28)",
  },
  {
    id: "acting",
    colorNameHi: "गुलाल गुलाबी",
    colorNameEn: "Vermilion Rose",
    labelHi: "काम कर रही है",
    labelEn: "Executing",
    whyHi: "स्क्रीन पर क्लिक, टाइप या सैंडबॉक्स कमांड चला रही है",
    whyEn: "Executing click, input, or sandboxed command action",
    swatch: "#E1306C",
    rgb: [
      [225, 48, 108],
      [244, 63, 94],
      [251, 113, 133],
    ],
    speed: 2.5,
    ampBase: 0.44,
    ringColor: "rgba(225, 48, 108, 0.58)",
    glow: "rgba(225, 48, 108, 0.32)",
  },
  {
    id: "approval",
    colorNameHi: "गहरा अम्बर",
    colorNameEn: "Warm Amber",
    labelHi: "अनुमति चाहिए",
    labelEn: "Needs Approval",
    whyHi: "संवेदनशील या हाई-रिस्क एक्शन से पहले आपकी मंज़ूरी का इंतज़ार",
    whyEn: "Paused before a high-risk action — awaiting your approval",
    swatch: "#D97706",
    rgb: [
      [217, 119, 6],
      [245, 158, 11],
      [180, 83, 9],
    ],
    speed: 0.9,
    ampBase: 0.26,
    ringColor: "rgba(217, 119, 6, 0.6)",
    glow: "rgba(217, 119, 6, 0.28)",
  },
  {
    id: "done",
    colorNameHi: "पन्ना हरा",
    colorNameEn: "Emerald",
    labelHi: "पूरा व वेरीफाइड",
    labelEn: "Verified Done",
    whyHi: "सभी स्टेप्स सुरक्षित रूप से पूरे और SHA-256 रसीद से जाँचे गए",
    whyEn: "All steps completed and verified with SHA-256 receipt",
    swatch: "#059669",
    rgb: [
      [5, 150, 105],
      [16, 185, 129],
      [13, 148, 136],
    ],
    speed: 0.85,
    ampBase: 0.2,
    ringColor: "rgba(5, 150, 105, 0.55)",
    glow: "rgba(16, 185, 129, 0.26)",
  },
  {
    id: "stopped",
    colorNameHi: "सिंदूर लाल",
    colorNameEn: "Crimson Stop",
    labelHi: "रोका गया",
    labelEn: "Stopped",
    whyHi: "इमरजेंसी स्टॉप सक्रिय है — कोई भी नया एक्शन नहीं चलेगा",
    whyEn: "Emergency stop engaged — all automated actions halted",
    swatch: "#DC2626",
    rgb: [
      [220, 38, 38],
      [185, 28, 28],
      [248, 113, 113],
    ],
    speed: 0.12,
    ampBase: 0.04,
    ringColor: "rgba(220, 38, 38, 0.65)",
    glow: "rgba(220, 38, 38, 0.26)",
  },
];

export function getHologramMeta(state: HologramState): HologramMeta {
  return HOLOGRAM_STATES.find((s) => s.id === state) ?? HOLOGRAM_STATES[0];
}

interface Props {
  state: HologramState;
  caption?: string;
  lang: Lang;
  size?: "md" | "lg";
  audioLevel?: number;
  freqRef?: React.MutableRefObject<Float32Array | null>;
  audioLevelRef?: React.MutableRefObject<number>;
  micActive?: boolean;
  onClick?: () => void;
}

export function HoliHologram({
  state,
  caption,
  lang,
  size = "lg",
  audioLevel = 0,
  freqRef,
  audioLevelRef,
  micActive = false,
  onClick,
}: Props) {
  const meta = getHologramMeta(state);
  const dim = size === "lg" ? 316 : 200;
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const metaRef = useRef<HologramMeta>(meta);
  const micActiveRef = useRef(micActive);

  useEffect(() => {
    metaRef.current = meta;
  }, [meta]);

  useEffect(() => {
    micActiveRef.current = micActive;
  }, [micActive]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = dim * dpr;
    canvas.height = dim * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    let rafId = 0;
    let phase = 0;
    let smoothLevel = 0;
    // Smoothly interpolated RGB triplets for buttery color shifts between states
    const curRgb: [[number, number, number], [number, number, number], [number, number, number]] = [
      [...metaRef.current.rgb[0]],
      [...metaRef.current.rgb[1]],
      [...metaRef.current.rgb[2]],
    ];

    const render = () => {
      const m = metaRef.current;
      const isDark = document.documentElement.classList.contains("dark");

      // Interpolate pigment colors smoothly
      for (let c = 0; c < 3; c++) {
        for (let k = 0; k < 3; k++) {
          curRgb[c][k] += (m.rgb[c][k] - curRgb[c][k]) * 0.08;
        }
      }

      // Live audio energy (from ref at 60fps with zero React re-render lag)
      const rawAudio = audioLevelRef?.current ?? audioLevel;
      smoothLevel += (rawAudio - smoothLevel) * 0.24;

      // Advance phase — accelerates clearly with speaking volume!
      phase += 0.018 * m.speed + smoothLevel * 0.085;

      const cx = dim / 2;
      const cy = dim / 2;
      const outerR = dim * 0.45;
      const energy = Math.max(m.ampBase, m.ampBase * 0.55 + smoothLevel * 1.15);

      ctx.clearRect(0, 0, dim, dim);

      // 1. Soft borderless radial aura fading smoothly to 0 alpha (no circular border or hard disc edge)
      const aura = ctx.createRadialGradient(cx, cy, outerR * 0.04, cx, cy, outerR * 1.02);
      const [ar0, ag0, ab0] = curRgb[0].map(Math.round);
      const [ar1, ag1, ab1] = curRgb[1].map(Math.round);
      const auraAlpha = m.id === "stopped" ? 0.14 : Math.min(0.42, 0.18 + smoothLevel * 0.24);
      aura.addColorStop(0, `rgba(${ar0}, ${ag0}, ${ab0}, ${auraAlpha.toFixed(3)})`);
      aura.addColorStop(0.42, `rgba(${ar1}, ${ag1}, ${ab1}, ${(auraAlpha * 0.42).toFixed(3)})`);
      aura.addColorStop(0.76, `rgba(${ar1}, ${ag1}, ${ab1}, ${(auraAlpha * 0.08).toFixed(3)})`);
      aura.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, dim, dim);

      // Blend mode for authentic mineral-pigment silk overlaps
      ctx.save();
      ctx.globalCompositeOperation = isDark ? "screen" : "multiply";

      const freq = freqRef?.current;
      const pts = 96;

      // 2. Draw 3 sculptural organic harmonic fluid ribbons (borderless, no clipping circle)
      for (let i = 0; i < 3; i++) {
        const [cr, cg, cb] = curRgb[i].map(Math.round);
        const baseR = outerR * (0.48 - i * 0.05);
        const ribbonPhase = phase * (1 + i * 0.28) + i * 2.1;

        ctx.beginPath();
        for (let p = 0; p <= pts; p++) {
          const theta = (p / pts) * Math.PI * 2;
          let binBoost = 0;
          if (freq && freq.length > 0) {
            const binIdx = Math.floor((((p + i * 16) % pts) / pts) * (freq.length - 1));
            binBoost = freq[binIdx] * outerR * 0.22;
          }
          const harmonic1 = Math.sin(theta * (3 + i) + ribbonPhase) * (7 + energy * 20);
          const harmonic2 = Math.cos(theta * (2 + i) - ribbonPhase * 1.25) * (5 + energy * 14);
          const r = Math.min(outerR * 0.90, baseR + harmonic1 + harmonic2 + binBoost);
          const x = cx + Math.cos(theta) * r;
          const y = cy + Math.sin(theta) * r;
          if (p === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.closePath();

        const grad = ctx.createLinearGradient(
          cx - baseR * Math.cos(ribbonPhase * 0.5),
          cy - baseR * Math.sin(ribbonPhase * 0.5),
          cx + baseR * Math.cos(ribbonPhase * 0.5),
          cy + baseR * Math.sin(ribbonPhase * 0.5)
        );
        grad.addColorStop(0, `rgba(${cr}, ${cg}, ${cb}, ${isDark ? 0.58 : 0.46})`);
        grad.addColorStop(0.55, `rgba(${cr}, ${cg}, ${cb}, ${isDark ? 0.30 : 0.24})`);
        grad.addColorStop(1, `rgba(${cr}, ${cg}, ${cb}, 0.02)`);
        ctx.fillStyle = grad;
        ctx.fill();
      }
      ctx.restore();

      // 3. Delicate tilted elliptical orbital filaments + luminous sparks (no outer circular border)
      if (m.id !== "stopped") {
        const orbitConfigs = [
          { rx: outerR * 0.80, ry: outerR * 0.30, tilt: -0.34, speed: 0.95, col: 0 },
          { rx: outerR * 0.74, ry: outerR * 0.28, tilt: 0.52, speed: -0.78, col: 1 },
          { rx: outerR * 0.66, ry: outerR * 0.24, tilt: 1.24, speed: 1.15, col: 2 },
        ];
        orbitConfigs.forEach((orb, idx) => {
          const [cr, cg, cb] = curRgb[orb.col].map(Math.round);
          const headAngle = phase * orb.speed + idx * 2.09;
          const span = Math.PI * 1.15;
          const steps = 40;
          ctx.save();
          ctx.translate(cx, cy);
          ctx.rotate(orb.tilt + Math.sin(phase * 0.22 + idx) * 0.08);
          for (let s = 0; s < steps; s++) {
            const t0 = s / steps;
            const t1 = (s + 1) / steps;
            const a0 = headAngle - span * (1 - t0);
            const a1 = headAngle - span * (1 - t1);
            const fade = Math.pow(t1, 1.8) * (0.28 + smoothLevel * 0.52);
            ctx.beginPath();
            ctx.moveTo(Math.cos(a0) * orb.rx, Math.sin(a0) * orb.ry);
            ctx.lineTo(Math.cos(a1) * orb.rx, Math.sin(a1) * orb.ry);
            ctx.strokeStyle = `rgba(${cr}, ${cg}, ${cb}, ${fade.toFixed(3)})`;
            ctx.lineWidth = 0.8 + t1 * (1.2 + smoothLevel * 1.1);
            ctx.stroke();
          }
          // Glowing orbiting spark
          const sx = Math.cos(headAngle) * orb.rx;
          const sy = Math.sin(headAngle) * orb.ry;
          const spR = 3.2 + smoothLevel * 3.0;
          const spGrad = ctx.createRadialGradient(sx, sy, 0, sx, sy, spR * 2.2);
          spGrad.addColorStop(0, "rgba(255, 255, 255, 0.95)");
          spGrad.addColorStop(0.4, `rgba(${cr}, ${cg}, ${cb}, 0.72)`);
          spGrad.addColorStop(1, `rgba(${cr}, ${cg}, ${cb}, 0)`);
          ctx.fillStyle = spGrad;
          ctx.beginPath();
          ctx.arc(sx, sy, spR * 2.2, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        });
      }

      // 4. Crisp live horizontal silk soundwaves tapering cleanly to 0 alpha at edges
      ctx.globalCompositeOperation = "source-over";
      for (let w = 0; w < 3; w++) {
        const [cr, cg, cb] = curRgb[w].map(Math.round);
        const waveAmp = (4 + energy * 24) * (1 - w * 0.22);
        const waveFreq = 0.034 + w * 0.011;
        const speedMult = 1.6 + w * 0.45;
        const spanR = outerR * 0.88;
        ctx.beginPath();
        for (let x = cx - spanR; x <= cx + spanR; x += 3) {
          const normX = (x - cx) / spanR;
          const envelope = Math.max(0, Math.cos(normX * Math.PI * 0.5)) ** 1.85;
          let freqWave = 0;
          if (freq && freq.length > 0) {
            const idx = Math.min(freq.length - 1, Math.floor(Math.abs(normX) * (freq.length - 1)));
            freqWave = freq[idx] * 24 * envelope;
          }
          const y =
            cy +
            (Math.sin(x * waveFreq + phase * speedMult + w * 1.4) * waveAmp +
              Math.sin(x * waveFreq * 2.1 - phase * 1.9 + w) * (freqWave * 0.55)) *
              envelope;
          if (x === cx - spanR) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        const waveGrad = ctx.createLinearGradient(cx - spanR, cy, cx + spanR, cy);
        const midAlpha = isDark ? 0.42 + smoothLevel * 0.42 - w * 0.09 : 0.50 + smoothLevel * 0.36 - w * 0.1;
        const strokeRgb = isDark ? "255, 255, 255" : `${cr}, ${cg}, ${cb}`;
        waveGrad.addColorStop(0, `rgba(${strokeRgb}, 0)`);
        waveGrad.addColorStop(0.24, `rgba(${strokeRgb}, ${(midAlpha * 0.65).toFixed(3)})`);
        waveGrad.addColorStop(0.5, `rgba(${strokeRgb}, ${Math.min(1, midAlpha).toFixed(3)})`);
        waveGrad.addColorStop(0.76, `rgba(${strokeRgb}, ${(midAlpha * 0.65).toFixed(3)})`);
        waveGrad.addColorStop(1, `rgba(${strokeRgb}, 0)`);
        ctx.strokeStyle = waveGrad;
        ctx.lineWidth = w === 0 ? 1.9 + smoothLevel * 1.3 : 1.05;
        ctx.stroke();
      }

      // 5. Luminous inner core highlight (borderless)
      const coreR = outerR * (0.20 + smoothLevel * 0.08);
      const coreGrad = ctx.createRadialGradient(cx, cy, 0, cx, cy, coreR * 2.1);
      coreGrad.addColorStop(0, isDark ? "rgba(255,255,255,0.68)" : "rgba(255,255,255,0.78)");
      coreGrad.addColorStop(0.45, `rgba(${ar0}, ${ag0}, ${ab0}, ${(0.22 + smoothLevel * 0.25).toFixed(3)})`);
      coreGrad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR * 2.1, 0, Math.PI * 2);
      ctx.fill();

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [dim, freqRef, audioLevelRef, audioLevel]);

  return (
    <div className="flex flex-col items-center">
      <button
        type="button"
        onClick={onClick}
        aria-label={`${meta.labelEn} — ${meta.whyEn}`}
        className="group relative flex items-center justify-center rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500/60 focus-visible:ring-offset-4"
        style={{ width: `${dim}px`, height: `${dim}px` }}
      >
        <canvas
          ref={canvasRef}
          style={{ width: `${dim}px`, height: `${dim}px` }}
          className="relative block"
        />
      </button>

      {/* Color-coded text label + exact What/Why explanation */}
      <div className="mt-3 max-w-md text-center">
        <div className="inline-flex items-center gap-2 text-sm font-semibold text-[#141518] dark:text-slate-100">
          <span
            className="h-2.5 w-2.5 rounded-full transition-colors duration-300"
            style={{ backgroundColor: meta.swatch }}
          />
          <span>{lang === "hi" ? meta.labelHi : meta.labelEn}</span>
          <span className="font-normal text-[#5C5B55] dark:text-slate-400">·</span>
          <span className="font-normal text-[#5C5B55] dark:text-slate-400">
            {lang === "hi" ? meta.colorNameHi : meta.colorNameEn}
          </span>
        </div>
        <p className="mt-1.5 text-sm leading-relaxed text-[#5C5B55] dark:text-slate-400">
          {caption || (lang === "hi" ? meta.whyHi : meta.whyEn)}
        </p>
      </div>
    </div>
  );
}
