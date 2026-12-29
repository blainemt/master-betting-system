# CLA-662 — Live and Sharp-Market Integration: "Queued for Freebuff Pro" (EXT-001 / EXT-002 / EXT-003)

Claude Architect, Worker 5 · 2026-12-28 · research/spec/prototype only.
No bets, no RFQs, no SQLite or `-wal`/`-shm` files opened, no production code edited, no daemon touched, no Dec 27+ outcomes read.
Core-6 scope only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Every Kalshi parlay keeps Protected Picks on; `*PROT` is mandatory on every YES player prop; Dabble slips are 16 legs.

---

## 0. Bottom line

The topic is the last heading of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 64–67). It is a list of three Freebuff queue items, not one hypothesis:

- **EXT-001:** Unabated-style median-to-mean inversion for pricing alt rungs.
- **EXT-002:** DARKO per-stat decay half-lives, plus an NHL starting-goalie probability prior.
- **EXT-003:** reverse-engineered sharp-trader execution: probe-then-maker accumulation, a 50–70c entry band, a <30c exclusion, and maker-NO in the tails against YES-biased flow.

All three Freebuff sessions closed on Dec 23 without a report. CLA-189, 190, 194, 195 and 198 have since scored the static versions, and all are null against the Kalshi mid. This brief tests what had not been tested: how each item behaves **live**, between the morning screen and the placement quote, when sharp books steam, injury or goalie news lands, or the game goes in-play.

Five primary hypotheses were tested on 32,356 tracker legs (Dec 3–26), with chronological walk-forward splits. **None survives, and nothing is promoted.**

| # | Live question | Result | Verdict |
|---|---|---|---|
| H1 (EXT-001) | When the near-50% rung of a ladder moves, does the 85c+ tail rung lag? Can the lag be traded with a probit location-shift re-price? | The tail rung's own mid already follows. Walk-forward offset vs mid: ΔBrier **+0.00007 (SE 0.00007)** on 3,761 test legs (worse). Pure re-price Brier 0.09121 vs mid 0.09120. | **Null.** Ladder lag is a display flag only |
| H2 (EXT-003) | Do NO ceilings (the maker-NO side) beat their mid by more than YES floors at the placement quote? | NO **+0.4 pp (SE 0.4)**, n 5,701; YES **+0.5 pp (SE 0.7)**, n 2,094. No band or sport cell clears z 2 except NCAAB 95c+, which is banned on live tickets | **Null.** No side tilt |
| H3 (EXT-002) | Does model news that the market hasn't absorbed (model move minus mid move) predict hits? | **The model never moves intraday:** model_p changed ≥1c on 13 of 5,568 NBA legs and 2 of 649 NHL legs. The term is just minus the market drift, and the mid absorbs it | **Untestable as specified.** Structural finding: all intraday news reaches a leg only through the mid |
| H4 (EXT-002) | NHL goalie-report window (≈14:30 PT): are legs quoted before the report miscalibrated? | Before 14:30: −0.3 pp (SE 1.9), n 301. Spanning 14:30: −0.7 pp (SE 2.1), n 307. Mean absolute drift 0.7–0.8c | **Null** (agrees with CLA-198 and CLA-653) |
| H5 (EXT-003 "no-news move") | Mid fell 3c+ since the screen while the model stayed flat: veto? | Train −1.5 pp (SE 5.3, n 58); test **−7.5 pp (SE 6.3, n 55)**. Pooled ≈ −4.4 pp, z ≈ −1.1 | **Shadow lead S662-1**, not a rule. It never touched a top-16 selection (H6) |

Process gates already measured by earlier briefs still hold and are restated as the integration spec in §5: re-quote at submit, `p_leg` = current mid, no in-play legs, `*PROT` YES 96c+, NCAAB excluded, unabsorbed book steam ≥3 pts blocks, and a stale book reads NOT_EVALUATED, never PASS. **No new number from this brief should change a live ticket.**

A 16-leg proxy (NBA+NHL Kalshi legs at 85–97c, at most 2 per game) hit **181 of 192** on the 12 dates that had a full 16, against Σmid 184.25. That is 4 all-16 days against 6.29 expected under independence: −1.7 pp per leg, z ≈ −1.2. This is consistent with the known same-game and team clustering (CLA-642), not with anything EXT-specific.

---

## 1. What "Queued for Freebuff Pro" contains, and what is already known

