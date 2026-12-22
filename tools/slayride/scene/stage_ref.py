"""Photograph Santa and Brutus standing on each scene's bare plate (no reels, no bushes, no weather) for the stage-ground
job: qa/shots/scenes/stage_<world>.png, a 4:3 crop round their feet at 3 px per px, and where it lies against his box
(art/slayride/scene/stage.json).   python tools/slayride/scene/stage_ref.py PORT"""
import json, os, sys, time
sys.path.insert(0, 'tools/slayride/qa'); os.environ['SLOT_MOCK'] = f'http://localhost:{sys.argv[1]}'
import cdp
from PIL import Image
b = cdp.Browser(1600, 900); K = 3
b.ws.call('Emulation.setDeviceMetricsOverride', width=1600, height=900, deviceScaleFactor=K, mobile=False)
b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(1); b.js("document.querySelector('.features').click()")
b.wait("!document.querySelector('.features') && RGS.state.authenticated", 30); time.sleep(4); out = {}
b.js("document.head.insertAdjacentHTML('beforeend','<style>#app,#scmid,#scnear{visibility:hidden!important}#app *{visibility:hidden!important}</style>');Yeti.pose('idle',0);1"); time.sleep(.5)
r = b.js("(()=>{const q=document.getElementById('yetiBox').getBoundingClientRect();return [q.left,q.top,q.width,q.height]})()")
X, Y, W, H = r[0] - 42, r[1] + r[3] - 212, 1600 - (r[0] - 42), 0; W = 1600 - X; H = W * 3 / 4
for w, s in dict(base='normal', snowed='zombie', naughty='midnight', stash='stash', nog='nitro').items():
    b.js(f"Scene.to('{s}',true);1"); time.sleep(2.2); p = f'qa/shots/scenes/_f.png'; b.shot(p)
    cut = lambda n: Image.open(p).convert('RGB').crop([int(v * K) for v in (X, Y, X + W, Y + H)]).save(f'qa/shots/scenes/stage_{w}{n}.png')
    cut(''); b.js("document.getElementById('yetiBox').style.visibility='hidden';1"); time.sleep(.3); b.shot(p); cut('_bare'); b.js("document.getElementById('yetiBox').style.visibility='';1"); time.sleep(.2)
b.close(); json.dump(dict(box=r, crop=[X, Y, W, H]), open('art/slayride/scene/stage.json', 'w')); print(r, [X, Y, W, H])
