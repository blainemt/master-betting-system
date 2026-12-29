# CLA-143 — Walk-forward validation: drives and paint touches

Claude Architect, Worker 6. Written December 26, 2026 (PT). Research only: nothing here changes a gate, a probability, a stake or an order.

## 1. Verdict

**REJECT for promotion.** Drive and paint-touch features do not improve the hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters in any chronological test run here. Keep them as a log-only shadow field (§8) with one pre-registered hypothesis to watch.

| Use | Test | Result | Verdict |
|---|---|---|---|
| 90%+ Protected YES floors | Floor model + feature, 8,883 out-of-sample rows; real YES legs vs the mid | 1 of 51 cells improves at z ≤ −2, and its sign flips on the second baseline; real legs: no gain | Reject |
| NO ceilings | 1,890 real 90%+ NO legs against the mid | No Brier gain. A "driver" gradient of about 3 points appears Dec 3–13 and is gone Dec 16–25 | Reject; log as shadow flag S1 |
| Right-tail breakouts | Ladder model + feature on breakout rungs, 21,017 out-of-sample rows | 1 of 51 cells improves (team paint rate on assists), leg set unchanged | Reject |
| Tail-total and alt-spread boosters, NBA | 2,352 line-relative legs, 20 cells | 0 improve, 3 worsen | Reject |
| Tail-total and alt-spread boosters, NCAAB | 25,936 line-relative legs, 12 cells | 0 improve, 3 worsen | Reject |
| Dabble 16-leg accuracy | 146 graded role-stat legs with features | No pattern; cells of 11–41 legs | Not supported |
| Combo multiplier efficiency | Follows from the rows above | No leg class is re-priced | No change |
| Pre-bet and post-mortem audit | — | Add one log-only shadow row per candidate leg (§8.3) | Shadow only |

Across all tiers: 342 feature × leg-class cells, **2 improve** at z ≤ −2 and about **47 worsen** at z ≥ +2. Chance alone would give about 8 on each side. A deliberately leaked feature run through the same harness did register (§4.4), so the harness can see a real signal of useful size.

Three facts carry the verdict:

1. **The topic can only be tested through proxies.** True NBA tracking (drives, touches, paint touches) is not on disk. I built play-by-play twins from 344 ESPN summaries. The drive twin correlates 0.82 with the vendor's rim-creation grade, so it measures the right trait, but it only sees drives that end in a shot.
2. **The trait is real and persistent, and already priced.** Drive rate carries game to game at r = 0.66 and paint-touch rate at 0.71. Floors on high foul-drawing scorers do hit more often (97.0% vs 93.7%), but the box model and the Kalshi mid already say so.
3. **Opponent paint defence barely transfers.** A defence's season-to-date paint attempts allowed explain little of the next game (r = 0.21 against 0.40 for the offence's own rate), and matchup features built on it were among the most harmful cells in the test (points floors × paint matchup, z +4.1 on the ladder panel).

## 2. Scope and standing rules

- Sports: the topic is catalog item NBA-06 (`research/discovery/niche_micro_stats_catalog.md:60`). I tested NBA at player and game level, and built an NCAAB rim-attempt analogue for game-level tail legs. NFL, NHL, NCAAF and MLB have no drive or paint-touch concept and are not covered. Nothing outside the six core sports was read.
- Protected Picks stay on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Nothing below suggests otherwise. Dabble slips stay at exactly 16 legs.
- Exposure-cap rule: when a safer ceiling rung is capped, switch player; do not tighten the rung. The only use I can see for this topic, if it is ever confirmed, is ordering the replacement players (§8.2).
- The BP-87 gate refuses NBA points NO below 35+ and rebounds NO below 16+ (`research/live_snipe/preplacement_gate.py`, constants at lines 3561–3563 as read at 11:07 PM PT). NO results are reported both for all rungs and for the classes the gate allows.
- Hit probability and calibration come first. Quote EV is not used to rank anything.
- Tools: Python and DuckDB were refused in this runner, so every number comes from single-line `jq` programs over JSON files. The prototype Python in the scripts folder was never executed. No database was opened.

## 3. Data and twin definitions

### 3.1 What is on disk

