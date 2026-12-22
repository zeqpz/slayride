"""Slay Ride effects, one exact millisecond at a time: the drawn effects (frontend/effects.js) are functions of time, so
this puts one on the real board, asks for each moment in turn and lays the pictures on a sheet - nothing is missed
because the machine was busy. Needs the mock RGS.

  python tools/slayride/qa/fxsteps.py OUT.jpg SETUP.js T0:T1:STEP|t,t,t [--port 8916] [--size 1600x900] [--dpr 1] [--mobile]
         [--crop x,y,w,h (shares of the window)] [--cols N] [--scale 1]
SETUP.js runs in the game and must return (a promise of) a function draw(t)."""
import base64, io, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i)
    return True if flag else A.pop(i)
PORT = opt("--port", "8916"); W, H = (int(v) for v in opt("--size", "1600x900").split("x")); DPR = float(opt("--dpr", "1")); MOB = opt("--mobile", flag=True)
CROP = [float(v) for v in opt("--crop", "0,0,1,1").split(",")]; COLS = int(opt("--cols", "0")); SCALE = float(opt("--scale", "1")); EXTRA = opt("--extra", "")
os.environ["SLOT_MOCK"] = f"http://localhost:{PORT}"
import cdp
from PIL import Image, ImageDraw
out, setup, ts = A[0], open(A[1], encoding="utf-8").read(), A[2]
ts = [float(v) for v in ts.split(",")] if ":" not in ts else (lambda a, b, s: [a + s * i for i in range(int((b - a) / s) + 1)])(*(float(v) for v in ts.split(":")))
b = cdp.Browser(W, H)
try:
    b.ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DPR, mobile=MOB)
    if MOB:
        b.ws.call("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"); b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
    b.preload("window.__errs=[];addEventListener('error',e=>window.__errs.push(String(e.message)));")
    b.open(cdp.game_url(extra=EXTRA), 1)
    if not b.wait("!!document.querySelector('.features.up')", 60): raise SystemExit("feature cards never came up")
    time.sleep(1); b.js("document.querySelector('.features').click()"); b.wait("!document.querySelector('.features') && !state.playing", 30); time.sleep(.8)
    b.js("(async()=>{window.__draw=await (async()=>{" + setup + "})();})()")
    clip = dict(x=CROP[0] * W, y=CROP[1] * H, width=CROP[2] * W, height=CROP[3] * H, scale=1); ims = []
    for t in ts:
        b.js(f"(async()=>{{await __draw({t});await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}})()")
        ims.append((t, Image.open(io.BytesIO(base64.b64decode(b.ws.call("Page.captureScreenshot", format="png", clip=clip)["data"]))).convert("RGB")))
    print(json.dumps(dict(errors=b.js("window.__errs"), console=b.console()[:4])))
finally: b.close()
w, h = int(ims[0][1].width * SCALE), int(ims[0][1].height * SCALE); c = COLS or max(1, min(len(ims), 1900 // w)); r = -(-len(ims) // c)
S = Image.new("RGB", (c * (w + 4), r * (h + 16)), (18, 18, 22)); d = ImageDraw.Draw(S)
for i, (t, im) in enumerate(ims):
    x, y = i % c * (w + 4), i // c * (h + 16); S.paste(im.resize((w, h), Image.LANCZOS), (x, y + 15)); d.text((x + 3, y + 1), f"{t:.0f} ms", fill=(255, 230, 90))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); S.save(out, quality=90); print(out, S.size)
