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

## Santa

| Cue | What it is | Takes | Length ms | Peak ms | Level in game, LUFS |
|---|---|---|---|---|---|
| `santa_draw` | A draw on the cigar: air through it, the tobacco crackling as it glows (1.1 s) | 3 | 1131 | 217-764 | -36 |
| `santa_exhale` | The smoke let out: air only (1.3 s) | 2 | 1192-1341 | 98-187 | -36 |
| `santa_lighter` | His lighter: the lid, the wheel twice, the flame (lid 0, wheel .16 and .30, flame .36 s) | 2 | 503-723 | 6 | -33 |
| `santa_ember` | The ember flicked: a fizz flying off (.6 s) | 2 | 551-585 | 10-96 | -35 |
| `santa_catch` | It catches: a quick soft fwoomp | 3 | 133-552 | 5-36 | -31 |
| `santa_string` | A string or rope yanked: the zip, and it snaps tight | 3 | 473-566 | 16-51 | -31 |
| `santa_chain` | The gold leash tugged taut | 3 | 410-467 | 6-99 | -31 |
| `santa_whip` | The chain cracked like a whip: the links swing, then the crack .4 s in | 3 | 648-871 | 378-397 | -27 |
| `santa_shake` | Snow shaken off the coat: heavy flaps, snow pattering down | 3 | 1458-1713 | 20-800 | -32 |
| `santa_watch_open` | The watch lid clicked open | 2 | 67-97 | 5 | -36 |
| `santa_watch_shut` | The watch lid snapped shut | 2 | 72-92 | 4 | -34 |
| `santa_knuckles` | Knuckles cracked: four pops in half a second | 3 | 388-425 | 4 | -33 |
| `santa_belly` | The belly patted twice, hollow (.24 s apart) | 2 | 486-496 | 9-19 | -32 |
| `santa_laugh` | What a belly laugh moves, without a voice: five heaves, the belly, the coat and the gold chains bouncing (.21 s apart) | 2 | 1054 | 12 | -31 |
| `santa_coin` | A coin off the thumb, its ring beating as it spins | 4 | 437-590 | 5 | -33 |
| `santa_rain` | Handfuls of gold thrown up and raining down (2 s) | 3 | 2000-2043 | 113-296 | -29 |
| `santa_shovel` | A shovel into the gold and out, coins sliding off | 3 | 1711-1853 | 7-766 | -30 |

## Brutus

| Cue | What it is | Takes | Length ms | Peak ms | Level in game, LUFS |
|---|---|---|---|---|---|
| `brutus_growl` | A growl low in the throat (1.4 s) | 3 | 1370-1480 | 136-655 | -30 |
| `brutus_snort` | One wet angry snort | 4 | 580-723 | 120-229 | -31 |
| `brutus_bite` | The jaws snap shut and wood splinters | 3 | 763-860 | 6 | -28 |
| `brutus_pull` | Straining on the leash: hooves scraping, the chain creaking tight (1.4 s) | 3 | 1139-1366 | 143-885 | -31 |
| `brutus_shake` | His head shaken hard: lips and fur flapping, the collar bell (1 s) | 2 | 1063-1070 | 170 | -31 |
| `brutus_bellow` | A rutting bellow (1.3-1.9 s) | 2 | 1228-1851 | 229-1145 | -27 |
| `brutus_hoof` | One hard stomp on frozen ground | 4 | 257-331 | 12-37 | -30 |

## The yard

| Cue | What it is | Takes | Length ms | Peak ms | Level in game, LUFS |
|---|---|---|---|---|---|
| `env_gust` | A gust through the yard, coming and going (2.8 s) | 2 | 2646-2700 | 903-1163 | -39 |
| `env_bush` | A snowy bush brushed: needles, a little snow sifting down | 4 | 600-772 | 124-461 | -40 |
| `env_clump` | A clump of snow dropping into snow | 3 | 468-575 | 5-32 | -38 |
| `env_lantern` | The lantern swinging on its hook: one thin squeak | 3 | 362-452 | 110-255 | -42 |
| `env_awning` | A stall awning flapping once | 4 | 180-374 | 4-20 | -38 |

## Menus and books

| Cue | What it is | Takes | Length ms | Peak ms | Level in game, LUFS |
|---|---|---|---|---|---|
| `ui_page` | A stiff page turned | 3 | 526-769 | 140-550 | -35 |
| `ui_book_open` | The big book opened: leather creaking, the pages falling open (.42 s in) | 2 | 836-896 | 419 | -33 |
| `ui_book_shut` | The book clapped shut | 2 | 396-419 | 7-28 | -32 |
| `ui_poster` | A poster picked off its nail: a quick rip and a flutter | 2 | 617-698 | 168-493 | -34 |
| `ui_tag` | A gift tag flicked | 3 | 105-140 | 2 | -37 |
