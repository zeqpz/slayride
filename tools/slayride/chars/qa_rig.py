"""Draw an exported live rig the way charrig.js does (every vertex skinned by its 4 bone affines, every triangle
texture-mapped), from the exported files themselves - so what this shows is what the game will play.

  .venv/Scripts/python.exe tools/slayride/chars/qa_rig.py <rig> [clip:frame ...] [--strip clip] [--scale .33]
                                                        [--joints clip [--every n]]
-> art/slayride/chars/<rig>/qa/_export.png (the frames side by side) or _strip_<clip>.png (every 6th frame), or
   _joints_<clip>.png: every n-th frame (default 8) a row, each joint region (JOINTS, art px) a column, at full
   resolution x --scale (default .5) - where a splice would show: collar and beard, the beckoning hand and its cuff,
   the hanging arm's cuff, fist and chain, Brutus's neck, leash, leg and tail"""
import json, os, struct, sys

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
        parts.append(dict(pos=pos, uv=uv, idx=idx, bi=bi, bw=bw, tex=tex,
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
    """The parts a frame shows, as charrig.js picks them: a drawing swapped by face (Santa's coin-flip hands) only on
    the frames whose face it is."""
    fi = man["clips"][clip]["face"][min(f, man["clips"][clip]["frames"] - 1)]
    return [p for p in parts if p["face"] < 0 or p["face"] == fi]


def draw(man, parts, M, scale):
    W, H = man["art"]
    out = np.zeros((int(H * scale), int(W * scale), 4), np.float32)
    out[..., :3] = (60, 64, 80); out[..., 3] = 255
    for p in parts:
        A = M[p["bi"]]                                   # n, 4, 6
        x, y = p["pos"][:, 0:1], p["pos"][:, 1:2]
        sx = A[..., 0] * x + A[..., 2] * y + A[..., 4]
        sy = A[..., 1] * x + A[..., 3] * y + A[..., 5]
        sp = np.stack([(sx * p["bw"]).sum(1), (sy * p["bw"]).sum(1)], 1) * scale
        th, tw = p["tex"].shape[:2]
        tp = p["uv"] * [tw, th]
        tex = p["tex"].astype(np.float32)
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
            a = patch[..., 3:4] / 255 * mask[..., None]
            reg = out[y0:y1, x0:x1]
            reg[..., :3] = patch[..., :3] * a + reg[..., :3] * (1 - a)
    return out[..., :3].clip(0, 255).astype(np.uint8)


JOINTS = {"santa": [("head", (280, 0, 870, 520)), ("hand_r", (630, 170, 1070, 770)), ("arm_l", (-120, 260, 330, 1330)),
                    ("brutus", (440, 900, 1260, 1545))]}


def joints(rig, man, parts, clips, clip, every, scale, cols=6):
    """One sheet per joint region: the clip's every n-th frame (and its last) in a grid."""
    pad = 140
    frames = list(range(0, man["clips"][clip]["frames"], every))
    if frames[-1] != man["clips"][clip]["frames"] - 1:
        frames.append(man["clips"][clip]["frames"] - 1)
    full = [draw_pad(man, shown(man, parts, clip, f), clips[clip][f], pad) for f in frames]
    paths = []
    for name, (x0, y0, x1, y1) in JOINTS[rig]:
        cells = []
        for f, im in zip(frames, full):
            c = cv2.resize(im[y0 + pad:y1 + pad, x0 + pad:x1 + pad], None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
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


def draw_pad(man, parts, M, pad):
    """draw() at full scale on a canvas `pad` px larger each side (an arm thrown past the art box still shows)."""
    M2 = M.copy()
    M2[:, 4] += pad
    M2[:, 5] += pad
    W, H = man["art"]
    man2 = dict(man, art=[W + 2 * pad, H + 2 * pad])
    return draw(man2, parts, M2, 1.0)


def main():
    a = sys.argv[1:]
    rig = a[0]
    scale = float(a[a.index("--scale") + 1]) if "--scale" in a else .33
    man, parts, clips = load(rig)
    qa = os.path.join(CHARS, rig, "qa"); os.makedirs(qa, exist_ok=True)
    if "--joints" in a:
        every = int(a[a.index("--every") + 1]) if "--every" in a else 8
        print(joints(rig, man, parts, clips, a[a.index("--joints") + 1], every, float(a[a.index("--scale") + 1]) if "--scale" in a else .5))
        return
    if "--strip" in a:
        c = a[a.index("--strip") + 1]
        picks = [(c, f) for f in range(0, man["clips"][c]["frames"], 6)]
        out = os.path.join(qa, f"_strip_{c}.png")
    else:
        picks = [(x.split(":")[0], int(x.split(":")[1])) for x in a[1:] if ":" in x] or [("idle", 0)]
        out = os.path.join(qa, "_export.png")
    tiles = [draw(man, shown(man, parts, c, f), clips[c][f], scale) for c, f in picks]
    cols = min(len(tiles), 8)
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
