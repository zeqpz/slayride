"""Santa's Sacks QA: the sack bar photographed in a headless browser (Playwright: Chromium, else the installed Edge)
while the real game plays. The mock RGS must be running on :8755.

    .venv/Scripts/python.exe tools/slayride/qa/sacks_shots.py OUT_DIR WxH [phone] [reduced] STEP [STEP ...]

    rest          the game at rest: the whole window and a close-up of the sack bar
    fill          sacks at four different fills (a few, half, full, stuffed): close-up
    toss          one coin tossed into each sack in turn: the window, mid-flight
    flight[:lvl]  one coin (default minor) followed through its whole flight - Santa's hold, flick and the coin going
                  straight up, over and down into the sack: Chrome's screencast of it (<size>_flight_cast.png, a
                  frame every ~90 ms) and its path (every screen refresh) drawn on a shot (<size>_flight_path.png)
    pick:<level>  the "?" sequence for mini | minor | major | grand: the pick, the top-up, the burst, the fresh sack
    spins:<n>     n real base spins through the spin button; prints the coins each one put in the sacks
    turbo:<n>     the same with rapid spins on
    info          Game Info's Santa's Sacks section, as text
    resume        a winning round left open on the server, then the game reloaded: the round resumes and must toss
                  no coin; the spin after it tosses again
    replay:<mode>:<id>   a round of the game's own books through Bet Replay (base:140 is a "?" on MINI); a shot every
                  1.5 s, then the coins it put in the sacks

"phone" opens it as a touch phone (device=mobile: the game's light tier, no Santa); "reduced" asks for reduced motion. Shots are OUT_DIR/<size>_<step>_<n>.png;
the page's console errors are printed at the end.
"""
import json, os, sys, time

from playwright.sync_api import sync_playwright

URL = "http://localhost:8755/index.html?sessionID=qa{n}&rgs_url=http://localhost:8755&lang=en&device={device}"
SLEEP = "new Promise(r => setTimeout(r, %d))"


