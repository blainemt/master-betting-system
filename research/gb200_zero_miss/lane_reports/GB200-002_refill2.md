# GB200-002 R2 (refill pass 2) — NBA B_nearlocks: near-locks (97–99%+)

**Date:** 2026-12-30 (PT) · **Sport:** NBA only (never pooled with other sports) · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Scope and data.** NBA distinct real Kalshi ticket legs only (`real_distinct_legs.parquet`, `sport == "nba"`): **5,475 discovery legs** (placed 2026-10-21..2026-12-27; 38 slates, 272 games) and **307 untouched holdout legs** (placed 2026-12-28: 168 legs / 4 games; 2026-12-29: 139 legs / 6 games). Holdout outcomes were not used to pick, tune or filter anything; the R2 candidates and references were frozen in `refill2_frozen_manifest.json` before the single holdout scoring pass.
- **Goal of this pass.** Refill pass 2: do not repeat prior tests. Test NEW variants and red-team the prior GB200-002 candidates, then report near-lock supply per slate. The prior pass 0 grid was **1,090** variants; this pass adds **12,951 new unique NBA leg-filter variants** (masks identical to the prior 1,090 were detected by MD5 and excluded — 3,131 duplicate masks skipped). **Cumulative lane variant grid = 14,041 variants.**
- **Multiplicity.** Of the 12,951 new variants, **0 pass BH q=0.10 for edge > price**, **0 pass Bonferroni**, and **0 pass BH q=0.10 for hit > 0.97**. Combined with the prior 1,090 variants: **0 pass BH q=0.10**. No multiple-testing-certified edge over price in this pass.
- **New frozen candidates.** **436** new variants passed the pre-set discovery screen (all are nested 100%/near-100% subsets of high-price/model-confirmed legs; 40 were frozen by rank). Holdout verdicts: **CONFIRMED=2, NOT CONFIRMED=14, INCONCLUSIVE=24**. The 2 CONFIRMED rows are effectively the same rule (`n_tickets>=3 & model_p>=0.95`; the second adds a redundant `price>=0.90`). It went **80/81 (98.8%) discovery at 96.0c** and **11/11 (100%) holdout at 96.3c**, but it is **not a certified edge**: 0 BH/Bonferroni passes (discovery p_cons=0.165, holdout p_cons=0.658, combined exact p=0.120), holdout n=11 legs came from only **3 tickets** (9 legs from one Dec 28 cross-category ticket), discovery fold 2 was **3/4 (75%)** with n=4, and `n_tickets` is a ticket-reuse count whose availability at placement time is not established.
- **Prior candidates red-teamed — no upgrade.** `price_band[0.98,0.99)` / exact `price==0.98` is still **89/89 discovery + 9/9 holdout = 98/98 (100%) at 98.0c**; it survives dropping the top date (42/42) and top game (83/83), and is 17/17, 2/2, 70/70 across folds. Holdout n=9 is below the n>=10 confirmation threshold and exact binomial p vs 98c is 0.138, so the verdict stays **INCONCLUSIVE** (best observed near-lock pocket, not a certified edge). `cal_p>=0.97` is still discovery-only (2 dates, 0 holdout rows) → **INCONCLUSIVE**. `model_p>=0.98` is 38/38 discovery + 5/5 holdout (holdout: 1 date, 1 ticket; p=0.32) → **INCONCLUSIVE**. `prot=True & price>=0.97` fell to **87.5% (n=16)** on holdout → **NOT CONFIRMED**. `price>=0.97` overall went **96.5% discovery → 91.7% holdout** at 97.9c; `price>=0.99` went **95.5% → 83.3%** at 99c — the price overstates the 97c and 99c bands, not understates them.
- **Price tick pattern.** Exact 0.98 and 0.99 ticks diverged: 0.98 = 98/98 (100%), 0.99 = 69/73 (94.5% combined). Nominal Fisher p = 0.032 combined (discovery 0.077, holdout 0.400) — this is a red-team diagnostic, not a multiplicity-controlled finding (0.98 was a prior candidate; p is unadjusted).
- **Does price already reflect near-locks?** Mostly yes, and for 97c/99c it overstates: 0.98 tick edge +2.0pp (p=0.138), `model_p>=0.98` edge +2.6pp (p=0.32), new rule edge +2.8pp (p=0.12). None is BH-significant. At 0.98 the market is roughly fair; at 0.97 and 0.99 the market is too high.
- **Domain shift in holdout (red flag).** All 24 holdout legs >=0.97 include **8 high-price game-line legs** (`alt_spread` 5, `team_total` 3) that are essentially absent in discovery (only 1 team_total at 0.97). Those 8 went 8/8 in holdout while holdout high-price **props went 14/16 (87.5%)** (vs 245/254 = 96.5% in discovery). This makes the holdout price-band result unstable and is another reason not to call near-locks confirmed.
- **Near-lock supply per slate.** Discovery averages **6.71 legs >=0.97 per slate** (255 legs / 38 slates; 21 of 38 slates have >=1), **2.34 legs at exact 0.98 per slate** (89 legs), **1.82 >=0.99 per slate** (69 legs); `cal_p>=0.97` exists on only 2 slates; `model_p>=0.98` averages 1.0/slate. Holdout slates: Dec 28 has 22 legs >=0.97 (7 at 0.98, 6 >=0.99, 5 model_p>=0.98); Dec 29 has 2 legs >=0.97 (both 0.98). Full table below.

