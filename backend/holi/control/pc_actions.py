"""
Full Windows 10/11 (64-bit / x64) PC Action Executor for Holi v2.0 Live Voice.

Uses native Win32 ctypes (SetCursorPos, mouse_event, keybd_event, OpenClipboard/CF_UNICODETEXT)
so clicking, hotkeys (Ctrl+T, Ctrl+W, Ctrl+L, Ctrl+C, Ctrl+V, Alt+Tab, Win+D),
Unicode/Hindi typing, scrolling, opening apps/URLs, and reading clipboard work
out-of-the-box with ZERO extra native addon requirements.
"""

from __future__ import annotations

import base64
import difflib
import io
import os
import re
import subprocess
import sys
import time
import urllib.parse
import webbrowser
from typing import Any

from holi.control.code_runner import CodeRunner
from holi.control.desktop_driver import DesktopDriver
from holi.core.models import ExecutionBackend, ModalityLayer, RiskLevel
from holi.core.safety import SafetyGate, classify_action_risk
from holi.grounding.capture import (
    capture_screen_with_rect,
    enable_windows_dpi_awareness,
    get_primary_monitor_rect,
    get_windows_diagnostics,
    norm_to_physical_pixel,
)

_IS_WIN = sys.platform == "win32"

# Windows Virtual-Key codes for zero-dependency native hotkeys
_VK_MAP: dict[str, int] = {
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "shift": 0x10,
    "win": 0x5B,
    "windows": 0x5B,
    "super": 0x5B,
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "del": 0x2E,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pgup": 0x21,
    "pagedown": 0x22,
    "pgdn": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "volumeup": 0xAF,
    "volumedown": 0xAE,
    "volumemute": 0xAD,
    "playpause": 0xB3,
    "nexttrack": 0xB0,
    "prevtrack": 0xB1,
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{str(i): 0x30 + i for i in range(10)},
}

# Friendly Windows app aliases (English + Hindi)
_APP_ALIASES: dict[str, str] = {
    "notepad": "notepad.exe",
    "नोटपैड": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "कैलकुलेटर": "calc.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "files": "explorer.exe",
    "फाइल एक्सप्लोरर": "explorer.exe",
    "फ़ाइल एक्सप्लोरर": "explorer.exe",
    "paint": "mspaint.exe",
    "पेंट": "mspaint.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",
    "टर्मिनल": "wt.exe",
    "task manager": "taskmgr.exe",
    "टास्क मैनेजर": "taskmgr.exe",
    "settings": "ms-settings:",
    "सेटिंग्स": "ms-settings:",
    "chrome": "chrome",
    "google chrome": "chrome",
    "क्रोम": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "एज": "msedge",
    "browser": "msedge",
    "ब्राउज़र": "msedge",
    "vscode": "code",
    "vs code": "code",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "spotify": "spotify:",
    "whatsapp": "whatsapp:",
    "camera": "microsoft.windows.camera:",
    "windows camera": "microsoft.windows.camera:",
    "cam": "microsoft.windows.camera:",
    "कैमरा": "microsoft.windows.camera:",
    "photos": "ms-photos:",
    "microsoft photos": "ms-photos:",
    "फ़ोटो": "ms-photos:",
    "फोटो": "ms-photos:",
    "store": "ms-windows-store:",
    "microsoft store": "ms-windows-store:",
    "clock": "ms-clock:",
    "alarm": "ms-clock:",
    "snipping tool": "ms-screenclip:",
    "screenshot": "ms-screenclip:",
    "sticky notes": "ms-stickynotes:",
    "discord": "discord:",
    "telegram": "tg:",
    "vlc": "vlc",
    "firefox": "firefox",
    "brave": "brave",
    "opencode": "opencode",
    "open code": "opencode",
    "youtube": "https://www.youtube.com",
    "यूट्यूब": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "जीमेल": "https://mail.google.com",
}

# Reliable Win11 shell:AppsFolder AUMIDs when URI protocol launch stalls (e.g., Insider Preview 10.0.29728)
_UWP_AUMID_MAP: dict[str, str] = {
    "camera": "Microsoft.WindowsCamera_8wekyb3d8bbwe!App",
    "windows camera": "Microsoft.WindowsCamera_8wekyb3d8bbwe!App",
    "cam": "Microsoft.WindowsCamera_8wekyb3d8bbwe!App",
    "कैमरा": "Microsoft.WindowsCamera_8wekyb3d8bbwe!App",
    "photos": "Microsoft.Windows.Photos_8wekyb3d8bbwe!App",
    "calculator": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
    "calc": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
    "notepad": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
    "store": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
    "clock": "Microsoft.WindowsAlarms_8wekyb3d8bbwe!App",
    "snipping tool": "Microsoft.ScreenSketch_8wekyb3d8bbwe!App",
    "whatsapp": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
}


def _open_clipboard_retry(user32: Any, attempts: int = 4, delay_s: float = 0.015) -> bool:
    for _ in range(attempts):
        if user32.OpenClipboard(0):
            return True
        time.sleep(delay_s)
    return False


def win32_set_clipboard(text: str) -> bool:
    """Write Unicode text (supports Hindi/Devanagari/Emoji) to Windows clipboard via ctypes with contention retry."""
    if not _IS_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        CF_UNICODETEXT = 13
        GMEM_MOVEABLE = 0x0002

        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE

        data = text.encode("utf-16-le") + b"\x00\x00"
        if not _open_clipboard_retry(user32):
            return False
        try:
            user32.EmptyClipboard()
            h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not h_mem:
                return False
            ptr = kernel32.GlobalLock(h_mem)
            if not ptr:
                return False
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(h_mem)
            user32.SetClipboardData(CF_UNICODETEXT, h_mem)
            return True
        finally:
            user32.CloseClipboard()
    except Exception:
        return False


def win32_get_clipboard() -> str:
    """Read Unicode text from Windows clipboard via ctypes with contention retry."""
    if not _IS_WIN:
        return ""
    try:
        import ctypes
        from ctypes import wintypes

        CF_UNICODETEXT = 13
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        user32.GetClipboardData.argtypes = [wintypes.UINT]
        user32.GetClipboardData.restype = wintypes.HANDLE
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]

        if not _open_clipboard_retry(user32):
            return ""
        try:
            h_data = user32.GetClipboardData(CF_UNICODETEXT)
            if not h_data:
                return ""
            ptr = kernel32.GlobalLock(h_data)
            if not ptr:
                return ""
            try:
                return ctypes.wstring_at(ptr)
            finally:
                kernel32.GlobalUnlock(h_data)
        finally:
            user32.CloseClipboard()
    except Exception:
        return ""


def win32_press_hotkey(keys_expr: str) -> bool:
    """Press key combinations like 'ctrl+t', 'ctrl+shift+t', 'alt+tab', 'win+d' natively."""
    if not _IS_WIN:
        return False
    import ctypes

    KEYEVENTF_KEYUP = 0x0002
    user32 = ctypes.windll.user32
    parts = [p.strip().lower() for p in keys_expr.replace("-", "+").split("+") if p.strip()]
    vks: list[int] = []
    for p in parts:
        vk = _VK_MAP.get(p) or (_VK_MAP.get(p.upper()) if len(p) == 1 else None)
        if vk is None:
            return False
        vks.append(vk)

    if not vks:
        return False

    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.015)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.015)
    return True


LAST_CAPTURED_RECT: dict[str, int] = {"left": 0, "top": 0, "width": 1280, "height": 720}


def _set_last_captured_rect(rect: dict[str, int] | None) -> None:
    global LAST_CAPTURED_RECT
    if rect and int(rect.get("width", 0)) > 10 and int(rect.get("height", 0)) > 10:
        LAST_CAPTURED_RECT = {
            "left": int(rect.get("left", 0)),
            "top": int(rect.get("top", 0)),
            "width": int(rect.get("width", 1280)),
            "height": int(rect.get("height", 720)),
        }


_ROLE_ALIASES: dict[str, tuple[str, ...]] = {
    "search": ("edit", "combobox"),
    "search bar": ("edit", "combobox"),
    "search box": ("edit", "combobox"),
    "address bar": ("edit", "combobox"),
    "input": ("edit", "combobox", "document"),
    "text box": ("edit", "document"),
    "button": ("button", "splitbutton"),
    "btn": ("button", "splitbutton"),
    "menu": ("menuitem", "menubar"),
    "tab": ("tabitem",),
    "link": ("hyperlink",),
    "checkbox": ("checkbox",),
    "dropdown": ("combobox",),
    "chat": ("listitem", "dataitem", "treeitem", "group", "text", "custom"),
    "contact": ("listitem", "dataitem", "treeitem", "group", "text", "custom"),
    "conversation": ("listitem", "dataitem", "treeitem", "group", "text", "custom"),
    "row": ("listitem", "dataitem", "treeitem"),
    "item": ("listitem", "dataitem", "treeitem", "menuitem"),
}


def _score_element_match(el: Any, query: str) -> float:
    """Score how well a GroundedElement matches a natural-language label/role query (0.0..1.0)."""
    q = (query or "").strip().lower()
    if not q:
        return 0.5
    label = str(getattr(el, "label", "") or "").strip().lower()
    role = str(getattr(el, "role", "") or "").strip().lower()
    anchor = str(getattr(el, "anchor_text", "") or "").strip().lower()
    haystack = f"{label} {role} {anchor}".strip()

    if label == q:
        return 1.0
    if label.startswith(q):
        return 0.94
    if q in label:
        return 0.88
    anchor_score = 0.78 if q in anchor else 0.0

    role_boost = 0.0
    for alias, target_roles in _ROLE_ALIASES.items():
        if alias in q and role in target_roles:
            role_boost = 0.34
            if any(k in haystack for k in ("search", "url", "find", "address", "query", "खोज")):
                role_boost += 0.28
            break

    q_clean = re.sub(r"[^\w\s\u0900-\u097f]", " ", q).strip()
    label_clean = re.sub(r"[^\w\s\u0900-\u097f]", " ", label).strip()
    q_tokens = [
        t
        for t in re.split(r"[\s_\-]+", q_clean)
        if len(t) >= 2 and t not in {"the", "bar", "box", "button", "btn", "click", "on", "open", "chat", "contact", "conversation", "row", "item", "चैट", "खोलो", "पर", "क्लिक"}
    ]
    if q_tokens:
        hay_tokens = set(re.split(r"[\s_\-]+", f"{label_clean} {role} {anchor}"))
        hits = sum(
            1 for t in q_tokens
            if (t in haystack) or any(difflib.SequenceMatcher(None, t, ht).ratio() >= 0.80 for ht in hay_tokens if len(ht) >= 3)
        )
        token_score = (hits / len(q_tokens)) * 0.82
        if hits == len(q_tokens):
            token_score = max(token_score, 0.86)
    else:
        token_score = 0.0

    fuzzy = max(
        difflib.SequenceMatcher(None, q_clean, label_clean).ratio() if label_clean else 0.0,
        difflib.SequenceMatcher(None, q, role).ratio() if role else 0.0,
    )
    return min(0.99, max(anchor_score, token_score, fuzzy * 0.85) + role_boost)


def capture_jpeg_b64(max_width: int = 1024, quality: int = 62, allow_synthetic: bool = True) -> tuple[str, int, int, bool]:
    """Capture desktop resized as compact JPEG base64 (safe for Live API video frames)."""
    global LAST_CAPTURED_RECT
    img, rect, is_synth = capture_screen_with_rect(allow_synthetic=allow_synthetic)
    LAST_CAPTURED_RECT = dict(rect)
    orig_w, orig_h = img.size
    if orig_w > max_width:
        scale = max_width / orig_w
        img = img.resize((max_width, max(1, int(orig_h * scale))))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    # If streaming over WebRTC DataChannel (64 KiB SCTP cap), shrink gently if > 46 KiB
    raw = buf.getvalue()
    if len(raw) > 46_000:
        img = img.resize((min(768, img.width), max(1, int(img.height * min(768, img.width) / img.width))))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=48, optimize=True)
        raw = buf.getvalue()
    return base64.b64encode(raw).decode("ascii"), orig_w, orig_h, is_synth


