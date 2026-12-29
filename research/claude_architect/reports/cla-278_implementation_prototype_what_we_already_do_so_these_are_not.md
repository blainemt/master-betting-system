# CLA-278 — Implementation prototype: "What we ALREADY do (so these are NOT gaps)"

Claude Architect, Worker 8. Written 2026-12-27 (PT). Research, specification and prototype only: no bets, no RFQs, no database opened, no production file edited, nothing committed.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "What we ALREADY do (so these are NOT gaps)" (12 rows). Predecessor: CLA-188, the walk-forward validation of the same section.

---

## 1. Summary

CLA-188 found that two of the twelve "already covered" rows are not what the live path does when it prices a 90%+ leg: the sportsbook anchor uses the proportional devig (the method that scored worst), and every tail-total anchor is a normal curve with one SD per sport. This brief turns that finding into a working shadow feed and tests it on real legs.

**What was built** (all in `research/claude_architect/reports/CLA-278_scripts/`):

| Stage | Input | Output (one JSON row each) | Read by |
|---|---|---|---|
| 1. Leg anchor | One candidate leg: quote, `cal_p`, optional sportsbook pairs | `leg_p` (the probability to carry), its source, three devig values, audit differences under both devigs, standing-rule verdict | Parlay builder, Dabble builder, pre-bet audit |
| 2. Tail anchor | One game: sport, main total, price of the over | Per rung: live normal probability, candidate count-shape probability, the lower of the two, verdict | Booster builder, pre-bet audit |
| 3. Slip of 16 | Exactly 16 stage-1 rows | Probability all 16 hit, expected hits, chance of at most one or two misses, weakest legs; refuses any other leg count | Dabble 16-leg builder |

The three stages ran here as inline `jq` programs on files on disk. A Python port and unit tests sit beside them; **the Python has not been executed** (this runner refuses `python3`). Section 9 says exactly what ran.

**What the tests show** (hit rate minus claimed probability, in percentage points; SE clustered by slate date):

| Test | Sample | Result |
|---|---|---|
| Parity with CLA-188 | 11,428 tight Kalshi legs asked 0.90+, 22 dates | Stage-1 arithmetic reproduces CLA-188 to four decimals: ask −0.83, power −0.35, mid +0.28, proportional +1.21 |
| Protected YES floors (`*PROT`) | 652 real `*PROT` YES legs, Dec 21–26 | Below 96c the ask over-states by 6.0 pp (473 of 575). Stage-1 `leg_p` is within 0.1 pp in both price bands. At 96c+ 77 of 77 hit. The 6c constant was fit on these legs by CLA-269, so this is a consistency check, not new evidence |
| Sharp anchor on real Kalshi NCAAB spread legs | 2,537 legs asked 0.90+, 19 dates | Power beats proportional on paired Brier (−0.00064, SE 0.00014). Both lose to the Kalshi mid (+0.00077 and +0.00141). On legs the anchor itself rates 90%+, proportional over-states by 1.11 pp (SE 0.37), power by 0.79 |
| Audit 7 pp disagreement block, replayed | Same 2,537 spread legs | The block removes 27% of legs; removed legs hit 94.8%, kept legs 95.4%. Switching devig changes the verdict on 112 legs (4.4%) with no difference in hit rate |
| NHL tail ladder | 150 games with a market total (139 walk-forward, 11 on the Dec 26 forward slate) | NO-Over ceilings rated 90%+: live normal 90.3% hit against 95.1% claimed (−4.77, SE 1.36). Shifted league ladder 91.3% against 94.1% (−2.78, SE 1.45); paired Brier better than live by 0.0015 (SE 0.0006). Better, still over-confident |
| 16-leg slips, one leg per player | 17 slates of NBA and NHL props | Product of mids predicted 9.9 clean slips; 8 were clean. Product of asks predicted 11.6. With NCAAB included (20 slates), ranking by `cal_p` picks 5 fewer winning legs than ranking by the mid (309 against 314 of 320) and its own product predicts 15.6 clean slips against 11 realised |

**Verdict.**

1. The probability to carry for any leg with a two-sided Kalshi quote 5c wide or tighter is the mid. This is the additive devig and, for two outcomes, also the Shin devig. Stage 1 implements it as `leg_p`. **Promote stage 1 to shadow now**; promotion criteria are in section 10.
2. For a `*PROT` YES floor below 96c, `leg_p` is the lower of the mid and the ask minus 6c. `*PROT` stays mandatory on every YES player prop: a YES prop quoted on a standard series gets the verdict `REPRICE_ON_PROT` and no usable probability.
3. For a leg with no Kalshi quote (a Dabble leg), `leg_p` is the power devig of the sportsbook pair, taken as the median across books. The proportional value is still written so the audit can compare.
4. NHL tail totals: carry the lower of the live normal and the shifted ladder, and count a NO-Over ceiling as a 90%+ leg only from 0.93. Neither NHL engine is calibrated on 150 games. **Keep in shadow; do not promote.**
5. MLB tail totals: the count-shape engine from CLA-188 is wired in and unit-tested on reference values. There is no MLB slate until late March 2027.
6. The other ten rows of the audit table stay as CLA-188 left them: studied, no lever for leg accuracy. The prototype adds nothing for them and says so in the coverage table (section 3).

Three limits on these verdicts. The Kalshi panel has 22 slate dates in December 2026 and no NFL, NCAAF or MLB legs with a bid. The NHL sample is 150 games in a stretch with twice the usual share of 11-goal games. The 16-leg replay uses Kalshi legs as a stand-in for Dabble legs.

---

## 2. Scope, data and conventions

**Reading of the topic.** The heading is a table of twelve external ideas the audit says we already cover. CLA-188 scored each row. This brief is the implementation prototype: code that computes, for every candidate leg, the quantities that rows 1 (devig), 4 (tail shape), 11 (side bias) and 12 (risk checks) bear on, and writes them where the builders and the audit can read them. Rows with no measurable effect on leg accuracy get a line in the coverage table and no code.

**Tools.** `python3`, DuckDB and `jq -f` are refused in this runner. Every number below comes from single-line `jq` programs pasted inline. A helper session saved the programs as `.jq` files, built fixtures by running them, and wrote the Python port against those fixtures.

**Data read** (JSONL and JSON only; no database, no parquet):

