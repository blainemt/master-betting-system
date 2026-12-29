# CLA-168: Walk-forward validation of the manager third-time-through quick-hook index (MLB-04)

Claude Architect, Worker 2. Written 2026-12-27 (PT). Research only: no production code, database, order path or daemon was touched. Scope is MLB, one of the six core sports; the index has no meaning in the other five.

Evidence labels used throughout:

- **[W]** chronological walk-forward on three test seasons (2024, 2025, 2026; 14,836 starts), re-scored here from the MLB specialist's saved outputs.
- **[K]** real 2026 Kalshi quotes joined to results (2,237 pitcher-outs markets; 28,604 strikeout-ladder legs).
- **[S]** one day of pitch-level Statcast (2025-07-04, 30 starts).
- **[D]** arithmetic derived from the numbers above.
- **[A]** an assumption, stated so it can be replaced.

---

## 1. Verdict

**Reject the index for promotion. Keep it as a shadow tag only.**

Two different things carry the name "quick-hook index", and they get different answers.

| Version | What it is | Tested here? | Verdict |
|---|---|---|---|
| **Unconditional team index** (already built: `starter_features_v3.py`) | Team-season share of starts that reach the 19th batter, share of "quick" removals (under 85 pitches with at most 2 runs), share under 15 outs, outs per start, each with a previous-season prior. Bundled with bullpen workload | Yes, walk-forward on 14,836 starts and against 2,237 real Kalshi outs markets | **Reject.** It does not improve the hit rate or calibration of 90%+ legs by an amount that changes a decision, and it does nothing against the market |
| **Conditional manager index** (specified in section 6) | Observed minus expected early third-pass removals of a starter who is pitching well, per manager, shrunk | **No.** The per-start files it needs are zstd parquet and this session could run neither Python nor DuckDB | **Not validated. Shadow only.** A ready script and pre-registered gates are provided |

The headline numbers for the tested version:

1. **Whole-ladder scores improve by a quarter of one percent.** Outs log loss 0.4458 → 0.4445 (2024), 0.4378 → 0.4369 (2025), 0.4318 → 0.4308 (2026). Mean Brier change per rung −0.0005, −0.0003, −0.0003. Same sign in all three seasons, and in 33 of 36 rung-season cells [W].
2. **90%+ YES floors (at least 10–12 outs): no change.** Predicted 94.3%, hit 93.97% without the index and 94.04% with it. The calibration gap moves from −0.27 to −0.25 points on about 31,000 legs [W].
3. **90%+ NO ceilings (fewer than 19–21 outs): no change.** Hit 95.10% without, 95.05% with. The gap stays at about +0.6 point, and in 2024 it gets worse (−0.54 → −0.91) [W].
4. **Against real Kalshi outs prices: nothing.** Brier 0.2487 without the index, 0.2488 with it, against 0.2406 for the Kalshi mid. Buying YES where the model saw 5c or more of edge lost $8.60 per $100 staked with the index and $7.75 without [K].
5. **Dabble-style more/less picks: nothing.** At-the-money outs accuracy 64.65% without, 64.62% with [W].

One small positive is reported honestly in section 4.4: with the index the set of 90%+ floor legs is 1.2% larger and hits 0.13 point more often (93.79% → 93.93%), with the same sign in all three seasons. It is a bundle effect that cannot be attributed to the hook features, it is about one unpaired standard error, and it is too small to change which legs are chosen.

Why the tested version has so little purchase (section 5): the third pass begins after the floors are already decided. A discretionary third-pass hook moves the probability of 16 to 18 outs, which are 40–50% legs, and moves a 90%+ ceiling by about one point at most. The 2026 drop in floor hit rates came from starts shorter than 10 outs (9.2% → 12.2% of starts), which happen before any third-pass decision.

---

## 2. What was asked and what could be tested

The brief asks for a chronological walk-forward validation of the manager third-time-through quick-hook index, measured on 90%+ legs, protected floors, NO ceilings and tail-total boosters.

### 2.1 Data position

| Source | Content | Readable in this session | Use |
|---|---|---|---|
| `research/mlb_specialist/backtests/k_outs_results_raw_v2.json`, `…_raw_v3.json` | Walk-forward outs ladders (at least 10 … 21 outs) for 2024–2026 with and without the hook and bullpen bundle; Brier, log loss and probability-band buckets per rung | Yes | Main test [W] |
| `research/mlb_specialist/backtests/kalshi_edge2_raw_v2.json`, `…_raw_v3.json` | The same two models against 2026 Kalshi pitcher-outs markets, at first pitch and 3–6 hours before | Yes | Market test [K] |
| `research/freebuff_runs/fbq833_…data_gate.json` | 28,604 quoted 2026 Kalshi strikeout legs by rung; three strikeout models, two of them with pitcher leash features | Yes | Strikeout legs [K] |
| `research/mlb_specialist/samples/sc.csv` (via `CLA-070_scripts/r_tto_hook_velo.json`) | One day of pitches: 30 starter exits with batters faced, pitches, runs, inning | Yes | Definition check [S] |
| `research/freebuff_runs/fbq529_work/box_starters_2023..2026.parquet` | 19,174 starter lines: outs, batters faced, pitches, runs, strikeouts, team | **No** (zstd parquet; `python3` and `duckdb` were refused) | Needed for the conditional index |
| Manager table (Stats API `teams/{id}/coaches`) | Who managed which team when | **Not on disk** (no file under `research/` names a manager) | Needed to key on manager, not team |
| 2023–2025 schedules (`fbq530_work/raw/sched_*.json`) | Line scores, probable pitchers. No pitcher lines, no decisions | Yes | Cannot show when a starter left; not used |

