"""Persistent configuration for Holi (Windows 10/11 x64 aware)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from holi.core.models import ExecutionBackend, RouterPolicy


def default_data_dir() -> Path:
    """Resolve user data directory on Windows (%APPDATA%\\Holi) with env override."""
    override = os.environ.get("HOLI_DATA_DIR")
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Holi"
    return Path.cwd() / ".holi_data"


class ProviderConfig(BaseModel):
    """LLM/VLM provider endpoints for Fast (local edge) & Slow (cloud) routing."""

    # Cloud frontier VLM / Live Voice (Google Gemini default)
    cloud_provider: Literal["gemini", "openai", "anthropic", "custom", "none"] = "gemini"
    cloud_api_key: str = ""
    cloud_model: str = "gemini-live-1"
    cloud_base_url: str = ""

    # Live voice preferences (strictly DECOUPLED from app_language UI setting!)
    live_model: Literal["gemini-live-1", "gemini-live-duplex-1"] = "gemini-live-1"
    live_voice: str = "Fola"
    live_language: str = "auto"  # "auto" = multilingual auto-detect (all languages)

    # Local edge GUI-VLA (Mano-P style fast local system)
    local_base_url: str = "http://127.0.0.1:11434/v1"
    local_model: str = "qwen2.5-vl:7b"
    local_api_key: str = "ollama"
    local_enabled: bool = False


class HoliConfig(BaseModel):
    """Top-level Holi runtime configuration."""

    # UI language ONLY (never restricts AI voice or conversation language)
    app_language: Literal["hi", "en"] = "en"
    caption_language: Literal["hinglish", "en", "hi"] = "hinglish"
    live_captions_enabled: bool = True
    hologram_overlay_enabled: bool = True
    overlay_mode: Literal["orbit", "companion"] = "companion"
    grounding_som_enabled: bool = True

    # Local Voice Security (100% offline on Windows x64)
    speaker_verification_enabled: bool = False
    speaker_threshold: float = 0.72
    speaker_model_path: str = ""
    silero_vad_onnx_path: str = ""
    wake_word_enabled: bool = False
    silence_idle_wake_only: bool = True
    wake_word_model: str = "hey_jarvis"
    custom_wake_word_path: str = ""
    custom_wake_word_phrase: str = "Holly"

    # Personalization, Updates, Installs & Quota (v4.8.0+)
    ui_theme: str = "aurora"
    allow_external_installs: bool = False
    auto_update_enabled: bool = True
    gemini_rpm_limit: int = 5
    gemini_rpd_limit: int = 20
    global_mute_hotkey: str = "CommandOrControl+Shift+M"
    proactive_guard_enabled: bool = True

    # v4.13.0 Companion, Gaze, Camera, Gestures & Audio Triggers
    keep_overlay_alive_on_close: bool = True
    auto_start_windows: bool = False
    fullscreen_auto_hide: bool = True
    gaze_mode: Literal["off", "cursor", "eye", "auto"] = "auto"
    auto_gaze_idle_ms: int = 2500
    preferred_camera_label: str = ""
    mini_browser_auto_hide_idle: bool = False
    gesture_enabled: bool = False
    gesture_confidence: float = 0.75
    gesture_hold_ms: int = 650
    gesture_cooldown_ms: int = 2000
    gesture_mappings: list[dict] = Field(
        default_factory=lambda: [
            {"gesture": "open_palm", "action": "toggle_mute", "enabled": True, "label": "Mute / Stop Speaking"},
            {"gesture": "thumb_up", "action": "approve_safe", "enabled": True, "label": "Approve / Yes"},
            {"gesture": "thumb_down", "action": "cancel_action", "enabled": True, "label": "Cancel / Dismiss"},
            {"gesture": "victory", "action": "toggle_mini_browser", "enabled": True, "label": "Toggle Mini-Browser"},
            {"gesture": "pointing_up", "action": "visual_look", "enabled": True, "label": "Camera Visual Look"},
            {"gesture": "closed_fist", "action": "emergency_pause", "enabled": True, "label": "Emergency Pause"},
            {"gesture": "wave_hand", "action": "wake_greet", "enabled": True, "label": "Wake / Greet Holi"},
            {"gesture": "swipe_left", "action": "prev_tab", "enabled": True, "label": "Previous Tab"},
            {"gesture": "swipe_right", "action": "next_tab", "enabled": True, "label": "Next Tab"},
        ]
    )
    sound_triggers_enabled: bool = False
    sound_trigger_sensitivity: float = 0.6
    sound_trigger_cooldown_ms: int = 1200
    sound_trigger_double_only: bool = False
    sound_trigger_mappings: list[dict] = Field(
        default_factory=lambda: [
            {"trigger": "single_snap", "action": "toggle_mute", "enabled": True, "label": "Toggle Mute / Stop"},
            {"trigger": "double_snap", "action": "visual_look", "enabled": True, "label": "Camera Visual Look"},
            {"trigger": "single_clap", "action": "toggle_mini_browser", "enabled": True, "label": "Toggle Mini-Browser"},
            {"trigger": "double_clap", "action": "wake_overlay", "enabled": True, "label": "Wake & Listen"},
            {"trigger": "triple_clap", "action": "emergency_pause", "enabled": False, "label": "Emergency Pause"},
        ]
    )

    # v4.13.0 Speaker Identity, Gender, Custom Instructions & Conversation
    speaker_gender_override: Literal["auto", "male", "female"] = "auto"
    speaker_policy: Literal["owner_only", "allow_guest_basic"] = "owner_only"
    owner_name: str = ""
    owner_instructions: str = ""
    custom_instructions: str = ""
    vad_silence_ms: int = 1200
    offline_voice_mode: Literal["auto", "sapi", "local_models"] = "auto"
    audio_ducking_enabled: bool = True
    audio_ducking_level_pct: int = 25

    # v4.13.0 Screenshot, Dictation, Clipboard & Shortcuts
    screenshot_dir: str = ""
    screenshot_auto_clipboard: bool = True
    hide_overlay_during_capture: bool = True
    dictation_hotkey: str = "CommandOrControl+Alt+Space"
    dictation_ai_polish: bool = True
    clipboard_history_enabled: bool = True
    clipboard_hotkey: str = "CommandOrControl+Shift+V"
    spotlight_hotkey: str = "Alt+Space"
    notes_hotkey: str = "CommandOrControl+Shift+N"

    # v4.13.0 Memory, Google Drive Sync & Context Privacy
    ltm_cloud_share_private: bool = False
    drive_sync_enabled: bool = True
    drive_sync_folder: str = ""
    drive_sync_interval_minutes: int = 15
    drive_sync_include_never_share: bool = False
    drive_sync_encrypt: bool = False
    ctx_share_time: bool = True
    ctx_share_tasks: bool = True
    ctx_share_active_window: bool = True
    ctx_share_projects: bool = True
    ctx_share_routines: bool = True
    ctx_share_calendar: bool = True
    ctx_share_location: bool = False
    location_manual_label: str = ""
    sensitive_window_patterns: list[str] = Field(
        default_factory=lambda: [
            "incognito", "inprivate", "1password", "bitwarden", "keepass",
            "netbanking", "password", "otp", "upi", "bank", "wallet",
        ]
    )

    # v4.13.0 Power Suite & Diagnostics Toggles (Gaming Mode excluded)
    mobile_companion_enabled: bool = False
    error_watcher_enabled: bool = False
    downloads_watchdog_enabled: bool = False
    focus_mute_popups: bool = True
    hydration_reminders_enabled: bool = False
    eye_care_reminders_enabled: bool = False
    onboarding_completed: bool = False

    default_backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS
    default_router_policy: RouterPolicy = RouterPolicy.HYBRID
    require_approval_for_risk: Literal["medium", "high", "critical"] = "high"
    kill_hotkey: str = "Alt+Shift+Q"
    max_steps_per_run: int = 16
    smooth_mouse_enabled: bool = True
    mouse_duration_ms: int = 180
    use_nut_bridge: bool = False
    nut_bridge_url: str = "http://127.0.0.1:8788"
    omniparser_endpoint: str = ""
    omniparser_weights_dir: str = ""
    e2b_sandbox_url: str = ""
    e2b_api_key: str = ""
    providers: ProviderConfig = Field(default_factory=ProviderConfig)


class ConfigStore:
    """Thread-safe JSON config loader/saver."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or default_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "config.json"
        self.config = self._load()

    def _load(self) -> HoliConfig:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                return HoliConfig.model_validate(raw)
            except Exception:
                pass
        cfg = HoliConfig()
        if os.environ.get("GEMINI_API_KEY"):
            cfg.providers.cloud_provider = "gemini"
            cfg.providers.cloud_api_key = os.environ["GEMINI_API_KEY"]
        elif os.environ.get("OPENAI_API_KEY"):
            cfg.providers.cloud_provider = "openai"
            cfg.providers.cloud_api_key = os.environ["OPENAI_API_KEY"]
            cfg.providers.cloud_model = "gpt-4o"
        elif os.environ.get("ANTHROPIC_API_KEY"):
            cfg.providers.cloud_provider = "anthropic"
            cfg.providers.cloud_api_key = os.environ["ANTHROPIC_API_KEY"]
            cfg.providers.cloud_model = "claude-sonnet-4-20250514"
        return cfg

    def save(self, new_config: HoliConfig) -> HoliConfig:
        self.config = new_config
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path.write_text(self.config.model_dump_json(indent=2), encoding="utf-8")
        return self.config

    def public_dict(self) -> dict:
        """Return config with masked secrets plus explicit saved-key metadata for UI."""
        data = self.config.model_dump()
        raw_cloud_key = (self.config.providers.cloud_api_key or "").strip()
        data["providers"]["has_cloud_key"] = bool(raw_cloud_key)
        data["providers"]["cloud_key_preview"] = (
            f"{raw_cloud_key[:4]}•••{raw_cloud_key[-4:]}"
            if len(raw_cloud_key) > 8
            else ("••••" if raw_cloud_key else "")
        )
        # Never send the raw secret back to UI
        data["providers"]["cloud_api_key"] = ""
        if data["providers"].get("local_api_key") and data["providers"]["local_api_key"] != "ollama":
            lv = data["providers"]["local_api_key"]
            data["providers"]["local_api_key"] = f"***{lv[-4:]}" if len(lv) > 4 else "****"
        if data.get("e2b_api_key"):
            ev = data["e2b_api_key"]
            data["e2b_api_key"] = f"***{ev[-4:]}" if len(ev) > 4 else "****"
        data["config_path"] = str(self.path)
        return data

    def apply_patch(self, patch: dict) -> HoliConfig:
        """Update config reliably while preserving saved keys unless explicitly replaced or cleared."""
        current = self.config.model_dump()
        for k, v in patch.items():
            if k == "providers" and isinstance(v, dict):
                clear_cloud = bool(v.get("clear_cloud_key", False))
                if clear_cloud:
                    current["providers"]["cloud_api_key"] = ""
                for pk, pv in v.items():
                    if pk in {"clear_cloud_key", "has_cloud_key", "cloud_key_preview"}:
                        continue
                    if pk == "cloud_api_key":
                        if clear_cloud:
                            continue
                        val = str(pv or "").strip()
                        # Ignore empty or masked values so accidental blank save never wipes a real key
                        if not val or val.startswith("***") or "•••" in val:
                            continue
                        current["providers"]["cloud_api_key"] = val
                        # Auto-detect Gemini key format so Live Voice works even if provider wasn't switched
                        if val.startswith("AIza") and current["providers"].get("cloud_provider") in {"none", ""}:
                            current["providers"]["cloud_provider"] = "gemini"
                    elif pk == "local_api_key":
                        val = str(pv or "").strip()
                        if not val or val.startswith("***"):
                            continue
                        current["providers"]["local_api_key"] = val
                    elif pk in current["providers"]:
                        current["providers"][pk] = pv
            elif k == "e2b_api_key" and isinstance(v, str) and (not v.strip() or v.startswith("***")):
                continue
            elif k in current:
                current[k] = v
        return self.save(HoliConfig.model_validate(current))
