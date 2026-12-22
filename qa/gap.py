import sys; sys.argv=["x","--port","8912"]; sys.path.insert(0,"tools/slayride/qa")
import hud_takes as T, cdp
J="""(async()=>{const o=[];for(let i=0;i<3;i++){const c=document.createElement('div');c.className='winpop';c.textContent='$12.40';c.style.cssText='position:fixed;left:560px;top:420px;color:#7fd0ff;font-size:40px;opacity:1';document.body.append(c);
const d=[];let l=performance.now(),go=true;(function f(){const n=performance.now();d.push([Math.round(n-l),Math.round(n)]);l=n;go&&requestAnimationFrame(f)})();const t0=performance.now();
await flyWinToHud(c);await new Promise(r=>setTimeout(r,900));go=false;d.sort((a,b)=>b[0]-a[0]);o.push(d.slice(0,3).map(x=>x[0]+'@'+Math.round(x[1]-t0)).join(' '))}return o.join(' | ')})()"""
for r in range(2):
    for p in ("index_before.html","index.html"):
        b=cdp.Browser(1200,675)
        try: T.open_game(b,p,dpr=1); print(p,b.js(J))
        finally: b.close()
