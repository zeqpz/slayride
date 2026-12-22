// worldlook.js - what a world looks like on the board: its frame and sign, the frame's lights, the reels' cells, where the
// sacks stand (stream Worlds; docs/rework/BRIEF.md section 4). world.js says WHEN, this says WHAT.
//
//   world:will   the coming world's pictures are fetched and decoded (one world at a time is held besides the base one)
//   world:cover  the swap, under the cover - unless the change is staged (WorldLook.staged = true, set by the bonus intro):
//                then the board keeps its old frame and WorldLook.turn(), once the board is back on screen, changes it in
//                front of the player: ice grows over the logs, iron slams on, the crate is nailed up, nog runs down
//   world:did    the world that was left is let go: its pictures' sources are cleared, so nothing piles up over a session
//
// Pictures: assets/world/<w>/frame_<wide|sq>.webp + .json (tools/slayride/install_world_frames.py: "box" is where the
// picture lies, as fractions of the base frame's), _off / _lit (world_lights.py), tiles_<wide|sq>.webp (install_world_pieces.py).
(function () {
  "use strict";
  const PHONE = !!window.MOBILE, RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const WIDE = matchMedia("(orientation: landscape) and (min-aspect-ratio: 4/3)");
  const dir = w => "assets/world/" + w + "/", side = () => WIDE.matches ? "wide" : "sq";
  const $ = id => document.getElementById(id);
  const packs = new Map();        // world + side -> { frame, off, lit, tiles, json, ready }
  let shown = "base", cells = "base", staged = false, flames = null, turning = null;

  const pic = src => new Promise((res, rej) => {
    const im = new Image();
    im.src = src;
    (im.decode ? im.decode().then(() => res(im)) : new Promise(r => { im.onload = r; im.onerror = rej; }).then(() => res(im))).catch(rej);
  });
  const soft = p => p.catch(() => null);

  function load(w) {
    const k = side(), id = w + ":" + k;
    let p = packs.get(id);
    if (p) return p.ready;
    p = { w, k };
    packs.set(id, p);
    p.ready = (async () => {
      const tiles = soft(pic(dir(w) + "tiles_" + k + ".webp")), tag = soft(pic(dir(w) + "tag.webp"));
      if (w === "snowed" || w === "naughty" || w === "stash") p.fs = Promise.all(["fs_a", "fs_b"].map(n => soft(pic(dir(w) + n + ".webp"))));   // (held, so the sign is there when it drops in)
      if (w !== "base") {
        const j = await fetch(dir(w) + "frame_" + k + ".json").then(r => r.ok ? r.json() : Promise.reject(new Error("no frame for " + w)));
        const fire = j.lights.some(q => q.k === "flame" || q.k === "spark");
        const [frame, off, lit, fl] = await Promise.all([pic(dir(w) + "frame_" + k + ".webp"), j.off ? soft(pic(dir(w) + j.off)) : null,
          j.lit && !PHONE ? soft(pic(dir(w) + j.lit)) : null, fire && !flames ? soft(pic("assets/world/flames.webp")) : flames]);
        if (fl) flames = fl;
        Object.assign(p, { json: j, frame, off, lit });
      }
      p.tiles = await tiles; p.tag = await tag;
      return p;
    })().catch(e => { packs.delete(id); console.warn("world:", w, e && e.message); return null; });
    return p.ready;
  }
  const have = w => packs.get(w + ":" + side());
  // let a world's pictures go (the base cells stay: it is where every bonus ends)
  function drop(keep) {
    for (const [id, p] of packs) {
      if (p.w === "base" || p.w === keep || p.w === shown || p.w === cells) continue;
      for (const f of ["frame", "off", "lit", "tiles", "tag"]) if (p[f]) { p[f].src = ""; p[f] = null; }
      packs.delete(id);
    }
    if (keep === "base" && flames && shown === "base") flames = null;
  }

  // ---- the frame
  const pc = v => (v * 100).toFixed(3) + "%";
  function place(el, box) {   // a picture's box over the base frame's, turning about the board's middle with it
    const [l, t, r, b] = box;
    Object.assign(el.style, { left: pc(l), top: pc(t), width: pc(r - l), height: pc(b - t), transformOrigin: pc((.5 - l) / (r - l)) + " " + pc((.5 - t) / (b - t)) });
  }
  const SK = ["mini", "minor", "major", "max"];
  function lights(w, p) {
    const F = window.FrameLights;
    if (!F || !F.world) return;
    if (w === "base" || !p) { F.world(null); return; }
    F.world({ id: w, lights: p.json.lights.map(q => Object.assign({}, q)), off: p.off, lit: p.lit, flames, aspect: aspect(), opening: opening() });
  }
  const cssNum = n => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(n));
  const opening = () => { const l = cssNum("--fo-l"), t = cssNum("--fo-t"); return [l, t, l + cssNum("--fo-w"), t + cssNum("--fo-h")]; };
  const aspect = () => { const b = $("board"); return b && b.offsetHeight ? b.offsetWidth / b.offsetHeight : 1.12; };
  // the board's frame is this world's from now on
  function frame(w) {
    const board = $("board"), im = $("worldframe"), p = w === "base" ? null : have(w);
    if (!board || !im) return;
    if (w !== "base" && !(p && p.frame)) { load(w).then(q => { if (q && window.World && World.now === w && shown !== w && !staged) { frame(w); drop(w); } }); return; }
    shown = w;
    board.dataset.frame = w;
    if (p) {
      im.src = p.frame.src; place(im, p.json.box);
      for (const lv of SK) if (p.json.sacks[lv]) board.style.setProperty("--sky-" + lv, p.json.sacks[lv].y);
      im.alt = "";
    } else {
      im.removeAttribute("src");
      for (const lv of SK) board.style.removeProperty("--sky-" + lv);
    }
    lights(w, p);
  }

  // ---- the reels' cells: a drawn cell of this world for each (drawTiles asks), six wears laid out so no two alike touch
  const wear = (r, y) => (r * 2 + y * 3 + (r * y) % 2) % 6;
  function stamp(g, w, h, r, y, from) {
    const p = have(from || cells), im = (p && p.tiles) || (have("base") || {}).tiles;   // (not in yet: the wooden cell stands in)
    if (!im || !im.naturalWidth) return false;
    const n = wear(r, y), cw = im.naturalWidth / 3, ch = im.naturalHeight / 2;
    g.drawImage(im, n % 3 * cw, (n / 3 | 0) * ch, cw, ch, 0, 0, w, h);
    return true;
  }
  function setCells(w) {
    if (cells === w) return;
    cells = w;
    $("board").dataset.cells = w;
    plates(w);
    const p = have(w);
    if (!p || !p.tiles) load(w).then(() => { if (cells === w) repaint(); });
    repaint();
  }
  // the free-spins counter hangs in the bonus's own material (hud.css moves it, world.css shapes it; NOG BOMB has no bonus of its own)
  const counter = w => { const s = document.documentElement.style, on = w === "snowed" || w === "naughty" || w === "stash"; for (const k of ["a", "b"]) if (on) s.setProperty("--fs-" + k, `url("${dir(w)}fs_${k}.webp")`); else s.removeProperty("--fs-" + k); };
  const plates = w => { const b = $("board"); if (b) b.style.setProperty("--tag", `url("${dir(w)}tag.webp")`); };   // the sacks' name plates
  function repaint() {
    if (typeof tileStamps !== "undefined") tileStamps.clear();
    if (typeof paintTiles === "function") paintTiles(true);
  }

  // ---- the swap
  document.addEventListener("world:will", e => { e.detail.wait(load(e.detail.to)); });
  document.addEventListener("world:cover", e => {
    const w = e.detail.to;
    counter(w);
    if (staged && w !== "base" && !e.detail.instant) return;   // (the board changes in front of the player: turn())
    staged = false;
    frame(w); setCells(w);
  });
  document.addEventListener("world:did", e => {
    const w = e.detail.to;
    staged = false;
    if (shown !== w && !turning) frame(w);
    if (cells !== w && !turning) setCells(w);
    drop(w);
  });
  WIDE.addEventListener("change", () => {   // the window turned: the other frame of the same world
    const w = window.World ? World.now : "base";
    load("base").then(() => { if (cells === "base") repaint(); });
    if (w !== "base") load(w).then(() => { if (World.now === w) { frame(w); cells = ""; setCells(w); } drop(w); });
  });

  // everything a bonus will ask for, fetched into the browser's cache once the game is up (never decoded here)
  let fetched = false;
  function fetchAll() {
    if (fetched) return; fetched = true;
    const k = side(), u = [];
    for (const w of ["snowed", "naughty", "stash", "nog"]) for (const f of ["frame_" + k + ".json", "frame_" + k + ".webp", "tiles_" + k + ".webp", "tag.webp", "fs_a.webp", "fs_b.webp", "frame_" + k + "_off.webp"].concat(PHONE ? [] : ["frame_" + k + "_lit.webp"]))
      if (!(w === "naughty" && /_off/.test(f)) && !(w === "nog" && /fs_/.test(f))) u.push(dir(w) + f);
    if (!PHONE) for (const w of ["naughty", "stash"]) u.push(dir(w) + "frame_" + k + "_mbx.webp", dir(w) + "frame_" + k + "_mby.webp");
    if (!PHONE) u.push(dir("base") + "frame_" + k + "_mby.webp");
    if (window.WorldTrans) u.push(...WorldTrans.all());
    u.reduce((p, x) => p.then(() => fetch(x, { priority: "low" }).then(r => r.blob()).catch(() => {})), Promise.resolve());
  }

  window.WorldLook = {
    fetchAll,
    get shown() { return shown; }, get cells() { return cells; },
    get staged() { return staged; }, set staged(v) { staged = !!v; },
    load, have, frame, setCells, stamp, place, opening, aspect,
    set turning(v) { turning = v; }, get turning() { return turning; },
    stats: () => ({ shown, cells, staged, held: [...packs.keys()] }),   // QA
  };
  const first = () => { const b = $("board"); if (b && !b.dataset.cells) { b.dataset.cells = "base"; plates("base"); } };
  first();
  load("base").then(() => { first(); repaint(); });
})();
