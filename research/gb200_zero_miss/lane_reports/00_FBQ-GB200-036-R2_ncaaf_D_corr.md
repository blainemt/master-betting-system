# GB200-036-R2 refill 2 — NCAAF D_correlation (same-game / same-player correlation)

**Lane:** D_correlation (NCAAF only) · **Refill pass:** 2 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Prior state:** `00_FBQ-GB200-036-R1.md` tested 70 rows (62 new variants + 8 prior rechecks); `00_FBQ-GB200-036-R1_refill1b.md` added 16 new variants. This pass tests **19 NEW primary variants** (18 evaluable in the BH/Bonferroni family, m=18; 1 small cell n=99 kept), **13 leg-level rows**, and **7 red-team checks** = **39 recorded rows**, with **0 name overlap** with the 86 prior refill rows. Combined BH with prior evaluable new rows uses m=93.
- **Universe (same loading rules as R1):** 10,816 raw NCAAF rows → 9 dual-side tickers dropped → **10,798 legs**, **56,039 same-game pairs**, **199,754 triples**, **13,338 quadruples** (13,165 SSSS + 173 TTTT), 29,394 cross-game Spread+Spread control pairs, 8,943 cross-game Total+Total control pairs, **1,303 games**, **58 dates**, 2026-08-27 → 2026-11-28. Base leg hit **87.47%**, mean ask **90.06%**, mean mid **87.50%**.
- **Discovery pass (BH q≤0.10 + Bonferroni 0.05/18 + fold sign):** 12/18 delta, 9/18 ask-gap. BH alone 14/18 delta, 11/18 ask; Bonferroni 12/18 delta. Verdicts (primary): **8 INCONCLUSIVE, 9 NOT CONFIRMED, 2 CONTROLS OK, 0 CONFIRMED**.
- **Headline — depth amplifies the independence error.** Same-game same-team same-side spread ladders: 2-leg `SS_same_team_same_side` joint **87.40%** vs independence **80.17%** (+7.24pp) and ask product **81.52%** (+5.88pp); 3-leg `TRI_SSS` joint **87.30%** vs ask product **73.97%** (+13.33pp); new 4-leg `QUAD_SSSS_same_team_same_side` joint **87.16%** vs independence **68.40%** (+18.76pp) and ask product **67.16%** (**+20.00pp**, 13,165 quads / 489 games / 43 dates, 3/3 folds, BH q_delta 1.1e-07, q_ask 1.5e-10, Bonferroni pass). **Combo pricing treats correlated legs as independent — yes.**
- **Mechanism (red-team):** these ladders are monotone nested events. The realized joint equals the **harder-leg** hit rate: SS 87.40% vs 87.42% (gap −0.02pp; nesting violations 0.02%; P(easy hits | hard hits) = 99.98%); TT 85.02% vs 85.02% (0 violations; P(easy | hard hits) = 100%). The joint is calibrated to the **harder-leg mid** (SS +0.34pp, p=0.77; TT +0.32pp, p=0.74) and sits **+5.88pp / +3.50pp above the naive ask product** because the product prices the same event twice. Fair combo value ≈ hardest-leg probability, not the product.
- **Controls behave:** cross-game Spread+Spread same-side Δ = **−0.08pp** (p=0.62); cross-game Total+Total same-side Δ = **+0.05pp** (p=0.86). Their ask products sit **−3.54pp / −6.10pp** below realized joint (the normal vig/overround baseline), so same-game cells are ~9.4–9.6pp above the correct independence baseline. Correlation, not a pricing artifact.
- **Cross-lane red-team (R2-033 KEEP):** in the subset where **both** legs satisfy the R2-033 KEEP leg filter (`Spread + line≤7 + side=no + 60m + width≤1c`), n=410: joint **98.05%** vs independence **97.33%** (**+0.72pp**, p=0.32, folds 1/3 — correlation null) while ask product is **80.49%** (+17.55pp vs ask). That huge ask gap is **single-leg mispricing** (the legs hit ~98–99% vs ~89.5% asks), not correlation. The complement (n=9,718) carries the correlation: joint **86.95%** vs independence **79.48%** (+7.47pp) and ask product **81.56%** (+5.39pp), 3/3 folds. The 033 leg filter and the D_correlation effect are separate phenomena.
- **Leg-level 80–95% band (Blaine priority):** hardest leg of a same-team same-side spread ladder hits **84.21%** vs ask **87.02%** (**−2.80pp**; mid edge +0.10pp, n=1,514); easiest hits **91.06%** vs ask **92.77%** (−1.71pp; mid +0.63pp, n=1,543). Total same-side: hardest **82.43%** vs ask 87.38% (−4.95pp; mid −1.41pp, n=1,520); easiest 89.40% vs ask 92.61% (−3.20pp; mid −0.41pp, n=1,519). Spread legs with **no** same-team same-side partner are the weakest ask cell: **84.54%** vs ask 89.56% (−5.02pp; mid −0.97pp, n=582). No positive ask or mid edge in any leg group; baseline is −2.59pp vs ask / −0.03pp vs mid. R1b's partner advantage (+2.16pp hit) does not survive as an edge-vs-ask contrast after clustering (partner minus none +3.46pp, p=0.19; partner legs also have higher asks 90.11% vs 89.56%).
- **Red-team jackknife:** all prior top candidates are robust to leave-one-game-out and leave-one-date-out (fraction of positive LOO deltas = 1.00). Minimum LOGO/LODO Δ: `SS_same_team_same_side` +7.03/+6.68pp; `SS_both60` +4.37/+4.32pp; `TT_same_side` +7.52/+7.40pp; `TRI_SSS` +12.99/+12.35pp; `QUAD_SSSS` +17.58/+17.06pp. Not driven by one game or date.
- **Holdout:** official Kalshi NCAAF **0 rows** on/after 2026-12-28 (max date 2026-11-28); `real_distinct_legs` cfb **0 holdout rows** (68 rows total, max placed 2026-12-26, 1 SS same-team same-side pair, joint 0/1 — meaningless). Supplemental export: 24 NCAAF holdout legs (13 settled HOU-ORE on 12-29, 11 unfinalized on 12-30), settled = **1 game, 8 tickets, 9 unique markets**. Prior frozen all-same-game-2-leg rule: **5/5 = 100% vs 80.78% fill product (+19.22pp)** — pseudo-replicated (5 tickets share 9 unique legs and 1 game; effective n = 1 game). R2 frozen top rule `QUAD_SSSS_same_team_same_side` and the SS/TT pair rules have **holdout n=0** (0 settled spread legs; settled tickets are TeamTotal+Total, no two pure total legs). **CONFIRMED = 0.**
- **Same-player:** still structurally absent in NCAAF (0 player-prop rows in the Kalshi extract; `real_distinct_legs` cfb has 0 player-prop mtypes; `fs_parlay_legs` has no NCAAF; the non-null `player` strings in real_distinct are game-description text for ML/Spread/Total). Empty cell, not a null.
- **Compute:** single local pass, 25.7s, peak RSS **488 MB** (<512 MB control-plane ceiling), no heavy offload needed; no DB opened; export holdout dates converted UTC→America/New_York ET (no UTC `[:10]` slicing). No synthetic-ask rows; no taker/maker ROI or EDGE claims; all gaps are probability points vs real ask/mid.

