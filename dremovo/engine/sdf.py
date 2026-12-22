"""Signed-distance sculpting: primitives -> smooth union -> marching cubes -> exact projection.

Every primitive carries a bone id, so skin weights fall out of the same distances that
define the surface (soft-min), which gives smooth joints without manual painting.
"""
import numpy as np, numba as nb
from skimage.measure import marching_cubes

CAP, ELL, BOX = 0, 1, 2
ADD, SUB, INT = 0, 1, 2


class Sculpt:
    def __init__(s):
        s.P = []          # rows: type, op, k, bone, params(8), inv affine(12), scale
        s.names = []

    def _add(s, typ, par, inv, scale, bone, op, k):
        r = np.zeros(4 + 8 + 12 + 1)
        r[0], r[1], r[2], r[3] = typ, op, k, bone
        r[4:4 + len(par)] = par
        r[12:24] = np.asarray(inv, float)[:3].reshape(-1)
        r[24] = scale
        s.P.append(r)
        return s

    def cap(s, a, b, ra, rb=None, bone=0, op=ADD, k=0.02, sq=(1, 1, 1)):
        """round cone a->b. sq squashes space per axis (e.g. (1,1,.8) = flatter in z)."""
        rb = ra if rb is None else rb
        sq = np.asarray(sq, float)
        c = (np.asarray(a, float) + np.asarray(b, float)) / 2
        M = np.eye(4); M[:3, :3] = np.diag(1 / sq); M[:3, 3] = -c / sq
        return s._add(CAP, [*((a - c) / sq), *((b - c) / sq), ra, rb], M, sq.min(), bone, op, k)

    def ell(s, c, r, bone=0, op=ADD, k=0.02, rot=None):
        R = np.eye(3) if rot is None else rot
        M = np.eye(4); M[:3, :3] = R.T; M[:3, 3] = -R.T @ np.asarray(c, float)
        return s._add(ELL, [*r], M, 1, bone, op, k)

    def box(s, c, h, r=0.01, bone=0, op=ADD, k=0.02, rot=None):
        R = np.eye(3) if rot is None else rot
        M = np.eye(4); M[:3, :3] = R.T; M[:3, 3] = -R.T @ np.asarray(c, float)
        return s._add(BOX, [*h, r], M, 1, bone, op, k)

    def arr(s):
        return np.array(s.P)


def rot_xyz(x=0, y=0, z=0):
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Y @ X @ Z


@nb.njit(fastmath=True, cache=True)
def _prim(r, x, y, z):
    px = r[12] * x + r[13] * y + r[14] * z + r[15]
    py = r[16] * x + r[17] * y + r[18] * z + r[19]
    pz = r[20] * x + r[21] * y + r[22] * z + r[23]
    t = int(r[0])
    if t == 0:
        ax, ay, az, bx, by, bz, ra, rb = r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11]
        bax, bay, baz = bx - ax, by - ay, bz - az
        pax, pay, paz = px - ax, py - ay, pz - az
        l = bax * bax + bay * bay + baz * baz + 1e-12
        h = (pax * bax + pay * bay + paz * baz) / l
        h = min(1.0, max(0.0, h))
        dx, dy, dz = pax - bax * h, pay - bay * h, paz - baz * h
        hs = h * h * (3 - 2 * h) * 0.35 + h * 0.65
        d = np.sqrt(dx * dx + dy * dy + dz * dz) - (ra + (rb - ra) * hs)
        return d * r[24]
    elif t == 1:
        a, b, c = r[4], r[5], r[6]
        k0 = np.sqrt((px / a) ** 2 + (py / b) ** 2 + (pz / c) ** 2)
        k1 = np.sqrt((px / (a * a)) ** 2 + (py / (b * b)) ** 2 + (pz / (c * c)) ** 2) + 1e-9
        return k0 * (k0 - 1.0) / k1 if k0 > 1e-6 else -min(a, min(b, c))
    else:
        rr = r[7]
        qx, qy, qz = abs(px) - r[4] + rr, abs(py) - r[5] + rr, abs(pz) - r[6] + rr
        o = np.sqrt(max(qx, 0) ** 2 + max(qy, 0) ** 2 + max(qz, 0) ** 2)
        return o + min(max(qx, max(qy, qz)), 0.0) - rr


@nb.njit(fastmath=True, cache=True)
def _smin(a, b, k):
    if k <= 1e-6:
        return min(a, b)
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


@nb.njit(fastmath=True, cache=True)
def _eval(P, x, y, z, wr, off, shell):
    d = 1e3
    # wrinkle displacement: cheap sum of warped sines (cloth folds)
    for i in range(P.shape[0]):
        r = P[i]
        op = int(r[1])
        if op == 0:
            d = _smin(d, _prim(r, x, y, z), r[2])
    d -= off
    if wr > 0:
        n = np.sin(x * 31 + np.sin(y * 23) * 1.7) * np.sin(y * 37 + np.sin(z * 29 + x * 11) * 1.9)
        n += 0.5 * np.sin(y * 71 + x * 43 + np.sin(z * 53)) * np.sin(z * 61 + x * 17)
        d += n * wr
    if shell > 0:
        d = max(d, -(d + shell))
    for i in range(P.shape[0]):
        r = P[i]
        op = int(r[1])
        if op == 1:
            d = -_smin(-d, _prim(r, x, y, z), r[2])
        elif op == 2:
            d = -_smin(-d, -_prim(r, x, y, z), r[2])
    return d