# Tool declarations in Gemini Live Interactions API format
LIVE_PC_TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "control_app_ui",
        "description": "Control ANY part of Holi's UI, tabs, toolbar, overlay, drawers, themes, gestures, snap/clap triggers, notepad, or mini-browser immediately.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "Action like open, close, toggle, switch_tab, set_theme, set_language, sync_now"},
                "target": {"type": "string", "description": "Target panel/tab/button (e.g., mini_browser, notepad, studio, settings, memory, power, aurora)"},
                "value": {"type": "string", "description": "Optional value"},
            },
            "required": ["action", "target"],
        },
    },
    {
        "type": "function",
        "name": "update_app_setting",
        "description": "Update any non-secret HoliConfig setting (never accepts API keys/secrets).",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string"},
                "value": {"type": "string"},
            },
            "required": ["key", "value"],
        },
    },
    {
        "type": "function",
        "name": "customize_companion",
        "description": "Customize Holi's avatar or orbit appearance (colors, bindi, jhumka, hair sway, glow, scale, expressions).",
        "parameters": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "enum": ["avatar", "orbit"]},
                "patch_json": {"type": "string", "description": "JSON object of customization properties"},
            },
            "required": ["target", "patch_json"],
        },
    },
    {
        "type": "function",
        "name": "control_mini_browser",
        "description": "Open/close Holi's floating overlay Mini-Browser or search/show a video or article inside it.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["open", "close", "search"]},
                "query": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "type": "function",
        "name": "set_gaze_mode",
        "description": "Switch companion gaze tracking mode (off, cursor, eye, auto).",
        "parameters": {
            "type": "object",
            "properties": {"mode": {"type": "string", "enum": ["off", "cursor", "eye", "auto"]}},
            "required": ["mode"],
        },
    },
    {
        "type": "function",
        "name": "visual_camera_look",
        "description": "Automatically activate the default camera (HP Wide Vision) and answer a visual question about the user or held object.",
        "parameters": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
    },
    {
        "type": "function",
        "name": "set_speaker_gender",
        "description": "Set speaker grammatical addressing override (auto, male, female).",
        "parameters": {
            "type": "object",
            "properties": {"gender": {"type": "string", "enum": ["auto", "male", "female"]}},
            "required": ["gender"],
        },
    },
    {
        "type": "function",
        "name": "manage_note",
        "description": "Create, append, prepend, insert under section, add checklist, move, or replace a note in Samsung Notes-style nested folders.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["create", "append", "prepend", "insert_under_section", "add_checklist", "move", "replace"]},
                "content": {"type": "string"},
                "folder_path": {"type": "string"},
                "title": {"type": "string"},
                "section_heading": {"type": "string"},
            },
            "required": ["action", "content"],
        },
    },
    {
        "type": "function",
        "name": "take_screenshot",
        "description": "Take a smart Windows screenshot (fullscreen, all_monitors, active_window, window, interface, interactive).",
        "parameters": {
            "type": "object",
            "properties": {
                "scope": {"type": "string", "enum": ["fullscreen", "all_monitors", "active_window", "window", "interface", "interactive"]},
                "target_title": {"type": "string"},
            },
            "required": ["scope"],
        },
    },
    {
        "type": "function",
        "name": "remember_memory",
        "description": "Save a verified long-term personal/episodic/semantic/preference memory.",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "memory_type": {"type": "string", "enum": ["personal", "episodic", "semantic", "preference", "relationship"]},
            },
            "required": ["content"],
        },
    },
    {
        "type": "function",
        "name": "recall_memories",
        "description": "Search verified long-term memories.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "forget_memory",
        "description": "Mark a memory as forgotten so it is never recalled or re-learned.",
        "parameters": {
            "type": "object",
            "properties": {"query_or_id": {"type": "string"}},
            "required": ["query_or_id"],
        },
    },
    {
        "type": "function",
        "name": "start_dictation",
        "description": "Start Wispr Flow-style smart voice dictation at the active Windows cursor.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "stop_dictation",
        "description": "Stop smart voice dictation and finalize text.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "open_url",
        "description": "Open a website URL in a new browser tab on the user's Windows PC.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "Full URL starting with https://"}},
            "required": ["url"],
        },
    },
    {
        "type": "function",
        "name": "search_web",
        "description": "Search Google or YouTube in a new browser tab on the user's Windows PC.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query text"},
                "engine": {"type": "string", "enum": ["google", "youtube"], "description": "Search engine"},
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "open_app",
        "description": "Open a Windows application (e.g., notepad, calculator, chrome, edge, explorer, settings, terminal, paint, task manager, vscode).",
        "parameters": {
            "type": "object",
            "properties": {"app_name": {"type": "string", "description": "App name to launch"}},
            "required": ["app_name"],
        },
    },
    {
        "type": "function",
        "name": "new_tab",
        "description": "Open a new tab in the active browser (Ctrl+T).",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "close_tab",
        "description": "Close the current tab in the active browser (Ctrl+W).",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "reopen_tab",
        "description": "Reopen the last closed browser tab (Ctrl+Shift+T).",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "switch_tab",
        "description": "Switch browser tabs (next, prev, or tab number 1-9).",
        "parameters": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["next", "prev"]},
                "tab_number": {"type": "integer", "description": "Optional 1..9 tab index"},
            },
        },
    },
    {
        "type": "function",
        "name": "copy_current_url",
        "description": "Copy the current browser address bar link (Ctrl+L then Ctrl+C) and return it.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "copy_selection",
        "description": "Copy currently selected text or item (Ctrl+C) and return clipboard contents.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "paste_text",
        "description": "Paste text (or current clipboard if text omitted) using Ctrl+V. Supports Hindi and English.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "Optional text to copy and paste"}},
        },
    },
    {
        "type": "function",
        "name": "type_text",
        "description": "Type any Hindi or English text into the currently focused field/app (via Unicode clipboard paste).",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Exact text to type"},
                "press_enter": {"type": "boolean", "description": "Press Enter after typing"},
            },
            "required": ["text"],
        },
    },
    {
        "type": "function",
        "name": "press_hotkey",
        "description": "Press a keyboard shortcut or key on Windows, e.g. 'ctrl+s', 'ctrl+z', 'ctrl+a', 'alt+tab', 'win+d', 'enter', 'escape', 'f5', 'volumeup', 'volumedown', 'volumemute'.",
        "parameters": {
            "type": "object",
            "properties": {"keys": {"type": "string", "description": "Key combination joined with '+'"}},
            "required": ["keys"],
        },
    },
    {
        "type": "function",
        "name": "click_screen",
        "description": "Click on the Windows screen using normalized coordinates (0 to 1000 for x and y).",
        "parameters": {
            "type": "object",
            "properties": {
                "norm_x": {"type": "number", "description": "X coordinate from 0 (left) to 1000 (right)"},
                "norm_y": {"type": "number", "description": "Y coordinate from 0 (top) to 1000 (bottom)"},
                "button": {"type": "string", "enum": ["left", "right"]},
                "double": {"type": "boolean"},
            },
            "required": ["norm_x", "norm_y"],
        },
    },
    {
        "type": "function",
        "name": "scroll_screen",
        "description": "Scroll up or down on the current Windows screen.",
        "parameters": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["down", "up"]},
                "amount": {"type": "integer", "description": "Scroll clicks (default 4)"},
            },
        },
    },
    {
        "type": "function",
        "name": "window_control",
        "description": "Control the active Windows window: minimize, maximize, close_window, switch_app, show_desktop.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["minimize", "maximize", "close_window", "switch_app", "show_desktop"],
                }
            },
            "required": ["action"],
        },
    },
    {
        "type": "function",
        "name": "run_powershell",
        "description": "Run a safe PowerShell command on Windows 10/11 x64 and return its output. Destructive/critical commands are automatically blocked.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "PowerShell command"}},
            "required": ["command"],
        },
    },
    {
        "type": "function",
        "name": "get_clipboard",
        "description": "Read and return the current text from the Windows clipboard.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "list_windows",
        "description": "List visible open window titles on the user's Windows desktop.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "focus_window",
        "description": "Bring a visible Windows application window to the front by partial title match.",
        "parameters": {
            "type": "object",
            "properties": {"title": {"type": "string", "description": "Partial window title to focus"}},
            "required": ["title"],
        },
    },
    {
        "type": "function",
        "name": "file_search",
        "description": "Search filenames safely inside a user folder (Desktop, Documents, Downloads).",
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {"type": "string", "description": "Folder path on Windows"},
                "query": {"type": "string", "description": "Filename text to search for"},
            },
            "required": ["directory", "query"],
        },
    },
    {
        "type": "function",
        "name": "inspect_screen_elements",
        "description": "Inspect a Windows app window using deep UI Automation (supports WhatsApp Desktop/Web, Chrome, Edge, WebView2) + Set-of-Mark grounding. Skips Holi's own overlay automatically.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional text filter to match a button/chat/contact/element label"},
                "window_title": {"type": "string", "description": "Optional partial window title to target (e.g., 'WhatsApp', 'Edge', 'Chrome')"},
                "focus_window": {"type": "boolean", "description": "If true, bring the target window to front. Leave false/omitted for background checks."},
            },
        },
    },
    {
        "type": "function",
        "name": "click_element",
        "description": "Click an exact UI element by element_id (from inspect_screen_elements) OR by label text using deep Windows UIA (supports WhatsApp chat rows, buttons, search bars, menus) across DPI scaling.",
        "parameters": {
            "type": "object",
            "properties": {
                "element_id": {"type": "integer", "description": "Element ID from inspect_screen_elements"},
                "label": {"type": "string", "description": "Visible label/name of button, chat contact, link, or input"},
                "window_title": {"type": "string", "description": "Optional partial window title to focus & search (e.g., 'WhatsApp')"},
                "button": {"type": "string", "enum": ["left", "right"]},
                "double": {"type": "boolean"},
            },
        },
    },
    {
        "type": "function",
        "name": "log_issue_or_request",
        "description": "Record a user-dictated bug report, UI issue, system upgrade idea, or new feature request into Holi's centralized Issue & Task Log for batch review.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short 4-12 word summary of the issue, upgrade, or request"},
                "details": {"type": "string", "description": "Full user request, reproduction steps, or context"},
                "kind": {"type": "string", "enum": ["upgrade", "feature_request", "issue", "ui_error", "command_failure"]},
                "severity": {"type": "string", "enum": ["low", "medium", "high"]},
            },
            "required": ["title"],
        },
    },
    {
        "type": "function",
        "name": "list_issue_log",
        "description": "Read full history entries and open counts from Holi's centralized Issue & Task Log.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["all", "open", "reviewing", "resolved", "dismissed"]},
                "kind": {"type": "string", "enum": ["all", "ui_error", "command_failure", "issue", "upgrade", "feature_request"]},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "type": "function",
        "name": "position_window",
        "description": "Position, snap, resize, or move a browser or app window across the screen or to another monitor using DPI-aware workArea bounds.",
        "parameters": {
            "type": "object",
            "properties": {
                "window_title": {"type": "string", "description": "Optional partial window title (e.g., 'Chrome', 'Edge', 'WhatsApp', 'browser'); empty uses foreground window"},
                "position": {
                    "type": "string",
                    "enum": ["left", "right", "top", "bottom", "top_left", "top_right", "bottom_left", "bottom_right", "center", "maximize", "minimize", "next_monitor"],
                },
            },
            "required": ["position"],
        },
    },
    {
        "type": "function",
        "name": "system_sleep",
        "description": "Put the Windows 10/11 PC into sleep/suspend mode cleanly (safe sleep, NOT shutdown).",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "install_software",
        "description": "Install external software or packages on Windows x64 via winget, choco, scoop, npm, or pip (tracked in Background Tasks log; requires allow_external_installs enabled in Settings).",
        "parameters": {
            "type": "object",
            "properties": {
                "package": {"type": "string", "description": "Package ID or name (e.g., 'VideoLAN.VLC', 'Git.Git', 'opencode-ai')"},
                "manager": {"type": "string", "enum": ["winget", "choco", "scoop", "npm", "pip"]},
            },
            "required": ["package"],
        },
    },
    {
        "type": "function",
        "name": "clear_conversation_context",
        "description": "Clear Holi's persistent conversation memory/context history immediately.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "list_background_tasks",
        "description": "Check live status and progress of running or recent background commands, npm/OpenCode scripts, and software installations without popping up windows.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["all", "running", "completed", "failed"]},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "type": "function",
        "name": "predict_potential_issues",
        "description": "Run Holi's local proactive issue predictor to forecast quota exhaustion, recurring PowerShell/npm or UIA errors, stalled background tasks, storage rotation, and Windows x64 toolchain issues before they happen.",
        "parameters": {
            "type": "object",
            "properties": {
                "include_dismissed": {"type": "boolean", "description": "If true, include previously dismissed advisories."},
            },
        },
    },
    {
        "type": "function",
        "name": "apply_preventive_fix",
        "description": "Apply a safe, non-destructive preventive action recommended by predict_potential_issues (prune_resolved_logs, clear_finished_tasks, export_log_backup, compact_conversation_memory, or dismiss_prediction).",
        "parameters": {
            "type": "object",
            "properties": {
                "action_id": {
                    "type": "string",
                    "enum": [
                        "prune_resolved_logs",
                        "clear_finished_tasks",
                        "export_log_backup",
                        "compact_conversation_memory",
                        "dismiss_prediction",
                    ],
                },
                "prediction_id": {"type": "string", "description": "Optional prediction ID (required when dismissing)."},
            },
            "required": ["action_id"],
        },
    },
    {
        "type": "function",
        "name": "control_overlay",
        "description": "Control Holi's floating desktop overlay & live voice UI: move to any desktop position or coordinates, resize by percentage, toggle mic active/inactive, toggle captions on/off, switch orbit vs companion mode, or set caption language (hinglish/en/hi).",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["move", "resize", "mic_on", "mic_off", "toggle_mic", "captions_on", "captions_off", "toggle_captions", "set_mode", "set_caption_lang", "auto_pos_on", "auto_pos_off", "show", "hide"],
                },
                "position": {
                    "type": "string",
                    "description": "Target position for move: top_left, top_right, bottom_left, bottom_right, center, left, right, top, bottom, next_monitor, or 'x,y' pixel coords.",
                },
                "x": {"type": "integer", "description": "Optional explicit desktop X coordinate"},
                "y": {"type": "integer", "description": "Optional explicit desktop Y coordinate"},
                "scale_pct": {"type": "integer", "description": "Target overlay scale percentage (50 to 220)"},
                "delta_pct": {"type": "integer", "description": "Relative scale change percentage (e.g. +20 or -20)"},
                "mode": {"type": "string", "enum": ["orbit", "companion"]},
                "caption_lang": {"type": "string", "enum": ["hinglish", "en", "hi"]},
            },
            "required": ["action"],
        },
    },
    {
        "type": "function",
        "name": "generate_caption_image",
        "description": "Generate an AI image from a text prompt and display it as an inline preview directly inside Holi's Captions section.",
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Detailed description of the image to generate"},
                "aspect_ratio": {"type": "string", "description": "Optional aspect ratio: 1:1, 16:9, 9:16, 4:3, 3:4"},
            },
            "required": ["prompt"],
        },
    },
]