| Source | Rows | Used for |
|---|---|---|
| `CLA-174_scripts/panel_ft.jsonl` + `panel_dec26.jsonl` | 32,368 graded Kalshi legs, Dec 3–26, own-side bid and ask, production `cal_p` | Parity, flag test, slip replays |
| `CLA-261_scripts/replay_in_prot.jsonl` | 817 rows, 652 unique pre-tip `*PROT` YES legs asked 0.80+, Dec 21–26 (NBA 584, NFL 68) | Protected-floor replay |
| `CLA-090_scripts/legs_fl.jsonl` joined to `CLA-044_scripts/analysis_2027.jsonl` | 10,565 Kalshi NCAAB spread and total legs with the DraftKings closing moneyline, total and prices | Sharp-anchor and audit replay |
| `CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | 3,935 NHL finals 2023-24 to 2025-26; 600 of 2026-27 to Dec 22 | NHL ladder tables |
| `CLA-113_scripts/games_nhl.jsonl` | 139 NHL games Nov 27–Dec 21 with an effective closing total | NHL walk-forward |
| `data/raw/nhl_v2/espn/2026-12-26.json`, `2026-12-27.json`; `data/raw/grading/espn_nhl_*.json` | 11 + 7 games with a DraftKings total; finals for Dec 26 | NHL forward slate; today's shadow rows |
| `CLA-273_scripts/in_trk_2026-12-27.jsonl` | 1,310 Kalshi legs on today's slate (NBA 1,201, NHL 109), last quote 06:08–09:05 PT | Today's shadow output |

**Conventions.**

- **Gap** = realised hit rate minus mean claimed probability, in percentage points. Negative means over-confident.
- **SE** is clustered by slate date unless a binomial SE is stated.
- **Tight** = own-side ask minus bid of 5c or less, with a bid above zero.
- **Mid** = (ask + bid) / 2 on the leg's own side.
- **Paired Brier** differences are on one common leg set; negative favours the first-named method.
- Every quote is the last one stamped before the game started. Fixed rules (the mid, the devig formulas, the live normal curve) have no fitted parameter. Fitted quantities are named where they occur, with the dates they were fit on.
- Only NBA, NFL, NHL, NCAAB, NCAAF and MLB appear. Any other sport gets the verdict `BLOCK`.
- Shadow rows carry `stake_usd: null`. Dollar figures in the text are worked examples.

---

## 3. Coverage: the twelve rows and what the prototype does with each

Study status is the queue status on Dec 27 (re-checked at 09:59 PT). A `launched` status means a run was started, not that a result exists.

| # | Audit row | Evidence for 90%+ legs | In the live path? | Prototype |
|---|---|---|---|---|
| 1 | Shin / power / additive devig | CLA-188: mid +0.28 pp, proportional +1.21 pp on 11,428 legs. XRES-001 still `launched` | No. Live code uses proportional (`prewarm_pool.py:622–624`, `prebet_audit.py:534`) | Stage 1 computes proportional, power and additive; `leg_p` is the mid, or the power devig when there is no quote |
| 2 | Sharp / fresh-book consensus weighting | CLA-191: the best weight on recently moved books nets to zero walk-forward | Median-style consensus | Stage 1 takes the median across book pairs. No weighting |
| 3 | Steam / stale-quote detection | Four NO EDGE studies; CLA-113: a move passes through to tail legs one for one | Re-priced at the last quote | Stage 1 records `quote_ts`; no steam feature |
| 4 | NB2 / ZIP tail distributions | CLA-188: live normal −2.55 pp on MLB ceilings, −4.3 pp on NHL. GH-015, GH-016, FBQ-408 `launched` | No. Normal curve, one SD per sport (`prewarm_pool.py:863, 893–897`) | Stage 2: MLB negative binomial, NHL shifted league ladder, lower of live and candidate |
| 5 | Copulas / game script | CLA-104, CLA-087: no lever beyond one leg per game | One leg per game on Kalshi tickets | Stage 3 lists games holding two or more legs; its hit distribution assumes independence and section 5.6 checks that against results |
| 6 | Possession / Monte Carlo simulators | FBQ-367 NO EDGE; FBQ-421 `launched` | No | None |
| 7 | Kalman / state-space | FBQ-305 `launched`, FBQ-368 `held`; CLA-188: recovers 8% of the Brier gap to the mid | No | None. Usable as a drift monitor only |
| 8 | Matchup, minutes, usage | NO EDGE ×4; later CLA nulls | In the model | None |
| 9 | NHL goalie, xG | NO EDGE ×2; CLA-110, CLA-120 | In the model | None |
| 10 | Maker vs taker, fees | Execution, not leg accuracy. ESS-001 `launched` | Taker | None |
| 11 | Kalshi longshot NO | CLA-188, CLA-195: no NO-over-YES gap at 90c+ | No tilt | Stage 1 applies one rule to both sides. No side offset |
| 12 | Risk engine | Staking and gating | `prebet_audit.py` 7 pp disagreement block (`:66, 1142`) | Stage 1 writes the audit difference under both devigs and whether the block verdict flips |

Rows 1, 4, 11 and 12 are implemented. Rows 2, 3 and 5 are represented by a field. Rows 6 to 10 have no code because no test has shown they move leg accuracy.

Line numbers refer to `prewarm_pool.py` (1,290 lines, modified Dec 26 20:42 PT) and `prebet_audit.py` (1,567 lines, modified Dec 26 17:47 PT), unchanged since CLA-188 read them.

---

## 4. Feature definitions and thresholds

### 4.1 Stage 1 — leg anchor

Input row: `leg`, `ticker`, `side`, `sport` (derived from the ticker series when missing), `market`, `ask`, `bid`, `cal_p`, `tip`, `lt` (quote time), `game`, `player`; optional `books` (list of `[q_leg, q_opp]` raw implied prices, one pair per book, all stamped before selection), `venue`, `is_player_prop`, `result`.

| Field | Definition |
|---|---|
| `leg_class` | `PROT_YES_FLOOR` (YES player prop, series contains `PROT`); `YES_PROP_STD_TWIN` (YES player prop, standard series); `NO_CEILING` (NO player prop); `TAIL_TOTAL`, `ALT_SPREAD`, `MONEYLINE` by series; else `OTHER` |
| `width_c` | `round(100 × (ask − bid))` |
| `quote_ok` | `bid > 0` and `ask < 1` and `width_c <= 5` |
| `p_mid` | `(ask + bid) / 2` when `quote_ok`, else null |
| `q_prop`, `q_power` | Proportional and power devig of the Kalshi quote itself, with `q1 = ask`, `q2 = 1 − bid` (diagnostic) |
| `sharp_p_prop` | Median over books of `q_leg / (q_leg + q_opp)`. This is what live code computes |
| `sharp_p_power` | Median over books of `q_leg^k`, with `k` solving `q_leg^k + q_opp^k = 1` by 40 bisection steps on [1, 6]; equals `q_leg` when the pair sums to 1 or less |
| `sharp_p_add` | Median over books of `q_leg − (q_leg + q_opp − 1) / 2`. Equal to the Shin value for two outcomes |
| `fav_side` | Median `q_leg >= 0.85` |
| `audit_diff_live`, `audit_diff_cand` | `cal_p − sharp_p_prop`, `cal_p − sharp_p_power` |
| `audit_block_live`, `audit_block_cand` | Absolute difference above 0.07 |
| `leg_p`, `leg_p_src` | First rule that applies: (a) `PROT_YES_FLOOR` with `ask < 0.96`: the lower of `p_mid` (or `ask − 0.01` when there is no bid) and `ask − 0.06`, source `prot_haircut_6c`; (b) `p_mid`, source `kalshi_mid`; (c) `PROT_YES_FLOOR` with no bid and `ask >= 0.96`: `ask − 0.01`, source `prot_ask_minus_1c`; (d) `sharp_p_power`, source `sharp_power`; (e) null, source `none` |
| `p90` | `leg_p >= 0.90` |
| `flags` | `NON_CORE_SPORT`, `YES_PROP_NEEDS_PROT`, `NO_BID`, `WIDE_QUOTE`, `CAL_ABOVE_MID_3PP` (`cal_p − p_mid > 0.03`), `PROT_BELOW_96C`, `SHARP_PROP_LOW_ON_FAV` (`fav_side` and power minus proportional of 1 pp or more), `AUDIT_BLOCK_FLIPS` |
| `verdict` | `BLOCK` (non-core sport); `REPRICE_ON_PROT` (YES prop on a standard series: fetch the `*PROT` quote and run stage 1 again); `NO_ANCHOR` (no usable probability); `WATCH` (`*PROT` floor below 96c); else `OK` |

### 4.2 Stage 2 — tail anchor

Input row: `sport`, `game`, `slate_date`, `matchup`, `main_total`, `p_over_main` (proportional no-vig probability of the over at the main line; 0.5 when missing), optional `rungs_no`, `rungs_yes` (integers `K`; the market is Over `K + 0.5`).

| Quantity | Definition |
|---|---|
| `mu_live` | `main_total − SD × Φ⁻¹(1 − p_over_main)`, with SD from the live table: NBA 18, NCAAB 16, NFL 13.5, NCAAF 16, NHL 2.2, MLB 4.3 |
| `p_tail_live` | NO Over `K + 0.5`: `Φ((K + 0.5 − mu_live) / SD)`; YES Over `K + 0.5`: one minus that. This is `normal_tail_under` as live code runs it |
| `mu_cand` | NHL: `main_total + (p_over_main − 0.5) / 0.16`. MLB: `main_total + (p_over_main − 0.5) / 0.095 + 0.44`. Other sports: `mu_live` |
| `p_tail_cand`, NHL | `P(total <= K) = F(K − (mu_cand − 6.186531))`, where `F` is the cumulative share of 3,935 finals from 2023-24 to 2025-26, interpolated linearly between integers. Table `F(0…16)`: 0, 0.013215, 0.029225, 0.133164, 0.216264, 0.438882, 0.550699, 0.751461, 0.824651, 0.926302, 0.953240, 0.985769, 0.993393, 0.998729, 0.998983, 0.999746, 0.999746 |
| `p_tail_cand`, MLB | Negative binomial with mean `mu_cand` and dispersion 0.127 (variance = mean + 0.127 × mean²); parameters fit on 2021–2024 by CLA-188 |
| `p_tail_cand`, other sports | Equal to `p_tail_live` (CLA-188 found the normal curve adequate for NBA and NCAAB; NFL and NCAAF floors are safer than it claims) |
| `p_tail_use` | The lower of `p_tail_live` and `p_tail_cand` |
| `tail_gap_pp` | `100 × (p_tail_live − p_tail_cand)` |
| `admit_min` | 0.93 for an NHL NO-Over ceiling, 0.90 otherwise |
| `verdict` | `OK` when `p_tail_use >= admit_min`; `WATCH` when it is 0.90 or more but below `admit_min`; else `BELOW_90`; `BLOCK` for a non-core sport |
| Default rungs | NHL: NO Over 7.5, 8.5, 9.5, 10.5 and YES Over 2.5, 3.5. MLB: NO Over `floor(main) + 3.5 … + 8.5`, YES Over `floor(main) − 5.5 … − 2.5`. Others: the rungs at nominal 0.90, 0.95, 0.98 under the live curve |

### 4.3 Stage 3 — slip of 16

Input: an array of stage-1 rows. Output: `n_legs`; `ok` (true only with exactly 16 legs, every verdict `OK`, every `leg_p` present, no duplicate leg, all core sports); `reasons`; `p_all` (product of `leg_p`); `p_all_at_ask`, `p_all_at_cal_p` (for comparison); `exp_hits`; `p_miss_le1`, `p_miss_le2` (from the exact distribution of the number of hits under independence); `min_leg_p`; the three weakest legs; games holding two or more legs.

### 4.4 Thresholds and where each comes from

| Rule | Value | Source |
|---|---|---|
| Quote usable as a probability | `bid > 0`, width 5c or less | CLA-125; CLA-188 width table |
| Leg probability with a usable quote | Mid | CLA-103, CLA-188, CLA-265; sections 5.1 and 5.6 here |
| `*PROT` YES floor below 96c | Lower of mid and ask − 6c | CLA-269 (expanding haircut 5.3c to 6.4c); section 5.3 |
| `*PROT` YES floor counted as safe | Ask 96c or higher | CLA-210; 77 of 77 in section 5.3 |
| Sportsbook pair, no Kalshi quote | Power devig, median across books | CLA-188 section 4.3; section 5.4 here |
| Audit disagreement cap | 0.07, unchanged; both devigs logged | `prebet_audit.py:66` |
| Model-above-market flag | `cal_p − p_mid > 0.03`; information only | Section 5.2 |
| NHL NO-Over ceiling counted as 90%+ | `p_tail_use >= 0.93` | Section 5.5 (set after seeing the 150 games) |
| MLB tail leg counted as 90%+ | `p_tail_use >= 0.90`; CLA-188 asks 0.965 for a 95% floor | CLA-188 section 7.1 |
| Slip size | Exactly 16; anything else is refused | Standing rule |
| Exposure cap reached on a ceiling rung | Switch to a different player; never step to a tighter rung | Standing rule; stage 1 scores rungs independently and never suggests one |

---

## 5. Tests

### 5.1 Parity with CLA-188

Stage-1 arithmetic recomputed from the raw panel (not from CLA-188's stored columns), tight legs asked 0.90 to 0.99:

| n | Dates | Hit | Ask gap | Power gap | Mid gap | Proportional gap |
|---|---|---|---|---|---|---|
| 11,428 | 22 | 93.39% | −0.8337 (0.2108) | −0.3505 (0.2050) | +0.2751 (0.1966) | +1.2055 (0.1911) |

Every value equals CLA-188's check C2. The stage-2 NHL ladder agrees with the walk-forward build of section 5.5 to 7.5e-7 on 108 rung rows (the table is stored to six decimals).

### 5.2 Does "model above the market" mark weak legs?

Tight legs with mid 0.90 or higher, split by `cal_p − mid`:

| Class | Cell | n | Dates | Hit | Mean mid | Mean `cal_p` | Gap vs mid (SE) | Gap vs `cal_p` (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA and NHL props | Within 3 pp | 4,222 | 19 | 93.30% | 93.08% | 93.58% | +0.22 (0.40) | −0.28 (0.40) |
| NBA and NHL props | Above or below by 3 pp | 0 | — | — | — | — | — | — |
| NCAAB lines | `cal_p` above by 3 pp+ | 723 | 19 | 94.05% | 92.61% | 98.06% | +1.44 (0.93) | −4.01 (0.91) |
| NCAAB lines | Within 3 pp | 2,999 | 20 | 94.66% | 94.76% | 94.86% | −0.10 (0.62) | −0.20 (0.61) |
| NCAAB lines | `cal_p` below by 3 pp+ | 1,868 | 20 | 94.75% | 94.25% | 85.16% | +0.50 (0.46) | +9.59 (0.49) |

- For NBA and NHL props the production `cal_p` is never more than 3 pp from the mid at this level. It is tied to the price upstream (the trap CLA-090 recorded), so the flag cannot fire there and `cal_p` is not independent evidence.
- On NCAAB lines the mid is right in both directions and the model is wrong: 4.0 pp too high where it sits above the market, 9.6 pp too low where it sits below.
- Flagged legs do not under-hit their mid (+1.44 pp). `CAL_ABOVE_MID_3PP` is therefore not a veto. It tells the builder that `cal_p` must not be used for that leg, which `leg_p` already ensures.

### 5.3 Protected YES floors (`*PROT`)

All 652 unique pre-tip `*PROT` YES legs asked 0.80+ on disk (Dec 21–26; one row per ticker, first pre-tip quote; 648 have no bid), run through stage 1:

| Ask band | n | Dates | Hits | Hit rate | Mean ask | Mean `leg_p` | Ask gap (SE) | `leg_p` gap (SE) | Brier ask | Brier `leg_p` | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 96c+ | 77 | 4 | 77 | 100% | 97.36% | 96.34% | +2.64 (0.21) | +3.66 (0.22) | 0.0008 | 0.0015 | `OK` |
| 90–95c | 254 | 5 | 219 | 86.22% | 92.31% | 86.31% | −6.09 (0.68) | −0.09 (0.68) | 0.1230 | 0.1193 | `WATCH` |
| 80–89c | 321 | 6 | 254 | 79.13% | 85.09% | 79.09% | −5.96 (1.07) | +0.04 (1.07) | 0.1673 | 0.1638 | `WATCH` |
| All | 652 | 6 | 550 | 84.36% | 89.35% | 83.94% | −5.00 (0.46) | +0.42 (0.43) | 0.1304 | 0.1273 | |

- A `*PROT` YES floor asked at 90–95c is an 86% leg, not a 92% leg. Sixteen such legs would clear together 9% of the time, not 28%.
- The 6c constant is CLA-269's estimate from these same six dates (its walk-forward path ran 5.3c to 6.4c). The near-zero `leg_p` gap is therefore a check that stage 1 applies it correctly. It is not out-of-sample support.
- At 96c+ all 77 legs hit. With 77 legs the lower 95% bound on the hit rate is about 95%, so "safe" is supported and "certain" is not.
- A `WATCH` leg is not blocked. `*PROT` and Protected Picks stay on; the verdict tells the builder the leg costs more of the miss budget than its ask suggests.

### 5.4 The sharp anchor on real Kalshi NCAAB line legs, and the audit block replayed

CLA-188 scored the live margin and total formulas on rungs it constructed. Here they are scored on legs Kalshi listed. Each leg's sharp number is rebuilt as live code would: `normal_margin_cover` (SD 11) from the devigged DraftKings closing moneyline for spreads, `normal_tail_under` (SD 16) from the devigged closing total price for totals, under each devig. Team side comes from the ticker; the 1.15% of spread legs whose rebuilt result disagrees with the graded result are dropped.

**Caution on timing.** The DraftKings close is on average about 48 minutes later than the Kalshi quote (CLA-195). The book anchor therefore has newer information than the mid it is compared with.

Legs asked 0.90+ (all quotes in this panel are tight):

| Market | n | Dates | Hit | Mid gap | Sharp, proportional | Sharp, additive | Sharp, power | `cal_p` gap |
|---|---|---|---|---|---|---|---|---|
| Spread | 2,537 | 19 | 95.27% | +0.42 (0.39) | −0.05 (0.38) | −0.20 (0.38) | −0.28 (0.38) | +3.54 (0.35) |
| Total | 2,309 | 19 | 91.77% | −0.44 (0.59) | −0.65 (0.58) | −0.65 (0.58) | −0.65 (0.58) | +1.04 (0.59) |

Paired Brier on the same legs:

| Market | Proportional − mid | Power − mid | Power − proportional |
|---|---|---|---|
| Spread | +0.00141 (0.00032) | +0.00077 (0.00024) | **−0.00064 (0.00014)** |
| Total | −0.00004 (0.00020) | −0.00003 (0.00020) | +0.00001 (0.00000) |

Legs the anchor itself rates 0.90+:

| Market | Anchor | n | Hit | Claimed | Anchor gap (SE) | Mid gap on the same legs |
|---|---|---|---|---|---|---|
| Spread | Proportional (live) | 2,519 | 94.76% | 95.87% | **−1.11 (0.37)** | +0.47 (0.36) |
| Spread | Power | 2,522 | 95.04% | 95.83% | −0.79 (0.37) | +0.42 (0.37) |
| Total | Either | 1,876 | 92.91% | 93.31% | −0.40 (0.84) | +0.13 (0.86) |

- On spreads the power devig is the better anchor (z = −4.6 on paired Brier), and the live proportional anchor over-states the legs it rates 90%+ by 1.1 pp (z = −3.0). The direction matches CLA-188; the size is about a third of its constructed-rung result.
- Neither book anchor beats the Kalshi mid on spreads, even with newer information. The mid stays the probability; the sharp number is a cross-check.
- On totals the devig does not matter (both sides are priced near even) and the live normal curve is calibrated, as CLA-188 found.

**Audit replay.** The pre-bet audit blocks a leg when `abs(cal_p − sharp)` exceeds 7 pp. Legs asked 0.90+:

| Market | Live block | Candidate block | n | Hit | Mean mid | Mean `cal_p` |
|---|---|---|---|---|---|---|
| Spread | no | no | 1,814 | 95.48% | 95.19% | 95.16% |
| Spread | no | yes | 44 | 93.18% | 93.86% | 86.39% |
| Spread | yes | no | 68 | 94.12% | 93.67% | 92.00% |
| Spread | yes | yes | 611 | 94.93% | 94.04% | 81.90% |
| Total | no | no | 1,804 | 92.41% | 92.42% | 92.23% |
| Total | yes | yes | 505 | 89.50% | 91.45% | 85.40% |

- Spreads: the live block removes 679 of 2,537 legs (27%). Those hit 94.8% (644 of 679); the 1,858 it keeps hit 95.4%. The difference of 0.6 pp has a binomial SE of 1.0 pp. The block fires because `cal_p` sits 12 pp below the sharp number and the mid, and the legs then hit at the mid. On this market the block removes legs for the model's error, not for leg risk.
- Totals: the 505 blocked legs hit 89.5%, which is 2.9 pp below the kept legs and 1.95 pp below their own mid (binomial SE 1.2 pp). That is weak evidence that the block carries information on totals.
- Switching the devig flips the verdict on 112 spread legs (4.4%) and no total leg. The 44 newly blocked legs hit 93.2% and the 68 released legs 94.1%. The switch neither helps nor harms the audit, which answers CLA-188's promotion criterion 5 for this sport.

NCAAB is blocked on Kalshi tickets. These legs are the only readable sample with both a sportsbook pair and a Kalshi quote; the result bears on any Dabble or future leg ranked on the sharp anchor.

### 5.5 NHL tail ladder

**Engines.** For a game with effective market total `tc` (line plus price adjustment), the probability that the final total is `K` or less:

| Engine | Definition | Uses |
|---|---|---|
| Live normal | `Φ((K + 0.5 − tc) / 2.2)` | Nothing fitted |
| League table | Share of prior-season finals at or below `K` | 2023-24 to 2025-26 |
| Shifted ladder (stage 2) | The league table shifted by `tc − 6.19`, interpolated | 2023-24 to 2025-26 |
| Pooled ladder | Same, table from prior seasons plus 2026-27 games before the slate date | Strictly earlier games |
| Season ladder | Same, table from 2026-27 games before the slate date (399 to 600 games) | Strictly earlier games |
| Residual ladder | Share of earlier market-total games with `final − tc <= K − tc`; needs 50 earlier games | Strictly earlier games |

Legs per game: NO Over 7.5, 8.5, 9.5, 10.5 and YES Over 2.5, 3.5. Sample: 139 games Nov 27–Dec 21 plus the 11 games of Dec 26, whose finals were not in any earlier extract. 150 games, 20 dates, 900 legs.

Each engine on the legs it rates 0.90+:

| Tail | Engine | Legs | Hit | Claimed | Gap (SE) |
|---|---|---|---|---|---|
| NO ceilings | Live normal | 299 | 90.30% | 95.07% | **−4.77 (1.36)** |
| | Shifted ladder | 253 | 91.30% | 94.08% | −2.78 (1.45) |
| | Pooled ladder | 253 | 91.30% | 94.10% | −2.80 (1.45) |
| | Season ladder | 283 | 91.52% | 93.84% | −2.32 (1.27) |
| | Residual ladder | 79 | 91.14% | 91.56% | −0.42 (2.26) |
| YES floors | Live normal | 224 | 93.30% | 94.11% | −0.81 (1.60) |
| | Shifted ladder | 186 | 95.16% | 95.24% | −0.08 (1.72) |
| | Season ladder | 195 | 94.87% | 94.58% | +0.29 (1.72) |
| | Residual ladder | 142 | 94.37% | 96.20% | −1.83 (2.31) |

Common leg set (any leg the live normal or the shifted ladder rates 0.85+):

| Tail | n | Hit | Normal gap | Shifted gap | Season gap | Shifted − normal, Brier | Season − normal, Brier | Season − shifted, Brier |
|---|---|---|---|---|---|---|---|---|
| NO ceilings | 352 | 89.20% | −4.84 (1.53) | −2.91 (1.54) | −3.35 (1.51) | **−0.00150 (0.00063)** | −0.00135 (0.00051) | +0.00015 (0.00021) |
| YES floors | 268 | 92.16% | −1.05 (1.56) | −0.77 (1.57) | −0.69 (1.57) | −0.00059 (0.00043) | −0.00020 (0.00026) | +0.00039 (0.00026) |

By rung, all 150 games:

| Rung | Realised | Live normal | Shifted ladder | Season ladder |
|---|---|---|---|---|
| NO Over 7.5 | 71.33% | 71.28% | 72.34% | 72.41% |
| NO Over 8.5 | 80.67% | 84.38% | 82.37% | 82.70% |
| NO Over 9.5 | 89.33% | 92.77% | 91.09% | 91.93% |
| NO Over 10.5 | 92.00% | 97.18% | 95.23% | 95.02% |
| YES Over 2.5 | 96.00% | 95.35% | 96.09% | 95.56% |
| YES Over 3.5 | 86.00% | 89.10% | 87.58% | 88.23% |

Dec 26 forward slate alone (11 games; finals 5, 7, 6, 5, 10, 4, 5, 10, 3, 4, 7):

| Tail | Engine | Legs rated 0.90+ | Hits | Expected hits |
|---|---|---|---|---|
| NO ceilings | Live normal | 22 | 20 | 20.9 |
| NO ceilings | Shifted ladder | 20 | 19 | 18.7 |
| YES floors | Live normal | 15 | 14 | 14.2 |
| YES floors | Shifted ladder | 13 | 13 | 12.4 |

Reading:

- The live normal curve over-states NHL NO-Over ceilings by 4.8 pp (z = −3.5). It puts NO Over 10.5 at 97.2%; those legs hit 92.0%.
- The shifted ladder is better on paired Brier (z = −2.4) and closer at every ceiling rung, but it is still 2.8 pp over-confident (z = −1.9). Adding this season's games does not change that (season minus shifted: +0.00015, SE 0.00021).
- The shortfall is in the far tail. Twelve of the 150 games reached 11 goals (8.0%) against 4.7% in the three prior seasons and 5.0% in this season's first 461 games. Under the prior rate the chance of 12 or more is about 4%. This may be a hot stretch or a real change; 150 games cannot tell.
- The residual ladder learns from the market-total games themselves and is the only engine near zero on the later games (+0.09 pp on 209 legs, where the normal curve is −6.9 and the season ladder −5.2). It rests on 79 rated legs and cannot be relied on yet.
- The step from 139 to 150 games moved no conclusion. The first build on 139 games gave normal −4.82 (1.46), shifted −3.13 (1.54), and an unshifted league table −3.33 (1.73).

Consequence for stage 2: use the lower of the two engines and admit an NHL NO-Over ceiling as a 90%+ leg only from 0.93. That margin was chosen after seeing these 150 games, so it is a holding rule, not a tested one. In this sample it admits NO Over 10.5 in most games and NO Over 9.5 only when the main line is 5.5; those rungs hit 92% here.

### 5.6 Sixteen-leg slips

Dabble slips are always exactly 16 legs. No graded Dabble slate after Dec 11 is on disk, so this replay uses tight Kalshi legs with mid 0.90+ as a stand-in: on each slate date, sort by the ranking probability, take one leg per player and at most four per game, stop at 16. Dates that cannot supply 16 are skipped. No parameter is fitted.

For each slip the predicted number of clean slips is the sum over slips of the product of the 16 probabilities.

| Universe | Rank by | Slips | Leg hits | Clean | At most 1 miss | Predicted clean: mids | Predicted clean: asks | Predicted clean: `cal_p` | Predicted at most 1 miss: mids |
|---|---|---|---|---|---|---|---|---|---|
| NBA + NHL props | Mid | 17 | 262 of 272 (96.3%) | 8 | 16 | 9.9 | 11.6 | 10.5 | 15.2 |
| NBA + NHL props | Ask | 17 | 261 (96.0%) | 10 | 14 | 9.6 | 11.8 | 10.6 | 15.1 |
| NBA + NHL props | `cal_p` | 17 | 262 (96.3%) | 8 | 16 | 9.7 | 11.8 | 10.7 | 15.1 |
| NBA + NHL props, NO side only | Mid | 17 | 262 (96.3%) | 9 | 15 | 9.7 | 11.4 | 10.4 | 15.1 |
| All, with NCAAB lines | Mid | 20 | 314 of 320 (98.1%) | 14 | 20 | 14.4 | 16.4 | 10.3 | 19.2 |
| All, with NCAAB lines | `cal_p` | 20 | 309 (96.6%) | 11 | 18 | 9.4 | 11.8 | 15.6 | 16.5 |

A stricter variant (one leg per game, legs asked 0.80+, 19 dates with 16 games):

| Rank by | Leg hits of 304 | Own claimed rate | Clean of 19 | Predicted clean, own probability | Predicted clean, mids |
|---|---|---|---|---|---|
| Ask | 299 (98.4%) | 98.8% | 14 | 15.8 | 12.8 |
| Mid | 297 (97.7%) | 97.9% | 12 | 13.6 | 13.6 |
| Power devig of the quote | 297 (97.7%) | 98.6% | 12 | 15.2 | 13.6 |
| Proportional devig of the quote | 298 (98.0%) | 97.1% | 13 | 12.0 | 13.6 |
| `cal_p` | 292 (96.1%) | 98.4% | 10 | 14.8 | 7.8 |
| Lower of `cal_p` and mid | 298 (98.0%) | 97.4% | 13 | 12.6 | 13.0 |

- **Which legs.** Any ranking built from the quote picks legs that hit within one or two of each other (297 to 299 of 304). Ranking by `cal_p` picks 5 to 7 fewer winners once NCAAB is in the pool, and its picks have a mean mid of 94.5% against a claim of 98.4%.
- **What to claim.** The product of mids predicts clean slips within about one SE of the result in every row (9.9 against 8, 9.6 against 10, 14.4 against 14, 13.6 against 12; the SE of a clean count over 17 to 20 slips is about 2). The product of asks is high by 2 to 4 slips in the prop rows. The product of `cal_p` is high by 4.6 slips where `cal_p` did the picking.
- **Same-game legs.** With up to four legs per game the independence assumption could fail. Predicted and realised counts of slips with at most one miss agree (15.2 against 16; 19.2 against 20), so no correction is supported at this sample size.
- These are 17 to 20 slips. The slip-level results agree in direction with the leg-level results of section 5.1, which is where the statistical weight is.

In dollars: 100 slips of the "mid" prop row at $10 each is $1,000 staked. The mids predict 58 clean slips, the asks 68, and 47 were clean pro rata (8 of 17). A builder that books the ask as the probability expects about $100 more stake to come back as winners per $1,000 than the mid supports.

---

## 6. Today's shadow output (Dec 27, ungraded)

**Stage 1** on 1,310 Kalshi legs (quotes 06:08–09:05 PT, 19 games) → `shadow_leg_anchor_2026-12-27.jsonl`:

| Verdict | Legs | Note |
|---|---|---|
| `OK` | 860 | All NO ceilings with a tight quote |
| `REPRICE_ON_PROT` | 449 | Every YES prop in the file is on a standard series; the `*PROT` twin must be quoted and re-scored |
| `NO_ANCHOR` | 1 | Quote wider than 5c |

203 `OK` legs have `leg_p` of 0.90 or more (NBA 179, NHL 24). On those the ask is 0.95 pp above `leg_p` and `cal_p` is 0.55 pp above it. Flags: `YES_PROP_NEEDS_PROT` 449, `CAL_ABOVE_MID_3PP` 30, `WIDE_QUOTE` 2.

**Stage 2** on the seven NHL games with a DraftKings total → rows for Dec 27 in `shadow_tail_anchor_nhl_dec26_27.jsonl`. Of 28 NO-Over rungs, 10 are `OK`, 3 `WATCH`, 15 below 90%. Of 14 YES-Over rungs, 8 are `OK`.

| Game | Main | Rung | Live normal | Ladder | `p_tail_use` | Verdict |
|---|---|---|---|---|---|---|
| PHI@CHI | 5.5 | NO Over 9.5 | 0.956 | 0.938 | 0.938 | `OK` |
| PHI@CHI | 5.5 | NO Over 10.5 | 0.985 | 0.967 | 0.967 | `OK` |
| DAL@MTL | 5.5 | NO Over 8.5 | 0.924 | 0.911 | 0.911 | `WATCH` |
| DAL@MTL | 5.5 | NO Over 9.5 | 0.970 | 0.949 | 0.949 | `OK` |
| DAL@MTL | 5.5 | NO Over 10.5 | 0.990 | 0.981 | 0.981 | `OK` |
| OTT@NYI | 5.5 | NO Over 9.5 | 0.959 | 0.939 | 0.939 | `OK` |
| OTT@NYI | 5.5 | NO Over 10.5 | 0.986 | 0.969 | 0.969 | `OK` |
| NYR@STL | 6.5 | NO Over 9.5 | 0.926 | 0.915 | 0.915 | `WATCH` |
| NYR@STL | 6.5 | NO Over 10.5 | 0.971 | 0.950 | 0.950 | `OK` |
| EDM@CBJ | 6.5 | NO Over 9.5 | 0.932 | 0.927 | 0.927 | `WATCH` |
| EDM@CBJ | 6.5 | NO Over 10.5 | 0.974 | 0.954 | 0.954 | `OK` |
| BOS@NJ | 6.5 | NO Over 10.5 | 0.960 | 0.940 | 0.940 | `OK` |
| COL@ANA | 6.5 | NO Over 10.5 | 0.956 | 0.938 | 0.938 | `OK` |

Given section 5.5, read every NHL ceiling value here as an upper estimate.

**Stage 3** demo → `shadow_slip16_2026-12-27.jsonl`. The 16 highest-`leg_p` `OK` legs, one per player, at most four per game (all NO ceilings, lowest `leg_p` 0.960):

| Quantity | Value |
|---|---|
| Probability all 16 hit, from mids | 0.586 |
| Same from asks | 0.716 |
| Same from `cal_p` | 0.641 |
| Expected hits | 15.48 |
| Chance of at most one miss | 0.905 |
| Chance of at most two misses | 0.986 |
| Games with two or more legs | 6 (three with 3 legs) |

This is a demonstration of the scorer on Kalshi legs. It is not a Dabble slip and nothing was placed.

---

## 7. Shadow-output schemas

Proposed location: `research/claude_architect/shadow/cla278_<kind>_<YYYY-MM-DD>.jsonl`. Nothing reads these files today. All probabilities are for the leg as bet.

### 7.1 `cla278.leg_anchor.v1` (stage 1)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla278.leg_anchor.v1` |
| `slate_date`, `quote_ts`, `tip` | string | PT slate date; time of the quote used; game start |
| `venue` | string | `kalshi` or `dabble` |
| `sport` | string | One of the six core sports, lower case |
| `leg`, `ticker`, `side` | string | Leg key; Kalshi ticker or Dabble leg key; `yes` or `no` |
| `game`, `player`, `market` | string | Grouping keys for the builders |
| `leg_class` | string | See 4.1 |
| `is_prot` | bool | Series contains `PROT` |
| `ask`, `bid` | number or null | Own-side quote |
| `width_c` | int or null | Width in cents |
| `quote_ok` | bool | Usable as a probability |
| `p_mid`, `q_power`, `q_prop` | number or null | Mid; power and proportional devig of the quote |
| `cal_p` | number or null | Production calibrated probability, for comparison only |
| `n_sharp_books` | int | Sportsbook pairs supplied |
| `sharp_p_prop`, `sharp_p_power`, `sharp_p_add` | number or null | Consensus under each devig |
| `fav_side` | bool | Median raw implied price 0.85+ |
| `audit_diff_live`, `audit_diff_cand` | number or null | `cal_p` minus sharp, proportional and power |
| `audit_block_live`, `audit_block_cand` | bool | Difference beyond 7 pp |
| `leg_p` | number or null | **The probability to carry** |
| `leg_p_src` | string | `kalshi_mid`, `prot_haircut_6c`, `prot_ask_minus_1c`, `sharp_power`, `none` |
| `p90` | bool | `leg_p >= 0.90` |
| `flags` | list of string | See 4.1 |
| `verdict` | string | `OK`, `WATCH`, `REPRICE_ON_PROT`, `NO_ANCHOR`, `BLOCK` |
| `stake_usd` | null | Shadow rows carry no stake |
| `result` | 0, 1 or null | Filled by the grader |

