#version 330

/*
  Dawn look: warm morning sky, rising sun disc, live oscilloscope.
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
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 19.19);
    return fract(p.x * p.y);
}

float sample_wave(float x01) {
    float enc = texture(u_wave_tex, vec2(clamp(x01, 0.0, 1.0), 0.5)).r;
    return enc * 2.0 - 1.0;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    float nx = gl_FragCoord.x / u_resolution.x;
    float ny = gl_FragCoord.y / u_resolution.y;
    float t = u_time;

    vec3 zenith = vec3(0.07, 0.10, 0.22);
    vec3 midsky = vec3(0.42, 0.22, 0.18);
    vec3 horizon = vec3(0.92, 0.55, 0.22);
    vec3 sky = mix(horizon, midsky, smoothstep(0.08, 0.42, ny));
    sky = mix(sky, zenith, smoothstep(0.38, 0.98, ny));

    float sun_y = -0.02 + 0.04 * u_bass;
    vec2 sun_uv = uv - vec2(0.0, sun_y);
    float sun_r = length(sun_uv);
    float disc = smoothstep(0.20, 0.16, sun_r);
    float glow = exp(-sun_r * (4.6 - 1.4 * u_rms));
    sky += vec3(1.0, 0.72, 0.28) * glow * (0.38 + 0.28 * u_bass);
    sky += vec3(1.0, 0.86, 0.52) * disc * 0.55;

    float rays = abs(sin(atan(sun_uv.y, sun_uv.x) * 9.0 + t * 0.15));
    sky += vec3(0.95, 0.62, 0.22) * rays * glow * (0.08 + 0.16 * u_mid);

    float haze = abs(fract(uv.y * 7.0 - t * 0.04) - 0.5);
    sky += vec3(0.55, 0.28, 0.12) * smoothstep(0.46, 0.5, haze) * 0.08 * (0.4 + u_treble);

    float amp = 0.09 + 0.07 * u_rms + 0.05 * u_bass;
    float w = sample_wave(nx) + 0.03 * (u_wave_l - u_wave_r);
    float d = abs(uv.y - w * amp);
    float scope = smoothstep(0.007, 0.0012, d) + exp(-d * 140.0) * 0.28;
    sky += vec3(0.98, 0.95, 0.86) * scope * 0.85;

    float pulse = smoothstep(0.2, 0.9, u_onset);
    sky += vec3(1.0, 0.8, 0.4) * pulse * 0.08;
    sky *= 0.78 + 0.22 * (0.4 + u_rms);
    sky += (hash(gl_FragCoord.xy + t) - 0.5) * 0.018;

    f_color = vec4(clamp(sky, 0.0, 1.0), 1.0);
}
