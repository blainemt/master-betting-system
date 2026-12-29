# CLA-334 — Leg-selection rules: shot-attempt-to-SOG conversion, blocked and missed shots (NHL-01)

Claude Architect, Worker 4 · written 2026-12-27, 4:16–4:50 PM PT · research, spec and prototype only

Nothing here is promoted. No bet, RFQ, production edit, daemon restart or commit was made. No result for a
game on or after December 27, 2026 was opened. The rule set is `cla334.v1` and it is shadow-only.

Evidence tags: **[V]** computed in this brief (programs in `CLA-334_scripts/analysis_passes.md`), **[R]** reused
from an earlier brief (CLA-149, CLA-239, CLA-240 and others, named where used), **[P]** policy proposal that
needs Blaine's decision.

Terms used throughout:

- **Attempt**: a shot on goal (SOG), a missed shot, or a blocked shot. Shootouts are excluded.
- **Floor**: a YES leg on a low rung, here "1+ SOG". **Ceiling**: a NO leg on a high rung.
- **Claim**: the model's probability for the leg. **Gap**: hit rate minus claim, in points.
- **Conversion ratio**: the player's SOG share of his attempts (shrunk toward his prior season) divided by the
  average for his position. Below 0.986 is "LO", above 1.030 is "HI" (the CLA-149 cut points).
- **Attempts per game**: the player's shrunk as-of attempts per game (`att_pg` in the CLA-239 feed).
- Standard errors are clustered by date unless a line says "binomial".

---

## 1. Summary

**What to do with live tickets: nothing changes.** The topic produces no leg that can be placed today, and no
veto that survives a forward test.

1. **There is no venue for the one leg this topic calibrates.** The Kalshi series table lists 12 NHL series and
   none is a shots series; its 18 Protected series are all NBA or NFL [V]. Dabble's graded SOG lines are 1.5, 2.5 and 3.5, priced between 48%
   and 64% [V]. The only SOG leg the model prices at 90%+ is "1+ SOG", and nobody offers it.
2. **The 1+ SOG floor is calibrated but not special.** 1,002 legs over 44 dates (Nov 1–Dec 26): claim 92.8%,
   hit 92.8%, Brier 0.0661 [V]. A rung-2 floor does not exist: the highest production probability for 2+ SOG
   all season is 0.887 [V].
3. **A 95% class could not be picked in advance.** Choosing the probability threshold on earlier folds gave
   93.0% on the next fold (344 of 370) against 91.4% for the legs left out. Choosing a composite of probability,
   attempts and conversion the same way gave 92.3% (431 of 467) against 92.1% [V]. A composite with thresholds
   set on the whole sample hits 97.6% (243 of 249), but that number is in-sample and is registered here as a
   forward test, not a rule that has passed.
4. **Blocked and missed shots are how the floor loses.** Of 68 missed floors with play-by-play, 61 had at least
   one attempt and no shot on goal (mean 2.6 attempts: 1.2 blocked, 1.4 missed). Only 7 had zero attempts, and
   only 3 had short ice time [V]. So the post-mortem label is useful. The pre-game signal is weak: low-conversion
   players' floors hit 2.4 ± 1.7 points under claim, high-conversion players' floors 2.5 ± 0.9 over [V].
5. **SOG legs on different players are close to independent.** Teammates' floor misses correlate +0.016 ± 0.054
   (765 pairs); SOG residuals correlate +0.007 between teammates and −0.008 between opponents [V]. Caps on SOG
   legs per team are for single-event shocks, not for correlation.
6. **Dabble SOG legs are 60% legs.** 148 graded legs hit 60.1%; "Less 2.5" hit 53.8% (n 80). Production
   over-claims them (65.6%); the Dabble no-vig price is closer (57.4% claimed, 59.7% hit on priced Less legs)
   [V]. They belong on a 16-leg slip only if they outrank the backup on the Dabble price.
7. **Team level.** A team's own conversion rate says nothing about its goal tails. Shot volume and the
   opponent's block rate do (a team scores 2+ in 88.0% of games against low-block opponents and 76.4% against
   high-block ones), but no price is attached, so it is a shadow annotation on Kalshi team-total legs [V].

**Rules in one table** (detail in section 5):

| # | Rule | Status |
|---|---|---|
| R0 | No NHL player leg is added, removed or re-priced on a Kalshi ticket because of shot conversion | Holds today by construction |
| R1 | A SOG YES leg is only ever rung 1 (1+ SOG). Never 2+ as a floor | [V] no 90% claim exists above rung 1 |
| R2 | Tier CORE: min(production, blend) ≥ 0.93, attempts per game ≥ 5.5, conversion ratio ≥ 0.986, fresh, pre-game forecast | Shadow; in-sample 97.6%, forward test P1 |
| R3 | Tier WATCH: 0.90–0.93, or under 5.5 attempts, or LO conversion. Counts as a 91% leg | Shadow |
| R4 | HOLD: player's last game more than 14 days ago, or forecast stamped after puck drop | Guard [P] |
| R5 | One leg per player per ticket; at most 2 SOG legs per team-game and 3 per game | [P]; independence shown in 4.4 |
| R6 | When a cap binds, switch to a different player in another game. Never the same player's 2+ rung | Standing order |
| R7 | No SOG NO ceiling on Kalshi. Low-conversion players' ceilings are a blow-up risk on any venue | Standing order + [R] |
| R8 | Dabble 16: a SOG leg enters only on Dabble price rank; conversion flags are display only; no Less 2.5 filler | [V] thin, [P] |
| R9 | Team shot profile annotates Kalshi NHL team-total, total and spread legs; it never gates them | Shadow; forward test P3 |

**Decisions for Blaine** (none urgent):

- Whether to start the daily shadow file `cla334.rules.v1` (no cost; it runs off the CLA-239 feed).
- The dollar caps in 5.6, if a SOG market is ever listed.
- One set of SOG count caps. This brief proposes 3 SOG legs per game and 6 per Dabble slip; the sibling brief
  CLA-336 proposes 2 and 4. No evidence separates them. If one set is wanted, take the tighter one: it costs
  nothing while no venue lists the leg.
- Whether "no Less 2.5 SOG filler on Dabble" should be a builder rule now. My lean is yes: it costs nothing and
  the evidence, though thin, points one way.

---

## 2. Scope, data and method

**Scope.** NHL only (the topic is NHL-01 in `research/discovery/niche_micro_stats_catalog.md`, line 71). The
other five core sports have no shot-attempt-to-SOG construct. No soccer, tennis or UFC.

**Sources**, all JSON or JSONL extracts made by CLA-239 from NHL play-by-play, box scores and production
forecast files. No SQLite database, parquet file or network source was opened.

| File (`research/claude_architect/reports/…`) | Rows | Use |
|---|---:|---|
| `CLA-239_scripts/replay_compact.jsonl` | 21,996 skater-games | Official SOG, production pmf rungs, conversion ratio, opponent block index |
| `CLA-239_scripts/stage_a_games.jsonl` | 600 games | Per-skater SOG, missed, blocked by opponent, blocked by teammate, goals |
| `CLA-239_scripts/stage_b_asof.jsonl` | 22,319 | As-of player and team sums (strictly earlier games) |
| `CLA-239_scripts/box_rows_all.jsonl` | 22,032 | Team, ice time |
| `CLA-239_scripts/dabble_sog_replay.jsonl` | 148 | Graded Dabble SOG legs, Oct 28–Dec 17 |
| `CLA-239_scripts/shadow_nhl01_2026-12-27.jsonl` | 323 | Today's pre-game feed (worked examples) |
| `data/prewarm_pool/pool_20261227T0853.json` | 593 legs | Today's pre-game Kalshi pool (which NHL legs exist) |
| `research/discovery/gb145_rfq_experiments/series_table.json` | — | Kalshi NHL series list |

