"""Santa's beard, keyed out of every drawing of him by colour, and how far each hair of it may move (owner, 2026-12-22: "his
beard ... is stretching his face and his whole beard isnt animated only half ... color key the beard vs skin to better mask it").

Before, a beard was "everything below a line": the band took his lips, his cheeks and his cigar with it, and its upper half, up the
cheeks to the ears, never moved. Now:
  1. hair = cream, white and the lilac of its shadows (low saturation); skin, lips, hat, gold, tobacco and glass are not
  2. the ink between two of them goes to whichever is nearer; the largest patch of hair is the beard (with the mustache and the
     hair by his ears on it), its holes filled; teeth, brows and the pom-pom are patches of their own and stay his head's
  3. a pixel's weight comes from how far it is THROUGH THE HAIR from the nearest thing that is not hair: nothing at the skin, a
     little in the mustache, all of it at the tips - on the cheeks as much as at the chin

  <python> tools/slayride/chars/cut_beard.py      -> parts_act/beard.npz ("<piece>": 0 at the skin .. 200 at its farthest tips, 1/2 scale)
                                                     and qa/beard_mask.jpg to look at. char_rig.py reads it: ("beard", piece, d0, d1)"""
import json, os

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "art", "slayride", "chars", "santa")
# where to look (px of the piece itself), and what in there is white but not beard (the pom-pom, a cuff, shirt cloth)
LOOK = {
    "h_away": dict(no=[("disc", 448, 188, 62)]), "h_look": dict(no=[("disc", 54, 240, 56)]), "h_front": dict(no=[("disc", 52, 233, 56)]),
    "h_peer": dict(no=[("disc", 50, 222, 56)]), "h_laugh": dict(no=[("disc", 46, 142, 56)]), "h_blow": dict(no=[("disc", 50, 247, 56)]),
    "h_roar": dict(no=[("disc", 50, 233, 56)]),
    # ("hold": his nose and the far end of his mustache - the skin that holds them is a sliver too small to be found)
    "p_lean": dict(box=(700, 90, 1262, 580), no=[("disc", 742, 262, 66)], hold=[(1227, 329, 48), (1157, 294, 34)]),
    "p_laugh": dict(box=(180, 30, 740, 370), hold=[(460, 79, 48), (369, 93, 36), (306, 163, 34)]),
    "p_rain": dict(box=(470, 130, 830, 520), hold=[(615, 245, 44), (680, 230, 46), (735, 262, 30)]),
    "p_rodeo": dict(box=(250, 200, 640, 480), hold=[(490, 260, 40), (428, 247, 32)]),
    "p_whip": dict(box=(560, 130, 960, 560), hold=[(904, 243, 44), (850, 227, 32)]),
}


def key(rgb):
    """1 hair, 2 not hair, 0 ink (undecided)"""
    c = rgb.astype(np.float32) / 255; mx, mn = c.max(-1), c.min(-1); s = (mx - mn) / (mx + 1e-6)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    ink = mx < .5                                                 # (the black fur's grey hairs too: the beard's shadows are lighter)
    lilac = (b >= g - .02) & (r - g < .1)                         # the shadow side of a lock
    cream = (r - g < .118) & (g - b < .21) & (mx > .66)           # skin has far more red over green, gold far less blue
    hair = ~ink & (lilac | cream)
    return np.where(ink, 0, np.where(hair, 1, 2)).astype(np.uint8)


def beard(name, im):
    """(hair, face): every patch of hair with the ink inside it, and what of him holds it"""
    a = im[..., 3] > 100; k = key(cv2.bilateralFilter(im[..., :3], 5, 40, 3)); k[~a] = 3; H, W = a.shape; L = LOOK[name]
    yy, xx = np.mgrid[0:H, 0:W]; ok = a.copy(); off = np.zeros_like(a)
    if "box" in L:
        x0, y0, x1, y1 = L["box"]; ok &= (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
    for _, x, y, r in L.get("no", []): off |= np.hypot(xx - x, yy - y) < r
    # each pixel asks its neighbourhood: more hair or more of the other, ink not counted - and where nearly all is ink it is the
    # black fur of his hat or coat
    vote = lambda m, s: cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)
    fur = vote(k == 0, 6) > .74
    hair = (vote(k == 1, 3.2) > vote((k == 2) & ~fur, 3.2)) & ~fur & ok & ~off
    def patches(m, least):
        n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4); keep = st[:, 4] >= least; keep[0] = False
        return keep[lab]
    hair = patches(hair, 500); other = a & ~hair
    hair |= (other & ~patches(other, 330)) & ok & ~off                      # a hole smaller than a lip
    solid = cv2.morphologyEx((ok & ~hair & ~off).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))) > 0
    return hair, patches(solid, 900)                                       # (opened: the outline round his locks holds nothing)


