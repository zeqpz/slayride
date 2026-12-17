"""Slay Ride rig v3 layers (2026-12-16, owner: "the animations should be smoother animated with deform slightly instead
of splitting parts up we need to connect the nodes and stretch the image ... so theres no gaps inbetween body parts" and
"Split up santa's fingers to make some of them move dynamically").

v2 (cut_parts.py) cut Santa into a body, a head, two forearms, a sleeve and a chain, and Brutus into a body, head, tail
and leash: separate meshes that parted at every joint. v3 keeps a picture in ONE piece wherever the drawing is one
piece, so char_rig.py can bend it like rubber across a band of blended weights:

  santa   body      hat, head, beard, coat, legs and boots: the master itself, except under the layers that really lie
                    over it (filled: the redrawn base under the hanging forearm and its chain and under the beckoning
                    arm's fur cuff - its upper sleeve; fur grown into the lapel under the beckoning forearm)
          arm_l     the hanging arm as one piece: sleeve, fur cuff, tattooed forearm, fist and chain (its shoulder moves
                    exactly as the body under it - char_rig.py "@body")
          cuff_r    the beckoning arm's fur cuff round his elbow (and the fur grown into it under the forearm): rigid on
                    the upper arm, it slides over the coat as the arm rises instead of stretching it (2026-12-16)
          fore_r    the beckoning forearm, watch, back of the hand and thumb, with the fingers cut out of it and the
                    knuckle side of where they were filled with the hand's own skin (a finger that moves shows hand
                    behind it, never a hole), the web between thumb and index kept and an ink edge down the thumb's
                    side (hidden under the index at rest; the thumb jabbed out keeps its outline)
          f_pinky, f_ring, f_middle, f_index   the four fingers (each owns its whole ink outline, the one in front last)
          (fore_r_hold / fore_r_flick, the coin-flip hands, stay as cut_hands.py cut them)
  brutus  body      head, antlers, ruff, body, legs and tail: the master, the leash's track inpainted
          leash     the chain from his collar ring to the snow

  .venv/Scripts/python.exe tools/slayride/chars/cut_v3.py [santa] [brutus]
-> art/slayride/chars/<char>/parts_v3/<layer>.png (cropped, box in parts.json) + fields.npz (the weight fields,
   quarter res; blurred over the drawn pixels only and carried out into the air from the nearest drawn pixel, so an
   outline is wholly on its bone and never lags its region) + art/slayride/chars/<char>/qa/v3_cut.png (master | rebuilt | body alone | the layers on their own) and
   santa/qa/v3_fingers.png (the hand's partition and the palm's fill)."""
import heapq, json, os, sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_parts as cp  # noqa: E402

OUT = cp.OUT
FS = cp.FIELD_SCALE

# the four fingers of the beckoning hand (master px): a core line from just under the nail to the knuckle under the
# ring - the flood that splits the hand starts there - and the joints the rig bends at (MCP knuckle, PIP, DIP, tip)
FINGERS = {
    "f_pinky": dict(core=[(753, 338), (764, 372), (778, 408)], joints=[(786, 428), (774, 386), (763, 357), (751, 327)]),
    "f_ring": dict(core=[(780, 312), (792, 344), (806, 381), (812, 396)], joints=[(818, 410), (801, 366), (789, 334), (778, 301)]),
    "f_middle": dict(core=[(807, 292), (822, 322), (848, 366), (858, 384)], joints=[(866, 398), (838, 346), (819, 313), (805, 284)]),
    "f_index": dict(core=[(846, 284), (862, 306), (887, 344), (898, 362)], core2=[(878, 340), (911, 334)], joints=[(905, 378), (877, 326), (860, 298), (842, 272)]),
}
LEASH_PATH = [(490, 585), (492, 620), (488, 652), (548, 690), (552, 730), (560, 770), (562, 800), (555, 840),
              (548, 880), (540, 920), (533, 950), (540, 980), (575, 990), (615, 992)]
LEASH_BELL = [(438, 648), (540, 648), (548, 700), (552, 742), (436, 742), (432, 700)]
FINGER_ORDER = ["f_pinky", "f_ring", "f_middle", "f_index"]          # back to front
THUMB = dict(core=[(944, 258), (932, 300), (916, 344)], joints=[(912, 384), (928, 318), (948, 250)],
             poly=[(895, 300), (918, 262), (936, 238), (958, 240), (962, 272), (950, 318), (938, 360), (930, 398),
                   (904, 404), (898, 360)])
