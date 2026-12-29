# MR-73 — IDEA-381 pre-tip microstructure toxicity, V-379b small-slate × high-total, V-380b book-vs-Kalshi penalty

Generated 2026-12-23 (PT). Paper only. Every SQLite DB was opened read-only (`?mode=ro`). Nothing live was wired or touched. SEED=20261223, B=2000, with game-clustered (event_ticker / event_id) and date-clustered bootstrap 95% CIs. Fees: ceil taker `ceil(7*ask*(1-ask))/100`, with continuous `0.07*ask*(1-ask)` reported alongside. Scripts: `build_p1_dataset.py` writes `p1_dataset.csv`; `run_idea381_batch.py` writes `results.json`. Peak RSS was 216 MB.

## Verdicts
| Idea | Verdict | Confidence |
|---|---|---|
| IDEA-381 pre-tip toxicity (delta_spread, spread_late, YES_OBI) | **KILL** | Moderate |
| V-379b small-slate × high-total on NBA/NFL totals | **KILL** | Moderate (NBA) / Moderate (NFL) |
| V-380b penalize `p_fd_devig > kalshi_mid + 3c` | **KILL** | Low-Moderate (only 3 OOS nights, 46 games) |

## Counterarguments first
1. **IDEA-381 has thin OOS coverage.** The OOS window Dec 14–21 contains only **4 nights** with settled shadow-logger tickers (Dec 16, 17, 18, 21). Dec 14, 15, 19 and 20 have none. The idea's own prospective bar is ≥14 OOS nights / ≥2,000 legs. So "no alpha" here means "not detectable in 4 nights", not "proven absent". Even so, the point estimates are ~0 or wrong-signed, and the pre-registered lift (+1.5 pp, CI > 0) is missed in every OOS cell.
2. **YES and NO cannot be unpooled in any meaningful way for calibration.** NO mid = 1 − YES mid, NO outcome = 1 − YES outcome, and spread is the same on both sides. So the NO model is the exact mirror of the YES model, and its Brier/LL are identical (verified: identical to 5 decimals). Side only matters for the ROI veto tests, where the side-specific ask decides which rows are ≥0.80.
3. **V-379b sample is tiny.** NBA small-slate (≤3 games on the date) ∩ total ≥230 has only 11–23 games per season. The NBA residual in those games flips sign every season: +2.65, −6.92, +7.41, −9.86 pts. The train-fitted interaction coefficient is positive every fold (+2.8 to +6.9), but the next season's residual goes the other way twice.
4. **NFL "small slate" is not the Exp 314 primetime contrast.** n_games_on_date ≤3 includes Thursday games (196 of 591 small-slate games 2016–2026), Saturday and some Sunday games, not just SNF/MNF. Exp 314's own negative control (TNF ≥44) was null. Dilution is expected.
5. **V-380b's flag is not a rare event.** `p_fd_devig > mid + 3c` fires on 235/387 OOS rows (60.7%). FanDuel K+ milestones are one-sided, so the "de-vig" is only a power transform (alpha=1.03). The FD price therefore sits above the Kalshi mid on average (OOS mean 0.533 vs 0.496).

## Part 1 — IDEA-381
Data: `shadow_quotes.db` + `research/forward_tracker/results.jsonl`. 5,282 settled tickers have pre-tip quotes (IS 3,061, OOS 2,221), the same count as Exp 312. 4,431 have both an early and a late snapshot.
- Early snapshot: valid quote closest to T−90m with lead in [90m, 6h]. Median lead 90.6 min.
- Late snapshot: valid quote closest to T−15m with lead in [1m, 30m]. Median lead 14.8 min.
- `yes_obi` is measured at the late snapshot. Mid is the late mid.
- IS nights: Dec 8–13. OOS nights: Dec 16, 17, 18, 21. Event overlap IS∩OOS = 0.
- delta_spread ≥ +2c on 9.4% of rows. spread_late ≥ 10c on 1.7%.

### Calibration: toxicity model vs raw mid and vs IS-recalibrated mid (OOS)
Model: `logit(y) ~ a + b_mid*logit(mid) + b_ds*delta_spread(c) + b_sl*spread_late(c) + b_obi*yes_obi`, fit on IS only. Family m=12 (BH/Holm).