| Item | Static claim | Prior verdicts (do not re-derive) |
|---|---|---|
| EXT-001 median→mean inversion | Books post near the median; inverting the distribution recovers the mean, which re-prices alt rungs | CLA-189: median vs mean reading moves a tail rung 2–5 pts on paper. With dispersion fit on earlier dates the two readings tie on floors and neither beats the rung's own mid. Market ladders are tighter than NB2 at production dispersion. CLA-198: closes are medians in all six sports. The mean sits above the median by +0.42 runs in MLB and +0.45 pts in NFL, and the Kalshi NFL ladder already prices the over-tail skew (12 of 12 games) |
| EXT-002 half-lives + goalie prior | Minutes decay in ~2 games; rates decay slowly; P(No.1 goalie starts) at listing time | CLA-189: minutes want 2–3 games (z −5.9 on RMSE); rates want 40 games or flat. Per-stat projections still lose to the mid on 90c+ legs (+0.0052 YES, +0.0015 NO Brier). CLA-198: a goalie prior on 2,082 tight NHL points legs is +0.00028 Brier vs mid (worse); NO ceilings against a likely backup hit 77/80, the wrong sign |
| EXT-003 sharp execution | Probe then rest maker orders; 50–70c band; skip <30c; maker NO in tails | CLA-194: shadow maker fill at 90c+ fills 29% and saves 1.7c, but filled legs hit 1.84 pp less (SE 0.76), an adverse selection the last mid already prices. Bands: 50–60c −1.1 pp, 60–70c −0.2 pp vs ask. CLA-195: band, <30c, NO tilt and the 3 pp book-gap rule were all rejected |

Live/sharp knowledge this brief builds on (sub-index CLA-586–655): Kalshi steam is absorbed by the current mid; book steam passes through one for one (CLA-113, CLA-655 weight 1.0). Injury news is priced and acts as a re-quote trigger (CLA-114: Kalshi lags ESPN by 10–20 min; CLA-654). In-play legs hit about 85% whatever the ask (CLA-641, CLA-644). Pool `sharp_age_min` is the cache file's age, not the book's update time (CLA-635). Steam gates are blind on about half of NBA/NHL legs (CLA-650). Screened 90c legs that later steam against us run −5.4 pp below the screen ask (CLA-645).

**What was missing:** a live reading of each EXT idea. EXT-001's live form is ladder re-pricing when the main line moves. EXT-002's live form is whether model news or goalie news gets to the leg before the market does. EXT-003's live form is side flow, no-news moves, and maker orders resting through steam.

---

## 2. Data, leakage controls, method

- **Panel:** `research/claude_architect/reports/CLA-645_scripts/e645.jsonl`: 32,356 forward-tracker legs, Dec 3–26 (22 dates). NBA 15,312 (points, rebounds, assists, threes), NCAAB 14,615 (spread, total, moneyline), NHL player points (the rest). Each row has the **first** and **last pre-tip** Kalshi ask/bid, `cal_p`, `model_p`, the model snapshot time and the graded outcome `y`. Outcomes come from `CLA-637_scripts/legs637.jsonl`, which ends on Dec 26. **The Dec 27+ holdout stays sealed.**
- **No NFL, NCAAF or MLB rows.** The tracker carries no Kalshi legs for them in this window. Those sports appear only in the spec, never in a measured claim.
- **Point-in-time:** every feature uses the first or last *pre-tip* quote and the model snapshot stamped before it. The outcome is read only for grading.
- **Clean book:** width ≤ 5c and bid ≥ 30c (the quote-width trap, CLA-125; the one-sided-book trap, CLA-637).
- **Leg probability:** mid `m = (ask+bid)/2`, the calibrated anchor established by CLA-103, 184, 273 and 274. Residuals are `y − m1`; errors are clustered by game.
- **Walk-forward:** an expanding window by date. Each test date ≥ Dec 10 is fit on all earlier dates only. A paired Brier difference is taken per test leg (SE = sd/√N). A split-half (train ≤ Dec 14, test Dec 15–26) is used where a rule has no fitted parameter.
- **Tooling:** inline `jq` only, because python3 is refused in this runner. Every program and check value is in `CLA-662_scripts/README.md`. Probit Φ uses jq `erf`; Φ⁻¹ uses 40-step bisection, checked at Φ⁻¹(0.975) = 1.95996.

---

## 3. Results

### 3.1 H1 — EXT-001 live: ladder re-pricing when the main line moves

