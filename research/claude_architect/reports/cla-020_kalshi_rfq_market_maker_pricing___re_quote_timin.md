# CLA-020: Kalshi combo RFQ maker pricing and re-quote timing

- **Author:** Claude Architect (Worker 5). Research and spec only.
- **Date:** 2026-12-26 (PT).
- **Status:** hypothesis-generating. No edge is claimed. No production file was edited, no database was opened, and no order, RFQ or trading API call was made.

## 0. Bottom line

1. **90% of the posted multiple can be enforced, but not produced.** A rule can refuse any quote below 0.90. No timing trick found here makes a maker quote better. Today, 4 of 10 logged ladders had a best quote at 0.90 or higher. In Dec 1-16, 25 of 123 fills did.
2. **The fee uses most of the budget.** With the taker fee, `fill/fair ≥ 0.90` requires the maker's YES price to be no more than about 4% above the product of leg asks (table in §2).
3. **Waiting inside one RFQ has not helped.** In 7 logged RFQs polled for 44-92 s, no new or revised quote appeared after the first poll. In one of the 7 (a live ticket) all quotes were withdrawn at about 28 s.
4. **Re-sending the same combo tends to return the same best price.** On Dec 12, three of four tickets repeated their best multiple exactly across about 8 minutes of new RFQs.
5. **Accepting is not filling.** On Dec 12, 6 RFQ accept attempts filled and 7 did not. Makers can cancel after the accept.
6. **One maker usually decides the result.** Across today's 10 ladders, the second-best quote reached 0.90 on none of them.
7. **The Dec 1-16 drag model does not describe today.** Its published coefficients predict `fill/fair` of 0.25-0.50 for today's 10 tickets. The observed values were 0.71-0.95. Do not hard-code them.
8. **No correlation sign flip has been observed.** The repo has no real quote on a 2-3 leg same-game combo that could show one. §7 gives the test.
9. **"90% of fair" against mid prices is a different, much harder target.** `fill/fair` here is measured against the product of leg **asks**. Against the product of mids, today's 29-leg fill at 0.93 is roughly 0.73 (estimate, §2.3).

**Highest-value next action:** log every quote from every RFQ, including the ones that do not fill (ticket T1). Most open questions below are blocked on that.

## 1. Data, method and limits

| Source | What it gives | Size |
|---|---|---|
| `data/real_bets/2026-12-26_D26W*.json` (`rfq_attempts`) | Full quote ladder per filled RFQ: price, contracts, all-in, `fill/fair` | 10 RFQs, 73 quotes, 1 date |
| `research/live_snipe/dec16_*/*.log,*.out` | Poll-by-poll quote sets with elapsed time | 7 RFQs with repeated polls |
| `research/live_snipe/dec12_gb/*.log,*.jsonl,place_dec12.py` | Accept, cancel, expire and re-RFQ sequences | 1 date |
| `data/real_bets/kalshi_nov27_T400_rfq_declined_2026-11-27.json` | Per-maker quotes on a declined RFQ | 1 RFQ, 4 makers |
| `research/freebuff_runs/` (`rfq_execution_study`, `fbq005`, `fbq405`, `slq001`, `slq009`, `slq012`, `xres010`, `xres021`, `xres032`, `gh009`, `fbq741`, `parlay_correlation_study`) | Prior studies of about 120-210 fills | Oct 21 to Dec 23 |

**Limits that matter:**

- **No Python or DuckDB was run.** This session required approval for it, and I did not work around that. New numbers come from text searches of the files above plus hand arithmetic. Treat them as accurate to about 2 significant figures. Ticket T2 re-derives them in code.
- **No web access.** Web search was not permitted. Statements about Kalshi's RFQ mechanics rest on repo code, logs and a saved rate-limit page (`docs/pm_kalshi_rate_limits.md`). The maker confirm step is inferred from logs, not checked against current Kalshi documentation.
- **Today's ladders exist only for filled tickets.** Failed attempts are missing, so the ladder statistics are survivor-biased upward.
- **Dec 26 data is one date.** It cannot support a date-clustered interval.
- `research/claude_architect/reports/CLA-020_scripts/q00_inventory.py` was written but never executed.

