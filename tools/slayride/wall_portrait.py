"""The upright phone's wall (2026-12-17, "make sure nothing is missing resolution"): a phone shows the static plate,
and its 1600-wide copy (bonus_wall_m.webp) was drawn ~3x blown up on an iPhone held upright (1620 CSS px wide at DPR 3).
An upright phone only ever sees the plate's left part (--wall-x 6%: the cabin beside the board), so it gets that part
alone, from the 4K plate, at a size a phone can hold: the left CROP of the width, full height, scaled by SCALE
(1371 x 1836, ~10 MB decoded, ~1.5x at DPR 3 and ~1x at DPR 2, instead of 3x and 2x).

index.html lays it in #bgwall::before, a box the plate's own size and place (left: --wall-x; translate: -(--wall-x)),
so it lands exactly where the whole plate would. CROP covers every upright screen up to 10:16 (it sees at most
.06 x .65 + .35 = .39 of the width).

    .venv/Scripts/python.exe tools/slayride/wall_portrait.py
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A = os.path.join(ROOT, "frontend", "assets")
CROP, SCALE = .42, .85


def main():
    im = Image.open(os.path.join(A, "bonus_wall.webp")).convert("RGB")
    w, h = im.size
    c = im.crop((0, 0, round(w * CROP), h))
    c = c.resize((round(c.width * SCALE), round(c.height * SCALE)), Image.LANCZOS)   # one scale for both axes
    out = os.path.join(A, "bonus_wall_p.webp")
    c.save(out, "WEBP", quality=86, method=6)
    print(out, c.size, os.path.getsize(out) // 1024, "KB", "crop share %.4f" % (round(w * CROP) / w))


if __name__ == "__main__":
    main()
