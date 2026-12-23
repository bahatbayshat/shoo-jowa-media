"""blendkit/balance: a two-pan balance with a half-open foldable on each pan, rendered once as separate alpha layers (orthographic camera, two linear light passes),
so 2D code can tilt the beam and swing the pans exactly, at any speed. Layers: stand, beam, panL, panR (dish, chains, phone), orbC, orbW (glowing points). A = studio light, S = screens/orbs only.
Run: python balance.py '{"out":"/dir/","wallL":"a.png","wallR":"b.png","bodyL":[..],"bodyR":[..],"ppu":200,"samples":64,"only":["panL"]}'"""
import os
D_ = os.path.dirname(os.path.abspath(__file__)); SRC = open(f"{D_}/laptop.py").read(); FOLD = open(f"{D_}/foldable.py").read()
exec(SRC.split("W, D, H = 3.13")[0])
P = {**{"ppu": 200, "el": 7, "wallL": None, "wallR": None, "bodyL": [0.40, 0.42, 0.55], "bodyR": [0.10, 0.09, 0.09], "open": 52, "only": None}, **P}
exec(SRC[SRC.index("wld = "):SRC.index("if True:\n    key_l")])
ARM, DROP, RAD = 1.72, 3.05, 1.30                                       # half beam, pan below the beam's end, dish radius
steel = mat("steel", (0.62, 0.62, 0.64), 1.0, 0.24); dark = mat("dark", (0.10, 0.10, 0.115), 1.0, 0.30); brass = mat("brass", (0.80, 0.60, 0.34), 1.0, 0.22)
G = {k: [] for k in ("stand", "beam", "panL", "panR", "orbC", "orbW")}; EM = []


def keep(name, before):
    G[name] += [o for o in bpy.data.objects if o not in before and o.type == "MESH"]


def rod(a, b, r, m, name):
    a, b = Vector(a), Vector(b); d = b - a; bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(a + b) / 2, vertices=32); o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); o.data.materials.append(m); [setattr(p, "use_smooth", True) for p in o.data.polygons]; G[name].append(o); return o


def ball(c, r, m, name, sz=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=c, segments=64, ring_count=32); o = bpy.context.object; o.scale.z = sz; o.data.materials.append(m); [setattr(p, "use_smooth", True) for p in o.data.polygons]; G[name].append(o); return o


