"""Draw an exported live rig the way charrig.js does (every vertex skinned by its 4 bone affines, every triangle
texture-mapped, a clip's face mix laid over at its alpha), from the exported files themselves - so what this shows is
what the game will play.

  .venv/Scripts/python.exe tools/slayride/chars/qa_rig.py <rig> [clip:frame ...] [--scale .33]
        [--strip clip [--from a] [--to b] [--step s] [--crop region]]
        [--joints clip [--every n]]
        [--holes clip|all [--every n]] [--motion]
-> art/slayride/chars/<rig>/qa/_export.png (the frames side by side), _strip_<clip>.png (every 6th frame, or --step
   over [--from, --to], cropped to a JOINTS region with --crop), _joints_<clip>_<region>.png (every n-th frame, default
   8, a cell per frame, one sheet per joint region at full resolution x --scale (default .5) - where a splice would
   show: collar and beard, the beckoning hand and its cuff, its fingers, the hanging arm's cuff, fist and chain,
   Brutus's neck, leash, leg and tail), a table of splits (--holes: thin see-through cracks inside the figure, each
   part's drawn holes closed), or the numbers on how it moves (--motion: per clip the fastest vertex, the worst jerk
   and where, the loop seam, the distance from rest at the ends; folded triangles and the most squash / stretch)"""
import json, os, sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CHARS = os.path.join(ROOT, "art", "slayride", "chars")


def load(rig):
    d = os.path.join(CHARS, rig, "rig_build", "rig")
    man = json.load(open(os.path.join(d, "rig.json")))
    geo = open(os.path.join(d, "geo.bin"), "rb").read()
    parts = []
    for p in man["parts"]:
        n, t = p["verts"], p["tris"]
        pos = np.frombuffer(geo, np.float32, 2 * n, p["o_pos"]).reshape(n, 2)
        uv = np.frombuffer(geo, np.float32, 2 * n, p["o_uv"]).reshape(n, 2)
        idx = np.frombuffer(geo, np.uint16, 3 * t, p["o_idx"]).reshape(t, 3)
        bi = np.frombuffer(geo, np.uint8, 4 * n, p["o_bi"]).reshape(n, 4)
        bw = np.frombuffer(geo, np.uint8, 4 * n, p["o_bw"]).reshape(n, 4) / 255.0
        tex = np.asarray(Image.open(os.path.join(CHARS, rig, "parts_rig", p["tex"] + ".png")).convert("RGBA"))
        parts.append(dict(name=p["name"], pos=pos, uv=uv, idx=idx, bi=bi, bw=bw, tex=tex,
                          face=man.get("faces", []).index(p["face"]) if p.get("face") else -1))
    clips = {}
    nb = len(man["bones"])
    for c, C in man["clips"].items():
        if man.get("clips_q"):                           # int16: the 2x2 part and the shift each on their own scale
            raw = np.fromfile(os.path.join(d, c + ".bin"), "<i2").astype(np.float32).reshape(C["frames"], nb, 6)
            raw[..., :4] *= man["clips_q"][0]
            raw[..., 4:] *= man["clips_q"][1]
            clips[c] = raw
        else:
            clips[c] = np.fromfile(os.path.join(d, c + ".bin"), np.float32).reshape(C["frames"], nb, 6)
    return man, parts, clips


def shown(man, parts, clip, f):
    """The parts a frame shows and their alpha, as charrig.js picks them: a drawing swapped by face (Santa's coin-flip
    hands) only on the frames whose face it is, and the clip's mix (another face over it, fading) at its alpha."""
    C = man["clips"][clip]
    fi = min(f, C["frames"] - 1)
    face = C["face"][fi]
    mix = (C.get("mix") or [None] * C["frames"])[fi]
    out = []
    for p in parts:
        if p["face"] < 0 or p["face"] == face:
            out.append((p, 1.0))
        elif mix and p["face"] == mix[0]:
            out.append((p, float(mix[1])))
    return out


