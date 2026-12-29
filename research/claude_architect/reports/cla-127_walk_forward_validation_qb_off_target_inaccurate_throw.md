# CLA-127 — Walk-forward validation: QB off-target / inaccurate throw %

Claude Architect, Worker 6. Written 2026-12-26 (PT). Research only: no production code, database, order, RFQ or daemon was touched.

**Verdict: REJECT for live use. Log the fields in shadow only.** A quarterback accuracy number built strictly from information available before kickoff does not improve the hit rate, calibration or Brier score of 90%+ legs, protected floors, NO ceilings or tail-total boosters. Stake effect of this brief: **$0.00**; no ticket, rung or Protected setting changes.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report or note, **[P]** proposed, not tested.

---

## 1. Findings

1. **The charted stat itself cannot be backtested from disk.** PFF `accuracy_percent` exists as one season-to-date snapshot (2026-12-26). PFR `passing_bad_throw_pct` and FTN `is_catchable_ball` are not in the repo [M: file search]. I therefore tested two as-of twins built from nflverse weekly rows (2020–2026): a depth-adjusted one from CPOE (`qb_inacc8`) and a raw one from incompletions (`qb_incomp8`). Across 35 qualified 2026 quarterbacks the twins correlate 0.80 and 0.88 with PFF inaccuracy (`100 − accuracy_percent`) [M].
2. **Accuracy barely persists game to game.** The as-of twin explains 2.3% of the next game's accuracy (r = 0.152, 2,870 starts). A season-to-date number that includes the game being predicted shows r = 0.365. On 2026 games the PFF snapshot shows r = 0.270 against the as-of twin's 0.088 [M]. Most of what a snapshot appears to "predict" is the game already inside it.
3. **Quarterback legs: no gain.** 2,378 starter-games, test seasons 2022–2026, 17 rungs (pass yards, completions, pass TDs, interceptions; YES floors and NO ceilings). Of 68 honest feature × rung tests, 13 improved Brier at the point estimate, 1 with t ≥ 1.96 and 4 with t ≤ −1.96 [M]. That is what chance produces.
4. **Receiver legs: no gain.** 7,430 WR/TE player-games per market, test seasons 2023–2026, 14 rungs. Of 70 honest tests, none reached t ≥ 1.96; best t was 1.06 [M]. Protected-style floors (15+ yards, 2+ receptions) hit 95.4% and 96.4% with a bottom-third-accuracy quarterback against 94.3% and 94.6% with a top-third one. The sign is the opposite of the hypothesis.
5. **Worst-decile flag (the "Anthony Richardson" case): no veto.** Receiver 15+ yard floors rated 90%+ hit 92.6% when the starter is in the worst tenth for accuracy (95 legs) against 94.2% otherwise: −1.6 points, standard error 2.8 [M]. Reception floors hit 95.6% flagged against 94.6% overall. NO ceilings hit 97.5% flagged against 96.7% overall at 100+ yards. Nothing clears noise.
6. **Tail-total and spread boosters: no gain.** With closing total and spread as controls, mean quarterback inaccuracy did not significantly improve any of 11 game-tail classes (best t 0.91) and significantly worsened one (YES Over close−21, t −3.10). Team-total tails: 0 of 5 classes improved even at the point estimate; one worsened (t −2.18) [M]. An apparent pattern (games with two accurate quarterbacks break NO-Over ceilings more often) came entirely from 2022–2023 and vanished in 2024–2026.
7. **The market already holds the information.** Twin inaccuracy correlates −0.38 with the closing implied team total [M]. A leg priced or modelled off the closing line and the player's own recent box scores has already absorbed it.
8. **Even perfect foresight of the season number adds little.** The leaky full-season version beat the baseline with t ≥ 1.96 on 1 of 17 quarterback rungs and 2 of 14 receiver rungs. That bounds what a true charted off-target feed could add at the season-aggregate level.
9. **Real legs.** The placed-ticket ledger holds 22 unique Kalshi NFL passing legs (Dec 14–25), 16 hits. All 6 misses belong to quarterbacks the worst-decile flag would not have marked; 3 of them are one Patrick Mahomes game (109 yards, 0 TDs) [M]. Dabble has 40 graded NFL legs and none is a passing leg [M]. There is no real-price sample large enough to overturn the walk-forward result.
10. **Two side observations, shadow only [M, post hoc]:** (a) when the starter has no 80-attempt history (rookie or backup; about 10% of team-games), his receivers' outcomes compress: 15+ yard floors hit 3.2 points above the model and NO 100+ yards hits 1.7 points above it (840 player-games, t 2.1 to 2.6); (b) those same games clear YES Over (close − 21) 98.8% of the time against 96.9% expected (244 games). Neither is the brief's feature, neither was pre-registered, and neither is promoted.

---

## 2. What could and could not be tested

| Source | Field | On disk | Usable walk-forward? |
|---|---|---|---|
| PFF `passing_summary.csv` | `accuracy_percent`, `aimed_passes` | One snapshot, 2026-12-26 | No. Season-to-date; joining it to 2026 games leaks the outcome |
| PFR weekly advanced passing | `passing_bad_throws`, `passing_bad_throw_pct` | Not in repo | No |
| FTN charting | `is_catchable_ball` | Not in repo | No |
| nflverse weekly player rows | completions, attempts, `passing_cpoe`, air yards, TDs, INTs | 2020–2026 (7 files) | Yes |
| nflverse games | closing spread and total, starting-QB ids | 1999–2026 | Yes |

