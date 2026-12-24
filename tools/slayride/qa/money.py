"""Is every amount the game shows the true one? (Engine's reviewers, 2026-12-24: the balance always with exactly 2 decimals,
every win with up to 4, never rounded or cut, the replay included.) Reads each figure on every frame of a real round and
compares it with what the book pays, worked out here in exact decimals. Exits 1 when one is wrong. Needs the mock running.
  python tools/slayride/qa/money.py format                          every currency, bet level and thousands of payouts
  python tools/slayride/qa/money.py replay:base:2209:10000[:JPY]    a book replayed at a bet (1000000 = 1.00)
  python tools/slayride/qa/money.py live:10000:4[:JPY]              live spins: the wallet, the WIN and the history
  options: --port 8901  --mobile  --social"""
import json, os, random, re, sys, time, urllib.request
from decimal import Decimal as D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
PORT = A.pop(A.index('--port') + 1) if '--port' in A else '8901'
MOB, SOC = '--mobile' in A, '--social' in A
A = [a for a in A if not a.startswith('--')]
os.environ['SLOT_MOCK'] = os.environ['MOCK'] = f'http://localhost:{PORT}'
import cdp; cdp.MOCK = os.environ['MOCK']
bad = []
def ok(c, what):
    print(('  ok   ' if c else '  WRONG ') + what)
    if not c: bad.append(what)
def num(t):
    m = re.search(r'\d[\d,]*(?:\.\d+)?', t or ''); return D(m.group(0).replace(',', '')) if m else None
def decs(t):
    m = re.search(r'\d\.(\d+)', t or ''); return len(m.group(1)) if m else 0
def text(micro):                                                     # what a win of so many millionths must read
    s = f'{D(micro) / 1000000:.4f}'; s = s[:-1] if s[-1] == '0' else s; s = s[:-1] if s[-1] == '0' and decs(s) > 2 else s
    return s
# every figure on every frame: [ms, which, its element's number, text]
WATCH = """(() => { const log = window.__m = [], last = new Map(), ids = new WeakMap(); let n = 0; const t0 = performance.now();
  const rd = el => el.children.length && el.querySelector('img') ? [...el.querySelectorAll('img,span')].map(k => k.tagName === 'IMG' ? k.alt : k.textContent).join('') : el.textContent;
  const S = { bal: '#balance', win: '#roundWin', chip: '#board .winpop .wpn', big: '.totalwin .twfig', fs: '#fsCard.on #fsWin', fuel: '#fsCard.on.fill #fuelNum', sum: '.fsmoney', rp: '#rpWin' };
  const step = () => { for (const k in S) for (const el of document.querySelectorAll(S[k])) { if (!ids.has(el)) ids.set(el, ++n); const id = ids.get(el), t = rd(el).trim(); if (t && last.get(id) !== t) { last.set(id, t); log.push([Math.round(performance.now() - t0), k, id, t]); } } requestAnimationFrame(step); };
  document.addEventListener('DOMContentLoaded', () => requestAnimationFrame(step)); })();"""
def shown(log, k):                                                   # one list of [ms, text] per element
    out = {}
    for t, kk, i, s in log:
        if kk == k: out.setdefault(i, []).append((t, s))
    return list(out.values())
def landed(run, end, hold=300):                                      # the figures that stood still, not a count's frames
    return [s for (t, s), nx in zip(run, [x[0] for x in run[1:]] + [end]) if nx - t >= hold]
def short(run, end, hold=250):
    out, to = [], None
    for (t, s), nx in reversed(list(zip(run, [x[0] for x in run[1:]] + [end]))):
        if to is None or nx - t >= hold: to = s
        if decs(s) < decs(to): out.append((s, to))
    return out
