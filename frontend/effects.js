/* Slay Ride: the board's effects, drawn (owner, 2026-12-22). Every effect here is a function of TIME ALONE - draw(t) paints
   the same picture for the same t, so a slow frame skips pictures and never slows the show, a replay looks the same twice,
   and the QA page can stop on any millisecond. Cosmetic dice come from FX.rng, seeded by the event being played.

   FX.atlas(name)            Promise<{img, f, ...}> of assets/fx/<name>.webp + .json (tools/slayride/fx/atlas.py), decoded once
   FX.show(draw, pace)       runs draw(t ms) on the one clock below until .end(); t runs at pace() (the game's tempo()), so
                             Rapid and Skip speed the show up the moment they are pressed; .at(ms) resolves when t gets there
   FX.layer(box, density)    a canvas over a box of board px, sized to the pixels it is really shown at
   Bong                      the Christmas Bong (bongShow in index.html stages it) */
(function () {
  const FX = window.FX = {};
  const TAU = Math.PI * 2, clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v, lerp = (a, b, u) => a + (b - a) * u;
  const seg = (t, a, b) => clamp((t - a) / (b - a)), outCubic = u => 1 - (1 - u) ** 3, inQuad = u => u * u, smooth = u => u * u * (3 - 2 * u);
  const damp = (t, rate, hz) => t <= 0 ? 0 : Math.exp(-rate * t) * Math.sin(TAU * hz * t);       // t in s after the hit
  const outBack = (u, s = 1.7) => 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2;
  Object.assign(FX, { clamp, lerp, seg, outCubic, inQuad, smooth, damp, outBack });
  FX.rng = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };

  /* ---- pictures ---- */
  const atlases = {};
  const viaImg = blob => new Promise((res, rej) => { const im = new Image(), u = URL.createObjectURL(blob); im.onload = () => res(im); im.onerror = () => rej(new Error("picture")); im.src = u; });
  const bitmap = blob => window.createImageBitmap ? createImageBitmap(blob).catch(() => viaImg(blob)) : viaImg(blob);
  FX.atlas = name => atlases[name] || (atlases[name] = Promise.all([
    fetch(`assets/fx/${name}.json`).then(r => { if (!r.ok) throw new Error(name + ".json " + r.status); return r.json(); }),
    // (decoded once, off the page's thread, and kept decoded: an <img> can be thrown away and decoded again mid-show)
    fetch(`assets/fx/${name}.webp`).then(r => { if (!r.ok) throw new Error(name + ".webp " + r.status); return r.blob(); }).then(bitmap),
  ]).then(([j, img]) => FX.sheets[name] = Object.assign(j, { img })).catch(e => { delete atlases[name]; throw e; }));
  FX.sheets = {};
  // one picture of an atlas, its own full box's (ax, ay) - a share of its size - at (x, y), drawn k times its atlas size
  FX.put = (g, A, name, x, y, k = 1, ax = .5, ay = .5, rot = 0, kx = 1, ky = 1) => {
    const f = A.f[name]; if (!f) return;
    if (!rot && kx === 1 && ky === 1) { g.drawImage(A.img, f[0], f[1], f[2], f[3], x + (f[4] - f[6] * ax) * k, y + (f[5] - f[7] * ay) * k, f[2] * k, f[3] * k); return; }
    g.save(); g.translate(x, y); if (rot) g.rotate(rot); g.scale(kx, ky);
    g.drawImage(A.img, f[0], f[1], f[2], f[3], (f[4] - f[6] * ax) * k, (f[5] - f[7] * ay) * k, f[2] * k, f[3] * k); g.restore();
  };

  /* ---- the clock: one requestAnimationFrame for every show, never more than about 63 pictures a second ---- */
  const shows = new Set(); let raf = 0, last = 0;
  function frame(now) {
    raf = 0;
    if (now - last >= 14.5) { last = now; for (const s of shows) s.step(now); }
    if (shows.size && !raf) raf = requestAnimationFrame(frame);
  }
  FX.show = (draw, pace = () => 1) => {
    const s = { t: 0, was: performance.now(), waits: [], live: true,
      step(now) {
        s.t += Math.min(120, Math.max(0, now - s.was)) / Math.max(.05, pace()); s.was = now;
        try { draw(s.t); } catch (e) { console.error("effect", e); s.end(); }
        s.wake();
      },
      wake() { for (let i = s.waits.length; i--;) if (s.t >= s.waits[i][0]) s.waits.splice(i, 1)[0][1](); },
      // (a hidden tab draws nothing: a timer carries the show past the mark, so the round never waits on a picture)
      at: ms => s.t >= ms || !s.live ? Promise.resolve() : new Promise(r => {
        const id = setTimeout(() => { if (s.t < ms) { s.t = ms; s.was = performance.now(); } r(); }, (ms - s.t) * pace() + 700);
        s.waits.push([ms, () => { clearTimeout(id); r(); }]);
      }),
      end() { s.live = false; shows.delete(s); for (const w of s.waits.splice(0)) w[1](); } };
    shows.add(s); draw(0);
    if (!raf) raf = requestAnimationFrame(frame);
    return s;
  };

  /* ---- a canvas over a box of board px, in the effects layer ---- */
  FX.density = host => { const r = host.getBoundingClientRect(); return clamp((r.width / (host.offsetWidth || 1)) * Math.min(2, window.devicePixelRatio || 1), .1, 2); };
  FX.canvas = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); return c; };
  FX.layer = (host, box, k, z, cls = "") => {
    const c = FX.canvas(box.w * k, box.h * k); c.className = "fxcv " + cls; c.setAttribute("aria-hidden", "true");
    Object.assign(c.style, { left: box.x + "px", top: box.y + "px", width: box.w + "px", height: box.h + "px", zIndex: z });
    host.appendChild(c);
    const g = c.getContext("2d");
    return { c, g, clear() { g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, c.width, c.height); g.setTransform(k, 0, 0, k, -box.x * k, -box.y * k); }, remove() { c.remove(); c.width = c.height = 0; } };
  };
  // the same picture smeared along one axis: n copies laid over a run of `len` px, each worth 1/n of it (a box blur with
  // its own outline kept: what a camera's open shutter draws)
  FX.smear = (src, len, n = 12) => {
    const c = FX.canvas(src.width, src.height + len), g = c.getContext("2d");
    g.globalCompositeOperation = "lighter"; g.globalAlpha = 1 / n;
    for (let i = 0; i < n; i++) g.drawImage(src, 0, len * i / (n - 1));
    return c;
  };

  /* ==================================================================================================================
     THE CHRISTMAS BONG. A clear glass as tall as the reel window: lip, a run of straight tube of any length, a round belly
     on its foot; water, smoke, a bowl; the Christmas lights wound round it; the multiplier in carved ice.
     Its beats (ms at pace 1): it falls and LANDS at 322 (each row breaks as the belly passes: bongShow's own times), the
     bowl catches at 560, the pull from 640 - water boils, smoke climbs, the lights run up with it, the number rides it up -
     and SLAMS at 1300; the snow is blown off the lip with the cloud at 1400; the number is held; at OUT it dips and lifts
     away, and the number breaks into one small number for each cell. */
  const LAND = 322, CATCH = 560, PULL = 640, SLAM = 1300, BLOW = 1400;
  const COL = ["r", "g", "y", "b", "w"];
  class Bong {
    // col: the column's box; o: { tube (width of the glass tube, board px), label ("x16" | "MAX"), seed, dir (-1 | 1), k (px a board px), pace }
    constructor(host, col, o) {
      const A = this.A = FX.sheets.bong, M = this.M = FX.sheets.bongsmoke;
      this.o = o; this.u = o.tube / A.tube;                           // board px an atlas px
      this.foot = col.y + col.h + 40 - (o.lift || 0); this.lip = col.y - 34 - (o.lift || 0);
      this.cx = col.x + col.w / 2; this.H = (this.foot - this.lip) / this.u;
      this.max = o.label === "MAX"; this.take = o.take || "B"; this.blow = this.take === "B" ? 1130 : BLOW;
      const hw = o.tube * 1.42, head = o.tube * 1.62;
      this.box = { x: this.cx - hw, y: this.lip - head, w: hw * 2, h: this.foot - this.lip + head + 26 };
      this.host = host; this.k = o.k;
      this.back = FX.layer(host, this.box, o.k, 7 + (o.z || 0), "bong");
      this.front = FX.layer(host, this.box, o.k, 11 + (o.z || 0), "bongnum");
      this.out = 1e9;                                                  // set by leave()
      const R = this.R = FX.rng(o.seed), r = (a, b) => a + (b - a) * R();
      // the measures, atlas px from the axis and the foot (y up is negative)
      const S = A.rawS, yb = this.H - 1063 * S;                         // the base piece's top edge, from the lip's top
      this.yb = yb; this.belly = { y: yb + 480 * S, r: 392 * S }; this.neck = 300 * S;   // (from the lip's top)
      const run = yb + 46 - this.neck, n = Math.max(1, Math.round((run - 40) / A.wire.pitch)), y0 = this.neck + (run - (n - 1) * A.wire.pitch) / 2;
      this.turns = Array.from({ length: n }, (_, i) => y0 + i * A.wire.pitch);
      this.bulbs = [];
      const Rw = A.tube / 2 + 5;
      this.turns.slice().reverse().forEach((y, i) => { for (const s of [-1, 1]) this.bulbs.push({ x: s * Rw * .985, y: y - s * A.wire.pitch * .22 + A.wire.tilt * .2, s, k: r(.8, .9) }); });
      const by = this.belly.y + 36;
      for (const a of [-62, 2, 60]) { const q = a * Math.PI / 180; this.bulbs.unshift({ x: A.wire.rb * Math.sin(q), y: by + A.wire.eb * Math.cos(q) - 10 * Math.cos(q * 3), s: Math.sign(a) || 1, k: r(.84, .94), low: true }); }
      this.bellyWire = by;
      this.bulbs.sort((a, b) => b.y - a.y);
      const c0 = Math.floor(R() * 5);
      this.bulbs.forEach((b, i) => Object.assign(b, { c: COL[(c0 + i) % 5], hz: r(2.2, 2.9), ph: r(0, TAU), tw: r(.35, .8), seed: r(0, 100) }));
      this.bub = Array.from({ length: 26 }, (_, i) => ({ x: r(-.8, .8), p: r(420, 900), o: r(0, 1), n: Math.floor(r(0, 5)), w: r(3, 11), f: i / 26 }));
      this.sparks = Array.from({ length: 16 }, (_, i) => ({ t: i < 6 ? PULL + 20 + r(0, 80) : PULL + 60 + r(0, 560), vx: r(-.16, .16), vy: r(-.62, -.3), life: r(260, 460), s: r(.7, 1.25) }));
      this.flakes = Array.from({ length: 14 }, () => ({ x: r(-1, 1), vx: r(-.09, .09), vy: r(-.16, .02), s: r(3, 7), d: r(0, 90) }));
      this.lumps = [[0, .3, -430, -640, -7], [.3, .44, -150, -1010, 9], [.44, .74, 190, -820, -5], [.74, .86, 420, -930, 12], [.86, 1, 610, -480, 6]].map(q => q.map((v, i) => i < 2 ? v : v * r(.85, 1.15) * (i === 4 ? o.dir : 1)));
      this.glass = this.compose();
      this.number = this.numeral();
      this.gloss = this.shine();
    }
    /* the still pictures, put together once at the size they are shown */
    sheet(w, h, paint) { const k = this.k * this.u, c = FX.canvas(w * k, h * k), g = c.getContext("2d"); g.setTransform(k, 0, 0, k, 0, 0); paint(g); return c; }
    compose() {
      const A = this.A, H = this.H, W = A.f.top[6], fade = A.fade, f = n => A.f[n], TW = f("tube")[7];
      const piece = (g, n, y) => FX.put(g, A, n, 0, y, 1, 0, 0);
      this.gw = W;
      return this.sheet(W, H, g => {
        g.globalCompositeOperation = "lighter";                        // the pieces' ends are ramps: added, they cross-fade
        piece(g, "top", 0); piece(g, "base", this.yb);
        let y = f("top")[7] - fade; const end = this.yb + fade;
        while (y < end - 1) {
          const len = Math.min(TW, end - y), rest = end - y - len > 1;
          const t = this.sheet(W, len, q => {
            FX.put(q, A, "tube", 0, 0, 1, 0, 0);
            q.globalCompositeOperation = "destination-in";
            const a = q.createLinearGradient(0, 0, 0, len); a.addColorStop(0, "transparent"); a.addColorStop(Math.min(.5, fade / len), "#000"); a.addColorStop(Math.max(.5, 1 - fade / len), "#000"); a.addColorStop(1, "transparent");
            q.fillStyle = a; q.fillRect(0, 0, W, len);
          });
          g.drawImage(t, 0, y, W, len); y += len - (rest ? fade : 0);
          if (!rest) break;
        }
      });
    }
    // the two long highlights alone: they pass, thinly, over the number, so it stands inside the glass
    shine() {
      const A = this.A, h = 230;
      return this.sheet(A.tube, h, g => { const f = A.f.tube; g.drawImage(A.img, f[0], f[1] + 120, f[2], h, f[4] - (A.axis - A.tube / 2), 0, f[2], h); });
    }
    numeral() {
      const A = this.A, lab = this.o.label, names = lab === "MAX" ? ["nmax"] : ["nx", ...lab.slice(1)].map((c, i) => i ? "n" + c : c);
      const tight = -.085 * 150, ws = names.map(n => A.f[n][6]), w = ws.reduce((a, b) => a + b, 0) + tight * (names.length - 1), h = lab === "MAX" ? A.f.nmax[7] : 152;
      const want = this.o.numW / this.u, k = Math.min(want / w, 1.15 * A.tube / h);
      const c = this.sheet(w * k + 8, h * k + 8, g => { g.translate(4, 4); g.scale(k, k); let x = 0; names.forEach((n, i) => { const f = A.f[n]; g.drawImage(A.img, f[0], f[1], f[2], f[3], x + f[4], h - f[7] + f[5], f[2], f[3]); x += ws[i] + tight; }); });
      return { c, w: w * k + 8, h: h * k + 8, blur: [FX.smear(c, c.height * .3, 9), FX.smear(c, c.height * .75, 14)] };
    }
    /* how lit a bulb is at t: dark while it falls, all on with the landing, up with the smoke, all on with the slam, then a twinkle */
    lit(b, i, t) {
      const n = this.bulbs.length, u = i / n;
      let L = .10 + .08 * Math.sin(t / 47 + b.seed);
      if (t >= LAND) { const a = t - LAND; L = a < 90 ? 1.15 : Math.max(.12, 1.1 * Math.exp(-(a - 90) / 120)) * (Math.sin(t / 19 + b.seed * 7) > -.55 ? 1 : .35); }
      if (t >= PULL) {                                                   // the run: three dark, two lit, climbing faster as the smoke does
        const p = t - PULL, front = p / 430, run = ((i - p / (this.max ? 26 : 34)) % 5 + 5) % 5;
        L = u < front ? (run < 2 ? 1 : .22) : L * .8;
      }
      if (t >= SLAM) {
        const a = t - SLAM;
        if (a < 260) L = Math.floor(a / 52) % 2 ? .3 : 1.45;
        else if (this.max) { const run = ((i - a / 44) % 4 + 4) % 4; L = run < 2 ? 1.25 : .3; }
        else L = lerp(1.2, .78 + .22 * Math.sin(t / 1000 * TAU * b.tw + b.ph), clamp((a - 260) / 260)) * (Math.sin(t / 1000 * b.tw * 2.1 + b.seed) > .965 ? .35 : 1);
      }
      return L;
    }
    // the glass's own move: [y (board px, up is negative), squash of its height, tilt (rad)]
    body(t) {
      const D = this.foot + 60;                                           // it comes from over the top of the board
      if (t < LAND) { const u = t / LAND; return [-(1 - u * u) * D, 1 + .05 * u, 0]; }
      const a = (t - LAND) / 1000; let y = 0, sq = 1 - .115 * Math.exp(-11 * a) * Math.cos(TAU * 4.6 * a), r = .012 * this.o.dir * damp(a, 6, 4.4);
      if (t > PULL && t < SLAM) { const p = seg(t, PULL, SLAM); sq += .006 * Math.sin(t / 17) * p; r += .0045 * Math.sin(t / 13) * p; }
      if (t >= SLAM) { const s = (t - SLAM) / 1000; sq += .035 * damp(s, 8, 5.2); r += .016 * this.o.dir * damp(s, 6.5, 5.6); }
      if (t >= this.out) {
        const s = t - this.out;
        if (s < 105) sq -= .055 * Math.sin(s / 105 * Math.PI * .62); else { const u = (s - 105) / 235; sq = 1 + .05 * Math.min(1, u * 3); y = -D * 1.12 * u * u; }
      }
      return [y, sq, r];
    }
    draw(t) {
      const [y, sq, rot] = this.body(t), B = this.back, u = this.u;
      const v = Math.abs(this.body(t + 4)[0] - this.body(t - 4)[0]) / 8;   // board px a ms
      B.c.style.transform = y ? `translate3d(0,${y.toFixed(1)}px,0)` : "";
      B.clear(); const g = B.g;
      // its shadow on the reel window's floor, gathering as it comes down (drawn where the floor is, not where the glass is)
      const near = y < 0 ? clamp(1 + y / 520) : 1;
      if (near > 0 && y > -B.c.offsetHeight) { g.save(); g.translate(this.cx, this.foot - 6 - y); g.globalAlpha = .5 * near * near; g.fillStyle = "#05040c"; g.beginPath(); g.ellipse(0, 0, this.o.tube * (1.25 - .3 * near), 15, 0, 0, TAU); g.fill(); g.restore(); }
      const fast = clamp((v - .5) / 2.2);
      if (fast > .02) this.smears(g, t, fast, y < 0 && t > LAND);
      if (fast < .98) { g.save(); g.globalAlpha = 1 - fast; this.pose(g, sq, rot); this.paint(g, t); g.restore(); }
      this.over(t, y);
    }
    pose(g, sq, rot) { g.translate(this.cx, this.foot); g.rotate(rot); g.scale(this.u / Math.sqrt(sq), this.u * sq); g.translate(0, -this.H); }
    // the whole glass smeared along its fall: a still of it (lights off, or as it leaves) drawn over the shutter's length
    smears(g, t, a, leaving) {
      const key = leaving ? "sOut" : "sIn";
      if (!this[key]) {
        const c = FX.canvas(this.box.w * this.k, (this.H * this.u + 40) * this.k), q = c.getContext("2d");
        q.setTransform(this.k, 0, 0, this.k, -this.box.x * this.k, -(this.lip - 40) * this.k);
        this.pose(q, 1, 0); this.paint(q, leaving ? t : 1); this[key] = [FX.smear(c, 34 * this.k, 9), FX.smear(c, 92 * this.k, 16)];
      }
      const [s1, s2] = this[key], y0 = this.lip - 40, w = this.box.w, k = this.k;
      g.globalAlpha = Math.min(1, a * 1.25) * (1 - clamp((a - .45) / .4)); if (g.globalAlpha > 0) g.drawImage(s1, this.box.x, y0 - 17, w, s1.height / k);
      g.globalAlpha = clamp((a - .4) / .4); if (g.globalAlpha > 0) g.drawImage(s2, this.box.x, y0 - 46, w, s2.height / k);
      g.globalAlpha = 1;
    }
    /* everything that is part of the glass, in atlas px: x 0 on the axis, y 0 at the lip's top, H at the foot */
    paint(g, t) {
      const A = this.A, M = this.M, W = this.gw, H = this.H, ax = A.axis, b = this.belly, a0 = g.globalAlpha, S = A.rawS;
      const inTube = () => { g.beginPath(); g.moveTo(-100, 44); g.lineTo(-100, this.yb + 30); g.arc(0, b.y, b.r, -Math.PI / 2 - .56, -Math.PI / 2 + .56, true); g.lineTo(100, 44); g.ellipse(0, 44, 100, 27, 0, 0, Math.PI, true); g.closePath(); };
      // the dark of the glass behind everything in it
      g.fillStyle = "rgba(24, 27, 62, .62)"; inTube(); g.fill();
      for (const y of this.turns) FX.put(g, A, "wb", A.wire.at.wb[0], y - A.wire.pitch / 2 + A.wire.at.wb[1], 1, 0, 0);
      FX.put(g, A, "bb", A.wire.at.bb[0], this.bellyWire + A.wire.at.bb[1], 1, 0, 0);
      // the water: its line tips and settles after the landing, heaves while it boils
      const s = (t - LAND) / 1000, boil = seg(t, PULL, PULL + 90) * (1 - .8 * seg(t, SLAM, SLAM + 420));
      const tip = this.o.dir * .27 * damp(s, 2.6, 1.9) + boil * .035 * Math.sin(t / 43), wy = b.y - b.r * .06 + 12 * damp(s, 3.2, 3.1) - boil * 9 + boil * 4 * Math.sin(t / 29);
      const half = Math.sqrt(Math.max(1, b.r * b.r - (wy - b.y) ** 2)) - 1;
      g.save(); g.beginPath(); g.arc(0, b.y, b.r, 0, TAU); g.clip();
      g.save(); g.translate(0, wy); g.rotate(tip);
      g.beginPath(); g.rect(-b.r * 1.3, 0, b.r * 2.6, b.r * 2); g.clip();
      g.globalAlpha = a0 * .93; FX.put(g, A, "water", -6 * Math.sin(t / 300), -6 - 5 * Math.sin(t / 210), 1.08, .5, 0);
      g.globalAlpha = a0;
      for (const q of this.bub) {                                         // a few always, all of them on the pull
        if (q.f > .22 + .78 * boil) continue;
        const p = (t / (q.p * lerp(2.2, .62, boil)) + q.o) % 1, deep = b.r * 1.02;
        const x = q.x * b.r * (.35 + .5 * p) + Math.sin(p * 9 + q.o * 9) * q.w, yy = deep * (1 - p) + 4;
        if (p > .93) FX.put(g, A, "pop", x, 3, .8); else FX.put(g, A, "bub" + q.n, x, yy, .55 + .6 * p);
      }
      g.restore();
      g.save(); g.translate(0, wy); g.rotate(tip); g.scale(half * 2 / 412, half * 2 / 412 * (1 + .25 * boil * Math.sin(t / 37))); g.globalAlpha = a0 * .96; FX.put(g, A, "surface", 0, 0, 1); g.restore();
      g.restore(); g.globalAlpha = a0;
      // the smoke: a drawn column that climbs as a loop, swaying, behind its own rolling head
      if (t > PULL + 40) {
        const c = M.f.col, cw = c[6], ch = c[7], p = t - PULL - 40, top = lerp(wy + 6, -60, smooth(clamp(p / 620)) ** .9), bot = wy + 10;
        const roll = (p < 700 ? p * .62 : 434 + (p - 700) * .17) % ch;
        g.save(); inTube(); g.clip();
        for (const [kx, off, al, dx, sp] of [[-.92, .47, .55, 14, 1.25], [1.04, 0, 1, 0, 1]]) {       // a paler one behind, mirrored and quicker
          g.globalAlpha = a0 * al;
          const step = 6, k = Math.abs(kx), rr = (roll * sp + off * ch) % ch;
          for (let yy = Math.max(top, 20), hh; yy < bot; yy += hh) {
            const src = ((yy / k + rr) % ch + ch) % ch; hh = Math.max(.5, Math.min(step, (ch - src) * k)); const sway = dx + 9 * Math.sin(yy / 61 + t / 170) + 5 * Math.sin(yy / 27 - t / 110), wide = 1 + .09 * Math.sin(yy / 43 - t / 140);
            const w = cw * k * wide * (yy < top + 46 ? .55 + .45 * (yy - top) / 46 : 1);
            g.save(); if (kx < 0) g.scale(-1, 1);
            g.drawImage(M.img, c[0], c[1] + src, c[2], hh / k, (kx < 0 ? -sway : sway) - w / 2, yy, w, hh + .6); g.restore();
          }
        }
        g.globalAlpha = a0;
        if (p < 640) { const q = p / 640, kk = lerp(.42, .74, outCubic(q)); FX.put(g, M, "puff" + (q < .25 ? 0 : 1), 6 * Math.sin(t / 60), top + 95 * kk, kk, .5, .74, .1 * Math.sin(t / 70)); }
        g.restore();
      }
      // the bowl: its stem is in the belly, under the front glass; its cup is outside
      const bk = 1, bx = -4, byy = this.yb + 46, draw = (n, al) => { if (al > .01) { g.globalAlpha = a0 * al; FX.put(g, A, n, bx, byy, bk, .53, .30); } };
      const cup = byy + (182 - .30 * 430) * bk;                            // the cup's ring: under it the stem
      const pull = seg(t, PULL, PULL + 60) * (1 - seg(t, SLAM + 60, SLAM + 420)), puls = .72 + .28 * Math.sin(t / 26) * Math.sin(t / 61);
      const bowl = () => { draw("bowl_cold", 1); draw("bowl_lit", seg(t, CATCH, CATCH + 70) * (t > SLAM + 420 ? .75 + .25 * Math.sin(t / 160) : 1)); draw("bowl_flare", pull * puls); g.globalAlpha = a0; };
      g.save(); g.beginPath(); g.rect(-200, cup, 400, 400); g.clip(); bowl(); g.restore();
      g.drawImage(this.glass, -ax, 0, W, H);
      g.save(); g.beginPath(); g.rect(-200, cup - 400, 400, 400); g.clip(); bowl(); g.restore();
      if (pull > .02) { g.save(); g.globalCompositeOperation = "lighter"; g.globalAlpha = a0 * pull * (.45 + .3 * puls); FX.put(g, A, "halo_y", bx + 4, byy + 4, 2.5 + .35 * puls); g.globalAlpha = a0 * pull * .5; FX.put(g, A, "halo_r", bx + 4, byy, 1.5); g.restore(); }
      this.embers(g, t, bx + 2, byy - 6);
      // the lights
      for (const y of this.turns) FX.put(g, A, "wf", A.wire.at.wf[0], y + A.wire.at.wf[1], 1, 0, 0);
      FX.put(g, A, "bf", A.wire.at.bf[0], this.bellyWire + A.wire.at.bf[1], 1, 0, 0);
      const v = t < LAND ? t / LAND : 0, lift = t > this.out + 105 ? clamp((t - this.out - 105) / 120) : 0;
      this.bulbs.forEach((q, i) => {
        const L = this.lit(q, i, t), a = t - LAND - i * 5, h = t - SLAM - 25 - i * 3;
        // hung on their wire: thrown up and out by the fall, whipped down through the bottom on the landing, knocked by the slam
        const w = q.s * (-.95 * v * v + (a > 0 ? -.95 * Math.exp(-3.4 * a / 1000) * Math.cos(TAU * q.hz * a / 1000) : 0) + .3 * damp(h / 1000, 3.6, q.hz) + .5 * lift) + .03 * Math.sin(t / 420 + q.ph);
        FX.put(g, A, "off_" + q.c, q.x, q.y, q.k, .5, .03, -w);
        if (L > .02) { g.globalAlpha = a0 * clamp(L); FX.put(g, A, "on_" + q.c, q.x, q.y, q.k, .5, .03, -w); }
        if (L > .3) { const d = 66 * q.k; g.globalCompositeOperation = "lighter"; g.globalAlpha = a0 * clamp((L - .25) * .85); FX.put(g, A, "halo_" + q.c, q.x + Math.sin(w) * d, q.y + Math.cos(w) * d, (1.05 + .55 * clamp(L - .7, 0, .8)) * (window.MOBILE ? .8 : 1)); g.globalCompositeOperation = "source-over"; }
        g.globalAlpha = a0;
      });
      // the snow on the lip: it jumps with the landing, and the cloud blows it off in two lumps
      if (t < this.blow) FX.put(g, A, "snow", 0, 22 - 26 * Math.max(0, damp((t - LAND - 15) / 1000, 9, 2.8)), 1, .5, .36, 0, 1, 1 + .1 * damp((t - LAND) / 1000, 7, 4));
      else {
        const s = (t - this.blow) / 1000, f = A.f.snow;
        if (s < .6) for (const [a, b, vx, vy, w] of this.lumps) {
          const x = f[2] * a, lw = f[2] * (b - a), kk = 1 - .75 * s; g.save(); g.translate(x + lw / 2 - f[2] / 2 + vx * s, 14 + vy * s + 2300 * s * s); g.rotate(w * s); g.scale(kk, kk);
          g.drawImage(A.img, f[0] + x, f[1], lw, f[3], -lw / 2, -f[3] * .4, lw, f[3]); g.restore();
        }
      }
    }
    // coals thrown off the bowl: short strokes along their own arcs, yellow to red to gone
    embers(g, t, x0, y0) {
      g.save(); g.lineCap = "round";
      for (const e of this.sparks) {
        const a = t - e.t; if (a < 0 || a > e.life) continue;
        const p = a / e.life, X = a => [x0 + e.vx * a + 9 * Math.sin(a / 60 + e.s * 9), y0 + e.vy * a + .00062 * a * a], [x, y] = X(a), [x1, y1] = X(Math.max(0, a - 26));
        for (const [w, c] of [[7, "#2b0a06"], [4.4, p < .4 ? "#FFE27A" : p < .7 ? "#FF9A2E" : "#E4401C"]]) { g.strokeStyle = c; g.lineWidth = w * e.s * (1 - p * .7); g.beginPath(); g.moveTo(x1, y1); g.lineTo(x, y); g.stroke(); }
      }
      g.restore();
    }
    /* what does not leave with the glass: the snow thrown up at the foot, the ring, the number, the cloud */
    over(t, bodyY) {
      const F = this.front, g = F.g, M = this.M, u = this.u; F.clear();
      const ring = (a, dur, x, y, k0, k1, half) => { if (a < 0 || a >= dur) return; const p = a / dur, n = Math.min(5, Math.floor(p * 6)), k = lerp(k0, k1, outCubic(p)); g.save(); g.beginPath(); g.rect(this.box.x, half < 0 ? this.box.y : y, this.box.w, half < 0 ? y - this.box.y : this.box.h); g.clip(); FX.put(g, M, "ring" + n, x, y, k * u); g.restore(); };
      ring(t - LAND, 430, this.cx, this.foot - 26, 1, 1.75, 1);          // (only its near half: the far one is behind the foot)
      const a = t - LAND;
      if (a > 0 && a < 620) { g.save(); g.lineCap = "round"; for (const f of this.flakes) { const s = a - f.d; if (s < 0 || s > 520) continue; const x = this.cx + f.x * this.o.tube * .9 + f.vx * s * 1.6, y = this.foot - 14 + f.vy * 1.9 * s + .0011 * s * s, vy = f.vy * 1.9 + .0022 * s; g.globalAlpha = 1 - (s / 520) ** 3; g.strokeStyle = "#F4F1FF"; g.lineWidth = f.s; g.beginPath(); g.moveTo(x, y); g.lineTo(x - f.vx * 18, y - vy * 18); g.stroke(); } g.restore(); }
      this.cloud(g, t);
      const ny = this.numY(), N = this.number;
      const ry = ny + N.h * u * .5;                                        // thrown out from under the block of ice, never over it
      ring(t - SLAM, 440, this.cx, ry, .7, 1.6, -1);
      this.figure(g, t, ny);
      ring(t - SLAM, 440, this.cx, ry, .7, 1.6, 1);
      if (this.drops) this.rain(g, t);
    }
    numY() { return this.lip + (this.neck + (this.yb - this.neck) * .52) * this.u; }
    // the number: small in the smoke at the water, up the tube with it, past its place, and slammed back onto it
    figure(g, t, ny) {
      const N = this.number, T0 = PULL + 240, from = this.lip + (this.belly.y - 30) * this.u, peak = ny - 46 * this.u;
      if (t < T0 || t >= this.out + 60) return;                            // (then it is the small ones: rain())
      let y, sx, sy, k = 1, v = 0;
      const top = this.lip + 70 * this.u + N.h * this.u * .4, TB = this.blow;
      const place = this.take === "B" ? t => t < TB - 170 ? from : t < TB ? lerp(from, top, inQuad(seg(t, TB - 170, TB)) * .55 + seg(t, TB - 170, TB) * .45) : t < SLAM ? lerp(top, ny, inQuad(seg(t, TB, SLAM))) : ny
        : this.take === "C" ? () => ny : t => { if (t < SLAM - 110) { const p = seg(t, T0, SLAM - 110); return lerp(from, peak, outCubic(p)); } if (t < SLAM) return lerp(peak, ny, inQuad(seg(t, SLAM - 110, SLAM))); return ny; };
      y = place(t); v = Math.abs(place(t) - place(t - 8)) / 8;
      if (this.take === "B" && t < TB - 170) return;
      if (this.take === "C") { if (t < SLAM - 190) return; k = t < SLAM ? lerp(3.1, 1, inQuad(seg(t, SLAM - 190, SLAM))) : 1; if (t < SLAM) g.globalAlpha = seg(t, SLAM - 190, SLAM - 120); }
      else if (this.take === "B" && t < SLAM) k = lerp(.62, 1, outCubic(seg(t, TB - 170, TB)));
      if (t < SLAM) { if (this.take === "A") k = t < SLAM - 110 ? lerp(.34, 1.12, outCubic(seg(t, T0, SLAM - 130))) : lerp(1.12, 1, seg(t, SLAM - 110, SLAM)); sx = 1 - .07 * clamp(v / 1.2); sy = 1 + .1 * clamp(v / 1.2); }
      else {
        const s = (t - SLAM) / 1000, q = .24 * Math.exp(-10 * s) * Math.cos(TAU * 4.3 * s); sy = 1 - q; sx = 1 + q * .75;
        const held = (t - SLAM - 420) / 1000; if (held > 0) k = 1 + .018 * Math.sin(held * TAU * .9) * clamp(held * 2);
        if (this.max) k *= 1 + .05 * Math.abs(damp(((t - SLAM) % 520) / 1000, 7, 2));
        if (t > this.out) { const p = (t - this.out) / 60; k *= 1 + .16 * p; }
      }
      const w = N.w * this.u, h = N.h * this.u, b = clamp((v - .12) / 1.1);
      g.save(); g.translate(this.cx, y + h * .5); g.scale(sx * k, sy * k);
      if (b < .95) { g.globalAlpha = 1 - b * .85; g.drawImage(N.c, -w / 2, -h, w, h); }
      if (b > .05) { const i = b > .5 ? 1 : 0, c = N.blur[i], hh = h * c.height / N.c.height; g.globalAlpha = Math.min(1, b * 1.5); g.drawImage(c, -w / 2, -h - (hh - h) / 2, w, hh); }
      g.globalAlpha = 1;
      if (t >= SLAM && t < SLAM + 70) { g.globalCompositeOperation = "lighter"; g.globalAlpha = .55 * (1 - (t - SLAM) / 70); g.drawImage(N.c, -w / 2, -h, w, h); }   // lit hard for a moment by every bulb at once
      g.restore();
      if (t >= SLAM - 60 && t < this.out) { const gh = 230 * this.u, tw = this.o.tube; g.save(); g.globalAlpha = .2; g.beginPath(); g.rect(this.cx - tw / 2, ny - h * .56, tw, h * 1.12); g.clip(); g.drawImage(this.gloss, this.cx - tw / 2, ny - gh / 2, tw, gh); g.restore(); }
    }
    // the cloud out of the lip: eight drawings, each growing and rising into the next; it comes from inside the mouth
    cloud(g, t) {
      const a = t - this.blow; if (a < 0 || a > 980) return;
      const at = [0, 55, 125, 235, 370, 520, 680, 840, 980]; let i = 0; while (i < 7 && a >= at[i + 1]) i++;
      const p = (a - at[i]) / (at[i + 1] - at[i]), k = [.62, .8, .92, 1, 1.04, 1.08, 1.12, 1.16][i] * (1 + [.35, .16, .08, .04, .04, .04, .04, .04][i] * outCubic(p)) * 1.02;
      const y = this.lip + 52 * this.u - (i > 4 ? (a - 520) * .07 : 0);
      g.save();
      if (i < 5) { g.beginPath(); g.moveTo(this.box.x, this.box.y); g.lineTo(this.box.x + this.box.w, this.box.y); g.lineTo(this.box.x + this.box.w, this.lip + 44 * this.u); g.lineTo(this.cx + 122 * this.u, this.lip + 44 * this.u); g.ellipse(this.cx, this.lip + 44 * this.u, 122 * this.u, 32 * this.u, 0, 0, Math.PI); g.lineTo(this.box.x, this.lip + 44 * this.u); g.closePath(); g.clip(); }
      FX.put(g, this.M, "puff" + i, this.cx, y, k * this.u * 1.12, .5, 1, .03 * this.o.dir * a / 400);
      g.restore();
    }
    /* it leaves at t; the number breaks into one small number for each target ({x, y}, board px), each thrown up a little and
       falling into its cell, the top one first. Returns when each lands (ms of the show). */
    leave(t, targets = []) {
      this.out = t; const ny = this.numY();
      this.drops = targets.map((q, i) => { const from = t + 55 + i * 12, land = t + 250 + i * 62, dur = land - from, dy = q.y - ny, h = Math.max(40, 95 - dy * .25), x0 = (this.o.seed + i * 3) % 5 * 9 - 18; return { ...q, from, land, dur, ny, dy, h, x0, up: Math.sqrt(h) / (Math.sqrt(h) + Math.sqrt(Math.max(1, h + dy))) }; });
      return this.drops.map(d => d.land);
    }
    rain(g, t) {
      const N = this.number, w = this.o.chip, h = w * N.h / N.w, M = this.M;
      for (const d of this.drops) {
        const at = t => { const u = clamp((t - d.from) / d.dur); return u < d.up ? d.ny - d.h * (1 - (1 - u / d.up) ** 2) : d.ny - d.h + (d.h + d.dy) * ((u - d.up) / (1 - d.up)) ** 2; };
        if (t >= d.land) { const a = t - d.land; if (a < 230) { const p = a / 230; FX.put(g, M, "ring" + Math.min(5, 2 + Math.floor(p * 4)), d.x, d.y, lerp(.22, .46, outCubic(p)) * w / 90); } continue; }
        if (t < d.from) continue;
        const u = (t - d.from) / d.dur, y = at(t), v = Math.abs(y - at(t - 8)) / 8, b = clamp((v - .3) / 1.4), k = lerp(1.7, 1, outCubic(clamp(u * 2.2)));
        g.save(); g.translate(lerp(this.cx + d.x0, d.x, u), y); g.scale(k * (1 - .1 * b), k * (1 + .14 * b)); g.rotate((1 - u) * .5 * (d.x0 < 0 ? -1 : 1));
        if (b < .95) { g.globalAlpha = 1 - b * .8; g.drawImage(N.c, -w / 2, -h / 2, w, h); }
        if (b > .05) { const c = N.blur[b > .5 ? 1 : 0], hh = h * c.height / N.c.height; g.globalAlpha = Math.min(1, b * 1.5); g.drawImage(c, -w / 2, -hh / 2, w, hh); }
        g.restore();
      }
    }
    remove() { this.back.remove(); this.front.remove(); for (const k of ["sIn", "sOut"]) this[k] = null; }
  }
  Object.assign(Bong, { LAND, CATCH, PULL, SLAM, BLOW });
  FX.Bong = Bong;
  // the pictures in, and once through the graphics card where nobody can see it (its first use costs a stall each)
  let warm = null;
  FX.bongReady = () => Promise.all([FX.atlas("bong"), FX.atlas("bongsmoke")]).then(() => { if (!warm) warm = FX.warm(["bong", "bongsmoke"]); });
  FX.warm = async names => {
    const c = FX.canvas(64, 64), g = c.getContext("2d"); c.className = "fxcv"; c.style.cssText = "left:0;top:0;width:8px;height:8px;opacity:.004";
    document.body.appendChild(c);
    for (const n of names) for (const op of ["source-over", "lighter"]) { const A = FX.sheets[n]; if (!A) continue; g.globalCompositeOperation = op; g.globalAlpha = .5; g.drawImage(A.img, 0, 0, 64, 64); await new Promise(r => setTimeout(r, 60)); }
    c.remove();
  };
})();

