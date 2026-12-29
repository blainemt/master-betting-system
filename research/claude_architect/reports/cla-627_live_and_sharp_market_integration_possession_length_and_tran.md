# CLA-627: Live and sharp-market integration of possession length and transition frequency

**Worker:** Claude Architect, parallel worker 2. **Written:** 2026-12-28, 05:38–06:10 AM PT.
**Catalog row:** NCAAB-05 (possession length and transition frequency), extended to the NBA, as CLA-163, CLA-253 and CLA-348 did.
**Status:** research, spec and prototype only. I placed no bets, sent no RFQs, edited no production code, opened no SQLite database or `-wal`/`-shm` file, restarted no daemon, and made no commit. No outcome from a game on or after 2026-12-27 was read; the last game used is Dec 25 (NBA) and Dec 23 (NCAAB).
**Method note:** `python3` was refused in this runner, so every number below comes from inline `jq` programs, which are saved in `CLA-627_scripts/README.md`. The Python gate `CLA-627_scripts/cla627_pace_live_gate.py` was **not executed**.

---

## 0. Verdict for Blaine

1. **Pregame, the sharp move already absorbs pace.** In NCAAB (1,373 lined games), DraftKings' open-to-close move runs in the direction of as-of pace: longer expected possessions move the total down (r −0.075, z −2.8) and more transition moves it up (r +0.068, z +2.5). The close residual is null against both (z −0.75 and +0.25). In the NBA (264 games) both features are null against the close residual (z ≤ 1.2). **Pace gives no pregame edge against a current close.** It matters only when our quote is older than the move.
2. **Steam and injury news pass through player legs at every pace level.** Across 8,750 Kalshi NBA points, assists and threes legs (Dec 3–25, 109 games), the last mid is calibrated overall (+0.1 ± 0.4 points). Within every steam, news and pace cell the mid stays calibrated within 2 SE.
3. **Quote age is the only gate that matters, and slow games make stale quotes worse.** A last quote taken more than 6 hours before tip under-hits its mid by −5.8 ± 2.5 points in slow-pace games, against about −1 in fast and middle games. The sign holds in both halves of December (−4.4 and −7.6). This adds to CLA-607's quote-age gate; it does not replace it.
4. **Live in-game pace is the one place possession data carries information the score lacks, but it does not beat the market.** In NCAAB, a first-half possession surprise carries into the second half (correlation 0.27). It adds +0.20 ± 0.10 second-half points per extra first-half possession (t 2.1), and walk-forward out-of-sample squared error improves by 1.36 ± 0.72 (t 1.9). Tail-total Brier does not change (0.1001 vs 0.1002). The NBA shows no persistence (0.09). On the live Kalshi NBA total tape (20 games, 4,901 rung states), pace and points per possession are both null against the live mid (t −0.44 and +0.28).
5. **Live tail-total boosters: a normal halftime model is overconfident on the Over tail.** For an NCAAB NO Over at close +15 priced at 85%+ at halftime, the score-plus-pace normal model said 96.0% and the leg hit 93.3% (507 test games). The Under side was calibrated (95.3% vs 95.5%). Any live NO Over booster must be priced from the live Kalshi mid, never from our own halftime normal model. If our own model is used at all, it needs a 3-point haircut.
6. **One new shadow lead, worth $0 until it clears forward:** **SLOW85**, NBA YES player legs at 85–90¢ in games in the slowest pace third. Using a cut fixed on Dec 3–13 only, these legs out-hit the mid by +3.7 ± 2.0 on Dec 14–25 (z 1.9). Pooled over the month the figure is +5.6 ± 2.0 in the 85–90 band, and +0.2 at 90¢+. A walk-forward offset improves Brier from 0.0676 to 0.0643, but only at t ≈ 1.0. That is below the promotion bar, and about 120 looks were run in this brief.
7. **No change to live tickets is recommended.** Protected Picks stay on and `*PROT` stays mandatory on YES player props. The existing 96¢+ *PROT rule held here: 37 of 37 legs at 96¢+ hit. Possession features do not produce a 90%+ selector, a booster or a Dabble-correlation adjustment. The live layer remains **re-quote on news, drift or stale quote; never shift p** (CLA-607/CLA-608 rule, re-confirmed).

---

## 1. Scope and rules

- Sports: NBA and NCAAB carry the measurable effect. NFL, NHL, NCAAF and MLB are covered in §9 as mapping and mirror tests only. No other sport was used.
- NCAAB results are research only. Live tickets exclude NCAAB by default (`fast_parlay_placer.py`, `prewarm_pool.py`). Nothing here argues for `--include-ncaab`.
- Every Kalshi parlay keeps Protected Picks on. Every YES player prop stays `*PROT`. Dabble slips stay at exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch players; do not drop to a tighter rung. None of these rules changes in this report.
- Probability means **leg hit probability**. The reference throughout is the Kalshi mid, which earlier briefs established as the leg probability (CLA-274, CLA-273, CLA-184). Quote EV was not optimised.
- Stakes in dollars. Every lead is held at **$0** until it is promoted.

## 2. Data used

