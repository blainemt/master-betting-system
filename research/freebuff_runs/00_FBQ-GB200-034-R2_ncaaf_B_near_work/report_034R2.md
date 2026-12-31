# GB200-034-R2 — NCAAF B_nearlocks (Refill Pass 2)

**Lane:** GB-200 zero-miss, NCAAF B_nearlocks. **Date:** 2026-12-30 (PT). **Scope:** NCAAF only; no sport pooling. **Mode:** research only; read-only inputs; no bets, no orders, no git changes.

## Summary

- **What exists near 97–99%+ in the 2026 Kalshi NCAAF extract:** **zero quotes ask >= 0.97** on every one of the 58 slates (2026-08-27..11-28). Ask >= 0.94 appears on 56 slates (mean 33.3 legs/slate), ask == 0.95 on 43 slates (914 legs, mean 15.8/slate, max 148). So any 97%+ near-lock claim in this extract must come from a fitted hit-rate rule, not from the quoted price alone.
- **Closest new near-lock candidate (discovery):** `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7 & line<=14` hit **116/116 = 100.0%** at price 0.950 (edge **+5.00pp**), n=116, 3/3 folds +5.00pp, p_cons 0.00261, Kalshi BH q=0.0698 (passes BH 0.10), Bonferroni p=0.698 (fails). **No 2026 holdout rows exist -> INCONCLUSIVE (no holdout), not CONFIRMED.** Without the `line<=14` cut: 161 legs, 159 hits (98.76%), edge +3.76pp, q=0.184 -> NOT CONFIRMED.
- **Best new 80–95% band signal (discovery):** `ask 0.85–0.92 & Spread & team_pos=first & famlegs>=10` hit **438/460 = 95.22%** vs mean ask 88.59% (edge **+6.62pp**), 3/3 folds (+4.22 / +9.64 / +6.64pp), p_cons 1.91e-4, Kalshi BH q=0.0171 (pass), Bonferroni p=0.0512 (narrowly fails), global Bonferroni p=0.0629 (fails). Red-team: 24 dates / 123 games, drop-top-date edge +7.34pp, LODO min +6.06pp, LOGO min +6.55pp, one-leg-per-game 118/123 (95.94%), all-legs-hit games 91.87%. **INCONCLUSIVE (no holdout), not CONFIRMED.**
- **R1 top candidate red-teamed (no new holdout evidence):** `ask==0.95 & famlegs>=10` (all Spread side=no), n=103, 102 hits (99.03%), price 0.95, edge +4.03pp; folds 3/3 positive (+5.00 / +2.37 / +5.00pp); red-team 20 dates / 78 games, single miss 2026-10-30 KENTSAC SAC side no, LODO min +3.78pp, LOGO min +4.00pp, one-leg-per-game 77/78 (98.72%, binom p=0.093). R1 conservative p_cons 0.0326, BH q_cons 0.0849, Bonferroni p=1.0 (fail). **NOT CONFIRMED** (Bonferroni fail + no 2026 holdout).
- **New historical temporal confirmation (book odds only, 2023–2024, NOT executable 2026 Kalshi):** `closing consensus fair>=0.90 & favourite ranked` (AP rank at game week) hit **123/123 = 100%**, mean fair 0.9403, edge **+5.97pp**; 2023 76/76 (fair 0.941) and 2024 47/47 (fair 0.939), p_cons 4.99e-4, BH q=0.0246, Bonferroni p=0.0270 (passes both within family) -> **CONFIRMED (temporal 2023–2024 book odds only)**. Broader `fair>=0.90 & all` hit 97.24% overall but 2023 was 96.3% (<97) -> **NOT CONFIRMED**. `fair>=0.92 & all` (290 legs, 97.59% hit, 94.69% fair, +2.89pp) and `fair>=0.95 & |spread|>=17` (115/115, +3.49pp) pass BH but fail Bonferroni -> **CONFIRMED temporal by BH only, edge small**.
- **Price reflection:** at ask 0.95, Spread alone across all sides hit ~94.1% (not near-lock); the edge appears only when the favourite's team code is listed first in the game code and the team has many quoted family legs (>=7/10) plus line<=14. At ask 0.85–0.92, there is a **real negative signal**: `Total & line below family max` hit **84.23%** vs ask 88.37% (**-4.14pp**, n=2517, q=1.3e-4, 3/3 folds negative, Bonferroni pass) -> avoid; `Spread & famlegs<7 & line<=14` hit 82.54% vs 88.57% (**-6.03pp**, n=613, one fold positive -> NOT CONFIRMED as a rule but a warning flag).
- **Holdout:** 0 Kalshi NCAAF rows on/after 2026-12-28 (extract ends 2026-11-28; real ticket legs end 2026-12-26). Supplemental export holdout is the same 2026-12-29 HOU-ORE game already reported in R1: 9 distinct settled legs, 9/9 hit, mean fill_mean 0.8748, max 0.95; 5 further legs on 2026-12-30 are unfinalized; raw settled 13/13 hit, mean fill 0.8823. **One game cannot confirm any rule -> holdout verdict INCONCLUSIVE.**
- **Variant count:** **329 new variants** in R2 (268 Kalshi + 54 historical + 7 export). Across 034 passes: 436+4 (first pass), 349+29 (R1), 329 (R2) = **1,147 tracked NCAAF variants**.