## 2. Definitions and price arithmetic

### 2.1 Definitions

For a ticket with legs `i = 1..n`, side ask `a_i`, side bid `b_i`, mid `m_i`, calibrated hit probability `p_i`, and winning maker YES price `P`:

```
F_ask    = Π a_i                        ask product
M_posted = 1 / F_ask                    posted multiple
F_mid    = Π m_i
fee(P,C) = ceil_to_centicent(C·P + 0.07·C·P·(1−P)) − C·P      (preplacement_check.py)
M_fill   = contracts / all_in  ≈  1 / ( P·(1 + 0.07·(1−P)) )
φ        = M_fill / M_posted            "fill/fair" as the project uses it
r_pre    = F_ask / P = φ·(1 + 0.07·(1−P))                     pre-fee ratio
φ_mid    = M_fill · F_mid = φ · F_mid / F_ask
J        = true joint probability of the ticket
EV per $1 = J · M_fill − 1 = φ · (J / F_ask) − 1
```

The last line is the important one. **`φ` sets how much edge the legs must carry; it creates none.** Break-even needs `J / F_ask ≥ 1/φ`.

Fee check: today's 100x fill was 490.19 contracts at 0.0095. `0.07 × 490.19 × 0.0095 × 0.9905 = 0.3229`, which matches the logged fee of 0.322895.

### 2.2 Highest maker price that still gives φ ≥ 0.90

`P* solves P = F_ask / (0.90 · (1 + 0.07·(1−P)))`

| F_ask (posted) | P* | Maximum markup over ask product | Price tick | Tick as % of P* |
|---|---:|---:|---:|---:|
| 0.5 (2x) | 0.538 | +7.6% | 0.001 | 0.2% |
| 0.1 (10x) | 0.1046 | +4.6% | 0.001 | 1.0% |
| 0.01 (100x) | 0.01039 | +3.9% | 0.0001 | 1.0% |
| 0.001 (1000x) | 0.00104 | +3.9% | 0.0001 | 10% |

The tick rule (0.0001 below 0.10, otherwise 0.001) is from `scripts/place_combo.py:tick_size`. Above about 500x a single tick is 5% or more of the price, so whether a ticket clears 0.90 depends partly on where rounding falls.

A maker quoting exactly the ask product gives `φ = 1/(1 + 0.07·(1−P))`, which is about 0.935 at long odds. A `φ` of 0.95 or more therefore means the maker quoted **below** the ask product.

### 2.3 The mid-price standard

On `D26W2_80_100X` (29 legs; spreads of 1c on 19 legs, 2c on 6 and 3c on 4) I estimate `ln(F_mid/F_ask) ≈ −Σ(s_i/2)/ā ≈ −0.25`, with `ā ≈ 0.85` the geometric mean ask. That gives `F_mid/F_ask ≈ 0.78` and `φ_mid ≈ 0.73` on a fill with `φ = 0.93`. This uses an average ask, so it is approximate.

**Recommendation:** keep `φ` as the gate, because it is what the code and history use. Log `φ_mid` next to it, and never describe `φ ≥ 0.90` as "90% of true fair value".

## 3. Evidence on how makers price

### 3.1 Today's ladders

All 10 filled the best quote. `r_pre` uses the winning price.

| Ticket (`D26…`) | Legs | Max legs/game | Posted x | Best P | Quotes | Best φ | 2nd φ | r_pre |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W3_90_MAX | 27 | 6 | 10.2 | 0.097 | 8 | 0.953 | 0.889 | 1.013 |
| W2B_85_MAX | 23 | 5 | 14.9 | 0.066 | 8 | 0.954 | 0.887 | 1.017 |
| W2B_80_1000X | 24 | 6 | 17.2 | 0.058 | 6 | 0.943 | 0.817 | 1.005 |
| W3_80_MAX | 32 | 8 | 61.9 | 0.017 | 8 | 0.889 | 0.840 | 0.950 |
| W4_MAX99X | 41 | 9 | 98.4 | 0.011 | 7 | 0.864 | 0.792 | 0.924 |
| W3_85_MAX | 39 | 9 | 98.5 | 0.011 | 6 | 0.863 | 0.396 | 0.923 |
| W4_100X | 41 | 9 | 100.6 | 0.011 | 7 | 0.845 | 0.715 | 0.904 |
| W2_80_100X | 29 | 7 | 105.8 | 0.0095 | 11 | 0.931 | 0.893 | 0.995 |
| W2_80_250X | 36 | 8 | 264 | 0.0043 | 7 | 0.824 | 0.427 | 0.881 |
| W2_80_500X | 43 | 8 | 575 | 0.0023 | 5 | 0.707 | 0.236 | 0.756 |

