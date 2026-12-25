// Прогон типовых войн без графики: node tools/test-sim.js
const Sim = require('../sim.js'), ix = Sim.ix;
function run(title, days, setup, every) {
  Sim.init({ tension: 0, mode: setup === 'royale' ? setup : '' }); const S = Sim.S; if (setup !== 'royale') setup(S); const t0 = Date.now(), log = [];
  for (let d = 1; d <= days; d++) { for (let k = 0; k < 4; k++) Sim.step(); Sim.drain(); if (d % every === 0) { log.push(`  д${d}: ` + S.wars.map(w => `[${w.a.length}v${w.b.length} убито ${Sim.fmt(w.da)}/${Sim.fmt(w.db)}; ` + [w.a[0], w.b[0]].map(i => { const c = Sim.C[i]; return `${c.code} арм${c.troops | 0} пот${(Sim.lost(c) * 100).toFixed(1)}% уст${c.exh | 0} ст${c.stab | 0} $${c.cash.toFixed(0)}/${c.debt | 0}`; }).join(' | ') + ']').join(' ')); const z = S.z; if (z || setup === 'royale') log.push(`    живы ${Sim.C.filter(c => c.alive).length} стран, войн ${S.wars.length}` + (z ? `, зомби ${(Sim.C[Sim.ZOM].cells / Sim.ALAND.length * 100).toFixed(1)}%, сила ${z.h.toFixed(1)}, лекарство ${z.cure | 0}%` : '')); if (!z && !S.wars.length && setup !== 'royale' || S.done) break; } }
  console.log(`\n== ${title} (${((Date.now() - t0) / S.t).toFixed(1)} мс/день)`); console.log(log.join('\n')); console.log('  ' + S.news.filter(n => n.kind !== 'aid' && n.kind !== 'sanc' && n.kind !== 'city').slice(0, 7).map(n => `д${n.d} ${n.text}`).reverse().join('\n  ')); console.log('  помощь:', S.news.filter(n => n.kind === 'aid').length, 'санкции:', Object.keys(S.sanc).length, 'ЯО:', S.nukes);
  for (const c of Sim.C) for (const k in c) if (typeof c[k] === 'number' && !isFinite(c[k])) throw Error(`${c.code}.${k} = ${c[k]}`);
  Sim.load(Sim.save());
}
const D = (a, b, g) => Sim.declare(ix[a], ix[b], g);
const ALL = [
  ['Россия — Украина', 800, () => D('RUS', 'UKR'), 100], ['США — Ирак', 200, () => D('USA', 'IRQ', 'regime'), 20], ['США — Куба', 200, () => D('USA', 'CUB', 'regime'), 20], ['Китай — Тайвань', 250, () => D('CHN', 'TWN', 'annex'), 25],
  ['Россия — Эстония (НАТО)', 300, () => D('RUS', 'EST'), 50], ['Индия — Пакистан', 300, () => D('IND', 'PAK'), 50], ['Азербайджан — Армения', 200, () => D('AZE', 'ARM'), 20], ['Германия — Люксембург', 60, () => D('DEU', 'LUX', 'annex'), 10],
  ['Эфиопия — Эритрея', 400, () => D('ETH', 'ERI'), 40], ['КНДР — Южная Корея', 300, () => D('PRK', 'KOR', 'annex'), 40], ['Украина — Молдова', 300, () => D('UKR', 'MDA', 'annex'), 20], ['Зомби', 900, S => Sim.outbreak(S.cities.find(c => c.name === 'Стамбул').cell, 6), 60], ['Королевская битва', 3500, 'royale', 250], ['Третья мировая', 400, () => Sim.worldWar(), 50], ['Мир', 1500, () => {}, 2000], ['Хаос', 1500, S => S.tension = 3, 300]];
// без аргументов — все; с номерами — только выбранные: node tools/test-sim.js 0 3
const sel = process.argv.slice(2); ALL.forEach((a, i) => { if (!sel.length || sel.includes('' + i)) run(...a); });
