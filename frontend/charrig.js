/* Live cut-out character rigs (High Peaks, 2026-11-19; ported from Voodoo on Bourbon's charrig.js).

   A character made and animated in Blender (tools/highpeaks/yeti/yeti_rig.py) and packed by yeti_pack.py comes as a
   rig, not baked frames: its pieces (an atlas per density, a mesh per piece, 4 bone weights per vertex) and, for every
   clip, each bone's 2D transform on every frame Blender keyed (30 a second). The page poses the meshes itself every
   screen refresh, easing the bones between Blender's frames on a Catmull-Rom curve - smooth at 60, 120 or 165 Hz,
   and a few MB rather than hundreds of frames.

   Live effects (2026-11-20, owner: "the flame coming from the joint ... it's floating"): the joint's ember, the smoke
   curling off it, the puffs he exhales and the sweat on his brow are NOT keyed sprites. They hang off points on his
   bones (rig.json "points": a bone and a spot in the rest drawing) and are placed from the very bone transforms the
   meshes are skinned with, every frame - through Catmull-Rom easing and clip cross-fades alike - so the ember sits
   on the joint's lit tip, a wisp leaves from it and an exhale from his lips. Sparks and kicked-up snow are keyed in
   Blender (rig.json clips[].fx).

   CharRig.make({ host, base, flip, headroom, maxFps, reducedMotion }) -> Promise<player | null>
     host      the element he stands in: he is sized by its HEIGHT (his standing figure = height / headroom) and stands
               on its bottom edge, centred; his canvas runs past the box at the sides and above it (smoke, sparks,
               arms thrown up), never shrinking him
     base      the rig's folder ("assets/santa/rig/")
     flip      mirror him (he faces a little to the viewer's left as drawn)
     move      (2026-12-17) a piece drawn in one place shown in another, along the ground: { parts: [names], prefix: every
               part whose name starts with it too, bone: a
               prefix (contact spots on its bones go with it), spots: [the x of contact spots without a bone that go
               with it], a: 1 or -1 (-1: turned round), b: art px } - each of its points x -> a*x + b in the art
   player = { play(clip, {hold}), idle(), length(clip), has(clip), state(), resize(), destroy(), canvas,
              pose(clip, f), resume(), only(names), point(name),   (the last four for QA)
              face(look, ms), faces(), seed(n), releases(clip), clipPoint(name, clip, f), blink(), faceState() }
     play     cuts to a clip from whatever pose is showing, the two poses eased across the rig's `cut` frames; a
              one-shot goes back to the idle by itself; a looping clip asked with {hold: true} loops until told
     idle     back to the idle loop (eased)
   null when Pixi or WebGL is not there, or the rig fails to load - the page carries on without him, nothing thrown,
   nothing in the console but one warning for a missing file. With reduced motion he stands still on his first pose. */