| Input | Origin | Rows used | Dates |
|---|---|---:|---|
| NCAAB as-of possession features | CLA-069 `game_feats_2027.jsonl` (both teams ≥ 5 prior games) | 1,373 lined games | Nov 16–Dec 23 |
| NBA as-of possession features | CLA-163 `nba_gf163.jsonl` | 264 games | Oct 30–Dec 25 |
| DraftKings open / close / final | CLA-113 `games_ncaab.jsonl`, `games_nba.jsonl` (ESPN pickcenter) | as above | as above |
| NBA Kalshi player legs with last mid, mid at T−6 h, quote age, teammate/opponent Outs | CLA-607 `j607b.jsonl` joined to CLA-163 `nba_legs163.jsonl` features | 8,750 legs (width ≤ 5¢) | Dec 3–25 |
| NBA `*PROT` YES legs | CLA-163 `nba_legs163.jsonl` (`src == "prot"`) | 351 graded | Dec 21–25 |
| NCAAB Kalshi total legs at 85¢+ | CLA-163 `ncaab_kal163.jsonl` + CLA-113 move | 3,155 legs, about 1,190 game-sides | Dec 3–23 |
| Live NBA states (box FGA/FTA/OREB/TOV, `poss_est_total`) | `research/live_game/capture/2026-12-09..14.jsonl` | 4,901 rung states after filters | Dec 9–14 |
| Live Kalshi NBA total rungs | CLA-075 `kq_join.jsonl` (`l == nba`, `m == TOTAL`) | 7,470 raw rungs | Dec 9–14 |
| Per-half possessions and points | new pass over `data/cbb/summaries/*.json` and `data/raw/nba_v2/summary/4019*.json` | 2,751 NCAAB and 344 NBA games | 2026-27 season to Dec 23/25 |

**The Odds API 5M feed.** The study uses the DraftKings open/close pairs that ESPN carries as the sharp-book line. The Odds API parquet is zstd-compressed, and this runner has no decoder without Python. The 5M feed's role in the gate is specified in §7 from earlier measurements: Kalshi lags ESPN injury news by 10–20 minutes (CLA-114), and Odds API steam passes through to legs about one for one (CLA-113, CLA-594). This brief did not re-measure the feed's own cadence.

**Validation of new extracts.**
- The live `poss_est_total` field equals the box formula FGA + 0.44·FTA − OREB + TOV summed over both teams (mean 200.88 vs 200.89 at the final state of 29 games). It runs 2.4% above the CLA-163 play-by-play reconstruction (196.1), the same gap CLA-163 reported for the ESPN box formula (team rebounds missing from `offensiveRebounds`).
- Half splits reconcile with the DraftKings final in 1,297 of 1,297 regulation NCAAB games and 249 of 253 regulation NBA games. Overtime games: 76 NCAAB, 11 NBA.

## 3. Pregame: does the sharp move absorb pace?

### 3.1 Game totals against DraftKings (correlations; z from Fisher's approximation)

`apl_x` = as-of expected possession length in seconds (longer = slower). `tr_x` = as-of expected transition share. `mv` = close − open. `res` = final − close. `reso` = final − open.

| | NCAAB all (1,373) | NCAAB to Dec 4 (600) | NCAAB Dec 5+ (773) | NBA all (264) | NBA to Dec 4 (154) | NBA Dec 5+ (110) |
|---|---|---|---|---|---|---|
| `apl_x` vs close | −0.768 | −0.759 | −0.796 | −0.776 | −0.800 | −0.736 |
| `apl_x` vs move | **−0.075 (z −2.8)** | −0.087 (−2.1) | −0.138 (−3.9) | +0.134 (+2.2) | +0.143 (+1.8) | +0.072 (+0.8) |
| `tr_x` vs move | **+0.068 (z +2.5)** | +0.083 (+2.0) | +0.111 (+3.1) | −0.095 (−1.5) | −0.051 (−0.6) | −0.117 (−1.2) |
| `apl_x` vs residual to close | −0.020 (−0.75) | −0.053 (−1.3) | +0.016 (+0.4) | +0.073 (+1.2) | +0.057 (+0.7) | +0.102 (+1.1) |
| `tr_x` vs residual to close | +0.007 (+0.25) | +0.052 (+1.3) | −0.037 (−1.0) | +0.048 (+0.8) | +0.167 (+2.1) | −0.129 (−1.4) |
| `apl_x` vs residual to open | −0.032 (−1.2) | −0.067 (−1.6) | −0.004 (−0.1) | +0.094 (+1.5) | +0.077 (+1.0) | +0.116 (+1.2) |
| move vs residual to close | +0.004 | −0.008 | +0.027 | +0.039 | +0.119 | −0.067 |
| as-of `apl_x` vs realised possession length | 0.537 | 0.542 | 0.544 | 0.389 | 0.391 | 0.472 |
| as-of `tr_x` vs realised transition share | 0.391 | 0.394 | 0.402 | 0.278 | 0.350 | 0.303 |
| **realised** possessions vs residual to close | 0.401 | 0.409 | 0.393 | 0.366 | 0.472 | 0.178 |

My reading:
- **NCAAB:** the open is slightly slow to price pace, and the move corrects it. The close residual is flat. A quote taken before the NCAAB line settles carries some of the pace error the move later removes; a quote taken at or near close carries none. That is a quote-age argument, not a pace edge.
- **NBA:** the move runs against the pace direction (slow games drift up) and the residual is null. The transition sign flips between halves (+2.1 then −1.4), which is what noise looks like.
- **Realised** pace explains 13–16% of the residual's variance (r ≈ 0.37–0.40) in both sports, matching CLA-348's 14–18%. That information exists only in-game, which is why §5 matters.

### 3.2 Line-relative tail totals by pace third and move (game level, one row per game)

