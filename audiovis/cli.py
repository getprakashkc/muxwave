"""CLI: analyze → render → FFmpeg mux."""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

from .analyze import analyze_audio, write_sidecar_wav
from .aspect import (
    ASPECT_PRESETS,
    SIZE_PRESETS,
    aspect_choices_help,
    resolve_resolution,
)
from .captions import resolve_ass
from .encode import build_ffmpeg_cmd, open_ffmpeg_writer
from .looks import LOOKS, list_looks
from .render import FluidRenderer


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="lyricscope",
        description=(
            "Lyricscope — render audio-reactive GLSL lyric videos "
            "with librosa envelopes, ModernGL, and FFmpeg."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Aspect examples:\n"
            "  --aspect 16:9 --size 4k          → 3840x2160\n"
            "  --aspect 9:16 --size 1080        → 1080x1920 (vertical)\n"
            "  --aspect square --size 1080      → 1080x1080\n"
            "  --aspect 21:9 --width 2560       → 2560x1098\n"
            "  --width 1920 --height 1080       → exact pixels\n"
        ),
    )
    p.add_argument(
        "input",
        nargs="?",
        default="somesong.wav",
        help="Input audio (default: somesong.wav)",
    )
    p.add_argument(
        "-o",
        "--output",
        default="somesong_output_4k.mp4",
        help="Output MP4 path (default: somesong_output_4k.mp4)",
    )
    p.add_argument(
        "--aspect",
        default="16:9",
        metavar="RATIO",
        help=f"Aspect ratio ({aspect_choices_help()}). Default: 16:9",
    )
    p.add_argument(
        "--size",
        default="4k",
        choices=sorted(SIZE_PRESETS.keys(), key=lambda k: -SIZE_PRESETS[k]),
        help="Long-edge size preset used with --aspect (default: 4k)",
    )
    p.add_argument(
        "--width",
        type=int,
        default=None,
        help="Explicit width (overrides --size; pairs with --aspect or --height)",
    )
    p.add_argument(
        "--height",
        type=int,
        default=None,
        help="Explicit height (overrides --size; pairs with --aspect or --width)",
    )
    p.add_argument("--fps", type=float, default=60.0)
    p.add_argument(
        "--max-seconds",
        type=float,
        default=None,
        help="Only render the first N seconds (useful for previews)",
    )
    p.add_argument(
        "--preview",
        action="store_true",
        help="Shortcut: --size 720, 30fps, first 8 seconds (keeps --aspect)",
    )
    p.add_argument(
        "--list-aspects",
        action="store_true",
        help="Print aspect presets and example resolutions, then exit",
    )
    p.add_argument(
        "--look",
        default="fluid",
        help=f"Visual look preset ({', '.join(list_looks())}). Default: fluid",
    )
    p.add_argument(
        "--list-looks",
        action="store_true",
        help="Print visual look presets, then exit",
    )
    p.add_argument(
        "--captions",
        default=None,
        help="JSON lyric cues or ASS file to burn into the video",
    )
    p.add_argument(
        "--handle",
        default="",
        help="Social handle watermark (e.g. @YourName). Empty disables.",
    )
    p.add_argument("--crf", type=int, default=16, help="x264 CRF (lower = higher quality)")
    p.add_argument("--preset", default="medium", help="x264 encode preset")
    p.add_argument(
        "--audio-codec",
        default="pcm_s16le",
        help="Audio codec: pcm_s16le (default) or aac (recommended for phones)",
    )
    p.add_argument(
        "--audio-bitrate",
        default="320k",
        help="AAC bitrate when --audio-codec aac (default: 320k)",
    )
    return p.parse_args(argv)


def _print_aspect_table() -> None:
    print("Aspect presets (examples by --size):\n")
    sizes = ("720", "1080", "4k")
    header = f"{'aspect':<10}" + "".join(f"{s:>14}" for s in sizes)
    print(header)
    print("-" * len(header))
    for name in ASPECT_PRESETS:
        cells = []
        for s in sizes:
            r = resolve_resolution(aspect=name, size=s)
            cells.append(f"{r.width}x{r.height}")
        print(f"{name:<10}" + "".join(f"{c:>14}" for c in cells))
    print("\nAliases: landscape, vertical, square, stories, reels, ig, ultrawide, …")
    print("Custom:  --aspect 2.39  or  --aspect 5:4")


