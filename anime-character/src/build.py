"""Builds the character: geometry, skeleton, blink/brow morphs, idle animation -> .glb .fbx .blend
Run: python build.py    (needs the `bpy` and `scipy` wheels; textures.mjs and hair_texture.py first)
Units are metres, front is -Y, +X is the character's left."""
import os, sys, math, numpy as np, bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import *
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); TEX = os.path.join(ROOT, 'textures')
rad = np.radians; CH = 1.350                      # zero of the head's own height scale
HS = 1.06                        # head size relative to the body
HC = np.array([0, .005, CH+.135])                 # centre of the skull
parts = []
def new(name, mat): p = Part(name, mat); parts.append(p); return p
one = lambda b: {b: 1.}
def mixw(*bs):
    """[(bone, z_low, z_high)...] top to bottom chain blended by height."""
    def f(V):
        z = V[:, 2]; out = {}; rest = np.ones(len(V))
        for b, a, c in bs[:-1]: w = sstep(z, a, c)*rest; out[b] = out.get(b, 0)+w; rest = rest-w
        out[bs[-1][0]] = rest; return out
    return f
torso_w = mixw(('neck', 1.325, 1.40), ('chest', 1.05, 1.16), ('spine', .93, 1.03), ('hips',))

# ------------------------------------------------------------------ head
H = keys([ # zf    zb     yf      yb     w     n
 [.0002, .0030, -.0665, -.0555, .0030, 2], [.0010, .0070, -.0705, -.0420, .0125, 2], [.0050, .0190, -.0745, -.0150, .0262, 2],
 [.0135, .0330, -.0768, .0130, .0402, 2], [.0270, .0470, -.0785, .0370, .0548, 2.08], [.0430, .0610, -.0803, .0590, .0672, 2.15],
 [.0620, .0770, -.0822, .0770, .0757, 2.22], [.0820, .0930, -.0828, .0890, .0800, 2.32], [.1020, .1080, -.0826, .0955, .0818, 2.36],
 [.1220, .1240, -.0848, .0990, .0822, 2.3], [.1450, .1450, -.0866, .1000, .0810, 2.2], [.1680, .1680, -.0840, .0960, .0762, 2.1],
 [.1900, .1900, -.0752, .0860, .0680, 2], [.2100, .2100, -.0595, .0700, .0545, 2], [.2260, .2260, -.0380, .0480, .0365, 2],
 [.2360, .2360, -.0160, .0250, .0190, 2], [.2392, .2392, -.0020, .0110, .0060, 2]], 50)[::-1]
nh = 81; uu = np.linspace(-np.pi, np.pi, nh); phi = uu-.5*np.sin(uu)
P = loft(H, phi); P[..., 2] += CH
x, y, z = P[..., 0], P[..., 1], P[..., 2]-CH; fr = sstep(-y, .02, .06)
g = lambda a, c, s: np.exp(-((a-c)/s)**2)
zz = np.where(z > .0605, g(z, .0605, .0165), g(z, .0605, .0058))
y -= fr*.0098*g(x, 0, .0068)*zz                                             # nose
y += fr*.0042*(g(x, .034, .021)+g(x, -.034, .021))*g(z, .098, .017)          # eye sockets
y -= fr*.0016*g(x, 0, .015)*g(z, .038, .009); y += fr*.0014*g(x, 0, .016)*g(z, .0255, .006)
P[..., 0] += np.sign(x)*fr*.0022*g(abs(x), .055, .02)*g(z, .058, .02)        # cheeks
UVf = lambda V: np.stack([.5+V[..., 0]/.24, (V[..., 2]-CH+.02)/.28], -1); hUV = UVf(P)
sq = P[..., 2]-CH; P[..., 2] = CH+np.where(sq < .0985, .0985-(.0985-sq)*.865, sq)      # shorten below the eyes, texture follows
body = new('Body', 'skin')
tube(body, P, hUV, one('head'))
headV, headF = body.V[0], list(body.F); HB = bvh(headV, headF)
PLAIN = np.array([.06, .94]); plain = lambda V: np.broadcast_to(PLAIN, V.shape[:-1]+(2,)).copy()
# neck
nk = keys([[.030, CH+.075, .026, .030], [.024, CH+.020, .0375, .040], [.017, CH-.030, .0395, .041], [.014, CH-.065, .046, .046], [.012, CH-.095, .066, .052]], 16)
R, a = sweep(np.c_[nk[:, 0]*0, nk[:, 0], nk[:, 1]], nk[:, 2], 28, ry=nk[:, 3]); tube(body, R, plain(R), mixw(('head', CH-.02, CH+.05), ('neck', 1.28, 1.33), ('chest',)))
# simple ears (mostly under the hair)
for s in (-1, 1):
    pr = np.linspace(0, 1, 9); C = np.c_[s*(.0765+.006*np.sin(pr*np.pi)), .012+.006*pr, CH+.070+.052*pr]
    R, a = sweep(C, .0045+.0115*np.sin(np.pi*(pr*.86+.10))**.8, 14, up=(s, 0, 0), ry=.0045+.004*np.sin(np.pi*pr)); tube(body, R, plain(R), one('head'))

def Pd(d, off):
    d = nrm(np.asarray(d, float))
    for e in (0, 1e-4, -1e-4, 1e-3, -1e-3):      # nudge rays that slip exactly between two faces
        h = HB.ray_cast(Vector(HC), Vector(nrm(d+[e, e*.7, e*.3])))
        if h[0]: return np.array(h[0])+d*off
    raise RuntimeError(f'no skull hit for {d}')
def dirv(az, el): az, el = rad(az), rad(el); return np.array([np.sin(az)*np.cos(el), -np.cos(az)*np.cos(el), np.sin(el)])
sh = lambda az, el, off: Pd(dirv(az, el), off)
def out(C): d = C-HC; d[..., 2] = np.maximum(d[..., 2], 0)+.012; return nrm(d)

# ------------------------------------------------------------------ face decals
K, KZ, ZE = .00041, .00049, .0965; A = 2048/1502/2048
fx = lambda cx: (cx/4-187.75)*K
fz = lambda cy: CH+ZE+(568-cy)/4*KZ
def head_y(x, z): return cast_y(HB, np.asarray(x), np.asarray(z))[0]
facep = new('Face', 'face')
sepf = PchipInterpolator([20, 130, 222, 350, 480, 580, 612], [425, 429, 431, 420.5, 438, 497, 505])      # between crease and lashes
def decal(cx0, cx1, cy0, cy1, dy, lift, mirror, nx=26, ny=12, blink=None, dz=0., browmove=0., split=False):
    cx, cy = np.meshgrid(np.linspace(cx0, cx1, nx), np.linspace(cy0, cy1, ny)); c0 = cx.copy()
    if split:
        sp = sepf(cx[0]); cy[0] = np.minimum(cy0, sp-48); cy[1] = sp-24; cy[2] = sp-.6; q_ = np.linspace(0, 1, ny-3)[:, None]; cy[3:] = (sp+.6)*(1-q_)+cy1*q_
    def place(cy_, dz_=0.):
        X = fx(1502-c0 if mirror else c0); Z = fz(cy_)+dz+dz_; return np.stack([X, head_y(X, Z)-lift, Z], -1).reshape(-1, 3)
    V = place(cy); u = (1502-c0 if mirror else c0)*A; v = 1-(cy+dy)*A; m = {}
    if blink is not None: m['Blink'] = place(blink(cx, cy))-V
    if browmove: m['BrowsUp'] = place(cy, browmove)-V
    F = [tuple(q) for q in grid_faces(ny, nx)]; facep.add(V, F, np.stack([u, v], -1), one('head'), (0, -1, 0), m)
closed = lambda cx: 664-58*((cx-320)/260)**2
lashc = lambda cx: 458+70*((np.clip(cx, 60, 590)-330)/265)**2
for mir in (False, True): decal(130, 600, 440, 700, -370, .0007, mir, blink=lambda cx, cy: closed(cx)+6+(cy-570)*.01)
for mir in (False, True): decal(20, 612, 384, 646, -10, .0015, mir, 40, 17, split=True, blink=lambda cx, cy: np.where(cy < sepf(cx), cy+.55*(closed(cx)-lashc(cx)), closed(cx)+(cy-lashc(cx))*np.where(cy > lashc(cx), .28, .8)))
for mir in (False, True): decal(25, 645, 45, 250, 700, .0011, mir, 24, 8, dz=-.0150, browmove=.0045, blink=lambda cx, cy: cy+22)

