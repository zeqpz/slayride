// warm.js - nothing is drawn, decoded or fetched for the first time in the middle of a round.
//
// The first time Chrome paints in a way it has not painted before (a new blend, a gradient in a new colour space, a blur of a new
// width), it stops every picture on the screen until the graphics card's program for it is built: 50-900 ms each on a small
// laptop, on a player's first visit. So each way the game paints is painted once, early, in slices small enough not to show, at
// an opacity nobody can see - and what a round will show is made ready from its book before the round starts.
//
//   Warm.swatches       Promise: every kind of paint the page's styles use has been painted (starts by itself once the
//                       ident's letters lie still, between the graphics set-ups, one slice at a time)
//   Warm.round(evs, x)  Promise: what these events (and a total of x bets) will show is in, decoded and rehearsed. Whoever
//                       knows a round early calls it early: a replay's card, a round the wallet still holds open, the spin itself
//   Warm.screen(name)   Promise: a full screen's pictures decoded, and held until Warm.let(name): "snowed" | "naughty" |
//                       "stash" (the bonus's title screen) and "win" (the win screens). A phone lets go of them after use
//   Warm.rest()         Promise: what only some rounds show (THE STASH's splashes, a held column's light), in a quiet moment
//   Warm.ice(i)         the win figure stands in iceberg i now: the next one is decoded, a phone lets go of the last
// How to find what is missing: tools/slayride/qa/trace_perf.py OUT SCENE after=8921 --shaders.
(function () {
  "use strict";
  const MOB = !!window.MOBILE, RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const upTo = (p, ms) => Promise.race([p, wait(ms)]);
  // two frames on (a hidden page draws none)
  const drawn = () => Promise.race([new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), wait(400)]);

  // ---- 1  SWATCHES: one small box for each kind of paint. IMG is a corner of a picture that is in anyway.
  const IMG = "assets/num/x.webp", im = css => `<img src="${IMG}" alt="" style="${css}">`, box = css => `<i style="${css}"></i>`, up = "will-change:transform;";
  const mix = (c, p) => `color-mix(in srgb, ${c} ${p}%, transparent)`;
  const SWATCHES = [                                                       // (a list: boxes; a string: the page's own markup; a function: a canvas)
    // gradients: as they are, mixed in sRGB, in round corners, under a clip
    [box(`border-radius:50%;background:radial-gradient(closest-side, ${mix("#7CFF5B", 70)} 0, ${mix("#7CFF5B", 45)} 45%, transparent 72%)`), box(`background:linear-gradient(180deg, ${mix("#FFB547", 30)}, #0a0710 80%)`), `<b style="overflow:hidden;border-radius:14px">${box(`border-radius:9px;background:linear-gradient(180deg, ${mix("#FFB547", 30)}, #0a0710 80%)`)}</b>`],
    [box("background:radial-gradient(circle, #fff, rgba(0,0,0,0) 70%)"), box("border-radius:50%;background:radial-gradient(circle, #fff, rgba(0,0,0,0) 70%)"), box("border-radius:50%;background:radial-gradient(circle, #fff, #eee 10%, #ccc 20%, #aaa 40%, #888 60%, rgba(0,0,0,0) 70%)"), box("background:conic-gradient(#fff, rgba(0,0,0,0), #fff)"), box("border-radius:50%;background:conic-gradient(#fff, rgba(0,0,0,0), #fff)")],
    [box("border-radius:12px;background:linear-gradient(#fff, #888)"), box("border-radius:12px;background:linear-gradient(#fff, #ccc 10%, #aaa 20%, #999 40%, #888 60%, #777)"), `<b style="overflow:hidden;border-radius:14px">${box("border-radius:9px;background:linear-gradient(#fff, #888)")}${im("border-radius:9px")}</b>`, `<b style="overflow:hidden;border-radius:14px;${up}">${im(up)}${im(up + "rotate:3deg")}</b>`],
    // soft shadows, each width of blur the page asks for
    [`<u style="text-shadow:0 0 2px #000,0 3px 0 #000">8</u>`, ...[4, 6, 8].map(v => `<u style="text-shadow:0 0 ${v}px #000">8</u>`), `<u style="text-shadow:0 0 10px #000">8</u>`, `<u style="text-shadow:0 0 14px #000">8</u>`, `<u style="text-shadow:0 0 24px #000">8</u>`],
    [im("filter:drop-shadow(0 0 2px #000)"), im("filter:drop-shadow(0 0 5px #000) drop-shadow(0 0 14px #fa3)"), im("filter:drop-shadow(0 8px 18px #000)"), im("filter:drop-shadow(0 3px 0 #000)")],
    [box("border-radius:12px;box-shadow:0 0 14px #fa3, inset 0 0 0 2px #fa3"), box("box-shadow:inset 0 0 30px 12px #fa3"), box("border-radius:12px;box-shadow:inset 0 0 12px #fa3"), `<b style="overflow:hidden;border-radius:14px">${box("border-radius:9px;box-shadow:0 0 10px #fa3")}</b>`],
    // colour filters: painted, and on a layer of its own (level, turned, half through)
    [im("filter:hue-rotate(-14deg) saturate(1.25) brightness(1.12)"), im("filter:brightness(1.6)"), im("filter:brightness(.5) saturate(.7)"), im("filter:grayscale(.9) brightness(.45)")],
    ["", "rotate:3deg;", "opacity:.5;", "rotate:3deg;opacity:.5;"].map(c => im(up + c + "filter:brightness(1.6)")),
    ["", "rotate:3deg;"].map(c => im(up + c + "filter:hue-rotate(-14deg) saturate(1.25) brightness(1.12)")),
    ["rotate:3deg;", "rotate:3deg;opacity:.5;"].map(c => im(up + c + "filter:grayscale(.9) brightness(.45)")).concat(box(up + "rotate:3deg;background:#fa3"), `<b style="${up}rotate:3deg;overflow:hidden;border-radius:14px">${im(up)}${im(up + "opacity:.5")}</b>`),
    // ... and on several layers taken together
    ["", "rotate:3deg;"].map(c => `<b style="${up}${c}opacity:.5;filter:brightness(1.6)">${im(up)}${im(up + "left:20px")}</b>`),
    [`<b style="${up}overflow:hidden;border-radius:14px"><s style="${up}opacity:.5">${im(up)}${im(up + "left:20px")}</s></b>`, `<b style="${up}opacity:.5">${im(up)}${im(up + "left:20px")}</b>`],
    // layers: turned, half through, screened, masked
    [im(up + "rotate:3deg"), im(up + "rotate:3deg;opacity:.5"), im(up + "opacity:.5"), im(up + "mix-blend-mode:screen"), im(up + "rotate:3deg;mix-blend-mode:screen"), box(`background:#fa3;-webkit-mask:url(${IMG}) center / contain no-repeat;mask:url(${IMG}) center / contain no-repeat`)],
  ];
  // (blur of a picture, by width: only what still blurs live - a bonus's lettering as it slams in)
  if (!MOB) for (const r of [[.35, .8, 1.3], [2, 3.5, 5], [7]]) SWATCHES.push(r.map(v => im(`${up}filter:blur(${v}px) brightness(${1 + v / 5})`)));

  // drawings with outlines (the bar's icons), and what the effects' canvases are made of: fills, round strokes, clips, soft light, stamps
  const stops = n => Array.from({ length: n }, (_, i) => `<stop offset="${i / (n - 1)}" stop-color="hsl(${i * 40} 80% 60%)"/>`).join("");
  SWATCHES.push([`<b style="border-radius:0"><svg viewBox="0 0 64 64" width="64" height="64"><defs><linearGradient id="warmA">${stops(2)}</linearGradient><linearGradient id="warmB">${stops(7)}</linearGradient><clipPath id="warmC"><rect width="60" height="60" rx="9"/></clipPath></defs>` +
    `<path d="M4 8C30 0 60 30 40 56L20 40Z" fill="#fa3" stroke="#000" stroke-width="3" stroke-linejoin="round"/><path d="M8 8C30 0 50 30 30 50Z" fill="url(#warmA)" stroke="url(#warmA)" stroke-width="3"/><path d="M20 20L60 24L36 60Z" fill="url(#warmB)"/><path d="M9 50C20 20 40 60 60 9" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/>` +
    `<g clip-path="url(#warmC)"><text x="8" y="40" font-size="22" fill="#fff">8</text><path d="M4 44L60 50L30 62Z" fill="#fff" fill-opacity=".5"/></g></svg></b>`]);
  const canvas = px => () => {
    const c = document.createElement("canvas"); c.width = c.height = px; const g = c.getContext("2d"), pic = document.createElement("canvas"); pic.width = pic.height = 16; pic.getContext("2d").fillRect(2, 2, 12, 12);
    g.lineJoin = g.lineCap = "round"; g.fillStyle = "#fa3"; g.strokeStyle = "#111"; g.lineWidth = 4;
    const p = new Path2D("M4 8C30 0 60 30 40 56L20 40Z"), r = new Path2D(); r.roundRect(6, 6, 50, 40, 10);
    g.fill(p); g.stroke(p); g.fill(p, "evenodd"); g.fill(r); g.stroke(r); g.beginPath(); g.arc(32, 32, 14, 0, 7); g.fill(); g.stroke(); g.fillRect(3, 3, 9, 9);
    g.save(); g.clip(p); g.fillRect(0, 0, 60, 60); g.drawImage(pic, 9, 9, 40, 40); g.restore(); g.save(); g.clip(r); g.rotate(.2); g.fillRect(0, 0, 60, 60); g.restore();
    for (const mode of ["source-over", "lighter"]) for (const a of [1, .5]) { g.save(); g.globalCompositeOperation = mode; g.globalAlpha = a; g.drawImage(pic, 4, 4, 20, 20); g.rotate(.3); g.drawImage(pic, 24, 4, 20, 20); g.restore(); }
    for (const q of [g.createRadialGradient(32, 32, 2, 32, 32, 30), g.createRadialGradient(30, 28, 4, 34, 36, 28), g.createLinearGradient(0, 0, 0, 60)]) { [0, .25, .5, .75, 1].forEach(o => q.addColorStop(o, `rgba(255,180,60,${1 - o})`)); g.fillStyle = q; g.fillRect(0, 0, 60, 60); g.beginPath(); g.arc(32, 32, 20, 0, 7); g.fill(); }
    g.clearRect(8, 8, 12, 12); g.setLineDash([6, 4]); g.stroke(r); return c;
  };
  SWATCHES.push(canvas(64), canvas(320));                                 // (small ones and big ones are drawn in different ways)
  // ... and the page's own looks that are more than one kind at once: a cell's glow and badge, a win's figure
  const cell = "position:absolute;left:60px;top:60px;width:150px;height:134px;";
  const LOOKS = [
    `<div class="multlayer">${["gmult", "gmult bare", "gmult arrive", "gmult max"].map((c, i) => `<div class="${c}" style="${cell}--heat:${i % 2 ? "#FFB547" : "#7CFF5B"}"></div>`).join("")}</div>`,
    `<div class="badgelayer">${["badge", "badge bump", "badge max bump", "badge val bump", "badge val coll bump"].map(c => `<div class="${c}" style="${cell}--heat:#FFB547"><span>x8</span></div>`).join("")}</div>`,
  ];

  let host = null;
  function sheet() {
    if (host && host.isConnected) return host;
    host = document.createElement("div"); host.className = "warmsheet"; host.setAttribute("aria-hidden", "true");
    // (over everything: what an opaque card covers is never drawn, so it would warm nothing)
    host.style.cssText = "position:fixed;left:50%;top:50%;width:360px;height:300px;margin:-150px 0 0 -180px;z-index:2147483000;pointer-events:none;overflow:hidden;contain:strict";
    host.innerHTML = "<style>.warmsheet p,.warmsheet div.real{position:absolute;inset:0;margin:0;opacity:.004}.warmsheet p i,.warmsheet p img,.warmsheet p b,.warmsheet p s,.warmsheet p u{position:absolute;display:block;width:64px;height:64px;object-fit:contain;text-decoration:none;font:700 40px/64px Fredoka,sans-serif;color:#fff}.warmsheet p b>*{left:-8px;top:-8px}</style>";
    document.body.append(host); return host;
  }
  async function paint(list) {
    if (typeof list === "function") { const c = list(); c.style.cssText = "position:absolute;left:0;top:0;opacity:.004"; sheet().append(c); await drawn(); return; }
    if (typeof list === "string") { const d = document.createElement("div"); d.className = "real"; d.innerHTML = list; sheet().append(d); await drawn(); return; }
    const p = document.createElement("p"), at = i => `left:${8 + i % 5 * 70}px;top:${8 + (i / 5 | 0) * 70}px`;
    p.innerHTML = list.join(""); [...p.children].forEach((e, i) => { e.style.cssText += ";" + at(i); });
    sheet().append(p); await drawn();
  }
  // a slice at a time, between the graphics set-ups (each a short stop nobody sees), more to a slice where they cost nothing (the
  // browser keeps the programs of an earlier visit); once a round is waiting, all that is left at once: what one frame needs is
  // built side by side
  let swatches = null, rush = /[?&]replay=true\b/.test(location.search);   // (a replay: nothing moves before its card is up)
  function startSwatches() {
    if (swatches) return swatches;
    const G = window.Load ? fn => Load.gpu(fn, true) : fn => fn(), all = SWATCHES.concat(LOOKS); let i = 0, n = 2;
    const some = async () => { const t = performance.now(), my = all.slice(i, i += n); await Promise.all(my.map(paint)); n = performance.now() - t < 40 ? Math.min(8, n * 2) : 2; };
    const go = () => { if (i >= all.length) return null; if (rush) { n = 99; return some(); } return G(some).then(go); };
    return swatches = Promise.resolve().then(go).catch(() => {}).then(drawn).then(() => { const h = host; host = null; setTimeout(() => h && h.remove(), 400); });   // (taken away only once the last have really been on the glass)
  }

  // ---- 2  SCREENS: their pictures, decoded before they can open
  const held = new Map();
  const glyphs = words => [...new Set(words.map(w => (typeof T === "function" ? T(w) : w).toUpperCase()).join("").replace(/[^A-Z]/g, ""))].map(c => `assets/glacier/${c}.webp`);
  const digits = s => [...s].map(c => `assets/num/${c === "." ? "dot" : c === "," ? "comma" : c === "$" ? "dollar" : c}.webp`);
  const KIND = { snowed: "premium", naughty: "midnight", stash: "fillup" };
  const list = name => {
    if (name === "win") return ["big_win", "mega_win", "xtreme_win", "total_win"].map(n => `assets/${n}.webp`).concat(["burst_wide", "burst_tall"].map(n => `assets/win/${n}.webp`), digits("0123456789.,$x"));
    const K = typeof BONUS_KINDS !== "undefined" && BONUS_KINDS[KIND[name]]; if (!K) return [];
    return [K.logo, `assets/list/paper_${innerWidth < innerHeight * .9 ? "square" : "wide"}.webp`, "assets/win/berg_1.webp"].concat(glyphs(["You won", K.noSpins ? "3 spins to fill the stash" : "Free spins"]), K.noSpins ? [] : digits("0123456789"));
  };
  // The icebergs a figure grows through (index.html numPlate, ICE): how far it will get is known from the win it counts to. The
  // desktop has all of them decoded before the count; a phone has them fetched, and decoded one ahead of the one it stands in.
  const bergs = new Map(); let iceTo = 2;
  const berg = i => { let b = bergs.get(i); if (!b) { b = new Image(); b.src = `assets/win/berg_${i + 1}.webp`; bergs.set(i, b); } return b; };
  const inIce = i => { const b = berg(i); return b.decode ? b.decode().catch(() => {}) : Promise.resolve(); };
  function iceFor(x) {                                                    // (a numeral is at most .84 of the face's height wide)
    let n = 2; try { n = ICE.findIndex(b => b.shape >= .84 * fmt(x * bet()).length); if (n < 0) n = ICE.length - 1; } catch (e) { /* three will do */ }
    iceTo = Math.max(1, n); const all = [...Array(iceTo + 1).keys()];
    if (!MOB) return Promise.all(all.map(inIce));
    all.forEach(berg); return Promise.all([inIce(0), inIce(1)]);
  }
  function ice(i) {                                                       // the figure stands in this one now
    if (i < iceTo) inIce(i + 1); else iceTo = i;
    if (MOB) for (const k of [...bergs.keys()]) if (k < i) bergs.delete(k);
  }
  function screen(name) {
    let h = held.get(name);
    if (!h) {
      const pics = list(name).map(u => { const i = new Image(); i.src = u; return i; });
      held.set(name, h = { pics, p: Promise.all(pics.map(i => i.decode ? i.decode().catch(() => {}) : new Promise(r => { i.onload = i.onerror = r; }))) });
    }
    return h.p;
  }
  // THE STASH's own (an ornament's splash, the baubles that count its spins): in a quiet moment, or before a round that goes there
  const STASH = [
    `<div class="fsplash" style="${cell}--dc:#7CFF5B">${"<i></i>".repeat(6)}</div>`,
    `<div class="fspins" style="position:absolute;left:20px;top:20px">${["on fill", "on", "drain", ""].map(c => `<i class="bb ${c}"><img src="${IMG}" alt=""></i>`).join("")}</div>`,
    `<div class="winpop" style="left:170px;top:120px"><span class="wpn land">12.40</span><span class="wpx">x5</span></div>`,
  ];
  let stashed = null;
  const stash = () => stashed || (stashed = RM ? Promise.resolve() : (window.Load ? Load.gpu(() => looks(STASH), true) : looks(STASH)).catch(() => {}));
  async function looks(list) { const p = host; await Promise.all(list.map(paint)); await wait(260); if (!p) { const h = host; host = null; if (h) h.remove(); } }

  // A held column's light (a near miss) is warmed on the board itself: its place, its scale and its clip decide which programs it
  // takes, and none of a dozen stand-ins elsewhere took the same (its rising band alone was a stop of a quarter of a second)
  let col = null;
  function column() {
    if (col) return col;
    const B = document.getElementById("board"), r = typeof reelEls !== "undefined" && reelEls[3];
    if (RM || !r || !B.offsetWidth) return Promise.resolve();
    const show = async () => {
      const a = B.getBoundingClientRect(), q = r.getBoundingClientRect(), k = a.width / B.offsetWidth, d = document.createElement("div");
      d.className = "reel antic"; d.setAttribute("aria-hidden", "true");
      d.style.cssText = `position:absolute;box-sizing:border-box;left:${(q.left - a.left) / k - B.clientLeft}px;top:${(q.top - a.top) / k - B.clientTop}px;width:${q.width / k}px;height:${q.height / k}px;opacity:.004;pointer-events:none;z-index:60`;
      B.append(d); await drawn(); await wait(260); d.classList.add("tumbling"); await drawn(); await wait(260); d.remove();
    };
    // (under the ident or the features screen nothing of the board is drawn: a round the wallet still holds open waits for them to go)
    const bare = async () => { while (document.querySelector(".intro, .features") || document.body.classList.contains("features-up")) await wait(60); };
    return col = bare().then(() => window.Load ? Load.gpu(show, true) : show()).catch(() => {});
  }
  const letGo = name => { held.delete(name); if (name === "win") bergs.clear(); };
  document.addEventListener("world:will", e => { const w = e.detail.to; if (KIND[w]) e.detail.wait(screen(w)); });
  document.addEventListener("world:did", e => { for (const w in KIND) if (w !== e.detail.to || MOB) letGo(w); });

  // ---- 3  A ROUND: what its events will show
  const BIG = 10;                                                         // (past this a win gets a screen of its own: OVER_BOARD_AT)
  const FIRES = { pump: "bong", zippo: "fire", scratch: "cracker", gold: "cracker" };
  function parts(evs, x) {
    const s = new Set();
    for (const e of evs || []) {
      if (e.type === "winInfo") s.add("act");
      else if (e.type === "featureFire" && FIRES[e.kind]) s.add(FIRES[e.kind]);
      else if (e.type === "enterBonus" || e.type === "setTotalWin" && x >= BIG) s.add("big");
      if (/^fillUp|^gauge/.test(e.type)) { s.add("bong"); s.add("cracker"); }
    }
    return [...s];
  }
  function round(evs, x = 0) {
    const names = parts(evs, x), bonus = (evs || []).find(e => e.type === "enterBonus");
    rush = true;
    const all = [startSwatches()].concat(names.map(n => FX.part(n, true)));
    if (names.includes("big")) all.push(screen("win"), iceFor(x));
    if ((evs || []).some(e => /^fillUp/.test(e.type))) all.push(stash());
    if ((evs || []).some(e => e.anticipation && e.anticipation.some(a => a > 0))) all.push(column());
    if (bonus && window.WorldTrans) WorldTrans.early(World.of(bonus.reason || "premium"));   // (its title screen too: early() asks for it)
    return Promise.all(all).catch(() => {});
  }

  window.Warm = { get swatches() { return startSwatches(); }, round, screen, ice, rest: () => stash().then(column), let: letGo, upTo };
  if (window.Ident) Ident.still.then(() => wait(0)).then(startSwatches).then(() => FX.part("act"));   // (and a paid cluster's show, which needs no picture)
})();
