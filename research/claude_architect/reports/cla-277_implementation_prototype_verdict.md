# CLA-277 — Implementation Prototype: Verdict

**Brief:** build a working prototype for the "Verdict" heading of `research/discovery/2026-12-24_discovery.md`, with unit-test examples, a shadow-output schema, a walk-forward backtest and promotion criteria.
**Author:** Claude Architect, Worker 2. **Written:** 2026-12-27, 9:34–10:10 AM PT.
**Status:** research and shadow only. No bets, no RFQs, no production edits, no database opened.
**What ran:** every number below comes from `jq` programs executed in this session on files on disk. Python is refused in this runner, so the Python port and its test file (§9) were written against the jq reference and **have not been executed**.

---

## 0. Bottom line

The note's verdict is one line: *"No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses that match our existing gaps. Candidate experiments are in 2026-12-24_experiments.json."* CLA-187 tested it and rejected all three experiments.

This prototype turns that verdict into three things a builder can read:

1. **A leg verdict**: one row per candidate leg with the probability to use (`p_leg`), an action code for the Kalshi parlay builder and one for the Dabble 16-leg builder, and shadow flags.
2. **A ticket verdict**: one row per ticket with dollars staked, dollars paid if it wins, survival probability, expected misses, and PASS / WARN / BLOCK with reasons. Standing rules (Protected Picks on, `*PROT` on every YES player prop, Dabble exactly 16 legs, six core sports) are hard blocks.
3. **An experiment verdict**: the three candidate experiments re-scored from files on disk by a fixed decision function, rolled up to one discovery verdict. It reproduces today as `NO_NEW_EDGE` (0 of 3 experiments pass their own rules).

What the backtest shows (details in §4–§6):

| Question | Result | Sample |
|---|---|---|
| Is `p_leg` (the quote mid on a tight quote) calibrated at 90c+? | Hit 93.39% against 93.12% predicted, gap +0.28 pp (SE 0.20). Within 0.4 pp in each of four date folds | 11,428 legs, 935 games, 22 dates (Dec 3–26) |
| Does anything beat the mid? | No. The ask is worse by 0.7 ×10⁻⁴ Brier (SE 0.5); min(model, mid) is worse by 21.3 (SE 3.4) and better on 0 of 22 dates | same legs |
| Does the width screen matter? | Yes. Legs refused a probability because the quote is wider than 5c hit 87.4% against a 96.3c ask | 1,153 legs at ask 90c+ |
| Do the three experiments pass on re-scoring? | No: horizon slope z = 0.4, leg-count step z = 1.2 and 1.0, NCAAB shrink wins 7 of 14 folds (needed 14) | 28,552 leg-checkpoints; 283 tickets; 4,169 NCAAB legs |
| Do CLA-187's shadow leads repeat on Dec 26, a date it did not have in as-of form? | "Price rose 1c+" did not repeat (62 legs hit 96.8% against 93.1; in-sample gap was −2.1 pp). The re-check flag did (20 legs, 75.0% against 89.6), on a sample too small to count. The 12-hour lead kept its sign (92 legs, −3.3 pp) | one date |
| Does the ticket verdict separate winners from losers? | Tickets with 2 or more expected misses: 309 tickets, $526.16 staked, $0 returned. The rest: 30 tickets, $58.20 staked, $54.15 returned, 6 wins | 339 priced real tickets, Oct 21 – Dec 26 |
| Is the ticket win probability calibrated? | No. 6 wins against 12.55 predicted. Expected misses are close (1,687 against 1,652). Treat `p_win` as an upper bound | same tickets |

Nothing is promoted. The leg and ticket feeds are ready to run in shadow. One new observation goes on the shadow list: the protected-floor haircut of about 6c came from two dates (Dec 21–22); on Dec 23–26 protected floors under 96c hit 86.5% against an 87.1c ask (148 legs, §5.3).

A forward test is registered for today's slate (§7): 257 allowed legs written at 9:06 AM PT, before any game started, with 236.4 predicted hits.

---

## 1. What the heading says and what this prototype does

The heading has no feature of its own. It is a decision: no new edge, two supporting papers, three experiments to run. The papers' claims, as the note states them (they were not re-read; web access is withheld in this runner):

- Parlay prices sit above the product of leg prices, more so with more legs (Moshrefi, arXiv:2607.14430).
- Calibration of prediction-market prices depends on time to expiry (Le, arXiv:2602.19520; Moshrefi).

CLA-187 found both true in direction and neither usable as a rule: leg count is a stand-in for the posted multiple, and there is no same-day horizon where a calibration fix helps.

So the implementable content of "Verdict" is the set of rules that survived, plus a way to keep re-checking the ones that did not. The prototype does that in three layers.

Terms used throughout:

