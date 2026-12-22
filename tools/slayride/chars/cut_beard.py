"""Santa's beard, cut out of every drawing of him into a layer of its own (beards.py says where, and why).

  hb_<head>   the beard: every hair below the line, and 40 px more of it painted on under the face, so that no gap opens when it swings
  hf_<head>   the face over it: skin, mouth, cigar, mustache, ears and hat, exactly as drawn; it moves with his head and with nothing else
  pu_<fig>    a whole-body drawing with the beard's place gone dark, as the shadow it throws (what shows for a frame where it swings away)
  pb_<fig>, pf_<fig>   its beard, and his mouth, mustache and cigar laid over it
The cut: the traced line, moved to the middle of the ink nearest it (a watershed on darkness between "surely face" and "surely beard"); whatever is
skin, lip, tobacco or gold by its colour is face. How far each hair may move (beard.npz, char_rig.py ("beard", piece)): nothing at the cut, all of it
`ramp` px of hair further out, shared between three bones along the beard and one at each side.

  <python> tools/slayride/chars/cut_beard.py [skin ...]      the base drawings, or an outfit's (the same cut: they are the same drawings)
                                                             -> parts_act[/<skin>]/*.png, boxes in parts.json, qa/beard_cut.jpg to look at"""
import json, os, sys

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import beards as B  # noqa: E402

D = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "art", "slayride", "chars", "santa")
ACT = os.path.join(D, "parts_act"); UNDER = 40
EL = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
grow = lambda m, r: cv2.dilate(m.astype(np.uint8), EL(r)) > 0
shrink = lambda m, r: cv2.erode(m.astype(np.uint8), EL(r), borderValue=1) > 0


def key(rgb):
    """1 hair, 2 not hair, 0 ink (undecided)"""
    c = rgb.astype(np.float32) / 255; mx, mn = c.max(-1), c.min(-1); r, g, b = c[..., 0], c[..., 1], c[..., 2]
    ink = mx < .5; lilac = (b >= g - .02) & (r - g < .1); cream = (r - g < .118) & (g - b < .21) & (mx > .66)
    return np.where(ink, 0, np.where(~ink & (lilac | cream), 1, 2)).astype(np.uint8)


def patches(m, least):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4); keep = st[:, 4] >= least; keep[0] = False
    return keep[lab]


def soft(m, s=.8):
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)


def split(im, E, off):
    """(face, beard) masks of a drawing: im RGBA, E its entry, off = the picture's corner in the entry's px"""
    a = im[..., 3] > 40; H, W = a.shape; k = key(cv2.bilateralFilter(im[..., :3], 5, 40, 3))
    P = np.zeros((H, W), np.uint8); cv2.fillPoly(P, [np.round((np.array(E["line"], float) - off) * 8).astype(np.int32)], 1, shift=3); P = P > 0
    col = patches((k == 2) & a & grow(P, 16), 60)                              # skin, lips, tobacco just past the line: face
    face0 = (shrink(P, 6) | (col & grow(P, 10))) & a; beard0 = shrink(~P, 7) & ~grow(col & grow(P, 16), 3) & a
    dark = 255 - cv2.GaussianBlur(im[..., :3].max(-1), (0, 0), 1.0); mark = np.zeros((H, W), np.int16); mark[beard0] = 2; mark[face0] = 1; mark[~a] = -1
    lab = ndi.watershed_ift(np.where(a, dark, 255).astype(np.uint8), mark)
    f = grow(lab == 1, 2) & a & ~shrink(beard0, 4) & (grow(P, 9) | col)         # (the ink between them is the face's outline)
    one, _ = ndi.label(a & ~f); beard = one == np.bincount(one[one > 0]).argmax()  # (one piece of hair: what else lies below the line, his pom-pom, is the head's)
    if E.get("pom"):                                                             # (on the front face it hangs into his beard)
        yy, xx = np.mgrid[0:H, 0:W]; beard &= np.hypot(xx - E["pom"][0], yy - E["pom"][1]) > E["pom"][2]
    return a & ~beard, beard


def hair_of(rgb, free, outer):
    """On a sheet with his coat, shirt and chains: all that is inside the traced outside of his beard (the trace runs through the dark
    round it), tips, shadows and all, but for a bit of gold or red the trace has caught; with its own ink outline"""
    ok = np.zeros(free.shape, np.uint8); cv2.fillPoly(ok, [np.array(outer, np.int32)], 1); ok = (ok > 0) & free
    c = cv2.bilateralFilter(rgb, 5, 40, 3).astype(int); lum = c.max(-1); hair = (lum > 92) & (c[..., 0] - c[..., 2] < 92) & (c[..., 0] - c[..., 1] < 70) & ok
    hair = patches(hair, 30); hair = ndi.binary_fill_holes(cv2.morphologyEx(hair.astype(np.uint8), cv2.MORPH_CLOSE, EL(6)) > 0) & ok
    n, lab, st, _ = cv2.connectedComponentsWithStats(hair.astype(np.uint8), connectivity=8); keep = st[:, 4] > 300; keep[0] = False; hair = keep[lab]
    return hair | (grow(hair, 5) & (rgb.astype(int).max(-1) < 92) & free)


