"""Santa and Brutus, rig v4 (rework 2026-12-22): what char_rig.py builds for "santa" - bones, layers, weights, the slots
that swap drawings, springs, points - and every act they play (santa_acts.py).

v4 against v3: Santa's head, both forearms and Brutus's head are SLOTS now, each with several drawings of the same man
(cut_acts.py), and five whole-body key drawings (the slot "fig") carry the big moments; Brutus is built where he stands
(the page no longer moves him); the chain runs from Santa's fist to his collar; clips belong to TRACKS - his body, his
head, Brutus - that charrig.js plays side by side, so his eyes follow the game while his body does something else.
In the rig +x is toward the reels (the page mirrors it)."""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hands as HN  # noqa: E402
CHARS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "art", "slayride", "chars")
Y = lambda a, b: ("y", a, b)
ONE = ("y", -4000, -3999)
_load = lambda *p: json.load(open(os.path.join(CHARS, *p))) if os.path.exists(os.path.join(CHARS, *p)) else {}
ACT = _load("santa", "parts_act", "parts.json").get("parts", {})
BACT = _load("brutus", "parts_act", "parts.json").get("parts", {})
_HAND = _load("santa", "parts_v3", "parts.json")

SLOTS = {"fig": ["main", "lean", "laugh", "rain", "rodeo", "whip"],
         "head": ["away", "look", "front", "peer", "laugh", "blow", "roar"],
         "hand": ["own", "hold", "flick", "many", "belly", "watch", "point", "light", "rope", "cigar", "open", "fist",
                  "coin", "mug", "list"],
         "arml": ["hang", "pull"],
         "bhead": ["scowl", "bellow", "glance", "shake", "smug"]}
FIG_SKIPS_BRUTUS = ["rodeo"]              # the drawing has him in it


def at(piece, x, y, turned=False):         # a point of a source sheet -> art px, through the piece's placing
    """x, y as the sheet was drawn; turned: on the drawing hands.py made of it (over about its cuff, a finger added...)."""
    m = ACT[piece]["m"]
    if not turned:
        x = HN.flip_pt(piece, x)
    X, Y_ = m[0][0] * x + m[0][1] * y + m[0][2], m[1][0] * x + m[1][1] * y + m[1][2]
    X, Y_ = HN.taper(ACT[piece].get("taper"), X, Y_)
    return (float(X), float(Y_))


OWN_T = ACT.get("own_fore_r", {}).get("taper")
HELD_T = ACT.get("a_hold", {}).get("taper")


def held(x, y):                            # the same for the hands with coins (hold, flick, many): their own scale
    X, Y_ = HN.taper(HELD_T, x, y)
    return (float(X), float(Y_))


def pull(x, y):                            # the same for the leash arm bent across (its bones as first drawn, art px)
    X, Y_ = HN.taper(ACT.get("l_pull", {}).get("taper"), x, y)
    return (float(X), float(Y_))


def own(x, y):                             # a point of the master's own raised hand -> where it is with that hand at its size
    X, Y_ = HN.taper(OWN_T, x, y)
    return (float(X), float(Y_))


BS, BOX, BOY = .58, -25.9, 954             # Brutus's own master px -> the rig: standing at Santa's far side, nose outward


def bt(x, y):
    return (BOX + x * BS, BOY + y * BS)


def bt_inv(x, y):
    return ((x - BOX) / BS, (y - BOY) / BS)


# ------------------------------------------------------------------ bones
FINGERS = ("f_index", "f_middle", "f_ring", "f_pinky")
FJ = {f: [tuple(p) for p in _HAND.get("fingers", {}).get(f, [(0, 0)] * 4)] for f in FINGERS}      # as drawn: the weights (char_rig.py
TJ = [tuple(p) for p in _HAND.get("thumb", [(0, 0)] * 3)]                                         # "drawn"); the bones go through own()
ELBOW = (868, 596)
# the forearm drawings: wrist and the middle of the hand (sheet px)
ARMS = {"point": ((1245, 745), (1240, 620)), "light": ((770, 250), (800, 120)), "rope": ((1270, 235), (1290, 110)),
        "cigar": ((225, 780), (290, 600)), "open": ((740, 770), (760, 640)), "fist": ((1245, 745), (1240, 620)),
        "belly": ((310, 225), (150, 270)), "watch": ((760, 190), (690, 90)), "mug": ((1190, 235), (1230, 150)),
        "list": ((160, 615), (250, 520)), "coin": ((1260, 725), (1330, 560))}


# where each hand lies as drawn: degrees round the elbow, counted from the reels up (the resting hand on his gut: 187)
HAND_NOW = {a: math.degrees(math.atan2(ELBOW[1] - at("a_" + a, *h)[1], at("a_" + a, *h)[0] - ELBOW[0])) for a, (w, h) in ARMS.items()} if ACT else {}
# ... and where the acts know it to lie: they were written for the drawings as first made. One that has been turned over since
# (hands.py) is leaned back by the difference in every act (santa_acts.pose), so its hand still goes where the act sends it
HAND_DIR = {"point": 10.0, "light": 78.0, "rope": 94.0, "cigar": 75.0, "open": 81.0, "fist": 92.0, "belly": -173.0, "watch": 125.0, "mug": 78.0, "list": 67.0, "coin": 76.0, "own": 93.0}
LEAN = {a: HAND_DIR[a] - ((v + 180) % 360 - 180) for a, v in HAND_NOW.items() if a not in ("belly", "watch", "open", "fist", "list")}      # (the parchment hangs straight)


def _seg_len(a, b, c):
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy) or 1.0
    return ((c[0] - a[0]) * ux + (c[1] - a[1]) * uy) / n


def finger_bones():
    out = []
    for f in FINGERS:
        j = FJ[f]
        j = [own(*p) for p in j]
        out += [(f + "1", j[0], j[1], "hand_r"), (f + "2", j[1], j[2], f + "1"), (f + "3", j[2], j[3], f + "2")]
    return out


def arm_bones():
    out = []
    for a, (w, h) in ARMS.items():
        W, H = at("a_" + a, *w), at("a_" + a, *h)
        out += [(a + "_f", ELBOW, W, "arm_r"), (a + "_h", W, H, a + "_f")]
    A = lambda p, *q: [at(p, *v) for v in q]
    a, b = A("a_light", (830, 76), (830, 12)); out.append(("flame", a, b, "light_h"))
    A = lambda p, *q: [at(p, *v, turned=True) for v in q]
    dx, dy = 2 * HN.FLIP["a_rope"] - 1332 - 1192, 108 - 158             # the loose end, moved to his thumb's side
    a, b, c = A("a_rope", (1190 + dx, 145 + dy), (1112 + dx, 250 + dy), (1085 + dx, 350 + dy))
    out += [("rope_t1", a, b, "rope_h"), ("rope_t2", b, c, "rope_t1")]
    dx, dy = HN.CORD_AT[0] - 1345, HN.CORD_AT[1] - 108
    a, b = A("a_rope", (1340 + dx, 95 + dy), (1505 + dx, 175 + dy)); out.append(("rope_e", a, b, "rope_h"))
    A = lambda p, *q: [at(p, *v) for v in q]
    a, b, c, d = A("a_list", (322, 585), (322, 720), (322, 850), (345, 985))
    out += [("list1", a, b, "list_h"), ("list2", b, c, "list1"), ("list3", c, d, "list2")]
    a, b = A("a_mug", (1400, 96), (1400, 40)); out.append(("nog", a, b, "mug_h"))
    return out