(The `1000X` in one tag is the requested target; the ticket posted 17x.)

**Reading:**

- Median best `φ` is 0.877. At or above 0.90: 4 of 10. At or above 0.85: 7. At or above 0.60: 10.
- By posted multiple, `φ ≥ 0.90` happened on 3/3 tickets at 20x or less, 1/5 between 60x and 110x, and 0/2 at 260x or more.
- Median ratio of best to second-best multiple is 1.12, but it was 1.9, 2.2 and 3.0 on three tickets. When the leading maker is absent, the result collapses.
- Ladders have a stable shape: a few serious quotes, then a tail at 1x-11x (often exactly 0.999 price) that is not a real offer. A raw quote count overstates competition.
- **Price stickiness:** `W4_100X` and `W4_MAX99X`, 41 s apart, differ by at least one leg and by 2.2% in posted multiple. Both got a best price of exactly 0.011. The whole `φ` gap between them (0.845 vs 0.864) comes from the maker not moving.

### 3.2 Within one RFQ

| RFQ | Phase | Polled to | Change after first poll |
|---|---|---:|---|
| `D16_250` (67 legs) | pregame | 92 s | none |
| `D16_500` (61 legs) | pregame | 91 s | none |
| `D16_NO3PT1000` top-up | pregame | 44 s | none |
| Three `D16_LIVE_*` RFQs | in-game | 74 s | none |
| One `D16_LIVE_500` RFQ | in-game | ~28 s | all quotes withdrawn |

The pregame `D16_250` and `D16_500` logs were identical at every poll. For the other five I compared first and last polls. Quotes were already present at the 0-1 s poll.

**Conclusion (moderate confidence):** the best available price is normally known within a few seconds. The legacy 90 s freshness limit and 90-170 s ladder waits add cancel risk with no observed benefit.

### 3.3 Across RFQs on the same combo

- **Dec 12, about 13:46-13:54 PT, unchanged posted multiple:**
  - `D12_750`: best 1335.1x in every logged attempt, including the fill.
  - `D12_500`: best 934.6x in every logged attempt, including the fill.
  - `D12_250`: best 467.3x in every logged attempt, including the fill.
  - `D12_1000`: best 934.6x in five no-fill records, then filled at 1038.5x.
- These multiples correspond to round prices (0.0007, 0.0010, 0.0020), so coarse ticks or a maker price floor explain part of the repetition.
- **Dec 16 top-ups, about 5 minutes apart, leg asks moved:** `φ` went 0.619→0.628, 0.700→0.736 and 0.588→0.516.

**Conclusion:** an immediate identical re-RFQ is close to useless. A re-RFQ is worth sending when the combo or its leg prices have changed.

### 3.4 Accept, cancel and expiry

- On Dec 12, final-version run 4: three accepts returned 204, then the quote showed `cancelled`. The fallback accept of the next quote returned `400 expired` each time.
- Run 6: four of four accepts executed.
- Counting by RFQ across that day's per-ticket logs: 6 filled, 7 did not.
- The script author's note says older quotes were cancelled and that only quotes under 20 s were then used. That was a mid-session fix, **not a controlled test**; maker risk limits or price moves could explain it equally.
- Today's 10 fills were accepted at quote ages of 8.2-11.3 s. With no failure log, this says nothing about the failure rate.
- `scripts/cashout_combo.py` records accept→execute at about 3.5 s.

### 3.5 What drives price

