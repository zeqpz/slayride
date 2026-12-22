// The secondary screens (rework, 2026-12-22): Santa's ledger (Game Information), the bonus stall, the replay and error
// tags. panels.css paints them; rules.js holds the ledger's words; the pictures come from tools/slayride/install_panels.py.
//
// Loaded before the game's own script, which it calls into only when something is opened (T, fmt, bet, sfx, state, BUYS...).
// Panels.pics() is what it draws, for the loader's second wave: none of it holds the loading screen.
"use strict";
const Panels = (() => {
  const byId = id => document.getElementById(id), ART = "assets/panels/";
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const make = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const pic = n => `url("${ART}${n}.webp")`;
  // a cue of the sound world; the old clip only where that has nothing to say (its pack not in yet)
  const snd = (cue, old, o) => { const s = window.SoundWorld; if (!(s && s.cue && s.cue(cue, o)) && old) sfx(old); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  // Slay Ink has capitals, figures and these marks; anything else is set whole in Fredoka, never half and half
  const inked = text => /^[A-Za-z0-9&!?'’‘.,:\-–—−/%() ·•×\u00a0]*$/.test(text);

  /* ---------- the pictures: which ones this window needs, decoded ahead ---------- */
  const SHAPES = {   // ar: the picture's shape; the slots: the plain paper inside its edges, as shares of the half (or whole) it is on
    wide:   { img: "book_wide", ar: 1700 / 1076, two: true, leaf: "leaf", cover: "cover", l: [.172, .1], r: [.1, .172], t: .078, b: .137, foot: .098 },
    low:    { img: "book_low", ar: 1500 / 706, two: true, leaf: "leaf_low", cover: "cover_low", l: [.172, .1], r: [.1, .172], t: .1, b: .175, foot: .118 },
    half:   { img: "book_wide", ar: 850 / 1076, crop: 200, leaf: "leaf", cover: "cover", r: [.1, .172], t: .078, b: .137, foot: .098 },
    page_l: { img: "book_page_l", ar: 1100 / 653, leaf: "leaf_l", cover: "cover_l", r: [.084, .112], t: .088, b: .158, foot: .108 },
    page_p: { img: "book_page_p", ar: 760 / 1560, leaf: "leaf_p", cover: "cover_p", r: [.112, .185], t: .054, b: .124, foot: .084 },
  };
  const bookShape = () => {
    const W = innerWidth, H = innerHeight, a = W / H;
    return a < .62 ? "page_p" : a < .95 ? "half" : H < 300 || W < 560 ? "page_l" : a > 1.9 && H < 560 ? "low" : "wide";
  };
  const stallShape = () => { const a = innerWidth / innerHeight; return a < .95 ? "tall" : a > 1.9 ? "low" : "wide"; };
  function pics() {
    const s = SHAPES[bookShape()];
    return [s.img, s.leaf, s.cover, "stall_" + stallShape(), "emblem", "smear", ...(window.MOBILE ? [] : ["cover_mb", "stall_mb"]), "ring", "arrow", "icons", "tab1", "tab2", "tab1_on", "tab2_on", "tab1_up", "tab2_up", "tab1_up_on", "tab2_up_on",
      "sign", "hook", "loop", "price", "paper", "stamp", "frame_red", "frame_copper", "frame_green", "frame_ice", "frame_iron"].map(n => ART + n + ".webp");
  }
  const ready = new Map();   // name -> decoded, so a screen never opens on empty boxes
  const decoded = n => { if (!ready.has(n)) { const i = new Image(); i.src = n.includes("/") ? n : ART + n + ".webp"; ready.set(n, i.decode ? i.decode().catch(() => {}) : Promise.resolve()); } return ready.get(n); };
  const soon = (names, ms) => Promise.race([Promise.all(names.map(decoded)), wait(ms)]);
  const paint = (el, n) => { const v = pic(n); if (el.dataset.pic !== n) { el.dataset.pic = n; el.style.backgroundImage = v; } };

  /* ---------- shared: the keyboard stays inside the screen that is up ---------- */
  document.addEventListener("keydown", e => {
    if (e.key !== "Tab") return;
    const wrap = [...document.querySelectorAll(".infowrap:not([hidden])")].pop();
    if (!wrap) return;
    const f = [...wrap.querySelectorAll("button, [tabindex='0']")].filter(b => !b.disabled && b.getClientRects().length && getComputedStyle(b).visibility !== "hidden");
    if (!f.length) return;
    const i = f.indexOf(document.activeElement), to = e.shiftKey ? (i <= 0 ? f.length - 1 : i - 1) : (i < 0 || i === f.length - 1 ? 0 : i + 1);
    e.preventDefault(); f[to].focus({ preventScroll: true });
  });
  const VEIL = [{ backgroundColor: "rgba(9,7,17,0)" }, { backgroundColor: "rgba(9,7,17,.68)" }];

  /* =====================================================================================================
     Santa's ledger
     ===================================================================================================== */
  const Book = (() => {
    let wrap, root, book, halfL, halfR, lid, front, turnBox, tabsBox, prev, next, close, say, measure, multStop = null;
    let shape = null, S = null, pages = [], first = [], tabs = [], view = 0, key = "", opts = null;
    const two = () => !!S.two, views = () => two() ? pages.length / 2 : pages.length;
    const tabOf = v => { const p = two() ? v * 2 : v; let t = 0; while (t + 1 < first.length && first[t + 1] <= p) t++; return t; };

    function build() {
      if (root) return;
      wrap = byId("infoWrap"); root = wrap.querySelector(".ledger"); measure = byId("rulesBody"); close = byId("infoClose");
      const slot = c => `<div class="lg-half ${c}"><div class="lg-slot"></div><div class="lg-no"></div></div>`;
      book = make("div", "lg-book", `<div class="lg-lid">${slot("l")}<div class="lg-front"><img src="${ART}emblem.webp" alt="" draggable="false"><i class="lg-rush"></i></div></div>${slot("r")}<div class="lg-turn" aria-hidden="true"></div>`);
      halfL = book.querySelector(".l"); halfR = book.querySelector(".r"); lid = book.querySelector(".lg-lid"); front = book.querySelector(".lg-front"); turnBox = book.querySelector(".lg-turn");
      tabsBox = make("div", "lg-tabs"); tabsBox.setAttribute("role", "tablist"); tabsBox.setAttribute("aria-label", T("Chapters"));
      prev = make("button", "lg-nav arrowbtn back"); next = make("button", "lg-nav arrowbtn");
      for (const [b, n] of [[prev, "Previous page"], [next, "Next page"]]) { b.type = "button"; b.setAttribute("aria-label", T(n)); b.style.backgroundImage = pic("arrow"); }
      close.style.backgroundImage = pic("ring");
      say = make("p", "sr"); say.setAttribute("aria-live", "polite");
      book.setAttribute("role", "tabpanel"); book.id = "lgPages";
      root.prepend(close, tabsBox, book, prev, next); root.append(say);
      root.style.setProperty("--icons", pic("icons"));
      prev.addEventListener("click", () => turn(-1)); next.addEventListener("click", () => turn(1));
      drag();
      wrap.addEventListener("wheel", e => { if (Math.abs(e.deltaY) + Math.abs(e.deltaX) < 8 || T0.live) return; turn((e.deltaY || e.deltaX) > 0 ? 1 : -1); }, { passive: true });
      document.addEventListener("keydown", e => {
        if (wrap.hidden || e.altKey || e.ctrlKey || e.metaKey) return;
        const d = { ArrowRight: 1, PageDown: 1, ArrowDown: 1, ArrowLeft: -1, PageUp: -1, ArrowUp: -1, Home: -1e3, End: 1e3 }[e.key];
        if (!d) return;
        e.preventDefault(); e.stopPropagation(); finish(); turn(d);
      }, true);
      let rs = 0;
      addEventListener("resize", () => { if (!wrap.hidden) { cancelAnimationFrame(rs); rs = requestAnimationFrame(() => { settle(); finish(); const t = tabOf(view); lay(); view = Math.min(views() - 1, viewOf(first[t] || 0)); show(); }); } });
    }
    const viewOf = p => two() ? p >> 1 : p;

    // the book's size and the type's, for this window
    function fit() {
      const W = innerWidth, H = innerHeight; shape = bookShape(); S = SHAPES[shape];
      const top = shape === "page_p" || shape === "half", tw = top ? clamp(H * .062, 40, 62) : 0;   // tabs along the top, or down the side
      let h, w;
      if (top) { h = H - tw - 10; w = Math.min(h * S.ar, W * (shape === "page_p" ? 1.03 : .98)); h = w / S.ar; }
      else { h = Math.min(H * (H < 460 ? .985 : .955), (W * .985) / (S.ar + .115)); w = h * S.ar; }
      // (.0203 of the height: the largest type at which a chapter still keeps to one opening of the wide book)
      const read = clamp(h * .0099 + 6.9, 11.2, 18.5), fs = top ? clamp(W * .0205 + 5.8, 12.5, 18) : shape === "page_l" ? clamp(h * .045, 9.8, 15) : shape === "wide" ? clamp(h * .0203, read * .96, read * 1.14) : read;
      const tab = top ? tw : h * .118, r = root.style;
      const set = (k, v) => r.setProperty(k, v);
      set("--bw", w.toFixed(1) + "px"); set("--bh", h.toFixed(1) + "px"); set("--fs", fs.toFixed(2) + "px"); set("--tw", tab.toFixed(1) + "px");
      set("--ts", clamp(tab * .145, 8, 13).toFixed(1) + "px"); set("--nv", clamp(h * .066, H < 300 ? 25 : 30, 58).toFixed(1) + "px"); set("--rg", (top ? clamp(w * .12, 40, 66) : clamp(h * .088, 30, 72)).toFixed(1) + "px");
      set("--sx", two() ? "50%" : "0%");
      r.translate = top ? `0 ${(tw / 2 + 2).toFixed(1)}px` : `${(-tab * .42).toFixed(1)}px 0`;
      root.className = `ledger ${shape} ${two() ? "two" : "one"} ${top ? "top" : "side"}${tab < 62 ? " tight" : ""}`;
      // the two halves of one picture (a single page is the whole of its own)
      const bg = two() || S.crop ? "200% 100%" : "100% 100%";
      for (const [el, x] of [[halfL, "0%"], [halfR, "100%"]]) { paint(el, S.img); el.style.backgroundSize = bg; el.style.backgroundPosition = `${x} 0`; }
      paint(front, S.cover);
      const slot = (el, [l, rr]) => Object.assign(el.querySelector(".lg-slot").style, { left: l * 100 + "%", right: rr * 100 + "%", top: S.t * 100 + "%", bottom: S.b * 100 + "%" });
      if (two()) slot(halfL, S.l); slot(halfR, S.r);
      for (const el of [halfL, halfR]) el.querySelector(".lg-no").style.bottom = S.foot * 100 + "%";
      const side = two() ? .086 : S.r[1], edge = two() ? .086 : S.r[0], nb = S.foot * 100 - (shape === "page_l" ? 3 : top ? 1.1 : 1.6) + "%";
      Object.assign(prev.style, { left: edge * 100 + "%", bottom: nb }); Object.assign(next.style, { right: side * 100 + "%", bottom: nb });
      Object.assign(close.style, { right: (shape === "page_p" ? 2.4 : shape === "half" ? 4 : two() ? 2.6 : 3.2) + "%", top: (top ? -.7 : -.6) + "%" });
      const half = two() ? w / 2 : w; S.w = half; S.h = h; S.pw = half * (1 - S.r[0] - S.r[1]); S.ph = h * (1 - S.t - S.b);
      return fs;
    }

    /* ---------- laying the words out on pages ----------
       Every block is measured once, in one go, in a column of the page's width; then they are dealt onto pages. A
       paragraph may go on over the page between two sentences, a table between two rows; a heading takes what follows it. */
    const sentences = html => html.split(/(?<=[.!?])\s+(?=[A-Z0-9(<©])/).map(s => `<span>${s} </span>`).join("");
    function blockEl(b) {
      if (b.p !== undefined) { const p = make("p", b.cls || "", sentences(b.p)); p._k = "p"; return p; }
      if (b.table) return tableEl(b.table);
      const d = make("div", "", b.h), e = d.firstElementChild; e._keep = b.keep; e._open = b.open; return e;
    }
    function tableEl(t) {
      let e, body;
      if (t.tag === "table") { e = make("table", t.cls, `<thead>${t.head}</thead><tbody>${t.rows.join("")}</tbody>`); body = e.tBodies[0]; }
      else { e = make("div", "rs-table " + t.cls, t.head + t.rows.join("")); e.setAttribute("role", "table"); body = e; }
      if (t.z && t.z < 1) e.style.fontSize = t.z + "em"; if (t.tag) e.style.maxHeight = 5.6 + t.rows.length * 3.3 + "em";   // (a table may open out to fill its page, not without end)
      e.setAttribute("aria-label", t.label); e._k = "t"; e._t = t; e._rows = t.tag === "table" ? [...body.rows] : [...e.children].slice(1);
      return e;
    }
    // how many symbols side by side, and whether an amount goes under its multiple or beside it: the fewest pages wins
    function payBlocks(fs) {
      const len = RULES.payWidest(opts), room = S.pw - 2.9 * fs, H = S.ph - 1;
      const groups = k => { const out = []; for (const set of [RULES.ORDER.slice(0, 4), RULES.ORDER.slice(4)]) { const n = Math.ceil(set.length / k), q = Math.floor(set.length / n), r = set.length % n; let i = 0; for (let g = 0; g < n; g++) { const c = q + (g < r ? 1 : 0); out.push(set.slice(i, i + c)); i += c; } } return out; };
      // the chapter's heading and its note come first on the first page
      const above = Math.max(9.3 * fs, H * .1), pagesFor = (n, tall) => { let y = above, pp = 1; for (let i = 0; i < n; i++) { if (y + tall <= H) y += tall + fs * .5; else if (tall <= H) { pp++; y = tall + fs * .5; } else { y += tall; pp += Math.floor(y / H); y %= H; } } return pp; };
      let best = null;
      for (const z of [1, .96, .92, .88, .84].filter(k => k === 1 || fs * k >= 10.8)) for (const stack of [true, false]) for (let k = 5; k >= 1; k--) {   // z: the figures a little smaller, if that saves a page
        const w = (stack ? Math.max(3.9, len * .5 + .7) : 2.7 + len * .53 + .9) * z;
        if (w * k * fs > room && k > 1) continue;
        const g = groups(k), n = pagesFor(g.length, (5.1 + 11 * (stack ? 2.5 : 1.6)) * fs * z), est = n + (1 - z) * 2 + g.length * .02;
        if (!best || est < best.est - .001) best = { est, g, stack, z };
      }
      return best.g.map(s => ({ table: { ...RULES.payTable(s, opts, best.stack ? "stack" : "line"), z: best.z } }));
    }
    function measureChapter(c, fs, k) {   // a chapter's blocks in a column of the page's width, read in one go
      fs *= k; const el = make("div", "lg-page"); if (k < 1) el.style.fontSize = k + "em"; const blocks = c.blocks.flatMap(b => b.pays ? payBlocks(fs) : [b]).map(blockEl);
      el.append(...blocks); measure.replaceChildren(el);
      return blocks.map((e, i) => {
        const r = e.getBoundingClientRect(), n = blocks[i + 1], m = { e, h: r.height, g: n ? n.getBoundingClientRect().top - r.bottom : 0, lh: 0, k: 1 };   // (g: the room to the next block, margins and all)
        if (e._k === "p") { m.cut = [...e.children].map(x => { const q = x.getClientRects(); return q.length ? q[q.length - 1].bottom - r.top : 0; }); m.lh = parseFloat(getComputedStyle(e).lineHeight) || fs * 1.4; if (/after/.test(e.className)) m.k = .9; }
        if (e._k === "t") { const q = e._rows.map(x => x.getBoundingClientRect()); m.cut = q.map(x => x.bottom - r.top); m.lh = q.length ? q[0].top - r.top : 0; m.rh = q.length ? q[0].height : 0; }
        return m;
      });
    }
    // the blocks dealt onto pages H high, on paper only: [[{ m, a, b }]] - from its a-th sentence or row up to the b-th.
    // A block marked keep takes the start of the next one with it; `at` is a block that must open a page
    function deal(ms, H, at) {
      const out = [[]]; let y = 0; out.fill = [0];
      const open = carry => {   // carry: headings left at the foot of the page go over with the text they belong to
        const pg = out[out.length - 1], take = []; if (carry) while (pg.length > 1 && pg[pg.length - 1].m.e._keep) take.unshift(pg.pop());
        const h = take.reduce((n, t) => n + t.m.h + t.m.g, 0); out.fill[out.length - 1] = y - h; out.push(take); y = h;
      };
      ms.forEach((m, i) => {
        if (i === at && y) open();
        let ask = 0;
        for (let j = i; ms[j].e._keep && ms[j + 1]; j++) { const n = ms[j + 1]; ask += ms[j].g + (!n.cut ? n.h : n.e._k === "p" ? Math.min(n.h, Math.max(n.cut[0], n.lh * 2)) : Math.min(n.h, n.lh + 3 * n.rh)); }
        const L = m.cut ? m.cut.length : 0; let a = 0, moved = false;
        for (;;) {
          const from = a ? m.cut[a - 1] : 0, v = q => a ? (q - from) * m.k + m.lh : q, h = v(m.h), left = H - y;
          if (h + ask <= left + .5) { out[out.length - 1].push({ m, a, b: L }); y += h + m.g; return; }
          if (L && h > left) {
            let b = a; while (b < L && v(m.cut[b]) <= left) b++;
            if (m.e._k === "p") while (b > a + 1 && b < L && m.h - m.cut[b - 1] < m.lh * 1.8) b--;   // (no single line left over for the next page)
            const ok = m.e._k === "p" ? b > a && b < L && v(m.cut[b - 1]) >= m.lh * 1.8 : b - a >= 3 && L - b >= 2;
            if (ok) { out[out.length - 1].push({ m, a, b }); y += v(m.cut[b - 1]); open(); a = b; moved = false; continue; }
          }
          if (!y || moved) { out[out.length - 1].push({ m, a, b: L }); y += h + m.g; return; }   // taller than a page and not to be divided: it is shrunk to fit (show)
          open(true); moved = true;
        }
      });
      out.fill[out.length - 1] = y; return out;
    }
    // a chapter that opens out over two pages: a heading starts the second one if the two then weigh about the same, else they are evened out
    function spread(ms) {
      const H = S.ph; let best = deal(ms, H);
      if (!two() || best.length !== 2 || ms.some(m => m.e._t && m.e._t.tag)) return best;
      const lean = p => Math.abs(p.fill[0] - p.fill[1]);
      let pick = null;
      ms.forEach((m, i) => { if (!i || m.e.tagName !== "H4") return; const p = deal(ms, H, i); if (p.length === 2 && (!pick || lean(p) < lean(pick))) pick = p; });
      if (pick && lean(pick) < H * .5) return pick;
      let lo = H * .5, hi = H; for (let k = 0; k < 7; k++) { const mid = (lo + hi) / 2, p = deal(ms, mid); if (p.length === 2) { hi = mid; best = p; } else lo = mid; }
      return best;
    }
    // The layout, a chapter a step (5-15 ms each), so that nothing ever waits for all of it: ahead of time while the game
    // idles (prepare), in the frames before the cover opens (open), or all at once (lay) when the window changes.
    let job = null;
    function begin() {
      const fs = fit(), chapters = RULES.book(opts);
      root.classList.toggle("narrow", S.pw / fs < 26); measure.style.width = S.pw + "px";
      tabs = chapters.map(c => ({ id: c.id, name: c.name })); pages = []; first = []; key = "";
      job = { fs, chapters, i: 0 }; paintTabs();
    }
    function step() {   // -> false when the last chapter is in
      if (!job) return false;
      const ti = job.i; let parts, size;
      // a chapter that only just misses one opening of the wide book is set a few per cent smaller, never under 11.5 px
      for (size of [1, .95, .91, .87].filter(k => k === 1 || job.fs * k >= 11.5)) {
        const ms = measureChapter(job.chapters[ti], job.fs, size), cut = ms.findIndex(m => m.e._open);
        parts = (cut < 0 ? [ms] : [ms.slice(0, cut), ms.slice(cut)]).map(spread);
        if (shape !== "wide" || parts.every(p => p.length <= 2) || parts.some(p => p.length > 3)) break;
      }
      first.push(pages.length);
      for (const part of parts) {
        for (const list of part) {
          const pg = make("div", "lg-page"); pg.dataset.tab = ti; pages.push(pg); if (size < 1) pg.style.fontSize = size + "em";
          for (const { m, a, b } of list) {
            if (!m.cut || (!a && b === m.cut.length)) { pg.append(m.e); continue; }
            if (m.e._k === "p") {
              if (!m.kids) m.kids = [...m.e.children];
              const q = make("p", a ? m.e.className.replace("after", "") : m.e.className); q.append(...m.kids.slice(a, b)); pg.append(q);
            } else pg.append(tableEl({ ...m.e._t, rows: m.e._t.rows.slice(a, b) }));
          }
        }
        // a chapter opens on a left-hand page: a page left over carries its sign
        if (two() && (pages.length & 1)) { const pg = make("div", "lg-page rest"); pg.dataset.tab = ti; pg.style.setProperty("--i", ti); pages.push(pg); }
      }
      if (++job.i < job.chapters.length) return true;
      job = null; key = stamp(); pages.forEach((p, i) => { p.dataset.n = i + 1; }); measure.replaceChildren();
      return false;
    }
    const finish = () => { while (step()) { /* the rest of the book, now */ } };
    const lay = () => { begin(); finish(); };
    const current = o => key && key === [bookShape(), innerWidth, innerHeight, o.bet, o.stamp].join();
    // while the game idles: the book as it would open now. The wrap is shown and hidden again inside each step, so it is
    // never painted; anything that opens it for real takes over where this got to
    function prepare(o) {
      build(); if (!wrap.hidden || wrap._leave || current(o)) return;
      opts = o; const mine = {}; prepare.run = mine;
      const go1 = () => {
        if (prepare.run !== mine || !wrap.hidden || wrap._leave) return;
        wrap.hidden = false; const more = job && job.mine === mine ? step() : (begin(), job.mine = mine, true); wrap.hidden = true;
        if (more) (window.requestIdleCallback || setTimeout)(go1, window.requestIdleCallback ? { timeout: 600 } : 60);
      };
      go1();
    }
    const stamp = () => [shape, innerWidth, innerHeight, opts.bet, opts.stamp].join();
    function paintTabs() {
      const up = root.classList.contains("top");
      if (tabsBox.dataset.for !== tabs.map(t => t.name).join() + up) {
        tabsBox.dataset.for = tabs.map(t => t.name).join() + up;
        tabsBox.replaceChildren(...tabs.map((t, i) => {
          const b = make("button", "lg-tab", `<i style="--i:${i}"></i><span>${t.name === T("How to play") ? T("How to") : t.name}</span>`), n = `tab${i % 2 + 1}${up ? "_up" : ""}`;
          b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-controls", "lgPages"); b.setAttribute("aria-label", t.name); b.title = t.name;
          b.style.backgroundImage = pic(n); b.style.setProperty("--on", pic(n + "_on"));
          b.addEventListener("click", () => { finish(); go(viewOf(first[i])); }); return b;
        }));
      }
    }

    /* ---------- showing a view ---------- */
    const slotOf = half => half.querySelector(".lg-slot");
    function put(half, i) {
      const p = pages[i]; slotOf(half).replaceChildren(...(p ? [p] : [])); half.querySelector(".lg-no").textContent = p ? i + 1 : "";
      if (p && !p._seen) {   // the last word on fit: a page that still runs over is set a little smaller
        p._seen = true; const was = parseFloat(p.style.fontSize) || 1; for (let k = .97; k > .6 && p.scrollHeight > p.clientHeight + 1; k -= .03) p.style.fontSize = (was * k).toFixed(3) + "em";
      }
    }
    function show(half) {   // half: only that one ("l" / "r")
      if (two()) { if (half !== "r") put(halfL, view * 2); if (half !== "l") put(halfR, view * 2 + 1); } else put(halfR, view);
      if (!half) marks();
    }
    function marks() {
      const t = tabOf(view); [...tabsBox.children].forEach((b, i) => b.setAttribute("aria-selected", i === t));
      prev.disabled = view <= 0; next.disabled = view >= views() - 1;
      if (!job) say.textContent = `${tabs[t].name}. ${T("Page")} ${two() ? `${view * 2 + 1}-${view * 2 + 2}` : view + 1} / ${pages.length}`;
      if (multStop) { multStop(); multStop = null; }
      const m = book.querySelector(".multi"); if (m && !wrap.hidden) multStop = cycleMult(m);
    }

    /* ---------- turning a sheet ----------
       The sheet is N strips hinged on one another. Its angle at the spine runs from 0 to 180 degrees; the free edge leads
       a little as it is picked up and drags behind as it whips over, so the paper bends. p is all there is to it: a timed
       turn runs p, a finger drags it, and a new turn may cut in at any moment. */
    const N = window.MOBILE ? 5 : 6, GHOSTS = window.MOBILE || calm ? 0 : 3;
    const T0 = { live: false };
    const span = () => (two() || S.crop ? .888 : shape === "page_l" ? .912 : .845);   // how far the paper reaches across the leaf's picture
    function pose(p) {   // -> each strip's x, z, angle
      const A = Math.PI * p, bend = Math.sin(2 * Math.PI * p) * .62 - Math.sin(Math.PI * p) * .16, w = S.w * span() / N, out = [];
      let x = 0, z = 0;
      for (let i = 0; i < N; i++) { const a = clamp(A + bend * ((i + .5) / N - .42), 0, Math.PI); out.push([x, z, a]); x += Math.cos(a) * w; z += Math.sin(a) * w; }
      out.x = x; return out;
    }
    function raise(dir, to) {   // the sheet for a turn from `view` to `to`, lying flat where it starts
      const w = S.w * span() / N, H = S.w, fwd = dir > 0;
      const a = two() ? (fwd ? pages[view * 2 + 1] : pages[to * 2 + 1]) : pages[fwd ? view : to];   // the side that lies on the right
      const b = two() ? (fwd ? pages[to * 2] : pages[view * 2]) : null;                              // and the one that lies on the left
      const slotCss = (r, left) => { const [l, rr] = r; return `left:${left + l * H}px;width:${H * (1 - l - rr)}px;top:${S.t * 100}%;bottom:${S.b * 100}%`; };
      const leafBg = `background-image:${pic(S.leaf).replace(/"/g, "'")}`;
      turnBox.replaceChildren(); T0.st = []; T0.gh = [];
      const castR = make("div", "lg-cast"), castL = make("div", "lg-cast l"); castR.style.width = castL.style.width = S.w * span() + "px"; castL.style.left = `calc(var(--sx) - ${S.w * span()}px)`;
      turnBox.append(castR); if (two()) turnBox.append(castL); T0.cast = [castR, castL];
      for (let i = 0; i < GHOSTS * 2; i++) { const g = make("div", "lg-gh"); g.style.cssText = `width:${w}px;${leafBg};background-size:${H}px 100%;background-position:${-(N - 1 - (i & 1)) * w}px 0`; turnBox.append(g); T0.gh.push(g); }
      for (let i = 0; i < N; i++) {
        const s = make("div", "lg-st"); s.style.width = w + "px";
        const x = -i * w, face = (cls, off, node, slot) => {
          const f = make("div", "lg-fc " + cls), pp = make("div", "pp"), tx = make("div", "tx"), sm = make("div", "sm"), sh = make("div", "sh");
          pp.style.cssText = `left:${off}px;width:${H}px;${leafBg}`;
          tx.style.cssText = slotCss(slot, off); if (node) { const c = node.cloneNode(true); tx.append(c); }
          sm.style.cssText = slotCss(slot, off) + `;background-image:${pic("smear").replace(/"/g, "'")}`; if (!node || node.classList.contains("rest")) sm.style.display = "none";
          f.append(pp, tx, sm, sh); f._tx = tx; f._sm = sm; f._sh = sh; return f;
        };
        const F = face("f", x, a, S.r), B = face("b", -(H - (i + 1) * w), b, S.l || S.r);
        s.append(F, B); turnBox.append(s); T0.st.push({ s, F, B });
      }
      T0.dir = dir; T0.to = to; T0.live = true;
      set(fwd ? 0 : 1); turnBox.classList.add("up");
      // what lies under the sheet is the page it uncovers
      const under = view; view = to;
      if (two()) show(fwd ? "r" : "l"); else if (fwd) show("r");
      view = under;
    }
    function set(p, v = 0) {   // v: how fast it is going, 0..1
      T0.p = p; const q = pose(p), blur = calm ? 0 : clamp(v, 0, 1);
      q.forEach(([x, z, a], i) => {
        const { s, F, B } = T0.st[i], sin = Math.sin(a), over = a > Math.PI / 2;
        s.style.transform = `translate3d(${x.toFixed(2)}px,0,${z.toFixed(2)}px) rotateY(${(-a * 180 / Math.PI).toFixed(2)}deg)`;
        const f = over ? B : F; f._sh.style.opacity = (over ? sin * .36 : sin * .13).toFixed(3);
        f._sm.style.opacity = (blur * .9).toFixed(2); f._tx.style.opacity = (1 - blur * .72).toFixed(2);
      });
      const lift = Math.sin(Math.PI * p), reach = q.x / (S.w * span()), [R, L] = T0.cast;
      R.style.transform = `scaleX(${clamp(Math.max(reach, 0) + lift * .3, 0, 1.06).toFixed(3)})`; R.style.opacity = (lift * .95).toFixed(3);
      L.style.transform = `scaleX(${clamp(Math.max(-reach, 0) + lift * .1, 0, 1).toFixed(3)})`; L.style.opacity = (p > .5 ? lift * .8 : 0).toFixed(3);
      if (!two()) turnBox.style.opacity = p > .78 ? ((1 - p) / .22).toFixed(2) : 1;
      // three faint copies of the free edge, 9 ms apart, while it is fast
      T0.gh.forEach((g, i) => {
        const n = (i >> 1) + 1, k = N - 1 - (i & 1), pp = clamp(p - T0.dir * v * .03 * n, 0, 1), [x, z, a] = pose(pp)[k];
        g.style.opacity = (blur * [.34, .22, .12][n - 1]).toFixed(3); g.style.transform = `translate3d(${x.toFixed(2)}px,0,${z.toFixed(2)}px) rotateY(${(-a * 180 / Math.PI).toFixed(2)}deg)`;
      });
    }
    function drop(done) {   // the sheet is down: the page it became is the page
      cancelAnimationFrame(T0.raf); T0.live = false; turnBox.classList.remove("up"); turnBox.replaceChildren(); turnBox.style.opacity = "";
      if (done) view = T0.to;
      show();
    }
    function run(end, ms, fresh) {   // p to 0 or 1, eased from where it is. fresh: the sheet was only just made, and lies still for the frame that paints it
      const from = T0.p; let t0 = 0, last = null, held = fresh ? 2 : 0;
      const ease = t => { const s = t * t * (3 - 2 * t); return s * .62 + (1 - Math.pow(1 - t, 2.3)) * .38; };
      const step = now => {
        if (!T0.live) return;
        if (held-- > 0) { T0.raf = requestAnimationFrame(step); return; }
        if (!t0) { t0 = now - 8; last = { p: from, t: t0 }; }
        const t = clamp((now - t0) / ms, 0, 1), p = from + (end - from) * ease(t), dt = Math.max(1, now - last.t);
        const v = Math.abs(p - last.p) / dt * 210; last.p = p; last.t = now;
        set(p, t >= 1 ? 0 : v);
        if (t < 1) T0.raf = requestAnimationFrame(step); else drop(end === (T0.dir > 0 ? 1 : 0));
      };
      cancelAnimationFrame(T0.raf); T0.raf = requestAnimationFrame(step);
    }
    const settle = () => { if (T0.live) { drop(!T0.warm); T0.warm = false; } };
    // the first turn's one-off costs (the sheet's textures, the 3D pipelines: 200 ms and more) paid while nothing moves: a
    // sheet is laid flat on the very page it copies, for two frames
    function rehearse() {
      if (calm || wrap.hidden || T0.live || job || views() < 2 || view !== 0) return;
      T0.warm = true; raise(1, 1); turnBox.querySelectorAll(".sm").forEach(e => { e.style.opacity = .004; });
      requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => { if (T0.warm && T0.live) settle(); })));
    }
    const turn = d => { settle(); go(view + d); };
    function go(to) {
      finish(); settle();
      to = clamp(to, 0, views() - 1);
      if (to === view) return;
      const dir = to > view ? 1 : -1;
      snd("ui_page", "bet");
      if (calm || document.hidden) { view = to; show(); return; }
      raise(dir, to); run(dir > 0 ? 1 : 0, 350, true);
      // the tab and the arrows answer the press, not the landing
      const was = view; view = to; const t = tabOf(view); [...tabsBox.children].forEach((b, i) => b.setAttribute("aria-selected", i === t)); prev.disabled = view <= 0; next.disabled = view >= views() - 1; view = was;
    }
    function drag() {   // a finger (or the mouse) takes the sheet by its edge
      let d = null;
      book.addEventListener("pointerdown", e => { if (e.button) return; d = { x: e.clientX, y: e.clientY, id: e.pointerId, on: false, t: e.timeStamp, px: e.clientX }; });
      addEventListener("pointermove", e => {
        if (!d || e.pointerId !== d.id || wrap.hidden) return;
        const dx = e.clientX - d.x, dy = e.clientY - d.y;
        if (!d.on) {
          if (Math.abs(dx) < 9 || Math.abs(dx) < Math.abs(dy) * 1.2) { if (Math.abs(dy) > 24) d = null; return; }
          finish(); settle(); const dir = dx < 0 ? 1 : -1, to = view + dir;
          if (to < 0 || to >= views() || calm) { if (calm && to >= 0 && to < views()) go(to); d = null; return; }
          d.on = true; d.dir = dir; d.x = e.clientX; snd("ui_page", "bet"); raise(dir, to); return;
        }
        const k = clamp(-(e.clientX - d.x) * d.dir / (S.w * (two() ? 1.5 : .95)), 0, 1), dt = Math.max(1, e.timeStamp - d.t);
        d.v = (d.px - e.clientX) * d.dir / dt; d.t = e.timeStamp; d.px = e.clientX; d.k = k;
        set(d.dir > 0 ? k : 1 - k, clamp(Math.abs(d.v) / 3, 0, .8));
      });
      const up = e => {
        if (!d || e.pointerId !== d.id) return;
        if (d.on && T0.live) { const over = (d.v || 0) > .25 || ((d.k || 0) > .42 && (d.v || 0) > -.25), end = over === (d.dir > 0) ? 1 : 0; run(end, 140 + 210 * Math.abs(end - T0.p)); }
        d = null;
      };
      addEventListener("pointerup", up); addEventListener("pointercancel", up);
    }

    /* ---------- open and shut ---------- */
    let anims = [];
    const play = (el, f, o) => { const a = el.animate(f, { fill: "both", ...o }); anims.push(a); return a; };
    const stop = () => { anims.forEach(a => a.cancel()); anims = []; root.classList.remove("hinge"); };
    function open(o) {
      build(); stop(); settle(); prepare.run = null;
      wrap.hidden = false;   // (before the pages are laid out: they are measured)
      if (!current(o)) { opts = o; begin(); step(); if (calm) finish(); else { const more = () => { if (job && !wrap.hidden && step()) requestAnimationFrame(more); else if (!job) marks(); }; requestAnimationFrame(() => requestAnimationFrame(more)); } }
      else fit();
      view = 0; show();
      if (calm || !root.animate) { snd("ui_book_open", "menuOpen"); return; }
      // it is thrown down shut, and the cover swings open as it lands
      const D = 400, at = 150, small = window.MOBILE;
      root.classList.add("hinge");
      play(wrap, VEIL, { duration: 150, easing: "linear" });
      play(root, [
        { transform: "translate(0, 62vh) rotate(-9deg) scale(.9)", easing: "cubic-bezier(.16,.7,.3,1)" },
        { offset: .52, transform: "translate(0, -1.2vh) rotate(1.3deg) scale(1.012)", easing: "cubic-bezier(.4,0,.6,1)" },
        { offset: .76, transform: "translate(0, .4vh) rotate(-.35deg) scale(.998)", easing: "ease-in-out" }, { transform: "none" }], { duration: 430 });
      if (two()) play(book, [{ transform: "translateX(-25%)" }, { transform: "none" }], { duration: D, delay: at, easing: "cubic-bezier(.45,.05,.25,1)" });
      const L = play(lid, two()
        ? [{ transform: "rotateY(180deg)", easing: "cubic-bezier(.5,.02,.35,1)" }, { offset: .84, transform: "rotateY(-3deg)", easing: "ease-in-out" }, { transform: "rotateY(0deg)" }]
        : [{ transform: "rotateY(0deg)", opacity: 1, easing: "cubic-bezier(.5,.02,.4,1)" }, { offset: .8, transform: "rotateY(-118deg)", opacity: 1 }, { transform: "rotateY(-150deg)", opacity: 0 }], { duration: D, delay: at });
      if (!small) { const f = front.querySelector(".lg-rush"); paint(f, "cover_mb"); play(f, [{ opacity: .95 }, { offset: .45, opacity: .8 }, { opacity: 0 }], { duration: 175, easing: "linear" }); }
      const side = root.classList.contains("side");
      [...tabsBox.children].forEach((b, i) => play(b, [{ opacity: 0, transform: side ? "translateX(-105%)" : "translateY(105%)" }, { offset: .02, opacity: 1 }, { offset: .7, transform: side ? "translateX(7%)" : "translateY(-7%)" }, { transform: "none" }], { duration: 230, delay: at + D * .62 + i * 26, easing: "cubic-bezier(.2,.8,.3,1)" }));
      for (const b of [close, prev, next]) play(b, [{ opacity: 0 }, { opacity: 1 }], { duration: 120, delay: at + D * .8, easing: "linear" });
      snd("ui_book_open", "menuOpen", { delay: small ? 0 : 40 });
      Promise.all(anims.map(a => a.finished)).then(() => { stop(); setTimeout(rehearse, 60); }, () => {});
    }
    // (the exit runs on a wrap already marked hidden: showMenu's .leaving keeps it drawn) -> its animations
    function leave() {
      stop(); settle(); if (multStop) { multStop(); multStop = null; }
      const out = []; const p = (el, f, o) => out.push(el.animate(f, { fill: "both", ...o }));
      const D = 230; root.classList.add("hinge");
      for (const b of [close, prev, next, ...tabsBox.children]) p(b, [{ opacity: 1 }, { opacity: 0 }], { duration: 70, easing: "linear" });
      if (two()) p(book, [{ transform: "none" }, { transform: "translateX(-25%)" }], { duration: D, easing: "cubic-bezier(.4,0,.5,1)" });
      p(lid, two() ? [{ transform: "rotateY(0deg)" }, { transform: "rotateY(180deg)" }] : [{ transform: "rotateY(-150deg)", opacity: 0 }, { offset: .15, opacity: 1, transform: "rotateY(-130deg)" }, { transform: "rotateY(0deg)", opacity: 1 }], { duration: D, easing: "cubic-bezier(.5,0,.75,.6)" });
      p(root, [{ transform: "none", easing: "ease-out" }, { offset: .57, transform: "none", easing: "ease-out" }, { offset: .68, transform: "translateY(-1.4vh) scale(1.012)", easing: "cubic-bezier(.6,0,.9,.5)" }, { transform: "translateY(75vh) rotate(7deg) scale(.92)" }], { duration: 430 });
      p(wrap, [VEIL[1], { ...VEIL[1], offset: .6 }, VEIL[0]], { duration: 430, easing: "linear" });
      snd("ui_book_shut", "menuClose", { delay: D - 30 });
      Promise.all(out.map(a => a.finished)).then(() => root.classList.remove("hinge"), () => {});
      return out;
    }
    const pictures = () => { const sh = bookShape(), s = SHAPES[sh], up = sh === "page_p" || sh === "half" ? "_up" : ""; return [s.img, s.cover, s.leaf, "emblem", "ring", "arrow", "icons", "smear", ...(window.MOBILE ? [] : ["cover_mb"]), ...["tab1", "tab2"].flatMap(t => [t + up, t + up + "_on"])]; };
    const quiet = () => { if (multStop) { multStop(); multStop = null; } };
    return { open, leave, pictures, quiet, prepare, go, get state() { return { view, views: S ? views() : 0, pages: pages.length, first, shape }; }, get live() { return T0.live; }, raise: (d, t) => raise(d, t), set: (p, v) => set(p, v), drop: d => drop(d) };
  })();

  // Game Information: the three-line button opens it, the ring, Escape or a press outside shuts it
  let readInfo = null;
  function wireInfo(read) {
    readInfo = read; const wrap = byId("infoWrap"), open = byId("menuBtn"), close = byId("infoClose");
    let busy = false;
    const show = async on => {
      if (busy || wrap.hidden === !on) return;
      if (on) {
        busy = true; open.classList.add("open"); await soon(Book.pictures(), 5000); busy = false; open.classList.remove("open");   // (it never opens on bare boxes: on a bad line the key stays down until its pages are in)
        if (wrap._leave) stopLeaving(wrap);
        closeBars(); Book.open(read());
        close.focus({ preventScroll: true });
      } else { showMenu(wrap, false); Book.quiet(); if (!open.disabled) open.focus({ preventScroll: true }); }
      document.body.classList.toggle("menu-open", on);   // the board and the pair hold still while it is up
    };
    open.addEventListener("click", () => show(true));
    close.addEventListener("click", () => show(false));
    wrap.addEventListener("click", e => { if (e.target === wrap) show(false); });
    document.addEventListener("keydown", e => { if (e.key === "Escape") show(false); });
  }

  /* =====================================================================================================
     The bonus stall: how it looks and moves (what a poster costs and does is bshopCard / paintBonus below)
     ===================================================================================================== */
  const FRAME = { chance: "red", nitro: "copper", fillup: "green", premium: "ice", midnight: "iron" };
  const Stall = (() => {
    let dressed = false;
    const root = () => byId("bonusWrap").querySelector(".bshop");
    function dress() {
      if (dressed) return; dressed = true;
      const s = root(), set = (k, n) => s.style.setProperty(k, pic(n));
      for (const [k, n] of [["--hook", "hook"], ["--price", "price"], ["--loop", "loop"], ["--grain", "paper"], ["--stamp", "stamp"]]) set(k, n);
      s.querySelector(".bssign").style.backgroundImage = pic("sign"); byId("bonusClose").style.backgroundImage = pic("ring");
      byId("bonusBetDown").style.backgroundImage = byId("bonusBetUp").style.backgroundImage = pic("arrow");
    }
    function fit() {
      const s = root(); if (!s || byId("bonusWrap").hidden) return;
      const W = innerWidth, H = innerHeight, k = stallShape(), ar = { wide: 100 / 62.53, low: 100 / 49.13, tall: 100 / 195.4 }[k];
      // as big as the window takes; in a small one its snow and its feet may run off the edge
      const over = k === "tall" ? 1.05 : H < 300 ? 1.1 : H < 460 ? 1.05 : 1, w = Math.min(W * (k === "tall" ? 1.05 : 1), H * over * ar);
      s.className = `bshop ${k}${k !== "tall" && w < 520 ? " mini" : ""}`; paint(s, "stall_" + k);
      s.style.fontSize = (w / 100).toFixed(4) + "px"; s.style.setProperty("--mt", (w < 520 && k !== "tall" ? 8.4 : k === "tall" ? 10.6 : 10.4) + "px");
      // what runs over goes off the top: the counter with the bet always shows
      const h = w / ar; s.style.translate = h > H ? `0 ${((H - h) / 2 + Math.min(4, (h - H) * .2)).toFixed(1)}px` : "";
      figures();
    }
    // a long price (or balance) gives way before its tag runs out
    function figures() {
      const s = root(), P = [...s.querySelectorAll(".bcprice")], bar = s.querySelector(".bshopbar");
      P.forEach(p => { p.style.setProperty("--pf", 1); p.classList.remove("two"); }); bar.style.scale = "";
      const ratio = p => { const c = getComputedStyle(p), room = p.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight), w = [...p.children].map(x => x.offsetWidth); return room / (c.flexDirection === "column" ? Math.max(...w) : w.reduce((a, b) => a + b, 0) + parseFloat(c.columnGap || 0) * (w.length - 1)); };
      let r = P.map(ratio);
      if (r.some(v => v < .86)) { P.forEach((p, i) => p.classList.toggle("two", r[i] < .86)); r = P.map(ratio); }   // the amount over the "x bet", at the full width of the tag
      P.forEach((p, i) => { const k = Math.min(r[i] * .98, p.classList.contains("two") ? .86 : 1); if (k < 1) p.style.setProperty("--pf", Math.max(.3, k).toFixed(3)); });
      const room = Math.min(s.clientWidth * .93, innerWidth * .97);
      if (bar.scrollWidth > room) bar.style.scale = (room / bar.scrollWidth).toFixed(3);
    }
    // a hung thing let go at `deg`: it swings through and dies away
    const swing = (deg, n = 9, damp = .52) => Array.from({ length: n }, (_, i) => ({ rotate: `${i === n - 1 ? 0 : (deg * Math.pow(damp, i) * (i & 1 ? -1 : 1)).toFixed(2)}deg`, easing: "cubic-bezier(.37,0,.63,1)" }));
    let anims = [];
    const stop = () => { anims.forEach(a => a.cancel()); anims = []; };
    function open() {
      stop(); const wrap = byId("bonusWrap"), s = root();
      snd("env_awning", "menuOpen");
      if (calm || !s.animate) return;
      const p = (el, f, o) => anims.push(el.animate(f, { fill: "backwards", ...o })), FALL = 250;
      p(wrap, VEIL, { duration: 160, easing: "linear" });
      // it drops, its feet take the weight, and it stands
      p(s, [{ transform: "translateY(-112%)", easing: "cubic-bezier(.5,0,.85,.55)" }, { offset: .5, transform: "translateY(0) scale(1.012, .972)", easing: "cubic-bezier(.2,.7,.3,1)" },
        { offset: .7, transform: "translateY(-1.1%) scale(.997, 1.006)", easing: "ease-in-out" }, { offset: .86, transform: "translateY(0) scale(1.002, .996)", easing: "ease-out" }, { transform: "none" }], { duration: FALL * 2 });
      s.style.transformOrigin = "50% 100%";
      const rush = s.querySelector(".bsrush"); if (!window.MOBILE) { paint(rush, "stall_mb"); p(rush, [{ opacity: 0 }, { offset: .35, opacity: .9 }, { offset: .9, opacity: .95 }, { opacity: 0 }], { duration: FALL + 30, easing: "linear" }); }
      p(s.querySelector(".bssign"), swing(-3.6, 8), { duration: 1150, delay: FALL - 10 });
      // each poster is knocked on its hook by the landing, and settles after the one before it
      s.querySelectorAll(".bc").forEach((c, i) => {
        const wide = c.classList.contains("wide"), d = (wide ? 1.7 : 3.4) * (i % 2 ? -1 : 1);
        if (window.MOBILE) { p(c, swing(d, 5, .45), { duration: 480, delay: FALL - 20 + i * 30 }); return; }   // (a phone: the posters only, and quickly still)
        p(c, swing(d, 9, .56), { duration: (wide ? 950 : 1150) + i * 40, delay: FALL - 20 + i * 48 });
        p(c.querySelector(".bcprice"), swing(-d * 2.6, 9, .58), { duration: 1250 + i * 40, delay: FALL + 40 + i * 48 });
      });
      wait(FALL).then(() => { if (!wrap.hidden) snd("ui_poster", null, { vol: .8 }); });
    }
    // CONFIRM: the stamp comes down on the poster, the poster takes the blow, and the round starts
    function stampOn(card) {
      const st = card.querySelector(".bcstamp"), inn = card.querySelector(".bcin");
      st.animate([{ scale: 2.6, opacity: 0, easing: "cubic-bezier(.5,0,.9,.5)" }, { offset: .3, scale: .94, opacity: 1, easing: "ease-out" }, { offset: .45, scale: 1, opacity: 1 }, { scale: 1, opacity: 1 }], { duration: 420, fill: "forwards" });
      inn.animate([{ transform: "none" }, { offset: .3, transform: "none", easing: "ease-out" }, { offset: .4, transform: "translateY(.7em) scale(.972) rotate(-.7deg)", easing: "ease-in-out" }, { offset: .7, transform: "translateY(-.15em) scale(1.006)", easing: "ease-in-out" }, { transform: "none" }], { duration: 420 });
      snd("ui_poster", null, { vol: .9 });
      return wait(330).then(() => () => st.getAnimations().forEach(a => a.cancel()));
    }
    function leave() {   // hauled up again: it sinks a hair, then goes
      stop(); const wrap = byId("bonusWrap"), s = root(), out = []; s.style.transformOrigin = "50% 100%";
      out.push(s.animate([{ transform: "none", easing: "ease-out" }, { offset: .26, transform: "translateY(1.4%) scale(1.004, .99)", easing: "cubic-bezier(.55,0,.9,.55)" }, { transform: "translateY(-114%)" }], { duration: 340, fill: "forwards" }));
      out.push(wrap.animate([VEIL[1], { ...VEIL[1], offset: .4 }, VEIL[0]], { duration: 360, fill: "forwards" }));
      const rush = s.querySelector(".bsrush"); if (rush.dataset.pic) out.push(rush.animate([{ opacity: 0 }, { offset: .45, opacity: 0 }, { offset: .8, opacity: .9 }, { opacity: .95 }], { duration: 340, fill: "forwards", easing: "linear" }));
      s.querySelectorAll(".bc").forEach((c, i) => out.push(c.animate([{ rotate: "0deg" }, { offset: .4, rotate: "0deg" }, { rotate: `${(i % 2 ? -1 : 1) * 2.6}deg` }], { duration: 340, fill: "forwards", easing: "ease-in" })));
      return out;
    }
    const pictures = () => ["stall_" + stallShape(), "sign", "hook", "price", "loop", "paper", "stamp", "ring", "arrow", ...(window.MOBILE ? [] : ["stall_mb"]), ...Object.values(FRAME).map(f => "frame_" + f), ...BUYS.flatMap(o => [o.art, o.logo]).map(n => `assets/menu/${n}.webp`)];
    return { dress, fit, open, leave, stampOn, pictures, figures };
  })();

  /* ---------- the replay card and the error card: one gift tag ---------- */
  const flat = () => innerHeight < 560 && innerWidth > innerHeight * 1.15;
  function tagFit(card) {
    const f = flat(); card.classList.toggle("flat", f); const n = f ? "tag_l" : "tag";
    if (card.classList.contains("err")) { card.style.setProperty("--tag", pic(n)); if (f) card.style.backgroundImage = pic(n); else card.style.backgroundImage = ""; card.dataset.pic = ""; } else paint(card, n);
    card.style.setProperty("--rpk", "1");
    const inn = card.querySelector(".gin"); inn.style.zoom = "";
    if (inn.scrollHeight > inn.clientHeight + 1) inn.style.zoom = (inn.clientHeight / inn.scrollHeight * .985).toFixed(3);   // long words in another language: smaller, never cut
    card.style.setProperty("--rpk", Math.min(1.12, (innerHeight - 8) / card.offsetHeight, (innerWidth - 8) / card.offsetWidth).toFixed(4));
    card.classList.toggle("noink", ![...card.querySelectorAll("h3, .ibtn, .rptag")].every(e => inked(e.textContent)));
  }
  function tagIn(card, focus) {   // flicked onto the screen by its string, it swings and hangs still; shown once its picture is in (1.2 s at most)
    const f = flat(), n = f ? "tag_l" : "tag"; card.style.visibility = "hidden";
    const probe = new Image(); probe.onerror = () => card.classList.add("nopic"); probe.src = ART + n + ".webp";   // no picture (the line is down): plain card
    Promise.race([decoded(n), wait(1200)]).then(() => {
      card.style.visibility = ""; if (focus) focus.focus({ preventScroll: true });
      snd("ui_tag", null);
      if (calm || !card.animate) return;
      card.animate([{ transform: f ? "translateX(-110vw) rotate(4deg)" : "translateY(-110vh) rotate(-4deg)", easing: "cubic-bezier(.2,.7,.3,1)" }, { offset: .4, transform: f ? "translateX(1.2vw) rotate(-2.2deg)" : "translateY(1.6vh) rotate(2.4deg)", easing: "ease-in-out" },
        { offset: .62, transform: `rotate(${f ? 1.2 : -1.4}deg)`, easing: "ease-in-out" }, { offset: .82, transform: `rotate(${f ? -.5 : .6}deg)`, easing: "ease-in-out" }, { transform: "none" }], { duration: 720, fill: "backwards" });
    });
  }
  addEventListener("resize", () => document.querySelectorAll(".infowrap:not([hidden]) .gtag").forEach(tagFit));

  // showMenu's exits for these two (index.html): the animations, or none
  const leave = el => el.id === "infoWrap" ? Book.leave() : el.id === "bonusWrap" ? Stall.leave() : [];
  // once the game is up and quiet: this window's pictures decoded, so the first press opens on finished art
  const warm = () => { const list = [...Book.pictures(), ...Stall.pictures()]; list.reduce((p, n) => p.then(() => decoded(n)).then(() => wait(40)), Promise.resolve()).then(() => { if (!window.MOBILE && readInfo && !document.querySelector(".infowrap:not([hidden])") && !state.playing) Book.prepare(readInfo()); }); };
  return { pics, soon, inked, leave, wireInfo, Book, Stall, FRAME, tagFit, tagIn, warm };
})();

