#version 330

/*
  Abstract fluid + geometric music visualizer.
  Real oscilloscope sound-wave overlay; soft restrained ribbons.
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
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    float a = hash(i);
    float b = hash(i + vec2(1.0, 0.0));
    float c = hash(i + vec2(0.0, 1.0));
    float d = hash(i + vec2(1.0, 1.0));
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(a, b, u.x) + (c - a) * u.y * (1.0 - u.x) + (d - b) * u.x * u.y;
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 m = mat2(1.6, 1.2, -1.2, 1.6);
    for (int i = 0; i < 5; i++) {
        v += a * noise(p);
        p = m * p;
        a *= 0.55;
    }
    return v;
}

float hex_sdf(vec2 p) {
    p = abs(p);
    return max(p.x * 0.866025 + p.y * 0.5, p.y) - 1.0;
}

float sample_wave(float x01) {
    // Wave samples packed as R channel in [-1,1] via (s+1)/2 encoding.
    float enc = texture(u_wave_tex, vec2(clamp(x01, 0.0, 1.0), 0.5)).r;
    return enc * 2.0 - 1.0;
}

float sound_wave_trace(vec2 uv, float nx) {
    // Oscilloscope line across the frame from the live audio window.
    float amp = 0.09 + 0.06 * u_rms + 0.04 * u_bass;
    float w = sample_wave(nx);
    float y = w * amp;
    float d = abs(uv.y - y);
    float core = smoothstep(0.007, 0.0010, d);
    float glow = exp(-d * 140.0) * 0.28;
    return core * 0.95 + glow;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    float nx = gl_FragCoord.x / u_resolution.x;
    float t = u_time;

    float energy = clamp(0.35 * u_rms + 0.45 * u_bass + 0.2 * u_mid, 0.0, 1.0);
    float pulse = smoothstep(0.15, 0.85, u_onset);

    // Domain-warped fluid field (bass stretches flow, treble adds fine grain).
    vec2 flow = uv;
    flow += 0.14 * vec2(
        fbm(uv * (1.5 + 1.1 * u_bass) + vec2(t * 0.10, t * 0.06)),
        fbm(uv * (1.6 + 1.0 * u_mid) + vec2(-t * 0.08, t * 0.12))
    );
    flow += 0.04 * u_treble * vec2(
        noise(uv * 8.0 + t),
        noise(uv * 9.0 - t * 1.1)
    );

    float fluid = fbm(flow * (2.0 + 1.4 * u_bass) + vec2(0.0, t * 0.07));
    float ridges = abs(fluid * 2.0 - 1.0);
    ridges = pow(1.0 - ridges, 2.4 + 1.6 * u_mid);

    // Concentric geometric rings reacting to mid + onset.
    float r = length(uv);
    float rings = sin((r * (16.0 + 18.0 * u_mid) - t * (1.0 + 2.0 * u_bass)) * 6.28318);
    rings = smoothstep(0.2, 0.95, rings) * (0.18 + 0.55 * u_mid);

    // Soft hex lattice drifting with treble.
    vec2 hex_uv = uv * (4.2 + 2.4 * u_treble);
    hex_uv += vec2(t * 0.03, -t * 0.025);
    float hx = hex_sdf(fract(hex_uv) * 2.0 - 1.0);
    float lattice = smoothstep(0.07, 0.0, abs(hx)) * (0.10 + 0.35 * u_treble);

    // Quiet stereo ribbons — thin, dim, less screen presence.
    float wl = u_wave_l * (0.04 + 0.06 * u_bass);
    float wr = u_wave_r * (0.04 + 0.06 * u_mid);
    float swell = 0.02 * sin(uv.x * 5.0 + t * 1.2) * u_rms;
    float ribbon_l = exp(-pow((uv.y - 0.38 - wl - swell) * 42.0, 2.0));
    float ribbon_r = exp(-pow((uv.y + 0.38 - wr + swell) * 42.0, 2.0));
    float ribbons = (ribbon_l + ribbon_r) * (0.08 + 0.12 * energy);

    // Soft central bloom on beat onset (kept restrained).
    float bloom = exp(-r * (4.2 - 1.5 * pulse)) * pulse * 0.55;

    // Real sound-wave oscilloscope overlay.
    float scope = sound_wave_trace(uv, nx);

    // Palette: deep ink → teal → amber
    vec3 ink = vec3(0.02, 0.04, 0.06);
    vec3 teal = vec3(0.05, 0.48, 0.55);
    vec3 foam = vec3(0.70, 0.88, 0.86);
    vec3 amber = vec3(0.90, 0.52, 0.18);
    vec3 coral = vec3(0.85, 0.30, 0.28);
    vec3 wave_col = mix(foam, vec3(0.95, 0.82, 0.55), 0.35 + 0.3 * u_mid);

    vec3 col = ink;
    col = mix(col, teal, ridges * (0.32 + 0.28 * u_bass));
    col = mix(col, foam, rings * 0.40);
    col += lattice * mix(teal, foam, u_treble) * 0.40;
    col += ribbons * mix(foam, amber, 0.25) * 0.55;
    col = mix(col, amber, bloom * 0.45);
    col += coral * bloom * u_onset * 0.18;
    col += wave_col * scope * (0.70 + 0.25 * u_rms);

    // Soft vignette; lighter bottom fade than before.
    float vig = smoothstep(1.35, 0.25, r);
    col *= 0.62 + 0.38 * vig;
    float bottom = smoothstep(0.05, -0.55, uv.y);
    col = mix(col, col * 0.45, bottom * 0.40);
    float grain = (hash(gl_FragCoord.xy + t * 60.0) - 0.5) * 0.03 * (0.25 + u_treble);
    col += grain;

    // Quieter overall lift so bright passages don't blow out.
    col *= 0.72 + 0.38 * energy;
    col = pow(max(col, 0.0), vec3(0.95));

    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