def shirtless(rgb, beard, face):
    """The stash outfit has him in his shirt under a shorter beard, and that shirt, his braces and his buckle were cut out with it and swung with
    it: only what is hair, in one piece from his chin down, with its outline"""
    c = cv2.bilateralFilter(rgb, 5, 40, 3).astype(int); R, G, Bl = c[..., 0], c[..., 1], c[..., 2]; lum = c.max(-1)
    teal = (Bl - R > 14) & (G - R > 8) & (lum > 60); cloth = (teal | ((R - G > 62) & (lum > 80) | (R - Bl > 88) & (lum > 80)) & ~grow(face, 26)) & beard
    near = cv2.GaussianBlur(cloth.astype(np.float32), (0, 0), 7) > .13; hair = beard & ~near & ~cloth & (lum > 92)
    hair = cv2.morphologyEx(hair.astype(np.uint8), cv2.MORPH_CLOSE, EL(5)) > 0; hair = cv2.morphologyEx((hair & beard & ~near).astype(np.uint8), cv2.MORPH_OPEN, EL(7)) > 0
    lab, _ = ndi.label(hair | (grow(face, 2) & beard)); hair = lab == np.bincount(lab[lab > 0]).argmax(); hair = ndi.binary_fill_holes(hair)
    # out again to the ink that is drawn round it, through his pale hair but not through cloth
    pale = (lum > 92) & (abs(R - Bl) < 88) & (Bl - R <= 14) & beard & (cv2.GaussianBlur(cloth.astype(np.float32), (0, 0), 13) < .12)
    for _ in range(4): hair = hair | (grow(hair, 3) & pale & ~cloth)
    return hair | (grow(hair, 5) & (lum < 92) & ~teal & beard)


