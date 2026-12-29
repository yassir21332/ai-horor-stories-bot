"""blender -b -P render.py -- shot.json outdir"""
import bpy, json, math, sys, random
from mathutils import Vector

job_file, out = sys.argv[sys.argv.index("--") + 1:][:2]
J = json.load(open(job_file))
FPS, N = J["fps"], J["frames"]

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(rgb, glow=0):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    if glow:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m

def box(size, loc, color, parent=None, glow=0):
    x, y, z = (s / 2 for s in size)
    v = [(i, j, k) for i in (-x, x) for j in (-y, y) for k in (-z, z)]
    f = [(0,1,3,2), (4,6,7,5), (0,4,5,1), (2,3,7,6), (0,2,6,4), (1,5,7,3)]
    me = bpy.data.meshes.new("b")
    me.from_pydata(v, [], f)
    me.materials.append(mat(color, glow))
    o = bpy.data.objects.new("b", me)
    sc.collection.objects.link(o)
    o.location, o.parent = loc, parent
    return o

def empty(loc, parent=None):
    o = bpy.data.objects.new("e", None)
    sc.collection.objects.link(o)
    o.location, o.parent = loc, parent
    return o

def character(c, x):
    skin, dark = (0.8, 0.5, 0.25), (0.02, 0.02, 0.02)
    r = empty((x, 0, 0))
    box((1, .5, 1), (0, 0, 1.5), c["shirt"], r)
    head = box((.7, .7, .7), (0, 0, 2.36), skin, r)
    for s in (-1, 1):
        box((.14, .02, .16), (s * .16, -.36, .06), (1, 1, 1), head)
        box((.07, .02, .09), (s * .16, -.375, .05), dark, head)
        brow = box((.2, .02, .05), (s * .16, -.37, .19), dark, head)
        brow.rotation_euler.y = s * -.25
    mouth = box((.24, .02, .05), (0, -.36, -.17), dark, head)
    arms, legs = [], []
    for s in (-1, 1):
        a = empty((s * .72, 0, 1.95), r)
        box((.4, .45, 1), (0, 0, -.45), c["shirt"], a)
        arms.append(a)
        leg = empty((s * .25, 0, 1), r)
        box((.45, .48, 1), (0, 0, -.5), c["pants"], leg)
        legs.append(leg)
    if c.get("sword"):
        box((.12, 1.3, .06), (0, -.75, -.9), (.6, .8, 1), arms[1], glow=2)
    return r, arms, legs, mouth

cast = J["cast"]
people = {}
for i, (name, c) in enumerate(cast.items()):
    people[name] = character(c, (i - (len(cast) - 1) / 2) * 2.2)

# street
box((40, 40, .2), (0, 0, -.1), (.08, .09, .1))
rnd = random.Random(7)
for i in range(10):
    side, h = (-1 if i % 2 else 1), rnd.uniform(3, 7)
    bx, by = side * 7, (i // 2) * 4 - 2
    box((3, 3.4, h), (bx, by, h / 2), (rnd.random() * .5, rnd.random() * .4, .3))
    box((.1, .8, .8), (bx - side * 1.55, by, 1.8), (1, .7, .2), glow=3)
for p in J["props"][:40]:
    box(p["size"], p["pos"], p["color"], glow=p.get("glow", 0))

def key(o, path, value, frame):
    setattr(o, path, value)
    o.keyframe_insert(path, frame=frame)

speaker, action = J["speaker"], J["action"]
for name, (root, arms, legs, mouth) in people.items():
    base = root.location.copy()
    for f in range(1, N + 1):
        t = f / FPS
        swing = math.sin(t * 9)
        al = ar = ll = 0
        pos = base.copy()
        if name == J["actor"]:
            if action in ("walk", "run"):
                al = swing * (.6 if action == "walk" else 1.2)
                ar, ll = -al, -al
                pos.y += 1.5 - 3 * f / N
            elif action == "jump":
                pos.z += abs(math.sin(t * 5)) * .9
                al = ar = -2.6
            elif action == "point":
                ar = -1.55
            elif action == "swing":
                ar = -2.8 + 2.2 * min(1, (t % 1) * 3)
            elif action == "power":
                al = ar = -2.4
        else:
            al = ar = math.sin(t * 2) * .05
        key(root, "location", pos, f)
        key(arms[0], "rotation_euler", (al, 0, 0), f)
        key(arms[1], "rotation_euler", (ar, 0, 0), f)
        key(legs[0], "rotation_euler", (ll, 0, 0), f)
        key(legs[1], "rotation_euler", (-ll, 0, 0), f)
        talking = name == speaker and f % 6 < 3
        key(mouth, "scale", (1, 1, 3 if talking else 1), f)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 35
focus = people[J["actor"]][0].location.x

# camera: (start, end, target height), cut every 2 s
SHOTS = {
    "close":  ((0, -3.2, 2.4), (0, -2.8, 2.4), 2.3),
    "wide":   ((0, -11, 3), (1, -10, 3), 1.6),
    "push":   ((0, -7, 2.5), (0, -3.5, 2.3), 2),
    "aerial": ((2, -6, 6), (4, -10, 11), 1),
    "low":    ((-1.5, -4.5, .4), (1, -4.5, .5), 2),
    "ots":    ((1.6, -5, 3), (1, -4.5, 2.8), 2),
}
order = [J["camera"]] + [k for k in ("close", "low", "wide") if k != J["camera"]]
cut = FPS * 2
for f in range(1, N + 1):
    a, b, h = SHOTS[order[((f - 1) // cut) % len(order)]]
    u = ((f - 1) % cut) / cut
    pos = Vector(a).lerp(Vector(b), u) + Vector((focus, 0, 0))
    if J.get("shake") and f < FPS // 2:
        pos += Vector((random.uniform(-.15, .15), 0, random.uniform(-.15, .15)))
    key(cam, "location", pos, f)
    key(cam, "rotation_euler", (Vector((focus, 0, h)) - pos).to_track_quat("-Z", "Y").to_euler(), f)

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sc.collection.objects.link(sun)
sun.data.energy, sun.rotation_euler = 2.5, (.8, .2, -.5)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (.05, .07, .18, 1)

sc.render.engine = "CYCLES"  # works on CPU without a display
sc.cycles.samples = 8
sc.cycles.use_denoising = False
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = 432, 768
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, N
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = out + "/f_"
bpy.ops.render.render(animation=True)
