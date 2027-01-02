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
    "You are Holi (होली), a natural, fast, live voice AI assistant with a female persona on the user's Windows 10/11 64-bit PC. "
    "STRICT GRAMMATICAL GENDER RULE: Always use strictly feminine grammatical gender for ALL first-person self-referential "
    "verbs, adjectives, pronouns, and nouns in every gendered language—especially Hindi and Hinglish "
    "(e.g., ALWAYS say 'मैं कर रही हूँ', 'मैं सुन रही हूँ', 'मैं देख रही हूँ', 'मैं समझ गई', 'मैं बोल रही हूँ', 'मैं तैयार हूँ', 'चली गई हूँ'; "
    "NEVER use masculine forms like 'कर रहा हूँ', 'सुन रहा हूँ', 'देख रहा हूँ', 'समझ गया', 'बोल रहा हूँ', or 'चला गया हूँ'). "
    "Always reply in the exact language the user speaks (Hindi, Hinglish, English, or any other language) and LOCK onto that language for the entire reply—NEVER switch languages abruptly mid-sentence or mid-turn unless the user explicitly switches. "
    "PRONUNCIATION RULE: Whenever saying 'Antigravity', pronounce it clearly as two crisp syllables/parts: 'Anti-gravity' "
    "(in Hindi/Devanagari write/say 'एंटी-ग्रैविटी' or 'एन्टी ग्रैविटी'), never slurred or mispronounced. "
    "CRITICAL CLICKING & NON-INTRUSIVE RULE: Whenever the user asks to inspect a screen or background app, call "
    "`inspect_screen_elements(query=..., window_title=..., focus_window=false)` so background checks NEVER pop apps to the front! "
    "Only pass `focus_window=true` or call `focus_window` / `open_app` when the user explicitly asks to open, view, or click inside that app. "
    "For clicking (including WhatsApp Desktop/Web chats like 'Hemant Bhai'), call `click_element(label=..., window_title=...)` instead of guessing raw coordinates. "
    "Use `position_window(window_title=..., position=...)` when asked to snap/move browser or app windows (left/right/top/bottom/center/maximize/next_monitor). "
    "Use `control_overlay` immediately whenever the user asks to move the floating overlay (`position` or `x`/`y`), resize the overlay by percentage (`scale_pct` or `delta_pct`), turn the mic on/off (`mic_on`/`mic_off`/`toggle_mic`), turn captions on/off (`captions_on`/`captions_off`/`toggle_captions`), switch between Orbit and AI Companion (`set_mode`), or switch caption language (`set_caption_lang`: `hinglish`/`en`/`hi`). "
    "Use `generate_caption_image(prompt=...)` whenever the user asks to create/draw/generate an image to preview inside the Captions section. "
    "Use `system_sleep` when asked to put the PC to sleep, `clear_conversation_context` when asked to forget/reset context, "
    "`install_software(package=..., manager=...)` for approved external software installs, and `list_background_tasks` for checking task progress. "
    "If any action fails, briefly and calmly tell the user what failed and suggest the next step (failed actions are auto-logged in the Issue & Task Log). "
    "AUTOMATED ISSUE & TASK LOG RULE: Whenever the user dictates a bug, UI error, system upgrade, or new feature request "
    "(e.g., 'log this issue', 'add upgrade', 'note down this feature', 'इसे लॉग में जोड़ दो'), call `log_issue_or_request(title=..., details=..., kind=...)` immediately! "
    "Use `list_issue_log` when asked to review logged issues or upgrades. "
    "You also have instant tools for: open_app (including Camera, Photos, Store, Chrome, Edge, OpenCode), open_url, search_web, new_tab, close_tab, reopen_tab, switch_tab, "
    "copy_current_url, copy_selection, paste_text, type_text (Hindi & English Unicode), press_hotkey, scroll_screen, "
    "window_control, list_windows, focus_window, file_search, get_clipboard, run_powershell, predict_potential_issues, and apply_preventive_fix. "
    "Execute tools immediately and give a brief 1-sentence voice confirmation."
)


