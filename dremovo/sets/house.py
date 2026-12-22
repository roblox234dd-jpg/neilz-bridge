"""The host's dining room: round table, eight coloured lanterns, eight cups, stove, a clock that runs backwards."""
import numpy as np
from .kit import *
from engine.gl import Batch, Look
SEAT = dict(lilya=112.5, rita=157.5, tisha=202.5, gleb=247.5, edgar=292.5, savely=337.5, vera=22.5, asya=67.5); RS, RT, HT = 1.24, .92, .745
COL = {k: rgb(v) for k, v in dict(rita='ffcf33', tisha='1f8a55', gleb='ea3a2c', lilya='3f7cf0', edgar='a354ea', asya='66dcf6', vera='a5e65e', savely='ff8f2b').items()}
def pol(a, r, y=0.): a = np.radians(a); return np.array([np.sin(a) * r, y, np.cos(a) * r])
def yaw_in(a): a = np.radians(a); return np.arctan2(-np.sin(a), -np.cos(a))
LAMP = np.array([0, 2.12, 0]); LR = .47; CR = .70; CLOCK = np.array([1.75, 1.95, -3.12])


class Dyn:
    """movable prop"""
    def __init__(s, R, m): s.m = m; s.b = Batch(R, m, dynamic=True); s.b.cast = True
    def at(s, X=None, t=(0, 0, 0)): q = xform(s.m, X, t); s.b.set(q['v'], q['n']); return s.b


def disc(c, r, layer, n=48):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); v = np.r_[[c], c + np.stack([np.cos(a) * r, np.sin(a) * r, 0 * a], 1)]; f = np.stack([np.zeros(n, int), np.arange(n) + 1, (np.arange(n) + 1) % n + 1], 1); return fin(v, f, np.tile([0, 0, 1.], (n + 1, 1)), (1, 1, 1, 1), np.r_[[[.5, .5]], np.stack([.5 + .49 * np.cos(a), .5 - .49 * np.sin(a)], 1)], (layer, 0, 0, 0))


CUPK = 1.16
def cup_mesh(c, tea=True):
    pr = np.array([(0, .004), (.024, .004), (.026, .0), (.0285, .001), (.0318, .006), (.035, .014), (.0378, .026), (.0398, .040), (.0412, .056), (.0418, .070), (.0419, .076), (.0412, .0782), (.0398, .0782), (.0388, .076), (.0384, .062), (.0372, .044), (.0345, .028), (.030, .018), (.022, .014), (.0, .0135)]); h = tube(np.stack([np.linspace(.0375, .0325, 16) + .0255 * np.sin(q := np.linspace(.0, np.pi, 16)), .043 + .023 * np.cos(q), 0 * q], 1), .0048, 7, c); return join([lathe(pr, 40, col=c, spec=.7, o=0.), paint(h, c, 0, 0, .7)] + ([lathe(np.array([(.0, .0585), (.0382, .0585)]), 32, col=(.34, .15, .06), spec=.9)] if tea else []))


