"""Cut the shared recording into script lines, tighten dead air, build lip-sync keys. -> voice_cut/<id>.wav + lips.json"""
import os, json, subprocess, numpy as np, soundfile as sf
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'episodes/ep01'); SR = 48000
# (line id, first word time, last word end) in the recording; texts verified against the recogniser output
MAP = [('r1', 0.0, 4.60), ('r2', 5.38, 7.50), ('r3', 7.82, 11.28), ('r4', 11.84, 15.92), ('r5', 16.92, 19.16), ('r6', 19.56, 24.24), ('t1', 24.54, 26.92), ('t2', 27.66, 29.96), ('t3', 30.38, 32.96), ('g1', 33.28, 36.95), ('g2', 37.50, 38.06), ('g3', 38.64, 40.24), ('l1', 40.62, 42.86), ('l2', 43.50, 44.64), ('e1', 45.02, 47.92), ('e2', 48.42, 50.32), ('e3', 50.74, 51.48), ('a1', 51.60, 57.50), ('v1', 57.78, 60.10), ('s1', 60.48, 62.21), ('s2', 63.0, 65.55), ('h0', 65.80, 72.50), ('h1', 73.14, 77.34), ('h2', 77.78, 84.42), ('h3', 85.0, 88.0), ('h4', 88.66, 91.94), ('h5', 92.96, 94.90), ('h6', 95.74, 97.88), ('h7', 98.54, 100.86)]
TXT = {'r1': 'Дрёмово! Жителей восемь! Ребята, да это же мы!', 'r2': 'Ха-ха-ха ой не могу', 'r3': 'Тиш ну кому мы нужны ха-ха-ха мы же лапочки', 'r4': 'Ха-ха-ха все живы я же говорила просто игра', 'r6': 'Ха-ха-ха ну вы бы видели свои ли о-о-о'}
V = {'а': (.92, .60, .05), 'о': (.66, .30, .85), 'у': (.36, .08, 1.), 'э': (.60, .70, 0), 'е': (.52, .72, 0), 'и': (.32, .92, 0), 'ы': (.34, .80, 0), 'я': (.84, .66, 0), 'ю': (.38, .10, .95), 'ё': (.60, .30, .75), 'м': (0, .45, .1), 'п': (0, .45, .1), 'б': (0, .45, .1), 'в': (.12, .50, 0), 'ф': (.12, .5, 0), 'ш': (.24, .28, .6), 'ж': (.24, .28, .6), 'ч': (.24, .32, .5), 'щ': (.22, .3, .5), 'л': (.34, .5, 0), 'р': (.30, .5, 0), 'й': (.26, .8, 0)}


def main():
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', D + '/voice_src/all.mp3', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout, 'f4').copy(); W = json.load(open(D + '/voice_src/all.words.json')); h = SR // 200; e = np.sqrt(np.convolve(x ** 2, np.ones(h * 4) / (h * 4), 'same')[::h]); os.makedirs(D + '/voice_cut', exist_ok=True); L = {}
    q = lambda a, b: a + np.argmin(e[int(max(a, 0) * 200):int(b * 200) + 1]) / 200
    B = [0.]
    for (i, a, b), (j, c, d) in zip(MAP, MAP[1:]): B.append(q(b - .06, max(c + .04, b + .02)))
    B.append(len(x) / SR)
    for (i, a, b), t0, t1 in zip(MAP, B, B[1:]):
        y = x[int(t0 * SR):int(t1 * SR)].copy(); r = e[int(t0 * 200):int(t1 * 200)]; pk = r.max(); act = r > pk * .022; idx = np.flatnonzero(act); s0, s1 = max(idx[0] - 6, 0), min(idx[-1] + 24, len(r)); act[:] = act; keep = np.zeros(len(r), bool); keep[s0:s1] = True; k = s0; lim = 64 if i != 'h0' else 74      # inner pauses longer than .32 s are shortened
        while k < s1:
            if not act[k]:
                j = k
                while j < s1 and not act[j]: j += 1
                if j - k > lim and j < s1: keep[k + lim // 2:j - lim // 2] = False
                k = j
            else: k += 1
        km = np.repeat(keep, h)[:len(y)]; km = np.r_[km, np.zeros(len(y) - len(km), bool)]; z = []; ed = np.flatnonzero(np.diff(np.r_[0, km.astype(int), 0])); f = int(.006 * SR)
        for a_, b_ in zip(ed[::2], ed[1::2]): c = y[a_:b_].copy(); n = min(f, len(c) // 2); c[:n] *= np.linspace(0, 1, n); c[-n:] *= np.linspace(1, 0, n); z.append(c)
        z = np.concatenate(z); n = int(.05 * SR); z[-n:] *= np.linspace(1, 0, n); act_ = np.abs(z) > .02 * np.abs(z).max(); rms = np.sqrt((z[act_] ** 2).mean()); z = z * (.105 / rms); z = np.tanh(z * 1.15) / 1.15; sf.write(f'{D}/voice_cut/{i}.wav', z.astype('f4'), SR)
        # map source time -> tightened time
        cum = np.r_[0, np.cumsum(keep)] / 200; tm = lambda t: float(np.interp((t - t0) * 200, np.arange(len(cum)), cum)); ws = [(tm(a_), tm(b_), w) for a_, b_, w in W if a_ >= a - .12 and b_ <= b + .25]
        env = np.sqrt(np.convolve(z ** 2, np.ones(SR // 24) / (SR // 24), 'same')[::SR // 48]); env = np.clip(env / (np.percentile(env, 92) + 1e-6), 0, 1.1); T = np.arange(len(env)) / 48; M = np.zeros((len(T), 3)); M[:, 1] = .5; keys = []
        for a_, b_, w in ws:
            ls = [c for c in w.lower() if c.isalpha()]; wt = np.array([2.2 if c in 'аоуэеиыяюё' else .9 for c in ls]) if ls else np.ones(1); c_ = np.r_[0, np.cumsum(wt)] / wt.sum(); b_ = max(b_, a_ + .08)
            for l, u, v in zip(ls, c_, c_[1:]): keys.append((a_ + (b_ - a_) * (u + v) / 2, *V.get(l, (.24, .5, .1))))
        if keys:
            kk = np.array(sorted(keys)); kk = kk[np.r_[True, np.diff(kk[:, 0]) > 1e-3]]
            for c in range(3): M[:, c] = np.interp(T, kk[:, 0], kk[:, c + 1])
        M[:, 0] = M[:, 0] * np.clip(env * 1.25, 0, 1) + .10 * env; g = np.array([.25, .5, .25]); M = np.stack([np.convolve(np.pad(M[:, c], 1, 'edge'), g, 'valid') for c in range(3)], 1); L[i] = dict(dur=round(len(z) / SR, 3), mouth=np.round(M, 3).tolist(), env=np.round(env, 3).tolist(), words=[(round(a_, 2), round(b_, 2), w) for a_, b_, w in ws])
    json.dump(L, open(D + '/voice_cut/lips.json', 'w'), ensure_ascii=False)
    for k, v in L.items(): print(k, v['dur'], ' '.join(w[2] for w in v['words']))
    print('total', sum(v['dur'] for v in L.values()))


if __name__ == '__main__': main()
