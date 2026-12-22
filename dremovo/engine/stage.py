"""Staging: pose library, props in hands, cameras, shot runner."""
import numpy as np, time as _t
from .rig import *
from .actor import Actor, stand, DEV
from .anim import *
from . import fx, gl, tex, tex_env
V3 = lambda *a: np.array(a, float)

# ------------------------------------------------------------------ pose modifiers: f(M, P)
def body(spine=0., chest=0., yaw=0., roll=0., hip=0., x=0., neck=0., head=0., hr=0., clav=0., dy=0., hy=0.):
    """lean / twist / weight shift"""
    def f(M, P):
        P['spine'] = P['spine'] + V3(spine, yaw * .4, roll * .4); P['chest'] = P['chest'] + V3(chest, yaw * .6, roll * .6); P['hips'] = P['hips'] + V3(0, 0, hip); P['pos'] = P['pos'] + V3(x, dy, 0); P['neck'] = P['neck'] + V3(neck, 0, hr * .4); P['head'] = P['head'] + V3(head, hy, hr * .6); P['clavL'] = P['clavL'] + V3(clav, 0)[:2]; P['clavR'] = P['clavR'] + V3(clav, 0)[:2]
    return f


def arm(S, a, pole=None, f=None, palm=None, curl=None):
    """a: wrist in chest space (x outward), metres scaled by arm length .50"""
    def g(M, P):
        k = M.sk.arm / .50
        for s in S:
            P['arm' + s] = V3(*a) * k
            if pole: P['pole' + s] = pole
            if f: P['fdir' + s] = f
            if palm: P['palm' + s] = palm
            if curl: P['curl' + s] = curl
    return g


def feet(w=0., st=0., turn=0.):
    """stance: wider, one foot forward"""
    def g(M, P):
        for s, k in (('L', 1), ('R', -1)): P['foot' + s] = P['foot' + s] + V3(k * w, 0, st * k); P['frot' + s] = P['frot' + s] + V3(0, k * turn, 0)
        P['pos'] = P['pos'] - V3(0, min(.05, (w * w + st * st) * .55), 0)
    return g


def atw(at, S, pt, f=None, palm=None, pole=(.9, -.7, -.35), curl=None, tip=0.):
    """reach a world point; f/palm in world space. tip: distance from wrist to the contact point along the fingers"""
    y = at[2]; R = Ry(y).T; p0 = V3(at[0], 0, at[1])
    def g(M, P):
        sg = 1. if S == 'L' else -1.; m = V3(sg, 1, 1); q = R @ (V3(*pt) - p0); sh = V3(sg * M.sk.shw, M.J['uarmL'][1] - (M.J['hips'][1] - P['pos'][1]), 0); fd = q - sh if f is None else R @ V3(*f); fd = fd / np.linalg.norm(fd); pl = V3(0, -1, 0) if palm is None else R @ V3(*palm); reach(M, P, S, (q - fd * tip * M.sk.handL) * m, fd * m, pl * m, pole, curl)
    return g


HL = .46
def cupw(at, S, c, up=(0, 1, 0), f=None, curl=None, pole=(.95, -.75, -.3)):
    """hold a cup whose centre is at world point c"""
    def g(M, P):
        sg = 1. if S == 'L' else -1.; y = at[2]; F = Ry(y) @ (V3(-.62 * sg, 0, .78) if f is None else V3(f[0] * sg, f[1], f[2])); u = nz(V3(*up)); F = nz(F - u * (F @ u)); p = np.cross(F, u) * sg; hl = M.sk.handL; w = V3(*c) - V3(0, .020, 0) - F * hl * HL - p * .060; atw(at, S, w, F, p, pole, curl or (.50, .52, .56, .60, .64, 0.))(M, P)
    return g


def under_(at, S, c):
    """palm supporting the cup from below"""
    y = at[2]; sg = 1. if S == 'L' else -1.; f = Ry(y) @ V3(-.75 * sg, .12, .62); return atw(at, S, V3(*c) - V3(0, .066, 0) - nz(f) * .062, f, (0, 1., 0), (.9, -.8, -.3), (.30, .22, .24, .28, .34, .15))


def held(ac, S):
    """transform of a cup in the hand (cup origin = base centre)"""
    w, f, p, u = grip(ac, S); sg = 1 if S == 'L' else -1; u = nz(u); x = nz(p * .8 - f * .55); x = nz(x - u * (x @ u)); return np.stack([x, u, np.cross(x, u)], 1), w + f * ac.sk.handL * HL + p * .060 - u * .026


def mixT(A, B_, q):
    """blend two rigid transforms"""
    from scipy.spatial.transform import Rotation as Ro, Slerp
    if q <= 0: return A
    if q >= 1: return B_
    return Slerp([0, 1], Ro.from_matrix([A[0], B_[0]]))(q).as_matrix(), np.asarray(A[1]) * (1 - q) + np.asarray(B_[1]) * q


