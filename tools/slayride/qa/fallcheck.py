"""Is a falling tile where the style sheet says it is? boardgl.js works a fall out by itself (FLY) instead of asking the page for
it; this plays a round and, in every frame, lets the style sheet's own keyframes place a hidden probe at the same moment and compares.

  python tools/slayride/qa/fallcheck.py [--port 8921] [--book base:28457] [--secs 9]

Prints how many tile-frames were compared and the largest difference: place and size in css px at the tile's corners, opacity.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
opt = lambda k, d: A[A.index(k) + 1] if k in A else d
import cdp
cdp.MOCK = f"http://127.0.0.1:{opt('--port', '8921')}"
m, i = opt("--book", "base:28457").split(":"); secs = float(opt("--secs", "9"))
CHECK = """(()=>{const W=window.__cmp={n:0,pos:0,op:0,worst:null,pops:0,kinds:{}};
 const host=document.createElement('div');host.style.cssText='position:fixed;left:0;top:0;visibility:hidden;pointer-events:none';document.body.append(host);
 const P=[0,1].map(()=>{const d=document.createElement('div');d.style.cssText='position:absolute;transform-origin:50% 100%';host.append(d);return d});
 const M=cs=>{const t=cs.transform==='none'?new DOMMatrix():new DOMMatrix(cs.transform),o=cs.transformOrigin.split(' ').map(parseFloat);return new DOMMatrix().translate(o[0],o[1]).multiply(t).translate(-o[0],-o[1])};
 const far=(m,cs,w,h)=>{const q=M(cs),k=m||{a:1,b:0,c:0,d:1,e:0,f:0};let d=0;for(const [x,y] of [[0,0],[w,h]])d=Math.max(d,Math.hypot(k.a*x+k.c*y+k.e-(q.a*x+q.c*y+q.e),k.b*x+k.d*y+k.f-(q.b*x+q.d*y+q.f)));return d};
 const NAME={tileFall:['tumbleDrop','smearDrop'],tileOut:['fallOut','smearOut']};let turn=0;
 const tick=()=>{requestAnimationFrame(tick);turn++;let i=0;for(const col of BoardGL.cells)for(const c of col){if(!c||!c.fly||c.reread||(++i+turn)%5)continue;
   const f=c.fly,t=f.a.currentTime,[a,b]=NAME[f.a.animationName],sm=c.cell.smear,st=c.cell.style;
   [[P[0],a,c.box.w,c.box.h],[P[1],b,sm.offsetWidth,sm.offsetHeight]].forEach(([p,n,w,h])=>{p.style.width=w+'px';p.style.height=h+'px';for(const v of ['--fall','--blur','--bnc','--out'])p.style.setProperty(v,st.getPropertyValue(v));
     p.style.animation=n+' '+f.ms+'ms '+(n==='tumbleDrop'?'ease':'linear')+' '+(-t)+'ms both paused'});
   const c0=getComputedStyle(P[0]),c1=getComputedStyle(P[1]),d=far(c.m,c0,c.box.w,c.box.h),e=c.smm?far(c.smm,c1,sm.offsetWidth,sm.offsetHeight):0;
   W.n++;W.kinds[a]=(W.kinds[a]||0)+1;W.op=Math.max(W.op,Math.abs(+c1.opacity-c.smop));if(Math.max(d,e)>W.pos){W.pos=Math.max(d,e);W.worst=[a,d>e?'tile':'streak',Math.round(t),Math.round(f.ms),JSON.stringify(c.m),c0.transform]}
 }};requestAnimationFrame(tick)})();1"""
FORCE = """(()=>{const F=window.fetch;let pay=0,bal=1e12;window.fetch=async(u,o)=>{const s=String(u);
 if(s.includes('/wallet/play')){const b=JSON.parse(o.body),d=await(await F('/bet/replay/g/1/%s/%s')).json();bal-=b.amount;pay=Math.round(d.payoutMultiplier*b.amount);
  return new Response(JSON.stringify({round:{betID:1,amount:b.amount,payout:pay,payoutMultiplier:d.payoutMultiplier,active:pay>0,mode:b.mode,state:d.state},balance:{amount:bal,currency:'USD'}}),{status:200,headers:{'Content-Type':'application/json'}})}
 if(s.includes('/wallet/end-round')){bal+=pay;return new Response(JSON.stringify({balance:{amount:bal,currency:'USD'}}),{status:200,headers:{'Content-Type':'application/json'}})}
 return F(u,o)}})()""" % (m, i)
b = cdp.Browser(1600, 900)
try:
    b.preload(FORCE); b.open(cdp.game_url(), 1); cdp.enter_game(b); time.sleep(2)
    b.js(CHECK); b.js("document.getElementById('spinBtn').click();1"); time.sleep(secs)
    r = b.js("__cmp"); print(f"{r['n']} tile-frames {r['kinds']}: largest difference {r['pos']:.3f} px, opacity {r['op']:.4f}", r["worst"], b.console())
finally: b.close()
