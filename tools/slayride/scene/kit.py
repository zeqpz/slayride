"""Cut the near-plane sheets (flat magenta, 4K) into single complete pieces: art/slayride/scene/kit/<sheet>_<nn>.webp at
half the drawing's size, and one numbered contact sheet per drawing in qa/shots/scenes/ to pick from.
  python tools/slayride/scene/kit.py [sheet ...]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
from PIL import ImageDraw
SHEETS = {'p4_near_base_a': 13, 'p4_near_base_b': 13, 'p8_near_snowed': 13, 'p8_near_naughty': 13, 'p8_near_stash': 25, 'p8_near_nog': 13, 'p5_drift': 13}
RAW, OUT = 'art/slayride/raw/', 'art/slayride/scene/kit/'
os.makedirs(OUT, exist_ok=True)
for name in sys.argv[1:] or SHEETS:
    k = key(f'{RAW}{name}.png'); ps = pieces(k, min_share=.0025, join=SHEETS.get(name, 13))
    prev = Image.new('RGB', (1900, 1000), (120, 110, 150)); d = ImageDraw.Draw(prev); x = y = rh = 0
    for i, p in enumerate(ps):
        c = fit(cut(k, p), .5); save(c, f'{OUT}{name[3:]}_{i:02d}.webp', quality=93, method=3)
        im = Image.fromarray((c * 255).astype('uint8')); im.thumbnail((370, 300))
        if x + im.width > 1900: x = 0; y += rh + 8; rh = 0
        prev.paste(im, (x, y), im); d.text((x + 4, y + 4), f'{i} {c.shape[1]}x{c.shape[0]}', fill=(255, 255, 0)); x += im.width + 8; rh = max(rh, im.height)
    prev.crop((0, 0, 1900, y + rh + 4)).save(f'qa/shots/scenes/kit_{name[3:]}.png'); print(name, len(ps))
