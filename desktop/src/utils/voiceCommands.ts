/** Extended Hindi / Hinglish / English frontend voice command parser for Holi v4.13.0. */

export type ParsedVoiceCommand =
  | { type: "open_browser" }
  | { type: "close_browser" }
  | { type: "open_notes" }
  | { type: "close_notes" }
  | { type: "gaze_mode"; mode: "off" | "cursor" | "eye" | "auto" }
  | { type: "identify_object"; question: string }
  | { type: "set_speaker_gender"; gender: "auto" | "male" | "female" }
  | { type: "memory_remember"; content: string }
  | { type: "memory_recall"; query: string }
  | { type: "memory_forget"; target: string }
  | { type: "search"; query: string }
  | { type: "open_url"; url: string; title: string }
  | null;

export function parseVoiceCommand(rawTranscript: string): ParsedVoiceCommand {
  const cleaned = (rawTranscript || "").trim();
  if (!cleaned) return null;
  const lower = cleaned.toLowerCase();

  // Visual questions -> zero-permission auto-camera snapshot
  if (
    /(?:main\s+kais[ae]\s+dikh\s+rah[ae]|मैं\s+कैसा\s+दिख\s+रहा|मैं\s+कैसी\s+दिख\s+रही|how\s+do\s+i\s+look|mere\s+haath\s+mein\s+kya|मेरे\s+हाथ\s+में\s+क्या|what(?:'s|\s+is)\s+in\s+my\s+hand|ye\s+dekh\s*kar\s+batao|यह\s+देखकर\s+बताओ|look\s+at\s+this|camera\s+se\s+dekho)/i.test(
      cleaned
    )
  ) {
    return { type: "identify_object", question: cleaned };
  }

  // Gaze modes (off / cursor / eye / auto)
  if (/(?:auto\s*(?:switch)?\s*gaze|auto\s*track(?:ing)?|ऑटो\s*ट्रैकिंग)/i.test(cleaned)) {
    return { type: "gaze_mode", mode: "auto" };
  }
  if (/(?:eye|camera|gaze)\s*(?:track(?:ing)?)?\s*(?:off|band)|(?:आई|आंख)\s*ट्रैकिंग\s*बंद/i.test(cleaned)) {
    return { type: "gaze_mode", mode: "off" };
  }
  if (/(?:cursor|mouse)\s*(?:track(?:ing)?|gaze|follow)|(?:कर्सर|माउस)\s*(?:ट्रैक|फॉलो)/i.test(cleaned)) {
    return { type: "gaze_mode", mode: "cursor" };
  }
  if (/(?:eye|face)\s*track(?:ing)?\s*(?:on|chalu)|(?:आई|चेहरा)\s*ट्रैकिंग\s*चालू/i.test(cleaned)) {
    return { type: "gaze_mode", mode: "eye" };
  }

  // Speaker Gender override
  if (/(?:main\s+ladka\s+hoon|i\s+am\s+male|मैं\s+पुरुष\s+हूँ|मैं\s+लड़का\s+हूँ)/i.test(cleaned)) {
    return { type: "set_speaker_gender", gender: "male" };
  }
  if (/(?:main\s+ladki\s+hoon|i\s+am\s+female|मैं\s+महिला\s+हूँ|मैं\s+लड़की\s+हूँ)/i.test(cleaned)) {
    return { type: "set_speaker_gender", gender: "female" };
  }
  if (/(?:auto\s+speaker\s+gender|reset\s+gender)/i.test(lower)) {
    return { type: "set_speaker_gender", gender: "auto" };
  }

  // Notepad open / close
  if (/(?:close|hide|band|hatao)\s*(?:the\s*)?(?:notepad|notes)|(?:नोटपैड|नोट्स)\s*(?:बंद|हटाओ)/i.test(cleaned)) {
    return { type: "close_notes" };
  }
  if (/(?:open|show|kholo|dikhao)\s*(?:the\s*)?(?:my\s*)?(?:notepad|notes)|(?:नोटपैड|नोट्स)\s*(?:खोलो|दिखाओ)/i.test(cleaned)) {
    return { type: "open_notes" };
  }

  // Mini-browser open / close (never hijacks explicit Chrome/Edge!)
  if (/(?:close|hide|dismiss)\s+(?:the\s+)?(?:mini\s*)?(?:overlay\s+)?browser|(?:mini\s*)?browser\s+(?:band|hatao)|मिनी\s*(?:ब्राउज़र|ब्राउजर)\s*बंद/i.test(cleaned)) {
    return { type: "close_browser" };
  }
  if (/(?:open|show|launch)\s+(?:the\s+)?(?:mini\s*)?(?:overlay\s+)?browser|(?:mini\s*)?browser\s+(?:kholo|dikhao)|मिनी\s*(?:ब्राउज़र|ब्राउजर)\s*(?:खोलो|दिखाओ)/i.test(cleaned)) {
    return { type: "open_browser" };
  }

  // Memory commands
  const mRem = cleaned.match(/^(?:remember\s+that|yaad\s+rakhna\s+ki|ये\s+याद\s+रखो\s+कि)\s+(.+)$/i);
  if (mRem?.[1]) return { type: "memory_remember", content: mRem[1].trim() };
  const mFgt = cleaned.match(/^(?:forget\s+that|ye\s+bhool\s+jao\s+ki|ये\s+भूल\s+जाओ\s+कि)\s+(.+)$/i);
  if (mFgt?.[1]) return { type: "memory_forget", target: mFgt[1].trim() };
  if (/(?:what\s+do\s+you\s+remember|mere\s+baare\s+mein\s+kya\s+yaad|मेरे\s+बारे\s+में\s+क्या\s+याद)/i.test(cleaned)) {
    return { type: "memory_recall", query: cleaned };
  }

  // Natural show/watch video intent (auto-opens floating overlay Mini-Browser)
  if (!/(?:chrome|edge|firefox|external\s+browser|क्रोम|एज)/i.test(cleaned)) {
    const mVid = cleaned.match(/(?:show\s+me\s+(?:a\s+)?video(?:\s+about|\s+of)?|video\s+dikhao)\s*(.*)$/i);
    if (mVid) return { type: "search", query: mVid[1]?.trim() || cleaned };
  }

  return null;
}
