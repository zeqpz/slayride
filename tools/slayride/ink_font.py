"""The inked heading face, "Slay Ink": the red painted capitals of the ledger concept (PAYS, SANTA'S SACKS), traced from a
lettering sheet drawn in that hand (art/slayride/jobs/p1_letters.json -> art/slayride/raw/p_letters.png, 1536 x 1024).

48 characters: A-Z, 0-9 and & ! ? ' . , : - / % ( ). Lowercase letters are the same capitals, so nothing falls back for its case;
the bullet, the times sign, the dashes and the curly quotes are made from the drawn marks. The digits also have a one-width
set under OpenType "tnum". A character it does not have (accents, other scripts) falls back to Fredoka: the page asks
Panels.inked(text) first, so a word never mixes the two.

  .venv/Scripts/python.exe tools/slayride/ink_font.py   ->  frontend/assets/fonts/slayink.woff2 (or .woff without brotli)
"""
import os, sys
import numpy as np
import cv2
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "art", "slayride", "raw", "p_letters.png")
OUT = os.path.join(ROOT, "frontend", "assets", "fonts")
ROWS = ["ABCDEFGH", "IJKLMNOP", "QRSTUVWX", "YZ012345", "6789&!?'", ".,:-/%()"]
CAP, SB = 700, 34