def main():
    out, size = os.path.abspath(sys.argv[1]), sys.argv[2]
    steps = sys.argv[3:]
    phone, reduced = "phone" in steps, "reduced" in steps
    steps = [s for s in steps if s not in ("phone", "reduced")]
    w, h = (int(v) for v in size.split("x"))
    os.makedirs(out, exist_ok=True)
    errs, n = [], [0]
    with sync_playwright() as p:
        try:
            br = p.chromium.launch(headless=True)
        except Exception:
            br = p.chromium.launch(headless=True, channel="msedge")
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 700 else 1,
                             has_touch=phone, is_mobile=phone, reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        up = [False]

        def boot():                                  # the game itself, past its opening cards (replays load their own page)
            if up[0]:
                return
            up[0] = True
            pg.goto(URL.format(n=int(time.time()) % 100000, device="mobile" if phone else "desktop"), wait_until="commit", timeout=60000)
            pg.wait_for_selector(".features.up", timeout=90000)
            time.sleep(1.0)
            box = pg.locator(".features .fcont .fhit").bounding_box()   # (it pulses: never "stable" for a locator click)
            pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            pg.wait_for_function("!document.querySelector('.features') && typeof state !== 'undefined' && !!document.querySelector('.cell')", timeout=60000)
            time.sleep(4.5)

        def shot(step, close=False, pad=.35):
            path = os.path.join(out, f"{size}{'p' if phone else ''}_{step}_{n[0]}.png"); n[0] += 1
            if close:                                # the sacks and their nameplates (they ride on the board's top)
                r = pg.evaluate("""(() => { const rs = [...document.querySelectorAll('#jpBar .sk, #jpBar .sktag')].map(e => e.getBoundingClientRect());
                  const l = Math.min(...rs.map(r => r.left)), t = Math.min(...rs.map(r => r.top));
                  return [l, t, Math.max(...rs.map(r => r.right)) - l, Math.max(...rs.map(r => r.bottom)) - t]; })()""")
                x0, y0 = max(0, r[0] - r[2] * pad), max(0, r[1] - r[3] * pad)
                x1, y1 = min(w, r[0] + r[2] * (1 + pad)), min(h, r[1] + r[3] * (1 + pad))
                pg.screenshot(path=path, clip={"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}, scale="css" if w >= 700 else "device")
            else:
                pg.screenshot(path=path)
            return path

        for step in steps:
            name, _, arg = step.partition(":")
            if name == "replay":
                mode, _, book = arg.partition(":")
                up[0] = False
                pg.goto(f"http://localhost:8755/index.html?replay=true&game=slayride&version=1&mode={mode}&event={book}&amount=1000000"
                        f"&rgs_url=http://localhost:8755&lang=en&device={'mobile' if phone else 'desktop'}", wait_until="commit", timeout=60000)
                pg.wait_for_selector("#replayPlay[data-phase=ready]", timeout=120000)
                time.sleep(1.5)
                pg.evaluate("""(() => { window.__seen = { toss: 0, shove: 0, air: 0, peak: {} };
                    if (window.Yeti) { const o = Yeti.react; Yeti.react = function (n) { const r = o.apply(this, arguments); if (r && window.__seen[n] !== undefined) window.__seen[n]++; return r; }; }   // (no Santa on a phone)
                    setInterval(() => { window.__seen.air = Math.max(window.__seen.air, document.querySelectorAll('.skcoin').length);
                      const c = Sacks.count(); for (const l in c) window.__seen.peak[l] = Math.max(window.__seen.peak[l] || 0, c[l]); }, 50); })()""")
                pg.evaluate("document.getElementById('replayPlay').click()")
                t0, late = time.time(), 45.0
                while time.time() - t0 < float(os.environ.get("CAP", "400")) and pg.evaluate("document.getElementById('replayPlay').dataset.phase") == "playing":
                    if pg.evaluate("!!document.querySelector('.bcont')"):      # a bonus card waits for the player
                        time.sleep(1.2)
                        pg.keyboard.press("Space")
                    elif pg.evaluate("!!document.querySelector('.totalwin .twcont')"):   # so does the TOTAL WIN screen
                        time.sleep(2.5)
                        print("  .. total win screen:", pg.evaluate("JSON.stringify(Sacks.count())"), flush=True)
                        pg.mouse.click(w / 2, h / 2)
                        time.sleep(1.0)
                    if time.time() - t0 < 45 or pg.evaluate("!!document.querySelector('.skburst, .sk.lit, .sk.won')"):
                        shot(f"replay_{mode}_{book}", close=bool(pg.evaluate("!!document.querySelector('.skburst, .sk.lit, .sk.won')")))
                    elif time.time() - t0 > late:    # a long round (a bonus): one look every 25 s
                        late = time.time() - t0 + 25
                        shot(f"replay_{mode}_{book}")
                        print(f"  .. {time.time() - t0:.0f}s", pg.evaluate("JSON.stringify({ count: Sacks.count(), bonus: !!state.bonus, ticker: $('ticker').textContent.slice(0, 60) })"), flush=True)
                    time.sleep(1.5)
                took = time.time() - t0
                time.sleep(1.8)                      # (the last coins are still in the air when a short round ends)
                print(f"replay {mode}:{book}:", pg.evaluate("""JSON.stringify({ phase: $('replayPlay').dataset.phase, count: Sacks.count(), seen: window.__seen,
                    types: [...new Set(state.evs.map(e => e.type))].filter(t => /jackpot|collect|enterBonus|freeSpinTrigger/.test(t)),
                    win: $('rpWin').textContent, left: document.querySelectorAll('.skcoin, .skburst').length })"""), f"{took:.0f}s")
                continue
            if name == "resume":
                sid = f"qares{int(time.time()) % 100000}"
                url = f"http://localhost:8755/index.html?sessionID={sid}&rgs_url=http://localhost:8755&lang=en&device={'mobile' if phone else 'desktop'}"

                def enter():
                    pg.goto(url, wait_until="commit", timeout=60000)
                    pg.wait_for_selector(".features.up", timeout=90000)
                    time.sleep(1.0)
                    box = pg.locator(".features .fcont .fhit").bounding_box()
                    pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                    pg.wait_for_function("!document.querySelector('.features') && typeof state !== 'undefined' && !!document.querySelector('.cell')", timeout=60000)
                enter()
                time.sleep(4)
                left = pg.evaluate("""(async () => { for (let i = 0; i < 60; i++) {
                      const r = await fetch('http://localhost:8755/wallet/play', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ sessionID: '%s', amount: 1000000, mode: 'base' }) }).then(r => r.json());
                      if (r.round && r.round.active) return JSON.stringify({ tries: i + 1, mult: r.round.payoutMultiplier,
                        steps: r.round.state.filter(e => e.type === 'winInfo' && e.wins && e.wins.length).length,
                        bonus: r.round.state.some(e => e.type === 'enterBonus') });
                    } return 'none'; })()""" % sid)
                print("resume: left open on the server:", left)
                up[0] = False
                enter()                              # the same session again: its open round resumes
                time.sleep(2)
                seen = pg.evaluate("JSON.stringify({ resumed: state.resumed, playing: state.playing })")
                pg.wait_for_function("!state.playing", timeout=240000)
                time.sleep(2)
                print("resume: while it resumed", seen, "after:", pg.evaluate("JSON.stringify({ count: Sacks.count(), resumed: state.resumed, win: $('roundWin').textContent })"))
                for i in range(6):                   # and ordinary spins after it toss again
                    pg.click("#spinBtn")
                    time.sleep(.4)
                    pg.wait_for_function("!state.playing", timeout=180000)
                    time.sleep(1.5)
                print("resume: after six more spins", pg.evaluate("JSON.stringify(Sacks.count())"))
                up[0] = True
                continue
            boot()
            if name == "rest":
                shot("rest"); shot("rest", True)
                print("layout:", pg.evaluate("""(() => { const R = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); };
                    return JSON.stringify({ rail: document.documentElement.classList.contains('railside'), mob: !!window.MOBILE,
                      fit: getComputedStyle(document.documentElement).getPropertyValue('--fit'), bar: R($('jpBar')), board: R($('board')),
                      sack: R(document.querySelector('#jpBar .sk.mini .skart')), tag: R(document.querySelector('#jpBar .sktag.mini')) }); })()"""))
            elif name == "fill":
                pg.evaluate("""(async () => { const want = { mini: 2, minor: 13, major: 28, max: 20 }, c = Sacks.count();
                    const was = $('turbo').checked; $('turbo').checked = true;
                    for (const l of JP_LEVELS) for (let i = c[l]; i < want[l]; i++) Sacks.toss(l);
                    $('turbo').checked = was; await %s; })()""" % (SLEEP % 600))
                shot("fill", True)
                print("fill:", pg.evaluate("JSON.stringify({ count: Sacks.count(), look: JP_LEVELS.map(l => Sacks.look(l)), aria: [...document.querySelectorAll('#jpBar .sk')].map(e => e.getAttribute('aria-label')) })"))
            elif name == "toss":
                for lvl, wait in (("mini", 560), ("minor", 700), ("major", 820), ("max", 940)):
                    pg.evaluate("(async () => { window.__tossed = Sacks.toss('%s', { cell: cellEls[5][3] }); await %s; })()" % (lvl, SLEEP % wait))
                    shot("toss")
                    time.sleep(1.4)
                print("toss:", pg.evaluate("JSON.stringify({ santa: window.__tossed, count: Sacks.count(), coinsLeft: document.querySelectorAll('.skcoin').length })"))
            elif name == "flight":
                lvl = arg or "minor"
                # a screenshot of this page takes long enough that stills land late: the flight is filmed by Chrome's own
                # screencast instead (CDP, every frame it paints, timestamped), and a contact sheet made of it
                cast = []
                cdp = ctx.new_cdp_session(pg)
                def on_frame(e):
                    cast.append((e["metadata"]["timestamp"], e["data"]))
                    try:
                        cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
                    except Exception:
                        pass
                cdp.on("Page.screencastFrame", on_frame)
                cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 80, "everyNthFrame": 1})
                pg.wait_for_timeout(300)
                t0 = time.monotonic()
                tw = time.time()
                pg.evaluate("""(() => { window.__path = []; window.__hand = null; const t0 = performance.now();
                  window.__tossed = Sacks.toss('%s', { cell: cellEls[5][3] });
                  const f = () => {
                    const t = performance.now() - t0, c = document.querySelector('.skcoin');
                    if (c && c.style.visibility !== 'hidden') {
                      const m = /translate3d\\(([-\\d.]+)px,\\s*([-\\d.]+)px/.exec(c.style.transform);
                      if (m) __path.push([Math.round(t), +m[1], +m[2]]);
                    }
                    if (!__hand && t > 330 && window.Yeti && Yeti.clientPoint) __hand = Yeti.clientPoint('toss');
                    if (t < 2200) requestAnimationFrame(f);
                  };
                  requestAnimationFrame(f); })()""" % lvl)
                pg.wait_for_timeout(2400)              # (Playwright's wait: the screencast's frames come in meanwhile)
                cdp.send("Page.stopScreencast")
                import base64, io
                from PIL import Image
                frames = [(t - tw, Image.open(io.BytesIO(base64.b64decode(d))).convert("RGB")) for t, d in cast]
                frames = [f for f in frames if -.05 <= f[0] <= 1.6]
                if frames:                          # a contact sheet: about every 90 ms, each frame's time on it
                    pick, last = [], -1
                    for t, im in frames:
                        if t - last >= .09:
                            pick.append((t, im)); last = t
                    pick = pick[:18]
                    cw = 480; chh = round(cw * h / w)
                    sheet = Image.new("RGB", (cw * 6, chh * ((len(pick) + 5) // 6)))
                    from PIL import ImageDraw
                    for i, (t, im) in enumerate(pick):
                        tile = im.resize((cw, chh))
                        ImageDraw.Draw(tile).text((6, 4), "%d ms" % round(t * 1000), fill=(255, 255, 0))
                        sheet.paste(tile, ((i % 6) * cw, (i // 6) * chh))
                    sheet.save(os.path.join(out, f"{size}{'p' if phone else ''}_flight_cast.png"))
                    for t, im in pick:
                        im.save(os.path.join(out, f"{size}{'p' if phone else ''}_flight_{round(t * 1000):04d}ms.jpg"), quality=88)
                print("flight: screencast frames", len(cast), "in the window", len(frames))
                info = json.loads(pg.evaluate("JSON.stringify({ santa: window.__tossed, hand: window.__hand, path: window.__path, count: Sacks.count() })"))
                bg = shot("flight")
                from PIL import Image, ImageDraw
                im = Image.open(bg).convert("RGB")
                k = im.width / w
                d = ImageDraw.Draw(im)
                pts = [(x * k, y * k) for _, x, y in info["path"]]
                if len(pts) > 1:
                    d.line(pts, fill=(255, 230, 40), width=max(2, int(3 * k)))
                    for i, (x, y) in enumerate(pts[::6]):
                        d.ellipse((x - 3 * k, y - 3 * k, x + 3 * k, y + 3 * k), outline=(20, 20, 20), fill=(255, 230, 40))
                if info["hand"]:
                    hx, hy = info["hand"]["x"] * k, info["hand"]["y"] * k
                    d.ellipse((hx - 7 * k, hy - 7 * k, hx + 7 * k, hy + 7 * k), outline=(0, 255, 255), width=max(2, int(3 * k)))
                im.save(os.path.join(out, f"{size}{'p' if phone else ''}_flight_path.png"))
                p0, p1 = (info["path"][0], info["path"][-1]) if info["path"] else (None, None)
                top = min(info["path"], key=lambda q: q[2]) if info["path"] else None
                print("flight:", json.dumps({"santa": info["santa"], "hand": info["hand"], "first": p0, "apex": top, "last": p1,
                                              "frames": len(info["path"]), "count": info["count"]}))
            elif name == "pick":
                amount = {"mini": 1000, "minor": 5000, "major": 25000, "grand": 250000, "max": 250000}[arg]
                pg.evaluate("""(() => { window.__jp = 'running'; window.__t0 = performance.now(); state.jpCell = cellEls[3][2];
                    handlers.jackpotWin({ level: '%s', amount: %d }).then(() => { window.__jp = 'done ' + Math.round(performance.now() - window.__t0); },
                      e => { window.__jp = 'error ' + (e && e.stack || e); }); })()""" % (arg, amount))
                t0 = time.time()
                k = 0
                while time.time() - t0 < 16 and pg.evaluate("window.__jp") == "running":
                    burst = pg.evaluate("!!document.querySelector('.skburst')")
                    shot("pick_" + arg, close=(k % 3 != 2))
                    k += 1
                    time.sleep(.12 if burst else .55)
                time.sleep(.7)
                shot("pick_" + arg, True)
                print("pick:", arg, pg.evaluate("JSON.stringify({ jp: window.__jp, count: Sacks.count(), won: state.jpWon, ticker: $('ticker').textContent, coinsLeft: document.querySelectorAll('.skcoin, .skburst').length })"))
            elif name in ("spins", "turbo"):
                if name == "turbo":
                    pg.evaluate("(() => { if (!$('turbo').checked) $('rapidBtn').click(); })()")
                pg.evaluate("""(() => { window.__log = []; const types = handlers; const wrap = (k, f) => { const o = types[k]; types[k] = function (ev) { f(ev); return o.apply(this, arguments); }; };
                    window.__cur = null;
                    wrap('reveal', ev => { if (window.__cur) { const sc = { BS: 0, DS: 0 }; ev.board.forEach(c => c.slice(1, 6).forEach(s => { if (sc[s.name] !== undefined) sc[s.name]++; })); window.__cur.first.push(sc); } });
                    wrap('winInfo', ev => { if (window.__cur && ev.wins.length) window.__cur.steps++; });
                    wrap('tumbleBoard', ev => { if (window.__cur) (ev.newSymbols || []).forEach(c => c.slice(1).forEach(s => { if (s.name === 'BS') window.__cur.tfs++; if (s.name === 'DS') window.__cur.txfs++; })); });
                    wrap('jackpotWin', ev => { if (window.__cur) window.__cur.jp = ev.level; });
                    wrap('enterBonus', ev => { if (window.__cur) window.__cur.bonus = ev.reason; }); })()""")
                for i in range(int(arg or 5)):
                    pg.evaluate("(() => { window.__cur = { first: [], steps: 0, tfs: 0, txfs: 0, before: Sacks.count() }; })()")
                    pg.click("#spinBtn")
                    time.sleep(.4)
                    pg.wait_for_function("!state.playing", timeout=180000)
                    time.sleep(1.3)
                    r = json.loads(pg.evaluate("""JSON.stringify(Object.assign(window.__cur, { after: Sacks.count(), mult: (state.roundPayout || 0) / Math.max(1, bet()),
                        end: (() => { const c = { BS: 0, DS: 0 }; for (const col of shownSym) for (const s of col) if (s && c[s.name] !== undefined) c[s.name]++; return c; })() }))"""))
                    got = {l: r["after"][l] - r["before"][l] for l in r["after"]}
                    # scatters are never cleared, so the ones on the board when a spin ends are the coins MINOR and MAJOR are owed
                    ok = bool(r.get("bonus")) or (got["minor"] == r["end"]["BS"] and got["major"] == r["end"]["DS"])
                    print(f"{name} {i}: {'ok ' if ok else 'MISMATCH '}steps {r['steps']} scatters on the board at the end {r['end']} x{r['mult']:.2f}"
                          f"{' JP ' + r['jp'] if r.get('jp') else ''}{' BONUS ' + r['bonus'] if r.get('bonus') else ''} -> coins {got}")
                shot(name); shot(name, True)
            elif name == "info":
                print(pg.evaluate("""(() => { const s = RULES.render({ bet: 1000000, fmt: v => String(v), social: false, modeCost: {} });
                    const d = document.createElement('div'); d.innerHTML = s; const h = [...d.querySelectorAll('h4')].find(x => /Sacks/.test(x.textContent));
                    return h ? h.parentElement.innerText || h.parentElement.textContent : 'no Santa\\'s Sacks section'; })()"""))
        print("console errors:", errs[:12])
        br.close()


if __name__ == "__main__":
    main()
