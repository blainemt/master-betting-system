# 00_FBQ-GB200-002-R3 — GB-200 zero-miss NBA B_nearlocks (refill pass 3): near-locks 97–99%+

**Lane:** B_nearlocks (NBA only, never pooled) · **Pass:** refill pass 3 · **Date:** 2026-12-30 (PT) · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Scope and data.** NBA distinct real Kalshi ticket legs only (`real_distinct_legs.parquet`, `sport == "nba"`): **5,475 discovery legs** (placed 2026-10-21..2026-12-27; 38 slates, 272 games) and **307 untouched holdout legs** (2026-12-28: 168 legs / 4 games; 2026-12-29: 139 legs / 6 games). Holdout outcomes were not used to pick, tune or filter anything; the R3 candidates and references were frozen in `r3_frozen_manifest.json` before the single holdout scoring pass.
- **Variant count.** Prior lane grid = **14,041** variants (R1 1,090 + R2 12,951). R3 adds **10,761 NEW unique NBA leg-filter variants** with masks checked by MD5 against all 14,041 prior masks (3,943 duplicate-of-prior masks skipped; 7,436 internal duplicates skipped; 8,620 have discovery n>=20). **Cumulative B-lane grid = 24,802 variants.**
- **Multiplicity result (new variants).** **0 of 10,761** pass BH q=0.10 for edge > price, **0** pass Bonferroni (0.10/m), **0** pass BH q=0.10 for hit > 0.97, and **0 of 24,802** pass BH in the combined R1+R2+R3 lane grid. No new filter has a multiplicity-certified edge over price.
- **New frozen candidates (40 discovery-selected).** Holdout verdicts: **CONFIRMED=0, NOT CONFIRMED=2, INCONCLUSIVE=38**. Across all 71 frozen rules (40 candidates + 19 new refs + 12 prior refs), holdout BH q=0.10 passes: **0**, Bonferroni passes: **0**.
- **Strongest new discovery signals did not survive.** `confirm_score>=3 & l10_minus_season>=1` went 140/140 (100%) discovery at 97.4c but only 5/5 holdout at 98.2c (2 tickets, 1 top ticket = 80%; exact p=0.913) → INCONCLUSIVE. `ticket_is_max_price & price_band[0.95,0.97)` went 81/81 discovery at 95.5c (+4.5pp, p_cons=0.024, 15 dates, 43 tickets) but only 2/2 holdout (1 date, 2 tickets) → INCONCLUSIVE. `price>=0.975 & game_hi_other>=3 & live=False` went 123/123 discovery at 98.4c but 11/12 (91.7%) holdout at 98.5c (all 12 legs from 1 ticket) → NOT CONFIRMED. `price>=0.97 & price_below_game_max & base_l5_min>=28` went 67/67 discovery but 4/5 (80%) holdout → NOT CONFIRMED.
- **New context/model features are not near-lock edges at the market level.** Whole-universe ticket context atoms have no edge: `ticket_size>=3` discovery 5,401 legs hit 0.869 vs price 0.869 (edge +0.03pp); `game_hi_other>=1` 3,418 legs hit 0.873 vs 0.881 (edge -0.72pp); `ticket_other_highprice>=1` 2,116 legs hit 0.905 vs 0.903 (edge +0.21pp). Inside the price>=0.97 slice they give no multiplicity-certified edge and underperform on holdout (`price>=0.97 & ticket_size>=3`: 24 holdout legs 91.7% at 97.9c; `price>=0.97 & game_hi_other>=1`: 24 legs 91.7%).
- **Prior candidates unchanged.** `price==0.98` / `price_band[0.98,0.99)` stays **89/89 discovery + 9/9 holdout = 98/98 (100%) at 98.0c** (holdout 9 legs from 4 tickets, top ticket 66.7%; exact p=0.138 combined) → **INCONCLUSIVE**. `price==0.99` 67/64 discovery (95.5%) → 6/5 holdout (83.3%, all 6 from 1 ticket) → **NOT CONFIRMED**. `price>=0.97` 255/246 (96.5%) → 24/22 (91.7%) at 97.9c → **NOT CONFIRMED**. `model_p>=0.98` 38/38 → 5/5 (1 ticket) → **INCONCLUSIVE**. `cal_p>=0.97` 114/113 discovery, 0 holdout → **INCONCLUSIVE**. `prot=True & price>=0.97` 81/81 discovery → 14/16 (87.5%) holdout → **NOT CONFIRMED**.
- **Mechanical CONFIRMED only (accuracy observation, not an edge).** New reference `price==0.96` scored 11/11 holdout at 96.0c (6 games, 2 tickets, top ticket 63.6%; exact p=0.638, holdout BH q=1.0); its discovery hit is 116/121 = 95.9% at 96.0c (edge −0.13pp, p=0.645), so it fails the discovery hit>=0.97 screen and is not a candidate. Prior `n_tickets>=3 & model_p>=0.95` re-scores 11/11 holdout (3 tickets; exact p=0.658) but its discovery edge p=0.165 and it fails BH; it is again mechanical-CONFIRMED only.
- **Red-team of `n_tickets` (new, decisive).** Using `real_legs_preholdout.jsonl`, **0 of 81** legs in the `n_tickets>=3 & model_p>=0.95` rule have 3+ tickets containing that leg at or before its own placement time (1 has 2, 37 have 1, 43 have 0 matched pre-holdout rows). Its `n_tickets>=3` is a future-ticket reuse artifact, not a pregame-available feature; treat the rule as non-deployable.
- **Multi-season NBA base-rate red-team (descriptive only, zero-vig).** In `fs_parlay_legs.parquet` NBA (3 seasons, 2023-24..2025-26; 99.99% of ask>=0.97 rows are `translated_main_fair`, fair==ask — **no ROI/EDGE claim**), hit by fair-ask band: 0.95 → 94.0% (n=18,564), 0.96 → 94.7% (20,890), 0.97 → 95.9% (23,655), 0.98 → 96.7% (34,297), 0.99 → 97.9% (26,528). By season for ask>=0.97: 96.4%, 97.1%, 97.0% hit vs 98.5c. No tick is 100% at scale; the 0.98 pocket's 98/98 is consistent with a small-sample fluctuation around ~96–97%.
- **Does price already reflect near-locks?** Mostly yes, and for 97c/99c it overstates. Real tick table (discovery -> holdout): 0.95 97.5% -> 90.0%, 0.96 95.9% -> 100.0% (n=11), 0.97 93.8% -> 88.9%, 0.98 100% -> 100% (n=9), 0.99 95.5% -> 83.3%. The Kalshi NBA 85–95c quote universe (13,615 quotes, 55 dates, no holdout) shows ask 0.94 -> 92.5% hit and ask 0.95 -> 92.9% hit (mid 93.9c), i.e. the market overstates the top of the 80–95% band; A_band R2 already showed most of that is bid-ask spread cost.
- **Near-lock supply per slate (NBA).** Discovery averages **6.71 legs >=0.97 per slate** (255 legs / 38 slates; 21/38 slates have >=1), **2.34 legs at exact 0.98** (89 legs), **1.82 >=0.99** (69 legs); `model_p>=0.98` averages 1.00/slate on 10 slates; `confirm_score>=3` averages 5.37/slate on 12 slates; `ticket_is_max_price & [0.95,0.97)` averages 2.13/slate on 15 slates. Holdout: Dec 28 has 22 legs >=0.97 (7 at 0.98, 6 >=0.99, 5 model_p>=0.98, 4 confirm_score>=3); Dec 29 has 2 legs >=0.97 (both 0.98, 1 confirm_score>=3).

