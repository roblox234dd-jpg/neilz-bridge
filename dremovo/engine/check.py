"""No-clipping audit: every skinned vertex against furniture, props, ground and the other characters."""
import numpy as np
from scipy.spatial import cKDTree
from .rig import B
NAME = {i: n for n, i in B.items()}; TORSO = [B[n] for n in ('hips', 'spine', 'chest', 'clavL', 'clavR', 'thighL', 'thighR')]
HANDS = [i for n, i in B.items() if n[:2] in ('ha', 'th', 'ix', 'md', 'rg', 'pk') and not n.startswith('thigh')]


class Audit:
    def __init__(s, step=4): s.step, s.R, s.n = step, {}, 0
    def hit(s, sh, k, what, d, tol=.012):
        if d > tol: q = s.R.setdefault((sh.id, what), [0., 0, 0]); q[1] += 1; (q.__setitem__(0, d), q.__setitem__(2, k / 24)) if d > q[0] else None
    def __call__(s, W, sh, k):
        if (k - sh.f0) % s.step or k < sh.f0: return
        from sets import house as H, village as V
        s.n += 1; A = {n: W.A[n] for n in sh.acts}; hs = sh.where == 'house'; box = {n: (a.ov.min(0), a.ov.max(0)) for n, a in A.items()}
        for n, a in A.items():
            if getattr(a, 'hm_', None) is None: m = a.m; w = np.isin(m['b'], HANDS) * m['w']; a.hm_ = np.where(w.sum(1) > .6)[0]
            v = a.ov; h = v[a.hm_]
            if hs:
                r = np.hypot(v[:, 0], v[:, 2]); q = (r < H.RT - .012) & (v[:, 1] > H.HT - .10) & (v[:, 1] < H.HT); d = np.minimum(H.HT - v[q, 1], H.RT - r[q]); i = np.where(q)[0][d.argmax()] if len(d) else 0; bn = a.m['b'][i][a.m['w'][i].argmax()]; s.hit(sh, k, n + ' [' + NAME[bn] + '] / стол', d.max() if len(d) else 0)
                for o, ang in H.SEAT.items():
                    c = H.pol(ang, H.LR); q = (h[:, 1] < H.HT + .13); d = .066 - np.hypot(h[q, 0] - c[0], h[q, 2] - c[2]); s.hit(sh, k, n + ' рука / фонарь ' + o, d.max() if len(d) else 0)
            else:
                s.hit(sh, k, n + ' / земля', -v[:, 1].min(), .02); q = np.abs(v[:, 1] - 1.8) < 1.8; d = .095 - np.hypot(v[q, 0] - V.POLE[0], v[q, 2] - V.POLE[2]); s.hit(sh, k, n + ' / столб', d.max()); R = V.Ry(V.SIGNYAW); p = (v - V.SIGN) @ R; q = (np.abs(p[:, 0]) < 1.) & (np.abs(p[:, 1]) < .5); d = .027 - np.abs(p[q, 2]); s.hit(sh, k, n + ' / вывеска', d.max() if len(d) else 0)
            t = min(a.hw[0] * .74, .135); C = a.C[a.C[:, 7] == 2][:3]; s.hit(sh, k, n + ' рука / своё тело', inside(a, h[::2]), .010)
            hd = a.world('head', a.sk.chin + [0, .5 * a.sk.H, 0]); G = a.G[B['head'], :, :3]; q = (h - hd) @ G / (np.array([.36, .46, .40]) * a.sk.H); s.hit(sh, k, n + ' рука / голова', float((1 - np.linalg.norm(q, axis=1)).max()) * .1)
            for o, b in A.items():
                if o == n or (box[n][0] > box[o][1]).any() or (box[n][1] < box[o][0]).any(): continue
                q = ((v > box[o][0]) & (v < box[o][1])).all(1); s.hit(sh, k, n + ' / ' + o, caps(v[q], b.C, .92) if q.any() else 0, .012)


def inside(a, p):
    """depth of points below the clothed torso surface: nearest vertex and its normal"""
    if getattr(a, 'tm_', None) is None: m = a.m; a.tm_ = np.where(((np.isin(m['b'], TORSO) * m['w']).sum(1) > .8) & (m['c0'] < 0))[0][::3]
    T = a.ov[a.tm_]; N = a.on[a.tm_]; N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9); d, i = cKDTree(T).query(p, k=4, distance_upper_bound=.07); ok = np.isfinite(d).all(1)
    if not ok.any(): return 0.
    q = -((p[ok][:, None] - T[i[ok]]) * N[i[ok]]).sum(2); return float(q.min(1).max())


def caps(p, C, f=1.):
    m = 0.
    for c in C:
        a, b = c[:3], c[3:6]; d = b - a; t = np.clip(((p - a) @ d) / (d @ d + 1e-9), 0, 1); m = max(m, float((c[6] * f - np.linalg.norm(p - a - t[:, None] * d, axis=1)).max()))
    return m
