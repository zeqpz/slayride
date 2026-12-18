"""The elf whose shadow crosses the cabin's big window (owner, 2026-12-17: "the person in the window still looks
cartoonish make them a elf with openrouter and make it a shadow").

Drawn by Gemini 3 Pro Image through OpenRouter (tools/slayride/orgen.py) as flat black silhouettes on white:
  art/slayride/raw/elf_walk_sheet.png   eight frames of a walk in profile, facing right (2 rows of 4)
  art/slayride/raw/elf_turn_sheet.png   turned three-quarters to us, then facing us with the bottle raised
This cuts each figure out on its own ink (the sheet's grid lines and the belt buckle's white hole dropped), sizes them
all alike (the walk's median height; uniform scale only, never stretched), stands them on one foot line with the head
and body over one point, and packs them in a row:

  frontend/assets/scene/layers/elf.webp   alpha = the silhouette (its colour does not matter: skyfx.js lays it as a
                                          shadow), frames 0-7 the walk, 8 the turn, 9 facing us
  frontend/assets/scene/layers/elf.json   {"h": frame height, "frames": [[x, y, w, h, ax], ...]} ax: the body's middle

    .venv/Scripts/python.exe tools/slayride/elf_shadow.py
"""
import json, os
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets", "scene", "layers")
FH = 240                     # a frame's height in the atlas (the shadow is ~60-150 px tall on screen, and soft)


def figures(path, cols, rows):
    g = np.asarray(Image.open(path).convert("L")).astype(np.float32).copy()
    H, W = g.shape
    # the sheet's grid lines (thin dark rules across it, which a hat or a shoe may touch) whited out first
    dark = g < 200
    mr, mc = dark.mean(1), dark.mean(0)
    thin = lambda m, i: m[i] > .85 and m[max(0, i - 12)] < .5 and m[min(len(m) - 1, i + 12)] < .5   # a rule, not a body
    for r in [i for i in range(H) if thin(mr, i)]: g[max(0, r - 3):r + 4, :] = 255
    for c in [i for i in range(W) if thin(mc, i)]: g[:, max(0, c - 3):c + 4] = 255
    out = []
    for r in range(rows):
        for c in range(cols):
            y0, y1, x0, x1 = round(r * H / rows), round((r + 1) * H / rows), round(c * W / cols), round((c + 1) * W / cols)
            cell = g[y0:y1, x0:x1]
            ink = cell < 128
            n, lab, st, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), 8)
            big = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
            bx, by, bw, bh = st[big, :4]
            keep = np.zeros_like(ink)
            for i in range(1, n):
                x, y, w, h, a = st[i]
                touches = x == 0 or y == 0 or x + w >= ink.shape[1] or y + h >= ink.shape[0]
                inside = x >= bx - 20 and x + w <= bx + bw + 20 and y >= by - 20 and y + h <= by + bh + 20
                if i == big or (a > 200 and inside and not touches):
                    keep |= lab == i
            # holes inside the figure (the belt buckle) filled: whatever the outside can't reach
            pad = np.pad(keep, 2).astype(np.uint8)
            ff = pad.copy(); m = np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8)
            cv2.floodFill(ff, m, (0, 0), 1)
            solid = (pad | (ff == 0))[2:-2, 2:-2]
            # soft edge from the drawing's own anti-aliasing, solid inside
            a = np.clip((200 - cell) / 150, 0, 1)
            a = np.where(solid, np.maximum(a, cv2.erode(solid.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)), 0)
            a = np.where(cv2.dilate(solid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0, a, 0)
            ys, xs = np.nonzero(a > .5)
            top, foot = ys.min(), ys.max()
            upper = ys < top + .55 * (foot - top)                  # head and body: the point the figure stands over
            out.append(dict(a=a, top=top, foot=foot, ax=float(xs[upper].mean()), x0=xs.min(), x1=xs.max()))
    return out


def main():
    walk = figures(os.path.join(RAW, "elf_walk_sheet.png"), 4, 2)
    turn = figures(os.path.join(RAW, "elf_turn_sheet.png"), 2, 1)
    hw = float(np.median([f["foot"] - f["top"] for f in walk]))
    frames, tiles = [], []
    kw = (FH - 8) / max(f["foot"] - f["top"] for f in walk)     # the walk at one scale, its tallest frame filling the height
    for i, f in enumerate(walk + turn):
        # the turn's poses sized to the walk's (median) height
        k = kw if i < len(walk) else min(kw * hw, FH - 8) / (f["foot"] - f["top"])
        a = f["a"][:, :]
        h, w = a.shape
        sm = cv2.resize(a, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)
        top, foot = round(f["top"] * k), round(f["foot"] * k)
        x0, x1 = max(0, round(f["x0"] * k) - 3), min(sm.shape[1], round(f["x1"] * k) + 4)
        tile = np.zeros((FH, x1 - x0), np.float32)
        y0 = FH - 4 - (foot - top) - 1                         # foot line 4 px over the bottom
        src = sm[top:foot + 1, x0:x1]
        tile[y0:y0 + src.shape[0], :] = src[:FH - y0]
        tiles.append(tile); frames.append(f["ax"] * k - x0)
    W = sum(t.shape[1] for t in tiles) + 4 * len(tiles)
    atlas = np.zeros((FH, W), np.float32); x = 0; rects = []
    for t, ax in zip(tiles, frames):
        atlas[:, x:x + t.shape[1]] = t
        rects.append([x, 0, t.shape[1], FH, round(ax, 1)]); x += t.shape[1] + 4
    rgba = np.zeros((FH, W, 4), np.uint8); rgba[..., 3] = np.clip(atlas * 255, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(OUT, "elf.webp"), "WEBP", lossless=True, method=6)
    json.dump({"h": FH, "foot": FH - 4, "frames": rects}, open(os.path.join(OUT, "elf.json"), "w"))
    print("elf.webp", W, "x", FH, os.path.getsize(os.path.join(OUT, "elf.webp")), "bytes;", len(rects), "frames")


if __name__ == "__main__":
    main()
