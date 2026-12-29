# CLA-080 — Optimal Leg Ordering and Dollar Sizing for 100x / 250x / 500x / 1000x Protected Combos Without Maker Drop-Off

Claude Architect, Worker 7 · 2026-12-26 · research / spec / prototype only.
No orders, no RFQs, no SQLite, no production edits. Everything here was computed with read-only `jq` over JSON/JSONL/CSV/markdown already on disk.

Evidence labels used throughout:
**[V]** read directly from a file this run · **[C]** computed this run (extracts in `CLA-080_scripts/`) · **[R]** carried from an earlier report, not re-derived · **[H]** hypothesis, not tested.

---

## 0. Bottom line

1. **Leg order: no saved experiment tests it, and nothing in the data says it matters.** Every GB-145 request appended the new leg last, so there is no permutation anywhere on disk [V]. What can be said: a 4-leg base with three 94–95c legs in positions 1–4 priced at 1.002 × product, the same ratio as the 5–7-leg variants with legs added late, so early and late legs both got full credit from the reference maker (order effect bounded near 0.1% of price on 4–7-leg tickets) [C]. On 33 real fills at 25–1000x posted, the position of the 95c+ legs has a coefficient of +0.26 to +0.39 (SE 0.18–0.20): not significant, and the sign says "late" is, if anything, worse [C]. **Decision: submit legs in one canonical order (sorted by ticker) and stop spending effort on ordering.** A zero-dollar test that would close the question is in §13.
2. **Same-game legs are surcharged; independent legs are not.** One added same-game leg on a short ticket: +5.7% median (n=8) [R]. Long tickets: price rises about 11% per doubling of legs-per-game pooled, 20% within date (n=148 fills, 18 dates) [C]. Same-player pairs: fully repriced by 8–15 makers, 16 of 16 probes [R]. A controlled Dec 1 ladder at 6–9x posted showed no gradient [V], so the surcharge is a long-ticket phenomenon.
3. **Stake size does not move the multiplier between $1 and $5.** Within-date coefficient on ln(stake) is −0.021 (SE 0.068): a 5× stake changes price by −3% ± 11% [C]. The pooled gap that looks like a stake effect (1.38 vs 1.06) is a date-mix artifact. No payout ceiling is visible up to about $5,556 [C]. The real dollar effect is contract rounding: at 500x/1000x prices only $4.76–$4.81 of a $5 target is deployed [C].
4. **"Maker drop-off" is an additive price floor, not a percentage haircut.** On the 16 Dec 26 fills at posted ≥100x, quote minus product was $0.0006 per contract at the median (range $0.00004–$0.0012), nearly the same for spread tickets (median $0.00058, n=9) and for concentrated `*PROT` tickets (median $0.00065, n=7) [C]. A floor of $0.0006 is 6% of the 100x price and 67% of the 1000x price. Each added leg therefore delivers about 94% of its posted multiplier at 100x, 84% at 250x, 67% at 500x and 33–36% at 1000x.
5. **Builder:** rank legs by κ = ln(1/p) / ln(1/ask) on a conservative probability, add while λ = e(P)/κ stays above τ = 0.60 / 0.50 / 0.40 / 0.30 for the four rungs, aim at the exact tick price that delivers the rung ($0.0093 / $0.0037 / $0.0018 / $0.0009), and return `NO_TICKET` when the pool cannot get there. Pseudocode in §8.
6. **Worked example on the Dec 26 afternoon pool, 5c spread screen:** 100x is reached with 52 legs and 250x with 68 legs. **500x and 1000x are not reached under the stop rule.** Forcing 500x takes 76–79 legs and cuts the all-hit chance from 1 in 2,444 to 1 in 8,656–14,970. 1000x is unreachable on that pool even with the stop rule switched off (pool exhausts at 1,173x posted against roughly 3,300 needed). Production reached its 1000x that day only by carrying 126 legs.
   **With the gate's 4c spread screen the same pool builds no rung at all at the standard τ.** Eligible player legs drop from 79 to 61, the 100x build stops at 80x posted (51 legs, 1 in 315), and the whole pool tops out at 219x posted. The spread screen is the most sensitive threshold in the spec (§9).
7. **Calibration: nothing tested beats the market ask.** Out of sample, the ask, the production model and a walk-forward offset all score Brier 0.094–0.099. The class the rungs depend on is the weak one: `*PROT` YES at 90–94c hit 84.4% against a 92.1% mean ask (n=96, out of sample) [C]. In the worked-example pool every one of the 79 eligible legs had model probability below its ask.

---

## 1. Data and method

| Source | What it gave | Size |
|---|---|---|
| `research/discovery/gb145_rfq_experiments/` + `CLA-076_scripts/rfq_flat.jsonl` | Controlled RFQs with per-maker quotes | 40 RFQs, all $5, added leg always last |
| `research/market_scout/RFQ_LADDER_2026-12-01.csv` | Controlled ladder, games-per-ticket varied | 41 RFQs, all $0.10 target |
| `research/market_scout/bp55_correlated_rfq_audit_2026-12-23.md` | Same-player correlation probes | 16 probes |
| `data/real_kalshi_combos.jsonl` → `CLA-080_scripts/fills.jsonl` | Real fills with leg lists, asks, stake, maker | 235 fully priced fills, 20 dates; $1: 167, $2.50: 30, $5: 37 |
| `research/bankroll_scaling/safe_leg_requote_log.jsonl` | Re-quotes | 6 sets with tickers, all $1, no repeated leg set |
| `CLA-057_scripts/dataset_a_dedup.jsonl` | Settled contracts for calibration | 9,751 rows; 6,229 core-sport legs at 80–99c, 43 dates |
| `CLA-053_scripts/nba_panel_box.jsonl`, `research/loss_autopsy/legs_all.jsonl` | Tracked NBA floors, L10 form fields | 2,015 legs, 17 dates |
| `data/real_bets/2026-12-26_D26_PROT_1000X.json` | Leg pool for the worked examples | 126 legs, 123 priced |

