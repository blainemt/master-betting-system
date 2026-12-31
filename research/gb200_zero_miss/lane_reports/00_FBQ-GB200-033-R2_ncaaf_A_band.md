# GB200-033-R2 refill 2 — A_band_situations: NCAAF (80–95% price band)

**Lane:** A_band_situations (NCAAF only) · **Refill pass:** 2 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Prior state:** `GB200-033.md` tested 336 Kalshi variants; `00_FBQ-GB200-033-R1_ncaaf_A_band.md` (refill 1) tested 804 new variants and red-teamed the prior top cells. This refill tests **1,842 NEW unique variants** (1,804 grid cells + 8 named hypotheses + 30 red-team controls; 3,536 small cells skipped, 131 duplicate masks removed). **Total considered: 2,982 variants** (336 + 804 + 1,842).
- **Data / holdout:** NCAAF Kalshi 85–95c pregame universe `kalshi_legs_85_95.csv.gz` — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**. **0 official holdout rows (≥ 2026-12-28)** in either `kalshi_legs_85_95` or `real_distinct_legs` cfb. Supplemental `real_ticket_legs_export.csv` has **24 NCAAF rows ≥ 2026-12-28 ET, only 13 settled (one game, HOU-ORE, 2026-12-29 ET), 13/13 hit, mean fill 0.882**; 11 rows on 2026-12-30 ET are unfinalized. **CONFIRMED = 0.**
- **Overall band baseline (unchanged):** hit **87.41%** vs ask **90.06%** (**−2.65pp vs ask**), vs mid **87.44%** (**−0.03pp vs mid**). The hit−ask gap remains mostly bid-ask spread cost, not probability error.
- **New R2 pass count:** of 1,842 new variants, **426 pass BH q≤0.10 within the new family**, **446 pass BH combined with the 1,140 prior variants**, **56 pass Bonferroni α=0.05/1,842**, **837 are fold-stable**, and **56 pass full discovery (BH new + BH combined + Bonferroni + folds)**: **1 KEEP + 55 AVOID**. All 56 are **INCONCLUSIVE (no holdout)**; the remaining 1,786 are **NOT CONFIRMED**. Only **1 KEEP** clears discovery; 235 other KEEP variants fail at least one gate.
- **Strongest new KEEP (INCONCLUSIVE — no holdout):** `Spread + leg line ≤7 + side=no + 60m quote + width≤1c` — **n=298, hit 97.99% vs ask 89.35% (+8.64pp; +9.14pp vs mid)**, 3/3 folds (F1 +9.23, F2 +6.60, F3 +10.40pp), 29 dates, 105 games, **101/105 zero-miss games**, LODO min **+8.42pp**, leave-one-game-out min **+8.57pp**, p=1.08e-8, q_BH_new=1.53e-6, q_BH_combined=1.00e-6, Bonferroni pass. One leg per game (highest ask): n=105, hit 98.10%, ask 90.48%, +7.62pp. It is a real discovery filter, but it has **no NCAAF holdout** and must not be promoted yet.
- **New R2 red-team result on the R1 KEEP:** the broad R1 cell `Spread + 60m + width≤1c` (n=1,702, +2.42pp) is concentrated in the new KEEP subset. Excluding `leg_line≤7 & side=no`, the rest is only **n=1,404, hit 90.74% vs ask 89.64% (+1.10pp; +1.60pp vs mid)**, not Bonferroni-supported. The R1 `Spread narrow 60m deep-alt (>15)` subcell (n=619, +5.33pp) has **F2 −0.70pp (2/3 folds)** and is NOT CONFIRMED. So the R1 broad KEEP was not robust on its own; the sharper R2 `leg_line≤7 + side=no` filter is the part that survives discovery multiplicity.
- **New AVOID situations (all INCONCLUSIVE — no official holdout):** distinct tickers per game **5–10** (`tickers_game=5–10`) n=3,467 hit **83.93%** vs ask 90.37% (**−6.44pp; −0.97pp vs mid**), 3/3 folds, p=9.23e-15; with 60m −7.17pp; with Total −8.22pp; with Total+side=yes −10.29pp; with side=yes −9.79pp. Deep alternate lines (`alt_dist >15` below the game-family max) are also a strong miss cluster: Total + deep-alt + side=yes + 60m n=1,182 **−6.86pp vs ask / −3.11pp vs mid**; Total + deep-alt + side=yes + width 11–25c n=368 hit **76.63%** vs ask 91.37% (**−14.74pp; −5.87pp vs mid**); `rel_width>15% + deep-alt` n=528 **−16.21pp; −5.77pp vs mid**; `side=yes + width>5c + deep-alt` n=691 **−13.32pp; −4.75pp vs mid**. All pass 3/3 folds and discovery multiplicity.
- **R1 AVOID cells red-teamed and reproduced under new controls:** `legs in game 5–10` reproduces exactly as `tickers_game 5–10` (n=3,467, −6.44pp; R1 n=3,472, −6.47pp); `Total 60m` reproduces in deep-alt+side=yes (n=1,182, −6.86pp) and in 5–10-ticker games (n=1,288, −8.61pp); `rel_width>15%` is mostly spread cost (+2.14pp vs mid), but its deep-alt subset is a real probability miss (−5.77pp vs mid); `side=yes + width>5c` is a real miss (−3.43pp vs mid) and worse in deep alt (−4.75pp vs mid).
- **R1 top KEEP `game spread 8–14 + side=no` (n=230, +5.96pp):** new controls `single-quote games` n=214 +6.59pp, `narrow≤1c` n=143 +7.10pp, both 3/3 folds, but they fail Bonferroni and have no holdout. This remains a **NOT CONFIRMED** pocket, not independent confirmation (same data).
- **Unmeasurable / thin dimensions:** NCAAF 85–95 Kalshi has no live rows, no role/minutes, no rest/b2b, and no protected flag (all game-level markets). `real_distinct_legs` cfb is n=68 total / 52 in 80–95 band, 4 dates: hit 84.62% vs price 89.67% (**−5.06pp**); `model_p` exists on only 38 rows (hit 86.84% vs price 88.50%, −1.66pp; mean model−price gap −0.58pp); `prot` is always false, `live` exists on 32 rows (all false), `rest_days`/`abs_spread` are null. No NCAAF `fs_parlay_legs` or live-state rows exist. No model-gap filter is testable at n≥100.
- **Supplemental holdout scoring (separate, one game):** frozen prior broad rule `Total` (game total) goes **8/8 hit, mean fill 0.870, +13.0pp** in the 13 settled HOU-ORE rows; all 13/13 holdout rows are side=no Total/TeamTotal and hit. This is one game, opposite direction to the broad Total AVOID, and statistically meaningless. R2 top KEEP and top AVOID are **not evaluable** from this export (no settled Spread rows; no bid/ask width or quote-time fields). No rule is CONFIRMED.

