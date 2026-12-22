/* Santa and Brutus on the page: the one figure right of the board (charrig.js, assets/santa/rig/), and which of his clips may cut
   which. What he does and when is santaplay.js; the game talks to that.

   window.Yeti = {
     mount(hostEl, { flip, headroom, base, maxFps }) -> Promise<boolean>   false when he can't be shown (no WebGL / Pixi)
     react(name) -> the clip he plays, or false   "win" "toss" "toss_many" "lose" "big_win" "mega" "epic" "bonus" "anticipation"
                 a smaller reaction never cuts a bigger one short; anticipation holds until the next react() / idle()
     act(name)   a small act of his own: only while nothing else is on
     ready(name) a feature's act, held at the moment before (g_light, g_rope, g_smoke);  go() -> ms until its contact;  snap(name) both at once, when nothing told him it was coming
     idle()      back to his quiet base;  rest() the same at once, under a cover;  look(clip), lookAt(pitch, reach): his head
     releaseAt(kind) ms from react(kind) until the coin leaves his hand;  clientPoint(name) window px ("toss" "palm" "flame"
                 "rope" "fist" "mouth" "tip");  mood(m, ms) the scene's light;  fetch(skin), wear(set) his clothes
     up() is he there and on show;  busy() is he in the middle of something;  seed(n), state(), stale(), destroy();  QA: pose() resume() only() point()
   } */
