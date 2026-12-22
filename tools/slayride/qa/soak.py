"""Does a long session stay as big as it was? Rounds in Rapid on fixed books, one of the four bonuses every fifteenth; after every
tenth the garbage is collected and what the page holds is counted: heap, listeners, canvases, bitmaps, pictures, nodes, timers,
animations, sound. Any figure that climbs round after round is a leak; a round that never ends is named with the screen it hangs on.

  python tools/slayride/qa/soak.py PORT [ROUNDS] [--phone]        (default 60; needs the mock RGS)
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp
PRE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trace_perf.py"), encoding="utf-8").read().split('PRE = """', 1)[1].split('"""', 1)[0]   # (window.__go plays the books)


def enter(b):
    if not b.wait("!!document.querySelector('.features.up')", 60, .1): raise RuntimeError("feature cards never came up")
    time.sleep(.8); b.js("document.querySelector('.features').click()")
    if not b.wait("!document.body.classList.contains('features-up') && RGS.state.authenticated && !state.playing", 30): raise RuntimeError("the game never came up")


port=sys.argv[1]; n=int(sys.argv[2]) if len(sys.argv)>2 else 60; phone="--phone" in sys.argv
u=f"http://127.0.0.1:{port}"; cdp.MOCK=u; W,H=(390,844) if phone else (1200,675)
b=cdp.Browser(W,H); ws=b.ws
if phone:
    ws.call("Emulation.setDeviceMetricsOverride",width=W,height=H,deviceScaleFactor=3,mobile=True); ws.call("Emulation.setTouchEmulationEnabled",enabled=True,maxTouchPoints=5)
    ws.call("Emulation.setUserAgentOverride",userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1")
b.preload("""(()=>{const C=[],t=Document.prototype.createElement;Document.prototype.createElement=function(n,o){const e=t.call(this,n,o);if(String(n).toLowerCase()==='canvas')C.push(new WeakRef(e));return e};
 const B=[],cib=window.createImageBitmap;window.createImageBitmap=async(...a)=>{const b=await cib(...a);B.push([new WeakRef(b),b.width*b.height*4]);return b};
 const I=window.Image,P=[];window.Image=function(...a){const i=new I(...a);P.push(new WeakRef(i));return i};window.Image.prototype=I.prototype;
 const Ti=new Map(),st=window.setTimeout,si=window.setInterval,ci=window.clearInterval;let ints=0;const L=new Set();window.setInterval=(...a)=>{const i=si(...a);L.add(i);return i};window.clearInterval=i=>{L.delete(i);return ci(i)};
 window.__hold=()=>{const cv=C.map(w=>w.deref()).filter(Boolean),bm=B.map(([w,s])=>{const b=w.deref();return b&&b.width?s:0}),im=P.map(w=>w.deref()).filter(Boolean);
  return {canvases:cv.filter(c=>c.width*c.height>4).length,canvasMB:+(cv.reduce((s,c)=>s+c.width*c.height*4,0)/1e6).toFixed(1),bitmaps:bm.filter(Boolean).length,bitmapMB:+(bm.reduce((a,b)=>a+b,0)/1e6).toFixed(1),images:im.length,imageMB:+(im.reduce((s,i)=>s+i.naturalWidth*i.naturalHeight*4,0)/1e6).toFixed(1),
   nodes:document.getElementsByTagName('*').length,intervals:L.size,anims:document.getAnimations().length,audioMB:(()=>{try{const S=new Set(Object.values(sfxBuf).filter(Boolean));return +([...S].reduce((s,x)=>s+x.length*x.numberOfChannels*4,0)/1e6).toFixed(1)}catch(e){return -1}})(),cls:document.body.className+'|'+document.documentElement.className}}})()""")
b.preload(PRE)
LIST=[f"base:{i}" for i in (103,68,2209,67,29,28457,501,777,1200,3333)]; BON=["premium:5","midnight:0","nitro:0","fillup:0"]
b.open(cdp.game_url(),1); enter(b); time.sleep(6)
def look(tag):
    for _ in range(2): ws.call("HeapProfiler.collectGarbage"); time.sleep(.5)
    ws.call("Performance.enable"); m={x["name"]:x["value"] for x in ws.call("Performance.getMetrics")["metrics"]}
    h=b.js("__hold()"); print(tag,"heap",round(m["JSHeapUsedSize"]/1e6,1),"listeners",int(m["JSEventListeners"]),{k:h[k] for k in h if k!="cls"},h["cls"],"errs",len(b.js("__errs")),flush=True)
b.js("""document.body.addEventListener('x',()=>{});window.__fast=1;const tb=$('turbo');if(tb&&!tb.checked){tb.checked=true;tb.dispatchEvent(new Event('change',{bubbles:true}))}1""")
look("round 0"); t0=time.time()
try:
    for k in range(1,n+1):
        bk=BON[(k//15-1)%4] if k%15==0 else LIST[k%len(LIST)]
        b.js(f"window.__done=0;__go('{bk}').then(()=>{{window.__done=1}});1")
        if not b.wait("window.__done",150,.2): print("STUCK",bk,b.js("JSON.stringify({playing:state.playing,cls:document.body.className,up:[...document.querySelectorAll('.up')].map(e=>e.className).slice(0,6)})")); break
        if bk[0]!="b": b.js("(()=>{state.mode='base';return 1})()"); print(" ",bk,"done",round(time.time()-t0),"s",flush=True)
        if k%10==0: time.sleep(3); look(f"round {k}")
    time.sleep(4); print("end",b.js("JSON.stringify({playing:state.playing,win:$('roundWin').textContent})"),"errs",b.js("__errs")[:4],b.console()[:4])
finally: b.close()
