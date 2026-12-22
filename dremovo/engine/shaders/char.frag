#if KIND!=0
layout(early_fragment_tests) in;
#endif
in vec3 wp; in vec3 wn; in vec4 vc; in vec2 uv; flat in vec4 mt;
out vec4 O;
uniform sampler2DArray T; uniform sampler2D faceT; uniform vec3 faceDir; uniform vec3 headUp; uniform float eyeGlow; uniform vec3 headP; uniform float charDim; uniform int lowq; uniform vec3 hairHi;
void main(){
  int k=int(mt.y+.5); vec3 V=normalize(cam-wp); vec3 N=normalize(wn); if(!gl_FrontFacing) N=-N;
  float ld=dot(wp-cam,camF); vec4 tx= mt.x>=0. ? texture(T,vec3(uv,mt.x)) : vec4(1);
  vec3 al=tx.rgb*vc.rgb; 
#if KIND==0
  if(k==12&&tx.a<.4) discard;
#endif

  float eyeMask=0.; vec3 em=vec3(0);
  if(KIND==10){ // face skin with drawn features
    vec4 f=texture(faceT,uv); al=mix(al,f.rgb,f.a); eyeMask=f.a; }
  al=al*al;
  float ao=vc.a; float sp=mt.z;
  if(KIND==11){ // hair: strand streaks + root/tip gradient in vc already
    float st=texture(noiseT,vec2(uv.x*1.3+floor(uv.x)*.37,uv.y*.02)).r; float st2=texture(noiseT,vec2(uv.x*4.1,uv.y*.05+.3)).g;
    al*=.80+.34*st*st2+.12*st; }
  vec3 L=keyDir(wp); float at=keyAtt(wp); float nl=dot(N,L);
  float sh=shadow(wp,N,lowq==1?4:14,shSoft); sh=mix(1.,smoothstep(.25,.75,sh),shStr);
  float h=nl*.5+.5; bool skin=(k==9||KIND==10);
  float th=skin?.44:.50, wd=skin?.045:(KIND==11?.06:.075);
  float lit=smoothstep(th-wd,th+wd,h+(ao-1.)*.22)*sh;
  vec3 tint= skin? vec3(.93,.66,.64) : (KIND==11? vec3(.60,.55,.72) : vec3(.58,.56,.74));
  vec3 amb=mix(ambG,ambS,N.y*.35+.6); float amLum=dot(amb,vec3(.33));
  amb=mix(amb,vec3(amLum),skin?.35:.1);
  vec3 cl=al*(amb+keyC*at), cs=al*tint*(amb*1.12+keyC*at*.10);
  float deep=smoothstep(th-.20,th-.30,h)*(1.-lit); cs*=1.-.16*deep;
  vec3 c=mix(cs,cl,lit);
  if(skin){ float tb=smoothstep(.0,.5,lit)*smoothstep(1.,.5,lit); c+=al*vec3(.30,.06,.03)*tb*dot(keyC*at,vec3(.4)); }
  for(int i=0;i<nL;i++){ vec3 D=Lp[i].xyz-wp; float r=length(D); if(r>Lp[i].w*2.88) continue; D/=r; float a=r/Lp[i].w; a=max(1.-a*a*.12,0.)/(1.+a*a*2.6);
    float q=smoothstep(-.12,.38,dot(N,D)); c+=al*Lc[i].rgb*a*(q*.92+.08);
    if(sp>0.&&KIND!=11){ vec3 H=normalize(D+V); c+=Lc[i].rgb*a*smoothstep(.965,.985,dot(N,H))*sp*.7; } }
  float nv=max(dot(N,V),0.); 
  if(KIND==11){ // angel ring
    vec3 H=normalize(V+headUp*.62+L*.25); float r=dot(N,H); float jag=(texture(noiseT,vec2(uv.x*2.7,.11)).r-.5)*.10;
    float lat=dot(normalize(wp-headP),headUp); float ring=smoothstep(.10,.0,abs(lat-.50+jag*.9-.10*dot(N,V)))*smoothstep(.45,.85,dot(N,V)+jag*2.)*smoothstep(.36,.62,texture(noiseT,vec2(uv.x*2.1,.61)).g+.12)*(.30+.70*lit); c+=(hairHi*hairHi)*ring*(amLum+dot(keyC*at,vec3(.33)))*.42*smoothstep(1.,.75,uv.y);
  } else if(sp>0.){ vec3 H=normalize(L+V); float s=smoothstep(.93,.96,dot(N,H)); c+=keyC*at*s*sp*sh; 
    vec3 R=reflect(-V,N); c+=ambS*smoothstep(.55,.95,R.y)*sp*.35; }
  float fr=1.-nv; float rim=smoothstep(.62,.80,fr)*(.35+.65*max(dot(N,normalize(vec3(0,.55,0)-camF*-.35+L*.4)),0.));
  c+=rimC*rim*(skin?.55:.8)*(al*.65+.12)*mix(.5,1.,ao);
  if(KIND==10) c=mix(c,max(c,al*(eyeGlow+amLum*.55)),eyeMask*.8);
  if(k==14) { c=al*mt.z; }
  c*=charDim;
  O=vec4(fog(c,wp),ld);
}
