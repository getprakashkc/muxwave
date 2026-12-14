"""Render a music-reactive @handle watermark texture."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _find_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def make_handle_texture(
    handle: str = "@Agnialgo",
    *,
    font_size: int = 64,
    padding: int = 28,
) -> tuple[np.ndarray, int, int]:
    """Return RGBA uint8 array and width/height for an OpenGL texture."""
    font = _find_font(font_size)
    # Measure text
    probe = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    draw = ImageDraw.Draw(probe)
    bbox = draw.textbbox((0, 0), handle, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    w = tw + padding * 2
    h = th + padding * 2
    # Keep even dims for GPU friendliness.
    w += w % 2
    h += h % 2

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Soft shadow then main text.
    x, y = padding - bbox[0], padding - bbox[1]
    draw.text((x + 2, y + 2), handle, font=font, fill=(0, 0, 0, 140))
    draw.text((x, y), handle, font=font, fill=(220, 245, 250, 220))
    arr = np.asarray(img, dtype=np.uint8)
    return arr, w, h