# the whole-body drawings: their own small skeletons (sheet px), weighted by Blender's bone heat. name: (from, to, parent)
POSES = {
    "lean": ("p_lean", dict(
        root=((510, 1016), (510, 900), None), hips=((370, 760), (430, 640), "root"), chest=((430, 640), (600, 330), "hips"),
        belly=((400, 520), (500, 620), "hips"), head=((740, 380), (830, 120), "chest"), beard=((760, 310), (730, 440), "head"),
        hat=((690, 140), (610, 190), "head"), pom=((590, 200), (570, 240), "hat"), cig=((900, 335), (970, 350), "head"),
        al_u=((330, 60), (240, 170), "chest"), al_f=((225, 190), (120, 370), "al_u"), lk=((110, 440), (120, 560), "al_f"),
        ar_u=((900, 440), (900, 520), "chest"), ar_f=((890, 540), (830, 680), "root"), med=((640, 470), (645, 620), "chest"),
        coat=((130, 640), (60, 900), "hips"), leg_l=((250, 800), (170, 880), "root"), foot_l=((130, 920), (110, 1010), "root"),
        leg_r=((690, 760), (740, 840), "root"), foot_r=((760, 880), (840, 990), "root"))),
    "laugh": ("p_laugh", dict(
        root=((480, 1525), (480, 1400), None), hips=((560, 1040), (520, 880), "root"), belly=((600, 640), (860, 640), "hips"),
        chest=((500, 860), (330, 400), "hips"), head=((310, 330), (290, 90), "chest"), beard=((480, 260), (660, 320), "head"),
        hat=((160, 150), (80, 270), "head"), pom=((65, 330), (60, 420), "hat"), cig=((440, 200), (520, 160), "head"),
        med=((640, 335), (840, 430), "chest"), al_u=((160, 430), (160, 660), "chest"), al_f=((200, 690), (400, 690), "al_u"),
        al_h=((420, 690), (610, 720), "al_f"), ar_f=((960, 560), (930, 680), "belly"), ar_h=((900, 640), (830, 620), "ar_f"),
        coat=((220, 900), (70, 1160), "hips"), leg_l=((330, 1120), (180, 1300), "root"), foot_l=((180, 1330), (120, 1500), "root"),
        leg_r=((760, 1100), (720, 1290), "root"), foot_r=((720, 1330), (800, 1500), "root"))),
    "rain": ("p_rain", dict(
        root=((490, 1016), (490, 900), None), hips=((470, 780), (465, 690), "root"), belly=((465, 560), (465, 640), "hips"),
        chest=((465, 640), (470, 330), "hips"), head=((490, 300), (520, 130), "chest"), beard=((440, 240), (440, 340), "head"),
        hat=((560, 110), (690, 90), "head"), pom=((715, 85), (740, 60), "hat"), cig=((470, 215), (420, 190), "head"),
        al_u=((330, 330), (190, 250), "chest"), al_f=((180, 230), (140, 150), "al_u"), al_h=((125, 140), (90, 50), "al_f"),
        ar_u=((630, 330), (780, 250), "chest"), ar_f=((800, 230), (850, 170), "ar_u"), ar_h=((870, 140), (910, 50), "ar_f"),
        med=((340, 360), (340, 470), "chest"), cl1=((290, 480), (130, 480), "chest"), cl2=((90, 500), (50, 720), "cl1"),
        cr1=((610, 480), (780, 480), "chest"), cr2=((860, 480), (930, 720), "cr1"),
        leg_l=((330, 740), (160, 850), "root"), foot_l=((140, 890), (130, 1000), "root"),
        leg_r=((640, 740), (790, 850), "root"), foot_r=((810, 890), (840, 1000), "root"))),
    "rodeo": ("p_rodeo", dict(
        root=((400, 1016), (400, 900), None), hips=((300, 780), (450, 700), "root"), bch=((460, 690), (650, 520), "hips"),
        bnk=((660, 500), (655, 340), "bch"), bhd=((650, 260), (770, 210), "bnk"), ant_n=((590, 170), (520, 50), "bhd"),
        ant_f=((680, 160), (850, 90), "bhd"), fl_a=((740, 560), (870, 420), "bch"), fl_b=((880, 420), (970, 540), "fl_a"),
        fn_a=((600, 560), (740, 600), "bch"), fn_b=((745, 620), (750, 700), "fn_a"), hn=((240, 800), (180, 900), "root"),
        hn_f=((170, 920), (160, 1000), "root"), hf=((500, 800), (480, 880), "root"), hf_f=((500, 900), (600, 1000), "root"),
        tail=((250, 700), (190, 660), "hips"), sh=((430, 530), (400, 450), "hips"), sc=((390, 440), (340, 300), "sh"),
        head=((325, 280), (290, 160), "sc"), beard=((330, 255), (370, 330), "head"), cig=((370, 215), (400, 205), "head"),
        ha_u=((210, 300), (130, 260), "sc"), ha_f=((115, 240), (75, 120), "ha_u"), hat=((90, 105), (180, 50), "ha_f"),
        pom=((210, 45), (255, 40), "hat"), rein=((450, 300), (480, 370), "sc"), chain=((510, 375), (730, 420), "bnk"),
        bell=((750, 430), (755, 490), "bnk"), coat=((200, 420), (70, 420), "sc"), coat2=((50, 460), (100, 640), "coat"),
        leg=((430, 540), (430, 640), "sh"), boot=((460, 640), (540, 710), "leg"), med=((390, 340), (385, 410), "sc"))),
    "whip": ("p_whip", dict(
        root=((520, 1012), (520, 900), None), hips=((470, 720), (480, 610), "root"), chest=((480, 610), (490, 380), "hips"),
        belly=((480, 560), (500, 640), "hips"), head=((530, 350), (560, 150), "chest"), beard=((470, 320), (480, 430), "head"),
        hat=((430, 140), (310, 190), "head"), pom=((270, 180), (225, 190), "hat"), cig=((640, 265), (710, 260), "head"),
        ar_u=((690, 420), (790, 340), "chest"), ar_f=((830, 320), (890, 230), "ar_u"), ar_h=((890, 226), (905, 160), "ar_f"),
        lk=((925, 126), (975, 66), "ar_h"), al_u=((330, 330), (230, 340), "chest"), al_f=((190, 355), (120, 370), "al_u"),
        al_h=((110, 370), (45, 370), "al_f"), med=((510, 450), (510, 550), "chest"), coat=((270, 530), (110, 620), "chest"),
        coat2=((85, 650), (60, 750), "coat"), leg_r=((640, 660), (830, 640), "root"), shin_r=((830, 700), (830, 830), "root"),
        foot_r=((830, 870), (870, 980), "root"), leg_l=((400, 740), (170, 840), "root"), foot_l=((100, 880), (60, 960), "root"))),
}


