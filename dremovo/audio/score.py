"""Эпизод 1: музыка, атмосфера, шумы и сведение. python audio/score.py OUT.wav"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
from audio.synth import *
from scipy.io import wavfile
B_ = .625      # 96 BPM: 48 bars in 120 s

# ---------------------------------------------------------------- тема: колыбельная-считалка
TH = [('D5', 1), ('A4', 1), ('F4', 1), ('A4', 1), ('G4', 1), ('Bb4', 1), ('A4', 2), ('F4', 1), ('A4', 1), ('D5', 1), ('C5', 1), ('Bb4', .5), ('A4', .5), ('G4', 1), ('A4', 2), ('F5', 1), ('E5', 1), ('D5', 1), ('A4', 1), ('Bb4', 1), ('D5', 1), ('C5', 2), ('Bb4', 1), ('A4', 1), ('G4', 1), ('E4', 1), ('D4', 4)]
CH = dict(Dm=('D3', 'F3', 'A3', 'D4'), Gm=('D3', 'G3', 'Bb3', 'D4'), A7=('C#3', 'G3', 'A3', 'E4'), F=('C3', 'F3', 'A3', 'C4'), Bb=('D3', 'F3', 'Bb3', 'D4'), C=('C3', 'E3', 'G3', 'C4'), Em=('E3', 'G3', 'Bb3', 'D4'), D=('D3', 'F#3', 'A3', 'D4'), G=('D3', 'G3', 'B3', 'D4'), A=('C#3', 'E3', 'A3', 'C#4'))
RT = dict(Dm=('D2', 'A1'), Gm=('G1', 'D2'), A7=('A1', 'E2'), F=('F1', 'C2'), Bb=('Bb1', 'F1'), C=('C2', 'G1'), Em=('E2', 'Bb1'), D=('D2', 'A1'), G=('G1', 'D2'), A=('A1', 'E2'))
PR = ['Dm', 'Dm', 'Gm', 'A7', 'Dm', 'F', 'Gm', 'A7', 'F', 'F', 'Bb', 'C', 'Gm', 'A7', 'Dm', 'Dm']      # по полтакта
tune = lambda up=0, major=False: [(n(a) + up + (1 if major and a[:-1] in ('F', 'C') else 0), b) for a, b in TH]


def melody(tr, t0, t1, ins, g=.3, pan=0., up=0, major=False, start=0, step=B_, human=.008, gate=1.):
    q = np.random.RandomState(int(t0 * 10)); t = t0; seq = tune(up, major); i = start
    while t < t1 - .05: m, b = seq[i % len(seq)]; tr.add(ins(m, b * step * gate), t + q.uniform(0, human), g * getattr(tr, 'mg', 1.) * q.uniform(.85, 1.05), pan); t += b * step; i += 1


def groove(tr, dr, t0, t1, k0=0, drums=1., pl=.20, bs=.50, swing=.06, fill=True):
    """bass on the strong beats, balalaika chops off the beat, brushes"""
    i = 0; q = np.random.RandomState(int(t0 * 7))
    while t0 + i * B_ / 2 < t1 - .03:
        t = t0 + i * B_ / 2 + (swing if i % 2 else 0); c = PR[(k0 + i // 4) % len(PR)]; be = i % 8
        if be in (0, 4): tr.add(bass(n(RT[c][be // 4]), .52), t, bs * .60)
        if be == 7 and q.rand() < .5: tr.add(bass(n(RT[c][1]), .28), t, bs * .4)
        if be in (2, 6):
            for j, m in enumerate(CH[c]): tr.add(pluck(n(m) + 12, .5, .75, .985)[:int(.34 * SR)] * adsr(int(.34 * SR), .001, .12), t + j * .009, 1.35 * pl * (.8 + .2 * j / 3), .25)
        if be in (3, 7) and q.rand() < .6: tr.add(pluck(n(CH[c][q.randint(1, 4)]) + 12, .4, .8, .98), t, pl * .8, .3)
        if drums:
            if be in (0, 5): dr.add(kick(), t, .30 * drums)
            if be in (2, 6): dr.add(snare(b=1), t, .52 * drums, .1)
            dr.add(hat(.035 if i % 2 else .06), t, (.22 if i % 2 else .34) * drums, -.25)
        i += 1


def triphop(tr, dr, t0, t1, k0=0, g=1., hats=True):
    """slow heavy beat for the night"""
    i = 0; S16 = B_ / 4
    while t0 + i * S16 < t1 - .02:
        t = t0 + i * S16 + (.018 if i % 2 else 0); p = i % 32; c = PR[(k0 + i // 16 * 2) % len(PR)]
        if p in (0, 6, 19, 22): dr.add(kick(44, .42), t, .46 * g)
        if p in (8, 24): dr.add(snare(.28), t, .50 * g, .05); dr.add(rim(), t, .22 * g, .2)
        if p == 31: dr.add(snare(.12, 1), t, .30 * g)
        if hats and (p % 2 == 0 or p in (13, 14, 15, 29)): dr.add(hat(.10 if p % 8 == 4 else .03), t, (.30 if p % 4 == 0 else .18) * g, -.3)
        if p in (0, 10, 16, 22, 28): tr.add(bass(n(RT[c][0]) - (0 if n(RT[c][0]) < 36 else 0), .62, 1.0), t, .34 * g)
        if p % 4 == 2 or p in (0, 13): m = CH[c][(i // 2 * 3 + i) % 4]; tr.add(pluck(n(m) + 12, 1.1, .5, .994), t, .20 * g, .45 * np.sin(i))
        i += 1


def pad(tr, t0, d, chord, ins=strings, g=.12, oct=0, **k): [tr.add(ins(n(m) + 12 * oct, d, **k), t0, g, .35 * (j - 1.5) / 1.5) for j, m in enumerate(CH[chord] if isinstance(chord, str) else chord)]


def music():
    tr, dr, bx, st = (Track() for _ in range(4)); tr.mg = 2.1; mb = lambda m, d: box(m); pz = lambda m, d: pluck(m, .5, .5, .985)[:int(.4 * SR)] * adsr(int(.4 * SR), .001, .2)
    # 0–8.4  счёт: на каждое слово — нота шкатулки, потом распев
    for w, m, g in ((.56, 'D5', .34), (1.44, 'A4', .32), (2.36, 'F4', .32), (3.22, 'E4', .32), (4.37, 'D4', .36)): bx.add(box(n(m) + 12), w, g, .15); bx.add(box(n(m)), w + .02, g * .5, -.2); dr.add(taiko(50), w, .13)
    pad(st, .0, 5.4, ('D2', 'A2', 'D3', 'F3'), g=.07, a=2.5, r=1., hi=900); pad(st, 4.7, 4.2, 'Bb', g=.13, a=.7, r=1.2, hi=2400); pad(st, 4.7, 4.2, ('D5', 'F5'), choir, g=.05, a=1.2, r=1.4, vow='u'); dr.add(taiko(44, 2.4), 5.15, .8); melody(bx, 5.25, 8.3, mb, .22, .2, up=12, start=15)
    pad(st, 7.1, 1.6, 'A7', g=.10, a=.6, r=.35)
    # 8.4–34.2  день: лёгкая, хитрая полька-детектив
    groove(tr, dr, 8.40, 13.55, 0); melody(tr, 8.40, 13.5, lambda m, d: reed(m, d * .92), .26, -.3)
    groove(tr, dr, 13.60, 16.7, 8, drums=.45, pl=.14); melody(tr, 13.6, 16.6, pz, .30, -.35, start=15); pad(st, 13.6, 3.1, ('A4', 'Bb4'), g=.035, trem=.7, a=.2, r=.3)
    groove(tr, dr, 16.75, 19.9, 4); melody(tr, 16.75, 19.8, lambda m, d: pluck(m, .9, .7), .30, .35, up=0, start=7)
    groove(tr, dr, 19.95, 24.0, 0, drums=1.25, bs=.62); [st.add(strings(n(m), .30, .01, .12, 3200), 19.95 + k * B_ * 2 + dd, .15) for k in range(3) for dd in (0, B_ * .75) for m in ('D3', 'A3', 'D4')]; [dr.add(taiko(62, .8), 19.95 + k * B_ * 2, .42) for k in range(3)]
    groove(tr, dr, 24.05, 29.2, 8, pl=.22); melody(tr, 24.05, 26.7, lambda m, d: reed(m, d * .8, .02), .22, -.3, up=12, start=15); melody(bx, 26.8, 29.2, mb, .24, .3, up=12, start=0)
    groove(tr, dr, 29.25, 31.9, 0, drums=.5, pl=.15); pad(st, 29.25, 2.9, 'F', g=.10, a=.5, r=.5); melody(tr, 29.25, 31.8, lambda m, d: reed(m, d * .95, .09, .7), .22, -.2, start=15)
    [tr.add(bass(n('D2') if k % 2 == 0 else n('A1'), .4), 31.95 + k * B_, .5) for k in range(4)]; [dr.add(tick(2100 if k % 2 else 2500), 31.95 + k * B_ / 2, .30, .3) for k in range(7)]; pad(st, 32., 2.3, ('D3', 'G#3'), g=.09, a=1.6, r=.05, trem=.6)
    # 34.2  обрыв. 35.3–45.9  громкоговоритель: та же шкатулка, но «из репродуктора» и чуть не в тон
    sp = Track(); melody(sp, 35.4, 45.4, lambda m, d: box(m - .30), .30, 0., start=0, step=B_ * 1.12); y = sp.out(); y = np.tanh(flt(y, 480, 2600, 3) * 3) * .30; tr.add(y, 0, .55)
    pad(st, 35.2, 4.6, ('D2', 'A2', 'Eb3'), g=.12, a=1.4, r=.8, hi=1100); pad(st, 39.4, 2.3, ('D2', 'Bb2', 'E3'), g=.13, a=.5, r=.5, hi=1300, trem=.5); pad(st, 41.4, 2.6, ('C2', 'A2', 'Eb3', 'F#3'), g=.12, a=.5, r=.5, hi=1500, trem=.5); pad(st, 43.7, 2.2, ('Bb1', 'E3', 'A3', 'C#4'), g=.14, a=.6, r=.08, hi=2200, trem=.6); [dr.add(taiko(46, 1.8), t, g) for t, g in ((35.25, .5), (39.5, .5), (41.4, .45), (43.86, .6), (45.05, .75))]
    # 46–53.2  комедия: пиццикато на цыпочках
    [st.add(strings(n(m), .24, .008, .1, 3400), 46.0 + k * B_ / 2, .13 + .02 * k) for k in range(4) for m in ('D3', 'A3', 'D4')]
    [tr.add(bass(n(m), .3), 48.0 + k * B_ / 2, .5) for k, m in enumerate(('D2', 'F2', 'A2', 'F2', 'G2', 'Bb2', 'A2'))]; [tr.add(pz(n(m), 0), 48.0 + k * B_ / 2 + B_ / 4, .30, .3) for k, m in enumerate(('D4', 'F4', 'A4', 'D5', 'Bb4', 'G4', 'C#5'))]
    groove(tr, dr, 50.9, 53.2, 0, drums=1.1); melody(tr, 50.9, 53.1, lambda m, d: reed(m, d * .7, .02), .26, -.3, start=0, up=12)
    # 53.25–57  Лиля
    pad(st, 53.2, 4.2, ('D3', 'A3', 'E4', 'F4'), choir, g=.11, a=1., r=1.4); pad(st, 53.2, 4.0, ('D2', 'A2'), g=.09, a=1.2, r=1.2, hi=700); [bx.add(box(n(m) + 12), 53.4 + k * B_, .24, .3 * (-1) ** k) for k, m in enumerate(('A4', 'E5', 'D5', 'F4', 'E4'))]
    # 57–62.2  Эдгар уходит… и приходит
    walk = ('D2', 'E2', 'F2', 'G2', 'A2', 'G2', 'F2', 'E2'); [tr.add(bass(n(m), .34), 57.05 + k * .30, .5 * (1 - .07 * k)) for k, m in enumerate(walk)]; [dr.add(hat(.03), 57.05 + k * .30 + .15, .25) for k in range(7)]; [tr.add(bass(n(m), .34), 59.75 + k * .22, .30 + .05 * k) for k, m in enumerate(('E2', 'F2', 'G2', 'A2', 'D2'))]; [tr.add(pz(n(m), 0), 61.98, .34) for m in ('D4', 'F4', 'B4')]
    # 62.25–65.8  закат: тема в полный рост
    pad(st, 62.2, 1.9, 'Bb', g=.18, a=.25, r=.5, hi=3600, oct=1); pad(st, 63.45, 1.5, 'C', g=.18, a=.25, r=.5, hi=3600, oct=1); pad(st, 64.7, 1.5, 'Dm', g=.20, a=.25, r=.5, hi=3800, oct=1); melody(st, 62.25, 65.7, lambda m, d: strings(m, d + .25, .08, .22, 4200), .30, -.1, up=12, start=15); melody(bx, 62.25, 65.7, mb, .20, .3, up=12, start=15); triphop(tr, dr, 62.25, 65.75, 10, .9); [dr.add(taiko(48, 1.6), t, .7) for t in (62.25, 64.75)]
    # 65.8–80  ночь за столом
    triphop(tr, dr, 65.8, 80.0, 0, .82); [pad(st, 65.8 + k * 2.5, 2.9, c, g=.075, a=.6, r=.7, hi=1500) for k, c in enumerate(('Dm', 'Gm', 'Dm', 'A7', 'F', 'Bb'))]; melody(bx, 68.1, 71.7, mb, .20, .25, up=12, start=7); [st.add(strings(n(m) + 12, .9, .02, .5, 4200, trem=.6), 70.5, .05) for m in ('D4', 'Eb4')]; melody(tr, 76.3, 79.9, lambda m, d: reed(m, d * .8, .04, .8), .16, -.35, start=15)
    # 80–91  засыпает
    y = Track(); [y.add(box(n(m) + 12), 80.6 + k * .52, .28 * (1 - .04 * k), .5 * np.sin(k)) for k, m in enumerate(('D5', 'A4', 'F4', 'A4', 'G4', 'E4', 'D4'))]; bx.add(y.out(), 0); pad(st, 80.7, 4.3, ('D2', 'F2', 'A2'), g=.12, a=1.2, r=1.5, hi=700); pad(st, 81.8, 3.0, ('D4', 'F4'), choir, g=.06, a=.8, r=1.4, vow='u')
    pad(st, 84.3, 6.9, ('D1', 'D2', 'A1'), g=.17, a=2., r=.4, hi=420); [dr.add(kick(38, .5), 84.7 + k * .94 + dd, g) for k in range(6) for dd, g in ((0, .50), (.20, .32))]; pad(st, 86.92, 1.6, ('D5', 'Eb5', 'A5', 'Bb5'), g=.10, a=.02, r=1.2, hi=6000, trem=.5); dr.add(taiko(40, 2.6), 87.0, .8); pad(st, 88.3, 2.85, ('C#4', 'D4', 'G#4'), g=.05, a=2.4, r=.04, hi=3200, trem=.7)
    # 91–103.6  живы!
    k0 = 91.35; groove(tr, dr, k0, 95.9, 8, drums=.9); melody(tr, k0 + B_ * 2, 95.9, lambda m, d: reed(m, d * .85, .03), .24, -.3, start=15); groove(tr, dr, 95.95, 101.7, 0, drums=1.25, bs=.6); melody(tr, 95.95, 101.7, lambda m, d: reed(m, d * .8, .02), .27, -.3, start=0, up=12); melody(tr, 95.95, 101.7, lambda m, d: pluck(m, .8, .8), .26, .35, start=0, up=12)
    groove(tr, dr, 101.75, 103.6, 8, drums=1.4, bs=.65); pad(st, 101.75, 2.0, 'F', g=.17, a=.12, r=.10, oct=1, hi=3600); melody(st, 101.75, 103.6, lambda m, d: strings(m, d + .1, .05, .12, 4200), .26, start=15, up=12)
    # 103.65  «За семерых»: всё смолкает
    pad(st, 103.65, 2.3, ('E6', 'F6'), g=.035, a=.3, r=.5, hi=7000); bx.add(box(n('D5') + 12), 105.25, .26); bx.add(box(n('G#4') + 12), 105.27, .20)
    # 105.75–112.35  тема возвращается, но плывёт
    w = Track(); w.mg = 2.1; groove(w, w, 105.78, 114., 0, drums=.75); melody(w, 105.78, 114., lambda m, d: reed(m, d * .8, .03), .22, -.3, start=0); a, b = int(105.7 * SR), int(113.6 * SR); seg = w.b[a:b]; tm = np.arange(int((112.95 - 105.7) * SR)) / SR; sp = np.where(tm < 6.6, 1 + .006 * np.sin(tm * 3.1) * np.clip((tm - 2.5) / 3, 0, 1), np.maximum(0, 1 - (tm - 6.6) / .62)); ix = np.cumsum(sp); ix = np.clip(ix, 0, len(seg) - 2); f = ix - np.floor(ix); q = ix.astype(int); tape = seg[q] * (1 - f)[:, None] + seg[q + 1] * f[:, None]; tr.add(tape, 105.7, 1.)
    # 112.35–120  последний счёт
    pad(st, 112.35, 7.1, ('D1', 'Eb2', 'A1'), g=.20, a=.9, r=.05, hi=480); pad(st, 112.4, 3.8, ('D5', 'Eb5'), g=.045, a=1.6, r=1.4, hi=5000, trem=.7); [dr.add(kick(37, .55), t + dd, g) for t, g in ((112.5, .62), (113.2, .60), (113.95, .58), (114.8, .55), (115.8, .52), (116.95, .46), (118.25, .40)) for dd in (0, .23)]; dr.add(taiko(38, 2.6), 113.91, .9)
    [bx.add(box(n(m) + 12), t, .30, .1) for m, t in (('D5', 116.45), ('A4', 117.05), ('F4', 117.70), ('E4', 118.50))]     # пятая нота не звучит
    M = reverb(tr.out(), 1.3, 5200, .16) + reverb(bx.out(), 2.8, 7000, .42) + reverb(st.out(), 2.4, 5200, .34) + reverb(dr.out(), .8, 6000, .10); M = flt(M, 34); return M - flt(M, None, 130, 1) * .35


# ---------------------------------------------------------------- атмосфера и шумы
def env_lfo(k, f, lo=.4, seed=0): q = np.random.RandomState(seed); m = int(k / SR * f) + 4; return np.interp(np.arange(k), np.linspace(0, k, m), q.uniform(lo, 1, m))
def step_(w=1., seed=0, wood=False): t = T(.16); q = noise(len(t), seed); return (flt(q, 160, 1400) * np.exp(-t * 34) * .8 + flt(q, 1800, 6500) * np.exp(-np.abs(t - .03) * 60) * .28) * w if not wood else (np.sin(TAU * 92 * t) * np.exp(-t * 30) + flt(q, 200, 1200) * np.exp(-t * 45) * .6) * w
def crackle(d, seed=0): k = int(d * SR); q = np.random.RandomState(seed); y = np.zeros(k); i = q.randint(0, k, int(d * 46)); y[i] = q.uniform(-1, 1, len(i)) * q.rand(len(i)) ** 2; return flt(y, 700, 4200) * 2.2
def puff(d=.25, seed=0): t = T(d); return flt(noise(len(t), seed), 300, 2600) * np.exp(-t * 16) * np.clip(t / .008, 0, 1)
def crow(seed=0):
    out = []
    for i in range(3): t = T(.24); f = 560 - 130 * t / .24 + 40 * np.sin(TAU * 31 * t); ph = TAU * np.cumsum(f) / SR; y = np.sin(ph + 2.8 * np.sin(ph * 1.5)) * (1 + .7 * np.sin(TAU * 74 * t)); out += [flt(y, 500, 3300) * adsr(len(t), .02, .1), np.zeros(int((.13 + .05 * i) * SR))]
    return np.concatenate(out)


def fx():
    F = Track(); L = 120 * SR; o = Track()
    # ветер, листва, туман
    k = int(66.2 * SR); wind = np.stack([flt(noise(k, 11 + c), 120, 620, 1) * env_lfo(k, .55, .25, c) for c in (0, 1)], 1) * .16; rust = np.stack([flt(noise(k, 21 + c), 2600, 8000, 1) * env_lfo(k, 1.6, 0, 5 + c) ** 3 for c in (0, 1)], 1) * .045; e = np.ones(k); e[-int(.5 * SR):] = np.linspace(1, 0, int(.5 * SR)); e[int(57.2 * SR):int(62.2 * SR)] *= 1.3; F.add((wind + rust) * e[:, None], 0)
    for t, p, g in ((5.9, -.6, .05), (15.6, .7, .035), (39.3, -.7, .06), (59.9, .5, .07), (64.6, -.4, .05)): F.add(reverb(crow(), 2.2, 3000, .5, .6), t, g, p)
    # кисть
    t = T(2.3); s_ = np.abs(np.sin(TAU * .87 * t + .3)); F.add(flt(noise(len(t), 31), 900, 5200) * (.25 + s_) * adsr(len(t), .1, .2) * (1 + .5 * np.sin(TAU * 41 * t)), .72, .11, .1); [F.add(np.sin(TAU * (900 + 500 * T(.05) / .05) * T(.05)) * np.exp(-T(.05) * 60), q, .05) for q in (1.9, 2.4, 2.95)]
    # шаги восьмерых, Глеб, Эдгар, закат
    q = np.random.RandomState(3)
    for i in range(8): ph = q.uniform(0, .5); T0 = q.uniform(.50, .58); [F.add(step_(1, i * 40 + j), 4.4 + ph + j * T0, .06 + .025 * j / 7, q.uniform(-.6, .6)) for j in range(7)]
    [F.add(step_(1, 90 + j), t_, .22, .1) for j, t_ in enumerate((20.15, 20.5))]; [F.add(step_(1, 100 + j), 57.35 + j * .36, .20 * np.exp(-j * .42), .15) for j in range(6)]; [F.add(step_(1, 120 + j), 59.65 + j * .30, .04 + .05 * j, .0) for j in range(5)]
    for i in range(8): ph = q.uniform(0, .5); T0 = q.uniform(.55, .63); [F.add(step_(1, 200 + i * 40 + j), 62.3 + ph + j * T0, .055, q.uniform(-.6, .6)) for j in range(6)]
    # одежда, бумага, часы
    pap = lambda s_, d=.22: flt(noise(int(d * SR), s_), 1500, 9000) * np.abs(np.sin(np.linspace(0, 9, int(d * SR)))) ** 2 * adsr(int(d * SR), .01, .08); F.add(pap(41, .3), 24.02, .12, -.2); F.add(pap(42), 26.72, .15); F.add(pap(43), 27.05, .10); F.add(flt(noise(int(.25 * SR), 44), 400, 2500) * adsr(int(.25 * SR), .08, .12), 11.72, .08); [F.add(tick(2600 if j % 2 else 2200), 31.98 + j * .3125, .20, -.1) for j in range(7)]
    F.add(np.sin(TAU * 340 * T(.08)) * np.exp(-T(.08) * 50), 14.02, .06); F.add(puff(.12, 45), 14.40, .06)
    # громкоговоритель
    for a, b in ((34.02, 45.75), (47.72, 51.0)): d = b - a; t = T(d); y = (np.sin(TAU * 50 * t) * .3 + np.sign(np.sin(TAU * 100 * t)) * .05) * .16 + flt(noise(len(t), 51), 900, 3800) * .030 + crackle(d, 52) * .10; F.add(y * adsr(len(t), .02, .06), a, .55, .25); F.add(tick(900) * 1.2, a, .5, .25); F.add(tick(700), b - .02, .4, .25)
    t = T(.62); F.add(np.sin(TAU * np.cumsum(1450 + 900 * np.minimum(t / .3, 1)) / SR) * adsr(len(t), .12, .25), 34.02, .085, .25)
    # удар по столбу
    t = T(1.5); F.add(np.sin(TAU * (74 * t + .9 * (1 - np.exp(-t * 30)))) * np.exp(-t * 11), 47.42, .95, .15); F.add(sum(np.sin(TAU * f * t + i) * np.exp(-t * (4 + i * 1.6)) for i, f in enumerate((412, 655, 987, 1540, 2210))) * .22, 47.43, .5, .2); F.add(flt(noise(int(1.6 * SR), 61), 2500, 8500) * np.linspace(1, 0, int(1.6 * SR)) ** 2 * env_lfo(int(1.6 * SR), 14, 0, 3), 47.5, .16, .2); F.add(puff(.18, 62), 50.14, .10, -.05)
    # лужа, капли
    for j, t_ in enumerate((53.35, 53.9, 54.2, 55.6)): d = T(.14); F.add(reverb(np.sin(TAU * (780 + 190 * j) * d * (1 + 1.6 * d)) * np.exp(-d * 32), 1.6, 5000, .4), t_, .10, -.3 + .2 * j)
    # фонари зажигаются
    for j in range(5): F.add(puff(.3, 70 + j), 62.8 + .32 * j, .20, (-1) ** j * .4); F.add(np.sin(TAU * 660 * T(.3)) * np.exp(-T(.3) * 14), 62.82 + .32 * j, .025, (-1) ** j * .4)
    # дом: печь, часы назад, скрипы
    d = 120 - 65.8; F.add(crackle(d, 81), 65.8, .16, -.6); k = int(d * SR); F.add(flt(noise(k, 82), 60, 260, 1), 65.8, .035, -.6)
    for j in range(54):
        t_ = 65.9 + j
        if t_ < 119.2: y = tick(1500 if j % 2 else 1250); y = np.r_[np.zeros(1), (y * np.linspace(0, 1, len(y)))[::-1]] + np.r_[y * .5, 0]; F.add(reverb(y, .9, 4500, .35), t_, .11 if t_ < 80 else (.30 if 84 < t_ < 91 or t_ > 112.4 else .10), .45)
    [F.add(reverb(tick(1500), .6, 5000, .3), 69.7 + j * .25, .22, .1) for j in range(4)]
    [F.add(pap(90 + j, .10), TG_, .09, np.sin(j * 2.)) for j, TG_ in enumerate(np.linspace(67.0, 67.5, 8))]; F.add(flt(noise(int(1.0 * SR), 99), 350, 2600) * adsr(int(1.0 * SR), .08, .12) * (1 + .5 * np.sin(TAU * 19 * T(1.0) * (1 + .5 * T(1.0)))), 72.28, .12, -.1); clink = lambda f=2100, g=1.: sum(np.sin(TAU * f * r * T(.5)) * np.exp(-T(.5) * (9 + 7 * i)) / (i + 1) for i, r in enumerate((1, 1.52, 2.31, 3.4))) * g * .4
    # свет гаснет / кто-то не спит / капля
    F.add((np.sign(np.sin(TAU * 100 * T(.36))) * .3 + noise(int(.36 * SR), 101) * .1) * env_lfo(int(.36 * SR), 40, 0, 2), 80.72, .08); F.add(tick(800) * 1.5, 81.08, .55); [F.add(reverb(puff(.22, 110 + j), 1.2, 4000, .3), 82.55 + .19 * j, .26, -.85 + 1.7 * j / 7) for j in range(8)]
    cr = lambda d, f0, f1, s_: (lambda t: flt(sum(np.sin(TAU * np.cumsum(np.interp(t, [0, d], [f0, f1]) * h * (1 + .03 * np.sin(TAU * 23 * t))) / SR) / h for h in (1, 2, 3, 5)) * (np.random.RandomState(s_).rand(len(t)) < .5), 200, 2400) * adsr(len(t), .1, .15))(T(d)); F.add(reverb(cr(.7, 92, 128, 1), 1.4, 3000, .4), 85.5, .10, .35); F.add(reverb(cr(.35, 120, 96, 2), 1.4, 3000, .4), 88.55, .08, .2)
    t = T(1.3); F.add(sum(np.sin(TAU * f * t) for f in (1870, 2811, 3933)) * np.exp(-t * 3.4) * np.clip(t / .05, 0, 1), 86.98, .045, .15); t = T(.9); F.add(reverb(np.sin(TAU * np.cumsum(420 + 900 * np.exp(-((t - .045) / .03) ** 2) + 260 * np.minimum(t / .12, 1)) / SR) * np.exp(-t * 11), 2.8, 6000, .28), 89.64, .42); F.add(taiko(36, 2.), 89.70, .5)
    F.add(tick(900) * 1.5, 91.12, .6); F.add(clink(1500, .8), 98.16, .22, .05); F.add(clink(1700, .7), 101.03, .20, .1); [F.add(clink(1900 + 130 * j, .5), 102.55 + .05 * j, .07, np.sin(j)) for j in range(6)]
    # глоток, падение, конец
    for t_ in (106.95, 107.3): d = T(.13); F.add(np.sin(TAU * np.cumsum(210 - 90 * np.sin(np.pi * d / .13)) / SR) * adsr(len(d), .02, .06), t_, .16, .1)
    F.add(reverb(clink(620, 1.6) + np.r_[flt(noise(int(.2 * SR), 121), 200, 2600) * np.exp(-T(.2) * 26), np.zeros(int(.5 * SR) - int(.2 * SR))], 1.8, 4500, .5), 113.90, .75); F.add(reverb(clink(560, 1.), 1.6, 4000, .4), 114.24, .34); t = T(1.3); F.add(flt(noise(len(t), 122), 130, 700) * (.5 + .5 * np.sin(TAU * 7 * t * np.exp(-t * .5))) * np.exp(-t * 2), 114.3, .26); F.add(flt(noise(int(.8 * SR), 123), 700, 5000) * np.exp(-T(.8) * 5), 113.93, .13)
    t = T(.5); F.add(np.sin(TAU * (66 * t + .8 * (1 - np.exp(-t * 26)))) * np.exp(-t * 12) + flt(noise(len(t), 124), 80, 900) * np.exp(-t * 30) * .5, 116.33, .85); t = T(1.4); F.add(flt(noise(len(t), 125), 300, 3400) * env_lfo(len(t), 26, 0, 8) ** 3 * np.linspace(.4, 1, len(t)), 117.9, .15, .3); F.add(reverb(puff(.35, 126), .9, 3600, .35), 119.29, .60, .25); t = T(6.6); F.add(np.sin(TAU * 6100 * t) * np.clip(t / 2.5, 0, 1) * adsr(len(t), .1, .05), 112.7, .010)
    y = F.out().copy(); y[int(119.72 * SR):] *= .12; return y


# ---------------------------------------------------------------- голоса
def voices():
    from episodes.ep01.shots import SAY, WHO
    D = HERE + '/episodes/ep01/voice_cut/'; V = Track(); PAN = dict(r1=.15, t1=.1, e1=0, g1=0, a1=-.1, v1=-.05, s1=0, g2=0, g3=-.1, r2=-.2, l1=0, e2=.1, e3=0, s2=0, t2=0, r3=.3, t3=0, r4=.3, r5=.15, l2=0, r6=.05)
    G = dict(g1=1.05, g2=1.2, g3=1.2, l1=.95, l2=1.05, t2=.95, s1=1.0, v1=1., h5=1.05, h6=1.0, h0=1.05)
    for k, t in SAY.items():
        sr, x = wavfile.read(D + k + '.wav'); x = x.astype(float) / (32768. if x.dtype == np.int16 else 1.); assert sr == SR; g = G.get(k, 1.); day = t < 65; x = flt(x, 75)
        if k[0] == 'h':
            if k == 'h0': y = reverb(x, 2.6, 4200, .30, 1.) * 1.05
            elif day: z = np.tanh(flt(x, 380, 3100, 3) * 7) * .30; y = reverb(z, 1.8, 3000, .30, .95); e = np.zeros((len(y) + int(.6 * SR), 2)); e[:len(y)] += y; [e.__setitem__((slice(int(d * SR), int(d * SR) + len(y)), c), e[int(d * SR):int(d * SR) + len(y), c] + flt(y[:, c], None, 1700) * a) for d, a, c in ((.23, .30, 0), (.31, .26, 1), (.52, .13, 0))]; y = e * 1.15
            else: y = reverb(flt(x, 90, 6500), 2.2, 3600, .30, 1.)
            V.add(y, t, g)
        else:
            p = (PAN.get(k, 0) + 1) * np.pi / 4; s_ = np.stack([x * np.cos(p), x * np.sin(p)], 1) * 1.38; V.add(reverb(s_, .55, 5200, .10 if day else .16, 1., .008), t, g)
    return V.out()


def master(out):
    V = voices(); M = music(); F = fx(); e = np.abs(V).max(1); w = int(.012 * SR); e = np.maximum.reduceat(e, np.arange(0, len(e), w)); a = np.zeros(len(e)); x = 0.
    for i, q in enumerate(e): x = max(q, x * .955); a[i] = x
    d = np.interp(np.arange(len(V)), np.arange(len(a)) * w - .03 * SR, a); d = 1 - .56 * np.clip(d / .16, 0, 1); k = int(.05 * SR); d = np.convolve(d, np.ones(k) / k, 'same'); rms = lambda y: np.sqrt((y ** 2).mean()); print('rms V %.3f M %.3f F %.3f' % (rms(V), rms(M), rms(F)))
    X = V * 1.55 + M * d[:, None] * .95 + F * (.55 + .45 * d)[:, None] * .85; X = flt(X, 28); X[:int(.02 * SR)] *= np.linspace(0, 1, int(.02 * SR))[:, None]; pk = np.abs(X).max(1); k = int(.004 * SR); from scipy.ndimage import maximum_filter1d, uniform_filter1d
    g = np.minimum(1, .80 / np.maximum(maximum_filter1d(pk, 2 * k + 1), 1e-6)); g = uniform_filter1d(np.minimum(g, uniform_filter1d(g, int(.05 * SR))), k); X = np.clip(X * g[:, None] * 1.12, -.97, .97); wavfile.write(out, SR, (X * 32767).astype(np.int16)); print('peak %.2f rms %.3f len %.4f' % (np.abs(X).max(), rms(X), len(X) / SR)); return V, M, F, X


if __name__ == '__main__': master(sys.argv[1])
