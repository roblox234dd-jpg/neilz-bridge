// Anime look for the exported GLB: stepped light, tinted shadows, ink outlines.
import * as THREE from 'three';

const TINT = { Skin: '#e9a894', FaceDecals: '#e9c4b8', Hair: '#8a4350', Cloth: '#8d7296' };
const INK = { Skin: '#8a4a40', Hair: '#4a1a1c', Cloth: '#2c141c' };
const LINE = { Body: .75, HairBase: .8, HairFront: .9, Ponytail: .9, HairBow: .9, Blazer: 1, Shirt: .7, Ribbon: .6, Skirt: .9, Socks: .8, Shoes: .9, Shorts: 0 };

// light comes from the upper left of the picture, in view space, so the shading reads from every side
export const light = { value: new THREE.Vector3(-.45, .62, .64).normalize() };
export const outline = { value: .00145 };

export function toonMaterial(src) {
  const face = src.name === 'FaceDecals', skin = src.name === 'Skin', hair = src.name === 'Hair';
  const m = new THREE.MeshBasicMaterial({ map: src.map, name: src.name, transparent: face, depthWrite: !face, side: THREE.FrontSide });
  if (m.map) { m.map.anisotropy = 8; }
  m.onBeforeCompile = s => {
    s.uniforms.uL = light; s.uniforms.uT = { value: new THREE.Color(TINT[src.name] || '#888') };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vN; varying vec3 vP; attribute vec4 color; varying float vAO;')
      .replace(/#if defined ?\( ?USE_ENVMAP ?\) \|\| defined ?\( ?USE_SKINNING ?\)/, '#if 1')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvN = normalize(transformedNormal); vP = -mvPosition.xyz; vAO = clamp((color.r-.6)/.4, 0., 1.);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vN; varying vec3 vP; varying float vAO; uniform vec3 uL; uniform vec3 uT;')
      .replace('#include <opaque_fragment>', `
        vec3 N = normalize(vN), E = normalize(vP);
        float l = dot(N, uL)*.5+.5, a = smoothstep(${skin ? '.18,.80' : '.12,.92'}, vAO);
        float t = l*mix(${skin || face ? '.62' : '.55'}, 1., a);
        float s1 = smoothstep(${skin || face ? '.40,.455' : '.475,.515'}, t)*${skin ? 'smoothstep(.46,.56,vAO)' : hair ? 'smoothstep(.22,.40,vAO)' : 'smoothstep(.20,.36,vAO)'}, s2 = smoothstep(${skin ? '.18,.25' : '.27,.33'}, t);
        vec3 b = diffuseColor.rgb, sh = b*mix(uT, vec3(1.), ${skin ? '.18' : '.12'}), dp = sh*mix(uT, vec3(1.), .45);
        ${face ? 'vec3 c = mix(mix(b, b*uT, .35), b, s1);' : 'vec3 c = mix(mix(dp, sh, s2), b, s1);'}
        ${face ? '' : `float rim = smoothstep(.70,.80, 1.-max(dot(N,E),0.))*smoothstep(.45,.75,l)*a; c += b*rim*${hair ? '.22' : '.14'};`}
        outgoingLight = c;
        #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => 'toon' + src.name;
  return m;
}

function inkMaterial(name, k) {
  const m = new THREE.MeshBasicMaterial({ color: INK[name] || '#221', side: THREE.BackSide });
  m.onBeforeCompile = s => {
    s.uniforms.uW = outline;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 inkNormal; uniform float uW;')
      .replace('#include <begin_vertex>', `vec3 transformed = position; { vec4 q = modelViewMatrix*vec4(position,1.); transformed += inkNormal*uW*${k.toFixed(2)}*clamp(-q.z*.42, .35, 2.2); }`);
  };
  m.customProgramCacheKey = () => 'ink' + k;
  return m;
}

// average normals over coincident points so the hull stays closed at hard edges
function inkNormals(g) {
  const p = g.attributes.position, n = g.attributes.normal, map = new Map(), key = i => `${Math.round(p.getX(i)*2e4)},${Math.round(p.getY(i)*2e4)},${Math.round(p.getZ(i)*2e4)}`, ks = [];
  for (let i = 0; i < p.count; i++) { const k = ks[i] = key(i), v = map.get(k) || [0, 0, 0]; v[0] += n.getX(i); v[1] += n.getY(i); v[2] += n.getZ(i); map.set(k, v); }
  const o = new Float32Array(p.count*3);
  for (let i = 0; i < p.count; i++) { const v = map.get(ks[i]), l = Math.hypot(...v) || 1; o[i*3] = v[0]/l; o[i*3+1] = v[1]/l; o[i*3+2] = v[2]/l; }
  g.setAttribute('inkNormal', new THREE.BufferAttribute(o, 3));
}

export function stylise(root) {
  const meshes = {}, inks = [];
  root.traverse(o => { if (o.isMesh) meshes[o.name] = o; });
  for (const o of Object.values(meshes)) {
    o.userData.pbr = o.material; o.material = o.userData.toon = toonMaterial(o.material); o.frustumCulled = false;
    if (o.material.name === 'FaceDecals') { o.renderOrder = 2; continue; }
    const k = LINE[o.name] ?? .8; if (!k) continue;
    inkNormals(o.geometry);
    const h = o.isSkinnedMesh ? new THREE.SkinnedMesh(o.geometry, inkMaterial(o.userData.pbr.name, k)) : new THREE.Mesh(o.geometry, inkMaterial(o.userData.pbr.name, k));
    if (o.isSkinnedMesh) h.bind(o.skeleton, o.bindMatrix);
    h.frustumCulled = false; h.name = o.name + '_ink'; o.parent.add(h); o.userData.ink = h; inks.push(h);
  }
  return { meshes, inks };
}
