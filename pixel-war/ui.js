{
const $ = id => document.getElementById(id), { U, ALAND, W, H, N, SEA, NC, Q, ZOM, own, legal, rad, ter } = Sim, F = Sim.fmt, B = Sim.fmtB;
const cv = $('map'), g = cv.getContext('2d'), clamp = (v, a, b) => v < a ? a : v > b ? b : v, calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
// Память телефона беречь: издалека карта — одна уменьшенная картинка, вблизи — только тайлы, видимые на экране.
// iOS может стереть любой canvas, поэтому картинки постоянно понемногу обновляются из px
const TS = 256, TX = Math.ceil(W / TS), TY = Math.ceil(H / TS), img = new ImageData(W, H), px = new Uint32Array(img.data.buffer), OW = W >> 1, OH = H >> 1, oimg = new ImageData(OW, OH), opx = new Uint32Array(oimg.data.buffer), ov = document.createElement('canvas'), og = (ov.width = OW, ov.height = OH, ov.getContext('2d')), tiles = [], pool = [];
for (let y = 0; y < TY; y++) for (let x = 0; x < TX; x++) tiles.push({ c: null, x: x * TS, y: y * TS, w: Math.min(TS, W - x * TS), h: Math.min(TS, H - y * TS), d: true, od: true, u: 0 });
function tileCanvas(t, now) { // взять canvas из пула, при нехватке отобрать у давно не видимого тайла
  t.u = now; if (t.c) return; let c; if (pool.length >= 24) { const o = pool.reduce((a, b) => a.u < b.u ? a : b); if (o.u !== now) { c = o.c; o.c = null; pool.splice(pool.indexOf(o), 1); } } if (!c) { c = document.createElement('canvas'); c.width = c.height = TS; } t.c = c; t.d = true; pool.push(t);
}
function putTile(t) { t.d = false; t.c.getContext('2d').putImageData(img, -t.x, -t.y, t.x, t.y, t.w, t.h); }
function putOver(t) { // четыре клетки карты сливаются в одну
  t.od = false; const x0 = t.x >> 1, y0 = t.y >> 1, x1 = Math.min(OW, x0 + TS / 2), y1 = Math.min(OH, y0 + TS / 2); for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = y * 2 * W + x * 2, a = px[i], b = px[i + 1], c = px[i + W], d = px[i + W + 1]; opx[y * OW + x] = a === b && c === d && a === c ? a : ((a >>> 2 & 0x3f3f3f3f) + (b >>> 2 & 0x3f3f3f3f) + (c >>> 2 & 0x3f3f3f3f) + (d >>> 2 & 0x3f3f3f3f)) | 0xff000000; } og.putImageData(oimg, 0, 0, x0, y0, x1 - x0, y1 - y0);
}
let healT = 0, healK = 0;
function heal(now) { if (now - healT < 60) return; healT = now; const t = tiles[healK++ % tiles.length]; t.od = true; if (pool.length) pool[healK % pool.length].d = true; if (healK % 300 === 0) { sprC.clear(); lab.clear(); } }
function healAll() { for (const t of tiles) t.d = t.od = true; sprC.clear(); lab.clear(); sig = ''; }
let scen = '', cardT = 0, S, C, me = -1, sel = -1, tab = 'info', speed = 1, playing = false, mode = 'flag', aim = null, goal = '', acc = 0, last = 0, vw = 0, vh = 0, dpr = 1, sound = true, salvo = 1, brush = -1, lastSpeed = 1;
const cam = { x: W * .53, y: H * .33, z: 1, tx: null };