### 7.2 `cla278.tail_anchor.v1` (stage 2)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date`, `sport`, `game`, `matchup` | string | Identity |
| `market`, `leg_class` | string | `total`, `TAIL_TOTAL` |
| `main_total`, `p_over_main` | number | Inputs |
| `mu_live`, `mu_cand` | number | Means used by each engine |
| `alt_line`, `side` | number, string | The market is Over `alt_line`; `side` is `yes` or `no` |
| `tail_model_live`, `tail_model_cand` | string | `normal`; `nhl_shift_ladder`, `mlb_nb2` or `normal` |
| `p_tail_live`, `p_tail_cand`, `p_tail_use` | number | Live value, candidate value, the lower of the two |
| `tail_gap_pp` | number | Live minus candidate, in pp |
| `admit_min`, `p90` | number, bool | Admission threshold and whether `p_tail_use` meets it |
| `flags` | list of string | `TAIL_SHAPE_DISAGREE_2PP`, `NHL_CEILING_MARGIN_3PP`, `MLB_PARAMS_2021_2024`, `NON_CORE_SPORT` |
| `verdict` | string | `OK`, `WATCH`, `BELOW_90`, `BLOCK` |
| `stake_usd`, `result` | null | |

### 7.3 `cla278.slip16.v1` (stage 3)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date` | string | |
| `n_legs` | int | Must be 16 |
| `ok`, `reasons` | bool, list | `NOT_EXACTLY_16_LEGS`, `LEG_NOT_OK`, `LEG_WITHOUT_ANCHOR`, `DUPLICATE_LEG`, `NON_CORE_SPORT` |
| `p_all` | number | Product of `leg_p` |
| `p_all_at_ask`, `p_all_at_cal_p` | number | Same product from asks and from `cal_p` |
| `exp_hits` | number | Sum of `leg_p` |
| `p_miss_le1`, `p_miss_le2` | number | Chance of at most one, at most two misses |
| `min_leg_p`, `weakest` | number, list | Lowest `leg_p`; three weakest legs |
| `games_with_2plus` | list | Games holding two or more legs |
| `legs` | list of string | Leg keys |
| `stake_usd`, `result` | null | |

