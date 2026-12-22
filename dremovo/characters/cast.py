"""The eight, in ordinary autumn clothes. Each builder returns a Model: skeleton + chains + meshes + fabric layers + face style."""
import numpy as np
from .build import *
from .dolltex import Doll
from .faces import FACES
from engine.rig import halfjoints

WHITE = (1, 1, 1)


class Model:
    def __init__(s, name, idx, h, head, shw, hipw, arm, leg=None, neck=.062, bust=0., build=1., seed=1):
        s.name, s.idx, s.h = name, idx, h; s.fs, hd, hc, s.sig = FACES[name]; s.sk = Skel(h, head, shw, hipw, arm, leg, neck, build); s.J = s.sk.J; s.ch = Chains(); s.ch.headc = HC * s.sk.H + s.sk.chin; s.B = Bod(s.sk, bust, build); s.skin = s.fs['skin']; s.g = build
        s.hm = head_mesh(s.sk.H, s.sk.chin, skin=s.skin, **hd); s.H = Hair(s.sk, s.ch, rgb(hc[0]), rgb(hc[1]), seed=seed); s.H.col = {}; s.parts = []; s.L0 = idx * 5; s.lay = [Doll() for _ in range(4)] + [Doll(own=True)]; s.hi = (1, .93, .85); s.style = dict(bounce=1., stride=1., hunch=0., sway=1., arms=1.); s.solids = []
    def add(s, *m): s.parts += [q for q in m if q is not None]; return m[0] if len(m) == 1 else m
    def hp(s, x, y, z): return s.sk.chin + np.array([x, y, z]) * s.sk.H
    def hands(s, c=None, r=.86, t=0., kind=SKIN, cols=None):
        for S in 'LR': s.add(garment(s.B.hand(S, t, r), s.skin if c is None else c, -1, kind, 0., .0030, 0., .7, .011, .45, cols=cols))
    def shoes(s, c, solec, spec=.3, kind=SHINY, laces=None, accent=None, **k):
        s.boots = []; s.rim = s.J['footL'][1] + .018 + k['shaft'] - .016 if k.get('shaft') else None
        for S in 'LR':
            a, b, full = s.B.shoe(S, **k); s.boots.append(full); f, T = s.J['foot' + S], s.J['toe' + S]
            def cc(v, n_):
                q = np.tile(np.asarray(c, float), (len(v), 1))
                if accent is not None: q[v[:, 2] < f[2] - .022] = accent; q[(v[:, 2] > T[2] + .012) & (v[:, 1] < .034)] = accent
                return q
            m = garment(a, c, -1, kind, spec, .0042, 0., .9, .02, .4, cols=cc); s.add(m, garment(b, solec, -1, CLOTH, 0., .0040, 0., .6, .02, .4))
            if laces is not None:
                P = full.arr()
                for i in range(4):
                    z = T[2] - .018 - .015 * i; X = np.linspace(-.013 - .001 * i, .013 + .001 * i, 7); ys = np.linspace(.20, .01, 380); q = []
                    for x in X: d = dist(P, np.c_[np.full(380, f[0] + x), ys, np.full(380, z)]); q.append([f[0] + x, ys[np.argmax(d < 0)] + .0008, z])
                    t = tube(np.array(q), .0021, 6, laces); t['m'][:] = (-1, CLOTH, 0, 0); t['o'][:] = .3; s.add(stick(t, m))
    def neck(s, r=.036, tops=(), high=None):
        m = neckskin(s.sk, s.skin, r, s.g ** .5); m = under(m, *tops) if tops else m
        if high is not None: m = cut(m, (m['v'][m['f']][:, :, 1] > s.J['neck'][1] + high).all(1))
        s.add(m)
    def pants(s, col, tops=(), t=.012, wide=.0, to=.985, wr=.0006, layer=True, kind=CLOTH, cutoff=None, hide=None, r=(.064, .047, .044, .036)):
        """hide: drop everything above this height (it is inside a closed coat or skirt)"""
        sc = s.B.legs(None, t, r=r, wide=wide, to=to); y = s.J['footL'][1] + (s.J['shinL'][1] - s.J['footL'][1]) * (1 - to) + .004 if cutoff is None else cutoff; sc.box([0, y - .30, 0], (.5, .30, .5), 0, op=SUB, k=.004); m = garment(sc, col, s.L0 + 2 if layer else -1, kind, wr=wr); m = under(m, *tops) if tops else m; bt = getattr(s, 'boots', None) if not getattr(s, 'rim', None) else None; m = under(m, *bt, mg=.0025) if bt else m
        if getattr(s, 'rim', None): m = cut(m, (m['v'][m['f']][:, :, 1] > s.rim).any(1))
        if hide is not None: m = cut(m, (m['v'][m['f']][:, :, 1] < hide).any(1))
        s.add(m); return sc
    def ears(s, y=.385):
        H = s.sk.H
        for sg in (1, -1): e = Sculpt(); c = s.hp(sg * .388, y, -.045); e.ell(c, (.040 * H, .125 * H, .072 * H), 0, k=.004, rot=rot_xyz(.12, sg * .42, sg * -.10)); e.ell(c + np.array([sg * .040, .008, .022]) * H, (.022 * H, .080 * H, .040 * H), 0, op=SUB, k=.006, rot=rot_xyz(.12, sg * .42, 0)); s.add(solid(e, s.skin, 'head', .0028, SKIN, o=.6))
    def buttons(s, sc, src, ys, c, r=.008, x=0., spec=.5):
        for y in ys: z = surfz(sc, x, y); m = blob((x, y, z + r * .15), (r, r, r * .42), 'chest', c, SHINY, spec, .5, nu=16); s.add(stick(m, src, True))
    def line(s, sc, src, pts, r=.0022, c=(.3, .25, .3), flat=1., n=30, kind=CLOTH, spec=0., off=.0005, o=0., sign=1):
        P = np.asarray(pts, float); q = np.linspace(0, len(P) - 1, n); P = np.stack([np.interp(q, np.arange(len(P)), P[:, i]) for i in (0, 1)], 1) if len(P) < 3 else curve(np.c_[P, 0 * P[:, :1]], n)[:, :2]; m = tube(front(sc, P, off, sign), np.array([[r * flat, r]] * n), 8, c, frame_up=(0, 0, 1)); m['m'][:] = (-1, kind, spec, 0); m['o'][:] = o; s.add(stick(m, src))
    def cuffs(s, src, r, c, L=.045, wr=1.0, t=.0, o=.7):
        """ribbed cuffs that hug the wrist"""
        g = s.g ** .7
        for S in 'LR': e, h = s.J['farm' + S], s.J['hand' + S]; d = nz(h - e); b = e + (h - e) * wr; k = np.linspace(0, 1, 7); m = tube(b + np.outer(k, -d * L), (r * g + t) * (1 + .10 * np.sin(k * np.pi)), 22, c, frame_up=(0, 0, 1)); m['m'][:] = (-1, CLOTH, 0, 0); m['o'][:] = o; a = np.arctan2(*(((m['v'] - b) @ np.stack([np.cross(d, [0, 0, 1.]), [0, 0, 1.]]).T).T)); m['c'][:, :3] *= (1 - .10 * (np.sin(a * 11) > .2))[:, None]; bind(m, 'farm' + S); s.add(m)
    def hem(s, sc, src, y, c, h=.028, ribs=46):
        """ribbed hem band following the garment outline"""
        q = np.linspace(0, 2 * np.pi, 65); P = sc.arr(); out = []
        for yy in np.linspace(y - h * .5, y + h * .5, 5):
            row = []
            for a in q: d = np.array([np.sin(a), 0, np.cos(a)]); t = np.linspace(.03, .30, 260); f = dist(P, np.c_[t * d[0], np.full(260, max(yy, y - .001)), t * d[2]]); i = np.argmax(f > 0); row.append(d * (t[i] + .0050 - .014 * abs((yy - y) / h) ** 2.5) + [0, yy, 0])
            out.append(row)
        v = np.array(out).reshape(-1, 3); f = grid_f(65, 5); n = normals(v, f); ref = v * [1, 0, 1]; f = orient(v, f, ref); n = normals(v, f); n = _seam_(n, 65, 5); m = fin(v, f, n, c, m=(-1, CLOTH, 0, 0), o=.8); m['c'][:, :3] *= (1 - .11 * (np.sin(np.tile(q, 5) * ribs) > .1))[:, None]; s.add(stick(m, src))
    def lining(s):
        """dark ring inside every sleeve opening: one does not look into an empty sleeve"""
        s.lin = []
        for S in 'LR':
            e, h = s.J['farm' + S], s.J['hand' + S]; d = nz(h - e); V, C_ = [], []
            for m in s.parts:
                k = int(m['m'][0, 1] + .5)
                if k in (SKIN, HAIR): continue
                q = ((m['b'] == B['farm' + S]) * m['w']).sum(1) > .6; V.append(m['v'][q]); C_.append(m['c'][q, :3])
            v = np.concatenate(V).astype(float); c = np.concatenate(C_); p = (v - e) @ d; end = p.max(); nr = p > end - .010; r = np.linalg.norm((v - e) - p[:, None] * d, axis=1)[nr]; R_ = np.percentile(r, 92) - .0008; x = nz(np.cross(d, [0, 0, 1.])); y = np.cross(d, x); a = np.linspace(0, 2 * np.pi, 33); rr = np.array([R_, R_ * .94, .010]); hh = np.array([end - .0005, end - .0035, end - .012])
            P = np.concatenate([e + d * hh[i] + (x[None] * np.cos(a)[:, None] + y[None] * np.sin(a)[:, None]) * rr[i] for i in range(3)]); f = orient(P, grid_f(33, 3), np.tile(d, (len(P), 1))); L_ = fin(P, f, np.tile(d, (len(P), 1)), (*(np.clip(np.median(c[nr], 0), 0, 1) * .42), .7), m=(-1, CLOTH, 0, 0), o=0.); s.lin.append(bind(L_, 'farm' + S))
    def finish(s):
        s.add(s.H.build()); s.ch.build(); ps = []
        for m in s.parts: nochain(m); ps.append({k: v for k, v in m.items() if k in ('v', 'n', 'f', 'c', 'uv', 'm', 'o', 'b', 'w', 'c0', 'c1', 'ct', 'cb')})
        s.lining(); ps += [{k: v for k, v in nochain(m).items() if k in ps[0]} for m in s.lin]; s.mesh = halfjoints(join(ps), s.sk, s.g); s.tex = [d.arr() for d in s.lay]; del s.lay, s.parts, s.solids; return s


