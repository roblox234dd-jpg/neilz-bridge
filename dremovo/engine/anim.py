"""Character animation: spring-driven pose keys (anticipation, overlap, settle), planted walk cycle, gaze, blinks, breath, speech."""
import json, os, numpy as np
from .rig import *
from .actor import stand
FPS = 24.
sm = lambda x: (lambda u: u * u * (3 - 2 * u))(np.clip(x, 0, 1)); sm5 = lambda x: (lambda u: u ** 3 * (u * (u * 6 - 15) + 10))(np.clip(x, 0, 1))


def kf(t, *K, e=sm5):
    """eased key frames: (time, value), ..."""
    if t <= K[0][0]: return np.asarray(K[0][1], float) if np.ndim(K[0][1]) else K[0][1]
    for (a, u), (b, v) in zip(K, K[1:]):
        if t < b: q = e((t - a) / (b - a)); return np.asarray(u, float) * (1 - q) + np.asarray(v, float) * q
    return np.asarray(K[-1][1], float) if np.ndim(K[-1][1]) else K[-1][1]


LIPS = None
def lips():
    global LIPS
    if LIPS is None:
        LIPS = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'episodes/ep01/voice_cut/lips.json')))
        for v in LIPS.values(): v['mouth'] = np.array(v['mouth']); v['env'] = np.array(v['env'])
    return LIPS


def sit(M, P=None, seat=.452, lean=.0):
    P = stand(M, P); th = .064 * M.g ** .7 + .012; P['pos'] = (0, seat + .055 + th + .012, 0); P['hips'] = (-.04, 0, 0); P['spine'] = (.06 + lean * .5, 0, 0); P['chest'] = (.05 + lean * .5, 0, 0); P['neck'] = (.02, 0, 0); P['head'] = (-.06, 0, 0)
    for S in 'LR': sg = 1 if S == 'L' else -1; P['foot' + S] = (sg * .115, 0, .36); P['frot' + S] = (0, sg * .10, 0); P['knee' + S] = (.05,)
    return P


def reach(M, P, S, pt, f=(-.3, 0, 1), palm=(0, -1, 0), pole=(1., -.6, -.5), curl=None):
    """put the wrist at pt (character space, x outward for either hand)"""
    sk = M.sk; J = sk.J; sg = 1. if S == 'L' else -1.; m = np.array([sg, 1, 1]); G = solve(sk, P); Rc, Tc = G[B['chest'], :, :3], G[B['chest'], :, 3]; org = Rc @ ((J['uarmL'] + J['uarmR']) / 2) + Tc; P['arm' + S] = Rc.T @ (np.asarray(pt, float) * m - org) * m
    for k, v in (('fdir', f), ('palm', palm), ('pole', pole)): P[k + S] = Rc.T @ (np.asarray(v, float) * m) * m
    if curl is not None: P['curl' + S] = curl
    return P


REST = (.25, .28, .34, .40, .46, .2); FIST = (.85, 1.2, 1.2, 1.2, 1.2, 0.); OPEN = (0., .05, .04, .05, .08, .8); POINT = (.8, 0., 1.15, 1.2, 1.2, 0.); GRIP = (.55, .62, .66, .70, .74, 0.); PINCH = (.75, .75, .9, 1., 1.05, 0.)
GRP = [('pos', 1.7), ('hips', 1.7), ('spine', 2.0), ('chest', 2.2), ('neck', 2.7), ('head', 3.0), ('clav', 2.7), ('arm', 2.5), ('pole', 2.3), ('fdir', 3.1), ('palm', 3.0), ('curl', 3.8), ('foot', 4.), ('frot', 4.), ('knee', 3.), ('toe', 4.)]
FREQ = np.zeros(NP)
for k, s_ in SL.items(): FREQ[s_] = next(f for g, f in GRP if k.startswith(g))


def spring(T, f, z, dt=1 / FPS, sub=4, x0=None):
    """T (n,k) targets -> damped second-order response"""
    X = np.empty_like(T); x = (T[0] if x0 is None else x0).copy(); v = np.zeros_like(x); w = 2 * np.pi * f; h = dt / sub
    for i in range(len(T)):
        for _ in range(sub): v += (w * w * (T[i] - x) - 2 * z * w * v) * h; x += v * h
        X[i] = x
    return X


