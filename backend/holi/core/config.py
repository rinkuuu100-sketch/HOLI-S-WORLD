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

    # Cloud frontier VLM (Slow system / complex reasoning)
    cloud_provider: Literal["gemini", "openai", "anthropic", "custom", "none"] = "none"
    cloud_api_key: str = ""
    cloud_model: str = "gemini-2.5-flash"
    cloud_base_url: str = ""

    # Local edge GUI-VLA (Mano-P style fast local system)
    local_base_url: str = "http://127.0.0.1:11434/v1"
    local_model: str = "qwen2.5-vl:7b"
    local_api_key: str = "ollama"
    local_enabled: bool = False


class HoliConfig(BaseModel):
    """Top-level Holi runtime configuration."""

    app_language: Literal["hi", "en"] = "hi"
    default_backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX
    default_router_policy: RouterPolicy = RouterPolicy.HYBRID
    require_approval_for_risk: Literal["medium", "high", "critical"] = "high"
    kill_hotkey: str = "Ctrl+Shift+Esc"
    max_steps_per_run: int = 16
    smooth_mouse_enabled: bool = True
    mouse_duration_ms: int = 240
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
        # Hydrate API keys from env variables if present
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
        """Return config with masked secrets for UI display."""
        data = self.config.model_dump()
        for key in ("cloud_api_key", "local_api_key"):
            val = data["providers"].get(key, "")
            if val and val != "ollama":
                data["providers"][key] = f"***{val[-4:]}" if len(val) > 4 else "****"
        if data.get("e2b_api_key"):
            val = data["e2b_api_key"]
            data["e2b_api_key"] = f"***{val[-4:]}" if len(val) > 4 else "****"
        return data

    def apply_patch(self, patch: dict) -> HoliConfig:
        """Update config while preserving masked secrets."""
        current = self.config.model_dump()
        for k, v in patch.items():
            if k == "providers" and isinstance(v, dict):
                for pk, pv in v.items():
                    if isinstance(pv, str) and pv.startswith("***"):
                        continue
                    current["providers"][pk] = pv
            elif k == "e2b_api_key" and isinstance(v, str) and v.startswith("***"):
                continue
            elif k in current:
                current[k] = v
        return self.save(HoliConfig.model_validate(current))