# ------------------------------------------------------------------ hair
HU = lambda i: (i*.137) % .40          # texture column inside the bangs half
HL = lambda i: .5+(i*.173) % .38       # ... and inside the long half
hair = new('HairBase', 'hair'); wh = one('head')
# scalp: combed towards the ponytail root
Rd = dirv(180, 40); E1 = nrm(np.array([0, 0, 1.])-Rd*Rd[2]); E2 = np.cross(E1, Rd)
azk = np.array([0, 25, 50, 70, 88, 105, 130, 155, 180.]); elk = np.array([36, 35, 26, 8, -2, -20, -36, -41, -43.]); hl = PchipInterpolator(azk, elk)
nps, nr = 130, 26; ps = np.linspace(0, 2*np.pi, nps+1); V = np.zeros((nr, nps+1, 3)); UV = np.zeros((nr, nps+1, 2))
for j, q in enumerate(ps):
    e = math.cos(q)*E1+math.sin(q)*E2; rm = .3
    while rm < 3.0:
        d = math.cos(rm)*Rd+math.sin(rm)*e; az = np.degrees(math.atan2(abs(d[0]), -d[1])); el = np.degrees(math.asin(np.clip(d[2], -1, 1)))
        if el < hl(az): break
        rm += .01
    for i in range(nr):
        t = i/(nr-1); r = .02+(rm-.02)*t; d = math.cos(r)*Rd+math.sin(r)*e
        ridge = abs(math.sin(q*13+.5*math.sin(3*q)))**.55
        env = float(sstep(t, .05, .3)*(1-sstep(t, .86, 1)))
        off = .0025+.0095*float(1-sstep(t, .8, 1.0))+.0034*ridge*env+.010*float(1-sstep(t, 0, .22))+.013*float(sstep(math.asin(np.clip(d[2], -1, 1)), .80, 1.25))
        V[i, j] = Pd(d, off); UV[i, j] = [.5+.499*j/nps, 1-(.10+.75*t)]
hair.add(V, [tuple(f) for f in grid_faces(nr, nps+1)], UV, wh, 'vol')
base_hair, hair = hair, new('HairFront', 'hair')
# bangs
fr_w = [(0, .005), (.18, .0135), (.45, .0175), (.66, .0140), (.85, .0070), (1, .0004)]; fr_t = [(0, .003), (.3, .0075), (.7, .006), (1, .0006)]
sc = lambda tab, k: [(a, b*k) for a, b in tab]
bang = [(-54, -16, 5, .95), (-43, -10, 6, 1.0), (-33, -14, 7, .90), (-17, -12, 9, 1.12), (-4, -15, 9, 1.05), (5, -9, 9, .85), (14, -14, 10, 1.0), (25, -10, 11, 1.05), (36, -6, 11, 1.0), (47, -3, 9, 1.05), (57, -12, 4, .9)]
for i, (az, el, sw, k) in enumerate(bang):
    pts = [sh(az*.20, 69, .010), sh(az*.42, 56, .021), sh(az*.72, 36, .0225), sh(az*.93, 14, .0185), sh(az+sw*.3, -1, .0150), sh(az+sw, el, .0125)]
    lock(hair, pts, sc(fr_w, k), fr_t, out, HU(i), .10, 20, wh, crease=.12)
for i, az in enumerate((-48, -36, -24, -10, 3, 16, 28, 40, 50)):
    pts = [sh(az*.3, 66, .008), sh(az*.6, 48, .012), sh(az*.9, 24, .012), sh(az, 12, .010), sh(az+6, 3+3*(i % 2), .009)]
    lock(hair, pts, sc(fr_w, .86), sc(fr_t, .7), out, HU(i+20), .08, 18, wh)
# the two big wings that frame the face
wg_t = [(0, .004), (.25, .011), (.6, .010), (.85, .006), (1, .0006)]
for s in (-1, 1):
    W = [([(1, 71, .013), (12, 67, .033), (32, 54, .037), (50, 33, .031), (60, 9, .025), (65, -14, .019), (60, -30, .016), (51, -41, .0135)], .0215),
         ([(2, 74, .012), (22, 71, .032), (50, 54, .035), (68, 30, .030), (77, 5, .0245), (80, -18, .019), (74, -38, .0145), (66, -48, .012)], .0235),
         ([(4, 78, .011), (44, 76, .028), (76, 54, .031), (89, 28, .027), (96, 3, .022), (97, -18, .017), (91, -38, .012)], .0245),
         ([(8, 82, .010), (80, 78, .022), (104, 54, .024), (110, 28, .0215), (113, 6, .018), (113, -14, .013), (107, -30, .009)], .0235)]
    for i, (k, w) in enumerate(W):
        lock(hair, [sh(s*a_, e, o) for a_, e, o in k], [(0, w*.35), (.18, w*.85), (.45, w), (.72, w*.82), (.9, w*.36), (1, .0005)], wg_t, out, HU(i*3+(s > 0)*5+2), .11, 26, wh, crease=.10)
    # small tips that break up the wing ends
    lock(hair, [sh(s*70, 20, .024), sh(s*73, 0, .023), sh(s*75, -20, .019), sh(s*66, -44, .015)], [(0, .004), (.5, .0095), (1, .0004)], sc(fr_t, .8), out, HU(31), .05, 18, wh)
    lock(hair, [sh(s*88, 14, .024), sh(s*90, -8, .021), sh(s*90, -28, .017), sh(s*80, -50, .014)], [(0, .004), (.5, .0100), (1, .0004)], sc(fr_t, .8), out, HU(33), .05, 18, wh)
    # fly-aways, only on the wearer's right as drawn
    if s < 0:
        for k_, (da, o_, e_) in enumerate(((0, .0365, -34), (9, .0345, -16))):
            lock(hair, [sh(s*(26+da), 70, .032), sh(s*(60+da), 46, o_), sh(s*(77+da), 16, o_-.003), sh(s*(81+da), -8, o_-.004), sh(s*(77+da), e_, o_-.007)], [(0, .0012), (.4, .0030), (.8, .0024), (1, .0003)], [(0, .001), (.5, .0025), (1, .0003)], out, HU(35+k_), .03, 26, wh, seg=8)
    # long side locks
    b = 'sideLock.'+('L' if s > 0 else 'R')
    def wl(V, b=b): t = sstep(-V[:, 2], -(CH+.075), -(CH-.10)); m = sstep(-V[:, 2], -(CH-.02), -(CH-.13)); return {'head': 1-t, b+'.001': t*(1-m), b+'.002': t*m}
    base = [sh(s*62, 34, .010), sh(s*70, 14, .013), [s*.0868, -.040, CH+.092], [s*.0915, -.047, CH+.040], [s*.0900, -.058, CH-.015], [s*.0815, -.080, CH-.070], [s*.0715, -.101, CH-.115], [s*.0640, -.112, CH-.158]]
    lock(hair, base, [(0, .004), (.3, .0088), (.6, .0084), (.85, .0050), (1, .0004)], [(0, .003), (.4, .0052), (.8, .004), (1, .0005)], out, HL(3), .06, 34, wl)
    lock(hair, [sh(s*72, 30, .008), sh(s*77, 8, .011), [s*.0905, -.026, CH+.070], [s*.0960, -.034, CH+.010], [s*.0965, -.050, CH-.045], [s*.0900, -.079, CH-.095], [s*.0905, -.095, CH-.128]], [(0, .003), (.3, .0068), (.7, .0050), (1, .0003)], [(0, .002), (.4, .004), (1, .0005)], out, HL(5), .04, 30, wl)

# ponytail
tail = new('Ponytail', 'hair'); TB = ['ponytail.%03d' % i for i in range(1, 6)]
TK = np.array([[0, .070, CH+.198], [0, .100, CH+.219], [0, .128, CH+.205], [.002, .149, CH+.150], [.010, .158, CH+.045], [.012, .150, CH-.115], [-.006, .143, CH-.285], [-.012, .151, CH-.435], [.006, .170, CH-.565]])
nj = [CH+.21, CH+.11, CH-.05, CH-.22, CH-.39]
def wt(V):
    z = V[:, 2]; o = {}; rest = sstep(V[:, 1], .078, .110); o['head'] = 1-rest
    for i in range(4, 0, -1): w = sstep(-z, -(nj[i]+.05), -(nj[i]-.05))*rest; o[TB[i]] = w; rest = rest-w
    o[TB[0]] = rest; return o
cen = spline(TK, 60); cT, cN, cB = frames(cen, np.array([0, .6, .8])*np.clip(np.linspace(1.6, 0, 60), 0, 1)[:, None]+np.array([0, 1, 0])*np.clip(np.linspace(-.6, 1, 60), 0, 1)[:, None])
rx = PchipInterpolator(np.linspace(0, 1, 9), [.016, .034, .055, .070, .080, .087, .090, .085, .066]); ry = PchipInterpolator(np.linspace(0, 1, 9), [.014, .027, .036, .042, .047, .049, .046, .037, .024])
def at(t, a, k=1., dx=0., dy=0.):
    i = np.clip(t, 0, 1)*59; j = int(min(i, 58)); f = i-j; m = lambda M: M[j]*(1-f)+M[j+1]*f
    e = max(0, t-1); return m(cen)+cB_s*m(cB)*math.cos(a)*rx(min(t, 1))*k+m(cN)*math.sin(a)*ry(min(t, 1))*k+np.array([dx, dy, -e*.62])