def main():
    g = cv2.imread(SRC, cv2.IMREAD_GRAYSCALE); H, W = g.shape
    soft = cv2.GaussianBlur(g, (0, 0), .9); ink = (soft < 128).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(ink)
    marks = [i for i in range(1, n) if st[i, 4] > 60]
    rows = [[] for _ in ROWS]
    edges = [0, 200, 390, 570, 740, 900, H]
    for i in marks: rows[next(r for r in range(6) if edges[r] <= cen[i][1] < edges[r + 1])].append(i)
    G = {}
    for r, chars in enumerate(ROWS):
        ids = sorted(rows[r], key=lambda i: cen[i][0]); xs = np.array([cen[i][0] for i in ids]); gaps = np.diff(xs)
        cut = sorted(np.argsort(gaps)[::-1][:len(chars) - 1]); groups, a = [], 0
        for c in cut: groups.append(ids[a:c + 1]); a = c + 1
        groups.append(ids[a:])
        assert len(groups) == len(chars), (chars, len(groups))
        for ch, gr in zip(chars, groups):
            x0 = min(st[i, 0] for i in gr); x1 = max(st[i, 0] + st[i, 2] for i in gr); y0 = min(st[i, 1] for i in gr); y1 = max(st[i, 1] + st[i, 3] for i in gr)
            G[ch] = dict(ids=gr, box=(x0, y0, x1, y1), row=r)
    base = {r: np.median([G[c]["box"][3] for c in chars if c.isalnum() and c not in "QJ"]) for r, chars in enumerate(ROWS[:5])}
    cap = np.median([G[c]["box"][3] - G[c]["box"][1] for c in "ABDEFHIKLMNPRTUVWXYZ"])
    base[5] = G["%"]["box"][3] - 2   # the marks' row: % stands on the line
    k = CAP / cap; print("capitals", cap, "px; row baselines", {r: float(v) for r, v in base.items()})

    def polys(ch):
        x0, y0, x1, y1 = G[ch]["box"]; m = np.isin(lab[max(0, y0 - 4):y1 + 4, max(0, x0 - 4):x1 + 4], G[ch]["ids"]).astype(np.float32)
        a = cv2.resize(m, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC); a = (cv2.GaussianBlur(a, (0, 0), 1.9) > .5).astype(np.uint8)
        cs, hier = cv2.findContours(a, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); out = []
        for i, c in enumerate(cs):
            if cv2.contourArea(c) < 60: continue
            p = cv2.approxPolyDP(c, 1.25, True)[:, 0, :].astype(float) / 3
            pts = [((x - 4) * k, (base[G[ch]["row"]] - (y0 - 4 + y)) * k) for x, y in p]
            area = sum(pts[j][0] * pts[(j + 1) % len(pts)][1] - pts[(j + 1) % len(pts)][0] * pts[j][1] for j in range(len(pts)))
            if (area > 0) != (hier[0][i][3] >= 0): pts = pts[::-1]
            out.append(pts)
        return out, (x1 - x0) * k

    names, cmap, glyf, hmtx = [".notdef", "space"], {32: "space", 160: "space"}, {}, {}
    glyf[".notdef"] = TTGlyphPen(None).glyph(); hmtx[".notdef"] = (400, 0); glyf["space"] = TTGlyphPen(None).glyph(); hmtx["space"] = (250, 0)
    def add(name, ps, w, codes, dx=0, dy=0, sb=SB, adv=None):
        pen = TTGlyphPen(None)
        off = sb + dx if adv is None else (adv - w) / 2
        for p in ps:
            q = [(round(x + off), round(y + dy)) for x, y in p]; pen.moveTo(q[0])
            for t in q[1:]: pen.lineTo(t)
            pen.closePath()
        glyf[name] = pen.glyph(); hmtx[name] = (round(w + 2 * sb) if adv is None else adv, 0); names.append(name)
        for c in codes: cmap[c] = name
    tight = {"A": 10, "T": 12, "V": 10, "Y": 10, "L": 22, "J": 14, "F": 20, "P": 20, "W": 14, "'": 20, ".": 26, ",": 26, "/": 14}
    dig = max(polys(c)[1] for c in "0123456789") + 2 * 26
    for ch in "".join(ROWS):
        ps, w = polys(ch); nm = "uni%04X" % ord(ch); codes = [ord(ch)] + ([ord(ch.lower())] if ch.isalpha() and ch != "X" else [])
        dy = 0
        if ch == "'": codes += [0x2019, 0x2018]
        if ch == "-": codes += [0x2013, 0x2012, 0x2212]
        add(nm, ps, w, codes, dy=dy, sb=tight.get(ch, SB))
        if ch.isdigit(): add(nm + ".tnum", ps, w, [], adv=round(dig))
    ps, w = polys("."); add("bullet", ps, w, [0xB7, 0x2022], dy=250)
    ps, w = polys("-"); add("emdash", [[(x * 1.0, y) for x, y in p] for p in ps] + [[(x + w * .72, y + 6) for x, y in p] for p in ps], w * 1.72, [0x2014])
    # the times sign: the X, small, on the middle of the line
    ps, w = polys("X"); add("multiply", [[(x * .62, y * .62 + 110) for x, y in p] for p in ps], w * .62, [0xD7, ord("x")])   # (typed small, x is the times sign: x50000)
    fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder(names); fb.setupCharacterMap(cmap); fb.setupGlyf(glyf)
    gl = fb.font["glyf"]; fb.setupHorizontalMetrics({n: (hmtx[n][0], getattr(gl[n], "xMin", 0) or 0) for n in names})
    fb.setupHorizontalHeader(ascent=860, descent=-190); fb.setupNameTable(dict(familyName="Slay Ink", styleName="Regular", uniqueFontIdentifier="SlayInk-1", fullName="Slay Ink", psName="SlayInk-Regular", version="Version 1.0"))
    fb.setupOS2(sTypoAscender=860, sTypoDescender=-190, sTypoLineGap=0, usWinAscent=900, usWinDescent=220, sCapHeight=CAP, sxHeight=CAP); fb.setupPost()
    fb.addOpenTypeFeatures("feature tnum { " + " ".join(f"sub uni{ord(c):04X} by uni{ord(c):04X}.tnum;" for c in "0123456789") + " } tnum;")
    try:
        import brotli; fb.font.flavor, ext = "woff2", "woff2"
    except ImportError: fb.font.flavor, ext = "woff", "woff"
    p = os.path.join(OUT, "slayink." + ext); fb.save(p); print(p, os.path.getsize(p), "bytes,", len(names), "glyphs")


main()