# ------------------------------------------------------------------ signature idles
def idle(n, v=0):
    A = lambda *a, **k: arm(*a, **k)
    if n == 'rita': return [body(roll=-.03, hip=.03, x=.012, hr=.05), A('LR', (.235, -.40, .10), (.8, -.2, -.9), (-.05, -.9, .35), (-.9, -.1, -.3), (.2, .25, .3, .35, .4, .4))] if v == 0 else [body(roll=.03, hip=-.03, x=-.012, chest=-.03), A('LR', (.195, -.245, -.02), (1., -.2, -.7), (-.62, -.70, .30), (-.65, .1, -.7), (.5, .7, .75, .8, .85, 0))]
    if n == 'tisha': return [body(spine=.07, chest=.11, neck=.09, head=-.14, clav=.10), A('LR', (.078, -.13, .235), (.8, -1., -.1), (-.28, .92, .02), (-.75, -.1, -.65), (.5, .8, .85, .9, .95, 0))]
    if n == 'gleb': return [feet(.045, .03, .10), body(chest=-.05, head=.05), A('LR', (.235, -.475, .06), (1., .1, -.7), (-.02, -1., .15), (-.9, 0, -.4), (.9, 1.1, 1.1, 1.1, 1.1, 0))] if v == 0 else [feet(.045, .03, .10), body(chest=-.03), A('L', (.17, -.31, .05), (1., .0, -.35), (-.75, -.55, .35), (-.65, .2, -.6), (.6, .8, .9, 1., 1., 0)), A('R', (.235, -.475, .06), (1., .1, -.7), (-.02, -1., .15), (-.9, 0, -.4), (.9, 1.1, 1.1, 1.1, 1.1, 0))]
    if n == 'lilya': return [body(head=.06, neck=.03, hr=.05), A('L', (.062, -.40, .165), (1., -.2, -.5), (-.75, -.65, .10), (-.1, -.1, -1.), (.25, .3, .35, .4, .45, 0)), A('R', (.062, -.372, .215), (1., -.2, -.5), (-.75, -.65, .10), (-.1, -.1, -1.), (.25, .3, .35, .4, .45, 0))]
    if n == 'edgar': return [body(chest=-.05, head=-.05, roll=.02, hip=-.02), A('L', (.055, -.27, .175), (1., -.5, -.5), (-.97, .05, .12), (-.1, .1, -1.), (.3, .4, .45, .5, .55, 0)), A('R', (.24, -.48, .02), (.8, -.1, -1.), (-.05, -1., .1), (-1., 0, -.1), (.25, .3, .4, .5, .6, 0))]
    if n == 'asya': return [body(head=-.03, hr=.06), A('LR', (.088, -.150, .150), (1., -.8, -.5), (-.22, .96, .02), (-.25, 0, -.97), (.55, .85, .9, .95, 1., 0))]
    if n == 'vera': return [body(hip=.025, x=.010, hr=.06), A('L', (.055, -.32, .175), (1., -.4, -.5), (-.95, -.12, .10), (-.05, .1, -1.), (.3, .35, .4, .4, .45, 0)), A('R', (.055, -.29, .222), (1., -.4, -.5), (-.95, -.12, .10), (-.05, .1, -1.), (.3, .35, .4, .4, .45, 0))]
    return [body(head=.03), A('R', (.10, -.25, .23), (.9, -1., -.2), (-.35, .1, .9), (-.2, 1., .1), (.3, .35, .4, .5, .6, .2)), A('L', (.24, -.48, .02), (.8, -.1, -1.), (-.05, -1., .1), (-1., 0, -.1))]


MOOD = dict(rita=dict(mc=.7, mw=.5, blush=.45), tisha=dict(oL=1.08, oR=1.08, pup=.7, mc=-.5, byL=.5, byR=.5, mw=.2), gleb=dict(baL=.45, baR=.45, mc=-.45), lilya=dict(oL=.78, oR=.78, mc=-.25, baL=-.3, baR=-.3), edgar=dict(oL=.72, oR=.80, mc=-.4, msk=.5, byR=.3), asya=dict(oL=1.1, oR=1.1, mc=.3, byL=.5, byR=.5), vera=dict(oL=.86, oR=.86, mc=.55, mw=.3, blush=.35), savely=dict(oL=.9, oR=.9, mc=.4, msk=.6))
def mood(n, **k): return {**MOOD[n], **k}