cB_s = 1.
core = np.array([at(t, 0, 0) for t in np.linspace(0, .9, 12)])
lock(tail, core, [(0, .014), (.2, .043), (.5, .063), (.8, .056), (1, .008)], [(0, .012), (.2, .028), (.5, .038), (.8, .031), (1, .004)], (0, 1, .1), HL(9), .10, 30, wt, under=1.)
rng = np.random.default_rng(5)
rows = [(10, .62, .0325, .92), (14, .98, .0290, 1.00)]
q = 0
for n_, k, w, ln in rows:
    for i in range(n_):
        a = 2*np.pi*(i+.5*(k > .9))/n_+rng.uniform(-.1, .1); L_ = ln*rng.uniform(.84, 1.12); c = math.cos(a); tw = rng.uniform(-.18, .30); curl = rng.uniform(.5, 1.6)*(1 if c > 0 else -1)*.030; wv_ = rng.uniform(.006, .013); wp = rng.uniform(0, 6.28)
        ts = np.array([0, .10, .22, .36, .52, .68, .84, .93, 1.])*L_
        pts = [at(t, a+tw*t, k*(1+.05*math.sin(6*t+i)), dx=(wv_*math.sin(7.5*t+wp)*float(sstep(t, .15, .5))+curl*sstep(t/L_, .62, .92)-curl*1.5*sstep(t/L_, .9, 1.02)), dy=.010*float(sstep(t/L_, .8, 1))) for t in ts]
        cp = np.array([at(t, 0, 0) for t in ts]); up = nrm(np.asarray(pts)-cp+1e-6)
        lock(tail, pts, [(0, w*.45), (.15, w*.85), (.4, w), (.68, w*.86), (.87, w*.42), (1, .0005)], [(0, .005), (.3, .0125), (.7, .0105), (1, .0007)], up, HL(q), .10, 30, wt, crease=.14); q += 1
# loose curls at the sides, as on the reference sheet
for s, pts in ((1, [(.35, 0, 1.0), (.55, 0, 1.12), (.72, .1, 1.25), (.86, 0, 1.75), (.97, 0, 1.95), (1.06, .2, 1.45)]), (-1, [(.4, 0, 1.0), (.6, 0, 1.15), (.74, .1, 1.4), (.87, 0, 1.75), (.98, 0, 1.55), (1.05, 0, .95)]), (1, [(.2, .4, 1.05), (.4, .3, 1.15), (.6, .2, 1.3), (.75, .2, 1.45), (.9, .1, 1.2)]), (-1, [(.15, .4, 1.1), (.35, .3, 1.3), (.5, .2, 1.4), (.64, .2, 1.55), (.76, .1, 1.35)])):
    lock(tail, [at(t, (0 if s > 0 else np.pi)+s*a_, k) for t, a_, k in pts], [(0, .002), (.4, .0050), (.8, .0036), (1, .0003)], [(0, .0015), (.5, .003), (1, .0004)], (0, 1, 0), HL(q), .04, 34, wt, seg=8); q += 1
# hair swept over the crown into the tie
for i, az in enumerate((-62, -38, -14, 14, 38, 62)):
    lock(base_hair, [sh(180+az*2.2, 70, .010), sh(180+az*1.5, 62, .017), sh(180+az*.9, 53, .021), sh(180+az*.45, 45, .019), at(.12, 0, 0)+[az*.0002, 0, 0]], [(0, .003), (.35, .0165), (.7, .0145), (1, .008)], [(0, .002), (.4, .007), (1, .005)], out, HL(i+40), .09, 20, wh, crease=.12)

# ------------------------------------------------------------------ hair bow
bow = new('HairBow', 'cloth'); BO = np.array([0, .150, CH+.209]); wb = {'head': 1.}
def px(x, y, w, h): return x/2048., w/2048., (y/2048., (y+h)/2048.)
for s in (-1, 1):
    n_, m = 22, 28; t = np.linspace(0, 1, n_); a = np.linspace(0, 2*np.pi, m+1); f = lambda *k: PchipInterpolator(np.linspace(0, 1, len(k)), k)(t)
    top, botm, dep = f(.0095, .0185, .0255, .0265, .0230, .0165, .0110), f(-.0100, -.0190, -.0290, -.0390, -.0470, -.0510, -.0490), f(.0060, .0125, .0170, .0185, .0170, .0130, .0050)
    c_, s_ = np.cos(a), np.sin(a); e = 2/2.6; cc = np.sign(c_)*abs(c_)**e; ss = np.sign(s_)*abs(s_)**e
    zc = (top+botm)/2; hh = (top-botm)/2; X_ = .006+.112*t
    V = np.stack([s*(X_[:, None]-.013*t[:, None]**3*(1-cc)/2*1.1), -.022*t[:, None]**2+dep[:, None]*ss, zc[:, None]+hh[:, None]*cc], -1)+BO
    U = np.stack(np.broadcast_arrays(1-t[:, None], (1-cc)/2), -1); tube(bow, V, uvbox(U[..., 0], U[..., 1], (1024, 768, 512, 512)), wb)
    u0, du, v = px(1536, 768, 256, 512)
    lock(bow, BO+np.array([[s*.004, .004, -.004], [s*.030, .006, -.030], [s*.058, .000, -.062], [s*.086, -.012, -.094], [s*.112, -.020, -.128]]), [(0, .007), (.3, .015), (.7, .0225), (1, .0265)], [(0, .003), (1, .0022)], (s*.15, 1, .2), u0, du, 20, wb, v, under=1.)
    lock(bow, BO+np.array([[s*.004, .000, -.006], [s*.040, .002, -.050], [s*.066, -.004, -.105], [s*.072, -.006, -.180], [s*.092, -.004, -.240], [s*.092, .000, -.285], [s*.080, .004, -.318]]), [(0, .004), (.3, .0045), (.7, .0062), (.93, .0075), (1, .0060)], [(0, .0015), (1, .0015)], (0, 1, .1), u0, du, 40, wb, v, under=1., seg=8)
C = BO+np.array([[0, .002, .0155], [0, .0045, .008], [0, .005, 0], [0, .0045, -.008], [0, .002, -.0165]]); R, a = sweep(spline(C, 10), [.0085, .0118, .013, .0132, .0128, .0128, .0132, .013, .0118, .0085], 18, up=(0, 1, 0), ry=.0185)
tube(bow, R, uvbox(np.broadcast_to(a/np.pi % 1, R.shape[:2]), np.broadcast_to(np.linspace(0, 1, 10)[:, None], R.shape[:2]), (1792, 768, 256, 256)), wb)

# ------------------------------------------------------------------ blazer
rx_ = lambda cx: (1090+cx/4-1262.3)/1142      # jacket crop (x4) -> metres
rz_ = lambda cy: 1.335-(cy/4-10)/1142
lx_ = lambda cx: (960+cx/2-1262.3)/1142       # lower crop (x2)
lz_ = lambda cy: 1.335-(350+cy/2)/1142
TT = [ # zf    zb     yf     yb    w     n
 [1.284, 1.330, -.026, .066, .0550, 2.0], [1.281, 1.325, -.040, .070, .0850, 2.1], [1.270, 1.306, -.052, .076, .1120, 2.2], [1.252, 1.282, -.063, .081, .1330, 2.3],
 [1.231, 1.250, -.074, .085, .1395, 2.4], [1.203, 1.212, -.087, .087, .1375, 2.45], [1.165, 1.170, -.1015, .086, .1350, 2.45], [1.125, 1.127, -.1090, .084, .1335, 2.4],
 [1.085, 1.085, -.1045, .080, .1280, 2.35], [1.045, 1.045, -.0940, .075, .1185, 2.3], [1.010, 1.010, -.0865, .072, .1110, 2.3], [.975, .975, -.0840, .071, .1080, 2.3],
 [.940, .940, -.0870, .077, .1150, 2.3], [.900, .900, -.0950, .090, .1310, 2.25], [.860, .860, -.1040, .103, .1470, 2.2], [.815, .822, -.1145, .115, .1610, 2.2], [.770, .786, -.1230, .124, .1700, 2.2]]
full = keys(TT, 70); fphi = np.linspace(0, 2*np.pi, 129); FP = loft(full, fphi); FB = bvh(FP.reshape(-1, 3), grid_faces(70, 129))
def surf(x, z): # front surface of the closed jacket, extended smoothly past misses
    y, _ = cast_y(FB, x, z); bad = np.isnan(y)
    if bad.any(): y[bad] = .02
    return y
