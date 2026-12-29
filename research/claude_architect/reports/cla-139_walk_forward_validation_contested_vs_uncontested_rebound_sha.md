# CLA-139 — Walk-Forward Validation: Contested vs Uncontested Rebound Share (catalog NBA-02)

**Worker:** Claude Architect, Worker 4 · **Date:** 2026-12-26 (session 22:59–23:35 PST) · **Status:** research only. Nothing in production was read for editing, no database was opened, no bet, RFQ, commit or push was made.

**Evidence labels:** [V] = computed in this session from files on disk; [R] = read from an earlier report or file; [U] = not verified here.

---

## 0. Verdict

**The true statistic was not tested.** NBA Stats contested / uncontested rebound counts are not on disk (`data/raw/nba_tracking/` is an archive notice [R, CLA-067]) and web access is withheld in this runner. Everything below is a test of a **play-by-play twin**: each rebound is classed by the miss it came from. The verdict applies to the twin.

| Leg class | Sample | Result with the player-share twin | Verdict |
|---|---|---|---|
| All rebounds ceiling rungs (box panel, out-of-fold) | 11,683 rung rows, 28 dates | Brier 0.0573 → +0.0001 ± 0.0001 with the twin (no gain) | **Reject** |
| NO ceilings at 90%+ (box panel) | 8,682 rows | Brier 0.0287 → +0.0000; exceedance 2.8% / 3.1% / 3.2% by tercile against 3.1–3.2% predicted | **Reject** |
| YES floors at 90%+ (box panel) | 1,404 rows | Brier 0.0397 → +0.0000; top tercile hits 94.1% vs 96.4–96.8%, fading in later folds | **Reject** as a feature; log the flag |
| Protected star floors (28+ minutes, starters, 90%+) | 888 rows | Brier 0.0322 → +0.0001; flag gap −1.7 ± 1.6 points | **Reject** |
| Real Kalshi rebounds legs, all asks | 2,919 legs, 15 dates | Top-tercile flag runs 3.2 ± 1.1 points under ask on both sides, but the continuous feature is z = −1.2, the effect is not monotone, and expanding refits do not beat the ask (Brier −0.0001 ± 0.0002) | **Reject** for gating; shadow tag |
| Real Kalshi legs at ask 90%+ | 894 legs | Refits: Brier 0.0652 → +0.0001 ± 0.0001 | **Reject** |
| Tail-total boosters (team-level twin) | 2,352 walk-forward legs, 147 games | No ordered pattern in any of four leg families | **Reject** |
| Dabble 16-leg rebound-type legs | 49 joined graded legs | 9/15 flagged vs 24/34 unflagged; too thin to read | No evidence |
| Placed *PROT rebounds legs | 94 joined legs, 4 dates | 26/30 flagged (86.7%) vs 58/64 (90.6%); too thin | No evidence |

**Promote / reject:** the contested-share twin is **rejected** for promotion as a probability input, a calibrator, a veto or a booster filter. It may be logged as a shadow tag (schema in §8.4) because the logging cost is near zero and one subgroup (guards) is worth a forward look.

**One by-product is worth a forward test.** The opponent side of the same quantity, the opponent's as-of offensive-rebound rate (how hard the other team contests your defensive glass), does move rebounds floors:

- Box panel: players facing a top-tercile offensive-rebounding opponent collected 0.26 ± 0.09 fewer rebounds per game than their own rate at the minutes they actually played (ratio 0.936 vs 0.993), with a dose-response across six bands, in November and in December separately, and with no difference in minutes [V].
- Real Kalshi YES rebounds legs against those opponents hit 9–10 points under their ask in the analysed panel (259 legs, 11 dates; −10.0 ± 3.3 points against all other YES legs). NO ceilings were unaffected (0.0 ± 2.5) [V].
- A rule fitted only on earlier dates improved Brier on later YES legs by 0.0016 ± 0.0014, which is the right direction but not significant [V].
- **A fresh holdout did not reproduce the real-leg gap.** On the 337 YES legs my join had dropped (mostly Dec 22, 23 and 25, never examined before the rule was frozen), 63 flagged legs hit 84.1% against an ask of 84.1% while 274 unflagged legs hit 79.2% against 83.5%: +4.2 ± 5.2 points, the wrong sign. Across all 17 dates the gap is −7.0 ± 3.0 (322 flagged legs) [V].

**Verdict on the by-product:** not promoted, and not to be acted on. **Log it in shadow** as a pre-bet audit annotation on YES rebounds floors (definition §6, criteria §8.5). The box-panel effect (about 6% fewer rebounds per minute, 3–4 points on floor rungs) looks real and CLA-138 saw the same sign independently; the 10-point real-leg gap does not survive the holdout and should be read as a 3–4 point effect measured with a lot of noise. It was found as a side result, the sign was not written down in advance, three opponents carry much of the gap, and it rests on one season.

---

## 1. Scope, data and limits

**Sport scope.** The statistic is an NBA tracking field. NFL, NHL, NCAAF and MLB have no counterpart. NCAAB play-by-play could carry the same twin, but no panel on disk holds Kalshi NCAAB player rebounds legs, so NCAAB was not tested. No other sport was touched.

**Tools.** `python3` and DuckDB are refused in this runner, so every number comes from single-line `jq` programs (saved in `CLA-139_scripts/README.md`). The Python prototype in §8.3 was written but **never executed**.

**Sources used [V]:**

