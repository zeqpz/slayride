# Sound: what was tried, what was kept, why (rework 2026-12-22)

Nobody listened to anything here. Every pick is by measurement: loudness, brightness, energy over 12 kHz, attack, key and tempo
readout, loop seam, speech score, and how alike two sounds' mel pictures are. What still needs a human ear is at the end.

## 1. Audit (tables: sound_audit.md; `tools/slayride/sfx/audit.py`, `tools/slayride/qa/soundtap.py`)

A base win (book 28457) recorded off the effects bus: in the busiest second, as the seven columns land, 37 % of the energy was under
150 Hz and 36 % in 150-500 Hz, 6 % over 2 kHz; 17 sounds at once. Real problems, and what was done:

| Problem | Evidence | Fix |
|---|---|---|
| The landings were one dull thud: a bottle, a jar, a mug, a stocking, snow and the hoof all alike | likeness .84-.96 between most of them, brightness 240-990 Hz, nothing over 12 kHz (-68 to -83 dB) - each had been low-passed at 4-7 kHz | Nine landings remade from 36 new takes, each asked for the bright part of its material, the boom filtered out of them (the hoof keeps the only low end), their own partials for glass, coin, mug and wood, and the octave the generator cannot make (its takes stop at 12 kHz) put back from the sound's own 5-11 kHz |
| The hoof under every column (`reelStop`) was as alike the bottle as its own takes | .96 | Its boxy 260 Hz down 5 dB, its knock at 1.9 kHz up 5 dB |
| Each column also played `bet` at half speed: a second thud on the first | 7 copies at 1.77 s | Half as loud |
| `bongRip` read as a hum | centroid 337 Hz, .77 alike the fireplace loop | 230 Hz down, bubbles and the draw's hiss over it: 825 Hz, .58 |
| `landBaggie` loaded, played by nothing | no call | Deleted, files and all |

Kept as they are: every other cue. Nothing was too loud (loudest 50 ms of 2-5 kHz: -26 dBFS). The jackpot ticks look unused in
the table because the code builds their names.

Takes: variant A (the raw hit, a 120 Hz high-pass) against B (each material's own high-pass and partials). B kept: on A card, mug and
snow stayed .85-.91 alike. Then card, fur, mug and snow once more (the card's high-pass to 1.3 kHz, the fur closed to 2.6 kHz with a soft
start): the worst pair among the landings went from .96 to .84.