## Candidate filters

Discovery = Kalshi 85–95 extract for the 2026 season, or ESPN closing consensus 2023–2024 for historical rows, or real ticket export for fill rows. Fold stability for Kalshi = edge sign across the three date-ordered folds; for historical = 2023 and 2024 seasons. Verdict vocabulary: **CONFIRMED** = replicates in both temporal folds and statistically survives multiplicity within family; **NOT CONFIRMED** = fails multiplicity/fold or misses the 97% hit target; **INCONCLUSIVE** = discovery signal present but no independent holdout (all Kalshi rows) or holdout is too small (export).

| Sport | Universe / rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | p_cons / q_BH(cons) | Verdict |
|---|---|---|---|---|---|---|
| NCAAF | Kalshi 85–95, prior R1 red-team: `ask==0.95 & famlegs>=10` (Spread side=no) | 103 / 99.03% / 0.950 | F1 +5.00pp n45; F2 +2.37pp n38; F3 +5.00pp n20 (3/3 +); LODO min +3.78; LOGO min +4.00; 1/game 77/78 | 0 / — / — | 0.0326 / 0.0849 (R1; Bonf 1.0 fail) | **NOT CONFIRMED** (Bonf fail; no holdout) |
| NCAAF | Kalshi 85–95: `ask 0.85–0.92 & Spread & team_pos=first & famlegs>=10` | 460 / 95.22% (438) / 0.886 | +4.22pp n198; +9.64pp n157; +6.64pp n105 (3/3 +); LODO min +6.06; LOGO min +6.55; 1/game 118/123 | 0 / — / — | 1.91e-4 / 0.0171 (Bonf 0.051 near pass) | **INCONCLUSIVE** (no holdout; narrowly misses Bonf) |
| NCAAF | Kalshi 85–95: `ask 0.85–0.92 & Spread & side=no & team_pos=first & famlegs>=10` | 455 / 95.16% (433) / 0.886 | +4.11pp n196; +9.64pp n157; +6.40pp n102 (3/3 +) | 0 / — / — | 2.93e-4 / 0.0197 | **INCONCLUSIVE** (no holdout) |
| NCAAF | Kalshi 85–95: `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7 & line<=14` | 116 / 100.0% (116) / 0.950 | +5.00pp n33; +5.00pp n49; +5.00pp n34 (3/3 +) | 0 / — / — | 0.00261 / 0.0698 (Bonf 0.698 fail) | **INCONCLUSIVE** (no holdout) |
| NCAAF | Kalshi 85–95: `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7` | 161 / 98.76% (159) / 0.950 | +2.67pp n43; +3.67pp n75; +5.00pp n43 (3/3 +) | 0 / — / — | 0.0117 / 0.184 | **NOT CONFIRMED** (fails BH) |
| NCAAF | Kalshi 85–95: `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=10` | 56 / 100.0% (56) / 0.950 | 3/3 positive (all +5.00pp) | 0 / — / — | 0.0566 / 0.3998 | **NOT CONFIRMED** (conservative p > 0.05; small n) |
| NCAAF | Kalshi 85–95 AVOID: `ask 0.85–0.92 & Total & line below family max` | 2517 / 84.23% (2120) / 0.884 | -3.40pp n939; -6.15pp n814; -2.92pp n764 (3/3 -) | 0 / — / — | 4.93e-7 / 1.3e-4 (Bonf pass) | **INCONCLUSIVE** (strong negative/avoid; no holdout) |
| NCAAF | Kalshi 85–95 AVOID: `ask 0.85–0.92 & Spread & famlegs<7 & line<=14` | 613 / 82.54% (506) / 0.886 | -11.39pp n250; -4.33pp n224; +0.88pp n139 (2/3) | 0 / — / — | 0.00130 / 0.0597 | **NOT CONFIRMED** (fold sign fails; no holdout) |
| NCAAF | ESPN closing 2023–24: `fair>=0.90 & favourite ranked` | 123 / 100.0% (123) / 0.9403 | 2023: 76/76 fair 0.941; 2024: 47/47 fair 0.939 (+5.87 / +6.14pp) | 47 / 100% / 0.939 (2024 temporal) | 4.99e-4 / 0.0246 (Bonf 0.027 pass) | **CONFIRMED (temporal book odds only; not 2026 Kalshi)** |
| NCAAF | ESPN closing 2023–24: `fair>=0.92 & favourite ranked` | 98 / 100.0% (98) / 0.9483 | 2023: 64/64; 2024: 34/34 (+5.27 / +5.00pp) | 34 / 100% / 0.950 | 0.00541 / 0.0584 (Bonf 0.292 fail) | **CONFIRMED (temporal, BH only)** |
| NCAAF | ESPN closing 2023–24: `fair>=0.92 & all` | 290 / 97.59% (283) / 0.9469 | 2023: 177n 97.2%; 2024: 113n 98.2% (+2.61 / +3.34pp) | 113 / 98.23% / 0.9489 | 0.01235 / 0.0922 (Bonf 0.667 fail) | **CONFIRMED (temporal, BH only; edge +2.89pp)** |
| NCAAF | ESPN closing 2023–24: `fair>=0.95 & |spread|>=17` | 115 / 100.0% (115) / 0.9651 | 2023: 67/67; 2024: 48/48 (+3.64 / +3.27pp) | 48 / 100% / 0.967 | 0.0168 / 0.0922 (Bonf 0.906 fail) | **CONFIRMED (temporal, BH only)** |
| NCAAF | ESPN closing 2023–24: `fair>=0.90 & all` | 398 / 97.24% (387) / 0.9367 | 2023: 243n **96.3%** (<97); 2024: 155n 98.7% (+2.73 / +4.89pp) | 155 / 98.71% / 0.938 | 9.12e-4 / 0.0246 (Bonf 0.049 pass) | **NOT CONFIRMED** (2023 misses 97% hit target) |
| NCAAF | ESPN closing 2023–24 (prior R1 ref): `fair>=0.95` | 117 / 100.0% (117) / 0.9652 | 2023: 67/67; 2024: 50/50 | 50 / 100% / 0.967 | prior ref (p_exact 0.0157) | **CONFIRMED (temporal 2024 hit only; edge not sig.)** |
| NCAAF | ESPN closing 2023–24 (prior R1 ref): `fair>=0.97` | 41 / 100.0% (41) / 0.9742 | 2023: 17/17; 2024: 24/24 | 24 / 100% / 0.975 | prior ref (p_exact 0.343) | **INCONCLUSIVE** (small n; not sig.) |
| NCAAF | Real ticket export: `fill_mean>=0.94` | 6 / 100.0% (6) / 0.940 | pre-holdout dates 11-03, 11-28 | 0 / — / — | 0.690 / 0.841 | **NOT CONFIRMED** (small n) |
| NCAAF | Real ticket export: `fill_mean>=0.93` | 10 / 90.0% (9) / 0.936 | pre-holdout dates | 0 / — / — | 0.718 / 0.841 | **INCONCLUSIVE** (descriptive; edge -3.6pp) |
| NCAAF | Real ticket export: `Total family & fill_mean>=0.90` | 23 / 91.30% (21) / 0.921 | pre-holdout dates 11-03..12-26 | 3 / 100% / 0.921 (1 game HOU-ORE, 2026-12-29) | 0.882 / 0.882 | **INCONCLUSIVE** (edge -0.8pp; holdout 1 game, same rows as R1) |

