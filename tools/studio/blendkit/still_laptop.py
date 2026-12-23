"""blendkit/still_laptop: one logo-free laptop on nothing (alpha), long lens, as two linear light passes: <out>A.exr = studio light with the screen off,
<out>S.exr = the screen's own light only. Many such stills make an "elevator" or a shelf in 2D, sharp at any speed and lit by hand afterwards.
Run: python still_laptop.py '{"out":"/dir/neo_","body":[..],"screen":"/dir/wall.png","w":1200,"h":1000,"samples":64,"az":-28,"el":11,"open":106}'"""
import os
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laptop.py")).read()
exec(SRC.split("# floor: dark glossy")[0])
P = {**{"az": -28, "el": 11, "open": 106, "rim": [0.8, 0.9, 1.0]}, **P}
exec("wld = " + SRC.split("wld = ", 1)[1].split("if True:\n    key_l")[0])
hinge.rotation_euler = (-math.radians(P["open"]), 0, 0)
lamps = [area((-4.2, -3.0, 4.6), None, 0.7, 5.0, 330, (0.95, 0.97, 1.0)), area((4.4, 2.6, 3.2), None, 0.4, 4.5, 420, tuple(P["rim"])), area((0, -1.6, 6.0), None, 4.0, 0.6, 160), area((-3.4, 3.6, 2.2), None, 0.4, 3.6, 260, (0.75, 0.85, 1.0))]
for o_ in lamps: o_.visible_camera = False
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); COL.objects.link(co); S.camera = co; cam.lens = 150; cam.sensor_width = 36; tgt = bpy.data.objects.new("t", None); COL.objects.link(tgt); tgt.location = (0, 0.25, 0.92)
tc = co.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"; a_, e_ = math.radians(P["az"]), math.radians(P["el"]); r_ = 19.5
co.location = (r_ * math.cos(e_) * math.sin(a_), 0.25 - r_ * math.cos(e_) * math.cos(a_), 0.92 + r_ * math.sin(e_))
exec("S.render.engine" + SRC.split("S.render.engine", 1)[1].split("S.view_settings.view_transform")[0])
S.render.film_transparent = True; S.view_settings.view_transform = "Raw"; im = S.render.image_settings; im.file_format = "OPEN_EXR"; im.color_mode = "RGBA"; im.color_depth = "16"; im.exr_codec = "ZIP"; bg = wld.node_tree.nodes["Background"]
for tag_, st, sc in (("A", 1, 0.0), ("S", 0, 2.0)):
    for o_ in lamps: o_.hide_render = not st
    bg.inputs[0].default_value = (0.02, 0.025, 0.035, 1) if st else (0, 0, 0, 1); sb.inputs["Emission Strength"].default_value = sc; S.render.filepath = P["out"] + tag_ + ".exr"; bpy.ops.render.render(write_still=True)
print("ok")
