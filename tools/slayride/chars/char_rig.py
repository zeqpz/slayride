"""Slay Ride live character rigs, built and animated in Blender 4.2 (headless), exported in the live-rig format
frontend/charrig.js plays (rig.json + geo.bin + <clip>.bin: every piece a skinned mesh, every bone a 2D affine per
frame at 30 fps, eased on a Catmull-Rom curve at the screen's own rate).

  blender -b --python tools/slayride/chars/char_rig.py -- <santa|snowman> [build] [export] [render]
-> art/slayride/chars/<rig>/rig_build/rig/ (rig.json, geo.bin, <clip>.bin), parts_rig/<tex>.png (the textures the
   packer reads), qa/ (Blender renders only with "render"; tools/slayride/chars/qa_rig.py draws the export itself)

The pieces come from cut_parts.py. "santa" is Santa and Brutus in ONE rig (one canvas, one set of reactions): Brutus
mirrored and scaled in front of Santa's legs, so with the game's flip (the rig stands right of the board) Santa
beckons toward the reels and Brutus snarls at them. In the rig's own space +x is toward the reels.

How it moves (v2, 2026-12-10: owner, "Make the animations for santa way better ... the splicing for santa is bad")
  * the skeleton is a Blender armature in the drawing's plane (art px / 100 -> metres, X right, Z up); every bone's
    roll is set so its local Z faces the camera, so one rotation channel turns a piece in the picture's plane
  * the pieces are grid meshes over their pictures, weighted by FIELDS (cut_parts.py fields.npz) layered over a base
    bone: the body bends at the knees, belly, shoulders, sleeves and coat flaps; the head is rigid but its beard and hat
    tip bend; Brutus's leg, tail and leash bend. A piece laid over the body (the left sleeve over its forearm) takes
    the same weights as the body under it, so the two never part. Rigid where a piece must not shear: the face,
    hands, rings, watch, chain links, Brutus's head.
  * Santa's beckoning arm is a real IK chain: Blender's IK constraint on the forearm (chain 2, locked to the
    picture's plane, the upper arm stiff) reaching for a keyed wrist target; the hand bends at the wrist on its own
  * primary motion is keyed per frame from pose-to-pose tracks (Catmull-Rom through an animator's keys: anticipation,
    overshoot, settle) plus breathing and shakes; SECONDARY motion is SIMULATED: the beard, hat tip, pom-pom, the
    three links of the hanging chain, both coat flaps, the belly, Brutus's tail (two links), leash and bell are damped
    springs driven by their pivot's real acceleration and their parent's turn, read back from Blender's evaluated pose
    (IK included) every frame, one spring at a time down each chain (loops: three cycles, the last kept, so the seam is
    periodic; one-shots start and end on the rest pose). His feet never leave the ground (root at the ground line).
  * live effects hang off bone points (rig.json "points"): the cigar's ember and tip, his lips - the smoke itself is
    the Blender fluid-sim clips (smokefx.js / santa_smoke.py), emitted on the frames listed in each clip's "emit"
  * clips are stored as int16 (rig.json clips_q: the scale of the 2x2 part and of the shift) - half the bytes
"""
import json, math, os, struct, sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CHARS = os.path.join(ROOT, "art", "slayride", "chars")
FPS = 30
CELL = 22                      # mesh grid cell, art px
QA, QT = 1 / 16384, 1 / 8      # int16 clip quantisation: 2x2 part, shift (px)

# ------------------------------------------------------------------ the rigs (art px: x right, y down)

BRUTUS_S, BRUTUS_OX, BRUTUS_OY, BRUTUS_W = .58, 412, 954, 1536


def bt(x, y):                  # Brutus master px -> the Santa rig's canvas (mirrored, scaled, at Santa's feet)
    return (BRUTUS_OX + (BRUTUS_W - x) * BRUTUS_S, BRUTUS_OY + y * BRUTUS_S)


def bt_inv(x, y):
    return (BRUTUS_W - (x - BRUTUS_OX) / BRUTUS_S, (y - BRUTUS_OY) / BRUTUS_S)


def foot(x, y, w, h, a, core, bone=None):
    """A contact shadow under a sole or hoof whose bottom is at (x, y): a soft spot centred 4 px under it, and a denser
    thin core at the contact line (rig.json contact.spots)."""
    spot = dict(at=[x, y + 4], w=w, h=h, a=a)
    line = dict(at=[x, y + 1], w=round(w * core), h=max(8, round(h * .4)), a=round(a * .9, 3))
    if bone:
        spot["bone"] = line["bone"] = bone
    return [spot, line]


Y = lambda a, b: ("y", a, b)   # an inline weight field: 0 above y=a, 1 below y=b (eased)