So the test that could be run is on the index that already exists, and it is a **bundle** test: the specialist's "v3" step added about ten bullpen-workload features and ten hook features together. Any gain measured here is an upper bound on what the hook features contribute.

### 2.2 What "v2" and "v3" are

- **v2**: the specialist's starter model without hook features (box-score form, Statcast whiff and velocity trend, the pitcher's own pitch-count leash, confirmed lineup).
- **v3** = v2 plus (`research/mlb_specialist/features/starter_features_v3.py`):
  - bullpen workload: relief pitches, relievers used and heavy-use relievers over the previous 1, 2 and 3 days; relievers used on both of the last two days;
  - hook tendency per team, season to date with the previous team-season as prior: `hook_outs` (starter outs per start), `hook_short` (share under 15 outs), `hook_quick` (share under 85 pitches with at most 2 runs), `hook_tto3` (share with 19 or more batters faced), `hook_clean_pit` (mean pitches at removal when allowing at most 2 runs), `hook_x_fatigue` (interaction). Shrinkage: 30 starts toward the league's previous-season mean for the prior, 15 starts toward that prior for the current season. All built from dates strictly before the game.
- Folds: test 2024 trained on 2019–2023, test 2025 on 2019–2024, test 2026 on 2019–2025. No calibration fold was used (`calib: none`), so "raw" and "calibrated" columns in the source are identical.
- Each start is scored at twelve rungs, so each version has 14,836 × 12 = 178,032 start-rung legs.

I did not re-run those models. I re-scored their saved outputs.

### 2.3 How buckets are read

The source folds each leg onto its favoured side: a leg with P(at least k outs) = 0.96 is a YES leg rated 96%, and one with 0.04 is a NO leg rated 96%. I group rungs by which side is favoured:

| Class | Rungs | Base rate of "at least k outs", 2024–2026 | Favoured side at 90%+ |
|---|---|---|---|
| A | 10, 11, 12 | 84–91% | YES floor (a few opener-type NO legs are mixed in and cannot be separated) |
| B | 13, 14, 15 | 67–80% | YES floor |
| C | 16, 17, 18 | 36–52% | Mixed; mostly NO legs on short-leash starters |
| D | 19, 20, 21 | 11–18% | NO ceiling |

Standard errors in the class tables are binomial. One start can appear at up to three rungs in a class, so the true error is up to 1.7 times larger. No date-clustered interval can be computed from the saved buckets; that is a limit of this report, and the script in section 6 computes them.

---

## 3. One-day check of the definitions [S]

Thirty starts on 2025-07-04, classified with the thresholds of section 6:

| Quantity | Count | Share |
|---|---|---|
| Openers (9 or fewer batters and 40 or fewer pitches) | 0 | 0% |
| Reached the end of the second pass (18+ batters) | 29 | 96.7% |
| Reached the 19th batter (`hook_tto3` numerator) | 26 | 86.7% |
| Left at batters 18–21 (before the fourth batter of the third pass) | 9 | 31.0% of 29 |
| … of which discretionary (at most 2 runs, at most 95 pitches): **quick hook** | 4 | 13.8% of 29 (SE 6.4 points) |
| … of which knocked out (3+ runs) | 5 | 17.2% of 29 |
| Specialist's `quick` (under 85 pitches, at most 2 runs) | 3 | 10.0% |
| Long leash (25+ batters) | 12 | 41.4% of 29 |

The four discretionary quick hooks left after 82–89 pitches with 0–1 runs, in the fifth or sixth inning. More than half of early third-pass exits were knock-outs, which is why an unconditional "share reaching the 19th batter" mixes starter quality with manager behaviour (the survivor effect CLA-070 described).

---

## 4. Results for the index that exists

### 4.1 Whole-ladder scores by season [W]

| Test season | Starts | Log loss v2 | Log loss v3 | Change | Brier v2 | Brier v3 | Change | Pitcher-baseline log loss |
|---|---|---|---|---|---|---|---|---|
| 2024 | 4,944 | 0.4458 | 0.4445 | −0.0013 | 0.1432 | 0.1427 | −0.0005 | 0.4746 |
| 2025 | 4,954 | 0.4378 | 0.4369 | −0.0009 | 0.1403 | 0.1400 | −0.0003 | 0.4712 |
| 2026 | 4,938 | 0.4318 | 0.4308 | −0.0010 | 0.1384 | 0.1382 | −0.0002 | 0.4688 |

The bundle is worth 2.7–4.5% of the gain the model already has over a pitcher-only baseline [D].

### 4.2 Brier by rung [W]

Brier for "at least k outs", v2 → v3.

| k | Base rate 2024 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| 10 | 0.908 | 0.0610 → 0.0607 | 0.0629 → 0.0628 | 0.0660 → 0.0659 |
| 11 | 0.892 | 0.0732 → 0.0727 | 0.0754 → 0.0750 | 0.0776 → 0.0777 |
| 12 | 0.869 | 0.0908 → 0.0906 | 0.0899 → 0.0895 | 0.0949 → 0.0947 |
| 13 | 0.798 | 0.1352 → 0.1348 | 0.1358 → 0.1356 | 0.1404 → 0.1402 |
| 14 | 0.756 | 0.1591 → 0.1587 | 0.1565 → 0.1565 | 0.1612 → 0.1610 |
| 15 | 0.706 | 0.1806 → 0.1799 | 0.1800 → 0.1799 | 0.1807 → 0.1806 |
| 16 | 0.517 | 0.2194 → 0.2185 | 0.2206 → 0.2204 | 0.2137 → 0.2132 |
| 17 | 0.464 | 0.2180 → 0.2172 | 0.2186 → 0.2181 | 0.2104 → 0.2097 |
| 18 | 0.402 | 0.2123 → 0.2118 | 0.2100 → 0.2100 | 0.2020 → 0.2014 |
| 19 | 0.182 | 0.1400 → 0.1395 | 0.1267 → 0.1258 | 0.1206 → 0.1202 |
| 20 | 0.153 | 0.1225 → 0.1217 | 0.1114 → 0.1111 | 0.1047 → 0.1044 |
| 21 | 0.128 | 0.1067 → 0.1064 | 0.0958 → 0.0956 | 0.0891 → 0.0889 |