| Factor | Evidence | Confidence | Use it? |
|---|---|---|---|
| Posted multiple | Strongest and most consistent. Dec 1-16 median `φ` 0.934-0.981 below 25x and 0.437-0.476 at 1000x or more. FBQ-005: about −0.31 in `ln φ` per e-fold. Today the slope of `ln r_pre` is much flatter: about −0.04 from 10x to 100x and −0.11 from 100x to 575x (two-point, rough) | High on sign, low on size | Yes, refit |
| Leg count | SLQ-012: `ln φ = 0.99 − 0.338·ln n − 0.126·conc_max`. SLQ-009: log legs is the only term surviving Holm correction. Confounded with posted multiple | Moderate | Refit only |
| Same-game concentration | Coefficient about −0.125 per max leg per game (two studies, overlapping fills). FBQ-405 post-rule: not significant. Today: 9 legs in one game still filled at 0.86 | Low today | No hard cap from this |
| Cross-game correlation | Measured dependence is about zero (CLA-002). No maker charge can be separated from leg-count drag | Low | No |
| Sport mix | Three-sport tickets were weakest in Dec 1-16. NBA-heavy tilt helped in FBQ-405 but not strictly in walk-forward | Low | Log only |
| Time to tip | No cell survives Holm (SLQ-009); the timing model was worse out of sample than leg count alone | Low either way (underpowered) | No timing window |
| In-game | Today's-style ratios of only 0.01-0.37 of posted on Dec 16 live RFQs; quotes withdrawn or expired | Moderate | Do not use RFQ live |
| Book liquidity | Depth recorded on only 41 of 409 tickets (XRES-032). GH-005 depth model was worse, on 5 dates. Today's receipts carry spread but no size | Unknown | Log size (T1) |
| Requests per combo, maker identity | Never logged systematically. The Nov 27 record shows four distinct makers quoting 185x, 62x, 2.3x and 1.1x on one RFQ | Unknown | Log (T1) |

### 3.6 The old drag model fails on today's tickets

Applying SLQ-012's published coefficients (fit on fills through Dec 16) to today's 10 tickets is a true out-of-time check.

| Ticket | Predicted φ | Observed |
|---|---:|---:|
| W2_80_100X | 0.36 | 0.93 |
| W2_80_250X | 0.29 | 0.82 |
| W2_80_500X | 0.28 | 0.71 |
| W2B_80_1000X | 0.43 | 0.94 |
| W2B_85_MAX | 0.50 | 0.95 |
| W3_90_MAX | 0.42 | 0.95 |
| W3_80_MAX | 0.31 | 0.89 |
| W3_85_MAX | 0.25 | 0.86 |
| W4_100X | 0.25 | 0.85 |
| W4_MAX99X | 0.25 | 0.86 |

The mean absolute log error is about 1.0, so predictions are low by a factor of about 2.7. Possible causes are a maker regime change, a different slate, different ticket construction or survivorship. These data cannot separate them.

**Consequence:** any drag model needs a rolling refit and a drift alarm (§9, T4).

## 4. Maker pricing model to fit (specification, not yet estimated)

```
ln P* = Σ ln m_i                       independent mid value
      + Σ_games Λ_g                    maker's same-game dependence charge
      + λ0 + λ1·ln(1/F_mid)            markup that grows in the tail
      + λ2·ln(n) + λ3·mean(s_i/a_i)    leg count and spread
      + λ4·ln(1 + minutes_to_tip) + λ5·live
      + u_maker + ε
P     = ceil_to_tick( max(p_floor, P*) )
```

Fit it on the **best** quote per RFQ. Add two companion models:

- `P(any serious quote)`: a serious quote is one with `φ ≥ 0.50`.
- `P(fill | accept, quote age, maker)`.

Without the last two, the price model is biased toward RFQs that worked. Treat `p_floor` as unknown (observed best prices go down to about 0.0007).

## 5. Execution rules

Evidence labels: **[O]** observed in logs; **[H]** hypothesis to test forward.

### 5.1 Parameters