NR = 42; Bz = keys(TT, NR); tt = np.linspace(0, 1, NR)
vedge = PchipInterpolator(*np.array([(rz_(cy), -rx_(cx)) for cx, cy in ((695, 1330), (600, 1070), (530, 860), (465, 600), (430, 450), (400, 250), (398, 150))]).T, extrapolate=True)
zc_ = (Bz[:, 0]); VB = rz_(1330)
eR = np.where(zc_ > VB, np.clip(vedge(np.clip(zc_, VB, 1.31)), 0, .062), 0); eL = eR.copy()
low = sstep(-zc_, -.852, -.765); right_edge = np.where(zc_ > VB, -eR, .0105*sstep(-zc_, -VB, -(VB-.03))-.044*low)     # wearer's right panel, on top
left_edge = np.where(zc_ > VB, eL, -.004*sstep(-zc_, -VB, -(VB-.03))+.044*low)
sidephi = lambda X, r: np.sign(X)*np.arcsin(np.clip(abs(X)/r[4], 0, 1)**(r[5]/2))
nc = 72; V = np.zeros((NR, nc, 3)); U = np.zeros((NR, nc, 2))
for i, r in enumerate(Bz):
    a0, a1 = sidephi(left_edge[i], r), 2*np.pi+sidephi(right_edge[i], r); q_ = np.linspace(0, 1, nc); q_ = q_-.72*np.sin(2*np.pi*q_)/(2*np.pi); ph = a0+(a1-a0)*q_
    V[i] = ringpts(r, ph); d = V[i, :, 0]; fm = np.clip(np.cos(ph), 0, 1)
    V[i, :, 1] += .0068*(q_ < .3)*sstep(-abs(d), -.05, -.01)*fm                                  # under-lap
    V[i, :, 2] -= .021*sstep(tt[i], .86, 1)*np.exp(-((abs(d)-.02)/.075)**2)*fm                     # dipped front points
    U[i] = np.c_[q_, np.full(nc, tt[i])]
# soft pull folds at the waist
wv = np.exp(-((V[..., 2]-.985)/.035)**2)*sstep(abs(V[..., 0]), .05, .10); cn = np.array([0, 0, 0.]); V[..., 0] -= np.sign(V[..., 0])*.0016*wv*np.sin((V[..., 2]-.985)*115)
inner = V.copy(); ctr = np.stack([np.zeros(NR), (Bz[:, 2]+Bz[:, 3])/2, np.zeros(NR)], -1)[:, None]; dd = (V-ctr)*[1, 1, 0]; inner -= nrm(dd)*.0045
bz = new('Blazer', 'cloth'); T_, B_ = V.reshape(-1, 3), inner.reshape(-1, 3); idx = np.arange(NR*nc).reshape(NR, nc)
rim = np.r_[idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]]
solid(bz, T_, B_, [tuple(f) for f in grid_faces(NR, nc)], uvbox(U[..., 0], U[..., 1], (0, 0, 1024, 768)).reshape(-1, 2), rim, torso_w, None, uvbox(np.full(NR*nc, .5), np.full(NR*nc, .5), (1792, 0, 256, 256)))
# lapels: collar leaf + lapel, cut from the reference outline
m2 = lambda pts: [(rx_(a_), rz_(b_)) for a_, b_ in pts]
flip = lambda p: [(-a_, b_) for a_, b_ in p][::-1]
LAP = (1536, 0, 256, 768)
collar = m2([(398, 160), (356, 196), (318, 245), (238, 378), (163, 510), (234, 542), (302, 574), (360, 520), (425, 462), (412, 330)])
lapel = m2([(425, 462), (360, 520), (302, 574), (228, 620), (157, 668), (185, 735), (300, 900), (420, 1075), (540, 1235), (640, 1360), (712, 1452), (720, 1400), (694, 1330), (600, 1070), (530, 860), (465, 600)])
edge_lift = lambda k0, k1: (lambda x, z: k0+k1*np.clip((abs(x)-np.clip(vedge(np.clip(z, VB, 1.31)), 0, .07))/.05, 0, 1))
for p, k in ((collar, 0), (flip(collar), 0)): patch(bz, p, surf, edge_lift(.0052, .0050), .0040, LAP, .009, torso_w)
under_ = m2([(425, 462), (360, 520), (302, 574), (228, 620), (157, 668), (185, 735), (300, 900), (420, 1075), (540, 1235), (640, 1360), (686, 1420), (688, 1330), (600, 1070), (530, 860), (465, 600)])
for p, k in ((lapel, .0012), (flip(under_), 0)): patch(bz, p, surf, edge_lift(.0034+k, .0036), .0032, LAP, .009, torso_w)
# collar round the back of the neck
n_ = 34; t = np.linspace(-1, 1, n_); A_ = t*np.pi*.56; prof = np.linspace(0, 1, 7)
V = np.zeros((7, n_, 3))
for j, q_ in enumerate(prof):
    rr = .0545+.020*q_+.004*math.sin(q_*np.pi); V[j] = np.c_[np.sin(A_)*rr*1.02, .018+np.cos(A_)*(rr-.004), 1.3335-.0125*t**2-.034*q_+.004*q_*t**2]
bi = V.copy(); bi -= np.stack([np.sin(A_), np.cos(A_), A_*0], -1)[None]*.004; idx = np.arange(7*n_).reshape(7, n_); rim = np.r_[idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]]
solid(bz, V.reshape(-1, 3), bi.reshape(-1, 3), [tuple(f) for f in grid_faces(7, n_)], uvbox(np.broadcast_to((t+1)/2, (7, n_)), np.broadcast_to(prof[:, None]*.3, (7, n_)), LAP).reshape(-1, 2), rim, torso_w)
# make sure every shell of the solid panels faces out (checked against the closed jacket)
def orient_panel(part, start, fcount, ref):
    s = 0
    for f in part.F[start:start+fcount]:
        p = ALLV[list(f)]; s += np.cross(p[1]-p[0], p[2]-p[0]) @ (p.mean(0)-ref)*1
    return s
# pocket flaps
flap = [(lx_(a_)*.84, lz_(b_)) for a_, b_ in ((345, 192), (400, 214), (455, 238), (446, 270), (433, 303), (368, 278), (306, 243))]
for p in (flap, flip(flap)): patch(bz, p, surf, .0052, .0040, (1536, 100, 256, 500), .007, torso_w)
# buttons
for cx, cy in ((592, 41), (591, 260)):
    x0, z0 = lx_(cx), lz_(cy); y0 = float(surf(np.array([x0]), np.array([z0]))[0]); r_ = np.array([.0085, .0085, .0072, .0045, .0001]); h_ = np.array([.001, .0042, .0060, .0070, .0073]); a = np.linspace(0, 2*np.pi, 21)
    V = np.stack([x0+np.outer(r_, np.cos(a)), np.broadcast_to((y0-h_)[:, None], (5, 21)), z0+np.outer(r_, np.sin(a))*1.12], -1)
    tube(bz, V, uvbox(.5+np.outer(r_, np.cos(a))/.018, .5-np.outer(r_, np.sin(a))/.018, (1792, 256, 128, 128)), torso_w)
# sleeves
SH, EL, WR = np.array([.1300, .004, 1.236]), np.array([.1890, .010, 1.015]), np.array([.2240, -.006, .790])
for s in (-1, 1):
    C = np.array([[.092, .004, 1.240], [.110, .004, 1.2405], [.1275, .004, 1.234], [.1420, .004, 1.209], [.1530, .005, 1.165], [.1705, .007, 1.090], [.1890, .010, 1.015], [.2030, .006, .930], [.2155, -.001, .850], [.2245, -.007, .781]])
    rad_ = PchipInterpolator(np.linspace(0, 1, 10), [.016, .029, .0365, .0392, .0392, .0370, .0355, .0362, .0385, .0410])
    n_ = 36; C = spline(C, n_); t = np.linspace(0, 1, n_); r_ = rad_(t); fold = .0011*np.exp(-((t-.57)/.10)**2)*np.sin(t*62)
    C = C*[s, 1, 1]; R, a = sweep(C, r_+fold, 22, up=(0, 1, 0), ry=(r_+fold)*1.06)
    uv = uvbox(np.broadcast_to(a/(2*np.pi), R.shape[:2]), np.broadcast_to(t[:, None], R.shape[:2]), (1024, 0, 512, 768))
    side = 'L' if s > 0 else 'R'
    def wa(V, side=side): z = V[:, 2]; e = sstep(-z, -(EL[2]+.035), -(EL[2]-.035)); c = 1-sstep(abs(V[:, 0]), .098, .138); return {'chest': c*(1-e), 'upperArm.'+side: (1-c)*(1-e), 'lowerArm.'+side: e}
    # turn the cuff inwards so the opening has thickness
    Ce = np.vstack([C[-1], C[-1], C[-3], C[-6]]); re = np.array([r_[-1], r_[-1]-.004, r_[-3]-.004, r_[-6]-.005]); T0 = nrm(C[-1]-C[-2]); up_ = np.array([0, 1., 0]); N0 = nrm(up_-(up_@T0)*T0); B0 = np.cross(T0, N0)
    R2 = Ce[:, None]+N0*(np.cos(a)*re[:, None]*1.06)[..., None]+B0*(np.sin(a)*re[:, None])[..., None]
    tube(bz, R, uv, wa, (True, False)); nF = len(bz.F)
    F = [tuple(q_) for q_ in grid_faces(4, 23)]; bz.add(R2, F, uvbox(np.full((4, 23), .5), np.full((4, 23), .5), (1792, 0, 256, 256)), wa)
    # orientation: lining must face the arm
    v = bz.V[-1]; p = v[list(F[23])]; cn_ = np.cross(p[1]-p[0], p[2]-p[0]) @ (p.mean(0)-C[-2])
    if cn_ > 0: bz.F[nF:] = [f[::-1] for f in bz.F[nF:]]

