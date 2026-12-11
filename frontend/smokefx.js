/* Slay Ride: the smoke player. Every puff of smoke in the game is a Blender fluid simulation (Mantaflow gas, drawn in
   the game's ink style: tools/slayride/blender/smoke_sim.py, packed by tools/slayride/smoke_pack.py) - owner,
   2026-12-10: "Make sure the smoke is computer generated in blender ... instead of just in the artwork itself".

   A clip is a ONE-SHOT puff (released, rising, curling, shrinking away), one sprite sheet + JSON in assets/fx/smoke/.
   Continuous smoke (Santa's cigar, the lounge chimney) is an EMITTER that releases a random clip every so often, each
   with its own scale, mirror and drift, so the stream never repeats in step and has no loop seam.

   Two sheet layouts: a GRID (every frame a full cell, `cols` x `rows`) and a TRIMMED atlas (`rects`: each frame only
   its own ink, [sx, sy, w, h, ox, oy] - where it is in the sheet and where it sits in the full fw x fh cell; w 0 is
   an empty frame). A trimmed clip is a fraction of the bytes and GPU memory of the same clip in a grid. A trimmed
   puff draws its frame into a small canvas of its own (fixed size: a new frame or its fade-out is a repaint of that
   canvas only - no restyle, no relayout, no re-layering of the page under it).

     SmokeFX.load(["wisp_a", ...])              -> Promise; fetches the JSON and holds the sheets (never released)
     SmokeFX.spawn(name, parent, x, y, opts)    -> one puff, its emitter point at (x, y) px in parent
         opts: scale (1), flip (false), speed (1), z, onEnd, fade (0: none; f in 0..1: the puff thins out to nothing
               over the clip's last 1 - f, for clips that end high and wide rather than shrunk to a point)
     SmokeFX.emitter(names, parent, x, y, opts) -> { move(x, y), stop(), pause(on) }; opts: every [min, max] ms, scale
                                                   [min, max], base (a number, or a function read at each release:
                                                   the host's own scale), flip (default: a coin toss each release;
                                                   false keeps the clip's own lean, e.g. the chimney's wind), plus
                                                   spawn opts
     SmokeFX.draw(ctx, name, t, x, y, scale)    -> draws the frame at clip time t (0..1) on a 2D canvas, emitter at x, y;
                                                   false once the clip is over (for canvas effects such as tile bursts)
   One requestAnimationFrame loop drives every puff (time-based: a slow frame skips frames, it never slows the smoke).
   Frames step at the clip's own rate (30 fps). Reduced motion: emitters release half as often. Hidden tab: nothing runs. */