class LivePCActionExecutor:
    """Executes real-time Windows x64 actions requested by Gemini Live or voice parser."""

    def __init__(
        self,
        driver: DesktopDriver,
        code_runner: CodeRunner,
        safety_gate: SafetyGate,
        parser: Any | None = None,
        issue_log: Any | None = None,
        conversation_store: Any | None = None,
        task_tracker: Any | None = None,
        config_store: Any | None = None,
        proactive_guard: Any | None = None,
    ) -> None:
        self.driver = driver
        self.code_runner = code_runner
        self.safety_gate = safety_gate
        self.parser = parser
        self.issue_log = issue_log
        self.conversation_store = conversation_store
        self.task_tracker = task_tracker
        self.config_store = config_store
        self.proactive_guard = proactive_guard
        self._last_elements: list[Any] = []
        self._last_clipboard_sim = "https://example.com"
        if _IS_WIN:
            enable_windows_dpi_awareness()

    def _auto_log_failure(
        self,
        tool_name: str,
        args: dict[str, Any],
        result: dict[str, Any],
    ) -> None:
        if self.issue_log is None or tool_name in ("log_issue_or_request", "list_issue_log"):
            return
        if result.get("ok", True) or result.get("blocked", False):
            return
        err = str(result.get("error") or result.get("message") or "Command failed").strip()
        is_ui = tool_name in ("inspect_screen_elements", "click_element", "click_screen", "focus_window") or "ui element" in err.lower() or "uia" in err.lower()
        kind = "ui_error" if is_ui else "command_failure"
        label_part = str(args.get("label") or args.get("query") or args.get("window_title") or args.get("app_name") or "").strip()
        title = f"{tool_name} failed" + (f" ({label_part[:42]})" if label_part else "")
        ctx: dict[str, Any] = {"tool": tool_name, "args": {k: str(v)[:120] for k, v in (args or {}).items()}}
        if isinstance(result.get("diagnostics"), dict):
            ctx.update(result["diagnostics"])
        try:
            self.issue_log.record_entry(
                title=title,
                details=err,
                kind=kind,
                severity="medium" if is_ui else "high",
                source="auto_pc_tool",
                context=ctx,
            )
        except Exception:
            pass

    async def execute_tool(
        self,
        name: str,
        args: dict[str, Any] | None = None,
        backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS,
    ) -> dict[str, Any]:
        args = args or {}
        if self.safety_gate.is_killed():
            return {"ok": False, "tool": name, "error": "Emergency STOP is active. Reset safety first."}

        res = await self._execute_tool_inner(name, args, backend)
        self._auto_log_failure(name, args, res)
        return res

    async def _execute_tool_inner(
        self,
        name: str,
        args: dict[str, Any],
        backend: ExecutionBackend = ExecutionBackend.LOCAL_WINDOWS,
    ) -> dict[str, Any]:
        is_sandbox = backend == ExecutionBackend.DRY_RUN_SANDBOX

        try:
            if name == "log_issue_or_request":
                if self.issue_log is None:
                    return {"ok": False, "tool": name, "error": "Issue & Task Log store is not attached"}
                entry = self.issue_log.record_entry(
                    title=str(args.get("title", "")).strip(),
                    details=str(args.get("details", "")).strip(),
                    kind=str(args.get("kind", "upgrade")).strip().lower(),
                    severity=str(args.get("severity", "medium")).strip().lower(),
                    source="voice",
                    context={"dictated_via": "live_voice"},
                )
                return {
                    "ok": True,
                    "tool": name,
                    "entry": entry,
                    "message": f"Logged {entry['id']} ({entry['kind']}): {entry['title']}",
                }

            if name == "list_issue_log":
                if self.issue_log is None:
                    return {"ok": False, "tool": name, "error": "Issue & Task Log store is not attached"}
                items = self.issue_log.list_entries(
                    kind=str(args.get("kind", "all")),
                    status=str(args.get("status", "open")),
                    limit=max(1, min(30, int(args.get("limit", 10)))),
                )
                st = self.issue_log.stats()
                summary = "; ".join(f"[{e['id']}] {e['title']} ({e['kind']})" for e in items[:8])
                return {
                    "ok": True,
                    "tool": name,
                    "stats": st,
                    "entries": items,
                    "message": f"{st['open']} open item(s)." + (f" {summary}" if summary else ""),
                }
            if name == "open_url":
                url = str(args.get("url", "")).strip()
                if not url:
                    return {"ok": False, "error": "Missing URL"}
                if not re.match(r"^https?://", url, flags=re.IGNORECASE):
                    url = "https://" + url
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "message": f"Would open URL: {url}"}
                webbrowser.open_new_tab(url)
                return {"ok": True, "tool": name, "message": f"Opened {url} in browser"}

            if name == "search_web":
                query = str(args.get("query", "")).strip()
                engine = str(args.get("engine", "google")).lower()
                encoded = urllib.parse.quote_plus(query)
                url = (
                    f"https://www.youtube.com/results?search_query={encoded}"
                    if engine == "youtube"
                    else f"https://www.google.com/search?q={encoded}"
                )
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "url": url, "message": f"Would search {engine}: {query}"}
                webbrowser.open_new_tab(url)
                return {"ok": True, "tool": name, "url": url, "message": f"Searched {engine} for '{query}'"}

            if name == "open_app":
                raw_name = str(args.get("app_name", "")).strip().lower()
                if not raw_name:
                    return {"ok": False, "tool": name, "error": "Missing app_name"}
                target = _APP_ALIASES.get(raw_name, raw_name)
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "message": f"Would launch app: {target}"}
                ok, method, err_msg = _launch_app_win32(raw_name, target)
                if ok:
                    return {"ok": True, "tool": name, "method": method, "message": f"Launched {raw_name} ({method})"}
                return {"ok": False, "tool": name, "error": f"Failed to launch '{raw_name}': {err_msg}"}

            if name == "position_window":
                pos = str(args.get("position", "center")).strip().lower()
                wt = str(args.get("window_title", "")).strip()
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "position": pos, "message": f"[Sandbox] Would position '{wt or 'active window'}' -> {pos}"}
                ok, msg = _position_window_win32(wt, pos)
                return {"ok": ok, "tool": name, "position": pos, "message": msg if ok else None, "error": None if ok else msg}

            if name == "system_sleep":
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "message": "[Sandbox] Would put PC to sleep"}
                try:
                    subprocess.Popen(
                        ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
                        creationflags=0x08000000,
                    )
                    return {"ok": True, "tool": name, "message": "Putting Windows PC to sleep now."}
                except Exception as exc:
                    return {"ok": False, "tool": name, "error": f"Failed to trigger sleep: {exc}"}

            if name == "install_software":
                pkg = str(args.get("package", "")).strip()
                mgr = str(args.get("manager", "winget")).strip().lower()
                if not pkg:
                    return {"ok": False, "tool": name, "error": "Missing package name or ID"}
                if not re.match(r"^[A-Za-z0-9._@/:+-]+$", pkg):
                    return {"ok": False, "blocked": True, "tool": name, "error": f"Unsafe characters in package name: {pkg}"}
                allowed = bool(self.config_store and getattr(self.config_store.config, "allow_external_installs", False))
                if not allowed and not is_sandbox:
                    return {
                        "ok": False,
                        "blocked": True,
                        "tool": name,
                        "error": "External software installation is currently disabled. Enable 'Allow External Software Installs' in Settings first.",
                    }
                cmd_map = {
                    "winget": f"winget install --id '{pkg}' -e --accept-source-agreements --accept-package-agreements",
                    "choco": f"choco install '{pkg}' -y",
                    "scoop": f"scoop install '{pkg}'",
                    "npm": f"npm.cmd install -g '{pkg}'",
                    "pip": f"python -m pip install '{pkg}'",
                }
                install_cmd = cmd_map.get(mgr, cmd_map["winget"])
                res = await self.code_runner.execute(
                    install_cmd,
                    shell="powershell",
                    backend=backend,
                    timeout_seconds=180,
                    task_name=f"Install {pkg} ({mgr})",
                    category="install",
                )
                out = (res.get("stdout", "") or res.get("stderr", "")).strip()[:900]
                return {
                    "ok": res.get("status") != "error",
                    "tool": name,
                    "task_id": res.get("task_id", ""),
                    "output": out,
                    "error": res.get("stderr", "").strip()[:500] if res.get("status") == "error" else None,
                    "message": out[:200] or f"Install command finished for {pkg}",
                }

            if name == "clear_conversation_context":
                if self.conversation_store is None:
                    return {"ok": False, "tool": name, "error": "Conversation memory store not attached"}
                removed = self.conversation_store.clear()
                return {"ok": True, "tool": name, "cleared_turns": removed, "message": f"Cleared {removed} conversation turn(s). Starting fresh!"}

            if name == "list_background_tasks":
                if self.task_tracker is None:
                    return {"ok": False, "tool": name, "error": "Background task tracker not attached"}
                items = self.task_tracker.list_tasks(
                    status=str(args.get("status", "all")),
                    limit=max(1, min(40, int(args.get("limit", 12)))),
                )
                summary = "; ".join(f"[{t['id']}] {t['name']} ({t['status']} {t['progress']}%)" for t in items[:6])
                return {"ok": True, "tool": name, "tasks": items, "count": len(items), "message": summary or "No background tasks yet."}

            if name == "new_tab":
                return await self._hotkey_action(name, "ctrl+t", is_sandbox, "Opened a new browser tab")

            if name == "close_tab":
                return await self._hotkey_action(name, "ctrl+w", is_sandbox, "Closed the current tab")

            if name == "reopen_tab":
                return await self._hotkey_action(name, "ctrl+shift+t", is_sandbox, "Reopened the last closed tab")

            if name == "switch_tab":
                tab_num = args.get("tab_number")
                if tab_num and 1 <= int(tab_num) <= 9:
                    return await self._hotkey_action(name, f"ctrl+{int(tab_num)}", is_sandbox, f"Switched to tab {int(tab_num)}")
                direction = str(args.get("direction", "next")).lower()
                combo = "ctrl+shift+tab" if direction == "prev" else "ctrl+tab"
                return await self._hotkey_action(name, combo, is_sandbox, f"Switched to {direction} tab")

            if name == "copy_current_url":
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "clipboard": self._last_clipboard_sim, "message": f"Simulated copying URL: {self._last_clipboard_sim}"}
                win32_press_hotkey("ctrl+l")
                time.sleep(0.12)
                win32_press_hotkey("ctrl+c")
                time.sleep(0.15)
                clip = win32_get_clipboard()
                return {"ok": True, "tool": name, "clipboard": clip, "message": f"Copied link: {clip[:120]}"}

            if name == "copy_selection":
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "clipboard": self._last_clipboard_sim, "message": "Simulated Ctrl+C copy"}
                win32_press_hotkey("ctrl+c")
                time.sleep(0.15)
                clip = win32_get_clipboard()
                return {"ok": True, "tool": name, "clipboard": clip, "message": f"Copied selection ({len(clip)} chars)"}

            if name == "paste_text":
                text = args.get("text")
                if text is not None and str(text) != "":
                    if is_sandbox or not _IS_WIN:
                        self._last_clipboard_sim = str(text)
                        return {"ok": True, "simulated": True, "tool": name, "message": f"Simulated pasting: {str(text)[:80]}"}
                    win32_set_clipboard(str(text))
                    time.sleep(0.06)
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "message": "Simulated Ctrl+V paste"}
                win32_press_hotkey("ctrl+v")
                return {"ok": True, "tool": name, "message": "Pasted text (Ctrl+V)"}

            if name == "type_text":
                text = str(args.get("text", ""))
                press_enter = bool(args.get("press_enter", False))
                if is_sandbox or not _IS_WIN:
                    self._last_clipboard_sim = text
                    return {"ok": True, "simulated": True, "tool": name, "message": f"Simulated typing '{text[:80]}' (enter={press_enter})"}
                win32_set_clipboard(text)
                time.sleep(0.08)
                win32_press_hotkey("ctrl+v")
                if press_enter:
                    time.sleep(0.06)
                    win32_press_hotkey("enter")
                return {"ok": True, "tool": name, "message": f"Typed '{text[:80]}'"}

            if name == "press_hotkey":
                keys = str(args.get("keys", "")).strip()
                if not keys:
                    return {"ok": False, "error": "Missing keys"}
                return await self._hotkey_action(name, keys, is_sandbox, f"Pressed hotkey {keys}")

            if name == "click_screen":
                nx = float(args.get("norm_x", 500))
                ny = float(args.get("norm_y", 500))
                button = str(args.get("button", "left")).lower()
                double = bool(args.get("double", False))
                rect = dict(LAST_CAPTURED_RECT) if LAST_CAPTURED_RECT.get("width", 0) > 10 else get_primary_monitor_rect()
                px, py = norm_to_physical_pixel(nx, ny, rect)
                if is_sandbox or not _IS_WIN:
                    return {
                        "ok": True,
                        "simulated": True,
                        "tool": name,
                        "px": px,
                        "py": py,
                        "monitor_rect": rect,
                        "message": f"Simulated {button} click at norm ({nx:.0f}, {ny:.0f}) -> physical ({px}, {py})",
                    }
                act = "right_click" if button == "right" else ("double_click" if double else "click")
                res = await self.driver.execute(act, {"x": px, "y": py}, backend=ExecutionBackend.LOCAL_WINDOWS)
                return {
                    "ok": res.get("status") == "ok",
                    "tool": name,
                    "px": px,
                    "py": py,
                    "monitor_rect": rect,
                    "message": f"Clicked ({px}, {py}) [{act}]",
                }

            if name == "inspect_screen_elements":
                q = str(args.get("query", "")).strip().lower()
                wt = str(args.get("window_title", "")).strip()
                should_focus = bool(args.get("focus_window", False))
                if self.parser is None:
                    return {"ok": False, "tool": name, "error": "Grounding parser not attached"}
                if wt and should_focus and _IS_WIN and not is_sandbox:
                    _focus_window_win32(wt)
                    time.sleep(0.12)
                parsed = await self.parser.parse(
                    prefer_synthetic=(is_sandbox or not _IS_WIN),
                    include_uia=True,
                    max_elements=80,
                    window_title=wt,
                    query=q,
                )
                _set_last_captured_rect(getattr(self.parser, "last_monitor_rect", None))
                self._last_elements = list(parsed.elements)
                if q:
                    scored_matches = [
                        (_score_element_match(el, q), el)
                        for el in parsed.elements
                    ]
                    scored_matches = [(sc, el) for sc, el in scored_matches if sc >= 0.40]
                    scored_matches.sort(key=lambda item: (-item[0], 0 if item[1].source == "uia" else 1))
                    matched = [el for _, el in scored_matches]
                else:
                    matched = list(parsed.elements)
                summary = [
                    {
                        "id": el.id,
                        "label": el.label,
                        "role": el.role,
                        "source": el.source,
                        "norm_center": [
                            round(el.bbox.norm_x + el.bbox.norm_w / 2, 1),
                            round(el.bbox.norm_y + el.bbox.norm_h / 2, 1),
                        ],
                        "px_center": list(el.bbox.center),
                    }
                    for el in matched[:25]
                ]
                uia_obj = getattr(self.parser, "uia", None)
                diag = {
                    **get_windows_diagnostics(),
                    "uia_strategy": getattr(uia_obj, "last_strategy", ""),
                    "uia_target_window": getattr(uia_obj, "last_target_title", ""),
                    "uia_scanned": getattr(uia_obj, "last_scanned", 0),
                    "uia_error": getattr(uia_obj, "last_error", ""),
                }
                short_txt = "; ".join(f"[{it['id']}] {it['label']} ({it['role']})" for it in summary[:16])
                return {
                    "ok": True,
                    "tool": name,
                    "count": len(summary),
                    "elements": summary,
                    "monitor_rect": dict(LAST_CAPTURED_RECT),
                    "diagnostics": diag,
                    "message": short_txt or f"No matching UI elements found (strategy={diag['uia_strategy']}, error={diag['uia_error'] or 'none'})",
                }

            if name == "click_element":
                eid = args.get("element_id")
                label_q = str(args.get("label", "")).strip().lower()
                wt = str(args.get("window_title", "")).strip()
                button = str(args.get("button", "left")).lower()
                double = bool(args.get("double", False))

                if wt and _IS_WIN and not is_sandbox:
                    _focus_window_win32(wt)
                    time.sleep(0.12)

                async def _refresh_elements() -> None:
                    if self.parser is None:
                        return
                    parsed_now = await self.parser.parse(
                        prefer_synthetic=(is_sandbox or not _IS_WIN),
                        include_uia=True,
                        max_elements=80,
                        window_title=wt,
                        query=label_q,
                    )
                    _set_last_captured_rect(getattr(self.parser, "last_monitor_rect", None))
                    self._last_elements = list(parsed_now.elements)

                def _pick_target(min_score: float = 0.48) -> Any:
                    if eid is not None:
                        found = next((el for el in self._last_elements if el.id == int(eid)), None)
                        if found is not None:
                            return found
                    if label_q:
                        scored_cands = [
                            (_score_element_match(el, label_q), el)
                            for el in self._last_elements
                        ]
                        scored_cands = [(sc, el) for sc, el in scored_cands if sc >= min_score]
                        if scored_cands:
                            scored_cands.sort(key=lambda item: (-item[0], 0 if item[1].source == "uia" else 1, -item[1].confidence))
                            return scored_cands[0][1]
                    return None

                if not self._last_elements or wt:
                    await _refresh_elements()

                target = _pick_target(0.48)
                # If stale cache missed (e.g., new menu/chat opened or scrolled), re-parse fresh targeted tree
                if target is None and self.parser is not None:
                    await _refresh_elements()
                    target = _pick_target(0.48) or _pick_target(0.38)

                # Deep live UIA lookup fallback (crucial for WhatsApp Web/Desktop virtualized chat lists & Insider builds!)
                if target is None and label_q and self.parser is not None and hasattr(self.parser, "uia"):
                    for attempt in range(2):
                        try:
                            deep_hit = self.parser.uia.find_best_element(
                                query=label_q,
                                monitor_rect=dict(LAST_CAPTURED_RECT),
                                window_title=wt,
                            )
                            if deep_hit is not None:
                                target = deep_hit
                                break
                        except Exception:
                            if attempt == 0:
                                time.sleep(0.18)

                if target is None:
                    uia_obj = getattr(self.parser, "uia", None) if self.parser is not None else None
                    diag = {
                        **get_windows_diagnostics(),
                        "uia_strategy": getattr(uia_obj, "last_strategy", ""),
                        "uia_target_window": getattr(uia_obj, "last_target_title", ""),
                        "uia_scanned": getattr(uia_obj, "last_scanned", 0),
                        "uia_error": getattr(uia_obj, "last_error", ""),
                    }
                    hints = ", ".join(f"[{el.id}] {el.label}" for el in self._last_elements[:6])
                    hint_msg = f" Visible elements: {hints}" if hints else ""
                    tip = (
                        " Tip: if this chat is scrolled off-screen in WhatsApp, focus WhatsApp, press Ctrl+F, type the contact name, and press Enter."
                        if ("whatsapp" in wt.lower() or "chat" in label_q)
                        else ""
                    )
                    err_detail = f" [UIA {diag['uia_strategy']}: {diag['uia_error']}]" if diag.get("uia_error") else ""
                    return {
                        "ok": False,
                        "tool": name,
                        "diagnostics": diag,
                        "error": f"UI element not found (id={eid}, label='{label_q}', window='{wt}').{err_detail}{hint_msg}{tip}",
                    }

                rect = dict(LAST_CAPTURED_RECT) if LAST_CAPTURED_RECT.get("width", 0) > 10 else get_primary_monitor_rect()
                cx, cy = target.bbox.center
                # target.bbox is now strictly monitor-local, so adding monitor origin gives exact physical desktop px
                px, py = rect.get("left", 0) + cx, rect.get("top", 0) + cy
                if is_sandbox or not _IS_WIN:
                    return {
                        "ok": True,
                        "simulated": True,
                        "tool": name,
                        "element_id": target.id,
                        "label": target.label,
                        "role": target.role,
                        "source": target.source,
                        "px": px,
                        "py": py,
                        "monitor_rect": rect,
                        "message": f"Simulated click on [{target.id}] '{target.label}' ({target.source}) at ({px}, {py})",
                    }
                act = "right_click" if button == "right" else ("double_click" if double else "click")
                res = await self.driver.execute(act, {"x": px, "y": py}, backend=ExecutionBackend.LOCAL_WINDOWS)
                ok = res.get("status") == "ok"
                return {
                    "ok": ok,
                    "tool": name,
                    "element_id": target.id,
                    "label": target.label,
                    "role": target.role,
                    "source": target.source,
                    "px": px,
                    "py": py,
                    "monitor_rect": rect,
                    "message": (
                        f"Clicked [{target.id}] '{target.label}' at ({px}, {py})"
                        if ok
                        else f"Failed clicking [{target.id}] '{target.label}': {res.get('message', 'driver error')}"
                    ),
                }

            if name == "scroll_screen":
                direction = str(args.get("direction", "down")).lower()
                amount = max(1, min(20, int(args.get("amount", 4))))
                delta = -120 * amount if direction == "down" else 120 * amount
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "message": f"Simulated scroll {direction} ({amount})"}
                res = await self.driver.execute("scroll", {"delta": delta}, backend=ExecutionBackend.LOCAL_WINDOWS)
                return {"ok": res.get("status") == "ok", "tool": name, "message": f"Scrolled {direction} ({amount})"}

            if name == "window_control":
                act = str(args.get("action", "")).lower()
                mapping = {
                    "minimize": "win+down",
                    "maximize": "win+up",
                    "close_window": "alt+f4",
                    "switch_app": "alt+tab",
                    "show_desktop": "win+d",
                }
                combo = mapping.get(act)
                if not combo:
                    return {"ok": False, "error": f"Unknown window action: {act}"}
                return await self._hotkey_action(name, combo, is_sandbox, f"Window action: {act} ({combo})")

            if name == "get_clipboard":
                clip = self._last_clipboard_sim if (is_sandbox or not _IS_WIN) else win32_get_clipboard()
                return {"ok": True, "tool": name, "clipboard": clip, "message": f"Clipboard: {clip[:120]}"}

            if name == "list_windows":
                if is_sandbox or not _IS_WIN:
                    return {
                        "ok": True,
                        "simulated": True,
                        "tool": name,
                        "windows": ["Holi Live", "Microsoft Edge", "Notepad"],
                        "message": "Simulated windows: Holi Live, Microsoft Edge, Notepad",
                    }
                wins = _list_windows_win32()
                titles = [w["title"] for w in wins[:25]]
                return {"ok": True, "tool": name, "windows": titles, "message": ", ".join(titles[:8]) or "No visible windows"}

            if name == "focus_window":
                title_q = str(args.get("title", "")).strip()
                if is_sandbox or not _IS_WIN:
                    return {"ok": True, "simulated": True, "tool": name, "message": f"Simulated focusing window '{title_q}'"}
                msg = _focus_window_win32(title_q)
                return {"ok": msg.startswith("Focused"), "tool": name, "message": msg}

            if name == "file_search":
                directory = str(args.get("directory", "")).strip() or os.path.expanduser("~")
                query = str(args.get("query", "")).strip()
                if not query:
                    return {"ok": False, "tool": name, "error": "Missing search query"}
                hits, err = _safe_file_search(directory, query)
                if err:
                    return {"ok": False, "blocked": True, "tool": name, "error": err}
                return {
                    "ok": True,
                    "tool": name,
                    "matches": hits,
                    "message": f"Found {len(hits)} file(s): " + (", ".join(hits[:4]) if hits else "none"),
                }

            if name == "run_powershell":
                cmd = str(args.get("command", "")).strip()
                if not cmd:
                    return {"ok": False, "tool": name, "error": "Missing PowerShell command"}
                risk = classify_action_risk(ModalityLayer.CODE, "run_code", {"command": cmd})
                if risk == RiskLevel.CRITICAL:
                    return {
                        "ok": False,
                        "blocked": True,
                        "tool": name,
                        "risk_level": risk.value,
                        "error": f"Blocked CRITICAL command for safety: {cmd}",
                    }
                res = await self.code_runner.execute(
                    cmd,
                    shell="powershell",
                    backend=backend,
                    task_name=f"PowerShell: {cmd[:52]}",
                    category="powershell",
                )
                stdout = (res.get("stdout", "") or "").strip()[:1000]
                stderr = (res.get("stderr", "") or "").strip()[:800]
                ok = res.get("status") != "error"
                out = stdout or stderr
                return {
                    "ok": ok,
                    "tool": name,
                    "task_id": res.get("task_id", ""),
                    "exit_code": res.get("exit_code", 0),
                    "risk_level": risk.value,
                    "output": out,
                    "error": (stderr or f"PowerShell exited with code {res.get('exit_code')}") if not ok else None,
                    "message": out[:180] or ("PowerShell done" if ok else "PowerShell failed"),
                }

            if name == "predict_potential_issues":
                if self.proactive_guard is None:
                    return {"ok": False, "tool": name, "error": "ProactiveGuard engine unavailable."}
                include_dismissed = bool(args.get("include_dismissed", False))
                report = self.proactive_guard.analyze(include_dismissed=include_dismissed)
                top = report.get("predictions", [])[:3]
                summary = (
                    f"Health score {report['health_score']}/100 ({report['risk_level']} risk), {report['prediction_count']} advisory(s)."
                )
                if top:
                    summary += " Top: " + "; ".join(p["title"] for p in top)
                return {"ok": True, "tool": name, "report": report, "message": summary}

            if name == "apply_preventive_fix":
                if self.proactive_guard is None:
                    return {"ok": False, "tool": name, "error": "ProactiveGuard engine unavailable."}
                action_id = str(args.get("action_id", "")).strip()
                prediction_id = str(args.get("prediction_id", "")).strip()
                res = self.proactive_guard.apply_prevention(action_id, prediction_id=prediction_id)
                res["tool"] = name
                return res

            if name == "control_overlay":
                action = str(args.get("action", "")).strip().lower()
                if not action:
                    return {"ok": False, "tool": name, "error": "Missing overlay action"}
                payload: dict[str, Any] = {"action": action}
                for key in ("position", "mode", "caption_lang"):
                    if args.get(key) is not None and str(args.get(key)).strip():
                        payload[key] = str(args.get(key)).strip().lower()
                for key in ("x", "y", "scale_pct", "delta_pct"):
                    if args.get(key) is not None:
                        try:
                            payload[key] = int(args.get(key))
                        except Exception:
                            pass
                if "scale_pct" in payload:
                    payload["scale_pct"] = max(50, min(220, payload["scale_pct"]))
                if action == "set_caption_lang" and payload.get("caption_lang") in {"hinglish", "en", "hi"} and self.config_store is not None:
                    try:
                        self.config_store.apply_patch({"caption_language": payload["caption_lang"]})
                    except Exception:
                        pass
                if action == "set_mode" and payload.get("mode") in {"orbit", "companion"} and self.config_store is not None:
                    try:
                        self.config_store.apply_patch({"overlay_mode": payload["mode"]})
                    except Exception:
                        pass
                return {
                    "ok": True,
                    "tool": name,
                    "overlay_control": payload,
                    "message": f"Overlay command applied: {action}",
                }

            if name == "generate_caption_image":
                prompt = str(args.get("prompt", "")).strip()
                aspect = str(args.get("aspect_ratio", "1:1")).strip() or "1:1"
                if not prompt:
                    return {"ok": False, "tool": name, "error": "Missing image prompt"}
                if is_sandbox or not self.config_store or not (self.config_store.config.providers.cloud_api_key or "").strip():
                    return {
                        "ok": False,
                        "tool": name,
                        "error": "Add a valid Google AI Studio API Key in Settings to generate images inside Captions.",
                    }
                api_key = self.config_store.config.providers.cloud_api_key.strip()
                img_res = await _generate_gemini_image(api_key=api_key, prompt=prompt, aspect_ratio=aspect)
                img_res["tool"] = name
                return img_res

            return {"ok": False, "tool": name, "error": f"Unknown PC tool: {name}"}
        except Exception as exc:
            return {"ok": False, "tool": name, "error": str(exc)}

    async def _hotkey_action(self, tool_name: str, combo: str, is_sandbox: bool, msg: str) -> dict[str, Any]:
        if is_sandbox or not _IS_WIN:
            return {"ok": True, "simulated": True, "tool": tool_name, "hotkey": combo, "message": f"[Sandbox] {msg} ({combo})"}
        ok = win32_press_hotkey(combo)
        return {"ok": ok, "tool": tool_name, "hotkey": combo, "message": msg if ok else f"Failed hotkey {combo}"}


