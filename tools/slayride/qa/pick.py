"""Lay chosen moments of a capture side by side, big enough to judge.
  python tools/slayride/qa/pick.py OUT.jpg WIDTH FRAMES_DIR:ms,ms,ms [FRAMES_DIR:ms,...] [--crop x,y,w,h]   (crop in fractions)"""
import os, sys
from PIL import Image, ImageDraw
A = sys.argv[1:]; crop = None
if '--crop' in A: i = A.index('--crop'); A.pop(i); crop = [float(v) for v in A.pop(i).split(',')]
out, W, rows = A[0], int(A[1]), []
for q in A[2:]:
    d, ms = q.rsplit(':', 1); fs = sorted(f for f in os.listdir(d) if f.endswith('.jpg')); T = [int(f.split('_')[1].split('.')[0]) for f in fs]; r = []
    for m in ms.split(','):
        j = min(range(len(T)), key=lambda j: abs(T[j] - int(m))); im = Image.open(os.path.join(d, fs[j])).convert('RGB')
        if crop: w, h = im.size; im = im.crop((int(crop[0] * w), int(crop[1] * h), int((crop[0] + crop[2]) * w), int((crop[1] + crop[3]) * h)))
        ImageDraw.Draw(im).text((6, 4), f'{T[j]} ms', fill=(255, 255, 0)); r.append(im)
    rows.append(r)
n = max(map(len, rows)); w = W // n; H = [round(max(i.height * w / i.width for i in r)) for r in rows]; s = Image.new('RGB', (w * n, sum(H)), (16, 16, 22)); y = 0
for r, h in zip(rows, H):
    for i, im in enumerate(r): s.paste(im.resize((w - 4, round(im.height * (w - 4) / im.width)), Image.LANCZOS), (i * w, y))
    y += h
s.save(out, quality=88)