(function () {
  "use strict";
  const CR = (window.CharRig = {});

  const catmull = (p0, p1, p2, p3, t) => {
    const t2 = t * t, t3 = t2 * t;
    return .5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (3 * p1 - p0 - 3 * p2 + p3) * t3);
  };
  const ease = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };
  const image = url => new Promise((ok, no) => {
    const im = new Image();
    im.decoding = "async"; im.fetchPriority = "high";
    im.onload = () => ok(im);
    im.onerror = () => no(new Error(url + " did not load"));
    im.src = url;
  });
  const bytes = url => fetch(url, { priority: "high" }).then(r => { if (!r.ok) throw new Error(url + " -> HTTP " + r.status); return r.arrayBuffer(); });
  const webgl = () => {
    try {
      const c = document.createElement("canvas");
      return !!(c.getContext("webgl2") || c.getContext("webgl"));
    } catch (e) { return false; }
  };

  async function load(base, figurePx) {
    const r = await fetch(base + "rig.json", { priority: "high" });
    if (!r.ok) throw new Error(base + "rig.json -> HTTP " + r.status);
    const man = await r.json();
    const want = figurePx / man.rest_height;                 // texels per art px that draw him a texel per screen px
    const D = man.densities.find(d => d.d >= want) || man.densities[man.densities.length - 1];
    const [geo, clips, pages] = await Promise.all([bytes(base + man.geo), bytes(base + man.clips_bin),
      Promise.all(D.pages.map(p => image(base + p)))]);
    return { man, D, geo, clips: clipData(man, clips), pages };
  }
  // the clips as floats: stored as they are, or as int16 (rig.json clips_q: [scale of a,b,c,d, scale of tx,ty] - half
  // the bytes); each clip's "o" then counts float32 bytes again, as sample() reads it
  const clipData = (man, buf) => {
    if (!man.clips_q) return new Float32Array(buf);
    const q = new Int16Array(buf), out = new Float32Array(q.length), qa = man.clips_q[0], qt = man.clips_q[1];
    for (let i = 0; i < q.length; i++) out[i] = q[i] * (i % 6 < 4 ? qa : qt);
    for (const C of Object.values(man.clips)) C.o *= 2;
    return out;
  };

  // the room his canvas has round his box: a fraction of the box's height each side, above and below
  const ROOM = { side: .42, top: .3, bottom: .12 };

  // The page scales its layout to the window (#app's --fit), so the host's layout height is not what the screen
  // shows: a phone drew him on a 2316 x 1916 antialiased buffer, from a 4096 x 2048 atlas, for a figure ~500 px
  // tall (2026-11-23: an iPhone showed smeared texture beside and under the board). His canvas and his atlas are
  // now sized by the pixels he really covers.
  const shownScale = host => {
    const h = host.clientHeight;
    const k = h ? host.getBoundingClientRect().height / h : 1;
    return k > 0 && isFinite(k) ? k : 1;
  };
  const MAX_DPR = 2;
  const resFor = host => Math.max(.5, Math.min(MAX_DPR, (window.devicePixelRatio || 1) * shownScale(host)));

  // his contact shadow: one soft disc, drawn flat on the snow under him
  let shadowCv = null;
  const shadowCanvas = () => {
    if (shadowCv) return shadowCv;
    const N = 128, cv = document.createElement("canvas");
    cv.width = cv.height = N;
    const g = cv.getContext("2d"), rg = g.createRadialGradient(N / 2, N / 2, 0, N / 2, N / 2, N / 2);
    rg.addColorStop(0, "rgba(255,255,255,1)");
    rg.addColorStop(.55, "rgba(255,255,255,.62)");
    rg.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = rg; g.fillRect(0, 0, N, N);
    return (shadowCv = cv);
  };
  // a contact shadow: dense where the sole meets the snow, feathering out to nothing (no edge to read as a disc)
  let contactCv = null;
  const contactCanvas = () => {
    if (contactCv) return contactCv;
    const N = 128, cv = document.createElement("canvas");
    cv.width = cv.height = N;
    const g = cv.getContext("2d"), rg = g.createRadialGradient(N / 2, N / 2, 0, N / 2, N / 2, N / 2);
    for (const [t, a] of [[0, 1], [.25, .86], [.5, .5], [.75, .17], [1, 0]]) rg.addColorStop(t, `rgba(255,255,255,${a})`);
    g.fillStyle = rg; g.fillRect(0, 0, N, N);
    return (contactCv = cv);
  };

  // his shadow as the scene draws shadows: one flat ellipse with a crisp edge
  let flatCv = null;
  const flatShadowCanvas = () => {
    if (flatCv) return flatCv;
    const cv = document.createElement("canvas");
    cv.width = 512; cv.height = 96;
    const g = cv.getContext("2d");
    g.fillStyle = "#fff"; g.beginPath(); g.ellipse(256, 48, 252, 45, 0, 0, 6.2832); g.fill();
    return (flatCv = cv);
  };

  /* Faces (2026-12-17, owner: "make santa claus blink and the dog blink and give thme some different facial
     expressions"). rig.json "face" (tools/slayride/chars/char_rig.py FACE): face bones after the clips' bones, posed
     here every frame - never keyed - so an expression eases in and out over any clip and the blinks come at random:
       channels   expressions (s_grin, s_jaw, s_surprise, s_scowl, s_squint; b_happy, b_jaw, b_alert, b_growl), each a
                  set of face-bone moves (turn, shift, scale about the bone's head); weights add up
       clips      each clip's channel keys [[frame, weight]] (linear), cross-faded with the clip's own fade
       presets    looks the page may hold over any clip (player.face)
       blink      per face: every [a, b] ms, now and then twice, its own seeded random (player.seed); a blink pulls the
                  brows down a touch too, and a squint channel brings the lids part way
       lids       the painted shut lids: each lid bone presses its lid up to the eye's top edge when open (its column
                  weights), drops it when shut; drawn only while shut at all
       groups     the face pieces (rig.json parts[].fv) are the drawing itself: shown only while their face moves, so a
                  face at rest costs no skinning at all
     M: every bone's affine (clip bones sampled, then these written after them). */
  const faceRig = (man, M) => {
    const F = man.face, nc = F.channels.length, nd = F.drive.length, nw = F.who.length;
    const W = new Float32Array(nc), Wlast = new Float32Array(nc), D = new Float32Array(nd * 5);
    const vis = new Float32Array(F.groups.length), act = new Float32Array(nw), lidc = new Float32Array(nw);
    const shut = new Float32Array(nw), ov = new Array(nw).fill(null);
    const [LF0, LF1] = F.lidfade || [.07, .3], ACT = .02;
    const keyAt = (keys, f) => {                     // linear between keys (binary search: big_win has ~70)
      const n = keys.length;
      if (f <= keys[0][0]) return keys[0][1];
      if (f >= keys[n - 1][0]) return keys[n - 1][1];
      let lo = 0, hi = n - 1;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (keys[m][0] <= f) lo = m; else hi = m; }
      const k0 = keys[lo], k1 = keys[hi];
      return k0[1] + (k1[1] - k0[1]) * (f - k0[0]) / ((k1[0] - k0[0]) || 1);
    };
    const addClip = (clip, f, k) => {
      const T = F.clips[clip], C = man.clips[clip];
      if (!T || k <= 0) return;
      if (C.loop) f = ((f % C.frames) + C.frames) % C.frames;
      for (let c = 0; c < nc; c++) if (T[c].length) W[c] += k * keyAt(T[c], f);
    };
    // blinks: a Park-Miller generator per face (seeded from rig.json, or the page's seed: replays blink alike)
    const bl = F.blink.map(b => ({ b, s0: b.seed, s: b.seed, t0: -1, next: 0, dbl: false }));
    const brnd = o => ((o.s = (o.s * 16807) % 2147483647) - 1) / 2147483646;
    const plan = (o, now, first) => { const [a, z] = o.b.every; o.next = now + (first ? .35 : 1) * (a + (z - a) * brnd(o)); };
    const GAP = 90;                                   // ms open between the two of a double blink
    const lenOf = o => { const one = o.b.close + o.b.hold + o.b.open; return o.dbl ? 2 * one + GAP : one; };
    const closure = (o, t) => {
      const { close, hold, open } = o.b, one = close + hold + open;
      if (o.dbl && t >= one) { t -= one + GAP; if (t < 0) return 0; }
      if (t < close) { const e = t / close; return e * e * (3 - 2 * e); }
      if (t < close + hold) return 1;
      const e = Math.min(1, (t - close - hold) / open);
      return 1 - e * e * (3 - 2 * e);
    };
    const add = (list, w) => {
      for (const d of list) {
        const o = d[0] * 5;
        D[o] += w * d[1]; D[o + 1] += w * d[2]; D[o + 2] += w * d[3]; D[o + 3] += w * d[4]; D[o + 4] += w * d[5];
      }
    };
    const R = {
      vis,
      // pose the face bones in M: the clip's expression (and the clip it is fading from, at a), the page's look over
      // it, this moment's blinks (blink = false: none - a QA still)
      update(clip, f, fclip, ff, a, now, blink = true) {
        W.fill(0);
        addClip(clip, f, fclip ? 1 - a : 1);
        if (fclip) addClip(fclip, ff, a);
        for (let w = 0; w < nw; w++) {
          const o = ov[w];
          if (!o) continue;
          let e = Math.min(1, (now - o.t0) / o.ms); e = e * e * (3 - 2 * e);
          for (let c = 0; c < nc; c++) if (F.chwho[c] === w) W[c] = o.from[c] + ((o.to ? o.to[c] : W[c]) - o.from[c]) * e;
          if (e >= 1 && !o.to) ov[w] = null;
        }
        Wlast.set(W);
        shut.fill(0);
        for (const o of bl) {
          if (!blink) { o.t0 = -1; continue; }
          if (!o.next) plan(o, now, true);
          if (o.t0 < 0 && now >= o.next) { o.t0 = now; o.dbl = brnd(o) < o.b.double; }
          if (o.t0 >= 0) {
            const t = now - o.t0;
            if (t >= lenOf(o)) { o.t0 = -1; plan(o, now, false); } else shut[o.b.who] = Math.max(shut[o.b.who], closure(o, t));
          }
        }
        D.fill(0); act.fill(0); lidc.fill(0);
        for (let c = 0; c < nc; c++) {
          const w = W[c];
          if (w > -1e-4 && w < 1e-4) continue;
          act[F.chwho[c]] += Math.abs(w); lidc[F.chwho[c]] += w * F.lid[c];
          add(F.d[c], w);
        }
        for (const o of bl) { const b = shut[o.b.who]; if (b > 0) { act[o.b.who] += b; add(o.b.d, b); } }
        for (let g = 0; g < vis.length; g++) vis[g] = act[F.gwho[g]] > ACT ? 1 : 0;      // (under ACT the face is still to the eye)
        for (const L of F.lids) {
          const w = L[2], lc = Math.max(0, Math.min(1, lidc[w])), cl = 1 - (1 - lc) * (1 - shut[w]);
          D[L[0] * 5 + 2] += (1 - cl) * L[1];
          const u = Math.max(0, Math.min(1, (cl - LF0) / (LF1 - LF0)));
          vis[L[3]] = u > 0 && act[w] > ACT ? u * u * (3 - 2 * u) : 0;
        }
        for (let i = 0; i < nd; i++) {
          const dr = F.drive[i], t = dr[0], s = dr[1], px = dr[2], py = dr[3], o = i * 5;
          const r = D[o], dx = D[o + 1], dy = D[o + 2], sx = 1 + D[o + 3], sy = 1 + D[o + 4];
          if (t === s && !r && !dx && !dy && sx === 1 && sy === 1) continue;     // a clip bone the face leaves alone
          const th = r * Math.PI / 180, co = r ? Math.cos(th) : 1, si = r ? Math.sin(th) : 0;
          const Da = co * sx, Db = -si * sx, Dc = si * sy, Dd = co * sy;
          const Dtx = px + dx - (Da * px + Dc * py), Dty = py - dy - (Db * px + Dd * py);
          const j = s * 6, q = t * 6;
          const a0 = M[j], b0 = M[j + 1], c0 = M[j + 2], d0 = M[j + 3], tx = M[j + 4], ty = M[j + 5];
          M[q] = a0 * Da + c0 * Db; M[q + 1] = b0 * Da + d0 * Db; M[q + 2] = a0 * Dc + c0 * Dd; M[q + 3] = b0 * Dc + d0 * Dd;
          M[q + 4] = a0 * Dtx + c0 * Dty + tx; M[q + 5] = b0 * Dtx + d0 * Dty + ty;
        }
      },
      // hold a look over whatever plays: a preset name, or { channel: weight }; null lets every face go back to its
      // clip. Eased over ms from whatever the face shows now (no pop).
      set(spec, ms, now) {
        ms = Math.max(1, ms === undefined ? 250 : +ms || 1);
        const tos = new Array(nw).fill(undefined);
        if (spec === null || spec === undefined) { for (let w = 0; w < nw; w++) if (ov[w]) tos[w] = null; }
        else if (typeof spec === "string") {
          const P = F.presets[spec];
          if (!P) return false;
          const v = new Float32Array(nc);
          for (const [ch, x] of Object.entries(P[1])) v[F.channels.indexOf(ch)] = x;
          tos[P[0]] = v;
        } else {
          for (const [ch, x] of Object.entries(spec)) {
            const c = F.channels.indexOf(ch);
            if (c < 0) continue;
            const w = F.chwho[c];
            if (!tos[w]) tos[w] = new Float32Array(nc);
            tos[w][c] = +x || 0;
          }
        }
        for (let w = 0; w < nw; w++) if (tos[w] !== undefined) ov[w] = { from: Wlast.slice(), to: tos[w], t0: now, ms };
        return true;
      },
      // the blinks' random from here on: (seed) - the page passes book data, so a replay blinks the same
      seed(n, now) {
        for (const o of bl) { o.s = ((o.s0 ^ Math.imul(n | 0, 0x9E3779B1)) >>> 0) % 2147483646 + 1; o.t0 = -1; o.next = 0; }
      },
      blinkNow(now) { for (const o of bl) if (o.t0 < 0) { o.next = now; } },
      state: () => ({ weights: Object.fromEntries(F.channels.map((c, i) => [c, +Wlast[i].toFixed(3)])),
                      shut: Array.from(shut, v => +v.toFixed(3)), shown: Array.from(vis, v => +v.toFixed(3)),
                      next: bl.map(o => Math.round(o.next)) }),
    };
    return R;
  };

  CR.make = async function ({ host, base = "assets/santa/rig/", flip = false, headroom = 1.06, maxFps = 60, reducedMotion, hide = [], ground = null, move = null } = {}) {
    if (!host || typeof PIXI === "undefined" || !PIXI.MeshSimple || !PIXI.Application || !webgl()) return null;
    const still = reducedMotion !== undefined ? reducedMotion
      : !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
    let res = resFor(host);
    let R;
    try { R = await load(base, Math.max(80, host.clientHeight) / headroom * res); }
    catch (e) { console.warn("character rig failed to load:", e.message); return null; }
    const { man, D } = R;
    const B = man.bones.length, fps = man.fps;
    const mv = move && (move.parts || move.prefix) ? { set: new Set(move.parts || []), prefix: move.prefix || null, a: move.a === -1 ? -1 : 1, b: +move.b || 0, bone: move.bone || null, spots: move.spots || [] } : null;
    const mx = x => mv.a * x + mv.b;
    if (!man.clips.idle) return null;

    const stageEl = document.createElement("div");
    stageEl.className = "charstage";
    Object.assign(stageEl.style, { position: "absolute", pointerEvents: "none", left: "0", top: "0", width: "0", height: "0" });
    if (getComputedStyle(host).position === "static") host.style.position = "relative";
    host.appendChild(stageEl);
    const place = () => {
      const h = host.clientHeight, w = host.clientWidth;
      Object.assign(stageEl.style, { left: (-ROOM.side * h) + "px", top: (-ROOM.top * h) + "px",
        width: (w + 2 * ROOM.side * h) + "px", height: (h * (1 + ROOM.top + ROOM.bottom)) + "px" });
    };
    place();
    const app = new PIXI.Application();
    try {
      await app.init({ backgroundAlpha: 0, antialias: true, autoDensity: true, resolution: res, resizeTo: stageEl,
                       preference: "webgl", hello: false });
    } catch (e) { stageEl.remove(); return null; }
    app.ticker.maxFPS = maxFps;
    app.canvas.style.display = "block";
    stageEl.appendChild(app.canvas);
    let dirty = true;
    const touch = () => { dirty = true; };
    app.ticker.remove(app.render, app);
    app.ticker.add(() => { if (dirty) { dirty = false; app.render(); } }, null, PIXI.UPDATE_PRIORITY.LOW);

    // ---- the pieces: one mesh each, on the density's atlas pages
    const pages = R.pages.map(im => {
      const t = PIXI.Texture.from(im);
      t.source.autoGenerateMipmaps = true;
      t.source.style.minFilter = "linear"; t.source.style.mipmapFilter = "linear";
      return t;
    });
    const actor = new PIXI.Container();
    app.stage.addChild(actor);
    // the shadow he casts on the snow: under every piece, at his ground line, as wide as his mound
    const shade = new PIXI.Sprite(PIXI.Texture.from(shadowCanvas()));
    shade.anchor.set(.5);
    shade.tint = man.shadow_tint === undefined ? 0x16305e : man.shadow_tint;
    shade.alpha = .5;
    shade.width = man.art[0] * 1.2; shade.height = man.rest_height * .12;
    shade.position.set(man.cx, man.ground_y + man.rest_height * .006);
    actor.addChild(shade);
    // (rig.json contact) or his feet's and hooves' own shadows on the snow, under every piece: soft, in the snow's own
    // cool shade (tint x the scene's light on him), drawn normally - a multiply on this see-through canvas goes black.
    // A spot on a bone follows it (a hoof pawing): it slides with it and shrinks and fades as it lifts.
    const contact = [];
    if (man.contact && man.contact.spots) {
      shade.visible = false;
      const ctint = parseInt(String(man.contact.tint || "#5b5898").replace("#", ""), 16);
      for (const sp of man.contact.spots) {
        const s = new PIXI.Sprite(PIXI.Texture.from(contactCanvas()));
        const moved = !!mv && (sp.bone ? !!mv.bone && sp.bone.startsWith(mv.bone) : mv.spots.includes(sp.at[0]));
        s.anchor.set(.5); s.alpha = sp.a; s.tint = ctint; s.width = sp.w; s.height = sp.h; s.position.set(moved ? mx(sp.at[0]) : sp.at[0], sp.at[1]);
        actor.addChild(s);
        contact.push({ s, sp, j: sp.bone ? man.bones.indexOf(sp.bone) * 6 : -1, sx: s.scale.x, sy: s.scale.y, tint: ctint, moved });
      }
    }
    const hideSet = new Set(hide);
    const parts = man.parts.map(p => {
      const fr = D.frames[p.tex], page = pages[fr[0]], pw = page.source.width, ph = page.source.height;
      const rest = new Float32Array(R.geo, p.o_pos, p.verts * 2);
      const uv0 = new Float32Array(R.geo, p.o_uv, p.verts * 2), uvs = new Float32Array(p.verts * 2);
      for (let i = 0; i < p.verts; i++) {
        uvs[2 * i] = (fr[1] + uv0[2 * i] * fr[3]) / pw;
        uvs[2 * i + 1] = (fr[2] + uv0[2 * i + 1] * fr[4]) / ph;
      }
      const mesh = new PIXI.MeshSimple({ texture: page, vertices: new Float32Array(rest), uvs,
        indices: new Uint16Array(new Uint16Array(R.geo, p.o_idx, p.tris * 3)) });   // 16-bit: every GL has them
      actor.addChild(mesh);
      return { p, mesh, rest, bi: new Uint8Array(R.geo, p.o_bi, p.verts * 4), bw: new Uint8Array(R.geo, p.o_bw, p.verts * 4),
               face: p.face ? man.faces.indexOf(p.face) : -1, hidden: hideSet.has(p.name), moved: !!mv && (mv.set.has(p.name) || (!!mv.prefix && p.name.startsWith(mv.prefix))),
               fv: p.fv === undefined || !man.face ? -1 : p.fv };      // a face piece: shown while its face moves (faceRig)
    });
    // The snow he stands in, when the scene gives him some (ground: { src, w, h, top } in art px; layers.js): a drift
    // drawn over his boots and the foot of his board, in place of a piece hidden with `hide` (his own outlined mound)
    // - so he stands IN the scene's snow, lit like it (tint), not on an island of his own.
    let groundSpr = null, flatShade = null;
    if (ground && ground.src) image(ground.src).then(im => {
      if (!alive) return;
      groundSpr = new PIXI.Sprite(PIXI.Texture.from(im));
      groundSpr.anchor.set(.5, 0);
      groundSpr.width = ground.w || man.art[0] * 1.42;
      groundSpr.height = ground.h || man.rest_height * .17;
      groundSpr.position.set(man.cx + (ground.dx || 0), ground.top !== undefined ? ground.top : man.ground_y - man.rest_height * .075);
      groundSpr.tint = light.ground;
      actor.addChildAt(groundSpr, actor.getChildIndex(fxLayer));
      // His shadow on that snow, drawn the way the scene draws its own: one flat, hard-edged pale-blue shape, multiplied
      // over the drift (its ink stays black), lying in front of his boots a little to his left - not a soft grey blur
      // (owner, 2026-11-23: "our character still doesn't blend well with the background").
      flatShade = new PIXI.Sprite(PIXI.Texture.from(flatShadowCanvas()));
      flatShade.anchor.set(.5);
      flatShade.blendMode = "multiply";
      flatShade.width = man.art[0] * 1.02; flatShade.height = man.rest_height * .068;
      flatShade.position.set(man.cx - man.art[0] * .045, man.ground_y + man.rest_height * .014);
      flatShade.tint = light.shade;
      actor.addChildAt(flatShade, actor.getChildIndex(fxLayer));
      shade.visible = false;
      touch();
    }).catch(() => { /* he keeps standing without it */ });
    const tex = key => {
      const fr = D.frames["fx_" + key];
      return fr ? new PIXI.Texture({ source: pages[fr[0]].source, frame: new PIXI.Rectangle(fr[1], fr[2], fr[3], fr[4]) }) : null;
    };
    // the keyed effects (sparks, snow): sprites off the atlas, pooled by Blender's object id
    const fxLayer = new PIXI.Container();
    actor.addChild(fxLayer);
    const additive = new Set(man.fx_add || []);
    const fxTex = man.fx.map(tex);
    const fxPool = new Map();
    const fxSprite = (id, kind) => {
      let s = fxPool.get(id);
      if (!s) {
        s = new PIXI.Sprite(); s.anchor.set(.5);
        if (additive.has(man.fx[kind])) s.blendMode = "add";
        fxLayer.addChild(s); fxPool.set(id, s);
      }
      return s;
    };
    // the live effects (ember, smoke, sweat): on bone points, every frame
    const liveLayer = new PIXI.Container();
    actor.addChild(liveLayer);
    const LT = { smoke: tex("smoke"), ember: tex("ember"), sweat: tex("sweat") };
    // (Slay Ride, owner 2026-12-10: "Make sure the smoke is computer generated in blender matching the art style drawing
    // instead of just in the artwork itself") No painted smoke: his cigar smoke is the Blender fluid-sim puffs
    // (smokefx.js - Mantaflow gas, toon-shaded and inked like the rest of the game), each puff one clip whose frames are
    // cut from its sheet as textures here, released at the cigar's tip or his lips and left in the air where it was let go.
    const SIM = {};
    let simOn = false;
    const SMOKE = man.smoke || {};
    if (window.SmokeFX && !still) SmokeFX.load(["wisp_a", "wisp_b", "wisp_c", "burst"].concat(SMOKE.load || [])).then(list => {
      const up = [];
      for (const c of list) {
        if (!c) continue;
        const I = c.info, src = PIXI.Texture.from(c.img).source, fr = [];
        // on the GPU before his first puff (one sheet a frame), and kept there - no stall mid-clip, nor after a quiet minute
        src.autoGarbageCollect = false;
        up.push(src);
        for (let f = 0; f < I.frames; f++)
          fr.push(new PIXI.Texture({ source: src, frame: new PIXI.Rectangle((f % I.cols) * I.fw, Math.floor(f / I.cols) * I.fh, I.fw, I.fh) }));
        SIM[I.src.split("/").pop().replace(".webp", "")] = { I, fr };
      }
      simOn = Object.keys(SIM).length > 0;
      const upload = () => {
        const src = up.shift();
        if (!src || !alive) return;
        try { app.renderer.texture.initSource(src); } catch (e) { /* uploaded on first draw instead */ }
        requestAnimationFrame(upload);
      };
      requestAnimationFrame(upload);
    }).catch(() => {});
    const PX = man.fx_px || {};
    const pts = {};
    for (const [k, v] of Object.entries(man.points || {})) pts[k] = { j: man.bones.indexOf(v.bone) * 6, x: v.at[0], y: v.at[1] };
    const ember = LT.ember && pts.tip ? new PIXI.Sprite(LT.ember) : null;
    if (ember) { ember.anchor.set(.5); ember.blendMode = "add"; liveLayer.addChild(ember); }

    // ---- posing
    // (the face bones after the clip bones: rig.json face.drive, posed by faceRig)
    const NB = man.face ? Math.max(B, ...man.face.drive.map(d => d[0] + 1)) : B;
    const M = new Float32Array(NB * 6), M2 = new Float32Array(NB * 6), X = new PIXI.Matrix();
    const FR = man.face ? faceRig(man, M) : null, FV = FR ? FR.vis : null;
    const sample = (clip, f, out) => {
      const C = man.clips[clip], n = C.frames, base0 = C.o / 4, S = B * 6, d = R.clips;
      const i1 = Math.floor(f), t = f - i1;
      const at = k => base0 + (C.loop ? ((k % n) + n) % n : Math.max(0, Math.min(n - 1, k))) * S;
      const a1 = at(i1);
      if (t < 1e-4) { out.set(d.subarray(a1, a1 + S)); return; }
      const a0 = at(i1 - 1), a2 = at(i1 + 1), a3 = at(i1 + 2);
      for (let k = 0; k < S; k++) out[k] = catmull(d[a0 + k], d[a1 + k], d[a2 + k], d[a3 + k], t);
    };
    // a point of the rest drawing, carried by its bone in the pose now showing (art px)
    const pointAt = (name, dx = 0, dy = 0) => {
      const p = pts[name];
      if (!p) return null;
      const j = p.j, x = p.x + dx, y = p.y + dy;
      return { x: M[j] * x + M[j + 2] * y + M[j + 4], y: M[j + 1] * x + M[j + 3] * y + M[j + 5] };
    };
    const skin = () => {
      for (const q of parts) {
        if (!q.mesh.visible) continue;
        const v = q.mesh.vertices, rest = q.rest, bi = q.bi, bw = q.bw, n = rest.length / 2;
        for (let i = 0; i < n; i++) {
          const x = rest[2 * i], y = rest[2 * i + 1];
          let sx = 0, sy = 0;
          for (let k = 4 * i, e = k + 4; k < e; k++) {
            const w = bw[k];
            if (!w) continue;
            const j = bi[k] * 6;
            sx += w * (M[j] * x + M[j + 2] * y + M[j + 4]);
            sy += w * (M[j + 1] * x + M[j + 3] * y + M[j + 5]);
          }
          v[2 * i] = q.moved ? mx(sx / 255) : sx / 255; v[2 * i + 1] = sy / 255;
        }
      }
    };
    const drawFx = (C, f) => {
      for (const s of fxPool.values()) s.visible = false;
      const n = C.fx.length, i = Math.min(n - 1, Math.floor(f)), t = f - i;
      const now = C.fx[i] || [], nxt = C.fx[C.loop ? (i + 1) % n : Math.min(n - 1, i + 1)] || [];
      for (const dr of now) {
        const tx = fxTex[dr[0]];
        if (!tx) continue;
        const nb = t > 0 ? nxt.find(e => e[1] === dr[1]) : null;
        const g = k => nb ? dr[k] + (nb[k] - dr[k]) * t : dr[k];
        const s = fxSprite(dr[1], dr[0]);
        if (s.texture !== tx) s.texture = tx;
        const tw = tx.frame.width, th = tx.frame.height;
        X.set(g(2) / tw, g(3) / tw, g(4) / th, g(5) / th, g(6), g(7));
        s.setFromMatrix(X);
        s.alpha = g(8);
        s.visible = true;
      }
    };
    const glowAt = (clip, f) => {
      const E = man.clips[clip].ember;
      if (!E || !E.length) return .4;
      const n = E.length, i = Math.floor(f), t = f - i, C = man.clips[clip];
      const a = E[C.loop ? ((i % n) + n) % n : Math.min(n - 1, i)], b = E[C.loop ? ((i + 1) % n + n) % n : Math.min(n - 1, i + 1)];
      return a + (b - a) * t;
    };

    // ---- live particles: smoke off the tip, puffs out of his mouth, a bead of sweat sliding down his brow
    const particles = [];
    const pool = [];
    const sprite = (t, add) => {
      const s = pool.pop() || new PIXI.Sprite();
      s.texture = t; s.anchor.set(.5); s.blendMode = add ? "add" : "normal"; s.visible = true; s.tint = 0xffffff;
      liveLayer.addChildAt(s, 0);
      return s;
    };
    let seed = 7919, lastWisp = 0, wispGap = 1500;
    const SMOKE_TINT = 0xD6DDE9;   // a touch of grey-blue: pure white smoke is lost against snow and his white fur
    const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
    // one simulated puff: clip `name`, its emitter at point `at`, drawn `h` art px tall, drifting dx/dy art px over its life
    const simPuff = (name, at, h, t0, o = {}) => {
      const S = SIM[name];
      if (!S || !pts[at]) return;
      const s = sprite(S.fr[0]);
      s.anchor.set(S.I.anchor[0] / S.I.fw, S.I.anchor[1] / S.I.fh);
      const k = h / S.I.fh * (.85 + .3 * rnd()), fl = rnd() < .5;      // (a puff with a direction keeps it: o.flip)
      particles.push({ s, kind: "sim", S, at, t0, life: S.I.frames / S.I.fps * 1000, k,
                       flip: o.flip === undefined ? fl : !!o.flip, from: null, dx: o.dx || 0, dy: o.dy || 0, rot: o.rot || 0,
                       a: o.a === undefined ? 1 : o.a, grow: o.grow === undefined ? 1 : o.grow, fin: o.a !== undefined || o.grow !== undefined });
    };
    const WISPS = ["wisp_a", "wisp_b", "wisp_c"];
    const spawn = (kind, now) => {
      // the rig's own puffs for this kind (rig.json smoke: { kind: [{ clip, at, h, dx, dy, rot, delay, a, grow }] } -
      // every entry - or { kind: { pick: [...] } } - one of them, by the seeded random)
      const spec = simOn && kind !== "load" ? SMOKE[kind] : null;
      let own = spec ? (Array.isArray(spec) ? spec : spec.pick ? [spec.pick[Math.floor(rnd() * spec.pick.length)]] : []) : null;
      if (own) own = own.filter(e => e && SIM[e.clip]);
      if (own && own.length) {
        for (const e of own) simPuff(e.clip, e.at || "mouth", e.h || 400, now + (e.delay || 0),
                                     { dx: e.dx || 0, dy: e.dy || 0, rot: e.rot || 0, flip: e.flip, a: e.a, grow: e.grow });
        return;
      }
      if (simOn && (kind === "wisp" || kind === "wisp1")) {      // off the cigar's tip: one wisp (the thread: a thinner one)
        simPuff(WISPS[Math.floor(rnd() * 3)], "tip", kind === "wisp" ? 340 : 240, now, { dx: -30 * rnd() });
        return;
      }
      if (simOn && kind === "exhale") {                          // a breath out of his lips: a cloud pushed out the cigar side
        simPuff("burst", "mouth", 430, now, { rot: -.55, dx: -90, dy: -40 });
        simPuff(WISPS[Math.floor(rnd() * 3)], "mouth", 320, now + 260, { rot: -.35, dx: -60 });
        return;
      }
      const soft = !!LT.soft;
      if (kind === "wisp1" && soft && pts.tip) {               // one fine puff of the thread
        const s = sprite(LT.soft); s.tint = SMOKE_TINT;
        particles.push({ s, kind: "wisp", soft, t0: now, life: 2100 + 900 * rnd(), from: null, sway: rnd() * 6.28, rise: 280 + 170 * rnd(),
                         drift: 20 + 50 * rnd(), size: [.1, .5 + .32 * rnd()], spin: (rnd() - .5) * 1.6, a: .5, curl: 8 + 22 * rnd() });
      } else if (kind === "wisp" && LT.smoke && pts.tip) {
        // off the joint's tip: a thin thread (two fine puffs a beat apart) that rises, drifts and curls wider as it goes
        for (let k = 0, n = soft ? 2 : 1; k < n; k++) {
          const s = sprite(soft ? LT.soft : LT.smoke);
          if (soft) s.tint = SMOKE_TINT;
          particles.push({ s, kind, soft, t0: now + 110 * k, life: (soft ? 2300 : 1700) + 700 * rnd(), from: null, sway: rnd() * 6.28, rise: soft ? 300 + 160 * rnd() : 200 + 90 * rnd(),
                           drift: 24 + 40 * rnd(), size: soft ? [.14, .7 + .3 * rnd()] : [.2, .72], spin: (rnd() - .5) * 1.2, a: soft ? .58 : .9, curl: soft ? 10 + 24 * rnd() : 14 });
        }
      } else if (kind === "exhale" && LT.smoke && pts.mouth) {
        // a breath out: a stream of soft puffs in a cone, each on its own line, quick at first
        for (let k = 0, n = soft ? 26 : 3; k < n; k++) {
          const s = sprite(soft ? LT.soft : LT.smoke);
          if (soft) s.tint = SMOKE_TINT;
          particles.push({ s, kind, soft, t0: now + (soft ? 34 : 120) * k, life: (soft ? 1900 : 1500) + (soft ? 1100 : 300) * rnd(), from: null, sway: rnd() * 6.28,
                           dx: soft ? 110 + 260 * rnd() : 70 + 60 * rnd(), dy: soft ? -(40 + 190 * rnd()) : -(90 + 80 * rnd()),
                           size: soft ? [.26 + .14 * rnd(), 1.5 + 1.1 * rnd()] : [.4, 1.35], spin: (rnd() - .5) * (soft ? 2.2 : 1.4), a: soft ? .5 + .22 * rnd() : .9, curl: soft ? 10 + 30 * rnd() : 10 });
        }
      } else if (kind === "sweat" && LT.sweat && pts.brow) {
        particles.push({ s: sprite(LT.sweat), kind, t0: now, life: 1450 });
      }
    };
    const stepParticles = now => {
      for (let i = particles.length - 1; i >= 0; i--) {
        const p = particles[i], s = p.s, u = (now - p.t0) / p.life;
        if (u >= 1) { s.visible = false; liveLayer.removeChild(s); pool.push(s); particles.splice(i, 1); continue; }
        if (u < 0) { s.visible = false; continue; }
        s.visible = true;
        if (p.kind === "sim") {                              // rides the point it leaves from for its first frames only
          const f = Math.min(p.S.fr.length - 1, Math.floor((now - p.t0) / 1000 * p.S.I.fps));
          s.texture = p.S.fr[f];
          if (!p.from || f < 5) p.from = pointAt(p.at);
          const e = 1 - (1 - u) * (1 - u);
          s.position.set(p.from.x + p.dx * e, p.from.y + p.dy * e);
          // (a rig's own puff may grow in from smaller at the lips, and be a little see-through: a breath, not a lump)
          const g = p.grow + (1 - p.grow) * Math.min(1, u / .3), k = p.k * g;
          s.scale.set(p.flip ? -k : k, k);
          s.rotation = p.rot;
          s.alpha = p.fin ? p.a * Math.min(1, u / .06) : 1;
          continue;
        }
        const fadeIn = Math.min(1, u / .12), fadeOut = p.soft ? (u < .28 ? 1 : Math.pow((1 - u) / .72, 1.3)) : (u < .55 ? 1 : (1 - u) / .45);
        if (p.kind === "sweat") {                            // slides down his brow, riding his head
          const q = pointAt("brow", 6 * u, 70 * u * u);
          s.position.set(q.x, q.y);
          s.scale.set((PX.sweat || 70) / s.texture.frame.width);
          s.alpha = Math.min(1, u / .15) * (u < .7 ? 1 : (1 - u) / .3);
          continue;
        }
        // a puff leaves FROM the point it belongs to: it rides the live point for its first moments, then is let go
        const live = pointAt(p.kind === "wisp" ? "tip" : "mouth");
        if (!p.from || u < .12) p.from = live;
        // soft smoke leaves fast and slows (it is pushed, then only drifts), and its curl widens as it thins
        const o = p.from, k = p.soft ? 1 - Math.pow(1 - u, 2.4) : ease((u - .0) / 1), curl = (p.curl ?? 12) * (p.soft ? .25 + u * 1.5 : 1);
        const g = p.size[0] + (p.size[1] - p.size[0]) * Math.sqrt(u);
        if (p.kind === "wisp") s.position.set(o.x + p.drift * k + curl * Math.sin(p.sway + 6 * u), o.y - p.rise * (p.soft ? u * (.55 + .45 * u) : k));
        else s.position.set(o.x + 25 + p.dx * k + curl * Math.sin(p.sway + 5 * u), o.y + p.dy * k - (p.soft ? 110 * u * u : 0));
        s.scale.set(g * (PX.smoke || 150) / s.texture.frame.width);
        s.rotation = p.spin * u;
        s.alpha = fadeIn * fadeOut * (p.a ?? .9);
      }
    };
    const emitBetween = (clip, f0, f1, now) => {          // the clip's live emits whose frame lies in (f0, f1]
      const E = man.clips[clip].emit;
      if (!E || still) return;
      for (const [fr, kind] of E) if (fr > f0 && fr <= f1) spawn(kind, now);
    };

    // the scene's light on him (tint): every piece multiplied by `body`, his drift by `ground`, eased over a moment
    const light = { body: 0xffffff, ground: 0xffffff, shade: 0xd2e6fa, from: null, to: null, t0: 0, ms: 0 };
    const rgb = c => [(c >> 16) & 255, (c >> 8) & 255, c & 255];
    const mixc = (a, b, k) => { const A = rgb(a), Bc = rgb(b); return (Math.round(A[0] + (Bc[0] - A[0]) * k) << 16) | (Math.round(A[1] + (Bc[1] - A[1]) * k) << 8) | Math.round(A[2] + (Bc[2] - A[2]) * k); };
    const mixMul = (a, b) => { const A = rgb(a), Bc = rgb(b); return (Math.round(A[0] * Bc[0] / 255) << 16) | (Math.round(A[1] * Bc[1] / 255) << 8) | Math.round(A[2] * Bc[2] / 255); };
    const relight = now => {
      if (light.to) {
        const k = light.ms > 0 ? Math.min(1, (now - light.t0) / light.ms) : 1, e = k * k * (3 - 2 * k);
        light.body = mixc(light.from.body, light.to.body, e); light.ground = mixc(light.from.ground, light.to.ground, e);
        light.shade = mixc(light.from.shade, light.to.shade, e);
        if (k >= 1) light.to = null;
      }
      for (const q of parts) q.mesh.tint = light.body;
      for (const c of contact) c.s.tint = mixMul(c.tint, light.body);
      if (groundSpr) groundSpr.tint = light.ground;
      if (flatShade) flatShade.tint = light.shade;
      touch();
    };
    // Near snow: the scene's snow falls on a canvas behind the whole page, so every flake passed BEHIND him - one of
    // the things that made him look laid on top of the picture. A few of the nearest flakes fall over his own canvas,
    // in front of him, fading in and out at its edges so its box never shows.
    const flakeLayer = new PIXI.Container();
    actor.addChild(flakeLayer);
    const flakes = [];
    let flakeTex = null, lastFlake = 0, viewBox = null;
    let frnd = 48271;
    const fr01 = () => ((frnd = (frnd * 48271) % 2147483647) - 1) / 2147483646;
    const setSnow = n => {
      n = still ? 0 : Math.max(0, Math.min(40, n | 0));
      if (!flakeTex) {
        const cv = document.createElement("canvas"); cv.width = cv.height = 32;
        const g = cv.getContext("2d"); g.fillStyle = "#fff"; g.beginPath(); g.arc(16, 16, 14, 0, 6.2832); g.fill();
        flakeTex = PIXI.Texture.from(cv);
      }
      while (flakes.length < n) {
        const s = new PIXI.Sprite(flakeTex); s.anchor.set(.5); flakeLayer.addChild(s);
        const z = fr01();
        flakes.push({ s, u: fr01(), v: fr01(), r: 5 + z * 11, fall: .045 + z * .075, sway: fr01() * 6.28, sw: .5 + fr01() * .9, a: .55 + z * .4 });
      }
      flakes.forEach((p, i) => { p.s.visible = i < n; p.on = i < n; });
      touch();
    };
    const stepFlakes = now => {
      if (!flakes.length || !viewBox) return;
      const dt = Math.min(.1, (now - (lastFlake || now)) / 1000); lastFlake = now;
      const { x0, x1, y0, y1 } = viewBox, W2 = x1 - x0, H2 = y1 - y0;
      for (const p of flakes) {
        if (!p.on) continue;
        p.v += p.fall * dt; p.sway += p.sw * dt;
        if (p.v > 1) { p.v -= 1; p.u = fr01(); }
        const edge = Math.min(1, p.u / .1, (1 - p.u) / .1, p.v / .12, (1 - p.v) / .1);
        p.s.position.set(x0 + p.u * W2 + Math.sin(p.sway) * 34, y0 + p.v * H2);
        p.s.scale.set(p.r / 14);
        p.s.alpha = p.a * Math.max(0, edge);
      }
    };
    let shown = null, onlySet = null;
    // (rig v3) a clip's "mix": on some frames another face is laid over the one shown, at an alpha - the toss dissolves
    // his own hand into the fist holding the coin and back. The alpha is eased between Blender's frames like the bones.
    const faceAlpha = (C, i, k) => {
      const n = C.frames;
      i = C.loop ? ((i % n) + n) % n : Math.max(0, Math.min(n - 1, i));
      const m = C.mix[i];
      return m && m[0] === k ? m[1] : C.face[i] === k ? 1 : 0;
    };
    const MIX = [0, 0];
    const mixAt = (C, f, fi) => {
      const m = C.mix && C.mix[fi];
      if (!m) return null;
      const i = Math.floor(f), t = f - i, a0 = faceAlpha(C, i, m[0]);
      MIX[0] = m[0]; MIX[1] = a0 + (faceAlpha(C, i + 1, m[0]) - a0) * t;
      return MIX;
    };
    const show = (clip, f, glow) => {
      const C = man.clips[clip];
      const fi = Math.max(0, Math.min(C.frames - 1, Math.round(f) % C.frames));
      const face = C.face[fi], mix = mixAt(C, f, fi);
      for (const q of parts) {
        const on = q.face < 0 || q.face === face, over = !on && !!mix && q.face === mix[0] && mix[1] > .004;
        const fa = q.fv < 0 ? 1 : FV[q.fv];
        q.mesh.visible = !q.hidden && (on || over) && fa > .004;
        q.mesh.alpha = (over ? mix[1] : 1) * fa;
      }
      skin();
      drawFx(C, f);
      fxLayer.visible = liveLayer.visible = !onlySet;
      if (ember) {                                           // ON the joint's lit tip, glowing as the clip says
        const q = pointAt("tip"), g = glow === undefined ? glowAt(clip, f) : glow;
        const fl = 1 + .07 * Math.sin(performance.now() / 1000 * 9.3) + .04 * Math.sin(performance.now() / 1000 * 14.7 + 1.3);
        ember.position.set(q.x, q.y);
        ember.scale.set((.6 + .55 * g) * fl * (PX.ember || 72) / ember.texture.frame.width);
        ember.alpha = Math.min(1, .45 + .6 * g);
      }
      for (const c of contact) {
        if (c.j < 0) continue;
        const j = c.j, x = c.sp.at[0], y = c.sp.at[1];
        const lift = Math.max(0, y - (M[j + 1] * x + M[j + 3] * y + M[j + 5]));       // art px the hoof is off the snow
        const k = Math.max(.45, 1 - lift / 70);
        c.s.position.x = c.moved ? mx(M[j] * x + M[j + 2] * y + M[j + 4]) : M[j] * x + M[j + 2] * y + M[j + 4];
        c.s.scale.set(c.sx * k, c.sy * k);
        c.s.alpha = c.sp.a * Math.max(.25, 1 - lift / 55);
      }
      shown = { clip, f };
      touch();
    };

    // ---- the figure on its canvas: his ground line on the box's bottom edge, centred, sized by the box's height
    let fitting = false;
    const fit = () => {
      if (fitting) return;
      place();
      const h = host.clientHeight;
      if (!h) return;
      // the buffer follows the size he is shown at (the page's fit changes with the window)
      // ... and the canvas is always as big as his stage. (bug, 2026-11-23, owner: "our character's legs missing":
      // Pixi's resizeTo only follows WINDOW resizes, and reads the stage before the page has re-fitted - so after a
      // window was resized the canvas kept its old, smaller size while he was placed for the new one, and everything
      // below his waist fell off the bottom of it. The stage's own size is what the canvas takes, every fit.)
      const r2 = resFor(host), sw = stageEl.clientWidth, sh = stageEl.clientHeight;
      const resOff = Math.abs(r2 - res) / res > .08;
      if (sw > 0 && sh > 0 && (resOff || Math.abs(app.screen.width - sw) > 1 || Math.abs(app.screen.height - sh) > 1)) {
        if (resOff) res = r2;
        fitting = true;
        try { app.renderer.resize(sw, sh, res); } catch (e) { /* next resize */ }
        fitting = false;
      }
      const k = h / headroom / man.rest_height;
      actor.pivot.set(man.cx, man.ground_y);
      actor.scale.set(flip ? -k : k, k);
      actor.position.set(app.screen.width / 2, h * (1 + ROOM.top));
      // what of his drawing the canvas shows (art px): where the near snow falls
      viewBox = { x0: man.cx - app.screen.width / 2 / k, x1: man.cx + app.screen.width / 2 / k,
                  y0: man.ground_y - h * (1 + ROOM.top) / k, y1: man.ground_y + h * ROOM.bottom / k };
      touch();
    };
    let ro = null;
    if (window.ResizeObserver) { ro = new ResizeObserver(() => { fit(); }); ro.observe(host); }
    app.renderer.on("resize", fit);
    fit();

    // ---- the clock: the idle loops for ever; a one-shot plays once then eases back to the idle; a held loop loops
    const lengthOf = clip => (man.clips[clip].loop ? man.clips[clip].frames : man.clips[clip].frames - 1) * 1000 / fps;
    const cutOf = clip => (man.cut && (man.cut[clip] || man.cut["*"])) || (man.idle && man.idle.cut) || 8;
    let cur = { clip: "idle", t0: performance.now(), hold: false, last: -1 }, fade = null;
    const start = (clip, now, hold) => {
      fade = shown ? { clip: shown.clip, f: shown.f, t0: now, cut: cutOf(clip), glow: glowAt(shown.clip, shown.f) } : null;
      cur = { clip, t0: now, hold: !!hold, last: -1 };
    };
    const rawFrame = now => (now - cur.t0) * fps / 1000;
    const tick = () => {
      const now = performance.now();
      const C = man.clips[cur.clip];
      if (!C.loop && now - cur.t0 >= lengthOf(cur.clip)) start("idle", now, false);
      const C2 = man.clips[cur.clip], raw = rawFrame(now);
      const f = C2.loop ? raw % C2.frames : Math.max(0, Math.min(raw, C2.frames - 1));
      // the clip's live emits passed since the last frame (a loop's wrap counts round)
      if (C2.loop && cur.last >= 0 && f < cur.last) { emitBetween(cur.clip, cur.last, C2.frames, now); emitBetween(cur.clip, -1, f, now); }
      else emitBetween(cur.clip, cur.last, f, now);
      cur.last = f;
      let a = 0;
      if (fade) {
        a = 1 - (now - fade.t0) * fps / 1000 / fade.cut;
        if (a <= 0) { fade = null; a = 0; } else a = a * a * (3 - 2 * a);
      }
      sample(cur.clip, f, M);
      let glow = glowAt(cur.clip, f);
      if (fade) {
        sample(fade.clip, fade.f, M2);
        for (let k = 0; k < M.length; k++) M[k] += (M2[k] - M[k]) * a;
        glow += (fade.glow - glow) * a;
      }
      if (FR) FR.update(cur.clip, f, fade ? fade.clip : null, fade ? fade.f : 0, a, now);
      show(cur.clip, f, glow);
      if (light.to) relight(now);
      // the joint smokes all the time: a fine thread off its tip between the clip's own puffs (soft smoke only)
      if (simOn && !still && now - lastWisp > wispGap) { lastWisp = now; wispGap = 1300 + 1100 * rnd(); spawn("wisp1", now); }
      else if (!simOn && LT.soft && !still && now - lastWisp > 230) { lastWisp = now; spawn("wisp1", now); }
      stepParticles(now);
      stepFlakes(now);
    };
    sample("idle", 0, M); if (FR) FR.update("idle", 0, null, 0, 0, performance.now(), false); show("idle", 0); app.render();
    let alive = true, frozen = false;
    if (!still) app.ticker.add(tick);
    const onVis = () => { if (document.hidden) app.ticker.stop(); else if (!frozen) { fit(); app.ticker.start(); } };
    document.addEventListener("visibilitychange", onVis);
    const thaw = () => { if (frozen) { frozen = false; if (!still && !document.hidden) app.ticker.start(); } };

    const player = {
      canvas: app.canvas, man,
      has: clip => !!man.clips[clip],
      length: clip => (man.clips[clip] ? lengthOf(clip) : 0),
      play(clip, { hold = false } = {}) {
        if (!alive || still || !man.clips[clip]) return false;
        thaw();
        start(clip, performance.now(), hold && man.clips[clip].loop);
        return true;
      },
      idle() {
        if (!alive || still) return false;
        thaw();
        if (cur.clip !== "idle") start("idle", performance.now(), false);
        return true;
      },
      state: () => ({ clip: cur.clip, hold: cur.hold, frame: shown ? +shown.f.toFixed(1) : 0, fading: !!fade,
                      density: D.d, still, particles: particles.length, res: +res.toFixed(3),
                      buffer: [app.canvas.width, app.canvas.height] }),
      // the atlas he was loaded with has gone soft for the size he is shown at now (a window grown a lot): remount
      stale: () => {
        const want = Math.max(80, host.clientHeight) / headroom * resFor(host) / man.rest_height;
        return want > D.d * 1.35 && man.densities.some(d => d.d > D.d);
      },
      resize: fit,
      // the scene's light: colours as 0xRRGGBB or "#rrggbb"; ms to ease over (0: at once)
      tint(body, groundC, ms = 700, shadeC) {
        if (!alive) return;
        const num = c => typeof c === "string" ? parseInt(c.replace("#", ""), 16) : c;
        const to = { body: body === undefined ? light.body : num(body), ground: groundC === undefined ? light.ground : num(groundC),
                     shade: shadeC === undefined ? light.shade : num(shadeC) };
        if (still || ms <= 0) { Object.assign(light, to); light.to = null; relight(0); app.render(); return; }
        light.from = { body: light.body, ground: light.ground, shade: light.shade }; light.to = to; light.t0 = performance.now(); light.ms = ms;
      },
      // the scene's snow falling in FRONT of him too (n near flakes over his canvas; 0: none)
      weather(n) { setSnow(n); },
      // QA: the clock stops and he is drawn on frame f of a clip until play() / idle() / resume()
      pose(clip, f) {
        if (!alive || !man.clips[clip]) return;
        frozen = true; app.ticker.stop(); fade = null;
        for (const p of particles) { p.s.visible = false; liveLayer.removeChild(p.s); pool.push(p.s); }
        particles.length = 0;
        sample(clip, f, M); if (FR) FR.update(clip, f, null, 0, 0, performance.now(), false); show(clip, f); app.render();
      },
      resume() { thaw(); },
      // (2026-12-17) faces: hold a look over whatever plays - a preset ("grin", "laugh", "surprise", "scowl", "squint",
      // "smug"; Brutus "happy", "alert", "growl", "snarl") or { channel: weight } - eased over ms; null: back to the
      // clips' own. false when the rig has no faces or no such look.
      face(spec, ms) { return !!FR && FR.set(spec, ms, performance.now()); },
      faces: () => (man.face ? Object.keys(man.face.presets) : []),
      // the blinks' random from here on (book data, so a replay blinks alike)
      seed(n) { if (FR) FR.seed(n, performance.now()); },
      // QA: both blink now; what the faces are doing
      blink() { if (FR) FR.blinkNow(performance.now()); },
      faceState: () => (FR ? FR.state() : null),
      // the frames something leaves his hand in a clip (rig.json clips[].release: toss [11], shove [15, 31, 46],
      // toss_many [21]) as ms from the clip's start
      releases: clip => ((man.clips[clip] && man.clips[clip].release) || []).map(fr => fr * 1000 / fps),
      // where a point will be on the page (window px) on frame f of a clip, in the place he stands now - without
      // drawing it (the page aims coins before they leave his hand)
      clipPoint(name, clip, f) {
        const p = pts[name], r = app.canvas.getBoundingClientRect();
        if (!p || !man.clips[clip] || !r.width || !app.screen.width) return null;
        sample(clip, f, M2);
        const j = p.j, x = M2[j] * p.x + M2[j + 2] * p.y + M2[j + 4], y = M2[j + 1] * p.x + M2[j + 3] * p.y + M2[j + 5];
        const g = actor.toGlobal({ x, y });
        return { x: r.left + g.x * r.width / app.screen.width, y: r.top + g.y * r.height / app.screen.height };
      },
      // QA: draw only these pieces (part names; null = all) - the live and keyed effects are hidden meanwhile
      only(names) {
        onlySet = names ? new Set(names) : null;
        for (const q of parts) q.hidden = hideSet.has(q.p.name) || (!!onlySet && !onlySet.has(q.p.name));
        if (shown) { show(shown.clip, shown.f); app.render(); }
      },
      // QA: where a point is (art px) in the pose now drawn, and where the ember sprite is
      point: name => pointAt(name),
      // the same point on the page (window px), through his place on the canvas and the canvas's on the page
      clientPoint(name) {
        const p = pointAt(name), r = app.canvas.getBoundingClientRect();
        if (!p || !r.width || !app.screen.width) return null;
        const g = actor.toGlobal(p);
        return { x: r.left + g.x * r.width / app.screen.width, y: r.top + g.y * r.height / app.screen.height };
      },
      emberAt: () => (ember ? { x: ember.position.x, y: ember.position.y, alpha: ember.alpha } : null),
      destroy() {
        if (!alive) return;
        alive = false;
        document.removeEventListener("visibilitychange", onVis);
        if (ro) ro.disconnect();
        try { app.destroy(true, { children: true, texture: true }); } catch (e) { /* already gone */ }
        stageEl.remove();
      },
    };
    return player;
  };
})();
