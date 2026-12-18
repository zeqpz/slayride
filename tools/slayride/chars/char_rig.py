"""Slay Ride live character rigs, built and animated in Blender 4.2 (headless), exported in the live-rig format
frontend/charrig.js plays (rig.json + geo.bin + <clip>.bin: every piece a skinned mesh, every bone a 2D affine per
frame at 30 fps, eased on a Catmull-Rom curve at the screen's own rate).

  blender -b --python tools/slayride/chars/char_rig.py -- <santa|snowman> [build] [export] [render] [clips=a,b]
-> art/slayride/chars/<rig>/rig_build/rig/ (rig.json, geo.bin, <clip>.bin), parts_rig/<tex>.png (the textures the
   packer reads), qa/ (Blender renders only with "render"; tools/slayride/chars/qa_rig.py draws the export itself)

"santa" is Santa and Brutus in ONE rig (one canvas, one set of reactions): Brutus mirrored and scaled in front of
Santa's legs, so with the game's flip (the rig stands right of the board) Santa beckons toward the reels and Brutus
snarls at them. In the rig's own space +x is toward the reels.

v3 (2026-12-16, owner: "the animations should be smoother animated with deform slightly instead of splitting parts up
we need to connect the nodes and stretch the image ... so theres no gaps inbetween body parts etc then work on making
the animations look smoother / more realistic / and appealing", and "Split up santa's fingers to make some of them move
dynamically")
  * ONE mesh wherever the drawing is one piece (cut_v3.py): Santa's hat, head, beard, coat, legs and boots are one
    grid mesh over the master; Brutus's head, antlers, ruff, body, legs and tail another. Every joint is a BAND of
    blended weights (smooth weight fields, quarter-res, from cut_v3.py, plus inline ramps here), so a bone that moves
    bends and stretches the picture like rubber across the band instead of parting it. A head turn is shared by the
    neck (38%) and the head, so the collar and beard take the bend, not a seam.
  * a layer that really lies over another (the hanging arm over the coat, the beckoning forearm, each finger over the
    hand, Brutus's leash over his chest) is ROOTED in the one under it: its weights blend into the under layer's own
    weights ("@body", "@fore_r") across its root, so at the root the two are the same function and move as one -
    nothing can open there - and what it uncovers when it swings is filled in the under layer (cut_v3.py).
  * the beckoning hand's fingers are four layers with three bones each (knuckle, middle, tip) and the thumb two bones
    in the hand: a curl turns each joint toward his palm and foreshortens the outer two (the finger folds toward
    him), compounding down the finger; the beckon curls them one after another, the index leading. The coin-flip
    drawings (cut_hands.py) stay for the toss, cross-dissolved in and out (clip "mix"), their thumb on its own bone.
  * primary motion is keyed per frame from pose-to-pose tracks (Catmull-Rom through an animator's keys: anticipation,
    overshoot, settle, overlap - the parts of the body arrive one after another) plus breathing (an asymmetric breath:
    a quicker in, a longer out, the belly a beat behind the chest) and weight shifts through the hips; SECONDARY
    motion is SIMULATED: the beard, hat tip, pom-pom, chain links, coat flaps, belly, fingertips, Brutus's tail,
    ears, leash and bell are damped springs driven by their pivot's real acceleration and their parent's turn, read
    back from Blender's evaluated pose (IK included) every frame, one spring at a time down each chain (loops: three
    cycles, the last kept, so the seam is periodic; one-shots start and end on the rest pose).
  * Santa's beckoning arm is an IK chain: Blender's IK constraint on the forearm (chain 2, the upper arm stiff)
    reaching for a keyed wrist target. His feet never leave the ground (root at the ground line).
  * the raised arm and the coat (2026-12-16, owner: "Fix the coat stretch under santa's raised arm"): the IK alone
    swung the 317 px upper arm round his shoulder to reach a raised fist (41 deg in the toss) and the fur cuff, part of
    the body mesh, dragged the coat under it into a red sheet (a triangle's area x17). Now the elbow rises with the
    wrist target (ELBOW_LIFT, ELBOW_FLARE: his upper arm points at the viewer), the cuff is a layer of its own rigid
    on the upper arm ("cuff_r", the forearm and the coin hands rooted on it) sliding over the coat, under it the base's
    drawn sleeve, and the coat round the arm is hitched up only gently ("arm_r_coat").
  * live effects hang off bone points (rig.json "points"); the cigar smoke is the Blender fluid-sim clips
    (santa_smoke.py), emitted on the frames in each clip's "emit"; clips are int16 (rig.json clips_q)
"""
import json, math, os, struct, sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CHARS = os.path.join(ROOT, "art", "slayride", "chars")
FPS = 30
CELL = 22                      # default mesh grid cell, art px (a part may set its own)
QA, QT = 1 / 16384, 1 / 8      # int16 clip quantisation: 2x2 part, shift (px)
TOSS_MANY_AT = 21              # the frame the handful leaves his hand (toss_many; rig.json clips.toss_many.release)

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


# inline weight fields, all in the SOURCE drawing's px (Brutus's own px for his pieces):
#   ("y", a, b)              0 above y=a, 1 below y=b (eased; a > b turns it over)
#   ("ax", A, B, d0, d1)     along the line A->B: 0 at d0 px from A, 1 at d1 px (eased)
#   ("dist", C, d0, d1)      0 within d0 px of C, 1 beyond d1
#   ("mul", f, g, ...)       the product;  ("k", s, f): s x f;  "name": a field from cut_v3.py's fields.npz
Y = lambda a, b: ("y", a, b)

_V3 = os.path.join(CHARS, "santa", "parts_v3", "parts.json")
_HAND = json.load(open(_V3)) if os.path.exists(_V3) else {}
FINGERS = ("f_index", "f_middle", "f_ring", "f_pinky")          # the index leads
FJ = {f: [tuple(p) for p in _HAND.get("fingers", {}).get(f, [(0, 0)] * 4)] for f in FINGERS}
TJ = [tuple(p) for p in _HAND.get("thumb", [(0, 0)] * 3)]


def _seg_len(a, b, c):         # the distance from a to c's foot on the line a->b
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy) or 1.0
    return ((c[0] - a[0]) * ux + (c[1] - a[1]) * uy) / n


def finger_bones():
    out = []
    for f in FINGERS:
        j = FJ[f]
        out += [(f + "1", j[0], j[1], "hand_r"), (f + "2", j[1], j[2], f + "1"), (f + "3", j[2], j[3], f + "2")]
    return out


def finger_weights(f):
    """A finger: its knuckle bone, bending into the middle and tip bones across bands at its joints, and rooted on the
    hand's own weights below its knuckle (the ring and the knuckle move with the hand, then the finger takes over)."""
    m, p, d, t = FJ[f]
    lp, ld = _seg_len(m, t, p), _seg_len(m, t, d)
    return ("stack", f + "1", [(f + "2", ("ax", m, t, lp - 8, lp + 8)), (f + "3", ("ax", m, t, ld - 7, ld + 7)),
                               ("@fore_r", ("ax", m, t, 16, -6))])


# Santa's body: chest, then each region's bone pulling its vertices by its field, painted in order (later on top). The
# beckoning arm's upper arm pulls the coat round it only gently ("arm_r_coat", at most .45, fading over ~330 px): its fur
# cuff is a layer of its own that slides over the coat (2026-12-16: with the cuff in the body, the coat under it took the
# whole lift of the elbow in a ~40 px band - x17 a triangle's area in the toss)
W_BODY = ("stack", "chest", [("hips", Y(780, 860)), ("root", Y(1200, 1316)), ("coat_l", "coat_l"), ("coat_r", "coat_r"),
                             ("belly", "belly"), ("shoulder_l", "shoulder_l"), ("shoulder_r", "shoulder_r"),
                             ("arm_l", "arm_l"), ("arm_r", "arm_r_coat"), ("neck", "neck"), ("head", "head"),
                             ("beard", "beard"), ("hat", "hat"), ("pompom", "pompom")])
# the fur cuff round the beckoning elbow: rigid on the upper arm (it is the end of its sleeve, toward the viewer)
W_CUFF_R = ("stack", "arm_r", [])
# the hanging arm, one piece from the shoulder to the chain's end: the body's own weights at the shoulder, then the upper
# arm, the elbow bending through the fur cuff, the wrist, the fist's grip and the chain's three links
W_ARM_L = ("stack", "arm_l", [("fore_l", Y(566, 650)), ("hand_l", Y(856, 900)), ("grip_l", "grip_l"),
                              ("chain_l1", Y(994, 1014)), ("chain_l2", Y(1088, 1104)), ("chain_l3", Y(1186, 1204)),
                              ("@body", Y(520, 380))])
# the wrist: the watch's top edge is the joint (it runs from (782, 459) to (916, 432)); the hand takes over across a band
# along it (8 px into the watch to 16 px up the palm), so the heel of the hand turns with the hand, the watch with the
# forearm (a flat band at y 396-428 cut through the palm's pinky side and sheared it at every wrist turn)
WRIST = ("ax", (849, 447), (829, 349), -8, 16)
# the beckoning forearm and hand: rooted in the fur cuff (the cuff's weights there), the wrist under the watch, the thumb
W_FORE_R = ("stack", "fore_r", [("hand_r", WRIST),
                                ("thumb1", ("mul", "thumb", ("ax", TJ[0], TJ[2], 2, 24))),
                                ("thumb2", ("mul", "thumb", ("ax", TJ[0], TJ[2], 54, 86))),
                                ("@cuff_r", Y(548, 614))])
# the coin-flip hands: the same forearm and wrist, their thumb (and the coin on it, or the flick's lines) on thumb_t
W_HOLD = ("stack", "fore_r", [("hand_r", WRIST),
                              ("thumb_t", ("mul", ("poly", [(846, 258), (940, 258), (946, 300), (944, 350), (928, 372),
                                                            (896, 352), (872, 326), (846, 312)], 5),
                                           ("dist", (930, 366), 12, 40))),
                              ("@cuff_r", Y(548, 614))])
W_FLICK = ("stack", "fore_r", [("hand_r", WRIST),
                               ("thumb_t", ("mul", ("poly", [(900, 300), (912, 262), (936, 246), (972, 204), (1004, 214),
                                                             (1000, 262), (962, 296), (950, 340), (932, 374), (906, 360)], 5),
                                            ("dist", (920, 372), 12, 40))),
                               ("@cuff_r", Y(548, 614))])
W_B_BODY = ("stack", "b_body", [("b_root", "b_root"), ("b_chest", "b_chest"), ("b_leg", "b_leg"), ("b_hoof", "b_hoof"),
                                ("b_head", "b_head"), ("b_ear_n", "b_ear_n"), ("b_ear_f", "b_ear_f"),
                                ("b_tail1", "b_tail1"), ("b_tail2", "b_tail2")])
# the leash: its top on the body at the collar ring, its foot on the body on the snow, the chain and bell between
W_B_LEASH = ("stack", "b_body", [("b_leash", "b_leash"), ("b_bell", "b_bell"),
                                 ("@b_body", Y(660, 612)), ("@b_body", Y(930, 972))])
# the handful of coins (cut_handful.py, 2026-12-17): the same forearm and wrist as the coin-flip hands, no toss thumb
W_MANY = ("stack", "fore_r", [("hand_r", WRIST), ("@cuff_r", Y(548, 614))])

