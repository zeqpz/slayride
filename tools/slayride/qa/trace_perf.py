"""What a moment of the game costs and what holds its frames up: Chrome traces of the same moment, one build beside another.
Needs the mock RGS and slowlink.py (which serves the builds).

  python tools/slayride/qa/trace_perf.py OUT.json SCENE before=8922 after=8921 [--runs 5] [--throttle 4] [--phone] [--size 1600x900]
                                          [--why | --shaders] [--secs N] [--warm SCENE] [--extra "&x=1"] [--calm (reduced motion)]
SCENE
  idle                 the base game at rest, 5 s                       js:FILE        a snippet, --secs long (default 6)
  spin:MODE:ID         a live round from the press of Spin to the bar coming back, its book taken from the replay route
  spin:MODE:ID:N       only the first N seconds of it                   spins          five base books back to back (SPINS)
  load                 the page from its first byte to the features screen
  replay:MODE:ID[:N]   a replay link: START pressed the moment it is offered, the first N seconds (default 8) from the press
  first:MODE:ID[:N]    a live round whose Spin is pressed as soon as the features screen can be left (a player in a hurry)
--warm SCENE plays another moment first, untraced (a second use beside a first one).  --why adds a CPU profile (dearer, so not
for timing) and names, for every frame gap over 90 ms and every task over 50 ms, what each thread was doing.
--shaders lists each burst of programs the graphics card had to build because something was painted in a way it had not been painted
before (a new visitor's first time: every run is a fresh profile), and which paints they were: what warm.js has to know.

frames  = pictures the browser really put on screen (Display::DrawAndSwap), p50/p95/worst of the gaps between them;
raf     = the same for the page's own animation frames (rafs a second; rlate = % of the time spent in gaps over 24 ms); busy = main thread, ms a second; long = tasks over 50 ms.
"""
import base64, collections, json, os, statistics, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i)
    return True if flag else A.pop(i)
RUNS = int(opt("--runs", "3")); THR = float(opt("--throttle", "1")); PHONE = opt("--phone", flag=True); WHY = opt("--why", flag=True); SHADERS = opt("--shaders", flag=True); SECS = opt("--secs"); WARM = opt("--warm"); EXTRA = opt("--extra", "")
SIZE = opt("--size", "390x844" if PHONE else "1600x900"); SETTLE = float(opt("--settle", "5")); KEEP = opt("--keep"); CALM = opt("--calm", flag=True)
import cdp
OUT, SCENE, BUILDS = A[0], A[1], [a.split("=") for a in A[2:]]
W, H = (int(v) for v in SIZE.split("x"))
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
SPINS = "base:67,base:2209,base:103,base:28457,base:29"
CATS = ["devtools.timeline", "disabled-by-default-devtools.timeline", "blink.user_timing", "viz", "v8", "gpu", "__metadata", "cc"] + (["disabled-by-default-v8.cpu_profiler", "skia", "skia.gpu", "skia.shaders", "disabled-by-default-skia", "disabled-by-default-skia.gpu", "disabled-by-default-skia.shaders", "gpu.dawn", "disabled-by-default-gpu.dawn", "disabled-by-default-gpu.graphite.dawn", "gpu.graphite.dawn"] if WHY else ["disabled-by-default-skia.shaders", "gpu.dawn", "disabled-by-default-gpu.dawn"] if SHADERS else [])
if SHADERS: CATS = [c for c in CATS if c not in ("disabled-by-default-devtools.timeline", "v8", "gpu", "cc")]
PRE = """(()=>{window.__errs=[];addEventListener('error',e=>__errs.push(String(e.message)));addEventListener('unhandledrejection',e=>__errs.push('rejection: '+String(e.reason&&e.reason.stack||e.reason)));
window.__force=[];const F=window.fetch;let open=null,bal=1e12;window.fetch=async(u,o)=>{const s=String(u);
 if(s.includes('/wallet/play')&&__force.length){const [m,id]=__force.shift(),b=JSON.parse(o.body);const d=await(await F('/bet/replay/g/1/'+m+'/'+id)).json();const cost=m===b.mode?d.costMultiplier:1;
  bal-=Math.round(b.amount*cost);const pay=Math.round(d.payoutMultiplier*b.amount);open=pay>0?{pay}:null;
  return new Response(JSON.stringify({round:{betID:1,amount:b.amount,payout:pay,payoutMultiplier:d.payoutMultiplier,active:pay>0,mode:b.mode,state:d.state},balance:{amount:bal,currency:'USD'}}),{status:200,headers:{'Content-Type':'application/json'}})}
 if(s.includes('/wallet/end-round')&&open){bal+=open.pay;open=null;return new Response(JSON.stringify({amount:bal,currency:'USD'}),{status:200,headers:{'Content-Type':'application/json'}})}
 return F(u,o)};
window.__go=async(list,secs)=>{const t0=performance.now();for(const x of list.split(',')){const [m,id]=x.split(':');while(state.playing)await new Promise(r=>setTimeout(r,20));__force.push([m,id]);
  if(m!=='base'){state.mode=m}document.getElementById('spinBtn').click();
  await new Promise(r=>setTimeout(r,150));while(state.playing&&(!secs||performance.now()-t0<secs*1000)){const w=document.querySelector('.bonusintro.up,.totalwin.up');if(w){if(++w.__n>9||(w.__n===undefined&&!(w.__n=1))){w.__n=1;w.click()}}await new Promise(r=>setTimeout(r,300))}}};
window.__raf=[];(function f(t){if(window.__rec)__raf.push(t);requestAnimationFrame(f)})(0)})()"""