# the palm's side of the knuckle line (MCP joints of the four fingers, run on past the pinky and to the thumb's root):
# the skin filled in under the fingers is opaque there and gone 24 px past it
# the web between the thumb and the index finger, under the index's thumb side (index MCP to its middle joint)
WEB_POLY = [(904, 396), (884, 340), (872, 312), (892, 296), (900, 330), (902, 370)]
KNUCKLE_POLY = [(722, 464), (786, 428), (818, 410), (866, 398), (905, 378), (944, 360), (980, 700), (700, 700)]
PALM_CORE = [(768, 436), (796, 420), (826, 410), (856, 400), (884, 388), (910, 382), (930, 420), (936, 470),
             (930, 640), (780, 640), (766, 500)]
# the beckoning arm's fur cuff (2026-12-16, owner: "Fix the coat stretch under santa's raised arm"): the ring of fur round
# his elbow, a little outside its drawn edge (the red sleeve and coat beside it are cut off by colour). In the body it
# pulled the coat under it like rubber whenever the arm rose (x17 a triangle in the toss); as its own layer it slides over
# the coat, and under it the body shows the base's sleeve - the upper arm, drawn.
CUFF_POLY = [(770, 392), (830, 386), (904, 378), (962, 390), (1022, 426), (1036, 560), (1024, 708), (944, 750), (836, 744),
             (756, 730), (712, 650), (722, 470), (748, 424)]
# the coat the raised arm hitches up with it (char_rig.py "arm_r" on the body, at most ARM_R_COAT): round the elbow, gone
# ~330 px from it, off the shirt and belly (left of x 600-680)
ARM_R_COAT = .35


