#version 430
#define NL 14
uniform mat4 VP; uniform vec3 cam; uniform vec3 camF; uniform float time;
uniform vec4 keyP;           // xyz = direction to light (w=0) or position (w=1)
uniform vec3 keyC; uniform float keyR;
uniform vec3 ambS, ambG;     // sky / ground ambient
uniform vec3 rimC;
uniform vec4 fogC;           // rgb, density
uniform vec4 fogP;           // height falloff, base height, start distance, sun scatter
uniform vec3 fogS;           // scatter colour
uniform vec4 Lp[NL]; uniform vec4 Lc[NL]; uniform int nL;   // xyz,radius / rgb,0
uniform sampler2DShadow S0, S1; uniform mat4 SM0, SM1; uniform float shSoft, shStr;
uniform sampler2D noiseT;

vec3 keyDir(vec3 p){ return keyP.w>.5 ? normalize(keyP.xyz-p) : keyP.xyz; }
float keyAtt(vec3 p){ if(keyP.w<.5) return 1.; float d=length(keyP.xyz-p)/keyR; return 1./(1.+d*d*d); }
float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
float pcf(sampler2DShadow S, vec3 c, float r, int n){
  float s=0.; vec2 px=r/vec2(textureSize(S,0)); float a=ign(gl_FragCoord.xy)*6.283;
  for(int i=0;i<n;i++){ float t=sqrt((float(i)+.5)/float(n)), an=a*0.35+float(i)*2.39996; s+=texture(S,vec3(c.xy+vec2(cos(an),sin(an))*t*px,c.z)); }
  return s/float(n);
}
float shadow(vec3 p, vec3 n, int cnt, float soft){
  vec3 L=keyDir(p); float nl=clamp(dot(n,L),0.,1.);
  vec3 q=p+n*(.006+.014*(1.-nl))+L*.004;
  vec4 a=SM0*vec4(q,1.); a.xyz/=a.w;
  if(a.w>0. && all(lessThan(abs(a.xy-.5),vec2(.485))) && a.z<1.) return pcf(S0,a.xyz,soft,cnt);
  q=p+n*.05; a=SM1*vec4(q,1.); a.xyz/=a.w;
  if(a.w>0. && all(lessThan(abs(a.xy-.5),vec2(.49))) && a.z<1.) return pcf(S1,a.xyz-vec3(0,0,.0004),soft*.7,cnt);
  return 1.;
}
vec3 fog(vec3 c, vec3 p){
  vec3 d=p-cam; float l=length(d); d/=max(l,1e-4);
  float h0=max(cam.y-fogP.y,0.), h1=max(p.y-fogP.y,0.);
  float k=fogP.x; float dh=h1-h0;
  float integ = abs(dh)>.01 ? (exp(-k*h0)-exp(-k*h1))/(k*dh) : exp(-k*h0);
  float n=textureLod(noiseT,p.xz*.013+vec2(time*.006,0.),0.).r*.6+textureLod(noiseT,p.xz*.041+vec2(p.y*.05-time*.011,time*.004),0.).g*.4;
  float od=fogC.a*max(l-fogP.z,0.)*integ*(.55+.9*n);
  float f=1.-exp(-od);
  float sc=pow(max(dot(d,normalize(keyP.w>.5?keyP.xyz-cam:keyP.xyz)),0.),6.)*fogP.w;
  return mix(c, fogC.rgb+fogS*sc, f);
}