def draw(man, parts, M, scale, alpha_out=False, solid=False):
    W, H = man["art"]
    out = np.zeros((int(H * scale), int(W * scale), 4), np.float32)
    out[..., :3] = (60, 64, 80)
    cov = np.zeros(out.shape[:2], np.float32)
    for p, pa in parts:
        A = M[p["bi"]]                                   # n, 4, 6
        x, y = p["pos"][:, 0:1], p["pos"][:, 1:2]
        sx = A[..., 0] * x + A[..., 2] * y + A[..., 4]
        sy = A[..., 1] * x + A[..., 3] * y + A[..., 5]
        sp = np.stack([(sx * p["bw"]).sum(1), (sy * p["bw"]).sum(1)], 1) * scale
        th, tw = p["tex"].shape[:2]
        tp = p["uv"] * [tw, th]
        tex = p["tex"].astype(np.float32)
        if solid:                                        # the part's own drawn holes (a chain link's eye) closed
            if "solid" not in p:
                al = p["tex"][..., 3] > 127
                p["solid"] = np.where(fill_holes(al), 255, p["tex"][..., 3]).astype(np.float32)
            tex = tex.copy()
            tex[..., 3] = p["solid"]
        for tri in p["idx"]:
            dst = sp[tri].astype(np.float32)
            src = tp[tri].astype(np.float32)
            x0, y0 = np.floor(dst.min(0)).astype(int)
            x1, y1 = np.ceil(dst.max(0)).astype(int) + 1
            x0, y0 = max(x0, 0), max(y0, 0)
            x1, y1 = min(x1, out.shape[1]), min(y1, out.shape[0])
            if x1 <= x0 or y1 <= y0:
                continue
            T = cv2.getAffineTransform(src, (dst - [x0, y0]).astype(np.float32))
            patch = cv2.warpAffine(tex, T, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            mask = np.zeros((y1 - y0, x1 - x0), np.float32)
            cv2.fillConvexPoly(mask, np.round((dst - [x0, y0]) * 4).astype(np.int32), 1.0, lineType=cv2.LINE_AA, shift=2)
            a = patch[..., 3:4] / 255 * mask[..., None] * pa
            reg = out[y0:y1, x0:x1]
            reg[..., :3] = patch[..., :3] * a + reg[..., :3] * (1 - a)
            c = cov[y0:y1, x0:x1]
            c[:] = a[..., 0] + c * (1 - a[..., 0])
    rgb = out[..., :3].clip(0, 255).astype(np.uint8)
    return (rgb, cov) if alpha_out else rgb


JOINTS = {"santa": [("head", (280, 0, 870, 520)), ("hand_r", (630, 170, 1070, 770)), ("fingers", (700, 190, 1000, 470)),
                    ("arm_l", (-120, 260, 330, 1330)), ("brutus", (440, 900, 1260, 1545))]}


def draw_pad(man, parts, M, pad, alpha_out=False, solid=False):
    """draw() at full scale on a canvas `pad` px larger each side (an arm thrown past the art box still shows)."""
    M2 = M.copy()
    M2[:, 4] += pad
    M2[:, 5] += pad
    W, H = man["art"]
    man2 = dict(man, art=[W + 2 * pad, H + 2 * pad])
    return draw(man2, parts, M2, 1.0, alpha_out, solid)


def frames_of(man, clip, every):
    n = man["clips"][clip]["frames"]
    fr = list(range(0, n, every))
    if fr[-1] != n - 1:
        fr.append(n - 1)
    return fr


def joints(rig, man, parts, clips, clip, every, scale, cols=6):
    """One sheet per joint region: the clip's every n-th frame (and its last) in a grid."""
    pad = 140
    frames = frames_of(man, clip, every)
    full = [draw_pad(man, shown(man, parts, clip, f), clips[clip][f], pad) for f in frames]
    paths = []
    for name, (x0, y0, x1, y1) in JOINTS[rig]:
        cells = []
        sc = scale * (1.6 if name == "fingers" else 1.0)
        for f, im in zip(frames, full):
            c = cv2.resize(im[y0 + pad:y1 + pad, x0 + pad:x1 + pad], None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
            cv2.putText(c, f"{clip}:{f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (255, 255, 0), 1)
            cells.append(np.pad(c, ((0, 3), (0, 3), (0, 0))))
        h, w = cells[0].shape[:2]
        rows = (len(cells) + cols - 1) // cols
        sheet = np.zeros((rows * h, min(cols, len(cells)) * w, 3), np.uint8)
        for i, c in enumerate(cells):
            sheet[(i // cols) * h:(i // cols + 1) * h, (i % cols) * w:(i % cols + 1) * w] = c
        path = os.path.join(CHARS, rig, "qa", f"_joints_{clip}_{name}.png")
        Image.fromarray(sheet).save(path)
        paths.append(path)
    return paths


def fill_holes(m):
    pad = np.pad((~m).astype(np.uint8), 1, constant_values=1)
    cv2.floodFill(pad, None, (0, 0), 2)
    return m | (pad[1:-1, 1:-1] == 1)


def holes(man, parts, clips, clip_list, every):
    """Splits: see-through cracks inside the figure - pixels inside its outline (coverage, holes filled) that nothing
    covers, drawn with every part's own drawn holes closed (a chain link's eye is not a split), and THIN: a crack
    between two pieces or a fold in a mesh is at most a few px across along its whole length (a component whose widest
    point is <= 4 px from cover), where air enclosed between an arm and the coat is wider. Prints per clip how many of
    the checked frames have any crack of >= 6 px, the largest, and the widest enclosed air for reference."""
    pad = 140
    report = {}
    _, cov = draw_pad(man, shown(man, parts, "idle", 0), clips["idle"][0], pad, True, solid=True)
    rest_gap = cv2.dilate((fill_holes(cov > .5) & (cov < .5)).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    for clip in clip_list:
        worst, bad, air = (0, None, None), [], 0
        for f in frames_of(man, clip, every):
            _, cov = draw_pad(man, shown(man, parts, clip, f), clips[clip][f], pad, True, solid=True)
            h = (fill_holes(cov > .5) & (cov < .5)).astype(np.uint8)
            n, lab, st, cen = cv2.connectedComponentsWithStats(h, connectivity=8)
            if n <= 1:
                continue
            dt = cv2.distanceTransform(h, cv2.DIST_L2, 5)
            wid = np.zeros(n, np.float32)
            np.maximum.at(wid, lab.ravel(), dt.ravel())
            new = np.bincount(lab[~rest_gap], minlength=n)        # its px away from any gap the rest pose has
            cracks = [(int(new[i]), (int(cen[i][0]) - pad, int(cen[i][1]) - pad)) for i in range(1, n)
                      if new[i] >= 6 and wid[i] <= 4]
            air = max(air, int(st[1:, cv2.CC_STAT_AREA].max()))
            if cracks:
                a, c = max(cracks)
                bad.append((f, a, c))
                if a > worst[0]:
                    worst = (a, f, c)
        report[clip] = dict(frames=len(frames_of(man, clip, every)), with_cracks=len(bad), largest_px=worst[0],
                            at=[worst[1], worst[2]], list=bad[:12], widest_enclosed_air_px=air)
        print(f"CRACKS {clip:13s} {len(bad):3d} of {report[clip]['frames']:3d} frames; largest {worst[0]} px "
              f"(frame {worst[1]}, at {worst[2]}); enclosed air up to {air} px", flush=True)
    return report


def skinned(parts, M):
    """Every vertex of every part where the pose puts it (art px), as one array per part."""
    out = []
    for p in parts:
        A = M[p["bi"]]
        x, y = p["pos"][:, 0:1], p["pos"][:, 1:2]
        sx = A[..., 0] * x + A[..., 2] * y + A[..., 4]
        sy = A[..., 1] * x + A[..., 3] * y + A[..., 5]
        out.append(np.stack([(sx * p["bw"]).sum(1), (sy * p["bw"]).sum(1)], 1))
    return out


def motion(man, parts, clips):
    """How smoothly every clip moves, from the skinned vertices themselves (art px, 30 fps): the fastest a vertex
    moves in a frame, the worst JERK (a vertex's change of velocity from one frame to the next: a pop or a jitter shows
    as a spike far above the clip's own typical value), the loop's seam (the last frame to the first, against a typical
    frame-to-frame step) and, for a one-shot, how far its first and last frames are from the rest pose (what the
    cross-fade has to cover). The part with the worst jerk is named."""
    rest = skinned(parts, clips["idle"][0])
    sizes = np.cumsum([0] + [len(r) for r in rest])
    r0 = np.concatenate(rest)
    rep = {}
    for clip, C in man["clips"].items():
        n = C["frames"]
        V = np.stack([np.concatenate(skinned(parts, clips[clip][f])) for f in range(n)])
        idx = np.arange(n)
        nxt = (idx + 1) % n if C["loop"] else np.minimum(idx + 1, n - 1)
        prv = (idx - 1) % n if C["loop"] else np.maximum(idx - 1, 0)
        step = np.linalg.norm(V[nxt] - V, axis=2)
        jerk = np.linalg.norm(V[nxt] - 2 * V + V[prv], axis=2)
        if not C["loop"]:
            jerk[0] = jerk[-1] = 0
        fj = jerk.max(1)
        wf = int(fj.argmax())
        wp = man["parts"][int(np.searchsorted(sizes, int(jerk[wf].argmax()), side="right") - 1)]["name"]
        row = dict(frames=n, max_step=round(float(step.max()), 1), typical_step=round(float(np.median(step.max(1))), 2),
                   max_jerk=round(float(fj.max()), 1), jerk_p95=round(float(np.percentile(fj, 95)), 1), worst=[wf, wp])
        if C["loop"]:
            row["seam"] = round(float(step[n - 1].max()), 2)
            row["seam_jerk"] = round(float(max(jerk[0].max(), jerk[n - 1].max())), 2)
        else:
            row["from_rest"] = [round(float(np.linalg.norm(V[0] - r0, axis=1).max()), 2),
                                round(float(np.linalg.norm(V[-1] - r0, axis=1).max()), 2)]
        rep[clip] = row
        print(f"MOTION {clip:13s} " + "  ".join(f"{k} {v}" for k, v in row.items()), flush=True)
    return rep


def folds(man, parts, clips):
    """How the meshes deform, per clip: triangles turned over (a fold: the picture pinched through itself), and the
    most any triangle's area is squashed or stretched against the rest drawing (1 = as drawn)."""
    rest = skinned(parts, clips["idle"][0])
    area = lambda P, idx: .5 * ((P[idx[:, 1], 0] - P[idx[:, 0], 0]) * (P[idx[:, 2], 1] - P[idx[:, 0], 1])
                                - (P[idx[:, 2], 0] - P[idx[:, 0], 0]) * (P[idx[:, 1], 1] - P[idx[:, 0], 1]))
    a0 = [area(r, p["idx"]) for r, p in zip(rest, parts)]
    rep = {}
    for clip, C in man["clips"].items():
        flips, lo, hi, where = 0, 9.0, 0.0, None
        for f in range(C["frames"]):
            S = skinned(parts, clips[clip][f])
            for p, P, A0 in zip(parts, S, a0):
                ok = np.abs(A0) > 4
                r = area(P, p["idx"])[ok] / A0[ok]
                nf = int((r <= 0).sum())
                if nf:
                    flips += nf
                    where = where or [f, p["name"]]
                lo, hi = min(lo, float(r.min())), max(hi, float(r.max()))
        rep[clip] = dict(flipped=flips, first=where, min_area=round(lo, 2), max_area=round(hi, 2))
        print(f"FOLDS {clip:13s} flipped tris (all frames) {flips:4d} first {where}  area x{lo:.2f} .. x{hi:.2f}",
              flush=True)
    return rep


def main():
    a = sys.argv[1:]
    rig = a[0]
    opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
    scale = opt("--scale", .33)
    man, parts, clips = load(rig)
    qa = os.path.join(CHARS, rig, "qa"); os.makedirs(qa, exist_ok=True)
    if "--motion" in a:
        rep = motion(man, parts, clips)
        rep["_folds"] = folds(man, parts, clips)
        json.dump(rep, open(os.path.join(qa, "_motion.json"), "w"), indent=1)
        return
    if "--holes" in a:
        c = a[a.index("--holes") + 1]
        rep = holes(man, parts, clips, list(man["clips"]) if c == "all" else [c], opt("--every", 2))
        json.dump(rep, open(os.path.join(qa, "_holes.json" if c == "all" else f"_holes_{c}.json"), "w"), indent=1)
        return
    if "--joints" in a:
        print(joints(rig, man, parts, clips, a[a.index("--joints") + 1], opt("--every", 8), opt("--scale", .5)))
        return
    crop = None
    if "--strip" in a:
        c = a[a.index("--strip") + 1]
        n = man["clips"][c]["frames"]
        picks = [(c, f) for f in range(opt("--from", 0), min(n, opt("--to", n - 1) + 1), opt("--step", 6))]
        if "--crop" in a:
            crop = dict(JOINTS[rig])[a[a.index("--crop") + 1]]
        out = os.path.join(qa, f"_strip_{c}" + (f"_{a[a.index('--crop') + 1]}" if crop else "") + ".png")
    else:
        picks = [(x.split(":")[0], int(x.split(":")[1])) for x in a[1:] if ":" in x and not x.startswith("--")] or [("idle", 0)]
        out = os.path.join(qa, "_export.png")
    if crop:
        pad = 140
        x0, y0, x1, y1 = crop
        s = opt("--scale", 1.0)
        tiles = [cv2.resize(draw_pad(man, shown(man, parts, c, f), clips[c][f], pad)[y0 + pad:y1 + pad, x0 + pad:x1 + pad],
                            None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for c, f in picks]
    else:
        tiles = [draw(man, shown(man, parts, c, f), clips[c][f], scale) for c, f in picks]
    cols = min(len(tiles), opt("--cols", 8))
    rows = (len(tiles) + cols - 1) // cols
    h, w = tiles[0].shape[:2]
    sheet = np.zeros((rows * h, cols * w, 3), np.uint8)
    for i, t in enumerate(tiles):
        sheet[(i // cols) * h:(i // cols + 1) * h, (i % cols) * w:(i % cols + 1) * w] = t
        cv2.putText(sheet, f"{picks[i][0]}:{picks[i][1]}", ((i % cols) * w + 6, (i // cols) * h + 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 0), 1)
    Image.fromarray(sheet).save(out)
    print(out)


if __name__ == "__main__":
    main()
