// frameloop.js - one clock for everything the page draws.
//
// Fifteen loops each asked for the next animation frame: on a 120-165 Hz screen that is up to 165 rounds a second of style, layout
// and paint bookkeeping for pictures that change 60 times. Here every requestAnimationFrame is answered from one real one, on
// every second or third refresh of a fast screen - the same refreshes for all of them, evenly spaced, about 60 a second - and on
// every refresh of a 60, 75 or 90 Hz one. What moves by itself (CSS and Web Animations) still runs at the screen's full rate.
//
//   requestAnimationFrame(cb)   as ever (cancelAnimationFrame too)
//   FrameLoop.raf(cb, wait)     the first of these frames at least `wait` ms from now
(function () {
  "use strict";
  const ask = window.requestAnimationFrame.bind(window), WANT = 63;
  let jobs = new Map(), n = 0, on = 0, last = -1e9, tick = -1e9, period = 1000 / 60;
  const seen = []; let longer = 0;                                         // the last gaps between refreshes: the screen's own rate is their short end
  const every = () => Math.max(1, Math.round(1000 / period / WANT));
  function frame(ts) {
    on = 0;
    const d = ts - tick; tick = ts;
    if (d > 2 && d < 60) {
      seen.push(d);
      if (seen.length >= 40) {                                            // (a busy page misses refreshes too: only when four looks in a row say so is the screen a slower one)
        seen.sort((a, b) => a - b); const p = Math.max(4, Math.min(17, seen[4])); seen.length = 0;
        if (p < period * 1.2) { period = p; longer = 0; } else if (++longer >= 4) { period = p; longer = 0; }
      }
    }
    const gap = every() * period;
    if (ts - last < gap - period * .5) { next(); return; }
    last = ts;
    const now = performance.now(), run = jobs; jobs = new Map();
    for (const [id, j] of run) { if (j.due > now) { jobs.set(id, j); continue; } if (j.off) continue; live = run; try { j.cb(ts); } catch (e) { (window.reportError || console.error)(e); } }
    live = null; if (jobs.size) next();
  }
  let live = null;
  const next = () => { if (!on) on = ask(frame); };
  function raf(cb, wait = 0) { const id = ++n; jobs.set(id, { cb, due: wait > 0 ? performance.now() + wait - every() * period / 2 : 0, off: false }); next(); return id; }
  function cancel(id) { jobs.delete(id); if (live && live.has(id)) live.get(id).off = true; }
  window.requestAnimationFrame = cb => raf(cb); window.cancelAnimationFrame = cancel;
  window.FrameLoop = { raf, cancel, get rate() { return 1000 / (every() * period); } };
})();
