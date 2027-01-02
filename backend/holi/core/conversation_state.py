"""Natural Conversational Intelligence — subject/referent tracker, mode switching, pacing, anti-repetition, and barge-in markers."""

from __future__ import annotations

import re
from collections import deque
from typing import Any


class ConversationStateTracker:
    """Tracks active topic, unresolved referents, speaking mode, pacing, and recent openers."""

    def __init__(self) -> None:
        self.active_subject: str = ""
        self.last_entities: list[str] = []
        self.last_urls_or_files: list[str] = []
        self.open_question: str = ""
        self.current_mode: str = "discuss"  # listen | discuss | explain | act
        self.last_language: str = "hinglish"
        self.recent_openers: deque[str] = deque(maxlen=12)
        self.interrupted_last: bool = False

    def detect_mode(self, text: str) -> str:
        low = (text or "").lower()
        if any(p in low for p in ("bas sun lo", "just listen", "venting", "बस सुन लो")):
            return "listen"
        if any(p in low for p in ("open ", "close ", "kholo", "band karo", "screenshot", "click", "type", "save note", "set ", "toggle", "turn on", "turn off", "चालू", "बंद")):
            return "act"
        if any(p in low for p in ("explain", "samjhao", "kaise", "why", "how does", "step by step", "समझाओ", "कैसे")):
            return "explain"
        return "discuss"

    def detect_language(self, text: str) -> str:
        if re.search(r"[\u0900-\u097F]", text or ""):
            return "hi"
        low = (text or "").lower()
        if any(w in low for w in ("kya", "kaise", "hai", "haan", "nahi", "karo", "mera", "mujhe", "batao", "kholo", "band")):
            return "hinglish"
        return "en"

    def compute_pacing(self, ei_state: dict[str, Any] | None = None) -> str:
        mood = (ei_state or {}).get("mood_label", "neutral")
        if self.current_mode == "explain" or mood in {"sad", "stressed", "confused", "tired"}:
            return "slow_gentle"
        if self.current_mode == "act":
            return "crisp_fast"
        return "balanced"

    def observe_user_turn(self, text: str) -> dict[str, Any]:
        raw = (text or "").strip()
        self.current_mode = self.detect_mode(raw)
        self.last_language = self.detect_language(raw)
        urls = re.findall(r"https?://\S+", raw)
        if urls:
            self.last_urls_or_files = urls[-5:]
        words = [w.strip(".,?!'\"") for w in raw.split() if len(w) > 3]
        if words and not any(r in raw.lower() for r in ("uska", "uski", "woh", "it", "that", "next", "aur")):
            self.active_subject = " ".join(words[:4])
            self.last_entities = words[:6]
        return {
            "mode": self.current_mode,
            "language": self.last_language,
            "active_subject": self.active_subject,
        }

    def observe_assistant_turn(self, text: str, interrupted: bool = False) -> None:
        self.interrupted_last = interrupted
        raw = (text or "").strip()
        if not raw:
            return
        opener = " ".join(raw.split()[:5]).lower()
        if opener:
            self.recent_openers.append(opener)
        if raw.endswith("?"):
            self.open_question = raw.split(".")[-1].strip()
        else:
            self.open_question = ""

    def is_repetitive_opener(self, text: str) -> bool:
        opener = " ".join((text or "").strip().split()[:5]).lower()
        return bool(opener) and opener in self.recent_openers

    def build_prompt_cue(self, ei_state: dict[str, Any] | None = None) -> str:
        pacing = self.compute_pacing(ei_state)
        lines = [
            "[CONVERSATIONAL STATE]",
            f"- Mode: {self.current_mode} | Language-lock: {self.last_language} | Pacing: {pacing}",
        ]
        if self.active_subject:
            lines.append(f"- Ongoing subject: {self.active_subject}")
        if self.interrupted_last:
            lines.append("- Previous response was interrupted by user — continue smoothly from the user's new thought without repeating.")
        if self.recent_openers:
            lines.append("- Avoid repeating these recent openers: " + " | ".join(list(self.recent_openers)[-4:]))
        return "\n".join(lines) + "\n"