| Mean Brier change | 2024 | 2025 | 2026 |
|---|---|---|---|
| All twelve rungs | −0.00052 | −0.00027 | −0.00028 |
| Middle rungs 16–18 | −0.00073 | −0.00023 | −0.00060 |
| Tail rungs 10–12 and 19–21 | −0.00043 | −0.00038 | −0.00018 |

Lower in 33 cells, tied in 2, higher in 1. Rungs within a season share the same starts and model, so this is three season-level confirmations, not 36. A paired standard error cannot be computed from the saved outputs.

If the update is read as a calibrated refinement, the Brier gain equals the mean squared probability shift [D]. The bundle then moves a middle-rung probability by about 1.5–2.7 points root-mean-square and a tail-rung probability by 1.3–2.1 points. That is the scale of everything that follows.

### 4.3 Legs rated 90% or higher, by class and season [W]

"Gap" is hit rate minus predicted, in points. Negative means over-confident.

| Class | Season | n v2 | Pred v2 | Hit v2 | Gap v2 | n v3 | Pred v3 | Hit v3 | Gap v3 |
|---|---|---|---|---|---|---|---|---|---|
| **A: YES floor 10–12 outs** | 2024 | 10,113 | 94.27% | 94.28% | +0.01 | 10,151 | 94.29% | 94.33% | +0.04 |
| | 2025 | 10,614 | 94.31% | 93.89% | −0.42 | 10,716 | 94.35% | 94.04% | −0.31 |
| | 2026 | 10,496 | 94.16% | 93.74% | −0.42 | 10,625 | 94.22% | 93.78% | −0.44 |
| | **All** | **31,223** | 94.24% | **93.97%** | **−0.27** (SE 0.13) | **31,492** | 94.29% | **94.04%** | **−0.25** (SE 0.13) |
| **B: YES floor 13–15 outs** | 2024 | 1,961 | 92.45% | 91.99% | −0.46 | 2,003 | 92.47% | 92.36% | −0.11 |
| | 2025 | 1,818 | 92.36% | 93.13% | +0.77 | 1,910 | 92.40% | 93.51% | +1.11 |
| | 2026 | 2,002 | 93.06% | 93.41% | +0.35 | 2,026 | 93.05% | 94.08% | +1.03 |
| | **All** | **5,781** | 92.63% | **92.84%** | **+0.21** (SE 0.34) | **5,939** | 92.65% | **93.32%** | **+0.67** (SE 0.32) |
| C: rungs 16–18, either side | All | 1,867 | 96.15% | 98.55% | +2.40 (SE 0.28) | 1,880 | 96.03% | 98.56% | +2.53 (SE 0.27) |
| **D: NO ceiling 19–21 outs** | 2024 | 5,418 | 94.45% | 93.91% | −0.54 | 5,615 | 94.44% | 93.53% | −0.91 |
| | 2025 | 5,172 | 94.33% | 95.40% | +1.07 | 5,233 | 94.31% | 95.59% | +1.28 |
| | 2026 | 6,032 | 94.56% | 95.92% | +1.36 | 6,332 | 94.60% | 95.94% | +1.34 |
| | **All** | **16,622** | 94.45% | **95.10%** | **+0.65** (SE 0.17) | **17,180** | 94.46% | **95.05%** | **+0.59** (SE 0.17) |

Reading:

- **Class A (the protected-floor type).** Hit rate up 0.07 point; gap unchanged. The floors stay slightly over-confident in 2025 and 2026 with or without the index.
- **Class B.** Hit rate up 0.48 point, in all three seasons (+0.37, +0.38, +0.67). Calibration gets worse in the safe direction: the model becomes more under-confident (+0.21 → +0.67). Each season's change is inside one standard error (0.5–0.6 point).
- **Class D.** Nothing. The ceilings were under-confident by 1.1–1.4 points in 2025 and 2026 and still are. In 2024 the index made the ceiling legs worse.
- **Class C** hits 98.6% against a 96% prediction in both versions. These are mostly "fewer than 16–18 outs" on starters the model already knows are short. The index does not change them.

### 4.4 Coverage and hit counts [W, D]

| Class | 90%+ legs v2 → v3 | Change | Hits v2 → v3 | Misses v2 → v3 |
|---|---|---|---|---|
| A | 31,223 → 31,492 | +269 (+0.9%) | 29,340 → 29,615 | 1,883 → 1,877 |
| B | 5,781 → 5,939 | +158 (+2.7%) | 5,367 → 5,542 | 414 → 397 |
| C | 1,867 → 1,880 | +13 | 1,840 → 1,853 | 27 → 27 |
| D | 16,622 → 17,180 | +558 (+3.4%) | 15,808 → 16,330 | 814 → 850 |
| All | 55,493 → 56,491 | +998 (+1.8%) | 94.34% → 94.43% hit | |

Hit counts are rebuilt from rates rounded to four decimals, so each is good to about ±3.

For floors (A and B together) the index adds 427 legs to the 90%+ set and the set has 23 fewer misses: 93.79% → 93.93%, +0.13 point. If the added legs were ordinary 90–95% legs they would have brought about 32 more misses, not 23 fewer. That points to slightly better sorting near the 90% line. I cannot test it: the saved buckets do not say which legs moved, the unpaired standard error is 0.13 point, and the bundle includes bullpen workload. For ceilings the added 558 legs missed at 6.4%, which is what a 90–95% leg does. No sorting gain there.

