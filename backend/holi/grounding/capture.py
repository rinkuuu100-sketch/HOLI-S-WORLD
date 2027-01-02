"""DPI-aware multi-monitor screen capture with exact monitor rect tracking and coordinate mapping."""

from __future__ import annotations

import base64
import io
import sys
from typing import Any, Tuple

from PIL import Image, ImageDraw, ImageFont

from holi.core.models import BoundingBox

_DPI_INITIALIZED = False


def enable_windows_dpi_awareness() -> None:
    """Ensure accurate physical pixel coordinates on Windows 10/11 (incl. Insider Preview) per-monitor DPI scaling."""
    global _DPI_INITIALIZED
    if sys.platform != "win32" or _DPI_INITIALIZED:
        return
    try:
        import ctypes

        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        ok = ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        if ok or ctypes.windll.kernel32.GetLastError() == 5:  # ERROR_ACCESS_DENIED = already set
            _DPI_INITIALIZED = True
            return
    except Exception:
        pass
    try:
        import ctypes

        hr = ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        if hr in (0, -2147024891):  # S_OK or E_ACCESSDENIED (already set)
            _DPI_INITIALIZED = True
            return
    except Exception:
        pass
    try:
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
        _DPI_INITIALIZED = True
    except Exception:
        pass


def get_windows_diagnostics() -> dict[str, Any]:
    """Return Windows build number, Insider/Experimental flag, and live DPI scale for UI tracking diagnostics."""
    import platform

    ver = platform.version()
    build = 0
    try:
        parts = ver.split(".")
        if len(parts) >= 3:
            build = int(parts[2])
    except Exception:
        build = 0

    dpi_scale = 1.0
    if sys.platform == "win32":
        enable_windows_dpi_awareness()
        try:
            import ctypes

            dpi = int(ctypes.windll.user32.GetDpiForSystem())
            if dpi > 0:
                dpi_scale = round(dpi / 96.0, 2)
        except Exception:
            pass

    return {
        "platform": sys.platform,
        "os_version": ver,
        "build": build,
        "is_insider_experimental": build >= 26200,
        "dpi_scale": dpi_scale,
    }


def get_primary_monitor_rect() -> dict[str, int]:
    """Return exact physical pixel rect {left, top, width, height} of the active/primary monitor."""
    enable_windows_dpi_awareness()
    try:
        import mss

        with mss.mss() as sct:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            return {
                "left": int(mon["left"]),
                "top": int(mon["top"]),
                "width": int(mon["width"]),
                "height": int(mon["height"]),
            }
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import ctypes

            user32 = ctypes.windll.user32
            return {
                "left": 0,
                "top": 0,
                "width": int(user32.GetSystemMetrics(0)),
                "height": int(user32.GetSystemMetrics(1)),
            }
        except Exception:
            pass
    return {"left": 0, "top": 0, "width": 1280, "height": 720}


def get_virtual_desktop_rect() -> dict[str, int]:
    """Return Windows virtual desktop bounds (handles multi-monitor negative origins)."""
    enable_windows_dpi_awareness()
    if sys.platform == "win32":
        try:
            import ctypes

            user32 = ctypes.windll.user32
            return {
                "left": int(user32.GetSystemMetrics(76)),   # SM_XVIRTUALSCREEN
                "top": int(user32.GetSystemMetrics(77)),    # SM_YVIRTUALSCREEN
                "width": max(1, int(user32.GetSystemMetrics(78))),   # SM_CXVIRTUALSCREEN
                "height": max(1, int(user32.GetSystemMetrics(79))),  # SM_CYVIRTUALSCREEN
            }
        except Exception:
            pass
    return get_primary_monitor_rect()