// ---------- флаги ----------
const mips = []; let main = []; // mips[уровень][страна] = {w,h,p}
async function loadFlags() {
  const im0 = new Image(); im0.src = DATA.flags; await im0.decode(); const { FW, FH, COLS } = DATA, im = document.createElement('canvas'); im.width = im0.width; im.height = im0.height; const zg = im.getContext('2d'); zg.drawImage(im0, 0, 0);
  { const x = ZOM % COLS * FW, y = (ZOM / COLS | 0) * FH, k = FW / 24; zg.fillStyle = '#4c7a2a'; zg.fillRect(x, y, FW, FH); ['.######.', '########', '#..##..#', '#..##..#', '###..###', '.######.', '.#.##.#.'].forEach((l, j) => [...l].forEach((c, i) => { if (c === '#') { zg.fillStyle = '#e8f0c8'; zg.fillRect(x + (8 + i) * k, y + (5 + j) * k, k, k); } })); }
  flagURL = URL.createObjectURL(await new Promise(r => im.toBlob(r)));
  for (const k of [1, 2, 4, 8]) { const w = FW / k, h = FH / k, c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d', { willReadFrequently: true }), out = []; for (let i = 0; i < NC; i++) { x.drawImage(im, i % COLS * FW, (i / COLS | 0) * FH, FW, FH, 0, 0, w, h); out.push(new Uint32Array(x.getImageData(0, 0, w, h).data.buffer.slice(0))); } mips.push({ w, h, f: out }); }
  main = mips[2].f.map(p => { const m = {}; for (const c of p) { const r = c & 255, G = c >> 8 & 255, b = c >> 16 & 255, k = (r >> 5) << 6 | (G >> 5) << 3 | b >> 5, s = Math.max(r, G, b) - Math.min(r, G, b); (m[k] ||= [0, r, G, b])[0] += s < 40 ? .25 : 1; } return Object.values(m).sort((a, b) => b[0] - a[0])[0].slice(1); });
}
const rgb = i => `rgb(${main[i]})`;
const flag = (i, k = '') => { const w = k === 'l' ? 80 : k === 's' ? 20 : 32, h = w * .75; return `<i class="flag ${k}" style="background-image:url(${flagURL});background-size:${w * DATA.COLS}px auto;background-position:-${i % DATA.COLS * w}px -${(i / DATA.COLS | 0) * h}px"></i>`; };
let flagURL = ''; // blob, чтобы не дублировать data: в разметке

// ---------- рамки флагов ----------
const frame = new Uint16Array(N), stk = new Int32Array(ALAND.length); let frames = [], labels = [];
function buildFrames(ids) { // ids — пересобрать только эти страны
  const only = ids && frames.length < 50000 ? new Uint8Array(256) : null; if (only) { for (const i of ids) only[i] = 1; for (const i of ALAND) if (only[legal[i]]) frame[i] = 0; } else frame.fill(0);
  const comps = [null], by = {};
  for (const s of ALAND) {
    const o = legal[s]; if (only ? !only[o] || frame[s] : frame[s]) continue; const id = comps.length; let sp = 0, n = 0, x0 = W, x1 = 0, y0 = H, y1 = 0, sx = 0, sy = 0; stk[sp++] = s; frame[s] = id;
    while (sp) { const i = stk[--sp], x = i % W, y = i / W | 0; n++; sx += x; sy += y; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if (x > 0 && legal[i - 1] === o && !frame[i - 1]) { frame[i - 1] = id; stk[sp++] = i - 1; } if (x < W - 1 && legal[i + 1] === o && !frame[i + 1]) { frame[i + 1] = id; stk[sp++] = i + 1; } if (y > 0 && legal[i - W] === o && !frame[i - W]) { frame[i - W] = id; stk[sp++] = i - W; } if (y < H - 1 && legal[i + W] === o && !frame[i + W]) { frame[i + W] = id; stk[sp++] = i + W; } }
    const c = { o, n, x0, x1, y0, y1, cx: sx / n, cy: sy / n }; comps.push(c); (by[o] ||= []).push(c);
  }
  if (only) labels = labels.filter(l => !only[l.o]); else { frames = []; labels = []; } const f0 = frames.length;
  for (const o in by) {
    const L = by[o].sort((a, b) => b.n - a.n), out = [];
    for (const c of L) { let f = out.find(f => { const g = clamp((f.x1 - f.x0) * .15, 9 * U, 18 * U); return c.x0 - f.x1 < g && f.x0 - c.x1 < g && c.y0 - f.y1 < g && f.y0 - c.y1 < g; }); if (!f) { f = { x0: c.x0, x1: c.x1, y0: c.y0, y1: c.y1, n: 0 }; out.push(f); frames.push(f); } f.x0 = Math.min(f.x0, c.x0); f.x1 = Math.max(f.x1, c.x1); f.y0 = Math.min(f.y0, c.y0); f.y1 = Math.max(f.y1, c.y1); f.n += c.n; c.f = f; }
    const m = L[0]; labels.push({ o: +o, x: m.cx + .5, y: m.cy + .5, w: m.x1 - m.x0 + 1, h: m.y1 - m.y0 + 1, n: m.n });
  }
  frames.forEach((f, i) => { if (i < f0) return; f.i = i; f.w = f.x1 - f.x0 + 1; f.h = f.y1 - f.y0 + 1; f.m = f.w > 125 ? 0 : f.w > 60 ? 1 : f.w > 28 ? 2 : 3; });
  for (const i of ALAND) if (!only || only[legal[i]]) frame[i] = comps[frame[i]].f.i;
  labels.sort((a, b) => b.n - a.n); calcOcc();
}
// На занятой земле всегда целый флаг захватчика: он растягивается по мере продвижения
let occ = new Map(), occT = 0;
function calcOcc(redraw) {
  const n = new Map(); for (let q = 0; q < ALAND.length; q++) { const i = ALAND[q], o = own[i], l = legal[i]; if (o === l) continue; const k = o * Q + l, x = i % W, y = i / W | 0; let b = n.get(k); if (!b) n.set(k, b = { x0: x, x1: x, y0: y, y1: y }); if (x < b.x0) b.x0 = x; if (x > b.x1) b.x1 = x; if (y < b.y0) b.y0 = y; if (y > b.y1) b.y1 = y; }
  const ch = new Set(); for (const [k, b] of n) { b.w = b.x1 - b.x0 + 1; b.h = b.y1 - b.y0 + 1; b.m = b.w > 125 ? 0 : b.w > 60 ? 1 : b.w > 28 ? 2 : 3; const p = occ.get(k); if (!p || p.x0 !== b.x0 || p.y0 !== b.y0 || p.w !== b.w || p.h !== b.h) ch.add(k); }
  occ = n; if (redraw && ch.size && mode === 'flag') for (let q = 0; q < ALAND.length; q++) { const i = ALAND[q]; if (own[i] !== legal[i] && ch.has(own[i] * Q + legal[i])) { px[i] = color(i); mark(i); } }
}
// ---------- покраска ----------
const depth = new Uint8Array(N);
function buildSea() { depth.fill(255); let q = []; for (let i = 0; i < N; i++) if (Sim.orig[i] !== SEA) depth[i] = 0; else if (Sim.orig[i - 1] < SEA && i % W || Sim.orig[i + 1] < SEA || Sim.orig[i - W] < SEA || Sim.orig[i + W] < SEA) { depth[i] = 1; q.push(i); } for (let d = 2; d < 34 * U && q.length; d++) { const n = []; for (const i of q) for (const k of [-1, 1, -W, W]) if (depth[i + k] === 255) { depth[i + k] = d; n.push(i + k); } q = n; } }
const pack = (r, G, b) => 255 << 24 | b << 16 | G << 8 | r, SEAC = [[74, 151, 176], [49, 121, 151], [38, 103, 134], [31, 90, 120], [27, 80, 109]];
let modeC = [];
function calcMode() {
  if (mode === 'flag') return; const ref = sel >= 0 && me < 0 ? sel : me >= 0 ? me : sel, mx = Math.max(...C.map(c => c.pw));
  const ramp = (t, a, b) => a.map((v, i) => v + (b[i] - v) * clamp(t, 0, 1));
  modeC = C.map(c => mode === 'pol' ? main[c.id] : mode === 'rel' ? ref < 0 ? [150, 150, 140] : c.id === ref ? [40, 80, 200] : Sim.eq[ref * Q + c.id] ? [120, 0, 10] : Sim.getRel(ref, c.id) > 0 ? ramp(Sim.getRel(ref, c.id) / 80, [205, 200, 180], [30, 130, 70]) : ramp(-Sim.getRel(ref, c.id) / 80, [205, 200, 180], [205, 40, 40]) : mode === 'mil' ? ramp(Math.sqrt(c.pw / mx), [226, 219, 200], [120, 16, 24]) : mode === 'eco' ? ramp(Math.log10(c.gdp / c.pop + .3) / 2.1 + .22, [226, 219, 200], [20, 96, 60]) : [0, 0, 0]);
}
function color(i) {
  const o = own[i], x = i % W, y = i / W | 0;
  if (o === SEA) { const d = depth[i] < 2 ? 1 : depth[i] / U, k = d < 2 && depth[i] < 2 ? 0 : d + ((x ^ y) & 1) * 2 + (x + y & 2) < 7 ? 1 : d + ((x ^ y) & 1) * 4 < 16 ? 2 : d + ((x ^ y) & 1) * 5 < 30 ? 3 : 4; return pack(...SEAC[k]); }
  if (o === ZOM && mode === 'flag') { const q = (x * 7 ^ y * 13 ^ (x >> 2) * 5 ^ (y >> 2) * 11) & 15; let v = q < 2 ? [150, 200, 60] : q < 4 ? [96, 40, 88] : q < 9 ? [58, 92, 34] : [70, 112, 40]; const e = own[i + 1] !== o || own[i - 1] !== o || own[i + W] !== o || own[i - W] !== o; if (e) v = [190, 235, 70]; return pack(...v); }
  const l = legal[i], oc = l !== o; let r, G, b;
  if (mode === 'flag') { const f = oc && occ.get(o * Q + l) || frames[frame[i]], m = mips[f.m], c = m.f[o][clamp((y - f.y0 + .5) / f.h * m.h | 0, 0, m.h - 1) * m.w + clamp((x - f.x0 + .5) / f.w * m.w | 0, 0, m.w - 1)]; r = c & 255; G = c >> 8 & 255; b = c >> 16 & 255; } else[r, G, b] = modeC[o];
  let k = 1; const t = ter[i] & 7; if (t && t < 4) k = 1 - t * .035 - ((x * 7 + y * 13) % 5 === 0 ? .06 * t : 0) + ((x * 5 + y * 3) % 7 === 0 ? .05 * t : 0);
  if (ter[i] & 8) { r = r * .72 + 14; G = G * .72 + 34; b = b * .72 + 50; }
  const a = own[i + 1], c = own[i + W], d = own[i - 1], e = own[i - W];
  if (a !== o && a !== SEA || c !== o && c !== SEA) k *= .38; else if (a === SEA || c === SEA || d === SEA || e === SEA) k *= .74; else if (d !== o || e !== o) k *= .74;
  if (oc) k *= (x + y) % 8 < 2 ? .8 : .94;
  if (rad[i]) { const q = rad[i] / 255 * .85; r = r * (1 - q) + (60 + (x * y % 3) * 20) * q; G = G * (1 - q) + (74 + (x * 3 + y) % 4 * 16) * q; b = b * (1 - q) + 40 * q; }
  return pack(clamp(r * k, 0, 255) | 0, clamp(G * k, 0, 255) | 0, clamp(b * k, 0, 255) | 0);
}
const mark = i => { const t = tiles[((i / W | 0) / TS | 0) * TX + (i % W / TS | 0)]; t.d = t.od = true; };
const repaint = i => { for (const k of [0, -1, 1, -W, W]) { const j = i + k; if (j >= 0 && j < N) { px[j] = color(j); mark(j); } } };
function paintAll(sea) { calcMode(); if (sea) for (let i = 0; i < N; i++) px[i] = color(i); else for (const i of ALAND) px[i] = color(i); for (const t of tiles) t.d = t.od = true; } // море не меняется, красим его один раз

// ---------- спрайты ----------
const PAL = { '#': '#17191b', o: null, w: '#fff', g: '#8b8f86', d: '#4a4e48', y: '#ffd34d', r: '#c9202a', s: '#e8b98f', b: '#5fb3d4' };
const SPR = { // o — цвет страны
  inf: ['..###....', '.#ooo#...', '.#sss#...', '.#ooo####', '#ooooddd#', '#oooo#...', '.#d#d#...', '.##.##...'],
  tank: ['...#####....', '..#ooooo####', '..#ooooodddd', '.##########.', '#oooooooooo#', '#dgdgdgdgdd#', '.##########.'],
  art: ['.......##.', '.....##d#.', '...##dd#..', '.##ood#...', '#oooo#....', '#dg#gd#...', '.#..#.....'],
  plane: ['....#.....', '...#o#....', '...#o#....', '.##ooo##..', '#ooooooo#.', '.##ooo##..', '...#o#....', '..#ooo#...', '...###....'],
  ship: ['.....#......', '....#g##....', '...#ggo#....', '##########.#', '#ooooooooo#.', '.#wwwwwww#..', '..#######...'],
  cargo: ['#.....##....', '#o#..#w#....', '#oo##ww####.', '#wwwwwwwwbb#', '.###ooo####.', '....#oo#....', '.....##.....'],
  para: ['#.....##....', '#o#..#d#....', '#oo##dd####.', '#ddddddddbb#', '.###ooo####.', '....#oo#....', '.....##.....'],
  drone: ['..#.....', '..##....', '#oooo###', '..##....', '..#.....'], miss: ['##......', '#wwwwwr#', '##......'], nuke: ['##.......', '#y######.', '#ywwwwrr#', '#y######.', '##.......'], ref: ['.#..#.', '#s##s#', '#o##b#', '#o##b#', '.#..#.'],
  meteor: ['..###..', '.#ddg#.', '#dddgg#', '#drddd#', '#ddddr#', '.#ddd#.', '..###..'], skull: ['.#######.', '#wwwwwww#', '#w##w##w#', '#w##w##w#', '#wwwwwww#', '.#w#w#w#.', '..#####..'],
  rad: ['...yyy...', '..#yyy#..', '.###y###.', '####.####', 'yy#.#.#yy', 'yyy...yyy', 'yy##.##yy', '.#######.', '..#####..'],
  aimf: ['....#....', '..#####..', '.#..#..#.', '.#..r..#.', '####r####', '.#..r..#.', '.#..#..#.', '..#####..', '....#....'], brush: ['.......##', '......#d#', '.....#d#.', '....#d#..', '..###g#..', '.#rrg#...', '.#rr#....', '#rr#.....', '##.......'], maps: ['###.###.#', '#g###b###', '#ggr#bb##', '#grr#bgg#', '#gg##bgg#', '#g###b###', '###.###.#']
};
const sprC = new Map(); function sprite(n, o = -1) { const k = n + o; let c = sprC.get(k); if (!c) { const s = SPR[n]; c = document.createElement('canvas'); c.width = s[0].length; c.height = s.length; const x = c.getContext('2d'); s.forEach((l, y) => [...l].forEach((q, i) => { if (q === '.') return; x.fillStyle = q === 'o' ? (o >= 0 ? rgb(o) : '#7a8450') : PAL[q]; x.fillRect(i, y, 1, 1); })); sprC.set(k, c); } return c; }

// ---------- эффекты ----------
let fx = [], hot = [], units = new Map(), shake = 0; const boom = (cell, r, t) => { if (fx.length < 130) fx.push({ x: cell % W + .5, y: (cell / W | 0) + .5, r, t0: performance.now(), k: t || 'boom', s: Math.random() * 9 }); };
let ac; function noise(d, f, v) { if (!sound || !playing) return; try { ac ||= new AudioContext(); const n = ac.sampleRate * d | 0, b = ac.createBuffer(1, n, ac.sampleRate), a = b.getChannelData(0); let q = 0; for (let i = 0; i < n; i++) { if (i % 9 === 0) q = Math.random() * 2 - 1; a[i] = q * (1 - i / n) ** 2; } const s = ac.createBufferSource(), l = ac.createBiquadFilter(), G = ac.createGain(); l.frequency.value = f; G.gain.value = v; s.buffer = b; s.connect(l).connect(G).connect(ac.destination); s.start(); } catch { } }
let lastSnd = 0; const seen = c => { const p = toS(c % W, c / W | 0); return p[0] > 0 && p[1] > 0 && p[0] < vw && p[1] < vh; };
function events() {
  let full = false, nw = false, part = null; const now = performance.now();
  for (const e of Sim.drain()) {
    if (e.k === 'flip') { repaint(e.i); if (hot.length < 700) hot.push([e.i, now]); }
    else if (e.k === 'full') full = true; else if (e.k === 'quake') { shake = calm ? 0 : now + 1300; noise(1.6, 120, .4); } else if (e.k === 'part') part = (part || []).concat(e.ids); else if (e.k === 'news') { nw = true; if ((e.n.kind === 'nuke' || e.n.kind === 'zombie' && /[А-Я]{5}/.test(e.n.text)) && playing) toast(e.n.text); if (playing && me >= 0 && e.n.who.includes(me) && (e.n.kind === 'war' || e.n.kind === 'peace')) toast(e.n.text); }
    else if (e.k === 'boom') { boom(e.cell, e.r); if (seen(e.cell) && now - lastSnd > 90) { lastSnd = now; noise(.35, 420, .1); } }
    else if (e.k === 'strike') { for (let k = 0; k < Math.min(5, e.hits); k++) { const a = Math.random() * 6.3, r = Math.random() * 2.2, c = e.cell + (Math.cos(a) * r | 0) + (Math.sin(a) * r | 0) * W; setTimeout(() => boom(c, e.kind === 'miss' ? 1.5 : .9), k * 90); } if (e.hits < e.n) boom(e.cell - W * 4 + (Math.random() * 5 | 0), .7, 'air'); if (seen(e.cell) && now - lastSnd > 90) { lastSnd = now; noise(.3, e.kind === 'miss' ? 600 : 900, .06); } }
    else if (e.k === 'nuke') { boom(e.cell, 9, 'nuke'); shake = calm ? 0 : now + 1100; noise(2.6, 170, .5); } else if (e.k === 'aid') boom(e.cell, 1.4, 'aid');
  }
  if (full) { buildFrames(); paintAll(); units.clear(); }
  else if (part) { buildFrames(part); const m = new Uint8Array(256); for (const i of part) m[i] = 1; for (const i of ALAND) if (m[own[i]] || m[legal[i]]) { px[i] = color(i); mark(i); } } if (S.wars.length && now - occT > 600) { occT = now; calcOcc(true); } if (nw) newsD = true;
}
function moveUnits() { // бойцы держатся линии фронта
  const L = new Map(); for (let q = 0; q < Sim.frontN; q++) { const i = Sim.frontCell(q), o = own[i], e = Sim.frontAtk(q); if (!Sim.eq[o * Q + e]) continue; const k = o * Q + e; let a = L.get(k); if (!a) L.set(k, a = []); a.push(i); }
  for (const k of units.keys()) if (!L.has(k)) units.delete(k);
  for (const [k, a] of L) { const o = k >> 8, e = k & 255; let u = units.get(k); if (!u) units.set(k, u = []); const n = clamp(Math.round(a.length / 6 / U), 1, 18); while (u.length > n) u.pop(); while (u.length < n) { const i = a[Math.random() * a.length | 0], c = C[o], r = Math.random(); u.push({ o, e, i, x: i % W, y: i / W | 0, t: r < .28 && c.tanks > 20 ? 'tank' : r < .45 && c.arty > 20 ? 'art' : 'inf', f: Math.random() * 9 }); }
    for (const s of u) if (own[s.i] !== o || Math.random() < .06) { let b = 1e9; for (let t = 0; t < 7; t++) { const i = a[Math.random() * a.length | 0], d = Math.hypot(i % W - s.x, (i / W | 0) - s.y); if (d < b) { b = d; s.i = i; } } } }
}

// ---------- камера ----------
const toS = (x, y) => [(x - cam.x) * cam.z + vw / 2, (y - cam.y) * cam.z + vh / 2], toW = (x, y) => [(x - vw / 2) / cam.z + cam.x, (y - vh / 2) / cam.z + cam.y];
const minZ = () => Math.min(vw / W, vh / H);
function fix() { cam.z = clamp(cam.z, minZ(), 26); const hw = vw / 2 / cam.z, hh = vh / 2 / cam.z; // в центр экрана можно вывести любую точку карты, даже самый край
  const free = cam.z > minZ() * 1.02, mx = Math.min(hw, W / 2), my = Math.min(hh, H / 2); cam.x = free ? clamp(cam.x, 0, W) : clamp(cam.x, mx, W - mx); cam.y = free ? clamp(cam.y, 0, H) : clamp(cam.y, my, H - my); }
function goTo(cell, z) { if (cell < 0) return; cam.tx = cell % W; cam.ty = cell / W | 0; cam.tz = Math.max(cam.z, (z || 4) / U); if (calm) { cam.x = cam.tx; cam.y = cam.ty; cam.z = cam.tz; cam.tx = null; fix(); } }
function zoom(f, x, y) { const [a, b] = toW(x, y); cam.z = clamp(cam.z * f, minZ(), 26); cam.x = a - (x - vw / 2) / cam.z; cam.y = b - (y - vh / 2) / cam.z; cam.tx = null; fix(); }
function resize() { dpr = Math.min(2, devicePixelRatio || 1); vw = innerWidth; vh = innerHeight; cv.width = vw * dpr; cv.height = vh * dpr; fix(); }

// ---------- кадр ----------
const px2 = document.createElement('canvas'); px2.width = px2.height = 72; const p2 = px2.getContext('2d');
function mushroom(t, s) { // t 0..1
  p2.clearRect(0, 0, 72, 72); const disc = (x, y, r, c) => { p2.fillStyle = c; for (let k = -Math.ceil(r); k <= r; k++) { const w = Math.sqrt(Math.max(0, r * r - k * k)) | 0; if (w) p2.fillRect((x | 0) - w, (y | 0) + k, w * 2, 1); } };
  const gr = Math.min(1, t * 2.6), h = 30 * gr, c = t < .18 ? ['#fff', '#fff3b0', '#ffd34d'] : t < .5 ? ['#ffb13b', '#e2571f', '#8c2a17'] : ['#8b7a6d', '#665a52', '#463f3b'];
  for (const [q, d] of [[2, 0], [1, 2]]) for (let k = -4; k <= 4; k++) disc(36 + k * 6.5 * gr, 66 + Math.abs(k) * .5, (5.5 - Math.abs(k) * .7 - d) * gr, c[q]); // пылевая волна по земле
  for (let k = 0; k < h; k++) { const w = 3 + (k / h < .3 ? (.3 - k / h) * 16 : k / h > .8 ? (k / h - .8) * 14 : 0); p2.fillStyle = c[2]; p2.fillRect(36 - w - 1 | 0, 64 - k | 0, w * 2 + 2 | 0, 1); p2.fillStyle = c[1]; p2.fillRect(36 - w + 2 | 0, 64 - k | 0, w | 0, 1); }
  const y = 62 - h; for (const [a, b, r, q] of [[-20, 3, 7, 2], [20, 3, 7, 2], [-12, 0, 10, 2], [12, 0, 10, 2], [0, -3, 13, 2], [-17, 1, 5, 1], [15, 0, 5, 1], [-8, -3, 8, 1], [7, -3, 8, 1], [0, -6, 9, 1], [-9, -6, 4, 0], [1, -10, 5, 0]]) disc(36 + a * gr, y + b * gr + Math.sin(s + a + t * 9) * .8, r * gr, c[q]);
}
const lab = new Map(); // надписи рисуются один раз и дальше копируются картинкой
function label(s, f, c) {
  const k = s + f + c + dpr; let im = lab.get(k); if (im) return im; if (lab.size > 220) lab.clear(); im = document.createElement('canvas'); let x = im.getContext('2d'); const F0 = `700 ${f * dpr}px Handjet,'PT Sans',sans-serif`, o = Math.max(3, f * .24) * dpr; x.font = F0; im.width = Math.ceil(x.measureText(s).width + o * 2); im.height = Math.ceil(f * dpr * 1.25 + o); x = im.getContext('2d'); x.font = F0; x.textAlign = 'center'; x.textBaseline = 'middle'; x.lineJoin = 'round'; x.lineWidth = o; x.strokeStyle = '#17191b'; x.strokeText(s, im.width / 2, im.height / 2); x.fillStyle = c; x.fillText(s, im.width / 2, im.height / 2); lab.set(k, im); return im;
}
document.fonts?.addEventListener?.('loadingdone', () => lab.clear());
let sig = '';
function draw(now, dt) {
  const q = cam.x + '|' + cam.y + '|' + cam.z + '|' + vw + '|' + vh + '|' + sel; if (playing && !speed && cam.tx === null && !fx.length && !hot.length && q === sig && now - (draw.t || 0) < 120) return; sig = q; draw.t = now; // на паузе не жжём батарею
  if (cam.tx !== null) { const k = 1 - Math.pow(.004, dt); cam.x += (cam.tx - cam.x) * k; cam.y += (cam.ty - cam.y) * k; cam.z += (cam.tz - cam.z) * k; if (Math.abs(cam.tx - cam.x) < .3 && Math.abs(cam.tz - cam.z) < .05) cam.tx = null; fix(); }
  const z = cam.z, zu = z * U; let sx = 0, sy = 0; if (now < shake) { sx = (Math.random() - .5) * 12; sy = (Math.random() - .5) * 12; }
  g.setTransform(dpr, 0, 0, dpr, 0, 0); g.fillStyle = 'rgb(27,80,109)'; g.fillRect(0, 0, vw, vh); g.translate(sx, sy); g.imageSmoothingEnabled = z * dpr < .5; const [ox, oy] = toS(0, 0), sn = v => Math.round(v * dpr) / dpr, half = z * dpr < 1; // издалека рисуем уменьшенную копию
  heal(now);
  if (half) { for (const t of tiles) if (t.od) putOver(t); g.drawImage(ov, sn(ox), sn(oy), sn(ox + W * z) - sn(ox), sn(oy + H * z) - sn(oy)); }
  else for (const t of tiles) { const x0 = sn(ox + t.x * z), y0 = sn(oy + t.y * z), x1 = sn(ox + (t.x + t.w) * z), y1 = sn(oy + (t.y + t.h) * z); if (x1 < -20 || y1 < -20 || x0 > vw + 20 || y0 > vh + 20) continue; tileCanvas(t, now); if (t.d) putTile(t); g.drawImage(t.c, 0, 0, t.w, t.h, x0, y0, x1 - x0, y1 - y0); }
  const vt = S.t + acc * .25, on = (x, y, m = 30) => x > -m && y > -m && x < vw + m && y < vh + m;
  // раскалённая линия фронта
  if (zu > .8) for (let q = 0; q < Sim.frontN; q++) { const i = Sim.frontCell(q); if ((q * 7 + (now / 130 | 0)) % 5 > 1) continue; const x = ox + (i % W) * z, y = oy + (i / W | 0) * z; if (on(x, y)) { g.fillStyle = (q + (now / 200 | 0)) % 3 ? '#ff7a1a' : '#fff2a8'; const s = Math.max(1, z * .45); g.fillRect(x + z * .28, y + z * .28, s, s); } }
  let j = 0; for (const h of hot) { const a = (now - h[1]) / 1100; if (a >= 1) continue; hot[j++] = h; const [x, y] = toS(h[0] % W, h[0] / W | 0); if (!on(x, y)) continue; g.globalAlpha = (1 - a) * .9; g.fillStyle = a < .25 ? '#fff' : a < .55 ? '#ffc03a' : '#d6361e'; g.fillRect(x, y, Math.ceil(z), Math.ceil(z)); } hot.length = j; g.globalAlpha = 1;
  // выделение
  if (sel >= 0 && playing) { const l = labels.find(l => l.o === sel); if (l) { const [x, y] = toS(l.x - l.w / 2, l.y - l.h / 2), w = l.w * z, h = l.h * z, k = 5 + Math.sin(now / 250) * 2, q = 10; g.fillStyle = '#fff'; for (const [a, b, c, d] of [[x - k, y - k, 1, 1], [x + w + k, y - k, -1, 1], [x - k, y + h + k, 1, -1], [x + w + k, y + h + k, -1, -1]]) { g.fillRect(a, b, q * c, 3 * d); g.fillRect(a, b, 3 * c, q * d); } } }
  // города
  if (zu > 1.7) for (const c of S.cities) { if (!(zu > 4.5 || c.cap)) continue; const [x, y] = toS(c.cell % W + .5, (c.cell / W | 0) + .5); if (!on(x, y)) continue; const s = Math.round(clamp(zu * .55, 3, 9) * (c.cap ? 1.25 : .9)); g.fillStyle = '#17191b'; g.fillRect(x - s / 2 - 1.5 | 0, y - s / 2 - 1.5 | 0, s + 3, s + 3); g.fillStyle = c.hp < .35 ? '#c9202a' : c.hp < .75 ? '#ffb13b' : c.cap ? '#ffe58a' : '#fff'; g.fillRect(x - s / 2 | 0, y - s / 2 | 0, s, s); if (c.hp < .7) { g.fillStyle = `rgba(40,38,36,.55)`; for (let k = 0; k < 4; k++) { const f = (now / 1600 + k / 4 + x * .01) % 1; g.fillRect(x + Math.sin(f * 5 + k) * 3 + f * 6, y - f * 22, 3 + f * 5, 3 + f * 5); } } }
  // имена
  const text = (s, x, y, f, c = '#fff') => { const im = label(s, f, c); g.drawImage(im, Math.round((x - im.width / dpr / 2) * dpr) / dpr, Math.round((y - im.height / dpr / 2) * dpr) / dpr, im.width / dpr, im.height / dpr); };
  const boxes = []; for (const l of labels) { const n = C[l.o].name, f = Math.min(38, l.w * z / n.length * 2.1, l.h * z * .5); if (f < 11 && !(zu > 7 && l.n * z * z > 200)) continue; const fs = Math.max(15, f / 2 << 1), [x, y] = toS(l.x, l.y); if (!on(x, y, 100)) continue; const hw = n.length * fs * .22; if (boxes.some(b => Math.abs(b[0] - x) < b[2] + hw && Math.abs(b[1] - y) < fs)) continue; boxes.push([x, y, hw]); text(n, x, y, fs); }
  if (zu > 5) for (const c of S.cities) if (c.cap || zu > 8) { const [x, y] = toS(c.cell % W + .5, (c.cell / W | 0) + .5); const hw = c.name.length * 4; if (!on(x, y) || boxes.some(b => Math.abs(b[0] - x) < b[2] + hw && Math.abs(b[1] - y - 14) < 20)) continue; boxes.push([x, y + 14, hw]); text(c.name, x, y + 14, c.cap ? 18 : 16, c.cap ? '#ffe58a' : '#fff'); }
  // войска
  const sc = clamp(Math.round(zu / 3.4), 1, 4); if (zu > .9) for (const u of units.values()) for (let k = 0; k < u.length; k++) { if (zu < 1.8 && k % 3) continue; const s = u[k], tx = s.i % W + .5, ty = (s.i / W | 0) + .5, m = Math.min(1, dt * 1.6 * Math.max(1, speed * .5)); s.x += (tx - s.x) * m; s.y += (ty - s.y) * m; const [x, y] = toS(s.x, s.y); if (!on(x, y)) continue; const im = sprite(s.t, s.o), w = im.width * sc, h = im.height * sc, left = s.o > s.e; const bob = speed && Math.sin(now / 160 + s.f) > .6 ? sc : 0; g.save(); g.translate(x | 0, (y | 0) - bob); if (left) g.scale(-1, 1); g.drawImage(im, -w / 2 | 0, -h / 2 | 0, w, h); if (speed && Math.sin(now / 90 + s.f * 7) > .93) { g.fillStyle = '#fff2a8'; g.fillRect(w / 2, -sc * 1.5, sc * 3, sc * 2); } g.restore(); }
  // полёты
  for (const f of S.flights) {
    const t = clamp((vt - f.t0) / (f.t1 - f.t0), 0, 1); if (vt < f.t0) continue; let x, y, ang = 0; const ax = f.from % W, ay = f.from / W | 0, bx = f.to % W, by = f.to / W | 0, d = Math.hypot(bx - ax, by - ay);
    if (f.kind === 'fleet') { const p = f.path, q = t * (p.length - 1), i = Math.min(p.length - 2, q | 0), k = q - i, a = p[i], b = p[i + 1], dx = b % W - a % W, jmp = Math.abs(dx) > W / 2; x = a % W + (jmp ? 0 : dx * k); y = (a / W | 0) + ((b / W | 0) - (a / W | 0)) * k; ang = dx < 0 ? Math.PI : 0; const [X, Y] = toS(x, y); g.fillStyle = '#ffffff90'; for (let n = 1; n < 6; n++) { const c = p[Math.max(0, i - n)], [u, v] = toS(c % W, c / W | 0); if (Math.abs(u - X) < 200) g.fillRect(u, v, 3, 2); } const s = Math.max(2, sc), im = sprite('ship', f.o); for (const [u, v] of [[0, 0], [-13, 7], [11, -8]]) { g.save(); g.translate(X + u * s * .8 | 0, Y + v * s * .7 | 0); if (ang) g.scale(-1, 1); g.drawImage(im, -6 * s, -4 * s, im.width * s, im.height * s); g.restore(); } continue; }
    const hgt = f.kind === 'meteor' ? 0 : f.kind === 'nuke' ? .34 : f.kind === 'miss' ? .16 : f.kind === 'drone' ? .03 : f.kind === 'ref' ? 0 : .1, at = q => [ax + (bx - ax) * q, ay + (by - ay) * q - Math.sin(q * Math.PI) * d * hgt]; [x, y] = at(t); const [x2, y2] = at(Math.min(1, t + .02)), [X, Y] = toS(x, y); ang = Math.atan2(y2 - y, x2 - x); const war = f.kind === 'miss' || f.kind === 'nuke' || f.kind === 'meteor' || f.kind === 'drone';
    if (f.kind === 'miss' || f.kind === 'nuke' || f.kind === 'meteor') { for (let n = 1; n < 16; n++) { const q = t - n * .018; if (q < 0) break; const [u, v] = toS(...at(q)), s = f.kind === 'meteor' ? 11 : f.kind === 'nuke' ? 4 : 2.5; g.globalAlpha = 1 - n / 16; g.fillStyle = n < 4 ? '#ffd34d' : '#e9e6df'; g.fillRect(u - s / 2, v - s / 2, s + n * .15, s + n * .15); } g.globalAlpha = 1; }
    if (!on(X, Y, 60)) continue; const im = sprite(f.kind === 'aid' ? 'cargo' : f.kind, f.o), cnt = war ? Math.min(f.kind === 'nuke' ? 1 : 6, Math.ceil(f.n / (f.kind === 'miss' ? 8 : 25))) : f.kind === 'ref' ? 3 : 1, s = f.kind === 'meteor' ? 5 : Math.max(f.kind === 'nuke' ? 2 : 1, war ? Math.min(2, sc) : f.kind === 'ref' ? Math.min(2, sc) : Math.max(2, sc - 1)); for (let n = 0; n < cnt; n++) { const o = n ? ((n + 1) / 2 | 0) * (n % 2 ? 1 : -1) * 7 * s : 0; g.save(); g.translate(X + (war ? -Math.sin(ang) * o : o), Y + (war ? Math.cos(ang) * o - Math.abs(o) * 0 : 0)); if (war) g.rotate(ang); else if (bx < ax) g.scale(-1, 1); g.drawImage(im, -im.width * s / 2 | 0, -im.height * s / 2 | 0, im.width * s, im.height * s); g.restore(); }
    if (f.kind === 'aid') { g.fillStyle = '#fff'; g.fillRect(X - 7, Y + 11, 14, 14); g.fillStyle = f.type === 'human' ? '#c9202a' : f.type === 'arms' ? '#4a4e48' : '#1f6b3a'; if (f.type === 'human') { g.fillRect(X - 2, Y + 13, 4, 10); g.fillRect(X - 5, Y + 16, 10, 4); } else g.fillRect(X - 4, Y + 14, 8, 8); }
  }
  // взрывы
  j = 0; for (const e of fx) { const T = e.k === 'nuke' ? 5200 : e.k === 'aid' ? 1300 : 620, a = (now - e.t0) / T; if (a >= 1) continue; fx[j++] = e; const [x, y] = toS(e.x, e.y); if (!on(x, y, 300)) continue;
    if (e.k === 'nuke') { const s = Math.max(1.6, zu * .42); const R = a * 26 * Math.max(zu, 1.6); g.fillStyle = a < .3 ? '#fff' : '#d9d3c4'; g.globalAlpha = Math.max(0, .8 - a); for (let k = 0; k < 72; k++) { const q = k / 72 * 6.283; g.fillRect((x + Math.cos(q) * R) / 4 * 4 | 0, (y + Math.sin(q) * R * .62) | 0, 5, 5); } g.globalAlpha = a > .75 ? (1 - a) * 4 : 1; mushroom(a, e.s); g.drawImage(px2, x - 36 * s, y - 64 * s, 72 * s, 72 * s); g.globalAlpha = 1; if (a < .07) { g.globalAlpha = 1 - a / .07; g.fillStyle = '#fff'; g.fillRect(-20, -20, vw + 40, vh + 40); g.globalAlpha = 1; } continue; }
    if (e.k === 'aid') { g.globalAlpha = 1 - a; text('+', x, y - a * 26, 24, '#7fe0a0'); g.globalAlpha = 1; continue; }
    const R = e.r * Math.max(zu, 2.2) * (.35 + a), s = Math.max(2, R * .34 * (1 - a * .6)); g.fillStyle = e.k === 'air' ? (a < .4 ? '#fff' : '#bfc8cc') : a < .2 ? '#fff' : a < .45 ? '#ffd34d' : a < .7 ? '#e2571f' : '#57504a'; for (let k = 0; k < 9; k++) { const q = k * 2.4 + e.s, r = R * ((k * 37 % 10) / 10); g.fillRect(x + Math.cos(q) * r - s / 2 | 0, y + Math.sin(q) * r - s / 2 | 0, s, s); } } fx.length = j;
  // точка главного удара и прицел
  const A = actor(); if (A >= 0 && C[A].focus >= 0) { const [x, y] = toS(C[A].focus % W, C[A].focus / W | 0), im = sprite('aimf'); g.drawImage(im, x - 18, y - 18, 36, 36); }
  if (aim && mouse && !mouse.t) { const r = aim.k === 'nuke' ? 7 * zu : aim.k === 'paint' ? 4 * zu : 12; g.strokeStyle = '#fff'; g.lineWidth = 3; g.setLineDash([6, 5]); g.strokeRect(mouse.x - r, mouse.y - r, r * 2, r * 2); g.setLineDash([]); }
}

// ---------- цикл ----------
function loop(now) {
  const dt = Math.min(.1, (now - last) / 1000); last = now;
  if (S) { const run = playing ? ($('modal').hidden ? speed : 0) : calm ? 0 : 2; acc += dt * run * 4; const lim = performance.now() + 24; let st = false; while (acc >= 1) { acc -= 1; Sim.step(); st = true; if (S.phase === 0 && playing) daily(); if (performance.now() > lim) { acc = Math.min(acc, .99); break; } } if (st) { events(); moveUnits(); } draw(now, dt); }
  requestAnimationFrame(loop);
}
const T0 = new Date(2027, 0, 1); const dateS = d => { const t = new Date(T0); t.setDate(t.getDate() + d); return t; };
let domT = 0, saveT = 0, newsD = false; // интерфейс обновляем не чаще 4 раз в секунду, даже на 10×
function daily() {
  const n = performance.now(); if (n - domT > 240) { domT = n; drawTop(); drawWars(); if (newsD) { newsD = false; drawNews(); } if (!ptr.size && !panelBusy) drawPanel(); } if (S.prompts.length && $('modal').hidden) prompt(); else if (me >= 0 && $('modal').hidden && !aim && S.t > (S.card || (S.card = S.t + 20))) { S.card = S.t + 35 + Math.random() * 45; card(); } if (mode !== 'flag' && Math.floor(S.t) % 5 === 0) paintAll(); if (Math.floor(S.t) % 30 === 0 && n - saveT > 40000) { saveT = n; store(); }
}

// ---------- сохранение ----------
const KEY = 'pixelwar3'; function pack2() { return { save: Sim.save(), me }; }
function store() { try { localStorage.setItem(KEY, JSON.stringify(pack2())); return true; } catch { return false; } }
function saved() { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } }
function resume(o) { Sim.load(o.save); S = Sim.S; C = Sim.C; me = o.me; S.me = me; begin(); }