Notes: `team_pos=first` = the team's ticker token appears first in the Kalshi game code (normally the away team; columns show team code first/second). `famlegs` = number of quote rows in the extract for the same date+game+stat_family (all quote times), so live decision-time counts need a quote-time filter. `line<=14` is a new R2 cut; it is a refinement on top of `famlegs>=7`, and with 116/116 it can overfit, hence the stricter verdict. All Kalshi rows have no 2026 holdout rows, so no Kalshi rule can be CONFIRMED this pass; the label `INCONCLUSIVE_NO_HOLDOUT` in the ledger is reported as **INCONCLUSIVE** here.

## Near-lock counts per slate

### 2026 Kalshi NCAAF extract (58 slates, 2026-08-27..2026-11-28; 10,816 legs, 1,306 games)

| Count basis | Total legs | Mean / slate | Active slates | Mean / active slate | Median / slate | Max / slate |
|---|---:|---:|---:|---:|---:|---:|
| Quotes ask >= 0.97 | 0 | 0.00 | 0 | — | 0 | 0 |
| Quotes ask == 0.95 | 914 | 15.76 | 43 | 21.26 | 2 | 148 |
| R1 candidate `eq95 & famlegs>=10` | 103 | 1.78 | 20 | 5.15 | 0 | 21 |
| R2 `eq95 & Spread & side=no & team_pos=first & famlegs>=7` | 161 | 2.78 | 26 | 6.19 | 0 | 27 |
| R2 stricter `... & line<=14` | 116 | 2.00 | 22 | 5.27 | 0 | 20 |
| R2 `eq95 & Spread & side=no & team_pos=first & famlegs>=10` | 56 | 0.97 | 13 | 4.31 | 0 | 10 |
| R2 80–92 band `ask<=0.92 & Spread & team_pos=first & famlegs>=10` | 460 | 7.93 | 24 | 19.17 | 0 | 94 |

