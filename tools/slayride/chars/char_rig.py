"""Slay Ride live character rigs, built and animated in Blender 4.2 (headless), exported in the live-rig format
frontend/charrig.js plays: rig.json + geo.bin + <clip>.bin - every piece a skinned mesh, every bone a 2D affine per frame
at 30 fps, eased on a Catmull-Rom curve at the screen's own rate.

  blender -b --python tools/slayride/chars/char_rig.py -- <santa|snowman> [build] [export] [render] [clips=a,b]
-> art/slayride/chars/<rig>/rig_build/rig/ (rig.json, geo.bin, <clip>.bin), parts_rig/<tex>.png (the textures the packer
   reads), qa/ (Blender renders only with "render"; tools/slayride/chars/sheet.py photographs the packed rig instead)

This file is the ENGINE. What is built for Santa and Brutus is in santa_rig.py (bones, layers, weights, slots, springs), what
they do in santa_acts.py (every clip, keyed pose to pose); the drawings come from cut_v3.py, cut_face.py, cut_hands.py,
cut_handful.py and cut_acts.py; pack_rig.py packs the result.

  * a piece is a grid mesh over its drawing, weighted by smooth fields ("stack"), or - the whole-body key drawings - by
    Blender's own bone heat ("auto"); a smear piece (a drawing dragged along one axis) takes the weights of its sharp one
  * primary motion is keyed per frame from pose-to-pose tracks (Catmull-Rom through an animator's keys: anticipation,
    overshoot, settle, overlap); SECONDARY motion is SIMULATED: beard, hat, pom-pom, chains, medallion, coat, belly, rope,
    paper, antlers, ears, tail and bell are damped springs driven by their pivot's real acceleration and their parent's
    turn, read back from Blender's evaluated pose every frame, one spring at a time down each chain, and baked
  * a clip carries only the bones that move in it, on its TRACKS (santa / head / brutus: charrig.js plays tracks side by
    side), its slots' drawings with their dissolves ("att"), and how much of the smear shows on its fastest frames ("sm":
    measured here from how fast the piece really moves, turned into the piece's own axes)
  * live effects hang off points on bones (rig.json "points"); the cigar smoke is the Blender fluid-sim clips
    (tools/slayride/blender/smoke_sim.py), emitted on the frames in each clip's "emit"; clips are int16 (rig.json clips_q)"""
import json, math, os, shutil, struct, sys

import bpy
import numpy as np
from mathutils import Vector, kdtree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CHARS = os.path.join(ROOT, "art", "slayride", "chars")
FPS = 30
CELL = 22                      # default mesh grid cell, art px (a part may set its own)
QA, QT = 1 / 16384, 1 / 8      # int16 clip quantisation: 2x2 part, shift (px)
TOSS_MANY_AT = 21              # the frame the handful leaves his hand (toss_many; rig.json clips.toss_many.release)

# ------------------------------------------------------------------ the rigs (art px: x right, y down)

sys.path.insert(0, HERE)
import santa_rig as SR  # noqa: E402
import santa_acts as SA  # noqa: E402

BRUTUS_S = SR.BS
bt, bt_inv = SR.bt, SR.bt_inv


RIGS = {
    "santa": SA.RIG,
    "snowman": dict(
        art=(1024, 1536), ground=1500, top=36,
        bones=[
            ("root", (560, 1480), (560, 1380), None),
            ("body", (560, 1250), (560, 560), "root"),
            ("head", (330, 505), (290, 150), "body"),
            ("arm_l", (292, 712), (120, 785), "body"),
            ("claw", (120, 785), (130, 560), "arm_l"),
        ],
        ik={},
        parts=[
            ("base", "snowman", "base", ("zones", [(1260, "root"), (1060, "body")])),
            ("arm_l", "snowman", "arm_l", ("near", ["arm_l", "claw"])),
            ("head", "snowman", "head", ("rigid", "head")),
        ],
        springs={},
        points={"mouth": ("head", (330, 420)), "brow": ("head", (300, 300))},
        live_fx={},
        clips={"idle": (120, True), "play": (60, True), "riff": (90, False), "win": (60, False)},
    ),
}

# ------------------------------------------------------------------ curves


from curves import *  # noqa: E402,F401,F403


def snowman_pose(clip, f, n):
    P = {}
    R = lambda b, r=0.0, x=0.0, y=0.0, sx=1.0, sy=1.0: P.__setitem__(b, (r, x, y, sx, sy))
    if clip == "idle":
        g = wave(f, n, 2)
        R("body", 1.2 * g, 0, 0, 1 - .006 * g, 1 + .01 * g)
        R("head", 2.5 * wave(f, n, 2, .12))
        R("arm_l", 3 * wave(f, n, 4, .1))
        R("claw", 4 * wave(f, n, 4, .3))
    elif clip == "play":                                     # the loop he plays the column with: two beats a loop
        beat = abs(math.sin(2 * math.pi * f / n))
        R("root", 0, 0, 8 * beat)
        R("body", -3 * math.sin(2 * math.pi * f / n), 0, 0, 1 + .012 * beat, 1 - .02 * beat)
        R("head", -14 * beat + 3)                               # head-banging
        strum = math.sin(2 * math.pi * 4 * f / n)               # four strums a loop
        R("arm_l", 10 * strum)
        R("claw", -16 * strum)
    elif clip == "riff":
        e = env1(f, n, 10)
        windmill = hold(f, 10, 30, 60, 80)
        R("arm_l", -40 * windmill * math.sin(math.pi * (f - 10) / 25) if 10 < f < 80 else 0)
        R("claw", 20 * windmill)
        R("head", -18 * abs(math.sin(2 * math.pi * 3 * f / n)) * e)
        R("root", 0, 0, 16 * bump(f, 30, 56))
        R("body", -5 * e * math.sin(2 * math.pi * f / n))
    elif clip == "win":
        e = env1(f, n)
        R("head", -10 * abs(math.sin(2 * math.pi * 2 * f / n)) * e)
        R("arm_l", 12 * math.sin(2 * math.pi * 3 * f / n) * e)
        R("root", 0, 0, 10 * abs(math.sin(math.pi * 2 * f / n)) * e)
    return P


POSES = {"santa": SA.pose, "snowman": snowman_pose}
FACE = SR.FACE
LENS, EYE = SR.LENS, SR.EYE


def simplify(vals, tol=.012):
    """A curve sampled per frame as keys [[frame, value]] (Ramer-Douglas-Peucker, linear between keys)."""
    n = len(vals)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        worst, wi = 0.0, -1
        for i in range(a + 1, b):
            v = vals[a] + (vals[b] - vals[a]) * (i - a) / (b - a)
            e = abs(vals[i] - v)
            if e > worst:
                worst, wi = e, i
        if worst > tol:
            keep[wi] = True
            stack += [(a, wi), (wi, b)]
    return [[i, round(vals[i], 3)] for i in range(n) if keep[i]]