| Source | Content | Size |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN summaries, 2026-27: play-by-play with shot type, shot distance in the play text, block text, box score | 344 games, Oct 20 – Dec 25 |
| `CLA-109_scripts/f109.jsonl` | Player-game panel with strictly prior last-20 windows, as-of minutes, spread, total | 3,965 player-games, 35 slate dates (Nov 4 – Dec 25) |
| `CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi NBA legs: last pre-tip ask, bid, production calibrated probability `cp`, result | 3,744 rebounds legs with an ask; 2,919 joined (78%), 15 of 17 dates, 227 players, 88 games |
| `CLA-102_scripts/prot_yes_joined.jsonl` | Placed *PROT YES legs, Dec 21–25 | 189 rebounds legs; 95 joined |
| `CLA-085_scripts/nba_wf_legs.jsonl` | Walk-forward tail-total and alt-spread legs | 2,352 legs, 147 games |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 151 NBA rebound-type legs; 49 joined |

Unjoined legs are games missing from the summary folder (about a quarter of the season, and only 13 games between Nov 16 and Nov 30 [R]) or players with fewer than 8 earlier games.

**Limits that bound every claim below.**
- One season, 35 box dates, 15 real-leg dates. Date-clustered standard errors are reported throughout; with 15 clusters a z of 2 is weak evidence.
- The twin is not the tracking statistic. NBA tracking calls a rebound contested when an opponent is within 3.5 feet [U]; the twin only knows where the miss came from.
- Real-leg panels hold tracked quotes, not only placed tickets.

---

## 2. The twin

### 2.1 Classification [V]

Each player-credited rebound is attached to the most recent missed shot in the play list and placed in one of ten cells. Player-credited rebounds in the twin sum to 29,952 against 29,951 in the box scores; per player-game the defensive count matches the box on 99.6% of rows and the offensive count on 99.7%.

| Miss context | Defensive rebounds | Offensive rebounds | Twin class |
|---|---:|---:|---|
| Three-point miss, not blocked | 10,468 | 3,757 | DREB: uncontested-like · OREB: contested-like |
| Two-point miss from 10+ feet, not blocked | 4,095 | 1,520 | DREB: uncontested-like · OREB: contested-like |
| Two-point miss inside 10 feet (or layup / dunk / tip / hook with no distance) | 3,999 | 1,930 | contested-like |
| Blocked shot | 1,752 | 757 | contested-like |
| Missed free throw | 1,464 | 206 | DREB: uncontested-like · OREB: contested-like |
| No miss found | 4 | 0 | uncontested-like |
| **Total** | **21,782** | **8,170** | |

Contested-like = every offensive rebound + defensive rebounds on paint misses and blocked shots = 13,921 (46.5%). Uncontested-like = defensive rebounds on perimeter and free-throw misses = 16,031 (53.5%).

### 2.2 Features

For player *i* before game *g*, using only games on earlier UTC days in the same season:

- `n` = prior rebounds; `O` = prior offensive rebounds; `D` = prior defensive rebounds; `cd` = prior defensive rebounds on paint misses or blocked shots; `cl = O + cd`.
- `csh` = `cl / n` (contested-like share). `orsh` = `O / n`. `cdsh` = `cd / D`.
- Position mean `m_pos` = the same ratio pooled over all players at that ESPN position (G / F / C) on earlier days.
- Shrunk and centred, in units of 10 share points:
  `cz = ((cl + 40·m_pos) / (n + 40) − m_pos) × 10`; `oz` likewise from `O`; `dz = ((cd + 30·m_pos_cd) / (D + 30) − m_pos_cd) × 10`.
- Flags: `ctw_hi` = `cz ≥ 0.156`; `ctw_lo` = `cz < −0.231`. Both cuts are the terciles of `cz` over the 1,532 panel rows dated before Dec 3 (15+ minutes), so they were fixed before the first real-leg date.

### 2.3 Validity [V]

| Check | Result |
|---|---|
| Mean share by position (panel rows with 20+ prior rebounds) | C 0.516, F 0.475, G 0.423 |
| Position means at season end | `csh` C 0.512 / F 0.473 / G 0.424; `orsh` 0.329 / 0.277 / 0.232; `cdsh` 0.272 / 0.271 / 0.249 |
| Highest `cz` | Moussa Diabate, Jake LaRavia, Ryan Kalkbrenner, Luke Kornet, Day'Ron Sharpe, Dyson Daniels |
| Lowest `cz` | Naz Reid, Karl-Anthony Towns, Miles Bridges, Kevin Durant, LeBron James, Jalen Johnson |
| As-of share vs the same game's realized share (968 player-games, 40+ prior rebounds, 6+ rebounds that night) | r = 0.351 (0.300 after position centring) |
| Odd-game vs even-game reliability, 113 players with 40+ rebounds in each half | `orsh` **0.770** · `csh` 0.619 · `cdsh` **0.279** · free-throw share 0.365 · three-point-miss share 0.353 |
| Player-level correlation of `orsh` with `cdsh` | 0.148 |

**Reading.** The names are sensible, but almost all of the stable signal is offensive-rebound share, which CLA-067 already tested as `orebsh` and put on hold. The part this brief adds, contested-like share of *defensive* rebounds, has a reliability of 0.28: a player's paint-miss share of his defensive boards is mostly noise at these sample sizes. A play-by-play twin cannot separate a contested defensive rebound from an uncontested one well enough to rank players.

---

## 3. Walk-forward design

**Box panel.** Rows are player-game × rung. Ceiling region: rungs 4–16 (even) with `mean + 2 ≤ rung ≤ mean + 9`. Floor region: rungs 2–10 with `rung ≤ mean − 1`. The 35 slate dates are cut into five chronological blocks; fold F (1–4) trains on blocks before F and tests on block F, so every scored row is out of sample.

Base model (logistic, ridge 0.5, seven Newton steps, the CLA-082 fitter): `[1, z, z², log(m+1) − 1.8, centre flag]` with `z = (rung − 0.5 − m) / sqrt(m + 1)` and `m` = per-36 rate × `max(last-3 minutes, baseline minutes)` for ceilings and × `min(...)` for floors.

Arms, each added to the base: `cz`; `cz` and `cz·z`; `oz`; `dz`; `oz` and `dz`.

**Real legs.** (a) Hit rate minus ask by flag with date-clustered errors; (b) logistic with `logit(ask)` as offset; (c) expanding refits: for each of the last nine dates, fit on all earlier dates and score that date, then compare Brier with the raw ask.

---

## 4. Results on the box panel [V]

### 4.1 Brier and log loss, out of fold

Δ = arm minus base; positive is worse. Standard errors are date-clustered (28 test dates).

| Class | Rows | Hit rate | Base Brier | Δ `cz` | Δ `cz`, `cz·z` | Δ `oz` | Δ `dz` | Base log loss | Δ log loss `cz` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ceilings, all | 11,683 | 6.7% exceed | 0.0573 | +0.0001 ± 0.0001 | +0.0001 ± 0.0001 | +0.0000 ± 0.0001 | +0.0002 ± 0.0001 | 0.2068 | +0.0007 ± 0.0004 |
| NO ceilings, base ≤ 10% | 8,682 | 3.0% exceed | 0.0287 | +0.0000 | +0.0001 ± 0.0001 | +0.0000 | +0.0000 | 0.1223 | +0.0004 ± 0.0004 |
| Floors, all | 3,869 | 86.3% | 0.1096 | +0.0000 ± 0.0001 | +0.0001 ± 0.0001 | +0.0000 ± 0.0001 | +0.0002 ± 0.0001 | 0.3602 | +0.0002 ± 0.0002 |
| YES floors, base ≥ 90% | 1,404 | 95.8% | 0.0397 | +0.0000 | +0.0000 | −0.0000 | +0.0000 | 0.1655 | +0.0002 ± 0.0002 |
| Star floors (28+ min, starter, base ≥ 90%) | 888 | 96.6% | 0.0322 | +0.0001 | +0.0000 | −0.0001 | −0.0000 | 0.1396 | +0.0006 ± 0.0002 |

No arm improves any class. The only favourable number beyond two standard errors anywhere in the scoring is log loss −0.0005 ± 0.0002 for `oz` on star floors (0.1396 → 0.1391), which is immaterial.

### 4.2 Fitted twin weights by fold

| Region | Fold | Train rows | `cz` | `oz` | `dz` |
|---|---:|---:|---:|---:|---:|
| Ceilings | 1 | 2,003 | +0.577 | +0.458 | +0.458 |
| Ceilings | 2 | 5,051 | +0.249 | +0.331 | −0.042 |
| Ceilings | 3 | 7,355 | +0.120 | +0.167 | −0.037 |
| Ceilings | 4 | 10,146 | +0.141 | +0.215 | −0.094 |
| Floors | 1 | 755 | +0.062 | +0.005 | +0.133 |
| Floors | 2 | 1,829 | −0.062 | +0.056 | −0.248 |
| Floors | 3 | 2,604 | −0.054 | +0.018 | −0.156 |
| Floors | 4 | 3,514 | −0.019 | +0.080 | −0.196 |

The ceiling weight on `cz` shrinks as data accumulate (0.58 → 0.14) and is carried by `oz`; `dz` changes sign. Floor weights sit near zero.

### 4.3 Calibration buckets by twin tercile (base model, out of fold)

**NO ceilings** (exceedance rate; lower is better for a NO leg):

| Base bucket | T0 low share: n / predicted / actual | T1: n / predicted / actual | T2 high share: n / predicted / actual |
|---|---|---|---|
| under 3% | 1,649 / 1.3% / 1.0% | 1,550 / 1.2% / 0.8% | 1,897 / 1.2% / 0.7% |
| 3–6% | 667 / 4.4% / 4.5% | 611 / 4.4% / 5.2% | 784 / 4.3% / 4.5% |
| 6–10% | 468 / 7.8% / 7.1% | 491 / 7.9% / 7.3% | 565 / 8.0% / 9.7% |
| 10–20% (right-tail breakouts) | 757 / 14.4% / 16.4% | 707 / 14.5% / 12.4% | 867 / 14.4% / 16.5% |
| 20%+ | 177 / 25.6% / 22.0% | 210 / 26.0% / 21.0% | 283 / 26.7% / 27.9% |
| **All ≤ 10%** | 2,784 / 3.1% / 2.8% | 2,652 / 3.2% / 3.1% | 3,246 / 3.2% / 3.2% |

**YES floors** (hit rate):

| Base bucket | T0: n / predicted / actual | T1: n / predicted / actual | T2: n / predicted / actual |
|---|---|---|---|
| 97%+ | 142 / 98.3% / 99.3% | 175 / 98.6% / 100% | 155 / 98.2% / 96.1% |
| 94–97% | 138 / 95.5% / 98.6% | 128 / 95.5% / 96.1% | 137 / 95.6% / 96.4% |
| 90–94% | 197 / 92.1% / 92.9% | 165 / 91.9% / 93.9% | 167 / 91.9% / 90.4% |
| 80–90% | 499 / 85.0% / 87.0% | 422 / 84.7% / 84.8% | 501 / 85.2% / 85.8% |
| under 80% | 344 / 72.6% / 75.9% | 332 / 73.1% / 75.6% | 367 / 72.5% / 71.1% |
| **All ≥ 90%** | 477 / 94.9% / 96.4% | 468 / 95.4% / 96.8% | 459 / 95.2% / 94.1% |
| Star floors ≥ 90% | 379 / 95.1% / 96.6% | 270 / 95.7% / 97.4% | 239 / 95.9% / 95.8% |

The right-tail breakout rows (base 10–20% and 20%+) show no ordered pattern across terciles.

### 4.4 Flag contrasts with clustered errors

Residual = outcome minus base probability for floors, base minus outcome for NO ceilings; positive means the leg did better than the base said. Difference = flagged minus unflagged.

| Subset | `cz ≥ 0.156` | `oz` top tercile | `dz` top tercile |
|---|---:|---:|---:|
| YES floors ≥ 90% (459 flagged / 945) | **−0.025 ± 0.012** | +0.002 ± 0.013 | 0.000 ± 0.013 |
| … early folds (1–2) | −0.046 ± 0.018 | +0.001 ± 0.020 | −0.008 ± 0.020 |
| … late folds (3–4) | −0.008 ± 0.016 | +0.002 ± 0.016 | +0.009 ± 0.016 |
| YES floors ≥ 97% (155 / 317) | −0.033 ± 0.014 | −0.018 ± 0.015 | −0.006 ± 0.012 |
| Star floors ≥ 90% (239 / 649) | −0.017 ± 0.016 | +0.020 ± 0.012 | −0.013 ± 0.013 |
| NO ceilings ≤ 10% (3,246 / 5,436) | −0.003 ± 0.005 | −0.007 ± 0.006 | +0.003 ± 0.004 |
| NO ceilings ≤ 3% (1,897 / 3,199) | +0.001 ± 0.003 | −0.004 ± 0.004 | +0.006 ± 0.003 |
| Low-share flag `cz < −0.231`, floors ≥ 90% | +0.013 ± 0.010 | | |
| Low-share flag, NO ceilings ≤ 10% | +0.003 ± 0.005 | | |

The only cell near two standard errors is the composite flag on 90%+ floors (−2.5 ± 1.2 points). It appears in neither component, was −4.6 in the early folds and −0.8 in the late folds, and is absent for stars. I read it as noise that is fading, not as a floor rule.

**Rebounds NO at 16+** (the only rung BP-87 allows): 422 out-of-fold rows, 18 exceedances (4.3%) against 5.2% predicted; flagged rows 4 of 155 (2.6%). The twin gives no reason to add or remove a 16+ NO leg.

### 4.5 Dispersion

Standardized residual `(rebounds − rate × baseline minutes) / sqrt(mean + 1)`, 3,296 player-games at 15+ baseline minutes:

| Tercile | n | Residual SD | Share below −1 | Share above +1.5 |
|---|---:|---:|---:|---:|
| T0 (low contested-like share) | 1,138 | 1.046 | 17.0% | 8.1% |
| T1 | 1,047 | 1.058 | 17.8% | 9.0% |
| T2 (high) | 1,111 | 1.144 | 17.7% | 10.7% |
| Centres in T2 | 146 | 1.293 | 21.2% | 17.1% |

High-share players have a slightly wider upper tail (10.7% vs 8.1%), concentrated in centres (146 rows). The lower tail does not differ. This is the offensive-rebound effect again: crashers have more big games. It is too small to move a 90%+ NO ceiling (§4.3).

---

## 5. Results on real Kalshi rebounds legs [V]

2,919 legs, Dec 3–25, last pre-tip quote. Overall: NO 1,722 legs, hit 83.6% vs ask 83.5%; YES 1,197 legs, hit 82.0% vs ask 83.2%.

### 5.1 Hit rate minus ask by tercile

| Side | Ask band | T0: n / hit / ask / gap | T1: n / hit / ask / gap | T2: n / hit / ask / gap |
|---|---|---|---|---|
| NO | 90%+ | 189 / 95.2% / 94.1% / +1.2 ± 2.0 | 181 / 92.8% / 93.9% / −1.1 ± 2.1 | 179 / 91.1% / 93.9% / −2.8 ± 1.9 |
| NO | under 90% | 398 / 79.9% / 79.5% / +0.4 ± 1.7 | 375 / 81.1% / 78.2% / +2.8 ± 2.8 | 400 / 76.8% / 78.3% / −1.5 ± 1.7 |
| YES | 90%+ | 136 / 93.4% / 92.3% / +1.1 ± 2.1 | 93 / 88.2% / 92.7% / −4.5 ± 3.5 | 116 / 90.5% / 92.6% / −2.1 ± 1.9 |
| YES | under 90% | 272 / 79.4% / 79.3% / +0.1 ± 2.1 | 301 / 80.4% / 79.8% / +0.6 ± 2.0 | 279 / 74.9% / 79.3% / −4.3 ± 1.9 |
| NO | all | 587 / 84.8% / 84.2% / +0.6 ± 1.3 | 556 / 84.9% / 83.3% / +1.6 ± 2.3 | 579 / 81.2% / 83.1% / −1.9 ± 1.4 |
| YES | all | 408 / 84.1% / 83.6% / +0.4 ± 1.8 | 394 / 82.2% / 82.9% / −0.6 ± 1.9 | 395 / 79.5% / 83.2% / −3.7 ± 1.5 |

### 5.2 The top-tercile flag: contrasts and stress tests

Flagged (`cz ≥ 0.156`): 974 legs, hit − ask = −2.6 points. Unflagged: 1,945 legs, +0.6.

| Test | Flagged minus unflagged |
|---|---:|
| All legs, date-clustered | **−3.2 ± 1.1** |
| All legs, player-clustered (227 clusters) | −3.2 ± 1.5 |
| YES only | −3.6 ± 2.3 |
| NO only | −3.0 ± 1.8 |
| First 8 dates (Dec 3–11) | −2.5 ± 1.8 |
| Last 7 dates (Dec 12–25) | −3.7 ± 1.4 |
| Ask 90%+ (295 flagged / 599) | −2.1 ± 0.9 |
| Ask 90%+, YES | −0.9 ± 2.9 |
| Ask 90%+, NO | −2.9 ± 1.9 |
| Quote width under 5 cents (2,759 legs) | −3.6 ± 1.0 |
| Shrinkage 20 / 80 instead of 40 | −3.2 ± 1.1 / −3.0 ± 1.1 |
| Unshrunk share, 40+ prior rebounds | −2.6 ± 1.4 |
| `oz` flag (offensive-rebound share) | −2.3 ± 0.9 |
| `dz` flag (contested-like share of defensive rebounds) | **+1.6 ± 1.1** |
| Starters / bench | −2.4 ± 1.9 / −3.8 ± 1.9 |
| **Top sextile only (`cz ≥ 0.442`)** | **−1.0 ± 1.9** |
| **Band 0.156–0.442 only** | **−4.1 ± 1.8** |
| **Drop the five worst flagged players (80 legs)** | **−1.8 ± 1.4** |
| Guards / forwards / centres | −6.6 ± 1.6 / +0.5 ± 3.2 / −3.3 ± 4.0 |

Gap by sextile of `cz` (lowest to highest): +1.4, −0.5, +0.4, +0.9, **−4.0**, −1.2.

**Why this is not a rule.**
1. **No dose-response.** The gap sits in the fifth sextile; the players with the most extreme share (sixth sextile) are close to their ask. A real contested-share effect should be strongest at the extreme.
2. **The topic's own component points the other way.** The flag built on contested-like share of defensive rebounds is +1.6 ± 1.1. The gap comes from offensive-rebound share, the proxy CLA-067 already holds.
3. **Concentration.** Five of 102 flagged players (Kris Murray, Brayden Burries, Ace Bailey, Ausar Thompson, Derrick White) carry almost half of it.
4. **The continuous feature fails** (§5.3), which is the tercile-cell trap CLA-069 documented.
5. **It does not improve calibration at the executable price** (§5.4).

### 5.3 Logistic with the ask as offset (date-clustered)

Coefficient per 10 share points; negative means the leg does worse than its ask.

| Model | All 2,919 | YES 1,197 | NO 1,722 | Ask 90%+ 894 |
|---|---:|---:|---:|---:|
| `cz` continuous | −0.099 ± 0.081 (z −1.2) | −0.201 ± 0.150 | −0.024 ± 0.149 | −0.209 ± 0.123 (z −1.7) |
| `oz` (with `dz`) | −0.148 ± 0.061 (z −2.4) | −0.210 ± 0.140 | −0.103 ± 0.109 | −0.284 ± 0.150 |
| `dz` (with `oz`) | +0.065 ± 0.101 | −0.027 ± 0.172 | +0.133 ± 0.146 | +0.050 ± 0.212 |
| Flag `cz ≥ 0.156` | −0.236 ± 0.083 (z −2.9) | −0.250 ± 0.161 | −0.228 ± 0.143 | −0.289 ± 0.103 |
| Flag, controlling bench and baseline minutes | −0.212 ± 0.088 (z −2.4) | −0.221 ± 0.181 | −0.202 ± 0.140 | −0.220 ± 0.121 (z −1.8) |

### 5.4 Expanding refits: does the twin beat the ask?

Nine test dates (Dec 10–25), each scored by a fit on earlier dates only. Δ is against the model with a refitted intercept; "intercept" is that model against the raw ask.

| Subset | Legs | Brier at ask | Brier at production `cp` | Intercept | + flag | + `oz` | + `cz` |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 2,233 | 0.1306 | 0.1298 | +0.0004 ± 0.0003 | −0.0001 ± 0.0002 | +0.0001 ± 0.0002 | +0.0003 ± 0.0003 |
| Ask 90%+ | 686 | 0.0652 | 0.0639 | +0.0000 ± 0.0001 | +0.0001 ± 0.0001 | +0.0000 ± 0.0002 | +0.0001 ± 0.0001 |
| YES | 918 | 0.1447 | 0.1438 | −0.0002 ± 0.0003 | −0.0000 ± 0.0005 | +0.0000 ± 0.0005 | +0.0004 ± 0.0006 |
| NO | 1,315 | 0.1208 | 0.1200 | +0.0009 ± 0.0003 | −0.0002 ± 0.0002 | +0.0002 ± 0.0003 | +0.0003 ± 0.0002 |
| YES 90%+ | 271 | 0.0844 | 0.0819 | −0.0001 ± 0.0001 | +0.0003 ± 0.0002 | +0.0001 ± 0.0003 | +0.0001 ± 0.0002 |
| NO 90%+ | 415 | 0.0527 | 0.0522 | +0.0001 ± 0.0002 | −0.0001 ± 0.0002 | −0.0001 ± 0.0002 | +0.0000 ± 0.0001 |

The fitted flag coefficient was negative on every refit (−0.17 to −0.28). On the test dates flagged legs hit 81.2% against an ask of 83.1% and unflagged legs 84.8% against 83.7%. The direction held, but the size is too small to lower Brier. **The ask is not improved by the twin in any class.**

### 5.5 Guards: an exploratory subgroup

Found after the fact, one of three position cuts.

| Check | Flagged guards minus other guards |
|---|---:|
| All guard legs (413 flagged / 896), date-clustered | −6.6 ± 1.6 |
| Player-clustered (106 guards) | −6.6 ± 2.2 |
| YES / NO | −8.1 ± 3.2 / −5.7 ± 2.5 |
| First 8 dates / last 7 dates | −6.9 ± 2.1 / −6.2 ± 2.5 |
| Ask 90%+ (150 flagged / 334) | −4.6 ± 1.2 |
| Without Burries, Bailey, Thompson, White | −4.2 ± 2.1 |
| Box panel, guard floors ≥ 90% (85 / 100) | −4.2 ± 2.9 |
| Box panel, guard NO ceilings ≤ 10% (1,607 / 2,891) | −0.3 ± 0.6 |

It replicates across both halves and both sides of the real-leg panel, but the box panel shows no ceiling effect for the same guards, and their residual spread (SD 1.04) is no wider than mid-tercile guards (1.04). Treat it as a forward-test hypothesis (§8.5, test T2), not a finding.

### 5.6 Smaller classes

- **Placed *PROT rebounds legs** (Dec 21–25): 95 of 189 joined, one void. Flagged 26 of 30 (86.7%, mean ask 87.2%); unflagged 58 of 64 (90.6%, ask 88.2%). Difference −3.9 points with a standard error near 7.
- **Real star YES floors at ask 90%+** (28+ baseline minutes, starter): low share 84 of 89 (94.4%, ask 92.2%); middle 39 of 43 (90.7%, ask 93.0%); high 45 of 51 (88.2%, ask 92.4%). Ordered the same way as §5.1, on 183 legs.
- **BP-87-eligible rebounds NO legs** (rung 16+, ask ≥ 0.92): 2 joined legs. No sample.
- **Dabble** rebound-type legs (rebounds, combos, double-double): 49 of 151 graded legs joined. Flagged 9 of 15, unflagged 24 of 34.
- **Tail-total boosters.** Team-level twin (both teams' pooled as-of contested-like share, and combined offensive rebounds per game) against 2,352 walk-forward legs. Outcome minus the leg's line-relative prior, by tercile, game-clustered:

| Family | Low | Middle | High |
|---|---:|---:|---:|
| NO Over, by share | −1.9 ± 3.4 | +4.8 ± 1.2 | +1.5 ± 2.5 |
| YES Over, by share | +5.2 ± 1.1 | −2.2 ± 3.3 | +2.4 ± 2.3 |
| NO favourite, by share | +0.3 ± 3.0 | +2.5 ± 2.6 | +4.8 ± 2.2 |
| NO underdog, by share | −5.7 ± 3.5 | +2.7 ± 1.7 | −0.4 ± 2.7 |
| NO Over, by offensive-rebound volume | +2.6 ± 2.0 | +2.2 ± 2.2 | −0.4 ± 3.3 |
| YES Over, by offensive-rebound volume | +4.6 ± 1.3 | −0.3 ± 3.1 | +1.1 ± 2.6 |
| NO favourite, by offensive-rebound volume | −0.5 ± 3.5 | +4.3 ± 1.6 | +3.6 ± 2.7 |
| NO underdog, by offensive-rebound volume | −5.8 ± 3.5 | +0.9 ± 2.6 | +1.6 ± 1.6 |

Each family runs above its prior on average (the prior is conservative by 1–2 points), so cells should be compared with each other, not with zero. Only NO-favourite legs are ordered by share (+0.3, +2.5, +4.8), and the high-minus-low difference is 4.5 ± 3.7. The totals families are not ordered on either feature. The tercile cuts here are in-sample, which favours finding something; nothing was found. **Reject for boosters.**

---

## 6. By-product: opponent contest pressure (opponent offensive-rebound rate)

This is not the player-share statistic. It is the opponent side of the same idea: a team that crashes the offensive glass turns the other team's uncontested defensive rebounds into contested ones. It surfaced when I tested whether low-share ("uncontested-dependent") players suffer against crashing opponents. The interaction was not there; the opponent main effect was.

### 6.1 Definition

For team *T* before game *g* (at least 5 earlier games on disk):

`opp_orb = Σ T's offensive rebounds / (Σ T's offensive rebounds + Σ defensive rebounds of T's opponents)` over all earlier games, player-credited rebounds only.

