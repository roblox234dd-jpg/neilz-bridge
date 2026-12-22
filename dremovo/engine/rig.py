"""Skeleton, pose vector, IK solve, skinning and verlet chains (hair / cloth)."""
import numpy as np, numba as nb
from .sdf import rot_xyz

FING = ['th', 'ix', 'md', 'rg', 'pk']
BONES = ['hips', 'spine', 'chest', 'neck', 'head']
for S in 'LR': BONES += ['clav' + S, 'uarm' + S, 'farm' + S, 'hand' + S] + [f + str(i) + S for f in FING for i in (1, 2)]
for S in 'LR': BONES += ['thigh' + S, 'shin' + S, 'foot' + S, 'toe' + S]
BONES += ['elbL', 'elbR', 'kneL', 'kneR']      # half joints: keep the volume of a sharply bent elbow or knee
B = {n: i for i, n in enumerate(BONES)}; NB = len(BONES)
nz = lambda v: v / (np.linalg.norm(v) + 1e-12)


class Skel:
    """Rest joints from proportions (metres). +x = character's left, +z = forward."""
    def __init__(s, h=1.62, head=.25, shw=.155, hipw=.085, arm=.50, leg=None, neck=.062, build=1.):
        s.h, s.H, s.build = h, head, build; J = {}; chin = h - head; s.chin = np.array([0, chin, .0])
        leg = leg or h * .485; J['hips'] = np.array([0, leg + .055, -.005]); nb_ = chin - neck + .02
        J['neck'] = np.array([0, nb_, -.028]); J['head'] = np.array([0, chin + head * .20, -.012]); d = J['neck'] - J['hips']
        J['spine'] = J['hips'] + d * .24 + [0, 0, .006]; J['chest'] = J['hips'] + d * .52 + [0, 0, .002]
        s.arm, s.shw = arm, shw; a = np.radians(48); D = np.array([np.cos(a), -np.sin(a), 0]); s.ua, s.fa = arm * .52, arm * .48; s.handL = head * .64
        for S, sg in (('L', 1), ('R', -1)):
            m = np.array([sg, 1, 1.]); J['clav' + S] = J['neck'] + np.array([.022 * sg, -.032, .012]); J['uarm' + S] = np.array([shw * sg, nb_ - .058, -.022])
            J['farm' + S] = J['uarm' + S] + D * m * s.ua; J['hand' + S] = J['farm' + S] + D * m * s.fa; hl = s.handL; pn = nz(np.array([-np.sin(a), -np.cos(a), 0])) * m
            f = D * m; z = np.array([0, 0, 1.]); w = J['hand' + S]
            off = {'ix': (.50, .165), 'md': (.52, .055), 'rg': (.50, -.055), 'pk': (.46, -.155)}
            for k, (l, q) in off.items(): J[k + '1' + S] = w + f * hl * l + z * hl * q; J[k + '2' + S] = J[k + '1' + S] + f * hl * .22
            J['th1' + S] = w + f * hl * .16 + z * hl * .17 + pn * hl * .05; J['th2' + S] = J['th1' + S] + nz(f * .72 + z * .62 + pn * .2) * hl * .22
            J['thigh' + S] = np.array([hipw * sg, leg, 0]); J['shin' + S] = np.array([hipw * sg * .92, leg * .53, .006]); J['foot' + S] = np.array([hipw * sg * .88, .075, -.012]); J['toe' + S] = np.array([hipw * sg * .92, .02, .10])
        for S in 'LR': J['elb' + S] = J['farm' + S]; J['kne' + S] = J['shin' + S]
        s.J = J; s.rest = np.array([J[n] for n in BONES]); s.D = D; s.leg = leg; s.tl = leg * .47; s.sl = np.linalg.norm(J['shinL'] - J['footL']); s.tl = np.linalg.norm(J['thighL'] - J['shinL'])
        s.pn = np.array([-np.sin(a), -np.cos(a), 0])


# ---- pose vector --------------------------------------------------------------------------------
SL = {}; _n = 0
def _sl(k, n):
    global _n; SL[k] = slice(_n, _n + n); _n += n
