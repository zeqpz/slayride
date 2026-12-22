// loader.js - what comes down the line, and in which order.
//
//   1  FIRST   what the opening screens and the board at rest show; the loading bar counts it, and the features screen waits
//              for it (preloadAll in index.html: pictures, the symbols' landings, the scene, Santa's first drawings, fonts)
//   2  PLAY    what the first rounds can ask for: the hit clips, the numerals, Santa's other drawings, the big wins. Starts as
//              the features screen comes up (Load.open), so it arrives while the cards are being read
//   3  REST    the ledger, the bonus menu, the four worlds: one at a time, behind everything else
// Whatever is asked for before its turn is simply fetched then: the queue never holds anything back from a screen that needs it.
//
//   Load.still          Promise: the ident's letters lie still. Whoever sets up a graphics context waits for it - that work
//                       stalls the browser's one graphics thread, and with it every animation on screen
//   Load.open           Promise: the features screen is up (or a replay's card);  Load.go() opens it
//   Load.gpu(fn, slack) fn once it does, one such job at a time, a frame apart (slack: only when nobody else is waiting)
//   Load.blob(url)      Promise<Blob>, asked for once: a caller that comes later takes the answer already on its way
//   Load.later(rank, what)   what: a url (into the browser's cache), [urls], or a function giving a promise; lower ranks first
//   Load.drawn(selector, url)   a stylesheet's rule shows that picture right now;   Load.weigh(url) -> KB, for the bar
(function () {
  "use strict";
  const MOB = !!window.MOBILE;
  let go;
  const open = new Promise(r => { go = r; });
  const still = window.Ident ? Ident.still : Promise.resolve();

  const first = [], slack = []; let on = false;
  function turn() {
    if (on) return; const j = first.shift() || slack.shift(); if (!j) return;
    on = true; Promise.resolve().then(j.fn).then(j.res, j.rej).then(() => setTimeout(() => { on = false; turn(); }, 24));
  }
  const gpu = (fn, whenFree = false) => new Promise((res, rej) => { (whenFree ? slack : first).push({ fn, res, rej }); still.then(turn); });

  const asked = new Map();
  const ask = (url, o) => fetch(url, o).then(r => r.ok ? r.blob() : Promise.reject(new Error(url + " -> HTTP " + r.status)));
  // the first asker starts it, the next one takes it (and it is let go: the bytes are kept by whoever uses them)
  function blob(url, o) {
    const p = asked.get(url);
    if (p) { asked.delete(url); return p.catch(() => ask(url, o)); }
    return ask(url, o);
  }
  const early = url => { if (!asked.has(url)) { const p = ask(url); p.catch(() => {}); asked.set(url, p); } };

  // ---- the queue: a few at a time, the lowest rank first; it waits while a round is being played (never while one waits for it)
  const jobs = [], LINES = MOB ? 2 : 4;
  let busy = 0, begun = false, wake = 0;
  const playing = () => typeof state !== "undefined" && state.playing;
  function pump() {
    clearTimeout(wake); wake = 0;
    while (begun && busy < LINES && jobs.length) {
      const j = jobs[0];
      if (j.rank >= 5 && (busy || playing())) { if (!busy) wake = setTimeout(pump, 700); return; }   // (the rest: alone, and not during a round)
      jobs.shift(); busy++;
      Promise.resolve().then(() => typeof j.what === "function" ? j.what() : fetch(j.what, { priority: "low" }).then(r => r.blob())).catch(() => {}).then(() => { busy--; pump(); });
    }
  }
  function later(rank, what) {
    for (const w of [].concat(what)) { const j = { rank, what: w }; let i = jobs.length; while (i && jobs[i - 1].rank > rank) i--; jobs.splice(i, 0, j); }
    pump();
  }
  open.then(() => { begun = true; pump(); });

  // ---- which of the stylesheet's pictures are on show right now: the rules whose selector finds an element that really takes its
  // picture from them (a rule the phone's own rule overrides, a hover, a panel that is not open: not now)
  const bare = s => s.replace(/::?(before|after|hover|active|focus(-visible|-within)?|disabled|-(webkit|moz)-[\w-]+)/g, "").trim();
  function drawn(sel, rel) {
    for (const one of sel.split(/,(?![^(]*\))/)) {
      const ps = (one.match(/::?(before|after)/) || [])[1], q = bare(one);
      let els; try { els = q && !/:(hover|active|focus)/.test(one) ? document.querySelectorAll(q) : []; } catch (e) { continue; }
      for (let i = 0, n = 0; i < els.length && n < 8; i++) {
        if (!els[i].getClientRects().length) continue;
        n++; const c = getComputedStyle(els[i], ps ? "::" + ps : null);
        if ((c.backgroundImage + (c.maskImage || c.webkitMaskImage || "") + c.borderImageSource).includes(rel)) return true;
      }
    }
    return false;
  }

  // ---- sizes, so the bar moves with the bytes (tools/slayride/load_sizes.py writes them; a file it does not know counts as 20 KB)
  const KB = /*sizes*/{"board_bg": 31, "bonus_btn": 83, "cards/card_bonus": 108, "cards/card_extreme": 99, "cards/card_sacks": 96, "flat/BS": 67, "flat/DS": 55, "frame_sq": 1007, "frame_sq_lit": 86, "frame_wide": 895, "frame_wide_bulbs": 38, "frame_wide_lit": 157, "jackpot/board": 146, "jackpot/grand": 34, "jackpot/major": 31, "jackpot/mini": 30, "jackpot/minor": 35, "jackpot/plaque_grand": 60, "jackpot/plaque_major": 58, "jackpot/plaque_mini": 63, "jackpot/plaque_minor": 64, "jackpot/q": 47, "logo": 128, "sacks/coin": 33, "sacks/major": 76, "sacks/major_b": 224, "sacks/major_s": 221, "sacks/max": 72, "sacks/max_b": 208, "sacks/max_s": 206, "sacks/mini": 68, "sacks/mini_b": 198, "sacks/mini_s": 198, "sacks/minor": 77, "sacks/minor_b": 249, "sacks/minor_s": 223, "sacks/pick": 107, "scene/base/plate": 404, "scene/base/plate_m": 189, "scene/base/plate_p": 209, "scene/base/plate_s": 200, "world/base/frame_sq_mby": 40, "world/base/frame_wide_mby": 42, "world/base/tiles_sq": 95, "world/base/tiles_wide": 119, "world/flames": 89, "world/x/snow_body": 325, "world/x/snow_body_m": 166, "world/x/snow_field": 67, "world/x/snow_lead": 145, "world/x/snow_lead_m": 59, "world/x/snow_trail": 147, "world/x/snow_trail_m": 59, "world/x/snow_wisps": 157}/*end*/;
  const weigh = url => KB[url.replace(/^.*?assets\//, "").replace(/\.webp$/, "")] || 20;

  window.Load = { still, open, go, gpu, blob, early, later, drawn, weigh, get left() { return jobs.length + busy; } };
})();
