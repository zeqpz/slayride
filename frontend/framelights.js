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
  let J = null, atlas = null, glows = [], core = null, cv = null, ctx = null, N = 0, side = null;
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

  function load() {
    const wide = matchMedia(WIDE_Q).matches, k = wide ? "wide" : "sq";
    if (k === side) return;
    side = k; ready = false;
    // (high priority: on a busy HTTP/1.1 host the boot's few hundred requests queue six at a time, and the lights are
    // on screen from the first spin)
    fetch(`assets/frame_${k}.json`, { priority: "high" }).then(r => r.ok ? r.json() : null).then(j => {
      if (!j || !j.bulbs || side !== k) return;
      const im = new Image();
      im.decoding = "async";
      im.fetchPriority = "high";
      im.onload = () => { if (side !== k) return; J = j; atlas = im; N = Math.min(MAXN, j.bulbs.length); ready = true; lastSize = 0; kick(); };
      im.src = "assets/" + j.bulb_atlas;
    }).catch(() => {});
  }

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
    const b = J.bulbs, op = J.opening;
    const spinning = spinT0 >= 0 && (spinEnd < 0 || t - spinEnd < 350);
    for (let i = 0; i < N; i++) {
      // at rest: each its own slow twinkle; in a bonus, a slow chase instead
      let v;
      if (bonus) {
        const p = t * .009;
        v = .42 + .75 * Math.max(gs(i, p, 3), gs(i, p + N / 3, 3), gs(i, p + 2 * N / 3, 3));
      } else {
        v = .8 + .2 * Math.sin(t * rate[i] + ph[i]);
        // a loose bulb: in one 9 s slot in ~8, for a quarter second, it stutters
        const slot = Math.floor((t + ph[i] * 1500) / 9000), u = (t + ph[i] * 1500) % 9000;
        if (((slot * 2654435761 + i * 40503) >>> 0) % 64 < 1 && u < 260 && (u % 90) < 45) v = .12;
      }
      if (spinning) {
        const p = (t - spinT0) * .032, k = spinEnd >= 0 ? Math.max(0, 1 - (t - spinEnd) / 350) : 1;
        const head = Math.max(gs(i, p, 2.2), gs(i, p + N / 3, 2.2), gs(i, p + 2 * N / 3, 2.2));
        v = v * (1 - k) + (.3 + 1.05 * head) * k;
      }
      // a reel landing: the bulbs over and under its column
      const x = b[i][9];
      if (x > op[0] && x < op[2]) {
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
          v = v * (1 - fade) + e * fade;
        } else if (u >= fl.ms) fl = null;
      }
      if (moodK) {
        const u = t - moodT0;
        if (u > moodMs) moodK = null;
        else if (moodK === "big_win") v = .45 + (Math.floor(u / 115) % 5 === b[i][4] ? 1.15 : 0) + .25 * ((Math.floor(u / 60) + i) % 3 === 0);
        else if (moodK === "bonus") v = 1.05 + .45 * gs(i, u * .05, 2.5);
        else if (moodK === "anticipation") v = Math.max(v, .55 + .7 * Math.pow(Math.max(0, Math.sin(u * .0105)), 6));
        else if (moodK === "lose") v *= u < 500 ? 1 - .55 * Math.min(1, u / 180) : .45 + .55 * Math.min(1, (u - 500) / 600);
      }
      if (nearK > 0) {
        const e = bump(t - nearT0, 600);
        if (e > 0) {
          const dx = (b[i][9] - nearX) * 1.4, dy = b[i][10] - nearY;   // the frame is wider than tall
          const k = Math.exp(-(dx * dx + dy * dy) / .012);
          if (k > .02) v = Math.max(v, v + nearK * e * k);
        }
      }
      lvl[i] = v;
    }
  }

  function draw(t) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const b = J.bulbs;
    ctx.globalCompositeOperation = "source-over";
    for (let i = 0; i < N; i++) {
      const off = 1 - Math.min(1, lvl[i]);
      if (off < .02) continue;
      const q = b[i];
      ctx.globalAlpha = Math.min(1, off * 1.05);
      ctx.drawImage(atlas, q[5], q[6], q[7], q[8], q[0] * W, q[1] * H, q[2] * W, q[3] * H);
    }
    ctx.globalCompositeOperation = "lighter";
    for (let i = 0; i < N; i++) {
      const v = lvl[i];
      if (v < .06) continue;
      const q = b[i], cx = q[9] * W, cy = q[10] * H, bw = q[2] * W;
      const s = bw * (2.3 + .9 * Math.max(0, v - 1));
      ctx.globalAlpha = Math.min(1, v) * .5;
      ctx.drawImage(glows[q[4]], cx - s / 2, cy - s / 2, s, s);
      if (v > 1.02) {
        const c = bw * 1.15;
        ctx.globalAlpha = Math.min(1, (v - 1) * 1.4);
        ctx.drawImage(core, cx - c / 2, cy - c / 2, c, c);
      }
    }
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
  }

  function busy(t) {
    return bonus || fl || moodK || (spinT0 >= 0 && (spinEnd < 0 || t - spinEnd < 400)) || t - nearT0 < 700 || t - lastReel < 500;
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
      gap = RM ? 1e9 : busy(t) ? (PHONE ? 50 : 33) : (PHONE ? 80 : 66);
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
    glows = GLOW.map(c => glowSprite(c, false));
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
    // a burst round a point on the frame, as fractions of it (k: how hard)
    near(x, y, k = 1) { nearX = x; nearY = y; nearT0 = now(); nearK = k; kick(); },
    state: () => ({ side, ready, n: N, w: W, h: H, shown, raf: !!raf, lastDraw: Math.round(lastDraw) }),   // QA
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