for k, n in (('pos', 3), ('hips', 3), ('spine', 3), ('chest', 3), ('neck', 3), ('head', 3), ('clavL', 2), ('clavR', 2)): _sl(k, n)
for S in 'LR': _sl('arm' + S, 3); _sl('pole' + S, 3); _sl('fdir' + S, 3); _sl('palm' + S, 3); _sl('curl' + S, 6)
for S in 'LR': _sl('foot' + S, 3); _sl('frot' + S, 3); _sl('knee' + S, 1); _sl('toe' + S, 1)
NP = _n


class Pose:
    """a: vector. arm targets are in chest space (metres, relative to shoulder centre, x mirrored for R)."""
    __slots__ = ('a',)
    def __init__(s, a=None): s.a = np.zeros(NP) if a is None else a
    def __getitem__(s, k): return s.a[SL[k]]
    def __setitem__(s, k, v): s.a[SL[k]] = v
    def copy(s): return Pose(s.a.copy())


def Ry(a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def eul(p, y, r): return rot_xyz(p, y, r)          # pitch(+ = nod down/forward), yaw(+ = to char's left), roll(+ = tilt to right shoulder)
def frame(x, h): x = nz(x); h = nz(h - x * (h @ x)); return np.stack([x, h, np.cross(x, h)], 1)


def ik(S, T, l1, l2, pole):
    d = T - S; L = np.linalg.norm(d); Lm = (l1 + l2) * .999
    if L > Lm: d = d / L * Lm; L = Lm; T = S + d
    L = max(L, abs(l1 - l2) + .01); x = d / (np.linalg.norm(d) + 1e-9); a = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = np.sqrt(max(l1 * l1 - a * a, 1e-8)); p = pole - x * (pole @ x); return S + x * a + nz(p) * h, S + x * L


def solve(sk, P, scale=1.):
    """-> G (NB,3,4): rest-space -> world skin matrices."""
    J = sk.J; R = np.zeros((NB, 3, 3)); T = np.zeros((NB, 3)); G = np.zeros((NB, 3, 4))
    def put(n, r, p): i = B[n]; R[i] = r; T[i] = p
    def child(par, n): i = B[par]; return R[i] @ (J[n] - J[par]) + T[i]
    rh = eul(*P['hips']); put('hips', rh, P['pos'] + 0.); rs = rh @ eul(*P['spine']); put('spine', rs, child('hips', 'spine')); rc = rs @ eul(*P['chest']); put('chest', rc, child('spine', 'chest'))
    rn = rc @ eul(*P['neck']); put('neck', rn, child('chest', 'neck')); rhd = rn @ eul(*P['head']); put('head', rhd, child('neck', 'head'))
    ctr = (J['uarmL'] + J['uarmR']) / 2
    for S, sg in (('L', 1.), ('R', -1.)):
        m = np.array([sg, 1, 1]); up, fw = P['clav' + S]; rcl = rc @ rot_xyz(0, -fw * sg, up * sg); put('clav' + S, rcl, child('chest', 'clav' + S)); sh = child('clav' + S, 'uarm' + S)
        org = R[B['chest']] @ (ctr - J['chest']) + T[B['chest']]; tgt = org + rc @ (P['arm' + S] * m); pole = rc @ (P['pole' + S] * m); E, Wp = ik(sh, tgt, sk.ua, sk.fa, pole)
        D0 = sk.D * m; h0 = sk.pn * m; u, f = nz(E - sh), nz(Wp - E); h = np.cross(u, f) * 1.; ref = np.cross(-pole, nz(Wp - sh))
        hs = np.linalg.norm(h); h = nz(h) if hs > .06 else nz(nz(ref) if hs < .01 else h / hs * hs / .06 + nz(ref) * (1 - hs / .06)); h = h * sg   # h0 mirrored: D x z flips for R
        F0 = frame(D0, h0); Ru = frame(u, h) @ F0.T; put('uarm' + S, Ru, sh)
        fd = rc @ (P['fdir' + S] * m); pn = rc @ (P['palm' + S] * m); w = min(1., np.linalg.norm(P['fdir' + S]))
        Rf0 = frame(f, h) @ F0.T; nf = np.linalg.norm(fd); fx = nz(f * (1 - w) + (fd / nf if nf > 1e-6 else 0) * w) if nf > 1e-6 else f; cw = fx @ f; pw = fx - f * cw; lw = np.linalg.norm(pw); fx = nz(f * .67 + pw / lw * .742) if cw < .67 and lw > 1e-6 else fx; ph = h * (1 - w) + pn * w; Rh = frame(fx, ph if np.linalg.norm(ph) > .05 else h) @ F0.T
        # forearm takes part of the hand roll
        pp = Rh @ h0; pp = pp - f * (pp @ f); mid = nz(nz(pp) * .5 + h * .5) if np.linalg.norm(pp) > .1 and nz(pp) @ h > -.9 else h
        put('farm' + S, frame(f, mid) @ F0.T, E); put('hand' + S, Rh, Wp); cu = P['curl' + S]; z0 = np.array([0, 0, 1.])
        for i, k in enumerate(FING):
            c = cu[i]
            if k == 'th':
                ax = nz(np.cross(D0 * .75 + z0 * .6, h0)); r1 = _axis(ax, -sg * c * .55) ; r2 = r1 @ _axis(ax, -sg * c * .8)
            else:
                ax = np.cross(D0, h0); sp = (1.5 - (i - 1)) * cu[5] * .12; rs_ = _axis(h0, sp * -sg); r1 = rs_ @ _axis(ax, c * 1.25); r2 = r1 @ _axis(ax, c * 1.55)
            put(k + '1' + S, Rh @ r1, child('hand' + S, k + '1' + S)); put(k + '2' + S, Rh @ r2, child(k + '1' + S, k + '2' + S))
    for S, sg in (('L', 1.), ('R', -1.)):
        hp = child('hips', 'thigh' + S); fr = P['frot' + S]; Rf = eul(*fr); A = P['foot' + S] + Rf @ (J['foot' + S] * [0, 1, 0]) - Rf @ np.array([0, 0, 0]); yaw = P['hips'][1] * .5 + fr[1] * .5 + P['knee' + S][0] * sg
        K, An = ik(hp, A, sk.tl, sk.sl, Ry(yaw) @ np.array([0, .12, 1.])); hx = Ry(yaw) @ np.array([1., 0, 0]); F0t = frame(J['shin' + S] - J['thigh' + S], np.array([1., 0, 0])); F0s = frame(J['foot' + S] - J['shin' + S], np.array([1., 0, 0]))
        put('thigh' + S, frame(K - hp, hx) @ F0t.T, hp); put('shin' + S, frame(An - K, hx) @ F0s.T, K); put('foot' + S, Rf, An); put('toe' + S, Rf @ eul(-P['toe' + S][0], 0, 0), child('foot' + S, 'toe' + S))
    for S in 'LR':
        for j, a_, b_ in (('elb', 'uarm', 'farm'), ('kne', 'thigh', 'shin')):
            Ra, Rb = R[B[a_ + S]], R[B[b_ + S]]; Q = Ra + Rb; x = nz(Q[:, 0]); y = nz(Q[:, 1] - x * (Q[:, 1] @ x)); put(j + S, np.stack([x, y, np.cross(x, y)], 1), T[B[b_ + S]])
    for n, i in B.items(): G[i, :, :3] = R[i]; G[i, :, 3] = T[i] - R[i] @ J[n]
    return G


def halfjoints(m, sk, g=1.):
    """re-weight limbs: wide three-segment bend instead of a two-bone collapse"""
    b, w, v = m['b'].copy(), m['w'].copy(), m['v'].astype(float); J = sk.J; ss = lambda x: (lambda u: u * u * (3 - 2 * u))(np.clip(x, 0, 1))
    for S in 'LR':
        for j, a_, b_, c_, hw in (('elb', 'uarm', 'farm', 'hand', .056 * g ** .5), ('kne', 'thigh', 'shin', 'foot', .075)):
            ia, ib = B[a_ + S], B[b_ + S]; wa, wb = ((b == q) * w for q in (ia, ib)); tot = wa.sum(1) + wb.sum(1); k = tot > .97; E = J[b_ + S]; d = nz(nz(J[c_ + S] - E) + nz(E - J[a_ + S])); x = (v @ d - E @ d) / hw; k &= np.abs(x) < 3.4
            md = 1 - ss(np.abs(x)); nb_ = np.stack([np.full(len(v), ia), np.full(len(v), ib), np.full(len(v), B[j + S]), np.zeros(len(v), int)], 1); nw = np.stack([(1 - md) * (x < 0), (1 - md) * (x >= 0), md, 0 * md], 1); b[k] = nb_[k]; w[k] = nw[k]
    m['b'], m['w'] = b.astype(m['b'].dtype), w.astype(m['w'].dtype); return m


def _axis(a, th):
    a = nz(a); c, s = np.cos(th), np.sin(th); x, y, z = a; K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]); return np.eye(3) * c + s * K + (1 - c) * np.outer(a, a)