## Candidate table — new primary variants

Gap = joint hit − mean independence product, and Δ vs ask = joint hit − mean product of real leg asks (probability points; not ROI). Holdout n=0 for all rows (official NCAAF holdout empty). Fold stability = same-sign evaluable folds (n≥30 each): F1 ≤2026-10-17, F2 2026-10-20..11-07, F3 ≥2026-11-10. Discovery pass requires BH q≤0.10, Bonferroni α=0.05/18 and fold sign.

| Sport | Rule | Discovery n | Joint hit | Indep | Δ vs indep | Ask product | Δ vs ask | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | `QUAD_SSSS_same_team_same_side` (4 spreads, same team, same side) | 13,165 | 87.16% | 68.40% | +18.76pp | 67.16% | **+20.00pp** | 3/3 (+13.72 / +20.43 / +22.62) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `QUAD_TTTT_same_side` (4 totals, same side) | 173 | 88.44% | 76.40% | +12.04pp | 70.41% | +18.03pp | 2/2 | 0 / — / — | NOT CONFIRMED (Bonferroni delta fail; ask passes; small n) |
| NCAAF | `QUAD_TTTT_same_no` (4 totals, all no) | 99 | 87.88% | 77.62% | +10.26pp | 65.85% | +22.03pp | 1/1 | 0 / — / — | NOT CONFIRMED (n<100, not evaluable) |
| NCAAF | `SS_st_ss_mixed_band` (one leg ≤90c, other >90c) | 5,503 | 86.86% | 80.37% | +6.49pp | 81.35% | +5.51pp | 3/3 (+4.86 / +7.29 / +7.39) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `TT_same_side_mixed_band` | 2,030 | 84.73% | 77.10% | +7.63pp | 81.40% | +3.33pp | 3/3 (+6.97 / +8.54 / +7.40) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_askdiff_ge4c` (|ask1−ask2| ≥4c) | 4,775 | 86.83% | 80.62% | +6.21pp | 80.55% | +6.28pp | 3/3 (+5.00 / +6.78 / +6.89) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_askdiff_le1c` | 573 | 89.88% | 82.67% | +7.21pp | 85.45% | +4.43pp | 3/3 (+3.68 / +7.46 / +11.30) | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap multiplicity fails) |
| NCAAF | `TT_same_side_askdiff_ge4c` | 1,880 | 84.26% | 76.10% | +8.16pp | 80.51% | +3.75pp | 3/3 (+6.58 / +9.82 / +8.18) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `TT_same_side_askdiff_le1c` | 209 | 84.69% | 77.91% | +6.77pp | 84.87% | −0.18pp | 3/3 | 0 / — / — | NOT CONFIRMED (ask gap null) |
| NCAAF | `SS_st_ss_both30` (both quoted 30m pre-start) | 3,566 | 83.76% | 73.66% | +10.11pp | 81.55% | +2.21pp | 3/3 (+6.52 / +11.83 / +12.73) | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `TT_same_side_both30` | 954 | 88.26% | 81.64% | +6.62pp | 81.41% | +6.85pp | 3/3 (+4.75 / +9.74 / +5.25) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_diff_quote` (legs quoted at different minutes) | 183 | 85.79% | 81.25% | +4.54pp | 83.48% | +2.31pp | 3/3 | 0 / — / — | NOT CONFIRMED (discovery null) |
| NCAAF | `TT_same_side_diff_quote` | 210 | 82.38% | 74.25% | +8.13pp | 84.32% | −1.94pp | 3/3 | 0 / — / — | NOT CONFIRMED (BH-only delta; Bonferroni fails) |
| NCAAF | `SS_st_ss_both_narrow_le1c` (both widths ≤1c) | 5,580 | 87.56% | 79.72% | +7.84pp | 81.21% | +6.35pp | 3/3 (+7.94 / +8.04 / +7.40) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `TT_same_side_both_narrow_le1c` | 1,123 | 87.53% | 80.33% | +7.21pp | 81.16% | +6.37pp | 3/3 (+5.19 / +10.24 / +5.97) | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap Bonferroni 0.0507 just fails) |
| NCAAF | `SS_st_ss_both_R2KEEPleg` (both legs in R2-033 KEEP filter) | 410 | 98.05% | 97.33% | +0.72pp | 80.49% | +17.55pp | 1/3 (0.00 / +1.86 / 0.00) | 0 / — / — | NOT CONFIRMED (correlation null; ask gap is single-leg mispricing) |
| NCAAF | `SS_st_ss_not_both_R2KEEPleg` (complement) | 9,718 | 86.95% | 79.48% | +7.47pp | 81.56% | +5.39pp | 3/3 (+6.05 / +8.05 / +8.40) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |

## Controls and mechanism red-team

| Check | n | Joint hit | Indep | Δ vs indep | Ask product | Δ vs ask | p(Δ) | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `XGAME_SS_same_side` (cross-game control) | 29,394 | 77.72% | 77.81% | **−0.08pp** | 81.26% | −3.54pp | 0.62 | Null as required; ask gap = vig baseline |
| `XGAME_TT_same_side` (cross-game control) | 8,943 | 75.09% | 75.04% | **+0.05pp** | 81.19% | −6.10pp | 0.86 | Null as required; ask gap = vig baseline |
| `RT_BENCH_SS` hardest-leg benchmark | 10,128 | 87.40% | — | joint − hard hit −0.02pp | 81.52% | joint − hard mid +0.34pp (p=0.77); joint − hard ask −0.96pp (p=0.45) | — | Nesting violations 0.02%; P(easy\|hard hit)=99.98%; P(easy\|hard miss)=33.83% |
| `RT_BENCH_TT` hardest-leg benchmark | 3,264 | 85.02% | — | joint − hard hit 0.00pp | 81.52% | joint − hard mid +0.32pp (p=0.74); joint − hard ask −3.16pp (p=0.001) | — | Nesting violations 0.00%; P(easy\|hard hit)=100%; P(easy\|hard miss)=39.26% |

**Jackknife red-team (prior top candidates + new top quad):**

| Candidate | n | Δ vs indep | Δ vs ask | LOGO min Δ | LODO min Δ | LOO frac positive | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| `SS_same_team_same_side` | 10,128 | +7.24pp | +5.88pp | +7.03pp | +6.68pp | 1.00 | Robust; no holdout |
| `SS_both60` | 5,566 | +4.78pp | +9.63pp | +4.37pp | +4.32pp | 1.00 | Robust; no holdout |
| `TT_same_side` | 3,264 | +7.65pp | +3.50pp | +7.52pp | +7.40pp | 1.00 | Robust; no holdout |
| `TRI_SSS_same_team_same_side` | 13,483 | +13.56pp | +13.33pp | +12.99pp | +12.35pp | 1.00 | Robust; no holdout |
| `QUAD_SSSS_same_team_same_side` | 13,165 | +18.76pp | +20.00pp | +17.58pp | +17.06pp | 1.00 | Robust; no holdout |

Per-game standalone Δ is positive in only 3.7–18.0% of games (small per-game n makes the sign noisy), but leave-one-game-out and leave-one-date-out minima stay strongly positive for every candidate.

## Leg-level 80–95% band (Blaine priority)

| Group | n | Hit | Ask | Mid | Hit−ask | Hit−mid | Wilson lo | p(hit−ask ≠0) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All NCAAF 85–95c legs (baseline) | 10,798 | 87.47% | 90.06% | 87.50% | −2.59pp | −0.03pp | 86.83% | 8.4e-07 |
| Spread hardest leg of SS ladder | 1,514 | 84.21% | 87.02% | 84.11% | −2.80pp | +0.10pp | 82.29% | 0.0032 |
| Spread middle of SS ladder (≥3 lines) | 2,383 | 89.59% | 90.36% | 89.18% | −0.77pp | +0.42pp | 88.30% | 0.51 |
| Spread easiest leg of SS ladder | 1,543 | 91.06% | 92.77% | 90.43% | −1.71pp | +0.63pp | 89.53% | 0.021 |
| Spread no SS ladder partner | 582 | 84.54% | 89.56% | 85.51% | −5.02pp | −0.97pp | 81.37% | 0.033 |
| Total hardest leg, same side | 1,520 | 82.43% | 87.38% | 83.84% | −4.95pp | −1.41pp | 80.44% | 2.6e-08 |
| Total easiest leg, same side | 1,519 | 89.40% | 92.61% | 89.81% | −3.20pp | −0.41pp | 87.75% | 1.7e-05 |
| Total no same-side partner | 494 | 84.01% | 89.54% | 85.16% | −5.53pp | −1.15pp | 80.52% | 0.017 |
| Single-leg game (only 1 leg in extract) | 228 | 89.91% | 90.14% | 89.08% | −0.23pp | +0.84pp | 85.32% | 0.91 |
| Game has other legs | 10,570 | 87.42% | 90.06% | 87.47% | −2.64pp | −0.05pp | 86.77% | 8.4e-07 |

Contrasts (cluster-robust on hit−ask): spread hardest − easiest **−1.09pp** (p=0.35); total hardest − easiest **−1.74pp** (p=0.035); spread has SS partner − no partner **+3.46pp** (p=0.19). **Actionable read for Blaine:** among same-team same-side spread ladder legs, the **easiest (highest-ask) leg** is the safer side (91.1% hit vs 84.2% for the hardest leg), but both are priced near mid; the "hardest" leg is where misses cluster. No positive ask/mid edge exists in any cell here; do not convert this into an EDGE claim.

## Holdout score (frozen rules, scored once, reported separately)

| Source | Scope | n | Joint | Price product | Gap | Note |
|---|---|---:|---:|---:|---:|---|
| `kalshi_legs_85_95` NCAAF | rows ≥2026-12-28 | 0 | — | — | — | max date 2026-11-28 |
| `real_distinct_legs` cfb | `is_holdout=1` | 0 | — | — | — | 68 rows total, max placed 2026-12-26; 1 SS same-team same-side pair (0/1 hit vs 68.08% ask prod) |
| `real_ticket_legs_export` NCAAF | settled same-game 2-leg groups ≥2026-12-28 ET | 5 groups | 100.00% | 80.78% | +19.22pp | **1 game (HOU-ORE), 8 tickets, 9 unique markets; pseudo-replicated** |
| `real_ticket_legs_export` NCAAF | R2 `QUAD_SSSS` / SS same-team same-side | 0 | — | — | — | 0 settled spread legs in holdout |
| `real_ticket_legs_export` NCAAF | R2 `TT_same_side` (pure KXNCAAFTOTAL) | 0 | — | — | — | settled tickets are TeamTotal+Total; no two pure totals |
| `real_ticket_legs_export` NCAAF | unfinalized holdout legs | 11 legs (PSUUK/LOUAUB) | — | — | — | not settled; excluded from scoring |

**Nothing is CONFIRMED.** Every discovery-supported row is INCONCLUSIVE because NCAAF has zero official holdout rows. The export's 5/5 (+19.22pp) is one game with shared legs across tickets; it cannot confirm any rule and its direction is not evidence for the R2 candidates.

## Variant count

- **This pass:** 19 new primary variants (18 evaluable, m=18; 1 small cell n=99), 13 leg-level rows (10 groups + 3 contrasts), 7 red-team rows (5 jackknife + 2 hardest-leg benchmarks) = **39 recorded rows**. BH q≤0.10 + Bonferroni 0.05/18: 12 delta passes, 9 ask passes (8 rows pass both; 1 ask-only row `QUAD_TTTT_same_side`). Combined BH with prior 75 evaluable new rows: m=93.
- **Cumulative for lane 036 refill passes:** 70 (R1) + 16 (R1b) + 19 (R2 primary) = **105 primary variant rows**, plus 13 leg-level and 7 red-team checks in R2. **0 CONFIRMED**, 8 INCONCLUSIVE (discovery-supported, no holdout), 9 NOT CONFIRMED, 2 controls OK.

## Artifacts

- Script: `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/gb200_036_r2_refill2.py`
- Ledger: `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/ledger_new_R2_NCAAF.csv`
- Leg-level: `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/leglevel_R2_NCAAF.csv`
- Red-team: `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/redteam_R2_NCAAF.csv`
- Holdout score: `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/holdout_score_R2.csv`
- Summary: `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/summary_R2_NCAAF.json`
- Multiple-testing ledger (local): `research/freebuff_runs/00_FBQ-GB200-036-R2_ncaaf_D_corr_work/multiple_testing_ledger_R2.jsonl`
- Logs: `run.log`, `run.err`
- No raw prediction CSV/parquet dumps were created; no shared inputs were modified; all prior reports left unchanged.
