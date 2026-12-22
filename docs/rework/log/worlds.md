# Worlds: takes, scores, verdicts

Score 0-2 each on: reads at game size · fits the inked world · weight and timing · belongs to this moment · no AI tell (max 10).

## 1. The world contract (`frontend/world.js`)
- `data-world` on `<html>`; `world:will` / `world:cover` / `world:did` on `document` (detail `{from, to, instant, wait}`), always in
  that order. `detail.wait(promise)` in `will` holds a transition's cover for your decoding (1.2 s at most).
- Driven from `Scene.to` (cover), `enterBonus` (will), `bonusIntro` (did), `freeSpinEnd` (will, did); `World.to(name, {instant})` for QA.