async def _generate_gemini_image(api_key: str, prompt: str, aspect_ratio: str = "1:1") -> dict[str, Any]:
    """Generate an image via Gemini Interactions API (Api-Revision: 2026-05-20, response_format schema)."""
    import httpx

    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
        "Api-Revision": "2026-05-20",
    }
    models = ("gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image")
    last_err = "Image generation failed"
    saw_quota_or_billing = False
    async with httpx.AsyncClient(timeout=60.0) as client:
        for mdl in models:
            try:
                body: dict[str, Any] = {
                    "model": mdl,
                    "input": [{"type": "text", "text": prompt}],
                }
                # Api-Revision 2026-05-20 removed generation_config.image_config -> use response_format
                if aspect_ratio and aspect_ratio in {"1:1", "16:9", "9:16", "4:3", "3:4"}:
                    body["response_format"] = {
                        "type": "image",
                        "aspect_ratio": aspect_ratio,
                        "image_size": "1K",
                    }
                resp = await client.post(
                    "https://generativelanguage.googleapis.com/v1beta/interactions",
                    headers=headers,
                    json=body,
                )
                if resp.status_code >= 400:
                    txt = resp.text[:280]
                    low = txt.lower()
                    if resp.status_code == 429 or "resource_exhausted" in low or "billing" in low or "limit: 0" in low or "free tier" in low:
                        saw_quota_or_billing = True
                    last_err = f"HTTP {resp.status_code} ({mdl}): {txt}"
                    continue
                data = resp.json()
                # Extract image from top-level output_image OR outputs/steps/content blocks
                img_b64 = ""
                mime = "image/png"
                out_img = data.get("output_image")
                if isinstance(out_img, dict) and out_img.get("data"):
                    img_b64 = str(out_img["data"])
                    mime = str(out_img.get("mime_type") or out_img.get("mimeType") or "image/png")
                if not img_b64:
                    for col_key in ("outputs", "steps"):
                        items = data.get(col_key)
                        if not isinstance(items, list):
                            continue
                        for it in reversed(items):
                            if not isinstance(it, dict):
                                continue
                            if it.get("type") == "image" and it.get("data"):
                                img_b64 = str(it["data"])
                                mime = str(it.get("mime_type") or it.get("mimeType") or "image/png")
                                break
                            sub = it.get("output_image")
                            if isinstance(sub, dict) and sub.get("data"):
                                img_b64 = str(sub["data"])
                                mime = str(sub.get("mime_type") or sub.get("mimeType") or "image/png")
                                break
                            content_blocks = it.get("content")
                            if isinstance(content_blocks, list):
                                for cb in reversed(content_blocks):
                                    if isinstance(cb, dict) and cb.get("type") == "image" and cb.get("data"):
                                        img_b64 = str(cb["data"])
                                        mime = str(cb.get("mime_type") or cb.get("mimeType") or "image/png")
                                        break
                            if img_b64:
                                break
                        if img_b64:
                            break
                if img_b64:
                    return {
                        "ok": True,
                        "model": mdl,
                        "prompt": prompt,
                        "mime_type": mime,
                        "image_data_url": f"data:{mime};base64,{img_b64}",
                        "message": f"Image generated for '{prompt[:60]}'.",
                    }
                last_err = f"Model {mdl} returned no image payload."
            except Exception as exc:
                last_err = f"{mdl}: {exc}"
    if saw_quota_or_billing:
        last_err = (
            "Gemini image models require a Paid Tier (billing enabled) Google AI Studio API key "
            "— Free Tier quota is not available for image generation. "
            f"Last response: {last_err}"
        )
    return {"ok": False, "error": last_err}


