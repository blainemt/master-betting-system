# Round 601 REPORT — fresh NCAAB `game_snapshots` closing-total walk-forward (closing overround, market move, cross-book dispersion)

**Sample id:** `oa_hist_ncaab_gamesnap_totals_wf_2025_2027` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) — finished the round-601 partial work (PREREG, outcome-free preflight, extract and scoring worker already existed). Fresh never-scored market: the NCAAB `totals` market of `data/odds_api_historical/game_snapshots/sport=ncaab` (rounds 597 and 600 scored `spreads` and `h2h` on the same tape). Paper only; exposed bookmaker-close proxy, not a real Kalshi ask.
**Verdict:** all 3 looks null, 0 shape criteria met, 0 promotions. Confidence: **moderate**.

## Strongest counterargument to this result (lead)

- **The comparator is not Kalshi.** It is the closing bookmaker consensus on the NCAAB total: the modal total line across books at the last qualifying snapshot, with a two-sided Over/Under devig (`p_over = imp_Over / (imp_Over + imp_Under)`). It is not a Kalshi ask and not an executable price. This is a null calibration fact about a bookmaker-close proxy, not proof about Kalshi prices.
- **Every outcome settled before PREREG (written 2026-12-29 ~19:55 PT):** the 2024–25 portion settled Nov 2024–Apr 2025 and the 2026-12 portion settled Dec 2026. This is an exposed diagnostic, not held-out OOS.
- **The baseline is a near-constant coin flip, so there is almost no room to find an effect.** Closing two-sided totals quotes cluster at −110/−110, so `p_close` is exactly 0.5 for many games: pooled `p_close` sd 0.00347, mean 0.50038. Baseline Brier 0.249941 vs naive `p_close` 0.249952 — the baseline model barely improves on a constant 0.5, and a challenger can only move Brier by ~1e-5 to 4e-4.
- **Small effects and low power.** All three 95% bootstrap CIs cross zero. Look 2's two folds disagree in sign (−7.8e-5 vs +0.00101), and fold 2 is only 381 Dec-2026 games.
- **The same market-microstructure factor family was null on rounds 594/595/597/598/599/600** (including the same `overround_close` / `move_abs` / `disp_close` triple on the NCAAB moneyline in round 600, all worse/null). This is a sixth consecutive null on this family.

## What was tested

- **Source / build:** `data/odds_api_historical/game_snapshots/sport=ncaab/*.parquet` (2,557 files → 8,780,060 rows → 3,064,186 totals rows → 2,683,102 pregame totals rows; compact outcome-free extract `ncaab_totals_extract.parquet`). Per-(event, book, snapshot) two-sided Over/Under devig gave 1,341,459 book-snapshot rows → **6,157 events with a ≥3-book modal-line close** (6,147 with ≥2 qualifying snapshots; 2,610 with Pinnacle on the modal close line; 25 books). PT dates 2024-11-04..2026-12-23.
- **Outcome join (`data/cbb/games.parquet`, seasons 2025/2027, `state == "post"`, `final == True`):** 6,143 matched / 9 unmatched / 5 ambiguous; 161 reversed-orientation matches reported for information only (a total is swap-invariant); **7 duplicate-`match_gid` events dropped** (all listed in `result.json`); **0 score conflicts**; **42 exact pushes dropped** (`|total_points − line_close| < 1e-9`); **6,094 settled panel games**: 2024-25 5,713, Dec 2026 381; `y` ones 3,090 (2,894 + 196), overall mean 0.507056. `y = 1(total_points > line_close)`.
- **Settlement-rule validation before scoring (already-settled tickers NOT in this cohort):** 1,504/1,504 covered prior NCAAB legs from rounds 589 (165/182), 591 (293/309), 596 (22/27, 13 blank stored `stat_value`), 555 (1,024/1,131) re-derived and matched with **0 mismatches** (145 uncovered team codes counted, 0 uncovered games).
- **Folds:** fold 1 train `pt_date < 2025-01-01` (2,132 factor rows) → test Jan–Apr 2025 (3,581); fold 2 train `pt_date < 2026-08-01` (5,713) → test Dec 2026 (381). Pooled test rows: 3,962 / 3,960 / 3,962 for looks 1/2/3.
- **Baseline (per fold, training rows only, ridge 1e-6):** `y ~ 1 + logit(p_close)`. **Challenger:** baseline + training-standardized factor (`z_factor`). Baseline refit on the same non-missing subset.
- **Registered looks (one factor each, zero refit):**
  1. `look1_close_overround` — factor `overround_close` (median closing bookmaker margin on the modal total line).
  2. `look2_market_move_abs` — factor `move_abs` (`|logit(p_close) − logit(p_open)|`; 10 panel events lacked a distinct earlier qualifying snapshot → 6,084 factor rows).
  3. `look3_cross_book_dispersion` — factor `disp_close` (sd of `p_over` across modal-line books at close, n≥3).