# bone heat gives a drawing's parts to whichever bone is nearest: his raised hands in "rain" had their thumbs tied to the hat's
# pom-pom beside them, and it tore them. Inside these boxes (sheet px) only the arm's own bones may hold: (drawing, box, bones, to)
HEAT_ONLY = [("rain", (792, -20, 1060, 160), ("ar_u", "ar_f", "ar_h"), "ar_h"), ("rain", (-40, -20, 205, 165), ("al_u", "al_f", "al_h"), "al_h"),
             ("whip", (838, -20, 1060, 262), ("ar_u", "ar_f", "ar_h", "lk"), "ar_h")]


def pose_bones():
    out = []
    for p, (piece, B) in POSES.items():
        for n, (a, b, par) in B.items():
            out.append((f"{p}_{n}", at(piece, *a), at(piece, *b), f"{p}_{par}" if par else None))
    # the chain he cracks: links on eight bones, from his fist's stub out toward the reels
    x, y = at("p_whip", 975 + HN.WHIP_CHAIN[0], 45 + HN.WHIP_CHAIN[1])
    par = "whip_lk"
    for i in range(8):
        a, b = (x + i * WH, y - i * 6), (x + (i + 1) * WH, y - (i + 1) * 6)
        out.append((f"wc{i + 1}", a, b, par)); par = f"wc{i + 1}"
    return out


COIN_AT = (held(*HN.COIN_SITS)[0], held(*HN.COIN_SITS)[1] - .315 * HN.COIN)          # the coin's middle as it lies on his thumb
WH = HN.WHIP_LINK                           # the whip chain's bone length, art px

BONES = [
    ("root", (512, 1525), (512, 1420), None),
    ("hips", (512, 960), (512, 830), "root"),
    ("belly", (452, 720), (452, 600), "hips"),
    ("chest", (512, 820), (512, 430), "hips"),
    ("neck", (540, 440), (540, 335), "chest"),
    ("head", (540, 335), (565, 120), "neck"),
    ("beard", (520, 270), (480, 470), "head"),
    ("hat", (610, 40), (730, 132), "head"),
    ("pompom", (748, 140), (768, 240), "hat"),
    ("beard2", (560, 315), (570, 462), "head"),
    ("hat2", (462, 62), (366, 170), "head"),
    ("pom2", (354, 212), (350, 268), "hat2"),
    ("cig2", (640, 262), (716, 284), "head"),
    ("shoulder_l", (330, 420), (200, 340), "chest"),
    ("arm_l", (200, 340), (104, 600), "shoulder_l"),
    ("fore_l", (104, 600), (82, 872), "arm_l"),
    ("hand_l", (82, 872), (66, 990), "fore_l"),
    ("grip_l", (100, 908), (40, 968), "hand_l"),
    ("chain_l1", (64, 995), (52, 1095), "hand_l"),
    ("chain_l2", (52, 1095), (40, 1195), "chain_l1"),
    ("chain_l3", (40, 1195), (30, 1300), "chain_l2"),
    ("pull_f", (96, 650), pull(290, 672), "arm_l"),
    ("pull_h", pull(290, 672), pull(420, 640), "pull_f"),
    ("pull_c1", pull(372, 760), pull(376, 930), "pull_h"),
    ("pull_c2", pull(376, 930), pull(374, 1110), "pull_c1"),
    ("pull_c3", pull(374, 1110), pull(374, 1310), "pull_c2"),
    ("shoulder_r", (600, 420), (700, 340), "chest"),
    ("arm_r", (700, 340), (856, 616), "shoulder_r"),
    ("fore_r", (856, 616), held(849, 447), "arm_r"),
    ("hand_r", held(849, 447), held(852, 250), "fore_r"),
] + finger_bones() + [
    ("thumb1", own(*TJ[0]), own(*TJ[1]), "hand_r"),
    ("thumb2", own(*TJ[1]), own(*TJ[2]), "thumb1"),
    ("thumb_t", held(924, 364), held(924, 300), "hand_r"),
    ("tcoin", COIN_AT, (COIN_AT[0], COIN_AT[1] - 40), "thumb_t"),          # the coin on it, a piece of its own: it hops, and it leaves
    ("ting", held(925, 254), held(945, 225), "thumb_t"),                     # the snap's drawn ticks
    ("coat_l", (236, 700), (170, 1300), "hips"),
    ("coat_r", (690, 600), (880, 1290), "hips"),
] + arm_bones() + pose_bones() + [
    # Brutus: the hooves are planted (their bones hang off his root); the body rides over them, his legs rubber between
    ("b_root", bt(1000, 1000), bt(1000, 900), None),
    ("b_rear", bt(1190, 700), bt(900, 640), "b_root"),
    ("b_body", bt(1000, 700), bt(560, 560), "b_rear"),
    ("b_chest", bt(450, 650), bt(450, 520), "b_body"),
    ("b_neck", bt(560, 560), bt(480, 460), "b_body"),
    ("b_head", bt(500, 450), bt(300, 330), "b_neck"),
    ("b_ant", bt(468, 280), bt(468, 60), "b_head"),
    ("b_ear_n", bt(286, 352), bt(244, 300), "b_head"),
    ("b_ear_f", bt(596, 318), bt(645, 266), "b_head"),
    ("b_f1", bt(280, 900), bt(270, 990), "b_root"),
    ("b_f2", bt(690, 900), bt(690, 990), "b_root"),
    ("b_tail1", bt(1150, 478), bt(1200, 420), "b_body"),
    ("b_tail2", bt(1200, 420), bt(1250, 370), "b_tail1"),
    ("b_bell", bt(478, 600), bt(478, 740), "b_neck"),
    # the face bones of the drawn "away" head and of Brutus's own: set by charrig.js, never keyed
    ("s_specs", (519, 158), (519, 140), "head"),
    ("s_brow_n", (558, 130), (586, 114), "head"),
    ("s_brow_f", (480, 151), (456, 142), "head"),
    ("s_cheek", (588, 198), (588, 178), "head"),
    ("s_mouth", (572, 225), (582, 218), "head"),
    ("s_jaw", (505, 236), (560, 240), "head"),
    ("b_brow", bt(400, 318), bt(400, 290), "b_head"),
    ("b_lip", bt(400, 425), bt(400, 400), "b_head"),
    ("b_jaw", bt(452, 500), bt(300, 500), "b_head"),
]
_FS, _FB = _load("santa", "parts_face", "parts.json"), _load("brutus", "parts_face", "parts.json")
GEO_S, GEO_B = _FS.get("geo", {}), _FB.get("geo", {})
LENS = {k: GEO_S.get("lens_" + k, {"c": [0, 0], "r": 1, "H": 1, "top": [[0, 0], [1, 0]]}) for k in ("n", "f")}
EYE = {k: GEO_B.get("eye_" + k, {"H": 1, "top": [[0, 0], [1, 0]], "box": [0, 0, 1, 1]}) for k in ("n", "f")}
BONES += [("s_lid_n", tuple(LENS["n"]["c"]), (LENS["n"]["c"][0], LENS["n"]["c"][1] - 15), "s_specs"),
          ("s_lid_f", tuple(LENS["f"]["c"]), (LENS["f"]["c"][0], LENS["f"]["c"][1] - 15), "s_specs"),
          ("b_lid_n", bt(430, 345), bt(430, 320), "b_head"), ("b_lid_f", bt(316, 356), bt(316, 336), "b_head")]
