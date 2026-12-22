"""Small software synthesiser: plucked strings, music box, bayan, string section, choir, drums, room. Everything is computed, no samples."""
import numpy as np, functools
from scipy.signal import lfilter, butter, sosfilt, fftconvolve
SR = 48000; TAU = 2 * np.pi
midi = lambda m: 440. * 2 ** ((m - 69) / 12)
_N = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
def n(s): a = 1 if '#' in s else (-1 if 'b' in s else 0); return 12 * (int(s[-1]) + 1) + _N[s[0]] + a
def T(d): return np.arange(int(d * SR)) / SR
def flt(x, lo=None, hi=None, o=2):
    if lo: x = sosfilt(butter(o, lo, 'highpass', fs=SR, output='sos'), x, axis=0)
    if hi: x = sosfilt(butter(o, min(hi, SR * .49), 'lowpass', fs=SR, output='sos'), x, axis=0)
    return x
RS = np.random.RandomState(7)
def noise(k, seed=None): return (np.random.RandomState(int(seed)) if seed is not None else RS).randn(int(k))
def adsr(k, a=.01, r=.05): e = np.ones(k); q = max(1, min(int(a * SR), k)); e[:q] = np.linspace(0, 1, q) ** 1.5; q = max(1, min(int(r * SR), k)); e[-q:] *= np.linspace(1, 0, q) ** 1.5; return e


@functools.lru_cache(None)
def pluck(m, d=1.6, br=.5, g=.996, pos=.18):
    """Karplus-Strong string"""
    f = midi(m); k = int(d * SR); P = SR / f; N = int(P); fr = P - N; x = np.zeros(k); ex = noise(N + 1, int(m * 7)); ex = flt(ex, None, 900 + 9000 * br, 1); c = int(N * pos) + 1; ex = ex - np.r_[np.zeros(c), ex[:-c]]; x[:N + 1] = ex; a = np.zeros(N + 2); a[0] = 1; g_ = g ** (220 / f) if f > 220 else g; w = fr * .55 + .22; a[N], a[N + 1] = -g_ * (1 - w), -g_ * w; y = lfilter([1.], a, x); y *= adsr(k, .001, .08); return y / (np.abs(y).max() + 1e-9)


@functools.lru_cache(None)
def box(m, d=2.6):
    """music box tine"""
    f = midi(m); t = T(d); y = np.sin(TAU * f * t) * np.exp(-t * 2.2) + .42 * np.sin(TAU * f * 2.004 * t) * np.exp(-t * 3.6) + .30 * np.sin(TAU * f * 5.41 * t + .4) * np.exp(-t * 13) + .12 * np.sin(TAU * f * 8.9 * t) * np.exp(-t * 28); y[:200] += noise(200, m) * .14 * np.linspace(1, 0, 200); return y * adsr(len(t), .0008, .1) * .6


@functools.lru_cache(None)
def reed(m, d, a=.05, br=1.):
    """bayan: two detuned reeds with bellows breathing"""
    t = T(d); y = 0
    for c in (-6, 5): f = midi(m + c / 100); ph = TAU * f * t; y = y + sum(np.sin(ph * k + k * .7) / k ** (1.25 - .15 * br) * (1. if k % 2 else .62) for k in range(1, int(min(16, 9000 / f)) + 1))
    return flt(y, 90, 3400 * br) * adsr(len(t), a, .09) * (1 + .10 * np.sin(TAU * 5.6 * t)) * .22


@functools.lru_cache(None)
def strings(m, d, a=.35, r=.5, hi=2600, trem=0., vib=.10):
    t = T(d); y = 0; q = np.random.RandomState(int(m * 13 + d * 100))
    for i in range(7): f = midi(m + q.normal(0, .07)); v = vib * np.clip(t / .8, 0, 1) * np.sin(TAU * q.uniform(4.6, 5.8) * t + q.uniform(0, 6)); ph = np.cumsum(f * 2 ** (v / 12)) / SR + q.rand(); y = y + 2 * (ph % 1) - 1
    y = flt(y, midi(m) * .8, hi) * adsr(len(t), a, r) / 5
    return y * (1 - trem * (.5 + .5 * np.sign(np.sin(TAU * 11.5 * t)) * .8)) if trem else y


