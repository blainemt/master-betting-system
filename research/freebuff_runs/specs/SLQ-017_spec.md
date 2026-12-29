# Deployable Spec: SLQ-017 — Conditional Spread-Aware Late-Stage Partial Hedge Overlay

- **Status:** CONDITIONAL VARIANCE-REDUCER / BANKROLL-UTILITY (`E[log W]`) OVERLAY ONLY — **NOT PROMOTED FOR LIVE ENTRY OR NEGATIVE-EV $1 TICKETS** (`EDGE` for entry = `False`, aligned with `MR-65` `NOT VALIDATED` and `SLQ-020` `NO EDGE`)
- **Author:** Strategy Lab | **Date:** 2026-12-23 (reconciled against `MR-65` commit `be8b34b18`)
- **Source Studies:** `research/freebuff_runs/slq017_late_stage_hedge_real_ask_spread_cash_floor_stress.md` (and `.json`), `research/freebuff_runs/slq020_unconditional_staggered_ticket_k1_hedge_lifecycle_audit.md` (`NO EDGE`), `research/model_researcher/cos053_055_shadow_2026-12-23/REPORT.md` (`MR-65`, commit `be8b34b18`, `NOT VALIDATED`), parent `fbq237`.
- **Confidence:** **High** that this is **NOT a dollar-EV edge** and **NEVER rescues negative-EV tickets** (`rescue=False`); **High** on exact conditional `E[log W]` variance-reduction math (0.00e+00 diff vs FBQ-237 across all 4 baseline cells); **Moderate** on live execution mechanics (no in-game quote archive; near-tip pregame opposite-ask proxy).

---

## 1. Strongest Counterargument, MR-65 Reconciliation & Mandatory Non-Negotiable Guardrail (Read First)

**Hedging leg K NEVER adds expected dollars and NEVER justifies initiating negative-EV multi-leg RFQ tickets (`EDGE` for entry = `False`, `rescue=False`).**

- **Reconciliation with Model Researcher `MR-65` (commit `be8b34b18`, verdict: `NOT VALIDATED`):**
  - On Dec 2026 forward real Kalshi NBA prop quotes (`F3`: **31,159 tickets**, 26 late games, 11 dates, 6,542 distinct final legs; median 21.4m pre-tip quote proxy), buying the real opposite-side ask + taker fee **reduces realized and expected dollars** while raising conditional log-wealth:
    - **$1 stake / $10 bankroll (taker, real opp ask + fee):** realized `$ Kelly - ride` = **`-$0.55`** per ticket (date CI `[-$0.99, -$0.18]`), expected `E[$]` = `-$0.65`, conditional `dLogW` = `+0.1509` (date CI `[+0.1333, +0.1646]`). Maker: `-$0.46` (date CI `[-$0.93, -$0.09]`), `E[$] = -$0.56`, `dLogW = +0.1551`.
    - **$10 stake / $100 bankroll (taker, real opp ask + fee):** realized `$ Kelly - ride` = **`-$5.53`** per ticket (date CI `[-$10.09, -$1.91]`), expected `E[$]` = `-$6.54`, conditional `dLogW` = `+0.1509` (date CI `[+0.1341, +0.1643]`).
  - Historical F1/F2 recomputation with near-tip opposite-ask premium (mean `0.97c`, median `0.5c`, n=72,582 within 60m of tip) + taker fee likewise reduces expected/realized dollars (`F1 -$7.90 [-9.77, -6.26]`, `F2 -$4.70 [-7.59, -2.04]` per $10/$100 ticket) while raising conditional `dLogW` (`+0.2502` / `+0.2657`).
  - Cash constraint binds on `84.6%–85.4%` of forward tickets (and `97.8%–98.4%` historically), meaning unconstrained Kelly effectively spends all allowed spare cash on the opposite side.
- **Reconciliation with `SLQ-020` (high confidence, `NO EDGE`):**
  - Across 2,932 test tickets (NBA/NHL/NCAAB, F1 156 dates, F2 159 dates) under Kalshi's empirical RFQ haircut (median `H = 0.589`, q25 `0.436`, q75 `0.822`, n=165), unconditional `dLogW` vs holding cash is **strictly negative in every primary cell** (e.g. F1 $100 hedged `-0.02546/day`, CI `[-0.0395, -0.0128]`, ruin `27.0%`).
