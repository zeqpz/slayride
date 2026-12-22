// Power Outage: the bar's three figures always fit their slots (owner pass 4, 2026-11-18: "the win amount overlaps
// the balance ... the sizing always stays the same, the win always stays within the bars, and the size decreases when
// the amount goes up").
//
// The bar's columns are fixed in the stylesheet (BALANCE | WIN | BET: the WIN slot one set width between its
// dividers, the other two sharing the rest), so nothing moves or grows whatever the figures are. This sets each
// figure's size: at its own size while it fits, stepped down just enough to fit when it doesn't (never under 38%).
// A figure is only measured again when its number of characters changes or the bar is resized - a win counting up
// keeps its length for many frames (the digits are tabular), so a count costs no layout.
(function () {
  "use strict";
  const ids = ["balance", "roundWin", "betVal"];
  const els = ids.map(id => document.getElementById(id)).filter(Boolean);
  const bar = document.querySelector(".hudbar");
  if (!els.length || !bar) return;
  const key = new Map();
  let barW = bar.clientWidth;                                 // (kept by the observer: asking for it at every step of a count laid the page out again)
  const slotWidth = el => {
    const slot = el.closest(".hudstat");
    if (!slot) return 0;
    const cs = getComputedStyle(slot);
    return slot.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  };
  const fitOne = (el, force) => {
    const k = el.textContent.length + "|" + barW;
    if (!force && key.get(el) === k) return;
    key.set(el, k);
    el.style.fontSize = "";                                   // back to the stylesheet's size, then measure
    // the WIN keeps room for its 1.1 pop, the balance and the bet for their 1.05 one (High Peaks, 2026-11-19: a long
    // balance's pop ran out of its column and was cut off)
    const avail = slotWidth(el) * (el.id === "roundWin" ? .9 : .94);
    const w = el.scrollWidth;
    if (avail > 8 && w > avail) {
      const base = parseFloat(getComputedStyle(el).fontSize);
      el.style.fontSize = Math.max(base * .38, Math.floor(base * avail / w * 10) / 10) + "px";
    }
  };
  const fitAll = force => els.forEach(el => fitOne(el, force));
  const mo = new MutationObserver(recs => { for (const r of recs) { const el = r.target.nodeType === 3 ? r.target.parentElement : r.target; const v = el && el.closest && el.closest("#balance, #roundWin, #betVal"); if (v) fitOne(v); } });
  els.forEach(el => mo.observe(el, { childList: true, characterData: true, subtree: true }));
  new ResizeObserver(() => { barW = bar.clientWidth; fitAll(true); }).observe(bar);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => fitAll(true));
  fitAll(true);
  window.__hudfit = () => fitAll(true);                       // (QA)

  // The bonus emblem is never under the bar. It sits in the corner beside the bar; on a window narrow enough for
  // the bar to reach it (the bar's dark buttons then lay over it like a black box round it) it moves up onto the
  // bar's left shoulder (.up), and a size smaller there if the frame's corner is in the way (.sm).
  const bonus = document.getElementById("bonusBtn"), hudframe = document.querySelector(".hudframe"), board = document.getElementById("board");
  if (bonus && hudframe) {
    const hits = (a, b, pad) => a.left < b.right - pad && a.right > b.left + pad && a.top < b.bottom - pad && a.bottom > b.top + pad;
    const frameSolid = () => {                                // the frame round the board
      if (!board) return null;
      // (Slay Ride, 2026-12-17) the wood frame's picture IS the board's box (install_wood_frames.py: nothing of it
      // reaches outside), so the box is the frame; the margins kept from High Peaks' frame (7-11 % past the box) took
      // the emblem's own corner under the bar for frame on an upright phone and pushed it up onto the frame's holly
      const r = board.getBoundingClientRect();
      return { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
    };
    const clear = () => {
      const b = bonus.getBoundingClientRect(), f = frameSolid();
      return b.width > 4 && !hits(b, hudframe.getBoundingClientRect(), 3) && !(f && hits(b, f, 3)) && b.left >= -2 && b.top >= -2;
    };
    let queued = false;
    const place = () => {
      queued = false;
      for (const cls of [[], ["up"], ["up", "sm"], ["sm"], ["xs"], ["up", "xs"]]) {   // (High Peaks: .xs for its wider frame)
        bonus.classList.remove("up", "sm", "xs");
        bonus.classList.add(...cls);
        if (clear()) return;
      }
      bonus.classList.remove("up", "sm", "xs");               // nowhere is clear (a tiny window): where it always was
    };
    const ask = () => { if (!queued) { queued = true; requestAnimationFrame(place); } };
    new ResizeObserver(ask).observe(hudframe);
    if (board) new ResizeObserver(ask).observe(board);
    addEventListener("resize", ask);
    new MutationObserver(ask).observe(document.documentElement, { attributes: true, attributeFilter: ["style"] });   // --fit, --hs
    // (2026-12-17) a screen changing (the features screen going, a bonus coming in) drops the board in on a transform,
    // which no observer sees: measured mid-drop, the board's box lay over the emblem's corner and it went up onto the
    // frame for good. Look again once the drop has landed.
    let again = 0;
    new MutationObserver(() => { ask(); clearTimeout(again); again = setTimeout(() => { ask(); again = setTimeout(ask, 1500); }, 1200); })
      .observe(document.body, { attributes: true, attributeFilter: ["class"] });
    ask();
  }
})();
