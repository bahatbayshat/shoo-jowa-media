"""blendkit/laptop: a self-made, logo-free laptop rendered with Blender Cycles on CPU (launch-film look).
Run: /home/claude/ext/bpyenv/bin/python laptop.py '{"shot":"open","out":"/dir/f_","dur":2.5,"fps":30,"w":720,"h":1280,"samples":40,"still":1.2}'
Shots: open (lid opens, the screen lights the keys), hero (slow orbit, screen on), display (the screen's layers separate: glass, touch grid, OLED, shell), inside (deck, board + chip, batteries, bottom).
Units: 1 = 10 cm. Everything is generic: no brand marks, no copied wallpaper; label the shot «نموذج توضيحي» in the reel."""
import json, math, sys
import bpy, bmesh
from mathutils import Vector

P = {"shot": "open", "out": "/tmp/bk_", "dur": 2.5, "fps": 30, "w": 720, "h": 1280, "samples": 40, "still": None,
     "accent": [0.10, 0.89, 1.0], "body": [0.16, 0.165, 0.175], "screen": None, "start": 0.0, "threads": 2}
P.update(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})
ACC = P["accent"]
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
COL = S.collection


def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


def rr(w, d, r, n=10):
    pts = []
    for cx, cy, a0 in ((w/2-r, d/2-r, 0), (-w/2+r, d/2-r, 90), (-w/2+r, -d/2+r, 180), (w/2-r, -d/2+r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n); pts.append((cx + r*math.cos(a), cy + r*math.sin(a)))
    return pts


def prism(name, w, d, h, r, mat, bevel=0.0, parent=None, loc=(0, 0, 0), n=10):
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0)) for x, y in rr(w, d, r, n)]
    f = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in ex["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    me.materials.append(mat); ob.location = loc
    if bevel:
        b = ob.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3; b.limit_method = "ANGLE"; b.angle_limit = 0.8
        for p in me.polygons: p.use_smooth = True
    if parent: ob.parent = parent
    return ob


def mat(name, color, metallic=0.0, rough=0.5, emit=None, strength=0.0, coat=0.0, bump=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.03
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    if bump:
        nt = m.node_tree; nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 900
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.002
        nt.links.new(nz.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def screen_mat(path, strength):
    m = bpy.data.materials.new("screen"); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Roughness"].default_value = 0.08
    b.inputs["Specular IOR Level"].default_value = 0.35
    im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(path); im.extension = "EXTEND"
    nt.links.new(im.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = strength
    return m, b


def xray_mat(name, color, edge=2.2, body=0.04, power=2.6):
    """X-ray shell: bright rim (facing ratio), almost clear body."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); em = nt.nodes.new("ShaderNodeEmission")
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = power
    ad = nt.nodes.new("ShaderNodeMath"); ad.operation = "ADD"; ad.inputs[1].default_value = body; ad.use_clamp = True
    em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = edge
    nt.links.new(lw.outputs["Facing"], pw.inputs[0]); nt.links.new(pw.outputs[0], ad.inputs[0]); nt.links.new(ad.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return m


W, D, H = 3.13, 2.21, 0.105
X = P["shot"] in ("display", "inside")
alu = mat("alu", P["body"], 1.0, 0.33, bump=0.12)
deck = mat("deck", [c * 0.9 for c in P["body"]], 1.0, 0.38, bump=0.12)
key = mat("key", (0.012, 0.012, 0.014), 0.0, 0.42)
well = mat("well", (0.01, 0.01, 0.011), 0.0, 0.6)
glass = mat("glass", (0.004, 0.004, 0.005), 0.0, 0.05, coat=1.0)
pad = mat("pad", [c * 0.95 for c in P["body"]], 1.0, 0.27)

root = bpy.data.objects.new("root", None); COL.objects.link(root)
hinge = bpy.data.objects.new("hinge", None); COL.objects.link(hinge); hinge.parent = root
hinge.location = (0, D/2 - 0.03, H + 0.004)

if not X:
    prism("base", W, D, H, 0.13, alu, 0.022, root)
    prism("well", 2.76, 1.02, 0.004, 0.05, well, 0, root, (0, 0.42, H - 0.0005))
    # keyboard: 6 rows, 14 columns with real-looking widths
    rows = [[1]*14, [1]*13 + [1.5], [1.5] + [1]*13, [1.8] + [1]*11 + [1.8], [2.35] + [1]*10 + [2.35], [1, 1, 1, 1.25, 5.3, 1.25, 1, 1, 1, 1]]
    y = 0.42 + 0.51 - 0.085
    for ri, row in enumerate(rows):
        kh = 0.115 if ri == 0 else 0.150
        tot = sum(row); gap = 0.022; unit = (2.70 - gap * (len(row) - 1)) / tot; x = -1.35
        for kw in row:
            w = kw * unit
            prism("k", w, kh, 0.014, 0.02, key, 0.005, root, (x + w/2, y - (kh - 0.115)/2, H + 0.002), n=4); x += w + gap
        y -= kh + gap + (0 if ri else 0.004)
    prism("pad", 1.32, 0.82, 0.003, 0.05, pad, 0.0015, root, (0, -0.60, H - 0.0008))
    prism("lid", W, D, 0.042, 0.13, alu, 0.012, hinge, (0, -(D/2 - 0.03), 0.004))
    prism("bezel", W - 0.05, D - 0.05, 0.004, 0.11, glass, 0, hinge, (0, -(D/2 - 0.03), 0.0005))

    # screen plane (emissive) just under the lid, facing the keys
    sw, sd = W - 0.15, D - 0.17
    bm = bmesh.new(); vs = [bm.verts.new((px, py, 0)) for px, py in rr(sw, sd, 0.07)]; f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("uv")
    for l in f.loops: l[uv].uv = (l.vert.co.x / sw + 0.5, l.vert.co.y / sd + 0.5)
    me = bpy.data.meshes.new("scr"); bm.to_mesh(me); bm.free(); scr = bpy.data.objects.new("scr", me); COL.objects.link(scr)
    smat, sb = screen_mat(P["screen"], 0.0); me.materials.append(smat); scr.parent = hinge
    scr.location = (0, -(D/2 - 0.03) + 0.0, -0.0006); layers = []
else:
    TX = P.get("tex", "/home/claude/hf/bk")
    c1 = tuple(ACC); c2 = (1.0, 0.30, 0.08); L = []

    def img_plane(name, w, d, r, path, strength, z, parent, alpha=False, tint=(1, 1, 1), xy=(0, 0)):
        bm = bmesh.new(); vs = [bm.verts.new((px, py, 0)) for px, py in rr(w, d, r)]; f = bm.faces.new(vs)
        uv = bm.loops.layers.uv.new("uv")
        for l in f.loops: l[uv].uv = (l.vert.co.x / w + 0.5, l.vert.co.y / d + 0.5)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); COL.objects.link(o)
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; B = nt.nodes["Principled BSDF"]
        im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(path)
        B.inputs["Roughness"].default_value = 0.25
        if alpha:
            B.inputs["Base Color"].default_value = (*tint, 1); B.inputs["Emission Color"].default_value = (*tint, 1)
            nt.links.new(im.outputs["Alpha"], B.inputs["Alpha"])
        else:
            nt.links.new(im.outputs["Color"], B.inputs["Base Color"]); nt.links.new(im.outputs["Color"], B.inputs["Emission Color"])
        B.inputs["Emission Strength"].default_value = strength
        me.materials.append(m); o.location = (*xy, z); o.parent = parent; return o

    def rim_line(w, d, r, z, col, st, parent):
        """thin glowing edge that outlines a layer"""
        cu = bpy.data.curves.new("rim", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.0045; sp = cu.splines.new("POLY")
        pts = rr(w, d, r); sp.points.add(len(pts) - 1)
        for q, (px, py) in zip(sp.points, pts): q.co = (px, py, 0, 1)
        sp.use_cyclic_u = True; o = bpy.data.objects.new("rim", cu); COL.objects.link(o)
        cu.materials.append(mat("rim", (0, 0, 0), 0, 0.5, col, st)); o.location.z = z; o.parent = parent; return o

    def group(name, z, k):
        g = bpy.data.objects.new(name, None); COL.objects.link(g); g.parent = root; g.location.z = z; L.append((g, z, k)); return g

    clear = mat("clear", (0.9, 0.95, 1.0), 0.0, 0.02, coat=1.0); cb = clear.node_tree.nodes["Principled BSDF"]
    cb.inputs["Transmission Weight"].default_value = 1.0; cb.inputs["IOR"].default_value = 1.12
    if P["shot"] == "display":
        g = group("cover", 0.34, 2.6); prism("cover", W, D, 0.018, 0.13, clear, 0.005, g); rim_line(W, D, 0.13, 0.009, (0.75, 0.88, 1.0), 2.2, g)
        g = group("touch", 0.30, 1.72); img_plane("touch", W-0.12, D-0.12, 0.1, TX + "/grid.png", 2.6, 0, g, True, c2); rim_line(W-0.12, D-0.12, 0.1, 0, c2, 6.0, g)
        g = group("oled", 0.26, 0.84); prism("oledb", W-0.08, D-0.08, 0.012, 0.11, glass, 0.003, g, (0, 0, -0.0135)); img_plane("oled", W-0.14, D-0.14, 0.09, P["screen"], 1.5, 0.0, g); rim_line(W-0.08, D-0.08, 0.11, -0.006, c1, 3.0, g)
        g = group("shell", 0.20, 0.0); prism("shell", W, D, 0.045, 0.13, alu, 0.014, g)
    else:
        g = group("deck", 0.30, 2.1); prism("deckp", W, D, 0.03, 0.13, alu, 0.01, g); prism("wellp", 2.76, 1.02, 0.004, 0.05, well, 0, g, (0, 0.42, 0.029))
        prism("padp", 1.32, 0.82, 0.004, 0.05, pad, 0.0015, g, (0, -0.60, 0.0285)); y = 0.42 + 0.51 - 0.085
        for ri, row in enumerate([[1]*14, [1]*13 + [1.5], [1.5] + [1]*13, [1.8] + [1]*11 + [1.8], [2.35] + [1]*10 + [2.35], [1, 1, 1, 1.25, 5.3, 1.25, 1, 1, 1, 1]]):
            kh = 0.115 if ri == 0 else 0.150; unit = (2.70 - 0.022 * (len(row) - 1)) / sum(row); x = -1.35
            for kw in row:
                w = kw * unit; prism("k", w, kh, 0.014, 0.02, key, 0.005, g, (x + w/2, y - (kh - 0.115)/2, 0.031), n=4); x += w + 0.022
            y -= kh + 0.022
        g = group("board", 0.16, 1.0); prism("pcbb", 2.5, 0.78, 0.016, 0.05, well, 0, g, (0, 0.55, -0.018)); img_plane("pcb", 2.5, 0.78, 0.05, TX + "/pcb.png", 1.6, 0.0, g, xy=(0, 0.55))
        prism("chip", 0.46, 0.46, 0.035, 0.03, mat("chipm", (0.03, 0.03, 0.035), 0.6, 0.22, c1, 0.0), 0.006, g, (0, 0.55, 0.0))
        rl = rim_line(0.50, 0.50, 0.04, 0.012, c1, 14.0, g); rl.location.y = 0.55
        for i, cx in enumerate((-0.86, -0.62, 0.62, 0.86)): prism("ram", 0.17, 0.26, 0.024, 0.012, mat("ramm", (0.02, 0.02, 0.022), 0.1, 0.3), 0.004, g, (cx, 0.55, 0.0))
        g = group("bat", 0.10, 0.42); bm_ = mat("batm", (0.035, 0.037, 0.042), 0.2, 0.45)
        for i, bw in enumerate((0.62, 0.72, 0.62)): prism("bat", bw, 0.98, 0.05, 0.05, bm_, 0.012, g, ((-0.72, 0, 0.72)[i], -0.47, 0)); r_ = rim_line(bw+0.01, 0.99, 0.05, 0.05, (0.35, 0.9, 0.55), 2.2, g); r_.location.x = (-0.72, 0, 0.72)[i]; r_.location.y = -0.47
        g = group("bottom", 0.0, 0.0); prism("bottomc", W, D, 0.04, 0.13, alu, 0.014, g); prism("inner", W-0.1, D-0.1, 0.004, 0.1, well, 0, g, (0, 0, 0.038))

# floor: dark glossy, fades to black
if True:
    fm = mat("floor", (0.006, 0.006, 0.008), 0.0, 0.22)
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.012)); bpy.context.object.data.materials.append(fm)
wld = bpy.data.worlds.new("w"); S.world = wld; wld.use_nodes = True
wld.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.006, 0.010, 1)


def area(loc, rot, sx, sy, e, col=(1, 1, 1)):
    l = bpy.data.lights.new("a", "AREA"); l.shape = "RECTANGLE"; l.size = sx; l.size_y = sy; l.energy = e; l.color = col
    o = bpy.data.objects.new("a", l); COL.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler() if rot is None else rot
    return o


if True:
    key_l = area((-3.4, 1.8, 3.6), None, 0.5, 5.0, 150, (0.93, 0.97, 1.0))
    rim = area((2.8, 3.4, 1.7), None, 0.25, 4.0, 110, tuple(0.55 + 0.45*c for c in ACC))
    top = area((0.2, -0.8, 4.6), None, 3.2, 0.35, 55)
    for o_ in (key_l, rim, top): o_.visible_camera = False            # lamps never appear in the picture

cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); COL.objects.link(co); S.camera = co
cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
tgt = bpy.data.objects.new("t", None); COL.objects.link(tgt)
tc = co.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
cam.dof.use_dof = True; cam.dof.focus_object = tgt; cam.dof.aperture_fstop = 2.8


def orbit(az, el, r, tz):
    a, e = math.radians(az), math.radians(el)
    co.location = (r*math.cos(e)*math.sin(a), -r*math.cos(e)*math.cos(a), tz + r*math.sin(e)); tgt.location[2] = tz


def pose(t):
    u = t / P["dur"]
    if P["shot"] == "open":
        k = ease(min(1, u / 0.62)); ang = 3 + 105 * k
        hinge.rotation_euler = (-math.radians(ang), 0, 0)
        sb.inputs["Emission Strength"].default_value = 1.9 * ease((u - 0.10) / 0.30)
        cam.lens = 50; tgt.location = (0.02, 0.25 * k, 0); orbit(-24 + 13*u, 14 + 6*k, 9.6 - 1.0*ease(u), 0.18 + 0.62*k)
        key_l.location.x = -3.4 + 1.8*u
    elif P["shot"] == "hero":
        hinge.rotation_euler = (-math.radians(108), 0, 0); sb.inputs["Emission Strength"].default_value = 1.9
        cam.lens = 62; tgt.location = (0, 0.55, 0); orbit(24 - 20*ease(u), 17, 8.4 - 1.2*ease(u), 0.80)
        key_l.location.x = -3.4 + 3.0*u
    else:
        k = ease(min(1, u / 0.60))
        for o, z0, f in L:
            o.location.z = z0 + P.get("gap", 0.60) * f * k
            if o.name.startswith("deck"): o.location.y = 1.55 * k; o.rotation_euler[0] = math.radians(20 * k)
        root.rotation_euler = (0, 0, math.radians(-38 + 24*u)); cam.lens = 50; cam.dof.aperture_fstop = 5.6
        tgt.location = (0, 0, 0); orbit(0, (30 - 5*k) if P["shot"] == "display" else (26 + 6*k), 10.6 - 0.6*u, 0.18 + (0.62 if P["shot"] == "display" else 0.78)*k); key_l.location.x = -3.4 + 2.2*u


S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = P["samples"]; S.cycles.use_denoising = True
S.cycles.denoiser = "OPENIMAGEDENOISE"; S.cycles.use_adaptive_sampling = True; S.cycles.adaptive_threshold = 0.04
S.cycles.max_bounces = 5; S.cycles.transparent_max_bounces = 32; S.cycles.glossy_bounces = 3; S.cycles.diffuse_bounces = 2
S.cycles.sample_clamp_indirect = 4; S.render.use_persistent_data = True
S.render.threads_mode = "FIXED"; S.render.threads = P["threads"]
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = P["w"], P["h"], 100
S.render.use_motion_blur = False
S.view_settings.view_transform = "AgX"
try: S.view_settings.look = "AgX - Punchy"
except Exception: pass
S.render.image_settings.file_format = "PNG" if P["still"] is not None else "JPEG"; S.render.image_settings.quality = 95
import time
if P["still"] is not None:
    pose(P["still"]); S.render.filepath = P["out"]; t0 = time.time(); bpy.ops.render.render(write_still=True); print("sec", round(time.time() - t0, 1))
else:
    n = int(round(P["dur"] * P["fps"]))
    for i in (P["frames"] if P.get("frames") else range(int(P["start"] * P["fps"]), n)):      # "frames": an explicit list, for sparse rendering where the move is slow
        pose(i / P["fps"]); S.render.filepath = f'{P["out"]}{i:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print("frames", n)
