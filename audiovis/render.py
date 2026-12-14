"""Headless ModernGL renderer that streams RGB frames for FFmpeg."""

from __future__ import annotations

import math
import os
from pathlib import Path

import moderngl
import numpy as np

from .analyze import AudioEnvelopes
from .looks import resolve_look_fragment
from .watermark import make_handle_texture

# Prefer software GL on headless VMs without a GPU.
os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
os.environ.setdefault("MESA_GL_VERSION_OVERRIDE", "3.3")


SHADER_DIR = Path(__file__).resolve().parent / "shaders"
WAVE_WINDOW = 4096


class FluidRenderer:
    def __init__(
        self,
        width: int,
        height: int,
        *,
        handle: str | None = None,
        look: str = "fluid",
    ) -> None:
        self.width = int(width)
        self.height = int(height)
        self.handle = handle
        self.look = look
        self.ctx = moderngl.create_context(standalone=True, require=330)
        self.ctx.gc_mode = "auto"

        vert = (SHADER_DIR / "fullscreen.vert").read_text(encoding="utf-8")
        frag = resolve_look_fragment(look).read_text(encoding="utf-8")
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

        # 1×N luminance texture holding the current oscilloscope window.
        self.wave_tex = self.ctx.texture((WAVE_WINDOW, 1), 1, dtype="f1")
        self.wave_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.wave_tex.repeat_x = False
        self.wave_tex.repeat_y = False
        self.wave_tex.use(location=0)
        self.prog["u_wave_tex"] = 0
        self.prog["u_resolution"].value = (float(self.width), float(self.height))

        self.wm_prog = None
        self.wm_vao = None
        self.wm_tex = None
        self.wm_scale = (0.0, 0.0)
        self.wm_anchor = (0.0, 0.0)
        if handle:
            self._init_watermark(handle)

    def _init_watermark(self, handle: str) -> None:
        font_size = max(36, int(round(self.height * 0.028)))
        rgba, tw, th = make_handle_texture(handle, font_size=font_size)
        self.wm_tex = self.ctx.texture((tw, th), 4, rgba.tobytes())
        self.wm_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.wm_tex.repeat_x = False
        self.wm_tex.repeat_y = False

        wvert = (SHADER_DIR / "watermark.vert").read_text(encoding="utf-8")
        wfrag = (SHADER_DIR / "watermark.frag").read_text(encoding="utf-8")
        self.wm_prog = self.ctx.program(vertex_shader=wvert, fragment_shader=wfrag)

        # Unit quad centered at origin with UVs.
        quad = np.array(
            [
                # x, y, u, v
                -1.0,
                -1.0,
                0.0,
                1.0,
                1.0,
                -1.0,
                1.0,
                1.0,
                -1.0,
                1.0,
                0.0,
                0.0,
                1.0,
                1.0,
                1.0,
                0.0,
            ],
            dtype="f4",
        )
        self.wm_vbo = self.ctx.buffer(quad.tobytes())
        self.wm_vao = self.ctx.vertex_array(
            self.wm_prog,
            [(self.wm_vbo, "2f 2f", "in_vert", "in_uv")],
        )

        # Scale watermark to ~28% of frame width, keep aspect.
        target_w = 0.28
        sx = target_w
        sy = target_w * (th / tw) * (self.width / self.height)
        self.wm_scale = (sx, sy)
        # Top-right-ish for vertical phone layouts; still fine on landscape.
        self.wm_anchor = (0.62, 0.78)
        self.wm_prog["u_tex"] = 1
        self.wm_prog["u_scale"].value = self.wm_scale
        self.wm_prog["u_anchor"].value = self.wm_anchor

    def _write_wave_window(self, envelopes: AudioEnvelopes, frame_index: int) -> None:
        sr = envelopes.sample_rate
        center = int(round(frame_index / envelopes.fps * sr))
        half = WAVE_WINDOW // 2
        start = center - half
        end = start + WAVE_WINDOW
        wave = envelopes.waveform
        if start >= 0 and end <= len(wave):
            window = wave[start:end]
        else:
            window = np.zeros(WAVE_WINDOW, dtype=np.float32)
            src_start = max(0, start)
            src_end = min(len(wave), end)
            dst_start = src_start - start
            dst_end = dst_start + (src_end - src_start)
            if src_end > src_start:
                window[dst_start:dst_end] = wave[src_start:src_end]
        enc = np.clip((window + 1.0) * 0.5, 0.0, 1.0)
        self.wave_tex.write(np.ascontiguousarray((enc * 255.0).astype(np.uint8).tobytes()))

    def render_frame(self, envelopes: AudioEnvelopes, frame_index: int) -> bytes:
        i = min(frame_index, envelopes.n_frames - 1)
        t = frame_index / envelopes.fps
        self._write_wave_window(envelopes, frame_index)
        self.wave_tex.use(location=0)

        # Only set uniforms the active look actually uses (GLSL may strip unused).
        values = {
            "u_time": float(t),
            "u_bass": float(envelopes.bass[i]),
            "u_mid": float(envelopes.mid[i]),
            "u_treble": float(envelopes.treble[i]),
            "u_onset": float(envelopes.onset[i]),
            "u_rms": float(envelopes.rms[i]),
            "u_wave_l": float(envelopes.waveform_l[i]),
            "u_wave_r": float(envelopes.waveform_r[i]),
        }
        for key, value in values.items():
            if key in self.prog:
                self.prog[key].value = value

        self.fbo.use()
        self.ctx.clear(0.0, 0.0, 0.0)
        self.ctx.disable(moderngl.BLEND)
        self.vao.render(moderngl.TRIANGLE_STRIP)

        if self.wm_prog is not None and self.wm_vao is not None and self.wm_tex is not None:
            bass = float(envelopes.bass[i])
            onset = float(envelopes.onset[i])
            heart = float(envelopes.heartbeat[i])
            shake = 0.004 + 0.018 * onset + 0.012 * bass
            # Organic vibration: elliptical jitter locked to music energy.
            ox = shake * math.sin(t * 28.0 + onset * 9.0)
            oy = shake * math.cos(t * 33.0 + bass * 7.0) * (0.7 + 0.6 * heart)
            pulse = min(1.0, 0.25 + 0.55 * onset + 0.35 * bass)
            self.wm_tex.use(location=1)
            self.wm_prog["u_offset"].value = (ox, oy)
            self.wm_prog["u_alpha"].value = 0.82
            self.wm_prog["u_pulse"].value = pulse
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self.wm_vao.render(moderngl.TRIANGLE_STRIP)
            self.ctx.disable(moderngl.BLEND)

        data = self.fbo.read(components=3, alignment=1)
        arr = np.frombuffer(data, dtype=np.uint8).reshape(self.height, self.width, 3)
        return np.ascontiguousarray(arr[::-1]).tobytes()

    def close(self) -> None:
        if self.wm_tex is not None:
            self.wm_tex.release()
        if self.wm_vao is not None:
            self.wm_vao.release()
        if getattr(self, "wm_vbo", None) is not None:
            self.wm_vbo.release()
        if self.wm_prog is not None:
            self.wm_prog.release()
        self.wave_tex.release()
        self.fbo.release()
        self.color.release()
        self.vao.release()
        self.vbo.release()
        self.prog.release()
        self.ctx.release()