Flag `opp_crash` = the leg's opponent has `opp_orb ≥ 0.2936`. Low flag: `< 0.256`. Both are terciles over the 1,773 panel rows dated before Dec 3. League as-of mean at season end: 0.2724. Vendor ORB% runs about 3 points higher because it counts team rebounds [R, CLA-109], so these cuts apply to this definition only.

### 6.2 Box panel [V]

Residual = rebounds minus (own per-36 rate × minutes actually played). 3,296 player-games at 15+ baseline minutes.

| Measure | Facing `opp_crash` | Other games | Difference |
|---|---:|---:|---:|
| Player-games (team-games; opponents) | 881 (119; 14) | 2,415 (329; 26) | |
| Rebounds ÷ expected at actual minutes | 0.936 | 0.993 | |
| … November / December | 0.949 / 0.926 | 1.000 / 0.989 | |
| Residual, rebounds per player-game | −0.293 | −0.036 | **−0.257 ± 0.086** (team-game clusters), ± 0.096 (date), ± 0.101 (opponent team) |
| … November only | | | −0.215 ± 0.116 |
| … December only | | | −0.328 ± 0.130 |
| Minutes minus baseline | +0.13 | +0.40 | not a minutes effect |
| Closing total | 221.4 | 225.4 | flagged opponents play lower totals |
| Team spread (positive = underdog) | +2.3 | −0.9 | flagged opponents are favoured on average |
| Centres: rebounds ÷ expected | 0.893 | 1.021 | |
| Guards | 0.911 | 0.984 | |
| Forwards | 0.989 | 0.985 | no effect |
| Starters at 28+ baseline minutes | 0.931 | 0.993 | |