## Candidate filters

Gap = hit − mean real ask (probability points; not ROI). Mid edge is diagnostic (hit − mean mid); no synthetic-ask rows are used. Fold stability = number of 3 chronological folds (F1 2026-08-27..10-17; F2 2026-10-20..11-07; F3 2026-11-10..11-28) with n≥15 having the same sign as discovery. Official holdout n=0 for all NCAAF rows; supplemental one-game scoring is separate. “Discovery pass” means BH q≤0.10 (new and combined) + Bonferroni α=0.05/m_new + fold_ok.

| Sport | Rule (keep / avoid) | Discovery n | Discovery hit | Discovery price (ask) | Gap vs ask | Mid edge | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | **KEEP** `Spread + leg_line≤7 + side=no + 60m + width≤1c` | 298 | 97.99% | 89.35% | **+8.64pp** | +9.14pp | 3/3 (+9.23 / +6.60 / +10.40) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | **KEEP** `Spread + 60m + width≤1c + alt_dist>15` (R2 named) | 619 | 95.32% | 89.98% | +5.33pp | +5.83pp | 2/3 (F2 −0.70) | 0 / — / — | **NOT CONFIRMED** (fold fail) |
| NCAAF | **KEEP** `Spread + 60m + width≤1c` (R1, red-team) | 1,702 | 92.01% | 89.59% | +2.42pp | +2.92pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (driven by `leg_line≤7+no`; rest +1.10pp) |
| NCAAF | **KEEP** `R1 game_spread 8–14 + side=no` (R1, red-team) | 230 | 96.52% | 90.57% | +5.96pp | +7.41pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (fails Bonferroni; no holdout) |
| NCAAF | **KEEP** `R1 game_spread 8–14 + side=no + narrow≤1c` | 143 | 97.90% | 90.80% | +7.10pp | +7.60pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (fails Bonferroni) |
| NCAAF | **KEEP** `max_line_total 61–70 + side=no + 60m + 2c` | 243 | 95.47% | 90.00% | +5.48pp | +6.48pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (fails Bonferroni) |
| NCAAF | **KEEP** `ML + side=yes + 60m + single-quote game` (R1 control) | 130 | 95.38% | 90.09% | +5.29pp | +5.82pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (fails Bonferroni) |
| NCAAF | **KEEP** `R1 ML + side=yes + 60m` | 160 | 93.13% | 90.11% | +3.02pp | +3.55pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (p=0.133) |
| NCAAF | **KEEP** `R1 Total + ask 0.93–0.95 + 16–45m` | 320 | 95.63% | 93.93% | +1.70pp | +3.72pp | 2/3 | 0 / — / — | **NOT CONFIRMED** (p=0.191) |
| NCAAF | **AVOID** `tickers_game 5–10` (distinct tickers / game) | 3,467 | 83.93% | 90.37% | **−6.44pp** | −0.97pp | 3/3 (−6.17 / −7.29 / −5.69) | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | **AVOID** `tickers_game 5–10 + 60m` | 2,691 | 83.13% | 90.30% | −7.17pp | −1.49pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `tickers_game 5–10 + Total` | 1,675 | 82.15% | 90.37% | −8.22pp | −2.12pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `tickers_game 5–10 + side=yes` | 963 | 80.89% | 90.68% | −9.79pp | −4.05pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `tickers_game 5–10 + Total + side=yes` | 762 | 80.58% | 90.87% | −10.29pp | −4.32pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `Total + alt_dist>15 + side=yes + 60m` | 1,182 | 83.33% | 90.20% | −6.86pp | −3.11pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `Total + alt_dist>15 + side=yes + width 11–25c` | 368 | 76.63% | 91.37% | **−14.74pp** | **−5.87pp** | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `rel_width>15% + alt_dist>15` | 528 | 75.00% | 91.21% | **−16.21pp** | **−5.77pp** | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `side=yes + width>5c + alt_dist>15` | 691 | 77.71% | 91.03% | −13.32pp | −4.75pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass) |
| NCAAF | **AVOID** `R1 Total + 60m` (red-team) | 2,790 | 84.91% | 90.00% | −5.09pp | −1.19pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout) |
| NCAAF | **AVOID** `R1 rel_width>15%` (red-team; mostly spread cost) | 1,574 | 82.08% | 90.96% | −8.87pp | +2.14pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (ask gap mostly bid-ask cost) |
| NCAAF | **AVOID** `R1 side=yes + width>5c` (red-team) | 752 | 78.32% | 91.02% | −12.70pp | −3.43pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout) |
| NCAAF | **AVOID** `R1 legs_game 5–10` (red-team; rows version) | 3,472 | 83.90% | 90.37% | −6.47pp | −0.96pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (reproduced by distinct-ticker version) |
| NCAAF | **AVOID** `R1 ask 0.89–0.91` (red-team) | 1,868 | 85.33% | 89.50% | −4.16pp | −2.00pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout) |

