// framelights.js - the Christmas lights strung round the board's frame (owner, 2026-12-17: "we want christmas lights
// on it aswell that react to hits multiplers spins etc").
//
// The frame (frame_wide / frame_sq.webp, tools/slayride/install_wood_frames.py) is drawn with all 42 C9 bulbs lit.
// Its json says where each one is, its colour and its place round the ring (clockwise from the top left), and an
// atlas holds each bulb's glass as a dark silhouette: drawn over the bulb, it is that bulb switched off. So one canvas
// over the frame draws, for every bulb, its silhouette at (1 - level) and a soft glow of its colour at level
// (additive), and a level over 1 adds a white-hot core: the drawn art is never covered by anything but its own bulbs.
//
// What the lights do:
//   at rest       a slow twinkle, each bulb on its own beat, and now and then a loose one flickers
//   a spin        three heads chase round the ring while the reels fall
//   a reel lands  the bulbs above and below that column flash
//   a win         the whole string blinks, alternate bulbs, faster and longer for more wins
//   a multiplier  waves run both ways round the ring from the top, more of them for a bigger one
//   a feature     a fast colour chase with everything bright
//   a big win     a strobe through the five colours
//   anticipation  a heartbeat
//   a loss        the string sags dim for a moment
//   a bonus       the chase runs slowly the whole time instead of the twinkle
//   near(x, y)    a burst round a point on the frame (a coin landing in a sack)
//
// The worlds (worldlook.js hands over each world's own lights: assets/world/<w>/frame_*.json, tools/slayride/world_lights.py).
// The same moments drive them, each in its own nature:
//   bulb    snowed: frozen in the ice, a dim slow pulse that only a hit drives up to white; nog: the still's amber lamps
//   bauble  stash: glass that glints, a gleam running round the garland
//   flame   naughty: a drawn candle flame (assets/world/flames.webp) that flickers, ducks when a reel slams, flares on a
//           win, and now and then a draught passes along the frame and they gutter one after another
//   eye     naughty: the skulls' sockets; dark at rest, they light when something is about to happen
//   spark   nog: the burning ends of the fuses, spitting
// Light falls on things (owner, 2026-12-22: "a dynamic glow blur for realism"): each light has a baked patch of the frame
// round it as that light alone would light it - the wood's or iron's own pixels in its colour, the ink still black - drawn
// additively as strong as the light is at that instant, plus a small soft halo. Both follow every flicker. Phones: neither.
//
// Performance (the slot-frontend-performance rules): one 2D canvas, at most 30 fps (15 at rest, 20 on phones),
// nothing allocated per frame, the canvas's size checked twice a second (a zoomed ancestor never fires a
// ResizeObserver), nothing drawn while the tab or the board is hidden. Reduced motion: drawn once, all lit.
(function () {
  "use strict";
  const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const PHONE = !!window.MOBILE;
  const WIDE_Q = "(orientation: landscape) and (min-aspect-ratio: 4/3)";
  // each colour's glow (the bulbs' own glass: red, green, gold, blue, warm white)
  const GLOW = [[255, 64, 48], [70, 255, 105], [255, 196, 60], [80, 150, 255], [255, 240, 214]];
  const MAXN = 64;
  const lvl = new Float32Array(MAXN), ph = new Float32Array(MAXN), rate = new Float32Array(MAXN);
  const reelHit = new Float32Array(16).fill(-1e9);   // when each column last landed (ms)
  let lastReel = -1e9;
  let J = null, S = null, L = [], atlas = null, litAtlas = null, core = null, cv = null, ctx = null, N = 0, side = null;
  let world = null, baseSet = null, box = [0, 0, 1, 1], flames = null;
  let omenW = null, omenT0 = 0, omenMs = 1;      // a bonus coming (omen)
  let litT0 = -1, litStep = 0, outT0 = -1;       // the lights catching one after another (enter), or dying (snuff)
  let W = 0, H = 0, shown = true, lastDraw = 0, lastSize = 0, raf = 0, ready = false;
  // what is going on
  let spinT0 = -1, spinEnd = -1;                  // the chase (spin start, and when the last reel landed)
  let fl = null;                                  // the last flash: { kind, v, t0, ms }
  let moodK = null, moodT0 = 0, moodMs = 0;       // big_win / bonus / anticipation / lose
  let bonus = null;                               // the bonus being played (state.bonus)
  let nearX = 0, nearY = 0, nearT0 = -1e9, nearK = 0;
  for (let i = 0; i < MAXN; i++) { ph[i] = Math.random() * 6.283; rate[i] = .0011 + Math.random() * .0012; }

  function glowSprite(rgb, hot) {
    const s = 64, c = document.createElement("canvas");
    c.width = c.height = s;
    const g = c.getContext("2d"), gr = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
    const [r, gg, b] = rgb || [255, 255, 255];
    if (hot) { gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(.35, "rgba(255,250,235,.55)"); gr.addColorStop(1, "rgba(255,240,220,0)"); }
    else { gr.addColorStop(0, `rgba(${r},${gg},${b},.9)`); gr.addColorStop(.3, `rgba(${r},${gg},${b},.42)`); gr.addColorStop(.62, `rgba(${r},${gg},${b},.12)`); gr.addColorStop(1, `rgba(${r},${gg},${b},0)`); }
    g.fillStyle = gr; g.fillRect(0, 0, s, s);
    return c;
  }

  const image = src => new Promise((res, rej) => { const im = new Image(); im.decoding = "async"; im.fetchPriority = "high"; im.onload = () => res(im); im.onerror = rej; im.src = src; });
  // the base frame's bulbs, in the one form every world's lights have: { k, x, y, w, c, off, lit } (fractions of the base picture)
  function fromBase(j) {
    return j.bulbs.map((b, i) => ({ k: "bulb", x: b[9], y: b[10], w: b[2], ci: b[4], c: GLOW[b[4]], off: [b[0], b[1], b[2], b[3], b[5], b[6], b[7], b[8]], lit: (j.lit_at || [])[i] }));
  }
  function load() {
    const wide = matchMedia(WIDE_Q).matches, k = wide ? "wide" : "sq";
    if (k === side) return;
    side = k;
    if (!world) ready = false;
    // (high priority: on a busy HTTP/1.1 host the boot's few hundred requests queue six at a time, and the lights are
    // on screen from the first spin)
    fetch(`assets/frame_${k}.json`, { priority: "high" }).then(r => r.ok ? r.json() : null).then(async j => {
      if (!j || !j.bulbs || side !== k) return;
      const off = await image("assets/" + j.bulb_atlas), lit = PHONE || !j.lit ? null : await image("assets/" + j.lit).catch(() => null);
      if (side !== k) return;
      baseSet = { id: "base", lights: fromBase(j), off, lit, opening: j.opening };
      if (!world) use(baseSet);
    }).catch(() => {});
  }
  // draw this set of lights: the canvas takes the box they need (a candle's flame stands over the frame's top)
  function use(set) {
    S = set; L = set.lights; N = Math.min(MAXN, L.length); J = set; atlas = set.off; litAtlas = set.lit;
    for (const q of L) { q.glow = glowOf(q.c); if (q.ci === undefined) q.ci = L.indexOf(q) % 5; }
    let l = 0, t = 0, r = 1, b = 1;
    if (set.id !== "base") for (const q of L) {
      const up = q.k === "flame" ? 3.4 : q.k === "spark" ? 2.4 : 1.2, sd = q.k === "spark" ? 2.2 : 1.2, asp = set.aspect || 1;
      l = Math.min(l, q.x - q.w * sd); r = Math.max(r, q.x + q.w * sd); t = Math.min(t, q.y - q.w * up * asp); b = Math.max(b, q.y + q.w * asp);
    }
    box = [l, t, r, b];
    const pc = v => (v * 100).toFixed(3) + "%";
    Object.assign(cv.style, set.id === "base" ? { left: "", top: "", width: "", height: "", transformOrigin: "" } :
      { left: pc(l), top: pc(t), width: pc(r - l), height: pc(b - t), transformOrigin: pc((.5 - l) / (r - l)) + " " + pc((.5 - t) / (b - t)) });
    ready = true; lastSize = 0; lastDraw = 0;
    unschedule(); frame(performance.now());   // (drawn at once: the last frame of the old lights must not be seen on the new frame)
  }
  const glowMap = new Map();
  const glowOf = c => { const k = c.join(); if (!glowMap.has(k)) glowMap.set(k, glowSprite(c, false)); return glowMap.get(k); };

  function size(now) {
    lastSize = now;
    const r = cv.getBoundingClientRect();
    shown = r.width > 8 && r.height > 8 && !document.hidden;
    if (!shown) return false;
    const d = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.round(r.width * d), h = Math.round(r.height * d);
    if (w !== W || h !== H) { cv.width = W = w; cv.height = H = h; return true; }
    return false;
  }

  // a bump that rises fast and dies away (t in ms since it started)
  const bump = (t, ms) => t < 0 || t > ms ? 0 : t < 60 ? t / 60 : 1 - (t - 60) / (ms - 60);
  // the distance round the ring from bulb i to position p (in bulbs)
  const ringD = (i, p) => { const d = Math.abs(((i - p) % N + N) % N); return Math.min(d, N - d); };
  // a soft spot of light w wide at position p round the ring, as seen from bulb i
  const gs = (i, p, w) => { const d = ringD(i, p); return Math.exp(-d * d / w); };

  function levels(t) {
    const op = J.opening, id = J.id;
    // naughty: a draught along the frame, every 7-11 s, left to right
    const gustN = Math.floor(t / 9000), gustT = t - gustN * 9000 - 1500 - ((gustN * 7919) % 5) * 500;
    const spinning = spinT0 >= 0 && (spinEnd < 0 || t - spinEnd < 350);
    for (let i = 0; i < N; i++) {
      // at rest: each its own slow twinkle; in a bonus, a slow chase instead
      let v;
      const q = L[i], kind = q.k;
      if (kind === "flame") {
        v = .9 + .1 * Math.sin(t * .013 + ph[i] * 7) * Math.sin(t * .0071 + ph[i] * 3);
        const g = gustT - q.x * 900;
        if (g > 0 && g < 1100) v *= g < 220 ? 1 - .68 * (g / 220) : g < 620 ? .32 + .1 * Math.sin(g * .05 + i) : .32 + .86 * Math.min(1, (g - 620) / 260);
      } else if (kind === "eye") v = .1 + .1 * Math.max(0, Math.sin(t * .0009 + (q.x > .5 ? .25 : 0)));
      else if (kind === "spark") v = .62 + .3 * Math.abs(Math.sin(t * .017 + ph[i]) * Math.sin(t * .031 + ph[i] * 2));
      else if (id === "snowed") v = .34 + .1 * Math.sin(t * rate[i] * .6 + ph[i]) + .42 * gs(i, t * .0035, 9);
      else if (id === "stash") v = .5 + .06 * Math.sin(t * rate[i] + ph[i]) + .75 * gs(i, t * .0045, 1.6);
      else if (id === "nog") v = .92 + .14 * Math.sin(t * .0024) + .1 * Math.sin(t * rate[i] * 2 + ph[i]);   // (the pressure breathing)
      else if (bonus) {
        const p = t * .009;
        v = .42 + .75 * Math.max(gs(i, p, 3), gs(i, p + N / 3, 3), gs(i, p + 2 * N / 3, 3));
      } else {
        v = .8 + .2 * Math.sin(t * rate[i] + ph[i]);
        // a loose bulb: in one 9 s slot in ~8, for a quarter second, it stutters
        const slot = Math.floor((t + ph[i] * 1500) / 9000), u = (t + ph[i] * 1500) % 9000;
        if (((slot * 2654435761 + i * 40503) >>> 0) % 64 < 1 && u < 260 && (u % 90) < 45) v = .12;
      }
      if (spinning && kind === "spark") v = Math.max(v, 1.05 + .25 * Math.sin(t * .05 + i));
      else if (spinning && (kind === "flame" || kind === "eye")) v += kind === "eye" ? .18 : 0;
      else if (spinning) {
        const p = (t - spinT0) * .032, k = spinEnd >= 0 ? Math.max(0, 1 - (t - spinEnd) / 350) : 1;
        const head = Math.max(gs(i, p, 2.2), gs(i, p + N / 3, 2.2), gs(i, p + 2 * N / 3, 2.2));
        v = v * (1 - k) + ((id === "snowed" ? .24 : .3) + 1.05 * head) * k;
      }
      // a reel landing: the bulbs over and under its column
      const x = q.x;
      if (kind === "flame") {   // the slam shakes the frame: the flames duck, the near side's most
        const e = bump(t - lastReel, 380);
        if (e > 0) v *= 1 - .4 * e;
      } else if (x > op[0] && x < op[2]) {
        const r = Math.min(6, Math.floor((x - op[0]) / (op[2] - op[0]) * 7));
        const e = bump(t - reelHit[r], 420);
        if (e > 0) v = Math.max(v, .6 + .85 * e);
      }
      if (fl) {
        const u = t - fl.t0;
        if (u >= 0 && u < fl.ms) {
          const fade = u > fl.ms - 250 ? (fl.ms - u) / 250 : 1;
          let e = 0;
          if (fl.kind === "win") e = ((Math.floor(u / (fl.v > 2 ? 140 : 190)) + i) % 2 ? 1.35 : .3);
          else if (fl.kind === "multi") {
            // waves both ways round the ring from the top's middle
            const waves = Math.min(4, 1 + Math.floor(Math.log2(Math.max(2, fl.v)) / 2)), top = N * .15;
            e = .5;
            for (let w = 0; w < waves; w++) {
              const p = (u - w * 170) * .028;
              if (p < 0) continue;
              e = Math.max(e, .5 + 1.1 * Math.max(gs(i, top + p, 3), gs(i, top - p, 3)));
            }
          } else {   // a feature: a fast chase, everything bright
            const p = u * .045;
            e = 1 + .5 * Math.max(gs(i, p, 2), gs(i, p + N / 2, 2));
          }
          if (kind === "flame") e = .95 + .5 * Math.abs(Math.sin(u * .011 + i));   // (a fire flares, it does not blink)
          else if (kind === "eye" || kind === "spark") e = 1.15 + .25 * Math.sin(u * .02 + i);
          v = v * (1 - fade) + e * fade;
        } else if (u >= fl.ms) fl = null;
      }
      if (moodK) {
        const u = t - moodT0;
        if (u > moodMs) moodK = null;
        else if (moodK === "big_win") v = .45 + (Math.floor(u / 115) % 5 === q.ci ? 1.15 : 0) + .25 * ((Math.floor(u / 60) + i) % 3 === 0);
        else if (moodK === "bonus") v = 1.05 + .45 * gs(i, u * .05, 2.5);
        else if (moodK === "anticipation" && kind === "eye") v = .5 + .6 * Math.min(1, u / 900);
        else if (moodK === "anticipation") v = Math.max(v, .55 + .7 * Math.pow(Math.max(0, Math.sin(u * .0105)), 6));
        else if (moodK === "lose") v *= u < 500 ? 1 - .55 * Math.min(1, u / 180) : .45 + .55 * Math.min(1, (u - 500) / 600);
      }
      if (nearK > 0) {
        const e = bump(t - nearT0, 600);
        if (e > 0) {
          const dx = (q.x - nearX) * 1.4, dy = q.y - nearY;   // the frame is wider than tall
          const k = Math.exp(-(dx * dx + dy * dy) / .012);
          if (k > .02) v = Math.max(v, v + nearK * e * k);
        }
      }
      if (omenW) {                // what is coming, felt in the lights first (worldtrans.js, omen)
        const u = Math.min(1, (t - omenT0) / omenMs), r = ((i * 2654435761) >>> 0) / 4294967296;
        if (omenW === "snowed") v = v * (1 - .78 * u) + .16 * u * Math.abs(Math.sin(t * .012 + ph[i]));
        else if (omenW === "naughty") { const d = r * .85; if (u > d) v = u < d + .07 ? (Math.floor(t / 40) % 2 ? 1.2 : .1) : 0; }
        else if (omenW === "stash") { const p = t * .06; v = v * (1 - u) + u * (.3 + 1.1 * Math.max(gs(i, p, 3), gs(i, p + N / 2, 3))); }
        else v = v * (1 - .5 * u) + u * (((Math.floor(t / 45) * 7919 + i * 104729) >>> 0) % 100) / 80;
      }
      if (litT0 >= 0) {          // catching, one after another: a flare as each takes, then it steadies
        const u = t - litT0 - i * litStep;
        v = u < 0 ? 0 : u < 90 ? 1.5 * u / 90 : u < 420 ? v + (1.5 - v) * (1 - (u - 90) / 330) : v;
        if (i === N - 1 && u > 420) litT0 = -1;
      }
      if (outT0 >= 0) { const u = t - outT0 - (i % 7) * 28; v *= u < 0 ? 1 : Math.max(0, 1 - u / 130); }
      lvl[i] = v;
    }
  }

  const X = x => (x - box[0]) / (box[2] - box[0]) * W, Y = y => (y - box[1]) / (box[3] - box[1]) * H;
  const SEQ = [0, 1, 0, 2, 0, 3, 1, 0, 2, 1];   // the flame's drawings, on twos
  function draw(t) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const kx = W / (box[2] - box[0]), ky = H / (box[3] - box[1]);
    ctx.globalCompositeOperation = "source-over";
    if (atlas) for (let i = 0; i < N; i++) {
      const off = 1 - Math.min(1, lvl[i]), o = L[i].off;
      if (off < .02 || !o) continue;
      ctx.globalAlpha = Math.min(1, off * 1.05);
      ctx.drawImage(atlas, o[4], o[5], o[6], o[7], X(o[0]), Y(o[1]), o[2] * kx, o[3] * ky);
    }
    ctx.globalCompositeOperation = "lighter";
    if (!PHONE) for (let i = 0; i < N; i++) {
      const v = lvl[i], q = L[i];
      if (v < .06) continue;
      if (litAtlas && q.lit) {   // its light on what stands round it
        const o = q.lit;
        ctx.globalAlpha = Math.min(1, v * (J.id === "nog" ? .95 : q.k === "bulb" || q.k === "bauble" ? .62 : .9));
        ctx.drawImage(litAtlas, o[4], o[5], o[6], o[7], X(o[0]), Y(o[1]), o[2] * kx, o[3] * ky);
      }
    }
    for (let i = 0; i < N; i++) {
      const v = lvl[i], q = L[i];
      if (v < .06 || PHONE && q.k !== "bulb") continue;
      const bw = q.w * kx, cx = X(q.x), cy = Y(q.y) - (q.k === "flame" ? bw * .8 * v : 0);
      const s = bw * (q.k === "flame" ? 4.2 * Math.min(1.25, v) : q.k === "spark" ? 4.6 * v : q.k === "bauble" ? 1.9 : 2.3 + .9 * Math.max(0, v - 1));
      ctx.globalAlpha = Math.min(1, v) * (q.k === "bauble" ? .2 : q.k === "eye" ? .3 : q.k === "flame" ? .34 : J.id === "nog" ? .24 : litAtlas ? .38 : .5);
      ctx.drawImage(omenW === "snowed" ? glowOf([120, 210, 255]) : q.glow, cx - s / 2, cy - s / 2, s, s);
      // white-hot past full; the amber lamps burn at their middle the whole time, the frozen ones a little
      const hot = (q.k === "bulb" ? J.id === "nog" ? .5 * v : J.id === "snowed" ? .22 * v : 0 : 0) + Math.max(0, v - 1) * 1.4;
      if (hot > .02 && q.k !== "flame" && q.k !== "spark") {
        const c = bw * 1.15;
        ctx.globalAlpha = Math.min(1, hot);
        ctx.drawImage(core, cx - c / 2, cy - c / 2, c, c);
      }
    }
    ctx.globalCompositeOperation = "source-over";
    if (flames) for (let i = 0; i < N; i++) {   // the drawn fires themselves
      const q = L[i], v = lvl[i];
      if (q.k === "flame") {
        if (v < .1) continue;
        const f = v < .3 ? 5 : v < .62 ? 4 : v > 1.2 ? (Math.floor(t / 90) + i) % 2 ? 2 : 3 : SEQ[(Math.floor(t / 110) + i * 3) % 10];
        const w = q.w * kx * 2.5 * (f >= 4 ? 1 : .82 + .18 * Math.min(1.3, v)), h = w * (f >= 4 ? 1 : .86 + .16 * Math.min(1.4, v));
        ctx.globalAlpha = 1;
        ctx.drawImage(flames, f * 176, 0, 176, 176, X(q.x) - w / 2, Y(q.y) - h * .97, w, h);
      } else if (q.k === "spark") {
        if (v < .08) continue;
        const n = Math.floor(t / 66), f = (n * 5 + i * 3 + (n >> 2)) % 6, w = q.w * kx * (1.5 + 1.1 * v), a = (n * 2.399 + i) % 6.283;
        ctx.globalAlpha = 1;
        ctx.translate(X(q.x), Y(q.y)); ctx.rotate(a);
        ctx.drawImage(flames, f * 176, 176, 176, 176, -w / 2, -w / 2, w, w);
        ctx.setTransform(1, 0, 0, 1, 0, 0);
      }
    }
    ctx.globalAlpha = 1;
  }

  function busy(t) {
    return omenW || litT0 >= 0 || outT0 >= 0 || fl || moodK || (spinT0 >= 0 && (spinEnd < 0 || t - spinEnd < 400)) || t - nearT0 < 700 || t - lastReel < 500;
  }

  // Ticks come from the page's one frame clock (frameloop.js: FrameLoop.raf(cb, wait)) where it is loaded, asked for
  // only when the next draw is due; else a timer to just before then and one animation frame.
  let timer = 0;
  function schedule(wait) {
    if (raf) return;
    if (window.FrameLoop) { raf = FrameLoop.raf(frame, wait); return; }
    if (wait > 12) { raf = -1; timer = setTimeout(() => { timer = 0; raf = requestAnimationFrame(frame); }, wait - 8); }
    else raf = requestAnimationFrame(frame);
  }
  function unschedule() {
    if (!raf) return;
    if (window.FrameLoop && raf > 0) FrameLoop.cancel(raf);
    else if (raf > 0) cancelAnimationFrame(raf);
    if (timer) { clearTimeout(timer); timer = 0; }
    raf = 0;
  }
  function frame(t) {
    raf = 0;
    if (!ready || !cv) return;
    if (t - lastSize > 500 || !lastSize) size(t);
    let gap = 500;
    if (shown) {
      gap = RM ? 1e9 : busy(t) ? (PHONE ? 50 : 33) : bonus || world ? (PHONE ? 80 : 50) : (PHONE ? 80 : 66);
      if (t - lastDraw >= gap - 2 || lastDraw === 0) {
        lastDraw = t;
        if (RM) { for (let i = 0; i < N; i++) lvl[i] = .95; } else levels(t);
        draw(t);
      }
    }
    if (!RM) schedule(shown ? Math.max(0, gap - (t - lastDraw)) : 500);
  }
  // something happened: draw on the next tick, not after the rest's longer wait
  function kick() { unschedule(); lastDraw = 0; schedule(0); }

  function mount() {
    cv = document.getElementById("framelights");
    if (!cv) return;
    ctx = cv.getContext("2d");
    core = glowSprite(null, true);
    load();
    matchMedia(WIDE_Q).addEventListener("change", () => { load(); });
    document.addEventListener("visibilitychange", () => { lastSize = 0; if (!document.hidden) kick(); });
    addEventListener("resize", () => { lastSize = 0; lastDraw = 0; kick(); });
  }

  const now = () => performance.now();
  window.FrameLights = {
    // a spin starts (the reveal): the chase runs until the last reel has landed
    spin() { spinT0 = now(); spinEnd = -1; kick(); },
    // a reel landed; the last one ends the chase
    reel(r, of = 7) {
      const t = now();
      reelHit[Math.max(0, Math.min(15, r))] = lastReel = t;
      if (r >= of - 1) { if (spinT0 >= 0) spinEnd = t; if (moodK === "anticipation") moodK = null; }
      kick();
    },
    // boardFlash's kinds: "win" (v = how many wins), "multi" (v = the multiplier), "fs" (a feature)
    flash(kind, v = 1) {
      const ms = kind === "fs" ? 1800 : kind === "multi" ? 1500 : 1200 + 250 * Math.min(4, v);
      fl = { kind, v, t0: now(), ms }; kick();
    },
    // the characters' reactions: big_win, bonus, anticipation, lose (the rest leave the lights be)
    mood(kind) {
      const ms = { big_win: 3600, bonus: 2600, anticipation: 4000, lose: 1100 }[kind];
      if (!ms) return;
      if (kind === "lose" && (moodK === "big_win" || moodK === "bonus")) return;
      moodK = kind; moodT0 = now(); moodMs = ms; kick();
    },
    // the bonus being played (null back in the base game)
    mode(k) { bonus = k || null; kick(); },
    // a world's own lights (worldlook.js: { id, lights, off, lit, flames, aspect, opening }), or null: the base frame's bulbs
    world(set) {
      world = set; outT0 = -1;
      if (set && set.flames) flames = set.flames; else if (!set) flames = null;
      if (set) use(set); else if (baseSet) use(baseSet); else { ready = false; if (ctx) ctx.clearRect(0, 0, W, H); }
    },
    // the lights catch one after another over ms (dark until their turn); snuff: they die
    enter(ms = 700) { litT0 = now(); litStep = ms / Math.max(1, N); outT0 = -1; kick(); },
    dark() { litT0 = now() + 1e7; litStep = 0; kick(); },
    // a world is coming: the lights feel it over ms (null: over)
    omen(w, ms = 900) { omenW = w || null; omenT0 = now(); omenMs = ms; kick(); },
    snuff() { outT0 = now(); kick(); },
    // a burst round a point on the frame, as fractions of it (k: how hard)
    near(x, y, k = 1) { nearX = x; nearY = y; nearT0 = now(); nearK = k; kick(); },
    state: () => ({ side, ready, world: S && S.id, box, lvl: Array.from(lvl.slice(0, N)).map(v => +v.toFixed(2)), n: N, w: W, h: H, shown, raf: !!raf, lastDraw: Math.round(lastDraw) }),   // QA
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
