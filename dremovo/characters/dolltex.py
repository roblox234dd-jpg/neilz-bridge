"""Paper-doll fabric layers: seams, folds, patterns drawn in metric body space and multiplied over cloth colour."""
import numpy as np, skia
from engine.face import col, _path, _strip, _soft
TW, TH, UW, UH = 1024, 1640, 1.25, 2.0


class Doll:
    def __init__(s, own=False):
        s.sf = skia.Surface(TW, TH); s.c = s.sf.getCanvas(); s.c.clear(skia.ColorWHITE)
        if own: s.c.scale(TW, TH)            # unwrapped skirt: u around, v down
        else: s.c.scale(TW / UW, -TH / UH); s.c.translate(UW / 2, -UH)
    def arr(s): return s.sf.toarray(colorType=skia.kRGBA_8888_ColorType)
    def P(s, c, a=1., w=0., blur=0., mul=True):
        p = skia.Paint(AntiAlias=True, Color4f=col(c, a), BlendMode=skia.BlendMode.kMultiply if mul else skia.BlendMode.kSrcOver)
        if w: p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(w); p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
        if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
        return p
    def line(s, pts, w=.0025, c=(.45, .38, .42), a=1., blur=0., mir=False, mul=True):
        for m in ((1, -1) if mir else (1,)): s.c.drawPath(_path(np.asarray(pts, float) * [m, 1], False), s.P(c, a, w, blur, mul))
    def poly(s, pts, c, a=1., blur=0., mir=False, mul=True):
        for m in ((1, -1) if mir else (1,)): s.c.drawPath(_path(np.asarray(pts, float) * [m, 1]), s.P(c, a, 0, blur, mul))
    def stitch(s, pts, c=(.98, .93, .8), w=.0018, mir=False, mul=False, d=(.007, .005)):
        for m in ((1, -1) if mir else (1,)): p = s.P(c, .9, w, 0, mul); p.setPathEffect(skia.DashPathEffect.Make(list(d), 0)); s.c.drawPath(_path(np.asarray(pts, float) * [m, 1], False), p)
    def fold(s, pts, w=.009, k=.75, mir=False):
        """brush fold: tapered dark stroke with a thin light edge"""
        for m in ((1, -1) if mir else (1,)):
            C = _soft(np.asarray(pts, float) * [m, 1], .4); t = np.linspace(0, 1, len(C)); q = w * np.sin(np.clip(t * 1.05 + .02, 0, 1) * np.pi) ** .7; s.c.drawPath(_path(_strip(C, q)), s.P((k, k * .95, k * 1.04 if k < .95 else 1), 1.))
    def folds(s, J, seed=0, n=5, k=.80, arms=True, legs=False, waist=True, w=1.):
        rs = np.random.RandomState(seed); r = lambda a: rs.uniform(-a, a)
        if arms:
            for S, m in (('L', 1), ('R', -1)):
                a, e, h = J['uarm' + S][:2], J['farm' + S][:2], J['hand' + S][:2]; d = (h - a) / np.linalg.norm(h - a); nn = np.array([-d[1], d[0]])
                for i in range(n): p = e + d * (-.05 + .10 * i / n) + nn * r(.015); s.fold([p - nn * .035 * m, p + d * .012 + nn * .0, p + nn * (.02 + r(.015)) * m - d * .012], .0055 * w, k)
                for i in range(4): p = a + d * (.02 + .02 * i); s.fold([p - nn * .05 * m + [0, -.03], p + nn * .01 + d * .03, p + nn * .035 * m + d * (.06 + r(.02))], .006 * w, k)
        if waist:
            y = J['spine'][1]
            for i in range(6): x = -.09 + .036 * i + r(.01); s.fold([(x * 1.15, y + .07 + r(.03)), (x + r(.012), y + .01), (x * .92 + r(.02), y - .05 + r(.02))], .0055 * w, k)
        if legs:
            for S, m in (('L', 1), ('R', -1)):
                x, y = J['shin' + S][:2]; X, Y = J['foot' + S][:2]; hx, hy = J['thigh' + S][:2]
                for i in range(4): q = y + .05 - .03 * i; s.fold([(x - .05, q + r(.01)), (x + r(.01), q - .012), (x + .03 + r(.02), q + .006)], .006 * w, k)
                for i in range(3): q = Y + .05 + .032 * i; s.fold([(X - .04, q), (X + .005, q - .012), (X + .04, q + r(.012))], .006 * w, k)
                for i in range(3): s.fold([(m * .012, hy + .0 - .012 * i), (hx * .8, hy - .035 - .02 * i), (hx + m * .05, hy - .03 - .03 * i)], .006 * w, k)
    def plaid(s, x0, x1, y0, y1, step, bands, own=False):
        """bands: list of (offset 0..1, width 0..1, colour, alpha) repeated in both directions"""
        c = s.c; c.save(); c.clipRect(skia.Rect.MakeLTRB(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))); asp = 1.
        sx, sy = step if np.ndim(step) else (step, step)
        for o, w, cc, a in bands:
            for i in range(int(abs(x1 - x0) / sx) + 2): x = min(x0, x1) + (i + o) * sx; c.drawRect(skia.Rect.MakeLTRB(x, min(y0, y1), x + w * sx, max(y0, y1)), s.P(cc, a))
            for i in range(int(abs(y1 - y0) / sy) + 2): y = min(y0, y1) + (i + o) * sy; c.drawRect(skia.Rect.MakeLTRB(min(x0, x1), y, max(x0, x1), y + w * sy), s.P(cc, a))
        c.restore()
    def knit(s, x0, x1, y0, y1, st=.012, k=.86, cable=()):
        for i in range(int((x1 - x0) / st)):
            x = x0 + i * st
            for j in range(int((y1 - y0) / (st * .8))): y = y0 + j * st * .8; s.c.drawLine(x, y + st * .35, x + st * .5, y, s.P((k, k * .97, k * .94), 1, st * .16)); s.c.drawLine(x + st, y + st * .35, x + st * .5, y, s.P((k, k * .97, k * .94), 1, st * .16))
        for cx in cable:
            t = np.linspace(y0, y1, 90)
            for ph in (0, np.pi): s.line(np.stack([cx + .013 * np.sin(t * 95 + ph), t], 1), .0062, (.74, .70, .68), 1.); s.line(np.stack([cx + .0155 * np.sin(t * 95 + ph) - .002, t], 1), .0018, (.55, .5, .5), .8)
    def creases(s, J, k=.80, arms=2, waist=2, knees=0, hem=0, crotch=0, w=1., seed=0):
        """few deliberate anime folds: wedges that start at a seam and die out"""
        rs = np.random.RandomState(seed); r = lambda a: rs.uniform(-a, a)
        def wedge(a, b, bend, q): a, b = np.array(a, float), np.array(b, float); d = b - a; nn = np.array([-d[1], d[0]]); m = (a + b) / 2 + nn * bend; t = np.linspace(0, 1, 16)[:, None]; C = (1 - t) ** 2 * a + 2 * t * (1 - t) * m + t ** 2 * b; e = np.linspace(0, 1, 16); s.c.drawPath(_path(_strip(C, q * w * (1 - e) ** .8 * np.minimum(1, .35 + e * 5))), s.P((k, k * .95, min(1, k * 1.05)), 1.))
        for S, m in (('L', 1), ('R', -1)):
            a, e, h = J['uarm' + S][:2], J['farm' + S][:2], J['hand' + S][:2]; d = (h - a) / np.linalg.norm(h - a); nn = np.array([-d[1], d[0]]) * m      # nn: upper side of the sleeve
            for i in range(arms): p = e + d * (-.018 + .030 * i) - nn * .045; wedge(p, p + nn * (.052 + r(.01)) + d * (.016 if i else -.016), .18, .0065)
            if arms: p = a - nn * .060 + d * .035; wedge(p, p + nn * .085 - d * .005, .15, .0075); p = h - d * .055 - nn * .04; wedge(p, p + nn * .05 + d * .012, .2, .0050)
            for i in range(waist): y = J['spine'][1] + .02 - .045 * i; wedge((m * .15, y + .020), (m * (.045 + r(.02)), y - .008), .12 * m, .0075)
            x, y = J['shin' + S][:2]; X, Y = J['foot' + S][:2]; hx, hy = J['thigh' + S][:2]
            for i in range(knees): wedge((x - m * .062, y + .030 - .040 * i), (x + m * (.018 + r(.012)), y + .022 - .032 * i), -.12 * m, .0065)
            for i in range(hem): wedge((X + (m if i % 2 else -m) * .060, Y + .050 + .038 * i), (X + (-m if i % 2 else m) * .012, Y + .034 + .038 * i), .15, .0070)
            for i in range(crotch): wedge((m * .004, hy - .035 - .012 * i), (hx + m * (.030 - .022 * i), hy - .012 - .050 * i), .12 * m, .0065)
