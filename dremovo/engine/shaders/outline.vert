in vec3 in_p; in vec3 in_n; in vec4 in_c; in vec2 in_uv; in vec4 in_m; in float in_o;
out vec3 wp; out vec3 col; out float vo; uniform mat4 VP; uniform vec3 cam; uniform float pxw; uniform float clipY;
void main(){ float d=length(in_p-cam); float w=in_o*clamp(d*pxw,.0004,.006);
  wp=in_p+in_n*w; vec3 c=in_c.rgb*in_c.rgb; float l=dot(c,vec3(.3,.6,.1)); int k=int(in_m.y+.5);
  col=(k==9||k==10)? vec3(.17,.055,.045) : mix(vec3(l),c,1.3)*.13+.004;
  gl_Position=VP*vec4(wp,1.); gl_Position.z+=.00002*gl_Position.w; vo=in_o; gl_ClipDistance[0]=in_p.y-clipY; }
