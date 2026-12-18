"""Slay Ride's handwriting: a web font traced from two hand-lettered sheets (owner, 2026-12-17: the bonus's "you won"
information box "should be redone with a font and background art generated with openrouter in the correct generation
resolution to look like a hand written list").

The sheets were drawn by Gemini 3 Pro Image (OpenRouter, 2K, 2048 x 2048): art/slayride/raw/hand_upper.png (A-Z, 0-9,
6 x 6) and hand_lower.png (a-z and . , ! ? ' - : ; ( ) / + % & " $, 6 x 7), black ink on white. Each character is found
(its ink, its dots and strokes joined), set on its row's baseline, traced (OpenCV contours, smoothed, simplified to
about a pixel) and put in a TrueType font with fontTools: 1000 units to the em, capitals 700 high, x-height 480.
Characters it has no drawing for (accents, other scripts) fall back to the next font in the stack.

  .venv/Scripts/python.exe tools/slayride/hand_font.py [--debug DIR]   ->  frontend/assets/fonts/slayhand.woff
"""
import os, sys
import numpy as np
import cv2
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets", "fonts")
UPPER = ["ABCDEF", "GHIJKL", "MNOPQR", "STUVWX", "YZ0123", "456789"]
LOWER = ["abcdef", "ghijkl", "mnopqr", "stuvwx", "yz.,!?", "'-:;()", "/+%&\"$"]
CAP, XH = 700, 480
DESC = set("gjpqyQJ,;()/$")          # may hang below the line: not used to find it
SB = 46                              # side bearing, units


def glyphs(path, rows):
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    H, W = g.shape
    soft = cv2.GaussianBlur(g, (0, 0), 1.2)
    ink = (soft < 110).astype(np.uint8)
    # the sheet's own edge (a photo of paper on a table) and specks: only marks well inside, of a pen's size
    n, lab, st, cen = cv2.connectedComponentsWithStats(ink)
    keep = np.zeros_like(ink)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < 40 or x <= 2 or y <= 2 or x + w >= W - 2 or y + h >= H - 2 or (max(w, h) > 600):
            continue
        keep[lab == i] = 1
    # the marks, grouped: rows by their centres' height (split at the biggest gaps), then characters by their centres
    # across the row (the same) - so an i's dot or a colon's two dots join their character
    lab2 = np.where(keep > 0, lab, 0)
    marks = [i for i in np.unique(lab2) if i]
    cy = np.array([cen[i][1] for i in marks]); cx = np.array([cen[i][0] for i in marks])
    def split(vals, k):
        o = np.argsort(vals); gaps = np.diff(vals[o])
        cut = sorted(np.argsort(gaps)[::-1][:k - 1])
        groups, a = [], 0
        for c in cut:
            groups.append(o[a:c + 1]); a = c + 1
        groups.append(o[a:])
        return groups
    out = {}
    for grp, chars in zip(split(cy, len(rows)), rows):
        boxes = []
        for sub, ch in zip(split(cx[grp], len(chars)), chars):
            ids = [marks[grp[j]] for j in sub]
            x0 = min(st[i][0] for i in ids); x1 = max(st[i][0] + st[i][2] for i in ids)
            t = min(st[i][1] for i in ids); b = max(st[i][1] + st[i][3] for i in ids)
            boxes.append((ch, x0, t, x1, b, ids))
        # the row's baseline: where the letters that sit on it end
        base = np.median([b[4] for b in boxes if b[0] not in DESC and b[0] not in "'\"-+*~"])
        for ch, x0, t, x1, b, ids in boxes:
            m = np.isin(lab[t - 6:b + 6, x0 - 6:x1 + 6], ids).astype(np.uint8)
            m &= (soft[t - 6:b + 6, x0 - 6:x1 + 6] < 110).astype(np.uint8)
            out[ch] = dict(mask=m, ox=x0 - 6, oy=t - 6, base=base, h=b - t, w=x1 - x0)
    return out


