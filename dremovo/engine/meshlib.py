"""Mesh building blocks. A mesh is a dict: v,n,f,c(rgb+ao),uv,m(layer,kind,spec,sway),o(outline), optional b,w / chain ids."""
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline


def fin(v, f, n=None, c=(1, 1, 1, 1), uv=None, m=(0, 0, 0, 0), o=0., **k):
    v = np.asarray(v, 'f4'); f = np.asarray(f, 'i4'); N = len(v)
    d = dict(v=v, f=f, n=np.asarray(n, 'f4') if n is not None else normals(v, f))
    c = np.asarray(c, 'f4'); c = np.broadcast_to(c, (N, c.shape[-1])); d['c'] = np.c_[c, np.ones(N, 'f4')] if c.shape[1] == 3 else c.copy()
    d['uv'] = np.zeros((N, 2), 'f4') if uv is None else np.asarray(uv, 'f4'); d['m'] = np.broadcast_to(np.asarray(m, 'f4'), (N, 4)).copy()
    d['o'] = np.broadcast_to(np.asarray(o, 'f4'), (N,)).copy(); d.update(k); return d


def normals(v, f):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; fn = np.cross(b - a, c - a); n = np.zeros_like(v)
    for i in range(3):
        for k in range(3): n[:, k] += np.bincount(f[:, i], fn[:, k], len(v))
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def join(ms):
    ms = [m for m in ms if m is not None and len(m['v'])]; o = 0; F = []
    for m in ms: F.append(m['f'] + o); o += len(m['v'])
    ks = [k for k in ms[0] if k not in ('f', 'jaw') and all(k in m for m in ms)]
    d = {k: np.concatenate([np.asarray(m[k]) for m in ms]) for k in ks}; d['f'] = np.concatenate(F); return d


def xform(m, R=None, t=(0, 0, 0), s=1.):
    d = dict(m); R = np.eye(3) if R is None else np.asarray(R); s_ = np.broadcast_to(np.asarray(s, float), (3,))
    d['v'] = ((m['v'] * s_) @ R.T + np.asarray(t)).astype('f4'); n = (m['n'] / s_) @ R.T
    d['n'] = (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)).astype('f4'); return d


def grid_f(nu, nv, wrap=False):
    """quads over rings: nv rings of nu points"""
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu if wrap else nu - 1), indexing='ij'); i, j = i.ravel(), j.ravel(); j2 = (j + 1) % nu
    a, b, c, d = i * nu + j, i * nu + j2, (i + 1) * nu + j2, (i + 1) * nu + j
    return np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


def orient(v, f, n):
    """flip faces to agree with given normals"""
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); s = (fn * n[f].mean(1)).sum()
    return f[:, ::-1].copy() if s < 0 else f


def box(c, h, col=(1, 1, 1), layer=0, uvs=1., kind=0, spec=0., rot=None, ao=1.):
    """axis box with per-face normals and metric uvs"""
    V, N, U, F = [], [], [], []; h = np.asarray(h, float)
    for a in range(3):
        for s in (-1, 1):
            u, w = (a + 1) % 3, (a + 2) % 3
            if a == 0: u, w = 2, 1
            if a == 1: u, w = 0, 2
            if a == 2: u, w = 0, 1
            q = np.zeros((4, 3)); q[:, a] = s * h[a]; q[:, u] = np.array([-1, 1, 1, -1]) * h[u]; q[:, w] = np.array([-1, -1, 1, 1]) * h[w]
            n = np.zeros(3); n[a] = s; k = len(V) * 4; V.append(q); N.append(np.tile(n, (4, 1))); long = h[u] >= h[w]
            uv = np.stack([q[:, u], q[:, w]], 1) if long else np.stack([q[:, w], q[:, u]], 1); U.append(uv * uvs + np.array([c[0] * .37 + c[2] * .71, c[1] * .53 + a * .3]))
            F += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    V, N, U, F = np.concatenate(V), np.concatenate(N), np.concatenate(U), np.array(F)
    if rot is not None: V, N = V @ np.asarray(rot).T, N @ np.asarray(rot).T
    F = np.concatenate([orient(V, F[i:i + 2], N) for i in range(0, len(F), 2)])
    return fin(V + np.asarray(c), F, N, (*col, ao), U, (layer, kind, spec, 0))