# ------------------------------------------------------------------ cameras
def cam(*K, fov=36., focus=None, blur=0., roll=0., hand=.004, seed=0, e=sm, **k):
    """K: (t, eye, tgt[, fov]) keys; gentle hand-held noise"""
    def f(t):
        E = kf(t, *[(q[0], q[1]) for q in K], e=e); T = kf(t, *[(q[0], q[2]) for q in K], e=e); F = kf(t, *[(q[0], q[3] if len(q) > 3 else fov) for q in K], e=e) if any(len(q) > 3 for q in K) else fov; n = lambda w, p: np.sin(t * w + p + seed) + .5 * np.sin(t * w * 2.3 + p * 1.7 + seed * 2.1); a = hand; E = np.asarray(E, float) + a * V3(n(1.1, 0), n(1.4, 2), n(.9, 4)); T = np.asarray(T, float) + a * 1.4 * V3(n(1.2, 1), n(1.6, 3), 0)
        r = roll(t) if callable(roll) else roll; fo = focus(t) if callable(focus) else focus; fo = np.linalg.norm(T - E) if fo is None else (np.linalg.norm(np.asarray(fo, float) - E) if np.ndim(fo) else fo); return dict(eye=E, tgt=T, fov=F, roll=r, focus=fo, blur=blur, shc=k.get('shc', T), **{a_: b for a_, b in k.items() if a_ != 'shc'})
    return f


class Shot:
    def __init__(s, id, t0, t1, where, acts, cam, look, env=None, spr=None, post=None, pre=.6, tick=None, wind=None, render=None, sign=None, lamp=None): s.__dict__.update(locals()); s.f0, s.f1 = int(round(t0 * 24)), int(round(t1 * 24))


class World:
    def __init__(s, w=1920, h=1080, sets=('village', 'house'), names=None, fres=None, **k):
        from sets import village, house; from characters.cast import load, ORDER
        s.R = R = gl.Renderer(w, h, **k); R.noise = R.tex2d(tex.noise()); s.w, s.h = w, h; import os; c = '/home/user/work/cache/envtex.npy'; E = tex_env.build(); R.envT = R.texarr(E); R.skies = [R.tex2d(tex_env.sky(q)) for q in ('day', 'sunset', 'night')]; s.C = load(names or ORDER); L = [np.full((1640, 1024, 4), 255, np.uint8)] * 40
        for m in s.C.values():
            for i, a in enumerate(m.tex): L[m.L0 + i] = a
        R.charT = R.texarr(L); s.A = {n: Actor(R, m, fres or (1024 if h > 700 else 512), reflect=n != 'lilya') for n, m in s.C.items()}; s.V = village.build(R) if 'village' in sets else None; s.H = house.build(R) if 'house' in sets else None; s.leaves = fx.Leaves(110, 1); s.sg = -1.; s.P = {}
        from . import meshlib as ml; from sets import kit
        s.P = props(R)
    def sign(s, p):
        if abs(p - s.sg) > 1e-4: s.sg = p; a = np.ascontiguousarray(tex_env.sign(p)); s.R.envT.write(a.tobytes(), viewport=(0, 0, tex_env.ID['sign'], a.shape[1], a.shape[0], 1)); s.R.envT.build_mipmaps(); s.R.envT.filter = (gl.moderngl.LINEAR_MIPMAP_LINEAR, gl.moderngl.LINEAR)
    def run(s, sh, frames=None, probe=None, draw=True):
        """yield (frame, image) for the requested frames; physics always starts from the beginning of the shot"""
        from sets import village, house
        F = sorted(frames if frames is not None else range(sh.f0, sh.f1)); last = F[-1]; F = set(F); pre = int(round(sh.pre * 24)); f = np.arange(sh.f0 - pre, last + 1); T0 = f[0] / 24.; bk = {}
        def res(tg, t):
            if isinstance(tg, str): return sh.cam(max(t, sh.t0))['eye'] if tg == 'cam' else (sh.acts[tg].eyept(t) if tg in sh.acts else None)
            return tg(t) if callable(tg) else tg
        for n, a in sh.acts.items(): bk[n] = a.bake(T0, (last + 1) / 24. + 1e-6, res); ac = s.A[n]; ac.sit((a.at[0], a.at[1], .452, .182) if a.base == 'sit' else None); ac.cd.visible = True; ac.cd.dim = 1.; ac.table = (house.HT, house.RT) if a.base == 'sit' else None; ac.ground = a.base != 'sit'; ac.press = (house.HT, house.RT) if n in getattr(sh, 'press', []) else None; ac.headless = n in getattr(sh, 'hide_head', [])
        s.sign(sh.sign(sh.t0) if callable(sh.sign) else (1. if sh.sign is None else sh.sign)) if s.V and sh.where != 'house' else None; W = sh.wind or ((.05, 0, .02) if sh.where != 'house' else (0, 0, 0)); s.br = []
        for i, k in enumerate(f):
            t = k / 24.; dr = k in F
            for n, a in sh.acts.items():
                P, E = bk[n][i]; s.A[n].update(P, E, t, wind=W, warp=i == 0, draw=dr or (probe is not None and (k - sh.f0) % 4 == 0 and k >= sh.f0))
            if sh.tick: sh.tick(s, t, i == 0)
            if probe is not None: probe(s, sh, k)
            if not dr or not draw: continue
            if callable(sh.sign): s.sign(sh.sign(t))
            cd = [s.A[n].cd for n in sh.acts]
            if sh.render: img = sh.render(s, sh, t, cd)
            else:
                c = sh.cam(t); L = sh.look(t); env = (s.V['env'] if sh.where != 'house' else []) + (sh.env(s, t) if sh.env else []); sp = [q for q in (sh.spr(s, t, c) if sh.spr else []) if q is not None]; img = s.R.frame(c, L, env, cd, sp, t=t)
            if sh.post: img = sh.post(s, img.copy(), t)
            yield k, img


