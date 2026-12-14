#version 330

in vec2 v_uv;
out vec4 f_color;

uniform sampler2D u_tex;
uniform float u_alpha;
uniform float u_pulse;  // 0..1 brightness pulse from music

void main() {
    vec4 tex = texture(u_tex, v_uv);
    float a = tex.a * u_alpha;
    // Soft cyan-white tint that brightens slightly on beats.
    vec3 rgb = tex.rgb * mix(vec3(0.75, 0.92, 0.95), vec3(1.0, 0.95, 0.85), u_pulse);
    f_color = vec4(rgb, a);
}
