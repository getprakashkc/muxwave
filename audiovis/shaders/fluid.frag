#version 330

/*
  Abstract fluid + geometric music visualizer.
  Driven by bass / mid / treble / onset / rms and stereo waveform samples.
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

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    float t = u_time;

    float energy = clamp(0.35 * u_rms + 0.45 * u_bass + 0.2 * u_mid, 0.0, 1.0);
    float pulse = smoothstep(0.15, 0.85, u_onset);

    // Domain-warped fluid field (bass stretches flow, treble adds fine grain).
    vec2 flow = uv;
    flow += 0.18 * vec2(
        fbm(uv * (1.6 + 1.4 * u_bass) + vec2(t * 0.11, t * 0.07)),
        fbm(uv * (1.8 + 1.2 * u_mid) + vec2(-t * 0.09, t * 0.13))
    );
    flow += 0.06 * u_treble * vec2(
        noise(uv * 8.0 + t),
        noise(uv * 9.0 - t * 1.1)
    );

    float fluid = fbm(flow * (2.2 + 1.8 * u_bass) + vec2(0.0, t * 0.08));
    float ridges = abs(fluid * 2.0 - 1.0);
    ridges = pow(1.0 - ridges, 2.2 + 2.0 * u_mid);

    // Concentric geometric rings reacting to mid + onset.
    float r = length(uv);
    float rings = sin((r * (18.0 + 22.0 * u_mid) - t * (1.2 + 2.5 * u_bass)) * 6.28318);
    rings = smoothstep(0.15, 0.95, rings) * (0.25 + 0.75 * u_mid);

    // Soft hex lattice drifting with treble.
    vec2 hex_uv = uv * (4.5 + 3.0 * u_treble);
    hex_uv += vec2(t * 0.04, -t * 0.03);
    float hx = hex_sdf(fract(hex_uv) * 2.0 - 1.0);
    float lattice = smoothstep(0.08, 0.0, abs(hx)) * (0.15 + 0.55 * u_treble);

    // Stereo waveform ribbons + soft traveling swell.
    float wl = u_wave_l * (0.16 + 0.28 * u_bass);
    float wr = u_wave_r * (0.16 + 0.28 * u_mid);
    float swell = 0.08 * sin(uv.x * 6.0 + t * (1.4 + 2.0 * u_bass)) * (0.4 + u_rms);
    float ribbon_l = exp(-pow((uv.y - 0.22 - wl - swell) * 14.0, 2.0));
    float ribbon_r = exp(-pow((uv.y + 0.22 - wr + swell * 0.7) * 14.0, 2.0));
    float ribbon_c = exp(-pow((uv.y - 0.55 * wl) * 22.0, 2.0)) * (0.25 + 0.5 * u_treble);
    float ribbons = (ribbon_l + ribbon_r + ribbon_c) * (0.45 + 0.75 * energy);

    // Central bloom on beat onset.
    float bloom = exp(-r * (3.5 - 2.0 * pulse)) * pulse;

    // Palette: deep ink → teal → amber (avoids purple/cream AI clichés).
    vec3 ink = vec3(0.02, 0.04, 0.06);
    vec3 teal = vec3(0.05, 0.55, 0.62);
    vec3 foam = vec3(0.72, 0.92, 0.88);
    vec3 amber = vec3(0.95, 0.55, 0.18);
    vec3 coral = vec3(0.92, 0.32, 0.28);

    vec3 col = ink;
    col = mix(col, teal, ridges * (0.45 + 0.4 * u_bass));
    col = mix(col, foam, rings * 0.55);
    col += lattice * mix(teal, foam, u_treble) * 0.65;
    col += ribbons * mix(foam, amber, 0.35 + 0.4 * u_mid);
    col = mix(col, amber, bloom * 0.85);
    col += coral * bloom * u_onset * 0.35;

    // Soft vignette + lower fade so burned-in captions stay readable.
    float vig = smoothstep(1.35, 0.25, r);
    col *= 0.55 + 0.45 * vig;
    float bottom = smoothstep(0.05, -0.55, uv.y);
    col = mix(col, col * 0.35, bottom * 0.65);
    float grain = (hash(gl_FragCoord.xy + t * 60.0) - 0.5) * 0.04 * (0.3 + u_treble);
    col += grain;

    // Gentle contrast lift tied to RMS so quiet passages stay dark.
    col *= 0.65 + 0.55 * energy;
    col = pow(max(col, 0.0), vec3(0.92));

    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
