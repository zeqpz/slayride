// worldtrans.js - going from one world to another (stream Worlds; docs/rework/BRIEF.md).
//
// Two moves:
//   cover(world, under, { leave })   the world's own material shuts the screen, the scene changes behind it, it opens again
//       snow  (base, SNOWED IN)   an avalanche front of drawn powder clouds rolls across, all speed inside, and rolls off
//       gate  (NAUGHTY LIST)      Krampus's two iron doors slam, chains lash across; the chains snap and the doors swing open
//       lid   (SANTA'S STASH)     the crate's lid falls shut on its hinges, coins jump; it is thrown open again
//       nog   (NOG BOMB)          eggnog runs down the glass, thicker and thicker, and drains away
//   arrive(world, wrap, show)        out of a bonus's title screen: its pieces are thrown off, the board drops in still in its
//       old wooden frame, and the frame turns into the new world's in front of the player (turn): ice grows over the logs
//       shard by shard, or the logs are knocked off and iron / crate timbers slam on; the cells flip, the lights catch
//
// Why it cannot stall (the old snow held a still picture while the scene changed under it): everything that moves here is a
// decoded picture moved by the compositor (transform, opacity), so a busy main thread cannot freeze it. The change waits for
// the full cover, and the opening waits until the changed page has really been drawn. The inside of the avalanche and of the
// nog is pure streak, the same all along its flight, so waiting there shows nothing but speed.
// Blur (owner, 2026-12-22): the smears are baked into pictures (tools/slayride/install_world_pieces.py), laid over the sharp
// ones only while they are fast, and gone as they land. No live filter anywhere.
(function () {
  "use strict";
  const X = "assets/world/x/", MOB = !!window.MOBILE;
  const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = id => document.getElementById(id);
  const WAY = { base: "snow", snowed: "snow", naughty: "gate", stash: "lid", nog: "nog" };
  const m = MOB ? "_m" : "";
  const PICS = {
    snow: ["snow_lead" + m, "snow_trail" + m, "snow_body" + m].concat(MOB ? [] : ["snow_wisps", "snow_field", "snow_near"]),
    gate: ["gate", "gate_mb", "chain", "chain_mb"], lid: ["lid", "lid_mb"],
    nog: ["nog_lead", "nog_trail", "nog_body", "nog_field", "nog_specks"],
  };
  const DARK = { snow: "#dfe5f6", gate: "#0d0b0e", lid: "#17301f", nog: "#f1dca8" };
  const later = (ms, fn) => setTimeout(() => { try { fn(); } catch (e) { console.warn("trans:", e && e.message); } }, ms);
  const P = () => Math.max(.62, Math.min(1.05, typeof tempo === "function" ? tempo() / .82 : 1));   // Rapid and Skip: quicker, never a blink
  const snd = (n, r, o) => { if (typeof sfx === "function") sfx(n, r, o); };
  // a world's own sound (soundworld.js, docs/rework/sound_cues.md), on the frame it belongs to; the old one while its pack is not in
  const cue = (n, o, old) => { const h = window.SoundWorld && SoundWorld.cue ? SoundWorld.cue(n, o) : null; if (!h && old) snd(...old); return h; };
  const quake = k => { if (typeof Cam !== "undefined" && Cam.quake) Cam.quake(k); };
  const rnd = (a, b) => a + Math.random() * (b - a);
  const div = (cls, css, to) => { const d = document.createElement("div"); d.className = cls; if (css) d.style.cssText = css; if (to) to.appendChild(d); return d; };
  const go = (el, kf, ms, o) => el.animate(kf, Object.assign({ duration: ms, fill: "both" }, o));

  // ---- pictures: decoded before they are wanted, let go some seconds after
  const held = new Map();
  let freeT = 0;
  function pic(name) {
    let h = held.get(name);
    if (!h) {
      const im = new Image();
      im.src = name.includes("/") ? name : X + name + ".webp";
      im.alt = ""; im.draggable = false; im.decoding = "sync";   // (painted whole or not at all: never a bare panel with its picture a moment late)
      h = { im, p: (im.decode ? im.decode() : new Promise(r => { im.onload = r; im.onerror = r; })).then(() => im, () => { held.delete(name); return null; }) };
      held.set(name, h);
    }
    return h;
  }
  // the pieces the board turns with: the old frame's smear for its fall, the new one's for its timbers
  const side = () => matchMedia("(orientation: landscape) and (min-aspect-ratio: 4/3)").matches ? "wide" : "sq";
  const turnPics = w => MOB || RM ? [] : ["base/frame_" + side() + "_mby"].concat(w === "naughty" || w === "stash" ? [w + "/frame_" + side() + "_mbx", w + "/frame_" + side() + "_mby"] : []).map(n => "assets/world/" + n + ".webp");
  const prime = (way, wait = 0, w = "") => {
    clearTimeout(freeT);
    const all = Promise.all((PICS[way] || []).concat(w && w !== "base" ? turnPics(w) : []).map(n => pic(n).p));
    return wait ? Promise.race([all, new Promise(r => setTimeout(r, wait))]) : all;
  };
  function release() { clearTimeout(freeT); freeT = setTimeout(() => held.clear(), MOB ? 1500 : 6000); }
  const img = (name, css, to, cls = "") => { const h = pic(name), n = h.im.isConnected ? h.im.cloneNode() : h.im; n.className = cls; n.style.cssText = css; to.appendChild(n); return n; };

  // what is under the cover has been drawn: two frames on (a hidden page draws none: a moment)
  const drawn = () => Promise.race([new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), new Promise(r => setTimeout(r, 340))]);
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const landed = a => Promise.race([a.finished.catch(() => {}), wait((a.effect.getComputedTiming().endTime || 1000) + 260)]);

  // A compositor animation starts with the first frame that shows it, which on a busy machine is not now: what has to happen
  // WITH it (the slam's shake, its sparks, its sound) is timed from its real start
  const started = as => Promise.race([Promise.all([].concat(as).map(a => a.ready.catch(() => {}))), wait(500)]);

  async function cover(world, under, o = {}) {
    const way = o.way || WAY[world] || "snow";
    let did = false;
    const fire = () => { if (did) return; did = true; try { under && under(); } catch (e) { console.warn("trans under:", e); } };
    if (RM) return fade(way, fire);
    const om = o.leave || o.omen === false ? null : omen(world, o.lead);
    // (its wall waits for everything the other side will show - the scene, the title's lettering, its sheet: up to 6 s on a bad line)
    if (om) o = Object.assign({}, o, { go_: Promise.all([om.ready, Promise.race([Promise.all([World.ready(6000), window.Warm && Warm.screen(world)]), wait(6000)])]) });
    await prime(way, 1500);
    const root = div("wt " + way, "", document.body);
    root.setAttribute("aria-hidden", "true");
    try { await WAYS[way](root, async () => { fire(); if (om) om.end(); await drawn(); }, o); if (o.turn && way !== "nog" && window.WorldLook && WorldLook.staged) await turn(world); }
    finally { fire(); if (om) om.end(); root.remove(); release(); }
  }
  // ---- the OMEN: what the board feels coming, in the second before the wall reaches it (the symbols' act, or, in a bought
  // bonus, the time its pictures and the wall's first painting take: something always moves there)
  //   snowed   a gust: flakes streak past, the sacks swing, the bulbs sink to blue, ice bites at the frame's corners
  //   naughty  the lights die one after another, the yard goes dark, something hits the frame twice
  //   stash    something heavy knocks from inside: the board hops, coins jump off its beam, a gleam races round
  //   nog      the pressure rises: the board shudders harder and harder, the lamps stutter
  // omen(world, lead): once per change; .ready after `lead` ms, .end() under the cover. It goes on until then, however long.
  let om = null;
  function omen(w, lead = 620) {
    if (om && om.w === w) return om;
    if (om) om.end();
    const p = P(), bits = [], anims = [], stops = [], me = { w, ready: RM ? Promise.resolve() : wait(lead * p * (quick() ? .45 : 1)), end() { if (om !== me) return; om = null; stops.forEach(f => f()); anims.forEach(a => { try { a.cancel(); } catch (e) { /* its element is gone */ } }); bits.forEach(b => b.remove()); if (window.FrameLights && FrameLights.omen) FrameLights.omen(null); } };
    om = me;
    if (RM || document.hidden) return me;
    const board = $("board"), t = (ms, fn) => { const id = later(ms * p, () => { if (om === me) fn(); }); stops.push(() => clearTimeout(id)); };
    if (window.FrameLights && FrameLights.omen) FrameLights.omen(w, 900 * p);
    // the sacks and their plates swing on their feet, the outer ones wider, none together
    const swing = (deg, ms, n) => document.querySelectorAll("#jpBar .sk, #jpBar .sktag").forEach((e, i) => {
      const k = e.classList.contains("sktag") ? .45 : 1, base = k < 1 ? getComputedStyle(e).rotate : "0deg", b = base === "none" ? 0 : parseFloat(base) || 0, r = v => `${(b + v * deg * k).toFixed(2)}deg`, d = i % 4;
      e.style.transformOrigin = k < 1 ? "50% 0" : "50% 92%";
      stops.push(() => { e.style.transformOrigin = ""; });
      anims.push(go(e, [{ rotate: r(0), easing: "ease-out" }, { rotate: r(1), offset: .22, easing: "ease-in-out" }, { rotate: r(-.55), offset: .52, easing: "ease-in-out" }, { rotate: r(.4), offset: .78, easing: "ease-in-out" }, { rotate: r(0) }], (ms + d * 70) * p, { delay: d * 55 * p, iterations: n }));
    });
    const knock = (x, y, r = 0) => anims.push(go(board, [{ translate: "0 0", rotate: "0deg", easing: "cubic-bezier(.1,.8,.4,1)" }, { translate: `${x}px ${y}px`, rotate: `${r}deg`, offset: .22, easing: "cubic-bezier(.5,0,.7,.6)" }, { translate: `${-x * .35}px ${-y * .4}px`, rotate: `${-r * .4}deg`, offset: .55, easing: "ease-in-out" }, { translate: "0 0", rotate: "0deg" }], 260 * p, { fill: "none" }));
    if (w === "snowed") {
      snd("snowWhoosh", .8, { vol: .4 });
      swing(5.5, 950, Infinity); anims.push(go(board, [{ rotate: "0deg", translate: "0 0" }, { rotate: ".45deg", translate: "5px 1px" }, { rotate: ".12deg", translate: "1px 0" }, { rotate: ".35deg", translate: "4px 1px" }, { rotate: "0deg", translate: "0 0" }], 1500 * p, { iterations: Infinity, easing: "ease-in-out" }));
      if (!MOB) {
        const f = div("wtf womenair", `background:url("${X}snow_field.webp") 0 0 / auto 100% repeat-x`, document.body); bits.push(f);
        anims.push(f.animate([{ transform: "translate3d(-45vw,0,0)" }, { transform: `translate3d(${1.4 * innerHeight * 1.06 - innerWidth * .45}px,0,0)` }], { duration: 760 * p, iterations: Infinity }), f.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 420 * p, fill: "both" }));
        frostbite(board, bits, stops, p);
      }
    } else if (w === "naughty") {
      const d = div("womendark", "", document.body); bits.push(d); anims.push(go(d, [{ opacity: 0 }, { opacity: .5 }], 800 * p, { easing: "steps(5, end)" }));
      t(120, () => { snd("landChain", .7, { vol: .8 }); knock(-5, 2, -.3); swing(3, 620, 1); }); t(430, () => { snd("landBrick", .55, { vol: .7 }); knock(6, 3, .4); });
      t(1150, () => { snd("landChain", .6, { vol: .6 }); knock(-4, 2, -.25); });
    } else if (w === "stash") {
      const bang = k => { snd("landWood", .65 + .1 * k, { vol: .8 }); snd("sackCoin", .9 + .1 * k, { vol: .7 }); knock(k % 2 ? 2 : -2, -9 - 2 * k, k % 2 ? .35 : -.3); swing(4, 420, 1);
        if (!MOB) { const h = div("wturn", "", board); bits.push(h); spill(h, board.offsetWidth, board.offsetHeight, [0, .03, 1, .28], 5 + k, p); } };
      t(60, () => bang(0)); t(360, () => bang(1)); t(1150, () => bang(2));
    } else if (w === "nog") {
      const kf = [{ translate: "0 0" }]; for (let i = 1; i < 22; i++) { const a = .6 + 4.2 * (i / 21) ** 1.6; kf.push({ translate: `${(i % 2 ? a : -a).toFixed(1)}px ${((i % 3) - 1) * a * .5}px` }); }
      anims.push(go(board, kf, 900 * p, { iterations: 1 })); swing(2.4, 260, Infinity); cue("tr_nog_build", { vol: .6, rate: 1.2 });
    }
    return me;
  }

  async function fade(way, fire) {
    const root = div("wt", "background:" + DARK[way], document.body);
    await landed(go(root, [{ opacity: 0 }, { opacity: 1 }], 180));
    fire(); await drawn();
    await landed(go(root, [{ opacity: 1 }, { opacity: 0 }], 220));
    root.remove();
  }

  // ---- a WALL of something flying past: [trailing edge | streaks | leading edge], along x (snow) or y (nog).
  // It comes in until the streaks fill the screen; the scene changes; it leaves from where its trailing edge begins.
  // its inside: the streaks, kept a small picture and drawn out by the compositor
  function body(sheet, css, name, inner) { img(name, inner + ";will-change:transform", div("wtb", css, sheet)); }
  // and what tears past in them without end, thinning out toward both edges of the wall
  function passing(sheet, css, way, inner, kf, ms) {
    if (MOB) return;
    const g = `linear-gradient(${way}, transparent, #000 14%, #000 86%, transparent)`;
    div("wtf", inner, div("wtb", `${css};-webkit-mask:${g};mask:${g}`, sheet)).animate(kf, { duration: ms, iterations: Infinity });
  }
  // Everything is mounted on the screen a moment, all but invisible, so its first painting is not in the middle of the flight
  async function ready(root, go_) {
    root.style.opacity = ".004";
    await Promise.race([Promise.all([...root.querySelectorAll("img")].map(i => i.decode ? i.decode().catch(() => {}) : 0)), wait(600)]);
    await drawn();
    if (go_) await go_;                 // (and there it waits for its moment)
    root.style.opacity = "";
  }
  const WAYS = {
    async snow(root, change, { dir = 1, sound = true, go_ = null } = {}) {
      const W = innerWidth, H = innerHeight, p = P(), h = H * 1.07, x = v => `translate3d(${v.toFixed(1)}px,0,0)`;
      if (dir < 0) root.style.transform = "scaleX(-1)";
      const bh = h, tile = bh * 1.9;                       // (the inside repeats every 1.9 of its height)
      const sheets = [];
      const sheet = (ahead, flip) => {
        const L = pic("snow_lead" + m).im, T = pic("snow_trail" + m).im;
        const lw = h * (L.naturalWidth / L.naturalHeight || .65), tw = h * (T.naturalWidth / T.naturalHeight || .65), bw = Math.ceil(W * 1.12);
        const w = lw + bw + tw, s = div("wts", `height:${h}px;top:${(H - h) / 2}px;width:${w}px;${flip ? "scale:1 -1;" : ""}`, root);
        // its inside runs in under both edges, which thin out over it: clouds rolling over one another, a wall of them and,
        // nearer and faster, torn drifts
        const in_ = div("wtb", `left:${tw * .4}px;top:0;height:100%;width:${bw + tw * .6 + lw * .6}px`, s), span = bw + tw + lw;
        const run = (name, tl, speed) => {
          const r = div("wtf", `top:0;left:${-tl}px;width:${span + tl}px;height:100%`, in_);
          for (let k = 0; k * tl < (speed ? span + tl : span) + tl; k++) img(name, `left:${k * tl + (speed ? 0 : tl)}px;top:0;height:100%;width:${tl + 1}px;will-change:transform`, r);
          if (speed) r.animate([{ transform: x(0) }, { transform: x(tl) }], { duration: tl / speed, iterations: Infinity });
        };
        // (a phone: its inside lies still in the wall's one layer - moving in there it was four more of up to 108 MB each)
        if (MOB) for (let k = 0; k * tile < span; k++) img("snow_body" + m, `left:${k * tile}px;top:0;height:100%;width:${tile + 1}px`, in_);
        else run("snow_body" + m, tile, ahead ? 0 : 1.15);
        if (!ahead && !MOB) run("snow_wisps", bh * 1.7, 2.5);
        img("snow_trail" + m, `left:0;top:0;height:100%;width:${tw}px`, s);
        img("snow_lead" + m, `right:0;top:0;height:100%;width:${lw}px`, s);
        sheets.push({ s, w, lw, tw, ahead });
      };
      if (!MOB) sheet(.17, true);
      sheet(0, false);
      const fl = (name, len) => div("wtf", `top:-3%;height:106%;width:${len * W}px;background:url("${X + name}.webp") 0 0 / auto 100% repeat-x`, root);
      const F = MOB ? [] : [fl("snow_field", 2.1), fl("snow_near", 1.5)];
      const T1 = 640 * p, T2 = 640 * p;
      await ready(root, go_);
      if (sound) cue("tr_snow_build", { rate: 1.12 / Math.max(.8, p) }, ["snowWhoosh"]);
      // the air fills first: flakes and clumps ahead of the front, racing it all the way
      F.forEach((f, i) => go(f, [{ transform: x(-(i ? 1.5 : 2.1) * W) }, { transform: x(W * 1.05) }], (i ? 1000 : 1480) * p, { delay: (i ? 260 : 0) * p, easing: "cubic-bezier(.35,.2,.65,.8)" }));
      const ins = sheets.map(q => {
        // (it covers the screen at `full` and flies on, slowing, until nothing of its front is left in sight)
        const from = -q.w - q.lw * .02, full = W - q.w + q.lw * .34, on = W - q.w + q.lw * 1.02, t1 = T1 - q.ahead * 380 * p, v = (full - from) / t1, T = t1 + (on - full) / v * 1.5;
        return go(q.s, [{ transform: x(from), easing: "cubic-bezier(.42,.05,.72,.78)" }, { transform: x(full), offset: t1 / T, easing: "cubic-bezier(.33,.5,.6,1)" }, { transform: x(on) }], T);
      });
      await started(ins);
      await wait(T1 + 10);
      if (sound) cue("tr_snow_hit");
      await change();
      if (sound) cue("tr_snow_exit", {}, ["swishOut", .9]);
      const outs = sheets.map(q => go(q.s, [{ transform: x(-q.tw * .42) }, { transform: x(W * 1.02) }], T2, { delay: q.ahead ? 0 : 40 * p, easing: "cubic-bezier(.3,.24,.62,.94)" }));
      await landed(outs[outs.length - 1]);
    },

    async nog(root, change, { leave = false, sound = true, go_ = null, turn: onBoard = false } = {}) {
      const W = innerWidth, H = innerHeight, p = P();
      const w = Math.max(W * 1.06, H * .95), sheets = [], y = v => `translate3d(0,${v.toFixed(1)}px,0)`;
      const sheet = (ahead, flip, off) => {
        const L = pic("nog_lead").im, T = pic("nog_trail").im;
        const lh = w * (L.naturalHeight / L.naturalWidth || .35), th = w * (T.naturalHeight / T.naturalWidth || .27), bh = Math.ceil(H * 1.12);
        const s = div("wts", `width:${w}px;left:${(W - w) / 2 + off}px;height:${lh + bh + th - 4}px;${flip ? "scale:-1 1;" : ""}`, root);
        img("nog_trail", `left:0;top:0;width:100%;height:${th}px`, s);
        body(s, `left:0;top:${th - 2}px;width:100%;height:${bh}px`, "nog_body", `left:0;top:0;width:100%;height:500px;transform-origin:0 0;transform:scaleY(${bh / 500})`);
        if (!ahead) passing(s, `left:0;top:${th * .7}px;width:100%;height:${bh + th * .3 + lh * .4}px`, "180deg", `left:0;width:100%;top:-1000px;height:${bh + th + 1000}px;background:url("${X}nog_specks.webp") 50% 0 / 1200px 1000px repeat`, [{ transform: y(0) }, { transform: y(1000) }], 760);
        const lead = img("nog_lead", `left:0;bottom:0;width:100%;height:${lh}px;transform-origin:50% 0;transform:scaleY(.62)`, s);
        sheets.push({ s, lead, h: lh + bh + th - 4, lh, th, ahead });
      };
      if (!MOB) sheet(.1, true, W * .015);
      sheet(0, false, 0);
      const F = MOB ? [] : ["nog_field", "nog_specks"].map(n => div("wtf", `left:0;width:100%;height:${2.2 * H}px;background:url("${X + n}.webp") 50% 0 / 1200px auto repeat`, root));
      if (F[0]) root.prepend(F[0]);   // (the thrown drops fly ahead of it and after it, never over it: on the nog only their outlines showed)
      const T1 = 660 * p, T2 = 720 * p;
      await ready(root);
      if (go_) { sheets.forEach(q => go(q.s, [{ transform: y(-q.h) }, { transform: y(-q.h + q.lh * (q.ahead ? .5 : .34)) }], 420 * p, { easing: "cubic-bezier(.2,.8,.4,1)" })); await go_; }
      if (sound) later(T1 * .2, () => cue("tr_nog_hit", { vol: leave ? .7 : 1 }, ["swishIn", .7]));
      F.forEach((f, i) => go(f, [{ transform: y(-2.3 * H) }, { transform: y(H * 1.05) }], (1500 + i * 160) * p, { delay: 120 * p, easing: "cubic-bezier(.45,.1,.6,.9)" }));
      const ins = sheets.map(q => {
        // thick stuff: it bulges over the edge, hangs a moment, then its own weight takes it, the drips pulled long
        go(q.lead, [{ transform: "scaleY(.62)" }, { transform: "scaleY(.8)", offset: .3 }, { transform: "scaleY(1.22)" }], T1, { easing: "ease-in" });
        const a = -q.h, b = H - q.h + q.lh * .5;
        return go(q.s, [{ transform: y(go_ ? a + q.lh * (q.ahead ? .5 : .34) : a), easing: "cubic-bezier(.2,.8,.5,1)" }, { transform: y(a + q.lh * (go_ ? .56 : .42)), offset: .26, easing: "cubic-bezier(.55,.05,.85,.6)" }, { transform: y(b) }], T1 - q.ahead * 900 * p);
      });
      later(T1 * .75, () => { if (sound) cue(leave ? "tr_nog_exit" : "tr_nog_settle", {}, ["landSnow", .6, { vol: .9 }]); });
      await landed(ins[ins.length - 1]);
      await change();
      const board = !leave && onBoard && window.WorldLook && WorldLook.staged ? wait(T2 * .3).then(() => turn("nog")) : null;       // (as it drains off the board, the frame itself is seen to change)
      if (!leave && !board) {   // the fuses and the still's lamps catch as it drains off them
        if (window.FrameLights && FrameLights.dark) { FrameLights.dark(); later(T2 * .45, () => FrameLights.enter(720)); }
        if (sound) later(T2 * .45, () => cue("tr_nog_fuse"));
      }
      const outs = sheets.map(q => go(q.s, [{ transform: y(-q.th * .5), easing: "cubic-bezier(.3,.1,.7,.75)" }, { transform: y(H * .5), offset: .52, easing: "cubic-bezier(.35,.35,.75,.9)" }, { transform: y(H * 1.02) }],
        T2, { delay: q.ahead ? 90 * p : 0 }));
      await landed(outs[0]);
      await landed(outs[outs.length - 1]);
      if (board) await board;
    },

    // ---- two iron doors. In: they rush in from the sides and slam (a crack of light, a shiver, rust and sparks), two
    // chains lash across and snap taut. Out: the chains burst, the doors swing back on their hinges.
    // Leaving the bonus it runs the other way: they swing shut, then are dragged apart.
    async gate(root, change, { leave = false, sound = true, go_ = null } = {}) {
      const W = root.clientWidth, H = root.clientHeight, p = P();   // (a little bigger than the screen: it shivers)
      root.style.perspective = Math.max(W, H) * 1.15 + "px";
      const G = pic("gate").im, ar = (G.naturalWidth / G.naturalHeight) || 1.777, k = Math.max(W / ar, H), gw = k * ar;
      const door = sd => {
        const d = div("wtd", `width:${W / 2 + 1}px;${sd < 0 ? "left:0;transform-origin:0 50%" : "right:0;transform-origin:100% 50%"}`, root);
        const css = `height:${k}px;width:${gw}px;top:${(H - k) / 2}px;${sd < 0 ? "right" : "left"}:${-gw / 2 + (sd < 0 ? 1 : 1)}px`;
        img("gate", css, d);
        const mb = MOB ? null : img("gate_mb", css + ";opacity:0", d);
        const sh = div("wtshade", "opacity:0", d);
        return { d, mb, sh, sd };
      };
      const D = [door(-1), door(1)];
      await ready(root, go_);
      let hit;
      if (!leave) {
        const T = 470 * p;
        if (sound) snd("swishIn", .8);
        hit = D.map(q => {
          if (q.mb) go(q.mb, [{ opacity: 0 }, { opacity: .2, offset: .3 }, { opacity: 1, offset: .5 }, { opacity: 1, offset: .71 }, { opacity: 0, offset: .745 }, { opacity: 0 }], T);
          const x = v => `translate3d(${(q.sd * v).toFixed(2)}%,0,0)`;
          return go(q.d, [{ transform: x(102), easing: "cubic-bezier(.2,.7,.4,1)" }, { transform: x(90), offset: .3, easing: "cubic-bezier(.75,0,.95,.55)" },
            { transform: x(0), offset: .73, easing: "cubic-bezier(.15,.7,.4,1)" }, { transform: x(2.6), offset: .84, easing: "cubic-bezier(.6,0,.9,.6)" }, { transform: x(0), offset: .96 }, { transform: x(0) }], T);
        });
        await started(hit);
        later(T * .73, () => slam(root, W / 2, H, 1, sound));
      } else {
        const T = 560 * p;
        if (sound) snd("swishIn", .7);
        hit = D.map(q => {
          go(q.sh, [{ opacity: .8 }, { opacity: 0, offset: .76 }, { opacity: 0 }], T);
          const r = v => `rotateY(${(q.sd * v).toFixed(2)}deg)`;
          return go(q.d, [{ transform: r(97), easing: "cubic-bezier(.6,0,.95,.5)" }, { transform: r(0), offset: .76, easing: "cubic-bezier(.2,.7,.4,1)" }, { transform: r(5), offset: .87, easing: "cubic-bezier(.6,0,.9,.6)" }, { transform: r(0) }], T);
        });
        await started(hit);
        later(T * .76, () => slam(root, W / 2, H, 1, sound));
      }
      const chains = [];
      if (!leave) {
        const T0 = 316 * p;
        [[-13, .36, -1], [11, .66, 1]].forEach(([deg, at, sd], i) => chains.push(lash(root, W, H, deg, at, sd, T0 + i * 105 * p, p, sound)));
      }
      await landed(hit[1]);
      const t0 = performance.now();
      await change();
      const still = (leave ? 60 : 210) * p - (performance.now() - t0);
      if (still > 0) await wait(still);
      if (!leave) {
        if (sound) cue("tr_naughty_exit", {}, ["scratch", .7, { vol: .8 }]);
        chains.forEach(c => c.burst());
        const T = 640 * p;
        const a = D.map(q => {
          go(q.sh, [{ opacity: 0 }, { opacity: 0, offset: .16 }, { opacity: .85 }], T);
          const t = (r, s) => `rotateY(${(q.sd * r).toFixed(2)}deg) scale(${s})`;
          return go(q.d, [{ transform: t(0, 1), easing: "cubic-bezier(.4,0,.6,1)" }, { transform: t(-2.2, .994), offset: .17, easing: "cubic-bezier(.55,.05,.7,.6)" }, { transform: t(97, 1) }], T, { delay: 40 * p });
        });
        await landed(a[1]);
      } else {
        if (sound) snd("swishOut", .8);
        const T = 520 * p;
        const a = D.map(q => {
          if (q.mb) go(q.mb, [{ opacity: 0 }, { opacity: 0, offset: .45 }, { opacity: 1, offset: .75 }, { opacity: 1 }], T);
          const x = v => `translate3d(${(q.sd * v).toFixed(2)}%,0,0)`;
          return go(q.d, [{ transform: x(0), easing: "cubic-bezier(.4,0,.6,1)" }, { transform: x(-.6), offset: .16, easing: "cubic-bezier(.7,0,.85,.5)" }, { transform: x(103) }], T);
        });
        await landed(a[1]);
      }
    },

    // ---- the crate's lid, hinged along the top of the screen
    async lid(root, change, { sound = true, go_ = null } = {}) {
      const W = root.clientWidth, H = root.clientHeight, p = P();
      root.style.perspective = Math.max(W, H) * 1.05 + "px"; root.style.perspectiveOrigin = "50% 38%";
      const G = pic("lid").im, ar = (G.naturalWidth / G.naturalHeight) || 1.81, k = Math.max(W / ar, H), gw = k * ar;
      const d = div("wtd", "left:0;width:100%;transform-origin:50% 0", root);
      const css = `height:${k}px;width:${gw}px;left:${(W - gw) / 2}px;bottom:0`;
      img("lid", css, d);
      const mb = MOB ? null : img("lid_mb", css + ";opacity:0", d), sh = div("wtshade", "opacity:0", d);
      const r = v => `rotateX(${v}deg)`;
      const T = 600 * p;
      await ready(root, go_);
      if (sound) snd("swishIn", .75);
      go(sh, [{ opacity: .7 }, { opacity: 0, offset: .68 }, { opacity: 0 }], T);
      if (mb) go(mb, [{ opacity: .4 }, { opacity: 1, offset: .35 }, { opacity: 1, offset: .64 }, { opacity: 0, offset: .69 }, { opacity: 0 }], T);
      const a = go(d, [{ transform: r(-96), easing: "cubic-bezier(.45,0,.95,.5)" }, { transform: r(0), offset: .68, easing: "cubic-bezier(.15,.7,.4,1)" }, { transform: r(-5.5), offset: .8, easing: "cubic-bezier(.6,0,.9,.6)" },
        { transform: r(0), offset: .91, easing: "ease-out" }, { transform: r(-.9), offset: .955 }, { transform: r(0) }], T);
      await started(a);
      later(T * .68, () => { if (sound) { cue("tr_stash_exit", { vol: 1.1 }, ["landBrick", .75, { vol: 1 }]); snd("landWood", .7, { vol: .8 }); snd("sackCoin", .9); } quake(.7); shiver(root, 1); coins(root, W, H, MOB ? 6 : 16, p); });
      await landed(a);
      const t0 = performance.now();
      await change();
      const still = 90 * p - (performance.now() - t0);
      if (still > 0) await wait(still);
      if (sound) { cue("tr_stash_build", { rate: 1.5 }, ["scratch", .8, { vol: .7 }]); snd("swishOut", .8); }
      const T2 = 600 * p;
      go(sh, [{ opacity: 0 }, { opacity: 0, offset: .2 }, { opacity: .75 }], T2);
      if (mb) go(mb, [{ opacity: 0 }, { opacity: 0, offset: .42 }, { opacity: .9, offset: .7 }, { opacity: .9 }], T2);
      await landed(go(d, [{ transform: r(0) + " scale(1)", easing: "cubic-bezier(.4,0,.6,1)" }, { transform: r(1.2) + " scale(.993)", offset: .17, easing: "cubic-bezier(.6,.02,.75,.6)" }, { transform: r(-98) + " scale(1)" }], T2));
    },
  };

  // iron on iron: the whole gate shivers, sparks jump off the seam, flakes of rust fall
  function slam(root, x, H, k, sound) {
    if (sound) { cue("tr_naughty_hit", { vol: .9 }, ["introHit", .72, { vol: 1 }]); snd("landBrick", .6, { vol: .7 }); }
    quake(.8 * k); shiver(root, k);
    if (MOB) return;
    [.2, .47, .76].forEach((y, i) => later(i * 26, () => spark(root, x + rnd(-14, 14), H * y, H * rnd(.16, .26))));
  }
  function shiver(root, k) {
    go(root, [{ translate: "0 0" }, { translate: `${7 * k}px ${-6 * k}px` }, { translate: `${-6 * k}px ${5 * k}px` }, { translate: `${3 * k}px ${-3 * k}px` }, { translate: `${-1.5 * k}px ${1 * k}px` }, { translate: "0 0" }], 260, { fill: "none", composite: "replace" });
  }
  // a drawn spark (flames.webp, second row): three drawings on twos, gone
  function spark(root, x, y, s) {
    const d = div("wtspark", `left:${x - s / 2}px;top:${y - s / 2}px;width:${s}px;height:${s}px;rotate:${rnd(0, 360) | 0}deg`, root);
    let n = (Math.random() * 6) | 0;
    const show = i => { d.style.backgroundPosition = `${((n + i) % 6) * 20}% 100%`; d.style.scale = [1, .82, .5][i]; };
    show(0); later(70, () => show(1)); later(130, () => show(2)); later(185, () => d.remove());
  }
  // a chain whipped across the screen: drawn in along its own length, it snaps taut and rings; burst() breaks it in the middle
  function lash(root, W, H, deg, at, sd, delay, p, sound) {
    const th = Math.max(54, H * .125), len = Math.hypot(W, H) * 1.12, unit = th * (394 / 224);
    const c = div("wtchain", `width:${len}px;height:${th}px;left:${(W - len) / 2}px;top:${H * at - th / 2}px;rotate:${deg}deg`, root);
    const half = s => {
      const h = div("wthalf", `${s < 0 ? "left:0" : "right:0"};width:${Math.ceil(len / 2) + 1}px`, c), bg = n => `background:url("${X + n}.webp") ${s < 0 ? "right" : "left"} ${s < 0 ? 0 : 0}px center / ${unit}px ${th}px repeat-x`;
      const a = div("wtlink", bg("chain"), h), b = MOB ? null : div("wtlink", bg("chain_mb") + ";opacity:0", h);
      return { h, a, b, s };
    };
    const Hs = [half(-1), half(1)];
    const T = 330 * p, x = v => `translate3d(${sd * v}px,0,0)`, y = v => `translate3d(0,${v}px,0)`;
    go(c, [{ transform: x(-len), easing: "cubic-bezier(.3,.1,.5,.9)" }, { transform: x(len * .012), offset: .52, easing: "ease-out" }, { transform: x(0), offset: .6 }, { transform: x(0) }], T, { delay });
    // it rings: across its own length, faster than the eye, so smeared; each swing smaller
    Hs.forEach(q => {
      go(q.h, [{ transform: y(0) }, { transform: y(0), offset: .52 }, { transform: y(th * .2), offset: .62 }, { transform: y(-th * .14), offset: .73 }, { transform: y(th * .08), offset: .84 }, { transform: y(-th * .03), offset: .93 }, { transform: y(0) }], T, { delay });
      if (q.b) go(q.b, [{ opacity: 1 }, { opacity: 1, offset: .5 }, { opacity: .8, offset: .62 }, { opacity: .35, offset: .8 }, { opacity: 0 }], T, { delay });
      if (q.b) go(q.a, [{ opacity: .25 }, { opacity: .3, offset: .5 }, { opacity: 1, offset: .66 }, { opacity: 1 }], T, { delay });
    });
    later(delay + T * .52, () => { if (sound) snd("landChain", rnd(.8, 1), { vol: 1 }); shiver(root, .5); });
    return {
      burst() {
        if (!MOB) { const a = deg * Math.PI / 180; spark(root, W / 2 + rnd(-20, 20), H * at + Math.sin(a) * 10, H * .3); }
        Hs.forEach(q => {
          const T = 520 * p;
          q.h.style.transformOrigin = q.s < 0 ? "0 50%" : "100% 50%";
          go(q.h, [{ transform: "translate3d(0,0,0) rotate(0deg)", easing: "cubic-bezier(.2,.8,.5,1)" }, { transform: `translate3d(${q.s * W * .05}px,${-H * .03}px,0) rotate(${q.s * 4}deg)`, offset: .2, easing: "cubic-bezier(.5,0,.9,.6)" },
            { transform: `translate3d(${q.s * W * .16}px,${H * 1.15}px,0) rotate(${-q.s * 34}deg)` }], T);
          if (q.b) { go(q.b, [{ opacity: 0 }, { opacity: 0, offset: .3 }, { opacity: .9, offset: .7 }, { opacity: .9 }], T); go(q.a, [{ opacity: 1 }, { opacity: 1, offset: .4 }, { opacity: .35, offset: .75 }, { opacity: .35 }], T); }
        });
      },
    };
  }
  // coins jolted off the crate: each its own arc (sideways at an even pace, up and down under gravity), turning as it goes
  function coins(root, W, H, n, p) {
    for (let i = 0; i < n; i++) {
      const s = H * rnd(.035, .065), x = W * (i + rnd(.1, .9)) / n, up = H * rnd(.14, .4), T = rnd(620, 860) * p, dx = rnd(-.07, .07) * W;
      const a = div("wtcoin", `left:${x}px;top:${H - s * .5}px;width:${s}px;height:${s}px`, root), b = div("wtcoinp", `background-position:${((Math.random() * 8) | 0) / 7 * 100}% 0`, a);
      go(a, [{ transform: "translate3d(0,0,0)", easing: "cubic-bezier(.2,.7,.5,1)" }, { transform: `translate3d(${dx * .45}px,${-up}px,0)`, offset: .42, easing: "cubic-bezier(.5,0,.85,.45)" }, { transform: `translate3d(${dx}px,${H * .12}px,0)` }], T);
      go(b, [{ transform: `rotate(0deg) scaleX(1)` }, { transform: `rotate(${rnd(-260, 260)}deg) scaleX(.5)`, offset: .5 }, { transform: `rotate(${rnd(-420, 420)}deg) scaleX(1)` }], T);
    }
  }

  // ================================================================ the board turning into the new world's
  const PC = v => (v * 100).toFixed(3) + "%";
  // one piece of a frame picture (rect, in base-frame fractions) as an element of its own, its smear laid over it
  function piece(host, src, box, rect, mbSrc, z) {
    const [l, t, r, b] = rect, w = r - l, h = b - t;
    const d = div("wpiece", `left:${PC(l)};top:${PC(t)};width:${PC(w)};height:${PC(h)};z-index:${z}`, host);
    const css = `left:${PC((box[0] - l) / w)};top:${PC((box[1] - t) / h)};width:${PC((box[2] - box[0]) / w)};height:${PC((box[3] - box[1]) / h)}`;
    const put = s => { const i = new Image(); i.src = s; i.alt = ""; i.draggable = false; i.style.cssText = css; d.appendChild(i); return i; };
    const a = put(src), mb = mbSrc ? put(mbSrc) : null;
    if (mb) mb.style.opacity = 0;
    return { d, a, mb };
  }
  const quick = () => typeof tempo === "function" && tempo() < .5;

  // when: the board is back and standing. Everything is built, painted and decoded before that, all but invisible, so the turn
  // itself has nothing to wait for
  async function turn(w, when = Promise.resolve()) {
    const L = window.WorldLook, F = window.FrameLights, pk = L && L.have(w);
    const plain = async () => { await when; bitten = false; L.frame(w); L.setCells(w); if (F && F.enter) F.enter(280); };
    if (!L) return;
    if (L.shown === w) { L.setCells(w); return; }
    if (RM || MOB || quick() || !pk || !pk.frame || document.hidden) { await plain(); return; }
    const board = $("board"), host = div("wturn prep", "", board), fl = $("framelights"), p = P();
    L.turning = w;
    const start = async () => { await when; if (F && F.snuff) F.snuff(); host.classList.remove("prep"); };
    try {
      if (w === "nog") await pour(w, pk, board, host, fl, p, start);
      else if (w === "naughty" || w === "stash") await timbers(w, pk, board, host, fl, p, start);
      else await shards(w, pk, board, host, fl, p, start);
    } catch (e) { console.warn("turn:", e && e.message); }
    finally {
      board.classList.remove("wturning"); fl.style.visibility = "";
      if (L.shown !== w) L.frame(w);
      if (L.cells !== w && !L.flipping) L.setCells(w);
      host.remove(); L.turning = null;
    }
  }

  // iron, or the crate's timbers: the four sides fly in one after another and knock the old logs off
  async function timbers(w, pk, board, host, fl, p, start) {
    const L = window.WorldLook, k = pk.k, box = pk.json.box, [ol, ot, or, ob] = L.opening();
    const at = "assets/world/" + w + "/frame_" + k, bs = $("paintframe").currentSrc || $("paintframe").src, mbx = at + "_mbx.webp", mby = at + "_mby.webp";
    await Promise.all([mbx, mby].map(s => pic(s).p));
    const R = { top: b => [b[0], b[1], b[2], ot], bottom: b => [b[0], ob, b[2], b[3]], left: b => [b[0], ot, ol + .02, ob], right: b => [or - .02, ot, b[2], ob] };
    const base = {}, B1 = [0, 0, 1, 1];
    for (const s of ["left", "right", "bottom", "top"]) base[s] = piece(host, bs, B1, R[s](B1), null, 1);
    const logo = $("framelogo");
    if (logo) {   // the old name goes down with its beam
      const r = R.top(B1), c = logo.cloneNode(), cs = getComputedStyle(logo), bw = board.offsetWidth, bh = board.offsetHeight;
      c.removeAttribute("id"); c.style.cssText = `left:${parseFloat(cs.left) / bw / (r[2] - r[0]) * 100}%;top:${parseFloat(cs.top) / bh / (r[3] - r[1]) * 100}%;width:${logo.offsetWidth / bw / (r[2] - r[0]) * 100}%;height:${logo.offsetHeight / bh / (r[3] - r[1]) * 100}%;object-fit:contain`;
      base.top.d.appendChild(c);
    }
    const bw = board.offsetWidth, bh = board.offsetHeight, iron = w === "naughty", end = [], all_ = [], hits = [];
    // side, when it starts, how it comes (px), which way the old log goes
    const plan = iron ? [["bottom", 0, [0, bh * .75], [0, 1, -3]], ["left", 95, [-bw * .8, 0], [-.05, 1, 10]], ["right", 180, [bw * .8, 0], [.05, 1, -12]], ["top", 300, [0, -bh * .95], [.03, 1, 7]]]
      : [["bottom", 0, [-bw * 1.1, 0], [.25, 1, 5]], ["left", 120, null, [-.12, 1, -14]], ["right", 215, null, [.12, 1, 14]], ["top", 345, [0, -bh * .95], [-.02, 1, -6]]];
    const FL = iron ? 235 : 260;
    const parts = plan.map(([s, , from]) => piece(host, pk.frame.src, box, R[s](box), from && from[0] || !from ? mbx : mby, 3));
    await start();
    board.classList.add("wturning");
    later(150 * p, () => { fl.style.visibility = "hidden"; });
    plan.forEach(([s, t0, from, fall], n) => {
      const q = parts[n], hitAt = (t0 + FL) * p, all = FL / .62;
      if (from) {
        const t = (v, r) => `translate3d(${(from[0] * v).toFixed(1)}px,${(from[1] * v).toFixed(1)}px,0) rotate(${r}deg)`;
        const tilt = s === "top" ? (iron ? -3.5 : -7) : 0;      // the heavy one lands on one end first, then the other
        go(q.d, [{ transform: t(1, tilt), easing: "cubic-bezier(.45,.05,.85,.65)" }, { transform: t(-.012, tilt ? tilt * .32 : 0), offset: .62, easing: "cubic-bezier(.3,.6,.5,1)" },
          { transform: t(.006, tilt ? -tilt * .1 : 0), offset: .8, easing: "ease-in-out" }, { transform: t(0, 0) }], all * p, { delay: t0 * p });
      } else {   // a post swung up on its foot
        q.d.style.transformOrigin = s === "left" ? "50% 100%" : "50% 100%";
        const g = s === "left" ? -1 : 1, t = r => `rotate(${g * r}deg)`;
        go(q.d, [{ transform: t(96), easing: "cubic-bezier(.4,.05,.8,.6)" }, { transform: t(-3.2), offset: .62, easing: "cubic-bezier(.3,.6,.5,1)" }, { transform: t(1.2), offset: .82, easing: "ease-in-out" }, { transform: t(0) }], all * p, { delay: t0 * p });
      }
      all_.push(q.d.getAnimations()[0]);
      if (q.mb) { go(q.mb, [{ opacity: 1 }, { opacity: 1, offset: .5 }, { opacity: 0, offset: .64 }, { opacity: 0 }], all * p, { delay: t0 * p }); go(q.a, [{ opacity: .2 }, { opacity: .25, offset: .48 }, { opacity: 1, offset: .62 }, { opacity: 1 }], all * p, { delay: t0 * p }); }
      // the old log: jolted, then it drops away under its own weight
      go(base[s].d, [{ transform: "translate3d(0,0,0) rotate(0deg)", easing: "cubic-bezier(.1,.8,.4,1)" }, { transform: `translate3d(${fall[0] * 60}px,${-bh * .012}px,0) rotate(${fall[2] * .12}deg)`, offset: .14, easing: "cubic-bezier(.45,0,.85,.5)" },
        { transform: `translate3d(${fall[0] * bw}px,${bh * 1.5}px,0) rotate(${fall[2]}deg)` }], 560 * p, { delay: hitAt });
      hits.push([hitAt, () => {
        const top = s === "top";
        snd(iron ? "landBrick" : "landWood", iron ? (top ? .58 : .78) : (top ? .6 : .85), { vol: top ? .7 : .8 }); if (iron && !top) snd("landChain", .9, { vol: .5 });
        if (top) { quake(.55); cue(`tr_${w}_hit`, {}, ["introHit", iron ? .7 : .85, { vol: .8 }]); cue(`tr_${w}_settle`, { delay: 90 }); }
        const kx = from && from[0] ? -Math.sign(from[0]) * 5 : 0, ky = s === "top" ? 8 : s === "bottom" && iron ? -5 : 3;
        go(board, [{ translate: "0 0" }, { translate: `${kx}px ${ky}px` }, { translate: `${-kx * .4}px ${-ky * .4}px` }, { translate: "0 0" }], 190, { fill: "none" });
        const r = R[s](box);
        if (iron) for (let i = 0; i < 2; i++) spark(host, bw * (s === "left" ? ol : s === "right" ? or : ol + (or - ol) * (i ? .97 : .03)), bh * (s === "top" ? ot : s === "bottom" ? ob : i ? ob - .05 : ot + .05), bw * rnd(.1, .16));
        else if (top || s === "bottom") spill(host, bw, bh, r, top ? 9 : 5, p);
        if (top) flip(w, p);
      }]);
      end.push((t0 + all) * p);
    });
    await started(all_.filter(Boolean));
    for (const [t, fn] of hits) later(t, fn);
    await wait(Math.max(...end));
    L.frame(w); fl.style.visibility = "";
    if (window.FrameLights && FrameLights.enter) FrameLights.enter(iron ? 620 : 460);
    if (iron) cue("tr_naughty_candles");
    host.classList.add("done");
    await wait(260 * p);
  }
  // nog: it comes over the top of the frame and runs down it, and what it leaves behind it is the still. Only the frame is wet:
  // the reels are never covered
  async function pour(w, pk, board, host, fl, p, start) {
    const L = window.WorldLook, box = pk.json.box, bw = board.offsetWidth, bh = board.offsetHeight, fit = board.getBoundingClientRect().width / bw || 1, dpr = Math.min(1.5, (devicePixelRatio || 1) * fit);
    const x0 = Math.min(0, box[0]), y0 = Math.min(0, box[1]), x1 = Math.max(1, box[2]), y1 = Math.max(1, box[3]), W = (x1 - x0) * bw, H = (y1 - y0) * bh;
    const mk = () => { const c = document.createElement("canvas"); c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); const g = c.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); return [c, g]; };
    const [cv, g] = mk(), [old, o] = mk(), [neu, n] = mk(), [sil, s] = mk(), [wet, q] = mk(), lead = await pic("nog_lead").p;
    if (!lead) return;
    const put = (c, im, b) => c.drawImage(im, (b[0] - x0) * bw, (b[1] - y0) * bh, (b[2] - b[0]) * bw, (b[3] - b[1]) * bh);
    put(o, $("paintframe"), [0, 0, 1, 1]);
    const lg = $("framelogo");
    if (lg && lg.naturalWidth) { const k = Math.min(lg.offsetWidth / lg.naturalWidth, lg.offsetHeight / lg.naturalHeight), lw = lg.naturalWidth * k, lh = lg.naturalHeight * k; o.drawImage(lg, lg.offsetLeft - x0 * bw + (lg.offsetWidth - lw) / 2, lg.offsetTop - y0 * bh + (lg.offsetHeight - lh) / 2, lw, lh); }
    put(n, pk.frame, box); s.drawImage(old, 0, 0, W, H); s.drawImage(neu, 0, 0, W, H);
    // the front of the pour: its drawn drips, thinning out upward to a wet film
    const hb = W * 1.04 * lead.naturalHeight / lead.naturalWidth, bandOf = flip => { const c = document.createElement("canvas"); c.width = Math.round(W * 1.04 * dpr); c.height = Math.round(hb * dpr); const x = c.getContext("2d"); if (flip) { x.translate(c.width, 0); x.scale(-1, 1); }
      x.drawImage(lead, 0, 0, c.width, c.height); const gr = x.createLinearGradient(0, 0, 0, c.height * .5); gr.addColorStop(0, "#000"); gr.addColorStop(1, "transparent"); x.globalCompositeOperation = "destination-out"; x.fillStyle = gr; x.fillRect(0, 0, c.width, c.height * .5); return c; };
    const A1 = bandOf(false), A2 = bandOf(true);
    cv.style.cssText = `position:absolute;left:${PC(x0)};top:${PC(y0)};width:${PC(x1 - x0)};height:${PC(y1 - y0)}`;
    g.drawImage(old, 0, 0, W, H); host.appendChild(cv);
    await start();
    board.classList.add("wturning"); fl.style.visibility = "hidden";
    const T = 780 * p;
    await new Promise(done => {
      let t0 = 0, over = false; const end = () => { if (!over) { over = true; done(); } };
      later(T + 500, end);
      const step = now => {
        if (over) return;
        if (!t0) t0 = now;
        const u = Math.min(1, (now - t0) / T), e = .3 * u + .7 * u * u * (3 - 2 * u), Y = -hb * .8 + (H + hb * .55) * e;      // (thick: slow over the edge, then its weight takes it)
        const Y2 = Y - hb * (.16 + .1 * Math.sin(u * 3));
        g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H); g.drawImage(old, 0, 0, W, H);
        const line = Math.max(0, Math.min(H, Y2 + hb * .52)), px = Math.round(line * dpr);
        if (px > 0) { g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, px); g.drawImage(neu, 0, 0, cv.width, px, 0, 0, cv.width, px); }
        q.setTransform(1, 0, 0, 1, 0, 0); q.globalCompositeOperation = "source-over"; q.clearRect(0, 0, wet.width, wet.height);
        q.drawImage(A2, -W * .02 * dpr, Y * dpr); q.drawImage(A1, -W * .02 * dpr, Y2 * dpr);
        q.globalCompositeOperation = "destination-in"; q.drawImage(sil, 0, 0);
        g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(wet, 0, 0);
        if (u >= 1) { end(); return; }
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
      later(T * .5, () => flip(w, p));
    });
    L.frame(w); fl.style.visibility = ""; cv.remove();
    if (window.FrameLights && FrameLights.enter) FrameLights.enter(640);
    cue("tr_nog_fuse");
    await wait(200 * p);
  }
  // coins shaken off the crate's beam
  function spill(host, bw, bh, r, n, p) {
    for (let i = 0; i < n; i++) {
      const s = bw * rnd(.022, .034), x = bw * (r[0] + (r[2] - r[0]) * (.14 + .72 * (i + Math.random()) / n)), y = bh * (r[1] + (r[1] < .3 ? .11 : 0)), T = rnd(560, 760) * p, up = bh * rnd(.05, .12), dx = rnd(-.05, .05) * bw;
      const a = div("wtcoin", `left:${x}px;top:${y}px;width:${s}px;height:${s}px`, host), b = div("wtcoinp", `background-position:${((Math.random() * 8) | 0) / 7 * 100}% 0`, a);
      go(a, [{ transform: "translate3d(0,0,0)", easing: "cubic-bezier(.2,.7,.5,1)" }, { transform: `translate3d(${dx * .35}px,${-up}px,0)`, offset: .3, easing: "cubic-bezier(.45,0,.85,.5)" }, { transform: `translate3d(${dx}px,${bh * 1.05}px,0)` }], T);
      go(b, [{ transform: "rotate(0deg)" }, { transform: `rotate(${rnd(-500, 500)}deg)` }], T);
    }
  }

  let bitten = false;         // (the omen's frost took the corners this time)
  const rng = seed => () => (seed = (seed * 1103515245 + 12345) >>> 0) / 4294967296;
  const trace = (c, T, k, cx, cy, grow = 0) => { c.beginPath(); T.forEach(([x, y], n) => { const X_ = cx + (x - cx) * k, Y_ = cy + (y - cy) * k, d = Math.hypot(X_ - cx, Y_ - cy) || 1; c[n ? "lineTo" : "moveTo"](X_ + (X_ - cx) / d * grow, Y_ + (Y_ - cy) / d * grow); }); c.closePath(); };
  // a jittered net over the frame (W x H; the reels' window il..ir, it..ib), each square split in two
  function net(W, H, il, it, ir, ib) {
    const R = rng(77), jit = () => -.36 + .72 * R(), nx = 19, ny = 17, sx = W / nx, sy = H / ny, pts = [], S = [];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) { const a = jit(), b = jit(); pts.push([(i + (i && i < nx ? a : 0)) * sx, (j + (j && j < ny ? b : 0)) * sy]); }
    const q = (i, j) => pts[j * (nx + 1) + i];
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const [A, B, C, D] = [q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j + 1)];
      for (const T of R() < .5 ? [[A, B, C], [A, C, D]] : [[A, B, D], [B, C, D]]) {
        const l = Math.min(T[0][0], T[1][0], T[2][0]), r = Math.max(T[0][0], T[1][0], T[2][0]), t = Math.min(T[0][1], T[1][1], T[2][1]), b = Math.max(T[0][1], T[1][1], T[2][1]), jt = R();
        if (l > il + 6 && r < ir - 6 && t > it + 60 && b < ib - 6) continue;            // wholly inside the reels
        const cx = (T[0][0] + T[1][0] + T[2][0]) / 3, cy = (T[0][1] + T[1][1] + T[2][1]) / 3;
        const u = Math.min(cx, W - cx) / (W / 2), up = 1 - cy / H;                       // from the feet up, then along the beams to the sign
        const far = Math.min(Math.hypot(u * 1.1, up), Math.hypot(u * 1.1, up - .8));      // from the nearest corner of the frame
        S.push({ T, cx, cy, l, t, r, b, far: far + jt * .05, corner: far + jt * .05 < .2, at: (cy > ib ? u * .3 : up * .55 + u * .42) + jt * .1 - .05 });
      }
    }
    return S;
  }
  // one shard bursting out: a plate of frost, a little too big, then the ice itself (u: 0..1 of its life)
  function sprout(g, ice, s, u, dpr) {
    const k = u < .45 ? .35 + 1.0 * (u / .45) * (2 - u / .45) * .85 : 1.2 - .2 * ((u - .45) / .55);
    g.save(); trace(g, s.T, k, s.cx, s.cy); g.clip();
    g.translate(s.cx, s.cy); g.scale(k, k); g.translate(-s.cx, -s.cy);
    g.drawImage(ice, s.l * dpr, s.t * dpr, (s.r - s.l) * dpr, (s.b - s.t) * dpr, s.l, s.t, s.r - s.l, s.b - s.t);
    g.globalCompositeOperation = "source-atop"; g.globalAlpha = u < .3 ? .95 : Math.max(0, 1 - (u - .3) / .6) * .8;
    g.fillStyle = "#eef8ff"; g.fillRect(s.l - 4, s.t - 4, s.r - s.l + 8, s.b - s.t + 8);
    g.restore();
  }
  // the omen's ice: only the frame's four corners, biting inward, shard by shard
  async function frostbite(board, bits, stops, p) {
    const L = window.WorldLook, me = om;
    await Promise.race([L.load("snowed"), wait(1500)]);
    const pk = L.have("snowed");
    if (om !== me || !pk || !pk.frame) return;
    const box = pk.json.box, [ol, ot, or, ob] = L.opening(), bw = board.offsetWidth, bh = board.offsetHeight, fit = board.getBoundingClientRect().width / bw || 1, dpr = Math.min(1.4, (devicePixelRatio || 1) * fit);
    const x0 = Math.min(0, box[0]), y0 = Math.min(0, box[1]), x1 = Math.max(1, box[2]), y1 = Math.max(1, box[3]), W = (x1 - x0) * bw, H = (y1 - y0) * bh;
    const mk = () => { const c = document.createElement("canvas"); c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); return c; };
    const cv = mk(), ice = mk(), i2 = ice.getContext("2d"), g = cv.getContext("2d"), host = div("wturn", "", board);
    i2.setTransform(dpr, 0, 0, dpr, 0, 0); i2.drawImage(pk.frame, (box[0] - x0) * bw, (box[1] - y0) * bh, (box[2] - box[0]) * bw, (box[3] - box[1]) * bh);
    cv.style.cssText = `position:absolute;left:${PC(x0)};top:${PC(y0)};width:${PC(x1 - x0)};height:${PC(y1 - y0)}`;
    host.appendChild(cv); bits.push(host); bitten = true;
    const S = net(W, H, (ol - x0) * bw, (ot - y0) * bh, (or - x0) * bw, (ob - y0) * bh).filter(s => s.corner).sort((a, b) => a.far - b.far), POP = 190 * p, SPAN = 560 * p;
    let t0 = 0, live = true; stops.push(() => { live = false; });
    const step = now => {
      if (!live) return;
      if (!t0) t0 = now;
      const t = now - t0; let more = false;
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.setTransform(dpr, 0, 0, dpr, 0, 0);
      for (const s of S) { const u = (t - s.far / .25 * SPAN) / POP; if (u < 1) more = true; if (u <= 0) continue; sprout(g, ice, s, Math.min(.999, u), dpr); }
      if (more) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // ice: the frame is cut into angular shards; from the feet up and in from the ends they burst out over the wood, each a
  // plate of frost for a moment and then the ice itself, crowding on until the last ones lock at the sign
  async function shards(w, pk, board, host, fl, p, start) {
    const L = window.WorldLook, box = pk.json.box, [ol, ot, or, ob] = L.opening();
    const bw = board.offsetWidth, bh = board.offsetHeight, fit = board.getBoundingClientRect().width / bw || 1, dpr = Math.min(1.6, (devicePixelRatio || 1) * fit);
    const x0 = Math.min(0, box[0]), y0 = Math.min(0, box[1]), x1 = Math.max(1, box[2]), y1 = Math.max(1, box[3]);
    const W = (x1 - x0) * bw, H = (y1 - y0) * bh, cv = document.createElement("canvas");
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    cv.style.cssText = `position:absolute;left:${PC(x0)};top:${PC(y0)};width:${PC(x1 - x0)};height:${PC(y1 - y0)}`;
    const acc = document.createElement("canvas"); acc.width = cv.width; acc.height = cv.height;
    const g = cv.getContext("2d"), a = acc.getContext("2d");
    const bx = (bxs, im, c) => c.drawImage(im, (bxs[0] - x0) * bw, (bxs[1] - y0) * bh, (bxs[2] - bxs[0]) * bw, (bxs[3] - bxs[1]) * bh);
    a.setTransform(dpr, 0, 0, dpr, 0, 0);
    bx([0, 0, 1, 1], $("paintframe"), a);
    // the new frame once at this size, to cut shards from
    const ice = document.createElement("canvas"); ice.width = cv.width; ice.height = cv.height;
    { const c = ice.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); bx(box, pk.frame, c); }
    const S = net(W, H, (ol - x0) * bw, (ot - y0) * bh, (or - x0) * bw, (ob - y0) * bh);
    const set = s => { a.save(); trace(a, s.T, 1, s.cx, s.cy, 1.2); a.clip(); a.clearRect(s.l - 3, s.t - 3, s.r - s.l + 6, s.b - s.t + 6);
      a.drawImage(ice, (s.l - 3) * dpr, (s.t - 3) * dpr, (s.r - s.l + 6) * dpr, (s.b - s.t + 6) * dpr, s.l - 3, s.t - 3, s.r - s.l + 6, s.b - s.t + 6); a.restore(); s.done = true; };
    const lo = Math.min(...S.map(s => s.at)), hi = Math.max(...S.map(s => s.at)), GROW = 640 * p, POP = 175 * p;
    S.forEach(s => { s.at = (s.at - lo) / (hi - lo) * GROW; s.done = false; if (bitten && s.corner) set(s); });      // (the corners the omen's frost has already taken)
    S.sort((m_, n_) => m_.at - n_.at);
    if (bitten) { g.drawImage(acc, 0, 0); host.classList.add("shown"); } else bx([0, 0, 1, 1], $("paintframe"), g);
    host.appendChild(cv);
    await start();
    board.classList.add("wturning", "keeplogo");
    later(140 * p, () => { fl.style.visibility = "hidden"; });
    await new Promise(done => {
      let t0 = 0, first = 0, over = false;
      const finish = () => { if (!over) { over = true; done(); } };
      later(GROW + POP + 500, finish);
      const step = now => {
        if (over) return;
        if (!t0) t0 = now;
        const t = now - t0;
        g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.drawImage(acc, 0, 0);
        g.setTransform(dpr, 0, 0, dpr, 0, 0);
        for (let i = first; i < S.length; i++) {
          const s = S[i], u = (t - s.at) / POP;
          if (u <= 0) break;
          if (s.done) continue;
          if (u >= 1) {
            set(s);
            g.drawImage(acc, (s.l - 3) * dpr, (s.t - 3) * dpr, (s.r - s.l + 6) * dpr, (s.b - s.t + 6) * dpr, s.l - 3, s.t - 3, s.r - s.l + 6, s.b - s.t + 6);
            while (first < S.length && S[first].done) first++;
            continue;
          }
          sprout(g, ice, s, u, dpr);
        }
        if (first >= S.length) { finish(); return; }
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
    // it locks: one crack of the whole thing, and the snow it carries jolts
    L.frame(w); fl.style.visibility = "";
    cue("tr_snowed_hit", {}, ["iceBreak", .8, { vol: 1 }]); cue("tr_snowed_settle", { delay: 70 }); quake(.4);
    go(board, [{ translate: "0 0" }, { translate: "0 6px" }, { translate: "0 -2.5px" }, { translate: "0 0" }], 230, { fill: "none" });
    if (window.FrameLights && FrameLights.enter) FrameLights.enter(520);
    cv.remove(); bitten = false; flip(w, p);
    await wait(240 * p);
  }

  // the reels' cells turn over, one after another from the middle out: the old face narrows to its edge, the new one opens
  function flip(w, p) {
    const L = window.WorldLook, cv = $("tileLayer");
    if (!L || L.cells === w || !cv || typeof tileGeo === "undefined" || !tileGeo || typeof tileStamp !== "function") { if (L) L.setCells(w); return; }
    const { k, at } = tileGeo, face = () => at.map(([x, y, cw, ch], i) => tileStamp(tileKindOf(i / ROWS | 0, i % ROWS), cw, ch, k, i / ROWS | 0, i % ROWS));
    const old = face();
    L.flipping = true; L.setCells(w);
    const now_ = face(), g = cv.getContext("2d"), T = 250 * p, t0 = performance.now();
    const step = () => {
      const t = performance.now() - t0; let live = false;
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height);
      at.forEach(([x, y, cw, ch], i) => {
        const r = i / ROWS | 0, row = i % ROWS, u = Math.max(0, Math.min(1, (t - (Math.abs(r - 3) * 46 + Math.abs(row - 2) * 22) * p) / T));
        if (u < 1) live = true;
        const s = Math.abs(Math.cos(u * Math.PI)), im = u < .5 ? old[i] : now_[i], ww = Math.max(1, cw * k * (u ? s : 1)), hh = ch * k * (1 + .06 * Math.sin(u * Math.PI));
        g.drawImage(im, x * k + (cw * k - ww) / 2, y * k + (ch * k - hh) / 2, ww, hh);
        if (u > 0 && u < 1) { g.globalAlpha = .4 * (1 - s); g.fillStyle = "#05060c"; g.fillRect(x * k + (cw * k - ww) / 2, y * k + (ch * k - hh) / 2, ww, hh); g.globalAlpha = 1; }
      });
      if (live && L.cells === w) requestAnimationFrame(step); else { L.flipping = false; if (typeof paintTiles === "function") paintTiles(true); }
    };
    step();
    later(1500, () => { if (L.flipping) { L.flipping = false; paintTiles(true); } });   // (a hidden page draws no frames)
  }

  // ---- from the bonus's title screen to its board (wrap: the title screen; show: the game's pieces come back behind it)
  async function arrive(world, wrap, show) {
    const p = P(), L = window.WorldLook;
    const warm = document.documentElement.classList, swap = () => { show(); warm.remove("biwarm"); wrap.remove(); };
    if (RM) { swap(); return; }
    if (MOB || document.hidden) { L.frame(world); L.setCells(world); swap(); if (window.FrameLights && FrameLights.enter) FrameLights.enter(300); await wait(120); return; }
    // the title's pieces are thrown off: the name up, the figure and the words down, the sheet of paper last, each its own way
    const H = innerHeight, el = s => wrap.querySelector(s), T = 330 * p;
    const flying = [], off = (n, dy, rot, dl) => { if (!n) return; const c = getComputedStyle(n).rotate, r0 = c && c !== "none" ? c : "0deg";
      flying.push(go(n, [{ translate: "0 0", rotate: r0, easing: "cubic-bezier(.3,0,.5,1)" }, { translate: `0 ${-Math.sign(dy) * H * .02}px`, rotate: `${-rot * .15}deg`, offset: .24, easing: "cubic-bezier(.55,0,.9,.5)" }, { translate: `0 ${dy * H}px`, rotate: `${rot}deg` }], T, { delay: dl * p })); };
    snd("swishOut", 1.05);
    off(el(".blogo"), -.8, -7, 40); off(el(".byou"), .9, 5, 0); off(el(".bnum"), 1, -8, 30); off(el(".bfs"), 1, 6, 60); off(el(".bhow"), 1.1, 9, 95); off(el(".bcont"), .5, 0, 0);
    for (const n of wrap.querySelectorAll(".wall, .cine")) go(n, [{ opacity: 1 }, { opacity: 0 }], 260 * p, { delay: 140 * p, easing: "ease-in" });
    // the game comes back behind the flying pieces, laid out and painted but all but invisible (html.biwarm), and only then
    // drops in: whatever that costs the page is spent while the title is still on its way out
    const t0 = performance.now();
    warm.add("biwarm");
    await started(flying);
    show();
    await drawn();
    const rest = 235 * p - (performance.now() - t0);
    if (rest > 0) await wait(rest);
    const fell = drop(p);
    warm.remove("biwarm");
    // its build is full at its end, and that end is the frame the new frame locks: the fall (.43 s) and the turn up to there
    if (world !== "stash") cue(`tr_${world}_build`, { rate: Math.max(.9, Math.min(1.5, world === "snowed" ? 1286 / (1290 * p) : 1091 / (985 * p))) });
    later(230 * p, () => wrap.remove());
    const down = fell.then(() => Promise.race([L.load(world), wait(2500)]));
    const pk = L.have(world);
    if (pk && pk.frame) await turn(world, down); else { await down; await turn(world); }
  }
  // the board falls in on its posts, the bar slides up, the characters step in from their side
  function drop(p) {
    const b = $("board"), hud = document.querySelector(".hud"), chars = $("yetiBox"), T = 400 * p;
    let fell = wait(T);
    if (b) {
      const a = go(b, [{ translate: "0 calc(-94vh / var(--fit, 1))", easing: "cubic-bezier(.4,0,.85,.6)" }, { translate: "0 7px", offset: .84, easing: "cubic-bezier(.3,.6,.5,1)" }, { translate: "0 0" }], T / .84, { fill: "backwards" });
      const g = pic(`assets/world/base/frame_${side()}_mby.webp`).im.cloneNode(); g.className = "wghost"; b.appendChild(g);
      go(g, [{ opacity: .9 }, { opacity: .9, offset: .8 }, { opacity: 0 }], T).finished.then(() => g.remove(), () => g.remove());
      fell = started(a).then(() => wait(T)).then(() => { quake(.45); snd("landBrick"); return wait(30); });
    }
    if (hud) go(hud, [{ translate: "0 140%" }, { translate: "0 0" }], 460 * p, { delay: 260 * p, easing: "cubic-bezier(.2,1.2,.4,1)", fill: "backwards" });
    if (chars && !chars.hidden) go(chars, [{ translate: "calc(46vw / var(--fit, 1)) 0" }, { translate: "0 0" }], 620 * p, { delay: 180 * p, easing: "cubic-bezier(.2,1.1,.4,1)", fill: "backwards" });
    return fell;
  }

  window.WorldTrans = {
    first: () => PICS.snow.map(n => X + n + ".webp"), all: () => [...new Set(Object.values(PICS).flat())].map(n => X + n + ".webp"),
    omen, early(w) { if (window.Warm) Warm.screen(w); if (!RM) { prime(WAY[w], 0, w); if (window.WorldLook) WorldLook.load(w); if (window.Scenery) Scenery.load(w); } },
    WAY, prime: w => prime(WAY[w] || w, 0, w), cover, arrive, turn, drop,
    snow: (under, o) => cover("base", under, Object.assign({ omen: false }, o)),
    // leaving a bonus: its lights die, its own material shuts over it, the base game is there when it opens
    leave(world, under) { if (window.FrameLights && FrameLights.snuff && !RM) FrameLights.snuff(); if (world === "snowed" && !RM) cue("tr_snowed_exit"); return cover(world, under, { leave: true, dir: -1 }); },
  };
})();
