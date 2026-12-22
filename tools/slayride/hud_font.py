"""The bar's figures: Fredoka Bold's ten digits, all one width (Fredoka has no tabular figures of its own: its 1 is a
third narrower than its 0, so a counting balance shook sideways). Only 0-9 are in the file; everything else in a figure
- the currency, the comma, the point - is still Fredoka's. Written to frontend/assets/fonts/huddigits.woff2 (1.7 KB; a file and
not a data: URL, since the casino's page rules on data: fonts are not known).

  python tools/slayride/hud_font.py        (fontTools + brotli)
"""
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
f.flavor = "woff2"; out = ROOT / "frontend/assets/fonts/huddigits.woff2"; f.save(out); print(out.stat().st_size, "bytes")