def parse_direct_voice_command(text: str) -> tuple[str | None, dict[str, Any], str]:
    """
    Fast local Hindi / Hinglish / English intent parser for instant voice commands
    (used when running without a Gemini API key, or as an offline quick-command fallback).
    Returns: (tool_name, args, spoken_hindi_reply)
    """
    raw = text.strip()
    low = raw.lower()

    # v4.13.0 Mini-Browser (overlay pop-over) — explicit external requests stay untouched!
    if any(k in low for k in ("close mini browser", "mini browser band", "मिनी ब्राउज़र बंद", "मिनी ब्राउजर बंद", "overlay browser close")):
        return ("control_mini_browser", {"action": "close"}, "मैंने मिनी ब्राउज़र बंद कर दिया है।")
    if any(k in low for k in ("open mini browser", "show mini browser", "mini browser kholo", "मिनी ब्राउज़र खोलो", "मिनी ब्राउजर खोलो")):
        return ("control_mini_browser", {"action": "open"}, "मैंने मिनी ब्राउज़र खोल दिया है।")
    if not any(b in low for b in ("chrome", "edge", "firefox", "external browser", "क्रोम", "एज")):
        m_show = re.search(r"(?:show\s+me\s+(?:a\s+)?video(?:\s+about|\s+of)?|video\s+dikhao|मुझे\s+.+?\s+वीडियो\s+दिखा|ये\s+वाली\s+वीडियो\s+दिखा)\s*(.*)$", raw, flags=re.IGNORECASE)
        if m_show:
            q = m_show.group(1).strip() or raw
            return ("control_mini_browser", {"action": "search", "query": q}, f"मैं मिनी ब्राउज़र में '{q}' दिखा रही हूँ।")

    # v4.13.0 Gaze / Eye Tracking / Auto-Switch
    if any(k in low for k in ("auto gaze on", "auto switch gaze", "auto tracking on", "ऑटो ट्रैकिंग चालू")):
        return ("set_gaze_mode", {"mode": "auto"}, "मैंने स्मार्ट ऑटो-स्विच गेज़ चालू कर दिया है।")
    if any(k in low for k in ("eye tracking off", "आई ट्रैकिंग बंद", "gaze off", "camera tracking off")):
        return ("set_gaze_mode", {"mode": "off"}, "मैंने आई ट्रैकिंग बंद कर दी है।")
    if any(k in low for k in ("eye tracking on", "आई ट्रैकिंग चालू", "enable eye tracking")):
        return ("set_gaze_mode", {"mode": "eye"}, "मैंने आई ट्रैकिंग चालू कर दी है।")
    if any(k in low for k in ("cursor gaze on", "follow mouse", "follow cursor", "कर्सर फॉलो")):
        return ("set_gaze_mode", {"mode": "cursor"}, "अब मेरी नज़र आपके माउस कर्सर को फॉलो करेगी।")

    # v4.13.0 Zero-permission Auto-Camera Visual Questions
    if any(k in low for k in ("main kaisa dikh raha", "main kaisi dikh rahi", "मैं कैसा दिख रहा", "मैं कैसी दिख रही", "how do i look", "mere haath mein kya", "मेरे हाथ में क्या", "what is in my hand", "ye dekhkar batao", "यह देखकर बताओ", "look at this")):
        return ("visual_camera_look", {"question": raw}, "मैं अभी कैमरा ऑन करके देख रही हूँ।")

    # v4.13.0 Speaker Gender Override
    if any(k in low for k in ("main ladka hoon", "i am male", "मैं पुरुष हूँ", "मैं लड़का हूँ")):
        return ("set_speaker_gender", {"gender": "male"}, "ठीक है, अब मैं तुम्हें पुल्लिंग में संबोधित करूँगी।")
    if any(k in low for k in ("main ladki hoon", "i am female", "मैं महिला हूँ", "मैं लड़की हूँ")):
        return ("set_speaker_gender", {"gender": "female"}, "ठीक है, अब मैं तुम्हें स्त्रीलिंग में संबोधित करूँगी।")
    if any(k in low for k in ("auto speaker gender", "reset gender")):
        return ("set_speaker_gender", {"gender": "auto"}, "स्पीकर जेंडर डिटेक्शन अब ऑटो मोड पर है।")

    # v4.13.0 Samsung Notes-Style Notepad Toggle (bare 'open notepad' / 'नोटपैड खोलो' keeps launching Windows Notepad!)
    if any(k in low for k in ("close holi notepad", "close my notes", "hide notepad", "notes hata do", "होली नोटपैड बंद", "नोटपैड छुपाओ", "नोट्स बंद")):
        return ("control_app_ui", {"action": "close", "target": "notepad"}, "मैंने होली नोटपैड बंद कर दिया है।")
    if any(k in low for k in ("open holi notepad", "show holi notepad", "open my notes", "show notepad", "notes open karo", "होली नोटपैड खोलो", "मेरा नोटपैड दिखाओ", "नोट्स खोलो")):
        return ("control_app_ui", {"action": "open", "target": "notepad"}, "मैंने होली नोटपैड खोल दिया है।")

    # v4.13.0 Smart Screenshot
    if any(k in low for k in ("take a screenshot", "take screenshot", "full screen screenshot", "स्क्रीनशॉट लो", "स्क्रीनशॉट ले लो")):
        if any(k in low for k in ("all monitor", "सभी मॉनिटर")):
            return ("take_screenshot", {"scope": "all_monitors"}, "मैं सभी मॉनिटर्स का स्क्रीनशॉट ले रही हूँ।")
        if any(k in low for k in ("this window", "active window", "is window", "इस विंडो")):
            return ("take_screenshot", {"scope": "active_window"}, "मैं अभी खुली विंडो का स्क्रीनशॉट ले रही हूँ।")
        if any(k in low for k in ("snip", "select area", "चुने हुए")):
            return ("take_screenshot", {"scope": "interactive"}, "मैं स्निपिंग टूल खोल रही हूँ।")
        return ("take_screenshot", {"scope": "fullscreen"}, "मैं पूरी स्क्रीन का स्क्रीनशॉट ले रही हूँ।")

    # v4.13.0 Wispr Flow Dictation
    if any(k in low for k in ("start dictation", "टाइपिंग शुरू करो", "डिक्टेशन ऑन करो")):
        return ("start_dictation", {}, "स्मार्ट डिक्टेशन चालू हो गया है, बोलना शुरू करें।")
    if any(k in low for k in ("stop dictation", "डिक्टेशन बंद करो", "टाइपिंग बंद करो")):
        return ("stop_dictation", {}, "मैंने स्मार्ट डिक्टेशन रोक दिया है।")

    # v4.13.0 Memory Remember / Forget
    m_rem = re.match(r"^(?:remember that|yaad rakhna ki|ये याद रखो कि|याद रखो कि)\s+(.+)$", raw, flags=re.IGNORECASE)
    if m_rem:
        return ("remember_memory", {"content": m_rem.group(1).strip(), "memory_type": "personal"}, "मैंने इसे आपकी लॉन्ग-टर्म मेमोरी में सेव करने के लिए भेज दिया है।")
    m_fgt = re.match(r"^(?:forget that|ye bhool jao ki|ये भूल जाओ कि|भूल जाओ कि)\s+(.+)$", raw, flags=re.IGNORECASE)
    if m_fgt:
        return ("forget_memory", {"query_or_id": m_fgt.group(1).strip()}, "मैं इसे आपकी मेमोरी से भूलने के लिए अपडेट कर रही हूँ।")

    # Image generation in Captions (Item #16)
    m_img = re.match(
        r"^(?:generate(?:\s+an?)?\s+image(?:\s+of)?|create(?:\s+an?)?\s+image(?:\s+of)?|draw(?:\s+me)?|इमेज\s+बनाओ|फोटो\s+बनाओ|तस्वीर\s+बनाओ)\s+(.+)$",
        raw,
        flags=re.IGNORECASE,
    )
    if m_img:
        pr = m_img.group(1).strip()
        return ("generate_caption_image", {"prompt": pr}, f"मैं कैप्शन सेक्शन में '{pr}' की इमेज बना रही हूँ।")

    # Overlay mode toggle (Orbit <-> Companion) (Item #17)
    if any(k in low for k in ("switch to orbit", "show orbit", "orbit mode", "ऑर्बिट मोड", "ऑर्बिट दिखाओ")):
        return ("control_overlay", {"action": "set_mode", "mode": "orbit"}, "मैंने ओवरले को ऑर्बिट मोड पर स्विच कर दिया है।")
    if any(k in low for k in ("switch to companion", "show companion", "companion mode", "avatar mode", "कंपेनियन मोड", "अवतार दिखाओ")):
        return ("control_overlay", {"action": "set_mode", "mode": "companion"}, "मैंने ओवरले को एआई कंपेनियन मोड पर स्विच कर दिया है।")

    # Caption language / script switching (Item #18)
    if "hinglish" in low and any(k in low for k in ("caption", "subtitle", "कैप्शन", "सबटाइटल")):
        return ("control_overlay", {"action": "set_caption_lang", "caption_lang": "hinglish"}, "कैप्शन भाषा अब हिंग्लिश पर सेट कर दी है।")
    if any(k in low for k in ("hindi caption", "caption hindi", "captions in hindi", "हिंदी कैप्शन")):
        return ("control_overlay", {"action": "set_caption_lang", "caption_lang": "hi"}, "कैप्शन भाषा अब हिंदी (देवनागरी) पर सेट कर दी है।")
    if any(k in low for k in ("english caption", "caption english", "captions in english", "इंग्लिश कैप्शन")):
        return ("control_overlay", {"action": "set_caption_lang", "caption_lang": "en"}, "Captions language is now set to English.")

    # Toggle Microphone active/inactive (Item #12)
    if any(k in low for k in ("mute mic", "turn off mic", "mic off", "microphone off", "stop mic", "माइक बंद", "माइक्रोफ़ोन बंद")):
        return ("control_overlay", {"action": "mic_off"}, "माइक बंद कर दिया गया है।")
    if any(k in low for k in ("unmute mic", "turn on mic", "mic on", "microphone on", "start mic", "माइक चालू", "माइक्रोफ़ोन चालू")):
        return ("control_overlay", {"action": "mic_on"}, "माइक चालू हो गया है, अब मैं सुन रही हूँ।")

    # Toggle Captions enable/disable (Item #12)
    if any(k in low for k in ("hide caption", "hide captions", "turn off caption", "disable caption", "captions off", "कैप्शन बंद", "कैप्शन छुपाओ", "सबटाइटल बंद")):
        return ("control_overlay", {"action": "captions_off"}, "मैंने लाइव कैप्शन बंद कर दिए हैं।")
    if any(k in low for k in ("show caption", "show captions", "turn on caption", "enable caption", "captions on", "कैप्शन चालू", "कैप्शन दिखाओ", "सबटाइटल चालू")):
        return ("control_overlay", {"action": "captions_on"}, "मैंने लाइव कैप्शन चालू कर दिए हैं।")

    # Resize overlay dynamically by percentage (Item #11)
    if any(k in low for k in ("overlay", "companion", "orbit", "avatar", "ओवरले", "अवतार", "ऑर्बिट")):
        m_rel = re.search(r"(increase|grow|bigger|larger|बढ़ा|बड़ा|decrease|shrink|smaller|reduce|घटा|छोटा).*?(\d{1,3})\s*%?", low)
        if m_rel:
            amt = int(m_rel.group(2))
            is_down = m_rel.group(1) in ("decrease", "shrink", "smaller", "reduce", "घटा", "छोटा")
            delta = -amt if is_down else amt
            return ("control_overlay", {"action": "resize", "delta_pct": delta}, f"ओवरले का साइज {abs(delta)} प्रतिशत {'छोटा' if is_down else 'बड़ा'} कर रही हूँ।")
        m_pct = re.search(r"(?:resize|size|scale|साइज|आकार).*?(\d{2,3})\s*%?", low) or re.search(r"(\d{2,3})\s*%", low)
        if m_pct and any(w in low for w in ("resize", "size", "scale", "साइज", "आकार", "%")):
            pct = max(50, min(220, int(m_pct.group(1))))
            return ("control_overlay", {"action": "resize", "scale_pct": pct}, f"मैंने ओवरले का साइज {pct} प्रतिशत कर दिया है।")

        # Move overlay to custom desktop position (Item #10)
        m_xy = re.search(r"(?:move|put|position|place|ले जाओ|रखो).*?(\d{1,4})\s*[,xX\s]\s*(\d{1,4})", low)
        if m_xy:
            px_x, px_y = int(m_xy.group(1)), int(m_xy.group(2))
            return ("control_overlay", {"action": "move", "x": px_x, "y": px_y}, f"मैंने ओवरले को ({px_x}, {px_y}) पर सेट कर दिया है।")
        pos_map = [
            (("top left", "top-left", "ऊपर बाएँ", "ऊपर बाएं"), "top_left"),
            (("top right", "top-right", "ऊपर दाएँ", "ऊपर दाएं"), "top_right"),
            (("bottom left", "bottom-left", "नीचे बाएँ", "नीचे बाएं"), "bottom_left"),
            (("bottom right", "bottom-right", "नीचे दाएँ", "नीचे दाएं"), "bottom_right"),
            (("next monitor", "second monitor", "दूसरी स्क्रीन", "दूसरे मॉनिटर"), "next_monitor"),
            (("center", "middle", "बीच में"), "center"),
            (("left", "बाएँ", "बाएं"), "left"),
            (("right", "दाएँ", "दाएं"), "right"),
            (("top", "ऊपर"), "top"),
            (("bottom", "नीचे"), "bottom"),
        ]
        if any(w in low for w in ("move", "position", "put", "place", "shift", "ले जाओ", "रखो", "भेजो", "हटाओ")):
            for phrases, pos_key in pos_map:
                if any(ph in low for ph in phrases):
                    return ("control_overlay", {"action": "move", "position": pos_key}, f"मैंने ओवरले को {pos_key.replace('_', ' ')} पर सेट कर दिया है।")

    # Proactive issue prediction / health check (LOG-0046)
    if any(k in low for k in ("predict issue", "predict issues", "preventive check", "check health", "system health", "समस्या चेक", "हेल्थ चेक", "प्रिवेंटिव चेक")):
        return ("predict_potential_issues", {}, "मैं सिस्टम की हेल्थ और संभावित समस्याओं की जांच कर रही हूँ।")

    # Clear conversation context (LOG-0003)
    if any(k in low for k in ("clear context", "clear conversation", "forget conversation", "reset context", "new conversation", "कंटेक्स्ट साफ", "बातचीत साफ़", "याद मिटा")):
        return ("clear_conversation_context", {}, "मैंने पुरानी बातचीत की मेमोरी साफ़ कर दी है, अब मैं नई शुरुआत कर रही हूँ।")

    # Voice-activated system sleep (LOG-0011)
    if any(k in low for k in ("sleep pc", "put pc to sleep", "computer sleep", "go to sleep", "pc sleep", "कंप्यूटर स्लीप", "पीसी सुला")):
        return ("system_sleep", {}, "ठीक है, मैं कंप्यूटर को स्लीप मोड में डाल रही हूँ।")

    # Background task progress (LOG-0041)
    if any(k in low for k in ("background task", "task progress", "running tasks", "बैकग्राउंड टास्क", "टास्क प्रोग्रेस")):
        return ("list_background_tasks", {"status": "all"}, "मैं बैकग्राउंड टास्क का प्रोग्रेस चेक कर रही हूँ।")

    # Browser / Window positioning (LOG-0021)
    if any(k in low for k in ("browser left", "browser to left", "browser to the left", "left half", "move left", "snap left", "ब्राउज़र बाएँ", "बाएं रखो")):
        return ("position_window", {"window_title": "browser", "position": "left"}, "मैंने ब्राउज़र को स्क्रीन के बाएँ तरफ सेट कर दिया है।")
    if any(k in low for k in ("browser right", "browser to right", "browser to the right", "right half", "move right", "snap right", "ब्राउज़र दाएँ", "दाएं रखो")):
        return ("position_window", {"window_title": "browser", "position": "right"}, "मैंने ब्राउज़र को स्क्रीन के दाएँ तरफ सेट कर दिया है।")
    if any(k in low for k in ("next monitor", "second monitor", "दूसरी स्क्रीन", "दूसरे मॉनिटर")):
        return ("position_window", {"window_title": "browser", "position": "next_monitor"}, "मैंने विंडो को दूसरे मॉनिटर पर भेज दिया है।")
    if any(k in low for k in ("center window", "center browser", "बीच में रखो")):
        return ("position_window", {"window_title": "browser", "position": "center"}, "मैंने विंडो को स्क्रीन के बीच में सेट कर दिया है।")

    # Copy URL / link
    if any(k in low for k in ("लिंक कॉपी", "link copy", "copy link", "copy url", "url copy", "यूआरएल कॉपी")):
        return ("copy_current_url", {}, "हाँ, मैंने मौजूदा टैब का लिंक कॉपी कर लिया है।")

    # Reopen closed tab
    if any(k in low for k in ("बंद टैब", "reopen tab", "restore tab", "टैब वापस")):
        return ("reopen_tab", {}, "बंद किया हुआ टैब वापस खोल दिया है।")

    # Close tab
    if any(k in low for k in ("टैब बंद", "close tab", "tab band", "tab close")):
        return ("close_tab", {}, "हाँ, टैब बंद कर दिया है।")

    # New tab
    if any(k in low for k in ("नया टैब", "new tab", "naya tab", "open tab", "टैब खोलो", "टैब ओपन")):
        return ("new_tab", {}, "हाँ, नया टैब खोल दिया है।")

    # Switch tab
    if any(k in low for k in ("अगला टैब", "next tab", "agla tab")):
        return ("switch_tab", {"direction": "next"}, "अगले टैब पर चली गई हूँ।")
    if any(k in low for k in ("पिछला टैब", "previous tab", "prev tab", "pichla tab")):
        return ("switch_tab", {"direction": "prev"}, "पिछले टैब पर चली गई हूँ।")

    # Copy / Paste / Undo / Save / Refresh / Select all
    if any(k in low for k in ("पेस्ट करो", "paste", "पेस्ट कर दो", "चिपकाओ")):
        return ("paste_text", {}, "हाँ, पेस्ट कर दिया है।")
    if any(k in low for k in ("कॉपी करो", "copy", "कॉपी कर लो")) and "लिंक" not in low:
        return ("copy_selection", {}, "हाँ, कॉपी कर लिया है।")
    if any(k in low for k in ("सेव करो", "save file", "save kar")):
        return ("press_hotkey", {"keys": "ctrl+s"}, "फ़ाइल सेव कर दी है।")
    if any(k in low for k in ("अंडू", "undo", "वापस करो")):
        return ("press_hotkey", {"keys": "ctrl+z"}, "पिछला बदलाव वापस (Undo) कर दिया है।")
    if any(k in low for k in ("रिफ्रेश", "refresh", "reload", "रीलोड")):
        return ("press_hotkey", {"keys": "f5"}, "पेज रिफ्रेश कर दिया है।")
    if any(k in low for k in ("सब सेलेक्ट", "select all")):
        return ("press_hotkey", {"keys": "ctrl+a"}, "सब कुछ सेलेक्ट कर लिया है।")

    # Scroll
    if any(k in low for k in ("नीचे स्क्रॉल", "scroll down", "niche scroll", "नीचे जाओ")):
        return ("scroll_screen", {"direction": "down", "amount": 5}, "नीचे स्क्रॉल कर दिया है।")
    if any(k in low for k in ("ऊपर स्क्रॉल", "scroll up", "upar scroll", "ऊपर जाओ")):
        return ("scroll_screen", {"direction": "up", "amount": 5}, "ऊपर स्क्रॉल कर दिया है।")

    # Volume
    if any(k in low for k in ("आवाज़ बढ़ाओ", "आवाज बढ़ाओ", "volume up", "louder")):
        return ("press_hotkey", {"keys": "volumeup"}, "वॉल्यूम बढ़ा दिया है।")
    if any(k in low for k in ("आवाज़ कम", "आवाज कम", "volume down", "quieter")):
        return ("press_hotkey", {"keys": "volumedown"}, "वॉल्यूम कम कर दिया है।")
    if any(k in low for k in ("म्यूट", "mute")):
        return ("press_hotkey", {"keys": "volumemute"}, "आवाज़ म्यूट/अनम्यूट कर दी है।")

    # Window actions
    if any(k in low for k in ("डेस्कटॉप दिखाओ", "show desktop", "sab minimize", "minimize all")):
        return ("window_control", {"action": "show_desktop"}, "डेस्कटॉप दिखा दिया है।")
    if any(k in low for k in ("ऐप बदलो", "switch app", "window switch", "alt tab")):
        return ("window_control", {"action": "switch_app"}, "ऐप स्विच कर दिया है।")
    if any(k in low for k in ("विंडो बड़ा", "maximize")):
        return ("window_control", {"action": "maximize"}, "विंडो बड़ी कर दी है।")
    if any(k in low for k in ("विंडो छोटा", "minimize")):
        return ("window_control", {"action": "minimize"}, "विंडो छोटी कर दी है।")

    # Type text: "टाइप करो <text>" or "लिखो <text>" or "type <text>"
    m_type = re.match(r"^(?:टाइप\s*करो|लिखो|type\s+text|type)\s+(.+)$", raw, flags=re.IGNORECASE)
    if m_type:
        content = m_type.group(1).strip()
        return ("type_text", {"text": content}, f"मैंने '{content}' टाइप कर दिया है।")

    # YouTube search
    m_yt = re.search(r"(?:यूट्यूब\s*(?:पर|पे)|youtube\s+(?:par|pe|on|पर|पे)?)\s*(.+?)\s*(?:चलाओ|सर्च\s*करो|खोजो|search|play)?$", raw, flags=re.IGNORECASE)
    if m_yt and m_yt.group(1).strip() and any(w in low for w in ("youtube", "यूट्यूब")):
        q = m_yt.group(1).strip()
        if q.lower() not in {"खोलो", "open", "chalo"}:
            return ("search_web", {"query": q, "engine": "youtube"}, f"यूट्यूब पर '{q}' खोज रही हूँ।")

    # Google search
    m_g = re.search(r"(?:गूगल\s*(?:पर|पे)|google\s+(?:par|pe|search|पर|पे)?)\s*(.+?)\s*(?:सर्च\s*करो|खोजो|search)?$", raw, flags=re.IGNORECASE)
    if m_g and m_g.group(1).strip() and any(w in low for w in ("google", "गूगल")):
        q = m_g.group(1).strip()
        if q.lower() not in {"खोलो", "open"}:
            return ("search_web", {"query": q, "engine": "google"}, f"गूगल पर '{q}' सर्च कर दिया है।")

    # Open URL
    m_url = re.search(r"(https?://[^\s]+)", raw)
    if m_url:
        url = m_url.group(1)
        return ("open_url", {"url": url}, f"हाँ, {url} खोल दिया है।")

    # Open app ("notepad खोलो" / "open chrome" / etc.)
    for alias in sorted(_APP_ALIASES.keys(), key=len, reverse=True):
        if alias in low and any(v in low for v in ("खोलो", "ओपन", "open", "launch", "chalo", "चलाओ", "start")):
            return ("open_app", {"app_name": alias}, f"हाँ, {alias} खोल रही हूँ।")

    # List / focus windows
    if any(k in low for k in ("खुली विंडो", "कौन सी विंडो", "list windows", "open windows")):
        return ("list_windows", {}, "यह रहीं आपकी खुली हुई विंडो।")
    m_focus = re.match(r"^(?:focus|switch to|फोकस)\s+(.+)$", raw, flags=re.IGNORECASE)
    if m_focus:
        title = m_focus.group(1).strip()
        return ("focus_window", {"title": title}, f"'{title}' विंडो सामने ला रही हूँ।")

    return (
        None,
        {},
        "अभी मैं बिना Gemini API Key वाले Quick Voice मोड में हूँ। पूरी लाइव बातचीत (Gemini Live जैसी) और स्मार्ट PC कंट्रोल के लिए ऊपर अपना Gemini API Key जोड़ें, या कहें: नया टैब खोलो, टैब बंद करो, लिंक कॉपी करो, पेस्ट करो, नोटपैड खोलो, यूट्यूब पर गाना चलाओ।",
    )