**How many 97%+ near-lock legs exist per slate (Kalshi, 2026):** **0 quoted** at ask >= 0.97. Fitted near-lock rules give about **2.0 per slate on average over all 58 slates** (5.3 on the 22 active slates, max 20) for the strict `eq95 & line<=14 & famlegs>=7 & team-first` rule, and **2.8 per slate** (6.2 active, max 27) for the looser `famlegs>=7` rule that hit 98.76%. The broader 80–92 band adds **7.9 per slate** on average (19.2 active, max 94) at ~95.2% hit.

Top slates (legs; hits in parentheses where relevant):

| Slate | ask==0.95 | R1 eq95 & famlegs>=10 | R2 eq95 famlegs>=7 | R2 eq95 famlegs>=7 & line<=14 | R2 80–92 band |
|---|---:|---:|---:|---:|---:|
| 2026-10-17 | 91 | 21 (21) | 16 (16) | 11 (11) | 94 (87) |
| 2026-10-24 | 118 | 12 (12) | 27 (26) | 20 (20) | 41 (41) |
| 2026-10-03 | 80 | 7 (7) | 11 (10) | 8 (8) | 49 (49) |
| 2026-11-21 | 148 | 9 (9) | 17 (17) | 13 (13) | 49 (47) |
| 2026-10-10 | 66 | 15 (15) | 11 (11) | 10 (10) | 44 (37) |
| 2026-10-31 | 92 | 10 (10) | 18 (18) | 13 (13) | 40 (40) |
| 2026-11-07 | 101 | 8 (8) | 22 (22) | 10 (10) | 31 (31) |
| 2026-11-14 | 90 | 3 (3) | 13 (13) | 10 (10) | 23 (20) |