---

## 8. How each consumer reads the feed

**Kalshi parlay builder.**

1. Take stage-1 rows with verdict `OK` or `WATCH`. A `REPRICE_ON_PROT` row means: quote the `*PROT` twin and run stage 1 on that quote. `*PROT` stays mandatory on every YES player prop and Protected Picks stay enabled on every parlay.
2. Use `leg_p` as the leg probability in the miss budget. Do not use `cal_p` or the ask.
3. For a booster on a game total, join the stage-2 row on game and rung. If the leg has a tight Kalshi quote, `leg_p` (the mid) stands and `p_tail_use` is a cross-check; flag the leg when the mid exceeds `p_tail_use` by more than 3 pp. If it has no usable quote, `p_tail_use` is the probability and the verdict must be `OK`.
4. When a ceiling rung is at its exposure cap, pick a different player. Stage 1 scores each rung separately and never proposes a tighter one.

**Dabble 16-leg builder.**

1. Each Dabble leg goes through stage 1 with `venue: "dabble"`, no ask or bid, and the sportsbook pairs in `books`. `leg_p` is then the power devig, source `sharp_power`.
2. A leg with no sportsbook pair gets `NO_ANCHOR` and cannot be scored.
3. Pass exactly 16 rows to stage 3. `ok: false` means do not submit. `p_all` is the number to report for the slip; `weakest` names the legs to swap first.

