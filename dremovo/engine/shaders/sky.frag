in vec2 q; out vec4 O; uniform mat4 iVP; uniform sampler2D skyT; uniform float skyRot, skyGain; uniform vec3 sunD; uniform vec3 sunC; uniform float fogSky;
void main(){ vec4 a=iVP*vec4(q,1,1); vec3 d=normalize(a.xyz/a.w-cam);
  float u=atan(d.x,-d.z)/6.28318+skyRot+time*.0006; float v=clamp(asin(clamp(d.y,-1.,1.))/1.5708,-.2,1.);
  vec3 c=texture(skyT,vec2(u,sqrt(max(v,0.))*.985+.005)).rgb; c=c*c*skyGain;
  float s=max(dot(d,sunD),0.); c+=sunC*(pow(s,900.)*6.+pow(s,40.)*.25+pow(s,6.)*.10);
  float f=exp(-max(d.y,0.)*fogSky); c=mix(c,fogC.rgb+fogS*pow(s,6.)*fogP.w,f*clamp(fogC.a*60.,0.,1.));
  O=vec4(c,900.); }
