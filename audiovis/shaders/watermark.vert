#version 330

in vec2 in_vert;
in vec2 in_uv;
out vec2 v_uv;

uniform vec2 u_offset;   // NDC offset for shake
uniform vec2 u_scale;    // quad scale in NDC
uniform vec2 u_anchor;   // center position in NDC

void main() {
    v_uv = in_uv;
    vec2 pos = in_vert * u_scale + u_anchor + u_offset;
    gl_Position = vec4(pos, 0.0, 1.0);
}
