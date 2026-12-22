"""Character sculpting toolkit: head loft, hair locks, SDF bodies, simulated cloth, hands, shoes."""
import numpy as np
from engine.sdf import Sculpt, mesh as sdf_mesh, rot_xyz, ADD, SUB, INT
from engine.meshlib import *
from engine.rig import Skel, Chains, B, NB, nz, FING

SKIN, FACE, HAIR, CLOTH, SHINY, GLOW = 9, 10, 11, 12, 13, 14
rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])

# ---------------------------------------------------------------- head (units of head height, chin = y0)
ROWS = np.array([  # y, half-width, z front, z back, roundness(front), z of max width
    [0.000, .034, .346, .296, 1.00, .322], [.008, .062, .360, .272, 1.00, .315], [.024, .102, .371, .232, 1.0, .298], [.050, .150, .378, .175, 1.0, .264], [.090, .207, .384, .090, 1.0, .205],
    [.140, .263, .391, -.015, 1.0, .135], [.200, .312, .397, -.140, .98, .070], [.260, .343, .403, -.255, .95, .030], [.320, .361, .407, -.330, .93, .012], [.400, .373, .408, -.385, .92, .0],
    [.480, .381, .413, -.415, .92, 0], [.560, .387, .420, -.432, .94, 0], [.640, .388, .419, -.436, .97, 0], [.720, .378, .405, -.425, 1, 0], [.800, .348, .368, -.392, 1, 0], [.870, .298, .310, -.335, 1, 0], [.930, .226, .232, -.255, 1, 0], [.970, .150, .152, -.170, 1, 0], [.992, .078, .078, -.09, 1, 0], [1.0, .004, .004, -.006, 1, 0]])


SHAPES = {'round': (.388, 1.06, .43), 'square': (.374, 1.02, .42), 'long': (.362, 1.14, .47), 'oval': (.376, 1.14, .46), 'heart': (.390, 1.18, .46), 'pear': (.382, 1.06, .44)}   # cheek half-width, roundness power, height where the jaw ellipse starts


def head_mesh(H, chin, jaw=1., wide=1., skin=(1, .9, .84), cheek=0., nose=1., shape='oval', chinz=0., len_=1.):
    q = np.linspace(0, 1, 30) ** 2 * .10; ys = np.unique(np.r_[q, np.linspace(.10, .5, 40), np.linspace(.5, .9, 26), 1 - (np.linspace(.316, 0, 14)) ** 2]); R = spl(ROWS, ys); W_, pw, y1 = SHAPES[shape]; u = np.clip((y1 - ys) / y1, 0, 1); el_ = np.sqrt(np.clip(1 - u ** 2, 0, 1)) ** pw
    k = np.clip((ys - y1) / (.62 - y1), 0, 1); k = k * k * (3 - 2 * k); R[:, 0] = np.where(ys < .62, W_ * el_ * (1 - k) + .387 * k, R[:, 0])
    v_ = np.clip((.17 - ys) / .17, 0, 1); ze = np.sqrt(1 - v_ ** 2); R[:, 1] = np.where(ys < .17, .255 + (.392 - .255) * ze ** .9, R[:, 1]); R[:, 2] = np.where(ys < .30, .235 - .53 * np.clip(ys / .30, 0, 1) ** .92, R[:, 2]); R[:, 4] = np.where(ys < .30, R[:, 2] + (R[:, 1] - R[:, 2]) * (.42 + .0 * ys), R[:, 4]); kk = np.clip((ys - .22) / .14, 0, 1); R[:, 4] = np.where((ys >= .22) & (ys < .40), R[:, 4] * (1 - kk) + 0. * kk, R[:, 4]); R[:, 3] = 1 - (1 - R[:, 3]) * np.clip((ys - .16) / .34, 0, 1); nu = 88; th = np.linspace(0, 2 * np.pi, nu + 1); V = np.zeros((len(ys), nu + 1, 3))
    for i, (w, zf, zb, rn, zm) in enumerate(R):
        y = ys[i]; w = w * wide; s, c = np.sin(th), np.cos(th); ex = 2 / (2 + (1 - rn) * 4); x = w * np.sign(s) * np.abs(s) ** ex
        z = np.where(c > 0, zm + (zf - zm) * np.abs(c) ** ex, zm + (zb - zm) * np.abs(c)); V[i] = np.stack([x, np.full_like(x, y), z], 1)
    # relax the jaw rows a little so no ridge survives
    for it in range(3): V[1:26] = V[1:26] * .5 + (V[0:25] + V[2:27]) * .25
    f = grid_f(nu + 1, len(ys)); v = V.reshape(-1, 3); n0 = _seam(normals(v, f), nu + 1, len(ys)); front = np.clip((v[:, 2] - .15) / .15, 0, 1); x, y = v[:, 0], v[:, 1]
    br = np.interp(y, [.205, .228, .246, .275, .34, .42], [0, .5, 1, .60, .22, 0]); d = .040 * nose * br * np.exp(-(x / (.030 + .012 * (y < .27))) ** 2) - .014 * np.exp(-((np.abs(x) - .17) / .095) ** 2 - ((y - .40) / .075) ** 2) + .006 * np.exp(-(x / .06) ** 2 - ((y - .152) / .014) ** 2) + .006 * np.exp(-(x / .05) ** 2 - ((y - .115) / .016) ** 2) + .008 * np.exp(-((np.abs(x) - .2) / .09) ** 2 - ((y - .27) / .07) ** 2)
    v = v.copy(); v[:, 2] += d * front; n1 = _seam(normals(v, f), nu + 1, len(ys)); el = v - np.array([0, .46, -.02]); el /= np.array([.40, .54, .43]) ** 2; el /= np.linalg.norm(el, axis=1, keepdims=True)
    k = (front * .62)[:, None]; n = n1 * .42 * k + n0 * (1 - k) + el * .58 * k; n /= np.linalg.norm(n, axis=1, keepdims=True)
    f = orient(v, f, n); uv = np.stack([.5 + x / .9, 1 - y / .9], 1); uv[v[:, 2] < .06, 0] = np.where(x[v[:, 2] < .06] > 0, 1.2, -.2); uv[v[:, 2] < -.15, 1] = 1.4; ao = np.clip(.72 + .28 * np.clip((n[:, 1] + .75) * 2, 0, 1), 0, 1)
    m = fin(v * H + np.asarray(chin), f, n, np.c_[np.tile(skin, (len(v), 1)), ao], uv, (-1, FACE, 0, 0), .8)
    jd = np.zeros((len(v), 3), 'f4'); q = np.clip((.20 - y) / .10, 0, 1); q = q * q * (3 - 2 * q); jd[:, 1] = -q * .045 * H; jd[:, 2] = -q * .012 * H; m['jaw'] = jd * np.clip((v[:, 2] + .3) / .5, 0, 1)[:, None]; bind(m, 'head'); return m


