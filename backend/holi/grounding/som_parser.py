"""Microsoft OmniParser (V2)-compatible Set-of-Mark (SoM) screen parser pipeline."""

from __future__ import annotations

import time
from typing import Any

import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from holi.core.models import GroundedElement, ParsedScreen
from holi.grounding.capture import capture_screen_with_rect, image_to_b64, make_bbox
from holi.grounding.windows_uia import WindowsUIAInspector

# Vibrant Holi palette for numbered Set-of-Mark bounding boxes
_SOM_COLORS = [
    (255, 122, 24),   # Saffron
    (236, 72, 153),   # Gulal Magenta
    (6, 182, 212),    # Cyan
    (16, 185, 129),   # Emerald
    (168, 85, 247),   # Violet
    (245, 158, 11),   # Marigold
]


class OmniSetOfMarkParser:
    """
    Produces OmniParser V2-style numbered Set-of-Mark overlays.

    Priority:
      1. External OmniParser V2 HTTP endpoint (if configured in Settings).
      2. Fusion of Windows UIA controls (UFO3) + lightweight visual region detector.
    """

    def __init__(self, uia: WindowsUIAInspector | None = None, omniparser_endpoint: str = "") -> None:
        self.uia = uia or WindowsUIAInspector()
        self.omniparser_endpoint = omniparser_endpoint
        self.last_monitor_rect: dict[str, int] = {"left": 0, "top": 0, "width": 1280, "height": 720}

    def set_endpoint(self, endpoint: str) -> None:
        self.omniparser_endpoint = endpoint.strip()

    async def parse(
        self,
        image: Image.Image | None = None,
        prefer_synthetic: bool = False,
        include_uia: bool = True,
        max_elements: int = 80,
        window_title: str = "",
        query: str = "",
    ) -> ParsedScreen:
        t0 = time.perf_counter()
        if image is None:
            if prefer_synthetic:
                from holi.grounding.capture import generate_synthetic_windows_frame

                image = generate_synthetic_windows_frame()
                mon_rect = {"left": 0, "top": 0, "width": image.width, "height": image.height}
                used_synthetic = True
            else:
                image, mon_rect, used_synthetic = capture_screen_with_rect(allow_synthetic=True)
        else:
            mon_rect = {"left": 0, "top": 0, "width": image.width, "height": image.height}
            used_synthetic = False

        self.last_monitor_rect = dict(mon_rect)
        w, h = image.size
        raw_b64 = image_to_b64(image)

        # 1. Optional remote/local OmniParser V2 server
        if self.omniparser_endpoint:
            try:
                elements = await self._call_omniparser_server(raw_b64, w, h)
                if elements:
                    annotated = self._draw_som_overlay(image.copy(), elements[:max_elements])
                    return ParsedScreen(
                        width=w,
                        height=h,
                        elements=elements[:max_elements],
                        annotated_image_b64=image_to_b64(annotated),
                        raw_image_b64=raw_b64,
                        parser_backend="omniparser_v2_endpoint",
                        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    )
            except Exception:
                pass

        # 2. Built-in hybrid Mixture-of-Grounding (UIA + visual edge-region boxes)
        elements: list[GroundedElement] = []
        if include_uia:
            uia_els = self.uia.inspect_active_elements(
                screen_w=w,
                screen_h=h,
                max_elements=max_elements,
                monitor_rect=mon_rect,
                window_title=window_title,
                query=query,
            )
            if used_synthetic or self.uia.available:
                elements.extend(uia_els)

        # Visual salience detector (pure numpy gradient box proposal)
        visual_els = self._detect_visual_regions(image, start_id=len(elements) + 1, existing=elements)
        elements.extend(visual_els)
        elements = elements[:max_elements]

        # Re-index cleanly 1..N
        for i, el in enumerate(elements, start=1):
            el.id = i

        annotated = self._draw_som_overlay(image.copy(), elements)
        backend_name = "builtin_uia_som_hybrid" if include_uia else "builtin_visual_som"
        return ParsedScreen(
            width=w,
            height=h,
            elements=elements,
            annotated_image_b64=image_to_b64(annotated),
            raw_image_b64=raw_b64,
            parser_backend=backend_name,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    async def _call_omniparser_server(self, raw_b64: str, w: int, h: int) -> list[GroundedElement]:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(
                self.omniparser_endpoint.rstrip("/") + "/parse",
                json={"base64_image": raw_b64},
            )
            r.raise_for_status()
            data: dict[str, Any] = r.json()
        parsed = data.get("parsed_content_list", [])
        results: list[GroundedElement] = []
        for idx, item in enumerate(parsed, start=1):
            bbox_raw = item.get("bbox", [0, 0, 0.05, 0.05])
            x1, y1, x2, y2 = [float(v) for v in bbox_raw]
            if max(x1, y1, x2, y2) <= 1.01:
                px, py = int(x1 * w), int(y1 * h)
                pw, ph = max(8, int((x2 - x1) * w)), max(8, int((y2 - y1) * h))
            else:
                px, py = int(x1), int(y1)
                pw, ph = max(8, int(x2 - x1)), max(8, int(y2 - y1))
            content = str(item.get("content", f"element_{idx}"))
            results.append(
                GroundedElement(
                    id=idx,
                    label=content[:80],
                    role=str(item.get("type", "icon")),
                    source="som",
                    bbox=make_bbox(px, py, pw, ph, w, h),
                    confidence=0.92,
                    interactable=bool(item.get("interactivity", True)),
                    anchor_text=content[:80],
                )
            )
        return results

    def _detect_visual_regions(
        self,
        image: Image.Image,
        start_id: int,
        existing: list[GroundedElement],
        max_new: int = 12,
    ) -> list[GroundedElement]:
        """Lightweight numpy gradient-energy region proposer (zero GPU weights required)."""
        w, h = image.size
        small_w, small_h = 320, max(180, int(320 * h / max(w, 1)))
        gray = np.asarray(image.resize((small_w, small_h)).convert("L"), dtype=np.float32)

        gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
        gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
        edges = gx + gy

        grid_x, grid_y = 16, 12
        cell_w = small_w // grid_x
        cell_h = small_h // grid_y
        proposals: list[tuple[float, int, int, int, int]] = []

        sx = w / small_w
        sy = h / small_h
        for ry in range(grid_y):
            for rx in range(grid_x):
                patch = edges[ry * cell_h : (ry + 1) * cell_h, rx * cell_w : (rx + 1) * cell_w]
                score = float(np.mean(patch))
                if score > 16.0:
                    bx = int(rx * cell_w * sx)
                    by = int(ry * cell_h * sy)
                    bw = int(cell_w * sx)
                    bh = int(cell_h * sy)
                    if not self._overlaps_existing(bx, by, bw, bh, existing):
                        proposals.append((score, bx, by, bw, bh))

        proposals.sort(key=lambda t: t[0], reverse=True)
        out: list[GroundedElement] = []
        eid = start_id
        for score, bx, by, bw, bh in proposals[:max_new]:
            out.append(
                GroundedElement(
                    id=eid,
                    label=f"Visual Region {eid}",
                    role="region",
                    source="som",
                    bbox=make_bbox(bx, by, bw, bh, w, h),
                    confidence=round(min(0.88, score / 45.0), 2),
                    interactable=True,
                    anchor_text=f"region_{eid}",
                )
            )
            eid += 1
        return out

    def _overlaps_existing(
        self, x: int, y: int, w: int, h: int, existing: list[GroundedElement]
    ) -> bool:
        cx, cy = x + w / 2, y + h / 2
        for el in existing:
            b = el.bbox
            if b.x <= cx <= b.x + b.width and b.y <= cy <= b.y + b.height:
                return True
        return False

    def _draw_som_overlay(self, img: Image.Image, elements: list[GroundedElement]) -> Image.Image:
        overlay = img.convert("RGBA")
        draw = ImageDraw.Draw(overlay)
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None

        for el in elements:
            color = _SOM_COLORS[(el.id - 1) % len(_SOM_COLORS)]
            b = el.bbox
            x2, y2 = b.x + b.width, b.y + b.height
            # Soft translucent fill + sharp border
            draw.rectangle([b.x, b.y, x2, y2], fill=(*color, 26), outline=(*color, 235), width=2)
            # Numeric badge
            tag = str(el.id)
            tw = 14 + len(tag) * 7
            th = 18
            bx = max(0, b.x)
            by = max(0, b.y - th if b.y >= th else b.y)
            draw.rounded_rectangle([bx, by, bx + tw, by + th], radius=4, fill=(*color, 245))
            draw.text((bx + 5, by + 3), tag, fill=(255, 255, 255, 255), font=font)

        return overlay.convert("RGB")