def enter(b):
    if not b.wait("!!document.querySelector('.features.up')", 60, .1): raise RuntimeError("feature cards never came up")
    time.sleep(.8); b.js("document.querySelector('.features').click()")
    if not b.wait("!document.querySelector('.features') && !document.body.classList.contains('features-up') && RGS.state.authenticated && !state.playing", 30): raise RuntimeError("the game never came up")


def moment(sc):
    k, _, arg = sc.partition(":")
    if k == "idle": return "new Promise(r=>setTimeout(r,%d))" % (float(SECS or 5) * 1000)
    if k == "spins": return f"__go('{SPINS}')"
    if k == "spin":
        m, i, *n = arg.split(":"); return f"__go('{m}:{i}',{n[0] if n else 0})"
    if k == "js": return "(async()=>{const __w=" + str(float(SECS or 6) * 1000) + ";const __t=performance.now();" + open(arg, encoding="utf-8").read() + ";await new Promise(r=>setTimeout(r,Math.max(0,__w-(performance.now()-__t))))})()"
    raise SystemExit("unknown scene " + sc)


def run(port):
    u = f"http://127.0.0.1:{port}"; cdp.MOCK = u
    urllib.request.urlopen(f"{u}/__link?mbps=0&rtt=0", timeout=10).read()
    b = cdp.Browser(W, H); ws = b.ws
    try:
        ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=3 if PHONE else 1, mobile=PHONE, screenWidth=W if PHONE else 1920, screenHeight=H if PHONE else 1080)
        if PHONE: ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE); ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        b.preload(PRE)
        if CALM: ws.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        start = lambda: ws.call("Tracing.start", transferMode="ReturnAsStream", traceConfig={"recordMode": "recordAsMuchAsPossible", "includedCategories": CATS, "excludedCategories": ["*"]})
        url = f"{u}/?sessionID={cdp.sid()}&rgs_url={u}{EXTRA}"
        rush = SCENE.split(":")[0] in ("replay", "first"); offered = None
        if rush:
            _, m, i, *n = SCENE.split(":"); n = float(n[0]) if n else 8
            if SCENE.startswith("replay"): b.open(cdp.replay_url(mode=m, event=int(i), rgs=u, extra=EXTRA), .01); up = "(()=>{const p=document.getElementById('replayPlay');return !!p&&!p.hidden&&p.dataset.phase==='ready'})()"; go = "document.getElementById('replayPlay').click()"
            else: b.open(url, .01); up = "!!document.querySelector('.features.up')"; go = f"(document.querySelector('.features').click(),window.__hurry=(async()=>{{while(!(!document.body.classList.contains('features-up')&&RGS.state.authenticated&&!state.playing))await new Promise(r=>setTimeout(r,30));__go('{m}:{i}',{n})}})())"
            if not b.wait(up, 60, .05): raise RuntimeError("never offered")
            offered = b.js("Math.round(performance.now())")
            if THR > 1: ws.call("Emulation.setCPUThrottlingRate", rate=THR)
            start(); b.js("performance.mark('AAA');window.__rec=1;const __z=performance.now();window.__began=0;(function f(){if(document.getElementById('replayPlay').dataset.phase==='playing'||(window.state&&state.playing)||(typeof state!=='undefined'&&state.playing)){__began=Math.round(performance.now()-__z)}else setTimeout(f,5)})();" + go + ";new Promise(r=>setTimeout(()=>{performance.mark('ZZZ');window.__rec=0;r(1)}," + str(n * 1000) + "))")
        elif SCENE == "load":
            if THR > 1: ws.call("Emulation.setCPUThrottlingRate", rate=THR)
            start(); b.js("performance.mark('AAA');1"); b.ws.events.clear(); ws.call("Page.navigate", url=url)
            b.wait("!!document.querySelector('.features.up')", 60, .1); b.js("performance.mark('ZZZ');1")
        else:
            b.open(url, .5); enter(b); time.sleep(SETTLE)
            if WARM: b.js(moment(WARM) + ".then(()=>1)"); b.wait("!state.playing", 120); time.sleep(3)
            if THR > 1: ws.call("Emulation.setCPUThrottlingRate", rate=THR); time.sleep(.5)
            start(); b.js("performance.mark('AAA');window.__rec=1;" + moment(SCENE) + ".then(()=>{performance.mark('ZZZ');window.__rec=0;return 1})")
        ws.call("Tracing.end")
        while True:
            hit = next((m for m in ws.events if m["method"] == "Tracing.tracingComplete"), None)
            if hit: break
            m = ws.recv()
            if "method" in m: ws.events.append(m)
        raw, h = [], hit["params"]["stream"]
        while True:
            r = ws.call("IO.read", handle=h, size=1 << 22); raw.append(base64.b64decode(r["data"]) if r.get("base64Encoded") else r["data"].encode())
            if r.get("eof"): break
        errs = (b.js("window.__errs||[]") or []) + b.console(); raf = b.js("window.__raf||[]"); began = b.js("window.__began||0") if rush else 0
        if THR > 1: ws.call("Emulation.setCPUThrottlingRate", rate=1)
    finally:
        b.close()
    ev = json.loads(b"".join(raw)); ev = ev["traceEvents"] if isinstance(ev, dict) else ev
    if KEEP: json.dump(ev, open(KEEP, "w"))
    return dict(analyse(ev, raf, errs), offered=offered, began=began)