def _seam(n, nu, nv):
    n = n.reshape(nv, nu, 3); a = n[:, 0] + n[:, -1]; a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9; n[:, 0] = n[:, -1] = a; return n.reshape(-1, 3)


def bind(m, bone, w=None):
    n = len(m['v']); m['b'] = np.zeros((n, 4), 'i4'); m['w'] = np.zeros((n, 4), 'f4')
    if isinstance(bone, str): m['b'][:, 0] = B[bone]; m['w'][:, 0] = 1
    else: m['b'][:], m['w'][:] = bone, w
    return nochain(m)


def nochain(m):
    n = len(m['v']); m.setdefault('c0', np.full(n, -1, 'i4')); m.setdefault('c1', np.full(n, -1, 'i4')); m.setdefault('ct', np.zeros(n, 'f4')); m.setdefault('cb', np.zeros(n, 'f4')); return m


# ---------------------------------------------------------------- hair
HC, HR = np.array([0, .575, -.004]), np.array([.402, .440, .442])


def hs(az, ph, off=0., taper=.0, zfront=0.):
    """hair surface: az deg (0 front, + left), ph deg from crown; >90 hangs down."""
    az, ph, off = np.broadcast_arrays(np.radians(np.asarray(az, float)), np.asarray(ph, float), np.asarray(off, float)); p = np.radians(np.minimum(ph, 90)); lo = np.maximum(ph - 90, 0) / 90 * .58; k = (1 - taper * np.clip(lo / .6, 0, 1.4)); s, c = np.sin(p) * k, np.cos(p); a = HR[:, None] + off.ravel()[None]
    x = a[0] * (s * np.sin(az)).ravel(); y = a[1] * c.ravel() - lo.ravel(); z = a[2] * (s * np.cos(az)).ravel(); return np.stack([x, y, z], 1) + HC


