// Draws the painted textures (face, skin, cloth) as SVG and rasterises them with Chromium.
// Shapes are traced from the reference sheet. Usage: node textures.mjs
import { createRequire } from 'module';
import { fileURLToPath } from 'url';
import path from 'path';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'textures');

/* ---------- face decals: eye base / lashes / brows, in "eye crop" units (ref px * 4) ---------- */
const irisGroup = (cx, hl) => `
  <clipPath id="ir${hl}"><ellipse cx="${cx}" cy="580" rx="127" ry="130"/></clipPath>
  <g clip-path="url(#open${hl})"><g clip-path="url(#ir${hl})">
    <ellipse cx="${cx}" cy="580" rx="127" ry="130" fill="url(#iris)"/>
    <path d="M${cx-112},640 C${cx-70},560 ${cx+70},560 ${cx+112},640 L${cx+90},720 L${cx-90},720Z" fill="#58a53b"/>
    <path d="M${cx-96},655 C${cx-60},590 ${cx+60},590 ${cx+96},655 L${cx+80},720 L${cx-80},720Z" fill="#7cbf47" opacity=".75"/>
    <ellipse cx="${cx+8}" cy="694" rx="64" ry="62" fill="#c3da6c"/>
    <ellipse cx="${cx+8}" cy="706" rx="40" ry="38" fill="#e2e58e" opacity=".8"/>
    <path d="M${cx-140},430 H${cx+140} V520 C${cx+60},545 ${cx-60},545 ${cx-140},520Z" fill="#0b2c18" opacity=".55"/>
    <ellipse cx="${cx+6}" cy="578" rx="34" ry="43" fill="#0c3a20"/>
    <ellipse cx="${cx+6}" cy="590" rx="22" ry="26" fill="#15512b"/>
    <ellipse cx="${cx}" cy="580" rx="123" ry="126" fill="none" stroke="#0d3320" stroke-width="10"/></g>
    <g fill="#fff"><ellipse cx="${cx-98}" cy="551" rx="33" ry="22" transform="rotate(-14 ${cx-98} 551)"/>
    <circle cx="${cx+4}" cy="530" r="9" fill="#f6f7cf"/><circle cx="${cx+84}" cy="546" r="5" fill="#cfe8a8"/>
    <path d="M${cx+80},632 l14,-13 13,12 -14,14z" fill="#f6fbe2"/></g>
  </g>`;
const scl = 'M140,536 C170,602 214,664 292,686 L492,684 C536,662 566,622 580,560 L520,470 C430,450 250,450 140,536Z';
const lash = `M30,516 C62,510 100,500 166,464 C152,456 142,448 131,438 C160,446 190,448 214,442 C250,432 300,429 350,431
  C430,434 500,456 584,520 C566,512 552,506 540,500 C560,520 580,546 597,574 C570,560 545,545 516,520
  C480,494 430,484 380,482 C300,480 220,500 146,540 C156,572 174,604 197,637 C152,612 116,580 92,541 C72,532 52,524 30,516Z`;
const crease = 'M222,422 C300,394 400,390 480,412 C520,424 552,446 580,474 C548,452 516,434 478,422 C400,400 300,402 222,422Z';
const brow = 'M38,238 C130,130 262,55 412,56 C520,58 574,100 630,178 C566,140 486,124 404,125 C262,128 124,168 38,238Z';
const mir = s => `<g transform="translate(1502 0) scale(-1 1)">${s}</g>`;
const eyeBase = s => `<path d="${scl}" fill="#fdfbfb"/><path d="M140,536 C250,450 430,450 520,470 L580,560 C500,510 300,505 160,572Z" fill="#cfc4d0"/>${s ?? ''}`;
const lower = `<path d="M206,652 C222,664 234,670 250,677" stroke="#b86a5e" stroke-width="5" fill="none" stroke-linecap="round"/>
  <path d="M286,687 C350,692 440,692 500,683" stroke="#7d3b38" stroke-width="6" fill="none" stroke-linecap="round"/>`;
