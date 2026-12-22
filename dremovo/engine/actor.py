"""Runtime character: pose -> collision-safe IK -> chains -> skin -> GPU, plus live face texture."""
import numpy as np, moderngl
from .rig import *
from .face import Face
from .gl import Batch, CharDraw

DEV = {'rita': (.128, .142), 'tisha': (.140, .146), 'gleb': (.166, .150), 'lilya': (.122, .140), 'edgar': (.145, .138), 'asya': (.122, .136), 'vera': (.132, .152), 'savely': (.155, .150)}   # torso / hip half-width with clothes


def stand(M, P=None):
    """neutral contrapposto-free stance"""
    sk = M.sk; P = P or Pose(); P['pos'] = sk.J['hips']; P['hips'] = (0, 0, 0); hw = DEV[M.name][1]; A = sk.arm
    for S in 'LR':
        P['arm' + S] = (hw - .0 + .055, -A * .965, .035); P['pole' + S] = (.45, -.1, -1.); P['fdir' + S] = (-.05, -1., .10); P['palm' + S] = (-1., -.05, -.12); P['curl' + S] = (.25, .28, .34, .40, .46, .2)
        sg = 1 if S == 'L' else -1; f = sk.J['foot' + S]; P['foot' + S] = (f[0] * 1.08, 0, f[2]); P['frot' + S] = (0, sg * .16, 0)
    P['clavL'] = P['clavR'] = (0, 0); return P


