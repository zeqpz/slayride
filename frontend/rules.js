/* Game rules, paytable and UI guide — the content behind the (i) button.
 *
 * Falcos (FALCOS_DESIGN.md). Every number here must mirror the math's game_config.py in
 * math-sdk/games/falcos once it is published; the reviewer checks wins against this page, so it must
 * never drift from the paytable the books were generated with. The paytable is ONE table (PAYS,
 * with its cluster sizes in TIERS) - update it there and the page follows. The numbers below are the
 * design's draft. Pays are multiples of the TOTAL bet, per cluster, by cluster size.
 *
 * Social mode (Stake.us) forbids a list of gambling terms. Copy is written once in the
 * normal vocabulary and passed through T() which swaps the restricted words when the game
 * is loaded with social=true — see the jurisdiction-requirements guideline.
 */
const RULES = (() => {
  // Cluster sizes, one column each; the last is "15 or more".
  const TIERS = ["5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15+"];
  const PAYS = {   // symbol: one pay per TIERS column (x the base bet) - owner-approved table (FALCOS_DESIGN.md, config_fe_falcos.json)
    H1: [1, 1.5, 2, 2.5, 3, 5, 8, 15, 30, 60, 150],
    H2: [0.8, 1, 1.2, 1.5, 2, 4, 6, 12, 25, 50, 100],
    H3: [0.5, 0.8, 1, 1.2, 1.5, 3, 4.5, 10, 20, 40, 60],
    H4: [0.4, 0.5, 0.8, 1, 1.2, 2, 3, 5, 10, 20, 40],
    L1: [0.3, 0.4, 0.5, 0.8, 1, 1.5, 2.5, 4, 8, 15, 30],
    L2: [0.3, 0.4, 0.5, 0.6, 0.8, 1.2, 2, 3, 6, 12, 25],
    L3: [0.2, 0.3, 0.4, 0.5, 0.7, 1.1, 1.8, 2.8, 5.5, 11, 22],
    L4: [0.2, 0.3, 0.4, 0.5, 0.6, 1, 1.5, 2.5, 5, 10, 20],
    L5: [0.2, 0.2, 0.3, 0.4, 0.5, 0.9, 1.4, 2.2, 4.5, 9, 18],
  };
  const NAMES = {
    H1: "Brutus", H2: "Hooch", H3: "Stash Jar", H4: "Spiked Nog",
    L1: "A", L2: "K", L3: "Q", L4: "J", L5: "10",
    ZP: "Lighter", ST: "Cracker", GT: "Gold Cracker", GP: "Christmas Bong",
    FDG: "Ornament (green)", FDA: "Ornament (gold)", FDR: "Ornament (red)",
    BS: "FS Token", DS: "XFS Token",
  };
  const ORDER = ["H1", "H2", "H3", "H4", "L1", "L2", "L3", "L4", "L5"];
  const RTP = "96.50%", MAX_WIN = 50000;
  const CELL_MAX = 2048;
  // Gas Pump grades and Fuel Drop values (FALCOS_DESIGN.md)
  const PUMP = { DUSTING: [2, 4], POWDER: [8, 16], BLIZZARD: [32, 64] };
  const DROPS = { green: [0.2, 0.5, 1, 2, 3], amber: [5, 10, 15, 20], red: [50, 100, 250, 500] };
  // the bet modes (the math's mode keys), as the Bonus panel sells them
  const MODES = [
    { keys: ["chance"], name: "NAUGHTY CHANCE", what: "Base spins with about 1.7 times the chance of triggering any bonus. Once activated it stays on for every spin until you turn it off." },
    { keys: ["fillup"], name: "SANTA’S STASH", what: "Starts the SANTA’S STASH bonus." },
    { keys: ["premium"], name: "SNOWED IN", what: "Starts SNOWED IN: 10 free spins with sticky cell multipliers." },
    { keys: ["nitro"], name: "NOG BOMB", what: "Spins with every cell preloaded with a multiplier from x16 to x2048. No FS or XFS Token lands on a NOG BOMB spin, so it never triggers a bonus. Once activated it stays on for every spin until you turn it off." },
    { keys: ["midnight"], name: "NAUGHTY LIST", what: "Starts NAUGHTY LIST: 10 free spins with sticky cell multipliers, every cell starting at x4." },
  ];

  // Restricted phrase -> replacement, from Stake's jurisdiction-requirements table
  // (studio.engine.io/docs/approval-guidelines/jurisdiction-requirements). Three passes, the most specific first,
  // so that a sentence still says what it said (reviewer, 2026-11-30: "the original context and meaning of each
  // sentence remain unchanged"):
  //   SWEEPS_EXACT  a whole label with its own wording: the bonus button's "Buy" (over "Bonus": "buy bonus" is
  //                 "get bonus" in the table), and a card button with no room for more;
  //   SWEEPS_SAY    phrases of this game's own copy where a word-for-word swap would change the sentence
  //                 ("the new board is paid again" is not "the new board is won again"; a bet is a "play amount"
  //                 wherever it is an amount);
  //   SWEEPS        Stake's table itself, longer phrases first so "buy bonus" is swapped before "buy" gets at it.
  const SWEEPS_EXACT = { "buy": "get", "lower the bet": "lower the play" };
  const SWEEPS_SAY = [
    ["paying symbols", "win-table symbols"], ["paying symbol", "win-table symbol"],
    ["is paid again", "is checked for wins again"],
    ["it is paid and the board refills", "its win is awarded and the board refills"],
    ["is settled and paid", "is settled and any win is added to your balance"],
    ["is paid at once", "is awarded at once"], ["pays a jackpot", "awards a jackpot"],
    ["a buy asks you to confirm", "a bonus asks you to confirm"], ["buy a bonus", "get a bonus"],
    ["bet too high", "play amount too high"], ["current bet", "current play amount"], ["same bet", "same play amount"],
    ["your bet", "your play amount"], ["that bet", "that play amount"], ["the bet", "the play amount"],
  ];
  const SWEEPS = [
    ["be awarded to player's accounts", "appear in player's accounts"], ["place your bets", "come and play"],
    ["at the cost of", "for"], ["cost of", "can be played for"],
    ["pay table", "win table"], ["paytable", "win table"], ["payouts", "wins"], ["payout", "win"],
    ["buy bonus", "get bonus"], ["bonus buy", "bonus"], ["total bet", "total play"], ["win feature", "play feature"],
    ["pays out", "wins"], ["paid out", "won"], ["pay out", "win"],
    ["buying", "getting"], ["bought", "instantly triggered"], ["buy", "play"], ["purchase", "play"],
    ["betting", "playing"], ["rebet", "respin"], ["bets", "plays"], ["bet", "play"],
    ["gambling", "play"], ["gamble", "play"], ["wager", "play"], ["stake", "play amount"],
    ["cash", "coins"], ["money", "coins"], ["currency", "token"], ["credit", "balance"],
    ["funds", "balance"], ["fund", "balance"], ["deposit", "get coins"], ["withdraw", "redeem"],
    ["payer", "winner"], ["paying", "winning"], ["pays", "wins"], ["paid", "won"], ["pay", "win"],
    ["costs", "is played for"], ["cost", "amount"],
  ];
  // Each replacement word borrows the case of the word it replaces ("Buy Bonus" -> "Get
  // Bonus", "BET" -> "PLAY"), so headings and buttons keep their look.
  function recase(from, to) {
    const src = from.split(" "), out = to.split(" ");
    return out.map((w, i) => {
      const s = src[Math.min(i, src.length - 1)];
      if (s === s.toUpperCase() && /[A-Z]/.test(s)) return w.toUpperCase();
      if (s[0] === s[0].toUpperCase()) return w[0].toUpperCase() + w.slice(1);
      return w;
    }).join(" ");
  }
  const sweep = (text, table) => {
    let out = text;
    for (const [from, to] of table) {
      out = out.replace(new RegExp("\\b" + from.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "gi"), m => recase(m, to));
    }
    return out;
  };
  function T(text, social) {
    if (!social) return text;
    const s = String(text), core = s.trim(), whole = SWEEPS_EXACT[core.toLowerCase()];
    if (whole) return s.replace(core, recase(core, whole));
    return sweep(sweep(s, SWEEPS_SAY), SWEEPS);
  }

  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const x = v => "x" + (Number.isInteger(v) ? v : String(v));
  const list = a => a.map(x).join(" / ");

  // a symbol's picture, as the board draws it
  const pic = (sym, t) => `<img class="rs-pic" src="assets/flat/${sym}.webp" alt="${esc(t(NAMES[sym]))}" draggable="false">`;

  /**
   * The pages of the ledger (panels.js), as six tabs of blocks in reading order. panels.js measures the blocks and lays
   * them out on as many pages as the window needs; a block says how it may be divided:
   *   { p }                     a paragraph: may go on over the page, between two sentences
   *   { h, keep: true }         stays with the block after it (headings, a symbol's name with its text); open: starts a new page
   *   { h }                     stays whole
   *   { table: { head, rows, cls } }   may go on over the page between two rows; the head is written again
   *   { pays: true }            the paytable: panels.js picks its columns from the page's width (payTable)
   * opts: { bet: integer 6dp, fmt(amount) -> string, social: bool, modeCost: { <mode key>: cost }, history: rows | [] }
   */
  function book(opts) {
    const { bet, fmt, social } = opts;
    const cost = opts.modeCost || {};
    const t = s => T(s, social);
    const money = mult => fmt(Math.round(mult * bet));
    const h = (text, small) => ({ h: small ? `<h5>${t(text)}</h5>` : `<h4>${t(text)}</h4>`, keep: true });
    const p = (text, cls) => ({ p: t(text), cls });
    // a special symbol: its picture and name, then what it does
    const special = (sym, title, text) => [
      { h: `<div class="rs-sym">${pic(sym, t)}<h6>${t(title)}<small>${sym}</small></h6></div>`, keep: true }, p(text, "after")];
    const row = (...cells) => `<div class="rs-row" role="row">${cells.join("")}</div>`;

    const modes = MODES.map(m => {
      const key = m.keys.find(k => cost[k] > 0);
      return key ? { h: `<div class="rs-mode"><h6>${t(m.name)}</h6><b>${x(cost[key])} <em>${money(cost[key])}</em></b><p>${t(m.what)} ${t("RTP ")}${RTP}.</p></div>` } : null;
    }).filter(Boolean);
    const history = opts.history && opts.history.length ? [
      { ...h("Recent rounds"), open: true },   // (an opening of their own)
      p("Your last rounds on this device, in the token you are playing with. The balance shown in the game is always the amount the server reports.", "fine"),
      { table: { cls: "hist", label: t("Recent rounds"),
          head: row(...["When", "Mode", "Bet", "Win", "x"].map(c => `<span role="columnheader">${t(c)}</span>`)),
          rows: opts.history.map(r => row(`<span role="cell" class="w">${esc(r.when)}</span>`, `<span role="cell" class="m">${esc(t(r.mode))}</span>`,
            `<span role="cell" class="b">${r.bet}</span>`, `<span role="cell" class="${r.win ? "win" : "zero"}">${r.pays}</span>`, `<span role="cell" class="${r.win ? "win" : "zero"}">${r.x}</span>`)) } },
    ] : [];
    const how = (glyph, name, text) => ({ h: `<div class="rs-how"><i class="rs-key" aria-hidden="true">${KEYS[glyph]}</i><h6>${t(name)}</h6><p>${t(text)}</p></div>` });

    return [
      { id: "game", name: t("Game"), blocks: [
        h("About the game"),
        p(`Holly Haze is a 7-reel, 5-row video slot with cluster pays and tumbling reels. A cluster is 5 or more matching symbols touching horizontally or vertically (diagonals do not count), anywhere on the board. Every cluster pays by its symbol and size (15 or more pays the top rate), times its multiplier; then the winning symbols clear, the symbols above fall, new ones drop in, and the new board is paid again. The values below are multiples of the total bet, shown at your current bet of ${fmt(bet)}.`),
        { h: `<div class="rs-facts">
            <div><span>RTP</span><b>${RTP}</b><small>${t("every mode")}</small></div>
            <div><span>${t("Max win")}</span><b>${x(MAX_WIN)}</b><small>${t("of the base bet")} · ${money(MAX_WIN)}</small></div>
            <div><span>${t("Volatility")}</span><b>${t("High")}</b><small>${t("the cell multipliers carry the big wins")}</small></div>
          </div>` },
        p("The expected return is calculated over many plays. A round's total win is capped at the max win; once the cap is reached the round ends and any remaining feature is void.", "fine"),
        h("Game modes"),
        { h: `<div class="rs-mode"><h6>${t("Base game")}</h6><b>${x(1)} <em>${money(1)}</em></b><p>${t("One spin. SANTA’S STASH, SNOWED IN and NAUGHTY LIST trigger naturally from FS Tokens and XFS Tokens.")}</p></div>` },
        ...modes,
        p("All are chosen from the Bonus panel, which shows the exact price at your bet before anything is charged; a buy asks you to confirm. NAUGHTY CHANCE and NOG BOMB, once activated, stay on until you turn them off. The max win applies to every mode.", "fine"),
        ...history,
      ] },
      { id: "pays", name: t("Pays"), blocks: [
        h("Paytable"),
        p("Pays by cluster size: 5 to 14, and 15 or more matching symbols touching horizontally or vertically. Multiples of the base bet (the bet level you picked) and the amount at your current bet, before the cluster's multiplier. There is no wild symbol.", "fine"),
        { pays: true },
      ] },
      { id: "features", name: t("Features"), blocks: [
        h("Cell multipliers"),
        { h: `<div class="rs-sym"><span class="rs-pic rs-cell"><img src="assets/flat/L4.webp" alt="" draggable="false"><b class="multi" aria-hidden="true">x8</b></span><h6>${t("Cell multipliers")}</h6></div>`, keep: true },
        p(`Every cell has its own multiplier. It starts at x1 and doubles each time a win or a feature hits that cell, up to ${x(CELL_MAX)}. The multiplier belongs to the cell, not the symbol: whatever tumbles into the cell takes it on. A cluster's multiplier is the SUM of the multipliers of its cells that are at x2 or more; if none are, the cluster pays x1. In the base game the cells reset every spin; in SNOWED IN and NAUGHTY LIST they keep their multipliers for the whole bonus.`, "after"),
        h("Feature symbols"),
        p("Cluster wins always come first: whenever the board holds a cluster, it is paid and the board refills before any feature fires. Only when no cluster is left does the next feature fire: all Christmas Bongs together, otherwise one Cracker or Gold Cracker, otherwise one Lighter (reel by reel, top to bottom). The board refills after each, and is checked for clusters again before the next feature. Feature symbols do not form clusters.", "fine"),
        ...special("ZP", "Lighter", "Lights up its 3x3 area: its own cell and the 8 around it double their multipliers, and the paying symbols there burn - they clear, feeding their doubled multipliers into any cluster they were part of. Tokens keep their place but their cells still double. It does not appear in SANTA’S STASH."),
        ...special("ST", "Cracker", "Scratches off one paying symbol that is on the board: every cell holding it doubles and burns, and so does the cracker's own cell. In SANTA’S STASH it collects every Ornament in its 8 neighbours, adding their values to its own, plus any collector there that activated on an earlier spin; with nothing to collect it is removed, otherwise it stays with its total."),
        ...special("GT", "Gold Cracker", "Every paying symbol on the board doubles and burns, and so does the cracker's own cell. In SANTA’S STASH it collects every Ornament on the whole board, then doubles everything it collected."),
        ...special("GP", "Christmas Bong", `The biggest single event - at most one per column. It rolls a multiplier: ${list(PUMP.DUSTING)}, ${list(PUMP.POWDER)}, ${list(PUMP.BLIZZARD)}, or HOT BOX. With a multiplier, every cell in its column gets it and the paying symbols in the column burn. HOT BOX: every cell in the column becomes a MAX cell, and any cluster touching a MAX cell pays the max win. Bongs in different columns fire together. In SANTA’S STASH it rolls ${x(2)} to ${x(64)} and multiplies every Ornament in its column and any collector there that has already collected; then it leaves.`),
        ...special("FDA", "Ornaments", `SANTA’S STASH only. Sticky: green ${list(DROPS.green)}, gold ${list(DROPS.amber)}, red ${list(DROPS.red)}. A drop that grows changes colour: green under x5, gold from x5, red from x50.`),
      ] },
      { id: "bonuses", name: t("Bonuses"), blocks: [
        h("Scatters"),
        ...special("BS", "FS Token", "Appears anywhere. Exactly 3 in the base game (with no XFS Token) start SANTA’S STASH; 4 or more start SNOWED IN. Together with an XFS Token, any 3 or more tokens start NAUGHTY LIST. During SNOWED IN and NAUGHTY LIST, 3 or more on the board a free spin ends on add 5 free spins; in SANTA’S STASH, each one that lands adds 5 spins (5 more baubles). It does not form clusters and has no value of its own."),
        ...special("DS", "XFS Token", "Darker and rare. 3 in the base game (or in a NAUGHTY CHANCE spin) start NAUGHTY LIST, and so do 3 or more tokens of both kinds together (unless 4 or more of them are FS Tokens: that is SNOWED IN). It does not form clusters and has no value of its own."),
        h("Bonuses"),
        { p: `<b>SANTA’S STASH</b> — ${t("Exactly 3 FS Tokens and no XFS Token, or bought. An Ornament collection game with a row of baubles that counts your spins left - one lit bauble per spin; no cell multipliers. It starts with 3 spins. Every spin uses one, and any spin that lands something new (a drop or a feature) sets it back to 3 if it was lower. An FS Token can land in an empty cell: it adds 5 spins on top, then leaves. The bonus ends when no spins are left. At the end you win the total of every drop left plus every collector's total, times the bet, capped at the max win.")}` },
        { p: `<b>SNOWED IN</b> — ${t("4 or more FS Tokens, or bought. 10 free spins of the base game with sticky cell multipliers: a cell that reached x8 keeps x8 into the next spin and keeps growing.")}` },
        { p: `<b>NAUGHTY LIST</b> — ${t("3 XFS Tokens, or 3 or more tokens of both kinds together (such as 2 FS Tokens and 1 XFS Token), or bought. 10 free spins with sticky cell multipliers, every cell starting at x4, and Christmas Bongs landing far more often. The biggest bonus in the game.")}` },
        p("Re-triggers: in SNOWED IN and NAUGHTY LIST, a free spin that ends with 3 or more FS Tokens on the board adds 5 free spins (up to 60 free spins in all). In SANTA’S STASH, every FS Token that lands adds 5 spins (5 more baubles). No bonus can start inside another."),
        p("Bonuses are played at the bet of the triggering spin. Every round is decided in full the moment it is placed: if the connection drops, reload the game and the round is settled and paid.", "fine"),
      ] },
      { id: "sacks", name: t("Sacks"), blocks: [
        h("Santa’s Sacks"),
        { h: `<div class="rs-sacks">${[["mini", 5, 20], ["minor", 25, 100], ["major", 125, 500], ["max", 1000, 5000]].map(([k, lo, hi]) => `<div><i style="background-image:url('assets/sacks/${k}.webp')"></i><b>${k}</b><span>${x(lo)} - ${x(hi)}</span></div>`).join("")}</div>`, keep: true },
        p("Four of Santa’s sacks stand by the board: MINI, MINOR, MAJOR and MAX. Each pays a hidden prize, shown only when it bursts: MINI " + x(5) + " to " + x(20) + ", MINOR " + x(25) + " to " + x(100) + ", MAJOR " + x(125) + " to " + x(500) + " and MAX " + x(1000) + " to " + x(5000) + " the base bet. In every sack the smaller prizes are the more likely. The prizes are not shared pools: every round is independent, and nothing carries over from one round to the next."),
        p("On any spin a ? can drop onto the board - rarely in the base game, more often in the bonuses (every free spin of SNOWED IN and NAUGHTY LIST and every SANTA’S STASH spin has its own chance). It covers a cell without changing the symbol under it. When the spin's wins and features have played out, a highlight runs round the four sacks and stops on one. That sack bursts, and its prize is paid at once and added to the spin's win."),
        p("As you play, Santa tosses coins into the sacks: into MINI when a cluster pays or a Cracker collects, into MINOR when an FS Token lands, into MAJOR when an XFS Token lands, and into MAX when two tokens of one kind land together, when a spin wins " + x(10) + " or more, or when a sack bursts. No coin is tossed on a spin that triggers a bonus."),
        p("The coins and how full a sack looks are for show only. They do not change any prize or the chance of a sack bursting, they have no value, and they are not saved: every sack starts empty each time the game is opened. Before a sack bursts, Santa fills it up."),
        p("MINI is the most likely, MINOR rarer, MAJOR rarer still and MAX very rare. In the base game a ? bursts a sack on about 1 spin in 565, and every sack can burst there (MAX on about 1 spin in 100,000). Counting the bonuses those spins trigger, about 1 base round in 330 bursts MINI, 1 in 1,430 MINOR, 1 in 7,400 MAJOR and 1 in 95,000 MAX. MAX does not burst on NOG BOMB spins. Sack prizes count toward the max win of " + x(MAX_WIN) + ".", "fine"),
      ] },
      { id: "how", name: t("How to play"), blocks: [
        h("How to play"),
        how("spin", "Spin", "The round arrow button at the right of the bar. Plays one round at the current bet; the spacebar does the same. While a round plays the button is locked, so a round can never be started twice; click the board to hurry the round along (every winning cluster is still shown in full)."),
        how("bet", "− / +", "Lowers or raises the bet through every level offered by the server. The Bonus panel has its own − / + for the same bet."),
        how("bonus", "Bonus", "Opens the Bonus panel: buy a bonus (SANTA’S STASH, SNOWED IN, NAUGHTY LIST) or turn on a special spin (NAUGHTY CHANCE, NOG BOMB). The total charge is shown before you confirm; a special spin stays on - the bar shows its price a spin - until you turn it off on its card or the pill over the bar. The ✕ closes the panel."),
        how("auto", "Auto", "The play arrow button. Plays a chosen number of rounds one after another at the current bet (with NAUGHTY CHANCE or NOG BOMB on, at that spin's price). You confirm the number and the price a round before it starts; press it again to stop. It also stops when the balance can't cover the next round."),
        how("rapid", "Rapid", "The lightning bolt button. Shortens the reel spin and win animations. Results are unaffected."),
        how("info", "Info", "The three-line button. Opens this page: the rules, the paytable and your recent rounds."),
        how("audio", "Audio", "The speaker button. Opens the Sound and Music volume sliders. Slide one all the way left to silence it; with both at zero every sound in the game is off. Levels are remembered on this device."),
        how("purse", "Win / Balance", "The bar shows your balance in the token you are playing with, and the current round's win while there is one. The balance is always the amount the server reports."),
        p("© 2026 Smukiez · All rights reserved.", "legal"),
        p("Malfunction voids all wins and plays. A consistent internet connection is required. In the event of a disconnection, reload the game to finish any uncompleted rounds. The expected return is calculated over many plays. The game display is not representative of any physical device and is for illustrative purposes only. Winnings are settled according to the amount received from the Remote Game Server and not from events within the web browser. TM and © 2026 Engine.", "legal"),
      ] },
    ];
  }

  // The paytable for these symbols: a column each, a row per cluster size; in every cell the multiple and what it is worth.
  function payTable(syms, opts, cls) {
    const t = s => T(s, opts.social), money = m => opts.fmt(Math.round(m * opts.bet));
    return { cls: "pays " + (cls || ""), tag: "table", label: t("Paytable"),
      head: `<tr><th scope="col"><span class="sr">${t("Cluster size")}</span></th>${syms.map(s => `<th scope="col">${pic(s, t)}<span>${esc(t(NAMES[s]))}</span></th>`).join("")}</tr>`,
      rows: TIERS.map((tier, i) => `<tr><th scope="row">${tier}</th>${syms.map(s => `<td><b>${x(PAYS[s][i])}</b> <em>${money(PAYS[s][i])}</em></td>`).join("")}</tr>`) };
  }
  // the widest amount in it, so the page can tell how many columns fit
  const payWidest = opts => Math.max(...ORDER.flatMap(s => PAYS[s]).map(m => opts.fmt(Math.round(m * opts.bet)).length));

  // the bar's own signs, for How to play: one 24-unit box, one line weight
  const k = d => `<svg viewBox="0 0 24 24" focusable="false">${d}</svg>`;
  const KEYS = {
    spin: k(`<path d="M19.3 12.7A7.4 7.4 0 1 1 17.1 6.7"/><path d="M17.9 2.9v4.5h-4.5"/>`),
    bet: k(`<path d="M3 12h7M14 12h7M17.5 8.5v7"/>`),
    bonus: k(`<path d="M4 10h16v10H4zM3 6.6h18V10H3zM12 6.6V20M12 6.4C9 6.4 7 5.4 7.4 3.8c.5-1.900 3.800-.9 4.600 2.600.8-3.500 4.100-4.500 4.600-2.600.4 1.600-1.600 2.600-4.600 2.600"/>`),
    auto: k(`<path class="f" d="M7.600 4.600v14.800L20 12z"/>`), rapid: k(`<path class="f" d="M13.400 3.400 5.800 13.400h5.400L10 20.600l8.200-10.400h-5.600z"/>`),
    info: k(`<path d="M4.500 6.600h15M4.500 12h15M4.500 17.400h15"/>`),
    audio: k(`<path class="f" d="M3.200 9.200h3.400L11.400 5v14l-4.800-4.200H3.200z"/><path d="M15.200 8.800a4.600 4.600 0 0 1 0 6.400M18.400 5.600a9 9 0 0 1 0 12.800"/>`),
    purse: k(`<circle cx="12" cy="12" r="8"/><path d="M12 7.200v9.600M8 10l8 4M16 10l-8 4"/>`),
  };

  return { book, payTable, payWidest, T, PAYS, TIERS, ORDER, NAMES, RTP, MAX_WIN };
})();