FACE_BONES = ["s_specs", "s_brow_n", "s_brow_f", "s_cheek", "s_mouth", "s_jaw", "s_lid_n", "s_lid_f",
              "b_brow", "b_lip", "b_jaw", "b_lid_n", "b_lid_f"]

# which track a bone belongs to: his head's own bones, Brutus's, everything else is his body
HEAD_BONES = ["neck", "head", "beard", "hat", "pompom", "beard2", "hat2", "pom2", "cig2"]


def track_of(b):
    return "head" if b in HEAD_BONES else "brutus" if b.startswith("b_") else "santa"


# ------------------------------------------------------------------ weights (inline fields: char_rig.py field_at)
W_BODY = ("stack", "chest", [("hips", Y(780, 860)), ("root", Y(1200, 1316)), ("coat_l", "coat_l"), ("coat_r", "coat_r"),
                             ("belly", "belly"), ("shoulder_l", "shoulder_l"), ("shoulder_r", "shoulder_r"),
                             ("arm_l", "arm_l"), ("arm_r", "arm_r_coat"), ("arm_r", ("poly", [(700, 420), (800, 400), (880, 520), (850, 700), (770, 720), (720, 560)], 46)),
                             ("neck", ("k", .55, ("mul", Y(400, 250), ("ax", (330, 300), (420, 300), 0, 60)))) ])
W_AWAY = ("stack", "head", [("beard", "beard"), ("hat", "hat"), ("pompom", "pompom")])


def w_head(name, pom, hat, beard_y, cig):
    """One of the turned heads: pom (its pom-pom's middle), hat (a point on the fold it hangs from), the beard's y range,
    the cigar's root and tip (or None) - sheet px."""
    A = lambda p: at("h_" + name, *p)
    px, py = A(pom)
    hx, hy = A(hat)
    ov = [("beard2", Y(at("h_" + name, 0, beard_y[0])[1], at("h_" + name, 0, beard_y[1])[1])),
          ("hat2", ("mul", ("ax", (hx, hy), (px, py), -34, 60), ("ax", (hx + 70, hy), (hx - 60, hy + 46), 26, 96))),
          ("pom2", ("disc", (px, py), 40, 78))]
    if cig:
        a, b = A(cig[0]), A(cig[1])
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        w = 21
        box = [(a[0] - uy * w, a[1] + ux * w), (b[0] + ux * 26 - uy * w, b[1] + uy * 26 + ux * w),
               (b[0] + ux * 26 + uy * w, b[1] + uy * 26 - ux * w), (a[0] + uy * w, a[1] - ux * w)]
        ov.append(("cig2", ("mul", ("poly", box, 5), ("ax", a, b, 2, 26))))
    return ("stack", "head", ov)


HEADS = {"look": ((78, 248), (180, 70), (330, 470), ((392, 264), (462, 282))),
         "front": ((588, 248), (680, 70), (340, 470), ((838, 268), (888, 298))),
         "peer": ((1092, 232), (1200, 70), (350, 470), ((1410, 305), (1452, 334))),
         "laugh": ((56, 637), (170, 540), (820, 985), ((400, 728), (458, 712))),
         "blow": ((570, 740), (690, 540), (850, 985), None),
         "roar": ((1075, 738), (1190, 540), (880, 990), ((1400, 790), (1452, 808)))}
FCURL = {1: (6.0, 2.0, .02, .01), 2: (12.0, 5.0, .09, .04), 3: (14.0, 6.0, .10, .05)}


def finger_weights(f):
    m, p, d, t = FJ[f]
    lp, ld = _seg_len(m, t, p), _seg_len(m, t, d)
    return ("stack", f + "1", [(f + "2", ("ax", m, t, lp - 8, lp + 8)), (f + "3", ("ax", m, t, ld - 7, ld + 7)),
                               ("@fore_r", ("ax", m, t, 16, -6))])


WRIST = ("ax", (849, 447), (829, 349), -8, 16)
W_CUFF_R = ("stack", "arm_r", [])
W_ARM_L = ("stack", "arm_l", [("fore_l", Y(566, 650)), ("hand_l", Y(856, 900)), ("grip_l", "grip_l"), ("@body", Y(520, 380))])
W_CHAIN = ("stack", "hand_l", [("chain_l1", Y(1000, 1016)), ("chain_l2", Y(1088, 1104)), ("chain_l3", Y(1186, 1204))])
W_FORE_R = ("stack", "fore_r", [("hand_r", WRIST), ("thumb1", ("mul", "thumb", ("ax", TJ[0], TJ[2], 2, 24))),
                                ("thumb2", ("mul", "thumb", ("ax", TJ[0], TJ[2], 54, 86))), ("@cuff_r", Y(548, 614))])
W_HOLD = ("stack", "fore_r", [("hand_r", WRIST), ("thumb_t", ("mul", ("poly", [(846, 258), (940, 258), (946, 300), (944, 350), (928, 372),
                                                                                  (896, 352), (872, 326), (846, 312)], 5), ("dist", (930, 366), 12, 40))),
                              ("@cuff_r", Y(548, 614))])
W_FLICK = ("stack", "fore_r", [("hand_r", WRIST), ("thumb_t", ("mul", ("poly", [(900, 300), (912, 262), (936, 246), (972, 204), (1004, 214),
                                                                                   (1000, 262), (962, 296), (950, 340), (932, 374), (906, 360)], 5), ("dist", (920, 372), 12, 40))),
                               ("@cuff_r", Y(548, 614))])
W_MANY = ("stack", "fore_r", [("hand_r", WRIST), ("@cuff_r", Y(548, 614))])