## Data and method

- **Sport:** `sport == "nba"` only. No cross-sport pooling.
- **Holdout:** placed on/after 2026-12-28 (`is_holdout == 1`). Used once on the frozen R3 manifest (40 candidates + 19 new refs + 12 prior refs). Disclosure: this is the 3rd B-lane look at the same Dec 28–29 holdout (R1, R2, R3); candidates were frozen before this pass's single scoring.
- **Time folds:** same chronological 3-fold split as prior passes (Fold 1 = 23 slates / 1,685 legs; Fold 2 = 9 slates / 1,639 legs; Fold 3 = 6 slates / 2,151 legs).
- **New R3 variant families (none identical to prior B-lane grids):** (1) **ticket-context atoms** (`ticket_size` single/pairs, other-leg high-price count, ticket is max/min-price leg, ticket all-high, ticket yes-share, ticket has same market other side, ticket game-count / mtype2-count, other-leg max/min price, ticket size>=2/3/5/10); (2) **game/player/team context atoms** (`game_hi_other`, `game_props_hi_other`, `leg_is_game_max_price`, `price_below_game_max`, `same_player_legs`, `same_player_hi_other`, `same_team_hi_other`); (3) **model/calibration structure atoms** (fine model_p bands 0.90/0.95/0.97/0.98/0.99, cal_p bands 0.85/0.90/0.95/0.97/0.98/0.99, both-model sign agreement, model-vs-cal gap bands, composite `confirm_score>=2/3/4`, price-model confirmation pairs); (4) **new price boundaries** (0.95, 0.96, >=0.955, >=0.965); (5) **refined role/rest atoms** (l5/l10/season minute trends, l10>=28, l5>=26/34, base_n<15/>=20, start<0.5/>=0.95, rest>=4/==4, b2b×opp_b2b combos, spread<2/>=12, prop_stock); (6) all new-atom × any old/new atom pairs; (7) 8 price-focus × new context/model atom × 18 old situational atoms triples; (8) 10 curated OR composites. Every non-empty new mask is logged; MD5 dedup against the 14,041 prior R1+R2 masks.
- **Statistics:** Wilson 95% interval; cluster-robust one-sided t test on edge for game, slate date and ticket; exact binomial edge test vs mean price; conservative p = max(game-cluster, date-cluster, binomial); BH q=0.10 and Bonferroni 0.10/m; hit>0.97 binomial family with its own BH q=0.10. Holdout BH q=0.10 computed over the frozen rules.
- **Pre-holdout candidate screen (fixed before scoring):** discovery n>=20, hit>=0.97, Wilson lower>=0.93, >=2 folds with n>=5, min fold hit>=0.93, edge>0 in >=2 folds. 223 variants passed; top 40 frozen.
- **Holdout verdict rule (fixed):** CONFIRMED needs holdout n>=10, hit>=0.97 and edge>=-0.01; NOT CONFIRMED if n>=10 with hit<0.97 or edge<-0.01, or n=5–9 with hit<0.90/edge<-0.02; otherwise INCONCLUSIVE. Verdicts are mechanical; multiplicity and red-team caveats are reported separately.
- **Guardrails:** no synthetic-ask (`translated_main_fair`) ROI/EDGE claim (fs rows are descriptive only); no maker/ROI claims; no SQLite/DB files opened; no live process or port touched; no secrets printed; no git commit/push.

## New candidate filters (NBA, frozen pre-holdout)

All 40 frozen candidates, sorted by verdict then discovery n. Columns: sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict.

| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NBA | `confirm_score>=3 & l10_minus_season>=1` | 140 | 1.000 | 0.974 | F1 11/11; F2 2/2; F3 127/127 (2 folds>=5) | 5 | 1.000 | 0.982 | INCONCLUSIVE |
| NBA | `price>=0.975 & game_hi_other>=3 & live=False` | 123 | 1.000 | 0.984 | F1 6/6; F2 0; F3 117/117 (2 folds>=5) | 12 | 0.917 | 0.985 | NOT CONFIRMED |
| NBA | `confirm_score>=3 & price>=0.98` | 108 | 1.000 | 0.985 | F1 7/7; F2 0; F3 101/101 (2 folds>=5) | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `confirm_score>=3 & base_l5_min>=30` | 98 | 1.000 | 0.973 | F1 9/9; F2 2/2; F3 87/87 (2 folds>=5) | 5 | 1.000 | 0.982 | INCONCLUSIVE |
| NBA | `price>=0.975 & confirm_score>=3 & b2b=False` | 92 | 1.000 | 0.985 | F1 7/7; F2 0; F3 85/85 (2 folds>=5) | 3 | 1.000 | 0.987 | INCONCLUSIVE |
| NBA | `ticket_other_highprice>=1 & price_band[0.98,0.99)` | 88 | 1.000 | 0.980 | F1 17/17; F2 2/2; F3 69/69 (2 folds>=5) | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `ticket_mtype2_count>=2 & price_band[0.98,0.99)` | 87 | 1.000 | 0.980 | F1 15/15; F2 2/2; F3 70/70 (2 folds>=5) | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `ticket_size>=10 & price_band[0.98,0.99)` | 86 | 1.000 | 0.980 | F1 16/16; F2 2/2; F3 68/68 (2 folds>=5) | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `game_hi_other>=1 & price_band[0.98,0.99)` | 86 | 1.000 | 0.980 | F1 15/15; F2 2/2; F3 69/69 (2 folds>=5) | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `ticket_other_highprice>=2 & price_band[0.98,0.99)` | 83 | 1.000 | 0.980 | F1 13/13; F2 2/2; F3 68/68 (2 folds>=5) | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & confirm_score>=3 & base_l5_min>=28` | 82 | 1.000 | 0.981 | F1 9/9; F2 0; F3 73/73 (2 folds>=5) | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `ticket_is_max_price & price_band[0.95,0.97)` | 81 | 1.000 | 0.955 | F1 15/15; F2 12/12; F3 54/54 (3 folds>=5) | 2 | 1.000 | 0.950 | INCONCLUSIVE |
| NBA | `confirm_score>=2 & price_band[0.98,0.99)` | 80 | 1.000 | 0.980 | F1 13/13; F2 1/1; F3 66/66 (2 folds>=5) | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `same_team_hi_other>=1 & price_band[0.98,0.99)` | 79 | 1.000 | 0.980 | F1 11/11; F2 2/2; F3 66/66 (2 folds>=5) | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & confirm_score>=3 & home_away=away` | 79 | 1.000 | 0.981 | F1 6/6; F2 0; F3 73/73 (2 folds>=5) | 1 | 1.000 | 0.990 | INCONCLUSIVE |
| NBA | `price>=0.975 & confirm_score>=3 & base_start_rate_l10>=0.8` | 79 | 1.000 | 0.984 | F1 7/7; F2 0; F3 72/72 (2 folds>=5) | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_other_highprice>=1 & live=False` | 79 | 1.000 | 0.980 | F1 11/11; F2 2/2; F3 66/66 (2 folds>=5) | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_mtype2_count>=2 & live=False` | 78 | 1.000 | 0.980 | F1 9/9; F2 2/2; F3 67/67 (2 folds>=5) | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `ticket_is_max_price & confirm_score>=3` | 77 | 1.000 | 0.977 | F1 7/7; F2 2/2; F3 68/68 (2 folds>=5) | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `price>=0.96 & same_player_hi_other>=1 & b2b=False` | 77 | 1.000 | 0.974 | F1 22/22; F2 2/2; F3 53/53 (2 folds>=5) | 0 | — | — | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_size>=10 & live=False` | 77 | 1.000 | 0.980 | F1 10/10; F2 2/2; F3 65/65 (2 folds>=5) | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & game_hi_other>=1 & live=False` | 77 | 1.000 | 0.980 | F1 9/9; F2 2/2; F3 66/66 (2 folds>=5) | 8 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `game_hi_other>=3 & price_band[0.98,0.99)` | 76 | 1.000 | 0.980 | F1 7/7; F2 0; F3 69/69 (2 folds>=5) | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `base_n>=20 & price_band[0.98,0.99)` | 75 | 1.000 | 0.980 | F1 8/8; F2 2/2; F3 65/65 (2 folds>=5) | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_other_highprice>=2 & live=False` | 74 | 1.000 | 0.980 | F1 7/7; F2 2/2; F3 65/65 (2 folds>=5) | 7 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `leg_is_game_max_price & confirm_score>=3` | 73 | 1.000 | 0.982 | F1 8/8; F2 2/2; F3 63/63 (2 folds>=5) | 4 | 1.000 | 0.988 | INCONCLUSIVE |
| NBA | `same_player_legs>=2 & price_band[0.98,0.99)` | 73 | 1.000 | 0.980 | F1 13/13; F2 2/2; F3 58/58 (2 folds>=5) | 5 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.97 & ticket_yes_share<=0.5 & base_l5_min>=28` | 73 | 1.000 | 0.978 | F1 19/19; F2 5/5; F3 49/49 (3 folds>=5) | 0 | — | — | INCONCLUSIVE |
| NBA | `confirm_score>=3 & base_l5_min>=32` | 72 | 1.000 | 0.973 | F1 8/8; F2 1/1; F3 63/63 (2 folds>=5) | 4 | 1.000 | 0.983 | INCONCLUSIVE |
| NBA | `price>=0.975 & confirm_score>=3 & prot=False` | 72 | 1.000 | 0.985 | F1 7/7; F2 0; F3 65/65 (2 folds>=5) | 0 | — | — | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_other_highprice>=1 & b2b=False` | 72 | 1.000 | 0.980 | F1 16/16; F2 2/2; F3 54/54 (2 folds>=5) | 5 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & same_team_hi_other>=1 & live=False` | 72 | 1.000 | 0.980 | F1 6/6; F2 2/2; F3 64/64 (2 folds>=5) | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `leg_is_game_max_price & price_band[0.95,0.97)` | 71 | 1.000 | 0.954 | F1 38/38; F2 10/10; F3 23/23 (3 folds>=5) | 4 | 1.000 | 0.955 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_mtype2_count>=2 & b2b=False` | 71 | 1.000 | 0.980 | F1 14/14; F2 2/2; F3 55/55 (2 folds>=5) | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & confirm_score>=2 & live=False` | 71 | 1.000 | 0.980 | F1 7/7; F2 1/1; F3 63/63 (2 folds>=5) | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.96 & same_player_hi_other>=1 & base_start_rate_l10>=0.8` | 70 | 1.000 | 0.973 | F1 25/25; F2 2/2; F3 43/43 (2 folds>=5) | 4 | 0.750 | 0.975 | INCONCLUSIVE |
| NBA | `price_band[0.98,0.99) & ticket_size>=10 & b2b=False` | 70 | 1.000 | 0.980 | F1 15/15; F2 2/2; F3 53/53 (2 folds>=5) | 6 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | `price>=0.95 & same_player_hi_other>=1 & home_away=home` | 67 | 1.000 | 0.970 | F1 20/20; F2 0; F3 47/47 (2 folds>=5) | 2 | 1.000 | 0.970 | INCONCLUSIVE |
| NBA | `price>=0.97 & price_below_game_max & base_l5_min>=28` | 67 | 1.000 | 0.975 | F1 11/11; F2 1/1; F3 55/55 (2 folds>=5) | 5 | 0.800 | 0.976 | NOT CONFIRMED |
| NBA | `price_band[0.98,0.99) & ticket_other_highprice>=2 & b2b=False` | 67 | 1.000 | 0.980 | F1 12/12; F2 2/2; F3 53/53 (2 folds>=5) | 4 | 1.000 | 0.980 | INCONCLUSIVE |

Candidate verdicts: CONFIRMED=0, NOT CONFIRMED=2, INCONCLUSIVE=38. **No R3 candidate is CONFIRMED.**

## Reference rules (frozen; new + prior continuity)

| Sport | Group | Rule | Disc n | Disc hit | Disc price | Hold n | Hold hit | Hold price | Verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| NBA | new_ref | `price==0.95` | 159 | 0.975 | 0.950 | 10 | 0.900 | 0.950 | NOT CONFIRMED |
| NBA | new_ref | `price==0.96` | 121 | 0.959 | 0.960 | 11 | 1.000 | 0.960 | CONFIRMED |
| NBA | new_ref | `price>=0.955` | 376 | 0.963 | 0.973 | 35 | 0.943 | 0.973 | NOT CONFIRMED |
| NBA | new_ref | `price>=0.965` | 255 | 0.965 | 0.979 | 24 | 0.917 | 0.979 | NOT CONFIRMED |
| NBA | new_ref | `ticket_size>=3` | 5401 | 0.869 | 0.869 | 297 | 0.919 | 0.897 | NOT CONFIRMED |
| NBA | new_ref | `ticket_other_highprice>=1` | 2116 | 0.905 | 0.903 | 167 | 0.928 | 0.926 | NOT CONFIRMED |
| NBA | new_ref | `game_hi_other>=1` | 3418 | 0.873 | 0.881 | 279 | 0.932 | 0.898 | NOT CONFIRMED |
| NBA | new_ref | `both_models>=price` | 910 | 0.837 | 0.846 | 1 | 1.000 | 0.900 | INCONCLUSIVE |
| NBA | new_ref | `model_p_band[0.98,0.99)` | 31 | 1.000 | 0.972 | 4 | 1.000 | 0.983 | INCONCLUSIVE |
| NBA | new_ref | `cal_p_band[0.97,0.98)` | 34 | 0.971 | 0.971 | 0 | — | — | INCONCLUSIVE |
| NBA | new_ref | `confirm_score>=3` | 204 | 0.985 | 0.974 | 5 | 1.000 | 0.982 | INCONCLUSIVE |
| NBA | new_ref | `price>=0.97 & ticket_size>=3` | 251 | 0.964 | 0.979 | 24 | 0.917 | 0.979 | NOT CONFIRMED |
| NBA | new_ref | `price>=0.97 & ticket_other_highprice>=1` | 246 | 0.967 | 0.979 | 22 | 0.909 | 0.979 | NOT CONFIRMED |
| NBA | new_ref | `price>=0.97 & game_hi_other>=1` | 246 | 0.963 | 0.979 | 24 | 0.917 | 0.979 | NOT CONFIRMED |
| NBA | new_ref | `price>=0.97 & both_models>=price` | 16 | 1.000 | 0.978 | 0 | — | — | INCONCLUSIVE |
| NBA | new_ref | `price>=0.97 & model_p_band[0.98,0.99)` | 25 | 1.000 | 0.982 | 3 | 1.000 | 0.990 | INCONCLUSIVE |
| NBA | new_ref | `price==0.98 & ticket_size>=3` | 89 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | new_ref | `price==0.98 & game_hi_other>=1` | 86 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | new_ref | `price==0.98 & model_p_band[0.98,0.99)` | 13 | 1.000 | 0.980 | 0 | — | — | INCONCLUSIVE |
| NBA | prior_ref | `price==0.98` | 89 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | prior_ref | `price==0.99` | 67 | 0.955 | 0.990 | 6 | 0.833 | 0.990 | NOT CONFIRMED |
| NBA | prior_ref | `price>=0.975` | 158 | 0.981 | 0.984 | 15 | 0.933 | 0.984 | NOT CONFIRMED |
| NBA | prior_ref | `price>=0.985` | 69 | 0.957 | 0.990 | 6 | 0.833 | 0.990 | NOT CONFIRMED |
| NBA | prior_ref | `price_band[0.98,0.99)` | 89 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | prior_ref | `price_band[0.975,0.985)` | 89 | 1.000 | 0.980 | 9 | 1.000 | 0.980 | INCONCLUSIVE |
| NBA | prior_ref | `price>=0.97` | 255 | 0.965 | 0.979 | 24 | 0.917 | 0.979 | NOT CONFIRMED |
| NBA | prior_ref | `model_p>=0.98` | 38 | 1.000 | 0.973 | 5 | 1.000 | 0.982 | INCONCLUSIVE |
| NBA | prior_ref | `cal_p>=0.97` | 114 | 0.991 | 0.980 | 0 | — | — | INCONCLUSIVE |
| NBA | prior_ref | `prot=True & price>=0.97` | 81 | 1.000 | 0.981 | 16 | 0.875 | 0.982 | NOT CONFIRMED |
| NBA | prior_ref | `n_tickets>=3 & model_p>=0.95` | 81 | 0.988 | 0.960 | 11 | 1.000 | 0.963 | CONFIRMED |
| NBA | prior_ref | `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)` | 116 | 0.991 | 0.982 | 4 | 1.000 | 0.988 | INCONCLUSIVE |

Reference verdicts: {'INCONCLUSIVE': 15, 'NOT CONFIRMED': 14, 'CONFIRMED': 2}. `price==0.96` is mechanical CONFIRMED (11/11 holdout, 2 tickets) but discovery 95.9% < 97% and edge -0.13pp; accuracy-only, not an edge. `n_tickets>=3 & model_p>=0.95` is again mechanical CONFIRMED (see red-team: not point-in-time available).

## Red-team diagnostics (new checks this pass)

### 1. Point-in-time `n_tickets` provenance (decisive)

- `real_legs_preholdout.jsonl` (pre-holdout only, no holdout rows) matches 3,688 of 5,475 NBA discovery rows by ticker+side; `n_tickets` equals total combos in 80.7% of matched rows (mean n_tickets 2.156, mean total combos 1.393, mean point-in-time combos 0.805).
- Rule `n_tickets>=3 & model_p>=0.95` (n=81 discovery, hit 0.988): **31** have 3+ total combos, but **0** have 3+ combos at or before placement time (1 has 2, 37 has 1). Re-evaluated with point-in-time count>=3, the rule has **0 discovery legs**. This confirms `n_tickets` is a future-ticket reuse artifact, not deployable at entry.

### 2. Multi-season NBA 97–99c descriptive base rates (zero-vig, NO ROI/EDGE claim)

**Guardrail:** fs_parlay_legs NBA price_source is 99.99% translated_main_fair (fair==ask, zero-vig). These are DESCRIPTIVE hit-rate calibration rows only. NO ROI, NO EDGE claim, and not usable as a taker/maker edge per CoS-064 guardrail.

| Ask/fair band | n | Hit | Ask | Hit − Ask | Seasons |
|---|---:|---:|---:|---:|---:|
| 0.95 | 18,564 | 0.9400 | 0.9550 | -0.0150 | 3 |
| 0.96 | 20,890 | 0.9467 | 0.9651 | -0.0184 | 3 |
| 0.97 | 23,655 | 0.9586 | 0.9752 | -0.0166 | 3 |
| 0.98 | 34,297 | 0.9671 | 0.9854 | -0.0183 | 3 |
| 0.99 | 26,528 | 0.9788 | 0.9926 | -0.0139 | 3 |

Season rows for ask>=0.97: 2023-24 n=27,949 hit=0.9643 ask=0.9847 edge=-0.0204; 2024-25 n=28,933 hit=0.9708 ask=0.9848 edge=-0.0140; 2025-26 n=27,598 hit=0.9700 ask=0.9849 edge=-0.0149. By source: consensus_main n=7 hit=1.0000; translated_main_fair n=84,473 hit=0.9684.

### 3. Kalshi NBA 85–95c quote universe (descriptive, no new filter variants)

NBA-only 85-95c quote universe, 55 dates, no holdout rows. A_band R2 already reported that most overpricing vs ask is bid-ask spread cost; table is descriptive only, no new filter variants. (n=13,615, dates=55, max ask=0.95)

| Ask | n | Hit | Mean bid | Mean mid | Hit − Ask | Hit − Mid |
|---:|---:|---:|---:|---:|---:|---:|
| 0.85 | 1045 | 0.8335 | 0.8298 | 0.8399 | -0.0165 | -0.0064 |
| 0.86 | 1038 | 0.8613 | 0.8398 | 0.8499 | +0.0013 | +0.0113 |
| 0.87 | 1123 | 0.8557 | 0.8503 | 0.8601 | -0.0143 | -0.0044 |
| 0.88 | 1137 | 0.8777 | 0.8597 | 0.8698 | -0.0023 | +0.0079 |
| 0.89 | 1158 | 0.8860 | 0.8700 | 0.8800 | -0.0040 | +0.0060 |
| 0.90 | 1297 | 0.8905 | 0.8793 | 0.8897 | -0.0095 | +0.0009 |
| 0.91 | 1260 | 0.8905 | 0.8883 | 0.8992 | -0.0195 | -0.0087 |
| 0.92 | 1289 | 0.9193 | 0.8996 | 0.9098 | -0.0007 | +0.0095 |
| 0.93 | 1384 | 0.9075 | 0.9089 | 0.9194 | -0.0225 | -0.0119 |
| 0.94 | 1442 | 0.9251 | 0.9185 | 0.9292 | -0.0149 | -0.0041 |
| 0.95 | 1442 | 0.9293 | 0.9297 | 0.9399 | -0.0207 | -0.0106 |

### 4. Cluster concentration / ICC for focal rules

Effective-sample ICC on hit is ~0 for the all-hit 0.98 pocket (no within-slice misses to estimate correlation), so cluster concentration below is the useful diagnostic (top-group share, leave-one-group-out).

| Rule | Split | n | Hit | Price | Games | Dates | Tickets | Top ticket share | Top date share | LOO-ticket edge range |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `price==0.98` | disc | 89 | 1.000 | 0.980 | 45 | 11 | 24 | 19.1% | 52.8% | — |
| `price==0.98` | hold | 9 | 1.000 | 0.980 | 6 | 2 | 4 | 66.7% | 77.8% | [+0.0200, +0.0200] |
| `price==0.99` | disc | 67 | 0.955 | 0.990 | 32 | 7 | 20 | 46.3% | 59.7% | — |
| `price==0.99` | hold | 6 | 0.833 | 0.990 | 3 | 1 | 1 | 100.0% | 100.0% | — |
| `price>=0.97` | disc | 255 | 0.965 | 0.979 | 81 | 21 | 53 | 21.6% | 46.3% | — |
| `price>=0.97` | hold | 24 | 0.917 | 0.979 | 6 | 2 | 5 | 83.3% | 91.7% | [-0.0661, +0.0225] |
| `price==0.96` | disc | 121 | 0.959 | 0.960 | 70 | 20 | 52 | 9.1% | 18.2% | — |
| `price==0.96` | hold | 11 | 1.000 | 0.960 | 6 | 2 | 2 | 63.6% | 63.6% | [+0.0400, +0.0400] |
| `price==0.95` | disc | 159 | 0.975 | 0.950 | 88 | 20 | 51 | 6.3% | 17.6% | — |
| `price==0.95` | hold | 10 | 0.900 | 0.950 | 5 | 2 | 4 | 70.0% | 70.0% | [-0.0611, +0.0500] |
| `n_tickets>=3 & model_p>=0.95` | disc | 81 | 0.988 | 0.960 | 40 | 7 | 20 | 23.5% | 33.3% | — |
| `n_tickets>=3 & model_p>=0.95` | hold | 11 | 1.000 | 0.963 | 6 | 2 | 3 | 81.8% | 81.8% | [+0.0340, +0.0450] |
| `confirm_score>=3 & l10_minus_season>=1` | disc | 140 | 1.000 | 0.974 | 40 | 11 | 33 | 28.6% | 66.4% | — |
| `confirm_score>=3 & l10_minus_season>=1` | hold | 5 | 1.000 | 0.982 | 4 | 2 | 2 | 80.0% | 80.0% | [+0.0175, +0.0200] |
| `ticket_is_max_price & price_band[0.95,0.97)` | disc | 81 | 1.000 | 0.955 | 49 | 15 | 43 | 7.4% | 23.5% | — |
| `ticket_is_max_price & price_band[0.95,0.97)` | hold | 2 | 1.000 | 0.950 | 1 | 1 | 2 | 50.0% | 100.0% | [+0.0500, +0.0500] |
| `price>=0.975 & game_hi_other>=3 & live=False` | disc | 123 | 1.000 | 0.984 | 34 | 7 | 21 | 38.2% | 70.7% | — |
| `price>=0.975 & game_hi_other>=3 & live=False` | hold | 12 | 0.917 | 0.985 | 4 | 1 | 1 | 100.0% | 100.0% | — |
| `price>=0.97 & price_below_game_max & base_l5_min>=28` | disc | 67 | 1.000 | 0.975 | 34 | 9 | 22 | 16.4% | 53.7% | — |
| `price>=0.97 & price_below_game_max & base_l5_min>=28` | hold | 5 | 0.800 | 0.976 | 2 | 1 | 2 | 80.0% | 100.0% | [-0.2250, +0.0200] |

### 5. T1 NBA sweep ledger cross-check (`outputs/`)

Scanned 281 `ledger_T1_NBA_w*.csv` files (1,397,540 cells): hist: cells=1,196,625, disc_pass=161,294, candidates=90,646; kalshi85_95: cells=65,754, disc_pass=0, candidates=0; real: cells=135,161, disc_pass=562, candidates=0.

T1 NBA sweeps in outputs/ use fs_parlay_legs (hist, zero-vig translated_main_fair, no ROI/edge claim allowed), real_legs_preholdout (pre-holdout) and kalshi85_95. No real-source or kalshi85 source T1 NBA cell reached candidate status (0 candidates); hist candidate counts are synthetic-fair descriptive screens only. No T1 NBA real/kalshi candidate exists to re-score on holdout.

### 6. Frozen candidate-pool independence

- 59 candidate/ref rule strings produce only **34 distinct holdout row sets**; the largest shared groups are nested subsets of the same 0.98/0.96 holdout legs: 6 rules share one mask (e.g. `price>=0.96 & same_player_hi_other>=1 & b2b=False`); 5 rules share one mask (e.g. `confirm_score>=3 & price>=0.98`); 5 rules share one mask (e.g. `ticket_other_highprice>=1 & price_band[0.98,0.99)`); 5 rules share one mask (e.g. `ticket_mtype2_count>=2 & price_band[0.98,0.99)`); 3 rules share one mask (e.g. `confirm_score>=3 & l10_minus_season>=1`). The 40 candidates are therefore not 40 independent findings.

## Price-tick calibration (NBA real distinct legs, descriptive)

| Split | Tick | n | Hits | Hit | Price | Edge |
|---|---|---:|---:|---:|---:|---:|
| discovery | `0.80` | 115 | 84 | 0.730 | 0.800 | -0.070 |
| discovery | `0.85` | 249 | 208 | 0.835 | 0.850 | -0.015 |
| discovery | `0.88` | 314 | 275 | 0.876 | 0.880 | -0.004 |
| discovery | `0.90` | 389 | 350 | 0.900 | 0.900 | -0.000 |
| discovery | `0.93` | 383 | 352 | 0.919 | 0.930 | -0.011 |
| discovery | `0.94` | 379 | 355 | 0.937 | 0.940 | -0.003 |
| discovery | `0.95` | 159 | 155 | 0.975 | 0.950 | +0.025 |
| discovery | `0.96` | 121 | 116 | 0.959 | 0.960 | -0.001 |
| discovery | `0.97` | 97 | 91 | 0.938 | 0.970 | -0.032 |
| discovery | `0.98` | 89 | 89 | 1.000 | 0.980 | +0.020 |
| discovery | `0.99` | 69 | 66 | 0.957 | 0.990 | -0.034 |
| holdout | `0.80` | 2 | 2 | 1.000 | 0.800 | +0.200 |
| holdout | `0.85` | 4 | 4 | 1.000 | 0.850 | +0.150 |
| holdout | `0.88` | 22 | 21 | 0.955 | 0.880 | +0.075 |
| holdout | `0.90` | 36 | 35 | 0.972 | 0.900 | +0.072 |
| holdout | `0.93` | 20 | 19 | 0.950 | 0.930 | +0.020 |
| holdout | `0.94` | 31 | 30 | 0.968 | 0.940 | +0.028 |
| holdout | `0.95` | 10 | 9 | 0.900 | 0.950 | -0.050 |
| holdout | `0.96` | 11 | 11 | 1.000 | 0.960 | +0.040 |
| holdout | `0.97` | 9 | 8 | 0.889 | 0.970 | -0.081 |
| holdout | `0.98` | 9 | 9 | 1.000 | 0.980 | +0.020 |
| holdout | `0.99` | 6 | 5 | 0.833 | 0.990 | -0.157 |
| discovery | `>=0.95` | 535 | 517 | 0.966 | 0.966 | +0.000 |
| discovery | `>=0.97` | 255 | 246 | 0.965 | 0.979 | -0.014 |
| discovery | `>=0.98` | 158 | 155 | 0.981 | 0.984 | -0.003 |
| discovery | `>=0.99` | 69 | 66 | 0.957 | 0.990 | -0.034 |
| holdout | `>=0.95` | 45 | 42 | 0.933 | 0.968 | -0.034 |
| holdout | `>=0.97` | 24 | 22 | 0.917 | 0.979 | -0.062 |
| holdout | `>=0.98` | 15 | 14 | 0.933 | 0.984 | -0.051 |
| holdout | `>=0.99` | 6 | 5 | 0.833 | 0.990 | -0.157 |

## Near-lock legs per slate (NBA)

Counts are distinct NBA legs in `real_distinct_legs.parquet` per ET slate date (`placed_date` as stored). `model_confirmed` = `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)`. `confirm3` = confirm_score>=3. `tmax_95_97` = ticket_is_max_price & price in [0.95,0.97). `ntix3_m95` = n_tickets>=3 & model_p>=0.95 (not point-in-time deployable).

| Slate date | Split | Legs | Games | Tickets | >=0.95 | >=0.97 | =0.98 | >=0.99 | model_p>=.98 | cal_p>=.97 | model_confirmed | confirm3 n/hit | tmax_95_97 n/hit | ntix3_m95 n/hit | >=.97 props | >=.97 game lines |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-21 | discovery | 84 | 6 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-10-28 | discovery | 87 | 9 | 3 | 14 | 9 | 5 | 1 | 0 | 0 | 0 | 0/0 | 3/3 | 0/0 | 9 | 0 |
| 2026-10-29 | discovery | 61 | 3 | 8 | 4 | 2 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 2 | 0 |
| 2026-10-30 | discovery | 38 | 9 | 5 | 2 | 1 | 0 | 1 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 1 | 0 |
| 2026-10-31 | discovery | 58 | 7 | 5 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 1 | 0 |
| 2026-11-01 | discovery | 6 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-11-02 | discovery | 147 | 12 | 10 | 24 | 8 | 1 | 0 | 0 | 0 | 0 | 0/0 | 2/2 | 0/0 | 8 | 0 |
| 2026-11-03 | discovery | 30 | 9 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-11-04 | discovery | 55 | 14 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 1/1 | 0 | 0 |
| 2026-11-05 | discovery | 6 | 2 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-11-10 | discovery | 26 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-11-11 | discovery | 85 | 10 | 6 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 1/1 | 0/0 | 0 | 0 |
| 2026-11-13 | discovery | 155 | 9 | 5 | 27 | 4 | 0 | 0 | 0 | 0 | 0 | 0/0 | 3/3 | 0/0 | 4 | 0 |
| 2026-11-14 | discovery | 45 | 4 | 1 | 15 | 4 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 4 | 0 |
| 2026-11-15 | discovery | 192 | 9 | 10 | 63 | 17 | 1 | 1 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 17 | 0 |
| 2026-11-20 | discovery | 76 | 9 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 1/1 | 2/2 | 0/0 | 0 | 0 |
| 2026-11-21 | discovery | 41 | 4 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-11-22 | discovery | 86 | 6 | 3 | 7 | 3 | 0 | 0 | 1 | 0 | 0 | 0/0 | 0/0 | 0/0 | 3 | 0 |
| 2026-11-27 | discovery | 83 | 11 | 5 | 2 | 2 | 2 | 0 | 1 | 0 | 0 | 0/0 | 0/0 | 0/0 | 2 | 0 |
| 2026-11-28 | discovery | 26 | 8 | 6 | 2 | 1 | 0 | 0 | 1 | 0 | 1 | 0/0 | 0/0 | 0/0 | 0 | 1 |
| 2026-11-29 | discovery | 218 | 10 | 9 | 33 | 18 | 6 | 6 | 1 | 0 | 1 | 9/9 | 0/0 | 4/4 | 18 | 0 |
| 2026-11-30 | discovery | 44 | 3 | 2 | 5 | 3 | 2 | 0 | 1 | 0 | 1 | 4/3 | 0/0 | 0/0 | 3 | 0 |
| 2026-12-01 | discovery | 36 | 7 | 6 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 1/1 | 4/4 | 0/0 | 0 | 0 |
| 2026-12-02 | discovery | 260 | 10 | 18 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1/1 | 1/1 | 0/0 | 0 | 0 |
| 2026-12-03 | discovery | 123 | 3 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-12-08 | discovery | 54 | 2 | 5 | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 | 3/3 | 0/0 | 1 | 0 |
| 2026-12-10 | discovery | 284 | 13 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-12-11 | discovery | 41 | 1 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| 2026-12-12 | discovery | 210 | 8 | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0/0 | 0/0 | 4/3 | 0 | 0 |
| 2026-12-16 | discovery | 366 | 13 | 15 | 8 | 5 | 2 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 5 | 0 |
| 2026-12-17 | discovery | 38 | 3 | 11 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0/0 | 0/0 | 1 | 0 |
| 2026-12-18 | discovery | 263 | 12 | 6 | 11 | 1 | 0 | 0 | 0 | 0 | 0 | 1/1 | 8/8 | 0/0 | 1 | 0 |
| 2026-12-21 | discovery | 458 | 10 | 26 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 4/4 | 10/10 | 0/0 | 0 | 0 |
| 2026-12-22 | discovery | 192 | 16 | 11 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 9/9 | 10/10 | 0/0 | 0 | 0 |
| 2026-12-23 | discovery | 633 | 15 | 16 | 152 | 118 | 47 | 40 | 24 | 110 | 108 | 141/139 | 4/4 | 27/27 | 118 | 0 |
| 2026-12-25 | discovery | 169 | 4 | 20 | 20 | 8 | 6 | 0 | 3 | 4 | 0 | 6/6 | 5/5 | 7/7 | 8 | 0 |
| 2026-12-26 | discovery | 310 | 17 | 25 | 48 | 28 | 9 | 13 | 1 | 0 | 1 | 15/15 | 6/6 | 19/19 | 28 | 0 |
| 2026-12-27 | discovery | 389 | 12 | 26 | 51 | 20 | 8 | 7 | 4 | 0 | 4 | 12/12 | 19/19 | 19/19 | 20 | 0 |
| 2026-12-28 | holdout | 168 | 4 | 20 | 36 | 22 | 7 | 6 | 5 | 0 | 4 | 4/4 | 0/0 | 9/9 | 14 | 8 |
| 2026-12-29 | holdout | 139 | 6 | 17 | 9 | 2 | 2 | 0 | 0 | 0 | 0 | 1/1 | 2/2 | 2/2 | 2 | 0 |

Discovery per slate (38 slates): mean legs 144.1; `>=0.97` mean 6.71 (sum 255 on 21/38 slates); `=0.98` sum 89 (mean 2.34); `>=0.99` sum 69 (mean 1.82); `model_p>=0.98` sum 38 (mean 1.00); `confirm3` sum 204 (mean 5.37); `tmax_95_97` sum 81 (mean 2.13).

- Holdout 2026-12-28: 168 legs / 4 games / 20 tickets: 22 `>=0.97`, 7 `=0.98`, 6 `>=0.99`, 5 `model_p>=0.98`, 0 `cal_p>=0.97`, 4 `model_confirmed`, 4 confirm3, 0 tmax_95_97.
- Holdout 2026-12-29: 139 legs / 6 games / 17 tickets: 2 `>=0.97`, 2 `=0.98`, 0 `>=0.99`, 0 `model_p>=0.98`, 0 `cal_p>=0.97`, 0 `model_confirmed`, 1 confirm3, 2 tmax_95_97.

## Multiple-testing ledger and variant count

- **Prior B-lane grid:** 14,041 unique NBA variants (R1 1,090 + R2 12,951).
- **R3 new variants:** **10,761** unique non-empty non-prior masks evaluated (3,943 duplicates of prior masks skipped; 7,436 internal dups skipped; 8,620 with discovery n>=20). Every variant is in `r3_discovery_ledger.jsonl` with n, hit, price, edge, Wilson, game/date/ticket p, exact p, q_bh_edge, Bonferroni flag, q_bh_hit_gt97, combined BH q, fold stats.
- **Cumulative B-lane grid:** **24,802** variants. BH q=0.10 edge>0 passes: **0** new, **0** combined; Bonferroni: **0**; BH q=0.10 hit>0.97: **0**.
- **R3 discovery screen:** 223 variants passed; top 40 frozen. **Holdout scoring:** 71 frozen rules scored once; holdout BH q=0.10 passes: **0**; Bonferroni: **0**.
- **Red-team diagnostics:** 14 focal rules re-computed with new concentration/LOTO/ICC checks; point-in-time n_tickets check; fs multi-season descriptive rows; Kalshi 85-95 tick table; T1 NBA sweep cross-check. These are diagnostics, not new filter variants.
- **Files:** `research/freebuff_runs/gb200_002_nba_nearlocks_refill3/` — `r3_defs.py`, `r3_scan.py`, `r3_holdout_eval.py`, `r3_redteam.py`, `make_report.py`, `r3_discovery_ledger.jsonl`, `r3_discovery_summary.json`, `r3_frozen_manifest.json`, `r3_eval_holdout.json`, `r3_redteam.json`, `r3_per_slate_nearlocks.csv/.json`, `r3_tick_calibration.json`. No raw prediction dumps created or kept.

## Verdict and practical takeaway

- **No new CONFIRMED near-lock filter and no certified edge.** 0 of 10,761 new variants (0 of 24,802 cumulative) pass BH q=0.10 or Bonferroni. All 40 frozen R3 candidates were INCONCLUSIVE (38) or NOT CONFIRMED (2) on the single holdout scoring. The only mechanical CONFIRMED rows are accuracy observations (`price==0.96` 11/11 at 96.0c, discovery 95.9%; and prior `n_tickets>=3 & model_p>=0.95`), neither an edge and the latter not point-in-time deployable.
- **What the data supports for the 4:30 AM ladder (80%+ legs).** The market is approximately fair to slightly overpriced at the top: in the real Kalshi legs, 0.98 was 98/98 (p=0.138 vs 98c, holdout 9 legs < 10 threshold) and 0.97/0.99 overstate. Across 3 extra NBA seasons of zero-vig descriptive rows, the 0.98 band hits ~96.7% and the 0.99 band ~97.9% — not locks. In the 85–95c quote universe (55 dates), 0.94–0.95 asks hit ~92.5–92.9%, below ask. The best observed near-lock pocket remains exact 0.98 (98/98 across discovery+holdout, +2.0pp, not significant), and the new `ticket_is_max_price & [0.95,0.97)` pocket (81/81 discovery, only 2/2 holdout, +4.5pp discovery) is a lead, not a confirmed rule.
- **Per-leg accuracy in the 80–95% band (Blaine priority):** this pass found no new confirmed 80–95% edge; R3 new context/model rules concentrated at price>=0.97. Prior A_band/G/F lane reports already found no confirmed 80–95 edge (band approx fair; holders at 0.94–0.95 hit ~92.5–92.9%). Use price plus caution flags, not new filters, for that band.
- **For deployment:** do not label any 97–99c leg a lock. If forced to rank near-locks, prefer exact 0.98 and legs that are the highest-priced leg in their ticket inside 0.95–0.97, but treat both as unconfirmed leads; reject `n_tickets>=3` rules because 0/81 of their discovery legs had the ticket count at placement time.