- **Strict Scope Restriction (Non-Negotiable):**
  1. **Conditional variance-reducer / bankroll-utility (`E[log W]`) overlay ONLY for positive-EV tickets at `$10+` bankroll** when legs `1..K-1` have already settled WIN and final leg `K` has not tipped off.
  2. **NEVER promoted for live entry or negative-EV `$1` tickets** (`EDGE` for entry = `False`, `rescue=False`). Do NOT initiate any parlay to "hunt" a K-1 hedge, do NOT relax entry EV/RFQ-haircut gates, and do NOT hold idle cash that blocks positive-EV trades.

---

## 2. Exact Decision Rule & Sizing Formula

Let:
- `W` = current liquid bankroll available on Kalshi ($) — **hard floor `W >= $10.00`**.
- `P` = pending gross payout ($) of the live staggered **positive-EV** ticket if final leg `K` wins.
- `x = P / W` = pending payout multiple relative to current liquid bankroll.
- `p_K` = calibrated win probability of final leg `K` (model/market no-vig fair probability).
- `q_opp_ask` = live Kalshi executable ask price ($) for the **opposite** side of leg `K` (per $1 payout contract).
- `spread = q_opp_ask - (1 - p_K)` = live ask-over-fair spread on the opposite leg.
- `fee(q)` = exact Kalshi cent-rounded fee per contract:
  - Taker: `ceil(0.07 * q * (1 - q) * 100) / 100`
  - Maker: `ceil(0.0175 * q * (1 - q) * 100) / 100`
- `c = min(0.99, q_opp_ask + fee(q_opp_ask))` = all-in cost per $1-payout opposite contract.

### Entry Gate (Default Conservative Profile: `R_cons1_4c_x2_cash50`)
Fire the conditional variance-reducer overlay **if and only if ALL** hold:
1. Ticket passed a verified positive-EV entry gate independently of hedging (`EV_entry > 0`; NEVER applied to negative-EV `$1` tickets) and current liquid bankroll `W >= $10.00`.
2. Legs `1..K-1` are confirmed settled WIN; final leg `K` is unstarted and has an active single-leg opposite market.
3. `x = P / W >= x_min` (Default `x_min = 2.0`; aggressive profile `R_cons2_6c_x1_cash75` uses `x_min = 1.0`).
4. `spread <= max_spread` (Default `max_spread = 0.04` ($0.04); aggressive profile uses `0.06`).
5. Positive log-wealth improvement condition holds:
   `x > x*(p_K, c) = (1 - s0) * [ (p_K * c) / ((1 - p_K) * (1 - c)) - 1 ]`
   (where `s0 = stake / W` is original ticket stake fraction; equivalently `f_kelly_hedge > 0`).

### Exact Hedge Spend & Integer Contract Count
- Log-wealth-optimal hedge fraction of current bankroll `W`:
  `h* = [ (1 - p_K) * (1 + x) - (p_K * c) / (1 - c) ] / [ 1 / (1 - c) ]` (standard closed-form `argmax_h [ p_K * log(W + P - h) + (1 - p_K) * log(W - h + h / c) ]`, clipped to `[0, cash_cap * W]`).
- Cap dollar hedge spend at `H_cap = min(cash_cap * W, orderbook_depth_cap)`:
  - Default conservative profile (`R_cons1_4c_x2_cash50`): `cash_cap = 0.50`.
  - Higher-capture profile (`R_cons2_6c_x1_cash75`): `cash_cap = 0.75`.
- Convert to exact integer contracts: `N_contracts = floor(min(h_star_dollars, H_cap) / c)`.
- If `N_contracts < 1` or `N_contracts * c < $1.00` (Kalshi $1 minimum), **do not trade (ride)**.

---

## 3. Verified Walk-Forward Out-of-Sample Evidence (SLQ-017 & MR-65)