**Leak control.** Every feature is built from games before the game predicted (CLA-239 stage B, tested there
with a future-game canary). The production pmf carries `features_asof` earlier than the slate date on every
row. On 21 slates the forecast file is stamped at or after puck drop; results are shown for all rows and for
the 622 floors whose file was stamped before the start.

**Walk-forward design.** Folds by date: F1 Nov 1–13, F2 Nov 14–25, F3 Nov 26–Dec 9, F4 Dec 10–22, H Dec 26
(one unseen slate; no games Dec 23–25). Anything chosen for a fold is chosen on earlier folds only. Fixed-cell
tables are labelled in-sample where their cut points were set after seeing the data.

**What ran.** `python3`, `duckdb` and `jq -f` are refused in this worker session. All analysis and the rule
stage ran as inline `jq`. The Python port in `CLA-334_scripts/` is unexecuted.

**Limits that shape every number.** One season, 44 dates. No priced 90%+ SOG leg exists anywhere, so floor
results are against the model's claim, not against an ask. December 26 adds 41 floors.

---

## 3. Definitions

| Name | Definition (as-of, earlier games only) |
|---|---|
| `att_pg` | `(8·a0 + A) / (8 + n)`: attempts per game, shrunk to the prior-season rate `a0` with weight 8 games |
| `blocked_share`, `missed_share` | `(400·b0 + B) / (400 + A)` and `(800·m0 + M) / (800 + A)`; blocked includes teammate blocks |
| `conv_ratio` | `(1 − blocked − missed, shrunk) / (1 − position blocked − position missed)`; LO < 0.986, HI > 1.030 |
| `opp_block_idx` | Opponent's blocks per attempt faced (teammate blocks removed), shrunk with weight 600, over the league rate |
| `p_prod`, `p_blend` | Production v3 probability of the rung; 50/50 blend of production and the attempt-decomposition twin |
| `p_min` | `min(p_prod, p_blend)` for rung 1 |
| Floor leg | Tightest rung with `p_prod ≥ 0.90`. On all 1,002 such rows the rung is 1 |
| Miss classes | `MISS_VOLUME`: attempts < rung. `MISS_CONV_*`: attempts ≥ rung but official SOG < rung, split BLOCKED (no missed shots), MISSED (no blocks), MIXED |
| `toi_short` | Ice time under 70% of the player's mean over his earlier games (five or more needed). Known only after the game |

---

## 4. Evidence

### 4.1 Which legs exist [V]

- Kalshi NHL series in the series table: `KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTOTAL`, `KXNHLTEAMTOTAL`, `KXNHLPTS`,
  `KXNHLGOAL`, `KXNHLAST`, `KXNHL1P`, `KXNHL1PSPREAD`, `KXNHL1PTOTAL`, `KXNHLF10G`, `KXNHLFIRSTGOAL`. No shots
  series. The table's 18 Protected series are 10 NBA and 8 NFL; this morning's pool shows the same (no NHL
  Protected ticker).
- This morning's pre-game pool (8:53 AM PT) holds 32 NHL legs: 15 spread NO, 11 team-total NO, 6 team-total YES.
  No NHL player leg.
- Under the standing orders a YES player prop must be Protected, and player NO ceilings are out. So no NHL
  player leg is eligible on a Kalshi ticket today, with or without this topic.
- Dabble: 148 graded SOG legs, lines 1.5 (53 legs), 2.5 (84) and 3.5 (11). Dabble no-vig prices on the 82
  priced legs run from 0.475 to 0.638.

### 4.2 The 1+ SOG floor: calibration by band and fold [V]

All floors, Nov 1–Dec 26, 44 dates:

| Set | n | Claim | Hit | Gap ± SE | Brier | Brier of a constant |
|---|---:|---:|---:|---:|---:|---:|
| All floors | 1,002 | 92.8% | 92.8% | +0.06 ± 0.78 | 0.0661 | 0.0667 |
| Forecast stamped before start | 622 | 92.8% | 93.2% | +0.44 ± 0.85 | 0.0623 | — |

By `p_min` band:

| `p_min` | n | Claim | Hit | Gap ± SE | Brier | F1 | F2 | F3 | F4 | H (Dec 26) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 0.90 (blend below the bar) | 112 | 90.6% | 91.1% | +0.5 ± 2.0 | 0.0811 | 94.7 (19) | 89.5 (38) | 91.9 (37) | 91.7 (12) | 83.3 (6) |
| 0.90–0.93 | 518 | 91.7% | 90.5% | −1.1 ± 1.0 | 0.0859 | 90.7 (151) | 89.9 (139) | 89.9 (139) | 93.8 (64) | 88.0 (25) |
| 0.93–0.96 | 310 | 94.6% | 96.1% | +1.5 ± 1.2 | 0.0376 | 98.9 (94) | 96.6 (88) | 91.5 (82) | 97.2 (36) | 100 (10) |
| 0.96 and up | 62 | 96.5% | 98.4% | +1.8 ± 1.6 | 0.0162 | 100 (18) | 96.3 (27) | 100 (15) | 100 (2) | — |

Reading: the production probability ranks these legs correctly and is calibrated within about a point in each
band. The blend adds nothing on floors (Brier 0.0662 against 0.0661). The 0.93–0.96 band fell to 91.5% in F3,
so a band's season average is not a floor on any one fortnight.

Other rungs: no row all season has a rung-2 production probability of 0.90 (maximum 0.887). Rung 2 at 0.85+
hit 89.2% against an 86.2% claim (n 65); at 0.80+ it hit 83.7% against 83.4% (n 221). Rung 1 at 0.85–0.90 hit
88.0% against 87.4% (n 1,384).

By position (one look, not a rule): defensemen 96.3% against a 92.4% claim (n 134); forwards 92.3% against
92.8% (n 868).

### 4.3 Can a 95% class be chosen in advance? [V]

**Probability threshold only.** For each test fold, take the smallest threshold in 0.90–0.96 whose legs on all
earlier folds number 100+ and hit 95%+.

| Test fold | Threshold chosen | On earlier folds | Inside: n, claim, hit | Outside: n, claim, hit |
|---|---:|---|---|---|
| F2 | 0.91 | 200 legs, 96.0% | 192, 94.0%, 92.7% | 100, 90.8%, 92.0% |
| F3 | 0.92 | 298 legs, 95.6% | 130, 94.3%, 91.5% | 143, 91.0%, 90.9% |
| F4 | 0.93 | 324 legs, 96.3% | 38, 94.4%, 97.4% | 76, 91.7%, 93.4% |
| H | 0.93 | 362 legs, 96.4% | 10, 94.7%, 100% | 31, 91.5%, 87.1% |
| Pooled | | | **370 legs, 344 hits, 93.0%** | **350 legs, 320 hits, 91.4%** |

**Composite.** Same procedure over a grid of `p_min` (0.90–0.95), attempts per game (none, 5.0, 5.5, 6.0) and
the conversion gate (none, ≥ 0.986); among combinations with 100+ earlier legs at 95%+, take the one that keeps
the most legs.