// ---------- интерфейс ----------
const actor = () => me >= 0 ? me : sel; let panelBusy = false;
function toast(t) { const h = $('hint'); h.textContent = t; h.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => { h.hidden = true; if (aim) hintAim(); }, 4200); }
function drawTop() {
  const a = me >= 0 ? C[me] : null; $('meBtn').innerHTML = a ? flag(me) + `<span>${a.name}</span>` : 'Режим бога';
  const wd = C.reduce((s, c) => s + (c.alive ? 1 : 0), 0); const it = a ? [['Казна', B(a.cash)], ['Баланс в год', `<span class="${a.bal < 0 ? 'bad' : 'good'}">${B(a.bal || 0)}</span>`], ['Армия', F(a.troops * 1e3)], ['Стабильность', Math.round(a.stab) + '%'], ['Усталость от войны', Math.round(a.exh) + '%'], ['Ракеты', F(a.miss)]] : [['Стран на карте', wd], ['Идёт войн', S.wars.length], ['Солдат погибло', F(S.dead)], ['Гражданских', F(S.civ)], ['Ядерных взрывов', S.nukes]];
  $('res').innerHTML = it.map(([k, v]) => `<span>${k}<b>${v}</b></span>`).join(''); $('date').textContent = dateS(Math.floor(S.t)).toLocaleDateString('ru', { day: 'numeric', month: 'short', year: 'numeric' }).replace(' г.', '');
}
function drawSpeed() { $('speeds').innerHTML = [[0, 'II', 'Пауза (пробел)'], [1, '1×', '1 день в секунду'], [3, '3×', '3 дня в секунду'], [10, '10×', '10 дней в секунду']].map(([v, t, h]) => `<button data-sp="${v}" title="${h}" class="${speed === v ? 'on' : ''}">${t}</button>`).join(''); $('sys').innerHTML = `<button data-sys="snd" title="Звук">${sound ? 'Звук' : 'Тихо'}</button><button data-sys="menu" title="Меню">Меню</button>`; }
const agoC = {}, ago = d => agoC[d] ||= dateS(d).toLocaleDateString('ru', { day: 'numeric', month: 'short' }).replace('.', '');
function drawNews() { $('news').innerHTML = S.news.slice(0, 45).map((n, i) => `<button class="${n.kind}" data-n="${i}"><span class="d">${ago(n.d)}</span>${n.who.slice(0, 1).map(w => flag(w, 's')).join('')}<span>${n.text}</span></button>`).join(''); }
function drawWars() {
  const w = $('wars'), al = C.filter(c => c.alive), Z = S.z && Sim.C[ZOM].cells / ALAND.length * 100; let top = '';
  if (S.z) top += `<button data-w="z" class="zb"><span class="v">${flag(ZOM, 's')}<span>Зомби: ${Z < 1 ? Z.toFixed(1).replace('.', ',') : Math.round(Z)}% суши</span></span><span class="t"><i style="width:${Z}%;background:#5f9a2f"></i></span><small style="display:flex"><span>Лекарство</span><b>${Math.floor(S.z.cure)}%</b></small><span class="t"><i style="width:${S.z.cure}%;background:#2b62a8"></i></span></button>`;
  if (S.mode === 'royale') { const l = al.reduce((a, b) => b.legal > a.legal ? b : a, al[0]); top += `<button data-w="r"><span class="v">Осталось стран: ${al.length}</span>${l ? `<span class="v">${flag(l.id, 's')}Лидер: ${l.name}</span>` : ''}${S.fav >= 0 ? `<span class="v">${flag(S.fav, 's')}${C[S.fav].alive ? 'Твой фаворит: ' + (al.filter(c => c.legal > C[S.fav].legal).length + 1) + ' место' : 'Твой фаворит выбыл'}</span>` : ''}</button>`; }
  w.hidden = !S.wars.length && !top; w.innerHTML = top + S.wars.slice().sort((a, b) => (b.a.concat(b.b).includes(me)) - (a.a.concat(a.b).includes(me)) || b.da + b.db - a.da - a.db).slice(0, 8).map(q => { const a = q.a[0], b = q.b[0], pa = q.a.reduce((s, i) => s + C[i].pw, .01), pb = q.b.reduce((s, i) => s + C[i].pw, .01), la = Sim.lost(C[a]), lb = Sim.lost(C[b]); return `<button data-w="${q.id}"><span class="v">${flag(a, 's')}<span class="n">${C[a].code}${q.a.length > 1 ? ' +' + (q.a.length - 1) : ''}</span><em>${Math.floor(S.t - q.t)} дн.</em><span class="n">${q.b.length > 1 ? '+' + (q.b.length - 1) + ' ' : ''}${C[b].code}</span>${flag(b, 's')}</span><span class="t"><i style="width:${pa / (pa + pb) * 100}%;background:var(--red)"></i><i style="flex:1;background:#2b62a8"></i></span><small><span>−${F(q.da)}${la > .005 ? ', земли −' + Math.round(la * 100) + '%' : ''}</span><span>−${F(q.db)}${lb > .005 ? ', земли −' + Math.round(lb * 100) + '%' : ''}</span></small></button>`; }).join('');
}
const TOOLS = [['drone', 'drone', 'Дроны'], ['miss', 'miss', 'Ракеты'], ['nuke', 'rad', 'Ядерка'], ['land', 'ship', 'Десант'], ['focus', 'aimf', 'Цель']];
const icoC = document.createElement('canvas'); icoC.width = 16; icoC.height = 14;
function drawTools() {
  const L = [...TOOLS]; if (me < 0) L.push(['paint', 'brush', 'Кисть'], ['doom', 'skull', 'Кара']); L.push(['mode', 'maps', { flag: 'Флаги', pol: 'Страны', rel: 'Дружба', mil: 'Сила', eco: 'Богатство' }[mode]]);
  $('tools').innerHTML = L.map(([k, , t]) => `<button data-t="${k}" class="${aim && aim.k === k ? 'on' : ''}"><img alt="" width="32" height="28">${t}</button>`).join(''); [...$('tools').children].forEach((b, i) => { const im = sprite(L[i][1], actor()), c = icoC.getContext('2d'); icoC.width = 16; const k = im.width <= 8 ? 2 : 1; c.imageSmoothingEnabled = false; c.drawImage(im, (16 - im.width * k) / 2 | 0, (14 - im.height * k) / 2 | 0, im.width * k, im.height * k); b.firstChild.src = icoC.toDataURL(); });
}
const AIMS = { drone: 'Дроны: нажми на цель. Повторный клик по кнопке отменяет', miss: 'Ракеты: нажми на город или область', nuke: 'ЯДЕРНЫЙ УДАР: нажми на цель. Ответ прилетит', land: 'Десант: нажми на вражеский берег', focus: 'Главный удар: нажми, куда давить войсками', paint: 'Кисть: выбери страну, потом закрашивай ею карту' };
function hintAim() { const h = $('hint'); h.hidden = !aim; if (aim) h.textContent = aim.text || AIMS[aim.k]; cv.classList.toggle('aim', !!aim); }
function setAim(a) { aim = a; document.body.classList.toggle('aiming', !!a); clearTimeout(toast.t); hintAim(); drawTools(); }

