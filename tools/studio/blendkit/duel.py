"""blendkit/duel: two self-made, logo-free phones seen in X-ray, each with one battery cell that can hold any level.
The render gives light in separate linear passes, so levels are set afterwards, frame-exact, without a new render (duel_comp.py):
  <out>A_#### studio light, <out>L_#### left cell full (glow and spill), <out>R_#### right cell full, <out>U_#### cell height + masks.
Run: python duel.py '{"shot":"orbit","out":"/dir/","n":12,"samples":24,"cl":[..],"cr":[..]}'   shots: orbit (slow half circle), plug (low, cables in)."""
import os, sys
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laptop.py")).read()
exec(SRC.split("W, D, H = 3.13")[0])
P.setdefault("n", 12); P.setdefault("cl", [0.20, 0.42, 1.0]); P.setdefault("cr", [0.12, 1.0, 0.60])
W, D, TH = 0.78, 1.63, 0.085
frame_m = mat("frame", (0.42, 0.43, 0.46), 1.0, 0.24, bump=0.05); dark = mat("dark", (0.010, 0.011, 0.014), 0.3, 0.45)
board = mat("board", (0.012, 0.030, 0.034), 0.2, 0.35); chip = mat("chip", (0.03, 0.03, 0.035), 0.7, 0.25); gold = mat("gold", (0.75, 0.52, 0.22), 1.0, 0.25); lens = mat("lens", (0.004, 0.004, 0.006), 0.0, 0.03, coat=1.0)


