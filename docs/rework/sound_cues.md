# Sound cues for the rework (written by tools/slayride/sfx/packs.py - edit it there)

```js
SoundWorld.cue("tr_naughty_hit");                              // from any file; window.SoundWorld is there before the game script runs
SoundWorld.cue("santa_coin", { vol: .8, rate: 1.1, pan: -.4, delay: 120 });   // vol 0..1.8, rate = speed and pitch, pan -1..1, delay ms
const s = SoundWorld.cue("brutus_growl"); s && s.stop(.2);     // a handle, or null; .stop(seconds of fade)
SoundWorld.duck(.4, 1.5);                                      // the music to 40 % for 1.5 s, then back by itself
```

- A name nobody knows, a pack not in yet, the effects bar at 0, a hidden page: nothing happens, nothing is thrown. The old names
  (`thunder`, `bonusTrigger`, ...) work through `cue` too.
- Takes, small pitch and level differences and the cap on copies are done for you. Call once per moment.
- "Peak" is when the hit lands after the call, in ms. Put the contact frame there, or call that much earlier.
- Worlds: the air, the music and the kit follow `world:will` / `world:cover` / `world:did` by themselves. Do not start music.
- A world's kit is loaded from `world:will` and let go 4 s after the next `world:did`, so its `_exit` still plays as you leave.
  `tr_snow_*`, `env_*`, `ui_*` come a few seconds after the first touch, `santa_*` and `brutus_*` right after them (on phones: at
  the first call).

## A transition

`build` (full at its end) -> `hit` on the frame the thing lands -> `settle` under what is still moving. `exit` as the world leaves.

## Transition kits

| Cue | What it is | Takes | Length ms | Peak ms | Level in game, LUFS |
|---|---|---|---|---|---|
| `tr_snowed_build` | Ice creeping across the frame, denser and closer, a gust rising under it (1.3 s, full at its end) | 2 | 1286 | end | -29 |
| `tr_snowed_hit` | The ice slamming solid and cracking once | 3 | 1061-1162 | 6-54 | -24.5 |
| `tr_snowed_settle` | The ice setting: last ticks and splits, powder sifting down | 2 | 1455-1467 | 114-313 | -33 |
| `tr_snowed_exit` | The ice letting go: icicles snapping off one after another | 2 | 1269-1280 | 17-209 | -27 |
| `tr_snow_build` | Snow coming in fast from everywhere (.8 s, full at its end) | 2 | 793 | end | -30 |
| `tr_snow_hit` | The screen buried: one huge soft whump | 2 | 915 | 13-22 | -26 |
| `tr_snow_exit` | The snow sliding off again, the last clumps falling | 2 | 1417-1546 | 66-518 | -31 |
| `tr_naughty_build` | Chains whipping through iron, faster and closer (1.1 s, full at its end) | 2 | 1091 | end | -28 |
| `tr_naughty_hit` | The iron slamming home, a church bell far down and a fuzz D under it | 3 | 1291 | 13-27 | -24 |
| `tr_naughty_settle` | The chains swinging to rest | 2 | 1576-1606 | 51-183 | -33 |
| `tr_naughty_candles` | Candles catching, one after another (four in .6 s) | 2 | 963 | 14 | -33 |
| `tr_naughty_exit` | The chains let go, crashing down in a heap | 2 | 1345 | 6-37 | -27 |
| `tr_stash_build` | The crate lid creaking open (1.3 s) | 2 | 1282 | 201-1060 | -30 |
| `tr_stash_hit` | The lid banging back, the coins jumping | 3 | 684-727 | 6-27 | -25 |
| `tr_stash_settle` | The gold spilling out over the stone and settling (1.9 s) | 2 | 1779-1803 | 43-131 | -30 |
| `tr_stash_exit` | The lid shut, and the padlock snapped (.42 s later) | 2 | 735-744 | 21-98 | -27 |
| `tr_nog_build` | Barrel hoops hammered on: three clangs, quicker each time (0, .30, .52 s) | 2 | 895-907 | 531-537 | -28 |
| `tr_nog_hit` | The barrel bursting: wood, and a wall of thick nog | 3 | 1160 | 10-35 | -24.5 |
| `tr_nog_settle` | Thick nog pouring down the wood, slowing to drips (2 s) | 2 | 1908-1926 | 214-536 | -31 |
| `tr_nog_fuse` | The fuses catching round the frame: a spit and a fizzing run (1 s) | 2 | 1015 | 14 | -34 |
| `tr_nog_exit` | The nog sucked away down the drain, one last glug | 2 | 1281-1373 | 950-998 | -28 |