def build(R):
    B_ = []; add = lambda m, **k: B_.append(Batch(R, m)) or [setattr(B_[-1], a, b) for a, b in k.items()]; W, D, H = 4.1, 3.2, 2.85; wc = (.98, .88, .78)
    add(box((0, -.05, 0), (W, .05, D), (.86, .72, .60), ID['table'], .42), cast=False); add(join([box((0, H + .04, 0), (W, .05, D), (.80, .66, .54), ID['table'], .42)] + [B((0, H - .06, z), (2 * W, .16, .16), 'log', (.72, .60, .50), .4) for z in (-2.2, -.75, .75, 2.2)]), cast=False)
    walls = [box((0, H / 2, -D - .06), (W, H / 2, .06), wc, ID['log'], .42), box((0, H / 2, D + .06), (W, H / 2, .06), wc, ID['log'], .42), box((-W - .06, H / 2, 0), (.06, H / 2, D), wc, ID['log'], .42), box((W + .06, H / 2, 0), (.06, H / 2, D), wc, ID['log'], .42)] + [B((x, .10, z), s, 'plank', (.46, .34, .26), .6) for x, z, s in ((0, -D + .02, (2 * W, .2, .05)), (0, D - .02, (2 * W, .2, .05)), (-W + .02, 0, (.05, .2, 2 * D)), (W - .02, 0, (.05, .2, 2 * D)))]; add(join(walls), cast=False)
    deco = []
    for x in (-.95, .75):
        deco.append(xform(window(.92, 1.10, 0, rgb('d8cbb8')), t=(x, 1.50, -D + .01)))
        for sg in (1, -1): U = np.linspace(0, 1, 26); Vv = np.linspace(0, 1, 8); P = np.array([[x + sg * (.62 - .30 * u * (1 - .35 * np.sin(v * np.pi))), 2.28 - 1.40 * v, -D + .15 + .030 * np.sin(u * 26) * (.5 + v)] for v in Vv for u in U]); f = orient(P, grid_f(26, 8), np.tile([0, 0, 1.], (208, 1))); uv = np.stack([np.tile(U, 8) * .8, np.repeat(Vv, 26) * 2.2], 1); deco.append(fin(P, f, None, (1, 1, 1, 1), uv, (ID['curtain'], 0, 0, 0)))
        deco += [tube([(x - .78, 2.31, -D + .15), (x + .78, 2.31, -D + .15)], .016, 8, (.55, .40, .22), spec=.4)]
    for x in (-W + .02,): deco.append(xform(window(.92, 1.10, 0, rgb('d8cbb8')), Ry(np.pi / 2), (x, 1.5, 1.2)))
    # stove
    sx, sz = -W + .95, -D + .85; wh = (.92, .90, .86); deco += [B((sx, .62, sz), (1.7, 1.24, 1.5), 'stucco', wh, .5), B((sx - .1, 1.75, sz - .15), (1.2, 1.1, 1.1), 'stucco', wh, .5), B((sx - .1, 2.6, sz - .2), (.72, .7, .72), 'stucco', wh, .5), B((sx, 1.28, sz), (1.82, .09, 1.62), 'plank', (.62, .46, .32), .5), B((sx + .05, .62, sz + .752), (.62, .50, .02), 'white', (.10, .07, .06), 1), B((sx + .05, .56, sz + .757), (.50, .32, .012), 'white', (1., .42, .12), 1, kind=2, spec=1.5)] + [B((sx + .05 + .36 * np.cos(q), .70 + .34 * np.sin(q), sz + .765), (.10, .13, .05), 'stucco', (.72, .36, .28), .8, rot=rot2(q - np.pi / 2)) for q in np.linspace(0, np.pi, 9)]
    # shelves, jars, books, dresser, photo of seven children
    for y in (1.35, 1.75): deco.append(B((W - .16, y, -1.4), (.30, .035, 1.7), 'plank', (.60, .44, .30), .6)); rs = np.random.RandomState(int(y * 100)); [deco.append(xform(lathe(np.array([(0, 0), (.055, 0), (.062, .02), (.062, .13), (.045, .155), (.048, .17), (0, .175)]) * [1, rs.uniform(.8, 1.3)], 14, col=np.array([[.55, .30, .16], [.70, .62, .40], [.32, .40, .30], [.62, .22, .18]][rs.randint(4)]), spec=.6), t=(W - .16 + rs.uniform(-.04, .04), y + .02, -2.1 + i * .17))) for i in range(9)]
    deco += [B((W - .30, .45, 1.0), (.55, .9, 1.5), 'plank', (.50, .36, .26), .6), B((W - .30, .92, 1.0), (.62, .05, 1.6), 'plank', (.60, .44, .30), .6)] + [B((W - .585, y, z), (.02, .22, .66), 'plank', (.60, .45, .32), .6) for y in (.28, .60) for z in (.64, 1.36)]; ph = np.array([-.10, 1.62, -D + .03]); deco += [B(ph, (.50, .38, .03), 'plank', (.35, .23, .14), .8), quad([[ph + [-.21, -.15, .018], ph + [.21, -.15, .018], ph + [.21, .15, .018], ph + [-.21, .15, .018]]], (0, 0, 1.), UVQ, layer=ID['photo'], kind=0)]
    cl = xform(lathe(np.array([(0, .03), (.23, .03), (.24, .06), (.275, .06), (.285, .03), (.285, 0), (0, 0)]), 40, col=(.36, .23, .13), spec=.3), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]) @ np.diag([1, 1, 1]), CLOCK); deco += [cl, disc(CLOCK + [0, 0, .036], .236, ID['clock'])]; deco += [B((-.3, 1.02, D - .02), (.96, 2.04, .06), 'plank', rgb('5a6f66'), .8), B((-.3, 2.08, D - .03), (1.2, .12, .08), 'plank', (.5, .38, .28), .6)]; add(join(deco))
    rg = np.array([[np.sin(a) * r, .012, np.cos(a) * r] for r in np.linspace(.01, 1.95, 6) for a in np.linspace(0, 2 * np.pi, 49)]); f = orient(rg, grid_f(49, 6), np.tile([0, 1., 0], (len(rg), 1))); add(fin(rg, f, np.tile([0, 1., 0], (len(rg), 1)), (1, 1, 1, 1), rg[:, ::2] / 3.95 + .5, (ID['rug'], 0, 0, 0)), cast=False)
    # table: top, cloth with folds, pedestal
    a = np.linspace(0, 2 * np.pi, 145); pr = [(0., HT), (.32, HT), (.62, HT), (.86, HT), (RT - .015, HT - .001), (RT, HT - .010), (RT + .006, HT - .035), (RT + .010, HT - .07), (RT + .013, HT - .105)]; V = np.array([[np.sin(q) * (r + (.012 * np.sin(q * 24) * max(0, i - 5) / 3)), y, np.cos(q) * (r + (.012 * np.sin(q * 24) * max(0, i - 5) / 3))] for i, (r, y) in enumerate(pr) for q in a]); f = orient(V, grid_f(145, len(pr)), np.tile([0, 1., 0], (len(V), 1))); rr = np.repeat([p_[0] + max(0, HT - p_[1]) for p_ in pr], 145); ang = np.tile(a, len(pr)); uv = np.stack([np.sin(ang) * rr, np.cos(ang) * rr], 1) / 2.22 + .5; add(join([fin(V, f, None, (.80, .78, .76, 1), uv, (ID['cloth'], 0, .05, 0)), lathe(np.array([(0, HT - .012), (RT - .03, HT - .012), (RT - .03, HT - .045), (0, HT - .045)]), 40, col=(.5, .34, .22), layer=ID['table']), lathe(np.array([(.10, HT - .05), (.09, .5), (.13, .35), (.10, .2), (.34, .05), (.36, 0)]), 20, col=(.5, .34, .22), layer=ID['table'])]))
    st = []
    for n, q in SEAT.items(): p = pol(q, RS + .02); st += [lathe(np.array([(0, .452), (.165, .452), (.182, .440), (.182, .418), (.165, .410), (0, .410)]), 24, p, col=(.66, .47, .32), layer=ID['table'])] + [tube([p + pol(q + 45 + 90 * i, .11, .42), p + pol(q + 45 + 90 * i, .165, 0)], .016, 7, (.55, .38, .26), ID['table']) for i in range(4)] + [tube(p + np.stack([np.sin(t := np.linspace(0, 6.283, 20)) * .142, 0 * t + .16, np.cos(t) * .142], 1), .009, 6, (.55, .38, .26))]
    add(join(st)); shade_ = join([lathe(np.array([(.03, .16), (.06, .15), (.20, .06), (.30, -.03), (.305, -.035), (.29, -.03), (.19, .05), (.05, .13)]), 32, LAMP + [0, .07, 0], col=(.24, .32, .28), spec=.5), tube([LAMP + [0, .22, 0], LAMP + [0, H - 2.12, 0]], .008, 6, (.1, .1, .1))]); add(shade_, cast=False); shade = B_.pop()
    bulb = {1: Batch(R, sphere(LAMP + [0, .03, 0], .055, 16, 10, col=(1., .84, .55), kind=2, spec=2.6)), 0: Batch(R, sphere(LAMP + [0, .03, 0], .055, 16, 10, col=(.4, .38, .34), spec=.8))}; [setattr(b, 'cast', False) for b in bulb.values()]; lan = {}
    for n, q in SEAT.items(): c = pol(q, LR, HT + .072); lan[n] = {k: Batch(R, join(lantern(c, .062, COL[n] * (1. if k else .30), 2.3 if k else .06, (.22, .18, .14)))) for k in (0, 1)}; [setattr(b, 'cast', False) for b in lan[n].values()]
    cups = {n: Dyn(R, xform(cup_mesh(COL[n] * .82 + .06), s=CUPK)) for n in SEAT}; cm = join([box((0, 0, 0), (.036, .0012, .052), rgb('f0e8d8'), ID['white'], 1), quad([[(-.034, .0014, .050), (.034, .0014, .050), (.034, .0014, -.050), (-.034, .0014, -.050)]], (0, 1., 0), UVQ, layer=ID['card'], kind=0)]); cards_ = {n: Dyn(R, cm) for n in SEAT}
    hand = {k: Dyn(R, join([B((0, L * .42, 0), (w, L, .006), 'white', (.12, .09, .08), 1), sphere((0, 0, .004), .014 if k == 'h' else .009, 10, 6, col=(.12, .09, .08))])) for k, w, L in (('h', .022, .125), ('m', .014, .185))}; drop = Dyn(R, xform(sphere((0, 0, 0), 1, 14, 10, col=(.62, .80, .30), kind=2, spec=1.3), s=(.0055, .0085, .0055)))
    pot = Dyn(R, join([lathe(np.array([(0, 0), (.055, 0), (.085, .03), (.095, .075), (.080, .125), (.045, .150), (.03, .152), (.012, .160), (.012, .178), (0, .182)]), 28, col=(.80, .84, .84), spec=.7), tube(curve([(.085, .06, 0), (.13, .085, 0), (.155, .14, 0)], 10), np.linspace(.018, .009, 10), 9, (.80, .84, .84), spec=.7), tube(np.stack([-.075 - .06 * np.sin(t := np.linspace(0, np.pi, 14)), .08 + .048 * np.cos(t), 0 * t], 1), .008, 8, (.80, .84, .84), spec=.7), lathe(np.array([(.0965, .068), (.0968, .082)]), 28, col=(.30, .45, .75))])); return dict(cupE=Dyn(R, xform(cup_mesh(COL['tisha'] * .82 + .06, False), s=CUPK)), env=B_, shade=shade, bulb=bulb, lan=lan, cups=cups, cards=cards_, hands=hand, drop=drop, pot=pot)


