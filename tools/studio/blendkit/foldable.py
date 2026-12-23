"""blendkit/foldable: a self-made, logo-free book-style foldable phone (generic proportions), same rig and look as laptop.py.
Shots: flap (one full open-close-open cycle, loopable), show (flat open, screen on, slow orbit), jam (sand on the hinge: it closes, stops short, trembles).
Run: python foldable.py '{"shot":"flap","out":"/dir/f_","dur":1.07,"fps":15,...}'  ("frames" for sparse rendering, "still" for one frame)."""
import os, sys, random
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laptop.py")).read()
exec(SRC.split("W, D, H = 3.13")[0])                                   # helpers and scene from laptop.py
HW, D, TH = 1.16, 2.16, 0.058                                          # one half: width, height, thickness
ti = mat("ti", P["body"], 1.0, 0.30, bump=0.10); glass = mat("glass", (0.004, 0.004, 0.005), 0.0, 0.05, coat=1.0)
hing = mat("hing", [c * 1.25 for c in P["body"]], 1.0, 0.22)
root = bpy.data.objects.new("root", None); COL.objects.link(root)
halves = []; emits = []
for s in (-1, 1):
    piv = bpy.data.objects.new(f"piv{s}", None); COL.objects.link(piv); piv.parent = root; piv.location = (0, 0, 0.075)
    prism("half", HW, D, TH, 0.12, ti, 0.014, piv, (s * (HW / 2 + 0.030), 0, -TH))
    prism("bz", HW - 0.03, D - 0.05, 0.003, 0.10, glass, 0, piv, (s * (HW / 2 + 0.018), 0, 0.0002))
    # inner screen: each half shows its half of one picture
    sw, sd = HW - 0.045, D - 0.11
    bm = bmesh.new(); vs = [bm.verts.new((px, py, 0)) for px, py in rr(sw, sd, 0.07)]; f = bm.faces.new(vs); uv = bm.loops.layers.uv.new("uv")
    for l in f.loops: l[uv].uv = ((l.vert.co.x / sw + 0.5) * 0.5 + (0.5 if s > 0 else 0.0), l.vert.co.y / sd + 0.5)
    me = bpy.data.meshes.new("scr"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("scr", me); COL.objects.link(o)
    m_, b_ = screen_mat(P["screen"], 1.7); me.materials.append(m_); emits.append(b_); o.parent = piv; o.location = (s * (HW / 2 + 0.010), 0, 0.0042)
    # camera-free back: a plain glass strip, so the outside is not empty when closed
    prism("strip", HW - 0.10, 0.36, 0.004, 0.08, glass, 0.001, piv, (s * (HW / 2 + 0.03), D / 2 - 0.27, -TH - 0.0042))
    halves.append((s, piv))
bpy.ops.mesh.primitive_cylinder_add(radius=0.056, depth=D - 0.16, location=(0, 0, 0.056), rotation=(math.pi / 2, 0, 0), vertices=48)
cy = bpy.context.object; cy.data.materials.append(hing); cy.parent = root
for p in cy.data.polygons: p.use_smooth = True
grains = []
if P["shot"] == "jam":                                                 # sand: a few shared meshes, many linked copies
    rnd = random.Random(7); sand = [mat(f"sand{i}", c, 0.0, 0.8) for i, c in enumerate(((0.55, 0.33, 0.14), (0.66, 0.44, 0.21), (0.40, 0.23, 0.10), (0.75, 0.56, 0.32)))]
    base = []
    for i in range(8):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1); g = bpy.context.object
        for v in g.data.vertices: v.co *= rnd.uniform(0.72, 1.15)
        g.data.materials.append(sand[i % 4]); base.append(g.data); bpy.data.objects.remove(g)
    def grain(x, y, z, r, parent=None):
        o = bpy.data.objects.new("g", rnd.choice(base)); COL.objects.link(o); o.scale = (r, r, r); o.location = (x, y, z); o.rotation_euler = [rnd.uniform(0, 6) for _ in range(3)]
        if parent: o.parent = parent
        return o
    for _ in range(2600):                                              # heaped along the hinge
        y = rnd.gauss(-0.25, 0.42); h = max(0, 1 - abs(y + 0.25) / 1.0); x = rnd.gauss(0, 0.055 + 0.05 * h); r = rnd.uniform(0.005, 0.015)
        if abs(y) < D / 2 - 0.05: grain(x, y, 0.085 + rnd.random() * 0.115 * h * max(0, 1 - abs(x) / 0.2) + r, r)
    for s, piv in halves:
        for _ in range(900):                                           # scattered on the screens
            x = s * abs(rnd.gauss(0.10, 0.30)); y = rnd.gauss(-0.2, 0.55); r = rnd.uniform(0.003, 0.010)
            if 0.03 < abs(x) < HW - 0.05 and abs(y) < D / 2 - 0.08: grain(x, y, 0.006 + r * .7, r, piv)
    for _ in range(1500):                                               # spilled on the table
        a = rnd.uniform(0, 6.283); q = abs(rnd.gauss(0, 1.0)); r = rnd.uniform(0.003, 0.012); grain(q * math.cos(a) * 1.3, -0.4 + q * math.sin(a) * 1.2, -0.012 + r * .8, r)
exec("# floor" + SRC.split("# floor")[1].split("def pose(t):")[0])


for o_ in (key_l, rim, top): o_.visible_camera = False                 # the lamps light the scene but are never in the picture
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.46   # soft pools of light on the table, no hard-edged mirror image of a lamp


def fold(deg):
    """0 = flat open, 180 = shut; the right half stays low, the left one does most of the travel"""
    for s, piv in halves:
        a = deg * (0.90 if s < 0 else 0.10); piv.rotation_euler = (0, math.radians(a if s < 0 else -a), 0)


def pose(t):
    u = t / P["dur"]
    if P["shot"] == "flap":
        c_ = 0.5 - 0.5 * math.cos(2 * math.pi * u); fold(172 * c_ ** 0.9)
        for b in emits: b.inputs["Emission Strength"].default_value = 1.7
        cam.lens = 50; tgt.location = (0.0, 0.0, 0); orbit(-20, 24, 7.3, 0.62); root.rotation_euler = (0, 0, math.radians(-10)); key_l.location.x = -2.6
    elif P["shot"] == "show":
        fold(4); cam.lens = 58; tgt.location = (0, 0.0, 0); orbit(-26 + 16 * ease(u), 34 + 10 * ease(u), 8.4 - 1.0 * ease(u), 0.12); root.rotation_euler = (0, 0, math.radians(-14 + 8 * u)); key_l.location.x = -3.0 + 2.6 * u
        for b in emits: b.inputs["Emission Strength"].default_value = 1.7
    else:
        k = min(1, u / 0.42); a = 34 + 114 * (1 - (1 - k) ** 2.2)
        if k >= 1: v = (u - 0.42) * P["dur"]; a += 7 * math.exp(-5 * v) * math.cos(26 * v) - 7 * math.exp(-5 * v) * 0
        fold(a); cam.lens = 60; tgt.location = (0.30 + 0.28 * ease(u), -0.5, 0); orbit(6 + 14 * u, 15, 6.9 - 0.7 * ease(u), 0.42); root.rotation_euler = (0, 0, math.radians(-4)); key_l.location.x = -3.0 + 1.6 * u
        for b in emits: b.inputs["Emission Strength"].default_value = 1.5


exec("S.render.engine" + SRC.split("S.render.engine", 1)[1])
