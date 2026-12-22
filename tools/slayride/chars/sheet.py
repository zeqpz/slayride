"""Contact sheets of the PACKED rig, drawn by the game's own player (frontend/charrig.js) in headless Chrome: every n-th frame
of a clip side by side at game size, so a pose, a swap or a tear shows before anything reaches the game.

  <python> tools/slayride/chars/sheet.py OUT.jpg CLIP[:from-to] [CLIP ...] [--every 4] [--cols 10] [--h 300] [--crop x,y,w,h] [--skin NAME]
        [--still]   (one see-through PNG of the first clip's first frame, his whole canvas)
        [--back "#5a5a68"] [--live MS]   (--live: the clip really played, a picture every --every frames of MS ms, effects and all)
Prints any error the page threw."""
import base64, functools, http.server, json, os, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "slayride", "qa"))
import cdp  # noqa: E402

PAGE = """<!doctype html><base href="/frontend/"><style>html,body{margin:0;background:%s}#h{position:absolute;left:600px;top:420px;width:%dpx;height:%dpx}</style>
<div id=h></div><script>window.__errs=[];addEventListener('error',e=>__errs.push(e.message+' @'+e.lineno));addEventListener('unhandledrejection',e=>__errs.push(String(e.reason&&e.reason.stack||e.reason)))</script>
<script src="frameloop.js"></script><script src="loader.js"></script><script src="assets/spine/pixi.min.js"></script><script src="smokefx.js"></script><script src="charrig.js"></script>
<script>Load.go();CharRig.make({host:h,flip:true,headroom:1.04,reducedMotion:false}).then(async p=>{window.P=p;if(!p)return;for(let i=0;i<400&&p.state().groups.length<3;i++)await new Promise(r=>setTimeout(r,25));
const sk=%s;if(sk)p.wear(await p.fetch({name:sk,base:'assets/santa/skin/'+sk+'/'}));window.UP=1})</script>"""


def main():
    a = sys.argv[1:]

    def opt(k, d):
        if k not in a:
            return d
        i = a.index(k); a.pop(i)
        return a.pop(i)
    every, cols, H = int(opt("--every", 4)), int(opt("--cols", 10)), int(opt("--h", 300))
    crop, skin, back, live = opt("--crop", "0.2,0.14,0.62,0.86"), opt("--skin", ""), opt("--back", "#5a5a68"), int(opt("--live", 0))
    still = "--still" in a
    if still:
        a.remove("--still")
    out, clips = a[0], a[1:]
    html = PAGE % (back, round(H * 1260 / 1521), H, json.dumps(skin))

    class Q(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                b = html.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            else:
                super().do_GET()

        def log_message(self, *x):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    b = cdp.Browser(1600, 1000)
    try:
        b.open(f"http://127.0.0.1:{srv.server_port}/", .3)
        if not b.wait("window.UP||(window.P===null)||__errs.length", 40):
            print("the rig never came up")
        print("state", json.dumps(b.js("window.P?P.state():null")), "errors", b.js("__errs"))
        if still:
            r = b.js(f"(()=>{{P.pose({json.dumps(clips[0])},0);return P.canvas.toDataURL('image/png')}})()")
            open(out, "wb").write(base64.b64decode(r.split(",", 1)[1]))
            print(out)
            return
        js = """(async()=>{const cv=P.canvas,W=cv.width,H=cv.height,cr=%s||[0,0,1,1],w=Math.round(W*cr[2]),h=Math.round(H*cr[3]);const L=[];
          const spec=%s;const every=%d,cols=%d,live=%d;const shots=[];const grab=l=>{const c=document.createElement('canvas');c.width=w;c.height=h;c.getContext('2d').drawImage(cv,cr[0]*W,cr[1]*H,w,h,0,0,w,h);shots.push([l,c])};
          for(const s of spec){const [n,r]=s.split(':');const C=P.man.clips[n];if(!C){shots.push([n+'?',document.createElement('canvas')]);continue}
            if(live){P.resume();await new Promise(r=>setTimeout(r,400));P.play(n);const t0=performance.now();while(performance.now()-t0<live){grab(n+' '+Math.round((performance.now()-t0)/10)/100);await new Promise(r=>setTimeout(r,every*1000/30))}}
            else{let [a,z]=(r||'0-'+(C.frames-1)).split('-').map(Number);if(z===undefined)z=a;for(let f=a;f<=z;f+=every){if(!P.pose(n,f))throw new Error(n+": its drawings are not in");grab(n+' '+f)}}}
          const rows=Math.ceil(shots.length/cols),S=document.createElement('canvas');S.width=cols*w;S.height=rows*(h+14);const g=S.getContext('2d');g.fillStyle='%s';g.fillRect(0,0,S.width,S.height);g.font='12px monospace';
          shots.forEach(([l,c],i)=>{const x=i%%cols*w,y=(i/cols|0)*(h+14);if(c.width>1)g.drawImage(c,x,y+14);g.fillStyle='#ffe65a';g.fillText(l,x+3,y+11);g.strokeStyle='#33333c';g.strokeRect(x,y,w,h+14)});return S.toDataURL('image/jpeg',.88)})()""" % (
            json.dumps([float(v) for v in crop.split(",")]) if crop else "null", json.dumps(clips), every, cols, live, back)
        if live:      # headless Chrome keeps no picture of a canvas between tasks: draw and read in one
            js = js.replace("const grab=l=>{", "const grab=l=>{P.redraw&&P.redraw();")
        r = b.js(js)
        open(out, "wb").write(base64.b64decode(r.split(",", 1)[1]))
        print(out, "errors", b.js("__errs"))
    finally:
        b.close(); srv.shutdown()


if __name__ == "__main__":
    main()
