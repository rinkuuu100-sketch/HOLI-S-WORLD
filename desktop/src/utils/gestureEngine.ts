/** Anti-false-trigger Hand Gesture Hold & Cooldown Controller (works with local @mediapipe/tasks-vision). */

export interface GestureMapping {
  gesture: string;
  action: string;
  enabled: boolean;
  label?: string;
}

export interface GestureEvent {
  gesture: string;
  action: string;
  confidence: number;
  holdProgress: number; // 0..1
  triggered: boolean;
}

export class GestureHoldController {
  private currentGesture = "";
  private holdStartMs = 0;
  private lastFireMs = 0;

  constructor(
    public confidenceThreshold = 0.75,
    public holdMs = 650,
    public cooldownMs = 2000
  ) {}

  step(gesture: string, confidence: number, nowMs: number, mappings: GestureMapping[]): GestureEvent | null {
    if (!gesture || confidence < this.confidenceThreshold) {
      this.currentGesture = "";
      this.holdStartMs = 0;
      return null;
    }
    const map = mappings.find((m) => m.gesture === gesture && m.enabled);
    if (!map) {
      this.currentGesture = "";
      return null;
    }
    if (nowMs - this.lastFireMs < this.cooldownMs) {
      return { gesture, action: map.action, confidence, holdProgress: 0, triggered: false };
    }
    if (this.currentGesture !== gesture) {
      this.currentGesture = gesture;
      this.holdStartMs = nowMs;
      return { gesture, action: map.action, confidence, holdProgress: 0.05, triggered: false };
    }
    const elapsed = nowMs - this.holdStartMs;
    const progress = Math.min(1, elapsed / Math.max(150, this.holdMs));
    if (progress >= 1) {
      this.lastFireMs = nowMs;
      this.currentGesture = "";
      this.holdStartMs = 0;
      return { gesture, action: map.action, confidence, holdProgress: 1, triggered: true };
    }
    return { gesture, action: map.action, confidence, holdProgress: progress, triggered: false };
  }
}
