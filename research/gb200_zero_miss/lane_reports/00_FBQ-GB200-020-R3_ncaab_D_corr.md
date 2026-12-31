# GB200-020-R3 — NCAAB D_correlation (Refill Pass 3)

**Report ID:** `00_FBQ-GB200-020-R3_ncaab_D_corr`  
**Lane:** GB200-020 (NCAAB only) — same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.  
**Pass:** Refill pass 3 (new variants + red-team of R1/R2 candidates; no identical test repeated).  
**Date:** 2026-12-30 (PT). **Research only:** no bets, no orders, no DB edits, no recorder/live-system edits, no git commit/push.  
**Work dir:** `research/freebuff_runs/GB200-020-R3_ncaab_dcorr_work/` — script `analyze_dcorr_r3.py`, compact result `dcorr_r3_result.json`, multiple-testing ledger `dcorr_r3_ledger.jsonl`, run log `run.log`.  
**Prior reports read:** `research/gb200_zero_miss/lane_reports/GB200-020-R1.md` (48 variants) and `00_FBQ-GB200-020-R2_ncaab_D_corr.md` (85 variants), plus sibling NCAAB lane reports and outputs ledgers to avoid repeats.

## Summary

- **Same-player correlation is still NOT measurable in the NCAAB extracts.** All NCAAB legs are game-level markets (total / spread / alt_spread / moneyline). The `player` field is a leg description, not a player name; no NCAAB player-prop legs exist. No same-player claim is made.
- **New correlation-structure finding — same-game Total+Total same-side correlation scales with line distance.** In the main 2026-27 Kalshi 85–95c block, every line-gap bucket is positive and 4/4 date-fold stable for gaps 1–4:
  - gap 1: both-hit 90.17% vs ask product 83.31% = **+6.86pp** (n=1,801, corr excess vs empirical +8.06pp, phi 0.948, q<0.001, 4/4 folds);
  - gap 2: **+5.06pp** (n=1,165, 4/4); gap 3: **+6.02pp** (n=1,011, 4/4); gap 4: **+4.45pp** (n=1,685, 4/4); gap ≤2 combined **+6.15pp** (n=2,966, 4/4, LOO 47/47 positive);
  - gap 5–8: **+3.05pp** (n=3,188, 3/4 folds → NOT CONFIRMED); gap >8: **+4.30pp** (n=487, 3/4 → NOT CONFIRMED).
  - All gap buckets have **zero 2026-12-28+ holdout rows** → **INCONCLUSIVE (no holdout)**. Product-of-asks understates joint hit most when the two total lines are close.
- **Price band, quote timing and total level do not remove the linkage effect.** Total+Total same-side is positive in every slice: mixed 85–90/90–95 band **+4.61pp** (n=5,437, 4/4), both ≥93c **+3.76pp** (n=824, 4/4), both quotes ≤30 min **+4.89pp** (n=4,415, 4/4), same quote time **+4.83pp** (n=8,692, 4/4), mean total ≥150 **+5.42pp** (n=4,913, 4/4), mean total <140 **+4.21pp** (n=3,692, 3/4 → NOT CONFIRMED). All lack holdout → INCONCLUSIVE.
- **R2's same-team nested Spread+Spread same-side candidate remains slice-dependent.** With more line-gap resolution, gap ≤3 **+4.48pp** (n=386, 4/4, q=0.060), gap 4 **+5.94pp** (n=287, 4/4, q=0.0045 → INCONCLUSIVE no holdout), gap ≥5 **+2.60pp** (n=1,184, 3/4 → NOT CONFIRMED). Both-side-NO **+3.02pp** (n=1,347, 3/4), both-side-YES **+4.81pp** (n=510, 3/4), both 90–95c **+1.78pp** (n=407, 2/4), both 85–90c **+8.98pp** (n=33, 1/1). The full-cell 3/4 fold failure from R2 persists in its larger slices; the strongest high-price slice (90–95c) is weak and fold-unstable.
- **R2's structural ML+ML redundant-outcome finding replicates under leave-one-date-out:** full edge +8.25pp, LOO min +7.57pp / max +9.32pp, positive in 27/27 dates. Mechanical, no holdout, not a buy signal.
- **Historical real-vig NCAAB (`fs_parlay_legs`, 68,286 legs, 11,511 games, 2 seasons, `book_game_contract`, fair < ask) confirms the same-game ML+Spread same-side correlation independently in both seasons:** 2024-25 **+7.03pp** (n=11,292, 3/3 folds), 2025-26 **+7.69pp** (n=10,998, 2/2 folds), LOO positive in 298/298 dates. **All FS positives are INCONCLUSIVE (no 2026-12-28+ holdout rows in extract).**
  - New conditioning: correlation is much stronger for **close spreads** — |spread| ≤2.5 **+15.16pp** (n=5,318, 4/4, phi 0.607), 3–6.5 **+7.95pp** (n=7,274, 4/4), ≥7 **+2.63pp** (n=9,698, 4/4). Conference games **+8.77pp** vs non-conference **+4.69pp**; neutral vs non-neutral similar (~+7.0 vs +7.4pp); ML fair 0.50–0.70 **+11.45pp** (n=5,606, 4/4), 0.70–0.85 **+6.50pp** (n=3,203, 4/4), <0.50 **+7.04pp** (n=11,060, 4/4), ≥0.85 net edge collapses to **+0.46pp** (n=2,421, 2/4, NOT CONFIRMED) because the fair price already reflects the favourite.
  - ML+Total and Spread+Total same-side stay near zero in both seasons and both total-line splits (edges −0.31 to +0.72pp, fold-unstable, NOT CONFIRMED). Cross-market pairs remain near independent.
