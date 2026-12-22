in vec3 wp; in vec3 col; in float vo; out vec4 O; uniform float charDim;
void main(){ if(vo<=.001) discard; vec3 a=(ambS+ambG)*.5+keyC*keyAtt(wp)*.5; for(int i=0;i<nL;i++){ float r=length(Lp[i].xyz-wp)/Lp[i].w; a+=Lc[i].rgb*max(1.-r*r*.12,0.)/(1.+r*r*2.6)*.6; }
  O=vec4(fog(col*a*charDim,wp),dot(wp-cam,camF)); }