**Pre-bet audit.**

1. Log `audit_diff_live` and `audit_diff_cand` for every leg with a sharp number. `AUDIT_BLOCK_FLIPS` marks legs where the devig choice changes the 7 pp verdict.
2. Add a ticket-level check: a YES player prop whose row is `YES_PROP_STD_TWIN` is a standing-rule failure.
3. Add a tail check: a game-total leg whose `p_tail_use` verdict is `WATCH` or `BELOW_90` while the ticket books it at 0.90+.
4. No audit threshold changes in shadow. Section 5.4 is a reason to review the 7 pp block on line legs before relying on it; it is not a reason to change it today.

**Post-mortem.** Store `leg_p_src`, `tail_model_cand` and `tail_gap_pp` with each graded leg. A missed booster can then be attributed to shape error (large `tail_gap_pp`) or to variance.

---

## 9. Prototype files, what ran, and unit-test examples

All paths are under `research/claude_architect/reports/CLA-278_scripts/`.

| File | Content | Executed here? |
|---|---|---|
| `stage1_leg_anchor.jq`, `stage2_tail_anchor.jq`, `stage3_slip16.jq`, `demo_select16.jq` | The three stages and the demo selector, one line each | Yes, pasted inline (`jq -f` is refused). The saved copies were re-run and compared with the outputs; results in `README.md` |
| `bt_*.jq` | The test programs of section 5 | Yes, as inline text; saved from the executed text |
| `cla278_anchor_shadow.py` | Python port: `leg_anchor`, `tail_anchor`, `slip16`, the devig and tail functions, and a small command line | **No.** Written against the fixtures; never run |
| `tests/test_cla278_anchor_shadow.py`, `tests/fx_*` | `unittest` cases and fixtures (inputs and `jq` outputs) | Fixtures were produced by running the `jq` stages. The tests have **not** been run |
| `shadow_leg_anchor_2026-12-27.jsonl`, `shadow_slip16_2026-12-27.jsonl`, `shadow_tail_anchor_nhl_dec26_27.jsonl` | Today's shadow rows (section 6) | Output of the `jq` stages |
| `shadow_leg_anchor_prot_replay.jsonl`, `in_prot_legs.jsonl` | Stage 1 on the 652 `*PROT` legs | Output of the `jq` stage |
| `nhl_tail_wf.jsonl`, `nhl_tail_wf2.jsonl`, `nhl_tail_dec26_27.jsonl`, `in_nhl_games_dec26_27.jsonl` | NHL rung legs under each engine | Yes |
| `ncaab_line_legs.jsonl` | 10,565 NCAAB Kalshi line legs with sharp anchors under three devigs | Yes |
| `README.md` | Field contracts, run instructions, check results | — |

