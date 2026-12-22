"""What the page costs, two builds side by side and taking turns: main-thread time, style, layout and script (ms a second),
frames, compositor layers and page canvases (MB), at rest, over live spins and through a real round.
  fxcost.py PORT_A PORT_B [rounds 3]"""
import json, os, statistics as st, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp
P = sys.argv[1:3]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 3
CV = "Math.round([...document.querySelectorAll('canvas')].reduce((s,c)=>s+c.width*c.height*4,0)/1048576)"
def metrics(b): return {m["name"]: m["value"] for m in b.ws.call("Performance.getMetrics")["metrics"]}
def span(b, secs):
    b.js("window.__n=0;(function k(){window.__n++;window.__k=requestAnimationFrame(k)})();1"); a, t = metrics(b), time.time(); time.sleep(secs); z, d = metrics(b), time.time() - t; n = b.js("cancelAnimationFrame(window.__k);window.__n")
    return dict(task=(z["TaskDuration"] - a["TaskDuration"]) * 1000 / d, style=(z["RecalcStyleDuration"] - a["RecalcStyleDuration"]) * 1000 / d, layout=(z["LayoutDuration"] - a["LayoutDuration"]) * 1000 / d, script=(z["ScriptDuration"] - a["ScriptDuration"]) * 1000 / d, fps=n / d)
def layers(b):
    out = []; b.ws.events.clear(); b.ws.call("LayerTree.enable"); time.sleep(.6); b.ws.call("Runtime.evaluate", expression="1")
    for m in b.ws.events:
        if m["method"] == "LayerTree.layerTreeDidChange" and "layers" in m["params"]: out = [l for l in m["params"]["layers"] if l.get("drawsContent")]
    b.ws.call("LayerTree.disable"); return len(out)
def one(port):
    cdp.MOCK = f"http://localhost:{port}"; b = cdp.Browser(1200, 675); r = {}
    try:
        b.ws.call("Performance.enable"); b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(6); b.js("document.querySelector('.features').click()"); b.wait("!document.querySelector('.features') && !state.playing", 30); time.sleep(4)
        r["rest"] = span(b, 8); r["rest"]["layers"] = layers(b); r["rest"]["canvas"] = b.js(CV)
        b.js("window.__go=1;(async()=>{while(window.__go){while(state.playing)await new Promise(r=>setTimeout(r,30));document.getElementById('spinBtn').click();await new Promise(r=>setTimeout(r,250))}})();1"); r["spins"] = span(b, 12); b.js("window.__go=0")
        b.open(cdp.replay_url(mode="base", event=68, rgs=cdp.MOCK), 1); b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60); time.sleep(6)
        b.js("document.getElementById('replayPlay').click();1"); r["book 68"] = span(b, 10)
    finally: b.close()
    return r
R = {p: [] for p in P}
for i in range(N):
    for p in (P if i % 2 == 0 else P[::-1]): R[p].append(one(p)); print(i, p, {k: round(v["task"]) for k, v in R[p][-1].items()}, flush=True)
for k in ("rest", "spins", "book 68"):
    for p in P: print(f"{k:8} :{p}", {q: round(st.median(r[k][q] for r in R[p]), 1) for q in R[p][0][k]})