`K15` and `K20` are the NO Over hit rates at close +15 and +20 (final < close + K). `U15` is the NO Under hit rate at close −15 (final > close − 15). NBA cuts: `apl_x` 14.27 / 14.54 s; NCAAB 15.85 / 16.24 s.

| Cell | NCAAB n | K15 | K20 | U15 | NBA n | K15 | K20 | U15 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1,373 | 82.5 | 88.3 | — | 264 | 78.0 | 87.1 | — |
| Fast third | 457 | 81.2 | 87.7 | 81.8 | 88 | 79.5 | 88.6 | 80.7 |
| Middle third | 458 | 81.7 | 87.1 | 82.3 | 88 | 77.3 | 88.6 | 85.2 |
| Slow third | 458 | 84.7 | 90.2 | 80.6 | 88 | 77.3 | 84.1 | 80.7 |
| Moved down ≥ 2 | 385 | 81.0 | 87.3 | 82.3 | 86 | 73.3 | 87.2 | 81.4 |
| Flat | 599 | 84.3 | 89.6 | 80.6 | 115 | 83.5 | 91.3 | 80.0 |
| Moved up ≥ 2 | 389 | 81.2 | 87.4 | 82.3 | 63 | 74.6 | 79.4 | 87.3 |
| NBA slow × up ≥ 2 | — | — | — | — | 31 | 67.7 | 71.0 | 87.1 |

- NCAAB slow minus fast at K20 is +2.5 points (SE about 2.1): null. Games with a 2-point move in either direction have tails about 2 points fatter than flat games (z ≈ 1.2). That fits steam marking games where information arrived late.
- The NBA slow × up-move cell (71.0% at K20, n 31) is one of 18 NBA cells, and NBA tail totals are not on any current booster list. I log it as a watch note, not a lead.

## 4. Player legs: steam, quote age and injury news by pace

Rows are Kalshi NBA points, assists and threes legs with last-quote width ≤ 5¢ (8,750 legs, 109 games). `rl` = hit − last mid, in points; SE clustered by game. Pace thirds use `apl_g` cuts of 14.32 / 14.63 s, the 1/3 and 2/3 quantiles over legs (leg-weighted, Dec 3–25). `apl_g` is a game-level value, so each game falls in exactly one third (about 37 games per third). §4.5 also uses a game-level cut fixed on Dec 3–13 only.

### 4.1 Overall and by pace

| Cell | Legs | Games | Hit | Mid | rl ± SE |
|---|---:|---:|---:|---:|---:|
| All | 8,750 | 109 | 82.7 | 82.6 | +0.1 ± 0.4 |
| Fast | 2,887 | 37 | 82.6 | 82.4 | +0.3 ± 0.7 |
| Middle | 2,899 | 38 | 82.0 | 82.3 | −0.3 ± 0.9 |
| Slow | 2,964 | 37 | 83.6 | 83.1 | +0.4 ± 0.6 |

### 4.2 Steam (mid at T−6 h to last mid) × pace

| Move | Fast | Middle | Slow |
|---|---|---|---|
| Down ≥ 2¢ | 165 legs, +3.0 ± 3.1 | 162, −2.7 ± 2.9 | 123, +4.8 ± 3.4 |
| Flat | 2,346, +0.2 ± 0.7 | 2,442, −0.1 ± 0.9 | 2,465, +0.5 ± 0.7 |
| Up ≥ 2¢ | 209, 0.0 ± 2.8 | 180, −0.4 ± 3.8 | 210, +1.9 ± 2.7 |

Moved legs are calibrated at their new mid in every pace third, so steam passes through regardless of pace. This repeats CLA-607's drive-tercile result with a pace tercile.

### 4.3 Quote age (minutes from last quote to tip) × pace

| Quote age | Fast | Middle | Slow |
|---|---|---|---|
| ≤ 2 h | 2,167, +0.3 ± 0.8 | 2,376, +0.1 ± 0.9 | 2,408, +1.1 ± 0.6 |
| 2–6 h | 553, +0.3 ± 1.8 | 408, −2.0 ± 2.8 | 390, −0.7 ± 1.8 |
| > 6 h | 167, −0.9 ± 2.9 | 115, −1.1 ± 3.3 | **166, −5.8 ± 2.5** |

Split by date, the stale slow cell is −4.4 ± 2.8 (Dec 3–13, 90 legs) and −7.6 ± 4.1 (Dec 14–25, 76 legs). Stale fast and middle legs run −0.3 to −2.0 in both halves.

A mechanism consistent with §3.1: slow games are where totals move most against their opening pace prior (NCAAB), and an old quote misses that move. Whatever the cause, the action is the same for every pace class: re-quote any leg whose last quote is more than 2 hours old (gate G1, §7). The slow-game result raises the priority of that re-quote; it does not justify a probability shift.

### 4.4 Injury news × pace

`out_after_q` = a teammate listed Out after the leg's last quote; `out_pre_q` = every teammate Out was known before the quote.

| News | Fast | Middle | Slow |
|---|---|---|---|
| None | 1,740, +0.1 ± 0.9 | 1,749, −0.6 ± 1.2 | 1,933, 0.0 ± 0.9 |
| Out before quote | 1,059, +0.2 ± 1.1 | 1,047, +0.3 ± 1.5 | 891, +1.3 ± 1.0 |
| Out after quote | 88, +4.4 ± 3.0 (11 games) | 103, −1.3 ± 4.1 | 140, +1.3 ± 1.8 |