const face = `<svg xmlns="http://www.w3.org/2000/svg" width="2048" height="2048"><defs>
  <linearGradient id="iris" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f3b20"/><stop offset=".45" stop-color="#22682f"/><stop offset="1" stop-color="#3f9238"/></linearGradient>
  <linearGradient id="lash" gradientUnits="userSpaceOnUse" x1="30" y1="0" x2="600" y2="0"><stop offset="0" stop-color="#7a2f26"/><stop offset=".3" stop-color="#34130f"/><stop offset=".75" stop-color="#1b0909"/><stop offset="1" stop-color="#5c2420"/></linearGradient>
  <clipPath id="openL"><path d="${scl}"/></clipPath><clipPath id="openR"><path d="${scl}" transform="translate(1502 0) scale(-1 1)"/></clipPath></defs>
  <g transform="scale(${2048/1502})">
   <g transform="translate(0 -370)">${eyeBase()}${mir(eyeBase())}${irisGroup(392,'L')}${irisGroup(1112,'R')}${lower}${mir(lower)}</g>
   <g transform="translate(0 -10)"><path d="${lash}" fill="url(#lash)"/><path d="${crease}" fill="#b5665a"/>
     ${mir(`<path d="${lash}" fill="url(#lash)"/><path d="${crease}" fill="#b5665a"/>`)}</g>
   <g transform="translate(0 700)">${[0,1].map(i=>{const p=`<path d="${brow}" fill="#b56356" stroke="#6d2a27" stroke-width="6" stroke-linejoin="round"/>`;return i?mir(p):p}).join('')}</g>
  </g></svg>`;

/* ---------- skin + front-projected face: u = .5 + x/.24, v(top) = 1-(z+.02)/.28 ---------- */
const S = 2048, X = x => (0.5 + x/0.24)*S, Y = z => (1-(z+0.02)/0.28)*S, kx = S/0.24, ky = S/0.28;
const hatch = sx => [0,1,2,3,4].map(i=>{const x=sx*0.0435+(i-2)*0.0052;return `<path d="M${X(x-0.0022)},${Y(0.0555)} L${X(x+0.0022)},${Y(0.0645)}" stroke="#ee8d80" stroke-width="7" stroke-linecap="round" opacity=".8"/>`}).join('');
const skin = `<svg xmlns="http://www.w3.org/2000/svg" width="${S}" height="${S}"><defs>
  <filter id="b" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="34"/></filter><filter id="b2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter></defs>
  <rect width="${S}" height="${S}" fill="#fde6d8"/>
  ${[-1,1].map(s=>`<ellipse cx="${X(s*0.0435)}" cy="${Y(0.06)}" rx="${0.0175*kx}" ry="${0.0085*ky}" fill="#fba99b" opacity=".62" filter="url(#b)"/>${hatch(s)}`).join('')}
  <path d="M${X(-0.0004)},${Y(0.0735)} C${X(-0.0022)},${Y(0.067)} ${X(-0.0044)},${Y(0.063)} ${X(-0.0042)},${Y(0.0605)} C${X(-0.003)},${Y(0.0585)} ${X(-0.001)},${Y(0.0555)} ${X(0)},${Y(0.0545)} Z" fill="#f3ae97" opacity=".8" filter="url(#b2)"/>
  <path d="M${X(0.0003)},${Y(0.0665)} Q${X(-0.0016)},${Y(0.0605)} ${X(0.0002)},${Y(0.0565)} Q${X(0.0002)},${Y(0.061)} ${X(0.0003)},${Y(0.0665)}Z" fill="#8f4a40"/>
  <path d="M${X(-0.0178)},${Y(0.0405)} C${X(-0.009)},${Y(0.0315)} ${X(0.009)},${Y(0.0315)} ${X(0.0178)},${Y(0.0405)}" fill="none" stroke="#5a2520" stroke-width="13" stroke-linecap="round"/>
  <path d="M${X(-0.0045)},${Y(0.0275)} Q${X(0)},${Y(0.0262)} ${X(0.0045)},${Y(0.0275)}" fill="none" stroke="#eba590" stroke-width="11" stroke-linecap="round" opacity=".7" filter="url(#b2)"/>
  </svg>`;