def w_arm(a):
    """A forearm drawing with its own cuff: the sleeve on the upper arm, the cuff turning half way, forearm, wrist."""
    W, H = at("a_" + a, *ARMS[a][0]), at("a_" + a, *ARMS[a][1])
    ov = [(a + "_f", ("ax", ELBOW, W, -50, 64)), (a + "_h", ("ax", W, H, -16, 18))]
    P = lambda *q: [at("a_" + a, *v) for v in q]
    if a == "light":
        ov.append(("flame", ("poly", P((800, 78), (800, 5), (862, 5), (862, 78)), 5)))
    if a == "rope":
        T = lambda dx, dy, *q: [at("a_rope", x + dx, y + dy, turned=True) for x, y in q]
        lo, hi = (2 * HN.FLIP["a_rope"] - 1332 - 1192, 108 - 158), (HN.CORD_AT[0] - 1345, HN.CORD_AT[1] - 108)
        ov += [("rope_t1", ("mul", ("poly", T(*lo, (1196, 128), (1196, 184), (1120, 262), (1140, 380), (1020, 380), (1030, 260), (1120, 130)), 6), ("dist", T(*lo, (1200, 155))[0], 6, 40))),
               ("rope_t2", ("mul", ("poly", T(*lo, (1150, 236), (1150, 380), (1020, 380), (1020, 236)), 7), ONE)),
               ("rope_e", ("mul", ("poly", T(*hi, (1345, 70), (1400, 70), (1530, 130), (1530, 210), (1480, 210), (1360, 130)), 5), ("dist", T(*hi, (1345, 100))[0], 6, 40)))]
    if a == "list":
        x0 = at("a_list", 214, 0)[0]
        yy = lambda v: at("a_list", 0, v)[1]
        side = ("max", ("ax", (x0 + 5, 0), (x0 - 5, 0), 0, 9))          # (the parchment hangs on his body's side of the arm)
        ov += [("list1", ("mul", side, Y(yy(575), yy(625)))), ("list2", ("mul", side, Y(yy(690), yy(750)))), ("list3", ("mul", side, Y(yy(820), yy(890))))]
    if a == "mug":
        ov.append(("nog", ("mul", ("poly", P((1308, 0), (1496, 0), (1496, 100), (1440, 156), (1400, 120), (1308, 100)), 6), ONE)))
    return ("stack", "arm_r", ov)


W_PULL = ("stack", "arm_l", [("pull_f", ("ax", (96, 650), (290, 700), -20, 70)), ("pull_h", ("ax", (290, 700), (420, 650), -14, 24)),
                             ("pull_c1", ("mul", ("ax", (330, 0), (336, 0), 0, 5), Y(752, 780))),
                             ("pull_c2", ("mul", ("ax", (330, 0), (336, 0), 0, 5), Y(914, 946))),
                             ("pull_c3", ("mul", ("ax", (330, 0), (336, 0), 0, 5), Y(1094, 1126)))])
# Brutus (his own px)
B_LEG1 = ("mul", ("poly", [(150, 640), (430, 660), (460, 800), (400, 1010), (150, 1010)], 26), Y(690, 900))
B_LEG2 = ("mul", ("poly", [(575, 660), (830, 660), (850, 800), (800, 1010), (575, 1010)], 26), Y(690, 900))
B_HIND = ("mul", ("poly", [(870, 700), (1040, 600), (1420, 560), (1420, 1020), (850, 1020)], 40), Y(640, 890))
W_B_BODY = ("stack", "b_body", [("b_chest", "b_chest"), ("b_neck", ("k", .6, "b_head")), ("b_tail1", "b_tail1"), ("b_tail2", "b_tail2"),
                                ("b_root", B_HIND), ("b_f1", B_LEG1), ("b_f2", B_LEG2)])
ANT = ("b_ant", Y(300, 196))
W_B_SCOWL = ("stack", "b_head", [("b_ear_n", "b_ear_n"), ("b_ear_f", "b_ear_f"), ("b_neck", ("k", .7, Y(480, 580))), ANT])
W_B_HEAD = ("stack", "b_head", [("b_neck", ("k", .8, Y(470, 620))), ANT])

F_SPECS = ("max", ("disc", LENS["n"]["c"], LENS["n"]["r"] + 3, LENS["n"]["r"] + 6), ("disc", LENS["f"]["c"], LENS["f"]["r"] + 3, LENS["f"]["r"] + 6),
           ("poly", [(500, 160), (510, 150), (536, 149), (538, 160), (520, 165), (503, 169)], 2),
           ("mul", ("poly", [(576, 143), (644, 145), (644, 159), (576, 161)], 2), ("inv", ("ax", (580, 150), (640, 152), 18, 56))))
F_BROW_N = ("poly", [(514, 150), (522, 136), (540, 122), (560, 110), (584, 101), (602, 103), (606, 118), (590, 127),
                     (572, 135), (556, 143), (540, 151), (526, 158)], 9)
F_BROW_F = ("poly", [(447, 146), (462, 137), (480, 139), (498, 147), (511, 157), (507, 166), (490, 162), (470, 156), (451, 156)], 8)
F_CHEEK = ("poly", [(548, 188), (580, 186), (612, 178), (628, 196), (624, 222), (596, 226), (566, 214), (546, 205)], 7)
F_MOUTH = ("inv", ("dist", (574, 224), 6, 24))
_O = GEO_S.get("mouth", {}).get("open", [509, 523, 552, 569])
F_JAW = ("mul", Y(288, 250), ("ax", (_O[0], 240), (_O[0] + 100, 240), 1, _O[1] - _O[0]),
         ("inv", ("ax", (_O[2], 240), (_O[2] + 100, 240), 0, _O[3] - _O[2] - 2)))
W_FACE_S = ("stack", "head", [("@h_away", ONE), ("s_cheek", F_CHEEK), ("s_mouth", F_MOUTH), ("s_brow_f", F_BROW_F), ("s_brow_n", F_BROW_N), ("s_specs", F_SPECS)])
W_LIP_S = ("stack", "head", [("@face_s", ONE), ("s_mouth", F_MOUTH), ("s_jaw", F_JAW)])
W_LID_SN = ("stack", "s_specs", [("s_lid_n", ("lidcol", LENS["n"]["top"], LENS["n"]["H"]))])
W_LID_SF = ("stack", "s_specs", [("s_lid_f", ("lidcol", LENS["f"]["top"], LENS["f"]["H"]))])
F_B_BROW = ("poly", [(298, 300), (360, 289), (420, 289), (480, 297), (512, 318), (492, 331), (462, 326), (440, 332), (410, 342), (380, 352), (340, 344), (308, 340)], 9)
F_B_LIP = ("mul", ("poly", [(318, 398), (380, 392), (440, 400), (462, 426), (452, 446), (410, 438), (372, 432), (330, 430), (306, 418)], 9), ("inv", ("ax", (400, 420), (400, 520), 14, 46)))
F_B_JAW = ("mul", Y(548, 500), ("inv", ("ax", (452, 500), (552, 500), 4, 18)))
W_FACE_B = ("stack", "b_head", [("@b_scowl", ONE), ("b_lip", F_B_LIP), ("b_brow", F_B_BROW)])
W_JAW_B = ("stack", "b_head", [("@b_face", ONE), ("b_jaw", F_B_JAW)])
W_LID_BN = ("stack", "b_head", [("@b_face", ONE), ("b_lid_n", ("lidcol", EYE["n"]["top"], EYE["n"]["H"]))])
W_LID_BF = ("stack", "b_head", [("@b_face", ONE), ("b_lid_f", ("lidcol", EYE["f"]["top"], EYE["f"]["H"]))])


