"""blendkit/sink: one logo-free bar phone tumbling slowly in water, rendered as alpha frames in two linear light passes (A = light from the surface, S = the phone's own screen),
to be laid over real underwater footage. The move loops. Run: python sink.py '{"out":"/dir/","screen":"wall.png","n":90,"w":760,"h":1100,"samples":28,"frames":[0]}'"""
import os
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laptop.py")).read()
exec(SRC.split("W, D, H = 3.13")[0])
P = {**{"n": 90, "frames": None, "body": [0.30, 0.33, 0.38]}, **P}
exec(SRC[SRC.index("wld = "):SRC.index("if True:\n    key_l")])
W, H_, T = 0.78, 1.63, 0.088; root = bpy.data.objects.new("root", None); COL.objects.link(root)
frame_ = mat("frame", P["body"], 1.0, 0.26, bump=0.05); back = mat("back", [c * .55 for c in P["body"]], 0.0, 0.22, coat=1.0); glass = mat("glass", (0.003, 0.003, 0.004), 0.0, 0.04, coat=1.0); lens = mat("lens", (0.01, 0.012, 0.02), 0.0, 0.05, coat=1.0)
prism("body", W, H_, T, 0.125, frame_, 0.016, root, (0, 0, -T / 2)); prism("glass", W - 0.022, H_ - 0.022, 0.004, 0.116, glass, 0.002, root, (0, 0, T / 2)); prism("back", W - 0.024, H_ - 0.024, 0.004, 0.115, back, 0.002, root, (0, 0, -T / 2 - 0.004))
sw, sd = W - 0.058, H_ - 0.058; bm = bmesh.new(); vs = [bm.verts.new((x, y, 0)) for x, y in rr(sw, sd, 0.10)]; f = bm.faces.new(vs); uv = bm.loops.layers.uv.new("uv")
for l in f.loops: l[uv].uv = (l.vert.co.x / sw + .5, l.vert.co.y / sd + .5)
me = bpy.data.meshes.new("scr"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("scr", me); COL.objects.link(o); m_, sb = screen_mat(P["screen"], 1.6); me.materials.append(m_); o.parent = root; o.location = (0, 0, T / 2 + 0.0048)
prism("bump", 0.40, 0.42, 0.024, 0.10, back, 0.006, root, (-0.15, 0.55, -T / 2 - 0.028))
for x, y in ((-0.25, 0.65), (-0.25, 0.45), (-0.05, 0.55)):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.078, depth=0.02, location=(x, y, -T / 2 - 0.036), vertices=48); q = bpy.context.object; q.data.materials.append(lens); q.parent = root
for y, h in ((0.28, 0.16), (0.02, 0.10)): prism("key", 0.012, h, 0.03, 0.005, frame_, 0.003, root, (W / 2 + 0.004, y, -0.015))
lamps = [area((-0.8, 3.4, 3.4), None, 3.2, 1.6, 120, (0.78, 0.93, 1.0)), area((2.6, 0.8, 2.6), None, 0.4, 3.0, 150, (0.45, 0.80, 1.0)), area((-2.8, -0.6, 1.6), None, 0.4, 3.0, 120, (0.40, 0.72, 1.0)), area((0, 1.5, -3.2), None, 2.0, 2.0, 90, (0.3, 0.7, 1.0))]
for o_ in lamps: o_.visible_camera = False
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); COL.objects.link(co); S.camera = co; cam.lens = 85; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 24; co.location = (0, 0, 8.0)
exec("S.render.engine" + SRC.split("S.render.engine", 1)[1].split("S.view_settings.view_transform")[0])
S.render.film_transparent = True; S.view_settings.view_transform = "Raw"; im = S.render.image_settings; im.file_format = "OPEN_EXR"; im.color_mode = "RGBA"; im.color_depth = "16"; im.exr_codec = "ZIP"; bg = wld.node_tree.nodes["Background"]
import time
t0 = time.time()
for i in (P["frames"] or range(P["n"])):
    a = 2 * math.pi * i / P["n"]; root.rotation_euler = (math.radians(-16 + 13 * math.sin(a)), math.radians(26 * math.sin(a + .9)), math.radians(9 + 9 * math.cos(a)))
    for tag_, st, sc in (("A", 1, 0.0), ("S", 0, 2.0)):
        for o_ in lamps: o_.hide_render = not st
        bg.inputs[0].default_value = (0.010, 0.030, 0.045, 1) if st else (0, 0, 0, 1); sb.inputs["Emission Strength"].default_value = sc; S.cycles.samples = P["samples"] if st else 8; S.render.filepath = f'{P["out"]}{tag_}{i:03d}.exr'; bpy.ops.render.render(write_still=True)
print("ok", round(time.time() - t0, 1))
