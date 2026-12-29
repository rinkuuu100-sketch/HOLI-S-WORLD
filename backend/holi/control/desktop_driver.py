"""
Windows x64 Desktop Control Driver (nut.js-inspired eased movement + Win32 SendInput).
Supports optional handoff to the TypeScript nut.js bridge (bridges/nut-bridge).
"""

from __future__ import annotations

import math
import sys
import time
from typing import Any

import httpx

from holi.core.models import ExecutionBackend
from holi.grounding.capture import enable_windows_dpi_awareness


def ease_in_out_cubic(t: float) -> float:
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


class DesktopDriver:
    """Programmatic mouse/keyboard/window control strictly targeting Windows 10/11 x64."""

    def __init__(
        self,
        smooth_mouse: bool = True,
        duration_ms: int = 240,
        use_nut_bridge: bool = False,
        nut_bridge_url: str = "http://127.0.0.1:8788",
    ) -> None:
        self.smooth_mouse = smooth_mouse
        self.duration_ms = max(40, duration_ms)
        self.use_nut_bridge = use_nut_bridge
        self.nut_bridge_url = nut_bridge_url.rstrip("/")
        self._is_win = sys.platform == "win32"
        if self._is_win:
            enable_windows_dpi_awareness()

    async def execute(
        self,
        action_type: str,
        params: dict[str, Any],
        backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX,
    ) -> dict[str, Any]:
        """Dispatch desktop action through Sandbox, nut.js bridge, or native Win32."""
        if backend == ExecutionBackend.DRY_RUN_SANDBOX:
            return {
                "status": "simulated",
                "driver": "dry_run_sandbox",
                "action_type": action_type,
                "params": params,
                "message": f"Sandbox simulated `{action_type}` safely with {params}",
            }

        if self.use_nut_bridge:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    r = await client.post(
                        f"{self.nut_bridge_url}/action",
                        json={"action_type": action_type, "params": params},
                    )
                    r.raise_for_status()
                    data = r.json()
                    data["driver"] = "nut_js_bridge"
                    return data
            except Exception as exc:
                return {
                    "status": "error",
                    "driver": "nut_js_bridge",
                    "message": f"nut.js bridge unreachable: {exc}",
                }

        if not self._is_win:
            return {
                "status": "simulated",
                "driver": "non_windows_fallback",
                "action_type": action_type,
                "params": params,
                "message": f"Native Win32 control runs on Windows 10/11 x64. Simulated `{action_type}`.",
            }

        return self._execute_win32(action_type, params)

    def _execute_win32(self, action_type: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            import ctypes
            from holi.grounding.capture import get_virtual_desktop_rect, physical_to_virtual_absolute

            enable_windows_dpi_awareness()
            user32 = ctypes.windll.user32

            if action_type in {"move", "click", "click_element", "double_click", "right_click"}:
                x = int(params.get("x", 0))
                y = int(params.get("y", 0))
                vrect = get_virtual_desktop_rect()
                self._move_cursor_smooth(user32, x, y, vrect)
                # Ensure exact landing using SendInput VIRTUALDESK absolute coords
                ax, ay = physical_to_virtual_absolute(x, y, vrect)
                self._send_mouse_abs(ax, ay, 0x0001 | 0x8000 | 0x4000)
                time.sleep(0.015)
                if action_type in {"click", "click_element"}:
                    self._send_mouse_abs(ax, ay, 0x0002 | 0x8000 | 0x4000)  # LEFTDOWN
                    time.sleep(0.025)
                    self._send_mouse_abs(ax, ay, 0x0004 | 0x8000 | 0x4000)  # LEFTUP
                elif action_type == "double_click":
                    for _ in range(2):
                        self._send_mouse_abs(ax, ay, 0x0002 | 0x8000 | 0x4000)
                        time.sleep(0.02)
                        self._send_mouse_abs(ax, ay, 0x0004 | 0x8000 | 0x4000)
                        time.sleep(0.045)
                elif action_type == "right_click":
                    self._send_mouse_abs(ax, ay, 0x0008 | 0x8000 | 0x4000)  # RIGHTDOWN
                    time.sleep(0.025)
                    self._send_mouse_abs(ax, ay, 0x0010 | 0x8000 | 0x4000)  # RIGHTUP
                return {
                    "status": "ok",
                    "driver": "win32_sendinput_virtualdesk",
                    "action_type": action_type,
                    "x": x,
                    "y": y,
                    "abs_x": ax,
                    "abs_y": ay,
                }

            if action_type == "scroll":
                delta = int(params.get("delta", -240))
                user32.mouse_event(0x0800, 0, 0, delta, 0)
                return {"status": "ok", "driver": "win32_ctypes", "action_type": "scroll", "delta": delta}

            if action_type in {"type_text", "hotkey"}:
                import pyautogui

                pyautogui.FAILSAFE = True
                if action_type == "type_text":
                    text = str(params.get("text", ""))
                    pyautogui.write(text, interval=0.015)
                    return {"status": "ok", "driver": "win32_pyautogui", "typed_chars": len(text)}
                keys = [k.strip().lower() for k in str(params.get("keys", "")).split("+") if k.strip()]
                if keys:
                    pyautogui.hotkey(*keys)
                return {"status": "ok", "driver": "win32_pyautogui", "keys": keys}

            return {"status": "ok", "driver": "win32_ctypes", "message": f"No-op action: {action_type}"}
        except Exception as exc:
            return {"status": "error", "driver": "win32_ctypes", "message": str(exc)}

    def _send_mouse_abs(self, abs_x: int, abs_y: int, flags: int) -> None:
        import ctypes
        from ctypes import wintypes

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class _U(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT)]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("u", _U)]

        inp = INPUT(type=0, u=_U(mi=MOUSEINPUT(dx=abs_x, dy=abs_y, mouseData=0, dwFlags=flags, time=0, dwExtraInfo=0)))
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _move_cursor_smooth(
        self, user32: Any, target_x: int, target_y: int, vrect: dict[str, int] | None = None
    ) -> None:
        from holi.grounding.capture import get_virtual_desktop_rect, physical_to_virtual_absolute

        vrect = vrect or get_virtual_desktop_rect()
        if not self.smooth_mouse:
            ax, ay = physical_to_virtual_absolute(target_x, target_y, vrect)
            self._send_mouse_abs(ax, ay, 0x0001 | 0x8000 | 0x4000)
            return

        import ctypes

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        sx, sy = pt.x, pt.y
        dist = math.hypot(target_x - sx, target_y - sy)
        steps = max(5, min(22, int(dist / 50) + 5))
        sleep_s = (min(self.duration_ms, 180) / 1000.0) / steps
        for i in range(1, steps + 1):
            t = ease_in_out_cubic(i / steps)
            nx = int(round(sx + (target_x - sx) * t))
            ny = int(round(sy + (target_y - sy) * t))
            ax, ay = physical_to_virtual_absolute(nx, ny, vrect)
            self._send_mouse_abs(ax, ay, 0x0001 | 0x8000 | 0x4000)
            time.sleep(sleep_s)