The residual rows were computed with the unrounded tercile cut (885 / 2,411 rows); rounding the cut to 0.2936 moves four rows.

Dose-response, rebounds ÷ expected by sextile of `opp_orb` (lowest to highest): **1.032, 1.004, 0.985, 0.965, 0.931, 0.946**.

Floor rungs, out-of-fold base residual, flagged minus unflagged (team-game clusters):

| Subset | Difference |
|---|---:|
| All floor rungs (949 / 2,920) | **−0.038 ± 0.015** |
| Floors ≥ 90% (341 / 1,063) | −0.032 ± 0.015 |
| … early folds / late folds | −0.025 ± 0.021 / −0.038 ± 0.022 |
| Floor rows before Dec 3 / from Dec 3 | −0.042 ± 0.022 / −0.038 ± 0.021 |
| Star floors ≥ 90% (204 / 684) | −0.005 ± 0.016 |
| All ceiling rungs (NO side) | +0.002 ± 0.007 |
| NO ceilings ≤ 10% | 0.000 ± 0.005 |

Floor residual by sextile: +1.6, +2.3, +2.7, +1.3, −0.6, −4.0 points.

The size is plausible on mechanics alone: an opponent at 31% offensive-rebound rate instead of 27% leaves about 5% fewer defensive rebounds, and defensive rebounds are about 73% of a player's total.