There is no pace interaction with news. Possession length does not change how an Out passes into the mid. The news action stays CLA-607's: an Out after the quote forces a re-quote (gate G2).

### 4.5 High-probability bands (where tickets live)

YES legs at last mid ≥ 85¢:

| Pace third | Dec 3–13 | Dec 14–25 |
|---|---|---|
| Fast | 175 legs, +0.7 ± 2.5 | 123, +3.1 ± 3.3 |
| Middle | 108, +1.3 ± 3.2 | 224, −2.6 ± 2.7 |
| Slow | 158, **+4.0 ± 1.8** | 245, **+4.3 ± 1.9** |

Re-cut on Dec 3–13 games only (`apl_g` ≥ 14.620 s = slow), then scored on Dec 14–25:

| Cell | Legs | Games | Hit | Mid | rl ± SE | z |
|---|---:|---:|---:|---:|---:|---:|
| Slow, test half | 253 | 23 | 93.3 | 89.5 | +3.7 ± 2.0 | 1.92 |
| Rest, test half | 339 | 38 | 89.7 | 89.9 | −0.2 ± 2.2 | −0.10 |
| Slow, month, 85–90¢ | 257 | 39 | 93.0 | 87.4 | +5.6 ± 2.0 | 2.87 |
| Slow, month, 90¢+ | 164 | 39 | 92.7 | 92.5 | +0.2 ± 2.2 | 0.09 |
| Rest, month, 85–90¢ | 320 | 70 | 90.0 | 87.4 | +2.6 ± 2.0 | 1.30 |
| Slow, month, 70–85¢ | 617 | 39 | 79.3 | 77.5 | +1.8 ± 1.9 | 0.95 |
| Rest, month, 70–85¢ | 1,136 | 70 | 75.2 | 77.3 | −2.2 ± 1.5 | −1.46 |

By market (slow, 85¢+): assists +5.5 ± 1.9, points +4.1 ± 2.3, threes +2.9 ± 2.7.

Walk-forward Brier for a constant offset fitted on Dec 3–13 slow 85–90¢ legs (+5.4 points), tested on Dec 14–25 (146 legs, 23 games): 0.0676 at the mid against 0.0643 with the offset. The game-clustered change is −0.48 ± 0.46 summed over games, t ≈ −1.0.

NO legs at 85¢+ sit within ±1.3 of the mid in every pace × half cell (n 356–610 per cell).

**My reading.** The surplus sits only in the 85–90¢ band, and the 90¢+ band is flat. CLA-163 §7.2 also found `apl_g` null at 90%+. A real mechanism would be likely to reach 90¢+ as well, so the band pattern points to pricing noise in one band. This is the **SLOW85** shadow lead (§8), held at $0.

### 4.6 Protected (`*PROT`) YES floors

351 graded `*PROT` legs (Dec 21–25, 29 games), against the ask:

| Cell | Legs | Games | Hit | Ask | rl ± SE |
|---|---:|---:|---:|---:|---:|
| All | 351 | 29 | 85.2 | 88.9 | −3.7 ± 2.1 |
| Slow third | 71 | 7 | 88.7 | 90.4 | −1.6 ± 4.3 |
| Rest | 280 | 22 | 84.3 | 88.6 | −4.3 ± 2.4 |
| Ask ≥ 96¢, slow | 14 | 7 | 100 | 97.6 | +2.4 |
| Ask ≥ 96¢, rest | 23 | 12 | 100 | 97.5 | +2.5 |

Slow-game rebounds `*PROT`: 82.1% vs 91.7% ask (39 legs, 7 games). Seven games cannot support a pace rule. The existing rule (`*PROT` YES only at 96¢+; CLA-276, CLA-296) is consistent with these 37 of 37 hits and stays as it is.

## 5. Live in-game state

### 5.1 Live Kalshi NBA totals against live pace

For each Kalshi total rung on the live tape, joined exactly to the ESPN state at `t − lag` (the CLA-612 join). Filters: Q2–Q4, 300 < seconds remaining < 2,280, possessions > 20, width ≤ 5¢. Features: `p48` = per-team possessions per 48 minutes so far (mean 99.5, SD 4.4); `ppp` = points per possession so far (mean 1.104, SD 0.078); correlation between the two −0.27. Residual `r` = over outcome − live mid. Two-regressor OLS of `r` on standardised `p48` and `ppp`; SE clustered by game.

| Slice | Rung states | Games | Mean r (pts) | Pace slope (pts per SD) | t | Efficiency slope | t |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mid 10–90¢ | 2,463 | 20 | −5.3 | −3.3 ± 7.4 | −0.44 | +1.5 ± 5.5 | +0.28 |
| Over mid ≥ 85¢ | 1,375 | 19 | +0.6 | +3.1 ± 3.9 | +0.80 | +3.7 ± 4.6 | +0.81 |
| Over mid ≤ 15¢ (= NO Over at 85¢+) | 1,527 | 20 | +0.1 | −3.0 ± 2.5 | −1.20 | +1.3 ± 2.4 | +0.53 |
| Q2 | 1,477 | 20 | −3.7 | −5.0 ± 7.2 | −0.69 | +2.1 ± 5.7 | +0.38 |
| Q3 | 742 | 17 | −6.8 | +1.9 ± 9.0 | +0.21 | +3.3 ± 7.3 | +0.45 |
| Q4 | 244 | 16 | −10.4 | −7.7 ± 10.3 | −0.75 | −4.7 ± 10.3 | −0.46 |
| Dec 9–11 | 1,126 | 9 | −7.9 | −8.8 ± 8.9 | −0.98 | −2.6 ± 7.2 | −0.36 |
| Dec 12–14 | 1,337 | 11 | −3.1 | +4.1 ± 10.4 | +0.40 | +7.1 ± 6.9 | +1.03 |

