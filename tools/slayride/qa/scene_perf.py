"""What the scenery costs: the base game (or a bonus scene) at rest in headless Chrome, for a fixed time.

  python tools/slayride/qa/scene_perf.py [--port 8914] [--size 1600x900] [--secs 8] [--runs 3] [--scene zombie] [--off] [--dpr 1]

Prints one JSON line per run and the medians: main-thread ms per second (task / script / style+layout+paint), CPU ms per
second of the page's process and of the GPU process, rAF ticks a second, and what the scenery holds: every canvas and
picture inside #camfar (decoded MB) and the bytes fetched for it. --off blocks the scenery's scripts and --ab runs each
build with and without them in turn (the row "8914-" is without): the difference is the scenery's own cost. Compare two builds on two ports, run by run in turn (the machine is shared and noisy)."""
import json, os, statistics, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i); return True if flag else A.pop(i)
PORTS = opt("--port", "8914").split(","); SIZE = opt("--size", "1600x900"); SECS = float(opt("--secs", "8")); RUNS = int(opt("--runs", "3"))
SCENE = opt("--scene"); OFF = opt("--off", flag=True); DPR = float(opt("--dpr", "1")); EXTRA = opt("--extra", ""); AB = opt("--ab", flag=True)
import cdp
W, H = (int(v) for v in SIZE.split("x"))
HOLDS = r"""(async()=>{const out={canvas:[],pics:[]};const far=document.getElementById('camfar'),seen=new Set();
 const add=async(u)=>{if(!u||seen.has(u))return;seen.add(u);const im=new Image();im.src=u;try{await im.decode()}catch(e){return}out.pics.push([u.split('/').slice(-2).join('/').split('?')[0],im.naturalWidth,im.naturalHeight,+(im.naturalWidth*im.naturalHeight*4/1e6).toFixed(1)])};
 const vis=e=>{for(let n=e;n&&n!==document;n=n.parentElement){const c=getComputedStyle(n);if(c.display==='none'||c.visibility==='hidden'||+c.opacity===0)return false}return true};
 for(const e of [...far.querySelectorAll('*'),...(window.Scenery&&Scenery.debugPics?[]:[])]){ if(e.closest('#yetiBox'))continue; if(e.tagName==='CANVAS'){if(vis(e))out.canvas.push([e.id||e.parentElement.className,e.width,e.height,+(e.width*e.height*4/1e6).toFixed(1)])}
  else if(vis(e)){if(e.tagName==='IMG'&&e.src)await add(e.src);const m=getComputedStyle(e).backgroundImage.match(/url\("([^"]+)"\)/g)||[];for(const q of m)await add(q.slice(5,-2))}}
 if(window.Scenery&&Scenery.debugPics)for(const u of Scenery.debugPics())await add(new URL(u,location.href).href);
 else for(const p of ['lights.webp','elf.webp','cloud_l.webp','cloud_r.webp','cloud_w.webp','skymask.webp','snowmask.webp'])if([...performance.getEntriesByType('resource')].some(r=>r.name.endsWith('layers/'+p)))await add(new URL('assets/scene/layers/'+p,location.href).href);
 const sum=a=>+a.reduce((s,x)=>s+x[3],0).toFixed(1);
 const bytes=performance.getEntriesByType('resource').filter(r=>/assets\/(scene|bonus_wall|smoke)|scenery\.js|skyfx|scenefx|layers\.js|smokefx/.test(r.name));
 return {canvasMB:sum(out.canvas),picsMB:sum(out.pics),canvas:out.canvas,pics:out.pics,fetchedKB:Math.round(bytes.reduce((s,r)=>s+(r.encodedBodySize||0),0)/1024)}})()"""
def one(port):
    global OFF
    if port.endswith('-'): OFF = True; port = port[:-1]
    else: OFF = OFF0
    cdp.MOCK = f"http://localhost:{port}"
    b = cdp.Browser(W, H)
    try:
        bw = cdp.WS(json.load(urllib.request.urlopen(f"http://127.0.0.1:{b.port}/json/version"))["webSocketDebuggerUrl"])
        b.ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DPR, mobile=False)
        if OFF:
            b.ws.call("Network.enable"); b.ws.call("Network.setBlockedURLs", urls=["*skyfx.js", "*scenefx.js", "*layers.js", "*scenery.js", "*smokefx.js"])
        b.open(cdp.game_url(extra=EXTRA), 1)
        if not b.wait("!!document.querySelector('.features.up')", 60): raise RuntimeError("no feature cards")
        time.sleep(1); b.js("document.querySelector('.features').click()")
        b.wait("!document.querySelector('.features') && RGS.state.authenticated && !state.playing", 30); time.sleep(2)
        if SCENE: b.js(f"Scene.to('{SCENE}',true)"); time.sleep(2)
        time.sleep(4)                                            # the late loads
        b.js("window.__n=0;(function f(){__n++;requestAnimationFrame(f)})();1") if "--raf" in sys.argv else None
        b.ws.call("Performance.enable")
        met = lambda: {m["name"]: m["value"] for m in b.ws.call("Performance.getMetrics")["metrics"]}
        def cpu():
            t = {"renderer": 0, "GPU": 0}
            for p in bw.call("SystemInfo.getProcessInfo")["processInfo"]:
                if p["type"] in t: t[p["type"]] += p["cpuTime"]
            return t
        m0, c0, t0 = met(), cpu(), time.time(); time.sleep(SECS); m1, c1, dt = met(), cpu(), time.time() - t0
        d = lambda k: round((m1[k] - m0[k]) * 1000 / dt, 1)
        r = dict(port=port, task=d("TaskDuration"), script=d("ScriptDuration"), style=round(d("RecalcStyleDuration") + d("LayoutDuration"), 1),
                 cpu_page=round((c1.get("renderer", 0) - c0.get("renderer", 0)) * 1000 / dt), cpu_gpu=round((c1.get("GPU", 0) - c0.get("GPU", 0)) * 1000 / dt))
        h = b.js(HOLDS); r.update({k: h[k] for k in ("canvasMB", "picsMB", "fetchedKB")}); r["_h"] = h
        return r
    finally: b.close()
OFF0 = OFF
if AB: PORTS = [x for p in PORTS for x in (p, p + "-")]        # each build with and without its scenery, in turn
rows = {p: [] for p in PORTS}
for i in range(RUNS):
    for p in PORTS:
        r = one(p); h = r.pop("_h"); rows[p].append(r); print(json.dumps(r), flush=True)
        if i == 0: print("   canvases", h["canvas"], "\n   pictures", h["pics"], flush=True)
for p, rs in rows.items():
    print("median", p, {k: round(statistics.median(r[k] for r in rs), 1) for k in rs[0] if k != "port"})
