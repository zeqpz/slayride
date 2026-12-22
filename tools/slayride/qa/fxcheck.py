"""The drawn effects in real rounds, every way they can be played: normal, Rapid, Skip pressed in the middle, reduced motion,
a phone - and whether a round leaves anything behind. For each: seconds, errors, effect canvases / lit tiles left over, and
(normal) whether two plays of the same book asked for the very same effects.
  fxcheck.py [--port 8916] [MODE:ID ...]      (default: the books that show every feature)"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d):
    if k not in A: return d
    i = A.index(k); A.pop(i); return A.pop(i)
os.environ["SLOT_MOCK"] = f"http://localhost:{opt('--port', '8916')}"
import cdp
HOWS = opt("--how", "normal,normal,rapid,skip,reduced,phone").split(",")
BOOKS = A or ["base:68", "base:1875", "base:28457", "fillup:13"]
SPY = """window.__errs=[];addEventListener('error',e=>window.__errs.push(String(e.message)));addEventListener('unhandledrejection',e=>window.__errs.push('rejection: '+String(e.reason&&e.reason.stack||e.reason)));
const ce=console.error;console.error=(...a)=>{window.__errs.push(a.map(String).join(' ').slice(0,200));ce(...a)};
addEventListener('load',()=>{window.__fx=[];for(const n of ['Bong','Fire','Cracker','WinAct']){const C=FX[n];FX[n]=class extends C{constructor(...a){super(...a);const s=JSON.stringify(this,(k,v)=>v instanceof HTMLElement||v instanceof ImageBitmap||v instanceof Path2D||k==='host'||k==='A'||k==='P'||k==='S'||k==='M'||k==='L'||k==='img'||k==='im'||k==='k'||k==='c'&&typeof v==='object'?undefined:v);let h=0;for(let i=0;i<s.length;i++)h=(h*31+s.charCodeAt(i))|0;window.__fx.push(n+':'+h)}};}});"""
def play(book, how):
    m, i = book.split(":"); mob = how == "phone"; b = cdp.Browser(390 if mob else 1200, 844 if mob else 675)
    try:
        if mob:
            b.ws.call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True); b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
            b.ws.call("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1")
        if how == "reduced": b.ws.call("Emulation.setEmulatedMedia", features=[dict(name="prefers-reduced-motion", value="reduce")])
        b.preload(SPY); b.open(cdp.replay_url(mode=m, event=int(i)), 1)
        if not b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 90): return "never ready"
        time.sleep(4); b.js("__fx.length=0;" + ("$('turbo').checked=true;" if how == "rapid" else "") + "document.getElementById('replayPlay').click()"); t0 = time.time(); time.sleep(.5)
        if how == "skip": time.sleep(1.5); b.js("state.skip=true;1")
        done = b.wait("(()=>{const e=document.querySelector('.totalwin.done, .bonusintro.up, .bonusintro.on');if(e)e.click();return !state.playing})()", 240, .4); s = time.time() - t0; time.sleep(2.6)
        r = b.js("({left:document.querySelectorAll('.fxcv').length,spot:$('board').classList.contains('spotlight'),lit:document.querySelectorAll('.cell.winhit').length,errs:__errs,fx:__fx})")
        r.update(s=round(s, 1), done=done); return r
    finally: b.close()
for k in BOOKS:
    seen = []
    for how in HOWS:
        r = play(k, how)
        if how == "normal" and isinstance(r, dict): seen.append(r["fx"])
        print(k, how, r if isinstance(r, str) else {q: v for q, v in r.items() if q != "fx"}, "" if isinstance(r, str) else f"{len(r['fx'])} effects", flush=True)
    if len(seen) == 2: print(k, "the same twice:", len(seen) == 2 and seen[0] == seen[1], [] if len(seen) < 2 or seen[0] == seen[1] else [p for p in zip(*seen) if p[0] != p[1]], flush=True)