def through(m, a, face):
    """How far through the hair m each of its pixels is from the face (what of the head is not hair)"""
    dist = np.full(m.shape, 1e6, np.float32); dist[face] = 0; k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    go = m | face; cross = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)); cur = face.copy(); d = 0.0
    for i in range(700):                                            # (octagon steps: a cross, then a square)
        nxt = (cv2.dilate(cur.astype(np.uint8), cross if i % 2 else np.ones((3, 3), np.uint8)) > 0) & go
        d += 1.08; new = nxt & ~cur
        if not new.any(): break
        dist[new] = d; cur = nxt
    return np.where(m & (dist < 1e5), dist, 0)


def main():
    out, tiles, tops = {}, [], {}
    for name in LOOK:
        im = np.array(Image.open(os.path.join(D, "parts_act", name + ".png")).convert("RGBA")); a = im[..., 3] > 100
        m, face = beard(name, im); h, w = m.shape; s = 2; c = im[..., :3].astype(np.float32)
        if name[0] == "p":                     # the coat, shirt and chains it hangs over do not hold it: only the head's own bits do
            r, g, b = c[..., 0], c[..., 1], c[..., 2]; k = key(cv2.bilateralFilter(im[..., :3], 5, 40, 3))
            skin = (k == 2) & (r > 140) & (r - g > 30) & (r - g < 130) & (g > 60) & (g - b < 60) & (g - b > -10)
            near = cv2.GaussianBlur((skin & face).astype(np.float32), (0, 0), 7) > .38
            n, lab, st, cen = cv2.connectedComponentsWithStats((near & face).astype(np.uint8), connectivity=4); keep = st[:, 4] > 900; keep[0] = False
            face = keep[lab]
            for x, y, q in LOOK[name]["hold"]: face |= np.hypot(np.mgrid[0:h, 0:w][1] - x, np.mgrid[0:h, 0:w][0] - y) < q
        dist = through(m, a, face)
        # round the beard: the air by a head's locks goes with them (a mesh is coarser than an outline); on a whole-body drawing the coat
        # and chains right under them give a little, less and less over 90 px. The face stays at nothing
        got = dist > 0; far, idx = cv2.distanceTransformWithLabels((~got).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        val = np.zeros(idx.max() + 1, np.float32); val[idx[got]] = dist[got]; wide = val[idx] * (1 if name[0] == "h" else np.clip(1 - far / 90, 0, 1))
        wide = cv2.GaussianBlur(np.where(face, 0, wide), (0, 0), 4) * (1 - np.clip(cv2.GaussianBlur(face.astype(np.float32), (0, 0), 3) * 1.6, 0, 1))
        top = float(np.percentile(dist[got], 99)); tops[name] = round(top)
        out[name] = np.clip(cv2.resize(wide / top * 200, (max(1, w // s), max(1, h // s)), interpolation=cv2.INTER_AREA), 0, 255).astype(np.uint8)
        v = c.copy(); t = np.clip(wide / top, 0, 1)[..., None]
        col = np.array([40, 120, 255.]) * (1 - t) + np.array([255, 60, 0.]) * t
        v[m] = (v * .45 + col * .55)[m]; v[face & ~m] = (v * .7 + np.array([0, 200, 60.]) * .3)[face & ~m]; v[~a] = (60, 60, 70)
        if "box" in LOOK[name]: x0, y0, x1, y1 = LOOK[name]["box"]; v = v[y0:y1, x0:x1]
        t = Image.fromarray(v.astype(np.uint8)); t.thumbnail((400, 400)); tiles.append(t)
        print(f"{name}: beard {m.sum()} px, farthest {top:.0f} px from the skin", flush=True)
    np.savez_compressed(os.path.join(D, "parts_act", "beard.npz"), **out)
    sheet = Image.new("RGB", (1640, 1230), (30, 30, 36))
    for i, t in enumerate(tiles): sheet.paste(t, (5 + i % 4 * 410, 5 + i // 4 * 410))
    os.makedirs(os.path.join(D, "qa"), exist_ok=True); sheet.save(os.path.join(D, "qa", "beard_mask.jpg"), quality=90)


if __name__ == "__main__":
    main()