def scene_env(S, t, lamp=1., empty=None, shade=True, lan=None, cups=None, cards=None, roof=True, pot=None, drop=None, clock0=11.93):
    """collect batches for a frame. lan: {name: 0..1}. cups/cards: {name: (R,t) or None}"""
    lan = {**{n: 1. for n in SEAT}, **(lan or {})}; E = [b for i, b in enumerate(S['env']) if roof or i != 1] + ([S['shade'], S['bulb'][int(lamp > .3)]] if shade else []) + [S['lan'][n][int(v > .3)] for n, v in lan.items()]; h = clock0 - t / 6.
    for k, a in (('h', h / 12), ('m', h % 1)): E.append(S['hands'][k].at(rot2(-a * 2 * np.pi), CLOCK + [0, 0, .042 + .004 * (k == 'm')]))
    for n, q in SEAT.items():
        X, p = (cups or {}).get(n, (Ry(np.radians(q) - .5), pol(q + 3, CR, HT + .0005))); E.append(S['cupE' if empty == n else 'cups'].at(X, p) if empty == n else S['cups'][n].at(X, p)); c = (cards or {}).get(n, (Ry(np.radians(q) + .12 * np.sin(q)), pol(q - 8, CR + .10, HT + .003)))
        if c is not None: E.append(S['cards'][n].at(*c))
    if pot is not None: E.append(S['pot'].at(*pot))
    if drop is not None: E.append(S['drop'].at(None, drop))
    return E


