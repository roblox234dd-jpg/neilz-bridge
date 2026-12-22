"""Small geometry kit: parts, lofts, locks of hair, patches projected onto a surface."""
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

nrm = lambda a: a/np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
def sstep(x, a, b): t = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1); return t*t*(3-2*t)
def keys(tab, n, t=None):
    """Monotone interpolation of a table of rows to n rows."""
    tab = np.asarray(tab, float); t = np.linspace(0, 1, len(tab)) if t is None else np.asarray(t, float)
    return PchipInterpolator(t, tab, axis=0)(np.linspace(t[0], t[-1], n))
def spline(pts, n):
    pts = np.asarray(pts, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts[:, :3], axis=0), axis=1)**.6)]
    return CubicSpline(d/d[-1], pts, axis=0, bc_type='natural')(np.linspace(0, 1, n))

class Part:
    def __init__(s, name, mat):
        s.name, s.mat = name, mat; s.V, s.F, s.UV, s.G, s.n, s.g = [], [], [], [], 0, 0; s.W, s.morph = {}, {}; s.flat = False
    def add(s, V, F, UV, weights=None, orient=None, morph=None):
        """orient: None = leave, 'vol' = outward by signed volume, (3,) direction = face that way."""
        V = np.asarray(V, float).reshape(-1, 3); UV = np.asarray(UV, float).reshape(-1, 2); F = [tuple(f) for f in F]
        if orient is not None:
            s0 = 0.
            c = V.mean(0)
            for f in F:
                p = V[list(f)]; a = np.cross(p[1]-p[0], p[2]-p[0]) + (np.cross(p[2]-p[0], p[3]-p[0]) if len(f) == 4 else 0)
                s0 += a @ ((p.mean(0)-c) if isinstance(orient, str) else np.asarray(orient, float))
            if s0 < 0: F = [f[::-1] for f in F]
        s.V.append(V); s.UV.append(UV); s.G.append(np.full(len(V), s.g)); s.g += 1
        s.F += [tuple(int(i)+s.n for i in f) for f in F]
        w = weights(V) if callable(weights) else (weights or {})
        for b in set(s.W)|set(w):
            s.W.setdefault(b, [np.zeros(s.n)] if s.n else [])
            s.W[b].append(np.broadcast_to(np.asarray(w.get(b, 0.), float), (len(V),)).copy())
        for k in set(s.morph)|set(morph or {}):
            s.morph.setdefault(k, [np.zeros((s.n, 3))] if s.n else [])
            s.morph[k].append((morph or {}).get(k, np.zeros_like(V)))
        s.n += len(V); return s
    def done(s):
        s.V, s.UV, s.G = np.vstack(s.V), np.vstack(s.UV), np.concatenate(s.G)
        s.W = {k: np.concatenate(v) for k, v in s.W.items()}; s.morph = {k: np.vstack(v) for k, v in s.morph.items()}
        return s
    def normals(s):
        """Area weighted normals, welded by position inside one shell so UV seams stay invisible."""
        N = np.zeros_like(s.V)
        for f in s.F:
            p = s.V[list(f)]; a = np.cross(p[1]-p[0], p[2]-p[0]) + (np.cross(p[2]-p[0], p[3]-p[0]) if len(f) == 4 else 0)
            for i in f: N[i] += a
        k = np.c_[np.round(s.V*2e4), s.G]; _, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel()
        A = np.zeros((inv.max()+1, 3)); np.add.at(A, inv, N); return nrm(A[inv])

def grid_faces(r, c, off=0):
    i = np.arange(r-1)[:, None]*c + np.arange(c-1)[None]; i = i.ravel()+off
    return np.c_[i, i+c, i+c+1, i+1]
def uvbox(u, v, box, S=2048.):
    x, y, w, h = box; e = 14      # keep clear of neighbours when mipmapped
    return np.stack([(x+e+np.clip(u, 0, 1)*(w-2*e))/S, 1-(y+e+np.clip(v, 0, 1)*(h-2*e))/S], -1)

