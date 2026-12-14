"""Extract 60fps bass / mid / treble / beat-onset envelopes with librosa."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf


@dataclass
class AudioEnvelopes:
    """Per-frame (fps) audio-driven control signals in [0, 1]."""

    sample_rate: int
    duration: float
    fps: float
    n_frames: int
    bass: np.ndarray
    mid: np.ndarray
    treble: np.ndarray
    onset: np.ndarray
    rms: np.ndarray
    waveform_l: np.ndarray  # per-frame stereo samples for subtle ribbon motion
    waveform_r: np.ndarray
    waveform: np.ndarray  # full-rate mono audio for oscilloscope texture windows
    beat_phase: np.ndarray  # 0..1 within each tracked beat
    heartbeat: np.ndarray  # beat pulse envelope (bloom / accents)
    tempo_bpm: float


def _smooth(x: np.ndarray, win: int) -> np.ndarray:
    win = max(1, int(win))
    if win == 1:
        return x
    kernel = np.ones(win, dtype=np.float64) / win
    return np.convolve(x, kernel, mode="same")


def _normalize(x: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    lo, hi = float(np.min(x)), float(np.max(x))
    if hi - lo < eps:
        return np.zeros_like(x, dtype=np.float32)
    return ((x - lo) / (hi - lo)).astype(np.float32)


def _band_energy(
    y: np.ndarray,
    sr: int,
    hop: int,
    fmin: float,
    fmax: float,
    n_fft: int = 2048,
) -> np.ndarray:
    S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    mask = (freqs >= fmin) & (freqs < fmax)
    if not np.any(mask):
        return np.zeros(S.shape[1], dtype=np.float64)
    return np.sqrt(np.mean(S[mask, :], axis=0))


def _resample_frames(x: np.ndarray, n_frames: int) -> np.ndarray:
    if len(x) == n_frames:
        return x.astype(np.float32)
    if len(x) == 0:
        return np.zeros(n_frames, dtype=np.float32)
    t_src = np.linspace(0.0, 1.0, num=len(x), endpoint=False)
    t_dst = np.linspace(0.0, 1.0, num=n_frames, endpoint=False)
    return np.interp(t_dst, t_src, x).astype(np.float32)


def analyze_audio(
    path: str | Path,
    *,
    fps: float = 60.0,
    max_seconds: float | None = None,
    hop_length: int = 512,
) -> AudioEnvelopes:
    """Load a WAV (or any soundfile-readable audio) and build fps envelopes."""
    path = Path(path)
    y, sr = librosa.load(path, sr=None, mono=False)
    if y.ndim == 1:
        left = right = y
        mono = y
    else:
        left, right = y[0], y[1] if y.shape[0] > 1 else y[0]
        mono = librosa.to_mono(y)

    if max_seconds is not None and max_seconds > 0:
        n = int(sr * max_seconds)
        left, right, mono = left[:n], right[:n], mono[:n]

    duration = float(len(mono) / sr)
    n_frames = max(1, int(round(duration * fps)))

    bass = _band_energy(mono, sr, hop_length, 20.0, 150.0)
    mid = _band_energy(mono, sr, hop_length, 150.0, 2000.0)
    treble = _band_energy(mono, sr, hop_length, 2000.0, min(sr / 2 - 1, 16000.0))
    rms = librosa.feature.rms(y=mono, hop_length=hop_length)[0]
    onset_env = librosa.onset.onset_strength(y=mono, sr=sr, hop_length=hop_length)

    # Soften and emphasize beat punches for the shader pulse.
    onset_smooth = _smooth(onset_env, win=3)
    onset_peak = np.maximum(0.0, onset_env - _smooth(onset_env, win=11))

    tempo_bpm, beat_frames = librosa.beat.beat_track(
        y=mono,
        sr=sr,
        hop_length=hop_length,
        onset_envelope=onset_env,
        units="frames",
    )
    if isinstance(tempo_bpm, np.ndarray):
        tempo_bpm = float(np.atleast_1d(tempo_bpm)[0])
    else:
        tempo_bpm = float(tempo_bpm)
    if tempo_bpm <= 1e-3:
        tempo_bpm = 120.0

    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop_length)
    if len(beat_times) < 2:
        # Fallback: synthetic grid from estimated tempo.
        period = 60.0 / tempo_bpm
        beat_times = np.arange(0.0, duration + period, period)

    frame_times = np.arange(n_frames, dtype=np.float64) / fps
    beat_phase = np.zeros(n_frames, dtype=np.float32)
    heartbeat = np.zeros(n_frames, dtype=np.float32)
    for i, ft in enumerate(frame_times):
        # Phase within the current inter-beat interval.
        idx = int(np.searchsorted(beat_times, ft, side="right") - 1)
        idx = max(0, min(idx, len(beat_times) - 2))
        t0 = float(beat_times[idx])
        t1 = float(beat_times[min(idx + 1, len(beat_times) - 1)])
        span = max(t1 - t0, 1e-4)
        phase = (ft - t0) / span
        beat_phase[i] = float(np.clip(phase, 0.0, 1.0))

        # Sharp beat accent for bloom (not an ECG shape).
        hit = np.exp(-((phase - 0.0) ** 2) / (2 * 0.04**2))
        heartbeat[i] = float(np.clip(hit, 0.0, 1.0))

    # Blend tracked beats with onset so weaker hits still breathe.
    bass_f = _normalize(_smooth(_resample_frames(bass, n_frames), win=3))
    mid_f = _normalize(_smooth(_resample_frames(mid, n_frames), win=3))
    treble_f = _normalize(_smooth(_resample_frames(treble, n_frames), win=2))
    onset_f = _normalize(_resample_frames(onset_peak + 0.35 * onset_smooth, n_frames))
    rms_f = _normalize(_smooth(_resample_frames(rms, n_frames), win=5))
    heartbeat = np.clip(0.7 * heartbeat + 0.45 * onset_f * bass_f, 0.0, 1.0).astype(np.float32)

    # Compact waveform ribbons (one sample per frame, stereo).
    wave_l = _resample_frames(left.astype(np.float64), n_frames)
    wave_r = _resample_frames(right.astype(np.float64), n_frames)
    # Soft clip for shader safety
    wave_l = np.clip(wave_l, -1.0, 1.0).astype(np.float32)
    wave_r = np.clip(wave_r, -1.0, 1.0).astype(np.float32)
    waveform = np.clip(mono.astype(np.float32), -1.0, 1.0)

    return AudioEnvelopes(
        sample_rate=int(sr),
        duration=duration,
        fps=float(fps),
        n_frames=n_frames,
        bass=bass_f,
        mid=mid_f,
        treble=treble_f,
        onset=onset_f,
        rms=rms_f,
        waveform_l=wave_l,
        waveform_r=wave_r,
        waveform=waveform,
        beat_phase=beat_phase,
        heartbeat=heartbeat,
        tempo_bpm=tempo_bpm,
    )


def write_sidecar_wav(src: str | Path, dst: str | Path, max_seconds: float | None = None) -> Path:
    """Copy/truncate audio to an uncompressed PCM WAV for FFmpeg muxing."""
    src, dst = Path(src), Path(dst)
    data, sr = sf.read(str(src), always_2d=True)
    if max_seconds is not None and max_seconds > 0:
        data = data[: int(sr * max_seconds)]
    sf.write(str(dst), data, sr, subtype="PCM_16")
    return dst