- **Real Kalshi NCAAB ticket legs — two new CONFIRMED rules, both negative-edge / avoid filters and both subsets of R2's confirmed no-partner pregame rule (not independent new edges):**
  - **80–95c no-partner pregame leg in a single-NCAAB-leg ticket:** discovery n=216, hit **81.48%** vs price **89.11%** = **−7.63pp** (p=0.0128, BH q=0.031, folds 3/3); holdout n=127, hit **87.40%** vs price **90.39%** = **−2.99pp** (same sign) → **CONFIRMED (avoid)**.
  - **80–95c no-partner pregame leg where the game appears in ≥2 distinct tickets:** discovery n=300, hit **82.67%** vs price **88.90%** = **−6.24pp** (p=0.0169, BH q=0.038, folds 3/3); holdout n=212, hit **89.62%** vs price **90.50%** = **−0.88pp** (same sign) → **CONFIRMED (avoid)**. This slice overlaps R2's full rule (300 of 344 discovery legs), so it is not a separate independent edge.
  - The contrast slice (ticket has ≥2 NCAAB legs) is **NOT CONFIRMED**: discovery n=128, −1.44pp (q=0.71, 2/3 folds), holdout n=87, **+2.45pp** (sign reversal). The R2 negative rule is therefore driven by **single-leg NCAAB tickets**, not all no-partner legs.
  - All pregame 80–95c legs where the game is in ≥2 distinct tickets: discovery n=397, −4.41pp (q=0.106, borderline, 3/3), holdout n=212, −0.88pp → **NOT CONFIRMED (BH miss)**.
  - By band/market, the negative signal is inconsistent on holdout: 80–85c discovery −9.82pp / holdout −5.81pp (q=0.176); 85–90c −5.25pp / holdout −9.68pp (q=0.219); 90–95c −3.29pp / holdout **+1.09pp** (q=0.314, sign flip); total market −7.53pp / holdout **+2.41pp** (q=0.103, sign flip); alt_spread −1.98pp / holdout −3.54pp (q=0.60); side=yes −7.57pp / holdout +5.95pp (q=0.103); side=no −3.24pp / holdout −7.03pp (q=0.379). None pass BH alone.
  - Same-game-partner pregame 85–90c legs: discovery n=41, hit 95.12% vs 87.05% = **+8.07pp** (q=0.037, 3/3 folds), but **holdout n=0** (max 1 NCAAB leg per ticket-game on holdout) → INCONCLUSIVE. 90–95c partner legs: −0.16pp (q=0.96, 1/3) → NOT CONFIRMED.
- **Preholdout real-ticket extract (`real_legs_preholdout.jsonl`, 1,173 CBB legs, 102 tickets, 10 dates, loss-conditioned `ticket_won=False` for all rows) remains descriptive only.** New combo-specific same-game contrasts all show correlation excess ≤0 (e.g., Total+Spread same-side −0.96pp p=0.75; diff-market 80–95 same-side −2.07pp; opposite-side −1.70pp; both 90–95c −0.87pp). No positive same-game correlation appears; all 12 variants NOT CONFIRMED / INCONCLUSIVE. Marginal levels are biased downward by loss-conditioning and are not used as calibration evidence.
- **Per-leg priority (Blaine ladder, 80–95% band):** R3 finds **no new positive-edge per-leg rule**. The confirmed leg rules are avoid filters: NCAAB 80–95c **pregame, no same-game partner, single-NCAAB-leg ticket** legs hit 81.48% vs 89.11% discovery and 87.40% vs 90.39% holdout — avoid them on the 80%+ ladder. On the one holdout slate, 90–95c legs were better than 80–90c, but this is one date and not confirmed. Same-game correlation is a **joint-pricing** effect (product of leg prices understates linked same-side combinations, especially close lines and close spreads; overstates coherent pairs when legs are logically exclusive), not evidence that a correlated leg is individually stronger than its price.
- **Multiple-testing / variant count:** **72 new variants** logged (70 with a formal discovery p-value): 23 Kalshi pairs, 21 FS pairs, 16 real legs, 12 preholdout pairs. **34/70 pass BH q≤0.10; 24 pass Bonferroni p≤0.10; 24 pass p≤0.05.** Verdicts: **2 CONFIRMED** (both negative-edge avoid slices), **39 NOT CONFIRMED**, **31 INCONCLUSIVE**. Cumulative lane ledger: **205 variants** (R1=48, R2=85, R3=72).

