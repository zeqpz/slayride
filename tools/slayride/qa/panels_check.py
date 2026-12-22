"""Does every secondary screen still do its job? Keyboard, focus, interrupted page turns, a dragged sheet, the buy flow and what it
charges, resizing while open, reduced motion, and what opening costs. python tools/slayride/qa/panels_check.py [--port 8917] [--calm]"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]; port = A[A.index("--port") + 1] if "--port" in A else "8917"; CALM = "--calm" in A
os.environ["SLOT_MOCK"] = f"http://localhost:{port}"
import cdp
bad = []
def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"  {more}" if more != "" else ""));  bad.extend([] if ok else [name])
b = cdp.Browser(1200, 675)
def key(k, code=None, vk=0, shift=False):
    for t in ("keyDown", "keyUp"): b.ws.call("Input.dispatchKeyEvent", type=t, key=k, code=code or k, windowsVirtualKeyCode=vk, modifiers=8 if shift else 0, **({"text": "\r"} if k == "Enter" and t == "keyDown" else {}))
def mouse(t, x, y, btn="left"): b.ws.call("Input.dispatchMouseEvent", type=t, x=x, y=y, button=btn, buttons=1 if t != "mouseReleased" else 0, clickCount=1)
def rect(sel): return b.js(f"(r=>[r.left+r.width/2,r.top+r.height/2])(document.querySelector({json.dumps(sel)}).getBoundingClientRect())")
def click(sel): x, y = rect(sel); mouse("mousePressed", x, y); mouse("mouseReleased", x, y)
st = lambda: b.js("Panels.Book.state")
try:
    if CALM: b.ws.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    b.preload("window.__errs=[];addEventListener('error',e=>window.__errs.push(e.message));addEventListener('unhandledrejection',e=>window.__errs.push(String(e.reason)));window.__long=[];new PerformanceObserver(l=>l.getEntries().forEach(e=>window.__long.push([Math.round(e.startTime),Math.round(e.duration)]))).observe({entryTypes:['longtask']})")
    b.open(cdp.game_url(), 1); b.wait("!!document.querySelector('.features.up')", 60); time.sleep(1); b.js("document.querySelector('.features').click()")
    b.wait("!document.querySelector('.features') && RGS.state.authenticated && !state.playing", 30); time.sleep(6)
    # ---- what opening costs, the first time
    base = b.js("(()=>{const t=performance.now();return new Promise(r=>setTimeout(()=>r(__long.filter(l=>l[0]>=t).map(l=>l[1])),1500))})()")
    def cost(name, js, ms=1300):
        got = b.js(f"(()=>{{const t=performance.now();let f=[],q=t;const s=n=>{{f.push(n-q);q=n;if(n-t<{ms})requestAnimationFrame(s)}};requestAnimationFrame(s);{js};return new Promise(r=>setTimeout(()=>r([__long.filter(l=>l[0]>=t-5).map(l=>l[1]),f.length,Math.round(Math.max(...f.slice(1)))]),{ms}))}})()")
        check(name, not got[0] or max(got[0]) <= 100, f"long tasks {got[0]} ms, {got[1]} frames in {ms} ms, longest frame {got[2]} ms (at rest: {base})")
    cost("first opening of the ledger", "document.getElementById('menuBtn').click()")
    check("the ledger is up, on the first page, the ring has the keyboard", b.js("!document.getElementById('infoWrap').hidden&&document.activeElement.id==='infoClose'") and st()["view"] == 0, st())
    cost("a page turn", "Panels.Book.go(1)", 500)
    for i in range(12): key("Tab", vk=9)
    check("Tab stays inside", b.js("document.activeElement.closest('.ledger')!==null"), b.js("document.activeElement.getAttribute('aria-label')"))
    key("Tab", vk=9, shift=True); check("Shift+Tab too", b.js("document.activeElement.closest('.ledger')!==null"))
    b.js("Panels.Book.go(0)"); time.sleep(.6); key("ArrowRight", vk=39); time.sleep(.09); key("ArrowRight", vk=39); time.sleep(.05); key("ArrowRight", vk=39); time.sleep(.7)
    check("three quick presses: three pages on", st()["view"] == 3, st()["view"]); key("Home", vk=36); time.sleep(.6); check("Home", st()["view"] == 0); key("End", vk=35); time.sleep(.6); check("End", st()["view"] == st()["views"] - 1)
    b.js("document.querySelectorAll('.lg-tab')[2].click()"); time.sleep(.6)
    check("a tab opens its chapter", b.js("document.querySelectorAll('.lg-tab')[2].getAttribute('aria-selected')") == "true" and b.js("document.querySelector('.lg-half .lg-page').dataset.tab") == "2", b.js("document.querySelector('.ledger p.sr').textContent"))
    v = st()["view"]; mouse("mousePressed", 900, 340)
    for x in range(900, 300, -40): mouse("mouseMoved", x, 340); time.sleep(.016)
    if not CALM: check("a sheet follows the pointer", b.js("Panels.Book.live"))
    mouse("mouseReleased", 300, 340); time.sleep(.7); check("dragged over: the next page", st()["view"] == v + 1, st()["view"])
    if not CALM:
        mouse("mousePressed", 900, 340)
        for x in range(900, 800, -12): mouse("mouseMoved", x, 340); time.sleep(.05)
        mouse("mouseMoved", 860, 340); time.sleep(.05); mouse("mouseMoved", 880, 340); time.sleep(.05); mouse("mouseReleased", 880, 340); time.sleep(.6); check("let go early: it falls back", st()["view"] == v + 1, st()["view"])
    b.size(1024, 768); time.sleep(.5); check("resized while open: laid out again", b.js("[...document.querySelectorAll('.lg-half .lg-page')].every(p=>p.scrollHeight<=p.clientHeight+1)"), st())
    b.size(1200, 675); time.sleep(.4); key("Escape", vk=27); time.sleep(.7)
    check("Escape shuts it, the menu key gets the keyboard back", b.js("document.getElementById('infoWrap').hidden&&!document.getElementById('infoWrap').classList.contains('leaving')&&document.activeElement.id==='menuBtn'"))
    click("#menuBtn"); time.sleep(1.2); mouse("mousePressed", 30, 640); mouse("mouseReleased", 30, 640); time.sleep(.7); check("a press outside shuts it", b.js("document.getElementById('infoWrap').hidden"))
    b.js("document.getElementById('menuBtn').click()"); time.sleep(.15); key("Escape", vk=27); time.sleep(.1); b.js("document.getElementById('menuBtn').click()"); time.sleep(1.2)
    check("shut and opened again in mid air: whole", b.js("!document.getElementById('infoWrap').hidden&&!document.querySelector('.ledger').classList.contains('hinge')&&getComputedStyle(document.querySelector('.ledger')).transform==='none'")); key("Escape", vk=27); time.sleep(.7)
    # ---- the stall
    cost("first opening of the stall", "openBonus()")
    check("the stall is up, five posters, the ring has the keyboard", b.js("document.querySelectorAll('#bonusWrap .bc').length") == 5 and b.js("document.activeElement.id") == "bonusClose")
    p0 = b.js("[...document.querySelectorAll('.bcprice b')].map(x=>x.textContent)"); click("#bonusBetUp"); time.sleep(.2); p1 = b.js("[...document.querySelectorAll('.bcprice b')].map(x=>x.textContent)")
    check("the bet arrows move every price and the bar", p0 != p1 and b.js("document.getElementById('bonusBetVal').textContent===fmt(bet())&&document.getElementById('betVal').textContent===fmt(bet())"), f"{p0} -> {p1}"); click("#bonusBetDown"); time.sleep(.2)
    click('.bc[data-mode="premium"] .bcbtn'); time.sleep(.2); check("the first press asks", b.js("document.querySelector('.bc[data-mode=premium] .bcbtn').textContent") == "Confirm" and not b.js("state.playing"))
    click('.bc[data-mode="fillup"] .bcbtn'); time.sleep(.2); check("another poster takes the question over", b.js("[...document.querySelectorAll('.bcbtn')].map(x=>x.textContent).join()") == "Activate,Activate,Confirm,Get,Get", b.js("[...document.querySelectorAll('.bcbtn')].map(x=>x.textContent).join()"))
    time.sleep(4.2); check("unanswered for 4 s it takes the question back", b.js("[...document.querySelectorAll('.bcbtn')].map(x=>x.textContent).join()") == "Activate,Activate,Get,Get,Get")
    b0 = b.js("state.balance"); click('.bc[data-mode="chance"] .bcbtn'); time.sleep(.2); click('.bc[data-mode="chance"] .bcbtn'); time.sleep(1.4)
    check("ACTIVATE, CONFIRM: the round starts at 3x, the mode stays on, the stall is gone", b.js("state.active") == "chance" and b.js("document.getElementById('bonusWrap').hidden"), f"charged {(b0 - b.js('RGS.state.balance')) / 1e6}")
    b.wait("!state.playing", 60); b.js("openBonus()"); time.sleep(1.2); check("its poster says so", b.js("document.querySelector('.bc[data-mode=chance] .bcbtn').textContent") == "Turn off" and b.js("getComputedStyle(document.querySelector('.bc[data-mode=chance] .bcon')).display") != "none")
    click('.bc[data-mode="chance"] .bcbtn'); time.sleep(.2); check("TURN OFF needs no second press", b.js("state.active") is None)
    b.js("window.__k=state.balance;state.balance=0;paintBonus()"); check("no balance: every poster is out of reach", b.js("[...document.querySelectorAll('.bcbtn')].every(x=>x.disabled&&x.textContent==='Low balance')")); b.js("state.balance=__k;paintBonus()")
    b.js("window.__c=MODE_COST.nitro;MODE_COST.nitro=0;paintBonus()"); check("a mode that is not offered is not hung", b.js("document.querySelectorAll('#bonusWrap .bc').length") == 4); b.js("MODE_COST.nitro=__c;paintBonus()")
    key("Escape", vk=27); time.sleep(.6); check("Escape hauls it up", b.js("document.getElementById('bonusWrap').hidden&&!document.getElementById('bonusWrap').classList.contains('leaving')"))
    b1 = b.js("state.balance"); b.js("openBonus()"); time.sleep(1.2); click('.bc[data-mode="fillup"] .bcbtn'); time.sleep(.25); click('.bc[data-mode="fillup"] .bcbtn'); time.sleep(1.3)
    check("GET, CONFIRM: the bonus is charged once at 100x and plays", b.js("state.playing") and abs(b1 - b.js("RGS.state.balance") - 100e6) < 1, (b1 - b.js("RGS.state.balance")) / 1e6)
    check("console clean", not b.js("window.__errs") and not b.console(), (b.js("window.__errs"), b.console()[:3]))
finally: b.close()
print("FAILED: " + "; ".join(bad) if bad else "all good"); sys.exit(bool(bad))
