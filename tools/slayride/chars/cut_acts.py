"""Santa's and Brutus's acting drawings (rework 2026-12-22): cut the sheets of new drawings (art/slayride/chars/<char>/src,
made by the jobs d1_santa_acts.json / d2_santa_arms_lean.json as edits of the master drawings) into rig pieces, each scaled
and set where it belongs in the rig's own art space, so char_rig.py can build meshes from them as from any other layer.

  <python> tools/slayride/chars/cut_acts.py [skin]     (skin: naughty | snowed | stash | nog, see cut_skin.py)

Pieces (art/slayride/chars/santa/parts_act/<name>.png + parts.json {box, anchor}):
  body       his v3 body with the head taken off (the drawn collar and neck of the v1 cut under it), so any head can sit on it
  h_away     the master's own head (looking away from the reels, at Brutus)
  h_look h_front h_peer h_laugh h_blow h_roar    the heads of the d1 sheet, set on the same neck
  a_<name>   forearms with their own fur cuff, the cuff's middle on the rig's elbow: belly watch point light rope cigar
             open fist coin mug list
  l_pull     the chain arm bent across, pulling
  arm_l      the hanging arm without its loose chain;  chain_l  that chain, a layer of its own
  p_<name>   whole-body key drawings: lean laugh rain rodeo whip (boots on the rig's ground line)
Brutus (his own master px, chars/brutus/parts_act): body (his head off), b_scowl (the master's head), b_bellow b_glance
b_shake b_smug, leash (cut off under the bell: the chain he is on runs to Santa's fist now)
Smears: <name>~h.png / <name>~v.png, the same picture dragged along one axis (a box blur, premultiplied) at a third of the
size: what the runtime cross-fades to on an act's fastest frames (char_rig.py bakes when)."""
import json, os, sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_parts as cp  # noqa: E402
import hands as HN  # noqa: E402

OUT = cp.OUT
GROUND = 1525
ELBOW = (868, 596)                       # the middle of the rig's fur cuff: every forearm drawing's cuff sits on it

# name: sheet, a point inside its drawing, scale, the drawing's anchor (sheet px), where that goes (art px), turn (deg CCW)
S_PIECES = {
    "h_look":  ("heads", (280, 330), .96, (292, 300), (556, 300), 0),
    "h_front": ("heads", (770, 330), .96, (774, 300), (548, 300), 0),
    "h_peer":  ("heads", (1300, 330), .96, (1310, 300), (572, 300), 0),
    "h_laugh": ("heads", (300, 850), .96, (300, 800), (548, 296), 0),
    "h_blow":  ("heads", (800, 850), .96, (790, 790), (556, 298), 0),
    "h_roar":  ("heads", (1300, 900), .96, (1300, 800), (560, 306), 0),
    "a_point": ("arms", (1250, 850), 1.2, (1248, 915), ELBOW, -74),      # (a new drawing out of the fist: hands.py)
    "a_light": ("arms", (740, 300), 1.2, (742, 402), ELBOW, 0),
    "a_rope":  ("arms", (1290, 300), 1.2, (1310, 400), ELBOW, 0),
    "a_cigar": ("arms", (220, 850), 1.2, (208, 915), ELBOW, 0),
    "a_open":  ("arms", (730, 750), 1.2, (716, 915), ELBOW, 0),
    "a_fist":  ("arms", (1250, 850), 1.2, (1248, 915), ELBOW, 0),
    "a_belly": ("arms2", (250, 230), 1.2, (424, 236), ELBOW, 0),
    "a_watch": ("arms2", (800, 250), 1.2, (850, 320), ELBOW, 0),
    "a_mug":   ("arms2", (1180, 300), 1.2, (1184, 370), ELBOW, 0),
    "a_list":  ("arms2", (150, 700), 1.2, (134, 795), ELBOW, 0),
    "a_coin":  ("arms2", (1260, 800), 1.2, (1256, 865), ELBOW, 0),
    "l_pull":  ("arms2", (750, 660), 1.24, (640, 640), (96, 650), 0),
    "p_laugh": ("laugh", (500, 900), 1.0, (480, 1525), (500, GROUND), 0),
    "p_rain":  ("rain", (500, 600), 1.34, (490, 1018), (520, GROUND), 0),
    "p_rodeo": ("rodeo", (300, 450), 1.36, (440, 1018), (486, GROUND), 0),
    "p_whip":  ("whip", (500, 600), 1.32, (520, 1014), (470, GROUND), 0),
    "p_lean":  ("lean", (500, 600), 1.27, (510, 1018), (500, GROUND), 0),
}
# the shut lids of the turned heads: the eye as it shows above (or through) the glasses, sheet px; its flesh
LIDS = {
    "look": ([[(270, 184), (276, 172), (290, 165), (308, 164), (316, 170), (318, 179), (302, 176), (290, 180), (285, 189)],
              [(354, 178), (362, 171), (376, 167), (384, 172), (386, 180), (376, 182), (370, 189), (362, 188)]], (226, 146, 118)),
    "front": ([[(699, 187), (712, 183), (728, 183), (740, 187), (731, 199), (718, 203), (705, 198)],
               [(799, 187), (812, 183), (830, 183), (843, 187), (835, 198), (820, 202), (806, 198)]], (206, 128, 44)),
    "peer": ([[(1307, 184), (1311, 168), (1323, 156), (1341, 153), (1357, 161), (1367, 177), (1367, 191), (1354, 193), (1340, 194), (1328, 202), (1314, 198)],
              [(1393, 188), (1393, 168), (1401, 156), (1412, 153), (1423, 163), (1428, 180), (1427, 190), (1416, 201), (1403, 197)]], (226, 146, 118)),
}
WHIP_LINKS = ("arms2", (868, 860), (835, 734, 902, 984), 1.18)    # the links of the l_pull chain, laid along the whip's bones

