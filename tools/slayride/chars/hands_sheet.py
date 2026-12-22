"""Every hand Santa has, as the player sees it (the page mirrors him: never judge a hand on the atlas) - at game size and three
times as large, an older version beside this one, and what each should be.

  <python> tools/slayride/chars/hands_sheet.py OUT_PREFIX [--before DIR]      (DIR: another version's frontend/ in it, as strip.py --root)
Writes OUT_PREFIX_1.jpg, _2.jpg ... The rule, on screen: his raised arm is his right one. Palm to us: thumb on the viewer's right,
the strap on his wrist. Back to us: thumb on the viewer's left (up, when the fingers point right), the watch's face."""
import base64, functools, http.server, io, json, os, sys, threading

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "slayride", "qa")]
import cdp  # noqa: E402
import hands as HN  # noqa: E402
from strip import PAGE  # noqa: E402

GAME = 343                                 # his height on a 1200x675 page, px
CW, CH = 158, 150                          # the window round a hand, px at game size
R, L = "right hand", "left hand"
# drawing, clip, frame (before), frame (after), whose hand it has to be, side to us, thumb, wrist; what was wrong
ROWS = [
    ("a_belly", "idle", 0, 0, R, "back", "on top", "watch face", "no thumb: could be either hand"),
    ("a_watch", "watch", 40, 40, R, "back", "behind, on top", "watch face", "size only"),
    ("a_fist", "ring", 76, 76, R, "palm (closed)", "viewer's right", "strap", "watch face inside the wrist"),
    ("a_open", "mega", 82, 82, R, "palm", "viewer's right", "strap", "watch face inside the wrist"),
    ("a_point", "eye", 66, 66, R, "palm (closed)", "on top", "strap", "a LEFT hand"),
    ("a_light", "g_light", 24, 24, R, "back", "viewer's left", "watch face", "a LEFT hand"),
    ("a_rope", "g_rope", 24, 24, R, "palm (closed)", "viewer's right", "strap", "a LEFT hand, watch face inside"),
    ("a_cigar", "g_smoke", 26, 26, R, "back", "viewer's left", "watch face", "a LEFT hand"),
    ("a_coin", "mega", 128, 131, R, "back", "viewer's left", "watch face", "a LEFT hand"),
    ("a_mug", "mug", 30, 30, R, "back", "viewer's left", "watch face", "a LEFT hand"),
    ("a_list", "list", 60, 60, R, "back, fingers down", "viewer's right", "watch face", "a LEFT hand, its ticks mirrored"),
    ("own", "beckon", 40, 40, R, "back", "viewer's left", "watch face", "size only"),
    ("a_hold", "toss", 8, 16, R, "back", "viewer's left", "watch face", "size only"),
    ("a_flick", "toss", 16, 26, R, "back", "viewer's left", "watch face", "size only"),
    ("a_many", "toss_many", 9, 9, R, "back", "viewer's left", "watch face", "size only"),
    ("arm_l", "idle", 0, 0, L, "back, fingers down", "viewer's left", "-", "the measure of all of them"),
    ("l_pull", "tug", 50, 50, L, "back", "in front, tip shows", "-", "size only"),
    ("p_laugh", "big_win", 24, 24, "both hands", "back", "on top", "watch face", "as painted"),
    ("p_lean", "anticipation", 30, 30, "both hands", "back", "inside", "watch face", "as painted"),
    ("p_rain", "mega", 24, 24, "both hands", "palm", "inside", "strap", "watch face inside the wrist"),
    ("p_rodeo", "epic", 40, 40, "both hands", "fists", "inside", "watch face", "as painted"),
    ("p_whip", "bonus", 30, 30, R + " (fist)", "back", "viewer's left", "watch face", "a LEFT hand"),
]
FIG = {"p_laugh": (.40, .47), "p_lean": (.33, .60), "p_rain": (.27, .30), "p_rodeo": (.56, .44), "p_whip": (.24, .56)}     # where to look on the whole-body ones