@nb.njit(parallel=True, fastmath=True, cache=True)
def skin(v, n, b, w, G, c0, c1, ct, cb, disp, K, ov, on):
    for i in nb.prange(v.shape[0]):
        m = np.zeros((3, 4), np.float32)
        for j in range(4):
            wj = w[i, j]
            if wj > 1e-4:
                g = G[b[i, j]]
                for r in range(3):
                    for c in range(4): m[r, c] += g[r, c] * wj
        for r in range(3):
            ov[i, r] = m[r, 0] * v[i, 0] + m[r, 1] * v[i, 1] + m[r, 2] * v[i, 2] + m[r, 3]
            on[i, r] = m[r, 0] * n[i, 0] + m[r, 1] * n[i, 1] + m[r, 2] * n[i, 2]
        if c0[i] >= 0:
            x = ct[i] * (K - 1); k = min(int(x), K - 2); f = x - k; q = cb[i]
            for r in range(3):
                ov[i, r] += (disp[c0[i], k, r] * (1 - f) + disp[c0[i], k + 1, r] * f) * (1 - q)
                if c1[i] >= 0: ov[i, r] += (disp[c1[i], k, r] * (1 - f) + disp[c1[i], k + 1, r] * f) * q


@nb.njit(fastmath=True, cache=True)
def _sim(X, V, T, LN, st, dm, gv, wd, dt, cap, free, sub, hc, rd, hm, rl):
    nc, K = X.shape[0], X.shape[1]; h = dt / sub
    for q in range(sub):
        for c in range(nc):
            X[c, 0] = T[c, 0]
            for k in range(1, K):
                u = k / (K - 1.); s = st[c] * (1 - .66 * u) ** 1.5 + 9.
                for r in range(3):
                    V[c, k, r] = V[c, k, r] * (1 - dm[c] * h) + (gv[c, r] + wd[c, k, r] * u + (T[c, k, r] - X[c, k, r]) * s) * h
                    X[c, k, r] += V[c, k, r] * h
            for it in range(2):
                for k in range(1, K):
                    d0, d1, d2 = X[c, k, 0] - X[c, k - 1, 0], X[c, k, 1] - X[c, k - 1, 1], X[c, k, 2] - X[c, k - 1, 2]; l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-9; f = (LN[c, k] / l - 1)
                    X[c, k, 0] += d0 * f; X[c, k, 1] += d1 * f; X[c, k, 2] += d2 * f; V[c, k, 0] += d0 * f / h * .5; V[c, k, 1] += d1 * f / h * .5; V[c, k, 2] += d2 * f / h * .5
                if hm[c] > 0:
                    for k in range(1, K):
                        if rd[c, k] < .30:
                            ex, ey, ez = X[c, k, 0] - hc[c, 0], X[c, k, 1] - hc[c, 1], X[c, k, 2] - hc[c, 2]; l = np.sqrt(ex * ex + ey * ey + ez * ez) + 1e-9; m = rd[c, k] * .985
                            if l < m: f = (m - l) / l; X[c, k, 0] += ex * f; X[c, k, 1] += ey * f; X[c, k, 2] += ez * f; V[c, k, 0] *= .7; V[c, k, 1] *= .7; V[c, k, 2] *= .7
                if free[c] > 0:
                    for j in range(cap.shape[0]):
                        if (int(cap[j, 7]) & int(free[c])) == 0: continue
                        for k in range(1, K):
                            a = cap[j]; bx, by, bz = a[3] - a[0], a[4] - a[1], a[5] - a[2]; px, py, pz = X[c, k, 0] - a[0], X[c, k, 1] - a[1], X[c, k, 2] - a[2]
                            t = (px * bx + py * by + pz * bz) / (bx * bx + by * by + bz * bz + 1e-9); t = min(1., max(0., t)); ex, ey, ez = px - bx * t, py - by * t, pz - bz * t; l = np.sqrt(ex * ex + ey * ey + ez * ez) + 1e-9; rr = min(a[6], rl[c, k, j]) if j < rl.shape[2] else a[6]
                            if l < rr:
                                f = (rr - l) / l; X[c, k, 0] += ex * f; X[c, k, 1] += ey * f; X[c, k, 2] += ez * f; V[c, k, 0] *= .8; V[c, k, 1] *= .8; V[c, k, 2] *= .8