### 6.3 Real Kalshi YES rebounds legs [V]

| Test | Flagged | Unflagged | Difference |
|---|---:|---:|---:|
| All YES legs: n / hit − ask | 259 / −9.1 | 938 / +0.9 | **−10.0 ± 3.3** (date), ± 3.1 (team-game), ± 2.2 (opponent team) |
| First 8 dates | 101 | 378 | −10.5 ± 6.3 |
| Last 7 dates | 158 | 560 | −9.6 ± 3.8 |
| Ask 90%+: hits / legs | 62 / 76 (81.6%, ask 92.2%) | 252 / 269 (93.7%, ask 92.6%) | −11.7 ± 4.9 |
| Quote width under 5 cents | 232 | 901 | −7.0 ± 2.9 |
| Rung 2+ | 143 | 479 | −4.4 ± 4.3 |
| Rung 4+ and higher: hit vs ask | 116: 66.4% vs 79.4% | 459: 84.3% vs 81.0% | **−16.3 ± 4.5** |
| Close games (spread under 6) / wider | 183 / 76 | 557 / 381 | −9.1 ± 4.4 / −12.5 ± 4.3 |
| Team is underdog / favourite | 159 / 100 | 415 / 523 | −9.2 ± 2.7 / −10.3 ± 6.9 |
| Starters / bench | 140 / 119 | 596 / 342 | −10.7 ± 3.3 / −8.4 ± 5.0 |
| Starters at 28+ baseline minutes | 109 | 461 | −9.4 ± 3.6 |
| Centres / guards / forwards | 47 / 117 / 95 | 183 / 351 / 404 | −23.7 ± 9.2 / −10.3 ± 5.4 / −2.2 ± 5.7 |
| Against production `cp` instead of ask | 259 | 938 | −9.8 ± 3.2 |
| Without BOS, CHA, MEM as opponent | 148 | 921 | −6.0 ± 2.9 |
| Low flag (`opp_orb < 0.256`) vs rest | 357 / +1.7 | 840 / −2.6 | +4.3 ± 2.4 |
| **NO legs** (386 flagged / 1,336) | +0.1 | +0.1 | 0.0 ± 2.5 |

