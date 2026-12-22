in vec3 in_p; in vec3 in_n; in vec4 in_c; in vec2 in_uv; in vec4 in_m;
invariant gl_Position;
out vec3 wp; out vec3 wn; out vec4 vc; out vec2 uv; flat out vec4 mt;
uniform mat4 VP; uniform float time; uniform vec3 wind; uniform int depthOnly; uniform mat4 SMVP; uniform float clipY;
uniform vec4 xf; // world offset + uniform scale for whole batch
void main(){
  vec3 p=in_p*xf.w+xf.xyz; int k=int(in_m.y+.5);
  if(k==1){ // foliage sway: in_m.w = amplitude
    float ph=dot(p.xz,vec2(.7,.9)); float s=in_m.w;
    p+=wind*s*(.55+.45*sin(time*1.7+ph))+vec3(sin(time*3.1+ph*3.+p.y*2.),.4*sin(time*4.3+ph*5.),cos(time*2.7+ph*4.))*s*.35*length(wind);
  }
  wp=p; wn=in_n; vc=in_c; uv=in_uv; mt=in_m;
  gl_Position = depthOnly==1 ? SMVP*vec4(p,1.) : VP*vec4(p,1.);
  gl_ClipDistance[0]=p.y-clipY;
}