class Hair:
    def __init__(s, sk, ch, c0, c1, hi=None, seed=1, thick=.42, streak=1.):
        s.sk, s.ch, s.c0, s.c1, s.seed = sk, ch, np.asarray(c0), np.asarray(c1), seed; s.rs = np.random.RandomState(seed); s.L = []; s.id = 0; s.H = sk.H; s.chin = sk.chin; s.thick = thick; s.extra = []

    def lock(s, P, w, grp=None, stiff=70., grav=.15, thick=None, prof=(2.6, .85), root=.55, twist=0., tone=1., n=15, seg=None, bone='head', o=1., up=None, damp=5., flat=.3, tipc=None, tm=1.4):
        """P: control points in head units (k,3)."""
        C = curve(P, n) if len(P) > 2 else np.linspace(P[0], P[-1], n); t = np.linspace(0, 1, n); ww = w * np.minimum(1, root + (1 - root) * t / .28) * np.maximum(1 - t ** prof[0], 0) ** prof[1]; ww = np.maximum(ww, .0015); th = (thick or s.thick) * ww
        T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; cen = HC if up is None else np.asarray(up); N = C - cen; N[:, 1] *= np.where(C[:, 1] < cen[1], .12, 1.); N -= T * (N * T).sum(1, keepdims=True); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
        if twist: a = twist * t; Bv = np.cross(T, N); N = N * np.cos(a)[:, None] + Bv * np.sin(a)[:, None]
        Bv = np.cross(T, N); u = np.array([-1, -.72, -.34, 0, .34, .72, 1., .55, 0, -.55]); hN = np.array([0, .55, .90, 1, .90, .55, 0, -flat, -flat * 1.3, -flat]); nu = len(u)
        v = C[:, None] + Bv[:, None] * (u[None, :, None] * ww[:, None, None]) + N[:, None] * (hN[None, :, None] * th[:, None, None]); cn = np.stack([u * 1.0, np.where(hN >= 0, hN * .9 + .25, -1.)], 1); cn /= np.linalg.norm(cn, axis=1, keepdims=True); nn = Bv[:, None] * cn[None, :, :1] + N[:, None] * cn[None, :, 1:]
        rad = C - HC; rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-9; out = (hN >= 0)[None, :, None]; nn = np.where(out, nn * .62 + rad[:, None] * .5 * (up is None), nn); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
        f = grid_f(nu, n, wrap=True); v = v.reshape(-1, 3); nn = nn.reshape(-1, 3); f = orient(v, f, nn); g = (t ** tm)[:, None]; c1 = s.c1 if tipc is None else np.asarray(tipc); c = (s.c0 * (1 - g) + c1 * g) * tone * (1 + s.rs.uniform(-.045, .045)); c = np.repeat(c[:, None], nu, 1).reshape(-1, 3); ao = np.tile(np.where(hN >= 0, 1 - .10 * np.abs(u), .52), n)
        s.id += 1; uv = np.stack([np.tile(np.where(hN >= 0, u * .3 + .5, .5), n) + s.id, np.repeat(t, nu)], 1); m = fin(v * s.H + s.chin, f, nn, np.c_[np.clip(c, 0, 1), ao], uv, (-1, HAIR, 0, 0), np.repeat(np.minimum(1, (1 - t) * 7) * o, nu)); bind(m, bone)
        m['_g'] = (grp or 'fix'); m['_C'] = C * s.H + s.chin; m['_t'] = np.repeat(t, nu); m['_p'] = (stiff, damp, grav, bone); s.L.append(m); return m

    def arc(s, az, ph, off, w, **k):
        """lock given by az/ph/off control lists on the hair surface"""
        q = np.linspace(0, 1, 7); f = lambda a: spl(np.stack([np.linspace(0, 1, len(a)), a], 1), q) if len(a) > 2 else np.linspace(a[0], a[-1], 7); return s.lock(hs(f(az), f(ph), f(off), k.pop('taper', 0.)), w, **k)

    def cap(s, front=56, side=92, back=128, off=.012, tone=.86):
        nu, nv = 72, 20; az = np.linspace(-180, 180, nu + 1); a = np.abs(az); lim = spl([[0, front], [28, front + 1], [40, front + 5], [54, side - 12], [68, side - 2], [84, side + 6], [100, max(side + 12, back - 8)], [140, back], [180, back + 3]], a); V = np.concatenate([hs(az, lim * q, off * (1 - .7 * (q > .97))) for q in np.linspace(0.001, 1, nv)]); n = (V - HC) / HR ** 2; n /= np.linalg.norm(n, axis=1, keepdims=True)
        f = orient(V, grid_f(nu + 1, nv), n); q = np.repeat(np.linspace(0, 1, nv), nu + 1); m = fin(V * s.H + s.chin, f, n, (*(np.clip(s.c0 * tone, 0, 1)), .85), np.stack([np.tile(az / 9., nv), q * .5], 1), (-1, HAIR, 0, 0), 0.); s.extra.append(bind(m, 'head'))

    def add(s, m): s.extra.append(nochain(m) if 'b' in m else bind(m, 'head'))

    def build(s):
        G = {}
        for m in s.L: G.setdefault(m['_g'], []).append(m)
        for g, ms in G.items():
            ci = -1
            if g != 'fix': st, dm, gr, bone = ms[0]['_p']; ci = s.ch.add(np.mean([m['_C'] for m in ms], 0), bone, st, dm, gr, getattr(s, 'col', {}).get(g, 0.))
            for m in ms: m['c0'][:] = ci; m['ct'] = m['_t'].astype('f4')
        return join([{k: v for k, v in m.items() if k[0] != '_'} for m in s.L + s.extra])


# ---------------------------------------------------------------- bodies (SDF)
UVW, UVH = 1.25, 2.0


def garment(sc, col, layer, kind=CLOTH, spec=0., h=.007, wr=.0009, o=1., soft=.022, decim=.35, shell=0., off=0., ao=None, cols=None, uvmode='front', bounds=None):
    m = sdf_mesh(sc, h, NB, soft, wr, off, shell, decim=decim, bounds=bounds); v, n = m['v'], m['n']; uv = np.stack([v[:, 0] / UVW + .5, 1 - v[:, 1] / UVH], 1); lay = np.where(n[:, 2] >= -.05, layer, layer + 1) if layer >= 0 else np.full(len(v), -1.); A = np.clip(.80 + .22 * n[:, 1], .55, 1.) if ao is None else np.full(len(v), ao); c = np.tile(np.asarray(col, 'f4'), (len(v), 1)) if cols is None else cols(v, n)
    M = fin(v, m['f'], n, np.c_[c, A], uv, (0, kind, spec, 0), o); M['m'][:, 0] = lay; M['b'], M['w'] = m['b'], m['w']; return nochain(M)