## Red-team / new evidence details

- **Scale of new tests:** 1,842 new variants vs 1,140 prior; discovery pass rate 56/1,842 = 3.04%. BH combined passes 446/1,842; Bonferroni passes 56/1,842. The new KEEP is the only positive-side discovery passer; 10 other KEEP cells pass BH + folds but fail Bonferroni (all NOT CONFIRMED).
- **New feature — alternate-line distance:** `alt_dist = max line in game+market family − this leg’s line`. `alt_dist>15` covers 4,040 rows (37.3%) and is a major axis of miss risk. The top KEEP is not simply deep-alt: 41/298 top KEEP rows are not deep-alt (all 41 hit), and 257/298 are deep-alt (251/257 hit). The filter works across ask levels: 26/28 at 0.85, 27/29 at 0.86, 35/35 at 0.87, 36/38 at 0.88, and 100% at every ask 0.89–0.95.
- **New feature — distinct tickers / game:** `tickers_game 5–10` is the cleaner version of R1 `legs_game 5–10`; rows/game and distinct tickers/game differ on only 18 paired-side rows, so the R1 AVOID is robust to the deduplication critique. `tickers_game 5–10 + Total + side=yes` is the most concentrated new AVOID at n=762 (−10.29pp vs ask; −4.32pp vs mid).
- **New feature — quote coverage / off-quote:** `off_quote` (rows not at 30m or 60m; n=891) is a small, separate slice. 30m and 60m never occur in the same game (323 games have 30m, 904 have 60m; 0 overlap), so quote-time comparisons are between-game, not within-game. `quote_times_game>=2` (n=1,138/262/69 for 2/3/4 times) also marks wider/noisier quotes; `multi_quote` tends to lose vs ask but often gains vs mid (a spread-cost artifact).
- **R1 KEEP `game spread 8–14 + side=no`:** original n=230 +5.96pp; controls: single-quote n=214 +6.59pp (3/3), narrow≤1c n=143 +7.10pp (3/3), both fail Bonferroni; 60m subset n=105 +3.79pp p=0.166; **not** independent confirmation. Red-team reproduction is in `redteam_R2_NCAAF.csv`.
- **R1 KEEP `Spread narrow60`:** original n=1,702 +2.42pp; new deep-alt subset n=619 +5.33pp but F2 negative (NOT CONFIRMED); new `leg_line≤7 + side=no` subset n=298 +8.64pp (discovery pass); remainder n=1,404 +1.10pp. This is the main correction of this refill.
- **R1 KEEP `ML side=yes 60m`:** original +3.02pp p=0.133; single-quote control +5.29pp p=0.0049 (BH pass, Bonferroni fail); narrow +2.60pp p=0.223; non-Nov +2.12pp p=0.403. Still NOT CONFIRMED.
- **R1 KEEP `Total ask 0.93–0.95 + 16–45m`:** original +1.70pp p=0.191; narrow +1.75pp p=0.309; deep-alt +2.52pp p=0.115; main +2.42pp p=0.115. No confirmation.
- **Execution vs probability:** `rel_width>15%` is negative vs ask (−8.87pp) but positive vs mid (+2.14pp): most of the ask gap is crossing cost. Only its deep-alt subset is negative vs mid (−5.77pp). Likewise `width 11–25c` is often negative vs ask but slightly positive vs mid; use the mid column to separate probability misses from spread cost.

