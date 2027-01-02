/**
 * Dual-Layer Conversational Mood & Environmental Context Engine for Holi AI Companion.
 *
 * Layer A: Conversational Mood & Sentiment (user emotion + AI response tone + operational state)
 *          Supports English, Hindi (Devanagari), and Hinglish.
 * Layer B: Environmental Context (time of day 11 PM–5 AM, idle duration > 10m, ambient noise, urgency)
 *
 * Priority layering (enforced by overlay.html):
 *   Speaking (lip-sync) > Active Mood > Environmental Context > Idle
 */

export type ContextMoodKey =
  | "neutral"
  | "happy"
  | "playful"
  | "curious"
  | "empathetic"
  | "focused"
  | "thinking"
  | "warm"
  | "alert";

export type MacroCueKey =
  | "none"
  | "listen_tilt"
  | "greeting"
  | "affirm_nod"
  | "alert_snap";

export interface EnvironmentContext {
  /** True between 23:00 and 05:00 local time */
  lateNight: boolean;
  /** Minutes elapsed since last user interaction */
  idleMinutes: number;
  /** True when idle > 10 minutes */
  lowActivity: boolean;
  /** Ambient microphone level (0..1) — NEVER moves Holi's lips */
  ambientNoise: number;
  /** True when an error, warning, or urgent state is active */
  urgent: boolean;
}

export interface ContextMoodPayload {
  mood: ContextMoodKey;
  /** Blend strength 0.0 to 1.0 */
  intensity: number;
  /** Optional one-shot macro posture cue */
  macroCue?: MacroCueKey;
  /** Active listening flag (user mic speaking) */
  listening?: boolean;
  /** Environmental layer */
  env: EnvironmentContext;
}

const RE_GREETING =
  /\b(hi|hello|hey|namaste|namaskar|good morning|good evening|good afternoon|hii+|helo|yo)\b|नमस्ते|नमस्कार|हैलो|हेलो/i;
const RE_AFFIRM =
  /\b(yes|yeah|yep|sure|okay|ok|got it|understood|done|theek hai|thik hai|samajh|haan|han|bilkul|pakka|sahi)\b|हाँ|हां|ठीक है|समझ|बिल्कुल|सही|हो गया/i;
const RE_HAPPY =
  /😂|🤣|🎉|✨|\b(happy|great|awesome|amazing|yay|woohoo|congrats|congratulations|good news|passed|won|completed|perfect|nice|badhiya|shabash|khush|maza|mazaa|zabardast|kamaal|badiya)\b|बढ़िया|शाबाश|खुश|खुशी|मज़ा|ज़बरदस्त|सफल|कमाल|वाह/i;
const RE_PLAYFUL =
  /😉|😜|😏|😄|\b(haha|hehe|lol|joke|funny|tease|mazaak|mazak|mazedar|chutkula|banter|wink|kidding|nahi na|arre|arey)\b|हंसी|हँसी|मज़ाक|मज़ेदार|चुटकुला/i;
const RE_EMPATHETIC =
  /😢|😭|😔|😞|😣|\b(sad|stress|stressed|tired|exhausted|frustrated|angry|upset|sorry|miss|hurt|worried|anxious|depressed|lonely|dukhi|udaas|thak|thaka|thaki|pareshan|tanaav|tension|maaf|afsos|bura lag|hard day|tough)\b|उदास|दुख|दुखी|थक|थका|थकी|परेशान|तनाव|माफ़|अफ़सोस|चिंता|मुश्किल/i;
const RE_ALERT =
  /⚠|🚨|❗|\b(error|urgent|warning|danger|alert|stop|crash|failed|failure|bug|broken|emergency|careful|help asap|ruko|savdhan|khatra|galat|nahi chal|band ho)\b|रुको|सावधान|ख़तरा|खतरा|गलत|एरर|खराब|फेल|इमरजेंसी/i;
const RE_FOCUSED =
  /\b(code|coding|debug|fix|implement|build|compile|lint|refactor|script|function|api|server|database|sql|typescript|python|react|analyze|analysis|compute|calculate|algorithm|architecture|step by step|search|check|verify)\b|कोड|कोडिंग|फिक्स|डिबग|विश्लेषण|चेक|हिसाब|सर्च/i;