def ringpts(row, phi):
    """row = zf, zb, yf, yb, w, n (front/back heights and depths, half width, superellipse exponent)."""
    zf, zb, yf, yb, w, n = row; c, s = np.cos(phi), np.sin(phi)
    x = w*np.sign(s)*abs(s)**(2/n); m = (1+np.sign(c)*abs(c)**(2/n))/2
    return np.stack([x, yb+(yf-yb)*m, zb+(zf-zb)*m], -1)
def loft(rows, phi): return np.stack([ringpts(r, phi) for r in rows])

def bvh(V, F): return BVHTree.FromPolygons([tuple(map(float, v)) for v in V], [tuple(map(int, f)) for f in F])
def cast_y(tree, x, z, y0=-1.):
    """Front projection: first surface hit travelling back from y0. NaN when it misses."""
    out = np.full(np.shape(x), np.nan); N = np.zeros(np.shape(x)+(3,))
    for i in np.ndindex(np.shape(x)):
        h = tree.ray_cast(Vector((float(x[i]), y0, float(z[i]))), Vector((0, 1, 0)))
        if h[0]: out[i] = h[0].y; N[i] = h[1]
    return out, N

def frames(P, up):
    T = nrm(np.gradient(P, axis=0)); up = np.broadcast_to(np.asarray(up, float), P.shape)
    N = nrm(up-(up*T).sum(-1, keepdims=True)*T); return T, N, np.cross(T, N)

def lock(part, P, width, thick, up, u0, du, n=26, weights=None, v=(0, 1), under=.35, seg=10, blunt=False, crease=0.):
    """A tapered lock of hair along key points P; width/thick are (t,value) tables, up = outward direction."""
    P = np.asarray(P, float); t = np.linspace(0, 1, n)
    C = spline(P, n); f = lambda tab: PchipInterpolator(*np.asarray(tab, float).T)(t)
    w, h = f(width), f(thick)
    U = up(C) if callable(up) else (spline(up, n) if np.ndim(up) == 2 else up)
    T, N, B = frames(C, U)
    a = np.linspace(0, 2*np.pi, seg+1); ca, sa = np.cos(a), np.sin(a)
    prof = np.where(sa > 0, sa*(1-crease*np.exp(-(ca/.22)**2)), under*sa)
    V = C[:, None]+B[:, None]*(ca*w[:, None])[..., None]+N[:, None]*(prof*h[:, None])[..., None]
    uu = np.where(a <= np.pi, a/np.pi, 2-a/np.pi)
    UV = np.stack([np.broadcast_to(u0+uu*du, V.shape[:2]), np.broadcast_to((1-(v[0]+(v[1]-v[0])*t))[:, None], V.shape[:2])], -1)
    F = [tuple(q) for q in grid_faces(n, seg+1)]; V = V.reshape(-1, 3); UV = UV.reshape(-1, 2)
    k = len(V); V = np.vstack([V, C[0], C[-1]]); UV = np.vstack([UV, [u0+du/2, 1-v[0]], [u0+du/2, 1-v[1]]])
    F += [(k, i, i+1) for i in range(seg)]+[(k+1, (n-1)*(seg+1)+i+1, (n-1)*(seg+1)+i) for i in range(seg)]
    return part.add(V, F, UV, weights, 'vol')

def tube(part, V, UV, weights=None, cap=(True, True), orient='vol'):
    """Closed tube from a [rings, cols+1, 3] array whose last column repeats the first."""
    r, c = V.shape[:2]; F = [tuple(q) for q in grid_faces(r, c)]; P = V.reshape(-1, 3); Q = UV.reshape(-1, 2)
    for e, ri in ((0, 0), (1, r-1)):
        if cap[e]:
            k = len(P); P = np.vstack([P, V[ri, :-1].mean(0)]); Q = np.vstack([Q, UV[ri].mean(0)])
            F += [((k, ri*c+i, ri*c+i+1) if e == 0 else (k, ri*c+i+1, ri*c+i)) for i in range(c-1)]
    return part.add(P, F, Q, weights, orient)