// --- панель страны ---
const stat = (k, v, c = '') => `<dt>${k}</dt><dd class="${c}">${v}</dd>`, bar = (k, v, r) => `<dl class="kv">${stat(k, Math.round(v) + '%')}</dl><div class="bar ${r ? 'r' : ''}"><i style="width:${clamp(v, 0, 100)}%"></i></div>`, chips = a => `<div class="list">${a.map(i => `<button data-go="${i}">${flag(i, 's')}${C[i].name}</button>`).join('')}</div>`;
const ab = (a, t, s = '', c = '') => `<button data-a="${a}" class="${c}">${t}${s ? `<small>${s}</small>` : ''}</button>`;
function select(i, center) { sel = i; const mine = me < 0 || i === me; if (i >= 0) { if (mine && tab === 'act') tab = 'info'; if (!mine) tab = tab === 'info' ? 'act' : tab === 'act' ? 'act' : 'act'; } drawPanel(true); if (mode === 'rel') paintAll(); if (center && i >= 0) { const l = labels.find(l => l.o === i); if (l) goTo((l.y | 0) * W + (l.x | 0), clamp(Math.min(vw / l.w, vh / l.h) * .45 * U, 1.5, 9)); } drawTools(); }
function drawPanel(force) {
  const p = $('panel'); document.body.classList.toggle('pan', sel >= 0 && playing); if (sel < 0 || !playing) { p.hidden = true; return; } if (!force && p.contains(document.activeElement) && /INPUT|SELECT/.test(document.activeElement.tagName)) return;
  const c = C[sel], id = sel, mine = me < 0 || id === me, old = p.querySelector('.body'), top = old && p.dataset.k === id + tab ? old.scrollTop : 0, foc = p.contains(document.activeElement) && document.activeElement.dataset.a; p.hidden = false; p.dataset.k = id + tab;
  const rank = C.filter(x => x.pw > c.pw).length + 1, tabs = mine ? [['info', 'Обзор'], ['eco', 'Деньги'], ['army', 'Армия'], ['dip', 'Мир'], ...(me < 0 ? [['god', 'Бог']] : [])] : [['act', 'Действия'], ['info', 'Обзор']]; if (!tabs.some(t => t[0] === tab)) tab = tabs[0][0];
  const ws = Sim.warsOf(id), foes = Sim.foes(id), allies = C.filter(x => x.alive && Sim.ally[id * Q + x.id] >= 40).sort((a, b) => b.pw - a.pw).map(x => x.id); let h = '';
  if (tab === 'info') {
    h = `<dl class="kv">${stat('Население', F(c.pop * 1e6))}${stat('ВВП', B(c.gdp * c.econ))}${stat('Рост в год', ((c.grow || 0) * 100).toFixed(1).replace('.', ',') + '%', c.grow < 0 ? 'bad' : 'good')}${stat('Казна', B(c.cash))}${stat('Долг', Math.round(c.debt / c.gdp * 100) + '% ВВП', c.debt > c.gdp * 1.5 ? 'bad' : '')}</dl><h3>Состояние</h3>${bar('Стабильность', c.stab)}${bar('Усталость от войны', c.exh, 1)}${ws.length ? bar('Воля к борьбе', c.res ?? 100) : ''}${Sim.lost(c) > .003 ? bar('Земли потеряно', Sim.lost(c) * 100, 1) : ''}
    <h3>Вооружённые силы</h3><dl class="kv">${stat('Место в мире по силе', rank)}${stat('Солдаты', F(c.troops * 1e3))}${stat('Танки', F(c.tanks))}${stat('Артиллерия', F(c.arty))}${stat('Самолёты', F(c.planes))}${stat('Корабли', F(c.ships))}${stat('Батареи ПВО', F(c.ad))}${stat('Ракеты', F(c.miss))}${stat('Дроны', F(c.drones))}${stat('Ядерные заряды', c.nukes >= 1 ? F(c.nukes) : 'нет', c.nukes >= 1 ? 'bad' : '')}${stat('Технологии', Math.round(c.tech))}</dl>
    ${c.dead + c.civ > 1 ? `<h3>Потери</h3><dl class="kv">${stat('Солдат погибло', F(c.dead))}${stat('Гражданских погибло', F(c.civ))}${stat('Беженцы', F(c.ref))}</dl>` : ''}${foes.length ? `<h3>Воюет против</h3>${chips(foes)}` : ''}${allies.length ? `<h3>Союзники</h3>${chips(allies.slice(0, 12))}${allies.length > 12 ? `<p class="note">и ещё ${allies.length - 12}</p>` : ''}` : ''}${c.lord >= 0 ? `<h3>Марионетка страны</h3>${chips([c.lord])}` : ''}${c.sancF > .01 ? `<p class="note">Под санкциями: ${Object.keys(S.sanc).filter(k => k.endsWith('>' + id)).length} стран</p>` : ''}`;
  } else if (tab === 'eco') {
    const sl = (k, t, a, b) => `<div class="sl"><label for="s-${k}">${t}</label><b id="v-${k}">${Math.round(c[k] * 100)}%</b><input id="s-${k}" data-s="${k}" type="range" min="${a}" max="${b}" value="${Math.round(c[k] * 100)}"></div>`;
    h = `<dl class="kv">${stat('Доход в год', B(c.inc || 0))}${stat('Расход в год', B(c.exp || 0))}${stat('Баланс', B(c.bal || 0), c.bal < 0 ? 'bad' : 'good')}${stat('Казна', B(c.cash))}${stat('Долг', B(c.debt))}${stat('Санкции режут рост на', (c.sancF * 11).toFixed(1).replace('.', ',') + '%')}</dl><h3>Бюджет</h3>${sl('tax', 'Налоги', 10, 60)}${sl('mil', 'Армия, доля ВВП', 0, 40)}${sl('soc', 'Социалка, доля ВВП', 5, 40)}<p class="note">Высокие налоги душат рост и бесят людей. Социалка держит стабильность.</p><h3>Вложения</h3><div class="act">${me < 0 ? ab('godmoney', 'Дать денег этой стране', 'от бога, бесплатно', 'w') : ''}${ab('loan', 'Взять кредит', B(c.gdp * .02))}${ab('fix', 'Чинить города', B(c.gdp * .005))}${ab('rd', c.rd ? 'Наука: идёт' : 'Наука', '1% ВВП в год', c.rd ? 'on' : '')}${ab('nk', c.nukes >= 1 ? 'ЯО уже есть' : c.nk ? `Бомба: ${Math.floor(c.nk)}%` : 'Ядерная программа', c.nukes >= 1 || c.nk ? '' : B(c.gdp * .02 + 2))}</div>`;
  } else if (tab === 'army') {
    const P = { tanks: 'Танки', arty: 'Артиллерия', planes: 'Самолёты', ships: 'Корабли', ad: 'ПВО', miss: 'Ракеты', drones: 'Дроны' }, seg = (k, a) => `<div class="seg">${a.map((t, i) => `<button data-a="${k}:${i}" class="${c[k] === i ? 'on' : ''}">${t}</button>`).join('')}</div>`;
    h = `<h3>Приказ войскам</h3>${seg('stance', ['Оборона', 'По ситуации', 'Штурм'])}<h3>Мобилизация</h3>${seg('mob', ['Нет', 'Частичная', 'Общая', 'Тотальная'])}<p class="note">Солдат: ${F(c.troops * 1e3)}. Больше армия — меньше рабочих рук и стабильности.</p><div class="act">${ab('push', (c._sh || 0) > S.t ? `Наступление: ещё ${Math.ceil(c._sh - S.t)} дн.` : 'Начать наступление', 'рывок на месяц, ' + B(c.gdp * .002), 'w')}<button data-a="auto" class="w ${c.auto ? 'on' : ''}">Автоудары по городам врага: ${c.auto ? 'включены' : 'выключены'}</button>${c.focus >= 0 ? ab('unfocus', 'Снять точку главного удара', '', 'w') : ''}</div><h3>Что строят заводы</h3>${Sim.PROD.map(k => `<div class="sl"><label for="s-${k}">${P[k]}: ${F(c[k])}</label><b id="v-${k}">${c.prod[k]}</b><input id="s-${k}" data-p="${k}" type="range" min="0" max="10" value="${c.prod[k]}"></div>`).join('')}`;
  } else if (tab === 'god') {
    const dead = C.filter(x => !x.alive && x.id !== ZOM).slice(0, 40); h = `<div class="act">${ab('g:army', '+200 тыс солдат', 'и техника')}${ab('godmoney', 'Дать денег', 'сумму выберешь')}${ab('g:nuke', '+20 ядерных', '')}${ab('g:tech', '+10 технологий', '')}${ab('g:coup', 'Переворот', 'сменить власть')}${ab('g:weak', 'Кризис', 'стабильность в ноль')}${ab('g:paint', 'Рисовать этой страной', 'кисть по карте', 'w')}</div><h3>Мир вокруг</h3><div class="seg">${['Тихо', 'Обычно', 'Нервно', 'Хаос'].map((t, i) => `<button data-a="tens:${i}" class="${S.tension === i ? 'on' : ''}">${t}</button>`).join('')}</div>${dead.length ? `<h3>Вернуть страну на карту</h3><div class="list">${dead.map(x => `<button data-a="free:${x.id}">${flag(x.id, 's')}${x.name}</button>`).join('')}</div>` : ''}`;
  } else if (tab === 'dip') {
    h = `<p class="note">Выбери действие, потом нажми на страну на карте.</p><div class="act">${ab('t:war', 'Напасть', 'объявить войну', 'red')}${ab('t:join', 'Вступиться', 'за воюющую страну')}${ab('t:human', 'Гуманитарка', B(c.gdp * .0004))}${ab('godmoney', 'Дать денег', 'этой стране, сразу')}${ab('t:arms', 'Отправить оружие', '2% складов')}${ab('t:sanc', 'Санкции', 'ввести или снять')}${ab('t:pact', 'Оборонный союз', '')}${ab('t:good', 'Дружить', 'улучшить отношения')}</div>${ws.map(w => { const en = w.a.includes(id) ? w.b : w.a; return `<h3>Война: ${w.name}</h3><div class="act">${ab(`peace:${w.id}:freeze`, 'Мир по линии фронта', 'каждый держит своё')}${ab(`peace:${w.id}:white`, 'Мир без изменений', 'вернуть границы')}</div>${chips(en.slice(0, 8))}`; }).join('')}`;
  } else {
    const r = Sim.getRel(me, id), at = Sim.eq[me * Q + id], al = Sim.ally[me * Q + id], M = C[me], hw = foes.filter(f => !Sim.eq[me * Q + f] && f !== me), w = S.wars.find(w => w.a.includes(me) && w.b.includes(id) || w.b.includes(me) && w.a.includes(id));
    h = `<dl class="kv">${stat('Отношение к тебе', (r > 0 ? '+' : '') + r, r < -20 ? 'bad' : r > 20 ? 'good' : '')}${stat('Армия', F(c.troops * 1e3))}${stat('Сила против твоей', M.pw > .01 ? (c.pw / M.pw).toFixed(2).replace('.', ',') + '×' : '—', c.pw > M.pw ? 'bad' : 'good')}${stat('За неё вступятся', (n => n > 20 ? 'сильные союзники' : n > .5 ? 'есть союзники' : 'никто')(Sim.deter(me, id) / (M.pw + 1) * 100), '')}${c.nukes >= 1 ? stat('Ядерные заряды', F(c.nukes), 'bad') : ''}</dl><h3>${at ? 'Идёт война' : 'Действия'}</h3><div class="act">` + (at ? `${ab(`peace:${w.id}:freeze`, 'Мир по линии фронта', 'каждый держит своё')}${ab(`peace:${w.id}:white`, 'Мир без изменений', 'вернуть границы')}${w.a[0] !== me && w.b[0] !== me ? ab('leave:' + w.id, 'Выйти из войны', 'бросить союзников', 'w') : ''}` : `<label class="w" for="goal">Цель войны</label><select id="goal" class="w"><option value="regions">Захватить территории</option><option value="annex">Полный захват страны</option><option value="puppet">Сделать марионеткой</option><option value="regime">Сменить власть</option></select>${ab('war', 'Объявить войну', al > 40 ? 'вы союзники!' : c.nukes >= 1 ? 'у них ядерное оружие' : '', 'red w')}`) + `${at ? '' : `${ab('human', 'Гуманитарка', B(M.gdp * .0004))}${ab('money', 'Дать денег', 'сумму выберешь')}${ab('arms', 'Отправить оружие', '2% складов')}${ab('good', 'Дружить', B(M.gdp * .0005))}${al >= 40 ? ab('unpact', 'Разорвать союз', '') : ab('pact', 'Предложить союз', `шанс ${Math.round(Sim.pactChance(id, me) * 100)}%`)}${ab('ask', 'Попросить помощь', 'деньги или оружие')}`}${ab('sanc', S.sanc[me + '>' + id] ? 'Снять санкции' : 'Ввести санкции', '')}${at ? '' : ab('coup', 'Устроить переворот', B(M.gdp * .002 + .5))}${al >= 40 && Sim.foes(me).length && !at ? ab('call', 'Позвать в войну', '', 'w') : ''}</div>${hw.length ? `<h3>Воюет против</h3>${chips(hw)}<div class="act" style="margin-top:6px">${ab('join', 'Вступить на её стороне', '', 'w')}</div>` : ''}`;
  }
  p.innerHTML = `<div class="hd">${flag(id, 'l')}<div><h2>${c.name}</h2><small>${!c.alive ? 'Страна исчезла с карты' : ws.length ? 'Воюет' : c.lord >= 0 ? 'Марионетка' : 'Мир'} · столица ${S.cities[c.cap].name}</small></div><button class="x" data-a="close" aria-label="Закрыть">×</button></div><div class="tabs">${tabs.map(t => `<button data-tab="${t[0]}" class="${tab === t[0] ? 'on' : ''}">${t[1]}</button>`).join('')}</div><div class="body">${h}</div>`;
  p.querySelector('.body').scrollTop = top; if ($('goal') && goal) $('goal').value = goal; if (foc) p.querySelector(`[data-a="${foc}"]`)?.focus();
}
function rating() { const a = C.filter(c => c.alive).sort((x, y) => y.pw - x.pw), m = a[0]?.pw || 1; const hi = me >= 0 ? me : S.fav, l = a.slice(0, 10); if (hi >= 0 && C[hi].alive && !l.includes(C[hi])) l.push(C[hi]); setTimeout(() => modal('Рейтинг стран', l.map(c => `<span class="rk"><b>${a.indexOf(c) + 1}</b>${flag(c.id, 's')}<span>${c.name}</span><i style="width:${Math.max(2, c.pw / m * 34)}%"></i><em>${(c.legal / ALAND.length * 100).toFixed(1).replace('.', ',')}% суши</em></span>`).join(''), [['Закрыть']]), 0); }
// --- кары бога ---
const DOOM = { meteor: ['Метеорит', 'кратер и огненный гриб'], zombie: ['Зомби-вирус', 'нулевой пациент'], quake: ['Землетрясение', 'рушит города вокруг'], split: ['Мировая война', 'Запад против Востока'] };
function doom() { modal('Кара небесная', 'Выбери беду, потом нажми на карту.', [...Object.entries(DOOM).map(([k, [t, d]]) => [t, () => { if (k === 'split') { Sim.worldWar(); return; } setAim({ k: 'd:' + k, text: t + ': нажми на карту' }); }, k === 'meteor' ? 'red' : '', d]), ['Отмена']]); }
// --- кризисы для игрока: каждый выбор что-то стоит ---
const near = () => { const a = Sim.nbr(me).filter(i => C[i]?.alive && !Sim.eq[me * Q + i]); return a.length ? a[Math.random() * a.length | 0] : C.find(c => c.alive && c.id !== me && !Sim.eq[me * Q + c.id])?.id; };
const CARDS = [
  c => { const n = near(); if (n === undefined) return; return ['Шпион пойман', `Разведка взяла агента. Его прислала страна: ${C[n].name}.`, [['Публичный суд', () => { c.stab += 6; Sim.addRel(me, n, -25); }, 'red', 'народ рад, сосед в ярости'], ['Обменять тихо', () => { Sim.addRel(me, n, 14); c.tech += 1; }, '', 'отношения и технологии'], ['Перевербовать', () => { if (Math.random() < .5) { C[n].stab -= 12; c.tech += 2; toast('Агент работает на нас'); } else { Sim.addRel(me, n, -40); toast('Он сбежал и всё рассказал'); } }, '', 'риск 50 на 50']], n]; },
  c => ['Найдена нефть', 'Геологи нашли огромное месторождение.', [['Качать самим', () => { c.gdp *= 1.04; c.cash += c.gdp * .01; }, '', '+4% к экономике'], ['Продать права', () => { c.cash += c.gdp * .06; }, '', B(c.gdp * .06) + ' сразу'], ['Отдать армии', () => { c.tanks *= 1.12; c.planes *= 1.08; }, 'red', 'больше техники']]],
  c => ['Генералы недовольны', 'Штаб требует денег. Ходят слухи о перевороте.', [['Заплатить', () => { c.cash = Math.max(0, c.cash - c.gdp * .01); c.stab += 7; }, '', B(c.gdp * .01)], ['Чистка в армии', () => { c.troops *= .93; c.stab += 3; c.exh += 3; }, 'red', 'минус 7% войск'], ['Не замечать', () => { if (Math.random() < .3) Sim.coup(me, c.bloc); else toast('Пронесло'); }, '', 'может кончиться переворотом']]],
  c => ['Гениальный учёный', 'Молодой физик просит лабораторию. Говорит, что изменит всё.', [['Дать всё', () => { c.cash = Math.max(0, c.cash - c.gdp * .015); if (Math.random() < .6) { c.tech = Math.min(100, c.tech + 6); toast('Прорыв! Технологии +6'); } else toast('Деньги ушли в никуда'); }, '', B(c.gdp * .015)], ['Делать ракеты', () => { c.miss = c.miss * 1.3 + 40; c.drones = c.drones * 1.3 + 200; }, 'red', 'ракеты и дроны +30%'], ['Отказать', () => { c.stab += 1; }]]],
  c => { const n = near(); if (n === undefined) return; return ['Беженцы на границе', `Тысячи людей идут к тебе. Откуда: ${C[n].name}.`, [['Принять', () => { const k = Math.min(C[n].pop * .03, c.pop * .03); c.pop += k; C[n].pop -= k; c.stab -= 5; Sim.addRel(me, n, 15); }, '', 'население растёт, порядка меньше'], ['Закрыть границу', () => { c.stab += 4; Sim.addRel(me, n, -15); }, 'red']], n]; },
  c => { const n = near(); if (n === undefined) return; return ['Спорная земля', `На границе стреляли, есть погибшие. Виновата страна: ${C[n].name}?`, [['Ответить войной', () => Sim.declare(me, n, 'regions'), 'red', 'сила ' + (C[n].pw / Math.max(.1, c.pw)).toFixed(1).replace('.', ',') + '× от твоей'], ['Извиниться', () => { c.stab -= 7; Sim.addRel(me, n, 20); }, '', 'народ разозлится'], ['Устроить парад', () => { c.stab += 5; Sim.addRel(me, n, -18); c.cash = Math.max(0, c.cash - c.gdp * .002); }]], n]; },
  c => ['Чемпионат мира', 'Тебе предлагают провести чемпионат мира по футболу.', [['Провести', () => { c.cash = Math.max(0, c.cash - c.gdp * .01); c.stab += 10; for (const z of C) if (z.alive && z.id !== me) Sim.addRel(me, z.id, 5); }, '', B(c.gdp * .01) + ', все тебя полюбят'], ['Отказаться', () => { c.stab -= 2; }]]],
  c => ['Чёрный рынок', 'Торговец оружием предлагает партию. Вопросов просит не задавать.', [['Взять танки и дроны', () => { c.cash = Math.max(0, c.cash - c.gdp * .008); c.tanks += 60 + c.tanks * .15; c.drones += 800 + c.drones * .2; if (Math.random() < .35) { for (const z of C) if (z.alive && z.id !== me) Sim.addRel(me, z.id, -7); toast('Сделку раскрыли, мир возмущён'); } }, 'red', B(c.gdp * .008)], ['Сдать его ООН', () => { for (const z of C) if (z.alive && z.id !== me) Sim.addRel(me, z.id, 4); }, '', 'отношения со всеми лучше']]]
];
let lastCard = -1; function card() { const c = C[me]; if (!c.alive) return; let k; do k = Math.random() * CARDS.length | 0; while (k === lastCard); lastCard = k; const q = CARDS[k](c); if (q) modal(q[0], q[1], q[2].map(b => [b[0], () => { b[1](); c.stab = clamp(c.stab, 3, 95); }, b[2], b[3]]), q[3] ?? me); }
// --- действия ---
function modal(t, txt, btns, f) { const m = $('modal'); m.hidden = false; m.innerHTML = `<div class="win" role="dialog" aria-modal="true"><h2>${f >= 0 ? flag(f) + ' ' : ''}${t}</h2><p>${txt}</p><div class="act">${btns.map((b, i) => `<button data-i="${i}" class="${b[2] || ''}">${b[0]}${b[3] ? `<small>${b[3]}</small>` : ''}</button>`).join('')}</div></div>`; m.onclick = e => { const b = e.target.closest('[data-i]'); if (!b) return; m.hidden = true; m.onclick = null; btns[b.dataset.i][1]?.(); refresh(); if (S.prompts.length) prompt(); }; m.querySelector('button').focus(); }
function refresh() { events(); drawTop(); drawWars(); drawPanel(true); drawNews(); }
function forecast(a, b, g) {
  const o = Sim.outrage(a, b, g), al = C.filter(c => c.alive && c.id !== a && Sim.ally[c.id * Q + b] >= 40 && Sim.ally[c.id * Q + a] <= Sim.ally[c.id * Q + b]).sort((x, y) => y.pw - x.pw), gs = Sim.guards(a, b, g).map(q => C[q[0]].name), nm = l => l.slice(0, 4).join(', ') + (l.length > 4 ? ` и ещё ${l.length - 4}` : '');
  return `<br><br><b>Реакция мира:</b> ${o > .75 ? 'шок. Друзья отвернутся, помощь прекратится, дома начнутся протесты' : o > .5 ? 'сильное возмущение и санкции' : 'осуждение, но этого ждали'}.${al.length ? `<br><b>Союзники цели:</b> ${nm(al.map(c => c.name))}.` : ''}${gs.length ? `<br><b>Могут вступиться:</b> ${nm(gs)}.` : ''}`;
}
function warAsk(a, b, go, g) { if (a === b || b === undefined) return; if (Sim.eq[a * Q + b]) return go?.(); if (Sim.fr[a * Q + b]) return toast('Вы вместе воюете против общего врага'); modal('Начать войну?', `${C[a].name} нападёт на страну: ${C[b].name}. ${forecast(a, b, g)}`, [['Начать войну', () => { Sim.declare(a, b, g); go?.(); }, 'red'], ['Отмена']], b); }
function money(a, b) { // a = -1: деньги от бога
  const Z = a >= 0 ? C[a] : null, T = C[b]; if (Z && Sim.eq[a * Q + b]) return toast('Нельзя помогать врагу'); if (Z && Z.cash < .002) return toast('Твоя казна пуста');
  const L = Z ? [.05, .15, .4, .9].map(k => Z.cash * k) : [1, 10, 100, 1000]; modal('Сколько дать?', `Получит: ${T.name}. Сейчас в казне ${B(T.cash)}.${Z ? ` У тебя ${B(Z.cash)}.` : ''}`, [...L.map(v => [B(v), () => { const was = T.cash, e = Sim.give(a, b, v); setTimeout(() => toast(e || `${T.name}: было ${B(was)}, стало ${B(T.cash)}`), 0); }]), ['Отмена']], b);
}
function act(k, a, b) {
  const A = C[a], T = C[b]; if (a === b && k !== 'free') return toast('Нужна другая страна'); if (!T.alive) return toast('Этой страны уже нет');
  if (k === 'money') return money(me >= 0 ? a : -1, b);
  const say = e => toast(e || (k === 'arms' ? 'Оружие' : 'Гуманитарка') + ` в пути: ${T.name}. Самолёт долетит за пару дней`);
  if (k === 'war') return warAsk(a, b, null, me >= 0 ? goal || 'regions' : undefined); if (k === 'human' || k === 'arms') say(Sim.aid(a, b, k)); else if (k === 'sanc') Sim.sanction(a, b, !S.sanc[a + '>' + b]);
  else if (k === 'good') { const v = A.gdp * .0005; if (A.cash < v) return toast('Не хватает денег'); if ((A.gd || 0) > S.t) return toast('Дипломаты заняты, попробуй через пару дней'); A.gd = S.t + 3; A.cash -= v; Sim.addRel(a, b, 6); toast(`Отношения улучшены: ${T.name}, теперь ${Sim.getRel(a, b)}`); }
  else if (k === 'pact') { if (me < 0 || Math.random() < Sim.pactChance(b, a)) { Sim.setAlly(a, b, 85); Sim.addRel(a, b, 20); Sim.news('dip', `Оборонный союз: ${A.name} и ${T.name}`, [a, b]); } else { Sim.addRel(a, b, -3); toast(`${T.name} отказывается от союза. Сначала подружись`); } }
  else if (k === 'unpact') { Sim.setAlly(a, b, 0); Sim.addRel(a, b, -35); Sim.news('dip', `${A.name} разрывает союз. Бывший союзник: ${T.name}`, [a, b]); }
  else if (k === 'ask') { if ((T.askd || 0) > S.t) return toast('Недавно уже просили'); T.askd = S.t + 40; if (Math.random() < (Sim.getRel(a, b) - 15) / 80) toast(Sim.aid(b, a, Sim.warOn[a] ? 'arms' : 'money', 4) || `${T.name} отправляет помощь`); else { toast(`${T.name}: «Сейчас не можем помочь»`); } }
  else if (k === 'call') { for (const w of Sim.warsOf(a)) Sim.callAlly(b, w, w.a.includes(a) ? 'a' : 'b', Sim.ally[a * Q + b] * .9); }
  else if (k === 'coup') { const v = A.gdp * .002 + .5; if (A.cash < v) return toast('Не хватает денег'); A.cash -= v; if (Math.random() < clamp((62 - T.stab) / 90, .02, .5)) { Sim.coup(b, A.bloc); Sim.setRel(a, b, 45); } else { Sim.addRel(a, b, -40); Sim.news('inner', `Попытка переворота провалилась. ${T.name} обвиняет: ${A.name}`, [b, a]); } }
  else if (k === 'join') { const ws = Sim.warsOf(b).filter(w => !w.a.includes(a) && !w.b.includes(a)); if (!ws.length) return toast('Эта страна сейчас не воюет без тебя'); for (const w of ws) Sim.joinWar(a, w, w.a.includes(b) ? 'a' : 'b'); }
  refresh();
}
function local(k, id, v) { // кнопки внутри страны
  const c = C[id]; if (k === 'loan') { c.cash += c.gdp * .02; c.debt += c.gdp * .02; } else if (k === 'fix') { const q = c.gdp * .005; if (c.cash < q) return toast('Не хватает денег'); c.cash -= q; for (const t of S.cities) if (own[t.cell] === id) t.hp = Math.min(1, t.hp + .12); toast('Города восстанавливаются'); } else if (k === 'rd') c.rd = !c.rd;
  else if (k === 'nk') { const q = c.gdp * .02 + 2; if (c.nukes >= 1 || c.nk) return; if (c.cash < q) return toast('Не хватает денег: ' + B(q)); if (c.tech < 40) return toast('Нужны технологии от 40'); c.cash -= q; c.nk = 1; Sim.news('nuke', `${c.name} начинает ядерную программу`, [id]); for (const z of C) if (z.id !== id) Sim.addRel(id, z.id, -8); } else if (k === 'stance' || k === 'mob') c[k] = +v; else if (k === 'auto') c.auto = !c.auto; else if (k === 'unfocus') c.focus = -1;
  else if (k === 'push') { if (S.t < (c._sh || 0) + 45) return toast('Войскам нужна передышка: ещё ' + Math.ceil(c._sh + 45 - S.t) + ' дн.'); if (c.cash < c.gdp * .002) return toast('Не хватает денег'); if (!Sim.offensive(id)) return toast('Нет сухопутного фронта'); c.cash -= c.gdp * .002; }
}
function peace(id, wid, term) {
  const w = S.wars.find(w => w.id == wid); if (!w) return; if (me < 0) { Sim.endWar(w, term, null); return refresh(); } const s = w.a.includes(me), lead = (s ? w.a : w.b)[0] === me; if (!lead) return toast('Мир подписывает лидер коалиции. Можно только выйти из войны'); if ((w.no2 || 0) > S.t) return toast('Они ещё думают над прошлым предложением'); w.no2 = S.t + 15;
  const e = C[(s ? w.b : w.a)[0]], M = C[me], el = Sim.lost(e), ml = Sim.lost(M); let p = .05 + e.exh / 110 + (M.pw / (e.pw + .1) - 1) * .22 + (S.t - w.t) / 900; p += term === 'white' ? (el - ml) * 1.5 : (ml - el) * .7; if (Math.random() < clamp(p, .01, .95)) Sim.endWar(w, term, null); else toast(`${e.name} отвергает мир`); refresh();
}
function prompt() {
  const p = S.prompts.shift(); if (!p) return; const w = S.wars.find(w => w.id === p.w); if (p.type === 'champ') return modal('Победитель: ' + C[p.who].name, `Все остальные страны стёрты с карты за ${Math.floor(S.t)} дней.${S.fav >= 0 ? S.fav === p.who ? ' Ты угадал победителя!' : ` Ты болел за другую страну: ${C[S.fav].name}.` : ''}`, [['Смотреть на империю'], ['Новая игра', menu, 'red']], p.who);
  if (p.type === 'zend') return modal(p.win ? 'Человечество выжило' : 'Земля принадлежит зомби', `${p.win ? `Последний зомби уничтожен за ${p.days} дней. Уцелело стран: ${p.al}.` : `Последняя страна пала на ${p.days}-й день.`} Погибло ${F(p.dead * 1e6)} человек.`, [['Смотреть дальше'], ['Новая игра', menu, 'red']], p.win ? -1 : ZOM);
  if (p.type !== 'dead' && !w) return;
  if (p.type === 'join') modal('Союзник зовёт на войну', `${C[p.ally].name} просит вступить в войну. Противник: ${C[p.foe].name}, армия ${F(C[p.foe].troops * 1e3)}${C[p.foe].nukes >= 1 ? ', есть ядерное оружие' : ''}.`, [['Вступить', () => Sim.joinWar(me, w, p.s), 'red'], ['Отказать', () => { Sim.addRel(me, p.ally, -25); Sim.news('dip', `${C[me].name} отказывает союзнику: ${C[p.ally].name}`, [me, p.ally]); }, '', 'отношения упадут']], p.ally);
  else if (p.type === 'offer') modal('Предложение мира', `${C[p.foe].name} предлагает ${p.term === 'freeze' ? 'остановиться по линии фронта: каждый оставляет то, что занял' : 'вернуться к прежним границам'}.`, [['Принять', () => Sim.endWar(w, p.term, null)], ['Воевать дальше', null, 'red']], p.foe);
  else if (p.type === 'victory') { const go = t => () => Sim.endWar(w, t, p.s); modal('Враг капитулирует', `${C[p.foe].name} больше не может воевать. Условия диктуешь ты.`, [['Забрать всю страну', go('annex'), 'red', 'придётся держать её силой'], ['Забрать занятое', go('regions')], ['Сделать марионеткой', go('puppet'), '', 'будет воевать за тебя'], ['Сменить власть', go('regime'), '', 'земли вернуть, получить друга']], p.foe); }
  else if (p.type === 'ultim') modal('Ультиматум', `${p.who.map(i => C[i].name).join(', ')} требуют вывести войска. Жертва нападения: ${C[p.foe].name}. Через 5 дней они могут вступить в войну.`, [['Вывести войска', () => Sim.endWar(w, 'white', null), '', 'вернуть границы'], ['Продолжить войну', null, 'red', 'рискнуть']], p.who[0]);
  else if (p.type === 'dead') modal('Твоя страна пала', `Государство исчезло с карты ${dateS(Math.floor(S.t)).toLocaleDateString('ru')}. Можно смотреть, что будет с миром дальше.`, [['Смотреть в режиме бога', () => { me = S.me = -1; sel = -1; drawTools(); }], ['В меню', menu]], S.me);
}
// --- клики по карте ---
function pickAt(x, y) { const [a, b] = toW(x, y), X = Math.floor(a), Y = Math.floor(b); if (X < 0 || Y < 0 || X >= W || Y >= H) return [-1, -1]; const c = Y * W + X; let best = -1, bd = 1e9; const r = Math.ceil(clamp(9 / cam.z, 0, 10)); if (own[c] !== SEA && C[own[c]].cells > 360) return [c, c]; for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) { const k = c + j * W + i; if (own[k] === undefined || own[k] === SEA) continue; const d = i * i + j * j - (C[own[k]].cells < 160 ? 6 : 0) + (own[c] !== SEA && C[own[k]].cells > 360 ? 8 : 0); if (d < bd) { bd = d; best = k; } } return [c, best]; }
function tap(x, y) {
  const [c, l] = pickAt(x, y); if (!aim) { if (l >= 0 && own[l] === ZOM) return toast(`Орда. Сила ${S.z ? S.z.h.toFixed(1).replace('.', ',') : 0}. Бей ракетами: они выжигают заражение`); select(l < 0 ? -1 : own[l]); return; }
  if (aim.k === 'fav') { if (l < 0) return; S.fav = own[l]; setAim(null); drawWars(); return toast(`Болеешь за страну: ${C[S.fav].name}`); }
  if (aim.k.startsWith('d:')) { const q = aim.k.slice(2); if (q === 'zombie') { if (l < 0) return; Sim.outbreak(l, 5); setAim(null); } else if (c >= 0) { Sim[q](c); if (q === 'meteor') setAim(null); } events(); drawWars(); return; } const a = actor(), k = aim.k; if (k === 'paint') return; if (a < 0) return toast('Сначала выбери страну, которая будет действовать'); if (l < 0) return; const o = own[l];
  if (o === ZOM && k.startsWith('t:')) return toast('С зомби не договориться');
  if (k.startsWith('t:')) { const q = k.slice(2); setAim(null); act(q, a, o); return; }
  if (k === 'focus') { C[a].focus = l; if (C[a].stance === 0 && me < 0) C[a].stance = 1; toast('Главный удар назначен'); setAim(null); drawPanel(true); return; }
  if (o === a) return toast('Это своя территория'); let cell = l; if (k !== 'land') { const n = Sim.nearCity(l, clamp(14 / cam.z / U, 1.5, 5)); if (n >= 0 && own[S.cities[n].cell] === o) cell = S.cities[n].cell; }
  if (o === ZOM && k === 'land') return toast('По зомби бьют ракетами и дронами');
  const go = () => { const A = C[a]; const e = k === 'land' ? Sim.landing(a, l) : Sim.strike(a, cell, k, k === 'nuke' ? 1 : k === 'miss' ? Math.max(4, A.miss * .03) : Math.max(8, A.drones * .012)); if (e) toast(e); else { noise(.5, 1400, .05); if (k === 'land') { toast('Десант вышел. Следи за кораблями'); setAim(null); } } events(); drawTop(); }; if (o === ZOM) return go(); warAsk(a, o, go, me >= 0 ? 'regions' : undefined);
}
const ptr = new Map(); let mouse = null, moved = 0, pinch = 0, painting = false;
const paintAt = (x, y) => { const [c] = pickAt(x, y); if (c >= 0 && brush >= 0) { Sim.paint(c, Math.round(4 * U), brush); events(); } };
cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); ptr.set(e.pointerId, [e.clientX, e.clientY]); moved = ptr.size > 1 ? 99 : 0; cam.tx = null; if (aim?.k === 'paint' && ptr.size === 1) { if (brush < 0) { const [, l] = pickAt(e.clientX, e.clientY); if (l >= 0) { brush = own[l]; aim.text = `Кисть: ${C[brush].name}. Закрашивай карту`; hintAim(); moved = 99; } } else { painting = true; paintAt(e.clientX, e.clientY); } } });
cv.addEventListener('pointermove', e => {
  mouse = { x: e.clientX, y: e.clientY, t: e.pointerType === 'touch' }; const p = ptr.get(e.pointerId); if (!p) return tip(e); const dx = e.clientX - p[0], dy = e.clientY - p[1]; if (painting) { ptr.set(e.pointerId, [e.clientX, e.clientY]); return paintAt(e.clientX, e.clientY); }
  if (ptr.size === 1) { moved += Math.abs(dx) + Math.abs(dy); if (moved > 6) { cam.x -= dx / cam.z; cam.y -= dy / cam.z; fix(); } } ptr.set(e.pointerId, [e.clientX, e.clientY]); if (ptr.size === 2) { const [a, b] = [...ptr.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2; if (pinch) { cam.x -= dx / 2 / cam.z; cam.y -= dy / 2 / cam.z; zoom(d / pinch, mx, my); } pinch = d; } $('tip').hidden = true;
});
const up = e => { if (!ptr.delete(e.pointerId)) return; pinch = 0; if (painting) { painting = false; Sim.afterPaint(); events(); return; } if (e.type === 'pointerup' && moved <= 6 && playing) tap(e.clientX, e.clientY); }; cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up); cv.addEventListener('pointerleave', () => { mouse = null; $('tip').hidden = true; });
cv.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0016)), e.clientX, e.clientY); }, { passive: false });
function tip(e) { const t = $('tip'); if (!playing || e.pointerType === 'touch') return; const [, l] = pickAt(e.clientX, e.clientY); if (l < 0) { t.hidden = true; return; } const o = own[l], c = C[o], n = Sim.nearCity(l, 2.5); t.innerHTML = `<b>${c.name}</b>${legal[l] !== o ? `<br>Оккупировано. Земля страны: ${C[legal[l]].name}` : ''}${n >= 0 ? `<br>${S.cities[n].name}, ${F(S.cities[n].pop * 1e3)}` : ''}`; t.hidden = false; t.style.left = Math.min(vw - 260, e.clientX + 16) + 'px'; t.style.top = Math.min(vh - 80, e.clientY + 18) + 'px'; }