def hang(beard, face, E, off):
    """uint8 [h/2, w/2, 5]: what each of the five bones has of a pixel, 0..200; the head has the rest. Told to everything within reach of the beard."""
    H, W = beard.shape; dist = np.full((H, W), 1e6, np.float32); cur = grow(face, 1) & (face | beard); dist[cur] = 0; go = face | beard; d = 0.
    for i in range(700):
        nxt = cv2.dilate(cur.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)) if i % 2 else np.ones((3, 3), np.uint8)) > 0
        nxt &= go; new = nxt & ~cur; d += 1.08
        if not new.any(): break
        dist[new] = d; cur = nxt
    got = beard & (dist < 1e5); _, idx = cv2.distanceTransformWithLabels((~got).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    val = np.zeros(idx.max() + 1, np.float32); val[idx[got]] = dist[got]; far = cv2.GaussianBlur(np.where(face, 0, val[idx]), (0, 0), 5)
    sm = lambda v, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    free = sm(far, 3, E["ramp"]); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); x, y = xx + off[0], yy + off[1]
    c, t = np.array(E["chin"], float), np.array(E["tip"], float); n = np.hypot(*(t - c)); ax = (t - c) / n; u = ((x - c[0]) * ax[0] + (y - c[1]) * ax[1]) / n
    # a side lock's share: how much nearer a point is to the lock's own line than to the beard's axis
    def seg(p, q):
        p, q = np.array(p, float), np.array(q, float); v = q - p; s = np.clip(((x - p[0]) * v[0] + (y - p[1]) * v[1]) / (v @ v), 0, 1); return np.hypot(x - p[0] - v[0] * s, y - p[1] - v[1] * s)
    mid = seg(c - ax * 40, t); sl, sr = (sm((mid - q) / (mid + q + 1), -.15, .75) for q in (seg(*E["left"]), seg(*E["right"])))
    tot = np.maximum(1, sl + sr); sl, sr = sl / tot, sr / tot; k = free * (1 - sl - sr); b2, b3 = sm(u, .22, .62), sm(u, .58, 1.0)
    w = np.stack([k * (1 - b2), k * b2 * (1 - b3), k * b2 * b3, free * sl, free * sr], -1)
    half = lambda c: cv2.resize(cv2.GaussianBlur(c.astype(np.float32), (0, 0), 3) * 200, (max(1, W // 2), max(1, H // 2)), interpolation=cv2.INTER_AREA)
    return np.clip(np.stack([half(w[..., i]) for i in range(5)], -1), 0, 200).round().astype(np.uint8)


def under(im, beard, face):
    """The beard's picture, painted on under the face: each pixel there is the hair as far on this side of the cut as it is beyond it."""
    air = cv2.distanceTransform((im[..., 3] > 40).astype(np.uint8), cv2.DIST_L2, 5); dark = cv2.GaussianBlur((im[..., :3].max(-1) < 95).astype(np.float32), (0, 0), 5); solid = shrink(beard, 3) & (air > 9) & (dark < .34); far, idx = cv2.distanceTransformWithLabels((~solid).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(solid); lab = idx[ys, xs]; py, px = np.zeros(idx.max() + 1, int), np.zeros(idx.max() + 1, int); py[lab], px[lab] = ys, xs
    H, W = beard.shape; yy, xx = np.mgrid[0:H, 0:W]; qy, qx = py[idx], px[idx]; 
    sy, sx = qy.copy(), qx.copy(); todo = ~solid
    for m in (1, .72, .5, .33, .18):                                            # (where the hair is narrower than that, folded back as far as it goes)
        my, mx = np.clip(np.round(qy + (qy - yy) * m).astype(int), 0, H - 1), np.clip(np.round(qx + (qx - xx) * m).astype(int), 0, W - 1); ok = todo & solid[my, mx]; sy[ok], sx[ok] = my[ok], mx[ok]; todo &= ~ok
    rim = grow(~(face | beard), 7)                                             # not at his outline, nor where the cigar stands out against the sky
    near = beard.copy()
    for i in range(UNDER): near |= (cv2.dilate(near.astype(np.uint8), EL(1)) > 0) & face    # (through the face, not across the air to his pom-pom)
    shut = ndi.binary_fill_holes(cv2.morphologyEx((beard | face & near & ~rim).astype(np.uint8), cv2.MORPH_CLOSE, EL(9)) > 0) & (im[..., 3] > 40)      # (no gap between his hair and what is painted on)
    ext = shut & ~beard; rgb = im[..., :3].astype(np.float32).copy(); fill = cv2.GaussianBlur(im[sy, sx, :3].astype(np.float32), (0, 0), .7)
    rgb[ext | (grow(face, 1) & ~solid)] = fill[ext | (grow(face, 1) & ~solid)]
    al = np.where(ext, 255., im[..., 3] * soft(beard | ext | grow(ext, 1) & face, .6))
    al = np.where(beard & ~grow(face, 2), im[..., 3], al)
    return np.dstack([rgb, al]).clip(0, 255).astype(np.uint8)


def crop(im, pad=3):
    ys, xs = np.nonzero(im[..., 3] > 2); y0, y1, x0, x1 = max(0, ys.min() - pad) // 2 * 2, min(im.shape[0], ys.max() + pad + 1), max(0, xs.min() - pad) // 2 * 2, min(im.shape[1], xs.max() + pad + 1)
    return im[y0:y1, x0:x1], (x0, y0)


def main():
    skins = sys.argv[1:] or [""]; from_cut = __import__("cut_acts")
    P = json.load(open(os.path.join(ACT, "parts.json"))); parts = P["parts"]; W, tiles = {}, []
    for skin in skins:
        src = os.path.join(ACT, skin) if skin else ACT
        for name, E, fig in [("h_" + h, E, False) for h, E in B.HEADS.items()] + [("p_" + p, E, True) for p, E in B.FIGS.items()]:
            path, base = os.path.join(src, name + ".png"), np.array(Image.open(os.path.join(ACT, name + ".png")).convert("RGBA"))
            if not os.path.exists(path): print("no", skin, name); continue
            im = np.array(Image.open(path).convert("RGBA")); bx, by, bw, bh = parts[name]["box"]; off = np.array([0, 0] if fig else [bx, by], float); n = name[2:]
            assert im.shape == base.shape, (skin, name, im.shape, base.shape)
            face, beard = split(base, E, off); whole = face
            if fig:                                                                     # one sheet with his coat: only the hair, with its outline, is beard
                beard = hair_of(base[..., :3], (base[..., 3] > 40) & ~face, E["outer"]); near = np.zeros_like(face); fx0, fy0, fx1, fy1 = E["front"]; near[fy0:fy1, fx0:fx1] = True; face = face & near
            elif skin:
                far = [cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5) for m in (face, beard)]; a = im[..., 3] > 40; beard = a & (far[1] < far[0]); face = a & ~beard; beard = shirtless(im[..., :3], beard, face) if skin in B.SHIRT else beard      # (its ice and snow past the base's outline: whichever is nearer)
            else:
                W[name] = None
            A = im[..., 3:4] / 255.; lay = {}
            lay["pb_" + n if fig else "hb_" + n] = under(im, beard, face)
            top = im.copy(); top[..., 3] = (im[..., 3] * np.where(grow(beard, 2), soft(face, .7), face)).astype(np.uint8); lay["pf_" + n if fig else "hf_" + n] = top
            if fig:
                s = soft(shrink(beard, 1), 1.0)[..., None]; sh = im[..., :3] * .16 + np.array([22, 15, 32]) * .84; u = im.copy(); u[..., :3] = (im[..., :3] * (1 - s) + sh * s).astype(np.uint8)
                # its shadow lies on him, not on the sky: where a curl hangs out past his body there is nothing behind it
                sky, him = (cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5) for m in (im[..., 3] < 40, (im[..., 3] >= 40) & ~grow(beard, 3)))
                out = grow(beard, 3) & ((sky < him + 6) | (him > E.get("shade", 9e9))); u[..., 3] = (im[..., 3] * (1 - soft(out, 1.5)) * ~out).astype(np.uint8)
                lab, _ = ndi.label(u[..., 3] > 0); size = np.bincount(lab.ravel()); u[..., 3] *= (size[lab] > 400); lay["pu_" + n] = u      # (no crumb of a curl's outline left in the sky)
            for ln, L in lay.items():
                if skin:                                                                # the same place on the page as the base's
                    x, y, w, h = parts[ln]["box"]; L = L[y - by:y - by + h, x - bx:x - bx + w]; cx, cy = x - bx, y - by
                else:
                    L, (cx, cy) = (L, (0, 0)) if ln[:2] == "pu" else crop(L); parts[ln] = dict(box=[int(bx + cx), int(by + cy), int(L.shape[1]), int(L.shape[0])])
                Image.fromarray(from_cut.bleed(L)).save(os.path.join(src, ln + ".png"))
                if not skin and ln[1] == "b":
                    w5 = hang(beard, whole, E, off); W[ln] = w5[cy // 2:cy // 2 + (L.shape[0] + 1) // 2, cx // 2:cx // 2 + (L.shape[1] + 1) // 2]
                    print(f"{ln:9s} beard {int(beard.sum()):6d} px  box {parts[ln]['box']}  moves freely {float((W[ln].sum(-1) > 150).mean()):.2f}", flush=True)
            if skin in B.SHIRT and not fig:                                             # (its smear was made of the shirt too)
                c = Image.new("RGBA", (im.shape[1], im.shape[0]), (0, 0, 0, 0))
                for ln in lay:
                    x, y, w, h = parts[ln]["box"]; t = Image.new("RGBA", c.size, (0, 0, 0, 0)); t.paste(Image.open(os.path.join(src, ln + ".png")), (x - bx, y - by)); c.alpha_composite(t)
                for ax in from_cut.SMEAR[name][0]: Image.fromarray(from_cut.smear(np.array(c), parts[name]["box"], ax, from_cut.SMEAR[name][1])[0]).save(os.path.join(src, f"{name}~{ax}.png"))
            ys, xs = np.nonzero(beard); y0, y1, x0, x1 = max(0, ys.min() - 70), ys.max() + 16, max(0, xs.min() - 16), xs.max() + 40
            row = []
            for L in (im, next(iter(lay.values())), top):
                c = Image.new("RGBA", (x1 - x0, y1 - y0), (96, 104, 170, 255)); q = Image.fromarray(L).crop((x0, y0, x1, y1)); c.alpha_composite(q); row.append(c.convert("RGB"))
            if fig: c = Image.fromarray(lay["pu_" + n]).crop((x0, y0, x1, y1)); row[2] = Image.alpha_composite(Image.new("RGBA", c.size, (96, 104, 170, 255)), Image.alpha_composite(c, Image.fromarray(top).crop((x0, y0, x1, y1)))).convert("RGB")
            tiles.append((skin + " " + name, row))
    if not skins[0]:
        np.savez_compressed(os.path.join(ACT, "beard.npz"), **{k: v for k, v in W.items() if v is not None}); json.dump(P, open(os.path.join(ACT, "parts.json"), "w"), indent=1)
    h = 330; os.makedirs(os.path.join(D, "qa"), exist_ok=True)
    rows = [[t.resize((max(1, round(t.width * h / t.height)), h)) for t in r] for _, r in tiles]; ws = [sum(t.width + 4 for t in r) for r in rows]; col = max(ws) + 12
    S = Image.new("RGB", (col * 2, ((len(rows) + 1) // 2) * (h + 18)), (30, 30, 36)); d = ImageDraw.Draw(S)
    for i, r in enumerate(rows):
        x, y = i % 2 * col, i // 2 * (h + 18); d.text((x + 4, y + 3), tiles[i][0], fill=(255, 230, 90))
        for t in r: S.paste(t, (x, y + 16)); x += t.width + 4
    S.save(os.path.join(D, "qa", f"beard_cut{'_' + skins[0] if skins[0] else ''}.jpg"), quality=90); print(S.size)


if __name__ == "__main__":
    main()
