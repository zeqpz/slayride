/* Slay Ride: the board's effects, drawn (owner, 2026-12-22). Every effect here is a function of TIME ALONE - draw(t) paints
   the same picture for the same t, so a slow frame skips pictures and never slows the show, a replay looks the same twice,
   and the QA page can stop on any millisecond. Cosmetic dice come from FX.rng, seeded by the event being played.

   FX.atlas(name)            Promise<{img, f, ...}> of assets/fx/<name>.webp + .json (tools/slayride/fx/atlas.py), decoded once
   FX.show(draw, pace)       runs draw(t ms) on the one clock below until .end(); t runs at pace() (the game's tempo()), so
                             Rapid and Skip speed the show up the moment they are pressed; .at(ms) resolves when t gets there;
                             .gate = { at, back } holds it at a beat until it is cleared
   FX.layer(box, density)    a canvas over a box of board px, sized to the pixels it is really shown at
   Bong                      the Christmas Bong (bongShow in index.html stages it) */
(function () {
  const FX = window.FX = {};
  const MOB = !!window.MOBILE;
  const TAU = Math.PI * 2, clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v, lerp = (a, b, u) => a + (b - a) * u;
  const seg = (t, a, b) => clamp((t - a) / (b - a)), outCubic = u => 1 - (1 - u) ** 3, inQuad = u => u * u, smooth = u => u * u * (3 - 2 * u);
  const damp = (t, rate, hz) => t <= 0 ? 0 : Math.exp(-rate * t) * Math.sin(TAU * hz * t);       // t in s after the hit
  const outBack = (u, s = 1.7) => 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2;
  Object.assign(FX, { clamp, lerp, seg, outCubic, inQuad, smooth, damp, outBack });
  FX.rng = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };

  /* ---- pictures ---- */
  const atlases = {};
  const viaImg = blob => new Promise((res, rej) => { const im = new Image(), u = URL.createObjectURL(blob); im.onload = () => res(im); im.onerror = () => rej(new Error("picture")); im.src = u; });
  const bitmap = (blob, w) => window.createImageBitmap ? createImageBitmap(blob, w ? { resizeWidth: w, resizeQuality: "high" } : {}).catch(() => viaImg(blob)) : viaImg(blob);
  FX.atlas = name => atlases[name] || (atlases[name] = Promise.all([
    fetch(`assets/fx/${name}.json`).then(r => { if (!r.ok) throw new Error(name + ".json " + r.status); return r.json(); }),
    // (decoded once, off the page's thread, and kept decoded: an <img> can be thrown away and decoded again mid-show)
    fetch(`assets/fx/${name}.webp`).then(r => { if (!r.ok) throw new Error(name + ".webp " + r.status); return r.blob(); }).then(b => bitmap(b)),
  ]).then(([j, img]) => FX.sheets[name] = Object.assign(j, { img })).catch(e => { delete atlases[name]; throw e; }));
  FX.sheets = {};
  // one picture of an atlas, its own full box's (ax, ay) - a share of its size - at (x, y), drawn k times its atlas size
  FX.put = (g, A, name, x, y, k = 1, ax = .5, ay = .5, rot = 0, kx = 1, ky = 1) => {
    const f = A.f[name]; if (!f) return;
    if (!rot && kx === 1 && ky === 1) { g.drawImage(A.img, f[0], f[1], f[2], f[3], x + (f[4] - f[6] * ax) * k, y + (f[5] - f[7] * ay) * k, f[2] * k, f[3] * k); return; }
    g.save(); g.translate(x, y); if (rot) g.rotate(rot); g.scale(kx, ky);
    g.drawImage(A.img, f[0], f[1], f[2], f[3], (f[4] - f[6] * ax) * k, (f[5] - f[7] * ay) * k, f[2] * k, f[3] * k); g.restore();
  };

  /* ---- the clock: one requestAnimationFrame for every show (frameloop.js: about sixty a second on any screen) ---- */
  const shows = new Set(); let raf = 0;
  function frame(now) {
    raf = 0;
    for (const s of shows) s.step(now);
    if (shows.size && !raf) raf = requestAnimationFrame(frame);
  }
  FX.show = (draw, pace = () => 1) => {
    const s = { t: 0, was: performance.now(), waits: [], live: true,
      step(now) {
        s.t += Math.min(120, Math.max(0, now - s.was)) / Math.max(.05, pace()); s.was = now;
        if (s.gate) while (s.t > s.gate.at) s.t -= s.gate.back;            // held at a beat (someone else's hand is on it): it keeps going round the last moments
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
    shows.add(s); try { draw(0); } catch (e) { console.error("effect", e); s.end(); }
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
     THE CHRISTMAS BONG (the owner's simplified drawing: docs/rework/concepts/bong_simple.webp). Flat colours, one darker
     tone down the shadow side, two white highlights, one even ink line. Everything that moves or changes length is drawn
     here - clear glass as tall as the reel window, two-tone water, the wire, the bulbs; the snow cap, the bowl and the
     numbers are cut from the drawing (tools/slayride/fx/bong_parts.py); the smoke is a simulation run inside this very
     glass (tools/slayride/blender/bong_sim.py), several takes, played between the back of the glass and its front.
     Its beats (ms at pace 1): it falls and LANDS at 322 (each row breaks as the belly passes: bongShow's own times), the
     bowl catches at 560, the pull from 640 - the water boils, smoke fills the belly and climbs, the lights run up with it -
     it shoots the number into the lip at 1130 (snow and smoke blown off) and the number is hammered back into place at
     SLAM; it is held; at OUT the glass dips and lifts away, and the number breaks into a small one for each cell.
     It stands inside its own column of the grid, foot to lip and bulb to bulb (owner, 2026-12-22: "the bongs should fit inside
     the grid row"): the whole drawing is WIDE units across and is scaled to the column's width; TR is the tube's radius (a
     wider tube than the drawing's 120, so a glass this tall does not turn into a stick), TX what was drawn for 120 is widened by.
     Measures: x 0 on the axis, y 0 at the lip's top. */
  const LAND = 322, CATCH = 560, PULL = 640, BLOW = 1130, SLAM = 1300;
  const INK = "#07080f", INKW = 7, TR = 150, BR = 213, WALL = 13, WIDE = 452, TX = TR / 120, COL = ["r", "g", "y", "b", "w"];
  const BULB = { r: ["#FF2F36", "#FF8A7E", "#C81722", "#6A1420"], g: ["#2FE83A", "#A6FF9C", "#17A92A", "#14501F"], y: ["#FFC21A", "#FFF0A0", "#E08F00", "#6B4C0C"], b: ["#1E93FF", "#A8DCFF", "#0F62C8", "#12325F"], w: ["#FFFFFF", "#FFFFFF", "#C9CCDC", "#5E6377"] };
  const GLOW = { r: "255,52,44", g: "70,255,86", y: "255,186,46", b: "64,150,255", w: "255,240,214" };
  const paper = (w, h, k, paint) => { const c = FX.canvas(w * k, h * k), g = c.getContext("2d"); g.setTransform(k, 0, 0, k, 0, 0); g.lineJoin = g.lineCap = "round"; paint(g); return c; };

  /* one bulb, hanging from (0, 0) - the loop on the wire - lit and dark, and the light it throws; drawn once a size */
  const bulbArt = {};
  function bulbs(k) {
    const key = k.toFixed(3); if (bulbArt[key]) return bulbArt[key];
    const out = {}, W = 84, H = 128;
    for (const c of COL) for (const on of [true, false]) {
      const [body, hot, side, dark] = BULB[c];
      out[(on ? "on_" : "off_") + c] = paper(W, H, k, g => {
        g.translate(W / 2, 8);
        const glass = new Path2D("M -17 34 C -34 44 -34 72 -20 90 C -12 101 -5 109 0 109 C 5 109 12 101 20 90 C 34 72 34 44 17 34 Z");
        g.fillStyle = on ? body : dark; g.fill(glass);
        g.save(); g.clip(glass); g.fillStyle = on ? side : "rgba(0,0,0,.28)"; g.beginPath(); g.ellipse(26, 78, 20, 48, .16, 0, TAU); g.fill();
        if (on) { g.fillStyle = hot; g.beginPath(); g.ellipse(-3, 74, 13, 19, 0, 0, TAU); g.fill(); }
        g.restore();
        g.fillStyle = on ? "#fff" : "rgba(255,255,255,.34)"; g.beginPath(); g.ellipse(-12, 54, 6.4, 11, .5, 0, TAU); g.fill();
        g.strokeStyle = INK; g.lineWidth = 6; g.stroke(glass);
        for (const [y, w, h] of [[0, 25, 16], [14, 34, 21]]) { const p = new Path2D(); p.roundRect(-w / 2, y, w, h, 5); g.fillStyle = on ? "#FFC91F" : "#B98A1C"; g.fill(p); g.fillStyle = on ? "#E07B12" : "#7E5310"; g.fillRect(-w / 2 + 2, y + h - 6, w - 4, 3.4); g.stroke(p); }
      });
    }
    for (const c of COL) out["halo_" + c] = paper(160, 160, k * .6, g => { const q = g.createRadialGradient(80, 80, 6, 80, 80, 80); for (const [p, a] of [[0, .72], [.25, .46], [.5, .2], [.75, .06], [1, 0]]) q.addColorStop(p, `rgba(${GLOW[c]},${a})`); g.fillStyle = q; g.fillRect(0, 0, 160, 160); });
    return bulbArt[key] = out;
  }

  function frames(g, A, clip, name, s, x, y, k, flip, al) {
    const at = clip.at; if (s < at[0] || al <= 0) return; let i = 0; while (i < clip.n - 1 && at[i + 1] <= s) i++;
    const f = i < clip.n - 1 ? (s - at[i]) / (at[i + 1] - at[i]) : 0, a0 = g.globalAlpha;
    g.save(); g.translate(x, y); g.scale(flip * k, k);
    for (const [n, a] of [[i, 1 - f * f * f * .85], [i + 1, f]]) { if (n >= clip.n || a <= .01) continue; const q = A.f[name + n]; g.globalAlpha = a0 * al * a; g.drawImage(A.img, q[0], q[1], q[2], q[3], q[4] + clip.lo[0] * clip.pxu, q[5] - q[7] - clip.lo[2] * clip.pxu, q[2], q[3]); }
    g.restore();
  }
  class Bong {
    // col: the column's box; o: { label ("x16" | "MAX"), numW, chip, seed, dir (-1 | 1), k (px a board px) }
    constructor(host, col, o) {
      this.A = FX.sheets.bong; this.P = FX.sheets.bongpuffs; const all = Object.keys(FX.sheets).filter(n => /^bongsmoke_/.test(n)).sort();
      const u = this.u = col.w / WIDE; o.tube = u * 240;                // board px a unit (tube: the size its smoke, snow and flakes go by)
      this.o = o; this.foot = col.y + col.h; this.lip = col.y + 10 * u;
      this.cx = col.x + col.w / 2; const H = this.H = (this.foot - this.lip) / u; this.max = o.label === "MAX"; this.host = host; this.k = o.k; this.out = 1e9;
      const hw = o.tube * 1.42, head = o.tube * 2.1;
      this.box = { x: this.cx - hw, y: this.lip - head, w: hw * 2, h: this.foot - this.lip + head + 26 };
      this.back = FX.layer(host, this.box, o.k, 7, "bong"); this.front = FX.layer(host, this.box, o.k, 11, "bongnum");
      const R = FX.rng(o.seed), r = (a, b) => a + (b - a) * R();
      const by = this.by = H - 306; this.neck = 150; this.shoulder = by - 222; this.cup = { x: 6, y: by - 172 };
      // the smoke: a take of its own, maybe mirrored; when it reaches this glass's lip is read off the take
      this.S = FX.sheets[all[Math.floor(R() * all.length)]]; this.mirror = R() < .5 ? -1 : 1; this.puff = R() < .5 ? "out_a" : "out_b";
      if (this.S) { const q = this.S.clip, far = Math.max(...q.front.map(z => z || 0)), top = Math.min((by - 60) / 396, far * .93); this.tall = Math.max(1, (by - 60) / 396 / top);   // (a take shorter than this glass is drawn out to its lip)
        let i = q.front.findIndex(z => z != null && z >= top); if (i < 0) i = q.n - 1; this.tLip = q.at[i]; this.tEnd = q.at[q.n - 1]; }
      // the lights: a helix round the tube and once round the belly; a bulb each side of every turn
      const run = this.shoulder + 40 - this.neck, n = Math.max(2, Math.round(run / 196)); this.pitch = run / n;
      this.turns = Array.from({ length: n }, (_, i) => ({ y: this.neck + this.pitch * (i + .5), ph: r(0, TAU), hz: r(2.1, 2.7) }));
      this.bulbs = [];
      this.turns.forEach((w, i) => { for (const s of [-1, 1]) this.bulbs.push({ w, th: s * 80 * Math.PI / 180, s, k: r(1.02, 1.12) }); });
      this.belt = { y: by + 26, ph: r(0, TAU), hz: 2.3, belt: true };
      for (const a of [-58, 3, 57]) this.bulbs.push({ w: this.belt, th: a * Math.PI / 180, s: Math.sign(a) || 1, k: r(.98, 1.08) });
      for (const b of this.bulbs) { const p = this.wire(b.w, b.th, 1e9); b.y0 = p[1]; }
      this.bulbs.sort((a, b) => b.y0 - a.y0); const c0 = Math.floor(R() * 5);
      this.bulbs.forEach((b, i) => Object.assign(b, { c: COL[(c0 + i) % 5], hz: r(2.1, 2.9), ph: r(0, TAU), tw: r(.3, .95), seed: r(0, 100), on: r(0, 190) }));
      this.bub = Array.from({ length: 18 }, (_, i) => ({ x: r(-.78, .78), p: r(480, 980), o: r(0, 1), s: r(5, 14), w: r(3, 10), f: i / 18 }));
      this.sparks = Array.from({ length: 14 }, (_, i) => ({ t: i < 6 ? PULL + 20 + r(0, 80) : PULL + 60 + r(0, 520), vx: r(-.16, .16), vy: r(-.62, -.3), life: r(260, 460), s: r(.7, 1.2) }));
      this.flakes = Array.from({ length: 14 }, () => ({ x: r(-1, 1), vx: r(-.09, .09), vy: r(-.16, .02), s: r(3, 7), d: r(0, 90) }));
      this.lumps = [[0, .3, -430, -640, -7], [.3, .44, -150, -1010, 9], [.44, .74, 190, -820, -5], [.74, .86, 420, -930, 12], [.86, 1, 610, -480, 6]].map(q => q.map((v, i) => i < 2 ? v : v * r(.85, 1.15) * (i === 4 ? o.dir : 1)));
      this.art = bulbs(this.k * u); this.glass = this.pane(); this.number = this.numeral();
    }
    /* ---- the glass, put together once at the size it is shown ---- */
    outline(d = 0) {                                                   // the glass's own edge, d in from it
      const p = new Path2D(), by = this.by, t = TR - d, b = BR - d, a = 52 * Math.PI / 180, x = b * Math.sin(a), y = by - b * Math.cos(a);
      p.moveTo(-t, 70); p.lineTo(-t, by - 222); p.quadraticCurveTo(-t, by - 176, -x, y); p.arc(0, by, b, -Math.PI / 2 - a, -Math.PI / 2 + a, true); p.quadraticCurveTo(t, by - 176, t, by - 222); p.lineTo(t, 70); p.closePath(); return p;
    }
    pane() {
      const by = this.by, H = this.H, W = 470, k = this.k * this.u, body = this.outline(), bot = by + 176;
      return paper(W, H + 8, k, g => {
        g.translate(W / 2, 0);
        g.save(); g.clip(body);
        g.fillStyle = "rgba(186, 220, 212, .15)"; g.fillRect(-W / 2, 0, W, H);
        g.save(); const dark = new Path2D(); dark.rect(70 * TX, 0, 70 * TX, by - 176); g.fillStyle = "rgba(52, 92, 98, .40)"; g.fill(dark);     // the one darker tone, down the shadow side
        const c = new Path2D(); c.rect(-W / 2, by - 176, W, 420); c.arc(-46, by - 22, 206, 0, TAU); g.fill(c, "evenodd"); g.restore();
        g.strokeStyle = "rgba(190, 220, 212, .62)"; g.lineWidth = 2 * WALL; g.stroke(body);                                          // the glass's own thickness
        g.restore();
        // two highlights
        g.strokeStyle = "#fff"; g.lineWidth = 21; let y = 168; const end = by - 236; const gaps = [.36, .78]; let a = y;
        for (const q of [...gaps, 1]) { const b = y + (end - y) * q; if (b - a > 30) { g.beginPath(); g.moveTo(-66 * TX, a); g.lineTo(-66 * TX, b - (q < 1 ? 34 : 0)); g.stroke(); } a = b + 4; }
        g.lineWidth = 8; g.beginPath(); g.moveTo(92 * TX, 176); g.lineTo(92 * TX, y + (end - y) * .55); g.stroke();
        g.lineWidth = 20; g.beginPath(); g.arc(0, by, 170, Math.PI * 1.09, Math.PI * 1.27); g.stroke();
        g.lineWidth = 8; g.beginPath(); g.arc(0, by, 184, -.12, .34); g.stroke();
        g.strokeStyle = INK; g.lineWidth = INKW; g.stroke(body);
        // the foot: a collar and a round base, nearly solid
        const part = (path, line) => { g.fillStyle = "#AFCDC5"; g.fill(path); g.save(); g.clip(path); g.fillStyle = "#86A9A5"; g.fillRect(line, by, 300, H); g.restore(); g.stroke(path); };
        const base = new Path2D(`M -186 ${bot + 38} Q -208 ${bot + 48} -208 ${bot + 66} L -208 ${H - 24} Q -208 ${H - 10} -150 ${H - 6} Q 0 ${H + 1} 150 ${H - 6} Q 208 ${H - 10} 208 ${H - 24} L 208 ${bot + 66} Q 208 ${bot + 48} 186 ${bot + 38} Z`); part(base, 116);
        g.beginPath(); g.moveTo(-208, bot + 66); g.bezierCurveTo(-150, bot + 92, 150, bot + 92, 208, bot + 66); g.stroke();
        g.fillStyle = "#fff"; g.beginPath(); g.moveTo(-150, bot + 48); g.lineTo(-122, bot + 48); g.lineTo(-138, bot + 74); g.lineTo(-168, bot + 70); g.fill();
        const col = new Path2D(); col.moveTo(-153, bot - 2); col.lineTo(-153, bot + 34); col.bezierCurveTo(-100, bot + 52, 100, bot + 52, 153, bot + 34); col.lineTo(153, bot - 2); col.bezierCurveTo(100, bot + 14, -100, bot + 14, -153, bot - 2); part(col, 84);
        g.save(); g.scale(TX, 1); this.rim(g); g.restore();
      });
    }
    rim(g) {                                                           // the flared lip: a band, its top a ring we look a little down into
      const b = new Path2D("M -146 34 L -146 76 Q -146 92 -118 97 Q 0 112 118 97 Q 146 92 146 76 L 146 34 A 146 26 0 0 1 -146 34 Z");
      g.strokeStyle = INK; g.lineWidth = INKW; g.fillStyle = "rgba(182, 212, 204, .86)"; g.fill(b); g.save(); g.clip(b); g.fillStyle = "rgba(120, 156, 154, .9)"; g.fillRect(78, 20, 90, 100); g.fillStyle = "#fff"; g.fillRect(-112, 62, 20, 26); g.restore(); g.stroke(b);
      const ring = new Path2D(); ring.ellipse(0, 34, 146, 26, 0, 0, TAU); ring.ellipse(0, 35, 114, 16, 0, 0, TAU); g.fillStyle = "rgba(206, 230, 223, .92)"; g.fill(ring, "evenodd");
      g.beginPath(); g.ellipse(0, 34, 146, 26, 0, 0, TAU); g.stroke(); g.beginPath(); g.ellipse(0, 35, 114, 16, 0, 0, TAU); g.lineWidth = 5; g.stroke();
    }
    numeral() {
      const A = this.A, lab = this.o.label, names = lab === "MAX" ? ["nmax"] : ["nx", ...lab.slice(1)].map((c, i) => i ? "n" + c : c);
      const tight = -13, ws = names.map(n => A.f[n][6]), w = ws.reduce((a, b) => a + b, 0) + tight * (names.length - 1), h = Math.max(...names.map(n => A.f[n][7]));
      const k = Math.min(this.o.numW / this.u / w, 1.35 * 240 / h);
      const c = paper(w * k + 8, h * k + 8, this.k * this.u, g => { g.translate(4, 4); g.scale(k, k); let x = 0; names.forEach((n, i) => { const f = A.f[n]; g.drawImage(A.img, f[0], f[1], f[2], f[3], x + f[4], h - f[7] + f[5], f[2], f[3]); x += ws[i] + tight; }); });
      return { c, w: w * k + 8, h: h * k + 8, blur: [FX.smear(c, c.height * .3, 9), FX.smear(c, c.height * .75, 14)] };
    }
    /* ---- time ---- */
    // how lit a bulb is: dark while it falls; each sputters on by itself from the landing; dark again as the bowl draws, then up
    // with the smoke in a running chase; all of them on the slam; then every one twinkles to its own clock
    lit(b, i, t) {
      const u = i / this.bulbs.length;
      if (t < LAND) return 0;
      if (t < PULL) { const a = t - LAND - b.on; if (a < 0) return 0; if (a < 130) return Math.sin(a / 9 + b.seed) > -.1 ? 1.1 : .1; return t > PULL - 70 ? .25 : .8; }
      if (t < SLAM) { const p = t - PULL, run = ((i - p / (this.max ? 30 : 42)) % 4 + 4) % 4, lit = run < 1 ? 1.2 : run < 2 ? .75 : .06; return u < p / 440 ? lit : .08; }
      const a = t - SLAM; if (a < 300) return Math.floor(a / 60) % 2 ? .12 : 1.6;
      if (this.max) { const run = ((i - a / 52) % 3 + 3) % 3; return run < 1 ? 1.4 : .12; }
      const s = t / 1000, x = Math.sin(TAU * b.tw * s + b.ph) + .55 * Math.sin(TAU * b.tw * 2.63 * s + b.seed); return x > .95 ? 1.25 : x < -.72 ? .06 : .72 + .18 * x;
    }
    // the glass's own move: [y (board px, up is negative), squash of its height, tilt (rad)]
    body(t) {
      const D = this.foot + 60;                                           // it comes from over the top of the board
      if (t < LAND) { const u = t / LAND; return [-(1 - u * u) * D, 1 + .05 * u, 0]; }
      const a = (t - LAND) / 1000; let y = 0, sq = 1 - .115 * Math.exp(-11 * a) * Math.cos(TAU * 4.6 * a), r = .012 * this.o.dir * damp(a, 6, 4.4);
      if (t > PULL && t < SLAM) { const p = seg(t, PULL, SLAM); sq += .006 * Math.sin(t / 17) * p; r += .0045 * Math.sin(t / 13) * p; }
      if (t >= SLAM) { const s = (t - SLAM) / 1000; sq += .035 * damp(s, 8, 5.2); r += .016 * this.o.dir * damp(s, 6.5, 5.6); }
      if (t >= this.out) { const s = t - this.out; if (s < 105) sq -= .055 * Math.sin(s / 105 * Math.PI * .62); else { const u = (s - 105) / 235; sq = 1 + .05 * Math.min(1, u * 3); y = -D * 1.12 * u * u; } }
      return [y, sq, r];
    }
    // the wire: a point of turn w at angle th round the glass (0 is the front). It is slack: it is thrown up by the fall, whips
    // down through its place on the landing and shivers with the slam, each turn to its own beat
    wire(w, th, t) {
      const v = t < LAND ? t / LAND : 0, a = (t - LAND) / 1000, s = (t - SLAM) / 1000;
      const slack = t > 1e8 ? 0 : -26 * v * v + (a > 0 ? -26 * Math.exp(-3.6 * a) * Math.cos(TAU * w.hz * a) : 0) + 9 * damp(s, 4, w.hz * 1.3) + (t > this.out + 105 ? 20 * clamp((t - this.out - 105) / 110) : 0);
      const c = Math.cos(th);
      if (w.belt) return [(BR + 9) * Math.sin(th), w.y + (62 + slack * .7) * c];
      return [(TR + 10) * Math.sin(th), w.y - this.pitch * th / TAU + (15 + slack * .5) * c + slack * .35];
    }
    cord(g, t, back) {                                                  // the half of every turn behind the glass, or the half in front of it
      for (const w of [...this.turns, this.belt]) {
        const p = new Path2D(), a0 = back ? 84 : -98, a1 = back ? 276 : 98;
        for (let i = 0; i <= 14; i++) { const q = this.wire(w, (a0 + (a1 - a0) * i / 14) * Math.PI / 180, t); i ? p.lineTo(q[0], q[1]) : p.moveTo(q[0], q[1]); }
        for (const [lw, c, dy] of back ? [[19, INK, 0], [9, "#1F5A22", 0]] : [[21, INK, 0], [11.5, "#2C6F22", 0], [6, "#4C9A33", -1.6]]) { g.strokeStyle = c; g.lineWidth = lw; if (dy) { g.save(); g.translate(0, dy); g.stroke(p); g.restore(); } else g.stroke(p); }
      }
    }
    lights(g, t, a0) {
      const v = t < LAND ? t / LAND : 0, lift = t > this.out + 105 ? clamp((t - this.out - 105) / 120) : 0, art = this.art, W = 84, H = 128;
      this.bulbs.forEach((b, i) => {
        const [x, y] = this.wire(b.w, b.th, t), L = this.lit(b, i, t), a = (t - LAND - i * 7) / 1000, h = (t - SLAM - 25 - i * 4) / 1000;
        const w = -(b.s * (-1.0 * v * v + (a > 0 ? -1.0 * Math.exp(-3 * a) * Math.cos(TAU * b.hz * a) : 0) + .36 * damp(h, 3.4, b.hz) + .5 * lift) + .035 * Math.sin(t / 420 + b.ph)) + (b.w.belt ? -b.th * .16 : 0), k = b.k * .92;
        g.save(); g.translate(x, y); g.rotate(w); g.scale(k, k);
        g.drawImage(art["off_" + b.c], -W / 2, -8, W, H);
        if (L > .02) { g.globalAlpha = a0 * clamp(L); g.drawImage(art["on_" + b.c], -W / 2, -8, W, H); }
        if (L > .25) { const q = 200 + 150 * clamp(L - .7, 0, 1); g.globalCompositeOperation = "lighter"; g.globalAlpha = a0 * clamp((L - .2) * .9); g.drawImage(art["halo_" + b.c], -q / 2, 70 - q / 2, q, q); }
        g.restore();
      });
    }
    /* ---- the simulated smoke: the take's frame at clip time s, blended with its next so it never steps (frames(), above) ---- */
    puffs(...a) { frames(...a); }
    // how far into its take the smoke is: it follows the act - a slow boil, a rush up to the lip with the pull, then a lazy roll that thins
    clipAt(t) { const p = t - PULL; return p <= 0 ? 0 : t < BLOW ? this.tLip * (.55 * seg(t, PULL, BLOW) + .45 * inQuad(seg(t, PULL, BLOW))) : this.tLip + (this.tEnd - this.tLip) * (1 - Math.exp(-(t - BLOW) / 2100)); }
    draw(t) {
      const [y, sq, rot] = this.body(t), B = this.back;
      const v = Math.abs(this.body(t + 4)[0] - this.body(t - 4)[0]) / 8;   // board px a ms
      B.c.style.transform = y ? `translate3d(0,${y.toFixed(1)}px,0)` : "";
      B.clear(); const g = B.g; g.lineCap = g.lineJoin = "round";
      // its shadow on the reel window's floor, gathering as it comes down (drawn where the floor is, not where the glass is)
      const near = y < 0 ? clamp(1 + y / 520) : 1;
      if (near > 0) { g.save(); g.translate(this.cx, this.foot - 6 - y); g.globalAlpha = .5 * near * near; g.fillStyle = "#05040c"; g.beginPath(); g.ellipse(0, 0, this.o.tube * (1.12 - .28 * near), 9, 0, 0, TAU); g.fill(); g.restore(); }
      const fast = clamp((v - .5) / 2.2);
      if (fast > .02) this.smears(g, t, fast, y < 0 && t > LAND);
      if (fast < .98) { g.save(); g.globalAlpha = 1 - fast; this.pose(g, sq, rot); this.paint(g, t); g.restore(); }
      this.over(t);
    }
    pose(g, sq, rot) { g.translate(this.cx, this.foot); g.rotate(rot); g.scale(this.u / Math.sqrt(sq), this.u * sq); g.translate(0, -this.H); }
    // the whole glass smeared along its fall: a still of it drawn over the shutter's length
    smears(g, t, a, leaving) {
      const key = leaving ? "sOut" : "sIn";
      if (!this[key]) {
        const c = FX.canvas(this.box.w * this.k, (this.H * this.u + 40) * this.k), q = c.getContext("2d"); q.lineCap = q.lineJoin = "round";
        q.setTransform(this.k, 0, 0, this.k, -this.box.x * this.k, -(this.lip - 40) * this.k);
        this.pose(q, 1, 0); this.paint(q, leaving ? t : 200); this[key] = [FX.smear(c, 34 * this.k, 9), FX.smear(c, 92 * this.k, 16)];
      }
      const [s1, s2] = this[key], y0 = this.lip - 40, w = this.box.w, k = this.k;
      g.globalAlpha = Math.min(1, a * 1.25) * (1 - clamp((a - .45) / .4)); if (g.globalAlpha > 0) g.drawImage(s1, this.box.x, y0 - 17, w, s1.height / k);
      g.globalAlpha = clamp((a - .4) / .4); if (g.globalAlpha > 0) g.drawImage(s2, this.box.x, y0 - 46, w, s2.height / k);
      g.globalAlpha = 1;
    }
    /* ---- everything that is part of the glass ---- */
    paint(g, t) {
      const A = this.A, by = this.by, a0 = g.globalAlpha, inside = this.outline(5);
      // the far side: the mouth's back wall, the shade of the glass behind what is in it, the wire going round the back
      g.fillStyle = "rgba(30, 44, 74, .62)"; g.fill(inside); g.beginPath(); g.ellipse(0, 35, 114 * TX, 16, 0, 0, TAU); g.fill();
      this.cord(g, t, true);
      // two-tone water: it tips and settles after the landing, heaves while it boils
      const s = (t - LAND) / 1000, boil = seg(t, PULL, PULL + 90) * (1 - .8 * seg(t, SLAM, SLAM + 420)), R = BR - WALL;
      const tip = this.o.dir * .25 * damp(s, 2.6, 1.9) + boil * .02 * Math.sin(t / 43), wy = by - 14 + 12 * damp(s, 3.2, 3.1) - boil * 8, half = Math.sqrt(R * R - (wy - by) ** 2);
      const smoke = this.S && t > PULL ? this.clipAt(t) : -1, thin = 1 - .18 * seg(t, SLAM + 250, SLAM + 1200);
      g.save(); g.beginPath(); g.arc(0, by, R, 0, TAU); g.clip(); g.translate(0, wy); g.rotate(tip);
      const wave = x => boil * 5 * Math.sin(x / 31 + t / 52) + boil * 3 * Math.sin(x / 17 - t / 37);
      g.fillStyle = "#1F6DB8"; g.beginPath(); g.moveTo(-R * 1.4, 0); for (let x = -R * 1.4; x <= R * 1.4; x += 14) g.lineTo(x, wave(x)); g.lineTo(R * 1.4, R * 2); g.lineTo(-R * 1.4, R * 2); g.fill();
      for (const q of this.bub) {                                         // a few round bubbles always, all of them on the pull
        if (q.f > .3 + .7 * boil) continue; const p = (t / (q.p * lerp(2.4, .7, boil)) + q.o) % 1;
        g.globalAlpha = a0 * Math.min(1, (1 - p) * 6); g.fillStyle = "#8FD8FF"; g.beginPath(); g.arc(q.x * R * (.4 + .5 * p) + Math.sin(p * 9 + q.o * 9) * q.w, R * .98 * (1 - p) + 12, q.s * (.55 + .5 * p), 0, TAU); g.fill();
      }
      g.globalAlpha = a0; g.fillStyle = "#97DBFF"; g.beginPath(); g.ellipse(0, 0, half * .985, 21 + 3 * boil * Math.sin(t / 40), 0, 0, TAU); g.fill(); g.strokeStyle = "#1C5E9E"; g.lineWidth = 5; g.beginPath(); g.ellipse(0, 0, half * .985, 21, 0, Math.PI * 1.02, Math.PI * 1.98); g.stroke();
      g.restore();
      // the smoke, inside the glass
      if (smoke > 0) { g.save(); g.clip(inside); g.translate(0, by); g.scale(TX, this.tall); this.puffs(g, this.S, this.S.clip, this.S.clip.name, smoke, 0, 0, 396 / this.S.clip.pxu, this.mirror, thin); g.restore(); }
      // the bowl: its stem is in the belly, under the front of the glass; its cup is outside
      const c = this.cup, ring = c.y + 118, pull = seg(t, PULL, PULL + 60) * (1 - seg(t, SLAM + 60, SLAM + 420)), puls = .8 + .2 * Math.sin(t / 26) * Math.sin(t / 61), lit = seg(t, CATCH, CATCH + 70) * (t > SLAM + 420 ? .8 + .2 * Math.sin(t / 190) : 1);
      const bowl = () => { FX.put(g, A, "bowl_cold", c.x, c.y, 1, .53, .27); if (lit > 0) { g.globalAlpha = a0 * lit; FX.put(g, A, "bowl_lit", c.x, c.y, 1, .53, .27); g.globalAlpha = a0; } };
      g.save(); g.beginPath(); g.rect(-200, ring, 400, 400); g.clip(); bowl(); g.restore();
      g.drawImage(this.glass, -235, 0, 470, this.H + 8);
      g.save(); g.beginPath(); g.rect(-200, ring - 400, 400, 400); g.clip(); bowl(); g.restore();
      if (pull > .02) this.flames(g, t, c.x - 8, c.y - 24, pull);
      this.embers(g, t, c.x, c.y - 24);
      this.cord(g, t, false); this.lights(g, t, a0);
      if (pull > .02) { g.save(); g.globalCompositeOperation = "lighter"; g.globalAlpha = a0 * pull * (.5 + .3 * puls); g.drawImage(this.art.halo_y, c.x - 150, c.y - 170, 300, 300); g.restore(); }
      // the snow on the lip: it jumps with the landing, and is blown off in lumps
      if (t < BLOW) FX.put(g, A, "snow", 0, 26 - 26 * Math.max(0, damp((t - LAND - 15) / 1000, 9, 2.8)), 1, .5, .42, 0, TX, 1 + .1 * damp((t - LAND) / 1000, 7, 4));
      else {
        const s = (t - BLOW) / 1000, f = A.f.snow;
        if (s < .6) for (const [a, b, vx, vy, w] of this.lumps) { const x = f[2] * a, lw = f[2] * (b - a), kk = 1 - .75 * s; g.save(); g.translate((x + lw / 2 - f[2] / 2) * TX + vx * s, 14 + vy * s + 2300 * s * s); g.rotate(w * s); g.scale(kk, kk); g.drawImage(A.img, f[0] + x, f[1], lw, f[3], -lw / 2, -f[3] * .4, lw, f[3]); g.restore(); }
      }
    }
    // the bowl at full draw: three flat tongues licking up to their own beat
    flames(g, t, x, y, pull) {
      for (const [dx, h, w, ph, hz] of [[-34, 74, 19, 0, 1], [33, 84, 19, 2.1, 1.25], [0, 124, 27, 4.2, .9]]) {
        const s = Math.sin(t / 55 * hz + ph), H = h * pull * (.86 + .2 * s), lean = 11 * Math.sin(t / 74 * hz + ph * 2);
        const p = (k, b) => { g.beginPath(); g.moveTo(x + dx - w * k * .7, b); g.bezierCurveTo(x + dx - w * 1.7 * k, b - H * .34 * k, x + dx + lean - w * .1, b - H * .52 * k, x + dx + lean, b - H * k); g.bezierCurveTo(x + dx + lean + w * .25, b - H * .62 * k, x + dx + w * 1.8 * k, b - H * .36 * k, x + dx + w * k * .7, b); g.closePath(); };
        p(1, y + 6); g.strokeStyle = INK; g.lineWidth = 9; g.stroke(); g.fillStyle = "#FF5A14"; g.fill(); p(.56, y + 4); g.fillStyle = "#FFCB24"; g.fill();
      }
    }
    // coals thrown off the bowl: short strokes along their own arcs, yellow to red to gone
    embers(g, t, x0, y0) {
      for (const e of this.sparks) {
        const a = t - e.t; if (a < 0 || a > e.life) continue;
        const p = a / e.life, X = a => [x0 + e.vx * a + 9 * Math.sin(a / 60 + e.s * 9), y0 + e.vy * a + .00062 * a * a], [x, y] = X(a), [x1, y1] = X(Math.max(0, a - 26));
        for (const [w, c] of [[8, INK], [4.6, p < .4 ? "#FFE27A" : p < .7 ? "#FF9A2E" : "#E4401C"]]) { g.strokeStyle = c; g.lineWidth = w * e.s * (1 - p * .7); g.beginPath(); g.moveTo(x1, y1); g.lineTo(x, y); g.stroke(); }
      }
    }
    /* ---- what does not leave with the glass: the snow thrown up at the foot, the ring, the number, the breath out of the lip ---- */
    // powder and smoke kicked out both ways from under something heavy: the simulated puff, once to each side, its own size and lean
    ring(g, a, dur, x, y, k0, k1) {
      const c = this.P && this.P.clips.ring; if (!c || a < 0 || a >= dur) return; const p = a / dur, k = this.o.tube / 105;
      for (const d of [-1, 1]) frames(g, this.P, c, "ring", c.at[0] + (c.at[c.n - 1] - c.at[0]) * Math.min(.999, p * (d > 0 ? 1 : .9)), x + d * this.o.tube * lerp(.12, .62, outCubic(p)) * k1, y, lerp(k0, k1, outCubic(p)) * k * (d === this.o.dir ? 1 : .8), d * this.mirror, 1);
    }
    over(t) {
      const F = this.front, g = F.g, u = this.u; F.clear(); g.lineCap = "round";
      this.ring(g, t - LAND, 520, this.cx, this.foot - 16, .75, 1.35);
      const a = t - LAND;
      if (a > 0 && a < 620) { g.save(); for (const f of this.flakes) { const s = a - f.d; if (s < 0 || s > 520) continue; const x = this.cx + f.x * this.o.tube * .9 + f.vx * s * 1.6, y = this.foot - 14 + f.vy * 1.9 * s + .0011 * s * s, vy = f.vy * 1.9 + .0022 * s; g.globalAlpha = 1 - (s / 520) ** 3; g.strokeStyle = "#F4F1FF"; g.lineWidth = f.s; g.beginPath(); g.moveTo(x, y); g.lineTo(x - f.vx * 18, y - vy * 18); g.stroke(); } g.restore(); }
      // the breath: from inside the mouth (it shows above the near lip only), it mushrooms, drifts and thins to nothing
      const q = this.P && this.P.clips[this.puff];
      if (q && t > BLOW) { const s = (t - BLOW) / 1000; if (s < 1.75) { g.save(); const m = this.lip + 35 * u; g.beginPath(); g.moveTo(this.box.x, this.box.y); g.lineTo(this.box.x + this.box.w, this.box.y); g.lineTo(this.box.x + this.box.w, m); g.lineTo(this.cx + 114 * TX * u, m); g.ellipse(this.cx, m, 114 * TX * u, 16 * u, 0, 0, Math.PI); g.lineTo(this.box.x, m); g.closePath(); g.clip(); this.puffs(g, this.P, q, this.puff, q.at[0] + s * 1.25, this.cx, m + 8 * u, 396 / q.pxu * u, this.mirror, 1 - seg(s, 1.1, 1.75) ** 2); g.restore(); } }
      const ny = this.numY(), N = this.number, ry = ny + N.h * u * .5;
      this.ring(g, t - SLAM, 480, this.cx, ry, .5, 1);                       // thrown out from under the number, behind it
      this.figure(g, t, ny);
      // a curl of the smoke passes in front of the number's foot, thinly: it stands in it
      if (this.S && t > SLAM + 60 && t < this.out) { g.save(); const al = .34 * seg(t, SLAM + 60, SLAM + 260) * (1 - .6 * seg(t, SLAM + 500, SLAM + 1100)); g.beginPath(); g.rect(this.cx - (TR - 10) * u, ny + N.h * u * .12, (TR - 10) * 2 * u, N.h * u * .5); g.clip(); g.translate(this.cx, this.lip + this.by * u); g.scale(TX, this.tall); this.puffs(g, this.S, this.S.clip, this.S.clip.name, this.clipAt(t - 60), 0, 0, 396 / this.S.clip.pxu * u, -this.mirror, al); g.restore(); }
      if (this.drops) this.rain(g, t);
    }
    numY() { return this.lip + (this.neck + (this.shoulder - this.neck) * .50 + (this.o.dy || 0)) * this.u; }
    // the number: shot out of the water by the smoke, into the lip, and hammered back down onto its place
    figure(g, t, ny) {
      const N = this.number, H = N.h * this.u, W = N.w * this.u, from = this.lip + (this.by - 30) * this.u, top = this.lip + 70 * this.u + H * .4, T0 = BLOW - 170;
      if (t < T0 || t >= this.out + 60) return;                            // (then it is the small ones: rain())
      const place = t => t < T0 ? from : t < BLOW ? lerp(from, top, inQuad(seg(t, T0, BLOW)) * .55 + seg(t, T0, BLOW) * .45) : t < SLAM ? lerp(top, ny, inQuad(seg(t, BLOW, SLAM))) : ny;
      const y = place(t), v = Math.abs(place(t) - place(t - 8)) / 8, b = clamp((v - .12) / 1.1); let sx, sy, k = 1;
      if (t < SLAM) { k = lerp(.62, 1, outCubic(seg(t, T0, BLOW))); const hit = Math.exp(-Math.max(0, t - BLOW) / 26) * (t >= BLOW ? 1 : 0); sx = 1 - .07 * clamp(v / 1.2) + .16 * hit; sy = 1 + .1 * clamp(v / 1.2) - .2 * hit; }
      else {
        const s = (t - SLAM) / 1000, q = .24 * Math.exp(-10 * s) * Math.cos(TAU * 4.3 * s), held = (t - SLAM - 420) / 1000; sy = 1 - q; sx = 1 + q * .75;
        if (held > 0) k = 1 + .018 * Math.sin(held * TAU * .9) * clamp(held * 2); if (this.max) k *= 1 + .05 * Math.abs(damp(((t - SLAM) % 520) / 1000, 7, 2));
        if (t > this.out) k *= 1 + .16 * (t - this.out) / 60;
      }
      g.save(); g.translate(this.cx, y + H * .5); g.scale(sx * k, sy * k);
      if (b < .95) { g.globalAlpha = 1 - b * .85; g.drawImage(N.c, -W / 2, -H, W, H); }
      if (b > .05) { const c = N.blur[b > .5 ? 1 : 0], hh = H * c.height / N.c.height; g.globalAlpha = Math.min(1, b * 1.5); g.drawImage(c, -W / 2, -H - (hh - H) / 2, W, hh); }
      if (t >= SLAM && t < SLAM + 70) { g.globalCompositeOperation = "lighter"; g.globalAlpha = .45 * (1 - (t - SLAM) / 70); g.drawImage(N.c, -W / 2, -H, W, H); }   // lit hard for a moment by every bulb at once
      g.restore();
    }
    /* it leaves at t; the number breaks into one small number for each target ({x, y}, board px), each thrown up a little and
       falling into its cell, the top one first. Returns when each lands (ms of the show). */
    leave(t, targets = []) {
      this.out = t; const ny = this.numY();
      this.drops = targets.map((q, i) => { const from = t + 55 + i * 12, land = t + 250 + i * 62, dy = q.y - ny, h = Math.max(40, 95 - dy * .25), x0 = (this.o.seed + i * 3) % 5 * 9 - 18; return { ...q, from, land, dur: land - from, ny, dy, h, x0, up: Math.sqrt(h) / (Math.sqrt(h) + Math.sqrt(Math.max(1, h + dy))) }; });
      return this.drops.map(d => d.land);
    }
    rain(g, t) {
      const N = this.number, w = this.o.chip, h = w * N.h / N.w;
      for (const d of this.drops) {
        const at = t => { const u = clamp((t - d.from) / d.dur); return u < d.up ? d.ny - d.h * (1 - (1 - u / d.up) ** 2) : d.ny - d.h + (d.h + d.dy) * ((u - d.up) / (1 - d.up)) ** 2; };
        if (t >= d.land) { const c = this.P && this.P.clips.ring, a = (t - d.land) / 300; if (c && a < 1) frames(g, this.P, c, "ring", c.at[0] + (c.at[c.n - 1] - c.at[0]) * a, d.x, d.y + 14, lerp(.4, .75, outCubic(a)) * 1.05, d.x0 < 0 ? -1 : 1, 1); continue; }
        if (t < d.from) continue;
        const u = (t - d.from) / d.dur, y = at(t), v = Math.abs(y - at(t - 8)) / 8, b = clamp((v - .3) / 1.4), k = lerp(1.7, 1, outCubic(clamp(u * 2.2)));
        g.save(); g.translate(lerp(this.cx + d.x0, d.x, u), y); g.scale(k * (1 - .1 * b), k * (1 + .14 * b)); g.rotate((1 - u) * .5 * (d.x0 < 0 ? -1 : 1));
        if (b < .95) { g.globalAlpha = 1 - b * .8; g.drawImage(N.c, -w / 2, -h / 2, w, h); }
        if (b > .05) { const c = N.blur[b > .5 ? 1 : 0], hh = h * c.height / N.c.height; g.globalAlpha = Math.min(1, b * 1.5); g.drawImage(c, -w / 2, -hh / 2, w, hh); }
        g.restore();
      }
    }
    remove() { this.back.remove(); this.front.remove(); this.sIn = this.sOut = null; }
  }
  // one lump of the same smoke for somebody else's hand (Santa's breath, santaplay.js): p 0-1 through its life, about `size` px across, on g at (x, y)
  FX.smokeAt = (g, p, x, y, size, flip = 1, rot = 0, al = 1) => {
    const P = FX.sheets.bongpuffs, c = P && P.clips.ring; if (!c) return false;
    g.save(); g.translate(x, y); g.rotate(rot); g.globalAlpha = clamp(al); frames(g, P, c, "ring", c.at[0] + (c.at[c.n - 1] - c.at[0]) * clamp(p, 0, .99), 0, size * .12, size / 130, flip, 1); g.restore(); return true;
  };
  Object.assign(Bong, { LAND, CATCH, PULL, SLAM, BLOW });
  FX.Bong = Bong;
  const TAKES = window.MOBILE ? ["in_a"] : ["in_a", "in_b", "in_c"];     // (phones hold one take, mirrored for a second)
  FX.bongReady = () => Promise.all([FX.atlas("bong"), FX.atlas("bongpuffs"), ...TAKES.map(n => FX.atlas("bongsmoke_" + n).then(s => { s.clip.name = n; }))]);

  /* ==================================================================================================================
     THE LIGHTER'S FIRE. It starts from one point - where the ember lands - and goes up as one drawn blaze over the cells
     that burn, small fires jumping ahead of it from cell to cell. What stands in a cell chars black, burns through from the
     top with a glowing edge and is gone; its cell is left scorched, and the scorch cools and erodes (under the new symbols).
     Drawings are held two pictures each, as drawn fire is; embers and ash ride their own arcs. */
  class Fire {
    // cells: [{x, y, w, h, img (what burns there), at: distance from the contact in cells}], o: { x, y (the contact), k, seed, under (the canvas's place under the symbols) }
    constructor(host, cells, o) {
      this.A = FX.sheets.fire; this.o = o; this.cells = cells;
      const x0 = Math.min(...cells.map(c => c.x)), y0 = Math.min(...cells.map(c => c.y)), x1 = Math.max(...cells.map(c => c.x + c.w)), y1 = Math.max(...cells.map(c => c.y + c.h));
      const W = this.W = x1 - x0, H = this.H = y1 - y0, cw = cells[0].w, ch = cells[0].h; Object.assign(this, { x0, y0, x1, y1, cw, ch });
      this.box = { x: x0 - cw * .55, y: y0 - ch * 1.15, w: W + cw * 1.1, h: H + ch * 1.35 };
      this.over = FX.layer(host, this.box, o.k, 6, "fire");
      this.low = FX.layer(o.under || host, { x: x0 - 20, y: y0 - 20, w: W + 40, h: H + 40 }, o.k, 0, "scorch"); if (o.before) o.before.before(this.low.c);
      const R = FX.rng(o.seed), r = (a, b) => a + (b - a) * R();
      cells.forEach(c => Object.assign(c, { t: 30 + c.at * 78 + r(0, 26), sc: Math.floor(r(0, 4)), rot: Math.floor(r(0, 4)) * Math.PI / 2, ph: Math.floor(r(0, 3)), flip: R() < .5, small: r(1.12, 1.34) }));
      // the blaze: as wide as the burning cells, whole and unstretched; a wide low area takes two side by side
      const big = Math.min(W * 1.2, H * 1.28), n = W > big * 1.25 ? 2 : 1; this.blaze = Array.from({ length: n }, (_, i) => ({ x: x0 + W * (n === 1 ? .5 : .3 + .4 * i), w: big, t: 140 + 60 * i, flip: i % 2 === 1 }));
      this.embers = Array.from({ length: 26 }, () => ({ t: r(60, 820), x: x0 + W * r(.05, .95), y: y0 + H * r(.3, .95), vx: r(-.09, .09), vy: r(-.62, -.3), life: r(380, 720), s: r(.7, 1.5), w: r(0, TAU), n: Math.floor(r(0, 3)) }));
      this.ashes = Array.from({ length: 12 }, () => ({ t: r(330, 900), x: x0 + W * r(.05, .95), y: y0 + H * r(.1, .8), vx: r(-.05, .05), vy: r(-.26, -.12), life: r(520, 900), s: r(.6, 1.1), w: r(-5, 5), p: r(0, TAU), n: Math.floor(r(0, 4)) }));
    }
    charAt(c) { return c.t + 150; }
    draw(t) {
      const A = this.A, g = this.over.g, STEP = 62; this.over.clear();
      const flame = (name, n0, x, y, w, t0, flip, lean = 0) => {
        const a = t - t0; if (a < 0) return; const i = Math.floor(a / STEP); if (i > 15) return;
        const k = w / A.f[name + "5"][6], p = (a / STEP) % 1;                                // between drawings the fire still climbs
        FX.put(g, A, name + i, x, y, k, .5, n0, lean, (flip ? -1 : 1), (i > 2 && i < 12 ? .985 + .05 * p : 1));
      };
      // what burns, black, going through from the top with a bright edge
      for (const c of this.cells) this.char(g, c, t - this.charAt(c));
      // the light it throws on what stands round it: comes up with it, flickers, dies first
      const life = seg(t, 90, 260) * (1 - seg(t, 760, 1060)), fl = .8 + .2 * Math.sin(t / 31) * Math.sin(t / 47);
      if (life > 0 && !window.MOBILE) { g.save(); g.globalCompositeOperation = "lighter"; g.globalAlpha = .34 * life * fl; FX.put(g, A, "glow", (this.x0 + this.x1) / 2, this.y1 - this.H * .45, Math.max(this.W, this.H) * 1.55 / 160); g.restore(); }
      for (const b of this.blaze) flame("big", .905, b.x, this.y1 + 6, b.w, b.t, b.flip);
      const rows = [...this.cells].sort((a, b) => a.y - b.y || a.x - b.x);
      for (const c of rows) {
        const floor = Math.abs(c.y + c.h - this.y1) < 4, first = c.at < .3; if (!floor && !first) continue;
        flame("fire", .90, c.x + c.w / 2 + (c.flip ? 6 : -6), c.y + c.h + (floor ? 8 : 2), c.w * c.small * (first ? 1.3 : 1.1), first ? 0 : c.t, c.flip);
      }
      for (const e of this.embers) {
        const a = t - e.t; if (a < 0 || a > e.life) continue; const p = a / e.life, X = a => [e.x + e.vx * a + 13 * Math.sin(a / 90 + e.w), e.y + e.vy * a + .00016 * a * a], [x, y] = X(a), [x1, y1] = X(Math.max(0, a - 30));
        g.lineCap = "round"; for (const [w, col] of [[7.5, "#2b0a06"], [4.6, p < .35 ? "#FFE98C" : p < .7 ? "#FF9A2E" : "#DE3B1A"]]) { g.strokeStyle = col; g.lineWidth = w * e.s * (1 - p * .75); g.beginPath(); g.moveTo(x1, y1); g.lineTo(x, y); g.stroke(); }
      }
      for (const e of this.ashes) { const a = t - e.t; if (a < 0 || a > e.life) continue; const p = a / e.life; FX.put(g, A, "ash" + e.n, e.x + e.vx * a + 16 * Math.sin(a / 150 + e.p), e.y + e.vy * a, e.s * (1 - p * p * .9), .5, .5, e.w * p, Math.cos(a / 120 + e.p) * .5 + .7, 1); }
      // smoke off the dying fire: drawn curls that open and tear, in the soot's own grey
      const s = t - 900; if (s > 0 && s < 620) this.cells.forEach((c, i) => { if (i % 2) return; const a = s - i * 22, n = Math.floor(a / 105); if (a < 0 || n > 3) return; g.globalAlpha = .8; FX.put(g, A, n < 2 ? "fire14" : "fire15", c.x + c.w / 2, c.y + c.h * .9 - a * .08, c.w * 1.1 / 236, .5, .9, 0, c.flip ? -1 : 1, 1); g.globalAlpha = 1; });
      this.soot(t);
    }
    char(g, c, a) {
      if (a < 0 || a > 430 || !c.img) return;
      if (!this.scratch) { this.scratch = FX.canvas(112, 112); this.ink = FX.canvas(112, 112); }
      const n = a < 75 ? -1 : Math.floor((a - 75) / 45), q = this.scratch.getContext("2d"), f = this.A.f, S = 112;
      if (n > 7) return;
      q.globalCompositeOperation = "source-over"; q.clearRect(0, 0, S, S); q.drawImage(c.img, 0, 0, S, S);
      q.globalCompositeOperation = "source-atop"; q.fillStyle = a < 40 ? "rgba(255,150,40,.55)" : "rgba(20,12,10,.9)"; q.fillRect(0, 0, S, S);
      if (n >= 0) {                                                       // the edge of the burn: the next step of the mask glows, this one is gone
        const e = this.ink.getContext("2d"); e.globalCompositeOperation = "source-over"; e.clearRect(0, 0, S, S); const m = f["er" + Math.min(7, n + 1)]; e.drawImage(this.A.img, m[0], m[1], m[2], m[3], m[4], m[5], m[2], m[3]); e.globalCompositeOperation = "source-in"; e.fillStyle = n % 2 ? "#FF8A1E" : "#FFC23C"; e.fillRect(0, 0, S, S);
        q.drawImage(this.ink, 0, 0); q.globalCompositeOperation = "destination-out"; const d = f["er" + n]; q.drawImage(this.A.img, d[0], d[1], d[2], d[3], d[4], d[5], d[2], d[3]);
      }
      const w = Math.min(c.w, c.h) * .94; g.drawImage(this.scratch, c.x + (c.w - w) / 2, c.y + (c.h - w) / 2 - a * .02, w, w);
    }
    soot(t) {
      const g = this.low.g, A = this.A; this.low.clear();
      for (const c of this.cells) {
        const a = t - this.charAt(c) - 60; if (a < 0) continue;
        const cold = t - 1500 - c.at * 40, n = Math.floor(cold / 70); if (n > 7) continue;
        g.save(); g.beginPath(); g.rect(c.x + 3, c.y + 3, c.w - 6, c.h - 6); g.clip();
        g.globalAlpha = Math.min(1, a / 60) * .95; FX.put(g, A, "scorch" + c.sc, c.x + c.w / 2, c.y + c.h / 2, c.w * 1.12 / 190, .5, .5, c.rot);
        const cool = seg(t, 760, 1400) * .55; if (cool > 0) { g.globalAlpha = cool; g.fillStyle = "#0c0a16"; g.fillRect(c.x, c.y, c.w, c.h); g.globalAlpha = 1; }
        if (n >= 0) { g.globalCompositeOperation = "destination-out"; g.globalAlpha = 1; FX.put(g, A, "er" + n, c.x + c.w / 2, c.y + c.h / 2, c.w * 1.06 / 112); }
        g.restore();
      }
    }
    remove() { this.over.remove(); this.low.remove(); }
  }
  Fire.END = 2200; FX.Fire = Fire;
  /* ==================================================================================================================
     THE CHRISTMAS CRACKER (red: ST, gold: GT, bigger and richer). The one in the cell jumps out of it, grows and lies down
     across the board; it is pulled - a tug, a harder one that splits the paper, a held breath - and SNAPS: the two halves
     fly apart, torn paper goes everywhere and the symbol it held is thrown up at us. It hangs there long enough to read,
     then breaks into one for every cell that has it. The gold one holds them all: stars go to every cell. */
  const CSNAP = 640;
  class Cracker {
    // from: the cell's box; area: the cells' box; o: { gold, img (the symbol, or null: it is empty), k, seed }
    constructor(host, from, area, o) {
      this.A = FX.sheets.cracker; this.S = FX.sheets.scraps; Object.assign(this, { host, o, area });
      const tag = this.tag = o.gold ? "gold" : "red", w = this.w = Math.min(area.w * .92, from.w * (o.gold ? 4.5 : 3.5)); this.u = w / this.A.f[tag + "0"][6];
      this.a = [from.x + from.w / 2, from.y + from.h / 2];
      this.b = [clamp(this.a[0], area.x + w * .5, area.x + area.w - w * .5), clamp(this.a[1], area.y + from.h * 1.1, area.y + area.h - from.h * .8)];
      this.box = { x: area.x - from.w * 1.6, y: area.y - from.h * 2.4, w: area.w + from.w * 3.2, h: area.h + from.h * 3.6 };
      this.L = FX.layer(host, this.box, Math.min(o.k, 1.25), 9, "cracker"); this.size = from.h * (o.gold ? 1.9 : 2.5); this.cell = from;
      const R = FX.rng(o.seed), r = (a, b) => a + (b - a) * R(); this.tilt = r(-.1, .1);
      const n = o.gold ? 46 : 30, paper = o.gold ? [2, 4, 9, 10, 15, 16, 18, 0, 5, 14, 20] : [0, 1, 3, 5, 6, 7, 8, 11, 12, 13, 17, 19, 21, 23];
      this.scraps = Array.from({ length: n }, () => { const a = r(-2.9, -.24), v = r(.55, 1.55) * (o.gold ? 1.15 : 1); return { x: r(-.12, .12) * w, vx: Math.cos(a) * v, vy: Math.sin(a) * v * 1.05, n: paper[Math.floor(R() * paper.length)], s: r(.5, 1.05), sp: r(-9, 9), fl: r(5, 13), ph: r(0, TAU), drag: r(.0022, .0036), life: r(900, 1500) }; });
      this.out = 1e9;
      if (o.img) { const q = Math.ceil(this.size * this.L.c.width / this.box.w); this.pic = FX.canvas(q, q); this.pic.getContext("2d").drawImage(o.img, 0, 0, q, q); this.blur = FX.smear(this.pic, q * .7, 13); }
    }
    draw(t) {
      const g = this.L.g, A = this.A, u = this.u, T = this.tag; this.L.clear();
      if (t < CSNAP) {
        const p = seg(t, 0, 250), e = outBack(p, 1.5), k = lerp(this.cell.w * 1.05 / this.w, 1, e), hop = Math.sin(Math.PI * p) * this.cell.h * .55;
        // two tugs: the first gives nothing, the second splits the paper; then it trembles, held
        const B = this.o.take === "B", t1 = B ? 0 : seg(t, 270, 330) * (1 - outBack(seg(t, 340, 420), 2)), t2 = B ? smooth(seg(t, 250, CSNAP)) : outCubic(seg(t, 440, 520)), hold = seg(t, 520, CSNAP);
        const pull = .55 * t1 + t2 + .35 * hold, shake = (t > 440 ? (3 + 7 * hold) : 2 * t1), jx = Math.sin(t / 5.3) * shake, jy = Math.cos(t / 4.1) * shake * .5;
        const x = lerp(this.a[0], this.b[0], outCubic(p)) + jx, y = lerp(this.a[1], this.b[1], outCubic(p)) - hop + jy, rot = lerp(-.86, this.tilt, e);
        if (p < 1 && p > .02) for (const [b, al] of [[45, .16], [25, .28]]) { const q = seg(t - b, 0, 250); g.globalAlpha = al; FX.put(g, A, T + "0", lerp(this.a[0], this.b[0], outCubic(q)), lerp(this.a[1], this.b[1], outCubic(q)) - Math.sin(Math.PI * q) * this.cell.h * .55, u * lerp(this.cell.w * 1.05 / this.w, 1, outBack(q, 1.5)), .5, .5, lerp(-.86, this.tilt, outBack(q, 1.5))); }
        g.globalAlpha = 1; FX.put(g, A, T + (t2 > .35 ? "1" : "0"), x, y, u * k, .5, .5, rot, 1 + .115 * pull, 1 - .08 * pull);
        if (t2 > .35) { g.save(); g.globalCompositeOperation = "lighter"; g.globalAlpha = .5 + .5 * Math.sin(t / 11); FX.put(g, A, "bang0", x, y, u * (.32 + .3 * hold), .5, .5, t / 160); g.restore(); }
        return;
      }
      const s = t - CSNAP, [x, y] = this.b, big = this.o.gold ? 1.3 : 1, at = [0, 34, 95, 185, 330, 500, 680]; let i = 0; while (i < 6 && s >= at[i + 1]) i++;
      // the halves, thrown apart: spinning, dropping, their own ghosts behind them while they are quick
      if (s < 760) for (const [n, d] of [["L", -1], ["R", 1]]) for (const [b, al] of [[52, .14], [30, .24], [12, .4], [0, 1]]) {
        const a = s - b; if (a < 0 || (b && s > 330)) continue; const q = d > 0 ? 1.22 : 1, X = x + d * (this.w * .24 + 1.4 * q * a * Math.exp(-a / 900)), Y = y - (d > 0 ? .56 : .36) * a + .00135 * a * a;
        g.globalAlpha = al * (1 - seg(s, 640, 760)); FX.put(g, A, T + n, X, Y, u, .5, .5, this.tilt + d * a * (d > 0 ? .0039 : .0058));
      }
      g.globalAlpha = 1; if (i < 6) FX.put(g, A, "bang" + i, x, y, u * big * (i < 2 ? .95 : 1) * (1 + .1 * (s - at[i]) / (at[i + 1] - at[i])), .5, .5, i > 2 ? 0 : this.tilt * 2);
      for (const c of this.scraps) {                                       // paper: hard out, air catches it, then it flutters down
        if (s > c.life) continue; const f = (1 - Math.exp(-c.drag * s)) / c.drag, X = x + c.x + c.vx * f + 14 * Math.sin(s / 170 + c.ph) * seg(s, 200, 600), Y = y + c.vy * f + .00034 * s * s, v = Math.hypot(c.vx, c.vy) * Math.exp(-c.drag * s);
        const k = c.s * this.cell.w / 150 * (1 - seg(s, c.life - 220, c.life)); if (v > .35) { g.globalAlpha = .3; const q = Math.max(0, s - 26), f2 = (1 - Math.exp(-c.drag * q)) / c.drag; FX.put(g, this.S, "s" + c.n, x + c.x + c.vx * f2, y + c.vy * f2 + .00034 * q * q, k, .5, .5, c.ph + c.sp * q / 1000); g.globalAlpha = 1; }
        FX.put(g, this.S, "s" + c.n, X, Y, k, .5, .5, c.ph + c.sp * s / 1000, Math.cos(s / 1000 * c.fl + c.ph) * .7 + .3, 1);
      }
      if (this.pic) this.prize(g, s);
      if (this.drops) for (const d of this.drops) this.fly(g, t, d);
    }
    spot() { return [this.b[0], this.b[1] - this.cell.h * 1.05]; }
    // the symbol: out of the bang small, up and at us past its size, a turn, and it hangs there
    prize(g, s) {
      const [x, y1] = this.spot(), y0 = this.b[1], S = this.size, out = this.out - CSNAP; if (s < 24 || s > out) return;
      const Y = s => { const p = seg(s, 24, 300); return y0 + (y1 - y0) * (1 + 2.1 * (p - 1) ** 3 + 1.1 * (p - 1) ** 2); }, y = Y(s), v = Math.abs(Y(s) - Y(s - 8)) / 8, p = seg(s, 24, 300), k = lerp(.25, 1, outBack(p, 2.1)) * (1 + .03 * Math.sin((s - 300) / 260) * (s > 300)) * (s > out - 70 ? 1 + .16 * seg(s, out - 70, out) : 1), rot = (1 - outCubic(p)) * -3.4 + .05 * Math.sin(s / 240) * (s > 300);
      const b = clamp((v - .3) / 1.6); g.save(); g.translate(x, y); g.scale(k, k); g.rotate(rot);
      if (b > .04) { const c = this.blur, h = S * c.height / this.pic.height; g.globalAlpha = b; g.save(); g.rotate(-rot); g.drawImage(c, -S / 2, -h / 2, S, h); g.restore(); }
      g.globalAlpha = 1 - b * .75; g.drawImage(this.pic, -S / 2, -S / 2, S, S); g.restore();
    }
    // it breaks into one for every cell it lights: { x, y } board px. Returns when each lands (ms of the show)
    leave(t, targets, gap) {
      this.out = t; const [x, y] = this.spot();
      this.drops = targets.map((q, i) => { const from = t + i * Math.min(16, gap * .4), land = t + 230 + i * gap; return { ...q, from, land, x0: this.pic ? x : this.b[0], y0: this.pic ? y : this.b[1], lift: 60 + (i * 37 % 5) * 16, n: [4, 16, 18, 15][i % 4], ph: i * 1.3 }; });
      return this.drops.map(d => d.land);
    }
    fly(g, t, d) {
      const A = this.A; if (t < d.from) return;
      if (t >= d.land) { const a = t - d.land; if (a < 210) { const i = 3 + Math.floor(a / 70); FX.put(g, A, "bang" + i, d.x, d.y, this.cell.w * 1.15 / 420 * (1 + .15 * a / 210), .5, .5, d.ph); } return; }
      const X = t => { const u = seg(t, d.from, d.land), e = u * u * (2.2 - 1.2 * u); return [lerp(d.x0, d.x, e), lerp(d.y0, d.y, e) - d.lift * 4 * u * (1 - u), u]; }, [x, y, u] = X(t), S = lerp(this.size * .8, this.cell.h * .8, outCubic(u));
      for (const [b, al] of [[34, .16], [20, .28], [9, .45], [0, 1]]) { if (t - b < d.from) continue; const q = X(t - b); g.globalAlpha = al; if (this.pic) g.drawImage(this.pic, q[0] - S / 2, q[1] - S / 2, S, S); else FX.put(g, this.S, "s" + d.n, q[0], q[1], this.cell.w / 105, .5, .5, d.ph + t / 90); }
      g.globalAlpha = 1;
    }
    remove() { this.L.remove(); }
  }
  Cracker.SNAP = CSNAP; FX.Cracker = Cracker;
  FX.crackerReady = () => Promise.all([FX.atlas("cracker"), FX.atlas("scraps")]);

  /* ==================================================================================================================
     A WINNING CLUSTER. It lights from its middle outward, a beat a step: behind each symbol its tile turns to
     wrapping paper - red, or green under a red symbol - with a flat burst springing open on it, the symbol does its act, and a string of our Christmas lights runs round the cluster's edge, bulb by
     bulb, then chases round it until the symbols break away. No box, no haze: the light is the bulbs'. */
  class WinAct {
    // cells: [{r, y, x, yy, w, h, t (ms it lights)}] (yy: its top, board px); o: { k, before, gap: [x, y], max, seed, end (ms it goes) }
    constructor(host, cells, o) {
      Object.assign(this, { cells, o }); const [gx, gy] = o.gap, x0 = Math.min(...cells.map(c => c.x)), y0 = Math.min(...cells.map(c => c.yy)), x1 = Math.max(...cells.map(c => c.x + c.w)), y1 = Math.max(...cells.map(c => c.yy + c.h));
      this.low = FX.layer(host, { x: x0 - 4, y: y0 - 4, w: x1 - x0 + 8, h: y1 - y0 + 8 }, o.k, 0, "winrays"); if (o.before) o.before.before(this.low.c);
      this.top = FX.layer(host, { x: x0 - 60, y: y0 - 60, w: x1 - x0 + 120, h: y1 - y0 + 120 }, o.k, 3, "winstring");
      this.art = bulbs(o.k); const R = FX.rng(o.seed), has = new Set(cells.map(c => c.r + "," + c.y)), c0 = cells.reduce((a, b) => a.t < b.t ? a : b), cw = c0.w + gx, ch = c0.h + gy, ox = c0.x - c0.r * cw - gx / 2, oy = c0.yy - c0.y * ch - gy / 2;
      // the cluster's edge: every side of a cell with no neighbour in it, chained clockwise into loops
      const next = new Map(), add = (a, b) => { const k = a.join(); next.has(k) ? next.get(k).push(b) : next.set(k, [b]); };
      for (const { r, y } of cells) { if (!has.has(r + "," + (y - 1))) add([r, y], [r + 1, y]); if (!has.has((r + 1) + "," + y)) add([r + 1, y], [r + 1, y + 1]); if (!has.has(r + "," + (y + 1))) add([r + 1, y + 1], [r, y + 1]); if (!has.has((r - 1) + "," + y)) add([r, y + 1], [r, y]); }
      this.loops = []; const near = (px, py) => { let best = 1e9; for (const c of cells) { const d = Math.hypot(Math.max(0, Math.abs(px - c.x - c.w / 2) - c.w / 2), Math.max(0, Math.abs(py - c.yy - c.h / 2) - c.h / 2)); if (d < 26) best = Math.min(best, c.t); } return best > 1e8 ? 0 : best; };
      while (next.size) {
        const s = next.keys().next().value.split(",").map(Number), pts = [s]; let p = s;
        for (;;) { const k = p.join(), l = next.get(k); if (!l) break; const q = l.pop(); if (!l.length) next.delete(k); if (q[0] === s[0] && q[1] === s[1]) break; pts.push(q); p = q; }
        const P = pts.map(([a, b]) => [ox + a * cw, oy + b * ch]).filter((q, i, a) => { const u = a[(i + a.length - 1) % a.length], v = a[(i + 1) % a.length]; return Math.abs((q[0] - u[0]) * (v[1] - q[1]) - (q[1] - u[1]) * (v[0] - q[0])) > 1; });
        const path = new Path2D(), n = P.length, rr = 20, at = []; let len = 0;
        for (let i = 0; i < n; i++) { const a = P[i], b = P[(i + 1) % n], L = Math.hypot(b[0] - a[0], b[1] - a[1]), d = [(b[0] - a[0]) / L, (b[1] - a[1]) / L]; const s0 = [a[0] + d[0] * rr, a[1] + d[1] * rr], s1 = [b[0] - d[0] * rr, b[1] - d[1] * rr]; i ? path.lineTo(...s0) : path.moveTo(...s0); path.lineTo(...s1); const c = P[(i + 2) % n], M = Math.hypot(c[0] - b[0], c[1] - b[1]); path.quadraticCurveTo(b[0], b[1], b[0] + (c[0] - b[0]) / M * rr, b[1] + (c[1] - b[1]) / M * rr); at.push([a, d, L]); len += L; }
        path.closePath(); const step = len / Math.max(4, Math.round(len / 78)); let acc = step / 2, run = 0; const bs = [];
        for (const [a, d, L] of at) { while (acc < run + L - 1) { const s = acc - run, x = a[0] + d[0] * s, y = a[1] + d[1] * s; bs.push({ x, y, a: Math.atan2(d[1], d[0]) + Math.PI, s: acc, t: near(x, y) + 60 + R() * 50, c: COL[bs.length % 5], hz: 2 + R(), ph: R() * TAU, k: .40 + .06 * R() }); acc += step; } run += L; }
        const first = bs.reduce((a, b) => a.t < b.t ? a : b); this.loops.push({ path, len: len - n * (2 - Math.PI / 2) * rr * .62, bs, s0: first.s, t: first.t - 60 });
      }
    }
    draw(t) {
      const g = this.low.g, out = t - this.o.end; this.low.clear();
      for (const c of this.cells) {                                      // the sunburst on its tile: flat rays, springing open, turning, folding away
        const a = t - c.t; if (a < 0) continue; const p = outBack(seg(a, 0, 190), 1.6) * (1 - seg(out, 0, 130)); if (p <= 0) continue;
        const cx = c.x + c.w / 2, cy = c.yy + c.h / 2; g.save(); const r = new Path2D(); r.roundRect(c.x + 3, c.yy + 3, c.w - 6, c.h - 6, 14); g.clip(r);
        const [base, ray] = this.o.max ? ["#C8360F", "#FF7A1E"] : this.o.green ? ["#125436", "#1C7349"] : ["#7E1420", "#A5232D"];
        g.fillStyle = base; g.globalAlpha = Math.min(1, p * 1.4); g.fillRect(c.x, c.yy, c.w, c.h);
        g.globalAlpha = 1; g.translate(cx, cy); g.rotate(a / 1000 * .5 * (c.r % 2 ? 1 : -1) + c.r); const R0 = c.w * .92 * p;
        g.fillStyle = ray; g.beginPath(); for (let i = 0; i < 9; i++) { const q = i / 9 * TAU, w = .19; g.moveTo(0, 0); g.lineTo(Math.cos(q - w) * R0, Math.sin(q - w) * R0); g.lineTo(Math.cos(q + w) * R0, Math.sin(q + w) * R0); } g.fill();
        g.restore();
      }
      const f = this.top.g; this.top.clear(); f.lineJoin = f.lineCap = "round"; const gone = seg(out, 0, 150); if (gone >= 1) return;
      for (const L of this.loops) {
        const p = outCubic(seg(t - L.t, 0, 300)) * (1 - gone); if (p <= 0) continue;
        f.setLineDash(p < 1 ? [L.len * p, L.len * 9] : []);               // it runs both ways round from where the light began
        for (const [w, c] of [[10, INK], [5.4, "#3C8A2C"]]) { f.strokeStyle = c; f.lineWidth = w; if (p >= 1) f.stroke(L.path); else for (const k of [-1, 0, 1]) { f.lineDashOffset = -(L.s0 - L.len * p / 2 + k * L.len); f.stroke(L.path); } }
        f.setLineDash([]);
        L.bs.forEach((b, i) => {
          const a = t - b.t; if (a < 0) return; const pop = outBack(seg(a, 0, 170), 2.4) * (1 - seg(out, i % 4 * 12, 90 + i % 4 * 12)); if (pop <= 0) return;
          const run = ((i - (t - L.t) / 82) % 5 + 5) % 5, lit = a < 160 ? 1.4 : this.o.max ? (run < 1 || run > 2.5 && run < 3.5 ? 1.3 : .15) : run < 2 ? 1.15 : .3, k = b.k * pop, sw = .22 * Math.exp(-a / 260) * Math.sin(a / 1000 * TAU * b.hz * 1.5);
          f.save(); f.translate(b.x, b.y); f.rotate(b.a + sw); f.scale(k, k); f.drawImage(this.art["off_" + b.c], -42, -8, 84, 128); f.globalAlpha = clamp(lit); f.drawImage(this.art["on_" + b.c], -42, -8, 84, 128);
          if (lit > .4) { f.globalCompositeOperation = "lighter"; f.globalAlpha = clamp(lit * .75); f.drawImage(this.art["halo_" + b.c], -120, -50, 240, 240); } f.restore();
        });
      }
    }
    remove() { this.low.remove(); this.top.remove(); }
  }
  FX.WinAct = WinAct;

  /* ==================================================================================================================
     THE WIN SCREENS. Real coins (Santa's own, tools/slayride/blender/coin.py) thrown on real arcs: they tumble, smear while they
     are quick, ring off the top of the figure's plate and drop out of the picture; torn Christmas paper flutters after them.
     Every tier is staged bigger, not only lettered bigger:
       BIG    one pop of coins off the plate, both sides
       MEGA   the picture goes widescreen; two cannons cross-fire from the lower corners, with paper
       EPIC   the plate erupts for a second and a half, streamers from above, a few coins right past the camera
       TOTAL  one heavy slam: a ring of snow, two fountains, gold paper settling on the total */
  const STAGE = [
    { n: 34, snow: 1 }, { n: 34, cannon: 26, paper: 26, snow: 1.3 }, { n: 60, cannon: 30, paper: 60, near: 7, spout: 1500, snow: 1.6 }, { n: 46, cannon: 40, paper: 54, near: 4, spout: 800, snow: 1.8 },
  ];
  class WinShow {
    // plate: () => the figure's plate on screen {x, y, w, h}; it is read once a burst
    constructor(wrap, behind, seed) {
      const k = Math.min(1.25, window.devicePixelRatio || 1); this.box = { x: 0, y: 0, w: innerWidth, h: innerHeight }; this.seed = seed; this.R = FX.rng(seed);
      this.back = FX.layer(wrap, this.box, k, 0, "wincoins"); behind.before(this.back.c); this.front = FX.layer(wrap, this.box, k, 2, "wincoins"); this.bits = []; this.u = innerHeight > innerWidth ? clamp(innerHeight / 1400, .45, 1) : Math.min(innerWidth / 1200, innerHeight / 675) || 1; this.rings = [];   // (upright: by its height, or the coins are crumbs)
    }
    burst(t, lvl, plate, head) {
      const S = STAGE[lvl] || STAGE[0], R = this.R, r = (a, b) => a + (b - a) * R(), u = this.u, G = 1750 * u, half = window.MOBILE ? .5 : 1, H = this.box.h;
      const coin = (t0, x, y, vx, vy, size, front) => {                  // its whole flight, worked out now: two bounces on the plate at most
        const seg_ = []; let T = 0, X = x, Y = y, VX = vx, VY = vy, b = 0;
        for (; b < 3; b++) {
          const c = Y - (plate.y - size * .3), D = VY * VY - 2 * G * c; let hit = null; if (D > 0 && b < 2 && !front) { const q = (-VY + Math.sqrt(D)) / G, hx = X + VX * q; if (q > .05 && hx > plate.x + size * .3 && hx < plate.x + plate.w - size * .3) hit = q; }
          const end = hit ?? (-VY + Math.sqrt(Math.max(0, VY * VY + 2 * G * (H + size - Y)))) / G; seg_.push([T, X, Y, VX, VY, end]); if (hit == null) { T += end; break; }
          X += VX * hit; Y = plate.y - size * .3; const v = VY + G * hit; VY = -v * r(.32, .5); VX = VX * r(.6, .85) + r(-60, 60) * u; T += hit;
        }
        this.bits.push({ k: "c", t0, seg: seg_, life: T, size, spin: r(1.1, 2.6) * (R() < .5 ? -1 : 1), ph: r(0, 24), rot: r(-.6, .6), wr: r(-1.5, 1.5), front, near: size > 130 * u });
      };
      const px = plate.x, pw = plate.w, py = plate.y, size = () => r(54, 84) * u;
      for (let i = 0; i < S.n * half; i++) { const s = i % 2 ? 1 : -1, a = S.spout ? r(0, S.spout) : r(0, 90); coin(t + a, px + pw * (.5 + s * r(.12, .5)), py + plate.h * .4, s * r(60, 430) * u, -r(760, 1240) * u, size(), false); }
      for (let i = 0; i < (S.cannon || 0) * half; i++) { const s = i % 2 ? 1 : -1; coin(t + 60 + r(0, 260), s > 0 ? -30 * u : this.box.w + 30 * u, H * r(.86, 1), s * r(260, 820) * u, -r(1080, 1500) * u, size(), false); }                                                      // (behind the figure: only the few near ones pass in front, wide of it)
      for (let i = 0; i < (S.near || 0) * half; i++) { const s = i % 2 ? 1 : -1; coin(t + 120 + r(0, 900), this.box.w * (.5 + s * r(.24, .46)), H * 1.12, s * r(-60, 120) * u, -r(1250, 1560) * u, r(150, 220) * u, true); }
      const gold = lvl === 3; for (let i = 0; i < (S.paper || 0) * half; i++) { const s = i % 2 ? 1 : -1, top = lvl === 2 && i % 3 === 0, a = top ? r(.2, 2.9) : s > 0 ? -r(.9, 1.35) : -Math.PI + r(.9, 1.35), v = (top ? r(80, 260) : r(700, 1500)) * u; this.bits.push({ k: "p", t0: t + 30 + r(0, top ? 900 : 160), x: top ? r(0, this.box.w) : s > 0 ? -10 : this.box.w + 10, y: top ? -30 * u : H * .8, vx: Math.cos(a) * v, vy: Math.sin(a) * v, d: r(1.6, 2.8), n: gold ? [2, 4, 9, 10, 15, 16, 18][Math.floor(R() * 7)] : Math.floor(R() * 24), size: r(.5, .85) * u, sp: r(-5, 5), fl: r(5, 11), ph: r(0, TAU), life: r(2.2, 3.4), front: i % 7 === 3 }); }
      this.rings.push({ t, x: head.x + head.w / 2, y: head.y + head.h * .72, k: head.w * S.snow });
      this.bits = this.bits.filter(b => t - b.t0 < b.life * 1000 + 50);
    }
    draw(t) {
      const C = FX.sheets.coin, S = FX.sheets.scraps, P = FX.sheets.bongpuffs, u = this.u, G = 1750 * u; this.back.clear(); this.front.clear();
      const rg = P && P.clips.ring; if (rg) for (const q of this.rings) { const a = t - q.t; if (a < 0 || a > 700) continue; const p = a / 700; for (const d of [-1, 1]) frames(this.back.g, P, rg, "ring", rg.at[0] + (rg.at[rg.n - 1] - rg.at[0]) * p * (d > 0 ? 1 : .92), q.x + d * q.k * lerp(.2, .52, outCubic(p)), q.y, q.k / 300 * (.6 + .7 * outCubic(p)), d, 1); }
      for (const b of this.bits) {
        const s = (t - b.t0) / 1000; if (s < 0 || s > b.life) continue; const g = (b.front ? this.front : this.back).g;
        if (b.k === "p") {
          if (!S) continue; const f = (1 - Math.exp(-b.d * s)) / b.d, x = b.x + b.vx * f + 26 * u * Math.sin(s * 3.1 + b.ph) * seg(s, .3, .9), y = b.y + b.vy * f + 62 * u * s * s; FX.put(g, S, "s" + b.n, x, y, b.size * (1 - seg(s, b.life - .35, b.life)), .5, .5, b.ph + b.sp * s, Math.cos(s * b.fl + b.ph) * .75 + .25, 1); continue;
        }
        if (!C) continue; let i = b.seg.length - 1; while (i && b.seg[i][0] > s) i--;
        const at = s => { let j = i; while (j && b.seg[j][0] > s) j--; const [T, X, Y, VX, VY] = b.seg[j], q = Math.max(0, s - T); return [X + VX * q, Y + VY * q + .5 * G * q * q, VY + G * q]; }, [x, y, vy] = at(s), v = Math.hypot(b.seg[i][3], vy), k = b.size / 128, n = ((Math.floor(b.ph + s * b.spin * 24) % 24) + 24) % 24;
        const hit = i && s - b.seg[i][0] < .05 ? .16 * (1 - (s - b.seg[i][0]) / .05) : 0, fast = clamp((v / u - 520) / 900);
        if (fast > .05) for (const [d, al] of [[.030, .12], [.020, .2], [.010, .32]]) { const [gx, gy] = at(Math.max(0, s - d)); g.globalAlpha = al * fast; FX.put(g, C, "c" + n, gx, gy, k, .5, .5, b.rot + b.wr * s); }   // its shutter: where it was in the last thirtieth
        g.globalAlpha = b.near ? .96 : 1; FX.put(g, C, "c" + n, x, y, k, .5, .5, b.rot + b.wr * s, 1 + hit, 1 - hit); g.globalAlpha = 1;
      }
    }
    get over() { return this.bits.length ? Math.max(...this.bits.map(b => b.t0 + b.life * 1000)) : 0; }
    remove() { this.back.remove(); this.front.remove(); }
  }
  FX.WinShow = WinShow; FX.STAGE = STAGE;
  FX.winReady = () => Promise.all([FX.atlas("coin"), FX.atlas("scraps")]);

  // the flat pictures of the symbols, decoded and kept (what chars in the fire, what a cracker throws out)
  const pics = {}; FX.pic = url => pics[url] || (pics[url] = { im: null, p: null }, pics[url].p = fetch(url).then(r => r.blob()).then(b => bitmap(b, MOB ? 256 : 0)).then(im => pics[url].im = im, () => null), pics[url]);   // (a phone's tile is 140 px: 256 are enough of the 400)
  const symPics = () => { for (const k in SYM) if (SYM[k].img) FX.pic(SYM[k].img); };
  FX.fireReady = () => FX.atlas("fire");
  /* What a show needs before its first time: its pictures, then a dress rehearsal. The first time Chrome draws in a way it has not
     drawn before - a new blend, a clip, a round stroke, a shadow - it stops to build the graphics card's program for it (90-800
     ms each on this machine). So every effect runs once through its beats, tiny, over everything (what an opaque card covers is
     never drawn) and at an opacity nobody can see. The parts go one by one, in the order a round can ask for them; whoever
     knows which ones a round will show (Warm.round, warm.js) asks for those, and they go first, round or no round. */
  const RK = .3, HIDE = "opacity:.004;pointer-events:none;z-index:2147483000;";
  const PARTS = {
    // a paid cluster (its bulbs are drawn at the size the board shows them, and kept)
    act: { acts: w => { if (!MOB) bulbs(FX.density($("fxLayer")));
      return [[() => { const c = [[2, 2], [3, 2], [3, 3]].map(([r, y], i) => ({ r, y, x: 184 + r * 166, yy: 390 + y * 140, w: 150, h: 134, t: i * 70 })); return new WinAct(w, c, { k: RK, gap: [16, 6], seed: 1, end: 700 }); }, [40, 160, 320, 500, 760, 820]]]; } },
    bong: { pics: () => FX.bongReady(), acts: w => [[() => { const b = new Bong(w, { x: 500, y: 390, w: 150, h: 694 }, { label: "x8", numW: 147, chip: 90, seed: 1, dir: 1, k: RK }); b.leave(2480, [{ x: 575, y: 460 }, { x: 575, y: 900 }]); return b; }, [150, 300, 340, 420, 600, 700, 800, 1000, 1090, 1150, 1240, 1310, 1420, 1600, 2000, 2520, 2620, 2700, 2760, 2900]]] },
    fire: { pics: () => { symPics(); return FX.fireReady(); }, acts: w => [[() => new Fire(w, [0, 1, 2].map(i => ({ x: 300 + i * 166, y: 500, w: 150, h: 134, at: i * .7, img: FX.sheets.fire.img })), { k: RK, seed: 1 }), [30, 120, 220, 260, 330, 420, 600, 800, 950, 1050, 1200, 1600, 1900]]] },
    cracker: { pics: () => { symPics(); return FX.crackerReady(); }, acts: w => [[() => { const c = new Cracker(w, { x: 500, y: 700, w: 150, h: 134 }, { x: 100, y: 390, w: 1100, h: 690 }, { gold: false, img: FX.sheets.scraps.img, k: RK, seed: 1 }); c.leave(CSNAP + 500, [{ x: 300, y: 500 }], 40); return c; }, [60, 200, 480, 600, 660, 700, 780, 900, 1020, 1200, 1300, 1420]]] },
    // the win screens: the coins, and the page itself - its lettering, splash, plate and bars, painted once
    big: { pics: () => FX.winReady(), acts: w => {
      const tw = document.createElement("div"); tw.className = "totalwin on up"; tw.setAttribute("aria-hidden", "true"); tw.style.cssText = HIDE + "--cx:50%;--cy:55%";
      tw.innerHTML = `<div class="cine on"><i></i><i></i></div><div class="twin"><div class="twhead tier" data-tier="mega">${["big_win", "mega_win", "xtreme_win", "total_win"].map(a => `<img class="twlogo on" src="assets/${a}.webp" alt="">`).join("")}</div><div class="twamount"><div class="twfig">${["dollar", 1, 2, "dot", 5].map(n => `<img src="assets/num/${n}.webp" alt="">`).join("")}</div></div></div>`;
      document.body.append(tw); setTimeout(() => { const h = tw.querySelector(".twhead"); h.dataset.tier = "big"; h.classList.add("hit"); }, 500); setTimeout(() => tw.remove(), 1300);
      return [[() => { const h = document.createElement("i"); w.append(h); const W = new WinShow(w, h, 1); W.burst(0, 2, { x: 400, y: 300, w: 400, h: 90 }, { x: 400, y: 100, w: 400, h: 200 }); return W; }, [80, 300, 600, 900, 1500]]]; } },
  };
  const parts = {}, queue = []; let stage = null, running = false;
  const next = q => new Promise(r => { const id = setTimeout(r, 200); requestAnimationFrame(() => { clearTimeout(id); q.urgent ? r() : setTimeout(r, 12); }); });
  // resolves when the part may be shown; urgent: a round is waiting for it
  FX.part = (name, urgent = false) => {
    const q = parts[name] || (parts[name] = { name, done: null });
    if (urgent) q.urgent = true;
    if (!q.done) q.done = Promise.resolve(PARTS[name].pics ? PARTS[name].pics() : null).then(() => REDUCED_MOTION ? null : new Promise(r => { q.go = r; queue.push(q); run(); })).catch(() => { /* the show loads it again, or does without */ });
    return q.done;
  };
  FX.ready = async () => { for (const n of ["act", "bong", "fire", "cracker", "big"]) await FX.part(n); };
  async function run() {
    if (running) return; running = true;
    const free = async () => { while (state.playing && !queue.some(q => q.urgent)) await new Promise(r => setTimeout(r, 300)); };   // (never in the middle of a round, unless it is that round's)
    while (queue.length) {
      await free();
      const q = queue.splice(Math.max(0, queue.findIndex(q => q.urgent)), 1)[0];
      try {
        if (!stage) { stage = document.createElement("div"); stage.setAttribute("aria-hidden", "true"); stage.style.cssText = HIDE + "position:fixed;left:0;top:0;width:1600px;height:1600px;zoom:.12;overflow:hidden"; document.body.append(stage); }
        const first = FX.canvas(8, 8), fg = first.getContext("2d"); stage.append(first);
        for (const n in FX.sheets) if (!FX.sheets[n].up) { FX.sheets[n].up = true; fg.drawImage(FX.sheets[n].img, 0, 0, 8, 8); await next(q); }   // (its sheets onto the graphics card, one a frame)
        for (const [make, ts] of PARTS[q.name].acts(stage)) { const e = make(); for (const t of ts) { if (!q.urgent) await free(); e.draw(t); await next(q); } await next(q); e.remove(); }
        first.remove();
      } catch (e) { console.error("rehearsal", e); }
      q.go();
    }
    if (stage) stage.remove(); stage = null; running = false;
  }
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
  const B = $("board"), pace = () => tempo() / (stash ? 1.8 : 1), ok = !!FX.sheets.bong;
  if (window.SantaPlay && SantaPlay.draw) SantaPlay.draw();               // Santa takes the draw while it falls ...
  const top = group.reduce((a, b) => (b.grade === "fulltank" ? 1e9 : b.mult || 0) > (a.grade === "fulltank" ? 1e9 : a.mult || 0) ? b : a), full = top.grade === "fulltank";
  B.classList.add("spotlight");                                          // the other columns dim (the look of a win)
  for (const ev of group) rigPlay(at(ev), "hit");
  sfx("swishIn");
  const badge = cell => { const [r, y] = rc(cell), b = cellBox(r, y); return { x: b.x + b.w / 2, y: b.y + b.h * .56, cell }; };
  const pitch = cellBox(1, 0).x - cellBox(0, 0).x;
  let bongs = []; if (ok) try { bongs = group.map((ev, i) => {
    const label = ev.grade === "fulltank" ? "MAX" : "x" + ev.mult, col = cellsBox(Array.from({ length: ROWS }, (_, y) => [ev.reel, y]));
    return new FX.Bong(layer, col, {
      label, numW: col.w * .98, chip: Math.min(pitch * .74, 44 + 22 * label.length),
      seed: (state.evi || 0) * 31 + ev.reel * 7 + (ev.mult || 1), dir: (ev.reel + (state.evi || 0)) % 2 ? 1 : -1,
      k: FX.density(layer) });
  }); } catch (e) { console.error("bong", e); bongs = []; }
  // (a picture never stops a round: whatever goes wrong in one, the event plays on without it)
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
  if (window.SantaPlay && SantaPlay.smoke) show.at(215).then(() => {     // ... and blows it at where the belly will stand: it leaves him before the pull and gets there as the belly fills
    const b = bongs[0], h = layer.getBoundingClientRect(), k = h.width / layer.offsetWidth, w = 362 * b.u;
    SantaPlay.smoke({ x: h.left + b.cx * k, y: h.top + (b.lip + b.by * b.u) * k, w: w * k, h: w * k });
  });
  for (let y = 0; y < ROWS; y++) {
    await show.at(LAND * Math.sqrt((y + .55) / ROWS)); row(y);
    if (y === ROWS - 1) { sfx("pumpRoll", 1, { pan: sndPan(reels[0]) }); Cam.quake(.3); }
  }
  await show.at(PULL); sfx("bongRip", 1, { pan: sndPan(reels[0]) });
  await show.at(FX.Bong.BLOW); sfx("bongOut", 1, { pan: sndPan(top.reel) });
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

/* ---------- the LIGHTER (ZP): its 3x3 goes up ----------
   burn(cells, contact, what, clear): the fire starts in the contact cell ([r, y]) and spreads over `cells`; `what` lists the
   cells whose symbol burns, clear(r, y) empties each as it chars. Resolves when the flames are nearly down; the last of
   them, the smoke and the scorch play on by themselves under what falls next. */
async function fireShow(cells, contact, what, clear) {
  const at = ([r, y]) => Math.hypot(r - contact[0], y - contact[1]);
  sfx("zippoBurn"); if (what.length) setTimeout(() => sfxGap("burnClear", 120), 190 * tempo());
  if (REDUCED_MOTION || !FX.sheets.fire || !cells.length) { await hold(420); for (const [r, y] of what) clear(r, y); await hold(420); return; }
  const L = $("fxLayer"), url = (r, y) => { const s = shownSym[r][y], f = state.fill && state.fill[r][y]; return (SYM[f ? (f.name === "FD" ? fdArt(f.value) : f.name) : s && s.name] || {}).img; };
  const list = cells.map(([r, y]) => { const c = Object.assign(cellBox(r, y), { r, y0: y, at: at([r, y]) }), u = what.some(w => w[0] === r && w[1] === y) && url(r, y); if (u) { const q = FX.pic(u); c.img = q.im; q.p.then(im => c.img = im); } return c; });
  let fire; try { fire = new FX.Fire(L, list, { k: FX.density(L), seed: (state.evi || 0) * 13 + contact[0] * 7 + contact[1], before: document.querySelector("#board > canvas.boardgl") }); } catch (e) { console.error("fire", e); for (const [r, y] of what) clear(r, y); await hold(400); return; }
  const show = FX.show(t => fire.draw(t), tempo);
  for (const c of [...list].sort((a, b) => fire.charAt(a) - fire.charAt(b))) if (what.some(w => w[0] === c.r && w[1] === c.y0)) show.at(fire.charAt(c)).then(() => clear(c.r, c.y0));
  show.at(FX.Fire.END).then(() => { show.end(); fire.remove(); });
  await show.at(900);
}

/* ---------- the CRACKER (ST) and the GOLD CRACKER (GT) ----------
   The event says which symbol it holds (none left: it is empty) and which cells it lights; each small one that lands gives
   its cell the multiplier the event lists and breaks the symbol there. */
async function crackerShow(ev, gold) {
  const area = cellsBox([[0, 0], [REELS - 1, ROWS - 1]]), me = rc(ev), from = cellBox(...me), B = $("board"), cells = ev.cells || [], burned = new Set((ev.burned || []).map(p => rc(p).join()));
  const said = () => tick(`<b>${gold ? "GOLD CRACKER" : "CRACKER"}</b> — ${gold ? "EVERY SYMBOL" : ev.target ? (SYM[ev.target] || { label: ev.target }).label : "NOTHING LEFT"}`);
  let burnEnd = 0;
  const land = c => { applyCells([c], 0); if (burned.has(rc(c).join())) burnEnd = Math.max(burnEnd, performance.now() + burnCells([c])); };
  sfx(gold ? "goldScratch" : "scratch");
  if (REDUCED_MOTION || !FX.sheets.cracker || !FX.sheets.scraps) {
    await hold(500); sfx("scratchReveal"); said(); await hold(500);
    for (const c of cells) land(c); for (const p of ev.burned || []) burnCells([p]);
    await hold(Math.max(450, (burnEnd - performance.now()) / tempo())); return;
  }
  const pic = !gold && ev.target && SYM[ev.target] ? FX.pic(SYM[ev.target].img) : null; if (pic) await pic.p;
  B.classList.add("spotlight");
  let c; try { c = new FX.Cracker($("fxLayer"), from, area, { gold, img: pic && pic.im, k: FX.density($("fxLayer")), seed: (state.evi || 0) * 17 + me[0] * 5 + me[1] }); } catch (e) { console.error("cracker", e); B.classList.remove("spotlight"); said(); for (const q of cells) land(q); await hold(700); return; }
  const show = FX.show(t => c.draw(t), tempo); setCell(...me, { name: "X" });
  // Santa hauls the cord on the second tug (his arm takes about 130 ms): the paper splits, and it snaps as the cord lets go in
  // his fist; if he is late with it the cracker trembles, held, until he has it
  await show.at(FX.Cracker.SNAP - 175);
  const his = window.SantaPlay && SantaPlay.cracker ? SantaPlay.cracker(at(ev), gold) : null;
  if (his) { show.gate = { at: FX.Cracker.SNAP - 8, back: 63 }; his.then(() => { show.gate = null; }); }
  await show.at(FX.Cracker.SNAP); sfx("scratchReveal"); said(); Cam.quake(gold ? .7 : .35); if (gold) boardFlash("fs");
  const out = FX.Cracker.SNAP + (gold ? 420 : pic ? 620 : 380), gap = gold ? 15 : Math.min(46, 420 / Math.max(1, cells.length));
  const spot = p => { const b = cellBox(...rc(p)); return { x: b.x + b.w / 2, y: b.y + b.h / 2 }; }, lands = c.leave(out, cells.map(spot), gap);
  await show.at(out); if (cells.length) sfx("swishIn", 1.25, { vol: .6 });
  B.classList.remove("spotlight");
  for (let i = 0; i < cells.length; i++) { await show.at(lands[i]); land(cells[i]); }
  for (const p of ev.burned || []) if (!cells.some(q => q.reel === p.reel && q.row === p.row)) burnEnd = Math.max(burnEnd, performance.now() + burnCells([p]));
  const done = Math.max(FX.Cracker.SNAP + 1520, ...lands.map(l => l + 240)); show.at(done).then(() => { show.end(); c.remove(); });
  await hold(Math.max(cells.length ? 330 : 520, (burnEnd - performance.now()) * .8 / tempo()));
}

/* ---------- a paying cluster (winInfo) ----------
   Lights `positions` from the middle of the cluster outward, starts each symbol's act as its tile lights, and remembers the
   order: the tumble breaks them in the same one. Returns { last: when the last one lit (ms at tempo 1), out() }. */
const RED_ONES = new Set(["L5", "H1", "H2", "H4", "L2", "FDR", "BS", "ST"]);   // red or purple themselves: they light on green paper
function winAct(positions, { max = false } = {}) {
  const n = positions.length, cx = positions.reduce((s, p) => s + p.reel, 0) / n, cy = positions.reduce((s, p) => s + p.row, 0) / n;
  const list = positions.map(p => { const [r, y] = rc(p), b = cellBox(r, y); return { r, y, x: b.x, yy: b.y, w: b.w, h: b.h, d: Math.hypot(p.reel - cx, (p.row - cy) * .9) }; }).sort((a, b) => a.d - b.d);
  const d0 = list[0].d, far = Math.max(.001, list[n - 1].d - d0), span = Math.min(330, 90 * far + 50); FX.winRank = new Map();
  list.forEach((c, i) => { c.t = REDUCED_MOTION ? 0 : (c.d - d0) / far * span; FX.winRank.set(c.r + "," + c.y, i); });
  const light = c => { const cell = cellEls[c.r][c.y]; cell.classList.remove("unhit"); cell.classList.add("winhit"); rigPlay(cell, "win"); };
  if (REDUCED_MOTION || !window.PIXI) { list.forEach(light); return { last: 0, out() {} }; }
  const L = $("fxLayer"), a = cellBox(0, 0), o = { k: FX.density(L), gap: [cellBox(1, 0).x - a.x - a.w, cellBox(0, 1).y - a.y - a.h], max, green: RED_ONES.has((shownSym[list[0].r][list[0].y] || {}).name), seed: (state.evi || 0) * 7 + n, end: 1e9, before: document.querySelector("#board > canvas.boardgl") };
  let act; try { act = new FX.WinAct(L, list, o); } catch (e) { console.error("win act", e); list.forEach(light); return { last: 0, out() {} }; }
  const show = FX.show(t => act.draw(t), tempo);
  for (const c of list) c.t < 1 ? light(c) : show.at(c.t).then(() => light(c));
  return { last: span, out() { o.end = show.t; show.at(show.t + 170).then(() => { show.end(); act.remove(); }); } };
}

/* ---------- the win screens' burst (headFx) ----------
   One show a screen, a burst added at every tier; it ends itself when the last coin has left the picture. */
function winBurst(wrap, head, lvl) { try { winCoins(wrap, head, lvl); } catch (e) { console.error("coins", e); } }
function winCoins(wrap, head, lvl) {
  if (!FX.sheets.coin) return; const box = e => { const r = e.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; };
  let W = wrap._coins;
  if (!W) {
    W = wrap._coins = new FX.WinShow(wrap, wrap.querySelector(".twin"), (state.evi || 0) * 11 + 5);
    const show = W.show = FX.show(t => { W.draw(t); if (!wrap.isConnected || (t > W.till && t > 400)) { show.end(); W.remove(); wrap._coins = null; } }); W.till = 1e9;
  }
  W.burst(W.show.t + 150, lvl, box(wrap.querySelector(".twamount")), box(head)); W.till = W.over + 60;   // (150 ms: the coins jump as the lettering hits)
}