**Feature.** Ladder key = ticker minus the rung suffix (NCAAB spreads keep the team prefix). The anchor is the rung whose YES probability at the screen is closest to 0.50, within [0.25, 0.75] and clean at both quotes. The anchor's probit move is `dz = Φ⁻¹(py1_anchor) − Φ⁻¹(py0_anchor)`. Under a location shift, the tail rung's predicted YES probability is `Φ(Φ⁻¹(py0_tail) + dz)`, which is converted to our side as `pred`. Then `lag = pred − m1`. A positive lag means the tail has not followed a move in our favour.

Coverage: 4,356 tail legs (m1 ≥ 0.80) on 347 games. By market: NBA assists 528, points 906, rebounds 1,002, threes 1,029; NCAAB spread 405, total 365; NHL points 121. The SD of `lag` is 1.0–1.7c.

**Residual by lag bucket** (`q1_ladder_lag_buckets.json`):

| Lag bucket | n | Hit | Mean m1 | y − m1 (SE) | y − pred |
|---|---:|---:|---:|---:|---:|
| ≤ −1c | 896 | 0.888 | 0.885 | +0.4 (1.2) | +2.3 |
| −1 to −0.3c | 955 | 0.890 | 0.892 | −0.2 (1.0) | +0.5 |
| flat | 1,336 | 0.903 | 0.896 | +0.6 (0.8) | +0.6 |
| +0.3 to +1c | 740 | 0.896 | 0.888 | +0.8 (1.1) | +0.2 |
| ≥ +1c | 429 | 0.900 | 0.873 | +2.7 (1.8) | +1.0 |
| **All** | **4,356** | **0.896** | **0.889** | **+0.6 (0.5)** | +0.9 |

Brier for all 4,356 legs: mid 0.09120, location-shift re-price 0.09121. On the time-synced subset (anchor and leg quoted within 30 min of each other at both quotes; n 2,044) the slope is flat: ≤ −1c +1.4 (1.8), ≥ +1c +1.2 (2.9). At m1 ≥ 0.90 (1,965 legs) every bucket is within 1.3 SE of zero.

**Walk-forward** offset `p = m1 + β·lag` (`q2_ladder_lag_wf.json`):

| Slice | Test n | β (median fold) | Brier mid | Brier offset | Δ (SE) |
|---|---:|---:|---:|---:|---:|
| All | 3,761 | 0.44 | 0.08937 | 0.08945 | +0.00007 (0.00007) |
| NBA | 2,987 | 0.63 | 0.09612 | 0.09617 | +0.00005 (0.00010) |
| NCAAB | 692 | −1.05 | 0.06050 | 0.06029 | −0.00022 (0.00018) |
| NHL | 82 | 3.79 | 0.08716 | 0.08861 | +0.00145 (0.00207) |
| NO side | 2,441 | 0.67 | 0.08637 | 0.08649 | +0.00012 (0.00012) |
| YES side | 1,320 | 0.13 | 0.09493 | 0.09502 | +0.00009 (0.00007) |
| m1 ≥ 0.90 | 1,734 | −0.06 | 0.05647 | 0.05650 | +0.00003 (0.00003) |

**Reading.** Kalshi ladders re-price coherently within a quote cycle. Whatever the main line does, the tail rung's own mid is already the best estimate. The positive-lag bucket (+2.7, z 1.5) is the only hint, and its fitted β collapses to about 0 at 90c+. NCAAB's −0.00022 has a *negative* β (tails over-follow) at t 1.2. It is noise, and NCAAB is excluded live anyway. **EXT-001 has no live edge.** A median→mean re-price is useful only to *flag* a ladder whose rungs were quoted at different times (`ladder_stale`, display only).

### 3.2 H2 — EXT-003 live: maker-NO vs YES flow at the placement quote

Becker/CEPR report that makers buying NO beat makers buying YES. Our legs are taker legs inside RFQ combos, so the testable live form is whether NO ceilings at the placement quote hit above their mid by more than YES floors do (`q3_side_band.json`; clean at both quotes, 85c ≤ m1 < 99.5c):

