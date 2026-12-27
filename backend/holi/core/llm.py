"""Multi-provider LLM/VLM client supporting Fast Local Edge + Slow Cloud VLM + Offline Demo."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from holi.core.config import HoliConfig


class LLMResponse:
    def __init__(self, text: str, model_used: str, tier: str, raw: dict[str, Any] | None = None) -> None:
        self.text = text
        self.model_used = model_used
        self.tier = tier  # "fast_local" | "slow_cloud" | "offline_demo"
        self.raw = raw or {}


class UnifiedLLMClient:
    """Routes reasoning requests to Ollama/local edge, Gemini, OpenAI, Anthropic, or offline demo."""

    def __init__(self, config: HoliConfig) -> None:
        self.config = config

    def update_config(self, config: HoliConfig) -> None:
        self.config = config

    def has_cloud_key(self) -> bool:
        p = self.config.providers
        return p.cloud_provider != "none" and bool(p.cloud_api_key.strip())

    def has_local_endpoint(self) -> bool:
        p = self.config.providers
        return p.local_enabled and bool(p.local_base_url.strip())

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        prefer_local: bool = False,
        image_b64: str | None = None,
    ) -> tuple[dict[str, Any] | None, LLMResponse]:
        """Try preferred provider and return parsed JSON object if valid."""
        resp = await self.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            prefer_local=prefer_local,
            image_b64=image_b64,
        )
        parsed = extract_json_object(resp.text)
        return parsed, resp

    async def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        prefer_local: bool = False,
        image_b64: str | None = None,
    ) -> LLMResponse:
        # 1. Local edge model (Mano-P fast-system style)
        if prefer_local and self.has_local_endpoint():
            try:
                return await self._call_openai_compat(
                    base_url=self.config.providers.local_base_url,
                    api_key=self.config.providers.local_api_key or "ollama",
                    model=self.config.providers.local_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    image_b64=image_b64,
                    tier="fast_local",
                )
            except Exception:
                pass

        # 2. Cloud VLM (Slow system / complex reasoning)
        if self.has_cloud_key():
            p = self.config.providers
            try:
                if p.cloud_provider == "gemini":
                    return await self._call_gemini(
                        api_key=p.cloud_api_key,
                        model=p.cloud_model,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        image_b64=image_b64,
                    )
                if p.cloud_provider == "anthropic":
                    return await self._call_anthropic(
                        api_key=p.cloud_api_key,
                        model=p.cloud_model,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        image_b64=image_b64,
                    )
                base_url = p.cloud_base_url or "https://api.openai.com/v1"
                return await self._call_openai_compat(
                    base_url=base_url,
                    api_key=p.cloud_api_key,
                    model=p.cloud_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    image_b64=image_b64,
                    tier="slow_cloud",
                )
            except Exception as exc:
                return LLMResponse(
                    text=json.dumps({"fallback": True, "error": str(exc)}),
                    model_used="offline-fallback",
                    tier="offline_demo",
                )

        # 3. Fallback local if not preferred earlier
        if not prefer_local and self.has_local_endpoint():
            try:
                return await self._call_openai_compat(
                    base_url=self.config.providers.local_base_url,
                    api_key=self.config.providers.local_api_key or "ollama",
                    model=self.config.providers.local_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    image_b64=image_b64,
                    tier="fast_local",
                )
            except Exception:
                pass

        return LLMResponse(text="", model_used="offline-demo", tier="offline_demo")

    async def _call_openai_compat(
        self,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None,
        tier: str,
    ) -> LLMResponse:
        url = base_url.rstrip("/") + "/chat/completions"
        user_content: Any = user_prompt
        if image_b64:
            user_content = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
            ]
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.1,
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=35.0) as client:
            r = await client.post(url, json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        text = data["choices"][0]["message"]["content"]
        return LLMResponse(text=text, model_used=model, tier=tier, raw=data)

    async def _call_gemini(
        self,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None,
    ) -> LLMResponse:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        parts: list[dict[str, Any]] = [{"text": f"{system_prompt}\n\n{user_prompt}"}]
        if image_b64:
            parts.append({"inline_data": {"mime_type": "image/png", "data": image_b64}})
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.1},
        }
        async with httpx.AsyncClient(timeout=35.0) as client:
            r = await client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return LLMResponse(text=text, model_used=model, tier="slow_cloud", raw=data)

    async def _call_anthropic(
        self,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None,
    ) -> LLMResponse:
        url = "https://api.anthropic.com/v1/messages"
        content: list[dict[str, Any]] = []
        if image_b64:
            content.append(
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": "image/png", "data": image_b64},
                }
            )
        content.append({"type": "text", "text": user_prompt})
        payload = {
            "model": model,
            "max_tokens": 1200,
            "system": system_prompt,
            "messages": [{"role": "user", "content": content}],
        }
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=35.0) as client:
            r = await client.post(url, json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        text = "".join(block.get("text", "") for block in data.get("content", []))
        return LLMResponse(text=text, model_used=model, tier="slow_cloud", raw=data)


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Safely extract first JSON object from model output (handles fenced code blocks)."""
    if not text:
        return None
    stripped = text.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            return obj if isinstance(obj, dict) else None
        except Exception:
            pass
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, flags=re.DOTALL)
    if fenced:
        try:
            obj = json.loads(fenced.group(1))
            return obj if isinstance(obj, dict) else None
        except Exception:
            pass
    brace = re.search(r"(\{.*\})", stripped, flags=re.DOTALL)
    if brace:
        try:
            obj = json.loads(brace.group(1))
            return obj if isinstance(obj, dict) else None
        except Exception:
            pass
    return None