Errors are date-clustered unless stated. Flagged YES legs come from 9 opponents, 11 dates and 37 team-games.

Gap by sextile of `opp_orb`: +2.9, 0.0, −1.0, +1.4, **−9.7, −7.8**. All nine flagged opponents in the leg sample were negative (BOS −16.4, MEM −14.4, CHA −12.9, TOR −9.9, GS −9.2, POR −6.2, MIN −4.0, LAL −3.7, HOU −2.4; GS and POR are one game each). Realized minutes were no lower on flagged legs (+1.2 vs +1.1 against baseline). The position pattern matches the box panel: centres and guards lose rebounds, forwards do not.

Continuous version with the ask as offset: −0.408 ± 0.163 per 5 points of opponent rate on YES legs (z −2.5; unchanged with twin-flag and bench controls); +0.099 ± 0.171 on NO legs.

Placed *PROT rebounds legs: 15 of 18 flagged (83.3%, ask 88.3%) vs 69 of 76 (90.8%, ask 87.8%). Same direction, 18 legs.

### 6.4 Out-of-sample rule test

Rule: on each of the last nine dates, shift the log-odds of flagged YES legs by the gap observed on earlier dates only (shifts ran −0.25 to −0.59); leave other legs at the ask.

| | Legs | Brier at ask | Brier with rule | Hit | Ask | Rule |
|---|---:|---:|---:|---:|---:|---:|
| All YES legs, Dec 10–25 | 918 | 0.1447 | **−0.0016 ± 0.0014** | | | |
| Flagged legs only | 194 | 0.2095 | 0.2019 | 71.6% | 83.0% | 75.7% |

A linear-in-rate refit gave −0.0006 ± 0.0006 on all YES legs and +0.0010 ± 0.0007 on YES legs at 90%+, so the gain is not established for the 90%+ class. On the first six leg dates alone the gap was −4.7 ± 7.5 (65 flagged legs); on the last nine it was −11.8 ± 3.8.

### 6.5 Holdout on legs never examined [V]

The join through the player panel dropped 825 rebounds legs (games with no box score on disk, or players with fewer than 8 earlier games). The opponent flag needs only the opponent's earlier games, so it can be computed for every leg from the panel's `teams` field. After the cut (0.2936) and the direction were frozen, I scored the dropped legs for the first time.

| Sample | Flagged: n / hit − ask | Unflagged: n / hit − ask | Difference (date-clustered) |
|---|---:|---:|---:|
| Analysed YES legs (same 259 / 938 as §6.3, recomputed this way) | 259 / −9.1 | 938 / +0.9 | −10.0 ± 3.3 |
| **Holdout YES legs** (14 dates; 42 on Dec 22, 201 on Dec 23, 53 on Dec 25) | **63 / 0.0** (84.1% vs 84.1%) | 274 / −4.3 (79.2% vs 83.5%) | **+4.2 ± 5.2** |
| Holdout YES, rung 4+ | 30 / +1.9 | 126 / −4.6 | +6.5 ± 8.2 |
| Holdout YES, ask 90%+ | 20 / −3.3 | 86 / +3.6 | −6.8 ± 3.9 |
| Holdout NO legs | 92 / −1.6 | 396 / −0.6 | −1.0 ± 2.3 |
| All 17 dates, YES | 322 / −7.3 | 1,212 / −0.3 | −7.0 ± 3.0 |
| All 17 dates, YES rung 4+ | 146 / −9.9 | 585 / +1.6 | −11.6 ± 4.3 |
| All 17 dates, YES ask 90%+ | 96 / −9.1 | 355 / +1.7 | −10.7 ± 3.5 |
| All 17 dates, NO | 478 / −0.3 | 1,732 / −0.1 | −0.2 ± 2.8 |