| Sport / side | n | Games | Hit | m1 | y − m1 (SE) | y − ask | Up ≥2c / down ≥2c since screen |
|---|---:|---:|---:|---:|---:|---:|---:|
| All NO | 5,701 | 597 | 0.918 | 0.914 | +0.4 (0.4) | −0.5 | 536 / 247 |
| All YES | 2,094 | 412 | 0.910 | 0.906 | +0.5 (0.7) | −0.4 | 213 / 96 |
| NBA NO | 4,029 | 117 | 0.915 | 0.910 | +0.5 (0.5) | −0.4 | 436 / 182 |
| NBA YES | 1,539 | 113 | 0.899 | 0.897 | +0.1 (0.8) | −0.8 | 159 / 69 |
| NHL NO | 649 | 105 | 0.894 | 0.899 | −0.5 (1.5) | −1.4 | 22 / 34 |
| NCAAB NO | 1,023 | 375 | 0.946 | 0.938 | +0.8 (1.0) | −0.3 | 78 / 31 |
| NCAAB YES | 555 | 299 | 0.942 | 0.928 | +1.4 (1.3) | +0.6 | 54 / 27 |

The NO-minus-YES difference is −0.1 pp (z ≈ −0.1). By band, every NBA and NHL cell is within 1.3 SE of the mid. NBA NO at 95c+ is +0.2 (0.7, n 763); NBA YES at 95c+ is −1.6 (2.6, n 73). The one outlier cell is NCAAB 95c+ (NO +1.3, SE 0.6; YES +2.5, SE 0.5). It is the known NCAAB YES spread/moneyline cell, one of about 50 cells scanned, and NCAAB is excluded from live tickets. **No side tilt.** The extra up-moves on 85c+ legs are selection, not information: legs that *end* at 85c+ are more likely to have risen, and the mid prices them.

**Maker execution (live reading of CLA-194).** A resting maker order fills exactly when the mid steps toward it. Those fills hit 1.84 pp less, and the last mid already prices that. So probe-then-maker accumulation is a price improvement (~1.7c) bought with adverse selection. For combos it does not apply at all: Kalshi parlays are RFQ fills, and research workers may not send RFQs (GB-145).

### 3.3 H3 — EXT-002 live: unabsorbed model news

`u = (mp1 − mp0) − (m1 − m0)`, side probability (`q4_model_news.json`).

**Structural finding.** On legs clean at both quotes and ≥85c, `model_p` changed by ≥1c between first and last quote on **13 of 5,568 NBA legs, 162 of 1,578 NCAAB legs and 2 of 649 NHL legs**. Snapshots refresh (`nmg > 1` on 4,111 NBA legs), but the probability for a given leg does not move. In practice the production model is a once-a-day number. Every injury, goalie or lineup change after the morning run reaches a leg only through the Kalshi mid.

So `u ≈ −drift`, and the table below is a drift table:

| u bucket | n | Hit | m1 | y − m1 (SE) | Mean mid move |
|---|---:|---:|---:|---:|---:|
| model ≥3c below market move (mid up 3c+) | 323 | 0.895 | 0.901 | −0.6 (1.9) | +3.8c |
| −1 to −3c | 1,672 | 0.913 | 0.910 | +0.4 (0.7) | +1.5c |
| flat | 4,626 | 0.923 | 0.917 | +0.6 (0.4) | 0 |
| +1 to +3c | 1,050 | 0.907 | 0.900 | +0.6 (0.9) | −1.4c |
| model ≥3c above (mid down 3c+) | 124 | 0.839 | 0.882 | −4.3 (3.9) | −3.2c |

**Implication for EXT-002.** A 2-game minutes half-life only matters live if the projection is re-run when news lands. Today it is not. Wiring it in would mean an intraday re-projection triggered by news. But CLA-189 already shows per-stat projections lose to the mid on 90c+ legs, and CLA-654 shows model dissent is absorbed by the last mid. The re-run would at best match the mid, so **do not build it for pricing**. A cheap audit use remains: flag `model_frozen_after_news`, meaning news on the player's team after `model_generated`. Then the pre-bet audit shows `model_p` as stale, as `prewarm_pool.py:1168–1173` already does for in-play legs.

### 3.4 H4 — EXT-002 live: NHL goalie-report window

NHL tips cluster at 16:00 PT (358 of 649 legs). Starting goalies are usually confirmed around 14:30 PT. Legs are classed by where their first and last quote fall relative to 14:30 PT (`q5_nhl_goalie_window.json`):

