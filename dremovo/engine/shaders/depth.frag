in vec3 wp; in vec4 vc; in vec2 uv; flat in vec4 mt; uniform sampler2DArray T;
void main(){ int k=int(mt.y+.5); if(k==1){ if(texture(T,vec3(uv,mt.x)).a<.45) discard; } if(k==2||k==4||mt.w<-.5) discard; }