| Parameter | Proposed | Current code | Basis |
|---|---:|---:|---|
| `φ_floor` | 0.90 | 0.85 default, 0.60 absolute | Brief's requirement; expect fewer fills |
| Poll times after RFQ | 1, 2, 4, 6, 8 s | about 1-2 s loops up to 170 s | [O] §3.2 |
| Accept deadline after RFQ creation | 8 s | 9-90 s waits | [O] §3.2, [H] |
| Maximum quote age at accept | 15 s | 90 s (`MAX_QUOTE_AGE_S`) | [O] §3.4, [H] |
| Maximum leg-ask snapshot age at RFQ | 20 s | varies | [O] today 3.5-17 s |
| Identical re-RFQ | not allowed | allowed | [O] §3.3 |
| Changed re-RFQs per ticket | 2 at most | varies | [H] limits duplicate risk |
| No new RFQ within | 5 min of earliest tip | varies | [H] operational buffer |
| In-game RFQ | off | allowed by some placers | [O] §3.5 |

`φ_floor = 0.90` is a quality gate, not a profit gate. Every existing gate (injury, calibration, positive calibrated EV, spend and duplicate checks) stays.

### 5.2 State machine

```
PREPARE   collapse redundant legs (§6); refresh asks and bids (≤ 20 s old)
          refuse if any leg is live, or minutes_to_tip < 5
SEND      verify zero existing fills, orders and open RFQ on the combo ticker
          POST rfq                                              t0
COLLECT   poll at t0+1,2,4,6,8 s; append every quote to the tape
          at the first poll ≥ 2 s holding a quote with φ ≥ floor → ACCEPT
          at 8 s with none → ABORT(reason="below_floor" | "no_quote")
ACCEPT    pick highest M_fill with age ≤ 15 s
          re-check injuries, tip time, balance
          PUT accept
CONFIRM   read quote status at +2 s and +4 s; poll fills for up to 36 s
          executed            → verify contracts and all-in; DELETE rfq; DONE
          cancelled / expired → do NOT accept another quote from this ladder
                                DELETE rfq; confirm zero fills and orders
                                allow ONE new RFQ (counts toward the 2)
          status unknown      → keep polling fills; never re-send until resolved
ABORT     DELETE rfq; re-RFQ only when a REQUOTE trigger is true
REQUOTE   (a) |Δ ln F_ask| ≥ 0.03, or any leg ask moved ≥ 2c, or
          (b) the ticket was modified (§6), or
          (c) ≥ 15 min passed                                   [H]
```

The "status unknown" and duplicate checks matter: on Dec 10 an ad-hoc placer filled the same tickets 2-4 times (`BLAINE_STANDING_ORDERS.md`).

Order when several tickets are queued: highest calibrated EV first, then earliest tip. Placement is sequential. Today's cadence was about 40 s per ticket, so 10 tickets need about 7 minutes.

### 5.3 Expected effect

| Floor | Today's ladders that pass (n=10) | Dec 1-16 fills that pass (n=123) |
|---|---:|---:|
| 0.60 | 10 | not tabulated |
| 0.85 | 7 | 32 |
| 0.90 | 4 | 25 |

These are upper bounds on fill rate, because accept failures are not included. A 0.90 floor gives up volume. If the legs truly had positive edge, some rejected tickets would have been worth taking (FBQ-005 found hard gates reduce EV once per-leg edge exceeds about 0.4-2.7 points). The repo has not shown that edge: one winner in 145 settled fills.

## 6. Leg ordering and ticket construction

The API identifies a combo by its set of legs. Whether request order changes the price is untested; include a permutation A/A check in T7. "Leg ordering" below means the order in which legs are **admitted or dropped**.

### 6.1 Structural pass

1. Collapse nested ladders (same player, stat and side) to the hardest rung and never credit the product (FBQ-032).
2. Remove contradictory or logically contained pairs.

### 6.2 Admission score

Let `β = −∂ ln r_pre / ∂ ln M_posted ≥ 0`, refit on prior dates only. Adding leg `i` changes log EV by about `ln(p_i/a_i) − β·ln(1/a_i)`. So:

```
ρ_i = ln(p_i / a_i) / ln(1 / a_i)
admit legs in descending ρ_i while ρ_i ≥ β̂
```

| β̂ | Source | Minimum `p` at ask 0.85 |
|---:|---|---:|
| 0.05 | today, 10x-100x | 0.857 (+0.7c) |
| 0.11 | today, 100x-575x | 0.866 (+1.6c) |
| 0.31 | FBQ-005 | 0.894 (+4.4c) |