| Test fold | Combination chosen | On earlier folds | Inside: n, claim, hit | Outside: n, claim, hit |
|---|---|---|---|---|
| F2 | p ≥ 0.90, attempts ≥ 5.0 | 228, 96.1% | 226, 93.4%, 92.0% | 66, 91.1%, 93.9% |
| F3 | p ≥ 0.90, attempts ≥ 5.5 | 341, 96.5% | 155, 93.6%, 91.0% | 118, 91.3%, 91.5% |
| F4 | p ≥ 0.91, conversion ≥ 0.986 | 382, 95.0% | 60, 93.4%, 98.3% | 54, 91.8%, 90.7% |
| H | p ≥ 0.90, attempts ≥ 5.5 | 566, 95.1% | 26, 93.0%, 88.5% | 15, 91.0%, 93.3% |
| Pooled | | | **467 legs, 431 hits, 92.3%** | **253 legs, 233 hits, 92.1%** |

Neither procedure delivered 95% forward. The threshold version separated by 1.6 points (binomial z about 0.8);
the composite did not separate at all. The selections look good on the past because the first fold ran hot
(F1 floors at 0.93+ hit 99.1%).

**Fixed composite, thresholds set on the whole sample (in-sample).** `p_min ≥ 0.93`, attempts per game ≥ 5.5,
conversion ratio ≥ 0.986:

| Set | n | Dates | Claim | Hit | Gap ± SE | Brier | F1 | F2 | F3 | F4 | H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CORE | 249 | 43 | 95.0% | 97.6% (243) | +2.59 ± 0.86 | 0.0243 | 98.7 (77) | 97.5 (79) | 95.4 (65) | 100 (24) | 100 (4) |
| Rest | 753 | 44 | 92.0% | 91.2% (687) | −0.78 ± 0.97 | 0.0799 | 92.7 (205) | 90.6 (213) | 89.9 (208) | 93.3 (90) | 89.2 (37) |
| `p_min ≥ 0.93` alone | 372 | 43 | 94.9% | 96.5% | — | 0.0340 | 99.1 (112) | 96.5 (115) | 92.8 (97) | 97.4 (38) | 100 (10) |

Without F1: CORE 167 of 172 (97.1%), rest 497 of 548 (90.7%). CORE supplies 5.8 legs per date on average
(range 1–15); all floors, 22.8 per date (3–51).

How far to trust this: the CORE gap over its own claim is 2.6 points at z 3.0, but the three cut points were
chosen after looking at this sample and about 75 cells were examined in the brief (4.9). It is the hypothesis
to test forward (section 10, P1), with the cut points now frozen.

### 4.4 Independence [V]

Correlation of outcomes between two different players, by how the pair is related. "Cross-game" pairs on the
same date are the placebo.

| Outcome (rows from Nov 1 with a production pmf) | n | Base rate | Same team | Opponents, same game | Cross-game, same date |
|---|---:|---:|---|---|---|
| Floor miss (1+ SOG, `p_prod ≥ 0.90`) | 1,002 | 7.2% | +0.016 ± 0.054 (765 pairs) | −0.030 ± 0.036 (705) | −0.003 ± 0.008 (14,310) |
| Zero SOG, production mean ≥ 1.5 | 4,956 | 14.7% | +0.010 ± 0.007 (17,126) | −0.003 ± 0.008 (18,204) | −0.001 ± 0.002 (327,244) |
| SOG residual `(y − mean) / √mean` | 11,736 | — | +0.007 ± 0.003 (98,566) | −0.008 ± 0.004 (104,347) | −0.000 ± 0.001 (1.83 M) |
| Over the line nearest the mean | 11,736 | 44.6% | +0.002 ± 0.003 | −0.007 ± 0.003 | −0.001 ± 0.001 |
| Ceiling miss (tightest NO rung at 0.90+) | 11,768 | 6.4% | −0.002 ± 0.003 (99,107) | −0.002 ± 0.003 (104,914) | −0.000 ± 0.001 (1.84 M) |

Reading: teammates' shot counts move together very slightly and opponents' move apart very slightly, as a
shot-share story would predict, and both effects are under 0.01. For two teammates' floors at a 7.2% miss rate,
a correlation of +0.016 moves the chance both miss from 0.52% to 0.62%; at the top of the error band (+0.12)
it is 1.3%. Multiplying probabilities is a fair approximation for SOG legs on different players.

What this does not cover: two legs on the same player (CLA-282 found stacked same-player legs 3.8 points under
[R]), and a SOG leg paired with a points or total leg from the same game (not tested here).

Two sibling briefs written the same afternoon measured overlapping things independently [R]:

- CLA-336 found a 0.02 ± 0.05 correlation between same-game 90%+ SOG floors and 94.0% against a 92.9% claim on
  654 pre-game floors, in line with the numbers above.
- CLA-335 found teammates' SOG legs in the Dabble band correlate 0.008 ± 0.004, also in line. It also found that
  teammates' **points NO** legs correlate 0.13 ± 0.03 after adjusting for price. Independence is a property of
  shot counts; it does not carry over to points legs on the same team.

How often several floors sit on one team: of 474 team-games with a floor, 175 have one, 152 two, 113 three,
34 four or more.

### 4.5 How floors miss, and what predicts it [V]

961 floors have play-by-play (Nov 1–Dec 22, 43 dates): claim 92.8%, hit 92.9%, 68 misses.

| Miss type | Count | Share of misses | Detail |
|---|---:|---:|---|
| Zero attempts (`MISS_VOLUME`) | 7 | 10% | Every volume miss was a zero-attempt game |
| Attempts but no SOG (`MISS_CONV_*`) | 61 | 90% | Mean 2.61 attempts: 1.21 blocked, 1.38 missed |
| — one attempt / two / three or more | 21 / 16 / 24 | | |
| — blocked only / missed only / mixed | 9 / 16 / 36 | | |
| Short ice time (any type) | 3 of 67 known | 4% | Against 9 of 889 hits (1%) |

Hits average 5.96 attempts and 3.05 SOG; 16.8% of hits finished on exactly one SOG. The 12 floors with short
ice time hit 75.0% against 93.2% for the other 944, but ice time is known only afterwards.

So the floor is lost to blocks and misses, not to benchings or shotless nights. Whether that can be seen
coming:

| Pre-game class | n | Claim | Hit | Zero-attempt | Conversion miss | Gap ± SE |
|---|---:|---:|---:|---:|---:|---:|
| Conversion LO (< 0.986) | 337 | 92.3% | 89.9% | 1.8% | 8.3% | −2.43 ± 1.70 |
| Conversion MID | 230 | 92.8% | 92.6% | 0.4% | 7.0% | −0.16 ± 1.64 |
| Conversion HI (> 1.030) | 394 | 93.2% | 95.7% | 0.0% | 4.3% | +2.52 ± 0.85 |
| Opponent block index LO (< 0.97) | 304 | 92.8% | 94.1% | 0.7% | 5.3% | +1.27 ± 1.24 |
| Opponent block index MID | 410 | 92.7% | 91.5% | 1.0% | 7.6% | −1.22 ± 1.30 |
| Opponent block index HI (> 1.03) | 247 | 92.9% | 93.9% | 0.4% | 5.7% | +1.03 ± 1.30 |
| Attempts per game under 4.5 | 85 | 91.0% | 91.8% | 1.2% | 7.1% | +0.73 ± 3.15 |
| 4.5–5.5 | 299 | 91.6% | 89.3% | 1.3% | 9.4% | −2.30 ± 1.58 |
| 5.5–6.5 | 308 | 92.6% | 94.5% | 0.6% | 4.9% | +1.86 ± 1.36 |
| 6.5 and up | 269 | 94.8% | 95.5% | 0.0% | 4.5% | +0.71 ± 1.11 |

