"""Social mode says nothing restricted: a watch over everything the page ever shows, on every screen.

    python tools/social_check.py [--base http://localhost:8755] [--game highpeaks] [--currency XSC] [--shots DIR] [--quick]

Stake's rule (studio.engine.io/docs/approval-guidelines/jurisdiction-requirements): with social=true no player-facing
text may hold a restricted gambling term - labels, buttons, paytable, help, loading screen, pop-ups, confirmations,
errors, the replay window - and the social coins (XSC / XGC) are never shown with a "$".

The page is opened in social mode with an SC (or GC) wallet and a watcher is put on the document: every text node
and every aria-label / title / alt / placeholder that is in the page when it has booted, or is written into it
afterwards, is tested the moment it appears - so a one-second ticker line or a notice is caught too, not only what
is on screen when a check happens to run. Then the game is driven through its screens: feature intro, bar, bet
buttons, Bonus panel (every card armed, a mode switched on, low balance, bet too high), the whole info page with the
round history, auto play, the volume bars, base spins, every bought bonus and special spin to its end, the total win
screen, every server error message, the reconnect notice, and the replay window of every mode from start to end.

Exit code 1 on any hit. Needs the game's mock RGS running (rgs/mock_rgs.py PORT) and Documents/workflow/tools/cdp.py.
"""
import json, os, sys, time

sys.path.insert(0, os.path.join(os.path.expanduser("~"), "Documents", "workflow", "tools"))
import cdp

RESTRICTED = (r"\b(bets?|betting|bettors?|rebets?|autobets?|buy(s|ing|er|ers)?|bought|purchas(e|es|ed|ing)|cash(out|ed|ier)?|"
              r"money|currenc(y|ies)|credit(s|ed)?|deposit(s|ed|ing)?|withdraw(s|n|ing|als?)?|fund(s|ed|ing)?|"
              r"wager(s|ed|ing)?|gambl(e|es|ed|ing|er|ers)|stak(e|es|ed|ing)|pay(s|ing|er|ers|out|outs|table|tables|line|lines)?|"
              r"paid|costs?|costing)\b")
WATCH = r"""
(() => {
  const RX = new RegExp(%s, 'i'), RXG = new RegExp(%s, 'gi');
  const H = window.__sc = { hits: [], seen: new Set(), n: 0, stage: 'boot', texts: [] };
  const test = (kind, text, el) => {
    if (!text) return;
    const t = String(text).replace(/\s+/g, ' ').trim();
    if (!t) return;
    const key = kind + '|' + t;
    if (H.seen.has(key)) return;
    H.seen.add(key); H.n++;
    if (H.keep) H.texts.push([H.stage, kind, t.slice(0, 400)]);
    const words = [...new Set((t.match(RXG) || []).map(w => w.toLowerCase()))];
    if (t.includes('$')) words.push('$');
    if (words.length) H.hits.push({ stage: H.stage, kind, words, text: t.slice(0, 260), at: el ? (el.id ? '#' + el.id : (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : el.tagName)) : '' });
  };
  const ATTRS = ['aria-label', 'title', 'alt', 'placeholder', 'aria-description', 'data-tip', 'value'];
  const skip = el => el && /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(el.tagName);
  const node = n => {
    if (n.nodeType === 3) { if (!skip(n.parentElement)) test('text', n.nodeValue, n.parentElement); return; }
    if (n.nodeType !== 1 || skip(n)) return;
    for (const a of ATTRS) if (n.hasAttribute && n.hasAttribute(a)) test(a, n.getAttribute(a), n);
    const w = document.createTreeWalker(n, NodeFilter.SHOW_TEXT);
    for (let x; (x = w.nextNode());) if (!skip(x.parentElement)) test('text', x.nodeValue, x.parentElement);
    for (const el of n.querySelectorAll ? n.querySelectorAll('[aria-label], [title], [alt], [placeholder], [aria-description], [data-tip], input[value]') : [])
      for (const a of ATTRS) if (el.hasAttribute(a)) test(a, el.getAttribute(a), el);
  };
  const start = () => {
    node(document.documentElement); test('document.title', document.title);
    new MutationObserver(list => {
      for (const m of list) {
        if (m.type === 'characterData') node(m.target);
        else if (m.type === 'attributes') test(m.attributeName, m.target.getAttribute(m.attributeName), m.target);
        else for (const n of m.addedNodes) node(n);
      }
    }).observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  };
  // the page's own scripts run first (they put the social wording on the static markup), then the watch starts
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  window.__errs = [];
  addEventListener('error', e => window.__errs.push(String(e.message)));
  addEventListener('unhandledrejection', e => window.__errs.push('rej: ' + String(e.reason && e.reason.message || e.reason)));
})();
""" % (json.dumps(RESTRICTED), json.dumps(RESTRICTED))

