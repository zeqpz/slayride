"""Does a win's figure stand still? Follows the iceberg (its box on screen, its scale, which one) through a win, at a window size.
  python tools/slayride/qa/winfit.py 390x844 400 [--mobile]"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault('MOCK', 'http://localhost:8901')
import cdp; cdp.MOCK = os.environ['MOCK']
w, h = map(int, sys.argv[1].split('x')); x = float(sys.argv[2]); mob = '--mobile' in sys.argv
b = cdp.Browser(w, h)
try:
    if mob: b.ws.call('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=2, mobile=True); b.ws.call('Emulation.setTouchEmulationEnabled', enabled=True)
    b.open(cdp.game_url(extra='&mobile=1' if mob else '')); cdp.enter_game(b, 40)
    r = b.js("""(async () => { const out = [], t0 = performance.now(); totalWinScreen(bet() * %s, { total: false }); let last = '';
      while (performance.now() - t0 < 5200) { await new Promise(r => requestAnimationFrame(r)); const a = document.querySelector('.totalwin .twamount'); if (!a) continue;
        const r = a.getBoundingClientRect(), s = [a._berg, a.style.scale || 1, Math.round(r.top + r.height / 2), Math.round((a._w || 0) * (a.style.scale || 1))].join(' '); if (s !== last) { out.push(Math.round(performance.now() - t0) + 'ms berg/scale/middle/width ' + s); last = s; } }
      return JSON.stringify(out); })()""" % x)
    print('\n'.join(json.loads(r)))
finally: b.close()