`p_i` must be calibrated on the selected tail, with a selection shrink (CLA-002). The repo's history shows stated tail probabilities were too high, which would make this rule admit legs it should reject.

### 6.3 When the floor fails

1. Drop the two lowest-`ρ` legs, or cut the target to 100x or less, and send once.
2. If it still fails, skip.

Splitting into several small tickets is a **different bet**, not the same bet at a better price. Compare the two on expected log growth with all-or-rolled payouts (FBQ-005 §6), never on `φ` alone.

## 7. Correlation sign-flip detection

A **sign flip** means the maker's implied dependence and the measured dependence point in opposite directions. Orientation is by hit, as in CLA-002: positive means the two legs tend to win together.

### 7.1 Maker-implied pair dependence

Leg markups cancel in a four-quote difference around a base ticket `T`:

```
κ_M(a,b | T) = ln P(T∪{a,b}) − ln P(T∪{a}) − ln P(T∪{b}) + ln P(T)
κ_emp(a,b)   = ln [ J(a,b) / (p_a·p_b) ]          from graded legs, game-clustered
```

Also record each leg's marginal price charge, which tells you which leg to drop:

```
μ_i = ln P(T) − ln P(T∖i) − ln a_i
```

**Noise from price ticks:** `se(κ_M) ≈ 2·δ / (P·√12)`. That is about 0.002 at P=0.3 and about 0.006 at P=0.01. Probe with 2-4 leg combos, where price is high and the tick is small. All four quotes must come from the same maker, within 60 s, with no underlying leg price change.

### 7.2 Decision rules

| Rule | Condition |
|---|---|
| F1 measurable | `abs(κ_M) > 3·se` in at least 5 independent game-days for the cell |
| F2 empirical | 95% game-clustered interval for `κ_emp` excludes 0 on training data and keeps its sign in the previous test fold |
| F3 flip | F1 and F2 hold and `sign(κ_M) ≠ sign(κ_emp)`; or `κ_M ≈ 0` within noise and `κ_emp ≥ 0.05` (maker prices a dependent pair as independent) |
| F4 tradable | Lower 95% bound of `ln Ĵ − ln(P·(1 + 0.07·(1−P)))` is above 0, using calibrated marginals |

Act only when F4 holds. A flip alone is a research observation.

### 7.3 Where to look

- **NBA same player, points and threes aligned:** +11% joint (phi +0.49); opposed −5%. This is the only repo cell plainly larger than a 5-6% fee-plus-markup hurdle.
- **Hypothesis [H]:** today's small-multiple tickets were priced at about the ask product (`r_pre` 1.005-1.017). If a maker did the same on a 2-leg aligned same-player combo, EV would be near `1.11/1.049 − 1 ≈ +6%` with legs fair at their asks, and lower with legs fair at mid. **No such quote exists in the repo**, and a same-player combo is exactly where a maker is most likely to charge for dependence.
- Teammate, opponent and cross-game pairs have dependence near zero and cannot clear the hurdle.
- Negative cells (opposed same-player, teammate overs about −0.04 in phi) matter in the other direction: a maker that applies a blanket same-game charge overprices them relative to truth only if the pair is positively oriented as built. Orient every pair before testing.
- Passive check now: FBQ-741 found 5 reportable core combos and 0 sign disagreements. That is far too few to conclude anything.

Four-quote probes are extra Kalshi writes that are not bets. CLA-004 and CLA-005 treat quote-only RFQs as an owner decision. Run T8 only with that sign-off.

## 8. Data schema: `rfq_tape.v1`

Append-only JSONL written by the placer, compacted to parquet. UTC timestamps with milliseconds.

**`rfq`** (one row per RFQ, including failures)

| Field | Type | Note |
|---|---|---|
| `rfq_id`, `combo_ticker`, `ticket_id`, `parent_ticket_id` | string | |
| `attempt_no`, `requote_trigger` | int, enum | `none`, `price_move`, `modified`, `elapsed` |
| `slate_date_et`, `t_send`, `t_delete` | date, ts | |
| `n_legs`, `n_games`, `max_legs_per_game`, `n_sports` | int | |
| `f_ask`, `f_mid`, `cal_joint`, `target_cost` | float | frozen at `t_send` |
| `minutes_to_tip`, `any_live` | float, bool | |
| `experiment_arm` | string | assigned before send |
| `outcome` | enum | `filled`, `below_floor`, `no_quote`, `cancelled`, `expired`, `aborted`, `unknown` |

