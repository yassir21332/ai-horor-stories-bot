"""blender -b -P render.py -- shot.json outdir"""
import bpy, bmesh, json, math, sys, random
from mathutils import Vector

job_file, out = sys.argv[sys.argv.index("--") + 1:][:2]
J = json.load(open(job_file))
FPS, N = J["fps"], J["frames"]
rnd = random.Random(J.get("seed", 7))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
MATS = {}

def mat(rgb, glow=0):
    k = (tuple(round(c, 3) for c in rgb), glow)
    if k not in MATS:
        m = bpy.data.materials.new("m")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*k[0], 1)
        b.inputs["Roughness"].default_value = .8
        if glow:
            b.inputs["Emission Color"].default_value = (*k[0], 1)
            b.inputs["Emission Strength"].default_value = glow
        MATS[k] = m
    return MATS[k]

def link(o, loc, parent=None):
    sc.collection.objects.link(o)
    o.location, o.parent = loc, parent
    return o

def shape(kind, size, loc, color, parent=None, glow=0):
    bm = bmesh.new()
    if kind == "sphere":
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.5)
    elif kind in ("cone", "cylinder"):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.5,
                              radius2=0 if kind == "cone" else .5, depth=1)
    else:
        bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    me = bpy.data.meshes.new("s")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat(color, glow))
    return link(bpy.data.objects.new("s", me), loc, parent)

def box(size, loc, color, parent=None, glow=0):
    return shape("box", size, loc, color, parent, glow)

def empty(loc, parent=None):
    return link(bpy.data.objects.new("e", None), loc, parent)

def key(o, path, value, frame):
    setattr(o, path, value)
    o.keyframe_insert(path, frame=frame)

# ---------- character looks (the names Gemini can pick)
LOOKS = {
    "demon_king": {"skin": (.35, .02, .02), "shirt": (.03, .01, .02), "pants": (.02, .01, .01), "cape": (.3, 0, .02), "scale": 1.25},
    "angel": {"shirt": (.9, .9, .85), "pants": (.8, .8, .75), "hair": (.9, .65, .2)},
    "reaper": {"skin": (.7, .72, .65), "shirt": (.02, .07, .08), "pants": (.01, .03, .04), "hair": (.01, .04, .05), "scale": 1.2},
    "big_monster": {"skin": (.16, .04, .25), "shirt": (.12, .03, .18), "pants": (.07, .02, .1), "scale": 1.7},
    "small_monster": {"skin": (.1, .4, .08), "shirt": (.06, .25, .05), "pants": (.04, .15, .03), "scale": .55},
    "school_kid": {"shirt": (.8, .8, .82), "pants": (.02, .04, .15), "scale": .75},
    "sorcerer_mentor": {"shirt": (.03, .2, .12), "pants": (.15, .1, .06), "hair": (.3, .06, .02), "cape": (.02, .12, .08), "scale": 1.1},
    "rookie_fighter": {"shirt": (.02, .1, .45), "pants": (.02, .07, .3), "hair": (.02, .015, .01)},
    "mom": {"shirt": (.55, .18, .25), "pants": (.2, .08, .12), "hair": (.12, .05, .02), "scale": .95},
}