@functools.lru_cache(None)
def choir(m, d, a=.6, r=.8, vow='a'):
    t = T(d); y = 0; q = np.random.RandomState(int(m * 5))
    for i in range(5): f = midi(m + q.normal(0, .06)) * (1 + .006 * np.sin(TAU * q.uniform(4.5, 5.6) * t + q.uniform(0, 6))); y = y + 2 * ((np.cumsum(f) / SR + q.rand()) % 1) - 1
    F = dict(a=((720, 1.), (1180, .55), (2700, .22)), u=((330, 1.), (720, .4), (2300, .06)))[vow]; o = 0
    for fc, g in F: o = o + g * sosfilt(butter(2, [fc * .86, fc * 1.16], 'bandpass', fs=SR, output='sos'), y)
    return o * adsr(len(t), a, r) * .55


@functools.lru_cache(None)
def bass(m, d=.55, sub=.6): y = pluck(m, max(d, .3) + .25, .25, .994, .3)[:int(d * SR)]; t = T(d)[:len(y)]; s = np.sin(TAU * midi(m) * t) * np.exp(-t * 2.4); return (flt(y, None, 1500) * .8 + s * sub) * adsr(len(y), .003, .06)
@functools.lru_cache(None)
def kick(f=46, d=.42): t = T(d); return np.sin(TAU * (f * t + 34 / 32 * (1 - np.exp(-t * 32)) * 3.2)) * np.exp(-t * 8.5) + flt(noise(len(t), 1), 1500, 6000) * np.exp(-t * 240) * .25
@functools.lru_cache(None)
def snare(d=.22, b=0): t = T(d); return flt(noise(len(t), 2), 900, 7800 if b else 9500) * np.exp(-t * (15 if b else 22)) * (.30 if b else .5) + np.sin(TAU * 186 * t) * np.exp(-t * 30) * (.1 if b else .5)
@functools.lru_cache(None)
def hat(d=.06): t = T(max(d, .05)); return flt(noise(len(t), 3), 7200, None) * np.exp(-t * (3.2 / d)) * .30
@functools.lru_cache(None)
def rim(): t = T(.09); return (np.sin(TAU * 1720 * t) * .6 + np.sin(TAU * 830 * t)) * np.exp(-t * 85) * .6
@functools.lru_cache(None)
def taiko(f=58, d=1.5): t = T(d); return (np.sin(TAU * (f * t + 1.6 * (1 - np.exp(-t * 22)))) * np.exp(-t * 3.6) + flt(noise(len(t), 5), 60, 700) * np.exp(-t * 26) * .8)
@functools.lru_cache(None)
def tick(f=2300, b=1.): t = T(.05); return (np.sin(TAU * f * t) * np.exp(-t * 210) + noise(len(t), 9) * np.exp(-t * 600) * .5) * b


class Track:
    def __init__(s, d=120.): s.b = np.zeros((int(d * SR) + SR * 8, 2)); s.d = d
    def add(s, y, t, g=1., pan=0.):
        i = int(round(t * SR)); y = np.asarray(y)
        if i < 0: y = y[-i:]; i = 0
        k = min(len(y), len(s.b) - i)
        if k <= 0: return
        if y.ndim == 1: a = (np.clip(pan, -1, 1) + 1) * np.pi / 4; s.b[i:i + k, 0] += y[:k] * g * np.cos(a) * 1.2; s.b[i:i + k, 1] += y[:k] * g * np.sin(a) * 1.2
        else: s.b[i:i + k] += y[:k] * g
    def out(s): return s.b[:int(s.d * SR)]


@functools.lru_cache(None)
def ir(d=1.6, hi=5200, pre=.012, seed=1):
    k = int(d * SR); q = np.random.RandomState(seed); t = np.arange(k) / SR; y = q.randn(k, 2) * np.exp(-t * 6.9 / d)[:, None]; y = flt(y, 160, hi, 1); y = np.r_[np.zeros((int(pre * SR), 2)), y]; return y / np.sqrt((y ** 2).sum(0)).mean()
def reverb(x, d=1.6, hi=5200, wet=.25, dry=1., pre=.012):
    x = np.stack([x, x], 1) if x.ndim == 1 else x; h = ir(d, hi, pre); w = np.stack([fftconvolve(x[:, i], h[:, i])[:len(x) + (0 if len(x) > 60 * SR else int(d * SR))] for i in (0, 1)], 1); o = w * wet; o[:len(x)] += x * dry; return o
