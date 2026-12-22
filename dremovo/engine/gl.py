"""Software-GL renderer: shadows, planar reflection, MSAA HDR forward, outlines, SSAO, DOF, bloom, grade."""
import os, numpy as np, moderngl
HERE = os.path.dirname(__file__)
W, H = 1920, 1080


def look(eye, tgt, up=(0, 1, 0), roll=0.0):
    eye, tgt = np.asarray(eye, float), np.asarray(tgt, float)
    f = tgt - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    if roll:
        c, s = np.cos(roll), np.sin(roll); r, u = r * c + u * s, u * c - r * s
    M = np.eye(4); M[0, :3], M[1, :3], M[2, :3] = r, u, -f; M[:3, 3] = -M[:3, :3] @ eye
    return M


def persp(fovy, asp, n, f):
    t = 1 / np.tan(fovy / 2); M = np.zeros((4, 4)); M[0, 0] = t / asp; M[1, 1] = t
    M[2, 2] = (f + n) / (n - f); M[2, 3] = 2 * f * n / (n - f); M[3, 2] = -1
    return M


def ortho(r, n, f):
    M = np.eye(4); M[0, 0] = M[1, 1] = 1 / r; M[2, 2] = -2 / (f - n); M[2, 3] = -(f + n) / (f - n); return M


BIAS = np.array([[.5, 0, 0, .5], [0, .5, 0, .5], [0, 0, .5, .5], [0, 0, 0, 1]])


class Look:
    """Everything that defines light + grade of a scene. Copy and tweak per shot."""
    def __init__(s, **k):
        s.key = (0.4, 0.7, 0.5, 0.0); s.keyC = (1.0, .95, .85); s.keyR = 6.0
        s.ambS = (.45, .5, .6); s.ambG = (.25, .22, .2); s.rimC = (.6, .65, .75)
        s.fogC = (.6, .65, .72, .012); s.fogP = (.12, 0., 3., .5); s.fogS = (.3, .25, .2)
        s.lights = []; s.shSoft = 2.5; s.shStr = 1.0; s.wind = (.10, 0, .04)
        s.sky = 0; s.skyRot = 0.; s.skyGain = 1.; s.sunC = (0, 0, 0); s.fogSky = 7.
        s.wet = .52; s.emis = 1.; s.expo = 1.0; s.sat = 1.08; s.contrast = 1.06; s.vig = .35; s.grain = .018
        s.lift = (0, 0, .01); s.gain = (1, 1, 1); s.tintS = (1, 1, 1); s.tintH = (1, 1, 1)
        s.bloom = .55; s.bloomT = .9; s.ca = .0; s.fade = 0.; s.fadeC = (0, 0, 0); s.ssao = 1.2; s.eyeGlow = .25
        s.reflect = True; s.shadowR = 5.; s.shadowFar = 34.
        s.__dict__.update(k)

    def copy(s, **k):
        n = Look(); n.__dict__.update({a: (list(b) if isinstance(b, list) else b) for a, b in s.__dict__.items()}); n.__dict__.update(k); return n


def mix_look(a, b, t):
    o = a.copy()
    for k, v in a.__dict__.items():
        w = b.__dict__[k]
        if k == 'lights': continue
        if isinstance(v, tuple): o.__dict__[k] = tuple(np.array(v) * (1 - t) + np.array(w) * t)
        elif isinstance(v, float): o.__dict__[k] = v * (1 - t) + w * t
    return o


