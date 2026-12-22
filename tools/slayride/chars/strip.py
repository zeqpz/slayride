"""An act as it really plays, frame by frame: his player (frontend/charrig.js, any version of it) under a clock that this
script turns by hand, so frame N is frame N on any machine - springs, smears, live effects and all.

  <python> tools/slayride/chars/strip.py OUT.jpg CLIP[:from-to] [--root DIR] [--every 1] [--cols 12] [--h 343] [--zoom 2] [--crop x,y,w,h]
        [--back "#8f86c8"] [--skin NAME] [--label TEXT]
--root: a folder with another version's frontend/ in it (git archive <rev> frontend | tar -x -C DIR) for old | new strips."""
import base64, functools, http.server, json, os, sys, threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "slayride", "qa"))
import cdp  # noqa: E402

PAGE = """<!doctype html><base href="/frontend/"><style>html,body{margin:0;background:%s}#h{position:absolute;left:600px;top:420px;width:%dpx;height:%dpx}</style><div id=h></div>
<script>window.__errs=[];addEventListener('error',e=>__errs.push(e.message+' @'+e.lineno));addEventListener('unhandledrejection',e=>__errs.push(String(e.reason&&e.reason.stack||e.reason)));
(()=>{const R=requestAnimationFrame.bind(window),N=performance.now.bind(performance);let v=null,q=[];window.requestAnimationFrame=cb=>v===null?R(cb):q.push(cb);performance.now=()=>v===null?N():v;
window.Clock={stop(){v=N();return new Promise(r=>R(()=>R(()=>R(r))))},step(ms){v+=ms;const r=q;q=[];for(const c of r)c(v)}}})()</script>
%s<script src="assets/spine/pixi.min.js"></script><script src="smokefx.js"></script><script src="charrig.js"></script>
<script>window.Load&&Load.go();CharRig.make({host:h,flip:true,headroom:1.04,reducedMotion:false}).then(async p=>{window.P=p;if(!p)return;const G=()=>{const s=p.state();return !s.groups||s.groups.length>=3};for(let i=0;i<400&&!G();i++)await new Promise(r=>setTimeout(r,25));
const sk=%s;if(sk)p.wear(await p.fetch({name:sk,base:'assets/santa/skin/'+sk+'/'}));await new Promise(r=>setTimeout(r,900));window.UP=1})</script>"""


def main():
    a = sys.argv[1:]

    def opt(k, d):
        if k not in a:
            return d
        i = a.index(k); a.pop(i)
        return a.pop(i)
    root, every, cols, H, zoom = os.path.abspath(opt("--root", ROOT)), int(opt("--every", 1)), int(opt("--cols", 12)), int(opt("--h", 343)), float(opt("--zoom", 2))
    crop, back, skin, label = [float(v) for v in opt("--crop", "0,0,1,1").split(",")], opt("--back", "#8f86c8"), opt("--skin", ""), opt("--label", "")
    out, clip = a[0], a[1]
    name, _, r = clip.partition(":")
    f0, f1 = [int(v) for v in r.split("-")] if r else (0, 40)
    h = round(H * zoom)                       # (drawn at the zoomed size: what a 2x screen shows)
    html = PAGE % (back, round(h * 1260 / 1521), h, "".join(f'<script src="{n}"></script>' for n in ("frameloop.js", "loader.js") if n == "loader.js" and os.path.exists(os.path.join(root, "frontend", n))), json.dumps(skin))

    class Q(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                b = html.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            else:
                super().do_GET()

        def log_message(self, *x):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    b = cdp.Browser(1600, 1000)
    try:
        b.open(f"http://127.0.0.1:{srv.server_port}/", .3)
        if not b.wait("window.UP||(window.P===null)||__errs.length", 40) or b.js("!window.UP"):
            sys.exit("the rig never came up: " + str(b.js("__errs")))
        r = b.js("""(async()=>{const cv=P.canvas,cr=%s,shots=[];await Clock.stop();for(let i=0;i<6;i++)Clock.step(1000/60);
          const ok=P.play(%s);const go=f=>{shots.push([f,(()=>{const W=cv.width,H=cv.height,c=document.createElement('canvas');c.width=Math.round(W*cr[2]);c.height=Math.round(H*cr[3]);c.getContext('2d').drawImage(cv,cr[0]*W,cr[1]*H,c.width,c.height,0,0,c.width,c.height);return c})()])};
          for(let f=0;f<=%d;f++){Clock.step(1000/60);Clock.step(1000/60);if(f>=%d&&(f-%d)%%%d===0)go(f)}
          const w=shots[0][1].width,h=shots[0][1].height,cols=%d,rows=Math.ceil(shots.length/cols),S=document.createElement('canvas');S.width=cols*w;S.height=rows*(h+16);const g=S.getContext('2d');g.fillStyle='%s';g.fillRect(0,0,S.width,S.height);g.font='13px monospace';
          shots.forEach(([l,c],i)=>{const x=i%%cols*w,y=(i/cols|0)*(h+16);g.drawImage(c,x,y+16);g.fillStyle='#221c44';g.fillRect(x,y,w,16);g.fillStyle='#ffe65a';g.fillText(%s+' '+l,x+3,y+12);g.strokeStyle='#221c44';g.strokeRect(x,y,w,h+16)});return [ok!==false,S.toDataURL('image/jpeg',.9)]})()""" % (
            json.dumps(crop), json.dumps(name), f1, f0, f0, every, cols, back, json.dumps(label or name)))
        open(out, "wb").write(base64.b64decode(r[1].split(",", 1)[1]))
        print(out, "played" if r[0] else "REFUSED", "errors", b.js("__errs"))
    finally:
        b.close(); srv.shutdown()


if __name__ == "__main__":
    main()