def judge(log, end, book, bet):
    """book: the events; every exact figure they allow, in millionths"""
    at = lambda c: round(D(str(c)) * bet / 100)
    pays, totals, base, tot = set(), {0}, 0, 0
    for e in book['events']:
        if e['type'] == 'winInfo': pays |= {at(w['win']) for w in e['wins']}
        elif e['type'] == 'updateFreeSpin': base = tot
        elif e['type'] == 'updateTumbleWin': totals.add(base + at(e['amount'])); totals.add(at(e['amount']) + tot)
        elif e['type'] == 'setTotalWin': tot = at(e['amount']); totals.add(tot)
        elif 'amount' in e and isinstance(e['amount'], (int, float)): totals.add(tot + at(e['amount'])); pays.add(at(e['amount']))
    final = at(book['payoutMultiplier']); totals.add(final)
    P, T = {text(p) for p in pays}, {text(t) for t in totals}
    clean = lambda s: '' if num(s) is None else '0.00' if num(s) == 0 else str(num(s))   # (a count's start, 0.000, is a zero)
    chips = shown(log, 'chip'); ends = [clean(c[-1][1]) for c in chips]
    ok(all(e in P for e in ends), f"{len(chips)} figures on the board land on what their clusters pay, e.g. {ends[:4]}" + ('' if all(e in P for e in ends) else f' NOT {[e for e in ends if e not in P][:5]}'))
    for k, what in (('chip', 'a board figure'), ('big', 'the win screen'), ('fs', "the bonus's win"), ('sum', "the stash's total")):
        cut = [c for r in shown(log, k) for c in short(r, end)]                 # (each frame against the figure it lands on next)
        if shown(log, k): ok(not cut, f'{what} never drops decimals on its way' + (f': {cut[:3]}' if cut else ''))
    w = shown(log, 'win')[0]; stood = [clean(s) for s in landed(w, end)]
    miss = [s for s in stood if s not in T]
    ok(not miss, f'the bar\'s WIN only ever stands on a true total: {stood[-5:]}' + (f' NOT {miss[:5]}' if miss else ''))
    down = [(a, b) for (_, a), (_, b) in zip(w, w[1:]) if num(b) < num(a) and num(b) != 0]
    ok(not down, 'the bar\'s WIN never goes down' + (f': {down[:4]}' if down else ''))
    ok(clean(w[-1][1]) == text(final), f'the bar\'s WIN ends on {w[-1][1]}, the round pays {text(final)}')
    for r in shown(log, 'big')[-1:]: ok(clean(r[-1][1]) in T, f'the win screen ends on {r[-1][1]}')
    for r in shown(log, 'fs')[-1:]:
        won = {text(t - f) for t in totals for f in totals if t >= f}
        ok(clean(r[-1][1]) in won, f"the bonus's win ends on {r[-1][1]}"); off = [x for x in landed(r, end, 400) if clean(x) not in won]
        ok(not off, f"the bonus's win only ever stands on a true total {off[:3]}")
    return final
def phone(b):
    if MOB: b.ws.call('Emulation.setDeviceMetricsOverride', width=390, height=844, deviceScaleFactor=2, mobile=True)
def fmt_test():
    b = cdp.Browser(1200, 675)
    try:
        b.open(cdp.game_url(social=SOC)); b.wait('typeof RGS !== "undefined" && RGS.state.config', 60)
        r = json.loads(b.js("""(() => { const cur = ['USD','CAD','JPY','EUR','RUB','CNY','PHP','INR','IDR','KRW','BRL','MXN','DKK','PLN','VND','TRY','CLP','ARS','PEN','XGC','XSC','XEC','NZD','USDT'], lv = RGS.betLevels(), out = [];
          let s = 7; const rnd = n => (s = (s * 48271) % 2147483647) % n;
          for (const c of cur) for (const bet of lv) for (let i = 0; i < 40; i++) { const x = i < 12 ? i + 1 : rnd(i < 30 ? 5000 : 2500000), bal = rnd(2147483647);
            out.push([c, bet, x, RGS.money(Math.round(x / 100 * bet), c), bal, RGS.moneyBalance ? RGS.moneyBalance(bal, c) : RGS.money(bal, c, 0)]); }
          return JSON.stringify(out); })()"""))
        w = [(c, bet, x, t) for c, bet, x, t, _, _ in r if num(t) != D(x) * bet / 100 / 1000000 or not 2 <= decs(t) <= 4]
        ok(not w, f'{len(r)} wins in 24 currencies read exactly what they are, 2 to 4 decimals' + (f': {len(w)} do not, {w[:4]}' if w else ''))
        w = [(c, n, t) for c, _, _, _, n, t in r if decs(t) != 2 or not 0 <= D(n) / 1000000 - num(t) < D('0.01')]
        ok(not w, f'{len(r)} balances have exactly 2 decimals' + (f': {len(w)} do not, {w[:4]}' if w else ''))
    finally: b.close()
