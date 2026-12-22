// soundworld.js - the sound of the place you are in, and the mix (docs/rework/sound_cues.md lists every cue).
//
//   SoundWorld.cue(name, { vol, rate, pan, delay })   one sound. Returns { stop(fadeSeconds) }, or null when there is nothing to
//                                     play (unknown name, not loaded yet, effects bar at 0). It never throws. The names of the
//                                     older effects (sfx("thunder")) work here too.
//   SoundWorld.on(world)              the sound goes to that world: its air, its music, its transition kit. The world events do
//                                     this by themselves (world.js): will = load, cover = swap, did = let the old one go.
//   SoundWorld.duck(music, seconds)   pull the music down to `music` (0..1 of its level) for a moment
//   SoundWorld.has(name) .names() .ready(world)
//
// What is loaded when: nothing with the page. The small packs (yard, santa) and the yard's air come a few seconds after the
// first touch, one after another; a world's music, air and kit when world:will says it is coming, and they are let go once
// the game has left it. A pack is one mono file with its cues end to end; CUES (written by
// tools/slayride/sfx/deliver_rework.py) says where each take sits. index.html's own audio section does the decoding
// (decodeSnd: small on phones), the player's two volume bars and the music's loops.
(function () {
  "use strict";
  const DIR = "assets/sound/", R = 48000;
  // cue: [pack, group, level, pitch spread, most at once, [[start, length], ...] in ms]
  /*CUES*/
  const PACKS = { tr_snowed: 12040, yard: 27010, tr_naughty: 14650, tr_stash: 10400, tr_nog: 14580, santa: 61390 };   // ms
  const CUES = {
    tr_snowed_build: ["tr_snowed", "world", .507, .04, 1, [[60, 1289], [1410, 1286]]],
    tr_snowed_hit: ["tr_snowed", "world", .822, .04, 1, [[2760, 1162], [3990, 1061], [5120, 1134]]],
    tr_snowed_settle: ["tr_snowed", "world", .322, .04, 1, [[6320, 1467], [7850, 1455]]],
    tr_snowed_exit: ["tr_snowed", "world", .631, .04, 1, [[9370, 1269], [10700, 1280]]],
    tr_snow_build: ["yard", "world", .447, .04, 1, [[60, 793], [920, 793]]],
    tr_snow_hit: ["yard", "world", .708, .04, 1, [[1780, 918], [2760, 915]]],
    tr_snow_exit: ["yard", "world", .398, .04, 1, [[3740, 1417], [5220, 1546]]],
    env_gust: ["yard", "yard", .397, .04, 1, [[6830, 2646], [9540, 2700]]],
    env_bush: ["yard", "yard", .349, .08, 2, [[12310, 600], [12970, 726], [13760, 772], [14600, 647]]],
    env_clump: ["yard", "yard", .450, .1, 2, [[15310, 468], [15840, 575], [16480, 569]]],
    env_lantern: ["yard", "yard", .281, .08, 1, [[17110, 452], [17630, 362], [18060, 413]]],
    env_awning: ["yard", "yard", .507, .08, 2, [[18540, 374], [18980, 244], [19290, 346], [19700, 180]]],
    ui_page: ["yard", "ui", .252, .04, 2, [[19950, 754], [20770, 769], [21600, 526]]],
    ui_book_open: ["yard", "ui", .316, .04, 1, [[22190, 836], [23090, 896]]],
    ui_book_shut: ["yard", "ui", .357, .04, 1, [[24050, 396], [24510, 419]]],
    ui_poster: ["yard", "ui", .282, .04, 1, [[24990, 617], [25670, 698]]],
    ui_tag: ["yard", "ui", .297, .08, 2, [[26430, 131], [26630, 105], [26800, 140]]],
    tr_naughty_build: ["tr_naughty", "world", .562, .04, 1, [[60, 1091], [1220, 1092]]],
    tr_naughty_hit: ["tr_naughty", "world", .898, .01, 1, [[2380, 1291], [3740, 1294], [5100, 1292]]],
    tr_naughty_settle: ["tr_naughty", "world", .316, .04, 1, [[6460, 1576], [8100, 1606]]],
    tr_naughty_candles: ["tr_naughty", "world", .316, .04, 1, [[9770, 967], [10800, 963]]],
    tr_naughty_exit: ["tr_naughty", "world", .62, .04, 1, [[11830, 1345], [13240, 1347]]],
    tr_stash_build: ["tr_stash", "world", .447, .04, 1, [[60, 1282], [1410, 1286]]],
    tr_stash_hit: ["tr_stash", "world", .794, .04, 1, [[2760, 712], [3540, 684], [4290, 727]]],
    tr_stash_settle: ["tr_stash", "world", .447, .04, 1, [[5080, 1779], [6920, 1803]]],
    tr_stash_exit: ["tr_stash", "world", .617, .04, 1, [[8790, 735], [9590, 744]]],
    tr_nog_build: ["tr_nog", "world", .562, .04, 1, [[60, 895], [1020, 907]]],
    tr_nog_hit: ["tr_nog", "world", .845, .04, 1, [[1990, 1162], [3220, 1160], [4440, 1164]]],
    tr_nog_settle: ["tr_nog", "world", .4, .04, 1, [[5670, 1908], [7640, 1926]]],
    tr_nog_fuse: ["tr_nog", "world", .283, .04, 2, [[9630, 1015], [10710, 1015]]],
    tr_nog_exit: ["tr_nog", "world", .562, .04, 1, [[11790, 1373], [13230, 1281]]],
    santa_draw: ["santa", "santa", .225, .04, 1, [[60, 1133], [1260, 1131], [2460, 1133]]],
    santa_exhale: ["santa", "santa", .224, .04, 1, [[3660, 1341], [5070, 1192]]],
    santa_lighter: ["santa", "santa", .318, .04, 1, [[6330, 503], [6900, 723]]],
    santa_ember: ["santa", "santa", .254, .04, 2, [[7690, 551], [8310, 585]]],
    santa_catch: ["santa", "santa", .4, .04, 2, [[8960, 455], [9480, 552], [10100, 133]]],
    santa_string: ["santa", "santa", .398, .04, 2, [[10300, 473], [10840, 513], [11420, 566]]],
    santa_chain: ["santa", "santa", .398, .04, 2, [[12050, 410], [12520, 467], [13050, 440]]],
    santa_whip: ["santa", "santa", .619, .04, 1, [[13550, 871], [14490, 648], [15200, 846]]],
    santa_shake: ["santa", "santa", .359, .04, 1, [[16110, 1522], [17700, 1458], [19220, 1713]]],
    santa_watch_open: ["santa", "santa", .414, .04, 1, [[21000, 97], [21160, 67]]],
    santa_watch_shut: ["santa", "santa", .444, .04, 1, [[21290, 92], [21450, 72]]],
    santa_knuckles: ["santa", "santa", .428, .04, 1, [[21590, 425], [22080, 388], [22530, 391]]],
    santa_belly: ["santa", "santa", .355, .04, 1, [[22990, 496], [23550, 486]]],
    santa_laugh: ["santa", "santa", .398, .04, 1, [[24100, 1058], [25220, 1054]]],
    santa_coin: ["santa", "santa", .464, .06, 3, [[26340, 541], [26950, 489], [27500, 590], [28160, 437]]],
    santa_rain: ["santa", "santa", .501, .04, 2, [[28660, 2043], [30770, 2008], [32840, 2000]]],
    santa_shovel: ["santa", "santa", .452, .04, 1, [[34900, 1853], [36820, 1711], [38600, 1814]]],
    brutus_growl: ["santa", "santa", .447, .04, 1, [[40480, 1480], [42020, 1469], [43550, 1370]]],
    brutus_snort: ["santa", "santa", .398, .04, 1, [[44990, 669], [45720, 723], [46510, 580], [47160, 593]]],
    brutus_bite: ["santa", "santa", .562, .04, 1, [[47820, 858], [48740, 763], [49570, 860]]],
    brutus_pull: ["santa", "santa", .394, .04, 1, [[50490, 1246], [51800, 1366], [53230, 1139]]],
    brutus_shake: ["santa", "santa", .398, .04, 1, [[54430, 1070], [55570, 1063]]],
    brutus_bellow: ["santa", "santa", .631, .04, 1, [[56700, 1228], [57990, 1851]]],
    brutus_hoof: ["santa", "santa", .449, .06, 3, [[59910, 331], [60310, 328], [60700, 303], [61070, 257]]],
  };
  const AIR = { base: { frames: 1920000, level: .569 }, snowed: { frames: 1536000, level: .718 }, naughty: { frames: 1728000, level: .603 }, stash: { frames: 1728000, level: .570 }, nog: { frames: 1536000, level: .651 } };
  /*END*/

  // each world's music: tools/music/build.py prints these; index.html's MUSIC says what the fields are
  /*MUSIC*/
  const WORLD_MUSIC = {
    snowed: { ogg: "assets/sound/music_snowed.ogg", aac: "assets/sound/music_snowed.aac", frames: 1818917, aacStart: 5824, aacFrames: 1824768, bpm: 101.337, bars: 16, level: .631 },
    naughty: { ogg: "assets/sound/music_naughty.ogg", aac: "assets/sound/music_naughty.aac", frames: 2280724, aacStart: 5824, aacFrames: 2286592, bpm: 80.818, bars: 16, level: .631 },
    stash: { ogg: "assets/sound/music_stash.ogg", aac: "assets/sound/music_stash.aac", frames: 1933060, aacStart: 5824, aacFrames: 1939456, bpm: 95.353, bars: 16, level: .562 },
    nog: { ogg: "assets/sound/music_nog.ogg", aac: "assets/sound/music_nog.aac", frames: 1152038, aacStart: 5824, aacFrames: 1158144, bpm: 160, bars: 16, level: .668 },
  };
  /*END*/
  const WORLDS = ["base", "snowed", "naughty", "stash", "nog"];

  /* ---------- the mix ---------- */
  // Every effect goes through its group. Which group an older effect belongs to is read off its name.
  const GROUPS = { ui: 1, board: 1, win: 1, feature: 1, big: 1, world: 1, santa: 1, yard: 1, air: 1 };
  const OLD_GROUP = [[/^multSlam/, "win"], [/^(ui|slider|menu|toggle|auto|swish|bet|skip|hover|buy|fsTick)/, "ui"], [/^(land|reel|cascade|snowWhoosh|spin|symBreak|iceBreak|mult|pop|sack)/, "board"],
                     [/^(jp|bonus|medium|trophy|coinsRain|thunder|intro)/, "big"], [/^(zippo|scratch|gold|pump|bong|drop|gauge|token|midnight|burn)/, "feature"]];
  // what a big moment does to the music and the air under it: [music, air, seconds held]
  const DUCK = {
    bonusTrigger: [.32, .3, 1.5], jpDrop: [.6, .5, .8], jpLand: [.45, .4, 1.1], jpWinMini: [.45, .3, 1.6], jpWinMinor: [.4, .3, 2], jpWinMajor: [.32, .2, 2.8], jpWinGrand: [.25, .15, 3.8],
    mediumWin: [.6, .3, 1.4], trophy: [.7, .3, 1.4], multSlam: [.6, .4, .5], pumpFullTank: [.45, .3, 1.3], line: [.85, .45, .9], thunder: [.8, .6, .9],
    tr_snowed_hit: [.55, .4, .7], tr_naughty_hit: [.5, .4, .9], tr_stash_hit: [.55, .4, .6], tr_nog_hit: [.5, .4, .8], tr_snow_hit: [.6, .4, .6], brutus_bellow: [.75, .5, 1], santa_whip: [.8, .6, .6],
  };
  // copies of one cue sounding at once: past this the oldest is let go (a short fade), so a pile never builds
  const MOST = { iceBreak: 4, symBreak: 4, glint: 6, multDouble: 3, iceMult: 4, countTick: 3, bet: 3, landSnow: 3, reelStop: 3, thunder: 2, burnClear: 2, bongRip: 3, sackCoin: 4, sackToss: 4 };
  const bus = {}, live = {};
  let ctx = null, duckM = null, duckA = null, duckUntil = 0, duckTo = 1;
  const base = n => n.replace(/_\d+$/, "");
  const groupOf = {};
  const group = n => groupOf[n] || (groupOf[n] = (CUES[n] || [])[1] || (OLD_GROUP.find(([re]) => re.test(n)) || [0, "win"])[1]);

  // index.html made the audio context: the groups hang off its effects bus, and the music bus gets a gain of its own to duck by
  function wire(context, sfxBus, musicBus) {
    if (ctx) return;
    ctx = context;
    for (const [k, v] of Object.entries(GROUPS)) { bus[k] = ctx.createGain(); bus[k].gain.value = v; }
    duckA = ctx.createGain(); bus.air.connect(duckA); duckA.connect(sfxBus);
    for (const k of Object.keys(GROUPS)) if (k !== "air") bus[k].connect(sfxBus);
    duckM = ctx.createGain();
    musicBus.disconnect(); musicBus.connect(duckM); duckM.connect(ctx.destination);
    setTimeout(() => {   // (after index.html's own tables, whatever opened the sound)
      Object.assign(MUSIC, WORLD_MUSIC);
      for (const w of Object.keys(WORLD_MUSIC)) if (w !== "nog") MUSIC_NEXT[w] = "total";
      for (const [w, a] of Object.entries(AIR)) SFX_LOOP_FRAMES["air_" + w] = a.frames;
      if (now !== "base" || next) want(next || now);
      if (now !== "base") swap(now);
    }, 0);
    setTimeout(settleIn, 3500);
  }
  const out = n => bus[group(base(n))];                          // where sfx() connects a sound (undefined before wire: its own bus)
  const vary = () => Math.pow(10, (Math.random() - .5) * 1.6 / 20);   // +-0.8 dB: no two alike

  // sfx() started a sound: count it, let the oldest go past the cap, and duck the music under the big ones
  function playing(name, src) {
    const n = base(name), list = live[n] || (live[n] = []);
    list.push(src);
    src.addEventListener("ended", () => { const i = list.indexOf(src); if (i >= 0) list.splice(i, 1); });
    const most = (CUES[n] && CUES[n][4]) || MOST[n] || 6;
    while (list.length > most) fade(list.shift(), .03);
    const d = DUCK[n];
    if (d) duck(d[0], d[2], d[1]);
  }
  function fade(src, s = .15) {
    try {
      const t = ctx.currentTime, g = src._gain && src._gain.gain;
      if (g) { g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(0, t + s); }
      src.stop(t + s + .01);
    } catch (e) { /* already over */ }
  }
  // the deepest one asked for holds until the last one is done; down in 50 ms, back up over about a second. The board's own
  // patter and the yard step back a little with it (never under .7), so the big sound has the room to itself
  function duck(music = .5, seconds = 1, air = music) {
    if (!ctx || !duckM) return;
    const t = ctx.currentTime;
    duckTo = t < duckUntil ? Math.min(duckTo, music) : music;
    duckUntil = Math.max(duckUntil, t + seconds);
    const back = Math.max(.7, (1 + duckTo) / 2);
    for (const [g, v] of [[duckM.gain, duckTo], [duckA.gain, Math.min(air, 1)], [bus.board.gain, back], [bus.yard.gain, back]]) {
      g.cancelScheduledValues(t); g.setValueAtTime(g.value, t);
      g.setTargetAtTime(v, t, .05); g.setTargetAtTime(1, duckUntil, .4);
    }
  }

  /* ---------- the packs ---------- */
  const packs = {};
  const url = f => DIR + f + (OPUS_OK ? ".ogg" : ".aac");
  function fetchBuf(file) {
    const get = u => fetch(u).then(r => { if (!r.ok) throw 0; return r.arrayBuffer(); }).then(b => decodeSnd(b));
    return get(url(file)).catch(() => OPUS_OK ? get(DIR + file + ".aac") : null).catch(() => null);
  }
  function load(p) {
    if (!PACKS[p] || !ctx) return Promise.resolve(null);
    if (packs[p]) return packs[p].done;
    const e = packs[p] = { buf: null, lead: 0, done: null };
    e.done = fetchBuf(p).then(buf => {
      if (!buf) { if (packs[p] === e) delete packs[p]; return null; }   // (asked for again, it is tried again)
      // an AAC copy carries the encoder's 1024 frames in front, less what the decoder trimmed (sfxLoopPoints in index.html)
      const len = PACKS[p] / 1000, extra = buf.duration - len;
      if (extra > .002) e.lead = Math.max(0, 1024 / R - Math.max(0, (Math.ceil(len * R / 1024) + 1) * 1024 / R - buf.duration));
      e.buf = buf;
      return e;
    });
    return e.done;
  }

  const last = {}, turn = {};
  function cue(name, o) {
    try { return play(String(name), o || {}); } catch (e) { return null; }
  }
  function play(name, o) {
    const c = CUES[name];
    if (!c) {   // one of the older effects, or nothing at all
      if (typeof SFX === "undefined" || !(SFX[name] || SFX_VARS[name])) return null;
      if (o.delay > 0) { const id = setTimeout(() => sfx(name, o.rate || 1, o), o.delay); return { stop: () => clearTimeout(id) }; }
      const s = sfx(name, o.rate || 1, o);
      return s ? { stop: (f = .15) => fade(s, f) } : null;
    }
    if (vol.sfx <= 0 || document.hidden || !audio() || !ctx) return null;
    const [pack, , level, wob, , takes] = c, e = packs[pack];
    if (!e || !e.buf) {   // not in yet: played as it arrives, if that is still the same beat
      const at = performance.now();
      load(pack).then(x => { if (x && performance.now() - at < 400 + (o.delay || 0)) cue(name, o); });
      return null;
    }
    const t0 = ctx.currentTime;
    if (last[name] > t0 - .025 && !o.delay) return null;   // (the same beat twice)
    last[name] = t0;
    let k = Math.floor(Math.random() * takes.length);
    if (takes.length > 1 && k === turn[name]) k = (k + 1) % takes.length;
    turn[name] = k;
    const [from, ms] = takes[k], rate = (o.rate || 1) * (1 + (Math.random() - .5) * wob);
    const src = ctx.createBufferSource(), g = ctx.createGain();
    src.buffer = e.buf; src.playbackRate.value = rate;
    g.gain.value = level * vary() * Math.max(0, Math.min(1.8, o.vol == null ? 1 : o.vol));
    let end = src.connect(g);
    if (o.pan && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = Math.max(-1, Math.min(1, o.pan)); end = end.connect(p); }
    end.connect(bus[group(name)]);
    src._gain = g;
    src.start(t0 + (o.delay || 0) / 1000, e.lead + from / 1000, ms / 1000);
    playing(name, src);
    return { stop: (f = .15) => fade(src, f) };
  }

  /* ---------- the air ---------- */
  // one quiet seamless bed per world, on the effects bar; silent while the page is hidden
  const air = { world: null, src: null, g: null, buf: {} };
  function airTo(world, s = 2) {
    if (air.src) { fade(air.src, s); air.src = air.g = null; }
    air.world = world;
    const a = AIR[world];
    if (!a || !ctx || document.hidden) return;
    (air.buf[world] || (air.buf[world] = fetchBuf("air_" + world))).then(buf => {
      if (!buf) { delete air.buf[world]; return; }
      if (air.world !== world || air.src || document.hidden) return;
      const src = ctx.createBufferSource(), g = ctx.createGain(), t = ctx.currentTime;
      src.buffer = buf; src.loop = true;
      const from = sfxLoopPoints(src, "air_" + world);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(a.level, t + s);
      src.connect(g).connect(bus.air);
      src._gain = g;
      src.start(t, from + Math.random() * a.frames / R * .9);
      air.src = src; air.g = g;
    });
  }
  document.addEventListener("visibilitychange", () => { if (ctx) airTo(air.world, document.hidden ? .1 : 1.5); });

  /* ---------- the worlds ---------- */
  let now = "base", next = null, bad = {};
  const musicOf = w => WORLD_MUSIC[w] && !bad[w] ? w : null;
  // musicTo() asks: which cue is "bonus" (or the base game's) here? A world's own once it is there or on its way; the shared
  // bonus loop if its file will not come.
  function musicFor(name) {
    if (!ctx || (name !== "bonus" && name !== "base")) return name;
    const w = name === "bonus" && now === "base" && next ? next : now;
    if (w === "base" || (name === "bonus" && w === "nog")) return name;
    return musicOf(w) || (w === "nog" ? "base" : "bonus");
  }
  function want(world) {   // its files, all at once: nothing waits for them
    if (!ctx) return Promise.resolve();
    const m = musicOf(world), jobs = [load("tr_" + world)];
    if (AIR[world]) jobs.push(air.buf[world] || (air.buf[world] = fetchBuf("air_" + world)));
    if (m) jobs.push(MUSIC_STREAM ? fetch(OPUS_OK ? MUSIC[m].ogg : MUSIC[m].aac).then(r => r.blob()).catch(() => {})
      : loadTrack(m).then(t => { if (t) return; bad[m] = true; delete musicTrack[m]; if (music.want === m) musicTo("bonus"); }));
    return Promise.all(jobs);
  }
  function swap(world) {
    now = world; next = null;
    if (!ctx) return;
    airTo(world);
    if (WORLDS.includes(music.want)) musicTo("base", 1.6);   // the base game's loop, or a world's, was on: this world's now
  }
  function letGo(world) {   // everything the other worlds brought (the yard stays)
    for (const w of WORLDS) {
      if (w === world || w === "base") continue;
      delete packs["tr_" + w];
      if (air.world !== w) delete air.buf[w];
      if (!music.playing[w]) delete musicTrack[w];
    }
    if (world === "base" || world === "nog") for (const m of ["bonus", "total"]) if (!music.playing[m] && music.want !== m) delete musicTrack[m];
  }
  function on(world) {
    if (!WORLDS.includes(world)) return;
    next = world; want(world); swap(world);
  }
  const heard = (type, fn) => document.addEventListener("world:" + type, e => { try { const to = (e.detail || {}).to; if (WORLDS.includes(to)) fn(to); } catch (err) { /* the game goes on without it */ } });
  heard("will", to => { next = to; want(to); });
  heard("cover", swap);
  heard("did", to => { next = null; setTimeout(() => { if (!next && now === to) letGo(to); }, 4000); });

  // a few seconds in: the yard's air, then the small packs, one after another
  function settleIn() {
    if (!air.world) airTo(now, 4);
    const list = window.MOBILE ? ["yard"] : ["yard", "santa"];
    list.reduce((p, k) => p.then(() => load(k)), Promise.resolve());
  }
  // the bonus menu's loop: fetched as the pointer nears its button, not with the page
  addEventListener("pointerover", function near(e) {
    if (!ctx || !e.target.closest || !e.target.closest("#bonusBtn")) return;
    removeEventListener("pointerover", near, true);
    fetchMusic("menu");
  }, true);

  window.SoundWorld = {
    cue, on, duck, musicFor, wire, out, vary, playing,
    has: n => !!CUES[n], names: () => Object.keys(CUES), ready: w => want(w).then(() => true, () => false),
    get world() { return now; },
    _music: () => duckM,
    _bufs: () => Object.assign({}, ...Object.entries(packs).map(([k, e]) => e.buf ? { ["pack:" + k]: e.buf } : {}), air.src ? { ["air:" + air.world]: air.src.buffer } : {}),   // (qa/soundtap.py)
  };
})();