## Data and method

- **Sport filter:** NCAAB only (`sport == "cbb"` in `real_distinct_legs.parquet` / `real_legs_preholdout.jsonl`; `sport == "NCAAB"` in `fs_parlay_legs.parquet` / `kalshi_legs_85_95.csv.gz`). No other sport was pooled.
- **Kalshi 85–95c universe:** 17,478 NCAAB legs after dedupe by `kalshi_ticker`+`side`, 179 dates 2025-11-03..2026-12-23, 3,012 games; 59,163 within-game pairs in the main 2026-27 block (`date >= 2026-11-01`), 4 chronological date folds. **No rows on/after 2026-12-28** → no holdout in this extract. Real Kalshi asks; line parsed from ticker suffix.
- **FS historical NCAAB:** 68,286 legs, 11,511 games, 2 seasons (2024-25 = 34,342; 2025-26 = 33,944), 169,227 within-game pairs; 100% `price_source=book_game_contract` (real vig, fair < ask), `alt_dist==0`; markets total/spread/moneyline only. Folds = 4 chronological date chunks. **No 2026-12-28+ holdout rows.**
- **Real distinct Kalshi ticket legs:** 943 NCAAB legs / 94 tickets / 274 games; discovery 680 legs / 82 tickets / 15 dates 2026-11-03..2026-12-21; holdout 263 legs / 12 tickets / one date 2026-12-29; max NCAAB legs per ticket-game = 1 → **0 holdout same-game pairs**. Real Kalshi asks; `prot` False for all; `live` False/True/None (None treated as pregame); `model_p` null on holdout. Folds = 3 chronological discovery date chunks.
- **Preholdout JSONL:** 1,173 CBB legs / 102 tickets / 228 same-game pairs / 10 dates 2026-12-02..2026-12-21; loss-conditioned (`ticket_won=False` for all rows); used only for descriptive correlation contrasts.
- **Metrics:** `both-hit = P(leg1 hit and leg2 hit)`; **price product** = product of real leg asks (Kalshi/real/preholdout) or product of vig-free `fair` (FS); **empirical independence product** = pooled subset marginal-hit product (Kalshi/real/preholdout) or season×market×side empirical rates product (FS); `edge = both − price product`; `corr = both − empirical product`; `phi = (both − pi·pj)/sqrt(pi(1−pi)pj(1−pj))`. Price product is an independence-pricing benchmark, **not** a quoted combo ask; no taker/maker ROI or EDGE=True claim is made from product-of-asks. Leg tests cluster by game; pair tests cluster by game (same-game) or date (preholdout cross-game).
- **Holdout discipline:** new leg rules were frozen on discovery (n≥30, BH, 3-fold sign) and scored once on the 2026-12-29 holdout. All pair rules in Kalshi/FS/preholdout have no 2026-12-28+ coverage and are INCONCLUSIVE by rule when they pass BH + folds. Holdout is a single slate date, so holdout p-values are descriptive only.
- **Validation guardrails:** no synthetic zero-vig (`translated_main_fair`) rows used; FS is 100% real-vig `book_game_contract`. No maker-priced claim (maker-fill adverse-selection simulator not triggered). Derived `placed_date`/`date`/`is_holdout` fields used; no raw UTC slicing. No DB opened. No live scripts/ports/processes touched.
- **Multiple testing:** BH q=0.10 and Bonferroni applied globally across the 70 new discovery p-values (2 variants had no test). Every tested variant is in `dcorr_r3_ledger.jsonl`. Verdict rule (pre-specified, same as R2): CONFIRMED requires discovery n≥30 + BH q≤0.10 + folds same sign (≥2 valid folds) + holdout n≥20 with same sign (real legs); NOT CONFIRMED if BH fails, folds fail, or holdout sign reverses; INCONCLUSIVE if discovery n<30, no 2026-12-28+ holdout coverage, or small/none holdout.

## Candidate tables

Legend: `hit` = both-hit rate (pair rows) or leg hit rate (leg rows); `price` = product of leg prices (pair rows; fair product for FS) or mean leg ask (leg rows). `Edge` = hit − price; `Corr` = both-hit − empirical independence product; pp = percentage points. Fold = same-sign valid folds / valid folds. Holdout 0/– = no holdout rows/pairs in that extract.

### A. Kalshi 85–95c NCAAB pairs — new line-gap, band, timing and level variants (23)

