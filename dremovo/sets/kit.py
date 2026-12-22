"""Shared building blocks for sets: boxes with world-scale UVs, houses, trees, props."""
import numpy as np
from engine.meshlib import *
from engine.tex_env import ID
rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
def Ry(a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def B(c, h, tex='white', col=(1, 1, 1), uv=.5, spec=0., rot=None, ao=1., kind=0): return box(c, np.asarray(h) / 2, col, ID[tex], uv, kind, spec, rot, ao)
def place(m, x, z, yaw=0., y=0., s=1.): return xform(m, Ry(yaw), (x, y, z), s)
def quad(P, n, uv, col=(1, 1, 1), layer=0, kind=1, sway=0., ao=1.):
    """P (k,4,3) cards"""
    P = np.asarray(P, float); k = len(P); f = (np.arange(k)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3); m = fin(P.reshape(-1, 3), f, np.repeat(np.asarray(n, float).reshape(-1, 3), 4, 0) if np.ndim(n) == 2 else np.tile(n, (k * 4, 1)), np.ones(4), np.tile(uv, (k, 1)), (layer, kind, 0, sway)); c = np.asarray(col, float); m['c'][:, :3] = np.repeat(c, 4, 0) if c.ndim == 2 else c; m['c'][:, 3] = np.repeat(ao, 4) if np.ndim(ao) else ao; return m
UVQ = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float) * .976 + .012


def cards(C, r, rs, layer, N_, col, ao, sway=.5):
    """randomly turned leaf cards at centres C with radius r and shading normal N_"""
    k = len(C); u = rs.randn(k, 3); u[:, 1] *= .6; u /= np.linalg.norm(u, axis=1, keepdims=True); w = np.cross(u, rs.randn(k, 3)); w /= np.linalg.norm(w, axis=1, keepdims=True); r = np.broadcast_to(r, (k,))[:, None]; P = np.stack([C - u * r - w * r, C + u * r - w * r, C + u * r + w * r, C - u * r + w * r], 1); return quad(P, N_, UVQ, col, layer, 1, sway, ao)


def tree(kind, h=7., seed=0, lean=0.):
    """maple / birch with real branches and a layered crown"""
    rs = np.random.RandomState(seed); birch = kind == 'birch'; tex = ID['birch' if birch else 'bark']; n = 12; t = np.linspace(0, 1, n); P = np.stack([lean * t ** 1.6 * h + rs.normal(0, .03, n).cumsum() * h * .05, t * h * .92, rs.normal(0, .03, n).cumsum() * h * .05], 1); r0 = h * (.017 if birch else .026); ms = [tube(P, r0 * (1 - t * .86) * (1 + .55 * np.exp(-t * 16)), 9, layer=tex, uvs=(1, .5), cap=False)]; tips = []
    for i in range(11 if birch else 13):
        q = rs.uniform(.30 if not birch else .38, .95); b = np.array([np.interp(q, t, P[:, j]) for j in range(3)]); a = i * 2.4 + rs.uniform(-.4, .4); L = h * (.30 if not birch else .22) * (1.12 - q * .75) * rs.uniform(.8, 1.2); up = .55 if not birch else .75; d = np.array([np.cos(a), up, np.sin(a)]); m = b + d * L * .5; e = b + d * L + [0, -.10 * L if not birch else -.30 * L, 0]; c = curve([b, m, e], 7); ms.append(tube(c, r0 * .42 * (1 - q * .5) * np.linspace(1, .18, 7), 6, layer=tex, uvs=(1, .5), cap=False)); tips += [(c[4], .8), (e, 1.)]
    cen = np.array([P[-1, 0] * .8, h * (.66 if not birch else .68), 0]); R = np.array([.36, .34, .36]) * h if not birch else np.array([.21, .34, .21]) * h; k = 150 if not birch else 120; u = rs.randn(k, 3); u /= np.linalg.norm(u, axis=1, keepdims=True); C = cen + u * R * (rs.rand(k, 1) ** .42); tp = np.array([q[0] for q in tips]); C = np.r_[C, tp[rs.randint(len(tp), size=60)] + rs.normal(0, .05 * h, (60, 3))]; C = C[C[:, 1] > h * .26]
    D_ = np.linalg.norm(C[:, None] - C[None], axis=2); C = C[(D_ < .125 * h).sum(1) >= 4]      # no lone tufts hanging away from the crown
    C[:, 1] -= (.10 * h * np.clip(np.linalg.norm((C - cen)[:, ::2], axis=1) / R[0], 0, 1.2) ** 2) if birch else 0; N_ = (C - cen) / R; dep = np.clip(np.linalg.norm(N_, axis=1), 0, 1); N_ = N_ / (np.linalg.norm(N_, axis=1, keepdims=True) + 1e-6) * .8 + [0, .45, 0]; N_ /= np.linalg.norm(N_, axis=1, keepdims=True); ao = np.clip(.38 + .62 * dep * np.clip(.62 + .5 * N_[:, 1], .3, 1), 0, 1); lay = ID[{'maple': 'leafO', 'red': 'leafR', 'birch': 'leafY'}[kind]]; col = np.ones((len(C), 3)) * rs.uniform(.86, 1.08, (len(C), 1)) * (1 + rs.uniform(-.05, .05, (len(C), 3))); ms.append(cards(C, h * (.085 if not birch else .070) * rs.uniform(.8, 1.25, len(C)), rs, lay, N_, np.clip(col, 0, 1.1), ao, .30)); return join(ms)