def sweep(C, r, n=20, up=(0, -1, 0), ry=None):
    """Round tube rings around a centre line."""
    C = np.asarray(C, float); T, N, B = frames(C, up); a = np.linspace(0, 2*np.pi, n+1); r = np.broadcast_to(r, len(C)); ry = r if ry is None else np.broadcast_to(ry, len(C))
    return C[:, None]+N[:, None]*(np.cos(a)*ry[:, None])[..., None]+B[:, None]*(np.sin(a)*r[:, None])[..., None], a

def solid(part, top, bot, F, UV, rim, weights=None, facing=None, UVb=None):
    """Closed shell from matching top/bottom vertex sets; rim = ordered boundary loop."""
    part.add(top, F, UV, weights, facing); part.g -= 1
    part.add(bot, [f[::-1] for f in F], UV if UVb is None else UVb, weights, None if facing is None else -np.asarray(facing, float)); part.g -= 1
    L = np.r_[rim, rim[0]]; n = len(L); V = np.vstack([top[L], bot[L]]); q = UV if UVb is None else UVb
    c = top[L].mean(0); F2 = [(i, i+1, n+i+1, n+i) for i in range(n-1)]
    s = sum(np.cross(V[f[1]]-V[f[0]], V[f[3]]-V[f[0]]) @ (V[f[0]]-c) for f in F2)
    part.g += 1
    return part.add(V, F2 if s > 0 else [f[::-1] for f in F2], np.vstack([UV[L], q[L]]), weights)

def patch(part, poly, surf, lift, thick, box, spacing=.006, weights=None, uvb=None, smooth_y=False):
    """A cloth piece cut from a 2D front view polygon (x,z) and laid on surf(x,z)->y. lift may be f(x,z)."""
    poly = np.asarray(poly, float); B = []
    for a, b in zip(poly, np.roll(poly, -1, 0)):
        k = max(1, int(np.ceil(np.linalg.norm(b-a)/spacing))); B += [a+(b-a)*i/k for i in range(k)]
    B = np.array(B); nb = len(B); lo, hi = B.min(0), B.max(0)
    gx, gz = np.meshgrid(np.arange(lo[0], hi[0], spacing), np.arange(lo[1], hi[1], spacing)); g = np.c_[gx.ravel(), gz.ravel()]
    def inside(p):
        a, b = B, np.roll(B, -1, 0); c = (a[None, :, 1] > p[:, None, 1]) != (b[None, :, 1] > p[:, None, 1])
        with np.errstate(all='ignore'): xi = (b[None, :, 0]-a[None, :, 0])*(p[:, None, 1]-a[None, :, 1])/(b[None, :, 1]-a[None, :, 1])+a[None, :, 0]
        return (c & (p[:, None, 0] < xi)).sum(1) % 2 == 1
    g = g[inside(g)]
    if len(g): g = g[np.linalg.norm(g[:, None]-B[None], axis=-1).min(1) > spacing*.55]
    P = np.vstack([B, g]) if len(g) else B
    v2, _, f2, ov, _, _ = delaunay_2d_cdt([Vector(p) for p in P], [], [list(range(nb))], 1, 1e-7)
    Q = np.array([[v.x, v.y] for v in v2]); idx = {o: i for i, os in enumerate(ov) for o in os}; rim = [idx[i] for i in range(nb)]
    y = surf(Q[:, 0], Q[:, 1]); l = lift(Q[:, 0], Q[:, 1]) if callable(lift) else lift
    top = np.c_[Q[:, 0], y-l, Q[:, 1]]; bot = top+[0, thick, 0]
    uv = uvbox((Q[:, 0]-lo[0])/(hi[0]-lo[0]), (hi[1]-Q[:, 1])/(hi[1]-lo[1]), box)
    return solid(part, top, bot, [tuple(f) for f in f2], uv, rim, weights, (0, -1, 0), None if uvb is None else np.broadcast_to(uvb, uv.shape))