- **Inference:** 2,000-draw game-cluster bootstrap (cluster = `match_gid`), seeds 20261316/20261317/20261318; Holm across the 3 looks at α = 0.05.

## Results (pooled test rows, exposed bookmaker-close proxy, NOT real Kalshi)

| Look | n (games) | Brier base | Brier chal | ΔBrier [95% CI] | raw p | Holm p | ΔLL | fold 1 ΔBrier | fold 2 ΔBrier |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| look1_close_overround | 3,962 (3,962) | 0.249940724 | 0.250342394 | **+0.00040167 [−0.00007199, +0.00090105]** | 0.10995 | 0.32984 | +0.00082086 | +0.00042556 | +0.00017716 |
| look2_market_move_abs | 3,960 (3,960) | 0.249944277 | 0.249970384 | **+0.00002611 [−0.00024845, +0.00029900]** | 0.86857 | 1.00000 | +0.00005212 | −0.00007821 | +0.00100601 |
| look3_cross_book_dispersion | 3,962 (3,962) | 0.249940724 | 0.249933341 | **−0.00000738 [−0.00006757, +0.00005506]** | 0.85157 | 1.00000 | −0.00001477 | −0.00000563 | −0.00002389 |

- Positive ΔBrier = challenger worse. **No look meets the pre-registered shape criterion** (ΔBrier < 0, CI upper < 0, Holm p < 0.05, both folds negative): 0/3. Look 1 is worse in both folds but not significant; look 2 has opposite-sign folds; look 3 is better in both folds but by ~7e-6 Brier with p 0.85 (noise-level).
- **Descriptive:** hit 0.507320 vs mean `p_close` 0.500387 (looks 1/3); hit 0.507071 vs mean `p_close` 0.500386 (look 2). Naive `p_close` Brier 0.249951954 (looks 1/3) / 0.249953290 (look 2). Training slopes on the factor: look 1 +0.0385 (fold 1) / −0.0025 (fold 2); look 2 −0.0294 / −0.0333; look 3 −0.0085 / −0.0089. Tercile descriptive tables and per-fold coefficients are in `agent37_run2/000/output/result.json`.
- **Leakage guard:** |corr(factor, y)| = 0.013601 / 0.007327 / 0.004001 (all far below the 0.25 guard; assert enforced).
- **Fit quality:** 0 failed fits, max |grad| 2.944e-13, all worker assertions passed.

## Counts and cost

- **Exposed bookmaker-close-proxy test rows:** 11,884 (3,962 + 3,960 + 3,962).
- **Real-Kalshi comparisons:** 0. **Prospective legs:** 0. **Held-out OOS:** 0. **Clock snapshots:** 0. **Promotions:** 0. Production untouched; no bets, orders or RFQs.
- **Compute:** CoS-108 off-box on Agent37. Preflight $0.00169498; first scoring attempt failed (exit 1, before writing outputs) $0.00148311; corrected scoring run succeeded $0.00190685. Total ≈ **$0.005085**.
- **HARD RULE overlap:** this panel is not a re-score of any previously exposed Dec 2–17 slice and has 0 real-Kalshi leg overlap; distinct fresh source/market. No newly settled Dec 29 real-Kalshi slice existed at ~19:30 PT Dec 29 (`forward_tracker/results.jsonl` ends at 26DEC28; `chalk_settled.jsonl` has 0 26DEC29 rows).
- **CURRENT 9 / CURRENT 10** remain OPEN / WAITING; **P1** locked BLOCKED. Round 450 CBB capture stayed sealed.