All rows use the main 2026-27 block and 4 chronological date folds. No holdout rows exist on/after 2026-12-28.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | Total+Total same-side, gap ==1 (`r3_k_tt_same_gap1`) | 1,801 | 0.9017 | 0.8331 | +6.86 | +8.06 | 0.948 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, gap ==2 (`r3_k_tt_same_gap2`) | 1,165 | 0.8747 | 0.8241 | +5.06 | +9.00 | 0.890 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, gap ==3 (`r3_k_tt_same_gap3`) | 1,011 | 0.8793 | 0.8192 | +6.02 | +8.16 | 0.855 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, gap 5–8 (`r3_k_tt_same_gap5_8`) | 3,188 | 0.8476 | 0.8170 | +3.05 | +7.07 | 0.677 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Total+Total same-side, gap >8 (`r3_k_tt_same_gap_gt8`) | 487 | 0.8706 | 0.8277 | +4.30 | +3.95 | 0.492 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Total+Total same-side, gap ≤2 (`r3_k_tt_same_gap_le2`) | 2,966 | 0.8911 | 0.8296 | +6.15 | +8.44 | 0.923 | 4/4 | 0 | INCONCLUSIVE (no holdout; LOO 47/47) |
| NCAAB | Total+Total same-side, gap 6–10 (`r3_k_tt_same_gap6_10`) | 1,698 | 0.8428 | 0.8160 | +2.67 | +6.03 | 0.591 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Total+Total same-side, mixed <90c / ≥90c (`r3_k_tt_same_mixed_band`) | 5,437 | 0.8527 | 0.8066 | +4.61 | +7.70 | 0.733 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, both ≥93c (`r3_k_tt_same_both_ge93`) | 824 | 0.9223 | 0.8848 | +3.76 | +5.36 | 0.847 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, both quotes ≤30 min (`r3_k_tt_same_both_q_le30`) | 4,415 | 0.8686 | 0.8198 | +4.89 | +7.71 | 0.786 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, same quote time (`r3_k_tt_same_q_equal`) | 8,692 | 0.8692 | 0.8209 | +4.83 | +7.65 | 0.783 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, different quote times (`r3_k_tt_same_q_diff`) | 765 | 0.8641 | 0.8354 | +2.87 | +7.40 | 0.751 | 3/3 | 0 | NOT CONFIRMED (BH q=0.21) |
| NCAAB | Total+Total same-side, mean line ≥150 (`r3_k_tt_same_meanline_ge150`) | 4,913 | 0.8730 | 0.8188 | +5.42 | +7.66 | 0.812 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Total+Total same-side, mean line <140 (`r3_k_tt_same_meanline_lt140`) | 3,692 | 0.8697 | 0.8276 | +4.21 | +7.26 | 0.779 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Total+Total opposite-side, gap 5–10 (`r3_k_tt_opp_gap5_10`) | 8 | 0.1250 | 0.8218 | −69.68 | −9.38 | −0.655 | 0/0 | 0 | INCONCLUSIVE (n<30) |
| NCAAB | Total+Total opposite-side, gap >10 (`r3_k_tt_opp_gap_gt10`) | 12,520 | 0.7776 | 0.8212 | −4.35 | −1.23 | −0.125 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Spread same-team same-side, gap ≤3 (`r3_k_ss_same_team_same_gap_le3`) | 386 | 0.8731 | 0.8283 | +4.48 | +8.81 | 0.874 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Spread same-team same-side, gap ==4 (`r3_k_ss_same_team_same_gap4`) | 287 | 0.8850 | 0.8256 | +5.94 | +8.00 | 0.868 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | Spread+Spread same-team same-side, gap ≥5 (`r3_k_ss_same_team_same_gap_ge5`) | 1,184 | 0.8505 | 0.8245 | +2.60 | +6.20 | 0.629 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Spread+Spread same-team same-side, both NO (`r3_k_ss_same_team_same_side_no`) | 1,347 | 0.8508 | 0.8206 | +3.02 | +7.25 | 0.704 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Spread+Spread same-team same-side, both YES (`r3_k_ss_same_team_same_side_yes`) | 510 | 0.8863 | 0.8382 | +4.81 | +6.39 | 0.757 | 3/4 | 0 | NOT CONFIRMED (folds 3/4) |
| NCAAB | Spread+Spread same-team same-side, both 90–95c (`r3_k_ss_same_team_same_both_90_95`) | 407 | 0.8894 | 0.8716 | +1.78 | +6.98 | 0.818 | 2/4 | 0 | NOT CONFIRMED (folds 2/4) |
| NCAAB | Spread+Spread same-team same-side, both 85–90c (`r3_k_ss_same_team_same_both_85_90`) | 33 | 0.8485 | 0.7587 | +8.98 | +10.28 | 0.879 | 1/1 | 0 | NOT CONFIRMED (BH/folds) |

### B. FS historical real-vig NCAAB pairs — new season, strength, spread/total-line and context slices (21)

