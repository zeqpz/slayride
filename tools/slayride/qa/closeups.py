"""Close-ups for a detail pass: the bar and its pop-ups at 2x, one sheet.   python tools/slayride/qa/closeups.py OUT.jpg [WxH]"""
import base64, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp
from PIL import Image, ImageDraw
cdp.MOCK = os.environ.get('MOCK', 'http://localhost:8901'); out = sys.argv[1]; w, h = map(int, (sys.argv[2] if len(sys.argv) > 2 and 'x' in sys.argv[2] else '1280x720').split('x'))
b = cdp.Browser(w, h); S = []
def shot(name, sel, pad=16):
    r = b.js(f"(() => {{ const e = [...document.querySelectorAll({sel!r})].filter(e => e.offsetWidth); if (!e.length) return null; const q = e.map(e => e.getBoundingClientRect()); return [Math.min(...q.map(r => r.left)), Math.min(...q.map(r => r.top)), Math.max(...q.map(r => r.right)), Math.max(...q.map(r => r.bottom))]; }})()")
    if not r: print('nothing for', name); return
    x, y = max(0, r[0] - pad), max(0, r[1] - pad); c = dict(x=x, y=y, width=min(w, r[2] + pad) - x, height=min(h, r[3] + pad) - y, scale=1)
    S.append((name, Image.open(io.BytesIO(base64.b64decode(b.ws.call('Page.captureScreenshot', format='png', clip=c)['data']))).convert('RGB')))
try:
    b.ws.call('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=2, mobile='--mobile' in sys.argv)
    b.open(cdp.game_url(extra='&mobile=1' if '--mobile' in sys.argv else '')); cdp.enter_game(b, 40)
    press = lambda i: b.js(f"document.getElementById({i!r}).click()")
    ids = b.js("[...document.querySelectorAll('.bottom button, .bonusbtn')].filter(e => e.offsetWidth).map(e => e.id || e.className).join(' ')"); print(ids)
    shot('at rest', '.bottom, .bonusbtn')
    for i, name, sel in (('audioBtn', 'sound', '.bottom, .hudpop'), ('autoBtn', 'auto play', '.bottom, .hudpop')):
        if b.js(f"!!document.getElementById({i!r})"): press(i); time.sleep(.6); shot(name, sel); press(i); time.sleep(.4)
    press('spinBtn') if b.js("!!document.getElementById('spinBtn')") else b.js("document.querySelector('[aria-label=Spin]').click()"); time.sleep(.5); shot('spinning', '.bottom')
    b.open(cdp.replay_url('base', 68, rgs=cdp.MOCK)); R = "[...document.querySelectorAll('button')].find(e => e.offsetWidth && /start replay/i.test(e.textContent))"; b.wait(f'!!{R}', 30); time.sleep(.6); shot('replay card', '.gtag'); b.js(R + '.click()'); time.sleep(1.2); shot('replay', '.bottom'); time.sleep(5.2); shot('a win in the bar', '.bottom')
except Exception as e: print('stopped:', str(e)[:160])
finally: b.close()
W = max(i.width for _, i in S); s = Image.new('RGB', (W, sum(i.height + 24 for _, i in S)), (20, 20, 26)); y = 0
for n, i in S: ImageDraw.Draw(s).text((4, y + 5), n, fill=(255, 255, 0)); s.paste(i, (0, y + 22)); y += i.height + 24
s.thumbnail((1900, 1900)); s.save(out, quality=90)
