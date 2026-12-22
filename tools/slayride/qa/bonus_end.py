"""What Santa is left doing when a bonus ends: a bonus replayed at speed, his state every 200 ms from its last seconds on.
  <python> tools/slayride/qa/bonus_end.py MODE:ID [--act epic|anticipation|g_rope|...] [--shot OUT.png]
--act: what he is put in the middle of just before the way out (a held clip waits, the rest play)."""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp  # noqa: E402

A = sys.argv[1:]
opt = lambda k: A[A.index(k) + 1] if k in A else None


def main():
    mode, ev = A[0].split(":"); act = opt("--act")
    b = cdp.Browser(1200, 675)
    try:
        b.open(cdp.replay_url(mode=mode, event=int(ev)), 1)
        if not b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60): sys.exit("replay card never ready")
        b.js("""(()=>{window.__s=[];const o=handlers.freeSpinEnd,q=handlers.fillUpEnd;const T=(typeof Trans!=='undefined')&&Trans.leave;let past=false;
          Trans.leave=u=>{const a=%s;if(a){Yeti.rest&&0;(a==='anticipation'||a.startsWith('g_'))?(a==='anticipation'?Yeti.react(a):Yeti.ready(a)):Yeti.react(a);Yeti.lookAt(-14,18)}
            return new Promise(r=>setTimeout(r,500)).then(()=>{const before=Yeti.state();window.__before={clip:before.clip,head:before.head,brutus:before.brutus,fig:before.slots.fig,held:Yeti.held()};
              return T(()=>{u();const s=Yeti.state();window.__under={clip:s.clip,head:s.head,brutus:s.brutus,held:Yeti.held()};window.__left=performance.now()})})};
          setInterval(()=>{if(!window.__left)return;const s=Yeti.state();__s.push([Math.round(performance.now()-__left),s.clip,s.head,s.brutus,s.slots.fig,s.slots.hand,Yeti.held(),World.now])},200);
          document.getElementById('replayPlay').click();setInterval(()=>{const w=document.querySelector('.bonusintro.up,.totalwin,.twin');if(w)w.click();state.skip=true},700)})()""" % json.dumps(act))
        if not b.wait("window.__left&&performance.now()-__left>4600", 170): print("never left the bonus", b.js("JSON.stringify([state.bonus,state.evi,(state.evs||[]).length])"))
        print("before  ", b.js("window.__before")); print("under   ", b.js("window.__under")); last = None
        for r in b.js("window.__s||[]"):
            if r[1:] != last: print(r); last = r[1:]
        if opt("--shot"): b.shot(opt("--shot"))
        print("errors", b.js("window.__errs||[]"), b.console()[:4])
    finally:
        b.close()


if __name__ == "__main__":
    main()