## Data and method

- **Sport:** `sport == "nba"` only. No pooling with NFL/NHL/NCAAB/NCAAF.
- **Holdout:** placed on/after 2026-12-28. Used once on the frozen R2 manifest (55 new rules) and for red-team diagnostics of prior frozen rules; never used to choose or tune a rule.
- **Time folds:** same chronological 3-fold split as pass 0 (Fold 1 = 23 slates / 1,685 legs; Fold 2 = 9 slates / 1,639 legs; Fold 3 = 6 slates / 2,151 legs).
- **New variant families (not in the prior 54-atom single/pair grid):** price-tick and fine-band atoms (`price==0.98`, `==0.99`, `>=0.975`, `>=0.985`, bands `[0.95,0.96)`, `[0.96,0.97)`, `[0.96,0.98)`, `[0.96,0.99)`, `[0.97,0.99)`, `[0.975,0.985)`, `[0.98,1.0]`); `mtype2` detail (alt_spread, moneyline, prop_pra/stl/blk/2d/reb/ast/3pt/pts, prop_other, game_lines); refined situation thresholds (base_l5_min 30/32/<=24/<=22, base_start_rate_l10 0.9/0.99/==0, base_dnp_l5==0/>=1, base_n 15/25, abs_spread 3/5/<5/<3, rest_days 3/<=1/2, n_tickets 2/3/5/==1, lead_h 2/6/<0/[0,1), period=period, model_p 0.96/0.99/notna, model−price 0.05/0.10/<0, cal_p 0.99/notna, cal−model >=0.03); new×all pairs; focused triples (`price-focus & situational & situational`). Every non-empty new mask is logged with MD5 dedup against the prior 1,090 masks.
- **Statistics:** same as pass 0 — Wilson 95% interval, cluster-robust one-sided t test on edge for game and slate date, exact binomial edge test vs mean price, conservative p = max(game-cluster, date-cluster, binomial); BH q=0.10 and Bonferroni 0.10/m; hit>0.97 binomial family with its own BH q=0.10. Red-team adds ticket-cluster diagnostics and leave-one-date/game-out checks (diagnostics only, not new filter variants).
- **Pre-holdout candidate screen (fixed before scoring):** discovery n>=20, hit>=0.97, Wilson lower>=0.93, >=2 folds with n>=5, min fold hit>=0.93, edge>0 in >=2 folds. Of 436 passing nested variants, top 40 frozen by min-fold-hit, then n, then hit.
- **Holdout verdict rule (fixed):** CONFIRMED requires holdout n>=10, hit>=0.97 and edge>=-0.01; NOT CONFIRMED if holdout n>=10 with hit<0.97, or n=5–9 with hit<0.90/edge<-0.02; otherwise INCONCLUSIVE. Verdicts are mechanical; multiplicity and red-team caveats are reported separately.
- **Rejected data:** no synthetic-ask (`translated_main_fair`) ROI/EDGE claims; `fs_parlay_legs` real-vig NBA max fair is 0.949 and `kalshi_legs_85_95` max ask is 0.95, so neither can test 97–99c near-locks. No maker/ROI claims are made in this lane.

## New frozen candidate filters (NBA)

Table columns: sport, rule, discovery n / hit / price, fold stability (fold n/hit), holdout n / hit / price, verdict. All 40 frozen candidates are listed; they are nested subsets, not independent findings.

| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NBA | `n_tickets>=3 & model_p>=0.95` | 81 | 0.988 | 0.960 | F1 5/1.00; F2 4/0.75; F3 72/1.00 | 11 | 1.000 | 0.963 | CONFIRMED |
| NBA | `price>=0.90 & model_p>=0.95 & n_tickets>=3` | 80 | 0.988 | 0.962 | F1 5/1.00; F2 4/0.75; F3 71/1.00 | 11 | 1.000 | 0.963 | CONFIRMED |
| NBA | `price>=0.975 & model_p>=0.90 & base_dnp_l5==0` | 132 | 1.000 | 0.985 | F1 10/1.00; F2 1/1.00; F3 121/1.00 | 12 | 0.917 | 0.985 | NOT CONFIRMED |
| NBA | `price>=0.975 & live=False & base_n>=15` | 122 | 1.000 | 0.984 | F1 5/1.00; F2 2/1.00; F3 115/1.00 | 12 | 0.917 | 0.985 | NOT CONFIRMED |
| NBA | `price>=0.95 & base_l5_min>=30 & lead_h>=2` | 118 | 1.000 | 0.962 | F1 58/1.00; F2 1/1.00; F3 59/1.00 | 22 | 0.864 | 0.969 | NOT CONFIRMED |
| NBA | `n_tickets==1 & model_p>=0.96` | 112 | 1.000 | 0.969 | F1 18/1.00; F2 4/1.00; F3 90/1.00 | 1 | 1.000 | 0.910 | INCONCLUSIVE |
| NBA | `price>=0.97 & lead_h[0,2] & base_n>=15` | 112 | 1.000 | 0.980 | F1 5/1.00; F2 6/1.00; F3 101/1.00 | 0 | — | — | INCONCLUSIVE |
| NBA | `model_p>=0.96 & price>=0.97` | 111 | 1.000 | 0.982 | F1 8/1.00; F2 0; F3 103/1.00 | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price>=0.97 & mtype=props & model_p>=0.96` | 110 | 1.000 | 0.982 | F1 7/1.00; F2 0; F3 103/1.00 | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price>=0.975 & live=False & b2b=False` | 110 | 1.000 | 0.984 | F1 13/1.00; F2 2/1.00; F3 95/1.00 | 8 | 1.000 | 0.984 | INCONCLUSIVE |
| NBA | `price>=0.97 & base_n>=15 & model_p>=0.96` | 108 | 1.000 | 0.982 | F1 7/1.00; F2 0; F3 101/1.00 | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price>=0.95 & side=no & base_l5_min>=28` | 107 | 1.000 | 0.967 | F1 43/1.00; F2 13/1.00; F3 51/1.00 | 0 | — | — | INCONCLUSIVE |
| NBA | `price>=0.97 & base_dnp_l5==0 & model_p>=0.96` | 105 | 1.000 | 0.982 | F1 7/1.00; F2 0; F3 98/1.00 | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price>=0.975 & base_dnp_l5==0 & abs_spread>=3` | 105 | 1.000 | 0.984 | F1 16/1.00; F2 2/1.00; F3 87/1.00 | 13 | 0.923 | 0.985 | NOT CONFIRMED |
| NBA | `price>=0.975 & model_p>=0.95 & base_dnp_l5==0` | 104 | 1.000 | 0.985 | F1 7/1.00; F2 0; F3 97/1.00 | 5 | 1.000 | 0.986 | INCONCLUSIVE |
| NBA | `price>=0.975 & live=False & abs_spread>=3` | 100 | 1.000 | 0.984 | F1 12/1.00; F2 2/1.00; F3 86/1.00 | 14 | 0.929 | 0.984 | NOT CONFIRMED |
| NBA | `price>=0.97 & home_away=away & model_p>=0.90` | 97 | 1.000 | 0.981 | F1 9/1.00; F2 0; F3 88/1.00 | 5 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & home_away=away & abs_spread>=3` | 95 | 1.000 | 0.978 | F1 31/1.00; F2 2/1.00; F3 62/1.00 | 11 | 0.909 | 0.976 | NOT CONFIRMED |
| NBA | `price>=0.95 & n_tickets==1 & model_p>=0.96` | 92 | 1.000 | 0.978 | F1 5/1.00; F2 0; F3 87/1.00 | 0 | — | — | INCONCLUSIVE |
| NBA | `price>=0.97 & b2b=False & model_p>=0.96` | 91 | 1.000 | 0.983 | F1 8/1.00; F2 0; F3 83/1.00 | 3 | 1.000 | 0.987 | INCONCLUSIVE |
| NBA | `price>=0.975 & lead_h>=1 & base_n>=15` | 91 | 1.000 | 0.984 | F1 5/1.00; F2 0; F3 86/1.00 | 12 | 0.917 | 0.985 | NOT CONFIRMED |
| NBA | `price>=0.96 & side=yes & n_tickets>=3` | 89 | 1.000 | 0.973 | F1 9/1.00; F2 0; F3 80/1.00 | 25 | 0.920 | 0.974 | NOT CONFIRMED |
| NBA | `price>=0.95 & side=no & base_l5_min>=30` | 88 | 1.000 | 0.967 | F1 34/1.00; F2 11/1.00; F3 43/1.00 | 0 | — | — | INCONCLUSIVE |
| NBA | `price>=0.97 & live=False & abs_spread>=7` | 87 | 1.000 | 0.978 | F1 32/1.00; F2 4/1.00; F3 51/1.00 | 11 | 0.909 | 0.977 | NOT CONFIRMED |
| NBA | `price>=0.975 & base_n>=15 & n_tickets==1` | 86 | 1.000 | 0.985 | F1 8/1.00; F2 2/1.00; F3 76/1.00 | 1 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.95 & base_l5_min>=32 & lead_h>=2` | 85 | 1.000 | 0.964 | F1 37/1.00; F2 0; F3 48/1.00 | 17 | 0.824 | 0.969 | NOT CONFIRMED |
| NBA | `price>=0.96 & base_n>=15 & rest_days>=3` | 85 | 1.000 | 0.974 | F1 17/1.00; F2 2/1.00; F3 66/1.00 | 4 | 1.000 | 0.965 | INCONCLUSIVE |
| NBA | `price>=0.975 & b2b=False & lead_h>=1` | 85 | 1.000 | 0.984 | F1 9/1.00; F2 0; F3 76/1.00 | 8 | 1.000 | 0.984 | INCONCLUSIVE |
| NBA | `price>=0.96 & model_p>=0.90 & n_tickets>=3` | 84 | 1.000 | 0.974 | F1 5/1.00; F2 0; F3 79/1.00 | 16 | 0.938 | 0.978 | NOT CONFIRMED |
| NBA | `price>=0.96 & n_tickets==1 & model_p>=0.96` | 84 | 1.000 | 0.980 | F1 5/1.00; F2 0; F3 79/1.00 | 0 | — | — | INCONCLUSIVE |
| NBA | `price==0.98 & base_dnp_l5==0` | 82 | 1.000 | 0.980 | F1 15/1.00; F2 2/1.00; F3 65/1.00 | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price==0.98 & model_p_notna` | 82 | 1.000 | 0.980 | F1 11/1.00; F2 2/1.00; F3 69/1.00 | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.975 & live=False & rest_days==2` | 82 | 1.000 | 0.984 | F1 10/1.00; F2 2/1.00; F3 70/1.00 | 7 | 1.000 | 0.984 | INCONCLUSIVE |
| NBA | `price>=0.975 & b2b=False & n_tickets==1` | 82 | 1.000 | 0.985 | F1 16/1.00; F2 2/1.00; F3 64/1.00 | 1 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.96 & base_start_rate_l10>=0.8 & n_tickets>=3` | 81 | 1.000 | 0.973 | F1 9/1.00; F2 0; F3 72/1.00 | 18 | 0.889 | 0.975 | NOT CONFIRMED |
| NBA | `price>=0.96 & side=no & base_l5_min>=28` | 80 | 1.000 | 0.973 | F1 29/1.00; F2 5/1.00; F3 46/1.00 | 0 | — | — | INCONCLUSIVE |
| NBA | `price>=0.97 & abs_spread>=3 & model_p>=0.96` | 80 | 1.000 | 0.982 | F1 6/1.00; F2 0; F3 74/1.00 | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price_band[0.95,0.97) & base_l5_min>=30 & lead_h>=2` | 80 | 1.000 | 0.954 | F1 42/1.00; F2 1/1.00; F3 37/1.00 | 11 | 0.909 | 0.955 | NOT CONFIRMED |
| NBA | `price==0.98 & base_n>=15` | 79 | 1.000 | 0.980 | F1 10/1.00; F2 2/1.00; F3 67/1.00 | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.96 & base_start_rate_l10==1 & n_tickets>=3` | 79 | 1.000 | 0.973 | F1 8/1.00; F2 0; F3 71/1.00 | 17 | 0.882 | 0.975 | NOT CONFIRMED |

Verdict counts: CONFIRMED=2, NOT CONFIRMED=14, INCONCLUSIVE=24. The two CONFIRMED rules share the same holdout legs and differ by one discovery 0.81c leg; treat them as one finding.

### Red-team on the 2 CONFIRMED rules

- `n_tickets>=3 & model_p>=0.95`: discovery **80/81 = 98.8%** at 96.0c (edge +2.7pp; Wilson lower 0.933; fold 1 5/5, fold 2 **3/4 = 75%**, fold 3 72/72; 40 games, 7 dates, 20 tickets; top date Dec 23 = 33%, top game 6%; drop-top-date 54 legs 98.1%; drop-top-game 76 legs 98.7%; p_edge_date=0.051, p_edge_binom=0.165, p_edge_cons=0.165). Holdout **11/11 = 100%** at 96.3c (edge +3.7pp; Wilson lower 0.741; 2 dates, 6 games, **3 tickets**; top ticket = 9/11 = 81.8%; p_edge_date=0.024 but p_edge_binom=0.658, q_bh_holdout=1.0). Combined 91/92 = 98.9%, price 96.1c, edge +2.84pp, exact p=0.120.
- One discovery miss: 2026-12-12 MINPHX `KXNBAAST-26DEC12MINPHX-MINADOSUNMU13-8`, side=no, price 0.92, model_p=0.961, n_tickets=3, hit=0.
- Holdout legs: 9 of 11 are from one Dec 28 cross-category ticket `KXMVECROSSCATEGORY-S202657N55OC5NTYGON3F-D3ZOS3ZG6` (reused protected prop rebounds/assists); the other 2 are Dec 29 single legs. Ticket-level correlation makes the effective sample much smaller than n=11.
- **80–95c slice (Blaine priority):** 22 discovery legs below 0.95 (21/22 = 95.5%; prices 0.81–0.94) and 4 holdout legs below 0.95 (4/4 = 100%; 0.93–0.94). Directionally interesting for the 80–95% band, but the same caveats apply and `n_tickets` is not a clearly deployable pregame feature.
- **Provenance caveat:** `n_tickets` is the number of tickets in the source extract that contain the leg. It is not self-evidently known at placement time and may embed later tickets / same-slate ticket construction. Treat it as an exposure/reuse flag, not a certified pregame situational filter, unless computed from currently open tickets at entry.

## Red-team of prior GB200-002 candidates (20 discovery-selected)

| Sport | Rule | Disc n | Disc hit | Disc price | Folds (n/hit) | Top date share | Drop-top-date edge | Hold n | Hold hit | Hold price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| NBA | `price>=0.95 & base_l5_min>=28` | 329 | 0.973 | 0.965 | F1 143/0.95; F2 15/1.00; F3 171/0.99 | 21% | 0.003 | 26 | 0.885 | 0.967 | NOT CONFIRMED |
| NBA | `price>=0.95 & model_p>=0.90` | 298 | 0.973 | 0.971 | F1 39/0.95; F2 7/1.00; F3 252/0.98 | 50% | -0.001 | 25 | 0.960 | 0.970 | NOT CONFIRMED |
| NBA | `price>=0.95 & lead_h[0,2]` | 221 | 0.973 | 0.969 | F1 64/0.94; F2 18/1.00; F3 139/0.99 | 45% | -0.004 | 1 | 1.000 | 0.970 | INCONCLUSIVE |
| NBA | `price_band[0.95,0.97) & base_start_rate_l10>=0.8` | 213 | 0.977 | 0.954 | F1 109/0.98; F2 12/1.00; F3 92/0.97 | 18% | 0.017 | 13 | 0.923 | 0.955 | NOT CONFIRMED |
| NBA | `price_band[0.95,0.97) & base_start_rate_l10==1` | 201 | 0.975 | 0.954 | F1 102/0.98; F2 10/1.00; F3 89/0.97 | 18% | 0.015 | 12 | 0.917 | 0.955 | NOT CONFIRMED |
| NBA | `price>=0.95 & mtype=prop_reb` | 201 | 0.970 | 0.965 | F1 86/0.97; F2 6/1.00; F3 109/0.97 | 17% | 0.001 | 18 | 0.944 | 0.969 | NOT CONFIRMED |
| NBA | `price_band[0.95,0.97) & prot=False` | 200 | 0.970 | 0.954 | F1 133/0.97; F2 18/1.00; F3 49/0.96 | 23% | 0.020 | 4 | 1.000 | 0.955 | INCONCLUSIVE |
| NBA | `price_band[0.95,0.97) & side=yes` | 178 | 0.972 | 0.954 | F1 86/0.98; F2 5/1.00; F3 87/0.97 | 16% | 0.013 | 19 | 0.947 | 0.955 | NOT CONFIRMED |
| NBA | `price_band[0.95,0.97) & base_l5_min>=28` | 176 | 0.977 | 0.954 | F1 90/0.98; F2 10/1.00; F3 76/0.97 | 16% | 0.019 | 14 | 0.929 | 0.954 | NOT CONFIRMED |
| NBA | `price_band[0.95,0.97) & home_away=home` | 145 | 0.979 | 0.954 | F1 69/0.97; F2 8/1.00; F3 68/0.99 | 16% | 0.029 | 8 | 1.000 | 0.954 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99)` | 89 | 1.000 | 0.980 | F1 17/1.00; F2 2/1.00; F3 70/1.00 | 53% | 0.020 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & live=False` | 80 | 1.000 | 0.980 | F1 11/1.00; F2 2/1.00; F3 67/1.00 | 59% | 0.020 | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & model_p>=0.90` | 77 | 1.000 | 0.980 | F1 7/1.00; F2 1/1.00; F3 69/1.00 | 61% | 0.020 | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & b2b=False` | 73 | 1.000 | 0.980 | F1 16/1.00; F2 2/1.00; F3 55/1.00 | 51% | 0.020 | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & base_start_rate_l10>=0.8` | 67 | 1.000 | 0.980 | F1 15/1.00; F2 1/1.00; F3 51/1.00 | 48% | 0.020 | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & base_start_rate_l10<0.8` | 63 | 1.000 | 0.981 | F1 11/1.00; F2 2/1.00; F3 50/1.00 | 67% | 0.021 | 3 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & base_start_rate_l10==1` | 63 | 1.000 | 0.980 | F1 15/1.00; F2 1/1.00; F3 47/1.00 | 44% | 0.020 | 5 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & lead_h>=1` | 58 | 1.000 | 0.980 | F1 6/1.00; F2 0/—; F3 52/1.00 | 62% | 0.020 | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & model_p>=0.95` | 57 | 1.000 | 0.980 | F1 5/1.00; F2 0/—; F3 52/1.00 | 70% | 0.020 | 2 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & prot=False` | 56 | 1.000 | 0.980 | F1 15/1.00; F2 2/1.00; F3 39/1.00 | 61% | 0.020 | 2 | 1.000 | 0.980 | INCONCLUSIVE |

Key red-team findings on prior candidates:
- **0.98 tick / band:** `price_band[0.98,0.99)` = 89/89 discovery (11 dates, 45 games, 24 tickets; top date Dec 23 = 53% but drop-top-date = 42/42, drop-top-game = 83/83; folds 17/17, 2/2, 70/70), holdout 9/9 (2 dates, 6 games, 4 tickets; top ticket 6/9). Combined 98/98 at 98.0c, exact p=0.138, Wilson lower 0.963. High-price holdout 0.98 legs are 7 props + 1 alt_spread + 1 team_total. Verdict stays INCONCLUSIVE (holdout n=9 < 10; no BH significance).
- **0.99 tick:** discovery 64/67 = 95.5% at 99c (fold 1 6/9, fold 3 60/60); holdout 5/6 = 83.3%; combined 69/73 = 94.5%; misses are 3 disc prop_ast and 1 holdout prop_ast (all side=yes). Price 99c overstates; NOT CONFIRMED.
- **`model_p>=0.98`:** 38/38 discovery at 97.3c (10 dates, 23 games, 18 tickets; Dec 23 = 63%; folds 5/5, 1/1, 32/32), holdout 5/5 at 98.2c (1 date, 3 games, 1 ticket). p_edge_binom=0.348 disc, 0.913 hold; INCONCLUSIVE (hit 100% but price already 97–98c, tiny/clustered holdout).
- **`cal_p>=0.97`:** 113/114 discovery (99.1%) at 98.0c, but **only 2 discovery dates (96.5% on Dec 23) and 0 holdout rows** (Dec 28 cal_p missing; Dec 29 cal_p present but all <0.97). Not replicated across folds (folds 1/2 have 0 rows); INCONCLUSIVE.
- **`prot=True & price>=0.97`:** discovery 81/81 but fold 1 n=2, fold 2 n=0, fold 3 n=79; holdout 14/16 = 87.5%. NOT CONFIRMED (time-concentrated).
- **`price>=0.97`:** discovery 246/255 = 96.5% vs 97.9c; holdout 22/24 = 91.7% vs 97.9c; NOT CONFIRMED. Dropping Dec 23 changes discovery to 130/137 = 94.9%.
- **`price>=0.95 & base_l5_min>=28` (prior candidate):** discovery 320/329 = 97.3% at 96.5c; holdout 23/26 = 88.5% at 96.7c → NOT CONFIRMED. Prior 95–97c situational candidates fell in the holdout (88–95%).

## New reference rules (frozen, not candidates)

| Sport | Rule | Disc n | Disc hit | Disc price | Hold n | Hold hit | Hold price | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|
| NBA | `price==0.98` | 89 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price==0.99` | 67 | 0.955 | 0.990 | 6 | 0.833 | 0.990 | NOT CONFIRMED |
| NBA | `price>=0.975` | 158 | 0.981 | 0.984 | 15 | 0.933 | 0.984 | NOT CONFIRMED |
| NBA | `price>=0.985` | 69 | 0.957 | 0.990 | 6 | 0.833 | 0.990 | NOT CONFIRMED |
| NBA | `price_band[0.975,0.985)` | 89 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & model_p>=0.99` | 5 | 1.000 | 0.986 | 1 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & base_dnp_l5==0` | 241 | 0.967 | 0.979 | 16 | 0.875 | 0.982 | NOT CONFIRMED |
| NBA | `price>=0.97 & base_l5_min>=30` | 128 | 0.961 | 0.979 | 11 | 0.818 | 0.983 | NOT CONFIRMED |
| NBA | `price>=0.97 & base_start_rate_l10>=0.9` | 183 | 0.951 | 0.979 | 13 | 0.846 | 0.982 | NOT CONFIRMED |
| NBA | `price>=0.97 & n_tickets>=2` | 99 | 0.970 | 0.979 | 22 | 0.909 | 0.979 | NOT CONFIRMED |
| NBA | `price>=0.97 & mtype2=prop_other` | 5 | 1.000 | 0.982 | 0 | — | — | INCONCLUSIVE |
| NBA | `price>=0.97 & lead_h>=2` | 86 | 0.977 | 0.978 | 22 | 0.909 | 0.979 | NOT CONFIRMED |
| NBA | `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)` | 116 | 0.991 | 0.982 | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price>=0.98 & (model_p>=0.95 | cal_p>=0.95)` | 119 | 0.992 | 0.985 | 5 | 1.000 | 0.986 | INCONCLUSIVE |
| NBA | `price>=0.97 & (base_l5_min>=28 | model_p>=0.98)` | 177 | 0.972 | 0.979 | 13 | 0.846 | 0.982 | NOT CONFIRMED |

The OR-composite reference `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)` is 115/116 = 99.1% discovery at 98.2c but only 4/4 holdout (1 date, 1 ticket) → INCONCLUSIVE; the composite is dominated by `cal_p` coverage on 2 discovery dates.

## Price-tick calibration (NBA, discovery vs holdout)

| Split | Cell | n | Hits | Hit | Price | Edge | Wilson lower |
|---|---|---:|---:|---:|---:|---:|---:|
| discovery | `price==0.90` | 389 | 350 | 0.900 | 0.900 | -0.000 | 0.866 |
| discovery | `price==0.93` | 383 | 352 | 0.919 | 0.930 | -0.011 | 0.887 |
| discovery | `price==0.94` | 379 | 355 | 0.937 | 0.940 | -0.003 | 0.908 |
| discovery | `price==0.95` | 159 | 155 | 0.975 | 0.950 | 0.025 | 0.937 |
| discovery | `price==0.96` | 121 | 116 | 0.959 | 0.960 | -0.001 | 0.907 |
| discovery | `price==0.97` | 97 | 91 | 0.938 | 0.970 | -0.032 | 0.872 |
| discovery | `price==0.98` | 89 | 89 | 1.000 | 0.980 | 0.020 | 0.959 |
| discovery | `price==0.99` | 67 | 64 | 0.955 | 0.990 | -0.035 | 0.876 |
| discovery | `price>=0.95` | 535 | 517 | 0.966 | 0.966 | 0.000 | 0.947 |
| discovery | `price>=0.97` | 255 | 246 | 0.965 | 0.979 | -0.014 | 0.934 |
| discovery | `price>=0.98` | 158 | 155 | 0.981 | 0.984 | -0.003 | 0.946 |
| discovery | `price>=0.99` | 69 | 66 | 0.957 | 0.990 | -0.034 | 0.880 |
| holdout | `price==0.90` | 36 | 35 | 0.972 | 0.900 | 0.072 | 0.858 |
| holdout | `price==0.93` | 20 | 19 | 0.950 | 0.930 | 0.020 | 0.764 |
| holdout | `price==0.94` | 31 | 30 | 0.968 | 0.940 | 0.028 | 0.838 |
| holdout | `price==0.95` | 10 | 9 | 0.900 | 0.950 | -0.050 | 0.596 |
| holdout | `price==0.96` | 11 | 11 | 1.000 | 0.960 | 0.040 | 0.741 |
| holdout | `price==0.97` | 9 | 8 | 0.889 | 0.970 | -0.081 | 0.565 |
| holdout | `price==0.98` | 9 | 9 | 1.000 | 0.980 | 0.020 | 0.701 |
| holdout | `price==0.99` | 6 | 5 | 0.833 | 0.990 | -0.157 | 0.436 |
| holdout | `price>=0.95` | 45 | 42 | 0.933 | 0.968 | -0.034 | 0.821 |
| holdout | `price>=0.97` | 24 | 22 | 0.917 | 0.979 | -0.062 | 0.742 |
| holdout | `price>=0.98` | 15 | 14 | 0.933 | 0.984 | -0.051 | 0.702 |
| holdout | `price>=0.99` | 6 | 5 | 0.833 | 0.990 | -0.157 | 0.436 |

`model_p` calibration within price>=0.90 (discovery: 3622 rows with model_p, 2831 with cal_p; holdout: 220 model_p, 92 cal_p) shows model_p is roughly calibrated at the top, not a hidden 99% oracle: see `refill2_redteam.json` `model_calibration`.

## Near-lock legs per slate (NBA)

Counts are distinct NBA legs in `real_distinct_legs.parquet` per ET slate date (`placed_date` as stored). `model_confirmed` = `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)`. `new_rule` = `n_tickets>=3 & model_p>=0.95`.

| Slate date | Split | Legs | Games | Tickets | >=0.95 | >=0.97 | =0.98 | >=0.99 | model_p>=.98 | cal_p>=.97 | model_confirmed | new_rule n/hit |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-21 | discovery | 84 | 6 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-10-28 | discovery | 87 | 9 | 3 | 14 | 9 | 5 | 1 | 0 | 0 | 0 | 0/0 |
| 2026-10-29 | discovery | 61 | 3 | 8 | 4 | 2 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-10-30 | discovery | 38 | 9 | 5 | 2 | 1 | 0 | 1 | 0 | 0 | 0 | 0/0 |
| 2026-10-31 | discovery | 58 | 7 | 5 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-01 | discovery | 6 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-02 | discovery | 147 | 12 | 10 | 24 | 8 | 1 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-03 | discovery | 30 | 9 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-04 | discovery | 55 | 14 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1/1 |
| 2026-11-05 | discovery | 6 | 2 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-10 | discovery | 26 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-11 | discovery | 85 | 10 | 6 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-13 | discovery | 155 | 9 | 5 | 27 | 4 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-14 | discovery | 45 | 4 | 1 | 15 | 4 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-15 | discovery | 192 | 9 | 10 | 63 | 17 | 1 | 1 | 0 | 0 | 0 | 0/0 |
| 2026-11-20 | discovery | 76 | 9 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-21 | discovery | 41 | 4 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-11-22 | discovery | 86 | 6 | 3 | 7 | 3 | 0 | 0 | 1 | 0 | 0 | 0/0 |
| 2026-11-27 | discovery | 83 | 11 | 5 | 2 | 2 | 2 | 0 | 1 | 0 | 0 | 0/0 |
| 2026-11-28 | discovery | 26 | 8 | 6 | 2 | 1 | 0 | 0 | 1 | 0 | 1 | 0/0 |
| 2026-11-29 | discovery | 218 | 10 | 9 | 33 | 18 | 6 | 6 | 1 | 0 | 1 | 4/4 |
| 2026-11-30 | discovery | 44 | 3 | 2 | 5 | 3 | 2 | 0 | 1 | 0 | 1 | 0/0 |
| 2026-12-01 | discovery | 36 | 7 | 6 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-02 | discovery | 260 | 10 | 18 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-03 | discovery | 123 | 3 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-08 | discovery | 54 | 2 | 5 | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-10 | discovery | 284 | 13 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-11 | discovery | 41 | 1 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-12 | discovery | 210 | 8 | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 4/3 |
| 2026-12-16 | discovery | 366 | 13 | 15 | 8 | 5 | 2 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-17 | discovery | 38 | 3 | 11 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-18 | discovery | 263 | 12 | 6 | 11 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-21 | discovery | 458 | 10 | 26 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-22 | discovery | 192 | 16 | 11 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| 2026-12-23 | discovery | 633 | 15 | 16 | 152 | 118 | 47 | 40 | 24 | 110 | 108 | 27/27 |
| 2026-12-25 | discovery | 169 | 4 | 20 | 20 | 8 | 6 | 0 | 3 | 4 | 0 | 7/7 |
| 2026-12-26 | discovery | 310 | 17 | 25 | 48 | 28 | 9 | 13 | 1 | 0 | 1 | 19/19 |
| 2026-12-27 | discovery | 389 | 12 | 26 | 51 | 20 | 8 | 7 | 4 | 0 | 4 | 19/19 |
| 2026-12-28 | holdout | 168 | 4 | 20 | 36 | 22 | 7 | 6 | 5 | 0 | 4 | 9/9 |
| 2026-12-29 | holdout | 139 | 6 | 17 | 9 | 2 | 2 | 0 | 0 | 0 | 0 | 2/2 |

- Discovery per slate: mean legs 144.1; `>=0.97` mean 6.71, median 1.0, sum 255 on 21/38 slates; `=0.98` mean 2.34; `>=0.99` mean 1.82; `model_p>=0.98` mean 1.00; `cal_p>=0.97` mean 3.00 on 2 slates.
- Holdout per slate: Dec 28 = 168 legs/4 games/20 tickets: 22 `>=0.97`, 7 `=0.98`, 6 `>=0.99`, 5 `model_p>=0.98`, 0 `cal_p>=0.97`, 4 `model_confirmed`; Dec 29 = 139 legs/6 games: 2 `>=0.97`, 2 `=0.98`, rest 0.

## Multiple-testing ledger and variant count

- **Prior pass 0 grid:** 1,090 unique NBA variants.
- **R2 new variants:** **12,951** unique non-empty masks (12,951 evaluated; 3,131 exact masks already in prior grid were skipped; 9,226 have discovery n>=20). Every variant is in `refill2_discovery_ledger.jsonl` with p-values, BH q, fold stats.
- **Cumulative lane grid:** **14,041** variants (1,090 prior + 12,951 new). BH q=0.10 edge>0 passes: **0** new, **0** combined; Bonferroni: **0**; BH q=0.10 hit>0.97: **0**.
- **R2 discovery screen:** 436 variants passed; top 40 frozen. **Holdout scoring:** 55 frozen rules (40 candidates + 15 references) scored once; holdout BH q=0.10 edge>0 passes: **0** of 55; Bonferroni: 0 of 55.
- **Red-team diagnostics:** prior 36 frozen rules re-computed with concentration/LOO/ticket diagnostics; not counted as new filter variants.
- **Files:** `research/freebuff_runs/gb200_002_nba_nearlocks_refill2/` — `refill2_discovery_ledger.jsonl`, `refill2_discovery_summary.json`, `refill2_frozen_manifest.json`, `refill2_eval_holdout.json`, `refill2_redteam.json`, `refill2_per_slate_nearlocks.csv/.json`, scripts `refill2_scan.py`, `refill2_holdout_eval.py`, `refill2_redteam.py`, `make_report.py`. No large prediction dumps created (none kept).

## Verdict and practical takeaway

- **CONFIRMED near-lock filter: none that is certified.** Mechanically, `n_tickets>=3 & model_p>=0.95` met the pre-set holdout rule (80/81 discovery, 11/11 holdout), but it fails BH/Bonferroni (0 passes), its holdout 11 legs are 3 tickets (9 from one ticket), discovery fold 2 was 3/4, and `n_tickets` is a reuse attribute not proven available at placement. Treat it as a lead to track, not a bulletproof lock or a certified edge.
- **Does price already reflect 97–99%+?** The 0.98 tick is the best observed near-lock pocket: 98/98 (100%) across discovery + holdout at 98.0c, robust to top-date/top-game removal, but the edge over 98c is only +2pp (p=0.138). 0.97 and 0.99 ticks underperform their price on holdout (88.9% and 83.3%). The market is approximately fair at 98c and too high at 97c/99c.
- **For the 4:30 AM ladder (80%+ legs):** this lane found no deployable certified rule; the adjacent 80–95c slice of the new candidate (21/22 discovery, 4/4 holdout) is small and depends on `n_tickets`. The safest measured statement: current near-lock supply is ~6.7 legs >=0.97 per NBA slate in discovery (2.3 at exact 0.98), with 22 such legs on Dec 28 and 2 on Dec 29; do not label any 97–99c leg a lock without forward confirmation, and prefer the 0.98 tick pocket if forced to rank.
