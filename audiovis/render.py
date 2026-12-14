"""Headless ModernGL renderer that streams RGB frames for FFmpeg."""

from __future__ import annotations

import os
from pathlib import Path

import moderngl
import numpy as np

from .analyze import AudioEnvelopes

# Prefer software GL on headless VMs without a GPU.
os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
os.environ.setdefault("MESA_GL_VERSION_OVERRIDE", "3.3")


SHADER_DIR = Path(__file__).resolve().parent / "shaders"


class FluidRenderer:
    def __init__(self, width: int, height: int) -> None:
        self.width = int(width)
        self.height = int(height)
        self.ctx = moderngl.create_context(standalone=True, require=330)
        self.ctx.gc_mode = "auto"

        vert = (SHADER_DIR / "fullscreen.vert").read_text(encoding="utf-8")
        frag = (SHADER_DIR / "fluid.frag").read_text(encoding="utf-8")
        self.prog = self.ctx.program(vertex_shader=vert, fragment_shader=frag)

        vertices = np.array(
            [-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0],
            dtype="f4",
        )
        self.vbo = self.ctx.buffer(vertices.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(self.vbo, "2f", "in_vert")])

        self.color = self.ctx.texture((self.width, self.height), 3)
        self.fbo = self.ctx.framebuffer(color_attachments=[self.color])
        self.fbo.use()
        self.ctx.viewport = (0, 0, self.width, self.height)

        self.prog["u_resolution"].value = (float(self.width), float(self.height))

    def render_frame(self, envelopes: AudioEnvelopes, frame_index: int) -> bytes:
        i = min(frame_index, envelopes.n_frames - 1)
        t = frame_index / envelopes.fps
        self.prog["u_time"].value = float(t)
        self.prog["u_bass"].value = float(envelopes.bass[i])
        self.prog["u_mid"].value = float(envelopes.mid[i])
        self.prog["u_treble"].value = float(envelopes.treble[i])
        self.prog["u_onset"].value = float(envelopes.onset[i])
        self.prog["u_rms"].value = float(envelopes.rms[i])
        self.prog["u_wave_l"].value = float(envelopes.waveform_l[i])
        self.prog["u_wave_r"].value = float(envelopes.waveform_r[i])
        self.prog["u_beat_phase"].value = float(envelopes.beat_phase[i])
        self.prog["u_heartbeat"].value = float(envelopes.heartbeat[i])
        self.prog["u_tempo_bpm"].value = float(envelopes.tempo_bpm)

        self.fbo.use()
        self.ctx.clear(0.0, 0.0, 0.0)
        self.vao.render(moderngl.TRIANGLE_STRIP)

        # ModernGL reads bottom-up; flip for FFmpeg top-left origin.
        data = self.fbo.read(components=3, alignment=1)
        arr = np.frombuffer(data, dtype=np.uint8).reshape(self.height, self.width, 3)
        return np.ascontiguousarray(arr[::-1]).tobytes()

    def close(self) -> None:
        self.fbo.release()
        self.color.release()
        self.vao.release()
        self.vbo.release()
        self.prog.release()
        self.ctx.release()
