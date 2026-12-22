"""Billboard particles: falling leaves, fog, breath, sparks of light."""
import numpy as np
from .tex_env import ID


def sprites(C, r, col, kind, cam, layer=0, m=None, rot=None, axes=None):
    C = np.asarray(C, float).reshape(-1, 3); n = len(C)
    if n == 0: return None
    e, t = np.asarray(cam['eye'], float), np.asarray(cam['tgt'], float); f = t - e; f /= np.linalg.norm(f); x = np.cross(f, [0, 1, 0]); x /= np.linalg.norm(x); y = np.cross(x, f); r = np.broadcast_to(np.asarray(r, float), (n,))[:, None]; rot = np.zeros(n) if rot is None else rot; c, s = np.cos(rot)[:, None], np.sin(rot)[:, None]; u, v = (x * c + y * s, y * c - x * s) if axes is None else axes
    V = np.stack([C - u * r - v * r, C + u * r - v * r, C + u * r + v * r, C - u * r + v * r], 1).reshape(-1, 3); uv = np.tile([[0, 1], [1, 1], [1, 0], [0, 0]], (n, 1)).astype(float); q = np.broadcast_to(np.asarray(col, float), (n, 4)); M = np.zeros((n, 4)); M[:, 0] = kind; M[:, 1] = layer
    if m is not None: M[:, 1:4] = m
    d = -((C - e) @ f); o = np.argsort(d); i = (o[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3); return dict(v=V, uv=uv, c=np.repeat(q, 4, 0), m=np.repeat(M, 4, 0), f=i)


class Leaves:
    def __init__(s, n=90, seed=0, box=((-7, 7), (0, 6.5), (-16, 7)), wind=(.55, 0, .25), fall=.62):
        rs = np.random.RandomState(seed); s.b = np.array(box, float); s.p = rs.uniform(s.b[:, 0], s.b[:, 1], (n, 3)); s.ph = rs.uniform(0, 6.28, (n, 4)); s.w = np.array(wind); s.f = fall * rs.uniform(.7, 1.3, n); s.r = rs.uniform(.045, .085, n); s.c = np.array([[1, .95, .9, 1], [1, .62, .40, 1], [.95, 1.1, .6, 1], [.86, .45, .34, 1]])[rs.randint(4, size=n)]
    def at(s, t, cam, burst=0.):
        L = s.b[:, 1] - s.b[:, 0]; p = s.p + s.w * t; p[:, 1] -= s.f * t * (1 + burst); p[:, 0] += .28 * np.sin(t * 1.9 + s.ph[:, 0]); p[:, 2] += .22 * np.cos(t * 1.6 + s.ph[:, 1]); p = s.b[:, 0] + (p - s.b[:, 0]) % L; e = np.asarray(cam['eye']); ok = np.linalg.norm(p - e, axis=1) > .7; a = t * 2.3 + s.ph[:, 2]; b = t * 1.7 + s.ph[:, 3]; u = np.stack([np.cos(a), .5 * np.sin(b), np.sin(a)], 1); u /= np.linalg.norm(u, axis=1, keepdims=True); v = np.cross(u, np.stack([np.sin(b), np.cos(b), .4 + 0 * b], 1)); v /= np.linalg.norm(v, axis=1, keepdims=True); return sprites(p[ok], s.r[ok], s.c[ok], 2, cam, axes=(u[ok], v[ok]), m=np.tile([ID['leaf'], .8, 0], (ok.sum(), 1)))


def fogbank(t, cam, n=26, seed=1, box=((-9, 9), (.2, 1.2), (-26, 6)), a=.16, r=(1.4, 3.2), drift=.22, col=(.80, .83, .87)):
    rs = np.random.RandomState(seed); b = np.array(box, float); p = rs.uniform(b[:, 0], b[:, 1], (n, 3)); p[:, 0] = b[0, 0] + (p[:, 0] - b[0, 0] + drift * t) % (b[0, 1] - b[0, 0]); R = rs.uniform(*r, n); e = np.asarray(cam['eye']); d = np.linalg.norm(p - e, axis=1); ed = np.minimum(p[:, 0] - b[0, 0], b[0, 1] - p[:, 0]); al = a * np.clip((d - 1.8) / 3, 0, 1) * np.clip(ed / 2., 0, 1); return sprites(p, R, np.c_[np.tile(col, (n, 1)), al], 1, cam, m=np.c_[rs.uniform(0, 1, n) + t * .012, rs.uniform(0, 1, n), 0 * al])


def breath(t, cam, src, a=.20):
    """src: list of (t_emit, mouth point, forward dir)"""
    P, R, A, Q = [], [], [], []
    for i, (te, p, d) in enumerate(src):
        g = t - te
        if 0 < g < 1.3: P.append(np.asarray(p) + np.asarray(d) * (.05 + .30 * (1 - np.exp(-g * 2.2))) + [.03 * g, .10 * g, 0]); R.append(.030 + .13 * g); A.append(a * np.clip(g * 9, 0, 1) * (1 - g / 1.3) ** 1.5); Q.append((i * .37 % 1, i * .61 % 1, 0))
    return sprites(P, R, np.c_[np.tile([.95, .97, 1.], (len(P), 1)), A], 1, cam, m=np.array(Q)) if P else None


def glow(P, r, col, cam): return sprites(P, r, col, 0, cam)
