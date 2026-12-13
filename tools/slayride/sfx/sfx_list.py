"""Write docs/sfx_redo.md: every sound effect the game plays - the moment that plays it (frontend/index.html), what it
sounded like before the Slay Ride redo (2026-12-11) and what it is now (build.py SETS), with each file's length and
loudness before and after (measure_assets.py: art/slayride/sfx_raw/assets_before.json and assets_after.json).
  python sfx_list.py"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A

# stem -> (cue name(s) in index.html, the moment that plays it)
EVENTS = {
    'sfx_spin': ('spin', 'Every spin starts (spin button, space, autoplay)'),
    'sfx_reels': ('reels', 'Loop under the reels falling, pitch follows their speed'),
    'sfx_reel_stop': ('reelStop', 'A column\'s last tile lands (with landSnow)'),
    'sfx_bet': ('bet', 'Bet +/-; at half speed each reel\'s landing thud; the bonus intro\'s spin count'),
    'sfx_skip': ('skip', 'Skip pressed during a spin'),
    'sfx_line': ('line', 'A winning cluster lights up (climbs the scale along a chain)'),
    'sfx_ice_mult': ('iceMult', 'A win of x3 or more rings (pitched by its value)'),
    'sfx_mult_double': ('multDouble', 'A cell multiplier doubles (many at once)'),
    'sfx_glint': ('glint', 'One per lit symbol in the win sparkle run (GLINT_SCALE)'),
    'sfx_sparkle': ('sparkle', 'Win sparkle run (winFxSound)'),
    'sfx_shine': ('shine', 'Win sparkle run (winFxSound)'),
    'sfx_glow_pulse': ('glowPulse', 'Win sparkle run; LAST CHANCE opening'),
    'sfx_win_text': ('winText', 'The win amount pops up on the board'),
    'sfx_count_tick': ('countTick', 'The win figure counting up'),
    'sfx_count_end': ('countEnd', 'The win figure lands'),
    'sfx_mult_slam': ('multSlam', 'x<N> slams onto the win figure'),
    'sfx_count_whoosh': ('countWhoosh', 'The figure counts up again after the slam'),
    'sfx_float_away': ('floatAway', 'The figure floats down into the win bar'),
    'sfx_medium_win': ('mediumWin', 'Win screen: each tier mark (BIG / MEGA / ...) rings, rated higher each mark'),
    'sfx_trophy': ('trophy', 'TOTAL WIN screen arrives'),
    'sfx_coins_rain': ('coinsRain', 'TOTAL WIN screen arrives (with trophy)'),
    'sfx_money_tick': ('moneyTick', 'Loop under any counting figure (win screen, balance, bonus total)'),
    'sfx_cascade': ('cascade', 'A tumble\'s refill falls (every other tumble)'),
    'sfx_snow_whoosh': ('snowWhoosh', 'A tumble\'s refill falls (every other tumble); the snow-bury transition'),
    'sfx_pop': ('pop', 'The bonus intro\'s spin count lands'),
    'sfx_break': ('symBreak', 'Each winning symbol breaking away'),
    'sfx_ice_break': ('iceBreak', 'The glass-shatter transition'),
    'sfx_thunder': ('thunder', 'NOG BOMB storm; LAST CHANCE title impact; the shatter transition\'s hit'),
    'sfx_land_snow': ('landSnow', 'L5 "10" lands; every column landing; the swipe transition landing'),
    'sfx_land_wood': ('landWood', 'L2 "K" lands'),
    'sfx_land_glass': ('landGlass', 'H2 Hooch, L4 "J", the Christmas Bong land'),
    'sfx_land_cloth': ('landCloth', 'L3 "Q" lands'),
    'sfx_land_metal': ('landMetal', 'The Lighter lands'),
    'sfx_land_card': ('landCard', 'Cracker / Gold Cracker lands'),
    'sfx_land_soft': ('landSoft', 'H4 Spiked Nog lands'),
    'sfx_land_can': ('landCan', 'H3 Stash Jar lands'),
    'sfx_land_chain': ('landChain', 'H1 Brutus lands'),
    'sfx_land_coin': ('landCoin', 'L1 "A" lands'),
    'sfx_land_baggie': ('landBaggie', 'Loaded, not played by any symbol'),
    'sfx_land_brick': ('landBrick', 'SMUKIEZ ident letters landing; the base game board dropping in'),
    'sfx_ui_click': ('uiClick', 'Any button pressed'),
    'sfx_ui_hover': ('uiHover', 'Mouse pointer arriving on a button'),
    'sfx_slider_tick': ('sliderTick', 'Volume bars moving a notch'),
    'sfx_swish_in': ('swishIn', 'Under every menu opening; the swipe transition coming in'),
    'sfx_swish_out': ('swishOut', 'Under every menu closing; the transitions leaving'),
    'sfx_menu_open': ('menuOpen', 'A menu / panel opens'),
    'sfx_menu_close': ('menuClose', 'A menu / panel closes'),
    'sfx_toggle': ('toggle', 'Rapid, sound and music switches'),
    'sfx_auto_start': ('autoStart', 'Autoplay starts'),
    'sfx_auto_stop': ('autoStop', 'Autoplay stops'),
    'sfx_hover_loop': ('hoverLoop', 'Loop while the mouse rests on the Bonus button'),
    'sfx_buy_confirm': ('buyConfirm', 'A bonus bought'),
    'sfx_fs_tick': ('fsTick', 'The free spins counter turning over'),
    'sfx_zippo_flick': ('zippoFlick', 'The Lighter lands / opens'),
    'sfx_zippo_burn': ('zippoBurn', 'The Lighter\'s 3x3 burn'),
    'sfx_burn_clear': ('burnClear', 'Symbols burning away'),
    'sfx_scratch': ('scratch', 'A Cracker being pulled'),
    'sfx_scratch_reveal': ('scratchReveal', 'The Cracker\'s reveal'),
    'sfx_gold_scratch': ('goldScratch', 'A Gold Cracker'),
    'sfx_pump_roll': ('pumpRoll', 'The Christmas Bong landing at the foot of its column'),
    'sfx_bong_rip': ('bongRip', 'The Bong being hit (the smoke climbing)'),
    'sfx_bong_out': ('bongOut', 'The hit blown out as the multiplier lands'),
    'sfx_pump_regular': ('pumpRegular', 'Bong grade TOKE (x2/x4)'),
    'sfx_pump_plus': ('pumpPlus', 'Bong grade RIP (x8/x16)'),
    'sfx_pump_premium': ('pumpPremium', 'Bong grade CLOUD (x32/x64)'),
    'sfx_pump_fulltank': ('pumpFullTank', 'Bong grade HOT BOX'),
    'sfx_drop_land': ('dropLand', 'An Ornament lands (SANTA\'S STASH)'),
    'sfx_drop_collect': ('dropCollect', 'Ornaments collected (SANTA\'S STASH)'),
    'sfx_gauge_refill': ('gaugeRefill', 'SANTA\'S STASH meter refills to 3'),
    'sfx_gauge_tick': ('gaugeTick', 'SANTA\'S STASH meter loses a bar; LAST CHANCE heartbeat'),
    'sfx_token_land': ('tokenLand', 'An FS Token lands'),
    'sfx_midnight_land': ('midnightLand', 'An XFS Token lands'),
    'sfx_bonus_trigger': ('bonusTrigger', 'A bonus triggers (SNOWED IN, NAUGHTY LIST, SANTA\'S STASH)'),
    'sfx_bonus_end': ('bonusEnd', 'SANTA\'S STASH summary screen'),
    # Santa's Sacks (2026-12-13): the jackpot cues keep their files and names - the "wheel" is now the pick running
    # across the four sacks, a "jackpot won" the sack bursting - and four new cues carry the coins
    'sfx_jp_drop': ('jpDrop', 'The "?" drops onto the board'),
    'sfx_jp_land': ('jpLand', 'The pick stops on a sack'),
    'sfx_jp_tick_mini': ('jpTickMini', 'The pick passing the MINI sack'),
    'sfx_jp_tick_minor': ('jpTickMinor', 'The pick passing the MINOR sack'),
    'sfx_jp_tick_major': ('jpTickMajor', 'The pick passing the MAJOR sack'),
    'sfx_jp_tick_grand': ('jpTickGrand', 'The pick passing the MAX sack'),
    'sfx_jp_win_mini': ('jpWinMini', 'The MINI sack bursts (10x)'),
    'sfx_jp_win_minor': ('jpWinMinor', 'The MINOR sack bursts (50x)'),
    'sfx_jp_win_major': ('jpWinMajor', 'The MAJOR sack bursts (250x)'),
    'sfx_jp_win_grand': ('jpWinGrand', 'The MAX sack bursts (2,500x)'),
    'sfx_sack_toss': ('sackToss', 'Santa flips a coin at a sack (a win, or a scatter that starts no bonus)'),
    'sfx_sack_coin': ('sackCoin', 'The coin lands in the sack (higher for MINOR, MAJOR, MAX)'),
    'sfx_sack_swell': ('sackSwell', 'A sack fills to its next look'),
    'sfx_sack_stuff': ('sackStuff', 'Santa shoves an armful in before a sack bursts'),
    'sfx_intro_whoosh': ('introWhoosh', 'Loading screen: SMUKIEZ ident swash'),
    'sfx_intro_hit': ('introHit', 'Loading screen: SMUKIEZ wordmark lands'),
    'sfx_intro_shimmer': ('introShimmer', 'Loading screen: shimmer over the letters'),
    'sfx_intro_out': ('introOut', 'Loading screen: out to the game'),
    **{f'sfx_win_{s}': (f'win{s.upper()}', f'A {n} cluster wins (on top of line)') for s, n in
       {'h1': 'H1 Brutus', 'h2': 'H2 Hooch', 'h3': 'H3 Stash Jar', 'h4': 'H4 Spiked Nog', 'l1': 'L1 "A"', 'l2': 'L2 "K"',
        'l3': 'L3 "Q"', 'l4': 'L4 "J"', 'l5': 'L5 "10"'}.items()},
}

# what the shipped files were before the redo: the purposes their makers gave them (build.py before 2026-12-11,
# dynamics.py, jackpot.py, make_break.py, make_lighter.py)
OLD_EXTRA = {
    'sfx_ice_break': 'Synth (High Peaks): a symbol freezing and shattering - snap, glassy pings, a low knock, shards tinkling',
    'sfx_ice_mult': 'Synth (High Peaks): a frosty glass ding on D5 with a breath of air',
    'sfx_land_snow': 'Synth (High Peaks): something soft landing in snow - a low thump and a little crunch',
    'sfx_land_wood': 'Synth (High Peaks): skis / a board - a hollow wooden knock',
    'sfx_land_glass': 'Synth (High Peaks): a jar, goggles, a mug - a clink',
    'sfx_land_cloth': 'Synth (High Peaks): a beanie, a joint, a slice - a soft pat',
    'sfx_snow_whoosh': 'Synth (High Peaks): air and powder sliding down',
    'sfx_bong_rip': 'Synth (High Peaks): an ice bong bubbling under the draw',
    'sfx_bong_out': 'Synth (High Peaks): a soft breath of smoke, water settling',
    'sfx_thunder': 'Synth (High Peaks AVALANCHE): a crack and its rumble rolling off',
    'sfx_break': 'Synth (High Peaks): a cartoon crack and pieces clattering away, a glass plink on D6',
    'sfx_zippo_flick': 'Synth (Falcos): a Zippo lid clink, the flint wheel, the wick catching',
    'sfx_zippo_burn': 'Synth (Falcos): a fire flaring with a whoomp, a fluttering roar, crackles',
    'sfx_cascade': 'Synth (Falcos): a soft falling whoosh and an A4-D4 glide',
    'sfx_jp_drop': 'Synth (High Peaks): a soft poof, a falling glass plink, a bright chime',
    'sfx_jp_land': 'Synth (High Peaks): a firm low bell under a glassy sparkle',
    **{f'sfx_jp_tick_{lv}': f'Synth (High Peaks): one clean bell note {n}' for lv, n in {'mini': 'D5', 'minor': 'F#5', 'major': 'A5', 'grand': 'D6'}.items()},
    **{f'sfx_jp_win_{lv}': 'Synth (High Peaks): a clean D major bell arpeggio over a soft pad' for lv in ('mini', 'minor', 'major', 'grand')},
    **{f'sfx_sack_{k}': "None: new with Santa's Sacks" for k in ('toss', 'coin', 'swell', 'stuff')},
}


def old_purposes():
    p = os.path.join(A.RAW, 'build_old.py')
    s = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    out = {}
    for m in re.finditer(r"'(sfx_[a-z0-9_]+)': \(.*?, -?[\d.]+, [\d.]+,\s*'((?:[^'\\]|\\.)*)'\)", s):
        out[m.group(1)] = m.group(2).replace("\\'", "'")
    for m in re.finditer(r"'(h\d|l\d)': '([^']*)'", s):
        out[f'sfx_win_{m.group(1)}'] = m.group(2)
    out.update(OLD_EXTRA)
    return out


def main():
    import build as B
    before = json.load(open(os.path.join(A.RAW, 'assets_before.json')))
    after_p = os.path.join(A.RAW, 'assets_after.json')
    after = json.load(open(after_p)) if os.path.exists(after_p) else {}
    now_p = os.path.join(A.RAW, 'assets_now.json')            # cues added since the redo: their numbers as delivered now
    if os.path.exists(now_p):
        after = {**{k: v for k, v in json.load(open(now_p)).items() if k not in after}, **after}
    old = old_purposes()

    def stat(d, stem):
        fs = [v for k, v in d.items() if k == stem or re.fullmatch(re.escape(stem) + r'_\d+', k)]
        if not fs:
            return '-', '-', 0
        s = f"{min(f['seconds'] for f in fs):.2f}" + (f"-{max(f['seconds'] for f in fs):.2f}" if len(fs) > 1 else '')
        return s, f"{sum(f['lufs'] for f in fs) / len(fs):.1f}", len(fs)
    rows = []
    for stem in sorted(B.SETS, key=lambda s: list(EVENTS).index(s) if s in EVENTS else 999):
        cue, ev = EVENTS.get(stem, ('?', '?'))
        sb, lb, nb = stat(before, stem)
        sa, la, na = stat(after, stem)
        rows.append(f"| `{cue}` | {ev} | {old.get(stem, '?')} | {B.SETS[stem][3]} | {nb or na} | {sb} s / {lb} | {sa} s / {la} |")
    head = ('# Slay Ride sound effects: the redo (2026-12-11)\n\n'
            'Every sound effect the game plays, remade for Slay Ride under the same file names, take counts and formats '
            '(`frontend/assets/<stem>[_<n>].ogg` Opus 96 kb/s + `.aac` AAC-LC 128 kb/s, 48 kHz stereo), each mastered to the '
            'loudness of the file it replaced. Made by `tools/slayride/sfx` (README there); this page is written by '
            '`tools/slayride/sfx/sfx_list.py`.\n\n'
            'Before: the sounds came from the two games Slay Ride was forked from - Falcos (a night gas station: cash register, '
            'pump, car keys, neon hum, scratch tickets) and High Peaks (a ski mountain: ice, wood, snow). Now: a grungy adult '
            'Christmas - sleigh bells, jingles, church bells, a crackling fire, snow - played dirty, with Santa\'s vices and '
            'his yard as the foley, a fuzz guitar for the big hits and a beat-up bar piano for the runs.\n\n'
            '| Cue | When it plays | Before | Now | Files | Before: length / LUFS | Now: length / LUFS |\n'
            '|---|---|---|---|---|---|---|\n')
    p = os.path.join(A.ROOT, 'docs', 'sfx_redo.md')
    open(p, 'w', encoding='utf-8').write(head + '\n'.join(rows) + '\n')
    print(p, len(rows), 'rows')


if __name__ == '__main__':
    main()