PFF `accuracy_percent` is adjusted completion percentage: (completions + drops) / aimed passes [C: CLA-066 §3]. It is not ball-placement charting and it does not separate overthrows from underthrows. Anthony Richardson's PFF figure is 31.4% inaccurate on 86 aimed passes; the 21% in the catalog note is a different, narrower definition [C: catalog line 22].

Web access is withheld in this runner, so no PFR or FTN file was fetched. Python and DuckDB are also refused here; every number below comes from single-line `jq` programs over JSONL extracts (`CLA-127_scripts/README.md`).

**Scope.** NFL only. The stat does not exist for the other five core sports; NCAAF has no charted accuracy source on disk and no CPOE. Soccer, tennis and UFC are out of scope and absent.

---

## 3. Feature definitions (exact)

For a team-game with kickoff week index `t = season × 100 + week`:

- **Starter** `qs`: the starting quarterback id from the nflverse games file (known before kickoff in practice). A conservative variant `eqb` uses the previous team game's primary passer; it equals `qs` in 84–89% of team-games by season.
- **Window** `H`: the starter's last 8 games with ≥ 10 attempts, strictly before `t`, from the current or previous season. Require Σattempts ≥ 80; otherwise all fields are null and `qb_nohist = 1`.
- `qb_inacc8 = − Σ(cpoe_g × att_g) / (Σatt_g + 150)`. Units: CPOE points, shrunk toward 0 with 150 pseudo-attempts. Positive = less accurate than expected for throw depth.
- `qb_incomp8 = (Σ(att_g − cmp_g) + 150 × 0.34997) / (Σatt_g + 150)`. The constant is the 2020–2021 league incompletion rate.
- `qb_acc_bucket`: `accurate` if `qb_inacc8` < c1, `inaccurate` if ≥ c2, else `mid`; `worst10 = 1` if ≥ c9. Cuts are the 33rd, 67th and 90th percentiles of training seasons.

| Test season | c1 | c2 | c9 |
|---|---:|---:|---:|
| 2022 | −1.711 | 0.174 | 2.035 |
| 2023 | −1.449 | 0.425 | 2.124 |
| 2024 | −1.449 | 0.426 | 2.274 |
| 2025 | −1.512 | 0.340 | 2.159 |
| 2026 | −1.536 | 0.321 | 2.224 |

- Game level: `g_inacc` = mean of the two starters' `qb_inacc8`; `g_worse` = the larger; `d_inacc` = favourite minus underdog; `g_nohist` = number of starters with no window (0, 1, 2).
- **Leak canary** `qb_inacc_szn`: the same formula over all of the quarterback's games that season, including the game predicted and later ones. Never a live feature; it measures how much a snapshot inflates results.

Three provider columns must stay separate when real feeds arrive: `pff_adj_incompletion`, `pfr_bad_throw`, `ftn_uncatchable` [C: CLA-066 §6.1].

---

## 4. Twin validity, persistence and the snapshot leak [M]

Base table: 3,833 team-games 2020–2026 (3,677 regular season). The earlier attempt's quarterback extract was verified against the seven source CSVs (4,392 rows; attempts 128,167, completions 82,775, yards 909,530, TDs 5,733, INTs 2,885 all match).

**Coverage.** A window exists for 411 of 456 team-games in 2026 (90%) and 91% across 2021–2025.

**Does the twin measure what PFF measures?** 35 quarterbacks with 150+ PFF attempts, 2026:

| Twin | r with PFF `100 − accuracy_percent` |
|---|---:|
| Season-to-date CPOE twin | 0.801 |
| Season-to-date incompletion twin | 0.879 |
| Latest last-8 CPOE twin | 0.764 |
| Latest last-8 incompletion twin | 0.837 |

PFF inaccuracy ranges 20.8% to 35.0% across those 35.

**Does it persist?** Starts with 15+ attempts, 2021–2026:

| Predictor → same-game outcome | n | r |
|---|---:|---:|
| As-of `qb_inacc8` → game −CPOE | 2,870 | 0.152 |
| As-of `qb_incomp8` → game incompletion rate | 2,870 | 0.146 |
| Leaky season value → game −CPOE | 2,870 | 0.365 |
| 2026 only: as-of `qb_inacc8` → game −CPOE | 367 | 0.088 |
| 2026 only: PFF snapshot → game −CPOE | 367 | 0.270 |
| 2026 only: PFF snapshot → game incompletion rate | 367 | 0.289 |

A snapshot multiplies the apparent correlation by 2.4 (0.365 / 0.152) and by 3.1 on 2026 alone (0.270 / 0.088). Any backtest that joins the 2026-12-26 PFF file to 2026 games will show an effect that is mostly the outcome predicting itself. This matches the 4× inflation measured for PFF coverage fields [C: CLA-118].

**Is it already priced?** `qb_inacc8` correlates −0.383 with the closing implied team total and −0.308 with the starter's own mean completions. It correlates 0.822 with `qb_incomp8`, 0.19 with his interception rate and 0.04 with depth of target [M].

---

## 5. Walk-forward design

- **Splits.** Expanding by season. Train on all seasons before S, test on S. Quarterback and game legs: S = 2022…2026. Receiver legs: S = 2023…2026 (the baseline probabilities start in 2022).
- **Baselines.**
  - Quarterback legs: logistic model per rung on the starter's own last-8 mean of that stat and the closing implied team total, refit each fold.
  - Receiver legs: CLA-081 walk-forward rung probabilities (`p2`), recalibrated per fold with a two-parameter logistic.
  - Game tails: logistic per class on closing total and absolute spread. Team-total tails: logistic on implied team total and absolute spread.