| Window | n | Games | Hit | m0 | m1 | y − m1 (SE) | y − m0 (SE) | Mean abs drift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Both quotes before 14:30 | 301 | 85 | 0.897 | 0.901 | 0.900 | −0.3 (1.9) | −0.4 (1.9) | 0.7c |
| Spans 14:30 | 307 | 80 | 0.889 | 0.897 | 0.896 | −0.7 (2.1) | −0.8 (2.1) | 0.8c |
| First quote after 14:30 | 41 | 9 | 0.902 | 0.908 | 0.908 | −0.6 (4.0) | −0.5 (4.0) | 0.1c |

The goalie report barely moves 85c+ skater-points legs (0.8c mean absolute drift), and pre-report quotes are not miscalibrated. **Null**, in line with CLA-198 (goalie prior +0.00028 Brier) and CLA-653. The goalie wait matters for **tail-total boosters and Dabble NHL legs** (CLA-110: backup-goalie totals effect, now fading), not for skater-points floors. Keep the standing order: on NHL slates, finalize after the ≈14:30 PT report.

### 3.5 H5 — no-news down-move veto (shadow lead S662-1)

Legs clean at both quotes, ≥85c at placement, split by mid move since the screen, train ≤ Dec 14 / test Dec 15–26 (`q6_down_move_split.json`):

| Move | Train n | Train y − m1 (SE) | Test n | Test y − m1 (SE) |
|---|---:|---:|---:|---:|
| down ≥3c | 58 | −1.5 (5.3) | 55 | −7.5 (6.3) |
| down 1.5–3c | 232 | −0.1 (1.8) | 248 | +3.2 (1.6) |
| flat | 2,366 | 0.0 (0.6) | 4,546 | +0.7 (0.4) |
| up ≥3c | 114 | −1.7 (3.3) | 176 | −0.2 (2.4) |

The sign is the same in both halves, the sample is tiny (113 legs, 1.4% of the panel), and the pooled z is about −1.1. The 1.5–3c down bucket goes the other way in the test half (+3.2). So this is not a monotone "steam against" effect. It matches CLA-653's no-news down-moves (−4.3 pp, WF thin) and stays a **shadow flag**. In the 16-leg replay it removed no leg, because legs that fell 3c rarely stay in the top 16 by mid.

### 3.6 H6 — 16-leg accuracy and combo efficiency (proxy)

This uses Kalshi legs, not Dabble lines (Dabble board history ends Nov 14 in the repo). NCAAB is excluded. Per date: clean legs at 85–97c at the last quote, at most 2 per game, top 16 by mid (`q7b_sixteen_full.json`):

| Dates with a full 16 | Legs | Hits | Σ mid | Σ ask | All-16 days | Expected all-16 (independent) | Median 16-leg multiplier (1/Πask) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 | 192 | 181 | 184.25 | 186.29 | 4 | 6.29 | 1.55× |

Per-leg shortfall vs mid: −1.7 pp (z ≈ −1.2). Fewer all-16 days than expected is the signature of positive within-game and within-team dependence (CLA-642: NHL same-team NO-points ρ +0.12), not of any EXT feature. The down-move veto changed none of the 192 picks. **For Dabble:** keep exactly 16 legs, cap 2 per game and 2 per team, pick by mid, and re-check the mid at finalization (after the 14:30 PT NHL report). For Kalshi combos, multiplier efficiency comes from fewer, higher-mid legs at the ask, not from maker improvement inside a leg. At a 1.55× median multiplier, a $2.50 ticket returns $3.88 gross. Each leg that is 1.7 pp worse than its mid costs about 1.8% of ticket EV.

---

## 4. Multiple-testing ledger (versions counted)

| Family | Versions tested | Best raw z | Holm (5 primaries, α 0.05) |
|---|---:|---:|---|
| H1 ladder lag (buckets × 3 subsets, 7 WF slices) | 22 | +1.5 (bucket), WF best t 1.2 (NCAAB) | fail |
| H2 side × band (21 cells + 2 pooled) | 23 | NCAAB 95c+ YES +5 (banned class) | n/a: excluded class; NBA/NHL best z 1.3 |
| H3 model-news buckets (5 + 15 by sport) | 20 | 2.4 (NCAAB down 1–3c, +2.9) | fail |
| H4 goalie window | 3 | −0.4 | fail |
| H5 down-move split | 8 | −1.2 | fail |
| H6 16-leg replay | 2 | −1.2 | descriptive |

78 versions in total. Append them to the multiple-testing ledger as CLA-662 H1–H6. No promotion.

---

## 5. Integration spec: how EXT ideas combine with live steam, injury news and in-game state