class Bod:
    """Collects primitives around a skeleton; helper radii scale with build."""
    def __init__(s, sk, bust=0., build=1.): s.sk, s.J, s.bust, s.g = sk, sk.J, bust, build
    def torso(s, t=.0, waist=1., low=True, k=.05):
        """slim torso; t = cloth thickness. low=False stops at the waist."""
        J, g, sk = s.J, s.g, s.sk; sc = Sculpt(); hw = abs(J['thighL'][0]); sh = sk.shw; y = lambda a: J['hips'] * (1 - a) + J['neck'] * a
        if low: sc.ell(J['hips'] + [0, -.005, -.004], (hw + .050 * g + t, .098 + t, .080 * g + t), B['hips'], k=k)
        sc.cap(J['clavL'], J['clavR'], .030 * g + t, .030 * g + t, B['chest'], k=k)
        sc.cap(y(.08), y(.40), .078 * g * waist + t, .076 * g * waist + t, B['spine'], k=k, sq=(1.10, 1, .84)); sc.ell(y(.64) + [0, 0, .002], (sh * .84 + t, .150 + t, (.080 if s.bust > 0 else .074) * g + t), B['chest'], k=k)
        for S, sg in (('L', 1), ('R', -1)): sc.cap(J['clav' + S] + [.02 * sg, .006, -.012], J['uarm' + S] + [-.016 * sg, .002, 0], .030 * g + t, .031 * g + t, B['clav' + S], k=.05)
        if s.bust > 0:
            for S, sg in (('L', 1), ('R', -1)): sc.ell(y(.60) + [sg * sh * .40, 0, .055 * g], (.050 * s.bust + t, .050 * s.bust + t, .045 * s.bust + t), B['chest'], k=.05)
        return sc
    def arms(s, sc, t=0., r=(.032, .027, .021), wr=1.0, sides='LR', k=.04, puff=0., cuff=None):
        """round sleeves with a clean flat opening at fraction wr of the forearm"""
        J, g = s.J, s.g ** .7
        for S in sides:
            a, e, h = J['uarm' + S], J['farm' + S], J['hand' + S]; d = nz(h - e); end = e + (h - e) * wr; sc.cap(a, e, r[0] * g + t, r[1] * g + t + puff, B['uarm' + S], k=k); sc.cap(e, end - d * .02, r[1] * g + t + puff, r[2] * g + t + puff * .8, B['farm' + S], k=.03)
            if cuff: sc.cap(end - d * (cuff + .006), end - d * .004, r[2] * g + t * .55, r[2] * g + t * .55, B['farm' + S], k=.010)
        for S in sides:
            e, h = J['farm' + S], J['hand' + S]; d = nz(h - e); end = e + (h - e) * wr; sc.cap(end + d * .40, end + d * .401, .40, .40, 0, op=SUB, k=.006); sc.cap(end - d * .03, end + d * .02, r[2] * g + t * .55 - .008, r[2] * g + t * .55 - .008, 0, op=SUB, k=.002)
        return sc
    def legs(s, sc=None, t=0., r=(.063, .043, .040, .026), hips=True, to=1., wide=0.):
        J, g = s.J, s.g ** .7; sc = sc or Sculpt()
        if hips: hw = abs(J['thighL'][0]); sc.ell(J['hips'] + [0, -.010, -.004], (hw + .048 * g + t, .088 + t, .078 * g + t), B['hips'], k=.03)
        for i, S in enumerate('LR'):
            k = .030 if i == 0 else .014; a, kn, f = J['thigh' + S], J['shin' + S], J['foot' + S]; end = kn + (f - kn) * to; m = kn + (end - kn) * .30; sc.cap(a + [0, -.025, 0], kn, r[0] * g + t, r[1] * g + t + wide * .5, B['thigh' + S], k=k); sc.cap(kn, m + [0, 0, -.005], r[1] * g + t + wide * .5, r[2] * g + t + wide * .7, B['shin' + S], k=k); sc.cap(m + [0, 0, -.005], end, r[2] * g + t + wide * .7, r[3] * g + t + wide, B['shin' + S], k=k)
        return sc
    def shoe(s, S, r=.030, sole=.018, shaft=0., shr=.036, L=1.):
        """plain shoe: heel cup, low instep, rounded toe box, flat sole; shaft>0 makes a boot. -> upper, sole, solid upper"""
        J = s.J; f = J['foot' + S]; g = s.g ** .5; x = f[0]; sg = 1 if S == 'L' else -1; T = J['toe' + S]; y0 = sole + .001; zt = T[2] + .036 * L; yt = f[1] + .018 + shaft
        def up():
            sc = Sculpt(); fl = (1, .80, 1); P = [([x, y0 + r * .86, f[2] - .018], r * .90), ([x + .001 * sg, y0 + r * .80, f[2] + .040], r * .90), ([x + .004 * sg, y0 + r * .58, T[2] - .010], r * 1.04), ([x + .003 * sg, y0 + r * .44, zt], r * .86)]
            for (a, ra), (b, rb), bn in zip(P, P[1:], ('foot', 'foot', 'toe')): sc.cap(a, b, ra * g, rb * g, B[bn + S], k=.040, sq=fl)
            sc.cap([x, y0 + r * .9, f[2] - .010], [f[0], yt, f[2] - .002], r * .86 * g, shr * g, B['shin' + S if shaft else 'foot' + S], k=.045); sc.box([x, sole - .20, f[2] + .05], (.3, .20, .4), .0, op=SUB, k=.004); return sc
        full = up(); sc = up(); sc.box([x, yt + .30, f[2]], (.2, .30, .2), 0, op=SUB, k=.004)
        if shaft: sc.cap([f[0], yt - .006, f[2] - .002], [f[0], yt + .08, f[2] - .002], (shr - .008) * g, (shr - .006) * g, 0, op=SUB, k=.003, sq=(1, .45, 1))
        so = Sculpt()
        for (za, ra), (zb, rb), bn in zip([(f[2] - .018, .98), (f[2] + .040, .94), (T[2] - .010, 1.10)], [(f[2] + .040, .94), (T[2] - .010, 1.10), (zt, .94)], ('foot', 'foot', 'toe')): so.cap([x + .002 * sg, sole * .5, za], [x + .003 * sg, sole * .5, zb], ra * r * g, rb * r * g, B[bn + S], k=.03)
        so.box([x, .3 + sole, f[2] + .05], (.3, .3, .4), .0, op=SUB, k=.003); so.box([x, -.3, f[2] + .05], (.3, .3, .4), .0, op=SUB, k=.002); return sc, so, full
    def hand(s, S, t=0., r=1.):
        J = s.J; w, hl = J['hand' + S], s.sk.handL; sg = 1 if S == 'L' else -1; D = s.sk.D * [sg, 1, 1]; z = np.array([0, 0, 1.]); pn = s.sk.pn * [sg, 1, 1]; sc = Sculpt(); q = hl * .078 * r; sc.cap(w - D * .045, w - D * .008, hl * .118 * r + t, hl * .128 * r + t, B['farm' + S], k=.02); sc.cap(w + D * .004, w + D * hl * .12, hl * .132 * r + t, hl * .15 * r + t, B['hand' + S], k=.02)
        for k_, sp in (('ix', .10), ('md', .035), ('rg', -.035), ('pk', -.10)):
            a, b = J[k_ + '1' + S], J[k_ + '2' + S]; ln = {'ix': .26, 'md': .30, 'rg': .27, 'pk': .21}[k_] * hl; sc.cap(w + D * hl * .12 + z * hl * sp, a, hl * .105 * r + t, q * 1.12 + t, B['hand' + S], k=.012); sc.cap(a, b, q * 1.05 + t, q * .95 + t, B[k_ + '1' + S], k=.004); sc.cap(b, b + D * ln, q * .95 + t, q * .66 + t, B[k_ + '2' + S], k=.004)
        a, b = J['th1' + S], J['th2' + S]; sc.cap(w + D * hl * .10 + z * hl * .10, a, hl * .13 * r + t, hl * .11 * r + t, B['hand' + S], k=.012); sc.cap(a, b, hl * .11 * r + t, q * 1.12 + t, B['th1' + S], k=.012); sc.cap(b, b + nz(b - a) * hl * .20, q * 1.12 + t, q * .74 + t, B['th2' + S], k=.005); return sc


