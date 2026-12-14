#version 330

/*
  Minimal look: dark field + crisp oscilloscope + soft onset ring.
  Same uniforms as other looks — safe for --look minimal.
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

float sample_wave(float x01) {
    float enc = texture(u_wave_tex, vec2(clamp(x01, 0.0, 1.0), 0.5)).r;
    return enc * 2.0 - 1.0;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    float nx = gl_FragCoord.x / u_resolution.x;
    float r = length(uv);

    float amp = 0.10 + 0.07 * u_rms + 0.05 * u_bass;
    float w = sample_wave(nx) + 0.03 * (u_wave_l - u_wave_r);
    float d = abs(uv.y - w * amp);
    float scope = smoothstep(0.006, 0.001, d) + exp(-d * 160.0) * 0.22;

    float pulse = smoothstep(0.2, 0.9, u_onset);
    float ring = abs(sin((r * 14.0 - u_time * (0.8 + u_bass)) * 6.28318));
    ring = smoothstep(0.92, 1.0, 1.0 - ring) * (0.15 + 0.55 * pulse);

    vec3 bg = vec3(0.015, 0.02, 0.03);
    vec3 line = mix(vec3(0.85, 0.92, 0.95), vec3(0.95, 0.75, 0.35), u_mid);
    vec3 col = bg;
    col += line * scope;
    col += vec3(0.2, 0.55, 0.6) * ring;
    col *= 0.75 + 0.25 * (0.4 + u_rms);
    col *= smoothstep(1.4, 0.2, r) * 0.55 + 0.45;

    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
