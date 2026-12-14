"""CLI: analyze → render → FFmpeg mux."""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

from .analyze import analyze_audio, write_sidecar_wav
from .captions import resolve_ass
from .encode import build_ffmpeg_cmd, open_ffmpeg_writer
from .render import FluidRenderer


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="audiovis",
        description=(
            "Render a 4K 60fps abstract GLSL music video from a WAV file "
            "using librosa envelopes, ModernGL, and FFmpeg."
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
    p.add_argument("--width", type=int, default=3840)
    p.add_argument("--height", type=int, default=2160)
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
        help="Shortcut: 1280x720, 30fps, first 8 seconds",
    )
    p.add_argument(
        "--captions",
        default=None,
        help="JSON lyric cues or ASS file to burn into the video",
    )
    p.add_argument("--crf", type=int, default=16, help="x264 CRF (lower = higher quality)")
    p.add_argument("--preset", default="medium", help="x264 preset")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.preview:
        args.width, args.height, args.fps = 1280, 720, 30.0
        if args.max_seconds is None:
            args.max_seconds = 8.0
        if args.output == "somesong_output_4k.mp4":
            args.output = "somesong_preview.mp4"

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
        f"({args.width}x{args.height})"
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

        cmd = build_ffmpeg_cmd(
            width=args.width,
            height=args.height,
            fps=args.fps,
            audio_wav=audio_wav,
            output_mp4=output_path,
            ass_path=ass_path,
            video_crf=args.crf,
            video_preset=args.preset,
        )

        print("Starting ModernGL + FFmpeg …")
        renderer = FluidRenderer(args.width, args.height)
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

    elapsed = time.perf_counter() - t0
    print(f"Wrote {output_path} in {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