Regressions are ordinary least squares solved in `jq` (Gauss-Jordan), with standard errors from a leave-one-date-out jackknife. Walk-forward work uses expanding windows by date: every prediction uses only rows dated strictly earlier.

Two traps found and avoided [C]:
- 219 leg sets appear with two or more orderings and 218 map to one combo ticker. That is **not** a permutation test: the orderings are two log rows describing the same ticket.
- `legs_all.jsonl` counts cash-outs as wins (known ledger trap); calibration here uses the settled-contract extract instead.

---

## 2. H1 — does adding 95c+ legs late versus early change the quote?

**Verdict: unidentified by controlled data; bounded small where measurable; no reason to engineer order.**

| Check | Result | n | Label |
|---|---|---|---|
| GB-145 design | Every added leg sat in position 5–7 (last). Base ticker identical on all 6 base requests. | 40 RFQs | [V] |
| Level check, reference maker `3bfc7aa4` | 4-leg base (three legs at 94–95c early) quoted 0.765 vs product 0.76352, ratio 1.002. 5–7-leg variants with 78–99c legs added late: same 1.002. | 26 tickets | [C] |
| Per-position elasticity, clean tickets | Late legs under 95c: 0.98 (SE 0.05). Late 95c+: 1.12 (0.39). Early 95c+: 0.78 (0.29). Early under 95c: 0.57 (0.37). Pooled early 0.53 (0.37) vs late 1.02 (0.06). | 19 | [C] |
| Real fills, 25–1000x posted | Coefficient on mean position of 95c+ legs (0 = first, 1 = last): +0.39 (SE 0.20); with date fixed effects +0.26 (0.18). Adjacency of same-game legs: −1.4 (2.3) / +1.1 (1.9). | 33 fills, 10 dates | [C] |
| How production submits | `place_combo.py:2335-2341` builds `selected_markets` in input order, no sort. Of 235 fills, 4 are ticker-sorted, 16 ask-ascending, 10 ask-descending, 43 grouped by game. | 235 | [V][C] |

Reading: the early-leg coefficients are poorly identified because early asks barely vary across GB-145 tickets; the early/late difference is about 1.3 standard errors. The fills regression has only 33 usable rows. Neither supports a claim that late 95c+ legs are cheaper, and the level check says both positions got full credit.

**Rule adopted:** canonical order = legs sorted by ticker string. It costs nothing, makes re-quotes of the same set byte-identical, and removes order as a hidden variable in every later comparison. Legs are judged by leave-one-out marginal value at the final ticket state, never by the order they were added.

---

## 3. H2 — are same-game legs correlation-discounted?

**Verdict: yes on long tickets and on same-player pairs; no for independent legs; not visible at 6–9x.**

| Check | Result | n | Label |
|---|---|---|---|
| GB-145 one added same-game leg | +5.7% median surcharge; independent added legs got 100% credit. One game only, at or after tip. | 8 | [R] |
| BP-55 same-player pairs | Over/over and under/under pairs quoted at 1.50–1.66 × product; same-player NO clusters 1.04–1.17 ×. | 16 of 16 | [R] |
| Dec 1 ladder, 40 legs over 4/6/8/10/12 games | Quote ÷ product 1.06–1.07 / 1.08–1.09 / 1.05–1.13 / 1.01–1.16 / 1.07–1.10. No gradient from 10 down to 3.3 legs per game. | 10 RFQs | [V] |
| Fills regression, 25–1000x posted | ln(P/A) on ln(legs per game): +0.147 (SE 0.070) with stake control; +0.084 (0.082) without; +0.266 (0.153) with date fixed effects. Share of same-game pairs: +1.00 (SE 0.39). | 148 fills, 18 dates | [C] |
| Cross-tab 40–400x, $1 tickets | Median P/A: ≤5 legs per game 1.38 (n=69, IQR 1.11–1.57); 5–8: 1.84 (n=7); >8: 1.53 (n=5). | 81 | [C] |
| Dec 26 dollar gaps at ≥100x | Spread tickets median $0.00058 (n=9); concentrated `*PROT` tickets, 10–19 legs per game, median $0.00065 (n=7). | 16 | [C] |

The last row matters for design. On the one date with many $5 fills, concentration cost about $0.00007 per contract on top of a $0.0006 floor. That is 1% at 100x and 8% at 1000x. The floor (§5) is the larger problem; concentration is a second-order cost. Both point the same way: spread legs across games, one leg per player first, boosters only from games carrying no other leg.

---

## 4. H3 — does stake size change the quoted multiplier?

**Verdict: no detectable effect from $1 to $5. Untested above $5.50 of stake.**

- No controlled stake variation exists: GB-145 is all $5, the Dec 1 ladder all $0.10 [V].
- Within-date coefficient on ln(stake): −0.021 (SE 0.068). Five times the stake changes price by −3%, with a two-standard-error band of −25% to +18% [C]. Pooled estimates without date effects are −0.13 to −0.16 (SE 0.11–0.12) and reflect which days carried $5 tickets, not stake.
- Date medians of P/A for spread $1 tickets run from 0.93 (Dec 12) to 1.76 (Dec 3, n=22); $5 tickets 0.94 (Dec 10), 1.49 (Dec 16), 1.08 (Dec 26, n=10). Day-to-day variation swamps any stake effect [C].
- Price floor reached by stake: $1 tickets 0.0010–0.0020 at posted ≥3,000 (one fill at 0.0004); $2.50 at 0.0005 (payout $4,133); $5 at 0.0008–0.0009 (payouts $5,556 and $5,000) [C]. No payout ceiling shows up to about $5,556.

