/* Santa and Brutus on the page: the one figure right of the board (charrig.js, assets/santa/rig/), and which of his clips may cut
   which. What he does and when is santaplay.js; the game talks to that.

   window.Yeti = {
     mount(hostEl, { flip, headroom, base, maxFps }) -> Promise<boolean>   false when he can't be shown (no WebGL / Pixi)
     react(name) -> the clip he plays, or false   "win" "toss" "toss_many" "lose" "big_win" "mega" "epic" "bonus" "anticipation"
                 a smaller reaction never cuts a bigger one short; anticipation holds until the next react() / idle()
     act(name)   a small act of his own: only while nothing else is on
     ready(name) a feature's act, held at the moment before (g_light, g_rope, g_smoke);  go() -> ms until its contact;  snap(name) both at once, when nothing told him it was coming
     idle()      back to his quiet base;  look(clip), lookAt(pitch, reach): his head
     releaseAt(kind) ms from react(kind) until the coin leaves his hand;  clientPoint(name) window px ("toss" "palm" "flame"
                 "rope" "fist" "mouth" "tip");  mood(m, ms) the scene's light;  fetch(skin), wear(set) his clothes
     up() is he there and on show;  busy() is he in the middle of something;  seed(n), state(), stale(), destroy();  QA: pose() resume() only() point()
   } */
(function () {
  "use strict";
  const RANK = { win: 1, win2: 1, toss: 1, toss_cool: 1, lose: 2, toss_many: 2, g_light: 2, g_rope: 2, g_smoke: 2, big_win: 3, mega: 4, epic: 5, bonus: 6 };
  let rig = null, host = null, rank = 0, until = 0, lit = null, thrown = null, held = null;
  const Y = (window.Yeti = {});
  const now = () => performance.now();
  Y.mount = async (hostEl, opts = {}) => {
    if (rig) Y.destroy();
    if (!hostEl || !window.CharRig) return false;
    host = hostEl;
    try { rig = await CharRig.make({ host: hostEl, base: opts.base || "assets/santa/rig/", flip: !!opts.flip, headroom: opts.headroom || 1.06, maxFps: opts.maxFps || 60, skin: opts.skin || null }); } catch (e) { rig = null; }
    rank = 0; until = 0;
    if (rig && lit) { rig.tint(lit.body, 0); rig.weather(lit.flakes === undefined ? 9 : lit.flakes); }
    return !!rig;
  };
  // the scene's light on him and how hard it snows in front of him ({ body: "#rrggbb", flakes }: scenery.js Layers.mood)
  Y.mood = (m, ms) => { if (!m) return; lit = m; if (rig) { rig.tint(m.body, ms === undefined ? 900 : ms); rig.weather(m.flakes === undefined ? 9 : m.flakes); } };
  Y.up = () => !!rig && !!host && !host.hidden && host.clientHeight > 0;
  Y.busy = () => now() < until || held !== null || !!(rig && (rig.busy("santa") || rig.busy("head")));
  const begin = (clip, r, wait) => {
    if (!rig) return false;
    // from one whole-body drawing straight into the next (BIG to MEGA, the lean to the whip): no way back through his stance
    const K = (rig.man.clips[clip] || { att: {} }).att.fig, on = rig.state().slots.fig;
    const from = K && K.length > 1 && K[1][1] !== "main" && on !== "main" && on !== K[1][1] ? K[1][0] - 1 : 0;
    if (!rig.play(clip, { wait: !!wait, from })) return false;
    rank = r; until = wait ? 0 : now() + rig.length(clip); held = wait ? clip : null;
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
    if (c && name.startsWith("toss")) thrown = c;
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
  // his quiet base again: out of the lean he straightens up; anything else eases over
  Y.idle = () => {
    if (!rig) return false;
    const lean = rig.state().slots.fig === "lean";
    rank = 0; until = 0; held = null;
    if (rig.clip("brutus") === "b_rise") rig.idle("brutus");
    return lean ? !!begin("antic_out", 0) : rig.idle("santa") && rig.idle("head");
  };
  Y.look = c => !!rig && rig.look(c);
  Y.lookAt = (r, x) => { if (rig) rig.lookAt(r, x); };
  Y.releaseAt = kind => { if (!rig) return null; const r = rig.releases(kind === "toss" && thrown ? thrown : kind); return r.length ? r[0] : null; };
  Y.clientPoint = name => (rig ? rig.clientPoint(name) : null);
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