- **Player conversion** orders the floors the way the mechanism says: conversion misses fall from 8.3% to 4.3%
  from LO to HI. The HI-minus-LO gap contrast is about 5 points. This repeats the CLA-239 `HICONV_FLOOR` flag
  (+2.07 ± 1.02, n 263 [R]) on a wider cell and the same data, so it is not new evidence.
- **Opponent block index** does nothing for floors (non-monotone, all within 1.3 SE). CLA-240 reached the same
  verdict at 90%+ [R].
- **Attempts per game** at 5.5 splits 95.0% (n 577) from 89.8% (n 384), but by fold the upper group ran 97.8,
  95.2, 90.6, 97.2 and the lower 88.0, 89.0, 92.1, 90.7: the order flipped in F3.

### 4.6 Ceilings and the right tail [R]

From CLA-239, unchanged: production NO ceilings on low-conversion players hit 1.65 ± 0.48 points under claim
over Nov 14–Dec 22 (n 3,119), with the contrast against other ceilings shrinking by fold (−2.7, −2.1, −0.8) and
+0.2 on December 26 (n 139). Production under-predicts the SOG of the lowest-conversion bin by about 11%
(CLA-149). The practical reading: a high-attempt, low-conversion shooter is where a SOG blow-up is
under-forecast, so his ceiling is the wrong leg to sell. It does not make his over a bet: no priced right-tail
SOG leg has been graded.

### 4.7 Kalshi legs that do exist [R], and team goal tails [V]

**Player points legs** (`KXNHLPTS`, tracked, ask ≥ 90c, CLA-149): all 597 legs hit 91.6% against a 92.5% ask.
By conversion class the gap to the ask is −1.8 ± 2.3 (LO), −0.5 ± 1.5 (MID), −0.3 ± 2.1 (HI): null. By
opponent block class it was −4.4 ± 2.1, +0.6 ± 2.0, +2.2 ± 1.2; CLA-240 carried that forward and it failed its
December 26 day. These legs are also not eligible under the standing orders (YES is not Protected; NO is a
ceiling).

**Game totals** (CLA-149): over 9.5 goals happened in 31 of 369 games; by team conversion class 11 of 83, 9 of
151, 11 of 135. Null. The NO Over 9.5 booster keeps its goalie, xG and referee filters and gains nothing here.

**Team goals** (new; 748 team-games, 50 dates, Nov 1–Dec 22, goals from play). Overall: 3.13 goals, one goal
or fewer in 18.0%, six or more in 8.8%.

| As-of tercile | n | Goals | SOG | ≤ 1 goal | ≥ 6 goals |
|---|---:|---:|---:|---:|---:|
| Expected SOG low (< 25.8) | 249 | 2.82 | 25.6 | 24.1% | 6.4% |
| Expected SOG mid | 249 | 2.92 | 27.0 | 20.1% | 5.6% |
| Expected SOG high (≥ 28.6) | 250 | 3.64 | 29.9 | 10.0% | 14.4% |
| Own conversion low (< 0.475) | 249 | 3.02 | 27.3 | 18.5% | 8.0% |
| Own conversion mid | 249 | 3.17 | 27.5 | 19.7% | 10.4% |
| Own conversion high (≥ 0.487) | 250 | 3.19 | 27.7 | 16.0% | 8.0% |
| Opponent block rate low (< 0.238) | 249 | 3.33 | 28.9 | 12.0% | 10.8% |
| Opponent block rate mid | 249 | 3.10 | 27.6 | 18.5% | 8.4% |
| Opponent block rate high (≥ 0.254) | 250 | 2.95 | 26.0 | 23.6% | 7.2% |

Expected SOG is the team's SOG for per game times the opponent's SOG allowed per game, over the league mean.
Tercile cuts use the whole window, so the table is descriptive.

- A team's own conversion rate carries no information about either tail.
- Volume and the opponent's block rate both move the "team scores 2+" rate by 12–14 points (binomial z about
  3.4 for the block split). Teams that block a lot also allow fewer shots (26.0 against 28.9), so this is
  largely opponent defensive quality, which the team-total price already reflects: this morning's "over 1.5"
  asks ran from 86c to 92c against an 82% base rate.
- Placed Kalshi team-total legs exist for one graded slate (December 26), so a test against the ask is not
  possible yet. It is forward test P3.

### 4.8 Dabble SOG legs [V]

148 graded legs, 15 dates (Oct 28–Dec 17):

| Set | n | Hit | Production claim | Gap ± SE | Brier (production / blend / constant) |
|---|---:|---:|---:|---:|---|
| All | 148 | 60.1% | 65.6% | −5.5 ± 7.1 | 0.2574 / 0.2477 / 0.2397 |
| Less | 116 | 59.5% | 67.4% | −8.0 ± 8.5 | 0.2652 / 0.2536 / 0.2410 |
| More | 32 | 62.5% | 58.9% | +3.6 ± 7.9 | 0.2294 / 0.2261 / 0.2344 |
| Less 1.5 | 25 | 68.0% | 61.0% | | |
| More 1.5 | 28 | 57.1% | 59.3% | | |
| Less 2.5 | 80 | 53.8% | 68.8% | | |
| Less 3.5 | 11 | 81.8% | 71.6% | | |
| `p_min` under 0.60 | 58 | 60.3% | 56.8% | +3.5 ± 6.1 | |
| `p_min` 0.60–0.70 | 67 | 59.7% | 68.5% | −8.8 ± 10.3 | |
| `p_min` 0.70–0.80 | 22 | 63.6% | 78.7% | −15.1 ± 5.1 | |

Against the Dabble no-vig price (82 priced legs, 9 dates): Less hit 59.7% against a 57.4% price (Brier 0.2391;
production 0.2427); More hit 65.0% against 60.1% (n 20).

- Both model versions score worse than a constant on Less legs, and a higher model probability did not mean a
  higher hit rate. This matches the wider Dabble finding that the market price is the calibrated number
  (CLA-088, CLA-111 [R]).
- The low-conversion flag does not rescue Less legs: flagged 63.8% (n 47), unflagged 56.5% (n 69) (CLA-239 [R]).
- No graded Dabble SOG leg was priced above 64%. On a 16-leg slip a SOG leg is a weak leg by construction.

### 4.9 Ledger of looks in this brief

| Pass | Cells examined | Thresholds fixed before looking? |
|---|---:|---|
| A pair dependence | 15 (5 outcomes × 3 pair types) | Yes |
| B miss attribution and class tables | 12 | Conversion cuts from CLA-149; block and attempt cuts set here |
| D probability bands, rung 2, position | 10 | Bands set here as round numbers |
| E walk-forward threshold | 4 folds | Procedure fixed before running |
| F walk-forward composite | 4 folds, 48-combination grid | Procedure fixed before running |
| Fixed composite | 1 | No: set after B and D |
| C Dabble | 17 | Bands set here |
| T team goals | 18 (3 features × 3 terciles × 2 tails) | Terciles on the window |

About 75 cells and one in-sample composite. Nothing in this brief clears a multiple-testing bar; the two
walk-forward procedures are the honest read.

---

## 5. Rule set `cla334.v1`

### 5.1 What the topic may and may not do

- It may label a 1+ SOG YES leg CORE, WATCH, HOLD or BELOW_BAR, label a missed SOG leg after the game, and
  annotate NHL team legs with the team shot profile.
- It may not add a leg to a live ticket, remove one, move a probability, or change a stake. Every shadow row
  carries `action: "NONE"`, `gate_decision_changed: false`, `max_stake_change_usd: 0`.

