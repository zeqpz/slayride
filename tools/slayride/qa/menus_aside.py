"""The two menus with the game stepped aside behind them, and the sound box over the bar.   menus_aside.py OUT.jpg [--mobile] [WxH ...]   (SLOT_MOCK = the game's address)
Also: what is still drawn under an open menu, and that all of it is back when the menu has gone."""
import base64, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp  # noqa: E402
from PIL import Image  # noqa: E402

A = sys.argv[1:]; MOB = "--mobile" in A; A = [a for a in A if a != "--mobile"]
SIZES = [tuple(int(v) for v in a.split("x")) for a in A[1:]] or [(1600, 900), (1200, 675)]
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
STATE = "(()=>{const o=s=>{const e=document.querySelector(s);if(!e)return null;const c=getComputedStyle(e);return c.visibility[0]+c.opacity};return {game:o('#app'),santa:o('#yetiBox'),blur:getComputedStyle(document.querySelector('#camfar')).filter,cls:document.body.className,santaFrame:window.Yeti&&Yeti.state()&&Yeti.state().frame}})()"


def main():
    b = cdp.Browser(*SIZES[0]); rows = []
    def snap(): return Image.open(io.BytesIO(base64.b64decode(b.ws.call("Page.captureScreenshot", format="png")["data"]))).convert("RGB")
    try:
        if MOB: b.ws.call("Emulation.setUserAgentOverride", userAgent=UA); b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        for w, h in SIZES:
            b.ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2 if MOB else 1, mobile=MOB); b.open(cdp.game_url(), 1)
            b.wait("!!document.querySelector('.features.up')", 60); time.sleep(1); b.js("document.querySelector('.features').click()")
            b.wait("!document.querySelector('.features') && RGS.state.authenticated && !state.playing", 30); time.sleep(2.5); row = []
            b.js("document.getElementById('audioBtn').click()"); time.sleep(.6); row.append(snap())
            print(w, h, "sound box", b.js("(()=>{const r=e=>{const b=document.querySelector(e).getBoundingClientRect();return [b.left,b.top,b.right,b.bottom].map(Math.round)};return {pop:r('#volPop'),bar:r('.hudframe'),key:r('#audioBtn')}})()"))
            for btn, wrap in (("bonusBtn", "bonusWrap"), ("menuBtn", "infoWrap")):
                b.js(f"document.getElementById('{btn}').click()"); b.wait(f"!document.getElementById('{wrap}').hidden", 20); time.sleep(.12); row.append(snap()); time.sleep(1.5); row.append(snap())
                s = b.js(STATE); time.sleep(.5); s["santaMoves"] = b.js("window.Yeti&&Yeti.state()&&Yeti.state().frame") != s.pop("santaFrame", None); print("  open  ", wrap, s)
                b.js(f"document.getElementById('{wrap[:-4]}Close').click()"); time.sleep(.15); row.append(snap()); time.sleep(.9); print("  closed", wrap, b.js(STATE))
            row.append(snap()); rows.append(row)
        print("errors", b.js("window.__errs||[]"), b.console()[:4])
    finally: b.close()
    k = 640 if not MOB else 300; cells = [[i.resize((k, round(i.height * k / i.width))) for i in r] for r in rows]; per = 4 if not MOB else 8
    lines = [r[i:i + per] for r in cells for i in range(0, len(r), per)]; S = Image.new("RGB", (per * (k + 6), sum(l[0].height + 6 for l in lines)), (0, 0, 0)); y = 0
    for l in lines:
        for i, c in enumerate(l): S.paste(c, (i * (k + 6), y))
        y += l[0].height + 6
    S.save(A[0], quality=88)


if __name__ == "__main__":
    main()
