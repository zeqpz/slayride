"""A slow link for load and memory measurements: serves one or more builds of the front end, each on its own port, through
one shaped link per port, and passes the wallet calls on to the mock RGS. Stdlib only.

  python tools/slayride/qa/slowlink.py --api 8918 --mbps 20 --rtt 60 8921=frontend 8922=C:/tmp/before/frontend

Why not CDP's own throttle: it misses what a Web Worker fetches (Pixi's textures), and the mock answers HTTP/1.0 with
"no-store", so every picture asked for twice was fetched twice. Here: HTTP/1.1, connections kept, files cacheable (as a CDN
serves them), a request waits one round trip, a new connection two more (TCP, TLS), and all bytes share one link.
Browsers open six connections to an HTTP/1.1 host; a CDN on HTTP/2 does no worse. Nothing is compressed (nobody knows if
Engine's CDN does). GET /__log gives every request as JSON {t0, t1, path, bytes} (epoch ms), GET /__reset empties it,
GET /__link?mbps=0&rtt=0 changes the link while it runs (mbps 0: no limit).
"""
import argparse, json, mimetypes, os, re, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".webp": "image/webp",
        ".json": "application/json", ".ogg": "audio/ogg", ".aac": "audio/aac", ".woff2": "font/woff2", ".woff": "font/woff"}
CHUNK = 16384


class Link:
    """one direction of one wire: whoever sends books its turn on it"""
    def __init__(self, mbps, rtt):
        self.set(mbps, rtt); self.free = 0.0; self.lock = threading.Lock(); self.log = []

    def set(self, mbps, rtt):
        self.rate, self.rtt = mbps * 125000, rtt / 1000

    def send(self, out, data):
        if not self.rate:
            return out.write(data)
        for i in range(0, len(data), CHUNK):
            piece = data[i:i + CHUNK]
            with self.lock:
                now = time.perf_counter()
                self.free = max(now, self.free) + len(piece) / self.rate
                due = self.free
            if due - now > .001:
                time.sleep(due - now)
            out.write(piece)


def make(root, link, api):
    root = os.path.abspath(root)

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a): pass

        def setup(self):
            super().setup()
            self.fresh = True

        def reply(self, code, body, ctype, cache="no-store", extra=()):
            self.send_response(code)
            for k, v in (("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", cache), ("Access-Control-Allow-Origin", "*"),
                         ("Access-Control-Allow-Headers", "Content-Type"), ("Accept-Ranges", "bytes"), *extra):
                self.send_header(k, v)
            self.end_headers()
            link.send(self.wfile, body)

        def turn(self):
            if link.rtt:
                time.sleep(link.rtt * (3 if self.fresh else 1))
            self.fresh = False

        def do_OPTIONS(self): self.reply(204, b"", "text/plain")

        def forward(self, data=None):
            req = urllib.request.Request(f"http://127.0.0.1:{api}{self.path}", data=data, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r: code, body = r.status, r.read()
            except urllib.error.HTTPError as e: code, body = e.code, e.read()
            self.reply(code, body, "application/json")

        def do_POST(self):
            self.turn(); self.forward(self.rfile.read(int(self.headers.get("Content-Length") or 0)))

        def do_GET(self):
            u = urllib.parse.urlparse(self.path); path = urllib.parse.unquote(u.path)
            if path == "/__log": return self.reply(200, json.dumps(link.log).encode(), "application/json")
            if path == "/__reset": link.log = []; return self.reply(200, b"{}", "application/json")
            if path == "/__link":
                q = dict(urllib.parse.parse_qsl(u.query)); link.set(float(q.get("mbps", 0)), float(q.get("rtt", 0))); return self.reply(200, b"{}", "application/json")
            t0 = time.time() * 1000
            self.turn()
            if path.startswith("/bet/"): return self.forward()
            f = os.path.normpath(os.path.join(root, "index.html" if path == "/" else path.lstrip("/")))
            if not f.startswith(root) or not os.path.isfile(f):
                link.log.append({"t0": t0, "t1": time.time() * 1000, "path": path, "bytes": 0, "code": 404})
                return self.reply(404, b"{}", "application/json")
            with open(f, "rb") as fh: body = fh.read()
            code, extra, m = 200, (), re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range") or "")
            if m:
                a, z = int(m[1]), min(int(m[2] or len(body) - 1), len(body) - 1)
                code, extra, body = 206, (("Content-Range", f"bytes {a}-{z}/{len(body)}"),), body[a:z + 1]
            e = {"t0": t0, "t1": None, "path": path, "bytes": len(body), "code": code}
            link.log.append(e)
            try: self.reply(code, body, MIME.get(os.path.splitext(f)[1].lower()) or mimetypes.guess_type(f)[0] or "application/octet-stream",
                            "no-cache" if path in ("/", "/index.html") else "public, max-age=3600", extra)
            except (ConnectionError, OSError): e["cut"] = True
            e["t1"] = time.time() * 1000

    return H


class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True
    allow_reuse_address = False   # (Windows lets two servers share a port when it is on)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", type=int, default=8918); ap.add_argument("--mbps", type=float, default=0); ap.add_argument("--rtt", type=float, default=0)
    ap.add_argument("serve", nargs="+", help="PORT=FRONTEND_FOLDER")
    a = ap.parse_args()
    for s in a.serve:
        port, root = s.split("=", 1)
        srv = Server(("127.0.0.1", int(port)), make(root, Link(a.mbps, a.rtt), a.api))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        print(f"http://127.0.0.1:{port}/  <- {os.path.abspath(root)}  {a.mbps:g} Mbps, {a.rtt:g} ms", flush=True)
    while True: time.sleep(3600)
