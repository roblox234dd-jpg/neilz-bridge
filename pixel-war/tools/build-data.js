// Собирает ../data.js из Natural Earth (границы, города, реки, озёра) и flag-icons.
// Запуск: node build-data.js <папка с x/ne_* и node_modules>
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const D = path.resolve(process.argv[2]);
const sf = require(D + '/node_modules/shapefile');
const read = n => sf.read(`${D}/x/${n}/${n}.shp`, `${D}/x/${n}/${n}.dbf`, { encoding: 'utf-8' });
const clean = s => String(s || '').replace(/\0/g, '').trim();

const W = 2264, U = W / 1600, // U — масштаб сетки относительно базовой 1600
  LON0 = -169, TOP = 80, BOT = -56;
const mil = lat => 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * lat * Math.PI / 180));
const K = W / (2 * Math.PI), yT = mil(TOP), H = Math.round((yT - mil(BOT)) * K);
const X = lon => { let v = lon - LON0; if (v < 0) v += 360; return v / 360 * W; };
const Y = lat => (yT - mil(Math.max(-85, Math.min(85, lat)))) * K;

// Зависимые территории -> суверен
const MERGE = { SOL: 'SOM', CYN: 'CYP', KAS: 'IND', HKG: 'CHN', MAC: 'CHN', ALD: 'FIN', GRL: 'DNK', FRO: 'DNK' };
const SOV = { US1: 'USA', GB1: 'GBR', FR1: 'FRA', NL1: 'NLD', NZ1: 'NZL', AU1: 'AUS' };
const NAMES = { KOR: 'Южная Корея', PRK: 'КНДР', CHN: 'Китай', ARE: 'ОАЭ', COD: 'ДР Конго', COG: 'Конго', CAF: 'ЦАР', BLR: 'Беларусь', MDA: 'Молдова', KOS: 'Косово', HTI: 'Гаити', KGZ: 'Кыргызстан', TKM: 'Туркменистан', DOM: 'Доминикана', BIH: 'Босния', PNG: 'Папуа — Новая Гвинея', SAH: 'Западная Сахара', STP: 'Сан-Томе', VCT: 'Сент-Винсент', KNA: 'Сент-Китс', ATG: 'Антигуа', FSM: 'Микронезия', MHL: 'Маршалловы о-ва', SYC: 'Сейшелы', BHS: 'Багамы', SLB: 'Соломоновы о-ва' };