### 5.2 Inclusion thresholds for a SOG YES floor (dormant until a venue lists 1+ SOG)

| Check | Threshold | Basis |
|---|---|---|
| Rung | 1 only | No 0.90 claim exists at rung 2 (max 0.887) [V] |
| `p_min = min(p_prod, p_blend)` | ≥ 0.93 for CORE; 0.90–0.93 is WATCH; under 0.90 is BELOW_BAR | 4.2 |
| Attempts per game | ≥ 5.5 for CORE | 4.5; unstable by fold |
| Conversion ratio | ≥ 0.986 for CORE (not LO) | 4.5 |
| Fresh | Last game within 14 days and no `STALE_PLAYER_WINDOW` flag; else HOLD | Guard [P]; not testable on this sample |
| Pre-game forecast | Production file stamped before puck drop; else HOLD | Leak control |
| Price, once listed | Leg probability is `min(p_min, mid)`; the mid must itself clear the requested floor; quote width under 5c | Mid is the calibrated number on Kalshi (CLA-103, CLA-125, CLA-274 [R]) |
| Kalshi | Protected series only (standing order). A plain SOG YES series would not qualify | Standing order |
| Goalies and lines | The existing T-90 and confirmed-goalie gate applies unchanged | BP-85 |

Planning hit rates: CORE 95% (its claim; the in-sample 97.6% is not to be used for sizing), WATCH 91%.

### 5.3 Vetoes

| Veto | Scope | Basis |
|---|---|---|
| V1. SOG YES at rung 2 or higher as a floor | All venues | [V] |
| V2. SOG NO ceiling on Kalshi | Kalshi | Standing order (no player NO ceiling traps) |
| V3. Selling the ceiling of a low-conversion, high-attempt shooter (`LOWCONV_CEILING`) | Any venue, shadow | [R] fading; blow-up risk |
| V4. HOLD rows (returning player, late forecast) | All venues | Guard [P] |
| V5. Dabble Less 2.5 SOG as filler | Dabble | [V] 53.8%, n 80; thin, [P] |
| V6. Using a conversion or block flag to promote or demote a Kalshi points, goals or assists leg | Kalshi | [R] null, and the legs are ineligible anyway |

### 5.4 Independence requirements

| Requirement | Value | Basis |
|---|---|---|
| I1. One leg per player per ticket, any market | Hard | CLA-282 stacked-leg shortfall [R] |
| I2. SOG legs from one team in one game | At most 2 | Correlation is near zero (4.4); the cap is for scratches, injuries and postponements |
| I3. SOG legs from one game | At most 3 | Same |
| I4. SOG legs per ticket | At most 3 on a Kalshi ticket, 6 on a Dabble slip | Supply is about 6 CORE legs per date |
| I5. WATCH-tier SOG legs | At most 1, and only on a 100x ticket; none on 250x, 500x, 1000x or Dabble 16 | A 91% leg costs more than it adds higher up the ladder |
| I6. SOG legs on different players in different games | Multiply their probabilities | Cross-game correlation −0.003 ± 0.008 |

### 5.5 Boosters and right-tail legs

- Tail-total and spread boosters (NHL NO Over 9.5, team "over 5.5" NO, spread NO) are not gated by any shot
  conversion or block field. The team shot profile is written beside them as an annotation.
- A team-total YES ("over 1.5") against a top-tercile blocking opponent is tagged `OPP_BLOCK_TOP` for forward
  test P3. No action.
- No right-tail SOG YES leg (4+, 5+, 6+) is proposed. There is no priced evidence, and the only finding points
  at avoiding the other side (V3).

### 5.6 Exposure caps in dollars [P]

These limit what one player or one game can cost a slate. They do not raise any ticket's win probability.
Example figures use an $80.00 slate.

| Cap | Proposed value | On an $80.00 slate |
|---|---|---|
| E1. One player, all his legs across the slate's tickets | 25% of slate stake (same as the CLA-326 proposal) | $20.00 |
| E2. All SOG legs from one game | 35% of slate stake | $28.00 |
| E3. Tickets holding a WATCH-tier SOG leg | 10% of slate stake | $8.00 |
| E4. Expected SOG misses per ticket (sum of 1 − `p_min` over its SOG legs) | 0.20 on Kalshi, 0.35 on Dabble 16 | 3 legs at 0.95 = 0.15; 6 = 0.30 |
| E5. When a cap binds | Switch to a different player in another game; never the same player's 2+ rung | Standing order |

### 5.7 By product

| Product | SOG legs allowed | Notes |
|---|---|---|
| Kalshi 100x | 0 today (no series). If a Protected SOG series lists: up to 3 CORE, or 2 CORE + 1 WATCH | Protected Picks on; mid ≥ requested floor |
| Kalshi 250x, 500x, 1000x | 0 today. If listed: up to 3 CORE, no WATCH | Same |
| Any Kalshi ticket | NHL game legs carry the team shot annotation only | R9 |
| Dabble 16 | Exactly 16 legs. A SOG leg enters only if its Dabble no-vig price outranks the backup. No Less 2.5 filler. One leg per player. If a 0.5 line is ever offered: up to 6 CORE legs under I2–I3 | 4.8 |

### 5.8 Combo multiplier efficiency

`e = ln(ask) / ln(hit rate)`. Above 1, the leg adds more multiplier than miss risk.

| Leg | Planning hit rate | Break-even ask | `e` at a 95c ask | `e` at a 97c ask |
|---|---:|---:|---:|---:|
| CORE at its claim | 0.950 | 95c | 1.00 | 0.59 |
| CORE at the in-sample rate (not for sizing) | 0.976 | 97.6c | 2.11 | 1.25 |
| WATCH | 0.912 | 91c | 0.56 | 0.33 |

- A 1+ SOG leg at 95c multiplies a ticket by 1.053. Three of them give 1.166x. Reaching 100x from such legs
  alone would take 90 of them. They are anchors, never the source of the multiplier.
- A ticket with three CORE anchors at their claims keeps 0.95³ = 85.7% of its other legs' win probability, so
  the other legs must supply 85.7x of a 100x target.
- Every added leg also pays about half the spread (CLA-295 [R]). A WATCH leg at 95c is a losing add at any
  ladder.

---

## 6. Worked examples (pre-game information only; no December 27 outcome was opened)

The rule stage ran on today's CLA-239 feed (323 players): 48 have `p_min ≥ 0.85`; 6 are CORE, 10 WATCH, 1 HOLD,
31 BELOW_BAR. Output: `CLA-334_scripts/shadow_rules_2026-12-27.jsonl`. The corrected stage (7.3) gives the same
rows.

