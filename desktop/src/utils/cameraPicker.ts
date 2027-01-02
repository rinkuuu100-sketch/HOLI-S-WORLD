/** Smart default webcam selector — strongly prioritizes HP Victus Ryzen 5 (HP Wide Vision HD Camera). */

const PREFERRED_PATTERNS: Array<[RegExp, number]> = [
  [/hp\s*wide\s*vision/i, 120],
  [/wide\s*vision/i, 95],
  [/integrated/i, 70],
  [/built[- ]?in|internal/i, 65],
  [/hd\s*camera|hd\s*webcam/i, 50],
];

const PENALTY_PATTERNS: Array<[RegExp, number]> = [
  [/\bobs\b|virtual|manycam|snap\s*cam|xsplit/i, -120],
  [/droidcam|iriun|camo|phone\s*link|continuity/i, -110],
  [/\bir\b|infrared|windows\s*hello|depth|tof/i, -130],
];

export function scoreCameraDevice(device: MediaDeviceInfo): number {
  const label = (device.label || "").trim();
  let score = label ? 10 : 0;
  for (const [re, pts] of PREFERRED_PATTERNS) if (re.test(label)) score += pts;
  for (const [re, pts] of PENALTY_PATTERNS) if (re.test(label)) score += pts;
  return score;
}

export function pickDefaultCameraDevice(devices: MediaDeviceInfo[], pinnedLabel = ""): MediaDeviceInfo | null {
  const cams = devices.filter((d) => d.kind === "videoinput");
  if (!cams.length) return null;
  if (pinnedLabel.trim()) {
    const exact = cams.find((d) => d.label === pinnedLabel || d.deviceId === pinnedLabel);
    if (exact) return exact;
  }
  const ranked = [...cams].sort((a, b) => scoreCameraDevice(b) - scoreCameraDevice(a));
  return ranked[0] ?? null;
}