(function () {
  "use strict";
  const RANK = { win: 1, win2: 1, toss: 1, lose: 2, toss_many: 2, g_light: 2, g_rope: 2, g_smoke: 2, big_win: 3, mega: 4, epic: 5, bonus: 6 };
  let rig = null, host = null, rank = 0, until = 0, lit = null, held = null, tall = -1, eye = null;
  const Y = (window.Yeti = {});
  const now = () => performance.now();
  Y.mount = async (hostEl, opts = {}) => {
    if (rig) Y.destroy();
    if (!hostEl || !window.CharRig) return false;
    host = hostEl;
    // his box's height as the page last laid it out: up() is asked in the middle of the round's work, where measuring costs a layout
    if (eye) eye.disconnect();
    tall = -1; eye = window.ResizeObserver ? new ResizeObserver(() => { tall = host ? host.clientHeight : 0; }) : null; if (eye) eye.observe(host);
    try { rig = await CharRig.make({ host: hostEl, base: opts.base || "assets/santa/rig/", flip: !!opts.flip, headroom: opts.headroom || 1.06, maxFps: opts.maxFps || 60, skin: opts.skin || null }); } catch (e) { rig = null; }
    rank = 0; until = 0;
    if (rig && lit) { rig.tint(lit.body, 0); rig.weather(lit.flakes === undefined ? 9 : lit.flakes); }
    return !!rig;
  };
  // the scene's light on him and how hard it snows in front of him ({ body: "#rrggbb", flakes }: scenery.js Layers.mood)
  Y.mood = (m, ms) => { if (!m) return; lit = m; if (rig) { rig.tint(m.body, ms === undefined ? 900 : ms); rig.weather(m.flakes === undefined ? 9 : m.flakes); } };
  Y.up = () => !!rig && !!host && !host.hidden && (tall < 0 ? host.clientHeight : tall) > 0;
  Y.busy = () => now() < until || held !== null || !!(rig && (rig.busy("santa") || rig.busy("head")));
  let came = 0;
  const begin = (clip, r, wait, o = {}) => {
    if (!rig) return false;
    // Where in the clip he comes in: from one whole-body drawing straight into the next (BIG to MEGA, the lean to the whip), and
    // with a hand already up straight to the other drawing of it - no way back through his stance first
    const C = rig.man.clips[clip], S = rig.state().slots, A = C ? C.att : {}, K = A.fig, H = (A.hand || []).find(k => k[1] !== "belly");
    let from = o.from || 0;
    if (K && K.length > 1 && K[1][1] !== "main" && ((S.fig !== "main" && S.fig !== K[1][1]) || (S.fig === "main" && S.hand !== "belly"))) from = K[1][0] - (S.fig === "main" ? 1 : 0);
    else if (!o.from && S.fig === "main" && S.hand !== "belly" && H) from = H[0];
    if (!rig.play(clip, { wait: !!wait, from })) return false;
    came = from;
    rank = r; until = wait ? 0 : now() + rig.length(clip) - from * 1000 / rig.man.fps; held = wait ? clip : null;
    return clip;
  };
  Y.react = (name, o = {}) => {
    if (!rig) return false;
    if (name === "idle") return Y.idle();
    if (name === "anticipation") {
      if (held === "anticipation") return held;
      const c = begin("anticipation", 0, true);
      if (c) rig.play("b_rise", { wait: true });
      return c;
    }
    const r = RANK[name];
    if (!r || (now() < until && r < rank) || (held && held !== "anticipation" && r <= RANK[held])) return false;
    const c = begin(name, r);
    if (c && rig.clip("brutus") === "b_rise") rig.idle("brutus");
    return c;
  };
  Y.act = name => { if (!rig || Y.busy() || (rig.man.clips[name] && rig.man.clips[name].tracks.includes("brutus") && rig.busy("brutus"))) return false; const own = rig.man.clips[name].tracks.length === 1 && name.startsWith("b_"); return own ? rig.play(name) && name : begin(name, 0); };
  Y.ready = name => { if (!rig || (now() < until && RANK[name] < rank)) return false; return held === name ? name : begin(name, RANK[name], true); };
  Y.go = () => { if (!rig || !held) return null; const c = held, ms = rig.go(); held = null; rank = RANK[c] || 0; until = now() + ms + 700; return ms; };
  // the same act with no time to get ready: straight in on the wind-up (its drawing dissolves in under the move)
  Y.snap = name => {
    const C = rig && rig.man.clips[name];
    if (!C || !C.contact || (now() < until && RANK[name] < rank)) return null;
    if (!rig.play(name, { from: C.loop_at[1] - 1 })) return null;
    const ms = (C.contact - C.loop_at[1] + 1) * 1000 / rig.man.fps;
    held = null; rank = RANK[name]; until = now() + ms + 700;
    return ms;
  };
  Y.held = () => held;
  Y.ms = name => (rig ? rig.length(name) : 0);
  // his quiet base again: a whole-body drawing straightens up, a raised hand goes down the way its act takes it down
  Y.idle = () => {
    if (!rig) return false;
    const S = rig.state().slots, c = rig.clip("santa"), C = rig.man.clips[c], H = C && C.att.hand;
    rank = 0; until = 0; held = null;
    if (rig.clip("brutus") === "b_rise") rig.idle("brutus");
    if (S.fig !== "main") return !!begin("antic_out", 0, false, { from: S.fig === "lean" ? 0 : 6 });
    if (S.hand !== "belly" && H) {
      const back = H.filter(k => k[1] === "belly" && k[0] > 0).pop();
      if (back) { const f = rig.frame(); if (f < back[0] - 5) rig.seek(back[0] - 5); until = now() + rig.length(c) - Math.max(f, back[0] - 5) * 1000 / rig.man.fps; return true; }
    }
    return rig.idle("santa") && rig.idle("head");
  };
  // the same with no way down, for a change nobody sees (the bonus's own cover): he is simply there again
  Y.rest = () => { rank = 0; until = 0; held = null; return !!rig && rig.rest(); };
  Y.look = c => !!rig && rig.look(c);
  Y.lookAt = (r, x) => { if (rig) rig.lookAt(r, x); };
  Y.releaseAt = kind => { if (!rig) return null; const r = rig.releases(kind); return r.length ? Math.max(0, r[0] - came * 1000 / rig.man.fps) : null; };
  Y.clientPoint = name => (rig ? rig.clientPoint(name) : null);
  Y.coin = () => (rig ? rig.clientCoin() : null);            // the coin on his thumb, where it is and how wide (window px)
  Y.emit = k => { if (rig) rig.emit(k); };
  Y.fetch = sk => (rig ? rig.fetch(sk) : Promise.resolve(null));
  Y.wear = set => !!rig && rig.wear(set);
  Y.seed = n => { if (rig) rig.seed(n); };
  Y.state = () => (rig ? rig.state() : null);
  Y.fig = () => (rig && rig.fig ? rig.fig() : null);         // the whole-body drawing on show: main | lean | laugh | rain | rodeo | whip
  Y.stale = () => !!(rig && rig.stale());
  Y.destroy = () => { if (rig) rig.destroy(); rig = null; rank = 0; until = 0; held = null; };
  // QA: the clock stops on a frame of a clip until resume(); draw only these pieces; a point (art px)
  Y.pose = (clip, f) => !!rig && rig.pose(clip, f);
  Y.resume = () => { if (rig) rig.resume(); };
  Y.only = names => { if (rig) rig.only(names); };
  Y.point = name => (rig ? rig.point(name) : null);
})();