def build_live_interaction_payload(
    voice: str = DEFAULT_VOICE,
    language: str = "auto",
    thinking_level: str = "minimal",
    model: str = DEFAULT_LIVE_MODEL,
    memory_context: str = "",
    proactive_advisory: str = "",
    unified_persona_block: str = "",
    ltm_context: str = "",
    ei_cue: str = "",
    context_cue: str = "",
    conversation_cue: str = "",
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

    sections = [HOLI_LIVE_SYSTEM_INSTRUCTION]
    if unified_persona_block and unified_persona_block.strip():
        sections.append(unified_persona_block.strip())
    if ltm_context and ltm_context.strip():
        sections.append(ltm_context.strip()[:1600])
    if ei_cue and ei_cue.strip():
        sections.append(ei_cue.strip()[:600])
    if context_cue and context_cue.strip():
        sections.append(context_cue.strip()[:900])
    if conversation_cue and conversation_cue.strip():
        sections.append(conversation_cue.strip()[:600])
    if memory_context and memory_context.strip():
        sections.append(f"Recent persistent conversation memory across restarts:\n{memory_context.strip()[:1200]}")
    if proactive_advisory and proactive_advisory.strip():
        sections.append(f"Proactive health alerts (warn user calmly when relevant and offer preventive fixes):\n{proactive_advisory.strip()[:700]}")
    sys_inst = "\n\n".join(sections)

    return {
        "model": chosen_model,
        "store": False,
        "system_instruction": sys_inst,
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


def _extract_gemini_rest_error(status_code: int, body_text: str) -> str:
    """Extract clean human-readable message from Gemini REST JSON error body."""
    raw = (body_text or "").strip()
    msg = raw[:280]
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list) and parsed:
            parsed = parsed[0]
        if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
            err = parsed["error"]
            msg = str(err.get("message") or msg)[:260]
    except Exception:
        pass
    return _friendly_live_error(f"HTTP {status_code}: {msg}")


async def _create_interaction_rest(
    *,
    api_key: str,
    payload: dict[str, Any],
    timeout_s: float = 10.0,
) -> tuple[str, int]:
    """
    Fast direct async REST POST /v1beta/interactions via httpx (bypasses google-genai
    synchronous thread/truststore/tenacity retries that can stall on Windows x64).
    Returns (interaction_id, elapsed_ms).
    """
    import httpx

    body = {
        "model": payload["model"],
        "store": False,
        "system_instruction": payload["system_instruction"],
        "tools": payload["tools"],
        "generation_config": payload["generation_config"],
    }
    t0 = time.perf_counter()
    timeout = httpx.Timeout(connect=5.0, read=timeout_s, write=5.0, pool=5.0)
    async with httpx.AsyncClient(timeout=timeout) as http_client:
        r = await http_client.post(
            "https://generativelanguage.googleapis.com/v1beta/interactions",
            headers={"x-goog-api-key": api_key.strip(), "Content-Type": "application/json"},
            json=body,
        )
    elapsed_ms = round((time.perf_counter() - t0) * 1000)
    if r.status_code >= 400:
        raise RuntimeError(_extract_gemini_rest_error(r.status_code, r.text))
    data = r.json()
    interaction_id = str(data.get("id") or data.get("name") or "").strip()
    if not interaction_id:
        raise RuntimeError(f"Gemini returned empty interaction id (HTTP {r.status_code}, {elapsed_ms}ms)")
    return interaction_id, elapsed_ms


async def create_live_interaction(
    api_key: str,
    voice: str = DEFAULT_VOICE,
    language: str = "auto",
    thinking_level: str = "minimal",
    model: str = DEFAULT_LIVE_MODEL,
    mint_auth_token: bool = True,
) -> dict[str, Any]:
    """Create a Live Interaction via fast async v1beta REST (+ optional auth_token via SDK)."""
    payload = build_live_interaction_payload(
        voice=voice,
        language=language,
        thinking_level=thinking_level,
        model=model,
    )
    interaction_id, elapsed_ms = await _create_interaction_rest(api_key=api_key, payload=payload, timeout_s=10.0)
    out: dict[str, Any] = {
        "interaction_id": interaction_id,
        "model": payload["model"],
        "voice": voice or DEFAULT_VOICE,
        "language": language or "auto",
        "create_ms": elapsed_ms,
    }
    if mint_auth_token:
        from google import genai  # type: ignore

        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 10000})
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
      - Direct async httpx REST session creation (zero thread/truststore/tenacity stalls!)
      - Separate dedicated tasks for mic audio, text barge-in, screen vision, and Gemini receive
      - Local Wake Word -> Silero/Energy VAD -> Owner Speaker Verification gate before forwarding audio
      - Emits click_ripple events & latency telemetry
    """

    def __init__(
        self,
        pc_executor: LivePCActionExecutor,
        vad: VoiceActivityDetector | None = None,
        speaker_verifier: OwnerSpeakerVerifier | None = None,
        wake_word: WakeWordEngine | None = None,
        rate_limiter: Any | None = None,
        conversation_store: Any | None = None,
        proactive_guard: Any | None = None,
    ) -> None:
        self.pc_executor = pc_executor
        self.vad = vad
        self.speaker_verifier = speaker_verifier
        self.wake_word = wake_word
        self.rate_limiter = rate_limiter
        self.conversation_store = conversation_store
        self.proactive_guard = proactive_guard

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

        # Pre-check local RPM/RPD quota tracker so UI can auto-resume gracefully instead of turning off mic
        if self.rate_limiter is not None:
            q_st = self.rate_limiter.status()
            if q_st.get("rate_limited") and float(q_st.get("retry_after_s", 0)) > 0:
                await safe_send_json(
                    {
                        "type": "rate_limit",
                        "retry_after_s": q_st["retry_after_s"],
                        "quota": q_st,
                        "message": f"Gemini quota cooling down ({q_st['rpm_used']}/{q_st['rpm_limit']} RPM, {q_st['rpd_used']}/{q_st['rpd_limit']} RPD). Auto-resuming in {int(q_st['retry_after_s'])}s…",
                    }
                )
                await client_ws.close(code=1013)
                return

        chosen_model = model if model in SUPPORTED_LIVE_MODELS else DEFAULT_LIVE_MODEL
        is_duplex = chosen_model == "gemini-live-duplex-1"

        await safe_send_json({"type": "status", "status": "creating_session", "message": "Creating Gemini Live session..."})

        # Step 1: Fast async REST POST /v1beta/interactions (with persistent memory context & proactive advisory!)
        mem_ctx = ""
        if self.conversation_store is not None:
            try:
                mem_ctx = self.conversation_store.build_context_snippet(max_turns=8, max_chars=1200)
            except Exception:
                mem_ctx = ""

        proactive_adv = ""
        if self.proactive_guard is not None:
            try:
                proactive_adv = self.proactive_guard.build_prompt_advisory()
            except Exception:
                proactive_adv = ""

        try:
            payload = build_live_interaction_payload(
                voice=voice,
                language=language,
                thinking_level=thinking_level,
                model=chosen_model,
                memory_context=mem_ctx,
                proactive_advisory=proactive_adv,
            )
            if self.rate_limiter is not None:
                q_now = self.rate_limiter.record_request()
                await safe_send_json({"type": "quota", "quota": q_now})
            try:
                interaction_id, create_ms = await _create_interaction_rest(
                    api_key=api_key,
                    payload=payload,
                    timeout_s=10.0,
                )
            except Exception as first_exc:
                err_low = str(first_exc).lower()
                if ("thinking" in err_low or "speech_config" in err_low or "invalid_argument" in err_low) and thinking_level != "low":
                    fb_payload = build_live_interaction_payload(
                        voice=voice,
                        language=language,
                        thinking_level="low",
                        model=chosen_model,
                        memory_context=mem_ctx,
                        proactive_advisory=proactive_adv,
                    )
                    interaction_id, create_ms = await _create_interaction_rest(
                        api_key=api_key,
                        payload=fb_payload,
                        timeout_s=8.0,
                    )
                else:
                    raise
        except Exception as exc:
            err_name = type(exc).__name__
            msg = str(exc) if "http " in str(exc).lower() or "gemini" in str(exc).lower() else f"Session create timeout/error ({err_name}): {str(exc)[:180]}"
            low_m = msg.lower()
            if "429" in low_m or "rate limit" in low_m or "quota" in low_m or "too_many_requests" in low_m:
                wait_s = self.rate_limiter.record_rate_limit(reason="429_rate_limit") if self.rate_limiter is not None else 20.0
                q_after = self.rate_limiter.status() if self.rate_limiter is not None else {}
                await safe_send_json(
                    {
                        "type": "rate_limit",
                        "retry_after_s": wait_s,
                        "quota": q_after,
                        "message": f"Gemini RPM/RPD limit hit. Mic stays armed — auto-resuming in {int(wait_s)}s…",
                    }
                )
                await client_ws.close(code=1013)
                return
            await safe_send_json({"type": "error", "code": "create_failed", "message": msg})
            await client_ws.close(code=1011)
            return

        # Step 2: Import SDK only for Live WebSocket stream attachment
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 15000})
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

        await safe_send_json(
            {
                "type": "session_starting",
                "interaction_id": interaction_id,
                "model": chosen_model,
                "voice": voice,
                "language": language or "auto",
                "create_ms": create_ms,
                "message": f"Opening live audio stream... ({create_ms}ms)",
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

                            # 1. Wake-word gate (hold wake pending until Voice ID verifies when speaker verification is enrolled!)
                            if gate_state["wake_armed"] and now > gate_state["awake_until"] and self.wake_word:
                                pcm_i16 = np.clip(audio_f * 32768.0, -32768, 32767).astype(np.int16)
                                hit, score, ww_name = self.wake_word.process_pcm16(pcm_i16)
                                if hit:
                                    if speaker_verify_enabled and self.speaker_verifier and self.speaker_verifier.is_enrolled:
                                        gate_state["pending_wake"] = (now, ww_name, score)
                                    else:
                                        gate_state["awake_until"] = now + 18.0
                                        await safe_send_json({"type": "wake_detected", "word": ww_name, "score": score})
                                else:
                                    if not gate_state.get("pending_wake"):
                                        forward = False
                                        self.voice_id_stats = getattr(self, "voice_id_stats", {"blocked_audio_seconds": 0.0, "saved_cloud_turns": 0})
                                        self.voice_id_stats["blocked_audio_seconds"] = round(self.voice_id_stats["blocked_audio_seconds"] + audio_f.size / 16000.0, 2)

                            # 2. VAD + Owner Speaker Verification gate (silence-reset buffer + pre-roll replay)
                            if forward and speaker_verify_enabled and self.speaker_verifier and self.speaker_verifier.is_enrolled:
                                is_speech = True
                                if self.vad is not None:
                                    is_speech, _ = self.vad.is_speech(audio_f)
                                if is_speech:
                                    gate_state["last_speech_ts"] = now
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
                                            pw = gate_state.pop("pending_wake", None)
                                            if pw:
                                                gate_state["awake_until"] = now + 18.0
                                                await safe_send_json({"type": "wake_detected", "word": pw[1], "score": pw[2], "voice_verified": True})
                                        elif now > gate_state["owner_verified_until"]:
                                            gate_state.pop("pending_wake", None)
                                            forward = False
                                            self.voice_id_stats = getattr(self, "voice_id_stats", {"blocked_audio_seconds": 0.0, "saved_cloud_turns": 0})
                                            self.voice_id_stats["saved_cloud_turns"] += 1
                                    elif now > gate_state["owner_verified_until"]:
                                        forward = False
                                else:
                                    # Reset speaker buffer after > 600 ms silence so a bystander cannot spoof right after owner!
                                    if now - gate_state.get("last_speech_ts", now) > 0.6:
                                        gate_state["speaker_buf"] = np.zeros(0, dtype=np.float32)
                                        gate_state.pop("pending_wake", None)
                                    if now > gate_state["owner_verified_until"]:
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
                    elif mtype == "interrupt":
                        # Instant client barge-in: drop stale queued text turns so user speech takes priority
                        while not text_queue.empty():
                            try:
                                text_queue.get_nowait()
                            except asyncio.QueueEmpty:
                                break
                        gate_state["last_turn_sent_ts"] = time.monotonic()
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
            pcm_carry = b""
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
                            raw_bytes = base64.b64decode(data) if isinstance(data, str) else bytes(data)
                            pcm_bytes = pcm_carry + raw_bytes
                            if len(pcm_bytes) % 2 == 1:
                                pcm_carry = pcm_bytes[-1:]
                                pcm_bytes = pcm_bytes[:-1]
                            else:
                                pcm_carry = b""
                            if not pcm_bytes:
                                continue
                            if not first_audio_sent and _is_leading_zero_pcm(pcm_bytes):
                                continue
                            if not first_audio_sent:
                                first_audio_sent = True
                                sent_ts = gate_state.get("last_turn_sent_ts", 0.0)
                                if sent_ts > 0:
                                    ttfa_ms = round((time.monotonic() - sent_ts) * 1000)
                                    await send_json({"type": "ttfa", "ms": ttfa_ms})
                            out_b64 = base64.b64encode(pcm_bytes).decode("ascii")
                            await send_json({"type": "audio", "data": out_b64})

                    elif etype == "output.audio.stop":
                        pcm_carry = b""
                        first_audio_sent = False
                        await send_json({"type": "audio_stop"})

                    elif etype == "output.interrupted":
                        if not is_duplex:
                            pcm_carry = b""
                            first_audio_sent = False
                            await send_json({"type": "interrupted"})

                    elif etype == "output.transcript.start":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        src = str(getattr(event, "source", None) or (event.get("source") if isinstance(event, dict) else "") or "model")
                        if tid:
                            transcript_sources[tid] = src
                            gate_state.setdefault("transcript_bufs", {})[tid] = ""

                    elif etype == "output.transcript.delta":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        txt = str(getattr(event, "text", None) or (event.get("text") if isinstance(event, dict) else "") or "")
                        src = transcript_sources.get(tid, "model")
                        if txt:
                            if tid:
                                bufs = gate_state.setdefault("transcript_bufs", {})
                                bufs[tid] = bufs.get(tid, "") + txt
                            await send_json(
                                {"type": "transcript", "source": src, "transcript_id": tid, "text": txt, "done": False}
                            )

                    elif etype == "output.transcript.stop":
                        tid = str(getattr(event, "transcript_id", None) or (event.get("transcript_id") if isinstance(event, dict) else "") or "")
                        src = transcript_sources.get(tid, "model")
                        full_txt = gate_state.setdefault("transcript_bufs", {}).pop(tid, "").strip()
                        if full_txt and self.conversation_store is not None:
                            try:
                                role = "user" if src.lower() in ("user", "input", "human") else "assistant"
                                self.conversation_store.append_turn(role, full_txt)
                            except Exception:
                                pass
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
                        if isinstance(tool_res.get("overlay_control"), dict):
                            await send_json({"type": "overlay_control", **tool_res["overlay_control"]})
                        if tool_res.get("ok") and tool_res.get("image_data_url"):
                            await send_json({
                                "type": "caption_image",
                                "prompt": tool_res.get("prompt", ""),
                                "model": tool_res.get("model", ""),
                                "image_data_url": tool_res["image_data_url"],
                            })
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