# ------------------------------------------------------------------ shirt, collar, red ribbon
shirt = new('Shirt', 'cloth')
fi = 40; ph = np.linspace(-1.15, 1.15, fi); Sr = [r for r in keys(TT, 80) if r[0] > 1.045]; Sr = np.array([[1.2965, 1.33, -.0200, .03, .050, 2.0]]+[list(q_) for q_ in Sr]); V = loft(Sr, ph); V[..., 1] += .0065+.010*sstep(-V[..., 2], -1.090, -1.055)
nb = np.exp(-(V[..., 0]/.017)**4); V[..., 1] += (np.minimum(V[..., 1], -.0415-.6*(1.2965-V[..., 2]).clip(0, .03))-V[..., 1])*nb      # button band rises into the collar
shirt.add(V, [tuple(f) for f in grid_faces(len(Sr), fi)], uvbox((V[..., 0]+.075)/.15, (1.30-V[..., 2])/.27, (0, 768, 512, 512)), torso_w, (0, -1, 0))
def shirtsurf(x, z): return surf(x, z)+.0065
KA = np.array([[0, .064, 1.342], [.028, .056, 1.341], [.0455, .030, 1.336], [.0455, .000, 1.325], [.0340, -.0215, 1.312], [.0185, -.0345, 1.3000], [.0045, -.0420, 1.2895]])
KB = np.array([[0, .072, 1.306], [.036, .064, 1.306], [.0620, .034, 1.302], [.0680, -.004, 1.284], [.0555, -.0600, 1.2455], [.0330, -.0590, 1.2700], [.0105, -.0500, 1.2860]])
def smooth_end(K, n_): t = np.linspace(0, 1, len(K)); return PchipInterpolator(t, K, axis=0)(np.linspace(0, 1, n_))
hA, hB = smooth_end(KA, 34), smooth_end(KB, 34); full_ = lambda M: np.vstack([M[::-1]*[-1, 1, 1], M[1:]]); AA, BB = full_(hA), full_(hB); nq = len(AA); pr = np.linspace(0, 1, 9)
V = np.zeros((9, nq, 3)); outw = nrm(np.c_[AA[:, 0], AA[:, 1]-.012, np.zeros(nq)])
for j, q_ in enumerate(pr): V[j] = AA+(BB-AA)*q_+outw*(.0055*math.sin(math.pi*min(q_*1.15, 1))+.001)
y = surf(V[..., 0].ravel(), V[..., 2].ravel()).reshape(9, nq); fm = sstep(-V[..., 1], -.004, .016); tgt = np.minimum(V[..., 1], y-.0030-.0100*pr[:, None]); V[..., 1] += (tgt-V[..., 1])*fm
ker = np.array([1, 4, 6, 4, 1])/16; V[..., 1] = np.stack([np.convolve(np.pad(r_, 2, 'edge'), ker, 'valid') for r_ in V[..., 1]])
inn = V-outw[None]*.0022-np.array([0, 0, .0012]); idx = np.arange(9*nq).reshape(9, nq); rim = np.r_[idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]]
F = [tuple(f) for f in grid_faces(9, nq)]; cuv = uvbox(np.broadcast_to(np.linspace(0, 1, nq), (9, nq)), np.broadcast_to(pr[:, None], (9, nq)), (512, 768, 256, 256)).reshape(-1, 2); duv = uvbox(np.full((9, nq), .5), np.full((9, nq), .5), (512, 1024, 256, 256)).reshape(-1, 2)
collar_w = mixw(('neck', 1.30, 1.36), ('chest',))
solid(shirt, V.reshape(-1, 3), inn.reshape(-1, 3), F, cuv, rim, collar_w, None, duv)
st = np.stack([AA+outw*.0005, AA*[.93, 1, 1]-outw*.0035-[0, 0, .012], AA*[.90, 1, 1]-outw*.004-[0, 0, .034]]); st[1:, :, 1] = np.maximum(st[1:, :, 1], -.0385)
shirt.add(st, [tuple(f) for f in grid_faces(3, nq)], uvbox(np.full((3, nq), .5), np.full((3, nq), .5), (512, 1024, 256, 256)), collar_w)
stand_faces = (len(shirt.F)-2*(nq-1), len(shirt.F))

rib = new('Ribbon', 'cloth'); u0, du, vr = px(768, 768, 256, 512)
def ribbon(pts, w, lift, n_=40, bulge=0., taper=None, sgn=1):
    p = np.array([(sgn*rx_(a_), rz_(b_)) for a_, b_ in pts]); q_ = spline(np.c_[p[:, 0], p[:, 0]*0, p[:, 1]], 16); y = surf(q_[:, 0], q_[:, 2]); t = np.linspace(0, 1, 16)
    y = np.convolve(np.pad(y, 2, 'edge'), np.ones(5)/5, 'valid'); q_[:, 1] = y-lift-bulge*np.sin(np.pi*t)
    lock(rib, q_, taper or [(0, w), (1, w)], [(0, .0016), (1, .0016)], (0, -1, .12), u0, du, n_, torso_w, vr, under=1., seg=10)
for s in (1, -1):
    ribbon([(540, 306), (590, 350), (640, 386), (672, 402)], .0052, .0040, 14, sgn=s)
    ribbon([(664, 402), (600, 424), (520, 470), (440, 540), (388, 604), (420, 662), (492, 706), (540, 654), (592, 560), (634, 480), (668, 432)], .0050, .0105, 64, .0075, sgn=s)
    ribbon([(668, 436), (640, 540), (610, 670), (580, 810), (552, 955)], .0055, .0080, 26, .002, sgn=s)
kx, kz = rx_(685)*0, rz_(415); ky = float(surf(np.array([0.]), np.array([kz]))[0])-.013
C = np.array([[0, ky+.004, kz+.0125], [0, ky, kz+.008], [0, ky-.002, kz], [0, ky-.001, kz-.007], [0, ky+.004, kz-.0125]]); R, a = sweep(spline(C, 9), [.0055, .0072, .0078, .0076, .0072, .0068, .0062, .0054, .0042], 16, ry=[.004, .0065, .0075, .0078, .0078, .0075, .007, .006, .004])
tube(rib, R, uvbox(np.broadcast_to((a/np.pi) % 1, R.shape[:2]), np.broadcast_to(np.linspace(0, 1, 9)[:, None], R.shape[:2]), (768, 768, 256, 512)), torso_w)

# ------------------------------------------------------------------ skirt
sk = new('Skirt', 'cloth'); NP = 24; zt, zh = .965, .598
SR = np.array([[.965, -.0680, .0600, .0980], [.935, -.0710, .0640, .1010], [.88, -.0820, .0800, .1190], [.80, -.0905, .0990, .1440], [.74, -.1040, .1150, .1620], [.68, -.1240, .1320, .1810], [.598, -.1500, .1560, .2090]])
rowsz = np.r_[np.linspace(.965, .935, 2), np.linspace(.935, .598, 15)[1:]]; SI = PchipInterpolator(-SR[:, 0], SR[:, 1:], axis=0)
def skirt_ring(z, phi, extra):
    yf, yb, w = SI(-z); amp = .0125*sstep(-z, -.84, -.62)+.0015
    r = ringpts([z, z, yf, yb, w, 2.15], phi); return r+nrm((r-[0, (yf+yb)/2, z])*[1, 1, 0])*(amp*extra)[:, None]
for inner_ in (0, 1):
    for p_ in range(NP):
        a0, a1 = 2*np.pi*p_/NP, 2*np.pi*(p_+1)/NP
        for f0, f1, e0, e1, uu0, uu1, nn in ((0, .90, .10, 1., .02, 1., 5), (.90, 1.0, 1., .10, .99, .995, 2)):
            f = np.linspace(f0, f1, nn); e = e0+(e1-e0)*f if f0 == 0 else np.linspace(e0, e1, nn); ph = a0+(a1-a0)*f
            V = np.stack([skirt_ring(z, ph, e) for z in rowsz[1:]]); vv = (.935-rowsz[1:])/(.935-.598)
            if inner_: V = V-nrm((V-[0, .002, 0])*[1, 1, 0])*.0022
            uv = uvbox(np.broadcast_to(np.linspace(uu0, uu1, nn), V.shape[:2]), np.broadcast_to(vv[:, None], V.shape[:2]), (0, 1280, 1024, 768)) if not inner_ else uvbox(np.full(V.shape[:2], .06), np.full(V.shape[:2], .5), (0, 1280, 1024, 768))
            F = [tuple(q_) for q_ in grid_faces(len(V), nn)]
            if inner_: F = [q_[::-1] for q_ in F]
            def ws(V): k = .55*sstep(-V[:, 2], -.86, -.62); L = sstep(V[:, 0], -.07, .07); return {'hips': 1-k, 'thigh.L': k*L, 'thigh.R': k*(1-L)}
            sk.add(V, F, uv, ws)
ph = np.linspace(0, 2*np.pi, 73); V = np.stack([ringpts([z, z, *(SI(-z)+np.array([-e, e, e])), 2.15], ph) for z, e in ((.968, 0), (.968, .003), (.934, .0035), (.934, 0))])
sk.add(V, [tuple(q_) for q_ in grid_faces(4, 73)], uvbox(np.broadcast_to(ph/6.2832, V.shape[:2]), np.broadcast_to(np.array([0, 0, 1, 1.])[:, None], V.shape[:2]), (1024, 1280, 512, 128)), torso_w)

