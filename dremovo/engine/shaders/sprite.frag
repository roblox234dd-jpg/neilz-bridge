in vec2 uv; in vec4 c; flat in vec4 m; in vec3 wp; out vec4 O; uniform sampler2DArray T; uniform vec3 ambS; uniform vec3 keyC;
// m.x: 0 soft glow(additive) 1 smoke/fog puff 2 textured lit(alpha) 3 drop
uniform sampler2D noiseT; uniform float time;
void main(){ int k=int(m.x+.5); vec2 p=uv*2.-1.; float r=length(p);
  if(k==0){ float a=max(1.-r,0.); a=a*a*(.35+.65*a*a); O=vec4(c.rgb*a*c.a,0.); }
  else if(k==1){ float n=texture(noiseT,uv*.55+m.yz).r*.65+texture(noiseT,uv*1.3+m.zy*1.7).g*.35; float a=smoothstep(1.,.15,r+(n-.5)*.9)*c.a*smoothstep(.2,.65,n+.25); O=vec4(c.rgb*(ambS*.9+keyC*.45)*a,a); }
  else if(k==2){ vec4 t=texture(T,vec3(uv,m.y)); float a=smoothstep(.3,.6,t.a)*c.a; vec3 al=t.rgb*c.rgb; O=vec4(al*al*(ambS+keyC*m.z)*a,a); }
  else { float a=smoothstep(1.,.6,r)*c.a; O=vec4(c.rgb*a*(ambS+keyC*.3),a*.6); } }
