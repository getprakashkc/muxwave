# audiovis

Python + ModernGL + FFmpeg music visualizer. Reads a WAV, extracts **60fps** bass / mid / treble / beat-onset envelopes with **librosa**, renders an abstract fluid + geometric GLSL shader at **3840×2160 @ 60fps**, optionally burns **captions**, and muxes the original **uncompressed PCM WAV** into an MP4.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

# Demo song + short preview (720p / 30fps / 8s)
python scripts/make_demo_wav.py -o somesong.wav
python -m audiovis --preview --captions examples/captions.json

# Full 4K 60fps landscape (slow on CPU / software GL)
python -m audiovis somesong.wav -o somesong_output_4k.mp4 --captions examples/captions.json

# Vertical / square / ultrawide
python -m audiovis somesong.wav --aspect 9:16 --size 1080 -o vertical.mp4
python -m audiovis somesong.wav --aspect square --size 1080 -o square.mp4
python -m audiovis somesong.wav --aspect 21:9 --size 4k -o ultrawide.mp4
python -m audiovis --list-aspects
```

Requires **FFmpeg** with `libx264` and `libass` (for caption burn-in).

## Aspect ratios

| `--aspect` | Use |
|------------|-----|
| `16:9` (default) | YouTube / landscape |
| `9:16` | Stories / Reels / TikTok |
| `1:1` / `square` | Square |
| `4:5` / `ig` | Instagram portrait |
| `21:9` / `ultrawide` | Cinematic |
| `4:3`, `3:2` | Classic / photo |
| `W:H` or decimal | Custom (e.g. `2.39`) |

Pair with `--size {4k,1440,1080,720,480}` (sets the **long edge**), or pass `--width` / `--height` for exact pixels. `--preview` keeps your aspect and uses `--size 720`.

## Pipeline

1. **Analyze** (`audiovis/analyze.py`) — band energies, onset strength, RMS, stereo waveform samples, resampled to the target FPS.
2. **Render** (`audiovis/render.py` + `shaders/fluid.frag`) — headless ModernGL framebuffer → raw RGB24 frames.
3. **Encode** (`audiovis/encode.py`) — pipe frames to FFmpeg, mux PCM16 audio (`pcm_s16le`), optionally burn ASS captions.

## Captions

Lyric sync for this track lives in `examples/web_of_options_captions.json` (official lines timed from Whisper vocal segments). Rebuild with:

```bash
python -c "from audiovis.lyrics_align import align_lyrics_to_whisper, write_lyrics_json; write_lyrics_json(align_lyrics_to_whisper('examples/web_of_options_lyrics.txt','examples/web_of_options_whisper.json', duration=214), 'examples/web_of_options_captions.json')"
```

## Captions

Pass JSON lyric cues or a ready-made `.ass` file:

```bash
python -m audiovis somesong.wav --captions examples/captions.json
```

JSON shape:

```json
{
  "cues": [
    {"start": 0.4, "end": 2.2, "text": "low tide rising"}
  ]
}
```

Captions are converted to ASS (4K PlayRes) and burned with FFmpeg `ass=` / libass so timing stays locked to the muxed audio.

## Effects approach

The fragment shader layers:

- **Domain-warped fluid** (bass / mid stretch and flow)
- **Concentric geometric rings** (mid + onset)
- **Hex lattice** (treble sparkle)
- **Quiet stereo ribbons** (thin / low brightness)
- **Live oscilloscope sound-wave** (real audio window texture)
- **Beat-onset bloom**

Edit `audiovis/shaders/fluid.frag` to restyle without touching Python. Uniforms: `u_bass`, `u_mid`, `u_treble`, `u_onset`, `u_rms`, `u_wave_l`, `u_wave_r`, `u_wave_tex`, `u_time`, `u_resolution`.

## Useful flags

| Flag | Meaning |
|------|---------|
| `--aspect RATIO` | Aspect preset, alias, `W:H`, or decimal |
| `--size {4k,1440,1080,720,480}` | Long-edge size with `--aspect` |
| `--list-aspects` | Print preset → resolution table |
| `--preview` | size 720, 30fps, first 8s (keeps `--aspect`) |
| `--max-seconds N` | Truncate analysis + audio |
| `--width` / `--height` / `--fps` | Exact pixels / frame rate |
| `--crf` / `--preset` | x264 quality / speed |
| `--captions PATH` | JSON or ASS burn-in |
| `--handle @Name` | Music-reactive watermark (default `@Agnialgo`) |

## Notes

- Headless machines use Mesa **llvmpipe** (`LIBGL_ALWAYS_SOFTWARE=1`). A real GPU makes 4K 60fps far more practical.
- MP4 with `pcm_s16le` keeps the WAV uncompressed as requested; some players prefer AAC — swap `-c:a` in `encode.py` if you need broader playback.
