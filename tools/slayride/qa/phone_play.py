"""High Peaks on a phone profile, PLAYED BY TOUCH: the phone tier is on, nothing of the desktop scene is running, the
music streams, and the game takes a finger through spins, a big win, the Bonus panel and every bought mode.

    python tools/highpeaks/qa/phone_play.py [--base http://localhost:8755] [--shots DIR] [--landscape] [--modes chance,fillup,...]

Headless Chrome as an iPhone 12 (390 x 664 window on a 390 x 844 screen at 3 px per px, touch, Safari's user agent,
device=mobile). Every press is a real touch at the element's place on screen (CDP Input.dispatchTouchEvent), and before
each one the page is asked what a finger there would hit (elementFromPoint, which honours pointer-events): a script's
element.click() goes through a bar that has stopped taking touches, a finger does not.

Checks (exit code 1 if any fails):
  tier     window.MOBILE, html.mob; no #layers / #skyfx / #scenefx, no yeti canvas, no scene script loaded; nothing
           animating at idle; one WebGL canvas (the board's)
  music    one <audio> element streams the cue (playing, its clock moving), no cue decoded; the cue follows the game
           (base -> menu -> base; intro / bonus / total through a bonus)
  sound    the effects are mono at 32 kHz
  play     a spin, a big win (its win screen), then the bar still takes a touch; the Bonus panel opens and closes by
           touch; each mode is bought by touch (card, CONFIRM) on a fixed book and plays to its end without skipping
  clips    every symbol's win and exit clip is held (smaller than the desktop's), no idle clip is; of the win / exit
           clips the game asked for, how many played and how many fell back
  errors   no page error, no console error, no failed request
"""
import json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
a = sys.argv[1:]
opt = lambda k, d: a[a.index(k) + 1] if k in a else d
BASE = opt("--base", "http://localhost:8755")
SHOTS = opt("--shots", "")
LAND = "--landscape" in a
MODES = [m for m in opt("--modes", "chance,fillup,premium,nitro,midnight").split(",") if m]
os.environ.setdefault("SLOT_MOCK", BASE)
os.environ.setdefault("SLOT_FRONTEND", os.path.join(ROOT, "frontend"))
sys.path.insert(0, os.path.join(os.path.expanduser("~"), "Documents", "workflow", "tools", "memprobe"))
from memlib import Browser, IPHONE_UA, FORCE, INTRO_GONE, FEATURES_UP  # noqa: E402

BOOKS = {"win": ("base", 61), "bigwin": ("base", 204), "chance": ("chance", 58), "fillup": ("fillup", 74),
         "premium": ("premium", 52), "nitro": ("nitro", 1814), "midnight": ("midnight", 95)}
PRE = """
window.__errs = [];
addEventListener('error', e => window.__errs.push(String(e.message) + ' @' + String(e.filename || '').split('/').pop() + ':' + e.lineno));
addEventListener('unhandledrejection', e => window.__errs.push('rej: ' + String(e.reason && (e.reason.stack || e.reason.message) || e.reason).slice(0, 300)));
// the clips asked for and played (rigPlay is a global function of the page's script: wrapped once it exists)
window.__clips = { hit: [0, 0], burn: [0, 0], why: { nosheet: 0, loading: 0 }, peakHeld: 0, log: [] };
addEventListener('DOMContentLoaded', () => { const t = setInterval(() => {
  if (typeof window.rigPlay !== 'function' || window.rigPlay.__w) return;
  clearInterval(t);
  const real = window.rigPlay;
  window.rigPlay = function (cell, clip, o) {
    const k = clip === 'win' || clip === 'multi' ? 'hit' : clip;
    // only a cell holding a rigged symbol that has this clip counts as asked (FILL UP's value cells have no rig)
    let el = null, had = null;
    try { el = cell && cell.ico ? cell.ico.querySelector('.rig') : null; had = el && el._m.clips[k] ? SYMF.sheets.get(el._name + '_' + k) : null; } catch (e) {}
    const counts = !!(el && el._m.clips[k] && window.__clips[k]);
    const r = real.apply(this, arguments);
    if (counts) {
      window.__clips[k][0]++;
      if (r) window.__clips[k][1]++;
      else { const why = !had ? 'nosheet' : 'loading'; window.__clips.why[why]++; if (window.__clips.log.length < 40) window.__clips.log.push(el._name + '_' + k + ':' + why + '@' + Math.round(performance.now())); }
    }
    try { let n = 0; for (const [key, s] of SYMF.sheets) if (s.atlas && !/_land$/.test(key)) n++; if (n > window.__clips.peakHeld) window.__clips.peakHeld = n; } catch (e) {}
    return r;
  };
  window.rigPlay.__w = 1;
}, 50); });
"""
NEXT = ("(() => { const e = document.querySelector('.bonusintro.up, .totalwin .twcont'); if (e && getComputedStyle(e).opacity > .5) "
        "{ const t = document.querySelector('.bonusintro') || document.querySelector('.totalwin'); const r = t.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * .5]; } return null; })()")