## Holdout scoring (separate, frozen rules, scored once)

- **Official extracts:** 0 NCAAF rows ≥ 2026-12-28 in `kalshi_legs_85_95.csv.gz` and 0 in `real_distinct_legs.parquet` (cfb max placed_date 2026-12-26). No official holdout scoring was possible; no rule is CONFIRMED.
- **Supplemental export:** 598 NCAAF rows; UTC timestamps converted to America/New_York ET; **24 rows ≥ 2026-12-28 ET**, of which **13 settled on 2026-12-29 ET (one game HOU-ORE)**, 13/13 hit, mean fill 0.8823; 11 rows on 2026-12-30 ET are unfinalized and not scored. All settled rows are side=no; 8 game Total and 5 TeamTotal. Frozen prior broad `Total` rule: 8/8 hit, mean fill 0.870, +13.0pp; `Total+side=no`: 8/8; `ask 0.89–0.91`: 2/2; `side=yes`: n=0. R2 top KEEP and top AVOID are not evaluable (no settled Spread rows; export lacks bid/ask width and quote-time fields). **One game cannot confirm or refute any rule; verdict INCONCLUSIVE/one-game, CONFIRMED=0.**

## Practical read-out for the 80–95% band

- **KEEP watchlist (discovery only; do not promote without holdout):** `Spread + leg line ≤7 + side=no + 60m quote + width≤1c` is the cleanest new positive filter: 97.99% hit vs 89.35% ask, 3/3 folds, LODO/LOGO robust, 101/105 games zero-miss. Use it as a research candidate to shadow-score in the next NCAAF holdout.
- **Avoid (strongest reliable miss filters):** distinct tickers/game 5–10 (especially with Total and/or side=yes), deep-alt Total + side=yes (especially at 60m and/or width 11–25c), `rel_width>15%` + deep-alt, `side=yes` + width>5c + deep-alt, and R1 `Total + 60m` / `legs 5–10` / `side=yes + width>5c`. Use them to filter out legs that miss more than price, while recognizing wide-quote cells are mostly crossing-cost avoid (check vs mid).
- **Still NOT CONFIRMED:** R1 `game spread 8–14 + side=no`, `Spread narrow60` broad, `ML side=yes 60m`, `Total high-ask 16–45m`. The first two are driven by narrower sub-pockets; the last two remain statistically weak.
- **Verdict rule:** no NCAAF filter is CONFIRMED. Official holdout rows (≥ 2026-12-28) do not exist in the NCAAF extracts; collection is required before promoting any KEEP filter.

