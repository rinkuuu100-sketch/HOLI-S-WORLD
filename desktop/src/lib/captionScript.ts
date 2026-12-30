/**
 * Lightweight local caption script formatter (Hinglish / English / Hindi).
 * Lets the user choose how live captions display immediately without extra API latency.
 */

export type CaptionLang = "hinglish" | "en" | "hi";

const DEVA_CONSONANTS: Record<string, string> = {
  क: "k", ख: "kh", ग: "g", घ: "gh", ङ: "ng",
  च: "ch", छ: "chh", ज: "j", झ: "jh", ञ: "ny",
  ट: "t", ठ: "th", ड: "d", ढ: "dh", ण: "n",
  त: "t", थ: "th", द: "d", ध: "dh", न: "n",
  प: "p", फ: "ph", ब: "b", भ: "bh", म: "m",
  य: "y", र: "r", ल: "l", व: "v",
  श: "sh", ष: "sh", स: "s", ह: "h",
  क़: "q", ख़: "kh", ग़: "gh", ज़: "z", ड़: "r", ढ़: "rh", फ़: "f",
};

const DEVA_VOWELS: Record<string, string> = {
  अ: "a", आ: "aa", इ: "i", ई: "ee", उ: "u", ऊ: "oo",
  ऋ: "ri", ए: "e", ऐ: "ai", ओ: "o", औ: "au",
};

const DEVA_MATRAS: Record<string, string> = {
  "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
  "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
  "ं": "n", "ँ": "n", "ः": "h", "्": "",
};

const PHRASE_TO_HINGLISH: Array<[RegExp, string]> = [
  [/मैं सुन रही हूँ/g, "Main sun rahi hoon"],
  [/सुन रही हूँ/g, "Sun rahi hoon"],
  [/तैयार हूँ/g, "Taiyaar hoon"],
  [/मैं समझ गई/g, "Main samajh gayi"],
  [/मैं देख रही हूँ/g, "Main dekh rahi hoon"],
  [/काम कर रही हूँ/g, "Kaam kar rahi hoon"],
  [/माइक बंद कर दिया गया है/g, "Mic band kar diya gaya hai"],
  [/माइक चालू हो गया है/g, "Mic chalu ho gaya hai"],
  [/कैप्शन बंद/g, "Captions band"],
  [/कैप्शन चालू/g, "Captions chalu"],
  [/होली/g, "Holi"],
  [/हॉली/g, "Holly"],
  [/हाँ/g, "Haan"],
  [/नहीं/g, "Nahi"],
  [/अच्छा/g, "Achha"],
  [/ठीक है/g, "Theek hai"],
];

const PHRASE_TO_HINDI: Array<[RegExp, string]> = [
  [/\blistening\b/gi, "सुन रही हूँ"],
  [/\bready\b/gi, "तैयार"],
  [/\bthinking\b/gi, "सोच रही हूँ"],
  [/\bprocessing\b/gi, "प्रोसेस कर रही हूँ"],
  [/\bexecuting\b/gi, "काम कर रही हूँ"],
  [/\bscanning screen\b/gi, "स्क्रीन देख रही हूँ"],
  [/\bsuccess\b/gi, "सफल"],
  [/\bdone\b/gi, "पूरा हुआ"],
  [/\berror\b/gi, "त्रुटि"],
  [/\bwarning\b/gi, "चेतावनी"],
  [/\bstandby\b/gi, "स्टैंडबाय"],
  [/\bstopped\b/gi, "रोका गया"],
  [/\bmic off\b/gi, "माइक बंद"],
  [/\bmic on\b/gi, "माइक चालू"],
  [/\bmain sun rahi hoon\b/gi, "मैं सुन रही हूँ"],
  [/\btheek hai\b/gi, "ठीक है"],
  [/\bholly\b/gi, "हॉली"],
  [/\bholi\b/gi, "होली"],
];

const PHRASE_TO_EN: Array<[RegExp, string]> = [
  [/मैं सुन रही हूँ/g, "I am listening"],
  [/सुन रही हूँ — बोलिए/g, "Listening — go ahead"],
  [/सुन रही हूँ/g, "Listening"],
  [/मैं देख रही हूँ/g, "Scanning screen"],
  [/मैं सोच रही हूँ/g, "Thinking"],
  [/मैं काम कर रही हूँ/g, "Executing"],
  [/माइक बंद कर दिया गया है/g, "Microphone turned off"],
  [/माइक चालू हो गया है/g, "Microphone is active"],
  [/तैयार है/g, "Ready"],
  [/पूरा हुआ/g, "Done"],
  [/रोका गया/g, "Stopped"],
];

export function transliterateDevaToHinglish(text: string): string {
  let out = text;
  for (const [re, rep] of PHRASE_TO_HINGLISH) {
    out = out.replace(re, rep);
  }
  if (!/[\u0900-\u097f]/.test(out)) return out;
  let res = "";
  const chars = Array.from(out);
  for (let i = 0; i < chars.length; i++) {
    const ch = chars[i];
    const next = chars[i + 1] || "";
    if (DEVA_CONSONANTS[ch]) {
      res += DEVA_CONSONANTS[ch];
      if (next && (DEVA_MATRAS[next] !== undefined)) {
        // matra / virama follows
      } else if (next && (DEVA_CONSONANTS[next] || DEVA_VOWELS[next])) {
        res += "a";
      }
    } else if (DEVA_VOWELS[ch]) {
      res += DEVA_VOWELS[ch];
    } else if (DEVA_MATRAS[ch] !== undefined) {
      res += DEVA_MATRAS[ch];
    } else if (ch === "।") {
      res += ".";
    } else {
      res += ch;
    }
  }
  return res.replace(/\s+/g, " ").trim();
}

export function formatCaptionForLang(text: string, captionLang: CaptionLang): string {
  const raw = String(text || "").trim();
  if (!raw) return "";
  if (captionLang === "hinglish") {
    return transliterateDevaToHinglish(raw);
  }
  if (captionLang === "hi") {
    let out = raw;
    for (const [re, rep] of PHRASE_TO_HINDI) {
      out = out.replace(re, rep);
    }
    return out;
  }
  // "en"
  let out = raw;
  for (const [re, rep] of PHRASE_TO_EN) {
    out = out.replace(re, rep);
  }
  if (/[\u0900-\u097f]/.test(out)) {
    return transliterateDevaToHinglish(out);
  }
  return out;
}

export const CAPTION_LANG_OPTIONS: Array<{ id: CaptionLang; label: string; short: string }> = [
  { id: "hinglish", label: "Hinglish", short: "Hi-En" },
  { id: "en", label: "English", short: "EN" },
  { id: "hi", label: "हिंदी (Hindi)", short: "HI" },
];
