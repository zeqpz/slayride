"""The Christmas Bong's SYMBOL (GP) from the very drawing its column show uses (frontend/effects.js, class Bong), short enough for
a cell: every bulb lit, the bowl burning, its snow on. Needs the mock RGS (port as argument).
  <venv python> tools/slayride/fx/bong_symbol.py 8916   -> art/slayride/symbols_static/GP.png (1024), frontend/assets/flat/GP.webp (400)
then symrig.py -- GP, blender_pack.py GP, align_clips.py, centre_symbols.py"""
import base64, io, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")); sys.path.insert(0, os.path.join(ROOT, "tools", "slayride", "qa"))
os.environ["SLOT_MOCK"] = f"http://localhost:{sys.argv[1] if len(sys.argv) > 1 else 8916}"
import cdp
from PIL import Image
b = cdp.Browser(1200, 675)
try:
    b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(1); b.js("document.querySelector('.features').click()"); time.sleep(2)
    d = b.js("""(async()=>{await FX.bongReady(); const u=1.2, H=770, tube=240*u;
      const o=new FX.Bong($("fxLayer"),{x:400,y:34,w:200,h:H*u-74},{label:"x2",tube,numW:200,seed:11,dir:1,k:1}); o.lit=()=>1; o.smokeOnly=1;
      const c=document.createElement("canvas"); c.width=c.height=1024; const g=c.getContext("2d"); g.lineCap=g.lineJoin="round"; g.translate(512,980); g.scale(u,u); g.translate(0,-o.H); o.paint(g,930); o.remove(); return c.toDataURL("image/png")})()""")
    im = Image.open(io.BytesIO(base64.b64decode(d.split(",")[1]))).convert("RGBA")
finally: b.close()
bb = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox(); print(im.size, bb)
im.save(os.path.join(ROOT, "art", "slayride", "symbols_static", "GP.png"))
c = im.crop(bb); k = 372 / max(c.size); c = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS); f = Image.new("RGBA", (400, 400)); f.alpha_composite(c, ((400 - c.width) // 2, (400 - c.height) // 2)); f.save(os.path.join(ROOT, "frontend", "assets", "flat", "GP.webp"), "WEBP", quality=90)
