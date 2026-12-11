"""Contact strip of a rigged symbol's Blender renders: every 2nd frame of hit and burn, every 4th of idle, on the
board's cell colour.   .venv/Scripts/python.exe tools/slayride/qa/symstrip.py <ID> [out.png]"""
import os, sys
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sid = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'art', 'slayride', 'renders', f'_strip_{sid}.png')
T = 130
rows = []
for clip, step in (('land', 2), ('idle', 4), ('hit', 2), ('burn', 2)):
    d = os.path.join(ROOT, 'art', 'slayride', 'renders', 'flat', sid, clip)
    fs = sorted(f for f in os.listdir(d) if f.endswith('.png'))[::step]
    rows.append((clip, [Image.open(os.path.join(d, f)).convert('RGBA') for f in fs]))
W = max(len(r[1]) for r in rows) * T + 50
sheet = Image.new('RGB', (W, len(rows) * T), (24, 32, 58))
dr = ImageDraw.Draw(sheet)
for i, (clip, ims) in enumerate(rows):
    dr.text((4, i * T + 4), clip, fill=(255, 255, 0))
    for j, im in enumerate(ims):
        t = Image.new('RGBA', (T, T), (24, 32, 58, 255)); im = im.resize((T, T), Image.LANCZOS); t.alpha_composite(im)
        sheet.paste(t.convert('RGB'), (50 + j * T, i * T))
sheet.save(out)
print(out)
