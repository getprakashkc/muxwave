#version 330

/*
  Tape look: dark trading-grid field, drifting ticker bars, live scope.
*/

in vec2 v_uv;
out vec4 f_color;

uniform vec2 u_resolution;
uniform float u_time;
uniform float u_bass;
uniform float u_mid;
uniform float u_treble;
uniform float u_onset;
uniform float u_rms;
uniform float u_wave_l;
uniform float u_wave_r;
uniform sampler2D u_wave_tex;

float hash(vec2 p) {
    p = fract(p * vec2(173.3, 79.1));
    p += dot(p, p + 31.7);
    return fract(p.x * p.y);
}

float sample_wave(float x01) {
    float enc = texture(u_wave_tex, vec2(clamp(x01, 0.0, 1.0), 0.5)).r;
    return enc * 2.0 - 1.0;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    float nx = gl_FragCoord.x / u_resolution.x;
    float t = u_time;

    vec3 bg = vec3(0.03, 0.045, 0.04);
    float vx = abs(fract(nx * 28.0) - 0.5);
    float hy = abs(fract((uv.y + 0.5) * 16.0) - 0.5);
    float grid = smoothstep(0.035, 0.0, vx) * 0.10 + smoothstep(0.04, 0.0, hy) * 0.09;
    vec3 col = bg + vec3(0.12, 0.28, 0.20) * grid;

    float cols = 22.0;
    float cell = floor(nx * cols);
    float cx = fract(nx * cols);
    float h = hash(vec2(cell, 3.1));
    float rise = 0.18 + 0.55 * h + 0.22 * u_bass + 0.12 * sin(t * 0.7 + cell);
    float body = step(cx, 0.62) * step(0.08, cx);
    float inbar = step(abs(uv.y), rise * 0.42);
    float up = step(0.45, h);
    vec3 bar = mix(vec3(0.78, 0.18, 0.16), vec3(0.18, 0.78, 0.42), up);
    col += bar * body * inbar * (0.18 + 0.22 * u_mid) * (0.55 + 0.45 * u_rms);

    float ticker = abs(fract(uv.y * 3.4 - t * (0.35 + 0.4 * u_treble)) - 0.5);
    col += vec3(0.25, 0.55, 0.38) * smoothstep(0.48, 0.5, ticker) * 0.08;

    float amp = 0.10 + 0.07 * u_rms + 0.05 * u_bass;
    float w = sample_wave(nx) + 0.03 * (u_wave_l - u_wave_r);
    float d = abs(uv.y - w * amp);
    float scope = smoothstep(0.007, 0.0011, d) + exp(-d * 150.0) * 0.24;
    col += vec3(0.86, 0.96, 0.88) * scope;

    float pulse = smoothstep(0.18, 0.88, u_onset);
    col += vec3(0.95, 0.82, 0.28) * pulse * 0.07;
    col *= 0.76 + 0.24 * (0.4 + u_rms);
    col *= smoothstep(1.35, 0.25, length(uv)) * 0.35 + 0.65;

    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