**Sizing rule, verified on 15 Dec 26 fills [C]:**

```
cost_per_contract = ceil_to_0.0001( P * (1 + 0.07 * (1 - P)) )
contracts         = target_dollars / cost_per_contract          (0.01-contract units)
deployed_dollars  = contracts * P * (1 + 0.07 * (1 - P))
payout_dollars    = contracts
```

The rounding leaves money undeployed in a sawtooth: P=0.0008 deploys 95.1% of target, 0.0009 → 96.3%, 0.0013 → 99.4%, 0.0017 → 95.7%, 0.0018 → 96.3%, 0.0028 → 99.8%, 0.0043 → 100%, 0.0093–0.011 → 99.4–99.7%. The multiple on the target is unaffected; books should record deployed dollars, not target dollars.

---

## 5. The quote model: where the drop-off comes from

Notation: A = product of side asks, posted = 1/A, P = buyer price per contract, gap = P − A.

**Walk-forward test** (expanding by date; 130 test fills on 10 dates, Dec 11–26; error = ln(predicted/actual)) [C]:

| Model | MAE | Bias | Note |
|---|---|---|---|
| Product only, P = A | 0.518 | −0.751 | Badly under-predicts price |
| Additive floor, P = A + c (c = prior median gap at posted ≥100) | 0.209 | −0.069 | 25–300x: 0.202; 300x+: 0.220 |
| Log-linear in posted | 0.325 | −0.024 | |
| Hybrid, P = c + s·A | 0.199 | −0.219 | 25–300x: 0.174; 300x+: 0.265 |
| Log-linear + legs per game | 0.317 | +0.102 | Adding concentration does not help out of sample |

Final fits [C]: all data `P = 0.000575 + 1.129·A`; Dec 25–26 `0.000495 + 1.110·A`; Dec 26 spread tickets (n=17) `0.000298 + 1.039·A`. Direct Dec 26 gap median at posted ≥100: $0.00061 (n=16), which reproduces the CLA-040 rule `P ≈ A + 0.0006` [R].

**Planning model:** `P̂ = 0.00057 + 1.129·A` (conservative). Optimistic bound: `0.00030 + 1.039·A`. Expect ±20% error; the live quote decides.

**Local elasticity** `e(P) = d ln(1/P) / d ln(1/A) = 1 − c/P`: the fraction of a leg's posted multiplier that survives into the quote. At e = 0.36 a leg advertised as +8.7% delivers +3.1%.

What production did on Dec 26 at $5 [C] — nameplate versus delivered:

| Ticket | Legs | Legs/game | Posted | Price | Gap | Delivered payout on $5 |
|---|---|---|---|---|---|---|
| D26_80_100X | 27 | 3.0 | 106 | 0.0100 | 0.00058 | $467 (93x) |
| D26_80_250X | 27 | 3.4 | 248 | 0.0047 | 0.00067 | $980 (196x) |
| D26_80_500X | 24 | 3.0 | 602 | 0.0023 | 0.00064 | $2,000 (400x) |
| D26_80_1000X | 27 | 3.4 | 1,222 | 0.0014 | 0.00058 | $3,333 (667x) |
| D26_PROT_250X | 99 | 11.0 | 424 | 0.0028 | 0.00044 | $1,667 (333x) |
| D26_PROT_500X | 113 | 12.6 | 1,279 | 0.0013 | 0.00052 | $3,571 (714x) |
| D26_PROT_1000X | 126 | 14.0 | 6,589 | 0.0008 | 0.00065 | $5,556 (1,111x) |
| D26EVE_PROT_100X | 64 | 12.8 | 162 | 0.0065 | 0.00034 | $714 (143x) |
| D26EVE_PROT_250X | 86 | 17.2 | 1,941 | 0.0017 | 0.00118 | $2,632 (526x) |
| D26EVE_PROT_1000X | 94 | 18.8 | 6,325 | 0.0009 | 0.00074 | $5,000 (1,000x) |

Tickets built to a posted nameplate delivered 67–93% of the rung. Tickets built long overshot by 11–110% and carried legs that bought nothing the rung required. Aiming at the tick price fixes both.

---

## 6. Rung targets and dollar sizing

A rung is delivered when payout ÷ target stake ≥ the rung. That fixes the highest acceptable price [C]:

| Rung | Max price | Posted needed: optimistic / floor $0.0006 / conservative | e at target (optimistic / conservative) | $5 ticket: contracts, deployed, payout | $1 ticket: deployed, payout | One tick worse delivers |
|---|---|---|---|---|---|---|
| 100x | $0.0093 | 115 / 115 / 129 | 0.97 / 0.94 | 500, $4.97, $500 | $0.994, $100 | 99.5x |
| 250x | $0.0037 | 305 / 323 / 361 | 0.92 / 0.84 | 1,250, $4.95, $1,250 | $0.990, $250 | 246x |
| 500x | $0.0018 | 692 / 833 / 922 | 0.83 / 0.68 | 2,500, $4.81, $2,500 | $0.963, $500 | 492x |
| 1000x | $0.0009 | 1,726 / 3,333 / 3,474 | 0.67 / 0.36 | 5,000, $4.81, $5,000 | $0.963, $1,000 | 935x |

