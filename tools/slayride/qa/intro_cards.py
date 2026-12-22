"""The three cards before the game at the sizes reviewers use: python tools/slayride/qa/intro_cards.py OUT.jpg [--port 8917] [--mobile] [--social]
Prints the room under each card's last line, in px, and exits 1 when a line comes closer than 3 px to the snow or runs out under it."""
import base64, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]; port = A[A.index("--port") + 1] if "--port" in A else "8917"; mob = "--mobile" in A; low = []
os.environ["SLOT_MOCK"] = f"http://localhost:{port}"
import cdp
from PIL import Image
SZ = [(390, 844), (844, 390), (430, 932), (375, 667), (384, 830), (360, 740), (320, 568), (667, 375), (740, 360), (568, 320)] if mob else [(1200, 675), (1024, 576), (1600, 900), (1920, 1080), (800, 450), (1024, 768), (768, 1024), (400, 225)]
b = cdp.Browser(*SZ[0]); ims = []
try:
    if mob:
        b.ws.call("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"); b.ws.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        b.ws.call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
    b.open(cdp.game_url(social="--social" in A), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(2.6)
    for w, h in SZ:
        b.ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2 if mob else 1, mobile=mob); time.sleep(.8)
        ims.append(Image.open(io.BytesIO(base64.b64decode(b.ws.call("Page.captureScreenshot", format="png")["data"]))).convert("RGB"))
        room = b.js("[...document.querySelectorAll('.fbox .fin')].map(f=>{const L=[...f.children].filter(e=>getComputedStyle(e).display!=='none').pop();return Math.round(f.getBoundingClientRect().bottom-L.getBoundingClientRect().bottom)})"); print(w, h, room)
        low += [(w, h, k + 1, r) for k, r in enumerate(room) if r < 3]
    print(b.console()[:4])
finally: b.close()
S = Image.new("RGB", (1900, 4000), (20, 20, 24)); y = 0
for k in range(0, len(ims), 2):
    r = [i.resize((950, round(i.height * 950 / i.width)), Image.LANCZOS) for i in ims[k:k + 2]]
    if mob: r = [i.resize((round(i.width * 700 / i.height), 700), Image.LANCZOS) if i.height > 700 else i for i in r]
    for j, i in enumerate(r): S.paste(i, (j * 950, y))
    y += max(i.height for i in r) + 6
S.crop((0, 0, 1900, min(y, 4000))).save(A[0], quality=87)
print("too low:", low) if low else print("every card has room")
sys.exit(1 if low else 0)