- **Add-on test.** One coefficient for the standardised feature, fitted on training rows by Newton steps with the baseline score as offset, then scored on the test season. Metric: ΔBrier = Brier(baseline) − Brier(baseline + feature), in units of 10⁻⁴; positive is better. Standard errors cluster on season-week.
- **Bucket tables.** Legs the baseline rates 90%+ on the side we would bet, split by training-defined accuracy bucket, with hit rate against mean probability.
- **Point-in-time guards.** Every window uses `t < current`; standardisation constants, tercile cuts and coefficients come from training seasons only; the league prior is 2020–2021.

---

## 6. Results

### 6.1 Quarterback legs [M]

2,378 regular-season starter-games with a window, 88 week clusters. t statistics for ΔBrier (positive = feature helps):

| Rung | Hit | Baseline p | Brier | t `qb_inacc8` | t `qb_incomp8` | t expected-starter | t worst-decile flag | t leaky season |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pass yds YES 150+ | 84.1% | 84.8% | 0.1265 | −1.29 | −1.77 | −1.77 | −0.42 | −0.35 |
| Pass yds YES 175+ | 74.9% | 76.5% | 0.1740 | −1.13 | −0.32 | −1.76 | −0.62 | +1.99 |
| Pass yds YES 200+ | 64.5% | 65.5% | 0.2126 | +0.62 | −0.15 | −0.63 | −0.80 | +1.09 |
| Pass yds NO 275+ | 73.4% | 72.3% | 0.1839 | +0.07 | +0.21 | −0.20 | −0.42 | +1.54 |
| Pass yds NO 300+ | 82.9% | 81.2% | 0.1366 | −0.49 | −0.87 | −1.16 | −0.73 | −0.10 |
| Pass yds NO 325+ | 90.1% | 88.7% | 0.0868 | −0.21 | −0.41 | +0.82 | −0.83 | −1.22 |
| Completions YES 14+ | 87.1% | 87.5% | 0.1061 | −0.35 | −0.81 | −0.95 | −0.36 | +0.07 |
| Completions YES 16+ | 79.0% | 79.9% | 0.1563 | −0.54 | −1.89 | −2.53 | −0.60 | −0.31 |
| Completions YES 18+ | 69.0% | 70.7% | 0.2001 | −0.51 | −1.73 | −1.38 | −0.27 | +0.45 |
| Completions NO 26+ | 79.9% | 77.1% | 0.1537 | +2.45 | +1.63 | +1.68 | +0.21 | −0.50 |
| Completions NO 28+ | 87.0% | 85.6% | 0.1084 | −2.34 | −2.55 | −2.89 | +0.08 | +0.08 |
| Completions NO 30+ | 92.4% | 91.4% | 0.0676 | +0.82 | +0.13 | −0.35 | −1.23 | −0.41 |
| Pass TDs YES 1+ | 76.6% | 76.8% | 0.1707 | −0.54 | −0.55 | +0.24 | −0.98 | +0.79 |
| Pass TDs NO 3+ | 82.9% | 83.3% | 0.1335 | −0.66 | −0.54 | −0.38 | −1.08 | +0.23 |
| Pass TDs NO 4+ | 94.7% | 95.3% | 0.0481 | −0.18 | +0.09 | −0.04 | −0.45 | +0.40 |
| INTs NO 2+ | 84.7% | 82.8% | 0.1297 | −0.31 | −1.31 | −1.86 | −0.17 | +0.77 |
| INTs NO 3+ | 96.4% | 96.1% | 0.0349 | −0.48 | −1.09 | −0.72 | −0.17 | −0.47 |

Honest columns (first four): 13 of 68 positive; 1 at t ≥ 1.96 (Completions NO 26+), 4 at t ≤ −1.96. The adjacent rung, Completions NO 28+, is significantly worse on the same feature, so the single positive is not a usable effect. Largest honest gain: 1.88 × 10⁻⁴ on a Brier of 0.154.

45 of these rows have a listed starter with no passing row that week (26 of them in 2024); they count as floor misses. Dropping them (2,333 rows) changes no conclusion: 8 of 45 tests positive, none at t ≥ 1.96, two at t ≤ −1.96. The bucket table below uses the 2,333-row set.

**Legs the baseline rates 90%+** (hit rate, with mean baseline probability in parentheses):

| Rung | All 90%+ legs | Accurate third | Middle third | Inaccurate third | Worst-decile flag | Brier |
|---|---|---|---|---|---|---:|
| Pass yds YES 150+ | 807: 92.9% (92.9) | 394: 93.7% (93.1) | 279: 92.8% (92.8) | 134: 91.0% (92.3) | 19: 100% (91.9) | 0.0651 |
| Pass yds YES 175+ | 185: 90.3% (91.9) | 110: 88.2% (91.9) | 55: 92.7% (91.8) | 20: 95.0% (92.2) | 2: 100% | 0.0885 |
| Completions YES 14+ | 1,187: 94.2% (93.5) | 502: 95.8% (93.9) | 423: 92.2% (93.4) | 262: 94.3% (93.0) | 32: 96.9% (92.5) | 0.0547 |
| Completions YES 16+ | 336: 93.8% (92.3) | 193: 92.2% (92.3) | 98: 93.9% (92.1) | 45: 100% (92.4) | 7: 100% | 0.0596 |
| Pass TDs YES 1+ | 109: 93.6% (91.4) | 73: 95.9% (91.4) | 29: 86.2% (91.4) | 7: 100% | 0 | 0.0601 |
| Pass yds NO 300+ | 321: 93.8% (91.9) | 22: 95.5% (91.9) | 93: 95.7% (91.7) | 206: 92.7% (91.9) | 107: 93.5% (92.3) | 0.0590 |
| Pass yds NO 325+ | 1,131: 94.3% (93.4) | 194: 91.8% (92.6) | 386: 95.1% (93.3) | 551: 94.7% (93.9) | 207: 96.1% (94.5) | 0.0530 |
| Completions NO 28+ | 672: 92.7% (92.5) | 107: 93.5% (92.2) | 217: 92.2% (92.1) | 348: 92.8% (92.9) | 167: 92.8% (93.2) | 0.0674 |
| Completions NO 30+ | 1,661: 95.0% (94.0) | 413: 95.4% (93.4) | 566: 94.5% (93.8) | 682: 95.2% (94.6) | 242: 95.5% (95.6) | 0.0476 |
| Pass TDs NO 3+ | 562: 91.8% (92.7) | 58: 89.7% (92.2) | 179: 92.2% (92.4) | 325: 92.0% (93.0) | 141: 92.9% (93.5) | 0.0743 |
| Pass TDs NO 4+ | 2,115: 95.5% (96.2) | 579: 93.1% (95.2) | 751: 96.8% (96.1) | 785: 95.9% (97.1) | 250: 98.0% (97.7) | 0.0426 |
| INTs NO 3+ | 2,332: 96.3% (96.1) | 720: 95.6% (96.5) | 805: 96.5% (96.1) | 807: 96.8% (95.7) | 252: 94.8% (95.4) | 0.0355 |