def pct(v, p): v = sorted(v); return v[min(len(v) - 1, int(len(v) * p))] if v else 0


def label(e):
    d = (e.get("args") or {}).get("data") or {}
    if e["name"] in ("FunctionCall", "EvaluateScript", "v8.compile", "FireAnimationFrame", "TimerFire"):
        u = (d.get("url") or "").split("?")[0].rsplit("/", 1)[-1] or "page"
        return f"{e['name']} {d.get('functionName', '')}@{u}:{d.get('lineNumber', '')}"
    return e["name"]


def analyse(ev, raf, errs):
    names = {(e["pid"], e["tid"]): e["args"]["name"] for e in ev if e.get("ph") == "M" and e["name"] == "thread_name"}
    a = [e for e in ev if e["name"] == "AAA"]; z = [e for e in ev if e["name"] == "ZZZ"]
    t0, t1 = a[-1]["ts"], z[-1]["ts"]
    page = z[-1]["pid"]; dur = (t1 - t0) / 1e6
    xs = [e for e in ev if e.get("ph") == "X" and e["ts"] < t1 and e["ts"] + e.get("dur", 0) > t0]
    main = [k for k, n in names.items() if k[0] == page and n == "CrRendererMain"][0]
    by = collections.defaultdict(list)
    for e in xs: by[(e["pid"], e["tid"])].append(e)
    tasks = [e for e in by[main] if e["name"] == "RunTask"]
    # self time by event on the main thread
    self_t, stack = collections.Counter(), []
    for e in sorted(by[main], key=lambda e: (e["ts"], -e.get("dur", 0))):
        while stack and stack[-1]["ts"] + stack[-1].get("dur", 0) <= e["ts"]: stack.pop()
        if stack: self_t[stack[-1]["name"]] -= e.get("dur", 0)
        self_t[e["name"]] += e.get("dur", 0); stack.append(e)
    swaps = sorted(e["ts"] for e in xs if e["name"] == "Display::DrawAndSwap")
    fg = [(y - x) / 1000 for x, y in zip(swaps, swaps[1:])]; rg = [y - x for x, y in zip(raf, raf[1:])]
    long = sorted((e for e in tasks if e["dur"] > 50000), key=lambda e: e["ts"])
    ms = lambda n: round(sum(e.get("dur", 0) for e in xs if e["name"] in n) / 1000 / dur, 1)
    R = {"secs": round(dur, 2), "frames": len(swaps), "fps": round(len(swaps) / dur, 1), "f50": pct(fg, .5), "f95": pct(fg, .95), "fmax": max(fg or [0]), "rafs": round(len(raf) / dur, 1), "r50": pct(rg, .5), "r95": pct(rg, .95), "rmax": max(rg or [0]), "rlate": round(100 * sum(g for g in rg if g > 24) / max(1, sum(rg))),
         "over33": sum(g > 33.4 for g in fg), "busy": round(sum(e["dur"] for e in tasks) / 1000 / dur, 1), "script": round(sum(v for k, v in self_t.items() if k in ("FunctionCall", "EvaluateScript", "FireAnimationFrame", "TimerFire", "EventDispatch", "RunMicrotasks", "v8.compile", "V8.CompileCode")) / 1000 / dur, 1),
         "style": ms({"UpdateLayoutTree"}), "layout": ms({"Layout"}), "paint": ms({"Paint", "PrePaint", "Layerize", "Commit"}), "gc": ms({"MinorGC", "MajorGC"}), "raster": ms({"RasterTask"}), "decode": ms({"Decode Image", "ImageDecodeTask"}),
         "gpu": round(sum(e.get("dur", 0) for k, v in by.items() if names.get(k) == "CrGpuMain" for e in v if e["name"] == "GPUTask") / 1000 / dur, 1), "long": len(long), "longest": round(max([e["dur"] for e in long] or [0]) / 1000),
         "errs": errs[:6], "worst": [[round((x - t0) / 1000), round((y - x) / 1000)] for x, y in sorted(sorted(zip(swaps, swaps[1:]), key=lambda q: q[0] - q[1])[:6])], "swaps": [round((s - t0) / 1000) for s in swaps]}
    if SHADERS:
        fx = sorted((e for e in ev if e.get("ph") == "X" and e["name"] == "CompileShaderFXC"), key=lambda e: e["ts"]); seen = []
        for e in sorted((e for e in ev if e["name"] == "createGraphicsPipeline"), key=lambda e: e["ts"]): seen.append(((e.get("args") or {}).get("desc", "?"), e["ts"]))
        burst = []
        for e in fx:
            if burst and e["ts"] - burst[-1][1] < 60000: burst[-1][1] = max(burst[-1][1], e["ts"] + e["dur"]); burst[-1][2] += e["dur"]; burst[-1][3] += 1
            else: burst.append([e["ts"], e["ts"] + e["dur"], e["dur"], 1])
        R["shaders"] = [{"at": round((x - t0) / 1000), "over": round((y - x) / 1000), "ms": round(d / 1000), "n": n, "new": [l.replace("RP((BGRA8+D16 x1).rgba) + ", "").replace("LocalMatrix", "LM").replace("RenderStep", "") for l, t in seen if x - 12000 <= t <= y]} for x, y, d, n in burst]
    if not WHY: return R
    prof = collections.defaultdict(list); nodes = {}
    for e in ev:
        if e["name"] == "ProfileChunk" and e["pid"] == page:
            d = e["args"]["data"]; cp = d.get("cpuProfile", {})
            for n in cp.get("nodes", []): nodes[(e["id"], n["id"])] = n
        if e["name"] == "Profile" and e["pid"] == page: prof[e["id"]] = [e["args"]["data"]["startTime"], []]
    for e in ev:
        if e["name"] == "ProfileChunk" and e["pid"] == page and e["id"] in prof:
            d = e["args"]["data"]
            for s, dt in zip(d.get("cpuProfile", {}).get("samples", []), d.get("timeDeltas", [])):
                prof[e["id"]][0] += dt; prof[e["id"]][1].append((prof[e["id"]][0], s, dt))
    def fn(i, s):
        n = nodes.get((i, s)); c = n and n["callFrame"]
        return "?" if not c else f"{c['functionName'] or '(anon)'}@{(c.get('url') or '').split('?')[0].rsplit('/', 1)[-1] or 'page'}:{c.get('lineNumber', -1) + 1}"
    def chain(i, s, k=3):
        out = []
        while s is not None and len(out) < k:
            f = fn(i, s); n = nodes.get((i, s)); s = n and n.get("parent")
            if f != "?" and not f.startswith("(root)"): out.append(f)
        return " < ".join(out)
    def js(x, y, top=8):
        c = collections.Counter()
        for i, (_, ss) in prof.items():
            for t, s, dt in ss:
                if x <= t < y:
                    f = chain(i, s)
                    if not f.startswith(("(idle)", "(program)")): c[f] += dt
        return [f"{v/1000:.0f} {k}" for k, v in c.most_common(top) if v > 1500]
    def inside(k, x, y, top=8):
        c = collections.Counter(); st = []
        for e in sorted((e for e in by[k] if e["ts"] < y and e["ts"] + e.get("dur", 0) > x), key=lambda e: (e["ts"], -e.get("dur", 0))):
            d = min(y, e["ts"] + e.get("dur", 0)) - max(x, e["ts"])
            while st and st[-1][0]["ts"] + st[-1][0].get("dur", 0) <= e["ts"]: st.pop()
            if st: c[st[-1][1]] -= d
            l = label(e); c[l] += d; st.append((e, l))
        return [f"{v/1000:.0f} {k}" for k, v in c.most_common(top) if v > 3000]
    R["tasks"] = [{"at": round((e["ts"] - t0) / 1000), "ms": round(e["dur"] / 1000), "main": inside(main, e["ts"], e["ts"] + e["dur"]), "js": js(e["ts"], e["ts"] + e["dur"])} for e in sorted(long, key=lambda e: -e["dur"])[:14]]
    gaps = sorted(((y - x, x, y) for x, y in zip(swaps, swaps[1:]) if y - x > 90000), reverse=True)[:8]
    R["gaps"] = [{"at": round((x - t0) / 1000), "ms": round(g / 1000), "threads": {names.get(k, "?") + str(k[1] % 1000): w for k in by if (w := inside(k, x, y, 5)) and names.get(k) not in (None,)}} for g, x, y in gaps]
    R["js"] = js(t0, t1, 30); R["self"] = [f"{v/1000:.0f} {k}" for k, v in self_t.most_common(16)]
    fc = collections.Counter(); fn_n = collections.Counter()
    for e in by[main]:
        if e["name"] in ("FireAnimationFrame", "TimerFire", "FunctionCall"): fc[label(e)] += e["dur"]; fn_n[label(e)] += 1
    R["calls"] = [f"{v/1000:.0f} ms {fn_n[k]}x {k}" for k, v in fc.most_common(18)]
    return R


