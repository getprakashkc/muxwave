#!/usr/bin/env python3
"""Synthesize a short stereo demo WAV (kick / pad / hats) for pipeline smoke tests."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf


def synth(duration: float = 8.0, sr: int = 44100) -> np.ndarray:
    n = int(duration * sr)
    t = np.arange(n) / sr
    bpm = 110.0
    beat = 60.0 / bpm

    # Kick drum envelope every beat
    kick = np.zeros(n)
    for i, bt in enumerate(np.arange(0, duration, beat)):
        idx = int(bt * sr)
        length = int(0.18 * sr)
        if idx + length > n:
            break
        tt = np.arange(length) / sr
        env = np.exp(-tt * 28)
        tone = np.sin(2 * np.pi * (55 + 40 * np.exp(-tt * 40)) * tt)
        kick[idx : idx + length] += env * tone * (1.0 if i % 4 != 3 else 1.25)

    # Mid pad / bassline
    pad = 0.22 * np.sin(2 * np.pi * 110 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t))
    pad += 0.12 * np.sin(2 * np.pi * 220 * t + 0.3)

    # Treble hats on off-beats
    hats = np.zeros(n)
    for bt in np.arange(beat * 0.5, duration, beat):
        idx = int(bt * sr)
        length = int(0.04 * sr)
        if idx + length > n:
            break
        noise = np.random.default_rng(idx).standard_normal(length)
        env = np.exp(-np.arange(length) / sr * 90)
        hats[idx : idx + length] += 0.08 * noise * env

    mono = kick + pad + hats
    mono = np.tanh(mono * 1.4) * 0.85

    # Light stereo width
    left = mono
    right = np.roll(mono, 12) * 0.98 + 0.02 * np.sin(2 * np.pi * 330 * t)
    stereo = np.stack([left, right], axis=1).astype(np.float32)
    peak = np.max(np.abs(stereo)) or 1.0
    return stereo / peak * 0.95


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="somesong.wav")
    ap.add_argument("--seconds", type=float, default=8.0)
    ap.add_argument("--sr", type=int, default=44100)
    args = ap.parse_args()
    audio = synth(args.seconds, args.sr)
    out = Path(args.output)
    sf.write(str(out), audio, args.sr, subtype="PCM_16")
    print(f"Wrote {out} ({args.seconds}s, {args.sr} Hz stereo PCM16)")


if __name__ == "__main__":
    main()
