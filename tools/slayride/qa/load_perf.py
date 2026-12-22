"""Cold loads, one build beside another: when the first picture is drawn, how smooth the ident is, when the features screen is up,
what was fetched by then and what follows. Needs slowlink.py (one port per build) and the mock RGS behind it.

  python tools/slayride/qa/load_perf.py OUT.json before=8922 after=8921 [--runs 3] [--phone] [--size 1600x900] [--mbps 20] [--rtt 60]
                                         [--after 6] [--throttle 1] [--shots]

Every run is a fresh Chrome with an empty cache; builds take turns. Prints medians. OUT.json keeps every run with its requests.
first picture  the first frame Chrome really drew that is not black (screencast, not a paint timing: a black div counts as paint)
ident          the first letter on screen (more than 0.3 % of the picture bright); gap: the longest wait between two drawn frames
               from there to the features screen; under it the page's own longest wait between two frames
features       the features screen is up and can be pressed
"""
import base64, io, json, os, select, statistics, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i)
    return True if flag else A.pop(i)
RUNS = int(opt("--runs", "3")); PHONE = opt("--phone", flag=True); SIZE = opt("--size", "390x844" if "--phone" in sys.argv else "1600x900")
MBPS = opt("--mbps", "20"); RTT = opt("--rtt", "60"); AFTER = float(opt("--after", "6")); THR = float(opt("--throttle", "1")); SHOTS = opt("--shots", flag=True)
import cdp
from PIL import Image
OUT, BUILDS = A[0], [a.split("=") for a in A[1:]]
W, H = (int(v) for v in SIZE.split("x"))
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
PRE = """(()=>{const P=window.__p={lt:[],gaps:[],feat:0,up:0,errs:[]};
addEventListener('error',e=>P.errs.push(String(e.message)));addEventListener('unhandledrejection',e=>P.errs.push('rejection: '+String(e.reason&&e.reason.stack||e.reason)));
try{new PerformanceObserver(l=>{for(const e of l.getEntries())P.lt.push([Math.round(e.startTime),Math.round(e.duration)])}).observe({type:'longtask',buffered:true})}catch(e){}
let last=0;const f=t=>{if(last&&t-last>50)P.gaps.push([Math.round(last),Math.round(t-last)]);last=t;
 if(!P.feat&&document.querySelector('.features.up'))P.feat=performance.now();requestAnimationFrame(f)};requestAnimationFrame(f)})()"""


def get(port, path): return json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=20))


def kind(p):
    e = p.rsplit(".", 1)[-1]
    if p in ("/", "/index.html") or e in ("js", "css"): return "code"
    if e in ("ogg", "aac"): return "music" if "music" in p else "sound"
    for k in ("sym", "santa", "scene", "world", "panels", "menu"):
        if f"/assets/{k}/" in p: return k
    return "other"


