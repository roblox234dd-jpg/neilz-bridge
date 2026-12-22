#if KIND!=1
layout(early_fragment_tests) in;
#endif
in vec3 wp; in vec3 wn; in vec4 vc; in vec2 uv; flat in vec4 mt;
out vec4 O;
uniform sampler2DArray T; uniform sampler2D reflT; uniform vec2 vp; uniform float wet; uniform float emis; uniform int lowq;
void main(){
  int k=int(mt.y+.5); vec4 tx=texture(T,vec3(uv,mt.x)); vec3 V=normalize(cam-wp); vec3 N=normalize(wn);
  float ld=dot(wp-cam,camF);
#if KIND==1
  { float a=tx.a; float lod=textureQueryLod(T,uv).x; a*=1.+max(lod,0.)*.28;
    float cov=clamp((a-.35)/.35,0.,1.); int n=int(cov*4.+ign(gl_FragCoord.xy)*.99); if(n==0) discard;
    gl_SampleMask[0]= n>=4?15:(n==3?14:(n==2?10:8)); if(!gl_FrontFacing) N=mix(-N,N,.6); }
#else
  if(!gl_FrontFacing) N=-N;
#endif
  vec3 al=tx.rgb*vc.rgb; al=al*al; // gamma 2.0 textures
  if(k==2||k==5){ O=vec4(fog(al*(k==2?mt.z*emis:1.),wp),ld); return; }
  float ao=vc.a; float n1=textureLod(noiseT,wp.xz*.21+wp.y*.13,1.).b;
  float w=0.; vec3 refl=vec3(0);
  float spec=mt.z;
  if(KIND==3){ // muddy road; tx.a = height, puddles where low
    float big=texture(noiseT,wp.xz*.047).r; float h=tx.a*.35+big*.9;
    float lvl=wet; w=smoothstep(lvl+.05,lvl-.02,h); float damp=smoothstep(lvl+.45,lvl,h);
    vec2 g=vec2(dFdx(tx.a),dFdy(tx.a)); vec3 b=vec3((texture(noiseT,uv*2.3).rg-.5)*.9,1.).xzy;
    N=normalize(mix(N+vec3(b.x,0,b.z)*.55,vec3(0,1,0),w));
    al*=mix(1.,.5,damp); 
    float rp=sin(time*2.3+wp.x*9.)*.003+sin(time*3.1+wp.z*13.)*.002;
    float fr=.12+.88*pow(1.-max(dot(V,vec3(0,1,0)),0.),4.);
    vec2 suv=gl_FragCoord.xy/vp; 
    vec3 r1=texture(reflT,suv+vec2(rp,rp*.7)).rgb;
    vec2 j=(texture(noiseT,wp.xz*1.7).rg-.5)*vec2(.018,.11);
    vec3 r2=(texture(reflT,suv+j).rgb+texture(reflT,suv+j*2.1+vec2(0,.02)).rgb+texture(reflT,suv-j*1.6+vec2(0,-.02)).rgb)/3.;
    refl=mix(r2*fr*.42*damp,r1*fr,w); 
    if(lowq==1) refl=ambS*.4*w;
    al=mix(al,al*.25,w); spec=mix(.25*damp,0.,w);
  }
  vec3 L=keyDir(wp); float nl=dot(N,L); float at=keyAtt(wp);
  float sh=1.; if((lowq==0||keyP.w>.5)&&(KIND==1||nl>-.08)) sh=shadow(wp,N,lowq==1?4:12,shSoft*1.6); sh=mix(1.,sh,shStr);
  float d; vec3 amb=mix(ambG,ambS,N.y*.5+.5)*mix(.45,1.,ao)*ao;
  if(KIND==1){ d=clamp(nl*.5+.55,0.,1.); d=mix(d*d,d,.4)*(.5+.5*ao); // foliage wrap + translucency
     float tr=pow(max(dot(-V,L),0.),3.)*.8; d+=tr*ao; amb*=1.15; }
  else d=clamp(nl+(n1-.5)*.12,0.,1.);
  d=mix(d,smoothstep(.0,.55,d),.5);
  vec3 c=al*(amb+keyC*d*sh*at);
  if(KIND==1) c+=al*al*keyC*.35*sh*ao*max(nl,0.);
  for(int i=0;i<nL;i++){ vec3 D=Lp[i].xyz-wp; float r=length(D); if(r>Lp[i].w*2.88) continue; D/=r; float a=r/Lp[i].w; a=max(1.-a*a*.12,0.)/(1.+a*a*2.6);
    float q=KIND==1? clamp(dot(N,D)*.4+.6,0.,1.) : clamp(dot(N,D)*.85+.15,0.,1.); c+=al*Lc[i].rgb*a*q*mix(.6,1.,ao);
    if(spec>0.){ vec3 H=normalize(D+V); c+=Lc[i].rgb*a*pow(max(dot(N,H),0.),40.)*spec; } }
  if(spec>0.){ vec3 H=normalize(L+V); c+=keyC*pow(max(dot(N,H),0.),50.)*spec*sh*at; 
    float f=pow(1.-max(dot(N,V),0.),4.); c+=ambS*f*spec*.8; }
  c+=refl;
  O=vec4(fog(c,wp),ld);
}
