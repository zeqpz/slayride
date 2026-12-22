"""The spin arrow frame by frame: its start and its stop at fixed times on the clock, one row a take. Needs the mock RGS.
  python tools/slayride/qa/hud_arrow.py OUT.png [--port 8912] ["name=JS run before the turn" ...]"""
import sys, time
import hud_takes as T, cdp
from PIL import Image, ImageDraw
from pathlib import Path
A = [a for a in T.A if "=" in a] or ["now=1"]; out = T.A[0]
AT = [0, 60, 100, 140, 180, 220, 260, 300, 360, 440, 560, 760]
SEEK = "document.getAnimations().filter(a=>a.effect.target&&a.effect.target.closest('.hb-arrow')).forEach(a=>{a.pause();a.currentTime=Math.min(%d,a.effect.getComputedTiming().duration-.01)});1"
b = cdp.Browser(1200, 675); rows = []
try:
    T.open_game(b, dpr=1.6)
    for a in A:
        n, js = a.split("=", 1); b.js(js + ";HudBar.arrows.start();1"); r = []
        for t in AT: b.js(SEEK % t); r.append(T.crop(b, ".spinkey", [0, 0, 0, 0]))
        b.js("document.getAnimations().filter(a=>a.effect.target&&a.effect.target.closest('.hb-arrow')).forEach(a=>{a.currentTime=2400;a.play()});1"); time.sleep(.1)
        b.js("HudBar.arrows.stop();1"); s = []
        ms = b.js("Math.max(...document.getAnimations().filter(a=>a.effect.target&&a.effect.target.classList.contains('hb-arrow')).map(a=>a.effect.getComputedTiming().duration))")
        for i in range(12): b.js(SEEK % (ms * i / 11)); s.append(T.crop(b, ".spinkey", [0, 0, 0, 0]))
        rows.append((n + "  start", AT, r)); rows.append((n + f"  stop ({ms:.0f} ms)", [round(ms * i / 11) for i in range(12)], s))
        b.js("document.getAnimations().filter(a=>a.effect.target&&a.effect.target.closest('.hb-arrow')).forEach(a=>a.finish());1"); time.sleep(.2)
    print("console", b.console()[:4])
finally: b.close()
w, h = rows[0][2][0].size; S = Image.new("RGB", ((w + 4) * 12, (h + 16) * len(rows)), (18, 18, 22)); d = ImageDraw.Draw(S)
for y, (n, ts, ims) in enumerate(rows):
    for x, (t, im) in enumerate(zip(ts, ims)): S.paste(im, (x * (w + 4), y * (h + 16) + 14)); d.text((x * (w + 4) + 3, y * (h + 16) + 1), (n + "  " if x == 0 else "") + f"{t}", fill=(255, 230, 90))
S.save(out)