## What to do next

- Do **not** promote, do **not** rescore `oa_hist_ncaab_gamesnap_totals_wf_2025_2027` (3 of 3 looks used), and do **not** add `overround_close` / `move_abs` / `disp_close` as additive calibration terms to a closing NCAAB total consensus on this tape.
- Remaining unscored fresh `game_snapshots` market-family panels: `sport=nfl` spreads/totals, `sport=ncaaf` (72 files, small). Check for season-level covariate shifts before using coverage-derived factors (`nbooks_close`, `quote_age_h`) on any future panel.
- Wait for settled Dec 29+ real-Kalshi QTL/tracker slices and score only genuinely new tickers; do not call exposed diagnostics out of sample.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh NCAAB `game_snapshots` closing-total panel from `odds_api_historical` (2,557 files → 8,780,060 rows → 3,064,186 totals rows → 2,683,102 pregame totals rows → 1,341,459 book-snapshot rows → 6,157 events with a ≥3-book modal-line close [6,147 with ≥2 qualifying snapshots; 2,610 with Pinnacle; 25 books] → 6,143 matched to `data/cbb/games.parquet` → 9 unmatched and 5 ambiguous → 7 duplicate-`match_gid` events dropped → 0 score conflicts → 42 exact pushes dropped → 6,094 settled panel games: 2024-25 5,713, Dec 2026 381; `y` ones 3,090, mean 0.507056; PT dates 2024-11-04..2026-12-23; folds train pt<2025-01-01 (2,132 factor rows) → test Jan–Apr 2025 (3,581) and train pt<2026-08-01 (5,713) → test Dec 2026 (381); pooled test 3,962/3,960/3,962 rows per look; baseline Brier 0.249940724, naive `p_close` Brier 0.249951954, hit 0.507320 vs mean `p_close` 0.500387) — all 3 looks null, 0 shape criteria met, 0 promotions — `look1_close_overround` n=3,962 ΔBrier +0.00040167 [−0.00007199, +0.00090105] (raw p 0.10995, Holm p 0.32984; ΔLL +0.00082086; folds +0.00042556/+0.00017716), `look2_market_move_abs` n=3,960 ΔBrier +0.00002611 [−0.00024845, +0.00029900] (raw p 0.86857, Holm p 1.00000; ΔLL +0.00005212; folds −0.00007821/+0.00100601), `look3_cross_book_dispersion` n=3,962 ΔBrier −0.00000738 [−0.00006757, +0.00005506] (raw p 0.85157, Holm p 1.00000; ΔLL −0.00001477; folds −0.00000563/−0.00002389), leakage guard |corr(factor,y)| 0.013601/0.007327/0.004001, 0 failed fits and max |grad| 2.944e-13, settlement mapper validated 1,504/1,504 covered prior NCAAB legs with 0 mismatches (r589 165/182, r591 293/309, r596 22/27 with 13 blank stored `stat_value`, r555 1,024/1,131; 145 uncovered team codes counted), 11,884 exposed bookmaker-close-proxy test rows, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on NCAAB total, not a Kalshi ask or executable price; all outcomes settled before PREREG; `p_close` sd 0.00347 with median 0.5 — a near-constant coin-flip baseline with almost no room; all CIs cross zero; fold 2 is 381 Dec-2026 games; the same microstructure factor family was null on rounds 594/595/597/598/599/600; a null calibration fact on a fresh bookmaker-close proxy panel, not proof about Kalshi prices; confidence: moderate)