// Оценки по открытым источникам, округлённо:
// армия тыс, резерв тыс, танки, артиллерия, самолёты, корабли, ПВО(батареи), ракеты, дроны, ЯО, технологии, воен.% ВВП, ВВП млрд, блок, агрессивность
const M = `USA 1330 800 4600 3000 2700 220 420 9000 12000 3700 95 3.4 30300 W 4
CHN 2035 1200 4700 8000 2400 240 520 6500 20000 600 82 1.7 19200 C 5
RUS 1320 2000 3400 6500 1400 130 480 3500 60000 4300 68 7 2100 R 7
UKR 880 900 900 2200 130 4 130 500 70000 0 64 30 190 W 1
IND 1460 1150 4000 8000 720 110 260 1600 6000 180 60 2.3 4100 N 4
PAK 650 550 2500 4000 420 40 120 900 4000 170 53 2.8 380 C 5
GBR 145 75 220 280 200 65 50 700 2500 225 87 2.4 3800 W 3
FRA 205 45 220 250 290 75 60 700 2500 290 87 2.1 3200 W 3
DEU 182 60 310 330 230 50 60 500 3000 0 84 2.1 4700 W 1
ITA 165 20 200 300 240 70 45 350 1500 0 78 1.6 2400 W 1
ESP 120 15 320 350 170 60 40 250 1000 0 75 1.4 1750 W 1
POL 210 350 900 1100 130 35 60 400 6000 0 74 4.5 980 W 2
TUR 360 380 2230 2700 300 95 110 900 15000 0 70 2.3 1400 T 5
GRC 143 220 1340 1700 230 60 70 250 700 0 66 3.1 260 W 2
ROU 72 55 380 850 70 25 35 120 700 0 58 2.3 400 W 1
HUN 32 20 200 130 30 0 18 60 300 0 60 2.1 230 W 1
CZE 28 25 110 150 45 0 14 60 400 0 66 2 340 W 1
NLD 41 6 18 60 70 28 20 150 600 0 80 2 1200 W 1
BEL 25 6 0 30 50 12 8 50 200 0 74 1.4 670 W 1
SWE 25 35 120 80 95 38 25 150 900 0 82 2.2 620 W 1
FIN 24 870 200 1500 90 28 45 200 1500 0 78 2.4 300 W 1
NOR 25 40 44 90 45 24 22 150 700 0 80 2.2 500 W 1
DNK 20 44 44 50 45 18 12 80 400 0 78 2.6 430 W 1
PRT 24 24 34 100 35 16 8 40 200 0 65 1.6 300 W 1
EST 7 40 0 80 0 3 6 40 500 0 62 3.4 43 W 1
LVA 8 36 0 60 0 3 5 30 400 0 58 3.3 45 W 1
LTU 16 28 0 110 3 4 7 40 500 0 60 3.2 82 W 1
BLR 62 290 530 800 75 0 45 160 900 0 50 2.3 75 R 4
KAZ 40 60 350 800 110 4 30 80 400 0 46 .8 300 R 1
UZB 50 60 340 600 65 0 20 40 300 0 40 2.5 130 N 1
ARM 45 210 170 350 18 0 25 40 500 0 43 5.5 26 N 2
AZE 68 300 480 900 45 12 35 130 2500 0 52 4.6 78 T 5
GEO 25 50 140 250 10 2 12 20 150 0 40 1.8 35 N 1
SRB 28 50 250 480 40 0 20 60 400 0 48 2.4 90 N 3
ISR 170 465 1370 900 340 40 90 1500 8000 90 90 6 580 S 6
IRN 610 350 1600 5500 320 65 140 3200 14000 0 55 2.7 400 I 6
IRQ 195 80 500 900 70 4 20 60 500 0 38 3 265 N 2
SYR 80 60 350 700 10 1 10 30 400 0 28 4 20 N 2
LBN 60 30 120 300 0 1 2 100 900 0 30 3 28 N 1
JOR 100 65 800 700 60 1 25 60 400 0 48 4.8 55 S 1
SAU 257 0 1050 1400 420 34 130 500 2500 0 62 7 1100 G 4
ARE 65 0 380 350 200 30 60 300 1500 0 68 4 550 G 3
QAT 17 15 110 80 110 12 40 100 400 0 65 5 220 G 1
KWT 18 24 350 250 70 10 30 60 200 0 55 5 165 G 1
OMN 43 0 110 250 60 14 15 60 200 0 50 5.5 110 G 1
YEM 40 250 350 700 15 1 15 350 2500 0 28 6 18 I 5
EGY 440 480 3600 4500 480 85 120 400 1500 0 55 1.2 390 S 3
DZA 130 150 1500 1200 210 40 70 250 800 0 50 8 265 N 3
MAR 196 150 900 1500 100 28 25 100 700 0 50 3.6 160 S 3
TUN 36 0 85 300 40 8 6 10 80 0 38 2.6 53 N 1
LBY 40 80 200 600 25 3 8 20 300 0 30 5 47 N 3
SDN 110 85 330 700 60 2 8 20 500 0 28 6 32 N 5
SDS 90 0 80 150 3 0 2 5 50 0 18 3 5 N 4
ETH 180 100 350 800 45 0 15 30 700 0 35 1 110 N 5
ERI 120 120 250 700 15 2 6 15 50 0 25 10 2.4 R 5
SOM 20 0 15 60 0 0 0 5 60 0 17 3 12 N 2
KEN 25 5 110 120 35 5 4 10 100 0 38 1 125 S 1
NGA 145 30 280 450 60 20 8 20 300 0 38 1 200 N 3
ZAF 70 15 180 160 45 18 10 40 200 0 55 .7 410 N 1
AGO 107 0 280 550 90 4 15 20 80 0 34 1.3 110 N 1
COD 135 30 160 350 12 1 3 5 80 0 22 1.3 75 N 2
RWA 33 0 40 120 0 0 3 10 100 0 32 1.6 14 N 6
MLI 40 0 30 80 10 0 1 2 100 0 24 4 21 R 3
BFA 22 0 10 50 8 0 1 2 80 0 22 4.5 22 R 3
NER 28 0 8 50 5 0 1 2 60 0 21 2.3 20 R 3
TCD 40 0 60 80 12 0 1 2 30 0 24 3 18 N 3
JPN 247 56 520 480 330 160 75 900 1500 0 88 1.6 4200 W 1
KOR 500 3100 2230 6500 410 150 130 3000 4000 0 86 2.7 1870 W 2
PRK 1280 600 4000 9000 480 160 160 1500 3000 50 42 25 28 R 7
TWN 169 1650 1000 1600 290 90 90 1200 2500 0 78 2.5 800 W 1
VNM 450 5000 1400 2500 70 60 50 150 700 0 50 2 470 N 2
PHL 145 130 20 300 25 60 6 50 200 0 45 1.3 480 W 1
IDN 400 400 320 450 100 130 20 100 500 0 52 .8 1430 N 1
MYS 113 52 70 200 50 50 10 40 150 0 54 1 440 N 1
SGP 51 250 170 200 100 30 25 120 400 0 80 2.8 550 W 1
THA 360 200 400 1100 110 70 15 60 400 0 52 1.2 550 N 2
MMR 150 20 400 900 90 60 10 40 400 0 34 4 75 C 4
KHM 124 0 250 600 0 12 4 10 100 0 30 2 49 C 3
BGD 165 60 320 500 60 45 8 40 150 0 40 1 470 N 1
LKA 130 6 60 200 12 35 3 10 60 0 38 1.5 90 N 1
AFG 170 0 60 200 5 0 1 10 60 0 20 6 17 N 5
MNG 10 137 170 300 10 0 3 5 20 0 34 .7 25 N 0
AUS 58 32 59 90 140 45 12 250 700 0 84 2 1800 W 1
NZL 9 3 0 20 10 9 1 10 60 0 74 1.1 260 W 0
CAN 65 28 75 130 90 45 8 60 500 0 80 1.5 2250 W 1
MEX 280 80 0 200 60 60 4 20 200 0 48 .6 1700 N 1
CUB 49 39 400 800 30 8 25 40 100 0 34 3 100 R 2
VEN 123 220 300 400 60 25 30 60 300 0 38 1 110 R 5
COL 268 35 0 150 60 40 5 30 300 0 48 3 420 N 1
BRA 366 1340 400 1000 170 70 15 100 700 0 55 1.1 2200 N 1
ARG 72 0 230 350 60 32 6 30 150 0 50 .6 640 N 2
CHL 70 40 240 300 80 40 10 60 250 0 60 1.5 340 N 1
PER 81 188 150 300 60 35 8 30 100 0 45 1 300 N 1
BOL 34 0 50 100 15 0 2 5 30 0 32 1.4 50 N 2
CHE 20 130 134 130 55 0 12 60 300 0 84 .8 940 N 0
AUT 16 110 56 100 15 0 5 20 150 0 74 1 530 N 0
BGR 37 3 90 350 25 14 15 40 150 0 52 2.1 115 W 1
HRV 14 20 74 150 14 10 5 20 200 0 58 1.9 92 W 1
SVK 13 0 45 70 14 0 8 25 200 0 58 2 145 W 1
IRL 8 2 0 20 0 6 1 0 40 0 70 .3 600 N 0
KOS 5 3 0 40 0 0 1 2 80 0 36 1.7 11 W 1
PSX 30 20 0 50 0 0 0 200 300 0 22 8 13 N 4`;
const BLOC = { W: 'LUX ISL ALB MNE MKD SVN MLT CYP', R: 'TJK KGZ NIC', C: 'LAO', G: 'BHR' };