**`rfq_leg`:** `rfq_id`, `leg_ticker`, `side`, `game_key`, `player`, `stat`, `line`, `ask`, `bid`, `ask_size`, `bid_size`, `snapshot_ts`, `p_cal`, `tip_ts`.

**`quote_obs`** (one row per quote per poll)

| Field | Note |
|---|---|
| `rfq_id`, `quote_id`, `poll_ts`, `created_ts`, `updated_ts`, `status` | |
| `maker_key` | salted hash of `creator_id`; the raw id is not stored |
| `yes_price`, `contracts`, `all_in`, `fee`, `m_fill`, `phi`, `phi_mid` | |
| `gate_reasons` | list |

**`accept_attempt`:** `rfq_id`, `quote_id`, `t_accept`, `quote_age_s`, `http_status`, `status_2s`, `status_4s`, `t_fill`, `filled_contracts`, `filled_all_in`, `error_code`.

Never log keys, tokens, signatures or account identifiers. Today's receipts store `rfq_creator_user_id` inside `chosen_quote`; drop it from the tape.

## 9. Leak-free walk-forward test designs

### 9.1 Common protocol

- **Unit:** RFQ attempt, not fill. Failures and declines are included.
- **Time cut:** every feature is frozen at `t_send`. Quote fields are outcomes and never features of a send decision.
- **Folds:** expanding window by ET slate date. Train on dates before `D`, score `D`. At least 14 training dates and 14 test dates.
- **Settlement:** ticket results enter training only after they were posted before the training cut.
- **Selection:** thresholds, `β̂`, maker effects and calibrators are all fitted inside the training window.
- **Exclusions:** Nov 28-29 is never used for fitting (project rule).
- **Inference:** bootstrap with 2,000 resamples, clustered by date and separately by primary game; Benjamini-Hochberg and Holm across every variant tried.
- **Registration:** write hypothesis, metric, gate and stop date to a file before the first test row. One look.
- **Leak check:** shuffle outcomes by date (skill should vanish), and assert that for every row the latest training timestamp is earlier than `t_send`.
- Dec 1-26 data have now been inspected, including by this report. Count them as training only.

### 9.2 Tests

| ID | Question | Design | Pass gate |
|---|---|---|---|
| H1 | Do quotes ever improve after 8 s? | Passive: keep polling RFQs that were already going to be rejected, for 60 s | Keep the 8 s deadline if the upper 95% bound on "a better quote arrives later" is below 5% (about 60 clean RFQs with zero events) |
| H2 | Does an identical re-RFQ improve? | Passive on natural repeats, then randomized: send again at 60 s vs 15 min | Allow only if the lower bound of the median `Δln φ` is above 0.02 |
| H3 | Accept age and fill probability | Randomize accept at about 3 s vs about 12 s on passing quotes | Tighten or relax 15 s if the fill-rate difference interval excludes 0 |
| H4 | Price model | Predict best `ln r_pre`; arms: posted multiple only; plus legs and concentration; plus spread, time, sport | Paired MAE against posted-only has an interval below 0 |
| H5 | 100x-or-less target vs larger | Randomize the target where the leg pool supports both | Share with `φ ≥ 0.90` is higher, **and** expected log growth with calibrated `p` is not lower |
| H6 | Time to tip | Randomize send time across >180, 60-180 and 5-60 min for tickets eligible in all three | Difference in pass rate survives Holm |
| H7 | Admission by `ρ` vs current builder | Paper construction on the same pool; quote both only with sign-off | Higher log score on the joint and no lower pass rate |
| H8 | Sign flips | §7, rules F1-F4 | F4 in two consecutive folds, then paper trade first |

**Power for pass-rate comparisons:** detecting 40% to 55% at 80% power and two-sided 5% needs about 175 RFQs per arm before clustering. Plan for 250-350 per arm over at least 14 dates.

**Profit claims:** none of H1-H8 can certify profit. Longshot settlement variance needs far more data than execution metrics.