/* ---------- cloth atlas ---------- */
const R = (x,y,w,h,f,o='') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}" ${o}/>`;
const L = (d,c,w,o=1) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" opacity="${o}"/>`;
const BL='#a9696e', BLd='#8b5259', LN='#5d3138';
const cloth = `<svg xmlns="http://www.w3.org/2000/svg" width="2048" height="2048"><defs>
  <linearGradient id="bz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ad6d71"/><stop offset=".45" stop-color="#a5666b"/><stop offset="1" stop-color="#a0626a"/></linearGradient>
  <linearGradient id="sl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ad6d71"/><stop offset="1" stop-color="#9f6269"/></linearGradient>
  <linearGradient id="sh" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d8d1e4"/><stop offset=".3" stop-color="#f6f1f8"/><stop offset=".75" stop-color="#f3eef6"/><stop offset="1" stop-color="#c9c1da"/></linearGradient>
  <linearGradient id="rd" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a81a28"/><stop offset=".25" stop-color="#cb2632"/><stop offset=".75" stop-color="#c8242f"/><stop offset="1" stop-color="#9d1825"/></linearGradient>
  <linearGradient id="pl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#272845"/><stop offset=".16" stop-color="#34365a"/><stop offset=".8" stop-color="#3a3d64"/><stop offset="1" stop-color="#43466f"/></linearGradient>
  <linearGradient id="bw" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c3bdd8"/><stop offset=".4" stop-color="#e6e2f0"/><stop offset="1" stop-color="#f3f0f8"/></linearGradient>
  <linearGradient id="bt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#bdb6d3"/><stop offset=".35" stop-color="#dedaeb"/><stop offset="1" stop-color="#ece8f4"/></linearGradient>
  <linearGradient id="sk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34323f"/><stop offset="1" stop-color="#292733"/></linearGradient>
  <radialGradient id="gd" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#f3bd7c"/><stop offset=".5" stop-color="#d28f4c"/><stop offset="1" stop-color="#8f5526"/></radialGradient>
  <filter id="b"><feGaussianBlur stdDeviation="12"/></filter>
  </defs>
  <rect width="2048" height="2048" fill="${BL}"/>
  <!-- blazer torso: u = arc from the wearer's left front edge round the back to the right front edge -->
  ${R(0,0,1024,768,'url(#bz)')}
  ${[0.105,0.895].map(u=>L(`M${u*1024},330 C${u*1024+(u<.5?-4:4)},470 ${u*1024+(u<.5?8:-8)},560 ${u*1024+(u<.5?14:-14)},768`,LN,3,.55)).join('')}
  ${[0.27,0.73].map(u=>L(`M${u*1024},250 V768`,LN,3.5,.6)).join('')}
  ${L('M512,60 V768',LN,3.5,.6)}${[0.4,0.6].map(u=>L(`M${u*1024},200 Q${(u<.5?u+.02:u-.02)*1024},460 ${u*1024},768`,LN,3,.45)).join('')}
  ${L('M0,752 H1024',LN,3,.35)}
  <!-- sleeve --> ${R(1024,0,512,768,'url(#sl)')}${L('M1030,660 H1530',LN,3,.4)}${L('M1410,30 V768',LN,3,.5)}
  ${[690,716,742].map(y=>`<circle cx="1392" cy="${y}" r="9" fill="#d9995a" stroke="#6b3a1e" stroke-width="3"/>`).join('')}
  <!-- lapel --> ${R(1536,0,256,768,'#b07075')}
  ${R(1792,0,256,256,'#4b2c34')}${R(1792,256,128,128,'url(#gd)')}${R(1920,256,128,128,'#23222e')}
  <!-- socks --> ${R(1792,384,256,384,'url(#sk)')}${R(1792,384,256,26,'#3d3b49')}${L('M1792,411 H2048','#1b1a23',4,.8)}
  <!-- shirt front, front-projected --> ${R(0,768,512,512,'url(#sh)')}
  ${L('M232,768 V1280','#a79dc0',4,.9)}${L('M280,768 V1280','#a79dc0',4,.9)}
  <path d="M120,820 Q180,900 170,1060 L150,1060 Q150,900 100,840Z M392,820 Q332,900 342,1060 L362,1060 Q362,900 412,840Z" fill="#cfc7df" opacity=".8"/>
  ${[850,940,1030,1120].map(y=>`<circle cx="256" cy="${y}" r="7" fill="#fff" stroke="#a79dc0" stroke-width="3"/>`).join('')}
  <!-- collar --> ${R(512,768,256,256,'#fbf8fc')}${R(512,1024,256,256,'#c9c2dc')}
  <!-- red ribbon --> ${R(768,768,256,512,'url(#rd)')}
  <!-- hair bow loop: right edge = knot, left edge = outer end --> ${R(1024,768,512,512,'url(#bw)')}
  <path d="M1536,985 C1430,900 1290,880 1190,935 C1150,960 1160,990 1200,1000 C1310,1020 1430,1010 1536,1040Z" fill="#c6c0db" opacity=".85"/>
  <path d="M1536,1000 C1430,935 1330,925 1250,950 C1330,960 1440,985 1536,1015Z" fill="#a69ec4" opacity=".8"/>
  ${L('M1530,1050 C1450,1090 1370,1150 1290,1190','#aaa2c6',6,.8)}${L('M1530,960 C1470,900 1400,860 1330,840','#aaa2c6',5,.7)}
  <!-- bow tail / knot --> ${R(1536,768,256,512,'url(#bt)')}${L('M1660,790 C1650,900 1670,1000 1640,1140','#b0a8ca',6,.7)}
  ${R(1792,768,256,256,'#dcd7ea')}${L('M1870,780 C1880,850 1880,930 1868,1010','#a69ec4',7,.8)}${L('M1965,780 C1955,850 1955,930 1970,1010','#a69ec4',6,.6)}
  <!-- skirt pleat --> ${R(0,1280,1024,768,'url(#pl)')}${L('M6,1280 V2048','#1d1e38',12,.9)}
  ${R(0,1280,1024,768,'#11122a','opacity=".0"')}
  <!-- waistband --> ${R(1024,1280,512,128,'#35375f')}${L('M1024,1400 H1536','#1d1e38',6,.8)}
  <!-- indoor shoe (uwabaki): white canvas, pink toe cap and stripe; u round the foot, v heel to toe -->
  ${R(1024,1408,512,512,'#f8f4f7')}${R(1024,1408,512,40,'#e9e2ea')}
  <path d="M1024,1764 C1080,1758 1110,1722 1152,1722 C1194,1722 1224,1758 1280,1764 H1536 V1920 H1024Z" fill="#f4a9bd"/>${L('M1024,1764 C1080,1758 1110,1722 1152,1722 C1194,1722 1224,1758 1280,1764','#c97b92',5,.9)}
  ${R(1024,1480,24,286,'#f4a9bd')}${R(1256,1480,44,286,'#f4a9bd')}${R(1512,1480,24,286,'#f4a9bd')}
  ${R(1536,1280,256,256,'#efe6ea')}${R(1536,1536,256,256,'#e6dde8')}
  </svg>`;

const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 2048, height: 2048 } });
for (const [n, s, a] of [['face', face, true], ['skin', skin, false], ['cloth', cloth, false]]) {
  await p.setContent(`<style>*{margin:0}svg{display:block}</style>${s}`);
  await p.screenshot({ path: path.join(OUT, n + '.png'), omitBackground: a });
}
await b.close();
