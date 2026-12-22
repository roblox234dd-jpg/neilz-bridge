"""Animated anime face: vector drawing (skia) into the face texture every frame."""
import numpy as np, skia
SZ = .90   # face texture covers x in [-.45,.45], y in [0,.9] head units

DEF = dict(oL=1., oR=1., happy=0., lx=0., ly=0., pup=1., iris=1., byL=0., byR=0., baL=0., baR=0., bc=0., low=0.,
           mo=0., mw=0., mc=0., mr=0., teeth=.6, tong=.5, msk=0., blush=.25, tears=0., sweat=0., gloom=0., hl=1., dead=0., cheek=0., nosew=0.)


def bez(p0, p1, p2, p3, n=26):
    t = np.linspace(0, 1, n)[:, None]; p0, p1, p2, p3 = map(np.asarray, (p0, p1, p2, p3)); return (1 - t) ** 3 * p0 + 3 * t * (1 - t) ** 2 * p1 + 3 * t * t * (1 - t) * p2 + t ** 3 * p3


def col(c, a=1.): return skia.Color4f(float(c[0]), float(c[1]), float(c[2]), float(a))
def _path(P, close=True):
    p = skia.Path(); p.addPoly([skia.Point(float(x), float(y)) for x, y in P], close); return p
def _off(C, w0):
    d = np.gradient(C, axis=0); n = np.stack([-d[:, 1], d[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; return C + n * w0[:, None]


class Face:
    def __init__(s, sty, res=1024):
        s.s = dict(ew=.112, eh=.100, ex=.174, ey=.382, tilt=.012, lid=1., lash=1., skin=(1., .90, .84), lashc=(.16, .09, .10), brow=(.35, .2, .15), browt=1., browl=.092, browy=.142, browa=0., irisr=1.,
                   c0=(.25, .12, .05), c1=(.85, .5, .1), c2=(1., .85, .35), white=(.985, .98, .985), lashn=3, liner=0., slit=0., my=.136, mscale=1., freck=0, motif='dot', lidpts=None, lowpts=None, ink=(.13,.08,.09), nosec=(.86,.36,.30), noses=1., crease=1, mole=None, scar=0, plaster=0, lipc=None, cheekc=(1., .52, .46), eyebag=0.)
        s.s.update(sty); s.res = res; s.surf = skia.Surface(res, res)

    def draw(s, e, hd=None):
        E = {**DEF, **e}; S = s.s; res = s.res; sf = s.surf; c = sf.getCanvas(); c.save(); c.clear(skia.ColorTRANSPARENT if False else skia.Color4f(S['skin'][0], S['skin'][1], S['skin'][2], 0.))
        k = res / SZ; c.scale(k, -k); c.translate(.45, -SZ)
        A = lambda **q: skia.Paint(AntiAlias=True, **q)
        sk = np.array(S['skin']); dark = sk * [.78, .50, .48]
        # blush
        solo = E.get('solo', 0) > .5
        for sg in (-1, 1):
            a = E['blush'] * (not solo)
            if a > .01:
                x, y = sg * .215, .252; sh = skia.GradientShader.MakeRadial((x, y), .098, [col(S['cheekc'], min(a, 1) * .62), col(S['cheekc'], a * .22), col(S['cheekc'], 0)], [0, .55, 1]); c.save(); c.translate(0, y); c.scale(1, .55); c.translate(0, -y); c.drawCircle(x, y, .098, A(Shader=sh)); c.restore()
                if a > .55:
                    for i in range(3): c.drawLine(x - .03 + i * .026, y - .012, x - .02 + i * .026, y + .012, A(Color4f=col(np.array(S['cheekc']) * [.9, .7, .7], (a - .5) * .9), StrokeWidth=.0045, Style=skia.Paint.kStroke_Style, StrokeCap=skia.Paint.kRound_Cap))
        if S['freck']:
            rs = np.random.RandomState(4)
            for i in range(S['freck']):
                sg = 1 if i % 2 else -1; x = sg * (.085 + rs.rand() * .16); y = .240 + rs.rand() * .055; c.drawCircle(x, y, .0042 + rs.rand() * .0028, A(Color4f=col((.80, .47, .30), .62)))
        if E['gloom'] > .01:
            sh = skia.GradientShader.MakeLinear([(0, .72), (0, .30)], [col((.20, .16, .34), E['gloom'] * .75), col((.2, .16, .34), 0)]); c.drawRect(skia.Rect.MakeLTRB(-.45, .2, .45, .9), A(Shader=sh))
        for sg, o, by, ba in ((1, E['oL'], E['byL'], E['baL']), (-1, E['oR'], E['byR'], E['baR'])):
            c.save(); c.translate(sg * S['ex'], S['ey']); c.scale(sg, 1); s._eye(c, E, S, A, sg, o * S['lid'] if o > .5 else o * S['lid'], by, ba); c.restore()
        if S['mole']: c.drawCircle(S['mole'][0], S['mole'][1], .0085, A(Color4f=col((.30, .16, .14), .95)))
        if solo: c.restore(); return sf.toarray(colorType=skia.kRGBA_8888_ColorType)
        # nose
        nw = E['nosew']; ns = S['noses']; nc = np.array(S['nosec']); q = _soft([(-.036 * ns, .238), (-.020 * ns, .268), (.012 * ns, .272), (.038 * ns, .240), (.014 * ns, .222), (-.020 * ns, .222), (-.036 * ns, .238)], .35); c.drawPath(_path(q), A(Color4f=col(nc, .50))); c.drawPath(_path(_strip(_soft([(-.020 * ns, .224), (.004, .217), (.026 * ns, .226)], .4), .0030)), A(Color4f=col(dark * .8, .9)))
        if nw > .02:
            for i in range(2): c.drawPath(_path(bez((-.03 + i * .06 - (.012 if i == 0 else -.012), .345), (-.012 + i * .024, .335), (-.012 + i * .024, .32), (-.026 + i * .052, .305), 8), False), A(Color4f=col(dark, .7 * nw), Style=skia.Paint.kStroke_Style, StrokeWidth=.006, StrokeCap=skia.Paint.kRound_Cap))
        if S['plaster']:
            c.save(); c.translate(0, .292); c.rotate(-4); r = skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-.085, -.026, .085, .026), .018, .018); c.drawRRect(r, A(Color4f=col((.93, .74, .55), 1))); c.drawRect(skia.Rect.MakeLTRB(-.03, -.026, .03, .026), A(Color4f=col((.98, .88, .74), 1))); c.drawRRect(r, A(Color4f=col((.55, .33, .25), .8), Style=skia.Paint.kStroke_Style, StrokeWidth=.0045)); c.restore()
        if S['scar']:
            c.drawPath(_path(bez((-.245, .60), (-.225, .55), (-.215, .50), (-.225, .47), 10), False), A(Color4f=col((.72, .38, .36), .9), Style=skia.Paint.kStroke_Style, StrokeWidth=.010, StrokeCap=skia.Paint.kRound_Cap))
        s._mouth(c, E, S, A, dark)
        if E['sweat'] > .02:
            x, y = -.30, .56 - .10 * ((E['sweat'] * 1.7) % 1.); p = _path(np.r_[bez((0, .05), (-.012, .02), (-.026, .0), (-.022, -.02), 10), bez((-.022, -.02), (-.012, -.038), (.012, -.038), (.022, -.02), 10), bez((.022, -.02), (.026, .0), (.012, .02), (0, .05), 10)] + [x, y]); a = min(E['sweat'], 1); c.drawPath(p, A(Color4f=col((.80, .92, 1.), .85 * a))); c.drawPath(p, A(Color4f=col((.32, .45, .62), .8 * a), Style=skia.Paint.kStroke_Style, StrokeWidth=.004))
        c.restore(); a = sf.toarray(colorType=skia.kRGBA_8888_ColorType); return a

    def _eye(s, c, E, S, A, sg, o, by, ba):
        """Graphic 'cut-paper' eye: angular lids, flat two-tone iris, a personal motif instead of a gloss highlight."""
        w, h, tl = S['ew'], S['eh'], S['tilt']; hp = E['happy']; oo = np.clip(o, 0, 1.25); K = np.array
        U = K(S['lidpts'] or [[-1, -.22], [-.62, .62], [.10, .92], [.72, .66], [1.0, .06]], float) * [w, h]; L = K(S['lowpts'] or [[-1, -.22], [-.45, -.70], [.35, -.78], [.86, -.40], [1.0, .06]], float) * [w, h]
        tt = lambda P: np.clip((P[:, :1] + w) / (2 * w), 0, 1) * tl; U[:, 1:] += tt(U); L[:, 1:] += tt(L); mid = L.copy(); mid[:, 1] = L[:, 1] * .62 - .04 * h; ha = U.copy(); ha[:, 1] = U[:, 1] * .50 - .30 * h; cl = mid * (1 - hp) + ha * hp
        up = cl + (U - cl) * oo; lo = L + (cl - L) * (.55 * hp * (1 - .0) + .20 * E['cheek'] + .12 * max(0, 1 - oo)); lo[0], lo[-1] = up[0], up[-1]; u, d = _soft(up, .20), _soft(lo, .30)[::-1]; ink = K(S['ink']); sk = K(S['skin'])
        if oo >= .10:
            c.save(); c.clipPath(_path(np.r_[u, d]), True); c.drawPaint(A(Color4f=col(S['white'])))
            r = .60 * h * S['irisr'] * E['iris'] * 1.32; ix, iy = E['lx'] * sg * .36 * w, E['ly'] * .30 * h + S.get('iy', .02) * h; c0, c1, c2 = (K(S[q]) for q in ('c0', 'c1', 'c2')); dd = E['dead']; g = c1.mean()
            if dd > 0: c0, c1, c2 = c0 * (1 - .2 * dd), c1 * (1 - dd * .7) + g * .28 * dd, c2 * (1 - dd * .8) + g * .26 * dd
            c.save(); c.translate(ix, iy); c.drawCircle(0, 0, r, A(Color4f=col(c1))); c.save(); c.clipPath(skia.Path().addCircle(0, 0, r), True)
            q = r * 1.1; c.drawPath(_path([(-q, .22 * r), (q, .02 * r), (q, q), (-q, q)]), A(Color4f=col(c0))); c.restore()     # flat upper shade with a hard slanted edge
            s._motif(c, S['motif'], r, c0, c1, c2, S, E, A, sg); c.drawCircle(0, 0, r, A(Color4f=col(ink), Style=skia.Paint.kStroke_Style, StrokeWidth=.0075)); c.restore()
            c.drawPath(_path(np.r_[u + [0, .02], (u - [0, .13 * h])[::-1]]), A(Color4f=col((.42, .36, .50), .42)))              # hard cut lid shadow
            if E['tears'] > .02:
                T = d + [0, .07 * h * E['tears'] + .012]; c.drawPath(_path(np.r_[d, T[::-1]]), A(Color4f=col((.72, .86, .95), .9 * min(1, E['tears'] * 1.5))))
            c.restore(); m = d[int(len(d) * .06):int(len(d) * .52)]; c.drawPath(_path(_strip(m, .0036 * np.linspace(1., .1, len(m)) ** .8)), A(Color4f=col(ink, .95)))
            if S['eyebag'] or E['low'] > 0: k = max(S['eyebag'], E['low']); c.drawPath(_path(_strip(_soft(L[1:4] - [0, .16 * h], .2), .0026)), A(Color4f=col(sk * [.72, .50, .54], .7 * k)))
        t = np.linspace(0, 1, len(u)); th = (.0055 + .0165 * t ** 1.5) * S['lash'] * (.75 + .25 * min(oo, 1)); wing = u[-1] + K([.026, (.004 + .012 * oo) + tl * .25]) * S['lash']; top = _off(u, th); c.drawPath(_path(np.r_[u, [wing], top[::-1]]), A(Color4f=col(ink)))
        for i in range(S['lashn']):     # brush-stroke lashes, separate from the lid line
            j = int(len(u) * (.60 + .16 * i)); p = top[min(j, len(u) - 1)] + [0, .004]; dr = K([.55 + .25 * i, .95 - .3 * i]); dr[1] = dr[1] * oo - (1 - oo) * .5; dr /= np.linalg.norm(dr); q = K([-dr[1], dr[0]]); c.drawPath(_path([p - q * .004, p + dr * .024 * S['lash'], p + q * .004]), A(Color4f=col(ink)))
        if S['crease'] and oo > .4 and not E.get('solo', 0): cr = _soft(up[1:4] + [0, .036 + .006 * oo], .25); c.drawPath(_path(_strip(cr, .0026 * np.sin(np.linspace(.3, 2.9, len(cr))))), A(Color4f=col(sk * [.66, .42, .42], .9)))
        if E.get('solo', 0) > .5: return
        bl = S['browl']; Y = S['browy'] + by * .050 + .012 * max(oo - 1, 0); an = S['browa'] + ba; B_ = K([[-bl, Y - an * .055], [-bl * .1, Y + (.024 + E['bc'] * .03) - an * .006], [bl * 1.04, Y + an * .030 - .010]]); b = _soft(B_, .35); tb = np.linspace(0, 1, len(b))
        c.drawPath(_path(_strip(b, .0125 * S['browt'] * np.minimum(1, .55 + tb * 3) * (1 - tb ** 2.2 * .92))), A(Color4f=col(S['brow'])))

    def _motif(s, c, kind, r, c0, c1, c2, S, E, A, sg):
        """what each character 'carries' in the eye; fades with hl -> 0 at death."""
        a = E['hl']; P = r * .40 * E['pup']; ink = np.array(S['ink']); pale = np.array([1, .985, .95]) * a + c1 * (1 - a) if a < 1 else np.array([1, .985, .95]); T = lambda q, cc, al=1.: c.drawPath(_path(np.array(q) * r), A(Color4f=col(cc, al))); st = lambda w_, cc: A(Color4f=col(cc), Style=skia.Paint.kStroke_Style, StrokeWidth=w_ * r, StrokeCap=skia.Paint.kRound_Cap)
        dot = lambda x, y, q, cc=pale: c.drawCircle(x * r, y * r, q * r, A(Color4f=col(cc)))
        c2 = c2 * a + c1 * (1 - a)
        if kind == 'sun':       # Рита: солнце с лучами
            for i in range(9): t = i / 9 * 6.2832 + .2; k = np.array([np.cos(t), np.sin(t)]); n = np.array([-k[1], k[0]]); T([k * .46 - n * .10, k * .88, k * .46 + n * .10], c2)
            c.drawCircle(0, 0, P, A(Color4f=col(ink))); dot(-.12, .14, .13)
        elif kind == 'pin':     # Тиша: крошечный зрачок в пустом кольце
            c.drawCircle(0, 0, r * .62, st(.09, c2)); c.drawCircle(0, 0, P * .52, A(Color4f=col(ink))); dot(.30, .34, .12)
        elif kind == 'ember':   # Глеб: осколок-уголь
            T([(-.62, -.10), (0, -.78), (.62, -.10), (0, .16)], c2); T([(-P / r * .7, 0), (0, P / r * 1.5), (P / r * .7, 0), (0, -P / r * 1.5)], ink); T([(-.42, .42), (-.12, .52), (-.30, .22)], pale)
        elif kind == 'water':   # Лиля: рябь на воде
            for i, y in enumerate((-.30, -.52, -.74)): x = np.linspace(-1, 1, 14) * np.sqrt(1 - y * y) * .82; c.drawPath(_path(np.stack([x, y + .05 * np.sin(x * 9 + i * 2 + E.get('t', 0) * 2.)], 1) * r, False), st(.075, c2))
            c.drawCircle(0, .06 * r, P * 1.05, A(Color4f=col(ink))); T([(-.50, .40), (-.02, .46), (-.02, .36), (-.50, .30)], pale)
        elif kind == 'slit':    # Эдгар: вертикальная щель и лорнетный блик
            T([(-.22, 0), (0, .95), (.22, 0), (0, -.95)], ink); T([(-.72, -.12), (-.34, -.52), (-.30, -.42), (-.62, -.06)], c2); T([(.34, -.48), (.70, -.10), (.60, -.04), (.28, -.38)], c2); dot(-.36, .36, .10)
        elif kind == 'lens':    # Ася: диафрагма объектива
            for i in range(6): t = i / 6 * 6.2832 + .3; k = lambda z, q: np.array([np.cos(z), np.sin(z)]) * q; T([k(t, .84), k(t + .85, .84), k(t + 1.15, P / r * 1.02)], c2 if i % 2 else c2 * .82 + c1 * .18)
            c.drawCircle(0, 0, P * .95, A(Color4f=col(ink))); dot(.02, .02, .10)
        elif kind == 'leaf':    # Вера: листок
            q = np.linspace(-1, 1, 15); T(np.r_[np.stack([q * .80, .34 * (1 - q ** 2) - .34], 1), np.stack([q[::-1] * .80, -.34 * (1 - q[::-1] ** 2) - .34], 1)], c2); c.drawLine(-.7 * r, -.34 * r, .7 * r, -.34 * r, st(.05, c1)); c.drawCircle(0, .10 * r, P, A(Color4f=col(ink))); dot(-.16, .26, .12)
        elif kind == 'clock':   # Савелий: стрелки часов
            for i in range(12): t = i / 12 * 6.2832; c.drawLine(np.cos(t) * r * .74, np.sin(t) * r * .74, np.cos(t) * r * .88, np.sin(t) * r * .88, st(.07, c2))
            c.drawCircle(0, 0, P * .72, A(Color4f=col(ink))); t = 1.5708 - E.get('t', 0) * .105; c.drawLine(0, 0, np.cos(t) * r * .66, np.sin(t) * r * .66, st(.085, pale)); c.drawLine(0, 0, -.40 * r, .18 * r, st(.11, pale))
        else: c.drawCircle(0, 0, P, A(Color4f=col(ink))); dot(-.2, .25, .14)

    def _mouth(s, c, E, S, A, dark):
        y0 = S['my']; ms = S['mscale']; op = np.clip(E['mo'], 0, 1.3); W_ = .072 * ms * (1 + .42 * E['mw'] - .52 * E['mr']); cv = E['mc']; k = E['msk'] * .02; line = np.array(S['lashc']) * .75 + np.array([.12, .02, .02]); x = np.linspace(-1, 1, 25)
        up = np.stack([x * W_, cv * .030 * (np.abs(x) ** 2.2 - .35) + k * x + op * .020 * (1 - x ** 2) - .003 * np.exp(-(x / .22) ** 2) * (1 - op)], 1); H_ = op * .105 * ms * (1 + .25 * E['mr']); lo = np.stack([x * W_, up[:, 1] * 1. - H_ * (1 - np.abs(x) ** (2.6 - .5 * E['mr'])) ** .85 * 1.0], 1); up[:, 1] += y0; lo[:, 1] += y0
        if op > .035:
            P = _path(np.r_[up, lo[::-1]]); c.save(); c.clipPath(P, True); c.drawPaint(A(Color4f=col((.40, .10, .12))))
            if E['tong'] > 0 and op > .22: c.drawOval(skia.Rect.MakeLTRB(-W_ * .68, y0 - H_ * 1.45, W_ * .68, y0 - H_ * (.98 - .42 * E['tong'])), A(Color4f=col((.90, .45, .45))))
            if E['teeth'] > .05 and op > .12: 
                T = up.copy(); T[:, 1] -= .019 * E['teeth'] * min(1, op * 2.2) * (1 - .35 * np.abs(x)); c.drawPath(_path(np.r_[up + [0, .01], T[::-1]]), A(Color4f=col((1, .985, .97))))
            if E['teeth'] > .85: T = lo.copy(); T[:, 1] += .016 * min(1, op * 2) * (1 - .4 * np.abs(x)); c.drawPath(_path(np.r_[lo - [0, .01], T[::-1]]), A(Color4f=col((.97, .95, .94))))
            c.restore(); c.drawPath(_path(_strip(lo, .0030 * (1 - .5 * np.abs(x)))), A(Color4f=col(line, .9)))
        c.drawPath(_path(_strip(up, .0044 * (1 - .72 * np.abs(x) ** 3))), A(Color4f=col(line)))
        for sg in (0, -1): c.drawCircle(float(up[sg, 0]), float(up[sg, 1]), .0036, A(Color4f=col(line, .9)))
        q = lo[7:18] - [0, .022]; c.drawPath(_path(_strip(q, .0032 * np.sin(np.linspace(0, np.pi, len(q))))), A(Color4f=col(dark, .45)))
        if S['lipc'] is not None: c.drawPath(_path(np.r_[lo[3:22], (lo[3:22] - [0, .013])[::-1]]), A(Color4f=col(S['lipc'], .45)))


def _strip(C, w): return np.r_[_off(C, np.broadcast_to(w, (len(C),))), _off(C, -np.broadcast_to(w, (len(C),)))[::-1]]


def _soft(P, k=.25, n=9):
    """polyline with slightly rounded corners: keeps the knife-cut look"""
    P = np.asarray(P, float); out = [P[0]]
    for i in range(1, len(P) - 1):
        a = P[i] + (P[i - 1] - P[i]) * k; b = P[i] + (P[i + 1] - P[i]) * k; t = np.linspace(0, 1, n)[:, None]; out += list((1 - t) ** 2 * a + 2 * t * (1 - t) * P[i] + t * t * b)
    out.append(P[-1]); C = np.array(out); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; q = np.linspace(0, d[-1], 32); return np.stack([np.interp(q, d, C[:, 0]), np.interp(q, d, C[:, 1])], 1)