## Variant count and artifacts

- **Prior variants:** 1,140 = 336 (`gb200_033_work`) + 804 (`00_FBQ-GB200-033-R1_work`).
- **New variants evaluated this refill:** **1,842** = 1,804 new grid cells + 8 named hypotheses + 30 red-team controls; 3,536 small grid cells (n<100) skipped; 131 duplicate masks skipped. **Total considered: 2,982.**
- **Multiplicity:** BH q=0.10 within new family (426 pass); BH combined with prior 1,140 (446 pass); Bonferroni α=0.05/1,842 (56 pass); folds 3/3 / n≥15 gate; cluster-robust z-test by date+game; LODO and leave-one-game-out diagnostics for red-team cells. Full new ledger: `research/freebuff_runs/00_FBQ-GB200-033-R2_work/ledger_new_R2_NCAAF.csv`; red-team: `redteam_R2_NCAAF.csv`; reference slices: `reference_slices_R2_NCAAF.csv`; summary: `summary_R2_NCAAF.json`; holdout: `holdout_score_R2.json` / `.csv`; frozen rules: `frozen_rules_R2.json`; compact ledger: `multiple_testing_ledger_R2.jsonl`; scripts: `gb200_033_r2_refill.py`, `score_holdout_R2.py`.
- **Guardrails / limitations:** NCAAF only; no pooling. Uses real observed Kalshi asks only (no `translated_main_fair` / synthetic-ask rows; no ROI or maker claims; no maker fill simulation needed because no ROI/EDGE claim is made). `fs_parlay_legs` has 0 NCAAF rows; live-state file has 0 NCAAF rows. Game-level markets only: no role/minutes, no rest/b2b, no protected flag, no live quotes. Single NCAAF season (2026); Kalshi 85–95c asks only (no 80–85c rows). `real_distinct_legs` cfb n=52 in band / 4 dates; not a confirmation sample. Read-only inputs; no databases, recorders, live models, :8787, credentials, git commit/push, or bets touched. Local compute was lightweight (<512 MB, single process); no intermediate prediction dumps were created.

## Verdict summary

| Verdict | New R2 variants | Notes |
|---|---:|---|
| CONFIRMED | 0 | no official holdout rows |
| INCONCLUSIVE (discovery+BH+Bonf+folds pass; no holdout) | 56 | 1 KEEP + 55 AVOID |
| NOT CONFIRMED | 1,786 | fails at least one discovery gate or fold |
| Supplemental one-game holdout | 0 confirmed | 13/13 hit, one game; no R2 rule evaluable |

**Bottom line:** NCAAF 80–95% band still has no confirmed positive filter. R2 sharpens the positive candidate to `Spread + leg_line≤7 + side=no + 60m + width≤1c` (97.99% hit vs 89.35% ask, +8.64pp, 3/3 folds, discovery pass) and confirms the strongest miss clusters are **5–10 distinct tickers per game**, **deep alternate lines with side=yes/wide quotes**, and **R1 Total 60m / wide quotes**. The one-game 2026-12-29 holdout is all hits and cannot confirm anything. Collect official NCAAF holdout rows (≥ 2026-12-28) before promotion.