_BLOCKED_PATH_PARTS = (
    ".ssh",
    ".gnupg",
    "\\credentials",
    "\\wallets",
    "\\google\\chrome\\user data",
    "\\microsoft\\edge\\user data",
    "\\mozilla\\firefox\\profiles",
    "\\windows\\system32\\config",
    ".env",
    "id_rsa",
    "cookies",
)


def _list_windows_win32() -> list[dict[str, Any]]:
    if not _IS_WIN:
        return []
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    results: list[dict[str, Any]] = []
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if title:
            results.append({"hwnd": int(hwnd), "title": title})
        return True

    user32.EnumWindows(EnumProc(_cb), 0)
    return results[:50]


def _focus_window_win32(title_query: str) -> str:
    if not _IS_WIN:
        return "focus_window is only supported on Windows."
    q = title_query.strip().lower()
    if not q:
        return "Empty window title query."
    import ctypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    for win in _list_windows_win32():
        title = win["title"]
        if q not in title.lower():
            continue
        # Avoid accidentally focusing Holi's own floating overlay when targeting another app
        if q != "holi" and any(m in title.lower() for m in ("holi avatar overlay", "holi (होली)")):
            continue
        hwnd = win["hwnd"]
        # Only restore if minimized so maximized apps stay maximized
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        else:
            user32.ShowWindow(hwnd, 5)  # SW_SHOW

        fg_hwnd = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
        attached = False
        try:
            if fg_tid and fg_tid != cur_tid:
                attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(cur_tid, fg_tid, False)

        # Fallback Alt-tap unlock if Windows 11 Insider foreground lock blocked SetForegroundWindow
        if user32.GetForegroundWindow() != hwnd:
            try:
                user32.keybd_event(0x12, 0, 0, 0)      # VK_MENU down
                user32.SetForegroundWindow(hwnd)
                user32.keybd_event(0x12, 0, 0x0002, 0)  # VK_MENU up
            except Exception:
                pass

        return f'Focused window "{title}"'
    return f'No visible window matching "{title_query}"'