class Actor:
    def __init__(s, R, M, res=1024, reflect=True):
        s.R, s.M, s.sk = R, M, M.sk; m = M.mesh; s.m = m; s.F = Face(M.fs, res); s.ft = R.ctx.texture((res, res), 4); s.ft.repeat_x = s.ft.repeat_y = False; s.ft.anisotropy = 4
        s.body = Batch(R, m, dynamic=True, outline=True); s.face = Batch(R, M.hm, dynamic=True, outline=True); s.cd = CharDraw([s.body], s.face, s.ft, reflect); s.cd.hairHi = M.hi; s.ov = np.empty_like(m['v']); s.on = np.empty_like(m['n']); h = M.hm; s.fov = np.empty_like(h['v']); s.fon = np.empty_like(h['n']); s.jaw = 0.
        s.G0 = np.tile(np.eye(3, 4), (NB, 1, 1))
        s.G = None; M.ch.X = None; s.props = []; s.arm_scale = 1.; s.hw = DEV[M.name]
        # torso + limb capsules used both by cloth and by arm clearance
        J = M.J; t, hp = s.hw; s.legr = (.074 * M.B.g ** .5, .056 * M.B.g ** .5, .050 * M.B.g ** .5); s.rest_limits()

    def rest_limits(s): s.M.ch.limits(s.caps(s.G0))

    def caps(s, G):
        """world capsules: x0,x1,radius,mask"""
        J = s.sk.J; w = lambda n, p=None: G[B[n], :, :3] @ (J[n] if p is None else p) + G[B[n], :, 3]; t, hp = s.hw; C = []
        for S in 'LR':
            a, k, f = w('thigh' + S), w('shin' + S), w('foot' + S); C += [(*a, *k, s.legr[0], 1), (*k, *f, s.legr[1], 1)]; a, e, h = w('uarm' + S), w('farm' + S), w('hand' + S); d = (h - e) / (np.linalg.norm(h - e) + 1e-9); C += [(*a, *e, .058 * s.M.B.g ** .5 + .006, 4), (*e, *(h + d * .06), .050 * s.M.B.g ** .5 + .006, 4)]
        n = w('neck'); c = w('chest', J['chest'] + (J['neck'] - J['chest']) * .45); sp = w('spine'); hi = w('hips'); rt = min(t * .74, .135)
        side = G[B['chest'], :, 0]
        for q in (-1, 0, 1): C += [(*(c + side * q * t * .52), *(hi + side * q * hp * .30), rt, 2)]
        C += [(*(w('uarmL')), *(w('uarmR')), .070 * s.M.B.g ** .5, 2), (*n, *w('head'), .052, 2)]; return np.array(C)

    def clear(s, P, G):
        """push wrists/elbows/forearms out of the torso ellipse and thighs, then re-solve (few iterations)"""
        J = s.sk.J; ctr = (J['uarmL'] + J['uarmR']) / 2; t, hp = s.hw; moved = 0.; dz = .72
        for it in range(5):
            R = G[B['chest'], :, :3]; inv = lambda p: R.T @ (p - G[B['chest'], :, 3]) - ctr; wp = lambda n: G[B[n], :, :3] @ J[n] + G[B[n], :, 3]; bad = 0.
            for S, sg in (('L', 1.), ('R', -1.)):
                e, h = inv(wp('farm' + S)), inv(wp('hand' + S)); D = G[B['hand' + S], :, :3] @ (s.sk.D * [sg, 1, 1]); tip = inv(wp('hand' + S) + D * s.sk.handL * .55); a = P['arm' + S].copy(); pl = P['pole' + S].copy(); H = -ctr[1] + J['hips'][1]
                for p, w, r in ((e, 'e', .046), (e * .5 + h * .5, 'm', .040), (h, 'h', .036), (tip, 'h', .030)):
                    r = r * s.M.B.g ** .5; k = np.clip(-p[1] / (ctr[1] - J['hips'][1]), 0, 1.25); hw = t * .80 * (1 - k) + hp * min(k, 1) + r; hz = hw * dz
                    if p[1] > -.03 or k > 1.24: continue
                    q = np.sqrt((p[0] / hw) ** 2 + (p[2] / hz) ** 2)
                    if q < 1.:
                        d = 1 - q; n = np.array([p[0] / hw ** 2, 0, p[2] / hz ** 2]); n /= np.linalg.norm(n) + 1e-9; push = d * min(hw, hz) * 1.05; bad = max(bad, push); n[0] *= sg
                        if w == 'e': pl = pl + np.array([n[0], 0, n[2]]) * push * 9
                        elif w == 'm': a += n * push * .6; pl = pl + n * push * 5
                        else: a += n * push
                P['arm' + S] = a; P['pole' + S] = pl
            moved = max(moved, bad)
            if bad < .0015: break
            G = solve(s.sk, P)
        return G

    def update(s, P, E, t, dt=1 / 24, wind=(0, 0, 0), warp=False, clear=True, draw=True, extra=None):
        G = solve(s.sk, P)
        if clear: G = s.clear(P, G)
        s.G = G; C = s.caps(G)
        if extra is not None and len(extra): C = np.r_[C, extra]
        s.C = C; disp = s.M.ch.step(G, dt, wind, t, C, warp)
        if not draw: return
        m = s.m; g = G.astype('f4'); skin(m['v'], m['n'], m['b'], m['w'], g, m['c0'], m['c1'], m['ct'], m['cb'], disp, Chains.K, s.ov, s.on); s.body.set(s.ov, s.on); h = s.M.hm; v = h['v'] + h['jaw'] * np.float32(min(1.2, E.get('mo', 0.)) * .75)
        skin(v, h['n'], h['b'], h['w'], g, h['c0'], h['c1'], h['ct'], h['cb'], disp, Chains.K, s.fov, s.fon); s.face.set(s.fov, s.fon); E = dict(E); E['t'] = t; s.ft.write(s.F.draw(E).tobytes()); s.ft.build_mipmaps(); s.ft.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        hd = G[B['head']]; s.headP = hd[:, :3] @ (s.sk.chin + [0, .50 * s.sk.H, 0]) + hd[:, 3]; s.cd.headP = tuple(s.headP); s.cd.headUp = tuple(hd[:, 1]); s.cd.faceDir = tuple(hd[:, 2])

    def world(s, bone, p): g = s.G[B[bone]]; return g[:, :3] @ np.asarray(p) + g[:, 3]
    def eyes(s): return s.world('head', s.sk.chin + [0, .40 * s.sk.H, .38 * s.sk.H])