(function () {
  const BASE = "assets/fx/smoke/";
  const clips = {};           // name -> { info, img }
  const live = new Set();     // puffs playing
  let raf = 0;

  function load(names) {
    return Promise.all(names.map(n => clips[n] ? Promise.resolve(clips[n]) :
      fetch(BASE + n + ".json").then(r => r.json()).then(info => new Promise(res => {
        const img = new Image();
        img.decoding = "async";
        img.onload = () => res(clips[n] = { info, img });
        img.onerror = () => res(null);
        img.src = BASE + n + ".webp";
      })).catch(() => null)));
  }

  // one frame of a trimmed clip into the puff's canvas (a full fw x fh cell, sheet px), at the puff's fade
  function place(p, f, a) {
    const r = p.clip.info.rects[f], x = p.in;
    x.clearRect(0, 0, x.canvas.width, x.canvas.height);
    if (!r || !r[2] || a <= 0) return;
    x.globalAlpha = a;
    x.drawImage(p.clip.img, r[0], r[1], r[2], r[3], r[4], r[5], r[2], r[3]);
  }
  const spare = [];           // spare puff canvases (a chimney releases one every second or two)

  function tick(now) {
    raf = 0;
    for (const p of live) {
      const c = p.clip.info;
      const f = Math.floor((now - p.t0) / 1000 * c.fps * p.speed);
      if (f >= c.frames) {
        p.el.remove(); live.delete(p);
        if (p.in && spare.length < 6) spare.push(p.in.canvas);
        if (p.onEnd) p.onEnd();
        continue;
      }
      if (f !== p.f && f >= 0) {
        p.f = f;
        const u = p.fade ? Math.max(0, (f / c.frames - p.fade) / (1 - p.fade)) : 0, a = 1 - u * u * (3 - 2 * u);
        if (p.in) place(p, f, a);
        else {
          p.el.style.backgroundPosition = `${-(f % c.cols) * c.fw * p.k}px ${-Math.floor(f / c.cols) * c.fh * p.k}px`;
          if (p.fade) p.el.style.opacity = u > 0 ? a.toFixed(3) : "";
        }
      }
    }
    if (live.size) raf = requestAnimationFrame(tick);
  }

  function spawn(name, parent, x, y, o = {}) {
    const clip = clips[name];
    if (!clip || !parent) return null;
    const c = clip.info, k = o.scale || 1;
    const el = document.createElement("div");
    el.className = "smokefx";
    el.setAttribute("aria-hidden", "true");
    const ax = o.flip ? c.fw - c.anchor[0] : c.anchor[0];
    const sheet = { backgroundImage: `url("${clip.img.src}")`, backgroundRepeat: "no-repeat",
                    backgroundSize: `${clip.img.naturalWidth * k}px ${clip.img.naturalHeight * k}px` };
    Object.assign(el.style, {
      position: "absolute", left: (x - ax * k) + "px", top: (y - c.anchor[1] * k) + "px",
      width: c.fw * k + "px", height: c.fh * k + "px", pointerEvents: "none",
      transform: o.flip ? "scaleX(-1)" : "", transformOrigin: `${ax * k}px ${c.anchor[1] * k}px`,
      zIndex: o.z == null ? "" : String(o.z),
    }, c.rects ? {} : Object.assign(sheet, { backgroundSize: `${c.cols * c.fw * k}px ${c.rows * c.fh * k}px`, backgroundPosition: "0 0" }));
    let inner = null;
    if (c.rects) {   // a trimmed clip: each frame drawn into a canvas the size of the cell
      const cv = spare.pop() || document.createElement("canvas");
      cv.width = c.fw; cv.height = c.fh;                  // (also clears a reused one)
      Object.assign(cv.style, { position: "absolute", left: "0", top: "0", width: "100%", height: "100%", display: "block" });
      el.appendChild(cv);
      inner = cv.getContext("2d");
    }
    parent.appendChild(el);
    const p = { el, in: inner, clip, k, t0: performance.now(), f: -1, speed: o.speed || 1, onEnd: o.onEnd,
                fade: o.fade > 0 && o.fade < 1 ? o.fade : 0 };
    live.add(p);
    if (!raf) raf = requestAnimationFrame(tick);
    return p;
  }

  const rnd = (a, b) => a + Math.random() * (b - a);
  const reduced = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  function emitter(names, parent, x, y, o = {}) {
    const every = o.every || [1400, 2200], scale = o.scale || [.9, 1.1];
    let timer = 0, on = true, px = x, py = y, last = "";
    const next = () => {
      if (!on) return;
      if (!document.hidden) {
        // never the same clip twice running when there is a choice (two in step would read as a loop)
        const pool = names.length > 1 ? names.filter(n => n !== last) : names;
        const n = last = pool[Math.floor(Math.random() * pool.length)];
        const base = typeof o.base === "function" ? o.base() : (o.base || 1);
        if (base > 0) spawn(n, parent, px, py, Object.assign({}, o, { scale: rnd(scale[0], scale[1]) * base,
                                                                       flip: o.flip === false ? false : Math.random() < .5 }));
      }
      timer = setTimeout(next, rnd(every[0], every[1]) * (reduced() ? 2 : 1));
    };
    load(names).then(() => { timer = setTimeout(next, o.delay || 0); });
    return {
      move(nx, ny) { px = nx; py = ny; },
      pause(v) { if (on === !v) return; on = !v; clearTimeout(timer); if (on) next(); },
      stop() { on = false; clearTimeout(timer); },
    };
  }

  function draw(ctx, name, t, x, y, scale = 1) {
    const clip = clips[name];
    if (!clip) return false;
    const c = clip.info, f = Math.floor(t * c.frames);
    if (f >= c.frames || f < 0) return false;
    if (c.rects) {
      const r = c.rects[f];
      if (r && r[2]) ctx.drawImage(clip.img, r[0], r[1], r[2], r[3], x + (r[4] - c.anchor[0]) * scale, y + (r[5] - c.anchor[1]) * scale,
                                   r[2] * scale, r[3] * scale);
      return true;
    }
    ctx.drawImage(clip.img, (f % c.cols) * c.fw, Math.floor(f / c.cols) * c.fh, c.fw, c.fh,
                  x - c.anchor[0] * scale, y - c.anchor[1] * scale, c.fw * scale, c.fh * scale);
    return true;
  }

  window.SmokeFX = { load, spawn, emitter, draw, clips };
})();