def neckskin(sk, col, r=.045, g=1.):
    J = sk.J; sc = Sculpt(); sc.cap(J['neck'] + [0, -.01, .006], J['neck'] * .35 + J['head'] * .65, r * 1.12, r, B['neck'], k=.03); sc.cap(J['neck'] * .35 + J['head'] * .65, J['head'] + [0, .035, -.01], r, r * 1.02, B['head'], k=.03); sc.cap(J['clavL'] + [.03, -.004, -.0], J['clavR'] + [-.03, -.004, -.0], .026 * g, .026 * g, B['chest'], k=.05); sc.ell(J['chest'] + (J['neck'] - J['chest']) * .52 + [0, 0, .002], (sk.shw * .66, .10, .066 * g), B['chest'], k=.04)
    return garment(sc, col, -1, SKIN, h=.006, wr=0, o=.8)


# ---------------------------------------------------------------- cloth sheets with chains
def skirt(ch, c, top, length, flare, bone='hips', nu=72, nv=18, nc=12, pleat=(0, 0), gap=0., stiff=26., damp=4., grav=.35, layer=-1, col=(1, 1, 1), col2=None, uvs=(1, 1), th=.007, hemr=0., arcf=(-180, 180), curve_=1., col_=1., oval=1., weights=None, kind=CLOTH, spec=0., coll=1., wob=.0, o=1., back=0.):
    """conical sheet hanging from ellipse `top`=(rx,rz) at c. gap: opening at the front in degrees."""
    a0, a1 = (arcf if gap == 0 else (gap / 2, 360 - gap / 2)); full = (a1 - a0) >= 359.9; az = np.radians(np.linspace(a0, a1, nu + 1)); s = np.linspace(0, 1, nv); c = np.asarray(c, float); P = []
    def pt(a, s, off=0.):
        rx = top[0] + flare[0] * s ** curve_ + off; rz = top[1] + flare[1] * s ** curve_ + off; f = 1 + pleat[1] * np.cos(a * pleat[0]) * s ** .8 + wob * np.sin(a * 5 + 1.) * s; return np.stack([np.sin(a) * rx * f, -length * s - hemr * s ** 4 * np.cos(a) ** 2 + 0 * a, np.cos(a) * rz * f - back * s * (np.cos(a) < 0)], -1) + c
    chs = [ch.add(np.array([pt(np.radians(a0 + (a1 - a0) * i / (nc if full else nc - 1)), q) for q in np.linspace(0, 1, 9)]), bone, stiff, damp, grav, coll) for i in range(nc)]; ms = []
    for side, off in ((1, 0.), (-1, -th)):
        v = np.concatenate([pt(az, q, off) for q in s]); f = grid_f(nu + 1, nv); n = normals(v, f); rad = v - c; rad[:, 1] = 0; f = orient(v, f, rad * side); n = normals(v, f)
        if full: n = _seam(n, nu + 1, nv)
        U = np.tile(np.linspace(0, 1, nu + 1), nv); q = np.repeat(s, nu + 1); C = np.tile(np.asarray(col, float), (len(v), 1)) if col2 is None else np.asarray(col) * (1 - q[:, None] ** 1.5) + np.asarray(col2) * q[:, None] ** 1.5; m = fin(v, f, n, np.c_[C * (1 if side > 0 else .62), (1. if side > 0 else .6) * np.ones(len(v))], np.stack([U * uvs[0], q * uvs[1]], 1), (layer, kind, spec, 0), o if side > 0 else 0.); bind(m, bone)
        x = U * (nc if full else nc - 1); i0 = np.minimum(x.astype(int), nc - 1 if full else nc - 2); chs_ = np.array(chs); m['c0'] = chs_[i0].astype('i4'); m['c1'] = chs_[(i0 + 1) % nc].astype('i4'); m['cb'] = (x - i0).astype('f4'); m['ct'] = q.astype('f4'); ms.append(m)
    # hem + front edges closed by thickness strips
    a, b = ms; V = lambda m, idx: m['v'][idx]
    for idx in [np.arange((nv - 1) * (nu + 1), nv * (nu + 1))] + ([] if full else [np.arange(0, nv * (nu + 1), nu + 1), np.arange(nu, nv * (nu + 1), nu + 1)]):
        k = len(idx); st = {q: np.concatenate([a[q][idx], b[q][idx]]) for q in a if q != 'f'}; i = np.arange(k - 1); f = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)]); st['f'] = f; st['o'] = st['o'] * 0; ms.append(st)
    return join(ms)