const hill = [ // [уровень, ширина°, точки lon,lat...]
  [3, 3.2, 73, 36, 79, 31.5, 85, 28.5, 92, 28, 97, 28.5], [3, 5, 80, 34, 90, 33, 98, 32], [2, 2.5, 76, 42, 82, 43, 88, 44], [3, 1.8, 66, 35, 71, 36.5, 74, 38.5],
  [2, .9, 6.5, 44.5, 7.5, 46, 10.5, 46.8, 14, 47], [2, .7, 20, 49.2, 24, 48.2, 25.5, 46, 23, 45.4], [3, .8, 39.5, 43.8, 43, 43, 47, 41.8], [2, 1.4, 40, 39.5, 44, 38.5, 48, 35, 52, 31.5, 56, 28.5],
  [2, 1.3, 31, 37.2, 36, 39, 41, 40.5], [2, 1.5, 60, 66, 59, 60, 58.5, 54], [3, 1.6, -78, -1, -77, -10, -70, -17, -67, -23, -70, -32, -72, -45], [2, 1.3, -76, 5, -73, 8],
  [2, 3, -120, 54, -114, 47, -107, 40, -106, 35], [1, 2, -81, 36, -75, 42], [2, 1.8, -106, 28, -101, 20, -97, 17], [2, 1.2, 14, 44.3, 18, 43.3, 21, 41, 22, 39.3], [2, .7, -1.5, 42.8, 2, 42.4],
  [2, 2, 37.5, 13, 39, 9, 37, 6], [1, 1.5, 29.5, -1, 29.5, -5], [2, 1, -6, 32, 0, 33.5, 6, 35.5], [1, .9, 8, 60, 13, 64, 18, 68], [1, 3, 100, 52, 110, 54, 118, 56], [2, 3, 130, 64, 140, 62, 150, 64],
  [1, 2.4, 98, 22, 102, 20, 106, 15], [1, 2, 103, 26, 108, 27], [1, 1, 126.5, 41, 128.5, 38], [1, .8, 137.5, 35.8, 139.5, 38], [1, .8, 14, 42, 16, 40], [2, 1.2, 138, -4, 144, -6], [1, 1.5, 44, 15, 43, 18], [2, 1.2, 69, 32, 67.5, 29]];