Per-slate full counts are in `per_slate_kalshi_NCAAF_R2.csv`.

### Historical closing consensus (NCAAF 2023–2024, 2,542 completed games)

| Rule | Games | Active slates | Mean / active slate | Median / active | Max / slate | Hit / fair |
|---|---:|---:|---:|---:|---:|---:|
| `fav_prob >= 0.90 & favourite ranked` | 123 (2023: 76, 2024: 47) | 47 | 2.62 | 2 | 12 | 100.0% / 0.940 |
| Prior ref `fav_prob >= 0.95` | 117 (2023: 67, 2024: 50) | 39 | 3.00 | 2 | 15 | 100.0% / 0.965 |
| Prior ref `fav_prob >= 0.97` | 41 (2023: 17, 2024: 24) | 19 | 2.16 | 1 | 12 | 100.0% / 0.974 |

Historical market max fair is 0.9761, so true 97–99% book-odds near-locks are scarce: ~2.2 per active slate at fair>=0.97 (41 total over two seasons), and ~3.0 per active slate at fair>=0.95.

### Real ticket export supplemental (NCAAF; 19 slates, 404 distinct ticker+side legs, 379 settled)

| Rule / quantity | Count | Slates |
|---|---:|---|
| `fill_mean >= 0.90` (settled distinct) | 31 (hit 83.9% vs price 91.7%) | 4 pre-holdout dates (11-03, 11-05, 11-28, 12-26) |
| `fill_mean >= 0.94` | 6 (6/6 hit) | 2 pre-holdout slates (11-03: 5; 11-28: 1) |
| `model_prob >= 0.95` | 6 distinct unsettled/settled across late dates | 12-29 (3, settled hit), 12-30 (3, unfinalized) |
| Holdout settled distinct (2026-12-29 HOU-ORE) | 9 (9/9 hit) | 1 game |
| Holdout unfinalized distinct (2026-12-30) | 5 | 1 slate |

## Red-team of earlier candidates

- **R1 top KEEP (`ask==0.95 & famlegs>=10`)**: 103 legs, 102 hits (99.03%), ask 0.95, edge +4.03pp. It is **not** a single-game artifact: 20 dates, 78 games, top-date share 20.4% (2026-10-17), drop-top-date edge +3.78pp, leave-one-date-out min +3.78pp, leave-one-game-out min +4.00pp. One-leg-per-game 77/78 (98.72%, binom p=0.093). But only one miss and no independent holdout: R1 conservative p=0.0326 passed BH (q 0.0849) but failed Bonferroni (p_bonf=1.0), and R2 finds no 2026 holdout rows. **Verdict stays NOT CONFIRMED.**
- **New R2 near-lock refinements**: adding `side=no`, `team_pos=first`, `famlegs>=7`, and `line<=14` reaches 116/116, 22 dates / 93 games, top-date share 17.2%, drop-top-date +5.00pp, LODO min +5.00pp, LOGO min +5.00pp, one-leg-per-game 93/93. Still p_cons 0.0026, BH q=0.0698, Bonferroni 0.698 fail; no holdout -> **INCONCLUSIVE**. `famlegs>=10 & line<=14` is 46/46, but n=46 and conservative p=0.0566 -> **NOT CONFIRMED** by the pre-set gate.
- **Near-lock threshold test**: `ask==0.95 & Spread` alone is 94.13% hit (465/494) — below the 97% target, confirming that the quoted price alone does not encode a near-lock; the situation features (team-first, family leg count, line<=14) do the work. `ask 0.85–0.92 & Spread & famlegs<7 & line<=14` is a warning: 82.5% hit vs 88.6% ask (-6.0pp).
- **Market structure red flag**: `ask 0.85–0.92 & Total & line below family max` is the strongest new statistical signal (n=2517, hit 84.23%, edge -4.14pp, 3/3 folds negative, q=1.3e-4, Bonferroni pass), i.e., the market is overpricing those totals. It is an **avoid** rule, not a near-lock; no holdout rows -> **INCONCLUSIVE** for confirmation but operationally useful as a negative filter.