res = {n: [] for n, _ in BUILDS}
KEYS = ("secs", "frames", "fps", "f50", "f95", "fmax", "over33", "rafs", "r50", "r95", "rmax", "rlate", "busy", "script", "style", "layout", "paint", "gc", "raster", "decode", "gpu", "long", "longest")
for i in range(RUNS):
    for n, port in (BUILDS if i % 2 == 0 else BUILDS[::-1]):
        try: res[n].append(run(int(port)))
        except Exception as e: print(n, "run", i, "failed:", repr(e)[:300], file=sys.stderr, flush=True)
json.dump(res, open(OUT, "w"))
print(f"{SCENE} {SIZE}{' phone' if PHONE else ''} CPU {THR:g}x{' after ' + WARM if WARM else ''}, medians of {RUNS}")
print("%-8s" % "" + "".join("%8s" % k for k in KEYS))
for n, rs in res.items():
    if rs: print("%-8s" % n + "".join("%8s" % f"{statistics.median(r[k] for r in rs):.{0 if k in ('frames', 'long', 'longest', 'over33', 'busy', 'raster', 'gpu') else 1}f}" for k in KEYS), " ", [e for r in rs for e in r["errs"]][:3])
    for r in rs: print("        worst gaps [at, ms]:", [g for g in r["worst"] if g[1] > 33], *([f"offered at {r['offered']} ms, playing {r['began']} ms after the press"] if r.get("offered") else []))
if SHADERS:
    for n, rs in res.items():
        print(f"== {n}: {sum(b['ms'] for b in rs[-1]['shaders'])} ms of building programs")
        for b in rs[-1]["shaders"]:   # (every kind of paint is in OUT.json; here: what the round itself had to build)
            print(f"  at {b['at']} ms, over {b['over']} ms: {b['n']} programs, {b['ms']} ms", *(b["new"] if b["at"] > (rs[-1].get("began") or 0) or "--all" in sys.argv else []), sep="\n        ")
if WHY:
    for n, rs in res.items():
        r = rs[-1]; print(f"\n== {n}: self ms on the main thread:", "; ".join(r["self"]))
        print("callbacks:", *r["calls"], sep="\n   "); print("functions:", *r["js"], sep="\n   ")
        for t in r["tasks"]: print(f"TASK at {t['at']} ms: {t['ms']} ms | {'; '.join(t['main'])}\n     js: {' | '.join(t['js'])}")
        for g in r["gaps"]: print(f"GAP at {g['at']} ms: {g['ms']} ms"); [print("     ", k, "; ".join(v)) for k, v in g["threads"].items()]