def ribbon(ch, P, w, bone='chest', th=.012, stiff=20., damp=4., grav=.5, col=(1, 1, 1), col2=None, layer=-1, uvs=(1, 1), n=22, kind=CLOTH, up=(0, 0, 1), fringe=0, o=1., coll=0., stripes=None):
    """hanging strip along P (scarf tail, belt end)"""
    C = curve(P, n); t = np.linspace(0, 1, n); T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); N = np.tile(np.asarray(up, float), (n, 1)); N -= T * (N * T).sum(1, keepdims=True); N /= np.linalg.norm(N, axis=1, keepdims=True); Bv = np.cross(T, N); u = np.linspace(-1, 1, 7); q = np.r_[u, u[::-1]]; hh = np.r_[np.sqrt(1 - (u * .96) ** 4), -np.sqrt(1 - (u * .96) ** 4)]; ww = np.broadcast_to(np.asarray(w, float), (n,)) if np.ndim(w) else np.full(n, w)
    v = C[:, None] + Bv[:, None] * (q[None, :, None] * ww[:, None, None]) + N[:, None] * (hh[None, :, None] * th); nn = Bv[:, None] * (q[None, :, None] ** 5) + N[:, None] * np.sign(hh)[None, :, None]; nn = nn / np.linalg.norm(nn, axis=2, keepdims=True); nn = np.broadcast_to(nn, v.shape); k = len(q); v = v.reshape(-1, 3); nn = nn.reshape(-1, 3); f = orient(v, grid_f(k, n, True), nn); tt = np.repeat(t, k); c = np.tile(np.asarray(col, float), (len(v), 1))
    if stripes is not None: c[(np.floor(tt * stripes[0]) % 2) == 1] = stripes[1]
    e = np.arange(k); f = np.r_[f, np.stack([np.full(k - 2, (n - 1) * k), (n - 1) * k + e[1:-1], (n - 1) * k + e[2:]], 1)]; m = fin(v, f, nn, c, np.stack([np.tile(q * .5 + .5, n) * uvs[0], tt * uvs[1]], 1), (layer, kind, 0, 0), o); bind(m, bone); m['c0'][:] = ch.add(C, bone, stiff, damp, grav, coll); m['ct'] = tt.astype('f4'); return m


def attach(m, bone, o=.8, kind=None, spec=None):
    m = dict(m); bind(m, bone); m['o'] = np.full(len(m['v']), o, 'f4')
    if kind is not None: m['m'][:, 1] = kind
    if spec is not None: m['m'][:, 2] = spec
    m['m'][:, 0] = np.where(m['m'][:, 1] >= 9, -1, m['m'][:, 0]); return m


from engine.sdf import _eval
def surfz(sc, x, y, sign=1, z1=.40):
    """z of the sculpt surface at (x,y) seen from the front/back"""
    P = sc.arr(); z = np.linspace(z1, -.05, 220) * sign; d = np.array([_eval(P, x, y, q, 0., 0., 0.) for q in z]); i = np.argmax(d < 0); return z[i] if d[i] < 0 else 0.


def blob(c, r, bone, col, kind=CLOTH, spec=0., o=.8, rot=None, nu=14, nv=9):
    m = sphere((0, 0, 0), r, nu, nv); m = xform(m, rot, c); paint(m, col, -1, kind, spec); return attach(m, bone, o)


def solid(sc, col, bone=None, h=.005, kind=CLOTH, spec=0., o=.8, layer=-1, wr=0., decim=.3, soft=.02, shell=0.):
    m = garment(sc, col, layer, kind, spec, h, wr, o, soft, decim, shell=shell)
    if bone: q = bind({k: v for k, v in m.items() if k not in ('b', 'w', 'c0', 'c1', 'ct', 'cb')}, bone); return q
    return m


def flare(sc, J, y0, y1, r0, r1, sq=(1, 1, .84), k=.06, th=.011, slit=0., inner=.10):
    """adds a hollow bell from y0 down to y1 to a garment sculpt"""
    sc.cap([0, y0, 0], [0, y1 - .06, 0], r0, r1 * 1.02, B['hips'], k=k, sq=sq); sc.cap([0, y0 - inner, 0], [0, y1 - .30, 0], r0 - th + (r1 - r0) * inner / (y0 - y1 + .06), r1 + (r1 - r0) * .35, 0, op=SUB, k=.004, sq=sq); sc.box([0, y1 - .5, 0], (1., .5, 1.), 0, op=SUB, k=.004)
    if slit: sc.box([0, (y0 + y1) / 2 - .5, .3], (slit, (y0 - y1) / 2 + .5, .3), .0, op=SUB, k=.006)
    return sc