# ------------------------------------------------------------------ legs, shorts, socks, shoes
sock = new('Socks', 'cloth'); shoe = new('Shoes', 'cloth'); shorts = new('Shorts', 'cloth')
LG = np.array([ # z, x, y, rx, ry
 [.880, .062, .004, .064, .074], [.80, .0655, .002, .0660, .0740], [.72, .0665, -.001, .0615, .0665], [.62, .0660, -.003, .0545, .0570], [.53, .0650, -.003, .0475, .0490], [.465, .0640, -.004, .0425, .0435],
 [.42, .0635, .000, .0395, .0410], [.36, .0635, .007, .0408, .0430], [.30, .0635, .010, .0398, .0425], [.23, .0630, .010, .0340, .0365], [.16, .0625, .009, .0275, .0300], [.10, .0620, .008, .0245, .0275], [.060, .0620, .006, .0260, .0290]])
LI = PchipInterpolator(-LG[:, 0], LG[:, 1:], axis=0)
def leg(zs, s, grow=0., m=30):
    q_ = LI(-np.asarray(zs)); a = np.linspace(0, 2*np.pi, m+1); g_ = np.broadcast_to(grow, len(zs))[:, None]
    return np.stack([s*q_[:, 0:1]+np.sin(a)*(q_[:, 2:3]+g_), q_[:, 1:2]-np.cos(a)*(q_[:, 3:4]+g_), np.broadcast_to(np.asarray(zs)[:, None], (len(zs), m+1))], -1), a
for s in (-1, 1):
    S_ = 'L' if s > 0 else 'R'
    wl = mixw(('hips', .80, .88), ('thigh.'+S_, .405, .475), ('shin.'+S_, .065, .115), ('foot.'+S_,))
    R, a = leg(np.linspace(.80, .50, 20), s); tube(body, R, plain(R), wl)
    zs = np.r_[.535, np.linspace(.5355, .060, 34)]; gr = np.r_[-.001, .0036, np.full(33, .0026)]; gr[2] = .0036; R, a = leg(zs, s, gr)
    tube(sock, R, uvbox(np.broadcast_to(a/6.2832, R.shape[:2]), np.broadcast_to(((.5355-zs)/.4755)[:, None], R.shape[:2]), (1792, 384, 256, 384)), wl)
    R, a = leg(np.linspace(.80, .665, 10), s, np.linspace(.004, .0055, 10)); tube(shorts, R, uvbox(np.full(R.shape[:2], .5), np.full(R.shape[:2], .5), (1920, 256, 128, 128)), mixw(('hips', .74, .84), ('thigh.'+S_,)))
    # shoe: sections along the foot
    sec = keys([ # y, half width, height, base x shift
      [.052, .012, .030, 0], [.047, .0235, .045, 0], [.030, .0300, .056, 0], [.005, .0315, .061, 0], [-.025, .0315, .060, .001], [-.055, .0345, .050, .002], [-.088, .0382, .041, .002], [-.118, .0388, .0365, .001], [-.142, .0325, .0315, -.001], [-.1560, .0165, .0215, -.003]], 30)
    a = np.linspace(0, 2*np.pi, 27); ca, sa = np.cos(a), np.sin(a); zz_ = np.where(sa > 0, abs(sa)**.8, 0)
    V = np.zeros((30, 27, 3))
    for i, (yy, w_, h_, dx) in enumerate(sec): V[i] = np.c_[s*(.0625+dx*-1)+w_*np.sign(ca)*abs(ca)**.75, np.full(27, yy), .014+(h_)*np.where(sa > 0, abs(sa)**.75, 0)-.002*(sa <= 0)]
    uv = uvbox(np.broadcast_to(a/6.2832, V.shape[:2]), np.broadcast_to(np.linspace(0, 1, 30)[:, None], V.shape[:2]), (1024, 1408, 512, 512)); wf = mixw(('shin.'+S_, .085, .13), ('foot.'+S_,)); tube(shoe, V, uv, wf)
    # sole with a small heel
    out_ = []
    th = np.linspace(0, 2*np.pi, 49); yy = -.0515-.1085*np.cos(th); ys_ = np.clip(yy, -.140, .035); wi = np.interp(-ys_, -sec[:, 0], sec[:, 1])*np.sqrt(np.clip(np.minimum((yy+.1605)/.0205, (.0575-yy)/.0225), 0, 1)); xx = np.sign(np.sin(th))*wi; xx[[0, 24, 48]] = 0
    yy = np.clip(yy, -.158, .055); e = 1.05
    for z_, k in ((.0165, 1.0), (.0165, e), (.0, e), (.0, .0)): out_.append(np.c_[s*.0625+xx*k-0*yy, -.05+(yy+.05)*(k if k else 0)*(1.01), np.full(49, z_)])
    V = np.stack(out_); tube(shoe, V, uvbox(np.full(V.shape[:2], .5), np.full(V.shape[:2], .5), (1536, 1280, 256, 256)), wf, (True, False))
    # elastic strap of the indoor shoe
    V, a2 = [], np.linspace(.12, np.pi-.12, 19)
    for yy_, g_ in ((-.030, .0005), (-.030, .0040), (-.052, .0040), (-.052, .0005)):
        w_, h_, dx = [float(np.interp(-yy_, -sec[:, 0], sec[:, k])) for k in (1, 2, 3)]; V.append(np.c_[s*(.0625-dx)+(w_+g_)*np.sign(np.cos(a2))*abs(np.cos(a2))**.75, np.full(19, yy_), .014+(h_+g_)*np.sin(a2)**.75])
    V = np.stack(V); k0 = len(shoe.F); shoe.add(V, [tuple(q_) for q_ in grid_faces(4, 19)], uvbox(np.full(V.shape[:2], .5), np.full(V.shape[:2], .5), (1536, 1536, 256, 256)), wf, (0, 0, 1))
q_ = np.array([ringpts([z, z, yf, yb, w, 2.2], np.linspace(0, 2*np.pi, 41)) for z, yf, yb, w in ((.95, -.062, .052, .090), (.90, -.069, .068, .108), (.85, -.076, .080, .1240), (.80, -.075, .082, .1290), (.768, -.066, .066, .115))])
tube(shorts, q_, uvbox(np.full(q_.shape[:2], .5), np.full(q_.shape[:2], .5), (1920, 256, 128, 128)), mixw(('spine', .95, 1.02), ('hips',)))

# ------------------------------------------------------------------ hands (voxel-merged fingers and palm)
bpy.ops.wm.read_factory_settings(use_empty=True)
def hand():
    h = Part('h', 'skin')
    pal = keys([[.012, 0, .0205, .0175], [-.010, 0, .0205, .0165], [-.030, .001, .0290, .0155], [-.055, .001, .0355, .0145], [-.076, .001, .0350, .0120], [-.086, .001, .0300, .0080]], 14)   # z, y, half width(y), half thickness(x)
    R, a = sweep(np.c_[pal[:, 0]*0, pal[:, 1], pal[:, 0]], pal[:, 3], 22, up=(0, 1, 0), ry=pal[:, 2]); tube(h, R, plain(R))
    for y0, L_, r_, tilt in ((-.0265, .061, .0080, -.06), (-.0090, .069, .0082, -.015), (.0085, .064, .0080, .03), (.0250, .050, .0072, .085)):
        t = np.linspace(0, 1, 12); C = np.c_[-.0010-.016*t**2, y0+tilt*L_*t, -.074-L_*t]; q_ = np.r_[np.full(8, 1.), .97, .86, .62, .2]*(1-.18*t); R, a = sweep(C, r_*q_, 14); tube(h, R, plain(R))
    t = np.linspace(0, 1, 12); C = np.array([[-.002, -.017, -.018], [-.005, -.033, -.036], [-.009, -.046, -.058], [-.0125, -.0525, -.082]]); C = spline(C, 12); R, a = sweep(C, np.r_[.0125, .0120, .0112, .0103, .0097, .0092, .0090, .0088, .0083, .0073, .0053, .0018], 14); tube(h, R, plain(R))
    h.done(); me = bpy.data.meshes.new('h'); me.from_pydata(h.V.tolist(), [], h.F); ob = bpy.data.objects.new('h', me); bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .0014; m = ob.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = 5; m = ob.modifiers.new('d', 'DECIMATE'); m.ratio = .10
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); V = np.array([v.co[:] for v in e.vertices]); F = [tuple(p.vertices) for p in e.polygons]; bpy.data.objects.remove(ob); return V, F
FN = ('index', 'middle', 'ring', 'pinky'); FL = ((-.0265, .061, .0080, -.06), (-.0090, .069, .0082, -.015), (.0085, .064, .0080, .03), (.0250, .050, .0072, .085))
fline = lambda k, t: np.stack([-.0010-.016*np.asarray(t)**2, FL[k][0]+FL[k][3]*FL[k][1]*np.asarray(t), -.074-FL[k][1]*np.asarray(t)], -1)
TH = spline(np.array([[-.002, -.017, -.018], [-.005, -.033, -.036], [-.009, -.046, -.058], [-.0125, -.0525, -.082]]), 12)
JT = {n_: [fline(k, t) for t in (0, .40, .70, 1)] for k, n_ in enumerate(FN)}; JT['thumb'] = [TH[3], TH[7], TH[11]]
def finger_weights(V):
    ds = np.stack([np.linalg.norm(V[:, None]-fline(k, np.linspace(-.05, 1, 24))[None], axis=-1).min(1) for k in range(4)]+[np.linalg.norm(V[:, None]-TH[None], axis=-1).min(1)]); near = ds.argmin(0)
    tp = np.linalg.norm(V[:, None]-TH[None], axis=-1).argmin(1)/11; out_ = {}; rest = np.ones(len(V))
    for k, n_ in enumerate(FN):
        u = (-V[:, 2]-.074)/FL[k][1]; on = (near == k)*sstep(-V[:, 2], .070, .083); w3, w2 = sstep(u, .62, .78), sstep(u, .32, .48)
        out_[n_+'.03'], out_[n_+'.02'], out_[n_+'.01'] = on*w3, on*(1-w3)*w2, on*(1-w3)*(1-w2); rest -= on
    on = (near == 4)*(ds[4] < .0150)*sstep(tp, .20, .42)*sstep(-V[:, 1], .024, .033); w2 = sstep(tp, .56, .74); out_['thumb.02'], out_['thumb.01'] = on*w2, on*(1-w2); out_['hand'] = np.clip(rest-on, 0, 1); return out_
