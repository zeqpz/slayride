"""The bonus button in the game's own bar at every size it takes, at rest, under the pointer and pressed.   bonus_btn_shots.py OUT.png"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp  # noqa: E402
from PIL import Image  # noqa: E402

SIZES = [(1920, 1080), (1200, 675), (1024, 576), (800, 450), (400, 225), (390, 844), (844, 390)]


def main():
    shots, t = [], os.path.join(os.environ.get("TEMP", "."), "bb.png")
    b = cdp.Browser(1200, 675)
    try:
        b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(.8)
        for ty in ("mousePressed", "mouseReleased"): b.ws.call("Input.dispatchMouseEvent", type=ty, x=600, y=330, button="left", clickCount=1)
        b.wait("!document.querySelector('.features') && RGS.state.authenticated && !state.playing", 30); time.sleep(2)
        for w, h in SIZES:
            b.ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False); time.sleep(1.1)
            r = b.js("(()=>{const r=document.getElementById('bonusBtn').getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()"); got = []
            for st in ("rest", "hover", "press") if w == 1920 else ("rest",):
                if st != "rest": b.ws.call("Input.dispatchMouseEvent", type="mouseMoved", x=r[0] + r[2] / 2, y=r[1] + r[3] / 2)
                if st == "press": b.ws.call("Input.dispatchMouseEvent", type="mousePressed", x=r[0] + r[2] / 2, y=r[1] + r[3] / 2, button="left", clickCount=1)
                time.sleep(.5); b.shot(t); im = Image.open(t).convert("RGB"); k = im.width / w; p = 26 * k
                got.append(im.crop((int(max(0, r[0] * k - p)), int(max(0, r[1] * k - p)), int(min(im.width, (r[0] + r[2]) * k + p * 5)), int(min(im.height, (r[1] + r[3]) * k + p)))))
            b.ws.call("Input.dispatchMouseEvent", type="mouseMoved", x=5, y=5)
            if w == 1920: b.ws.call("Input.dispatchMouseEvent", type="mouseReleased", x=5, y=5, button="left", clickCount=1)
            shots += got; print(w, h, [round(v) for v in r], b.js("[...document.querySelectorAll('#bonusBtn')].map(e=>e.className+' '+e.getAttribute('aria-label'))"))
        print("errors", b.js("window.__errs||[]"), b.console()[:4])
    finally:
        b.close()
    H = 420; row = [s.resize((max(1, round(s.width * min(1, H / s.height))), round(s.height * min(1, H / s.height)))) for s in shots]
    S = Image.new("RGB", (max(sum(s.width + 8 for s in row[:4]), sum(s.width + 8 for s in row[4:])), 2 * H + 8), (40, 40, 60)); x = 0
    for i, s in enumerate(row):
        if i == 4: x = 0
        S.paste(s, (x, 0 if i < 4 else H + 8)); x += s.width + 8
    S.save(sys.argv[1])


if __name__ == "__main__":
    main()
