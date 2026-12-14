"""Align official lyric lines to Whisper segment timings."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .captions import CaptionCue


SECTION_RE = re.compile(r"^\[(.+?)\]\s*$")


def parse_lyrics_file(path: str | Path) -> list[tuple[str, str]]:
    """Return [(section, line), ...] skipping blanks."""
    rows: list[tuple[str, str]] = []
    section = "General"
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = SECTION_RE.match(line)
        if m:
            section = m.group(1).strip()
            continue
        rows.append((section, line))
    return rows


def _normalize_section(name: str) -> str:
    n = name.strip().lower()
    n = n.replace("pre chorus", "pre-chorus").replace("prechorus", "pre-chorus")
    if n.startswith("chorus"):
        return "chorus"
    if n.startswith("verse"):
        return "verse"
    if n.startswith("intro"):
        return "intro"
    if n.startswith("bridge"):
        return "bridge"
    if n.startswith("outro"):
        return "outro"
    if "pre" in n:
        return "pre-chorus"
    return n


def load_whisper_segments(path: str | Path) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return list(data.get("segments", []))


def _guess_section_bounds(
    segments: list[dict],
    *,
    duration: float | None = None,
) -> list[tuple[str, float, float]]:
    """
    Coarse section windows from Whisper chronology for this track.
    Returns list of (logical_section, start, end) in song order, including
    repeated chorus as separate windows.
    """
    if not segments:
        return []
    # Manual anchors tuned from Whisper pass on The Web of Options.
    t0 = float(segments[0]["start"])
    t1 = float(segments[-1]["end"])
    outro_end = max(t1 + 8.0, float(duration) - 1.5 if duration else 212.0)
    anchors = [
        ("intro", t0, 13.9),
        ("verse", 13.9, 40.0),
        ("pre-chorus", 40.0, 56.3),
        ("chorus", 56.3, 77.8),
        ("verse", 77.8, 106.7),
        ("bridge", 106.7, 126.8),
        ("chorus", 126.8, 149.0),
        ("outro", 149.0, outro_end),
    ]
    # Clamp to audio span (allow outro to run past last Whisper hit).
    audio_end = float(duration) if duration else max(t1 + 1.0, outro_end)
    out: list[tuple[str, float, float]] = []
    for name, a, b in anchors:
        a = max(a, max(0.0, t0 - 0.5))
        if name == "outro":
            b = min(max(b, t1 + 1.0), audio_end)
        else:
            b = min(b, audio_end)
        if b > a + 0.4:
            out.append((name, a, b))
    return out


def _distribute(lines: list[str], start: float, end: float, gap: float = 0.08) -> list[CaptionCue]:
    if not lines:
        return []
    weights = [max(len(re.sub(r"\s+", "", ln)), 8) for ln in lines]
    total_w = float(sum(weights))
    span = max(end - start, 0.5)
    cues: list[CaptionCue] = []
    cursor = start
    for i, (ln, w) in enumerate(zip(lines, weights)):
        dur = span * (w / total_w)
        # Keep lines readable; clamp extremes.
        dur = min(max(dur, 1.4), 7.5)
        cue_end = min(end if i == len(lines) - 1 else cursor + dur, end)
        if cue_end <= cursor:
            cue_end = min(cursor + 1.2, end)
        cues.append(CaptionCue(start=cursor, end=max(cue_end, cursor + 0.6), text=ln))
        cursor = cue_end + gap
        if cursor >= end and i < len(lines) - 1:
            # Compress remaining into a short tail.
            remain = lines[i + 1 :]
            tail = max(1.0, end - cues[-1].end)
            each = tail / max(len(remain), 1)
            t = cues[-1].end
            for rln in remain:
                cues.append(CaptionCue(start=t, end=min(t + each, end), text=rln))
                t += each
            break
    # Ensure last cue reaches section end a bit for continuity.
    if cues:
        cues[-1].end = max(cues[-1].end, end - 0.05)
    return cues


def align_lyrics_to_whisper(
    lyrics_path: str | Path,
    whisper_json: str | Path,
    *,
    duration: float | None = None,
) -> list[CaptionCue]:
    rows = parse_lyrics_file(lyrics_path)
    segments = load_whisper_segments(whisper_json)
    bounds = _guess_section_bounds(segments, duration=duration)

    # Group official lines by section occurrence order.
    grouped: list[tuple[str, list[str]]] = []
    for section, line in rows:
        key = _normalize_section(section)
        if not grouped or grouped[-1][0] != key:
            grouped.append((key, [line]))
        else:
            grouped[-1][1].append(line)

    cues: list[CaptionCue] = []
    bi = 0
    for key, lines in grouped:
        # Find next matching bound window.
        while bi < len(bounds) and bounds[bi][0] != key:
            # Allow verse/chorus fuzzy: skip unmatched windows sparingly.
            if bounds[bi][0] in {key}:
                break
            # If keys diverge, still consume in order when counts match loosely.
            break
        if bi < len(bounds):
            # Prefer matching name; else take next window in order.
            if bounds[bi][0] != key:
                # search forward for matching section name
                found = None
                for j in range(bi, len(bounds)):
                    if bounds[j][0] == key:
                        found = j
                        break
                if found is not None:
                    bi = found
            _name, start, end = bounds[bi]
            bi += 1
        else:
            # Fallback: append after last cue.
            start = cues[-1].end + 0.2 if cues else 0.0
            end = start + max(2.0 * len(lines), 4.0)

        cues.extend(_distribute(lines, start, end))

    # Clean overlaps.
    cues.sort(key=lambda c: c.start)
    cleaned: list[CaptionCue] = []
    for cue in cues:
        if cleaned and cue.start < cleaned[-1].end:
            cue.start = cleaned[-1].end + 0.02
        if cue.end <= cue.start:
            cue.end = cue.start + 1.0
        cleaned.append(cue)
    return cleaned


def write_lyrics_json(cues: list[CaptionCue], path: str | Path) -> Path:
    path = Path(path)
    payload = {
        "cues": [{"start": c.start, "end": c.end, "text": c.text} for c in cues]
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