### 5.1 Timing ladder (PT, per slate)

| Step | When | Action | Data and staleness rule |
|---|---|---|---|
| S0 Screen | Morning prewarm (`prewarm_pool.py --min-price 0.85`) | Candidate legs on the mid. EXT-001 ladder fit for display. EXT-002 model snapshot stamped | Record `t_screen`, `mid_screen`, `model_generated`. Screen prices are **never** used as `p_leg` later (CLA-645 −5.4 pp) |
| S1 Injury sweep | After the team injury reports (NBA ≈ 13:30 PT on game day; NFL Fri/Sat final statuses; MLB lineups ≈ 3 h pre-first-pitch) | Drop Out/IR/suspended players. Teammate-out news → re-quote, not re-price (CLA-654) | ESPN tier status; Kalshi lags ESPN by 10–20 min (CLA-114), so **hold 15 min** after news on the game, then re-quote |
| S2 NHL goalie | ≈14:30 PT | Finalize NHL tail-total boosters and Dabble NHL legs. Skater floors don't need to wait (H4 null), but they get re-quoted at S4 anyway | Starting-goalie confirmation stamp, or `goalie_unconfirmed` → no NHL tail-total booster |
| S3 Book steam check | Every poll, T−3h to submit | Devig the sharp book (Pinnacle/DK via Odds API 5M) for the same side. `book_gap = Δp_book − Δmid_kalshi` | `last_update` of the book ≤ 5 min at evaluation, else NOT_EVALUATED (never PASS). Never use pool `sharp_age_min` (it is cache age, CLA-635) |
| S4 Submit | Seconds before order | Re-read the Kalshi quote. `p_leg = current mid`. Recompute `in_play` at submit (CLA-651) | Kalshi quote age ≤ 120 s. Width ≤ 5c, bid ≥ 30c. `t_submit < tip`. NCAAB never; `*PROT` YES 96c+ |
| S5 Post-mortem | After settlement | Attribute misses to {stale screen, book steam, news, in-play, ladder stale, dependence} | Immutable pre-bet snapshot + fill verification. Grade against `p_leg` at S4, never against the screen |

### 5.2 Gate / boost table by leg class

| Leg class | Gate (blocks or holds) | Boost (rank only, never re-price) | EXT link |
|---|---|---|---|
| **Protected star floors** (`*PROT` YES) | Not `*PROT` → drop. Mid < 96c → drop (CLA-276/296). Player listed Q/D/Out or news < 15 min → hold + re-quote. In-play → drop | None. Rank by mid. Same-player stacked legs are penalised by CLA-282 (−3.8 pp) | EXT-002 half-life is display-only; the model is frozen intraday (H3) |
| **Right-tail breakouts** (higher YES rungs) | YES props are allowed only as `*PROT` with 96c+ mids, so true right-tail rungs (low prices) cannot ride on a live ticket. Shadow track only | `ladder_stale` flag when \|lag\| ≥ 1c (display) | EXT-001 re-price ties the mid (H1) |
| **Player NO ceilings** | Banned as traps on live tickets (standing order). If a safer rung is at its exposure cap, **switch players**, never step to a tighter rung | — | H2 shows no NO-side edge either |
| **Independent extreme tail-total / spread boosters** (e.g. NHL NO Over 9.5) | Goalie unconfirmed → no booster. Unabsorbed book steam against ≥3 pts → block (CLA-640). Wide first quote (>5c) → re-quote (CLA-643: 11 pts low) | Count boosters on the fresh mid (CLA-636). Choose the safest rung first (CLA-305: +14.6 pp) | EXT-001: Kalshi ladder already prices the NFL/MLB over-tail skew (CLA-198); use the rung's own mid |
| **Dabble 16** | Exactly 16. ≤ 2 per game, ≤ 2 per team. No legs whose game is in-play. Finalize after 14:30 PT on NHL slates | Pick by mid at finalization | H6: expect fewer all-16 days than the product of mids (dependence) |
| **Combo multiplier** | Single-sport fills and in-play legs widen the RFQ markup (CLA-645 +0.30 log). No maker/RFQ automation by research workers | Fewer, higher-mid legs beat extra low-mid legs at the same multiplier | EXT-003 maker accumulation is not applicable to RFQ combos |
| **Shadow S662-1** | Mid fell ≥3c since the screen with no model move: **flag only**. Do not drop | — | H5 lead, z ≈ −1.1 |