- **Ask, bid, mid**: the leg's own-side quote in dollars per $1 contract. Mid = (ask + bid) / 2.
- **Tight**: ask − bid of 5c or less. **90c+**: ask of 0.90 or more.
- **Lead**: minutes from the decision time to the scheduled start.
- **Selection quote**: the quote in force 6 hours before start. **Decision quote**: the quote in force 10 minutes before start (backtest) or at feed time (today's feed).
- **Gap**: realized hit rate minus predicted probability, in percentage points (pp). **SE**: standard error clustered by slate date.
- **Brier**: mean squared error of a probability against the 0/1 result. Lower is better. Differences are shown ×10⁻⁴.
- **Posted multiple**: 1 / product of leg asks. **Paid multiple**: dollars returned per dollar staked if the ticket wins, after the fee.
- **Protected floor**: a YES player prop on a `*PROT` ticker. **NO ceiling**: the NO side of a player-prop rung. **Tail line**: a game total or spread leg.

---

## 2. Data, timing and splits

| Input | What it holds | Rows used |
|---|---|---|
| `CLA-187_scripts/asof.jsonl` | Forward-tracker quotes carried forward to 10 min, 1h, 3h, 6h, 12h and 24h before start, with results; Dec 3–25 | 134,472 leg-checkpoints |
| `research/forward_tracker/log.jsonl` (rows for Dec 26 and Dec 27 tickers only) | Raw tracker quotes | 6,154 and 3,337 rows |
| `CLA-174_scripts/panel_dec26.jsonl` | Results for 1,265 Dec 26 legs | 1,265 |
| `CLA-187_scripts/wf_asof.jsonl`, `mk_wf.jsonl` | Walk-forward predictions and pricing errors already fit on strictly earlier dates | 94,020 and 283 |
| `CLA-175_scripts/tl.jsonl` | Real placed tickets, one row per ticket-leg, with ask and result | 339 fully priced tickets, 10,914 ticket-legs, 6,590 distinct legs |

New in this brief: a Dec 26 as-of panel (`asof26.jsonl`, 5,234 leg-checkpoints for 1,265 legs) built with the CLA-187 method, so the drift and horizon flags can be scored on a date CLA-187 only had as a last-quote snapshot.

Timing rules:

- A leg verdict uses only the decision quote, the selection quote and the scheduled start. All are known before the game.
- Placed legs carry no bid. Their probability is the ask minus a class offset estimated from placed legs on **strictly earlier** game dates (§5.1).
- Experiment tests use CLA-187's walk-forward predictions (fit on earlier dates, first six tracker dates training only). The NCAAB shrink was refit here the same way.
- Thresholds (5c width, 90c floor, 1c and 3c drift, 12h, 300x, 31 legs, 96c protected floor) were all set by earlier briefs on data through Dec 25 or 26. For those, Dec 3–25 is **in-sample** and only Dec 26 is a forward date. The tables say which is which.

Coverage: tracker quotes exist for NBA props, NHL points props and NCAAB game lines. NFL, NCAAF and MLB have no pre-game bid and ask history on disk; they appear only on placed tickets (§5).

---

## 3. The prototype

Three jq stages, each a single-line program saved beside this report. The same leg program produced the backtest rows and today's feed.

### 3.1 Leg verdict (`stage_a_leg_verdict.jq`)

Input: one decision row per leg (`leg`, `ticker`, `sport`, `market`, `side`, `prot`, `venue`, `lead_min`, `ask`, `bid`, `cal_p`, `quote_age_min`, `sel_ask`, `sel_bid`).

Features:

| Field | Definition |
|---|---|
| `sport` | normalised to `nba, nfl, nhl, ncaab, ncaaf, mlb` (`cbb` → `ncaab`, `cfb` → `ncaaf`) |
| `cls` | `PROT_YES` (YES player prop on a `*PROT` ticker), `YES_PROP_UNPROT`, `NO_CEIL`, `ML`, `TAIL` |
| `mid`, `width`, `tight` | (ask + bid) / 2; ask − bid; `width <= 0.05` |
| `p_leg`, `p_leg_src` | the mid when tight (`mid`); for a protected floor with an ask and no bid, ask − 0.06 (`prot_ask_minus_6c`, the CLA-269 haircut; see §5.3 for why this constant stays on watch); otherwise null |
| `counts_as_90` | tight and ask ≥ 0.90; for an ask-only protected floor, ask ≥ 0.96 |
| `lead_min`, `hz_bucket` | minutes to start; `live`, `u60`, `h1_3`, `h3_6`, `h6_12`, `h12_24`, `h24p` |
| `hz_adjust` | always 0. The horizon correction was rejected; the field exists so a consumer can see that |
| `sel_mid`, `mid_drift` | selection-quote mid; decision mid − selection mid |
| `p_model` | the production calibrated probability, carried for the audit only |

Action for the Kalshi parlay builder, first match wins:

| `kalshi_action` | Condition | Builder does |
|---|---|---|
| `BLOCK_SPORT` | sport outside the six | never use |
| `BLOCK_LIVE` | `lead_min < 0` | never use in a pre-game ticket |
| `NO_PROB` | no probability (wide quote, or no bid on an unprotected leg) | skip |
| `SWAP_TO_PROT` | unprotected YES player prop | use the `*PROT` twin and re-run this stage on the twin's own ask |
| `BELOW_90` / `PROT_BELOW_96` | has a probability but does not count as a 90%+ leg | filler only, never a "secure" leg |
| `ALLOW` | everything else | eligible; use `p_leg` |

Action for the Dabble builder: `USE_P_LEG` when a probability exists and the leg is pre-game in a core sport; else the same block codes or `NO_PROB`. Dabble has no protected concept, so an unprotected YES prop keeps its mid.

Shadow flags (logged, never acted on): `HZ_12H_PLUS` (lead ≥ 720 min), `EARLY_60` (lead ≥ 60), `ROSE_1C` (drift ≥ +1c), `FELL_3C` (drift ≤ −3c), `RECHECK_FAIL` (selection quote was tight 90c+ and now the ask is under 0.90, or the quote is wide, or the mid fell 3c), `MODEL_BELOW_90` (counts as 90 but the model says under 0.90), `QUOTE_AGE_6H` (the decision quote is 6 hours old or more).

Ceiling-rung exposure caps are the builder's job. The feed carries `player` so that when a safer ceiling rung is capped the builder moves to a different player, not to a tighter rung.

### 3.2 Ticket verdict (`stage_b_ticket_verdict.jq`)

Input: one ticket with `venue`, `stake_usd`, `contracts` (if already filled), `protected_picks` (true / false / null), `n_games`, and legs carrying `sport`, `cls`, `ask`, `p_leg`, `lead_min`.

| Field | Definition |
|---|---|
| `prod_ask`, `posted_multiple`, `u` | product of leg asks `A`; 1 / A; −ln A |
| `curve_markup` | 0.149·max(u − ln 20, 0) + 0.284·max(u − ln 300, 0) + 0.407·max(u − ln 3000, 0). The frozen CLA-177 curve; no leg-count term |
| `price_hat`, `cost_hat` | A·exp(curve_markup); all-in dollars per contract 1.07·P − 0.07·P² |
| `cost_paid`, `ln_markup`, `resid` | stake / contracts when filled; ln(P / A) with P = (1.07 − sqrt(1.1449 − 0.28·c)) / 0.14; ln_markup − curve_markup |
| `paid_multiple`, `payout_usd` | 1 / cost (paid if known, else predicted); stake × paid multiple |
| `p_win`, `exp_miss`, `p_le1_miss` | product of `p_leg`; sum of (1 − `p_leg`); chance of at most one miss under independence |
| `need_leg_p`, `have_leg_p`, `price_gap_pp` | cost^(1/n); p_win^(1/n); the difference in pp. Information only |
| `ev_usd` | p_win × payout − stake. Information only; not a verdict input |
| `weakest` | the three lowest-probability legs |

Reasons:

| Level | Reason | Condition |
|---|---|---|
| BLOCK | `NON_CORE_SPORT` | any leg outside the six sports |
| BLOCK | `YES_PROP_NOT_PROT` | Kalshi ticket with an unprotected YES player prop |
| BLOCK | `PROTECTED_PICKS_OFF` | Kalshi ticket with `protected_picks` false |
| BLOCK | `LIVE_LEG` | any leg with negative lead |
| BLOCK | `DABBLE_NOT_16_LEGS` | Dabble slip with any leg count other than 16 |
| WARN | `PROTECTED_PICKS_NOT_ASSERTED` | Kalshi ticket with `protected_picks` null |
| WARN | `UNPRICED_LEG` | a leg without an ask or without a probability |
| WARN | `POSTED_300X_PLUS` | posted multiple of 300 or more |
| WARN | `LEGS_31_PLUS` | Kalshi ticket with 31 or more legs |
| WARN | `PROT_YES_UNDER_96C` | a protected floor priced under 96c |
| WARN | `EXP_MISS_2_PLUS` | expected misses of 2 or more |

`verdict` is BLOCK if any block reason, else WARN if any warn reason, else PASS. A first draft also warned when `need_leg_p` exceeded `have_leg_p`. It fired on 331 of 339 real tickets, which is a statement about price and not about accuracy, so it was demoted to the `price_gap_pp` field before the final run.

### 3.3 Experiment verdict (`stage_c_decide.jq`)

Input: one record per paired comparison (`exp`, candidate, baseline, pass rule, `delta` = baseline loss − candidate loss, date-clustered `se`, folds and folds won, `required`).

- Rule `ci_lower_above_zero`: PASS when delta − 1.96·SE > 0.
- Rule `every_fold`: PASS when the candidate wins every fold.
- Otherwise `FAIL_WORSE` when delta + 1.96·SE < 0, else `FAIL_NO_GAIN`.

An experiment is `CANDIDATE` only if all its required tests pass, else `REJECT`. The discovery verdict is `NO_NEW_EDGE` when no experiment is a candidate. The pass rules are the ones written in `2026-12-24_experiments.json` before any test was run.

---

## 4. Backtest of the leg verdict

32,368 legs with a result, Dec 3–26, each judged on the quote in force 10 minutes before start, with the quote 6 hours out as the selection quote.

Action counts: ALLOW 10,227 (NCAAB tail lines 6,104, NO ceilings 3,963, NCAAB moneylines 160); SWAP_TO_PROT 5,225 (1,201 of them at 90c+); BELOW_90 14,819; NO_PROB 2,097. The tracker holds no `*PROT` tickers, so no protected floor appears here; they are scored on placed tickets in §5.3.

### 4.1 Calibration of `p_leg` at 90c+, by date fold

Legs with `counts_as_90` true (ALLOW plus the 90c+ unprotected YES props, which matter for Dabble).

| Fold | Legs | Dates | Games | Predicted | Hit | Gap pp (SE) | Brier mid | Brier ask | Brier model | Brier min(model, mid) |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 3–8 | 3,161 | 6 | 309 | 93.00 | 93.07 | +0.07 (0.46) | 0.06391 | 0.06396 | 0.06653 | 0.06630 |
| Dec 9–14 | 3,020 | 6 | 252 | 93.16 | 93.34 | +0.18 (0.16) | 0.06104 | 0.06117 | 0.06361 | 0.06334 |
| Dec 15–20 | 2,306 | 5 | 195 | 93.13 | 93.45 | +0.33 (0.51) | 0.06057 | 0.06061 | 0.06258 | 0.06246 |
| Dec 21–25 | 2,534 | 4 | 160 | 93.33 | 93.65 | +0.32 (0.50) | 0.05875 | 0.05888 | 0.06125 | 0.06093 |
| Dec 26 (forward) | 407 | 1 | 19 | 92.34 | 94.35 | +2.00 (one date) | 0.05366 | 0.05330 | 0.05332 | 0.05369 |
| **All** | **11,428** | **22** | **935** | **93.12** | **93.39** | **+0.28 (0.20)** | **0.06097** | **0.06104** | 0.06332 | 0.06310 |

Check against CLA-187: its 11,021 legs at the 10-minute checkpoint with gap +0.2 pp are the first four rows here (11,021 legs, +0.21).

The mid has the lowest Brier score in all four multi-date folds. On Dec 26 legs ran 2 pp above the mid, so every higher forecast scored better that day; one date of 19 games does not change the ordering.

### 4.2 By leg class

| Action and class | Legs | Dates | Games | Predicted | Hit | Gap pp (SE) |
|---|---|---|---|---|---|---|
| ALLOW, NBA NO ceilings | 3,264 | 18 | 117 | 92.81 | 93.23 | +0.42 (0.47) |
| ALLOW, NHL NO ceilings | 699 | 15 | 109 | 91.62 | 92.42 | +0.80 (1.06) |
| ALLOW, NCAAB tail lines | 6,104 | 19 | 701 | 93.69 | 93.92 | +0.24 (0.36) |
| ALLOW, NCAAB moneylines | 160 | 19 | 160 | 95.63 | 95.63 | −0.01 (1.37) |
| SWAP_TO_PROT, NBA YES props at 90c+ (unprotected twin) | 1,201 | 18 | 117 | 91.62 | 91.42 | −0.19 (0.56) |

No class departs from its mid by one standard error and a half.

### 4.3 Reliability by probability band

90c+ legs:

| `p_leg` band | Legs | Predicted | Hit | Gap pp (SE) |
|---|---|---|---|---|
| under 0.92 | 4,272 | 90.15 | 90.66 | +0.51 (0.43) |
| 0.92–0.94 | 2,503 | 92.75 | 92.77 | +0.02 (0.37) |
| 0.94–0.96 | 2,008 | 94.74 | 94.57 | −0.17 (0.55) |
| 0.96–0.98 | 2,172 | 96.76 | 97.33 | +0.57 (0.32) |
| 0.98+ | 473 | 98.18 | 98.31 | +0.13 (0.53) |

Every leg with a probability (the Dabble builder's universe, `dabble_action = USE_P_LEG`):

| `p_leg` band | Legs | Predicted | Hit | Gap pp (SE) |
|---|---|---|---|---|
| under 0.70 | 3,273 | 61.29 | 62.27 | +0.98 (0.96) |
| 0.70–0.80 | 6,932 | 74.94 | 75.89 | +0.96 (0.48) |
| 0.80–0.85 | 4,458 | 82.45 | 82.26 | −0.20 (0.62) |
| 0.85–0.90 | 5,796 | 87.40 | 87.78 | +0.39 (0.42) |
| 0.90+ | 9,812 | 93.78 | 94.05 | +0.27 (0.21) |
| All | 30,271 | 83.06 | 83.52 | +0.46 (0.19) |

By class at `p_leg` of 0.80 or more: NO ceilings 7,808 legs, +0.31 (SE 0.43); tail lines 9,017, +0.09 (0.36); unprotected YES props 3,006, +0.28 (0.65); moneylines 235, −0.47 (1.97).

### 4.4 The mid against the alternatives

Paired Brier difference on the 11,428 legs, alternative minus mid, ×10⁻⁴. Positive means the alternative is worse.

| Alternative | All sports (SE) | Dates alternative better | Excluding NCAAB (SE) | Dates better |
|---|---|---|---|---|
| Ask | +0.71 (0.54) | 9 of 22 | +0.38 (0.99) | 9 of 19 |
| min(model, mid) | +21.32 (3.39) | 0 of 22 | −0.12 (0.24) | 10 of 19 |
| Model (`cal_p`) | +23.50 (4.41) | 3 of 22 | not run | |

The min rule loses because the model marks many NCAAB lines far below a price that is right. Legs flagged `MODEL_BELOW_90` hit 91.77% against a mid of 91.34% (2,503 legs, +0.43 pp, SE 0.50); outside NCAAB 89.20% against 89.25% (639 legs). The model's doubt carries no information beyond the price. Outside NCAAB the min rule and the mid are level, so nothing is gained there either. This agrees with CLA-265 and CLA-266.

### 4.5 What the width screen removes

| Set | Legs | Ask | Hit | Hit − ask pp |
|---|---|---|---|---|
| `NO_PROB`, ask 90c+ | 1,153 | 96.28 | 87.42 | −8.9 |
| `NO_PROB`, all | 2,097 | 87.83 | 80.40 | −7.4 |

A 96c ask on a wide quote has been an 87% leg. This is the largest effect in the brief and it is already a rule (CLA-125, CLA-174); the verdict feed makes it impossible to read a probability off such a leg.

### 4.6 Shadow flags: Dec 3–25 against the forward date

Gap is hit minus the mid named in the row. The thresholds were set on Dec 3–25, so only Dec 26 is out of sample.

| Flag | Dec 3–25: legs | Gap pp (SE) | Dec 26: legs | Predicted | Hit | Reading |
|---|---|---|---|---|---|---|
| Rose 1c+ (legs 90c+ at selection; vs decision mid) | 1,203 | −2.10 (1.05) | 62 | 93.10 | 96.77 | Did not repeat. All Dec 26 legs ran +1.3 at selection |
| Rose 1c+ (any leg 90c+ at decision) | 2,581 | −0.87 (two halves −0.73 and −1.17) | 89 | 92.06 | 95.51 | Did not repeat |
| Fell 3c+ (legs 90c+ at selection; vs selection mid) | 99 | −7.32 (4.28) | 3 | 93.50 | 0 of 3 | Same sign, three legs |
| `RECHECK_FAIL` (vs selection mid) | 537 | H1 +0.02 (1.76), H2 −2.12 (2.14) | 20 | 89.57 | 75.00 | Same sign, 20 legs |
| `MODEL_BELOW_90` (vs decision mid) | 2,457 | +0.43 and +0.46 by half | 46 | 89.21 | 89.13 | Null again |
| `QUOTE_AGE_6H` (vs decision mid) | 699 | +2.04 (1.22) then −0.26 (1.00) | 22 | 91.98 | 86.36 | No stable sign |

`RECHECK_FAIL` by cause, all 22 dates, against the selection mid: ask now under 90c, 498 legs, −0.56 pp (SE 1.27); quote now wide, 34 legs, hit 79.4% against 92.9 (−13.5, SE 7.6); mid fell 3c but still 90c+, 25 legs, +1.8 (SE 4.3). Outside NCAAB the flag covers 284 legs at −0.96 pp (SE 2.08). The part of the flag with a real effect is the wide-quote part, which the `NO_PROB` action already handles.

Legs that pass the re-check hit +0.13 pp (5,013 legs, Dec 3–14), +0.27 (2,805, Dec 15–25) and +1.99 (340, Dec 26) against their mid.

### 4.7 Horizon: tight 90c+ quotes by checkpoint

| Checkpoint | Dec 3–14: legs, gap (SE) | Dec 15–25: legs, gap (SE) | Dec 26: legs, gap |
|---|---|---|---|
| 10 min | 6,181, +0.12 (0.24) | 4,840, +0.32 (0.33) | 407, +2.00 |
| 1h | 5,982, +0.13 (0.28) | 4,485, +0.16 (0.32) | 381, +1.30 |
| 3h | 5,393, +0.09 (0.31) | 3,370, +0.09 (0.49) | 378, +1.40 |
| 6h | 4,142, −0.08 (0.27) | 2,780, −0.02 (0.53) | 365, +1.29 |
| 12h | 1,815, −0.58 (0.57) | 1,190, −1.20 (1.10) | 92, −3.28 |
| 24h | 238, −0.21 (1.30) | 177, +0.80 (0.93) | none |

The 12-hour row is negative in both halves and on the forward date, where every nearer checkpoint was positive. Pooled: 3,097 legs on 21 dates, mid 92.92, hit 92.02, gap −0.90 pp (SE 0.55, z = −1.6), negative on 12 of 21 dates. NBA props −1.23 (SE 0.93, 1,433 legs); NCAAB lines −0.61 (SE 0.97, 1,664 legs).

Where it comes from: 340 of those legs were no longer tight 90c+ ten minutes before start and hit 86.2% against a 12-hour mid of 89.3. The 2,757 that stayed hit 92.75% against 93.37. So 11% of the legs carry about 38% of the shortfall, and the 10-minute re-check removes them.

This is still below the bar (z of 2 on new dates). It stays a shadow flag, `HZ_12H_PLUS`, and `hz_adjust` stays 0.

---

## 5. Backtest of the ticket verdict

339 real Kalshi tickets with every leg priced and graded, Oct 21 – Dec 26: $584.35 staked, $54.15 returned, 6 winners.

### 5.1 Probability for a placed leg with no bid

Placed legs have an ask and no bid, so the mid is not available. The replay uses `p_leg = ask − offset(class)`, where the offset for a ticket placed on date D is

`offset = (sum of (ask − result) over distinct placed legs with ask ≥ 0.80 and game date before D, + 100 × 0.011) / (count + 100)`, clamped to [0, 0.10].

The prior of 1.1c is the measured ask-to-mid distance at 90c+ (CLA-103). Classes: moneyline, NO ceiling, tail line, unprotected YES prop, protected floor under 96c, protected floor at 96c+.

A first pass estimated the offset on all asks with no floor at zero. It pushed some classes above their ask (unprotected YES props at 90c+: predicted 92.8, ask 91.9, hit 89.5). The floor at zero and the 80c cut were added after seeing that, so this formula has had one revision on the test data. Both passes are in the scripts folder's history; the numbers below are from the second.

Offsets entering Dec 21 and Dec 26: NO ceilings 0.000 and 0.000; tail lines 0.012 and 0.011; moneylines 0.003 and 0.012; unprotected YES props 0.000 and 0.003; protected floors under 96c 0.018 (8 earlier legs) and 0.051 (488); protected floors at 96c+ 0.010 (2) and 0.000 (51).

Distinct placed legs on tickets from Dec 1 on (walk-forward test):

| Set | Legs | Dates | Ask | `p_leg` | Hit | Gap pp (SE) | Brier `p_leg` | Brier ask |
|---|---|---|---|---|---|---|---|---|
| All | 4,130 | 17 | 86.26 | 85.71 | 85.59 | −0.12 (0.48) | 0.11634 | 0.11644 |
| Ask 90c+ | 1,737 | 17 | 92.75 | 92.30 | 91.65 | −0.64 (0.51) | 0.07600 | 0.07607 |
| NO ceilings 90c+ | 991 | 14 | 92.89 | 92.89 | 92.53 | −0.35 (0.75) | 0.06866 | 0.06866 |
| Tail lines 90c+ | 300 | 12 | 92.51 | 91.55 | 91.67 | +0.12 (0.48) | 0.07635 | 0.07637 |
| Unprotected YES props 90c+ | 229 | 13 | 91.93 | 91.91 | 89.52 | −2.39 (2.53) | 0.09401 | 0.09402 |
| Protected floors 90–95c | 159 | 5 | 92.23 | 89.49 | 86.79 | −2.70 (3.03) | 0.11646 | 0.11747 |
| Protected floors 96c+ | 40 | 4 | 97.43 | 96.82 | 100.0 | +3.18 | 0.00113 | 0.00078 |

The offset form is calibrated overall and improves on the ask by a hair. It is a stand-in for the mid, good enough for ticket sums; it is not a finding.

### 5.2 Replay by verdict

Every historical ticket lacks a recorded Protected Picks flag, so each one carries `PROTECTED_PICKS_NOT_ASSERTED` and none can be PASS as logged. The table separates that reason out.

| Verdict | Tickets | Staked | Returned | Wins | Predicted wins (`p_win`) | Paid for | Misses | Predicted misses |
|---|---|---|---|---|---|---|---|---|
| BLOCK (`YES_PROP_NOT_PROT`) | 214 | $385.95 | $39.12 | 3 | 6.40 | 8.26 | 1,049 | 1,045.8 |
| WARN for a structural reason | 115 | $184.33 | $0.00 | 0 | 2.26 | | | |
| Would PASS with Protected Picks asserted | 10 | $14.07 | $15.03 | 3 | 3.89 | | | |
| **All** | **339** | **$584.35** | **$54.15** | **6** | **12.55** | **16.12** | **1,687** | **1,651.6** |

"Paid for" is the sum of all-in cost per contract: the number of wins the prices charged for. "Predicted wins" is the sum of `p_win`.

By warn reason:

| Split | Tickets | Staked | Returned | Wins | Predicted wins | Paid for |
|---|---|---|---|---|---|---|
| `EXP_MISS_2_PLUS` | 309 | $526.16 | $0.00 | 0 | 3.41 | |
| Expected misses under 2 | 30 | $58.20 | $54.15 | 6 | 9.14 | |
| `POSTED_300X_PLUS` | 152 | $248.74 | $0.00 | 0 | 0.14 | 0.43 |
| `LEGS_31_PLUS` | 166 | $276.87 | $0.00 | 0 | 1.26 | 2.22 |
| Under 300x and 30 legs or fewer | 120 | $212.51 | $54.15 | 6 | 11.23 | 13.73 |
| `PROT_YES_UNDER_96C` | 54 | $94.43 | $0.00 | 0 | 1.40 | 2.18 |

By posted multiple:

| Posted multiple | Tickets | Staked | Returned | Wins | Predicted wins | Paid for | Misses | Predicted misses |
|---|---|---|---|---|---|---|---|---|
| under 20x | 52 | $107.25 | $54.15 | 6 | 10.79 | 12.54 | 96 | 92.9 |
| 20–100x | 71 | $120.10 | $0.00 | 0 | 1.27 | 2.47 | 251 | 264.1 |
| 100–300x | 64 | $108.26 | $0.00 | 0 | 0.36 | 0.68 | 298 | 296.3 |
| 300–3,000x | 129 | $216.08 | $0.00 | 0 | 0.14 | 0.40 | 841 | 801.2 |
| 3,000x+ | 23 | $32.66 | $0.00 | 0 | 0.003 | 0.035 | 201 | 197.0 |

Stability of the two size warnings across three periods (tickets to Nov 30, Dec 1–14, Dec 15–26):

| Set | Period 1 | Period 2 | Period 3 |
|---|---|---|---|
| `POSTED_300X_PLUS`: tickets, staked, wins | 66, $109.49, 0 | 31, $35.56, 0 | 55, $103.69, 0 |
| `LEGS_31_PLUS`: tickets, staked, wins | 54, $79.89, 0 | 48, $57.29, 0 | 64, $139.69, 0 |
| Neither: tickets, staked, returned, wins (predicted) | 59, $99.10, $45.60, 4 (5.30) | 32, $33.53, $1.89, 1 (3.74) | 29, $79.88, $6.66, 1 (2.19) |

Reading:

- The six winners all had fewer than 2 expected misses and a posted multiple under 5x. Three of them were BLOCK under today's `*PROT` rule (they pre-date it).
- Expected misses are close to realized (1,652 against 1,687, 2% low). The win count is not: 6 against 12.55 over all tickets, roughly two standard deviations short; among the 30 tickets under 2 expected misses, 6 against 9.14. Six wins cannot assign the shortfall to a cause. **Read `p_win` as an upper bound and use `exp_miss` for budgeting.**
- The 300x and 31-leg warnings held in every period, but they cost nothing to "predict": such tickets were expected to win 0.14 and 1.26 times in total. They are price and length facts, already known from CLA-187 and CLA-265, written as audit lines.
- The price curve's residual on these tickets: mean absolute `resid` 0.327 against 0.625 for the plain ask product (CLA-187's walk-forward figure for the same curve is 0.332).

### 5.3 Protected floors under 96c, by date

All distinct placed protected floors priced under 96c:

| Game date | Legs | Ask | Hit | Hit − ask pp |
|---|---|---|---|---|
| Dec 21 | 248 | 86.42 | 78.63 | −7.8 |
| Dec 22 | 37 | 84.73 | 78.38 | −6.4 |
| Dec 23 | 52 | 89.96 | 90.38 | +0.4 |
| Dec 25 | 33 | 87.09 | 84.85 | −2.2 |
| Dec 26 | 63 | 84.76 | 84.13 | −0.6 |
| Dec 21–22 | 285 | 86.2 | 78.6 | −7.6 |
| Dec 23–26 | 148 | 87.1 | 86.5 | −0.6 |

The 6c protected haircut reported by CLA-269 and CLA-210 rests on the first two dates. On the next three, protected floors under 96c hit at their ask, and the walk-forward offset (which had learned 4–5c by then) scored worse than the raw ask on each of those dates. Five dates cannot settle this. What it changes here:

- `counts_as_90` for a protected floor stays at ask 96c+ (40 of 40 placed legs hit; CLA-268 reports 91 of 91).
- The 6c constant in `p_leg_src = prot_ask_minus_6c` is a parameter on watch, not a measured fact. The feed should take it from the walk-forward offset table (5.1c entering Dec 26) once that table runs daily.

---

## 6. Experiment verdicts, recomputed

Output: `shadow_verdict_discovery.json`. Delta is baseline loss minus candidate loss; positive means the candidate is better.

| Experiment | Candidate vs baseline | Rule | n | Folds won | Delta | SE | z | Test |
|---|---|---|---|---|---|---|---|---|
| Leg-count markup curve | step in leg count vs flat markup | CI lower > 0 (required) | 283 tickets | 17 of 32 days | +0.0258 | 0.0217 | 1.19 | FAIL_NO_GAIN |
| | step in leg count vs linear in leg count | CI lower > 0 (required) | 283 | 22 of 32 | +0.0301 | 0.0310 | 0.97 | FAIL_NO_GAIN |
| | step in leg count vs one slope in posted multiple | information | 283 | 9 of 32 | −0.0999 | 0.0354 | −2.82 | FAIL_WORSE |
| | three-knot curve + ln(legs) vs three-knot curve | information | 283 | 11 of 32 | −0.0147 | 0.0052 | −2.83 | FAIL_WORSE |
| Horizon slope for 90%+ legs | horizon-specific slope vs pooled slope | CI lower > 0 (required) | 28,552 leg-checkpoints | 6 of 15 dates | +0.03 ×10⁻⁴ | 0.07 ×10⁻⁴ | 0.39 | FAIL_NO_GAIN |
| | horizon-specific slope vs raw mid | information | 28,552 | 6 of 15 | −0.54 ×10⁻⁴ | 0.21 ×10⁻⁴ | −2.53 | FAIL_WORSE |
| | horizon offset vs raw mid | information | 28,552 | 8 of 15 | −0.27 ×10⁻⁴ | 0.19 ×10⁻⁴ | −1.44 | FAIL_NO_GAIN |
| NCAAB 90%+ ask-shrink | fitted shrink weight vs raw ask | every fold (required) | 4,169 legs | 7 of 14 dates | +1.01 ×10⁻⁴ | 0.85 ×10⁻⁴ | 1.19 | FAIL_NO_GAIN |
| | flat 0.945 cap vs raw ask | information | 4,169 | 3 of 14 | −4.71 ×10⁻⁴ | 1.56 ×10⁻⁴ | −3.02 | FAIL_WORSE |
| | raw mid vs raw ask | information | 4,169 | 9 of 14 | +1.45 ×10⁻⁴ | 1.05 ×10⁻⁴ | 1.38 | FAIL_NO_GAIN |

Units: mean absolute error of ln(price / ask product) for the first experiment, Brier for the other two.

| Experiment | Required tests passed | Decision |
|---|---|---|
| `parlay_leg_count_markup_curve` | 0 of 2 | REJECT |
| `ask_anchored_horizon_slope_90pct_legs` | 0 of 1 | REJECT |
| `season_grouped_cv_ncaab_90pct_ask_shrink` | 0 of 1 | REJECT |
| **Discovery verdict** | 0 candidates of 3 | **`NO_NEW_EDGE`** |

Notes:

- The first two experiments are scored from CLA-187's saved walk-forward rows and reproduce its figures (0.509 against 0.535; −0.100, SE 0.035). The value here is that the decision is now a function, not a paragraph.
- The NCAAB shrink was refit in this session on the as-of 10-minute panel (one weight on the log-odds of the ask, fit by Newton steps on earlier dates; weight 0.907 on the first test date and 0.922 on the last). CLA-187 ran it on changed-quote rows and got 7 of 15 days; this run gets 7 of 14. Same verdict.
- The experiments asked for 2024–25 and 2025–26 training data. No pre-game Kalshi quote history exists on disk before Dec 3, 2026, so the folds are dates inside one month. That is a weaker test than the one written, and it is stated in each output row as `data_through`.

---

## 7. Today's shadow output and the registered forward test

`shadow_verdict_legs_2026-12-27.jsonl`: 1,310 legs for the Dec 27 slate (NBA props and NHL points), quotes as of 9:05:52 AM PT. The first game starts at 12:00 PM PT, so every row was written before any result.

| `kalshi_action` | Legs | Note |
|---|---|---|
| ALLOW | 257 | all NO ceilings: 222 NBA, 35 NHL; 149 players, 19 games; mean `p_leg` 0.920 |
| SWAP_TO_PROT | 448 | 115 of them at 90c+ on the unprotected twin |
| BELOW_90 | 603 | |
| NO_PROB | 2 | |

Flags on the 257 allowed legs: `EARLY_60` on all (the feed was cut 3 to 9 hours before the starts), `MODEL_BELOW_90` on 33, `ROSE_1C` on 6. No leg is in the 12-hour bucket.

**Registered before results:**

| Set | Legs | Predicted hits | Counts against the mid anchor if |
|---|---|---|---|
| ALLOW | 257 | 236.4 (92.0%) | fewer than 224 hit |
| 90c+ unprotected YES props (Dabble view) | 115 | 105.5 (91.8%) | reported only |
| All `counts_as_90` | 372 | 342.0 | reported only |

The 224 threshold is two day-level standard deviations below the prediction. The day-to-day spread of the gap for allowed NO ceilings was about 2.5 pp on dates with 150 or more legs (19 dates, range −6.2 to +5.1 including small dates). One date cannot confirm or reject anything; it adds a row to §4.1.

`shadow_verdict_tickets_2026-12-27.jsonl` holds four example tickets built from that feed (highest `p_leg` first, ask capped at 97c, one leg per player). They illustrate the schema and were **not placed**:

| Ticket | Legs | Stake | Posted | Paid multiple (predicted) | Pays | `p_win` | Expected misses | Verdict |
|---|---|---|---|---|---|---|---|---|
| Kalshi, 8 NO ceilings in 8 games, Protected Picks on | 8 | $5.00 | 1.32x | 1.29x | $6.47 | 0.695 | 0.355 | PASS |
| Same ticket, Protected Picks off | 8 | $5.00 | 1.32x | 1.29x | $6.47 | 0.695 | 0.355 | BLOCK `PROTECTED_PICKS_OFF` |
| Dabble, 16 legs, 16 players, 9 games | 16 | $5.00 | not supplied | | | 0.494 | 0.690 | PASS |
| Dabble, 15 legs | 15 | $5.00 | not supplied | | | 0.517 | 0.645 | BLOCK `DABBLE_NOT_16_LEGS` |

The Kalshi example shows the cost of safety in dollars: eight legs at 95–96c pay $6.47 on $5.00 and need 96.8% per leg to break even against 95.6% predicted (`price_gap_pp` 1.26, `ev_usd` −$0.50). The verdict is about accuracy and rule compliance, so it is PASS; the price fields are there for whoever decides whether the ticket is worth buying.

The Dabble examples use Kalshi mids as the probability for the same player, stat, threshold and side. A Dabble line at a different threshold needs its own probability; this feed does not supply one.

---

## 8. Shadow-output schema

Four schemas. All rows carry `feed: "CLA277-VERDICT"` and `shadow_only: true`.

**`cla277.verdict.leg.v1`** (one line per leg; real row from today's feed):

```json
{"schema":"cla277.verdict.leg.v1","feed":"CLA277-VERDICT","shadow_only":true,
 "as_of":"2026-12-27T09:05:52-08:00","slate":"2026-12-27","venue":"kalshi","sport":"nba",
 "game_id":"401910202","start_pt":"2026-12-27T16:00:00-08:00",
 "ticker":"KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-4","side":"no",
 "leg":"KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-4:no","player":"Luguentz Dort",
 "market":"player_threes","cls":"NO_CEIL","prot":false,"lead_min":414,"hz_bucket":"h6_12",
 "ask":0.83,"bid":0.82,"mid":0.825,"width":0.01,"tight":true,"p_leg":0.825,"p_leg_src":"mid",
 "p_model":0.8294,"hz_adjust":0,"quote_age_min":53,"sel_mid":0.825,"mid_drift":0,
 "counts_as_90":false,"flags":["EARLY_60"],"kalshi_action":"BELOW_90",
 "dabble_action":"USE_P_LEG","y":null}
```

**`cla277.verdict.ticket.v1`** (one line per ticket; real row for the first example ticket, `weakest` shortened):

```json
{"schema":"cla277.verdict.ticket.v1","feed":"CLA277-VERDICT","shadow_only":true,
 "ticket_id":"CLA277-EX-K8-2026-12-27","tag":"example_not_placed","venue":"kalshi",
 "slate":"2026-12-27","ts_pt":"2026-12-27T09:05:52-08:00","stake_usd":5,"contracts":null,
 "n_legs":8,"n_games":8,"legs_per_game":1,"n_prot_yes":0,"n_prot_under_96":0,
 "n_unpriced":0,"n_noprob":0,"prod_ask":0.759752906961715,"posted_multiple":1.32,"u":0.2748,
 "curve_markup":0,"price_hat":0.759753,"cost_hat":0.77253,"cost_paid":null,"ln_markup":null,
 "resid":null,"paid_multiple":1.29,"payout_usd":6.47,"p_win":0.6954772517379357,
 "exp_miss":0.355,"p_le1_miss":0.9539,"need_leg_p":0.9683,"have_leg_p":0.9556,
 "price_gap_pp":1.26,"ev_usd":-0.5,"protected_picks":true,
 "weakest":[{"leg":"KXNBAAST-26DEC27BKNNYK-NYKKTOWNS32-8:no","cls":"NO_CEIL","p_leg":0.95}],
 "block_reasons":[],"warn_reasons":[],"verdict":"PASS","misses":null,"won":null}
```

**`cla277.verdict.experiment.v1`** (one per experiment, inside the discovery object): `exp`, `unit`, `data_through`, `required_tests`, `required_passed`, `decision`, and `tests[]` with `cand`, `base`, `rule`, `required`, `n`, `folds`, `folds_won`, `cand_loss`, `base_loss`, `delta`, `se`, `z`, `ci_lo`, `ci_hi`, `test`.

**`cla277.verdict.discovery.v1`** (one object): `note`, `heading`, `computed_pt`, `n_experiments`, `n_candidate`, `discovery_verdict`, `leg_probability_rule` (`mid_on_tight_quote`), `horizon_adjustment` (0), `leg_count_price_term` (0), `experiments[]`.

How each consumer reads it:

| Consumer | Reads | Uses |
|---|---|---|
| Kalshi parlay builder | leg rows | Candidates are `kalshi_action == "ALLOW"`. `p_leg` is the leg probability. `SWAP_TO_PROT` means fetch the `*PROT` twin and re-run the leg stage on it. If a ceiling rung is at its exposure cap, take the next `player`, not a tighter rung. Flags are ignored |
| Dabble 16-leg builder | leg rows | Candidates are `dabble_action == "USE_P_LEG"` with the same player, stat, threshold and side as the Dabble line. Budget on the sum of (1 − `p_leg`). The slip must have 16 legs or the ticket stage blocks it |
| Pre-bet audit | ticket row | `verdict`, `block_reasons`, `warn_reasons`, `stake_usd`, `payout_usd`, `exp_miss`, `weakest`. Any block reason stops the ticket. `protected_picks` must be passed as true by the placer; null is a warning, false a block |
| Post-mortem | leg and ticket rows after grading | fills `y`, `misses`, `won`; tabulates gap by flag and by `p_leg` band (§4.1, §4.6 layouts) and dollars by verdict (§5.2 layout) |
| Research queue | discovery object | re-run after each new graded slate; a change from `NO_NEW_EDGE` is the trigger to open a validation brief |

Proposed location once it runs daily: `research/claude_architect/shadow/cla277_verdict_{legs,tickets}_<date>.jsonl` (the directory does not exist; nothing was written outside the scripts folder).

---

## 9. Prototype files and unit tests

All under `research/claude_architect/reports/CLA-277_scripts/`.

| File | What it is | Executed here |
|---|---|---|
| `stage_a_leg_verdict.jq`, `stage_b_ticket_verdict.jq`, `stage_c_decide.jq` | the three verdict stages | yes (inline) |
| `stage_a0_*.jq`, `stage_b0_ticket_inputs_replay.jq`, `stage_c_exp{1,2,3}_tests.jq`, `extract_*.jq`, `example_tickets_today.jq`, `bt_*.jq` | input builders, experiment scorers, backtest tables | yes (inline) |
| `cla277_verdict.py`, `test_cla277_verdict.py` | Python port (`leg_verdict`, `ticket_verdict`, `decide`, `experiment_rollup`, CLI) and unittest file | **no** — written against the jq reference by a helper session; Python is refused in this runner |
| `tests/leg_fixtures.jsonl` → `leg_golden.jsonl`; `tests/ticket_fixtures.jsonl` → `ticket_golden.jsonl`; `tests/decide_fixtures.jsonl` → `decide_golden.json` | hand-made cases and the jq stage's output on them | goldens produced by running the jq stages |
| `README.md` | invocation line per stage, golden values, traps | |

The saved `.jq` files cannot be run with `jq -f` here; each is pasted inline. The helper session re-ran the three core stages from the saved text and compared the bytes with the outputs used in this report (result in the README).

Unit-test examples (each is a fixture row; expected values follow from §3 and are checked against the jq golden):

| Case | Input | Expected |
|---|---|---|
| NO ceiling, tight, 90c+ | NBA `player_points` NO, ask 0.93, bid 0.91, lead 120 | `p_leg` 0.92, `counts_as_90` true, `ALLOW`, flags `[EARLY_60]` |
| Width boundary | ask 0.90, bid 0.85 | tight (width 0.05), `p_leg` 0.875, `ALLOW` |
| Wide quote | ask 0.96, bid 0.80 | `p_leg` null, `NO_PROB` for both builders |
| Unprotected YES prop | NBA `player_rebounds` YES, ask 0.92, bid 0.90, `prot` false | `SWAP_TO_PROT` for Kalshi, `USE_P_LEG` for Dabble, `p_leg` 0.91 |
| Protected floor, ask only, 0.97 | `prot` true, bid null | `p_leg` 0.91 (`prot_ask_minus_6c`), `counts_as_90` true, `ALLOW` |
| Protected floor, ask only, 0.93 | `prot` true, bid null | `p_leg` 0.87, `PROT_BELOW_96` |
| In play | lead −5 | `BLOCK_LIVE` |
| Other sport | sport `soccer` | `BLOCK_SPORT` |
| Re-check | selection 0.93 / 0.91, decision 0.89 / 0.87 | `mid_drift` −0.04, flags include `FELL_3C` and `RECHECK_FAIL`, action `BELOW_90` |
| Kalshi ticket, Protected Picks false | 8 allowed legs | BLOCK `PROTECTED_PICKS_OFF` |
| Kalshi ticket with one unprotected YES prop | | BLOCK `YES_PROP_NOT_PROT` |
| Dabble slip of 15 or 17 legs | | BLOCK `DABBLE_NOT_16_LEGS` |
| 40 legs at ask 0.86 | posted 417x | WARN `POSTED_300X_PLUS`, `LEGS_31_PLUS`, `EXP_MISS_2_PLUS` |
| Curve check | posted 1,000x | `curve_markup` 0.925 |
| Decide | delta 0.03, SE 0.01, rule CI | PASS (lower bound 0.0104) |
| Decide | delta 0.0001, 7 of 14 folds, rule every fold | FAIL_NO_GAIN |

Porting traps recorded for whoever runs the Python: jq `round` is half away from zero (Python's is not); jq `x // y` treats `false` as missing, so `protected_picks` must be passed through untouched; `0.0501`, `0.8999` and `0.9599` are the comparison constants that make 5c, 90c and 96c inclusive under floating point.

---

## 10. Promotion criteria

| Item | Status now | Promote when | Drop when |
|---|---|---|---|
| Leg feed (`p_leg` = mid on tight quotes, action codes) | Shadow-ready. It restates rules already in force | Wire into the builders as a read-only input after 5 graded slates where `ALLOW` legs hit within 2 clustered SE of predicted and the Python port passes its tests against the jq goldens | A slate-clustered gap beyond −1.5 pp over 10 or more new dates |
| Ticket verdict blocks (standing rules) | Shadow-ready | Same 5 slates with zero false blocks on tickets that follow the rules | n/a: these are standing rules |
| `EXP_MISS_2_PLUS` as a warning | Supported in replay (309 tickets, 0 wins, 3.4 predicted) | Keep as a warning. Not a block: it predicts what the arithmetic already says | n/a |
| `p_win` as a calibrated number | **Not calibrated** (6 wins against 12.55) | 60 or more new tickets under 2 expected misses with wins inside the 95% range of the prediction | Stays "upper bound" until then |
| Horizon correction, leg-count price term, NCAAB shrink or cap | **Rejected** (§6) | CLA-187's re-open rules stand: 30 new dates with paired-Brier z ≥ 2 over both the pooled fit and the mid; 100 new tickets over 20 days with a 5% error cut | Already dropped |
| `HZ_12H_PLUS` | Shadow. −0.90 pp (SE 0.55) on 21 dates, same sign on the forward date | 20 new dates and 2,000 new flagged legs with gap ≤ −1.0 pp and z ≤ −2, same sign in NBA props and in NCAAB lines, **and** still present among legs that pass the 10-minute re-check | Gap inside ±0.5 pp after 20 new dates, or absent among re-checked legs |
| `RECHECK_FAIL` | Shadow. Outside NCAAB: 284 legs, −0.96 pp vs selection mid (SE 2.08) | CLA-187's rule: 20 new dates, 300 flagged non-NCAAB legs, 3 pp under selection mid with z ≥ 2 | Within 1 pp after 300 new legs |
| `ROSE_1C` | Shadow, weakened: −2.1 pp in-sample, +3.7 pp on the forward date | 20 new dates, 1,000 flagged legs, gap ≤ −1.5 pp with z ≤ −2 | Gap above −0.5 pp after 1,000 new legs |
| Protected haircut constant (6c) | On watch (§5.3) | Replace the constant with the walk-forward class offset when that offset beats the raw ask on Brier over 10 new dates with 300 or more protected floors under 96c | If protected floors under 96c stay within 1.5 pp of their ask over the same 10 dates, set the haircut to the ask-to-mid distance (about 1c) |
| `MODEL_BELOW_90`, `QUOTE_AGE_6H` | Null | No path | Remove from the feed after 10 more null dates |

Every promotion also needs the standing rules untouched: Protected Picks on, `*PROT` on every YES player prop, Dabble at 16 legs, a different player when a ceiling rung is capped.

---

## 11. What this means for each priority

| Priority | What the prototype gives | What it does not give |
|---|---|---|
| Protected star floors | A hard block on any Kalshi YES prop without `*PROT`; the 96c line for counting a protected floor as a 90%+ leg; evidence that the 6c haircut is two dates old and may not hold | A pre-game probability for protected floors from quotes: the tracker has none, so the only evidence is 433 placed legs on five dates |
| Right-tail breakouts | Nothing new. No right-tail YES leg qualifies as 90c+; they pass through as `BELOW_90` or `NO_PROB` with a mid when the quote is tight | Any breakout signal |
| Independent tail-total and spread boosters | NCAAB tail lines are the largest allowed class and are calibrated (6,104 legs, +0.24 pp). The ticket stage counts games and legs per game | NBA, NHL, NFL, NCAAF and MLB tail lines are not in the tracker, so they are unscored here |
| Dabble 16-leg accuracy | A calibrated probability for every tight-quoted leg from 60% to 98% (30,271 legs, +0.46 pp), and a hard check on 16 legs | Probabilities for Dabble lines that have no Kalshi twin |
| Combo multiplier efficiency | Predicted paid multiple and payout in dollars before the RFQ; `resid` after the fill; warnings at 300x and 31 legs backed by $248.74 and $276.87 of stakes with no return | A better price model. The curve is CLA-177's, unchanged |
| Pre-bet and post-mortem auditing | One verdict row per ticket with reasons, and graded fields for the post-mortem tables | A calibrated ticket win probability |

---

## 12. Limitations

1. **One month, three sports for quotes.** Leg results are Dec 3–26, 2026, for NBA props, NHL points and NCAAB lines. NFL, NCAAF and MLB appear only on placed tickets.
2. **One true forward date.** The flag thresholds were set on Dec 3–25. Dec 26 has 19 games; its rows cannot confirm or reject anything alone.
3. **No protected quotes.** Protected floors are scored on 433 placed legs over five dates, against the ask.
4. **The placed-leg offset was revised once after seeing test results** (§5.1). Either version differs from the raw ask by about 0.0001 in Brier; the ticket sums move by under 4% between the two.
5. **Tickets are observational.** Leg count, multiple, sport mix and timing were chosen together and changed over the month. Six winners cannot calibrate a win probability.
6. **Independence is assumed** in `p_win`, `exp_miss` and `p_le1_miss`. CLA-268 found same-game stacking costs price and not accuracy on rule-built tickets; real tickets with stacked same-player legs are a different population.
7. **Start times are scheduled times**, and an as-of quote is the last change the tracker wrote. A logger outage would leave a stale quote in a checkpoint row; `quote_age_min` exposes it, and that flag showed no stable effect.
8. **A leg sits in several checkpoints** in the horizon table. Errors are clustered by date for that reason.
9. **Experiments were scored on date folds inside one season**, not on the prior seasons the experiment file asked for. No earlier Kalshi quote history is on disk.
10. **The Python port has not run.** The jq stages are the reference. The fixtures and goldens exist so the port can be checked the first time Python is available.
11. **The papers were not re-read.**

---

## 13. Files

All under `research/claude_architect/reports/CLA-277_scripts/`:

- Inputs built here: `raw26.jsonl`, `asof26.jsonl` (Dec 26 as-of panel), `raw27.jsonl`, `decisions_bt.jsonl` (32,368), `decisions_2026-12-27.jsonl` (1,310), `ticket_inputs_replay.jsonl` (339), `ticket_inputs_2026-12-27.jsonl` (4), `exp_tests_{1,2,3}.jsonl`.
- Shadow outputs: `verdict_legs_bt.jsonl` (graded backtest rows), `shadow_verdict_legs_2026-12-27.jsonl`, `shadow_verdict_tickets_replay.jsonl`, `shadow_verdict_tickets_2026-12-27.jsonl`, `shadow_verdict_discovery.json`.
- Result tables: `res_leg_backtest.json`, `res_ticket_replay.json`.
- Programs, port, tests and README as listed in §9.

Reference inputs read: `research/discovery/2026-12-24_discovery.md`, `research/discovery/2026-12-24_experiments.json`, the CLA-187 report and scripts, and the extracts named in §2. No SQLite file was opened and no production file was edited.