Price = product of vig-free `fair` (book game contract, real vig). `Corr` is vs season×market×side empirical marginals. No 2026-12-28+ holdout rows.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | ML+Spread same-side, 2024-25 (`r3_fs_ml_spread_same_side_2024_25`) | 11,292 | 0.3204 | 0.2501 | +7.03 | +7.11 | 0.282 | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, 2025-26 (`r3_fs_ml_spread_same_side_2025_26`) | 10,998 | 0.3270 | 0.2500 | +7.69 | +7.92 | 0.308 | 2/2 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, ML fair <0.50 (`r3_fs_ml_spread_same_side_mlfair_lt50`) | 11,060 | 0.2128 | 0.1424 | +7.04 | +4.84 | 0.332 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, ML fair 0.50–0.70 (`r3_fs_ml_spread_same_side_mlfair_50_70`) | 5,606 | 0.4112 | 0.2967 | +11.45 | +9.84 | 0.472 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, ML fair 0.70–0.85 (`r3_fs_ml_spread_same_side_mlfair_70_85`) | 3,203 | 0.4493 | 0.3843 | +6.50 | +10.02 | 0.285 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, ML fair ≥0.85 (`r3_fs_ml_spread_same_side_mlfair_ge85`) | 2,421 | 0.4610 | 0.4564 | +0.46 | +10.96 | 0.089 | 2/4 | 0 | NOT CONFIRMED (folds/BH) |
| NCAAB | ML+Spread same-side, \|spread\| ≤2.5 (`r3_fs_ml_spread_same_side_spabs_le25`) | 5,318 | 0.4017 | 0.2501 | +15.16 | +15.31 | 0.607 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, \|spread\| 3–6.5 (`r3_fs_ml_spread_same_side_spabs_3_65`) | 7,274 | 0.3297 | 0.2502 | +7.95 | +8.11 | 0.319 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, \|spread\| ≥7 (`r3_fs_ml_spread_same_side_spabs_ge7`) | 9,698 | 0.2764 | 0.2500 | +2.63 | +2.78 | 0.105 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, neutral site (`r3_fs_ml_spread_same_side_neutral`) | 2,788 | 0.3199 | 0.2501 | +6.99 | +7.13 | 0.280 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, non-neutral (`r3_fs_ml_spread_same_side_non_neutral`) | 19,502 | 0.3242 | 0.2501 | +7.41 | +7.56 | 0.297 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, conference (`r3_fs_ml_spread_same_side_conf`) | 14,584 | 0.3377 | 0.2500 | +8.77 | +8.91 | 0.351 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Spread same-side, non-conference (`r3_fs_ml_spread_same_side_nonconf`) | 7,706 | 0.2970 | 0.2501 | +4.69 | +4.85 | 0.188 | 4/4 | 0 | INCONCLUSIVE (no holdout) |
| NCAAB | ML+Total same-side, total line ≤135 (`r3_fs_ml_total_same_side_tot_le135`) | 2,144 | 0.2575 | 0.2503 | +0.72 | +0.63 | 0.030 | 3/4 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | ML+Total same-side, total line >145 (`r3_fs_ml_total_same_side_tot_gt145`) | 12,454 | 0.2485 | 0.2500 | −0.15 | −0.22 | −0.006 | 3/4 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | Spread+Total same-side, total line ≤135 (`r3_fs_spread_total_same_side_tot_le135`) | 2,168 | 0.2555 | 0.2500 | +0.55 | +0.56 | 0.022 | 3/4 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | Spread+Total same-side, total line >145 (`r3_fs_spread_total_same_side_tot_gt145`) | 12,886 | 0.2469 | 0.2500 | −0.31 | −0.31 | −0.013 | 3/4 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | ML+Total same-side, 2024-25 (`r3_fs_ml_total_same_side_2024_25`) | 11,292 | 0.2491 | 0.2501 | −0.10 | −0.26 | −0.004 | 2/3 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | ML+Total same-side, 2025-26 (`r3_fs_ml_total_same_side_2025_26`) | 11,034 | 0.2472 | 0.2501 | −0.28 | −0.27 | −0.011 | 2/2 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | Spread+Total same-side, 2024-25 (`r3_fs_spread_total_same_side_2024_25`) | 11,522 | 0.2474 | 0.2500 | −0.26 | −0.25 | −0.010 | 2/3 | 0 | NOT CONFIRMED (BH/folds) |
| NCAAB | Spread+Total same-side, 2025-26 (`r3_fs_spread_total_same_side_2025_26`) | 11,404 | 0.2502 | 0.2500 | +0.02 | +0.02 | 0.001 | 1/2 | 0 | NOT CONFIRMED (BH/folds) |

### C. Real Kalshi NCAAB ticket legs — new band, market, ticket and game-context slices (16)

