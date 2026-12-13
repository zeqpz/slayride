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

  function tile(sym, social) {
    return `<img class="ptile" src="assets/flat/${sym}.webp" alt="${esc(T(NAMES[sym], social))}" draggable="false">`;
  }
  // a special symbol's row: its tile, its name and id, and what it does
  const special = (sym, title, text, social, t) =>
    `<div class="prow">${tile(sym, social)}<div class="pname">${t(title)}<small>${sym}</small></div><div class="ptext">${t(text)}</div></div>`;

  /**
   * opts: { bet: integer 6dp, fmt(amount) -> string, social: bool, modeCost: { <mode key>: cost } }
   */
  function render(opts) {
    const { bet, fmt, social } = opts;
    const cost = opts.modeCost || {};
    const t = s => T(s, social);
    const money = mult => fmt(Math.round(mult * bet));

    const payRows = ORDER.map(sym => {
      const p = PAYS[sym];
      return `<div class="prow">
        ${tile(sym, social)}
        <div class="pname">${esc(t(NAMES[sym]))}<small>${sym}</small></div>
        <div class="pvals">
          ${TIERS.map((tier, i) => `<div><b>${tier}</b> ${x(p[i])} <em>${money(p[i])}</em></div>`).join("")}
        </div>
      </div>`;
    }).join("");

    const modeRows = MODES.map(m => {
      const key = m.keys.find(k => cost[k] > 0);
      if (!key) return "";
      return `<tr><td>${t(m.name)}</td><td>${x(cost[key])} <em>${money(cost[key])}</em></td><td>${t(m.what)} ${t("RTP ")}${RTP}.</td></tr>`;
    }).join("");

    const html = `
<section>
  <h4>${t("About the game")}</h4>
  <p>${t(`Slay Ride is a 7-reel, 5-row video slot with cluster pays and tumbling reels. A cluster is 5 or more matching symbols touching horizontally or vertically (diagonals do not count), anywhere on the board. Every cluster pays by its symbol and size (15 or more pays the top rate), times its multiplier; then the winning symbols clear, the symbols above fall, new ones drop in, and the new board is paid again. The values below are multiples of the total bet, shown at your current bet of ${fmt(bet)}.`)}</p>
  <div class="kvgrid">
    <div><span>RTP</span><b>${RTP}</b><small>${t("every mode")}</small></div>
    <div><span>${t("Max win")}</span><b>${x(MAX_WIN)}</b><small>${t("of the base bet")} · ${money(MAX_WIN)}</small></div>
    <div><span>${t("Volatility")}</span><b>${t("High")}</b><small>${t("the cell multipliers carry the big wins")}</small></div>
  </div>
  <p class="fine">${t("The expected return is calculated over many plays. A round's total win is capped at the max win; once the cap is reached the round ends and any remaining feature is void.")}</p>
</section>

<section>
  <h4>${t("Game modes")}</h4>
  <table class="modes">
    <tr><th>${t("Mode")}</th><th>${t("Cost")}</th><th>${t("What you get")}</th></tr>
    <tr><td>${t("Base game")}</td><td>${x(1)} <em>${money(1)}</em></td><td>${t("One spin. SANTA’S STASH, SNOWED IN and NAUGHTY LIST trigger naturally from FS Tokens and XFS Tokens.")}</td></tr>
    ${modeRows}
  </table>
  <p class="fine">${t("All are chosen from the Bonus panel, which shows the exact price at your bet before anything is charged; a buy asks you to confirm. NAUGHTY CHANCE and NOG BOMB, once activated, stay on until you turn them off. The max win applies to every mode.")}</p>
</section>

<section>
  <h4>${t("Paytable")}</h4>
  <p class="fine">${t("Pays by cluster size: 5 to 14, and 15 or more matching symbols touching horizontally or vertically. Multiples of the base bet (the bet level you picked) and the amount at your current bet, before the cluster's multiplier. There is no wild symbol.")}</p>
  <div class="paytable">${payRows}</div>
</section>

<section>
  <h4>${t("Cell multipliers")}</h4>
  <div class="prow"><div class="ptile multi"><span>x8</span><small>CELL</small></div><div class="pname">${t("Cell multipliers")}</div>
    <div class="ptext">${t(`Every cell has its own multiplier. It starts at x1 and doubles each time a win or a feature hits that cell, up to ${x(CELL_MAX)}. The multiplier belongs to the cell, not the symbol: whatever tumbles into the cell takes it on. A cluster's multiplier is the SUM of the multipliers of its cells that are at x2 or more; if none are, the cluster pays x1. In the base game the cells reset every spin; in SNOWED IN and NAUGHTY LIST they keep their multipliers for the whole bonus.`)}</div></div>
</section>

<section>
  <h4>${t("Feature symbols")}</h4>
  <p class="fine">${t("Cluster wins always come first: whenever the board holds a cluster, it is paid and the board refills before any feature fires. Only when no cluster is left does the next feature fire: all Christmas Bongs together, otherwise one Cracker or Gold Cracker, otherwise one Lighter (reel by reel, top to bottom). The board refills after each, and is checked for clusters again before the next feature. Feature symbols do not form clusters.")}</p>
  ${special("ZP", "Lighter", "Lights up its 3x3 area: its own cell and the 8 around it double their multipliers, and the paying symbols there burn - they clear, feeding their doubled multipliers into any cluster they were part of. Tokens keep their place but their cells still double. It does not appear in SANTA’S STASH.", social, t)}
  ${special("ST", "Cracker", "Scratches off one paying symbol that is on the board: every cell holding it doubles and burns, and so does the cracker's own cell. In SANTA’S STASH it collects every Ornament in its 8 neighbours, adding their values to its own, plus any collector there that activated on an earlier spin; with nothing to collect it is removed, otherwise it stays with its total.", social, t)}
  ${special("GT", "Gold Cracker", "Every paying symbol on the board doubles and burns, and so does the cracker's own cell. In SANTA’S STASH it collects every Ornament on the whole board, then doubles everything it collected.", social, t)}
  ${special("GP", "Christmas Bong", `The biggest single event - at most one per column. It rolls a multiplier: ${list(PUMP.DUSTING)}, ${list(PUMP.POWDER)}, ${list(PUMP.BLIZZARD)}, or HOT BOX. With a multiplier, every cell in its column gets it and the paying symbols in the column burn. HOT BOX: every cell in the column becomes a MAX cell, and any cluster touching a MAX cell pays the max win. Bongs in different columns fire together. In SANTA’S STASH it rolls ${x(2)} to ${x(64)} and multiplies every Ornament in its column and any collector there that has already collected; then it leaves.`, social, t)}
  ${special("FDA", "Ornaments", `SANTA’S STASH only. Sticky: green ${list(DROPS.green)}, gold ${list(DROPS.amber)}, red ${list(DROPS.red)}. A drop that grows changes colour: green under x5, gold from x5, red from x50.`, social, t)}
</section>

<section>
  <h4>${t("Scatters")}</h4>
  ${special("BS", "FS Token", "Appears anywhere. Exactly 3 in the base game (with no XFS Token) start SANTA’S STASH; 4 or more start SNOWED IN. Together with an XFS Token, any 3 or more tokens start NAUGHTY LIST. During SNOWED IN and NAUGHTY LIST, 3 or more on the board a free spin ends on add 5 free spins; in SANTA’S STASH, each one that lands adds 5 spins (5 more baubles). It does not form clusters and has no value of its own.", social, t)}
  ${special("DS", "XFS Token", "Darker and rare. 3 in the base game (or in a NAUGHTY CHANCE spin) start NAUGHTY LIST, and so do 3 or more tokens of both kinds together (unless 4 or more of them are FS Tokens: that is SNOWED IN). It does not form clusters and has no value of its own.", social, t)}
</section>

<section>
  <h4>${t("Bonuses")}</h4>
  <p><b>SANTA’S STASH</b> — ${t("Exactly 3 FS Tokens and no XFS Token, or bought. An Ornament collection game with a row of baubles that counts your spins left - one lit bauble per spin; no cell multipliers. It starts with 3 spins. Every spin uses one, and any spin that lands something new (a drop or a feature) sets it back to 3 if it was lower. An FS Token can land in an empty cell: it adds 5 spins on top, then leaves. The bonus ends when no spins are left. At the end you win the total of every drop left plus every collector's total, times the bet, capped at the max win.")}</p>
  <p><b>SNOWED IN</b> — ${t("4 or more FS Tokens, or bought. 10 free spins of the base game with sticky cell multipliers: a cell that reached x8 keeps x8 into the next spin and keeps growing.")}</p>
  <p><b>NAUGHTY LIST</b> — ${t("3 XFS Tokens, or 3 or more tokens of both kinds together (such as 2 FS Tokens and 1 XFS Token), or bought. 10 free spins with sticky cell multipliers, every cell starting at x4, and Christmas Bongs landing far more often. The biggest bonus in the game.")}</p>
  <p>${t("Re-triggers: in SNOWED IN and NAUGHTY LIST, a free spin that ends with 3 or more FS Tokens on the board adds 5 free spins (up to 60 free spins in all). In SANTA’S STASH, every FS Token that lands adds 5 spins (5 more baubles). No bonus can start inside another.")}</p>
  <p class="fine">${t("Bonuses are played at the bet of the triggering spin. Every round is decided in full the moment it is placed: if the connection drops, reload the game and the round is settled and paid.")}</p>
</section>

<section>
  <h4>${t("Santa’s Sacks")}</h4>
  <p>${t("Four of Santa’s sacks stand by the board: MINI, MINOR, MAJOR and MAX. Each pays a hidden prize, shown only when it bursts: MINI " + x(5) + " to " + x(20) + ", MINOR " + x(25) + " to " + x(100) + ", MAJOR " + x(125) + " to " + x(500) + " and MAX " + x(1000) + " to " + x(5000) + " the base bet. In every sack the smaller prizes are the more likely. The prizes are not shared pools: every round is independent, and nothing carries over from one round to the next.")}</p>
  <p>${t("On any spin a ? can drop onto the board - rarely in the base game, more often in the bonuses (every free spin of SNOWED IN and NAUGHTY LIST and every SANTA’S STASH spin has its own chance). It covers a cell without changing the symbol under it. When the spin's wins and features have played out, a highlight runs round the four sacks and stops on one. That sack bursts, and its prize is paid at once and added to the spin's win.")}</p>
  <p>${t("As you play, Santa tosses coins into the sacks: into MINI when a cluster pays or a Cracker collects, into MINOR when an FS Token lands, into MAJOR when an XFS Token lands, and into MAX when two tokens of one kind land together, when a spin wins " + x(10) + " or more, or when a sack bursts. No coin is tossed on a spin that triggers a bonus.")}</p>
  <p>${t("The coins and how full a sack looks are for show only. They do not change any prize or the chance of a sack bursting, they have no value, and they are not saved: every sack starts empty each time the game is opened. Before a sack bursts, Santa fills it up.")}</p>
  <p class="fine">${t("MINI is the most likely, MINOR rarer, MAJOR rarer still and MAX very rare. In the base game a ? bursts a sack on about 1 spin in 565, and every sack can burst there (MAX on about 1 spin in 100,000). Counting the bonuses those spins trigger, about 1 base round in 330 bursts MINI, 1 in 1,430 MINOR, 1 in 7,400 MAJOR and 1 in 95,000 MAX. MAX does not burst on NOG BOMB spins. Sack prizes count toward the max win of " + x(MAX_WIN) + ".")}</p>
</section>

<section>
  <h4>${t("How to play")}</h4>
  <table class="guide">
    <tr><td><b>${t("Spin")}</b></td><td>${t("The round arrow button at the right of the bar. Plays one round at the current bet; the spacebar does the same. While a round plays the button is locked, so a round can never be started twice; click the board to hurry the round along (every winning cluster is still shown in full).")}</td></tr>
    <tr><td><b>− / +</b></td><td>${t("Lowers or raises the bet through every level offered by the server. The Bonus panel has its own − / + for the same bet.")}</td></tr>
    <tr><td><b>${t("Bonus")}</b></td><td>${t("Opens the Bonus panel: buy a bonus (SANTA’S STASH, SNOWED IN, NAUGHTY LIST) or turn on a special spin (NAUGHTY CHANCE, NOG BOMB). The total charge is shown before you confirm; a special spin stays on - the bar shows its price a spin - until you turn it off on its card or the pill over the bar. The ✕ closes the panel.")}</td></tr>
    <tr><td><b>${t("Auto")}</b></td><td>${t("The play arrow button. Plays a chosen number of rounds one after another at the current bet (with NAUGHTY CHANCE or NOG BOMB on, at that spin's price). You confirm the number and the price a round before it starts; press it again to stop. It also stops when the balance can't cover the next round.")}</td></tr>
    <tr><td><b>${t("Rapid")}</b></td><td>${t("The lightning bolt button. Shortens the reel spin and win animations. Results are unaffected.")}</td></tr>
    <tr><td><b>${t("Info")}</b></td><td>${t("The three-line button. Opens this page: the rules, the paytable and your recent rounds.")}</td></tr>
    <tr><td><b>${t("Audio")}</b></td><td>${t("The speaker button. Opens the Sound and Music volume sliders. Slide one all the way left to silence it; with both at zero every sound in the game is off. Levels are remembered on this device.")}</td></tr>
    <tr><td><b>${t("Win / Balance")}</b></td><td>${t("The bar shows your balance in the token you are playing with, and the current round's win while there is one. The balance is always the amount the server reports.")}</td></tr>
  </table>
</section>

<section>
  <p class="legal">${t("© 2026 Smukiez · All rights reserved.")}</p>
  <p class="legal">${t("Malfunction voids all wins and plays. A consistent internet connection is required. In the event of a disconnection, reload the game to finish any uncompleted rounds. The expected return is calculated over many plays. The game display is not representative of any physical device and is for illustrative purposes only. Winnings are settled according to the amount received from the Remote Game Server and not from events within the web browser. TM and © 2026 Engine.")}</p>
</section>`;
    return html;
  }

  return { render, T, PAYS, TIERS, NAMES, RTP, MAX_WIN };
})();