First action for whoever picks this up: run `python3 -m unittest discover -s tests` in that folder. Every fixture row must match to 1e-6. Until that passes, the `jq` stages are the reference implementation.

**Unit-test examples** (values from the executed `jq`, except where marked):

| Case | Input | Expected |
|---|---|---|
| Devig, narrow quote | ask 0.82, bid 0.80 | proportional 0.803922, power 0.813151, additive (mid) 0.81 |
| Devig, wide quote | ask 0.99, bid 0.93 | proportional 0.933962, power 0.984399, additive 0.96; width 6c, so `quote_ok` false and a NO leg gets `NO_ANCHOR` |
| NO ceiling | NBA NO prop, ask 0.92, bid 0.91 | `leg_p` 0.915, source `kalshi_mid`, verdict `OK` |
| YES prop, standard series | `KXNBAPTS-…`, side yes | verdict `REPRICE_ON_PROT`, flag `YES_PROP_NEEDS_PROT` |
| `*PROT` below 96c | ask 0.94, bid 0.92 | `leg_p` 0.88 (lower of 0.93 and 0.88), verdict `WATCH` |
| `*PROT`, ask only | ask 0.97, no bid | `leg_p` 0.96, source `prot_ask_minus_1c`, verdict `OK` |
| `*PROT`, ask only, low | ask 0.89, no bid | `leg_p` 0.83, verdict `WATCH` |
| Non-core sport | sport `soccer` | verdict `BLOCK` |
| NHL ceiling, hand-checked | main 6.5 at even price, NO Over 9.5 | live 0.913659; ladder 0.824651 + 0.686531 × 0.101651 = 0.894438 (my arithmetic from the table); `p_tail_use` 0.894438, `BELOW_90` |
| NHL ceiling, hand-checked | main 6.5 at even price, NO Over 10.5 | ladder 0.926302 + 0.686531 × 0.026938 = 0.944796 (my arithmetic); verdict `OK` |
| MLB ceiling | main 8.5 at even price, NO Over 12.5 | live 0.823875; negative binomial (mean 8.94, dispersion 0.127) 0.806906 |
| MLB ceiling | same game, NO Over 13.5 | live 0.877543; negative binomial 0.854058 |
| Slip of 15 | 15 `OK` rows | `ok` false, reason `NOT_EXACTLY_16_LEGS` |
| Slip of 16 | The demo legs of section 6 | `p_all` 0.586307, `exp_hits` 15.475 |