**Stale-box check.** CLA-626 (a sibling brief that finished during this run) found that `poss_est_total` can lag the score when the ESPN box goes stale. One game there was 52 possessions short at Q3. I applied CLA-626's filter of 0.85 ≤ points per possession ≤ 1.35. It drops 29 rung states from one game, and every slope stays within 0.2 points of the table (mid band: pace −3.2 ± 7.4, efficiency +1.3 ± 5.6; `res_p3b_live_ols_stalefilter.json`). The half splits in §5.2 are counted from play-by-play, not from the live box, so the trap does not reach them.

Nothing is significant, and the signs change between the two date blocks. With 20 games, the SE of 7 points per SD rules out only large effects. My reading: the live Kalshi total mid already uses the information in possession pace, or what is left is too small to see on this tape. The −5.3 mean in the mid band (live overs hitting below their mid) is a 20-game cluster result that CLA-075 and CLA-612 also saw. It is not a pace effect.

### 5.2 Halftime: does first-half pace persist beyond the score? (walk-forward)

Per game: `h1p` and `h2p` = combined possessions in each half (box formula from play-by-play). `s1` = first-half points; `s2r` = regulation second-half points. `u1` = `h1p` minus its fitted value on the closing total (fitted on the training period only); `u2` is the same for the second half. Training: NCAAB games before Dec 5 (600), NBA before Dec 1 (130). Test: NCAAB Dec 5–23 (773), NBA Dec 1–25 (134).

- M0 (score-only halftime projection): `s2r = a + b·close + c·s1`.
- M1: M0 + `d·u1`.

| | NCAAB | NBA |
|---|---|---|
| Persistence corr(`u1`, `u2`), all games | **0.269** | 0.091 |
| SD of `u1` (possessions) | 5.10 | 4.72 |
| M1 `d` (H2 points per extra H1 possession) | **+0.199 ± 0.096 (t 2.09)** | +0.044 ± 0.251 (t 0.18) |
| M0 `c` (H2 points per H1 point) | +0.170 ± 0.048 | −0.062 ± 0.098 |
| Test RMSE M0 → M1 | 10.787 → 10.723 | 12.301 → 12.286 |
| Test MSE change (M1 − M0) | −1.36 ± 0.72 (t −1.9) | −0.36 ± 0.40 |
| NO Over close+15, test: hit / M0 p / M1 p | 83.4 / 83.2 / 83.3 | 78.4 / 82.1 / 81.9 |
| Brier M0 / M1 | 0.1001 / 0.1002 | 0.1131 / 0.1131 |
| NO Over close+15 with M0 p ≥ 0.85: n, hit, M0 p, M1 p | 507, **93.3**, 96.0, 96.0 | 80, 92.5, 93.6, 93.5 |
| NO Under close−15 with M0 p ≥ 0.85: n, hit, M0 p, M1 p | 418, 95.5, 95.3, 95.2 | 70, 95.7, 94.1, 94.1 |

My reading:
- In NCAAB, pace persists within a game and is worth about 0.2 points per possession of surprise: a 5-possession surprise (1 SD) moves the second half about 1 point. That is real in the box but too small to change a tail leg's probability. It matches CLA-607's halftime drive surplus, which was real in the box but Brier-null.
- **Over-tail overconfidence is the useful result.** A normal model of the second half puts 96% on NO Over close+15 in games where the leg hit 93.3% (507 games; binomial SE about 1.1, z ≈ −2.4). The Under tail is calibrated. The asymmetry comes from overtime (5.6% of NCAAB games) and late foul-fest endings, which add only to the upper tail. Any live NO Over booster has to be priced from the live Kalshi mid or an empirical tail table, never from a symmetric halftime model. CLA-617 and CLA-607 reached the same conclusion for NHL Poisson and NBA halftime re-prices.
- In the NBA, pace does not persist beyond the close (0.09). CLA-626 independently found H1→H2 persistence of 0.03 on 70 live NBA games, and remaining points following close rate × time. That is two separate NBA nulls. The NCAAB persistence result is new: CLA-626 had no NCAAB live box, and its NCAAB pregame result (tempo moves the total, leftover null) matches §3.1.

## 6. Tail-total boosters on Kalshi (NCAAB, research only)

Real Kalshi NCAAB total legs at last mid ≥ 85¢, last ask − mid < 2.5¢ (CLA-163 extract). SE clustered by game.