def _print_looks() -> None:
    print("Visual looks (--look):\n")
    width = max(len(k) for k in LOOKS)
    for name, desc in LOOKS.items():
        print(f"  {name:<{width}}  {desc}")
    print("\nAdd yours under audiovis/shaders/looks/ and register in audiovis/looks.py")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_aspects:
        _print_aspect_table()
        return 0
    if args.list_looks:
        _print_looks()
        return 0

    if args.preview:
        args.size = "720"
        args.fps = 30.0
        if args.max_seconds is None:
            args.max_seconds = 8.0
        if args.output == "somesong_output_4k.mp4":
            args.output = "somesong_preview.mp4"

    try:
        res = resolve_resolution(
            aspect=args.aspect,
            size=args.size,
            width=args.width,
            height=args.height,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    args.width, args.height = res.width, res.height

    input_path = Path(args.input)
    output_path = Path(args.output)
    if not input_path.exists():
        print(f"Input not found: {input_path}", file=sys.stderr)
        print("Place somesong.wav here, or pass a path. See README.", file=sys.stderr)
        return 1

    print(f"Analyzing {input_path} …")
    envelopes = analyze_audio(
        input_path,
        fps=args.fps,
        max_seconds=args.max_seconds,
    )
    print(
        f"  {envelopes.duration:.2f}s @ {envelopes.fps:g}fps → {envelopes.n_frames} frames "
        f"· {res.label} · ~{envelopes.tempo_bpm:.0f} BPM"
    )

    with tempfile.TemporaryDirectory(prefix="audiovis_") as tmp:
        tmp_dir = Path(tmp)
        audio_wav = write_sidecar_wav(
            input_path,
            tmp_dir / "audio_pcm.wav",
            max_seconds=args.max_seconds,
        )
        ass_path = resolve_ass(
            args.captions,
            work_dir=tmp_dir,
            width=args.width,
            height=args.height,
        )

        # Encode to a local temp file first (more reliable for large outputs),
        # then move into the requested destination.
        temp_out = tmp_dir / output_path.name
        cmd = build_ffmpeg_cmd(
            width=args.width,
            height=args.height,
            fps=args.fps,
            audio_wav=audio_wav,
            output_mp4=temp_out,
            ass_path=ass_path,
            video_crf=args.crf,
            video_preset=args.preset,
            audio_codec=args.audio_codec,
            audio_bitrate=args.audio_bitrate,
        )

        print(f"Starting ModernGL + FFmpeg (look={args.look}) …")
        handle = (args.handle or "").strip() or None
        try:
            renderer = FluidRenderer(
                args.width,
                args.height,
                handle=handle,
                look=args.look,
            )
        except (ValueError, FileNotFoundError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
        proc = open_ffmpeg_writer(cmd)
        assert proc.stdin is not None

        t0 = time.perf_counter()
        try:
            for i in range(envelopes.n_frames):
                frame = renderer.render_frame(envelopes, i)
                proc.stdin.write(frame)
                if i == 0 or (i + 1) % max(1, envelopes.n_frames // 20) == 0:
                    elapsed = time.perf_counter() - t0
                    fps_eff = (i + 1) / max(elapsed, 1e-6)
                    print(
                        f"  frame {i + 1}/{envelopes.n_frames}  ({fps_eff:.1f} render fps)",
                        flush=True,
                    )
            proc.stdin.close()
            stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            code = proc.wait()
        except BrokenPipeError:
            stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            code = proc.wait()
            print("FFmpeg pipe broke:", stderr or "(no stderr)", file=sys.stderr)
            renderer.close()
            return 1
        finally:
            renderer.close()

        if code != 0:
            print(f"FFmpeg failed ({code}): {stderr}", file=sys.stderr)
            return code

        output_path.parent.mkdir(parents=True, exist_ok=True)
        # Prefer rename within same filesystem; fall back to copy for mounts.
        try:
            temp_out.replace(output_path)
        except OSError:
            import shutil

            shutil.copy2(temp_out, output_path)

    elapsed = time.perf_counter() - t0
    print(f"Wrote {output_path} ({res.label}) in {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