$('panel').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return; const id = sel, d = b.dataset; if (d.tab) { tab = d.tab; return drawPanel(true); } if (d.go) return select(+d.go, true); const a = d.a; if (!a) return; if (a === 'close') { sel = -1; drawPanel(true); return drawTools(); } const [k, v, t] = a.split(':');
  if (k === 'godmoney') return money(-1, id);
  if (k === 't') return setAim({ k: a, text: `${C[id].name}: нажми на страну на карте` }); if (k === 'peace') return peace(id, v, t); if (k === 'leave') { const w = S.wars.find(w => w.id == v); if (w) Sim.leave(me, w, -1); return refresh(); } if (k === 'tens') { S.tension = +v; return drawPanel(true); } if (k === 'free') { Sim.release(+v); return refresh(); }
  if (k === 'g') { const c = C[id]; if (v === 'army') { c.troops += 200; c.base += 200; c.tanks += 500; c.arty += 800; c.planes += 80; c.ad += 20; } else if (v === 'cash') c.cash += c.gdp * .3; else if (v === 'nuke') c.nukes += 20; else if (v === 'tech') c.tech = Math.min(100, c.tech + 10); else if (v === 'coup') Sim.coup(id); else if (v === 'weak') { c.stab = 4; c.exh = 70; } else if (v === 'paint') { brush = id; setAim({ k: 'paint', text: `Кисть: ${c.name}. Закрашивай карту` }); } return refresh(); }
  if (['loan', 'fix', 'rd', 'nk', 'stance', 'mob', 'auto', 'unfocus', 'push'].includes(k)) { local(k, id, v); return refresh(); } act(k, me, id);
});
$('panel').addEventListener('input', e => { const t = e.target, c = C[sel]; if (t.dataset.s) { c[t.dataset.s] = t.value / 100; if (t.dataset.s === 'mil') c.mil0 = Math.max(.002, c.mil0); $('v-' + t.dataset.s).textContent = t.value + '%'; } else if (t.dataset.p) { c.prod[t.dataset.p] = +t.value; $('v-' + t.dataset.p).textContent = t.value; } else if (t.id === 'goal') goal = t.value; });
$('panel').addEventListener('change', e => e.target.blur()); $('panel').addEventListener('pointerdown', () => panelBusy = true); addEventListener('pointerup', () => setTimeout(() => panelBusy = false, 60)); addEventListener('pointercancel', () => panelBusy = false);
$('tools').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const k = b.dataset.t; if (k === 'mode') { const m = ['flag', 'pol', 'rel', 'mil', 'eco']; mode = m[(m.indexOf(mode) + 1) % 5]; if (mode === 'rel' && actor() < 0) toast('Выбери страну, чтобы увидеть её друзей и врагов'); paintAll(); return drawTools(); } if (k === 'doom') return doom(); if (aim?.k === k) return setAim(null); if (k === 'paint') brush = sel; else if (actor() < 0) toast('Сначала выбери страну на карте'); if (k !== 'paint' && actor() < 0) return; setAim({ k, text: k === 'paint' && brush >= 0 ? `Кисть: ${C[brush].name}. Закрашивай карту` : '' }); });
const setSpeed = v => { if (v) lastSpeed = v; speed = v; drawSpeed(); };
$('speeds').addEventListener('click', e => { const b = e.target.closest('button'); if (b) setSpeed(+b.dataset.sp); });
$('sys').addEventListener('click', e => { const k = e.target.closest('button')?.dataset.sys; if (k === 'snd') { sound = !sound; drawSpeed(); } else if (k === 'menu') modal('Пауза', 'Игра сама сохраняется в этом браузере примерно раз в минуту и при выходе.', [['Продолжить'], [sound ? 'Выключить звук' : 'Включить звук', () => { sound = !sound; drawSpeed(); }], ['Сохранить', () => toast(store() ? 'Сохранено' : 'Браузер не дал сохранить')], ['Рейтинг стран', rating], ['Выйти в меню', () => { store(); menu(); }, 'red']]); });
$('meBtn').addEventListener('click', () => { if (me >= 0) select(me, true); else { sel = -1; drawPanel(true); drawTools(); } }); $('feedT').addEventListener('click', () => $('feed').classList.toggle('min'));
$('news').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const n = S.news[b.dataset.n]; goTo(n.cell >= 0 ? n.cell : n.who.length ? Sim.capCell(C[n.who[0]]) : -1, 4); });
$('wars').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.w === 'r') return rating(); if (b.dataset.w === 'z') { const a = []; for (let q = 0; q < 4000; q++) { const i = ALAND[Math.random() * ALAND.length | 0]; if (own[i] === ZOM) a.push(i); } return goTo(a[0] ?? Sim.capCell(C[ZOM]), 4); } const w = S.wars.find(w => w.id == b.dataset.w); if (!w) return; for (let q = 0, s = Math.random() * Sim.frontN | 0; q < Sim.frontN; q++) { const i = Sim.frontCell((q + s) % Sim.frontN), o = own[i], a = Sim.frontAtk((q + s) % Sim.frontN); if (w.a.includes(o) && w.b.includes(a) || w.b.includes(o) && w.a.includes(a)) return goTo(i, 6); } goTo(Sim.capCell(C[w.b[0]]), 4); });
addEventListener('keydown', e => { if (!playing || /INPUT|SELECT/.test(e.target.tagName)) return; if (!$('modal').hidden) return; const k = e.key; if (k === ' ') { e.preventDefault(); setSpeed(speed ? 0 : lastSpeed); } else if (k === '1' || k === '2' || k === '3') setSpeed([1, 3, 10][k - 1]); else if (k === 'Escape') { if (aim) setAim(null); else { sel = -1; drawPanel(true); } } else if (k === '+' || k === '=') zoom(1.3, vw / 2, vh / 2); else if (k === '-') zoom(.77, vw / 2, vh / 2); else if (k.startsWith('Arrow') && e.target === cv) { cam.x += (k === 'ArrowRight') * 60 / cam.z - (k === 'ArrowLeft') * 60 / cam.z; cam.y += (k === 'ArrowDown') * 60 / cam.z - (k === 'ArrowUp') * 60 / cam.z; fix(); } });
addEventListener('resize', resize); addEventListener('pagehide', () => playing && store()); document.addEventListener('visibilitychange', () => { if (document.hidden) { if (playing) store(); } else healAll(); }); addEventListener('pageshow', healAll); addEventListener('focus', healAll); cv.addEventListener('contextrestored', healAll);

