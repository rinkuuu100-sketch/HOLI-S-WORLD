"""
Gemini Live 1 (`gemini-live-1`) Live Interactions API (v1beta) Voice + Vision + PC Control Proxy.

Supports:
  - Full-turn conversational audio (16 kHz PCM in -> 24 kHz PCM out) with natural barge-in
  - 70+ languages including Hindi, Hinglish, and English (auto-detection)
  - Live 1 FPS Windows screen vision (so Holi can see tabs, buttons, text before clicking)
  - Real-time tool execution (`function_call` -> local Windows x64 PC actions -> `function_result`)
  - `mode: "immediate"` text barge-in
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

import httpx
from fastapi import WebSocket, WebSocketDisconnect

from holi.control.pc_actions import LIVE_PC_TOOL_DECLARATIONS, LivePCActionExecutor, capture_jpeg_b64
from holi.core.models import ExecutionBackend

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_LIVE_WS_URL = "wss://generativelanguage.googleapis.com/v1beta/interactions/live"
DEFAULT_LIVE_MODEL = "gemini-live-1"
DEFAULT_VOICE = "Fola"

HOLI_LIVE_SYSTEM_INSTRUCTION = (
    "You are Holi (होली), a friendly, super-fast, live voice AI assistant living on the user's Windows 10/11 64-bit PC. "
    "Talk naturally, warmly, and concisely in the exact language the user speaks (usually Hindi, Hinglish, or English). "
    "You have real tools to control the user's PC immediately: open/close/reopen/switch browser tabs, copy current URL/link, "
    "copy/paste text, type Hindi or English text, press hotkeys, click normalized screen coordinates (0-1000), scroll, "
    "open apps/URLs, search Google/YouTube, control windows, read clipboard, and run safe PowerShell commands. "
    "Whenever the user asks you to do something on their PC, CALL the appropriate tool right away and then briefly confirm "
    "in voice what you did (1 short sentence). If you can see their screen video frames, use them to click accurately."
)


def build_live_interaction_payload(
    voice: str = DEFAULT_VOICE,
    language: str = "hi-IN",
    thinking_level: str = "low",
) -> dict[str, Any]:
    """Construct validated Live Interactions API (v1beta) create payload."""
    level = thinking_level.lower()
    if level not in {"minimal", "low", "medium", "high"}:
        level = "low"
    return {
        "model": DEFAULT_LIVE_MODEL,
        "store": False,
        "system_instruction": HOLI_LIVE_SYSTEM_INSTRUCTION,
        "tools": [*LIVE_PC_TOOL_DECLARATIONS, {"type": "google_search"}],
        "generation_config": {
            "thinking_level": level,
            "speech_config": [{"voice": voice or DEFAULT_VOICE, "language": language or "hi-IN"}],
        },
        "audio_config": {
            "input_stream": "audio/pcm;rate=16000",
            "vad_mode": "auto",
        },
    }


async def create_live_interaction(
    api_key: str,
    voice: str = DEFAULT_VOICE,
    language: str = "hi-IN",
    thinking_level: str = "low",
    mint_auth_token: bool = True,
) -> dict[str, Any]:
    """Create a `gemini-live-1` Live Interaction and optionally mint an ephemeral WebRTC token."""
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    payload = build_live_interaction_payload(voice=voice, language=language, thinking_level=thinking_level)
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(f"{GEMINI_API_BASE}/interactions", headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
        interaction_id = data.get("id")
        if not interaction_id:
            raise RuntimeError(f"Gemini Live interaction missing id: {data}")

        result: dict[str, Any] = {
            "interaction_id": interaction_id,
            "model": DEFAULT_LIVE_MODEL,
            "voice": voice or DEFAULT_VOICE,
            "language": language or "hi-IN",
        }
        if mint_auth_token:
            tr = await client.post(
                f"{GEMINI_API_BASE}/interactions/{interaction_id}/auth_tokens",
                headers=headers,
                json={},
            )
            tr.raise_for_status()
            tdata = tr.json()
            result["auth_token"] = tdata.get("auth_token") or tdata.get("name")
        return result


def _is_tiny_zero_pcm(b64_data: str) -> bool:
    """Filter empty or <=4-byte all-zero leading 24 kHz PCM chunks (gemini-live-api-dev best practice)."""
    if not b64_data:
        return True
    try:
        raw = base64.b64decode(b64_data)
        return len(raw) <= 4 and all(b == 0 for b in raw)
    except Exception:
        return False


class LiveVoiceBridge:
    """Proxies Electron mic/screen/text <-> Gemini Live 1 WS while executing PC tools locally."""

    def __init__(self, pc_executor: LivePCActionExecutor) -> None:
        self.pc_executor = pc_executor

    async def handle_client_ws(
        self,
        client_ws: WebSocket,
        api_key: str,
        voice: str = DEFAULT_VOICE,
        language: str = "hi-IN",
        backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS,
        share_screen: bool = False,
    ) -> None:
        import websockets

        if not api_key.strip():
            await client_ws.send_json(
                {
                    "type": "error",
                    "code": "missing_api_key",
                    "message": "Gemini API key not configured. Add your key in Holi Settings or use Quick Voice mode.",
                }
            )
            await client_ws.close(code=1008)
            return

        # 1. Create interaction (Live Interactions v1beta)
        try:
            session_info = await create_live_interaction(
                api_key=api_key,
                voice=voice,
                language=language,
                thinking_level="low",
                mint_auth_token=False,
            )
        except Exception as exc:
            await client_ws.send_json({"type": "error", "code": "create_failed", "message": str(exc)})
            await client_ws.close(code=1011)
            return

        interaction_id = session_info["interaction_id"]
        ws_url = f"{GEMINI_LIVE_WS_URL}?api_version=v1beta"
        headers = {"x-goog-api-key": api_key}

        stop_event = asyncio.Event()
        screen_enabled = {"on": share_screen}
        current_backend = {"value": backend}

        await client_ws.send_json(
            {
                "type": "session_starting",
                "interaction_id": interaction_id,
                "model": DEFAULT_LIVE_MODEL,
                "voice": voice,
                "language": language,
            }
        )

        try:
            async with websockets.connect(ws_url, additional_headers=headers, max_size=8 * 1024 * 1024) as gws:
                # Connect to the created Live Interaction
                await gws.send(
                    json.dumps(
                        {
                            "event_type": "interaction.connect",
                            "interaction_id": interaction_id,
                        }
                    )
                )

                async def client_to_gemini() -> None:
                    try:
                        while not stop_event.is_set():
                            msg_text = await client_ws.receive_text()
                            msg = json.loads(msg_text)
                            mtype = msg.get("type", "")

                            if mtype == "audio":
                                data = msg.get("data", "")
                                if data:
                                    await gws.send(json.dumps({"event_type": "input.audio.append", "data": data}))
                            elif mtype == "text":
                                text = str(msg.get("text", "")).strip()
                                if text:
                                    mode = msg.get("mode", "immediate")
                                    await gws.send(
                                        json.dumps(
                                            {
                                                "event_type": "input",
                                                "content": [{"type": "text", "text": text}],
                                                "mode": mode,
                                            }
                                        )
                                    )
                            elif mtype == "video":
                                data = msg.get("data", "")
                                if data:
                                    await gws.send(
                                        json.dumps(
                                            {
                                                "event_type": "input.video.append",
                                                "data": data,
                                                "mime_type": "image/jpeg",
                                            }
                                        )
                                    )
                            elif mtype == "toggle_screen":
                                screen_enabled["on"] = bool(msg.get("enabled", False))
                            elif mtype == "set_backend":
                                raw_b = str(msg.get("backend", "local_windows"))
                                try:
                                    current_backend["value"] = ExecutionBackend(raw_b)
                                except ValueError:
                                    pass
                            elif mtype == "stop":
                                stop_event.set()
                                try:
                                    await gws.send(json.dumps({"event_type": "interaction.complete"}))
                                except Exception:
                                    pass
                                break
                    except WebSocketDisconnect:
                        stop_event.set()
                    except Exception:
                        stop_event.set()

                async def gemini_to_client() -> None:
                    first_audio_sent = False
                    try:
                        async for raw in gws:
                            if stop_event.is_set():
                                break
                            ev = json.loads(raw)
                            etype = ev.get("event_type", "")

                            if etype == "interaction.connected":
                                await client_ws.send_json({"type": "ready", "interaction_id": interaction_id})
                            elif etype == "output.audio.append":
                                chunk = ev.get("data", "")
                                if not first_audio_sent and _is_tiny_zero_pcm(chunk):
                                    continue
                                first_audio_sent = True
                                await client_ws.send_json({"type": "audio", "data": chunk})
                            elif etype == "output.audio.stop":
                                first_audio_sent = False
                                await client_ws.send_json({"type": "audio_stop"})
                            elif etype in {"output.transcript.delta", "output.transcript.stop"}:
                                await client_ws.send_json(
                                    {
                                        "type": "transcript",
                                        "source": ev.get("source", "model"),
                                        "transcript_id": ev.get("transcript_id", ""),
                                        "transcription_type": ev.get("transcription_type", "interim"),
                                        "text": ev.get("text", ""),
                                        "done": etype == "output.transcript.stop",
                                    }
                                )
                            elif etype == "output.interrupted":
                                first_audio_sent = False
                                await client_ws.send_json({"type": "interrupted"})
                            elif etype == "interaction.status_update":
                                await client_ws.send_json({"type": "status", "status": ev.get("status", "")})
                            elif etype == "function_call":
                                call_id = ev.get("call_id", "")
                                fn_name = ev.get("name", "")
                                fn_args = ev.get("arguments") or {}
                                if isinstance(fn_args, str):
                                    try:
                                        fn_args = json.loads(fn_args)
                                    except Exception:
                                        fn_args = {}
                                await client_ws.send_json(
                                    {"type": "tool_start", "call_id": call_id, "name": fn_name, "args": fn_args}
                                )
                                tool_res = await self.pc_executor.execute_tool(
                                    fn_name, fn_args, backend=current_backend["value"]
                                )
                                await client_ws.send_json(
                                    {
                                        "type": "tool_result",
                                        "call_id": call_id,
                                        "name": fn_name,
                                        "result": tool_res,
                                    }
                                )
                                await gws.send(
                                    json.dumps(
                                        {
                                            "event_type": "function_result",
                                            "call_id": call_id,
                                            "name": fn_name,
                                            "is_error": not bool(tool_res.get("ok", False)),
                                            "result": tool_res,
                                        }
                                    )
                                )
                            elif etype == "error":
                                err = ev.get("error") or ev
                                await client_ws.send_json(
                                    {
                                        "type": "error",
                                        "code": err.get("code", "gemini_error"),
                                        "message": err.get("message", str(err)),
                                    }
                                )
                            elif etype == "interaction.requires_reconnection":
                                await client_ws.send_json(
                                    {"type": "status", "status": "reconnecting"}
                                )
                    except Exception as exc:
                        if not stop_event.is_set():
                            await client_ws.send_json({"type": "error", "code": "stream_closed", "message": str(exc)})
                        stop_event.set()

                async def screen_vision_loop() -> None:
                    """Stream 1 FPS Windows desktop JPEGs when screen-vision toggle is active."""
                    while not stop_event.is_set():
                        if screen_enabled["on"]:
                            try:
                                jpeg_b64, _, _, _ = await asyncio.to_thread(
                                    capture_jpeg_b64,
                                    960,
                                    58,
                                    current_backend["value"] == ExecutionBackend.DRY_RUN_SANDBOX,
                                )
                                await gws.send(
                                    json.dumps(
                                        {
                                            "event_type": "input.video.append",
                                            "data": jpeg_b64,
                                            "mime_type": "image/jpeg",
                                        }
                                    )
                                )
                                await client_ws.send_json({"type": "screen_frame_sent"})
                            except Exception:
                                pass
                        await asyncio.sleep(1.2)

                tasks = [
                    asyncio.create_task(client_to_gemini()),
                    asyncio.create_task(gemini_to_client()),
                    asyncio.create_task(screen_vision_loop()),
                ]
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                stop_event.set()
                for t in pending:
                    t.cancel()
        except Exception as exc:
            try:
                await client_ws.send_json({"type": "error", "code": "ws_connect_failed", "message": str(exc)})
            except Exception:
                pass