from .build import _seam as _seam_


def top(M, col, t, hem, wr=.98, waist=1.05, puff=0., wrk=.0007, sleeves=True, r=(.032, .028, .023), neckr=.040, spec=0., kind=CLOTH, extra=None, k=.05):
    """one-piece upper garment: torso + sleeves + flat hem + clean neck hole"""
    J = M.J; sc = M.B.torso(t, waist, k=k)
    if sleeves: M.B.arms(sc, t * .82, r=r, wr=wr, puff=puff)
    if extra: extra(sc)
    sc.box([0, hem - .30, 0], (.17 + abs(J['thighL'][0]), .30, .3), 0, op=SUB, k=.006); n = J['neck']; sc.cap(n + [0, .012, .004], n + [0, .12, .004], neckr, neckr * 1.5, op=SUB, k=.010); m = garment(sc, col, M.L0, kind, spec, wr=wrk); M.add(m); return sc, m


def scalp(H, front=50, back=113, side=92, tone=.88, fill=1., nape=124):
    H.cap(front=front, back=back, side=side, off=.010, tone=tone)
    if fill:     # temple and nape under-layers: no gaps between the visible locks
        for sg in (1, -1): H.arc([sg * 46, sg * 53, sg * 55], [30, 66, 112], [.0, .034, .014], .066, grp='fix', thick=.26, tone=.95)
        for i, az in enumerate(np.linspace(100, 260, 9)): H.arc([az, az, az], [58, 90, nape + 5 * (i % 2)], [.0, .020, .004], .108, grp='fix', thick=.22, tone=.90)


