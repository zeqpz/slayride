"""Slay Ride motion capture: record a real moment of the game in headless Chrome and lay its frames out on a timed
contact sheet, so a still can never hide a stiff, popping or missing animation. Needs the mock RGS running
(rgs/mock_rgs.py <port>), Pillow. Every scene finishes in well under a minute.

  python tools/slayride/qa/capture.py OUT SCENE [SCENE ...] [--port 8901] [--size 1200x675] [--mobile] [--every 100]
                                      [--secs N] [--crop x,y,w,h] [--cols N] [--video] [--throttle 4] [--extra "&x=1"]

SCENE
  load            the loading ident and the feature cards
  idle[:secs]     the base game at rest                          spin[:n]       n live base spins, back to back
  menu            the Bonus Buy opening, a card armed, closing   rules          Game Information, its pages turned one by one
  pops            autoplay and volume pop-ups                     replay:MODE:ID a real book (Start Replay pressed)
  scene:NAME      zombie (SNOWED IN) | midnight | nitro | stash   intro:KIND     bonusIntro: premium | midnight | fillup
  win:X           the win screen at X times the bet               react:NAME     Santa's clip (win, big_win, lose, ...)
  js:FILE         run a snippet, then record                      still          one still of the base game
Each scene writes OUT/<scene>_sheet.jpg (frames with their ms), OUT/<scene>_last.png and the frames in OUT/<scene>/.
Prints JSON: frames, fps seen, console errors. The page is really visible, so rAF and CSS animations run.
Fixtures (base): win 2209 / 28457, big 70606, 50x+ 95613, fillup trigger 35477, midnight trigger 20842; premium 5,
midnight 0, fillup 0, nitro 0; the snowman/bong ENCORE max win base 1875; two of them base 68; jackpot base 19.
"""
import re, base64, io, json, os, select, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i)
    return True if flag else A.pop(i)
PORT = opt("--port", "8901"); SIZE = opt("--size", "1200x675"); MOBILE = opt("--mobile", flag=True)
EVERY = int(opt("--every", "100")); SECS = opt("--secs"); CROP = opt("--crop"); COLS = int(opt("--cols", "0"))
VIDEO = opt("--video", flag=True); THR = float(opt("--throttle", "1")); EXTRA = opt("--extra", "")
BASE = f"http://localhost:{PORT}"
os.environ["SLOT_MOCK"] = BASE
import cdp
from PIL import Image, ImageDraw

W, H = (int(v) for v in SIZE.split("x"))
ERRS = "window.__errs=[];addEventListener('error',e=>window.__errs.push(String(e.message)));addEventListener('unhandledrejection',e=>window.__errs.push('rejection: '+String(e.reason&&e.reason.stack||e.reason)));"
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"


def record(b, secs, start=None):
    """Screencast for `secs`; `start` is JS run just after the first frame. Returns [(ms, jpeg bytes)]."""
    ws, frames = b.ws, []
    ws.events.clear()
    ws.call("Page.startScreencast", format="jpeg", quality=82, everyNthFrame=1)
    if start: b.js("setTimeout(()=>{" + start + "},60);1", await_=False)
    t0 = time.time()
    while time.time() - t0 < secs:
        if not ws.buf and not select.select([ws.s], [], [], .05)[0]: 
            pass
        else:
            m = ws.recv()
            if "method" in m: ws.events.append(m)
        for m in [e for e in ws.events if e["method"] == "Page.screencastFrame"]:
            ws.events.remove(m); p = m["params"]
            frames.append((p["metadata"]["timestamp"] * 1000, p["data"]))
            ws.id += 1; ws.send({"id": ws.id, "method": "Page.screencastFrameAck", "params": {"sessionId": p["sessionId"]}})
    ws.call("Page.stopScreencast")
    if not frames: return []
    z = frames[0][0]
    return [(t - z, base64.b64decode(d)) for t, d in frames]


