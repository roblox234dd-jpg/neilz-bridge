"""Paints hair.png: strand texture, u across the lock, v along it (top = root).
Left half: bangs with the jagged highlight band; right half: long ponytail locks."""
import os, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d, gaussian_filter
rng = np.random.default_rng(7); N = 2048
hexc = lambda h: np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float)
base, light, hi, dark, deep = map(hexc, ('bd6151', 'd07a62', 'ee9f7e', '93453d', '6f2e2b'))
def noise(s, seed):
    r = np.random.default_rng(seed).standard_normal(N); n = gaussian_filter1d(r, s, mode='wrap'); return n/n.std()
v = np.linspace(0, 1, N)[:, None]; U = np.arange(N)
def warp(row1d, amp, seed):               # let streaks wander slightly along the lock
    out = np.zeros((N, N)); w = gaussian_filter1d(np.random.default_rng(seed).standard_normal(N), 260); w = w/abs(w).max()*amp
    for y in range(N): out[y] = np.roll(row1d, int(w[y]))
    return out
broad, mid, fine = warp(noise(46, 1), 26, 11), warp(noise(15, 2), 26, 11), warp(noise(4, 3), 26, 11)
mix = lambda a, b, t: a + (b-a)*np.clip(t, 0, 1)[..., None]
img = np.broadcast_to(base, (N, N, 3)).copy()
step = lambda x, a, b: np.clip((x-a)/(b-a), 0, 1)
img = mix(img, light, step(broad, .35, .55)*.55)
img = mix(img, dark, step(-broad, .75, .95)*.55*step(v, .02, .3))
img = mix(img, dark, step(-mid, 1.35, 1.5)*.6)
img = mix(img, light, step(fine, 1.5, 1.8)*.35)
img = mix(img, deep, step(-fine, 2.1, 2.3)*.6)
half = N//2
def band(c, h, seed, sl):
    a = noise(9, seed); b = noise(3, seed+1); d = noise(60, seed+2)
    top = c-h*(.55+.25*a+.12*b)+.012*d; bot = c+h*(.65+.45*noise(8, seed+3)+.22*noise(3, seed+4))+.012*d
    return step(v, top, top+.006)*step(-v, -bot, -bot+.006)
m = band(.40, .050, 20, 0); m[:, half:] = 0
img = mix(img, hi, m*.80)
m2 = band(.40, .018, 40, 0); m2[:, half:] = 0
img = mix(img, hexc('f8c1a0'), m2*.55)
m = band(.17, .035, 60, 0)*.65+band(.52, .025, 80, 0)*.45; m[:, :half] = 0
img = mix(img, hi, m)
root = np.broadcast_to(1-step(v, 0, .14), (N, N)); img = mix(img, deep, root*.45)
tip = np.broadcast_to(step(v, .72, 1), (N, N)); img = mix(img, light, tip*.35)
img = gaussian_filter(img, (1.2, .7, 0))
Image.fromarray(np.clip(img, 0, 255).astype('uint8')).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'textures', 'hair.png'))