Holdout flagged opponents: TOR 13 legs (+2.5), DAL 11 (−2.5), HOU 11 (−13.0), POR 10 (+18.3), MEM 6, MIN 6, CHA 5, BOS 1.

**Reading.** Sixty-three flagged legs cannot confirm or reject a 3–4 point effect (the interval runs from −6 to +14), but they are about 2.7 standard errors away from the −10 seen in the analysed panel. The honest size is the box-panel one. The holdout is why this stays a log-only annotation.

### 6.6 Caveats

- **Holdout failed to reproduce** the real-leg gap (§6.5).
- **Post hoc.** It came out of a moderator test, and several subsets were examined afterwards.
- **Effect size.** The box panel says 3–4 points on floors; the analysed real legs said 10 and the holdout said none. Plan on the box-panel size at most.
- **Few opponents.** Flagged legs come from nine opponents on eleven dates. Without Boston, Charlotte and Memphis the gap is −6.0 ± 2.9.
- **Confounded with opponent quality.** Flagged opponents are favoured by 2.3 points on average and play totals 4 points lower. The gap holds in close games and for underdogs and favourites separately, but opponent identity is not separable from the rate in one season.
- **Stars disagree across panels.** Box-panel star floors at 90%+ show nothing (−0.5 ± 1.6) although star rebounds per minute fall (0.931 vs 0.993); real star YES legs show −9.4 ± 3.6.
- **Overlap.** December box rows and real legs share games. Only the November box rows are independent of the leg sample.
- **Earlier work.** CLA-138 (finished the same hour) carried opponent offensive- and defensive-rebound rate as a ladder arm on its own box panel. It reported the same sign (the arm "points the right way" on all floor rungs at z 2.9; 90%+ floors by opponent tercile +0.4 / +2.0 / −1.4 points; floor Brier 0.1504 → 0.1502) and rejected it for lack of Brier gain. It did not test the feature on real legs. The two box panels are built from the same 344 games, so this is agreement between two builds, not independent evidence. CLA-109's rejected pool arm counted opponent offensive rebounds as *available chances*, which raises the expected pool against a crashing opponent, the opposite of what happens to the player.

---

## 7. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES) | Player twin: no gain (Δ Brier +0.0001; flag −1.7 ± 1.6). Opponent flag: mixed for stars. | No change. *PROT stays on every YES player prop. Log both flags. |
| 90%+ legs, both sides | Twin does not beat the ask (0.0652 → +0.0001). | No change. |
| NO ceilings | No effect from either arm (twin −0.3 ± 0.5; opponent 0.0 ± 0.5 in the box panel; 0.0 ± 2.5 on real legs). BP-87 already restricts rebounds NO to 16+ at ask ≥ 0.92 and model ≥ 0.92 (`preplacement_gate.py:3551-3563`, file at 4,060 lines when read). | No change; nothing here supports loosening or tightening BP-87. |
| Right-tail breakouts | High-share players have a slightly fatter upper tail (10.7% vs 8.1% above +1.5 SD) but base 10–20% rungs are not ordered by tercile. | No YES tilt. |
| Tail-total / spread boosters | Null. | Reject. |
| Dabble 16-leg accuracy | 49 legs; unreadable. Slips stay at exactly 16 legs. | Log the opponent flag on rebounds "More" legs. |
| Combo multiplier efficiency | Neither flag changes a quote; any value is in avoiding weak legs. | See dollar example below. |
| Pre-bet and post-mortem audit | Both flags are cheap to compute from files the audit already reads. | Add as shadow annotations (§8.4). |

**Dollar illustration (arithmetic, not a backtest).** A 10-leg ticket at 93% per leg lands all ten 48.4% of the time. If one of those legs is a YES rebounds floor against a flagged opponent and is truly 4 points weaker (the box-panel size), the ticket lands 46.3% of the time. Over 100 tickets at $5 ($500 staked) that is about 2 fewer tickets with every leg landing. If the effect is real, swapping that leg for a different player's floor at the same price, which the standing exposure rule already prefers over moving to a tighter rung, recovers it; if it is not, the swap costs nothing. The holdout in §6.5 is the reason this is not yet a rule. The player-share flag at its measured 3.2 points on two legs would move the same ticket from 48.4% to 45.1%, but §5.2 gives no confidence that gap is real.

---

## 8. Implementable specification

### 8.1 Feature definitions

| Field | Definition |
|---|---|
| Rebound context | For each play with `type.text` containing "Rebound" and a participant: side = "Defensive" in type text ? `d` : `o`; context from the latest earlier play with `shootingPlay == true` and `scoringPlay != true`: free throw `f`; text contains "blocks" `b`; `pointsAttempted == 3` → `3`; distance parsed from `(\d+)-foot` ≥ 10 → `j`, < 10 → `p`; no distance and type matches `Layup|Dunk|Tip|Hook|Finger Roll|Putback|Alley` → `p`; otherwise `j`. The stored miss is cleared after a credited rebound. |
| `cl`, `O`, `D`, `cd`, `n` | Sums over the player's games on earlier UTC days: `O` = all `o*`; `D` = all `d*`; `cd` = `dp + db`; `cl = O + cd`; `n = O + D`. |
| `m_pos` | Pooled `cl / n` (and `O / n`, `cd / D`) for the player's ESPN position over all earlier days. |
| `ctw_z10` (`cz`) | `((cl + 40·m_pos) / (n + 40) − m_pos) × 10` |
| `orsh_z10` (`oz`) | same with `O` |
| `cdsh_z10` (`dz`) | `((cd + 30·m_cd) / (D + 30) − m_cd) × 10` |
| `opp_orb` | §6.1; null if the opponent has fewer than 5 earlier games on disk |

### 8.2 Thresholds (frozen for the forward test)

| Flag | Rule | Applies to |
|---|---|---|
| `flag_ctw_hi` | `ctw_z10 ≥ 0.156` | rebounds legs, both sides |
| `flag_ctw_lo` | `ctw_z10 < −0.231` | rebounds legs, both sides |
| `flag_opp_crash` | `opp_orb ≥ 0.2936` | YES rebounds legs (and PRA / rebound combos, logged separately) |
| `flag_opp_soft` | `opp_orb < 0.256` | YES rebounds legs |
| Audit annotation text | "Rebounds floor vs top-tercile offensive-rebounding opponent (shadow, log only)" | when `flag_opp_crash` on a YES rebounds leg |