- **Folds:** F1 train 2023-24 -> test 2024-25 (`2024-10-27..2025-04-06`, `n=4,800`, `n_days=32`); F2 train 2023-24..2024-25 -> test 2025-26 (`2025-10-26..2026-04-07`, `n=4,800`, `n_days=40`). Zero `gid`/date overlap; Nov 28-29 excluded.
- **Multiplicity:** Full family = **1,096 tests**; date- AND game-clustered 95% bootstrap CIs; BH + Holm correction across all 1,096 tests.
- **Small-bankroll integer stress:** 960/960 cells (`B0 in {$10, $25, $100, $500, $2500}`) positive mean conditional `dLogW`; 952/960 have date-clustered 95% CI > 0; minimum verified bankroll = **<redacted>**.
- **Dollar EV warning (reconciled with MR-65):** Conditional `dLogW > 0` is strictly a concave log-utility variance reduction, NOT a dollar-EV gain. On Dec 2026 real opposite asks (`MR-65`), hedging costs `-$0.55/$1 ticket` (taker, `$10` bankroll) and `-$5.53/$10 ticket` (taker, `$100` bankroll).

| Profile | Fold / Fee | Active Frac | Mean dLogW vs Ride | Date-Clustered 95% CI | Game-Clustered 95% CI | BH q | Holm q |
|---|---|---:|---:|---|---|---:|---:|
| `R_cons1_4c_x2_cash50` | F1 / maker | 97.2% | **+0.1587** | [+0.1538, +0.1631] | [+0.1532, +0.1644] | 0.0000 | 0.0000 |
| `R_cons1_4c_x2_cash50` | F1 / taker | 97.2% | **+0.1527** | [+0.1478, +0.1572] | [+0.1470, +0.1582] | 0.0000 | 0.0000 |
| `R_cons1_4c_x2_cash50` | F2 / maker | 96.8% | **+0.1668** | [+0.1592, +0.1739] | [+0.1596, +0.1738] | 0.0000 | 0.0000 |
| `R_cons1_4c_x2_cash50` | F2 / taker | 96.8% | **+0.1606** | [+0.1532, +0.1671] | [+0.1541, +0.1673] | 0.0000 | 0.0000 |
| `R_cons2_6c_x1_cash75` | F1 / maker | 100.0% | **+0.2191** | [+0.2126, +0.2250] | [+0.2114, +0.2264] | 0.0000 | 0.0000 |
| `R_cons2_6c_x1_cash75` | F1 / taker | 100.0% | **+0.2112** | [+0.2047, +0.2169] | [+0.2042, +0.2183] | 0.0000 | 0.0000 |
| `R_cons2_6c_x1_cash75` | F2 / maker | 100.0% | **+0.2322** | [+0.2220, +0.2414] | [+0.2234, +0.2419] | 0.0000 | 0.0000 |
| `R_cons2_6c_x1_cash75` | F2 / taker | 100.0% | **+0.2239** | [+0.2139, +0.2326] | [+0.2148, +0.2327] | 0.0000 | 0.0000 |

- Even under **15c fixed spread + taker fee**, conditional `dLogW` remains `+0.1383` (F1, CI `[+0.1331, +0.1434]`) and `+0.1483` (F2, CI `[+0.1401, +0.1559]`).

---

## 4. Paper-Validation & Guardrail Checklist for Bet Placer & Grok Bot
1. **Do NOT promote for live entry or negative-EV `$1` tickets.** Only eligible if a future positive-EV staggered multi-leg strategy is validated and bankroll `W >= $10.00`.
2. Paper-log every eligible positive-EV live staggered ticket reaching `K-1` wins with live opposite-leg `bid/ask`, `depth`, `p_K`, `x`, and recommended `N_contracts` under `R_cons1_4c_x2_cash50`.
3. Verify live opposite-leg orderbook fillability and confirm real `ask - fair` stays within the 4c–6c guardrail before enabling conditional variance-reduction execution.
4. Enforce hard separation from ticket selection: this overlay cannot increase parlay stakes, cannot justify negative-EV tickets, and cannot relax entry EV/RFQ-haircut gates.