**Pseudocode.**

```
for each candidate leg L at selection time t:
    row = leg_anchor(L)                       # stage 1; quote = last one stamped before t
    if row.verdict == "REPRICE_ON_PROT":
        row = leg_anchor(prot_twin_quote(L))  # *PROT mandatory on YES player props
    if row.verdict in ("BLOCK", "NO_ANCHOR"): skip L
    if L is a game total:
        tail = tail_anchor(game(L))[rung(L), side(L)]      # stage 2
        if row.leg_p is None: row.leg_p = tail.p_tail_use if tail.verdict == "OK" else None
    append row to the shadow file             # nothing downstream reads it yet

for each proposed Dabble slip S:
    assert len(S) == 16                       # stage 3 refuses any other size
    append slip16([leg_anchor(l) for l in S]) to the shadow file
# live selection, gate, audit and staking are unchanged while the shadow runs
```

---

## 10. Promotion criteria

Written after the tables of section 5, so they are not pre-registered against that data. They are fixed against shadow data from Dec 27 on.

**A. Stage 1 `leg_p` as the builders' leg probability.** Promote when all hold on shadow rows from Dec 27 on:

1. At least 3,000 graded `OK` legs with `p90` over at least 15 slate dates, with at least 500 in each of two sports.
2. `leg_p` gap within ±1.0 pp overall and within ±1.5 pp in each sport with 500+ legs.
3. Paired Brier, `leg_p` minus the live ranking probability, at or below zero with the upper 95% bound at or below zero.
4. At least 30 scored 16-leg slips; realised clean count within two SE of the sum of `p_all`.