| Universe / side | n IS / OOS | OOS Brier raw / recal / tox | ΔBrier tox−raw [game CI] | ΔBrier tox−recal [game CI] (date CI) | BH q (vs recal) |
|---|---|---|---|---|---|
| ALL YES (NO mirrors) | 2620 / 1811 | 0.16778 / 0.16770 / 0.16748 | −0.00030 [−0.00112, +0.00056] | −0.00022 [−0.00073, +0.00029] ([−0.00044, +0.00016]) | 0.488 |
| NBA props YES | 1267 / 1127 | 0.15618 / 0.15633 / 0.15840 | +0.00221 [−0.00016, +0.00482] | +0.00206 [−0.00044, +0.00469] | 0.330 |
| NCAAB YES | 1302 / 568 | 0.19534 / 0.19503 / 0.19471 | −0.00063 [−0.00252, +0.00137] | −0.00032 [−0.00128, +0.00059] | 0.488 |

- No cell has ΔBrier CI < 0. Holm p = 1.0 everywhere.
- NBA props: the toxicity model is worse OOS, and its log-loss vs raw is +0.00692 [+0.00071, +0.01430].
- IS toxicity coefficients are small. NBA props: −0.075 per cent of delta_spread, −0.028 per cent of spread_late, +0.159 on yes_obi.

### Veto tests on late ask ≥ 0.80, ceil-fee ROI (OOS). Lift = ROI(kept) − ROI(all)
| Cell | n (≥0.80) | vetoed | ROI all | ROI vetoed | Lift | Game CI | Date CI | BH q |
|---|---:|---:|---:|---:|---:|---|---|---:|
| ALL YES, Δspread≥2c | 523 | 96 | −2.71% | −4.16% | +0.33 pp | [−1.29, +1.99] | [−1.34, +1.52] | 0.79 |
| ALL NO, Δspread≥2c | 298 | 34 | −4.28% | −10.97% | +0.86 pp | [−0.74, +2.95] | [−0.83, +3.88] | 0.74 |
| NBA props YES, Δspread≥2c | 422 | 88 | −2.46% | −5.23% | +0.73 pp | [−1.23, +2.84] | [−1.21, +2.02] | 0.74 |
| NBA props NO, Δspread≥2c | 149 | 20 | −2.31% | −9.19% | +1.07 pp | [−1.52, +4.64] | [−2.27, +8.15] | 0.74 |
| NCAAB YES, Δspread≥2c | 100 | 8 | −4.00% | **+7.60%** | **−1.01 pp** | [−2.32, −0.11] | [−1.79, −0.06] | 0.21 |
| NCAAB NO, Δspread≥2c | 78 | 5 | −10.45% | −57.61% | +3.23 pp | [−0.23, +7.22] | [−0.47, +6.51] | 0.54 |
| ALL YES, late spread≥10c | 523 | 23 | −2.71% | −8.77% | +0.28 pp | [−0.55, +1.35] | | 0.74 |
| ALL NO, late spread≥10c | 298 | 3 | −4.28% | −60.32% | +0.57 pp | [−0.15, +1.68] | | 0.74 |
| NBA props YES, late spread≥10c | 422 | 7 | −2.46% | −4.17% | +0.03 pp | [−0.35, +0.60] | | 0.975 |
| NCAAB YES, late spread≥10c | 100 | 16 | −4.00% | −10.79% | +1.29 pp | [−2.39, +5.83] | | 0.74 |
| NCAAB NO, late spread≥10c | 78 | 3 | −10.45% | −60.32% | +1.99 pp | [−0.76, +6.07] | | 0.74 |

- No OOS cell reaches +1.5 pp with CI > 0.
- The Δspread≥2c veto actively hurts NCAAB YES.
- The ≥10c late-spread legs do lose badly where they exist, but there are only 3–23 of them per cell. This does not independently confirm Market Scout `726c3c1ee`. That finding was about NBA prop spreads in a different logged universe.
- IS lifts were also small: ALL YES Δspread +0.16 pp; NBA props YES Δspread −0.15 pp.

