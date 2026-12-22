"""The game's music cues: where each plays, what Lyria is asked for, and how build.py cuts it.

Asked for in B minor or D major, the notes the sound effects are pitched in. Lyria takes the tempo but not always the key:
keep takes for their key; varispeed moves one a semitone or two, and the tempo with it (~6 % a semitone; `bpm` is what the
cue's source in art/music-src actually plays at).

  bars       the loop's length in bars (4/4)
  head       None: the cue is only the loop. A number: the take's opening plays once and the loop
             starts that many seconds in (snapped to the take's beat), cut from wherever after
             loop_from fits best; the opening keeps ringing under it for `tail` seconds (default 2)
  loop_from  seconds into the take before which no loop may start (past its intro)
  semis      the take moved this many semitones by varispeed (build.py turntable): the bpm above is after the move
  steady     no bar of the loop may drop more than 6 dB under the rest (a world's loop always)
  tilt       dB of high shelf from 3 kHz, for a take whose top came back dull
  world      a world's cue: shipped to frontend/assets/sound, loaded only when that world is coming
  game_lufs  how loud the cue should sit in the game (the music bar at 100); sets its MUSIC level
"""

CUES = {
    # Slay Ride's own screens (owner, 2026-12-22: "we need background sounds and music now"). Until then these were still High
    # Peaks' ski-resort reggae. Now: smoked-out Christmas boom-bap for a Santa in gold chains - sleigh bells and a celesta hook over
    # fat, dusty drums - in the same key family as the worlds and the effects (D major / B minor).
    "base": {
        "where": "the base game",
        "bpm": 101.0, "semis": 2, "steady": True, "bars": 24, "head": None, "loop_from": 0, "game_lufs": -18.5,
        "prompt": (
            "Instrumental only, no vocals. Key: D major. Tempo: 90 BPM. A smoky, laid-back boom-bap hip-hop groove for a tough, "
            "gold-chained Santa hanging out in front of his cabin on Christmas Eve at night. 90 BPM, D major, 4/4 with a lazy swing. "
            "A crisp dusty drum break with a fat kick and a snapping snare, real sleigh bells shaken all the way through, a deep round "
            "bass, a simple catchy hook on celesta and tubular bells that comes back again and again, short muted brass stabs, warm "
            "Rhodes chords over Dmaj7 - Bm7 - Gmaj7 - A7, every note inside the D major scale, a little vinyl crackle. An original melody, not a known Christmas carol. "
            "Festive, cool, confident and a little naughty, catchy and easy to listen to for an hour. Bright, clear top end. "
            "Structure: [Groove with the bell hook] -> [Groove with brass] -> [Groove with the bell hook] -> [Groove with Rhodes and "
            "bells]. No intro, no breakdown, no fade-out."),
    },
    "menu": {
        "where": "the bonus buy menu",
        "bpm": 89.8, "semis": 2, "steady": True, "bars": 8, "head": None, "loop_from": 0, "game_lufs": -20.5,
        "prompt": (
            "Instrumental only, no vocals. Key: B minor. Tempo: 90 BPM. A sneaky, playful Christmas-heist groove for choosing a prize at a "
            "crooked market stall in the snow. 90 BPM, B minor, 4/4 with a lazy swing. Plucked pizzicato strings and a tiptoeing upright "
            "bass, finger snaps, soft dusty hip-hop drums, light sleigh bells, a celesta motif like falling snow, a muted trumpet answering "
            "now and then. An original melody, not a known Christmas carol. Curious, sly and pleasant, light and clear. The same smooth "
            "groove from start to finish. No intro, no build-ups, no breakdown, no fade-out."),
    },
    "intro": {
        "where": "the bonus intro screen (waits for a click)",
        "bpm": 102.0, "bars": 8, "head": 6.7, "tail": .6, "loop_from": 10, "game_lufs": -17.5,
        "prompt": (
            "Instrumental only, no vocals. Key: B minor. Tempo: 101 BPM. The announcement of a bonus round in a wicked Christmas slot game. "
            "101 BPM, B minor, 4/4. It opens at once with a huge hit - a tolling church bell, a low brass blast and a crash - then a "
            "fast sleigh-bell and timpani swell, then drops into a heavy, swaggering hip-hop groove: fat drums, deep bass, sleigh bells, a "
            "proud low brass riff and ringing tubular bells, full of anticipation. An original melody, not a known Christmas carol. "
            "Structure: [Huge hit and swell] -> [Heavy groove with the brass riff, steady and repeating]. No breakdown, no fade-out."),
    },
    "total": {
        "where": "the bonus's TOTAL WIN screen (waits for a click)",
        "bpm": 105.0, "bars": 8, "head": 8.6, "tail": 1.2, "loop_from": 15, "game_lufs": -16.5,
        "prompt": (
            "Instrumental only, no vocals. Key: D major. Tempo: 100 BPM. A big, cocky celebration of a huge win on Christmas night. 100 "
            "BPM, D major, 4/4. It opens at once with a bright triumphant hit - a crash, a full brass fanfare, ringing church bells, sleigh "
            "bells and a sparkling glissando - then a joyful, strutting hip-hop funk groove: fat drums and claps, a bouncing bass, bright "
            "horns, gospel organ and sleigh bells over D - Bm7 - Gmaj7 - A with a sweet, triumphant bell melody. An original melody, not a "
            "known Christmas carol. Structure: [Celebration hit and fanfare] -> [Joyful groove, steady and repeating]. No breakdown, "
            "no fade-out."),
    },
    # ---- Slay Ride's worlds (rework, 2026-12-22): each bonus gets a place of its own instead of one shared loop. All asked for in
    # the base music's key family (D major / B minor), so they cross-fade with it and sit with the effects (D major
    # pentatonic). Shipped as assets/sound/music_<cue>.*, loaded only when that world is coming (frontend/soundworld.js).
    "snowed": {
        "where": "SNOWED IN (the frozen world)", "world": True,
        "bpm": 101.3, "tilt": 3, "bars": 16, "head": None, "loop_from": 0, "game_lufs": -18,
        "prompt": (
            "Instrumental only, no vocals. Key: B minor. Tempo: 96 BPM. A lonely, frozen, wide-open western-noir Christmas groove "
            "for a blizzard burying a mountain cabin. 96 BPM, B minor, 4/4. A big baritone electric guitar with deep "
            "slow tremolo and spring reverb plays a simple haunting riff over Bm - G - D - A, icy celesta and small sleigh bells "
            "sparkle above it, a dusty steady drum kit with brushed snare and a heavy kick, a warm upright bass, a cold wide string "
            "pad swelling like wind. Gritty tape sound. Cold, tense and building, never sad, never gentle. "
            "Structure: [Groove with the riff] -> [Groove, strings join] -> [Groove, bells and drums bigger] -> [Groove, full]. "
            "No intro, no breakdown, no fade-out."),
    },
    "naughty": {
        "where": "NAUGHTY LIST (the iron and candle world)", "world": True,
        "bpm": 80.8, "semis": 2, "bars": 16, "head": None, "loop_from": 0, "game_lufs": -18,
        "prompt": (
            "Instrumental only, no vocals. Key: B minor. Tempo: 70 BPM. Slow, crushing doom metal for a wicked Christmas. 70 BPM, "
            "B minor, 4/4. Huge down-tuned fuzz guitars play one slow menacing riff on B, D, E and F sharp, a deep fuzz bass "
            "doubles it, massive slow drums with a heavy ride bell, a big tolling church bell on the first beat of every "
            "bar, iron chains hit on beats two and four as percussion, a low dark organ under it all. Thick, dirty analog sound. "
            "Heavy swagger, mean and fun, not chaotic. Every riff note stays inside the B minor scale. The same riff groove from start to finish. "
            "No intro, no breakdown, no fade-out, no guitar solo."),
    },
    "stash": {
        "where": "SANTA'S STASH (the cellar)", "world": True,
        "bpm": 95.4, "semis": 1, "bars": 16, "head": None, "loop_from": 0, "game_lufs": -19,
        "prompt": (
            "Instrumental only, no vocals. Key: B minor. Tempo: 88 BPM. A sly, greasy late-night lounge groove for a crooked Santa "
            "counting his gold in a cellar. 88 BPM, B minor, 4/4 with a lazy swing. A walking upright bass out front, brushed "
            "drums and finger snaps, a smoky Hammond organ and a muted wah guitar over Bm7 - Em7 - A7 - Dmaj7, "
            "a sneaky vibraphone melody, a muted trumpet answering now and then, coins and a cash box jingling softly as "
            "percussion. Relaxed, smug, a little dirty, never in a hurry. Every bass, chord and melody note stays inside the "
            "B minor / D major scale. Bright, clear top end. The same smooth groove from start to finish. "
            "No intro, no breakdown, no fade-out."),
    },
    "nog": {
        "where": "NOG BOMB (the still and the fuses)", "world": True,
        "bpm": 160.0, "bars": 16, "head": None, "loop_from": 0, "game_lufs": -17.5,
        "prompt": (
            "Instrumental only, no vocals. Key: D major. Tempo: 160 BPM. A frantic, drunken moonshine chase: fast dirty surf-punk "
            "rockabilly. 160 BPM, D major, 4/4. A racing slap upright bass, snare train beat, twangy overdriven guitar "
            "riff over D - G - A - D, a honky-tonk piano hammering eighth notes, a banjo rolling, sleigh bells shaken on "
            "every beat, like a lit fuse running out. Wild, funny, relentless, tight. The same breakneck groove from start to finish. "
            "No intro, no breakdown, no fade-out."),
    },
}
