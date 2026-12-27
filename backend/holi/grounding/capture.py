"""DPI-aware multi-monitor screen capture with synthetic sandbox desktop frame."""

from __future__ import annotations

import base64
import io
import sys
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

from holi.core.models import BoundingBox


def enable_windows_dpi_awareness() -> None:
    """Ensure accurate physical pixel coordinates on Windows 10/11 high-DPI displays."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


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
    """Convert Self-Operating Computer / VLM [0..1000] coordinates into pixel space."""
    px = int(max(0, min(screen_w - 1, round((norm_x / 1000.0) * screen_w))))
    py = int(max(0, min(screen_h - 1, round((norm_y / 1000.0) * screen_h))))
    return (px, py)


def capture_screen(allow_synthetic: bool = True) -> tuple[Image.Image, bool]:
    """Capture primary Windows desktop via mss; falls back to realistic synthetic frame."""
    enable_windows_dpi_awareness()
    try:
        import mss

        with mss.mss() as sct:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            return img, False
    except Exception:
        if not allow_synthetic:
            raise
        return generate_synthetic_windows_frame(), True


def generate_synthetic_windows_frame(width: int = 1280, height: int = 720) -> Image.Image:
    """Create a realistic simulated Windows 11 desktop frame for safe sandbox testing."""
    img = Image.new("RGB", (width, height), (14, 18, 30))
    draw = ImageDraw.Draw(img)

    # Subtle gradient backdrop bands (Holi dusk vibe)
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

    # Desktop shortcut icons
    shortcuts = [
        (36, 40, "This PC"),
        (36, 130, "Holi Docs"),
        (36, 220, "Edge"),
        (36, 310, "Terminal"),
    ]
    for sx, sy, label in shortcuts:
        draw.rounded_rectangle([sx, sy, sx + 56, sy + 52], radius=10, fill=(45, 58, 92), outline=(100, 130, 190))
        draw.text((sx + 4, sy + 58), label, fill=(230, 236, 248), font=font)

    # Active simulated Windows 11 app window (Notepad / Report Editor)
    wx, wy, ww, wh = 210, 74, 860, 520
    draw.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=14, fill=(24, 28, 42), outline=(92, 108, 150), width=2)
    # Title bar
    draw.rounded_rectangle([wx, wy, wx + ww, wy + 44], radius=14, fill=(32, 38, 56))
    draw.text((wx + 20, wy + 16), "Holi Sandbox - Windows 11 x64 Workspace", fill=(235, 240, 255), font=font)
    # Window buttons
    for idx, color in enumerate([(234, 179, 8), (34, 197, 94), (239, 68, 68)]):
        bx = wx + ww - 90 + idx * 28
        draw.ellipse([bx, wy + 14, bx + 14, wy + 28], fill=color)

    # Toolbar buttons
    toolbar = [
        (wx + 24, wy + 64, 108, 36, "File", (55, 65, 95)),
        (wx + 144, wy + 64, 108, 36, "Save", (16, 135, 110)),
        (wx + 264, wy + 64, 128, 36, "Run Script", (217, 95, 24)),
        (wx + 404, wy + 64, 136, 36, "Open Browser", (14, 126, 168)),
    ]
    for bx, by, bw, bh, lbl, col in toolbar:
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=8, fill=col, outline=(180, 195, 220))
        draw.text((bx + 18, by + 12), lbl, fill=(255, 255, 255), font=font)

    # Search / Input box
    draw.rounded_rectangle([wx + 564, wy + 64, wx + 830, wy + 100], radius=8, fill=(15, 19, 31), outline=(99, 102, 241), width=2)
    draw.text((wx + 578, wy + 76), "Search files or URL...", fill=(160, 174, 200), font=font)

    # Inner document card
    draw.rounded_rectangle([wx + 24, wy + 124, wx + 836, wy + 430], radius=10, fill=(15, 18, 28), outline=(60, 72, 102))
    draw.text((wx + 46, wy + 150), "Quarterly Windows Automation Report (Sandbox Preview)", fill=(240, 244, 255), font=font)
    draw.text((wx + 46, wy + 184), "Status: Ready for OmniParser Set-of-Mark & UFO3 UIA Grounding", fill=(52, 211, 153), font=font)
    draw.text((wx + 46, wy + 216), "Active Router: Mano-P Hybrid (Local Edge -> Cloud VLM)", fill=(251, 191, 36), font=font)

    # Primary CTA button
    draw.rounded_rectangle([wx + 46, wy + 450, wx + 220, wy + 492], radius=10, fill=(236, 72, 153))
    draw.text((wx + 86, wy + 466), "Export Report", fill=(255, 255, 255), font=font)

    # Secondary button
    draw.rounded_rectangle([wx + 240, wy + 450, wx + 390, wy + 492], radius=10, fill=(45, 55, 80), outline=(120, 138, 175))
    draw.text((wx + 278, wy + 466), "Cancel", fill=(226, 232, 240), font=font)

    # Taskbar
    tb_y = height - 48
    draw.rectangle([0, tb_y, width, height], fill=(16, 20, 32))
    draw.rounded_rectangle([width // 2 - 140, tb_y + 8, width // 2 - 104, tb_y + 40], radius=8, fill=(14, 165, 233))
    draw.text((width // 2 - 134, tb_y + 18), "Win", fill=(255, 255, 255), font=font)
    for i, col in enumerate([(255, 122, 24), (236, 72, 153), (16, 185, 129), (99, 102, 241)]):
        tx = width // 2 - 86 + i * 48
        draw.rounded_rectangle([tx, tb_y + 8, tx + 36, tb_y + 40], radius=8, fill=col)

    return img