### YES_OBI ≥ +0.50 replication
| Snapshot | Split | Universe | n | ROI ceil | Game CI | Date CI |
|---|---|---|---:|---:|---|---|
| Exp312 entry (~T−60m) | IS | NBA props | 179 | +3.28% | [−11.76, +18.87] | |
| Exp312 entry (~T−60m) | OOS | NBA props | 212 | **−16.37%** | [−26.90, −5.43] | [−23.58, −11.03] |
| Exp312 entry (~T−60m) | OOS | NCAAB | 172 | +17.14% | [−2.52, +35.60] | |
| Exp312 entry (~T−60m) | all nights | NBA props | 391 | −7.37% | [−16.58, +2.06] | |
| Late (~T−15m) | IS | NBA props | 169 | −1.82% | [−11.77, +8.85] | |
| Late (~T−15m) | OOS | NBA props | 171 | −3.68% | [−16.84, +10.47] | [−12.14, +11.98] |

- The Exp 312 OOS number (−16.37%, n=212) reproduces exactly.
- It does not hold in IS (+3.28%).
- It does not hold at the T−15m snapshot OOS (−3.68%, CI spans 0).
- It has the opposite sign for NCAAB.
- Conclusion: the NBA YES_OBI "toxicity" is not stable across time or snapshot.

**IDEA-381 verdict: KILL (Moderate confidence).** No calibration gain over recalibrated mid. No veto meets +1.5 pp with CI > 0. The OBI effect does not replicate. If anyone wants to keep it alive, the only honest route is the idea's own prospective freeze (≥14 nights). Nothing here supports spending on that.

## Part 2 — V-379b
Data:
- NBA 2023-24..2025-26: `research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv` (DraftKings lines).
- NBA 2026-27 YTD: `data/game_lines.db`, 414 games. Only 55 are flagged `is_close`, so the latest captured line is used, the same rule as the IDEA-375 loader.
- NFL: `data/raw/nfl_games.csv` closing totals.

Models:
- Candidate residual model: `resid ~ a + b*total + small + high + small*high`, fit by OLS on the train fold.
- B1_recal: `resid ~ a + b*total`.
- P(over) comes from a train-fit logistic on the predicted residual / train residual SD. Pushes are excluded from Brier/LL. MAE is on the residual.
- Zero event_id overlap in every fold.

| League / threshold | Fold | n test | n ix | ΔBrier cand−B1_recal [game CI] | ΔLL | ΔMAE |
|---|---|---:|---:|---|---|---|
| NBA ≥230 | F1 →24-25 | 1230 | 12 | +0.00016 [−0.00112, +0.00151] | +0.00034 | +0.018 |
| NBA ≥230 | F2 →25-26 | 1231 | 23 | +0.00028 [−0.00044, +0.00096] | +0.00056 | +0.016 |
| NBA ≥230 | F3 →26-27 YTD (secondary) | 414 | 11 | +0.00066 [−0.00054, +0.00179] | +0.00132 | +0.039 |
| NBA top tertile (232.5 / 231.5) | F1 | 1230 | 8 | +0.00174 [−0.00001, +0.00356] | +0.00349 | +0.055 [+0.007, +0.104] |
| NBA top tertile | F2 | 1231 | 21 | +0.00041 [−0.00025, +0.00108] | +0.00083 | +0.021 |
| NFL ≥44 | F1 2023→2024 | 285 | 41 | −0.00115 [−0.00438, +0.00178] | −0.00230 | +0.014 |
| NFL ≥44 | F2 →2025 | 285 | 41 | +0.00164 [−0.00168, +0.00533] | +0.00333 | +0.028 |
| NFL ≥44 | F3 →2026 (secondary) | 224 | 20 | −0.00105 [−0.00236, +0.00034] | −0.00210 | −0.048 |

Pooled primary folds:
- **NBA ≥230, cand vs B1_recal:** ΔBrier +0.00022 [−0.00056, +0.00100], ΔMAE +0.017.
- **NBA top tertile, cand vs B1_recal:** ΔBrier **+0.00107 [+0.00010, +0.00206]**, i.e. significantly worse. ΔMAE +0.038 [+0.010, +0.066].
- **NFL ≥44, cand vs B1_recal:** ΔBrier +0.00025 [−0.00214, +0.00251]. ΔMAE +0.021.

