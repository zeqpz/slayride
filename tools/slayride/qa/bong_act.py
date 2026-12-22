"""What Santa does while the Christmas Bong plays (owner, 2026-12-22: he must not blow on it): his act every 100 ms of a replayed round, and a
sheet of the moment.   <python> tools/slayride/qa/bong_act.py MODE:ID OUT.jpg [--port 8917]"""
import base64, io, os, sys, time

A = sys.argv[1:]; os.environ["SLOT_MOCK"] = f"http://localhost:{A[A.index('--port') + 1] if '--port' in A else '8917'}"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp  # noqa: E402
from PIL import Image  # noqa: E402

mode, ev = A[0].split(":"); b = cdp.Browser(1200, 675)
try:
    b.open(cdp.replay_url(mode=mode, event=int(ev)), 1)
    b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60)
    time.sleep(4)      # (the features are fetched 3 s after launch)
    b.js("""(()=>{window.__s=[];const C=FX.Bong;let t0=0;FX.Bong=class extends C{constructor(...a){super(...a);t0=performance.now();window.__bong=1}};Object.assign(FX.Bong,C);
      setInterval(()=>{const s=Yeti.state();__s.push([t0?Math.round(performance.now()-t0):-1,s.clip,s.head,s.slots.hand])},100);document.getElementById('replayPlay').click()})()""")
    ok = b.wait("window.__bong", 60, .05); shots = []
    for i in range(12):
        shots.append(Image.open(io.BytesIO(base64.b64decode(b.ws.call("Page.captureScreenshot", format="jpeg", quality=80)["data"]))).convert("RGB")); time.sleep(.12)
    b.wait("(()=>{const e=document.querySelector('.totalwin.done, .bonusintro.up, .bonusintro.on');if(e)e.click();return !state.playing})()", 40, .3)
    last = None
    for r in b.js("window.__s"):
        if r[1:] != last: print(r); last = r[1:]
    print("a bong came:", bool(ok), "blew:", any(r[0] >= 0 and r[2] == "blow" for r in b.js("window.__s")), "errors", b.js("window.__errs||[]"), b.console()[:4])
    w, h = shots[0].size; S = Image.new("RGB", (w // 2 * 4, h // 2 * 3))
    for i, s in enumerate(shots): S.paste(s.resize((w // 2, h // 2)), (i % 4 * (w // 2), i // 4 * (h // 2)))
    S.save(A[1], quality=88); print(S.size)
finally: b.close()