def lod_index(m, cell):
    """coarser triangle list over the same vertices: vertices of one cell, material and side collapse onto one representative"""
    v = np.asarray(m['v'], float); nn = np.asarray(m['n'], float); q = np.floor(v / cell).astype(np.int64); ax = np.abs(nn).argmax(1); sd = nn[np.arange(len(v)), ax] > 0
    k = np.asarray(m['m'])[:, 1].astype(np.int64); bn = m['b'][:, 0].astype(np.int64) if 'b' in m else np.zeros(len(v), np.int64); ch = np.round(np.asarray(m['c'])[:, :3].mean(1) * 5).astype(np.int64)
    key = (((((((q[:, 0] + 2048) * 4096 + q[:, 1] + 2048) * 4096 + q[:, 2] + 2048) * 16 + k % 16) * 6 + ax * 2 + sd) * 97 + bn % 97) * 7 + ch % 7).astype(np.uint64)
    _, first, inv = np.unique(key, return_index=True, return_inverse=True); f = first[inv.ravel()][m['f']]; return f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])].astype('i4')


KINDS = dict(env=(0, 1, 3), char=(0, 10, 11))


class Multi:
    def __init__(s): s.v = {}
    def render(s, k=None): [v.render() for i, v in s.v.items() if k is None or i == k]


class Batch:
    """One drawable. pos/nrm live in a dynamic buffer, everything else is static."""
    def __init__(s, R, m, dynamic=False, outline=False, lod=0.):
        ctx = R.ctx; n = len(m['v']); s.n = n; s.R = R
        s.dyn = ctx.buffer(reserve=n * 24, dynamic=dynamic)
        c = np.clip(np.asarray(m['c'], 'f4'), 0, 1); st = np.zeros(n, dtype=[('c', 'u1', 4), ('uv', 'f4', 2), ('m', 'f4', 4), ('o', 'f4')])
        st['c'] = (c * 255 + .5).astype('u1'); st['uv'] = m['uv']; st['m'] = m['m']; st['o'] = m.get('o', np.zeros(n, 'f4'))
        s.st = ctx.buffer(st.tobytes()); f = m['f'].astype('i4'); s.nf = len(f)
        s.ib = ctx.buffer(f.tobytes()); s.set(m['v'], m['n'])
        lay = [(s.dyn, '3f 3f', 'in_p', 'in_n'), (s.st, '4f1 2f 4f 4x', 'in_c', 'in_uv', 'in_m')]
        def vaos(f, ib):
            k = np.asarray(m['m'])[f[:, 2], 1]; k = (k + .5).astype(int); o = {'depth': ctx.vertex_array(R.prog['depth'], lay, ib, skip_errors=True)}
            for fam, ks in KINDS.items():
                q = Multi(); o[fam] = q
                for i in ks:
                    g = f[k == i] if i else f[~np.isin(k, ks[1:])]
                    if len(g): q.v[i] = (ctx.vertex_array(R.prog[f'{fam}{i}'], lay, ctx.buffer(g.tobytes()), skip_errors=True))
            return o
        s.vao = vaos(f, s.ib)
        if outline:
            s.vao['outline'] = ctx.vertex_array(R.prog['outline'], [(s.dyn, '3f 3f', 'in_p', 'in_n'), (s.st, '4f1 2f 4f 1f', 'in_c', 'in_uv', 'in_m', 'in_o')], s.ib, skip_errors=True)
        s.lod = {k: v for k, v in s.vao.items()}; s.cell = lod
        if lod:
            g = lod_index(m, lod); s.nl = len(g); s.ib2 = ctx.buffer(g.tobytes()); s.lod = vaos(g, s.ib2)
            if outline: s.lod['outline'] = ctx.vertex_array(R.prog['outline'], [(s.dyn, '3f 3f', 'in_p', 'in_n'), (s.st, '4f1 2f 4f 1f', 'in_c', 'in_uv', 'in_m', 'in_o')], s.ib2, skip_errors=True)
        s.lo, s.hi = m['v'].min(0), m['v'].max(0)

    def set(s, v, n):
        a = np.empty((s.n, 6), 'f4'); a[:, :3] = v; a[:, 3:] = n; s.dyn.write(a.tobytes()); s.lo, s.hi = v.min(0), v.max(0)