def shoot(root, frames):
    """{(clip, frame, drawing): (his whole canvas at 3x, the hand's middle in it)}"""
    h = GAME * 3
    scripts = "".join(f'<script src="{n}"></script>' for n in ("loader.js",) if os.path.exists(os.path.join(root, "frontend", n)))
    html = PAGE % ("#000", round(h * 1260 / 1521), h, scripts, '""')

    class Q(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                b = html.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            else:
                super().do_GET()

        def log_message(self, *x):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    b, out = cdp.Browser(1600, 1000), {}
    try:
        b.open(f"http://127.0.0.1:{srv.server_port}/", .3)
        if not b.wait("window.UP||(window.P===null)||__errs.length", 40) or b.js("!window.UP"):
            sys.exit("the rig never came up: " + str(b.js("__errs")))
        for n, clip, f in frames:
            r = b.js("""(()=>{const n=%s;P.only(null);if(!P.pose(%s,%d))return null;const u=P.canvas.toDataURL('image/png');let c=null;
              if(!n.startsWith('p_')){const mine=P.man.parts.filter(p=>!p.sm&&(n==='arm_l'?p.tex==='arm_l':n==='own'?/^(fore_r|f_)/.test(p.tex):p.tex===n)).map(p=>p.name||p.tex);
                P.only(mine);P.pose(%s,%d);const W=P.canvas.width,H=P.canvas.height,k=document.createElement('canvas');k.width=W>>2;k.height=H>>2;const g=k.getContext('2d',{willReadFrequently:true});g.drawImage(P.canvas,0,0,k.width,k.height);
                const d=g.getImageData(0,0,k.width,k.height).data;let a=1e9,b=1e9,x=0,y=0;for(let j=0;j<k.height;j++)for(let i=0;i<k.width;i++)if(d[(j*k.width+i)*4+3]>244){a=Math.min(a,i);x=Math.max(x,i);b=Math.min(b,j);y=Math.max(y,j)}c=[a*4,b*4,x*4,y*4];P.only(null)}
              return [u,c]})()""" % (json.dumps(n), json.dumps(clip), f, json.dumps(clip), f))
            if not r:
                sys.exit(f"{clip}: not in")
            im = Image.open(io.BytesIO(base64.b64decode(r[0].split(",", 1)[1]))).convert("RGBA")
            if r[1]:
                x0, y0, x1, y1 = r[1]
                if n == "arm_l":
                    y0 = y1 - (y1 - y0) * .3
                mid = ((x0 + x1) / 2, (y0 + y1) / 2)
            else:
                mid = (FIG[n][0] * im.width, FIG[n][1] * im.height)
            out[(clip, f, n)] = (im, mid)
        print(os.path.basename(root) or root, "errors", b.js("__errs"))
    finally:
        b.close(); srv.shutdown()
    return out


def cell(shot, k):
    im, (x, y) = shot
    w, h = CW * 3, CH * 3
    bg = Image.new("RGB", (w, h), (143, 134, 200))
    c = im.crop((round(x - w / 2), round(y - h / 2), round(x - w / 2) + w, round(y - h / 2) + h))
    bg.paste(c, (0, 0), c)
    return bg if k == 3 else bg.resize((CW, CH), Image.LANCZOS)


def main():
    a = sys.argv[1:]
    before = None
    if "--before" in a:
        i = a.index("--before"); a.pop(i); before = os.path.abspath(a.pop(i))
    new = shoot(ROOT, [(r[0], r[1], r[3]) for r in ROWS])
    old = shoot(before, [(r[0], r[1], r[2]) for r in ROWS]) if before else None
    try:
        F, B = ImageFont.truetype("arial.ttf", 17), ImageFont.truetype("arialbd.ttf", 19)
    except OSError:
        F = B = ImageFont.load_default()
    drawn = {"own": 1.0, "a_hold": 1.0, "a_flick": 1.0, "a_many": 1.0, "l_pull": 1.24, "a_point": 1.06}
    rows, W = [], 4 * CW * 0 + (CW + CW * 3) * (2 if old else 1) + 330
    for n, clip, f0, f1, who, side, thumb, wrist, was in ROWS:
        im = Image.new("RGB", (W, CH * 3 + 6), (30, 26, 48)); d = ImageDraw.Draw(im); x = 0
        for tag, shots, f in ((("before", old, f0),) if old else ()) + (("after", new, f1),):
            s = shots[(clip, f, n)]
            im.paste(cell(s, 1), (x, CH)); im.paste(cell(s, 3), (x + CW, 0))
            d.text((x + 6, 6), tag, font=B, fill=(255, 230, 90)); d.text((x + 6, 30), f"{clip} {f}", font=F, fill=(230, 226, 245)); d.text((x + 6, CH * 2 + 4), "game size", font=F, fill=(150, 144, 180))
            x += CW * 4
        t = [(n, B), (who, F), ("to us: " + side, F), ("thumb: " + thumb, F), ("wrist: " + wrist, F), ("was: " + was, F)]
        if n in HN.ROW:
            v0 = HN.row(n) * (1.0 if n == "arm_l" else drawn.get(n, 1.2)) / HN.FINGER
            v1 = 1.0 if n == "arm_l" else HN.row(n) * (HN.HELD if n in ("a_hold", "a_flick", "a_many") else HN.SIZE[n]) / HN.FINGER
            t.append((f"size against the leash hand: {v0:.2f} -> {v1:.2f}", F))
        for i, (s, ft) in enumerate(t):
            d.text((x + 12, 12 + 34 * i), s, font=ft, fill=(255, 230, 90) if ft is B else (240, 238, 250))
        rows.append(im)
    per = 4
    for q in range(0, len(rows), per):
        part = rows[q:q + per]
        S = Image.new("RGB", (W, len(part) * part[0].height))
        for i, r in enumerate(part):
            S.paste(r, (0, i * r.height))
        S.save(f"{a[0]}_{q // per + 1}.jpg", quality=90)
    print(a[0], len(rows), "hands,", -(-len(rows) // per), "sheets")


if __name__ == "__main__":
    main()
