"""What a freeze is made of: traces a scene in a fresh Chrome and lists the longest slices of every thread.
  fxtrace.py replay:MODE:ID|SNIPPET.js [secs] [--port 8916] [--size 1200x675] [--min 40]"""
import json, os, sys, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d):
    if k not in A: return d
    i = A.index(k); A.pop(i); return A.pop(i)
PORT = opt("--port", "8916"); W, H = (int(v) for v in opt("--size", "1200x675").split("x")); MIN = float(opt("--min", "40"))
os.environ["SLOT_MOCK"] = f"http://localhost:{PORT}"
import cdp
secs = float(A[1]) if len(A) > 1 else 6
b = cdp.Browser(W, H)
try:
    if A[0].startswith("replay:"):
        _, m, e = A[0].split(":"); b.open(cdp.replay_url(mode=m, event=int(e)), 1); b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60); time.sleep(4)
        go = "document.getElementById('replayPlay').click()"
    else:
        b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(1); b.js("document.querySelector('.features').click()"); b.wait("!document.querySelector('.features') && !state.playing", 30); time.sleep(4.5)
        go = "(async()=>{" + open(A[0], encoding="utf-8").read() + "})()"
    b.ws.events.clear()
    b.ws.call("Tracing.start", transferMode="ReportEvents", traceConfig=dict(recordMode="recordAsMuchAsPossible", includedCategories=["gpu", "viz", "cc", "blink", "devtools.timeline", "toplevel", "disabled-by-default-gpu.service", "gpu.angle", "disabled-by-default-devtools.timeline"]))
    b.js("performance.mark('go');" + go + ";1", await_=False); time.sleep(secs); b.ws.call("Tracing.end")
    ev, t0 = [], time.time()
    while time.time() - t0 < 40:
        m = b.ws.events.pop(0) if b.ws.events else b.ws.recv()
        if m.get("method") == "Tracing.dataCollected": ev += m["params"]["value"]
        if m.get("method") == "Tracing.tracingComplete": break
finally: b.close()
names = {(e["pid"], e["tid"]): e["args"]["name"] for e in ev if e.get("name") == "thread_name"}
z = min((e["ts"] for e in ev if e.get("ts", 0) > 0 and e.get("ph") == "X"), default=0)
rows = [(e["ts"] - z, e["dur"], names.get((e["pid"], e["tid"]), "?"), e["name"], json.dumps(e.get("args", {}))[:150]) for e in ev if e.get("ph") == "X" and e.get("dur", 0) > MIN * 1000]
seen = collections.Counter()
for t, d, th, n, a in sorted(rows):
    if n in ("ThreadControllerImpl::RunTask", "RunTask"): continue
    seen[(th, n)] += 1
    if seen[(th, n)] <= 12: print(f"{t/1000:8.0f} ms  {d/1000:6.0f} ms  {th[:22]:22} {n[:46]:46} {a}")