fails, notes = [], []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


W, H, SW, SH = (664, 390, 844, 390) if LAND else (390, 664, 390, 844)
b = Browser(W, H, 3, ua=IPHONE_UA, mobile=True)
b.ws.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=3, mobile=True, screenWidth=SW, screenHeight=SH)
b.ws.call("Page.addScriptToEvaluateOnNewDocument", source=PRE + FORCE)
b.ws.call("Network.enable")
nshot = [0]


def shot(tag):
    if SHOTS:
        nshot[0] += 1
        try:
            b.shot(os.path.join(SHOTS, f"{nshot[0]:02d}_{tag}.png"))
        except Exception:
            pass


def touch_at(x, y):
    b.ws.call("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    time.sleep(.06)
    b.ws.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])


def tap(sel, name=None, must=True):
    """A finger on `sel`: where it is, what a finger there hits, then the touch. Returns whether it would land on it."""
    r = b.js("(() => { const e = document.querySelector(%s); if (!e) return null; const r = e.getBoundingClientRect(); if (!r.width || !r.height) return null;"
             " const x = r.left + r.width / 2, y = r.top + r.height / 2, hit = document.elementFromPoint(x, y);"
             " return { x, y, on: !!hit && (hit === e || e.contains(hit) || hit.contains(e) && hit.closest('button') === e.closest('button')), hit: hit ? (hit.id ? '#' + hit.id : hit.tagName.toLowerCase() + '.' + String(hit.className).split(' ')[0]) : 'nothing' }; })()" % json.dumps(sel))
    if not r:
        if must:
            check(f"touch {name or sel}: it is on screen", False, "not found or no box")
        return False
    if must:
        check(f"a finger on {name or sel} lands on it", r["on"], "" if r["on"] else "it would hit " + r["hit"])
    touch_at(r["x"], r["y"])
    return r["on"]


def press_through(secs=420):
    """Play the round out: a touch on the bonus intro and the total-win screen when they ask for one. No skipping."""
    t1 = time.time()
    while time.time() - t1 < secs:
        if not b.js("!!state.playing"):
            return True
        p = b.js(NEXT)
        if p:
            touch_at(p[0], p[1])
        time.sleep(.4)
    # never leave it hanging
    t1 = time.time()
    while b.js("!!state.playing") and time.time() - t1 < 90:
        b.js("state.skip = true; 1"); p = b.js(NEXT)
        if p:
            touch_at(p[0], p[1])
        time.sleep(.4)
    return False


def music():
    return b.js("(() => { const e = stream.el; return { el: !!e, name: stream.name, paused: e ? e.paused : null, t: e ? +e.currentTime.toFixed(2) : 0, src: e ? e.currentSrc.split('/').pop() : '',"
                " decoded: Object.keys(musicTrack).length, raw: Object.keys(musicRaw).length, want: music.want, gain: stream.g ? +stream.g.gain.value.toFixed(3) : 0 }; })()")


