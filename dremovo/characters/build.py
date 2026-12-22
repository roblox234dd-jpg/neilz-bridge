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


SHAPES = {  # half-width of the lower face at y = 0, .01, .025, .05, .09, .14, .20, .26, .32, .40 : always a plain round chin
    'round':  [.012, .088, .137, .189, .244, .292, .332, .360, .378, .386],
    'square': [.014, .096, .148, .200, .250, .290, .324, .348, .364, .374],
    'long':   [.010, .076, .119, .164, .213, .257, .296, .326, .347, .362],
    'oval':   [.011, .080, .125, .173, .226, .273, .314, .344, .365, .378],
    'heart':  [.011, .080, .126, .176, .232, .284, .330, .362, .383, .390],
    'pear':   [.013, .092, .143, .196, .250, .297, .334, .358, .372, .376],
}


def head_mesh(H, chin, jaw=1., wide=1., skin=(1, .9, .84), cheek=0., nose=1., shape='oval', chinz=0., len_=1.):
    ys = np.unique(np.r_[np.linspace(0, .06, 14), np.linspace(.06, .5, 46), np.linspace(.5, .9, 26), 1 - (np.linspace(.316, 0, 14)) ** 2]); R = spl(ROWS, ys); sw = spl(np.c_[[0, .01, .025, .05, .09, .14, .20, .26, .32, .40, .48, .56], SHAPES[shape] + [.383, .387]], np.minimum(ys, .56)); R[:, 0] = np.where(ys < .55, sw, R[:, 0]); R[:, 1] += chinz * np.exp(-((ys - .03) / .07) ** 2); nu = 88; th = np.linspace(0, 2 * np.pi, nu + 1); V = np.zeros((len(ys), nu + 1, 3))
    for i, (w, zf, zb, rn, zm) in enumerate(R):
        y = ys[i]; jw = 1 + (jaw - 1) * np.exp(-((y - .10) / .13) ** 2); w = w * wide * jw + cheek * .02 * np.exp(-((y - .27) / .07) ** 2); s, c = np.sin(th), np.cos(th); ex = 2 / (2 + (1 - rn) * 4); x = w * np.sign(s) * np.abs(s) ** ex
        z = np.where(c > 0, zm + (zf - zm) * np.abs(c) ** ex, zm + (zb - zm) * np.abs(c)); V[i] = np.stack([x, np.full_like(x, y), z], 1)
    f = grid_f(nu + 1, len(ys)); v = V.reshape(-1, 3); n0 = _seam(normals(v, f), nu + 1, len(ys)); front = np.clip((v[:, 2] - .15) / .15, 0, 1); x, y = v[:, 0], v[:, 1]
    # features: nose, eye sockets, lips, philtrum, cheeks
    br = np.interp(y, [.205, .228, .246, .275, .34, .42], [0, .5, 1, .60, .22, 0]); d = .046 * nose * br * np.exp(-(x / (.030 + .012 * (y < .27))) ** 2) - .020 * np.exp(-((np.abs(x) - .17) / .095) ** 2 - ((y - .41) / .075) ** 2) + .010 * np.exp(-(x / .06) ** 2 - ((y - .165) / .014) ** 2) + .010 * np.exp(-(x / .05) ** 2 - ((y - .122) / .016) ** 2) - .006 * np.exp(-(x / .07) ** 2 - ((y - .145) / .008) ** 2) + .008 * np.exp(-((np.abs(x) - .2) / .09) ** 2 - ((y - .285) / .06) ** 2) - .008 * np.exp(-(x / .1) ** 2 - ((y - .085) / .02) ** 2)
    v = v.copy(); v[:, 2] += d * front; n1 = _seam(normals(v, f), nu + 1, len(ys)); el = v - np.array([0, .47, -.02]); el /= np.array([.40, .56, .44]) ** 2; el /= np.linalg.norm(el, axis=1, keepdims=True)
    k = (front * .62)[:, None]; n = n1 * .50 * k + n0 * (1 - k) + el * .50 * k; n /= np.linalg.norm(n, axis=1, keepdims=True)
    f = orient(v, f, n); uv = np.stack([.5 + x / .9, 1 - y / .9], 1); uv[v[:, 2] < .06, 0] = np.where(x[v[:, 2] < .06] > 0, 1.2, -.2); ao = np.clip(.72 + .28 * np.clip((n[:, 1] + .75) * 2, 0, 1), 0, 1)
    m = fin(v * H + np.asarray(chin), f, n, np.c_[np.tile(skin, (len(v), 1)), ao], uv, (-1, FACE, 0, 0), .8)
    jd = np.zeros((len(v), 3), 'f4'); q = np.clip((.20 - y) / .10, 0, 1); q = q * q * (3 - 2 * q); jd[:, 1] = -q * .052 * H; jd[:, 2] = -q * .018 * H; m['jaw'] = jd * np.clip((v[:, 2] + .3) / .5, 0, 1)[:, None]; bind(m, 'head'); return m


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
        rad = C - HC; rad /= np.linalg.norm(rad, axis=1, keepdims=True); out = (hN >= 0)[None, :, None]; nn = np.where(out, nn * .62 + rad[:, None] * .5 * (up is None), nn); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
        f = grid_f(nu, n, wrap=True); v = v.reshape(-1, 3); nn = nn.reshape(-1, 3); f = orient(v, f, nn); g = (t ** tm)[:, None]; c1 = s.c1 if tipc is None else np.asarray(tipc); c = (s.c0 * (1 - g) + c1 * g) * tone * (1 + s.rs.uniform(-.045, .045)); c = np.repeat(c[:, None], nu, 1).reshape(-1, 3); ao = np.tile(np.where(hN >= 0, 1 - .10 * np.abs(u), .52), n)
        s.id += 1; uv = np.stack([np.tile(np.where(hN >= 0, u * .3 + .5, .5), n) + s.id, np.repeat(t, nu)], 1); m = fin(v * s.H + s.chin, f, nn, np.c_[np.clip(c, 0, 1), ao], uv, (-1, HAIR, 0, 0), np.repeat(np.minimum(1, (1 - t) * 7) * o, nu)); bind(m, bone)
        m['_g'] = (grp or 'fix'); m['_C'] = C * s.H + s.chin; m['_t'] = np.repeat(t, nu); m['_p'] = (stiff, damp, grav, bone); s.L.append(m); return m

    def arc(s, az, ph, off, w, **k):
        """lock given by az/ph/off control lists on the hair surface"""
        q = np.linspace(0, 1, 7); f = lambda a: spl(np.stack([np.linspace(0, 1, len(a)), a], 1), q) if len(a) > 2 else np.linspace(a[0], a[-1], 7); return s.lock(hs(f(az), f(ph), f(off), k.pop('taper', 0.)), w, **k)

    def cap(s, front=56, side=92, back=128, off=.012, tone=.86):
        nu, nv = 72, 20; az = np.linspace(-180, 180, nu + 1); a = np.abs(az); lim = spl([[0, front], [28, front + 1], [48, front + 9], [66, side - 10], [84, side + 6], [100, side + 16], [140, back], [180, back]], a); V = np.concatenate([hs(az, lim * q, off * (1 - .7 * (q > .97))) for q in np.linspace(0.001, 1, nv)]); n = (V - HC) / HR ** 2; n /= np.linalg.norm(n, axis=1, keepdims=True)
        f = orient(V, grid_f(nu + 1, nv), n); q = np.repeat(np.linspace(0, 1, nv), nu + 1); m = fin(V * s.H + s.chin, f, n, (*(np.clip(s.c0 * tone, 0, 1)), .85), np.stack([np.tile(az / 9., nv), q * .5], 1), (-1, HAIR, 0, 0), 0.); s.extra.append(bind(m, 'head'))

    def add(s, m): s.extra.append(nochain(m) if 'b' in m else bind(m, 'head'))

    def build(s):
        G = {}
        for m in s.L: G.setdefault(m['_g'], []).append(m)
        for g, ms in G.items():
            ci = -1
            if g != 'fix': st, dm, gr, bone = ms[0]['_p']; ci = s.ch.add(np.mean([m['_C'] for m in ms], 0), bone, st, dm, gr, 0.)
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
    def torso(s, t=.0, waist=1., hem=None, k=.05, shoulder=0.):
        J, g, sk = s.J, s.g, s.sk; sc = Sculpt(); hw = abs(J['thighL'][0]); sh = sk.shw; y = lambda a: J['hips'] * (1 - a) + J['neck'] * a
        sc.ell(J['hips'] + [0, -.01, -.006], (hw + .068 * g + t, .115 + t, .098 * g + t), B['hips'], k=k); sc.cap(y(.10), y(.36), .088 * g * waist + t, .082 * g * waist + t, B['spine'], k=k, sq=(1.12, 1, .82)); sc.ell(y(.66) + [0, 0, .004], (sh * .86 + t, .165 + t, .098 * g + t), B['chest'], k=k)
        for S, sg in (('L', 1), ('R', -1)): sc.cap(J['clav' + S] + [.03 * sg, .004, -.02], J['uarm' + S] + [-.012 * sg, .002 + shoulder, 0], .040 * g + t, .046 * g + t, B['clav' + S], k=.055)
        if s.bust > 0:
            for S, sg in (('L', 1), ('R', -1)): sc.ell(y(.62) + [sg * sh * .40, 0, .075 * g], (.056 * s.bust + t, .054 * s.bust + t, .050 * s.bust + t), B['chest'], k=.04)
        return sc
    def arms(s, sc, t=0., r=(.041, .036, .030), wr=1.0, cuff=None, sides='LR', k=.045, flare=0., open_=.0):
        """sleeves down to fraction wr of forearm"""
        J, g = s.J, s.g
        for S in sides:
            a, e, h = J['uarm' + S], J['farm' + S], J['hand' + S]; d = nz(h - e); end = e + (h - e) * wr; sc.cap(a, e, r[0] * g + t, r[1] * g + t, B['uarm' + S], k=k); sc.cap(e, end - d * .01, r[1] * g + t, r[2] * g + t + flare, B['farm' + S], k=.03)
            if cuff: sc.cap(end - d * (cuff[1] + .004), end - d * .006, cuff[0] + t, cuff[0] + t, B['farm' + S], k=.006)
            if open_ > 0: sc.cap(end - d * open_, end + d * .06, (cuff[0] if cuff else r[2] * g) + t + flare - .008, (cuff[0] if cuff else r[2] * g) + t + flare - .007, B['farm' + S], op=SUB, k=.004)
            for q in [0]: sc.cap(end + d * .012, end + d * .10, .09, .09, 0, op=SUB, k=.004) if not open_ else sc.cap(end + d * .055, end + d * .16, .10, .10, 0, op=SUB, k=.003)
        return sc
    def legs(s, sc=None, t=0., r=(.078, .054, .046, .034), hips=True, k=.04, to=1., flare=0., crease=0.):
        J, g = s.J, s.g; sc = sc or Sculpt()
        if hips: hw = abs(J['thighL'][0]); sc.ell(J['hips'] + [0, -.012, -.006], (hw + .066 * g + t, .10 + t, .096 * g + t), B['hips'], k=.05)
        for S in 'LR':
            a, kn, f = J['thigh' + S], J['shin' + S], J['foot' + S]; end = kn + (f - kn) * to; sc.cap(a + [0, -.02, 0], kn, r[0] * g + t, r[1] * g + t, B['thigh' + S], k=k); m = kn + (end - kn) * .32; sc.cap(kn, m + [0, 0, -.006], r[1] * g + t, (r[2] + .004) * g + t, B['shin' + S], k=.03); sc.cap(m + [0, 0, -.006], end, (r[2] + .004) * g + t, r[3] * g + t + flare, B['shin' + S], k=.03)
        return sc
    def shoe(s, S, L=.13, r=.040, sole=.018, shaft=0., shr=.05, toe=1., heel=0.):
        J = s.J; f = J['foot' + S]; sg = 1 if S == 'L' else -1; sc = Sculpt(); x = f[0] * 1.02; g = s.g ** .5; T = J['toe' + S]; y0 = sole + r * .55
        sc.cap([x, y0 + .012, f[2] - .022], [x + .004 * sg, y0, T[2] - .02], r * g, r * .98 * g, B['foot' + S], k=.03, sq=(1, 1.05, 1)); sc.cap([x + .004 * sg, y0 - .002, T[2] - .01], [x + .006 * sg, y0 - .004, T[2] + .052 * toe], r * 1.05 * g, r * .82 * g, B['toe' + S], k=.03, sq=(1.05, .82, 1)); sc.cap([x, y0 + .02, f[2] - .004], [f[0], f[1] + .05 + shaft, f[2] + .0], r * .95 * g, shr, B['shin' + S], k=.035)
        if shaft: sc.cap([f[0], f[1] + .05 + shaft, f[2]], [f[0], f[1] + .10 + shaft, f[2]], shr * .86, shr * .86, B['shin' + S], op=SUB, k=.004)
        sc.box([x, sole * .5 - .2, f[2] + .05], (.3, .2, .4), .0, op=SUB, k=.006); so = Sculpt(); so.cap([x, sole * .5, f[2] - .02], [x + .004 * sg, sole * .5, T[2] - .01], r * 1.05 * g, r * 1.06 * g, B['foot' + S], k=.02); so.cap([x + .004 * sg, sole * .5, T[2] - .01], [x + .006 * sg, sole * .5, T[2] + .055 * toe], r * 1.1 * g, r * .86 * g, B['toe' + S], k=.02); so.box([x, .3 + sole * 1.1, f[2] + .05], (.3, .3, .4), .0, op=SUB, k=.003); so.box([x, -.3, f[2] + .05], (.3, .3, .4), .0, op=SUB, k=.002)
        return sc, so
    def hand(s, S, t=0., r=1.):
        J = s.J; w, hl = J['hand' + S], s.sk.handL; sg = 1 if S == 'L' else -1; D = s.sk.D * [sg, 1, 1]; z = np.array([0, 0, 1.]); pn = s.sk.pn * [sg, 1, 1]; sc = Sculpt(); q = hl * .078 * r; sc.cap(w - D * .035, w + D * hl * .12, hl * .135 * r + t, hl * .15 * r + t, B['hand' + S], k=.02, sq=(1, 1, 1))
        for k_, sp in (('ix', .10), ('md', .035), ('rg', -.035), ('pk', -.10)):
            a, b = J[k_ + '1' + S], J[k_ + '2' + S]; ln = {'ix': .26, 'md': .30, 'rg': .27, 'pk': .21}[k_] * hl; sc.cap(w + D * hl * .12 + z * hl * sp, a, hl * .105 * r + t, q * 1.12 + t, B['hand' + S], k=.012); sc.cap(a, b, q * 1.05 + t, q * .95 + t, B[k_ + '1' + S], k=.004); sc.cap(b, b + D * ln, q * .95 + t, q * .66 + t, B[k_ + '2' + S], k=.004)
        a, b = J['th1' + S], J['th2' + S]; sc.cap(w + D * hl * .10 + z * hl * .10, a, hl * .13 * r + t, hl * .11 * r + t, B['hand' + S], k=.012); sc.cap(a, b, hl * .11 * r + t, q * 1.12 + t, B['th1' + S], k=.012); sc.cap(b, b + nz(b - a) * hl * .20, q * 1.12 + t, q * .74 + t, B['th2' + S], k=.005); return sc


def neckskin(sk, col, r=.045, g=1.):
    J = sk.J; sc = Sculpt(); sc.cap(J['neck'] + [0, -.01, .006], J['neck'] * .35 + J['head'] * .65, r * 1.12, r, B['neck'], k=.03); sc.cap(J['neck'] * .35 + J['head'] * .65, J['head'] + [0, .035, -.01], r, r * 1.02, B['head'], k=.03); sc.cap(J['clavL'] + [.05, -.0, -.0], J['clavR'] + [-.05, .0, -.0], .040 * g, .040 * g, B['chest'], k=.05); sc.ell(J['chest'] + (J['neck'] - J['chest']) * .55 + [0, 0, .008], (sk.shw * .70, .12, .080 * g), B['chest'], k=.04)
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