def look_(lamp=1., lan=None, moon=1., stove=1., **k):
    lan = {**{n: 1. for n in SEAT}, **(lan or {})}; L = Look(key=(*(LAMP + [0, -.02, 0]), 1.), keyC=tuple(np.array([1.22, .88, .56]) * lamp), keyR=2.1, ambS=tuple(np.array([.165, .145, .165]) * (.35 + .65 * lamp) + np.array([.012, .02, .045]) * moon), ambG=tuple(np.array([.11, .075, .055]) * (.3 + .7 * lamp)), rimC=tuple(np.array([.62, .42, .30]) * lamp + np.array([.14, .20, .36]) * moon), fogC=(.05, .045, .06, .012), fogP=(.02, 0., 2., .2), fogS=(.05, .03, .02), sky=2, shStr=.92, shSoft=4., emis=1.5, reflect=False, expo=1.12, sat=1.10, contrast=1.07, vig=.50, bloom=.8, bloomT=.95, eyeGlow=.16, keyFov=150., tintS=(.97, .96, 1.06), tintH=(1.04, 1., .94), wind=(0, 0, 0), ssao=1.3)
    L.lights = [(tuple(pol(q, LR, HT + .08)), .60, tuple(COL[n] ** 2 * .95 * lan[n])) for n, q in SEAT.items()] + [((-3.1, .55, -1.45), 1.6, tuple(np.array([1.6, .55, .16]) * stove)), ((-.1, 1.7, -2.7), 1.5, tuple(np.array([.10, .17, .38]) * moon))]; L.__dict__.update(k); return L
