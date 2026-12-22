"""Frame gaps while an effect plays: runs SNIPPET.js (an async body that plays it once and resolves) N times in the real
game and prints, for each run, the frames, the median / p95 / worst gap (ms), the gaps over 50 ms with when they came, and
the main thread's own busy time in them (long animation frames).   fxperf.py SNIPPET.js [N] [--port] [--size] [--mobile] [--throttle x]"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i)
    return True if flag else A.pop(i)
PORT = opt("--port", "8916"); W, H = (int(v) for v in opt("--size", "1200x675").split("x")); MOB = opt("--mobile", flag=True); THR = float(opt("--throttle", "1"))
os.environ["SLOT_MOCK"] = f"http://localhost:{PORT}"
import cdp
js = open(A[0], encoding="utf-8").read(); N = int(A[1]) if len(A) > 1 else 2
b = cdp.Browser(W, H)
try:
    if MOB: b.ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=2, mobile=True)
    if THR > 1: b.ws.call("Emulation.setCPUThrottlingRate", rate=THR)
    b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(1); b.js("document.querySelector('.features').click()")
    b.wait("!document.querySelector('.features') && !state.playing", 30); time.sleep(4.5)
    print("gpu", b.js("(()=>{const g=document.createElement('canvas').getContext('webgl');const e=g.getExtension('WEBGL_debug_renderer_info');return g.getParameter(e.UNMASKED_RENDERER_WEBGL)})()"))
    for i in range(N):
        r = b.js("(async()=>{const f=[],L=[];let go=true,p=performance.now(),t0=p;const o=new PerformanceObserver(l=>l.getEntries().forEach(e=>L.push([Math.round(e.startTime-t0),Math.round(e.duration),(e.scripts||[]).map(s=>[s.sourceFunctionName||s.invoker||'',Math.round(s.duration)]).sort((a,b)=>b[1]-a[1]).slice(0,2)])));try{o.observe({type:'long-animation-frame'})}catch(e){}"
                 "const k=n=>{f.push([n-t0,n-p]);p=n;if(go)requestAnimationFrame(k)};requestAnimationFrame(k);await (async()=>{" + js + "})();go=false;await new Promise(r=>setTimeout(r,300));o.disconnect();"
                 "const g=f.slice(1).map(x=>x[1]).sort((a,b)=>a-b);return {ms:Math.round(performance.now()-t0-300),frames:g.length,med:+g[g.length>>1].toFixed(1),p95:+g[Math.floor(g.length*.95)].toFixed(1),worst:Math.round(g[g.length-1]),gaps:f.slice(1).filter(x=>x[1]>50).map(x=>[Math.round(x[0]),Math.round(x[1])]),long:L.filter(l=>l[1]>60)}})()")
        print(json.dumps(r)); time.sleep(.6)
finally: b.close()