def firs(P, seed=0):
    rs = np.random.RandomState(seed); Q = []; N_ = []; C = []
    for x, y, z, h in P:
        a0 = rs.uniform(0, 3)
        for a in (a0, a0 + 1.05, a0 + 2.1): d = np.array([np.cos(a), 0, np.sin(a)]) * h * .24; Q.append([[x, y, z] - d, [x, y, z] + d, np.array([x, y + h, z]) + d, np.array([x, y + h, z]) - d]); N_.append([-np.sin(a) * .5, .7, abs(np.cos(a)) * .5 + .2]); C.append(np.ones(3) * rs.uniform(.75, 1.15))
    return quad(Q, np.array(N_), UVQ, np.array(C), ID['fir'], 1, .10, .85)


def window(w=.86, h=1.12, lit=1., trim=(.92, .92, .9), shut=None):
    """carved casing, glass, mullions; origin at the centre, facing +z"""
    t = .10; ms = [B((0, 0, .005), (w, h, .02), 'white', np.array([1., .74, .38]) if lit > 0 else (.10, .13, .20), 1, kind=2 if lit > 0 else 0, spec=lit if lit > 0 else .9)]; T = lambda c, s, **k: B(c, s, 'plank', trim, .7, **k)
    ms += [T((-w / 2 - t / 2, 0, .05), (t, h + .1, .07)), T((w / 2 + t / 2, 0, .05), (t, h + .1, .07)), T((0, -h / 2 - .06, .07), (w + .36, .08, .12)), T((0, h / 2 + .06, .06), (w + .30, .12, .09)), T((0, 0, .025), (.045, h, .03)), T((0, h * .18, .025), (w, .045, .03))]
    p = np.array([[-w / 2 - .16, h / 2 + .12], [-w * .28, h / 2 + .20], [0, h / 2 + .40], [w * .28, h / 2 + .20], [w / 2 + .16, h / 2 + .12]])
    for a, b in zip(p, p[1:]): ms.append(beam((*a, .06), (*b, .06), .07, .09, col=trim, layer=ID['plank']))
    ms.append(T((0, h / 2 + .20, .035), (.30, .16, .03))); ms.append(T((0, h / 2 + .20, .055), (.13, .13, .03), rot=rot2(.785)))
    for i in range(7): x = (i - 3) / 3 * (w / 2 + .10); ms.append(T((x, -h / 2 - .14, .06), (.07, .10, .03), rot=rot2(.785)))
    if shut is not None:
        for sg in (1, -1): x = sg * (w / 2 + t + .20); ms += [B((x, 0, .035), (.36, h + .04, .035), 'plank', shut, .9), B((x, h * .30, .058), (.30, .06, .02), 'plank', shut * .8, .9), B((x, -h * .30, .058), (.30, .06, .02), 'plank', shut * .8, .9)]
    return join(ms)


def rot2(a): c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])