class Walk:
    """straight walk with planted feet. s(t) = travelled distance"""
    def __init__(s, M, dist, t0, t1, ein=.25, eout=.25, step=None, arms=None, start=None, run=0.):
        s.M, s.D, s.t0, s.t1, s.a, s.b = M, dist, t0, t1, ein, eout; l = step or M.sk.leg * .74 * M.style['stride'] * (1 + .35 * run); s.n = max(1, int(round(dist / l))); s.l = dist / s.n; s.arms = M.style['arms'] if arms is None else arms; s.run = run
        s.pl = {'L': [0.] + [float(k) for k in range(2, s.n + 1, 2)], 'R': [0.] + [float(k) for k in range(1, s.n + 1, 2)]}
        for q in s.pl.values():
            if q[-1] < s.n: q.append(float(s.n))
    def dist(s, t):
        u = np.clip((t - s.t0) / (s.t1 - s.t0), 0, 1); a, b = s.a, s.b; v = 1 / (1 - a / 2 - b / 2)
        if a > 0 and u < a: d = v * u * u / (2 * a)
        elif b <= 0 or u <= 1 - b: d = v * (u - a / 2)
        else: d = 1 - v * (1 - u) ** 2 / (2 * b)
        return d * s.D
    def apply(s, P, t):
        M, sk = s.M, s.M.sk; d = s.dist(t); ph = d / s.l; mv = 1. if s.t0 < t < s.t1 else 0.; u = (t - s.t0) / (s.t1 - s.t0); w = mv * sm(u / max(s.a, .06)) * (1 if s.b <= 0 else sm((1 - u) / max(s.b, .06))); zt = .115; ys = []; st = M.style
        for S, sg in (('L', 1), ('R', -1)):
            K = s.pl[S]; i = 0
            while i + 1 < len(K) and ph >= (K[i] + K[i + 1]) / 2 + .02: i += 1
            c = [q for q in ((K[j], K[j + 1]) for j in range(len(K) - 1))]; pos, y, pit = K[0], 0., 0.
            for a, b in c:
                hw = .38 * (b - a) / 2 * (1 + .25 * s.run); m = (a + b) / 2 if b - a > 1 else (a + .24 if a == 0 else b - .22); g = (ph - (m - hw)) / (2 * hw)
                if g <= 0: pre = np.clip((ph - (m - hw) + .34) / .34, 0, 1); pit = .75 * pre ** 1.5 * w; break
                if g < 1: pos = a + (b - a) * sm(g * .96 + .02); y = (.060 + .10 * s.run) * np.sin(g * np.pi) ** 1.1 * (b - a) / 2; pit = (.75 * (1 - g) ** 1.6 - .36 * np.clip((g - .45) / .55, 0, 1)) * w; break
                pos = b; pit = -.36 * np.clip(1 - (ph - (m + hw)) / .12, 0, 1) * w if ph < m + hw + .12 else 0.
            Rf = eul(pit, 0, 0); f = sk.J['foot' + S]; o = np.array([0, 0, zt if pit > 0 else -.035]); p = np.array([f[0] * (1.08 - .30 * w), y, f[2] + pos * s.l]) + o - Rf @ o; p[1] = max(p[1], 0) if pit <= 0 else p[1]; P['foot' + S] = p; P['frot' + S] = (pit, sg * (.16 - .10 * w), 0); P['toe' + S] = (max(0, pit) * .8 if y < .01 else 0.,)
            A = p + Rf @ (f * [0, 1, 0]); hz = np.hypot(A[0] - sk.J['thigh' + S][0], A[2] - d); L = (sk.tl + sk.sl) * .996; ys.append(A[1] + np.sqrt(max(L * L - hz * hz, .01)) + .055)
        y = sk.J['hips'][1] - .010 * w - (.022 + .02 * s.run) * w * (1 - np.cos(2 * np.pi * ph)) / 2 * 1.0; y = min(y, min(ys) - .002); q = np.sin(np.pi * ph); sw = st['sway']; P['pos'] = (.018 * sw * np.cos(np.pi * ph) * w, y, sk.J['hips'][2] + d); P['hips'] = P['hips'] + np.array([.03 + .06 * s.run, -.13 * q * 1., .035 * sw * np.cos(np.pi * ph)]) * w; P['chest'] = P['chest'] + np.array([.03 + .10 * s.run, .17 * q * 1.1, -.03 * sw * np.cos(np.pi * ph)]) * w; P['neck'] = P['neck'] + np.array([-.02 - .06 * s.run, -.05 * q, 0]) * w; P['head'] = P['head'] + np.array([-.02, -.02 * q, 0]) * w
        for S, k in (('L', 1), ('R', -1)):
            a = s.arms * w * getattr(s, 'mask', {}).get(S, 1.); z = -k * q * sk.arm * .34 * a; P['arm' + S] = P['arm' + S] + np.array([-.012 * a, abs(z) * .22 + .02 * a + .12 * s.run * a, z + .03 * a]); P['fdir' + S] = P['fdir' + S] + np.array([0, 0, z * 1.5 + .12 * a])


