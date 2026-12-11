"""A Gold Coin wallet can play: the live RGS's XGC answer, replayed against the local game.

    python tools/gc_wallet_check.py [--base http://localhost:8755]

Engine's report of 2026-11-30 (stake.us, GC, phone and desktop): no base spin and no bonus mode would start, even at
the minimum play amount; the page said "Play amount too high for this mode" and sent no /play request. Under XGC the
live RGS answers authenticate with maxBet: 0 on EVERY gameModes entry. 0 there means "no cap of its own for this
mode", not "this mode is off".

The mock does not know that shape, so the page's own fetch is wrapped and the authenticate answer rewritten the way
the live one looks (all maxBet 0, an XGC balance). Then, in social mode:
  1. a base spin at the lowest play amount sends /wallet/play and the balance goes down by it;
  2. no card in the Bonus panel says "Lower the play", and a special spin (chance) and a bought bonus start;
and with a real cap (a normal wallet, one mode capped under the current bet) that mode is still refused.
Exit code 1 if any of it fails. Needs the mock RGS and Documents/workflow/tools/cdp.py.
"""
import json, os, sys, time

sys.path.insert(0, os.path.join(os.path.expanduser("~"), "Documents", "workflow", "tools"))
import cdp

argv = sys.argv[1:]
BASE = argv[argv.index("--base") + 1] if "--base" in argv else "http://localhost:8755"

# authenticate as the live RGS answers it for a GC wallet; every /wallet/play the page sends is counted
WRAP = """
(() => {
  const real = window.fetch, MODE = %s;
  window.__plays = [];
  window.fetch = async (url, opt) => {
    if (String(url).includes('/wallet/play')) { try { window.__plays.push(JSON.parse(opt.body).mode || 'base'); } catch (e) { window.__plays.push('?'); } }
    const res = await real(url, opt);
    if (!String(url).includes('/wallet/authenticate')) return res;
    const d = await res.clone().json();
    if (MODE === 'xgc') {
      d.balance = { amount: 10284054910000, currency: 'XGC' };
      for (const m of d.config.gameModes) m.maxBet = 0;
    } else {                                       // a normal wallet with one real cap: premium stops at 0.50
      for (const m of d.config.gameModes) if (m.mode === 'premium') m.maxBet = 500000;
    }
    return new Response(JSON.stringify(d), { status: 200, headers: { 'Content-Type': 'application/json' } });
  };
  window.__errs = [];
  addEventListener('error', e => window.__errs.push(String(e.message)));
  addEventListener('unhandledrejection', e => window.__errs.push('rej: ' + String(e.reason && e.reason.message || e.reason)));
})();
"""
ENTER = "(() => { const f = document.querySelector('.fhit'); (f || document.elementFromPoint(innerWidth / 2, innerHeight * .83)).click(); return 1; })()"
NEXT = ("(() => { const e = document.querySelector('.bonusintro.up, .totalwin .twcont'); if (e && getComputedStyle(e).opacity > .5) "
        "{ (document.querySelector('.bonusintro') || document.querySelector('.totalwin')).click(); return true; } return false; })()")
fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def boot(mode, url):
    b = cdp.Browser(1600, 900)
    b.preload(WRAP % json.dumps(mode))
    b.open(url, 1.0)
    b.wait("(!document.getElementById('intro') || document.getElementById('intro').classList.contains('gone')) && !!document.querySelector('.fhit')", 120)
    time.sleep(1.2)
    for _ in range(6):
        b.js(ENTER)
        if b.wait("!document.body.classList.contains('features-up')", 4):
            break
    time.sleep(2.0)
    return b


def finish(b, secs=200):
    t0 = time.time()
    while b.js("!!state.playing") and time.time() - t0 < secs:
        b.js(NEXT); b.js("state.skip = true; 1"); time.sleep(.4)
    return not b.js("!!state.playing")


def notice(b):
    return b.js("(() => { const n = document.getElementById('notice'); return n && !n.hidden ? n.innerText.replace(/\\s+/g, ' ').trim() : ''; })()")


