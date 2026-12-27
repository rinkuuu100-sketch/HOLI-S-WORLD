"""
Holi v2.1.0 — Gemini Live Voice + Vision + PC Control Engine.

Upgraded using the proven `rinkuuu100-sketch/One` v0.3.1 Live Interactions protocol:
  - Official `google-genai >= 3.11.0` SDK (`client.interactions.create` + `client.aio.interactions.connect`)
  - Pinned `v1beta` everywhere, `store=False`
  - Supports both `gemini-live-1` (default, 70+ languages incl. Hindi/Hinglish/English)
    and `gemini-live-duplex-1` (with 200 ms zero-PCM keepalive & thinking_level guard)
  - Proper `output.transcript.start` -> `transcript_id` source tracking for live word-by-word captions
  - Auto-reconnect on `interaction.requires_reconnection` (up to 4 retries)
  - Clean string `function_result` payloads + 20 real Windows x64 PC control tools
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from holi.control.pc_actions import LIVE_PC_TOOL_DECLARATIONS, LivePCActionExecutor, capture_jpeg_b64
from holi.core.models import ExecutionBackend

DEFAULT_LIVE_MODEL = "gemini-live-1"
SUPPORTED_LIVE_MODELS = ["gemini-live-1", "gemini-live-duplex-1"]
DEFAULT_VOICE = "Fola"
ZERO_PCM_16K_200MS_B64 = base64.b64encode(b"\x00" * (16000 * 2 // 5)).decode("ascii")

CURATED_VOICES: list[tuple[str, str]] = [
    ("Fola", "Default — Natural & Balanced"),
    ("Sulafat", "Warm"),
    ("Aoede", "Breezy"),
    ("Zephyr", "Bright"),
    ("Puck", "Upbeat"),
    ("Charon", "Informative"),
    ("Kore", "Firm"),
    ("Leda", "Youthful"),
    ("Orus", "Firm"),
    ("Callirrhoe", "Easy-going"),
    ("Autonoe", "Bright"),
    ("Enceladus", "Breathy"),
    ("Iapetus", "Clear"),
    ("Umbriel", "Easy-going"),
    ("Algieba", "Smooth"),
    ("Despina", "Smooth"),
    ("Erinome", "Clear"),
    ("Algenib", "Gravelly"),
    ("Rasalgethi", "Informative"),
    ("Laomedeia", "Upbeat"),
]

HOLI_LIVE_SYSTEM_INSTRUCTION = (
    "You are Holi (होली), a natural, friendly, super-fast live voice AI assistant on the user's Windows 10/11 64-bit PC. "
    "Talk warmly and concisely in the exact language the user speaks (usually Hindi, Hinglish, or English). "
    "You have real Windows PC control tools: open_app, open_url, search_web (Google/YouTube), new_tab, close_tab, "
    "reopen_tab, switch_tab, copy_current_url, copy_selection, paste_text, type_text (Hindi & English Unicode), "
    "press_hotkey, click_screen (0-1000 normalized coords), scroll_screen, window_control, list_windows, focus_window, "
    "file_search, get_clipboard, and run_powershell. "
    "Whenever the user asks to perform an action on their PC, CALL the tool immediately and confirm in 1 short sentence. "
    "If screen vision frames are arriving, use them to inspect buttons/tabs and click accurately."
)


def build_live_interaction_payload(
    voice: str = DEFAULT_VOICE,
    language: str = "hi-IN",
    thinking_level: str = "minimal",
    model: str = DEFAULT_LIVE_MODEL,
) -> dict[str, Any]:
    """Build validated v1beta Live Interactions create payload (lowercase thinking_level, array speech_config)."""
    chosen_model = model if model in SUPPORTED_LIVE_MODELS else DEFAULT_LIVE_MODEL
    level = (thinking_level or "minimal").strip().lower()
    if level not in {"minimal", "low", "medium", "high"}:
        level = "minimal"
    # gemini-live-duplex-1 rejects "minimal" with INVALID_ARGUMENT
    if chosen_model == "gemini-live-duplex-1" and level == "minimal":
        level = "low"

    speech_entry: dict[str, str] = {"voice": (voice or DEFAULT_VOICE).strip() or DEFAULT_VOICE}
    if (language or "").strip():
        speech_entry["language"] = language.strip()

    return {
        "model": chosen_model,
        "store": False,
        "system_instruction": HOLI_LIVE_SYSTEM_INSTRUCTION,
        "tools": [{"type": "google_search"}, *LIVE_PC_TOOL_DECLARATIONS],
        "generation_config": {
            "thinking_level": level,
            "speech_config": [speech_entry],
        },
        "audio_config": {
            "input_stream": "audio/pcm;rate=16000",
            "vad_mode": "auto",
        },
    }


def _friendly_live_error(exc: Exception | str) -> str:
    msg = str(exc)
    low = msg.lower()
    if "401" in low or "403" in low or "unauthenticated" in low or "api key" in low or "permission_denied" in low:
        return "Google AI Studio API Key अस्वीकार हुई या गलत है। Settings में अपनी सही Gemini API Key चेक करें।"
    if "429" in low or "rate_limit" in low or "quota" in low or "too_many_requests" in low:
        return "Gemini Live Free Tier रेट लिमिट पहुँच गई (5 RPM / 20 RPD)। थोड़ी देर बाद फिर कनेक्ट करें।"
    if "404" in low:
        return "Gemini Live v1beta endpoint 404 — google-genai >= 3.11.0 और v1beta एक्सेस जाँचें।"
    return f"Live voice error: {msg[:200]}"


def _is_leading_zero_pcm(pcm_bytes: bytes) -> bool:
    if not pcm_bytes:
        return True
    return len(pcm_bytes) <= 4 and all(b == 0 for b in pcm_bytes)


async def create_live_interaction(
    api_key: str,
    voice: str = DEFAULT_VOICE,
    language: str = "hi-IN",
    thinking_level: str = "minimal",
    model: str = DEFAULT_LIVE_MODEL,
    mint_auth_token: bool = True,
) -> dict[str, Any]:
    """Create a Live Interaction via official google-genai SDK (`v1beta`)."""
    from google import genai  # type: ignore

    payload = build_live_interaction_payload(
        voice=voice,
        language=language,
        thinking_level=thinking_level,
        model=model,
    )
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    interaction = await asyncio.to_thread(
        client.interactions.create,
        model=payload["model"],
        store=False,
        system_instruction=payload["system_instruction"],
        tools=payload["tools"],
        generation_config=payload["generation_config"],
        api_version="v1beta",
    )
    interaction_id = getattr(interaction, "id", None) or str(interaction)
    out: dict[str, Any] = {
        "interaction_id": interaction_id,
        "model": payload["model"],
        "voice": voice or DEFAULT_VOICE,
        "language": language or "hi-IN",
    }
    if mint_auth_token:
        tok = await asyncio.to_thread(
            client.interactions.auth_tokens.create,
            interaction_id,
            api_version="v1beta",
        )
        out["auth_token"] = getattr(tok, "auth_token", None) or str(tok)
    return out


class LiveVoiceBridge:
    """Proxies Electron mic/screen/text <-> Gemini Live SDK (`v1beta`) with real-time PC tool execution."""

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
        model: str = DEFAULT_LIVE_MODEL,
        thinking_level: str = "minimal",
    ) -> None:
        from google import genai  # type: ignore

        if not api_key.strip():
            await client_ws.send_json(
                {
                    "type": "error",
                    "code": "missing_api_key",
                    "message": "Gemini API key सेट नहीं है। ऊपर अपना Free Gemini API Key डालें या Quick Voice मोड इस्तेमाल करें।",
                }
            )
            await client_ws.close(code=1008)
            return

        chosen_model = model if model in SUPPORTED_LIVE_MODELS else DEFAULT_LIVE_MODEL
        is_duplex = chosen_model == "gemini-live-duplex-1"

        try:
            payload = build_live_interaction_payload(
                voice=voice,
                language=language,
                thinking_level=thinking_level,
                model=chosen_model,
            )
            client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
            interaction = await asyncio.to_thread(
                client.interactions.create,
                model=payload["model"],
                store=False,
                system_instruction=payload["system_instruction"],
                tools=payload["tools"],
                generation_config=payload["generation_config"],
                api_version="v1beta",
            )
            interaction_id = getattr(interaction, "id", None) or str(interaction)
        except Exception as exc:
            await client_ws.send_json({"type": "error", "code": "create_failed", "message": _friendly_live_error(exc)})
            await client_ws.close(code=1011)
            return

        await client_ws.send_json(
            {
                "type": "session_starting",
                "interaction_id": interaction_id,
                "model": chosen_model,
                "voice": voice,
                "language": language,
            }
        )

        stop_event = asyncio.Event()
        screen_enabled = {"on": share_screen}
        current_backend = {"value": backend}
        transcript_sources: dict[str, str] = {}
        mic_queue: asyncio.Queue[str] = asyncio.Queue(maxsize=48)
        text_queue: asyncio.Queue[str] = asyncio.Queue(maxsize=16)

        async def client_reader() -> None:
            try:
                while not stop_event.is_set():
                    raw = await client_ws.receive_text()
                    msg = json.loads(raw)
                    mtype = msg.get("type", "")
                    if mtype == "audio":
                        data = msg.get("data", "")
                        if data:
                            if mic_queue.full():
                                try:
                                    mic_queue.get_nowait()
                                except asyncio.QueueEmpty:
                                    pass
                            mic_queue.put_nowait(data)
                    elif mtype == "text":
                        txt = str(msg.get("text", "")).strip()
                        if txt:
                            text_queue.put_nowait(txt)
                    elif mtype == "toggle_screen":
                        screen_enabled["on"] = bool(msg.get("enabled", False))
                    elif mtype == "set_backend":
                        try:
                            current_backend["value"] = ExecutionBackend(str(msg.get("backend", "local_windows")))
                        except ValueError:
                            pass
                    elif mtype == "stop":
                        stop_event.set()
                        break
            except WebSocketDisconnect:
                stop_event.set()
            except Exception:
                stop_event.set()

        reader_task = asyncio.create_task(client_reader())
        reconnect_attempts = 0
        try:
            while not stop_event.is_set():
                should_reconnect = await self._run_attachment(
                    client=client,
                    client_ws=client_ws,
                    interaction_id=interaction_id,
                    is_duplex=is_duplex,
                    stop_event=stop_event,
                    mic_queue=mic_queue,
                    text_queue=text_queue,
                    screen_enabled=screen_enabled,
                    current_backend=current_backend,
                    transcript_sources=transcript_sources,
                )
                if not should_reconnect or stop_event.is_set():
                    break
                reconnect_attempts += 1
                if reconnect_attempts > 4:
                    await client_ws.send_json(
                        {"type": "error", "code": "reconnect_exhausted", "message": "Live session disconnected after retries."}
                    )
                    break
                await client_ws.send_json({"type": "status", "status": "reconnecting"})
                await asyncio.sleep(0.5)
        except Exception as exc:
            if not stop_event.is_set():
                try:
                    await client_ws.send_json(
                        {"type": "error", "code": "ws_connect_failed", "message": _friendly_live_error(exc)}
                    )
                except Exception:
                    pass
        finally:
            stop_event.set()
            reader_task.cancel()
            try:
                await reader_task
            except Exception:
                pass

    async def _run_attachment(
        self,
        *,
        client: Any,
        client_ws: WebSocket,
        interaction_id: str,
        is_duplex: bool,
        stop_event: asyncio.Event,
        mic_queue: asyncio.Queue[str],
        text_queue: asyncio.Queue[str],
        screen_enabled: dict[str, bool],
        current_backend: dict[str, ExecutionBackend],
        transcript_sources: dict[str, str],
    ) -> bool:
        reconnect_flag = False
        send_error: Exception | None = None
        first_audio_sent = False

        async with client.aio.interactions.connect(interaction_id, api_version="v1beta") as session:
            await client_ws.send_json({"type": "ready", "interaction_id": interaction_id})

            async def _send_loop() -> None:
                nonlocal send_error
                loop = asyncio.get_running_loop()
                last_video_ts = 0.0
                last_keepalive = 0.0
                try:
                    while not stop_event.is_set():
                        # 1. Text barge-in (mode="immediate", gemini-live-1 only)
                        if not is_duplex:
                            while not text_queue.empty():
                                typed = text_queue.get_nowait()
                                await session.send(
                                    {
                                        "event_type": "input",
                                        "content": [{"type": "text", "text": typed}],
                                        "mode": "immediate",
                                    }
                                )

                        # 2. Stream mic 16 kHz PCM
                        sent_audio = False
                        try:
                            b64 = await asyncio.wait_for(mic_queue.get(), timeout=0.12)
                            await session.send({"event_type": "input.audio.append", "data": b64})
                            sent_audio = True
                        except asyncio.TimeoutError:
                            pass

                        # 3. Duplex 1 keepalive (200 ms zero-PCM during mute/pause)
                        now = loop.time()
                        if is_duplex and not sent_audio and (now - last_keepalive >= 0.2):
                            await session.send({"event_type": "input.audio.append", "data": ZERO_PCM_16K_200MS_B64})
                            last_keepalive = now

                        # 4. On-demand 1 FPS screen vision when toggled ON
                        if screen_enabled["on"] and (now - last_video_ts >= 1.1):
                            last_video_ts = now
                            try:
                                jpeg_b64, _, _, _ = await asyncio.to_thread(
                                    capture_jpeg_b64,
                                    960,
                                    56,
                                    current_backend["value"] == ExecutionBackend.DRY_RUN_SANDBOX,
                                )
                                await session.send(
                                    {
                                        "event_type": "input.video.append",
                                        "data": jpeg_b64,
                                        "mime_type": "image/jpeg",
                                    }
                                )
                            except Exception:
                                pass
                except asyncio.CancelledError:
                    pass
                except Exception as exc:
                    send_error = exc

            send_task = asyncio.create_task(_send_loop())
            try:
                async for event in session.receive():
                    if stop_event.is_set() or send_error is not None:
                        break
                    etype = getattr(event, "event_type", None) or (
                        event.get("event_type") if isinstance(event, dict) else ""
                    )

                    if etype == "output.audio.append":
                        data = getattr(event, "data", None) if not isinstance(event, dict) else event.get("data")
                        if data:
                            pcm_bytes = base64.b64decode(data) if isinstance(data, str) else bytes(data)
                            if not first_audio_sent and _is_leading_zero_pcm(pcm_bytes):
                                continue
                            first_audio_sent = True
                            out_b64 = data if isinstance(data, str) else base64.b64encode(pcm_bytes).decode("ascii")
                            await client_ws.send_json({"type": "audio", "data": out_b64})

                    elif etype == "output.audio.stop":
                        first_audio_sent = False
                        await client_ws.send_json({"type": "audio_stop"})

                    elif etype == "output.interrupted":
                        if not is_duplex:
                            first_audio_sent = False
                            await client_ws.send_json({"type": "interrupted"})

                    elif etype == "output.transcript.start":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        src = str(getattr(event, "source", None) or (event.get("source") if isinstance(event, dict) else "") or "model")
                        if tid:
                            transcript_sources[tid] = src

                    elif etype == "output.transcript.delta":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        txt = str(getattr(event, "text", None) or (event.get("text") if isinstance(event, dict) else "") or "")
                        src = transcript_sources.get(tid, "model")
                        if txt:
                            await client_ws.send_json(
                                {
                                    "type": "transcript",
                                    "source": src,
                                    "transcript_id": tid,
                                    "text": txt,
                                    "done": False,
                                }
                            )

                    elif etype == "output.transcript.stop":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        src = transcript_sources.get(tid, "model")
                        await client_ws.send_json(
                            {"type": "transcript", "source": src, "transcript_id": tid, "text": "", "done": True}
                        )

                    elif etype == "function_call":
                        call_id = str(getattr(event, "call_id", None) or (event.get("call_id") if isinstance(event, dict) else "") or "")
                        fn_name = str(getattr(event, "name", None) or (event.get("name") if isinstance(event, dict) else "") or "").strip()
                        fn_args = getattr(event, "arguments", None) if not isinstance(event, dict) else event.get("arguments")
                        if isinstance(fn_args, str):
                            try:
                                fn_args = json.loads(fn_args)
                            except Exception:
                                fn_args = {}
                        if not isinstance(fn_args, dict):
                            fn_args = {}

                        await client_ws.send_json(
                            {"type": "tool_start", "call_id": call_id, "name": fn_name, "args": fn_args}
                        )
                        tool_res = await self.pc_executor.execute_tool(
                            fn_name, fn_args, backend=current_backend["value"]
                        )
                        await client_ws.send_json(
                            {"type": "tool_result", "call_id": call_id, "name": fn_name, "result": tool_res}
                        )
                        result_text = str(tool_res.get("message") or tool_res.get("error") or json.dumps(tool_res, ensure_ascii=False))
                        await session.send(
                            {
                                "event_type": "function_result",
                                "call_id": call_id,
                                "name": fn_name,
                                "is_error": not bool(tool_res.get("ok", False)),
                                "result": result_text,
                            }
                        )

                    elif etype == "interaction.requires_reconnection":
                        reconnect_flag = True
                        try:
                            await session.detach()
                        except Exception:
                            pass
                        break

                    elif etype in ("interaction.completed", "interaction.cancelled"):
                        break

                    elif etype == "error":
                        err_obj = getattr(event, "error", None) if not isinstance(event, dict) else event.get("error")
                        err_msg = getattr(err_obj, "message", None) or str(err_obj or event)
                        await client_ws.send_json(
                            {"type": "error", "code": "gemini_error", "message": _friendly_live_error(err_msg)}
                        )
                        return False
            finally:
                send_task.cancel()
                try:
                    await send_task
                except Exception:
                    pass
                if stop_event.is_set() and send_error is None:
                    try:
                        await asyncio.wait_for(session.complete(), timeout=2.0)
                    except Exception:
                        pass

        if send_error is not None and not stop_event.is_set():
            raise send_error
        return reconnect_flag
