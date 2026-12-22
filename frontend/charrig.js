/* Live character rigs (Slay Ride rig v4, 2026-12-22): Santa and Brutus, made and animated in Blender
   (tools/slayride/chars: santa_rig.py what they are, santa_acts.py what they do, char_rig.py, pack_rig.py).

   The rig is its pieces (an atlas per group and density, a mesh per piece, 4 bone weights per vertex) and, for every clip,
   the 2D transform of each bone the clip uses on every frame Blender keyed (30 a second). The page poses the meshes every
   frame, easing the bones between Blender's frames on a Catmull-Rom curve.

   TRACKS: his body ("santa"), his head ("head") and Brutus ("brutus") each play a clip of their own at the same time; a clip
   names the tracks it takes (rig.json clips[].tracks) and gives them back when it ends. The head's clips are made in his
   chest's space, so it rides the body whatever the body does, and the page may lean it a little toward a target (lookAt).
   SLOTS: some pieces are one of several drawings (his head, his hand, the whole figure: rig.json slots). A clip says which
   is on show from which frame. The change is a CUT on one frame - there are never two drawings of one thing on show.
   SMEARS: a drawing dragged along one axis, laid over the sharp one by the amount Blender wrote for that frame (clips[].sm: how
   fast it moves, and round every cut); past half way the sharp one goes, so he is never see-through.
   Live effects (ember and its halo, flame light, cigar smoke, coins, snow, ash) hang off points on his bones.

   CharRig.make({ host, base, flip, headroom, maxFps, reducedMotion, skin }) -> Promise<player | null>
     host      the element he stands in: sized by its HEIGHT, standing on its bottom edge, centred; his canvas runs past it
     base      the rig's folder ("assets/santa/rig/");  flip: mirror him;  skin: { base, name } another set of the same atlases
   player = { play(clip, { wait, from }), go(), look(clip), lookAt(pitch, reach), idle(track), length(clip), has(clip), busy(track),
              contactIn(), state(), resize(), tint(), weather(), wear(skin), seed(n), releases(clip), clientPoint(name),
              emit(kind, point), destroy(), canvas, pose(clip, f), resume(), only(names), point(name) }        (the last four: QA)
     play      a clip with a loop_at waits in it when asked to ({ wait: true }) until go(); go() returns the ms to its contact frame
   null when Pixi or WebGL is not there, or the rig fails to load: the page carries on without him. With reduced motion he
   stands still. He costs nothing while his host is hidden or the page is. */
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
    im.decoding = "async";
    im.onload = () => (im.decode ? im.decode().catch(() => {}) : Promise.resolve()).then(() => ok(im));
    im.onerror = () => no(new Error(url + " did not load"));
    im.src = url;
  });
  const bytes = url => fetch(url, { priority: "high" }).then(r => { if (!r.ok) throw new Error(url + " -> HTTP " + r.status); return r.arrayBuffer(); });
  // keys [[frame, value]], linear between
  const keyAt = (keys, f) => {
    const n = keys.length;
    if (!n) return 0;
    if (f <= keys[0][0]) return keys[0][1];
    if (f >= keys[n - 1][0]) return keys[n - 1][1];
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (keys[m][0] <= f) lo = m; else hi = m; }
    const a = keys[lo], b = keys[hi];
    return a[1] + (b[1] - a[1]) * (f - a[0]) / ((b[0] - a[0]) || 1);
  };

  // the room his canvas has round his box: a fraction of the box's height each side, above and below
  const ROOM = { side: .2, top: .24, bottom: .06 };
  // The page scales its layout to the window (#app's --fit): his canvas and atlas are sized by the pixels he really covers.
  const shownScale = host => {
    const h = host.clientHeight, k = h ? host.getBoundingClientRect().height / h : 1;
    return k > 0 && isFinite(k) ? k : 1;
  };
  const resFor = host => Math.max(.5, Math.min(2, (window.devicePixelRatio || 1) * shownScale(host)));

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

  /* Faces (2026-12-17, owner: "make santa claus blink and the dog blink and give thme some different facial
     expressions"). rig.json "face" (tools/slayride/chars/char_rig.py FACE): face bones after the clips' bones, posed
     here every frame - never keyed - so an expression eases in and out over any clip and the blinks come at random:
       channels   expressions (s_grin, s_jaw, s_surprise, s_scowl, s_squint; b_happy, b_jaw, b_alert, b_growl), each a
                  set of face-bone moves (turn, shift, scale about the bone's head); weights add up
       clips      each clip's channel keys { channel: [[frame, weight]] } (linear); a face eases from what it showed (hold)
       blink      per face: every [a, b] ms, now and then twice, its own seeded random (player.seed); a blink pulls the
                  brows down a touch too, and a squint channel brings the lids part way
       lids       the painted shut lids: each lid bone presses its lid up to the eye's top edge when open (its column
                  weights), drops it when shut; drawn only while shut at all
       groups     the face pieces (rig.json parts[].fv) are the drawing itself: shown only while their face moves, so a
                  face at rest costs no skinning at all
     M: every bone's affine (clip bones sampled, then these written after them). */
  const faceRig = (man, M) => {
    const F = man.face, blinkG = man.face.groups.indexOf("s_blink"), nc = F.channels.length, nd = F.drive.length, nw = F.who.length;
    const W = new Float32Array(nc), Wlast = new Float32Array(nc), D = new Float32Array(nd * 5);
    const vis = new Float32Array(F.groups.length), act = new Float32Array(nw), lidc = new Float32Array(nw);
    const shut = new Float32Array(nw);
    const [LF0, LF1] = F.lidfade || [.07, .3], ACT = .02;
    const from = new Float32Array(nc), fade = new Float64Array(nw);
    const addClip = (clip, f, who) => {
      const K = F.clips[clip];
      if (K) for (const c in K) { const i = F.channels.indexOf(c); if (F.chwho[i] === who) W[i] += keyAt(K[c], f); }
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
      // pose the face bones in M: his face by his head's clip, Brutus's by his; the page's look over it; this moment's blinks
      update(T, fs, now, blink) {
        W.fill(0);
        addClip(T[1].clip, fs[1], 0); addClip(T[2].clip, fs[2], 1);
        for (let c = 0; c < nc; c++) { const w = F.chwho[c], k = fade[w] ? Math.min(1, (now - fade[w]) / 200) : 1; if (k < 1) W[c] = from[c] + (W[c] - from[c]) * k; }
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
        vis[blinkG] = Math.max(0, Math.min(1, (shut[0] - .25) / .3));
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
      // the blinks' random from here on: (seed) - the page passes book data, so a replay blinks the same
      seed(n, now) {
        for (const o of bl) { o.s = ((o.s0 ^ Math.imul(n | 0, 0x9E3779B1)) >>> 0) % 2147483646 + 1; o.t0 = -1; o.next = 0; }
      },
      blinkNow(now, who) { for (const o of bl) if (o.t0 < 0 && (who === undefined || o.b.who === who)) o.next = now; },
      hold(track) { const w = track === 1 ? 0 : track === 2 ? 1 : -1; if (w < 0) return; for (let c = 0; c < nc; c++) if (F.chwho[c] === w) from[c] = Wlast[c]; fade[w] = performance.now(); },
      state: () => ({ weights: Object.fromEntries(F.channels.map((c, i) => [c, +Wlast[i].toFixed(3)])),
                      shut: Array.from(shut, v => +v.toFixed(3)), shown: Array.from(vis, v => +v.toFixed(3)),
                      next: bl.map(o => Math.round(o.next)) }),
    };
    return R;
  };

  CR.make = async function ({ host, base = "assets/santa/rig/", flip = false, headroom = 1.06, maxFps = 60, reducedMotion, skin = null } = {}) {
    if (!host || typeof PIXI === "undefined" || !PIXI.MeshSimple || !PIXI.Application) return null;   // (no WebGL at all: app.init below says so - a context made only to ask stalled the page for ~100 ms)
    const still = reducedMotion !== undefined ? reducedMotion : !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
    let res = resFor(host), man, geoBuf, clipBuf;
    const wantOf = () => Math.max(80, host.clientHeight) / headroom * resFor(host) / man.rest_height;   // texels per art px
    const pick = (g, want) => man.atlas[g].find(d => d.d >= want) || man.atlas[g][man.atlas[g].length - 1];
    // a group's atlas pages, from a skin's folder where it has them
    const pagesOf = (g, D, sk) => Promise.all(D.pages.map(p => sk ? image(sk.base + p).catch(() => image(base + p)) : image(base + p)));
    let D = null, corePages;
    try {
      const r = await fetch(base + "rig.json", { priority: "high" });
      if (!r.ok) throw new Error(base + "rig.json -> HTTP " + r.status);
      man = await r.json();
      D = Object.fromEntries(Object.keys(man.atlas).map(g => [g, pick(g, wantOf())]));
      [geoBuf, clipBuf, corePages] = await Promise.all([bytes(base + man.geo), bytes(base + man.clips_bin), pagesOf("core", D.core, skin)]);
    } catch (e) { console.warn("character rig failed to load:", e.message); return null; }
    const raw = new Int16Array(clipBuf), QA = man.clips_q[0], QT = man.clips_q[1], fps = man.fps, B = man.bones.length;
    if (!man.clips.idle) return null;

    const stageEl = document.createElement("div");
    stageEl.className = "charstage";
    Object.assign(stageEl.style, { position: "absolute", pointerEvents: "none", left: "0", top: "0", width: "0", height: "0" });
    if (getComputedStyle(host).position === "static") host.style.position = "relative";
    host.appendChild(stageEl);
    const place = () => {
      const h = host.clientHeight, w = host.clientWidth;
      Object.assign(stageEl.style, { left: (-ROOM.side * h) + "px", top: (-ROOM.top * h) + "px", width: (w + 2 * ROOM.side * h) + "px", height: (h * (1 + ROOM.top + ROOM.bottom)) + "px" });
    };
    place();
    const app = new PIXI.Application();
    try {
      await Load.gpu(() => app.init({ backgroundAlpha: 0, antialias: true, autoDensity: true, resolution: res, resizeTo: stageEl, preference: "webgl", hello: false }));
    } catch (e) { stageEl.remove(); return null; }
    app.ticker.maxFPS = window.FrameLoop && maxFps >= 60 ? 0 : maxFps;   // (frameloop.js already gives about 60 a second)
    app.canvas.style.display = "block";
    stageEl.appendChild(app.canvas);
    let alive = true, dirty = true, frozen = false;
    const touch = () => { dirty = true; };
    app.ticker.remove(app.render, app);
    app.ticker.add(() => { if (dirty) { dirty = false; app.render(); } }, null, PIXI.UPDATE_PRIORITY.LOW);

    const actor = new PIXI.Container();
    app.stage.addChild(actor);
    const layer = () => actor.addChild(new PIXI.Container());
    // ---- his feet's and hooves' shadows on the snow, under every piece: soft, in the snow's own cool shade. A spot on a bone
    // slides with it and fades as it lifts; a spot of one figure shows with that figure
    const shadeLayer = layer(), contact = [];
    const ctint = parseInt(String((man.contact || {}).tint || "#5b5898").replace("#", ""), 16);
    for (const sp of (man.contact || { spots: [] }).spots) {
      const s = new PIXI.Sprite(PIXI.Texture.from(contactCanvas()));
      s.anchor.set(.5); s.alpha = sp.a; s.tint = ctint; s.width = sp.w; s.height = sp.h; s.position.set(sp.at[0], sp.at[1]);
      shadeLayer.addChild(s);
      contact.push({ s, sp, j: sp.bone === undefined ? -1 : sp.bone * 6, sx: s.scale.x, sy: s.scale.y });
    }

    // ---- the pieces: one mesh each on its group's atlas page; a group's pages may come after him (they stay unseen till then)
    const bodyLayer = layer(), pageTex = {}, groupUp = {};
    const toTex = im => {
      const t = PIXI.Texture.from(im);
      t.source.autoGenerateMipmaps = true; t.source.autoGarbageCollect = false;
      t.source.style.minFilter = "linear"; t.source.style.mipmapFilter = "linear";
      return t;
    };
    const parts = man.parts.map(p => ({ p, mesh: null, rest: Float32Array.from(new Int16Array(geoBuf, p.o_pos, p.verts * 2), v => v / 8), bi: new Uint16Array(geoBuf, p.o_bi, p.verts * 4),
      bw: new Uint8Array(geoBuf, p.o_bw, p.verts * 4), fv: p.fv === undefined || !man.face ? -1 : p.fv, a: 0, hidden: false,
      fig: p.slot === "fig", b: p.who === "b" }));
    const meshFor = q => {
      const p = q.p, fr = D[p.group].frames[p.tex], page = pageTex[p.group][fr[0]], pw = page.source.width, ph = page.source.height;
      const uv0 = Float32Array.from(new Uint16Array(geoBuf, p.o_uv, p.verts * 2), v => v / 65535), uvs = new Float32Array(p.verts * 2);
      for (let i = 0; i < p.verts; i++) { uvs[2 * i] = (fr[1] + uv0[2 * i] * fr[3]) / pw; uvs[2 * i + 1] = (fr[2] + uv0[2 * i + 1] * fr[4]) / ph; }
      const mesh = new PIXI.MeshSimple({ texture: page, vertices: new Float32Array(q.rest), uvs, indices: new Uint16Array(new Uint16Array(geoBuf, p.o_idx, p.tris * 3)) });
      mesh.autoUpdate = false;                                   // (its vertices are sent only when it is on show: deform())
      mesh.visible = false; mesh.tint = light.body;
      q.mesh = mesh; q.buf = mesh.geometry.getBuffer("aPosition");
      return mesh;
    };
    const light = { body: 0xffffff, from: 0, to: null, t0: 0, ms: 0 };
    const holder = parts.map(() => bodyLayer.addChild(new PIXI.Container()));      // back to front: a piece that comes later goes in at its own place
    const addGroup = (g, ims) => {
      pageTex[g] = ims.map(toTex);
      parts.forEach((q, i) => { if (q.p.group === g) holder[i].addChild(meshFor(q)); });
      groupUp[g] = true;
    };
    addGroup("core", corePages);
    // the other groups: a moment after he stands there, uploaded one page a frame, never in the way of a spin's first frames
    let skinNow = skin;
    const later = async () => {
      for (const g of Object.keys(man.atlas)) {
        if (groupUp[g] || !alive) continue;
        try {
          const ims = await pagesOf(g, D[g], skinNow);
          if (!alive) return;
          addGroup(g, ims);
          for (const t of pageTex[g]) { await new Promise(r => requestAnimationFrame(r)); if (!alive) return; try { app.renderer.texture.initSource(t.source); } catch (e) { /* on first draw */ } }
        } catch (e) { console.warn("character rig:", e.message); }
      }
    };
    const usable = clip => { const C = man.clips[clip]; return !!C && (C.groups || []).every(g => groupUp[g]); };

    // ---- sprites off the core atlas (ember, halo, coin, snow, ash)
    const tex = key => {
      const fr = D.core.frames["fx_" + key];
      return fr ? new PIXI.Texture({ source: pageTex.core[fr[0]].source, frame: new PIXI.Rectangle(fr[1], fr[2], fr[3], fr[4]) }) : null;
    };
    const liveLayer = layer(), glowLayer = layer();
    let LT = {};
    const cutSprites = () => { LT = {}; for (const k of man.live_fx) LT[k] = tex(k); };
    cutSprites();
    const add = (t, blend) => { const s = new PIXI.Sprite(t); s.anchor.set(.5); s.blendMode = blend; s.visible = false; glowLayer.addChild(s); return s; };
    const halo = add(LT.halo, "add"), flameHalo = add(LT.halo, "add"), ember = add(LT.ember, "add");
    // the cigar in his teeth burns behind a hand that passes in front of it: its glow lies just over his heads, and comes to the
    // top only with the cigar that is in his hand (or in a whole-body drawing)
    const teeth = bodyLayer.addChildAt(new PIXI.Container(), 1 + parts.reduce((k, q, i) => (q.p.slot === "head" ? i : k), 0));
    const emberIn = top => { const L = top ? glowLayer : teeth; if (ember.parent !== L) { L.addChild(halo); L.addChild(ember); } };

    // ---- the cigar's smoke: the Blender fluid-sim puffs (smokefx.js), each a clip let go in the air
    const SIM = {}, SMOKE = man.smoke || {};
    let simOn = false;
    if (window.SmokeFX && !still) new Promise(r => Load.later(2, () => SmokeFX.load(["wisp_a", "wisp_b", "wisp_c"].concat(SMOKE.load || [])).then(l => { r(l); return l; }))).then(list => {
      const up = [];
      for (const c of list) {
        if (!c) continue;
        const I = c.info, src = PIXI.Texture.from(c.img).source, fr = [];
        src.autoGarbageCollect = false; up.push(src);
        for (let f = 0; f < I.frames; f++) fr.push(new PIXI.Texture({ source: src, frame: new PIXI.Rectangle((f % I.cols) * I.fw, Math.floor(f / I.cols) * I.fh, I.fw, I.fh) }));
        SIM[I.src.split("/").pop().replace(".webp", "")] = { I, fr };
      }
      simOn = Object.keys(SIM).length > 0;
      const upload = () => { const s = up.shift(); if (!s || !alive) return; try { app.renderer.texture.initSource(s); } catch (e) { /* on first draw */ } requestAnimationFrame(upload); };
      requestAnimationFrame(upload);
    }).catch(() => {});

    // ---- the tracks
    const NB = man.face ? Math.max(B, ...man.face.drive.map(d => d[0] + 1)) : B;
    const M = new Float32Array(NB * 6), S = new Float32Array(B * 6);
    const MB = M.subarray(0, B * 6);
    for (let i = 0; i < NB; i++) M[6 * i] = M[6 * i + 3] = 1;
    const FR = man.face ? faceRig(man, M) : null, FV = FR ? FR.vis : null;
    const NAMES = ["santa", "head", "brutus"], HEADB = new Set([...man.headbones, ...(man.beards || [])]), SKULL = (man.skull || 0) * 6, BEARD = (man.beards || []).map(b => b * 6), CHEST = man.chest * 6;
    const trackOf = man.bones.map((b, i) => HEADB.has(i) ? 1 : b.startsWith("b_") ? 2 : 0);
    for (const C of Object.values(man.clips)) { C.k = [[], [], []]; C.b.forEach((b, i) => C.k[trackOf[b]].push([i, b * 6])); C.chestAt = C.b.indexOf(man.chest); }
    const T = NAMES.map((n, i) => ({ i, clip: null, t0: 0, last: -1, wait: false, held: false, fade: null, cut: 0, snap: new Float32Array(B * 6), live: new Uint8Array(B), has: new Uint8Array(B) }));
    const BASE = ["idle", "g_look", "b_idle"];
    const slots = {};
    for (const s of Object.keys(man.slots)) slots[s] = { cur: null, kick: 0 };
    const SLOT_T = { fig: 0, hand: 0, arml: 0, head: 1, bhead: 2 };
    const REL = new Float32Array(B * 6);                          // the head's bones in his chest's space, as they stand
    const inv = (m, j, out) => { const a = m[j], b = m[j + 1], c = m[j + 2], d = m[j + 3], e = 1 / (a * d - b * c || 1e-6), x = m[j + 4], y = m[j + 5];
      out[0] = d * e; out[1] = -b * e; out[2] = -c * e; out[3] = a * e; out[4] = (c * y - d * x) * e; out[5] = (b * x - a * y) * e; };
    const mul = (A, i, Bm, j, O, k) => { const a = A[i], b = A[i + 1], c = A[i + 2], d = A[i + 3], x = A[i + 4], y = A[i + 5], p = Bm[j], q = Bm[j + 1], r = Bm[j + 2], s = Bm[j + 3], u = Bm[j + 4], v = Bm[j + 5];
      O[k] = a * p + c * q; O[k + 1] = b * p + d * q; O[k + 2] = a * r + c * s; O[k + 3] = b * r + d * s; O[k + 4] = a * u + c * v + x; O[k + 5] = b * u + d * v + y; };
    const I6 = new Float32Array(6), L6 = new Float32Array(6);

    // the clip's bone k on frame f, eased
    const sampleTo = (C, ks, f, out) => {
      const n = C.frames, W = C.b.length * 6, o = C.o / 2, i1 = Math.floor(f), t = f - i1;
      const at = k => o + (C.loop ? ((k % n) + n) % n : C.wrap && k >= C.wrap[1] ? C.wrap[0] + (k - C.wrap[1]) : Math.max(0, Math.min(n - 1, k))) * W;
      const a1 = at(i1), a0 = at(i1 - 1), a2 = at(i1 + 1), a3 = at(i1 + 2);
      for (const [i, j] of ks) {
        const k = i * 6;
        for (let q = 0; q < 6; q++) {
          const z = k + q, v = t < 1e-4 ? raw[a1 + z] : catmull(raw[a0 + z], raw[a1 + z], raw[a2 + z], raw[a3 + z], t);
          out[j + q] = v * (q < 4 ? QA : QT);
        }
      }
    };
    const frameOf = (t, now) => {
      const C = man.clips[t.clip], f = (now - t.t0) * fps / 1000, L = C.loop_at;
      C.wrap = null;
      if (C.loop) return f % C.frames;
      if (L && t.wait) { if (f < L[1]) return f; C.wrap = L; return L[0] + (f - L[0]) % (L[1] - L[0]); }
      return Math.min(f, C.frames - 1);
    };
    const startOne = (t, clip, now, wait, from = 0) => {
      const C = man.clips[clip];
      if (t.clip) { (t.i === 1 ? t.snap.set(REL) : t.snap.set(MB)); t.fade = now; t.cut = C.cut || 6; if (FR) FR.hold(t.i); }
      t.live.fill(0);
      if (t.clip) for (const [, j] of man.clips[t.clip].k[t.i]) t.live[j / 6] = 1;
      // (a clip carries only the beards of the faces it shows: another face's came along with his skull, and is faded from there)
      if (t.clip && t.i === 1) for (const j of BEARD) if (!t.live[j / 6]) { t.snap.copyWithin(j, SKULL, SKULL + 6); t.live[j / 6] = 1; }
      t.clip = clip; t.t0 = now - from * 1000 / fps; t.last = from - .001; t.wait = !!wait; t.C = C;
    };
    const start = (clip, now, wait, from) => { for (const tr of man.clips[clip].tracks) startOne(T[NAMES.indexOf(tr)], clip, now, wait, from); };
    // another drawing, now. One the clip did not lead up to (it was cut short) comes in under a smear of its own (kick)
    const setSlot = (s, a, now, led) => { const o = slots[s]; if (o.cur === a || !a) return; o.cur = a; o.kick = led ? 0 : now; };
    const attAt = (keys, f) => { let a = null; for (const k of keys) { if (k[0] <= f + .001) a = k; else break; } return a; };

    // ---- where he looks: a little lean of the head over whatever it is doing (critically damped)
    const look = { r: 0, x: 0, vr: 0, vx: 0, tr: 0, tx: 0, on: 1 };
    const stepLook = dt => {
      const w = 11, sp = (p, v, t) => { const e = Math.exp(-w * dt), d = p - t, q = (v + w * d) * dt; return [t + (d + q) * e, (v - w * q) * e]; };
      const free = T[1].C && T[1].C.tracks.length === 1 ? 1 : .35;
      [look.r, look.vr] = sp(look.r, look.vr, look.tr * free);
      [look.x, look.vx] = sp(look.x, look.vx, look.tx * free);
    };

    // ---- posing
    const poseTracks = (now, fs) => {
      for (const t of T) {
        const C = t.C, ks = C.k[t.i], f = fs[t.i];
        let a = 0;
        if (t.fade !== null) { a = 1 - (now - t.fade) * fps / 1000 / t.cut; if (a <= 0) { t.fade = null; a = 0; } else a = a * a * (3 - 2 * a); }
        if (t.i !== 1) {
          sampleTo(C, ks, f, M);
          if (a) for (const [, j] of ks) if (t.live[j / 6]) for (let q = j; q < j + 6; q++) M[q] += (t.snap[q] - M[q]) * a;
          continue;
        }
        // his head: into his chest's space, faded there, leaned toward what he looks at, and back onto the chest as it is now
        sampleTo(C, ks, f, S);
        if (C.chestAt >= 0 && T[0].clip === t.clip) { sampleTo(C, [[C.chestAt, CHEST]], f, S); inv(S, CHEST, I6); } else I6.set([1, 0, 0, 1, 0, 0]);
        const th = look.r * Math.PI / 180, co = Math.cos(th), si = Math.sin(th), nx = man.neck[0], ny = man.neck[1];
        L6.set([co, -si, si, co, nx + look.x - (co * nx + si * ny), ny - (-si * nx + co * ny)]);
        for (const [, j] of ks) {
          mul(I6, 0, S, j, REL, j);
          if (a && t.live[j / 6]) for (let q = j; q < j + 6; q++) REL[q] += (t.snap[q] - REL[q]) * a;
        }
        for (const [, j] of ks) { mul(L6, 0, REL, j, S, 0); mul(M, CHEST, S, 0, M, j); }
        if (ks.length < HEADB.size) { t.has.fill(0); for (const [, j] of ks) t.has[j / 6] = 1; for (const j of BEARD) if (!t.has[j / 6]) M.copyWithin(j, SKULL, SKULL + 6); }
      }
    };
    const on = (s, v) => slots[s].cur === v;
    const KICK = { fig: 1, hand: 1, arml: 1, head: .5, bhead: .5 }, AXES = {};      // which axes each drawing has a smear along
    for (const p of man.parts) if (p.sm) for (const v of p.att) ((AXES[p.slot] = AXES[p.slot] || {})[v] = AXES[p.slot][v] || []).push(p.sm);
    const thin = k => 1 - Math.max(0, Math.min(1, (k - .5) * 2));                   // the sharp drawing under a smear: whole till half way
    const smAt = {};
    let onlySet = null;
    const show = (now, fs) => {
      for (const s in SLOT_T) {
        const t = T[SLOT_T[s]], K = t.C.sm && t.C.sm[s], o = slots[s], ax = (AXES[s] || {})[o.cur] || [];
        const m = smAt[s] = { h: K && K.h ? keyAt(K.h, fs[t.i]) : 0, v: K && K.v ? keyAt(K.v, fs[t.i]) : 0, top: 0 };
        if (o.kick && ax.length) { const k = KICK[s] * Math.max(0, 1 - (now - o.kick) / 100); if (k > 0) m[ax[0]] = Math.max(m[ax[0]], k); else o.kick = 0; }
        for (const x of ax) m.top = Math.max(m.top, m[x]);
      }
      const main = on("fig", "main") ? thin(smAt.fig.top) : 0, noB = man.skips_b.includes(slots.fig.cur) ? 1 : 0;
      for (const q of parts) {
        if (!q.mesh) continue;
        const p = q.p;
        let a = q.b ? 1 - noB : q.fig ? 1 : main;
        if (p.slot && a) {
          if (!p.att.includes(slots[p.slot].cur)) a = 0;
          else if (p.sm) a *= Math.min(1, 2 * smAt[p.slot][p.sm]);
          else if (q.fv < 0 && p.att.length === 1) a *= thin(smAt[p.slot].top);      // (his cuff, shared by several hands, stays)
        }
        if (a && q.fv >= 0) a *= FV[q.fv];
        if (q.hidden) a = 0;
        q.mesh.visible = a > .004;
        q.mesh.alpha = a;
      }
      deform();
      for (const c of contact) {
        const sp = c.sp, fg = sp.fig ? +on("fig", sp.fig) : sp.nofig ? +!on("fig", sp.nofig) : 1;
        c.s.visible = fg > .01;
        if (!c.s.visible) continue;
        if (c.j < 0) { c.s.alpha = sp.a * fg; continue; }
        const j = c.j, x = sp.at[0], y = sp.at[1], lift = Math.max(0, y - (M[j + 1] * x + M[j + 3] * y + M[j + 5])), k = Math.max(.45, 1 - lift / 90);
        c.s.position.x = M[j] * x + M[j + 2] * y + M[j + 4];
        c.s.scale.set(c.sx * k, c.sy * k); c.s.alpha = sp.a * Math.max(.22, 1 - lift / 70) * fg;
      }
      touch();
    };
    const deform = () => {
      for (const q of parts) {
        if (!q.mesh || !q.mesh.visible) continue;
        const v = q.mesh.vertices, rest = q.rest, bi = q.bi, bw = q.bw, n = rest.length;
        for (let i = 0, k = 0; i < n; i += 2, k += 4) {
          const x = rest[i], y = rest[i + 1];
          let sx = 0, sy = 0;
          for (let e = k; e < k + 4; e++) {                        // (weights come heaviest first: a zero ends them)
            const w = bw[e];
            if (!w) break;
            const j = bi[e] * 6;
            sx += w * (M[j] * x + M[j + 2] * y + M[j + 4]); sy += w * (M[j + 1] * x + M[j + 3] * y + M[j + 5]);
          }
          v[i] = sx / 255; v[i + 1] = sy / 255;
        }
        q.buf.update();
      }
    };

    // ---- points: where things leave from him, by the drawing on show (art px)
    const pointOf = name => {
      const L = man.points[name];
      if (!L) return null;
      const fig = slots.fig.cur;
      let any = null;
      for (const e of L) { if (!e[0]) any = e; else if (slots[e[0]].cur === e[1] && (e[0] === "fig" || fig === "main")) return e; }
      return fig === "main" ? any : null;
    };
    const pointAt = name => { const e = pointOf(name); if (!e) return null; const j = e[2] * 6, x = e[3], y = e[4]; return { x: M[j] * x + M[j + 2] * y + M[j + 4], y: M[j + 1] * x + M[j + 3] * y + M[j + 5], j }; };

    // ---- live particles
    const particles = [], pool = [];
    const sprite = t => {
      const s = pool.pop() || new PIXI.Sprite();
      s.texture = t; s.anchor.set(.5); s.visible = true; s.alpha = 1; s.rotation = 0; s.scale.set(1); s.tint = 0xffffff;
      liveLayer.addChild(s);
      return s;
    };
    let seed = 7919, lastWisp = 0, wispGap = 1500;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
    const simPuff = (name, at, h, t0, o = {}) => {
      const S0 = SIM[name];
      if (!S0) return;
      const s = sprite(S0.fr[0]);
      s.visible = false;
      s.anchor.set(S0.I.anchor[0] / S0.I.fw, S0.I.anchor[1] / S0.I.fh);
      particles.push({ s, sim: S0, at, t0, life: S0.I.frames / S0.I.fps * 1000, k: h / S0.I.fh * (.85 + .3 * rnd()), flip: o.flip === undefined ? rnd() < .5 : !!o.flip,
                       from: null, dx: o.dx || 0, dy: o.dy || 0, rot: o.rot || 0, a: o.a === undefined ? 1 : o.a, grow: o.grow === undefined ? 1 : o.grow });
    };
    // a thing thrown: art px a second, falling (g), turning, over `life` ms
    const thrown = (t, p, vx, vy, o = {}) => {
      if (!t || !p) return;
      const s = sprite(Array.isArray(t) ? t[0] : t);
      particles.push({ s, fr: Array.isArray(t) ? t : null, t0: performance.now() + (o.wait || 0), life: o.life || 900, x: p.x, y: p.y, vx, vy, g: o.g === undefined ? 2600 : o.g, r0: o.r0 === undefined ? rnd() * 6.28 : o.r0,
                       vr: (rnd() - .5) * (o.spin === undefined ? 9 : o.spin), k: (o.size || 40) / (Array.isArray(t) ? t[0] : t).frame.height, floor: o.floor || 0, fps: o.fps || 0, whole: !!o.whole });
    };
    const COIN = () => LT.coin0 ? [0, 1, 2, 3, 4, 5, 6, 7].map(i => LT["coin" + i]) : null;
    const spawn = (kind, now) => {
      if (still) return;
      if (kind[0] === "~") { if (CR.sound) CR.sound(kind.slice(1)); return; }      // his foley, on the clip's own frame (santaplay.js)
      const lump = () => (rnd() < .5 ? LT.snowa : LT.snowb);
      if (kind === "snow") {                                       // off his back as he shakes: to both sides, up and down
        const j = man.bones.indexOf("b_body") * 6;
        for (let i = 0; i < 4; i++) {
          const x = 60 + 560 * rnd(), y = 1190 + 90 * rnd();
          thrown(lump(), { x: M[j] * x + M[j + 2] * y + M[j + 4], y: M[j + 1] * x + M[j + 3] * y + M[j + 5] }, (rnd() - .5) * 1100, -300 - 620 * rnd(), { size: 16 + 26 * rnd(), life: 700 + 300 * rnd(), floor: 1522 });
        }
        return;
      }
      if (kind === "kick") { for (let i = 0; i < 5; i++) thrown(lump(), { x: (slots.fig.cur === "rodeo" ? 180 + 600 * rnd() : 140), y: 1512 }, 120 + 520 * rnd() * (rnd() < .3 ? -1 : 1), -260 - 420 * rnd(), { size: 14 + 22 * rnd(), life: 620, floor: 1524 }); return; }
      if (kind === "spit") { const j = man.bones.indexOf("b_head") * 6, x = 118, y = 1216, p = { x: M[j] * x + M[j + 2] * y + M[j + 4], y: M[j + 1] * x + M[j + 3] * y + M[j + 5] }; for (let i = 0; i < 4; i++) thrown(lump(), p, -300 - 380 * rnd(), -120 - 260 * rnd(), { size: 9 + 8 * rnd(), life: 420 }); return; }
      if (kind === "coins") {                                       // both hands empty themselves at the sky
        const C = COIN();
        for (const h of ["hands", "hands2"]) for (let i = 0; i < 5; i++) thrown(C, pointAt(h), (rnd() - .5) * 760 + (h === "hands" ? -90 : 90), -900 - 760 * rnd(), { size: 54 + 22 * rnd(), life: 1500, g: 2100, fps: 15 + 9 * rnd(), spin: 5 });
        return;
      }
      if (kind === "coinfall") {                                    // the one he picks out of the air: over his open hand, in it when it closes
        const p = pointAt("palm");
        if (p) thrown(COIN(), { x: p.x, y: p.y - 438 }, 0, 1270, { size: 62, life: 266, fps: 18, spin: 0, whole: true });
        return;
      }
      if (kind === "coinup") {                                      // his own game with it: up off the thumb and down into the hand 23 frames on
        const p = pointAt("toss"), T = 22.5 / fps, up = 330;
        if (p) thrown(COIN(), { x: p.x, y: p.y }, -46 / T, -4 * up / T, { size: 106, life: T * 1000, g: 8 * up / (T * T), fps: 30, spin: 0, r0: Math.PI / 2, whole: true });
        return;
      }
      if (kind === "bite") { const p = pointAt("toss"); for (let i = 0; i < 3; i++) thrown(LT.ember, p, 160 + 260 * rnd(), -160 - 260 * rnd(), { size: 12, life: 200, g: 1600 }); return; }
      if (kind === "ash") { thrown(LT.ash, pointAt("tip"), 20, 30, { size: 22, life: 900, g: 1500, spin: 5 }); return; }
      if (kind === "strike" || kind === "spark" || kind === "crack") {
        const p = kind === "crack" ? null : pointAt("flame");
        for (let i = 0; i < 6; i++) thrown(LT.ember, p, (rnd() - .3) * 620, -120 - 420 * rnd(), { size: 11 + 8 * rnd(), life: 240 + 160 * rnd(), g: 1700 });
        return;
      }
      const spec = simOn ? SMOKE[kind === "exhale1" ? "exhale" : kind] : null;
      if (!spec) return;
      const own = Array.isArray(spec) ? (kind === "exhale1" ? spec.slice(1) : spec) : [spec.pick[Math.floor(rnd() * spec.pick.length)]];
      for (const e of own) if (SIM[e.clip]) simPuff(e.clip, e.at || "mouth", e.h || 400, now + (kind === "exhale1" ? 0 : e.delay || 0), e);
    };
    const stepParticles = now => {
      for (let i = particles.length - 1; i >= 0; i--) {
        const p = particles[i], s = p.s, u = (now - p.t0) / p.life;
        if (u >= 1) { s.visible = false; liveLayer.removeChild(s); pool.push(s); particles.splice(i, 1); continue; }
        if (u < 0) { s.visible = false; continue; }
        if (p.sim) {                                                // rides the point it leaves from for its first frames only
          const f = Math.min(p.sim.fr.length - 1, Math.floor((now - p.t0) / 1000 * p.sim.I.fps));
          s.texture = p.sim.fr[f];
          if (!p.from || f < 4) p.from = pointAt(p.at) || p.from;
          if (!p.from) { s.visible = false; continue; }
          s.visible = true;
          const e = 1 - (1 - u) * (1 - u), k = p.k * (p.grow + (1 - p.grow) * Math.min(1, u / .3));
          s.position.set(p.from.x + p.dx * e, p.from.y + p.dy * e);
          s.scale.set(p.flip ? -k : k, k); s.rotation = p.rot; s.alpha = p.a * Math.min(1, u / .06);
          continue;
        }
        const t = (now - p.t0) / 1000;
        let y = p.y + p.vy * t + .5 * p.g * t * t;
        if (p.floor && y > p.floor) { y = p.floor; }
        s.visible = true;
        s.position.set(p.x + p.vx * t, y);
        if (p.fr) s.texture = p.fr[Math.floor(t * p.fps) % p.fr.length];
        s.rotation = p.r0 + p.vr * t;
        s.scale.set(p.k * (u > .82 && !p.whole ? (1 - u) / .18 : 1));            // (it goes small, it does not fade)
      }
    };
    const emitBetween = (C, f0, f1, now) => { if (C.emit) for (const [fr, kind] of C.emit) if (fr > f0 && fr <= f1) spawn(kind, now); };

    // ---- the scene's light on him: every piece multiplied by `body`, eased over a moment
    const rgb = c => [(c >> 16) & 255, (c >> 8) & 255, c & 255];
    const mixc = (a, b, k) => { const A = rgb(a), Z = rgb(b); return (Math.round(A[0] + (Z[0] - A[0]) * k) << 16) | (Math.round(A[1] + (Z[1] - A[1]) * k) << 8) | Math.round(A[2] + (Z[2] - A[2]) * k); };
    const mixMul = (a, b) => { const A = rgb(a), Z = rgb(b); return (Math.round(A[0] * Z[0] / 255) << 16) | (Math.round(A[1] * Z[1] / 255) << 8) | Math.round(A[2] * Z[2] / 255); };
    const relight = now => {
      if (light.to !== null) { const k = light.ms > 0 ? Math.max(0, Math.min(1, (now - light.t0) / light.ms)) : 1; light.body = mixc(light.from, light.to, k * k * (3 - 2 * k)); if (k >= 1) light.to = null; }
      for (const q of parts) if (q.mesh) q.mesh.tint = light.body;
      for (const c of contact) c.s.tint = mixMul(ctint, light.body);
      touch();
    };
    // ---- near snow: a few of the scene's flakes in front of him, fading at his canvas's edges
    const flakeLayer = layer(), flakes = [];
    let flakeTex = null, viewBox = null, frnd = 48271;
    const fr01 = () => ((frnd = (frnd * 48271) % 2147483647) - 1) / 2147483646;
    const setSnow = n => {
      n = still ? 0 : Math.max(0, Math.min(40, n | 0));
      if (!flakeTex) {
        const cv = document.createElement("canvas"); cv.width = cv.height = 32;
        const g = cv.getContext("2d"); g.fillStyle = "#fff"; g.beginPath(); g.arc(16, 16, 14, 0, 6.2832); g.fill();
        flakeTex = PIXI.Texture.from(cv);
      }
      while (flakes.length < n) {
        const s = new PIXI.Sprite(flakeTex), z = fr01(); s.anchor.set(.5); flakeLayer.addChild(s);
        flakes.push({ s, u: fr01(), v: fr01(), r: 5 + z * 11, fall: .045 + z * .075, sway: fr01() * 6.28, sw: .5 + fr01() * .9, a: .55 + z * .4 });
      }
      flakes.forEach((p, i) => { p.s.visible = i < n; p.on = i < n; });
      touch();
    };
    const stepFlakes = dt => {
      if (!flakes.length || !viewBox) return;
      const { x0, x1, y0, y1 } = viewBox;
      for (const p of flakes) {
        if (!p.on) continue;
        p.v += p.fall * dt; p.sway += p.sw * dt;
        if (p.v > 1) { p.v -= 1; p.u = fr01(); }
        const edge = Math.min(1, p.u / .1, (1 - p.u) / .1, p.v / .12, (1 - p.v) / .1);
        p.s.position.set(x0 + p.u * (x1 - x0) + Math.sin(p.sway) * 34, y0 + p.v * (y1 - y0));
        p.s.scale.set(p.r / 14); p.s.alpha = p.a * Math.max(0, edge);
      }
    };

    // ---- the figure on its canvas: his ground line on the box's bottom edge, centred, sized by the box's height
    let fitting = false;
    const fit = () => {
      if (fitting || !alive) return;
      place();
      const h = host.clientHeight;
      if (!h) return;
      const r2 = resFor(host), sw = stageEl.clientWidth, sh = stageEl.clientHeight, resOff = Math.abs(r2 - res) / res > .08;
      if (sw > 0 && sh > 0 && (resOff || Math.abs(app.screen.width - sw) > 1 || Math.abs(app.screen.height - sh) > 1)) {
        if (resOff) res = r2;
        fitting = true;
        try { app.renderer.resize(sw, sh, res); } catch (e) { /* next resize */ }
        fitting = false;
      }
      const k = h / headroom / man.rest_height;
      actor.pivot.set(man.cx, man.ground_y); actor.scale.set(flip ? -k : k, k);
      actor.position.set(app.screen.width / 2, h * (1 + ROOM.top));
      viewBox = { x0: man.cx - app.screen.width / 2 / k, x1: man.cx + app.screen.width / 2 / k, y0: man.ground_y - h * (1 + ROOM.top) / k, y1: man.ground_y + h * ROOM.bottom / k };
      touch();
    };
    let ro = null, boxH = -1;   // boxH: his box's height as the observer last had it (asking the page every frame laid it out twice)
    if (window.ResizeObserver) { ro = new ResizeObserver(() => { boxH = host.clientHeight; fit(); }); ro.observe(host); }
    app.renderer.on("resize", fit);
    fit();

    // ---- the clock
    const lengthOf = clip => (man.clips[clip].loop ? man.clips[clip].frames : man.clips[clip].frames - 1) * 1000 / fps;
    const fs = [0, 0, 0];
    let lastT = 0, lastDraw = 0, glow = .4, gone = false;
    const setEmber = (now, f) => {
      const g = keyAt(T[1].C.ember || T[0].C.ember || [[0, .42]], fs[1]);
      glow += (g - glow) * .3;
      const fl = 1 + .07 * Math.sin(now / 107) + .04 * Math.sin(now / 68 + 1.3), q = still ? null : pointAt("tip");
      ember.visible = halo.visible = !!q && !onlySet;
      emberIn(slots.fig.cur !== "main" || slots.hand.cur === "cigar");
      if (q) {
        const c = ember.texture.frame.width, w = halo.texture.frame.width;
        ember.position.set(q.x, q.y); ember.scale.set((.6 + .55 * glow) * fl * 46 / c); ember.alpha = Math.min(1, .4 + .6 * glow);
        halo.position.set(q.x - 8, q.y + 6); halo.scale.set((90 + 190 * glow) * fl / w); halo.alpha = Math.min(.5, .05 + .4 * glow) * fl;   // (it warms the beard under it)
      }
      const e = pointAt("flame"), s = e ? Math.hypot(M[e.j + 2], M[e.j + 3]) : 0;
      flameHalo.visible = s > .15 && !onlySet;
      if (flameHalo.visible) { flameHalo.position.set(e.x, e.y); flameHalo.scale.set(330 * Math.min(1.5, s) * fl / flameHalo.texture.frame.width); flameHalo.alpha = .46 * Math.min(1.2, s) * fl; }
    };
    const tick = () => {
      const now = performance.now();
      // nothing at all while he is not on the screen
      if (host.hidden || !(boxH < 0 ? host.clientHeight : boxH) || document.documentElement.classList.contains("biwall") || document.body.classList.contains("menu-still")) { gone = true; return; }      // (biwall: under a bonus intro; menu-still: behind a menu)
      if (gone) { gone = false; fit(); }
      // his quiet base moves a couple of pixels a second: half the frames are enough until something happens
      const busy = T.some(t => !t.C.loop && !(t.i === 1 && t.wait) || t.fade !== null) || particles.some(p => !p.sim) || light.to !== null || look.vr * look.vr + look.vx * look.vx > 4;
      if (!busy && now - lastDraw < 30) return;
      lastDraw = now;
      const dt = Math.min(.1, (now - (lastT || now)) / 1000); lastT = now;
      for (const t of T) if (!t.C.loop && !(t.C.loop_at && t.wait) && now - t.t0 >= lengthOf(t.clip)) startOne(t, BASE[t.i], now, !!man.clips[BASE[t.i]].loop_at);
      const done = new Set();
      for (const t of T) {
        const C = t.C, f = fs[t.i] = frameOf(t, now);
        if (!done.has(t.clip)) {
          done.add(t.clip);
          if (f < t.last) { emitBetween(C, t.last, 1e9, now); emitBetween(C, C.loop_at ? C.loop_at[0] - .01 : -1, f, now); } else emitBetween(C, t.last, f, now);
        }
        t.last = f;
        for (const s in SLOT_T) {
          if (SLOT_T[s] !== t.i || !C.att[s]) continue;
          const k = attAt(C.att[s], f), o = slots[s], face = s === "head" || s === "bhead";
          if (k && k[1] !== o.cur) {
            if (face && k[0] === 0 && f < 3 && t.fade !== null) {      // a clip that opens on another face: it nods into it, eyes shut
              if (t.nod !== t.t0) { t.nod = t.t0; if (t.i === 1) { look.vr -= 150; if (FR) FR.blinkNow(now, 0); } }
              continue;
            }
            setSlot(s, k[1], now, k[0] > 0);
          }
          if (s === "head" && FR) for (const q of C.att.head) if (q[0] > f && q[0] - f < 2.7 && q[1] !== o.cur && t.shut !== q) { t.shut = q; FR.blinkNow(now, 0); }   // (and on every turn)
        }
      }
      stepLook(dt);
      poseTracks(now, fs);
      if (FR) FR.update(T, fs, now, !still);
      show(now, fs);
      setEmber(now);
      if (light.to !== null) relight(now);
      if (simOn && now - lastWisp > wispGap) { lastWisp = now; wispGap = 2400 + 2600 * rnd(); if (pointOf("tip")) spawn("wisp1", now); }
      stepParticles(now);
      stepFlakes(dt);
    };
    const still0 = (clip, f) => {                                   // one still: a clip on a frame, the other tracks at rest
      const now = performance.now();
      for (const t of T) { const mine = man.clips[clip].tracks.includes(NAMES[t.i]); t.clip = mine ? clip : BASE[t.i]; t.C = man.clips[t.clip]; t.fade = null; t.wait = true; fs[t.i] = mine ? f : t.i === 1 ? 72 : 0; }
      for (const s in SLOT_T) { const t = T[SLOT_T[s]], k = t.C.att[s] && attAt(t.C.att[s], fs[t.i]); if (k) { slots[s].cur = k[1]; slots[s].kick = 0; } }
      poseTracks(now, fs);
      if (FR) FR.update(T, fs, now, false);
      show(now, fs); setEmber(now); app.render();
    };
    still0("idle", 0);
    for (const t of T) startOne(t, BASE[t.i], performance.now(), t.i === 1, t.i === 1 ? 72 : 0);
    if (!still) app.ticker.add(tick);
    const onVis = () => { if (document.hidden) app.ticker.stop(); else if (!frozen) { fit(); app.ticker.start(); } };
    document.addEventListener("visibilitychange", onVis);
    if (document.hidden) app.ticker.stop();
    const thaw = () => { if (frozen) { frozen = false; const now = performance.now(); T.forEach(t => startOne(t, BASE[t.i], now, t.i === 1)); if (!still && !document.hidden) app.ticker.start(); } };
    Load.later(2, later);

    const toPage = p => {
      const r = app.canvas.getBoundingClientRect();
      if (!p || !r.width || !app.screen.width) return null;
      const g = actor.toGlobal(p);
      return { x: r.left + g.x * r.width / app.screen.width, y: r.top + g.y * r.height / app.screen.height };
    };
    const player = {
      canvas: app.canvas, man,
      has: clip => !!man.clips[clip],
      ready: usable,
      length: clip => (man.clips[clip] ? lengthOf(clip) : 0),
      play(clip, { wait = false, from = 0 } = {}) {
        if (!alive || still || !usable(clip)) return false;
        thaw(); start(clip, performance.now(), wait, from);
        return true;
      },
      // out of a waiting clip's hold: it goes on from the end of its loop. Returns the ms until its contact frame
      go() {
        const now = performance.now();
        let ms = 0;
        for (const t of T) {
          const C = t.C, L = C && C.loop_at;
          if (!L || !t.wait || t.i === 1 && C.tracks.length === 1) continue;
          const f = fs[t.i], from = f < L[0] ? Math.max(f, L[0] - 3) : L[1];          // (asked for before he is ready: straight through)
          if (f < L[0]) { t.t0 = now - f * 1000 / fps; } else { t.i === 1 ? t.snap.set(REL) : t.snap.set(MB); t.live.fill(1); t.fade = now; t.cut = 3; t.t0 = now - from * 1000 / fps; t.last = from; }
          t.wait = false;
          if (C.contact) ms = Math.max(ms, (C.contact - (f < L[0] ? f : L[1])) * 1000 / fps);
        }
        return ms;
      },
      // on to frame f of what he is doing (its way out, when something else wants him)
      seek(f) {
        const now = performance.now(), c = T[0].clip;
        for (const t of T) { if (t.clip !== c) continue; t.i === 1 ? t.snap.set(REL) : t.snap.set(MB); t.live.fill(1); t.fade = now; t.cut = 3; t.wait = false; t.t0 = now - f * 1000 / fps; t.last = f; }
      },
      frame: () => fs[0],
      look(clip) { if (!alive || still || !usable(clip)) return false; BASE[1] = clip; const t = T[1]; if (t.C.tracks.length > 1 || t.clip === clip) return false; startOne(t, clip, performance.now(), true); if (FR) FR.blinkNow(performance.now(), 0); return true; },
      lookAt(r, x) { look.tr = r; look.tx = x || 0; },
      idle(track) { if (!alive || still) return false; thaw(); const now = performance.now(); for (const t of T) if ((!track || NAMES[t.i] === track) && t.clip !== BASE[t.i]) startOne(t, BASE[t.i], now, t.i === 1); return true; },
      // his first moment again, at once: every track on its base, nothing left of a cut-short act - its hold, its lean, the coins and smoke of it
      rest() {
        if (!alive || still) return false;
        thaw();
        const now = performance.now();
        BASE[1] = "g_look"; look.r = look.x = look.vr = look.vx = look.tr = look.tx = 0;
        for (const t of T) { startOne(t, BASE[t.i], now, t.i === 1); t.fade = null; }
        for (const p of particles.splice(0)) { p.s.visible = false; liveLayer.removeChild(p.s); pool.push(p.s); }
        lastDraw = 0; return true;
      },
      busy: track => { const t = T[NAMES.indexOf(track)]; return !!t.C && !t.C.loop && !(t.i === 1 && t.C.tracks.length === 1); },
      clip: track => T[NAMES.indexOf(track)].clip,
      fig: () => slots.fig.cur,                       // the whole-body drawing on show: where his feet are (scenery.js lays the snow over them)
      state: () => ({ clip: T[0].clip, head: T[1].clip, brutus: T[2].clip, frame: +fs[0].toFixed(1), slots: Object.fromEntries(Object.entries(slots).map(([k, v]) => [k, v.cur])), density: D.core.d, still, groups: Object.keys(groupUp),
                      particles: particles.length, res: +res.toFixed(3), skin: skinNow ? skinNow.name : "base", buffer: [app.canvas.width, app.canvas.height], verts: parts.reduce((n, q) => n + (q.mesh && q.mesh.visible ? q.p.verts : 0), 0) }),
      // the atlas he was loaded with has gone soft for the size he is shown at now (a window grown a lot): remount
      stale: () => { const L = man.atlas.core; return wantOf() > D.core.d * 1.35 && L.some(d => d.d > D.core.d); },
      resize: fit,
      tint(bodyC, ms = 700) {
        if (!alive) return;
        const to = bodyC === undefined ? light.body : typeof bodyC === "string" ? parseInt(bodyC.replace("#", ""), 16) : bodyC;
        if (still || ms <= 0) { light.body = to; light.to = null; relight(0); app.render(); return; }
        light.from = light.body; light.to = to; light.t0 = performance.now(); light.ms = ms;
      },
      weather(n) { setSnow(n); },
      // another outfit: the same atlases drawn again. fetch(): decoded and waiting; wear(): on him now, the old set let go
      async fetch(sk) { const out = { sk, ims: {} }; await Promise.all(Object.keys(man.atlas).map(async g => { out.ims[g] = await pagesOf(g, D[g], sk); })); return out; },
      wear(set) {
        if (!alive || !set) return false;
        for (const g of Object.keys(set.ims)) {
          const old = pageTex[g], neu = pageTex[g] = set.ims[g].map(toTex);
          if (!groupUp[g]) { parts.forEach((q, i) => { if (q.p.group === g) holder[i].addChild(meshFor(q)); }); groupUp[g] = true; }
          else for (const q of parts) if (q.p.group === g) q.mesh.texture = neu[D[g].frames[q.p.tex][0]];
          if (g === "core") { cutSprites(); ember.texture = LT.ember; halo.texture = flameHalo.texture = LT.halo; for (const p of particles.splice(0)) { p.s.visible = false; liveLayer.removeChild(p.s); pool.push(p.s); } }
          if (old) setTimeout(() => old.forEach(t => { try { t.destroy(true); } catch (e) { /* gone */ } }), 200);
        }
        skinNow = set.sk; relight(performance.now()); touch();
        return true;
      },
      emit(kind) { spawn(kind, performance.now()); },
      redraw() { app.render(); },
      // QA: the clock stops and he is drawn on frame f of a clip until resume()
      pose(clip, f) { if (!alive || !usable(clip)) return false; frozen = true; app.ticker.stop(); for (const p of particles.splice(0)) { p.s.visible = false; liveLayer.removeChild(p.s); pool.push(p.s); } still0(clip, f); return true; },
      resume() { thaw(); },
      only(names) { onlySet = names ? new Set(names) : null; for (const q of parts) q.hidden = !!onlySet && !onlySet.has(q.p.name); },
      seed(n) { if (FR) FR.seed(n, performance.now()); seed = (Math.abs(n | 0) % 2147483645) + 1; },
      blink() { if (FR) FR.blinkNow(performance.now()); },
      releases: clip => ((man.clips[clip] && man.clips[clip].release) || []).map(fr => fr * 1000 / fps),
      point: name => pointAt(name),
      clientPoint: name => toPage(pointAt(name)),
      // the coin on his thumb: { x, y, w } window px, w how wide it is drawn - the one that flies takes over from it
      clientCoin() { const p = pointAt("toss"), a = toPage(p), b = p && toPage({ x: p.x + 100, y: p.y }); return a && b ? { x: a.x, y: a.y, w: Math.abs(b.x - a.x) / 100 * (man.coin || 86) } : null; },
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
