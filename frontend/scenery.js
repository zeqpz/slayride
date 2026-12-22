// scenery.js - the five scenes, each in four planes (docs/rework/BRIEF.md 3c), drawn on two canvases and one slow clock.
//
//   FAR    sky, hills, village          painted into the plate (a touch out of focus); live: clouds, stars, the far snow
//   MID    the cabin and its props      painted into the plate; live: every window, lamp, neon tube and bulb, the
//                                       hanging lantern, the chimney's smoke, whoever walks past the window
//   STAGE  the ground Santa stands in   painted into the plate; live: his shadow and tracks, the drift over his boots,
//                                       powder blowing low across it
//   NEAR   the bushes in the corners    all live: every plant a rig made and blown about in Blender
//                                       (tools/slayride/scene/windrig.py), the snow it drops, a few close flakes
//
// Planes never slide against each other: life is inside each plane. The plate is a plain picture (#bgwall / #bgalt);
// over it lies ONE canvas (#scmid, inside #bgwall, behind Santa) and in front of Santa ONE canvas (#scnear). Both draw
// from one atlas each (assets/scene/<world>/, tools/slayride/scene/pack.py) on one 30 fps clock that sleeps between its
// ticks. The graphics card does the work: snow is worked out per flake in the vertex shader, plants are skinned there;
// the page's thread only moves the wind on, reads the plants' clips and fills one small list of pictures.
//
// WIND: gusts cross the picture from left to right. Everything takes the same gust as it passes: the plants lean into it,
// bend and ring down (their own baked clip, started when the front reaches them), snow is pushed column by column,
// powder runs along the ground with the front, the lantern swings and gutters, the smoke lies over; now and then a gust
// knocks a clump off a bough, which falls and bursts.
//
// BLUR is never live: the far plane and the near corners are softened in the picture, and what flies fast has smeared
// copies in the atlas, turned along its path and cross-faded with the sharp one by its real speed.
//
//   Scenery.show(world)      "base" | "snowed" | "naughty" | "stash" | "nog": swap now (its pictures are fetched first
//                            if they were not asked for)       Scenery.load(world) -> Promise, pictures decoded and
//                            on the card                       Scenery.gust(strength 0..1)  Scenery.surge()
//   Scenery.hold(why, on)    stop drawing while something covers the scene
//   Layers / SceneFX         the names the rest of the page already calls (start, layout, mood, stand, surge)
// It follows the world events (world.js) and nothing else: world:will loads - the transition's cover waits for it -,
// world:cover swaps the plate and all that lives in it in one step, world:did lets the old world go. (WorldTrans.early, at the
// start of a round that holds a bonus and at the press that buys one, starts the loading sooner still.) A phone (window.MOBILE) keeps one flat picture with the near plane painted in and gets one
// light layer of snow; reduced motion gets one still frame.
(function () {
  "use strict";
  const RM = matchMedia("(prefers-reduced-motion: reduce)").matches, MOB = !!window.MOBILE;
  const BASE = "assets/scene/", TICK = 1000 / 30;
  const q = new URLSearchParams(location.search);
  // (cosmetic dice, seeded: a replayed round is blown about alike every time)
  let seed = (q.get("replay") === "true" ? 7919 * (+(q.get("event") || 0) + 1) : (Date.now() ^ 0x5bd1e995)) >>> 0;
  const rnd = () => { seed = (seed + 0x6D2B79F5) >>> 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const rand = (a, b) => a + rnd() * (b - a), clamp = (v, a, b) => v < a ? a : v > b ? b : v;
  const smooth = (x, a, b) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
  const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const noise = (x, s) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return hash(i + s * 57.3) * (1 - u) + hash(i + 1 + s * 57.3) * u; };

  let host = null, front = null, now = "base", shown = null, W = 0, H = 0, clock = 0, stand = null, hole = [0, 0, 0, 0];
  const covers = ["infoWrap", "bonusWrap"];                 // full-screen panels: nothing is drawn under them
  const holds = new Set(), worlds = new Map();       // world -> { J, ready, mid, near }

  // ---------------------------------------------------------------- the graphics card
  const VS_SPR = `attribute vec2 p; attribute vec2 uv; attribute vec4 c; attribute vec4 m; uniform vec4 view; varying vec2 v; varying vec4 vc; varying vec4 vm;
    void main() { v = uv; vc = c; vm = m; gl_Position = vec4(p * view.xy + view.zw, 0., 1.); }`;
  // m.x: how much of it is light (1 adds, 0 covers); m.w: what m.yz are - 0 nothing, 1 a second picture it shows only through,
  // 2 a stroke drawn on and off along itself (m.y: where on it, m.z: how far the pen has run)
  const FS_SPR = `precision mediump float; uniform sampler2D tex; varying vec2 v; varying vec4 vc; varying vec4 vm;
    void main() { vec4 t = texture2D(tex, v) * vc.a; t.rgb *= vc.rgb;
      if (vm.w > 1.5) t *= smoothstep(0., .16, vm.z - vm.y) * smoothstep(0., .3, vm.y - vm.z + 1.05);
      else if (vm.w > .5) t *= texture2D(tex, vm.yz).a;
      gl_FragColor = vec4(t.rgb, t.a * (1. - vm.x)); }`;
  const VS_SKIN = `attribute vec2 p; attribute vec2 uv; attribute vec3 w; uniform vec4 view; uniform vec4 B[32]; varying vec2 v;
    vec2 at(float i) { vec4 a = B[int(i) * 2]; vec4 b = B[int(i) * 2 + 1]; return vec2(a.x * p.x + a.y * p.y + a.z, b.x * p.x + b.y * p.y + b.z); }
    void main() { v = uv; vec2 q = mix(at(w.x), at(w.y), w.z); gl_Position = vec4(q * view.xy + view.zw, 0., 1.); }`;
  const FS_SKIN = `precision mediump float; uniform sampler2D tex; varying vec2 v; void main() { gl_FragColor = texture2D(tex, v); }`;
  // a flake: s = where it started (0..1, 0..1), size, phase; k = which drawing, opacity, its own pace, its own ground (0..1)
  // It falls to its ground and starts again; the wind has carried each column of the picture its own distance (D) by now.
  const VS_SNOW = `attribute vec2 c; attribute vec4 s; attribute vec4 k; uniform vec4 view, area, band, land, hole; uniform float t, D[17], V[17]; uniform vec4 cell[18];
    varying vec2 v0, v1, v2, wp; varying vec4 c0; varying vec3 mx; varying float al;
    void main() { float col = clamp(s.x * 16., 0., 15.99); int i = int(col); float f = fract(col);
      float d = mix(D[i], D[i + 1], f), vel = mix(V[i], V[i + 1], f), ground = mix(land.x, land.y, k.w), fall = band.y * k.z, sf = .7 + 1.1 * fract(k.w * 7.31);
      float hh = ground - area.y, y = mod(s.y * hh + fall * t, hh), x = mod(s.x * area.z + band.x * d + band.z * sin(t * sf + s.w), area.z);
      vec2 u = vec2(band.x * vel + band.z * sf * cos(t * sf + s.w), fall); float sp = length(u), lv = clamp(sp / 60. / (s.z * .8) * land.w, 0., 2.);
      vec2 e = sp > 0. ? u / sp : vec2(1., 0.); float sh = smoothstep(.3, .8, lv); vec2 q = vec2(c.x * 1.5, c.y * .5) * s.z;
      vec2 at = vec2(area.x + x, area.y + y); wp = at; vec2 pos = at + e * q.x + vec2(-e.y, e.x) * q.y;
      float r = s.w * 5. + t * (k.z - .7) * 1.6; vec2 lo = (pos - at) / s.z; v0 = vec2(cos(r) * lo.x + sin(r) * lo.y, -sin(r) * lo.x + cos(r) * lo.y);
      int g = int(k.x) * 3; vec4 a0 = cell[g], a1 = cell[g + 1], a2 = cell[g + 2]; vec2 h2 = c * .5 + .5;
      v1 = a1.xy + a1.zw * h2; v2 = a2.xy + a2.zw * h2; c0 = a0; mx = vec3(sh, clamp(lv - 1., 0., 1.), 0.);
      al = k.y * smoothstep(0., land.z, ground - y - area.y) * smoothstep(0., 30., y);
      if (at.x > hole.x && at.x < hole.z && at.y > hole.y && at.y < hole.w) al = 0.;
      gl_Position = al <= 0. ? vec4(2., 2., 2., 1.) : vec4(pos * view.xy + view.zw, 0., 1.); }`;
  const FS_SNOW = `precision mediump float; uniform sampler2D tex, far; uniform vec4 tone, fmap; varying vec2 v0, v1, v2, wp; varying vec4 c0; varying vec3 mx; varying float al;
    void main() { vec2 o = step(abs(v0), vec2(.5)); vec4 a = texture2D(tex, c0.xy + c0.zw * vec2(v0.x / 3. + .5, v0.y + .5)) * (o.x * o.y * (1. - mx.x)) + mix(texture2D(tex, v1), texture2D(tex, v2), mx.y) * mx.x; a *= al * tone.a; a.rgb *= tone.rgb;
      if (fmap.z > 0.) a *= smoothstep(.45, .8, texture2D(far, wp * fmap.xy).r); gl_FragColor = a * vec4(1., 1., 1., fmap.w); }`;
  // the smoke: a drawn ribbon running up a bent strip, torn open in inked holes toward its end (age .5 -> 1)
  const VS_SMOKE = `attribute vec2 p; attribute vec3 a; uniform vec4 view; varying vec3 va; varying vec2 vp; void main() { va = a; vp = p; gl_Position = vec4(p * view.xy + view.zw, 0., 1.); }`;
  const FS_SMOKE = `precision mediump float; uniform sampler2D tex; uniform vec4 cell, ink; varying vec3 va; varying vec2 vp; uniform vec2 drift;
    float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
    float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1., 0.)), f.x), mix(h(i + vec2(0., 1.)), h(i + vec2(1., 1.)), f.x), f.y); }
    void main() { float y = abs(mod(va.y, 2.) - 1.); vec4 t = texture2D(tex, cell.xy + cell.zw * vec2(va.x, y));
      vec2 q = mod(vp - drift, 512.) ; float g = n(q * .035) * .62 + n(q * .09) * .38, th = smoothstep(.34, 1., va.z) * 1.02 - .02;
      float k = smoothstep(th, th + .025, g), e = 1. - smoothstep(th + .025, th + .085, g); t.rgb = mix(t.rgb, ink.rgb * t.a, e * step(.36, va.z)); gl_FragColor = t * k * ink.a; }`;

  class Plane {
    constructor(id) {
      this.cv = document.createElement("canvas"); this.cv.id = id; this.cv.setAttribute("aria-hidden", "true");
      this.on = false; this.lost = false;
      this.cv.addEventListener("webglcontextlost", e => { e.preventDefault(); this.lost = true; });
      this.cv.addEventListener("webglcontextrestored", async () => { this.lost = false; try { await (this.ready = this.boot()); } catch (e) { return; } for (const [n, w] of worlds) { w.gone = true; worlds.delete(n); } show(now); });   // (every picture again, from the browser's cache)
      this.ready = this.boot();
    }
    // The shaders are started all at once and only asked about when the card says they are done (KHR_parallel_shader_compile):
    // asking straight away held the page's thread for as long as the graphics thread was busy, 0.8 s on a first visit
    async boot() {
      // (kept between frames: when the win screen hands the page back, Chrome builds the layers anew and shows a canvas that
      // has not drawn since as empty - the bushes and lamps blinked out for a frame or more)
      const g = this.g = this.cv.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: !MOB, powerPreference: "low-power" });
      if (!g) throw new Error("no WebGL");
      const all = [], par = g.getExtension("KHR_parallel_shader_compile");
      const prog = (vs, fs, at, un) => {
        const p = g.createProgram(), sh = [];
        for (const [k, s] of [[g.VERTEX_SHADER, vs], [g.FRAGMENT_SHADER, fs]]) { const h = g.createShader(k); g.shaderSource(h, s); g.compileShader(h); g.attachShader(p, h); sh.push(h); }
        at.forEach((n, i) => g.bindAttribLocation(p, i, n[0])); g.linkProgram(p);
        const o = { p, at, un, sh, u: {}, stride: at.reduce((s, n) => s + n[1] * 4, 0) }; all.push(o); return o;
      };
      this.spr = prog(VS_SPR, FS_SPR, [["p", 2], ["uv", 2], ["c", 4], ["m", 4]], ["view", "tex"]);
      this.skin = prog(VS_SKIN, FS_SKIN, [["p", 2], ["uv", 2], ["w", 3]], ["view", "tex", "B"]);
      this.snow = prog(VS_SNOW, FS_SNOW, [["c", 2], ["s", 4], ["k", 4]], ["view", "area", "band", "land", "hole", "t", "D", "V", "cell", "tex", "far", "tone", "fmap"]);
      this.smoke = prog(VS_SMOKE, FS_SMOKE, [["p", 2], ["a", 3]], ["view", "tex", "cell", "ink", "drift"]);
      if (par) { g.flush(); for (const t0 = performance.now(); performance.now() - t0 < 4000 && !all.every(o => g.getProgramParameter(o.p, par.COMPLETION_STATUS_KHR));) await new Promise(r => setTimeout(r, 16)); }
      for (const o of all) {
        if (!g.getProgramParameter(o.p, g.LINK_STATUS) && !g.isContextLost()) throw new Error(o.sh.map(h => g.getShaderInfoLog(h)).join(" ") + g.getProgramInfoLog(o.p));
        for (const n of o.un) o.u[n] = g.getUniformLocation(o.p, n);
      }
      this.data = new Float32Array(12 * 4 * 420); this.n = 0; this.vb = g.createBuffer(); this.sb = g.createBuffer();
      const ix = new Uint16Array(420 * 6); for (let i = 0; i < 420; i++) ix.set([0, 1, 2, 2, 1, 3].map(v => v + i * 4), i * 6);
      this.ib = g.createBuffer(); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, this.ib); g.bufferData(g.ELEMENT_ARRAY_BUFFER, ix, g.STATIC_DRAW);
      g.bindBuffer(g.ARRAY_BUFFER, this.vb); g.bufferData(g.ARRAY_BUFFER, this.data.byteLength, g.DYNAMIC_DRAW);
      g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.clearColor(0, 0, 0, 0); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    }
    texture(src, unit = 0) {
      const g = this.g, t = g.createTexture(); g.activeTexture(g.TEXTURE0 + unit); g.bindTexture(g.TEXTURE_2D, t);
      g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, !(window.ImageBitmap && src instanceof ImageBitmap));   // (a bitmap is made premultiplied, off this thread)
      g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, src);
      for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, v);
      return t;
    }
    size(w, h) { if (this.cv.width !== w || this.cv.height !== h) { this.cv.width = w; this.cv.height = h; } }
    use(o, buf) {
      const g = this.g; g.useProgram(o.p); g.bindBuffer(g.ARRAY_BUFFER, buf); let off = 0;
      o.at.forEach(([, n], i) => { g.enableVertexAttribArray(i); g.vertexAttribPointer(i, n, g.FLOAT, false, o.stride, off); off += n * 4; });
      for (let i = o.at.length; i < 4; i++) g.disableVertexAttribArray(i);
      g.uniform4fv(o.u.view, this.view); g.uniform1i(o.u.tex, 0);
    }
    begin(tex, far) { const g = this.g; g.viewport(0, 0, this.cv.width, this.cv.height); g.clear(g.COLOR_BUFFER_BIT); g.activeTexture(g.TEXTURE1); if (far) g.bindTexture(g.TEXTURE_2D, far); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, tex); this.n = 0; }
    // one picture from the atlas: its cell, a 2 x 3 matrix from the cell's own px to units, colour, opacity, light
    quad(r, a, b, c, d, e, f, al, add = 0, col = null, m = null) {
      if (this.n >= 420 || al <= .003) return;
      const D = this.data, w = r[2], h = r[3], S = this.inv; let o = this.n++ * 48;
      for (let i = 0; i < 4; i++) {
        const x = i & 1 ? w : 0, y = i & 2 ? h : 0;
        D[o] = a * x + c * y + e; D[o + 1] = b * x + d * y + f; D[o + 2] = (r[0] + x) * S[0]; D[o + 3] = (r[1] + y) * S[1];
        D[o + 4] = col ? col[0] : 1; D[o + 5] = col ? col[1] : 1; D[o + 6] = col ? col[2] : 1; D[o + 7] = al; D[o + 8] = add;
        D[o + 9] = m ? m[1 + i * 2] : 0; D[o + 10] = m ? m[2 + i * 2] : 0; D[o + 11] = m ? m[0] : 0; o += 12;
      }
    }
    box(r, x, y, w, h, al, add, col, m) { this.quad(r, w / r[2], 0, 0, h / r[3], x, y, al, add, col, m); }
    // a picture turned by `rot` about its middle, `k` units per atlas px
    turn(r, x, y, k, rot, al, add, col, m, flip = 1) { const c = Math.cos(rot) * k, s = Math.sin(rot) * k; this.quad(r, c * flip, s * flip, -s, c, x - (c * flip * r[2] - s * r[3]) / 2, y - (s * flip * r[2] + c * r[3]) / 2, al, add, col, m); }
    flush() {
      if (!this.n) return; const g = this.g; this.use(this.spr, this.vb); g.bufferSubData(g.ARRAY_BUFFER, 0, this.data.subarray(0, this.n * 48));
      g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, this.ib); g.drawElements(g.TRIANGLES, this.n * 6, g.UNSIGNED_SHORT, 0); this.n = 0;
    }
  }
  let mid = null, near = null, thin = null;

  // ---------------------------------------------------------------- the wind
  const wind = { gusts: [], next: 2.2, D: new Float32Array(17), V: new Float32Array(17), span: 1920, cfg: null };
  const SPEED = 1150;                                                          // units a second: how fast a gust crosses
  // how hard a gust blows `u` seconds after its front has reached a place (windrig.py's push: the plants' clip keeps time with it)
  const push = u => u <= 0 ? 0 : -.1 * smooth(u, 0, .16) * (1 - smooth(u, .16, .33)) + smooth(u, .23, .5) * (1 - smooth(u, 1.27, 1.8));
  function blow(x) { let v = 0; for (const g of wind.gusts) v += g.a * push(clock - g.t - x / SPEED); return v; }
  function gust(a, t = clock) { wind.gusts.push({ t, a }); if (wind.gusts.length > 4) wind.gusts.shift(); spill(a, t); }
  function moveWind(dt) {
    const c = wind.cfg; if (!c) return;
    if (clock > wind.next) {
      const a = rand(c.gust[2], c.gust[3]); gust(a);
      if (rnd() < .3) gust(a * rand(.5, .8), clock + rand(1, 1.7));            // now and then a second push close behind
      wind.next = clock + rand(c.gust[0], c.gust[1]);
    }
    while (wind.gusts.length && clock - wind.gusts[0].t > 9) wind.gusts.shift();
    const br = c.wind * (.75 + .5 * noise(clock * .13, 3));
    for (let i = 0; i < 17; i++) { const v = br + (c.push || 230) * blow(i / 16 * wind.span); wind.V[i] = v; wind.D[i] += v * dt; }
  }

  // ---------------------------------------------------------------- a world's pictures
  const bitmap = async url => {
    const r = await fetch(url); if (!r.ok) throw new Error(url + " " + r.status); const b = await r.blob();
    if (window.createImageBitmap) try { return await createImageBitmap(b, { premultiplyAlpha: "premultiply", colorSpaceConversion: "none" }); } catch (e) { /* an old WebKit: the picture itself */ }
    const im = new Image(); im.src = URL.createObjectURL(b); await im.decode(); URL.revokeObjectURL(im.src); return im;
  };
  const plateOf = w => { const u = `${BASE}${w}/plate.webp`; return typeof plateUrl === "function" ? plateUrl(u) : u; };   // (index.html: the size this screen draws)
  function load(w) {
    let P = worlds.get(w); if (P) return P.ready;
    P = { w, J: null, live: false, gone: false }; worlds.set(w, P);
    const pic = new Image(); pic.src = plateOf(w); P.pic = pic; pic.decoding = "sync";               // the plate, decoded before it is shown
    if (MOB) { P.ready = pic.decode().catch(() => {}).then(() => P); return P.ready; }
    P.ready = Promise.all([fetch(`${BASE}${w}/scene.json`).then(r => r.json()), bitmap(`${BASE}${w}/mid.webp`), bitmap(`${BASE}${w}/near.webp`), bitmap(`${BASE}${w}/far.webp`), pic.decode().catch(() => {})])
      .then(async ([J, a, b, f]) => {                                          // (onto the card in three bites, a frame apart: it may be mid-spin)
        await planes;
        for (const step of [() => { P.J = J; atlases(P, "mid", a, f); }, () => atlases(P, "near", b), () => plants(P)]) { if (P.gone || !mid) return P; step(); await new Promise(r => setTimeout(r, 24)); }
        for (const x of [a, b, f]) if (x.close) x.close();
        P.live = !P.gone; return P;
      }).catch(e => { worlds.delete(w); console.warn("scenery:", e.message); return P; });
    return P.ready;
  }
  function release(w) {
    const P = worlds.get(w); if (!P || w === now) return; worlds.delete(w); P.gone = true; P.pic = null;
    for (const k of ["mid", "near"]) if (P[k]) { const g = P[k].g; for (const t of P[k].tex) g.deleteTexture(t); for (const b of P[k].buf) g.deleteBuffer(b); }
  }
  const un = (s, T) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); };

  // one band of snow as a buffer the card reads by itself
  function flakes(pl, n, size, alpha) {
    const D = new Float32Array(n * 40), g = pl.g; let o = 0;
    for (let i = 0; i < n; i++) {
      const z = rnd(), s = [rnd(), rnd(), size[0] + (size[1] - size[0]) * z, rand(0, 6.28)], k = [Math.floor(rnd() * 6), rand(alpha[0], alpha[1]), .72 + .56 * z, rnd()];
      for (let c = 0; c < 4; c++) { D.set([c & 1 ? 1 : -1, c & 2 ? 1 : -1, ...s, ...k], o); o += 10; }
    }
    const b = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, b); g.bufferData(g.ARRAY_BUFFER, D, g.STATIC_DRAW); return { b, n };
  }
  const cells = (rects, S) => { const c = new Float32Array(72); for (let i = 0; i < 6; i++) for (let j = 0; j < 3; j++) { const r = rects[`fl${i}_${j}`]; c.set([r[0] * S[0], r[1] * S[1], r[2] * S[0], r[3] * S[1]], (i * 3 + j) * 4); } return c; };
  function atlases(P, which, pic, far) {
    const J = P.J, A = J.air, N = A.flakes, sz = A.size || [[3.2, 5.4], [6, 11], [17, 27]], isMid = which === "mid", pl = isMid ? mid : near, [w, h] = isMid ? J.midSize : J.nearSize, inv = [1 / w, 1 / h];
    const G = P[which] = { g: pl.g, tex: [pl.texture(pic)], buf: [], inv, cell: cells(isMid ? J.mid : J.nearAtlas, inv) };
    if (isMid) { G.tex.push(pl.texture(far, 1)); G.far = flakes(pl, N[0], sz[0], [.5, .95]); G.buf.push(G.far.b); }
    G.snow = flakes(pl, N[isMid ? 1 : 2], sz[isMid ? 1 : 2], isMid ? [.7, 1] : [.75, 1]); G.buf.push(G.snow.b);
  }
  function plants(P) {
    const J = P.J, F = P.near, ia = F.inv;
    // the plants: each its own small mesh, laid out where it stands, its bones' heads with it
    const g = near.g; P.plants = [];
    for (const side of ["L", "R"]) for (const it of J.near[side]) {
      const o = J.pieces[it.p], r = J.nearAtlas[it.p], m = it.m, at = (x, y) => [m[0] * x + m[1] * y + m[2], m[3] * x + m[4] * y + m[5]], kx = r[2] / o.size[0], ky = r[3] / o.size[1];
      const p = { side, it, still: !o.bones, sway: it.sway, flip: m[0] * m[4] - m[1] * m[3] < 0 ? -1 : 1, x: it.x, ph: rnd() * 40, own: [] };
      let V, T;
      if (o.bones) {
        const v = un(o.v, Int16Array), w = un(o.w, Uint8Array); T = un(o.t, Uint16Array); V = new Float32Array(o.nv * 7);
        for (let i = 0; i < o.nv; i++) { const x = v[i * 2] / 10, y = v[i * 2 + 1] / 10, q = at(x, y); V.set([q[0], q[1], (r[0] + clamp(x, 0, o.size[0]) * kx) * ia[0], (r[1] + clamp(y, 0, o.size[1]) * ky) * ia[1], w[i * 3], w[i * 3 + 1], w[i * 3 + 2] / 255], i * 7); }
        p.par = o.bones.map(b => b[0]); p.head = o.bones.map(b => at(b[1], b[2])); p.calm = o.cq || (o.cq = un(o.calm, Int16Array)); p.gust = o.gq || (o.gq = un(o.gust, Int16Array)); p.nc = o.nc; p.ng = o.ng;
      } else {
        V = new Float32Array(28); T = new Uint16Array([0, 1, 2, 2, 1, 3]); p.par = [-1]; p.head = [[0, 0]];
        for (let i = 0; i < 4; i++) { const x = i & 1 ? o.size[0] : 0, y = i & 2 ? o.size[1] : 0, q = at(x, y); V.set([q[0], q[1], (r[0] + x * kx) * ia[0], (r[1] + y * ky) * ia[1], 0, 0, 0], i * 7); }
      }
      p.vb = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, p.vb); g.bufferData(g.ARRAY_BUFFER, V, g.STATIC_DRAW);
      p.ib = g.createBuffer(); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, p.ib); g.bufferData(g.ELEMENT_ARRAY_BUFFER, T, g.STATIC_DRAW); p.n = T.length; F.buf.push(p.vb, p.ib);
      p.B = new Float32Array(p.par.length * 8); p.M = p.par.map(() => new Float64Array(6)); P.plants.push(p);
    }
    P.sway = (J.swing || []).map(s => ({ s, a: rand(-.4, .4), v: 0, l: 1 })); P.level = {}; P.stut = [];
  }

  // ---------------------------------------------------------------- the plants' bones
  const RAD = Math.PI / 180 / 100;
  function pose(P, p, X) {
    const n = p.par.length, B = p.B; if (p.still) { B.set([1, 0, 0, 0, 0, 1, 0, 0]); return; }
    const fps = P.J.fps, cf = ((clock * fps / 3 * .9 + p.ph) % p.nc + p.nc) % p.nc, c0 = Math.floor(cf), c1 = (c0 + 1) % p.nc, ck = cf - c0;
    const live = []; for (const g of wind.gusts.concat(p.own)) { const u = (clock - g.t - (g.at === undefined ? X : 0) / SPEED) * fps * (g.r || 1); if (u > 0 && u < p.ng - 1) live.push(g.a * p.sway, Math.floor(u), u % 1); }
    if (p.own.length && clock - p.own[0].t > 5) p.own.shift();
    for (let b = 0; b < n; b++) {
      let a = (p.calm[b * p.nc + c0] * (1 - ck) + p.calm[b * p.nc + c1] * ck) * p.flip * p.sway * (P.J.air.calm || 1);
      for (let i = 0; i < live.length; i += 3) { const j = b * p.ng + live[i + 1]; a += live[i] * (p.gust[j] * (1 - live[i + 2]) + p.gust[j + 1] * live[i + 2]); }
      const c = Math.cos(a * RAD), s = Math.sin(a * RAD), h = p.head[b], m = p.M[b], q = p.par[b] >= 0 ? p.M[p.par[b]] : null, ex = h[0] - c * h[0] + s * h[1], ey = h[1] - s * h[0] - c * h[1];
      if (q) { m[0] = q[0] * c + q[1] * s; m[1] = -q[0] * s + q[1] * c; m[2] = q[0] * ex + q[1] * ey + q[2]; m[3] = q[3] * c + q[4] * s; m[4] = -q[3] * s + q[4] * c; m[5] = q[3] * ex + q[4] * ey + q[5]; }
      else { m[0] = c; m[1] = -s; m[2] = ex; m[3] = s; m[4] = c; m[5] = ey; }
      B[b * 8] = m[0]; B[b * 8 + 1] = m[1]; B[b * 8 + 2] = m[2]; B[b * 8 + 4] = m[3]; B[b * 8 + 5] = m[4]; B[b * 8 + 6] = m[5];
    }
  }

  // the yard's small sounds (soundworld.js), quiet and seldom: never the same one twice within its own rest
  const said = {};
  function say(name, rest, vol, x) {
    if (!window.SoundWorld || document.hidden || (said[name] || -99) + rest > clock) return;
    said[name] = clock; SoundWorld.cue(name, { vol, pan: clamp((x / 1920 - .5) * 1.4, -.8, .8) });
  }

  // ---------------------------------------------------------------- what a gust sets loose
  const wisps = [], falls = [], puffs = [], PUFF = [.05, .12, .24, .4, .6, .85];     // (the burst's six drawings, seconds)
  let nextClump = 6;
  function spill(a, t) {
    const P = shown; if (!P || !P.live || RM) return; const A = P.J.air;
    if (A.gust[1] < 11 && a > .7) { say("env_gust", 16, .5 + .4 * Math.min(1, a), 700); if (rnd() < .4) say("env_bush", 22, .8, rnd() < .5 ? 150 : 1750); }
    if (A.drift && a > .35) {                                                  // powder running along the ground with the front
      const n = Math.round((2 + 5 * a) * A.drift);
      for (let i = 0; i < n && wisps.length < 26; i++) {
        const nearer = rnd() < .3, z = rnd(), x = rand(-60, wind.span * .96), y = nearer ? rand(70, 150) : A.ground ? rand(A.ground[0], A.ground[1]) : 690 + 330 * z, k = nearer ? rand(.95, 1.35) : .3 + .75 * (y - 690) / 330;
        wisps.push({ near: nearer, x, y, k: k * rand(.85, 1.15), t: t + x / SPEED + rand(.16, .7), life: rand(1.1, 1.7), i: Math.floor(rnd() * 4), v: rand(330, 520) * (.55 + .6 * k), a: nearer ? .85 : .5 + .3 * z, flip: rnd() < .35 ? -1 : 1 });
      }
    }
    if (a > .6 && t > nextClump && P.plants.length) {                          // and now and then a clump knocked off a bough
      const c = P.plants.filter(p => p.it.perch); if (!c.length) return;
      const p = c[Math.floor(rnd() * c.length)], X = near2x(P, p); nextClump = t + rand(6, 13);
      falls.push({ p, at: p.it.perch, t: t + X / SPEED + .42, i: Math.floor(rnd() * (A.clumps || 2)), k: rand(.75, 1.05), r: rand(-.4, .4), done: false });
    }
  }
  const near2x = (P, p) => p.side === "L" ? p.x * S.k / S.u : wind.span + p.x * S.k / S.u;

  // ---------------------------------------------------------------- the frame
  const S = { k: 1, u: 1, px: 0, py: 0 };       // near units -> css px; plate units -> css px; the plate's corner in the canvas
  const HUES = { r: [1, .22, .2], g: [.35, 1, .4], b: [.3, .6, 1], y: [1, .78, .25] };
  function level(P, L) {                         // how bright each light is now (1: as it is painted)
    const t = clock, c = P.level, id = L.id, s = id.charCodeAt(0) + id.length * 7 + id.charCodeAt(id.length - 1);
    if (c[id] !== undefined) return c[id]; let v = 1;
    if (L.kind === "fire") v = .9 + .14 * noise(t * 1.7, 1) + .1 * (noise(t * 6.3, 2) - .5) - .28 * smooth(noise(t * .31, 9), .8, .95);
    else if (L.kind.startsWith("lamp")) v = 1 - .14 * noise(t * 4.1, s) - .4 * clamp(blow(L.at ? L.at[0] : 1500), 0, 1) * noise(t * 13, s + 3);
    else if (L.kind === "haunt") v = .55 + .45 * noise(t * .9, 5) - .5 * smooth(noise(t * .4, 21), .72, .8);
    else if (L.kind === "far") v = .75 + .25 * noise(t * .8, s);
    else if (L.kind === "neon") {
      v = .97 + .03 * Math.sin(t * 61); let q = P.neon || (P.neon = { t: t + rand(3, 9), s: [] });
      if (t > q.t) { q.s = []; let u = t; for (let i = 0, n = 2 + Math.floor(rnd() * 5); i < n; i++) { u += rand(.03, .12); q.s.push(u); u += rand(.03, i === 1 ? .5 : .16); q.s.push(u); } q.t = u + rand(6, 17); }
      for (let i = 0; i < q.s.length; i += 2) if (t > q.s[i] && t < q.s[i + 1]) v = .12;
    }
    if (P.stut.length) for (const u of P.stut) if (t > u && t < u + .07) v *= .25;
    return (c[id] = clamp(v, 0, 1.1));
  }
  const OWNER = { pool: "lamp", post: "lamp", lampR: "lamp", lampL: "lamp2" };     // a spill of light -> the hanging lamp it comes from
  const inHole = (x, y, w, h) => x > hole[0] && x + w < hole[2] && y > hole[1] && y + h < hole[3];
  const WHITE = [1, 1, 1];
  function drawSnow(pl, G, b, band, area, land, tone, mask, add, A = shown.J.air) {
    const g = pl.g, o = pl.snow; if (!b.n) return; pl.use(o, b.b); const u = o.u;
    g.uniform4f(u.area, area[0], area[1], area[2], area[3]); g.uniform4f(u.band, band[0], band[1] * A.fall, band[2], 0); g.uniform4f(u.land, land[0], land[1], land[2], land[3] * (A.smear || 1));
    g.uniform4f(u.hole, hole[0], hole[1], hole[2], hole[3]); g.uniform1f(u.t, clock); g.uniform1fv(u.D, wind.D); g.uniform1fv(u.V, wind.V); g.uniform4fv(u.cell, G.cell);
    g.uniform1i(u.far, 1); g.uniform4f(u.tone, tone[0], tone[1], tone[2], tone[3]); g.uniform4f(u.fmap, 1 / 1920, 1 / 1080, mask ? 1 : 0, 1 - (add || 0));
    g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, pl.ib); let at = 0;
    for (; at < b.n; at += 420) { if (at) { let off = at * 160; o.at.forEach(([, n], i) => { g.vertexAttribPointer(i, n, g.FLOAT, false, o.stride, off); off += n * 4; }); } g.drawElements(g.TRIANGLES, Math.min(420, b.n - at) * 6, g.UNSIGNED_SHORT, 0); }
  }
  function drawMid(P, dt) {
    const J = P.J, R = J.mid, A = J.air, pl = mid, t = clock; if (pl.lost) return;
    pl.inv = P.mid.inv; pl.begin(P.mid.tex[0], P.mid.tex[1]);
    // FAR: stars, then the cloud banks - each a strip of columns, still where the pines hide its root, rippling toward its free end
    for (let i = 0; i < (J.stars || []).length; i++) { const s = J.stars[i]; if (inHole(s[0], s[1], 1, 1)) continue; const v = smooth(noise(t * .55 + i * 3.7, i), .45, .95); if (v > 0) { const k = s[2] * (2.2 + 2.4 * v); pl.box(R.halo, s[0] - k, s[1] - k, k * 2, k * 2, v * .85, 1); } }
    (J.clouds || []).forEach((c, ci) => {
      const r = R[c.s], [x, y, w, h] = c.at, N = 18, kx = w / r[2], ky = h / r[3], gs = clamp(blow(x + w / 2), 0, 1.2);
      const D = u => { const f = Math.pow(c.free > 0 ? u : 1 - u, 1.35); return [f * (13 * Math.sin(t * .19 + ci * 2 + u * 2.6) + 6 * Math.sin(t * .43 + u * 7 + ci) + 9 * gs), f * (5 * Math.sin(t * .31 - u * 5 + ci) + 2.4 * Math.sin(t * .62 - u * 12))]; };
      let p = D(0);
      for (let i = 0; i < N; i++) {
        const u0 = i / N, u1 = (i + 1) / N, n = D(u1), sx = Math.round(r[0] + u0 * r[2]), sw = Math.round(r[0] + u1 * r[2]) - sx, X0 = x + (sx - r[0]) * kx + p[0], X1 = x + (sx + sw - r[0]) * kx + n[0];
        if (!inHole(X0, y, X1 - X0, h)) pl.quad([sx, r[1], sw, r[3]], (X1 - X0 + .5) / sw, (n[1] - p[1]) / sw, 0, ky, X0, y + p[1], 1);
        p = n;
      }
    });
    for (const e of (A.extra || [])) EXTRA[e](P, pl, R, dt);
    pl.flush();
    const lands = A.lands || [[640, 760, 60], [760, 1040, 80]];
    drawSnow(pl, P.mid, P.mid.far, [.4, 26, 5], [-20, 0, 1960, 0], [lands[0][0], lands[0][1], lands[0][2], 1], A.farTone || [.86, .88, 1, .9], true, A.add);
    // MID: each light's unlit look laid over the plate as it sinks, its bloom added as it burns
    P.level = {}; const sw = {};
    for (const o of P.sway) {                                                  // what hangs: a real pendulum, the gusts pushing it
      const L = o.s, w = L.deg * Math.PI / 180, x = L.pivot[0], f = 2 * Math.PI * (A.swing || .42) * Math.sqrt(110 / Math.max(60, L.at[1] + L.at[3] - L.pivot[1]));
      o.v += (-f * f * o.a - .22 * f * o.v + f * f * (.9 * blow(x) + (A.draught || .1) * Math.sin(t * f * .97 + x))) * dt; o.a = clamp(o.a + o.v * dt, -2.2, 2.2); o.ang = o.a * w; if (L.light && Math.abs(o.a) > .8 && o.v * o.a < 0) say("env_lantern", 26, .8, x); if (L.light) sw[L.light] = o;
    }
    for (const L of J.lights) {
      const [x, y, w, h] = L.at; if (inHole(x, y, w, h)) continue;
      // (what a hanging lamp throws on the ground and the walls burns with it, and slides with its swing)
      const own = OWNER[L.id], o = own && sw[own], lv = o ? level(P, { id: own, kind: "lamp", at: [o.s.pivot[0]] }) : level(P, L), dx = o && L.id !== "post" ? -Math.sin(o.ang) * 90 : 0;
      pl.box(R[L.dim], x + dx, y, w, h, clamp(1 - lv, 0, 1));
      if (L.glow) { const G = L.gat, k = L.kind === "neon" ? .2 + .25 * (lv - .9) : L.kind === "haunt" ? .55 * lv : clamp(.1 + (lv - .8) * 1.1, 0, .5); pl.box(R[L.glow], G[0], G[1], G[2], G[3], k * (lv < .3 ? lv : 1), 1); }
    }
    if (J.elf) walker(P, dt);
    const nb = J.bulbs.length;
    if (nb) {                                                                  // the string: chases, twinkles, breathes, in turn
      const ph = t / 11, mode = Math.floor(ph) % 3, sg = P.stut.length ? 1 : 0;
      for (let i = 0; i < nb; i++) {
        const b = J.bulbs[i], one = m => m === 0 ? smooth(Math.sin(t * 3.1 - i * 1.05), -.2, .75) : m === 1 ? smooth(noise(t * .9 + i * 5.3, i), .3, .62) : .5 + .5 * Math.sin(t * 1.3 + i * .22);
        const k = smooth(ph % 1, 0, .07), v = sg ? (Math.floor(t * 9) + i) % 2 : one(mode) * k + one((mode + 2) % 3) * (1 - k);
        pl.box(R[`bulb${i}_off`], b.at[0] - 11, b.at[1] - 14, 22, 28, (1 - v) * .9); pl.box(R.halo, b.at[0] - 27, b.at[1] - 24, 54, 54, v * .62, 1, HUES[b.hue]); pl.box(R.halo, b.at[0] - 9, b.at[1] - 9, 18, 20, v * .6, 1, HUES[b.hue]);
      }
    }
    pl.flush();
    if (J.chimney && R.smoke) smoke(P);
    for (const o of P.sway) {
      const L = o.s, [x, y, w, h] = L.at, [px, py] = L.pivot, r = R[L.s], c = Math.cos(o.ang), s = Math.sin(o.ang), v = L.light ? level(P, { id: L.light, kind: "lamp", at: [px] }) : 1;
      const put = (r, x, y, w, h, al, add) => { const k = w / r[2], q = h / r[3], ox = x - px, oy = y - py; pl.quad(r, c * k, s * k, -s * q, c * q, px + c * ox - s * oy, py + s * ox + c * oy, al, add); };
      if (L.glow) { const G = L.gat, g = clamp(v, 0, 1); put(R[L.glow], G[0], G[1], G[2], G[3], g * g, 1); }
      put(r, x, y, w, h, 1); if (L.light) put(R[L.s + "_off"], x, y, w, h, clamp(1 - v, 0, 1));
    }
        if (stand && J.mid.st_back) { const q = stand; pl.box(R.st_back, q[0], q[1], q[2], q[3], 1); }
    if (J.drips && R.drop) drips(P, pl, R);
    blowWisps(P, pl, R, false); pl.flush();
    drawSnow(pl, P.mid, P.mid.snow, [.72, 52, 13], [-30, 0, 1980, 0], [lands[1][0], lands[1][1], lands[1][2], 1], A.midTone || [1, 1, 1, .95], false, A.add);
  }
  // what only one scene has
  const EXTRA = {
    // the moon's own light, breathing a little as rags of dark cloud cross it
    moon(P, pl, R) {
      const t = clock, k = .3 + .07 * noise(t * .3, 4); pl.box(R.halo, 1509 - 330, 221 - 330, 660, 660, k, 1, [.62, .54, 1]);
      for (let i = 0; i < 3; i++) {
        const r = R[`wisp${i}`], T = 74 + i * 17, u = ((t + i * 31) / T) % 1, x = 1120 + 900 * u, y = [128, 292, 214][i] + 9 * Math.sin(t * .17 + i * 2), w = [330, 390, 250][i], a = smooth(u, 0, .18) * (1 - smooth(u, .8, 1));
        if (!inHole(x - w / 2, y - 40, w, 80)) pl.box(r, x - w / 2, y - w * r[3] / r[2] / 2, w, w * r[3] / r[2], a * .82, 0, [.17, .13, .28]);
      }
    },
    sun(P, pl, R) { const s = P.J.sun, k = .34 + .08 * noise(clock * .5, 6), r = s[2] * 2.6; pl.box(R.halo, s[0] - r, s[1] - r, r * 2, r * 2, k, 1, [1, .5, .14]); },
    // treasure settling: a coin slips off the heap, hops down it and rolls away; a glint pops here and there on the gold
    coins(P, pl, R) {
      const t = clock, U = W / S.k, V = H / S.k, q = P.coins || (P.coins = { next: t + 2, c: [], g: [], gn: t + 1 });
      if (t > q.next) { const right = rnd() < .6; q.c.push({ t, d: -1, x: right ? U - S.bx - rand(56, 92) : S.bx + rand(424, 476), y: V - S.by - rand(94, 108), h: [rand(20, 34), rand(12, 20), rand(7, 12)], w: rand(34, 50), s: rand(7, 11), k: rand(.8, 1.1) }); q.next = t + rand(3.5, 9); }
      for (let i = q.c.length - 1; i >= 0; i--) {
        const c = q.c[i]; let u = t - c.t, x = c.x, y = c.y, sp = 0; const slip = .55;
        if (u < slip) { const e = u / slip; x += c.d * 26 * e * e; y += 22 * e * e; sp = e * .4; }
        else {
          x += c.d * 26; y += 22; u -= slip; let n = 0; const G = 900;
          for (; n < 6; n++) { const h = c.h[Math.min(n, 2)], up = Math.sqrt(2 * h / G), dn = Math.sqrt(2 * (h + 30) / G), T = up + dn; if (u < T) { const v = u - up; x += c.d * c.w * u / T; y += -h + .5 * G * v * v; sp = Math.abs(v) * G / 400; break; } u -= T; x += c.d * c.w; y += 30; }
          if (n === 6 || y > V + 40) { q.c.splice(i, 1); continue; }
        }
        const a = (t - c.t) * c.s * (sp > .4 ? 1 : .15), f = Math.cos(a), r = R[Math.abs(f) > .82 ? "coin0" : Math.abs(f) > .45 ? "coin1" : "coin2"]; pl.turn(r, x, y, c.k * .72, a * .35, 1, 0, null, null, f < 0 ? -1 : 1);
      }
      if (t > q.gn) { const right = rnd() < .5; q.g.push({ t, x: right ? U - S.bx - rand(20, 330) : S.bx + rand(10, 520), y: V - S.by - rand(20, 130), k: rand(.5, 1) }); q.gn = t + rand(.35, 1.3); }
      for (let i = q.g.length - 1; i >= 0; i--) { const g = q.g[i], u = (t - g.t) / .55; if (u >= 1) { q.g.splice(i, 1); continue; } const e = Math.sin(u * 3.1416); pl.turn(R.fl3_0, g.x, g.y, g.k * e * .95, u * 1.1, 1, .6, [1, 1, .9]); pl.box(R.fl5_1, g.x - 60 * g.k * e, g.y - 9, 120 * g.k * e, 18, .5 * e, 1); }
    },
  };

  // someone inside walks past the big window: the window's own unlit look, seen only through his shadow, so the bars stay
  let elf = null, nextElf = 9;
  function walker(P, dt) {
    const L = P.J.lights.find(l => l.id === "win"); if (!L) return; const t = clock, [x, y, w, h] = L.at;
    if (!elf) { if (t < nextElf) return; elf = { d: rnd() < .5 ? 1 : -1, x: 0, stop: rnd() < .45 ? rand(.35, .65) : 0, s: 0 }; }
    const R = P.J.mid, Hh = h * 1.02, path = w + Hh * .8, rest = elf.stop && elf.x / path > elf.stop && elf.s < 2.4;
    if (rest) elf.s += dt; else elf.x += 46 * dt; if (elf.x > path) { elf = null; nextElf = t + rand(24, 60); return; }
    const u = elf.x / path, f = rest ? 8 : Math.floor(elf.x / (Hh * .7) * 8) % 8, r = R["elf" + f], k = Hh / r[3], ew = r[2] * k, cx = elf.d > 0 ? x - Hh * .4 + elf.x : x + w + Hh * .4 - elf.x, x0 = cx - ew / 2, y0 = y + h - Hh * .98 + (rest ? 0 : Math.abs(Math.sin(elf.x / (Hh * .7) * 6.283)) * 1.6);
    const D = R[L.dim], ix = Math.max(x, x0), iy = Math.max(y, y0), jx = Math.min(x + w, x0 + ew), jy = Math.min(y + h, y0 + Hh); if (jx <= ix) return;
    const sx = D[2] / w, sy = D[3] / h, E = X => { const v = clamp((X - x0) / ew, 0, 1); return (r[0] + (elf.d > 0 ? v : 1 - v) * r[2]) * mid.inv[0]; }, V = Y => (r[1] + clamp((Y - y0) / Hh, 0, 1) * r[3]) * mid.inv[1];
    mid.box([D[0] + (ix - x) * sx, D[1] + (iy - y) * sy, (jx - ix) * sx, (jy - iy) * sy], ix, iy, jx - ix, jy - iy, .82, 0, null, [1, E(ix), V(iy), E(jx), V(iy), E(ix), V(jy), E(jx), V(jy)]);
  }

  // the icicles over the warm windows melt: a bead swells on a tip, sags, lets go, falls faster and faster and spats in the snow
  // (NOG BOMB's eaves: cream, bigger and slower). air.drip = [least, most seconds to swell, size, how hard it falls]
  function drips(P, pl, R) {
    const t = clock, [a, b, k, G] = P.J.air.drip || [2.6, 5.4, .37, 760], D = P.drops || (P.drops = P.J.drips.map(() => ({ t: t + rand(0, 7), g: rand(a, b) })));
    P.J.drips.forEach(([x, y, foot], i) => {
      const d = D[i], u = t - d.t; if (u < 0 || inHole(x - 6, y, 12, 12)) return;
      const lay = (r, kx, ky, top, al) => pl.quad(r, kx, 0, 0, ky, x - r[2] * kx / 2, top - 16.6 * ky, al);
      if (u < d.g) { const v = u / d.g, q = k * Math.pow(Math.min(1, v * 1.15), .7); lay(R.drop, q, q * (1 + .4 * v * v), y - 4, 1); return; }
      const f = u - d.g, fall = Math.sqrt(2 * Math.max(1, foot - y - 24 * k) / G);
      if (f < fall) { const s = smooth(G * f, 130, 420), yy = y - 4 + .5 * G * f * f; lay(R.drop, k * (1 - .12 * s), k * (1.4 + .2 * s), yy, 1 - s); lay(R.drop_s, k * .9, k * (1.4 + .5 * s), yy, s); return; }
      if (f < fall + .13) { const q = (f - fall) / .13; lay(R.drop, k * (1.5 + .9 * q), k * .42 * (1 - .6 * q), foot - 6 * k, 1); return; }
      d.t = t + rand(1.5, 9); d.g = rand(a, b);
    });
  }

  const SM = 26, smokeV = new Float32Array((SM * 2) * 5), lean = new Float32Array(SM);
  function smoke(P) {
    const pl = mid, g = pl.g, [cx, cy, cw] = P.J.chimney, A = P.J.air, L = (A.smoke && A.smoke[2]) || 235, r = P.J.mid.smoke, t = clock;
    // the wind at the flue leans the foot of the column first and the lean climbs it
    const w0 = .1 + .1 * noise(t * .2, 7) + Math.min(.55, A.wind / 330) + .6 * clamp(blow(cx), -.2, 1.2); lean[0] += (w0 - lean[0]) * .3; for (let i = SM - 1; i > 0; i--) lean[i] += (lean[i - 1] - lean[i]) * .62;
    let x = cx, y = cy; const seg = L / (SM - 1);
    for (let i = 0; i < SM; i++) {
      const a = i / (SM - 1), k = 1.12 * Math.tanh(lean[i] * (.35 + a)) + .05 * Math.sin(t * .8 - a * 5) * a, wd = cw * (.56 + .72 * a) * (.94 + .06 * Math.sin(t * 1.1 - a * 9));
      if (i) { x += seg * Math.sin(k * 1.15); y -= seg * Math.cos(k * 1.15); }
      const nx = Math.cos(k * 1.15) * wd, ny = Math.sin(k * 1.15) * wd, o = i * 10, v = a * L / 250 - t * .13;
      smokeV.set([x - nx, y - ny, 0, v, a, x + nx, y + ny, 1, v, a], o);
    }
    pl.use(pl.smoke, pl.sb); g.bufferData(g.ARRAY_BUFFER, smokeV, g.DYNAMIC_DRAW);
    const S = pl.inv, ink = A.ink || [.1, .1, .18]; g.uniform4f(pl.smoke.u.cell, r[0] * S[0], r[1] * S[1], r[2] * S[0], r[3] * S[1]); g.uniform4f(pl.smoke.u.ink, ink[0], ink[1], ink[2], (A.smoke && A.smoke[0]) || .9); g.uniform2f(pl.smoke.u.drift, 0, (-t * 30) % 512);
    g.drawArrays(g.TRIANGLE_STRIP, 0, SM * 2);
  }

  // powder running along the ground: drawn on from its tail and off again like a brush stroke, smeared while it is fast
  function blowWisps(P, pl, R, isNear) {
    const t = clock, y0 = isNear ? (H / S.k) : 0;
    for (let i = wisps.length - 1; i >= 0; i--) {
      const w = wisps[i], u = (t - w.t) / w.life; if (u >= 1) { if (w.near === isNear) wisps.splice(i, 1); continue; } if (u <= 0 || w.near !== isNear) continue;
      const e = 1 - Math.pow(1 - u, 1.9), x = w.x + w.v * w.life * e * .62, sp = 1 - u, r = R[`wisp${w.i}`], s = R[`wisp${w.i}_s`], k = w.k * .92 * (isNear ? 1 : 2);   // (the mid atlas holds them at half size)
      if (!r) return; const y = (isNear ? y0 - w.y : w.y) - Math.sin(u * 3.1) * 12 * w.k, b = smooth(sp, .35, .85) * .75, pen = u * 2.05, m = [2, 0, pen, 1, pen, 0, pen, 1, pen];
      if (!isNear && inHole(x - 120 * k, y - 20, 240 * k, 40)) continue;
      const fl = w.flip, al = w.a; pl.quad(r, k, 0, 0, k * fl, x - r[2] * k / 2, y - r[3] * k * fl / 2, al * (1 - b), 0, null, m); pl.quad(s, k, 0, 0, k * fl, x - s[2] * k / 2, y - s[3] * k * fl / 2, al * b, 0, null, m);
    }
  }

  // The snow over his soles. His big acts are drawings of their own with a stance of their own (charrig.js slots.fig), so the
  // banks lie where that drawing's feet are: [middle, width] in the rig's px (rig.json contact.spots; it is shown mirrored).
  // A new stance pushes its banks up as the feet come down; the old ones sink back.
  const HOOVES = [[136, 96], [374, 90], [722, 96]];
  const FEET = { main: [[180, 300], [745, 290]], lean: [[17, 260], [894, 330]], laugh: [[185, 260], [820, 330]], rain: [[51, 270], [1029, 290]], whip: [[-137, 190], [932, 360]], rodeo: [[119, 150], [731, 170]] };
  const stance = { fig: "", since: -9, was: "", look: 0 };
  function banks(pl, r, t) {
    if (t - stance.look > .09 || t < stance.look) { stance.look = t; const f = (window.Yeti && Yeti.fig && Yeti.fig()) || "main"; if (f !== stance.fig) { stance.was = stance.fig; stance.fig = f; stance.since = t; } }
    const [cx, foot, u] = stand.feet, age = t - stance.since;
    const lay = (fig, up) => {
      if (!FEET[fig] || up <= .02) return;
      const put = (x, w, tall, i) => {                                         // two of them, one turned round, meeting under the arch of the boot
        const X = cx - (x - 630) * u, k = w * u * .86 / r[2], ky = k * tall * up; pl.quad(r, -k * .92, 0, 0, ky * .9, X + w * u * .7, foot - r[3] * ky * .9 * .7, 1); pl.quad(r, k, 0, 0, ky, X - w * u * .72, foot - r[3] * ky * (i & 1 ? .74 : .68), 1);
      };
      FEET[fig].forEach((f, i) => put(f[0], f[1], fig === "rodeo" ? 1.15 : 1, i)); if (fig !== "rodeo") HOOVES.forEach((f, i) => put(f[0], f[1], 1.1, i));
    };
    if (age < .3) lay(stance.was, 1 - smooth(age, 0, .3));
    lay(stance.fig, age > .5 || !stance.was ? 1 : 1.16 * smooth(age, 0, .14) - .16 * smooth(age, .16, .42));
  }

  function drawNear(P, dt) {
    const J = P.J, R = J.nearAtlas, pl = near, g = pl.g, t = clock, U = W / S.k, V = H / S.k; if (pl.lost) return;
    pl.inv = P.near.inv; pl.view = S.nv; pl.begin(P.near.tex[0]);
    if (stand && R.bank) { banks(pl, R.bank, t); pl.flush(); }
    // the plants, back to front
    pl.use(pl.skin, P.plants[0].vb); const o = pl.skin, a = S.nv;
    for (const p of P.plants) {
      if (S.tight && p.side === "R" && p.it.y > 40) continue;                  // (a squarer window: Santa is small and close to the corner - only the low plants)
      const X = near2x(P, p); pose(P, p, X); g.bindBuffer(g.ARRAY_BUFFER, p.vb); let off = 0; o.at.forEach(([, n], i) => { g.vertexAttribPointer(i, n, g.FLOAT, false, o.stride, off); off += n * 4; });
      g.uniform4f(o.u.view, a[0], a[1], a[2] + (p.side === "R" ? U - 2 * S.bx : 0) * a[0] + S.bx * a[0], a[3] + (V - S.by) * a[1]); g.uniform4fv(o.u.B, p.B);
      g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, p.ib); g.drawElements(g.TRIANGLES, p.n, g.UNSIGNED_SHORT, 0);
    }
    // a clump knocked off a bough: it slides a hand's width with the dipping branch, falls, and bursts on the drift
    for (let i = falls.length - 1; i >= 0; i--) {
      const f = falls[i], u = t - f.t; if (u < 0) continue; const p = f.p, ox = p.side === "R" ? U - S.bx : S.bx, oy = V - S.by, r = R[`clump${f.i}`], s = R[`clump${f.i}_s`]; if (!r) { falls.splice(i, 1); continue; }
      const b = p.M[Math.min(p.M.length - 1, 2)], hx = b[0] * f.at[0] + b[1] * f.at[1] + b[2], hy = b[3] * f.at[0] + b[4] * f.at[1] + b[5];
      if (!f.x) { f.x = ox + hx; f.y = oy + hy; f.g = oy - rand(18, 46); p.own.push({ t, a: -.42, at: 0, r: 1.25 }); }   // (the bough springs up, rid of it)
      const sl = Math.min(u, .16), fall = Math.max(0, u - .16), y = f.y + sl * 60 + 560 * fall * fall, x = f.x + sl * 90 + fall * 70, v = 1120 * fall, bl = smooth(v, 90, 420);
      if (y >= f.g) { say("env_clump", 3, .9, x * S.k / S.u); falls.splice(i, 1); puffs.push({ x, y: f.g, t, k: f.k }); continue; }
      const al = smooth(u, 0, .05), an = 1.57 - .1; pl.turn(r, x, y, f.k * .9, f.r + fall * 1.5, al * (1 - bl)); pl.turn(s, x, y, f.k * .9, an, al * bl);
    }
    for (let i = puffs.length - 1; i >= 0; i--) {
      const f = puffs[i], w = t - f.t, n = PUFF.findIndex(v => w < v), u = w * 9; if (n < 0) { puffs.splice(i, 1); continue; }   // (thrown up fast, torn apart slowly)
      const r = R[`puff${n}`], k = f.k * .92 * (1 + .1 * Math.min(1, u / 2)); if (r) pl.quad(r, k, 0, 0, k, f.x - r[2] * k / 2 + u * 3, f.y - r[3] * k * .965, 1);
    }
    for (const e of (J.air.extraNear || [])) EXTRA[e](P, pl, R, dt);
    blowWisps(P, pl, R, true); pl.flush();
    const A = J.air, keep = hole; hole = S.nh; drawSnow(pl, P.near, P.near.snow, [1.35, 120, 34], [-60, -40, U + 120, 0], [V + 60, V + 90, 1, 1], A.nearTone || [1, 1, 1, .92], false, A.add); hole = keep;
  }

  // ---------------------------------------------------------------- the clock
  let timer = 0, raf = 0, last = 0;
  const hidden = () => document.hidden || document.body.classList.contains("features-up") && !document.documentElement.classList.contains("biwall");
  const idle = () => document.hidden || holds.size || !shown || !shown.live || document.body.classList.contains("features-up") && !document.documentElement.classList.contains("biwall") || covers.some(i => { const e = document.getElementById(i); return e && !e.hidden; });
  function tick(ts) {
    raf = 0; if (idle()) { last = 0; timer = setTimeout(next, 250); return; }
    const dt = last ? Math.min(.1, (ts - last) / 1000) : TICK / 1000; last = ts; clock += dt; if (shown.stut.length && clock > shown.stut[shown.stut.length - 1] + .2) shown.stut.length = 0;
    aside(); moveWind(dt); drawMid(shown, dt); drawNear(shown, dt);
    raf = FrameLoop.raf(tick, TICK - (performance.now() - ts));
  }
  const next = () => { timer = 0; if (!raf) raf = requestAnimationFrame(tick); };
  function kick() { if (!mid || RM) { if (mid && shown && shown.live) { drawMid(shown, 0); drawNear(shown, 0); } return; } if (!timer && !raf) next(); }

  // ---------------------------------------------------------------- a phone: one light layer of snow over the flat picture
  // [flakes, fall, wind, size, colour, light]: dust in the cellar, embers over the still
  const THIN = { base: [34, 46, 10, [5, 11], [1, 1, 1, .9], 0], snowed: [90, 120, 150, [5, 13], [1, 1, 1, .95], 0], naughty: [18, 32, 8, [5, 10], [.82, .76, 1, .85], 0], stash: [16, 7, 4, [3, 6], [1, .84, .5, .7], .8], nog: [22, -40, 22, [3, 7], [1, .62, .2, 1], .8] };
  async function thinSnow() {
    const im = await bitmap(BASE + "flakes.webp"), pl = await Load.gpu(async () => { const p = new Plane("scthin"); await p.ready; return p; }), far = document.createElement("canvas"); far.width = far.height = 1;
    pl.cv.style.cssText = "position:absolute;inset:0;width:100%;height:100%;pointer-events:none"; (front || host).appendChild(pl.cv);
    const G = { tex: pl.texture(im), far: pl.texture(far, 1), cell: new Float32Array(72) }, bands = {}; pl.inv = [1 / 360, 1 / 240]; thin = { world: now };
    for (let i = 0; i < 18; i++) G.cell.set([(i % 3) * 120 / 360, Math.floor(i / 3) * 40 / 240, 120 / 360, 40 / 240], i * 4);
    let t = 0, last = 0;
    const draw = ts => {
      setTimeout(() => requestAnimationFrame(draw), 34);
      if (document.hidden || pl.lost || document.body.classList.contains("features-up") || covers.some(i => { const e = document.getElementById(i); return e && !e.hidden; })) { last = 0; return; }
      const dt = last ? Math.min(.1, (ts - last) / 1000) : .033; last = ts; t += dt; const c = THIN[thin.world] || THIN.base, w = innerWidth, h = innerHeight; pl.size(w, h); pl.view = [2 / w, -2 / h, -1, 1];
      for (let i = 0; i < 17; i++) { wind.V[i] = c[2] * (1 + .6 * Math.sin(t * .23)); wind.D[i] += wind.V[i] * dt; }
      const b = bands[thin.world] || (bands[thin.world] = flakes(pl, c[0], c[3], [.6, 1])); clock = t; hole = [0, 0, 0, 0]; pl.begin(G.tex, G.far); drawSnow(pl, G, b, [1, c[1], 12], [-20, 0, w + 40, 0], [h, h + 30, 1, 1], c[4], false, c[5], { fall: 1 });
    };
    requestAnimationFrame(draw);
  }

  // ---------------------------------------------------------------- layout
  function layout() {
    if (!host || !mid) return;
    const b = host.getBoundingClientRect(), w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; W = w; H = h;
    const dpr = clamp(window.devicePixelRatio || 1, 1, 1.25), cw = Math.round(w * dpr), ch = Math.round(h * dpr); mid.size(cw, ch); near.size(cw, ch);
    // the plate covers the box (background-size: cover, centred)
    const u = Math.max(w / 1920, h / 1080), ox = (w - 1920 * u) / 2, oy = (h - 1080 * u) / 2; S.u = u; S.px = ox; S.py = oy;
    mid.view = [2 * u / w, -2 * u / h, 2 * ox / w - 1, 1 - 2 * oy / h];
    // the near corners: in the window's own corners (the canvas bleeds past them as the plate does), sized by its height
    const vw = innerWidth, vh = innerHeight; S.k = Math.min(vh / 1080, vw / 1500); S.tight = vw < vh * 1.55; S.bx = (w - vw) / 2 / S.k; S.by = (h - vh) / 2 / S.k; S.nv = [2 * S.k / w, -2 * S.k / h, -1, 1]; near.view = S.nv; wind.span = 1920;
    const fr = document.getElementById("paintframe"), f = fr && fr.getBoundingClientRect(), bx = (w - vw) / 2, by = (h - vh) / 2;
    if (f && f.width > 0 && f.width < vw) {                                    // nothing is drawn behind the board
      const i = [f.left + f.width * .035, f.top + f.height * .13, f.right - f.width * .035, f.bottom - f.height * .05].map((v, j) => v + (j % 2 ? by : bx));
      S.hole = [i.map((v, j) => (v - (j % 2 ? oy : ox)) / u), i.map(v => v / S.k)];
    } else S.hole = null;
    aside();
    if (at0) standAt(at0); kick();
  }
  // on a bonus's title the board has stepped aside (html.biwall): the sky and the snow behind it are in sight then
  const NONE = [0, 0, 0, 0];
  function aside() { const h = document.documentElement.classList.contains("biwall") ? null : S.hole; hole = h ? h[0] : NONE; S.nh = h ? h[1] : NONE; }
  // where Santa stands (window px, from placeYeti): his shadow and tracks lie under him, the drift over his boots
  let at0 = null;
  function standAt(r) {
    at0 = r; if (!r || !mid || !shown || !shown.J) { stand = null; return; }
    const g = shown.J.stage; if (!g) { stand = null; return; }
    const bx = (W - innerWidth) / 2, by = (H - innerHeight) / 2, w = r.width, box = q => [r.left + bx + q[0] * w, r.top + r.height + by + q[1] * w, q[2] * w, q[3] * w];
    const a = box(g.back); stand = [(a[0] - S.px) / S.u, (a[1] - S.py) / S.u, a[2] / S.u, a[3] / S.u];
    stand.feet = [(r.left + bx + w / 2) / S.k, (r.top + r.height + by) / S.k, r.height / 1.04 / 1521 / S.k];   // his middle, the line he stands on, one px of the rig
  }

  // ---------------------------------------------------------------- the doors
  // the plate: the base scene's is #bgwall's own background, a bonus's lies over it (#bgalt); only one of them is ever drawn
  let alt = null;
  function plate(w) {
    if (MOB) document.documentElement.style.setProperty("--menubg", `url("${BASE}${w}/blur.webp")`);   // (behind a phone's menus: panels.css)
    if (!alt) { if (w === "base") return; alt = document.createElement("div"); alt.id = "bgalt"; alt.setAttribute("aria-hidden", "true"); host.insertBefore(alt, host.firstChild); }
    const on = w !== "base"; if (on) alt.style.setProperty("--alt", `url("${plateOf(w)}")`); else alt.style.removeProperty("--alt");
    alt.classList.toggle("on", on); host.classList.toggle("altup", on);
  }
  function swap(P) {
    shown = P; wind.cfg = P.J.air; wind.gusts.length = 0; wisps.length = falls.length = puffs.length = 0; elf = null; nextElf = clock + rand(6, 14); wind.next = clock + rand(1, 2.5); nextClump = clock + 3;
    if (at0) standAt(at0); if (!hidden()) { drawMid(P, 0); drawNear(P, 0); }                 // (its first frame is there with its plate, not a tick later)
    mid.cv.style.visibility = near.cv.style.visibility = "visible"; kick();
  }
  // the word has been given: plate and life change in the same step. Pictures not in yet (a very slow line): the plate alone,
  // never the old scene's bushes over it, and the rest as soon as it is there
  function show(w) {
    now = w; if (host) plate(w); if (thin) thin.world = w; if (MOB || !mid) return load(w);
    const P = worlds.get(w); if (P && P.live) { if (P !== shown) swap(P); return Promise.resolve(P); }
    shown = null; mid.cv.style.visibility = near.cv.style.visibility = "hidden";
    return load(w).then(P => { if (now === w && P.live && P !== shown) swap(P); return P; });
  }
  let started = null, planes = Promise.resolve();
  function start(h, n) {
    if (started) return started; host = h; front = n;
    if (!MOB) { load(now); planes = Load.gpu(setUp); }                          // (the pictures are asked for at once, the card once the ident lies still)
    if (MOB && !RM) thinSnow().catch(() => { /* no snow on this phone */ });
    started = planes.then(() => (mid || MOB ? show(now) : null)).then(P => { layout(); return P && P.J || {}; });
    // the other worlds' files into the browser's cache once the game is in (not decoded, not held)
    if (!MOB) for (const w of ["snowed", "stash", "naughty", "nog"]) Load.later(5, ["scene.json", "mid.webp", "near.webp", "far.webp"].map(f => `${BASE}${w}/${f}`));
    return started;
  }
  async function setUp() {
    try {
      const st = document.createElement("style");
      st.textContent = "#scmid,#scnear{position:absolute;pointer-events:none;display:block;visibility:hidden}#scmid{inset:0;width:100%;height:100%;z-index:3}#scnear{inset:-4%;width:108%;height:108%;z-index:3}body.features-up #scnear{visibility:hidden!important}";
      document.head.appendChild(st); const a = new Plane("scmid"), b = new Plane("scnear"); await Promise.all([a.ready, b.ready]); mid = a; near = b; host.appendChild(mid.cv); (front || host).appendChild(near.cv);
      new ResizeObserver(layout).observe(host); addEventListener("resize", layout); document.addEventListener("visibilitychange", () => { last = 0; kick(); }); layout();
    } catch (e) { console.warn("scenery: flat picture only -", e.message); mid = near = null; }
  }
  document.addEventListener("world:will", e => e.detail.wait(load(e.detail.to)));
  document.addEventListener("world:cover", e => show(e.detail.to));
  document.addEventListener("world:did", e => { for (const w of [...worlds.keys()]) if (w !== e.detail.to) release(w); });

  function surge() { if (!shown || !shown.stut) return; let u = clock; shown.stut = []; for (let i = 0; i < 7; i++) { u += rand(.05, .2); shown.stut.push(u); } if (!RM) gust(.8); }
  // the light of each scene on Santa, his ground and his shadow (Yeti.mood)
  const MOODS = { base: { body: "#cfcbe0", ground: "#c1c7cd", shade: "#b9c4ee", snow: "#f2f0fe", flakes: 7 }, snowed: { body: "#c3d0e2", ground: "#c6c7cd", shade: "#cce2f9", snow: "#f4faff", flakes: 20 },
                  naughty: { body: "#b7a9d4", ground: "#9bb1cd", shade: "#b0a2e6", snow: "#d9cffd", flakes: 5 }, nog: { body: "#e8c9b4", ground: "#c1c5cd", shade: "#e2a88a", snow: "#ffe3cc", flakes: 0 }, stash: { body: "#e6d2b4", ground: "#c4cbc2", shade: "#a08058", snow: "#ffe9b0", flakes: 0 } };
  window.Scenery = { start, show, load, release, layout, gust: a => gust(a === undefined ? 1 : a), surge, hold: (why, on) => { if (on) holds.add(why); else holds.delete(why); kick(); }, stand: standAt, EXTRA,
                     get world() { return now; }, get drawn() { return MOB ? "phone" : shown ? shown.w : "none"; }, get ready() { return started; }, set clock(v) { clock = v; }, get clock() { return clock; }, _: { worlds, wind, S, wisps, falls, puffs, soon: () => { nextElf = nextClump = 0; if (shown) shown.drops = null; }, step: dt => { clock += dt; moveWind(dt); drawMid(shown, dt); drawNear(shown, dt); } },   // (QA: tools/slayride/qa)
                     debugPics: () => [...worlds.keys()].flatMap(w => ["mid.webp", "near.webp", "far.webp"].map(f => BASE + w + "/" + f)) };
  window.Layers = { start, layout, mood: w => MOODS[w] || MOODS.base, stand: standAt, get config() { return shown && shown.J; }, get ready() { return started; } };
  window.SceneFX = { start() {}, layout() {}, surge };
})();
