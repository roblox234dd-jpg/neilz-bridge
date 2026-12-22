in vec3 in_p; in vec2 in_uv; in vec4 in_c; in vec4 in_m; out vec2 uv; out vec4 c; flat out vec4 m; out vec3 wp; uniform mat4 VP; uniform float clipY;
void main(){ uv=in_uv; c=in_c; m=in_m; wp=in_p; gl_Position=VP*vec4(in_p,1.); gl_ClipDistance[0]=in_p.y-clipY; }