Reading:
- **Floors.** The inaccurate third misses the 150+ yard floor by 1.3 points more than predicted (134 legs, binomial SE 2.5). The 175+ floor and both completions floors run the other way. No bucket is reliably miscalibrated.
- **NO ceilings.** The accurate third breaks Pass TDs NO 4+ slightly more than predicted (93.1% against 95.2%, 579 legs, about 2 SE) and Pass yards NO 325+ by 0.8 points. The add-on coefficient has the same sign in all five folds but the Brier gain is zero (t −0.18). It is a small "efficient quarterbacks have TD upside" effect that the implied team total mostly carries.
- **Interceptions.** Inaccurate quarterbacks do not throw 3+ interceptions more often: NO 3+ hits 96.8% in the inaccurate third against 95.6% in the accurate third.

The 2026-12-26 weekend snapshot lists Kalshi pass-yard rungs from 100 to 425 by 25 and pass-TD rungs from 1 to 6; Protected variants (`KXNFLPASSYDSPROT`, `KXNFLPASSTDSPROT`) appear in the placed-ticket ledger. No completions or interceptions series appears in the snapshot [M]. The completions and interception rows above map to Dabble-style legs only.

### 6.2 Receiver legs [M]

7,430 WR/TE player-games per market, 70 week clusters, test seasons 2023–2026. t statistics for ΔBrier:

| Rung | Hit | t expected-starter `inacc` | t actual-starter `inacc` | t `incomp` | t `inacc` × receiver depth | t worst-decile flag | t leaky season |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rec yds 15+ | 78.0% | −1.14 | −1.66 | −1.76 | −0.93 | −1.70 | −0.73 |
| Rec yds 25+ | 64.5% | +0.43 | +0.68 | −0.07 | −1.61 | +0.50 | +0.95 |
| Rec yds 40+ | 46.4% | −1.26 | −1.14 | −0.03 | +0.71 | +0.22 | +1.80 |
| Rec yds 50+ | 36.3% | −0.73 | −0.50 | +0.01 | −0.34 | +0.03 | +2.16 |
| Rec yds 75+ | 18.1% | −0.43 | +0.41 | +0.29 | −0.53 | +0.06 | +2.73 |
| Rec yds 100+ | 8.2% | −0.73 | −0.78 | −0.57 | −0.13 | −1.45 | +0.02 |
| Rec yds 125+ | 3.5% | +0.37 | 0.00 | −0.35 | −0.42 | +0.04 | −0.05 |
| Receptions 2+ | 79.0% | −0.58 | −1.17 | −1.65 | −2.08 | +0.08 | −0.38 |
| Receptions 3+ | 62.3% | −0.23 | −0.61 | −0.58 | −0.93 | −0.28 | −1.07 |
| Receptions 4+ | 45.7% | −0.20 | −0.61 | −0.34 | +0.43 | +0.16 | −0.22 |
| Receptions 5+ | 31.7% | +0.19 | +0.15 | +0.02 | −0.36 | +1.06 | +0.40 |
| Receptions 6+ | 20.9% | +0.16 | +0.01 | −0.26 | −0.69 | −0.02 | +1.07 |
| Receptions 8+ | 7.7% | +0.05 | −0.23 | −0.71 | −0.73 | −0.62 | −0.09 |
| Receptions 10+ | 2.4% | −0.83 | −0.91 | −1.08 | −0.62 | −0.51 | +0.24 |

Honest columns (first five): 22 of 70 positive, none at t ≥ 1.96, one at t ≤ −1.96. Brier is symmetric in YES and NO, so the same rows cover floors and ceilings. Only the leaky column shows anything (50+ and 75+ yards), which is the snapshot effect of §4.