RIGS = {
    "santa": dict(
        art=(1260, 1536), ground=1525, top=4,
        # name, head, tail, parent
        bones=[
            ("root", (512, 1525), (512, 1420), None),
            ("hips", (512, 960), (512, 830), "root"),
            ("belly", (452, 720), (452, 600), "hips"),
            ("chest", (512, 820), (512, 430), "hips"),
            ("neck", (540, 430), (540, 335), "chest"),
            ("head", (540, 335), (565, 120), "neck"),
            ("beard", (520, 270), (480, 470), "head"),
            ("hat", (610, 40), (730, 132), "head"),
            ("pompom", (748, 140), (768, 240), "hat"),
            ("shoulder_l", (330, 420), (200, 340), "chest"),
            ("arm_l", (200, 340), (104, 600), "shoulder_l"),
            ("fore_l", (104, 600), (82, 872), "arm_l"),
            ("hand_l", (82, 872), (66, 990), "fore_l"),
            ("chain_l1", (64, 995), (52, 1095), "hand_l"),
            ("chain_l2", (52, 1095), (40, 1195), "chain_l1"),
            ("chain_l3", (40, 1195), (30, 1300), "chain_l2"),
            ("shoulder_r", (600, 420), (700, 340), "chest"),
            ("arm_r", (700, 340), (856, 616), "shoulder_r"),
            ("fore_r", (856, 616), (846, 414), "arm_r"),
            ("hand_r", (846, 414), (852, 250), "fore_r"),
            ("hand_ik", (846, 414), (846, 360), "chest"),
            ("coat_l", (236, 700), (170, 1300), "hips"),
            ("coat_r", (690, 600), (880, 1290), "hips"),
            ("b_root", bt(760, 990), bt(760, 900), "root"),
            ("b_body", bt(1000, 700), bt(560, 560), "b_root"),
            ("b_chest", bt(450, 650), bt(450, 520), "b_body"),
            ("b_head", bt(520, 480), bt(300, 330), "b_body"),
            ("b_leg", bt(320, 660), bt(300, 900), "b_body"),
            ("b_hoof", bt(300, 900), bt(280, 990), "b_leg"),
            ("b_tail1", bt(1150, 470), bt(1200, 420), "b_body"),
            ("b_tail2", bt(1200, 420), bt(1250, 370), "b_tail1"),
            ("b_leash", bt(540, 760), bt(546, 900), "b_body"),
            ("b_bell", bt(478, 600), bt(478, 740), "b_body"),
        ],
        ik={"fore_r": dict(target="hand_ik", chain=2, stiff={"arm_r": .72})},
        # tex, src char, src piece, weights: ("stack", base bone, [(bone, field name or inline field), ...]) - each
        # overlay pulls the vertex toward its bone by the field's value there (painted in order, later on top)
        parts=[
            ("body", "santa", "body", ("stack", "chest", [("hips", Y(780, 860)), ("root", Y(1200, 1316)),
                                                          ("coat_l", "coat_l"), ("coat_r", "coat_r"),
                                                          ("belly", "belly"), ("shoulder_l", "shoulder_l"),
                                                          ("shoulder_r", "shoulder_r"), ("arm_l", "arm_l"),
                                                          ("arm_r", "arm_r")])),
            ("chain_l", "santa", "chain_l", ("stack", "chain_l1", [("chain_l2", "chain_l2"), ("chain_l3", "chain_l3")])),
            ("fore_l", "santa", "fore_l", ("stack", "fore_l", [("hand_l", "hand_l")])),
            ("sleeve_l", "santa", "sleeve_l", "body"),
            ("head", "santa", "head", ("stack", "head", [("beard", "beard"), ("hat", "hat"), ("pompom", "pompom")])),
            ("fore_r", "santa", "fore_r", ("stack", "fore_r", [("hand_r", "hand_r")])),
            # his coin-flip hands (cut_hands.py, 2026-12-14): the same forearm and watch, laid exactly over fore_r, shown
            # in its place on the toss's frames (faces, below)
            ("fore_r_hold", "santa", "fore_r_hold", ("stack", "fore_r", [("hand_r", "hand_r")])),
            ("fore_r_flick", "santa", "fore_r_flick", ("stack", "fore_r", [("hand_r", "hand_r")])),
            ("b_body", "brutus", "body", ("stack", "b_body", [("b_root", "b_root"), ("b_chest", "b_chest"),
                                                               ("b_leg", "b_leg"), ("b_hoof", "b_hoof"),
                                                               ("b_head", "b_ruff")])),
            ("b_tail", "brutus", "tail", ("stack", "b_body", [("b_tail1", "b_tail1"), ("b_tail2", "b_tail2")])),
            ("b_leash", "brutus", "leash", ("stack", "b_body", [("b_head", "b_ruff"), ("b_leash", "b_leash"),
                                                                 ("b_root", "b_leash_end"),
                                                                 ("b_bell", "b_bell")])),
            ("b_head", "brutus", "head", ("rigid", "b_head")),
        ],
        # bone: (natural period s, damping ratio, how much it keeps its world angle, lever px, drive gain, soft limit
        # deg); "y" springs move instead of turn (the belly's bounce: period, damping, gain, limit px)
        springs={
            "beard": (.42, .34, .12, 150, .7, 7), "hat": (.6, .26, .28, 120, 1.0, 12), "pompom": (.5, .2, .5, 90, 1.0, 18),
            "chain_l1": (.95, .4, .85, 100, .8, 30), "chain_l2": (.8, .4, .85, 100, .55, 24),
            "chain_l3": (.7, .42, .85, 105, .5, 24),
            "coat_l": (.75, .3, .35, 420, 7.0, 4), "coat_r": (.8, .3, .35, 520, 7.0, 4), "belly": ("y", .34, .24, .9, 8),
            "b_tail1": (.36, .3, .25, 60, 1.0, 16), "b_tail2": (.22, .34, .3, 55, .5, 16), "b_leash": (.8, .25, .5, 140, 2.2, 6),
            "b_bell": (.6, .2, .8, 80, 1.8, 9)},
        points={"tip": ("head", (418, 241)), "end": ("head", (476, 236)), "lips": ("head", (480, 236)),
                "mouth": ("head", (480, 236)), "brow": ("head", (560, 140)),
                # where a coin leaves his raised hand (Santa's Sacks: the toss and the shove): the coin balanced on his
                # thumbnail in the "hold" hand (cut_hands.py prints it)
                "toss": ("hand_r", (883, 311))},
        # drawings swapped frame by frame (charrig.js shows a part with a face only on the frames whose face it is): the
        # raised forearm as drawn, the fist with a coin on its thumb, the thumb just flicked up (santa_face)
        faces=["neutral", "hold", "flick"],
        part_face={"fore_r": "neutral", "fore_r_hold": "hold", "fore_r_flick": "flick"},
        live_fx={"ember": 46},
        clips={"idle": (240, True), "anticipation": (60, True), "win": (60, False), "big_win": (120, False),
               "bonus": (150, False), "lose": (90, False), "toss": (40, False), "shove": (75, False)},
        # where he and Brutus touch the snow: soft cool shadows (charrig.js draws them under every piece, normal blend
        # - the canvas is transparent, so a multiply would turn black): centre, size, alpha, and the bone a lifting
        # hoof's shadow follows (it shrinks and fades as the hoof leaves the snow)
        # His and Brutus's contact with the snow (2026-12-10: with the sleigh gone from the plates they stood on open
        # lilac-white snow and floated): soft spots in the snow's own cool lilac-blue (charrig.js draws them normally,
        # under every piece, tinted by the scene's light), centred a few px under each sole and hoof so their lower
        # half shows, each a soft spot plus a denser, thinner core right at the contact line, and one faint pool under
        # the pair. Brutus's pawing hoof's spots follow his hoof bone, shrinking and fading as it lifts. (The hoof on
        # Santa's boot has none.) Spans measured on the rest frame: boots x 46-309 and 617-870, hooves ~552, 903, 1142.
        contact=dict(tint="#5b5898", spots=[dict(at=[640, 1534], w=1300, h=70, a=.3)]
                     + foot(180, 1522, 340, 34, .62, .8) + foot(745, 1521, 300, 30, .55, .78)
                     + foot(552, 1529, 130, 22, .7, .72) + foot(903, 1532, 130, 22, .7, .72)
                     + foot(round(bt(278, 988)[0], 1), 1527, 134, 22, .7, .72, "b_hoof")),
        # Santa's own Mantaflow puffs (tools/slayride/chars/santa_smoke.py): soft, wispy, small at his lips. Each clip
        # climbs straight up from its emitter, so the player leans it out of his mouth on his facing side (rot, radians:
        # - tips its top toward -x here) and drifts it away from his face (dx, dy: art px over the puff's life, eased
        # out); h: drawn height (art px, his face is ~250 wide); grow: its size at the lips, swelling to full over the
        # first third of its life; a: opacity (a breath, not a lump); delay: ms after the emit. Laugh huffs are short
        # and come out flatter (he is doubled over).
        smoke={"load": ["santa_exhale_a", "santa_exhale_b", "santa_puff"],
               "exhale": [dict(clip="santa_exhale_a", at="mouth", h=290, rot=-.55, dx=-120, dy=-60, a=.88, grow=.3),
                          dict(clip="santa_exhale_b", at="mouth", h=230, rot=-.3, dx=-80, dy=-90, delay=480, a=.8, grow=.35)],
               "laugh": [dict(clip="santa_puff", at="mouth", h=200, rot=-.9, dx=-90, dy=-20, a=.9, grow=.4)],
               # the cigar's own thread (the shared wisps, one picked per puff): they used to climb straight up from the
               # tip, in front of his glasses and hat brim - lean them out and away the same way, each sheet turned so
               # its drift goes off his face (flip: wisp_a and wisp_c drift toward +x as drawn)
               "wisp": {"pick": [dict(clip="wisp_a", at="tip", h=300, rot=-.3, dx=-70, dy=-30, flip=True, a=.9, grow=.5),
                                 dict(clip="wisp_b", at="tip", h=300, rot=-.3, dx=-60, dy=-30, flip=False, a=.9, grow=.5),
                                 dict(clip="wisp_c", at="tip", h=280, rot=-.3, dx=-70, dy=-30, flip=True, a=.9, grow=.5)]},
               "wisp1": {"pick": [dict(clip="wisp_a", at="tip", h=220, rot=-.22, dx=-50, dy=-20, flip=True, a=.8, grow=.5),
                                  dict(clip="wisp_b", at="tip", h=220, rot=-.22, dx=-40, dy=-20, flip=False, a=.8, grow=.5),
                                  dict(clip="wisp_c", at="tip", h=200, rot=-.22, dx=-50, dy=-20, flip=True, a=.8, grow=.5)]}},
    ),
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


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def bump(t, a, b):             # 0 -> 1 -> 0 over [a, b], eased
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return math.sin(math.pi * u) ** 2


def hold(t, a, b, c, d):       # 0 up over [a, b], 1 until c, down to 0 by d
    if t <= a or t >= d:
        return 0.0
    if t < b:
        return ease((t - a) / (b - a))
    if t <= c:
        return 1.0
    return 1 - ease((t - c) / (d - c))


def wave(f, n, cycles, phase=0.0):
    return math.sin(2 * math.pi * (cycles * f / n + phase))


def env1(f, n, edge=8):        # one-shots: everything fades in and out of the rest pose
    return ease(f / edge) * ease((n - 1 - f) / edge)


def track(f, keys, loop=0):
    """An animator's track: values keyed at frames, eased through on a Catmull-Rom (Hermite) curve - velocity carries
    through a key unless its neighbours hold (equal values make a hold), so a pose overshoots and settles the way it is
    keyed. keys: [(frame, value)] sorted; before the first / after the last the end value holds. loop=n wraps."""
    if loop:
        f = f % loop
        ks = [(k[0] - loop, k[1]) for k in keys[-2:]] + list(keys) + [(k[0] + loop, k[1]) for k in keys[:2]]
    else:
        ks = [(keys[0][0] - 1, keys[0][1])] + list(keys) + [(keys[-1][0] + 1, keys[-1][1])]
        if f <= keys[0][0]:
            return keys[0][1]
        if f >= keys[-1][0]:
            return keys[-1][1]
    for i in range(1, len(ks) - 2):
        t0, v0 = ks[i]
        t1, v1 = ks[i + 1]
        if t0 <= f <= t1:
            tp, vp = ks[i - 1]
            tn, vn = ks[i + 2]
            m0 = (v1 - vp) / (t1 - tp) * (t1 - t0) if (loop or i > 1) else 0.0
            m1 = (vn - v0) / (tn - t0) * (t1 - t0) if (loop or i + 2 < len(ks) - 1) else 0.0
            u = (f - t0) / (t1 - t0)
            h00, h10, h01, h11 = 2 * u ** 3 - 3 * u * u + 1, u ** 3 - 2 * u * u + u, -2 * u ** 3 + 3 * u * u, u ** 3 - u * u
            return h00 * v0 + h10 * m0 + h01 * v1 + h11 * m1
    return ks[-2][1]


def shake(f, hz, env, phase=0.0):   # a shake at hz (30 fps frames), scaled by env
    return math.sin(2 * math.pi * (hz * f / FPS + phase)) * env


# Every channel: bone -> (rot deg CCW, dx px right, dy px UP, sx, sy); channels ADD up (scales multiply), so breathing,
# a gesture and a shake can be laid over each other. IK targets use dx/dy only.
# Directions in the rig (before the game's flip): +x toward the reels. Santa faces a little to -x as drawn, so his
# head turned CCW nods his chin down, CW lifts it; his beckoning hand (hand_r) CCW curls toward him, CW points at the
# reels; the hanging forearm (fore_l) CCW swings the fist in toward his belly. Brutus faces +x: b_head CCW lifts his
# nose, b_leg CCW swings the hoof forward.
def santa_face(clip, f):
    """Which of the rig's faces (RIGS faces) a frame shows: the toss shows the coin on his thumb up to the flick on frame
    11, then the flicked hand until he lets the hand down (frame 24); every other frame his own drawing."""
    if clip == "toss":
        return "hold" if f < 11 else "flick" if f < 24 else "neutral"
    return "neutral"


def santa_pose(clip, f, n):
    P = {}

    def R(b, r=0.0, x=0.0, y=0.0, sx=1.0, sy=1.0):
        q = P.get(b, (0.0, 0.0, 0.0, 1.0, 1.0))
        P[b] = (q[0] + r, q[1] + x, q[2] + y, q[3] * sx, q[4] * sy)

    def breathe(br, k=1.0):        # one breath value -1..1: chest and belly fill, shoulders and head rise
        R("chest", 0, 0, 1.6 * br * k, 1 + .004 * br * k, 1 + .011 * br * k)
        R("belly", 0, 0, .6 * br * k, 1 + .016 * br * k, 1 + .010 * br * k)
        R("shoulder_l", 0, 0, 2.6 * br * k)
        R("shoulder_r", 0, 0, 2.6 * br * k)
        R("head", -.5 * br * k, 0, 1.2 * br * k)

    def brutus_breathe(bb, k=1.0):
        R("b_chest", 0, 0, 1.6 * bb * k, 1 + .012 * bb * k, 1 + .022 * bb * k)
        R("b_body", 0, 0, .9 * bb * k)

    if clip == "idle":
        L = n
        breathe(wave(f, n, 3))
        ws = wave(f, n, 1, .1)                                   # a slow weight shift, the chest answering it
        R("hips", .5 * ws, 3 * ws)
        R("chest", -.9 * ws)
        R("head", 1.0 * ws + .8 * wave(f, n, 2, .3))
        # the cigar: a dip, a long pull (ember up, chest and shoulders rise, chin up), a hold, then the breath out to
        # his side - head tipped, chest settling below rest - and back
        pull = track(f, [(0, 0), (86, 0), (94, -.25), (118, 1), (130, 1.04), (150, -.35), (176, .05), (190, 0), (239, 0)])
        R("chest", 0, 0, 3.2 * pull, 1, 1 + .02 * pull)
        R("belly", 0, 0, 1.0 * pull, 1 + .012 * pull, 1 + .008 * pull)
        R("shoulder_l", 0, 0, 5.5 * pull)
        R("shoulder_r", 0, 0, 5.5 * pull)
        R("head", -4.0 * max(0.0, pull) + 1.6 * max(0.0, -pull), 0, 2.2 * pull)
        blow = track(f, [(0, 0), (128, 0), (138, 1), (160, 1.05), (184, 0), (239, 0)])
        R("head", 3.0 * blow, -5 * blow, -1 * blow)
        R("chest", .8 * blow)
        # "come here": the hand opens a touch, curls in twice (the wrist leads, the forearm follows), and again later
        R("hand_r", track(f, [(0, 0), (16, 0), (22, -5), (31, 19), (37, 3), (45, 20), (54, -2), (62, 0),
                               (184, 0), (190, -4), (200, 17), (208, 1), (216, 15), (226, -2), (236, 0), (239, 0)]))
        bik = track(f, [(0, 0), (18, 0), (32, 1), (38, .25), (46, 1), (58, 0), (186, 0), (201, 1), (209, .3),
                        (217, .9), (230, 0), (239, 0)])
        R("hand_ik", 0, -17 * bik, -7 * bik)
        R("hand_r", 1.2 * wave(f, n, 2, .6))
        # a glance down at the reels between pulls (chin down, head forward), then back
        look = track(f, [(0, 0), (60, 0), (70, 1), (82, 1), (90, 0), (239, 0)])
        R("head", 2.2 * look, 4 * look)
        R("chest", -.8 * look)
        # the hanging arm sways with his weight; the chain follows on its own
        R("arm_l", .5 * wave(f, n, 1, .25))
        R("fore_l", 1.6 * wave(f, n, 1, .32) + .6 * wave(f, n, 3, .1))
        R("hand_l", 2.0 * wave(f, n, 2, .45))
        R("coat_r", .5 * wave(f, n, 1, .35))
        R("coat_l", -.4 * wave(f, n, 1, .3))
        # Brutus: breathing, a look round, a snarl at the reels, a paw scrape, a tail flick
        brutus_breathe(wave(f, n, 5))
        R("b_head", 1.4 * wave(f, n, 2, .15) + .6 * wave(f, n, 3, .4))
        sn = track(f, [(0, 0), (138, 0), (142, -.3), (147, 1), (158, 1.05), (167, .2), (176, 0), (239, 0)])
        R("b_head", 6 * sn, 11 * sn, 3 * sn, 1 + .02 * sn, 1 - .015 * sn)
        R("b_body", -.8 * sn, 3 * sn)
        R("b_chest", 0, 2 * sn, 2 * sn)
        jerk = shake(f, 3.2, bump(f, 52, 70))
        R("b_head", 4 * jerk)
        sc = track(f, [(0, 0), (190, 0), (196, 7), (204, -13), (210, 5), (218, -13), (226, 3), (234, 0), (239, 0)])
        lift = bump(f, 190, 199) + bump(f, 206, 214) + bump(f, 222, 232)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
        R("b_head", -2.5 * hold(f, 188, 194, 228, 236))
        R("b_tail1", 20 * shake(f, 3.6, hold(f, 26, 30, 52, 60)) + 3 * wave(f, n, 2))
        R("b_tail2", 10 * shake(f, 3.6, hold(f, 26, 30, 52, 60), .2))
    elif clip == "anticipation":
        # he leans in on the reels and stays there: chest over, head forward and down, shoulders up, the beckoning
        # hand drawn in and rolling its fingers, the hanging hand worrying the chain; Brutus crouched and growling
        lean = 1.0
        R("hips", -.6, 2, -3)
        R("chest", -3.6 * lean, 2, -1)
        R("head", 4.0 + .7 * wave(f, n, 1, .2), 10, -4)
        R("shoulder_l", 0, 0, 4.5)
        R("shoulder_r", 0, 2, 5.5)
        breathe(wave(f, n, 2), .8)
        R("hand_ik", 0, -10 + 2 * wave(f, n, 1, .1), -12 + 2 * wave(f, n, 1, .35))
        R("hand_r", 8 + 3 * wave(f, n, 4))
        R("fore_l", 4 + .8 * wave(f, n, 2, .2))
        R("hand_l", 4 * wave(f, n, 3, .1))
        R("coat_r", -.6)
        R("b_body", -1.4, 4, -6)
        brutus_breathe(wave(f, n, 4), 1.2)                       # panting
        R("b_head", -5 + .9 * wave(f, n, 9), 8, -5)               # head low, nose at the reels, a growl's tremble
        R("b_tail1", -9 + 3 * wave(f, n, 3))
        R("b_tail2", -6 + 2 * wave(f, n, 3, .2))
    elif clip == "win":
        # a dip, the chin snaps up, a thumb jabbed at the reels with an overshoot, two little nods - "that's right" -
        # and he settles; Brutus barks and wags
        R("hips", 0, 0, track(f, [(0, 0), (5, -5), (10, 1.5), (16, 0), (60, 0)]))
        R("head", track(f, [(0, 0), (5, 3), (11, -9), (16, -7.5), (26, -8), (30, -4), (34, -8), (38, -4.5), (44, -7),
                            (52, -.5), (57, .4), (60, 0)]))
        R("chest", track(f, [(0, 0), (5, -.8), (11, 1.8), (20, 1.2), (44, 1), (56, -.2), (60, 0)]))
        sh = track(f, [(0, 0), (5, -3), (11, 5), (18, 3), (44, 2.5), (54, -.5), (60, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 0, sh)
        jx = track(f, [(0, 0), (8, -6), (15, 52), (19, 58), (24, 44), (28, 47), (31, 52), (34, 44), (37, 50), (42, 44),
                       (52, -3), (57, 1), (60, 0)])
        jy = track(f, [(0, 0), (8, -6), (15, 24), (19, 27), (24, 20), (42, 20), (52, -2), (57, .5), (60, 0)])
        R("hand_ik", 0, jx, jy)
        R("hand_r", track(f, [(0, 0), (8, 6), (15, -17), (19, -21), (24, -13), (31, -16), (37, -14), (42, -13),
                              (52, 3), (57, -.5), (60, 0)]))
        R("fore_l", track(f, [(0, 0), (6, 2), (12, -5), (20, -2), (44, -1.5), (54, .5), (60, 0)]))
        R("coat_r", track(f, [(0, 0), (6, .8), (12, -1.2), (24, 0), (60, 0)]))
        bark = track(f, [(0, 0), (6, 0), (9, -.4), (13, 1), (18, .7), (24, 1), (30, 0), (60, 0)])
        R("b_head", 8 * bark, 10 * bark, 4 * bark)
        R("b_body", 0, 2 * bark)
        brutus_breathe(math.sin(2 * math.pi * f / 20) * env1(f, n), .8)
        w = hold(f, 6, 10, 44, 56)
        R("b_tail1", 24 * shake(f, 4, w))
        R("b_tail2", 14 * shake(f, 4, w, .22))
    elif clip == "big_win":
        # the belly laugh: a breath in, the head thrown back, then "ho-ho-ho" - shoulders shaking, belly bouncing,
        # a dip at every burst - one hand clutching his gut and patting it, the other waving it off; it winds down
        e = env1(f, n, 10)
        laugh = hold(f, 14, 22, 88, 104)
        burst = bump(f, 18, 34) + .9 * bump(f, 42, 58) + .8 * bump(f, 66, 84)
        ho = math.sin(2 * math.pi * 5.2 * f / FPS)               # the laugh's pulse, ~5 a second
        R("chest", track(f, [(0, 0), (9, -.6), (17, 3.2), (30, 2.4), (52, 2.8), (76, 2.2), (96, .5), (110, -.3), (120, 0)])
          + 1.0 * ho * laugh, 0, 0, 1, 1 + .02 * hold(f, 0, 10, 14, 24))
        R("head", track(f, [(0, 0), (9, 2.5), (17, -13), (24, -10.5), (32, -12), (46, -9.5), (54, -12.5), (70, -9),
                            (78, -11.5), (94, -4), (104, 1.5), (111, -.5), (120, 0)]) + 1.8 * ho * laugh, 0,
          2.5 * ho * laugh)
        sh = 6.0 * (ho * .5 + .5) * laugh * (1 + .6 * burst) + track(f, [(0, 0), (9, 6), (17, 9), (40, 6), (90, 5),
                                                                        (104, 0), (120, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 0, sh + 1.5 * ho * laugh)
        R("belly", 0, 0, 5 * math.sin(2 * math.pi * 5.2 * f / FPS - .9) * laugh, 1 + .02 * laugh * (.5 + .5 * ho),
          1 - .012 * laugh * ho)
        R("hips", 0, 0, -7 * burst - 2 * laugh)
        R("fore_l", track(f, [(0, 0), (8, -3), (20, 25), (26, 22), (100, 22), (110, -2), (116, .5), (120, 0)])
          + 3.5 * math.sin(2 * math.pi * 2.6 * f / FPS) * hold(f, 30, 36, 92, 100))
        R("hand_l", track(f, [(0, 0), (12, 0), (22, 14), (100, 12), (112, 0), (120, 0)]))
        R("arm_l", track(f, [(0, 0), (20, 3), (100, 3), (112, 0), (120, 0)]))
        ix = track(f, [(0, 0), (9, -10), (18, 26), (26, 18), (90, 14), (104, -2), (112, 0), (120, 0)])
        iy = track(f, [(0, 0), (9, -8), (18, 46), (26, 36), (90, 30), (104, -3), (112, 0), (120, 0)])
        R("hand_ik", 0, ix + 4 * ho * laugh, iy + 5 * ho * laugh)
        R("hand_r", track(f, [(0, 0), (9, 8), (18, -12), (28, -6), (90, -6), (104, 2), (120, 0)])
          + 9 * math.sin(2 * math.pi * 1.9 * f / FPS) * hold(f, 30, 38, 80, 92))
        R("coat_r", 1.2 * ho * laugh)
        R("coat_l", -1.0 * ho * laugh)
        # Brutus loses it too: barks on the bursts, bouncing, tail going, a scrape
        bk = bump(f, 20, 30) + bump(f, 46, 56) + bump(f, 70, 80)
        R("b_head", 9 * bk + 2 * shake(f, 5, laugh), 6 * bk, 3 * bk)
        R("b_body", 0, 0, 3 * abs(math.sin(2 * math.pi * 2.6 * f / FPS)) * laugh)
        brutus_breathe(math.sin(2 * math.pi * f / 15) * e, 1.0)
        w = hold(f, 12, 18, 100, 112)
        R("b_tail1", 26 * shake(f, 4.4, w))
        R("b_tail2", 16 * shake(f, 4.4, w, .25))
        sc = track(f, [(0, 0), (52, 0), (57, 7), (64, -12), (70, 4), (77, -12), (84, 2), (90, 0), (120, 0)])
        lift = bump(f, 52, 60) + bump(f, 66, 73)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
    elif clip == "bonus":
        # the wildest: a deep crouch, then he EXPLODES - head back roaring, the fist punched high toward the reels,
        # the chain arm flung out - three fist pumps with the chain whirling, and down to a satisfied breath out
        R("hips", 0, 0, track(f, [(0, 0), (12, -15), (16, -16), (22, 5), (28, 0), (34, -7), (40, 0), (58, -7), (64, 0),
                                  (82, -7), (88, 0), (110, -2), (124, 1), (134, 0), (150, 0)]))
        R("chest", track(f, [(0, 0), (12, -4.5), (16, -5), (22, 5.5), (30, 4), (108, 3.5), (122, -.8), (132, .3), (150, 0)])
          + 1.6 * math.sin(2 * math.pi * (f - 22) / 24) * hold(f, 24, 30, 100, 108))
        R("head", track(f, [(0, 0), (12, 5), (16, 6), (22, -15), (28, -12), (34, -15.5), (46, -11), (58, -15.5),
                            (70, -11), (82, -15.5), (96, -11), (110, -6), (122, 2), (132, -.6), (142, 0), (150, 0)]))
        sh = track(f, [(0, 0), (12, -5), (16, -5), (22, 12), (28, 9), (34, 12), (46, 8), (58, 12), (70, 8), (82, 12),
                       (96, 8), (110, 2), (124, -1), (134, 0), (150, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 3 * hold(f, 18, 24, 100, 112), sh + 3)
        px = track(f, [(0, 0), (12, -14), (16, -16), (22, 46), (26, 52), (30, 44), (110, 40), (122, -4), (130, 1), (150, 0)])
        py = track(f, [(0, 0), (12, -34), (16, -36), (22, 60), (26, 70), (30, 58), (34, 74), (44, 36), (58, 74),
                       (68, 36), (82, 74), (94, 40), (110, 34), (122, -4), (130, 1), (150, 0)])
        R("hand_ik", 0, px, py)
        R("hand_r", track(f, [(0, 0), (12, 12), (16, 13), (22, -16), (28, -10), (34, -18), (46, -8), (58, -18), (68, -8),
                              (82, -18), (94, -8), (110, -6), (122, 3), (132, 0), (150, 0)]))
        R("arm_l", track(f, [(0, 0), (12, 2), (22, -4), (30, -3), (108, -3), (122, 0), (150, 0)]))
        # (the chain arm's shake on the pumps runs at the pumps' own 1.25 Hz, half a beat behind - at 1.55 Hz it sat on
        # the chain's own swing and whirled it up past level, a gold chain floating like a rope in water)
        R("fore_l", track(f, [(0, 0), (12, 9), (16, 10), (22, -19), (28, -14), (108, -14), (122, 2), (130, -.5), (150, 0)])
          + 5 * math.sin(2 * math.pi * 1.25 * (f - 30) / FPS) * hold(f, 26, 34, 96, 108))
        R("hand_l", track(f, [(0, 0), (12, 6), (22, -8), (108, -6), (122, 0), (150, 0)])
          + 3 * math.sin(2 * math.pi * 1.25 * (f - 33) / FPS) * hold(f, 26, 34, 96, 108))
        R("belly", 0, 0, 0, 1 + .012 * hold(f, 22, 28, 100, 110), 1)
        R("coat_r", track(f, [(0, 0), (12, 1.5), (22, -2.5), (40, -1), (110, -1), (124, 0), (150, 0)]))
        R("coat_l", track(f, [(0, 0), (12, -1.5), (22, 2.5), (40, 1), (110, 1), (124, 0), (150, 0)]))
        # Brutus rears up at the explosion and barks on every pump, tail going wild, a paw scrape
        rear = track(f, [(0, 0), (14, -.3), (22, 1), (30, .8), (100, .7), (116, 0), (150, 0)])
        R("b_body", 2.5 * rear, 0, 6 * rear)
        R("b_chest", 0, 2 * rear, 6 * rear)
        pump = bump(f, 28, 40) + bump(f, 52, 64) + bump(f, 76, 88)
        R("b_head", 10 * rear + 7 * pump, 8 * pump, 3 * pump)
        brutus_breathe(math.sin(2 * math.pi * f / 14) * env1(f, n, 10), 1.1)
        w = hold(f, 18, 24, 120, 136)
        R("b_tail1", 28 * shake(f, 4.8, w))
        R("b_tail2", 18 * shake(f, 4.8, w, .25))
        sc = track(f, [(0, 0), (96, 0), (101, 7), (108, -13), (114, 5), (121, -12), (128, 2), (134, 0), (150, 0)])
        lift = bump(f, 96, 104) + bump(f, 110, 117)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
    elif clip == "lose":
        # a scowl (chin down, head pulled back), a big shrug with the hand flipped open, it drops, a flick of the wrist
        # at the reels - brushing them off - a breath of smoke out the side, a slow shake of the head; Brutus snarls
        R("head", track(f, [(0, 0), (6, 5.5), (12, 4.5), (18, -2), (24, -4), (34, -3), (42, 3), (48, 4), (56, 3), (90, 0)])
          + 3.2 * math.sin(2 * math.pi * 2.1 * (f - 56) / FPS) * hold(f, 56, 60, 72, 82), track(f, [(0, 0), (8, -6), (40, -4), (60, 0), (90, 0)]))
        R("chest", track(f, [(0, 0), (8, 1.4), (22, .4), (40, 1), (60, .3), (90, 0)]), 0, track(f, [(0, 0), (8, -3), (20, 2), (36, -2), (60, 0), (90, 0)]))
        sh = track(f, [(0, 0), (8, -4), (14, 4), (21, 14), (26, 12), (32, 12.5), (38, -3), (43, 1), (48, 0), (90, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 0, sh)
        R("hips", 0, 0, track(f, [(0, 0), (8, -3), (22, 1), (38, -2), (48, 0), (90, 0)]))
        R("hand_ik", 0, track(f, [(0, 0), (12, -4), (22, 18), (32, 16), (40, 4), (45, 0), (48, 14), (52, 6), (62, 0), (90, 0)]),
          track(f, [(0, 0), (12, -6), (22, 10), (32, 9), (40, -2), (48, 4), (62, 0), (90, 0)]))
        R("hand_r", track(f, [(0, 0), (12, 4), (22, -18), (32, -16), (40, 2), (45, 12), (48, -24), (51, -14), (58, 1),
                              (66, -.5), (90, 0)]))
        R("fore_l", track(f, [(0, 0), (12, 2), (22, -7), (32, -6), (40, 1), (48, 0), (90, 0)]))
        R("hand_l", track(f, [(0, 0), (22, -6), (36, 0), (90, 0)]))
        R("coat_r", track(f, [(0, 0), (22, .8), (38, -.8), (50, 0), (90, 0)]))
        brutus_breathe(math.sin(2 * math.pi * f / 22) * env1(f, n), .9)
        sn = track(f, [(0, 0), (14, 0), (18, -.4), (23, 1), (32, 1.05), (40, .2), (48, 0), (90, 0)])
        R("b_head", 5 * sn - 3 * hold(f, 44, 52, 80, 90), 12 * sn, 2 * sn)
        R("b_body", -.8 * sn, 3 * sn)
        R("b_tail1", -10 * hold(f, 6, 14, 76, 88))
        R("b_tail2", -7 * hold(f, 6, 14, 76, 88))
        sc = track(f, [(0, 0), (48, 0), (53, 7), (60, -13), (66, 5), (73, -13), (80, 2), (86, 0), (90, 0)])
        lift = bump(f, 48, 56) + bump(f, 62, 69)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
    elif clip == "toss":
        # Santa's Sacks (owner, 2026-12-14: "he tosses the coin straight up ... his hand holding the coin then flicking it
        # with his fingers"): the sacks ride in the sleigh on top of the board, so the coin goes UP. He shows the coin on
        # his thumbnail (the "hold" hand), dips, drives the fist straight up and flicks it off his thumb on frame 11
        # (TOSS_AT in the game; the "flick" hand from there), the arm carried on up a touch as his chin lifts to follow
        # the coin; he holds the look a beat, then lets the hand down into his own pose. Brutus's nose follows it too.
        R("hips", 0, 0, track(f, [(0, 0), (6, -5), (11, 2), (16, 1), (24, 0), (40, 0)]))
        R("chest", track(f, [(0, 0), (6, 1.4), (11, -2), (16, -2.4), (26, -1), (34, 0), (40, 0)]),
          0, track(f, [(0, 0), (6, -3), (11, 3), (16, 2), (28, .5), (40, 0)]))
        R("head", track(f, [(0, 0), (6, 2), (11, -5), (15, -9), (24, -8), (31, -3), (37, .4), (40, 0)]))
        sh = track(f, [(0, 0), (6, -4), (11, 8), (14, 9), (22, 6), (30, 1.5), (40, 0)])
        R("shoulder_r", 0, 0, sh)
        R("shoulder_l", 0, 0, .35 * sh)
        R("hand_ik", 0, track(f, [(0, 0), (6, -8), (11, 6), (14, 8), (22, 6), (30, 2), (40, 0)]),
          track(f, [(0, 0), (6, -32), (10, 70), (11, 96), (13, 108), (16, 100), (22, 86), (30, 26), (36, 2), (40, 0)]))
        # the wrist cocks back as he dips (the fist tips toward him) and snaps straight with the flick
        R("hand_r", track(f, [(0, 0), (6, 14), (10, -4), (12, -9), (16, -5), (24, -3), (32, 0), (40, 0)]))
        R("fore_l", track(f, [(0, 0), (6, -3), (12, 4), (22, 1), (40, 0)]))
        R("coat_r", track(f, [(0, 0), (6, 1), (12, -1.4), (24, 0), (40, 0)]))
        look = track(f, [(0, 0), (9, 0), (15, 1), (26, .9), (34, 0), (40, 0)])
        R("b_head", 9 * look, 3 * look, 4 * look)
        brutus_breathe(math.sin(2 * math.pi * f / 20) * env1(f, n), .8)
        w = hold(f, 10, 14, 28, 36)
        R("b_tail1", 14 * shake(f, 4, w))
        R("b_tail2", 8 * shake(f, 4, w, .22))
    elif clip == "shove":
        # Santa's Sacks: the last armful before a sack bursts. A crouch back, then both arms HEAVED at the sacks - the
        # raised hand driven out flat, the chain arm swung across his belly - and two more shoves on top of it, a dip
        # before each (armfuls leave on frames 15, 31 and 46: SHOVE_AT in the game), then he straightens up; Brutus
        # barks at every one
        push = track(f, [(0, 0), (9, -.45), (15, 1), (20, .78), (26, .68), (31, 1.02), (36, .76), (41, .68), (46, 1),
                         (52, .72), (62, -.06), (69, .02), (75, 0)])
        R("hips", 0, 0, track(f, [(0, 0), (9, -13), (15, 3), (20, -2), (26, -7), (31, 2), (36, -2), (41, -7), (46, 2),
                                  (52, -2), (62, 1), (69, 0), (75, 0)]))
        R("chest", -5.2 * push)
        R("head", track(f, [(0, 0), (9, 5), (15, -9), (20, -7), (26, -5), (31, -9), (36, -6.5), (41, -5), (46, -9),
                            (52, -6), (62, 1), (69, -.3), (75, 0)]))
        R("shoulder_r", 0, 4 * max(push, 0), 8 * push)
        R("shoulder_l", 0, 3 * max(push, 0), 6 * push)
        R("hand_ik", 0, 96 * push, 26 * push)
        R("hand_r", -30 * push)
        R("fore_l", 28 * push)
        R("arm_l", 6 * push)
        R("hand_l", 10 * push)
        R("belly", 0, 0, 0, 1 + .014 * max(push, 0), 1)
        R("coat_r", -2.2 * push)
        R("coat_l", 2.2 * push)
        bk = bump(f, 13, 22) + bump(f, 29, 38) + bump(f, 44, 53)
        R("b_head", 9 * bk, 7 * bk, 3 * bk)
        R("b_body", 0, 2 * bk)
        brutus_breathe(math.sin(2 * math.pi * f / 16) * env1(f, n, 10), 1.0)
        w = hold(f, 10, 16, 58, 68)
        R("b_tail1", 24 * shake(f, 4.4, w))
        R("b_tail2", 14 * shake(f, 4.4, w, .25))
    return P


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


POSES = {"santa": santa_pose, "snowman": snowman_pose}
EMITS = {"santa": {"idle": [[14, "wisp"], [70, "wisp"], [136, "exhale"], [204, "wisp"]], "anticipation": [[20, "wisp"]],
                   "win": [[30, "wisp"]], "big_win": [[20, "laugh"], [46, "laugh"], [96, "wisp"]],
                   "bonus": [[24, "laugh"], [114, "exhale"]], "lose": [[50, "exhale"]], "toss": [], "shove": []},
         "snowman": {}}


def ember(clip, f, n):         # the cigar's glow: brighter as he draws on it, a flare on a laugh or a roar
    if clip == "idle":
        return round(.36 + .05 * math.sin(2 * math.pi * f / 60) + .64 * hold(f, 96, 116, 130, 150), 3)
    if clip == "big_win":
        return round(.45 + .35 * (bump(f, 10, 22) + bump(f, 38, 48)) + .05 * math.sin(2 * math.pi * f / 24), 3)
    if clip == "bonus":
        return round(.45 + .45 * hold(f, 4, 14, 18, 30) + .05 * math.sin(2 * math.pi * f / 24), 3)
    if clip == "anticipation":
        return round(.5 + .12 * math.sin(2 * math.pi * f / n), 3)
    return round(.42 + .06 * math.sin(2 * math.pi * f / 40), 3)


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


def piece_texture(rig_name, tex, src_char, piece, mirror):
    """The picture a piece is drawn from (the packer reads parts_rig/<tex>.png): Brutus's are mirrored."""
    from_dir = os.path.join(CHARS, src_char, "parts")
    meta = json.load(open(os.path.join(from_dir, "parts.json")))
    box = meta["parts"][piece]["box"]
    img = bpy.data.images.load(os.path.join(from_dir, piece + ".png"))
    dst_dir = os.path.join(CHARS, rig_name, "parts_rig")
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, tex + ".png")
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)                  # rows bottom-up, as Blender stores them
    if mirror:
        px = np.ascontiguousarray(px[:, ::-1])
        img.pixels.foreach_set(px.ravel())
    img.filepath_raw = dst
    img.file_format = "PNG"
    img.save()
    return img, box, px, w, h


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


BONE = {}
FIELDS = {}


def fields(char):
    if char not in FIELDS:
        p = os.path.join(CHARS, char, "parts", "fields.npz")
        meta = json.load(open(os.path.join(CHARS, char, "parts", "parts.json")))
        FIELDS[char] = ({k: v.astype(np.float32) / 255 for k, v in np.load(p).items()} if os.path.exists(p) else {},
                        meta.get("fields", {}).get("scale", 4))
    return FIELDS[char]


def field_at(char, spec, x, y):
    """A weight field's value at rig px (x, y): a named field of the source drawing (sampled bilinear, Brutus's
    through his mirror and scale) or an inline ("y", a, b) ramp in rig px."""
    if isinstance(spec, tuple):
        u = max(0.0, min(1.0, (y - spec[1]) / (spec[2] - spec[1])))
        return u * u * (3 - 2 * u)
    if char == "brutus":
        x, y = bt_inv(x, y)
    F, s = fields(char)
    a = F[spec]
    fx, fy = x / s - .5, y / s - .5
    h, w = a.shape
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    tx, ty = fx - x0, fy - y0
    g = lambda i, j: a[min(h - 1, max(0, j)), min(w - 1, max(0, i))]
    return float((g(x0, y0) * (1 - tx) + g(x0 + 1, y0) * tx) * (1 - ty) + (g(x0, y0 + 1) * (1 - tx) + g(x0 + 1, y0 + 1) * tx) * ty)


def stack_weights(char, spec, x, y):
    _, base, overlays = spec
    w = {base: 1.0}
    for bone, fs in overlays:
        f = field_at(char, fs, x, y)
        if f <= 0:
            continue
        w = {b: v * (1 - f) for b, v in w.items()}
        w[bone] = w.get(bone, 0.0) + f
    return w


def build_part(R, rig_name, arm_ob, idx, tex, src_char, piece, weights):
    brutus = src_char == "brutus"
    img, box, px, w, h = piece_texture(rig_name, tex, src_char, piece, brutus)
    bx, by, bw, bh = box
    if brutus:                                  # box in the rig's canvas: mirrored about Brutus's width, scaled, placed
        x0, y0 = bt(bx + bw, by)
        cbox = [x0, y0, bw * BRUTUS_S, bh * BRUTUS_S]
    else:
        cbox = [float(bx), float(by), float(bw), float(bh)]
    nx, ny = max(1, math.ceil(cbox[2] / CELL)), max(1, math.ceil(cbox[3] / CELL))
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
    # weights
    if weights == "body":                       # a piece laid over the body bends exactly as the body under it
        weights = next(p[3] for p in R["parts"] if p[0] == "body")
    kind, spec = weights[0], weights[1]
    groups = {}

    def g(name):
        if name not in groups:
            groups[name] = ob.vertex_groups.new(name=name)
        return groups[name]
    for v in me.vertices:
        x = v.co.x * 100 + R["art"][0] / 2
        y = R["art"][1] / 2 - v.co.z * 100
        if kind == "stack":
            for b, wv in stack_weights(src_char, weights, x, y).items():
                if wv > .004:
                    g(b).add([v.index], wv, "REPLACE")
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


def key_clip(arm_ob, R, rig_name, clip, n, loop):
    """Primary motion from the tracks, keyed every frame (frames 1..n)."""
    pose = POSES[rig_name]
    arm_ob.animation_data_clear()
    for pb in arm_ob.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    frames = n if loop else n + 1
    KEYED.clear()
    for f in range(frames):
        P = pose(clip, f % n if loop else f, n)
        KEYED[f] = P
        for pb in arm_ob.pose.bones:
            r, dx, dy, sx, sy = P.get(pb.name, (0.0, 0.0, 0.0, 1.0, 1.0))
            pb.rotation_euler = (0, 0, math.radians(r))
            # a translation in screen px (right, up) into the bone's rest frame
            rest = pb.bone.matrix_local.to_3x3()
            pb.location = rest.inverted() @ Vector((dx / 100, 0, dy / 100))
            pb.scale = (sx, sy, 1)
            for path in ("rotation_euler", "location", "scale"):
                pb.keyframe_insert(path, frame=f + 1)
    return frames


def bone_state(arm_ob, name):
    pb = arm_ob.pose.bones[name]
    m = arm_ob.matrix_world @ pb.matrix
    head = m.translation
    d = (m.to_3x3() @ Vector((0, 1, 0)))
    return Vector((head.x, head.z)) * 100, math.atan2(d.z, d.x)


def simulate_springs(arm_ob, R, frames, loop):
    """Secondary motion: each spring bone a damped oscillator on top of its keyed pose - a pendulum (turns) driven by
    its pivot's acceleration and its parent's turn, or a bounce ("y": moves up and down) driven by its pivot's vertical
    acceleration - read back from the evaluated pose (IK and every spring above it in the chain included), one bone at
    a time down the hierarchy, and written back as keys. 4 substeps a frame."""
    if not R["springs"]:
        return
    sc = bpy.context.scene
    order = [b[0] for b in R["bones"] if b[0] in R["springs"]]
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
                ang = rest_dir + dang(D[i][1], D[0][1]) + a
                t = Vector((-math.sin(ang), math.cos(ang)))         # where the tip moves for +angle (CCW)
                target = -keep * dang(D[i][1], D[0][1])
                drive = (-(acc.x * t.x + acc.y * t.y) / L - pacc * .6) * gain
                for _ in range(SUB):
                    # a soft wall past the limit (a chain link, a tail tip, a coat flap only bends so far)
                    wall = -4 * k * (abs(a) - lim) * math.copysign(1, a) if abs(a) > lim else 0.0
                    av += (-k * (a - target) - c * av + drive + wall) / SUB
                    a += av / SUB
                out[i] = lim * math.tanh(a / lim)
        for i in range(n):
            if ymode:
                r, dx, dy, sx, sy = KEYED[i].get(b, (0.0, 0.0, 0.0, 1.0, 1.0))
                rest = pb.bone.matrix_local.to_3x3()
                pb.location = rest.inverted() @ Vector((dx / 100, 0, (dy + out[i]) / 100))
                pb.keyframe_insert("location", frame=i + 1)
            else:
                r = KEYED[i].get(b, (0.0,))[0]
                pb.rotation_euler = (0, 0, math.radians(r) + out[i])
                pb.keyframe_insert("rotation_euler", frame=i + 1)
        print(f"  spring {b:9s} peak {max(abs(v) for v in out) * (1 if ymode else 57.3):6.2f}{' px' if ymode else ' deg'}",
              flush=True)


# ------------------------------------------------------------------ export / render


def export_clip(arm_ob, R, frames, dst, clip, names):
    sc = bpy.context.scene
    vals = []
    for f in range(frames):
        sc.frame_set(f + 1)
        dg = bpy.context.evaluated_depsgraph_get()
        ae = arm_ob.evaluated_get(dg)
        for bn in names:
            pb = ae.pose.bones[bn]
            m = ae.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()
            vals.append(to_art(R, m))
    a = np.array(vals, np.float64).reshape(-1, 6)
    q = np.empty_like(a)
    q[:, :4] = np.round(a[:, :4] / QA)
    q[:, 4:] = np.round(a[:, 4:] / QT)
    assert np.abs(q).max() < 32767, ("clip value out of int16 range", clip, np.abs(a).max(0))
    q.astype("<i2").tofile(os.path.join(dst, clip + ".bin"))
    err = np.abs(q[:, :4] * QA - a[:, :4]).max() * 1500 + np.abs(q[:, 4:] * QT - a[:, 4:]).max()
    return err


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
    rec["o_pos"] = len(geo); geo.extend(struct.pack(f"<{len(vs)}f", *vs))
    rec["o_uv"] = len(geo); geo.extend(struct.pack(f"<{2 * len(uvs)}f", *[c for uv in uvs for c in (uv[0], 1 - uv[1])]))
    rec["o_idx"] = len(geo); geo.extend(struct.pack(f"<{len(tris)}H", *tris))
    while len(geo) % 4:
        geo.append(0)
    rec["o_bi"] = len(geo); geo.extend(bytes(bi))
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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    rig_name = argv[0] if argv else "santa"
    stages = set(argv[1:]) or {"build", "export"}
    only = next((a.split("=")[1].split(",") for a in argv if a.startswith("clips=")), None)
    R = RIGS[rig_name]
    BONE.update({b[0]: (b[1], b[2]) for b in R["bones"]})
    base = os.path.join(CHARS, rig_name)
    dst = os.path.join(base, "rig_build", "rig")
    qa_dir = os.path.join(base, "qa")
    os.makedirs(dst, exist_ok=True); os.makedirs(qa_dir, exist_ok=True)
    reset()
    arm_ob = build_armature(R)
    parts = []
    for i, (tex, src_char, piece, weights) in enumerate(R["parts"]):
        ob, box = build_part(R, rig_name, arm_ob, i, tex, src_char, piece, weights)
        parts.append((tex, ob, box))
    camera(R)
    # export only the bones something hangs on: a vertex weight or an fx point
    used = set(b for _, b in R["points"].values())
    for _, ob, _ in parts:
        gi = {g.index: g.name for g in ob.vertex_groups}
        for v in ob.data.vertices:
            for gw in v.groups:
                if gw.weight > .004:
                    used.add(gi[gw.group])
    for spot in R.get("contact", {}).get("spots", []):
        if spot.get("bone"):
            used.add(spot["bone"])
    names = [b[0] for b in R["bones"] if b[0] in used]
    geo = bytearray()
    recs = [mesh_record(R, ob, tex, box, names, geo) for tex, ob, box in parts]
    for rec in recs:                            # a swapped drawing: shown only on the frames whose face it is
        if rec["tex"] in R.get("part_face", {}):
            rec["face"] = R["part_face"][rec["tex"]]
    open(os.path.join(dst, "geo.bin"), "wb").write(bytes(geo))
    for _, ob, _ in parts:                      # the meshes need not evaluate while the springs are simulated
        ob.hide_viewport = True
    old = json.load(open(os.path.join(dst, "rig.json"))) if only and os.path.exists(os.path.join(dst, "rig.json")) else None
    clips = {}
    shots = []
    for clip, (n, loop) in R["clips"].items():
        if only and clip not in only and old and clip in old["clips"] and old["bones"] == names:
            clips[clip] = old["clips"][clip]
            continue
        frames = key_clip(arm_ob, R, rig_name, clip, n, loop)
        simulate_springs(arm_ob, R, frames, loop)
        err = export_clip(arm_ob, R, frames, dst, clip, names)
        faces = R.get("faces", ["neutral"])
        clips[clip] = {"frames": frames, "loop": loop, "face": [faces.index(santa_face(clip, f)) if rig_name == "santa" else 0 for f in range(frames)],
                       "fx": [[] for _ in range(frames)],
                       "ember": [ember(clip, f, n) for f in range(frames)], "emit": EMITS[rig_name].get(clip, [])}
        print(f"CLIP {clip:13s} frames {frames:3d}  int16 error <= {err:.3f} px", flush=True)
        if "render" in stages:
            for _, ob, _ in parts:
                ob.hide_viewport = False
            step = max(1, frames // 6)
            shots += render_qa(arm_ob, clip, frames, qa_dir, list(range(0, frames, step))[:6])
            for _, ob, _ in parts:
                ob.hide_viewport = True
    W, H = R["art"]
    meta = {"version": 2, "generator": "tools/slayride/chars/char_rig.py (Blender 4.2)", "fps": FPS, "art": [W, H],
            "cx": W / 2, "ground_y": R["ground"], "top_y": R["top"], "rest_height": R["ground"] - R["top"],
            "bones": names, "parts": recs, "faces": R.get("faces", ["neutral"]), "fx": [], "fx_add": ["ember"],
            "fx_px": dict(R["live_fx"]), "live_fx": list(R["live_fx"]), "shadow_tint": 0x2a0c14,
            "points": {k: {"bone": b, "at": list(at)} for k, (b, at) in R["points"].items()},
            "idle": {"rate": 1.0, "cut": 8}, "hold": [c for c in ("anticipation", "play") if c in R["clips"]],
            "cut": {"anticipation": 12, "*": 8}, "clips_q": [QA, QT], "clips": clips}
    if R.get("contact"):
        meta["contact"] = R["contact"]
    if R.get("smoke"):
        meta["smoke"] = R["smoke"]
    json.dump(meta, open(os.path.join(dst, "rig.json"), "w"), separators=(",", ":"))
    for _, ob, _ in parts:
        ob.hide_viewport = False
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(base, "rig_build", rig_name + "_rig.blend"))
    if shots:
        json.dump(shots, open(os.path.join(qa_dir, "shots.json"), "w"))
    verts = sum(r["verts"] for r in recs)
    print("EXPORT", dst, "bones", len(names), "of", len(R["bones"]), "parts", len(recs), "verts", verts, "geo", len(geo),
          flush=True)


main()
