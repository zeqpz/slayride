# Slay Ride - art bible

Skeleton written at Stage 3 (Outline); completed in Stage 6 (Design). References: `art/moodboard/` (owner, style only).

## 1. Palette
Pine green #1E6B4A, sky red #D7263D, deep red #7A0F1E, ice blue #7FD3FF, snow cream #FFF4E0, gold #F2B705 (win accent),
ink #121014, neon violet #8E44FF (XFS / Wild accent). Final hex values and roles: `art/style_lock/palette.json` (6a).

## 2. Light
One key light, upper left 35 deg, warm 2700 K; cold blue fill from the right; red sky rim. From `art/scene_map.yaml`.

## 3. Line
Heavy black ink, varied weight (thick silhouettes, thin hatching inside), at 512 px masters ~6-8 px outer line.
Grit: hatching, stipple, drips, small ink splats. Never a clean vector line.

## 4. Shape language per tier
Lows: letters, chunky and readable, one lettering style each. Highs: objects with attitude, tilted, overlapping their tile.
Scatters: round tokens with big FS / XFS letters. Feature: characters (snowman), loud silhouettes.

## 5. Materials
Fur (Santa's trim, the green fur letters): clumped strokes. Ice: faceted, white crack lines. Snow: cream with blue
shadow notes, heavy rounded caps and drips. Glass: two hard highlights. Gold: flat yellow + orange shadow + white glint.

## 6. Typography
Display: four generated letterings (fur, ice block, snow-cap drip, doodle winter) as image glyphs. UI/HUD: the plain
bundled face (Fredoka, OFL, already in the game). No system fonts.

## 7. Do / don't
Do: ink, grit, saturated reds and greens, attitude. Don't: stock gradients, emoji, glow-border cliches, clean flat
vector cartoon (that is High Peaks), photo-real rendering, third-party characters or marks.

## 8. Characters
Santa: huge, wide, buff; round gold-tinted shades, gold chains with a cross-free medallion, rings, fur-trimmed red coat
open over a striped shirt, cigar, tattoo NAUGHTY on the forearm, black boots. Brutus: brown reindeer, mean scowl,
bloodshot eyes, green-tinted crooked antlers, spiked collar on a chain Santa holds. Snowman: lumpy, mean, jagged
coal-teeth scowl, carrot nose, bowler hat with a red band, green scarf, stick arms, a red electric guitar.
Turnarounds and expressions: Stage 6.

## 9. Technical limits
Masters: symbols 512 (1024 high/scatter/feature), backgrounds 3840x2160 + 2160x3840. Transparent output keyed from flat
magenta when the model gives opaque. Budgets: `contracts/budgets.json`.