def run(name, port, n):
    get(port, f"/__link?mbps={MBPS}&rtt={RTT}"); get(port, "/__reset")
    b = cdp.Browser(W, H); ws = b.ws
    try:
        ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=3 if PHONE else 1, mobile=PHONE, screenWidth=W if PHONE else 1920, screenHeight=H if PHONE else 1080)
        if PHONE:
            ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE); ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        if THR > 1: ws.call("Emulation.setCPUThrottlingRate", rate=THR)
        b.preload(PRE)
        ws.events.clear()
        ws.call("Page.startScreencast", format="jpeg", quality=60, maxWidth=480, maxHeight=480, everyNthFrame=1)
        u = f"http://127.0.0.1:{port}"
        ws.call("Page.navigate", url=f"{u}/?sessionID={cdp.sid()}&rgs_url={u}")
        frames, t0, feat, tm = [], time.time(), None, 0
        while time.time() - t0 < 60:
            if ws.buf or select.select([ws.s], [], [], .03)[0]:
                m = ws.recv()
                if "method" in m: ws.events.append(m)
            for m in [e for e in ws.events if e["method"] == "Page.screencastFrame"]:
                ws.events.remove(m); p = m["params"]
                frames.append((p["metadata"]["timestamp"] * 1000, p["data"]))
                ws.id += 1; ws.send({"id": ws.id, "method": "Page.screencastFrameAck", "params": {"sessionId": p["sessionId"]}})
            if time.time() - tm > .4:
                tm = time.time()
                try: feat = b.js("window.__p&&__p.feat") or None
                except RuntimeError: feat = None
                if feat: break
        ws.call("Page.stopScreencast")
        z = b.js("performance.timeOrigin")
        nav = b.js("(()=>{const n=performance.getEntriesByType('navigation')[0];return {dcl:Math.round(n.domContentLoadedEventEnd),fcp:Math.round((performance.getEntriesByName('first-contentful-paint')[0]||{}).startTime||0)}})()")
        t_first = t_ident = None; shown = []
        for t, d in frames:
            t -= z
            if t < 0: continue
            im = Image.open(io.BytesIO(base64.b64decode(d))).convert("L"); h = im.histogram(); lit = sum(h[90:]) / (im.width * im.height)
            if t_first is None and sum(h[40:]) / (im.width * im.height) > .0005: t_first = t
            if t_ident is None and lit > .003: t_ident = t
            shown.append(t)
            if SHOTS and n == 0:
                os.makedirs(OUT + "_" + name, exist_ok=True); open(os.path.join(OUT + "_" + name, f"{int(t):05d}.jpg"), "wb").write(base64.b64decode(d))
        idf = [t for t in shown if t_ident and t_ident <= t <= t_ident + 3300]
        time.sleep(AFTER)
        log = get(port, "/__log"); P = b.js("window.__p")
        done = lambda e, at: (e["t1"] or 9e15) - z <= at
        by = lambda at: sum(e["bytes"] for e in log if done(e, at))
        kinds = {}
        for e in log:
            if done(e, feat or 9e9): kinds[kind(e["path"])] = kinds.get(kind(e["path"]), 0) + e["bytes"]
        seen, dup = set(), 0
        for e in log:
            if e["path"] in seen: dup += e["bytes"]
            seen.add(e["path"])
        return {"first": t_first, "ident": t_ident, "dcl": nav["dcl"], "features": feat, "frames3s": len(idf), "gap": max([b2 - a for a, b2 in zip(idf, idf[1:])] or [0]),
                "raf_gap": max([g for t, g in P["gaps"] if t_ident and t_ident < t < t_ident + 3300] or [0]), "lt_sum": sum(d for t, d in P["lt"] if t < (feat or 9e9)), "lt": [x for x in P["lt"] if x[0] < (feat or 9e9)],
                "mb_features": by(feat or 9e9) / 1e6, "req_features": sum(done(e, feat or 9e9) for e in log), "mb_all": sum(e["bytes"] for e in log) / 1e6, "req_all": len(log), "dup_mb": dup / 1e6,
                "kinds_mb": {k: round(v / 1e6, 2) for k, v in sorted(kinds.items(), key=lambda x: -x[1])}, "errs": P["errs"] + b.console(),
                "log": [{"p": e["path"], "b": e["bytes"], "t0": round(e["t0"] - z), "t1": round((e["t1"] or 0) - z)} for e in log]}
    finally:
        b.close()


res = {n: [] for n, _ in BUILDS}
for i in range(RUNS):
    for n, port in (BUILDS if i % 2 == 0 else BUILDS[::-1]):
        try: res[n].append(run(n, int(port), i))
        except Exception as e: print(n, "run", i, "failed:", repr(e)[:200], file=sys.stderr); continue
        r = res[n][-1]; print(f"{n:8s} run {i}: first {r['first'] or -1:.0f} ident {r['ident'] or -1:.0f} dcl {r['dcl']} features {r['features'] or -1:.0f} ms, {r['mb_features']:.1f} MB / {r['req_features']} files, then {r['mb_all']:.1f} MB", file=sys.stderr, flush=True)
json.dump(res, open(OUT, "w"))
KEYS = ("first", "ident", "dcl", "features", "frames3s", "gap", "raf_gap", "lt_sum", "mb_features", "req_features", "mb_all", "req_all", "dup_mb")
print(f"{SIZE}{' phone' if PHONE else ''}, {MBPS} Mbps, {RTT} ms, CPU {THR:g}x, medians of {RUNS}")
print("%-10s" % "" + "".join("%13s" % k for k in KEYS))
for n, rs in res.items():
    if rs: print("%-10s" % n + "".join("%13s" % ("-" if any(r[k] is None for r in rs) else f"{statistics.median(r[k] for r in rs):.{1 if k in ('mb_features', 'mb_all', 'dup_mb') else 0}f}") for k in KEYS))
    if rs: print("           long tasks:", rs[-1]["lt"], "\n           by kind:", rs[-1]["kinds_mb"], "\n           console:", rs[-1]["errs"][:4])