def rita():
    M = Model('rita', 0, 1.60, .262, .128, .080, .465, bust=.75, seed=3); J, H = M.J, M.H; Y = rgb('eeb21c'); M.style = dict(bounce=1.5, stride=1.05, hunch=-.03, sway=1.2, arms=1.3); d = M.lay; y0 = J['hips'][1] - .035
    # yellow rain jacket with a hood, white tee, light jeans, red rubber boots
    sc, m = top(M, Y, .017, y0, wr=.97, waist=1.06, puff=.002, spec=.16, kind=SHINY); hd = hood_down(J, 1.); M.add(under(solid(hd, Y * [.98, .95, .90], None, .0055, SHINY, .12), sc)); n = J['neck']
    M.line(sc, m, [(0, n[1] - .022), (0, y0 + .006)], .0045, Y * .86, .5, off=.0); M.line(sc, m, [(0, n[1] - .022), (0, y0 + .006)], .0016, rgb('d8dce0'), 1., kind=SHINY, spec=.8, off=.0022); M.buttons(sc, m, np.linspace(n[1] - .075, y0 + .040, 4), rgb('e8573a'), .0085, .020)
    for q in (0, 1): d[q].creases(J, .84, 2, 2, seed=q)
    for sg in (1, -1): p = [(sg * .052, y0 + .105), (sg * .108, y0 + .088)]; d[0].line(p, .0050, (.66, .52, .40)); d[0].line(np.array(p) - [0, .009], .0018, (.75, .62, .45))
    d[0].stitch([(-.16, y0 + .014), (.16, y0 + .014)], (.80, .58, .18), .0016); d[1].stitch([(-.16, y0 + .014), (.16, y0 + .014)], (.80, .58, .18), .0016); d[1].line([(-.12, n[1] - .125), (.12, n[1] - .125)], .0022, (.75, .6, .4))
    M.shoes(rgb('c93a2a'), rgb('6a2019'), .55, r=.036, sole=.016, shaft=.125, shr=.053); pt = M.pants(rgb('8fb0cc'), (sc,), .006, wide=.0, r=(.064, .043, .036, .024)); [d[q].creases(J, .84, 0, 0, 2, 0, 2) for q in (2, 3)]; M.hands(); M.neck(.031, (sc, hd)); M.ears()
    # two buns, round fringe
    scalp(H, 50)
    for az, p1, w in [(-50, 122, .080), (-35, 106, .090), (-19, 99, .092), (-2, 101, .088), (15, 98, .092), (32, 104, .090), (49, 122, .080)]: H.arc([az * .55, az * .85, az], [22, 60, p1], [.0, .070, .040], w, grp='b%d' % (az > 0), thick=.34)
    for sg in (1, -1): H.arc([sg * 58, sg * 68, sg * 70], [36, 84, 168], [.0, .050, .025], .056, grp='s%d' % sg, stiff=50); H.arc([sg * 62, sg * 78, sg * 82], [36, 84, 146], [.0, .042, .022], .066, grp='s%d' % sg)
    for i, az in enumerate(np.linspace(92, 268, 11)): H.arc([180 + (az - 180) * .8, az, az], [26, 74, 134 + 7 * (i % 2)], [.0, .045, .020], .115, grp='k%d' % (i // 4), thick=.30)
    for sg in (1, -1):
        c = np.array([sg * .315, .985, -.07]); rs = np.random.RandomState(5); b = sphere((0, 0, 0), 1, 26, 18); q = b['v'].copy(); a = np.arctan2(q[:, 2], q[:, 0]); b['v'] = (q * (1 + .035 * np.sin(a * 3 + q[:, 1] * 5.5))[:, None]).astype('f4'); b['n'] = normals(b['v'], b['f']); b['n'][:] = b['n'] * .4 + q * .6; ax = nz(np.array([sg * .55, .80, -.10])); R_ = np.stack([nz(np.cross(ax, [0, 0, 1.])), ax, np.cross(nz(np.cross(ax, [0, 0, 1.])), ax)], 1); m_ = paint(xform(b, R_, M.hp(*c), np.array([.158, .140, .158]) * M.sk.H), H.c0, -1, HAIR); g = np.clip(q[:, 1] * .5 + .5, 0, 1)[:, None]; m_['c'][:, :3] = H.c0 * (1 - g) + H.c1 * g; m_['uv'] = np.stack([a * 1.3 + q[:, 1] * 3 + 40 * sg, q[:, 1] * .3 + .4], 1); H.add(attach(m_, 'head', .8))
        for j in range(3): t_ = np.linspace(0, 5.2, 16); r_ = .168 - .016 * j; hh = -.045 + .055 * j; P = c + (R_ @ np.stack([np.cos(t_ + j * 2.1) * r_, np.full(16, hh) + .02 * np.sin(t_ * 2), np.sin(t_ + j * 2.1) * r_])).T; H.lock(P, .044, thick=.38, up=c, root=.4, prof=(5, .7), n=26, o=.7)
        t_ = rs.uniform(0, 6, 3)
        for j in range(3): o = R_ @ np.array([np.cos(t_[j]) * .6, .9, np.sin(t_[j]) * .6]); H.lock([c + o * .12, c + o * .19, c + o * .215 + [sg * .03, .0, 0]], .020, grp='bun%d' % sg, up=c - o, stiff=160, thick=.4, n=8)
        rg_ = tube((c - ax * .115 + (R_ @ np.stack([np.cos(q_ := np.linspace(0, 6.2832, 26)), 0 * q_, np.sin(q_)]) * .088).T) * M.sk.H + M.sk.chin, .0068, 10, rgb('f7d64a'), cap=False); H.add(attach(rg_, 'head', .6, CLOTH))
    star(M, hs(-36, 62, .105)[0], .050, (1, .92, .42)); return M.finish()


def star(M, p0, r, col):
    q = np.linspace(0, 2 * np.pi, 11)[:10]; rr = np.where(np.arange(10) % 2, .5, 1.) * r; nr = nz(p0 - HC); xa = nz(np.cross([0, 1, 0], nr)); R = np.stack([xa, np.cross(nr, xa), nr], 1); st = np.stack([np.sin(q) * rr, np.cos(q) * rr, np.zeros(10)], 1); vv = np.r_[st @ R.T + p0, [p0 + nr * r * .45]]; f = orient(vv, np.stack([np.arange(10), (np.arange(10) + 1) % 10, np.full(10, 10)], 1), np.tile(nr, (11, 1))); M.H.add(attach(fin(vv * M.sk.H + M.sk.chin, f, normals(vv, f) * .5 + nr * .5, col), 'head', .5, SHINY, .5))


def scarf(M, sc, src, c1, c2, r=.030, tails=True):
    """two soft loops + tails lying on the chest"""
    n = M.J['neck'] + [0, .004, .004]; ms = []
    for k, (dy, rr, a0, tilt) in enumerate([(-.010, .073, .3, .08), (.030, .066, 2.4, -.09)]):
        q = np.linspace(0, 2 * np.pi, 64); P = np.stack([np.sin(q) * rr * 1.04, dy + tilt * .14 * np.cos(q + a0) + .004 * np.sin(q * 4), np.cos(q) * rr], 1) + n; m = tube(P, np.stack([np.full(64, r), np.full(64, r * .86)], 1) * (1 + .06 * np.sin(q * 5 + k))[:, None], 16, c1, cap=False); s_ = (np.repeat(q, 17)[:len(m['v'])] * 9 / np.pi) % 2 < .5; m['c'][s_, :3] = c2; bind(m, 'neck'); m['b'][:, 1] = B['chest']; m['w'][:, 0], m['w'][:, 1] = .40, .60; m['m'][:] = (-1, CLOTH, 0, 0); m['o'][:] = .9; ms.append(m)
    if tails:
        for x, L in ((.040, .37), (-.030, .28)): ys = np.array([n[1] + .006, n[1] - .055, n[1] - .15, n[1] - .15 - (L - .15) * .5, n[1] - L]); zz = np.array([surfz(sc, x, y) for y in ys]); zz[0] = .056; zz[1] = max(zz[1], .080); ms.append(ribbon(M.ch, np.c_[np.full(5, x) + [0, .004, .008, .008, .010], ys, zz + .010], .036, 'chest', .007, 40, 5, .35, c1, stripes=(9, c2), coll=2, n=64))
    M.add(*ms)


def tisha():
    M = Model('tisha', 1, 1.67, .260, .138, .078, .495, neck=.056, seed=7); J, H = M.J, M.H; G = rgb('3f6b55'); M.style = dict(bounce=.5, stride=.78, hunch=.20, sway=.6, arms=.35); d = M.lay; y0 = J['hips'][1] - .060; n = J['neck']
    # roomy green hoodie, scarf, grey joggers, white trainers
    sc, m = top(M, G, .024, y0, wr=.97, waist=1.16, puff=.004, r=(.034, .031, .028)); hd = hood_down(J, 1.12, 1.1); M.add(under(solid(hd, G * .95, None, .0055), sc)); M.cuffs(m, .024, G * .88, .050, 1.02); M.hem(sc, m, y0 + .010, G * .88, .036)
    pk = [(-.062, y0 + .150), (.062, y0 + .150), (.100, y0 + .055), (.100, y0 + .034), (-.100, y0 + .034), (-.100, y0 + .055)]; d[0].poly(pk, (.95, .97, .95)); d[0].line(pk + pk[:1], .0026, (.55, .60, .56)); d[0].stitch([(-.056, y0 + .144), (.056, y0 + .144)], (.70, .82, .74), .0015)
    for q in (0, 1): d[q].creases(J, .82, 2, 2, seed=3 + q, w=1.15)
    scarf(M, sc, m, rgb('d9d3bd'), rgb('9db08c')); M.shoes(rgb('e8e4da'), rgb('fbfaf5'), .0, CLOTH, rgb('b9c4b4'), rgb('5f8f78'), r=.034, sole=.020, shr=.034); M.pants(rgb('6e737d'), (sc,), .014, wide=.004, to=.95); [d[q].creases(J, .82, 0, 0, 2, 2, 1) for q in (2, 3)]
    M.hands(); M.neck(.032, (sc, hd)); M.ears()
    # soft messy mop
    scalp(H, 48); rs = np.random.RandomState(2)
    for az, p1, w in [(-56, 128, .080), (-40, 116, .092), (-23, 109, .098), (-6, 112, .090), (10, 101, .085), (26, 103, .088), (44, 116, .088)]: H.arc([az * .4 - 14, az * .8 - 5, az + rs.uniform(-3, 3)], [18, 58, p1], [.0, .100, .050], w, grp='b%d' % (az > 0), twist=rs.uniform(-.2, .2), thick=.34)
    for i, az in enumerate(np.linspace(62, 298, 17)): a = az + rs.uniform(-6, 6); H.arc([180 + (a - 180) * .75, a, a + rs.uniform(-12, 12)], [20, 70, 122 + rs.rand() * 24], [.0, .085, .050 + rs.rand() * .045], .108, grp='k%d' % (i // 4), twist=rs.uniform(-.35, .35), thick=.32)
    for i in range(11): a = -150 + 30 * i + rs.uniform(-9, 9); H.arc([a - 26, a, a + 22], [8, 38, 62 + rs.rand() * 14], [.0, .095, .125 + rs.rand() * .05], .078, grp='t%d' % (i // 4), stiff=80, thick=.32)
    M.hi = (.92, 1, .95); return M.finish()


def gleb():
    M = Model('gleb', 2, 1.86, .262, .168, .090, .555, neck=.060, build=1.12, seed=9); J, H = M.J, M.H; R = rgb('a02a24'); M.style = dict(bounce=.9, stride=1.12, hunch=.05, sway=1.3, arms=1.15); d = M.lay; y0 = J['hips'][1] - .035; n = J['neck']
    # dark red zip jacket worn open over a black tee, blue jeans, work boots
    ts = M.B.torso(.005, 1.02); ts.box([0, y0 - .32, 0], (.4, .30, .4), 0, op=SUB, k=.006); ts.cap(n + [0, .012, .006], n + [0, .12, .0], .043, .060, op=SUB, k=.006)
    def op_(sc): sc.cap([0, n[1] + .03, .40], [0, y0 - .10, .40], .050, .040, op=SUB, k=.008, sq=(1, 1, 9.))
    sc, m = top(M, R, .021, y0, wr=.97, waist=1.17, puff=.002, extra=op_, r=(.034, .030, .026), neckr=.052); te = garment(ts, rgb('2b2a31'), -1, wr=.0004); M.add(under(te, sc)); M.add(attach(ring(n + [0, .002, .007], .0475, .0475, .0055, .008, rgb('3b3a43')), 'chest', .5))
    cs = [(.056, -.012), (.060, .030), (.064, .052), (.076, .040), (.090, .004)]; M.add(attach(collar(n + [0, -.004, -.002], cs, 74, R * .92, rgb('3a2a2c'), .030), 'chest', .8)); M.cuffs(m, .025, rgb('3a2a2c'), .042, 1.01); M.hem(sc, m, y0 + .010, rgb('3a2a2c'), .034) if 0 else None
    for q in (0, 1): d[q].creases(J, .80, 2, 2, seed=8 + q, w=1.2); d[q].line([(-.2, y0 + .034), (.2, y0 + .034)], .0030, (.60, .52, .52))
    for sg in (1, -1): d[0].line([(sg * .092, y0 + .150), (sg * .126, y0 + .080)], .0052, (.55, .46, .46)); d[0].poly([(sg * .085, n[1] - .130), (sg * .135, n[1] - .130), (sg * .135, n[1] - .180), (sg * .110, n[1] - .192), (sg * .085, n[1] - .180)], (.93, .90, .90)); d[0].line([(sg * .085, n[1] - .130), (sg * .135, n[1] - .130), (sg * .135, n[1] - .180), (sg * .110, n[1] - .192), (sg * .085, n[1] - .180), (sg * .085, n[1] - .130)], .0022, (.60, .52, .52))
    M.shoes(rgb('6b4630'), rgb('2a211c'), .25, SHINY, rgb('d8b98a'), r=.038, sole=.024, shr=.040); M.pants(rgb('46607f'), (sc,), .013, wide=.004); [d[q].creases(J, .80, 0, 0, 2, 2, 2) for q in (2, 3)]; hl = M.sk.handL
    def wrapc(v, n_):
        c = np.tile(np.asarray(M.skin), (len(v), 1))
        for S in 'LR': w = J['hand' + S]; D = M.sk.D * [1 if S == 'L' else -1, 1, 1]; t = (v - w) @ D / hl; q = (np.linalg.norm(v - w, axis=1) < hl * 1.2) & (t > -.35) & (t < .50); c[q] = rgb('e6ddcb'); c[q & (np.abs((t * 8) % 1 - .5) < .08)] = rgb('bdb099')
        return c
    M.hands(cols=wrapc, r=.96, t=.0010); M.neck(.041, (sc, ts), -.004); M.ears()
    # short spiky hair, all of it standing a little up and back
    scalp(H, 47, 108, 88, nape=112); rs = np.random.RandomState(6)
    for i, az in enumerate((-46, -30, -14, 3, 19, 34, 48)): H.arc([az * .6, az * .9, az + rs.uniform(-7, 7)], [26, 52, 78 + 5 * (i % 2)], [.0, .105, .105 + .03 * (i % 2)], .088, grp='b%d' % (az > 0), stiff=120, thick=.40)
    for r_, (ph0, k_, n_) in enumerate([(4, 34, 7), (14, 50, 11), (30, 68, 14)]):
        for i in range(n_): a = 360 * (i + .5 * (r_ % 2)) / n_ + rs.uniform(-8, 8); H.arc([a - 10, a, a + rs.uniform(-10, 10)], [ph0, (ph0 + k_) / 2 + 4, k_ + rs.uniform(0, 8)], [.0, .10, .20 + rs.rand() * .05], .092, grp='c%d%d' % (r_, i // 5), stiff=130, thick=.42)
    for i, az in enumerate(np.linspace(68, 292, 15)): H.arc([180 + (az - 180) * .8, az, az + rs.uniform(-6, 6)], [44, 80, 106 + rs.rand() * 14], [.0, .070, .072 + rs.rand() * .03], .088, grp='k%d' % (i // 5), stiff=110, thick=.36)
    for sg in (1, -1): H.arc([sg * 60, sg * 68, sg * 70], [62, 90, 116], [.0, .026, .010], .046, grp='fix', thick=.3)
    M.hi = (1, .75, .6); return M.finish()


def coat(M, col, t, hem, r0, r1, wr=.98, waist=1.0, puff=0., v=None, y1=None, r=(.032, .028, .024), nc=16, stiff=26., grav=.35, neckr=.042, wrk=.0005):
    """one-piece coat: bodice and skirt are a single mesh; below the waist it is simulated cloth, hollow inside"""
    J = M.J; ya = J['spine'][1] - .005; ex = lambda sc: (flare(sc, J, ya, hem, r0, r1, k=.07), v(sc) if v else None); sc = M.B.torso(t, waist); M.B.arms(sc, t * .82, r=r, wr=wr, puff=puff); hx = abs(J['thighL'][0]); sc.ell([0, J['hips'][1] - .055, -.002], (hx + .062 * M.g ** .7 + t, .125, .092 * M.g + t), B['hips'], k=.07); ex(sc); n = J['neck']; sc.cap(n + [0, .012, .004], n + [0, .12, .004], neckr, neckr * 1.5, op=SUB, k=.010); m = garment(sc, col, M.L0, wr=wrk, h=.0068); m = hang(M, m, ya - .02, hem, r0, r1, nc=nc, stiff=stiff, grav=grav); M.add(m); return sc, m


def flare(sc, J, y0, y1, r0, r1, sq=(1, 1, .86), k=.06, th=.012):
    lo = y1 - .05; sc.cap([0, y0, 0], [0, lo, 0], r0, r1, B['hips'], k=k, sq=sq); sc.cap([0, y0 - .10, 0], [0, lo, 0], r0 + (r1 - r0) * .07 - th, r1 - th, 0, op=SUB, k=.003, sq=sq); sc.cap([0, lo, 0], [0, lo - .2, 0], r1 - th, r1 - th, 0, op=SUB, k=.003, sq=sq); sc.box([0, y1 - .5, 0], (.5, .5, .5), 0, op=SUB, k=.003); return sc


def lilya():
    M = Model('lilya', 3, 1.66, .256, .126, .077, .480, bust=.65, seed=4); J, H = M.J, M.H; N = rgb('34466f'); M.style = dict(bounce=.35, stride=.82, hunch=.06, sway=.8, arms=.45); d = M.lay; n = J['neck']; hem = J['shinL'][1] + .055
    # navy A-line coat, white shirt collar, black tights, simple black shoes
    sc, m = coat(M, N, .013, hem, .094, .205, waist=.98); M.cuffs(m, .0215, rgb('eef0f4'), .012, 1.02, o=.4); M.add(stick(flatcollar(sc, n, rgb('f4f5f9'), .040, .104, .012, -.060, 16), m)); M.add(attach(ring(n + [0, .010, .004], .039, .039, .006, .010, rgb('f4f5f9')), 'neck', .5)); rb_ = rgb('5f86bd')
    for sg in (1, -1): M.add(stick(attach(xform(sphere((0, 0, 0), (.020, .0115, .007), 16, 10, col=rb_), rot_xyz(0, 0, sg * -.30), (sg * .020, n[1] - .034, surfz(sc, .02 * sg, n[1] - .034) + .009)), 'chest', .5, CLOTH), m, True)); q_ = [(sg * .004, n[1] - .036), (sg * .016, n[1] - .075), (sg * .020, n[1] - .115)]; M.line(sc, m, q_, .0042, rb_, .5, 16, off=.006, o=.5)
    M.add(stick(blob((0, n[1] - .035, surfz(sc, 0, n[1] - .035) + .011), (.007, .0075, .006), 'chest', rb_ * .85), m, True))
    ys = [J['chest'][1] + .035, J['chest'][1] - .045, J['spine'][1] + .0]; M.buttons(sc, m, ys, rgb('d9c48a'), .0085, .030); M.buttons(sc, m, ys, rgb('d9c48a'), .0085, -.030)
    for q in (0, 1): d[q].creases(J, .82, 2, 1, seed=12 + q); d[q].fold([(-.06, J['hips'][1]), (-.075, J['hips'][1] - .15), (-.10, hem + .02)], .008, .86); d[q].fold([(.075, J['hips'][1] - .02), (.09, J['hips'][1] - .16), (.115, hem + .02)], .008, .86); d[q].line([(-.3, hem + .020), (.3, hem + .020)], .0018, (.65, .66, .78))
    d[0].line([(.012, n[1] - .07), (.012, hem)], .0028, (.58, .58, .70)); y = J['hips'][1] + .02
    for sg in (1, -1): p = [(sg * .058, y), (sg * .112, y - .012), (sg * .112, y - .030), (sg * .058, y - .018)]; d[0].poly(p, (.90, .90, .94)); d[0].line(p + p[:1], .0022, (.58, .58, .70))
    M.shoes(rgb('24232d'), rgb('15141a'), .6, r=.032, sole=.018, shr=.031); M.pants(rgb('2a2b38'), (sc,), .001, r=(.062, .042, .038, .025), wr=0., layer=False, to=1.04, cutoff=.03, hide=hem + .14); M.hands(r=.84); M.neck(.029, (sc,)); M.ears()
    # long straight hair with a blunt fringe
    scalp(H, 50, fill=0)
    for i, az in enumerate(np.linspace(-44, 44, 9)): H.arc([az * .55, az * .9, az], [20, 58, 101 - 2 * (abs(az) > 30) + (i % 2) * 1.5], [.0, .072, .036], .076, grp='b%d' % (i // 5), prof=(9, .45), thick=.30)
    for sg in (1, -1):
        for j, a in enumerate((56, 67)): H.arc([sg * a * .8, sg * a, sg * a], [26, 86, 164 + j * 6], [.0, .046, .030], .060, grp='s%d' % sg, prof=(10, .45), stiff=46, thick=.3)
    for i, az in enumerate(np.linspace(82, 278, 17)):
        P = np.concatenate([hs(180 + (az - 180) * q, p, o) for q, p, o in ((.75, 24, .0), (.95, 58, .050), (1, 90, .050))]); b = P[-1]; g = 'k%d' % (i // 3); H.col[g] = 2; bk = -.16 - .10 * abs(np.cos(np.radians(az)))
        for l in (.45, .95, 1.45, 1.92 + .06 * (i % 3)): P = np.r_[P, [[b[0] * (1.0 + .02 * l), b[1] - l, min(b[2], .10) + bk * min(l, 1.)]]]
        H.lock(P, .110, grp=g, stiff=20, grav=.5, damp=3.4, prof=(7, .6), n=26, thick=.26)
    lily(M, hs(60, 66, .115)[0]); M.hi = (.75, .86, 1); return M.finish()


def lily(M, c):
    nr = nz(c - HC); H = M.H
    for ring_, (m_, r, tl) in enumerate([(8, .080, .35), (6, .052, .8)]):
        for i in range(m_): a = i / m_ * 6.283 + ring_ * .4; xa = nz(np.cross([0, 1, 0], nr)); ya = np.cross(nr, xa); dr = xa * np.cos(a) + ya * np.sin(a); m = H.lock([c, c + dr * r * .6 + nr * tl * .03, c + dr * r + nr * tl * .075], .024, thick=.25, up=c - nr, n=7, o=.5); m['c'][:, :3] = rgb('f3f4fa') if ring_ == 0 else rgb('ffe9f0'); m['m'][:, 1] = CLOTH
    H.add(blob(M.hp(*(c + nr * .02)), .0055, 'head', rgb('f3c84a')))


def curtains(M, rows, tips, off=.07, th=.32):
    """middle-parted fringe falling to both sides"""
    for sg in (1, -1):
        for j, (a, p1, w) in enumerate(rows): M.H.arc([sg * 5, sg * (a * .72), sg * a], [24 + j * 2, 56 + j * 3, p1], [.0, off + .008 * j, tips + .006 * j], w, grp='b%d%d' % (sg > 0, j > 1), twist=sg * .12, thick=th)


def edgar():
    M = Model('edgar', 4, 1.82, .254, .150, .080, .540, neck=.070, seed=5); J, H = M.J, M.H; W = rgb('8d86a0'); V = rgb('4b3a63'); M.style = dict(bounce=.55, stride=.95, hunch=-.05, sway=.6, arms=.55); d = M.lay; n = J['neck']; hem = J['shinL'][1] + .10
    # straight grey-lilac coat, violet turtleneck, black trousers, polished shoes
    def vee(s_): [s_.cap([0, n[1] + .03, z_], [0, J['chest'][1] - .012, z_], .058, .004, op=SUB, k=.006, sq=(1, 1, 1.15)) for z_ in np.arange(.066, .20, .010)]
    sc, m = coat(M, W, .015, hem, .106, .172, waist=1.08, v=vee, neckr=.050); tn = M.B.torso(.004, .98); M.add(under(garment(tn, V, -1, wr=.0004), sc)); tb = tube(np.array([n + [0, -.034, .006], n + [0, .008, .008], n + [0, .040, .012]]), np.array([.066, .0435, .0425]), 26, V, cap=False); M.add(attach(tb, 'neck', .6, CLOTH)); M.add(attach(ring(n + [0, .042, .012], .040, .040, .0055, .012, V * 1.08), 'neck', .5))
    M.add(attach(collar(n + [0, -.020, -.002], [(.060, .0), (.064, .036), (.072, .046), (.088, .030), (.104, -.012)], 78, W * .93, None, .055), 'chest', .8))
    x0, x1, x2, x3 = (.056, .108, .094, .116); yl = J['chest'][1] - .008
    for sg in (1, -1): M.add(stick(lapel(sc, sg, [(x0 * .78, n[1] - .012), (x0 * .5, (n[1] + yl) / 2), (.006, yl)], [(x1, n[1] - .050), (x2, n[1] - .078), (x3, n[1] - .092), (x3 * .62, n[1] * .45 + yl * .55), (.010, yl - .004)], W * .95), m))
    M.cuffs(m, .0225, V, .012, 1.02, o=.4); ys = [J['chest'][1] - .050, J['spine'][1] + .005, J['spine'][1] - .080]; M.buttons(sc, m, ys, rgb('3c3348'), .010, .014)
    for q in (0, 1): d[q].creases(J, .82, 2, 1, seed=15 + q); d[q].line([(-.3, hem + .022), (.3, hem + .022)], .0018, (.66, .62, .72))
    d[0].line([(-.006, J['chest'][1] - .02), (-.006, hem)], .0028, (.60, .56, .66)); y = J['hips'][1] + .035
    for sg in (1, -1): p = [(sg * .062, y), (sg * .122, y - .010), (sg * .122, y - .030), (sg * .062, y - .020)]; d[0].poly(p, (.92, .91, .94)); d[0].line(p + p[:1], .0022, (.60, .56, .66)); None
    d[1].line([(0, J['hips'][1] - .06), (0, hem)], .0026, (.60, .56, .66)); M.shoes(rgb('2b2530'), rgb('17131a'), .9, r=.034, sole=.018, shr=.033, L=1.1); M.pants(rgb('35323f'), (sc,), .008, wr=.0003, hide=hem + .14); [d[q].creases(J, .84, 0, 0, 1, 1, 0) for q in (2, 3)]; M.hands(r=.88); M.neck(.034, (sc, tn), .030); M.ears()
    # neat curtain hair, nape slightly long
    scalp(H, 46); curtains(M, [(20, 92, .078), (35, 106, .086), (50, 120, .082), (63, 134, .066)], .040)
    for i, az in enumerate(np.linspace(74, 286, 15)): H.arc([180 + (az - 180) * .78, az, az], [22, 74, 132 + 6 * (i % 2)], [.0, .062, .018], .112, grp='k%d' % (i // 4), thick=.30)
    for i in range(6): a = -150 + 60 * i; H.arc([a - 18, a, a + 14], [8, 38, 68], [.0, .062, .050], .095, grp='fix', thick=.28)
    glasses(M, .118, .078, rgb('b98f3e'), .0045, y=.385); M.hi = (.95, .85, 1); return M.finish()


def glasses(M, rx, ry, c, th=.006, y=None):
    H = M.sk.H; ex, ey = M.fs['ex'], (M.fs['ey'] if y is None else y); q = np.linspace(0, 2 * np.pi, 41); r = []; Z = lambda x: .452 - .36 * np.clip(np.abs(x) - .10, 0, 1) ** 1.5
    for sg in (1, -1):
        x = sg * (ex + .004) + rx * np.cos(q); se = np.sign(np.sin(q)) * np.abs(np.sin(q)) ** .85; r.append(tube(np.stack([x, ey + ry * se, Z(x)], 1) * H + M.sk.chin, th * H, 8, c, cap=False)); xe = sg * (ex + rx + .004); r.append(tube(curve([[xe, ey + .02, Z(xe)], [sg * .385, ey + .03, .22], [sg * .425, ey + .03, .02], [sg * .420, ey + .0, -.07]], 14) * H + M.sk.chin, th * H * .85, 6, c))
    r.append(tube(curve([[-(ex - rx), ey + .02, Z(ex - rx)], [0, ey + .040, .468], [ex - rx, ey + .02, Z(ex - rx)]], 9) * H + M.sk.chin, th * H, 6, c)); gm = attach(join(r), 'head', .45, SHINY, .7); gm['m'][:, 3] = -1; M.add(gm)


def asya():
    M = Model('asya', 5, 1.51, .262, .120, .075, .435, bust=.45, seed=6); J, H = M.J, M.H; C = rgb('8fc3d8'); M.style = dict(bounce=1.25, stride=1.0, hunch=.05, sway=1., arms=1.1); d = M.lay; n = J['neck']; y0 = J['hips'][1] - .045; hl = M.sk.H
    # sky-blue sweater, white shirt collar, denim shorts, dark tights, trainers, knitted beanie, camera on a strap
    sc, m = top(M, C, .018, y0, wr=.97, waist=1.10, puff=.003, wrk=.0005); M.cuffs(m, .0225, C * .88, .040, 1.02); M.hem(sc, m, y0 + .008, C * .88, .030); M.add(attach(ring(n + [0, -.010, .003], .046, .048, .007, .010, C * .88), 'chest', .5)); M.add(stick(flatcollar(sc, n, rgb('f7f5ef'), .040, .086, .012, -.040, 22), m))
    for q in (0, 1): d[q].creases(J, .85, 2, 2, seed=20 + q); d[q].poly([(-.4, J['chest'][1] + .030), (.4, J['chest'][1] + .030), (.4, J['chest'][1] - .005), (-.4, J['chest'][1] - .005)], (1., .98, .93), mul=False); d[q].line([(-.4, J['chest'][1] - .020), (.4, J['chest'][1] - .020)], .006, (1., .98, .93), mul=False)
    y1 = J['thighL'][1] - .165; M.shoes(rgb('f0ece2'), rgb('ffffff'), .0, CLOTH, rgb('e2864a'), rgb('7fb6cc'), r=.033, sole=.020, shr=.033); sh = M.pants(rgb('5d7fa3'), (sc,), .013, wide=.010, cutoff=y1); [d[q].creases(J, .82, 0, 0, 0, 0, 2) for q in (2, 3)]; [d[q].line([(-.3, y1 + .020), (.3, y1 + .020)], .0020, (.70, .72, .80)) for q in (2, 3)]
    tg = M.B.legs(None, .001, hips=True); tg.box([0, -.27, 0], (.5, .30, .5), 0, op=SUB, k=.004); M.add(under(garment(tg, rgb('3b3f52'), -1, wr=0.), sc, sh)); M.hands(r=.86); M.neck(.029, (sc,)); M.ears()
    c = np.array([0, J['chest'][1] - .055, 0]); c[2] = surfz(sc, 0, c[1]) + .020; cam = [box(c, (.040, .026, .016), rgb('34363d')), box(c + [0, .030, 0], (.016, .007, .012), rgb('34363d')), box(c + [0, -.003, .0006], (.0405, .014, .0165), rgb('8a6146')), box(c + [.028, .029, 0], (.006, .004, .006), rgb('c9ccd2'))]; ln = lathe([(0, .030), (.013, .030), (.016, .028), (.018, .024), (.019, .010), (.022, .008), (.022, 0)], 24, col=rgb('42454e')); cam += [xform(ln, rot_xyz(np.pi / 2, 0, 0), c + [0, -.002, .013]), xform(sphere((0, 0, 0), (.0125, .0125, .005), 16, 8, col=rgb('7fd6ea')), None, c + [0, -.002, .043])]; cb = join(cam); M.add(stick(attach(cb, 'chest', .45, SHINY, .6), m, True))
    for sg in (1, -1):
        P = curve([[sg * .038, c[1] + .012, c[2] - .012], [sg * .052, c[1] + .090, .13], [sg * .066, n[1] - .040, .085], [sg * .078, n[1] - .004, .010], [sg * .060, n[1] + .004, -.060], [0, n[1] - .012, -.095]], 40); P[1:] = drape(solidof(sc), P[1:], .0105); P[1:-1] = P[1:-1] * .5 + (P[:-2] + P[2:]) * .25; P[1:] = drape(solidof(sc), P[1:], .0105, 4); g_ = tube(P, np.array([[.0026, .0052]] * 40), 8, rgb('6b4a34'), frame_up=(0, .3, 1)); M.add(stick(attach(g_, 'chest', .4, CLOTH), m))
    # chin-length bob
    scalp(H, 52); rs = np.random.RandomState(8)
    for az, p1, w in [(-47, 113, .080), (-30, 103, .090), (-11, 98, .088), (8, 102, .084), (26, 99, .090), (45, 113, .082)]: H.arc([az * .7, az * .9, az + 3], [40, 64, p1], [.0, .052, .036], w, grp='b%d' % (az > 0), thick=.32)
    for i, az in enumerate(np.linspace(60, 300, 19)): H.arc([az, az, az], [46, 86, 157 + rs.rand() * 7], [.0, .052, .008 + rs.rand() * .022], .100, grp='k%d' % (i // 4), stiff=60, thick=.30)
    # beanie: dome, folded rib, pompom
    ax = rot_xyz(-.10, 0, .04); pr = [(0, .432), (.14, .425), (.27, .385), (.38, .30), (.452, .175), (.470, .04), (.466, .0)]; dm = lathe(np.array(curve(np.c_[pr, np.zeros(7)], 22))[:, :2] * hl, 56); a = np.arctan2(dm['v'][:, 0], dm['v'][:, 2]); paint(dm, rgb('e2864a'), -1, CLOTH); dm['c'][:, :3] *= (1 - .09 * (np.sin(a * 26) > .3))[:, None]; hc = M.hp(0, .745, -.035); M.add(attach(xform(dm, ax, hc, (1, 1, 1.03)), 'head', .9))
    pr = [(.468, -.055), (.492, -.045), (.503, .0), (.503, .055), (.490, .092), (.462, .098)]; rb = lathe(np.array(pr) * hl, 72); a = np.arctan2(rb['v'][:, 0], rb['v'][:, 2]); paint(rb, rgb('d2723a'), -1, CLOTH); rb['c'][:, :3] *= (1 - .13 * (np.sin(a * 36) > .1))[:, None]; M.add(attach(xform(rb, ax, hc, (1, 1, 1.03)), 'head', .9)); pp = Sculpt(); q = M.hp(-.02, 1.255, -.085)
    for i in range(40): u = rs.randn(3); u /= np.linalg.norm(u); pp.cap(q, q + u * .031, .012, .0045, 0, k=.006)
    M.add(solid(pp, rgb('fbf1e2'), 'head', .0035, wr=0.)); glasses(M, .142, .142, rgb('8a4a2a'), .0075, y=.365); M.hi = (.93, 1, 1); return M.finish()


def vera():
    M = Model('vera', 6, 1.69, .256, .132, .086, .490, bust=.95, seed=8); J, H = M.J, M.H; K = rgb('f0e4cd'); S_ = rgb('8a9c74'); M.style = dict(bounce=.7, stride=.9, hunch=.02, sway=1.15, arms=.7); d = M.lay; n = J['neck']; y0 = J['hips'][1] + .010
    # chunky cream sweater, long sage skirt, leather boots
    sc, m = top(M, K, .020, y0, wr=.98, waist=1.08, puff=.005, r=(.034, .031, .028)); M.cuffs(m, .0235, K * .93, .045, 1.02); M.hem(sc, m, y0 + .010, K * .93, .034); tb = ring(n + [0, .012, .006], .044, .045, .017, .030, K * .97, o=.8); M.add(attach(tb, 'neck', .8))
    for q in (0, 1): d[q].knit(-.5, .5, y0, n[1] + .02, .0125, .94, cable=(-.05, .05) if q == 0 else ()); d[q].creases(J, .87, 2, 1, seed=23 + q)
    hem = .30; ya = J['spine'][1] - .02; sk = Sculpt(); sk.ell(J['hips'] + [0, -.005, -.004], (.086 + .062, .115, .096), B['hips'], k=.05); flare(sk, J, ya, hem, .088, .235, k=.05); sm = garment(sk, S_, M.L0 + 2, wr=.0002, h=.0068, decim=.2); sm = hang(M, sm, ya - .03, hem, .092, .235, nc=16, stiff=20, grav=.4); sm = pleats(sm, J['hips'][1] - .02, hem, 14, .0085); M.add(under(sm, sc))
    for q in (2, 3): d[q].line([(-.4, hem + .030), (.4, hem + .030)], .0040, (.98, .93, .78), mul=False); d[q].line([(-.4, hem + .042), (.4, hem + .042)], .0018, (.98, .93, .78), mul=False)
    M.shoes(rgb('8a5a3a'), rgb('3d2a20'), .3, r=.034, sole=.020, shaft=.100, shr=.047); M.pants(rgb('4a3b35'), (sk, sc), .001, r=(.062, .042, .038, .025), wr=0., layer=False, to=1.04, cutoff=.03, hide=hem + .14); M.hands(r=.86); M.neck(.031, (sc,)); M.ears()
    # parted fringe and one thick braid over the shoulder
    scalp(H, 46, 124, 120, fill=0); curtains(M, [(19, 92, .080), (33, 108, .086), (48, 126, .078), (60, 148, .060)], .038, .066)
    for sg in (1, -1): H.arc([sg * 30, sg * 62, sg * 96], [24, 60, 103], [.0, .040, .014], .125, grp='fix', thick=.26); H.arc([sg * 22, sg * 60, sg * 70], [24, 64, 118], [.0, .034, .020], .135, grp='fix', thick=.24)      # temples
    for i, a in enumerate(np.linspace(70, 290, 15)): tgt = 166; H.lock(np.concatenate([hs(180 + (a - 180) * .7, 20, .0), hs(180 + (a - 180) * .95, 60, .050), hs(a * .55 + tgt * .45, 102, .044), hs(a * .12 + tgt * .88, 122, .020)]), .120, root=.6, thick=.28, prof=(7, .7), n=20)
    ya = J['uarmL'][1]; key = [M.hp(.06, .36, -.37), M.hp(.24, .13, -.385)]; xs = [.098, .092, .084, .078, .074]; ys = [ya + .052, ya + .005, ya - .085, ya - .180, ya - .280]
    for x, y in zip(xs, ys): key.append(np.array([x, y, max(surfz(sc, x, y), -.02) + .024]))
    key[2] = np.array([.092, ya + .062, .020]); bp = curve(key, 120); T = np.gradient(bp, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(bp, axis=0), axis=1))]; ref = np.array([.35, .25, 1.]); N_ = ref - T * (T @ ref)[:, None]; N_ /= np.linalg.norm(N_, axis=1, keepdims=True); S2 = np.cross(T, N_); t = s_ / s_[-1]; R = .0225 * (1 - .30 * t ** 2) * np.clip(.7 + t * 4, 0, 1); ph = s_ / .062 * np.pi; k0 = 34; ch = M.ch.add(bp[k0:], 'chest', 30, 4.5, .4, 2)
    for j in range(3):
        a = ph + j * 2 * np.pi / 3; P = bp + S2 * (np.sin(a) * R * .95)[:, None] + N_ * (np.sin(2 * a) * R * .42)[:, None]; st = tube(P, np.stack([R * .66, R * .84], 1), 12, H.c0, frame_up=(0, 0, 1)); i = np.clip(cKDTree(P).query(st['v'])[1], 0, 119); u = t[i]; st['c'][:, :3] = (H.c0 * (1 - u[:, None]) + H.c1 * u[:, None]) * (1 + .03 * (j - 1)); st['uv'] = np.stack([st['uv'][:, 0] * .35 + 7.3 * j, u * .4 + .2], 1); st['m'][:] = (-1, HAIR, 0, 0); st['o'][:] = .8; bind(st, 'chest'); hw = np.clip(1 - i / k0, 0, 1); st['b'][:, 1] = B['head']; st['w'][:, 0], st['w'][:, 1] = 1 - hw, hw; st['c0'][:] = ch; st['ct'] = (np.clip((s_[i] - s_[k0]) / (s_[-1] - s_[k0]), 0, 1)).astype('f4'); M.add(st)
    e = blob(bp[-1], (.015, .010, .015), 'chest', rgb('c4573a')); e['c0'][:] = ch; e['ct'][:] = 1.; M.add(e); bot = (bp[-1] - M.sk.chin) / M.sk.H
    for i in range(7): a = i / 7 * 6.283; o = np.array([np.cos(a) * .035, 0, np.sin(a) * .030]); q = H.lock([bot, bot + o + [0, -.10, 0], bot + o * .7 + [0, -.24 - .03 * (i % 2), 0]], .036, bone='chest', up=bot, n=10); H.L.pop(); q['c0'][:] = ch; q['ct'] = np.ones(len(q['v']), 'f4'); M.add({k: v for k, v in q.items() if k[0] != '_'})
    M.hi = (1, .92, .78); return M.finish()


def savely():
    M = Model('savely', 7, 1.86, .256, .158, .084, .555, neck=.068, build=1.04, seed=2); J, H = M.J, M.H; O = rgb('b5793c'); K2 = rgb('35313a'); M.style = dict(bounce=.6, stride=1.0, hunch=.03, sway=.7, arms=.5); d = M.lay; n = J['neck']; hem = J['shinL'][1] - .06
    # long ochre coat over a charcoal turtleneck, dark trousers, brown boots, felt hat
    def vee(s_): [s_.cap([0, n[1] + .03, z_], [0, J['chest'][1] - .035, z_], .062, .004, op=SUB, k=.006, sq=(1, 1, 1.15)) for z_ in np.arange(.066, .20, .010)]
    sc, m = coat(M, O, .018, hem, .118, .208, waist=1.10, v=vee, neckr=.054, nc=16, stiff=22); tn = M.B.torso(.005, 1.); M.add(under(garment(tn, K2, -1, wr=.0004), sc)); tb = tube(np.array([n + [0, -.036, .006], n + [0, .008, .008], n + [0, .042, .012]]), np.array([.070, .0475, .0465]), 26, K2, cap=False); M.add(attach(tb, 'neck', .6, CLOTH)); M.add(attach(ring(n + [0, .044, .012], .044, .044, .006, .013, K2 * 1.10), 'neck', .5))
    M.add(attach(collar(n + [0, -.020, -.002], [(.064, .0), (.068, .040), (.077, .052), (.096, .034), (.116, -.014)], 80, O * .88, None, .062), 'chest', .8))
    x0, x1, x2, x3 = (.060, .118, .102, .128); yl = J['chest'][1] - .030
    for sg in (1, -1): M.add(stick(lapel(sc, sg, [(x0 * .78, n[1] - .012), (x0 * .5, (n[1] + yl) / 2), (.006, yl)], [(x1, n[1] - .050), (x2, n[1] - .078), (x3, n[1] - .092), (x3 * .62, n[1] * .45 + yl * .55), (.010, yl - .004)], O * .92), m))
    M.cuffs(m, .0235, K2, .012, 1.02, o=.4); ys = [J['chest'][1] - .075, J['spine'][1] - .010, J['spine'][1] - .105]; M.buttons(sc, m, ys, rgb('5a3820'), .011, .016)
    for q in (0, 1): d[q].creases(J, .80, 2, 1, seed=27 + q, w=1.1); d[q].line([(-.4, hem + .024), (.4, hem + .024)], .0020, (.64, .56, .52)); d[q].fold([(-.07, J['hips'][1] - .05), (-.09, J['hips'][1] - .25), (-.12, hem + .03)], .009, .86); d[q].fold([(.085, J['hips'][1] - .08), (.10, J['hips'][1] - .28), (.135, hem + .03)], .009, .86)
    d[0].line([(-.008, J['chest'][1] - .045), (-.008, hem)], .0030, (.58, .50, .46)); y = J['hips'][1] + .045
    for sg in (1, -1): p = [(sg * .068, y), (sg * .134, y - .012), (sg * .134, y - .036), (sg * .068, y - .024)]; d[0].poly(p, (.92, .90, .88)); d[0].line(p + p[:1], .0024, (.58, .50, .46)); None
    d[1].line([(0, J['hips'][1] - .10), (0, hem)], .0028, (.58, .50, .46)); M.shoes(rgb('5a3a28'), rgb('241a14'), .4, r=.037, sole=.021, shr=.036); M.pants(rgb('46414a'), (sc,), .009, wr=.0003, hide=hem + .14); [d[q].creases(J, .84, 0, 0, 1, 1, 0) for q in (2, 3)]; M.hands(r=.92); M.neck(.036, (sc, tn), .032); M.ears()
    p0, p1 = (.020, J['spine'][1] + .01), (.105, J['hips'][1] + .035); M.line(sc, m, [p0, (.045, J['spine'][1] - .045), (.080, J['spine'][1] - .050), p1], .0022, rgb('e3c67a'), 1., 26, SHINY, 1., .002)
    scalp(H, 52); rs = np.random.RandomState(11)
    for az, p1_, w in [(-55, 134, .072), (-38, 114, .084), (-17, 103, .080), (20, 106, .084), (40, 118, .084), (57, 140, .068)]: H.arc([az * .7, az * .9, az], [44, 66, p1_], [.0, .052, .034], w, grp='b%d' % (az > 0), twist=.15, thick=.32)
    for i, az in enumerate(np.linspace(70, 290, 16)): H.arc([az, az, az], [48, 86, 142 + rs.rand() * 14], [.0, .046, .020], .102, grp='k%d' % (i // 4), stiff=54, thick=.30)
    hl = M.sk.H; pr = [(0, .400), (.20, .408), (.31, .395), (.375, .345), (.410, .24), (.440, .11), (.458, .03), (.50, .004), (.64, -.012), (.76, .008), (.775, .020), (.76, .030), (.64, .010), (.50, .026), (.44, .03)]; hat = xform(lathe(np.array(pr) * hl, 64), rot_xyz(-.08, 0, .04), M.hp(0, .775, -.03), (1, 1, 1.04)); v = hat['v'].copy(); paint(hat, rgb('5a463c'), -1, CLOTH); M.add(attach(hat, 'head', .9)); bd = lathe(np.array([(.449, .095), (.458, .094), (.468, .036), (.460, .030)]) * hl, 64, col=rgb('2f2622')); M.add(attach(xform(bd, rot_xyz(-.08, 0, .04), M.hp(0, .775, -.03), (1, 1, 1.04)), 'head', .4, CLOTH))
    for i in range(7): a = np.radians(58 + rs.uniform(-8, 8)); q = np.array([np.sin(a) * .474, .064 + rs.uniform(-.022, .040), np.cos(a) * .474 * 1.04]) * hl; M.add(blob(rot_xyz(-.08, 0, .04) @ q + M.hp(0, .775, -.03), .0062, 'head', rgb('d2331f'), SHINY, .8, .4, nu=10, nv=7))
    M.hi = (1, 1, 1); return M.finish()


CAST = dict(rita=rita, tisha=tisha, gleb=gleb, lilya=lilya, edgar=edgar, asya=asya, vera=vera, savely=savely); ORDER = list(CAST); RIGV = 2      # bump when skin weights change


def load(names=None, cache='/home/user/work/cache'):
    """build once, then pickle"""
    import os, pickle, hashlib; os.makedirs(cache, exist_ok=True); D = os.path.dirname(__file__); key = hashlib.md5(b''.join(open(os.path.join(D, f), 'rb').read() for f in ('cast.py', 'build.py', 'dolltex.py', 'faces.py', '../engine/sdf.py', '../engine/meshlib.py'))).hexdigest()[:10]; out = {}
    for n in names or ORDER:
        p = f'{cache}/{n}_{key}.pkl'
        if os.path.exists(p): out[n] = pickle.load(open(p, 'rb'))
        else: out[n] = CAST[n](); pickle.dump(out[n], open(p + '.tmp%d' % os.getpid(), 'wb')); os.replace(p + '.tmp%d' % os.getpid(), p)
    return out