def face_export(R, clip_names, fnames):
    """rig.json "face": the face bones charrig.js poses every frame (after the clip's bones), the channels, the lids,
    the blinks, each clip's channel keys and the presets."""
    allb = clip_names + fnames
    head = {b[0]: b[1] for b in R["bones"]}
    parent = {b[0]: b[3] for b in R["bones"]}
    drive = [[allb.index(b), allb.index(parent[b]), round(head[b][0], 2), round(head[b][1], 2)] for b in fnames]
    for b in FACE["post"]:                       # a clip bone the face turns after the clip (its own matrix)
        drive.append([allb.index(b), allb.index(b), round(head[b][0], 2), round(head[b][1], 2)])
    dname = [allb[d[0]] for d in drive]
    whos = ["s", "b"]
    chans = list(FACE["channels"])

    def deltas(bones):
        out = []
        for b, v in bones.items():
            v = tuple(v) + (0.0, 0.0, 0.0, 1.0, 1.0)[len(v):]
            out.append([dname.index(b), v[0], v[1], v[2], round(v[3] - 1, 4), round(v[4] - 1, 4)])
        return out
    lids = []
    groups = ["s", "b"]
    for b, who in FACE["lids"].items():
        H = (LENS["n"] if b == "s_lid_n" else LENS["f"])["H"] if who == "s" else (EYE["n"] if b == "b_lid_n" else EYE["f"])["H"] * BRUTUS_S
        groups.append(b)
        lids.append([dname.index(b), round(H, 2), whos.index(who), len(groups) - 1])
    groups.append("s_blink")                    # the turned heads' painted shut eyes: shown while the blink is shut
    clips = {}
    for clip, (n, loop) in R["clips"].items():
        frames = n
        rows = [SA.face_curves(clip, f, n) for f in range(frames)]
        tr = []
        for ch in chans:
            v = [max(0.0, round(r.get(ch, 0.0), 4)) for r in rows]     # (no channel goes below its rest)
            if loop:
                v.append(v[0])                  # the loop's seam: the key at n is frame 0's
            tr.append([] if max(abs(x) for x in v) < 1e-3 else simplify(v))
        if any(tr):                             # (a clip with nothing on its faces carries nothing)
            clips[clip] = {chans[i]: k for i, k in enumerate(tr) if k}
    blink = []
    for who, B in FACE["blink"].items():
        blink.append(dict(who=whos.index(who), every=list(B["every"]), double=B["double"], seed=B["seed"],
                          close=B["close"], hold=B["hold"], open=B["open"], d=deltas(B["bones"])))
    return dict(first=len(clip_names), lidfade=FACE["lidfade"], drive=drive, names=dname, who=whos, channels=chans,
                chwho=[whos.index(FACE["channels"][c]["who"]) for c in chans],
                lid=[FACE["channels"][c].get("lid", 0.0) for c in chans],
                d=[deltas(FACE["channels"][c]["bones"]) for c in chans], lids=lids, groups=groups,
                gwho=[whos.index(g[0]) for g in groups], blink=blink, clips=clips)


# ------------------------------------------------------------------ scene


def reset():
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.fps = FPS
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    return sc


def blend_xyz(R, x, y, depth=0.0):
    W, H = R["art"]
    return Vector(((x - W / 2) / 100, depth, (H / 2 - y) / 100))


def to_art(R, m):
    W, H = R["art"]
    cx, cy = W / 2, H / 2
    a, cc = m[0][0], -m[0][2]
    b, d = -m[2][0], m[2][2]
    tx = 100 * m[0][3] + cx - a * cx - cc * cy
    ty = cy - 100 * m[2][3] - b * cx - d * cy
    return a, b, cc, d, tx, ty


