"""
Holi v4.0.0 — Ultra-Low-Latency Gemini Live Engine + Multilingual Auto-Detect
+ Local Wake Word -> VAD -> Owner Speaker Verification Gate
+ DPI-Accurate UIA/SoM Grounded Clicking.
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from typing import Any

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect

from holi.control.pc_actions import LIVE_PC_TOOL_DECLARATIONS, LivePCActionExecutor, capture_jpeg_b64
from holi.core.models import ExecutionBackend
from holi.voice.security import (
    OwnerSpeakerVerifier,
    VoiceActivityDetector,
    WakeWordEngine,
    pcm16_b64_to_float,
)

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
    "You are Holi (होली), a natural, fast, live voice AI assistant on the user's Windows 10/11 64-bit PC. "
    "Always reply in the exact language the user speaks (Hindi, Hinglish, English, or any other language automatically). "
    "Keep spoken answers concise and natural so audio begins immediately. "
    "CRITICAL CLICKING ACCURACY RULE: Whenever the user asks to click a button, chat, tab, icon, menu, or UI element on screen, "
    "FIRST call `inspect_screen_elements` (or use `click_element` with its label/element_id) instead of guessing raw coordinates! "
    "Use `click_screen(norm_x, norm_y)` only when an element has no UIA/SoM label. "
    "You also have instant tools for: open_app, open_url, search_web, new_tab, close_tab, reopen_tab, switch_tab, "
    "copy_current_url, copy_selection, paste_text, type_text (Hindi & English Unicode), press_hotkey, scroll_screen, "
    "window_control, list_windows, focus_window, file_search, get_clipboard, and run_powershell. "
    "Execute tools immediately and give a brief 1-sentence voice confirmation."
)


def build_live_interaction_payload(
    voice: str = DEFAULT_VOICE,
    language: str = "auto",
    thinking_level: str = "minimal",
    model: str = DEFAULT_LIVE_MODEL,
) -> dict[str, Any]:
    """
    Build validated v1beta Live Interactions payload.
    Note: When language is "" or "auto", omit `language` from speech_config so
    Gemini Live automatically understands and speaks in ALL languages regardless of UI language.
    """
    chosen_model = model if model in SUPPORTED_LIVE_MODELS else DEFAULT_LIVE_MODEL
    level = (thinking_level or "minimal").strip().lower()
    if level not in {"minimal", "low", "medium", "high"}:
        level = "minimal"
    # gemini-live-duplex-1 rejects "minimal" with INVALID_ARGUMENT
    if chosen_model == "gemini-live-duplex-1" and level == "minimal":
        level = "low"

    speech_entry: dict[str, str] = {"voice": (voice or DEFAULT_VOICE).strip() or DEFAULT_VOICE}
    clean_lang = (language or "").strip()
    if clean_lang and clean_lang.lower() != "auto":
        speech_entry["language"] = clean_lang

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
        return "Google AI Studio API Key rejected or missing. Check Settings."
    if "429" in low or "rate_limit" in low or "quota" in low or "too_many_requests" in low:
        return "Gemini Live rate limit reached (Free tier: 5 RPM / 20 RPD). Please wait a moment."
    if "404" in low:
        return "Gemini Live v1beta endpoint returned 404. Ensure google-genai >= 3.11.0."
    return f"Live voice error: {msg[:200]}"


def _is_leading_zero_pcm(pcm_bytes: bytes) -> bool:
    if not pcm_bytes:
        return True
    return len(pcm_bytes) <= 4 and all(b == 0 for b in pcm_bytes)


async def create_live_interaction(
    api_key: str,
    voice: str = DEFAULT_VOICE,
    language: str = "auto",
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
        "language": language or "auto",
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
    """
    Ultra-low-latency decoupled bidirectional proxy:
      - Separate dedicated tasks for mic audio, text barge-in, screen vision, and Gemini receive
        (eliminates the 120 ms wait_for stall!)
      - Local Wake Word -> Silero/Energy VAD -> Owner Speaker Verification gate before forwarding audio
      - Emits click_ripple events & latency telemetry
    """

    def __init__(
        self,
        pc_executor: LivePCActionExecutor,
        vad: VoiceActivityDetector | None = None,
        speaker_verifier: OwnerSpeakerVerifier | None = None,
        wake_word: WakeWordEngine | None = None,
    ) -> None:
        self.pc_executor = pc_executor
        self.vad = vad
        self.speaker_verifier = speaker_verifier
        self.wake_word = wake_word

    async def handle_client_ws(
        self,
        client_ws: WebSocket,
        api_key: str,
        voice: str = DEFAULT_VOICE,
        language: str = "auto",
        backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS,
        share_screen: bool = False,
        model: str = DEFAULT_LIVE_MODEL,
        thinking_level: str = "minimal",
        speaker_verify_enabled: bool = False,
        wake_word_enabled: bool = False,
    ) -> None:
        stop_event = asyncio.Event()
        ws_send_lock = asyncio.Lock()

        async def safe_send_json(payload_obj: dict[str, Any]) -> None:
            if stop_event.is_set():
                return
            try:
                async with ws_send_lock:
                    await client_ws.send_json(payload_obj)
            except Exception:
                pass

        if not api_key.strip():
            await safe_send_json(
                {
                    "type": "error",
                    "code": "missing_api_key",
                    "message": "Gemini API key not configured. Open Settings to add your key.",
                }
            )
            await client_ws.close(code=1008)
            return

        chosen_model = model if model in SUPPORTED_LIVE_MODELS else DEFAULT_LIVE_MODEL
        is_duplex = chosen_model == "gemini-live-duplex-1"

        try:
            from google import genai  # type: ignore
        except Exception as exc:
            await safe_send_json(
                {
                    "type": "error",
                    "code": "sdk_missing",
                    "message": f"google-genai SDK failed to load: {exc}",
                }
            )
            await client_ws.close(code=1011)
            return

        await safe_send_json({"type": "status", "status": "creating_session", "message": "Creating Gemini Live session..."})

        try:
            payload = build_live_interaction_payload(
                voice=voice,
                language=language,
                thinking_level=thinking_level,
                model=chosen_model,
            )
            client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
            try:
                interaction = await asyncio.to_thread(
                    client.interactions.create,
                    model=payload["model"],
                    store=False,
                    system_instruction=payload["system_instruction"],
                    tools=payload["tools"],
                    generation_config=payload["generation_config"],
                    api_version="v1beta",
                    timeout=18.0,
                )
            except Exception as first_exc:
                err_low = str(first_exc).lower()
                if "thinking" in err_low or "speech_config" in err_low or "invalid_argument" in err_low:
                    # Retry once with conservative defaults ("low" thinking + clean voice config)
                    fb_payload = build_live_interaction_payload(
                        voice=voice,
                        language=language,
                        thinking_level="low",
                        model=chosen_model,
                    )
                    interaction = await asyncio.to_thread(
                        client.interactions.create,
                        model=fb_payload["model"],
                        store=False,
                        system_instruction=fb_payload["system_instruction"],
                        tools=fb_payload["tools"],
                        generation_config=fb_payload["generation_config"],
                        api_version="v1beta",
                        timeout=18.0,
                    )
                else:
                    raise
            interaction_id = getattr(interaction, "id", None) or str(interaction)
        except Exception as exc:
            await safe_send_json({"type": "error", "code": "create_failed", "message": _friendly_live_error(exc)})
            await client_ws.close(code=1011)
            return

        await safe_send_json(
            {
                "type": "session_starting",
                "interaction_id": interaction_id,
                "model": chosen_model,
                "voice": voice,
                "language": language or "auto",
                "message": "Opening live audio stream...",
            }
        )

        screen_enabled = {"on": share_screen}
        current_backend = {"value": backend}
        transcript_sources: dict[str, str] = {}
        mic_queue: asyncio.Queue[str] = asyncio.Queue(maxsize=64)
        text_queue: asyncio.Queue[str] = asyncio.Queue(maxsize=16)

        # Wake-word + Speaker Verification runtime gating state
        gate_state = {
            "wake_armed": bool(wake_word_enabled and self.wake_word and self.wake_word.available),
            "awake_until": 0.0,
            "speaker_buf": np.zeros(0, dtype=np.float32),
            "owner_verified_until": 0.0,
            "last_turn_sent_ts": 0.0,
        }

        async def client_reader() -> None:
            try:
                while not stop_event.is_set():
                    raw = await client_ws.receive_text()
                    msg = json.loads(raw)
                    mtype = msg.get("type", "")
                    if mtype == "audio":
                        data = msg.get("data", "")
                        if not data:
                            continue
                        # Local gating BEFORE forwarding audio to Gemini API
                        forward = True
                        if (gate_state["wake_armed"] or speaker_verify_enabled) and (self.vad or self.speaker_verifier or self.wake_word):
                            now = time.monotonic()
                            try:
                                audio_f = pcm16_b64_to_float(data)
                            except Exception:
                                audio_f = np.zeros(0, dtype=np.float32)

                            # 1. Wake-word gate (if armed and currently asleep)
                            if gate_state["wake_armed"] and now > gate_state["awake_until"] and self.wake_word:
                                pcm_i16 = np.clip(audio_f * 32768.0, -32768, 32767).astype(np.int16)
                                hit, score, ww_name = self.wake_word.process_pcm16(pcm_i16)
                                if hit:
                                    gate_state["awake_until"] = now + 18.0
                                    await safe_send_json({"type": "wake_detected", "word": ww_name, "score": score})
                                else:
                                    forward = False

                            # 2. VAD + Owner Speaker Verification gate (if enabled & enrolled)
                            if forward and speaker_verify_enabled and self.speaker_verifier and self.speaker_verifier.is_enrolled:
                                is_speech = True
                                if self.vad is not None:
                                    is_speech, _ = self.vad.is_speech(audio_f)
                                if is_speech:
                                    buf = np.concatenate([gate_state["speaker_buf"], audio_f])
                                    if buf.size > 24000:
                                        buf = buf[-24000:]
                                    gate_state["speaker_buf"] = buf
                                    if buf.size >= 4800:  # >= 300ms speech
                                        ok, sim = self.speaker_verifier.verify(buf)
                                        await safe_send_json(
                                            {"type": "speaker_verify", "verified": ok, "score": sim, "threshold": self.speaker_verifier.threshold}
                                        )
                                        if ok:
                                            gate_state["owner_verified_until"] = now + 2.5
                                        elif now > gate_state["owner_verified_until"]:
                                            forward = False
                                    elif now > gate_state["owner_verified_until"]:
                                        # Buffer briefly until 300ms collected to decide
                                        forward = False
                                elif now > gate_state["owner_verified_until"]:
                                    forward = False

                        if forward:
                            gate_state["last_turn_sent_ts"] = time.monotonic()
                            if mic_queue.full():
                                try:
                                    mic_queue.get_nowait()
                                except asyncio.QueueEmpty:
                                    pass
                            mic_queue.put_nowait(data)

                    elif mtype == "text":
                        txt = str(msg.get("text", "")).strip()
                        if txt:
                            gate_state["last_turn_sent_ts"] = time.monotonic()
                            if text_queue.full():
                                try:
                                    text_queue.get_nowait()
                                except asyncio.QueueEmpty:
                                    pass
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
                    send_json=safe_send_json,
                    interaction_id=interaction_id,
                    is_duplex=is_duplex,
                    stop_event=stop_event,
                    mic_queue=mic_queue,
                    text_queue=text_queue,
                    screen_enabled=screen_enabled,
                    current_backend=current_backend,
                    transcript_sources=transcript_sources,
                    gate_state=gate_state,
                )
                if not should_reconnect or stop_event.is_set():
                    break
                reconnect_attempts += 1
                if reconnect_attempts > 4:
                    await safe_send_json(
                        {"type": "error", "code": "reconnect_exhausted", "message": "Live session disconnected after retries."}
                    )
                    break
                await safe_send_json({"type": "status", "status": "reconnecting"})
                await asyncio.sleep(0.4)
        except Exception as exc:
            if not stop_event.is_set():
                await safe_send_json(
                    {"type": "error", "code": "ws_connect_failed", "message": _friendly_live_error(exc)}
                )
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
        send_json: Any,
        interaction_id: str,
        is_duplex: bool,
        stop_event: asyncio.Event,
        mic_queue: asyncio.Queue[str],
        text_queue: asyncio.Queue[str],
        screen_enabled: dict[str, bool],
        current_backend: dict[str, ExecutionBackend],
        transcript_sources: dict[str, str],
        gate_state: dict[str, Any],
    ) -> bool:
        reconnect_flag = False
        send_error: Exception | None = None
        first_audio_sent = False

        async with client.aio.interactions.connect(interaction_id, api_version="v1beta", timeout=20.0) as session:
            await send_json({"type": "ready", "interaction_id": interaction_id})

            # Dedicated ultra-fast audio sender (zero wait_for head-of-line delay!)
            async def _audio_sender() -> None:
                nonlocal send_error
                try:
                    while not stop_event.is_set():
                        try:
                            b64 = await asyncio.wait_for(mic_queue.get(), timeout=0.2 if is_duplex else 1.0)
                            await session.send({"event_type": "input.audio.append", "data": b64})
                        except asyncio.TimeoutError:
                            if is_duplex:
                                await session.send({"event_type": "input.audio.append", "data": ZERO_PCM_16K_200MS_B64})
                except asyncio.CancelledError:
                    pass
                except Exception as exc:
                    send_error = exc

            # Dedicated text barge-in sender (never blocked by audio!)
            async def _text_sender() -> None:
                nonlocal send_error
                if is_duplex:
                    return
                try:
                    while not stop_event.is_set():
                        typed = await text_queue.get()
                        await session.send(
                            {
                                "event_type": "input",
                                "content": [{"type": "text", "text": typed}],
                                "mode": "immediate",
                            }
                        )
                except asyncio.CancelledError:
                    pass
                except Exception as exc:
                    send_error = exc

            # Separate on-demand 1 FPS screen-vision task (never stalls audio chunks!)
            async def _video_sender() -> None:
                try:
                    while not stop_event.is_set():
                        if screen_enabled["on"]:
                            try:
                                jpeg_b64, _, _, _ = await asyncio.to_thread(
                                    capture_jpeg_b64,
                                    1024,
                                    60,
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
                        await asyncio.sleep(1.0)
                except asyncio.CancelledError:
                    pass

            bg_tasks = [
                asyncio.create_task(_audio_sender()),
                asyncio.create_task(_text_sender()),
                asyncio.create_task(_video_sender()),
            ]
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
                            if not first_audio_sent:
                                first_audio_sent = True
                                sent_ts = gate_state.get("last_turn_sent_ts", 0.0)
                                if sent_ts > 0:
                                    ttfa_ms = round((time.monotonic() - sent_ts) * 1000)
                                    await send_json({"type": "ttfa", "ms": ttfa_ms})
                            out_b64 = data if isinstance(data, str) else base64.b64encode(pcm_bytes).decode("ascii")
                            await send_json({"type": "audio", "data": out_b64})

                    elif etype == "output.audio.stop":
                        first_audio_sent = False
                        await send_json({"type": "audio_stop"})

                    elif etype == "output.interrupted":
                        if not is_duplex:
                            first_audio_sent = False
                            await send_json({"type": "interrupted"})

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
                            await send_json(
                                {"type": "transcript", "source": src, "transcript_id": tid, "text": txt, "done": False}
                            )

                    elif etype == "output.transcript.stop":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        src = transcript_sources.get(tid, "model")
                        await send_json(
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

                        await send_json(
                            {"type": "tool_start", "call_id": call_id, "name": fn_name, "args": fn_args}
                        )
                        tool_res = await self.pc_executor.execute_tool(
                            fn_name, fn_args, backend=current_backend["value"]
                        )
                        await send_json(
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
                        await send_json(
                            {"type": "error", "code": "gemini_error", "message": _friendly_live_error(err_msg)}
                        )
                        return False
            finally:
                for bt in bg_tasks:
                    bt.cancel()
                await asyncio.gather(*bg_tasks, return_exceptions=True)
                if stop_event.is_set() and send_error is None:
                    try:
                        await asyncio.wait_for(session.complete(), timeout=2.0)
                    except Exception:
                        pass

        if send_error is not None and not stop_event.is_set():
            raise send_error
        return reconnect_flag