Discovery = 680 legs / 82 tickets / 15 dates; holdout = 263 legs / 12 tickets / one date 2026-12-29. Prices = real Kalshi leg asks. Folds = 3 chronological discovery date chunks. All rows are pregame unless noted.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Folds | Hold n | Hold hit | Hold price | Hold edge pp | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | 80–85c no-partner pregame (`r3_real_leg_80_85_no_partner_pregame`) | 66 | 0.7273 | 0.8255 | −9.82 | 3/3 | 26 | 0.7692 | 0.8273 | −5.81 | NOT CONFIRMED (BH q=0.176) |
| NCAAB | 85–90c no-partner pregame (`r3_real_leg_85_90_no_partner_pregame`) | 118 | 0.8220 | 0.8746 | −5.25 | 2/3 | 22 | 0.7727 | 0.8696 | −9.68 | NOT CONFIRMED (BH q=0.219) |
| NCAAB | 90–95c no-partner pregame (`r3_real_leg_90_95_no_partner_pregame`) | 173 | 0.8902 | 0.9231 | −3.29 | 3/3 | 172 | 0.9302 | 0.9194 | +1.09 | NOT CONFIRMED (BH; holdout sign flip) |
| NCAAB | 80–95c no-partner pregame, mtype2=total (`r3_real_leg_80_95_no_partner_pregame_total`) | 165 | 0.8182 | 0.8935 | −7.53 | 2/3 | 99 | 0.9394 | 0.9153 | +2.41 | NOT CONFIRMED (BH; holdout sign flip) |
| NCAAB | 80–95c no-partner pregame, mtype2=alt_spread (`r3_real_leg_80_95_no_partner_pregame_altspread`) | 129 | 0.8837 | 0.9036 | −1.98 | 2/3 | 89 | 0.8764 | 0.9118 | −3.54 | NOT CONFIRMED (BH q=0.60) |
| NCAAB | 80–95c no-partner pregame, mtype2=moneyline (`r3_real_leg_80_95_no_partner_pregame_moneyline`) | 24 | 0.8333 | 0.8758 | −4.25 | 1/1 | 7 | 1.0000 | 0.9029 | +9.71 | INCONCLUSIVE (n<30) |
| NCAAB | 80–95c no-partner pregame, mtype2=spread (`r3_real_leg_80_95_no_partner_pregame_spread`) | 26 | 0.7308 | 0.8200 | −8.92 | 0/1 | 19 | 0.7368 | 0.8205 | −8.37 | INCONCLUSIVE (n<30) |
| NCAAB | **80–95c no-partner pregame, ticket size 1 (`r3_real_leg_80_95_no_partner_pregame_n1ticket`)** | **216** | **0.8148** | **0.8911** | **−7.63** | **3/3** | **127** | **0.8740** | **0.9039** | **−2.99** | **CONFIRMED (negative-edge / AVOID)** |
| NCAAB | 80–95c no-partner pregame, ticket size ≥2 (`r3_real_leg_80_95_no_partner_pregame_n2ticket`) | 128 | 0.8750 | 0.8894 | −1.44 | 2/3 | 87 | 0.9310 | 0.9066 | +2.45 | NOT CONFIRMED (BH q=0.71; holdout flip) |
| NCAAB | 80–95c no-partner pregame, side=yes (`r3_real_leg_80_95_no_partner_pregame_side_yes`) | 166 | 0.8133 | 0.8889 | −7.57 | 3/3 | 103 | 0.9612 | 0.9017 | +5.95 | NOT CONFIRMED (BH q=0.103; holdout flip) |
| NCAAB | 80–95c no-partner pregame, side=no (`r3_real_leg_80_95_no_partner_pregame_side_no`) | 178 | 0.8596 | 0.8919 | −3.24 | 2/3 | 111 | 0.8378 | 0.9081 | −7.03 | NOT CONFIRMED (BH q=0.379) |
| NCAAB | 85–90c same-game-partner pregame (`r3_real_leg_80_95_samegame_partner_pregame_85_90`) | 41 | 0.9512 | 0.8705 | +8.07 | 3/3 | 0 | – | – | – | INCONCLUSIVE (holdout n=0) |
| NCAAB | 90–95c same-game-partner pregame (`r3_real_leg_80_95_samegame_partner_pregame_90_95`) | 76 | 0.9211 | 0.9226 | −0.16 | 1/3 | 0 | – | – | – | NOT CONFIRMED (BH q=0.96) |
| NCAAB | 80–95c pregame, game in ≥2 distinct tickets (`r3_real_leg_80_95_pregame_multi_ticket_game`) | 397 | 0.8464 | 0.8904 | −4.41 | 3/3 | 212 | 0.8962 | 0.9050 | −0.88 | NOT CONFIRMED (BH q=0.106) |
| NCAAB | 80–95c pregame, game in exactly 1 ticket (`r3_real_leg_80_95_pregame_single_ticket_game`) | 77 | 0.9351 | 0.9004 | +3.47 | 2/2 | 2 | 1.0000 | 0.9050 | +9.50 | NOT CONFIRMED (BH q=0.337; holdout n=2) |
| NCAAB | **80–95c no-partner pregame, game in ≥2 distinct tickets (`r3_real_leg_80_95_no_partner_pregame_multi_ticket_game`)** | **300** | **0.8267** | **0.8890** | **−6.24** | **3/3** | **212** | **0.8962** | **0.9050** | **−0.88** | **CONFIRMED (negative-edge / AVOID)** |

### D. Preholdout real-ticket extract (`real_legs_preholdout.jsonl`) — new combo-specific same-game contrasts (12; descriptive only)