class CharDraw:
    """Character draw item: batches + per-character uniforms."""
    def __init__(s, body, face=None, faceTex=None, reflect=True):
        s.body, s.face, s.faceTex = body, face, faceTex; s.headP = (0, 0, 0); s.faceDir = (0, 0, 1); s.headUp = (0, 1, 0)
        s.eyeGlow = None; s.dim = 1.; s.reflect = reflect; s.hairHi = (1, .9, .8); s.visible = True


class Renderer:
    def __init__(s, w=W, h=H, msaa=4, shadow=2048):
        s.w, s.h = w, h
        s.ctx = ctx = moderngl.create_standalone_context(backend='egl')
        rd = lambda f: open(os.path.join(HERE, 'shaders', f)).read()
        com = rd('common.glsl'); V = '#version 430\n'
        P = lambda v, f: ctx.program(vertex_shader=v, fragment_shader=f)
        mv = V + rd('main.vert'); kind = lambda k: com.replace(V, V + f'#define KIND {k}\n', 1)      # one specialised shader per material family
        s.prog = dict(**{f'env{k}': P(mv, kind(k) + rd('env.frag')) for k in KINDS['env']}, **{f'char{k}': P(mv, kind(k) + rd('char.frag')) for k in KINDS['char']}, depth=P(mv, V + rd('depth.frag')),
                      outline=P(V + rd('outline.vert'), com + rd('outline.frag')), sky=P(rd('quad.vert'), com + rd('sky.frag')),
                      sprite=P(V + rd('sprite.vert'), V + rd('sprite.frag')), post=P(rd('quad.vert'), V + rd('post.glsl')))
        s.quad = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], 'f4').tobytes())
        s.qsky = ctx.vertex_array(s.prog['sky'], [(s.quad, '2f', 'in_p')]); s.qpost = ctx.vertex_array(s.prog['post'], [(s.quad, '2f', 'in_p')], skip_errors=True)
        rb = lambda sz: ctx.framebuffer([ctx.renderbuffer(sz, 4, samples=msaa, dtype='f2')], ctx.depth_renderbuffer(sz, samples=msaa)) if msaa else ctx.framebuffer([ctx.texture(sz, 4, dtype='f2')], ctx.depth_renderbuffer(sz))
        def tx(sz, c=4, dt='f2'):
            t = ctx.texture(sz, c, dtype=dt); t.repeat_x = t.repeat_y = False; t.filter = (moderngl.LINEAR, moderngl.LINEAR); return ctx.framebuffer([t])
        s.ms = rb((w, h)); s.hdr = tx((w, h)); s.hdr2 = tx((w, h)); hw = (w // 2, h // 2)
        s.refl = ctx.framebuffer([ctx.texture(hw, 4, dtype='f2')], ctx.depth_renderbuffer(hw)); s.refl.color_attachments[0].repeat_x = s.refl.color_attachments[0].repeat_y = False
        s.h0, s.h1, s.ao0, s.ao1 = tx(hw), tx(hw), tx(hw, 1), tx(hw, 1)
        s.bl = [tx((max(w >> i, 8), max(h >> i, 8))) for i in range(1, 7)]; s.bu = [tx((max(w >> i, 8), max(h >> i, 8))) for i in range(1, 7)]
        s.out = tx((w, h), 3, 'f1'); s.sh = []
        s.pre = tx((w, h), 3, 'f1'); s.sh = []
        for sz in (shadow, shadow):
            d = ctx.depth_texture((sz, sz)); d.compare_func = '<='; d.filter = (moderngl.LINEAR, moderngl.LINEAR); d.repeat_x = d.repeat_y = False; s.sh.append(ctx.framebuffer(depth_attachment=d))
        s.skies = []; s.noise = None; s.black = ctx.texture((1, 1), 4, b'\0' * 4); s.envT = s.charT = None
        s.env, s.sprites = [], []

    def tex2d(s, a, mip=True, aniso=4):
        a = np.ascontiguousarray(a); t = s.ctx.texture((a.shape[1], a.shape[0]), a.shape[2], a.tobytes())
        if mip: t.build_mipmaps(); t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.anisotropy = aniso
        return t

    def texarr(s, L, aniso=4):
        a = np.ascontiguousarray(np.stack(L)); n, h, w, c = a.shape; t = s.ctx.texture_array((w, h, n), c, a.tobytes())
        t.build_mipmaps(); t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.anisotropy = aniso; return t

    def _u(s, p, **k):
        for a, v in k.items():
            if a in p:
                p[a].value = tuple(map(float, v)) if isinstance(v, (tuple, list, np.ndarray)) else v

    def _m(s, p, n, M):
        if n in p: p[n].write(np.asarray(M, 'f4').T.tobytes())

    def frame(s, cam, L, env, chars, sprites=None, t=0., post=True):
        """cam: dict(eye,tgt,fov(deg vertical),roll,focus,blur(px at full res),maxblur). env: list[Batch]. chars: list[CharDraw]."""
        ctx = s.ctx; G = moderngl; w, h = s.w, s.h
        eye = np.asarray(cam['eye'], float); Vw = look(eye, cam['tgt'], roll=cam.get('roll', 0)); fov = np.radians(cam['fov'])
        Pj = persp(fov, w / h, cam.get('near', .06), 400.); VP = Pj @ Vw; F = -Vw[2, :3]
        # ---- shadow cascades
        kp = np.array(L.key, float); foc = np.asarray(cam.get('shc', cam['tgt']), float); SM = []
        for i, rad in enumerate((cam.get('shR', L.shadowR), L.shadowFar)):
            if kp[3] > .5:
                v = look(kp[:3], kp[:3] + np.array([.001, -1, .002]) if i or not cam.get('keyAim') else cam['keyAim'], up=(0, 0, 1)); p = persp(np.radians(L.__dict__.get('keyFov', 150.)), 1, .12, 14.)
            else:
                d = kp[:3] / np.linalg.norm(kp[:3]); c = foc if i == 0 else foc * [1, 0, 1]
                v = look(c + d * 60, c, up=(0, 1, .001) if abs(d[1]) < .98 else (0, 0, 1)); sz = s.sh[i].size[0]
                tx = v[:3, :3] @ c + v[:3, 3]; q = 2 * rad / sz; v[0, 3] -= tx[0] - np.round(tx[0] / q) * q if 0 else 0
                p = ortho(rad, 5., 120.)
            SM.append(p @ v)
        ctx.enable(G.DEPTH_TEST); ctx.disable(G.CULL_FACE); ctx.disable(G.BLEND)
        dp = s.prog['depth']; s._u(dp, depthOnly=1, T=0, time=t, wind=L.wind, xf=(0, 0, 0, 1), clipY=-100.); s.envT.use(0)
        for i in range(2):
            s.sh[i].use(); s.sh[i].clear(depth=1.)
            if kp[3] > .5 and i: break
            s._m(dp, 'SMVP', SM[i])
            for b in env:
                if getattr(b, 'cast', True) and _vis(SM[i], b): b.vao['depth'].render()
            for c in chars:
                if c.visible and (i == 0 or not kp[3] > .5):
                    for b in c.body + ([c.face] if c.face else []):
                        if _vis(SM[i], b): b.lod['depth'].render()
        # ---- shared uniforms
        lp = np.zeros((14, 4), 'f4'); lc = np.zeros((14, 4), 'f4'); ls = L.lights[:14]
        for i, (p, r, c) in enumerate(ls): lp[i] = (*p, r); lc[i, :3] = c
        kd = kp.copy()
        if kd[3] < .5: kd[:3] /= np.linalg.norm(kd[:3])
        def setup(VP, cp, F, vw, vh, low, clip):
            for n in ('env0', 'env1', 'env3', 'char0', 'char10', 'char11', 'outline', 'sky'):
                p = s.prog[n]; s._m(p, 'VP', VP); s._m(p, 'SM0', BIAS @ SM[0]); s._m(p, 'SM1', BIAS @ SM[1 if len(SM) > 1 and kp[3] < .5 else 0])
                s._u(p, cam=cp, camF=F, time=float(t), keyP=kd, keyC=L.keyC, keyR=L.keyR, ambS=L.ambS, ambG=L.ambG, rimC=L.rimC, fogC=L.fogC, fogP=L.fogP, fogS=L.fogS,
                     nL=len(ls), S0=4, S1=5, shSoft=L.shSoft, shStr=L.shStr, noiseT=3, T=0, faceT=1, reflT=2, vp=(vw, vh), wet=L.wet, emis=L.emis, wind=L.wind,
                     depthOnly=0, xf=(0, 0, 0, 1), lowq=low, clipY=clip, charDim=1., pxw=float(2 * np.tan(fov / 2) / vh * 1.55), skyT=6, skyRot=L.skyRot, skyGain=L.skyGain, sunC=L.sunC, fogSky=L.fogSky,
                     sunD=kd[:3] if kd[3] < .5 else (0, 1, 0))
                if 'Lp' in p: p['Lp'].write(lp.tobytes())
                if 'Lc' in p: p['Lc'].write(lc.tobytes())
                s._m(p, 'iVP', np.linalg.inv(VP))
            p = s.prog['sprite']; s._m(p, 'VP', VP); s._u(p, T=0, noiseT=3, ambS=L.ambS, keyC=L.keyC, time=float(t), clipY=clip)
        s.noise.use(3); s.sh[0].depth_attachment.use(4); s.sh[1].depth_attachment.use(5); s.skies[L.sky].use(6)
        def scene(VP, low):
            s.envT.use(0); vis = [b for b in env if _vis(VP, b)]; cv = []
            for c in chars:
                if not c.visible or (low and not c.reflect): continue
                q = c.body[0]; dz = max((np.asarray((q.lo + q.hi) / 2) - eye) @ F, .1); far = low or q.cell / dz / (2 * np.tan(fov / 2)) * h < 1.1
                cv.append((c, [(b, b.lod if far else b.vao) for b in c.body + ([c.face] if c.face else []) if _vis(VP, b)]))
            # nearest first: characters, solid set, foliage, sky — hidden pixels are rejected before shading
            s.charT.use(0)
            for c, bs in cv:
                for cp in (s.prog['char0'], s.prog['char10'], s.prog['char11']): s._u(cp, faceDir=c.faceDir, headUp=c.headUp, headP=c.headP, eyeGlow=L.eyeGlow if c.eyeGlow is None else c.eyeGlow, charDim=c.dim, hairHi=c.hairHi)
                s._u(s.prog['outline'], charDim=c.dim)
                if c.faceTex: c.faceTex.use(1)
                for b, q in bs: q['char'].render()
                if not low:
                    ctx.enable(G.CULL_FACE); ctx.cull_face = 'front'
                    for b, q in bs:
                        if 'outline' in q: q['outline'].render()
                    ctx.disable(G.CULL_FACE)
            s.envT.use(0)
            for i in (0, 3, 1):
                for b in vis: b.vao['env'].render(i)
            ctx.depth_func = '<='; s.qsky.render(); ctx.depth_func = '<'
        # ---- planar reflection about y=0
        if L.reflect:
            Mr = np.diag([1., -1, 1, 1]); VPr = Pj @ Vw @ Mr; er = eye * [1, -1, 1]; Fr = F * [1, -1, 1]
            s.refl.use(); s.refl.clear(0, 0, 0, 0, depth=1.); s.black.use(2); ctx.enable_direct(0x3000)
            setup(VPr, er, Fr, w // 2, h // 2, 1, 0.02); scene(VPr, 1); s._sprites(sprites, VPr); ctx.disable_direct(0x3000)
        # ---- main
        s.ms.use(); s.ms.scissor = None; s.ms.clear(*L.fogC[:3], 900., depth=1.); s.ms.scissor = cam.get('scissor'); setup(VP, eye, F, w, h, 0, -100.)
        s.refl.color_attachments[0].use(2) if L.reflect else s.black.use(2)
        scene(VP, 0); s._sprites(sprites, VP)
        ctx.disable(G.DEPTH_TEST)
        s.ms.scissor = None; ctx.copy_framebuffer(s.hdr, s.ms)
        return s.finish(cam, L, fov, t) if post else None

    def _sprites(s, sp, VP):
        if not sp: return
        ctx = s.ctx; ctx.enable(moderngl.BLEND); s.ms.depth_mask = False; s.refl.depth_mask = False; s.envT.use(0)
        ctx.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ZERO, moderngl.ONE)
        for v in sp:
            if v is None or not len(v['v']): continue
            n = len(v['v']); a = np.concatenate([v['v'], v['uv'], v['c'], v['m']], 1).astype('f4')
            vb = ctx.buffer(a.tobytes()); ib = ctx.buffer(v['f'].astype('i4').tobytes())
            va = ctx.vertex_array(s.prog['sprite'], [(vb, '3f 2f 4f 4f', 'in_p', 'in_uv', 'in_c', 'in_m')], ib, skip_errors=True); va.render()
            va.release(); vb.release(); ib.release()
        s.ms.depth_mask = True; s.refl.depth_mask = True; ctx.disable(moderngl.BLEND)

    def _p(s, dst, mode, A=None, B=None, C=None, **k):
        p = s.prog['post']; dst.use()
        for i, x in enumerate((A, B, C)):
            if x is not None: x.color_attachments[0].use(i)
        s._u(p, mode=mode, A=0, B=1, C=2, px=(1 / A.width, 1 / A.height), **k); s.qpost.render()

    def finish(s, cam, L, fov, t):
        w, h = s.w, s.h; th = np.tan(fov / 2)
        s._p(s.ao0, 6, s.hdr, P=(th * w / h, th, .28, L.ssao)); s._p(s.ao1, 7, s.ao0, s.hdr)
        P = (cam.get('focus', 5.), cam.get('blur', 0.) * h / 1080, cam.get('maxblur', 22.) * h / 1080, 0)
        s._p(s.h0, 0, s.hdr, P=P); s._p(s.h1, 1, s.h0, P=P); s._p(s.hdr2, 2, s.hdr, s.h1, s.ao1, P=P)
        s._p(s.bl[0], 3, s.hdr2, P=(L.bloomT, 0, 0, 0))
        for i in range(1, 6): s._p(s.bl[i], 4, s.bl[i - 1])
        s._p(s.bu[5], 4, s.bl[5])
        for i in range(4, -1, -1): s._p(s.bu[i], 5, s.bu[i + 1], s.bl[i], Q=(.55, 0, 0, 0))
        s._p(s.pre, 8, s.hdr2, s.bu[0], time=float(t), lift=L.lift, gain=L.gain, tintS=L.tintS, tintH=L.tintH, sat=L.sat, contrast=L.contrast, vig=L.vig, grain=L.grain, expo=L.expo, bloomK=L.bloom * .16, ca=L.ca, fade=L.fade, fadeC=L.fadeC)
        s._p(s.out, 9, s.pre, time=float(t), grain=L.grain)
        a = np.frombuffer(s.out.read(components=3, alignment=1), 'u1').reshape(h, w, 3)
        return a[::-1]


def _vis(VP, b):
    lo, hi = b.lo, b.hi
    c = np.array([[x, y, z, 1] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ VP.T
    w = c[:, 3:4]; a = c[:, :3]
    return not ((a < -w).all(0).any() or (a > w).all(0).any())