def _launch_app_win32(raw_name: str, target: str) -> tuple[bool, str, str]:
    """
    Reliable multi-strategy Windows 10/11 (incl. Insider Preview 10.0.29728) app launcher:
      1. URLs -> default browser tab
      2. Known UWP AUMID (`shell:AppsFolder\\...`) for Camera/Photos/Store/Calc/etc.
      3. Native URI protocol (`os.startfile`) + PowerShell `Start-Process`
      4. `Get-StartApps` lookup fallback for any named Store/Desktop app
      5. Brief focus poll so Camera/apps visibly render on top!
    """
    import shutil

    low = raw_name.strip().lower()
    errors: list[str] = []

    def _try_focus_after() -> None:
        key = low.replace("windows ", "").replace("microsoft ", "").strip()
        if not key:
            return
        for _ in range(6):
            time.sleep(0.22)
            res = _focus_window_win32(key)
            if res.startswith("Focused "):
                return

    if target.startswith(("http://", "https://")):
        webbrowser.open_new_tab(target)
        return (True, "webbrowser", "")

    # Strategy 1: Known URI via os.startfile (instant on Windows)
    if target.endswith(":"):
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            _try_focus_after()
            return (True, f"uri:{target}", "")
        except Exception as exc:
            errors.append(f"uri: {exc}")

    # Strategy 2: Reliable UWP AUMID via explorer shell:AppsFolder (Camera fix on Win11 10.0.29728!)
    aumid = _UWP_AUMID_MAP.get(low)
    if aumid:
        try:
            subprocess.Popen(
                ["explorer.exe", f"shell:AppsFolder\\{aumid}"],
                creationflags=0x08000000,
            )
            _try_focus_after()
            return (True, f"aumid:{aumid}", "")
        except Exception as exc:
            errors.append(f"aumid: {exc}")

    # Strategy 3: Executable on PATH, Windows x64 known install dirs, or Registry App Paths (Chrome fix: LOG-0057!)
    exe_hit = shutil.which(target) or shutil.which(target + ".exe") or shutil.which(target + ".cmd")
    if not exe_hit:
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        lad = os.environ.get("LOCALAPPDATA", "")
        known_paths: dict[str, list[str]] = {
            "chrome": [
                os.path.join(pf, r"Google\Chrome\Application\chrome.exe"),
                os.path.join(pf86, r"Google\Chrome\Application\chrome.exe"),
                os.path.join(lad, r"Google\Chrome\Application\chrome.exe") if lad else "",
            ],
            "msedge": [
                os.path.join(pf86, r"Microsoft\Edge\Application\msedge.exe"),
                os.path.join(pf, r"Microsoft\Edge\Application\msedge.exe"),
            ],
            "brave": [
                os.path.join(pf, r"BraveSoftware\Brave-Browser\Application\brave.exe"),
                os.path.join(pf86, r"BraveSoftware\Brave-Browser\Application\brave.exe"),
                os.path.join(lad, r"BraveSoftware\Brave-Browser\Application\brave.exe") if lad else "",
            ],
            "firefox": [
                os.path.join(pf, r"Mozilla Firefox\firefox.exe"),
                os.path.join(pf86, r"Mozilla Firefox\firefox.exe"),
            ],
            "code": [
                os.path.join(lad, r"Programs\Microsoft VS Code\Code.exe") if lad else "",
                os.path.join(pf, r"Microsoft VS Code\Code.exe"),
            ],
        }
        t_stem = target.lower().replace(".exe", "")
        for cand in known_paths.get(t_stem, []):
            if cand and os.path.exists(cand):
                exe_hit = cand
                break
        if not exe_hit:
            try:
                import winreg  # type: ignore[import-not-found]
                reg_exe = target if target.lower().endswith(".exe") else f"{target}.exe"
                for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                    try:
                        with winreg.OpenKey(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{reg_exe}") as k:
                            val, _ = winreg.QueryValueEx(k, "")
                            val = str(val).strip().strip('"')
                            if val and os.path.exists(val):
                                exe_hit = val
                                break
                    except OSError:
                        continue
            except Exception:
                pass
    if exe_hit:
        try:
            subprocess.Popen([exe_hit], creationflags=0x08000000)
            _try_focus_after()
            return (True, f"path:{os.path.basename(exe_hit)}", "")
        except Exception as exc:
            errors.append(f"path: {exc}")

    try:
        os.startfile(target)  # type: ignore[attr-defined]
        _try_focus_after()
        return (True, f"startfile:{target}", "")
    except Exception as exc:
        errors.append(f"startfile: {exc}")

    # Strategy 3b: cmd.exe start fallback (handles registered App Paths like chrome/msedge on Windows 11)
    try:
        cp_start = subprocess.run(
            ["cmd.exe", "/c", "start", "", target],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=0x08000000,
        )
        if cp_start.returncode == 0:
            _try_focus_after()
            return (True, f"cmd_start:{target}", "")
        errors.append(f"cmd_start: rc={cp_start.returncode}")
    except Exception as exc:
        errors.append(f"cmd_start: {exc}")

    # Strategy 4: PowerShell Start-Process + Get-StartApps fallback for arbitrary named apps
    safe_q = raw_name.replace("'", "''")
    ps_script = (
        f"$a = Get-StartApps | Where-Object {{ $_.Name -like '*{safe_q}*' }} | Select-Object -First 1; "
        "if ($a) { Start-Process ('shell:AppsFolder\\' + $a.AppID); exit 0 } else { exit 1 }"
    )
    try:
        cp = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=0x08000000,
        )
        if cp.returncode == 0:
            _try_focus_after()
            return (True, "startapps_lookup", "")
    except Exception as exc:
        errors.append(f"startapps: {exc}")

    return (False, "none", " | ".join(errors) or "App not found")


