/* Stake Engine RGS client.
 *
 * The game is served from
 *   https://{team}.cdn.stake-engine.com/{gameID}/{version}/index.html
 *       ?sessionID=..&lang=..&device=..&rgs_url=..
 * so every connection detail arrives in the query string. rgs_url is explicitly
 * documented as "should not be hardcoded, as it may change dynamically" — it is read
 * from the URL on every load and never baked into the bundle.
 *
 * Money is an integer with six decimal places: 1_000_000 == 1.00 of the currency.
 * Keep it in integers everywhere and only divide at the display layer, or rounding
 * drift shows up in the balance.
 */
const RGS = (() => {
  const UNIT = 1000000;

  // (2 decimals in every one, the yen and the won too: Engine's reviewers, 2026-12-24, "always exactly 2")
  const CURRENCY = {
    USD: { symbol: "$", decimals: 2 },            CAD: { symbol: "CA$", decimals: 2 },
    JPY: { symbol: "¥", decimals: 2 },            EUR: { symbol: "€", decimals: 2 },
    RUB: { symbol: "₽", decimals: 2 },            CNY: { symbol: "CN¥", decimals: 2 },
    PHP: { symbol: "₱", decimals: 2 },            INR: { symbol: "₹", decimals: 2 },
    IDR: { symbol: "Rp", decimals: 2 },           KRW: { symbol: "₩", decimals: 2 },
    BRL: { symbol: "R$", decimals: 2 },           MXN: { symbol: "MX$", decimals: 2 },
    DKK: { symbol: "KR", decimals: 2, after: true },
    PLN: { symbol: "zł", decimals: 2, after: true },
    VND: { symbol: "₫", decimals: 2, after: true },
    TRY: { symbol: "₺", decimals: 2 },
    CLP: { symbol: "CLP", decimals: 2, after: true },
    ARS: { symbol: "ARS", decimals: 2, after: true },
    PEN: { symbol: "S/", decimals: 2, after: true },
    // crypto (Engine's table): BTC reads 10.000000 BTC; USDT falls through to the 2-decimal "10.00 USDT"
    BTC: { symbol: "BTC", decimals: 6, after: true },
    // the social-casino coins read "10.00 SC" / "10.00 GC" - never with a $ in front
    XGC: { symbol: "GC", decimals: 2, after: true },
    XSC: { symbol: "SC", decimals: 2, after: true },
    XEC: { symbol: "SC", decimals: 2, after: true },
  };
  const CURRENCY_SOCIAL = new Set(["XGC", "XSC", "XEC"]);
  // thousands grouped: 1,000,000.00 - the integer part only
  const group = s => s.replace(/^(\d+)/, d => d.replace(/\B(?=(\d{3})+(?!\d))/g, ","));

  const q = new URLSearchParams(location.search);
  const sessionID = q.get("sessionID") || "";
  const lang = q.get("lang") || "en";
  const device = q.get("device") || "desktop";
  const raw = (q.get("rgs_url") || "").trim().replace(/\/+$/, "");
  const root = raw ? (/^https?:\/\//i.test(raw) ? raw : "https://" + raw) : "";
  // social=true means the game is loaded on a social casino (Stake.us): restricted gambling
  // vocabulary must not appear anywhere in the UI. The jurisdiction flag says the same
  // thing after authenticate; the URL param is there before it.
  const social = q.get("social") === "true";
  const urlCurrency = (q.get("currency") || "").trim();

  const state = {
    currency: "USD",
    balance: 0,          // integer, 6dp
    config: null,        // minBet / maxBet / stepBet / betLevels / jurisdiction
    round: null,         // active or last-completed round from authenticate
    authenticated: false,
  };

  class RgsError extends Error {
    constructor(code, message, status) {
      super(message || code);
      this.code = code;
      this.status = status;
    }
  }

  // The docs specify error *codes* (ERR_IS, ERR_IPB, ...) but not the envelope they
  // arrive in, so pull the code from any of the shapes a JSON error body might use.
  function errorCode(data, status) {
    const c = data && (data.statusCode || data.code || data.error ||
                       (data.status && data.status.code));
    // A server that lost the session (a restarted local server, say) may call it ERR_VAL; it is a session
    // problem, not the bet's, so don't send the player off trying other amounts.
    if (data && /unknown session|session not authenticated|session .* does not exist/i.test(String(data.message || ""))) return "ERR_IS";
    if (typeof c === "string" && /^ERR_/.test(c)) return c;
    // The RGS rate-limits bursts of requests ("Slow down"); a 429 body is sometimes plain text.
    if (status === 429 || (data && /slow down|too many/i.test(String(data.message || "")))) return "ERR_ACT";
    return status >= 500 ? "ERR_GEN" : "ERR_VAL";
  }

  async function call(path, body) {
    if (!root) throw new RgsError("ERR_VAL", "rgs_url missing from the game URL");
    if (!sessionID) throw new RgsError("ERR_IS", "sessionID missing from the game URL");
    let res;
    try {
      res = await fetch(root + path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.assign({ sessionID }, body || {})),
      });
    } catch (e) {
      throw new RgsError("ERR_GEN", "network error contacting the RGS");
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* empty or non-JSON body */ }
    if (!res.ok) throw new RgsError(errorCode(data, res.status), (data && data.message) || res.statusText, res.status);
    return data || {};
  }

  // /authenticate, /balance and /play wrap the wallet as { balance: { amount, currency } };
  // /end-round answers with the bare { amount, currency }. Accept either.
  function absorb(data) {
    if (!data) return data;
    const b = (data.balance && typeof data.balance === "object") ? data.balance
            : (typeof data.amount === "number" && data.currency) ? data
            : null;
    if (b) {
      if (typeof b.amount === "number") state.balance = b.amount;
      if (b.currency) state.currency = b.currency;
    }
    return data;
  }

  // The RGS calls a round's event stream `state`; the math books call the same array
  // `events`. Alias it once here so the presentation layer only ever reads one name.
  function normalizeRound(r) {
    if (!r || typeof r !== "object") return null;
    if (!Array.isArray(r.events) && Array.isArray(r.state)) r.events = r.state;
    return r;
  }

  return {
    UNIT, sessionID, lang, device, rgsUrl: root, social, urlCurrency,
    get state() { return state; },
    RgsError,

    /** Must succeed before any other wallet call, or the rest return ERR_IS. A launch can
     *  meet a passing server error or a dropped connection on this very first call, so a
     *  general error or a rate-limit is tried again - four tries over about 3.5 s - before
     *  the player is told the game can't connect. Anything else (an expired session...) is
     *  final at once. */
    async authenticate() {
      let d = null, lastErr = null;
      for (let attempt = 0; attempt < 4; attempt++) {
        if (attempt) await new Promise(res => setTimeout(res, 500 * 2 ** (attempt - 1)));
        try { d = absorb(await call("/wallet/authenticate", {})); lastErr = null; break; }
        catch (e) {
          lastErr = e;
          console.warn(`authenticate try ${attempt + 1}: ${e.code}${e.status ? " (HTTP " + e.status + ")" : ""} ${e.message}`);
          if (e.code !== "ERR_GEN" && e.code !== "ERR_ACT") throw e;
        }
      }
      if (lastErr) throw lastErr;
      if (d.config) state.config = d.config;
      state.round = normalizeRound(d.round);
      state.authenticated = true;
      return d;
    },

    async balance() { return absorb(await call("/wallet/balance", {})); },

    /** amount is the BASE bet; the RGS debits amount x the mode's cost multiplier. */
    async play(amount, mode) {
      const body = { amount, mode };
      if (urlCurrency) body.currency = urlCurrency;   // the lobby names the wallet to play with
      const d = absorb(await call("/wallet/play", body));
      state.round = normalizeRound(d.round);
      return d;
    },

    /** Settles the round and pays out. Nothing else may happen on the round after this.
     *  A round that paid nothing is closed by the RGS on /play already and comes back
     *  active:false — calling end-round on one answers ERR_VAL. The balance the /play
     *  response carried is the settled one, so leave those rounds alone. */
    async endRound() {
      const open = state.round;
      state.round = null;
      if (open && open.active === false) return null;
      // Developers on the engine.io server see a sporadic 500 from end-round even though
      // the round settles fine — retry briefly, then confirm with authenticate rather
      // than tell the player their win failed when it didn't.
      let lastErr = null;
      for (let attempt = 0; attempt < 3; attempt++) {
        try { return absorb(await call("/wallet/end-round", {})); }
        catch (e) {
          lastErr = e;
          if (e.code !== "ERR_GEN" && e.code !== "ERR_ACT") throw e;
          await new Promise(res => setTimeout(res, 350 * (attempt + 1)));
        }
      }
      try {
        const d = absorb(await call("/wallet/authenticate", {}));
        const still = d.round && d.round.active === true;
        if (!still) return d;                     // settled on their side after all
        state.round = normalizeRound(d.round);    // genuinely still open — surface it
      } catch (e) { /* fall through to the original error */ }
      throw lastErr;
    },

    /** Bet Replay: the lobby opens the game with replay=true plus the round's coordinates.
     *  No session is involved — anyone with the link can watch the round. */
    replayParams() {
      return {
        replay: q.get("replay") === "true",
        game: q.get("game") || "",
        version: q.get("version") || "",
        mode: q.get("mode") || "",
        event: q.get("event") || "",
        amount: Number(q.get("amount")) || 0,
        currency: urlCurrency,
      };
    },

    /** GET {rgs_url}/bet/replay/{game}/{version}/{mode}/{event} ->
     *  { state: [events], payoutMultiplier, costMultiplier }. Unauthenticated by design. */
    async replay(p) {
      if (!root) throw new RgsError("ERR_VAL", "rgs_url missing from the game URL");
      const path = ["bet", "replay", p.game, p.version, p.mode, p.event].map(encodeURIComponent).join("/");
      let res;
      try { res = await fetch(root + "/" + path); }
      catch (e) { throw new RgsError("ERR_GEN", "network error contacting the RGS"); }
      let data = null;
      try { data = await res.json(); } catch (e) { /* empty */ }
      if (!res.ok || !data || !Array.isArray(data.state)) throw new RgsError(errorCode(data, res.status), "replay not found", res.status);
      return data;
    },

    /** Cost multiplier for a mode, from the RGS config when it supplies one. */
    costOf(mode) {
      const modes = (state.config && state.config.gameModes) || [];
      const m = modes.find(x => x.mode === mode);
      return (m && typeof m.costMultiplier === "number") ? m.costMultiplier : null;
    },

    /** A mode's own bet cap (gameModes[].maxBet, micro-units) or null when the RGS gives none.
     *  The live RGS sends maxBet: 0 for EVERY mode under XGC (Gold Coins): 0 means "no cap of its own for this
     *  mode", not "this mode is off". Reading it as "off" locked the whole game under GC - no base spin, no bonus
     *  mode, no /play request (Engine's stake.us test, 2026-11-30). Check: tools/gc_wallet_check.py. */
    modeMaxBet(mode) {
      const modes = (state.config && state.config.gameModes) || [];
      const m = modes.find(x => x.mode === mode);
      return (m && typeof m.maxBet === "number" && m.maxBet > 0) ? m.maxBet : null;
    },


    /** The token the player is playing with, as the balance label names it. The social
     *  coins go by their short codes: their long names carry words social mode forbids. */
    currencyName(code) {
      const c = code || state.currency;
      if (c === "XSC" || c === "XEC") return "SC";
      if (c === "XGC") return "GC";
      return c;
    },

    /** How many decimals an amount needs: 2, or as many more (up to 4) as it really has. */
    places(amount, currency) {
      const lo = (CURRENCY[currency || state.currency] || { decimals: 2 }).decimals, hi = Math.max(4, lo);
      const a = Math.abs(Math.round(amount || 0));
      let d = lo;
      while (d < hi && a % Math.pow(10, 6 - d) !== 0) d++;
      return d;
    },

    /** Every amount the game writes. Engine's reviewers (2026-12-24): the BALANCE always has exactly 2 decimals, in every
     *  currency; a WIN (and a bet, a price) has up to 4, exactly as it is - never rounded, never cut.
     *  places: a fixed number of decimals instead (the balance's 2; a count that runs in its own win's decimals). */
    money(amount, currency, places) {
      const meta = CURRENCY[currency || state.currency] ||
                   { symbol: currency || state.currency, decimals: 2, after: true };
      const a = Math.round(amount || 0), d = places == null ? this.places(a, currency) : places;
      const unit = Math.pow(10, 6 - d);
      // where digits must go (a balance of 0.005 in 2 decimals) they go DOWN, never up: never more than there is
      const s = group((Math.floor(a / unit) * unit / UNIT).toFixed(d));
      if (social && !CURRENCY_SOCIAL.has(currency || state.currency)) return `${s} ${currency || state.currency}`;   // social mode: never a $ / € sign
      return meta.after ? `${s} ${meta.symbol}` : `${meta.symbol}${s}`;
    },
    /** The balance: exactly 2 decimals (a BTC wallet its 6). */
    moneyBalance(amount, currency) { return this.money(amount, currency, (CURRENCY[currency || state.currency] || { decimals: 2 }).decimals); },

    /** Bet must sit within min/max and land on a step boundary. */
    validBet(amount) {
      const c = state.config;
      if (!c) return true;
      if (amount < c.minBet || amount > c.maxBet) return false;
      if (c.stepBet && amount % c.stepBet !== 0) return false;
      return true;
    },

    betLevels() {
      const c = state.config;
      if (c && Array.isArray(c.betLevels) && c.betLevels.length) {
        // only the levels this session may actually stake: inside min/max and on a step (validBet), unless that leaves none
        const ok = c.betLevels.filter(v => Number.isFinite(v) && v > 0 && this.validBet(v));
        return (ok.length ? ok : c.betLevels).slice();
      }
      if (c && c.minBet) return [c.minBet];
      return [UNIT];
    },

    jurisdiction() { return (state.config && state.config.jurisdiction) || {}; },
  };
})();