def clear_mat(name, tint, gloss=0.10):
    """window glass without refraction noise: transparent + a fresnel gloss"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
    o = N("ShaderNodeOutputMaterial"); mx = N("ShaderNodeMixShader"); t = N("ShaderNodeBsdfTransparent"); g = N("ShaderNodeBsdfGlossy"); f = N("ShaderNodeFresnel")
    t.inputs[0].default_value = (*tint, 1); g.inputs["Roughness"].default_value = 0.05; f.inputs["IOR"].default_value = 1.0 + gloss * 4.5
    nt.links.new(f.outputs[0], mx.inputs[0]); nt.links.new(t.outputs[0], mx.inputs[1]); nt.links.new(g.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0]); return m


def cell_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.022, 0.026, 1); b.inputs["Roughness"].default_value = 0.35; return m, b


def ring(w, d, r, h, t, m, parent):
    bm = bmesh.new(); a = rr(w, d, r); q = rr(w - 2 * t, d - 2 * t, max(.02, r - t)); n = len(a)
    vs = [[bm.verts.new((x, y, z)) for x, y in p] for p in (a, q) for z in (0, h)]
    for i in range(n):
        j = (i + 1) % n
        for A_, B_ in ((0, 1), (3, 2), (2, 0), (1, 3)): bm.faces.new((vs[A_][i], vs[A_][j], vs[B_][j], vs[B_][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("ring"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("ring", me); COL.objects.link(o)
    me.materials.append(m); o.parent = parent; mo = o.modifiers.new("b", "BEVEL"); mo.width = 0.008; mo.segments = 3; mo.limit_method = "ANGLE"; mo.angle_limit = 0.8
    for p in me.polygons: p.use_smooth = True
    return o


glows = []


def line(pts, z, col, st, parent, r=0.0026, xy=(0, 0), cyc=True):
    cu = bpy.data.curves.new("ln", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for v, (px, py) in zip(sp.points, pts): v.co = (px, py, 0, 1)
    sp.use_cyclic_u = cyc; o = bpy.data.objects.new("ln", cu); COL.objects.link(o); m = mat("ln", (0, 0, 0), 0, 1, col, st); cu.materials.append(m); glows.append((m.node_tree.nodes["Principled BSDF"], st)); o.location = (*xy, z); o.parent = parent; return o


STEEL = (0.42, 0.66, 1.0)
BW, BH, BY = 0.52, 0.98, -0.20                                        # battery cell
cells = []; phones = []
for s, rad in ((-1, 0.075), (1, 0.135)):
    g = bpy.data.objects.new(f"ph{s}", None); COL.objects.link(g); phones.append((s, g))
    ring(W, D, rad, TH, 0.018, frame_m, g); prism("back", W - .03, D - .03, 0.006, rad, dark, 0, g, (0, 0, 0.004))
    prism("board", W - .12, 0.36, 0.012, 0.03, board, 0.002, g, (0, D / 2 - 0.27, 0.014))
    for i, (cx, cy, cw, ch) in enumerate(((-.17, .555, .17, .17), (.045, .605, .12, .08), (.21, .565, .10, .16), (.045, .505, .16, .08), (-.17, .425, .12, .05), (.21, .435, .08, .05))):
        prism("chip", cw, ch, 0.016, 0.01, chip, 0.003, g, (cx, cy, 0.026), n=4); line(rr(cw, ch, .012, 3), 0.043, STEEL, 0.9 if i == 0 else 0.45, g, xy=(cx, cy))
        if cw > .11: line(rr(cw * .62, ch * .62, .008, 3), 0.043, STEEL, 0.25, g, .0018, (cx, cy))
    for i in range(3):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.052, depth=0.03, location=(-.23 + .23 * i, D / 2 - .085, 0.030), vertices=48); q = bpy.context.object; q.data.materials.append(lens); q.parent = g
        for rr_, st_ in ((.056, .8), (.036, .5), (.016, .3)): line([(rr_ * math.cos(a_ * math.pi / 24), rr_ * math.sin(a_ * math.pi / 24)) for a_ in range(48)], 0.047, STEEL, st_, g, .0022, (-.23 + .23 * i, D / 2 - .085))
    prism("flex", 0.05, 0.26, 0.004, 0.01, gold, 0, g, (-.02, .355, 0.040)); prism("port", 0.17, 0.05, 0.03, 0.012, gold, 0.004, g, (0, -D / 2 + .05, 0.018))
    for sx in (-1, 1): prism("spk", 0.20, 0.07, 0.022, 0.015, chip, 0.004, g, (sx * .22, -D / 2 + .07, 0.016))
    # cell body with a flat top face that carries the height coordinate
    cm, cb = cell_mat(f"cell{s}"); prism("cell", BW, BH, 0.034, 0.045, cm, 0.010, g, (0, BY, 0.014)); cells.append((s, cm, cb))
    line(rr(W - .12, .36, .03), 0.028, STEEL, .30, g, .0018, (0, D / 2 - .27)); line(rr(.17, .05, .012, 3), 0.050, STEEL, .7, g, .0022, (0, -D / 2 + .05))
    for sx in (-1, 1): line(rr(.20, .07, .015, 3), 0.040, STEEL, .45, g, .0020, (sx * .22, -D / 2 + .07))
    for tr in range(5): line([(-.26 + .02 * tr, .28 - .012 * tr), (-.30 + .012 * tr, .20), (-.30 + .012 * tr, -.62), (-.10 + .02 * tr, -.70)], 0.020, STEEL, .16, g, .0014, cyc=False)
    for q_ in range(1, 6): line([(-BW / 2 + .03, BY - BH / 2 + BH * q_ / 6), (-BW / 2 + .03 + (.09 if q_ == 3 else .05), BY - BH / 2 + BH * q_ / 6)], 0.052, (1, 1, 1), .5, g, .0024, cyc=False)
    for sx, sy in ((-1, 1), (1, 1), (-1, -1), (1, -1)): line([(.012 * math.cos(a_ * math.pi / 12), .012 * math.sin(a_ * math.pi / 12)) for a_ in range(24)], 0.045, STEEL, .8, g, .0024, (sx * (W / 2 - .055), sy * (D / 2 - .055)))
    cu = bpy.data.curves.new("rim", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.003; sp = cu.splines.new("POLY"); pts = rr(BW + .012, BH + .012, .05); sp.points.add(len(pts) - 1)
    for v, (px, py) in zip(sp.points, pts): v.co = (px, py, 0, 1)
    sp.use_cyclic_u = True; o = bpy.data.objects.new("rim", cu); COL.objects.link(o); cu.materials.append(frame_m); o.location = (0, BY, 0.049); o.parent = g
    prism("front", W - .034, D - .034, 0.004, rad - .01, clear_mat("front", (0.80, 0.84, 0.90)), 0, g, (0, 0, TH - .006))
    g.rotation_euler = (math.pi / 2, 0, 0)
fm = mat("floor", (0.006, 0.006, 0.008), 0.0, 0.16); bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0)); bpy.context.object.data.materials.append(fm)
for s, g in phones: g.location = (s * 0.50, 0, D / 2 + 0.05); g.rotation_euler = (math.pi / 2, 0, math.radians(-13 * s))
if P["shot"] == "plug":                                                # cables come up to the ports from the floor
    cab = mat("cable", (0.75, 0.76, 0.78), 0.0, 0.4)
    for s, g in phones:
        cu = bpy.data.curves.new("cab", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.020; sp = cu.splines.new("BEZIER"); sp.bezier_points.add(2)
        for bp, (co_, hl, hr) in zip(sp.bezier_points, (((s * .5, -.005, .155), (s * .5, -.005, .30), (s * .5, -.01, .02)), ((s * .64, -.50, .022), (s * .52, -.26, .02), (s * .82, -.82, .022)), ((s * 1.9, -1.9, .022), (s * 1.4, -1.5, .022), (s * 2.4, -2.3, .022)))): bp.co, bp.handle_left, bp.handle_right = co_, hl, hr
        o = bpy.data.objects.new("cab", cu); COL.objects.link(o); cu.materials.append(cab); bpy.ops.mesh.primitive_cylinder_add(radius=0.034, depth=0.085, location=(s * .5, -.005, .095), vertices=32); bpy.context.object.data.materials.append(cab)
    for s, g in phones: g.location.z = D / 2 + 0.14
wld = bpy.data.worlds.new("w"); S.world = wld; wld.use_nodes = True; bg = wld.node_tree.nodes["Background"]
exec("def area" + SRC.split("def area", 1)[1].split("if True:")[0])
lamps = [area((-3.0, -2.6, 3.4), None, 0.5, 4.0, 150, (0.80, 0.90, 1.0)), area((3.2, 2.2, 2.6), None, 0.3, 3.6, 260, (0.85, 1.0, 0.95)), area((-2.6, 2.6, 2.2), None, 0.3, 3.0, 200, (0.70, 0.82, 1.0)), area((0, -1.2, 4.4), None, 2.6, 0.4, 60)]
for o_ in lamps: o_.visible_camera = False
if P["shot"] == "plug": lamps[2].data.energy = 0; lamps[0].location = (-1.2, -3.4, 4.6); lamps[0].data.energy = 90
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); COL.objects.link(co); S.camera = co; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
tgt = bpy.data.objects.new("t", None); COL.objects.link(tgt); tc = co.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
exec("def orbit" + SRC.split("def orbit", 1)[1].split("def pose")[0])


def pose(i):
    u = i / max(1, P["n"] - 1); u = u * u * (3 - 2 * u) * .5 + u * .5
    if P["shot"] == "orbit": cam.lens = 55; orbit(-17 + 30 * u, 7 - 2 * u, 6.3 - .7 * u, 0.80)
    else: cam.lens = 50; orbit(16 - 20 * u, 4 + 3 * u, 5.5 - .5 * u, 0.80)
    tgt.location.x = 0; tgt.location.y = 0


exec("S.render.engine" + SRC.split("S.render.engine", 1)[1].split("S.view_settings.view_transform")[0])
S.view_settings.view_transform = "Raw"; im = S.render.image_settings; im.file_format = "OPEN_EXR"; im.color_depth = "16"; im.exr_codec = "ZIP"; S.cycles.max_bounces = 4


def height_mat(i):
    """flat emission: red = height in the cell 0..1, green/blue = which phone"""
    m = bpy.data.materials.new(f"h{i}"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
    o = N("ShaderNodeOutputMaterial"); e = N("ShaderNodeEmission"); tc_ = N("ShaderNodeTexCoord"); sx = N("ShaderNodeSeparateXYZ"); mr = N("ShaderNodeMapRange"); cc = N("ShaderNodeCombineXYZ")
    mr.inputs[1].default_value = -BH / 2; mr.inputs[2].default_value = BH / 2; nt.links.new(tc_.outputs["Object"], sx.inputs[0]); nt.links.new(sx.outputs["Y"], mr.inputs[0]); nt.links.new(mr.outputs[0], cc.inputs[0])
    cc.inputs[1].default_value = float(i == 0); cc.inputs[2].default_value = float(i == 1); nt.links.new(cc.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0]); return m


H_ = [height_mat(0), height_mat(1)]; cellobs = [o for o in COL.objects if o.name.startswith("cell")]; hold = bpy.data.materials.new("hold"); hold.use_nodes = True; hold.node_tree.nodes.clear()
_o = hold.node_tree.nodes.new("ShaderNodeOutputMaterial"); _e = hold.node_tree.nodes.new("ShaderNodeEmission"); _e.inputs[0].default_value = (0, 0, 0, 1); hold.node_tree.links.new(_e.outputs[0], _o.inputs[0])
mir = bpy.data.materials.new("mir"); mir.use_nodes = True; mir.node_tree.nodes.clear(); _o = mir.node_tree.nodes.new("ShaderNodeOutputMaterial"); _g = mir.node_tree.nodes.new("ShaderNodeBsdfGlossy")
_g.inputs["Roughness"].default_value = 0.0; _g.inputs[0].default_value = (1, 1, 1, 1); mir.node_tree.links.new(_g.outputs[0], _o.inputs[0])
import time


def shoot(tag_, i, samples, den=True):
    S.cycles.samples = samples; S.cycles.use_denoising = den; S.render.filepath = f'{P["out"]}{tag_}_{i:04d}.exr'; bpy.ops.render.render(write_still=True)


def light(st, l, r):
    for o_ in lamps: o_.hide_render = not st
    bg.inputs[0].default_value = (0.004, 0.006, 0.010, 1) if st else (0, 0, 0, 1)
    for b_, v_ in glows: b_.inputs["Emission Strength"].default_value = v_ * 1.6 if st else 0.0
    for (s, cm, cb), v, c_ in zip(cells, (l, r), (P["cl"], P["cr"])): cb.inputs["Emission Color"].default_value = (*c_, 1); cb.inputs["Emission Strength"].default_value = v


todo = P["frames"] if P.get("frames") else range(P["n"])
for i in todo:
    t0 = time.time(); pose(i); light(True, 0, 0); shoot("A", i, P["samples"]); light(False, .95, 0); shoot("L", i, max(8, P["samples"] // 2)); light(False, 0, .95); shoot("R", i, max(8, P["samples"] // 2))
    keep = []
    for o in COL.objects:
        if o.type in ("MESH", "CURVE") and o.data.materials:
            if o.name.startswith("front"): o.hide_render = True; keep.append((o, None)); continue
            keep.append((o, o.data.materials[0])); o.data.materials[0] = H_[0 if o.parent is phones[0][1] else 1] if o in cellobs else (mir if o.name.startswith("Plane") else hold)
    shoot("U", i, 6, False)
    for o, m_ in keep:
        if m_ is None: o.hide_render = False
        else: o.data.materials[0] = m_
    print("frame", i, round(time.time() - t0, 1), flush=True)