// ---------- старт ----------
function begin() { playing = true; acc = 0; sel = -1; aim = null; $('start').hidden = true; for (const i of ['top', 'feed', 'tools']) $(i).hidden = false; hot = []; fx = []; units.clear(); events(); buildFrames(); paintAll(); setSpeed(S.z || S.mode ? 3 : 1); hintAim(); drawTop(); drawWars(); drawNews(); drawTools(); if (me >= 0) { tab = 'info'; select(me, true); if (vw < 700) { sel = -1; drawPanel(true); } } else { drawPanel(true); toast('Нажми на любую страну и управляй ею'); } }
function start(id) { try { ac ||= new AudioContext(); ac.resume(); } catch { } Sim.init({ tension: +$('tens').value, aiNukes: $('nk').checked, mode: scen === 'royale' ? 'royale' : '' }); S = Sim.S; C = Sim.C; me = S.me = id; cardT = 25; mode = 'flag'; if (id >= 0) C[id].auto = true; cam.tx = null; cam.x = W * .53; cam.y = H * .35; cam.z = Math.max(vw / W, vh / H); fix(); if (scen === 'ww3') Sim.worldWar(); if (scen === 'zombie') { const c = S.cities.filter(c => c.pop > 1500 && c.o !== id); Sim.outbreak(c[Math.random() * c.length | 0].cell, 6); } const zc = S.z && S.news.find(n => n.kind === 'zombie'); begin(); if (zc && id < 0) goTo(zc.cell, 4);
  if (scen === 'royale') { if (id < 0) setAim({ k: 'fav', text: 'Королевская битва! Нажми на страну, за которую болеешь' }); else toast('Королевская битва: останется одна страна. Захвати всех'); } }