All legs are pre-2026-12-28 and loss-conditioned (`ticket_won=False` for all rows); marginal levels are biased downward and not used as calibration. Price = product of real leg asks. Holdout = none in this extract.

| Sport | Rule (variant id) | Disc n | Disc hit | Disc price | Edge pp | Corr pp | phi | Folds | Hold n | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NCAAB | same-game Total+Spread same-side (`r3_pre_same_game_total_spread_same_side`) | 56 | 0.8036 | 0.7783 | +2.53 | −0.96 | −0.108 | 1/2 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | same-game Total+Spread opposite-side (`r3_pre_same_game_total_spread_opp_side`) | 102 | 0.7059 | 0.7499 | −4.41 | −2.08 | −0.169 | 2/3 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | same-game Total+Game same-side (`r3_pre_same_game_total_game_same_side`) | 43 | 0.5814 | 0.8108 | −22.94 | −4.16 | −0.259 | 1/1 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | same-game Total+Game opposite-side (`r3_pre_same_game_total_game_opp_side`) | 1 | 1.0000 | 0.6794 | +32.06 | 0.00 | 0.000 | 0/0 | 0 | INCONCLUSIVE (n<30) |
| NCAAB | same-game Spread+Game same-side (`r3_pre_same_game_spread_game_same_side`) | 6 | 0.8333 | 0.8804 | −4.71 | 0.00 | 0.000 | 0/0 | 0 | INCONCLUSIVE (n<30) |
| NCAAB | same-game Spread+Game opposite-side (`r3_pre_same_game_spread_game_opp_side`) | 1 | 1.0000 | 0.7743 | +22.57 | 0.00 | 0.000 | 0/0 | 0 | INCONCLUSIVE (n<30) |
| NCAAB | diff-market same-side both 85–95c (`r3_pre_same_game_diff_market_85_95_same_side`) | 84 | 0.7024 | 0.8186 | −11.62 | −2.13 | −0.171 | 2/3 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | diff-market opposite-side both 85–95c (`r3_pre_same_game_diff_market_85_95_opp_side`) | 52 | 0.8462 | 0.8200 | +2.61 | −0.59 | −0.083 | 1/1 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | diff-market same-side both 80–95c (`r3_pre_same_game_diff_market_80_95_same_side`) | 95 | 0.7053 | 0.8084 | −10.32 | −2.07 | −0.169 | 2/3 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | diff-market opposite-side both 80–95c (`r3_pre_same_game_diff_market_80_95_opp_side`) | 72 | 0.7361 | 0.7957 | −5.96 | −1.70 | −0.150 | 2/2 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | same-game pair both 90–95c (`r3_pre_same_game_90_95_both`) | 72 | 0.8056 | 0.8537 | −4.81 | −0.87 | −0.103 | 1/2 | 0 | NOT CONFIRMED (descriptive) |
| NCAAB | cross-game same-side both 80–95c baseline (`r3_pre_cross_game_same_side_80_95_baseline`) | 5,170 | 0.7387 | 0.8084 | −6.97 | −0.10 | −0.008 | 3/4 | 0 | NOT CONFIRMED (descriptive) |

## Red-team diagnostics

- **Kalshi Total+Total same-side (R2 candidate):** full main-block edge +4.67pp (n=9,457, 4/4 folds: +1.88 / +5.19 / +6.62 / +4.41pp); LOO min +4.43pp / max +5.06pp, positive in **47/47** leave-one-date-out samples; date-level edges positive in 37/47 dates. New gap slices: gap≤2 full +6.15pp (LOO 47/47, +5.97 to +6.45), gap3 +6.02 (47/47), gap4 +4.45 (47/47), gap5–8 +3.05 (47/47, but 3/4 folds), gap>8 +4.30 (43/43, 3/4 folds). Direction is robust inside the 2026-27 block; no 2026-12-28+ holdout exists in the extract.
- **Kalshi Spread+Spread same-team same-side:** full main-block edge +3.51pp; LOO min +3.22pp / max +3.97pp, 47/47 positive; date-level edges positive in 34/47 dates. Gap≤3 and gap4 pass 4/4 folds; gap≥5, side splits and the 90–95c slice fail fold stability. No holdout.
- **Kalshi ML+ML redundant-outcome (R2):** LOO min +7.57pp / max +9.32pp, 27/27 positive; mechanical (same outcome via mirrored contracts), not a tradeable edge.
- **FS ML+Spread same-side (R2 candidate):** full edge +7.36pp, LOO min +7.28 / max +7.47, **298/298** positive; 2024-25 LOO 151/151 (+6.94 to +7.17), 2025-26 LOO 147/147 (+7.53 to +7.92). Near-null combos remain weak: ML+Total same-side LOO −0.25 to −0.13pp; Spread+Total same-side −0.18 to −0.07pp, date edges positive in only ~half the dates (167/298 and 154/298). No holdout.
- **Real no-partner pregame rule (R2 confirmed):** LOO over the 12 discovery dates keeps the negative sign **12/12** (range −6.14 to −4.13pp). Date-level edges are negative on 8 of 12 dates and positive on 4 small dates (2026-11-03 +3.71 n=14; 11-04 +7.0 n=1; 11-28 +3.12 n=17; 12-04 +0.83 n=18; 12-12 +16.33 n=3), so the sign is not universal by date but the pooled leave-one-out result is stable. Holdout pregame panel: all 214 no-partner 80–95c legs hit 89.72% vs 90.50% = −0.78pp; 0 partner legs on holdout. New slices show the negative edge is concentrated in single-NCAAB-leg tickets (holdout −2.99pp) and disappears/reverses in multi-leg tickets (holdout +2.45pp).
- **Real partner legs:** discovery 85–90c partner pregame +8.07pp (n=41, q=0.037, 3/3 folds) cannot be confirmed because the one-date holdout has zero same-game partner legs (max 1 NCAAB leg per ticket-game). Treat as INCONCLUSIVE, not a buy.
- **Preholdout extract:** all new same-game correlation excess values are negative or near zero (Total+Spread −0.96pp p=0.75; diff-market 80–95 same-side −2.07pp; opposite-side −1.70pp; both 90–95c −0.87pp). Cross-game baseline edge −6.97pp (p=0.040, q=0.085, 3/4 folds) reflects the loss-conditioned extract, not correlation.