/* ---------- the bonus stall's posters: what each costs and does ----------
   BUYS (index.html) is what is for sale. High-cost modes are never one click: opening the stall, picking a poster and
   CONFIRM are three deliberate actions, with the exact charge on its tag for the last two. */
let bshopArmed = null, bshopArmT = 0, bshopBusy = false, bshopDrawn = 0;   // bshopDrawn: its pictures 1 on their way, 2 in
function bshopCard(o) {
  const card = document.createElement("div"), f = Panels.FRAME[o.mode] || "red";
  card.className = `bc ${o.wide ? "wide" : "tall"}${/copper|iron/.test(f) ? " caps" : ""}`;
  card.dataset.mode = o.mode;
  card.style.setProperty("--frame", `url("assets/panels/frame_${f}.webp")`);
  const art = `<div class="bcview"><img class="bcart" src="assets/menu/${o.art}.webp" alt="" draggable="false"></div>`, btn = `<button type="button" class="bcbtn ibtn${o.btn === "Activate" ? " brass" : ""}"></button>`,
    logo = `<img class="bclogo" src="assets/menu/${o.logo}.webp" alt="${T(o.title)}" draggable="false">`, words = `<p class="bcdesc"></p>`;
  card.innerHTML = `<div class="bcin"><div class="bcpaper">${o.wide ? `${art}<div class="bcwords">${logo}${words}</div>${btn}` : `${art}${logo}${words}${btn}`}</div><b class="bcon">${T("ON")}</b><i class="bcstamp" aria-hidden="true"></i><div class="bcprice"><b></b><small></small></div></div>`;
  card.querySelector(".bcdesc").textContent = T(o.desc);
  card.querySelector(".bcbtn").addEventListener("click", () => bshopGet(o, card));
  return card;
}
function bshopGet(o, card = null) {
  if (bshopBusy) return;
  if (state.active === o.mode) {   // the mode that is on: its poster turns it off, no confirmation needed
    setActive(null); sfx("toggle", .9); paintBonus(); return;
  }
  if (bshopArmed !== o.mode) {   // the first press asks; the second, within a few seconds, buys
    bshopArmed = o.mode;
    clearTimeout(bshopArmT);
    bshopArmT = setTimeout(() => { bshopArmed = null; paintBonus(); }, 4000);
    sfx("bet", 1.1); if (window.SoundWorld) SoundWorld.cue("ui_tag");
    paintBonus();
    return;
  }
  bshopArmed = null; clearTimeout(bshopArmT);
  sfx("buyConfirm");
  const go = () => {
    bshopBusy = false;
    closeBonus();
    if (ACTIVATE_MODES.includes(o.mode)) setActive(o.mode);   // on from now: this spin, and every one after it
    playRound(o.mode);
  };
  if (!card || REDUCED_MOTION || window.MOBILE || !card.animate) { go(); return; }
  bshopBusy = true;   // the poster is stamped, then the stall goes and the round starts
  Panels.Stall.stampOn(card).then(clean => { go(); setTimeout(clean, 700); });   // (the poster is clean again next time)
}
function paintBonus() {
  const wrap = document.getElementById("bonusWrap");
  if (!wrap || wrap.hidden) return;
  const live = BUYS.filter(o => MODE_COST[o.mode] > 0);
  for (const [id, wide] of [["bshopWide", true], ["bshopTall", false]]) {
    const row = $(id), mine = live.filter(o => !!o.wide === wide);
    if (row.dataset.modes !== mine.map(o => o.mode).join()) {
      row.replaceChildren(...mine.map(bshopCard));
      row.dataset.modes = mine.map(o => o.mode).join();
    }
    row.hidden = !mine.length;
  }
  for (const card of document.querySelectorAll("#bonusWrap .bc")) {
    const o = BUYS.find(x => x.mode === card.dataset.mode), cost = MODE_COST[o.mode], price = cost * bet();
    const over = price > state.balance, btn = card.querySelector(".bcbtn"), armed = bshopArmed === o.mode, capped = !modeOpen(o.mode);
    card.querySelector(".bcprice b").textContent = fmt(price);
    card.querySelector(".bcprice small").textContent = T(`${fmtMult(cost)}x bet`);
    const on = state.active === o.mode;
    card.classList.toggle("armed", armed);
    card.classList.toggle("on", on);
    card.classList.toggle("out", !on && (over || capped));
    btn.classList.toggle("go", armed && !over && !capped);
    btn.classList.toggle("plain", on); btn.classList.toggle("brass", !on && o.btn === "Activate");
    btn.textContent = on ? T("Turn off") : capped ? T("Lower the bet") : over ? T("Low balance") : armed ? T("Confirm") : T(o.btn);
    btn.disabled = !on && (over || capped);
    btn.setAttribute("aria-label", `${btn.textContent}: ${T(o.title)}, ${fmt(price)}`);
  }
  $("bshopBal").textContent = fmtBal(state.balance);
  $("bonusBetVal").textContent = fmt(bet());
  $("bonusBetUp").disabled = state.betIdx >= state.bets.length - 1;
  $("bonusBetDown").disabled = state.betIdx <= 0;
  Panels.Stall.figures();
}
function closeBonus() {
  if (music.want === "menu") musicTo("base", 1.2);   // the base game's loop picks up where it left off
  if (!$("bonusWrap").hidden) sfx("menuClose");
  showMenu($("bonusWrap"), false);
  $("bonusBtn").classList.remove("open");
}
function openBonus() {
  if (REPLAY || !RGS.state.authenticated || state.playing) return;
  const wrap = $("bonusWrap");
  if (!wrap.hidden) { closeBonus(); return; }   // the same button closes it
  if (bshopDrawn < 2) {   // the first time: its pictures decoded, so it never hangs empty frames (on a bad line the key stays lit until they are)
    if (!bshopDrawn) { bshopDrawn = 1; $("bonusBtn").classList.add("open"); Panels.soon(Panels.Stall.pictures(), 5000).then(() => { bshopDrawn = 2; $("bonusBtn").classList.remove("open"); openBonus(); }); }
    return;
  }
  closeBars();   // the stall covers the bar: the volume bars go with it
  showMenu(wrap, true);
  $("bonusBtn").classList.add("open");
  musicTo("menu", .8);
  bshopArmed = null;
  Panels.Stall.dress(); paintBonus(); Panels.Stall.fit(); Panels.Stall.open();
  $("bonusClose").focus({ preventScroll: true });
}
function wireBonus() {
  const wrap = $("bonusWrap"), step = d => { state.betIdx = Math.max(0, Math.min(state.betIdx + d, state.bets.length - 1)); sfx("bet", d > 0 ? 1.22 : .8); refreshBet(); };
  addEventListener("resize", () => Panels.Stall.fit());
  $("bonusClose").addEventListener("click", () => closeBonus());
  $("bonusBetUp").addEventListener("click", () => step(1));
  $("bonusBetDown").addEventListener("click", () => step(-1));
  wrap.addEventListener("click", e => { if (e.target === wrap) closeBonus(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !wrap.hidden) closeBonus(); });
}
