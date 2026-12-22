/* Santa runs this game (rework 2026-12-22). What he does, and when: his small acts, where he looks, and the board's features
   that come from his hands. His motion is Blender's (tools/slayride/chars/santa_acts.py), played by charrig.js / yeti.js; this
   file picks the clips, leans his head, and carries the ember, the cord and the smoke from him to the board.

   window.SantaPlay = {
     react(kind)          the round's moments: win, lose, bonus, anticipation, count (a win screen's figure starts running)
     tier(i)              a win screen's headline lands: 0 BIG (he laughs himself off his heels), 1 MEGA (everything goes up in
                          the air), 2 EPIC (he is on the reindeer)
     cue(ev)              the event after this one: he gets the lighter, the cord or the cigar out for it in good time
     lighter(cell)        -> Promise at the CONTACT: the ember he flicked has landed on the cell; null: he can't, use the old wait
     cracker(cell, gold)  -> Promise at the contact: he has hauled the cord and it lets go; null as above
     draw(), smoke(col)   the bong: he takes the draw; then rolls the smoke into the column -> Promise as it gets there, or null
     column(r), at(el)    his eyes: a column has landed / the cell that pays;  spin() a new round
     home(covered)        a bonus is over: nothing of it is left in him (covered: at once, under the way out)
     seed(n)              his choices from here on (a replay plays the same acts)
   }
   Every promise is bounded (LIMIT) and resolves at once under Rapid, Skip, reduced motion or when he is not on the screen. */
