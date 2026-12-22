// The bottom bar's drawing and motion (rework, 2026-12-22; owner: "Keep the same simple hud we had before just polish the
// hud up way more and give it some simple shading and more smoothness"). Same silhouette, places, sizes and type as the
// bar before it; this draws it with one light from the upper left, and moves it.
//
// The shape: the bar with its pointed left end and the spin hexagon over its right end, one vector silhouette, and four
// tabs hugging it - their inner edges run parallel to the faces they sit against, G units clear, each pair a chevron
// pointing outward. Design units (the hexagon is 128 high); the frame takes its size from them (--hud-fw / --hud-fh, x
// --hs in hud.css) and every piece is placed in % of the frame. Rebuilt when a phone turns, since the bar runs shorter
// upright. Every piece is a stack of the same few paths, bottom to top: .hb-shade (its shadow on the snow), .hb-side (the
// slab's lower edge), .hb-face, .hb-lit (the keyline, bright where the light falls), .hb-ink (the outline). Nothing in it is
// repainted at rest; what moves is transform and opacity.
"use strict";
const HudBar = (() => {
  const NS = "http://www.w3.org/2000/svg", byId = id => document.getElementById(id);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const n2 = v => +v.toFixed(2);

  /* ---------- the shape ---------- */
  // a polygon with its corners rounded (radius per corner, or one for all)
  const round = (pts, rad) => {
    let d = "";
    pts.forEach(([vx, vy], i) => {
      const [px, py] = pts[(i + pts.length - 1) % pts.length], [nx, ny] = pts[(i + 1) % pts.length];
      const ax = px - vx, ay = py - vy, bx = nx - vx, by = ny - vy;
      const la = Math.hypot(ax, ay), lb = Math.hypot(bx, by);
      const ang = Math.acos(Math.max(-1, Math.min(1, (ax * bx + ay * by) / (la * lb))));
      const r = Array.isArray(rad) ? rad[i] : rad;
      const t = Math.min(r / Math.tan(ang / 2), la / 2, lb / 2), rr = t * Math.tan(ang / 2);
      const sweep = ax * by - ay * bx < 0 ? 1 : 0;
      d += `${i ? "L" : "M"}${n2(vx + ax / la * t)} ${n2(vy + ay / la * t)}A${n2(rr)} ${n2(rr)} 0 0 ${sweep} ${n2(vx + bx / lb * t)} ${n2(vy + by / lb * t)}`;
    });
    return d + "Z";
  };
  // the polygon (clockwise) with each edge moved in by by(nx, ny), given the edge's outward normal
  const inset = (pts, by) => {
    const E = pts.map((p, i) => {
      const q = pts[(i + 1) % pts.length], dx = q[0] - p[0], dy = q[1] - p[1], l = Math.hypot(dx, dy), nx = dy / l, ny = -dx / l, k = by(nx, ny);
      return [p[0] - nx * k, p[1] - ny * k, dx, dy];
    });
    return pts.map((_, i) => {
      const [ax, ay, adx, ady] = E[(i + pts.length - 1) % pts.length], [bx, by2, bdx, bdy] = E[i], c = adx * bdy - ady * bdx;
      if (Math.abs(c) < 1e-6) return [bx, by2];
      const t = ((bx - ax) * bdy - (by2 - ay) * bdx) / c;
      return [ax + adx * t, ay + ady * t];
    });
  };
  const SIDE = 4, INK = 6.4;   // how much of the slab's lower edge shows; the outline's width (.hb-ink in hud.css)
  const topOf = (pts, side = SIDE) => inset(pts, (nx, ny) => side * Math.max(0, ny));   // the face: the shape less its lower edge
  const slab = (pts, rad, g = "", side = SIDE) => {
    const d = round(pts, rad), top = topOf(pts, side), f = round(top, rad), l = round(inset(top, () => INK / 2 + 1.1), Array.isArray(rad) ? rad.map(r => r - 2) : rad - 2);
    return `<path class="hb-side" d="${d}"/><path class="hb-face${g}" d="${f}"/><path class="hb-lit${g}" d="${l}"/><path class="hb-hi" d="${f}"/>`;
  };
  const inked = (pts, rad) => `<path class="hb-ink" d="${round(pts, rad)}"/>`;

  // the glyphs, on one 24-unit box, one weight
  const GLYPH = {
    menuBtn: `<g class="hb-gl a"><path d="M4.5 6.6h15M4.5 12h15M4.5 17.4h15"/></g>`,
    audioBtn: `<path class="hb-solid" d="M3.2 9.2h3.4L11.4 5v14l-4.8-4.2H3.2z"/><g class="hb-gl a"><path d="M15.2 8.8a4.6 4.6 0 0 1 0 6.4M18.4 5.6a9 9 0 0 1 0 12.8"/></g><g class="hb-gl b"><path d="M15.6 9.4l5.2 5.2M20.8 9.4l-5.2 5.2"/></g>`,
    rapidBtn: `<path class="hb-solid" d="M13.4 3.4 5.8 13.4h5.4L10 20.6l8.2-10.4h-5.6z"/>`,
    betUp: `<path d="M12 5.6v12.8M5.6 12h12.8"/>`,
    betDown: `<path d="M5.6 12h12.8"/>`,
    autoBtn: `<g class="hb-gl a"><path class="hb-solid" d="M7.6 4.6v14.8L20 12z"/></g><g class="hb-gl b"><path class="hb-solid" d="M7.4 7.4h9.2v9.2H7.4z"/></g>`,
  };
  // a small key drawn into its button: the outline and its dark bed stay put, the key goes down between them
  const key = (btn, pts, rad, k) => {
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]), x = Math.min(...xs), y = Math.min(...ys), w = Math.max(...xs) - x, h = Math.max(...ys) - y;
    let svg = btn.querySelector(":scope > svg");
    if (!svg) {
      svg = document.createElementNS(NS, "svg");
      svg.setAttribute("aria-hidden", "true"); svg.setAttribute("focusable", "false");
      btn.prepend(svg); btn.classList.add("hkey");
    }
    svg.setAttribute("viewBox", `${n2(x)} ${n2(y)} ${n2(w)} ${n2(h)}`);
    const d = round(pts, rad);
    svg.innerHTML = `<path class="hb-shade" d="${d}"/><path class="hb-bed" d="${d}"/><g class="hb-key">${slab(pts, rad, " k")}<path class="hb-onface" d="${round(topOf(pts), rad)}"/>` +
      `<g class="hb-glyph" transform="translate(${n2(x + w / 2 - 12 * k)} ${n2(y + (h - SIDE) / 2 - 12 * k)}) scale(${k})">${GLYPH[btn.id]}</g></g><path class="hb-ink" d="${d}"/>`;
  };
  const ARROW = `<path d="M19.3 12.7A7.4 7.4 0 1 1 17.1 6.7"/><path d="M17.9 2.9v4.5h-4.5"/>`;
  const DEFS = (y0, y1) => {
    const lg = (id, at, stops) => `<linearGradient id="${id}" ${at}>${stops.map(([o, c, a]) => `<stop offset="${o}" style="stop-color:var(${c})${a == null ? "" : `;stop-opacity:${a}`}"/>`).join("")}</linearGradient>`;
    const v = `gradientUnits="userSpaceOnUse" x1="0" y1="${y0}" x2="0" y2="${y1}"`, box = `x1=".22" y1="0" x2=".78" y2="1"`;
    return `<defs>${lg("hbFace", v, [[0, "--h-hi"], [.5, "--h-mid"], [1, "--h-lo"]])}${lg("hbLit", v, [[0, "--h-lit", .95], [.3, "--h-lit", .5], [1, "--h-lit", .16]])}` +
      `${lg("hbHero", box, [[0, "--h-sphi"], [.5, "--h-spmid"], [1, "--h-splo"]])}${lg("hbKey", box, [[0, "--h-khi"], [.55, "--h-kmid"], [1, "--h-klo"]])}${lg("hbKeyLit", box, [[0, "--h-lit", 1], [.42, "--h-lit", .55], [1, "--h-lit", .12]])}` +
      `${lg("hbOn", box, [[0, "--h-on"], [1, "--h-onlo"]])}${lg("hbWell", v, [[.08, "--h-well", .62], [.5, "--h-well", .4], [.95, "--h-well", .3]])}</defs>`;
  };

  function build() {
    const frame = document.querySelector(".hudframe");
    if (!frame) return;
    const upright = matchMedia("(max-width: 1100px) and (orientation: portrait)").matches;
    const T60 = Math.sqrt(3), S60 = Math.sqrt(3) / 2;
    const M = 4, H = 128, TOP = M, BOT = M + H, CY = M + H / 2;   // M: room for the outline
    const S = 74;                                    // the hexagon's half-width
    const BH = 100, BT = CY - BH / 2, BB = CY + BH / 2;   // the bar, its top and bottom
    const LEN = upright ? 520 : 720;                 // the bar's straight run
    const G = 6, GX = G / S60, TW = 72, TG = 6;      // tab gap (square to the face), its run across, tab width, gap within a pair
    const run = (BH / 2) / T60;                      // the pointed end's reach
    const Y1 = CY - TG / 2, Y2 = CY + TG / 2;
    const X0 = M + TW + GX - (CY - Y1) / T60;        // the bar's point: the left tabs' outer corner lands on M
    const XI = X0 + run + LEN;                       // where the bar's edges meet the hexagon's faces
    const HX = XI - run + S;                         // the hexagon's centre
    const li = y => X0 + Math.abs(CY - y) / T60 - GX;      // the left tabs' inner edge
    const ri = y => HX + S - Math.abs(y - CY) / T60 + GX;  // the right tabs' inner edge
    const FW = ri(Y1) + TW + M, FH = BOT + M;
    const tabs = {
      menuBtn:  [[li(TOP) - TW, TOP], [li(TOP), TOP], [li(Y1), Y1], [li(Y1) - TW, Y1]],
      audioBtn: [[li(Y2) - TW, Y2], [li(Y2), Y2], [li(BOT), BOT], [li(BOT) - TW, BOT]],
      rapidBtn: [[ri(TOP), TOP], [ri(TOP) + TW, TOP], [ri(Y1) + TW, Y1], [ri(Y1), Y1]],
      autoBtn:  [[ri(Y2), Y2], [ri(Y2) + TW, Y2], [ri(BOT) + TW, BOT], [ri(BOT), BOT]],
    };
    const body = [[X0, CY], [X0 + run, BT], [XI, BT], [HX - S / 2, TOP], [HX + S / 2, TOP], [HX + S, CY],
                  [HX + S / 2, BOT], [HX - S / 2, BOT], [XI, BB], [X0 + run, BB]];
    const RAD = [16, 10, 10, 12, 12, 14, 12, 12, 10, 10];
    const pct = (v, of) => (v / of * 100).toFixed(4) + "%";
    const put = (el, x, y, w, h) => {
      if (!el) return;
      el.style.left = pct(x, FW); el.style.top = pct(y, FH); el.style.width = pct(w, FW); el.style.height = pct(h, FH);
    };
    frame.style.setProperty("--hud-fw", n2(FW));
    frame.style.setProperty("--hud-fh", n2(FH));
    // the bar: its slab and the shallow well the readouts and the stepper sit in, its right end following the spin
    // hexagon's faces, with the two dividers, each a dark cut with a lit edge
    const shape = frame.querySelector(".hudshape");
    shape.setAttribute("viewBox", `0 0 ${n2(FW)} ${n2(FH)}`);
    const barX = X0 + run + 2, barW = LEN - run - 16, IN = 11;
    const wt = BT + IN, wb = BB - IN - SIDE + 1, wl = y => X0 + IN * 1.15 + Math.abs(CY - y) / T60, wr = y => X0 + LEN - 8 + Math.abs(CY - y) / T60;
    const wellD = round([[wl(CY), CY], [wl(wt), wt], [wr(wt), wt], [wr(CY), CY], [wr(wb), wb], [wl(wb), wb]], [10, 8, 8, 12, 8, 8]);
    shape.innerHTML = DEFS(BT, BB) + `<path class="hb-shade" d="${round(body, RAD)}"/>` + slab(body, RAD) +
      `<path class="hb-well" d="${wellD}"/><path class="hb-wellrim" d="${wellD}"/><path class="hb-cut"/><path class="hb-cutlit"/>` + inked(body, RAD);
    for (const [id, pts] of Object.entries(tabs)) {
      const btn = byId(id);
      if (!btn) continue;
      const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
      const x = Math.min(...xs), y = Math.min(...ys), w = Math.max(...xs) - x, h = Math.max(...ys) - y;
      put(btn, x, y, w, h);
      key(btn, pts, 10, 1.22);
    }
    for (const id of ["betUp", "betDown"]) if (byId(id)) key(byId(id), [[0, 0], [40, 0], [40, 40], [0, 40]], 11, 1);   // the stepper's two, placed by hud.css
    // the readouts between the point and the hexagon (whose left corner reaches `run` into the bar)
    put(frame.querySelector(".hudbar"), barX, BT, barW, BH);
    // the spin key: a hexagon of its own in a socket of the bar's, pressed into it
    const wrap = frame.querySelector(".spinwrap");
    put(wrap, HX - S, TOP, 2 * S, H);
    if (wrap) {
      const hex = [[HX - S / 2, TOP], [HX + S / 2, TOP], [HX + S, CY], [HX + S / 2, BOT], [HX - S / 2, BOT], [HX - S, CY]];
      const sock = inset(hex, () => 1), key = inset(hex, () => 7);
      let face = wrap.querySelector(".spinkey");
      if (!face) {
        face = document.createElement("i"); face.className = "spinkey"; face.setAttribute("aria-hidden", "true");
        // the arrow twice: sharp, and smeared back along its turn (a 180-degree shutter at its fastest), cross-faded by
        // its speed - a picture of the blur, never a live filter
        const smear = [2, 5, 8, 11, 14].map((g, i) => `<g transform="rotate(${-g} 12 12)" opacity="${[.5, .4, .3, .2, .1][i]}">${ARROW}</g>`).join("");
        face.innerHTML = `<svg class="hb-sock"></svg><i class="hb-cap"><svg class="hb-capsvg"></svg><i class="hb-arrow"><svg class="hb-smear" viewBox="0 0 24 24">${smear}</svg><svg class="hb-sharp" viewBox="0 0 24 24">${ARROW}</svg></i><i class="hb-stopsq"></i></i>`;
        wrap.append(face);
      }
      const vb = `${n2(HX - S)} ${TOP} ${2 * S} ${H}`, sv = face.querySelector(".hb-sock"), cv = face.querySelector(".hb-capsvg");
      sv.setAttribute("viewBox", vb); cv.setAttribute("viewBox", vb);
      sv.innerHTML = `<path class="hb-socket" d="${round(sock, 11)}"/>`;
      cv.innerHTML = slab(key, 10, " k", 7) + inked(key, 10);
    }
    rule();
  }
  // the dividers stand on the columns' edges, wherever the stylesheet puts them
  function rule() {
    const bar = document.querySelector(".hudbar"), win = byId("winStat"), shape = document.querySelector(".hudshape");
    if (!bar || !win || !shape) return;
    const f = document.querySelector(".hudframe").getBoundingClientRect(), r = win.getBoundingClientRect(), k = f.width / shape.viewBox.baseVal.width;
    if (!(k > 0) || !r.width) return;
    const a = (r.left - f.left) / k, b = (r.right - f.left) / k, d = x => `M${n2(x)} 44V88`;
    shape.querySelector(".hb-cut").setAttribute("d", d(a) + d(b));
    shape.querySelector(".hb-cutlit").setAttribute("d", d(a + 1.6) + d(b + 1.6));
  }

  /* ---------- the arrow ---------- */
  // One compositor animation carries the whole turn - its start, its steady run and, from stop(), its coming to rest -
  // so a busy page never holds it up. It is built of cubic segments joined at equal speed, so nothing in it snaps:
  // [ms, degrees, speed in, speed out], speeds in degrees per ms.
  const CRUISE = 360 / 1500;
  let anim = null, segs = [], base = 0, blurs = [];
  const arrow = () => document.querySelector(".spinkey .hb-arrow");
  const where = () => {   // the angle and the speed now, worked out from the segments (no style is read)
    if (!anim) return [0, 0];
    let t = Math.max(0, +anim.currentTime || 0), a = base;
    for (const [ms, deg, v0, v1] of segs) {
      if (t >= ms) { t -= ms; a += deg; continue; }
      const u = t / ms, m0 = v0 * ms, m1 = v1 * ms;
      return [a + (u ** 3 - 2 * u * u + u) * m0 + (3 * u * u - 2 * u ** 3) * deg + (u ** 3 - u * u) * m1,
              ((3 * u * u - 4 * u + 1) * m0 + (6 * u - 6 * u * u) * deg + (3 * u * u - 2 * u) * m1) / ms];
    }
    return [a, 0];
  };
  const play = (from, list, done) => {
    const el = arrow(), total = list.reduce((s, x) => s + x[0], 0), kf = [];
    let t = 0, a = from;
    for (const [ms, deg, v0, v1] of list) {
      const f = v => +(deg ? v * ms / (3 * deg) : 0).toFixed(4);
      kf.push({ transform: `rotate(${a.toFixed(2)}deg)`, offset: t / total, easing: `cubic-bezier(.3333, ${f(v0)}, .6667, ${+(1 - f(v1)).toFixed(4)})` });
      t += ms; a += deg;
    }
    kf.push({ transform: `rotate(${a.toFixed(2)}deg)`, offset: 1 });
    const old = anim;
    anim = el.animate(kf, { duration: total, fill: "forwards" }); segs = list; base = from;
    if (old) old.cancel();
    // the smear stands in for the sharp arrow in step with the speed at each join (none at the steady turn)
    blurs.forEach(b => b.cancel()); blurs = [];
    const fast = v => Math.max(0, Math.min(1, (v - CRUISE * 1.15) / (CRUISE * 1.3)));
    const pts = [[0, fast(list[0][2])]]; let bt = 0;
    for (const [ms, , , v1] of list) { bt += ms; if (bt < 5000) pts.push([bt, fast(v1)]); }
    if (pts.some(p => p[1] > 0)) {
      const end = pts[pts.length - 1][0], track = (sel, val) => el.querySelector(sel).animate(pts.map(([at, q]) => ({ opacity: val(q), offset: at / end })), { duration: end });
      blurs = [track(".hb-smear", q => q), track(".hb-sharp", q => 1 - q * .62)];
    }
    if (done) { const me = anim; me.finished.then(() => { if (anim === me) { me.cancel(); anim = null; } }, () => {}); }
  };
  let turning = false;
  const spin = () => document.querySelector(".spinwrap");
  const arrows = {
    start() {   // a small wind-up, then it whips round and settles to a steady turn
      spin()?.classList.add("held");
      if (calm || turning || !arrow()) return;
      turning = true;
      const [a, v] = where(), from = a % 360, HOT = CRUISE * 2.6;
      const go = v > .02 ? [[260, (v + HOT) / 2 * 260, v, HOT]] : [[90, -13, 0, 0], [240, HOT * 240 * .42, 0, HOT]];
      play(from, [...go, [620, (HOT + CRUISE) / 2 * 620, HOT, CRUISE], [9e5, CRUISE * 9e5, CRUISE, CRUISE]]);
    },
    kick() {    // a free spin inside a bonus: the turn surges once
      if (calm || !turning || !arrow()) return;
      const [a, v] = where(), HOT = CRUISE * 2.4;
      play(a % 360, [[180, (v + HOT) / 2 * 180, v, HOT], [560, (HOT + CRUISE) / 2 * 560, HOT, CRUISE], [9e5, CRUISE * 9e5, CRUISE, CRUISE]]);
    },
    stop() {    // it runs down onto the next upright, a hair past it, and leans back
      if (auto.n > 0) return;   // auto play is on: it turns through the breath between two rounds
      spin()?.classList.remove("held");
      if (!turning) return;
      turning = false;
      const [a, v0] = where(), v = Math.max(.12, v0);
      let to = Math.ceil((a + 8) / 360) * 360 + 8; if (to - a < 110) to += 360;
      const d = to - a, ms = Math.min(900, Math.max(260, 1.9 * d / v));
      play(a, [[ms, d, v, 0], [190, -8, 0, 0]], true);
    },
  };

  // auto play: the key stands up again with a stop in the arrow's middle, for that is what a press does
  function auto(n, playing) {
    auto.n = n;
    spin()?.classList.toggle("auto", n > 0);
    if (!(n > 0) && !playing) arrows.stop();
  }

  /* ---------- the bonus button ---------- */
  // It lies still; every ten seconds or so of a quiet game its sack gives one shove, as if something in it moved. (It used
  // to float and bob for ever: two animations that never ended.)
  function shove() {
    const b = byId("bonusBtn"), wait = 9000 + Math.random() * 5000;
    setTimeout(shove, wait);
    if (!b || b.disabled || document.hidden || turning || b.matches(":hover, .open") || document.querySelector(".infowrap:not([hidden]), .hudpop:not([hidden])")) return;
    b.animate([
      { transform: "none", easing: "cubic-bezier(.4, 0, .7, .4)" }, { transform: "rotate(1.6deg) translateY(1%)", offset: .16, easing: "cubic-bezier(.2, .7, .3, 1)" },
      { transform: "rotate(-3.4deg) translateY(-3%)", offset: .38, easing: "cubic-bezier(.5, 0, .5, 1)" }, { transform: "rotate(2deg) translateY(0)", offset: .62, easing: "cubic-bezier(.4, 0, .6, 1)" },
      { transform: "rotate(-.8deg)", offset: .82, easing: "ease-in-out" }, { transform: "none" }], { duration: 820, pseudoElement: "::after" });
  }

  /* ---------- the figures ---------- */
  // A count: the digits that change this frame stand in a span of their own, smeared up and down while they fly (.sm, a
  // still picture of the blur) and sharp again once only the last one is moving. countTo lands the exact figure as text.
  function roll(el, text) {
    const was = el.textContent;
    let i = 0;
    while (i < text.length && was[i] === text[i]) i++;
    if (!el._tail || el._tail.parentNode !== el) { el._tail = document.createElement("span"); el.replaceChildren(document.createTextNode(""), el._tail); }
    el.firstChild.data = text.slice(0, i); el._tail.textContent = text.slice(i);
    el._tail.className = i < text.length - 1 ? "sm" : "";
  }
  // a line's win landing in the bar: the figure flashes in the line's colour and settles to white (the bar behind it never changes)
  function hit(col) {
    const st = byId("winStat");
    if (!st || calm) return;
    const v = st.querySelector(".val"); if (v) v.animate([{ color: col }, { color: col, offset: .3 }, { color: "#fff" }], { duration: 460, easing: "ease-out" });
  }
  // a changed bet: the old figure rolls out the way the button points, the new one rolls in behind it
  function tick(dir, change) {
    const el = byId("betVal"), was = el.textContent, size = el.style.fontSize;
    change();
    if (calm || el.textContent === was) return;
    const old = el.cloneNode(false), go = { duration: 170, easing: "cubic-bezier(.25, .8, .35, 1)" };
    old.removeAttribute("id"); old.textContent = was; old.style.fontSize = size; old.classList.add("out"); old.setAttribute("aria-hidden", "true");
    el.parentNode.querySelectorAll(".out").forEach(o => o.remove());
    el.after(old);
    old.animate([{ transform: "none", opacity: 1 }, { transform: `translateY(${-dir * 70}%)`, opacity: 0 }], go).finished.finally(() => old.remove());
    el.animate([{ transform: `translateY(${dir * 70}%)`, opacity: 0 }, { transform: `translateY(${-dir * 6}%)`, opacity: 1, offset: .7 }, { transform: "none", opacity: 1 }], go);
  }

  /* ---------- the pop-ups' place ---------- */
  // Its foot on the very key that opened it, its body outward from the bar: from a key at the bar's left end it reaches to the
  // left, from one at the right end to the right, so it hides neither the figures nor the spin key (a lower key's pop lies over
  // the key above it). Where the window has no room outside (a phone upright) it stands over the whole bar instead, pulled
  // back inside the row, and has a pointer only if its key is the upper one. `left` and `bottom` are layout lengths and rects
  // are the screen's, so they are divided back by the page's --fit; the pop's size is read off its layout (its rect is mid-swing).
  // `above` (sound and music; owner, 2026-12-22: "straight above the hud, it's okay if it overlaps"): always over the bar's top
  // edge and within its ends, as near its key as that allows, whatever of the board it covers.
  let up = null;
  function place(pop, btn, above = false) {
    const row = document.querySelector(".bottom"), frame = document.querySelector(".hudframe");
    if (!row || !frame || !pop || !btn) return;
    up = [pop, btn, above];
    const rr = row.getBoundingClientRect(), br = btn.getBoundingClientRect(), k = rr.width / Math.max(1, row.offsetWidth) || 1;
    const s = parseFloat(getComputedStyle(pop).scale) || 1, w = pop.offsetWidth, half = w * s * k / 2, mid = br.left + br.width / 2;
    const lo = rr.left + half + 10 * k, hi = rr.right - half - 10 * k, right = mid > rr.left + rr.width / 2, fr = frame.getBoundingClientRect(), ft = fr.top;
    const out = right ? br.left - 4 * k + half : br.right + 4 * k - half, room = !above && (right ? out + half < innerWidth - 8 : out - half > 8);
    const cx = room ? out : above && half * 2 < fr.width ? Math.max(fr.left + half, Math.min(fr.right - half, mid)) : lo <= hi ? Math.max(lo, Math.min(hi, mid)) : mid;
    pop.style.left = ((cx - rr.left) / k).toFixed(1) + "px";
    pop.style.bottom = ((rr.bottom - (room ? br.top : ft)) / k + 13).toFixed(1) + "px";
    pop.classList.toggle("blunt", !room && br.top > ft + br.height * .5);
    pop.style.setProperty("--ax", Math.max(24, Math.min(w - 24, (mid - (cx - half)) / (s * k))).toFixed(1) + "px");
  }
  const again = () => { if (up && !up[0].hidden) place(...up); };

  build();
  addEventListener("resize", () => requestAnimationFrame(again));   // after fitToScreen has the new --fit
  if (!calm && !window.MOBILE) setTimeout(shove, 12000);
  matchMedia("(max-width: 1100px) and (orientation: portrait)").addEventListener?.("change", build);
  const bar = document.querySelector(".hudbar");
  if (bar && window.ResizeObserver) new ResizeObserver(() => { rule(); again(); }).observe(bar);
  return { build, arrows, auto, roll, hit, tick, place, shove };
})();
