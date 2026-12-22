"""Record what the game really sounds like: headless Chrome plays a scene, a worklet on the effects bus and the music bus
keeps the samples, and every sound started is logged with its time. Then the mix is measured. Needs rgs/mock_rgs.py.

  python tools/slayride/qa/soundtap.py OUT SCENE [--port 8915] [--secs 16] [--extra "&x=1"] [--aac] [--phone]

SCENE  spin:N            N live base spins          replay:MODE:ID    a book (base 28457, premium 5, midnight 0, ...)
       js:FILE           a snippet run in the game
Writes OUT/<scene>_sfx.wav, _music.wav, _log.json and prints: loudness of each bus, peaks, the most sounds at once,
the most copies of one cue at once, the share of the busiest second that sits in 150-500 Hz (mud), the calls."""
import base64, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sfx'))
A_ = sys.argv[1:]
def opt(k, d):
    if k not in A_: return d
    i = A_.index(k); A_.pop(i); return A_.pop(i)
PHONE = '--phone' in A_ and not A_.remove('--phone')
AAC = '--aac' in A_ and not A_.remove('--aac')
PORT, SECS, EXTRA = opt('--port', '8915'), opt('--secs', None), opt('--extra', '')
os.environ['SLOT_MOCK'] = f'http://localhost:{PORT}'
import numpy as np
import cdp, audio as A

HOOK = r"""
window.__errs=[];addEventListener('error',e=>__errs.push(String(e.message)));addEventListener('unhandledrejection',e=>__errs.push('rejection: '+e.reason));
"""
TAP = r"""
(async()=>{
 const c=actx, src=`class T extends AudioWorkletProcessor{constructor(){super();this.b=[];this.n=0}process(i){const o=new Int16Array(128*4);
  for(let k=0;k<2;k++){const a=i[k]&&i[k][0],b=(i[k]&&i[k][1])||a;if(a)for(let j=0;j<128;j++){o[j*4+k*2]=Math.max(-1,Math.min(1,a[j]))*32767;o[j*4+k*2+1]=Math.max(-1,Math.min(1,b[j]))*32767}}
  this.b.push(o);if(this.b.length>=375){const x=new Int16Array(this.b.length*512);this.b.forEach((q,z)=>x.set(q,z*512));this.port.postMessage(x.buffer,[x.buffer]);this.b=[]}return true}}registerProcessor('tapx',T)`;
 await c.audioWorklet.addModule(URL.createObjectURL(new Blob([src],{type:'text/javascript'})));
 const t=new AudioWorkletNode(c,'tapx',{numberOfInputs:2,numberOfOutputs:1});window.__pcm=[];t.port.onmessage=e=>__pcm.push(e.data);
 sfxBus.connect(t,0,0);(window.SoundWorld&&SoundWorld._music?SoundWorld._music():musicBus).connect(t,0,1);t.connect(c.destination);
 window.__log=[];window.__live=0;const names=new Map();
 const nameOf=b=>{if(!names.has(b)){for(const k in sfxBuf)names.set(sfxBuf[k],k);if(window.SoundWorld&&SoundWorld._bufs)for(const [k,v] of Object.entries(SoundWorld._bufs()))names.set(v,k)}return names.get(b)||(b&&b.duration>20?'(music '+b.duration.toFixed(1)+')':'?')};
 const st=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(w,...r){const e={t:+Math.max(c.currentTime,w||0).toFixed(3),n:nameOf(this.buffer),r:+this.playbackRate.value.toFixed(3),d:this.loop?null:+(this.buffer?this.buffer.duration/this.playbackRate.value:0).toFixed(3)};__log.push(e);this.addEventListener('ended',()=>{e.end=+c.currentTime.toFixed(3)});return st.call(this,w,...r)};
 window.__t0=c.currentTime;return 1})()
"""


def click(b, x, y):
    for t in ('mousePressed', 'mouseReleased'):
        b.ws.call('Input.dispatchMouseEvent', type=t, x=x, y=y, button='left', clickCount=1)


