"""Does anything arrive late? A player in a hurry on a slow link: the features screen is left the moment it can be, and the screen asked
for at once. Every picture a screen shows is timed against the first frame that screen is really seen in.
Needs the mock RGS and slowlink.py.

  python tools/slayride/qa/late_perf.py OUT.json before=8922 after=8921 [--mbps 20] [--rtt 60] [--throttle 1] [--phone] [--runs 1]
                                        [--only snowed,naughty,stash,win,ledger,stall]
snowed / naughty / stash   the bonus bought at once: its title screen, then its board         win   a base win over 10x: the win screen
ledger / stall             the menu's book, the bonus menu
"""
import json, os, statistics, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i)
    return True if flag else A.pop(i)
MBPS, RTT = opt("--mbps", "20"), opt("--rtt", "60"); THR = float(opt("--throttle", "1")); PHONE = opt("--phone", flag=True); RUNS = int(opt("--runs", "1"))
ONLY = opt("--only", "snowed,naughty,stash,win,ledger,stall").split(","); SIZE = opt("--size", "390x844" if PHONE else "1600x900")
import cdp
OUT, BUILDS = A[0], [a.split("=") for a in A[1:]]
W, H = (int(v) for v in SIZE.split("x"))
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
FORCE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trace_perf.py"), encoding="utf-8").read().split('PRE = """', 1)[1].split('"""', 1)[0]
WATCH = """(()=>{const S=window.__late={};performance.setResourceTimingBufferSize(3000);const TOP={title:'.bonusintro.up',win:'.totalwin.up',ledger:'#infoWrap:not([hidden])',stall:'#bonusWrap:not([hidden])',board:'html.bonus-board'};
const urls=root=>{const o=new Set();for(const e of [root,...root.querySelectorAll('*')]){if(e.tagName==='IMG'&&(e.currentSrc||e.src))o.add(e.currentSrc||e.src);const r=e.getClientRects().length;if(!r)continue;for(const ps of [null,'::before','::after']){const c=getComputedStyle(e,ps);if(ps&&c.content==='none')continue;for(const m of (c.backgroundImage+c.maskImage+c.borderImageSource).matchAll(/url\\("([^"]+)"\\)/g))if(!m[1].startsWith('data:')&&!m[1].includes('#'))o.add(m[1])}}return [...o]};
const f=()=>{for(const k in TOP){const el=document.querySelector(TOP[k]);if(!el||+getComputedStyle(el).opacity<.05)continue;const s=S[k]||(S[k]={at:Math.round(performance.now()),pics:{}});if(performance.now()-s.at>6000)continue;for(const u of urls(el))if(!(u in s.pics))s.pics[u]=Math.round(performance.now())}setTimeout(()=>requestAnimationFrame(f),60)};requestAnimationFrame(f);
window.__lateReport=()=>{const R={};for(const k in S){const L=[];for(const u in S[k].pics){const e=performance.getEntriesByName(u).filter(e=>e.responseEnd>0);const end=Math.min(...e.map(e=>e.responseEnd));if(!e.length||end>S[k].pics[u]+1)L.push([u.replace(/^.*assets\\//,''),e.length?Math.round(end-S[k].at):null])}R[k]={at:S[k].at,n:Object.keys(S[k].pics).length,late:L.sort((a,b)=>(b[1]??1e9)-(a[1]??1e9))}}return R}})()"""
GO = {"snowed": "__go('premium:5',14)", "naughty": "__go('midnight:0',14)", "stash": "__go('fillup:0',14)", "win": "__go('base:70606',0)", "ledger": "document.getElementById('menuBtn').click()", "stall": "document.getElementById('bonusBtn').click()"}
KEY = {"snowed": "title", "naughty": "title", "stash": "title", "win": "win", "ledger": "ledger", "stall": "stall"}


def run(port, what):
    u = f"http://127.0.0.1:{port}"; urllib.request.urlopen(f"{u}/__link?mbps={MBPS}&rtt={RTT}", timeout=10).read()
    b = cdp.Browser(W, H); ws = b.ws
    try:
        ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=3 if PHONE else 1, mobile=PHONE, screenWidth=W if PHONE else 1920, screenHeight=H if PHONE else 1080)
        if PHONE: ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE); ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        if THR > 1: ws.call("Emulation.setCPUThrottlingRate", rate=THR)
        b.preload(FORCE); b.preload(WATCH); b.open(f"{u}/?sessionID={cdp.sid()}&rgs_url={u}", .01)
        if not b.wait("!!document.querySelector('.features.up')", 90, .05): raise RuntimeError("no features screen")
        b.js("document.querySelector('.features').click()")
        if not b.wait("!document.body.classList.contains('features-up')&&RGS.state.authenticated&&!state.playing&&!document.getElementById('spinBtn').disabled", 30, .02): raise RuntimeError("no game")
        t = b.js("window.__pressed=performance.now()"); b.js(GO[what] + ";1", await_=False)
        if not b.wait(f"!!__late.{KEY[what]}", 60, .1): raise RuntimeError("the screen never opened")
        time.sleep(5); r = b.js("__lateReport()")[KEY[what]]
        return {"opened": round(r["at"] - t), "n": r["n"], "late": r["late"], "errs": (b.js("window.__errs||[]") or []) + b.console()}
    finally: b.close()


res = {}
for w in ONLY:
    for i in range(RUNS):
        for n, port in BUILDS:
            try: r = run(int(port), w)
            except Exception as e: print(w, n, "failed:", repr(e)[:200], flush=True); continue
            res.setdefault(w, {}).setdefault(n, []).append(r)
            worst = max([x[1] or 0 for x in r["late"]] or [0])
            print(f"{w:8s}{n:8s} opened {r['opened']:5d} ms after the press, {r['n']:3d} pictures, {len(r['late']):2d} late, the last {worst} ms after it opened: {', '.join(x[0] for x in r['late'][:5])}  {r['errs'][:2] or ''}", flush=True)
json.dump(res, open(OUT, "w"))
