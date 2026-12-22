#version 430
in vec2 in_p; out vec2 q; out vec2 uv; void main(){ q=in_p; uv=in_p*.5+.5; gl_Position=vec4(in_p,.9999999,1.); }