const sand = [[-14, 14, 17, 30], [14, 34, 18, 30], [38, 55, 18, 30], [54, 63, 38, 44], [80, 88, 37, 41], [97, 111, 40, 45], [118, 138, -30, -20], [53, 61, 29, 34], [14, 22, -27, -20]];

const LAND_NONE = 255;
(async () => {
  const cs = await read('ne_50m_admin_0_countries');
  const poly = {}, meta = {};
  for (const f of cs.features) {
    const p = f.properties, a3 = clean(p.ADM0_A3); if (a3 === 'ATA') continue;
    let t = MERGE[a3] || SOV[clean(p.SOV_A3)] || a3; if (a3 === 'IOA' || a3 === 'ATC') t = 'AUS';
    (poly[t] ||= []).push(...(f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates));
    if (t === a3) meta[t] = { a2: clean(p.ISO_A2_EH).toLowerCase(), name: NAMES[t] || clean(p.NAME_RU), pop: p.POP_EST / 1e6, gdp: p.GDP_MD / 1e3, region: clean(p.SUBREGION) };
  }
  const codes = Object.keys(meta).sort(), ix = Object.fromEntries(codes.map((c, i) => [c, i]));
  const own = new Uint8Array(W * H).fill(LAND_NONE), ter = new Uint8Array(W * H);
  const fill = (rings, set) => { // even-odd по центрам ячеек
    const pts = rings.map(r => { let px = null; return r.map(([lo, la]) => { let x = X(lo); if (px !== null) { while (x - px > W / 2) x -= W; while (px - x > W / 2) x += W; } px = x; return [x, Y(la)]; }); });
    let y0 = 1e9, y1 = -1e9, ax = 0, n = 0; for (const [x, y] of pts[0]) { y0 = Math.min(y0, y); y1 = Math.max(y1, y); ax += x; n++; }
    let cnt = 0;
    for (let y = Math.max(0, Math.floor(y0)); y <= Math.min(H - 1, Math.ceil(y1)); y++) {
      const xs = [], yc = y + .5;
      for (const r of pts) for (let i = 1; i < r.length; i++) { const [x1, a] = r[i - 1], [x2, b] = r[i]; if ((a <= yc) !== (b <= yc)) xs.push(x1 + (yc - a) / (b - a) * (x2 - x1)); }
      xs.sort((a, b) => a - b);
      for (let i = 0; i + 1 < xs.length; i += 2) for (let x = Math.ceil(xs[i] - .5); x + .5 < xs[i + 1]; x++) { set(y * W + ((x % W) + W) % W); cnt++; }
    }
    return [cnt, ax / n, (y0 + y1) / 2];
  };
  const order = codes.slice().sort((a, b) => (meta[b].pop) - (meta[a].pop));
  for (const c of order) for (const rings of poly[c]) fill(rings, i => own[i] = ix[c]);
  // Крым — в международно признанных границах
  for (let i = 0; i < own.length; i++) if (own[i] === ix.RUS) { const x = i % W + .5, y = (i / W | 0) + .5; if (x > X(32.3) && x < X(36.62) && y > Y(46.15) && y < Y(44.3)) own[i] = ix.UKR; }
  for (const f of (await read('ne_50m_lakes')).features) if (f.properties.scalerank <= 1) for (const r of (f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates)) fill(r, i => own[i] = LAND_NONE);
  const count = new Int32Array(256); for (const o of own) count[o]++;
  for (const c of order) if (count[ix[c]] < 12) { // микрогосударства: гарантируем минимум клеток
    const best = poly[c].map(r => fill(r, () => { })).sort((a, b) => b[0] - a[0]);
    const sz = [3, 3, 4][Math.min(2, meta[c].pop > .4 ? 2 : 1)];
    for (const [, x, y] of best.slice(0, 1)) for (let a = 0; a < sz; a++) for (let b = 0; b < sz; b++) { const i = (Math.floor(y - sz / 2 + .5) + a) * W + Math.floor(((x - sz / 2 + .5) % W + W) % W) + b; if (own[i] === 255 || count[own[i]] > 40) own[i] = ix[c]; }
  }
  // рельеф
  const stamp = (x, y, r, f) => { for (let b = Math.floor(y - r); b <= y + r; b++) for (let a = Math.floor(x - r); a <= x + r; a++) if (b >= 0 && b < H && (a - x) ** 2 + (b - y) ** 2 <= r * r) f(b * W + ((a % W) + W) % W, Math.hypot(a - x, b - y) / r); };
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (const [lv, wd, ...p] of hill) for (let i = 0; i + 3 < p.length; i += 2) {
    const x1 = X(p[i]), y1 = Y(p[i + 1]), x2 = X(p[i + 2]), y2 = Y(p[i + 3]), n = Math.ceil(Math.hypot(x2 - x1, y2 - y1));
    for (let t = 0; t <= n; t++) stamp(x1 + (x2 - x1) * t / n, y1 + (y2 - y1) * t / n, wd * W / 360, (j, d) => { if (rnd() > d * d * .35) ter[j] = Math.max(ter[j], d > .7 ? Math.max(1, lv - 1) : lv); });
  }
  for (const [a, b, c, d] of sand) { const cx = (X(a) + X(b)) / 2, rx = (X(b) - X(a)) / 2, cy = (Y(c) + Y(d)) / 2, ry = (Y(c) - Y(d)) / 2; for (let y = Math.floor(cy - ry); y < cy + ry; y++) for (let x = Math.floor(cx - rx); x < cx + rx; x++) if (((x - cx) / rx) ** 4 + ((y - cy) / ry) ** 4 < 1 && !ter[y * W + x]) ter[y * W + x] = 4; }
  for (let y = 0; y < Y(58); y++) for (let x = 0; x < W; x++) if (!ter[y * W + x]) ter[y * W + x] = 5;
  for (const f of (await read('ne_50m_rivers_lake_centerlines')).features) { if (f.properties.scalerank > 4) continue; for (const l of (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.coordinates)) for (let i = 1; i < l.length; i++) { const x1 = X(l[i - 1][0]), y1 = Y(l[i - 1][1]), x2 = X(l[i][0]), y2 = Y(l[i][1]), n = Math.ceil(Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1))) + 1; if (n > 200) continue; for (let t = 0; t <= n; t++) { const j = Math.floor(y1 + (y2 - y1) * t / n) * W + Math.floor(x1 + (x2 - x1) * t / n); if (j >= 0 && j < ter.length) ter[j] |= 8; } } }
  // города
  const pl = (await read('ne_10m_populated_places')).features.map(f => f.properties).map(p => ({ n: clean(p.NAME_RU) || clean(p.NAME), a: clean(p.ADM0_A3), pop: p.POP_MAX / 1e3, cap: clean(p.FEATURECLA) === 'Admin-0 capital', lo: p.LONGITUDE, la: p.LATITUDE })).sort((a, b) => (b.cap - a.cap) || b.pop - a.pop);
  const cities = [];
  codes.forEach((c, k) => {
    const n = own.reduce((s, o) => s + (o === k), 0), max = Math.max(1, Math.min(18, Math.round(Math.sqrt(n) / 7 / U + Math.sqrt(meta[c].pop) / 1.6 + 1))), got = [];
    const crimea = p => c === 'UKR' && /Севастополь|Симферополь/.test(p.n);
    for (const p of pl) {
      if (got.length >= max) break; if (MERGE[p.a] === c || p.a === c || crimea(p)); else continue; if (c === 'RUS' && /Севастополь|Симферополь/.test(p.n)) continue;
      if (p.cap && got.length || c === 'DNK' && /Нуук/.test(p.n)) { if (got.some(g => g.cap)) p.cap = false; }
      let x = Math.floor(X(p.lo)), y = Math.floor(Y(p.la)), b = null;
      for (let dy = -13; dy <= 13; dy++) for (let dx = -13; dx <= 13; dx++) { const j = (y + dy) * W + x + dx; if (own[j] === k && (!b || dx * dx + dy * dy < b[0])) b = [dx * dx + dy * dy, x + dx, y + dy]; }
      if (!b || got.some(g => Math.hypot(g.x - b[1], g.y - b[2]) < 5.6)) continue;
      got.push({ n: p.n, x: b[1], y: b[2], pop: Math.round(p.pop), cap: p.cap });
    }
    if (!got.length) { const j = own.indexOf(k); got.push({ n: meta[c].name, x: j % W, y: j / W | 0, pop: 5 }); }
    if (!got.some(g => g.cap)) got[0].cap = true;
    for (const g of got) cities.push([g.n, k, g.x, g.y, Math.max(3, g.pop), g.cap ? 1 : 0]);
  });
  const T = {}; for (const l of M.split('\n')) { const [c, ...v] = l.split(' '); if (!(c in ix)) throw c; T[c] = v.map((q, i) => i === 13 ? q : +q); }
  const POP = { USA: 341, RUS: 144, CHN: 1409, IND: 1450, UKR: 33, PAK: 251, NGA: 230, IDN: 283, BRA: 212, ETH: 130, EGY: 116, COD: 108, BGD: 173 };
  const out = codes.map(c => {
    const m = meta[c], pop = POP[c] || m.pop, t = T[c]; let r;
    if (t) r = t; else {
      const g = m.gdp * 1.25, pc = g * 1e3 / Math.max(.001, pop), a = Math.max(.1, Math.min(60, pop * 1.8)), tech = Math.round(Math.max(14, Math.min(72, 20 * Math.log10(pc) - 32)));
      const q = Math.min(1.2, g / 100), bl = Object.keys(BLOC).find(b => BLOC[b].split(' ').includes(c)) || 'N';
      r = [+a.toFixed(1), +(a * 1.5).toFixed(1), Math.round(a * q), Math.round(a * 3 * Math.min(1, q + .2)), Math.round(a * .5 * q), Math.round(q * 6), Math.round(q * 6), Math.round(q * 15), Math.round(a * 3 * q), 0, tech, 1.5, +g.toFixed(2), bl, 2];
    }
    return [c, m.name, +pop.toFixed(3), m.region, ...r];
  });
  const rle = a => { const b = []; for (let i = 0; i < a.length;) { let n = 1; while (i + n < a.length && a[i + n] === a[i]) n++; b.push(a[i]); let v = n; while (v > 127) { b.push(v & 127 | 128); v >>= 7; } b.push(v); i += n; } return Buffer.from(b).toString('base64'); };
  for (let i = 0; i < own.length; i++) if (own[i] === 255) ter[i] = 0;
  // флаги
  const { chromium } = require('playwright'), FW = 160, FH = 120, COLS = 16;
  const br = await chromium.launch(), pg = await br.newPage();
  const uris = codes.map(c => 'data:image/svg+xml;base64,' + fs.readFileSync(`${D}/node_modules/flag-icons/flags/4x3/${meta[c].a2}.svg`).toString('base64'));
  const png = await pg.evaluate(async ([u, w, h, n]) => { const cv = document.createElement('canvas'); cv.width = w * n; cv.height = h * Math.ceil(u.length / n); const g = cv.getContext('2d'); let i = 0; for (const s of u) { const im = new Image(w, h); im.src = s; await im.decode(); g.drawImage(im, i % n * w, (i / n | 0) * h, w, h); i++; } return cv.toDataURL('image/png').split(',')[1]; }, [uris, FW, FH, COLS]);
  await br.close();
  const tmp = D + '/flags.png'; fs.writeFileSync(tmp, Buffer.from(png, 'base64'));
  execFileSync('python3', ['-I', '-c', 'import sys;from PIL import Image;Image.open(sys.argv[1]).convert("RGB").quantize(200,dither=0).save(sys.argv[1],optimize=True)', tmp]);
  const J = JSON.stringify;
  fs.writeFileSync(__dirname + '/../data.js', `// Сгенерировано tools/build-data.js. Карта и города: Natural Earth (public domain). Флаги: flag-icons (MIT).
// Цифры по армиям и экономике — округлённые игровые оценки.
const DATA={W:${W},H:${H},LON0:${LON0},TOP:${TOP},FW:${FW},FH:${FH},COLS:${COLS},
// код, имя, население млн, регион, армия, резерв, танки, арта, авиация, флот, ПВО, ракеты, дроны, ЯО, технологии, воен.%, ВВП млрд, блок, агрессия
countries:[\n${out.map(J).join(',\n')}\n],
// имя, страна, x, y, население тыс, столица
cities:[\n${cities.map(J).join(',\n')}\n],
own:"${rle(own)}",
ter:"${rle(ter)}",
flags:"data:image/png;base64,${fs.readFileSync(tmp).toString('base64')}"};
if(typeof module!=='undefined')module.exports=DATA;
`);
  const cc = new Int32Array(256); for (const o of own) cc[o]++;
  console.log(W, H, codes.length, cities.length, 'land', own.length - cc[255], 'size', fs.statSync(__dirname + '/../data.js').size, 'мало клеток:', codes.filter((c, i) => cc[i] < 4).map(c => c + cc[ix[c]]).join(' '));
  console.log(cities.filter(c => c[1] === ix.UKR || c[1] === ix.DNK || c[1] === ix.ISR).map(c => c[0] + (c[5] ? '*' : '')).join(', '));
})();