## Interpretation and limits

1. **Correlation answer:** NCAAB same-game correlation is concentrated in **logically linked legs**: nested same-market ladders (Total+Total same-side, strongest when lines are close: gap≤2 +6.15pp net, +8.44pp correlation excess; Spread+Spread same-team same-side gap≤4 +4.5 to +5.9pp), redundant ML winner/loser mirrors (+8.25pp), and coherent ML+Spread pairs (FS same-side +7.36pp, strongest for close spreads ≤2.5: +15.16pp). Cross-market non-linked pairs (ML+Total, Spread+Total) are near independent (≈0pp) with fold-unstable small deviations. Same-player correlation cannot be tested because no NCAAB player props exist in these extracts.
2. **Pricing answer:** The extracts contain per-leg asks, not a quoted combo ask. We tested the product-of-leg-prices independence benchmark. For linked legs, product pricing understates joint hit most for close lines/close spreads and when price is not already near 1 (FS ML fair ≥0.85 collapses to +0.46pp net). For cross-market pairs the product benchmark is close to realized joint hit within ~0.1–0.3pp. No taker/maker ROI is claimed from product-of-asks; buying both legs separately costs the sum of asks, and for redundant same-outcome ML legs costs ≈$1.90 to win $1.
3. **Holdout limits:** Kalshi 85–95 and FS extracts contain **no rows on/after 2026-12-28**; all their positives are INCONCLUSIVE under the lane rule, even when fold/LOO replication is strong. Real distinct holdout is one slate date (2026-12-29, 263 legs / 12 tickets) with **zero same-game pairs** (max one NCAAB leg per game per ticket), so same-game pair rules cannot be confirmed on it. The two CONFIRMED rules are leg-level negative-edge avoid slices; both attenuate on holdout (−7.63pp → −2.99pp; −6.24pp → −0.88pp) and overlap the R2 rule.
4. **No synthetic-ask / no maker claims:** FS NCAAB is 100% real-vig `book_game_contract` (`fair < ask`, `alt_dist=0`); no `translated_main_fair` zero-vig rows used. Kalshi/real legs use real asks. No maker-priced claim was made, so the maker-fill adverse-selection simulator was not required. No `real_kalshi_combos.jsonl` single-date claims; no sports pooling.
5. **Data hygiene:** Only derived extracts under `research/gb200_zero_miss/inputs/` were read; no databases opened; no UTC timestamp slicing; no recorders/live scripts/ports/processes touched; no bets/trading APIs; no git commit/push. No raw prediction CSV/parquet dumps created; work dir retains only the script, compact JSON result, JSONL ledger and run log. New report path was verified untracked and did not exist before writing; no prior report was modified.

## Variant count and multiple testing

- **72 new variants logged** (`dcorr_r3_ledger.jsonl`): Kalshi 23, FS 21, real legs 16, preholdout 12. **70 have a formal discovery p-value** (2 preholdout variants had n<30/no test).
- **BH q≤0.10 passes: 34/70; Bonferroni p≤0.10: 24; p≤0.05: 24.**
- **Verdicts: 2 CONFIRMED, 39 NOT CONFIRMED, 31 INCONCLUSIVE.** Both CONFIRMED are negative-edge avoid filters (`r3_real_leg_80_95_no_partner_pregame_n1ticket`, `r3_real_leg_80_95_no_partner_pregame_multi_ticket_game`), and both are subsets of R2's confirmed no-partner pregame rule.
- **Cumulative lane ledger with R1 (48) and R2 (85): 205 variants.** No R1/R2 test was repeated identically; R3 adds line-gap/band/quote-level/line-level correlation slices, season/strength/context FS splits, per-band/market/ticket/game-context real-leg red-team slices, and combo-specific preholdout contrasts.