## Holdout (rows placed/dated on or after 2026-12-28)

- **Kalshi 85–95 NCAAF:** max date 2026-11-28 -> **0 holdout rows**. All Kalshi candidate holdout cells are empty.
- **real_distinct_legs (cfb):** max placed_date 2026-12-26 -> **0 holdout rows**.
- **Supplemental real ticket export:** 2026-12-29 HOU-ORE is the only settled holdout game: 14 distinct holdout legs total, 9 settled (all hit, mean fill_mean 0.8748, max fill 0.95), 5 unfinalized on 2026-12-30; raw settled 13/13 hit, mean fill 0.8823. This is the **same game/rows already reported in R1**, not fresh evidence.
- Frozen-rule scoring (once, at end): `Total family & fill_mean>=0.90` on holdout gave 3/3 hit at mean fill 0.9211 (1 game) -> **INCONCLUSIVE**. No rule is CONFIRMED on holdout this pass.

## Multiple testing and variant ledger

- **New R2 variants: 329** = 268 Kalshi + 54 historical + 7 export.
  - Kalshi: 268 tested after 116 small-n skipped and 176 duplicates of prior 034/R1 masks; within-family BH(cons) pass 12, Bonferroni pass 2 (both AVOID cells), discovery gate pass 9 (5 KEEP).
  - Historical: 54 tested after 18 small-n and 2 prior duplicates skipped; BH pass 14, Bonferroni pass 2, discovery pass 14; verdicts: 10 CONFIRMED_TEMPORAL, 6 INCONCLUSIVE_SMALL, 38 NOT_CONFIRMED.
  - Export: 7 tested after 5 small-n skipped; 0 BH pass, 4 INCONCLUSIVE_DESCRIPTIVE, 3 NOT_CONFIRMED_SMALL_N.
- **Global across all 329 new variants:** BH q<=0.10 pass 16, Bonferroni pass 2 (both AVOID cells). No KEEP candidate passes global Bonferroni; the top Kalshi KEEP `le92 & Spread & team_pos=first & famlegs>=10` has global Bonferroni p=0.0629 and within-Kalshi Bonferroni p=0.0512, i.e., very close but not passing the stricter bar. Historical `fair>=0.90 & favourite ranked` passes global BH (q=0.033) but global Bonferroni is 0.164 (fails); within historical family it passes both (0.027).
- **Prior variant counts:** 033 = 336; 033-R1 = 804; 034 first pass = 436 Kalshi + 4 historical; 034-R1 = 349 Kalshi + 29 real-leg variants. **Combined 034 tracked variants through R2 = 1,147.**

## Method and guardrails