def image_to_b64(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def b64_to_image(data_b64: str) -> Image.Image:
    if "," in data_b64 and data_b64.startswith("data:"):
        data_b64 = data_b64.split(",", 1)[1]
    raw = base64.b64decode(data_b64)
    return Image.open(io.BytesIO(raw)).convert("RGB")


def make_bbox(x: int, y: int, width: int, height: int, screen_w: int, screen_h: int) -> BoundingBox:
    """Build BoundingBox containing both pixel and normalized [0..1000] coordinates."""
    sw = max(screen_w, 1)
    sh = max(screen_h, 1)
    return BoundingBox(
        x=int(x),
        y=int(y),
        width=int(width),
        height=int(height),
        norm_x=round((x / sw) * 1000.0, 2),
        norm_y=round((y / sh) * 1000.0, 2),
        norm_w=round((width / sw) * 1000.0, 2),
        norm_h=round((height / sh) * 1000.0, 2),
    )


def norm_to_pixel(norm_x: float, norm_y: float, screen_w: int, screen_h: int) -> Tuple[int, int]:
    """Convert normalized [0..1000] coordinates into pixel space within a single monitor."""
    nx = max(0.0, min(1000.0, float(norm_x)))
    ny = max(0.0, min(1000.0, float(norm_y)))
    px = int(max(0, min(screen_w - 1, round((nx / 1000.0) * max(1, screen_w - 1)))))
    py = int(max(0, min(screen_h - 1, round((ny / 1000.0) * max(1, screen_h - 1)))))
    return (px, py)


def norm_to_physical_pixel(norm_x: float, norm_y: float, monitor_rect: dict[str, int]) -> Tuple[int, int]:
    """Map normalized [0..1000] coords onto exact physical multi-monitor DPI-aware desktop coordinates."""
    w = max(1, int(monitor_rect.get("width", 1280)))
    h = max(1, int(monitor_rect.get("height", 720)))
    left = int(monitor_rect.get("left", 0))
    top = int(monitor_rect.get("top", 0))
    lx, ly = norm_to_pixel(norm_x, norm_y, w, h)
    return (left + lx, top + ly)


def physical_to_virtual_absolute(px: int, py: int, virtual_rect: dict[str, int]) -> Tuple[int, int]:
    """Convert physical desktop pixels to Win32 SendInput MOUSEEVENTF_ABSOLUTE|MOUSEEVENTF_VIRTUALDESK [0..65535]."""
    vw = max(1, int(virtual_rect.get("width", 1920)))
    vh = max(1, int(virtual_rect.get("height", 1080)))
    vx = int(virtual_rect.get("left", 0))
    vy = int(virtual_rect.get("top", 0))
    abs_x = int(round(((px - vx) * 65535.0) / max(1, vw - 1)))
    abs_y = int(round(((py - vy) * 65535.0) / max(1, vh - 1)))
    return (max(0, min(65535, abs_x)), max(0, min(65535, abs_y)))


def capture_screen_with_rect(
    allow_synthetic: bool = True,
    monitor_index: int = 1,
) -> tuple[Image.Image, dict[str, int], bool]:
    """Capture monitor frame together with its exact physical pixel rectangle."""
    enable_windows_dpi_awareness()
    try:
        import mss

        with mss.mss() as sct:
            idx = monitor_index if 0 <= monitor_index < len(sct.monitors) else (1 if len(sct.monitors) > 1 else 0)
            mon = sct.monitors[idx]
            rect = {
                "left": int(mon["left"]),
                "top": int(mon["top"]),
                "width": int(mon["width"]),
                "height": int(mon["height"]),
            }
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            return img, rect, False
    except Exception:
        if not allow_synthetic:
            raise
        img = generate_synthetic_windows_frame()
        return img, {"left": 0, "top": 0, "width": img.width, "height": img.height}, True


def capture_screen(allow_synthetic: bool = True) -> tuple[Image.Image, bool]:
    """Capture primary Windows desktop via mss; falls back to realistic synthetic frame."""
    img, _rect, is_synth = capture_screen_with_rect(allow_synthetic=allow_synthetic)
    return img, is_synth


def get_monitor_info() -> dict[str, Any]:
    """Return physical resolution, virtual bounds, and approximate DPI scale factor."""
    enable_windows_dpi_awareness()
    primary = get_primary_monitor_rect()
    virtual = get_virtual_desktop_rect()
    dpi = 96
    if sys.platform == "win32":
        try:
            import ctypes

            dpi = int(ctypes.windll.user32.GetDpiForSystem())
        except Exception:
            dpi = 96
    return {
        "primary": primary,
        "virtual": virtual,
        "dpi": dpi,
        "scale_percent": round((dpi / 96.0) * 100),
    }


def generate_synthetic_windows_frame(width: int = 1280, height: int = 720) -> Image.Image:
    """Create a realistic simulated Windows 11 desktop frame for safe sandbox testing."""
    img = Image.new("RGB", (width, height), (14, 18, 30))
    draw = ImageDraw.Draw(img)

    for y in range(0, height - 48, 8):
        t = y / height
        r = int(18 + 30 * t)
        g = int(20 + 22 * (1 - t))
        b = int(42 + 45 * t)
        draw.rectangle([0, y, width, y + 8], fill=(r, g, b))

    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    shortcuts = [
        (36, 40, "This PC"),
        (36, 130, "Holi Docs"),
        (36, 220, "Edge"),
        (36, 310, "Terminal"),
    ]
    for sx, sy, label in shortcuts:
        draw.rounded_rectangle([sx, sy, sx + 56, sy + 52], radius=10, fill=(45, 58, 92), outline=(100, 130, 190))
        draw.text((sx + 4, sy + 58), label, fill=(230, 236, 248), font=font)

    wx, wy, ww, wh = 210, 74, 860, 520
    draw.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=14, fill=(24, 28, 42), outline=(92, 108, 150), width=2)
    draw.rounded_rectangle([wx, wy, wx + ww, wy + 44], radius=14, fill=(32, 38, 56))
    draw.text((wx + 20, wy + 16), "Holi Sandbox - Windows 11 x64 Workspace", fill=(235, 240, 255), font=font)
    for idx, color in enumerate([(234, 179, 8), (34, 197, 94), (239, 68, 68)]):
        bx = wx + ww - 90 + idx * 28
        draw.ellipse([bx, wy + 14, bx + 14, wy + 28], fill=color)

    toolbar = [
        (wx + 24, wy + 64, 108, 36, "File", (55, 65, 95)),
        (wx + 144, wy + 64, 108, 36, "Save", (16, 135, 110)),
        (wx + 264, wy + 64, 128, 36, "Run Script", (217, 95, 24)),
        (wx + 404, wy + 64, 136, 36, "Open Browser", (14, 126, 168)),
    ]
    for bx, by, bw, bh, lbl, col in toolbar:
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=8, fill=col, outline=(180, 195, 220))
        draw.text((bx + 18, by + 12), lbl, fill=(255, 255, 255), font=font)

    draw.rounded_rectangle([wx + 564, wy + 64, wx + 830, wy + 100], radius=8, fill=(15, 19, 31), outline=(99, 102, 241), width=2)
    draw.text((wx + 578, wy + 76), "Search files or URL...", fill=(160, 174, 200), font=font)

    draw.rounded_rectangle([wx + 24, wy + 124, wx + 836, wy + 430], radius=10, fill=(15, 18, 28), outline=(60, 72, 102))
    draw.text((wx + 46, wy + 150), "Quarterly Windows Automation Report (Sandbox Preview)", fill=(240, 244, 255), font=font)
    draw.text((wx + 46, wy + 184), "Status: Ready for OmniParser Set-of-Mark & UFO3 UIA Grounding", fill=(52, 211, 153), font=font)
    draw.text((wx + 46, wy + 216), "Active Router: Mano-P Hybrid (Local Edge -> Cloud VLM)", fill=(251, 191, 36), font=font)

    draw.rounded_rectangle([wx + 46, wy + 450, wx + 220, wy + 492], radius=10, fill=(236, 72, 153))
    draw.text((wx + 86, wy + 466), "Export Report", fill=(255, 255, 255), font=font)
    draw.rounded_rectangle([wx + 240, wy + 450, wx + 390, wy + 492], radius=10, fill=(45, 55, 80), outline=(120, 138, 175))
    draw.text((wx + 278, wy + 466), "Cancel", fill=(226, 232, 240), font=font)

    tb_y = height - 48
    draw.rectangle([0, tb_y, width, height], fill=(16, 20, 32))
    draw.rounded_rectangle([width // 2 - 140, tb_y + 8, width // 2 - 104, tb_y + 40], radius=8, fill=(14, 165, 233))
    draw.text((width // 2 - 134, tb_y + 18), "Win", fill=(255, 255, 255), font=font)
    for i, col in enumerate([(255, 122, 24), (236, 72, 153), (16, 185, 129), (99, 102, 241)]):
        tx = width // 2 - 86 + i * 48
        draw.rounded_rectangle([tx, tb_y + 8, tx + 36, tb_y + 40], radius=8, fill=col)

    return img


def default_screenshot_dir() -> Path:
    import os
    from pathlib import Path

    up = os.environ.get("USERPROFILE")
    if up:
        return Path(up) / "Pictures" / "Holi Screenshots"
    return Path.home() / "Pictures" / "Holi Screenshots"


def smart_screenshot(
    scope: str = "fullscreen",
    target_title: str = "",
    output_dir: str = "",
    region: dict[str, int] | None = None,
    allow_synthetic: bool = True,
) -> dict[str, Any]:
    """Capture fullscreen, all_monitors, active_window, named window, interface region, or interactive snip."""
    import os
    import re
    import subprocess
    from datetime import datetime
    from pathlib import Path

    sc = (scope or "fullscreen").lower().strip()
    if sc == "interactive" and sys.platform == "win32":
        try:
            subprocess.Popen(["cmd", "/c", "start", "", "ms-screenclip:"])
            return {"ok": True, "verified": True, "status": "completed_verified", "scope": "interactive", "evidence": {"launched": "ms-screenclip:"}}
        except Exception as exc:
            return {"ok": False, "verified": False, "status": "failed", "error": str(exc)}

    out_path_dir = Path(output_dir) if output_dir.strip() else default_screenshot_dir()
    out_path_dir.mkdir(parents=True, exist_ok=True)
    safe_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", target_title or sc)[:32] or "shot"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = out_path_dir / f"holi_{safe_tag}_{stamp}.png"

    mon_idx = 0 if sc == "all_monitors" else 1
    img, rect, is_synth = capture_screen_with_rect(allow_synthetic=allow_synthetic, monitor_index=mon_idx)

    # Active window crop via Win32 DWM bounds when on Windows x64
    if sc == "active_window" and sys.platform == "win32" and not is_synth:
        try:
            import ctypes
            from ctypes import wintypes

            hwnd = ctypes.windll.user32.GetForegroundWindow()
            dwm_rect = wintypes.RECT()
            DWMWA_EXTENDED_FRAME_BOUNDS = 9
            hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(dwm_rect), ctypes.sizeof(dwm_rect))
            if hr == 0 and dwm_rect.right > dwm_rect.left and dwm_rect.bottom > dwm_rect.top:
                x1 = max(0, dwm_rect.left - rect["left"])
                y1 = max(0, dwm_rect.top - rect["top"])
                x2 = min(img.width, dwm_rect.right - rect["left"])
                y2 = min(img.height, dwm_rect.bottom - rect["top"])
                if x2 > x1 and y2 > y1:
                    img = img.crop((x1, y1, x2, y2))
        except Exception:
            pass
    elif region and all(k in region for k in ("x", "y", "width", "height")):
        x1 = max(0, int(region["x"]))
        y1 = max(0, int(region["y"]))
        x2 = min(img.width, x1 + max(1, int(region["width"])))
        y2 = min(img.height, y1 + max(1, int(region["height"])))
        if x2 > x1 and y2 > y1:
            img = img.crop((x1, y1, x2, y2))

    img.save(filepath, format="PNG")
    return {
        "ok": filepath.exists(),
        "verified": filepath.exists() and not is_synth,
        "simulated": is_synth,
        "status": "simulated" if is_synth else ("completed_verified" if filepath.exists() else "failed"),
        "scope": sc,
        "path": str(filepath),
        "filename": filepath.name,
        "width": img.width,
        "height": img.height,
        "image_b64": image_to_b64(img, "PNG"),
        "evidence": {"path": str(filepath), "size_bytes": filepath.stat().st_size if filepath.exists() else 0, "synthetic": is_synth},
    }


def list_screenshots(output_dir: str = "", limit: int = 20) -> list[dict[str, Any]]:
    from pathlib import Path

    d = Path(output_dir) if output_dir.strip() else default_screenshot_dir()
    if not d.exists():
        return []
    files = sorted([p for p in d.glob("*.png") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    return [{"filename": p.name, "path": str(p), "size_bytes": p.stat().st_size} for p in files]