def sheet(name, frames, out, every):
    os.makedirs(os.path.join(out, name), exist_ok=True)
    for f in os.listdir(os.path.join(out, name)):                    # the last take's frames, or they get mixed with this one's
        if re.fullmatch(r'\d{3}_\d{5}\.jpg', f): os.remove(os.path.join(out, name, f))
    pick, nxt = [], 0
    for t, d in frames:
        if t >= nxt: pick.append((t, d)); nxt = t + every
    if len(pick) > 60: pick = pick[::-(-len(pick) // 60)]
    ims = []
    for i, (t, d) in enumerate(pick):
        im = Image.open(io.BytesIO(d)).convert("RGB")
        if CROP:
            x, y, w, h = (float(v) for v in CROP.split(","))
            im = im.crop((int(x * im.width), int(y * im.height), int((x + w) * im.width), int((y + h) * im.height)))
        im.save(os.path.join(out, name, f"{i:03d}_{int(t):05d}.jpg"), quality=88)
        ims.append((t, im))
    if not ims: return
    ar = ims[0][1].width / ims[0][1].height
    cols = COLS or (3 if len(ims) <= 6 else 4 if len(ims) <= 16 else 5 if len(ims) <= 30 else 6)
    tw = max(260, 1900 // cols); th = int(tw / ar)
    rows = -(-len(ims) // cols)
    S = Image.new("RGB", (cols * tw, rows * (th + 16)), (18, 18, 22)); dr = ImageDraw.Draw(S)
    for i, (t, im) in enumerate(ims):
        x, y = i % cols * tw, i // cols * (th + 16)
        S.paste(im.resize((tw - 4, th), Image.LANCZOS), (x, y + 16)); dr.text((x + 4, y + 2), f"{t/1000:.2f}s", fill=(255, 230, 90))
    S.save(os.path.join(out, f"{name}_sheet.jpg"), quality=86)
    if VIDEO:
        import subprocess
        lst = os.path.join(out, name, "list.txt")
        alld = os.path.join(out, name, "all"); os.makedirs(alld, exist_ok=True)
        with open(lst, "w") as f:
            for i, (t, d) in enumerate(frames):
                p = os.path.join(alld, f"{i:04d}.jpg"); open(p, "wb").write(d)
                dur = ((frames[i + 1][0] if i + 1 < len(frames) else t + 33) - t) / 1000
                f.write(f"file 'all/{i:04d}.jpg'\nduration {max(.001, dur):.4f}\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fps=60,scale=trunc(iw/2)*2:-2", "-pix_fmt", "yuv420p", os.path.join(out, f"{name}.mp4")])


def enter(b):
    if not b.wait("!!document.querySelector('.features.up')", 60): raise RuntimeError("feature cards never came up")
    time.sleep(1.1); b.js("document.querySelector('.features').click()")
    if not b.wait("!document.querySelector('.features') && !document.body.classList.contains('features-up') && RGS.state.authenticated && !state.playing", 30): raise RuntimeError("the game never came up")
    time.sleep(1.8)


def main():
    out, scenes = A[0], A[1:]
    os.makedirs(out, exist_ok=True)
    b = cdp.Browser(W, H)
    import atexit, signal, subprocess, threading
    kill = lambda *a: subprocess.run(["taskkill", "/PID", str(b.proc.pid), "/T", "/F"], capture_output=True)
    atexit.register(kill)
    signal.signal(signal.SIGTERM, lambda *a: (kill(), os._exit(1)))
    threading.Thread(target=lambda: (time.sleep(150), kill(), os._exit(2)), daemon=True).start()   # nothing here needs this long
    res = {}
    try:
        if MOBILE:
            b.ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=2, mobile=True)
            b.ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE); b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        if THR > 1: b.ws.call("Emulation.setCPUThrottlingRate", rate=THR)
        b.preload(ERRS)
        up = False
        for sc in scenes:
            k, _, arg = sc.partition(":"); name = sc.replace(":", "_").replace("/", "_").replace("\\", "_").replace(".js", "")
            secs = float(SECS) if SECS else None
            if k == "load":
                b.open("about:blank", .2); fr = record(b, secs or 9, f"location.href='{cdp.game_url(extra=EXTRA)}'"); up = False
            elif k == "replay":
                mode, ev = arg.split(":")
                b.open(cdp.replay_url(mode=mode, event=int(ev), extra=EXTRA), 1); up = False
                if not b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60): raise RuntimeError("replay card never ready")
                time.sleep(.6); fr = record(b, secs or 16, "document.getElementById('replayPlay').click();let n=0;setInterval(()=>{const w=document.querySelector('.bonusintro.up,.totalwin.up,.totalwin');if(!w){n=0;return}if(++n>=11){n=0;w.click()}},250)")   # (a bonus's title and total screens are read for ~2.7 s, then pressed on)
            else:
                if not up: b.open(cdp.game_url(extra=EXTRA), 1); enter(b); up = True
                J = {"idle": "", "still": "", "menu": "openBonus();setTimeout(()=>{const g=document.querySelectorAll('#bonusWrap button');const t=[...g].find(x=>/get|buy|activate/i.test(x.textContent));t&&t.click()},1500);setTimeout(()=>closeBonus(),3400)",
                     "rules": "document.getElementById('menuBtn').click();for(let i=1;i<9;i++)setTimeout(()=>Panels.Book.go(i%Panels.Book.state.views),900+i*550);setTimeout(()=>document.getElementById('infoClose').click(),5600)",
                     "pops": "document.getElementById('autoBtn').click();setTimeout(()=>document.getElementById('audioBtn').click(),1200)",
                     "scene": f"Scene.to('{arg}');state.bonus={{zombie:'premium',midnight:'midnight',stash:'fillup'}}['{arg}']||null",
                     "intro": f"window.__bi=bonusIntro(10,{str(arg=='midnight').lower()},'{arg or 'premium'}')",
                     "win": f"totalWinScreen({arg or 20}*bet(),{{total:false}})", "react": f"charReact('{arg}')"}
                if k == "still": b.shot(os.path.join(out, f"{name}.png")); res[name] = {"still": True}; continue
                if k == "js": js = open(arg, encoding="utf-8").read(); name = "js_" + os.path.basename(arg).replace(".js", "")
                elif k == "spin":
                    n = int(arg or 1); js = f"(async()=>{{for(let i=0;i<{n};i++){{while(state.playing)await new Promise(r=>setTimeout(r,30));document.getElementById('spinBtn').click();await new Promise(r=>setTimeout(r,400))}}}})()"
                else: js = J[k]
                dflt = {"idle": float(arg or 8) if k == "idle" else 8, "spin": 5 * int(arg or 1) if k == "spin" else 5, "menu": 4.5, "rules": 6, "pops": 2.6, "scene": 6, "intro": 8, "win": 9, "react": 4}.get(k, 6)
                fr = record(b, secs or dflt, js or None)
                if k in ("scene", "intro", "win", "js"): up = False
            sheet(name, fr, out, EVERY if k not in ("idle", "rules") else max(EVERY, 350))
            b.shot(os.path.join(out, f"{name}_last.png"))
            dur = (fr[-1][0] / 1000) if fr else 0
            res[name] = {"frames": len(fr), "fps": round(len(fr) / dur, 1) if dur else 0, "errors": b.js("window.__errs||[]"), "console": b.console()[:5]}
    finally:
        b.close()
    print(json.dumps(res, indent=1))


main()