def replay(mode, event, bet, cur='USD'):
    book = json.load(urllib.request.urlopen(f'{cdp.MOCK}/bet/replay/test/1/{mode}/{event}')); book = {'events': book['state'], 'payoutMultiplier': D(str(book['payoutMultiplier'])) * 100}
    b = cdp.Browser(1200, 675)
    try:
        phone(b); b.preload(WATCH); b.open(cdp.replay_url(mode, event, bet, cur, SOC, extra='&mobile=1' if MOB else ''))
        b.wait("document.getElementById('replayPlay') && document.getElementById('replayPlay').dataset.phase === 'ready' || (document.getElementById('replayPlay') && !document.getElementById('replayPlay').hidden)", 60)
        card = b.js("JSON.stringify([...document.querySelectorAll('#rpBase,#rpTotal,#rpWin,#balance')].map(e => e.id + ' ' + e.textContent))"); print('  card', card)
        b.js("document.getElementById('turbo').checked = true; document.getElementById('replayPlay').click(); 1")
        t0 = time.time(); b.wait("document.getElementById('replayPlay').dataset.phase === 'playing'", 20, .05)
        while time.time() - t0 < 170:
            if b.js("document.getElementById('replayPlay').dataset.phase === 'done'"): break
            b.js("(() => { const t = document.querySelector('.bonusintro.up,.totalwin.done'); if (t) t.click(); })(); 1"); time.sleep(.4)
        else: ok(False, 'the replay came to its end')
        time.sleep(.8); log, end = json.loads(b.js("JSON.stringify([window.__m, 1e9])")); print(f'  {len(log)} figures seen in {time.time() - t0:.0f} s')
        final = judge(log, end, book, bet)
        rp = b.js("document.getElementById('rpWin').textContent"); ok(str(num(rp)) == text(final), f'the replay card pays {rp}')
        ok(all(decs(s) == 2 for r in shown(log, 'bal') for _, s in r), 'the balance slot keeps 2 decimals')
        errs = [e for e in b.console() if 'favicon' not in e]; ok(not errs, f'console clean {errs[:2]}')
    finally: b.close()
def live(bet, n, cur='USD'):
    b = cdp.Browser(1200, 675)
    try:
        phone(b); b.preload(WATCH); b.open(cdp.game_url(social=SOC, currency=cur, extra='&mobile=1' if MOB else '')); cdp.enter_game(b, 60)
        b.js(f"document.getElementById('turbo').checked = true; state.betIdx = state.bets.indexOf({bet}); refreshBet(); window.__rounds = []; const __p = RGS.play.bind(RGS); RGS.play = async (...a) => {{ const r = await __p(...a); window.__rounds.push(r); return r; }}; 1")
        for i in range(n):
            before = b.js('RGS.state.balance'); b.js("document.getElementById('spinBtn').click(); 1"); time.sleep(.6)
            t0 = time.time()
            while time.time() - t0 < 60 and b.js('state.playing'):
                b.js("(() => { const t = document.querySelector('.bonusintro.up,.totalwin.done'); if (t) t.click(); })(); 1"); time.sleep(.2)
            time.sleep(1.4)
            now, bal, win = json.loads(b.js("JSON.stringify([RGS.state.balance, document.getElementById('balance').textContent, document.getElementById('roundWin').textContent])"))
            pays = now - before + bet
            ok(str(num(win)) == text(pays) and decs(bal) == 2 and 0 <= D(now) / 1000000 - num(bal) < D('0.01'), f'spin {i + 1}: the wallet moved by {text(pays)}, WIN reads {win}, balance {bal}')
        log = json.loads(b.js('JSON.stringify(window.__m)')); w = [s for r in shown(log, 'bal') for _, s in r[1:] if decs(s) != 2]
        ok(not w, f'every frame of the balance has 2 decimals {w[:3]}')
        errs = [e for e in b.console() if 'favicon' not in e]; ok(not errs, f'console clean {errs[:2]}')
    finally: b.close()
for a in A:
    print(a); p = a.split(':')
    if p[0] == 'format': fmt_test()
    elif p[0] == 'replay': replay(p[1], int(p[2]), int(p[3]), *p[4:5])
    elif p[0] == 'live': live(int(p[1]), int(p[2]), *p[3:4])
print('ALL RIGHT' if not bad else f'{len(bad)} WRONG'); sys.exit(1 if bad else 0)