class Act:
    """one performance of one character inside a shot"""
    def __init__(s, M, at=(0, 0, 0), base='stand', poses=(), expr=(), gaze=(), say=(), walk=None, seed=0, yaw=None, y=0., damp=None, eyes=1., blink=True, head=1., lamp=None, still=0.):
        s.M, s.at, s.base, s.poses, s.expr, s.gaze, s.say, s.walk, s.seed, s.yaw, s.y, s.eyes, s.blink, s.headk, s.still = M, at, base, list(poses), list(expr), list(gaze), list(say), walk, seed + M.idx * 7, yaw, y, eyes, blink, head, still; b = M.style['bounce']; s.z = damp or np.clip(1.02 - .34 * b, .5, .95)
    def eyept(s, t):
        """rough eye position, used as a gaze target by the others"""
        y = kf(t, *s.yaw) if s.yaw else s.at[2]; d = s.walk.dist(t) if s.walk else 0.; h = s.M.sk.chin[1] + .42 * s.M.sk.H; h = h if s.base != 'sit' else h - s.M.J['hips'][1] + .60; R = Ry(y); return R @ np.array([0, 0, d + .06]) + np.array([s.at[0], s.y + h, s.at[1]])
    def bake(s, t0, t1, resolve):
        """resolve(target) -> world point. returns frames list of (Pose, expr)"""
        M = s.M; n = int(round((t1 - t0) * FPS)); T = t0 + np.arange(n) / FPS; bf = (lambda: sit(M)) if s.base == 'sit' else (lambda: stand(M)); KP = []; prev = bf()
        ps = s.poses or [(t0 - 1, None)]
        if ps[0][0] > t0: ps = [(t0 - 1, None)] + ps
        for k in ps:
            P = bf()
            for f in (k[1] if isinstance(k[1], (list, tuple)) else [k[1]]):
                if f is not None: f(M, P)
            KP.append((k[0], P.a.copy()))
        X = np.empty((n, NP))
        for i, t in enumerate(T):
            j = max(q for q in range(len(KP)) if KP[q][0] <= t or q == 0); X[i] = KP[j][1]
            if j + 1 < len(KP): g = KP[j + 1][0] - t; X[i] -= .13 * (KP[j + 1][1] - KP[j][1]) * sm(1 - abs(g - .10) / .14) * (g < .24)
        X = spring(X, FREQ * (1 + .10 * (M.style['bounce'] - 1)), s.z); rs = np.random.RandomState(s.seed + 3); out = []; L = lips(); bl = []; t = t0 - rs.uniform(0, 2.)
        while t < t1 + 1: t += rs.uniform(1.5, 3.9); bl.append(t); bl += [t + .28] if rs.rand() < .18 else []
        env = np.zeros(n); mouth = np.zeros((n, 3)); mw = np.zeros(n)
        for ts, i_ in s.say:
            q = L[i_]; k = (T - ts) * 48; ok = (k >= 0) & (k < len(q['env']) - 1); env[ok] = np.interp(k[ok], np.arange(len(q['env'])), q['env']); mw[ok] = 1
            for c in range(3): mouth[ok, c] = np.interp(k[ok] + 1.2, np.arange(len(q['mouth'])), q['mouth'][:, c])
        es = np.convolve(np.pad(env, 3, 'edge'), np.array([1, 2, 3, 4, 3, 2, 1]) / 16, 'valid') if n > 7 else env; look = np.zeros((n, 2)); tot = np.zeros((n, 2)); C = []; ph = rs.uniform(0, 6.28, 6); yaw0 = [kf(t, *s.yaw) if s.yaw else s.at[2] for t in T]
        for i, t in enumerate(T):
            P = Pose(X[i].copy()); br = np.sin(t * 1.75 + ph[0]); st = 1 - s.still
            if s.walk: s.walk.apply(P, t)
            P['chest'] = P['chest'] + np.array([-.012 * br, 0, .008 * np.sin(t * .9 + ph[1])]) * st; P['clavL'] = P['clavL'] + np.array([.014 * br, 0]) * st; P['clavR'] = P['clavR'] + np.array([.014 * br, 0]) * st; P['pos'] = P['pos'] + np.array([.006 * np.sin(t * .7 + ph[2]), .0015 * br, .003 * np.sin(t * .5 + ph[3])]) * (st if not s.walk else 0); P['head'] = P['head'] + np.array([.010 * np.sin(t * 1.1 + ph[4]), .014 * np.sin(t * .8 + ph[5]), .010 * np.sin(t * .6 + ph[1])]) * st
            b = M.style['bounce']; P['head'] = P['head'] + np.array([-.055 * es[i] + .03 * np.sin(t * 7.) * es[i], .025 * np.sin(t * 3.1) * es[i], .03 * np.sin(t * 2.3 + 1) * es[i]]) * b ** .5; P['chest'] = P['chest'] + np.array([-.018, 0, 0]) * es[i] * b
            C.append(P); w = 0.; v = np.zeros(2)
            if s.gaze:
                y = yaw0[i]; R = Ry(y); ps_ = R @ P['pos'] + np.array([s.at[0], s.y, s.at[1]]); hy = M.sk.chin[1] + .45 * M.sk.H - M.J['hips'][1]; pit = P['hips'][0] + P['spine'][0] + P['chest'][0]; hd = ps_ + R @ np.array([0, hy * np.cos(pit * .7), hy * np.sin(pit * .7) + .02]); j = max([q for q in range(len(s.gaze)) if s.gaze[q][0] <= t] or [0]); tg = resolve(s.gaze[j][1], t)
                if tg is not None: d = R.T @ (np.asarray(tg, float) - hd); bodyyaw = P['hips'][1] + P['spine'][1] + P['chest'][1]; v = np.array([np.arctan2(d[0], d[2]) - bodyyaw, -np.arctan2(d[1], np.hypot(d[0], d[2])) - pit]); v[0] = (v[0] + np.pi) % (2 * np.pi) - np.pi
            tot[i] = v
        if s.gaze: lag = np.clip(tot, [-1.25, -.75], [1.25, .75]) * [.78, .72] * s.headk; look = spring(np.vstack([lag[:1], lag[:-1]]), 2.3, .82)
        ex = [dict()] if not s.expr else None; keys = sorted({k for e in s.expr for k in e[1]}); DEF = dict(oL=1., oR=1., iris=1., pup=1., hl=1., mw=.45)
        from .face import DEF as FD
        for i, t in enumerate(T):
            P = C[i]; h = P['head'].copy()
            if s.gaze: P['neck'] = P['neck'] + np.array([look[i, 1] * .38, look[i, 0] * .38, 0]); h = h + np.array([look[i, 1] * .62, look[i, 0] * .62, -.06 * look[i, 0]]); P['head'] = h
            E = {}
            for k in keys:
                val = [(a, e.get(k, FD.get(k, 0.))) for a, e in [q[:2] for q in s.expr]]; j = max([q for q in range(len(val)) if val[q][0] <= t] or [0]); d = .16 if len(s.expr[j]) < 3 else s.expr[j][2]; p0 = val[j - 1][1] if j else val[0][1]; E[k] = p0 + (val[j][1] - p0) * sm((t - val[j][0]) / d)
            if s.gaze: r = tot[i] - look[i]; E['lx'] = float(np.clip(E.get('lx', 0) + r[0] * 1.5, -1, 1)); E['ly'] = float(np.clip(E.get('ly', 0) - r[1] * 1.5, -1, 1))
            E['lx'] = E.get('lx', 0) + .05 * np.sin(t * 2.9 + ph[2]) * (np.sin(t * .9) > .2) * st; m = mw[i]
            if m > 0: q = .35 + .65 * min(1, env[i] * 1.5); lau = E.get('laugh', 0.); E['mo'] = E.get('mo', 0) * (1 - q) + np.clip(mouth[i, 0] * 1.05 + lau * .22 * env[i], 0, 1.1) * q; E['mw'] = E.get('mw', FD.get('mw', .45)) * .35 + mouth[i, 1] * .65; E['mr'] = E.get('mr', 0) * .3 + mouth[i, 2] * .8
            if s.blink:
                for b_ in bl:
                    if abs(t - b_) < .14: q = 1 - sm(1 - max(0, abs(t - b_) - .025) / .10); E['oL'] = E.get('oL', 1.) * q; E['oR'] = E.get('oR', 1.) * q
            E.pop('laugh', None); y = yaw0[i]; R = Ry(y); W = Pose(P.a.copy()); W['pos'] = R @ P['pos'] + np.array([s.at[0], s.y, s.at[1]]); W['hips'] = P['hips'] + np.array([0, y, 0])
            for S in 'LR': W['foot' + S] = R @ P['foot' + S] + np.array([s.at[0], s.y, s.at[1]]); W['frot' + S] = P['frot' + S] + np.array([0, y, 0])
            out.append((W, E))
        return out


def grip(ac, S):
    """world frame of the palm: centre, fingers, palm normal, thumb-side axis"""
    sg = 1. if S == 'L' else -1.; m = np.array([sg, 1, 1]); G = ac.G[B['hand' + S]]; R = G[:, :3]; w = R @ ac.sk.J['hand' + S] + G[:, 3]; f = R @ (ac.sk.D * m); p = R @ (ac.sk.pn * m); return w, f, p, R @ np.array([0, 0, 1.])