# Brutus's heads, in his own master px: the antlers' fork on the master's
B_PIECES = {
    "b_bellow": ("brutus_heads", (420, 300), 1.38, (440, 210), (468, 246), 0),
    "b_glance": ("brutus_heads", (1050, 300), 1.36, (1075, 232), (474, 238), 0),
    "b_shake":  ("brutus_heads", (420, 750), 1.38, (420, 700), (468, 244), 0),
    "b_smug":   ("brutus_heads", (1050, 750), 1.38, (1070, 700), (468, 244), 0),
}
SMEAR = {}                               # name -> (axis letters, half length in art px)
for _n in S_PIECES:
    if _n.startswith("h_"): SMEAR[_n] = ("h", 58)
    if _n.startswith("p_"): SMEAR[_n] = ("h", 110)
SMEAR["p_rain"] = ("v", 110)
# (across the forearm: how a hand moves as the arm swings about the elbow; along it too where an act pumps it)
SMEAR.update(h_away=("h", 58), a_light=("h", 80), a_rope=("h", 90), a_point=("hv", 80), a_coin=("h", 80), a_fist=("hv", 80), a_open=("hv", 80),
             a_cigar=("hv", 70), a_belly=("v", 80), a_watch=("h", 80), a_mug=("h", 80), a_list=("h", 80), hold=("hv", 80),
             flick=("hv", 90), many=("hv", 80), arm_l=("h", 70), l_pull=("v", 80), p_main=("h", 110))
B_SMEAR = dict(b_scowl=("h", 90), b_bellow=("h", 90), b_glance=("h", 90), b_shake=("h", 130), b_smug=("h", 90))


# where the hand begins on each forearm drawing (its wrist, sheet px as drawn): the scale has run down to the hand's by there
WRISTS = {"a_light": (770, 250), "a_rope": (1270, 235), "a_cigar": (225, 780), "a_open": (740, 770), "a_fist": (1245, 745), "a_point": (1245, 745), "a_belly": (310, 225),
          "a_watch": (760, 190), "a_mug": (1190, 235), "a_list": (160, 615), "a_coin": (1260, 725), "l_pull": (806, 640)}


REACH = {"a_belly": 56.0, "l_pull": 40.0}      # a smaller hand still has to get there: px more forearm


def placing(name):
    """How a forearm drawing lands in the rig: (affine sheet px -> art px, taper) - after hands.py has turned it round."""
    sheet, seed, k, src, dst, turn = S_PIECES[name]
    M = HN.turn(turn, k, src, dst)
    if name not in WRISTS:
        return M, None
    wx, wy = WRISTS[name]
    w = M @ (HN.flip_pt(name, wx), wy, 1)
    d = w - np.array(dst, float); L = float(np.hypot(*d))
    end = HN.SIZE[name] / k
    return M, [float(dst[0]), float(dst[1]), float(d[0] / L), float(d[1] / L), 0.0, L - 34.0, end, REACH.get(name, 0.0)]      # (whole at the watch's lower edge)


def lone(a, name):
    """One drawing of a sheet, alone on it."""
    o = a.copy(); o[~component(a, S_PIECES[name][1])] = 0
    return o


def hand_drawing(name, get, part=None):
    """hands.py's version of a forearm drawing; get(sheet) -> that sheet's picture; part: of the rope (hands.d_rope)."""
    sheet = S_PIECES[name][0]
    return HN.drawing(name, lone(get(sheet), name), lambda n: lone(get(S_PIECES[n][0]), n), lambda t, n: lone(get(t), n), part)


def load_src(char, name, skin="", raw=False):
    base = np.asarray(Image.open(os.path.join(OUT, char, "src", name + ".webp")).convert("RGBA")).copy()
    p = os.path.join(OUT, char, "src", skin, name + ".webp") if skin else ""
    if not p or not os.path.exists(p):
        return None if skin else (solid(base) if raw or char != "santa" else HN.painting(name, solid(base)))
    a, stat = cp.fit(np.asarray(Image.open(p).convert("RGBA")).copy(), base)       # an edit keeps the drawing: laid on it by its linework
    print(f"  {skin} {char}/{name}: {stat['err_px']} px, scale {stat['scale']}")
    if skin == "stash" and char == "santa":
        a = stash_fix(a, base, name)
    return solid(a) if raw or char != "santa" else HN.painting(name, solid(a))


