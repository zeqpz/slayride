"""What the bottom bar costs, page against page. Needs the mock RGS and headless Chrome.

  python tools/slayride/qa/hud_perf.py [--port 8912] [--runs 3] [--pages index_before.html,index.html] [--mode bar|game]
                                       [--throttle 4] [--secs 4]

bar   the bar alone (everything else hidden, so every paint seen is the bar's): paints, style recalcs, rasters and
      composited layers per second, at rest and while the arrow turns
game  the whole game: rAF frame times (p50 / p95 / worst) and main-thread ms per second, at rest and through a spin
Runs are interleaved; medians are printed.
"""
import json, os, statistics as st, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_A = sys.argv[1:]


def opt(k, d):
    return _A[_A.index(k) + 1] if k in _A else d


PORT = opt("--port", "8912"); RUNS = int(opt("--runs", "3")); PAGES = opt("--pages", "index_before.html,index.html").split(",")
MODE = opt("--mode", "bar"); THR = float(opt("--throttle", "4" if MODE == "game" else "1")); SECS = float(opt("--secs", "4"))
sys.argv = ["x", "--port", PORT]
import hud_takes as T
import cdp

CATS = ["-*", "devtools.timeline", "disabled-by-default-devtools.timeline", "cc", "viz"]
ONLYBAR = """(()=>{const s=document.createElement('style');s.textContent='body>*:not(#app){display:none!important} #app>*:not(.bottom){visibility:hidden!important} #app>*:not(.bottom) *{visibility:hidden!important;animation:none!important}';document.head.append(s)})();1"""
SPIN = "typeof HudBar!='undefined'?HudBar.arrows.start():(document.getElementById('spinBtn').classList.add('armed'),spinArrows.start());1"
STOP = "typeof HudBar!='undefined'?HudBar.arrows.stop():(document.getElementById('spinBtn').classList.remove('armed'),spinArrows.stop());1"


def trace(b, secs):
    ws = b.ws; ws.events.clear()
    ws.call("Tracing.start", traceConfig={"includedCategories": CATS[1:], "excludedCategories": ["*"]}, transferMode="ReportEvents")
    time.sleep(secs); ws.call("Tracing.end"); ev = []
    while True:
        for m in ws.events:
            if m["method"] == "Tracing.dataCollected": ev += m["params"]["value"]
        done = any(m["method"] == "Tracing.tracingComplete" for m in ws.events); ws.events.clear()
        if done: break
        ws.events.append(ws.recv())
    n = lambda *names: sum(e["name"] in names and e["ph"] in "XBI" for e in ev) / secs
    ms = lambda *names: sum(e.get("dur", 0) for e in ev if e["name"] in names and e["ph"] == "X") / 1000 / secs
    return {"paint/s": n("Paint"), "style/s": n("UpdateLayoutTree"), "layout/s": n("Layout"), "raster/s": n("RasterTask"),
            "style+layout+paint ms/s": ms("UpdateLayoutTree", "Layout", "Paint", "PrePaint", "Layerize", "UpdateLayer"), "swaps/s": n("Display::DrawAndSwap")}


def layers(b):
    b.ws.events.clear(); b.ws.call("LayerTree.enable"); time.sleep(.5); b.js("1")
    ls = [m["params"].get("layers") for m in b.ws.events if m["method"] == "LayerTree.layerTreeDidChange"]
    b.ws.call("LayerTree.disable")
    L = [x for x in (ls[-1] if ls else []) or [] if x.get("drawsContent")]
    return {"layers": len(L), "layer Mpx": sum(x["width"] * x["height"] for x in L) / 1e6}


FR = """new Promise(r=>{const d=[];let l=performance.now();const e=l+%d;(function f(){const n=performance.now();d.push(n-l);l=n;n<e?requestAnimationFrame(f):(d.sort((a,b)=>a-b),r([d[d.length>>1],d[Math.floor(d.length*.95)],d[d.length-1],d.length]))})()})"""


def busy(b):
    return {m["name"]: m["value"] for m in b.ws.call("Performance.getMetrics")["metrics"]}


def frames(b, secs, start=None):
    b.ws.call("Performance.enable"); a = busy(b)
    if start: b.js(start)
    p50, p95, mx, n = b.js(FR % (secs * 1000)); z = busy(b)
    k = z["Timestamp"] - a["Timestamp"]
    return {"p50": p50, "p95": p95, "worst": mx, "fps": n / secs, "main ms/s": (z["TaskDuration"] - a["TaskDuration"]) * 1000 / k,
            "style ms/s": (z["RecalcStyleDuration"] - a["RecalcStyleDuration"]) * 1000 / k, "layout ms/s": (z["LayoutDuration"] - a["LayoutDuration"]) * 1000 / k}


def one(page):
    b = cdp.Browser(1200, 675)
    try:
        T.open_game(b, page, dpr=1, w=1200, h=675)
        if MODE == "bar":
            b.js(ONLYBAR); time.sleep(1.5)
            r = {"rest": {**trace(b, SECS), **layers(b)}}
            b.js(SPIN); time.sleep(1.2); r["arrow"] = {**trace(b, SECS), **layers(b)}; b.js(STOP)
        else:
            time.sleep(3); b.ws.call("Emulation.setCPUThrottlingRate", rate=THR)
            r = {"rest": frames(b, SECS), "spin": frames(b, SECS, "document.getElementById('spinBtn').click();1")}
        return r
    finally:
        b.close()


if __name__ == "__main__":
    R = {p: [] for p in PAGES}
    for _ in range(RUNS):
        for p in PAGES: R[p].append(one(p))
    for p in PAGES:
        for part in R[p][0]:
            print(p, part, {k: round(st.median(r[part][k] for r in R[p]), 2) for k in R[p][0][part]})