def tri(a, b, c, tex='plank', col=(1, 1, 1), n=(0, 0, 1)): v = np.array([a, b, c], float); f = orient(v, np.array([[0, 1, 2]]), np.tile(n, (3, 1)).astype(float)); return fin(v, f, np.tile(n, (3, 1)), (*col, 1), v[:, :2] * .5, (ID[tex], 0, 0, 0))


def house(w=6., d=7., h=2.7, col=(1, 1, 1), trim=rgb('dfe6e8'), shut=None, lit=(1, 1), seed=0, porch=True, roof=(1, 1, 1), up=False):
    """izba, front towards +z, origin on the ground at the centre of the front wall"""
    rs = np.random.RandomState(seed); zc = -d / 2; ms = [B((0, .22, zc), (w + .16, .5, d + .16), 'stucco', (.52, .50, .50), .4), B((0, .42 + h / 2, zc), (w, h, d), 'log', col, .42)]; H = .42 + h; rh = w * .46
    for sg in (1, -1):
        for z in (0, -d): ms.append(tube([(sg * w / 2, .4, z), (sg * w / 2, H, z)], .15, 10, col=np.array(col) * .8, layer=ID['bark'], uvs=(1, .5)))
        a = np.array([0, H + rh, 0]); b = np.array([sg * (w / 2 + .55), H - .30, 0]); L = np.linalg.norm(b - a); ang = np.arctan2((b - a)[1], (b - a)[0]); c = (a + b) / 2; ms.append(xform(box((0, 0, 0), (L / 2, .07, d / 2 + .5), roof, ID['shingle'], .42), rot2(ang), (c[0], c[1] + .05, zc))); ms.append(beam((0, H + rh + .02, .52), (sg * (w / 2 + .58), H - .30, .52), .05, .22, col=trim, layer=ID['plank']))
        for i in range(9): q = (i + .5) / 9; p = a * (1 - q) + b * q; ms.append(B((p[0], p[1] - .16, .53), (.10, .16, .04), 'plank', trim, .8, rot=rot2(.785)))
    ms += [tri((-w / 2 - .02, H - .02, 0), (w / 2 + .02, H - .02, 0), (0, H + rh, 0), 'plank', np.array(col) * .86), tri((-w / 2, H - .02, -d), (w / 2, H - .02, -d), (0, H + rh, 0 - d), 'plank', np.array(col) * .86, (0, 0, -1)), B((0, H, .03), (w + .1, .16, .10), 'plank', trim, .6)]
    ms.append(xform(window(.60, .74, lit[0] * .8, trim), t=(0, H + rh * .36, .02))); xs = [-w * .30, 0, w * .30] if w > 6.5 else [-w * .27, w * .27]
    for i, x in enumerate(xs): ms.append(xform(window(.84, 1.10, lit[i % len(lit)], trim, shut), t=(x, .42 + h * .52, .02)))
    for z in (-d * .3, -d * .7):
        for sg in (1, -1): ms.append(xform(window(.80, 1.05, lit[(1 if sg > 0 else 0) % len(lit)] * .9, trim, shut), Ry(sg * np.pi / 2), (sg * (w / 2 + .02), .42 + h * .52, z)))
    ms += [B((w * .2, H + rh + .1, -d * .45), (.6, 1.5, .6), 'stucco', (.62, .40, .34), .5), B((w * .2, H + rh + .88, -d * .45), (.74, .12, .74), 'stucco', (.4, .36, .36), .5)]
    if porch:
        x = -w / 2 - .75; ms += [B((x, .2, -1.5), (1.5, .4, 2.), 'plank', (.6, .55, .5), .5), B((x, .12, -.36), (1.2, .22, .34), 'plank', (.55, .5, .46), .5), B((-w / 2 - .02, 1.42, -1.5), (.06, 2.0, .95), 'plank', rgb('6b8f8c'), .8)]; ms += [B((x + sx * .66, 1.4, -1.5 + sz * .9), (.11, 2.1, .11), 'plank', trim, .7) for sx in (-1, 1) for sz in (-1, 1)]; ms += [xform(box((0, 0, 0), (.98, .05, 1.25), roof, ID['shingle'], .42), rot2(.30), (x - .05, 2.55, -1.5)), B((x - .66, .85, -1.5), (.06, .07, 1.8), 'plank', trim, .7)]; ms += [B((x - .66, .60, -2.35 + .2 * i), (.04, .5, .05), 'plank', trim, .7) for i in range(9)]
    return join(ms)