None of these blocks, warns on or resizes a leg. I do not recommend acting before the forward test ends; if the owner chooses to anyway, the action consistent with the standing rules is to **switch to a different player's floor**, keeping Protected Picks and *PROT.

### 8.3 Prototype

`research/claude_architect/reports/CLA-139_scripts/cla139_reb_context_twin.py` implements the classifier, the as-of accumulators, both feature sets and the shadow row. **It has not been run** (Python is refused in this runner); run `--selftest` first. Core logic:

```
for day in sorted(utc_days):
    for game in games_on(day):                      # features use state through day-1 only
        for player in boxscore(game):
            f = state.player_features(player.id, player.pos)     # cz, oz, dz or None
            o = state.opp_features(opponent_of(player.team))     # opp_orb or None
            emit(shadow_row(game, player, f, o))
    for game in games_on(day):                      # update only after the whole day is emitted
        state.update(classify_game(game), boxscore(game))
```

### 8.4 Shadow-output schema

One JSON line per candidate rebounds leg, written by the pre-bet audit; graded fields appended by the post-mortem.

```
{
  "twin_version": "cla139-v1",
  "ts_utc": "2026-12-27T23:10:05Z",
  "slate_date": "2026-12-27",
  "ticker": "KXNBAREBPROT-26DEC27XXXYYY-XXXPLAYER0-4",
  "side": "yes", "stat": "reb", "rung": 4, "prot": true,
  "espn_event_id": "4019xxxxx", "player_id": "1234567", "player": "…",
  "team": "XXX", "opp": "YYY", "pos": "G",
  "asof_last_game_day": "2026-12-26",
  "n_reb_prior": 141, "ctw_share_raw": 0.455, "pos_mean_asof": 0.424,
  "ctw_z10": 0.24, "orsh_z10": 0.31, "cdsh_z10": -0.05,
  "flag_ctw_hi": true, "flag_ctw_lo": false,
  "opp_orb_asof": 0.301, "opp_games_prior": 29, "lg_orb_asof": 0.272,
  "flag_opp_crash": true, "flag_opp_soft": false,
  "ask": 0.91, "bid": 0.89, "model_p": 0.93, "cal_p": 0.92,
  "source": "espn_pbp_twin",
  "action": "log_only",
  "graded": {"result": null, "actual": null, "minutes": null}
}
```

`source` becomes `nba_stats_tracking` if the true fields are ever collected (§8.6).

### 8.5 Promotion criteria (written before any forward data)

**T1 — opponent crash flag on YES rebounds floors (primary).**
- Sample: at least 300 new flagged YES rebounds legs with quote width under 5 cents, on at least 15 new slates, from at least 8 distinct flagged opponents. Legs dated on or before Dec 25, 2026 do not count (they are the analysed panel and the §6.5 holdout). Compute the flag from the opponent's earlier games directly, as in §6.5, so that no leg is dropped for a missing box score.
- Pass if all hold: (a) flagged minus unflagged hit − ask ≤ −4 points with date-clustered z ≤ −1.64; (b) at least 70% of flagged opponents with 15+ legs are negative; (c) the §6.4 rule, refit on earlier dates only, has Brier no worse than the ask on all YES legs and better on flagged legs; (d) new box data show rebounds ÷ expected below 0.97 against flagged opponents.
- If it passes: propose to the owner a soft pre-placement rule, "for a YES *PROT rebounds floor at rung 4+ against a flagged opponent, switch to a different player". Never a tighter rung, never without protection.
- If the gap is between −2 and −4 after 300 legs, extend to 600. If it is above −2, close it as a negative result.
- Power note: 300 flagged legs detect an 8-point gap with about 80% power before clustering; a 4-point gap needs about 1,200.

**T2 — player-share flag on guards (secondary, exploratory).**
- Sample: at least 400 new flagged guard rebounds legs on at least 15 slates.
- Pass only if flagged minus unflagged ≤ −4 points with player-clustered z ≤ −2 **and** the top sextile (`ctw_z10 ≥ 0.442`) is at least as bad as the 0.156–0.442 band. Otherwise drop the flag from the log.

**T3 — player-share twin as a probability input.** Closed. Re-open only with true tracking fields (§8.6).

### 8.6 If the true tracking fields become available

- Endpoint per the catalog: NBA Stats `leaguedashptstats` with `PtMeasureType=Rebounding`; game level `boxscoreplayertrackv3` [R, catalog; header names U]. Validate returned headers on the first pull.
- **Store one dated snapshot per day.** A single season-to-date snapshot joined to earlier games leaks each game's own result (the KenPom / Cleaning the Glass trap). Prefer game-level rows and build as-of sums locally.
- First check: correlate true contested share of defensive rebounds with the twin's `cdsh` and measure its odd-even reliability. If reliability is under 0.5 at 40 defensive rebounds per half, stop.
- Then rerun §3 unchanged with the true share in place of `cz`. Pass mark: Brier improvement with date-clustered z ≥ 2 in at least one 90%+ class on the box panel **and** no deterioration against the ask in expanding refits.

---

## 9. Traps met

- **Tercile flag vs continuous feature.** The player-share flag reached z −2.9 while the continuous feature sat at z −1.2 and the top sextile was flat. Always print finer bands.
- **Composite beating both components.** On 90%+ box floors the composite flag was −2.5 ± 1.2 while each component was zero. Treat that pattern as noise.
- **Shrinkage makes the top tercile start close to the mean.** `ctw_z10 ≥ 0.156` is a shrunk share only 1.6 points above the position mean.
- **ESPN lists wings as G.** Ausar Thompson and Ace Bailey carry the guard subgroup; the position centring is only as good as the label.
- **Rounded cuts move rows.** A first pass with the opponent cut typed as `0.294` flagged 254 YES legs instead of 259. Every number in §6 now uses 0.2936 (or the unrounded value where noted). Store cuts at four decimals or more.
- **Real-leg rows are tracked quotes.** Many rungs per player-game share one outcome; only clustered errors are meaningful.

## 10. Files

All under `research/claude_architect/reports/CLA-139_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `rc139.jsonl` | 6,713 | One row per player-game with a rebound: context counts |
| `f139.jsonl` | 3,965 | CLA-109 panel rows plus as-of twin sums and position means |
| `wf139.jsonl` | 8 + 15,552 | Fold weights and out-of-fold rung rows, six arms |
| `legs139.jsonl` | 2,919 | Real Kalshi rebounds legs with twin features |
| `opp139.jsonl` | 3,965 | As-of opponent offensive-rebound rate, own defensive-rebound rate, league mean, one row per panel row |
| `cla139_reb_context_twin.py` | — | Prototype, not executed |
| `README.md` | — | Field guide and the `jq` programs |