| Player | Game | `p_prod` | `p_blend` | Att/gm | Conv. | Tier | Reasons | Team / game rank | Within caps |
|---|---|---:|---:|---:|---:|---|---|---|---|
| Leon Draisaitl | EDM v CBJ | 0.9606 | 0.9583 | 6.64 | 1.016 | CORE | — | 1 / 1 | yes |
| Zach Werenski | CBJ v EDM | 0.9348 | 0.9401 | 7.13 | 1.088 | CORE | — | 1 / 2 | yes |
| Connor McDavid | EDM v CBJ | 0.9431 | 0.9392 | 5.23 | 1.096 | WATCH | attempts under 5.5 | 2 / 3 | yes |
| Evan Bouchard | EDM v CBJ | 0.9131 | 0.9193 | 6.42 | 1.015 | WATCH | `p_min` under 0.93 | 3 / 4 | **no** |
| Jason Robertson | DAL v MTL | 0.9388 | 0.9417 | 6.10 | 1.057 | CORE | — | 1 / 1 | yes |
| Wyatt Johnston | DAL v MTL | 0.9350 | 0.9308 | 5.73 | 0.988 | CORE | — | 2 / 2 | yes |
| Matthew Schaefer | NYI v OTT | 0.9503 | 0.9466 | 7.87 | 1.032 | CORE | — | 1 / 1 | yes |
| Cutter Gauthier | ANA v COL | 0.9608 | 0.9648 | 7.74 | 1.008 | CORE | — | 1 / 1 | yes |
| Cale Makar | COL v ANA | 0.9332 | 0.9190 | 6.56 | 1.037 | WATCH | `p_min` under 0.93 | 1 / 2 | yes |
| Beckett Sennecke | ANA v COL | 0.9184 | 0.9192 | 5.53 | 0.975 | WATCH | `p_min`, LO conversion | 2 / 3 | yes |
| Nathan MacKinnon | COL v ANA | 0.9169 | 0.9406 | 6.84 | 1.073 | WATCH | `p_min` under 0.93 | 2 / 4 | **no** |
| Jack Hughes | NJD v BOS | 0.9526 | 0.9563 | 7.30 | 0.951 | WATCH | LO conversion | 1 / 1 | yes |
| Timo Meier | NJD v BOS | 0.9133 | 0.9272 | 6.16 | 1.010 | WATCH | `p_min` under 0.93 | 2 / 3 | yes |
| David Pastrnak | BOS v NJD | 0.9175 | 0.9334 | 6.92 | 0.905 | WATCH | `p_min`, LO conversion | 1 / 2 | yes |
| Jimmy Snuggerud | STL v NYR | 0.9092 | 0.9033 | 4.97 | 0.960 | WATCH | `p_min`, attempts, LO conversion | 1 / 1 | yes |
| Dylan Holloway | STL v NYR | 0.9053 | 0.9031 | 4.84 | 1.011 | WATCH | `p_min`, attempts | 2 / 2 | yes |
| Connor Bedard | CHI v PHI | 0.9114 | 0.9233 | 5.91 | 0.983 | HOLD | last game 40 days ago | — | — |

### 6.1 A CORE leg: Leon Draisaitl 1+ SOG

`p_min` 0.9583, 6.64 attempts per game, conversion 1.016, last game 7 days ago, forecast stamped 12:00 AM PT
for a 3:00 PM PT start. All checks pass: CORE, rank 1 on his team and in his game. Venue: none. Action: none.
If a Protected SOG series listed him at a 95c mid with a tight quote, his leg probability would be
`min(0.9583, 0.95) = 0.95`, and the leg would add 1.053x.

### 6.2 A star who is not CORE: Connor McDavid

`p_min` 0.9392 clears the bar and his conversion is HI (1.096), but he attempts 5.23 shots a game. WATCH,
planning rate 91%. He is the example of why a name is not a floor: a pass-first star has less attempt cushion
than a volume defenseman like Werenski (7.13).

### 6.3 A high-volume shooter demoted for conversion: Jack Hughes

`p_min` 0.9563 and 7.30 attempts per game, but 28.5% of his attempts are blocked and 22.0% miss; conversion
0.951 is LO. WATCH. The same profile is why his SOG ceiling is the wrong leg to sell (V3): production mean and
attempt-based mean disagree most on players like this (Pastrnak today: 2.70 against 3.30).

### 6.4 A returning player: Connor Bedard

Probabilities clear 0.90, but his last game was 40 days ago and the feed flags a stale window. HOLD: no tier
until he has played.

### 6.5 A capped rung

Edmonton–Columbus has four eligible legs. Draisaitl and Werenski (CORE) and McDavid (WATCH) fill the game cap of
three; Bouchard is the third Edmonton leg and the fourth in the game, so he is out. His replacement is the next
leg from another game (Schaefer, Robertson or Gauthier), not "Draisaitl 2+ SOG": rung 2 has never carried a
0.90 claim.

The lint agrees. An illustrative 250x ticket holding Draisaitl, McDavid and Bouchard returns `FLAG` with
`SOG_TEAM_CAP` (three legs from one team) and `SOG_WATCH_CAP` (WATCH legs above 100x). An illustrative 100x
ticket with the three highest CORE legs (Gauthier, Draisaitl, Schaefer) returns `PASS`: 0.134 expected SOG
misses and a 0.872 chance all three hit.

### 6.6 The SOG block of a 16-leg Dabble slip, if a 0.5 line existed

Today's six CORE legs come from four games, at most two per team: all six fit I2–I4. At their claims the block
wins `0.9348 × 0.9583 × 0.9388 × 0.9308 × 0.9466 × 0.9608 = 0.712`, with 0.33 expected misses (inside the 0.35
budget). The lint run on that illustrative slip returns `PASS` with the same two numbers (0.7119 and 0.3299). The other ten legs come from the slip's usual price ranking. On the board Dabble actually offers
(lines 1.5–3.5 at 48–64%), the SOG block today is zero legs unless one outranks a backup on price.

### 6.7 A Kalshi ticket today

Today's placed tickets carry NHL spread NO legs (the `NYI3` contract is on 28 tickets; `MTL3` on 12; `CBJ3`,
`ANA3`, `BOS3` on 10 each) and two team-total contracts (`COL2`, `NJ2`, 8 tickets each). Under `cla334.v1`:

- No SOG leg exists to lint, and no leg is changed.
- "Colorado over 1.5" (91c ask, sharp 0.920 at 8:53 AM) is annotated with Anaheim's block index (1.037, above
  league) and "New Jersey over 1.5" (92c, 0.928) with Boston's (1.013). Neither is a veto. Against top-tercile
  blocking opponents teams were held to one goal or fewer in 23.6% of games, but that table has no price in it.
- Exposure: the `NYI3` spread leg sits on 28 tickets. That is a concentration question for the existing copy
  cap (CLA-269 [R]), not something this topic addresses.

### 6.8 Post-mortem labels on real misses

| Date | Player | Claim | Ice time | Attempts | Blocked | Missed | SOG | Label |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Nov 5 | Cale Makar (COL v NSH) | 0.925 | 26:54 | 8 | 5 | 3 | 0 | `MISS_CONV_MIXED` |
| Nov 27 | Sam Reinhart (FLA at WSH) | 0.922 | 22:34 | 6 | 4 | 2 | 0 | `MISS_CONV_MIXED` |
| Nov 4 | Sam Bennett (FLA v CHI) | 0.905 | 13:49 | 0 | 0 | 0 | 0 | `MISS_VOLUME` |

Makar's night is the typical miss: full ice time, eight attempts, none on net. It is variance in conversion, not
a selection error, and it should not lead to a rule against him. A run of `MISS_VOLUME` or `toi_short` labels
on one player would be a selection problem (role or health).

---

## 7. Prototype

### 7.1 What ran