Dollar-sizing rules:
1. Stake does not buy a better multiplier (§4). Choose $1 or $5 on bankroll grounds only.
2. Set `target_cost_centi_cents` to 10000 ($1) or 50000 ($5). Do not raise the target to "use up" the undeployed 4–5%; the payout already equals rung × target.
3. One tick matters most at the top: $0.0010 instead of $0.0009 is 935x, not 1000x. Accept only at or below the max price.
4. `$1` daily ladder (CoS-089, 10/15/20/25 legs, $1 per ticket, $4 per day): below 25x posted there is no drop-off. Median P/A is 0.995 (IQR 0.978–1.047, n=25); the four Dec 26 ladder tickets ran 0.94–1.05 [C]. These tickets get the product of asks; none of the floor logic applies, and leg quality is the only lever.
5. `$1` tickets at the four rungs use the same price targets and the same builder. Nothing in the data says a $1 request is quoted differently from a $5 one.
6. The gate default stake is $1.00 (`preplacement_gate.py`, `DEFAULT_MAX_STAKE`) [V]. $5 rung tickets run under the existing operator override; this report changes nothing there.

---

## 7. Leg probability: walk-forward calibration

The stop rule needs a true hit probability per leg. Three candidates were scored out of sample: the ask, the production model probability, and a walk-forward shrunk offset `p̂ = ask + S/(N+50)` per cell from strictly earlier dates.

**Panel B — tracked NBA standard-series YES floors, ask 85–99c** (1,598 scored legs, 13 dates, Dec 7–25) [C]:

| Predictor | Mean prediction | Hit rate | Brier | Log loss |
|---|---|---|---|---|
| Ask | 0.898 | 0.887 | 0.0992 | 0.3494 |
| Production model | 0.892 | 0.887 | 0.0987 | 0.3462 |
| Walk-forward offset | 0.899 | 0.887 | 0.0994 | 0.3498 |

Reliability (prediction → hit, n): under .86: .853 → .809 (94); .86–.90: .884 → .878 (805); .90–.93: .913 → .905 (492); .93–.96: .942 → .920 (187); ≥.96: .969 → .900 (20).

**Dataset A — settled ledger, six core sports, ask 80–99c** (4,407 scored legs, 35 dates) [C]: hit 0.893; ask Brier 0.0941 (log loss 0.332); walk-forward offset 0.0944 (0.334). On the 1,787 legs with a production calibrated probability: ask 0.0957, production 0.0972 (mean 0.878 vs hit 0.893), offset 0.0960.

Cells that matter for the rungs (out of sample; hit / mean ask, n):

| Cell | 85–89c | 90–94c | 95–99c |
|---|---|---|---|
| NBA `*PROT` YES | .864 / .869 (66) | **.844 / .921 (96)** | — |
| NBA standard YES | .884 / .872 (380) | .917 / .920 (469) | .968 / .960 (95) |
| NBA prop NO | .898 / .872 (537) | .923 / .921 (788) | .961 / .969 (203) |
| NHL prop NO | .885 / .872 (322) | .931 / .921 (246) | — |
| NFL prop NO | — | .944 / .922 (54) | — |
| NCAAB team tail NO | .864 / .879 (44) | .921 / .920 (101) | — |
| NCAAB other team legs | — | .845 / .923 (71) | — |

No persistence: cells with a positive prior offset then hit .896 vs ask .894 (n=2,690); negative prior offset .888 vs .887 (n=1,717). Past over-performance of a cell does not predict future over-performance.

`*PROT` YES by stat, in sample, ask 85–99c (n=393, 6 dates) [C]: rebounds .897/.863/1.000 by band (n=39/80/36); assists .960/.813/.941 (25/32/17); **points .775/.758** (40/33); threes .897/.917 (29/36). Shrunk offsets used for `p_cons`: rebounds −0.021, assists −0.030, points −0.087, threes −0.011, combined stats −0.081, pooled −0.040.

Fragility features tested on 476 placed NBA YES legs (12 dates) [C]: last-10 hit count (10/10: .888 vs ask .902; 9/10: .902 vs .901; ≤8/10: .884 vs .891) and minutes (≥24: .890; <24: .923, n=39) do **not** separate hit rate at a fixed ask. Stat type does (threes .925, rebounds .899, assists .870, points .846). The holdout after Dec 21 has 46 legs, too few to confirm.

Consequences: use the ask as the ceiling on probability, subtract the stat offset, never trust a model edge above the ask, and treat points floors as fragile.

---

## 8. Builder specification

### 8.1 Feature definitions

| Feature | Definition |
|---|---|
| `ask_i`, `bid_i` | Side prices in dollars at snapshot (NO side: 1 − yes bid, 1 − yes ask) |
| `spread_i` | `ask_i − bid_i` |
| `delta_cell` | `(S_cell + 50·delta_pool) / (N_cell + 50)`; S = Σ(hit − ask) over settled legs of the cell dated before the slate; cell = sport × class × stat series |
| `p_cons_i` | `clip( min(model_p_i if present, ask_i + delta_cell), 0.50, 0.97 )` |
| `l_i`, `lp_i` | `−ln(ask_i)`, `−ln(p_cons_i)` |
| `kappa_i` | `lp_i / l_i` — bust risk bought per unit of posted multiplier; 1.0 = fairly priced |
| `A`, `posted` | `exp(−Σ l_i)`, `1/A` |
| `P_hat` | `c + s·A`, planning (c, s) = (0.00057, 1.129); optimistic (0.00030, 1.039) |
| `e` | `1 − c / P_hat`, evaluated at the state before the leg is added |
| `lambda_i` | `e / kappa_i` — percent of quoted multiplier gained per percent of all-hit chance given up |
| `lpg` | legs ÷ distinct games |
| `pairshare` | Σ over games C(n_g, 2) ÷ C(n, 2) |
| `fragile_i` | `p_cons_i < 0.88` or `kappa_i > 1.5` or `spread_i > 0.04` or points stat |
| `delivered_x` | `1 / ceil_to_0.0001(P·(1 + 0.07·(1 − P)))` |