/* ---------- the CHRISTMAS BONG's show (the GP symbol; owner, 2026-12-22: "redo the bong multiplier, make it similar to the
   shape in this image and the size with the multiplier number but make it have christmas lights wrapped around it") ----------
   Played by featureFire (all the bongs of a step together) and by SANTA'S STASH's pumpBoost ({ stash: true }: quicker, and
   the numbers fall on the ornaments it multiplies). It never decides anything: the grade, the multiplier and the cells are
   the event's. land(ev, cell) is called as each small number falls into its cell. */
const BONG_LOOK = {                    // the event's grade -> its sound and its light
  regular: { c: "#58D44A", sfx: "pumpRegular" }, plus: { c: "#FFC93C", sfx: "pumpPlus" },
  premium: { c: "#FF6A3B", sfx: "pumpPremium" }, fulltank: { c: "#FFA640", sfx: "pumpFullTank" },
};
// a small number falls into its cell: the cell takes it (HOT BOX: it is a MAX cell from here, as the event after this one says)
function bongLand(ev, cell) {
  if (ev.grade !== "fulltank") return applyCells([cell], 0);
  const [r, y] = rc(cell); state.max.add(r + "," + y); paintCell(r, y); bumpBadge(r, y); sfxGap("multDouble", 60, 1, { pan: sndPan(r) });
}
async function bongShow(group, { stash = false, land = bongLand, targets = ev => ev.cells || [], pass = () => {} } = {}) {
  const { LAND, PULL, SLAM } = FX.Bong, layer = $("fxLayer"), reels = group.map(e => e.reel);
  await Promise.race([FX.bongReady().catch(() => {}), hold(2200)]);   // (normally long loaded: fetched 3 s after launch)
  const B = $("board"), pace = () => tempo() / (stash ? 1.55 : 1), ok = !!(FX.sheets.bong && FX.sheets.bongsmoke);
  if (window.SantaPlay && SantaPlay.bong) try { SantaPlay.bong(reels[0], { reels, pullMs: PULL * pace() }); } catch (e) { console.error(e); }   // Santa's lungs: his smoke gets there as the pull starts
  const top = group.reduce((a, b) => (b.grade === "fulltank" ? 1e9 : b.mult || 0) > (a.grade === "fulltank" ? 1e9 : a.mult || 0) ? b : a), full = top.grade === "fulltank";
  B.classList.add("spotlight");                                          // the other columns dim (the look of a win)
  for (const ev of group) rigPlay(at(ev), "hit");
  sfx("swishIn");
  const badge = cell => { const [r, y] = rc(cell), b = cellBox(r, y); return { x: b.x + b.w / 2, y: b.y + b.h * .56, cell }; };
  const pitch = cellBox(1, 0).x - cellBox(0, 0).x, beside = ev => reels.some(r => Math.abs(r - ev.reel) === 1);
  const bongs = !ok ? [] : group.map((ev, i) => {
    const tight = beside(ev), tube = pitch * (tight ? .9 : 1), label = ev.grade === "fulltank" ? "MAX" : "x" + ev.mult;
    return new FX.Bong(layer, cellsBox(Array.from({ length: ROWS }, (_, y) => [ev.reel, y])), {
      label, tube, numW: tight ? pitch * 1.06 : tube * (label.length > 4 ? 1.62 : 1.45), chip: Math.min(pitch * .74, 44 + 22 * label.length),
      seed: (state.evi || 0) * 31 + ev.reel * 7 + (ev.mult || 1), dir: (ev.reel + (state.evi || 0)) % 2 ? 1 : -1,
      k: FX.density(layer), z: tight ? ev.reel % 2 : 0, lift: tight && !(ev.reel % 2) ? 7 : 0 });    // two side by side: one a step behind the other
  });
  // what the glass falls through breaks as its belly passes: the burned symbols, and the bong's own symbol
  const breaks = stash ? [] : group.flatMap(ev => [...(ev.burned || []), ev]);
  let burnEnd = 0;
  const row = y => { if (stash) for (const ev of group) if (rc(ev)[1] === y) pass(ev); const mine = breaks.filter(p => rc(p)[1] === y); if (mine.length) burnEnd = Math.max(burnEnd, performance.now() + burnCells(mine)); };
  const slam = () => {
    sfx((BONG_LOOK[top.grade] || BONG_LOOK.regular).sfx);
    boardFlash(full ? "fs" : "multi", top.mult || 2);
    Cam.quake(full ? 1 : .4);
    if (full && window.SceneFX) SceneFX.surge();
    if (!stash) tick(full ? `<b>HOT BOX</b> — the whole column is MAX` : group.length > 1 ? `<b>${group.length} BONGS</b> x${top.mult}` : `<b>BONG x${top.mult}</b> on reel ${top.reel + 1}`);
  };
  const cells = group.map(ev => targets(ev).map(badge));
  if (REDUCED_MOTION || !bongs.length) {                                  // one still of it, faded in and out
    for (let y = 0; y < ROWS; y++) row(y);
    const els = bongs.flatMap(b => { b.draw(2100); return [b.back.c, b.front.c]; });
    els.forEach(e => e.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160 }));
    slam(); await hold(1150);
    for (let i = 0; i < group.length; i++) for (const q of cells[i]) land(group[i], q.cell);
    els.forEach(e => e.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200, fill: "forwards" }));
    setTimeout(() => bongs.forEach(b => b.remove()), 220);
    B.classList.remove("spotlight");
    return Math.max(0, burnEnd - performance.now());
  }
  const show = FX.show(t => bongs.forEach((b, i) => b.draw(Math.max(0, t - i * 38))), pace);   // (each a hair after the last: ba-dum)
  for (let y = 0; y < ROWS; y++) {
    await show.at(LAND * Math.sqrt((y + .55) / ROWS)); row(y);
    if (y === ROWS - 1) { sfx("pumpRoll", 1, { pan: sndPan(reels[0]) }); Cam.quake(.3); }
  }
  await show.at(PULL); sfx("bongRip", 1, { pan: sndPan(reels[0]) });
  await show.at(bongs[0].blow); sfx("bongOut", 1, { pan: sndPan(top.reel) });
  await show.at(SLAM); slam();
  const out = SLAM + (full ? 1450 : 1180), lands = bongs.map((b, i) => b.leave(out, cells[i]).map((ms, j) => [ms + i * 38, group[i], cells[i][j].cell])).flat().sort((a, b) => a[0] - b[0]);
  await show.at(out); sfx("swishIn", 1.2, { vol: .7 });
  B.classList.remove("spotlight");
  for (const [ms, ev, cell] of lands) { await show.at(ms); land(ev, cell); }
  const done = Math.max(out + 360, ...lands.map(l => l[0] + 250));
  show.at(done).then(() => { show.end(); bongs.forEach(b => b.remove()); });
  await show.at(Math.max(out + 345, ...lands.map(l => l[0] + 120)));
  return Math.max(0, burnEnd - performance.now());
}
