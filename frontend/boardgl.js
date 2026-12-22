// The board's symbols, drawn in one WebGL canvas (perf, 2026-11-04).
//
// Every symbol used to be a 2D canvas of its own inside its cell - 49 of them, each redrawn at 30 fps and
// each its own compositor layer - and on a phone the browser spent most of every frame committing those
// layers (owner: "not running well enough for mobile devices"). Now one Pixi canvas, laid in the board
// between the multiplier values and the reels, draws them all from per-clip atlases (each clip's Blender
// frames, resized once to the size the screen shows them). The cells stay in the page exactly as they
// were - every drop, tumble, burst, pop, spotlight and camera move is still the same CSS on the same
// elements, firing the same events the game waits on - they simply hold no picture any more: this canvas
// reads where each cell is (its layout, plus its animated transform and opacity while it is moving) and
// draws the symbol there. A resting board reads nothing and only redraws when an idle steps a frame.
// What a cell still shows itself (a Multi's value on its brick, the flat icons of the first seconds or of
// reduced motion) stays in the cell, over this canvas, as before.
//
//   BoardGL.init()                     -> Promise<boolean>   (false: the 2D path carries on)
//   BoardGL.atlas(id, clip, url, k)    -> Promise<{ frames }>
//   BoardGL.touch()                    the board needs drawing
(function () {
  "use strict";
  const PAD = 72;        // css px the canvas reaches past the board: the reels clip 60 px out at the sides; pops and bursts swell past the edge
  const MAX_RES = 2;     // device px per css px at most (a 3x phone draws its board at 2x: a third of the pixels to fill)
  const TOP_CLIP = { spinning: 0, tumbling: 24 }, SIDE_CLIP = 60;
  const FIT = typeof SYM_FIT === "number" ? SYM_FIT : .92;   // a symbol's share of its tile (index.html SYM_FIT)   // the reels' clip-paths (.reel.spinning / .reel.tumbling)

  let app = null, board = null, root = null, tried = null, MM = null;   // MM: a cell's place while it is being set (one for all of them)
  let dirty = true, geoDirty = true, res = 1, W = 0, H = 0;
  // A safety net (owner, 2026-11-17: "the symbols can be invisable sometimes ... it just happened to me like 5 times"):
  // a cell is only re-read while it animates or when its class changes, so a missed animation event could leave it
  // drawn from a stale opacity or place - a column of icons gone. Every SWEEP_MS each resting cell is read again in
  // full, and the board redrawn only if something it shows actually changed.
  const SWEEP_MS = 250;
  let lastSweep = 0, part4 = 0;   // (a quarter of the board at a time)
  const seen = c => `${c.op}|${c.ico}|${c.z}|${c.smop}|${c.m ? [c.m.a, c.m.b, c.m.c, c.m.d, c.m.e, c.m.f].join() : ""}`;
  const C = [];          // C[r][y]: per cell { cell, box, cont, spr, sm, cls, m, op, z, act, reread, at }
  const R = [];          // per reel { el, x, y, w, h, clip, cont, mask }
  const smearTex = new Map();
  const id3 = () => new DOMMatrix();

  function resolution() {
    const fit = board && board.offsetWidth ? board.getBoundingClientRect().width / board.offsetWidth : 1;
    return Math.max(.5, Math.min(MAX_RES, window.devicePixelRatio || 1) * (fit > 0 ? fit : 1));
  }

  async function init() {
    if (tried) return tried;
    tried = (async () => {
      if (/[?&]boardgl=0\b/.test(location.search) || typeof PIXI === "undefined") return false;
      board = document.getElementById("board");
      if (!board) return false;
      try {
        app = new PIXI.Application();
        await app.init({ backgroundAlpha: 0, antialias: false, autoDensity: true, resolution: resolution(), width: 4, height: 4, preference: "webgl" });
      } catch (e) { console.warn("board canvas unavailable:", e.message); app = null; return false; }
      MM = new PIXI.Matrix();
      app.ticker.remove(app.render, app);
      app.ticker.stop();   // the board runs its own frame loop (below): nothing of ours rides Pixi's ticker
      app.canvas.addEventListener("webglcontextlost", onLost, false);
      app.canvas.addEventListener("webglcontextrestored", onRestored, false);
      app.canvas.className = "boardgl";
      app.canvas.setAttribute("aria-hidden", "true");
      const ml = document.getElementById("multLayer");
      board.insertBefore(app.canvas, ml ? ml.nextSibling : board.firstChild);
      root = new PIXI.Container();
      root.sortableChildren = true;
      app.stage.addChild(root);
      board.classList.add("gl");
      // what moves a cell: its own animations and transitions, and its icon box's (the spotlight's fade)
      // which part of the cell moves: the cell (its transform, opacity), its icon box (the spotlight's fade)
      // or its motion blur - only that part is read while it does (the Multi's value and the rest draw themselves)
      const part = (c, t) => t === c.cell ? "aCell" : t === c.cell.ico ? "aIco" : t === c.cell.smear ? "aSm" : null;
      const on = e => { const c = cellOf(e.target), k = c && part(c, e.target); if (k) { c[k]++; c.act++; c.at = performance.now(); c.reread = true; dirty = true; } };
      const off = e => { const c = cellOf(e.target), k = c && part(c, e.target); if (k) { c[k] = Math.max(0, c[k] - 1); c.act = Math.max(0, c.act - 1); c.reread = true; dirty = true; } };
      for (const t of ["animationstart", "transitionrun"]) board.addEventListener(t, on, true);
      for (const t of ["animationend", "animationcancel", "transitionend", "transitioncancel"]) board.addEventListener(t, off, true);
      addEventListener("resize", () => { geoDirty = true; });
      if (typeof ResizeObserver === "function") new ResizeObserver(() => { geoDirty = true; }).observe(board);
      // Its own frame loop, not Pixi's ticker (bug, 2026-11-17): with maxFPS set, the ticker could stall from the
      // start and never call tick - no layout, no cells, a board of empty tiles ("the symbols dont load correctly",
      // "the symbols can be invisable sometimes"). One requestAnimationFrame callback a frame (frameloop.js: about sixty a
      // second on any screen), and an error in one frame never stops the next.
      const loop = () => {
        requestAnimationFrame(loop);
        try { tick(); } catch (e) { console.warn("board canvas frame:", e); }
      };
      requestAnimationFrame(loop);
      document.addEventListener("visibilitychange", () => { dirty = true; geoDirty = true; });
      BoardGL.on = true;
      return true;
    })().then(ok => { BoardGL.on = ok; smear(); return ok; });
    return tried;
  }

  function cellOf(t) {
    const el = t && t.closest ? t.closest(".cell") : null;
    return el && el._gl;
  }

  // ---------------------------------------------------------------- atlases
  // One clip's frames as one texture: the sheet decoded off the main thread and resized as a whole, on a
  // whole-pixel grid, to k of its size; each frame a rectangle of it. Built a couple at a time.
  // Once the texture is on the GPU its decoded pixels are let go (perf, 2026-11-09: every atlas was held
  // twice over, 100-180 MB of ImageBitmaps behind the GPU's own copy). So the texture is kept on the GPU
  // for good - never handed to Pixi's idle-texture GC, which would want those pixels to upload it again -
  // and if the GPU context is lost, every atlas is built afresh from its file (rebuild) once it is back.
  let busy = 0;
  const waiting = [];
  const slot = () => busy < 2 ? (busy++, Promise.resolve()) : new Promise(r => waiting.push(r));
  const free = () => { const n = waiting.shift(); if (n) n(); else busy--; };
  const NO_SHIFT = [0, 0];
  const built = new Set();   // every atlas handed out: { id, clip, url, k, frames, source }
  async function build(id, clip, url, k) {
    await slot();
    try {
      const m = SYMF.man.symbols[id], sh = m.sheets[SYMF.density][clip], n = m.clips[clip].frames;
      const cols = sh.cols, rows = Math.ceil(n / cols);
      const blob = await Load.blob(url);
      const sheet = await createImageBitmap(blob);
      const fw = k < 1 ? Math.max(1, Math.round(sh.w * k)) : sh.w, fh = k < 1 ? Math.max(1, Math.round(sh.h * k)) : sh.h;
      let bmp = sheet;
      if (k < 1) {
        bmp = await createImageBitmap(sheet, 0, 0, cols * sh.w, rows * sh.h, { resizeWidth: cols * fw, resizeHeight: rows * fh, resizeQuality: "high" });
        sheet.close();
      }
      const base = PIXI.Texture.from(bmp);
      base.source.scaleMode = "linear";
      base.source.autoGarbageCollect = false;
      let up = false;
      try { app.renderer.texture.initSource(base.source); up = !lost; } catch (e) { /* uploaded on first draw instead */ }
      if (up) bmp.close();   // the GPU has it
      const frames = [];
      for (let f = 0; f < n; f++) frames.push(new PIXI.Texture({ source: base.source, frame: new PIXI.Rectangle((f % cols) * fw, Math.floor(f / cols) * fh, fw, fh) }));
      return { frames, fw, fh, k, source: base.source };
    } finally { free(); }
  }
  async function atlas(id, clip, url, k) {
    const a = await build(id, clip, url, k);
    const rec = { id, clip, url, k, frames: a.frames, source: a.source };
    built.add(rec);
    return { frames: rec.frames, fw: a.fw, fh: a.fh, k };   // the same array the rebuild refills
  }
  // the GPU context gone: its textures with it. Nothing is drawn from them until each is built again.
  let lost = false;
  function onLost(e) {
    e.preventDefault();   // ask for it back
    lost = true;
    for (const r of built) { r.frames.length = 0; try { r.source.destroy(); } catch (err) { /* already gone */ } }
    dirty = true;
  }
  async function onRestored() {
    lost = false;
    for (const r of built) {
      build(r.id, r.clip, r.url, r.k).then(a => { r.source = a.source; r.frames.push(...a.frames); dirty = true; },
        err => console.warn("board atlas not rebuilt:", r.id, r.clip, err.message));
    }
  }

  // A radial glow behind a winning symbol (owner, 2026-11-12): one soft disc (white core, orange, a blue edge), made once, drawn additively
  // behind the symbol while it plays its win ("hit") clip, swelling up and fading with it.
  let glowTex = null;
  function glowTexture() {
    if (glowTex) return glowTex;
    const N = 256, cv = document.createElement("canvas");
    cv.width = cv.height = N;
    const g = cv.getContext("2d"), rg = g.createRadialGradient(N / 2, N / 2, 0, N / 2, N / 2, N / 2);
    rg.addColorStop(0, "rgba(255, 246, 236, 1)");      // white core,
    rg.addColorStop(.28, "rgba(255, 150, 50, .75)");   // orange,
    rg.addColorStop(.62, "rgba(70, 130, 255, .22)");   // a blue edge (the palette: white, orange, blue)
    rg.addColorStop(1, "rgba(50, 100, 255, 0)");
    g.fillStyle = rg; g.fillRect(0, 0, N, N);
    return (glowTex = PIXI.Texture.from(cv));
  }
  function winGlow(c, rig, b) {
    const cl = rig._gclip === "hit" && rig._m.clips.hit;
    if (!cl) { if (c.gw.visible) c.gw.visible = false; return; }
    const p = cl.frames > 1 ? rig._gf / (cl.frames - 1) : 0;
    c.gw.x = b.w / 2; c.gw.y = b.h / 2;
    c.gw.width = c.gw.height = Math.max(b.cw, b.ch) * (1.25 + .3 * Math.sin(Math.PI * p));
    c.gw.alpha = Math.sin(Math.PI * Math.min(1, p * 1.15)) * .85 * c.op * c.ico;
    c.gw.visible = true;
  }

  // FS and XFS stand out at rest (owner, 2026-11-19: "idle animations for the FS, XFS icons - we want them to glow and
  // stand out"): behind each a slowly turning burst of light rays and a soft halo in its own colour (FS gold, XFS icy
  // blue), both breathing; the coin itself breathes a touch bigger and smaller, and every few seconds a flash of light
  // passes over it. All in this canvas on the cell's own place, so it rides every drop, tumble and pop; it rests while
  // the reel is clipped (a drop in progress) and while the coin plays its win or burn. Reduced motion: a still halo.
  const SCAT = { BS: { halo: [255, 206, 60], rays: 0xFFE9A0 }, DS: { halo: [70, 196, 255], rays: 0xCFF1FF } };
  const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const haloTex = {};
  let raysTex = null, scatLive = false, lastScat = 0;
  function haloTexture(name) {
    if (haloTex[name]) return haloTex[name];
    const N = 256, cv = document.createElement("canvas"), [r, g, b] = SCAT[name].halo;
    cv.width = cv.height = N;
    const x = cv.getContext("2d"), rg = x.createRadialGradient(N / 2, N / 2, 0, N / 2, N / 2, N / 2);
    rg.addColorStop(0, `rgba(${r}, ${g}, ${b}, 1)`);
    rg.addColorStop(.38, `rgba(${r}, ${g}, ${b}, .55)`);
    rg.addColorStop(.7, `rgba(${r}, ${g}, ${b}, .14)`);
    rg.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);
    x.fillStyle = rg; x.fillRect(0, 0, N, N);
    return (haloTex[name] = PIXI.Texture.from(cv));
  }
  function raysTexture() {   // white wedges round the centre, fading out with distance (tinted per coin)
    if (raysTex) return raysTex;
    const N = 512, cv = document.createElement("canvas"), x = cv.getContext("2d"), n = 14;
    cv.width = cv.height = N;
    x.translate(N / 2, N / 2);
    x.fillStyle = "#fff";
    for (let i = 0; i < n; i++) {
      const a = i / n * Math.PI * 2, w = Math.PI / n * (i % 2 ? .38 : .62);
      x.beginPath(); x.moveTo(0, 0); x.arc(0, 0, N / 2, a - w, a + w); x.closePath(); x.fill();
    }
    x.setTransform(1, 0, 0, 1, 0, 0);
    x.globalCompositeOperation = "destination-in";
    const rg = x.createRadialGradient(N / 2, N / 2, N * .08, N / 2, N / 2, N / 2);
    rg.addColorStop(0, "rgba(255,255,255,.9)"); rg.addColorStop(.45, "rgba(255,255,255,.45)"); rg.addColorStop(1, "rgba(255,255,255,0)");
    x.fillStyle = rg; x.fillRect(0, 0, N, N);
    return (raysTex = PIXI.Texture.from(cv));
  }
  // the coin's aura this frame; returns the breathing scale for the coin itself (1 when there is none)
  function scatIdle(c, rig, b, now, rr) {
    const kind = SCAT[rig._name], clip = rig._gclip;
    const on = !!kind && (clip === "idle" || clip === "land") && !(rr && rr.clip) && c.op * c.ico > .05;
    if (!on) { if (c.ry.visible) { c.ry.visible = c.hl.visible = c.fl.visible = false; } return 1; }
    scatLive = true;
    const ph = c.order * .37, t = now / 1000, big = Math.max(b.cw, b.ch), a = c.op * c.ico;
    const breathe = RM ? 1 : 1 + .045 * Math.sin(t * 2.6 + ph);
    if (c.hl.texture !== haloTexture(rig._name)) c.hl.texture = haloTexture(rig._name);
    c.hl.x = c.ry.x = b.w / 2; c.hl.y = c.ry.y = b.h / 2;
    c.hl.width = c.hl.height = big * (RM ? 1.3 : 1.3 + .1 * Math.sin(t * 2.6 + ph));
    c.hl.alpha = a * (RM ? .6 : .55 + .25 * Math.sin(t * 2.6 + ph));
    c.hl.visible = true;
    c.ry.tint = kind.rays;
    c.ry.width = c.ry.height = big * 1.75 * breathe;
    c.ry.rotation = RM ? 0 : t * .55 + ph;
    c.ry.alpha = a * (RM ? .25 : .32 + .14 * Math.sin(t * 1.7 + ph));
    c.ry.visible = true;
    // the passing flash: a quick bright breath every ~2.8 s, each coin on its own beat
    const f = RM ? 1 : (t / 2.8 + c.order * .113) % 1;
    c.fl.alpha = f < .14 ? Math.sin(Math.PI * f / .14) * .55 * a : 0;
    c.fl.visible = c.fl.alpha > .01;
    return breathe;
  }

  function smearTexture(cell) {
    const bg = cell.smear && cell.smear.style.backgroundImage;
    const u = bg && /url\("?([^")]+)"?\)/.exec(bg);
    if (!u) return null;
    let t = smearTex.get(u[1]);
    if (t === undefined) {
      smearTex.set(u[1], null);
      const im = new Image();
      im.onload = () => { smearTex.set(u[1], PIXI.Texture.from(im)); dirty = true; };
      im.src = u[1];
      return null;
    }
    return t;
  }
  // (index.html makeSmears) a streak just made and decoded: onto the graphics card now, one at a time while nothing falls - eleven
  // of them used to be opened and sent there in the middle of the first drop
  const smears = [];
  function smear(url, im) {
    if (url) smears.push([url, im]);
    if (!app || !BoardGL.on || !smears.length) return;
    const [u, pic] = smears.shift(), t = PIXI.Texture.from(pic);
    t.source.autoGarbageCollect = false;
    try { app.renderer.texture.initSource(t.source); } catch (e) { /* on its first draw */ }
    smearTex.set(u, t); dirty = true;
    if (smears.length) setTimeout(smear, 40);
  }

  // ---------------------------------------------------------------- layout
  // where each cell and reel sits inside the board (offsets walked up to it, like cellCentre: #app is
  // scaled to fit, so a rect would not be a layout length)
  function offsetIn(el) {
    let x = 0, y = 0, e = el;
    while (e && e !== board) {
      x += e.offsetLeft; y += e.offsetTop;
      e = e.offsetParent;
      if (e && e !== board) { x += e.clientLeft; y += e.clientTop; }
    }
    return { x, y };
  }
  // A layout that cannot run yet (the board hidden or not built: offsetWidth 0, no cells) is retried every frame.
  // (bug, 2026-11-17: it used to mark itself done before that check, so a board laid out a moment after the
  // canvas came up - the first play, a replay - never had its cells registered and drew no symbols at all,
  // or a column short: "the symbols can be invisable sometimes", "the symbols dont load correctly")
  const cellsMissing = () => C.length < cellEls.length || cellEls.some((col, r) => !C[r] || C[r].length < col.length);
  function layout() {
    if (!board.offsetWidth || !cellEls.length || cellEls.some(col => !col.length)) return;   // geoDirty stays: next frame
    geoDirty = false;
    W = board.offsetWidth + 2 * PAD; H = board.offsetHeight + 2 * PAD;
    const r2 = resolution();
    if (r2 !== res || app.renderer.width !== Math.round(W * r2) || app.renderer.height !== Math.round(H * r2)) {
      res = r2;
      app.renderer.resolution = res;
      app.renderer.resize(W, H);
    }
    Object.assign(app.canvas.style, { left: -PAD - board.clientLeft + "px", top: -PAD - board.clientTop + "px", width: W + "px", height: H + "px" });
    for (let r = 0; r < cellEls.length; r++) {
      const reel = reelEls[r];
      if (!R[r]) {
        const cont = new PIXI.Container(); cont.sortableChildren = true;
        const mask = new PIXI.Graphics();
        R[r] = { el: reel, clip: "", cont, mask };
        root.addChild(cont); root.addChild(mask); mask.visible = false;
      }
      const p = offsetIn(reel);
      Object.assign(R[r], { x: p.x, y: p.y, w: reel.offsetWidth, h: reel.offsetHeight, clip: "?" });
      for (let y = 0; y < cellEls[r].length; y++) {
        const cell = cellEls[r][y];
        if (!C[r]) C[r] = [];
        let c = C[r][y];
        if (!c) {
          const cont = new PIXI.Container(), sm = new PIXI.Sprite(), spr = new PIXI.Sprite(), sh = new PIXI.Sprite();
          const gw = new PIXI.Sprite(glowTexture());
          const ry = new PIXI.Sprite(raysTexture()), hl = new PIXI.Sprite(), fl = new PIXI.Sprite();   // FS / XFS at rest (scatIdle)
          sm.visible = false; spr.visible = false; sh.visible = false; gw.visible = false; ry.visible = false; hl.visible = false; fl.visible = false;
          sh.tint = 0x000000;   // the symbol's soft drop shadow: its own frame in black, a little down and right (same batch)
          gw.anchor.set(.5); gw.blendMode = "add";   // the win's radial glow behind the symbol (winGlow)
          ry.anchor.set(.5); ry.blendMode = "add"; hl.anchor.set(.5); hl.blendMode = "add"; fl.blendMode = "add";
          cont.addChild(sm, ry, hl, gw, sh, spr, fl);
          c = C[r][y] = { cell, cont, spr, sh, sm, gw, ry, hl, fl, cls: null, m: null, op: 1, ico: 1, z: 0, act: 0, aCell: 0, aIco: 0, aSm: 0, reread: true, at: 0, order: r * 100 + y, smop: 0, smm: null, tex: null };
          cell._gl = c;
          root.addChild(cont);
        }
        const q = offsetIn(cell);
        c.box = { x: q.x, y: q.y, w: cell.offsetWidth, h: cell.offsetHeight, cw: cell.clientWidth, ch: cell.clientHeight, bl: cell.clientLeft, bt: cell.clientTop };
        c.reread = true;
      }
    }
    dirty = true;
  }

  // ---------------------------------------------------------------- what CSS is doing to a cell now
  function matrixOf(cs) {
    const o = cs.transformOrigin.split(" ").map(parseFloat);
    let m = id3().translate(o[0] || 0, o[1] || 0);
    if (cs.translate && cs.translate !== "none") { const t = cs.translate.split(" ").map(parseFloat); m = m.translate(t[0] || 0, t[1] || 0); }
    if (cs.rotate && cs.rotate !== "none") m = m.rotate(parseFloat(cs.rotate.split(" ").pop()) || 0);
    if (cs.scale && cs.scale !== "none") { const s = cs.scale.split(" ").map(parseFloat); m = m.scale(s[0], s.length > 1 ? s[1] : s[0]); }
    if (cs.transform && cs.transform !== "none") m = m.multiply(new DOMMatrix(cs.transform));
    return m.translate(-(o[0] || 0), -(o[1] || 0));
  }
  // a 2D matrix about the element's own top left; the common case (only `transform`, a matrix) without DOMMatrix
  function mat(cs) {
    const tf = cs.transform, tr = cs.translate, ro = cs.rotate, sc = cs.scale;
    const plain = (!sc || sc === "none") && (!tr || tr === "none") && (!ro || ro === "none");
    if (plain && tf === "none") return null;
    if (plain && tf.startsWith("matrix(")) {
      const v = tf.slice(7, -1).split(","), a = +v[0], b = +v[1], c = +v[2], d = +v[3];
      const o = cs.transformOrigin, i = o.indexOf(" "), ox = parseFloat(o) || 0, oy = parseFloat(o.slice(i + 1)) || 0;
      return { a, b, c, d, e: +v[4] + ox - (a * ox + c * oy), f: +v[5] + oy - (b * ox + d * oy) };
    }
    const M = matrixOf(cs);
    return { a: M.a, b: M.b, c: M.c, d: M.d, e: M.e, f: M.f };
  }
  // While a cell moves only what its keyframes move is asked for (its transform and opacity, about its last known origin): a
  // computed style is live, so one object per element does, and every property left out is one look-up less for each tile in
  // each frame (perf, 2026-12-22: this reading was the dearest single thing in a spin).
  function matMoving(cs, o) {                       // mat() for a transform alone, about an origin read before; null = none, undefined = ask mat()
    const tf = cs.transform;
    if (tf === "none") return null;
    if (!tf.startsWith("matrix(")) return undefined;
    const v = tf.slice(7, -1).split(","), a = +v[0], b = +v[1], c = +v[2], d = +v[3];
    return { a, b, c, d, e: +v[4] + o.x - (a * o.x + c * o.y), f: +v[5] + o.y - (b * o.x + d * o.y) };
  }
  const originOf = cs => { const o = cs.transformOrigin, i = o.indexOf(" "); return { x: parseFloat(o) || 0, y: parseFloat(o.slice(i + 1)) || 0 }; };
  const single = cs => [cs.translate, cs.rotate, cs.scale].some(v => v && v !== "none");   // (moved by the single properties too)
  // A tile falling in or out, worked out here (perf, 2026-12-22). Asking the page for thirty-five moving tiles' styles sixty times
  // a second was half of a spin's work on a slow machine, and nothing else needs them: the cells show no picture of their own while
  // this canvas is up. So the cell only runs an empty animation of the same length (index.html tileFall, tileOut) and this is its
  // fall, read off that animation's own clock: the same keyframes as the style sheet's tumbleDrop, fallOut, smearDrop and smearOut,
  // which still move a board without this canvas. Change them together (qa/fallcheck.py compares the two).
  const bez = (x1, y1, x2, y2) => t => {
    if (t <= 0 || t >= 1) return t <= 0 ? 0 : 1;
    let u = t;
    for (let i = 0; i < 8; i++) {
      const v = 1 - u, x = 3 * v * v * u * x1 + 3 * v * u * u * x2 + u * u * u - t, d = 3 * v * v * x1 + 6 * v * u * (x2 - x1) + 3 * u * u * (1 - x2);
      if (Math.abs(x) < 1e-5 || Math.abs(d) < 1e-6) break;
      u = Math.max(0, Math.min(1, u - x / d));
    }
    const v = 1 - u; return 3 * v * v * u * y1 + 3 * v * u * u * y2 + u * u * u;
  };
  const LIN = t => t, FALL = bez(.333, 0, .667, .333);
  // each: (variables, box height) -> [offset, down, across x, up x, easing to the next]; the streaks: [offset, opacity, stretch, easing]
  const FLY = {
    tumbleDrop: (v, h) => [[0, v.fall === null ? -1.2 * h : v.fall, 1, 1, FALL], [.58, 0, 1 - .07 * v.blur, 1 + .1 * v.blur, bez(.2, .7, .4, 1)],
      [.66, 0, 1 + .14 * v.bnc, 1 - .18 * v.bnc, bez(.3, 0, .5, 1)], [.8, -.08 * v.bnc * h, 1 - .03 * v.bnc, 1 + .045 * v.bnc, bez(.5, 0, .75, 1)],
      [.9, 0, 1 + .035 * v.bnc, 1 - .035 * v.bnc, bez(0, 0, .58, 1)], [1, 0, 1, 1, LIN]],
    fallOut: v => [[0, 0, 1, 1, FALL], [1, v.out, 1 - .06 * v.blur, 1 + .09 * v.blur, LIN]],
    smearDrop: v => [[0, 0, .25, bez(.4, 0, .8, .6)], [.575, v.blur, .25 + .85 * v.blur, bez(.2, .6, .4, 1)], [.66, 0, .22, LIN], [1, 0, .22, LIN]],
    smearOut: v => [[0, 0, .25, LIN], [1, v.blur, .25 + .85 * v.blur, LIN]],
  };
  const FALLS = { tileFall: ["tumbleDrop", "smearDrop"], tileOut: ["fallOut", "smearOut"] };
  function flightOf(c, cs) {                          // the fall this cell is in: { a: its clock, ms, k: its keyframes, s: its streak's }, or null
    const a = c.cell.getAnimations().find(x => FALLS[x.animationName]);
    if (!a) return null;
    if (c.fly && c.fly.a === a) return c.fly;
    const num = (n, d) => { const v = parseFloat(cs.getPropertyValue(n)); return isFinite(v) ? v : d; };
    const v = { fall: num("--fall", null), blur: num("--blur", 1), bnc: num("--bnc", 1), out: num("--out", 700) }, [k, s] = FALLS[a.animationName];
    return { a, ms: Math.max(1, +a.effect.getComputedTiming().duration || 0), k: FLY[k](v, c.box.h), s: c.cell.smear ? FLY[s](v) : null };
  }
  function flyNow(c) {
    const f = c.fly, p = Math.max(0, Math.min(1, (f.a.currentTime || 0) / f.ms)), [y, sx, sy] = flightAt(f.k, p), o = c.org;
    c.m = { a: sx, b: 0, c: 0, d: sy, e: o.x - sx * o.x, f: y + o.y - sy * o.y };
    if (!f.s) return;
    const [op, st] = flightAt(f.s, p); c.smop = op;
    c.smm = op > .005 ? { a: 1, b: 0, c: 0, d: st, e: 0, f: c.sorg.y - st * c.sorg.y } : null;
  }
  const now3 = [0, 0, 0];
  function flightAt(k, p) {                           // the values of some keyframes at p (0-1)
    let i = 0;
    while (i < k.length - 2 && p >= k[i + 1][0]) i++;
    const A = k[i], B = k[i + 1], n = A.length - 2, u = A[n + 1](Math.min(1, (p - A[0]) / (B[0] - A[0])));
    for (let j = 0; j < n; j++) now3[j] = A[j + 1] + (B[j + 1] - A[j + 1]) * u;
    return now3;
  }
  // full: its class changed or an animation began or ended; sweep: the safety net's look at a resting tile
  function read(c, full, sweep) {
    if (c.fly && !full) {
      if (sweep || c.aIco) c.ico = c.cell.ico ? parseFloat(getComputedStyle(c.cell.ico).opacity) : 1;
      if (sweep) { c.op = parseFloat(c.cs.opacity); c.z = parseInt(c.cs.zIndex, 10) || 0; }
      flyNow(c); return;
    }
    const all = full || sweep;
    if (all || c.aCell) {
      const cs = c.cs || (c.cs = getComputedStyle(c.cell));
      if (all) c.z = parseInt(cs.zIndex, 10) || 0;
      if (full) { c.org = originOf(cs); c.one = single(cs); }
      const m = c.one ? undefined : matMoving(cs, c.org);
      c.m = m === undefined ? mat(cs) : m;
      c.op = parseFloat(cs.opacity);
    }
    if (all || c.aIco) c.ico = c.cell.ico ? parseFloat((c.ci && c.ciOf === c.cell.ico ? c.ci : (c.ciOf = c.cell.ico, c.ci = getComputedStyle(c.cell.ico))).opacity) : 1;
    const s = c.cell.smear;
    if (s && (all || c.aSm)) {
      const fresh = c.csOf !== s, ss = fresh ? (c.csOf = s, c.csm = getComputedStyle(s)) : c.csm;
      c.smop = parseFloat(ss.opacity);
      if (full || fresh) { c.sorg = originOf(ss); c.sone = single(ss); }
      const m = c.sone || c.smop <= .005 ? undefined : matMoving(ss, c.sorg);
      c.smm = c.smop <= .005 ? null : m === undefined ? mat(ss) : m;
    } else if (!s) c.smop = 0;
    if (full) {
      const f = c.cell.classList;
      c.fly = f.contains("drawn") && (f.contains("tdrop") || f.contains("fallout")) ? flightOf(c, c.cs) : null;
      if (c.fly) flyNow(c);
    }
  }

  // ---------------------------------------------------------------- the frame
  function tick() {
    if (document.hidden || !board) return;
    if (geoDirty || cellsMissing()) layout();
    if (!C.length) return;
    const now = performance.now();
    const sweeping = now - lastSweep > SWEEP_MS / 4;
    if (sweeping) { lastSweep = now; part4 = (part4 + 1) % 4; }
    // a resting FS / XFS keeps moving: the board is redrawn ~30 times a second while one shows (nothing otherwise)
    if (scatLive && !RM && now - lastScat > 32) { lastScat = now; dirty = true; }
    scatLive = false;
    // the reels' clips while tiles are on the move
    for (const rr of R) {
      if (!rr) continue;
      const cl = rr.el.classList, clip = cl.contains("spinning") ? "spinning" : cl.contains("tumbling") ? "tumbling" : "";
      if (clip === rr.clip) continue;
      rr.clip = clip; dirty = true; rr.cont.zIndex = 0; rr.n = (rr.n || 0) + 1;
      if (clip) {
        const t = TOP_CLIP[clip];
        rr.mask.clear().rect(PAD + rr.x - SIDE_CLIP, PAD + rr.y - t, rr.w + 2 * SIDE_CLIP, rr.h + 2 * t).fill(0xffffff);
        rr.mask.visible = true; rr.cont.mask = rr.mask;
      } else { rr.cont.mask = null; rr.mask.visible = false; }
    }
    for (let r = 0; r < C.length; r++) {
      const rr = R[r], hiddenReel = rr && rr.clip === "spinning";
      for (const c of C[r]) {
        if (!c) continue;
        const cell = c.cell, sweep = sweeping && (c.order & 3) === part4;
        if (cell.className !== c.cls) { c.cls = cell.className; c.reread = true; }
        if (c.act > 0 && now - c.at > 4000 && !cell.getAnimations({ subtree: true }).length) { c.act = c.aCell = c.aIco = c.aSm = 0; c.reread = true; }
        let moved = true;
        if (c.act > 0 || c.reread) { read(c, c.reread); c.reread = false; dirty = true; }
        else if (sweep) { const was = seen(c); read(c, false, true); if (seen(c) !== was) dirty = true; }
        else moved = false;
        // the symbol: the frame its rig is showing (symDraw), on the clip's box inside the rig
        const ico = cell.ico, rig = ico && ico.firstElementChild;
        const g = rig && rig._gclip ? SYMF.sheets.get(rig._name + "_" + rig._gclip) : null;
        const tex = g && g.atlas ? g.atlas.frames[rig._gf] : null;
        const show = !!tex && !hiddenReel && c.op * c.ico > .003;
        // the same picture on a tile nothing moved, on a reel that did not change: everything below would set what is set
        if (!moved && tex === c.tex && show === c.shown && rr && rr.n === c.n && !c.ry.visible && c.smop <= .005) continue;
        c.shown = show; c.n = rr ? rr.n : 0;
        if (tex !== c.tex) { c.tex = tex; dirty = true; }
        if (!show) { if (c.spr.visible || c.sm.visible) { c.spr.visible = false; c.sh.visible = false; c.sm.visible = false; c.gw.visible = false; c.ry.visible = c.hl.visible = c.fl.visible = false; dirty = true; } continue; }
        // the cell in the board, as CSS has it now
        const b = c.box, mm = MM;
        if (c.m) mm.set(c.m.a, c.m.b, c.m.c, c.m.d, c.m.e + PAD + b.x, c.m.f + PAD + b.y);
        else mm.set(1, 0, 0, 1, PAD + b.x, PAD + b.y);
        c.cont.setFromMatrix(mm);
        const parent = rr && rr.clip ? rr.cont : root;
        if (c.cont.parent !== parent) parent.addChild(c.cont);
        // a resting FS / XFS sits under its neighbours, so its rays shine between them and never over them
        const auraK = scatIdle(c, rig, c.box, now, rr);
        c.cont.zIndex = c.z * 1000 + c.order - (c.ry.visible ? 900 : 0);
        if (rr && rr.clip) rr.cont.zIndex = Math.max(rr.cont.zIndex || 0, c.cont.zIndex);
        // the rig: the icon's footprint scaled into the cell's FIT box, centred; the clip's box inside it
        const m = rig._m, rw = m.icon[0] * 10, rh = m.icon[1] * 10, bx = m.clips[rig._gclip].box;
        const sR = Math.min(b.cw * FIT / rw, b.ch * FIT / rh) * (window.symScaleOf ? window.symScaleOf(rig._name) : 1) * auraK;
        c.spr.texture = tex;
        const ctr = m.centre || NO_SHIFT;   // the picture's own centre on the cell's (tools/falcos/centre_symbols.py)
        c.spr.x = b.w / 2 + ((bx[0] + m.icon[0] / 2) * 10 - rw / 2 + ctr[0]) * sR;
        c.spr.y = b.h / 2 + ((bx[1] + m.icon[1] / 2) * 10 - rh / 2 + ctr[1]) * sR;
        c.spr.width = bx[2] * 10 * sR; c.spr.height = bx[3] * 10 * sR;
        // while its motion blur shows, the sharp icon gives way to it (the streak's foot is the icon smeared along its
        // fall): a tile at full speed reads as a blur, and comes back sharp as it lands (owner, 2026-12-16)
        c.spr.alpha = c.op * c.ico * (1 - .55 * Math.min(1, c.smop));
        c.spr.visible = true;
        c.sh.texture = tex;
        c.sh.x = c.spr.x + b.w * .025; c.sh.y = c.spr.y + b.h * .035;
        c.sh.width = c.spr.width; c.sh.height = c.spr.height;
        c.sh.alpha = .38 * c.spr.alpha;
        c.sh.visible = true;
        if (c.fl.visible) { c.fl.texture = tex; c.fl.x = c.spr.x; c.fl.y = c.spr.y; c.fl.width = c.spr.width; c.fl.height = c.spr.height; }
        winGlow(c, rig, b);
        // the motion blur behind a falling tile (.smear: left 6%, 88% wide, its foot 6% up, 2.1 boxes tall)
        const st = c.smop > .005 ? smearTexture(cell) : null;
        if (st) {
          const sw = b.cw * FIT, sh = b.ch * FIT * 2.1, sx = b.bl + b.cw * (1 - FIT) / 2, sy = b.bt + b.ch * (1 + FIT) / 2 - sh;
          // its own transform (the stretch) is about its own box: then the box is moved to where it sits
          const sm = c.smm ? new PIXI.Matrix(c.smm.a, c.smm.b, c.smm.c, c.smm.d, c.smm.e, c.smm.f) : new PIXI.Matrix();
          sm.translate(sx, sy);
          c.sm.texture = st;
          c.sm.setFromMatrix(sm);
          c.sm.scale.set(c.sm.scale.x * sw / st.width, c.sm.scale.y * sh / st.height);
          c.sm.alpha = c.smop * c.op * c.ico;
          c.sm.visible = true;
        } else if (c.sm.visible) c.sm.visible = false;
      }
    }
    if (dirty) { dirty = false; app.render(); }
  }

  window.BoardGL = { on: null, init, atlas, smear, touch: () => { dirty = true; }, MAX_RES, get app() { return app; }, get cells() { return C; } };   // cells: read-only, for QA
})();
