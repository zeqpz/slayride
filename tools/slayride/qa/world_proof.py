"""Proof that a bonus changes worlds cleanly: a real book played from Start Replay to its end, the way a player sees it.

  python tools/slayride/qa/world_proof.py OUT MODE:EVENT [...] [--port 8901] [--size 1200x675] [--mobile] [--max 170]

For each book OUT/<mode>_changes.jpg shows every change of world as presented frames (about 14 a second, from a second before
the word is given to two after), OUT/<mode>_round.jpg the whole round in steps, and the text says, for every state the page was
in for more than one frame: the world (data-world), the plate, the living scenery, the board's frame and Santa's outfit, in
seconds since the start. Anything that is not of one world is marked; the frame may trail its scene by design (it turns on the
board, in sight), nothing else may. Then console lines and what is still held at the end. One Chrome at a time; it keeps no
more than the frames it prints."""
import base64, io, json, os, select, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i); return True if flag else A.pop(i)
PORT = opt("--port", "8901"); W, H = (int(v) for v in opt("--size", "1200x675").split("x")); MOB = opt("--mobile", flag=True); MAX = float(opt("--max", "170"))
os.environ["SLOT_MOCK"] = f"http://localhost:{PORT}"
import cdp
from PIL import Image, ImageDraw
OUT = A[0]; os.makedirs(OUT, exist_ok=True)
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
WATCH = r"""window.__errs=[];addEventListener('error',e=>__errs.push(String(e.message)));addEventListener('unhandledrejection',e=>__errs.push('rej '+String(e.reason&&e.reason.stack||e.reason)));
window.__log=[];for(const k of ['will','cover','did'])document.addEventListener('world:'+k,e=>{console.log('WORLD '+k+' '+e.detail.from+'>'+e.detail.to);__log.push([performance.now(),'* '+k+' '+e.detail.to])});
(function f(){requestAnimationFrame(f);if(!window.Scenery||!window.World)return;const a=document.getElementById('bgalt'),on=a&&a.classList.contains('on'),pl=on?(a.style.getPropertyValue('--alt').match(/scene\/(\w+)\//)||[])[1]:'base',
 fr=document.getElementById('board'),fw=fr&&fr.dataset.frame||'base',sk=window.Yeti&&Yeti.state&&Yeti.state()?Yeti.state().skin:'-',s=[document.documentElement.dataset.world,pl,Scenery.drawn,fw,sk].join(' ');
 if(s!==window.__last){window.__last=s;__log.push([performance.now(),s])}})();"""
for job in A[1:]:
    mode, ev = job.split(":"); b = cdp.Browser(W, H); ws = b.ws; keep, ring, rnd_, hot, words = [], [], [], 0, []
    try:
        if MOB:
            ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=2, mobile=True); ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE); ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        b.preload(WATCH); b.open(cdp.replay_url(mode=mode, event=int(ev)), 1)
        if not b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60): raise RuntimeError("no replay card")
        time.sleep(.8); b.js("window.__t0=performance.now();let n=0;setInterval(()=>{const w=document.querySelector('.bonusintro.up,.totalwin.up,.totalwin');if(!w){n=0;return}if(++n>=11){n=0;w.click()}},250);document.getElementById('replayPlay').click();1")
        ws.events.clear(); t0 = time.time(); z = None; ended = 0; nxt = lastk = 0
        ws.call("Page.startScreencast", format="jpeg", quality=62, everyNthFrame=1, maxWidth=640, maxHeight=640)
        while time.time() - t0 < MAX:
            m = ws.events.pop(0) if ws.events else (ws.recv() if ws.buf or select.select([ws.s], [], [], .05)[0] else None)
            if not m: continue
            if m.get("method") == "Page.screencastFrame":
                p = m["params"]; ws.id += 1; ws.send({"id": ws.id, "method": "Page.screencastFrameAck", "params": {"sessionId": p["sessionId"]}}); t = p["metadata"]["timestamp"]; z = z or t; t -= z
                if t >= nxt: rnd_.append((t, p["data"])); nxt = t + max(2.5, MAX / 60)
                if t < hot:
                    if t - lastk >= .07: keep.append((t, p["data"])); lastk = t
                else:
                    ring.append((t, p["data"])); ring = [r for r in ring if t - r[0] < 1.1]
            elif m.get("method") == "Runtime.consoleAPICalled":
                s = " ".join(str(a.get("value", "")) for a in m["params"]["args"])
                if s.startswith("WORLD "):
                    now = (ring[-1][0] if ring else nxt); words.append(s)
                    if "cover" in s:
                        last = -1
                        for r in ring:
                            if r[0] - last >= .07: keep.append(r); last = r[0]
                        ring = []; hot = now + 2.4
                        if s.endswith(">base"): ended = time.time() + 9
            if ended and time.time() > ended: break
        ws.call("Page.stopScreencast"); time.sleep(1.5)
        L = json.loads(b.js("JSON.stringify(__log.map(q=>[+((q[0]-__t0)/1000).toFixed(2),q[1]]))")); print(f"== {mode} {ev} {W}x{H}{' phone' if MOB else ''}")
        for i, (t, s) in enumerate(L):
            if s[0] == "*": print(f"  {t:7.2f}  {s}"); continue
            n = next((q[0] for q in L[i + 1:] if q[1][0] != "*"), None); d = (n - t) if n else 99; v = s.split(); same = v[0] == v[1] and (v[2] in (v[0], "phone"))
            sk = v[4] in ("-", v[0]) or (v[0] == "nog" and v[4] in ("base", "nog")); print(f"  {t:7.2f}  world {v[0]:8} plate {v[1]:8} scenery {v[2]:8} frame {v[3]:8} outfit {v[4]:8} for {d:6.2f} s" + ("" if same else "   <-- PLATE OR SCENERY") + ("" if sk else "   (outfit trails)"))
        print("  errors", b.js("__errs"), "console", b.console()[:5], "held", b.js("[...Scenery._.worlds.keys()]"))
    finally: b.close()
    for name, fr, cols in (("changes", keep, 6), ("round", rnd_, 6)):
        if not fr: continue
        fr = fr[:90]; ims = [(t, Image.open(io.BytesIO(base64.b64decode(d))).convert("RGB")) for t, d in fr]; cw = 316 if W > H else 190; cols = cols if W > H else 10; h = int(cw * ims[0][1].height / ims[0][1].width)
        S = Image.new("RGB", (cols * (cw + 4), -(-len(ims) // cols) * (h + 4)), (18, 18, 22)); d = ImageDraw.Draw(S)
        for i, (t, im) in enumerate(ims): S.paste(im.resize((cw, h), Image.LANCZOS), (i % cols * (cw + 4), i // cols * (h + 4))); d.text((i % cols * (cw + 4) + 4, i // cols * (h + 4) + 3), f"{t:.2f}", fill=(255, 235, 80))
        S.save(os.path.join(OUT, f"{mode}{'_phone' if MOB else ''}_{name}.jpg"), quality=84)