### 5.3 Exact feature definitions

| Feature | Definition | Threshold | Use |
|---|---|---|---|
| `mid_place` | (ask+bid)/2 from the Kalshi quote re-read ≤ 120 s before submit | floor 0.85 research / Blaine's floor live; `*PROT` YES ≥ 0.96 | `p_leg` |
| `clean_place` | ask − bid ≤ 0.05 and bid ≥ 0.30 | required | gate |
| `drift` | mid_place − mid_screen | ≤ −0.03 with \|model_move\| < 0.01 → `S662-1` | shadow |
| `model_move` | model_p(last snapshot) − model_p(screen snapshot) | — | audit; frozen in 99.8% of NBA legs |
| `ladder_lag` | Φ(Φ⁻¹(py_screen) + dz_anchor) on our side − mid_place; anchor = rung closest to 0.50 within [0.25, 0.75] on the same ladder, clean at both quotes | \|lag\| ≥ 0.01 → `ladder_stale` | display |
| `book_gap` | (devig_p_now − devig_p_screen) − drift, same side; Pinnacle first, else DK; power devig (CLA-188) | ≤ −0.03 → HOLD; book `last_update` > 300 s → NOT_EVALUATED | gate |
| `news_age_s` | now − timestamp of the latest ESPN injury/goalie item on the game | < 900 → REQUOTE | gate |
| `in_play` | t_submit ≥ scheduled start, or feed status live (recomputed at submit) | true → drop | gate |
| `goalie_confirmed` | NHL starting goalie confirmed for both teams | false → no NHL tail-total booster | gate |

### 5.4 Pseudocode (placement-time, shadow first)

```
for leg in candidate_ticket:
    q = kalshi_quote(leg.ticker)                    # GET only, age <= 120 s
    if sport(leg) not in CORE6 or sport(leg) == "ncaab": DROP
    if not clean(q) or q.mid < floor(leg):          DROP
    if is_yes_prop(leg) and (not leg.prot or q.mid < 0.96): DROP
    if in_play(leg, now):                           DROP
    if news_age_s(leg.game) < 900:                  REQUOTE (hold 15 min, then re-run)
    b = book_devig(leg)                             # Odds API, last_update <= 300 s
    if b is None or b.age_s > 300:                  mark NOT_EVALUATED   # never PASS
    elif (b.p_now - b.p_screen) - (q.mid - leg.mid_screen) <= -0.03: HOLD
    flags += ["S662-1"] if q.mid - leg.mid_screen <= -0.03 and abs(model_move) < 0.01
    flags += ["ladder_stale"] if abs(ladder_lag(leg, anchor)) >= 0.01
    leg.p_leg = q.mid                                # never screen ask, never model, never ladder re-price
if exposure_cap_hit(safer_rung(player)): switch_player()   # never tighter rung
enforce per-game <= 2, per-team <= 2; Protected Picks ON
write shadow rows (schema below); live placement only on Blaine's explicit request
```

The prototype is `CLA-662_scripts/cla662_ext_live_gate_proto.py`. It was **not executed** (python3 is refused here) but the jq replays implement the same rules.

### 5.5 Shadow-output schema `cla662.ext_live_gate.v1` (one JSON line per evaluated leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla662.ext_live_gate.v1` |
| `leg` | str | Kalshi ticker:side |
| `sport`, `side`, `market` | str | core-6 only |
| `ts_eval`, `t_screen`, `t_quote` | epoch s (UTC) | evaluation, screen and quote times. Store true UTC; the e645 PT-as-UTC clock trap (CLA-654) must not recur |
| `quote_age_s` | int | ts_eval − t_quote |
| `mid_screen`, `mid_place`, `ask_place`, `width_place` | float | Kalshi |
| `drift`, `model_move`, `ladder_lag`, `book_gap` | float/null | §5.3 |
| `book_src`, `book_age_s` | str/int | e.g. `pinnacle`, seconds since book `last_update` |
| `news_age_s`, `goalie_confirmed`, `in_play` | int/bool | live state |
| `p_leg` | float | = mid_place |
| `action` | enum | KEEP / REQUOTE / HOLD / DROP |
| `reasons` | [str] | blocking reasons |
| `shadow_flags` | [str] | `S662-1`, `ladder_stale`, `book_stale_not_evaluated`, `model_frozen_after_news` |
| `y` | int/null | filled at grading only |

### 5.6 Promotion criteria (nothing qualifies today)