def ramp(v, a, b):
    u = np.clip((v - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


# ---- weight fields that know the silhouette. A field blurred as a plain picture fades out where its region meets the
# AIR as much as where it meets the next region, so the outline of a hat or a thumb is only half on its bone and lags
# (stretches) when it turns; blurred over the drawn pixels only (normalized), a field fades only between drawn regions,
# and air_snap() then gives every transparent pixel the value of the drawn pixel nearest it (the mesh's edge vertices,
# out in the air, move with the outline they border).

def nsoft(mask, s, drawn):
    d = drawn.astype(np.float32)
    num = cv2.GaussianBlur(mask.astype(np.float32) * d, (0, 0), s)
    den = cv2.GaussianBlur(d, (0, 0), s)
    return np.where(den > 1e-3, num / np.maximum(den, 1e-3), mask.astype(np.float32))


def nfield(shape, spec, drawn, masks=None):
    """cut_parts.field() with its polygons' and ellipses' blurs normalized over the drawn pixels."""
    f = np.ones(shape[:2], np.float32)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32)
    for t in spec:
        if t[0] == "poly":
            m = cp.poly_mask(shape, t[1])
            f *= nsoft(m, t[2], drawn) if t[2] > 0 else m
        elif t[0] == "ellipse":
            cx, cy, rx, ry = t[1]
            f *= nsoft(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1, t[2], drawn)
        else:
            f *= cp.field(shape, [t], masks)
    return np.clip(f, 0, 1)


def air_snap(fields, drawn):
    # (OpenCV's labelled distance transform: every pixel gets the label of the drawn pixel nearest it)
    _, lab = cv2.distanceTransformWithLabels((~drawn).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    src = np.zeros(lab.max() + 1, np.int64)
    flat = np.flatnonzero(drawn.ravel())
    src[lab.ravel()[flat]] = flat
    near = src[lab.ravel()]
    air = ~drawn.ravel()
    for k, a in fields.items():
        a = a.ravel().copy()
        a[air] = a[near[air]]
        fields[k] = a.reshape(drawn.shape)
    return fields


def thick_line(shape, pts, w):
    m = np.zeros(shape[:2], np.uint8)
    cv2.polylines(m, [np.int32(pts)], False, 1, thickness=w)
    return m.astype(bool)


def flood(elev, markers, inside):
    """Priority flood (Meyer's watershed) from labelled markers over `inside`, lowest elevation first: regions meet
    on the ridges - here the drawing's ink lines between the fingers."""
    H, W = elev.shape
    lab = markers.copy()
    heap = []
    ys, xs = np.nonzero(lab > 0)
    for y, x in zip(ys, xs):
        heapq.heappush(heap, (float(elev[y, x]), int(y), int(x)))
    while heap:
        e, y, x = heapq.heappop(heap)
        l = lab[y, x]
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < H and 0 <= xx < W and inside[yy, xx] and lab[yy, xx] == 0:
                lab[yy, xx] = l
                heapq.heappush(heap, (max(e, float(elev[yy, xx])), yy, xx))
    return lab


def grow_ink(region, master, px, limit):
    """`region` grown `px` px through dark (ink) pixels only, inside `limit`."""
    lum = master[..., :3].astype(np.float32).mean(-1)
    ink = lum < 90
    r = region.copy()
    for _ in range(px):
        r = ((cv2.dilate(r.astype(np.uint8), cp.disk(1)) > 0) & (ink | r)) & limit
    return r


def mirror_fill(img, mask, bad):
    """Fill `mask` row by row with the drawing on either side of it reflected in (texture, not a blur): pixel x of a run
    [a, b] takes the pixel as far left of a as it is right of it, and the one as far right of b, blended by where it
    lies in the run. A source that is `bad` (the chain's own gold) or outside the drawing falls back to a Telea fill."""
    H, W = mask.shape
    tel = cp.inpaint(img, mask, 9)
    out = img.copy()
    src = img.astype(np.float32)
    okp = (img[..., 3] > 200) & ~bad & ~mask
    for y in np.nonzero(mask.any(1))[0]:
        row = mask[y]
        xs = np.nonzero(row)[0]
        cuts = np.nonzero(np.diff(xs) > 1)[0]
        for run in np.split(xs, cuts + 1):
            a, b = int(run[0]), int(run[-1])
            n = b - a + 1
            for x in run:
                t = (x - a + .5) / n
                xl, xr = a - 1 - (x - a), b + 1 + (b - x)
                acc, wt = np.zeros(4, np.float32), 0.0
                for xx, w in ((xl, 1 - t), (xr, t)):
                    if 0 <= xx < W and okp[y, xx]:
                        acc += src[y, xx] * w; wt += w
                out[y, x] = (acc / wt).astype(np.uint8) if wt > .25 else tel[y, x]
    # soften the seam down the middle a touch (the two reflections meet there)
    blur = cv2.GaussianBlur(out.astype(np.float32), (0, 0), 1.2)
    out[mask] = blur[mask].astype(np.uint8)
    return out


def layer_from(master, mask, s=cp.FEATHER):
    out = master.copy()
    out[..., 3] = (np.clip(cp.soft(mask, s), 0, 1) * master[..., 3]).astype(np.uint8)
    return out


def save_layers(name, layers, order, fields, master):
    d = os.path.join(OUT, name, "parts_v3")
    os.makedirs(d, exist_ok=True)
    H, W = master.shape[:2]
    meta = dict(art=[W, H], order=order, parts={}, version=3)
    rebuilt = np.zeros_like(master)
    for p in order:
        pic, box = cp.crop(layers[p])
        Image.fromarray(pic).save(os.path.join(d, p + ".png"))
        meta["parts"][p] = dict(box=box)
        cp.over(rebuilt, layers[p])
    fl = {}
    for f, a in fields.items():
        fl[f] = (cv2.resize(np.clip(a, 0, 1), (W // FS, H // FS), interpolation=cv2.INTER_AREA) * 255).round().astype(np.uint8)
    np.savez_compressed(os.path.join(d, "fields.npz"), **fl)
    meta["fields"] = dict(names=list(fl), scale=FS)
    json.dump(meta, open(os.path.join(d, "parts.json"), "w"), indent=1)
    qa = os.path.join(OUT, name, "qa")
    os.makedirs(qa, exist_ok=True)
    bg = np.zeros((H, W * 4, 4), np.uint8); bg[..., :3] = (60, 64, 80); bg[..., 3] = 255
    others = np.zeros_like(master)
    for p in order[1:]:
        cp.over(others, layers[p])
    for i, im in enumerate((master, rebuilt, layers[order[0]], others)):
        tile = bg[:, i * W:(i + 1) * W].copy(); cp.over(tile, im); bg[:, i * W:(i + 1) * W] = tile
    Image.fromarray(bg).convert("RGB").resize((W * 2, H // 2), Image.LANCZOS).save(os.path.join(qa, "v3_cut.png"))
    diff = np.abs(rebuilt[..., :3].astype(int) - master[..., :3].astype(int)).mean(-1)[master[..., 3] > 200]
    print(f"  {name}: {len(order)} layers; rebuilt vs master mean abs diff {diff.mean():.2f}, >24: {(diff > 24).mean() * 100:.2f}% px")
    return meta


def cuff_cut(body, base):
    """The beckoning arm's fur cuff in `body` (the master, the fur grown in under the forearm): the solid fur inside
    CUFF_POLY that is not the red of the sleeve and coat beside it, grown 4 px through anything not red to take its tufts
    and ink. Returns it and the body with the base under it: all base, 3 px past the cuff's edge (its outline leaves
    nothing behind in the air or on the coat when it moves) - except where the cut runs through fur (the shoulder's and
    the lapel's fur meet the cuff's at its top-left): there that fur carries on 8 px in under the cuff, fading into the
    base, so the base's red never shows through the cut's feathered edge at rest."""
    R, G, B = [body[..., i].astype(np.int32) for i in range(3)]
    red = (R > 100) & (R - G > 50) & (R - B > 35)
    pm = cp.poly_mask(body.shape, CUFF_POLY)
    cand = (body[..., 3] > 128) & ~red & pm
    core = cv2.morphologyEx(cand.astype(np.uint8), cv2.MORPH_OPEN, cp.disk(3)) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8), connectivity=8)
    core = cp.fill_holes(lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))
    near_poly = cv2.dilate(pm.astype(np.uint8), cp.disk(14)) > 0
    cuff = core.copy()
    for _ in range(4):
        cuff = (cv2.dilate(cuff.astype(np.uint8), cp.disk(1)) > 0) & (body[..., 3] > 8) & ~red & near_poly
    cuff = cp.fill_holes(cv2.morphologyEx(cuff.astype(np.uint8), cv2.MORPH_CLOSE, cp.disk(1)) > 0)
    lum = body[..., :3].astype(np.float32).mean(-1)
    fur_out = (body[..., 3] > 128) & ~red & ~cuff & (lum < 110)
    fur_out = cv2.morphologyEx(fur_out.astype(np.uint8), cv2.MORPH_OPEN, cp.disk(3)) > 0      # fur, not ink lines
    fur_out &= cv2.dilate(cuff.astype(np.uint8), cp.disk(6)) > 0
    near = np.clip(cp.soft(cv2.dilate(fur_out.astype(np.uint8), cp.disk(10)) > 0, 4), 0, 1)
    t_in = cp.soft(cv2.erode(cuff.astype(np.uint8), cp.disk(8)) > 0, 3)
    t = np.clip(cp.soft(cv2.dilate(cuff.astype(np.uint8), cp.disk(3)) > 0, cp.FEATHER) * (1 - near * (1 - t_in)), 0, 1)
    # The base's sleeve under it, but only inside a smooth line ~8 px in from the cuff's edge, or where it carries on the
    # coat beside the cuff: drawn out to the cuff's tufts it showed at rest as a red smear in the air under the cuff, and
    # uncovered as a ragged red edge. Where that line cuts the base's sleeve, the cut is inked like the drawing's own edges.
    inner = cv2.morphologyEx(cuff.astype(np.uint8), cv2.MORPH_CLOSE, cp.disk(12))
    inner = cp.soft(cv2.erode(inner, cp.disk(8)) > 0, 4) > .5
    coat = (body[..., 3] > 128) & ~cuff
    allow = np.clip(cp.soft(inner | (cv2.dilate(coat.astype(np.uint8), cp.disk(10)) > 0), 1.0), 0, 1)
    under = base.copy()
    under[..., 3] = (base[..., 3] * allow).astype(np.uint8)
    out = cp.lerp_rgba(body, under, t)
    a = out[..., 3] / 255.0
    cut = (a > .5) & (cv2.dilate(((a < .5) & (base[..., 3] > 128)).astype(np.uint8), cp.disk(2)) > 0) & (t > .5)
    ink = cp.soft(cut, .7)[..., None] * .85
    out[..., :3] = (out[..., :3] * (1 - ink) + 14 * ink).astype(np.uint8)
    print(f"  cuff: {int(cuff.sum())} px; the shoulder's fur carried in under it along {int((fur_out & ~cuff).sum())} px; "
          f"the base's sleeve cut and inked along {int(cut.sum())} px")
    return cuff, out


# ---------------------------------------------------------------------------------------------- Santa

def santa():
    C = cp.SANTA
    master = cp.clean(cp.load(C["master"]))
    base, stat = cp.fit(cp.clean(cp.load(C["base"])), master)
    print("santa base fit", stat)
    H, W = master.shape[:2]
    alpha = master[..., 3] > 0
    P = C["pieces"]
    m_head = cp.seg_mask(master, P["head"])
    m_fore_r = cp.seg_mask(master, P["fore_r"])
    m_fore_l = cp.seg_mask(master, P["fore_l"])
    # the chain: its gold, grown through its ink, inside its polygon (v2 took the polygon whole, and a scrap of the coat's
    # fur with it)
    chain_poly = cp.poly_mask(master.shape, P["chain_l"]["poly"]) & alpha
    m_chain = cp.classes(master, ["gold", "goldshade"]) & chain_poly
    m_chain = grow_ink(cv2.dilate(m_chain.astype(np.uint8), cp.disk(1)) > 0, master, 5, chain_poly)
    m_chain = cv2.morphologyEx(m_chain.astype(np.uint8), cv2.MORPH_CLOSE, cp.disk(3)) > 0
    m_chain = cp.fill_holes(m_chain) & chain_poly
    m_sleeve = cp.poly_mask(master.shape, P["sleeve_l"]["poly"]) & alpha
    m_arm = m_sleeve | m_fore_l | m_chain
    m_arm = cv2.morphologyEx(m_arm.astype(np.uint8), cv2.MORPH_CLOSE, cp.disk(2)) > 0
    m_arm &= alpha

    # ---- the hand: fingers, thumb and palm split along the ink between them
    x0, y0, x1, y1 = 700, 200, 990, 660
    roi = m_fore_r[y0:y1, x0:x1]
    lum = cv2.GaussianBlur(master[y0:y1, x0:x1, :3].astype(np.float32).mean(-1), (0, 0), 1.0)
    elev = 255 - lum
    mk = np.zeros(roi.shape, np.int32)
    names = FINGER_ORDER + ["thumb", "palm"]
    for i, f in enumerate(FINGER_ORDER):
        mk[thick_line(roi.shape, np.array(FINGERS[f]["core"]) - [x0, y0], 9) & roi] = i + 1
        if FINGERS[f].get("core2"):                          # (the index's ring runs on under the thumb's root)
            mk[thick_line(roi.shape, np.array(FINGERS[f]["core2"]) - [x0, y0], 5) & roi] = i + 1
    mk[thick_line(roi.shape, np.array(THUMB["core"]) - [x0, y0], 9) & roi] = 5
    pc = cp.poly_mask(roi.shape, np.array(PALM_CORE) - [x0, y0]) & roi
    mk[pc & (mk == 0)] = 6
    lab = flood(elev, mk, roi)
    # a flood that ran on along an ink line (the index's ran up the thumb's outline) is cut back to the finger's body:
    # each finger opened (no strands thinner than ~6 px), its marker's piece kept, the rest given to the palm
    # ... and a strand goes to whichever body is nearest (the thumb's outline to the thumb, a fingertip's to its finger)
    stray = np.zeros(roi.shape, bool)
    for i in range(1, 7):
        m = lab == i
        mo = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, cp.disk(3))
        n, cc = cv2.connectedComponents(mo)
        ids = np.unique(cc[(mk == i) & (mo > 0)])
        mo = np.isin(cc, ids[ids > 0])
        stray |= m & ~mo
    lab[stray] = 0
    dist = np.stack([cv2.distanceTransform((lab != i).astype(np.uint8), cv2.DIST_L2, 5) for i in range(1, 7)])
    lab[stray] = 1 + np.argmin(dist[:, stray], 0)
    full = np.zeros((H, W), np.int32)
    full[y0:y1, x0:x1] = lab
    fmask = {f: full == i + 1 for i, f in enumerate(FINGER_ORDER)}
    palm_lab = (full == 5) | (full == 6)
    # each finger owns its whole outline: grown through the shared ink line into its neighbours (so a finger moved off
    # its neighbour leaves both their edges inked); at its foot it reaches ~8 px into the palm and fades out there (the
    # same picture over the same picture, moving as one: char_rig.py roots it on the palm's weights)
    flayers, fvis = {}, {}
    for f in FINGER_ORDER:
        m = grow_ink(fmask[f], master, 4, m_fore_r)
        foot = cv2.dilate(m.astype(np.uint8), cp.disk(8)) > 0
        foot &= palm_lab & m_fore_r
        a = np.maximum(cp.soft(m, 1.0), cp.soft(foot, 4.0) * foot)
        a = np.clip(a, 0, 1) * (master[..., 3] / 255.0)
        pic = master.copy()
        pic[..., 3] = (a * 255).astype(np.uint8)
        flayers[f] = pic
        fvis[f] = m
    fing = np.zeros((H, W), bool)
    for f in FINGER_ORDER:
        fing |= fvis[f]
    # the palm under the fingers: the hand's own skin carried in (inpainted from the knuckles and the back of the hand),
    # a little darker (in the fingers' shade), opaque up to 8 px past the knuckle line and gone 24 px past it (KNUCKLE_POLY)
    # - a finger curled off its spot shows hand at its root and the air behind it at its tip, never a hole
    palm = master.copy()
    region = fing & ~palm_lab
    # (skin only: an inpaint carried the rings' gold and the coat's red in under the fingers)
    sk = cp.classes(master[y0:y1, x0:x1], ["skin"]) & ~region[y0:y1, x0:x1] & roi
    wsk = cv2.GaussianBlur(sk.astype(np.float32), (0, 0), 9)
    ip = master[y0:y1, x0:x1].copy()
    mean = master[y0:y1, x0:x1, :3][sk].astype(np.float32).mean(0)
    for c in range(3):
        num = cv2.GaussianBlur(master[y0:y1, x0:x1, c].astype(np.float32) * sk, (0, 0), 9)
        ip[..., c] = np.clip((num + mean[c] * .03) / (wsk + .03), 0, 255).astype(np.uint8)
    bulk = cv2.morphologyEx(palm_lab[y0:y1, x0:x1].astype(np.uint8), cv2.MORPH_OPEN, cp.disk(5))
    dpalm = cv2.distanceTransform((bulk == 0).astype(np.uint8), cv2.DIST_L2, 5)
    # how far past the knuckles (the palm's side of the line through the four MCP joints, not the thumb: measured from
    # the thumb, a curled index finger left a faint skin ghost in the air where its tip had been)
    kp = np.zeros((H, W), np.uint8)
    cv2.fillPoly(kp, [np.array(KNUCKLE_POLY, np.int32)], 1)
    dk = cv2.distanceTransform((kp[y0:y1, x0:x1] == 0).astype(np.uint8), cv2.DIST_L2, 5)
    keep = 1 - ramp(dk, 8, 24)
    shade = .78 + .22 * (1 - ramp(dpalm, 0, 30))
    sub = palm[y0:y1, x0:x1]
    r = region[y0:y1, x0:x1]
    sub[r, :3] = (ip[r, :3].astype(np.float32) * shade[r, None]).astype(np.uint8)
    pal_a = np.where(r, keep * 255, sub[..., 3].astype(np.float32))
    sub[..., 3] = pal_a.astype(np.uint8)
    palm[y0:y1, x0:x1] = sub
    # the thumb's web and its own outline: the ink between the thumb and the index finger went to the finger, and the
    # fill above the knuckles is gone - so a thumb jabbed out left the index's outline behind and opened air between
    # them. Under the index finger (hidden at rest) the palm keeps an opaque web of skin from the knuckles up to the
    # index's middle joint, and an ink edge down the thumb's side
    thumb_m = cp.poly_mask(master.shape, THUMB["poly"]) & palm_lab
    web = cp.soft(cp.poly_mask(master.shape, WEB_POLY), 2) * region
    wa = np.maximum(palm[..., 3] / 255.0, web)
    palm[..., 3] = np.where(region, wa * 255, palm[..., 3]).astype(np.uint8)
    edge = (cv2.dilate(thumb_m.astype(np.uint8), cp.disk(3)) > 0) & ~thumb_m & region
    ink = np.median(master[..., :3][(master[..., :3].max(-1) < 60) & (master[..., 3] > 200) & m_fore_r], axis=0)
    ea = cp.soft(edge, .8) * (cv2.dilate(region.astype(np.uint8), cp.disk(1)) > 0)
    for c in range(3):
        palm[..., c] = (palm[..., c] * (1 - ea) + ink[c] * ea).astype(np.uint8)
    palm[..., 3] = np.maximum(palm[..., 3], (ea * 255).astype(np.uint8))
    a = cp.soft(m_fore_r & ~region, cp.FEATHER) * (master[..., 3] / 255.0)
    a = np.maximum(a, np.where(region, palm[..., 3] / 255.0, 0) * cp.soft(m_fore_r, cp.FEATHER))
    palm[..., 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)

    # ---- the body: the master, and under the two layers that move off it what shows there
    body = master.copy()
    reg = cv2.dilate((m_fore_l | m_chain).astype(np.uint8), cp.disk(3)) > 0
    body = cp.lerp_rgba(body, base, cp.soft(reg, 1.2))
    under_all = reg.copy()
    F = C["fills"]["cuff"]
    fur, _ = cp.tufted(master.shape, F["fur"], 11)
    reg = cv2.dilate(m_fore_r.astype(np.uint8), cp.disk(3)) > 0
    under = cp.fur_fill(master, cv2.dilate(reg.astype(np.uint8), cp.disk(8)) > 0, fur, F["src_box"], 5)
    body = cp.lerp_rgba(body, under, cp.soft(reg, 1.2))
    under_all |= reg
    n, lab2, st, _ = cv2.connectedComponentsWithStats((body[..., 3] > 8).astype(np.uint8), connectivity=8)
    if n > 2:
        area = st[:, cv2.CC_STAT_AREA]
        inside = np.bincount(lab2[under_all], minlength=n)
        drop = (area < .01 * area[1:].max()) & (inside > .5 * area)
        drop[0] = False
        body[drop[lab2]] = 0
        print(f"  body: {int(drop.sum())} loose scraps of fill dropped")

    # ---- the fur cuff round the beckoning elbow, off the body onto its own layer (with the fur grown into it under the
    # forearm above), and under it the base's sleeve: the coat no longer stretches when the arm rises, the cuff slides
    # over it
    cuff, under_cuff = cuff_cut(body, base)
    cuff_layer = body.copy()
    cuff_layer[..., 3] = (np.clip(cp.soft(cuff, cp.FEATHER), 0, 1) * body[..., 3]).astype(np.uint8)
    body = under_cuff

    layers = {"body": body, "arm_l": layer_from(master, m_arm), "cuff_r": cuff_layer, "fore_r": palm}
    layers.update(flayers)
    order = ["body", "arm_l", "cuff_r", "fore_r"] + FINGER_ORDER

    # ---- weight fields (art px; char_rig.py stacks them)
    fields = {}
    drawn = master[..., 3] > 8
    for f in ("coat_l", "coat_r", "belly", "shoulder_l", "shoulder_r", "arm_l", "arm_r", "hat", "pompom"):
        fields[f] = nfield(master.shape, C["fields"][f], drawn)
    yy = np.mgrid[0:H, 0:W][0].astype(np.float32)
    # (the head reaching out into the air round it first: its erode-and-soften below fades it only toward the collar)
    hm = (m_head | ((cv2.dilate(m_head.astype(np.uint8), cp.disk(30)) > 0) & ~drawn)).astype(np.uint8)
    # the neck carries the collar round the head a little way (a head turn bends the fur instead of opening it); the
    # head is the face, hat and upper beard, fading down the beard so its tips stay near his chest (the beard, hair,
    # takes the stretch, not the gold chains under it)
    fields["neck"] = nsoft(cv2.dilate(hm, cp.disk(12)) > 0, 26, drawn)
    fields["head"] = cp.soft(cv2.erode(hm, cp.disk(5)) > 0, 12) * (1 - .62 * ramp(yy, 318, 478))
    fields["beard"] = nfield(master.shape, [("poly", [(300, 300), (420, 292), (520, 300), (640, 296), (740, 300),
                                                         (720, 420), (610, 492), (320, 492)], 18), ("y", 300, 450)], drawn) * .55
    fields["thumb"] = nsoft(cp.poly_mask(master.shape, THUMB["poly"]) & m_fore_r, 3, drawn)
    # the coat round the raised arm (its upper sleeve, under the cuff, and the coat below it) hitched up a little as the
    # elbow rises: a wide, gentle pull, so no band of it has to take the whole lift (the cuff itself is rigid on arm_r)
    # (no cut-off above the elbow: the collar is the neck's and the head's, painted over it in char_rig.py, and a ramp
    # there crushed the sleeve's top under the hand to a sliver whenever the arm rose)
    xx = np.mgrid[0:H, 0:W][1].astype(np.float32)
    fields["arm_r_coat"] = ARM_R_COAT * (1 - ramp(np.hypot(xx - 870, yy - 580), 70, 330)) * ramp(xx, 600, 680)
    # the fist's fingers round the chain (a squeeze in the big moments)
    fields["grip_l"] = nfield(master.shape, [("poly", [(0, 910), (60, 896), (128, 900), (136, 960), (112, 1004),
                                                        (40, 1006), (0, 990)], 6)], drawn)
    air_snap(fields, drawn)
    meta = save_layers("santa", layers, order, fields, master)
    meta["fingers"] = {f: FINGERS[f]["joints"] for f in FINGER_ORDER}
    meta["thumb"] = THUMB["joints"]
    json.dump(meta, open(os.path.join(OUT, "santa", "parts_v3", "parts.json"), "w"), indent=1)
    # the hand's check: the partition on the drawing, and the palm with its fill alone
    crop = (slice(y0, y1), slice(x0, x1))
    col = np.array([(230, 60, 60), (60, 200, 60), (60, 90, 230), (230, 200, 40), (200, 60, 220), (90, 90, 90)], np.uint8)
    vis = master[crop][..., :3].astype(np.float32)
    tint = np.zeros_like(vis)
    for i in range(6):
        tint[lab == i + 1] = col[i]
    vis = (vis * .55 + tint * .45).astype(np.uint8)
    bgc = np.zeros(vis.shape, np.float32) + (60, 64, 80)
    pa = palm[crop][..., 3:4] / 255.0
    pal_v = (palm[crop][..., :3] * pa + bgc * (1 - pa)).astype(np.uint8)
    fl = np.zeros_like(master)
    for f in FINGER_ORDER:
        cp.over(fl, flayers[f])
    fa = fl[crop][..., 3:4] / 255.0
    fin_v = (fl[crop][..., :3] * fa + bgc * (1 - fa)).astype(np.uint8)
    sheet = np.concatenate([vis, pal_v, fin_v], 1)
    Image.fromarray(sheet).resize((sheet.shape[1] * 2, sheet.shape[0] * 2), Image.LANCZOS).save(
        os.path.join(OUT, "santa", "qa", "v3_fingers.png"))


# ---------------------------------------------------------------------------------------------- Brutus

def brutus():
    C = cp.BRUTUS
    master = cp.clean(cp.load(C["master"]))
    H, W = master.shape[:2]
    P = C["pieces"]
    m_head = cp.seg_mask(master, P["head"])
    # the leash: every link along its path from the collar ring to the snow (v2's colour cut missed the darker links
    # under the bell, which stayed in the body while the rest of the chain swung), and the bell
    band = thick_line(master.shape, LEASH_PATH, 46)
    R, G, B = [master[..., i].astype(np.int32) for i in range(3)]
    links = cp.classes(master, ["gold", "goldshade"]) | ((R > 100) & (B < 60) & (R - B > 70) & (R - G > 40) & (master[..., 3] > 128))
    m_leash = links & band
    m_leash = cv2.morphologyEx(m_leash.astype(np.uint8), cv2.MORPH_CLOSE, cp.disk(2)) > 0
    bp = cp.poly_mask(master.shape, LEASH_BELL)
    bell = cp.fill_holes(grow_ink(links & bp, master, 5, bp)) & bp       # its gold, its ink, its dark mouth
    m_leash = grow_ink(m_leash, master, 4, band) | bell
    n, cc, st, _ = cv2.connectedComponentsWithStats(m_leash.astype(np.uint8), connectivity=8)
    m_leash = np.isin(cc, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 40])
    body = master.copy()
    reg = cv2.dilate(m_leash.astype(np.uint8), cp.disk(3)) > 0
    gold = cv2.dilate((cp.classes(master, ["gold", "goldshade"]) | m_leash).astype(np.uint8), cp.disk(7)) > 0
    under = mirror_fill(master, cv2.dilate(reg.astype(np.uint8), cp.disk(2)) > 0, gold)
    body = cp.lerp_rgba(body, under, cp.soft(reg, 1.2))
    layers = {"body": body, "leash": layer_from(master, m_leash)}
    order = ["body", "leash"]
    fields = {}
    drawn = master[..., 3] > 8
    for f in ("b_root", "b_chest", "b_leg", "b_hoof", "b_leash", "b_leash_end", "b_bell"):
        fields[f] = nfield(master.shape, C["fields"][f], drawn)
    # his head: 1 on it, the ruff, collar and neck round it following it a fading way (a snap of the head stretches
    # the fur instead of opening it)
    fields["b_head"] = cp.field(master.shape, [("near", "head", 2, 70)], {"head": m_head})
    # the tail: the tail and the rump's fur at its root, rising along it (the rump stays put)
    tail = nsoft(cp.poly_mask(master.shape, P["tail"]["poly"]) | cp.poly_mask(master.shape, [(1110, 470), (1150, 420), (1190, 470), (1170, 520), (1120, 520)]), 8, drawn)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot(xx - 1150, yy - 478)
    fields["b_tail1"] = tail * ramp(d, 6, 46)
    fields["b_tail2"] = tail * ramp(d, 60, 104)
    # his two ears flop on their own (the near one left of his eye, the far one beyond his brow)
    fields["b_ear_n"] = nsoft(cp.poly_mask(master.shape, [(226, 296), (262, 292), (292, 318), (296, 346), (276, 362), (240, 352)]), 4, drawn) \
        * ramp(np.hypot(xx - 286, yy - 352), 10, 46)
    fields["b_ear_f"] = nsoft(cp.poly_mask(master.shape, [(584, 300), (604, 266), (636, 256), (654, 262), (652, 292), (628, 322), (598, 324)]), 4, drawn) \
        * ramp(np.hypot(xx - 596, yy - 318), 10, 46)
    air_snap(fields, drawn)
    save_layers("brutus", layers, order, fields, master)


if __name__ == "__main__":
    which = sys.argv[1:] or ["santa", "brutus"]
    if "santa" in which:
        santa()
    if "brutus" in which:
        brutus()
