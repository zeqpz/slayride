"""High Peaks on an iPhone 12 profile: what the page holds, step by step, through a real session.

Engine live test, 2026-11-30 (front v14): "on an iPhone 12 the game page refreshed on its own and then crashed" -
Safari killing the tab for memory. This plays one session in headless Chrome made up as an iPhone 12 (390 x 664 window
on a 390 x 844 screen, 3 px per px, touch, Safari's user agent, device=mobile as the lobby passes it) and reports, at
every step and as the highest value seen during it:

  model     what WebKit is certain to hold (Documents/workflow/tools/memprobe): 2D canvases + WebGL buffers + WebGL
            textures + ImageBitmaps + decoded pictures on screen + composited layers at LAYOUT size x DPR^2 (WebKit
            never scales a layer down for a transform-scaled ancestor, and #app is scaled to ~.35 on a phone) +
            software filters. A lower bound; decoded sound is listed beside it.
  chrome    Chrome's own accounting for the same page (memory-infra): private footprint of the page's renderer and of
            the GPU process, and the OS's private bytes for both sampled every ~1/4 s (the peaks between steps).

Steps: load -> features screen -> first touch (sound opens) -> board -> three spins on fixed books (a win, a big win,
a 167x round) -> the Bonus panel (open, and opened five times) -> each bought mode on a fixed book, played to its end
without skipping -> a round with a jackpot and a triggered bonus. The same books every run, so two builds compare.

    python tools/slayride/qa/phone_mem.py OUT.json [--base http://localhost:8755] [--extra "&mobile=0"]
           [--size 390x664] [--steps spins,menu,ledger,chance,fillup,premium,nitro,midnight,jackpot] [--shots DIR] [--desktop]

Needs the mock RGS (rgs/mock_rgs.py), Chrome, Pillow, and Documents/workflow/tools (cdp.py, memprobe/).
Headless Chrome is not an iPhone: it has more memory, no jetsam, and its own layer rules. These numbers compare two
builds on one tool; whether Safari on an iPhone 12 keeps the page is only settled on that phone.
"""
import json, os, subprocess, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
a = sys.argv[1:]
opt = lambda k, d: a[a.index(k) + 1] if k in a else d
OUT = a[0] if a and not a[0].startswith("--") else "phone_mem.json"
BASE = opt("--base", "http://localhost:8755")
EXTRA = opt("--extra", "")
SHOTS = opt("--shots", "")
PW, PH = (int(v) for v in opt("--size", "390x664").split("x"))   # the page: 390x664 is Safari with its bars up, 390x844 the whole screen, 844x390 turned
DESKTOP = "--desktop" in a
STEPS = opt("--steps", "spins,menu,ledger,chance,fillup,premium,nitro,midnight,jackpot").split(",")
os.environ.setdefault("SLOT_MOCK", BASE)
os.environ.setdefault("SLOT_FRONTEND", os.path.join(ROOT, "frontend"))
sys.path.insert(0, os.path.join(os.path.expanduser("~"), "Documents", "workflow", "tools", "memprobe"))
from memlib import Browser, IPHONE_UA, FORCE, pics_bytes, INTRO_GONE, FEATURES_UP  # noqa: E402

MB = 1e6
# fixed books (tools: the first of each kind in the published books) - mode, book id, what it is
BOOKS = {"win": ("base", 61), "bigwin": ("base", 204), "x167": ("base", 11), "jackpot": ("base", 19),
         "chance": ("chance", 58), "fillup": ("fillup", 74), "premium": ("premium", 52), "nitro": ("nitro", 1814), "midnight": ("midnight", 95)}