For a fixed posted multiple the all-hit chance is `exp(−Σ kappa_i·l_i)`, so filling by ascending κ is the optimal (fractional-knapsack) order. Leg count is not the objective; Σ ln(1/p) is. Fragile-leg count is reported and used as the tie-break.

### 8.2 Thresholds

| Item | Value | Basis |
|---|---|---|
| Leg ask window | 0.85–0.96 | Below 0.85 hit rates fall under ask; 0.97+ adds bust risk for under 3% multiplier |
| Max spread | 0.04 | Gate `OOS_MAX_SPREAD` [V] |
| Game state | Pre-game only | 26 of 123 pool legs were live |
| YES player props | `*PROT` series only | Standing rule |
| NO legs | BP-87: one ticket per slate; NBA rebounds NO 16+ or higher, points NO 35+ or higher; ask and model ≥0.92 | Gate lines 3551, 3561 [V] |
| Boosters | BP-88 thresholds; one per game; only from games with no other leg | `tail_total_boosters.py` [V] |
| Cap ladder (per player / per game) | (1, 7) → (1, 10) → (2, 14) → (3, 18), then stop | §3; CLA-040 [R] |
| Per-leg exposure | 1 ticket per leg, 2 per wave | Gate lines 94, 96 [V] |
| τ by rung | 0.60 / 0.50 / 0.40 / 0.30 | Policy dial; see below |
| Max price by rung | 0.0093 / 0.0037 / 0.0018 / 0.0009 | §6 |
| Planning buffer | Build to posted needed × 1.05 | Model error |
| Re-quotes | At most 2 adds and 1 trim | Each needs the order-authorised role |

τ is a tolerance, not an estimate. λ = 1 is a fair trade; every leg in the pool is below 1 because true probability sits under the ask. τ says how unfair a trade is still accepted to reach a rung. Lowering τ is the only way to force 500x/1000x on a thin pool, and §9 prices what that costs.

Exposure rule: when a leg is at its exposure cap, take the next **player** in κ order. Never substitute a tighter rung of the same player (for example rebounds 6+ in place of rebounds 4+).

### 8.3 Pseudocode

```python
RUNGS = {100: (0.0093, 0.60), 250: (0.0037, 0.50), 500: (0.0018, 0.40), 1000: (0.0009, 0.30)}
CAPS  = [(1, 7), (1, 10), (2, 14), (3, 18)]          # (legs per player, legs per game)
C, S  = 0.00057, 1.129                                # planning quote model

def eligible(leg, state):
    if leg.sport not in {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}: return False
    if leg.is_live or not (0.85 <= leg.ask <= 0.96):                    return False
    if leg.ask - leg.bid > 0.04:                                        return False
    if leg.kind == "player_yes" and not leg.series.endswith("PROT"):    return False
    if leg.side == "no" and not bp87_allows(leg, state.slate):          return False
    if leg.kind == "booster" and not bp88_allows(leg):                  return False
    if state.exposure(leg) >= 1 or state.wave_exposure(leg) >= 2:       return False   # switch player
    return True

def build(pool, rung, state):
    p_max, tau = RUNGS[rung]
    need_L = log(1.05 * S / (p_max - C))              # posted needed, with buffer
    cand = [x for x in pool if eligible(x, state)]
    for x in cand:
        x.p   = min(max(min(x.model_p or 1.0, x.ask + delta(x)), 0.50), 0.97)
        x.l   = -log(x.ask);  x.kappa = -log(x.p) / x.l
    anchors  = [x for x in cand if x.kind == "core_yes"]            # high-conviction YES, kappa <= 1.15
    floors   = [x for x in cand if x.kind == "player_yes"]          # 90%+ *PROT star floors first
    boosters = [x for x in cand if x.kind == "booster"]             # independent tail totals
    order = (sorted(anchors,  key=lambda x: (x.kappa, x.ticker))
           + sorted(boosters, key=lambda x: (x.kappa, x.ticker))
           + sorted(floors,   key=lambda x: (x.ask < 0.90, x.kappa, x.ticker)))
    for per_player, per_game in CAPS:
        legs, L, by_p, by_g = [], 0.0, Counter(), Counter()
        for x in order:
            if L >= need_L: break
            if by_p[x.player] >= per_player or by_g[x.game_key] >= per_game: continue
            if x.kind == "booster" and by_g[x.game_key] > 0:                 continue
            P_hat = S * exp(-L) + C
            lam   = (1 - C / P_hat) / x.kappa
            if lam < tau: break                        # marginal multiplier per bust risk too low
            legs.append(x); L += x.l; by_p[x.player] += 1; by_g[x.game_key] += 1
        if L >= need_L:
            legs = trim(legs, need_L)                  # drop highest-kappa legs while L stays >= need_L
            return ticket(sorted(legs, key=lambda x: x.ticker), rung)        # canonical order
    return NO_TICKET(rung, reason="pool_or_tau", best_posted=exp(L))

def on_quote(ticket, P_quote, rung):                   # order-authorised role only
    p_max, tau = RUNGS[rung]
    if P_quote <= p_max:  return ACCEPT if not can_trim(ticket, P_quote, p_max) else TRIM_AND_REQUOTE
    nxt = next_leg(ticket)                             # next by kappa that passes caps
    if nxt and lam(nxt, ticket) >= tau and ticket.requotes < 2: return ADD_AND_REQUOTE
    return NO_TICKET(rung, reason="quote_above_tick")
```

`game_key` must be series prefix + game code. Bare city codes collide across leagues on shared dates (inferred from the Dec 26 pool; see §15).

Dabble slips are outside this builder, but the same κ-ranked list serves them: take the top 16 eligible legs. Exactly 16, never 15 or 17.

---

## 9. Worked example per rung

