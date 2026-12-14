"""Pipe RGB frames into FFmpeg and mux uncompressed WAV (+ optional ASS captions)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def require_ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg not found on PATH. Install FFmpeg and retry.")
    return path


def build_ffmpeg_cmd(
    *,
    width: int,
    height: int,
    fps: float,
    audio_wav: Path,
    output_mp4: Path,
    ass_path: Path | None = None,
    video_crf: int = 16,
    video_preset: str = "medium",
    audio_codec: str = "pcm_s16le",
    audio_bitrate: str = "320k",
) -> list[str]:
    ffmpeg = require_ffmpeg()
    cmd = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(audio_wav),
    ]

    # Burn captions if provided (libass). Escape filtergraph specials.
    if ass_path is not None:
        ass_escaped = (
            str(ass_path.resolve())
            .replace("\\", "/")
            .replace(":", r"\:")
            .replace(",", r"\,")
            .replace("[", r"\[")
            .replace("]", r"\]")
            .replace(";", r"\;")
        )
        cmd += ["-vf", f"ass={ass_escaped}"]

    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        video_preset,
        "-crf",
        str(video_crf),
        "-pix_fmt",
        "yuv420p",
    ]

    codec = audio_codec.lower().strip()
    if codec in {"aac", "phone"}:
        # AAC plays reliably on phones; pcm_s16le inside MP4 often does not.
        cmd += ["-c:a", "aac", "-b:a", audio_bitrate]
    elif codec in {"copy", "pcm", "pcm_s16le"}:
        cmd += ["-c:a", "pcm_s16le"]
    else:
        cmd += ["-c:a", codec]

    cmd += [
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    return cmd


def open_ffmpeg_writer(cmd: list[str]) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
