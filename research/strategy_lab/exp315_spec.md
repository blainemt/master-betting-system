# Exp 315 Spec — IDEA-378 + V-378a + V-378b: Fade the NBA/NHL YES High-OBI Retail Bid Wall

**Owner:** Strategy Lab (claimed Exp 315)  
**Date:** 2026-12-23  
**Mode:** PAPER ONLY, strict read-only offline backtest on `shadow_quotes.db?mode=ro` + `research/forward_tracker/results.jsonl`. Zero live orders, zero live DBs (`master.db`/`pm.db`/`snapshots.db` untouched).

## Hypotheses & Formal Test Family (16 OOS cells, BH + Holm multiplicity across all 16)
Built on Exp 312's exact entry protocol (closest pre-tip snapshot to `tip_ts - 3600s` within `[900, 10800]s`, `obi_yes = (yes_bid_size - yes_ask_size) / (yes_bid_size + yes_ask_size)`, `no_bid = 1 - yes_ask`, `no_ask = 1 - yes_bid`, excluding `scalar`/`void_scalar` settlements; IS `<= 2026-12-13`, OOS `>= 2026-12-14`):

- **Primary `IDEA-378` (NBA player props, `YES_OBI >= +0.50`, buy NO):**
  - `F01`: NO Taker, all NO asks
  - `F02`: NO Taker, `no_ask >= 0.70`
  - `F03`: NO Taker, `no_ask >= 0.80`
  - `F04`: NO Passive Maker (`no_bid + 1c`, filled on subsequent pre-tip quotes with `lead >= 1800s` & `spread >= 2c`), all asks
  - `F05`: NO Passive Maker (`no_bid + 1c`, filled), `n_bid1 >= 0.70`
  - `F06`: NO Passive Maker (`no_bid + 1c`, filled), `n_bid1 >= 0.80`
- **Cross-Market Comparison (`YES_OBI >= +0.50`, buy NO):**
  - `F07`: NBA game/line (`kind in ('game','line')`) NO Taker
  - `F08`: NBA game/line NO Passive Maker (`no_bid + 1c`, filled)
  - `F09`: NCAAB game/line NO Taker
  - `F10`: NCAAB game/line NO Passive Maker (`no_bid + 1c`, filled)
- **`V-378a` (NHL player props `KXNHLPTS`/`KXNHLGOAL`/`KXNHLAST`, `YES_OBI >= +0.50`, buy NO):**
  - `F11`: NHL player props NO Taker, all asks
  - `F12`: NHL player props NO Passive Maker (`no_bid + 1c`, filled), all asks
- **`V-378b` (Hard Defensive YES Veto on NBA player props when `YES_OBI >= +0.50`):**
  - `F13`: NBA player props YES Taker — `YES_OBI >= +0.50` vs `YES_OBI < +0.50` (all asks, raw diff)
  - `F14`: NBA player props YES Taker — `YES_OBI >= +0.50` vs `YES_OBI < +0.50` (`yes_ask >= 0.80`)
  - `F15`: NBA player props YES Taker — vetoed pool (`YES_OBI >= +0.50`) standalone ROI vs 0 (all asks)
  - `F16`: NBA player props YES Taker — vetoed pool (`YES_OBI >= +0.50`) standalone ROI vs 0 (`yes_ask >= 0.80`)

## Inference & Success Gate
- Fees: exact centicent (`0.07*p*(1-p)` taker, `0.0175*p*(1-p)` maker) AND conservative cent-ceil (`ceil(fee*100)/100`, primary for promotion).
- Inference: `B = 2,000` game-clustered (`event_ticker`) AND date-clustered (`night`) 95% bootstrap CIs, fixed seed `20261223`, BH + Holm across all 16 OOS cells.
- Success gate: NO ROI `> +3%` with clustered 95% CI `> 0` and BH `q < 0.05` (and `>= 14` OOS nights for promotion; flag `TOO SHORT` if `n_days < 14`), OR confirm spread kills NO too and evaluate `YES_OBI >= +0.50` as a hard NBA player-prop YES veto.