Pool: the 126 legs of `D26_PROT_1000X` as priced at 2:16–2:20 PM PT on Dec 26 [V]. 123 priced; 26 live and 26 at 0.97+ excluded; 79 eligible across 52 players under a 5c spread screen (61 under the 4c screen; both are shown below). **All 79 had model probability below ask** [C]. κ quartiles: 1.19 / 1.27 / 1.36 / 1.53 / 2.87. Four NHL total NO boosters (CBJ@WSH, UTA@LA, VAN@CGY, VGK@SJ) are added at an **indicative** 92c with `p_cons` 0.915, close to the 91.9% base rate for that class (443 of 482) [R]. The pool had no separate anchor class, so the build runs boosters, then floors. Full leg lists are in `CLA-080_scripts/worked_examples.json`.

Without boosters the pool tops out at 57x posted at (1, 7) and 103x at (1, 10).

| Rung | Cap level | Result | Legs (boosters) | Posted | Plan price | Plan delivered | All-hit chance at `p_cons` | Mean κ | Fragile | Last-leg λ |
|---|---|---|---|---|---|---|---|---|---|---|
| 100x | (2, 14) | **Built** | 52 (4) | 136 | 0.0089 | 105x | 1 in 539 | 1.280 | 26 | 0.67 |
| 250x | (2, 14) | **Built** | 68 (4) | 376 | 0.0036 | 260x | 1 in 2,444 | 1.315 | 37 | 0.52 |
| 500x | (3, 18) | **NO_TICKET** — λ fell to 0.41 at 543x posted | 73 (4) | 543 | 0.0027 | 346x | 1 in 4,769 | 1.345 | 42 | 0.41 |
| 1000x | (3, 18) | **NO_TICKET** — λ fell to 0.33 at 870x posted | 78 (4) | 870 | 0.0019 | 492x | 1 in 12,622 | 1.395 | 47 | 0.33 |

**100x ticket ($5 → $500):** 4 NHL total NO boosters; 26 rebounds floors, 9 threes, 7 assists, 6 NFL floors; 48 player legs over 41 players (7 players carry two legs). First legs by κ: Jalen Green rebounds 2+ at 0.88 (p 0.859, κ 1.19), Michael Porter Jr. rebounds 4+ at 0.88, Brook Lopez rebounds 2+ at 0.89, Cedric Coward threes 1+ at 0.93, Immanuel Quickley threes 1+ at 0.93. Last legs: Cam Spencer, Dejounte Murray and Anthony Black assists at 0.92 (κ 1.40, λ 0.67–0.68).

**250x ticket ($5 → $1,250):** adds 16 legs: 32 rebounds, 12 threes, 9 assists, 11 NFL; 16 players carry two legs. Last legs: Jalen Suggs rebounds at 0.96 (κ 1.55), Justin Jefferson receptions at 0.93 (κ 1.60), Josh Giddey assists at 0.95 (κ 1.63, λ 0.52).

**500x:** the next leg, Paul Reed points at 0.90 (κ 1.96), gives λ 0.41 and nothing better remains. Forcing the rung with the stop rule off [C]:

| Forced to | Legs | Posted | All-hit chance | Fragile | Legs with λ under 0.40 |
|---|---|---|---|---|---|
| 500x, optimistic price model (692 needed) | 76 | 728 | 1 in 8,656 | 45 | 3 |
| 500x, conservative price model (≈920 needed) | 79 | 935 | 1 in 14,970 | 48 | 6 |
| 1000x, either model | 83 (pool exhausted) | 1,173 | 1 in 27,613 | 52 | 10 — **rung still not reached** |

Going from 250x to a forced 500x doubles the payout and cuts the all-hit chance by a factor of 3.5 to 6.1.

**1000x:** stops at Michael Porter Jr. points at 0.92 (κ 2.19, λ 0.33). The pool cannot reach 1000x at any τ. The honest output for this slate is `NO_TICKET`, or a 1000x ticket on a slate with roughly twice as many independent games.

For comparison, production's `*PROT` tickets from the same pool used 99 / 113 / 126 legs and at 18:20 PST each already carried graded misses (2, 2 and 4; grades partial, not final) [V].

**Every cap level, re-run with the 5% planning buffer** [C] (5c spread screen, 79 player legs + 4 boosters):

| Rung (posted needed with buffer) | (1, 7) | (1, 10) | (2, 14) | (3, 18) |
|---|---|---|---|---|
| 100x (136) | stop at 71x, 45 legs | stop at 103x, 51 legs | **built: 52 legs, 136x, 1 in 539** | same |
| 250x (379) | pool out at 80x | stop at 122x | **built: 69 legs, 396x, 1 in 2,658, last λ 0.51** | same |
| 500x (964) | pool out at 80x | stop at 136x | stop at 543x, 73 legs | stop at 543x |
| 1000x (3,592) | pool out at 80x | pool out at 143x | stop at 705x, 76 legs | stop at 870x, 78 legs |

The saved 250x ticket (68 legs, 376x) clears the unbuffered requirement of 361x; with the buffer it takes one more leg.

**Same pool under the 4c spread screen** (spec threshold; 61 player legs + 4 boosters) [C]:

| Rung | Best result at τ for that rung | Legs | Posted | All-hit chance | Fragile |
|---|---|---|---|---|---|
| 100x (τ 0.60) | **NO_TICKET**, stop at (2, 14) | 51 | 80 | 1 in 315 | 20 |
| 250x (τ 0.50) | **NO_TICKET**, stop at (2, 14) | 56 | 109 | 1 in 543 | 25 |
| 500x (τ 0.40) | **NO_TICKET**, stop at (3, 18) | 61 | 174 | 1 in 1,438 | 30 |
| 1000x (τ 0.30) | **NO_TICKET**, pool exhausted | 65 | 219 | 1 in 2,653 | 34 |