def hang(M, m, y0, y1, r0, r1, sq=.84, nc=14, stiff=26., damp=4., grav=.4, coll=1, bone='hips'):
    """drive everything below y0 by a ring of chains"""
    chs = np.array([M.ch.add(np.array([[np.sin(a) * (r0 + (r1 - r0) * q), y0 + (y1 - y0) * q, np.cos(a) * (r0 + (r1 - r0) * q) * sq] for q in np.linspace(0, 1, 7)]), bone, stiff, damp, grav, coll) for a in np.linspace(0, 2 * np.pi, nc, endpoint=False)]); v = m['v']; t = np.clip((y0 - v[:, 1]) / (y0 - y1), 0, 1); arm = np.array([m['w'][:, j] * np.isin(m['b'][:, j], [B[q + S] for q in ('uarm', 'farm', 'hand') for S in 'LR']) for j in range(4)]).sum(0); on = (t > 0) & (arm < .2); x = (np.arctan2(v[:, 0], v[:, 2] / sq) / (2 * np.pi) % 1) * nc; i = x.astype(int) % nc
    m['c0'] = np.where(on, chs[i], -1).astype('i4'); m['c1'] = np.where(on, chs[(i + 1) % nc], -1).astype('i4'); m['cb'] = (x - np.floor(x)).astype('f4'); m['ct'] = np.where(on, t, 0).astype('f4'); b = np.clip(t * 6, 0, 1)[:, None]; hp = np.zeros((len(v), 4), 'f4'); same = on & (t > 1 / 6); m['b'][same] = [B[bone], 0, 0, 0]; m['w'][same] = [1, 0, 0, 0]; return m


# ---------------------------------------------------------------- everyday wardrobe helpers
from engine.sdf import dist
from scipy.spatial import cKDTree


def cut(m, keep):
    f = m['f'][keep]; u, inv = np.unique(f, return_inverse=True); r = {k: np.asarray(v)[u] for k, v in m.items() if k != 'f'}; r['f'] = inv.reshape(-1, 3).astype('i4'); return r


def under(m, *scs, mg=.004):
    """delete the part of a lower layer that is buried in the garments above it: what does not exist cannot poke through"""
    v = m['v'].astype(float); d = np.min([dist(s.arr(), v) for s in scs], 0); return cut(m, ~(d[m['f']] < -mg).all(1))


def stick(m, src, rigid=False):
    """glue a trim piece to a garment: it inherits weights and cloth motion of the nearest fabric"""
    m = dict(m); T = cKDTree(src['v']); i = np.full(len(m['v']), T.query(m['v'].mean(0))[1]) if rigid else T.query(m['v'])[1]
    for k in ('b', 'w', 'c0', 'c1', 'ct', 'cb'): m[k] = src[k][i].copy()
    m['m'][:, 0] = np.where(m['m'][:, 1] >= 9, -1, m['m'][:, 0]); return m


def front(sc, pts, off=.001, sign=1):
    """drape a 2-D polyline (x,y) on the front of a sculpt"""
    p = np.asarray(pts, float); return np.array([[x, y, surfz(sc, x, y, sign) + off * sign] for x, y in p])


def seg(a, b, n=12): return np.linspace(a, b, n)


def ring(c, rx, rz, th, tw, col, n=48, dy=None, kind=CLOTH, spec=0., o=.7):
    """soft fabric band around the neck / waist; dy(angle) bends it"""
    q = np.linspace(0, 2 * np.pi, n + 1); y = np.zeros(n + 1) if dy is None else dy(q); m = tube(np.stack([np.sin(q) * rx, y, np.cos(q) * rz], 1) + np.asarray(c), np.array([[tw, th]] * (n + 1)), 12, col, cap=False, closed=True, frame_up=(0, 1, 0)); m['m'][:] = (-1, kind, spec, 0); m['o'][:] = o; return m


def collar(c, prof, gap, col, col_in=None, point=.0, sq=.92, th=.006, n=48, lean=0.):
    """folded collar: profile (radius, height) swept round the neck with a front gap; `point` drops the front tips"""
    az = np.radians(np.linspace(gap / 2, 360 - gap / 2, n)); pr = curve(np.c_[np.asarray(prof, float), np.zeros(len(prof))], 12)[:, :2]; k = len(pr); s = np.linspace(0, 1, k); fr = np.clip(1 - np.minimum(az, 2 * np.pi - az) / 1.2, 0, 1)[None] ** 1.5
    P = np.stack([np.sin(az)[None] * pr[:, :1], pr[:, 1:] - point * fr * s[:, None] ** 2 - lean * np.cos(az)[None], np.cos(az)[None] * pr[:, :1] * sq], -1) + np.asarray(c); v = P.reshape(-1, 3); f = grid_f(n, k); nn = normals(v, f); ref = v - c; ref[:, 1] = .02; f = orient(v, f, ref); nn = normals(v, f); ms = []
    for sg, cc in ((1, col), (-1, col if col_in is None else col_in)): ms.append(fin(v + nn * sg * th / 2, f if sg > 0 else f[:, ::-1], nn * sg, cc, m=(-1, CLOTH, 0, 0), o=.8 if sg > 0 else 0.))
    e = np.r_[np.arange(n), np.arange(1, k) * n + n - 1, (k - 1) * n + np.arange(n - 2, -1, -1), np.arange(k - 2, -1, -1) * n]; a = v[e] + nn[e] * th / 2; b = v[e] - nn[e] * th / 2; q = len(e); i = np.arange(q - 1); ff = np.r_[np.stack([i, i + 1, i + q + 1], 1), np.stack([i, i + q + 1, i + q], 1)]; vv = np.r_[a, b]; out = np.r_[a, b] - v.mean(0); ms.append(fin(vv, orient(vv, ff, out), None, np.asarray(col) * .92, m=(-1, CLOTH, 0, 0), o=0.)); return join(ms)