def build_armature(R):
    arm = bpy.data.armatures.new("rig")
    ob = bpy.data.objects.new("rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for name, h, t, parent in R["bones"]:
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = blend_xyz(R, *h), blend_xyz(R, *t)
        eb.align_roll(Vector((0, -1, 0)))          # local Z toward the camera: Z rotation turns it in the picture
        if parent:
            eb.parent = arm.edit_bones[parent]
            eb.use_connect = False
        if name in R.get("stiff", ()):
            eb.inherit_scale = "NONE"
    bpy.ops.object.mode_set(mode="POSE")
    for pb in ob.pose.bones:
        pb.rotation_mode = "XYZ"
    for bone, spec in R["ik"].items():
        c = ob.pose.bones[bone].constraints.new("IK")
        c.target, c.subtarget, c.chain_count = ob, spec["target"], spec["chain"]
        c.use_stretch = False
        c.iterations = 500
        b = ob.pose.bones[bone]
        chain = [b, b.parent][:spec["chain"]]
        for pb in chain:
            pb.lock_ik_x = pb.lock_ik_y = True
            pb.ik_stiffness_z = spec["stiff"].get(pb.name, 0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def piece_texture(rig_name, tex, src):
    """The picture a piece is drawn from (the packer reads parts_rig/<tex>.png)."""
    char, sub, piece = src
    from_dir = os.path.join(CHARS, char, sub)
    box = json.load(open(os.path.join(from_dir, "parts.json")))["parts"][piece]["box"]
    p = os.path.join(from_dir, piece + ".png")
    img = bpy.data.images.load(p)
    dst_dir = os.path.join(CHARS, rig_name, "parts_rig")
    os.makedirs(dst_dir, exist_ok=True)
    shutil.copyfile(p, os.path.join(dst_dir, tex + ".png"))
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    return img, box, px.reshape(h, w, 4), w, h                 # rows bottom-up, as Blender stores them


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


BONE = {}
FIELDS = {}
PARTS = {}                     # tex -> part spec (for "@tex" roots)


def fields(char, sub="parts_v3"):
    key = (char, sub)
    if key not in FIELDS:
        p = os.path.join(CHARS, char, sub, "fields.npz")
        if not os.path.exists(p):
            p = os.path.join(CHARS, char, "parts", "fields.npz")
            sub = "parts"
        meta = json.load(open(os.path.join(CHARS, char, sub, "parts.json")))
        FIELDS[key] = ({k: v.astype(np.float32) / 255 for k, v in np.load(p).items()} if os.path.exists(p) else {},
                       meta.get("fields", {}).get("scale", 4))
    return FIELDS[key]


BEARDS = {}


def hair_at(layer, x, y):
    """What each of its bones has of a beard layer at RIG px (x, y), 0..1 (cut_beard.py; its head has the rest)"""
    if not BEARDS:
        BEARDS.update(np.load(os.path.join(CHARS, "santa", "parts_act", "beard.npz")))
    a, (bx, by, _, _) = BEARDS[layer], SR.ACT[layer]["box"]
    h, w = a.shape[:2]
    fx, fy = min(w - 1.001, max(0.0, (x - bx) / 2 - .5)), min(h - 1.001, max(0.0, (y - by) / 2 - .5))
    i, j = int(fx), int(fy)
    u, v = fx - i, fy - j
    return ((a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v) / 200


def smooth01(v, a, b):
    if a == b:
        return 1.0 if v >= a else 0.0
    u = max(0.0, min(1.0, (v - a) / (b - a)))
    return u * u * (3 - 2 * u)


def in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def field_at(char, spec, x, y):
    """A weight field's value at SOURCE px (x, y) (Brutus's own px for his pieces)."""
    if isinstance(spec, tuple):
        k = spec[0]
        if k == "y":
            return smooth01(y, spec[1], spec[2])
        if k == "ax":
            (ax, ay), (bx, by), d0, d1 = spec[1:]
            n = math.hypot(bx - ax, by - ay) or 1.0
            return smooth01(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / n, d0, d1)
        if k == "dist":
            (cx, cy), d0, d1 = spec[1:]
            return smooth01(math.hypot(x - cx, y - cy), d0, d1)
        if k == "poly":                         # inside a polygon, feathered `spec[2]` px across its edge
            poly, fe = spec[1], spec[2]
            d = min(seg_dist(x, y, *poly[i], *poly[(i + 1) % len(poly)]) for i in range(len(poly)))
            sd = d if in_poly(x, y, poly) else -d
            return smooth01(sd, -fe, fe)
        if k == "mul":
            v = 1.0
            for s in spec[1:]:
                v *= field_at(char, s, x, y)
            return v
        if k == "k":
            return spec[1] * field_at(char, spec[2], x, y)
        if k == "disc":                         # 1 within r0 px of C, 0 beyond r1
            (cx, cy), r0, r1 = spec[1:]
            return 1 - smooth01(math.hypot(x - cx, y - cy), r0, r1)
        if k == "max":
            return max(field_at(char, s, x, y) for s in spec[1:])
        if k == "inv":
            return 1 - field_at(char, spec[1], x, y)
        if k == "lidcol":                       # a lid: how far down its column (from the top edge) over its height
            pts, H = spec[1], spec[2]
            top = float(np.interp(x, [p[0] for p in pts], [p[1] for p in pts]))
            return min(1.0, max(0.0, (y - top) / H))
        raise ValueError(spec)
    F, s = fields(char)
    a = F[spec]
    fx, fy = x / s - .5, y / s - .5
    h, w = a.shape
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    tx, ty = fx - x0, fy - y0
    g = lambda i, j: a[min(h - 1, max(0, j)), min(w - 1, max(0, i))]
    return float((g(x0, y0) * (1 - tx) + g(x0 + 1, y0) * tx) * (1 - ty) + (g(x0, y0 + 1) * (1 - tx) + g(x0 + 1, y0 + 1) * tx) * ty)


def stack_weights(char, spec, x, y):
    """A vertex's weights at RIG px (x, y): the base bone, then each overlay pulling it toward its bone (or toward the
    weights another layer has right there: "@tex", the root of a layer laid over another) by its field."""
    _, base, overlays = spec
    sx, sy = bt_inv(x, y) if char == "brutus" else (x, y)
    w = {base: 1.0}
    for bone, fs in overlays:
        f = field_at(char, fs, sx, sy)
        if f <= 0:
            continue
        w = {b: v * (1 - f) for b, v in w.items()}
        if bone.startswith("@"):
            other = PARTS[bone[1:]]
            for b, v in stack_weights(other["src"][0], other["w"], x, y).items():
                w[b] = w.get(b, 0.0) + f * v
        else:
            w[bone] = w.get(bone, 0.0) + f
    return w


WSTAT = {"dropped": 0.0, "where": None}


def face_kin(pose):
    """the bones his face may hang on (on the reindeer the hat is in his hand, waved)"""
    return {f"{pose}_{b}" for b in (("head", "cig") if pose == "rodeo" else ("head", "hat", "pom", "cig"))}


def cigar_only(ob, R, pose):
    """His cigar's bone moves the cigar, from his lips to its lit end: the heat had it carry his mouth and half his moustache about with it"""
    H, C = f"{pose}_head", f"{pose}_cig"
    (ax, ay), (bx, by) = BONE[C][0], BONE[C][1]
    L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L
    gi = {g.index: g.name for g in ob.vertex_groups}
    head = ob.vertex_groups.get(H) or ob.vertex_groups.new(name=H); cig = ob.vertex_groups.get(C) or ob.vertex_groups.new(name=C)
    for v in ob.data.vertices:
        x, y = v.co.x * 100 + R["art"][0] / 2 - ax, R["art"][1] / 2 - v.co.z * 100 - ay
        w = {gi[g.group]: g.weight for g in v.groups}
        t, off = (x * ux + y * uy) / L, abs(x * uy - y * ux)
        k = smooth01(t, .05, .4) * (1 - smooth01(off, 20, 42)) * (1 - smooth01(t, 1.7, 2.1))
        both = w.get(C, 0) + w.get(H, 0)
        if k < .01 and w.get(C, 0) < .001:
            continue
        cig.add([v.index], both * k, "REPLACE")
        head.add([v.index], both * (1 - k), "REPLACE")


def heat_weights(arm_ob, ob, R, pose):
    """Bone-heat weights from one drawing's own bones (<pose>_*): every other bone stops deforming meanwhile."""
    was = {}
    for b in arm_ob.data.bones:
        was[b.name] = b.use_deform
        b.use_deform = b.name.startswith(pose + "_") and not b.name.startswith(pose + "_k")      # (his beard's have their own layer)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    arm_ob.select_set(True)
    bpy.context.view_layer.objects.active = arm_ob
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for b in arm_ob.data.bones:
        b.use_deform = was[b.name]
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    ob.parent = None
    have = np.zeros(len(ob.data.vertices))
    for v in ob.data.vertices:
        have[v.index] = sum(g.weight for g in v.groups)
    miss = np.nonzero(have < .05)[0]
    if len(miss):                               # a scrap the heat did not reach: its nearest weighted neighbour's
        kd = kdtree.KDTree(len(have) - len(miss))
        ok = [v for v in ob.data.vertices if have[v.index] >= .05]
        for v in ok:
            kd.insert(v.co, v.index)
        kd.balance()
        for i in miss:
            j = kd.find(ob.data.vertices[i].co)[1]
            for gw in ob.data.vertices[j].groups:
                ob.vertex_groups[gw.group].add([int(i)], gw.weight, "REPLACE")
    for who, (x0, y0, x1, y1), mine, to in SR.HEAT_ONLY:
        if who != pose:
            continue
        (ax, ay), (bx, by) = SR.at(SR.POSES[pose][0], x0, y0), SR.at(SR.POSES[pose][0], x1, y1)
        names = {g.index: g.name for g in ob.vertex_groups}
        n = 0
        for v in ob.data.vertices:
            x, y = v.co.x * 100 + R["art"][0] / 2, R["art"][1] / 2 - v.co.z * 100
            if not (ax <= x <= bx and ay <= y <= by):
                continue
            far = [(g.group, g.weight) for g in v.groups if names[g.group][len(pose) + 1:] not in mine]
            w = sum(k for _, k in far)
            if w > .001:
                n += 1
                for g, _ in far:
                    ob.vertex_groups[g].remove([v.index])
                ob.vertex_groups[f"{pose}_{to}"].add([v.index], w, "ADD")
        print(f"HEAT {pose}: {n} verts given back to {to}", flush=True)
    # his face is bone: what of it the heat had tied to his chest or a sleeve stretched it whenever they moved (the head, the hat, the cigar only)
    D, (px, py) = SR.BD.FIGS[pose], SR.ACT["p_" + pose]["box"][:2]
    line, gi, held = [(x + px, y + py) for x, y in D["line"]], {g.index: g.name for g in ob.vertex_groups}, 0
    kin = face_kin(pose)
    fx0, fy0, fx1, fy1 = D["front"]
    for v in ob.data.vertices:
        x, y = v.co.x * 100 + R["art"][0] / 2, R["art"][1] / 2 - v.co.z * 100
        ws = [(g.group, g.weight) for g in v.groups]
        mine = sum(w for g, w in ws if gi[g] in kin)
        inside = in_poly(x, y, line) and mine > .3 or (fx0 - 20 <= x - px <= fx1 + 20 and fy0 - 20 <= y - py <= fy1 + 30 and mine > .02)
        if not inside or mine > .999 * sum(w for _, w in ws):
            continue
        held += 1
        for g, w in ws:
            if gi[g] in kin:
                ob.vertex_groups[g].add([v.index], w / mine, "REPLACE")
            else:
                ob.vertex_groups[g].remove([v.index])
    print(f"HEAT {pose}: {held} verts of his face given to his skull alone", flush=True)
    cigar_only(ob, R, pose)
    print(f"HEAT {pose}: {len(have)} verts, {len(miss)} from neighbours, groups {len(ob.vertex_groups)}", flush=True)


def copy_weights(ob, src, n=1):
    """src's weights where each vertex lies on it: its nearest vertex's, or a blend of its n nearest (a layer that has to move with it to the px)"""
    kd = kdtree.KDTree(len(src.data.vertices))
    for v in src.data.vertices:
        kd.insert((v.co.x, 0, v.co.z), v.index)
    kd.balance()
    names = {g.index: g.name for g in src.vertex_groups}
    for v in ob.data.vertices:
        near = kd.find_n((v.co.x, 0, v.co.z), n)
        ks = [1 / (d * d + 1e-6) for _, _, d in near]
        ws = {}
        for (_, j, _), k in zip(near, ks):
            for gw in src.data.vertices[j].groups:
                ws[names[gw.group]] = ws.get(names[gw.group], 0) + gw.weight * k / sum(ks)
        for nm, w in ws.items():
            (ob.vertex_groups.get(nm) or ob.vertex_groups.new(name=nm)).add([v.index], w, "REPLACE")


def build_part(R, rig_name, arm_ob, idx, part):
    src_char = part["src"][0]
    brutus = src_char == "brutus"
    tex, weights, cell = part["tex"], part["w"], part.get("cell") or CELL
    img, box, px, w, h = piece_texture(rig_name, tex, part["src"])
    bx, by, bw, bh = box
    if brutus:                                  # box in the rig's canvas: scaled, placed at Santa's side
        x0, y0 = bt(bx, by)
        cbox = [x0, y0, bw * BRUTUS_S, bh * BRUTUS_S]
    else:
        cbox = [float(bx), float(by), float(bw), float(bh)]
    nx, ny = max(1, math.ceil(cbox[2] / cell)), max(1, math.ceil(cbox[3] / cell))
    A = px[::-1, :, 3]                          # alpha, top row first

    def cell_has_ink(cx, cy):
        i0, i1 = int(cx / nx * w), int(math.ceil((cx + 1) / nx * w))
        j0, j1 = int(cy / ny * h), int(math.ceil((cy + 1) / ny * h))
        return bool((A[max(0, j0 - 2):min(h, j1 + 2), max(0, i0 - 2):min(w, i1 + 2)] > .02).any())

    keep = [(cx, cy) for cy in range(ny) for cx in range(nx) if cell_has_ink(cx, cy)]
    vid, verts, uvs, faces = {}, [], [], []
    for cx, cy in keep:
        q = []
        for gx, gy in ((cx, cy), (cx, cy + 1), (cx + 1, cy + 1), (cx + 1, cy)):
            if (gx, gy) not in vid:
                vid[(gx, gy)] = len(verts)
                u, v = gx / nx, gy / ny
                verts.append(blend_xyz(R, cbox[0] + u * cbox[2], cbox[1] + v * cbox[3], -.01 * idx))
                uvs.append((u, 1 - v))
            q.append(vid[(gx, gy)])
        faces.append(q)
    me = bpy.data.meshes.new(tex)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="uv")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    ob = bpy.data.objects.new(tex, me)
    bpy.context.scene.collection.objects.link(ob)
    kind, spec = weights[0], weights[1] if len(weights) > 1 else None
    groups = {}
    if kind == "auto":                          # a whole-body drawing: Blender's bone heat, from that drawing's own bones only
        heat_weights(arm_ob, ob, R, spec)
    if kind == "like":                          # a smear: the weights of the sharp piece's vertex nearest each of its own
        copy_weights(ob, bpy.data.objects[spec], weights[2] if len(weights) > 2 else 1)
        if tex.startswith("pm_"):
            pose, kin = tex[3:], face_kin(tex[3:])      # (a plate of his face: nothing of a rein or a sleeve beside it)
            for v in me.vertices:
                far = [(q.group, q.weight) for q in v.groups if ob.vertex_groups[q.group].name not in kin]
                for q, _ in far:
                    ob.vertex_groups[q].remove([v.index])
                if far:
                    ob.vertex_groups[f"{pose}_head"].add([v.index], sum(w for _, w in far), "ADD")
            cigar_only(ob, R, pose)

    def g(name):
        if name not in groups:
            groups[name] = ob.vertex_groups.new(name=name)
        return groups[name]
    for v in me.vertices:
        if kind in ("auto", "like"):
            break
        x = v.co.x * 100 + R["art"][0] / 2
        y = R["art"][1] / 2 - v.co.z * 100
        if kind == "stack":                     # (a hand brought to size: its weights are read where it was drawn)
            ws = stack_weights(src_char, weights, *SR.HN.untaper(part.get("drawn"), x, y))
            top = sorted(ws.values(), reverse=True)
            if len(top) > 4 and top[4] > WSTAT["dropped"]:
                WSTAT["dropped"], WSTAT["where"] = top[4], (tex, round(x), round(y))
            for b, wv in ws.items():
                if wv > .004:
                    g(b).add([v.index], wv, "REPLACE")
            continue
        if kind == "hair":                      # a beard: its layer's own weights; a drawing with three bones for it gives the side locks to the first
            _, layer, pre, root, bones = weights
            q = [float(t) for t in hair_at(layer, x, y)]
            if len(bones) == 3:
                q = [q[0] + q[3] + q[4], q[1], q[2]]
            tot = max(1.0, sum(q))
            for b, wv in [(root, 1 - sum(q) / tot)] + [(pre + b, t / tot) for b, t in zip(bones, q)]:
                if wv > .004:
                    g(b).add([v.index], wv, "REPLACE")
            continue
        if kind == "wchain":                    # the cracked chain: each length on its own bone, blended over a third of it
            u = (x - BONE["wc1"][0][0]) / SR.WH
            i = max(0, min(7, int(u)))
            t = smooth01(u - i, .67, 1.0) if 0 <= u and i < 7 else 0.0
            g(f"wc{i + 1}").add([v.index], 1 - t, "REPLACE")
            if t > .004:
                g(f"wc{i + 2}").add([v.index], t, "REPLACE")
            continue
        if kind == "rigid":
            g(spec).add([v.index], 1.0, "REPLACE")
            continue
        if kind == "near":                      # an arm: by distance to each bone's segment, blended over ~30 px
            ds = [seg_dist(x, y, *BONE[b][0], *BONE[b][1]) for b in spec]
            m = min(ds)
            ws = [math.exp(-(d - m) / 18) for d in ds]
            tot = sum(ws)
            for b, wv in zip(spec, ws):
                if wv / tot > .01:
                    g(b).add([v.index], wv / tot, "REPLACE")
            continue
        # body zones (v1): [(y below which, bone)] e.g. (1010, root): y > 1010 -> root, blending 70 px up into the next
        zs = sorted(spec, key=lambda z: -z[0])            # lowest first
        wts = {}
        for k, (edge, bone) in enumerate(zs):
            if y >= edge:
                wts[bone] = 1.0
                break
            if k + 1 < len(zs) and y > edge - 70:
                t = ease((edge - y) / 70)
                wts[bone] = 1 - t
                wts[zs[k + 1][1]] = t
                break
        else:
            wts[zs[-1][1]] = 1.0
        if not wts:
            wts[zs[-1][1]] = 1.0
        for bone, wv in wts.items():
            if wv > 0:
                g(bone).add([v.index], wv, "ADD")
    mod = ob.modifiers.new("arm", "ARMATURE")
    mod.object = arm_ob
    # flat material for Blender's own QA renders
    mat = bpy.data.materials.new(tex)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = img; ti.interpolation = "Linear"
    em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(ti.outputs["Color"], em.inputs["Color"])
    nt.links.new(ti.outputs["Alpha"], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(mat, attr, val)
        except Exception:
            pass
    me.materials.append(mat)
    return ob, cbox


def camera(R, px_h=720):
    W, H = R["art"]
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = round(px_h * W / H), px_h
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, H) / 100
    cam.location = (0, -10, 0)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.camera = cam


# ------------------------------------------------------------------ animation

KEYED = {}
ZERO = (0.0, 0.0, 0.0, 1.0, 1.0)


def _fcurve(act, path, idx, vals, group):
    fc = act.fcurves.find(path, index=idx)
    if fc is None:
        fc = act.fcurves.new(path, index=idx, action_group=group)
        fc.keyframe_points.add(len(vals))
    co = np.empty(2 * len(vals), np.float32)
    co[0::2] = np.arange(1, len(vals) + 1)
    co[1::2] = vals
    fc.keyframe_points.foreach_set("co", co)
    fc.update()
    return fc


def key_clip(arm_ob, R, rig_name, clip, n, loop):
    """Primary motion from the tracks, keyed every frame (frames 1..n), written straight into the action's curves."""
    pose = POSES[rig_name]
    arm_ob.animation_data_clear()
    for pb in arm_ob.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    frames = n
    KEYED.clear()
    for f in range(frames):
        KEYED[f] = pose(clip, f % n if loop else f, n)
    act = bpy.data.actions.new(f"{rig_name}_{clip}")
    arm_ob.animation_data_create()
    arm_ob.animation_data.action = act
    for pb in arm_ob.pose.bones:
        rest_inv = pb.bone.matrix_local.to_3x3().inverted()
        rot, loc, scl = np.zeros(frames), np.zeros((frames, 3)), np.ones((frames, 2))
        for f in range(frames):
            r, dx, dy, sx, sy = KEYED[f].get(pb.name, ZERO)
            rot[f] = math.radians(r)
            loc[f] = rest_inv @ Vector((dx / 100, 0, dy / 100))     # a shift in screen px into the bone's rest frame
            scl[f] = (sx, sy)
        base = f'pose.bones["{pb.name}"].'
        _fcurve(act, base + "rotation_euler", 2, rot, pb.name)
        for i in range(3):
            _fcurve(act, base + "location", i, loc[:, i], pb.name)
        for i in range(2):
            _fcurve(act, base + "scale", i, scl[:, i], pb.name)
    return frames


def bone_state(arm_ob, name):
    pb = arm_ob.pose.bones[name]
    m = arm_ob.matrix_world @ pb.matrix
    head = m.translation
    d = (m.to_3x3() @ Vector((0, 1, 0)))
    return Vector((head.x, head.z)) * 100, math.atan2(d.z, d.x)


SPRING_STAT = {}


def breeze(b, n, loop, held):
    """The winter air in what hangs off him (SR.BREEZE: degrees, the lag behind the root, 0..1 of a wave): one slow wave going out along
    it, whole in a clip that loops and in the stretch a clip holds in; let in and out at a clip's ends (they meet others there)."""
    if b not in SR.BREEZE:
        return [0.0] * n
    amp, lag = SR.BREEZE[b]
    a0, a1 = (0, n) if loop else held or (0, n)
    T = (a1 - a0) / max(1, round((a1 - a0) / 74))
    out = []
    for f in range(n):
        u = (f - a0) / T - lag
        e = 1.0 if loop else smooth01(f, 0, 12) * (1.0 if held and held[1] >= n else 1 - smooth01(f, n - 12, n - 1))
        out.append(math.radians(amp) * e * (math.sin(2 * math.pi * u) + .35 * math.sin(4 * math.pi * u + 1.3)))
    return out


def simulate_springs(arm_ob, R, frames, loop, clip, only=None):
    """Secondary motion: each spring bone a damped oscillator on top of its keyed pose - a pendulum (turns) driven by
    its pivot's acceleration and its parent's turn, or a bounce ("y": moves up and down) driven by its pivot's vertical
    acceleration - read back from the evaluated pose (IK and every spring above it in the chain included), one bone at
    a time down the hierarchy, and written back into its curves. 4 substeps a frame."""
    if not R["springs"]:
        return
    sc = bpy.context.scene
    act = arm_ob.animation_data.action
    held = (SA.CLIPS.get(clip) or {}).get("loop_at")
    order = [b[0] for b in R["bones"] if b[0] in R["springs"] and (only is None or b[0] in only)]
    SUB = 4
    for b in order:
        spec = R["springs"][b]
        pb = arm_ob.pose.bones[b]
        D = []
        for f in range(frames):
            sc.frame_set(f + 1)
            piv, _ = bone_state(arm_ob, b)
            _, pang = bone_state(arm_ob, pb.parent.name)
            D.append((piv, pang))
        n = len(D)
        ymode = spec[0] == "y"
        if ymode:
            _, period, zeta, gain, lim = spec
        else:
            period, zeta, keep, L, gain, lim = spec
            lim = math.radians(lim)
        w = 2 * math.pi / (period * FPS)
        k, c = w * w, 2 * zeta * w
        hd, tl = pb.bone.head_local, pb.bone.tail_local
        rest_dir = math.atan2(tl.z - hd.z, tl.x - hd.x)
        ph, pt = pb.parent.bone.head_local, pb.parent.bone.tail_local
        rest_par = math.atan2(pt.z - ph.z, pt.x - ph.x)       # what hangs hangs from the DRAWING's angle, whatever frame 0 is
        cycles = 3 if loop else 1
        a = av = 0.0
        out = [0.0] * n
        dang = lambda u, v: (u - v + math.pi) % (2 * math.pi) - math.pi
        for cyc in range(cycles):
            for i in range(n):
                if not loop and i == 0:
                    a = av = 0.0
                ip, inn = (i - 1) % n if loop else max(0, i - 1), (i + 1) % n if loop else min(n - 1, i + 1)
                acc = (D[inn][0] - 2 * D[i][0] + D[ip][0])        # px / frame^2
                if ymode:
                    drive = -acc.y * gain
                    for _ in range(SUB):
                        wall = -4 * k * (abs(a) - lim) * math.copysign(1, a) if abs(a) > lim else 0.0
                        av += (-k * a - c * av + drive + wall) / SUB
                        a += av / SUB
                    out[i] = lim * math.tanh(a / lim)
                    continue
                pacc = dang(D[inn][1], D[i][1]) - dang(D[i][1], D[ip][1])
                ang = rest_dir + dang(D[i][1], rest_par) + a
                t = Vector((-math.sin(ang), math.cos(ang)))         # where the tip moves for +angle (CCW)
                target = -keep * dang(D[i][1], rest_par)
                drive = (-(acc.x * t.x + acc.y * t.y) / L - pacc * .6) * gain
                for _ in range(SUB):
                    # a soft wall past the limit (a chain link, a tail tip, a coat flap only bends so far)
                    wall = -4 * k * (abs(a) - lim) * math.copysign(1, a) if abs(a) > lim else 0.0
                    av += (-k * (a - target) - c * av + drive + wall) / SUB
                    a += av / SUB
                out[i] = lim * math.tanh(a / lim)
        base = f'pose.bones["{b}"].'
        if ymode:
            rest_inv = pb.bone.matrix_local.to_3x3().inverted()
            loc = np.zeros((n, 3))
            for i in range(n):
                r, dx, dy, sx, sy = KEYED[i].get(b, ZERO)
                loc[i] = rest_inv @ Vector((dx / 100, 0, (dy + out[i]) / 100))
            for j in range(3):
                _fcurve(act, base + "location", j, loc[:, j], b)
        else:
            air = breeze(b, n, loop, held)
            rot = np.array([math.radians(KEYED[i].get(b, ZERO)[0]) + out[i] + air[i] for i in range(n)])
            _fcurve(act, base + "rotation_euler", 2, rot, b)
        o = np.array(out) * (1 if ymode else 57.2958)
        # jitter: the largest frame-to-frame change of the spring's own velocity (deg or px per frame^2)
        j2 = np.abs(np.diff(o, 2)).max() if n > 3 else 0.0
        SPRING_STAT.setdefault(b, []).append((clip, float(np.abs(o).max()), float(j2)))


# ------------------------------------------------------------------ export / render


def export_clip(arm_ob, R, frames, dst, clip, names):
    """The clip's own bones on every frame (rest -> posed, art px), int16; also the matrices themselves."""
    sc = bpy.context.scene
    vals = np.zeros((frames, len(names), 6))
    for f in range(frames):
        sc.frame_set(f + 1)
        dg = bpy.context.evaluated_depsgraph_get()
        ae = arm_ob.evaluated_get(dg)
        for i, bn in enumerate(names):
            pb = ae.pose.bones[bn]
            vals[f, i] = to_art(R, ae.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted())
    a = vals.reshape(-1, 6)
    q = np.empty_like(a)
    q[:, :4] = np.round(a[:, :4] / QA)
    q[:, 4:] = np.round(a[:, 4:] / QT)
    assert np.abs(q).max() < 32767, ("clip value out of int16 range", clip, np.abs(a).max(0))
    q.astype("<i2").tofile(os.path.join(dst, clip + ".bin"))
    err = np.abs(q[:, :4] * QA - a[:, :4]).max() * 1500 + np.abs(q[:, 4:] * QT - a[:, 4:]).max()
    return err, vals


# ------------------------------------------------------------------ slots and smears

TRACK_SLOTS = {"santa": ("fig", "hand", "arml"), "head": ("head",), "brutus": ("bhead",)}
SLOT_REST = {"fig": "main", "hand": "belly", "arml": "hang", "head": "look", "bhead": "scowl"}


def atts_of(C):
    """The clip's drawings per slot, each slot of its tracks given one from frame 0 on (a head's own clip may keep the old
    drawing for its first frames)."""
    out = {}
    for tr in C["tracks"]:
        for slot in TRACK_SLOTS[tr]:
            keys = [list(k) for k in C["att"].get(slot, [])]
            if not keys or (keys[0][0] > 0 and C["tracks"] != ("head",)):
                keys.insert(0, [0, SLOT_REST[slot], 2])
            out[slot] = keys
    return out


def shows(part, atts, slot):
    if not part["slot"]:
        return True
    return part["slot"] in atts and any(k[1] in part["att"] for k in atts[part["slot"]])


def att_at(keys, f):
    cur = None
    for k in keys:
        if k[0] <= f:
            cur = k[1]
    return cur


SMEAR_AT = (26, 95)              # art px a frame: a smear begins to show, and shows whole
# Round a swap of drawings: a hard cut on one frame, never two drawings at once - the old one smears into it, the new one
# comes out of it smeared (frames from the cut: amount). A head turns slowly: only a touch, over a drawing that stays solid.
CUT = {"hand": {-1: .9, 0: 1, 1: .7}, "arml": {-1: .9, 0: 1, 1: .7}, "fig": {-1: 1, 0: 1, 1: .8}, "head": {0: .42}, "bhead": {0: .42}}


def smear_track(R, clip, atts, boxes, names, vals, bone_of, extra, snap=None):
    """How much of each slot's smear shows on every frame: from how fast the drawing really moves (its middle's speed along the
    smear's own axis, which turns with the drawing), and round every cut. {slot: {axis: [[frame, amount]]}}."""
    n, idx = len(vals), {b: i for i, b in enumerate(names)}
    out = {}
    for slot, keys in atts.items():
        amt = {"h": np.zeros(n), "v": np.zeros(n)}
        cuts = [k[0] for j, k in enumerate(keys) if j and k[1] != keys[j - 1][1]]
        snap_ = (snap or {}) if slot == "hand" else {}
        soft = [c for c in cuts if c not in snap_]
        ex = [track(f, [tuple(k) for k in extra[slot]]) for f in range(n)] if slot in extra else None
        took = {}
        for f in range(n):
            a = att_at(keys, f)
            has = [ax for ax in ("h", "v") if (slot, a, ax) in boxes and bone_of[(slot, a, ax)] in idx]
            if a is None or not has:
                continue
            sp = {}
            for ax in has:
                (cx, cy), i = boxes[(slot, a, ax)], idx[bone_of[(slot, a, ax)]]
                g0, g1 = max(0, f - 1), min(n - 1, f + 1)
                q = [np.array((m[0] * cx + m[2] * cy + m[4], m[1] * cx + m[3] * cy + m[5])) for m in (vals[g0, i], vals[g1, i])]
                v, m = (q[1] - q[0]) / max(1, g1 - g0), vals[f, i]
                u = np.array((m[0], m[1]) if ax == "h" else (m[2], m[3]))
                sp[ax] = (abs(float(v @ u)) / (np.hypot(*u) or 1), float(np.hypot(*v)))
            ax = max(has, key=lambda x: sp[x][0])
            if f - 1 in cuts and took.get(f - 1) in has:          # out of a cut along one axis, not from one into the other
                ax = took[f - 1]
            took[f] = ax
            along, all_ = sp[ax]
            if slot != "fig" and along > .62 * all_:              # (a whole figure smears only on its cuts: his feet are planted)
                amt[ax][f] = .86 * ease((along - SMEAR_AT[0]) / (SMEAR_AT[1] - SMEAR_AT[0]))
            near = max([CUT[slot].get(f - c, 0) for c in soft] + [snap_[c].get(f - c, 0) for c in snap_], default=0)
            if any(-3 <= f - c <= 5 for c in snap_):               # (a snap: only its own smear, however fast the arm goes)
                amt[ax][f] = 0
            amt[ax][f] = max(amt[ax][f], near, ex[f] if ex else 0)
        for ax, v in amt.items():
            if v.max() > .06:
                K = [[i, round(float(x), 3)] for i, x in enumerate(v) if x > 0 or (i and v[i - 1] > 0) or (i < n - 1 and v[i + 1] > 0)]
                # the old drawing keeps its smear right up to the cut: the new one is often smeared along the other axis, and
                # between the two frames the old would come out sharp for a moment (check_cuts.py)
                K += [[c - .02, round(float(v[c - 1]), 3)] for c in cuts if 0 < c < n and v[c - 1] > v[c]]
                out.setdefault(slot, {})[ax] = sorted(K)
    return out


def mesh_record(R, ob, tex, box, names, geo):
    me = ob.data
    bidx = {b: i for i, b in enumerate(names)}
    vg = {g.index: g.name for g in ob.vertex_groups}
    uvs = [None] * len(me.vertices)
    uvl = me.uv_layers[0].data
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvs[me.loops[li].vertex_index] = tuple(uvl[li].uv)
    vs, bi, bw = [], [], []
    W, H = R["art"]
    for v in me.vertices:
        vs += [100 * v.co.x + W / 2, H / 2 - 100 * v.co.z]
        ws = sorted(((g.weight, vg[g.group]) for g in v.groups if g.weight > .004), reverse=True)[:4]
        tot = sum(w for w, _ in ws) or 1.0
        q = [int(round(255 * w / tot)) for w, _ in ws]
        if q:
            q[0] += 255 - sum(q)
        ids = [bidx[nm] for _, nm in ws]
        while len(q) < 4:
            q.append(0); ids.append(0)
        bi += ids; bw += q
    tris = []
    for poly in me.polygons:
        vv = list(poly.vertices)
        tris += [vv[0], vv[1], vv[2], vv[0], vv[2], vv[3]]
    rec = dict(name=tex, tex=tex, box=[round(x, 2) for x in box], verts=len(me.vertices), tris=len(tris) // 3)
    rec["o_pos"] = len(geo); geo.extend(np.round(np.array(vs) * 8).astype("<i2").tobytes())        # art px x 8
    rec["o_uv"] = len(geo); geo.extend(np.round(np.array([c for uv in uvs for c in (uv[0], 1 - uv[1])]) * 65535).clip(0, 65535).astype("<u2").tobytes())
    rec["o_idx"] = len(geo); geo.extend(struct.pack(f"<{len(tris)}H", *tris))
    while len(geo) % 4:
        geo.append(0)
    rec["o_bi"] = len(geo); geo.extend(struct.pack(f"<{len(bi)}H", *bi))      # (16 bit: a beard for every face took him past 256 bones)
    rec["o_bw"] = len(geo); geo.extend(bytes(bw))
    while len(geo) % 4:
        geo.append(0)
    return rec


def render_qa(arm_ob, clip, frames, qa_dir, picks):
    sc = bpy.context.scene
    out = []
    for f in picks:
        if f >= frames:
            continue
        sc.frame_set(f + 1)
        p = os.path.join(qa_dir, f"{clip}_{f:03d}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        out.append(p)
    return out


def as_part(p):
    """A part spec: a dict or the v1/v2 tuple (tex, char, piece, weights) read from <char>/parts/."""
    if isinstance(p, dict):
        return p
    tex, char, piece, w = p
    return dict(tex=tex, src=(char, "parts", piece), w=w, cell=CELL, slot=None, att=None, sm=None, fv=None, group="core")


def main():
    import time
    t_start = time.time()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    rig_name = argv[0] if argv else "santa"
    stages = set(argv[1:]) or {"build", "export"}
    only = next((a.split("=")[1].split(",") for a in argv if a.startswith("clips=")), None)
    R = RIGS[rig_name]
    R["parts"] = [as_part(p) for p in R["parts"]]
    BONE.update({b[0]: (b[1], b[2]) for b in R["bones"]})
    PARTS.update({p["tex"]: p for p in R["parts"]})
    base = os.path.join(CHARS, rig_name)
    dst = os.path.join(base, "rig_build", "rig")
    qa_dir = os.path.join(base, "qa")
    os.makedirs(dst, exist_ok=True); os.makedirs(qa_dir, exist_ok=True)
    reset()
    arm_ob = build_armature(R)
    parts = []
    for i, part in enumerate(R["parts"]):
        t1 = time.time()
        ob, box = build_part(R, rig_name, arm_ob, i, part)
        parts.append((part["tex"], ob, box))
        if time.time() - t1 > 1:
            print(f"  slow piece {part['tex']} {time.time() - t1:.1f} s", flush=True)
    print(f"MESH built in {time.time() - t_start:.1f} s; the most weight a 4-bone vertex lost: {WSTAT['dropped']:.3f} at "
          f"{WSTAT['where']}", flush=True)
    camera(R)
    vgs = {}
    for tex, ob, _ in parts:                    # the bones each piece hangs on
        gi = {g.index: g.name for g in ob.vertex_groups}
        vgs[tex] = {gi[gw.group] for v in ob.data.vertices for gw in v.groups if gw.weight > .004}
    pts = SR.points() if rig_name == "santa" else {k: {"*": v} for k, v in R["points"].items()}
    used = set().union(*vgs.values()) | {b for d in pts.values() for b, _ in d.values()} | {"chest", "head"} & {b[0] for b in R["bones"]}
    spots = R.get("contact", {}).get("spots", [])
    used |= {sp["bone"] for sp in spots if sp.get("bone")}
    fb = set(R.get("face_bones", []))
    fnames = [b[0] for b in R["bones"] if b[0] in used and b[0] in fb]
    names = [b[0] for b in R["bones"] if b[0] in used and b[0] not in fb]     # the clips' bones
    geo = bytearray()
    recs = [mesh_record(R, ob, tex, box, names + fnames, geo) for tex, ob, box in parts]
    face = face_export(R, names, fnames) if fnames else None
    for rec, part in zip(recs, R["parts"]):
        for k in ("slot", "att", "sm", "group"):
            if part.get(k):
                rec[k] = part[k]
        if part["src"][0] == "brutus":
            rec["who"] = "b"
        if face and part.get("fv"):
            rec["fv"] = face["groups"].index(part["fv"])
    open(os.path.join(dst, "geo.bin"), "wb").write(bytes(geo))
    for _, ob, _ in parts:                      # the meshes need not evaluate while the springs are simulated
        ob.hide_viewport = True
    # each smear's drawing: its middle (art px) and the bone that carries most of it
    boxes, bone_of = {}, {}
    for rec, part in zip(recs, R["parts"]):
        if part.get("sm"):
            x, y, w, h = rec["box"]
            for a in part["att"]:
                key = (part["slot"], a, part["sm"])
                boxes[key] = (x + w / 2, y + h / 2)
                ob = bpy.data.objects[part["tex"]]
                tot = {}
                for v in ob.data.vertices:
                    for gw in v.groups:
                        tot[gw.group] = tot.get(gw.group, 0) + gw.weight
                bone_of[key] = ob.vertex_groups[max(tot, key=tot.get)].name
    jp = os.path.join(dst, "rig.json")
    old = json.load(open(jp)) if only and os.path.exists(jp) else None
    clips = {}
    shots = []
    for clip, (n, loop) in R["clips"].items():
        if only and clip not in only and old and clip in old["clips"] and old["bones"] == names:
            clips[clip] = old["clips"][clip]
            continue
        if only and clip not in only:
            continue
        t0 = time.time()
        C = SA.CLIPS[clip] if rig_name == "santa" else dict(tracks=("santa",), att={}, emit=[], sm={}, loop_at=None, contact=None, release=None, cut=8)
        atts = atts_of(C) if rig_name == "santa" else {}
        mine = set()
        for part in R["parts"]:
            tr = "brutus" if part["src"][0] == "brutus" else "head" if part["slot"] == "head" else "santa"
            if rig_name != "santa" or (tr in C["tracks"] and shows(part, atts, None)):
                mine |= vgs[part["tex"]]
        for d in pts.values():
            for k, (b, _) in d.items():
                if k == "*" or (k.split(":")[0] in atts and any(q[1] == k.split(":")[1] for q in atts[k.split(":")[0]])):
                    mine.add(b)
        if rig_name == "santa":
            if "head" in C["tracks"]:                # all his head's bones; of the beards those it shows, or every one where the drawing he comes from still stands up to the cut
                old_face = atts["head"][0][0] > 0
                mine |= {b for b in names if SR.track_of(b) == "head" and (old_face or not b.startswith("k_"))}
            mine = {b for b in mine if SR.track_of(b) in C["tracks"]} | ({"chest"} if "santa" in C["tracks"] else set())
        cn = [b for b in names if b in mine]
        frames = key_clip(arm_ob, R, rig_name, clip, n, loop)
        simulate_springs(arm_ob, R, frames, loop, clip, set(cn))
        err, vals = export_clip(arm_ob, R, frames, dst, clip, cn)
        c = {"frames": frames, "loop": loop, "tracks": list(C["tracks"]), "b": [names.index(b) for b in cn], "att": {k: [q[:2] for q in v] for k, v in atts.items()}, "cut": C["cut"]}
        if C["emit"]:
            c["emit"] = [list(e) for e in C["emit"]]
        for k in ("loop_at", "contact", "release"):
            if C.get(k) is not None:
                c[k] = C[k]
        em = [ember(rig_name, clip, f, n) for f in range(frames)]
        c["ember"] = simplify(em, .03)
        sm = smear_track(R, clip, atts, boxes, cn, vals, bone_of, C["sm"], C["snap"])
        if sm:
            c["sm"] = sm
        need = sorted({part["group"] for part in R["parts"] if part["slot"] and shows(part, atts, None)} - {"core"})
        if need:
            c["groups"] = need
        clips[clip] = c
        print(f"CLIP {clip:13s} frames {frames:3d} bones {len(cn):3d}  int16 error <= {err:.3f} px  smear {', '.join(k + '/' + '+'.join(v) for k, v in sm.items()) or '-'}  ({time.time() - t0:.1f} s)", flush=True)
        if "render" in stages:
            for _, ob, _ in parts:
                ob.hide_viewport = False
            step = max(1, frames // 6)
            shots += render_qa(arm_ob, clip, frames, qa_dir, list(range(0, frames, step))[:6])
            for _, ob, _ in parts:
                ob.hide_viewport = True
    W, H = R["art"]
    P = {}
    for k, d in pts.items():
        P[k] = [[*(kk.split(":") if kk != "*" else ("", "")), names.index(b), round(float(at[0]), 1), round(float(at[1]), 1)] for kk, (b, at) in d.items()]
    meta = {"version": 4, "generator": "tools/slayride/chars/char_rig.py (Blender 4.2)", "fps": FPS, "art": [W, H],
            "cx": W / 2, "ground_y": R["ground"], "top_y": R["top"], "rest_height": R["ground"] - R["top"],
            "bones": names, "parts": recs, "slots": R.get("slots", {}), "skips_b": SR.FIG_SKIPS_BRUTUS if rig_name == "santa" else [],
            "chest": names.index("chest") if "chest" in names else 0, "neck": [540, 440], "headbones": [names.index(b) for b in SR.HEAD_BONES if b in names], "skull": names.index("head") if "head" in names else 0,
            "beards": [i for i, b in enumerate(names) if b.startswith("k_")],
            "live_fx": list(R["live_fx"]), "fx": [], "fx_px": dict(R["live_fx"]), "points": P, "clips_q": [QA, QT], "clips": clips}
    if R.get("contact"):
        meta["contact"] = {"tint": R["contact"]["tint"], "spots": [dict(sp, bone=names.index(sp["bone"])) if sp.get("bone") else sp for sp in spots]}
    if R.get("smoke"):
        meta["smoke"] = R["smoke"]
    if face:
        meta["face"] = face
    json.dump(meta, open(jp, "w"), separators=(",", ":"))
    for _, ob, _ in parts:
        ob.hide_viewport = False
    if "blend" in stages:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(base, "rig_build", rig_name + "_rig.blend"))
    if shots:
        json.dump(shots, open(os.path.join(qa_dir, "shots.json"), "w"))
    print("EXPORT", dst, "bones", len(names), "of", len(R["bones"]), "parts", len(recs), "verts", sum(r["verts"] for r in recs), "geo", len(geo),
          f"clips {sum(os.path.getsize(os.path.join(dst, c + '.bin')) for c in clips) // 1024} KB ({time.time() - t_start:.0f} s)", flush=True)
    if "parts" in stages:
        for r in recs:
            print(f"  part {r['name']:13s} verts {r['verts']:5d} tris {r['tris']:5d}", flush=True)


def ember(rig_name, clip, f, n):
    return SA.ember(clip, f, n) if rig_name == "santa" else .4


main()
