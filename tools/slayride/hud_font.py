"""The bar's figures: Fredoka Bold's ten digits, all one width (Fredoka has no tabular figures of its own: its 1 is a
third narrower than its 0, so a counting balance shook sideways). Only 0-9 are in the file; everything else in a figure
- the currency, the comma, the point - is still Fredoka's. Written into frontend/hud.css as a data: URL (about 1.5 KB),
between the two marks, so it costs no request and is there on the first paint.

  python tools/slayride/hud_font.py        (fontTools + brotli)
"""
import base64, io, re
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import subset
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

ROOT = Path(__file__).resolve().parents[2]
f = instantiateVariableFont(TTFont(ROOT / "frontend/assets/fredoka.woff2"), {"wght": 700, "wdth": 100})
o = subset.Options(); o.layout_features = []; o.notdef_outline = False; o.name_IDs = [0, 13]; o.hinting = False
s = subset.Subsetter(o); s.populate(text="0123456789"); s.subset(f)
cmap, hmtx, glyf = f.getBestCmap(), f["hmtx"], f["glyf"]
W = hmtx[cmap[ord("0")]][0]                      # every digit takes the 0's width, its shape centred in it
for ch in "0123456789":
    g = cmap[ord(ch)]; adv, _ = hmtx[g]; gl = glyf[g]
    dx = round((W - (gl.xMax - gl.xMin)) / 2) - gl.xMin
    gl.coordinates = GlyphCoordinates([(x + dx, y) for x, y in gl.coordinates]); gl.recalcBounds(glyf)
    print(ch, adv, "->", W, "side", gl.xMin, W - gl.xMax)
    hmtx[g] = (W, gl.xMin)
f.flavor = "woff2"; b = io.BytesIO(); f.save(b)
print(len(b.getvalue()), "bytes")
css = ROOT / "frontend/hud.css"
t = css.read_text(encoding="utf-8")
new = "/*digits*/url(data:font/woff2;base64," + base64.b64encode(b.getvalue()).decode() + ") format(\"woff2\")/*end digits*/"
t, n = re.subn(r"/\*digits\*/.*?/\*end digits\*/", lambda m: new, t, flags=re.S)
assert n == 1, "hud.css has no /*digits*/ ... /*end digits*/"
css.write_text(t, encoding="utf-8", newline="\n")