| Piece | Ran? | How |
|---|---|---|
| Analysis passes A–F, T, C | Yes | Inline `jq`; bodies in `CLA-334_scripts/analysis_passes.md`; outputs `res_*.json` |
| Rule stage (`stage_r_rules.jq`) | Yes, on today's 323 feed rows | Inline `jq`; output `shadow_rules_2026-12-27.jsonl` (48 rows); a second inline run was byte-identical |
| Rule stage, corrected (`stage_r_rules_fixed.jq`) | Yes, on today's rows and on an 18-row fixture | Same 48 rows, tiers, reasons, ranks and 14 within-cap legs as the first version (compared field by field); see 7.3 |
| Post-mortem classifier (`stage_pm_classify.jq`) | Yes, on the 961 floor legs | 893 HIT, 7 `MISS_VOLUME`, 9 blocked-only, 16 missed-only, 36 mixed: matches 4.5 |
| Ticket lint (`stage_t_ticket_lint_v2.jq`) | Yes, on 15 fixture tickets and on three illustrative tickets built from today's rule rows | No real ticket carries a SOG leg, so there is nothing real to lint. The first lint file (`stage_t_ticket_lint.jq`) used the in-sample class rate for expected misses and had no miss budget; v2 uses `1 − p_min` and adds `SOG_MISS_BUDGET`. On the fixtures every verdict is the same under both; three already-flagged tickets gain the new flag |
| Python port and 23 unit tests | **No** | `python3` is refused in this session; the port is checked against the `jq` outputs only by reading |

### 7.2 Logic

```
rule_rows(feed_rows):                      # feed_rows = cla239.nhl01.v1 player rows for one slate
  for r in feed_rows where r.sog.rungs[0].p_prod is not null:
    p_min = min(rung1.p_prod, rung1.p_blend)
    skip if p_min < 0.85
    c_p90    = p_min >= 0.90
    c_p93    = p_min >= 0.93
    c_att    = att_pg >= 5.5
    c_conv   = conv_ratio >= 0.986
    c_fresh  = days_since_player_game <= 14 and "STALE_PLAYER_WINDOW" not in flags
    c_pregame = prod_generated_utc < start_utc
    tier = BELOW_BAR if not c_p90
           HOLD      if not (c_fresh and c_pregame)
           CORE      if c_p93 and c_att and c_conv
           WATCH     otherwise
    emit row (schema below) with reasons for each failed check
  rank CORE before WATCH, then by p_min descending, within team-game and within game
  cap_ok = team_rank <= 2 and game_rank <= 3          # BELOW_BAR and HOLD: ranks null, cap_ok false

pm_classify(leg):                          # after the game; needs play-by-play counts
  HIT                if sog >= rung
  MISS_VOLUME        if attempts < rung
  MISS_CONV_BLOCKED  if missed == 0
  MISS_CONV_MISSED   if blocked == 0
  MISS_CONV_MIXED    otherwise
  toi_short          = ice time < 0.7 × mean of earlier games (null with fewer than five)

ticket_lint(rule_rows, ticket):            # shadow; flags only
  SAME_PLAYER_STACK   a player on more than one leg
  SOG_RUNG_GT_1       SOG YES at rung 2+
  SOG_NOT_IN_RULES    SOG YES with no rule row, or tier BELOW_BAR / HOLD
  SOG_TEAM_CAP        more than 2 SOG legs from one team-game
  SOG_GAME_CAP        more than 3 from one game
  SOG_WATCH_CAP       more than 1 WATCH leg, or any WATCH leg above 100x or on Dabble 16
  SOG_COUNT_CAP       more than 3 on Kalshi, more than 6 on Dabble 16
  SOG_MISS_BUDGET     sum of (1 − p_min) over SOG legs above 0.20 on Kalshi, 0.35 on Dabble 16
  DABBLE_NOT_16       Dabble slip without exactly 16 legs
  SOG_NO_ON_KALSHI    a SOG NO leg on a Kalshi product
```

### 7.3 Defects found in the first rule stage, and the corrected stage

A review of the stage against constructed fixtures found seven edge-case defects. None changes today's output.
`stage_r_rules_fixed.jq` corrects them and is the version to carry forward; the pseudocode in 7.2 describes the
first version, with the differences listed here.

| # | Defect in the first version | Correction |
|---|---|---|
| 1 | The game cap counted legs already excluded by the team cap, so a game with three eligible legs on one team and one on the other passed only two | New field `game_rank_capped`, ranked among team-cap passers; `cap_ok` uses it |
| 2 | A player listed twice in the feed produced two rows and took two cap slots | One row per game and player, keeping the lower `p_min` |
| 3 | Rank ties fell to input order | Tie-break on `player_id` |
| 4 | The first rung in the feed was assumed to be rung 1 | Select the rung with `k == 1` |
| 5 | A null `p_blend` made the player disappear with no row | Row kept as HOLD with reason `P_BLEND_MISSING` |
| 6 | A missing `att_pg` or `conv_ratio` was labelled as a low value | Reasons `ATT_PG_MISSING`, `CONV_MISSING` |
| 7 | A numeric `event_id` would raise on string concatenation | `tostring` |

Checked and correct in both versions: thresholds are inclusive (0.93, 5.5 and 0.986 pass; 14 days is fresh and
15 is HOLD); a null day count gives HOLD; an empty slate returns no rows.

Known and left as is: `c_pregame` compares the first 19 characters of two UTC timestamp strings;
`class_hit_backtest` and `venue` are constants. In the ticket lint an unknown product name raises no flag, a
SOG YES leg with a null rung is treated as rung 1, and the team, game and count caps count SOG legs of both
sides.

### 7.4 Python port

`cla334_sog_leg_rules.py` (functions `rule_rows`, `pm_classify`, `ticket_lint`; `--selftest` compares against
`tests/expected_*.jsonl`) and `test_cla334_sog_leg_rules.py` are a port of the three stages. They have never
been executed. The `jq` programs are the reference; run the self-test before trusting the port. The port's
`ticket_lint` follows the first lint file, not v2: it still needs the `1 − p_min` change and the
`SOG_MISS_BUDGET` flag, and its expected values should then be taken from `tests/expected_tickets_v2.jsonl`.

---

## 8. Shadow-output schema

**`cla334.rules.v1`** (one row per player with `p_min ≥ 0.85`):

| Field | Type | Notes |
|---|---|---|
| `schema_version`, `row_type`, `sport` | string | `"cla334.rules.v1"`, `"leg"`, `"nhl"` |
| `slate_date`, `event_id`, `start_utc`, `team`, `opponent` | string | From the feed |
| `player_id`, `player_name`, `position` | string | |
| `market`, `side`, `rung`, `dabble_line` | string, string, int, number | `player_shots_on_goal`, `yes`, 1, 0.5 |
| `p_prod`, `p_blend`, `p_min` | number | Rung-1 probabilities |
| `att_pg`, `conv_ratio`, `conv_class`, `opp_block_idx`, `blocked_share`, `missed_share` | number / string | `conv_class` is `LO`, `MID`, `HI` or null |
| `source_status`, `days_since_player_game` | string, int | Feed status (`OK`, `OK_STALE`) |
| `checks` | object | `c_p90`, `c_p93`, `c_att`, `c_conv`, `c_fresh`, `c_pregame` (booleans) |
| `tier` | string | `CORE`, `WATCH`, `HOLD`, `BELOW_BAR` |
| `reasons` | string[] | `P_MIN_LT_090`, `P_MIN_LT_093`, `ATT_PG_LT_5_5`, `CONV_LO`, `STALE_OR_RETURNING`, `FORECAST_NOT_PREGAME`; the corrected stage adds `P_BLEND_MISSING`, `ATT_PG_MISSING`, `CONV_MISSING` |
| `class_hit_backtest` | number or null | 0.976 CORE (in-sample), 0.912 WATCH; use 0.95 and 0.91 for planning |
| `team_rank`, `game_rank`, `cap_ok` | int or null, boolean | Ranks among CORE and WATCH rows; the corrected stage adds `game_rank_capped` and bases `cap_ok` on it |
| `venue` | object | `kalshi: "NO_SERIES"`, `dabble: "LINE_NOT_SEEN"` until a board check is wired in |
| `action`, `promoted`, `gate_decision_changed`, `leg_adjust_pp`, `max_stake_change_usd` | fixed | `"NONE"`, false, false, 0, 0 |
| `result` | null | Filled by the grader after settlement |