def pleats(m, y0, y1, n, amp, sq=.84):
    """sculpt real pleats into a hanging mesh"""
    v = m['v'].astype(float); t = np.clip((y0 - v[:, 1]) / (y0 - y1), 0, 1); a = np.arctan2(v[:, 0], v[:, 2] / sq); w = np.cos(a * n); w = np.sign(w) * np.abs(w) ** .7; r = np.hypot(v[:, 0], v[:, 2]) + 1e-6; k = 1 + amp * w * t ** .8 / r; v[:, 0] *= k; v[:, 2] *= k; on = (t > 0)[:, None]; n2 = normals(v, m['f']); m['v'] = v.astype('f4'); m['n'] = np.where(on, n2, m['n']).astype('f4'); m['c'][:, :3] *= (1 - .10 * np.clip(-w, 0, 1) * t)[:, None]; return m


def hood_down(J, r=1., drop=1.):
    """hood lying on the shoulders: soft roll round the neck plus the bag behind"""
    n = J['neck']; h = Sculpt(); A = np.radians(np.linspace(28, 332, 13)); b = lambda a: .5 - .5 * np.cos(a); P = [(n + [np.sin(a) * (.066 + .010 * b(a)), -.016 + .034 * b(a), np.cos(a) * (.070 + .006 * b(a)) + .002], (.0125 + .0215 * b(a)) * r) for a in A]
    for (p, rp), (q, rq) in zip(P, P[1:]): h.cap(p, q, rp, rq, B['chest'], k=.026)
    h.ell(n + [0, -.050 * drop, -.092], (.082 * r, .078 * drop, .036 * r), B['chest'], k=.045); h.cap(n + [0, .09, -.030], n + [0, .02, -.012], .064, .050, op=SUB, k=.02); return h


def drape(sc, P, off=.004, it=14):
    """project points onto the offset surface of a sculpt: a trim piece laid on fabric can never sink into it"""
    A = sc.arr(); P = np.asarray(P, float); q = P.reshape(-1, 3).copy(); e = 6e-4
    for _ in range(it):
        d = dist(A, q) - off; g = np.stack([dist(A, q + np.eye(3)[i] * e) - dist(A, q - np.eye(3)[i] * e) for i in range(3)], 1); g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9; q -= g * np.clip(d, -.01, .01)[:, None] * .8
    return q.reshape(P.shape)


def sheet(G, col, th=.004, o=.7, ref=(0, 0, 0)):
    """closed thin solid from a grid (nv,nu,3)"""
    nv, nu = G.shape[:2]; v = G.reshape(-1, 3); f = grid_f(nu, nv); r = v - np.asarray(ref); f = orient(v, f, r); n = normals(v, f); a = fin(v + n * th / 2, f, n, col, m=(-1, CLOTH, 0, 0), o=o); b = fin(v - n * th / 2, f[:, ::-1], -n, np.asarray(col) * .8, m=(-1, CLOTH, 0, 0), o=0.)
    e = np.r_[np.arange(nu), np.arange(1, nv) * nu + nu - 1, (nv - 1) * nu + np.arange(nu - 2, -1, -1), np.arange(nv - 2, -1, -1) * nu]; k = len(e); i = np.arange(k - 1); ff = np.r_[np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)]; vv = np.r_[(v + n * th / 2)[e], (v - n * th / 2)[e]]; w = np.r_[v[e], v[e]] - v.mean(0); return join([a, b, fin(vv, orient(vv, ff, w), None, np.asarray(col) * .93, m=(-1, CLOTH, 0, 0), o=0.)])


def solidof(sc):
    """the garment before necklines and openings were cut"""
    r = Sculpt(); r.P = [q for q in sc.P if q[1] == ADD]; return r


def flatcollar(sc, n, col, r0=.046, r1=.100, y0=.008, y1=-.050, gap=26, off=.005, rnd=.45, nu=60, nv=9):
    """round 'Peter Pan' collar lying on the garment"""
    az = np.radians(np.linspace(gap / 2, 360 - gap / 2, nu)); ed = np.minimum(az, 2 * np.pi - az) - np.radians(gap / 2); k = 1 - rnd * np.clip(1 - ed / .50, 0, 1) ** 2.2; s = np.linspace(0, 1, nv)[:, None] * k[None]; ye = y0 + (y1 - y0) * np.cos(az)[None] ** 2; G = np.stack([np.sin(az)[None] * (r0 + (r1 - r0) * s), y0 + (ye - y0) * s, np.cos(az)[None] * (r0 + (r1 - r0) * s) * .95], -1) + n; G = drape(solidof(sc), G, off, 30); return sheet(G, col, .0045, ref=n - [0, .05, 0])


def lapel(sc, sg, inner, outer, col, off=.006, n=40, nv=7):
    """notched lapel laid on a coat front between two polylines (x,y)"""
    def res(p): p = np.asarray(p, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; q = np.linspace(0, d[-1], n); return np.stack([np.interp(q, d, p[:, i]) for i in (0, 1)], 1)
    a, b = res(inner), res(outer); s = np.linspace(0, 1, nv)[:, None, None]; P = a[None] * (1 - s) + b[None] * s; G = np.stack([P[..., 0] * sg, P[..., 1], np.full(P.shape[:2], .16)], -1); A = solidof(sc).arr(); z = np.linspace(.30, .02, 300)
    for i in range(nv):
        for j in range(n): x, y = G[i, j, 0], G[i, j, 1]; d = dist(A, np.c_[np.full(300, x), np.full(300, y), z]); G[i, j, 2] = z[np.argmax(d < off)]
    G[..., 2] += .0015 + .003 * np.sin(np.linspace(0, 1, nv) * np.pi)[:, None]; return sheet(G, col, .004, ref=(0, G[..., 1].mean(), 0))