@nb.njit(parallel=True, fastmath=True, cache=True)
def _grid(P, o, h, nx, ny, nz, wr, off, shell):
    g = np.empty((nx, ny, nz), np.float32)
    for i in nb.prange(nx):
        for j in range(ny):
            for k in range(nz):
                g[i, j, k] = _eval(P, o[0] + i * h, o[1] + j * h, o[2] + k * h, wr, off, shell)
    return g


@nb.njit(parallel=True, fastmath=True, cache=True)
def _project(P, V, wr, off, shell, it):
    N = np.empty_like(V)
    e = 4e-4
    for i in nb.prange(V.shape[0]):
        x, y, z = V[i]
        for q in range(it + 1):
            d = _eval(P, x, y, z, wr, off, shell)
            gx = _eval(P, x + e, y, z, wr, off, shell) - _eval(P, x - e, y, z, wr, off, shell)
            gy = _eval(P, x, y + e, z, wr, off, shell) - _eval(P, x, y - e, z, wr, off, shell)
            gz = _eval(P, x, y, z + e, wr, off, shell) - _eval(P, x, y, z - e, wr, off, shell)
            l = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-12
            gx, gy, gz = gx / l, gy / l, gz / l
            if q < it:
                s = max(-0.004, min(0.004, d)) * 0.8
                x -= gx * s; y -= gy * s; z -= gz * s
        V[i] = (x, y, z); N[i] = (gx, gy, gz)
    return N


@nb.njit(parallel=True, fastmath=True, cache=True)
def _weights(P, V, nb_bones, soft):
    W = np.zeros((V.shape[0], nb_bones), np.float32)
    for i in nb.prange(V.shape[0]):
        dm = 1e9
        for j in range(P.shape[0]):
            if P[j, 1] == 0:
                dm = min(dm, _prim(P[j], V[i, 0], V[i, 1], V[i, 2]))
        for j in range(P.shape[0]):
            if P[j, 1] == 0:
                w = np.exp(-(_prim(P[j], V[i, 0], V[i, 1], V[i, 2]) - dm) / soft)
                b = int(P[j, 3])
                W[i, b] = max(W[i, b], w)
    return W


def mesh(sc, h=0.008, nbones=1, soft=0.018, wr=0.0, off=0.0, shell=0.0, pad=0.03, decim=0.0, bounds=None):
    """-> dict(v,n,f,w4,b4). decim = fraction of faces removed (normals stay analytic)."""
    P = sc.arr()
    pts = []
    for r in P:
        if r[1] != ADD: continue
        A = np.eye(4); A[:3] = r[12:24].reshape(3, 4); Ai = np.linalg.inv(A)
        if r[0] == CAP:
            for q, rad in ((r[4:7], r[10]), (r[7:10], r[11])):
                ext = np.abs(Ai[:3, :3]).sum(1) * rad
                c = Ai[:3, :3] @ q + Ai[:3, 3]; pts += [c - ext, c + ext]
        else:
            ext = np.abs(Ai[:3, :3]) @ r[4:7]; c = Ai[:3, 3]; pts += [c - ext, c + ext]
    pts = np.array(pts)
    lo, hi = pts.min(0) - pad - off, pts.max(0) + pad + off
    if bounds is not None:
        lo = np.maximum(lo, bounds[0]); hi = np.minimum(hi, bounds[1])
    n = np.ceil((hi - lo) / h).astype(int) + 1
    g = _grid(P, lo, h, *n, wr, off, shell)
    v, f, _, _ = marching_cubes(g, 0.0, spacing=(h, h, h))
    v = (v + lo).astype(np.float64)
    f = f[:, ::-1].copy() if _flip(v, f, P, wr, off, shell) else f
    if decim > 0:
        import fast_simplification as fs
        vv, ff = fs.simplify(v.astype(np.float32), f.astype(np.int32), decim)
        v, f = vv.astype(np.float64), ff
    N = _project(P, v, wr, off, shell, 3)
    W = _weights(P, v, nbones, soft)
    b4, w4 = top4(W)
    return dict(v=v.astype('f4'), n=N.astype('f4'), f=f.astype('i4'), b=b4, w=w4)


def _flip(v, f, P, wr, off, shell):
    t = f[:: max(1, len(f) // 400)]
    c = v[t].mean(1)
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    N = _project(P, c.copy(), wr, off, shell, 0)
    return (fn * N).sum() < 0


def top4(W):
    idx = np.argsort(-W, 1)[:, :4]
    if idx.shape[1] < 4:
        idx = np.pad(idx, ((0, 0), (0, 4 - idx.shape[1])))
        w = np.take_along_axis(W, idx, 1); w[:, W.shape[1]:] = 0
    else:
        w = np.take_along_axis(W, idx, 1)
    w = w / (w.sum(1, keepdims=True) + 1e-9)
    return idx.astype('i4'), w.astype('f4')


@nb.njit(parallel=True, fastmath=True, cache=True)
def dist(P, V):
    o = np.empty(V.shape[0])
    for i in nb.prange(V.shape[0]): o[i] = _eval(P, V[i, 0], V[i, 1], V[i, 2], 0., 0., 0.)
    return o