const RE_THINKING =
  /🤔|\b(hmm+|uhh+|let me think|thinking|wonder|maybe|perhaps|soch|sochne|dekhte|analyze|plan|suppose|consider)\b|सोच|शायद|देखते|प्लान/i;
const RE_WARM =
  /😊|😍|🥰|❤|\b(thank|thanks|thank you|dhanyawad|shukriya|love|sweet|cute|kind|appreciate|welcome|pyaar|pyaara|achha laga|dil se)\b|धन्यवाद|शुक्रिया|प्यार|प्यारा|स्वागत|अच्छा लगा/i;
const RE_CURIOUS =
  /\?|\b(what|why|how|when|where|who|which|tell me|explain|kya|kyun|kyu|kaise|kab|kahan|kaun|batao|batana|samjhao)\b|क्या|क्यों|कैसे|कब|कहाँ|कौन|बताओ|समझाओ/i;

export function getEnvironmentContext(
  lastActivityAt: number,
  ambientNoise = 0,
  urgent = false,
  now = new Date()
): EnvironmentContext {
  const hour = now.getHours();
  const lateNight = hour >= 23 || hour < 5;
  const idleMinutes = Math.max(0, (now.getTime() - lastActivityAt) / 60000);
  return {
    lateNight,
    idleMinutes,
    lowActivity: idleMinutes > 10,
    ambientNoise: Math.max(0, Math.min(1, ambientNoise)),
    urgent,
  };
}

export function evaluateConversationalMood(
  text: string,
  stateKey: string,
  role: "user" | "assistant" | "system" = "user"
): { mood: ContextMoodKey; intensity: number; macroCue: MacroCueKey } {
  const clean = String(text || "").trim();

  // High-urgency operational states take immediate priority
  if (stateKey === "error" || stateKey === "warning") {
    return { mood: "alert", intensity: 0.9, macroCue: "alert_snap" };
  }

  let macroCue: MacroCueKey = "none";
  if (clean && RE_GREETING.test(clean)) {
    macroCue = "greeting";
  } else if (clean && RE_AFFIRM.test(clean)) {
    macroCue = "affirm_nod";
  }

  if (clean) {
    if (RE_ALERT.test(clean)) {
      return { mood: "alert", intensity: 0.85, macroCue: "alert_snap" };
    }
    if (RE_EMPATHETIC.test(clean)) {
      // User sharing stress/sadness/fatigue -> Holi responds empathetically
      return {
        mood: "empathetic",
        intensity: role === "user" ? 0.85 : 0.72,
        macroCue: macroCue === "none" ? "listen_tilt" : macroCue,
      };
    }
    if (RE_PLAYFUL.test(clean)) {
      return { mood: "playful", intensity: 0.82, macroCue };
    }
    if (RE_HAPPY.test(clean)) {
      return { mood: "happy", intensity: 0.9, macroCue };
    }
    if (RE_FOCUSED.test(clean)) {
      return { mood: "focused", intensity: 0.78, macroCue };
    }
    if (RE_THINKING.test(clean)) {
      return { mood: "thinking", intensity: 0.72, macroCue };
    }
    if (RE_WARM.test(clean)) {
      return { mood: "warm", intensity: 0.82, macroCue };
    }
    if (RE_CURIOUS.test(clean)) {
      return {
        mood: "curious",
        intensity: 0.76,
        macroCue: macroCue === "none" && role === "user" ? "listen_tilt" : macroCue,
      };
    }
    if (macroCue === "greeting") {
      return { mood: "warm", intensity: 0.84, macroCue };
    }
    if (macroCue === "affirm_nod") {
      return { mood: "happy", intensity: 0.65, macroCue };
    }
  }

  // Fallback to operational state
  if (stateKey === "processing") return { mood: "thinking", intensity: 0.65, macroCue };
  if (stateKey === "analysis") return { mood: "focused", intensity: 0.7, macroCue };
  if (stateKey === "input") return { mood: "curious", intensity: 0.6, macroCue: "listen_tilt" };
  if (stateKey === "success") return { mood: "happy", intensity: 0.7, macroCue };
  return { mood: "neutral", intensity: 0.5, macroCue };
}