def beam(a, b, w, h=None, **k):
    """box from a to b"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d); x = d / L; up = np.array([0, 1., 0]) if abs(x[1]) < .95 else np.array([0, 0, 1.])
    z = np.cross(x, up); z /= np.linalg.norm(z); y = np.cross(z, x); return box((a + b) / 2, (L / 2, (h or w) / 2, w / 2), rot=np.stack([x, y, z], 1), **k)


def tube(P, r, nu=12, col=(1, 1, 1), layer=0, kind=0, spec=0., uvs=(1, 1), cap=True, o=0., sq=None, ao=1., closed=False, frame_up=(0, 0, 1)):
    """swept circle along points P with radii r (n,) or (n,2)"""
    P = np.asarray(P, float); n = len(P); r = np.broadcast_to(np.asarray(r, float).reshape(-1, 1) if np.ndim(r) < 2 else r, (n, 2 if np.ndim(r) == 2 else 1)); r = np.repeat(r, 2, 1) if r.shape[1] == 1 else r
    T = np.gradient(P, axis=0)
    if closed: q = P[:-1]; T = np.roll(q, -1, 0) - np.roll(q, 1, 0); T = np.vstack([T, T[:1]])      # P[0] == P[-1]: no wedge at the seam
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; up = np.asarray(frame_up, float); A = []; pv = up
    for i in range(n):
        x = pv - T[i] * (pv @ T[i]); l = np.linalg.norm(x)
        if l < 1e-3: x = np.cross(T[i], [1, 0, 0]); l = np.linalg.norm(x)
        pv = x / l; A.append(pv)
    A = np.array(A); B = np.cross(T, A); th = np.linspace(0, 2 * np.pi, nu + 1); cs, sn = np.cos(th), np.sin(th)
    d = A[:, None] * (cs[:, None] * r[:, None, :1]) + B[:, None] * (sn[:, None] * r[:, None, 1:]); v = P[:, None] + d
    nn = A[:, None] * (cs[:, None] / (r[:, None, :1] + 1e-6)) + B[:, None] * (sn[:, None] / (r[:, None, 1:] + 1e-6)); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; uv = np.stack(np.broadcast_arrays(th / (2 * np.pi) * uvs[0], s[:, None] * uvs[1]), -1)
    v, nn, uv = v.reshape(-1, 3), nn.reshape(-1, 3), uv.reshape(-1, 2); f = orient(v, grid_f(nu + 1, n), nn)
    m = [fin(v, f, nn, (*col, ao), uv, (layer, kind, spec, 0), o)]
    if cap:
        for i, sg in ((0, -1), (n - 1, 1)):
            q = np.r_[P[i][None], v[i * (nu + 1):(i + 1) * (nu + 1)]]; nk = np.tile(T[i] * sg, (nu + 2, 1)); ff = np.stack([np.zeros(nu, int), np.arange(1, nu + 1), np.arange(2, nu + 2)], 1)
            m.append(fin(q, orient(q, ff, nk), nk, (*col, ao), np.r_[[[.5, .5]], np.stack([cs, sn], 1) * .5 + .5] * .3, (layer, kind, spec, 0), 0.))
    return join(m)


def lathe(prof, nu=24, c=(0, 0, 0), uvs=(1, 1), smooth=True, **k):
    """revolve (r,y) profile around y"""
    p = np.asarray(prof, float); th = np.linspace(0, 2 * np.pi, nu + 1); v = np.stack([p[:, :1] * np.cos(th), np.repeat(p[:, 1:], nu + 1, 1), p[:, :1] * np.sin(th)], -1)
    t = np.gradient(p, axis=0); nr = np.stack([t[:, 1], -t[:, 0]], 1); nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9
    n = np.stack([nr[:, :1] * np.cos(th), np.repeat(nr[:, 1:], nu + 1, 1), nr[:, :1] * np.sin(th)], -1).reshape(-1, 3); v = v.reshape(-1, 3)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; uv = np.stack(np.broadcast_arrays(th / 6.2832 * uvs[0], s[:, None] * uvs[1]), -1).reshape(-1, 2)
    f = grid_f(nu + 1, len(p)); a = fin(v + np.asarray(c), orient(v, f, n), n, uv=uv); return paint(a, **k)


def paint(m, col=None, layer=0, kind=0, spec=0., o=0., ao=None):
    if col is not None: m['c'][:, :3] = col
    if ao is not None: m['c'][:, 3] = ao
    m['m'][:] = (layer, kind, spec, 0); m['o'][:] = o; return m


def sphere(c, r, nu=16, nv=10, **k):
    ph = np.linspace(-np.pi / 2, np.pi / 2, nv); r = np.broadcast_to(np.asarray(r, float), (3,)); m = lathe(np.stack([np.cos(ph), np.sin(ph)], 1), nu); m['n'] = m['v'].copy(); m = xform(m, t=c, s=r); return paint(m, **k)


def spl(K, x):
    K = np.asarray(K, float); return PchipInterpolator(K[:, 0], K[:, 1:])(np.asarray(x)).squeeze()


def curve(P, n):
    P = np.asarray(P, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** .6)]; return CubicSpline(d / d[-1], P, bc_type='natural')(np.linspace(0, 1, n))