class Chains:
    K = 6
    def __init__(s): s.pts, s.bone, s.par = [], [], []
    def add(s, pts, bone, stiff=60., damp=5., grav=.25, col=0.):
        """pts: rest polyline (n,3); resampled to K nodes"""
        p = np.asarray(pts, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; q = np.linspace(0, d[-1], s.K)
        s.pts.append(np.stack([np.interp(q, d, p[:, i]) for i in range(3)], 1)); s.bone.append(B[bone]); s.par.append((stiff, damp, grav, col)); return len(s.pts) - 1
    def build(s):
        n = max(1, len(s.pts)); s.P = np.array(s.pts) if s.pts else np.zeros((1, s.K, 3)); s.bn = np.array(s.bone if s.bone else [0]); q = np.array(s.par if s.par else [(1, 1, 0, 0)], float); s.st, s.dm, s.gr, s.cl = q.T
        s.hm = (s.bn == B['head']).astype(float); s.hc0 = getattr(s, 'headc', np.zeros(3)); s.d0 = np.linalg.norm(s.P - s.hc0, axis=2); s.LN = np.zeros((n, s.K)); s.LN[:, 1:] = np.linalg.norm(np.diff(s.P, axis=1), axis=2); s.X = None; s.rl = np.zeros((n, s.K, 0))
    def limits(s, caps):
        """rest clearance of every node to every body capsule"""
        a, b = caps[:, :3], caps[:, 3:6]; d = b - a; q = s.P[:, :, None] - a; t = np.clip((q * d).sum(-1) / ((d * d).sum(-1) + 1e-9), 0, 1); s.rl = np.linalg.norm(q - d * t[..., None], axis=-1) * .985
    def step(s, G, dt, wind=(0, 0, 0), t=0., caps=None, warp=False):
        if not hasattr(s, 'inr'): s.inr = (np.where(s.hm > 0, np.clip(s.LN.sum(1) * 1.3, .10, .42), .42))[:, None, None]      # short locks must not fly up on a quick turn
        g = G[s.bn]; T = np.einsum('cij,ckj->cki', g[:, :, :3], s.P) + g[:, None, :, 3]
        if s.X is None or warp or np.abs(T[:, 0] - s.X[:, 0]).max() > .6: s.X = T.copy(); s.V = np.zeros_like(T); s.Tp = T.copy(); s.VT = np.zeros_like(T)
        VT = (T - s.Tp) / dt; s.X += T - s.Tp; s.V -= s.inr * np.clip(VT - s.VT, -.7, .7); s.Tp = T.copy(); s.VT = VT   # simulate in the moving frame: acceleration becomes inertia, steady motion does not drag
        ph = np.arange(len(T)) * 1.7; gust = .55 + .45 * np.sin(t * 1.3 + ph * .13) * np.sin(t * .53 + 1.) ; w = np.asarray(wind, float) * 14
        wd = (w[None, None] * gust[:, None, None] * (1 + .5 * np.sin(t * 5.1 + ph[:, None] + np.arange(s.K) * .9))[..., None]) - VT * .22 + (np.linalg.norm(w) * .22 * np.sin(t * 3.7 + ph * 2.3))[:, None, None] * np.array([0, .2, 1.])
        gv = s.gr[:, None] * (np.array([0, -9.8, 0]) - g[:, :, :3] @ np.array([0, -9.8, 0])); hc = np.einsum('cij,j->ci', g[:, :, :3], s.hc0) + g[:, :, 3]; cp = np.zeros((0, 8)) if caps is None else np.asarray(caps, float); _sim(s.X, s.V, T, s.LN, s.st, s.dm, gv, wd, dt, cp, s.cl, 4, hc, s.d0, s.hm, s.rl)
        s.disp = (s.X - T).astype('f4'); return s.disp
