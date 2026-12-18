/* High Peaks: the yeti (2026-11-19) - an original cartoon yeti in ski gear with a joint, his snowboard stuck in the snow
   beside him. A live cut-out rig made in Blender (tools/highpeaks/yeti/), posed every frame by charrig.js.

   window.Yeti = {
     mount(hostEl, { flip, headroom, base, maxFps }) -> Promise<boolean>  false when he can't be shown (no WebGL/Pixi)
     react(name) -> boolean   "win" | "toss" | "big_win" | "shove" | "bonus" | "lose" | "anticipation" | "idle"
                              anticipation LOOPS (he leans in, sweats, grips his board) until react()/idle() is called;
                              the others play once and ease back into the idle. A smaller reaction never cuts a bigger
                              one short (bonus > big_win > lose > win); anticipation and idle always cut in.
     idle()                   back to the idle loop
     destroy()
     state()                  { clip, hold, frame, ... } for debugging
     (2026-12-17)
     react("toss_many")       the handful: he hefts a fistful of coins and lobs it underhand at the sacks, his hand
                              flying open as they leave it (rank 2)
     releaseAt(kind, i = 0)   ms after react(kind) that the i-th thing leaves his hand (toss 367, shove 500/1033/1533,
                              toss_many 700), or null
     releases(kind)           all of them, [ms, ...]
     clipPoint(name, kind, ms) where a point will be on the page (window px) that long into the clip, where he stands
                              now: clipPoint("palm", "toss_many", releaseAt("toss_many")) - where the coins leave
     clientPoint("palm")      the same, now ("toss": the coin on his thumb; "palm": the middle of his fist / palm)
     face(look, ms = 250)     hold a look over whatever plays, eased: Santa "grin" "laugh" "surprise" "scowl" "squint"
                              "smug", Brutus "happy" "alert" "growl" "snarl", or { channel: weight }; face(null) gives
                              the faces back to the clips (every clip already brings its own expressions)
     seed(n)                  the blinks' random from now on (book data: a replay blinks alike)
   }
   His box: he stands on the host element's bottom edge (the bottom of his snow mound), centred, his standing figure
   (pom-pom to snow) = the box's height / headroom; his canvas overflows the box (smoke, sparks, arms up) and takes no
   pointer events. As drawn he faces a little to the viewer's LEFT: put him right of the board, or pass flip: true.
   charReact in index.html can call Yeti.react(kind) directly. */
(function () {
  "use strict";
  // (toss: he flicks a coin into one of his sacks, his reaction to a win; shove: the armfuls before a sack bursts -
  // index.html Sacks)
  const RANK = { win: 1, toss: 1, lose: 2, toss_many: 2, big_win: 3, shove: 3, bonus: 4 };
  let rig = null, rank = 0, until = 0, mounting = null;
  const Y = (window.Yeti = {});

  Y.mount = async (hostEl, opts = {}) => {
    if (rig) Y.destroy();
    if (!hostEl || !window.CharRig) return false;
    mounting = CharRig.make({ host: hostEl, base: opts.base || "assets/santa/rig/", flip: !!opts.flip,
                              headroom: opts.headroom || 1.06, maxFps: opts.maxFps || 60, hide: opts.hide || [], ground: opts.ground || null,
                              move: opts.move || null });
    try { rig = await mounting; } catch (e) { rig = null; }
    mounting = null;
    rank = 0; until = 0;
    if (rig && lit) { rig.tint(lit.body, lit.ground, 0, lit.shade); rig.weather(lit.flakes === undefined ? 9 : lit.flakes); }
    return !!rig;
  };
  // the scene's light on him, on the snow he stands in and on his shadow, and how hard it is snowing in front of him
  // ({ body, ground, shade: "#rrggbb", flakes }; layers.js Layers.mood)
  let lit = null;
  Y.mood = (m, ms) => {
    if (!m) return;
    lit = m;
    if (rig) { rig.tint(m.body, m.ground, ms === undefined ? 900 : ms, m.shade); rig.weather(m.flakes === undefined ? 9 : m.flakes); }
  };
  Y.react = name => {
    if (!rig) return false;
    if (name === "idle") return Y.idle();
    if (name === "anticipation") {
      rank = 0; until = 0;
      return rig.play("anticipation", { hold: true });
    }
    const r = RANK[name];
    if (!r) return false;
    const now = performance.now();
    if (now < until && r < rank) return false;     // a bigger reaction is still playing
    if (!rig.play(name)) return false;
    rank = r; until = now + rig.length(name);
    return true;
  };
  Y.idle = () => {
    if (!rig) return false;
    rank = 0; until = 0;
    return rig.idle();
  };
  Y.destroy = () => { if (rig) rig.destroy(); rig = null; rank = 0; until = 0; };
  Y.state = () => (rig ? rig.state() : null);
  Y.stale = () => !!(rig && rig.stale && rig.stale());      // his atlas is too coarse for the size he is shown at now
  Y.pose = (clip, f) => { if (rig) rig.pose(clip, f); };   // QA: the clock stops on a frame of a clip...
  Y.resume = () => { if (rig) rig.resume(); };               // ...until react() / idle() / resume()
  Y.only = names => { if (rig) rig.only(names); };          // QA: draw only these pieces
  Y.point = name => (rig ? rig.point(name) : null);          // QA: a bone point now (art px): tip, end, lips, mouth, brow
  Y.clientPoint = name => (rig && rig.clientPoint ? rig.clientPoint(name) : null);   // the same point on the page (window px): "toss", the hand a coin leaves
  Y.emberAt = () => (rig ? rig.emberAt() : null);            // QA: where the ember is drawn (art px)
  // (2026-12-17) the handful's release and the faces
  Y.releases = kind => (rig && rig.releases ? rig.releases(kind) : []);
  Y.releaseAt = (kind, i = 0) => { const r = Y.releases(kind); return r.length > i ? r[i] : null; };
  Y.clipPoint = (name, kind, ms = 0) => (rig && rig.clipPoint ? rig.clipPoint(name, kind, ms * ((rig.man && rig.man.fps) || 30) / 1000) : null);
  Y.face = (look, ms) => !!(rig && rig.face && rig.face(look, ms));
  Y.faces = () => (rig && rig.faces ? rig.faces() : []);
  Y.seed = n => { if (rig && rig.seed) rig.seed(n); };
  Y.blink = () => { if (rig && rig.blink) rig.blink(); };     // QA: both blink now
  Y.faceState = () => (rig && rig.faceState ? rig.faceState() : null);
})();