# ------------------------------------------------------------------ layers, back to front
def P(tex, char, sub, piece, w, cell, slot=None, att=None, sm=None, fv=None, group="core", drawn=None):
    """slot / att: shown only while the slot shows one of these drawings; sm: "h" / "v" - the smear of `tex` along that
    axis; group: the atlas page it goes on (core: with him; acts: a moment later; figs: the whole-body drawings);
    drawn: the taper its hand was brought to size by - its weights are written for the hand as drawn, and read there."""
    return dict(tex=tex, src=(char, sub, piece), w=w, cell=cell, slot=slot, att=[att] if isinstance(att, str) else att,
                sm=sm, fv=fv, group=group, drawn=drawn)


def parts():
    L = [P("body", "santa", "parts_act", "body", W_BODY, 27)]
    heads = []
    heads += [P("h_away", "santa", "parts_act", "h_away", W_AWAY, 24, "head", "away"),
              P("face_s", "santa", "parts_face", "face_s", W_FACE_S, 16, "head", "away", fv="s"),
              P("lip_s", "santa", "parts_face", "lip_s", W_LIP_S, 11, "head", "away", fv="s"),
              P("lid_sn", "santa", "parts_face", "lid_sn", W_LID_SN, 10, "head", "away", fv="s_lid_n"),
              P("lid_sf", "santa", "parts_face", "lid_sf", W_LID_SF, 10, "head", "away", fv="s_lid_f")]
    for h, g in HEADS.items():
        heads.append(P("h_" + h, "santa", "parts_act", "h_" + h, w_head(h, *g), 26, "head", h, group="core" if h in ("look", "front") else "acts"))
        if f"lid_{h}" in ACT:
            heads.append(P(f"lid_{h}", "santa", "parts_act", f"lid_{h}", ("rigid", "head"), 40, "head", h, fv="s_blink", group="core"))
    for h in ["away"] + list(HEADS):
        heads.append(P(f"h_{h}~h", "santa", "parts_act", f"h_{h}~h", ("like", "h_" + h), 70, "head", h, sm="h", group="acts"))
    L += heads
    L += [P("chain_l", "santa", "parts_act", "chain_l", W_CHAIN, 24, "arml", "hang"),
          P("arm_l", "santa", "parts_act", "arm_l", W_ARM_L, 24, "arml", "hang"),
          P("l_pull", "santa", "parts_act", "l_pull", W_PULL, 19, "arml", "pull", group="acts", drawn=ACT.get("l_pull", {}).get("taper"))]
    mine = ["own", "hold", "flick", "many"]
    L += [P("cuff_r", "santa", "parts_act", "cuff_r", W_CUFF_R, 30, "hand", mine, group="acts"),
          P("fore_r", "santa", "parts_act", "own_fore_r", W_FORE_R, 15, "hand", "own", group="acts", drawn=OWN_T)]
    for f in ("f_pinky", "f_ring", "f_middle", "f_index"):
        L.append(P(f, "santa", "parts_act", "own_" + f, finger_weights(f), 7, "hand", "own", group="acts", drawn=OWN_T))
    for a, w in (("hold", W_HOLD), ("flick", W_FLICK), ("many", W_MANY)):
        L.append(P("a_" + a, "santa", "parts_act", "a_" + a, w, 15, "hand", a, group="acts", drawn=HELD_T))
    L += [P("tcoin", "santa", "parts_act", "tcoin", ("rigid", "tcoin"), 40, "hand", "hold", group="acts"),
          P("ting", "santa", "parts_act", "ting", ("rigid", "ting"), 40, "hand", "flick", group="acts")]
    for a in ARMS:
        L.append(P("a_" + a, "santa", "parts_act", "a_" + a, w_arm(a), 24, "hand", a, group="core" if a == "belly" else "acts"))
    for k in ACT:
        if "~" in k and k.startswith("a_"):
            b, ax = k.split("~")
            L.append(P(k, "santa", "parts_act", k, ("like", "fore_r" if b == "a_own" else b), 70, "hand", b[2:], sm=ax, group="acts"))
    L += [P("arm_l~h", "santa", "parts_act", "arm_l~h", ("like", "arm_l"), 70, "arml", "hang", sm="h", group="acts"),
          P("l_pull~v", "santa", "parts_act", "l_pull~v", ("like", "l_pull"), 70, "arml", "pull", sm="v", group="acts"),
          P("p_main~h", "santa", "parts_act", "p_main~h", ("like", "body"), 90, "fig", "main", sm="h", group="figs")]
    for p, (piece, _) in POSES.items():
        if p == "whip":
            L.append(P("whipchain", "santa", "parts_act", "whipchain", ("wchain",), 24, "fig", "whip", group="figs"))
        L.append(P("p_" + p, "santa", "parts_act", piece, ("auto", p), 34, "fig", p, group="figs"))
        ax = "v" if p == "rain" else "h"
        L.append(P(f"p_{p}~{ax}", "santa", "parts_act", f"{piece}~{ax}", ("like", "p_" + p), 90, "fig", p, sm=ax, group="figs"))
    L += [P("b_body", "brutus", "parts_act", "body", W_B_BODY, 24),
          P("bell", "brutus", "parts_act", "bell", ("stack", "b_neck", [("b_bell", Y(606, 640))]), 18)]
    L += [P("b_scowl", "brutus", "parts_act", "b_scowl", W_B_SCOWL, 22, "bhead", "scowl"),
          P("b_face", "brutus", "parts_face", "face_b", W_FACE_B, 14, "bhead", "scowl", fv="b"),
          P("b_jaw", "brutus", "parts_face", "jaw_b", W_JAW_B, 11, "bhead", "scowl", fv="b"),
          P("b_lid_n", "brutus", "parts_face", "lid_bn", W_LID_BN, 9, "bhead", "scowl", fv="b_lid_n"),
          P("b_lid_f", "brutus", "parts_face", "lid_bf", W_LID_BF, 8, "bhead", "scowl", fv="b_lid_f")]
    for h in ("bellow", "glance", "shake", "smug"):
        L.append(P("b_" + h, "brutus", "parts_act", "b_" + h, W_B_HEAD, 26, "bhead", h, group="core" if h == "glance" else "acts"))
    for h in ("scowl", "bellow", "glance", "shake", "smug"):
        L.append(P(f"b_{h}~h", "brutus", "parts_act", f"b_{h}~h", ("like", "b_" + h), 60, "bhead", h, sm="h", group="acts"))
    return L