def fence(z0, z1, x, seed=0, col=(.62, .58, .54), gap=.155):
    rs = np.random.RandomState(seed); n = int(abs(z1 - z0) / gap); ms = []
    for i in range(n):
        z = z0 + (z1 - z0) * i / n; h = .98 + rs.uniform(-.06, .06); c = np.array(col) * rs.uniform(.78, 1.12); t = rs.normal(0, .025); m = box((0, h / 2, 0), (.012, h / 2, .050), c, ID['plank'], .9); v = m['v']; tp = v[:, 1] > h * .9; v[tp, 1] -= np.abs(v[tp, 2]) * 1.3; ms.append(xform(m, np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]]), (x, .04, z)))
    for y in (.32, .78): ms.append(box((x - .03 * np.sign(x) * -1, y, (z0 + z1) / 2), (.022, .035, abs(z1 - z0) / 2), np.array(col) * .8, ID['plank'], .6))
    ms += [B((x + .05 * np.sign(x), .55, z), (.12, 1.15, .12), 'bark', (.9, .85, .8), .6) for z in np.arange(min(z0, z1), max(z0, z1), 2.4)]; return join(ms)


def lamp_post(h=2.9, sg=1):
    """wooden post, bracket and a hanging glass lantern; glow centre returned"""
    ms = [tube([(0, 0, 0), (0, h, 0)], .065, 8, layer=ID['bark'], uvs=(1, .5)), beam((0, h - .15, 0), (sg * .62, h - .05, 0), .06, .07, layer=ID['bark']), beam((0, h - .55, 0), (sg * .34, h - .10, 0), .045, .05, layer=ID['bark'])]; c = np.array([sg * .56, h - .42, 0]); ms += lantern(c, .10, (1., .70, .34), 1.); ms.append(tube([c + [0, .20, 0], c + [0, .34, 0]], .006, 5, (.2, .2, .2))); return join(ms), c


def lantern(c, r, col, em, metal=(.16, .15, .16)):
    c = np.asarray(c, float); H = r * 1.5; ms = [paint(lathe(np.array([(0, -H * .52), (.78, -H * .50 / 1), (.90, 0), (.72, H * .45), (0, H * .47)]) * [r, 1], 16, c), np.array(col), ID['white'], 2, em)]; ms += [lathe(np.array([(0, -H * .66), (r * 1.05, -H * .66), (r * 1.10, -H * .56), (r * .95, -H * .48), (0, -H * .48)]), 16, c, col=metal, spec=.5), lathe(np.array([(0, H * .92), (r * .16, H * .90), (r * .22, H * .72), (r * .92, H * .52), (r * .98, H * .44), (0, H * .44)]), 16, c, col=metal, spec=.5)]
    for i in range(4): a = i * np.pi / 2 + .4; q = np.array([np.cos(a), 0, np.sin(a)]) * r * .97; ms.append(tube([c + q + [0, -H * .52, 0], c + q * .97 + [0, H * .48, 0]], r * .055, 5, metal))
    ms.append(tube(c + np.stack([np.cos(t := np.linspace(0, np.pi, 12)) * r * .55, H * .72 + np.sin(t) * r * .85, 0 * t], 1), r * .045, 5, metal)); return ms


def horn(c, r=.26, L=.42, yaw=0., pitch=.12):
    """street loudspeaker"""
    pr = np.array([(0, -L * .55), (.055, -L * .55), (.075, -L * .45), (.075, -L * .15), (.05, -L * .05), (.06, .02), (.10, L * .22), (.17, L * .38), (r, L * .5), (r * 1.03, L * .5), (r * .98, L * .47), (.15, L * .34), (.08, L * .18), (.03, 0), (0, .0)]); m = lathe(pr, 28, col=(.52, .56, .56), spec=.45); X = np.array([[1, 0, 0], [0, np.cos(np.pi / 2 + pitch), -np.sin(np.pi / 2 + pitch)], [0, np.sin(np.pi / 2 + pitch), np.cos(np.pi / 2 + pitch)]]); return xform(m, Ry(yaw) @ X, c)