### 4.5 Calibration across all bands, all rungs pooled [W]

| Band | n v2 | Pred | Hit | Gap | n v3 | Pred | Hit | Gap |
|---|---|---|---|---|---|---|---|---|
| 50–60 | 22,728 | 54.97% | 55.30% | +0.33 | 22,348 | 54.97% | 55.00% | +0.03 |
| 60–70 | 23,177 | 65.09% | 65.50% | +0.41 | 23,144 | 65.10% | 65.53% | +0.43 |
| 70–75 | 13,505 | 72.55% | 73.18% | +0.63 | 13,344 | 72.55% | 72.72% | +0.17 |
| 75–80 | 16,222 | 77.59% | 77.46% | −0.13 | 16,180 | 77.59% | 77.47% | −0.12 |
| 80–85 | 20,490 | 82.61% | 82.56% | −0.05 | 20,422 | 82.60% | 82.68% | +0.08 |
| 85–90 | 26,417 | 87.60% | 87.53% | −0.07 | 26,103 | 87.61% | 87.12% | −0.49 |
| 90–95 | 34,059 | 92.60% | 92.78% | +0.18 | 34,399 | 92.59% | 92.90% | +0.31 |
| 95–100 | 21,434 | 96.76% | 96.82% | +0.06 | 22,092 | 96.76% | 96.80% | +0.04 |

Weighted absolute calibration error: 0.21 point (v2), 0.23 point (v3). The index does not improve calibration overall. It moves about 300 legs from the 85–90 band into 90–95; the 85–90 band then hits 0.4 point lower and the 90–95 band 0.12 point higher.

### 4.6 Real Kalshi pitcher-outs markets, 2026 [K]

In the specialist's 2026 pull every pitcher-game has exactly one outs market (2,239 markets matched, 2,237 scored, 2,237 distinct pitcher-games, base rate 49.6%). The outs market therefore looks like a single main line per starter: **no 90%+ outs leg appears in the Kalshi data, so there is none to protect or to veto.** How that pull was sampled is not documented, so a thin outs ladder cannot be ruled out. The test below is on main lines. The blend columns use the later-month rows only (1,422 and 1,386 markets).

| Quote time | n | Brier v2 | Brier v3 | Brier Kalshi mid | Log loss v2 | Log loss v3 | Log loss mid | Best model-and-mid blend minus mid, v2 (SE) | Same, v3 (SE) |
|---|---|---|---|---|---|---|---|---|---|
| About 15 minutes before first pitch | 2,237 | 0.2487 | 0.2488 | **0.2406** | 0.6923 | 0.6928 | **0.6739** | +0.00224 (0.00112) | +0.00230 (0.00116) |
| 3–6 hours before (median 3.25) | 2,159 | 0.2498 | 0.2499 | **0.2436** | 0.6947 | 0.6950 | **0.6804** | +0.00227 (0.00106) | +0.00223 (0.00114) |

A coin flip scores 0.2500. The model is barely better than a coin on these lines with or without the hook features, the mid is clearly better, and even a blend of model and mid is worse than the mid alone by two standard errors. The index changes none of this.

Taking the ask wherever the model showed 5c or more of edge, in dollars per $100 staked (standard error in brackets) [D from K]:

| Rule | Quote time | v2 | v3 |
|---|---|---|---|
| Buy YES | First pitch | −$7.75 ($4.29), n 507 | −$8.60 ($4.31), n 495 |
| Buy YES | 3–6 hours | −$6.86 ($4.30), n 495 | −$6.49 ($4.48), n 462 |
| Buy NO | First pitch | −$4.84 ($6.33), n 219 | −$1.76 ($5.65), n 266 |
| Buy NO | 3–6 hours | +$2.87 ($6.33), n 219 | −$1.71 ($5.59), n 271 |

### 4.7 At-the-money picks, the Dabble more/less shape [W]

Line 15.5 outs, the rung nearest a 50% base rate.

| Season | Accuracy v2 | Accuracy v3 | 70%+ confident picks v2 (n, hit) | 70%+ confident picks v3 (n, hit) |
|---|---|---|---|---|
| 2024 | 64.34% | 64.52% | 1,379, 77.09% | 1,334, 77.96% |
| 2025 | 63.70% | 63.85% | 1,307, 76.82% | 1,298, 76.58% |
| 2026 | 65.90% | 65.49% | 1,234, 80.87% | 1,231, 82.13% |
| Pooled | **64.65%** | **64.62%** | 3,920, 78.19% | 3,863, 78.83% |

The pooled standard error of accuracy is about 0.39 point, so −0.03 is nothing. The confident subset gains 0.6 point on 1.5% fewer picks, inside one standard error (0.66). A 16-leg slip built from 78.8% legs lands all sixteen 2.2% of the time against 2.0% at 78.2% [D]: pitcher-outs more/less legs are not 16-leg material with or without the index.

### 4.8 Strikeout legs, the Kalshi ladder that does have 90%+ legs [K]

The hook index was never added to a strikeout model, so there is no direct test. Two things on disk bear on it.

**(a) The market is already calibrated on strikeout floors, and the NO ceilings miss more than their price.** 2026 quoted legs:

| Leg | n | Hit | Kalshi mid | Ask | Hit minus ask |
|---|---|---|---|---|---|
| YES 2+ strikeouts | 1,504 | 89.1% | 88.9% | 90.0% | −0.9 |
| YES 3+ | 3,132 | 81.6% | 81.4% | 82.5% | −0.9 |
| NO 8+ | 3,422 | 83.1% | 83.6% | 84.5% | −1.5 |
| NO 9+ | 2,308 | 86.0% | 88.2% | 89.1% | −3.1 |
| NO 10+ | 1,304 | 90.2% | 90.8% | 91.8% | −1.6 |
| NO 11+ | 538 | 92.4% | 92.3% | 93.3% | −0.9 |
| NO 12+ | 193 | 94.3% | 93.5% | 94.5% | −0.2 |

The NO ask is derived as 1 minus the YES bid, with the bid taken as 2 × mid − ask [D]. A YES 2+ floor at a 90c ask is an 89% leg. NO ceilings from 8+ to 11+ hit 0.9 to 3.1 points below their ask: deep, high-strikeout outings happen more often than the NO price implies. One season.

**(b) Pitcher-level leash features add nothing at those rungs.** FBQ-833 scored three strikeout models on the same legs. `K_BASE` (24 features) already holds expected batters faced. `K_CEILING` adds 43 features, among them the pitcher's recent batters faced, outs and pitch counts. `K_INTERACT` adds ten interactions, among them strikeout rate × expected batters faced and leash × umpire zone.

| Rung | Brier mid | Brier K_BASE | Brier K_CEILING | Brier K_INTERACT |
|---|---|---|---|---|
| 2+ | **0.0931** | 0.0965 | 0.0970 | 0.0969 |
| 3+ | **0.1399** | 0.1445 | 0.1454 | 0.1453 |
| 8+ | **0.1279** | 0.1300 | 0.1311 | 0.1310 |
| 9+ | **0.1145** | 0.1153 | 0.1158 | 0.1158 |
| 10+ | **0.0850** | 0.0856 | 0.0862 | 0.0862 |
| 11+ | **0.0697** | 0.0699 | 0.0720 | 0.0720 |

The mid wins at every rung, and the leash blocks make the models slightly worse, not better. These are pitcher leash features, not a manager index, so this is indirect. The walk-forward strikeout model itself is close to calibrated in its own lock zone without any hook term (2+ rated 95–100%: predicted 97.2%, hit 96.8%, n 6,481; 3+ rated 90–95%: 92.5% against 91.5%, n 3,077) [W, from CLA-070].

The one open idea this leaves is a **long-leash veto on NO strikeout ceilings**: the 0.9–3.1 point shortfall in (a) is the right shape for it. It is a hypothesis, not a finding, and section 8 says what would confirm it.

### 4.9 Tail-total boosters

No direct test was possible: a team hook index cannot be built from line scores. A quick hook changes a game total only by moving innings from the starter to the bullpen. CLA-121 already tested a starter-and-bullpen feature block (starter proxy, thin starter, bullpen proxy, three-day load, extra innings, scoring form) on top of a market-only model, walk-forward on 2024 and 2025: Brier change +0.000019 (z +0.3) on NO-Over ceilings (15,972 legs, 3,993 games) and −0.000020 (z −0.2) on YES-Over floors (11,979 legs). Those were line-score proxies, not pitcher lines. A hook index is one step further from the runs than they are. **No booster use is supported.**

---

## 5. Why the index has so little purchase

### 5.1 Where starts end [W, D]

From the walk-forward base rates, the share of starts reaching k outs is S(k). Conditional survival between rungs:

| Season | Starts under 10 outs | 10 → 12 | 12 → 15 | 15 → 18 | 15 → 19 | Exit at exactly 15 given reached | Exit at exactly 18 given reached | Starts ending at exactly 12, 15 or 18 |
|---|---|---|---|---|---|---|---|---|
| 2024 | 9.2% | 95.6% | 81.3% | 56.9% | 25.7% | 26.8% | 54.8% | 48.0% |
| 2025 | 9.2% | 96.0% | 80.9% | 54.4% | 23.0% | 28.5% | 57.6% | 49.6% |
| 2026 | 12.2% | 95.5% | 80.4% | 53.6% | 22.9% | 28.1% | 57.2% | 47.2% |

Three facts follow.

1. **Floors are lost early.** Of the starts that miss "at least 12 outs", 70–75% never reach 10. In 2026 12.2% of starts ended under 10 outs, up from 9.2%. That 3-point jump is nearly the whole 2026 drop in floor base rates (the 12-out base rate fell 3.3 points). Short starts of that kind are openers, bulk arrangements, injuries and early knock-outs; the files read here do not say in what mix. All of them precede the 19th batter, so a third-pass index cannot see them. The existing `hook_short` feature (share under 15 outs) is the nearest thing in the bundle, and Class A in 2026 was not helped (gap −0.42 → −0.44).
2. **The third pass begins at about 12–13 outs for an average start and 14–15 for a clean one** (18 batters at roughly 0.69 outs per batter [A]). The one-day discretionary quick hooks left in the fifth or sixth inning [S]. So a discretionary third-pass hook is, in outs, an exit at 15, 16 or 17.
3. **League-wide hooks got quicker once, between 2024 and 2025** (survival from 15 to 19 outs fell from 25.7% to 23.0%) and stayed there. A model trained on older seasons then under-predicts NO-ceiling hits by 1.1–1.4 points, which is the Class D gap. A team-level index does not fix a league-level shift: v3 did not close it. A league recency term is the natural fix; it was not tested here.

### 5.2 How far a manager effect can move each rung [D, A]

Take the 2026 exit rates and multiply the exit odds at 15, 16 and 17 outs by e^θ for a quick-hook manager (θ > 0) or a long-leash one (θ < 0). Change in P(at least k outs), in points:

| θ | k = 10–15 | 16 | 17 | 18 | 19 | 20 | 21 |
|---|---|---|---|---|---|---|---|
| +0.10 | 0 | −1.4 | −1.8 | −2.0 | −0.9 | −0.7 | −0.6 |
| +0.15 | 0 | −2.1 | −2.7 | −3.1 | −1.3 | −1.1 | −0.9 |
| +0.25 | 0 | −3.6 | −4.5 | −5.1 | −2.2 | −1.8 | −1.5 |
| +0.50 | 0 | −7.5 | −9.3 | −10.3 | −4.4 | −3.7 | −3.1 |
| −0.15 | 0 | +2.0 | +2.5 | +2.9 | +1.3 | +1.1 | +0.9 |
| −0.25 | 0 | +3.2 | +4.1 | +4.8 | +2.1 | +1.7 | +1.4 |

If the window is widened to exits at 12–17 outs, θ = 0.15 also moves rung 13 by −1.1 and rung 15 by −2.3 (file `theta_shift_2026.json`).

Now size θ. Section 4.2 put the whole bundle's shift at 1.5–2.7 points on rungs 16–18. Attributing all of it to a third-pass manager effect gives a spread of θ of about 0.09–0.16 across team-dates. So, as an upper bound on what the tested index captured:

- a one-standard-deviation quick-hook team makes a "fewer than 19 outs" leg about **1.3 points** safer and a "fewer than 21 outs" leg about 0.9 point safer;
- a one-standard-deviation long-leash team makes them that much riskier;
- floors at 10–15 outs do not move at all under a pure third-pass effect.

The legs the index can reach are the 40–50% middle of the ladder. The legs this project buys are at the ends.

### 5.3 What that means for the brief's leg classes

| Leg class | Can a third-pass hook index reach it? | Evidence |
|---|---|---|
| Protected YES floors (2+ or 3+ strikeouts with *PROT; 10–12 outs) | Barely. They are decided in the first two passes | Class A unchanged; Kalshi mid on 2+ within 0.2 point of the hit rate |
| NO ceilings (fewer than 19–21 outs; NO 8+ to 11+ strikeouts) | Yes, by about a point per standard deviation, through long-leash managers | Class D unchanged by the team index; the conditional version is untested |
| Right-tail breakouts (YES on a high strikeout or deep-outs rung) | Same mechanism, opposite sign | Untested |
| Tail-total boosters | Only through bullpen innings | CLA-121 null on bullpen and starter proxies |
| Dabble 16-leg picks | Middle rungs move most, but accuracy did not | 64.65% → 64.62% |
| Combo multiplier efficiency | No | A probability nudge under one point does not change a multiplier ranking |

---

## 6. The conditional index: exact specification

This is the version the catalog describes ("removes the starter before or early in the third time through, controlling for pitch count, score, baserunners and opener usage"). It has not been validated. The script `CLA-168_scripts/cla168_quick_hook_wf.py` implements stage 1 below and its walk-forward test. **It has never been executed.**

### 6.1 Start-level labels

Stage 1 uses box lines (on disk now). Stage 2 uses pitch-level state (needs the Statcast pull CLA-063 specified).

| Label | Stage 1 definition (box line of the starter) | Stage 2 refinement (state when the 18th batter is retired or reaches) |
|---|---|---|
| `opener` | Batters faced ≤ 9 and pitches ≤ 40. Excluded from every denominator; counted in `u_short10` | Same, plus "next pitcher threw 3+ innings" |
| `elig` | Not an opener and batters faced ≥ 18 | Same |
| `exit_w3` | `elig` and batters faced ≤ 21 | Removed before facing batter 22 |
| `qh3` (quick hook) | `exit_w3`, runs charged ≤ 2, pitches ≤ 95 | `exit_w3`, runs charged through batter 18 ≤ 2, pitches through batter 18 ≤ 85, no injury flag |
| `ko3` (knock-out) | `exit_w3` and runs charged ≥ 3 | Runs through batter 18 ≥ 3, or two or more runners on at removal |
| `long3` (long leash) | `elig` and batters faced ≥ 25 | Faced batter 25 |

Stage 1 conditions on the final line, so a starter who was pitching well and was pulled after a two-run rally counts as "clean". Stage 2 removes that.

### 6.2 Expected rate (the controls)

Stage 1. Each eligible start gets an expected quick-hook probability from the league's own history before that date, by the pitcher's leash bucket:

```
leash bucket = mean pitches over the pitcher's last 10 starts (dates < d):
               <80 | 80–89.9 | 90–97.9 | 98+ | unknown (fewer than 3 prior starts)
e_qh(start)  = (league qh3 in bucket before d + 20 · league qh3 rate) / (league eligible in bucket before d + 20)
e_long(start): same with long3
```

Stage 2 replaces the bucket table with a logistic model fitted on earlier seasons:

```
logit P(removed before batter 22 | reached batter 18) =
    b0 + b1·pitches_18 + b2·runs_18 + b3·score_diff_18 + b4·runners_on + b5·inning_start_flag
       + b6·pitcher_leash + b7·bullpen_pitches_last_3_days + b8·doubleheader + season effect
```

### 6.3 The index

For a manager m (or team, if no manager table) on date d, using only dates before d:

```
O, E          = sum of qh3 and of e_qh over the manager's eligible starts this season
O_prev, E_prev= the same over his previous season with the same team
r_prev        = (O_prev + 20) / (E_prev + 20)          # 1.0 for a new manager
qh3_idx       = (O + 10 · r_prev) / (E + 10)           # 1.0 = league-typical; >1 = quicker hook
long3_idx     = the same with long3 and e_long
features      = log(qh3_idx), log(long3_idx), each clipped to [log 0.2, log 5]
```

The shrinkage constants are in expected events. A full team-season has about 138 eligible starts and, at a 14% rate, about 19 expected quick hooks [S, D]. Then:

| Point in season | Eligible starts | SE of the raw rate | Weight on current season, 10/(E+10) rule |
|---|---|---|---|
| 40 games | 34 | 6.0 points | 0.32 |
| 80 games | 68 | 4.2 points | 0.49 |
| 162 games | 138 | 3.0 points | 0.66 |

Reliability of a full-season raw rate, for an assumed true spread τ between managers [A]: 0.31 at τ = 2 points, 0.51 at 3, 0.65 at 4. The constants 10 and 20 correspond to τ of about 3 points. **τ is not known.** The script prints the year-over-year correlation of raw team rates (`team_season_yoy_corr`); set the constants from 2023 → 2024 only, freeze them, then score.

A manager change resets `O`, `E` and `r_prev`. Without a manager table every row is tagged `mgr_source = "team_proxy"`.

### 6.4 Walk-forward test design (what the script runs)

```
for T in 2024, 2025, 2026:
    train = seasons < T ; test = season T
    for each leg type: outs >= k (k = 10..21) and strikeouts >= k (k = 2..10):
        fit ridge logistic on train for four arms:
            base   = pitcher as-of form (outs, batters faced, pitches, K per batter, runs per batter, starts, home)
            uncond = base + team outs per start, share reaching batter 19, share under 10 outs   (the v3 idea)
            cond   = base + log(qh3_idx) + log(long3_idx)
            both   = base + all five
        on test: Brier, log loss; 90–95 and 95–100 buckets for YES legs and NO legs separately (not folded);
                 paired Brier difference against base with a date-cluster bootstrap, on all legs and on 90%+ legs;
                 hit rate of base-arm 90%+ legs by index tercile (cuts fixed on train), top minus bottom with clustered SE
```

Everything a start contributes to an index is added only after every game of that date has been featurised, so doubleheaders cannot leak.

### 6.5 Can three test seasons answer the question? [D]

To separate top-third from bottom-third index legs at a 95% leg, the number of legs needed per third is 2·p(1−p)·z²/d²:

| True difference d | Legs per third for z = 2.5 | For z = 2.0 |
|---|---|---|
| 1.0 point | 5,938 | 3,800 |
| 1.5 points | 2,639 | 1,689 |
| 2.0 points | 1,484 | 950 |
| 3.0 points | 660 | 422 |

Three seasons hold about 7,000 distinct starts with a 90%+ "fewer than 21 outs" leg, so about 2,350 per third. A true 1.5-point contrast would show at z of about 2.4. Section 5.2 puts the largest plausible top-to-bottom contrast at 2–3 points. So the test can detect an effect worth having and cannot detect one below a point. A null result from the script should be read as "under one point", which is also "not worth wiring".

On real Kalshi outs lines (one per start, about 2,240 a season), a 4-point contrast at a 50% leg needs 1,953 legs per third. One season cannot show it.

---

## 7. Shadow output schema