(function () {
  "use strict";
  const SP = (window.SantaPlay = {});
  const LIMIT = 900;
  const quick = () => state.skip || $("turbo").checked || document.hidden || (typeof REDUCED_MOTION !== "undefined" && REDUCED_MOTION);
  const can = () => !!window.Yeti && Yeti.up() && !quick();
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const centre = el => { const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height }; };
  const pace = () => Math.max(.7, Math.min(1.2, tempo() / .82));

  // ---- his dice: seeded, so a replay plays the same acts at the same moments
  // (two of them: his small acts run on the clock, his part in the round on its events, and neither may shift the other)
  const dice = n => { let s = n; const f = () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646; f.set = v => { s = (Math.abs(v | 0) % 2147483645) + 1; f(); }; return f; };
  const rnd = dice((Date.now() % 2147483645) + 1), cast = dice((Date.now() % 2147480000) + 77);
  SP.seed = n => { rnd.set(n); cast.set(n * 31 + 7); last = null; if (window.Yeti) Yeti.seed(n); plan(3200); };

  // ---- where he looks: the head turns with a clip (g_look the board, g_front you, g_peer over his glasses), and leans a little
  // toward the very spot
  let gazeT = 0;
  const lean = (p, ms) => {
    const h = p && Yeti.clientPoint("mouth");
    clearTimeout(gazeT);
    if (!h) { Yeti.lookAt(0, 0); return; }
    const a = Math.atan2(p.y - h.y, Math.max(40, h.x - p.x)) * 57.3, d = Math.min(1, Math.max(0, (h.x - p.x) / innerWidth) * 1.6);
    Yeti.lookAt(Math.max(-17, Math.min(16, -a * .55)), 4 + 16 * d);
    if (ms) gazeT = setTimeout(() => Yeti.lookAt(0, 0), ms);
  };
  SP.at = el => { if (!can() || !el) return; Yeti.look("g_look"); lean(centre(el), 1500); };
  SP.column = r => requestAnimationFrame(() => {                  // (in the frame's own turn: asked from the landing's timer it laid the page out once more)
    if (!can()) return;
    if (due && r >= REELS - 3) { const ev = due; due = null; prepare(ev); return; }
    const b = $("board").getBoundingClientRect();
    lean({ x: b.left + b.width * (r + .5) / REELS, y: b.top + b.height * (.86 - .03 * r) }, 520);
  });
  SP.spin = () => {
    if (!window.Yeti || !Yeti.up()) return;
    plan(6500);
    Yeti.look("g_look");
    if (Yeti.busy()) { Yeti.act.now = null; Yeti.idle(); }        // (nothing he was doing holds up the game)
  };

  // ---- his small acts: one at a time, never the same twice running, at uneven gaps, only while the game waits
  const ACTS = { cigar: 3, watch: 2, ring: 2, tug: 2.4, scratch: 2, eye: 2.2, beckon: 1.6, flip: .9, stare: 2.2, b_snow: 2.6, b_paw: 1.8, b_bark: .8, b_smug: 1, front: 2.4 };
  const HIS = { naughty: { list: 6 }, nog: { mug: 6 }, snowed: { b_snow: 4 }, stash: { scratch: 2 } };        // a world's own
  let last = null, before = null, actT = 0;
  const world = () => document.documentElement.dataset.world || "base";
  function plan(ms) { clearTimeout(actT); actT = setTimeout(beat, ms === undefined ? 1500 + 3200 * rnd() * rnd() + 700 * rnd() : ms); }
  function beat() {
    if (!can() || Yeti.busy()) { plan(1800); return; }
    if (state.playing) {                                              // while the reels run only Brutus has time of his own
      if (rnd() < .35) Yeti.act(["b_paw", "b_snow", "b_smug"][Math.floor(rnd() * 3)]);
      plan(); return;
    }
    const W = Object.assign({}, ACTS), own = HIS[world()] || {};
    for (const k in own) W[k] = (W[k] || 0) + own[k];
    delete W[last]; if (rnd() < .7) delete W[before];
    let x = rnd() * Object.values(W).reduce((a, b) => a + b, 0), pick = null;
    for (const k in W) { x -= W[k]; if (x <= 0) { pick = k; break; } }
    before = last; last = pick;
    if (pick === "front") {                                           // he has noticed you are still there
      Yeti.look("g_front"); clearTimeout(gazeT);
      gazeT = setTimeout(() => Yeti.look("g_look"), 1500 + 2400 * rnd());
      plan(2300 + 1900 * rnd()); return;
    }
    if (pick === "beckon" || pick === "scratch" && rnd() < .5) { Yeti.look("g_front"); gazeT = setTimeout(() => Yeti.look("g_look"), 3300); }
    Yeti.act.now = Yeti.act(pick);
    const len = Yeti.act.now ? Yeti.ms(pick) : 600;
    setTimeout(() => { Yeti.act.now = null; }, len);
    plan(len + 500 + 3400 * rnd() * rnd());
  }

  // ---- his sounds, on the frames the clips name (soundworld.js); from where he stands, softer when it is only an idle act
  if (window.CharRig) CharRig.sound = cue => {
    if (!window.SoundWorld || !Yeti.up()) return;
    const b = $("yetiBox").getBoundingClientRect();
    SoundWorld.cue(cue, { pan: Math.max(-1, Math.min(1, (b.left + b.width / 2) / innerWidth * 2 - 1)) * .7, vol: Yeti.act.now ? .62 : 1 });
  };

  // ---- the round's moments
  SP.react = kind => {
    if (!window.Yeti || !Yeti.up()) return false;
    plan(5000);
    if (kind === "count") { if (!quick()) { Yeti.look("g_peer"); Yeti.act("b_rise"); } return true; }
    if (kind === "win") return Yeti.react(cast() < .5 ? "win" : "win2");
    if (kind === "lose") { const c = Yeti.react("lose"); if (c) setTimeout(() => Yeti.act("b_smug"), 1500); return c; }
    return Yeti.react(kind);
  };
  SP.tier = i => { if (!window.Yeti || !Yeti.up()) return; plan(6500); Yeti.look("g_look"); Yeti.react(["big_win", "mega", "epic"][i] || "epic"); };
  // a single coin: always off his thumb, where it can be seen
  SP.toss = () => Yeti.react("toss");
  // after a throw his eyes go up to the sack
  SP.sack = el => { if (can() && el) lean(centre(el), 1100); };

  // ---- the layer his things cross to the board on: one canvas over the page, there only while something is in the air
  let cv = null, g = null, raf = 0, dpr = 1;
  const live = [];
  const art = {};
  const load = (k, src) => { const im = new Image(); im.src = src; art[k] = im; };
  const streak = (() => {                                             // the ember dragged along its flight (a 180 degree shutter's worth)
    let c = null;
    return () => {
      if (c) return c;
      c = document.createElement("canvas"); c.width = 160; c.height = 48;
      const x = c.getContext("2d");
      for (let i = 0; i < 26; i++) { const u = i / 25, r = 5 + 15 * u, q = x.createRadialGradient(18 + 116 * u, 24, 0, 18 + 116 * u, 24, r); q.addColorStop(0, `rgba(255,${170 + 60 * u | 0},${80 + 90 * u | 0},${.05 + .22 * u})`); q.addColorStop(1, "rgba(255,96,20,0)"); x.fillStyle = q; x.fillRect(0, 0, 160, 48); }
      return c;
    };
  })();
  function layer() {
    if (!cv) { cv = document.createElement("canvas"); cv.className = "santafx"; cv.setAttribute("aria-hidden", "true"); Object.assign(cv.style, { position: "fixed", inset: "0", width: "100%", height: "100%", zIndex: "29", pointerEvents: "none" }); g = cv.getContext("2d"); }
    dpr = Math.min(1.5, window.devicePixelRatio || 1);
    const w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    if (!cv.isConnected) document.body.appendChild(cv);
    if (!raf) raf = requestAnimationFrame(step);
  }
  function step(t) {
    raf = 0;
    const now = Math.max(t, performance.now());
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    for (let i = live.length - 1; i >= 0; i--) if (!live[i](now)) live.splice(i, 1);
    if (live.length) raf = requestAnimationFrame(step); else cv.remove();
  }
  const run = fn => { live.push(fn); layer(); };
  const bounded = (p, limit = LIMIT) => Promise.race([p, wait(limit)]);
  // a drawn flame: a teardrop with an ink edge, lying along its flight
  const drop = (x, y, r, a, k) => {
    g.save(); g.translate(x, y); g.rotate(a);
    const sh = (q, c) => { g.fillStyle = c; g.beginPath(); g.moveTo(-q * 2.6 * k, 0); g.quadraticCurveTo(-q * .7, -q * 1.05, 0, -q); g.arc(0, 0, q, -Math.PI / 2, Math.PI / 2); g.quadraticCurveTo(-q * .7, q * 1.05, -q * 2.6 * k, 0); g.fill(); };
    sh(r + 1.8, "#2a0c08"); sh(r, "#f2590f"); sh(r * .68, "#ffb01e"); sh(r * .36, "#fff3b8");
    g.restore();
  };

  // the ember: off the lighter's flame, a real throw onto the middle of its cell
  function throwEmber(from, to, ms) {
    return new Promise(done => {
      const t0 = performance.now(), T = ms, up = Math.max(26, Math.abs(from.x - to.x) * .16), size = Math.max(7, to.h * .13);
      const at = u => ({ x: from.x + (to.x - from.x) * u, y: from.y + (to.y - from.y) * u - 4 * up * u * (1 - u) });
      const bits = [];
      run(now => {
        const u = Math.max(0, (now - t0) / T);
        if (u < 1 && !state.skip) {
          const p = at(u), q = at(Math.max(0, u - .02)), a = Math.atan2(p.y - q.y, p.x - q.x), v = Math.hypot(p.x - q.x, p.y - q.y) / (.02 * T) * 16.7;
          g.globalCompositeOperation = "lighter";
          const L = Math.max(size * 5, Math.min(170, v * 1.6 + size * 3));
          g.save(); g.translate(p.x, p.y); g.rotate(a); g.drawImage(streak(), -L * .86, -size * 1.7, L, size * 3.4); g.restore();
          g.globalCompositeOperation = "source-over";
          drop(p.x, p.y, size, a, 1 + Math.min(1.2, v / 40));
          if (bits.length < 14 && Math.random() < .7) bits.push({ x: p.x, y: p.y, vx: (Math.random() - .5) * 90, vy: -20 - 60 * Math.random(), t: now });
        } else if (done) { if (window.SoundWorld) SoundWorld.cue("santa_catch"); done(); done = null; }
        for (const b of bits) { const s = (now - b.t) / 1000; if (s < .3) { const r = size * .3 * (1 - s / .3); g.fillStyle = "#2a0c08"; g.beginPath(); g.arc(b.x + b.vx * s, b.y + b.vy * s + 300 * s * s, r + 1, 0, 6.283); g.fill(); g.fillStyle = "#ffa21a"; g.beginPath(); g.arc(b.x + b.vx * s, b.y + b.vy * s + 300 * s * s, r, 0, 6.283); g.fill(); } }
        return u < 1.35 && !(state.skip && !done);
      });
    });
  }

  // the cord from his fist to the cracker: the drawn rope laid along a sagging line; let go, its end flies back to him
  let rope = null;
  function cord(cell) {
    if (rope) rope.off = true;
    const me = rope = { t0: performance.now(), pull: 0, free: 0, off: false, last: null };
    run(now => {
      const a = Yeti.clientPoint("rope") || me.last;
      if (!a || me.off || now - me.t0 > 6000 || state.skip) { if (rope === me) rope = null; return false; }
      me.last = a;
      const c = centre(cell), grow = Math.min(1, (now - me.t0) / 170), e = 1 - (1 - grow) ** 3;
      let end = { x: a.x + (c.x + c.w * .3 - a.x) * e, y: a.y + (c.y - a.y) * e - Math.sin(Math.PI * Math.min(1, grow)) * 40 * (1 - grow) }, sag = 26 * (1 - me.pull) + 3;
      if (me.free) {
        const u = Math.min(1, (now - me.free) / 210);
        end = { x: end.x + (a.x - end.x) * u * u, y: end.y + (a.y - end.y) * u - 46 * Math.sin(Math.PI * u) }; sag = 40 * u;
        if (u >= 1) { if (rope === me) rope = null; return false; }
      }
      const im = art.rope, n = 14, th = Math.max(7, c.h * .16);
      if (!im || !im.naturalWidth) return true;
      const pt = u => ({ x: a.x + (end.x - a.x) * u, y: a.y + (end.y - a.y) * u + sag * 4 * u * (1 - u) * .5 + (me.pull && !me.free ? Math.sin(now / 9 + u * 9) * 1.2 * Math.sin(Math.PI * u) : 0) });
      const D = Math.hypot(end.x - a.x, end.y - a.y), k = th / im.naturalHeight, tw = im.naturalWidth * k;
      let along = 0;
      for (let i = 0; i < n; i++) {
        const p = pt(i / n), q = pt((i + 1) / n), l = Math.hypot(q.x - p.x, q.y - p.y);
        g.save(); g.translate(p.x, p.y); g.rotate(Math.atan2(q.y - p.y, q.x - p.x));
        let x = 0;
        while (x < l) { const o = (along + x) % tw, w = Math.min(l - x, tw - o); if (w <= .05) break; g.drawImage(im, o / k, 0, w / k, im.naturalHeight, x - .4, -th / 2, w + .8, th); x += w; }
        along += l;
        g.restore();
      }
      return D > 1 || true;
    });
    return me;
  }

  // the smoke he blows: Blender's puffs (smokefx.js), rolling one over the other from his lips down into the column
  function roll(from, to, ms) {
    const N = 13, kinds = ["billow_a", "billow_b"], t0 = performance.now(), size = Math.max(46, to.w * .92);
    run(now => {
      let on = false;
      for (let i = 0; i < N; i++) {
        const u = (now - t0 - i * 34 * pace()) / ms;
        if (u < 0) { on = true; continue; }
        if (u >= 1.3) continue;
        on = true;
        const v = Math.min(1, u), e = 1 - (1 - v) ** 1.7, side = i % 2 ? 1 : -1;
        const x = from.x + (to.x - from.x) * e + side * 7 * e * Math.sin(u * 6 + i), y = from.y + (to.y - from.y) * e ** 2.2 - 30 * Math.sin(Math.PI * v) + side * 9 * e;
        if (window.FX && FX.smokeAt) { FX.smokeAt(g, .10 + .52 * u, x, y, to.w * (.20 + .34 * e) * (.8 + .12 * (i % 4)), side, side * (.2 + .8 * u), u > 1 ? 1 - (u - 1) / .3 : Math.min(1, u * 8)); continue; }   // the bong's own simulated smoke (effects.js): it goes into the glass as what is in it
        const k = kinds[i % 2], c = window.SmokeFX && SmokeFX.clips[k];
        if (!c) continue;
        const z = size * (.34 + .9 * e) * (.85 + .1 * (i % 4)) / (c.info.fh * .62), t = .1 + .46 * u + (u > 1 ? (u - 1) * 1.3 : 0);
        g.save(); g.translate(x, y); g.rotate(side * (.3 + 1.5 * u)); if (i % 3 === 0) g.scale(-1, 1);
        SmokeFX.draw(g, k, Math.min(.99, t), -52 * z, 44 * z, z); g.restore();      // (its middle on the path, not its foot)
      }
      return on && !state.skip;
    });
  }

  // ---- the features
  const KIND = { zippo: "g_light", scratch: "g_rope", gold: "g_rope", pump: "g_smoke" };
  const cellOf = ev => (typeof at === "function" ? at(ev) : null);
  // he gets it out in good time, not from the start: as the last columns come down, or once a coin has left his hand
  let due = null, dueT = 0;
  SP.cue = ev => {
    due = null; clearTimeout(dueT);
    if (!ev || ev.type !== "featureFire" || !KIND[ev.kind]) return;
    const cur = (state.evs[state.evi] || {}).type;
    if (cur === "reveal") { due = ev; return; }                       // (column() sends for it)
    dueT = setTimeout(prepare, cur === "winInfo" ? 760 : 120, ev);      // (380 left the lighter half out: the board waited out its LIMIT and burned before the ember flew)
  };
  const prepare = ev => {
    if (!can() || Yeti.held()) return;
    if (!Yeti.ready(KIND[ev.kind])) return;
    if (KIND[ev.kind] === "g_rope") { const c = cellOf(ev); setTimeout(() => { if (c && Yeti.held() === "g_rope" && !rope) cord(c); }, 260); }
    lean(cellOf(ev) && centre(cellOf(ev)), 0);
  };
  // The bonus is over (owner, 2026-12-22: "make sure to reset santas animations after a bonus ends"): whatever he was in the middle of -
  // off his heels, on the reindeer, a cord in his hand, a feature he was sent for, his eyes still on a tile - goes with it. covered: under
  // the way out nobody sees him, so he is on his feet at once; in the open he straightens up himself.
  SP.home = covered => {
    due = null; clearTimeout(dueT); clearTimeout(gazeT); clearTimeout(actT);
    if (rope) { rope.off = true; rope = null; }
    last = before = null;
    if (!window.Yeti || !Yeti.up()) return;
    Yeti.act.now = null; Yeti.lookAt(0, 0);
    if (covered) Yeti.rest(); else { Yeti.look("g_look"); Yeti.idle(); }
    plan(2600);
  };
  const go = clip => {
    if (!can()) return null;
    const ms = Yeti.held() === clip ? Yeti.go() : Yeti.snap(clip);
    if (ms === null) return null;
    setTimeout(() => Yeti.lookAt(0, 0), 900);
    return ms;
  };
  SP.lighter = cell => {
    const ms = go("g_light");
    if (ms === null) return null;
    return bounded(wait(ms).then(() => { const f = Yeti.clientPoint("flame"); if (f && !state.skip) return throwEmber(f, centre(cell), 160 * pace()); }), Math.min(1300, ms + 160 * pace() + 200));      // (the fire never starts before the ember lands)
  };
  SP.cracker = (cell, gold) => {
    if (!can()) return null;
    const c = Yeti.held() === "g_rope" && rope ? rope : null;
    const ms = go("g_rope");
    if (ms === null) return null;
    const r = c || cord(cell);
    const t0 = performance.now(), T = Math.max(60, ms);
    const tight = () => { r.pull = Math.min(1, (performance.now() - t0) / T); if (r.pull < 1 && !r.off) requestAnimationFrame(tight); };
    tight();
    return bounded(wait(ms).then(() => { r.free = performance.now(); if (gold) Yeti.act("b_bark"); }));
  };
  SP.draw = () => { if (can()) Yeti.ready("g_smoke"); };
  SP.smoke = col => {
    const ms = go("g_smoke");
    if (ms === null) return null;
    const T = 430 * pace();
    return bounded(wait(ms).then(() => { const m = Yeti.clientPoint("mouth"); if (m && !state.skip) roll(m, col, T); return wait(T * .8); }));
  };

  // ---- his clothes: a world's own atlases, drawn over the same meshes. Fetched when a world is coming, put on while the screen
  // is covered (world.js: world:will / world:cover); set by hand (QA), the attribute alone is enough
  const SKINS = { snowed: 1, naughty: 1, stash: 1 }, DIR = "assets/santa/skin/", BASE_DIR = "assets/santa/rig/";
  let worn = "base", coming = null;
  const skinOf = w => (SKINS[w] ? w : "base");
  const spec = k => ({ name: k, base: k === "base" ? BASE_DIR : DIR + k + "/" });
  const fetchSkin = k => { if (!coming || coming.k !== k) coming = { k, p: Yeti.fetch(spec(k)).catch(() => null) }; return coming.p; };
  let there = "base";
  async function dress(w) {
    w = w || "base";
    const k = skinOf(w);
    if (window.MOBILE || !window.Yeti || !Yeti.up()) return;
    if (w !== there && HIS[w]) {                                      // new surroundings: the first thing he does is that world's own
      const own = Object.keys(HIS[w])[0];
      const first = left => setTimeout(() => {
        if (world() !== w || !left) return;
        if (!can() || Yeti.busy() || Yeti.held() || !(Yeti.act.now = Yeti.act(own))) { first(left - 1); return; }
        last = own; plan(7500);
      }, 1700);
      first(5);
    }
    there = w;
    if (k === worn) return;
    worn = k;
    const set = await fetchSkin(k);
    if (worn !== k || !set) return;
    Yeti.wear(set); coming = null;
  }
  SP.skin = () => { worn = skinOf(world()); return worn === "base" ? null : spec(worn); };          // (what he is mounted in)
  if (!window.MOBILE) {
    document.addEventListener("world:will", e => { const d = e.detail || {}, k = skinOf(d.to); if (k !== worn && window.Yeti && Yeti.up()) { const p = fetchSkin(k); if (d.wait) d.wait(p); } });
    document.addEventListener("world:cover", e => dress(e.detail && e.detail.to));
    new MutationObserver(() => dress(world())).observe(document.documentElement, { attributes: true, attributeFilter: ["data-world"] });
    load("rope", "assets/santa/rope.webp");
    plan(4200);
  }
})();