## 10. Implementation tickets

| Priority | ID | Owner | Work | Acceptance test |
|---|---|---|---|---|
| P0 | **T1** Quote tape | OpenCode | Write `rfq_tape.v1` from the shared placer for every RFQ and poll, including failures. Additive logging only | Mock-client test: a no-quote, a below-floor, a cancelled and a filled RFQ each produce correct rows; no identifiers or secrets in output |
| P0 | **T2** Backfill and verify | Freebuff | Parse poll logs, receipts and `rfq_attempts` into the schema; recompute every number in §3 | §3.1 reproduces within 0.001; any mismatch is listed; each row carries its source path |
| P0 | **T3** Accept-path safety | OpenCode | 15 s age cap, status check after accept, no fallback accept on the same ladder, zero-fill check before any re-send | Tests for cancelled-after-204, expired, unknown status and duplicate-ticker; never two fills for one `ticket_id` |
| P0 | **T3b** Close the bypass | OpenCode | All live placement goes through `scripts/place_combo.py` (ad-hoc `place_*.py` scripts have bypassed it) | Every new fill row carries a tape `rfq_id` |
| P1 | **T4** Drag refit and drift alarm | Freebuff | H4 walk-forward; alarm when the rolling 3-date median log error exceeds 0.25 | Alarm fires on Dec 26 using the SLQ-012 coefficients |
| P1 | **T5** Floor and deadline shadow | Freebuff | From the tape, replay floors 0.85/0.90/0.93 and deadlines 4/8/30 s | Table of pass rate and `φ` by date, with intervals once there are 14 dates |
| P1 | **T6** `ρ` admission backtest | Freebuff | H7, with `β̂` refit per fold | Pre-registered; leak check passes |
| P2 | **T7** Passive implied dependence | Freebuff | `κ_M` and `μ_i` from naturally near-identical tickets; permutation A/A if order ever varies | Reports noise floor and pair counts per cell |
| P2 | **T8** Four-quote probes | OpenCode, **owner sign-off** | Quote-only harness for §7, rate-limited, never calls accept | Test proves no accept path is reachable; all RFQs deleted |
| P2 | **T9** Randomized timing | Freebuff design, OpenCode wiring | H3, H5, H6 arm assignment by hash of `ticket_id` and date | Arms balanced and logged before send |

Order: T1, T3 and T3b first; T2 in parallel. Nothing in P1 or P2 is trustworthy without the tape.

**Rate limits:** RFQ creation, deletion, accept and confirm are Write-bucket calls and share the shard 1 budget with order writes (saved Kalshi page, Oct 21). Five polls per RFQ is light, but back off on 429.

## 11. What would change these conclusions

- The tape shows quotes arriving or improving after 8 s: lengthen the collect window.
- Identical re-RFQs improve often: drop the change trigger.
- Fill failure does not depend on quote age: relax the 15 s cap, and model maker identity instead.
- Kalshi's current documentation describes a confirm window or quote lifetime that differs from what the logs suggest: follow the documentation. This should be checked first, since it was not possible here.
- `φ` stays near today's level for 14 or more dates: the Dec 1-16 haircut figures used elsewhere in the repo are stale and dependent studies should be rerun.

## Appendix: key sources

- Ladders: `data/real_bets/2026-12-26_D26W*.json`; also 10 rows in `data/real_kalshi_combos.jsonl`.
- Timing: `research/live_snipe/dec16_bp/run_D16_{250,500}.log`, `dec16_topups/run_D16_NO3PT1000.log`, `dec16_live/run*.out`, `dec16_r2/place_r2.py`.
- Accept and re-RFQ: `research/live_snipe/dec12_gb/place_dec12.py`, `run*_D12_*.log`, `*.jsonl`.
- Code: `scripts/place_combo.py`, `scripts/cashout_combo.py`, `research/live_snipe/preplacement_check.py`, `preplacement_gate.py`, `engine/combo_haircut.py`.
- Studies: `research/freebuff_runs/` files named in §1; `research/claude_architect/reports/CLA-002`, `CLA-004`; `research/NEGATIVE_RESULTS.md`; `research/MODEL_BLUEPRINT.md`.