FACE_PIECES = {p["tex"]: p["fv"] for p in parts() if p["fv"]} if ACT else {}

SPRINGS = {
    "beard": (.46, .36, .1, 150, .55, 5), "hat": (.6, .28, .28, 120, .9, 10), "pompom": (.5, .22, .5, 90, 1.0, 15),
    "beard2": (.42, .34, .12, 150, .7, 8), "hat2": (.52, .26, .3, 120, 1.0, 16), "pom2": (.42, .2, .5, 80, 1.1, 22),
    "cig2": (.2, .34, 0, 70, .35, 7),
    "chain_l1": (.95, .4, .35, 100, .7, 16), "chain_l2": (.8, .42, .35, 100, .5, 14), "chain_l3": (.7, .44, .35, 105, .45, 14),
    "pull_c1": (.6, .4, .8, 110, .8, 24), "pull_c2": (.55, .42, .8, 110, .6, 20), "pull_c3": (.5, .44, .8, 110, .5, 20),
    "coat_l": (.75, .32, .35, 420, 7.0, 4), "coat_r": (.8, .32, .35, 520, 7.0, 4), "belly": ("y", .34, .26, .9, 9),
    "f_index3": (.16, .42, 0, 34, .22, 7), "f_middle3": (.16, .42, 0, 34, .22, 7),
    "f_ring3": (.16, .42, 0, 34, .22, 7), "f_pinky3": (.16, .42, 0, 30, .22, 7), "thumb2": (.18, .42, 0, 40, .2, 6),
    "rope_t1": (.5, .3, .6, 100, .9, 26), "rope_t2": (.36, .3, .6, 90, .8, 26),
    "list1": (.7, .34, .7, 160, .5, 7), "list2": (.6, .34, .5, 160, .5, 8), "list3": (.5, .34, .4, 160, .5, 9),
    "nog": (.4, .16, .9, 60, .9, 9),
    "b_ear_n": (.3, .24, .15, 40, 1.1, 16), "b_ear_f": (.32, .24, .15, 40, 1.1, 16), "b_ant": (.22, .3, 0, 200, .5, 3),
    "b_tail1": (.36, .3, .25, 60, 1.0, 16), "b_tail2": (.22, .34, .3, 55, .5, 16), "b_bell": (.6, .22, .8, 80, 1.4, 16),
}
for _p, _b in {"lean": ("beard", "hat", "pom", "cig", "med", "coat", "lk"), "laugh": ("beard", "hat", "pom", "cig", "med", "coat"),
               "rain": ("beard", "hat", "pom", "cig", "med", "cl1", "cl2", "cr1", "cr2"),
               "rodeo": ("beard", "cig", "hat", "pom", "coat", "coat2", "med", "bell", "tail", "chain", "ant_n", "ant_f", "fl_b", "fn_b"),
               "whip": ("beard", "hat", "pom", "cig", "med", "coat", "coat2")}.items():
    _S = {"beard": (.42, .32, .1, 160, .6, 7), "hat": (.5, .26, .3, 160, .9, 14), "pom": (.42, .2, .5, 90, 1.0, 20),
          "cig": (.2, .3, 0, 80, .3, 5), "med": (.55, .2, .8, 160, 1.0, 22), "coat": (.7, .28, .35, 340, 2.2, 7),
          "coat2": (.6, .28, .35, 240, 1.6, 10), "cl1": (.7, .28, .3, 260, 1.4, 7), "cl2": (.6, .26, .3, 260, 1.2, 10),
          "cr1": (.7, .28, .3, 260, 1.4, 7), "cr2": (.62, .26, .3, 260, 1.2, 10), "lk": (.5, .3, .8, 140, .8, 20),
          "bell": (.5, .2, .8, 90, 1.2, 20), "tail": (.3, .3, .2, 90, 1.0, 14), "chain": (.4, .26, .3, 260, .8, 5),
          "ant_n": (.24, .3, 0, 220, .5, 3), "ant_f": (.24, .3, 0, 220, .5, 3), "fl_b": (.4, .3, .3, 150, .8, 12), "fn_b": (.4, .3, .3, 130, .8, 12)}
    for _n in _b:
        SPRINGS[f"{_p}_{_n}"] = _S[_n]


def points():
    """What leaves from him, by the drawing on show: {point: {slot value: (bone, art px)}} - "fig" drawings first, then the
    head's or the hand's ("*": whatever is on)."""
    if not ACT:
        return {}
    h = lambda n, x, y, b="head": (b, at("h_" + n, x, y))
    a = lambda n, x, y, b=None: (b or n + "_h", at("a_" + n, x, y))
    g = lambda p, x, y, b: (f"{p}_{b}", at("p_" + p, x, y))
    return {
        "tip": {"head:away": ("head", (418, 241)), "head:look": h("look", 461, 282, "cig2"), "head:front": h("front", 887, 298, "cig2"),
                "head:peer": h("peer", 1453, 335, "cig2"), "head:laugh": h("laugh", 460, 712, "cig2"), "head:roar": h("roar", 1452, 808, "cig2"),
                "hand:cigar": ("cigar_h", at("a_cigar", 292, 580, turned=True)), "fig:lean": g("lean", 964, 329, "cig"), "fig:laugh": g("laugh", 516, 160, "cig"),
                "fig:rain": g("rain", 422, 192, "cig"), "fig:rodeo": g("rodeo", 400, 205, "cig"), "fig:whip": g("whip", 708, 268, "cig")},
        "mouth": {"head:away": ("head", (480, 236)), "head:look": h("look", 380, 268), "head:front": h("front", 775, 275), "head:peer": h("peer", 1385, 275),
                  "head:laugh": h("laugh", 350, 700), "head:blow": h("blow", 922, 748), "head:roar": h("roar", 1345, 780),
                  "fig:lean": g("lean", 890, 310, "head"), "fig:laugh": g("laugh", 420, 190, "head"), "fig:rain": g("rain", 440, 205, "head"),
                  "fig:rodeo": g("rodeo", 350, 215, "head"), "fig:whip": g("whip", 620, 265, "head")},
        "toss": {"*": ("tcoin", COIN_AT), "hand:coin": a("coin", 1400, 498), "hand:open": a("open", 800, 640)},
        "palm": {"*": ("hand_r", held(869, 342)), "hand:open": a("open", 780, 660)},
        "flame": {"hand:light": a("light", 830, 50, "flame")},
        "rope": {"hand:rope": ("rope_e", at("a_rope", 1500 + HN.CORD_AT[0] - 1345, 172 + HN.CORD_AT[1] - 108, turned=True))},
        "fist": {"hand:rope": a("rope", 1290, 110), "hand:fist": a("fist", 1240, 620)},      # (the open hand and the fist are not turned over)
        "hands": {"fig:rain": g("rain", 90, 60, "al_h"), "*": ("chest", (512, 430))},
        "hands2": {"fig:rain": g("rain", 900, 60, "ar_h"), "*": ("chest", (512, 430))},
    }