def solid(a):
    al = a[..., 3].astype(np.float32)
    a[..., 3] = np.clip((al - 24) * 255 / 190, 0, 255).astype(np.uint8)     # the generator's haze off, the ink solid
    return a


def stash_fix(a, base, name):
    """No coat: the edit drew him a chest under the loose heads (cut back to the head as it was), and his rolled sleeves in a
    bluer blue than his shirt."""
    if name in ("heads", "limbs"):
        keep = cv2.dilate((base[..., 3] > 60).astype(np.uint8), cp.disk(3)) > 0
        if name == "limbs":
            keep[:, 540:] = True
        a[..., 3] = (a[..., 3] * np.clip(cp.soft(keep, 1.0), 0, 1)).astype(np.uint8)
    if name in ("arms", "arms2", "limbs", "heads"):
        h = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV)
        blue = (h[..., 0] > 102) & (h[..., 0] < 128) & (h[..., 1] > 40)
        h[..., 0][blue] = 98
        h[..., 1][blue] = (h[..., 1][blue] * .82).astype(np.uint8)
        a[..., :3] = cv2.cvtColor(h, cv2.COLOR_HSV2RGB)
    return a


def component(a, seed, grow=1):
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 40).astype(np.uint8), connectivity=8)
    k = lab[seed[1], seed[0]]
    if k == 0:                           # the point fell in a gap: the nearest drawing
        ys, xs = np.nonzero(lab)
        j = np.argmin((xs - seed[0]) ** 2 + (ys - seed[1]) ** 2)
        k = lab[ys[j], xs[j]]
    return cv2.dilate((lab == k).astype(np.uint8), cp.disk(2 + grow)) > 0


def place(a, mask, k, src, dst, turn=0.0):
    """The drawing under `mask`, scaled by k and turned about its anchor onto the art canvas; returns (picture, box, M)."""
    pm = a.astype(np.float32) * mask[..., None]
    pm[..., :3] *= pm[..., 3:4] / 255
    ys, xs = np.nonzero(mask)
    th = np.radians(turn)
    R = np.array([[np.cos(th), np.sin(th)], [-np.sin(th), np.cos(th)]]) * k     # CCW on screen (y down)
    t = np.array(dst, float) - R @ np.array(src, float)
    c = np.array([[xs.min(), ys.min()], [xs.max() + 1, ys.min()], [xs.min(), ys.max() + 1], [xs.max() + 1, ys.max() + 1]], float)
    q = c @ R.T + t
    x0, y0 = np.floor(q.min(0) - 2).astype(int)
    x1, y1 = np.ceil(q.max(0) + 2).astype(int)
    M = np.hstack([R, (t - [x0, y0])[:, None]])
    out = cv2.warpAffine(pm, M, (int(x1 - x0), int(y1 - y0)), flags=cv2.INTER_CUBIC if k >= 1 else cv2.INTER_AREA)
    al = np.clip(out[..., 3:4], 0, 255)
    rgb = np.where(al > 0, out[..., :3] * 255 / np.maximum(al, 1), 0)
    pic = np.dstack([np.clip(rgb, 0, 255), al]).astype(np.uint8)
    return pic, [int(x0), int(y0), int(x1 - x0), int(y1 - y0)], np.hstack([R, t[:, None]])


def smear(pic, box, axis, half, div=3):
    """`pic` dragged `half` px each way along one axis; a third of the size (nothing in it is sharp)."""
    pad = half + 6
    px, py = (pad, 10) if axis == "h" else (10, pad)
    p = cv2.copyMakeBorder(pic, py, py, px, px, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)).astype(np.float32)
    p[..., :3] *= p[..., 3:4] / 255
    n = 2 * half + 1
    # a shutter's trail: even along its length with soft ends (a box, then a short one)
    k1, k2 = np.ones(n, np.float32) / n, np.ones(max(3, half // 3 | 1), np.float32)
    k2 /= k2.sum()
    one = np.ones(1, np.float32)
    for k in (k1, k2):
        p = cv2.sepFilter2D(p, -1, k if axis == "h" else one, one if axis == "h" else k)
    h, w = p.shape[:2]
    p = cv2.resize(p, (max(4, w // div), max(4, h // div)), interpolation=cv2.INTER_AREA)
    al = np.clip(p[..., 3:4], 0, 255)
    rgb = np.where(al > .5, p[..., :3] * 255 / np.maximum(al, 1), 0)
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(al * 1.15, 0, 255)]).astype(np.uint8)
    return out, [box[0] - px, box[1] - py, box[2] + 2 * px, box[3] + 2 * py]


def bleed(pic):
    """Colour carried out under the see-through edge, so mipmaps never pull a dark or white fringe in."""
    a = pic[..., 3]
    src = (a > 128).astype(np.uint8)
    if not src.any():
        return pic
    _, lab = cv2.distanceTransformWithLabels(1 - src, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(src)
    lut = np.zeros((lab.max() + 1, 3), np.uint8)
    lut[lab[ys, xs]] = pic[ys, xs, :3]
    out = pic.copy()
    m = a <= 128
    out[m, :3] = lut[lab[m]]
    return out


def box_paste(canvas, char, sub, name):
    d = os.path.join(OUT, char, sub)
    bx = json.load(open(os.path.join(d, "parts.json")))["parts"][name]["box"]
    im = np.asarray(Image.open(os.path.join(d, name + ".png")).convert("RGBA"))
    x, y, w, h = bx
    canvas[y:y + h, x:x + w] = im
    return canvas


def biggest(a):
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 8).astype(np.uint8), connectivity=8)
    a = a.copy()
    a[lab != 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))] = 0
    return a


