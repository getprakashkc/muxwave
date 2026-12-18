# muxwave

**Drop in a song. Get a lyric video.**

Open-source audio-reactive GLSL renderer: **librosa** envelopes → **ModernGL** looks → **FFmpeg** mux, with optional captions and a music-reactive social handle.

> Python package module remains `audiovis`; CLI entry points are `muxwave`, `lyricscope` (alias), and `audiovis`.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

# Demo tone + short preview
python scripts/make_demo_wav.py -o somesong.wav
muxwave --preview --captions examples/captions.json --handle '@You'

# Contributor smoke test
bash scripts/smoke_test.sh
```

Requires **FFmpeg** with `libx264` and `libass`.

### Common outputs

```bash
# YouTube landscape 1080p
muxwave song.wav --aspect 16:9 --size 1080 --fps 30 \
  --captions cues.json --handle '@You' --audio-codec aac -o youtube.mp4

# Phone / Reels vertical
muxwave song.wav --aspect 9:16 --size 1080 --fps 30 \
  --captions cues.json --handle '@You' --audio-codec aac -o vertical.mp4
```

## Looks (`--look`)

| Look | Description |
|------|-------------|
| `fluid` (default) | Teal fluid field, rings, live oscilloscope |
| `minimal` | Dark field, crisp scope, soft onset ring |
| `ink` | High-contrast ink/paper hatch |
| `dawn` | Warm morning sky, sun disc, live oscilloscope |
| `tape` | Dark trading grid, candle bars, live oscilloscope |

```bash
muxwave --list-looks
muxwave song.wav --look minimal --preview --handle ''
```

Add a new look: copy `audiovis/shaders/looks/fluid.frag`, keep the uniform contract, register in `audiovis/looks.py`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Aspect ratios

| `--aspect` | Use |
|------------|-----|
| `16:9` (default) | YouTube / landscape |
| `9:16` | Stories / Reels / TikTok |
| `1:1` / `square` | Square |
| `4:5` / `ig` | Instagram portrait |
| `21:9` / `ultrawide` | Cinematic |
| `W:H` or decimal | Custom |

Pair with `--size {4k,1440,1080,720,480}` (long edge). `--preview` → size 720, 30fps, 8s.

## Captions

JSON cues or `.ass`:

```bash
muxwave song.wav --captions examples/captions.json
```

```json
{
  "cues": [
    {"start": 0.4, "end": 2.2, "text": "low tide rising"}
  ]
}
```

Devanagari / non-Latin scripts use system fonts when available (e.g. Noto Sans Devanagari). Whisper-assisted timing is best-effort — prefer hand-tuned JSON for releases.

Example aligned cues for a demo track: `examples/web_of_options_captions.json`.

## Pipeline

1. **Analyze** — bass / mid / treble / onset / RMS / waveform window  
2. **Render** — headless ModernGL look + optional handle watermark  
3. **Encode** — FFmpeg H.264 + AAC or PCM audio, optional ASS burn-in  

## Useful flags

| Flag | Meaning |
|------|---------|
| `--look NAME` | Visual preset |
| `--aspect` / `--size` | Framing |
| `--captions PATH` | JSON or ASS |
| `--handle @Name` | Music-reactive watermark |
| `--audio-codec aac` | Phone / YouTube friendly |
| `--list-aspects` / `--list-looks` | Discovery |

## Contributing

We welcome looks, caption tooling, docs, and CI help. Start here:

- [CONTRIBUTING.md](CONTRIBUTING.md)
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- [SECURITY.md](SECURITY.md)

License: [MIT](LICENSE)

## Notes

- Software GL (`llvmpipe`) works headless but is slow for 4K / full tracks — a GPU helps a lot.
- Do not commit copyrighted songs into PRs; use the demo WAV generator.