Reject and revert to the current value if criterion 2 fails by more than 2 pp at two SE after 3,000 legs.

**B. `*PROT` floor rule (6c below 96c; `OK` from 96c).** Promote when:

1. At least 300 further graded `*PROT` YES legs below 96c on at least 10 dates, `leg_p` gap within ±2.0 pp, and Brier below the ask's.
2. At least 100 further legs at 96c+ with a hit rate of 95% or more.

Re-estimate the constant if the gap is beyond ±3.0 pp at two SE. Until then every `*PROT` floor below 96c stays `WATCH`.

**C. Power devig for the sharp anchor (CLA-188's S1).** Status against CLA-188's five criteria:

| Criterion | Status |
|---|---|
| 1. 400 graded favourite-side legs, 15 dates, two sports | Not met: one sport (NCAAB, 2,537 legs, 19 dates) |
| 2. Paired Brier, power minus proportional, upper bound below zero | Met on NCAAB spreads: −0.00064, SE 0.00014 |
| 3. Power within ±1.0 pp | Met: −0.79 on its own 90%+ legs, −0.28 on legs asked 0.90+ |
| 4. No sport where power is worse by more than one SE | Met (one sport) |
| 5. Change in audit blocks reported | Done: 112 legs flip, no difference in hit rate |

Promote when criterion 1 is met with a second sport. NBA or NHL game lines with a sportsbook pair and a Kalshi quote are the missing sample.

**D. NHL tail ladder (CLA-188's S2b).** Not promotable.

| Criterion | Status at 150 games |
|---|---|
| 300 graded games with a stored market total | 150 |
| Ladder within ±1.5 pp at NO Over 8.5, 9.5, 10.5 | −1.70, −1.76, −3.23 |
| Live normal still −2.0 pp or worse on ceilings | −4.77 |

Keep both engines in shadow, add the residual ladder as a third arm, and re-score at 300 games (about mid-January at 7 to 11 games a night). Reject the ladder if the live normal comes inside ±1.0 pp at 300 games. Drop the 0.93 admission margin if the ladder comes inside ±1.5 pp at all three rungs.

**E. MLB count-shape tail (CLA-188's S2a).** Unchanged: 1,500 graded legs rated 0.90+ over 30 dates in 2027, gap within ±1.0 pp on each tail, paired Brier better than the live normal at z of −2 or beyond.

**F. Stage 3.** Arithmetic on stage-1 rows; it is promoted with criterion A.4.

**Must not change while the shadow runs:** Protected Picks enabled on every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips of exactly 16 legs; the 5c width cap; one leg per game on Kalshi tickets; no stake change.

---

## 11. What changes for each leg type

| Leg type | Effect |
|---|---|
| Protected YES star floors | `leg_p` is the mid at 96c+ and the lower of the mid and ask − 6c below it. A floor asked at 90–95c is booked at about 86%. YES props on a standard series cannot be scored at all |
| NO ceilings (player props) | `leg_p` is the mid of a tight quote. No NO-side bonus. A rung at its exposure cap means a different player, not a tighter rung |
| Right-tail breakouts | Nothing in the twelve rows adds to them. Stage 1 gives them the same treatment as any NO ceiling |
| Tail-total boosters | NHL: lower of live and ladder, admitted from 0.93, read as an upper estimate. MLB: count-shape engine ready for 2027. NBA, NCAAB, NFL, NCAAF: live normal unchanged |
| Alt-spread boosters | With a Kalshi quote, the mid. Without one, the sharp number built on the power devig; the proportional version over-states its own 90%+ NCAAB spread legs by 1.1 pp |
| Dabble 16-leg slips | Each leg scored by power devig; slip refused unless exactly 16 scorable legs; `p_all` from `leg_p`. Booking the ask or `cal_p` over-states clean slips by 2 to 5 in 17 to 20 |
| Combo multiplier efficiency | Unchanged. A better probability changes which legs are admitted, not the RFQ price |
| Pre-bet audit | Both devigs logged; verdict flips counted; a standing-rule check for unprotected YES props; a tail-shape check |
| Post-mortem | Probability source and tail model stored per leg |

---

## 12. Limits

- **Python not executed.** The port and its tests were written against `jq` fixtures and never run. The `jq` stages are the tested implementation.
- **Panel span.** 22 slate dates in December 2026. No NFL, NCAAF or MLB Kalshi legs with a bid are on disk.
- **`*PROT` sample.** Six dates, 652 legs, 648 without a bid. The 6c constant was fit on them. The 96c rule rests on 77 legs.
- **Sharp anchor.** One sport, one book, closing prices about 48 minutes later than the Kalshi quote. NCAAB is not placed on Kalshi tickets.
- **NHL.** 150 games in a high-scoring stretch. No engine is calibrated on ceilings. The 0.93 margin is in-sample. The effective total uses CLA-113's price slope; the live formula's mean differs from it by up to 0.0056 in probability on today's rungs.
- **MLB.** Out of season. Stage 2's MLB branch is checked only against reference values.
- **Slip replay.** Kalshi legs stand in for Dabble legs; 17 to 20 slips per row; ties in the ranking are broken by leg name.
- **Sibling extracts.** The inputs are other briefs' extracts (CLA-044, 084, 090, 113, 174, 261, 273). I checked row counts and reproduced CLA-188's and CLA-269's figures from them; I did not rebuild them from raw files.
- **Hand arithmetic.** The two NHL ladder examples in section 9 are hand-computed from the table; the fixtures hold the executed values.
- **Not re-run.** Consensus weighting, steam, simulators, Kalman, matchup, goalie and maker-taker rows rest on CLA-188 and the briefs it cites.

---

## 13. Reproduction

`research/claude_architect/reports/CLA-278_scripts/README.md` lists every file, the input contract of each stage, and the check results. Each `.jq` file is one line with no apostrophes: paste its body between single quotes after `jq -c` (stages 1 and 2, one row per line) or `jq -s -c` (stage 3 and the `bt_` programs).

| To reproduce | Program | Input |
|---|---|---|
| Section 5.1 | `bt_devig_parity.jq` | CLA-174 panel files |
| Section 5.2 | `bt_cal_flag.jq` | CLA-174 panel files |
| Section 5.3 | `stage1_leg_anchor.jq`, then `bt_prot_score.jq` | `in_prot_legs.jsonl` |
| Section 5.4 | `bt_ncaab_line_build.jq`, `bt_ncaab_line_score.jq` | `CLA-044_scripts/analysis_2027.jsonl`, `CLA-090_scripts/legs_fl.jsonl` |
| Section 5.5 | `bt_nhl_wf_build.jq`, `bt_nhl_wf_score.jq`, `bt_nhl_dec26_27_build.jq` | CLA-084 and CLA-113 NHL files, ESPN slate and grading files |
| Section 5.6 | `bt_slip16_replay.jq`, `bt_top16_one_per_game.jq` | CLA-174 panel files |
| Section 6 | Stages 1 to 3, `demo_select16.jq` | `CLA-273_scripts/in_trk_2026-12-27.jsonl`, `in_nhl_games_dec26_27.jsonl` |