class Sink:
    def __init__(self, char, skin=""):
        self.d = os.path.join(OUT, char, "parts_act" + (os.sep + skin if skin else ""))
        os.makedirs(self.d, exist_ok=True)
        self.meta = {}

    def put(self, name, pic, box, sm=None, **more):
        Image.fromarray(bleed(pic)).save(os.path.join(self.d, name + ".png"))
        self.meta[name] = dict(box=box, **more)
        if sm:
            for ax in sm[0]:
                p, b = smear(pic, box, ax, sm[1])
                Image.fromarray(p).save(os.path.join(self.d, f"{name}~{ax}.png"))
                self.meta[f"{name}~{ax}"] = dict(box=b)

    def smear_of(self, name, layers, boxes, sm):
        """Only the smear of several pieces laid together (a drawing the rig keeps in parts): name~<axis>."""
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
        full = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        for im, b in zip(layers, boxes):
            t = Image.new("RGBA", full.size, (0, 0, 0, 0))
            t.paste(Image.fromarray(im), (b[0] - x0, b[1] - y0))
            full.alpha_composite(t)
        for ax in sm[0]:
            p, b = smear(np.asarray(full).copy(), [x0, y0, x1 - x0, y1 - y0], ax, sm[1])
            Image.fromarray(p).save(os.path.join(self.d, f"{name}~{ax}.png"))
            self.meta[f"{name}~{ax}"] = dict(box=b)

    def standing(self):
        """The whole man at rest, smeared (p_main): what he is in the frame before he becomes a whole-body drawing."""
        base = os.path.join(OUT, "santa", "parts_act")
        names, meta = ("body", "h_look", "arm_l", "a_belly"), json.load(open(os.path.join(base, "parts.json")))["parts"] if self.d != base else self.meta
        L = [np.asarray(Image.open(p if os.path.exists(p := os.path.join(self.d, n + ".png")) else os.path.join(base, n + ".png")).convert("RGBA")) for n in names]
        self.smear_of("p_main", L, [meta[n]["box"] for n in names], SMEAR["p_main"])

    def crop(self, name, full, sm=None, **more):
        pic, box = cp.crop(full)
        self.put(name, pic, [int(v) for v in box], sm, **more)

    def done(self):
        json.dump({"parts": self.meta}, open(os.path.join(self.d, "parts.json"), "w"), indent=1)


def rope_tile():
    """One twist of the drawn cord, laid flat, that repeats: the cord that runs from his fist to the board (santaplay.js) ->
    frontend/assets/santa/rope.webp. Found by the shift at which the straight end of the drawing repeats itself."""
    a = load_src("santa", "arms", raw=True).astype(np.float32)
    a[..., :3] *= a[..., 3:4] / 255
    th, c, W, H = np.radians(33.0), np.array((1434.0, 137.0)), 124, 46
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    M = np.hstack([R, (c - R @ np.array([W / 2, H / 2]))[:, None]])
    t = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP)
    per = min(range(44, 68), key=lambda q: float(np.abs(t[8:38, 4:52] - t[8:38, 4 + q:52 + q]).mean()))
    out = t[:, 4:4 + per].copy()
    for i in range(8):                                        # the seam: the next twist's first pixels under the last
        w = (i + 1) / 9
        out[:, per - 8 + i] = t[:, 4 + per - 8 + i] * (1 - w) + (t[:, 4 - 8 + i] if i >= 4 else t[:, 4 + per - 8 + i]) * w
    al = np.clip(out[..., 3:4], 1, 255)
    out[..., :3] = np.clip(out[..., :3] * 255 / al, 0, 255)
    p = os.path.join(ca_root(), "frontend", "assets", "santa", "rope.webp")
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(p, "WEBP", quality=90, alpha_quality=100, method=6)
    print("  the cord's tile", per, "x", H)


def ca_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def limbs_layout():
    x, place = 14, {}
    for char, sub, name, k in (("santa", "parts_act", "h_away", 1.0), ("santa", "parts_act", "arm_l", 1.0), ("santa", "parts_v3", "cuff_r", 1.0), ("brutus", "parts_act", "b_scowl", .62)):
        w0, h0 = Image.open(os.path.join(OUT, char, sub, name + ".png")).size
        w, h = round(w0 * k), round(h0 * k)
        if name == "b_scowl":
            x = 900
        place[name] = (x, 520 if name == "b_scowl" else 20, w, h, w0, h0)
        x += w + 40
    return place


