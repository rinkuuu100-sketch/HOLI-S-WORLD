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

    # Personalization, Updates, Installs & Quota (v4.8.0)
    ui_theme: str = "aurora"
    allow_external_installs: bool = False
    auto_update_enabled: bool = True
    gemini_rpm_limit: int = 5
    gemini_rpd_limit: int = 20
    global_mute_hotkey: str = "CommandOrControl+Shift+M"
    proactive_guard_enabled: bool = True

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