def extras(kind, r, head, arms):
    for s in (-1, 1):
        if kind in ("demon_king", "big_monster", "small_monster"):
            h = shape("cone", (.2, .2, .55), (s * .3, 0, .65), (.65, .6, .45), head)
            h.rotation_euler.y = s * .4
        if kind == "angel":
            for i in range(4):
                box((.35, .08, 1.3 - i * .22), (s * (.65 + i * .32), .45, 1.9 - i * .05), (.95, .95, 1), r, .5)
        if kind == "sorcerer_mentor":
            box((.2, .03, .2), (s * .16, -.4, .03), (.9, .6, .1), head, 2)
        if kind == "rookie_fighter":
            box((.36, .4, .2), (0, 0, -.72), (.85, .85, .8), arms[(s + 1) // 2])
    if kind == "sorcerer_mentor":
        shape("sphere", (.4, .4, .4), (-.15, -.35, -1.05), (.2, 1, .45), arms[0], 7)
        for i in range(12):                                     # aura
            a = i * math.tau / 12
            box((.08, .08, .3), (1.25 * math.cos(a), .8 * math.sin(a), .4 + (i % 4) * .6), (.9, .7, .15), r, 4)
    if kind == "demon_king":
        for i in range(-2, 3):
            box((.1, .1, .25), (i * .16, -.2, .6), (1, .6, .05), head, 2)
    if kind == "angel":
        for i in range(-3, 4):
            box((.12, .12, .05), (i * .11, abs(i) * .05 - .1, .75), (1, .8, .2), head, 6)
    if kind == "sorcerer_mentor":
        shape("sphere", (.45, .45, .45), (-1.15, -.35, 1.75), (.2, 1, .65), r, 7)      # energy orb
        for i in range(18):                                     # aura ring at the feet
            a = i * math.tau / 18
            box((.1, .1, .15 + .25 * (i % 3)), (1.15 * math.cos(a), 1.15 * math.sin(a), .2), (.2, 1, .65), r, 4)
    if kind == "reaper":
        box((.95, .9, .15), (0, .05, .52), (.01, .04, .05), head)
        for s in (-1, 1):
            box((.12, .85, .85), (s * .44, .08, .05), (.01, .04, .05), head)
        box((.25, .25, .35), (0, -.1, -1.1), (.2, .9, .8), arms[0], 5)
    if kind == "big_monster":
        for i in range(4):
            shape("cone", (.25, .25, .5), (0, .45, 1.1 + i * .3), (.65, .6, .45), r).rotation_euler.x = -1.57
    if kind == "rookie_fighter":
        box((.76, .76, .1), (0, 0, .24), (1, .7, .05), head)
    if kind == "mom":
        box((.8, .2, 1.1), (0, .42, -.15), (.12, .05, .02), head)    # long hair
        box((1.15, .7, .6), (0, 0, .75), (.2, .08, .12), r)          # skirt
    if kind == "school_kid":
        box((.75, .4, .8), (0, .48, 1.5), (.6, .05, .03), r)

# ---------- objects
def hammer(parent, at):
    x, y, z = at
    return [box((.1, 1, .1), (x, y - .4, z), (.15, .07, .02), parent),
            box((.65, .35, .4), (x, y - .95, z), (.25, .26, .28), parent)]

def sword_prop(p):
    box((.13, 1.5, .05), p + Vector((0, 0, .1)), (.3, .7, 1), glow=4)
    box((.5, .1, .1), p + Vector((0, .75, .1)), (.8, .55, .1))

def street_light(p):
    box((.14, .14, 4), p + Vector((0, 0, 2)), (.03, .03, .04))
    side = -1 if p.x > 0 else 1
    box((.9, .12, .12), p + Vector((side * .4, 0, 4)), (.03, .03, .04))
    box((.45, .35, .18), p + Vector((side * .8, 0, 3.9)), (1, .75, .35), glow=8)

OBJECTS = {
    "street_light": street_light,
    "hammer": lambda p: hammer(None, p + Vector((0, .5, .2))),
    "sword": sword_prop,
}

def character(c, x, boss=False):
    skin, dark, white = (.75, .45, .25), (.015, .015, .02), (.9, .9, .9)
    if boss:
        skin = (.08, .06, .07)
    kind = c.get("type", "")
    c = {**c, **LOOKS.get(kind, {})}
    skin = c.get("skin", skin)
    shirt, pants = c.get("shirt", (.3, .3, .35)), c.get("pants", (.05, .05, .08))
    hair = c.get("hair", [.05, .03, .02])
    r = empty((x, 0, 0))
    box((1, .55, 1), (0, 0, 1.5), shirt, r)
    box((1.04, .6, .14), (0, 0, 1.07), dark, r)                 # belt
    box((.16, .03, .12), (0, -.31, 1.07), (.8, .55, .1), r)     # buckle
    head = empty((0, 0, 2.36), r)
    box((.7, .7, .7), (0, 0, 0), skin, head)
    box((.78, .78, .18), (0, .02, .4), hair, head)
    box((.78, .16, .6), (0, .37, .08), hair, head)
    for i in range(5):                                          # fringe
        box((.15, .1, rnd.uniform(.1, .24)), (-.3 + i * .15, -.37, .28), hair, head)
    eyes, brows = [], []
    for s in (-1, 1):
        e = empty((s * .16, -.36, .03), head)
        box((.15, .03, .15), (0, 0, 0), (1, .03, .02) if boss else white, e, 6 if boss else 0)
        box((.07, .03, .09), (0, -.015, 0), dark, e)
        eyes.append(e)
        brows.append(box((.22, .03, .055), (s * .16, -.38, .17), dark, head))
    mouth = box((.24, .03, .05), (0, -.37, -.18), dark, head)
    if boss:
        for s in (-1, 1):
            h = shape("cone", (.25, .25, .7), (s * .33, 0, .7), (.6, .55, .45), head)
            h.rotation_euler.y = s * .5
    if c.get("scarf"):
        box((.8, .68, .18), (0, 0, 2.0), c["scarf"], r)
        box((.2, .06, .55), (.22, -.33, 1.72), c["scarf"], r)
    if c.get("cape"):
        cp = box((1.15, .06, 1.6), (0, .42, 1.2), c["cape"], r)
        cp.rotation_euler.x = .15
    arms, legs = [], []
    for s in (-1, 1):
        a = empty((s * .7, 0, 1.95), r)
        box((.38, .45, .75), (0, 0, -.32), shirt, a)
        box((.32, .36, .26), (0, 0, -.82), skin, a)
        box((.5, .55, .2), (0, 0, .05), c.get("armor", shirt), a)
        arms.append(a)
        leg = empty((s * .25, 0, 1), r)
        box((.44, .48, .8), (0, 0, -.4), pants, leg)
        box((.48, .62, .24), (0, -.06, -.88), dark, leg)
        legs.append(leg)
    sword = []
    if c.get("sword"):
        h = empty((0, -.1, -.85), arms[1])
        sword = [box((.14, .25, .14), (0, 0, 0), dark, h), box((.5, .1, .1), (0, -.17, 0), (.8, .55, .1), h),
                 box((.13, 1.5, .05), (0, -.95, 0), (.3, .7, 1), h, 4)]
    if c.get("hammer"):
        sword += hammer(arms[1], (0, -.1, -.85))
    extras(kind, r, head, arms)
    r.scale = (c.get("scale", 1),) * 3
    return dict(root=r, arms=arms, legs=legs, mouth=mouth, eyes=eyes, brows=brows, sword=sword, head=head)

# ---------- sets
SETS = {  # floor, sky, key light colour
    "street": ((.06, .065, .08), (.02, .035, .12), (1, .8, .6)),
    "dungeon": ((.045, .04, .038), (.004, .003, .006), (1, .55, .3)),
    "cavern": ((.035, .02, .05), (.012, .002, .025), (.55, .35, 1)),
    "canyon": ((.2, .11, .06), (.45, .17, .07), (1, .65, .35)),
    "void": ((.008, .008, .012), (0, 0, .004), (.5, .7, 1)),
}
name = J.get("set") if J.get("set") in SETS else "street"
floor, sky, tint = SETS[name]
snow = bool(J.get("snow")) and name not in ("dungeon", "cavern")
if snow:
    floor = (.62, .68, .8)
box((60, 60, .2), (0, 0, -.1), floor)
for _ in range(90):                                              # floor tiles / rubble
    box((rnd.uniform(.3, 1), rnd.uniform(.3, 1), .04), (rnd.uniform(-9, 9), rnd.uniform(-9, 12), .01),
        tuple(c * rnd.uniform(.6, 1.7) for c in floor))
for i in range(14):
    side, y = (-1 if i % 2 else 1), (i // 2) * 3.5 - 3
    if name == "street":
        h = rnd.uniform(3, 8)
        col = (rnd.uniform(.03, .3), rnd.uniform(.03, .18), rnd.uniform(.08, .3))
        box((3, 3.2, h), (side * 6.5, y, h / 2), col)
        box((3.3, 3.4, .25), (side * 6.5, y, h), (.02, .02, .03))
        for wz in range(1, int(h), 2):
            for wy in (-.8, .8):
                box((.08, .6, .8), (side * 4.98, y + wy, wz + .4), (1, .6, .15), glow=3 if rnd.random() < .6 else 0)
    elif name == "dungeon":
        box((1.2, 1.2, 7), (side * 5, y, 3.5), (.1, .09, .085))
        box((1.6, 1.6, .4), (side * 5, y, .2), (.06, .055, .05))
        shape("cone", (.3, .3, .7), (side * 4.2, y, 2.8), (1, .35, .03), glow=9)
    elif name in ("cavern", "canyon"):
        h = rnd.uniform(3, 9)
        rock = (.07, .03, .11) if name == "cavern" else (.33, .14, .07)
        for k in range(int(h)):
            box((rnd.uniform(2, 3.5), rnd.uniform(2.5, 4), 1.05), (side * rnd.uniform(6, 7), y, k + .5),
                tuple(c * rnd.uniform(.7, 1.3) for c in rock))
        if name == "cavern":
            c = shape("cone", (.5, .5, 1.8), (side * 4.3, y + 1, .8), (.35, .1, 1), glow=4)
            c.rotation_euler.y = side * .3

# ---------- street details (instancing)
def copies(o, spots):
    for s in spots:
        d = o.copy()  # shares the same mesh
        sc.collection.objects.link(d)
        d.location = s

if name == "street":
    for x in (-4.2, 4.2):
        box((1.5, 44, .12), (x, 10, .06), (.18, .18, .19))
        for y in range(-2, 23, 8):
            street_light(Vector((x, y, 0)))
    line = box((.15, 1.2, .02), (0, -5, .05), (.8, .8, .7))
    copies(line, [(0, y, .05) for y in range(-2, 26, 3)])
    can = shape("cylinder", (.5, .5, .8), (-4.5, 1, .52), (.03, .12, .08))
    copies(can, [(4.5, 5, .52), (-4.5, 13, .52), (4.5, 17, .52)])

# ---------- sky (indoor sets stay dark)
time = J.get("time") if J.get("time") in ("night", "day", "sunset") else "night"
outdoor = name not in ("dungeon", "cavern")
SKIES = {  # horizon, top, sun energy, sun colour
    "night": ((.045, .085, .22), (.002, .004, .022), 1.6, (.55, .65, 1)),
    "day": ((.55, .75, .95), (.07, .25, .75), 3.2, (1, .95, .85)),
    "sunset": ((1, .3, .06), (.05, .03, .18), 2.4, (1, .5, .2)),
}
if outdoor:
    if time == "night":
        stars = random.Random(3)
        for _ in range(220):
            d = stars.uniform(.07, .17)
            shape("sphere", (d, d, d), (stars.uniform(-32, 32), 45, stars.uniform(3, 34)), (.85, .9, 1), glow=3)
        shape("sphere", (2.6, .3, 2.6), (-6, 44, 17), (.85, .9, 1), glow=2)
    else:
        shape("sphere", (3, .3, 3), (-7, 44, 17 if time == "day" else 5), (1, .85, .45), glow=5)
        cloud = (.95, .96, 1) if time == "day" else (1, .45, .3)
        for cx, cz in ((-14, 13), (2, 20), (12, 11), (-3, 27), (17, 24)):
            for k in range(4):
                shape("sphere", (3.5 - k * .4, 1.5, 1.6), (cx + k * 1.6 - 2.4, 42, cz + rnd.uniform(-.4, .4)), cloud, glow=.7)

# ---------- cast
cast, actor = J["cast"], J["actor"]
cast = {n: {"type": n, **c} for n, c in cast.items()}            # a name like "angel" is enough
others = [n for n in cast if n not in ("boss", "extra")]
people = {n: character(cast[n], (i - (len(others) - 1) / 2) * 2.2) for i, n in enumerate(others)}
if "extra" in cast:                                              # stands behind, between the two
    people["extra"] = character(cast["extra"], 0)
    people["extra"]["root"].location = (0, 2.4, 0)
if "boss" in cast and (name == "cavern" or "boss" in (actor, J["speaker"])):
    b = character(cast["boss"], 0, boss=True)
    b["root"].location = (0, 7, 0)
    b["root"].scale = (3.5, 3.5, 3.5)
    people["boss"] = b
if actor not in people:
    actor = others[0]

# ---------- story props designed by the writer
for p in J.get("props", [])[:40]:
    if p.get("kind") in OBJECTS:
        OBJECTS[p["kind"]](Vector(p["pos"]))
        continue
    o = shape(p.get("shape", "box"), p["size"], p["pos"], p["color"], glow=p.get("glow", 0))
    base, move = Vector(p["pos"]), p.get("move", "")
    if move:
        for f in range(1, N + 1):
            u, t = f / N, f / FPS
            if move == "rise":
                key(o, "location", base - Vector((0, 0, 3 * (1 - min(1, u * 1.6)))), f)
            elif move == "fall":
                key(o, "location", base + Vector((0, 0, 6 * max(0, 1 - u * 1.8))), f)
            elif move == "float":
                key(o, "location", base + Vector((0, 0, .2 * math.sin(t * 3))), f)
            elif move == "spin":
                key(o, "rotation_euler", (0, 0, t * 2), f)
            elif move == "grow":
                key(o, "scale", (min(1, u * 2),) * 3, f)

# ---------- system window
hud = J.get("hud", "")
if hud:
    g = empty((0, -.9, 3.45))
    box((2.3, .04, .9), (0, 0, 0), (.005, .03, .09), g, .6)
    for z in (-.46, .46):
        box((2.36, .05, .04), (0, -.01, z), (.1, .7, 1), g, 6)
    cu = bpy.data.curves.new("t", "FONT")
    words, rows = hud.upper().split(), [""]
    for w in words[:10]:
        if len(rows[-1]) + len(w) > 16:
            rows.append("")
        rows[-1] = (rows[-1] + " " + w).strip()
    cu.body, cu.align_x, cu.align_y = "\n".join(rows[:3]), "CENTER", "CENTER"
    cu.size = min(.24, 3.4 / max(len(r) for r in rows))
    cu.materials.append(mat((.6, .95, 1), 4))
    t = link(bpy.data.objects.new("t", cu), (0, -.06, 0), g)
    t.rotation_euler.x = math.pi / 2
    for f in range(1, N + 1):
        key(g, "scale", (1, 1, min(1, f / (FPS * .2))), f)

# ---------- animation
speaker, action = J["speaker"], J["action"]
for n, p in people.items():
    base = p["root"].location.copy()
    boss = n == "boss"
    phase = rnd.random() * 6
    for f in range(1, N + 1):
        t, u = f / FPS, f / N
        al = ar = ll = lean = tilt = spin = 0
        al = ar = math.sin(t * 2 + phase) * .06
        pos = base + Vector((0, 0, .025 * math.sin(t * 2.5 + phase)))
        if n == actor:
            sw = math.sin(t * (7 if action == "walk" else 11))
            if action in ("walk", "run"):
                al = sw * (.6 if action == "walk" else 1.2)
                ar, ll = -al, -al
                pos.y += 1.5 - 2.5 * u
                lean = .25 if action == "run" else .05
            elif action == "jump":
                pos.z += abs(math.sin(t * 5)) * .9
                al = ar = -2.6
            elif action == "point":
                ar = -1.55 * min(1, t * 4)
            elif action in ("swing", "draw"):
                ar = -2.8 + 2.2 * min(1, max(0, t - .25) * 3) if action == "swing" else -1.7 * min(1, t * 2)
                lean = .15
            elif action == "power":
                al = ar = -2.4 * min(1, t * 2)
                pos.x += rnd.uniform(-.02, .02)
            elif action == "fall":
                lean = -1.45 * min(1, u * 2)
                al = ar = -.8
            elif action == "kneel":
                pos.z -= .55 * min(1, t * 2)
                lean, ll, tilt = .35, -1.2, .35
            elif action == "turn":
                spin = math.pi * (1 - min(1, u * 1.6))                  # back to us, then turns round
            elif action == "scared":
                al = ar = -1.9
                pos.x += .03 * math.sin(t * 40)
                pos.y += .6 * min(1, u * 2)
        key(p["root"], "location", pos, f)
        key(p["root"], "rotation_euler", (lean, 0, spin), f)
        key(p["head"], "rotation_euler", (tilt, 0, .08 * math.sin(t * 1.3 + phase)), f)
        key(p["arms"][0], "rotation_euler", (al, 0, 0), f)
        key(p["arms"][1], "rotation_euler", (ar, 0, 0), f)
        key(p["legs"][0], "rotation_euler", (ll, 0, 0), f)
        key(p["legs"][1], "rotation_euler", (-ll, 0, 0), f)
        talking = n == speaker and f % 4 < 2
        key(p["mouth"], "scale", (.8 if talking else 1, 1, 3.5 if talking else 1), f)
        blink = (f + int(phase * 7)) % (FPS * 3) < 2
        for e in p["eyes"]:
            key(e, "scale", (1, 1, .1 if blink else 1), f)
        mood = {"scared": .35, "kneel": .3, "fall": .3}.get(action, -.3 if boss or action in ("power", "draw", "swing", "point") else 0)
        for s, br in zip((-1, 1), p["brows"]):
            key(br, "rotation_euler", (0, s * mood if n == actor or boss else s * .05, 0), f)
    if p["sword"]:
        show = not hud and action in ("draw", "swing", "power", "run") and n == actor
        for o in p["sword"]:
            o.hide_render = not show

# ---------- particles
fx = J.get("fx", "")
colors = {"sparks": (1, .55, .08), "heal": (.1, .7, 1), "shatter": (.7, .85, 1), "embers": (1, .15, .02)}
center = people[actor]["root"].location
fx_x = (others.index(actor) - (len(others) - 1) / 2) * 2.2 if actor in others else 0
if fx in colors:
    for _ in range(35):
        o = box((.07, .07, .07), (0, 0, 0), colors[fx], glow=8)
        v = Vector((rnd.uniform(-1, 1), rnd.uniform(-.8, .5), rnd.uniform(-.2, 1.4)))
        start = Vector((fx_x, 2.4 if actor == "extra" else 0, 1.5))
        for f in range(1, N + 1):
            t = f / FPS
            if fx in ("heal", "embers"):
                u = (t * .6 + v.z) % 1
                pos = start + Vector((v.x, v.y, u * 3 - 1.5))
            else:
                pos = start + v * (t * 3) + Vector((0, 0, -2.5 * t * t))
            key(o, "location", pos, f)
            key(o, "rotation_euler", (t * 5 * v.x, t * 4 * v.y, 0), f)

# ---------- snow (instancing: one flake, many copies)
if snow:
    flake = box((.05, .05, .05), (0, 0, -1), (.95, .97, 1), glow=1)
    for _ in range(160):
        o = flake.copy()
        sc.collection.objects.link(o)
        x, y, z = rnd.uniform(-7, 7), rnd.uniform(-4, 12), rnd.uniform(0, 8)
        for f in range(1, N + 1):
            t = f / FPS
            key(o, "location", (x + .15 * math.sin(t * 2 + z), y, (z - 1.2 * t) % 8), f)

# ---------- blood (drops that fall with gravity, and a growing puddle)
if fx == "blood":
    red = bpy.data.materials.new("blood")
    red.use_nodes = True
    shader = red.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (.22, 0, .002, 1)
    shader.inputs["Roughness"].default_value = .12                # wet look
    size = people[actor]["root"].scale.z
    start = Vector((center.x, center.y - .45 * size, 1.55 * size))
    drop = shape("sphere", (.11, .11, .11), (0, 0, -1), (.22, 0, 0))
    drop.data.materials[0] = red
    for _ in range(60):
        o = drop.copy()                                          # same mesh, many drops
        sc.collection.objects.link(o)
        v = Vector((rnd.uniform(-1.4, 1.4), rnd.uniform(-1.6, .2), rnd.uniform(.3, 3.2)))
        wait, r = rnd.uniform(0, .25), rnd.uniform(.5, 1.3)
        land = (v.z + math.sqrt(v.z * v.z + 19.6 * start.z)) / 9.8
        for f in range(1, N + 1):
            t = min(max(0, f / FPS - wait), land)
            pos = start + v * t + Vector((0, 0, -4.9 * t * t))
            flat = t >= land
            if flat:
                pos.z = .06
            key(o, "location", pos, f)
            key(o, "scale", (r * 1.8, r * 1.8, r * .2) if flat else (r, r, r * 1.5), f)
    me = bpy.data.meshes.new("puddle")
    edge = [(math.cos(a) * d, math.sin(a) * d, 0) for a, d in
            ((i * math.tau / 24, rnd.uniform(.55, 1)) for i in range(24))]
    me.from_pydata(edge, [], [list(range(24))])
    me.materials.append(red)
    pool = link(bpy.data.objects.new("puddle", me), (start.x, start.y - .2, .055))
    for f in range(1, N + 1):
        grow = .1 + .9 * min(1, f / FPS / 1.5)
        key(pool, "scale", (grow, grow, 1), f)

# ---------- camera
cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")), (0, 0, 0))
sc.camera = cam
cam.data.lens = 35
focus = Vector((fx_x, {"boss": 7, "extra": 2.4}.get(actor, 0), 0))
big = 3.5 if actor == "boss" else 1
SHOTS = {  # start, end, target height
    "close": ((.3, -3.4, 2.5), (0, -2.9, 2.45), 2.35),
    "wide": ((-1.2, -10, 3.2), (1.2, -9.5, 3), 1.9),
    "push": ((0, -8, 2.6), (0, -3.8, 2.4), 2.2),
    "aerial": ((2, -6, 7), (-2, -7, 9), 1),
    "low": ((-1.8, -4.8, .35), (-.6, -4.3, .5), 2.3),
    "ots": ((1.9, 3.2, 3.2), (1.4, 2.8, 3), 2.2),
    "orbit": ((-4, -5, 2.8), (4, -5, 2.8), 1.8),
}
cam_name = J["camera"]
if cam_name == "ots" and (hud or actor == "boss" or "boss" not in people):
    cam_name = "push"
a, b, h = SHOTS.get(cam_name, SHOTS["wide"])
if actor != "boss":                                              # aim at short and tall characters
    tall = people[actor]["root"].scale.z
    h *= tall
    a, b = [(v[0], v[1] * max(1, tall), v[2] * tall) for v in (a, b)]
if hud:
    a, b, h = (0, -7, 3), (0, -6, 3), 2.6
    focus, big = Vector((0, 0, 0)), 1
for f in range(1, N + 1):
    u = (f - 1) / max(1, N - 1)
    u = u * u * (3 - 2 * u)
    off = Vector(a).lerp(Vector(b), u) * (1 if big == 1 else 2.2)
    pos = focus + off
    aim = focus + Vector((0, 4 if cam_name == "ots" else 0, h * big * (.85 if big > 1 else 1)))
    if J.get("shake") and f < FPS * .7:
        k = .25 * (1 - f / (FPS * .7))
        pos += Vector((rnd.uniform(-k, k), 0, rnd.uniform(-k, k)))
    key(cam, "location", pos, f)
    key(cam, "rotation_euler", (aim - pos).to_track_quat("-Z", "Y").to_euler(), f)

# ---------- light
def light(kind, energy, color, loc=(0, 0, 0), rot=(0, 0, 0)):
    d = bpy.data.lights.new("l", kind)
    d.energy, d.color = energy, color
    o = link(bpy.data.objects.new("l", d), loc)
    o.rotation_euler = rot
    return o

light("SUN", SKIES[time][2] if outdoor else 2.2, SKIES[time][3] if outdoor else tint, rot=(.8, .2, -.5))
light("SUN", 2.5, (.3, .5, 1), rot=(-1.0, -.3, .4))              # rim from behind
light("AREA", 80, (.8, .85, 1), (0, -4, 4), (.9, 0, 0))
if fx in colors:
    light("POINT", 70, colors[fx], (fx_x, -1, 1.8))
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*sky, 1)
if outdoor:                                                     # horizon-to-top gradient
    nt = sc.world.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    ramp.color_ramp.elements[0].color = (*SKIES[time][0], 1)
    ramp.color_ramp.elements[1].position = .45
    ramp.color_ramp.elements[1].color = (*SKIES[time][1], 1)
sc.view_settings.view_transform = "Standard"

sc.render.engine = "CYCLES"
sc.cycles.samples = J.get("samples", 12)
sc.cycles.max_bounces = 3
try:
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception as e:
    print("no denoiser:", e)
    sc.cycles.use_denoising = False
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = 432, 768
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, N
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = out + "/f_"
bpy.ops.render.render(animation=True)