| Cell | Legs | Games | Hit | Mid | rl ± SE | One leg per game |
|---|---:|---:|---:|---:|---:|---|
| NO Over, all | 1,574 | 579 | 91.3 | 90.9 | +0.4 ± 1.2 | — |
| YES Over, all | 1,581 | 610 | 89.6 | 90.9 | −1.2 ± 1.2 | — |
| NO Over, fast third | 441 | 190 | 93.0 | 89.4 | +3.6 ± 1.8 | 190 games, +3.8 ± 2.0 |
| NO Over, middle third | 540 | 207 | 90.7 | 90.9 | −0.1 ± 1.8 | −2.4 ± 2.4 |
| NO Over, slow third | 593 | 182 | 90.6 | 92.0 | −1.4 ± 2.3 | +0.3 ± 2.4 |
| NO Over, flat line | 725 | 267 | 93.9 | 91.2 | +2.7 ± 1.4 | +2.0 ± 1.8 |
| NO Over, moved down ≥ 2 | 349 | 125 | 88.5 | 91.9 | −3.3 ± 3.3 | −0.6 ± 2.9 |
| NO Over, moved up ≥ 2 | 500 | 187 | 89.4 | 89.7 | −0.3 ± 2.2 | −0.9 ± 2.5 |
| NO Over, flat × fast | 175 | 79 | 96.6 | 89.9 | +6.7 ± 1.6 | see below |

The flat × fast cell (z 4.2 in-sample) is one of nine cells picked after the fact. Re-cut with the pace threshold fixed on Dec 3–9 games: +7.6 ± 1.6 on Dec 3–9, then **+5.3 ± 3.0** on Dec 10–23 (79 legs, 38 games), and **+3.8 ± 4.4** with one leg per game. It shrinks out of sample, as selected cells do. NCAAB is excluded from live tickets, so this is a shadow note only (`NCAAB_FASTFLAT_NO`). It sits next to CLA-163's lead that low-transition NO Over legs under-hit at 90¢+, which points the same way, and CLA-344's whistle NO Over tail lead.

## 7. Gate specification: how possession features meet steam, news and live state

The data supports **gating and re-quoting**, not shifting probabilities. Every gate below either forces a fresh quote or logs a shadow flag. None changes `p`.

### 7.1 Feature definitions (exact)

As-of means use only games whose slate date is strictly before the leg's slate date.

| Feature | Definition | Sport |
|---|---|---|
| `apl_o(T)` | Σ possession seconds / Σ timed possessions for team T on offence | NBA, NCAAB |
| `apl_d(T)` | the same for T's opponents (allowed) | NBA, NCAAB |
| `apl_exp(S, O)` | `apl_o(S) + apl_d(O) − L.apl` | NBA |
| `apl_g` | `(apl_exp(S,O) + apl_exp(O,S)) / 2` (CLA-163) | NBA |
| `apl_x` (NCAAB) | `(apl_o(H) + apl_d(A) + apl_o(A) + apl_d(H)) / 4`, both teams ≥ 5 prior games | NCAAB |
| `pace_third` | `slow` if `apl_g ≥ C_SLOW`, `fast` if `apl_g < C_FAST`, else `mid`. Production spec: cuts are the 1/3 and 2/3 quantiles of **game-level** `apl_g` (one value per game) over the trailing 21 days, recomputed nightly. Values measured here: leg-weighted Dec 3–25, 14.32 / 14.63 s; game-level slow cut on Dec 3–13, 14.620 s | NBA |
| `quote_age_min` | minutes from the leg's last Kalshi quote snapshot to tip (live: to now) | all |
| `kal_move` | last mid − mid at T−6 h (or at first quote if later) | all |
| `book_move` | Odds API 5M consensus (or DraftKings) total/spread change since our pool snapshot | all |
| `out_after_q` | count of teammates (minutes ≥ 20 per game prior) whose Out status appeared after the leg's last quote | all |
| `live_p48` | live per-team possessions per 48 = `poss_est_total / 2 × 2880 / elapsed_s` (NBA); per 40 with 2400 for NCAAB | NBA, NCAAB |
| `live_ppp` | live total points / `poss_est_total` | NBA, NCAAB |
| `h1_u` | first-half combined possessions − (α + β·close), α and β fitted on the trailing 30 days | NCAAB |
| `state_age_s` | now − `fetched_at` of the live state; `last_play_age_s` from the capture | live |

### 7.2 Gates (applied in this order, before any ticket build)

| Gate | Trigger | Action | Evidence |
|---|---|---|---|
| G0 freshness | pool snapshot older than 15 min, or any leg missing `quote_age_min` | rebuild pool / re-quote | runbook; CLA-607 |
| G1 stale quote | `quote_age_min > 120` | re-quote leg; if it cannot be re-quoted, drop it. **Priority 1 when `pace_third == slow`** (−5.8 ± 2.5 at > 6 h) | §4.3; CLA-607 −2.0 / −3.5 |
| G2 news after quote | `out_after_q ≥ 1`, or an Odds API 5M injury/news flag newer than the quote | re-quote; hold the leg 10 minutes if the book line moved and Kalshi has not (Kalshi lags 10–20 min, CLA-114) | §4.4; CLA-114, CLA-607 |
| G3 steam drift | `abs(kal_move) ≥ 0.02`, or `abs(book_move) ≥ 1.5` points on the same game's total or spread since the snapshot | re-quote only; trust the new mid | §4.2; CLA-113 |
| G4 live state staleness | `state_age_s > 90` or `last_play_age_s > 120` while status is "in"; or the scoreboard/play-by-play score mismatch flag is set; or `live_ppp` outside 0.85–1.35 (stale box possessions, CLA-626) | block live placement on that game until fresh; drop the live pace features for that state | CLA-124 stale-score trap; CLA-626 stale-box trap |
| G5 live tail pricing | live NO Over tail leg | price from the live Kalshi mid only. If our own halftime model is consulted, subtract 3 points from its NO Over probability and treat it as a veto input, never a source of p | §5.2 |
| S1 shadow `SLOW85` | NBA YES leg, 0.85 ≤ mid < 0.90, `pace_third == slow`, gates G1–G3 passed | log only, $0 | §4.5 |
| S2 shadow `NCAAB_FASTFLAT_NO` | NCAAB NO Over total, mid ≥ 0.85, `apl_x` in the fast third, `abs(book_move) < 2` | log only (sport excluded from live) | §6 |
| S3 shadow `H1_PACE_SURPRISE` | NCAAB in-play, `abs(h1_u) ≥ 5` at halftime | log the M1 projection beside the live mid for forward Brier | §5.2 |