def lathe(prof, m, name, loc=(0, 0, 0)):
    """prof = [(radius, z), ...] turned around the vertical axis"""
    n = 128; bm = bmesh.new(); rows = [[bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)) for i in range(n)] for r, z in prof]
    for a, b in zip(rows, rows[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("lathe"); bm.to_mesh(me); bm.free(); [setattr(p, "use_smooth", True) for p in me.polygons]
    o = bpy.data.objects.new("lathe", me); COL.objects.link(o); me.materials.append(m); o.location = loc; G[name].append(o); return o


# the beam: slim and tapered, its centre at the origin
for s in (-1, 1):
    rod((0, 0, 0), (s * ARM, 0, 0), 0.052, steel, "beam"); ball((s * ARM, 0, 0), 0.075, brass, "beam"); rod((s * ARM, 0, 0), (s * ARM, 0, -0.17), 0.018, brass, "beam")
ball((0, 0, 0), 0.15, brass, "beam"); rod((0, -0.16, 0), (0, 0.16, 0), 0.10, dark, "beam"); rod((0, 0, 0), (0, 0, -0.62), 0.016, brass, "beam")          # hub and pointer
# the stand
lathe([(0.001, 0.36), (0.045, 0.34), (0.06, 0.0), (0.05, -0.5), (0.055, -3.3), (0.12, -3.62), (0.62, -3.74), (0.66, -3.80), (0.66, -3.86), (0.001, -3.86)], dark, "stand", (0, 0.30, 0))
lathe([(0.062, -0.60), (0.085, -0.62), (0.085, -0.70), (0.062, -0.72)], brass, "stand", (0, 0.30, 0)); lathe([(0.665, -3.79), (0.675, -3.82), (0.665, -3.85)], brass, "stand", (0, 0.30, 0))
# the pans; every pan is built around x = 0 with its hook at the origin
for nm, wall, body in (("panL", P["wallL"], P["bodyL"]), ("panR", P["wallR"], P["bodyR"])):
    z = -DROP
    lathe([(0.001, z - 0.13), (0.75, z - 0.12), (1.12, z - 0.05), (RAD, z + 0.055), (RAD + 0.02, z + 0.075), (RAD - 0.02, z + 0.075), (1.10, z - 0.01), (0.74, z - 0.075), (0.001, z - 0.085)], steel, nm)
    for a in (90, 210, 330): rod((0, 0, -0.17), (RAD * math.cos(math.radians(a)), RAD * math.sin(math.radians(a)), z + 0.07), 0.0085, brass, nm)
    ball((0, 0, -0.18), 0.04, brass, nm)
    before = set(bpy.data.objects); Q = P; P = {**P, "body": body, "screen": wall, "shot": "stand"}
    code = FOLD[FOLD.index("HW, D, TH"):FOLD.index("grains = []")]; exec(code); exec(FOLD[FOLD.index("def fold(deg)"):FOLD.index("def pose(t)")])
    a_ = P["open"] / 2
    for s, piv in halves: piv.rotation_euler = (0, math.radians(a_ if s < 0 else -a_), 0)
    root.rotation_euler = (math.radians(90), 0, math.radians(-9 if nm == "panL" else 9)); root.location = (0, 0.30, z - 0.075 + D / 2 + 0.01); EM += [(nm, e) for e in emits]
    keep(nm, before); P = Q
for nm, col in (("orbC", (0.22, 0.72, 1.0)), ("orbW", (1.0, 0.36, 0.22))):
    ball((0, 0, 0), 0.17, mat(nm, (0.02, 0.02, 0.025), 0.0, 0.06, emit=col, strength=1.15, coat=1.0), nm)
lamps = [area((-4.6, -4.2, 4.0), None, 0.9, 5.0, 420, (0.95, 0.97, 1.0)), area((4.8, -1.2, 3.2), None, 0.5, 4.5, 380, (1.0, 0.86, 0.74)), area((0, -5.2, 5.0), None, 5.0, 0.7, 210), area((-3.8, 4.2, 1.6), None, 0.5, 4.2, 420, (0.6, 0.82, 1.0)), area((3.8, 4.2, 1.6), None, 0.5, 4.2, 420, (1.0, 0.72, 0.58))]
for o_ in lamps: o_.visible_camera = False
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); COL.objects.link(co); S.camera = co; cam.type = "ORTHO"; cam.sensor_fit = "HORIZONTAL"; e_ = math.radians(P["el"])
VIEW = {"beam": (0, 0, 4.2, 1.9), "stand": (0, -1.8, 1.9, 4.6), "panL": (0, -1.62, 3.0, 3.9), "panR": (0, -1.62, 3.0, 3.9), "orbC": (0, 0, 0.5, 0.5), "orbW": (0, 0, 0.5, 0.5)}                # layer -> centre x, centre z, width, height in units
P["w"], P["h"] = 100, 100; exec("S.render.engine" + SRC.split("S.render.engine", 1)[1].split("S.view_settings.view_transform")[0])
S.render.film_transparent = True; S.view_settings.view_transform = "Raw"; im = S.render.image_settings; im.file_format = "OPEN_EXR"; im.color_mode = "RGBA"; im.color_depth = "16"; im.exr_codec = "ZIP"; bg = wld.node_tree.nodes["Background"]
import time
for nm, (cx, cz, w, h) in VIEW.items():
    if P["only"] and nm not in P["only"]: continue
    for k, L in G.items():
        for o in L: o.hide_render = k != nm
    S.render.resolution_x, S.render.resolution_y = int(w * P["ppu"]), int(h * P["ppu"]); cam.ortho_scale = w
    co.rotation_euler = (math.pi / 2 - e_, 0, 0); t_ = Vector((cx, 0, cz)); co.location = t_ + Vector((0, -20 * math.cos(e_), 20 * math.sin(e_)))
    for tag_, st, sc in (("A", 1, 0.0), ("S", 0, 2.0)):
        if tag_ == "S" and nm in ("beam", "stand"): continue
        t0 = time.time()
        for o_ in lamps: o_.hide_render = not st
        bg.inputs[0].default_value = (0.03, 0.035, 0.045, 1) if st else (0, 0, 0, 1)
        for n_, e in EM: e.inputs["Emission Strength"].default_value = sc
        S.render.filepath = f'{P["out"]}{nm}_{tag_}.exr'; bpy.ops.render.render(write_still=True); print(nm, tag_, round(time.time() - t0, 1), flush=True)
json.dump({"ppu": P["ppu"], "arm": ARM, "drop": DROP, "rad": RAD, "view": VIEW, "el": P["el"]}, open(f'{P["out"]}geom.json', "w")); print("ok")