Descriptive, NFL small-slate ∩ ≥44 residual minus other games, by season: 2023 −0.84, 2024 −0.02, 2025 −3.50, 2026 −3.08 pts. The direction is consistent in 2025–26, but it does not translate into Brier/MAE gains at main-line over/under.

**V-379b verdict: KILL (Moderate confidence).** No fold beats B1_recal with CI < 0. The NBA top-tertile variant is significantly worse.

## Part 3 — V-380b
Data: FanDuel NBA K+ milestone quotes in `shadow_quotes.db` `book_quotes`, matched to Kalshi as in Exp 313. This gives 1,056 rows (IS 669, OOS 387), exactly the Exp 313 count. FD alpha = 1.03, the same as Exp 313. OOS has 3 nights (Dec 16, 18, 21) and 46 games. IS∩OOS event overlap = 0. Median book staleness is 51 s (causal, ≤600 s).
- Pinnacle NBA props matched only 53 rows (IS 27), which is too small. Exp 313's 298 Pinnacle matches include NCAAB game lines.
- Pinnacle NHL props matched 0.

Models:
- (a) equal blend, 0.5/0.5.
- (a2) IS-fit blend: weight 0.8 on book.
- (a3) IS logistic stack.
- (b) Kalshi mid, plus (b2) IS-recalibrated mid.
- (c) penalty: use mid when `p_fd_devig > mid + 3c`, otherwise the equal blend.
- (c3) shift to 0.25 book / 0.75 mid when flagged.

| OOS (n=387) | Brier | LogLoss |
|---|---:|---:|
| a equal blend | 0.13636 | 0.43701 |
| a2 IS-fit blend | 0.13675 | 0.43785 |
| a3 IS stack | 0.13685 | 0.43798 |
| b Kalshi mid | 0.13650 | 0.43909 |
| b2 recal mid | 0.13768 | 0.44138 |
| book only | 0.13720 | 0.43950 |
| c penalty switch | 0.13630 | 0.43816 |
| c3 penalty shift | 0.13622 | 0.43715 |

OOS comparisons:
- c − equal blend: ΔBrier −0.00007 [−0.00176, +0.00151]; ΔLL +0.00115 [−0.00545, +0.00747].
- c − mid: ΔBrier −0.00020 [−0.00078, +0.00035].
- equal blend − mid: ΔBrier −0.00013 [−0.00185, +0.00178].
- IS: the penalty made things worse (c − equal +0.00073 [−0.00028, +0.00172]).

Flagged rows `p_fd_devig > mid + 3c`:
- OOS n=235. Hit 67.2%, mean mid 67.0%, mean book 72.2%. So on flagged rows the mid was calibrated and the book was high.
- Buying YES at the ask on flagged rows: OOS −3.10% [−17.96%, +13.44%]; IS +3.95%.
- Flagged KXNBAPTS: OOS −13.51% [−37.65%, +4.69%] (n=86). This is consistent in direction with Exp 313 B7.

Ceil-fee ROI, betting when model − ask ≥ 2c (OOS):
- equal blend: n=49, −3.65% [−17.84%, +8.78%].
- IS-fit blend: n=174, −5.87% [−15.71%, +2.59%].
- stack: n=213, +2.54% [−18.96%, +26.31%].
- The penalty variants that switch to mid place **0 bets**, because the mid never clears ask + 2c. As a betting rule the penalty is therefore a blanket no-bet on book-driven edges.
- Selection veto on stack-selected bets: flagged n=167 at −7.26%, kept n=46 at +38.10%. Lift +35.6 pp, but the CI is [−32.5, +97.7], and the IS lift is −2.7 pp. Not reliable.

**V-380b verdict: KILL (Low-Moderate confidence).** No OOS Brier/LL improvement over the blend or the mid, and no ROI edge. The flagged subset is directionally worse OOS, but not significantly.

## Files
- `build_p1_dataset.py`, `p1_dataset.csv`: Part 1 snapshot dataset.
- `run_idea381_batch.py`: all three parts.
- `results.json`: full numbers.
- `REPORT.md`: this report.