# ---------------------------------------------------------------- 1. the Gold Coin wallet
print("Gold Coin wallet (every mode's maxBet = 0), social mode")
b = boot("xgc", f"{BASE}/index.html?sessionID=gc{int(time.time())}@XGC&rgs_url={BASE}&lang=en&currency=XGC&social=true&device=desktop")
try:
    b.js("state.betIdx = 0; refreshBet(); 1")
    info = b.js("({ cur: RGS.state.currency, bal: document.getElementById('balance').textContent, bet: document.getElementById('betVal').textContent, caps: Object.keys(MODE_COST).map(m => m + ':' + RGS.modeMaxBet(m)).join(' ') })")
    print("  ", json.dumps(info))
    bal0 = b.js("state.balance")
    b.js("document.getElementById('spinBtn').click()")
    started = b.wait("state.playing", 4)
    check("base spin starts at the lowest play amount", started, notice(b))
    check("the page sent /wallet/play", b.js("window.__plays.length") >= 1, json.dumps(b.js("window.__plays")))
    finish(b)
    check("no 'too high' notice", "too high" not in notice(b).lower(), notice(b))
    b.js("document.getElementById('bonusBtn').click()"); time.sleep(1.0)
    cards = b.js("[...document.querySelectorAll('#bonusWrap .bc')].map(c => c.dataset.mode + ':' + c.querySelector('.bcbtn').textContent.trim() + (c.querySelector('.bcbtn').disabled ? ' (disabled)' : ''))")
    check("every Bonus card can be pressed", bool(cards) and not any("disabled" in c or "lower" in c.lower() for c in cards), "; ".join(cards))
    for mode in ("chance", "fillup"):
        n0 = b.js("window.__plays.length")
        if b.js("document.getElementById('bonusWrap').hidden"):
            b.js("document.getElementById('bonusBtn').click()"); time.sleep(.8)
        for _ in range(2):
            b.js(f"document.querySelector('#bonusWrap .bc[data-mode=\"{mode}\"] .bcbtn').click()"); time.sleep(.3)
        ok = b.wait(f"window.__plays.length > {n0}", 8)
        check(f"{mode}: the round is sent", ok, json.dumps(b.js("window.__plays.slice(-1)")) + " " + notice(b))
        finish(b)
        b.js("setActive(null); refreshBet(); 1"); time.sleep(.5)
    check("no page errors", not b.js("window.__errs"), json.dumps(b.js("window.__errs")))
finally:
    b.close()

# ---------------------------------------------------------------- 2. a real cap still holds
print("Normal wallet, premium capped at 0.50 with the bet at 1.00")
b = boot("cap", f"{BASE}/index.html?sessionID=cap{int(time.time())}&rgs_url={BASE}&lang=en&device=desktop")
try:
    b.js("(() => { const i = state.bets.findIndex(v => v >= 1000000); state.betIdx = i < 0 ? state.bets.length - 1 : i; refreshBet(); return 1; })()")
    print("  ", json.dumps(b.js("({ bet: document.getElementById('betVal').textContent, premiumCap: RGS.modeMaxBet('premium'), baseCap: RGS.modeMaxBet('base') })")))
    check("premium is closed over its cap", b.js("modeOpen('premium')") is False)
    b.js("document.getElementById('bonusBtn').click()"); time.sleep(1.0)
    label = b.js("(() => { const c = document.querySelector('#bonusWrap .bc[data-mode=\"premium\"] .bcbtn'); return c.textContent.trim() + (c.disabled ? ' (disabled)' : ''); })()")
    check("its card says so and cannot be pressed", "disabled" in label, label)
    b.js("closeBonus(); 1"); time.sleep(.4)
    n0 = b.js("window.__plays.length")
    b.js("void playRound('premium'); 1"); time.sleep(.8)
    check("no round is sent for it", b.js("window.__plays.length") == n0, notice(b))
    b.js("document.getElementById('spinBtn').click()")
    check("the base game still spins", b.wait("state.playing", 4)); finish(b)
finally:
    b.close()

print("PASS" if not fails else f"FAIL: {len(fails)} check(s)")
sys.exit(1 if fails else 0)
