#!/usr/bin/env bash
# Headless smoke test for contributors / CI.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export PATH="${HOME}/.local/bin:${PATH}"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
export MESA_GL_VERSION_OVERRIDE="${MESA_GL_VERSION_OVERRIDE:-3.3}"

command -v ffmpeg >/dev/null || { echo "ffmpeg required"; exit 1; }
command -v python3 >/dev/null || { echo "python3 required"; exit 1; }

python3 scripts/make_demo_wav.py -o /tmp/muxwave_demo.wav --seconds 2

for look in fluid minimal ink dawn tape; do
  echo "== look: ${look} =="
  python3 -m audiovis /tmp/muxwave_demo.wav \
    -o "/tmp/muxwave_smoke_${look}.mp4" \
    --look "$look" \
    --aspect 16:9 --width 640 --fps 30 --max-seconds 2 \
    --handle '' \
    --audio-codec aac --preset ultrafast --crf 28
  ffprobe -v error -select_streams v:0 \
    -show_entries stream=width,height -of csv=p=0 \
    "/tmp/muxwave_smoke_${look}.mp4" | grep -q '640,360'
done

echo "OK — smoke renders passed (fluid, minimal, ink, dawn, tape)"