# ---- the faces (cut_face.py, 2026-12-17, owner: "make santa claus blink and the dog blink and give thme some different
# facial expressions"). Each face is a fine mesh laid over the body's coarse one (Santa's "face_s", Brutus's "b_face"),
# the same picture with the body's own weights ("@body"), and FACE BONES under the head pulling their regions by
# fields: brows, glasses, cheek, mouth corner; a lower lip / jaw layer over the dark of an open mouth; lids that come
# down column by column ("lidcol"). The face bones are not in the clips: charrig.js sets them every frame from the
# expression channels (rig.json "face") and the blinks, so a face eases between expressions and blinks at random on any
# clip. While every face bone is at rest the face pieces are hidden (they are the body's picture exactly).
ONE = ("y", -10, -9)                                         # 1 everywhere
_FS = os.path.join(CHARS, "santa", "parts_face", "parts.json")
_FB = os.path.join(CHARS, "brutus", "parts_face", "parts.json")
GEO_S = json.load(open(_FS))["geo"] if os.path.exists(_FS) else {}
GEO_B = json.load(open(_FB))["geo"] if os.path.exists(_FB) else {}
LENS = {k: GEO_S.get("lens_" + k, {"c": [0, 0], "r": 1, "H": 1, "top": [[0, 0], [1, 0]]}) for k in ("n", "f")}
EYE = {k: GEO_B.get("eye_" + k, {"H": 1, "top": [[0, 0], [1, 0]], "box": [0, 0, 1, 1]}) for k in ("n", "f")}
# Santa (master px). The glasses: both lenses, the bridge and the near temple, rigid together
F_SPECS = ("max", ("disc", LENS["n"]["c"], LENS["n"]["r"] + 3, LENS["n"]["r"] + 6),
           ("disc", LENS["f"]["c"], LENS["f"]["r"] + 3, LENS["f"]["r"] + 6),
           ("poly", [(500, 160), (510, 150), (536, 149), (538, 160), (520, 165), (503, 169)], 2),
           ("mul", ("poly", [(576, 143), (644, 145), (644, 159), (576, 161)], 2), ("inv", ("ax", (580, 150), (640, 152), 18, 56))))
F_BROW_N = ("poly", [(514, 150), (522, 136), (540, 122), (560, 110), (584, 101), (602, 103), (606, 118), (590, 127),
                     (572, 135), (556, 143), (540, 151), (526, 158)], 9)
F_BROW_F = ("poly", [(447, 146), (462, 137), (480, 139), (498, 147), (511, 157), (507, 166), (490, 162), (470, 156),
                     (451, 156)], 8)
F_CHEEK = ("poly", [(548, 188), (580, 186), (612, 178), (628, 196), (624, 222), (596, 226), (566, 214), (546, 205)], 7)
F_MOUTH = ("inv", ("dist", (574, 224), 6, 24))
# the lower lip drops between the cigar and the near corner (cut_face.py: where the dark is painted under it), the
# beard under it following less and less down to the chin
_O = GEO_S.get("mouth", {}).get("open", [509, 523, 552, 569])
F_JAW = ("mul", Y(288, 250), ("ax", (_O[0], 240), (_O[0] + 100, 240), 1, _O[1] - _O[0]),
         ("inv", ("ax", (_O[2], 240), (_O[2] + 100, 240), 0, _O[3] - _O[2] - 2)))
# (the glasses last: they are in front of his brows, and stay whole however the brows move)
W_FACE_S = ("stack", "head", [("@body", ONE), ("s_cheek", F_CHEEK), ("s_mouth", F_MOUTH), ("s_brow_f", F_BROW_F),
                              ("s_brow_n", F_BROW_N), ("s_specs", F_SPECS)])
W_LIP_S = ("stack", "head", [("@face_s", ONE), ("s_mouth", F_MOUTH), ("s_jaw", F_JAW)])
W_LID_SN = ("stack", "s_specs", [("s_lid_n", ("lidcol", LENS["n"]["top"], LENS["n"]["H"]))])
W_LID_SF = ("stack", "s_specs", [("s_lid_f", ("lidcol", LENS["f"]["top"], LENS["f"]["H"]))])
# Brutus (his own master px): the brow ridge (and the top of each eye under it: a raised brow opens his eyes), the near
# upper lip and the muzzle's wrinkles (it curls), the jaw (the lower lip and chin, hinged at the back of his mouth)
F_B_BROW = ("poly", [(298, 300), (360, 289), (420, 289), (480, 297), (512, 318), (492, 331), (462, 326), (440, 332),
                     (410, 342), (380, 352), (340, 344), (308, 340)], 9)
F_B_LIP = ("mul", ("poly", [(318, 398), (380, 392), (440, 400), (462, 426), (452, 446), (410, 438), (372, 432),
                            (330, 430), (306, 418)], 9), ("inv", ("ax", (400, 420), (400, 520), 14, 46)))
F_B_JAW = ("mul", Y(548, 500), ("inv", ("ax", (452, 500), (552, 500), 4, 18)))
W_FACE_B = ("stack", "b_body", [("@b_body", ONE), ("b_lip", F_B_LIP), ("b_brow", F_B_BROW)])
W_JAW_B = ("stack", "b_body", [("@b_face", ONE), ("b_jaw", F_B_JAW)])
W_LID_BN = ("stack", "b_body", [("@b_face", ONE), ("b_lid_n", ("lidcol", EYE["n"]["top"], EYE["n"]["H"]))])
W_LID_BF = ("stack", "b_body", [("@b_face", ONE), ("b_lid_f", ("lidcol", EYE["f"]["top"], EYE["f"]["H"]))])


def P(tex, char, sub, piece, w, cell, face=None):
    return dict(tex=tex, src=(char, sub, piece), w=w, cell=cell, face=face)