def _position_window_win32(title_query: str, position: str) -> tuple[bool, str]:
    """Snap, resize, or move a target browser/app window across monitors using DPI-aware workAreas."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    enable_windows_dpi_awareness()
    q = (title_query or "").strip().lower()
    if q in {"browser", "web browser", "ब्राउज़र"}:
        q = ""
        target_candidates = [w for w in _list_windows_win32() if any(b in w["title"].lower() for b in ("chrome", "edge", "brave", "firefox"))]
        hwnd = target_candidates[0]["hwnd"] if target_candidates else int(user32.GetForegroundWindow())
        title = target_candidates[0]["title"] if target_candidates else "active browser"
    elif q:
        hits = [w for w in _list_windows_win32() if q in w["title"].lower() and "holi avatar overlay" not in w["title"].lower()]
        if not hits:
            return (False, f'No visible window matching "{title_query}"')
        hwnd = hits[0]["hwnd"]
        title = hits[0]["title"]
    else:
        hwnd = int(user32.GetForegroundWindow())
        title = "active window"

    if not hwnd:
        return (False, "No active window handle found.")

    # Enumerate monitor workAreas cleanly
    monitors: list[tuple[int, int, int, int]] = []

    class RECT(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]

    MonitorEnumProc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM)

    def _mcb(hmon, _hdc, _lpr, _data):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            rw = mi.rcWork
            monitors.append((rw.left, rw.top, rw.right - rw.left, rw.bottom - rw.top))
        return 1

    user32.EnumDisplayMonitors(0, 0, MonitorEnumProc(_mcb), 0)
    if not monitors:
        mr = get_primary_monitor_rect()
        monitors = [(mr["left"], mr["top"], mr["width"], mr["height"])]

    cur_rect = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(cur_rect))
    cx = (cur_rect.left + cur_rect.right) // 2
    cy = (cur_rect.top + cur_rect.bottom) // 2
    mon_idx = 0
    for i, (mx, my, mw, mh) in enumerate(monitors):
        if mx <= cx < mx + mw and my <= cy < my + mh:
            mon_idx = i
            break

    if position == "maximize":
        user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
        return (True, f'Maximized "{title}"')
    if position == "minimize":
        user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
        return (True, f'Minimized "{title}"')

    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    if position == "next_monitor" and len(monitors) > 1:
        mon_idx = (mon_idx + 1) % len(monitors)
        mx, my, mw, mh = monitors[mon_idx]
        nw, nh = min(mw, max(640, cur_rect.right - cur_rect.left)), min(mh, max(480, cur_rect.bottom - cur_rect.top))
        nx, ny = mx + (mw - nw) // 2, my + (mh - nh) // 2
    else:
        mx, my, mw, mh = monitors[mon_idx]
        hw, hh = mw // 2, mh // 2
        layout = {
            "left": (mx, my, hw, mh),
            "right": (mx + hw, my, hw, mh),
            "top": (mx, my, mw, hh),
            "bottom": (mx, my + hh, mw, hh),
            "top_left": (mx, my, hw, hh),
            "top_right": (mx + hw, my, hw, hh),
            "bottom_left": (mx, my + hh, hw, hh),
            "bottom_right": (mx + hw, my + hh, hw, hh),
            "center": (mx + mw // 10, my + mh // 10, int(mw * 0.8), int(mh * 0.8)),
        }
        nx, ny, nw, nh = layout.get(position, layout["center"])

    SWP_NOZORDER = 0x0004
    user32.SetWindowPos(hwnd, 0, int(nx), int(ny), int(nw), int(nh), SWP_NOZORDER)
    user32.SetForegroundWindow(hwnd)
    return (True, f'Positioned "{title}" -> {position} ({nw}x{nh})')


def _safe_file_search(directory: str, query: str) -> tuple[list[str], str | None]:
    from pathlib import Path

    p = Path(os.path.expandvars(directory)).expanduser()
    resolved_low = str(p.resolve()).lower()
    if any(part in resolved_low for part in _BLOCKED_PATH_PARTS):
        return ([], "Access to sensitive system/credential path is blocked.")
    if not p.exists() or not p.is_dir():
        return ([], f"Directory not found: {p}")
    q = query.strip().lower()
    hits: list[str] = []
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", ".venv", "__pycache__")]
        for fname in files:
            if q in fname.lower():
                full = Path(root) / fname
                if not any(part in str(full).lower() for part in _BLOCKED_PATH_PARTS):
                    hits.append(str(full))
                    if len(hits) >= 25:
                        return (hits, None)
    return (hits, None)