def trace(info, k):
    """the glyph's outline in font units: contours from a softened mask, simplified, y up from the baseline"""
    m = info["mask"]
    big = cv2.resize(m.astype(np.float32), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    big = (cv2.GaussianBlur(big, (0, 0), 1.4) > .5).astype(np.uint8)
    cs, hier = cv2.findContours(big, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    xs = np.where(m.any(0))[0]
    left = xs[0]
    polys = []
    for i, c in enumerate(cs):
        if cv2.contourArea(c) < 18:
            continue
        a = cv2.approxPolyDP(c, 1.6, True)[:, 0, :].astype(np.float64) / 2
        if len(a) < 3:
            continue
        hole = hier[0][i][3] >= 0
        pts = [((x - left) * k + SB, (info["base"] - (info["oy"] + y)) * k) for x, y in a]
        area = sum(pts[j][0] * pts[(j + 1) % len(pts)][1] - pts[(j + 1) % len(pts)][0] * pts[j][1] for j in range(len(pts))) / 2
        # TrueType: outer contours clockwise, holes counter-clockwise (y up)
        if (area > 0) != hole:
            pts = pts[::-1]
        polys.append([(round(x), round(y)) for x, y in pts])
    adv = round((xs[-1] - xs[0] + 1) * k + 2 * SB)
    return polys, adv


def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    up = glyphs(os.path.join(RAW, "hand_upper.png"), UPPER)
    lo = glyphs(os.path.join(RAW, "hand_lower.png"), LOWER)
    kc = CAP / np.median([up[c]["h"] for c in "ABCDEFHIKLMNPRTUVWXYZ"])
    kx = XH / np.median([lo[c]["h"] for c in "acemnorsuvwxz"])
    print("capitals %.1f px tall, x-height %.1f px -> %.3f and %.3f units a pixel" % (CAP / kc, XH / kx, kc, kx))
    fb = FontBuilder(1000, isTTF=True)
    names, cmap, glyf, hmtx = [".notdef", "space"], {32: "space", 160: "space"}, {}, {}
    pen = TTGlyphPen(None)
    glyf[".notdef"] = pen.glyph(); hmtx[".notdef"] = (500, 0)
    glyf["space"] = TTGlyphPen(None).glyph(); hmtx["space"] = (270, 0)
    for src, k in ((up, kc), (lo, kx)):
        for ch, info in src.items():
            gname = "uni%04X" % ord(ch)
            polys, adv = trace(info, k)
            p = TTGlyphPen(None)
            for poly in polys:
                p.moveTo(poly[0])
                for pt in poly[1:]:
                    p.lineTo(pt)
                p.closePath()
            glyf[gname] = p.glyph(); hmtx[gname] = (adv, SB)
            names.append(gname); cmap[ord(ch)] = gname
            if ch in "'\"":   # the other way round of each quote mark: the drawing turned half round
                xs_ = [x for q in polys for x, _ in q]; ys_ = [y for q in polys for _, y in q]
                cx, cy = (min(xs_) + max(xs_)) / 2, (min(ys_) + max(ys_)) / 2
                p2 = TTGlyphPen(None)
                for poly in polys:
                    q = [(round(2 * cx - x), round(2 * cy - y)) for x, y in poly]
                    p2.moveTo(q[0])
                    for pt in q[1:]:
                        p2.lineTo(pt)
                    p2.closePath()
                g2 = gname + ".close"
                glyf[g2] = p2.glyph(); hmtx[g2] = (adv, SB); names.append(g2)
                # the sheet's ' is an opening mark and its " a closing one: as typed, both read as closing marks
                opening, closing = (gname, g2) if ch == "'" else (g2, gname)
                cmap[ord(ch)] = closing
                cmap[0x2018 if ch == "'" else 0x201C] = opening
                cmap[0x2019 if ch == "'" else 0x201D] = closing
    # the curly quotes, dashes and the times sign drawn with their plain cousins
    for alt, base in {"\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00d7": "x"}.items():
        cmap[ord(alt)] = cmap[ord(base)]
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({n: hmtx[n] for n in names})
    fb.setupHorizontalHeader(ascent=930, descent=-270)
    fb.setupNameTable({"familyName": "Slay Hand", "styleName": "Regular", "uniqueFontIdentifier": "SlayHand-Regular-2026-12-17",
                       "fullName": "Slay Hand Regular", "psName": "SlayHand-Regular", "version": "Version 1.000"})
    fb.setupOS2(sTypoAscender=930, sTypoDescender=-270, sTypoLineGap=0, usWinAscent=1000, usWinDescent=300, sxHeight=XH, sCapHeight=CAP)
    fb.setupPost()
    os.makedirs(OUT, exist_ok=True)
    ttf = os.path.join(OUT, "slayhand.ttf")
    fb.save(ttf)
    f = TTFont(ttf); f.flavor = "woff"; f.save(os.path.join(OUT, "slayhand.woff"))
    os.remove(ttf)
    print("slayhand.woff", len(names) - 2, "glyphs,", os.path.getsize(os.path.join(OUT, "slayhand.woff")) // 1024, "KB")
    if dbg:
        os.makedirs(dbg, exist_ok=True)
        for nm, src in (("upper", up), ("lower", lo)):
            vis = []
            for ch, info in src.items():
                vis.append(cv2.resize(info["mask"] * 255, (60, 80)))
            cv2.imwrite(os.path.join(dbg, nm + "_cuts.png"), np.hstack(vis))


if __name__ == "__main__":
    main()