Eighteen of the 79 eligible legs sit between 4c and 5c of spread, and they are disproportionately the low-κ legs the 5c build takes first. Under the 4c screen this slate supports a 100x ticket only if τ is dropped to about 0.45: the τ 0.40 build passes the 136x requirement between 56 legs (109x) and 60 legs (161x posted, 1 in 1,198, last λ 0.45). Nothing above 100x is reachable. Two readings are possible and this run cannot separate them: either the 4c screen is discarding usable legs, or `p_cons`, which is anchored on the ask, flatters wide-spread legs whose fair value sits nearer the mid. Hit rate by spread at a fixed ask was not measured. Until it is, the spec keeps 4c and accepts `NO_TICKET` on thin slates; the 5c tickets above show what relaxing it buys.

Other caveats on the example: the booster asks are indicative, not a same-minute snapshot. Same-player pairs are priced by makers (§3) and the planning model does not include that, so the two-per-player tickets are the ones most likely to need a re-quote.

---

## 10. Pre-placement checklist

1. Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). No soccer, tennis, UFC or anything else.
2. Protected Picks on. Every YES player prop is a `*PROT` series ticker.
3. Every leg pre-game, ask 0.85–0.96, spread ≤ 4c, snapshot under 3 minutes old.
4. `p_cons ≤ ask` on every leg. No leg admitted on a model edge above the ask.
5. NO legs pass BP-87 (rung floors, one ticket per slate). Boosters pass BP-88 and come from games with no other leg.
6. Cap level recorded. Above (1, 10): list the doubled players.
7. Every leg added had λ ≥ τ for the rung. Lowest λ on the ticket is printed.
8. No leg over its exposure cap. A capped leg was replaced by a different player, not a tighter rung.
9. Legs submitted in canonical ticker order.
10. Planned posted ≥ 1.05 × posted needed. Planned price ≤ max price for the rung.
11. Quote received ≤ max price (0.0093 / 0.0037 / 0.0018 / 0.0009). One tick above is a miss: add a leg if λ allows, otherwise `NO_TICKET`.
12. Quote more than two ticks below max price: trim the highest-κ leg and re-quote once.
13. Contracts = target ÷ ceil-to-0.0001 of all-in cost. Record deployed dollars and payout dollars.
14. Fragile-leg count and all-hit chance at `p_cons` written to the shadow log before acceptance.
15. BP-89 pre-bet audit passes. NCAAB legs only if the gate flag permits them (off by default, `preplacement_gate.py:82`).
16. Dabble slip, if built from the same list: exactly 16 legs.

---

## 11. Shadow-output schema (`lob1.v1`, JSON lines)

One file per slate under `research/claude_architect/reports/CLA-080_scripts/shadow/` when a shadow runner exists. Record types:

```json
{"rec":"pool","schema":"lob1.v1","slate":"2026-12-27","ts":"…","n_raw":0,"n_eligible":0,"n_players":0,"n_games":0,"model_c":0.00057,"model_s":1.129}
{"rec":"leg","slate":"…","ticker":"…","sport":"NBA","kind":"player_yes|booster|core_yes|no","player":"…","game_key":"…","side":"yes","ask":0.91,"bid":0.89,"model_p":0.90,"delta_cell":-0.021,"p_cons":0.889,"kappa":1.25,"fragile":false,"start_ts":"…"}
{"rec":"ticket","slate":"…","ticket_id":"…","rung":250,"stake_target":5.00,"status":"BUILT|NO_TICKET","reason":null,"cap_level":[2,14],"tau":0.50,"n_legs":68,"n_boosters":4,"n_fragile":37,"n_doubled_players":16,"posted":376,"lpg":6.8,"pairshare":0.09,"p_hat":0.0036,"p_hat_optimistic":0.0030,"e":0.84,"min_lambda":0.52,"allhit_p_cons":0.000409,"leg_order":"ticker_sorted","legs":["…"]}
{"rec":"quote","ticket_id":"…","ts":"…","P":0.0036,"maker":"…","n_makers":3,"gap":0.0009,"err_ln":0.00,"action":"ACCEPT|ADD|TRIM|NO_TICKET"}
{"rec":"fill","ticket_id":"…","P":0.0036,"contracts":1250.00,"deployed":4.95,"payout":1250.00,"delivered_x":250.0}
{"rec":"settle","ticket_id":"…","n_hit":0,"n_miss":0,"n_void":0,"won":false,"first_miss_ticker":null,"misses_fragile":0}
{"rec":"class_day","slate":"…","cell":"NBA|player_yes|REB","n":0,"hits":0,"mean_ask":0.0,"mean_p_cons":0.0,"brier_ask":0.0,"brier_p_cons":0.0}
```

`quote` and `fill` rows are written only from tickets production actually sends; the shadow runner itself sends nothing. For production tickets not built by this builder, write a `ticket` row with `status:"OBSERVED"` so the price model is scored on every real fill.

---

## 12. Promotion criteria

**Price model (so that planned posted targets can be trusted):** at least 40 scored fills at posted ≥100 on 8 or more dates; walk-forward MAE of ln(P̂/P) ≤ 0.20 and absolute bias ≤ 0.10; share of tickets that land at or below max price on the first quote ≥ 70%. Refit (c, s) every slate on the trailing 10 dates.

**Probability input:** `p_cons` Brier no worse than the ask's by more than 0.001 on ≥ 1,500 legs and 12 slates; reliability gap in the 0.90–0.93 bin within ±1.5 points.

**Leg classes** (CLA-078 thresholds, kept) [R]: a class feeding 90c+ legs needs ≥300 graded legs over ≥12 slates with ≥282 hits; early kill at ≤87 hits in the first 100; demotion at ≤132 of the last 150. `*PROT` YES at 90–94c does **not** currently pass (hit .844 on 96 out of sample; .848 on 500 in sample) and stays in the pool only with its negative offset.