def faces(char, skin):
    """The moving face's own pieces (cut_face.py) in this outfit: the outfit's head where they are just the head's picture, their
    own paint (the dark of an open mouth) where they are not."""
    head = "h_away" if char == "santa" else "b_scowl"
    d0, d1 = os.path.join(OUT, char, "parts_act"), os.path.join(OUT, char, "parts_act", skin)
    if not os.path.exists(os.path.join(d1, head + ".png")):
        return
    hx, hy = json.load(open(os.path.join(d0, "parts.json")))["parts"][head]["box"][:2]
    rd = lambda p: np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)
    H0, H1 = rd(os.path.join(d0, head + ".png")), rd(os.path.join(d1, head + ".png"))
    boxes = json.load(open(os.path.join(OUT, char, "parts_face", "parts.json")))["parts"]
    for n in ("face_s", "lip_s") if char == "santa" else ("face_b", "jaw_b"):
        x, y, w, h = boxes[n]["box"]
        f = rd(os.path.join(OUT, char, "parts_face", n + ".png"))
        sl = (slice(y - hy, y - hy + h), slice(x - hx, x - hx + w))
        a, b = H0[sl], H1[sl]
        if a.shape != f.shape or b.shape != f.shape:
            continue
        same = np.clip(1 - (np.abs(a[..., :3] - f[..., :3]).mean(-1) - 10) / 20, 0, 1)
        same = cv2.GaussianBlur(cv2.erode(same, np.ones((3, 3))), (0, 0), 1)[..., None]
        f[..., :3] = b[..., :3] * same + f[..., :3] * (1 - same)
        Image.fromarray(f.clip(0, 255).astype(np.uint8)).save(os.path.join(d1, n + ".png"))


def forearm(out, name, get, old=None):
    """A raised hand on the arm: hands.py's drawing of it, brought to size. old: the base's boxes (an outfit goes into them)."""
    M, tp = placing(name)
    more = {} if old else dict(m=[[round(float(v), 5) for v in r] for r in M], taper=[round(v, 4) for v in tp])
    a = hand_drawing(name, get)
    loose = HN.LOOSE.get(name)
    put_arm(out, name, a, M, tp, old, more, None if loose else SMEAR.get(name))
    if loose:                                                  # (the rope's end, the lighter's flame: a piece of its own behind his hand; the smear is of both)
        put_arm(out, loose, hand_drawing(name, get, "loose"), M, tp, old, more)
        pics = [np.asarray(Image.open(os.path.join(out.d, n + ".png")).convert("RGBA")) for n in (loose, name)]
        out.smear_of(name, pics, [out.meta[n]["box"] for n in (loose, name)], SMEAR[name])


def put_arm(out, name, a, M, tp, old, more, sm=None):
    box = old[name]["box"] if old else HN.bounds(a[..., 3] > 8, M, tp, HN.PAD)
    pic = HN.lay(a, M, tp, box, HN.PAD)
    if old and name not in HN.LOOSE.values():
        pic = within(pic, name, box)
    out.put(name, pic, box, sm, **more)
    return pic, box


def within(pic, name, box):
    """An outfit's sleeve is drawn wider than the coat's (snow, icicles), and the piece's box cut it off straight: trimmed to the
    coat's own round outline, the ink drawn again along the trim. The hand is left as it is."""
    b = np.asarray(Image.open(os.path.join(OUT, "santa", "parts_act", name + ".png")).convert("RGBA"))[..., 3].astype(np.float32) / 255
    y, x = np.mgrid[0:b.shape[0], 0:b.shape[1]]
    hand = np.clip((np.hypot(x + box[0] - ELBOW[0], y + box[1] - ELBOW[1]) - 150) / 12, 0, 1)
    hand = hand * np.clip((ELBOW[1] - 40 - y - box[1]) / 12, 0, 1)
    near = cv2.GaussianBlur(cv2.dilate((b > .3).astype(np.uint8), cp.disk(3)).astype(np.float32), (0, 0), .8)
    hand = hand * near                                          # (what stands beside the cuff up there is snow, not his hand)
    lost = ((pic[..., 3] > 90) & (b < .3) & (hand < .5)).astype(np.uint8)
    if not lost.any():
        return pic
    lost = cv2.GaussianBlur(cv2.dilate(lost, cp.disk(7)).astype(np.float32), (0, 0), 1.5)
    pad = lambda v: cv2.copyMakeBorder(v, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=0)
    kept = HN.cut(pic, np.maximum(b, hand))
    n, lab, st, _ = cv2.connectedComponentsWithStats((kept[..., 3] > 40).astype(np.uint8), connectivity=8)
    if n > 2:                                                   # (and no crumb of it is left hanging in the air)
        one = cv2.dilate((lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8), cp.disk(2)).astype(np.float32)
        kept, lost = HN.cut(kept, one), lost * one
    return HN.ink_edge(pad(kept), pad(lost), 5)[4:-4, 4:-4]