ERRS = """
window.__errs = [];
addEventListener('error', e => window.__errs.push(String(e.message) + ' @' + String(e.filename || '').split('/').pop() + ':' + e.lineno));
addEventListener('unhandledrejection', e => window.__errs.push('rej: ' + String(e.reason && (e.reason.stack || e.reason.message) || e.reason).slice(0, 300)));
"""
# the layer / software-filter half of the model (workflow/tools/memprobe/webkit_model.js), with the page's own state
CENSUS = open(os.path.join(os.path.expanduser("~"), "Documents", "workflow", "tools", "memprobe", "webkit_model.js"), encoding="utf-8").read()
STATE = """JSON.stringify((() => {
  const q = __mem.quick();
  let held = 0, heldN = 0; const seen = new Set();
  try { for (const x of Object.values(sfxBuf)) if (x && !seen.has(x)) { seen.add(x); held += x.length * x.numberOfChannels * 4; heldN++; } } catch (e) {}
  let tracks = 0; try { tracks = Object.keys(musicTrack).length; } catch (e) {}
  let raw = 0; try { for (const k in musicRaw) raw++; } catch (e) {}
  const app = document.getElementById('app');
  return { mob: !!window.MOBILE, cls: document.documentElement.className, playing: !!(window.state && state.playing),
           sfxHeldMB: +(held / 1e6).toFixed(1), sfxHeldN: heldN, musicTracks: tracks, musicRaw: raw, naud: q.naud, nbmp: q.nbmp,
           canvasesDom: document.querySelectorAll('canvas').length, imgs: document.images.length,
           audioEls: document.querySelectorAll('audio').length, ctxRate: (typeof actx !== 'undefined' && actx) ? actx.sampleRate : 0,
           running: document.getAnimations().filter(x => x.playState === 'running').length,
           appTransform: app ? getComputedStyle(app).transform.slice(0, 40) : '', dpr: devicePixelRatio, win: innerWidth + 'x' + innerHeight };
})())"""
NEXT = ("(() => { const e = document.querySelector('.bonusintro.up, .totalwin .twcont'); if (e && getComputedStyle(e).opacity > .5) "
        "{ (document.querySelector('.bonusintro') || document.querySelector('.totalwin')).click(); return true; } return false; })()")



def memdump(b):
    """Chrome's memory-infra dump: per process, its private footprint and its allocators (top level and one below)."""
    import base64
    b.ws.call("Tracing.start", transferMode="ReturnAsStream", traceConfig={
        "recordMode": "recordUntilFull", "includedCategories": ["disabled-by-default-memory-infra"], "excludedCategories": ["*"],
        "memoryDumpConfig": {"triggers": []}})
    time.sleep(.6)
    b.ws.call("Tracing.requestMemoryDump", levelOfDetail="detailed")
    b.ws.call("Tracing.end")
    ev = b.wait_event("Tracing.tracingComplete", 60)
    h, buf = ev["params"]["stream"], []
    while True:
        d = b.ws.call("IO.read", handle=h, size=1 << 22)
        buf.append(base64.b64decode(d["data"]) if d.get("base64Encoded") else d["data"].encode())
        if d.get("eof"):
            break
    b.ws.call("IO.close", handle=h)
    trace = json.loads(b"".join(buf))
    evs = trace["traceEvents"] if isinstance(trace, dict) else trace
    names, out = {}, {}
    for e in evs:
        if e.get("ph") == "M" and e.get("name") == "process_name":
            names[e["pid"]] = e["args"]["name"]
    for e in evs:
        if e.get("ph") != "v":
            continue
        d = e.get("args", {}).get("dumps", {})
        P = out.setdefault(e["pid"], {"pmf": 0, "alloc": {}})
        pt = d.get("process_totals") or {}
        if pt.get("private_footprint_bytes"):
            P["pmf"] = max(P["pmf"], int(pt["private_footprint_bytes"], 16))
        for k, v in (d.get("allocators") or {}).items():
            if k.count("/") > 1:
                continue
            at = v.get("attrs", {})
            s_ = at.get("size") or at.get("effective_size")
            if s_:
                P["alloc"][k] = max(P["alloc"].get(k, 0), int(s_["value"], 16))
    return {names.get(pid, str(pid)) + ":" + str(pid): v for pid, v in out.items()}


b = Browser(1440, 810, 1, ua=None, mobile=False) if DESKTOP else Browser(PW, PH, 3, ua=IPHONE_UA, mobile=True)
if not DESKTOP:
    b.ws.call("Emulation.setDeviceMetricsOverride", width=PW, height=PH, deviceScaleFactor=3, mobile=True, screenWidth=max(PW, 844) if PW > PH else 390, screenHeight=390 if PW > PH else 844)
b.ws.call("Page.addScriptToEvaluateOnNewDocument", source=ERRS + FORCE)
b.ws.call("Network.enable")
res = {"profile": "desktop 1440x810@1" if DESKTOP else f"iPhone 12: {PW}x{PH} page @3, Safari 18.6 UA, touch", "base": BASE, "extra": EXTRA, "steps": [], "errors": [], "console": []}
t0 = time.time()

