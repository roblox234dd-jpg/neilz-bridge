// Ядро симуляции. Без DOM: работает и в браузере, и в node (tools/test-sim.js).
// Один шаг step() = 6 часов, четыре шага = сутки.
const Sim = (() => {
  const D = typeof DATA !== 'undefined' ? DATA : require('./data.js');
  if (D.countries.at(-1)[0] !== 'ZOM') D.countries.push(['ZOM', 'Зомби', .001, 'Zombie', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 'N', 0]); // особая «страна»: не живёт, а заражает
  const { W, H } = D, N = W * H, SEA = 255, NC = D.countries.length, Q = 256, ZOM = NC - 1;
  const U = W / 1600, A2 = U * U; // баланс настроен на сетке 1600: длины умножаем на U, площади на A2
  const b64 = s => typeof atob === 'function' ? Uint8Array.from(atob(s), c => c.charCodeAt(0)) : new Uint8Array(Buffer.from(s, 'base64'));
  const unrle = (s, out) => { const b = b64(s); let p = 0; for (let i = 0; i < b.length;) { const v = b[i++]; let n = 0, sh = 0, c; do { c = b[i++]; n += (c & 127) * 2 ** sh; sh += 7; } while (c > 127); out.fill(v, p, p += n); } return out; };
  const rle = a => { let s = ''; for (let i = 0; i < a.length;) { let n = 1; while (i + n < a.length && a[i + n] === a[i]) n++; s += String.fromCharCode(a[i]); let v = n; while (v > 127) { s += String.fromCharCode(v & 127 | 128); v = Math.floor(v / 128); } s += String.fromCharCode(v); i += n; } return typeof btoa === 'function' ? btoa(s) : Buffer.from(s, 'binary').toString('base64'); };

  const orig = unrle(D.own, new Uint8Array(N)), ter = unrle(D.ter, new Uint8Array(N));
  const own = new Uint8Array(N), legal = new Uint8Array(N), rad = new Uint8Array(N);
  const rel = new Int8Array(Q * Q), ally = new Uint8Array(Q * Q), eq = new Uint8Array(Q * Q), fr = new Uint8Array(Q * Q);
  const land = []; for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) if (orig[y * W + x] !== SEA) land.push(y * W + x);
  const LAND = Int32Array.from(land), ALL = []; for (let i = 0; i < N; i++) if (orig[i] !== SEA) ALL.push(i); const ALAND = Int32Array.from(ALL); ALL.length = 0;
  const COAST = LAND.filter(i => orig[i + 1] === SEA || orig[i - 1] === SEA || orig[i + W] === SEA || orig[i - W] === SEA); // береговая линия не меняется
  const cityIx = new Int16Array(N), isEdge = i => { const x = i % W, y = i / W | 0; return x < 1 || y < 1 || x > W - 2 || y > H - 2; };
  const mil = l => 1.25 * Math.log(Math.tan(Math.PI / 4 + .4 * l * Math.PI / 180)), KY = W / (2 * Math.PI), yT = mil(D.TOP);
  const LAT = Float32Array.from({ length: H }, (_, y) => 2.5 * (Math.atan(Math.exp(.8 * (yT - (y + .5) / KY))) - Math.PI / 4) * 180 / Math.PI);
  const cosL = LAT.map(l => Math.cos(l * Math.PI / 180));
  const cellOf = (lon, lat) => { let v = lon - D.LON0; if (v < 0) v += 360; return Math.floor((yT - mil(lat)) * KY) * W + Math.floor(v / 360 * W); };
  const km = (i, j) => { const a = LAT[i / W | 0] * Math.PI / 180, b = LAT[j / W | 0] * Math.PI / 180, dl = (i % W - j % W) / W * 2 * Math.PI, s = Math.sin((a - b) / 2) ** 2 + Math.cos(a) * Math.cos(b) * Math.sin(dl / 2) ** 2; return 12742 * Math.asin(Math.min(1, Math.sqrt(s))); };
  const clamp = (v, a, b) => v < a ? a : v > b ? b : v, R = Math.random, rnd = (a, b) => a + R() * (b - a), pick = a => a[R() * a.length | 0];

  const NATO = 'USA CAN GBR FRA DEU ITA ESP PRT NLD BEL LUX DNK NOR ISL POL CZE SVK HUN ROU BGR HRV SVN ALB MNE MKD GRC TUR EST LVA LTU FIN SWE'.split(' ');
  const ALLIANCES = [['НАТО', NATO, 93], ['ОДКБ', 'RUS BLR KAZ KGZ TJK'.split(' '), 60], ['Совет Залива', 'SAU ARE QAT KWT BHR OMN'.split(' '), 60], ['Альянс Сахеля', 'MLI BFA NER'.split(' '), 85], ['ЕС', 'IRL AUT CYP MLT FRA DEU ITA ESP POL GRC'.split(' '), 45], ['АНЗЮС', 'USA AUS NZL'.split(' '), 85], ['АУКУС', 'USA AUS GBR'.split(' '), 75]];
  const PACTS = 'RUS PRK 85|RUS BLR 95|CHN PRK 65|USA JPN 95|USA KOR 95|USA PHL 85|USA TWN 60|USA ISR 65|SAU PAK 60|TUR AZE 80|TUR SOM 40|JPN AUS 40|JPN PHL 35|GBR FRA 95|GRC CYP 85|FRA ARE 45|USA SAU 40|USA QAT 45|USA KWT 55|USA BHR 55|USA JOR 40|IRN YEM 45|IRN LBN 40|RWA CAF 40|EGY SOM 30|GBR SGP 45|AUS SGP 45|AUS MYS 40|AUS PNG 70|USA PAN 70|USA CRI 60|USA MHL 95|USA FSM 95|USA PLW 95|GBR BLZ 60|IND BTN 80|ZAF LSO 50|ZAF SWZ 50|ITA SMR 95|ITA VAT 99|FRA MCO 99|FRA AND 95|ESP AND 90|CHE LIE 95|USA CAN 97|ALB KOS 70|GBR UKR 15|POL UKR 15|ROU MDA 80';
  const FOES = 'RUS UKR -95|IND PAK -78|ISR IRN -95|KOR PRK -85|CHN TWN -80|ARM AZE -60|GRC TUR -25|CYP TUR -55|ETH ERI -60|DZA MAR -65|SRB KOS -80|VEN GUY -65|COD RWA -75|SDN SDS -40|EGY ETH -45|SAU IRN -45|YEM SAU -60|YEM ISR -85|IND CHN -30|THA KHM -65|AFG PAK -60|USA IRN -88|USA VEN -60|USA CUB -55|USA PRK -80|BOL CHL -25|ISR LBN -70|ISR SYR -65|ISR PSX -90|JPN CHN -40|JPN RUS -50|VNM CHN -20|PHL CHN -45|JPN PRK -80|COL VEN -35|MAR SAH -85|IRQ TUR -15|SYR TUR 10|GEO RUS -60|MDA RUS -45|SDN ARE -45|SDN TCD -35|SOM ETH -30|GBR ARG -30|SRB HRV -20|SRB ALB -40|TJK KGZ -20|TJK AFG -35|UZB AFG -5|USA CHN -45|MLI DZA -30|BDI RWA -55|UGA RWA -20|KGZ UZB 15|IRN AZE -25|IRN ARE -35|POL BLR -60|LTU BLR -60|UKR BLR -60|LVA BLR -50|SRB BIH -25|HUN UKR -20';
  const FRIENDS = 'CHN RUS 55|RUS IRN 50|CHN PAK 75|IND RUS 50|IND USA 25|CHN IRN 40|RUS SRB 45|CHN SRB 40|RUS SYR 5|TUR PAK 60|TUR QAT 65|SAU EGY 60|ARE EGY 60|USA UKR 45|USA ISR 85|IND ISR 45|RUS CUB 60|RUS VEN 60|CHN VEN 45|CUB VEN 80|NIC VEN 65|BRA ARG 25|RUS MLI 60|RUS NER 55|RUS BFA 60|CHN KHM 65|CHN MMR 50|CHN LAO 60|IND BTN 80|IND ARM 45|FRA ARM 55|IRN ARM 35|JPN KOR 25|JPN TWN 55|FRA GRC 70|TUR AZE 95|USA EGY 40|USA JOR 60|USA ARG 55|EGY PSX 60|QAT PSX 60|TUR PSX 55|DZA PSX 60|ETH IND 30|KAZ CHN 45|USA IND 25|UKR MDA 55|ROU MDA 80|UKR POL 60|UKR ROU 50';

  let S, C, ix = {}, ev = [], nbr = [], warOn = new Uint8Array(Q);
  D.countries.forEach((c, i) => ix[c[0]] = i);
  const pairs = s => s.split('|').map(l => { const [a, b, v] = l.split(' '); return [ix[a], ix[b], +v]; });
  const setRel = (a, b, v) => { v = clamp(Math.round(v), -100, 100); rel[a * Q + b] = rel[b * Q + a] = v; };
  const addRel = (a, b, d) => { if (a !== b) setRel(a, b, rel[a * Q + b] + d); };
  const getRel = (a, b) => rel[a * Q + b];
  const setAlly = (a, b, v) => ally[a * Q + b] = ally[b * Q + a] = v;
  const techM = c => Math.pow(c.tech / 60, 1.3);
  const capCell = c => S.cities[c.cap].cell;

  function news(kind, text, who = [], cell = -1) { const n = { d: Math.floor(S.t), kind, text, who, cell }; S.news.unshift(n); if (S.news.length > 160) S.news.length = 160; ev.push({ k: 'news', n }); }

  function mk(r, id) {
    const [code, name, pop, region, troops, reserve, tanks, arty, planes, ships, ad, miss, drones, nukes, tech, milp, gdp0, bloc, aggr] = r, m = milp / 100, gdp = Math.max(gdp0, .02, pop * .3);
    return { id, code, name, pop, pop0: pop, region, troops, base: troops, reserve, tanks, arty, planes, ships, ad, miss, drones, nukes, tech, gdp, gdp0: gdp, bloc, aggr, cash: gdp * .04, debt: gdp * .5, tax: clamp(0.235 + m, .1, .6), mil: m, mil0: m, soc: .22, stab: clamp(45 + tech * .4 - (m > .1 ? 8 : 0), 25, 85), exh: 0, mob: 0, stance: 1, auto: true, focus: -1, prod: { tanks: 2, arty: 3, planes: 2, ships: 1, ad: 2, miss: 3, drones: 3 }, alive: code !== 'ZOM', cap: 0, lord: -1, dead: 0, civ: 0, ref: 0, cool: 0, cells: 0, core: 0, legal: 0, capLost: false, econ: 1, sancF: 0, pw: 0, nk: 0, today: 0, out: false };
  }
  function init(opt = {}) {
    own.set(orig); legal.set(orig); rad.fill(0); radL = []; rel.fill(0); ally.fill(0); ev = [];
    S = { t: 0, me: -1, tension: opt.tension ?? 1, aiNukes: opt.aiNukes ?? true, wars: [], wid: 1, flights: [], fid: 1, sched: [], news: [], prompts: [], occ: [], sanc: {}, truce: {}, fronts: {}, nukes: 0, dead: 0, civ: 0, phase: 0, mode: opt.mode || '', z: null, fav: -1 };
    C = S.c = D.countries.map(mk); zFull = true;

    S.cities = D.cities.map(([name, c, x, y, pop, cap], i) => { if (cap) C[c].cap = i; return { name, o: c, cell: y * W + x, pop, hp: 1, cap }; });
    indexCities(); recount();
    const F = { W: { W: 62, R: -50, C: -22, I: -45, G: 25, S: 25, T: 25, N: 12 }, R: { R: 60, C: 45, I: 45, S: 5, G: 10, T: 10, N: 12 }, C: { C: 55, I: 30, N: 15, G: 20, S: 10, T: 10 }, I: { I: 70, G: -25, S: -40, N: 5, T: 5 }, G: { G: 65, S: 45, T: 25, N: 12 }, S: { S: 35, N: 8, T: 5 }, T: { T: 60, N: 12 }, N: { N: 12 } };
    for (let a = 0; a < NC; a++) for (let b = a + 1; b < NC; b++) { const A = C[a], B = C[b]; let v = (F[A.bloc][B.bloc] ?? F[B.bloc][A.bloc] ?? 5); if (A.region === B.region && v < 40 && v > 0) v += 10; setRel(a, b, v + rnd(-7, 7)); }
    for (const [a, b, v] of [...pairs(FRIENDS), ...pairs(FOES)]) setRel(a, b, v);
    for (const [, m, p] of ALLIANCES) for (const a of m) for (const b of m) if (a !== b) { const i = ix[a], j = ix[b]; setAlly(i, j, Math.max(ally[i * Q + j], p)); if (rel[i * Q + j] < 30 && !(a + b === 'GRCTUR' || a + b === 'TURGRC')) setRel(i, j, 40); }
    for (const [a, b, p] of pairs(PACTS)) { setAlly(a, b, Math.max(p, ally[a * Q + b])); if (rel[a * Q + b] < 40) setRel(a, b, p > 30 ? 55 : 40); }
    if (S.mode === 'royale') for (const c of C) { ally.fill(0); c.aggr = 7; c.ships = Math.max(3, c.ships); c.planes = Math.max(20, c.planes); c.troops = Math.max(c.troops, 3); c.base = Math.max(c.base, 3); } // каждый сам за себя
    rebuild(); neighbors(); for (const c of C) c.pw = power(c); buildSea();
    news('inner', 'На планете пока мир. Надолго ли?'); ev.push({ k: 'full' });
    return S;
  }
  function indexCities() { cityIx.fill(-1); S.cities.forEach((c, i) => cityIx[c.cell] = i); }
  function recount() { for (const c of C) c.cells = c.core = c.legal = 0; for (const i of ALAND) { const o = own[i]; C[o].cells++; C[legal[i]].legal++; if (o === legal[i]) C[o].core++; } bFull = true; }
  function neighbors() { const s = C.map(() => new Set()); for (const i of LAND) { const o = legal[i], a = legal[i + 1], b = legal[i + W]; if (a !== o && a !== SEA) { s[o].add(a); s[a].add(o); } if (b !== o && b !== SEA) { s[o].add(b); s[b].add(o); } } nbr = s.map(x => [...x]); }
  function rebuild() {
    eq.fill(0); fr.fill(0); warOn.fill(0); bFull = true;
    for (const w of S.wars) { for (const a of w.a) for (const b of w.b) { eq[a * Q + b] = eq[b * Q + a] = 1; warOn[a] = warOn[b] = 1; } for (const s of [w.a, w.b]) for (const a of s) for (const b of s) if (a !== b) fr[a * Q + b] = 1; }
    for (const k in S.fronts) { const [a, b] = k.split('_'); if (!eq[a * Q + +b]) delete S.fronts[k]; }
  }
  const warsOf = id => S.wars.filter(w => w.a.includes(id) || w.b.includes(id));
  const foes = id => { const r = []; for (let j = 0; j < NC; j++) if (eq[id * Q + j]) r.push(j); return r; };
  const force = c => Math.min(c.troops, c.base + c.reserve) + Math.max(0, c.troops - c.base - c.reserve) * .55 + c.tanks * .04 + c.arty * .04 + c.planes * .15 + Math.min(c.drones, 60000) * .002;
  const power = c => c.alive ? force(c) * techM(c) * (.65 + c.stab / 200 - c.exh * .0025) * (c.debt > c.gdp * 2.5 ? .8 : 1) : 0;
  const expCap = c => 6 + c.ships * 1.5 + c.planes * .05;
  const lost = c => c.legal ? 1 - c.core / c.legal : 1;
  const mainland = c => own[capCell(c)] === c.id;

  // ---------- связность: котлы и плацдармы ----------
  // Считаем на сетке вдвое грубее: вчетверо меньше работы, а котлы видны так же
  const CW = W >> 1, CH = H >> 1, comp = new Int32Array(CW * CH), D4 = [-1, 1, -W, W], C4 = [-1, 1, -CW, CW], edge = new Uint8Array(N); let compF = [1];
  for (let i = 0; i < N; i++) if (isEdge(i)) edge[i] = 1;
  const rep = k => (k / CW | 0) * 2 * W + k % CW * 2, BL = Int32Array.from((function* () { for (let y = 1; y < CH - 1; y++) for (let x = 1; x < CW - 1; x++) if (orig[y * 2 * W + x * 2] !== SEA) yield y * CW + x; })()), stack = new Int32Array(BL.length);
  function compAt(i, o) { const k = (i / W >> 1) * CW + (i % W >> 1); if (own[rep(k)] === o) return comp[k]; for (let d = 0; d < 4; d++) if (own[rep(k + C4[d])] === o) return comp[k + C4[d]]; return 0; }
  function components() {
    comp.fill(0); compF = [1]; const info = [null]; let id = 0;
    for (let q = 0; q < BL.length; q++) {
      const s = BL[q], o = own[rep(s)]; if (!warOn[o] || comp[s]) continue;
      id++; let sp = 0, n = 0, coast = false, core = 0, foe = -1; stack[sp++] = s; comp[s] = id;
      while (sp) {
        const k = stack[--sp], x = k % CW, y = k / CW | 0, i = y * 2 * W + x * 2, oi = own[i]; n++; if (legal[i] === oi) core++; if (x < 1 || y < 1 || x > CW - 2 || y > CH - 2) continue;
        for (let d = 0; d < 4; d++) {
          const j = k + C4[d], oj = own[i + D4[d] * 2]; if (oj === SEA) { coast = true; continue; } if (comp[j]) continue;
          if (oj === oi || fr[oi * Q + oj]) { comp[j] = id; stack[sp++] = j; } else if (eq[oi * Q + oj]) foe = oj; else if (rel[oi * Q + oj] > 55) coast = true;
        }
      }
      info.push([C[o], n, core, coast, foe]);
    }
    const caps = new Set(); for (const c of C) if (c.alive && warOn[c.id] && mainland(c)) caps.add(compAt(capCell(c), c.id));
    for (let k = 1; k <= id; k++) { const [c, n, core, coast] = info[k]; compF[k] = caps.has(k) ? 1 : core > n * .6 && core > c.legal * .03 ? .85 : coast ? .85 * Math.min(1, expCap(c) * 1.3 / (c.troops + 1)) + (core > n * .5 ? .2 : 0) : .18; }
    const lost = new Uint8Array(id + 1); let any = 0; for (let k = 1; k <= id; k++) { const [c, n, , coast, foe] = info[k]; if (foe >= 0 && !caps.has(k) && n * 12 < c.cells && n < (coast ? 12 : 90)) { lost[k] = 1; any = 1; } }
    if (any) for (let q = 0; q < BL.length; q++) { const k = comp[BL[q]]; if (!lost[k]) continue; const i = rep(BL[q]), e = info[k][4]; for (const j of [i, i + 1, i + W, i + W + 1]) if (own[j] !== SEA && eq[e * Q + own[j]]) flip(j, e); }
  }

  // ---------- фронт ----------
  const fc = new Int32Array(200000), fa = new Uint8Array(200000), fn = new Uint8Array(200000); let nF = 0;
// Кандидаты в линию фронта: полный проход по суше нужен только при смене войн, дальше список живёт за счёт touch()
  const bl = new Int32Array(ALAND.length), inB = new Uint8Array(N); let nB = 0, bFull = true;
  const touch = i => { if (!inB[i] && own[i] !== SEA && !edge[i]) { inB[i] = 1; bl[nB++] = i; } };
  const plen = new Int32Array(Q * Q), pref = new Array(Q * Q), pks = new Int32Array(Q * Q);
  const frontKey = (a, b) => a < b ? a + '_' + b : b + '_' + a;
  function noise(x, y, t, s) { return Math.sin(x * .11 + s * 1.7 + t * .06) * Math.sin(y * .13 - s * 2.3 + t * .045) + .5 * Math.sin((x + y) * .27 + t * .11 + s) + .35 * Math.sin((x - y) * .5 - t * .17 + s * 3); }
  function front() {
    nF = 0; const L = {}; let np = 0;
    if (bFull) { bFull = false; for (let q = 0; q < nB; q++) inB[bl[q]] = 0; nB = 0; for (let q = 0; q < LAND.length; q++) { const i = LAND[q], o = own[i]; if (!warOn[o]) continue; const r = o * Q; if (eq[r + own[i - 1]] | eq[r + own[i + 1]] | eq[r + own[i - W]] | eq[r + own[i + W]]) { inB[i] = 1; bl[nB++] = i; } } }
    for (let q = 0; q < nB; q++) {
      const i = bl[q], o = own[i], r = o * Q, a = own[i - 1], b = own[i + 1], c = own[i - W], d = own[i + W];
      const ea = eq[r + a], eb = eq[r + b], ec = eq[r + c], ed = eq[r + d], n = ea + eb + ec + ed; if (!n) { inB[i] = 0; bl[q--] = bl[--nB]; continue; }
      const e = n > 1 && R() < .5 ? (ed ? d : ec ? c : eb ? b : a) : ea ? a : eb ? b : ec ? c : d;
      if (nF >= fc.length) break; fc[nF] = i; fa[nF] = e; fn[nF++] = n; if (!plen[r + e]++) pks[np++] = r + e;
    }
    for (let q = 0; q < np; q++) { const p = pks[q], o = p >> 8, e = p & 255, f = L[frontKey(o, e)] ||= { a: Math.min(o, e), b: Math.max(o, e), la: 0, lb: 0 }; if (o === f.a) f.la = plen[p]; else f.lb = plen[p]; plen[p] = 0; }
    for (const k in S.fronts) if (!L[k]) { S.fronts[k].idle = (S.fronts[k].idle || 0) + 1; S.fronts[k].len = 0; if (S.fronts[k].idle > 60) delete S.fronts[k]; }
    const by = {};
    for (const k in L) { const f = S.fronts[k] ||= { a: L[k].a, b: L[k].b, fort: 0, mv: 0, pa: 0, pb: 0 }; f.la = L[k].la; f.lb = L[k].lb; f.len = Math.max(f.la, f.lb); f.idle = 0; f.slow = 1; f.slowBy = -1; f.pa = f.pb = f.ea = f.eb = 0; f.sup = []; pref[f.a * Q + f.b] = pref[f.b * Q + f.a] = f; (by[f.a] ||= []).push(f); (by[f.b] ||= []).push(f); }
    for (const w of S.wars) if (w.sh > .6) { const f = pref[w.a[0] * Q + w.b[0]]; if (f && f.len) { f.slow = 1 - .7 * w.sh; f.slowBy = w.a[0]; } } // на непонятную войну армия идёт неохотно
    for (const id in by) { // распределение армии по фронтам
      const c = C[id], fs = by[id]; let sum = 0; for (const f of fs) { const en = C[f.a == id ? f.b : f.a]; f._w = Math.pow(f.len, .4) * Math.pow(en.pw + 1 + c.pw * .01, .75); sum += f._w; }
      for (const f of fs) { const s = f._w / sum * .85; if (f.a == id) { f.pa += c.pw * s; f.ea = s; } else { f.pb += c.pw * s; f.eb = s; } }
    }
    for (const w of S.wars) for (const [side, en] of [[w.a, w.b], [w.b, w.a]]) for (const z of side) { // экспедиционные корпуса союзников без своего фронта
      const c = C[z]; if (by[z] || c.out || c.troops < .3) continue;
      const fs = Object.values(S.fronts).filter(f => f.len && (side.includes(f.a) && en.includes(f.b) || side.includes(f.b) && en.includes(f.a))); if (!fs.length) continue;
      const near = nbr[z].some(n => side.includes(n)), sh = Math.min(.5, (near ? c.troops * .5 : expCap(c)) / (c.troops + .1)) / fs.length;
      for (const f of fs) { f.sup.push([z, sh]); if (side.includes(f.a)) f.pa += c.pw * sh; else f.pb += c.pw * sh; }
    }
    const t = S.t, st = [.6, 1, 1.22], sd = [1.22, 1, .88]; let flips = 0;
    for (let q = 0; q < nF; q++) {
      const i = fc[q], o = own[i], e = fa[q]; if (!eq[o * Q + e]) continue;
      if (fn[q] === 4 || fn[q] === 3 && R() < .4) { flip(i, e); continue; } // одиночные клетки в окружении не держатся
      const f = pref[o * Q + e]; if (!f || !f.len) continue;
      const pe = f.a === e ? f.pa : f.pb, po = f.a === e ? f.pb : f.pa, E = C[e], O = C[o], x = i % W, y = i / W | 0;
      let ne = i; for (let k = 0; k < 4; k++) if (own[i + D4[k]] === e) ne = i + D4[k];
      const tr = ter[i] & 7, tf = tr === 3 ? 2.1 : tr === 2 ? 1.6 : tr === 1 ? 1.25 : tr === 5 ? 1.15 : tr === 4 ? .95 : 1, city = cityIx[i] >= 0 ? 1.7 : 1;
      let foc = 1; if (E.focus >= 0) { const d = Math.hypot(E.focus % W - x, (E.focus / W | 0) - y) / U; foc = d < 45 ? 1.45 - d * .008 : .88; }
      if (O.focus >= 0 && O.stance === 0) { const d = Math.hypot(O.focus % W - x, (O.focus / W | 0) - y) / U; if (d < 30) foc /= 1.3; }
      const war = E._sh > S.t ? 1 + (E._sh - S.t) / 30 * .5 : 1, nz = 1 + .3 * noise(x / U, y / U, t, e + o * .37);
      const r = pe * (compF[compAt(ne, e)] ?? 1) * st[E.stance] * foc * war * Math.max(.3, nz) / ((po + .15) * (1 - .55 * Math.min(1, lost(O))) * (compF[compAt(i, o)] ?? 1) * sd[O.stance] * 1.35 * tf * (ter[i] & 8 ? 1.3 : 1) * city * (1 + f.fort));
      if (r <= 1) continue;
      const dens = po * U / f.len, spd = U * Math.min(1, .21 * Math.pow(Math.min(r, 9) - 1, 1.5)) / (1 + dens * .5) / Math.max(.35, cosL[y]) * (rad[i] ? .4 : 1) * (f.slowBy === e ? f.slow : 1) * (S.mode === 'royale' ? 2.2 : 1) * ((compF[compAt(i, o)] ?? 1) < .2 ? 3 : 1);
      if (R() < spd * .25 * (.35 + .4 * fn[q])) { flip(i, e); f.mv++; flips++; }
    }
    return flips;
  }
  // земля, взятая слабым союзником рядом с лидером коалиции, достаётся лидеру
  function leadOf(e, o) { for (const w of S.wars) { if (w.a.includes(e) && w.b.includes(o)) return w.a[0]; if (w.b.includes(e) && w.a.includes(o)) return w.b[0]; } return e; }
  function fixCap(c) { // если своих городов не осталось, правительство переезжает
    const id = c.id, h = homeCap(id); if (h >= 0 && legal[S.cities[h].cell] === id && own[S.cities[h].cell] === id) { c.cap = h; c.capLost = false; return; }
    if (own[capCell(c)] === id) return; let b = -1; S.cities.forEach((q, j) => { if (own[q.cell] === id && (b < 0 || q.pop > S.cities[b].pop)) b = j; });
    if (b < 0) { let i = LAND.find(i => own[i] === id && own[i + 1] === id && own[i - 1] === id && own[i + W] === id && own[i - W] === id); if (i === undefined) i = own.indexOf(id); if (i < 0) return; b = S.cities.push({ name: 'Временная столица', o: id, cell: i, pop: 20, hp: 1, cap: 0 }) - 1; cityIx[i] = b; } c.cap = b;
  }
  function flip(i, e) {
    const o = own[i], l = legal[i], O = C[o]; let n = e;
    if (l !== o && l !== e && C[l].alive && (fr[e * Q + l])) n = l; else if (l !== e) { const ld = leadOf(e, o); if (ld !== e && C[ld].pw > C[e].pw * 3 && nbr[ld].includes(e)) n = ld; }
    if (l === o) O.core--; O.cells--; own[i] = n; C[n].cells++; touch(i); touch(i - 1); touch(i + 1); touch(i - W); touch(i + W); if (l === n) C[n].core++;
    const loss = O.troops * .3 / (O.cells + 40 * A2); O.troops -= loss; O.dead += loss * 1e3 * .25; S.dead += loss * 1e3 * .25;
    for (const k of ['tanks', 'arty', 'ad']) O[k] *= 1 - .3 / (O.cells + 60 * A2);
    ev.push({ k: 'flip', i });
    const ct = cityIx[i]; if (ct >= 0) cityFell(ct, o, n);
  }
  function cityFell(ct, o, n) {
    const c = S.cities[ct], O = C[o];
    if (O.cap === ct) {
      O.capLost = true; O.stab = Math.max(0, O.stab - 14); O.exh = Math.min(100, O.exh + 10); C[n].stab = Math.min(95, C[n].stab + 5);
      news('city', `Столица пала: ${c.name}. Город под контролем: ${C[n].name}`, [n, o], c.cell);
      const alt = S.cities.map((q, j) => j).filter(j => own[S.cities[j].cell] === o && legal[S.cities[j].cell] === o).sort((a, b) => S.cities[b].pop - S.cities[a].pop)[0]; if (alt !== undefined) O.cap = alt;
    } else if (legal[c.cell] === n) news('city', `${c.name} снова под контролем: ${C[n].name}`, [n, o], c.cell);
    else if (c.pop > 60) news('city', `${c.name}: город взят, ${C[n].name}`, [n, o], c.cell);
    ev.push({ k: 'boom', cell: c.cell, r: 2 });
    if (c.o === n && c.cap) { C[n].cap = ct; C[n].capLost = false; }
  }
  const homeCap = id => S.cities.findIndex(c => c.o === id && c.cap);

  // ---------- потери ----------
  function casualties() {
    for (const c of C) c.today = 0;
    const hit = (c, sh, r) => { const k = clamp(c.troops * sh * r, 0, c.troops * .06); c.troops -= k; const d = k * 1e3; c.today += d * .35; c.dead += d * .35; S.dead += d * .35; const m = 1 - Math.min(.05, r * sh * 1.1); c.tanks *= m; c.arty *= m; c.planes *= 1 - Math.min(.03, r * sh * .5); c.drones *= 1 - Math.min(.05, r * 3); return d * .35; };
    for (const k in S.fronts) {
      const f = S.fronts[k]; if (!f.len) continue; const A = C[f.a], B = C[f.b], act = [.45, 1, 1.5], I = Math.max(act[A.stance], act[B.stance]) * (1 / (1 + f.fort * .4));
      const q = clamp((f.pb + .1) / (f.pa + .1), .12, 12), base = .0015 * I * (1 + Math.min(1, f.mv / U / (f.len + 5)));
      let da = hit(A, f.ea, base * Math.pow(q, .8) * (A.stance === 2 ? 1.25 : 1)), db = hit(B, f.eb, base * Math.pow(1 / q, .8) * (B.stance === 2 ? 1.25 : 1));
      for (const [z, sh] of f.sup) { const onA = fr[z * Q + f.a] && eq[z * Q + f.b], d = hit(C[z], sh, base * Math.pow(onA ? q : 1 / q, .8)); if (onA) da += d; else db += d; }
      f.da = (f.da || 0) + da; f.db = (f.db || 0) + db;
      const w = S.wars.find(w => w.a.includes(f.a) && w.b.includes(f.b) || w.a.includes(f.b) && w.b.includes(f.a)); if (w) { const s = w.a.includes(f.a); w.da += s ? da : db; w.db += s ? db : da; }
      f.fort = clamp(f.fort + (f.mv < f.len * .05 * U ? .009 : -.08 * f.mv / f.len / U), 0, .55); f.mv = 0;
      const civ = (f.len * .4 / U + (da + db) * .03) * rnd(.3, 1.2); const v = R() < .5 ? A : B; v.civ += civ; S.civ += civ; v.pop = Math.max(.0005, v.pop - civ / 1e6);
    }
  }

  // ---------- экономика ----------
  const COST = { tanks: .008, arty: .004, planes: .12, ships: 1.4, ad: .22, miss: .002, drones: .00008 };
  const PROD = Object.keys(COST);
  function economy() {
    const ow = new Float64Array(NC), tot = new Float64Array(NC), oc = new Float64Array(NC);
    for (const c of S.cities) { const l = legal[c.cell], o = own[c.cell]; tot[l] += c.pop; if (o === l) ow[l] += c.pop * (.25 + .75 * c.hp); else oc[o] += c.pop; if (!warOn[o]) c.hp = Math.min(1, c.hp + .0012); else c.hp = Math.min(1, c.hp + .0003); }
    let world = 0; for (const c of C) if (c.alive) world += c.gdp; const sf = new Float64Array(NC); for (const k in S.sanc) { const [a, b] = k.split('>'); if (C[a].alive) sf[b] += C[a].gdp / world; }
    for (const c of C) {
      if (!c.alive) continue; const id = c.id, war = warOn[id];
      const cs = c.legal ? c.core / c.legal : 0, e = (tot[id] ? ow[id] / tot[id] : 1) * .7 + cs * .3; c.econ += (clamp(e, .03, 1) - c.econ) * .15; c.sancF = Math.min(1, sf[id] * 1.6);
      const g = c.gdp * c.econ, drag = [0, .008, .035, .1][c.mob], fear = war ? .012 : 0;
      let grow = .024 + (c.tech < 45 ? .015 : 0) - Math.max(0, c.tax - .32) * .16 + (c.soc - .2) * .07 - drag - fear - c.sancF * .11 - (c.stab < 35 ? (35 - c.stab) * .002 : 0) - Math.min(.15, S.nukes * .004) + (1 - c.econ) * (war ? -.05 : .06) + (c.debt < 0 ? .005 : 0);
      c.grow = grow; c.gdp *= 1 + grow / 365;
      const ppp = 1 + 2 * (1 - Math.min(1, c.gdp / Math.max(.001, c.pop) / 45)), int = Math.max(0, c.debt) * Math.min(.09, .02 + Math.max(0, c.debt / c.gdp - 1) * .02), occ = oc[id] / 1e3 * .4;
      c.inc = g * c.tax + occ; c.exp = c.gdp * (c.mil + c.soc * (.5 + .5 * c.econ)) + int; const bal = (c.inc - c.exp) / 365; c.bal = bal * 365; c.cash += bal;
      if (c.cash < 0) { c.debt -= c.cash; c.cash = 0; } else if (c.cash > c.gdp * .05 && c.debt > 0) { const p = Math.min(c.cash * .002, c.debt); c.cash -= p; c.debt -= p; }
      if (c.debt > c.gdp * 4) { c.debt = c.gdp * 1.2; c.gdp *= .9; c.stab = Math.max(5, c.stab - 15); if (c.gdp > 15) news('inner', `Дефолт! ${c.name} не может платить по долгам`, [id], capCell(c)); }
      // лишние деньги ИИ пускает на закупку оружия
      const extra = id !== S.me && c.cash > c.gdp * .05 ? (c.cash - c.gdp * .05) * (war ? .03 : .003) : 0; c.cash -= extra;
      const B = c.gdp * c.mil / 365 * ppp * (war ? .5 : .16) * c.econ + extra * ppp; let ws = 0; for (const k of PROD) ws += c.prod[k]; if (ws) for (const k of PROD) if (!(k === 'ships' && c.coast === false)) c[k] += B * c.prod[k] / ws / COST[k];
      const wear = war ? 0 : .00012; if (wear) for (const k of PROD) c[k] *= 1 - wear * (k === 'drones' ? 4 : 1);
      // мобилизация
      const ds = c.debt > c.gdp * 2.2 ? .8 : 1, want = [c.base * (c.mil0 ? clamp(c.mil / c.mil0, .5, 1.6) : 1), c.base + c.reserve * .5, c.base + c.reserve + c.pop * 5, c.base + c.reserve + c.pop * 32][c.mob] * clamp(c.stab / 45, .4, 1) * ds * (.3 + .7 * cs), gap = want - c.troops;
      if (gap > 0) c.troops += Math.min(gap, (c.troops * .01 + c.pop * [.02, .06, .12, .22][c.mob] + .02) * cs * (gap > want * .5 ? 1.6 : 1)); else c.troops += gap * .01;
      // настроения
      const tg = clamp(57 + (c.soc - .2) * 130 - Math.max(0, c.tax - .35) * 70 - c.exh * .45 - c.sancF * 12 - [0, 1, 5, 13][c.mob] - Math.max(0, c.debt / c.gdp - 1.4) * 14 + (c.tech - 50) * .25 + (war && lost(c) > .01 ? 14 : 0), 2, 95);
      c.stab += clamp(tg - c.stab, -.25, .15);
      if (war) { const def = warsOf(id).some(w => w.b[0] === id); c.exh = Math.min(100, c.exh + (.025 + Math.min(.6, c.today / (c.pop * 1e6) * 7000 + c.today * 4e-5) + (1 - c.econ) * .06) * (def ? .65 : 1)); } else c.exh = Math.max(0, c.exh - .12);
      c.pop *= 1 + (c.tech < 40 ? .02 : .003) / 365; if (c.nk > 0) { c.nk += c.gdp > 100 ? .12 : .05; if (c.nk >= 100) { c.nk = 0; c.nukes += 3; news('nuke', `${c.name}: испытание ядерного оружия. В мире новая ядерная держава`, [id], capCell(c)); for (const z of C) if (z.bloc !== c.bloc) addRel(id, z.id, -12); } }
      c.tech = Math.min(100, c.tech + .0006 + (c.rd ? .004 : 0)); if (c.rd) c.cash -= c.gdp * .01 / 365;
      c.pw = power(c);
      if (c.cool > 0) c.cool--;
      if (c.stab < 14 && R() < .012) coup(id);
      
    }
  }
  function coup(id, bl) { const c = C[id]; c.bloc = bl || pick(['W', 'R', 'C', 'N']); c.stab = 48; c.exh *= .4; for (let j = 0; j < NC; j++) if (j !== id) setRel(id, j, getRel(id, j) * .4 + (C[j].bloc === c.bloc && c.bloc !== 'N' ? 32 : 0)); news('inner', `Переворот! ${c.name}: власть сменилась`, [id], capCell(c)); }
  function release(o, from) { // вернуть страну на карту в исходных границах
    const c = C[o]; let n = 0; for (const i of ALAND) if (orig[i] === o && (from === undefined || legal[i] === from) && legal[i] !== o) { legal[i] = own[i] = o; n++; } if (!n) return false;
    c.alive = true; c.out = false; c.pop = Math.max(c.pop, c.pop0 * .7); c.gdp = Math.max(c.gdp, c.gdp0 * .5); c.troops = Math.max(c.troops, c.base * .6 + c.pop * .6); c.stab = 60; c.exh = 0; c.cap = homeCap(o); c.capLost = false; c.lord = -1; c.tanks += c.base * .3; c.arty += c.base; recount(); neighbors(); c.pw = power(c);
    news('inner', `${c.name}: независимость провозглашена`, [o], capCell(c)); ev.push({ k: 'part', ids: from === undefined ? C.map(c => c.id) : [o, from] }); return true;
  }

  // ---------- полёты: ракеты, помощь, десант ----------
  const at = (dt, fn, a) => S.sched.push({ d: S.t + dt, fn, a });
  function fly(kind, from, to, days, p) { const f = { id: S.fid++, kind, from, to, t0: S.t, t1: S.t + days, ...p }; S.flights.push(f); return f; }
  const RANGE = { drone: 1800, miss: 2600, nuke: 14000 };
  function strikeFrom(o, cell, kind) { // откуда долетит: город, база союзника или корабль
    let b = -1, bd = 1e9; for (const c of S.cities) if (own[c.cell] === o) { const d = km(c.cell, cell); if (d < bd) { bd = d; b = c.cell; } }
    if (bd <= RANGE[kind]) return b; if (kind === 'miss' && C[o].tech > 60 && bd < 5500) return b;
    if (C[o].ships > 25 && kind !== 'nuke') { const p = seaNear(cell); if (p >= 0) return p; } return -1;
  }
  function seaNear(cell) { const x = cell % W, y = cell / W | 0; for (let r = 4; r < 70; r += 5) for (let k = 0; k < 10; k++) { const a = R() * 6.28, X = x + Math.cos(a) * r * U | 0, Y = y + Math.sin(a) * r * U | 0; if (X > 0 && Y > 0 && X < W && Y < H && own[Y * W + X] === SEA) return Y * W + X; } return -1; }
  function strike(o, cell, kind, n) {
    const c = C[o], key = kind === 'drone' ? 'drones' : kind === 'miss' ? 'miss' : 'nukes'; n = Math.min(Math.floor(n), Math.floor(c[key])); if (n < 1) return 'Нет боезапаса';
    const from = strikeFrom(o, cell, kind); if (from < 0) return 'Слишком далеко: цель вне радиуса';
    c[key] -= n; const j = kind === 'nuke' && n > 1; for (let k = 0; k < (j ? n : 1); k++) { const f = fly(kind, from, cell, kind === 'drone' ? 1.1 : kind === 'miss' ? .7 : 1.3, { o, n: j ? 1 : n }); if (k) { f.t0 += k * .15; f.t1 += k * .15; } }
    if (kind === 'nuke') news('nuke', `ЯДЕРНЫЙ ПУСК! ${c.name} запускает ракеты. Цель: ${C[own[cell]]?.name ?? 'океан'}`, [o], cell); return '';
  }
  function impact(f) {
    const t = own[f.to]; if (t === SEA) { ev.push({ k: 'boom', cell: f.to, r: 3 }); return; } if (t === ZOM && f.kind !== 'nuke') { ev.push({ k: 'strike', cell: f.to, hits: 4, n: 4, kind: f.kind }); return cleanse(f.to, 2.2, f.o); }
    if (f.kind !== 'nuke' && !eq[f.o * Q + t]) return; // война кончилась, пока летело
    const T = C[t], A = C[f.o];
    const x = T.ad * Math.pow(T.tech / 60, 1.5) / (3 + Math.sqrt(T.legal) / U / 3) * .35, ic = Math.min(.92, x / (x + 1)) * (f.kind === 'nuke' ? .3 : f.kind === 'miss' ? .85 : 1);
    if (f.kind === 'nuke') { if (R() < ic) { news('nuke', `${T.name}: ядерная ракета перехвачена`, [t], f.to); ev.push({ k: 'boom', cell: f.to, r: 5, air: 1 }); T.ad *= .97; retaliate(t, f.o); return; } nuke(f.to, f.o); return; }
    let hits = 0; for (let k = 0; k < f.n; k++) if (R() > ic) hits++; T.ad = Math.max(0, T.ad - f.n * .008); ev.push({ k: 'strike', cell: f.to, hits, n: f.n, kind: f.kind });
    if (!hits) return; const m = f.kind === 'miss', ct = nearCity(f.to, 6), kill = hits * (m ? rnd(2, 9) : rnd(.2, 1.4));
    if (ct >= 0) { const c = S.cities[ct]; c.hp = Math.max(.05, c.hp - hits * (m ? .012 : .0025) / Math.sqrt(Math.max(.2, c.pop / 900))); T.civ += kill; S.civ += kill; T.exh = Math.min(100, T.exh + hits * .004); if (hits > 25 && R() < .5) news('city', `Массированный удар: ${c.name}. Долетело ${hits} из ${f.n}`, [f.o, t], c.cell); }
    const k = Math.min(T.troops * .01, hits * (m ? .02 : .006)); T.troops -= k; T.dead += k * 350; S.dead += k * 350; if (A) T.arty *= 1 - Math.min(.01, hits * .0002);
  }
  function nearCity(cell, r) { let b = -1, bd = r * r * A2; const x = cell % W, y = cell / W | 0; S.cities.forEach((c, i) => { const d = (c.cell % W - x) ** 2 + ((c.cell / W | 0) - y) ** 2; if (d <= bd) { bd = d; b = i; } }); return b; }
  let radL = []; const zNear = c => zin[c] || zin[c + 1] || zin[c - 1] || zin[c + W] || zin[c - W];
  function nuke(cell, by, big) {
    if (by >= 0 && own[cell] === ZOM) cleanse(cell, 8, by); const wasZ = by >= 0 && own[cell] !== ZOM && S.z && rad[cell] === 0 && zNear(cell); const x = cell % W, y = cell / W | 0, r = Math.round((big || 7) * U), hit = {}; if (!big) S.nukes++;
    for (let b = -r; b <= r; b++) for (let a = -r; a <= r; a++) { const j = (y + b) * W + x + a; if (a * a + b * b > r * r * rnd(.75, 1.1) || own[j] === undefined || own[j] === SEA) continue; if (!rad[j]) radL.push(j); rad[j] = 255; hit[own[j]] = (hit[own[j]] || 0) + 1; ev.push({ k: 'flip', i: j }); }
    let dead = 0; for (const c of S.cities) { const d = Math.hypot(c.cell % W - x, (c.cell / W | 0) - y); if (d < r) { const k = c.pop * 1e3 * (1 - d / r * .7) * rnd(.3, .55), V = C[own[c.cell]]; c.hp = Math.min(c.hp, .05 + d / r * .5); c.pop = Math.max(1, c.pop - k / 1e3); V.pop = Math.max(.001, V.pop - k / 1e6); V.civ += k; dead += k; } }
    for (const id in hit) { const T = C[id], s = Math.min(.5, hit[id] / (T.cells + 1) + .025); T.troops *= 1 - s; T.tanks *= 1 - s; T.arty *= 1 - s; T.planes *= 1 - s; T.exh = Math.min(100, T.exh + 9); T.stab = Math.max(3, T.stab - 7); }
    S.civ += dead; const t = own[cell]; ev.push({ k: 'nuke', cell }); const cn = nearCity(cell, 7);
    news('nuke', `${big ? 'Удар метеорита' : 'Ядерный взрыв'}${cn >= 0 ? ': ' + S.cities[cn].name : ''}. Погибло около ${fmt(dead)} человек`, (by >= 0 ? [by, t] : [t]).filter(i => i < SEA), cell);
    if (by >= 0 && t !== by && !wasZ && t < ZOM) { for (const z of C) if (z.id !== by && z.alive) addRel(by, z.id, z.id === t ? -100 : -22); retaliate(t, by); }
  }
  function retaliate(t, by) {
    if (by < 0 || !C[by].alive) return; const go = (z, p) => { const c = C[z]; if (c.nukes >= 1 && !c.out && z !== S.me && R() < p && (c.rt || 0) < S.t) { c.rt = S.t + 3; at(rnd(.2, .8), 'salvo', [z, by, Math.ceil(Math.min(6, c.nukes * .04 + 1))]); } };
    go(t, S.aiNukes ? .97 : 0); for (const z of C) if (z.id !== t && ally[z.id * Q + t] > 60 && z.nukes && S.aiNukes) go(z.id, .3);
  }
  const targets = (id, n) => S.cities.filter(c => own[c.cell] === id && c.hp > .15).sort((a, b) => b.pop - a.pop).slice(0, n);
  const FN = {
    ultim: ([wid, gs]) => { // ультиматум агрессору, потом или отвод войск, или война
      const w = S.wars.find(w => w.id === wid); if (!w) return; gs = gs.filter(([z]) => C[z].alive && !w.a.includes(z) && !w.b.includes(z)); if (!gs.length) return; const a = w.a[0], b = w.b[0], z = gs[0][0];
      news('dip', `Ультиматум! ${gs.map(g => C[g[0]].name).join(', ')}: вывести войска за 5 дней. Адресат: ${C[a].name}`, [z, a], capCell(C[b]));
      if (a === S.me) S.prompts.push({ type: 'ultim', w: wid, who: gs.map(g => g[0]), foe: b }); at(5, 'guard', [wid, gs]);
    },
    guard: ([wid, gs]) => {
      const w = S.wars.find(w => w.id === wid); if (!w) return; const a = w.a[0], b = w.b[0], th = sidePw(w.b) + gs.reduce((s, [z, p]) => s + C[z].pw * p / 60, 0);
      if (a !== S.me && R() < clamp(th / (C[a].pw + .1) * .3 + (45 - C[a].stab) / 100, .03, .75) * (w.sh ?? .5)) { news('peace', `${C[a].name} останавливает войну под давлением мира. Занятое остаётся за ней`, [a, b], capCell(C[b])); return endWar(w, 'freeze', null); }
      for (const [z, p] of gs) { if (z === S.me) S.prompts.push({ type: 'join', w: wid, s: 'b', ally: b, foe: a }); else if (R() * 100 < p) joinWar(z, w, 'b'); }
      for (const y of w.b.slice(1)) for (const z of C) if (z.alive && z.pw > 40 && ally[z.id * Q + y] >= 85 && !w.b.includes(z.id) && !w.a.includes(z.id)) at(rnd(4, 25), 'call', [z.id, wid, 'b', 32 * (w.sh ?? .5)]); // защитник тянет за собой своих союзников
    },
    salvo: ([z, t, n]) => { if (!C[z].alive || !C[t].alive) return; if (!eq[z * Q + t]) declare(z, t, 'regime'); const cs = targets(t, 14); for (let k = 0; k < n && cs.length; k++) strike(z, cs.splice(R() * Math.min(6, cs.length) | 0, 1)[0].cell, 'nuke', 1); },
    call: ([z, wid, s, p]) => callAlly(z, S.wars.find(w => w.id === wid), s, p),
    sanc: ([z, t]) => { if (C[z].alive && C[t].alive && warOn[t] && z !== S.me) sanction(z, t, true); },
    un: ([wid]) => { const w = S.wars.find(w => w.id === wid); if (!w) return; const [a, b] = [w.a[0], w.b[0]]; let y = 0, n = 0, ab = 0; for (const z of C) { if (!z.alive || z.id === a) continue; const v = getRel(z.id, b) - getRel(z.id, a) * .8 + rnd(-22, 22); if (v > -2) y++; else if (v < -38) n++; else ab++; } news('dip', `Генассамблея ООН: осудить агрессию (${C[a].name}) — за ${y}, против ${n}, воздержались ${ab}`, [a, b]); if (y > n * 3) for (const z of C) if (z.id !== a && getRel(z.id, b) > 15) addRel(z.id, a, -4); }
  };
  function arrive(f) {
    if (f.kind === 'meteor') return nuke(f.to, -1, 13); if (f.kind === 'drone' || f.kind === 'miss' || f.kind === 'nuke') return impact(f);
    const c = C[f.d], z = C[f.o];
    if (f.kind === 'aid') { // помощь дошла
      if (!c.alive) return; if (f.type === 'human') { c.cash += f.v; c.exh = Math.max(0, c.exh - 1.2); c.stab = Math.min(95, c.stab + 1.6); } else if (f.type === 'money') c.cash += f.v; else for (const k in f.v) c[k] += f.v[k]; c.pw = power(c); ev.push({ k: 'aid', cell: f.to }); return;
    }
    if (f.kind === 'fleet' || f.kind === 'para') {
      const e = own[f.to]; if (e === SEA || !eq[f.o * Q + e]) { z.troops += f.n; return; } const E = C[e];
      const near = nearCity(f.to, 12) >= 0 ? 1.3 : 1, def = E.pw * (f.kind === 'para' ? .05 : .075) * near * (E.stance === 0 ? 1.3 : 1), atk = f.n * techM(z) * rnd(.7, 1.5) + (z.ships * .25);
      if (atk < def) { const l = f.n * rnd(.5, .85); z.troops += f.n - l; z.dead += l * 400; S.dead += l * 400; z.exh += 3; news('war', `Десант отбит. ${C[e].name} удержала берег, ${z.name} отступает`, [e, f.o], f.to); ev.push({ k: 'boom', cell: f.to, r: 4 }); return; }
      const l = f.n * clamp(def / atk * .4, .03, .4); z.troops += f.n - l; z.dead += l * 350; S.dead += l * 350; const r = (2.5 + Math.sqrt(f.n) / 3.2) * U, x = f.to % W, y = f.to / W | 0; for (let b = -13; b <= 13; b++) for (let a = -13; a <= 13; a++) { const j = (y + b) * W + x + a; if (a * a + b * b <= r * r && own[j] !== undefined && own[j] !== SEA && eq[f.o * Q + own[j]] && !isEdge(j)) flip(j, f.o); }
      const ct = nearCity(f.to, 25); news('war', `${f.kind === 'para' ? 'Воздушный десант' : 'Морской десант'}! ${z.name} захватывает плацдарм${ct >= 0 ? ' у города ' + S.cities[ct].name : ''}`, [f.o, e], f.to); ev.push({ k: 'boom', cell: f.to, r: 4 }); components();
    }
  }

  // ---------- море ----------
  const SG = 4, SW = W / SG, SH = Math.ceil(H / SG); const sea = new Uint8Array(SW * SH), prev = new Int32Array(SW * SH), que = new Int32Array(SW * SH);
  function buildSea() {
    for (let y = 0; y < SH; y++) for (let x = 0; x < SW; x++) { let n = 0; for (let b = 0; b < SG; b++) for (let a = 0; a < SG; a++) if (orig[Math.min(H - 1, y * SG + b) * W + x * SG + a] === SEA) n++; sea[y * SW + x] = n >= 5 ? 1 : 0; }
    const line = (...p) => { for (let i = 0; i + 3 < p.length; i += 2) for (let t = 0; t <= 40; t++) { const j = cellOf(p[i] + (p[i + 2] - p[i]) * t / 40, p[i + 1] + (p[i + 3] - p[i + 1]) * t / 40); sea[((j / W | 0) / SG | 0) * SW + (j % W / SG | 0)] = 1; } };
    line(32.3, 31.6, 32.4, 30.5, 32.6, 29.5, 34, 27.2); line(-80.3, 9.9, -79.2, 8.2); line(25, 39.8, 26.5, 40.3, 28, 40.8, 29.1, 41.1, 29.6, 41.8); line(-7, 35.8, -5.5, 35.95, -4, 36); line(43, 13.2, 43.4, 12.5, 45, 12); line(9.5, 57.8, 11.3, 57, 11, 55.4, 12, 54.4, 14, 54.8); line(55, 26, 56.4, 26.5, 57.2, 25.2); line(36, 45, 36.6, 45.3, 37, 46); line(100, 4, 101.5, 2.5, 103.8, 1.1, 105, 1.5);
    for (const c of C) c.coast = false; for (const i of COAST) C[orig[i]].coast = true;
  }
  function seaPath(o, cell) {
    const port = new Uint8Array(SW * SH), g = i => ((i / W | 0) / SG | 0) * SW + (i % W / SG | 0);
    for (const i of COAST) if (own[i] === o || fr[o * Q + own[i]] && ally[o * Q + own[i]]) { const s = g(i), y = s / SW | 0; for (const d of [0, 1, -1, SW, -SW]) { const j = s + d; if (j >= 0 && j < sea.length && sea[j]) port[j] = 1; } void y; }
    prev.fill(-1); let h = 0, t = 0; const s = g(cell); for (let b = -2; b <= 2; b++) for (let a = -2; a <= 2; a++) { const j = s + b * SW + a; if (sea[j] && prev[j] < 0) { prev[j] = j; que[t++] = j; } }
    while (h < t) { const j = que[h++]; if (port[j]) { const p = []; let k = j; for (; prev[k] !== k; k = prev[k]) p.push((Math.min(H - 1, (k / SW | 0) * SG + 2)) * W + (k % SW) * SG + 2); p.push((k / SW | 0) * SG * W + (k % SW) * SG + 2, cell); return p; } const x = j % SW, y = j / SW | 0; for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]]) { const Y = y + b; if (Y < 0 || Y >= SH) continue; const k = Y * SW + (x + a + SW) % SW; if (sea[k] && prev[k] < 0) { prev[k] = j; que[t++] = k; } } }
    return null;
  }
  const isCoast = i => own[i] !== SEA && [1, -1, W, -W].some(d => own[i + d] === SEA);
  function landing(o, cell, k) {
    const c = C[o], e = own[cell]; if (e === SEA || !eq[o * Q + e]) return 'Десант только на территорию врага';
    if (c.troops < 1) return 'Нет войск'; let tgt = cell, bd = 1e9; const x = cell % W, y = cell / W | 0; if (!isCoast(cell)) { for (let b = -28; b <= 28; b++) for (let a = -28; a <= 28; a++) { const j = (y + b) * W + x + a; if (own[j] !== undefined && eq[o * Q + own[j]] && !isEdge(j) && isCoast(j) && a * a + b * b < bd) { bd = a * a + b * b; tgt = j; } } }
    const path = c.ships >= 1.5 && isCoast(tgt) ? seaPath(o, tgt) : null;
    if (path) {
      let d = 0; for (let i = 1; i < path.length; i++) d += km(path[i - 1], path[i]); let n = Math.min(k || 1e9, c.troops * .3, 8 + c.ships * 1.2, 160); c.troops -= n; const E = C[e], sn = E.ships * techM(E), mn = c.ships * techM(c);
      if (sn > mn * rnd(.6, 1.6)) { const l = n * rnd(.25, .6); n -= l; c.dead += l * 700; S.dead += l * 700; c.ships *= .88; E.ships *= .95; news('war', `Морской бой: флот (${C[e].name}) перехватил конвой, ${c.name} теряет корабли`, [e, o], path[path.length >> 1]); ev.push({ k: 'boom', cell: path[path.length >> 1], r: 4 }); } else E.ships *= .94;
      fly('fleet', path[0], tgt, clamp(d / 900, 2.5, 22), { o, n, path }); return '';
    }
    if (c.planes < 15) return 'Нет ни флота, ни авиации для десанта'; const n = Math.min(c.troops * .1, 2 + c.planes * .05); const from = strikeFrom(o, cell, 'nuke'); if (from < 0) return 'Слишком далеко'; if (km(from, cell) > 6000) return 'Слишком далеко для воздушного десанта'; c.troops -= n; fly('para', from, cell, 1.8, { o, n }); return '';
  }

  // ---------- дипломатия ----------
  const GOAL = { annex: 'полный захват', regions: 'захват территорий', puppet: 'подчинение', regime: 'смена власти', free: 'независимость' };
  function truce(a, b) { return (S.truce[frontKey(a, b)] || 0) > S.t; }
  // Насколько мир возмутится нападением: 0..1. Удар по другу — шок, по старому врагу — ожидаемо
  function outrage(a, b, goal) { return goal === 'free' ? 0 : clamp((getRel(a, b) + 60) / 90 + (C[a].pw > C[b].pw * 4 ? .15 : 0), .3, 1); }
  // Кто может вступиться без договора: дружные соседи жертвы и большие державы
  function guards(a, b, goal) {
    const o = outrage(a, b, goal), r = []; if (!o) return r;
    for (const z of C) { if (!z.alive || z.id === a || z.id === b || z.lord >= 0 || ally[z.id * Q + b] >= 40 || fr[z.id * Q + a] || eq[z.id * Q + b]) continue; const near = nbr[b].includes(z.id), rb = getRel(z.id, b), ra = getRel(z.id, a) - o * 45; if (!near && (z.gdp < 1500 || km(capCell(z), capCell(C[b])) > 3500 && !(z.pw > C[a].pw * 1.5 && rb > 30)) || rb < 15 || ra > rb || z.pw < C[a].pw * .12) continue; r.push([z.id, clamp(o * (near ? 45 : 14) * (C[a].nukes >= 1 && z.nukes < 1 ? .12 : C[a].nukes >= 1 ? .3 : 1), 1, 60)]); }
    return r.sort((x, y) => y[1] * C[y[0]].pw - x[1] * C[x[0]].pw).slice(0, 4);
  }
  function declare(a, b, goal) {
    if (a === ZOM || b === ZOM || a === b || eq[a * Q + b] || !C[a].alive || !C[b].alive || fr[a * Q + b]) return false; const A = C[a], B = C[b];
    if (!goal) goal = A.cells * .8 > B.cells && A.aggr >= 5 ? (R() < .55 ? 'annex' : 'puppet') : A.tech > 75 && !nbr[a].includes(b) ? 'regime' : 'regions';
    const roy = S.mode === 'royale', shock = roy ? .3 : outrage(a, b, goal), gs = roy ? [] : guards(a, b, goal); if (roy) goal = 'annex'; A._sh = S.t + 30; if (B.lord === a) B.lord = -1; if (A.lord === b) A.lord = -1; setAlly(a, b, 0); setRel(a, b, -100);
    const w = { id: S.wid++, name: `${A.name} — ${B.name}`, a: [a], b: [b], t: S.t, da: 0, db: 0, goal, sh: shock, ca: B.legal }; S.wars.push(w); rebuild(); for (const c of [A, B]) if (c.id !== S.me) { c.stance = c === A ? 2 : 1; } B.stab = Math.min(95, B.stab + 12); if (b === S.me) B.mob = Math.max(B.mob, 2); // на страну игрока напали: общая мобилизация сразу
    news('war', `ВОЙНА! ${A.name} начинает вторжение: ${B.name}. Цель: ${GOAL[goal]}`, [a, b], capCell(B)); ev.push({ k: 'war', a, b }); if (roy) { components(); return w; }
    for (const z of C) {
      if (!z.alive || z.id === a || z.id === b) continue; const zd = ally[z.id * Q + b], za = ally[z.id * Q + a], i = z.id;
      if (z.lord === b || B.lord === i) at(rnd(.3, 1.5), 'call', [i, w.id, 'b', 100]); else if (z.lord === a || A.lord === i) at(rnd(.5, 2), 'call', [i, w.id, 'a', 100]);
      else if (zd && !(za > zd)) at(rnd(.8, 9), 'call', [i, w.id, 'b', za ? zd * .1 : zd]); else if (za && !zd) at(rnd(2, 14), 'call', [i, w.id, 'a', za * .3]);
      const rb = getRel(i, b), ra = getRel(i, a); addRel(i, a, -4 - shock * (rb > 20 ? 45 : rb > 0 ? 20 : 4)); if (shock > .6 && za && z.lord !== a && A.lord !== i && rb > 0 && R() < shock * .6) { setAlly(i, a, 0); if (z.gdp > 60 || i === S.me) news('dip', `${z.name} разрывает союз с агрессором. Осуждена страна: ${A.name}`, [i, a]); } if (rb > 18 && ra < 25 + shock * 70 && z.gdp > 15 && goal !== 'free' && R() < .45 + shock * .5) at(rnd(2, 20), 'sanc', [i, a]);
    }
    if (goal !== 'free') at(rnd(3, 7), 'un', [w.id]);
    A.stab = Math.max(8, A.stab - shock * shock * 22); A.exh = Math.min(100, A.exh + shock * shock * 8); // дома тоже спросят «зачем?»
    if (shock > .65) news('dip', `Мир в шоке: ${A.name} нападает без причины. Партнёры сворачивают помощь, дома протесты`, [a, b], capCell(A));
    if (gs.length) at(rnd(2, 5), 'ultim', [w.id, gs]); components(); return w;
  }
  const sidePw = (s, ex) => s.reduce((q, i) => q + (i === ex ? 0 : C[i].pw), 0);
  function callAlly(z, w, s, p) {
    if (!w || !C[z].alive || w.a.includes(z) || w.b.includes(z)) return; const mine = s === 'a' ? w.a : w.b, en = s === 'a' ? w.b : w.a; if (en.some(e => fr[z * Q + e] || ally[z * Q + e] > 60)) return;
    if (z === S.me) { S.prompts.push({ type: 'join', w: w.id, s, ally: mine[0], foe: en[0] }); return; }
    if (p < 100) { const ep = sidePw(en), op = sidePw(mine) + C[z].pw; if (en.some(e => C[e].nukes > 5) && !mine.some(e => C[e].nukes > 5) && !C[z].nukes) p *= .55; if (ep > op * 10) p *= .6; if (warOn[z]) p *= .5; }
    if (R() * 100 < p) joinWar(z, w, s); else if (p > 25) { news('dip', `${C[z].name} отказывается воевать за союзника: ${C[mine[0]].name}`, [z, mine[0]]); addRel(z, mine[0], -18); }
  }
  function joinWar(z, w, s) { const mine = s === 'a' ? w.a : w.b, en = s === 'a' ? w.b : w.a; if (mine.includes(z) || en.includes(z) || en.some(e => fr[z * Q + e])) return false; mine.push(z); for (const e of en) { setRel(z, e, -90); setAlly(z, e, 0); } C[z].out = false; if (z !== S.me) C[z].stance = s === 'b' ? 1 : 2; rebuild(); news('war', `${C[z].name} вступает в войну. Союзник: ${C[mine[0]].name}`, [z, mine[0]], capCell(C[z])); ev.push({ k: 'war', a: z, b: en[0] }); components(); for (const y of C) if (y.lord === z && y.alive) joinWar(y.id, w, s); return true; }
  function sanction(z, t, on) { const k = z + '>' + t; if (!!S.sanc[k] === on) return; if (on) { S.sanc[k] = 1; addRel(z, t, -15); } else { delete S.sanc[k]; addRel(z, t, 10); } if (C[z].gdp > 400 || z === S.me) news('sanc', on ? `Санкции: ${C[z].name} → ${C[t].name}` : `${C[z].name} снимает санкции. Кому легче: ${C[t].name}`, [z, t]); }
  function aid(z, d, type, k = 1) {
    const Z = C[z], T = C[d]; let v; if (z === d || !T.alive) return 'Некому отправлять'; if (eq[z * Q + d]) return 'Нельзя помогать врагу';
    if (type === 'arms') { v = {}; let any = 0; for (const [q, s] of [['tanks', .02], ['arty', .02], ['ad', .02], ['miss', .02], ['drones', .03], ['planes', .006]]) { const n = Z[q] * s * k; if (n >= .5) { v[q] = n; Z[q] -= n; any = 1; } } if (!any) return 'Склады пусты'; } else { v = Z.gdp * (type === 'human' ? .0004 : .0012) * k; if (Z.cash < v) { Z.debt += v; } else Z.cash -= v; }
    fly('aid', capCell(Z), capCell(T), clamp(km(capCell(Z), capCell(T)) / 4200, 1.3, 5), { o: z, d, type, v }); addRel(z, d, type === 'human' ? 4 : 7); if (warOn[d]) for (const e of foes(d)) addRel(z, e, type === 'arms' ? -5 : 0);
    const what = type === 'human' ? 'гуманитарная помощь, ' + fmtB(v) : type === 'money' ? 'финансовая помощь, ' + fmtB(v) : 'оружие: ' + [['tanks', 'танки'], ['arty', 'арта'], ['ad', 'ПВО'], ['miss', 'ракеты'], ['drones', 'дроны'], ['planes', 'самолёты']].filter(([q]) => v[q] >= 1).slice(0, 4).map(([q, n]) => `${n} ${fmt(v[q])}`).join(', '); news('aid', `${Z.name} → ${T.name}: ${what}`, [z, d], capCell(T)); return '';
  }
  function give(z, d, v) { // деньги приходят сразу; z = -1 — подарок бога
    const T = C[d], Z = z >= 0 ? C[z] : null; if (!T.alive) return 'Этой страны уже нет'; if (Z && Z.cash < v) return 'В казне столько нет'; if (Z && eq[z * Q + d]) return 'Нельзя помогать врагу'; if (Z) { Z.cash -= v; addRel(z, d, clamp(v / T.gdp * 400, 2, 25)); }
    T.cash += v; T.stab = Math.min(95, T.stab + clamp(v / T.gdp * 40, .3, 8)); fly('aid', Z ? capCell(Z) : capCell(T), capCell(T), 1.3, { o: z >= 0 ? z : d, d, type: 'show', v: {} }); news('aid', `${Z ? Z.name + ' → ' : ''}${T.name}: в казну поступило ${fmtB(v)}`, z >= 0 ? [z, d] : [d], capCell(T)); return '';
  }
  function pactChance(a, b) { if (eq[a * Q + b]) return 0; const r = getRel(a, b); return clamp((r - 35) / 60 + (foes(a).length ? -.35 : 0) + Math.min(.2, C[a].pw / (C[b].pw + 1) * .05), 0, .97); }

  // ---------- мир ----------
  function condemn(V, L, term) { if (S.mode === 'royale') return; // захват почти никто не признаёт
    let n = 0; for (const z of C) { if (!z.alive || z.id === V || z.id === L || ally[z.id * Q + V] > 60) continue; addRel(z.id, V, term === 'annex' ? -16 : -8); if (getRel(z.id, V) < 5 && z.gdp > 15 && z.id !== S.me && R() < .6) { S.sanc[z.id + '>' + V] = 1; n++; } } if (n > 3) news('sanc', `Захват не признан: против страны ${C[V].name} новые санкции, участников ${n}`, [V, L]); S.occ.push({ id: L, by: V, t: S.t });
  }
  // Вся земля занята — страны больше нет, даже если её союзники ещё воюют
  function conquer(id) {
    const c = C[id], cnt = {}, ws = warsOf(id), all = [...new Set(ws.flatMap(w => [...w.a, ...w.b]))], moved = []; for (const i of ALAND) if (legal[i] === id) { cnt[own[i]] = (cnt[own[i]] || 0) + 1; legal[i] = own[i]; moved.push(i); }
    const tot = moved.length || 1, top = Object.keys(cnt).map(Number).sort((a, b) => cnt[b] - cnt[a]), V = top[0] ?? -1; for (const o of top) { const k = cnt[o] / tot, B = C[o]; B.pop += c.pop * k; B.gdp += c.gdp * k * .8; B.gdp0 += c.gdp * k * .5; B.stab = Math.max(10, B.stab - k * c.pop / B.pop * 25); }
    news('peace', `${c.name}: страна полностью захвачена и исчезает с карты${V >= 0 ? '. Победитель: ' + C[V].name : ''}`, V >= 0 ? [V, id] : [id], capCell(c));
    const aggr = V >= 0 && ws.some(w => w.a.includes(V) && w.goal !== 'free'), gone = ws.filter(w => (w.a.includes(id) ? w.a : w.b).length === 1).map(w => w.id); kill(id, V); S.prompts = S.prompts.filter(p => p.type === 'dead' || !gone.includes(p.w));
    if (moved.length) tidy(all, moved); recount(); if (aggr) condemn(V, id, 'annex');
    for (const o of all) { const q = C[o]; if (!q.alive) continue; if (!q.legal) { kill(o, V); continue; } if (warOn[o]) continue; q.focus = -1; fixCap(q); if (o !== S.me) { q.mob = 0; q.stance = 1; } } neighbors(); ev.push({ k: 'part', ids: all });
  }
  // После передела границ убирает мелкие лоскуты: клочок уходит тому, кто его окружает
  function tidy(ids, moved) {
    const mv = new Uint8Array(N), seen = new Uint8Array(N), inn = new Uint8Array(Q), big = {}, small = []; for (const i of moved) mv[i] = 1; for (const i of ids) inn[i] = 1; const lim = 220 * A2;
    for (const s of ALAND) {
      const o = legal[s]; if (!inn[o] || seen[s]) continue; const q = [s], con = {}; seen[s] = 1; let coast = 0, hot = 0, tot = 0;
      for (let h = 0; h < q.length; h++) { const i = q[h]; if (mv[i]) hot = 1; if (edge[i]) continue; for (let d = 0; d < 4; d++) { const j = i + D4[d], l = legal[j]; if (l === SEA) coast = 1; else if (l === o) { if (!seen[j]) { seen[j] = 1; q.push(j); } } else { tot++; if (inn[l]) con[l] = (con[l] || 0) + 1; if (mv[j]) hot = 1; } } }
      const n = q.length; if (!(big[o] > n)) big[o] = n; if (tot && hot && n < (coast ? lim / 4 : lim)) small.push([o, q, con]);
    }
    for (const [o, q, con] of small) { if (q.length >= big[o] || q.some(i => cityIx[i] >= 0 && S.cities[cityIx[i]].cap)) continue; const to = Object.keys(con).sort((a, b) => con[b] - con[a])[0]; if (to !== undefined) for (const i of q) { if (own[i] === o || inn[own[i]]) own[i] = +to; legal[i] = +to; } }
  }
  function endWar(w, term, win) { // win: 'a' | 'b' | null
    const ws = win === 'a' ? w.a : win === 'b' ? w.b : null, ls = win === 'a' ? w.b : win === 'b' ? w.a : null, L = ls ? ls[0] : -1, V = ws ? ws[0] : -1, before = C.map(c => c.legal);
    const val = new Float64Array(NC), gain = {}; for (const c of S.cities) val[legal[c.cell]] += c.pop;
    const move = (i, l, o) => { gain[l + '>' + o] ||= { n: 0, p: 0 }; gain[l + '>' + o].n++; const ct = cityIx[i]; if (ct >= 0) gain[l + '>' + o].p += S.cities[ct].pop; legal[i] = o; own[i] = o; moved.push(i); }, moved = [];
    const inA = new Uint8Array(Q), inB = new Uint8Array(Q); w.a.forEach(i => inA[i] = 1); w.b.forEach(i => inB[i] = 1);
    for (const i of ALAND) {
      const l = legal[i], o = own[i]; const en = inA[l] && inB[o] || inB[l] && inA[o];
      if (term === 'annex' && l === L) { move(i, l, V); continue; } if (!en) continue;
      const oWin = ws && ws.includes(o); if (term === 'freeze' || (term === 'regions' || term === 'annex') && oWin) move(i, l, ws && o !== V && !nbr[o].includes(l) ? V : o); else own[i] = l;
    }
    if (moved.length) tidy([...w.a, ...w.b], moved);
    for (const k in gain) { const [l, o] = k.split('>').map(Number), g = gain[k], s = clamp(g.n / Math.max(1, before[l]) * .5 + g.p / Math.max(1, val[l]) * .5, 0, 1), A = C[l], B = C[o]; const p = A.pop * s, q = A.gdp * s; A._p = (A._p || 0) + p; A._q = (A._q || 0) + q; B.pop += p; B.gdp += q * .8; B.gdp0 += q * .5; B.stab = Math.max(10, B.stab - s * A.pop / B.pop * 25); }
    for (const c of C) if (c._p !== undefined) { c.pop = Math.max(.001, c.pop - c._p); c.gdp = Math.max(.001, c.gdp - c._q); delete c._p; delete c._q; }
    S.wars.splice(S.wars.indexOf(w), 1); rebuild(); recount();
    for (const a of w.a) for (const b of w.b) { S.truce[frontKey(a, b)] = S.t + (term === 'freeze' ? 400 : 900); if (getRel(a, b) < -60) setRel(a, b, -60); for (const k of [a + '>' + b, b + '>' + a]) if (S.sanc[k] && R() < .5) delete S.sanc[k]; }
    if (ws) { const A = C[V], B = C[L]; if (term === 'puppet') { B.lord = V; B.bloc = A.bloc; setRel(V, L, 45); setAlly(V, L, 100); } if (term === 'regime') { B.bloc = A.bloc; B.stab = 45; for (let j = 0; j < NC; j++) if (j !== L) setRel(L, j, getRel(L, j) * .3 + getRel(V, j) * .4); setRel(L, V, 35); } if (term !== 'annex' && B.alive) { const r = B.gdp * .02; B.debt += r; A.cash += r; } A.stab = Math.min(95, A.stab + 10); }
    for (const id of [...w.a, ...w.b]) { const c = C[id]; c.out = false; c.focus = -1; if (c.legal === 0) kill(id, V); else { fixCap(c); if (!warOn[id] && id !== S.me) { c.mob = 0; c.stance = 1; } } }
    const nm = ws ? { annex: `${C[V].name} полностью присоединяет страну: ${C[L].name}`, regions: `Победа! ${C[V].name} забирает занятые земли. Проиграла страна: ${C[L].name}`, puppet: `${C[L].name} становится марионеткой. Хозяин: ${C[V].name}`, regime: `Режим пал. ${C[L].name}: новая власть лояльна, победитель ${C[V].name}`, white: `Мир на прежних границах: ${w.name}` }[term] : term === 'freeze' ? `Перемирие по линии фронта: ${w.name}` : `Мир на прежних границах: ${w.name}`;
    news('peace', nm + `. Погибло солдат: ${fmt(w.da + w.db)}`, ws ? [V, L] : [w.a[0], w.b[0]], capCell(C[L >= 0 ? L : w.b[0]])); neighbors(); ev.push({ k: 'part', ids: [...w.a, ...w.b, ...(L >= 0 ? [L, V] : [])] });
    if (win === 'a' && w.goal !== 'free' && (term === 'annex' || term === 'regions' || term === 'puppet')) condemn(V, L, term); S.prompts = S.prompts.filter(p => p.w !== w.id);
  }
  function kill(id, by) { const c = C[id]; c.alive = false; c.troops = 0; c.pw = 0; if (by >= 0) { const A = C[by]; if (S.mode === 'royale') { A.base += c.base * .5; A.troops += c.base * .3; A.stab = Math.min(90, A.stab + 14); A.exh *= .4; } if (id === S.fav) news('war', `Твой фаворит выбыл: ${c.name}`, [id]); for (const k of ['tanks', 'arty', 'planes', 'ships', 'ad', 'miss', 'nukes', 'drones']) { A[k] += c[k] * .25; c[k] = 0; } } for (const w of S.wars.slice()) for (const s of [w.a, w.b]) if (s.includes(id)) { s.splice(s.indexOf(id), 1); if (!s.length) { S.wars.splice(S.wars.indexOf(w), 1); } } for (const k in S.sanc) if (k.split('>').includes('' + id)) delete S.sanc[k]; rebuild(); if (id === S.me) S.prompts.push({ type: 'dead', by }); }
  function leave(id, w, winner) { // младший участник выходит из войны
    const s = w.a.includes(id) ? w.a : w.b, en = s === w.a ? w.b : w.a, inE = new Uint8Array(Q); en.forEach(i => inE[i] = 1); s.splice(s.indexOf(id), 1); for (const i of ALAND) if (legal[i] === id && inE[own[i]] || own[i] === id && inE[legal[i]]) legal[i] = own[i];
    rebuild(); recount(); for (const e of en) S.truce[frontKey(id, e)] = S.t + 500; C[id].exh *= .6; news('peace', `${C[id].name} выходит из войны`, [id], capCell(C[id])); if (!C[id].legal) kill(id, winner); else fixCap(C[id]); neighbors(); ev.push({ k: 'part', ids: [id, ...en] });
  }
  function aiTerm(w, win) { if (S.mode === 'royale') return 'annex'; const V = C[win === 'a' ? w.a[0] : w.b[0]], L = C[win === 'a' ? w.b[0] : w.a[0]]; if (lost(L) > .55) return 'annex'; // что занято, то занято
    if (lost(L) > .02) return 'regions';
    if (win === 'a') return w.goal === 'free' ? 'regions' : w.goal === 'annex' && L.pop > V.pop * 1.2 ? 'puppet' : w.goal; if (w.goal === 'free') return 'annex'; return V.aggr >= 6 && L.cells < V.cells * .5 && R() < .4 ? 'annex' : V.pw > L.pw * .5 && R() < .35 ? 'regions' : 'regime'; }
  function politics() {
    for (const w of S.wars.slice()) {
      if (!S.wars.includes(w)) continue; const age = S.t - w.t;
      for (const [s, en, wk] of [[w.a, w.b, 'b'], [w.b, w.a, 'a']]) for (const id of s.slice()) {
        if (!S.wars.includes(w) || !s.includes(id)) continue; if (!C[id].cells) { conquer(id); continue; } const c = C[id], l = lost(c), ep = sidePw(en), rest = sidePw(s, id);
        let r = 100 - l * 88 - c.exh * .5 - (c.capLost ? 16 : 0) + (c.stab - 50) * .35 - (c.pw < ep * .06 && l > .15 ? 14 : 0) - (c.pw < ep * .02 && age > 40 ? age * .15 : 0); c.res = clamp(r, 0, 100);
        if (id === S.me && c.core > 0 && l < .97) continue; if (r > 0 && c.cells > 0) continue;
        if (age < 6 + Math.min(24, Math.sqrt(c.legal) / U) + (wk === 'a' && w.sh > .7 ? 60 : 0)) { c.out = c.cells === 0; continue; } // правительство не сдаётся в первые дни
        if (id !== s[0]) { if (rest > ep * .4 && c.cells === 0) { c.out = true; continue; } leave(id, w, en.slice().sort((a, b) => C[b].pw - C[a].pw)[0]); continue; }
        if (rest > ep * (age < 200 ? .04 : .45)) { c.out = c.cells === 0; continue; } // союзники ещё бьются
        const V = wk === 'a' ? w.a[0] : w.b[0]; if (V === S.me) { if (!S.prompts.some(p => p.w === w.id && p.type === 'victory')) S.prompts.push({ type: 'victory', w: w.id, s: wk, foe: id }); if (r < -60 || c.cells === 0) c.out = true; continue; }
        news('peace', `${c.name}: капитуляция`, [id, V], capCell(c)); endWar(w, aiTerm(w, wk), wk);
      }
      if (S.wars.includes(w) && w.a[0] !== S.me && (w.sh || 0) > .7 && age > 25 && R() < .008 + Math.max(0, 50 - C[w.a[0]].stab) * .0015) { news('peace', `${C[w.a[0]].name} прекращает войну: дома протесты, денег и друзей не осталось. Занятое остаётся за ней`, [w.a[0], w.b[0]], capCell(C[w.b[0]])); endWar(w, 'freeze', null); continue; }
      if (S.mode === 'royale') { if (S.wars.includes(w) && age > 50) { const l = sidePw(w.a) < sidePw(w.b) ? w.a : w.b; for (const i of l) C[i].exh = Math.min(100, C[i].exh + 1.2); if (age > 130 && l[0] !== S.me && (l === w.a ? w.b : w.a)[0] !== S.me) { news('peace', `${C[l[0]].name} больше не может воевать`, [l[0]]); endWar(w, 'annex', l === w.a ? 'b' : 'a');} } continue; } // ничьих не бывает
      if (!S.wars.includes(w) || age < 45) continue; const A = C[w.a[0]], B = C[w.b[0]], pa = sidePw(w.a), pb = sidePw(w.b), ex = (A.exh + B.exh) / 200, noF = !Object.values(S.fronts).some(f => f.len && (w.a.includes(f.a) && w.b.includes(f.b) || w.b.includes(f.a) && w.a.includes(f.b)));
      let p = age < 150 ? 0 : .0008 + ex * ex * .03; if (noF && age > 90) p += .012; if (A.exh > 45 && pa < pb * .8) p += .015; if (R() < p) { const occ = lost(B) > .015 || lost(A) > .015, term = occ ? 'freeze' : 'white'; if (A.id === S.me || B.id === S.me) { if (!S.prompts.some(q => q.w === w.id) && (w.no || 0) < S.t) { S.prompts.push({ type: 'offer', w: w.id, term, foe: A.id === S.me ? B.id : A.id }); w.no = S.t + 60; } } else endWar(w, term, null); }
    }
  }

  // ---------- ИИ ----------
  function ai() {
    const big = C.filter(c => c.alive).sort((a, b) => b.gdp - a.gdp).slice(0, 70);
    for (const c of C) {
      if (!c.alive || !warOn[c.id]) { if (c.alive && c.id !== S.me && c.mil > c.mil0) c.mil = Math.max(c.mil0, c.mil * .995); continue; } const id = c.id, es = foes(id), ep = es.reduce((s, e) => s + C[e].pw, 0), me = id === S.me, l = lost(c), ws = warsOf(id);
      if (!me) {
        c.mob = l > .2 || c.pw < ep * .25 && l > .02 ? 3 : l > .02 || c.pw < ep * .7 ? 2 : c.pw < ep * 2.5 ? 1 : 0; c.mil = Math.min(Math.max(c.mil0, [.03, .05, .1, .2][c.mob]), c.mil + .0008);
        let pe = 0, pm = 0; for (const f of Object.values(S.fronts)) if (f.len && (f.a === id || f.b === id)) { pm += f.a === id ? f.pa : f.pb; pe += f.a === id ? f.pb : f.pa; } if (R() < .1) c.stance = pm > pe * 1.12 ? 2 : pm < pe * .72 ? 0 : 1;
        if (R() < .014 && S.t > (c._sh || 0) + 35 && c.exh < 70 && pm > pe * .55) offensive(id);
        if (R() < .02) { const f = Object.values(S.fronts).filter(f => f.len && (f.a === id || f.b === id))[0], e = f && (f.a === id ? f.b : f.a); if (e !== undefined && R() < .7) { const t = targets(e, 8); c.focus = t.length ? pick(t).cell : -1; } else c.focus = -1; }
      }
      if (!me || c.auto) for (const [k, kind, need] of [['drones', 'drone', 40], ['miss', 'miss', 12]]) {
        if (c[k] < need || R() > (kind === 'miss' ? .22 : .4)) continue; const e = pick(es); if (!C[e].cells) continue; const ts = targets(e, 12); if (!ts.length) continue; const t = pick(ts); const n = kind === 'miss' ? clamp(c.miss * .012, 2, 70) : clamp(c.drones * .003, 5, 180); const from = strikeFrom(id, t.cell, kind); if (from >= 0) { c[k] -= n; fly(kind, from, t.cell, kind === 'miss' ? .7 : 1.1, { o: id, n: Math.floor(n) }); }
      }
      if (me) continue;
      if (S.aiNukes && c.nukes >= 1 && (l > .22 || c.capLost) && R() < .012 && es.some(e => C[e].pw > c.pw * .5)) { const e = es.sort((a, b) => C[b].pw - C[a].pw)[0]; at(.1, 'salvo', [id, e, Math.ceil(Math.min(5, c.nukes * .03 + 1))]); }
      const lead = ws.some(w => w.a[0] === id || w.b[0] === id || c.pw > 300); if (lead && R() < .06 && !S.flights.some(f => f.o === id && (f.kind === 'fleet' || f.kind === 'para'))) {
        const hasF = Object.values(S.fronts).some(f => f.len && (f.a === id || f.b === id || f.sup?.some(s => s[0] === id))); if (!hasF || R() < .03) { const e = es.filter(e => C[e].cells && c.pw > C[e].pw * .55).sort((a, b) => C[a].pw - C[b].pw)[0]; if (e !== undefined && (ws.some(w => w.a.includes(id)) || c.pw > C[e].pw * 1.2)) { let b = -1, bd = 1e9, hc = capCell(c), n = 0; for (let q = R() * 5 | 0; q < COAST.length; q += 5) { const i = COAST[q]; if (own[i] !== e) continue; const d = km(i, hc) * rnd(.8, 1.4); if (d < bd) { bd = d; b = i; } n++; } if (b < 0) { const t = targets(e, 6); if (t.length) b = pick(t).cell; } if (b >= 0) landing(id, b); } }
      }
    }
    if (S.mode === 'royale') return royale();
    for (const w of S.wars) { // помощь и вмешательство
      for (const [d, a, dfn] of [[w.b[0], w.a[0], true], [w.a[0], w.b[0], false]]) {
        const T = C[d]; if (!T.alive || w.goal === 'free' && dfn) continue; const z = pick(big), i = z.id; if (i === S.me || i === d || i === a || eq[i * Q + d] || z.cool || R() > .55) continue; const rd = getRel(i, d), ra = getRel(i, a);
        if (rd > 28 && ra < rd - 25 && (dfn || ra < 0) && T.pw < C[a].pw * 2.2 && R() < .5) { aid(i, d, R() < .72 ? 'arms' : 'money', dfn ? 1 : .6); z.cool = 25 + R() * 50 | 0; }
        else if ((T.exh > 6 || T.civ > 300) && rd > 5 && R() < .3) { aid(i, d, 'human', 1); z.cool = 30 + R() * 60 | 0; }
        else if (dfn && rd > 48 && ra < -35 && z.pw > C[a].pw * 1.4 && !w.a.includes(i) && !w.b.includes(i) && R() < (C[a].nukes ? .004 : .03)) { news('dip', `Интервенция! ${z.name} решает вмешаться напрямую`, [i, a]); joinWar(i, w, 'b'); }
      }
    }
    for (const c of C) if (c.alive && warOn[c.id] && nbr[c.id].length && (lost(c) > .008 || c.exh > 20 && c.econ < .9) && R() < .12) { const t = C[pick(nbr[c.id])]; if (!t.alive || eq[c.id * Q + t.id]) continue; const n = Math.min(c.pop * .0025, .15) * rnd(.3, 1); c.pop -= n; c.ref += n * 1e6; t.pop += n; fly('ref', capCell(c), capCell(t), 3, { o: c.id, d: t.id, n }); if (R() < .12) news('inner', `Беженцы: ${C[c.id].name} → ${t.name}, ${fmt(n * 1e6)} человек`, [c.id, t.id], capCell(t)); }
    const pr = [0, .006, .02, .09][S.tension]; occupation(); if (!S.z) elections(); if (R() < pr * (S.z ? .15 : 1)) spark(); if (R() < .012) incident();
  }
  function offensive(id) { // рывок на месяц: ударная группировка у одного из городов
    const c = C[id], f = Object.values(S.fronts).filter(f => f.len && (f.a === id || f.b === id)).sort(() => R() - .5)[0]; if (!f) return false; const e = f.a === id ? f.b : f.a; c._sh = S.t + 30; c.stance = 2; if (id !== S.me || c.focus < 0) { let b = -1, bd = 1e9; const ts = targets(e, 30); for (let q = 0; q < 40 && nF; q++) { const i = fc[R() * nF | 0]; if (own[i] !== e || fa[q] === undefined) continue; for (const t of ts) { const d = km(t.cell, i) * rnd(.7, 1.6); if (d < bd) { bd = d; b = t.cell; } } } c.focus = b; }
    const n = c.focus >= 0 ? nearCity(c.focus, 8) : -1; if (c.gdp > 60 || id === S.me || e === S.me) news('war', `Наступление! ${c.name} бросает резервы в бой${n >= 0 ? '. Направление: ' + S.cities[n].name : ''}`, [id, e], c.focus >= 0 ? c.focus : capCell(c)); return true;
  }
  function occupation() { // партизаны на захваченной земле; вернуть страну на карту они не могут
    for (const o of S.occ.slice()) {
      const V = C[o.by], L = C[o.id]; if (!V.alive || S.t - o.t > 1800 || eq[o.by * Q + o.id]) { S.occ.splice(S.occ.indexOf(o), 1); continue; }
      if (R() < .035) { const k = Math.min(V.troops * .003, .05 + L.pop0 * .01); V.troops -= k; V.dead += k * 400; V.stab = Math.max(5, V.stab - .9); V.exh = Math.min(100, V.exh + .5); if (R() < .3) news('inner', `Партизаны атакуют гарнизон. Захвачена земля: ${L.name}, несёт потери ${V.name}`, [o.id, o.by], S.cities[homeCap(o.id)].cell); }
    }
  }
  function elections() { // раз в несколько лет власть может смениться, а с ней и курс
    for (const c of C) { if (!c.alive || warOn[c.id] || c.stab < 25 || c.lord >= 0 || 'RCI'.includes(c.bloc) || R() > 1 / 1460) continue; if (R() * 100 < c.stab + 5) { if (c.gdp > 1500) news('inner', `Выборы: ${c.name} сохраняет прежний курс`, [c.id]); continue; }
      const d = pick(['W', 'R', 'C', 'N']), hard = R() < .35; c.stab = Math.min(80, c.stab + 10); c.aggr = clamp(c.aggr + (hard ? 2 : -1), 0, 8); for (const z of C) if (z.id !== c.id && z.alive) addRel(c.id, z.id, z.bloc === d ? 14 : hard ? -8 : 2); news('inner', `Выборы: ${c.name} меняет власть. Новый курс: ${{ W: 'сближение с Западом', R: 'сближение с Россией', C: 'сближение с Китаем', N: 'нейтралитет' }[d]}${hard ? ', жёсткая риторика' : ''}`, [c.id], capCell(c)); }
  }
  function incident() { const a = pick(C.filter(c => c.alive && nbr[c.id].length)), b = C[pick(nbr[a.id])]; if (!b?.alive || a.id === b.id || eq[a.id * Q + b.id] || fr[a.id * Q + b.id]) return; const r = getRel(a.id, b.id); if (r < 10) { addRel(a.id, b.id, -8); if (R() < .6) news('dip', `Инцидент на границе: ${a.name} — ${b.name}. Отношения портятся`, [a.id, b.id], capCell(a)); } else if (r > 45 && R() < .3 && !ally[a.id * Q + b.id]) { setAlly(a.id, b.id, 70); news('dip', `Оборонный союз: ${a.name} и ${b.name}`, [a.id, b.id]); } else addRel(a.id, b.id, 4); }
  function deter(a, b) { let s = 0; for (const z of C) if (z.alive && z.id !== a && ally[z.id * Q + b] && ally[z.id * Q + a] <= ally[z.id * Q + b]) s += z.pw * ally[z.id * Q + b] / 100; return s; }
  function spark() { // кто-то решает напасть
    let best = null; for (let t = 0; t < 14; t++) { const a = pick(C); if (!a.alive || a.id === S.me || warOn[a.id] && R() < .85 || a.lord >= 0 || R() * 7 > a.aggr) continue; const cand = nbr[a.id].concat(C.filter(c => c.alive && getRel(a.id, c.id) < -58 && (a.ships > 30 || a.tech > 80) && km(capCell(a), capCell(c)) < a.ships * 60).map(c => c.id)); for (const b of cand) { const B = C[b]; if (!B.alive || b === a.id || ally[a.id * Q + b] || eq[a.id * Q + b] || fr[a.id * Q + b] || truce(a.id, b)) continue; const r = getRel(a.id, b); if (r > (S.tension > 2 ? 10 : -15)) continue; // на друзей просто так не нападают
      const ratio = a.pw / (B.pw + .5), sc = (15 - r) / 100 * a.aggr / 5 * clamp(ratio - .8, 0, 2.2) / (1 + deter(a.id, b) / a.pw * 2.2) * (B.nukes ? .06 : 1) * rnd(.4, 1.6) * (b === S.me ? .7 : 1); if (sc > .16 && (!best || sc > best[2])) best = [a.id, b, sc]; } } if (best) declare(best[0], best[1]);
  }

  function royale() {
    const al = C.filter(c => c.alive); if (al.length === 1) { if (!S.done) { S.done = 1; news('peace', `${al[0].name} побеждает в королевской битве!`, [al[0].id], capCell(al[0])); S.prompts.push({ type: 'champ', who: al[0].id }); } return; }
    for (let t = 0; t < 3 && S.wars.length < Math.min(16, Math.ceil(al.length / 2.2)); t++) {
      const a = pick(al); if (a.id === S.me || warOn[a.id] || a.exh > 60 && al.length > 12) continue; let cand = nbr[a.id].filter(i => C[i].alive && !(eq[a.id * Q + i])); if (!cand.length || R() < .08) cand = al.filter(c => c !== a).sort((x, y) => km(capCell(a), capCell(x)) - km(capCell(a), capCell(y))).slice(0, 4).map(c => c.id);
      cand = cand.filter(i => C[i].pw < a.pw * 1.6 || al.length < 8); if (!cand.length) continue; declare(a.id, cand.sort((x, y) => C[x].pw * rnd(.4, 1.6) - C[y].pw * rnd(.4, 1.6))[0], 'annex');
    }
  }
  // Зомби: заражают соседние клетки. Чем плотнее армия на границе с ордой, тем хуже им идёт
  const zl = []; let zFull = true; const zin = new Uint8Array(N), zlen = new Float64Array(NC), zstr = new Float64Array(NC), zgot = new Float64Array(NC);
  const zadd = i => { if (!zin[i] && own[i] === ZOM && !edge[i]) { zin[i] = 1; zl.push(i); } };
  function assign(i, n) { // клетка целиком переходит к n
    const o = own[i], l = legal[i]; if (o === n && l === n) return; C[o].cells--; C[l].legal--; if (o === l) C[o].core--; own[i] = legal[i] = n; C[n].cells++; C[n].legal++; C[n].core++; ev.push({ k: 'flip', i }); touch(i); for (let d = 0; d < 4; d++) { const j = i + D4[d]; if (own[j] !== SEA) { touch(j); zadd(j); } } zadd(i);
  }
  function infect(i) { const l = legal[i], ct = cityIx[i]; zgot[l]++; assign(i, ZOM); if (ct >= 0) { const c = S.cities[ct]; c.hp = Math.min(c.hp, .3); if (c.pop > 700 || c.cap) news('zombie', `${c.name}: город захвачен зомби`, [l], c.cell); } }
  function outbreak(cell, r = 5) { // нулевой пациент
    if (own[cell] === SEA) return 'Нужна суша'; const first = !S.z; if (first) { S.z = { t: S.t, h: 3, cure: 0, dead: 0, mut: 0 }; C[ZOM].name = 'Зомби'; } const o = own[cell]; S.z.rush = S.t + 25; const x = cell % W, y = cell / W | 0, k = Math.round(r * U); if (cityIx[cell] >= 0) C[ZOM].cap = cityIx[cell]; else { const n = nearCity(cell, 400); if (n >= 0) C[ZOM].cap = n; }
    for (let b = -k; b <= k; b++) for (let a = -k; a <= k; a++) { const j = (y + b) * W + x + a; if (a * a + b * b <= k * k && own[j] !== undefined && own[j] !== SEA && own[j] !== ZOM && !edge[j]) infect(j); }
    const n = nearCity(cell, 20); news('zombie', `${first ? 'ЗОМБИ-ВИРУС! Первая вспышка' : 'Новая вспышка вируса'}: ${n >= 0 ? S.cities[n].name + ', ' : ''}${C[o]?.name ?? ''}`, o === ZOM ? [] : [o], cell); ev.push({ k: 'boom', cell, r: 4 }); return '';
  }
  function zombies() {
    const z = S.z; if (zFull) { zFull = false; for (const i of zl) zin[i] = 0; zl.length = 0; for (const i of LAND) if (own[i] === ZOM) for (let d = 0; d < 4; d++) if (own[i + D4[d]] !== ZOM && own[i + D4[d]] !== SEA) { zadd(i); break; } }
    const rush = z.rush > S.t ? 5 : 1, H0 = z.h * rush, pm = S.t - z.t < 40 ? .8 : S.t < z.rush ? .6 : 0; zlen.fill(0);
    for (let q = 0; q < zl.length; q++) {
      const i = zl[q]; let n = 0, j = -1; if (own[i] === ZOM) for (let d = 0; d < 4; d++) { const k = i + D4[d], o = own[k]; if (o !== ZOM && o !== SEA) { n++; zlen[o]++; if (j < 0 || R() < 1 / n) j = k; } }
      if (!n) { zin[i] = 0; zl[q--] = zl[zl.length - 1]; zl.pop(); continue; } if (edge[j]) continue;
      const o = own[j], str = zstr[o] || 1, p = Math.max(pm, H0 / (H0 + str)), hard = (ter[j] & 7) === 3 ? .5 : cityIx[j] >= 0 ? .4 : 1; let zn = 0; for (let d = 0; d < 4; d++) if (own[j + D4[d]] === ZOM) zn++;
      if (R() < .42 * p * hard * (.35 + .4 * zn) * (rad[j] ? .15 : 1)) infect(j); else if (R() < .3 * (1 - p) * (.35 + .35 * n) && p < .75) assign(i, o);
    }
  }
  function zombieDay() {
    const z = S.z, Z = C[ZOM]; for (const c of C) { if (!c.alive) continue; const k = c.id; zstr[k] = c.pw * (warOn[k] ? .45 : 1) / (zlen[k] / U + 4) * 1.1;
      if (zgot[k]) { const f = zgot[k] / (c.legal + zgot[k]), d = c.pop * f * .8; c.pop = Math.max(.0005, c.pop - d); c.gdp = Math.max(.001, c.gdp * (1 - f)); z.dead += d; S.civ += d * 1e6; c.civ += d * 1e6; c.exh = Math.min(100, c.exh + f * 30); zgot[k] = 0; if (c.legal > 0 && own[capCell(c)] !== k && !warOn[k]) fixCap(c); }
      if (zlen[k]) { c.troops = Math.max(.05, c.troops - zlen[k] / U * .0025 * z.h / (z.h + zstr[k])); if (k !== S.me) c.mob = Math.max(c.mob, c.legal && zlen[k] > 0 ? 2 : 0); if (c.miss > 10 && R() < .12) { const i = pick(zl); if (i !== undefined) { const f = strikeFrom(k, i, 'miss'); if (f >= 0) { c.miss -= 6; fly('miss', f, i, .7, { o: k, n: 6 }); } } } }
      if (!c.legal) { for (const i of ALAND) if (own[i] === k) { own[i] = legal[i]; } news('zombie', `${c.name}: страна съедена`, [k], capCell(c)); kill(k, -1); recount(); } }
    let w = 0, al = 0; for (const c of C) if (c.alive) { w += c.gdp0 * c.econ; al++; } z.w0 ||= w; if (z.cure < 100) { z.h += .055; z.cure += .2 * Math.min(1.3, w / z.w0) + (z.fund || 0); z.fund = (z.fund || 0) * .9; if (z.cure >= 100) { z.cure = 100; news('zombie', 'ЛЕКАРСТВО НАЙДЕНО! Орда слабеет, человечество идёт в наступление', []); } } else { z.rush = 0; z.h = Math.max(.15, z.h * .965); }
    const part = Z.cells / ALAND.length; if (z.cure < 100 && Math.floor(S.t - z.t) % 75 === 74) { z.mut++; z.h *= 1.18; news('zombie', `Вирус мутировал: зомби стали ${pick(['быстрее', 'сильнее', 'умнее', 'живучее'])}. Стадия ${z.mut + 1}`, []); }
    if (z.cure < 100 && R() < .004 + part * .05) { const c = pick(S.cities.filter(c => own[c.cell] !== ZOM && c.pop > 100)); if (c) { const old = z.rush; outbreak(c.cell, 2); z.rush = Math.max(old || 0, S.t + 10); } }
    if (Math.floor(S.t) % 12 === 0) ev.push({ k: 'part', ids: [ZOM, ...C.filter(c => c.alive && zlen[c.id]).map(c => c.id)] });
    if (z.cure < 60 && part < .012 && R() < (Z.cells ? .05 : 1)) { const c = pick(S.cities.filter(c => own[c.cell] !== ZOM && c.pop > 300)); if (c) outbreak(c.cell, 4); } // пока лекарства нет, вирус всплывает снова: кто-то улетел заражённым рейсом
    if (!Z.cells) { news('peace', `Человечество победило зомби. Погибло ${fmt(z.dead * 1e6)}`, []); S.prompts.push({ type: 'zend', win: 1, dead: z.dead, days: Math.floor(S.t - z.t), al }); S.z = null; neighbors(); } else if (!al) { S.prompts.push({ type: 'zend', win: 0, dead: z.dead, days: Math.floor(S.t - z.t), al }); S.z = null; }
  }
  function cleanse(cell, r, by) { const x = cell % W, y = cell / W | 0, k = Math.round(r * U); for (let b = -k; b <= k; b++) for (let a = -k; a <= k; a++) { const j = (y + b) * W + x + a; if (a * a + b * b <= k * k && own[j] === ZOM && !edge[j]) assign(j, C[orig[j]].alive ? orig[j] : by); } }
  function meteor(cell) { const x = Math.min(W - 2, cell % W + 170 * U | 0), y = Math.max(1, (cell / W | 0) - 210 * U | 0); fly('meteor', y * W + x, cell, 1.6, { o: -1, n: 1 }); news('nuke', 'Метеорит летит к Земле!', [], cell); }
  function quake(cell) {
    const x = cell % W, y = cell / W | 0; let dead = 0; for (const c of S.cities) { const d = Math.hypot(c.cell % W - x, (c.cell / W | 0) - y) / U; if (d > 16 || own[c.cell] === ZOM) continue; const f = 1 - d / 16, k = c.pop * 1e3 * f * rnd(.01, .06), V = C[own[c.cell]]; c.hp = Math.max(.05, c.hp - f * rnd(.4, .9)); V.pop = Math.max(.001, V.pop - k / 1e6); V.civ += k; V.stab = Math.max(5, V.stab - 6 * f); dead += k; ev.push({ k: 'strike', cell: c.cell, hits: 4, n: 4, kind: 'miss' }); }
    S.civ += dead; const n = nearCity(cell, 20); ev.push({ k: 'quake', cell }); news('inner', `Землетрясение${n >= 0 ? ': ' + S.cities[n].name : ''}. Погибло ${fmt(dead)}`, own[cell] === SEA || own[cell] === ZOM ? [] : [own[cell]], cell);
  }
  function worldWar() { const A = [['RUS', 'POL'], ['CHN', 'TWN'], ['PRK', 'KOR'], ['IRN', 'ISR']]; for (const [a, b] of A) { const w = declare(ix[a], ix[b], 'annex'); if (w) { w.sh = .3; } } for (const c of ['RUS', 'CHN', 'PRK', 'IRN']) for (const d of ['RUS', 'CHN', 'PRK', 'IRN']) if (c !== d) { setAlly(ix[c], ix[d], 85); setRel(ix[c], ix[d], 70); } for (const w of S.wars.slice()) { for (const c of ['RUS', 'CHN', 'PRK', 'IRN', 'BLR']) if (R() < .75 && !w.a.includes(ix[c]) && ix[c] !== S.me) joinWar(ix[c], w, 'a'); if (ix.USA !== S.me) joinWar(ix.USA, w, 'b'); } news('war', 'ТРЕТЬЯ МИРОВАЯ. Восток против Запада, фронты по всей планете', []); }

  // ---------- шаг ----------
  function step() {
    S.t += .25; S.phase = (S.phase + 1) % 4;
    for (let i = S.flights.length - 1; i >= 0; i--) if (S.flights[i].t1 <= S.t) { const f = S.flights[i]; S.flights.splice(i, 1); arrive(f); }
    for (let i = S.sched.length - 1; i >= 0; i--) if (S.sched[i].d <= S.t) { const q = S.sched[i]; S.sched.splice(i, 1); FN[q.fn](q.a); }
    if (S.wars.length) front(); else nF = 0; if (S.z) zombies();
    if (S.phase === 0) { if (S.wars.length) { if (Math.floor(S.t) % 5 === 0) components(); casualties(); } economy(); if (S.z) zombieDay(); politics(); ai(); if (S.nukes && Math.floor(S.t) % 3 === 0) { let n = 0; for (const i of radL) { if (!rad[i]) continue; if (--rad[i]) radL[n++] = i; if (!(rad[i] % 32)) ev.push({ k: 'flip', i }); } radL.length = n; } }
  }
  const drain = () => { const e = ev; ev = []; return e; };
  function save() { const { ...s } = S; return JSON.stringify({ v: 2, W, s, own: rle(own), legal: rle(legal), rad: rle(rad), rel: rle(Uint8Array.from(rel, v => v + 128)), ally: rle(ally) }); }
  function load(txt) { const o = JSON.parse(txt); if (o.v !== 2 || o.W !== W) throw Error('версия'); S = o.s; C = S.c; if (!C[ZOM]) C.push(mk(D.countries[ZOM], ZOM)); zFull = true; S.occ ||= []; unrle(o.own, own); unrle(o.legal, legal); unrle(o.rad, rad); radL = []; for (let i = 0; i < N; i++) if (rad[i]) radL.push(i); const t = unrle(o.rel, new Uint8Array(Q * Q)); for (let i = 0; i < t.length; i++) rel[i] = t[i] - 128; unrle(o.ally, ally); indexCities(); rebuild(); recount(); neighbors(); buildSea(); components(); ev = [{ k: 'full' }]; return S; }
  function fmt(n) { n = Math.max(0, n); return n >= 1e9 ? (n / 1e9).toFixed(1).replace('.', ',') + ' млрд' : n >= 1e6 ? (n / 1e6).toFixed(n < 1e7 ? 1 : 0).replace('.', ',') + ' млн' : n >= 1e4 ? Math.round(n / 1e3) + ' тыс' : n >= 1e3 ? (n / 1e3).toFixed(1).replace('.', ',') + ' тыс' : '' + Math.round(n); }
  function fmtB(b) { const s = b < 0 ? '−' : ''; b = Math.abs(b); return s + '$' + (b >= 1e3 ? (b / 1e3).toFixed(1).replace('.', ',') + ' трлн' : b >= 10 ? Math.round(b) + ' млрд' : b >= 1 ? b.toFixed(1).replace('.', ',') + ' млрд' : Math.round(b * 1e3) + ' млн'); }
  function paint(cell, r, id) { const x = cell % W, y = cell / W | 0; for (let b = -r; b <= r; b++) for (let a = -r; a <= r; a++) { const j = (y + b) * W + x + a; if (a * a + b * b > r * r || x + a < 0 || x + a >= W || own[j] === undefined || own[j] === SEA) continue; if (own[j] !== id || legal[j] !== id) { own[j] = legal[j] = id; ev.push({ k: 'flip', i: j }); } } }
  function afterPaint() { recount(); for (const c of C) { if (c.alive && !c.legal) kill(c.id, -1); else if (!c.alive && c.legal && c.id !== ZOM) { c.alive = true; c.troops = c.base * .5 + 1; c.stab = 55; } } for (const c of C) if (c.alive && !warOn[c.id]) fixCap(c); neighbors(); ev.push({ k: 'full', annex: 1 }); }
  return { U, ALAND, W, H, N, SEA, NC, Q, own, legal, orig, rad, ter, rel, ally, eq, fr, ix, ALLIANCES, GOAL, PROD, RANGE, init, step, drain, save, load, declare, joinWar, callAlly, endWar, leave, strike, landing, aid, sanction, setAlly, addRel, getRel, setRel, ZOM, outbreak, meteor, quake, worldWar, pactChance, give, outrage, guards, offensive, release, coup, nuke, paint, afterPaint, warsOf, foes, power, lost, expCap, km, fmt, fmtB, capCell, nearCity, strikeFrom, deter, news, truce, techM,  nbr: i => nbr[i], get S() { return S; }, get C() { return C; }, get warOn() { return warOn; }, get frontN() { return nF; }, frontCell: i => fc[i], frontAtk: i => fa[i] };
})();
if (typeof module !== 'undefined') module.exports = Sim;
