"""On-demand Sentiment Analysis adapted for Holi v4.13.0 (Gemini + offline local fallback, zero Live quota drain)."""

from __future__ import annotations

import json
import os
from typing import Any


def analyze_sentiment_sync(text: str, ei_engine: Any = None, api_key: str = "") -> dict[str, Any]:
    """Run EI heuristic first; optionally refine on-demand via Gemini without touching Live rate limiter."""
    local = ei_engine.analyze_text(text) if ei_engine else {"mood_label": "neutral", "confidence": 0.4, "probs": {}, "support_mode": "balanced"}
    key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key or not (text or "").strip():
        return {"ok": True, "provider": "local_probabilistic", **local}
    try:
        from google import genai  # type: ignore

        model = os.environ.get("HOLI_SENTIMENT_MODEL", "gemini-2.5-flash")
        client = genai.Client(api_key=key)
        prompt = (
            "Classify the tentative emotional tone of this message into JSON with keys "
            "mood_label (one of excited,happy,calm,neutral,frustrated,sad,confused,curious,stressed,tired), "
            "confidence (0..0.9), valence (-1..1), energy (0..1), support_mode (listen|solve|balanced), sarcasm (bool). "
            f"Message: {text[:1200]}"
        )
        resp = client.models.generate_content(model=model, contents=prompt)
        raw = (getattr(resp, "text", "") or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`").removeprefix("json").strip()
        parsed = json.loads(raw)
        return {
            "ok": True,
            "provider": f"gemini:{model}",
            **local,
            "mood_label": parsed.get("mood_label", local.get("mood_label")),
            "confidence": min(0.92, float(parsed.get("confidence", local.get("confidence", 0.5)))),
            "valence": float(parsed.get("valence", local.get("valence", 0.0))),
            "energy": float(parsed.get("energy", local.get("energy", 0.5))),
            "support_mode": parsed.get("support_mode", local.get("support_mode", "balanced")),
        }
    except Exception as exc:
        return {"ok": True, "provider": "local_fallback", "note": str(exc)[:120], **local}