def props(R):
    from sets.kit import B, quad, UVQ, ID, tube, join, lathe, xform, sphere, rgb, rot2
    from sets.house import Dyn
    let = lambda: Dyn(R, join([quad([[(-.075, -.105, .0006), (.075, -.105, .0006), (.075, .105, .0006), (-.075, .105, .0006)]], (0, 0, 1.), UVQ, layer=ID['letter'], kind=0), quad([[(-.075, -.105, -.0006), (.075, -.105, -.0006), (.075, .105, -.0006), (-.075, .105, -.0006)]], (0, 0, -1.), UVQ, layer=ID['paper'], kind=0)]))
    w = lathe(np.array([(0, -.006), (.022, -.006), (.026, -.002), (.026, .003), (.023, .005)]), 28, col=(.80, .60, .26), spec=.9); w = join([w, tube(np.stack([.0 + .007 * np.cos(a := np.linspace(0, 6.283, 14)), 0 * a, -.033 + .007 * np.sin(a)], 1), .0016, 6, (.80, .60, .26), spec=.9), quad([[(-.0225, .0052, .0225), (.0225, .0052, .0225), (.0225, .0052, -.0225), (-.0225, .0052, -.0225)]], (0, 1., 0), UVQ, layer=ID['clock'], kind=0)])
    from sets.house import disc
    ww = join([xform(lathe(np.array([(0, -.005), (.026, -.005), (.031, -.001), (.031, .003), (.028, .005), (0, .005)]), 32, col=(.82, .60, .24), spec=.9), np.array([[1, 0, 0], [0, 0, -1], [0, 1., 0]])), disc(np.array([0, 0, .0055]), .0265, ID['clock']), tube(np.stack([.0065 * np.cos(a := np.linspace(0, 6.283, 14)), .037 + .0065 * np.sin(a), 0 * a], 1), .0015, 6, (.82, .60, .24), spec=.9), tube([(0, .043, 0), (0, .125, 0)], .0011, 5, (.85, .65, .3), spec=.9), B((.0, .0075, .0064), (.0022, .015, .0006), 'white', (.12, .09, .08)), B((-.0065, -.0045, .0066), (.0016, .021, .0006), 'white', (.12, .09, .08), rot=rot2(2.2))]); watch2 = Dyn(R, ww)
    a = np.linspace(0, 2 * np.pi, 145); rr = 1 + .13 * np.sin(a * 3 + 1) + .07 * np.sin(a * 5) + .035 * np.sin(a * 8 + 2); from engine.meshlib import fin, orient; v = np.r_[[[0, 0, 0]], np.stack([np.cos(a) * rr, 0 * a, np.sin(a) * rr], 1)]; fc = np.stack([np.zeros(144, int), np.arange(1, 145), np.arange(2, 146)], 1); n = np.tile([0, 1., 0], (len(v), 1)); fc = orient(v, fc, n); spill = Dyn(R, fin(v, fc, n, (.27, .12, .035, 1), v[:, ::2], (ID['white'], 0, .35, 0)))
    vial = Dyn(R, join([lathe(np.array([(0, 0), (.010, .0), (.012, .004), (.012, .034), (.006, .042), (.006, .052), (.0075, .052), (.0075, .056), (.004, .056)]), 18, col=(.16, .28, .16), spec=.9)]))
    stream = Dyn(R, tube([(0, 0, 0), (0, 1, 0)], .0032, 8, (.42, .20, .08), spec=.9))
    return dict(watch2=watch2, stream=stream, letA=let(), letB=let(), watch=Dyn(R, w), dab=Dyn(R, xform(sphere((0, 0, 0), 1, 14, 9, col=(1., .98, .93), spec=.5), s=(.0062, .0040, .0062))), leaf=Dyn(R, quad([[(-.05, 0, .05), (.05, 0, .05), (.05, 0, -.05), (-.05, 0, -.05)]], (0, 1., 0), UVQ, (1., .62, .4), ID['leaf'], 1, 0.)), spill=spill, vial=vial)
