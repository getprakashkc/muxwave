"""Aspect-ratio presets and resolution helpers (even dims for yuv420p)."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


# Named presets → width:height as reduced fractions.
ASPECT_PRESETS: dict[str, Fraction] = {
    "16:9": Fraction(16, 9),  # YouTube / landscape
    "9:16": Fraction(9, 16),  # Stories / Reels / TikTok
    "1:1": Fraction(1, 1),  # Square
    "4:5": Fraction(4, 5),  # Instagram portrait
    "21:9": Fraction(21, 9),  # Ultrawide / cinematic
    "4:3": Fraction(4, 3),  # Classic
    "3:2": Fraction(3, 2),  # Photo-ish
}

# Short aliases for CLI convenience.
ASPECT_ALIASES: dict[str, str] = {
    "landscape": "16:9",
    "widescreen": "16:9",
    "youtube": "16:9",
    "vertical": "9:16",
    "portrait": "9:16",
    "stories": "9:16",
    "reels": "9:16",
    "tiktok": "9:16",
    "square": "1:1",
    "ig": "4:5",
    "instagram": "4:5",
    "ultrawide": "21:9",
    "cinematic": "21:9",
    "classic": "4:3",
}

# Named output sizes → target for the longer edge (pixels).
SIZE_PRESETS: dict[str, int] = {
    "4k": 3840,
    "1440": 2560,
    "1080": 1920,
    "720": 1280,
    "480": 854,
}


def _aspect_label(aspect: Fraction) -> str:
    for name, value in ASPECT_PRESETS.items():
        if value == aspect:
            return name
    return f"{aspect.numerator}:{aspect.denominator}"


@dataclass(frozen=True)
class Resolution:
    width: int
    height: int
    aspect: Fraction

    @property
    def label(self) -> str:
        return f"{self.width}x{self.height} ({_aspect_label(self.aspect)})"


def parse_aspect(value: str) -> Fraction:
    """Parse '16:9', '1.777', or a named alias into a Fraction."""
    key = value.strip().lower().replace(" ", "")
    key = ASPECT_ALIASES.get(key, key)
    if key in ASPECT_PRESETS:
        return ASPECT_PRESETS[key]
    if ":" in key:
        a, b = key.split(":", 1)
        num, den = Fraction(a), Fraction(b)
        if den == 0:
            raise ValueError(f"Invalid aspect ratio: {value}")
        return Fraction(num, den)
    # Decimal like 1.777…
    ratio = Fraction(key).limit_denominator(1000)
    if ratio <= 0:
        raise ValueError(f"Invalid aspect ratio: {value}")
    return ratio


def _even(n: int) -> int:
    n = max(2, int(n))
    return n if n % 2 == 0 else n - 1


def resolution_from_long_edge(aspect: Fraction, long_edge: int) -> Resolution:
    """Fit aspect into a box whose longer side is long_edge (even H.264 dims)."""
    long_edge = _even(long_edge)
    if aspect >= 1:
        width = long_edge
        height = _even(int(round(long_edge / float(aspect))))
    else:
        height = long_edge
        width = _even(int(round(long_edge * float(aspect))))
    return Resolution(width=width, height=height, aspect=aspect)


def resolution_from_width(aspect: Fraction, width: int) -> Resolution:
    width = _even(width)
    height = _even(int(round(width / float(aspect))))
    return Resolution(width=width, height=height, aspect=aspect)


def resolution_from_height(aspect: Fraction, height: int) -> Resolution:
    height = _even(height)
    width = _even(int(round(height * float(aspect))))
    return Resolution(width=width, height=height, aspect=aspect)


def resolve_resolution(
    *,
    aspect: str | None = "16:9",
    size: str | None = "4k",
    width: int | None = None,
    height: int | None = None,
) -> Resolution:
    """
    Resolve final width/height.

    Priority:
      1. Both --width and --height → use them (aspect informational only)
      2. One of --width / --height + aspect → derive the other
      3. --aspect + --size (long-edge preset) → derive both
    """
    ratio = parse_aspect(aspect or "16:9")

    if width is not None and height is not None:
        return Resolution(width=_even(width), height=_even(height), aspect=ratio)

    if width is not None:
        return resolution_from_width(ratio, width)

    if height is not None:
        return resolution_from_height(ratio, height)

    size_key = (size or "4k").strip().lower()
    if size_key not in SIZE_PRESETS:
        raise ValueError(
            f"Unknown size '{size}'. Choose from: {', '.join(SIZE_PRESETS)}"
        )
    return resolution_from_long_edge(ratio, SIZE_PRESETS[size_key])


def aspect_choices_help() -> str:
    presets = ", ".join(ASPECT_PRESETS)
    aliases = ", ".join(sorted(ASPECT_ALIASES))
    return f"presets: {presets}; aliases: {aliases}; or W:H / decimal"
