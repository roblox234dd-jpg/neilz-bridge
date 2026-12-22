"""Environment texture atlas (1024 px layers, gamma-2.0 colour). Everything is painted with skia + spectral noise."""
import numpy as np, cv2, skia
from .tex import fbm
N = 1024; NAMES = ['white', 'log', 'plank', 'shingle', 'road', 'litter', 'birch', 'bark', 'leafO', 'leafY', 'leafR', 'grass', 'stucco', 'rug', 'cloth', 'table', 'sign', 'letter', 'card', 'photo', 'clock', 'leaf', 'fir', 'paper', 'face_card', 'curtain']
ID = {n: i for i, n in enumerate(NAMES)}
F = {}
def nz_(b=4, s=0, beta=2.1, o=6):
    k = (b, s, beta, o)
    if k not in F: F[k] = fbm(N, o, s, beta, b)
    return F[k]
def rgba(c, a=None): c = np.clip(c, 0, 1); a = np.ones(c.shape[:2]) if a is None else a; return (np.dstack([c, a]) * 255).astype(np.uint8)
def mixc(a, b, t): return np.asarray(a) * (1 - t[..., None]) + np.asarray(b) * t[..., None]
def surf(bg=None): s = skia.Surface(N, N); c = s.getCanvas(); c.clear(skia.Color4f(*bg, 1) if bg is not None else skia.Color4f(0, 0, 0, 0)); return s, c
def arr(s): return s.toarray(colorType=skia.kRGBA_8888_ColorType).copy()
def P(c, a=1., w=0, blur=0, cap=True):
    p = skia.Paint(AntiAlias=True, Color4f=skia.Color4f(*[float(q) for q in c], float(a)))
    if w: p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(w); p.setStrokeCap(skia.Paint.kRound_Cap if cap else skia.Paint.kButt_Cap)
    if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def grain(sy=1, seed=5, stretch=14):
    """wood grain along u"""
    n = fbm(N, 7, seed, 1.5, 6); return cv2.resize(n[:, :N // stretch], (N, N), interpolation=cv2.INTER_CUBIC)


def boards(k, c0, c1, gap=6, seed=3, round_=False, dirt=.35):
    g = grain(seed=seed); im = mixc(c0, c1, np.clip(g * 1.6 - .3, 0, 1)); y = np.arange(N); h = N / k; i = (y // h).astype(int); rs = np.random.RandomState(seed); im *= (rs.uniform(.84, 1.12, k + 1)[i])[:, None, None]
    for b in range(k): im[int(b * h):int((b + 1) * h)] = np.roll(im[int(b * h):int((b + 1) * h)], rs.randint(N), 1)
    f = (y % h) / h; ed = np.minimum(f, 1 - f) * h
    if round_: im *= (.42 + .62 * np.sin(np.clip(f, 0, 1) * np.pi) ** .6)[:, None, None]
    im *= np.clip(ed / gap, .28, 1)[:, None, None]; im *= (1 - dirt * np.clip(nz_(3, seed + 9) * 1.8 - .7, 0, 1))[..., None]
    for _ in range(k * 2):  # knots
        x, yy = rs.randint(30, N - 30), int((rs.randint(k) + rs.uniform(.3, .7)) * h); r = rs.randint(6, 13); cv2.ellipse(im, (x, yy), (int(r * 1.9), r), 0, 0, 360, tuple(np.array(c0) * .55), -1, cv2.LINE_AA); cv2.ellipse(im, (x, yy), (int(r * 2.6), int(r * 1.5)), 0, 0, 360, tuple(np.array(c0) * .75), 2, cv2.LINE_AA)
    return rgba(im)


def shingle():
    im = np.zeros((N, N, 3)); rs = np.random.RandomState(1); rows, cols = 16, 14; h, w = N // rows, N / cols
    for r in range(rows):
        for c in range(-1, cols + 1): x0 = int(c * w + (r % 2) * w / 2); q = np.array([.30, .27, .29]) * rs.uniform(.75, 1.25) + rs.uniform(-.02, .02, 3); cv2.rectangle(im, (x0, r * h), (int(x0 + w - 3), (r + 1) * h), tuple(q), -1); cv2.rectangle(im, (x0, (r + 1) * h - 7), (int(x0 + w - 3), (r + 1) * h), tuple(q * .5), -1)
    m = np.clip(nz_(5, 21) * 2.6 - 1.15, 0, 1); im = im * (.75 + .5 * nz_(16, 8, 1.2)[..., None]); return rgba(mixc(im, [.34, .38, .20], m * .7))


def road():
    n = nz_(4, 31); f = nz_(24, 32, 1.1); x = np.linspace(0, 1, N); rut = np.exp(-((x - .30) / .075) ** 2) + np.exp(-((x - .70) / .075) ** 2); h = np.clip(.62 + (n - .5) * 1.0 + (f - .5) * .35 - rut[None] * .36, 0, 1); c = mixc([.30, .235, .185], [.52, .43, .34], h) * (.80 + .4 * f[..., None]); im = c.copy(); rs = np.random.RandomState(4)
    for _ in range(900): p = (rs.randint(N), rs.randint(N)); r = rs.randint(2, 7); q = np.array([.50, .46, .43]) * rs.uniform(.6, 1.15); cv2.ellipse(im, p, (r, max(1, int(r * .7))), rs.randint(180), 0, 360, tuple(q), -1, cv2.LINE_AA)
    return rgba(im, h)


def leafpath(k, r):
    """k: 0 birch/oval, 1 maple"""
    p = skia.Path()
    if k == 0: p.moveTo(0, -r); p.cubicTo(r * .75, -r * .5, r * .6, r * .5, 0, r); p.cubicTo(-r * .6, r * .5, -r * .75, -r * .5, 0, -r)
    else:
        a = np.radians([-90, -68, -52, -38, -18, 0, 14, 34, 62, 90, 118, 146, 166, 180, 198, 218, 232, 248]); q = np.array([1, .52, .62, .42, .92, .50, .55, .36, .44, .30, .44, .36, .55, .50, .92, .42, .62, .52]) * r; p.moveTo(float(np.cos(a[0]) * q[0]), float(np.sin(a[0]) * q[0])); [p.lineTo(float(np.cos(b) * t), float(np.sin(b) * t)) for b, t in zip(a[1:], q[1:])]; p.close()
    return p


def foliage(cols, seed, k, n=230, r=(34, 58)):
    s, c = surf(); rs = np.random.RandomState(seed)
    for i in range(n):
        a = rs.uniform(0, 6.283); d = rs.rand() ** .55 * 430; x, y = N / 2 + np.cos(a) * d, N / 2 + np.sin(a) * d * .94; t = i / n; q = np.array(cols[rs.randint(len(cols))]) * (.55 + .5 * t) * rs.uniform(.86, 1.1); c.save(); c.translate(x, y); c.rotate(rs.uniform(0, 360)); c.scale(1, rs.uniform(.55, 1)); L = leafpath(k, rs.uniform(*r)); c.drawPath(L, P(np.clip(q, 0, 1))); c.drawLine(0, -r[0] * .7, 0, r[0] * .8, P(np.clip(q * .72, 0, 1), .8, 3)); c.restore()
    a = arr(s); m = a[..., 3] > 0; bg = np.array([c_ for c_ in cols]).mean(0) * .8 * 255; a[~m, :3] = bg.astype(np.uint8); return a


def grass():
    s, c = surf(); rs = np.random.RandomState(6)
    for i in range(130):
        x = rs.normal(N / 2, 190); h = rs.uniform(300, 900) * np.exp(-((x - N / 2) / 330) ** 2); b = rs.uniform(-150, 150); q = np.array([[.55, .50, .24], [.42, .44, .20], [.66, .56, .30], [.36, .38, .19]][rs.randint(4)]) * rs.uniform(.75, 1.15); w = rs.uniform(7, 15); p = skia.Path(); p.moveTo(x - w, N); p.quadTo(x + b * .15, N - h * .55, x + b, N - h); p.quadTo(x + b * .25, N - h * .5, x + w, N); p.close(); c.drawPath(p, P(np.clip(q, 0, 1)))
    a = arr(s); a[a[..., 3] == 0, :3] = (120, 112, 55); return a


def litter():
    n = nz_(5, 41); im = rgba(mixc([.20, .19, .10], [.36, .33, .17], np.clip(n * 1.5 - .2, 0, 1)) * (.7 + .6 * nz_(30, 43, 1.)[..., None])); s = skia.Surface(N, N); c = s.getCanvas(); c.drawImage(skia.Image.fromarray(im, colorType=skia.kRGBA_8888_ColorType), 0, 0); rs = np.random.RandomState(2); C = [[.80, .46, .14], [.88, .66, .20], [.62, .24, .12], [.50, .34, .18], [.72, .55, .26]]
    for i in range(1500):
        x, y = rs.uniform(0, N, 2); q = np.array(C[rs.randint(5)]) * rs.uniform(.45, 1.); c.save(); c.translate(x, y); c.rotate(rs.uniform(0, 360)); c.scale(1, rs.uniform(.5, 1)); c.drawPath(leafpath(rs.randint(2), rs.uniform(11, 21)), P(q)); c.restore()
    return arr(s)


def bark(birch):
    g = grain(seed=12, stretch=5); g = g.T
    if birch:
        im = np.ones((N, N, 3)) * [.86, .84, .80] * (.86 + .2 * nz_(6, 51)[..., None]); rs = np.random.RandomState(3)
        for _ in range(150): x, y = rs.randint(N), rs.randint(N); w = int(rs.exponential(46)) + 10; cv2.ellipse(im, (x, y), (w, rs.randint(3, 9)), 0, 0, 360, (.13, .12, .12), -1, cv2.LINE_AA)
        return rgba(im)
    return rgba(mixc([.16, .12, .10], [.40, .32, .26], np.clip(g * 1.7 - .35, 0, 1)))


def fir():
    s, c = surf(); rs = np.random.RandomState(8)
    for j in range(34):
        t = j / 33; y = 40 + t * 960; w = 30 + 430 * t ** .9
        for sg in (-1, 1):
            for i in range(7): x1 = 512 + sg * w * rs.uniform(.5, 1.05); q = np.array([.13, .20, .17]) * rs.uniform(.6, 1.35); p = skia.Path(); p.moveTo(512, y - 26); p.quadTo((512 + x1) / 2, y - 8, x1, y + rs.uniform(18, 60)); p.quadTo((512 + x1) / 2, y + 26, 512, y + 22); p.close(); c.drawPath(p, P(q))
    a = arr(s); a[a[..., 3] == 0, :3] = (32, 50, 44); return a


def font(sz, bold=True, fam=None):
    m = skia.FontMgr()
    for f in ([fam] if fam else []) + ['DejaVu Serif', 'Liberation Serif', 'DejaVu Sans']:
        t = m.matchFamilyStyle(f, skia.FontStyle.Bold() if bold else skia.FontStyle.Normal())
        if t and t.unicharToGlyph(ord('Д')): return skia.Font(t, sz)
    return skia.Font(None, sz)


def text(c, s, x, y, f, p, center=True): w = f.measureText(s); c.drawString(s, x - (w / 2 if center else 0), y, f, p)


def eight_path():
    t = np.linspace(0, 1, 160); a = np.pi * .5 - t * 2 * np.pi; return np.stack([1590 + 82 * np.sin(2 * a), 690 - 122 * np.sin(a)], 1)


def sign(prog=1.):
    """2:1 board: old text, a crossed-out seven, and the eight at `prog` (0..1) of its brush stroke"""
    s = skia.Surface(N, N); c = s.getCanvas(); c.drawImage(skia.Image.fromarray(SIGN_BG, colorType=skia.kRGBA_8888_ColorType), 0, 0); c.scale(.5, 1); w = (.94, .92, .86); text(c, 'ДРЁМОВО', 1024, 400, font(300), P(w, .93)); c.drawLine(260, 474, 1790, 474, P(w, .8, 8)); text(c, 'Жителей:', 690, 762, font(180), P(w, .9)); text(c, '7', 1330, 762, font(210), P(w, .45))
    for i in range(3): c.drawLine(1240, 760 - i * 34, 1430, 610 + i * 30, P((.62, .14, .10), .92, 15))
    if prog > 0:
        E = eight_path(); n = max(2, int(len(E) * min(prog, 1)))
        for off, al in ((0, 1.), (11, .75), (-11, .75), (19, .4), (-19, .4)):
            p = skia.Path(); q = E[:n] + [off * .7, off * .5]; p.moveTo(*map(float, q[0])); [p.lineTo(*map(float, z)) for z in q[1:]]; c.drawPath(p, P((1., .98, .93), al, 26 if abs(off) < 12 else 10))
        for i, (k, l) in enumerate(((.30, 110), (.52, 170), (.78, 90))):
            if prog > k: x, y = E[int(k * 159)]; d = l * min(1, (prog - k) * 1.6); c.drawLine(float(x), float(y), float(x), float(y + d), P((1, .98, .93), 1, 11)); c.drawCircle(float(x), float(y + d), 10, P((1, .98, .93)))
    return arr(s)


def letter(k=0):
    s, c = surf((.90, .85, .72)); [c.drawRect(skia.Rect.MakeXYWH(0, i * 64, N, 1.5), P((.55, .5, .42), .25)) for i in range(16)]; f = font(68, False, 'DejaVu Serif'); f.setSkewX(-.28); p = P((.15, .14, .30), .95); T = ['Приезжай.', 'Дом в Дрёмово', 'теперь твой.', '', 'Ключ под', 'половицей.', '', '            — Д.']
    for i, l in enumerate(T): text(c, l, 110, 128 + i * 78 + 12 * (i == 7), f, p, False)
    a = arr(s).astype(float); a[..., :3] *= (.80 + .32 * nz_(4, 61)[..., None]); return np.clip(a, 0, 255).astype(np.uint8)


def card():
    s, c = surf((.16, .10, .14)); c.drawRect(skia.Rect.MakeLTRB(40, 40, 984, 984), P((.78, .62, .34), 1, 12))
    for i in range(-10, 11):
        for sg in (1, -1): c.drawLine(512 + i * 90 - 470 * sg, 60, 512 + i * 90 + 470 * sg, 964, P((.78, .62, .34), .25, 5))
    c.drawOval(skia.Rect.MakeLTRB(250, 330, 774, 694), P((.12, .07, .10))); c.drawOval(skia.Rect.MakeLTRB(250, 330, 774, 694), P((.85, .70, .40), 1, 14)); p = skia.Path(); p.moveTo(290, 512); p.quadTo(512, 690, 734, 512); c.drawPath(p, P((.85, .70, .40), 1, 16)); [c.drawLine(float(512 + 200 * np.sin(q)), float(590 + 20 * np.cos(q)), float(512 + 260 * np.sin(q)), float(655 + 40 * np.cos(q)), P((.85, .7, .4), 1, 12)) for q in np.linspace(-1, 1, 7)]; return arr(s)


def photo():
    """ten-year-old picture: seven children in front of the house. Their hair says who they are; one face is scratched out"""
    s, c = surf((.66, .59, .47)); rs = np.random.RandomState(5); c.drawRect(skia.Rect.MakeLTRB(0, 640, N, N), P((.47, .41, .31))); d, l = (.27, .21, .15), (.83, .74, .60)
    c.drawPath(skia.Path().addPoly([skia.Point(300, 330), skia.Point(512, 150), skia.Point(724, 330)], True), P((.40, .33, .25))); c.drawRect(skia.Rect.MakeLTRB(330, 330, 694, 660), P((.50, .43, .33)))
    for x in (400, 512, 624): c.drawRect(skia.Rect.MakeXYWH(x - 34, 400, 68, 92), P((.80, .72, .56))); c.drawLine(x, 400, x, 492, P(d, .8, 6)); c.drawLine(x - 34, 440, x + 34, 440, P(d, .8, 6))
    for x, h in ((70, 470), (180, 400), (850, 430), (965, 500)): [c.drawPath(skia.Path().addPoly([skia.Point(x - 70 + k * 12, 660 - k * h * .26), skia.Point(x, 660 - h * .42 - k * h * .26), skia.Point(x + 70 - k * 12, 660 - k * h * .26)], True), P((.42, .36, .27), .9)) for k in range(3)]
    K = [('buns', 118, 690), ('tall', 252, 610), ('beanie', 385, 735), ('long', 512, 670), ('fringe', 640, 640), ('braid', 770, 655), ('curtain', 902, 625)]
    for i, (k, x, y) in enumerate(K):
        t = np.array([.36, .30, .23]) * rs.uniform(.75, 1.45); R_ = 47; H = P(np.array(d) * rs.uniform(.8, 1.5)); c.drawLine(x - 17, y + 205, x - 17, 985, P(np.array(d) * 1.2, 1, 23)); c.drawLine(x + 17, y + 205, x + 17, 985, P(np.array(d) * 1.2, 1, 23)); w = 78 if k in ('long', 'braid', 'buns') else 54
        c.drawPath(skia.Path().addPoly([skia.Point(x - 34, y + 48), skia.Point(x + 34, y + 48), skia.Point(x + w, y + 230), skia.Point(x - w, y + 230)], True), P(t)); c.drawLine(x - 36, y + 66, x - 62, y + 175, P(t * .9, 1, 24)); c.drawLine(x + 36, y + 66, x + 62, y + 175, P(t * .9, 1, 24)); c.drawCircle(x - 63, y + 184, 13, P(l)); c.drawCircle(x + 63, y + 184, 13, P(l))
        if k == 'long': c.drawRoundRect(skia.Rect.MakeXYWH(x - 58, y - 48, 116, 190), 50, 50, H)
        if k == 'buns': c.drawCircle(x - 38, y - 44, 24, H); c.drawCircle(x + 38, y - 44, 24, H)
        c.drawCircle(x, y, R_, P(l)); c.drawPath(skia.Path().addArc(skia.Rect.MakeXYWH(x - R_ - 4, y - R_ - 6, 2 * R_ + 8, 2 * R_ + 6), 180, 180), H)
        if k in ('tall',): [c.drawPath(skia.Path().addPoly([skia.Point(x - 48 + j * 16, y - 30), skia.Point(x - 42 + j * 16, y - 74), skia.Point(x - 28 + j * 16, y - 34)], True), H) for j in range(5)]
        if k in ('fringe', 'buns', 'long', 'braid'): [c.drawPath(skia.Path().addPoly([skia.Point(x - 46 + j * 18, y - 10), skia.Point(x - 26 + j * 18, y - 10), skia.Point(x - 37 + j * 18, y + 12)], True), H) for j in range(5)]
        if k == 'curtain': c.drawLine(x - 42, y - 8, x - 44, y + 30, P(np.array(d) * 1.2, 1, 14)); c.drawLine(x + 42, y - 8, x + 44, y + 30, P(np.array(d) * 1.2, 1, 14))
        if k == 'beanie': c.drawRoundRect(skia.Rect.MakeXYWH(x - 54, y - 24, 108, 24), 10, 10, P((.62, .54, .40))); c.drawCircle(x, y - 60, 15, P(l))
        if k == 'braid': [c.drawCircle(x + 44 + (j % 2) * 5, y + 22 + j * 19, 13, H) for j in range(6)]
        if k != 'long':
            for sg in (-1, 1): c.drawCircle(x + sg * 17, y + 9, 5.5, P((.13, .09, .07)))
            c.drawPath(skia.Path().addArc(skia.Rect.MakeXYWH(x - 15, y + 12, 30, 20), 20, 140), P((.30, .16, .12), 1, 4))
            if k in ('beanie', 'curtain'): [c.drawCircle(x + sg * 17, y + 9, 14, P((.2, .15, .1), 1, 3.5)) for sg in (-1, 1)]
        else: [c.drawLine(x - 54 + rs.uniform(-6, 26), y - 40 + rs.uniform(0, 70), x + 54 - rs.uniform(-6, 26), y - 36 + rs.uniform(0, 80), P((.90, .85, .74), .95, rs.uniform(4, 9))) for j in range(17)]
    a = arr(s).astype(float); a[..., :3] *= (.84 + .26 * nz_(6, 71)[..., None]); g = np.hypot(*(np.mgrid[0:N, 0:N] / N - .5)); a[..., :3] *= np.clip(1.18 - g * .75, .5, 1.1)[..., None]; return np.clip(a, 0, 255).astype(np.uint8)


def clock():
    s, c = surf((.90, .87, .78)); [text(c, t, 512 + 390 * np.sin(q), 548 - 390 * np.cos(q), font(92), P((.14, .1, .1))) for t, q in zip('XII I II III IV V VI VII VIII IX X XI'.split(), np.arange(12) * np.pi / 6)]; c.drawCircle(512, 512, 500, P((.3, .2, .12), 1, 20)); return arr(s)


def rug():
    s, c = surf((.42, .12, .11)); C = [(.80, .62, .30), (.20, .16, .22), (.70, .28, .18), (.30, .38, .30)]
    for i, r in enumerate(range(500, 40, -46)): c.drawCircle(512, 512, r, P(C[i % 4], 1)); [c.drawCircle(float(512 + (r - 22) * np.cos(q)), float(512 + (r - 22) * np.sin(q)), 9, P(C[(i + 1) % 4])) for q in np.linspace(0, 6.283, max(8, r // 9), endpoint=False)]
    a = arr(s).astype(float); a[..., :3] *= (.72 + .5 * nz_(40, 81, .8)[..., None]); return np.clip(a, 0, 255).astype(np.uint8)


def cloth():
    s, c = surf((.88, .84, .76)); red = (.66, .16, .14)
    for i in range(16):
        q = i / 16 * 360; c.save(); c.translate(512, 512); c.rotate(q)
        for y, r in ((-455, 15), (-425, 9), (-395, 13)): c.drawPath(leafpath(0, r), P(red)) if r != 9 else c.drawCircle(0, y, 5, P(red)); 
        for dx in (-34, 0, 34): c.save(); c.translate(dx, -430); c.rotate(45); c.drawRect(skia.Rect.MakeXYWH(-9, -9, 18, 18), P(red)); c.restore()
        c.restore()
    for r in (490, 372): c.drawCircle(512, 512, r, P(red, 1, 7))
    a = arr(s).astype(float); a[..., :3] *= (.86 + .22 * nz_(5, 91)[..., None]); return np.clip(a, 0, 255).astype(np.uint8)


def oneleaf(k=1, col=(.93, .55, .16)): s, c = surf(); c.translate(512, 540); c.drawPath(leafpath(k, 460), P(col)); [c.drawLine(0, 330, float(300 * np.sin(a)), float(-320 * np.cos(a)), P(np.array(col) * .7, 1, 14)) for a in (-.9, 0, .9)]; a = arr(s); a[a[..., 3] == 0, :3] = (np.array(col) * 255).astype(np.uint8); return a


def curtain():
    s, c = surf((.86, .82, .74)); [c.drawCircle(64 + 128 * (i % 8), 64 + 128 * (i // 8) + 0, 15, P((.70, .22, .18))) for i in range(64)]; return arr(s)


def build():
    global SIGN_BG
    L = [None] * len(NAMES); w = np.ones((N, N, 3)) * (.90 + .14 * nz_(12, 7, 1.4)[..., None]); L[0] = rgba(w * .96); SIGN_BG = boards(5, [.13, .22, .26], [.24, .36, .40], 5, 17, dirt=.5)
    f = dict(log=lambda: boards(6, [.30, .22, .16], [.56, .44, .33], 14, 3, True), plank=lambda: boards(8, [.60, .58, .55], [.92, .90, .86], 5, 9), shingle=shingle, road=road, litter=litter, birch=lambda: bark(1), bark=lambda: bark(0), leafO=lambda: foliage([[.93, .50, .13], [.86, .38, .10], [.96, .64, .20]], 1, 1), leafY=lambda: foliage([[.96, .78, .22], [.90, .66, .16], [.80, .74, .26]], 2, 0, 330, (24, 42)), leafR=lambda: foliage([[.74, .20, .12], [.86, .30, .14], [.58, .13, .12]], 3, 1), grass=grass, stucco=lambda: rgba(np.ones((N, N, 3)) * [.88, .86, .82] * (.78 + .3 * nz_(3, 14)[..., None])), rug=rug, cloth=cloth, table=lambda: boards(7, [.36, .22, .13], [.62, .42, .26], 4, 27), sign=sign, letter=letter, card=card, photo=photo, clock=clock, leaf=oneleaf, fir=fir, paper=lambda: rgba(np.ones((N, N, 3)) * [.90, .85, .74] * (.85 + .25 * nz_(4, 15)[..., None])), face_card=lambda: rgba(np.ones((N, N, 3)) * [.93, .90, .82]), curtain=curtain)
    for k, v in f.items(): L[ID[k]] = v()
    return L


def sky(kind):
    """lat-long upper half; v = sqrt(elevation)"""
    h, w = 512, 2048; v = (np.linspace(0, 1, h) ** 2)[:, None]; a, b = nz_(3, 101), nz_(5, 102); n = np.tile(cv2.resize(a, (1024, 512)), (1, 2)); m = np.tile(cv2.resize(b, (1024, 512)), (1, 2)); q = np.clip(n * .65 + m * .45, 0, 1)
    if kind == 'day': c = mixc([.80, .81, .82], [.52, .58, .66], np.clip(v * 1.5, 0, 1) * np.ones((h, w))); c = mixc(c, [.90, .90, .89], np.clip(q * 2.4 - .95, 0, 1) * .75); c = mixc(c, [.46, .50, .57], np.clip(.62 - q * 1.25, 0, 1) * .8)
    elif kind == 'sunset': t = np.clip(v * 2.2, 0, 1) * np.ones((h, w)); c = mixc([.98, .56, .26], [.62, .30, .42], np.clip(t * 2, 0, 1)); c = mixc(c, [.20, .20, .40], np.clip(t * 1.6 - .55, 0, 1)); k = np.clip(q * 2.6 - 1.05, 0, 1); c = mixc(c, mixc([1., .66, .36], [.55, .28, .40], t), k * .8)
    else:
        c = mixc([.16, .19, .30], [.045, .06, .13], np.clip(v * 2, 0, 1) * np.ones((h, w))); rs = np.random.RandomState(1); [cv2.circle(c, (rs.randint(w), rs.randint(h)), 1, (float(z),) * 3, -1, cv2.LINE_AA) for z in rs.uniform(.2, .9, 900)]; k = np.clip(q * 2.4 - 1.0, 0, 1); c = mixc(c, [.13, .15, .24], k * .85); cv2.circle(c, (560, 330), 15, (.98, .95, .84), -1, cv2.LINE_AA)
    return (np.clip(c, 0, 1) * 255).astype(np.uint8)