- Inputs were read-only: `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`, `real_distinct_legs.parquet`, `research/claude_handoff/real_ticket_legs_export.csv`, `data/lake/sport=ncaaf/table=closing_lines_espn/season={2023,2024}/part.parquet` and `table=schedule/season={2023,2024}/part.parquet`. No DBs touched; no bets/orders; no git commit/push.
- Kalshi universe: NCAAF rows in the 85–95 extract; 10,816 legs, 58 slates, 1,306 games; ask range 0.85–0.95 (0 rows >=0.97). `famlegs` and `team_pos` built from ticker tokens (first/second team token in game code; totals have `team_pos=na` and are not in Spread cells). Raw quote rows are clustered by date/game; conservative p is `max(p_cluster, p_binom_vs_ask)`; BH q<=0.10 and Bonferroni α=0.05 reported separately within family and globally.
- Historical universe: ESPN closing consensus 2023–2024, 2,542 completed games (2023: 1,458; 2024: 1,084); fair probability = consensus no-vig favourite probability; hit = favourite won. Ranked favourite uses AP poll rank at game week (in-season, not leakage). 2023 and 2024 are temporal validation folds; both must hit >=97% for CONFIRMED_TEMPORAL.
- Export universe: ET slate dates converted from UTC timestamps with `America/New_York` (never raw UTC slicing; fallback ticker date for 32 missing timestamps); 598 raw NCAAF rows -> 404 distinct ticker+side legs, 379 settled, 108 with fill_mean, 86 with model_prob, 0 conflicts.
- Holdout untouched during discovery: frozen manifest written before holdout scoring (`frozen_manifest_R2.json`); holdout scored once at the end.
- Disk hygiene: only compact ledgers/CSVs, summary JSONs, and scripts were written; no raw prediction dumps remain. Existing git-tracked lane reports were not touched (new filename `00_FBQ-GB200-034-R2_ncaaf_B_near.md`).

## Practical read-out for the 4:30 AM ladder

1. **Do not treat 0.97+ as available in Kalshi NCAAF:** there are zero ask>=0.97 quotes in the 26-week extract. Available quotes top out at 0.95; near-lock status must be earned by the situation filter.
2. **Strictest near-lock list (discovery only, no holdout):** `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7 & line<=14` -> 116/116 hit in discovery, ~2 legs/slate on average (max 20), 5.3 per active slate. Treat as **INCONCLUSIVE** until live holdout accumulates; use as a shortlist, not a confirmed edge.
3. **80–95% band list (best new signal):** `ask 0.85–0.92 & Spread & team_pos=first & famlegs>=10` -> 95.2% hit vs 88.6% ask (+6.6pp), 3/3 folds, LODO/LOGO robust, ~7.9 legs/slate (max 94), **INCONCLUSIVE** pending holdout; narrowly misses Bonferroni.
4. **Avoid list (operationally usable):** `ask 0.85–0.92 & Total & line below family max` (-4.1pp, n=2517, Bonferroni pass) and `Spread & famlegs<7 & line<=14` (-6.0pp) are the two clearest overpriced clusters in the extract.
5. **Historical book-odds reference (not 2026 Kalshi):** ranked favourite with closing fair>=0.90 is the only rule that replicates across 2023 (76/76) and 2024 (47/47) and passes within-family Bonferroni (p=0.027); it is a prior/context signal, not evidence that 2026 Kalshi asks are mispriced. `fair>=0.95 & |spread|>=17` and `fair>=0.92 & all` replicate by BH only.
6. **Holdout status:** no new settled NCAAF holdout data beyond the single 2026-12-29 HOU-ORE game already used in R1; nothing can be marked CONFIRMED on holdout from R2.

## Files

Work dir: `research/freebuff_runs/00_FBQ-GB200-034-R2_ncaaf_B_near_work/`

- `gb200_034_r2_ncaaf_nearlocks.py`, `run.log`
- `candidate_filters_R2.csv`, `summary_034R2.json`, `frozen_manifest_R2.json`, `holdout_summary_R2.json`
- `ledger_kalshi_new_R2.csv` (268), `ledger_historical_new_R2.csv` (54), `ledger_export_R2.csv` (7), `variant_ledger_034R2.csv` (329, with global BH/Bonf)
- `redteam_034R2.csv`, `redteam_diagnostics_R2.csv`, `redteam_r1_candidate_miss_rows.csv`, `redteam_r2_candidate_miss_rows.csv`
- `reference_segments_R2.csv`, `reference_historical_R2.csv`
- `per_slate_kalshi_NCAAF_R2.csv`, `per_slate_historical_R2.csv`, `per_slate_export_NCAAF_R2.csv`
- `holdout_supplemental_R2.csv`, `report_034R2.md` (copy of this report)