RIGS = {
    "santa": dict(
        art=(1260, 1536), ground=1525, top=4,
        # name, head, tail, parent
        bones=[
            ("root", (512, 1525), (512, 1420), None),
            ("hips", (512, 960), (512, 830), "root"),
            ("belly", (452, 720), (452, 600), "hips"),
            ("chest", (512, 820), (512, 430), "hips"),
            ("neck", (540, 440), (540, 335), "chest"),
            ("head", (540, 335), (565, 120), "neck"),
            ("beard", (520, 270), (480, 470), "head"),
            ("hat", (610, 40), (730, 132), "head"),
            ("pompom", (748, 140), (768, 240), "hat"),
            ("shoulder_l", (330, 420), (200, 340), "chest"),
            ("arm_l", (200, 340), (104, 600), "shoulder_l"),
            ("fore_l", (104, 600), (82, 872), "arm_l"),
            ("hand_l", (82, 872), (66, 990), "fore_l"),
            ("grip_l", (100, 908), (40, 968), "hand_l"),
            ("chain_l1", (64, 995), (52, 1095), "hand_l"),
            ("chain_l2", (52, 1095), (40, 1195), "chain_l1"),
            ("chain_l3", (40, 1195), (30, 1300), "chain_l2"),
            ("shoulder_r", (600, 420), (700, 340), "chest"),
            ("arm_r", (700, 340), (856, 616), "shoulder_r"),
            ("fore_r", (856, 616), (849, 447), "arm_r"),
            ("hand_r", (849, 447), (852, 250), "fore_r"),
            ("hand_ik", (849, 447), (849, 393), "chest"),
        ] + finger_bones() + [
            ("thumb1", TJ[0], TJ[1], "hand_r"),
            ("thumb2", TJ[1], TJ[2], "thumb1"),
            ("thumb_t", (924, 364), (924, 300), "hand_r"),
            ("coat_l", (236, 700), (170, 1300), "hips"),
            ("coat_r", (690, 600), (880, 1290), "hips"),
            ("b_root", bt(760, 990), bt(760, 900), "root"),
            ("b_body", bt(1000, 700), bt(560, 560), "b_root"),
            ("b_chest", bt(450, 650), bt(450, 520), "b_body"),
            ("b_head", bt(520, 480), bt(300, 330), "b_body"),
            ("b_ear_n", bt(286, 352), bt(244, 300), "b_head"),
            ("b_ear_f", bt(596, 318), bt(645, 266), "b_head"),
            ("b_leg", bt(320, 660), bt(300, 900), "b_body"),
            ("b_hoof", bt(300, 900), bt(280, 990), "b_leg"),
            ("b_tail1", bt(1150, 478), bt(1200, 420), "b_body"),
            ("b_tail2", bt(1200, 420), bt(1250, 370), "b_tail1"),
            ("b_leash", bt(540, 760), bt(546, 900), "b_body"),
            ("b_bell", bt(478, 600), bt(478, 740), "b_body"),
            # the face bones (FACE): set by charrig.js, not keyed; each turns and scales about its head (its pivot)
            ("s_specs", (519, 158), (519, 140), "head"),
            ("s_brow_n", (558, 130), (586, 114), "head"),
            ("s_brow_f", (480, 151), (456, 142), "head"),
            ("s_cheek", (588, 198), (588, 178), "head"),
            ("s_mouth", (572, 225), (582, 218), "head"),
            ("s_jaw", (505, 236), (560, 240), "head"),
            ("s_lid_n", tuple(LENS["n"]["c"]), (LENS["n"]["c"][0], LENS["n"]["c"][1] - 15), "s_specs"),
            ("s_lid_f", tuple(LENS["f"]["c"]), (LENS["f"]["c"][0], LENS["f"]["c"][1] - 15), "s_specs"),
            ("b_brow", bt(400, 318), bt(400, 290), "b_head"),
            ("b_lip", bt(400, 425), bt(400, 400), "b_head"),
            ("b_jaw", bt(452, 500), bt(300, 500), "b_head"),
            ("b_lid_n", bt(430, 345), bt(430, 320), "b_head"),
            ("b_lid_f", bt(316, 356), bt(316, 336), "b_head"),
        ],
        face_bones=["s_specs", "s_brow_n", "s_brow_f", "s_cheek", "s_mouth", "s_jaw", "s_lid_n", "s_lid_f",
                    "b_brow", "b_lip", "b_jaw", "b_lid_n", "b_lid_f"],
        ik={"fore_r": dict(target="hand_ik", chain=2, stiff={"arm_r": .72})},
        # the layers, back to front: tex, source (char, folder, piece), weights, mesh cell (art px), face
        parts=[
            P("body", "santa", "parts_v3", "body", W_BODY, 20),
            # his face (FACE): over the body, under his arms; shown only while it is moving
            P("face_s", "santa", "parts_face", "face_s", W_FACE_S, 16),
            P("lip_s", "santa", "parts_face", "lip_s", W_LIP_S, 11),
            P("lid_sn", "santa", "parts_face", "lid_sn", W_LID_SN, 10),
            P("lid_sf", "santa", "parts_face", "lid_sf", W_LID_SF, 10),
            P("arm_l", "santa", "parts_v3", "arm_l", W_ARM_L, 15),
            P("cuff_r", "santa", "parts_v3", "cuff_r", W_CUFF_R, 20),
            P("fore_r", "santa", "parts_v3", "fore_r", W_FORE_R, 12, "neutral"),
            P("f_pinky", "santa", "parts_v3", "f_pinky", finger_weights("f_pinky"), 6, "neutral"),
            P("f_ring", "santa", "parts_v3", "f_ring", finger_weights("f_ring"), 6, "neutral"),
            P("f_middle", "santa", "parts_v3", "f_middle", finger_weights("f_middle"), 6, "neutral"),
            P("f_index", "santa", "parts_v3", "f_index", finger_weights("f_index"), 6, "neutral"),
            # his coin-flip hands (cut_hands.py, 2026-12-14): laid exactly over fore_r, shown on the toss's frames
            P("fore_r_hold", "santa", "parts", "fore_r_hold", W_HOLD, 13, "hold"),
            P("fore_r_flick", "santa", "parts", "fore_r_flick", W_FLICK, 13, "flick"),
            # the handful of coins (cut_handful.py): shown in toss_many until the coins leave it
            P("fore_r_many", "santa", "parts", "fore_r_many", W_MANY, 13, "handful"),
            P("b_body", "brutus", "parts_v3", "body", W_B_BODY, 18),
            P("b_face", "brutus", "parts_face", "face_b", W_FACE_B, 14),
            P("b_jaw", "brutus", "parts_face", "jaw_b", W_JAW_B, 11),
            P("b_lid_n", "brutus", "parts_face", "lid_bn", W_LID_BN, 9),
            P("b_lid_f", "brutus", "parts_face", "lid_bf", W_LID_BF, 8),
            P("b_leash", "brutus", "parts_v3", "leash", W_B_LEASH, 10),
        ],
        # which face pieces are whose (charrig.js shows them only while that face moves; a lid while it is shut at all)
        face_pieces={"face_s": "s", "lip_s": "s", "lid_sn": "s_lid_n", "lid_sf": "s_lid_f",
                     "b_face": "b", "b_jaw": "b", "b_lid_n": "b_lid_n", "b_lid_f": "b_lid_f"},
        # bone: (natural period s, damping ratio, how much it keeps its world angle, lever px, drive gain, soft limit
        # deg); "y" springs move instead of turn (the belly's bounce: period, damping, gain, limit px)
        springs={
            "beard": (.46, .36, .1, 150, .55, 5), "hat": (.6, .28, .28, 120, .9, 10), "pompom": (.5, .22, .5, 90, 1.0, 15),
            "chain_l1": (.95, .4, .85, 100, .8, 28), "chain_l2": (.8, .42, .85, 100, .55, 22),
            "chain_l3": (.7, .44, .85, 105, .5, 22),
            "coat_l": (.75, .32, .35, 420, 7.0, 4), "coat_r": (.8, .32, .35, 520, 7.0, 4), "belly": ("y", .34, .26, .9, 7),
            "f_index3": (.16, .42, 0, 34, .22, 7), "f_middle3": (.16, .42, 0, 34, .22, 7),
            "f_ring3": (.16, .42, 0, 34, .22, 7), "f_pinky3": (.16, .42, 0, 30, .22, 7),
            "thumb2": (.18, .42, 0, 40, .2, 6),
            "b_ear_n": (.3, .24, .15, 40, 1.1, 16), "b_ear_f": (.32, .24, .15, 40, 1.1, 16),
            "b_tail1": (.36, .3, .25, 60, 1.0, 16), "b_tail2": (.22, .34, .3, 55, .5, 16), "b_leash": (.8, .28, .5, 140, 2.0, 5),
            "b_bell": (.6, .22, .8, 80, 1.6, 8)},
        points={"tip": ("head", (418, 241)), "end": ("head", (476, 236)), "lips": ("head", (480, 236)),
                "mouth": ("head", (480, 236)), "brow": ("head", (560, 140)),
                # where a coin leaves his raised hand (Santa's Sacks: the toss and the shove): the coin balanced on his
                # thumbnail in the "hold" hand (cut_hands.py prints it) - on the toss thumb, so it is where the coin is
                # drawn as the thumb cocks (that bone only moves in the toss; elsewhere it is the hand)
                "toss": ("thumb_t", (883, 311)),
                # (2026-12-17) where a handful leaves his hand in toss_many: the middle of the coins in the fist
                # (cut_handful.py prints it), on the hand - so at the release it is in his open palm
                "palm": ("hand_r", (869, 342))},
        # drawings swapped frame by frame (charrig.js shows a part with a face only on the frames whose face it is, and
        # a clip's "mix" lays one face over another, fading): the raised hand as drawn (palm and four fingers), the fist
        # with a coin on its thumb, the thumb just flicked up, the fist full of coins (santa_face)
        faces=["neutral", "hold", "flick", "handful"],
        live_fx={"ember": 46},
        clips={"idle": (240, True), "anticipation": (60, True), "win": (60, False), "big_win": (120, False),
               "bonus": (150, False), "lose": (90, False), "toss": (40, False), "shove": (75, False),
               "toss_many": (50, False)},
        # the frames something leaves his hand (the page launches its coins then): the flicked coin, the three
        # armfuls, the handful (rig.json clips[].release; yeti.js Yeti.releaseAt)
        release={"toss": [11], "shove": [15, 31, 46], "toss_many": [TOSS_MANY_AT]},
        # His and Brutus's contact with the snow (2026-12-10): soft spots in the snow's own cool lilac-blue (charrig.js
        # draws them normally, under every piece, tinted by the scene's light), centred a few px under each sole and
        # hoof, each a soft spot plus a denser, thinner core right at the contact line, and one faint pool under the
        # pair. Brutus's pawing hoof's spots follow his hoof bone, shrinking and fading as it lifts.
        contact=dict(tint="#5b5898", spots=[dict(at=[640, 1534], w=1300, h=70, a=.3)]
                     + foot(180, 1522, 340, 34, .62, .8) + foot(745, 1521, 300, 30, .55, .78)
                     + foot(552, 1529, 130, 22, .7, .72) + foot(903, 1532, 130, 22, .7, .72)
                     + foot(round(bt(278, 988)[0], 1), 1527, 134, 22, .7, .72, "b_hoof")),
        # Santa's own Mantaflow puffs (tools/slayride/chars/santa_smoke.py): see charrig.js simPuff
        smoke={"load": ["santa_exhale_a", "santa_exhale_b", "santa_puff"],
               "exhale": [dict(clip="santa_exhale_a", at="mouth", h=290, rot=-.55, dx=-120, dy=-60, a=.88, grow=.3),
                          dict(clip="santa_exhale_b", at="mouth", h=230, rot=-.3, dx=-80, dy=-90, delay=480, a=.8, grow=.35)],
               "laugh": [dict(clip="santa_puff", at="mouth", h=200, rot=-.9, dx=-90, dy=-20, a=.9, grow=.4)],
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


def breath(f, n, cycles, phase=0.0):
    """One breath -1 (out) .. 1 (in), repeating `cycles` times over n frames: the in-breath takes 40% of it and the
    long out-breath the rest, each half eased (C1 everywhere, so it loops without a hitch)."""
    u = (cycles * f / n + phase) % 1.0
    return -math.cos(math.pi * u / .4) if u < .4 else math.cos(math.pi * (u - .4) / .6)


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


def lagged(fn, f, lag):        # the same curve a few frames later (overlap: the next part arrives after the last)
    return fn(f - lag)


# Every channel: bone -> (rot deg CCW, dx px right, dy px UP, sx, sy); channels ADD up (scales multiply), so breathing,
# a gesture and a shake can be laid over each other. IK targets use dx/dy only.
# Directions in the rig (before the game's flip): +x toward the reels. Santa faces a little to -x as drawn, so his
# head turned CCW nods his chin down, CW lifts it; his beckoning hand (hand_r) CCW curls toward him, CW points at the
# reels; his fingers point up and toward him as drawn, so a finger turned CCW curls in toward his palm and CW opens out
# toward the reels; his thumb CW jabs at the reels, CCW folds over his fingers; the hanging forearm (fore_l) CCW swings
# the fist in toward his belly. Brutus faces +x: b_head CCW lifts his nose, b_leg CCW swings the hoof forward, an ear
# CCW lies back along his head.
def santa_face(clip, f):
    """(face, mix) for a frame: which of the rig's faces (RIGS faces) it shows, and another laid over it at an alpha.
    The toss dissolves from his own hand into the fist with the coin on its thumb over its first three frames, shows
    it up to the flick on frame 11, then the flicked hand, and dissolves back into his own hand from frame 24 (whose
    fingers are curling in under the first dissolve and opening out of the second)."""
    if clip == "toss":
        if f < 3:
            return "neutral", ("hold", (.1, .45, .82)[f])
        if f < 11:
            return "hold", None
        if f < 24:
            return "flick", None
        if f < 28:
            return "neutral", ("flick", (.82, .56, .3, .1)[f - 24])
    if clip == "toss_many":
        # (2026-12-17) the fist full of coins dissolves in over his curling fingers, and at the release his own hand,
        # flung open with its fingers spread, takes over as the coins leave it (the fist fading over 3 frames)
        if f < 3:
            return "neutral", ("handful", (.1, .45, .82)[f])
        if f < TOSS_MANY_AT:
            return "handful", None
        if f < TOSS_MANY_AT + 3:
            return "neutral", ("handful", (.62, .3, .08)[f - TOSS_MANY_AT])
    return "neutral", None


FCURL = {1: (6.0, 2.0, .02, .01), 2: (12.0, 5.0, .09, .04), 3: (14.0, 6.0, .10, .05)}   # rot m, q (deg); shorten m, q
ELBOW_LIFT = (.6, .8)          # how far the beckoning elbow moves with the wrist target (x, y)
ELBOW_FLARE = .3               # ... and out toward the reels per px the target rises
SPLAY = {"f_index": -4.0, "f_middle": -1.4, "f_ring": 1.4, "f_pinky": 4.0}


def santa_pose(clip, f, n):
    P = {}

    def R(b, r=0.0, x=0.0, y=0.0, sx=1.0, sy=1.0):
        q = P.get(b, (0.0, 0.0, 0.0, 1.0, 1.0))
        P[b] = (q[0] + r, q[1] + x, q[2] + y, q[3] * sx, q[4] * sy)

    def finger(name, c, splay=0.0):
        """c: 0 as drawn, +1 curled in toward his palm (each joint turns in, the outer two foreshorten), ~1.1 a fist (a
        drawn finger closes no further: at 1.38 the tips crumpled across their joint bands),
        -1 opened straight out toward the reels. Smooth in c (no kink as it passes the drawing)."""
        for seg in (1, 2, 3):
            m, q, sm, sq = FCURL[seg]
            r = m * c + q * c * c + (splay * SPLAY[name] if seg == 1 else 0.0)
            R(f"{name}{seg}", r, 0, 0, 1, 1 - (sm * c + sq * c * c))

    def hand(curl, lags=(0, 1, 2, 3), splay=0.0):
        """All four fingers on one curve `curl(frame)`, each that many frames behind the index."""
        for name, lag in zip(FINGERS, lags):
            finger(name, curl(f - lag), splay)

    def thumb(t):
        """t > 0 tucks it in toward the fingers, t < 0 jabs it out at the reels. Softly held to a short range (tanh): the
        thumb is drawn on the palm, behind the fingers, so tucked far it slid under the index, and jabbed far it left
        the index's outline behind it."""
        t = .32 * math.tanh(t / .32) if t > 0 else .62 * math.tanh(t / .62)
        R("thumb1", 9 * t)
        R("thumb2", 11.5 * t)

    def breathe(br, k=1.0, lag_br=None):
        """One breath (-1..1): the chest fills and rises, the shoulders lift, the head rides up; the belly a beat
        behind (lag_br: the same breath a few frames later)."""
        bl = br if lag_br is None else lag_br
        R("chest", 0, 0, 1.8 * br * k, 1 + .005 * br * k, 1 + .012 * br * k)
        R("belly", 0, 0, .7 * bl * k, 1 + .018 * bl * k, 1 + .010 * bl * k)
        R("shoulder_l", 0, 0, 2.8 * br * k)
        R("shoulder_r", 0, 0, 2.8 * br * k)
        R("head", -.5 * br * k, 0, 1.0 * br * k)

    def brutus_breathe(bb, k=1.0):
        R("b_chest", 0, 0, 1.6 * bb * k, 1 + .012 * bb * k, 1 + .022 * bb * k)
        R("b_body", 0, 0, .9 * bb * k)

    def beckon(t0):
        """One "come here": the fingers open toward the reels, snap in, open, snap in again, and settle - a curve in
        frames from t0 (0 outside it)."""
        return lambda g: track(g, [(t0, 0), (t0 + 4, -.55), (t0 + 8, 1.0), (t0 + 11, .8), (t0 + 15, -.5), (t0 + 19, 1.0),
                                   (t0 + 22, .78), (t0 + 30, -.12), (t0 + 36, 0)])

    def drum(t0, amp=.5):
        """An impatient drum: pinky, ring, middle, index tapping in, 3 frames apart."""
        for k, name in enumerate(("f_pinky", "f_ring", "f_middle", "f_index")):
            a = t0 + 3 * k
            finger(name, amp * (bump(f, a, a + 7) - .25 * bump(f, a + 6, a + 12)))

    if clip == "idle":
        # a slow swagger: three breaths a loop, his weight drifting from one hip to the other with his chest and head
        # following a beat apart; a "come here" (16-52); a glance at the reels (60-90); a long pull on the cigar and
        # the smoke blown out the side (86-190); an impatient drum of the fingers (150-172); "come here" again
        # (184-220). Brutus breathes, looks round, flicks his tail, twitches an ear, snarls (138-176) and paws the snow.
        br, br2 = breath(f, n, 3), breath(f - 7, n, 3)
        breathe(br, 1.0, br2)
        ws = wave(f, n, 1, .1)
        R("hips", .6 * ws, 3.4 * ws, -.8 * abs(ws))
        R("chest", -1.0 * wave(f, n, 1, .16))
        R("head", 1.1 * wave(f, n, 1, .23) + .7 * wave(f, n, 2, .3), .8 * wave(f, n, 1, .2))
        R("shoulder_l", 0, 0, -1.2 * ws)
        R("shoulder_r", 0, 0, 1.2 * ws)
        # the cigar: a dip, a long pull (ember up, chest and shoulders rise, chin up), a hold, then the breath out to
        # his side - head tipped, chest settling below rest - and back
        pull = track(f, [(0, 0), (86, 0), (94, -.25), (118, 1), (130, 1.04), (150, -.35), (176, .05), (190, 0), (239, 0)])
        R("chest", 0, 0, 3.2 * pull, 1, 1 + .02 * pull)
        R("belly", 0, 0, 1.0 * pull, 1 + .012 * pull, 1 + .008 * pull)
        R("shoulder_l", 0, 0, 5.0 * pull)
        R("shoulder_r", 0, 0, 5.0 * pull)
        R("head", -3.6 * max(0.0, pull) + 1.4 * max(0.0, -pull), 0, 2.0 * pull)
        blow = track(f, [(0, 0), (128, 0), (138, 1), (160, 1.05), (184, 0), (239, 0)])
        R("head", 2.6 * blow, -5 * blow, -1 * blow)
        R("chest", .8 * blow)
        # "come here" twice: the fingers curl one after another (the index leading), the wrist a frame ahead of them,
        # the forearm drawing in a little after each curl (it follows the hand)
        for t0 in (16, 184):
            bk = beckon(t0)
            hand(bk, (0, 2, 3, 4))
            R("hand_r", 6 * bk(f + 1))
            pull_in = max(0.0, bk(f - 2))
            R("hand_ik", 0, -9 * pull_in, -3 * pull_in)
        R("hand_r", 1.2 * wave(f, n, 2, .6))
        # fingers drum, impatient, after the smoke; and the hand is never quite still (a breath in the fingers)
        drum(150)
        for k, name in enumerate(FINGERS):
            finger(name, .07 * wave(f, n, 2, .07 * k))
        thumb(.12 * wave(f, n, 1, .4) - .25 * bump(f, 196, 214))
        # a glance down at the reels between pulls (chin down, head forward), then back
        look = track(f, [(0, 0), (60, 0), (70, 1), (82, 1), (90, 0), (239, 0)])
        R("head", 2.2 * look, 4 * look)
        R("chest", -.8 * look)
        # the hanging arm sways with his weight, a beat behind it; the fist eases and grips; the chain follows itself
        R("arm_l", .5 * wave(f, n, 1, .25))
        R("fore_l", 1.6 * wave(f, n, 1, .32) + .6 * wave(f, n, 3, .1))
        R("hand_l", 2.0 * wave(f, n, 2, .45))
        g = .5 + .5 * wave(f, n, 2, .1)
        R("grip_l", -1.5 * g, 0, 0, 1 - .02 * g, 1 - .02 * g)
        R("coat_r", .5 * wave(f, n, 1, .35))
        R("coat_l", -.4 * wave(f, n, 1, .3))
        # Brutus
        brutus_breathe(wave(f, n, 5))
        R("b_head", 1.4 * wave(f, n, 2, .15) + .6 * wave(f, n, 3, .4))
        sn = track(f, [(0, 0), (138, 0), (142, -.3), (147, 1), (158, 1.05), (167, .2), (176, 0), (239, 0)])
        R("b_head", 6 * sn, 11 * sn, 3 * sn, 1 + .02 * sn, 1 - .015 * sn)
        R("b_body", -.8 * sn, 3 * sn)
        R("b_chest", 0, 2 * sn, 2 * sn)
        R("b_ear_n", 16 * sn)
        R("b_ear_f", 12 * sn)
        jerk = shake(f, 3.2, bump(f, 52, 70))
        R("b_head", 4 * jerk)
        R("b_ear_n", -18 * bump(f, 100, 107) + 7 * bump(f, 106, 113))         # an ear flicks at a fly
        R("b_ear_f", -16 * bump(f, 214, 221) + 6 * bump(f, 220, 227))
        sc = track(f, [(0, 0), (190, 0), (196, 7), (204, -13), (210, 5), (218, -13), (226, 3), (234, 0), (239, 0)])
        lift = bump(f, 190, 199) + bump(f, 206, 214) + bump(f, 222, 232)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
        R("b_head", -2.5 * hold(f, 188, 194, 228, 236))
        R("b_tail1", 20 * shake(f, 3.6, hold(f, 26, 30, 52, 60)) + 3 * wave(f, n, 2))
        R("b_tail2", 10 * shake(f, 3.6, hold(f, 26, 30, 52, 60), .2))
    elif clip == "anticipation":
        # he leans in on the reels and stays there: chest over, head forward and down, shoulders up, the beckoning
        # hand drawn in, its fingers drumming twice a loop; the hanging hand worrying the chain; Brutus crouched,
        # ears pinned, growling
        R("hips", -.6, 2, -3)
        R("chest", -3.6, 2, -1)
        R("head", 3.6 + .7 * wave(f, n, 1, .2), 9, -4)
        R("shoulder_l", 0, 0, 4.5)
        R("shoulder_r", 0, 2, 5.5)
        breathe(breath(f, n, 2), .8, breath(f - 5, n, 2))
        R("hand_ik", 0, -10 + 2 * wave(f, n, 1, .1), -12 + 2 * wave(f, n, 1, .35))
        R("hand_r", 6 + 2.5 * wave(f, n, 2))
        for k, name in enumerate(FINGERS):
            finger(name, .3 + .05 * wave(f, n, 1, .1 * k))
        drum(10, .55)
        drum(38, .55)
        thumb(.25 + .1 * wave(f, n, 1))
        R("fore_l", 4 + .8 * wave(f, n, 2, .2))
        R("hand_l", 4 * wave(f, n, 3, .1))
        gr = .6 + .4 * wave(f, n, 3, .3)
        R("grip_l", -2.5 * gr, 0, 0, 1 - .03 * gr, 1 - .03 * gr)
        R("coat_r", -.6)
        R("b_body", -1.4, 4, -6)
        brutus_breathe(wave(f, n, 4), 1.2)                       # panting
        R("b_head", -5 + .9 * wave(f, n, 9), 8, -5)               # head low, nose at the reels, a growl's tremble
        # (2026-12-17: his ears up and alert - the face's b_alert pricks them forward; here they only twitch)
        R("b_ear_n", 2 * wave(f, n, 3))
        R("b_ear_f", 2 * wave(f, n, 3, .2))
        R("b_tail1", -9 + 3 * wave(f, n, 3))
        R("b_tail2", -6 + 2 * wave(f, n, 3, .2))
    elif clip == "win":
        # "that's right": a dip (anticipation), the chin snaps up and the fist is jabbed at the reels with the thumb
        # out - the arm arriving after the head, the fingers closing after the arm - an overshoot, two little nods with
        # the fist bobbing a beat behind them, and he settles, the fingers opening one after another; Brutus barks
        R("hips", 0, 0, track(f, [(0, 0), (5, -5), (10, 1.5), (16, 0), (60, 0)]))
        R("head", track(f, [(0, 0), (5, 3), (11, -8), (16, -6.5), (26, -7), (30, -3.5), (34, -7), (38, -4), (44, -6),
                            (52, -.5), (57, .4), (60, 0)]))
        R("chest", track(f, [(0, 0), (5, -.8), (11, 1.8), (20, 1.2), (44, 1), (56, -.2), (60, 0)]))
        sh = track(f, [(0, 0), (5, -3), (11, 5), (18, 3), (44, 2.5), (54, -.5), (60, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 0, sh)
        nod = track(f, [(0, 0), (28, 0), (31, 1), (35, 0), (38, 1), (42, 0), (60, 0)])
        jx = track(f, [(0, 0), (7, -6), (14, 52), (18, 58), (23, 46), (44, 46), (52, -3), (57, 1), (60, 0)])
        jy = track(f, [(0, 0), (7, -6), (14, 24), (18, 27), (23, 20), (44, 20), (52, -2), (57, .5), (60, 0)])
        R("hand_ik", 0, jx + 3 * nod, jy - 4 * nod)
        R("hand_r", track(f, [(0, 0), (8, 6), (15, -17), (19, -21), (24, -13), (44, -14), (52, 3), (57, -.5), (60, 0)]))
        fist = lambda g: track(g, [(0, 0), (5, .3), (9, .35), (14, 1.12), (17, 1.0), (44, 1.03), (51, -.2), (56, .06), (60, 0)])
        hand(fist, (0, 1, 2, 3))
        thumb(track(f, [(0, 0), (6, .35), (12, -1.15), (15, -.95), (44, -1.0), (51, .15), (56, -.04), (60, 0)]))
        R("fore_l", track(f, [(0, 0), (6, 2), (12, -5), (20, -2), (44, -1.5), (54, .5), (60, 0)]))
        g = hold(f, 8, 14, 44, 54)
        R("grip_l", -2 * g, 0, 0, 1 - .03 * g, 1 - .03 * g)
        R("coat_r", track(f, [(0, 0), (6, .8), (12, -1.2), (24, 0), (60, 0)]))
        bark = track(f, [(0, 0), (6, 0), (9, -.4), (13, 1), (18, .7), (24, 1), (30, 0), (60, 0)])
        R("b_head", 8 * bark, 10 * bark, 4 * bark)
        R("b_body", 0, 2 * bark)
        R("b_ear_n", 10 * max(0.0, bark))
        R("b_ear_f", 8 * max(0.0, bark))
        brutus_breathe(math.sin(2 * math.pi * f / 20) * env1(f, n), .8)
        w = hold(f, 6, 10, 44, 56)
        R("b_tail1", 24 * shake(f, 4, w))
        R("b_tail2", 14 * shake(f, 4, w, .22))
    elif clip == "big_win":
        # the belly laugh: a breath in, the head thrown back, then "ho-ho-ho" - shoulders shaking, belly bouncing,
        # a dip at every burst - the hanging fist clutching his gut and squeezing the chain on the bursts, the other
        # hand waving it off with its fingers fluttering; it winds down. Brutus barks along.
        e = env1(f, n, 10)
        laugh = hold(f, 14, 22, 88, 104)
        burst = bump(f, 18, 34) + .9 * bump(f, 42, 58) + .8 * bump(f, 66, 84)
        ho = math.sin(2 * math.pi * 5.2 * f / FPS)               # the laugh's pulse, ~5 a second
        hol = math.sin(2 * math.pi * 5.2 * (f - 1.5) / FPS)      # ... the belly and arms a beat behind
        R("chest", track(f, [(0, 0), (9, -.6), (17, 3.2), (30, 2.4), (52, 2.8), (76, 2.2), (96, .5), (110, -.3), (120, 0)])
          + 1.0 * ho * laugh, 0, 0, 1, 1 + .02 * hold(f, 0, 10, 14, 24))
        R("head", track(f, [(0, 0), (9, 2.5), (17, -11), (24, -9), (32, -10.5), (46, -8.5), (54, -11), (70, -8),
                            (78, -10), (94, -3.5), (104, 1.4), (111, -.5), (120, 0)]) + 1.6 * ho * laugh, 0,
          2.5 * ho * laugh)
        sh = 6.0 * (ho * .5 + .5) * laugh * (1 + .6 * burst) + track(f, [(0, 0), (9, 6), (17, 9), (40, 6), (90, 5),
                                                                        (104, 0), (120, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 0, sh + 1.5 * hol * laugh)
        R("belly", 0, 0, 5 * math.sin(2 * math.pi * 5.2 * f / FPS - .9) * laugh, 1 + .02 * laugh * (.5 + .5 * ho),
          1 - .012 * laugh * ho)
        R("hips", 0, 0, -7 * burst - 2 * laugh)
        R("fore_l", track(f, [(0, 0), (8, -3), (20, 25), (26, 22), (100, 22), (110, -2), (116, .5), (120, 0)])
          + 3.5 * math.sin(2 * math.pi * 2.6 * f / FPS) * hold(f, 30, 36, 92, 100))
        R("hand_l", track(f, [(0, 0), (12, 0), (22, 14), (100, 12), (112, 0), (120, 0)]))
        R("arm_l", track(f, [(0, 0), (20, 3), (100, 3), (112, 0), (120, 0)]))
        sq = hold(f, 16, 22, 96, 106) * (.6 + .4 * min(1.0, burst))
        R("grip_l", -4 * sq, 0, 0, 1 - .05 * sq, 1 - .045 * sq)
        ix = track(f, [(0, 0), (9, -10), (18, 26), (26, 18), (90, 14), (104, -2), (112, 0), (120, 0)])
        iy = track(f, [(0, 0), (9, -8), (18, 46), (26, 36), (90, 30), (104, -3), (112, 0), (120, 0)])
        R("hand_ik", 0, ix + 4 * hol * laugh, iy + 5 * hol * laugh)
        wv = hold(f, 30, 38, 80, 92)
        R("hand_r", track(f, [(0, 0), (9, 8), (18, -12), (28, -6), (90, -6), (104, 2), (120, 0)])
          + 9 * math.sin(2 * math.pi * 1.9 * f / FPS) * wv)
        open_ = hold(f, 10, 18, 92, 104)
        for k, name in enumerate(FINGERS):
            c = -.45 * open_ + .42 * math.sin(2 * math.pi * 1.9 * (f - 2 - 1.6 * k) / FPS) * wv
            finger(name, c + .12 * bump(f, 104, 114), .9 * open_)
        thumb(-.45 * open_ + .1 * math.sin(2 * math.pi * 1.9 * (f - 1) / FPS) * wv)
        R("coat_r", 1.2 * hol * laugh)
        R("coat_l", -1.0 * hol * laugh)
        bk = bump(f, 20, 30) + bump(f, 46, 56) + bump(f, 70, 80)
        R("b_head", 9 * bk + 2 * shake(f, 5, laugh), 6 * bk, 3 * bk)
        R("b_ear_n", 9 * bk)
        R("b_ear_f", 7 * bk)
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
        # the wildest: a deep crouch, the hand closing into a fist, then he EXPLODES - head back roaring, the fist
        # punched high toward the reels, the chain arm flung out and its fist clenched - three fist pumps with the chain
        # whirling, and down to a satisfied breath out, the fist opening a finger at a time
        R("hips", 0, 0, track(f, [(0, 0), (12, -15), (16, -16), (22, 5), (28, 0), (34, -7), (40, 0), (58, -7), (64, 0),
                                  (82, -7), (88, 0), (110, -2), (124, 1), (134, 0), (150, 0)]))
        R("chest", track(f, [(0, 0), (12, -4.5), (16, -5), (22, 5.5), (30, 4), (108, 3.5), (122, -.8), (132, .3), (150, 0)])
          + 1.6 * math.sin(2 * math.pi * (f - 22) / 24) * hold(f, 24, 30, 100, 108))
        R("head", track(f, [(0, 0), (12, 5), (16, 6), (23, -12.5), (29, -10), (35, -13), (47, -9.5), (59, -13),
                            (71, -9.5), (83, -13), (97, -9.5), (110, -5), (122, 2), (132, -.6), (142, 0), (150, 0)]))
        sh = track(f, [(0, 0), (12, -5), (16, -5), (22, 12), (28, 9), (34, 12), (46, 8), (58, 12), (70, 8), (82, 12),
                       (96, 8), (110, 2), (124, -1), (134, 0), (150, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 3 * hold(f, 18, 24, 100, 112), sh + 3)
        px = track(f, [(0, 0), (12, -14), (16, -16), (22, 46), (26, 52), (30, 44), (110, 40), (122, -4), (130, 1), (150, 0)])
        py = track(f, [(0, 0), (12, -34), (16, -36), (22, 60), (26, 70), (30, 58), (35, 74), (45, 36), (59, 74),
                       (69, 36), (83, 74), (95, 40), (110, 34), (122, -4), (130, 1), (150, 0)])
        R("hand_ik", 0, px, py)
        R("hand_r", track(f, [(0, 0), (12, 12), (16, 13), (23, -16), (29, -10), (35, -18), (47, -8), (59, -18), (69, -8),
                              (83, -18), (95, -8), (110, -6), (122, 3), (132, 0), (150, 0)]))
        fist = lambda g: track(g, [(0, 0), (6, .5), (12, 1.1), (16, 1.15), (108, 1.1), (117, -.3), (123, .1), (130, 0), (150, 0)])
        hand(fist, (0, 1, 2, 3))
        thumb(track(f, [(0, 0), (8, .3), (14, .85), (108, .8), (116, -.35), (124, .06), (130, 0), (150, 0)]))
        R("arm_l", track(f, [(0, 0), (12, 2), (22, -4), (30, -3), (108, -3), (122, 0), (150, 0)]))
        # (the chain arm's shake on the pumps runs at the pumps' own 1.25 Hz, half a beat behind - at 1.55 Hz it sat on
        # the chain's own swing and whirled it up past level, a gold chain floating like a rope in water)
        R("fore_l", track(f, [(0, 0), (12, 9), (16, 10), (22, -19), (28, -14), (108, -14), (122, 2), (130, -.5), (150, 0)])
          + 5 * math.sin(2 * math.pi * 1.25 * (f - 30) / FPS) * hold(f, 26, 34, 96, 108))
        R("hand_l", track(f, [(0, 0), (12, 6), (22, -8), (108, -6), (122, 0), (150, 0)])
          + 3 * math.sin(2 * math.pi * 1.25 * (f - 33) / FPS) * hold(f, 26, 34, 96, 108))
        g = hold(f, 6, 14, 108, 120)
        R("grip_l", -4 * g, 0, 0, 1 - .05 * g, 1 - .045 * g)
        R("belly", 0, 0, 0, 1 + .012 * hold(f, 22, 28, 100, 110), 1)
        R("coat_r", track(f, [(0, 0), (12, 1.5), (22, -2.5), (40, -1), (110, -1), (124, 0), (150, 0)]))
        R("coat_l", track(f, [(0, 0), (12, -1.5), (22, 2.5), (40, 1), (110, 1), (124, 0), (150, 0)]))
        # Brutus rears up at the explosion and barks on every pump, tail going wild, ears flying, a paw scrape
        rear = track(f, [(0, 0), (14, -.3), (22, 1), (30, .8), (100, .7), (116, 0), (150, 0)])
        R("b_body", 2.5 * rear, 0, 6 * rear)
        R("b_chest", 0, 2 * rear, 6 * rear)
        pump = bump(f, 28, 40) + bump(f, 52, 64) + bump(f, 76, 88)
        R("b_head", 10 * rear + 7 * pump, 8 * pump, 3 * pump)
        R("b_ear_n", 8 * pump - 6 * hold(f, 4, 10, 14, 20))
        R("b_ear_f", 6 * pump - 5 * hold(f, 4, 10, 14, 20))
        brutus_breathe(math.sin(2 * math.pi * f / 14) * env1(f, n, 10), 1.1)
        w = hold(f, 18, 24, 120, 136)
        R("b_tail1", 28 * shake(f, 4.8, w))
        R("b_tail2", 18 * shake(f, 4.8, w, .25))
        sc = track(f, [(0, 0), (96, 0), (101, 7), (108, -13), (114, 5), (121, -12), (128, 2), (134, 0), (150, 0)])
        lift = bump(f, 96, 104) + bump(f, 110, 117)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
    elif clip == "lose":
        # a scowl (chin down, head pulled back), a big shrug with the hand flipped open and its fingers spread, it
        # drops, then a flick of the wrist at the reels - the fingers flicking out after it, pinky first: shoo - a
        # breath of smoke out the side, a slow shake of the head; Brutus snarls, ears back, tail down
        R("head", track(f, [(0, 0), (6, 5), (12, 4.2), (18, -2), (24, -3.6), (34, -2.8), (42, 2.8), (48, 3.6), (56, 2.8), (90, 0)])
          + 3.0 * math.sin(2 * math.pi * 2.1 * (f - 56) / FPS) * hold(f, 56, 60, 72, 82),
          track(f, [(0, 0), (8, -6), (40, -4), (60, 0), (90, 0)]))
        R("chest", track(f, [(0, 0), (8, 1.4), (22, .4), (40, 1), (60, .3), (90, 0)]), 0,
          track(f, [(0, 0), (8, -3), (20, 2), (36, -2), (60, 0), (90, 0)]))
        sh = track(f, [(0, 0), (8, -4), (14, 4), (21, 14), (26, 12), (32, 12.5), (38, -3), (43, 1), (48, 0), (90, 0)])
        R("shoulder_l", 0, 0, sh)
        R("shoulder_r", 0, 0, sh)
        R("hips", 0, 0, track(f, [(0, 0), (8, -3), (22, 1), (38, -2), (48, 0), (90, 0)]))
        R("hand_ik", 0, track(f, [(0, 0), (12, -4), (22, 18), (32, 16), (40, 4), (45, 0), (48, 14), (52, 6), (62, 0), (90, 0)]),
          track(f, [(0, 0), (12, -6), (22, 10), (32, 9), (40, -2), (48, 4), (62, 0), (90, 0)]))
        R("hand_r", track(f, [(0, 0), (12, 4), (22, -18), (32, -16), (40, 2), (45, 12), (48, -24), (51, -14), (58, 1),
                              (66, -.5), (90, 0)]))
        shoo = lambda g: track(g, [(0, 0), (12, .3), (22, -.9), (32, -.85), (40, .25), (45, .7), (49, -1.0), (53, -.75),
                                   (60, .12), (67, -.04), (90, 0)])
        spread = hold(f, 14, 22, 32, 40) + .7 * hold(f, 47, 50, 54, 62)
        hand(shoo, (1.5, 1, .5, 0), spread)                     # (the flick runs pinky first)
        thumb(track(f, [(0, 0), (12, .2), (22, -.7), (32, -.6), (40, .2), (46, .3), (50, -.5), (58, 0), (90, 0)]))
        R("fore_l", track(f, [(0, 0), (12, 2), (22, -7), (32, -6), (40, 1), (48, 0), (90, 0)]))
        R("hand_l", track(f, [(0, 0), (22, -6), (36, 0), (90, 0)]))
        R("coat_r", track(f, [(0, 0), (22, .8), (38, -.8), (50, 0), (90, 0)]))
        brutus_breathe(math.sin(2 * math.pi * f / 22) * env1(f, n), .9)
        sn = track(f, [(0, 0), (14, 0), (18, -.4), (23, 1), (32, 1.05), (40, .2), (48, 0), (90, 0)])
        R("b_head", 5 * sn - 3 * hold(f, 44, 52, 80, 90), 12 * sn, 2 * sn)
        R("b_body", -.8 * sn, 3 * sn)
        R("b_ear_n", 15 * hold(f, 14, 22, 70, 86))
        R("b_ear_f", 12 * hold(f, 14, 22, 70, 86))
        R("b_tail1", -10 * hold(f, 6, 14, 76, 88))
        R("b_tail2", -7 * hold(f, 6, 14, 76, 88))
        sc = track(f, [(0, 0), (48, 0), (53, 7), (60, -13), (66, 5), (73, -13), (80, 2), (86, 0), (90, 0)])
        lift = bump(f, 48, 56) + bump(f, 62, 69)
        R("b_leg", sc, 0, 7 * lift)
        R("b_hoof", -14 * lift)
    elif clip == "toss":
        # Santa's Sacks (owner, 2026-12-14: "he tosses the coin straight up ... his hand holding the coin then flicking it
        # with his fingers"): his fingers curl in as the fist with the coin dissolves over them; he dips, the wrist cocks
        # and the thumb loads under the coin, he drives the fist up and the thumb snaps the coin off on frame 11
        # (TOSS_AT in the game; the flicked hand from there, its thumb whipping past and settling); the arm carries on
        # up as his chin lifts to follow the coin; he holds the look a beat, then lets the hand down into his own,
        # whose fingers open out of the dissolve one after another. Brutus's nose follows the coin too.
        R("hips", 0, 0, track(f, [(0, 0), (6, -5), (11, 2), (16, 1), (24, 0), (40, 0)]))
        R("chest", track(f, [(0, 0), (6, 1.4), (11, -2), (16, -2.4), (26, -1), (34, 0), (40, 0)]),
          0, track(f, [(0, 0), (6, -3), (11, 3), (16, 2), (28, .5), (40, 0)]))
        R("head", track(f, [(0, 0), (6, 2), (11, -4.5), (15, -8.5), (24, -7.5), (31, -3), (37, .4), (40, 0)]))
        sh = track(f, [(0, 0), (6, -4), (11, 8), (14, 9), (22, 6), (30, 1.5), (40, 0)])
        R("shoulder_r", 0, 0, sh)
        R("shoulder_l", 0, 0, .35 * sh)
        R("hand_ik", 0, track(f, [(0, 0), (6, -8), (11, 6), (14, 8), (22, 6), (30, 2), (40, 0)]),
          track(f, [(0, 0), (6, -32), (10, 70), (11, 96), (13, 108), (16, 100), (22, 86), (30, 26), (36, 2), (40, 0)]))
        R("hand_r", track(f, [(0, 0), (6, 14), (10, -4), (12, -9), (16, -5), (24, -3), (32, 0), (40, 0)]))
        # the toss thumb: loads (CCW, under the coin) as he dips, and on the flick drawing starts where the loaded
        # thumb was, whips past its drawn angle and settles
        R("thumb_t", track(f, [(0, 0), (3, 0), (7, 5), (10, 9), (11, 13), (12, -9), (14, 4.5), (16, -2.2), (19, .8), (23, 0), (40, 0)]))
        # his own hand under the dissolves: curling toward a fist as the coin hand comes in, opening out after
        own = lambda g: track(g, [(0, .0), (3, .75), (22, .75), (24, .7), (30, -.18), (35, .05), (40, 0)])
        hand(own, (0, 1, 2, 3))
        thumb(track(f, [(0, 0), (3, .5), (23, .5), (29, -.15), (34, .03), (40, 0)]))
        R("fore_l", track(f, [(0, 0), (6, -3), (12, 4), (22, 1), (40, 0)]))
        g = hold(f, 4, 9, 14, 22)
        R("grip_l", -2 * g, 0, 0, 1 - .03 * g, 1 - .03 * g)
        R("coat_r", track(f, [(0, 0), (6, 1), (12, -1.4), (24, 0), (40, 0)]))
        look = track(f, [(0, 0), (9, 0), (15, 1), (26, .9), (34, 0), (40, 0)])
        R("b_head", 9 * look, 3 * look, 4 * look)
        R("b_ear_n", -6 * look)
        brutus_breathe(math.sin(2 * math.pi * f / 20) * env1(f, n), .8)
        w = hold(f, 10, 14, 28, 36)
        R("b_tail1", 14 * shake(f, 4, w))
        R("b_tail2", 8 * shake(f, 4, w, .22))
    elif clip == "toss_many":
        # (2026-12-17, owner: "a handfull of coins that he is tossing in the bag") the fist full of coins: he hefts it,
        # two little bounces as he weighs it (3-12); winds up - the fist drops and draws back toward him, the wrist
        # cocked back, a dip at the hips (12-17); then swings it up and out toward the reels and the sacks above them,
        # underhand, the wrist snapping forward, and lets go on frame TOSS_MANY_AT (21) - his hand flung open, fingers
        # spread, the index first; the arm follows through up and out, overshoots, settles; he watches them go (chin
        # up) and lets the hand down into his own. Brutus's nose follows the coins, his tail going.
        R("hips", 0, 0, track(f, [(0, 0), (5, -2.5), (8, 0), (11, -2.5), (16, -9), (20, 3), (24, 2), (32, 0), (50, 0)]))
        R("chest", track(f, [(0, 0), (6, .6), (14, 1.6), (17, 2.2), (21, -2.6), (26, -3.0), (34, -1), (42, 0), (50, 0)]),
          0, track(f, [(0, 0), (16, -4), (21, 4), (26, 3), (36, .5), (50, 0)]))
        R("head", track(f, [(0, 0), (5, 1.6), (8, 0), (11, 1.6), (16, 3.2), (21, -4.5), (26, -9), (34, -8), (42, -2),
                            (48, .3), (50, 0)]))
        sh = track(f, [(0, 0), (5, -1.5), (8, 0), (11, -1.5), (16, -6), (21, 9), (25, 10), (32, 5), (42, 1), (50, 0)])
        R("shoulder_r", 0, 0, sh)
        R("shoulder_l", 0, 0, .35 * sh)
        # the arc: a little lift as the fist closes, two hefts, the drop forward and down (the wind-up, wrist cocked
        # back), the swing up and out (fastest at the release), the follow-through past it, the settle
        hx = track(f, [(0, 0), (3, 2), (6, -3), (9, 1), (11, -2), (14, -12), (17, -16), (19, 20), (21, 60), (24, 86),
                       (27, 84), (33, 50), (41, 10), (46, -3), (50, 0)])
        hy = track(f, [(0, 0), (3, 5), (6, -16), (9, 4), (11, -14), (14, -70), (17, -100), (19, -40), (21, 40), (24, 82),
                       (27, 78), (33, 48), (41, 8), (46, -3), (50, 0)])
        R("hand_ik", 0, hx, hy)
        R("hand_r", track(f, [(0, 0), (6, 4), (9, -1), (11, 3), (14, 14), (17, 22), (19, 8), (21, -14), (24, -24),
                              (30, -14), (38, -4), (46, 1), (50, 0)]))
        # his own hand under the handful: curled toward a fist as it dissolves in, flung open at the release
        own = lambda g: track(g, [(0, 0), (3, .8), (20, .8), (21, .25), (23, -1.0), (27, -.95), (34, -.4), (42, .06),
                                  (50, 0)])
        hand(own, (0, .5, 1, 1.5), 1.1 * max(0.0, -own(f)))
        thumb(track(f, [(0, 0), (3, .5), (20, .5), (22, -.85), (28, -.7), (36, -.2), (44, 0), (50, 0)]))
        R("fore_l", track(f, [(0, 0), (6, -2), (16, -4), (21, 4), (28, 1), (40, 0), (50, 0)]))
        g = hold(f, 4, 10, 16, 24)
        R("grip_l", -2 * g, 0, 0, 1 - .03 * g, 1 - .03 * g)
        R("coat_r", track(f, [(0, 0), (16, 1), (21, -1.4), (30, 0), (50, 0)]))
        look = track(f, [(0, 0), (16, 0), (23, 1), (36, .9), (44, 0), (50, 0)])
        R("b_head", 9 * look, 3 * look, 4 * look)
        brutus_breathe(math.sin(2 * math.pi * f / 18) * env1(f, n), .9)
        w = hold(f, 20, 25, 38, 46)
        R("b_tail1", 18 * shake(f, 4.2, w))
        R("b_tail2", 10 * shake(f, 4.2, w, .22))
    elif clip == "shove":
        # Santa's Sacks: the last armfuls before a sack bursts. A crouch back, the raised hand grabbing (fingers
        # closing), then HEAVED at the sacks - the hand flung open flat, fingers spread, the chain arm swung across his
        # belly - and two more on top of it, a grab and a dip before each (armfuls leave on frames 15, 31 and 46:
        # SHOVE_AT in the game), then he straightens up; Brutus barks at every one
        push = track(f, [(0, 0), (9, -.45), (15, 1), (20, .78), (26, .68), (31, 1.02), (36, .76), (41, .68), (46, 1),
                         (52, .72), (62, -.06), (69, .02), (75, 0)])
        R("hips", 0, 0, track(f, [(0, 0), (9, -13), (15, 3), (20, -2), (26, -7), (31, 2), (36, -2), (41, -7), (46, 2),
                                  (52, -2), (62, 1), (69, 0), (75, 0)]))
        R("chest", -5.2 * push)
        R("head", track(f, [(0, 0), (9, 4.5), (15, -8), (20, -6.5), (26, -4.5), (31, -8), (36, -6), (41, -4.5), (46, -8),
                            (52, -5.5), (62, 1), (69, -.3), (75, 0)]))
        R("shoulder_r", 0, 4 * max(push, 0), 8 * push)
        R("shoulder_l", 0, 3 * max(push, 0), 6 * push)
        R("hand_ik", 0, 96 * push, 26 * push)
        R("hand_r", -30 * push)
        grab = lambda g: track(g, [(0, 0), (5, .45), (9, .95), (13, -.1), (15, -1.0), (19, -.8), (23, .35), (26, .9),
                                   (29, -.15), (31, -1.0), (35, -.8), (38, .35), (41, .9), (44, -.15), (46, -1.0),
                                   (50, -.8), (58, .18), (64, -.08), (70, 0), (75, 0)])
        hand(grab, (0, .7, 1.4, 2), .7 * max(0.0, push))
        thumb(.45 * grab(f - 1))
        R("fore_l", 28 * push)
        R("arm_l", 6 * push)
        R("hand_l", 10 * push)
        g = max(0.0, push)
        R("grip_l", -3 * g, 0, 0, 1 - .04 * g, 1 - .04 * g)
        R("belly", 0, 0, 0, 1 + .014 * max(push, 0), 1)
        R("coat_r", -2.2 * push)
        R("coat_l", 2.2 * push)
        bk = bump(f, 13, 22) + bump(f, 29, 38) + bump(f, 44, 53)
        R("b_head", 9 * bk, 7 * bk, 3 * bk)
        R("b_ear_n", 8 * bk)
        R("b_ear_f", 6 * bk)
        R("b_body", 0, 2 * bk)
        brutus_breathe(math.sin(2 * math.pi * f / 16) * env1(f, n, 10), 1.0)
        w = hold(f, 10, 16, 58, 68)
        R("b_tail1", 24 * shake(f, 4.4, w))
        R("b_tail2", 14 * shake(f, 4.4, w, .25))
    # the beckoning elbow rises and swings with the fist (2026-12-16): his upper arm points at the viewer, so a fist
    # driven up lifts the elbow in the picture rather than swinging a 317 px upper arm round the shoulder - the IK alone
    # did that (41 deg in the toss: the cuff flew 310 px off the coat). The upper arm moves with the wrist target by
    # ELBOW_LIFT, flaring out a little as the fist rises (ELBOW_FLARE: the forearm leans in toward his face, the fist
    # driven up past it); the IK turns the forearm (and a little the upper arm) for the rest.
    if "hand_ik" in P:
        _, dx, dy, _, _ = P["hand_ik"]
        R("arm_r", 0, ELBOW_LIFT[0] * dx + ELBOW_FLARE * max(0.0, dy), ELBOW_LIFT[1] * dy)
    # a head turn is shared by the neck (it bends the collar and beard) and the head
    if "head" in P:
        r, x, y, sx, sy = P["head"]
        P["neck"] = (.38 * r, .45 * x, .45 * y, 1.0, 1.0)
        P["head"] = (.62 * r, .55 * x, .55 * y, sx, sy)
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


# ------------------------------------------------------------------ faces (2026-12-17)
# Every expression channel: per face bone (or a clip bone the face also turns: Brutus's ears), (rot deg CCW, dx px
# right, dy px UP, sx, sy) about the bone's head at full weight; channels add up (charrig.js) and ease with the clips;
# "lid": how far the channel shuts the eyes (a squint), combined with a blink as 1 - (1 - a)(1 - b). Rig px: Brutus is
# mirrored in the rig, so his front (nose) is +x there.
FACE = dict(
    channels={
        # Santa: his drawing is the smug look (every face bone at rest). (At the game's size his lenses are ~12 px and
        # his mouth ~25: the moves are as big as the drawing takes without tearing - qa_rig.py --faces.)
        "s_grin": dict(who="s", bones={"s_cheek": (0, 1, 8), "s_mouth": (7, 4, 9), "s_specs": (0, 0, 2.5),
                                       "s_brow_n": (-3, 0, 3), "s_brow_f": (3, 0, 2), "s_jaw": (0, 0, -1)}),
        "s_jaw": dict(who="s", bones={"s_jaw": (0, 0, -10), "s_mouth": (0, 0, -2)}),
        "s_surprise": dict(who="s", bones={"s_brow_n": (-9, 0, 10), "s_brow_f": (9, 0, 9), "s_specs": (0, 0, 2.5),
                                           "s_cheek": (0, 0, -1)}),
        "s_scowl": dict(who="s", lid=.2, bones={"s_brow_n": (9, -3, -8), "s_brow_f": (-9, 2, -6), "s_mouth": (-5, -1, -7),
                                                 "s_cheek": (0, 0, -2), "s_specs": (0, 0, -1.5)}),
        "s_squint": dict(who="s", lid=.6, bones={"s_brow_n": (3, 0, -5), "s_brow_f": (-3, 0, -4), "s_cheek": (0, 0, 6),
                                                  "s_specs": (0, 0, 2)}),
        # Brutus: his drawing is the snarl (his face ~45 px in the game: bold moves)
        "b_happy": dict(who="b", bones={"b_brow": (9, 0, 10), "b_lip": (-2, 0, -3), "b_jaw": (-1.5, 0, -.5),
                                        "b_ear_n": (-10,), "b_ear_f": (-8,)}),
        "b_jaw": dict(who="b", bones={"b_jaw": (-6, 0, -2)}),
        "b_alert": dict(who="b", bones={"b_brow": (8, 0, 12), "b_lip": (0, 0, -1), "b_jaw": (-1, 0, -.5),
                                        "b_ear_n": (-22,), "b_ear_f": (-18,)}),
        "b_growl": dict(who="b", lid=.38, bones={"b_brow": (-7, 1, -6), "b_lip": (5, 0, 6), "b_jaw": (-2.5, 0, -1.5),
                                                  "b_ear_n": (10,), "b_ear_f": (9,)}),
    },
    # blinks at random (charrig.js, a seeded generator per face): every `every` ms, now and then twice; while shut a
    # little squeeze of the brows (and Santa's cheek) - through his tinted lenses the brows say it as much as the lids
    blink={"s": dict(every=(2500, 6000), double=.2, seed=1301, close=70, hold=45, open=115,
                     bones={"s_brow_n": (1.5, 0, -4.5), "s_brow_f": (-1.5, 0, -4), "s_cheek": (0, 0, 3),
                            "s_specs": (0, 0, .8)}),
           "b": dict(every=(2000, 5000), double=.25, seed=7703, close=60, hold=40, open=105,
                     bones={"b_brow": (0, 0, -2.5)})},
    lids={"s_lid_n": "s", "s_lid_f": "s", "b_lid_n": "b", "b_lid_f": "b"},
    # a lid shows from this closure, fully by that (a lid barely down is a smudge on the rim: not shown)
    lidfade=[.07, .3],
    post={"b_ear_n": "b", "b_ear_f": "b"},
    # the page may hold a look over whatever plays (Yeti.face(name)); the clips bring their own. Whose face, the mix
    presets={"smug": ("s", {}), "grin": ("s", {"s_grin": 1, "s_jaw": .3}),
             "laugh": ("s", {"s_grin": 1, "s_jaw": .85, "s_squint": .6}),
             "surprise": ("s", {"s_surprise": 1, "s_jaw": .4}), "scowl": ("s", {"s_scowl": 1}),
             "squint": ("s", {"s_squint": 1}),
             "snarl": ("b", {}), "happy": ("b", {"b_happy": 1, "b_jaw": .5}), "alert": ("b", {"b_alert": 1}),
             "growl": ("b", {"b_growl": 1, "b_jaw": .35})},
)


def face_curves(clip, f, n):
    """The expression channels' weights on frame f of a clip, timed to its motion."""
    w = {}
    if clip == "idle":
        g = f % n
        # a squint as he draws on the cigar (the ember flares), smug again as he blows it out the side, lips parted;
        # brows up at the glance at the reels; a cocky grin with each "come here"
        w["s_squint"] = track(g, [(0, 0), (88, 0), (98, .5), (110, .9), (128, .9), (140, .35), (150, 0), (239, 0)])
        w["s_jaw"] = .25 * hold(g, 132, 138, 160, 176)
        w["s_surprise"] = .45 * hold(g, 62, 68, 80, 88)
        w["s_grin"] = .35 * hold(g, 14, 20, 44, 54) + .35 * hold(g, 182, 188, 212, 222)
        # Brutus: the snarl (138-176) curls his lip; the head jerk (52-70) pricks him up
        w["b_growl"] = track(g, [(0, 0), (138, 0), (142, .3), (147, 1), (158, 1), (167, .3), (176, 0), (239, 0)])
        w["b_jaw"] = .3 * hold(g, 144, 148, 158, 166)
        w["b_alert"] = .5 * hold(g, 50, 54, 66, 72)
    elif clip == "anticipation":
        w["s_surprise"] = .72 + .08 * wave(f, n, 1)
        w["s_jaw"] = .15 + .05 * wave(f, n, 2, .2)
        w["b_alert"] = .95
        w["b_jaw"] = .18 + .1 * wave(f, n, 4)
    elif clip == "win":
        w["s_grin"] = track(f, [(0, 0), (6, 0), (12, 1), (44, 1), (55, 0), (60, 0)])
        w["s_jaw"] = track(f, [(0, 0), (9, 0), (13, .55), (19, .25), (28, .25), (31, .5), (35, .2), (38, .5), (42, .2),
                               (50, 0), (60, 0)])
        w["b_happy"] = hold(f, 6, 12, 46, 56)
        w["b_alert"] = .35 * hold(f, 1, 5, 7, 11)
        w["b_jaw"] = .8 * bump(f, 10, 18) + .8 * bump(f, 21, 29) + .35 * hold(f, 28, 32, 44, 52) * (.5 + .5 * math.sin(2 * math.pi * f / 7))
    elif clip == "big_win":
        laugh = hold(f, 14, 22, 88, 104)
        ho = math.sin(2 * math.pi * 5.2 * f / FPS)
        w["s_grin"] = max(laugh, .55 * hold(f, 4, 12, 100, 114))
        w["s_jaw"] = laugh * (.45 + .45 * max(0.0, ho))
        w["s_squint"] = .6 * laugh
        w["s_surprise"] = .45 * bump(f, 3, 17)
        w["b_happy"] = hold(f, 8, 16, 100, 114)
        w["b_jaw"] = .9 * (bump(f, 20, 30) + bump(f, 46, 56) + bump(f, 70, 80)) + .25 * hold(f, 84, 90, 100, 112) * (.5 + .5 * math.sin(2 * math.pi * f / 7))
    elif clip == "bonus":
        w["s_scowl"] = .6 * hold(f, 2, 10, 14, 20)
        w["s_surprise"] = hold(f, 16, 22, 96, 110)
        pump = max(bump(f, 28, 40), bump(f, 52, 64), bump(f, 76, 88))
        w["s_jaw"] = hold(f, 17, 22, 96, 108) * (.65 + .35 * pump)
        w["s_grin"] = .9 * hold(f, 100, 112, 130, 146)
        w["b_alert"] = hold(f, 10, 16, 24, 32)
        w["b_happy"] = hold(f, 26, 34, 120, 140)
        w["b_jaw"] = .9 * (bump(f, 28, 40) + bump(f, 52, 64) + bump(f, 76, 88))
    elif clip == "lose":
        w["s_scowl"] = track(f, [(0, 0), (5, 0), (10, 1), (70, 1), (86, 0), (90, 0)])
        w["s_jaw"] = .3 * hold(f, 44, 48, 56, 64)
        w["s_squint"] = .3 * hold(f, 8, 14, 60, 80)
        w["b_growl"] = hold(f, 12, 20, 74, 88)
        w["b_jaw"] = .3 * hold(f, 16, 22, 70, 84)
    elif clip == "toss":
        w["s_grin"] = .55 * hold(f, 0, 4, 10, 16)
        w["s_surprise"] = .45 * hold(f, 10, 15, 28, 36)
        w["s_jaw"] = .3 * hold(f, 10, 13, 18, 24)
        w["b_alert"] = .9 * hold(f, 8, 13, 28, 36)
    elif clip == "shove":
        w["s_scowl"] = .55 * hold(f, 4, 9, 52, 62)
        w["s_squint"] = .5 * hold(f, 4, 9, 52, 62)
        w["s_jaw"] = .6 * (bump(f, 12, 20) + bump(f, 28, 36) + bump(f, 43, 51))
        w["s_grin"] = .6 * hold(f, 56, 62, 66, 74)
        w["b_happy"] = .6 * hold(f, 8, 14, 58, 70)
        w["b_jaw"] = .8 * (bump(f, 13, 22) + bump(f, 29, 38) + bump(f, 44, 53))
    elif clip == "toss_many":
        # a cocky grin as he weighs it, effort on the wind-up, "hup!" at the release, then the big grin as they fly
        w["s_grin"] = .6 * hold(f, 2, 6, 11, 15) + hold(f, 25, 30, 40, 49)
        w["s_scowl"] = .35 * hold(f, 12, 15, 18, 21)
        w["s_squint"] = .4 * hold(f, 12, 15, 18, 22) + .4 * hold(f, 26, 30, 38, 46)
        w["s_jaw"] = .6 * hold(f, 19, 21, 24, 29)
        w["s_surprise"] = .35 * hold(f, 19, 21, 24, 30)
        w["b_alert"] = .8 * hold(f, 14, 18, 24, 30)
        w["b_happy"] = hold(f, 24, 30, 40, 49)
        w["b_jaw"] = .5 * hold(f, 28, 31, 40, 46) * (.5 + .5 * math.sin(2 * math.pi * f / 7))
    return w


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
    clips = {}
    for clip, (n, loop) in R["clips"].items():
        frames = n if loop else n + 1
        rows = [face_curves(clip, f, n) for f in range(frames)]
        tr = []
        for ch in chans:
            v = [max(0.0, round(r.get(ch, 0.0), 4)) for r in rows]     # (no channel goes below its rest)
            if loop:
                v.append(v[0])                  # the loop's seam: the key at n is frame 0's
            tr.append([] if max(abs(x) for x in v) < 1e-3 else simplify(v))
        clips[clip] = tr
    blink = []
    for who, B in FACE["blink"].items():
        blink.append(dict(who=whos.index(who), every=list(B["every"]), double=B["double"], seed=B["seed"],
                          close=B["close"], hold=B["hold"], open=B["open"], d=deltas(B["bones"])))
    return dict(first=len(clip_names), lidfade=FACE["lidfade"], drive=drive, names=dname, who=whos, channels=chans,
                chwho=[whos.index(FACE["channels"][c]["who"]) for c in chans],
                lid=[FACE["channels"][c].get("lid", 0.0) for c in chans],
                d=[deltas(FACE["channels"][c]["bones"]) for c in chans], lids=lids, groups=groups,
                gwho=[whos.index(g[0]) for g in groups], blink=blink, clips=clips,
                presets={k: [whos.index(w), m] for k, (w, m) in FACE["presets"].items()})
EMITS = {"santa": {"idle": [[14, "wisp"], [70, "wisp"], [136, "exhale"], [204, "wisp"]], "anticipation": [[20, "wisp"]],
                   "win": [[30, "wisp"]], "big_win": [[20, "laugh"], [46, "laugh"], [96, "wisp"]],
                   "bonus": [[24, "laugh"], [114, "exhale"]], "lose": [[50, "exhale"]], "toss": [], "shove": [],
                   "toss_many": [[34, "laugh"]]},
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


def piece_texture(rig_name, tex, src, mirror):
    """The picture a piece is drawn from (the packer reads parts_rig/<tex>.png): Brutus's are mirrored."""
    char, sub, piece = src
    from_dir = os.path.join(CHARS, char, sub)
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


def build_part(R, rig_name, arm_ob, idx, part):
    src_char = part["src"][0]
    brutus = src_char == "brutus"
    tex, weights, cell = part["tex"], part["w"], part.get("cell") or CELL
    img, box, px, w, h = piece_texture(rig_name, tex, part["src"], brutus)
    bx, by, bw, bh = box
    if brutus:                                  # box in the rig's canvas: mirrored about Brutus's width, scaled, placed
        x0, y0 = bt(bx + bw, by)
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
            ws = stack_weights(src_char, weights, x, y)
            top = sorted(ws.values(), reverse=True)
            if len(top) > 4 and top[4] > WSTAT["dropped"]:
                WSTAT["dropped"], WSTAT["where"] = top[4], (tex, round(x), round(y))
            for b, wv in ws.items():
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
    frames = n if loop else n + 1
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


def simulate_springs(arm_ob, R, frames, loop, clip):
    """Secondary motion: each spring bone a damped oscillator on top of its keyed pose - a pendulum (turns) driven by
    its pivot's acceleration and its parent's turn, or a bounce ("y": moves up and down) driven by its pivot's vertical
    acceleration - read back from the evaluated pose (IK and every spring above it in the chain included), one bone at
    a time down the hierarchy, and written back into its curves. 4 substeps a frame."""
    if not R["springs"]:
        return
    sc = bpy.context.scene
    act = arm_ob.animation_data.action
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
            rot = np.array([math.radians(KEYED[i].get(b, ZERO)[0]) + out[i] for i in range(n)])
            _fcurve(act, base + "rotation_euler", 2, rot, b)
        o = np.array(out) * (1 if ymode else 57.2958)
        # jitter: the largest frame-to-frame change of the spring's own velocity (deg or px per frame^2)
        j2 = np.abs(np.diff(o, 2)).max() if n > 3 else 0.0
        SPRING_STAT.setdefault(b, []).append((clip, float(np.abs(o).max()), float(j2)))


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


def as_part(p):
    """A part spec: a dict (v3) or the v1/v2 tuple (tex, char, piece, weights) read from <char>/parts/."""
    if isinstance(p, dict):
        return p
    tex, char, piece, w = p
    return dict(tex=tex, src=(char, "parts", piece), w=w, cell=CELL, face=None)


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
        ob, box = build_part(R, rig_name, arm_ob, i, part)
        parts.append((part["tex"], ob, box))
    print(f"MESH built in {time.time() - t_start:.1f} s; the most weight a 4-bone vertex lost: {WSTAT['dropped']:.3f} at "
          f"{WSTAT['where']}", flush=True)
    camera(R)
    # export only the bones something hangs on: a vertex weight, an fx point or a contact spot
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
    fb = set(R.get("face_bones", []))
    fnames = [b[0] for b in R["bones"] if b[0] in used and b[0] in fb]
    names = [b[0] for b in R["bones"] if b[0] in used and b[0] not in fb]     # the clips' bones
    geo = bytearray()
    recs = [mesh_record(R, ob, tex, box, names + fnames, geo) for tex, ob, box in parts]
    face = face_export(R, names, fnames) if fnames else None
    for rec, part in zip(recs, R["parts"]):     # a swapped drawing: shown only on the frames whose face it is
        if part.get("face"):
            rec["face"] = part["face"]
        if face and part["tex"] in R.get("face_pieces", {}):
            rec["fv"] = face["groups"].index(R["face_pieces"][part["tex"]])
    open(os.path.join(dst, "geo.bin"), "wb").write(bytes(geo))
    for _, ob, _ in parts:                      # the meshes need not evaluate while the springs are simulated
        ob.hide_viewport = True
    old = json.load(open(os.path.join(dst, "rig.json"))) if only and os.path.exists(os.path.join(dst, "rig.json")) else None
    clips = {}
    shots = []
    faces = R.get("faces", ["neutral"])
    for clip, (n, loop) in R["clips"].items():
        if only and clip not in only and old and clip in old["clips"] and old["bones"] == names:
            clips[clip] = old["clips"][clip]
            continue
        t0 = time.time()
        frames = key_clip(arm_ob, R, rig_name, clip, n, loop)
        simulate_springs(arm_ob, R, frames, loop, clip)
        err = export_clip(arm_ob, R, frames, dst, clip, names)
        fm = [santa_face(clip, f) if rig_name == "santa" else ("neutral", None) for f in range(frames)]
        clips[clip] = {"frames": frames, "loop": loop, "face": [faces.index(a) for a, _ in fm],
                       "fx": [[] for _ in range(frames)],
                       "ember": [ember(clip, f, n) for f in range(frames)], "emit": EMITS[rig_name].get(clip, [])}
        if any(m for _, m in fm):               # a face laid over the shown one, at an alpha (charrig.js: a dissolve)
            clips[clip]["mix"] = [[faces.index(m[0]), m[1]] if m else None for _, m in fm]
        if clip in R.get("release", {}):
            clips[clip]["release"] = R["release"][clip]
        print(f"CLIP {clip:13s} frames {frames:3d}  int16 error <= {err:.3f} px  ({time.time() - t0:.1f} s)", flush=True)
        if "render" in stages:
            for _, ob, _ in parts:
                ob.hide_viewport = False
            step = max(1, frames // 6)
            shots += render_qa(arm_ob, clip, frames, qa_dir, list(range(0, frames, step))[:6])
            for _, ob, _ in parts:
                ob.hide_viewport = True
    for b, rows in SPRING_STAT.items():
        print(f"  spring {b:10s} " + "  ".join(f"{c}:{pk:5.1f}/{j:4.2f}" for c, pk, j in rows), flush=True)
    W, H = R["art"]
    meta = {"version": 3, "generator": "tools/slayride/chars/char_rig.py (Blender 4.2)", "fps": FPS, "art": [W, H],
            "cx": W / 2, "ground_y": R["ground"], "top_y": R["top"], "rest_height": R["ground"] - R["top"],
            "bones": names, "parts": recs, "faces": faces, "fx": [], "fx_add": ["ember"],
            "fx_px": dict(R["live_fx"]), "live_fx": list(R["live_fx"]), "shadow_tint": 0x2a0c14,
            "points": {k: {"bone": b, "at": list(at)} for k, (b, at) in R["points"].items()},
            "idle": {"rate": 1.0, "cut": 8}, "hold": [c for c in ("anticipation", "play") if c in R["clips"]],
            "cut": {"anticipation": 12, "*": 8}, "clips_q": [QA, QT], "clips": clips}
    if R.get("contact"):
        meta["contact"] = R["contact"]
    if R.get("smoke"):
        meta["smoke"] = R["smoke"]
    if face:
        meta["face"] = face
    json.dump(meta, open(os.path.join(dst, "rig.json"), "w"), separators=(",", ":"))
    for _, ob, _ in parts:
        ob.hide_viewport = False
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(base, "rig_build", rig_name + "_rig.blend"))
    if shots:
        json.dump(shots, open(os.path.join(qa_dir, "shots.json"), "w"))
    verts = sum(r["verts"] for r in recs)
    tris = sum(r["tris"] for r in recs)
    print("EXPORT", dst, "bones", len(names), "of", len(R["bones"]), "parts", len(recs), "verts", verts, "tris", tris,
          "geo", len(geo), f"({time.time() - t_start:.0f} s)", flush=True)
    for r in recs:
        print(f"  part {r['name']:13s} verts {r['verts']:5d} tris {r['tris']:5d}", flush=True)


main()
