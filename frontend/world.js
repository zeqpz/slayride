// world.js - which world the game is in, and the one place that says so (docs/rework/BRIEF.md section 4).
//
//   <html data-world="base|snowed|naughty|stash|nog">
//   document events (detail: { from, to, instant })
//     world:will   a change is coming: start loading and decoding the new world's pictures
//     world:cover  the screen is covered (or the change is instant): swap your look NOW. data-world is already the new one
//     world:did    the new world stands clear and settled: the old one's pictures may be let go
//   Every change sends all three, in that order, and never two worlds at once: a new will before the last did closes the
//   last one first. A listener may use evt.detail.wait(promise) in world:will: a transition holds its cover for it (at most
//   WAIT ms), so nothing is swapped in half decoded.
//
//   World.now                         the world on screen
//   World.of(kind)                    the world of a scene or a bonus: premium/zombie -> snowed, midnight -> naughty,
//                                     fillup/stash -> stash, nitro -> nog, anything else base
//   World.to(world, { instant })      go there (QA, and the NOG BOMB switch): instant swaps at once, else its transition plays
//   World.will / cover / did          for the game's own code paths (Scene.to, bonusIntro, bonusOver)
// Everybody else reads it; only the game's scene code writes it.
(function () {
  "use strict";
  const WAIT = 1200;
  const KIND = { premium: "snowed", zombie: "snowed", snowed: "snowed", midnight: "naughty", naughty: "naughty",
                 fillup: "stash", stash: "stash", nitro: "nog", nog: "nog" };
  const SCENE = { base: "normal", snowed: "zombie", naughty: "midnight", stash: "stash", nog: "nitro" };
  const root = document.documentElement;
  let now = "base", next = null, covered = false, waits = [];
  root.dataset.world = now;
  const of = kind => KIND[kind] || "base";
  const send = (type, from, to, instant, wait) => document.dispatchEvent(new CustomEvent("world:" + type, { detail: { from, to, instant: !!instant, wait: wait || (() => {}) } }));
  let from = "base";

  // a change to this world is coming; resolves when everybody's pictures are ready (or after WAIT)
  function will(to, instant) {
    if (next === to || (next === null && now === to)) return ready();
    if (next !== null) { if (!covered) { next = null; if (now === to) { send("did", now, now, true); return ready(); } } else did(); }
    from = now; next = to; covered = false; waits = [];
    send("will", from, to, instant, p => { if (p && p.then) waits.push(p.catch(() => {})); });
    return ready();
  }
  const ready = (ms = WAIT) => waits.length ? Promise.race([Promise.all(waits), new Promise(r => setTimeout(r, ms))]) : Promise.resolve();
  function cover(to, instant) {
    if (next === null && now === to) return;
    if (next !== to) will(to, instant);
    if (covered) return;
    covered = true; now = to;
    root.dataset.world = to;
    send("cover", from, to, instant);
  }
  function did() {
    if (next === null || !covered) return;
    const to = next;
    next = null; covered = false; waits = [];
    send("did", from, to);
  }
  // go to a world with everything that belongs to it (Scene: the scenery, the sky, the characters' light)
  async function to(world, { instant = false } = {}) {
    if (!SCENE[world]) throw new Error("no such world: " + world);
    if (world === now && next === null) return;
    if (instant) { will(world, true); await Scene.to(SCENE[world], true); cover(world, true); did(); return; }
    await Scene.to(SCENE[world]);
  }
  window.World = { get now() { return now; }, get next() { return next; }, of, to, will, cover, did, ready };
})();
