"""Caption helpers: JSON lyric cues → ASS (burned in by FFmpeg libass)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CaptionCue:
    start: float
    end: float
    text: str


def load_cues(path: str | Path) -> list[CaptionCue]:
    """Load cues from JSON or pass through an existing .ass path as empty (use file as-is)."""
    path = Path(path)
    if path.suffix.lower() == ".ass":
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("cues", data.get("captions", []))
    cues: list[CaptionCue] = []
    for row in data:
        cues.append(
            CaptionCue(
                start=float(row["start"]),
                end=float(row["end"]),
                text=str(row["text"]).replace("\n", r"\N"),
            )
        )
    return cues


def _ass_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _pick_font(cues: list[CaptionCue], font: str | None) -> str:
    if font:
        return font
    sample = " ".join(c.text for c in cues[:8])
    if any("\u0900" <= ch <= "\u097F" for ch in sample):
        return "Noto Sans Devanagari"
    return "DejaVu Sans"


def write_ass(
    cues: list[CaptionCue],
    path: str | Path,
    *,
    play_res_x: int = 3840,
    play_res_y: int = 2160,
    font: str | None = None,
    font_size: int | None = None,
    primary_color: str = "&H00FFFFFF",
    outline_color: str = "&H80101018",
    margin_v: int | None = None,
) -> Path:
    """Write a styled ASS subtitle file sized for the target resolution."""
    path = Path(path)
    font = _pick_font(cues, font)
    if font_size is None:
        font_size = max(26, int(round(play_res_y * 0.034)))
    if margin_v is None:
        margin_v = max(48, int(round(play_res_y * 0.10)))
    outline = max(2, int(round(font_size * 0.07)))
    margin_x = max(40, int(round(play_res_x * 0.06)))
    header = f"""[Script Info]
Title: audiovis captions
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {play_res_x}
PlayResY: {play_res_y}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{font_size},{primary_color},&H000000FF,{outline_color},&H64000000,0,0,0,0,100,100,0,0,1,{outline},0,2,{margin_x},{margin_x},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for cue in cues:
        text = cue.text.replace("{", r"\{").replace("}", r"\}")
        styled = r"{\an2\fad(160,200)}" + text
        lines.append(
            f"Dialogue: 0,{_ass_time(cue.start)},{_ass_time(cue.end)},Default,,0,0,0,,{styled}\n"
        )
    path.write_text("".join(lines), encoding="utf-8")
    return path


def resolve_ass(
    captions: str | Path | None,
    *,
    work_dir: Path,
    width: int,
    height: int,
) -> Path | None:
    """Return an ASS path ready for FFmpeg, or None if captions are disabled."""
    if captions is None:
        return None
    src = Path(captions)
    if not src.exists():
        raise FileNotFoundError(f"Captions file not found: {src}")
    if src.suffix.lower() == ".ass":
        return src
    cues = load_cues(src)
    out = work_dir / "captions.ass"
    return write_ass(cues, out, play_res_x=width, play_res_y=height)
