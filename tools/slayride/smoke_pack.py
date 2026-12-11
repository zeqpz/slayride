"""Pack the Blender smoke clips (tools/slayride/blender/smoke_sim.py) into sprite sheets the game plays.

  .venv/Scripts/python.exe tools/slayride/smoke_pack.py [preset ...]      (default: every rendered preset)

art/work/smoke/<preset>/frames/####.png + meta.json  ->  frontend/assets/fx/smoke/<preset>.webp + <preset>.json

Every frame is cropped to the union of all frames' ink (plus the emitter point, so the anchor is always inside),
scaled by SCALE, laid out in a grid no wider than MAX_W, and saved as one WebP (alpha kept). Trailing empty frames
are dropped (the clip ends when the puff has shrunk away); leading ones are kept, they are the beat before the
puff shows. The JSON gives the player what it needs: fps, frame count, cell size, columns, and the emitter's
position inside a cell (anchor) so a puff can be pinned to a cigar tip, a chimney or a tile.
"""
import json, math, os, sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.path.join(ROOT, "art", "work", "smoke")
OUT = os.path.join(ROOT, "frontend", "assets", "fx", "smoke")
SCALE = {"wisp": .4, "billow": .4, "burst": .6, "flue": .42}   # wisps and billows render at 2x (line and hatch too)
MAX_W = 2048
MARGIN = 4
# TRIMMED clips (the chimney's flue_*): each frame keeps only its own ink, packed tight with a gutter, and the JSON
# lists where each one is and where it sits in the full cell (smokefx.js `rects`). A puff is small in a tall clip
# (it climbs from the rim to the top of the frame), so this is a fraction of a grid's bytes and GPU memory.
TRIM = {"flue": dict(step=2, quality=72, width=1024)}
GUTTER = 2


def pack_trimmed(name, meta, frames, opt):
    """Frames cropped to the union of their ink (and the anchor), scaled, then each trimmed to its own alpha and
    shelf-packed tallest first."""
    boxes = [im.getbbox() for im in frames]
    while boxes and boxes[-1] is None:
        boxes.pop(); frames.pop()
    frames = frames[::opt["step"]]
    boxes = boxes[::opt["step"]]
    ax, ay = meta["anchor_px"]
    real = [b for b in boxes if b]
    x0 = max(0, min([b[0] for b in real] + [int(ax)]) - MARGIN)
    y0 = max(0, min([b[1] for b in real] + [int(ay)]) - MARGIN)
    x1 = min(frames[0].width, max([b[2] for b in real] + [int(ax) + 1]) + MARGIN)
    y1 = min(frames[0].height, max([b[3] for b in real] + [int(ay) + 1]) + MARGIN)
    s = next(v for k, v in SCALE.items() if name.startswith(k))
    fw, fh = round((x1 - x0) * s), round((y1 - y0) * s)
    cells = []
    for im in frames:
        cell = im.crop((x0, y0, x1, y1)).resize((fw, fh), Image.LANCZOS)
        a = cell.getchannel("A").point(lambda v: 255 if v > 3 else 0)
        bb = a.getbbox()
        cells.append((cell.crop(bb), bb) if bb else (None, None))
    W = opt["width"]
    order = sorted(range(len(cells)), key=lambda i: -(cells[i][0].height if cells[i][0] else 0))
    rects, x, y, row = [None] * len(cells), GUTTER, GUTTER, 0
    for i in order:
        im, bb = cells[i]
        if im is None:
            rects[i] = [0, 0, 0, 0, 0, 0]
            continue
        if x + im.width + GUTTER > W:
            x, y, row = GUTTER, y + row + GUTTER, 0
        rects[i] = [x, y, im.width, im.height, bb[0], bb[1]]
        x += im.width + GUTTER
        row = max(row, im.height)
    H = y + row + GUTTER
    sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for (im, _), r in zip(cells, rects):
        if im is not None:
            sheet.paste(im, (r[0], r[1]))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".webp")
    sheet.save(path, "WEBP", quality=opt["quality"], method=6, alpha_quality=90)
    info = dict(src="fx/smoke/" + name + ".webp", fps=meta["fps"] // opt["step"], frames=len(cells), fw=fw, fh=fh,
                anchor=[round((ax - x0) * s, 1), round((ay - y0) * s, 1)], rects=rects, palette=meta.get("palette"),
                px_per_m=round(meta.get("px_per_m", 0) * s, 2),
                made_by="Blender 4.2 Mantaflow gas sim, toon-shaded + Freestyle ink (tools/slayride/blender/smoke_sim.py)")
    json.dump(info, open(os.path.join(OUT, name + ".json"), "w"), separators=(",", ":"))
    kb = os.path.getsize(path) // 1024
    print(f"{name}: {len(cells)} frames (trimmed) in a cell {fw}x{fh} -> {sheet.width}x{sheet.height}, {kb} KB, "
          f"GPU {sheet.width * sheet.height * 4 / 2**20:.1f} MB")
    return info


def pack(name):
    meta = json.load(open(os.path.join(WORK, name, "meta.json")))
    fdir = os.path.join(WORK, name, "frames")
    frames = [Image.open(os.path.join(fdir, f"{fr['n']:04d}.png")).convert("RGBA") for fr in meta["frames"]]
    opt = next((v for k, v in TRIM.items() if name.startswith(k)), None)
    if opt:
        return pack_trimmed(name, meta, frames, opt)
    boxes = [im.getbbox() for im in frames]
    while boxes and boxes[-1] is None:
        boxes.pop(); frames.pop()
    ax, ay = meta["anchor_px"]
    real = [b for b in boxes if b]
    x0 = max(0, min([b[0] for b in real] + [int(ax)]) - MARGIN)
    y0 = max(0, min([b[1] for b in real] + [int(ay)]) - MARGIN)
    x1 = min(frames[0].width, max([b[2] for b in real] + [int(ax) + 1]) + MARGIN)
    y1 = min(frames[0].height, max([b[3] for b in real] + [int(ay) + 1]) + MARGIN)
    s = next(v for k, v in SCALE.items() if name.startswith(k))
    fw, fh = round((x1 - x0) * s), round((y1 - y0) * s)
    cols = max(1, min(len(frames), MAX_W // fw))
    rows = math.ceil(len(frames) / cols)
    sheet = Image.new("RGBA", (cols * fw, rows * fh), (0, 0, 0, 0))
    for i, im in enumerate(frames):
        cell = im.crop((x0, y0, x1, y1)).resize((fw, fh), Image.LANCZOS)
        sheet.paste(cell, ((i % cols) * fw, (i // cols) * fh))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".webp")
    sheet.save(path, "WEBP", quality=88, method=6, exact=True)
    info = dict(src="fx/smoke/" + name + ".webp", fps=meta["fps"], frames=len(frames), fw=fw, fh=fh, cols=cols, rows=rows,
                anchor=[round((ax - x0) * s, 1), round((ay - y0) * s, 1)], palette=meta.get("palette"),
                made_by="Blender 4.2 Mantaflow gas sim, toon-shaded + Freestyle ink (tools/slayride/blender/smoke_sim.py)")
    json.dump(info, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    kb = os.path.getsize(path) // 1024
    print(f"{name}: {len(frames)} frames {fw}x{fh} in {cols}x{rows} -> {sheet.width}x{sheet.height}, {kb} KB, "
          f"GPU {sheet.width * sheet.height * 4 / 2**20:.1f} MB")
    return info


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(d for d in os.listdir(WORK) if os.path.exists(os.path.join(WORK, d, "meta.json")))
    for n in names:
        pack(n)
