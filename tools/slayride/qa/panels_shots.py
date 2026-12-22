"""Stills of the secondary screens at the sizes reviewers use, on one contact sheet (or one file each with --each).

  python tools/slayride/qa/panels_shots.py OUT VIEW [VIEW ...] [--port 8917] [--sizes 1600x900,1200x675] [--mobile] [--social]
         [--currency USD] [--balance N] [--each] [--cols N] [--js FILE]
VIEW  book[:n]  the ledger, on its n-th view (0 first; "all" = every view)    menu  the stall    menu:armed / menu:on / menu:poor / menu:cap
      error     the "can't connect" tag      turn:p  a sheet held in the air at p (0..1)
      film:open|shut|turn|back|stall|stamp|haul|tag   a motion stepped by hand: its animations held at exact times (--at 0,40,80...), so a busy
                machine cannot hide a frame
      replay:MODE:EVENT[:lang]   the replay card (its own page load)
Also prints, for every still, what runs out of its box: text cut in a page, a price past its tag, a screen past the window."""
import base64, io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
def opt(k, d=None, flag=False):
    if k not in A: return False if flag else d
    i = A.index(k); A.pop(i); return True if flag else A.pop(i)
PORT = opt("--port", "8917"); SIZES = [tuple(int(v) for v in s.split("x")) for s in opt("--sizes", "1600x900").split(",")]
MOBILE, SOCIAL, EACH = opt("--mobile", flag=True), opt("--social", flag=True), opt("--each", flag=True)
CUR = opt("--currency", None); BAL = opt("--balance"); COLS = int(opt("--cols", "2")); JS = opt("--js"); AT = opt("--at")
os.environ["SLOT_MOCK"] = f"http://localhost:{PORT}"
sys.stdout.reconfigure(encoding="utf-8")
import cdp
from PIL import Image, ImageDraw
OUT, VIEWS = A[0], A[1:]; os.makedirs(OUT, exist_ok=True)
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
CHECK = r"""(() => { const out = [], W = innerWidth, H = innerHeight, vis = e => e && e.getClientRects().length;
  const w = document.querySelector('.infowrap:not([hidden])'); if (!w) return ['nothing open'];
  for (const p of w.querySelectorAll('.lg-half .lg-page')) { if (p.scrollHeight > p.clientHeight + 1) out.push('page ' + p.dataset.n + ' runs over by ' + (p.scrollHeight - p.clientHeight)); for (const e of p.querySelectorAll('td, .rs-row > span, .rs-facts > div, .rs-mode b')) if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline') out.push('cut: ' + e.textContent.trim().slice(0, 40)); }
  for (const p of w.querySelectorAll('.lg-half .lg-page:not(.rest)')) { const l = p.lastElementChild; if (l && l.matches('h4, h5, .rs-sym, .rs-sacks')) out.push('a heading alone at the foot of page ' + p.dataset.n); }
  for (const e of w.querySelectorAll('.bcprice, .bcbtn, .bcdesc, .bsstat, .gin, .gtag h3, .rpbox b, .rpbox span, .ibtn')) if (vis(e) && getComputedStyle(e).opacity > 0 && (e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 3)) out.push('over: ' + (e.className || e.id || e.tagName) + ' ' + e.textContent.trim().slice(0, 34) + ' ' + [e.scrollWidth, e.clientWidth, e.scrollHeight, e.clientHeight]);
  for (const e of w.querySelectorAll('button, .bcprice, .bsstat, .bcpaper, .lg-slot')) if (vis(e)) { const r = e.getBoundingClientRect(); if (r.width && (r.left < -1 || r.top < -1 || r.right > W + 1 || r.bottom > H + 1)) out.push('off screen: ' + (e.id || e.className) + ' ' + [r.left, r.top, r.right, r.bottom].map(Math.round)); }
  const small = new Set(); for (const e of w.querySelectorAll('p, td, span, b, small, em, h4, h5, h6, button')) if (vis(e) && e.textContent.trim() && !e.closest('.sr, .lg-measure')) { const f = parseFloat(getComputedStyle(e).fontSize) * (e.closest('.gtag') ? e.closest('.gtag').getBoundingClientRect().width / e.closest('.gtag').offsetWidth * (parseFloat(e.closest('.gin').style.zoom) || 1) : 1); if (f < 8.2) small.add(f.toFixed(1) + ' ' + (e.className || e.tagName)); }
  if (small.size) out.push('small type: ' + [...small].slice(0, 6).join(' | ')); return out; })()"""