# ---- OS private bytes of this Chrome's renderer and GPU process, sampled in one long-lived PowerShell ----
os_samples, mark = [], ["load"]
PS = (r"$ErrorActionPreference='SilentlyContinue'; $prof='__PROF__'; while ($true) { "
      r"$ps = Get-CimInstance Win32_Process -Filter 'Name=''chrome.exe''' | Where-Object { $_.CommandLine -like ('*' + $prof + '*') }; "
      r"$o = @(); foreach ($p in $ps) { $t='browser'; if ($p.CommandLine -match '--type=([a-z-]+)') { $t=$matches[1] }; "
      r"if ($t -eq 'renderer' -or $t -eq 'gpu-process') { $o += ($t + ':' + $p.PrivatePageCount) } }; "
      r"[Console]::Out.WriteLine(($o -join ' ')); Start-Sleep -Milliseconds 150 }")
ps = subprocess.Popen(["powershell", "-NoProfile", "-Command", PS.replace("__PROF__", os.path.basename(b.prof))], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


def _read():
    for line in ps.stdout:
        r = g = 0.0
        for kv in line.split():
            k, _, v = kv.partition(":")
            try:
                v = float(v) / MB
            except ValueError:
                continue
            if k == "renderer":
                r = max(r, v)     # the page's renderer is the big one
            elif k == "gpu-process":
                g = v
        if r:
            os_samples.append((round(time.time() - t0, 2), r, g, mark[0]))


threading.Thread(target=_read, daemon=True).start()

# ---- the model, sampled ----
peak = {}
pics_last = [0.0, 0.0, []]
nsamp = [0]


def sample():
    try:
        c = b.js(CENSUS)
    except Exception:
        return None
    if not c:
        return None
    if nsamp[0] % 3 == 0:
        try:
            tot, vis, rows = pics_bytes(json.loads(b.js("JSON.stringify(__mem.pics())")))
            pics_last[:] = [vis / MB, (tot - vis) / MB, [(round(r[0] / MB, 1), r[1], r[2]) for r in rows[:14]]]
        except Exception:
            pass
    nsamp[0] += 1
    s = {"canvas2d": c["canvas2dMB"], "n2d": c["n2d"], "gl": c["glBuffersMB"], "tex": c["texturesMB"], "bmp": c["bitmapsMB"], "pics": round(pics_last[0], 1),
         "picsHeld": round(pics_last[1], 1), "layers": c["layersMB"], "nLayers": c["nLayers"], "swf": c["softFiltersMB"], "audio": c["audioMB"],
         "heap": c["heapMB"], "anims": c["animations"], "nodes": c["nodes"], "topLayers": c["topLayers"][:6]}
    s["model"] = round(s["canvas2d"] + s["gl"] + s["tex"] + s["bmp"] + s["pics"] + s["layers"] + s["swf"], 1)
    s["modelAudio"] = round(s["model"] + s["audio"], 1)
    p = peak.setdefault(mark[0], {})
    for k in ("model", "modelAudio", "canvas2d", "gl", "tex", "bmp", "pics", "layers", "swf", "audio", "heap", "anims"):
        if s[k] > p.get(k, -1):
            p[k] = s[k]
            if k in ("model", "layers"):
                p[k + "At"] = {"t": round(time.time() - t0, 1), "top": s["topLayers"], "parts": {x: s[x] for x in ("canvas2d", "gl", "tex", "bmp", "pics", "layers", "swf", "audio")}}
    return s


def step(tag, dump=True):
    """A reading at rest: garbage collected, the model, the pictures, and Chrome's own dump."""
    b.gc(); time.sleep(.4); b.gc()
    nsamp[0] = 0
    s = sample() or {}
    row = {"tag": tag, "t": round(time.time() - t0, 1), "model": s, "state": json.loads(b.js(STATE)), "picsTop": pics_last[2]}
    if dump:
        try:
            d = memdump(b)
            rend = max((v for k, v in d.items() if k.startswith("Renderer")), key=lambda v: v["pmf"], default={"pmf": 0, "alloc": {}})
            gpu = next((v for k, v in d.items() if k.startswith("GPU")), {"pmf": 0, "alloc": {}})
            top = lambda A, n: sorted(((round(v / MB, 1), k) for k, v in A.items() if not k.startswith(("tracing", "global"))), reverse=True)[:n]
            row["chrome"] = {"renderer": round(rend["pmf"] / MB), "gpu": round(gpu["pmf"] / MB), "rendererTop": top(rend["alloc"], 12), "gpuTop": top(gpu["alloc"], 6)}
        except Exception as e:
            row["chrome"] = {"err": str(e)[:200]}
    last = os_samples[-1] if os_samples else (0, 0, 0, "")
    row["os"] = {"renderer": round(last[1]), "gpu": round(last[2])}
    res["steps"].append(row)
    m, c, o = row["model"], row.get("chrome", {}), row["os"]
    print(f"\n== {tag}  (t {row['t']} s)", flush=True)
    if m:
        print(f"   model {m['model']} MB (+ sound {m['audio']} = {m['modelAudio']}):  canvases {m['canvas2d']} ({m['n2d']})  gl {m['gl']}  textures {m['tex']}  bitmaps {m['bmp']}"
              f"  pictures shown {m['pics']} (held, not shown {m['picsHeld']})  layers {m['layers']} ({m['nLayers']})  soft filters {m['swf']}  | heap {m['heap']}  animations {m['anims']}")
        print("   top layers:", m["topLayers"])
    print(f"   chrome: renderer {c.get('renderer')} + GPU {c.get('gpu')} = {(c.get('renderer') or 0) + (c.get('gpu') or 0)} MB footprint | OS private: renderer {o['renderer']} + GPU {o['gpu']} = {o['renderer'] + o['gpu']} MB")
    if c.get("rendererTop"):
        print("   renderer:", " | ".join(f"{k} {v}" for v, k in c["rendererTop"][:10]))
        print("   gpu:     ", " | ".join(f"{k} {v}" for v, k in c["gpuTop"][:5]))
    print("   state:", json.dumps(row["state"]), flush=True)
    if SHOTS:
        try:
            b.shot(os.path.join(SHOTS, tag.replace(" ", "_").replace(",", "") + ".png"))
        except Exception:
            pass
    return row


def watch(secs, until=None, press=False):
    """Sample the model for `secs` (or until `until` is true), pressing through the bonus's screens if asked."""
    t1 = time.time()
    while time.time() - t1 < secs:
        sample()
        if press:
            try:
                b.js(NEXT)
            except Exception:
                pass
        if until:
            try:
                if b.js(until):
                    return True
            except Exception:
                pass
        time.sleep(.25)
    return until is None


def touch(x, y):
    b.ws.call("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    b.ws.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])


def click(x, y):
    for t in ("mousePressed", "mouseReleased"):
        b.ws.call("Input.dispatchMouseEvent", type=t, x=x, y=y, button="left", clickCount=1)


def round_(name, how, secs=420):
    """One round on a fixed book, played out without skipping; `how` starts it."""
    mode, ev = BOOKS[name]
    mark[0] = name
    b.js(f"window.__force.push(['{mode}', {ev}]); 1")
    how()
    started = b.wait("state.playing", 8)
    done = watch(secs, "!state.playing", press=True) if started else False
    if started and not done:      # never leave a round hanging: hurry it to its end and say so
        t1 = time.time()
        while b.js("!!state.playing") and time.time() - t1 < 120:
            b.js(NEXT); b.js("state.skip = true; 1"); time.sleep(.4)
    watch(2.5)
    row = step(f"after {name} ({mode} book {ev})")
    row["played"] = {"started": bool(started), "toItsEnd": bool(done)}
    if not started:
        print("   !! the round did not start:", b.js("(() => { const n = document.getElementById('notice'); return n ? n.innerText : ''; })()"))
    return row


try:
    sid = f"pm{int(time.time())}"
    url = f"{BASE}/index.html?sessionID={sid}&rgs_url={BASE}&lang=en&device={'desktop' if DESKTOP else 'mobile'}{EXTRA}"
    b.open(url, .3)
    t0 = time.time()
    mark[0] = "load"
    watch(150, f"({INTRO_GONE}) && {FEATURES_UP}")
    watch(3)
    step("features screen (before any touch)")

    mark[0] = "first touch"
    r = json.loads(b.js("JSON.stringify(document.querySelector('.fhit').getBoundingClientRect())"))
    x, y = r["left"] + r["width"] / 2, r["top"] + r["height"] / 2
    (click if DESKTOP else touch)(x, y)
    time.sleep(.6)
    if b.js("document.body.classList.contains('features-up')"):
        b.js("document.querySelector('.fhit').click()")
    b.wait("!document.body.classList.contains('features-up') && typeof RGS !== 'undefined' && RGS.state.authenticated", 30)
    watch(12)                      # the sound decodes behind the first touch
    step("board (sound open)")

    spin = lambda: b.js("document.getElementById('spinBtn').click(); 1")
    if "spins" in STEPS:
        for name in ("win", "bigwin", "x167"):
            round_(name, spin)
    if "menu" in STEPS:
        mark[0] = "menu"
        b.js("document.getElementById('bonusBtn').click(); 1")
        watch(4)
        step("Bonus panel open")
        for _ in range(4):
            b.js("document.getElementById('bonusClose').click(); 1"); watch(1.4)
            b.js("document.getElementById('bonusBtn').click(); 1"); watch(1.8)
        step("Bonus panel opened 5 times")
        b.js("document.getElementById('bonusClose').click(); 1"); watch(1.2)
    if "ledger" in STEPS:
        mark[0] = "ledger"
        b.js("document.getElementById('menuBtn').click(); 1"); watch(2.5)
        step("the ledger open")
        for i in range(1, 9):
            b.js(f"Panels.Book.go({i} % Panels.Book.state.views); 1"); watch(1.0)
        step("the ledger, every page turned")
        b.js("(document.querySelector('#menuWrap .close, #menuClose, .bookclose') || document.getElementById('menuBtn')).click(); 1"); watch(1.5)
    for mode in ("chance", "fillup", "premium", "nitro", "midnight"):
        if mode not in STEPS:
            continue

        def buy(mode=mode):
            if b.js("document.getElementById('bonusWrap').hidden"):
                b.js("document.getElementById('bonusBtn').click(); 1"); watch(1.2)
            for _ in range(2):   # the card, then its CONFIRM
                b.js(f"document.querySelector('#bonusWrap .bc[data-mode=\"{mode}\"] .bcbtn').click(); 1"); time.sleep(.35)
                if b.js("state.playing"):
                    break
        round_(mode, buy)
        b.js("setActive(null); refreshBet(); if (!document.getElementById('bonusWrap').hidden) closeBonus(); 1"); watch(.8)
    if "jackpot" in STEPS:
        round_("jackpot", spin)
    mark[0] = "end"
    watch(4)
    step("end of the session, at rest")
    res["errors"] = b.js("window.__errs") or []
    res["console"] = [c for c in b.console() if not c.startswith("warning")][:20]
    urls, failed, got = {}, [], 0
    for m in b.ws.events:
        if m.get("method") == "Network.requestWillBeSent":
            urls[m["params"]["requestId"]] = m["params"]["request"]["url"]
        elif m.get("method") == "Network.loadingFailed" and not m["params"].get("canceled"):
            failed.append((urls.get(m["params"]["requestId"], "?").split("/", 3)[-1][:90], m["params"].get("errorText", "")))
        elif m.get("method") == "Network.loadingFinished":
            got += 1
    res["requests"] = {"finished": got, "failed": failed}
finally:
    try:
        ps.kill()
    except Exception:
        pass
    b.close()

# ---- the highest values seen during each step ----
os_peak = {}
for t, r, g, m in os_samples:
    if m not in os_peak or r + g > os_peak[m][0]:
        os_peak[m] = (round(r + g), round(r), round(g), t)
res["peaks"] = {"model": peak, "os": os_peak}
print("\n== highest seen during each step: model MB (its parts at that moment) | OS private bytes, renderer + GPU")
for m in peak:
    p, o = peak[m], os_peak.get(m, (0, 0, 0, 0))
    at = p.get("modelAt", {})
    print(f"   {m:12s} model {p.get('model', 0):6.1f} (+ sound {p.get('audio', 0):5.1f})  layers up to {p.get('layers', 0):6.1f}  textures {p.get('tex', 0):6.1f}  canvases {p.get('canvas2d', 0):5.1f}"
          f"  | OS {o[0]:5d} (renderer {o[1]}, GPU {o[2]})")
    if at.get("top"):
        print(f"                at the model's peak: {at['parts']}  layers: {at['top'][:4]}")
allm = max((p.get("model", 0) for p in peak.values()), default=0)
alla = max((p.get("modelAudio", 0) for p in peak.values()), default=0)
allo = max((v[0] for v in os_peak.values()), default=0)
res["overall"] = {"modelPeak": allm, "modelAudioPeak": alla, "osPeak": allo}
print(f"\n   overall: model peak {allm} MB, with sound {alla} MB; OS private peak {allo} MB over {len(os_samples)} samples")
print("   page errors:", json.dumps(res["errors"]))
print("   console errors:", json.dumps(res["console"][:8]))
print(f"   requests: {res.get('requests', {}).get('finished')} finished, {len(res.get('requests', {}).get('failed', []))} failed:", json.dumps(res.get("requests", {}).get("failed", [])[:12]))
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(res, fh)
sys.exit(1 if res["errors"] else 0)