ENTER = "(() => { const f = document.querySelector('.fhit'); (f || document.elementFromPoint(innerWidth / 2, innerHeight * .83)).click(); return 1; })()"
# the bonus intro card and the total win screen wait for a click
NEXT = ("(() => { const e = document.querySelector('.bonusintro.up, .totalwin .twcont'); if (e && getComputedStyle(e).opacity > .5) "
        "{ (document.querySelector('.bonusintro') || document.querySelector('.totalwin')).click(); return true; } return false; })()")


def main():
    argv = sys.argv[1:]
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    base, game = opt("--base", "http://localhost:8755"), opt("--game", "highpeaks")
    cur, shots, quick = opt("--currency", "XSC"), opt("--shots"), "--quick" in argv
    if shots:
        os.makedirs(shots, exist_ok=True)
    hits, total, errs = [], 0, []

    def session(url, steps, tag):
        nonlocal total
        b = cdp.Browser(1600, 900)
        try:
            b.preload(WATCH)
            b.open(url, 1.0)

            def stage(name):
                b.js(f"window.__sc.stage = {json.dumps(tag + ': ' + name)}; 1")

            def shot(name):
                if shots:
                    b.shot(os.path.join(shots, f"{tag}_{name}.png"))
            steps(b, stage, shot)
            time.sleep(.6)
            got = b.js("({ hits: window.__sc.hits, n: window.__sc.n, errs: window.__errs })")
            hits.extend(got["hits"]); total += got["n"]; errs.extend(got["errs"])
        finally:
            b.close()

    def play(b, stage, shot):
        b.wait("(!document.getElementById('intro') || document.getElementById('intro').classList.contains('gone')) && !!document.querySelector('.fhit')", 120)
        stage("feature intro"); time.sleep(1.2); shot("intro")
        for _ in range(6):
            b.js(ENTER)
            if b.wait("!document.body.classList.contains('features-up')", 4):
                break
        stage("bar"); time.sleep(2.0); shot("bar")
        b.js("betUp.click(); betUp.click(); betDown.click(); betDown.click(); 1")
        # ---- Bonus panel: every card armed, a mode on, low balance, bet too high
        stage("bonus panel")
        b.js("document.getElementById('bonusBtn').click()"); time.sleep(1.2); shot("bonus")
        modes = b.js("[...document.querySelectorAll('#bonusWrap .bc')].map(c => c.dataset.mode)")
        for m in modes:
            b.js(f"document.querySelector('#bonusWrap .bc[data-mode=\"{m}\"] .bcbtn').click()"); time.sleep(.25)
        shot("bonus_armed")
        b.js("(() => { const keep = state.balance; state.balance = 0; paintBonus(); state.balance = keep; return 1; })()"); time.sleep(.2)
        b.js("(() => { const keep = state.betIdx; state.betIdx = state.bets.length - 1; paintBonus(); refreshBet(); state.betIdx = keep; return 1; })()"); time.sleep(.2)
        b.js("paintBonus(); refreshBet(); closeBonus(); 1"); time.sleep(.5)
        for m in ("chance", "nitro"):
            if m in modes:
                stage(f"{m} switched on")
                b.js(f"setActive('{m}'); refreshBet(); 1"); time.sleep(.6); shot(f"on_{m}")
                b.js("document.getElementById('bonusBtn').click()"); time.sleep(.6)
                b.js("closeBonus(); setActive(null); refreshBet(); 1"); time.sleep(.4)
        # ---- auto play, volume bars
        stage("auto play")
        b.js("document.getElementById('autoBtn').click()"); time.sleep(.8); shot("auto")
        b.js("[...document.querySelectorAll('#autoOpts button')].forEach(x => x.click()); 1"); time.sleep(.3)
        b.js("closePops(); 1")
        stage("volume")
        b.js("document.getElementById('audioBtn').click()"); time.sleep(.6)
        b.js("closeBars && closeBars(); 1")
        # ---- rounds
        stage("base spins")
        b.js("document.getElementById('rapidBtn').click()"); time.sleep(.3)
        for _ in range(4 if quick else 14):
            b.js("document.getElementById('spinBtn').click()")
            b.wait("state.playing", 4)
            t0 = time.time()
            while b.js("!!state.playing") and time.time() - t0 < 90:
                b.js(NEXT); b.js("state.skip = true; 1"); time.sleep(.4)
        for m in ([] if quick else [x for x in ("chance", "nitro", "fillup", "premium", "midnight") if x in modes]):
            stage(f"round: {m}")
            b.js("document.getElementById('bonusBtn').click()"); time.sleep(.7)
            for _ in range(2):
                b.js(f"document.querySelector('#bonusWrap .bc[data-mode=\"{m}\"] .bcbtn').click()"); time.sleep(.3)
            b.wait("state.playing", 6)
            t0, n = time.time(), 0
            while b.js("!!state.playing") and time.time() - t0 < 240:
                if b.js(NEXT):
                    n += 1
                    if n == 1:
                        shot(f"round_{m}")
                b.js("state.skip = true; 1"); time.sleep(.5)
            b.js("setActive(null); refreshBet(); 1"); time.sleep(.5)
        # ---- the win screens, every title
        stage("win screens")
        for mult in (12, 60, 120, 600, 3000):
            b.js(f"totalWinScreen({mult} * bet(), {{ total: false }}); true")
            for _ in range(8):
                time.sleep(.7)
                if b.js(NEXT):
                    break
            time.sleep(.5)
        b.js("totalWinScreen(250 * bet(), { total: true }); true"); time.sleep(3.5); shot("totalwin"); b.js(NEXT); time.sleep(.8)
        # ---- the info page, with the round history in it
        stage("info page")
        b.js("document.getElementById('menuBtn').click()"); time.sleep(1.2); shot("info")
        b.js("document.getElementById('infoClose').click()"); time.sleep(.5)
        # ---- notices and server errors
        stage("notices")
        b.js("(() => { const keep = state.balance; state.balance = 0; document.getElementById('spinBtn').click(); state.balance = keep; return 1; })()"); time.sleep(.5)
        b.js("(() => { for (const [code, msg] of Object.entries(RGS_MESSAGE)) notice(`<b>${msg}</b>`, true, 300); return 1; })()"); time.sleep(.4)
        b.js("notice(T(`Your last round was settled: it paid <b>${fmt(5 * bet())}</b>`), false, 300); notice(T('Your last round was settled'), false, 300); 1")
        stage("error dialog")
        b.js("(() => { for (const code of Object.keys(RGS_MESSAGE)) { try { fatal(T(\"Can't connect\"), RGS_MESSAGE[code]); } catch (e) {} } return 1; })()"); time.sleep(.4); shot("error")

    def replay(mode):
        def steps(b, stage, shot):
            stage(f"replay {mode}: start")
            b.wait("!document.getElementById('replayPlay').hidden || document.getElementById('replayStatus').textContent.length > 0", 60)
            time.sleep(.6); shot(f"start")
            b.js("document.getElementById('replayPlay').click()")
            stage(f"replay {mode}: playing")
            t0 = time.time()
            while b.js("!!state.playing") and time.time() - t0 < 200:
                b.js(NEXT); b.js("state.skip = true; 1"); time.sleep(.5)
            stage(f"replay {mode}: end"); time.sleep(1.0); shot("end")
            b.js("document.getElementById('menuBtn').click()"); time.sleep(.8)
        return steps

    sid = f"sc{int(time.time())}@{cur}"
    session(f"{base}/index.html?sessionID={sid}&rgs_url={base}&lang=en&currency={cur}&social=true&device=desktop", play, "game")
    for mode in (("base",) if quick else ("base", "chance", "fillup", "premium", "nitro", "midnight")):
        session(f"{base}/index.html?replay=true&game={game}&version=1&mode={mode}&event=7&amount=1000000&currency={cur}&rgs_url={base}&lang=en&social=true",
                replay(mode), f"replay_{mode}")

    print(f"{total} distinct texts watched ({cur}).")
    seen = set()
    for h in hits:
        key = h["text"]
        if key in seen:
            continue
        seen.add(key)
        print(f"  HIT [{', '.join(h['words'])}] {h['stage']} {h['kind']} {h['at']}: {h['text']}")
    if errs:
        print("page errors:", json.dumps(sorted(set(errs))[:8]))
    print("clean" if not seen else f"{len(seen)} texts with restricted words")
    sys.exit(1 if seen else 0)


if __name__ == "__main__":
    main()