def main():
    b = cdp.Browser(*SIZES[0]); ims = []
    def size(w, h):
        b.w, b.h = w, h
        b.ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2 if MOBILE else 1, mobile=MOBILE); time.sleep(.45)
    def snap(tag):
        im = Image.open(io.BytesIO(base64.b64decode(b.ws.call("Page.captureScreenshot", format="png")["data"]))).convert("RGB")
        note = b.js(CHECK) if not re.search(r" \d+ ms$", tag) else []; print(tag, "OK" if not note else json.dumps(note, ensure_ascii=False)); ims.append((tag, im))
        if EACH: im.save(os.path.join(OUT, tag.replace(":", "_").replace(" ", "_") + ".png"))
    try:
        if MOBILE:
            b.ws.call("Emulation.setUserAgentOverride", userAgent=IPHONE); b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        size(*SIZES[0]); up = False
        for v in VIEWS:
            if v.startswith("replay"):
                _, mode, ev, *lang = v.split(":"); up = False
                for w, h in SIZES:
                    size(w, h); b.open(cdp.replay_url(mode=mode, event=int(ev), social=SOCIAL, currency=CUR or "USD", extra=f"&lang={lang[0]}" if lang else ""), 1)
                    b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&!document.getElementById('replayWrap').hidden})()", 40); time.sleep(1); snap(f"{v} {w}x{h}")
                continue
            if not up:
                size(*SIZES[0]); b.open(cdp.game_url(social=SOCIAL, currency=CUR), 1)
                if not b.wait("!!document.querySelector('.features.up')", 60): raise RuntimeError("feature cards never came up")
                time.sleep(1); b.js("document.querySelector('.features').click()")
                if not b.wait("!document.querySelector('.features') && RGS.state.authenticated && !state.playing", 30): raise RuntimeError("the game never came up")
                if BAL: b.js(f"RGS.state.balance={BAL};setBalance({BAL});1")
                if JS: b.js(open(JS, encoding="utf-8").read())
                time.sleep(1.2); up = True
            k, _, arg = v.partition(":")
            if k in ("book", "turn"):
                b.js("document.getElementById('menuBtn').click();1"); time.sleep(1.4)
                for w, h in SIZES:
                    size(w, h); time.sleep(.25)
                    if k == "turn": b.js(f"Panels.Book.raise(1,Math.min(1,Panels.Book.state.views-1));Panels.Book.set({arg},.0);1"); time.sleep(.2); snap(f"{v} {w}x{h}"); b.js("Panels.Book.drop(false);1"); continue
                    n = b.js("Panels.Book.state.views"); which = range(n) if arg == "all" else [min(int(arg or 0), n - 1)]
                    for i in which:
                        b.js(f"Panels.Book.go({i});1"); time.sleep(.55); snap(f"book {i + 1}/{n} {w}x{h}")
                b.js("document.getElementById('infoClose').click();1"); time.sleep(.6)
            elif k == "menu":
                if arg == "poor": b.js("window.__bal=state.balance;state.balance=350*RGS.UNIT;1")
                if arg == "on": b.js("setActive('chance');1")
                if arg == "cap": b.js("window.__mb=RGS.modeMaxBet;RGS.modeMaxBet=m=>m==='base'?null:1;1")
                b.js("openBonus();1"); time.sleep(2)
                for w, h in SIZES:
                    size(w, h)
                    if arg == "armed": b.js("(()=>{bshopArmed=null;document.querySelector('.bc[data-mode=premium] .bcbtn').click()})();1"); time.sleep(.6)
                    snap(f"{v} {w}x{h}")
                b.js("closeBonus();1"); time.sleep(.6)
                if arg == "poor": b.js("state.balance=window.__bal;1")
                if arg == "on": b.js("setActive(null);1")
                if arg == "cap": b.js("RGS.modeMaxBet=window.__mb;1")
            elif k == "film":
                HOLD = "window.__an=document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest('.infowrap'));__an.forEach(a=>a.pause());__an.length"
                pre = {"open": "document.getElementById('menuBtn').click();1", "stall": "openBonus();1", "tag": "fatal('Can\\'t connect','<b>Could not connect to the game server.</b>');1"}.get(arg)
                if arg in ("shut", "turn", "back"): b.js("document.getElementById('menuBtn').click();1"); time.sleep(1.8)
                if arg in ("stamp", "haul"): b.js("openBonus();1"); time.sleep(2)
                if arg in ("open", "stall"): b.js("Promise.all([Panels.soon(Panels.Book.pictures(),9000),Panels.soon(Panels.Stall.pictures(),9000)]).then(()=>1)")
                if arg in ("turn", "back"):
                    if arg == "back": b.js("Panels.Book.go(2);1"); time.sleep(.6)
                    d = 1 if arg == "turn" else -1
                    b.js(f"Panels.Book.raise({d},Panels.Book.state.view+{d});1")
                    for t in [int(v) for v in (AT or "0,60,110,150,190,230,270,310,340").split(",")]:
                        u = min(1, t / 350); e = lambda q: q * q * (3 - 2 * q) * .62 + (1 - (1 - q) ** 2.3) * .38
                        p_ = e(u); v_ = (e(min(1, u + .02)) - e(max(0, u - .02))) / .04 * .6 if 0 < u < 1 else 0
                        b.js(f"Panels.Book.set({p_ if d > 0 else 1 - p_},{v_});1"); time.sleep(.12); snap(f"{arg} {t} ms")
                    b.js("Panels.Book.drop(true);document.getElementById('infoClose').click();1"); time.sleep(.8); continue
                run = pre or {"shut": "document.getElementById('infoClose').click();1", "stamp": "Panels.Stall.stampOn(document.querySelector('.bc[data-mode=premium]'));1", "haul": "closeBonus();1"}[arg]
                b.js(run.replace(";1", ";") + "new Promise(r=>requestAnimationFrame(()=>setTimeout(r,0))).then(()=>{" + HOLD.replace("window.__an=", "window.__an=").rsplit(";", 1)[0] + ";return __an.length})")
                for t in [int(v) for v in (AT or "0,60,120,180,240,300,360,420,480,540,600,700").split(",")]:
                    b.js(f"__an.forEach(a=>{{a.currentTime={t}}});1"); time.sleep(.12); snap(f"{arg} {t} ms")
                b.js("__an.forEach(a=>{try{a.finish()}catch(e){}});1"); time.sleep(.5)
                b.js("document.querySelectorAll('.infowrap').forEach(w=>w.hidden=true);document.body.classList.remove('menu-open');1")
            elif k == "error":
                b.js("fatal(T(\"Can't connect\"), `<b>${RGS_MESSAGE.ERR_IS||T('Could not connect to the game server.')}</b><br>`+T('Reopen the game from the lobby, or reload to try again.')+`<br><small class=\"errcode\">ERR_NET · ${T('no answer from the game server')}</small>`);1"); time.sleep(1)
                for w, h in SIZES: size(w, h); snap(f"error {w}x{h}")
                b.js("document.getElementById('errorWrap').hidden=true;1")
        print("errors", b.console()[:6])
    finally:
        b.close()
    if ims:
        tw = 1900 // COLS; rows = [ims[i:i + COLS] for i in range(0, len(ims), COLS)]; res = []
        for r in rows:
            q = [(t, im.resize((min(tw - 6, im.width), round(im.height * min(tw - 6, im.width) / im.width)), Image.LANCZOS)) for t, im in r]; res.append((q, max(i.height for _, i in q)))
        S = Image.new("RGB", (1900, sum(h + 18 for _, h in res)), (18, 18, 22)); d = ImageDraw.Draw(S); y = 0
        for q, h in res:
            for i, (t, im) in enumerate(q): S.paste(im, (i * tw, y + 16)); d.text((i * tw + 4, y + 2), t, fill=(255, 230, 90))
            y += h + 18
        S.save(os.path.join(OUT, "sheet.jpg"), quality=87); print(os.path.join(OUT, "sheet.jpg"), S.size)


main()