def main():
    out, sc = A_[0], A_[1]
    os.makedirs(out, exist_ok=True)
    k, _, arg = sc.partition(':'); name = sc.replace(':', '_').replace('/', '_').replace('\\', '_')
    b = cdp.Browser(1200, 675)
    try:
        if PHONE:      # (the phone tier: the music streams through one element, the effects are mono at 32 kHz)
            b.ws.call('Emulation.setDeviceMetricsOverride', width=844, height=390, deviceScaleFactor=2, mobile=True)
            b.ws.call('Emulation.setUserAgentOverride', userAgent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1')
            b.ws.call('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=5)
        b.preload(HOOK + ("HTMLMediaElement.prototype.canPlayType=()=>'';" if AAC else ''))      # (--aac: a browser with no Opus, an old iPhone)
        if k == 'replay':
            mode, ev = arg.split(':'); b.open(cdp.replay_url(mode=mode, event=int(ev), extra=EXTRA), 1)
            if not b.wait("(()=>{const p=document.getElementById('replayPlay');return p&&!p.hidden&&(!document.getElementById('intro')||document.getElementById('intro').classList.contains('gone'))})()", 60): raise RuntimeError('replay card never ready')
            click(b, 6, 6)
        else:
            b.open(cdp.game_url(extra=EXTRA), 1)
            if not b.wait("!!document.querySelector('.features.up')", 60): raise RuntimeError('feature cards never came up')
            time.sleep(1); click(b, 420 if PHONE else 600, 200 if PHONE else 330)
            b.wait("!document.querySelector('.features') && RGS.state.authenticated && !state.playing", 30)
        if not b.wait("!!actx && actx.state==='running'", 10): raise RuntimeError('no audio context')
        b.wait("Object.keys(sfxBuf).length>" + ("40" if PHONE else "200"), 25)
        b.js(TAP); time.sleep(.8)
        if k == 'spin':
            n = int(arg or 1); js = f"(async()=>{{for(let i=0;i<{n};i++){{while(state.playing)await new Promise(r=>setTimeout(r,30));document.getElementById('spinBtn').click();await new Promise(r=>setTimeout(r,400))}}}})()"
        elif k == 'replay': js = "document.getElementById('replayPlay').click();setInterval(()=>{const w=document.querySelector('.bonusintro.up');if(w)w.click()},2600)"   # (a bonus's intro waits for a press)
        else: js = open(arg, encoding='utf-8').read()
        b.js('setTimeout(()=>{' + js + '},10);1', await_=False)
        time.sleep(float(SECS or (5 * int(arg or 1) if k == 'spin' else 16)))
        n = b.js('__pcm.length'); raw = b''
        for i in range(n):
            raw += base64.b64decode(b.js(f"(()=>{{const u=new Uint8Array(__pcm[{i}]);let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)}})()"))
        log, t0, sr, errs = b.js('__log'), b.js('__t0'), b.js('actx.sampleRate'), b.js('__errs') + b.console()[:5]
        notes = b.js('window.__notes||null')      # (a snippet may leave notes of its own)
    finally:
        b.close()
    x = np.frombuffer(raw, '<i2').reshape(-1, 4).astype(float) / 32768
    s, m = x[:, :2], x[:, 2:]
    A.write_wav(os.path.join(out, name + '_sfx.wav'), s, sr); A.write_wav(os.path.join(out, name + '_music.wav'), m, sr)
    for e in log: e['t'] = round(e['t'] - t0, 3); e['end'] = round(e['end'] - t0, 3) if 'end' in e else None
    json.dump(log, open(os.path.join(out, name + '_log.json'), 'w'))
    report(name, s, m, sr, log, errs)
    if notes: print(json.dumps(notes, indent=0))


def report(name, s, m, sr, log, errs):
    ev = [e for e in log if not e['n'].startswith('(music')]
    span = lambda e: (e['t'], e['end'] if e['end'] else e['t'] + (e['d'] or 1))
    pts = sorted({e['t'] for e in ev}); base = lambda n: n.rsplit('_', 1)[0] if n.rsplit('_', 1)[-1].isdigit() else n
    most, same = (0, 0, ''), (0, 0, '')
    for t in pts:
        on = [base(e['n']) for e in ev if span(e)[0] <= t < span(e)[1]]
        if len(on) > most[0]: most = (len(on), t, ' '.join(sorted(on)))
        for q in set(on):
            if on.count(q) > same[0]: same = (on.count(q), t, q)
    w = sr; e = np.square(s).mean(1); c = np.r_[0, np.cumsum(e)]; i = int(np.argmax(c[w:] - c[:-w])); y = s[i:i + w].mean(1)
    P = np.abs(np.fft.rfft(y)) ** 2; f = np.fft.rfftfreq(len(y), 1 / sr); band = lambda a, b: 100 * P[(f >= a) & (f < b)].sum() / P.sum()
    calls = {}
    for q in ev: calls[base(q['n'])] = calls.get(base(q['n']), 0) + 1
    both = s + m; tunes = [(e['t'], e['n']) for e in log if e['n'].startswith('(music')]
    print(json.dumps(dict(scene=name, seconds=round(len(s) / sr, 1), sfx_lufs=round(A.lufs(s, sr), 1), music_lufs=round(A.lufs(m, sr), 1), sfx_peak=round(A.peak_db(s), 1),
          music_peak=round(A.peak_db(m), 1), mix_peak=round(A.peak_db(both), 1), sounds=len(ev), most_at_once=most[:2], voices=most[2], most_copies=same,
          busiest_second=dict(at=round(i / sr, 1), lufs=round(A.lufs(s[i:i + w], sr), 1), low=round(band(20, 150)), mud=round(band(150, 500)), mid=round(band(500, 2000)), high=round(band(2000, 8000)), top=round(band(8000, 24000))),
          calls=dict(sorted(calls.items(), key=lambda t: -t[1])), music=tunes, errors=errs), indent=1))


main()