What possession features must **not** do:
- No pregame pace-based probability shift on any leg class (§3.1, §4.1, CLA-163).
- No pace-based correlation adjustment for same-game legs, or for Dabble 16-leg slips. CLA-348 measured pair correlation against the mid within ±0.02 with the pace surprise removed. Dabble slips stay at exactly 16 legs, chosen on mid calibration.
- No live probability shift on pace or efficiency (§5.1).

### 7.3 Timing

| Time (PT) | Step |
|---|---|
| Nightly 3:00 AM | recompute as-of `apl_*`, `tr_*`, pace-third cuts (trailing 21 days), `h1_u` fit (trailing 30 days) |
| T−6 h | record `mid_t6` per candidate leg (the reference for `kal_move`) |
| Every 5 min (Odds API 5M) | pull consensus totals/spreads and injury flags; compute `book_move` against the pool snapshot |
| NHL slates about 2:30 PM PT | goalie/injury reports land; G2 re-runs (pace is not an NHL input, §9) |
| T−30 min to placement | G0–G3 on every leg; re-quote everything older than 120 minutes |
| In-play | G4 every poll; G5 for any live tail leg; S3 at halftime |
| Post-game | write post-mortem rows (schema §8) with outcome, `rl`, the flags that fired, and the re-quote delta |

### 7.4 Pseudocode

```
for leg in pool:
    f = features(leg, asof=slate_date)          # §7.1, strictly prior games
    if pool.age_min > 15 or leg.quote_age_min is None:   return REBUILD
    actions = []
    if leg.quote_age_min > 120:                  actions.append(("REQUOTE", "G1", prio=1 if f.pace_third=="slow" else 2))
    if f.out_after_q >= 1 or news_newer_than_quote(leg):
        actions.append(("REQUOTE", "G2"))
        if book_moved(leg.game) and not kalshi_moved(leg): actions.append(("HOLD_10M", "G2"))
    if abs(f.kal_move) >= 0.02 or abs(f.book_move) >= 1.5: actions.append(("REQUOTE", "G3"))
    if leg.live:
        if state_age_s > 90 or last_play_age_s > 120 or score_mismatch: actions.append(("BLOCK", "G4"))
        if leg.is_tail_total and leg.side == "no" and leg.over:          leg.p_source = "live_mid"   # G5
    p = leg.mid_after_requote                    # never shifted by any CLA-627 feature
    shadow = shadow_flags(leg, f)                # S1..S3, $0
    emit(shadow_row(leg, f, actions, p, shadow))
```

The prototype in `CLA-627_scripts/cla627_pace_live_gate.py` implements this with the thresholds above. It was not executed in this runner.

## 8. Shadow output schema (`cla627.pace_live.leg.v1`)

