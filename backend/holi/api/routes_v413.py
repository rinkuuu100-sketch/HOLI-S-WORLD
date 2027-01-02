"""FastAPI Router — Holi v4.13.0 Discovery, Notes, Vision, Sentiment, Voice Identity/Triggers, Custom Instructions, Dictation & Screenshots."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from holi.control.discovery import discovery_search, fetch_safe_reader_preview
from holi.core.sentiment import analyze_sentiment_sync
from holi.grounding.capture import list_screenshots, smart_screenshot
from holi.voice.security import SpeakerGenderEstimator


class DiscoveryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    mode: str = "all"


class PinnedNoteRequest(BaseModel):
    title: str
    url: str
    domain: str = ""
    category: str = "web"
    snippet: str = ""


class VisionIdentifyRequest(BaseModel):
    image_b64: str = Field(..., min_length=16)
    question: str = "What do you see?"
    lang: str = "hinglish"
    speaker_gender: str = "auto"


class SentimentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)


class CustomInstructionsRequest(BaseModel):
    content: str = Field("", max_length=8000)
    mode: str = "replace"  # replace | append | clear


class DictationPolishRequest(BaseModel):
    raw_text: str = ""
    use_ai: bool = False
    active_app: str = ""


class ScreenshotRequest(BaseModel):
    scope: str = "fullscreen"
    target_title: str = ""
    region: dict[str, int] | None = None


def create_v413_router(ctx: Any) -> APIRouter:
    router = APIRouter()
    gender_estimator = SpeakerGenderEstimator()

    # Discovery & SSRF-Safe Reader Preview
    @router.post("/api/discovery/search")
    async def api_discovery_search(body: DiscoveryRequest) -> dict[str, Any]:
        return await discovery_search(body.query, mode=body.mode)

    @router.get("/api/discovery/reader")
    async def api_discovery_reader(url: str) -> dict[str, Any]:
        res = await fetch_safe_reader_preview(url)
        if not res.get("ok") and res.get("blocked"):
            raise HTTPException(status_code=403, detail=res.get("error", "Blocked URL"))
        return res

    # Pinned Notes (Mini-Browser)
    @router.get("/api/notes")
    async def api_list_notes(category: str = "") -> dict[str, Any]:
        return {"notes": ctx.storage.list_notes(category=category)}

    @router.post("/api/notes")
    async def api_add_note(body: PinnedNoteRequest) -> dict[str, Any]:
        note = ctx.storage.add_note(body.title, body.url, body.domain, body.category, body.snippet)
        ctx.drive_sync.schedule_debounced_sync()
        return {"ok": True, "note": note}

    @router.delete("/api/notes/{note_id}")
    async def api_delete_note(note_id: str) -> dict[str, Any]:
        ok = ctx.storage.delete_note(note_id)
        if ok:
            ctx.drive_sync.schedule_debounced_sync()
        return {"ok": ok}

    # Vision Identify (Auto-camera visual questions)
    @router.post("/api/vision/identify")
    async def api_vision_identify(body: VisionIdentifyRequest) -> dict[str, Any]:
        key = (ctx.config_store.config.providers.cloud_api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        persona = ctx.personality.build_unified_persona_block(
            speaker_gender=body.speaker_gender if body.speaker_gender != "auto" else ctx.config_store.config.speaker_gender_override
        )
        if not key:
            return {
                "ok": True,
                "provider": "offline_fallback",
                "answer": "Camera frame captured successfully, lekin cloud vision API key abhi set nahi hai. Settings -> AI & Models mein Gemini key add karein.",
            }
        try:
            import base64
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            raw_b64 = body.image_b64.split(",", 1)[1] if "," in body.image_b64 else body.image_b64
            img_bytes = base64.b64decode(raw_b64)
            client = genai.Client(api_key=key)
            prompt = f"{persona}\nAnswer this visual question naturally and concisely in {body.lang}: {body.question}"
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"), prompt],
            )
            return {"ok": True, "provider": "gemini:gemini-2.5-flash", "answer": (getattr(resp, "text", "") or "").strip()}
        except Exception as exc:
            return {"ok": False, "provider": "vision_error", "error": str(exc)[:240], "answer": "Vision analysis failed right now."}

    # Sentiment (on-demand, zero Live quota drain)
    @router.post("/api/sentiment/analyze")
    async def api_sentiment(body: SentimentRequest) -> dict[str, Any]:
        key = (ctx.config_store.config.providers.cloud_api_key or "").strip()
        return analyze_sentiment_sync(body.text, ei_engine=ctx.ei, api_key=key)

    # Voice Identity, Gender Override, Known Speakers & Snap/Clap Triggers
    @router.get("/api/voice/identity")
    async def api_voice_identity() -> dict[str, Any]:
        cfg = ctx.config_store.config
        return {
            "owner_name": cfg.owner_name,
            "owner_instructions": cfg.owner_instructions,
            "speaker_policy": cfg.speaker_policy,
            "speaker_gender_override": cfg.speaker_gender_override,
            "speaker_verification_enabled": cfg.speaker_verification_enabled,
            "speaker_threshold": cfg.speaker_threshold,
            "known_speakers": ctx.storage.list_known_speakers(),
            "stats": getattr(ctx.live_bridge, "voice_id_stats", {"blocked_audio_seconds": 0.0, "saved_cloud_turns": 0}),
        }

    @router.post("/api/voice/gender-override")
    async def api_gender_override(body: dict[str, Any]) -> dict[str, Any]:
        val = str(body.get("gender", "auto")).lower()
        if val not in {"auto", "male", "female"}:
            raise HTTPException(status_code=400, detail="gender must be auto, male, or female")
        ctx.config_store.apply_patch({"speaker_gender_override": val})
        gender_estimator.reset()
        await ctx.event_bus.publish("speaker_gender", {"gender": val, "source": "manual_override"})
        return {"ok": True, "speaker_gender_override": val}

    @router.post("/api/voice/owner-profile")
    async def api_owner_profile(body: dict[str, Any]) -> dict[str, Any]:
        patch: dict[str, Any] = {}
        for k in ("owner_name", "owner_instructions", "speaker_policy", "speaker_threshold", "speaker_verification_enabled"):
            if k in body:
                patch[k] = body[k]
        ctx.config_store.apply_patch(patch)
        ctx.refresh_config_dependents()
        return {"ok": True, "profile": patch}

    @router.get("/api/voice/speakers")
    async def api_list_speakers() -> dict[str, Any]:
        return {"speakers": ctx.storage.list_known_speakers()}

    @router.post("/api/voice/speakers")
    async def api_add_speaker(body: dict[str, Any]) -> dict[str, Any]:
        name = str(body.get("name", "")).strip()
        if not name:
            raise HTTPException(status_code=400, detail="Speaker name is required")
        spk = ctx.storage.save_known_speaker(
            name=name,
            relationship=str(body.get("relationship", "")),
            gender_hint=str(body.get("gender_hint", "auto")),
            custom_instructions=str(body.get("custom_instructions", "")),
            is_owner=bool(body.get("is_owner", False)),
            privacy_tier=str(body.get("privacy_tier", "guest")),
        )
        return {"ok": True, "speaker": spk}

    @router.delete("/api/voice/speakers/{speaker_id}")
    async def api_del_speaker(speaker_id: str) -> dict[str, Any]:
        return {"ok": ctx.storage.delete_known_speaker(speaker_id)}

    @router.get("/api/voice/stats")
    async def api_voice_stats() -> dict[str, Any]:
        return getattr(ctx.live_bridge, "voice_id_stats", {"blocked_audio_seconds": 0.0, "saved_cloud_turns": 0})

    @router.get("/api/voice/sound-triggers")
    async def api_get_sound_triggers() -> dict[str, Any]:
        cfg = ctx.config_store.config
        return {
            "enabled": cfg.sound_triggers_enabled,
            "sensitivity": cfg.sound_trigger_sensitivity,
            "cooldown_ms": cfg.sound_trigger_cooldown_ms,
            "double_only": cfg.sound_trigger_double_only,
            "mappings": cfg.sound_trigger_mappings,
        }

    @router.post("/api/voice/sound-triggers")
    async def api_set_sound_triggers(body: dict[str, Any]) -> dict[str, Any]:
        patch = {}
        mapping = {"enabled": "sound_triggers_enabled", "sensitivity": "sound_trigger_sensitivity", "cooldown_ms": "sound_trigger_cooldown_ms", "double_only": "sound_trigger_double_only", "mappings": "sound_trigger_mappings"}
        for src, dst in mapping.items():
            if src in body:
                patch[dst] = body[src]
        ctx.config_store.apply_patch(patch)
        return {"ok": True, "updated": patch}

    # Persistent Custom Instructions (UI + Voice + SQLite mirror + Drive sync)
    @router.get("/api/settings/custom-instructions")
    async def api_get_custom_instructions() -> dict[str, Any]:
        val = ctx.config_store.config.custom_instructions or ctx.storage.get_user_instruction("custom_instructions", "")
        return {"ok": True, "content": val, "length": len(val)}

    @router.post("/api/settings/custom-instructions")
    async def api_set_custom_instructions(body: CustomInstructionsRequest) -> dict[str, Any]:
        before = ctx.config_store.config.custom_instructions or ""
        mode = (body.mode or "replace").lower()
        if mode == "clear":
            new_val = ""
        elif mode == "append" and before.strip():
            new_val = (before.rstrip() + "\n" + body.content.strip())[:8000]
        else:
            new_val = (body.content or "").strip()[:8000]
        ctx.undo_hub.record("settings", "Updated Custom Instructions", {"custom_instructions": before}, {"custom_instructions": new_val})
        ctx.config_store.apply_patch({"custom_instructions": new_val})
        ctx.storage.set_user_instruction("custom_instructions", new_val)
        ctx.drive_sync.schedule_debounced_sync()
        return {"ok": True, "content": new_val, "length": len(new_val)}

    # Wispr Flow-Style Smart Voice Dictation
    @router.post("/api/dictation/polish")
    async def api_dictation_polish(body: DictationPolishRequest) -> dict[str, Any]:
        key = (ctx.config_store.config.providers.cloud_api_key or "").strip() if body.use_ai else ""
        return ctx.dictation.polish(body.raw_text, use_ai=body.use_ai, api_key=key, active_app=body.active_app)

    @router.get("/api/dictation/dictionary")
    async def api_list_dict() -> dict[str, Any]:
        return {"entries": ctx.dictation.list_dictionary()}

    @router.post("/api/dictation/dictionary")
    async def api_add_dict(body: dict[str, Any]) -> dict[str, Any]:
        entry = ctx.dictation.add_dictionary_term(str(body.get("spoken_term", "")), str(body.get("replacement", "")))
        return {"ok": True, "entry": entry}

    # Voice-Controlled Smart Screenshot
    @router.post("/api/capture/screenshot")
    async def api_smart_screenshot(body: ScreenshotRequest) -> dict[str, Any]:
        cfg = ctx.config_store.config
        return smart_screenshot(
            scope=body.scope,
            target_title=body.target_title,
            output_dir=cfg.screenshot_dir,
            region=body.region,
            allow_synthetic=True,
        )

    @router.get("/api/capture/screenshots")
    async def api_list_screenshots() -> dict[str, Any]:
        return {"screenshots": list_screenshots(ctx.config_store.config.screenshot_dir)}

    # Offline Voice Fallback status
    @router.get("/api/voice/offline-status")
    async def api_offline_voice_status() -> dict[str, Any]:
        return {
            "mode": ctx.config_store.config.offline_voice_mode,
            "zero_install_sapi": True,
            "note": "Level 1 uses built-in Windows SAPI/OneCore TTS & local command parser with zero extra installs. Level 2 (faster-whisper / Piper) is optional.",
        }

    # Truthful UI Control Ack loop
    @router.post("/api/ui-control/ack")
    async def api_ui_control_ack(body: dict[str, Any]) -> dict[str, Any]:
        await ctx.event_bus.publish("ui_control_ack", body)
        return {"ok": True, "ack": body}

    return router