hV, hF = hand(); d = nrm(WR-EL); hW = finger_weights(hV)
def hand_to_world(v): v = np.asarray(v, float)*.98; return np.stack([v[..., 0]*HC_-v[..., 2]*HS_, v[..., 1], v[..., 0]*HS_+v[..., 2]*HC_], -1)+WR+np.array([0, -.002, -.010])
HA_ = math.atan2(d[0], -d[2])*.55; HC_, HS_ = math.cos(HA_), math.sin(HA_)
for s in (-1, 1):
    V = hand_to_world(hV); V[:, 0] *= s
    S_ = 'L' if s > 0 else 'R'; body.add(V, hF if s > 0 else [f[::-1] for f in hF], plain(V), {k_+'.'+S_: w_ for k_, w_ in hW.items()}, 'vol')

for p in parts: p.done()
HP = np.array([0, .012, CH+.020]); hs = lambda v: HP+(np.asarray(v, float)-HP)*HS
for p in parts:
    if p.name in ('HairBase', 'HairFront', 'Face', 'HairBow', 'Ponytail'):
        p.V = hs(p.V); p.morph = {k: v*HS for k, v in p.morph.items()}
for g_ in range(4):
    if g_ != 1: k = body.G == g_; body.V[k] = hs(body.V[k])      # skull and ears, not the neck
headV = body.V[:len(headV)]

# ------------------------------------------------------------------ fix facing of the open shells
def fix(part, mask_fn, ref_fn):
    bad = 0; N = []
    for i, f in enumerate(part.F):
        if mask_fn(i): p = part.V[list(f)]; bad += np.sign(np.cross(p[1]-p[0], p[2]-p[0]) @ ref_fn(p.mean(0)))
    if bad < 0: part.F = [f[::-1] if mask_fn(i) else f for i, f in enumerate(part.F)]
axis = lambda c: np.array([c[0], c[1]-.012, 0])
nb_ = (NR-1)*(nc-1); fix(bz, lambda i: i < nb_, axis); fix(bz, lambda i: nb_ <= i < 2*nb_, lambda c: -axis(c))
fg = {}                                     # collar strips: outside faces away from the neck, inside towards it
for i, f in enumerate(bz.F): fg.setdefault(int(bz.G[f[0]]), []).append(i)
for gid, fs in fg.items():
    c = bz.V[[j for i in fs for j in bz.F[i]]]
    if c[:, 2].min() > 1.27 and len(fs) == 2*6*33:
        h_ = len(fs)//2; A0 = set(fs[:h_]); B0 = set(fs[h_:]); fix(bz, lambda i: i in A0, axis); fix(bz, lambda i: i in B0, lambda c: -axis(c))
nf = (len(Sr)-1)*(fi-1); nk_ = 8*(nq-1); fix(shirt, lambda i: nf <= i < nf+nk_, axis); fix(shirt, lambda i: nf+nk_ <= i < nf+2*nk_, lambda c: -axis(c)); fix(shirt, lambda i: stand_faces[0] <= i < stand_faces[1], lambda c: -axis(c))
fix(sk, lambda i: i >= len(sk.F)-3*72, axis)

# ------------------------------------------------------------------ ambient occlusion -> vertex colour
allV, allF, n0 = [], [], 0
for p in parts:
    if p.name == 'Face': continue
    allV.append(p.V); allF += [tuple(i+n0 for i in f) for f in p.F]; n0 += len(p.V)
scene_bvh = bvh(np.vstack(allV), allF); k = np.arange(28)+.5; pz = np.sqrt(1-k/28*.97); pr_ = np.sqrt(1-pz**2); pa = k*2.399963; HEM = np.c_[pr_*np.cos(pa), pr_*np.sin(pa), pz]
def ao(V, N, dist=.085, lift=.0012):
    o = np.ones(len(V))
    for i, (v, n) in enumerate(zip(V, N)):
        t = np.cross(n, [0, 0, 1.] if abs(n[2]) < .9 else [1., 0, 0]); t /= np.linalg.norm(t); b = np.cross(n, t); D = HEM @ np.stack([t, b, n]); s = 0.; org = Vector(v+n*lift)
        for d in D:
            h = scene_bvh.ray_cast(org, Vector(d), dist)
            s += 1. if h[0] is None else (h[3]/dist)**.7
        o[i] = s/len(D)
    return np.clip(o*1.18, 0, 1)
quick = '--fast' in sys.argv
for p in parts: p.N = p.normals(); p.ao = np.ones(len(p.V)) if quick or p.name == 'Face' else ao(p.V, p.N, lift=.0085 if p.name == 'Blazer' else .0012)
if not quick:
    k_ = np.arange(9)+.5; jr = .16*np.sqrt(k_/9); ja = k_*2.399963; Ld = [nrm(np.array([-.16+a_*math.cos(b_), -.62, .77+a_*math.sin(b_)])) for a_, b_ in zip(jr, ja)]
    for i, (v, n) in enumerate(zip(body.V, body.N)):
        o_ = Vector(v+n*.0015); lit = np.mean([scene_bvh.ray_cast(o_, Vector(d), .30)[0] is None for d in Ld]); body.ao[i] = min(body.ao[i], .25+.75*lit)
for p in parts:                               # sleeves move, so keep the armpit shadow light
    arm_ = sum((p.W.get(f'{b}.{S_}', 0) for b in ('upperArm', 'lowerArm') for S_ in 'LR'), np.zeros(len(p.V)))
    if p.name == 'Blazer': p.ao = np.maximum(p.ao, np.maximum(.5*sstep(arm_, .1, .6), .48*sstep(abs(p.V[:, 0]), .075, .095)))
    if p.name == 'Body':
        hd_ = sum((w_ for k_, w_ in p.W.items() if k_[:-2] in ('hand', 'thumb.01', 'thumb.02') or k_[:-5] in FN), np.zeros(len(p.V))); p.ao = np.maximum(p.ao, .70*sstep(hd_, .4, .6))
# face: smooth, sphere-like normals keep toon shadows clean
nhv = len(headV); d = nrm((headV-[0, .015, CH+.10])*[1, 1, .75]); k = (sstep(-headV[:, 1], .0, .05)*.72)[:, None]; body.N[:nhv] = nrm(body.N[:nhv]*(1-k)+d*k)
facep.N = nrm(facep.N*.28+nrm((facep.V-[0, .015, CH+.10])*[1, 1, .75])*.72)

# ------------------------------------------------------------------ Blender scene
sc_ = bpy.context.scene; sc_.render.fps = 30; col = sc_.collection
def material(name, img, alpha=False, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(TEX, img)); t.image.name = img[:-4]; t.location = (-400, 200)
    nt.links.new(t.outputs['Color'], bs.inputs['Base Color']); bs.inputs['Roughness'].default_value = .85; bs.inputs['Specular IOR Level'].default_value = .15; m.use_backface_culling = not double
    if alpha: nt.links.new(t.outputs['Alpha'], bs.inputs['Alpha']); m.surface_render_method = 'BLENDED'
    return m
M = {'skin': material('Skin', 'skin.png'), 'face': material('FaceDecals', 'face.png', True), 'hair': material('Hair', 'hair.png'), 'cloth': material('Cloth', 'cloth.png')}
arm = bpy.data.armatures.new('Rig'); rig = bpy.data.objects.new('Character', arm); col.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
def bone(n, h, t, par=None, con=False):
    b = arm.edit_bones.new(n); b.head, b.tail = Vector(h), Vector(t); b.parent = arm.edit_bones[par] if par else None; b.use_connect = con