| Source | Content | Use |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | 344 final NBA games, Oct 20–Dec 25, 2026 (ET). Play-by-play with shot type, shot coordinates, foul type and location | Twins |
| `data/raw/nba_tracking/` | Archive notice only | None. True tracking cannot be backtested |
| `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 real Kalshi NBA legs, Dec 3–25, last pre-tip bid and ask, result | Real-leg test |
| `CLA-082_scripts/oof_all.jsonl` | Out-of-fold P(stat ≥ rung) for points, rebounds, assists; floor and breakout rungs | Baseline A |
| `CLA-102_scripts/nba_floor_oof.jsonl` | Out-of-fold floor model keyed on rung / prior median | Baseline B |
| `CLA-102_scripts/prot_yes_joined.jsonl` | 376 unique placed `*PROT` legs, Dec 21–25 | Protected legs |
| `CLA-088_scripts/legs_u.jsonl` | 476 graded NBA Dabble legs | Dabble |
| `CLA-085_scripts/nba_wf_legs.jsonl`, `ncaab_wf_legs.jsonl` | Line-relative tail legs with an expanding-window baseline | Boosters |
| `data/cbb/summaries/*.json` | 2,757 NCAAB games with typed shots | NCAAB rim twin |
| `CLA-093_scripts/feed_players.jsonl` | Basketball Index grades, one snapshot (Dec 26) | Validity check only, never a feature |

The summary folder holds only 13 games between Nov 16 and Nov 30, so as-of sums skip most of that window.

### 3.2 Per-game counts (file `pg143.jsonl`)

| Count | Definition from ESPN play-by-play |
|---|---|
| `drv`, `drvm` | Field-goal attempts and makes whose play type contains "Driving" (10 types; Driving Layup 4,894, Driving Floating Jump Shot 3,583, Driving Finger Roll 1,483 are the largest) |
| `pfa`, `pfm` | Two-point attempts and makes with 17 ≤ x ≤ 33 and −6 ≤ y ≤ 14 in ESPN half-court feet (the lane, baseline to free-throw line) |
| `ra` | Two-point attempts within 4.5 ft of the hoop at (25, 1.5) |
| `sft` | Free-throw trips that follow a "Shooting Foul" play, credited to the shooter of the first free throw |
| `sftp2` | Those trips where the foul was located in the paint and 2 or 3 shots were awarded (a fouled miss, so no field-goal attempt was recorded) |
| `apa` | Assists on paint makes |

Paint-touch twin = `pfa + sftp2`: touches in the paint that ended in a shot or a shooting foul.

Checks against league norms, 688 team-games:

| Per team-game | Twin | Expected |
|---|---:|---|
| Paint attempts | 41.6 | 47.2% of all attempts |
| Paint makes | 23.5 | 47.0 points in the paint |
| Driving attempts | 18.1 | Tracking counts every drive, about 2.5 times this |
| Shooting-foul trips | 10.1 of 12.9 trips | Box free-throw attempts 24.5 |
| Play-by-play attempts vs box | 88.07 vs 87.60 | 0.5% over |

No paint-classified shot had a text distance over 16 ft and no non-paint two had one under 4 ft, so the coordinate rule and ESPN's own distances agree.

### 3.3 As-of features (file `feat143_all.jsonl`)

Every feature for a game uses only games on earlier dates. The state is updated after all rows for a date are emitted. 5,170 player-game rows (429 players, 39 dates, 266 games) need 5+ prior games for the player and both teams.

| Feature | Definition |
|---|---|
| `drive36` | (Σ drv + 100·ℓ) / (Σ min + 100) × 36, ℓ = league rate per player-minute |
| `paint36` | Same form on `pfa + sftp2` |
| `rim36`, `sfd36`, `apa36` | Same form on `ra`, `sft`, `apa` |
| `dfr` | Foul-drawing frequency: (Σ sft + 30·league) / (Σ pfa + Σ sft + 30) |
| `ppd` | Points per driving shot: (2·Σ drvm + 20·league) / (Σ drv + 20) |
| `pshare` | Paint share of attempts: (Σ pfa + 9.4) / (Σ fga + 20) |
| `psrc` | Share of points from paint makes and free throws, 50-point shrink |
| `opa`, `odrv`, `osf` | Log of opponent's paint attempts, driving attempts, shooting-foul trips allowed per game over league, 5-game shrink |
| `opm` | Log of opponent's paint FG% allowed over league |
| `tpa` | Log of own team's paint attempts per game over league |
| `pms`, `dxo`, `sxo` | Matchup terms: `psrc × (opa + opm)`, `drive36 × odrv`, `sfd36 × osf` |
| Game level: `pint`, `dint`, `fint`, `peff`, `pgap` | Both teams' own and opponent-allowed log rates combined (paint volume, drives, foul trips, paint efficiency) and the absolute gap between sides |

Tercile cuts are fixed from the 2,041 rows dated before Dec 3 with 18+ projected minutes, so they predate every real leg:

| Feature | Low / high cut |
|---|---|
| `drive36` | 1.94 / 3.08 |
| `paint36` | 5.99 / 8.34 |
| `sfd36` | 1.17 / 1.75 |
| `apa36` | 1.54 / 2.19 |
| `psrc` | 0.518 / 0.636 |
| `pms` | −0.011 / +0.015 |
| Scoring mean (control) | 10.1 / 14.7 points |

### 3.4 Do the twins measure the trait?

Against the vendor snapshot (273 players with 300+ minutes; used only as a check):

| Twin | Vendor grade | r |
|---|---|---:|
| `drive36` | Rim Shot Creation | 0.82 |
| `drive36` | Overall Shot Creation | 0.81 |
| `apa36` | Passing Creation Volume | 0.85 |
| `paint36` | Rim Shot Creation / finishing percentile | 0.57 / 0.54 |
| `sfd36` | Overall Shot Creation | 0.53 |
| `rim36` | Rim Shot Creation | 0.41 |

Persistence, as-of rate against the same game's realised rate (2,220 player-games with 10+ prior games and 20+ minutes, 308 players, 32 dates):

| Twin | r per 36 | r on counts |
|---|---:|---:|
| Drives | 0.66 | 0.67 |
| Paint touches | 0.71 | 0.72 |
| Shooting-foul trips | 0.52 | 0.57 |

Opponent effects, team level (376 team-games, both teams with 10+ prior games):

| Quantity this game | r with own prior mean | r with opponent's allowed mean | Slope on own / opponent |
|---|---:|---:|---|
| Paint attempts | 0.40 | 0.21 | 0.91 / 0.68 |
| Driving attempts | 0.43 | 0.12 | 0.79 / 0.46 |
| Shooting-foul trips | 0.28 | 0.15 | 0.62 / 0.39 |
| Paint FG% | 0.15 | 0.07 | 0.47 / 0.22 |

At player level the opponent terms correlate 0.03–0.08 with the player's residual. The matchup half of this topic has very little to work with.

## 4. Method

### 4.1 Harness

For a leg class and one feature, with dates sorted and split into four blocks:

1. Train on all dates before a test block. Three test blocks; the first block is training only.
2. Standardise the feature on the training rows.
3. Fit two models on the training rows, offset logit(baseline): intercept only (the recalibrated baseline), and intercept + c·z (Newton steps, ridge 1 on c).
4. Score both on the test block. ΔBrier = Brier(with feature) − Brier(recalibrated baseline); negative is better. Standard errors are clustered by date. z = ΔBrier / SE.
5. In the 90%+ band (baseline leg probability ≥ 0.90), report legs, hit rate and the hit rate by feature tercile.

Comparing against a recalibrated baseline stops a feature from taking credit for fixing the intercept.

### 4.2 Baselines

- **Box panel A:** CLA-082 out-of-fold ladder probability (five-feature arm). Floors (`fl`) and breakout rungs (`up`); for breakout rungs the leg is the NO side.
- **Box panel B:** CLA-102 out-of-fold floor model.
- **Real legs:** the mid of the last pre-tip Kalshi bid and ask, restricted to quotes under 5c wide. Earlier work (CLA-125) showed the ask is unusable on wide quotes and the mid is the calibrated number.
- **Tail legs:** the constant line-relative baseline from CLA-085. These are legs defined relative to the closing line, not Kalshi asks.

### 4.3 Hypotheses fixed before looking at leg results

| ID | Claim | Primary cell |
|---|---|---|
| H1 | Drive-and-foul scorers have safer points floors | Points YES × `sfd36`, `paint36`, `psrc` |
| H2 | Points floors are safer against weak paint defences | Points YES × `pms` |
| H3 | Drivers against weak paint defences break out, so points NO under-hits | Points NO × `pms` |
| H4 | Drive-and-kick creators have safer assist floors | Assists YES × `drive36`, `apa36` |
| H5 | Paint-heavy bigs have fatter rebound right tails | Rebounds NO × `paint36`, `rim36` |
| H6 | Paint- and foul-heavy games shift total tails | Tail legs × `pint`, `fint`, `dint` |

All 17 player features were also run in every cell as a multiplicity reference.

### 4.4 Leak controls and positive control

- Features are strictly prior-date. Tercile cuts predate the first leg date. Standardisation uses training rows only.
- The vendor snapshot is used only in §3.4.
- Positive control: feeding the harness actual minus projected minutes (information from the game itself) on 85%+ real legs gives ΔBrier −0.00228 ± 0.00082 on NO legs and −0.00478 ± 0.00232 on YES legs. A real signal of that size is visible. None of the 17 features reaches it.

### 4.5 Power

On real 90%+ legs a tercile holds 500–780 NO legs or 120–340 YES legs over 15 dates. The clustered SE of hit minus mid is about 1.0 point per NO tercile and 1.2–1.7 per YES tercile. A gap of 3+ points between the extreme terciles would show at z ≈ 2; anything smaller cannot be confirmed in this window.

## 5. Results: box panels

### 5.1 Panel A — ladder baseline (28 dates Nov 11–Dec 25; 21 test dates)

| Cell | Test rows | Brier, baseline | 90%+ band: legs, hit, predicted |
|---|---:|---:|---|
| Assists floors | 694 | 0.0593 | 510, 95.5%, 95.3% |
| Assists breakout (NO) | 7,277 | 0.0358 | 6,118, 98.1%, 97.9% |
| Points floors | 2,379 | 0.0852 | 1,401, 95.4%, 95.9% |
| Points breakout (NO) | 6,578 | 0.0675 | 4,268, 97.3%, 96.3% |
| Rebounds floors | 1,796 | 0.0720 | 1,206, 94.0%, 95.1% |
| Rebounds breakout (NO) | 7,162 | 0.0571 | 5,281, 96.9%, 96.8% |

ΔBrier × 10⁵ (z) for the three core twins, and the 90%+ leg set with the feature added:

| Cell | `drive36` | `paint36` | `sfd36` | 90%+ set with best of the three |
|---|---|---|---|---|
| Assists floors | −13 (−0.3) | +20 (+0.8) | +18 (+0.3) | 506 legs, 95.7% |
| Assists NO | −3 (−0.8) | +2 (+0.2) | −3 (−0.3) | 6,116 legs, 98.1% |
| Points floors | +3 (+0.2) | +7 (+0.8) | −2 (−0.2) | 1,422 legs, 94.9% |
| Points NO | +9 (+1.4) | +4 (+1.1) | +1 (+0.8) | 4,265 legs, 97.2% |
| Rebounds floors | +27 (+1.6) | +37 (+1.8) | +1 (+0.4) | 1,220 legs, 94.2% |
| Rebounds NO | −2 (−0.6) | −3 (−0.5) | 0 (+0.1) | 5,273 legs, 97.0% |

All 102 cells (6 classes × 17 features): 1 improves at z ≤ −2 (assists NO × `tpa`, ΔBrier −0.00015, z −2.3; the 90%+ set moves from 6,118 to 6,111 legs at the same 98.1%). 18 worsen at z ≥ +2. The worst is H2's own feature: points floors × `pms`, z +4.1.

What the 90%+ band looks like by tercile (legs, hit, predicted):

| Cell × feature | Low | Middle | High |
|---|---|---|---|
| Points floors × `sfd36` (H1) | 498, 95.4%, 95.1% | 446, 93.7%, 96.0% | 457, 97.2%, 96.8% |
| Assists floors × `drive36` (H4) | 174, 94.3%, 94.9% | 174, 94.3%, 95.6% | 162, 98.1%, 95.5% |
| Assists NO × `drive36` | 2,688, 98.5%, 98.3% | 1,819, 98.6%, 97.9% | 1,611, 96.9%, 97.3% |
| Points NO × `drive36` (H3) | 1,895, 97.7%, 96.8% | 1,239, 96.2%, 96.1% | 1,134, 97.8%, 95.6% |
| Rebounds NO × `paint36` (H5) | 2,158, 98.0%, 97.2% | 1,517, 96.9%, 96.8% | 1,606, 95.5%, 96.3% |

The trait moves raw hit rates in the expected direction (H1, H4, H5), and the baseline moves with it. Most leftover gaps are under one point. The three larger ones do not help the hypotheses: points floors in the middle `sfd36` tercile (−2.3, so not monotone), assists floors on high-drive players (+2.6, 162 legs), and points NO on high-drive players (+2.2, where the model is too cautious, the opposite of H3).

### 5.2 Panel B — floor model (25 dates Nov 14–Dec 25; 19 test dates)

| Cell | Test rows | Brier | 90%+ band: legs, hit, predicted |
|---|---:|---:|---|
| Assists floors | 1,854 | 0.1642 | 370, 97.0%, 94.3% |
| Points floors | 3,493 | 0.1420 | 1,188, 95.4%, 95.7% |
| Rebounds floors | 3,536 | 0.1519 | 963, 95.1%, 94.7% |

51 cells: 1 improves at z ≤ −2, 3 worsen.

| Cell × feature | Coefficient by fold | ΔBrier × 10⁵ (z) | 90%+ set: before → after |
|---|---|---|---|
| Points floors × `osf` | +0.06, +0.04, +0.08 | −24 (−2.9) | 1,188 at 95.4% → 1,194 at 95.6% |
| Points floors × `sfd36` (H1) | +0.06, +0.14, +0.11 | +14 (+0.5) | 1,188 → 1,208 at 95.5% |
| Points floors × `pms` (H2) | +0.09, +0.08, +0.08 | −22 (−1.7) | 1,188 → 1,192 at 95.4% |
| Assists floors × `drive36` (H4) | +0.39, +0.22, +0.19 | −14 (−0.1) | 370 at 97.0% → 393 at 96.9% |
| Assists floors × `apa36` (H4) | +0.22, +0.21, +0.09 | +31 (+0.5) | 370 → 381 at 96.6% |
| Rebounds floors × `rim36` | +0.18, +0.25, +0.21 | −60 (−0.9) | 963 at 95.1% → 982 at 94.9% |

The one passing cell (`osf`, opponent's shooting-foul trips allowed) has the opposite sign on panel A for the same leg class (coefficients −0.14, −0.11, −0.04; ΔBrier +20, z +2.2). Two baselines on overlapping player-games disagree on the direction, the gain is 0.17% of Brier, and the 90%+ set gains six legs. I treat it as noise.

H4 has the most consistent sign: assists floors on high-drive creators hit 97.9% against 94.2% predicted (188 legs), and adding the feature admits 23 more legs at the same hit rate. It does not reach significance, and §6 shows the market already prices it.

## 6. Results: real Kalshi legs

13,215 legs, 17 dates (Dec 3–25). 10,532 join to a feature row (79.7%); 10,048 of those have a bid and a quote under 5c wide. The panel has no `*PROT` tickers (§6.5 covers those).

### 6.1 The mid on 90%+ legs

| Side | Legs | Dates | Hit | Mean mid | Mean ask | Brier (mid) | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| YES | 613 | 15 | 92.3% | 92.4% | 93.2% | 0.0708 | 0.0709 |
| NO | 1,890 | 15 | 94.0% | 93.4% | 94.3% | 0.0565 | 0.0564 |

The mid is calibrated on both sides. That is the bar any feature has to clear.

### 6.2 Walk-forward by market and side (12 test dates)

136 cells (4 markets × 2 sides × 17 features): **0 improve at z ≤ −2, 18 worsen at z ≥ +2.** The best cell is points YES × `ppd`, ΔBrier −0.00026, z −1.8.

ΔBrier × 10⁵ (z) for the core twins:

| Cell | Test legs | Brier (recalibrated mid) | `drive36` | `paint36` | `sfd36` | `apa36` | `pms` |
|---|---:|---:|---|---|---|---|---|
| Points YES | 828 | 0.1617 | −20 (−0.3) | +93 (+1.1) | +162 (+1.6) | +226 (+1.2) | +20 (+0.9) |
| Points NO | 1,553 | 0.1305 | +47 (+1.1) | +68 (+1.1) | +52 (+1.1) | +26 (+1.4) | +25 (+0.5) |
| Assists YES | 624 | 0.1295 | +345 (+2.6) | +11 (+0.1) | +28 (+0.8) | +254 (+2.0) | −18 (−1.0) |
| Assists NO | 1,168 | 0.1280 | +88 (+0.8) | +3 (+0.4) | +89 (+1.0) | +54 (+1.6) | +17 (+0.6) |
| Rebounds YES | 1,043 | 0.1376 | +80 (+1.5) | +88 (+1.5) | +37 (+1.3) | +114 (+1.4) | +59 (+1.2) |
| Rebounds NO | 1,513 | 0.1224 | +76 (+1.6) | +23 (+1.7) | +51 (+2.6) | +49 (+1.2) | +163 (+1.7) |
| Threes YES | 742 | 0.1447 | +74 (+0.6) | +38 (+0.7) | −56 (−0.5) | +67 (+1.3) | +102 (+3.6) |
| Threes NO | 1,633 | 0.1229 | +64 (+0.9) | +82 (+1.8) | +61 (+1.2) | +217 (+2.9) | −4 (−0.2) |

H4 fails outright on real legs: adding `drive36` to assists YES makes Brier worse at z +2.6.

### 6.3 Bucket tables, 90%+ legs, all 15 dates

Legs, hit rate, mean mid, and hit minus mid in points (± clustered SE), by fixed prior-period tercile.

**YES floors, all four markets pooled (613 legs)**

| Feature | Low | Middle | High |
|---|---|---|---|
| `drive36` | 116, 92.2%, 92.4%, −0.2 ± 1.4 | 157, 92.4%, 92.6%, −0.2 ± 2.1 | 340, 92.4%, 92.4%, 0.0 ± 1.2 |
| `paint36` | 119, 95.8%, 92.6%, +3.2 ± 1.7 | 219, 92.2%, 92.4%, −0.2 ± 1.5 | 275, 90.9%, 92.4%, −1.5 ± 1.6 |
| `sfd36` | 159, 95.6%, 92.6%, +3.0 ± 1.2 | 162, 91.4%, 92.3%, −1.0 ± 1.7 | 292, 91.1%, 92.4%, −1.3 ± 1.7 |
| `pms` | 134, 94.0%, 92.4%, +1.6 ± 2.3 | 275, 89.8%, 92.3%, −2.5 ± 1.7 | 204, 94.6%, 92.6%, +2.0 ± 1.4 |

**NO ceilings, all four markets pooled (1,890 legs)**

| Feature | Low | Middle | High |
|---|---|---|---|
| `drive36` | 662, 95.5%, 93.7%, +1.8 ± 0.8 | 575, 94.1%, 93.5%, +0.6 ± 1.0 | 653, 92.3%, 93.2%, −0.8 ± 1.1 |
| `paint36` | 756, 95.4%, 93.7%, +1.7 ± 0.8 | 558, 93.4%, 93.2%, +0.1 ± 1.5 | 576, 92.7%, 93.4%, −0.7 ± 0.7 |
| `sfd36` | 780, 95.5%, 93.6%, +1.9 ± 1.0 | 492, 94.1%, 93.4%, +0.8 ± 0.8 | 618, 91.9%, 93.3%, −1.4 ± 1.2 |
| `pms` | 528, 94.3%, 93.5%, +0.9 ± 1.1 | 830, 94.3%, 93.4%, +0.9 ± 1.0 | 532, 93.0%, 93.5%, −0.5 ± 1.1 |

**Pre-specified cells**

| Hypothesis | Cell | Low | Middle | High |
|---|---|---|---|---|
| H1 | Points YES × `sfd36` | 11, 90.9%, −0.3 ± 7.1 | 20, 90.0%, −1.5 ± 4.6 | 58, 89.7%, −2.2 ± 4.2 |
| H2 | Points YES × `pms` | 24, 100%, +8.5 | 34, 79.4%, −12.3 ± 5.7 | 31, 93.5%, +1.6 ± 4.1 |
| H3 | Points NO × `pms` | 129, 94.6%, +1.2 ± 1.6 | 194, 94.3%, +1.3 ± 1.7 | 130, 91.5%, −1.7 ± 1.9 |
| H4 | Assists YES × `drive36` | 11, 81.8%, −12.3 ± 10.8 | 46, 89.1%, −3.9 ± 3.7 | 136, 94.1%, +0.7 ± 2.3 |
| H5 | Rebounds NO × `paint36` | 208, 97.1%, +3.1 ± 1.3 | 133, 89.5%, −3.8 ± 3.1 | 117, 94.9%, +1.7 ± 1.4 |
| — | Points NO × `sfd36` | 188, 96.3%, +2.8 ± 1.2 | 131, 93.9%, +0.8 ± 1.1 | 134, 89.6%, −3.3 ± 2.9 |
| — | Assists NO × `sfd36` | 156, 96.2%, +2.2 ± 1.3 | 129, 92.2%, −1.5 ± 2.2 | 147, 91.2%, −2.6 ± 2.9 |

Readings:

- **H1 is not supported, and the sign is wrong on real legs.** Pooled YES floors on the lowest foul-drawing tercile beat the mid by 3.0 points; the highest tercile is 1.3 under. By quintile the YES gap runs +3.2, +1.1, −0.6, −1.1, −3.1. Yet the walk-forward fit on the same feature has a positive coefficient in all three folds (0.77, 0.27, 0.10) and no Brier gain (−0.00003 ± 0.00057). Two readings of one sample disagree on direction: noise.
- **H2 and H5 are non-monotone** (best and worst terciles are adjacent).
- **H3 and H4 are inside one SE.**
- **Only 89 real points YES legs at 90%+** join to features in 15 dates. Protected star floors cannot be judged on this panel beyond "nothing visible".

### 6.4 The one pattern worth a second look: drivers on NO ceilings

The pooled NO table shows the same gradient on three correlated features: NO legs on low-drive, low-foul-drawing players beat the mid by about 1.8 points and those on the top tercile fall about 1.0 short. Top-tercile `sfd36` legs are 33% of the NO legs and 44% of the NO busts (50 of 114). Four checks:

**(a) Is it just scoring volume?** No. By scoring-mean tercile alone the NO gap is +0.6, +0.8, +0.1. Inside each volume tercile the lowest `sfd36` group is positive (+2.3, +1.7, +1.2) and the highest is at or below zero (−1.3, −0.1, −2.0).

**(b) Is it monotone?** Not cleanly. `sfd36` quintiles: +2.1, +2.0, −0.3, +1.4, −2.6. `drive36` quintiles: +1.6, +2.0, −0.7, −0.8, +0.5.

**(c) Is it stable in time?** No.

| Window | Low `sfd36` | Middle | High `sfd36` |
|---|---|---|---|
| Dec 3–13 (10 dates) | 434 legs, +1.2 ± 1.7 | 274, +0.5 ± 0.9 | 319, 89.7% vs 93.4%, **−3.8 ± 0.9** |
| Dec 16–25 (5 dates) | 346 legs, +2.8 ± 0.7 | 218, +1.1 ± 1.5 | 299, 94.3% vs 93.3%, **+1.0 ± 1.4** |

`drive36` shows the same break: high tercile −3.0 ± 1.3, then +1.7 ± 1.3.

**(d) Does it help out of sample?** No. Pooled 85%+ NO legs, 2,955 test legs, Brier (mid) 0.0734:

| Feature | Coefficient by fold | ΔBrier × 10⁵ (± SE) | 90%+ set: before → after |
|---|---|---|---|
| Scoring mean | +0.02, −0.15, −0.07 | +17 ± 10 | 1,633 at 93.8% → 1,610 at 93.9% |
| `drive36` | +0.11, +0.01, −0.01 | +6 ± 3 | → 1,614 at 93.8% |
| `sfd36` | −0.05, −0.23, −0.12 | +22 ± 18 | → 1,655 at 93.5% |
| `sfd36` net of scoring mean | −0.08, −0.19, −0.10 | +7 ± 12 | → 1,645 at 93.9% |
| `paint36` net of scoring mean | −0.18, −0.16, −0.12 | +18 ± 17 | → 1,645 at 93.9% |

The coefficient keeps its sign, and the fitted model still scores worse than the mid.

**Gate-allowed NO classes only** (assists 432, threes 547, points 35+ 14, rebounds 16+ 2; 995 legs):

| Feature | Low | Middle | High |
|---|---|---|---|
| `sfd36` | 401, 95.3%, +1.8 ± 1.4 | 247, 94.3%, +0.8 ± 1.1 | 347, 90.8%, −2.6 ± 1.4 |
| `drive36` | 336, 94.9%, +1.2 ± 1.3 | 299, 94.6%, +1.2 ± 1.1 | 360, 91.1%, −2.1 ± 1.1 |

Walk-forward on these classes at 85%+ (1,526 test legs): `sfd36` ΔBrier +0.00022 ± 0.00024, 90%+ set 805 at 93.8% → 841 at 93.9%.

Conclusion: a first-half effect that does not persist and does not improve out-of-sample scores. It is logged as shadow flag S1 (§8), not acted on.

Side note unrelated to drives: the 14 points 35+ NO legs at 90%+ hit 64.3% against a 90.9% mid (10 dates). That matches the earlier finding that points 35+ NO legs run under their price, and it is too few legs to act on here.

### 6.5 Placed Protected legs

376 unique placed `*PROT` legs on Dec 21, 22, 23 and 25 (312 hit, 59 miss, 5 void). 218 join to features (the summary folder lacks about a quarter of games, and some ticker name tokens do not match). Two dates carry almost all matched legs, so this is descriptive.

| Feature | Tercile | Legs | Hit | Mean ask | Legs at ask ≥ 90c | Hit | Mean ask |
|---|---|---:|---:|---:|---:|---:|---:|
| `drive36` | Low | 61 | 77.0% | 86.0% | 22 | 81.8% | 93.6% |
| | Middle | 53 | 86.8% | 86.0% | 15 | 93.3% | 92.6% |
| | High | 103 | 83.5% | 88.3% | 51 | 86.3% | 92.4% |
| `sfd36` | Low | 61 | 83.6% | 86.4% | 23 | 82.6% | 93.0% |
| | Middle | 57 | 87.7% | 86.9% | 20 | 90.0% | 93.1% |
| | High | 99 | 78.8% | 87.6% | 45 | 86.7% | 92.4% |
| `paint36` | Low | 51 | 80.4% | 84.7% | 14 | 92.9% | 92.9% |
| | Middle | 77 | 87.0% | 87.5% | 35 | 85.7% | 92.9% |
| | High | 89 | 79.8% | 88.1% | 39 | 84.6% | 92.5% |

No ordering by tercile. All matched Protected legs at 90c+ hit 86.4% (76 of 88) against a 92.7% mean ask, the same shortfall earlier work traced to wide Protected quotes; drive features do not sort it.

### 6.6 Dabble

476 graded NBA legs, 249 join to features. On the 146 role-stat legs (points, assists, rebounds, combos):

| Side | Feature | Low | Middle | High |
|---|---|---|---|---|
| Less (99) | `drive36` | 30, 43.3% | 28, 64.3% | 41, 58.5% |
| | `paint36` | 22, 63.6% | 38, 44.7% | 39, 61.5% |
| | `sfd36` | 26, 50.0% | 34, 50.0% | 39, 64.1% |
| More (47) | `drive36` | 12, 75.0% | 17, 47.1% | 18, 72.2% |
| | `paint36` | 11, 45.5% | 18, 72.2% | 18, 66.7% |
| | `sfd36` | 15, 60.0% | 17, 70.6% | 15, 60.0% |

Cell SEs are 9–14 points. Nothing can be read from this, in either direction. A 16-leg slip cannot be improved by a feature whose effect is not visible at 2,500 Kalshi legs.

## 7. Results: tail-total and alt-spread boosters

### 7.1 NBA (266 games with features, 39 dates)

| Feature | r with total minus close | r with absolute total miss | r with closing total |
|---|---:|---:|---:|
| `pint` paint volume | −0.07 | +0.02 | 0.49 |
| `dint` drives | −0.08 | +0.09 | — |
| `fint` foul trips | +0.01 | 0.00 | 0.52 |
| `peff` paint efficiency | 0.00 | +0.08 | 0.48 |

SE of each r is about 0.06. The closing total already carries these traits (r about 0.5) and nothing is left in the residual or its size. The side gap `pgap` against the absolute margin miss: r = −0.03.

Walk-forward on the line-relative legs (2,352 joined; four families × 448 legs in the test blocks, 18 test dates, five features): 0 of 20 cells improve at z ≤ −2; 3 worsen (NO underdog × `peff` z +2.9, NO Over × `dint` z +2.6, YES Over × `fint` z +2.1). Best cell: NO underdog × `dint`, ΔBrier −0.00043 ± 0.00045.

### 7.2 NCAAB rim-attempt analogue

College play-by-play has no "Driving" type or reliable coordinates, so the analogue is rim attempts (layups, dunks, tips): 127,253 of 327,565 shot plays, 38.8%. As-of own and opponent-allowed rim share and rim FG% for 1,767 games (both teams with 3+ prior games); 1,730 have a closing line.

| Feature | r with total minus close | r with absolute total miss | r with closing total |
|---|---:|---:|---:|
| `rint` rim share | +0.02 | 0.00 | 0.14 |
| `reff` rim FG% | −0.06 | −0.01 | 0.23 |

SE about 0.024. Walk-forward on the line-relative legs (25,936 joined; 4,888 per family in the test blocks, 30 test dates, three features): 0 of 12 cells improve; 3 worsen at z ≥ +2. Best cell: NO favourite × side gap, ΔBrier −0.00004 ± 0.00004.

Both sports: reject. These features move the level of scoring, which the line prices; they do not move the tails.

## 8. Implementable output

### 8.1 What to build: a log-only shadow field

Nothing is promoted, so the only build is logging. Prototype: `CLA-143_scripts/cla143_drive_paint_twin.py` (never executed; run `--selftest`, then compare `--build` output with `feat143_all.jsonl` before use).

```
nightly, after ESPN summaries for the slate are final:
    for each new summary file:
        g = extract_game(file)            # §3.2 counts
    for each date d in order:
        rows(d)  = state.features(g) for every g on d    # uses dates < d only
        state.update(g) for every g on d

pre-bet, for each candidate NBA player leg:
    f = latest feature row for the player with date < slate date
    if f is missing or player has < 5 prior games: log nulls, action = LOG_ONLY
    mid = (bid + ask) / 2 ; width_ok = bid present and ask - bid < 0.05
    sfd_tercile   = 0 if f.sfd36   < 1.17 else 1 if f.sfd36   < 1.75 else 2
    drive_tercile = 0 if f.drive36 < 1.94 else 1 if f.drive36 < 3.08 else 2
    flag_driver_no_ceiling = (side == NO) and (sfd_tercile == 2)
    write shadow row ; action = LOG_ONLY       # never alters p, gate, stake or leg choice
```

### 8.2 Pre-registered shadow hypothesis S1

"A 90%+ NO ceiling on a top-tercile foul-drawing player (`sfd36` ≥ 1.75) hits at least 3 points below its mid; the same leg on a bottom-tercile player (`sfd36` < 1.17) does not."

If S1 is ever promoted, its only permitted action is a preference order: when two NO ceilings are otherwise equal, or when an exposure cap forces a switch of player, take the non-driver first. It never tightens a rung, never removes Protected and never overrides BP-87.

Stakes if it were real, in dollars: on the Dec 3–13 numbers a flagged leg bought at a $0.942 ask settled at $1.00 89.7% of the time, an expected loss of about $4.80 per $100 of that leg's cost. The unflagged low tercile in the same window (94.7% at a $0.944 ask) returned about +$0.30 per $100. From Dec 16 the flagged class shows no loss at all, so this is a size-of-prize note, not an estimate.

### 8.3 Shadow-output schema

One JSON line per candidate leg, appended to a shadow file beside the pre-bet audit output. Schema id `cla143_drive_paint_shadow_v1`.

| Field | Type | Meaning |
|---|---|---|
| `ticker`, `slate_date`, `espn_game_id`, `athlete_id` | string | Keys |
| `side`, `market`, `rung` | string, string, number | Leg |
| `bid`, `ask`, `mid` | number or null | Selected-side quote at log time |
| `width_ok` | bool | Bid present and width under 5c |
| `drive36`, `paint36`, `sfd36`, `apa36` | number | As-of twins (§3.3) |
| `opa`, `osf`, `pms` | number | Opponent and matchup terms |
| `sfd_tercile`, `drive_tercile` | 0, 1, 2 | Fixed cuts of §3.3 |
| `flag_driver_no_ceiling` | bool | S1 flag |
| `prior_games` | int | Player games behind the features |
| `action` | string | Always `LOG_ONLY` |
| `result` | 0, 1 or null | Filled at grading |

Post-mortem use: on a bust, the autopsy can report `sfd_tercile` and `flag_driver_no_ceiling` beside the leg. It is a label, not a cause.

### 8.4 Promotion criteria for S1 (all must hold, on data logged from Dec 27 onward only)

1. At least 30 new slate dates, 600+ flagged and 600+ unflagged 90%+ NO legs with `width_ok`.
2. Flagged hit minus mid ≤ −3.0 points with date-clustered z ≤ −2.5; unflagged ≥ −0.5.
3. Same sign in both halves of the forward window and in at least three of the four markets.
4. Survives the scoring-volume control: the feature net of scoring mean still has z ≤ −2.
5. Walk-forward ΔBrier against the recalibrated mid is negative with z ≤ −2 on pooled 85%+ NO legs.
6. Holds on gate-allowed classes alone.

Kill rule: after 30 dates, if the flagged gap is above −1.0 point or positive, retire the flag and stop logging.

Criteria for any YES-floor use (H1, H4): the same six tests on `*PROT` legs with `width_ok`, with at least 400 legs per tercile. The current panel has 89 points YES legs at 90%+, so this needs a Protected-ticker tracker panel that does not exist yet.

### 8.5 What would change the answer

- **True tracking data.** The twins miss drives that end in a pass or turnover and all non-shooting touches. A daily collector was specified in CLA-067 §7–§9 (one date per request). Even then the bar is high: the twin already correlates 0.82 with the vendor grade, persists at 0.66–0.71, and adds nothing to a calibrated mid.
- **More dates.** Fifteen leg dates cannot confirm gaps under 3 points (§4.5).

## 9. Limits

- One season, 39 feature dates, 15–17 real-leg dates. Every standard error is clustered by date and is still optimistic where one fitted coefficient is shared across dates.
- The twins are shot-ending proxies. "Paint touches" here means paint shots plus paint shooting fouls; post touches and passes out of the paint are invisible.
- Season-to-date sums only; no recency-weighted variant was tested.
- 20% of real legs have no feature row (fewer than 5 prior games, missing summary files, name mismatches).
- The tail legs are line-relative proxies, not Kalshi asks.
- Protected legs are covered by 218 matched placed legs on four dates.
- The 342-cell count mixes overlapping samples; it is a multiplicity reference, not an exact test.
- Python prototype unexecuted; `jq -f` is refused in the runner, so the saved `.jq` files hold the text that was pasted inline.

## 10. Files

All under `research/claude_architect/reports/CLA-143_scripts/`.

| File | Content |
|---|---|
| `pg143.jsonl` | 344 games: per-player and per-team drive, paint, rim and shooting-foul counts |
| `feat143_all.jsonl` | 5,170 as-of player-game rows (`gid`) and 266 game rows (`gk`) |
| `legs143.jsonl`, `legs143b.jsonl` | Real legs joined to features; the second adds mid, terciles, scoring-mean control and residualised features |
| `t1_082.jsonl`, `t1_102.jsonl` | Box-panel baselines joined to features |
| `tt143.jsonl`, `cbb_rim.jsonl`, `cbb_feat.jsonl`, `tt_cbb.jsonl` | Tail-leg joins, NBA and NCAAB |
| `res_t1_082.jsonl`, `res_t1_102.jsonl`, `res_t2_wf.jsonl`, `res_t2_pooled_wf.jsonl`, `res_tt_wf.jsonl`, `res_cbb_wf.jsonl` | Walk-forward results, one row per cell × feature |
| `res_t2_buckets.jsonl`, `res_t2_control.jsonl`, `res_t2_finer.json`, `res_prot.jsonl`, `res_dabble.jsonl` | Bucket tables |
| `q01_extract_pg143.jq`, `q02_features.jq`, `q03_wf_harness.jq` | The three core programs |
| `cla143_drive_paint_twin.py` | Prototype logger, unexecuted |
| `README.md` | Field guide and how each result file was produced |