One JSON line per candidate leg per evaluation, written to `research/claude_architect/reports/CLA-627_scripts/shadow/` (proposed path; not created).

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla627.pace_live.leg.v1` |
| `eval_ts` | ISO str | evaluation time (UTC) |
| `slate_date` | str | Pacific slate date |
| `sport` | str | `nba`, `ncaab` (others: `null` features) |
| `ticker`, `side` | str | Kalshi contract and side |
| `game_id` | str | ESPN event id |
| `mid`, `ask`, `width` | float | at evaluation |
| `mid_t6`, `kal_move` | float | §7.1 |
| `book_move`, `book_src` | float, str | `odds_api_5m` or `dk_espn` |
| `quote_age_min` | int | §7.1 |
| `out_after_q`, `news_ts` | int, ISO | §7.1 |
| `apl_g`, `tr_g`, `pace_third`, `cuts` | float, float, str, [float, float] | §7.1 |
| `live` | bool | in-play leg |
| `state_age_s`, `last_play_age_s`, `live_p48`, `live_ppp`, `h1_u` | float or null | §7.1 |
| `gates` | list of {`id`, `action`, `prio`} | G0–G5 that fired |
| `p_used` | float | the probability passed downstream (= re-quoted mid) |
| `p_source` | str | `requoted_mid`, `last_mid`, `live_mid` |
| `shadow` | list of str | `SLOW85`, `NCAAB_FASTFLAT_NO`, `H1_PACE_SURPRISE` |
| `shadow_p` | float or null | the shadow-model probability (for forward Brier), never used |
| `outcome`, `settled_ts` | int or null, ISO | filled post-game |
| `requote_delta` | float or null | re-quoted mid − pre-gate mid |

## 9. Other core sports: mapping and mirror tests (EE²)

| Sport | Possession-length analogue | What earlier work found | Status in this gate |
|---|---|---|---|
| NBA | seconds per possession, transition share | null vs mid at every pregame band (CLA-163, here); live null (here) | G1–G5, S1 |
| NCAAB | the same; overtime is the possession tail (CLA-348) | move absorbs pace; halftime persistence 0.27 but Brier-null | research only; S2, S3 |
| NFL | seconds per play / no-huddle rate | early line moves pass through, late moves do not (CLA-594); pressure × steam null | not measured here; G1–G3 apply unchanged |
| NCAAF | plays per game | bowl closes contaminated (CLA-062) | not measured; G1–G3 apply |
| NHL | shot-attempt pace | live Poisson re-price calibrated at the pregame mid (CLA-617); closes absorb crew (CLA-620) | pace not an input; G1–G4 apply |
| MLB | pitches per plate appearance / time between pitches | the MLB total is a median (CLA-191) | not measured; G1–G3 apply |

**Mirror (inverse) tests run here.**
- Pace against NO legs as well as YES legs: NO 85¢+ legs flat in every cell (§4.5).
- Under tail as well as Over tail at halftime: the Under is calibrated and the Over overconfident (§5.2).
- Efficiency as the mirror of pace in live states: both null (§5.1).

**Second-order book reaction.** In NCAAB the open under-weights pace and the move corrects it (§3.1). If books open sharper over the season, the stale-quote penalty in slow games should shrink. The nightly job should track the `apl_x`-vs-move correlation per week as a monitor, not as a signal.

## 10. Promotion criteria

Nothing is promoted by this report. A lead moves from shadow to a Blaine-approval request only if all of these hold:

1. **Forward sample:** at least 400 legs from at least 60 distinct games, all on slates after the lead was frozen (2026-12-28). The sealed Dec 27+ holdout is opened only through the approved Backtest 05 process.
2. **Effect:** game-clustered forward t ≥ 3.0 for `hit − mid` (the runbook bar), with the same sign in each half of the forward window.
3. **Brier:** forward walk-forward Brier of the shadow probability beats the mid, game-clustered t ≥ 2.0.
4. **Band check:** SLOW85 must also show a non-negative effect at 90¢+, or carry a stated mechanism for why the effect stops at 90¢.
5. **Placed-leg check:** no worse result on placed ticket legs (`data/real_kalshi_combos.jsonl` leg grades) than on tracked legs.
6. **Ledger:** every variant counted in the multiple-testing ledger (§11). Holm at family-wise 5% across the CLA-163/253/348/627 possession family applies.
7. **Paper first:** single-contract paper test, then Blaine's yes. NCAAB leads stay research only while live tickets exclude NCAAB.

The **gates** G1–G5 are not new probability models. They repeat CLA-607/CLA-608 rules with a pace-based re-quote priority added, so they can go to Blaine for review as operational guidance at any time.

## 11. Multiple-testing ledger (this brief)

| Block | Looks | Largest \|z\| | Passes Holm (about 120 looks, needs \|z\| ≥ 3.6) |
|---|---:|---:|---|
| §3.1 game correlations (2 sports × 11 × 3 periods) | 66 (descriptive) | 3.9 (NCAAB move, a mechanism, not an edge) | n/a |
| §3.2 tail cells | 30 | about 2.7 (NBA slow × up) | no |
| §4 leg cells (steam, age, news, bands) | 36 | 2.9 (slow 85–90¢) | no |
| §4.6 `*PROT` | 6 | under 2 | no |
| §5.1 live OLS | 16 | 1.2 | no |
| §5.2 halftime | 4 | 2.4 (Over-tail overconfidence, a calibration finding) | no |
| §6 NCAAB Kalshi | 18 | 4.2 in-sample, 1.8 forward, 0.9 at one leg per game | no |

Running total for the possession family: CLA-163 (114 walk-forward tests), CLA-253, CLA-348 (14 cells) and CLA-627 (about 120 looks).

## 12. Limitations

- The live Kalshi tape covers 20 NBA games (Dec 9–14); live NCAAB states carry no box, so NCAAB live pace was tested only through the half splits against a model, not against a live market.
- DraftKings open/close from ESPN stands in for the Odds API 5M feed. The parquet could not be decoded in this runner.
- The half-split possession counts use the box formula, which runs about 2.5% high. The bias is constant across games, so slopes are unaffected.
- The pace thirds in §4 are game-level, so each cell has only 23–39 games. Every SE is clustered by game.
- No Dec 26 forward day was run for SLOW85: building Dec 26 as-of features needed a separate pass, and it is listed as the first forward step.
- The Python prototype was not executed.

## 13. Reproduction

All programs are in `CLA-627_scripts/README.md`. Files:

| File | Rows | Content |
|---|---:|---|
| `g627_ncaab.jsonl` | 1,373 | NCAAB game: as-of `apl_x`, `tr_x`, realised pace, DK open/close/final |
| `g627_nba.jsonl` | 264 | NBA game: the same from CLA-163 |
| `st627_nba.jsonl` | — | live NBA states Dec 9–14 with box possessions |
| `live627_tot.jsonl` | — | live Kalshi NBA total rungs joined to state |
| `live627_feat.jsonl` | 4,901 | filtered live rows with `p48`, `ppp`, `m`, `r` |
| `half627_ncaab.jsonl`, `half627_nba.jsonl` | 2,751 / 344 | per-half possessions and points |
| `ht627.jsonl` | 1,637 | half splits joined to close and as-of pace |
| `legs627.jsonl` | 8,750 | NBA Kalshi legs with pace, steam, quote age and news |
| `res_p1` … `res_p10` | — | every table in this report |
| `cla627_pace_live_gate.py` | — | gate and shadow-writer prototype (not executed) |
