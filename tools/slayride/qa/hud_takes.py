"""The bar's takes side by side: one page, several style/script takes swapped into it, the same states of each, cropped
to the bar at real size and at 2x. Needs the mock RGS (rgs/mock_rgs.py <port>) and Pillow.

  python tools/slayride/qa/hud_takes.py OUT.png [--port 8912] [--size 1200x675] [--mobile] [--take NAME=FILE.css ...]
        [--states rest,hover:spinBtn,press:spinBtn,win,rapid,auto,spin,vol,autopop,js:CODE] [--pad L,T,R,B] [--dpr 2]
        [--page index_before.html] [--around SELECTOR] [--cur USD] [--world naughty]

Each take is a stylesheet laid over the page's own (none given: the page as it is). hover / press use the real pointer,
so :hover and :active are the browser's. Rows are states, columns takes. (A js: state with commas in it: separate the
states with ;; instead.)
"""
import base64, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]


def opt(k, d=None, flag=False, many=False):
    out = []
    while k in A:
        i = A.index(k); A.pop(i)
        if flag: return True
        out.append(A.pop(i))
    return out if many else (out[-1] if out else (False if flag else d))


PORT = opt("--port", "8912"); W, H = (int(v) for v in opt("--size", "1200x675").split("x")); MOB = opt("--mobile", flag=True)
TAKES = [t.split("=", 1) for t in opt("--take", many=True)] or [["page", ""]]
STATES = opt("--states", "rest"); STATES = STATES.split(";;" if ";;" in STATES or STATES.startswith("js:") else ","); PAD = [float(v) for v in opt("--pad", "10,10,10,10").split(",")]
DPR = float(opt("--dpr", "2")); PAGE = opt("--page", ""); AROUND = opt("--around", ".hudframe"); CUR = opt("--cur"); WORLD = opt("--world")
os.environ["SLOT_MOCK"] = f"http://localhost:{PORT}"
import cdp
from PIL import Image, ImageDraw

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"


def open_game(b, page="", cur=None, extra="", mobile=False, w=W, h=H, dpr=DPR):
    b.ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=mobile)
    if mobile:
        b.ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE)
        b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
    b.open(cdp.game_url(currency=cur, extra=extra).replace("/?", f"/{page}?", 1), 1)
    if not b.wait("!!document.querySelector('.features.up')", 60): raise RuntimeError("feature cards never came up")
    time.sleep(1.1); b.js("document.querySelector('.features').click()")
    if not b.wait("!document.querySelector('.features') && !document.body.classList.contains('features-up') && RGS.state.authenticated && !state.playing", 30): raise RuntimeError("the game never came up")
    time.sleep(1.8)


def at(b, sel):
    return b.js(f"(()=>{{const r=document.querySelector({sel!r}).getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}})()")


def mouse(b, kind, x, y):
    b.ws.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left" if kind != "mouseMoved" else "none",
              buttons=1 if kind == "mousePressed" else 0, clickCount=0 if kind == "mouseMoved" else 1)


SET = {
    "rest": "", "win": "setRoundWin(28.4e6)", "rapid": "setRapid(true)",
    "auto": "state.auto=25;setAutoBtn()", "spin": "typeof HudBar!='undefined'?HudBar.arrows.start():(document.getElementById('spinBtn').classList.add('armed'),spinArrows.start())",
    "vol": "document.getElementById('audioBtn').click()", "autopop": "document.getElementById('autoBtn').click()",
    "pill": "setActive('chance')", "mute": "setVol('sfx',0);setVol('music',0)",
}
UNDO = {
    "win": "setRoundWin(0)", "rapid": "setRapid(false)", "auto": "state.auto=0;setAutoBtn()",
    "spin": "typeof HudBar!='undefined'?HudBar.arrows.stop():(document.getElementById('spinBtn').classList.remove('armed'),spinArrows.stop())",
    "vol": "closeBars()", "autopop": "autoDismiss&&autoDismiss()", "pill": "setActive(null)", "mute": "setVol('sfx',80);setVol('music',70)",
}


def crop(b, around=AROUND, pad=PAD):
    x, y, w, h = b.js(f"(()=>{{const r=document.querySelector({around!r}).getBoundingClientRect();return [r.left,r.top,r.width,r.height]}})()")
    vw, vh = b.js("[innerWidth,innerHeight]")
    x0, y0, x1, y1 = max(0, x - pad[0]), max(0, y - pad[1]), min(vw, x + w + pad[2]), min(vh, y + h + pad[3])
    d = b.ws.call("Page.captureScreenshot", format="png", clip=dict(x=x0, y=y0, width=x1 - x0, height=y1 - y0, scale=1))
    return Image.open(io.BytesIO(base64.b64decode(d["data"]))).convert("RGB")


def state(b, st):
    k, _, arg = st.partition(":")
    if k in ("hover", "press"):
        x, y = at(b, "#" + arg if arg[0] not in ".#" else arg); mouse(b, "mouseMoved", x, y); time.sleep(.25)
        if k == "press": mouse(b, "mousePressed", x, y); time.sleep(.13)
    elif k == "js": b.js(arg + ";1"); time.sleep(.5)
    else: b.js((SET[k] or "1") + ";1"); time.sleep(1.1 if k in ("win", "vol", "autopop", "pill", "spin") else .35)
    im = crop(b)
    if k == "press": mouse(b, "mouseMoved", 5, 5); mouse(b, "mouseReleased", 5, 5)
    if k == "hover": mouse(b, "mouseMoved", 5, 5)
    if k in UNDO: b.js(UNDO[k] + ";1")
    time.sleep(.45)
    return im


def main():
    out = A[0]; os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    b = cdp.Browser(W, H); cols = []
    try:
        open_game(b, PAGE, CUR, mobile=MOB)
        if WORLD: b.js(f"document.documentElement.dataset.world={WORLD!r};1"); time.sleep(1)
        for name, f in TAKES:
            css = open(f, encoding="utf-8").read() if f else ""
            b.js("(()=>{let s=document.getElementById('__take')||document.head.appendChild(Object.assign(document.createElement('style'),{id:'__take'}));s.textContent=" + __import__("json").dumps(css) + "})();1")
            time.sleep(.5)
            cols.append((name, [(st, state(b, st)) for st in STATES]))
        print("console", b.console()[:4])
    finally:
        b.close()
    cw = max(im.width for _, c in cols for _, im in c) + 12
    rh = [max(c[i][1].height for _, c in cols) + 24 for i in range(len(STATES))]
    S = Image.new("RGB", (cw * len(cols), sum(rh)), (20, 20, 24)); dr = ImageDraw.Draw(S)
    for ci, (name, c) in enumerate(cols):
        y = 0
        for i, (st, im) in enumerate(c):
            dr.text((ci * cw + 6, y + 5), f"{name} / {st[:40]}", fill=(255, 230, 90)); S.paste(im, (ci * cw + 6, y + 20)); y += rh[i]
    S.save(out); print(out, S.size)


if __name__ == "__main__": main()
