#version 330

/*
  Ink look: high-contrast paper/ink geometry with a bright scope line.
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
    p = fract(p * vec2(91.17, 37.29));
    p += dot(p, p + 23.1);
    return fract(p.x * p.y);
}

float sample_wave(float x01) {
    float enc = texture(u_wave_tex, vec2(clamp(x01, 0.0, 1.0), 0.5)).r;
    return enc * 2.0 - 1.0;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    float nx = gl_FragCoord.x / u_resolution.x;
    float r = length(uv);
    float t = u_time;

    // Ruled “paper” lines + diagonal hatch reacting to mid/treble.
    float rules = abs(fract(uv.y * (18.0 + 10.0 * u_mid) + t * 0.05) - 0.5);
    float hatch = abs(fract((uv.x + uv.y) * (22.0 + 12.0 * u_treble) - t * 0.2) - 0.5);
    float paper = smoothstep(0.045, 0.0, rules) * 0.12
                + smoothstep(0.04, 0.0, hatch) * (0.08 + 0.2 * u_treble);

    float amp = 0.11 + 0.08 * u_rms + 0.05 * u_bass;
    float w = sample_wave(nx) + 0.035 * (u_wave_l - u_wave_r);
    float d = abs(uv.y - w * amp);
    float scope = smoothstep(0.008, 0.0012, d) + exp(-d * 120.0) * 0.35;

    float pulse = smoothstep(0.15, 0.85, u_onset);
    float blot = exp(-r * (3.2 - 1.4 * pulse)) * pulse * 0.45;

    vec3 paper_col = vec3(0.07, 0.08, 0.09);
    vec3 ink = vec3(0.92, 0.93, 0.90);
    vec3 accent = vec3(0.85, 0.25, 0.18);
    vec3 col = paper_col;
    col += ink * paper;
    col += ink * scope;
    col = mix(col, accent, blot * 0.65);
    col += (hash(gl_FragCoord.xy + t) - 0.5) * 0.03;
    col *= 0.7 + 0.35 * (0.35 + u_rms);

    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