def foot(x, y, w, h, a, core, **k):
    spot = dict(at=[round(x, 1), y + 4], w=w, h=h, a=a, **k)
    line = dict(at=[round(x, 1), y + 1], w=round(w * core), h=max(8, round(h * .4)), a=round(a * .9, 3), **k)
    return [spot, line]


def contact():
    """The snow's shadows under them, by which figure is on show: a spot on a bone follows it as it lifts."""
    m, o = dict(fig="main"), []
    o.append(dict(at=[600, 1534], w=1300, h=70, a=.3))
    o += foot(180, 1522, 340, 34, .62, .8, **m) + foot(745, 1521, 300, 30, .55, .78, **m)
    n = dict(nofig="rodeo")
    o += foot(bt(280, 0)[0], 1527, 134, 22, .7, .72, bone="b_f1", **n) + foot(bt(690, 0)[0], 1529, 130, 22, .7, .72, bone="b_f2", **n)
    o += foot(bt(1290, 0)[0], 1527, 134, 22, .7, .72, **n)
    if ACT:
        X = lambda p, x: at("p_" + p, x, 0)[0]
        for p, xs in (("lean", ((130, 260), (820, 330))), ("laugh", ((165, 260), (800, 330))), ("rain", ((140, 270), (870, 290))),
                      ("whip", ((60, 170), (870, 360))), ("rodeo", ((170, 170), (620, 190)))):
            for x, w in xs:
                o += foot(X(p, x), 1523, w, 32, .6, .78, fig=p)
    return dict(tint="#5b5898", spots=o)


SMOKE = {"load": ["billow_a", "billow_b"],
         # what he lets out: a string of inked puffs pushed at the board, each let go a beat after the last
         "exhale": [dict(clip="billow_a", at="mouth", h=150, rot=.15, dx=190, dy=-20, flip=False, a=.95, grow=.2),
                    dict(clip="billow_b", at="mouth", h=130, rot=.45, dx=150, dy=-60, flip=False, delay=130, a=.95, grow=.2),
                    dict(clip="billow_a", at="mouth", h=175, rot=-.1, dx=240, dy=-40, flip=False, delay=290, a=.95, grow=.2),
                    dict(clip="billow_b", at="mouth", h=120, rot=.3, dx=120, dy=-80, flip=False, delay=470, a=.95, grow=.2)],
         "laugh": [dict(clip="billow_b", at="mouth", h=110, rot=.2, dx=90, dy=-60, flip=False, a=.95, grow=.25)],
         "huff": [dict(clip="billow_b", at="mouth", h=90, rot=.6, dx=80, dy=10, flip=False, a=.9, grow=.3)],
         # the thread off the cigar: thin, and on the wind - away from his face, whichever way he turns
         "wisp": {"pick": [dict(clip="wisp_a", at="tip", h=230, rot=.5, dx=170, dy=-20, flip=True, a=.86, grow=.4),
                           dict(clip="wisp_b", at="tip", h=230, rot=.5, dx=180, dy=-20, flip=False, a=.86, grow=.4),
                           dict(clip="wisp_c", at="tip", h=210, rot=.5, dx=170, dy=-20, flip=True, a=.86, grow=.4)]},
         "wisp1": {"pick": [dict(clip="wisp_a", at="tip", h=160, rot=.55, dx=140, dy=-10, flip=True, a=.72, grow=.35),
                            dict(clip="wisp_b", at="tip", h=160, rot=.55, dx=150, dy=-10, flip=False, a=.72, grow=.35),
                            dict(clip="wisp_c", at="tip", h=150, rot=.55, dx=140, dy=-10, flip=True, a=.72, grow=.35)]}}

# every expression channel of the two faces drawn with moving parts (char_rig.py face_export); Brutus as he stands here
FACE = dict(
    channels={
        "s_grin": dict(who="s", bones={"s_cheek": (0, 1, 8), "s_mouth": (7, 4, 9), "s_specs": (0, 0, 2.5), "s_brow_n": (-3, 0, 3), "s_brow_f": (3, 0, 2), "s_jaw": (0, 0, -1)}),
        "s_jaw": dict(who="s", bones={"s_jaw": (0, 0, -10), "s_mouth": (0, 0, -2)}),
        "s_surprise": dict(who="s", bones={"s_brow_n": (-9, 0, 10), "s_brow_f": (9, 0, 9), "s_specs": (0, 0, 2.5), "s_cheek": (0, 0, -1)}),
        "s_scowl": dict(who="s", lid=.2, bones={"s_brow_n": (9, -3, -8), "s_brow_f": (-9, 2, -6), "s_mouth": (-5, -1, -7), "s_cheek": (0, 0, -2), "s_specs": (0, 0, -1.5)}),
        "s_squint": dict(who="s", lid=.6, bones={"s_brow_n": (3, 0, -5), "s_brow_f": (-3, 0, -4), "s_cheek": (0, 0, 6), "s_specs": (0, 0, 2)}),
        "b_happy": dict(who="b", bones={"b_brow": (-9, 0, 10), "b_lip": (2, 0, -3), "b_jaw": (1.5, 0, -.5), "b_ear_n": (10,), "b_ear_f": (8,)}),
        "b_jaw": dict(who="b", bones={"b_jaw": (6, 0, -2)}),
        "b_alert": dict(who="b", bones={"b_brow": (-8, 0, 12), "b_lip": (0, 0, -1), "b_jaw": (1, 0, -.5), "b_ear_n": (22,), "b_ear_f": (18,)}),
        "b_growl": dict(who="b", lid=.38, bones={"b_brow": (7, -1, -6), "b_lip": (-5, 0, 6), "b_jaw": (2.5, 0, -1.5), "b_ear_n": (-10,), "b_ear_f": (-9,)}),
    },
    blink={"s": dict(every=(2600, 6400), double=.2, seed=1301, close=70, hold=45, open=115,
                     bones={"s_brow_n": (1.5, 0, -4.5), "s_brow_f": (-1.5, 0, -4), "s_cheek": (0, 0, 3), "s_specs": (0, 0, .8)}),
           "b": dict(every=(2000, 5000), double=.25, seed=7703, close=60, hold=40, open=105, bones={"b_brow": (0, 0, -2.5)})},
    lids={"s_lid_n": "s", "s_lid_f": "s", "b_lid_n": "b", "b_lid_f": "b"},
    lidfade=[.07, .3],
    post={"b_ear_n": "b", "b_ear_f": "b"},
)