def coin_hands(out, get, old=None):
    """hold, flick, many: his fists with the coins, on the lighter hand's watch, forearm and sleeve (hands.coin_hand)."""
    H, W = 1536, 1024
    light = hand_drawing("a_light", get)
    M, tp = placing("a_light")
    more = {} if old else dict(m=[[round(float(v), 5) for v in r] for r in M], taper=[round(v, 4) for v in tp])
    for new in ("hold", "flick", "many"):
        full = box_paste(np.zeros((H, W, 4), np.uint8), "santa", "parts", "fore_r_" + new)
        if new == "hold":
            full = HN.bare_thumb(full)
        if new == "flick":                                     # (the drawn ticks of the snap: a piece of their own, there for a blink)
            hand = biggest(full)
            if not old:
                ting = full.copy(); ting[hand[..., 3] > 0] = 0
                put_arm(out, "ting", HN.fist_lay(HN.pad(ting), light.shape), M, tp, None, {})
            full = hand
        pic, box = put_arm(out, "a_" + new, HN.coin_hand("a_" + new, full, light), M, tp, old, more, None if new == "hold" else SMEAR[new])
        if new == "hold":
            # the coin sits where the hand at its size has its thumb, itself no smaller
            src = Image.open(os.path.join(OUT, "santa", "src", "coin_hand.webp")).convert("RGBA")
            c, cb = HN.coin(np.asarray(src).copy())
            tx, ty = HN.taper(tp, *(M @ (*HN.fist_to(*HN.COIN_SITS), 1)))
            cb = [int(round(cb[0] + tx - HN.COIN_SITS[0])), int(round(cb[1] + ty - HN.COIN_SITS[1])), cb[2], cb[3]]
            if not old:
                out.put("tcoin", c, cb)
                src.crop((4, 3, 196, 123)).save(os.path.join(ca_root(), "frontend", "assets", "santa", "coin_hand.webp"), "WEBP", quality=90, alpha_quality=100, method=6)      # ... and for its first moments in the air (index.html .skcoin s)
            out.smear_of("a_hold", [pic, c], [box, cb], SMEAR["hold"])