**`cla334.ticket.v1`** (one row per ticket): `ticket_id`, `product`, `stake_usd`, `n_legs`, `n_sog_legs`,
`violations[]`, `sog_expected_misses` (sum of 1 − `p_min` over the ticket's SOG YES legs), `sog_block_hit`
(product of their `p_min`), `verdict` (`PASS` or `FLAG`), and the same fixed no-action fields.

**Post-mortem row** (added to a graded SOG leg): `pm_class`, `toi_short`, `attempts`, `blocked`, `missed`.

**Team annotation** (proposed, not built): on each NHL team-total, total or spread leg, `exp_sog_idx`,
`own_conv`, `opp_block_rate`, `opp_block_tercile`, and the tag `OPP_BLOCK_TOP` when the opponent's as-of block
rate is 0.254 or higher.

---

## 9. Pre-bet audit and post-mortem use

**Pre-bet (written into the immutable snapshot beside each NHL leg; nothing blocks):**

1. For any SOG leg: the full `cla334.rules.v1` row, and the ticket's `cla334.ticket.v1` row.
2. For NHL team legs: the team annotation above.
3. The feed's own staleness: `source_status` and how many of each team's games are missing from play-by-play
   (five teams were one game stale this morning).
4. A check that the production forecast file predates puck drop.

**Post-mortem (after settlement):**

1. Label each SOG leg with `pm_class` and `toi_short`.
2. Compare the slate's miss mix with the base rates in 4.5: 90% conversion misses, 10% zero-attempt, 4% short
   ice time. A slate far from that mix on 10+ misses is worth a look; a single conversion miss is not.
3. Roll forward the P1–P3 counters (section 10) and add each look to the multiple-testing ledger.
4. Never read a conversion miss as a reason to drop a player, and never tighten a rung on him the next day.

---

## 10. Promotion criteria

Nothing is promoted. Each item needs Blaine's yes after the test reads out. Cells are fixed now.

| Test | Cell | Pass | Fail and close |
|---|---|---|---|
| P1. CORE floor class | 1+ SOG, `p_min ≥ 0.93`, attempts ≥ 5.5, conversion ≥ 0.986, forecast before start, games from Dec 28 on | Hit ≥ 95.0%; hit − claim ≥ +1.5 points with date-clustered t ≥ 3.0; 400+ legs, 60+ dates; positive in each third | Hit under 94% at 300 legs, or gap under +0.5 at 400 |
| P1b. Against a price | Same legs once a venue quotes 1+ SOG | Hit − mid ≥ 0 at 300+ legs; leg probability stays `min(p_min, mid)` | Hit − mid under −2 at 300 legs |
| P2. Conversion tilt on floors | Floors with conversion HI against LO | Gap contrast ≥ 3 points, t ≥ 3.0, 300+ legs per arm, 40+ dates | Contrast under 1 point at 300 per arm |
| P3. Opponent block on team totals | Kalshi `KXNHLTEAMTOTAL` YES "over 1.5", ask 80–95c, tight quote; opponent as-of block rate ≥ 0.254 against the rest | Hit − ask at least 5 points lower when tagged, t ≤ −3.0, 150+ tagged legs, 30+ dates: then it is proposed as a veto | Gap inside 2 points at 150 tagged legs |
| P4. Dabble SOG | Any SOG leg on a slip | Stays a price-rank decision; a model override needs paired Brier better than the Dabble price, t ≤ −3.0, 300+ priced legs | Otherwise closed |
| E1–E4 caps | Variance policy | Blaine's decision | — |

At 5.8 CORE legs per date, P1 needs about 70 slate dates, which is most of the rest of the regular season. P3
depends on how many team-total YES legs are quoted per slate (six this morning): roughly 75 dates for 150
tagged legs. Both are slow, and the report should not be read as promising a faster answer.

Single-contract paper testing comes first for anything that passes, and the holdout for games from December 27
on stays sealed until the test window is declared.

---

## 11. What was verified, what was not, and limits

**Verified by execution in this brief [V]:** every table in 4.2–4.5, 4.7 (team goals) and 4.8; the rule stage
on today's feed; the Kalshi series list and this morning's pool contents.

**Reused without re-running [R]:** CLA-149 log-loss attribution, Kalshi points-leg table and game-total table;
CLA-239 ceiling flag by fold and its December 26 day; CLA-240 forward-day failure; CLA-282, CLA-088, CLA-111,
CLA-295, CLA-269 findings as cited.

**Not verified:**

- The Python port and its 23 tests have not been executed.
- The ticket lint has only seen constructed tickets.
- The freshness guard (14 days) and the caps in 5.4–5.6 are policy; no sample here can test them.
- No SOG leg at 90%+ has ever had a price, so nothing here is a statement about edge.
- The fixed composite's 97.6% is in-sample.

**Limits:**

- One season and 44 dates; fold-to-fold swings of 5 points on 80–150 legs are normal here (F3).
- 380 of the 1,002 floors come from forecast files stamped at or after puck drop. Their features predate the
  slate, and the pre-game subset agrees (93.2% against a 92.8% claim), but only pre-game rows should count in P1.
- Play-by-play for December 26 is not on disk, so miss attribution stops at December 22.
- The Dabble sample is 148 legs on 15 dates with date-clustered errors of 6–10 points.
- The team-goal table has no price and uses tercile cuts taken on the same window.
- Official SOG comes from the box score and attempts from play-by-play; a leg can show `sog ≥ 1` with a
  play-by-play count that differs by one (CLA-239 reconciled the two).

---

## 12. Files

All under `research/claude_architect/reports/CLA-334_scripts/`.

| File | Content |
|---|---|
| `analysis_passes.md` | The exact `jq` bodies for passes A, B, C, D, E, F, T |
| `res_A_pair_dependence.json` | 4.4 |
| `floor_legs.jsonl`, `res_B_miss_attribution.json` | 961 floor legs with attempts, blocks, misses, ice-time flag; 4.5 |
| `res_D_floor_bands.json` | 4.2 |
| `res_E_walkforward_rule.json`, `res_F_walkforward_composite.json` | 4.3 |
| `res_T_team_goals.json` | 4.7 |
| `shadow_rules_2026-12-27.jsonl`, `shadow_rules_2026-12-27_fixed.jsonl` | Today's 48 rule rows from the first and the corrected stage (section 6) |
| `stage_r_rules.jq`, `stage_r_rules_fixed.jq` | Rule stage as first run, and corrected (7.3) |
| `stage_pm_classify.jq`, `floor_legs_pm.jsonl`, `res_PM_counts.json` | Post-mortem classifier, its output on the 961 floors, and the counts |
| `stage_t_ticket_lint_v2.jq`, `stage_t_ticket_lint.jq` | Ticket lint: v2 is the reference; the first file is kept for the port's fixtures |
| `example_tickets_2026-12-27.jsonl`, `example_ticket_rows_2026-12-27.jsonl` | Three illustrative tickets built from today's rule rows (not real tickets) and their lint rows |
| `tests/` | Fixtures and expected outputs: 18 feed rows, 10 post-mortem rows, 15 tickets (`expected_tickets_v2.jsonl` for the v2 lint) |
| `cla334_sog_leg_rules.py`, `test_cla334_sog_leg_rules.py` | Unexecuted Python port and 23 tests |
| `README.md` | Run order, what ran, file table |