bone('hips', (0, .005, .90), (0, .005, .98)); bone('spine', (0, .005, .98), (0, .004, 1.105), 'hips', True); bone('chest', (0, .004, 1.105), (0, .014, 1.29), 'spine', True); bone('neck', (0, .014, 1.29), (0, .018, 1.375), 'chest', True); bone('head', (0, .018, 1.375), (0, .010, 1.60), 'neck', True)
for S_, s in (('L', 1), ('R', -1)):
    k = np.array([s, 1, 1]); bone('shoulder.'+S_, (s*.022, .006, 1.262), SH*k, 'chest'); bone('upperArm.'+S_, SH*k, EL*k, 'shoulder.'+S_, True); bone('lowerArm.'+S_, EL*k, WR*k, 'upperArm.'+S_, True); bone('hand.'+S_, WR*k, (WR+[.012, -.002, -.085])*k, 'lowerArm.'+S_, True)
    for n_, js in JT.items():
        w_ = [hand_to_world(j_)*k for j_ in js]
        for i in range(len(js)-1): bone(f'{n_}.0{i+1}.{S_}', w_[i], w_[i+1], 'hand.'+S_ if i == 0 else f'{n_}.0{i}.{S_}', i > 0)
    bone('thigh.'+S_, (s*.066, .003, .865), (s*.064, -.004, .445), 'hips'); bone('shin.'+S_, (s*.064, -.004, .445), (s*.062, .008, .085), 'thigh.'+S_, True); bone('foot.'+S_, (s*.062, .008, .085), (s*.062, -.095, .022), 'shin.'+S_, True)
    bone(f'sideLock.{S_}.001', hs((s*.088, -.042, CH+.08)), hs((s*.090, -.058, CH-.03)), 'head'); bone(f'sideLock.{S_}.002', hs((s*.090, -.058, CH-.03)), hs((s*.066, -.108, CH-.15)), f'sideLock.{S_}.001', True)
tj = [(0, .088, CH+.212), (0, .152, CH+.11), (.012, .154, CH-.05), (0, .145, CH-.22), (-.011, .147, CH-.39), (.006, .17, CH-.57)]
for i in range(5): bone(TB[i], hs(tj[i]), hs(tj[i+1]), 'head' if i == 0 else TB[i-1], i > 0)
bpy.ops.object.mode_set(mode='OBJECT'); tris = {}
for p in parts:
    me = bpy.data.meshes.new(p.name); me.from_pydata(p.V.tolist(), [], [list(f) for f in p.F if len(set(f)) == len(f)]); ob = bpy.data.objects.new(p.name, me); col.objects.link(ob); me.materials.append(M[p.mat])
    li = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', li); me.uv_layers.new(name='UVMap').data.foreach_set('uv', p.UV[li].astype('f').ravel())
    ca_ = me.color_attributes.new('AO', 'FLOAT_COLOR', 'POINT'); ca_.data.foreach_set('color', np.c_[np.repeat((.6+.4*p.ao)[:, None], 3, 1), np.ones(len(p.V))].astype('f').ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.normals_split_custom_set_from_vertices(p.N.tolist())
    W = np.stack(list(p.W.values()), 1); W = np.where(W < .004, 0, W); lost = W.sum(1) == 0; W[lost, 0] = 1; lost.any() and print('no weight', p.name, lost.sum()); W /= W.sum(1, keepdims=True)
    for j, b in enumerate(p.W):
        vg = ob.vertex_groups.new(name=b)
        for i in np.nonzero(W[:, j])[0]: vg.add([int(i)], float(W[i, j]), 'REPLACE')
    if p.morph:
        ob.shape_key_add(name='Basis')
        for kname, dlt in p.morph.items(): sk_ = ob.shape_key_add(name=kname, from_mix=False); sk_.data.foreach_set('co', (p.V+dlt).astype('f').ravel()); sk_.value = 0
    ob.parent = rig; md = ob.modifiers.new('Armature', 'ARMATURE'); md.object = rig; me.update()
    tris[p.name] = sum(len(f)-2 for f in p.F)
print('tris', tris, sum(tris.values()))

# ------------------------------------------------------------------ clips, 4 s loops: Idle, Point (her signature pose), Wave
from clips import make_clips
NF = make_clips(rig, bpy.data.objects['Face'], TB, SH, EL, WR); sc_.frame_start, sc_.frame_end = 0, NF; sc_.frame_set(0)

OUT = os.environ.get('OUT', ROOT); os.makedirs(OUT, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=os.path.join(os.environ.get('OUT') or os.path.join(ROOT, 'viewer'), 'character.glb'), export_format='GLB', export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_animations=True, export_animation_mode='NLA_TRACKS', export_morph_normal=False, export_yup=True, export_image_format='AUTO')
if not quick:
    for ob in (rig, bpy.data.objects['Face'].data.shape_keys):      # FBX skips muted tracks, so all three clips must be on
        for tr in ob.animation_data.nla_tracks: tr.mute = False
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'character.fbx'), path_mode='COPY', embed_textures=True, add_leaf_bones=False, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, mesh_smooth_type='FACE')
    for ob in (rig, bpy.data.objects['Face'].data.shape_keys):      # the .blend opens on the signature pose
        for tr in ob.animation_data.nla_tracks: tr.mute = tr.name != 'Point'
    # Blender-only look: stepped light in the materials, ink outline from a flipped shell
    def toon(m, tint, ramp):
        nt = m.node_tree; t = next(n for n in nt.nodes if n.type == 'TEX_IMAGE'); o_ = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); N_ = nt.nodes.new
        df = N_('ShaderNodeBsdfDiffuse'); s2r = N_('ShaderNodeShaderToRGB'); cr = N_('ShaderNodeValToRGB'); mu = N_('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; mx = N_('ShaderNodeMix'); mx.data_type = 'RGBA'; em = N_('ShaderNodeEmission')
        sock_ = lambda n, k, io: [x for x in getattr(n, io) if x.type == 'RGBA'][k]
        df.inputs['Color'].default_value = (1, 1, 1, 1); e_ = cr.color_ramp.elements; e_[0].position, e_[1].position = ramp; e_[0].color, e_[1].color = (0, 0, 0, 1), (1, 1, 1, 1); L_ = nt.links.new
        sock_(mu, 1, 'inputs').default_value = tint; L_(t.outputs['Color'], sock_(mu, 0, 'inputs')); L_(df.outputs[0], s2r.inputs[0]); L_(s2r.outputs[0], cr.inputs[0]); L_(cr.outputs[0], mx.inputs[0]); L_(sock_(mu, 0, 'outputs'), sock_(mx, 0, 'inputs')); L_(t.outputs['Color'], sock_(mx, 1, 'inputs')); L_(sock_(mx, 0, 'outputs'), em.inputs[0])
        if m.name == 'FaceDecals':
            tr, ms = N_('ShaderNodeBsdfTransparent'), N_('ShaderNodeMixShader'); L_(t.outputs['Alpha'], ms.inputs[0]); L_(tr.outputs[0], ms.inputs[1]); L_(em.outputs[0], ms.inputs[2]); L_(ms.outputs[0], o_.inputs[0])
        else: L_(em.outputs[0], o_.inputs[0])
    lin = lambda h: tuple((int(h[i:i+2], 16)/255)**2.2 for i in (0, 2, 4))+(1,)
    for k, tn, ik in (('skin', 'eeb9a8', '8a4a40'), ('face', 'f2d8d0', None), ('hair', '95505a', '4a1a1c'), ('cloth', '987da0', '2c141c')):
        toon(M[k], lin(tn), (.42, .50))
        if ik:
            im_ = bpy.data.materials.new('Ink'+k.title()); im_.use_nodes = True; nt = im_.node_tree; em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = lin(ik); nt.links.new(em.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0]); im_.use_backface_culling = True; im_.use_backface_culling_shadow = True
            for p in parts:
                if p.mat == k and p.name != 'Shorts':
                    ob = bpy.data.objects[p.name]; ob.data.materials.append(im_); so = ob.modifiers.new('Outline', 'SOLIDIFY'); so.thickness = .0011; so.offset = 1; so.use_flip_normals = True; so.use_rim = False; so.material_offset = 1
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); col.objects.link(sun); sun.data.energy = 3.0; sun.data.use_shadow = False; sun.rotation_euler = (math.radians(52), 0, math.radians(-28))
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')); col.objects.link(cam); cam.data.lens = 85; cam.location = (1.75, -4.4, 1.10); cam.rotation_euler = (math.radians(86.6), 0, math.radians(21.7)); sc_.camera = cam
    w_ = bpy.data.worlds.new('World'); sc_.world = w_; w_.color = (.75, .80, .84); w_.use_nodes = True; bg = next(n for n in w_.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.74, .80, .83, 1); bg.inputs[1].default_value = .35
    sc_.render.engine = 'BLENDER_EEVEE'; sc_.render.resolution_x, sc_.render.resolution_y = 900, 1500; sc_.view_settings.view_transform = 'Standard'
    for i in bpy.data.images:
        if i.source == 'FILE' and i.filepath: i.pack()
    bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(OUT, 'character.blend')), compress=True)
print('tris', tris, sum(tris.values())); print('done')