def outfit(char, skin):
    """The same cuts from an outfit's sheets (cut_skin.py): only what the outfit draws again; every box is the base's."""
    out = Sink(char, skin)
    old = json.load(open(os.path.join(OUT, char, "parts_act", "parts.json")))["parts"]
    H, W = (1536, 1024) if char == "santa" else (1024, 1536)

    def into(name, full, sm=None):                             # cut to the base piece's own box: the same place on the atlas
        x, y, w, h = old[name]["box"]
        pad = cv2.copyMakeBorder(full, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        out.put(name, pad[y + 60:y + 60 + h, x + 60:x + 60 + w], [x, y, w, h], sm)
    bf = os.path.join(OUT, char, "src", skin, "body.webp")
    if os.path.exists(bf):
        base = box_paste(np.zeros((H, W, 4), np.uint8), char, "parts_act", "body")
        a, stat = cp.fit(np.asarray(Image.open(bf).convert("RGBA")).copy(), base)
        print(f"  {skin} {char}/body {stat}")
        a = solid(a)
        if char == "brutus":
            yy, xx = np.mgrid[0:H, 0:W]
            a[(yy < 290) & (xx < 930)] = 0
        into("body", biggest(a))
    sheet = np.zeros((1024, 1536, 4), np.uint8)
    lay = limbs_layout()
    for name, (x, y, w, h, w0, h0) in lay.items():
        char0, sub = ("brutus", "parts_act") if name == "b_scowl" else ("santa", "parts_v3" if name == "cuff_r" else "parts_act")
        sheet[y:y + h, x:x + w] = np.asarray(Image.open(os.path.join(OUT, char0, sub, name + ".png")).convert("RGBA").resize((w, h), Image.LANCZOS))
    lf = os.path.join(OUT, "santa", "src", skin, "limbs.webp")
    if os.path.exists(lf):
        a, stat = cp.fit(np.asarray(Image.open(lf).convert("RGBA")).copy(), sheet)
        print(f"  {skin} limbs {stat}")
        if skin == "stash":
            a = stash_fix(a, sheet, "limbs")
        a = solid(a)
        for name, (x, y, w, h, w0, h0) in lay.items():
            if (name == "b_scowl") != (char == "brutus") or (name == "b_scowl" and skin == "stash"):
                continue
            pic = np.asarray(Image.fromarray(a[y:y + h, x:x + w]).resize((w0, h0), Image.LANCZOS)).copy()
            if name in ("arm_l", "cuff_r"):                     # (their inner edges are cuts, not drawing: kept as the base's)
                bp = np.asarray(Image.open(os.path.join(OUT, "santa", "parts_v3" if name == "cuff_r" else "parts_act", name + ".png")).convert("RGBA"))
                grow = cv2.dilate((bp[..., 3] > 40).astype(np.uint8), cp.disk(9)) > 0
                pic[..., 3] = (pic[..., 3] * np.clip(cp.soft(grow, 1.0), 0, 1)).astype(np.uint8)
            bx = old[name]["box"] if name in old else json.load(open(os.path.join(OUT, "santa", "parts_v3", "parts.json")))["parts"][name]["box"]
            if name == "cuff_r":
                continue                                       # (the raised arm it was for is gone: hands.coin_hand)
            out.put(name, pic, bx, SMEAR.get(name) or B_SMEAR.get(name))
    cache = {}
    for name, (sh, seed, k, src, dst, turn) in (S_PIECES if char == "santa" else B_PIECES).items():
        if sh not in cache:
            cache[sh] = load_src(char, sh, skin)
        if cache[sh] is None:
            continue
        x, y, w, h = old[name]["box"]
        if name in WRISTS:
            def get(t):
                if t not in cache:
                    cache[t] = load_src(char, t, skin)
                return cache[t]
            forearm(out, name, get, old)
            if name == "a_light":
                coin_hands(out, get, old)
            continue
        m = np.float32(old[name]["m"]); m[:, 2] -= (x, y)
        pm = cache[sh].astype(np.float32) * component(cache[sh], seed, 2)[..., None]
        pm[..., :3] *= pm[..., 3:4] / 255
        t = cv2.warpAffine(pm, m, (w, h), flags=cv2.INTER_CUBIC)
        al = np.clip(t[..., 3:4], 0, 255)
        pic = np.dstack([np.clip(np.where(al > 0, t[..., :3] * 255 / np.maximum(al, 1), 0), 0, 255), al]).astype(np.uint8)
        out.put(name, pic, [x, y, w, h], SMEAR.get(name) or B_SMEAR.get(name))
    if char == "santa":
        out.standing()
    out.done()
    faces(char, skin)
    return out


def santa():
    out = Sink("santa")
    H, W = 1536, 1024
    v3 = box_paste(np.zeros((H, W, 4), np.uint8), "santa", "parts_v3", "body")
    v1 = box_paste(np.zeros((H, W, 4), np.uint8), "santa", "parts", "body")
    head = box_paste(np.zeros((H, W, 4), np.uint8), "santa", "parts", "head")
    # the body without its head: the v1 cut's drawn collar where the head was (grown past its tufts), v3 everywhere else
    hm = cv2.dilate((head[..., 3] > 8).astype(np.uint8), cp.disk(5)) > 0
    hm |= (np.mgrid[0:H, 0:W][0] < 330) & (np.mgrid[0:H, 0:W][1] > 420) & (np.mgrid[0:H, 0:W][1] < 860) & (v1[..., 3] < 8) & (np.mgrid[0:H, 0:W][0] < 300)
    body = biggest(cp.lerp_rgba(v3, v1, np.clip(cp.soft(hm, 1.2), 0, 1)))
    # ... which was a cut's rough edge at the raised arm's shoulder: redrawn whole (job d3_body_repairs.json), laid on it
    body, stat = cp.fit(load_src("santa", "body"), body)
    print("  body fit", stat)
    body = biggest(body)
    out.crop("body", body)
    out.crop("h_away", head, SMEAR["h_away"])
    # the hanging arm, its loose chain on a layer of its own (it hangs to Brutus's collar)
    arm = box_paste(np.zeros((H, W, 4), np.uint8), "santa", "parts_v3", "arm_l")
    yy = np.mgrid[0:H, 0:W][0].astype(np.float32)
    ch = arm.copy(); ch[..., 3] = (arm[..., 3] * np.clip((yy - 1000) / 5, 0, 1)).astype(np.uint8)
    arm[..., 3] = (arm[..., 3] * np.clip((1008 - yy) / 5, 0, 1)).astype(np.uint8)
    out.crop("arm_l", arm, SMEAR["arm_l"]); out.crop("chain_l", ch)
    src_of = {}

    def get(sheet):
        if sheet not in src_of:
            src_of[sheet] = load_src("santa", sheet)
        return src_of[sheet]
    for name, (sheet, seed, k, src, dst, turn) in S_PIECES.items():
        if name in WRISTS:
            forearm(out, name, get)
            if name == "a_light":
                coin_hands(out, get)
            continue
        a = get(sheet)
        pic, box, M = place(a, component(a, seed), k, src, dst, turn)
        out.put(name, pic, box, SMEAR.get(name), m=[[round(float(v), 5) for v in r] for r in M])
    for name, (polys, flesh) in LIDS.items():
        sheet, seed, k, src, dst, turn = S_PIECES["h_" + name]
        a = np.zeros((1024, 1536, 4), np.uint8)
        a[..., :3] = flesh
        yy, xx = np.mgrid[0:1024, 0:1536].astype(np.float32)
        allm = np.zeros((1024, 1536), bool)
        for q in polys:
            q = np.array(q, np.float32)
            m = np.zeros((1024, 1536), np.uint8)
            cv2.fillPoly(m, [np.int32(q)], 1)
            allm |= m > 0
            t = np.clip((yy - q[:, 1].min()) / max(1, np.ptp(q[:, 1])), 0, 1)[..., None]
            a[..., :3] = np.where(m[..., None] > 0, np.array(flesh) * (.74 + .3 * t), a[..., :3]).astype(np.uint8)       # darker in the crease
            x0, x1, yb = q[:, 0].min(), q[:, 0].max(), q[:, 1].max() - .22 * np.ptp(q[:, 1])
            arc = [(int(round((x0 + (x1 - x0) * u) * 4)), int(round((yb + np.sin(np.pi * u) * .16 * np.ptp(q[:, 1])) * 4))) for u in np.linspace(.04, .96, 14)]
            line = np.zeros((1024, 1536), np.uint8)
            cv2.polylines(line, [np.array(arc, np.int32)], False, 255, 4, cv2.LINE_AA, 2)
            w = (line / 255.0)[..., None]
            a[..., :3] = (a[..., :3] * (1 - w) + np.array((28, 12, 14)) * w).astype(np.uint8)
        a[..., 3] = np.clip(cp.soft(allm, .7) * 255, 0, 255).astype(np.uint8)
        pic, box, _ = place(a, cv2.dilate(allm.astype(np.uint8), cp.disk(3)) > 0, k, src, dst, turn)
        out.put("lid_" + name, pic, box)
    # the chain he cracks: the drawn links end to end, lying along +x from the stub in his raised fist (santa_rig.py wc1..8)
    # (nothing here reads what an earlier run wrote: a fresh checkout cuts the same pieces)
    sheet, seed, (x0, y0, x1, y1), k = WHIP_LINKS
    a = load_src("santa", sheet)
    link = a[y0:y1, x0:x1].copy()
    link[:, :5] = 0
    link = np.rot90(link)
    h, w = link.shape[:2]
    step = int(w - 34)
    n = int(np.ceil(8 * HN.WHIP_LINK / (step * k)))
    strip = np.zeros((h, step * n + 40, 4), np.uint8)
    for i in range(n):
        reg = strip[:, i * step:i * step + w]
        cp.over(reg, link[:, :reg.shape[1]])
    ox, oy = np.array(out.meta["p_whip"]["m"]) @ (975 + HN.WHIP_CHAIN[0], 45 + HN.WHIP_CHAIN[1], 1)
    pic, box, _ = place(strip, strip[..., 3] > 0, k, (10, h / 2), (ox, oy), 0)
    out.put("whipchain", pic, box)
    out.standing()
    out.done()
    return out


def brutus():
    out = Sink("brutus")
    H, W = 1024, 1536
    v3 = box_paste(np.zeros((H, W, 4), np.uint8), "brutus", "parts_v3", "body")
    v1 = box_paste(np.zeros((H, W, 4), np.uint8), "brutus", "parts", "body")
    head = box_paste(np.zeros((H, W, 4), np.uint8), "brutus", "parts", "head")
    hm = cv2.dilate((head[..., 3] > 8).astype(np.uint8), cp.disk(4)) > 0
    body = biggest(cp.lerp_rgba(v3, v1, np.clip(cp.soft(hm, 1.2), 0, 1)))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    body, stat = cp.fit(load_src("brutus", "body"), body)      # redrawn: no chain on the snow, clean hooves
    print("  brutus body fit", stat)
    body[(yy < 290) & (xx < 930)] = 0                                 # (an antler the edit kept)
    body = biggest(body)
    out.crop("body", body)
    # his own head whole: the v1 cut, and all of both antlers from the master (that cut had lost the left one's branches)
    master = cp.clean(cp.load(cp.BRUTUS["master"]))
    cut, head = head, master.copy()
    head[..., 3] = np.where((yy < 252) | ((xx < 290) & (yy < 322)), master[..., 3], cut[..., 3])
    head = biggest(head)
    out.crop("b_scowl", head, B_SMEAR["b_scowl"])
    leash = box_paste(np.zeros((H, W, 4), np.uint8), "brutus", "parts_v3", "leash")
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    keep = np.clip((752 - yy) / 5, 0, 1) * np.clip((547 - xx) / 4, 0, 1)
    keep = np.maximum(keep, np.clip((640 - yy) / 5, 0, 1))
    leash[..., 3] = (leash[..., 3] * keep).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats((leash[..., 3] > 60).astype(np.uint8), connectivity=8)
    leash[lab != 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))] = 0
    out.crop("bell", leash)
    for name, (sheet, seed, k, src, dst, turn) in B_PIECES.items():
        a = load_src("brutus", sheet)
        pic, box, M = place(a, component(a, seed), k, src, dst, turn)
        out.put(name, pic, box, B_SMEAR.get(name), m=[[round(float(v), 5) for v in r] for r in M])
    out.done()
    return out


if __name__ == "__main__":
    skin = sys.argv[1] if len(sys.argv) > 1 else ""
    if skin:
        s, b = outfit("santa", skin), outfit("brutus", skin)
        print(skin, "santa", len(s.meta), "brutus", len(b.meta), "pieces")
        sys.exit()
    rope_tile()
    s, b = santa(), brutus()
    print("santa", len(s.meta), "brutus", len(b.meta), "pieces")