function demo() { Sim.init({ tension: 3 }); S = Sim.S; C = Sim.C; const ix = Sim.ix; Sim.declare(ix.IND, ix.PAK, 'regions'); Sim.declare(ix.ETH, ix.ERI, 'annex'); Sim.declare(ix.BRA, ix.ARG, 'regions'); Sim.declare(ix.DZA, ix.MAR, 'regions'); }
function menu() {
  playing = false; me = -1; sel = -1; aim = null; mode = 'flag'; for (const i of ['top', 'feed', 'tools', 'panel', 'wars', 'hint', 'tip', 'modal']) $(i).hidden = true; document.body.classList.remove('pan'); $('start').hidden = false; demo(); cam.tx = null; cam.x = W / 2; cam.y = H * .4; cam.z = Math.max(vw / W, vh / H); fix(); units.clear(); events(); buildFrames(); paintAll();
  const s = saved(); $('modes').innerHTML = (s ? `<button data-m="load" class="red">Продолжить<small>${s.me >= 0 ? C[s.me].name : 'Режим бога'}</small></button>` : '') + `<button data-m="god">Режим бога<small>Управляй всеми, рисуй границы, стравливай страны</small></button><button data-m="rnd">Случайная страна<small>Как повезёт</small></button>`; scens(); grid();
}
const SCEN = [['', 'Обычный мир', 'политика, союзы, войны'], ['zombie', 'Зомби', 'вирус жрёт планету, успей до лекарства'], ['royale', 'Королевская битва', 'все против всех, останется один'], ['ww3', 'Третья мировая', 'Запад против Востока с первого дня']];
function scens() { $('scen').innerHTML = SCEN.map(([k, t, d]) => `<button data-k="${k}" class="${scen === k ? 'on' : ''}">${t}<small>${d}</small></button>`).join(''); }
$('scen').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { scen = b.dataset.k; scens(); } });
function grid() { const q = $('q').value.trim().toLowerCase(); $('grid').innerHTML = C.slice().sort((a, b) => b.pw - a.pw).filter(c => c.id !== ZOM && c.name.toLowerCase().includes(q)).map(c => `<button data-c="${c.id}">${flag(c.id)}<span>${c.name}</span></button>`).join('') || '<p>Такой страны нет</p>'; }
$('q').addEventListener('input', grid); $('grid').addEventListener('click', e => { const b = e.target.closest('button'); if (b) start(+b.dataset.c); });
$('modes').addEventListener('click', e => { const k = e.target.closest('button')?.dataset.m; if (k === 'god') start(-1); else if (k === 'rnd') start(Math.random() * ZOM | 0); else if (k === 'load') { try { resume(saved()); } catch { toast('Сохранение не открылось'); } } });
async function boot(d) { await loadFlags(); $('cnt').textContent = ZOM; resize(); drawSpeed(); menu(); buildSea(); paintAll(true); if (d?.save) try { resume(d); } catch { } last = performance.now(); requestAnimationFrame(loop); }
window.claude?.hot?.snapshot?.(() => playing ? pack2() : {}); if (window.claude?.hot?.ready) window.claude.hot.ready(boot); else boot(window.claude?.hot?.data);
window.PW = { lose() { for (const t of pool) t.c.width = TS; ov.width = OW; for (const c of [...sprC.values(), ...lab.values()]) c.width = c.width; }, // имитация потери памяти на iOS
  get cam() { return cam; }, get S() { return S; }, goTo, select, setSpeed, start, act, ix: Sim.ix };
}
