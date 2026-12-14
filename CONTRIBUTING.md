# Contributing to Lyricscope

Thanks for helping build an open audio → lyric-video toolkit.

## Quick path

1. Fork and clone the repo
2. `python3 -m venv .venv && source .venv/bin/activate`
3. `pip install -r requirements.txt && pip install -e .`
4. Install **FFmpeg** with `libx264` + `libass`
5. `bash scripts/smoke_test.sh`

## Ways to contribute

| Area | Good first tasks |
|------|------------------|
| **Looks (GLSL)** | New `--look` presets under `audiovis/shaders/looks/` |
| **Captions** | Better lyric alignment, ASS styles, RTL / CJK fonts |
| **CLI / UX** | Presets for Reels vs YouTube, progress bars, config files |
| **Docs** | GIFs, platform guides, translated README sections |
| **CI** | Broader smoke matrix (macOS/Windows when feasible) |

## Adding a visual look

1. Copy `audiovis/shaders/looks/fluid.frag` → `yourlook.frag`
2. Declare only the uniforms you need from the contract  
   (`u_bass`, `u_mid`, `u_treble`, `u_onset`, `u_rms`, `u_wave_l`, `u_wave_r`, `u_wave_tex`, `u_time`, `u_resolution`).  
   Unused uniforms are fine to omit — the renderer sets only what the program contains.
3. Register it in `audiovis/looks.py`
4. Run:

```bash
python -m audiovis somesong.wav --look yourlook --preview -o /tmp/look.mp4 --handle ''
```

5. Open a PR with a short description + optional still frame

## Captions & audio rights

- Do **not** commit copyrighted songs or full commercial stems into the repo
- Use `scripts/make_demo_wav.py` or short fair-use clips you own
- Lyric sync via Whisper is **best-effort**; prefer checked-in JSON/ASS for demos

## PR checklist

- [ ] `bash scripts/smoke_test.sh` passes
- [ ] New look registered + listed in README
- [ ] No large binaries (wav/mp4) unless maintainers ask
- [ ] Clear commit messages

## Code style

- Python 3.10+, type hints welcome
- Prefer small, focused PRs (one look **or** one feature)
- Match existing module layout (`analyze` / `render` / `encode` / `captions`)