**Builder versus current construction,** paired on the same slate and rung, 12 or more slates: (a) all-hit chance at `p_cons` at least 1.5× production's ticket for the same rung on 9 of 12 slates; (b) realised leg hit rate on builder tickets at least 1.5 points above production's legs, or equal with 10% fewer legs; (c) delivered multiple within −0% / +10% of the rung on 90% of built tickets.

**τ:** stays at 0.60 / 0.50 / 0.40 / 0.30 until 30 settled shadow tickets per rung exist. Loosen a rung by 0.05 only if its `NO_TICKET` share exceeds 50% of slates and criterion (b) holds.

**Kill switch:** two consecutive slates where the median first quote misses the max price by more than two ticks → rebuild (c, s) before the next ticket.

---

## 13. Experiments that would close the open questions

None was run. All need the order-authorised role; all are quote-only with nothing accepted, so the dollar cost is zero.

| Test | Design | Decision rule |
|---|---|---|
| E1a Order, no RFQ | Look up the combo ticker for one leg set submitted in three orders (ticker-sorted, ask-ascending, ask-descending). | Identical ticker → the exchange canonicalises, makers cannot see order, H1 closed. |
| E1b Order, RFQ (only if E1a tickers differ) | 4 leg sets × 3 orders in the same second, 12 RFQs. | Order matters if the paired best-price difference exceeds 2% in at least 3 of 4 sets. |
| E2 Stake ladder | One leg set at $1, $5 and $25 inside 10 seconds; 6 sets at posted 100 / 300 / 1,000 / 3,000. 18 RFQs. | Stake effect if median paired ln(P at $5 ÷ P at $1) exceeds 0.05 in 5 of 6 sets. Also count responding makers by stake. |
| E3 Same-game, pre-game | 6 independent legs; swap in 0, 1, 2 and 4 legs from one game holding product within 2%; ≥60 minutes before tip; 5 slates. 20 RFQs. | Per-leg surcharge and whether it compounds. |
| E4 Floor map | One nested leg family at posted 500 / 1,000 / 2,000 / 4,000 / 8,000 in the same minute; 4 slates. 20 RFQs. | Direct estimate of c and whether it is additive. |

E4 is the one that most changes the 500x and 1000x plan.

---

## 14. Standing-rule check

- Six core sports only. GB-145's base tickets contain soccer legs; they are used here only as pricing evidence and no ticket in this report contains one.
- Protected Picks kept on; `*PROT` mandatory on every YES player prop in the spec and in every worked ticket.
- Dabble: exactly 16 legs (§8.3, checklist item 16).
- Exposure cap → switch player, never a tighter rung (§8.2, checklist item 8).
- True hit probability ranked ahead of quote value: selection is by κ on `p_cons`; the price model only sets where to stop.
- Stakes in dollars throughout.
- NCAAB is a core sport for this brief, but the production gate refuses it by default [V]. NCAAB tail-total NO runs at par (.921 vs .920, n=101); other NCAAB team legs run 8 points under ask (n=71). Spec: NCAAB tail-total NO in shadow only until the gate flag changes.
- Walk-forward only: all calibration and price-model scores use strictly earlier dates.

---

## 15. Limits and what was not verified

- **No controlled order or stake experiment exists.** H1 and H3 rest on observational fills and one level check. The stake conclusion covers $1–$5 only.
- The elasticity regression for early legs is weak (n=19–26, SE 0.26–0.37).
- The fills regression mixes makers, dates and leg classes; date fixed effects absorb only part of that. Maker identity is recorded on a minority of fills.
- The additive floor is measured on 16 Dec 26 fills and 130 walk-forward fills. Whether it is a fixed dollar amount, a tick-rounding effect, or depends on leg count was not separated.
- `*PROT` YES calibration rests on 6 dates (in sample n=500; out of sample n=96 at 90–94c).
- Worked-example boosters use indicative asks. Their independence from the NBA/NFL legs is assumed, not measured.
- The per-game cap in the example keyed on bare game codes, and NFL legs appear under codes shared with NBA games. That made the cap stricter than intended; not verified against a schedule.
- The same-player surcharge is not in the planning price.
- Hit rate by bid-ask spread at a fixed ask was not measured, so the choice between a 4c and a 5c spread screen is unresolved, and it decides whether the Dec 26 pool builds any rung (§9). This is the first thing to measure next.
- The four saved tickets in `worked_examples.json` are the 5c-screen builds without the 5% buffer. The buffered and 4c-screen results in §9 are summary rows only; their leg lists were not saved.
- Dec 26 grades are partial as of 18:20 PST.
- Line references are to `preplacement_gate.py` (4,060 lines), `place_combo.py` (2,745 lines) and `tail_total_boosters.py` (1,281 lines) as on disk at 19:10 PST Dec 26.
- Nothing was placed, quoted, committed or changed outside this report and `CLA-080_scripts/`.

---

## 16. Files

- `research/claude_architect/reports/cla-080_optimal_leg_ordering_and_dollar_sizing_for_100x_250x_500x_10.md` — this report
- `research/claude_architect/reports/CLA-080_scripts/fills.jsonl` — 235 deduplicated priced fills: `tag, date, ts, mve, P, A, posted, y, d, stake, req, n, ng, maxg, lpg, pairshare, adjx, pos_hi, n_hi, hi_share, prot, yes, maker, gmean_ask`
- `research/claude_architect/reports/CLA-080_scripts/fills_raw.jsonl` — same fills with raw ask and game arrays in submitted order
- `research/claude_architect/reports/CLA-080_scripts/worked_examples.json` — the four rung builds with every leg (`player, tk, g, ask, bid, mp, pc, kappa, lam, fragile, booster`)
