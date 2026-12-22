"""Animation clips. Every rotation is given about the model's own axes (front -Y, up Z, her left +X)."""
import math, numpy as np, bpy
from mathutils import Quaternion, Vector, Matrix
R = lambda ax, a: Quaternion(Vector(ax), a)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1); unit = lambda v: np.asarray(v, float)/np.linalg.norm(v); NF, STEP = 120, 5

def aim(d0, n0, d1, n1):
    """Rotation taking direction d0 (with side vector n0) to d1 (with side vector n1)."""
    def fr(d, n): d = unit(d); n = np.asarray(n, float); n = unit(n-(n@d)*d); return np.stack([d, n, np.cross(d, n)], 1)
    return Matrix((fr(d1, n1)@fr(d0, n0).T).tolist()).to_quaternion()

def make_clips(rig, face, tail, SH, EL, WR):
    pb = rig.pose.bones; rest = {b.name: b.bone.matrix_local.to_quaternion() for b in pb}; head = {b.name: np.array(b.bone.head_local) for b in pb}; par = {b.name: b.parent.name if b.parent else None for b in pb}
    for b in pb: b.rotation_mode = 'QUATERNION'
    def glob(L, n):                      # accumulated turn of bone n
        q = Quaternion()
        while n: q = L.get(n, Quaternion()) @ q; n = par[n]
        return q
    def where(L, n):                     # posed position of the head of bone n
        chain = []
        while n: chain.append(n); n = par[n]
        chain.reverse(); p = head[chain[0]].copy()
        for a, b in zip(chain, chain[1:]): p = p+np.array(glob(L, a) @ Vector(head[b]-head[a]))
        return p
    def curl(L, S, s, f, a1, a2, a3):
        for i, a in enumerate((a1, a2, a3)): L[f'{f}.0{i+1}.{S}'] = R(Y, s*math.radians(a))
    def relax(L, S, s, k=1.):
        for f, a in (('index', 7), ('middle', 11), ('ring', 14), ('pinky', 17)): curl(L, S, s, f, a*k, a*1.5*k, a*k)
        L['thumb.01.'+S] = R(Y, s*.10*k); L['thumb.02.'+S] = R(Y, s*.15*k)
    def arm(L, S, s, wrist, pole, hand_dir, palm, twist=.5):
        """Two-bone reach: wrist position, elbow side, then hand direction and palm normal."""
        m = np.array([s, 1, 1]); u, l = np.linalg.norm(EL-SH), np.linalg.norm(WR-EL); d0u, d0l, d0h = (EL-SH)*m, (WR-EL)*m, np.array([s*.10, 0, -1.]); p0 = np.array([-s, 0, 0.])
        a = where(L, 'upperArm.'+S); t = np.asarray(wrist, float)-a; D = min(np.linalg.norm(t), (u+l)*.999); t = unit(t); x = (u*u-l*l+D*D)/(2*D); h = math.sqrt(max(u*u-x*x, 0)); q = np.asarray(pole, float); q = unit(q-(q@t)*t)
        e = a+t*x+q*h; w = a+t*D; Dp = glob(L, par['upperArm.'+S]); front = np.array([0, -1., 0])
        Du = aim(d0u, front, e-a, w-e); L['upperArm.'+S] = Dp.inverted() @ Du
        pu = np.array(Du @ Vector(p0)); fd = unit(w-e); pu = np.array(aim(e-a, pu, fd, pu) @ Vector(pu)); pr = lambda v: unit(np.asarray(v)-(np.asarray(v)@fd)*fd)
        Dl = aim(d0l, p0, fd, pr(pu)*(1-twist)+pr(palm)*twist); L['lowerArm.'+S] = Du.inverted() @ Dl
        L['hand.'+S] = Dl.inverted() @ aim(d0h, p0, hand_dir, palm)

    def idle(t):
        s1, s2 = math.sin(t), math.sin(t-.9)
        L = {'spine': R(X, .006*s1), 'chest': R(Z, .010*math.sin(t+.6)) @ R(X, -.012*s1), 'neck': R(X, .006*s2), 'head': R(X, .010*s2) @ R(Y, .022*math.sin(t+.4)),
             'upperArm.L': R(Y, -.012*s1), 'upperArm.R': R(Y, .012*s1), 'lowerArm.L': R(X, -.05-.012*s2), 'lowerArm.R': R(X, -.05-.012*s2)}
        for i, b in enumerate(tail): L[b] = R(X, .012*math.sin(t-.5*i+.8)) @ R(Y, .020*math.sin(t-.5*i))
        for S in 'LR':
            for i in (1, 2): L[f'sideLock.{S}.00{i}'] = R(X, .012*math.sin(t-.6*i)) @ R(Y, .022*math.sin(t-.6*i))
        relax(L, 'L', 1); relax(L, 'R', -1); return L
    def point(t):                        # right index finger up, left hand on the hip
        L = idle(t); s1, s2 = math.sin(t), math.sin(t-.9)
        L['spine'] = R(Y, .030) @ R(X, .006*s1); L['chest'] = R(Z, .075+.006*s2) @ R(Y, .022) @ R(X, .020-.012*s1); L['neck'] = R(Y, -.030); L['head'] = R(Z, -.05) @ R(Y, -.085+.014*s2) @ R(X, .012*s1)
        L['shoulder.R'] = R(Y, .05); L['shoulder.L'] = R(Y, -.04)
        b = .006*s2; arm(L, 'R', -1, (-.205, -.150, 1.262+b), (-.75, .10, -.75), (.02, -.10, 1), (.55, -.80, 0), .7)
        curl(L, 'R', -1, 'index', -2, 3, 2)
        for f, k in (('middle', 1), ('ring', 1.02), ('pinky', 1.04)): curl(L, 'R', -1, f, 78*k, 96, 58)
        L['thumb.01.R'] = R(Y, -.78) @ R(X, .95); L['thumb.02.R'] = R(Y, -.10) @ R(X, .55)
        arm(L, 'L', 1, (.142, .020, .992), (1, .30, .1), (-.20, -.84, -.50), (-.93, .22, .0), .5)
        for f, a in (('index', 14), ('middle', 16), ('ring', 18), ('pinky', 20)): curl(L, 'L', 1, f, a, a, a*.7)
        return L
    def wave(t):
        L = idle(t); sw = math.sin(4*t)*.24; F = (0, -1, 0)
        e = lambda x, y, z: R(F, z) @ R(X, x) @ R(Z, y)
        L['shoulder.R'] = e(0, 0, -.10); L['upperArm.R'] = e(0, -.25, -.72); L['lowerArm.R'] = e(-.25, -.95, -1.72+sw); L['hand.R'] = e(0, -.25, sw*.4); L['head'] = R(F, .07) @ L['head']
        relax(L, 'R', -1, .5); return L

    sk = face.data.shape_keys; rig.animation_data_create(); sk.animation_data_create(); made = []
    for name, fn, blink, brow in (('Idle', idle, 70, 0), ('Point', point, 46, .45), ('Wave', wave, 88, .7)):
        for ob, tag in ((rig, ''), (sk, 'Face')): ob.animation_data.action = bpy.data.actions.new(name+tag)
        for fr in range(0, NF+1, STEP):
            L = fn(2*math.pi*fr/NF)
            for b in pb:
                q = rest[b.name].inverted() @ L.get(b.name, Quaternion()) @ rest[b.name]
                if b.name in made_last and made_last[b.name].dot(q) < 0: q.negate()
                made_last[b.name] = q; b.rotation_quaternion = q; b.keyframe_insert('rotation_quaternion', frame=fr)
        k = sk.key_blocks
        for fr, v in ((0, 0), (blink, 0), (blink+3, 1), (blink+7, 0), (NF, 0)): k['Blink'].value = v; k['Blink'].keyframe_insert('value', frame=fr)
        for fr in (0, NF): k['BrowsUp'].value = brow; k['BrowsUp'].keyframe_insert('value', frame=fr)
        for ob in (rig, sk):
            ad = ob.animation_data; act = ad.action; ad.action = None; tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, 0, act)
            if not st.action_slot: st.action_slot = act.slots[0]
    for ob in (rig, sk):
        for tr in ob.animation_data.nla_tracks: tr.mute = tr.name != 'Idle'
    return NF
made_last = {}
