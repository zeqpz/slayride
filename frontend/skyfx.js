// The scene's life, drawn on one canvas laid exactly over the background plate (#bgwall's background), plus two
// canvases layers.js lends it inside its own stack (Slay Ride, 2026-12-10, owner: "make the snow more realistic, move
// slower and actually come correctly in perspective", "the background is somewhat static ... add lighting flickering"):
//
//   * SNOW IN DEPTH, three bands, each falling to its own ground:
//       far    tiny, dim, soft, slow and many - drawn BEHIND the scene's near things (the cabin, the big pines; a mask
//              cut from the plate: assets/scene/layers/snowmask.webp) and landing on the far snowfield at the horizon
//       mid    small, brighter, landing on the middle ground
//       near   a few big soft flakes, faster and pushed harder by the wind (parallax), falling past the bottom
//     every flake sways on its own, the air turns in slow eddies, and now and then a slow gust leans the whole fall
//     (and lifts a sheet of spindrift off the ground)
//   * THE CABIN'S LIGHTS (base scene): the window panes, the lit wall and the firelit snow breathe and flicker with one
//     fire; the two lanterns gutter each on its own; the string lights chase, twinkle or breathe in turn; the roof's
//     neon hums and now and then stutters; the bottles' glass catches a glint. Every light is a light map cut from the
//     plate's own lit pixels (tools/slayride/scene_cut.py -> lights.webp) and SCREENED over it, so it only ever
//     brightens what is drawn as lit - never a blob floating off the art
//   * EMBERS: a few sparks now and then from the chimney's flue (the smoke itself is layers.js's: Blender clips)
//   * the bonus scenes' own weather (High Peaks' kit): clouds crossing, a blizzard's fog, northern lights and stars,
//     a storm's lightning and powder
//
// Every place is in PLATE pixels (3840x2160). The layer is sized to the plate as the browser draws #bgwall's background
// (cover / position), the same way scenefx.js does, so it never drifts from the picture. In a bonus the plate is
// swapped for its own scene (Scene.to): the cabin's lights and the embers belong to the base plate and rest; the
// snow, the clouds and the spindrift carry on (the far band then falls on this canvas, unmasked). One rAF loop at
// ~30 fps (the lights and the far band, 15 fps each, are drawn on the frames in between), paused while the tab is hidden; with reduced motion only a still frame is drawn. A phone (window.MOBILE)
// gets the light tier: a third of the flakes, two bands, no blur, no blend modes, no masks, lights by plain opacity.
//
//   SkyFX.start(host)     once, with #bgwall
//   SkyFX.layout()        after a re-fit (placeScenery)
//   SkyFX.scene(name)     "normal" | "zombie" | "midnight" | "nitro" | "stash"
//   SkyFX.own(opts)       layers.js: { clouds, windows, lights, chimney, snow, slots: { far, glow } }
(function () {
  "use strict";
  const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const MOB = !!window.MOBILE;
  const PW = 3840, PH = 2160;
  const B = "assets/scene/";
  const LB = "assets/scene/layers/";
  let WINDOWS = [[755, 1170, 190, 130], [515, 1158, 90, 100]];
  let layered = false;          // layers.js draws the base scene's clouds (between its far and middle layers)
  const SKY = [40, 380];        // the band the clouds drift in
  const GROUND = [1480, 2120];  // the snow floor, where the spindrift blows

  let host = null, root = null, cv = null, g = null, rect = null, scale = 1;
  let raf = 0, last = 0, mode = "normal", live = true;
  const pics = {};
  const clouds = [], drift = [];
  const rand = (a, b) => a + Math.random() * (b - a);
  const clamp = (v, a, b) => v < a ? a : v > b ? b : v;

  function pic(name) {
    if (!pics[name]) { const im = new Image(); im.decoding = "async"; im.src = B + name + ".webp"; pics[name] = im; }
    return pics[name];
  }
  const ok = im => !!im && (im.getContext ? im.width > 0 : im.complete && im.naturalWidth > 0);   // a picture, or a canvas made from one

  // smooth 1-D value noise in 0..1 (hashed lattice, eased): the flicker of a fire, a lantern, a twinkling bulb
  const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const vnoise = (x, seed = 0) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return hash(i + seed * 57.3) * (1 - u) + hash(i + 1 + seed * 57.3) * u; };

  // the plate's box inside host, from host's own computed background (as scenefx.js)
  function plateBox() {
    const W = host.clientWidth, H = host.clientHeight, cs = getComputedStyle(host);
    const size = (cs.backgroundSize || "cover").split(",").pop().trim();
    let s = size === "contain" ? Math.min(W / PW, H / PH) : Math.max(W / PW, H / PH);
    if (size !== "contain" && size !== "cover") {
      const [w, h = "auto"] = size.split(/\s+/);
      const len = (v, box, nat) => v.endsWith("%") ? box * parseFloat(v) / 100 / nat : v.endsWith("px") ? parseFloat(v) / nat : null;
      s = len(w, W, PW) ?? len(h, H, PH) ?? s;
    }
    const pw = PW * s, ph = PH * s;
    const pos = (cs.backgroundPosition || "50% 50%").split(",").pop().trim().split(/\s+/);
    const at = (v, free) => v.endsWith("%") ? free * parseFloat(v) / 100 : v.endsWith("px") ? parseFloat(v) : free / 2;
    return { x: at(pos[0] || "50%", W - pw), y: at(pos[1] || "50%", H - ph), w: pw, h: ph };
  }

  function layout() {
    if (!root) return;
    rect = plateBox();
    Object.assign(root.style, { left: rect.x.toFixed(1) + "px", top: rect.y.toFixed(1) + "px", width: rect.w.toFixed(1) + "px", height: rect.h.toFixed(1) + "px" });
    // the canvas at the size it is shown (capped: it is scenery), drawing in plate px through one transform
    const dpr = Math.min(window.devicePixelRatio || 1, MOB ? 1 : 1.5);
    const w = Math.max(1, Math.round(rect.w * dpr)), h = Math.max(1, Math.round(rect.h * dpr));
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    scale = w / PW;
    // the far band: at the plate's shown size (no more: its flakes are small and soft)
    if (far.cv) {
      const fw = Math.max(1, Math.round(rect.w)), fh = Math.max(1, Math.round(rect.h));
      if (far.cv.width !== fw || far.cv.height !== fh) { far.cv.width = fw; far.cv.height = fh; }
      far.scale = fw / PW;
    }
    // the lights: their own box of the plate, at about the screen's own resolution (soft light, no need for more)
    if (glow.cv && glow.box) {
      const k = rect.w / PW * Math.min(window.devicePixelRatio || 1, 1.25), [gx, gy, gw, gh] = glow.box;
      const cw = Math.max(1, Math.round(gw * k)), chh = Math.max(1, Math.round(gh * k));
      if (glow.cv.width !== cw || glow.cv.height !== chh) { glow.cv.width = cw; glow.cv.height = chh; }
      glow.scale = cw / gw;
    }
    if (RM) draw(performance.now(), 0);
  }

  // ---------------------------------------------------------------- the bonus scenes' weather (High Peaks' kit)
  // (owner, 2026-11-26: "make all of the backgrounds actually dynamic ... clouds always moving, thunder moving") Every
  // scene has weather of its own, all of it IN the picture (nothing slides):
  //   every scene     clouds crossing the sky (on the layered base scene they are layers.js's); the snow leans with a
  //                   wind that gusts
  //   the base scene  now and then a few birds cross high up
  //   FRESH POWDER    a blizzard: the snow driven sideways, banks of fog rolling along the far ridge
  //   BLACK DIAMOND   the NORTHERN LIGHTS waving across the sky, stars twinkling, a shooting star, the moon's halo
  //   AVALANCHE       a storm: fast dark clouds, LIGHTNING forking out of them and lighting the sky, powder boiling
  const SKYCFG = {
    normal:   { speed: 1,   alpha: .92, tint: null,             wind: [0, 26, 7000],    fall: 1 },
    zombie:   { speed: 1.5, alpha: .8,  tint: ["#EDE7F8", .55], wind: [150, 90, 2700],  fall: 1.3 },
    midnight: { speed: .85, alpha: .5,  tint: ["#5A6DB8", .8],  wind: [0, 20, 8000],    fall: .9 },
    nitro:    { speed: 2.8, alpha: .85, tint: ["#5E2A84", .82], wind: [-280, 90, 1900], fall: 1.15 },
    // SANTA'S STASH (2026-12-10, its own plate): a still, warm night - slow clouds, a light steady fall
    stash:    { speed: .9,  alpha: .8,  tint: ["#F3D9B8", .35], wind: [20, 24, 7500],   fall: .95 },
  };
  const tints = {};
  const stars = [], bolts = [], dust = [], fog = [], birds = [];
  let nextBolt = 1800, nextShoot = 5000, shoot = null, nextDust = 0, nextBirds = 9000, auroraTex = null;
  function newCloud(anywhere) {
    const farc = Math.random() < .45;   // the far ones are smaller, slower, fainter
    return { x: anywhere ? rand(-400, PW) : -520, y: rand(SKY[0], SKY[1] * (farc ? .7 : 1)), v: rand(38, 86) * (farc ? .55 : 1), k: rand(.7, 1.25) * (farc ? .6 : 1), far: farc, flip: Math.random() < .5 };
  }
  // a sprite washed with a colour (a cloud for a night sky, for a storm), made once
  function tinted(name, tint) {
    const im = pic(name);
    if (!tint) return im;
    const key = name + tint[0] + tint[1];
    if (tints[key]) return tints[key];
    if (!ok(im)) return null;
    const c = document.createElement("canvas"); c.width = im.naturalWidth; c.height = im.naturalHeight;
    const x = c.getContext("2d");
    x.drawImage(im, 0, 0); x.globalCompositeOperation = "source-atop"; x.globalAlpha = tint[1]; x.fillStyle = tint[0]; x.fillRect(0, 0, c.width, c.height);
    return (tints[key] = c);
  }
  // a soft bank of mist (no outline: fog is not a cloud)
  let mistTex = null;
  function mist() {
    if (mistTex) return mistTex;
    const c = document.createElement("canvas"); c.width = 256; c.height = 96;
    const x = c.getContext("2d");
    for (const [cx, cy, r, a] of [[128, 52, 60, .9], [70, 56, 44, .75], [190, 54, 46, .75], [30, 60, 30, .5], [228, 60, 30, .5]]) {
      const gr = x.createRadialGradient(cx, cy, 0, cx, cy, r);
      gr.addColorStop(0, `rgba(255, 255, 255, ${a})`); gr.addColorStop(1, "rgba(255, 255, 255, 0)");
      x.fillStyle = gr; x.fillRect(0, 0, 256, 96);
    }
    return (mistTex = c);
  }
  // one ray of the northern lights: nothing at its top, violet, then green burning brightest at its foot
  function aurora() {
    if (auroraTex) return auroraTex;
    auroraTex = [["rgba(170, 90, 255, 0)", "rgba(165, 95, 255, .5)", "rgba(70, 255, 150, .85)", "rgba(200, 255, 220, 1)"],
                 ["rgba(255, 110, 220, 0)", "rgba(210, 110, 255, .45)", "rgba(110, 230, 255, .75)", "rgba(220, 250, 255, .95)"]].map(cols => {
      const c = document.createElement("canvas"); c.width = 4; c.height = 256;
      const x = c.getContext("2d"), gr = x.createLinearGradient(0, 0, 0, 256);
      gr.addColorStop(0, cols[0]); gr.addColorStop(.42, cols[1]); gr.addColorStop(.8, cols[2]); gr.addColorStop(.93, cols[3]); gr.addColorStop(1, cols[0]);
      x.fillStyle = gr; x.fillRect(0, 0, 4, 256);
      return c;
    });
    return auroraTex;
  }
  const RIBBONS = [  // where each curtain hangs (share of the plate's height), how it snakes and how tall its rays are
    { y: .125, a1: .034, k1: 1.7, w1: .16, a2: .016, k2: 4.9, w2: .27, h: .135, tex: 0, p: 0, gain: 1 },
    { y: .195, a1: .028, k1: 2.3, w1: -.13, a2: .014, k2: 6.1, w2: .22, h: .11, tex: 1, p: 2.1, gain: .7 },
    { y: .075, a1: .022, k1: 1.2, w1: .1,  a2: .012, k2: 3.7, w2: -.31, h: .095, tex: 0, p: 4.4, gain: .8 },
  ];
  // a fork of lightning: from a cloud down to the far ridge, jagged, with a branch or two
  function bolt(t) {
    const x0 = rand(.46, .97) * PW, y0 = rand(.05, .13) * PH, x1 = x0 + rand(-.09, .09) * PW, y1 = rand(.2, .31) * PH;
    const jag = (ax, ay, bx, by, n, d) => {
      let pts = [[ax, ay], [bx, by]];
      for (let k = 0; k < n; k++) {
        const out = [pts[0]];
        for (let i = 1; i < pts.length; i++) {
          const [px, py] = pts[i - 1], [qx, qy] = pts[i];
          out.push([(px + qx) / 2 + rand(-d, d), (py + qy) / 2 + rand(-d * .35, d * .35)], pts[i]);
        }
        pts = out; d *= .55;
      }
      return pts;
    };
    const main = jag(x0, y0, x1, y1, 5, 110), lines = [main];
    for (let k = 0, n = Math.random() < .7 ? 2 : 1; k < n; k++) {
      const from = main[Math.floor(rand(.2, .7) * main.length)];
      lines.push(jag(from[0], from[1], from[0] + rand(-.07, .07) * PW, from[1] + rand(.04, .1) * PH, 4, 60));
    }
    bolts.push({ t0: t, life: rand(300, 420), lines, x: x0 });
    // its thunder, a moment after - quieter than the game, and not every time (window.sfx: index.html)
    if (typeof window.sfx === "function" && !document.hidden && Math.random() < .65) {
      setTimeout(() => { try { window.sfx("thunder", rand(.9, 1.12), { vol: rand(.45, .85), pan: (x0 / PW - .5) * 1.3 }); } catch (e) { /* no sound is no harm */ } }, rand(140, 460));
    }
  }

  // ---------------------------------------------------------------- snow, in depth
  // Plate px and px/s. r: radius; v: fall speed (the bigger in a band, the faster); a: opacity; sw: sway (px) and sf:
  // its rate (Hz); wind: how hard the wind pushes this band (parallax: the near ones cross the screen fastest); land:
  // where this band's ground is on the plate (the far band lands on the far snowfield at the horizon, the middle band
  // on the middle ground; the near band falls out of the picture); fade: px over which a flake melts into its ground.
  const BANDS = [
    { id: "far",  n: 460, r: [3.4, 5.2], v: [18, 32],   a: [.45, .8],  sw: [4, 10],  sf: [.12, .3],  wind: .3,  land: [1060, 1330], fade: 80 },
    { id: "mid",  n: 150, r: [4.4, 7.2],   v: [36, 60],   a: [.55, .85], sw: [10, 24], sf: [.14, .34], wind: .62, land: [1360, 1990], fade: 110 },
    { id: "near", n: 14,  r: [11, 18],   v: [95, 145],  a: [.5, .78],  sw: [30, 60], sf: [.16, .36], wind: 1.7, land: null, fade: 0 },
  ];
  if (MOB) { BANDS[0].n = 0; BANDS[1].n = 80; BANDS[1].r = [4, 7.5]; BANDS[2].n = 4; }   // the light tier: no far band
  const flakes = BANDS.map(() => []);
  const SPR = {};            // the flakes' shapes, drawn once
  function sprites() {
    const mk = (n, fn) => { const c = document.createElement("canvas"); c.width = c.height = n; fn(c.getContext("2d"), n); return c; };
    const soft = (x, cx, cy, r, stops) => { const gr = x.createRadialGradient(cx, cy, 0, cx, cy, r); for (const [o, a] of stops) gr.addColorStop(o, `rgba(255, 255, 255, ${a})`); x.fillStyle = gr; x.beginPath(); x.arc(cx, cy, r, 0, 6.2832); x.fill(); };
    SPR.far = mk(16, (x, n) => soft(x, n / 2, n / 2, n / 2, [[0, 1], [.35, .85], [1, 0]]));
    SPR.mid = [mk(32, (x, n) => soft(x, n / 2, n / 2, n / 2, [[0, 1], [.55, .95], [.8, .45], [1, 0]])),
               mk(32, (x, n) => { soft(x, n * .44, n * .5, n * .36, [[0, 1], [.6, .9], [1, 0]]); soft(x, n * .62, n * .42, n * .3, [[0, .9], [.6, .7], [1, 0]]); })];
    if (MOB) { SPR.near = [SPR.mid[0], SPR.mid[1]]; return; }   // (no blur on a phone)
    // the near flakes: out of focus - soft-edged round, a clump of two or three, a torn flake
    SPR.near = [mk(64, (x, n) => soft(x, n / 2, n / 2, n / 2, [[0, .95], [.3, .8], [.7, .28], [1, 0]])),
                mk(64, (x, n) => { soft(x, n * .42, n * .52, n * .34, [[0, .9], [.4, .7], [1, 0]]); soft(x, n * .62, n * .42, n * .28, [[0, .85], [.4, .6], [1, 0]]); soft(x, n * .55, n * .66, n * .2, [[0, .7], [1, 0]]); }),
                mk(64, (x, n) => { x.translate(n / 2, n / 2); x.scale(1, .68); x.rotate(.5); soft(x, 0, 0, n * .46, [[0, .95], [.35, .75], [1, 0]]); })];
  }
  function newFlake(bi, anywhere) {
    const b = BANDS[bi], z = Math.random();
    const f = { x: rand(-60, PW + 60), r: b.r[0] + (b.r[1] - b.r[0]) * z, v: (b.v[0] + (b.v[1] - b.v[0]) * z) * rand(.88, 1.12),
                a: rand(b.a[0], b.a[1]), sw: rand(b.sw[0], b.sw[1]), sf: rand(b.sf[0], b.sf[1]) * 6.2832, ph: rand(0, 6.28), ph2: rand(0, 6.28),
                land: b.land ? rand(b.land[0], b.land[1]) : PH + 90, shape: Math.floor(Math.random() * 3), rot: rand(0, 6.28), vr: rand(-.5, .5), y: 0 };
    f.y = anywhere ? rand(-40, f.land) : rand(-120, -20);
    return f;
  }
  function seedSnow() { BANDS.forEach((b, i) => { for (let k = 0; k < b.n; k++) flakes[i].push(newFlake(i, true)); }); }

  // the wind: a slow swing, plus now and then a slow gust that builds, holds and dies away (and lifts spindrift)
  let gust = null, nextGust = 7000, gustDir = 1;
  function wind(t, C) {
    let w = C.wind[0] + C.wind[1] * Math.sin(t / C.wind[2]) + C.wind[1] * .4 * Math.sin(t / (C.wind[2] * .37));
    if (!RM && !gust && t > nextGust) {
      gustDir = C.wind[0] ? Math.sign(C.wind[0]) : (Math.random() < .65 ? 1 : -1);
      gust = { t0: t, ms: rand(5200, 9000), amp: rand(70, 135) * gustDir, lifted: false };
      nextGust = t + rand(15000, 32000) * (mode === "zombie" || mode === "nitro" ? .45 : 1);
    }
    let k = 0;
    if (gust) {
      const u = (t - gust.t0) / gust.ms;
      if (u >= 1) gust = null;
      else {
        k = Math.sin(Math.PI * Math.min(1, u * 1.25)) ** 2 * (u > .8 ? (1 - u) / .2 : 1);
        w += gust.amp * k;
        if (!gust.lifted && u > .25) { gust.lifted = true; spindrift(t, gust.amp); }
      }
    }
    return [w, k];
  }
  // spindrift: at a gust's height a sheet of loose snow is lifted off the ground and blown across, low
  function spindrift(t, amp) {
    if (RM || MOB) return;
    const y0 = rand(GROUND[0] + 60, GROUND[1] - 160), dir = Math.sign(amp) || 1, n = mode === "normal" ? 46 : 70;
    for (let i = 0; i < n; i++) drift.push({ t0: t + rand(0, 900), ms: rand(2400, 3800), y: y0 + rand(-90, 90),
      x0: dir > 0 ? rand(-500, 1400) : rand(PW - 1400, PW + 500), v: dir * rand(420, 760), r: rand(4, 9),
      lift: rand(30, 130), ph: rand(0, 6.28) });
  }

  function snowBand(ctx, bi, t, dt, w, gk, C, count) {
    const b = BANDS[bi], arr = flakes[bi], s = t / 1000, fall = C.fall, sway = 1 + gk * .6;
    const n = Math.min(arr.length, count);
    const spr = bi === 0 ? SPR.far : bi === 1 ? SPR.mid : SPR.near;
    for (let i = 0; i < n; i++) {
      const f = arr[i];
      if (dt) {
        f.y += f.v * dt * fall;
        // the air turns in slow eddies, the same for neighbours (a coherent drift, not each flake on its own)
        const eddy = 15 * Math.sin(f.y * .0031 + s * .33) + 9 * Math.sin(f.x * .0019 - s * .21 + 1.3);
        f.x += (w + eddy) * b.wind * dt;
        f.rot += f.vr * dt;
        if (f.y > f.land) { Object.assign(f, newFlake(bi, false)); continue; }
        if (f.x < -80) f.x += PW + 160; else if (f.x > PW + 80) f.x -= PW + 160;
      }
      const x = f.x + f.sw * sway * (Math.sin(s * f.sf + f.ph) + .45 * Math.sin(s * f.sf * 2.3 + f.ph2));
      const a = f.a * (b.fade ? clamp((f.land - f.y) / b.fade, 0, 1) : 1);
      if (a < .02) continue;
      if (bi === 2) {          // the near ones: soft, out of focus, tumbling a little
        ctx.globalAlpha = a;
        const sc = ctx === g ? scale : far.scale, c = Math.cos(f.rot) * sc, sn = Math.sin(f.rot) * sc;
        ctx.setTransform(c, sn, -sn, c, x * sc, f.y * sc);
        ctx.drawImage(spr[f.shape % spr.length], -f.r, -f.r, f.r * 2, f.r * 2);
      } else {                 // the small ones: a dot (the middle band's in a soft rim), batched by opacity: a few fills
        const q = Math.min(NQ - 1, Math.floor(a * NQ)), r = f.r * (bi === 0 ? .72 : .58);
        const pc = PC[q];
        pc.moveTo(x + r, f.y); pc.arc(x, f.y, r, 0, 6.2832);
        if (bi === 1) { const ph = PH_[q]; ph.moveTo(x + f.r, f.y); ph.arc(x, f.y, f.r, 0, 6.2832); }
      }
    }
    if (bi === 2) { ctx.setTransform(ctx === g ? scale : far.scale, 0, 0, ctx === g ? scale : far.scale, 0, 0); return; }
    ctx.fillStyle = "#fff";
    for (let q = 0; q < NQ; q++) {
      const a = (q + .5) / NQ;
      if (bi === 1) { ctx.globalAlpha = a * .32; ctx.fill(PH_[q]); PH_[q] = new Path2D(); }
      ctx.globalAlpha = a; ctx.fill(PC[q]); PC[q] = new Path2D();
    }
  }
  const NQ = 5, PC = [], PH_ = [];
  for (let q = 0; q < NQ; q++) { PC.push(new Path2D()); PH_.push(new Path2D()); }

  // ---------------------------------------------------------------- the canvases layers.js lends us
  const far = { cv: null, g: null, scale: 1, mask: null };     // the far band, behind the near things (masked)
  const glow = { cv: null, g: null, scale: 1, box: null };     // the lights, screened over the plate
  let L = null;                                                  // the light maps: { img, sprites, fire, lamps, ... }
  let CH = null;                                                 // the chimney (layers.json): { flue: [x, y] }

  function own({ clouds: c, windows, lights, chimney, snow, slots } = {}) {
    layered = !!c;
    if (Array.isArray(windows)) WINDOWS = windows;
    if (chimney && chimney.flue) CH = chimney;
    if (slots && slots.far && !MOB && snow && snow.mask && !far.cv) {
      far.cv = document.createElement("canvas");
      const m = `url("${LB + snow.mask}")`;
      Object.assign(far.cv.style, { position: "absolute", left: "0", top: "0", width: "100%", height: "100%", display: "block",
        maskImage: m, webkitMaskImage: m, maskSize: "100% 100%", webkitMaskSize: "100% 100%", maskRepeat: "no-repeat", webkitMaskRepeat: "no-repeat" });
      slots.far.appendChild(far.cv);
      far.g = far.cv.getContext("2d");
    }
    if (lights && lights.sprites && !L) {
      const img = new Image();
      img.decoding = "async";
      img.src = LB + lights.src;
      L = { img, sprites: lights.sprites.map(s => Object.assign({}, s)) };
      const by = {};
      for (const s of L.sprites) by[s.name] = s;
      for (const s of L.sprites) if (s.of) s.base = by[s.of];
      L.glints = L.sprites.filter(s => s.kind === "glass").map(s => ({ s, sheen: L.sprites.find(q => q.of === s.name && q.kind === "sheen"), next: rand(2500, 7000), t0: -1e9 }));
      L.bulbs = L.sprites.filter(s => s.kind === "bulb").length;
      if (slots && slots.glow && !MOB) {
        // one box round every light map (the canvas covers only that much of the plate)
        let x0 = PW, y0 = PH, x1 = 0, y1 = 0;
        for (const s of L.sprites) { const [x, y, w, h] = s.rect; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h); }
        x0 = Math.max(0, Math.floor(x0 - 40)); y0 = Math.max(0, Math.floor(y0 - 40)); x1 = Math.min(PW, Math.ceil(x1 + 40)); y1 = Math.min(PH, Math.ceil(y1 + 40));
        glow.box = [x0, y0, x1 - x0, y1 - y0];
        glow.cv = document.createElement("canvas");
        const pc = (v, of) => (v / of * 100).toFixed(3) + "%";
        Object.assign(glow.cv.style, { position: "absolute", display: "block", left: pc(x0, PW), top: pc(y0, PH), width: pc(x1 - x0, PW), height: pc(y1 - y0, PH),
          mixBlendMode: "screen" });
        slots.glow.appendChild(glow.cv);
        glow.g = glow.cv.getContext("2d");
      }
      img.addEventListener("load", () => { if (RM) draw(performance.now(), 0); }, { once: true });
    }
    layout();
  }

  // ---------------------------------------------------------------- the lights
  // How alive each light is now, 0..1.
  // the hearth: one fire behind every pane - a slow roll, a quicker lick, a crackle now and then
  function fireAt(s) {
    let v = .5 + .26 * (vnoise(s * .9, 1) - .5) * 2 + .16 * (vnoise(s * 3.1, 2) - .5) * 2 + .08 * (vnoise(s * 8.3, 3) - .5) * 2;
    const c = vnoise(s * 2.2, 9);
    if (c > .86) v += (c - .86) * 2.2;                        // a log catches
    return clamp(v, 0, 1);
  }
  // a lantern: steadier, with a fast small flutter and now and then a gutter
  function lampAt(s, i) {
    let v = .62 + .14 * (vnoise(s * 5.3, 20 + i) - .5) * 2 + .08 * (vnoise(s * 13.7, 30 + i) - .5) * 2;
    const gutter = vnoise(s * .31, 40 + i);
    if (gutter > .82) v -= (gutter - .82) * 3.2 * (.6 + .4 * vnoise(s * 19, 50 + i));
    return clamp(v, 0, 1);
  }
  // the neon: a steady hum, and every so often a stutter (a tired transformer): a burst of drop-outs, then back
  let neonEp = null, neonNext = 6000;
  function neonAt(t) {
    const s = t / 1000;
    let v = .78 + .06 * Math.sin(s * 2.2) + .05 * (vnoise(s * 23, 60) - .5);
    if (!RM && !neonEp && t > neonNext) {
      const steps = [], n = 3 + Math.floor(Math.random() * 7);
      for (let k = 0; k < n; k++) steps.push([Math.random() < .3 ? rand(.25, .5) : rand(0, .12), rand(30, 110)], [rand(.75, 1), rand(30, 160)]);
      if (Math.random() < .3) steps.push([0, rand(350, 900)], [.5, 60], [0, 80]);
      neonEp = { t0: t, steps, ms: steps.reduce((a, q) => a + q[1], 0) };
      neonNext = t + rand(11000, 26000);
    }
    if (neonEp) {
      let u = t - neonEp.t0;
      if (u >= neonEp.ms) neonEp = null;
      else for (const [lv, ms] of neonEp.steps) { if (u < ms) { v *= lv; break; } u -= ms; }
    }
    return clamp(v, 0, 1);
  }
  // the string lights take turns: a chase running along the wire, a scatter of twinkles, all of them breathing
  const BULB_MODES = ["chase", "twinkle", "breathe", "twinkle"];
  let bulbMode = 0, bulbSince = 0;
  function bulbAt(s, i, n) {
    const one = (m) => {
      if (m === "chase") { const u = ((s * .32 - i / 6) % 1 + 1) % 1; return .15 + .85 * (u < .4 ? Math.sin(Math.PI * u / .4) ** 2 : 0); }
      if (m === "twinkle") { const v = vnoise(s * 1.1 + i * 3.7, 70 + i); return .2 + .8 * clamp((v - .35) / .65, 0, 1) ** 1.6; }
      return .35 + .4 * (.5 + .5 * Math.sin(s * 1.05 + i * .12));
    };
    const cur = BULB_MODES[bulbMode], prev = BULB_MODES[(bulbMode + BULB_MODES.length - 1) % BULB_MODES.length];
    const k = clamp((s - bulbSince) / 1.6, 0, 1);
    return k >= 1 ? one(cur) : one(prev) * (1 - k) + one(cur) * k;
  }
  // a glint on a bottle: the glass brightens and a star flashes on its highlight, then dies
  const GLINT_MS = 760;

  function star(ctx, x, y, R, rot, a) {
    ctx.save();
    ctx.globalAlpha = a; ctx.fillStyle = "#fffbea";
    ctx.translate(x, y); ctx.rotate(rot);
    for (const [r, k] of [[R, .11], [R * .55, .16]]) {
      ctx.beginPath();
      ctx.moveTo(0, -r); ctx.lineTo(r * k, -r * k); ctx.lineTo(r, 0); ctx.lineTo(r * k, r * k);
      ctx.lineTo(0, r); ctx.lineTo(-r * k, r * k); ctx.lineTo(-r, 0); ctx.lineTo(-r * k, -r * k); ctx.closePath(); ctx.fill();
      ctx.rotate(Math.PI / 4);
    }
    ctx.restore();
  }

  function lightLevel(sp, t, s, lv) {
    const k = sp.base || sp;                                    // a bloom lives as its light does
    switch (k.kind) {
      case "fire": {
        const off = (k.name.charCodeAt(4) || 0) % 7 * .045;     // each pane sees the fire a moment apart
        const f = fireAt(s - off) * (k.gain || 1);
        return sp.kind === "bloom" ? .2 + .55 * f : .1 + .5 * f;
      }
      case "lamp": { const f = lampAt(s, k.group === "lamp1" ? 1 : 0); return sp.kind === "bloom" ? .3 + .6 * f : .22 + .5 * f; }
      case "neon": return sp.kind === "bloom" ? .55 * lv.neon : .45 * lv.neon;
      case "bulb": { const f = bulbAt(s, k.seq, L.bulbs); return sp.kind === "bloom" ? .75 * f : .62 * f; }
      default: return 0;
    }
  }

  function drawLights(t, ctx, sc, ox, oy, cheap) {
    if (!L || !ok(L.img)) return;
    const s = t / 1000, img = L.img;
    if (!RM && s - bulbSince > 17) { bulbMode = (bulbMode + 1) % BULB_MODES.length; bulbSince = s; }
    const lv = { neon: neonAt(t) };
    ctx.setTransform(sc, 0, 0, sc, -ox * sc, -oy * sc);
    for (const sp of L.sprites) {
      if (sp.kind === "glass" || sp.kind === "sheen") continue;
      if (cheap && (sp.kind === "bloom" || sp.kind === "neon")) continue;   // a phone: the lit shapes themselves only
      let a = lightLevel(sp, t, s, lv);
      if (cheap) a *= .55;
      if (a < .01) continue;
      const [ax, ay, aw, ah] = sp.at, [x, y, w, h] = sp.rect;
      ctx.globalAlpha = Math.min(1, a);
      ctx.drawImage(img, ax, ay, aw, ah, x, y, w, h);
    }
    if (!cheap) for (const gl of L.glints) {
      if (!RM && t > gl.next) { gl.t0 = t; gl.next = t + rand(4200, 10500); gl.k = Math.floor(Math.random() * gl.s.stars.length); }
      const u = (t - gl.t0) / GLINT_MS;
      if (u < 0 || u >= 1) continue;
      const e = Math.sin(Math.PI * u) ** 2;
      if (gl.sheen) { const [ax, ay, aw, ah] = gl.sheen.at, [x, y, w, h] = gl.sheen.rect; ctx.globalAlpha = .22 * e; ctx.drawImage(img, ax, ay, aw, ah, x, y, w, h); }
      { const [ax, ay, aw, ah] = gl.s.at, [x, y, w, h] = gl.s.rect; ctx.globalAlpha = .9 * e; ctx.drawImage(img, ax, ay, aw, ah, x, y, w, h); }
      const [sx, sy] = gl.s.stars[gl.k || 0];
      star(ctx, sx, sy, 46 * Math.sin(Math.PI * u), u * .7, Math.min(1, e * 1.3));
    }
    ctx.globalAlpha = 1;
  }

  // embers: now and then a spark or two out of the flue, rising on the heat, drifting with the smoke, dying
  const embers = [];
  let nextEmber = 3000;
  function drawEmbers(t, dt, w) {
    if (!CH || RM || MOB) return;
    const [fx, fy] = CH.flue;
    if (t > nextEmber) {
      for (let i = 0, n = Math.random() < .3 ? 2 + Math.floor(Math.random() * 2) : 1; i < n; i++)
        embers.push({ x: fx + rand(-26, 26), y: fy + rand(-4, 2), vx: rand(-8, 22), vy: -rand(70, 130), t0: t + i * rand(60, 220), life: rand(1300, 2600), r: rand(2.2, 3.6), ph: rand(0, 6.28) });
      nextEmber = t + rand(900, 3400);
    }
    g.save();
    for (let i = embers.length - 1; i >= 0; i--) {
      const e = embers[i], u = (t - e.t0) / e.life;
      if (u >= 1) { embers.splice(i, 1); continue; }
      if (u < 0) continue;
      e.vy *= 1 - .45 * dt;                                     // the heat lets go of it
      e.x += (e.vx + w * .25 + 26 * Math.sin((t - e.t0) / 190 + e.ph)) * dt; e.y += e.vy * dt;
      const a = Math.min(1, u / .06) * (u > .55 ? (1 - u) / .45 : 1);
      const hot = 1 - u;                                        // yellow-white, then orange, then a dull red
      g.globalAlpha = a * .35; g.fillStyle = `rgb(255, ${Math.round(110 + 90 * hot)}, ${Math.round(40 + 40 * hot)})`;
      g.beginPath(); g.arc(e.x, e.y, e.r * 2.4, 0, 6.2832); g.fill();
      g.globalAlpha = a; g.fillStyle = `rgb(255, ${Math.round(150 + 100 * hot)}, ${Math.round(70 + 120 * hot)})`;
      g.beginPath(); g.arc(e.x, e.y, e.r * (.6 + .4 * hot), 0, 6.2832); g.fill();
    }
    g.restore();
  }

  // ---------------------------------------------------------------- drawing
  function sprite(im, x, y, h, { flip = false, alpha = 1, anchorY = .5, src = null, stretch = 1 } = {}) {
    if (!ok(im)) return;
    const [sx, sy, sw, sh] = src || [0, 0, im.naturalWidth || im.width, im.naturalHeight || im.height];
    const w = h * sw / sh * stretch;
    g.save();
    g.globalAlpha = alpha;
    g.translate(x, y);
    if (flip) g.scale(-1, 1);
    g.drawImage(im, sx, sy, sw, sh, -w / 2, -h * anchorY, w, h);
    g.restore();
  }

  let farDirty = false, glowDirty = false, fc = 0, farDt = 0;
  // The two side canvases (the lights, the far band) are each drawn at 15 fps, on alternate ticks, and not in the
  // tick itself: on the next animation frame in between (a 60 Hz screen has one, a 120 Hz screen three), so no single
  // frame carries the scene, the lights and the far snow at once. A job still waiting at the next tick runs first.
  let job = null;
  function glowJob(t) {
    const gg = glow.g;
    gg.setTransform(1, 0, 0, 1, 0, 0); gg.clearRect(0, 0, glow.cv.width, glow.cv.height);
    drawLights(t, gg, glow.scale, glow.box[0], glow.box[1], false);
    glowDirty = true;
  }
  function farJob(t, w, gk, C, n) {
    far.g.setTransform(1, 0, 0, 1, 0, 0); far.g.clearRect(0, 0, far.cv.width, far.cv.height);
    far.g.setTransform(far.scale, 0, 0, far.scale, 0, 0);
    snowBand(far.g, 0, t, farDt, w, gk, C, n);
    far.g.globalAlpha = 1;
    farDirty = true; farDt = 0;
  }
  function runJob(t) {
    const j = job; job = null;
    if (j.far) farJob(t, j.w, j.gk, j.C, j.n); else glowJob(t);
  }
  function draw(t, dt) {
    if (RM) { t = 24000; dt = 0; }       // reduced motion: one still frame, the same however often it is redrawn
    if (job) runJob(t);
    g.setTransform(scale, 0, 0, scale, 0, 0);
    g.clearRect(0, 0, PW, PH);
    const base = mode === "normal", C = SKYCFG[mode] || SKYCFG.normal, s = t / 1000;

    // ---- the night: the northern lights, stars, the moon (under the clouds)
    if (mode === "midnight") {
      g.save();
      g.globalCompositeOperation = "lighter";
      const tex = aurora(), W = 30;
      for (const r of RIBBONS) {
        const breath = .72 + .28 * Math.sin(s * .13 + r.p);
        for (let x = -W; x < PW; x += W) {
          const u = x / PW;
          const y = PH * (r.y + r.a1 * Math.sin(u * r.k1 * 6.2832 + s * r.w1 + r.p) + r.a2 * Math.sin(u * r.k2 * 6.2832 - s * r.w2));
          const h = PH * r.h * (.68 + .32 * Math.sin(u * 9 + s * .23 + r.p));
          const ray = (.5 + .5 * Math.sin(u * 46 + s * 1.25 + r.p)) * (.55 + .45 * Math.sin(u * 15 - s * .7 + r.p * 2));
          const edge = Math.min(1, u * 9, (1 - u) * 9) * Math.max(.12, Math.min(1, (Math.abs(u - .731) - .035) * 14));   // thin at the sides; behind the moon, not across it
          g.globalAlpha = Math.max(0, r.gain * breath * (.3 + .7 * ray) * edge);
          g.drawImage(tex[r.tex], x, y - h, W + 1, h);
        }
      }
      // the moon's halo
      const mx = PW * .731, my = PH * .097, mr = PW * .085;
      const gr = g.createRadialGradient(mx, my, mr * .25, mx, my, mr);
      gr.addColorStop(0, `rgba(255, 250, 215, ${(.16 + .06 * Math.sin(s * .7)).toFixed(3)})`); gr.addColorStop(1, "rgba(255, 250, 215, 0)");
      g.globalAlpha = 1; g.fillStyle = gr; g.fillRect(mx - mr, my - mr, mr * 2, mr * 2);
      // stars that twinkle
      g.fillStyle = "#fff";
      for (const st of stars) {
        const a = Math.max(0, Math.sin(s * st.sp + st.ph)) ** 3;
        if (a < .03) continue;
        g.globalAlpha = a * .9;
        g.fillRect(st.x - st.r, st.y - 1.2, st.r * 2, 2.4); g.fillRect(st.x - 1.2, st.y - st.r, 2.4, st.r * 2);
      }
      // a shooting star
      if (!RM && !shoot && t > nextShoot) { shoot = { t0: t, x: rand(.15, .8) * PW, y: rand(.02, .12) * PH, dir: Math.random() < .5 ? -1 : 1 }; nextShoot = t + rand(6000, 15000); }
      if (shoot) {
        const u = (t - shoot.t0) / 620;
        if (u >= 1) shoot = null;
        else {
          const hx = shoot.x + shoot.dir * u * 1300, hy = shoot.y + u * 420, tail = 320 * Math.sin(Math.PI * u);
          const lg = g.createLinearGradient(hx, hy, hx - shoot.dir * tail, hy - tail * .32);
          lg.addColorStop(0, "rgba(255, 255, 255, .95)"); lg.addColorStop(1, "rgba(255, 255, 255, 0)");
          g.globalAlpha = 1; g.strokeStyle = lg; g.lineWidth = 6; g.lineCap = "round";
          g.beginPath(); g.moveTo(hx, hy); g.lineTo(hx - shoot.dir * tail, hy - tail * .32); g.stroke();
        }
      }
      g.restore();
    }

    // ---- the storm: the sky lit by its lightning (under the clouds, so they stand dark against it)
    let lit = 0;
    if (mode === "nitro") {
      if (!RM && t > nextBolt) { bolt(t); nextBolt = t + (Math.random() < .28 ? rand(160, 320) : rand(2200, 6200)); }
      for (let i = bolts.length - 1; i >= 0; i--) {
        const b = bolts[i], u = (t - b.t0) / b.life;
        if (u >= 1) { bolts.splice(i, 1); continue; }
        b.now = u < .2 ? 1 : u < .33 ? .14 : u < .55 ? .82 : Math.max(0, (1 - u) / .45) * .8;   // a flash, a dip, a second, gone
        lit = Math.max(lit, b.now);
      }
      if (lit > 0) {
        g.save(); g.globalCompositeOperation = "lighter";
        const gr = g.createLinearGradient(0, 0, 0, PH * .4);
        gr.addColorStop(0, `rgba(255, 236, 190, ${(.3 * lit).toFixed(3)})`); gr.addColorStop(1, "rgba(255, 236, 190, 0)");
        g.fillStyle = gr; g.fillRect(0, 0, PW, PH * .4);
        g.fillStyle = `rgba(255, 255, 255, ${(.05 * lit).toFixed(3)})`; g.fillRect(0, 0, PW, PH);
        g.restore();
      }
    } else if (bolts.length) bolts.length = 0;

    // ---- clouds, always crossing (on the layered base scene they are the plate's own, under layers.js)
    const cloud = tinted("cloud", C.tint);
    if (!(layered && base) && cloud) {
      for (const c of clouds) {
        c.x += c.v * C.speed * dt;
        if (c.x > PW + 520) Object.assign(c, newCloud(false));
        sprite(cloud, c.x, c.y, 200 * c.k, { alpha: C.alpha * (c.far ? .6 : 1), flip: c.flip });
      }
    }

    // ---- the storm's lightning itself, over the clouds it comes out of
    if (lit > 0) {
      g.save(); g.globalCompositeOperation = "lighter"; g.lineJoin = "round"; g.lineCap = "round";
      for (const b of bolts) {
        if (!b.now) continue;
        for (const [wd, al, col] of [[34, .13, "#B88CFF"], [13, .4, "#FFE9A8"], [5, 1, "#FFFBE6"]]) {
          g.globalAlpha = al * b.now; g.strokeStyle = col;
          b.lines.forEach((pts, li) => {
            g.lineWidth = wd * (li ? .55 : 1);
            g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
            for (let k = 1; k < pts.length; k++) g.lineTo(pts[k][0], pts[k][1]);
            g.stroke();
          });
        }
      }
      g.restore();
    }

    // ---- the blizzard's fog rolling along the far ridge; the slide's powder boiling up
    const white = pic("cloud");
    if (mode === "zombie") for (const f of fog) {
      f.x += f.v * dt;
      if (f.x > PW + f.w) { f.x = -f.w; f.y = rand(PH * .2, PH * .31); }
      sprite(mist(), f.x, f.y, f.w * .3, { alpha: f.a * 2.2 });
    }
    if (mode === "nitro") {
      if (!RM && t > nextDust) { dust.push({ t0: t, x: rand(.47, .8) * PW, y: rand(.3, .43) * PH, vx: rand(-110, -30), vy: rand(-70, -20), life: rand(1800, 3000), k: rand(.6, 1.3), flip: Math.random() < .5 }); nextDust = t + rand(150, 320); }
      for (let i = dust.length - 1; i >= 0; i--) {
        const d = dust[i], u = (t - d.t0) / d.life;
        if (u >= 1) { dust.splice(i, 1); continue; }
        sprite(white, d.x + d.vx * u * d.life / 1000, d.y + d.vy * u * d.life / 1000, (70 + 170 * u) * d.k, { alpha: .5 * Math.sin(Math.PI * u), flip: d.flip });
      }
    } else if (dust.length) dust.length = 0;

    // ---- the cabin's lights (the base plate's): screened over it in layers.js's stack; on a phone, plain opacity here
    fc++;
    if (base && L) {
      if (glow.g) {
        // (15 fps: a flicker needs no more, and this canvas keeps its last frame in between)
        if (!dt) glowJob(t);
        else if (!(fc & 1)) job = { far: false };
      } else if (MOB || !glow.cv) {
        drawLights(t, g, scale, 0, 0, true);
        g.setTransform(scale, 0, 0, scale, 0, 0);
      }
    } else if (glowDirty && glow.g) { glow.g.setTransform(1, 0, 0, 1, 0, 0); glow.g.clearRect(0, 0, glow.cv.width, glow.cv.height); glowDirty = false; }

    if (base) {
      // the windows' old glow - only where there are no light maps (High Peaks' plate)
      if (!L) {
        g.save();
        g.globalCompositeOperation = "lighter";
        WINDOWS.forEach(([x, y, w, h], i) => {
          const a = .1 + .06 * Math.sin(t / 900 + i * 1.7) + (Math.random() < .015 ? .08 : 0);
          const gr = g.createRadialGradient(x, y, 10, x, y, Math.max(w, h) * .75);
          gr.addColorStop(0, `rgba(255, 210, 110, ${a.toFixed(3)})`);
          gr.addColorStop(1, "rgba(255, 180, 60, 0)");
          g.fillStyle = gr;
          g.fillRect(x - w, y - h * 1.2, w * 2, h * 2.4);
        });
        g.restore();
      }

      // a few birds, high up, now and then
      if (!RM && t > nextBirds) {
        const dir = Math.random() < .5 ? -1 : 1, y0 = rand(.05, .17) * PH, n = 3 + Math.floor(Math.random() * 3), v = rand(170, 250);
        for (let i = 0; i < n; i++) birds.push({ x: (dir > 0 ? -80 : PW + 80) - dir * i * rand(70, 120), y: y0 + rand(-45, 45) + i * 18, v: dir * v, r: rand(13, 20), ph: rand(0, 6.28), sp: rand(9, 12) });
        nextBirds = t + rand(14000, 30000);
      }
      g.save(); g.strokeStyle = "#1B2A4A"; g.lineCap = "round"; g.lineJoin = "round"; g.globalAlpha = .85;
      for (let i = birds.length - 1; i >= 0; i--) {
        const b = birds[i];
        b.x += b.v * dt;
        if (b.x < -200 || b.x > PW + 200) { birds.splice(i, 1); continue; }
        const flap = Math.sin(s * b.sp + b.ph) * b.r * .7, y = b.y + Math.sin(s * 1.3 + b.ph) * 10;
        g.lineWidth = b.r * .32;
        g.beginPath(); g.moveTo(b.x - b.r * 1.5, y - flap); g.quadraticCurveTo(b.x - b.r * .6, y - flap * .2 - b.r * .25, b.x, y);
        g.quadraticCurveTo(b.x + b.r * .6, y - flap * .2 - b.r * .25, b.x + b.r * 1.5, y - flap); g.stroke();
      }
      g.restore();
    } else if (birds.length) birds.length = 0;

    // ---- snow, in depth
    const [w, gk] = wind(t, C);
    const heavy = mode === "zombie" ? 1 : mode === "nitro" ? .8 : mode === "stash" ? .62 : .55;   // calm in the base game; a blizzard in FRESH POWDER
    const count = bi => Math.round(BANDS[bi].n * heavy);
    // the far band: behind the near things (layers.js's masked canvas) on the base plate; on a bonus plate, here
    if (far.g && base) {
      // (15 fps, on the ticks the lights skip: these flakes cross a pixel or so a step, and the canvas keeps its
      // last frame in between)
      farDt += dt;
      if (!dt) farJob(t, w, gk, C, count(0));
      else if (fc & 1) job = { far: true, w, gk, C, n: count(0) };
    } else {
      if (farDirty && far.g) { far.g.setTransform(1, 0, 0, 1, 0, 0); far.g.clearRect(0, 0, far.cv.width, far.cv.height); farDirty = false; }
      snowBand(g, 0, t, dt, w, gk, C, count(0));
    }
    // spindrift, low along the ground
    if (drift.length) {
      const spr = SPR.mid[0];
      for (let i = drift.length - 1; i >= 0; i--) {
        const p = drift[i], u = (t - p.t0) / p.ms;
        if (u >= 1) { drift.splice(i, 1); continue; }
        if (u < 0) continue;
        const x = p.x0 + p.v * u * p.ms / 1000, y = p.y - Math.sin(u * Math.PI) * p.lift + Math.sin(u * 7 + p.ph) * 12;
        g.globalAlpha = .6 * Math.sin(Math.PI * u);
        g.drawImage(spr, x - p.r, y - p.r, p.r * 2, p.r * 2);
      }
    }
    snowBand(g, 1, t, dt, w, gk, C, count(1));
    if (base) drawEmbers(t, dt, w);
    snowBand(g, 2, t, dt, w, gk, C, count(2));
    g.globalAlpha = 1;
  }

  function step(t) {
    raf = 0;
    if (!live) return;
    const dt = Math.min(.1, (t - (last || t)) / 1000);
    if (t - last >= 30 || !last) { draw(t, dt); last = t; }   // ~30 fps is plenty for scenery
    else if (job) runJob(t);                                    // a side canvas, on a frame of its own
    raf = requestAnimationFrame(step);
  }
  function kick() { if (!raf && live && !RM) raf = requestAnimationFrame(step); }

  function start(h) {
    if (root || !h) return;
    host = h;
    root = document.createElement("div");
    root.id = "skyfx";
    root.setAttribute("aria-hidden", "true");
    Object.assign(root.style, { position: "absolute", pointerEvents: "none", zIndex: "5" });
    cv = document.createElement("canvas");
    Object.assign(cv.style, { width: "100%", height: "100%", display: "block" });
    root.appendChild(cv);
    host.appendChild(root);
    g = cv.getContext("2d");
    pic("cloud");
    sprites();
    for (let i = 0; i < 8; i++) clouds.push(newCloud(true));
    for (let i = 0; i < 44; i++) stars.push({ x: rand(0, PW), y: rand(10, PH * .24), r: rand(5, 13), sp: rand(.8, 2.6), ph: rand(0, 6.28) });
    for (let i = 0; i < 4; i++) fog.push({ x: rand(-800, PW), y: rand(PH * .2, PH * .31), w: rand(1300, 2100), v: rand(55, 110), a: rand(.16, .28) });
    seedSnow();
    layout();
    if (typeof ResizeObserver === "function") new ResizeObserver(layout).observe(host);
    document.addEventListener("visibilitychange", () => { live = !document.hidden; last = 0; kick(); });
    if (RM) { Object.values(pics).forEach(im => im.addEventListener("load", () => draw(performance.now(), 0), { once: true })); }
    kick();
  }

  function scene(name) {
    mode = Object.prototype.hasOwnProperty.call(SKYCFG, name) ? name : "normal";   // (a bonus plate: zombie, midnight, nitro, stash)
    if (root) root.parentElement === host && host.appendChild(root);   // stay over a bonus plate laid in after us
    if (mode !== "normal") embers.length = 0;
    if (RM) draw(performance.now(), 0);
  }

  window.SkyFX = { start, layout, scene, own };
})();