**YES floors the baseline rates 90%+** (bucket = actual starter's accuracy third):

| Leg | All | Accurate third | Middle third | Inaccurate third | No-history starter | Worst-decile flag |
|---|---|---|---|---|---|---|
| Rec yds YES 15+ | 1,535: 94.1% (93.9) | 628: 94.3% (94.0) | 458: 93.2% (93.9) | 351: 95.4% (93.8) | 98: 91.8% (93.5) | 95: 92.6% (94.0) |
| Rec yds YES 25+ | 381: 92.4% (91.6) | 184: 93.5% (91.6) | 102: 92.2% (91.7) | 72: 93.1% (91.5) | 23: 82.6% (91.4) | 27: 88.9% (91.3) |
| Receptions YES 2+ | 1,214: 94.6% (94.8) | 467: 94.6% (95.0) | 363: 92.6% (94.8) | 307: 96.4% (94.5) | 77: 97.4% (95.0) | 90: 95.6% (94.5) |
| Receptions YES 3+ | 564: 92.0% (91.6) | 214: 90.7% (91.6) | 182: 91.2% (91.6) | 132: 95.5% (91.5) | 36: 91.7% (91.4) | 35: 91.4% (91.6) |

**NO ceilings the baseline rates 90%+:**

| Leg | All | Accurate third | Middle third | Inaccurate third | No-history starter | Worst-decile flag |
|---|---|---|---|---|---|---|
| Rec yds NO 75+ | 2,625: 94.2% (94.0) | 781: 94.1% (93.8) | 763: 94.8% (94.0) | 789: 93.5% (94.0) | 292: 94.5% (94.1) | 266: 94.7% (94.1) |
| Rec yds NO 100+ | 4,945: 96.7% (96.5) | 1,591: 95.7% (96.3) | 1,432: 97.3% (96.5) | 1,422: 96.8% (96.6) | 500: 97.6% (96.7) | 482: 97.5% (96.5) |
| Rec yds NO 125+ | 6,830: 97.5% (97.6) | 2,293: 97.4% (97.4) | 2,019: 97.1% (97.6) | 1,891: 97.6% (97.8) | 627: 98.2% (98.0) | 622: 98.2% (98.0) |
| Receptions NO 6+ | 2,335: 95.5% (93.9) | 706: 95.2% (93.7) | 702: 95.9% (93.9) | 691: 95.1% (93.9) | 236: 96.2% (94.1) | 230: 96.5% (94.1) |
| Receptions NO 8+ | 5,406: 96.5% (96.4) | 1,764: 96.1% (96.2) | 1,586: 96.6% (96.4) | 1,531: 96.6% (96.5) | 525: 97.3% (96.5) | 519: 97.1% (96.5) |
| Receptions NO 10+ | 7,007: 98.3% (98.0) | 2,388: 98.3% (97.8) | 2,064: 98.3% (98.0) | 1,926: 98.1% (98.2) | 629: 98.7% (98.3) | 630: 97.9% (98.3) |

Reading:
- The baseline is calibrated to within about 2 points in every accuracy third with 100+ legs. Buckets hold 70 to 2,400 legs, so the binomial standard error of a bucket hit rate runs from 0.3 to about 3 points; gaps of that size with mixed signs are noise. The largest gap (25+ yard floors with a no-history starter, 82.6%) rests on 23 legs.
- A floor veto on the worst-decile flag would remove 6% of 15+ yard floors (95 of 1,535) to avoid a 1.6-point shortfall measured with a 2.8-point standard error, while reception floors in the same flag beat the average. No veto.
- A NO-ceiling tilt toward inaccurate quarterbacks gains at most 0.8 points (NO 100+ in the flagged tenth, SE 0.7) and nothing at 75+ or 10+.
- Hit rates are upper bounds: the weekly file omits dressed players with no stat row [C: CLA-118].

This agrees with CLA-066, which found reception floors at 91.3% against 91.7% for the worst accuracy tenth using empirical last-10 rungs [C]. Here the baseline is a real walk-forward probability and the conclusion is the same.

### 6.3 Tail-total and spread boosters [M]

**Game tails**, 1,367 games (2022–2026, postseason included), 104 week clusters. Classes are line-relative: `TC k` = NO Over (close + k); `TF k` = YES Over (close − k); `SF k` = favourite does not win by more than spread + k. Baseline: logistic on closing total and absolute spread.

| Class | Hit | Baseline p | t `g_inacc` | t `g_worse` | t `d_inacc` | t `g_nohist` | Hit by `g_inacc` third: accurate / middle / inaccurate / a starter has no history |
|---|---:|---:|---:|---:|---:|---:|---|
| TC17 | 89.2% | 89.6% | +0.28 | +0.36 | −0.31 | −0.96 | 88.5 / 87.8 / 91.7 / 88.1 |
| TC21 | 92.5% | 93.3% | +0.35 | +0.22 | −0.52 | −1.36 | 91.6 / 92.6 / 94.5 / 90.6 |
| TC24 | 94.5% | 95.3% | +0.60 | +0.83 | −0.61 | −0.96 | 93.1 / 95.0 / 96.2 / 93.0 |
| TC28 | 96.9% | 97.2% | −0.35 | +0.24 | −1.77 | −0.14 | 96.3 / 97.1 / 97.2 / 96.7 |
| TF14 | 88.7% | 87.6% | −1.12 | −1.20 | +0.05 | +1.70 | 87.6 / 89.2 / 87.4 / 91.4 |
| TF17 | 93.1% | 92.6% | −1.83 | −1.16 | −0.42 | +1.13 | 91.1 / 94.2 / 92.2 / 95.5 |
| TF21 | 96.7% | 96.4% | −3.10 | −2.23 | −1.53 | +2.44 | 95.7 / 97.9 / 95.2 / 98.8 |
| SF17 | 90.6% | 92.1% | +0.48 | +0.77 | −0.33 | −1.18 | 87.0 / 92.1 / 92.5 / 90.2 |
| SF21 | 94.7% | 95.5% | +0.91 | +0.54 | −1.55 | −0.27 | 91.4 / 95.2 / 96.7 / 95.5 |
| SF24 | 97.1% | 97.3% | −0.52 | +0.07 | −0.98 | −0.36 | 95.1 / 97.6 / 98.0 / 98.0 |
| SF28 | 98.7% | 98.8% | −0.79 | −2.14 | −0.74 | −0.11 | 97.7 / 98.7 / 99.2 / 99.2 |

Bucket sizes: 347 / 378 / 398 / 244 games.

The accurate third looks worse on NO-Over and NO-blowout legs (for example SF21 at 91.4% against 96.7%). The pattern does not survive a chronological split:

| Class | 2022–2023: accurate vs inaccurate third | 2024–2026: accurate vs inaccurate third |
|---|---|---|
| TC21 | 85.5% (110) vs 94.5% (200) | 94.5% (237) vs 94.4% (198) |
| TC24 | 88.2% (110) vs 97.0% (200) | 95.4% (237) vs 95.5% (198) |
| SF17 | 83.6% (110) vs 96.0% (200) | 88.6% (237) vs 88.9% (198) |
| SF21 | 90.0% (110) vs 98.0% (200) | 92.0% (237) vs 95.5% (198) |

Three of four contrasts are flat in the later period. SF21 keeps 3.5 points (about 1.5 SE). With no Brier gain (t ≤ 0.91) this is not a booster filter.

**Team-total tails**, 2,630 team-games, 88 week clusters. `C k` = NO team Over (implied + k); `F k` = YES team Over (implied − k).

| Class | Hit | t `qb_inacc8` | t `qb_incomp8` | t worst-decile flag | t no-history | Hit by third: accurate / middle / inaccurate / no history |
|---|---:|---:|---:|---:|---:|---|
| Team NO Over +10.5 | 86.1% | −0.03 | −0.70 | −1.68 | +0.13 | 83.9 / 88.5 / 85.0 / 88.1 |
| Team NO Over +13.5 | 91.6% | −1.04 | −0.35 | −2.04 | −0.92 | 90.3 / 93.4 / 90.7 / 92.1 |
| Team NO Over +17.5 | 96.7% | −1.03 | −0.36 | −0.57 | −1.44 | 96.0 / 97.9 / 96.6 / 94.8 |
| Team YES Over −10.5 | 88.9% | −0.81 | +0.04 | +0.24 | −0.68 | 89.1 / 88.5 / 88.1 / 91.7 |
| Team YES Over −13.5 | 94.3% | −2.18 | −0.92 | +0.73 | +1.05 | 94.4 / 94.3 / 93.7 / 96.0 |

No class improves. An inaccurate quarterback does not make his team's NO-Over ceiling safer once the implied total is in the model.

### 6.4 Side observation: starter with no passing history [M, post hoc]

About one team-game in ten has a starter with fewer than 80 attempts in his window. Residuals of the CLA-081 receiver probabilities for his WR/TE (840 player-games per market, 81 week clusters, 2022–2026):

| Leg | Hit | Model p | Gap | t |
|---|---:|---:|---:|---:|
| Rec yds YES 15+ | 76.2% | 73.0% | +3.2 | 2.14 |
| Rec yds NO 75+ | 87.9% | 85.4% | +2.5 | 2.14 |
| Rec yds NO 100+ | 95.4% | 93.7% | +1.7 | 2.58 |
| Rec yds NO 125+ | 98.0% | 97.5% | +0.4 | 0.97 |
| Receptions NO 6+ | 83.5% | 82.1% | +1.4 | 1.14 |
| Receptions NO 8+ | 95.2% | 93.4% | +1.8 | 2.63 |
| Receptions NO 10+ | 98.8% | 97.9% | +0.9 | 2.57 |

Receiver outcomes compress with an inexperienced passer: low floors hit a little more, right tails a little less. Inside the 90%+ NO set the lift is under 1 point at 100+ yards and 8+ receptions (§6.2, no-history column). At game level the same starters go with YES Over (close − 21) hitting 98.8% against 96.9% expected (244 games; both chronological halves above expectation).

These were found while testing something else, across 14 correlated rungs, with no price comparison. Log `qb_nohist` in shadow; do not act on it.

### 6.5 Real legs [M]

**Kalshi.** `research/loss_autopsy/legs_all.jsonl` holds 32 ticket-legs on NFL passing markets, 22 unique, placed Dec 14, 21 and 25. This also means NFL props are being placed in cross-category tickets; the "NFL props excluded" setting cited in CLA-066 does not match the ledger (I did not open production config to check).

| Quarterback, game | `qb_inacc8` bucket | Legs | Hits | Misses |
|---|---|---:|---:|---|
| Trevor Lawrence, Dec 14 | middle (0.27) | 1 | 1 | — |
| Patrick Mahomes, Dec 21 | middle (−0.37) | 3 | 0 | Protected YES 150+ yds (ask 92c), Protected YES 200+ yds (70c), Protected YES 1+ TD (86c, one fill in game): 109 yards, 0 TDs |
| Tommy DeVito, Dec 21 | inaccurate (1.94), not worst decile | 1 | 0 | NO 200+ yds at 73c, placed in game: 255 yards |
| Josh Allen, Dec 25 | inaccurate (0.90), not worst decile | 2 | 2 | — |
| Bo Nix, Dec 25 | middle (−1.35) | 2 | 2 | — |
| Matthew Stafford, Dec 25 | middle (−0.55) | 6 | 5 | Protected YES 1+ TD |
| Sam Darnold, Dec 25 | middle (−0.69) | 7 | 6 | Protected YES 175+ yds (173 yards) |

16 of 22 hit. No missed leg belongs to a worst-decile quarterback. The one inaccurate-third miss is a NO ceiling an inaccurate quarterback broke, the wrong direction for the hypothesis. Seven quarterback-games cannot support a conclusion; they do show the flag would not have saved the Dec 21 ticket.

**Dabble.** 109 NFL legs in the CLA-088 table, 40 graded (Oct 29 and Nov 1): 26 anytime-TD, 6 rush-TD, 5 receptions Less, 2 rush yards, 1 receiving yards. No passing leg. Dabble 16-leg accuracy cannot be tested on real slips for this stat.

### 6.6 The Anthony Richardson case [M]

Richardson started weeks 12, 14 and 15 of 2026 (14/25 for 198; 19/31 for 210 and 3 TDs; 18/32 for 145). At each start he had fewer than 80 attempts in his window, so the as-of twin is null and `qb_nohist = 1`. The PFF 31.4% that prompted this brief is computed from those same three starts plus two cameo games. On the day of each bet, the number did not yet exist. That is the general problem with charted accuracy for the players it is most interesting for: by the time the sample is large enough to trust, the market and the box-score window already contain it.

---

## 7. What this means for each pipeline

| Pipeline | Use of QB inaccuracy | Evidence |
|---|---|---|
| 90%+ legs, protected star floors (*PROT YES) | None. No veto, no probability shift | §6.1, §6.2: flagged floors within ±2 points of unflagged, mixed signs |
| Right-tail breakouts | None | Rec yds 75+/100+/125+ and receptions 6+/8+ add-on tests all null |
| NO ceilings | None. Do not prefer receivers of inaccurate quarterbacks | NO 100+ at 97.5% flagged vs 96.7% overall, SE 0.7; NO 75+ flat |
| Independent tail-total / spread boosters | None | §6.3: no significant gain in any of 16 classes; 2022–2023 pattern vanished |
| Dabble 16-leg slips | None. Slips stay exactly 16 legs; the flag neither removes nor reorders legs | No real passing legs; walk-forward null |
| Combo multiplier efficiency | Unchanged. A veto that removes 6% of floors without raising hit rate only shrinks the candidate pool | §6.2 |
| Pre-bet audit | Log four fields (§8.3). Informational; never blocks | — |
| Post-mortem | Record the bucket on missed NFL legs so the shadow sample grows. Do not label accuracy as a miss cause | §6.5 |

Standing rules are unaffected: Protected Picks stay enabled on every Kalshi parlay, *PROT stays on every YES player prop, and when a safer ceiling rung is at its exposure cap the builder switches player rather than tightening the rung. Nothing here proposes a tighter rung.

---

## 8. Specification (shadow only)

### 8.1 Prototype Python [P; not executed here, Python is refused in this runner]

```python
import pandas as pd

LG_INCOMP = 0.34997      # 2020-2021 league incompletion rate
K = 150                  # pseudo-attempts
CUTS = {"c1": -1.536, "c2": 0.321, "c9": 2.224}   # 2026 fold; refit each August

def qb_accuracy_asof(weekly: pd.DataFrame, qb_id: str, season: int, week: int) -> dict:
    """weekly: nflverse player-week rows (player_id, season, week, attempts,
    completions, passing_cpoe). Returns fields known before (season, week)."""
    t = season * 100 + week
    h = weekly[(weekly.player_id == qb_id)
               & (weekly.season * 100 + weekly.week < t)
               & (weekly.season >= season - 1)
               & (weekly.attempts >= 10)]
    h = h.sort_values(["season", "week"]).tail(8)
    att = int(h.attempts.sum())
    if att < 80:
        return {"qb_nohist": 1, "qb_inacc8": None, "qb_incomp8": None,
                "qb_acc_bucket": "nohist", "qb_worst10": 0, "qb_win_att": att}
    inacc = -(h.passing_cpoe.fillna(0) * h.attempts).sum() / (att + K)
    incomp = ((att - h.completions.sum()) + K * LG_INCOMP) / (att + K)
    bucket = ("accurate" if inacc < CUTS["c1"]
              else "inaccurate" if inacc >= CUTS["c2"] else "mid")
    return {"qb_nohist": 0, "qb_inacc8": round(float(inacc), 3),
            "qb_incomp8": round(float(incomp), 4), "qb_acc_bucket": bucket,
            "qb_worst10": int(inacc >= CUTS["c9"]), "qb_win_att": att}

def shadow_row(leg: dict, starter_id: str, weekly: pd.DataFrame) -> dict:
    """Never changes leg probability, rung, Protected flag or stake."""
    f = qb_accuracy_asof(weekly, starter_id, leg["season"], leg["week"])
    return {**leg, **f, "feature_ts": leg["decision_ts"], "action": "none"}
```

Guards the production port must keep: the weekly file must be the copy fetched before the decision timestamp; the starter id comes from the depth chart at decision time, with `starter_source` recorded; no field from a vendor snapshot dated after the previous game.

### 8.2 Thresholds

- `accurate`: `qb_inacc8` < −1.54. `inaccurate`: ≥ +0.32. `worst10`: ≥ +2.22. `nohist`: window under 80 attempts.
- No threshold triggers an action.

### 8.3 Shadow output schema (one JSONL row per NFL leg considered)

| Field | Type | Notes |
|---|---|---|
| `decision_ts` | ISO-8601 PT | When the leg was evaluated |
| `ticket_id`, `leg_ticker`, `side` | string | Kalshi ticker or Dabble leg key |
| `leg_family` | enum | `prot_floor`, `no_ceiling`, `right_tail`, `tail_total`, `dabble` |
| `player_id`, `team`, `game_id` | string | nflverse ids |
| `starter_id`, `starter_source` | string | `depth_chart`, `prev_game`, `announced` |
| `qb_inacc8`, `qb_incomp8` | float, nullable | §3 |
| `qb_acc_bucket` | enum | `accurate`, `mid`, `inaccurate`, `nohist` |
| `qb_worst10`, `qb_nohist` | 0/1 | |
| `qb_win_att` | int | Attempts in the window |
| `pff_adj_incompletion`, `pfr_bad_throw`, `ftn_uncatchable` | float, nullable | Null until a dated capture exists; store `provider_capture_ts` with each |
| `ask`, `mid`, `quote_width` | float | Keep only width under 5c for evaluation [C: CLA-125] |
| `p_model`, `p_cal` | float | Production probability at decision time |
| `stake_usd` | float | Dollars actually staked on the ticket; 0 for shadow-only rows |
| `action` | const `none` | This feature never acts |
| `result`, `actual` | filled at grade | |

### 8.4 Promotion criteria [P]

All five must hold before any live use:

1. **Data.** A charted source with timestamps: at least 6 consecutive weekly PFF captures taken before kickoff, or the PFR weekly file for 2018–2026 with publish lag verified under 48 hours.
2. **Walk-forward.** ΔBrier > 0 with week-clustered t ≥ 2.0 on at least two of three pre-registered families at these rungs only: (a) pass yards YES 150+ and 175+; (b) receiving yards YES 15+ and receptions YES 2+; (c) receiving yards NO 100+ and receptions NO 8+. Same sign in both chronological halves. At least 300 flagged test legs per rung.
3. **Control.** The effect survives a continuous control for closing implied team total. A tercile contrast alone does not count.
4. **Leak canary.** The as-of effect is at least half the size of the same test run with a season-to-date value. In this run it was not (0.152 against 0.365 on persistence).
5. **Real prices.** At least 200 settled real Kalshi legs with quote width under 5c in which flagged legs' hit rate minus ask differs from unflagged by 3 points or more, date-clustered 95% interval excluding zero.

**Stop rule.** After 8 NFL weeks of shadow logging or 300 flagged legs, whichever is later, if flagged and unflagged legs differ by under 2 points in hit rate minus probability, stop logging and close the item.

**Largest first live step, if ever promoted:** a ranking tie-break among legs within 1 point of each other on calibrated probability. Never a rung change, never removal of Protected, never a stake above the existing per-ticket dollar cap.

### 8.5 Jobs worth running where Python and the web are available [P]

- Pull nflverse `pfr_advstats/advstats_week_pass_{2018..2026}.csv` and rerun §6.1–6.2 with `pfr_bad_throw` in place of `qb_inacc8`. This is the only route to a walk-forward test of a charted bad-throw rate with history. Expected result, given §4 and finding 8: null.
- Schedule a weekly PFF capture (Tuesday, after grades post) so criterion 1 can be met by mid-season 2027.

---

## 9. Limitations

- **Twin, not the charted stat.** CPOE mixes placement with drops and coverage. The twins track PFF inaccuracy at r 0.76–0.88, so a charted feed could differ at the margin. Finding 8 limits how much.
- **Model baselines, not prices.** Historical Kalshi NFL prop asks do not exist. The quarterback baseline is a three-parameter logistic, simpler than a market. A market knows more, which makes an add-on gain harder still.
- **Starter identity.** The actual starter is used. The previous-game starter variant (84–89% agreement) gave the same answer (§6.1, third t column).
- **Listed starter with no passing row.** 60 team-games (45 in the quarterback test set, 26 of them in 2024). Results are reported with and without them.
- **Multiple comparisons.** About 240 add-on tests were run. The handful beyond |t| = 2 are fewer than chance predicts and split evenly in sign, apart from the leaky column.
- **Standard errors on bucket hit rates** quoted in the text are binomial, not clustered; the ΔBrier t statistics are week-clustered.
- **Postseason.** Quarterback and team-total tests use regular season only; game tails include postseason.
- **2026 is partial** (through week 15 plus four week-16 games).

---

## 10. Files and reproduction

All under `research/claude_architect/reports/CLA-127_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `qb.jsonl` | 4,392 | Quarterback game rows 2020–2026 (verified against source CSVs) |
| `qbr.jsonl` | 4,678 | All passer rows rebuilt from the CSVs (verification copy) |
| `tg.jsonl` | 3,834 | Row 1 league priors; then one row per team-game: closing line, implied total, starter id, starter's line, as-of windows for actual (`a`) and expected (`e`) starter, leaky season value (`f`) |
| `q1_qb_legs.jsonl` | 17 | §6.1 add-on results and bucket tables (all rows) |
| `r1_recv_legs.jsonl` | 14 | §6.2 results |
| `g1_game_tail_legs.jsonl` | 23 | Game tails against the pooled CLA-086 baseline (superseded by the controlled run) |
| `g1b_game_tail_legs_controlled.jsonl` | 11 | §6.3 game tails with total and spread controls, by half |
| `g2_team_total_legs.jsonl` | 5 | §6.3 team-total tails |
| `tgq.jsonl`, `e1_recv_addon.jsonl` | — | Left by an earlier attempt that stopped after five minutes. Not used. Its receiver add-on results are also null |
| `README.md` | — | Field guide and the `jq` programs |

Inputs reused: `CLA-118_scripts/j.jsonl` (receiver walk-forward probabilities), `CLA-086_scripts/nfl_feat.jsonl` and `nfl_wf_legs.jsonl` (game table and tail legs), `CLA-088_scripts/legs_u.jsonl` (Dabble), `research/loss_autopsy/legs_all.jsonl` (placed Kalshi legs), `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` (definition and leak check only).
