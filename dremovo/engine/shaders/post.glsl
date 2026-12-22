in vec2 uv; out vec4 O; uniform sampler2D A,B,C,D; uniform vec2 px; uniform vec4 P,Q; uniform int mode; uniform float time;
uniform vec3 lift,gain,tintS,tintH; uniform float sat,contrast,vig,grain,expo,bloomK,ca,fade; uniform vec3 fadeC;
float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
float coc(float z){ return clamp((z-P.x)/max(z,.05)*P.y,-P.z,P.z); } // P: focus dist, strength px, max px
vec3 tone(vec3 x){ x*=expo; vec3 y=(x*(2.3*x+.05))/(x*(2.0*x+.62)+.12); return mix(1.-exp(-x*1.15),y,.45); }
void main(){
  if(mode==0){ // half-res colour + coc
    vec4 c=vec4(0); float zmin=1e4; for(int i=0;i<4;i++){ vec4 s=texture(A,uv+(vec2(i&1,i>>1)-.5)*px); c+=vec4(min(s.rgb,vec3(12.)),0.); zmin=min(zmin,s.a); }
    O=vec4(c.rgb*.25,coc(zmin)*.5); }
  else if(mode==1){ // bokeh gather (half res), premult by coc-aware weights
    vec4 c0=texture(A,uv); float R=P.z*.5; float a=ign(gl_FragCoord.xy)*6.283; vec3 s=c0.rgb; float w=1.; float near=0.;
    if(R<.6){ O=c0; return; }
    for(int i=0;i<42;i++){ float t=sqrt((float(i)+.5)/42.)*R; float an=a+float(i)*2.39996; vec4 q=texture(A,uv+vec2(cos(an),sin(an))*t*px);
      float cc=abs(q.a); float ww=smoothstep(t-1.,t+.5,cc); if(q.a>c0.a+.5) ww*=smoothstep(t-1.,t+.5,abs(c0.a)); 
      float hl=1.+smoothstep(1.,4.,dot(q.rgb,vec3(.33)))*1.5; s+=q.rgb*ww*hl; w+=ww*hl; if(q.a<-.5) near+=ww; }
    O=vec4(s/w,clamp(near/42.*2.6,0.,1.)); }
  else if(mode==2){ // composite dof
    vec4 c=texture(A,uv); vec4 b=texture(B,uv); float k=smoothstep(.7,2.2,abs(coc(c.a))); k=max(k,b.a); if(P.y<=0.) k=0.; 
    float ao=texture(C,uv).r; O=vec4(mix(c.rgb*ao,b.rgb*mix(ao,1.,.5),k),c.a); }
  else if(mode==3){ // bright pass
    vec3 c=vec3(0); for(int i=0;i<4;i++) c+=min(texture(A,uv+(vec2(i&1,i>>1)-.5)*px*2.).rgb,vec3(20.)); c*=.25; float l=max(c.r,max(c.g,c.b)); O=vec4(c*smoothstep(P.x,P.x*2.2,l)+c*.04,1.); }
  else if(mode==4){ vec3 c=texture(A,uv).rgb*4.; for(int i=0;i<4;i++) c+=texture(A,uv+(vec2(i&1,i>>1)*2.-1.)*px).rgb; O=vec4(c/8.,1.); }
  else if(mode==5){ vec3 c=vec3(0); for(int i=0;i<8;i++){ float a=float(i)*.7854; c+=texture(A,uv+vec2(cos(a),sin(a))*px*1.6).rgb; } O=vec4(c/8.+texture(B,uv).rgb*Q.x,1.); }
  else if(mode==6){ // ssao half-res. P: tan half fov x,y ; radius ; strength
    float z=texture(A,uv).a; if(z>120.){ O=vec4(1); return; } vec2 k=P.xy; vec3 p=vec3((uv*2.-1.)*k*z,z);
    float zx=texture(A,uv+vec2(px.x,0)).a, zy=texture(A,uv+vec2(0,px.y)).a, zx2=texture(A,uv-vec2(px.x,0)).a, zy2=texture(A,uv-vec2(0,px.y)).a;
    vec3 dx= abs(zx-z)<abs(z-zx2)? vec3(((uv+vec2(px.x,0))*2.-1.)*k*zx,zx)-p : p-vec3(((uv-vec2(px.x,0))*2.-1.)*k*zx2,zx2);
    vec3 dy= abs(zy-z)<abs(z-zy2)? vec3(((uv+vec2(0,px.y))*2.-1.)*k*zy,zy)-p : p-vec3(((uv-vec2(0,px.y))*2.-1.)*k*zy2,zy2);
    vec3 n=normalize(cross(dy,dx)); if(n.z>0.) n=-n; float a=ign(gl_FragCoord.xy)*6.283, s=0.; float R=P.z*(1.+z*.05);
    for(int i=0;i<14;i++){ float t=(float(i)+.6)/14.; float an=a+float(i)*2.39996; vec2 o=vec2(cos(an),sin(an))*t*R/(z*k*2.); o=clamp(o,-.12,.12);
      float zz=texture(A,uv+o).a; vec3 q=vec3(((uv+o)*2.-1.)*k*zz,zz)-p; float l=length(q); s+=max(dot(q,n)/(l+.001)-.12,0.)*smoothstep(R*1.6,R*.3,l); }
    O=vec4(clamp(1.-s/14.*P.w,0.,1.)); }
  else if(mode==7){ float z=texture(B,uv).a, s=0.,w=0.; for(int i=-2;i<=2;i++) for(int j=-2;j<=2;j++){ vec2 o=vec2(i,j)*px; float zz=texture(B,uv+o).a; float ww=exp(-abs(zz-z)*8./(1.+z*.1)); s+=texture(A,uv+o).r*ww; w+=ww; } O=vec4(s/w); }
  else if(mode==8){ // grade
    vec2 d=(uv-.5); vec2 o=d*dot(d,d)*ca; vec3 c=vec3(texture(A,uv+o).r,texture(A,uv).g,texture(A,uv-o).b); vec3 b=texture(B,uv).rgb;
    c+=b*bloomK; c=tone(c); c=pow(c,vec3(1./2.05));
    float l=dot(c,vec3(.299,.587,.114)); c=mix(vec3(l),c,sat); c=(c-.5)*contrast+.5; c=c*gain+lift*(1.-c);
    c*=mix(tintS,tintH,smoothstep(.05,.85,l)); 
    float v=1.-vig*smoothstep(.02,1.02,dot(d*vec2(1.,.85),d*vec2(1.,.85))*2.3); c*=v;
    c=mix(c,fadeC,fade); O=vec4(clamp(c,0.,1.),1.); }
  else if(mode==9){ // fxaa + film grain
    vec3 W=vec3(.299,.587,.114); vec3 m=texture(A,uv).rgb; float lm=dot(m,W), a=dot(texture(A,uv+vec2(-1,-1)*px).rgb,W), b=dot(texture(A,uv+vec2(1,-1)*px).rgb,W), c_=dot(texture(A,uv+vec2(-1,1)*px).rgb,W), d_=dot(texture(A,uv+vec2(1,1)*px).rgb,W);
    float lo=min(lm,min(min(a,b),min(c_,d_))), hi=max(lm,max(max(a,b),max(c_,d_))); vec3 c=m;
    if(hi-lo>max(.035,hi*.10)){ vec2 dir=vec2(-((a+b)-(c_+d_)),(a+c_)-(b+d_)); float r=max((a+b+c_+d_)*.03,1./128.); dir=clamp(dir/(min(abs(dir.x),abs(dir.y))+r),-8.,8.)*px;
      vec3 A1=.5*(texture(A,uv+dir*(-1./6.)).rgb+texture(A,uv+dir*(1./6.)).rgb); vec3 B1=A1*.5+.25*(texture(A,uv-dir*.5).rgb+texture(A,uv+dir*.5).rgb); float lb=dot(B1,W); c=(lb<lo||lb>hi)?A1:B1; }
    uvec2 q=uvec2(gl_FragCoord.xy)+uvec2(uint(time*24.)*1973u,uint(time*24.)*9277u); uint h=q.x*1664525u+q.y*22695477u; h^=h>>15; h*=2246822519u; h^=h>>13; h*=3266489917u; h^=h>>16; float g=float(h&65535u)/65535.; h=h*1103515245u+12345u; g+=float((h>>8)&65535u)/65535.-1.;
    c+=g*grain*(1.-.5*dot(c,W)); O=vec4(clamp(c,0.,1.),1.); }
}