try:
    b.open(f"{BASE}/index.html?sessionID=pp{int(time.time())}&rgs_url={BASE}&lang=en&device=mobile", .3)
    if not b.wait(f"({INTRO_GONE}) && {FEATURES_UP}", 150):
        raise RuntimeError("the features screen never came up")
    time.sleep(1.2)
    shot("features")
    print("Phone profile:", b.js("innerWidth + 'x' + innerHeight + ' @' + devicePixelRatio"), "landscape" if LAND else "portrait")
    tap(".fhit", "CLICK TO PLAY")
    ok = b.wait("!document.body.classList.contains('features-up') && typeof RGS !== 'undefined' && RGS.state.authenticated", 30)
    check("the features screen closes on a touch", ok)
    time.sleep(3.0)
    b.wait("!document.getAnimations().some(x => x.playState === 'running')", 8)   # (warm.js shows the effects once, unseen, in the first seconds)
    shot("board")

    # ---------------------------------------------------------------- the tier
    t = b.js("({ mob: !!window.MOBILE, cls: document.documentElement.className, layers: !!document.getElementById('layers') && document.getElementById('layers').isConnected, sky: !!document.getElementById('skyfx'),"
             " scenefx: !!document.getElementById('scenefx'), yeti: !!window.Yeti, charrig: !!window.CharRig, skyjs: !!window.SkyFX, scenejs: !!window.SceneFX,"
             " gl: [...document.querySelectorAll('canvas')].filter(c => { try { return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) { return false; } }).length,"
             " canvases: [...document.querySelectorAll('canvas')].map(c => (c.id || c.className) + ' ' + c.width + 'x' + c.height),"
             " running: document.getAnimations().filter(x => x.playState === 'running').map(x => (x.animationName || 'web') + ' on ' + (x.effect.target ? (x.effect.target.id || x.effect.target.className) : '?')),"
             " stage: getComputedStyle(document.querySelector('.stage')).transform, wall: getComputedStyle(document.getElementById('bgwall')).transform, wallPos: getComputedStyle(document.getElementById('bgwall')).position,"
             " front: document.querySelectorAll('.lyfront').length })")
    print("  ", json.dumps(t))
    check("the phone tier is on (window.MOBILE, html.mob)", t["mob"] and "mob" in t["cls"])
    # (since the rework a phone has one light layer of snow, at 1 px per px, over a flat picture with its bushes painted in)
    sc = [c for c in t["canvases"] if c.startswith("sc")]
    check("no living scene but one light layer of snow at 1x: no planes, sky or scene canvas, no rig",
          not (t["layers"] or t["sky"] or t["scenefx"] or t["yeti"] or t["charrig"] or t["skyjs"]) and len(sc) <= 1 and all(c.startswith("scthin") and int(c.split()[1].split("x")[0]) <= 900 for c in sc), str(sc))
    check("the stage and the wall are flat (no transform), the wall not fixed", t["stage"] == "none" and t["wall"] == "none" and t["wallPos"] != "fixed", f"{t['stage']} / {t['wall']} / {t['wallPos']}")
    check("nothing animates at idle", len(t["running"]) == 0, "; ".join(t["running"][:6]))
    check("the corner pieces are in the picture, none loose over it", t["front"] == 0, str(t["front"]))

    # ---------------------------------------------------------------- music and sound
    m0 = music(); time.sleep(2.2); m1 = music()
    print("  ", json.dumps(m1))
    check("the music streams through one <audio> element, playing", m1["el"] and m1["paused"] is False and m1["t"] > m0["t"], f"{m0['t']} -> {m1['t']} s, paused {m1['paused']}")
    check("it is the base game's cue", m1["name"] == "base", str(m1["name"]))
    check("no music is decoded or held as bytes", m1["decoded"] == 0 and m1["raw"] == 0, f"decoded {m1['decoded']}, raw {m1['raw']}")
    b.wait("Object.keys(sfxBuf).length >= Object.keys(SFX).length - 2", 60)
    s = b.js("(() => { const seen = new Set(); let mb = 0, ch = new Set(), sr = new Set(); for (const x of Object.values(sfxBuf)) if (x && !seen.has(x)) { seen.add(x); mb += x.length * x.numberOfChannels * 4; ch.add(x.numberOfChannels); sr.add(x.sampleRate); }"
             " return { names: Object.keys(sfxBuf).length, of: Object.keys(SFX).length, buffers: seen.size, mb: +(mb / 1e6).toFixed(1), ch: [...ch], sr: [...sr], ctx: actx.sampleRate, state: actx.state, rawLeft: Object.keys(sfxRaw).length }; })()")
    print("  ", json.dumps(s))
    check("every effect is decoded, mono, at 32 kHz", s["names"] >= s["of"] - 2 and s["ch"] == [1] and s["sr"] == [32000] and s["ctx"] == 32000, f"{s['names']}/{s['of']}, channels {s['ch']}, rates {s['sr']}")
    check("the effects' file bytes are let go", s["rawLeft"] <= 2, str(s["rawLeft"]))

    # ---------------------------------------------------------------- a spin, a big win, and the bar after it
    b.js("window.__force.push(['base', 61]); 1")
    tap("#spinBtn", "the spin button")
    check("a touch on the spin button starts a round", b.wait("state.playing", 5))
    time.sleep(2.5); shot("spin")
    check("the round plays to its end", press_through(120))
    b.js("window.__force.push(['base', 204]); 1")
    tap("#spinBtn", "the spin button")
    check("a second spin starts (a 34.8x round: its win screen shows)", b.wait("state.playing", 5))
    seen_tw = b.wait("!!document.querySelector('.totalwin')", 90)
    time.sleep(1.5); shot("bigwin")
    check("the big win screen shows", seen_tw)
    check("the big win round plays to its end", press_through(200))
    time.sleep(1.0)
    bar = b.js("(() => { const e = document.querySelector('.bottom'), c = getComputedStyle(e); return { cls: e.className, pe: c.pointerEvents, vis: c.visibility }; })()")
    check("the bar is back and takes touches (no .away / .back left on it)", "away" not in bar["cls"] and "back" not in bar["cls"] and bar["pe"] != "none" and bar["vis"] == "visible", json.dumps(bar))
    shot("after_bigwin")
    c0 = b.js("window.__clips")
    print("   base game so far - win clips: asked", c0["hit"][0], "played", c0["hit"][1], "| exit clips: asked", c0["burn"][0], "played", c0["burn"][1], "|", json.dumps(c0["why"]), c0["log"][:10])

    # ---------------------------------------------------------------- the Bonus panel
    tap("#bonusBtn", "the Bonus button")
    opened = b.wait("!document.getElementById('bonusWrap').hidden", 5)
    check("the Bonus panel opens on a touch", opened)
    time.sleep(1.6); shot("menu")
    mm = music()
    check("the music moves to the menu's cue, still streamed", mm["name"] == "menu" and mm["paused"] is False and mm["decoded"] == 0, json.dumps(mm))
    cards = b.js("[...document.querySelectorAll('#bonusWrap .bc')].map(c => c.dataset.mode + ':' + c.querySelector('.bcbtn').textContent.trim() + (c.querySelector('.bcbtn').disabled ? ' (disabled)' : ''))")
    check("every card can be pressed", bool(cards) and not any("disabled" in c for c in cards), "; ".join(cards or []))
    idle = b.js("document.getAnimations().filter(x => x.playState === 'running').map(x => (x.animationName || 'web') + ' on ' + (x.effect.target ? (x.effect.target.id || x.effect.target.className) : '?'))")
    check("nothing animates in the open panel", len(idle) == 0, "; ".join(idle[:6]))
    tap("#bonusClose", "the panel's close button")
    check("the panel closes on a touch", b.wait("document.getElementById('bonusWrap').hidden", 5))
    time.sleep(1.2)
    check("the music goes back to the base cue", music()["name"] == "base", json.dumps(music()))

    # ---------------------------------------------------------------- every bought mode, by touch
    cues = set()
    for mode in MODES:
        print(f" {mode}")
        mb, ev = BOOKS[mode]
        if b.js("document.getElementById('bonusWrap').hidden"):
            tap("#bonusBtn", "the Bonus button"); b.wait("!document.getElementById('bonusWrap').hidden", 5); time.sleep(1.0)
        b.js(f"window.__force.push(['{mb}', {ev}]); 1")
        sel = f'#bonusWrap .bc[data-mode="{mode}"] .bcbtn'
        b.js(f"document.querySelector({json.dumps(sel)}).scrollIntoView({{ block: 'center' }}); 1"); time.sleep(.3)
        tap(sel, f"{mode}'s card")
        time.sleep(.5)
        if not b.js("state.playing"):
            lab = b.js(f"document.querySelector({json.dumps(sel)}).textContent.trim()")
            tap(sel, f"{mode}'s {lab}")
        started = b.wait("state.playing", 8)
        check(f"{mode}: bought by touch, the round starts", started, b.js("(() => { const n = document.getElementById('notice'); return n ? n.innerText.trim() : ''; })()") if not started else "")
        t1, took = time.time(), False
        while started and time.time() - t1 < 420:
            if not b.js("!!state.playing"):
                break
            cues.add(b.js("stream.name"))
            if not took and time.time() - t1 > 6:
                took = True; shot(mode)
            p = b.js(NEXT)
            if p:
                shot(mode + "_screen") if b.js("!!document.querySelector('.totalwin')") else None
                touch_at(p[0], p[1])
            time.sleep(.4)
        done = not b.js("!!state.playing")
        check(f"{mode}: plays to its end without skipping", done)
        if not done:
            press_through(1)
        time.sleep(.8)
        b.js("setActive(null); refreshBet(); if (!document.getElementById('bonusWrap').hidden) closeBonus(); 1"); time.sleep(.6)
        bar = b.js("(() => { const e = document.querySelector('.bottom'), c = getComputedStyle(e); return e.className + ' / ' + c.pointerEvents + ' / ' + c.visibility; })()")
        check(f"{mode}: the bar is back and takes touches", "away" not in bar and "back" not in bar and " none " not in f" {bar} " and "visible" in bar, bar)
    if MODES:
        print("   cues heard through the bonuses:", sorted(c for c in cues if c))
        check("the bonus cues were streamed (intro / bonus / total)", bool(cues & {"intro", "bonus", "total"}) and music()["decoded"] == 0, str(sorted(c for c in cues if c)))

    # ---------------------------------------------------------------- once more by touch, then the tallies
    b.js("window.__force.push(['base', 61]); 1")
    tap("#spinBtn", "the spin button")
    check("a last spin by touch starts", b.wait("state.playing", 5))
    press_through(120)
    time.sleep(1.5)
    shot("end")
    c = b.js("window.__clips")
    held = b.js("[...SYMF.sheets].filter(([k, s]) => s.atlas && !/_land$/.test(k)).length")
    print("   win clips: asked", c["hit"][0], "played", c["hit"][1], "| exit clips: asked", c["burn"][0], "played", c["burn"][1], "| most win / exit atlases held at once", c["peakHeld"], "| now", held)
    print("   not played because:", json.dumps(c["why"]), "| first of them:", c["log"][:14])
    hit_share = c["hit"][1] / c["hit"][0] if c["hit"][0] else 1
    burn_share = c["burn"][1] / c["burn"][0] if c["burn"][0] else 1
    check("the win clips played", hit_share >= .98, f"{c['hit'][1]}/{c['hit'][0]}")
    check("the exit clips played", burn_share >= .98, f"{c['burn'][1]}/{c['burn'][0]}")
    kinds = b.js("(() => { const o = {}; for (const [k, s] of SYMF.sheets) if (s.ok) { const c = k.slice(k.lastIndexOf('_') + 1); o[c] = (o[c] || 0) + 1; } o.symbols = Object.keys(SYMF.man.symbols).length; return o; })()")
    check("every win and exit clip is held, no idle clip", kinds.get("hit") == kinds["symbols"] and kinds.get("burn") == kinds["symbols"] and not kinds.get("idle"), json.dumps(kinds))
    errs = b.js("window.__errs") or []
    check("no page errors", not errs, json.dumps(errs[:4]))
    cons = [x for x in b.console() if not x.startswith("warning")]
    check("no console errors", not cons, json.dumps(cons[:4]))
    urls, failed = {}, []
    for m in b.ws.events:
        if m.get("method") == "Network.requestWillBeSent":
            urls[m["params"]["requestId"]] = m["params"]["request"]["url"]
        elif m.get("method") == "Network.loadingFailed" and not m["params"].get("canceled"):
            failed.append(urls.get(m["params"]["requestId"], "?").split("/", 3)[-1][:80] + " " + m["params"].get("errorText", ""))
    check("no failed requests", not failed, json.dumps(failed[:4]))
    desk = [u.split("/", 3)[-1] for u in urls.values() if any(k in u for k in ("skyfx.js", "scenefx.js", "charrig.js", "yeti.js", "fx/winburst", "assets/yeti/", "scene/layers/back", "scene/layers/mid", "bonus_wall.webp", "music_"))]
    music_bytes = [u for u in desk if "music_" in u]
    print("   desktop-only files asked for:", [u for u in desk if "music_" not in u] or "none", "| music requests:", len(music_bytes))
    check("none of the desktop scene's files are fetched", not [u for u in desk if "music_" not in u], json.dumps([u for u in desk if "music_" not in u][:6]))
finally:
    b.close()

print("PASS" if not fails else f"FAIL: {len(fails)} check(s): " + "; ".join(fails))
sys.exit(1 if fails else 0)