A shadow flag becomes a live rule only when **all** of these hold:
1. **Forward test:** at least 30 dates after Dec 28, untouched by fitting. The Dec 27+ holdout stays sealed until Backtest 05 opens it.
2. **Effect:** walk-forward paired Brier vs `p_leg = mid` with t ≥ 3.0 (one-sided in the claimed direction), *and* hit-rate residual vs mid with z ≥ 3.0, game-clustered.
3. **Volume:** ≥ 300 flagged legs on ≥ 20 dates (S662-1 currently has 113 on 22 dates).
4. **Survives Holm** across all CLA-662 versions (78) plus the ledger family.
5. **Ticket test:** paper single contracts first, then paper parlays with Protected Picks on. Realized hit rate at or above Σ `p_leg` with no worse all-legs rate.
6. **Blaine sees it and says yes.** Until then, no change to `fast_parlay_placer.py`, `prewarm_pool.py` or Dabble selection.

---

## 6. Odds API 5M feed budget for the live gate

Repo note `research/FREE_ODDS_SOURCES.md:225–243`: the 5M plan is $119/month for 5,000,000 credits, and a call costs markets × regions. Props use the per-event endpoint, and additional markets update about every minute. These are official claims; no authenticated call was made here.

Suggested shadow budget (≈166k credits/day available):
- Featured lines (h2h, spreads, totals; 1 region group = all 10 books) for the core-6 sports every 2 min over a 10 h window: 6 × 3 × 300 ≈ **5,400/day**.
- Player props per event, 4 markets, every 5 min in the final 3 h, ~40 events: 40 × 4 × 36 ≈ **5,800/day**.
- Total ≈ 11k/day, about 7% of the allowance. Keep each response's `last_update` per bookmaker as `book_age_s`. CLA-646 found that the Odds API `last_update` is the poll stamp for some books, so derive the book age from **price change** times as well: the age is the time since the devig price last changed.

---

## 7. Limitations and red-team notes (Maya)

- **Sports coverage:** NBA, NCAAB and NHL only. NFL, NCAAF and MLB have no tracker legs in this window, so their rows in §5 are spec only.
- **`*PROT` coverage:** only 14 `*PROT` legs in the panel. Protected floors cannot be scored here. The 96c rule rests on CLA-276/296.
- **Two quotes per leg:** first and last pre-tip only. Intra-path steam timing (who moved first, the book or Kalshi) is not resolvable. Lead-lag needs the CLA-638 `path.jsonl` quote paths.
- **Ladder timing:** anchor and tail quotes are within 30 min of each other at both quotes for only 47% of legs. The synced subset agrees with the full set.
- **16-leg replay:** a Kalshi proxy, not Dabble prices. The 12 dates are too few for any claim beyond "dependence costs about one all-16 day in three".
- **Model news:** the H3 null is partly mechanical. Because the model is frozen, the test cannot tell whether a re-run model would add anything. CLA-189/654 say it would not on 90c+ legs.
- **File state:** no production code was read beyond grep lines (`prewarm_pool.py` 1,290 lines; `fast_parlay_placer.py` 1,116 lines at 06:50 PT). Other agents may edit them mid-session.

## 8. Sora note (exploration takeaways)

- A Kalshi ladder behaves like one distribution re-quoted as a unit: tail rungs follow the main rung within a quote cycle. "Alt rungs lag the main line" is a sportsbook phenomenon that does not carry over to Kalshi.
- The production model is a daily number. Any "faster than the market" idea has to come from an intraday re-projection, and the evidence says that would at best match the mid. Better: spend effort on dependence (H6 shortfall) and on safe-rung exposure caps.
- Testable next (for Devon; Maya to audit): a dependence-adjusted 16-leg selector that maximizes P(all 16) under a block copula (same game/team ρ from CLA-642), instead of the top-16 sum of mids. Same legs pool, chronological WF, KPI = all-16 rate vs product-of-mids.

## Appendix — files

All under `research/claude_architect/reports/CLA-662_scripts/`: `lad662.jsonl`, `q1_ladder_lag_buckets.json`, `q2_ladder_lag_wf.json`, `q3_side_band.json`, `q4_model_news.json`, `q5_nhl_goalie_window.json`, `q6_down_move_split.json`, `q7_sixteen.json`, `q7b_sixteen_full.json`, `cla662_ext_live_gate_proto.py` (not executed), `README.md` (programs and check values).