One JSON line per probable starter per slate, written by a shadow job, read by nothing that places bets.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla168.quick_hook.shadow.v1` |
| `slate_date`, `game_pk`, `team_id`, `pitcher_id` | string, int, int, int | Keys |
| `built_at_utc`, `asof` | string, string | Build time; `prior_dates_only` |
| `mgr_key`, `mgr_source` | string, string | `team|manager`; `manager` or `team_proxy` |
| `qh3.idx`, `qh3.num`, `qh3.exp`, `qh3.elig` | float, float, float, int | Index and its numerator, expected count and eligible starts this season |
| `qh3.num_prev`, `qh3.exp_prev` | float, float | Previous-season prior inputs |
| `long3_idx` | float | Long-leash index |
| `u_tto3`, `u_short10` | float, float | Share reaching batter 19; share of starts under 10 outs (both shrunk) |
| `leash_bucket` | string | Pitcher's own pitch-count bucket |
| `flags` | array | Any of `long_leash_no_ceiling_caution`, `quick_hook_mid_floor_caution`, `short_start_team_floor_caution` |
| `p_base`, `p_adj` | object or null | Champion probability per leg and the index-adjusted one, keyed by leg; null until a champion model is restored |
| `leg_refs` | array | Kalshi tickers or Dabble line ids the row maps to, with ask, bid and quote time |
| `action` | string | Always `none_shadow_only` |
| `result` (filled after the game) | object | `outs`, `bf`, `pitches`, `runs`, `k`, and `exit_class` ∈ {`opener`, `early_ko`, `qh3`, `ko3`, `normal`, `long3`} |

Flag thresholds, fixed on seasons before the one being scored: `long_leash_no_ceiling_caution` when `log(long3_idx)` is in the top third and `log(qh3_idx)` in the bottom third; `quick_hook_mid_floor_caution` when `log(qh3_idx)` is in the top third; `short_start_team_floor_caution` when `u_short10` > 0.15.

`exit_class` is the part worth having regardless of the verdict: it lets the post-mortem say whether a missed pitcher leg was an opener, an early knock-out, a quick hook or a long outing, with no judgment call.

---

## 8. Promotion criteria and kill rules

Nothing is promoted on this report. The conditional index moves beyond shadow only if all of G0–G4 hold. Twelve contrasts are planned (two indices × six leg classes), so the bar is z = 2.5, not 2.

| Gate | Test | Pass | Fail action |
|---|---|---|---|
| **G0 Existence** | Year-over-year correlation of the raw team-season quick-hook rate, same manager, pooled over 2023→24, 24→25, 25→26 (about 85 pairs) | r ≥ 0.25 | r < 0.15: retire the index. Between: shadow only |
| **G1 Score** | Paired Brier, `cond` minus `base`, on base-arm 90%+ legs, date-cluster bootstrap | Negative in each of 2024, 2025, 2026; pooled at least 2 SE below zero; and `cond` below `uncond` pooled | Retire as a probability input |
| **G2 Calibration** | Hit minus predicted on YES floors 10–12 and 13–15 outs, NO ceilings 19–21 outs, YES 2+/3+ strikeouts, NO 8+ to 10+ strikeouts | Within ±0.5 point pooled and ±1.0 point in each season | No probability adjustment; flags may still be tested |
| **G3 Sorting** | On NO ceilings, residual (hit minus predicted) in the top long-leash third minus the bottom third | ≤ −1.5 points, clustered z ≤ −2.5, same sign every season | No veto flag |
| **G4 Market, forward** | 2027 quoted Kalshi strikeout legs with quote width under 5c: flagged NO ceilings against unflagged | ≥ 300 flagged legs on ≥ 30 slate dates; flagged hit-minus-ask at least 1.0 point below unflagged, date-clustered z ≤ −2 | Stay in shadow |
| **Hygiene** | Dates strictly before the game; manager changes reset; openers excluded; constants frozen before scoring | All true | Result void |

If promoted, the only permitted uses are a **veto or a tag**:

- A flagged NO ceiling is dropped and replaced by a NO ceiling on a **different pitcher**. It is never replaced by a tighter rung on the same pitcher. The same applies when a safer rung is at its exposure cap.
- The index never adds a leg, never raises a stake, and never loosens the 90% requirement.
- Protected Picks stays on for every Kalshi parlay and every YES player prop keeps *PROT. The index does not interact with either.
- A Dabble slip stays at exactly 16 legs: a vetoed leg is replaced by the next-ranked leg.
- Selection stays on true hit probability. A price that looks generous on a flagged leg is not a reason to keep it.

Size of the prize, so the effort is proportionate [D]: a one-point improvement on one leg of a six-leg ticket of 93.5% legs (hit probability 66.8%, fair payout $37.42 on a $25 stake) is worth about $0.27 of expected return per $25 ticket. The floor gain actually measured (0.48 point on Class B) is worth about $0.13 per $25 ticket.

---

## 9. Verdict by pipeline

| Pipeline in the brief | Verdict | Basis |
|---|---|---|
| 90%+ legs, protected YES floors | **Reject** | Class A: 93.97% → 94.04%, gap −0.27 → −0.25. No outs ladder in the 2026 Kalshi pull. Strikeout 2+ mid already within 0.2 point |
| NO ceilings | **Reject the team index; shadow the long-leash flag** | Class D: 95.10% → 95.05%. Real NO 8+ to 11+ strikeout legs run 0.9–3.1 points under ask, which the conditional flag might explain; untested |
| Right-tail breakouts | **No evidence; shadow** | Mirror of the long-leash flag |
| Tail-total boosters | **Reject** | No direct test; CLA-121 nulls on starter and bullpen proxies |
| Dabble 16-leg accuracy | **Reject** | 64.65% → 64.62%; confident picks 78.2% → 78.8% (inside noise) |
| Combo multiplier efficiency | **No effect** | Probability shifts under one point at the tails |
| Pre-bet and post-mortem audit | **Adopt the tag only** | `exit_class` and the three caution flags as audit context, no action attached |

---

## 10. Limits

- **The conditional manager index was not tested.** Everything measured is the unconditional team version inside a bundle with bullpen workload. The verdict on the conditional version is "not validated", not "disproved".
- **No date-clustered intervals.** The saved outputs are bucket totals. Binomial errors are shown and understate the truth by up to 1.7 times within a class.
- **Folded buckets.** Class A includes an unknown, small number of opener-type NO legs.
- **The script is unexecuted.** It was written without being run. Its first run tests the script too.
- **Manager identity is missing.** No manager table is on disk; the stage-1 key is the team.
- **One day of pitch data.** The 13.8% quick-hook rate has a standard error of 6.4 points. Every sample-size figure built on it should be redone from the first script run.
- **One season of Kalshi prices**, and no Kalshi outs ladder, no MLB legs in the December ledgers (off-season), no sportsbook pitcher-prop history.
- **Not re-run.** The v2 and v3 models were fitted by the MLB specialist on 2026-12-08. I re-scored their outputs and did not refit.
- The θ table (5.2) is a what-if on league exit rates, with the manager spread bounded from the bundle's Brier gain. It is not an estimate of any manager's effect.

---

## 11. Reproduction

All programs are single-line `jq` run from the repo root; they are listed in `research/claude_architect/reports/CLA-168_scripts/README.md`.

| File in `CLA-168_scripts/` | Content | Report section |
|---|---|---|
| `rung_scores_v2_v3.jsonl` | Brier and log loss per rung and season, both versions | 4.1, 4.2 |
| `lock_class_v2_v3.jsonl` | 90%+ legs by class, version and season | 4.3, 4.4 |
| `lock_rung_year_v2_v3.jsonl` | 90%+ legs by rung, version and season | 4.3 |
| `theta_shift_2026.json` | 2026 exit rates and the rung shifts for each θ | 5.1, 5.2 |
| `cla168_quick_hook_wf.py` | Stage-1 index, four-arm walk-forward, shadow writer. **Never executed** | 6, 7 |
| `README.md` | Programs, inputs, checks | all |

To run the open test once Python is available:

```sh
python3 research/claude_architect/reports/CLA-168_scripts/cla168_quick_hook_wf.py \
    --src research/freebuff_runs/fbq529_work \
    --out research/claude_architect/reports/CLA-168_scripts/run1
```

Read `desc.team_season_yoy_corr` first (gate G0), then the `dbrier_lock_cond` and `terciles_log_long3` blocks for outs 19–21 and strikeouts 8–10 (gates G1 and G3).
