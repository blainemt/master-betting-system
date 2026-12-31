# GB200-015 — NHL G_minutes_rest — Refill pass 2

**Lane:** G_minutes_rest (NHL only) · **Refill pass 2** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

This is a new versioned report (`GB200-015_refill2.md`). No existing study report was overwritten or modified (the prior pass report `GB200-015_refill1.md` is untouched).

## Summary

- **Universe:** distinct real NHL Kalshi ticket legs in the 80–95% price band (`0.80 <= price < 0.95`). **Discovery** (`is_holdout == 0`, 2026-10-29..2026-12-27): **1,013 legs, 168 games, 23 slate dates**. **Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **42 legs, 17 games, 2 dates** (team_total 17, spread 16, total 9; 33 subject-team rows with pregame strength). Scored once after rules were frozen.

- **Variant count:** **3,729** new discovery variants across four families — real NHL legs 1,436, role/minutes probe 731, historical real-vig NHL 805, Kalshi NHL 85–95c universe 757. Plus **113 frozen rules** (51 candidates + 62 references) scored once on the real-leg holdout.

- **Multiple testing (BH q=0.10 and Bonferroni):** under conservative `p_cons = max(game-cluster t p, two-sided binomial p vs mean price)`, **0 of 3,729 variants pass BH q=0.10 and 0 pass Bonferroni in any family or combined** (combined Bonferroni alpha 1.34e-05). Using cluster p alone, 71 pass combined BH (per-family cluster-only passes: real 105, role 12, hist 3, Kalshi 2) — concentrated in all-hit/small-variance cells and not treated as certified.

- **No candidate filter is CONFIRMED on the holdout.** Of 51 frozen candidates: **INCONCLUSIVE = 48, NOT CONFIRMED = 3, CONFIRMED = 0** — real_new2 19 INCONCLUSIVE / 1 NOT CONFIRMED; role_probe2 10 INCONCLUSIVE (no role cols on holdout); hist_realvig2 10 INCONCLUSIVE (historical only); kalshi_mapped2 9 INCONCLUSIVE / 2 NOT CONFIRMED. Holdout BH q=0.10 on `p_cons`: **0 of 113** frozen rules pass.

- **Baseline (80–95% band):** discovery hit **88.94%** vs mean price **87.69%** (edge **+1.26c**, p_cons=0.2722, 168 games). Holdout hit **90.48%** vs price **90.31%** (edge **+0.17c**, p_cons=1.0, 17 games). No band-level mispricing.

- **NEW strongest discovery signal — strict pregame team strength (`pre_win10 >= 0.65`):** real legs n=193, hit 94.30% vs price 87.91% (**+6.39c**, p_cons=0.0040, 43 games, 3/3 folds stable, 12/15 dates positive). Red-team: leave-one-date-out edges stay +5.38c..+7.30c (p_max 0.0348); excluding 2026-11-28 gives n=163, +5.48c, p_cons=0.0309; top team CAR is 49/193 rows and ex-CAR is +5.63c (n=144, p_cons=0.043); adjusted OLS (price, rest, market, venue) = +5.12c (p=0.0224). Role probe confirms: strength_bin=hi n=119, 95.80% vs 88.15% (**+7.65c**, p_cons=0.0065, 3/3 folds; OLS +9.69c p=0.0006). **BUT cross-universe and holdout do not confirm:** Kalshi NHL Points strength_hi +0.37c (n=241, p=1.0) vs strength_lo -4.77c (n=191) — direction only, no hi edge; historical real-vig 2023-24 strength_hi -2.52c (n=93, p=0.56); holdout n=11, 6 games, 90.91% vs 89.45% (**+1.45c**, same sign, thin). NOT CONFIRMED; forward-test only.

- **Red-team of earlier rest / 3-in-4 / 4-in-6 signals:** the refill1 rest signals are **not** explained by team strength (adjusted OLS: three4_own +6.29c p=0.0082; any_b2b_game +5.03c p=0.0312; opp_b2b +5.03c p=0.0398; three4_game +5.82c p=0.0113), and LOO-date edges stay positive — **but** exclusion of the single date 2026-11-28 (128 legs, 12.6% of discovery) removes significance: three4_own +4.96c p_cons=0.183 (n=84), any_b2b_game +3.53c p_cons=0.165 (n=174), opp_b2b +3.42c p_cons=0.399 (n=85). Rest cells are 42–61% on 2026-11-28. New extended density dims are weak: density7 +1.14c p=0.372, density14 +0.92c p=0.472, tired2 +3.43c p=0.399; rested3+ n=3. No rest rule is robust; holdout density7=g7_3+ n=17, -7.53c.

- **Red-team of the refill1 historical 'opposite sign' claim:** the historical real-vig NHL sample has **427 rows: 413 from 2023-24, 12 from 2024-25, 2 from 2025-26** (86 dates, 88 games; baseline -3.79c). So `three4_own=yes` opposite sign is effectively a **single-season 2023-24** result: 2023-24 n=60, 71.7% vs 88.3% (-16.68c); 2024-25 n=10, 80.0% (-6.05c); 2025-26 n=1. Multi-season replication is not possible from this extract. New historical cells: road_three4=yes n=56, 69.6% vs 88.2% (-18.50c, p_cons=0.0059, 2/2 folds, 2023-24 heavy); blowout_prone & pp_share 0.50+ n=70, -15.41c p_cons=0.0027; blowout_prone & player_points n=243, -7.15c p_cons=0.0084, 3/3 folds (historical only, no holdout).

- **Minutes / role (real ticket probe, Dec 2–27 2026, overlaps discovery, NOT independent/holdout):** new role dims `min_gap` (+0.84c), `pp_dep` high (+0.86c p=0.731), `role_stable` (+2.29c p=0.260), `min_gap>1` (+0.84c p=0.632) are not fold-stable/significant. Only `strength_bin=hi` (above) and `season_min 15–18 & band 80–85` (n=41, +15.39c, p_cons=0.0065, 2/2 folds, unstable one-date profile) stand out. Post-game minutes diagnostic: misses did not have lower minutes (miss 18.77 vs l5 18.64, +0.12; hit 17.85 vs l5 17.92, -0.07); minutes drop >=3 n=46, +2.35c p=0.814. Blowout diagnostic (post-game): subject led by >=2 n=146, 82.9%, -5.52c; trailed by >=2 n=163, 95.1%, +6.94c p=0.0035 — real for props/unders on leading teams but post-game-only.

- **Blowout pregame proxy:** strict pregame `abs(gd_gap)` did **not** validate as a blowout predictor in the 2026 data: real legs high bin actual margin>=3 share 37.3% vs low 49.4% vs mid 26.1% (non-monotonic; role probe 2026 same pattern: even gd_gap games had 87.8% margin>=3 on 8 games). Kalshi same non-monotonic (low 56.7%, high 33.9%). Only historical 2023-24 fs is monotonic (heavy_fav 47.4%, heavy_dog 42.9%, fav 33.3%, dog 30.2%, even 17.0%). Thus no reliable pregame blowout filter exists from these 2026 inputs; `blowout_prone=yes` was -7.15c in 2023-24 fs but +0.86c p=0.564 in 2026 real legs and -0.15c on holdout.

- **Kalshi NHL 85–95c supporting universe (2,203 quotes / 373 games / 51 dates, Oct 21–Dec 26 2026, no holdout):** baseline hit 89.24% vs ask 89.62% (-0.38c, p=0.635). New top rule `team_last_result=W & Spread` n=148, 94.59% vs 88.18% (+6.41c, p_cons=0.0147, 3/3 folds); `team_rest3=rest<3 & Spread` n=231, +4.74c p_cons=0.0236, 3/3. Prior refill1 Spread rest cells hold under leave-one-date-out: `Spread & any_four6` n=91, 97.80% vs 88.60% (+9.20c, LOO edges +8.98..+10.31c, p_max=0.0054, 33 dates, max-date share 8.8%); `Spread & any_b2b` n=70, +9.49c, LOO p_max=0.0128. These are more date-robust within Kalshi than the real-leg rest cells, but all Spread legs are side=no and there is no independent holdout coverage (holdout spread rules scored n<=13).

- **Bottom line for the 4:30 AM NHL ladder:** no NHL minutes/role, rest, back-to-back, three-in-four, four-in-six or blowout filter is **CONFIRMED** after refill2. The new strict pregame team-strength signal (`pre_win10>=0.65`) is the most date-robust 2026 discovery candidate (positive across every leave-one-date-out fold, survives price/rest/market adjustment), but it fails BH on p_cons, shows no high-bin edge on Kalshi Points or historical 2023-24, and the holdout is too thin (n=11, +1.45c). Rest-density signals are still 2026-11-28-dependent and opposite in 2023-24 fs. Keep the band as near fair (+1.26c discovery, +0.17c holdout) and treat all signals as forward-test candidates only; do not deploy as proven edges.

## Data and method

- **Sport filter:** `sport == "nhl"` only; never pooled with other sports. Real ticket, role probe, historical real-vig and Kalshi universes are reported separately.

- **Schedule rest features:** derived from `data/lake/sport=nhl/table=schedule/season=2027/part.parquet` (regular season `R`) for 2026-27, and seasons 2024/2025/2026 for `fs_parlay_legs`. Team rest = days since previous regular-season game; b2b = rest 1; three-in-four = >=3 games in the 4-day window ending on game date; four-in-six = >=4 games in the 6-day window; **NEW density7 = >=3 games in the 7-day window; density14 = >=6 games in the 14-day window; rest_diff = own rest - opponent rest with new magnitudes tired2+ (<=-2) and rested3+ (>=3); road_b2b, road_three4, home_four6, rested_vs_b2b, b2b_vs_rested, both_three4.** Game keys (`26OCT29BOSSTL`) were parsed to schedule games (100% match in real and Kalshi universes).

- **NEW strict pregame team-strength / blowout proxies:** for each team-game, `pre_win10` and `pre_gd10` (win rate and goal differential over the last 10 games) and `pre_win5/pre_gd5/pre_win_st/pre_gd_st/pre_last_win` use only games dated strictly before the current game (`shift(1)` inside team before rolling/expanding). `gd_gap = pre_gd10 - opp_pre_gd10`; `win_gap = pre_win10 - opp_pre_win10`; bins: heavy_dog <=-0.8, dog -0.8..-0.2, even -0.2..0.2, fav 0.2..0.8, heavy_fav >=0.8; blowout_prone = |gd_gap|>=0.8; close_game = |gd_gap|<=0.25; hot_form = pre_win5 - pre_win10. No post-game leakage.

- **Validation:** real-leg subject-team schedule rest matches supplied `rest_days`, `b2b`, `b2b` on **951/951 = 100%**; pregame strength is non-null for all 1,055 band rows (951 subject-team rows + 104? game-level rows; 95 total/spread legs use game-level strength). Historical fs: 426/427 rows team-mapped and 426/427 strength-joined. Kalshi: 2,203/2,203 game strength joined, 1,379/2,203 team-mapped (all Points + Spread).

- **Holdout discipline:** selection, tuning and rule freezing used discovery outputs only (`frozen_rules_refill2.json` written before `holdout_eval_refill2.py`). Holdout was scored once. Verdict rule: INCONCLUSIVE if holdout n<10 or games<3 or rule not holdout-scorable; CONFIRMED requires discovery BH pass on `p_cons` + fold-stable + holdout same sign with |edge|>=0.5c; otherwise NOT CONFIRMED.

- **Guardrails:** no synthetic-ask/zero-vig rows: `fs_parlay_legs` was gated to `price_source=book_contract` and `fair < ask` (427/427 real-vig); Kalshi uses real asks; no taker/maker ROI or EDGE=True claim is made and no maker-fill simulation is triggered. No DB files were opened; local compute only (all scripts <512 MB RAM, no heavy training/join offload needed).

## Variant count and multiple-testing summary

| Family | Variants | Fold-stable (n>=40, |edge|>=1.5c) | BH q=0.10 on p_cons | Bonferroni on p_cons | Cluster-only BH | Min p_cons (rule) |
|---|---|---|---|---|---|---|---|
| real_new2 | 1436 | 361 | 0 | 0 | 105 | 0.0006 (tired2=not_tired2 AND road_three4=yes) |
| role_probe2 | 731 | 124 | 0 | 0 | 12 | 0.0065 (strength_bin=hi) |
| hist_realvig2 | 805 | 225 | 0 | 0 | 3 | 0.0012 (road_three4=yes AND season_bin=2023-24) |
| kalshi_new2 | 757 | 105 | 0 | 0 | 2 | 0.0084 (team_close_game=no AND band=85-88) |
| **Combined** | **3729** | — | **0** | **0** | **71** | alpha=1.34e-05 |

Full per-variant ledger: `research/freebuff_runs/gb200_015_refill2_nhl_minutes_rest_work/multiple_testing_ledger_refill2.csv` (and family ledgers `ledger_family1_real.csv`, `ledger_family2_role.csv`, `ledger_family3_fs.csv`, `ledger_family4_kalshi.csv`).

## Red-team of refill1 rest candidates (real 2026 discovery)

| Rule | Discovery n / hit / price / edge | p_cons | Folds | LOO-date edge range (p_max) | Excl 2026-11-28 | Max-date share |
|---|---|---|---|---|---|---|
| three4_own=yes | 185 / 94.05% / 87.97% / +6.09c | 0.0089 | 3/3 | +4.96c..+6.88c (p_max 0.1834) | 84 / +4.96c / p=0.1834 | 54.6% (2026-11-28) |
| three4_game=yes | 312 / 91.67% / 87.74% / +3.93c | 0.0377 | 3/3 | +2.48c..+4.67c (p_max 0.3256) | 192 / +2.48c / p=0.3256 | 38.5% (2026-11-28) |
| any_b2b_game=yes | 302 / 92.38% / 87.91% / +4.47c | 0.0167 | 2/2 | +3.53c..+5.00c (p_max 0.1650) | 174 / +3.53c / p=0.1650 | 42.4% (2026-11-28) |
| opp_b2b=opp_b2b | 204 / 93.14% / 88.15% / +4.99c | 0.0294 | 2/2 | +3.42c..+5.46c (p_max 0.3994) | 85 / +3.42c / p=0.3994 | 58.3% (2026-11-28) |
| b2b=b2b | 200 / 92.50% / 87.79% / +4.71c | 0.0400 | 2/2 | +3.83c..+5.14c (p_max 0.3996) | 82 / +3.83c / p=0.3996 | 59.0% (2026-11-28) |
| four6_own=yes & b2b=b2b | 69 / 98.55% / 88.00% / +10.55c | 0.0026 | 2/2 | +8.56c..+12.59c (p_max 0.2443) | 27 / +8.56c / p=0.2443 | 60.9% (2026-11-28) |
| opp_three4=yes | 188 / 93.62% / 87.76% / +5.86c | 0.0137 | 2/2 | +5.55c..+6.78c (p_max 0.1449) | 90 / +5.58c / p=0.1449 | 52.1% (2026-11-28) |
| band 86-89 & opp_b2b | 46 / 97.83% / 87.11% / +10.72c | 0.0255 | 2/2 | +8.15c..+12.83c (p_max 0.5044) | 20 / +8.15c / p=0.5044 | 56.5% (2026-11-28) |

- Adjusted OLS (cluster-robust by game; controls price, gd_gap, venue, market): three4_own **+6.29c** (se 2.34c, p=0.0082); any_b2b_game **+5.03c** (se 2.31c, p=0.0312); opp_b2b **+5.03c** (se 2.42c, p=0.0398); three4_game **+5.82c** (se 2.27c, p=0.0113). Rest groups are not stronger teams (three4_own=yes mean gd_gap -0.14 vs +0.18 for no; mean pre_win10 0.491 vs 0.504), so the signals are not team-strength confounding; date concentration on 2026-11-28 is the main failure.

- Date profile (all discovery dates): 2026-11-28 has 128 legs / 13 games, 78.9% three4_own share, 92.2% b2b share, edge +5.75c. Other high-rest dates did not repeat: 2026-12-04 36 legs / 58.3% three4 share / edge +0.61c; 2026-12-11 99 legs / 18.2% three4 share / edge -1.43c. Largest non-rest dates are mixed (2026-12-21 135 legs / edge -1.36c; 2026-11-21 72 legs / -5.14c).

## New strongest discovery cells by family (top 8 by p_cons; full ledgers in work dir)

### Family 1 — real 2026 NHL legs, new schedule + pregame-strength dims

| Rule | n | hit | price | edge | p_cons | folds | fold_stable | BH |
|---|---|---|---|---|---|---|---|---|
| tired2=not_tired2 AND road_three4=yes | 62 | 100.00% | 88.03% | +11.97c | 0.0006 | 1/1 | no | no |
| rest3_own=rest<3 AND three4_game=yes | 249 | 94.38% | 87.97% | +6.41c | 0.0012 | 3/3 | yes | no |
| close_game=no AND three4_own=yes | 161 | 95.65% | 88.42% | +7.24c | 0.0020 | 2/2 | yes | no |
| close_game=no AND three4_game=yes | 247 | 94.33% | 88.36% | +5.97c | 0.0020 | 3/3 | yes | no |
| tired2=not_tired2 AND three4_game=yes | 259 | 93.82% | 88.03% | +5.79c | 0.0028 | 3/3 | yes | no |
| subj_win10_bin=hi AND market=prop_pts AND side=no | 130 | 95.38% | 87.15% | +8.23c | 0.0035 | 3/3 | yes | no |
| subj_win10_bin=hi AND market=prop_pts | 130 | 95.38% | 87.15% | +8.23c | 0.0035 | 3/3 | yes | no |
| subj_win10_bin=hi | 193 | 94.30% | 87.91% | +6.39c | 0.0040 | 3/3 | yes | no |

### Family 2 — real ticket minutes/role probe (Dec 2–27 2026; overlaps discovery, not independent)

| Rule | n | hit | price | edge | p_cons | folds | fold_stable | BH |
|---|---|---|---|---|---|---|---|---|
| strength_bin=hi | 119 | 95.80% | 88.15% | +7.65c | 0.0065 | 3/3 | yes | no |
| strength_bin=hi AND side=no | 119 | 95.80% | 88.15% | +7.65c | 0.0065 | 3/3 | yes | no |
| season_min_b=15-18 AND band=80-85 | 41 | 97.56% | 82.17% | +15.39c | 0.0065 | 2/2 | yes | no |
| strength_bin=hi AND three4_own=no | 115 | 95.65% | 88.27% | +7.38c | 0.0126 | 3/3 | yes | no |
| strength_bin=lo AND l5_18=ge18 | 47 | 74.47% | 89.11% | -14.64c | 0.0164 | 3/3 | yes | no |
| strength_bin=hi AND prop_line=PTS_2+ | 57 | 96.49% | 86.14% | +10.35c | 0.0198 | 2/2 | yes | no |
| heavy_dog=no AND l5_18=lt18 | 168 | 93.45% | 87.87% | +5.58c | 0.0243 | 3/3 | yes | no |
| strength_bin=lo AND band=85-90 | 38 | 73.68% | 87.03% | -13.34c | 0.0254 | 2/2 | yes | no |

### Family 3 — historical real-vig NHL 80–95 (2023-24 carries 413/427 rows)

| Rule | n | hit | price | edge | p_cons | folds | fold_stable | BH |
|---|---|---|---|---|---|---|---|---|
| road_three4=yes AND season_bin=2023-24 | 46 | 65.22% | 88.66% | -23.44c | 0.0012 | 2/2 | yes | no |
| blowout_prone=yes AND pp_share_bin=0.50+ | 70 | 70.00% | 85.41% | -15.41c | 0.0027 | 3/3 | yes | no |
| road_three4=yes AND market=player_points | 56 | 69.64% | 88.15% | -18.50c | 0.0059 | 2/2 | yes | no |
| road_three4=yes AND three4_own=yes | 56 | 69.64% | 88.15% | -18.50c | 0.0059 | 2/2 | yes | no |
| road_three4=yes | 56 | 69.64% | 88.15% | -18.50c | 0.0059 | 2/2 | yes | no |
| close_game=no AND three4_own=yes | 68 | 72.06% | 87.95% | -15.89c | 0.0059 | 2/2 | yes | no |
| hot_form=steady AND three4_own=yes | 63 | 71.43% | 88.00% | -16.57c | 0.0062 | 2/2 | yes | no |
| road_three4=yes AND rate_prior_bin=2+ | 31 | 64.52% | 87.78% | -23.27c | 0.0064 | 2/2 | yes | no |

### Family 4 — Kalshi NHL 85–95c pregame universe (supporting; no independent holdout)

| Rule | n | hit | price | edge | p_cons | folds | fold_stable | BH |
|---|---|---|---|---|---|---|---|---|
| team_close_game=no AND band=85-88 | 345 | 90.72% | 85.91% | +4.82c | 0.0084 | 3/3 | yes | no |
| team_last_result=W AND band=85-88 | 221 | 91.86% | 85.90% | +5.95c | 0.0089 | 3/3 | yes | no |
| team_last_result=W AND stat=Spread | 148 | 94.59% | 88.18% | +6.41c | 0.0147 | 3/3 | yes | no |
| team_last_result=W AND legtype=game_team | 148 | 94.59% | 88.18% | +6.41c | 0.0147 | 3/3 | yes | no |
| team_rest3=rest<3 AND width=1c | 493 | 92.29% | 88.89% | +3.41c | 0.0147 | 3/3 | yes | no |
| team_close_game=yes AND width=3c+ | 66 | 80.30% | 90.80% | -10.50c | 0.0228 | 1/1 | no | no |
| team_rest3=rest<3 AND legtype=game_team | 231 | 93.07% | 88.33% | +4.74c | 0.0236 | 3/3 | yes | no |
| team_rest3=rest<3 AND stat=Spread | 231 | 93.07% | 88.33% | +4.74c | 0.0236 | 3/3 | yes | no |

## Pre-frozen reference rules: holdout outcomes for key new dims

| Sport | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | subj_win10_bin=hi | 193 / 94.30% / 87.91% / +6.39c | 3/3 stable | 11 / 90.91% / 89.45% (g=6, edge +1.45c) | NOT CONFIRMED |
| NHL | road_three4=yes | 87 / 96.55% / 87.77% / +8.78c | 2/2 stable | 3 / 100.00% / 89.33% (g=3, edge +10.67c) | INCONCLUSIVE |
| NHL | subj_win10_bin=lo | 193 / 83.42% / 87.90% / -4.48c | 2/3 unstable | 5 / 100.00% / 90.20% (g=5, edge +9.80c) | INCONCLUSIVE |
| NHL | game_close=no | 566 / 89.93% / 87.91% / +2.02c | 3/3 unstable | 27 / 85.19% / 90.07% (g=9, edge -4.89c) | NOT CONFIRMED |
| NHL | last_result=W | 511 / 89.82% / 87.89% / +1.94c | 2/3 unstable | 19 / 94.74% / 89.05% (g=10, edge +5.68c) | NOT CONFIRMED |
| NHL | game_blowout_prone=yes | 649 / 89.52% / 88.08% / +1.44c | 2/3 unstable | 27 / 88.89% / 90.67% (g=12, edge -1.78c) | NOT CONFIRMED |
| NHL | rest3_own=rest<3 | 664 / 89.16% / 87.80% / +1.36c | 1/3 unstable | 29 / 89.66% / 89.93% (g=15, edge -0.28c) | NOT CONFIRMED |
| NHL | heavy_fav=yes | 311 / 90.35% / 88.37% / +1.99c | 2/3 unstable | 10 / 100.00% / 89.50% (g=8, edge +10.50c) | NOT CONFIRMED |
| NHL | density7=g7_3+ | 866 / 89.03% / 87.89% / +1.14c | 1/3 unstable | 17 / 82.35% / 89.88% (g=11, edge -7.53c) | NOT CONFIRMED |
| NHL | tired2=tired2+ | 83 / 91.57% / 88.13% / +3.43c | 2/3 unstable | 2 / 100.00% / 90.50% (g=2, edge +9.50c) | INCONCLUSIVE |
| NHL | density14=g14_6+ | 839 / 88.80% / 87.87% / +0.92c | 1/3 unstable | 17 / 88.24% / 90.29% (g=12, edge -2.06c) | NOT CONFIRMED |
| NHL | blowout_prone=yes | 590 / 89.15% / 88.29% / +0.86c | 1/3 unstable | 20 / 90.00% / 90.15% (g=12, edge -0.15c) | NOT CONFIRMED |
| NHL | close_game=no | 819 / 88.77% / 88.08% / +0.69c | 1/3 unstable | 30 / 90.00% / 89.73% (g=15, edge +0.27c) | NOT CONFIRMED |
| NHL | heavy_dog=yes | 279 / 87.81% / 88.20% / -0.39c | 1/3 unstable | 10 / 80.00% / 90.80% (g=8, edge -10.80c) | NOT CONFIRMED |

- Reference holdout notes: `subj_win10_bin=hi` repeats direction on only 11 holdout legs (+1.45c); `subj_win10_bin=lo` 5 legs all hit; `density7=g7_3+` flips sign on holdout (-7.53c, n=17); `heavy_dog=yes` -10.80c on 10 legs. None of these are confirmable at this holdout size.

## Candidate filters (51 frozen candidates, scored once on holdout)

| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|---|
| NHL | real_new2 | rest3_own=rest<3 AND three4_game=yes | 249 / 94.38% / 87.97% / +6.41c | 3/3 stable | 6 / 100.00% / 90.17% (g=6) | INCONCLUSIVE |
| NHL | real_new2 | close_game=no AND three4_own=yes | 161 / 95.65% / 88.42% / +7.24c | 2/2 stable | 5 / 100.00% / 90.20% (g=5) | INCONCLUSIVE |
| NHL | real_new2 | close_game=no AND three4_game=yes | 247 / 94.33% / 88.36% / +5.97c | 3/3 stable | 9 / 100.00% / 89.89% (g=7) | INCONCLUSIVE |
| NHL | real_new2 | tired2=not_tired2 AND three4_game=yes | 259 / 93.82% / 88.03% / +5.79c | 3/3 stable | 7 / 100.00% / 89.71% (g=6) | INCONCLUSIVE |
| NHL | real_new2 | subj_win10_bin=hi AND market=prop_pts AND side=no | 130 / 95.38% / 87.15% / +8.23c | 3/3 stable | 0 / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new2 | subj_win10_bin=hi AND market=prop_pts | 130 / 95.38% / 87.15% / +8.23c | 3/3 stable | 0 / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new2 | subj_win10_bin=hi | 193 / 94.30% / 87.91% / +6.39c | 3/3 stable | 11 / 90.91% / 89.45% (g=6) | NOT CONFIRMED |
| NHL | real_new2 | subj_win10_bin=hi AND three4_game=yes | 71 / 98.59% / 89.00% / +9.59c | 2/2 stable | 2 / 100.00% / 90.50% (g=2) | INCONCLUSIVE |
| NHL | real_new2 | game_abs_gd_gap_bin=mid AND any_b2b_game=yes | 104 / 97.12% / 89.12% / +7.99c | 2/2 stable | 0 / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new2 | density7=g7_3+ AND three4_game=yes | 284 / 93.31% / 87.95% / +5.36c | 3/3 stable | 5 / 100.00% / 90.20% (g=5) | INCONCLUSIVE |
| NHL | real_new2 | rested3=lt3 AND three4_game=yes | 284 / 93.31% / 87.95% / +5.36c | 3/3 stable | 9 / 100.00% / 89.89% (g=7) | INCONCLUSIVE |
| NHL | real_new2 | tired2=not_tired2 AND three4_own=yes | 160 / 95.00% / 88.10% / +6.90c | 3/3 stable | 3 / 100.00% / 90.00% (g=3) | INCONCLUSIVE |
| NHL | real_new2 | heavy_fav=no AND three4_game=yes | 200 / 94.00% / 87.60% / +6.40c | 3/3 stable | 5 / 100.00% / 90.00% (g=4) | INCONCLUSIVE |
| NHL | real_new2 | win_gap_bin=fav2 AND live=pregame | 143 / 95.80% / 88.90% / +6.91c | 3/3 stable | 5 / 100.00% / 89.20% (g=4) | INCONCLUSIVE |
| NHL | real_new2 | b2b_vs_rested=no AND three4_game=yes | 238 / 93.70% / 88.00% / +5.70c | 3/3 stable | 6 / 100.00% / 90.17% (g=5) | INCONCLUSIVE |
| NHL | real_new2 | subj_win10_bin=hi AND side=no | 191 / 94.24% / 87.93% / +6.31c | 3/3 stable | 9 / 88.89% / 89.33% (g=5) | INCONCLUSIVE |
| NHL | real_new2 | rested_vs_b2b=no AND three4_game=yes | 257 / 93.39% / 87.89% / +5.49c | 3/3 stable | 7 / 100.00% / 90.14% (g=7) | INCONCLUSIVE |
| NHL | real_new2 | density14=g14_6+ AND three4_game=yes | 259 / 93.44% / 87.95% / +5.48c | 3/3 stable | 6 / 100.00% / 90.17% (g=6) | INCONCLUSIVE |
| NHL | real_new2 | density14=g14_6+ AND three4_own=yes | 167 / 94.61% / 87.98% / +6.63c | 3/3 stable | 5 / 100.00% / 90.20% (g=5) | INCONCLUSIVE |
| NHL | real_new2 | tired2=not_tired2 AND any_b2b_game=yes | 238 / 93.70% / 88.14% / +5.56c | 2/2 stable | 7 / 100.00% / 89.86% (g=5) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=hi | 119 / 95.80% / 88.15% / +7.65c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=hi AND side=no | 119 / 95.80% / 88.15% / +7.65c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | season_min_b=15-18 AND band=80-85 | 41 / 97.56% / 82.17% / +15.39c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=hi AND three4_own=no | 115 / 95.65% / 88.27% / +7.38c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=lo AND l5_18=ge18 | 47 / 74.47% / 89.11% / -14.64c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=hi AND prop_line=PTS_2+ | 57 / 96.49% / 86.14% / +10.35c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | heavy_dog=no AND l5_18=lt18 | 168 / 93.45% / 87.87% / +5.58c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=lo AND in_game=pregame | 70 / 80.00% / 89.39% / -9.39c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | strength_bin=lo AND three4_own=no | 87 / 80.46% / 88.40% / -7.94c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | role_probe2 | market=KXNHLPTS AND gd_gap_bin=heavy_dog AND band=85-90 | 45 / 73.33% / 87.20% / -13.87c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | road_three4=yes AND season_bin=2023-24 | 46 / 65.22% / 88.66% / -23.44c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | blowout_prone=yes AND pp_share_bin=0.50+ | 70 / 70.00% / 85.41% / -15.41c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | road_three4=yes AND market=player_points | 56 / 69.64% / 88.15% / -18.50c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | road_three4=yes | 56 / 69.64% / 88.15% / -18.50c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | road_three4=yes AND three4_own=yes | 56 / 69.64% / 88.15% / -18.50c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | close_game=no AND three4_own=yes | 68 / 72.06% / 87.95% / -15.89c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | hot_form=steady AND three4_own=yes | 63 / 71.43% / 88.00% / -16.57c | 2/2 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | density14=g14_6+ AND close_ml_bin=<.45 | 58 / 68.97% / 88.78% / -19.82c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | blowout_prone=yes AND rate_prior_bin=2+ | 133 / 77.44% / 87.59% / -10.14c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | hist_realvig2 | close_game=no AND rate_prior_bin=2+ | 198 / 79.80% / 87.46% / -7.66c | 3/3 stable | — / — / — (not scorable) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_close_game=no AND band=85-88 [mapped] | 345 / 90.72% / 85.91% / +4.82c | 3/3 stable | 5 / 100.00% / 86.20% (g=5) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_last_result=W AND band=85-88 [mapped] | 221 / 91.86% / 85.90% / +5.95c | 3/3 stable | 3 / 100.00% / 85.67% (g=3) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_last_result=W AND legtype=game_team [mapped] | 148 / 94.59% / 88.18% / +6.41c | 3/3 stable | 9 / 88.89% / 88.33% (g=6) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_last_result=W AND stat=Spread [mapped] | 148 / 94.59% / 88.18% / +6.41c | 3/3 stable | 9 / 88.89% / 88.33% (g=6) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_rest3=rest<3 AND stat=Spread [mapped] | 231 / 93.07% / 88.33% / +4.74c | 3/3 stable | 13 / 84.62% / 89.38% (g=8) | NOT CONFIRMED |
| NHL | kalshi_mapped2 | team_rest3=rest<3 AND legtype=game_team [mapped] | 231 / 93.07% / 88.33% / +4.74c | 3/3 stable | 13 / 84.62% / 89.38% (g=8) | NOT CONFIRMED |
| NHL | kalshi_mapped2 | team_hot_form=steady AND band=85-88 [mapped] | 375 / 89.87% / 85.91% / +3.95c | 3/3 stable | 5 / 100.00% / 86.20% (g=5) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_rest3=rest<3 AND band=85-88 [mapped] | 319 / 89.97% / 85.93% / +4.04c | 3/3 stable | 4 / 100.00% / 86.00% (g=4) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | stat=Spread AND game_blowout_prone=yes AND band=85-88 [mapped] | 84 / 94.05% / 86.01% / +8.04c | 3/3 stable | 0 / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | stat=Spread AND game_close=no AND band=85-88 [mapped] | 73 / 94.52% / 86.03% / +8.49c | 3/3 stable | 1 / 100.00% / 85.00% (g=1) | INCONCLUSIVE |
| NHL | kalshi_mapped2 | team_strength_bin=mid AND band=85-88 [mapped] | 237 / 90.30% / 85.93% / +4.37c | 3/3 stable | 3 / 100.00% / 86.33% (g=3) | INCONCLUSIVE |

- Skipped Kalshi rules unmappable to real-leg fields: team_rest3=rest<3 AND width=1c, team_last_result=W AND time=1-3h, team_tired2=not_tired2 AND time=1-3h.

- Candidate verdict counts: {'INCONCLUSIVE': 48, 'NOT CONFIRMED': 3}; by family: {'hist_realvig2': {'INCONCLUSIVE': 10}, 'kalshi_mapped2': {'INCONCLUSIVE': 9, 'NOT CONFIRMED': 2}, 'real_new2': {'INCONCLUSIVE': 19, 'NOT CONFIRMED': 1}, 'role_probe2': {'INCONCLUSIVE': 10}}.

- Reason code for every NOT CONFIRMED candidate: discovery BH on `p_cons` was not passed (0 passes in all families), so CONFIRMED was impossible under the pre-declared rule, even when holdout edge was positive (e.g. R2-007 `subj_win10_bin=hi` holdout +1.45c) or negative (R2-045/R2-046 `rest3_own=rest<3 & Spread` holdout -4.77c). The two NOT CONFIRMED Kalshi-mapped rules are evaluable on holdout because spread legs exist, but both have opposite holdout sign.

## Role/minutes and blowout diagnostics detail

- **Role probe universe:** 621 legs, 71 games, 12 dates; baseline 89.05% vs 88.16% (+0.89c, p_cons=0.5531); markets {'KXNHLPTS': 311, 'KXNHLGOAL': 155, 'KXNHLAST': 63, 'KXNHLTOTAL': 42, 'KXNHLSPREAD': 37, 'KXNHLTEAMTOTAL': 10, 'KXNHLGAME': 3}; role fields non-null on 504 rows, strength non-null 504.

- New role candidates: `min_gap` (l5_min - l10_mean) lt/gt bins no edge; `pp_dep=high` n=309 +0.86c p_cons=0.7308; `pp_dep=zero` n=133 +1.08c; `role_stable` n=298 +2.29c p_cons=0.2600; `role_shift` n=13. Prior role checks: `l10_rate 0.7-0.9` n=154 +5.03c p_cons=0.0695; `l5_18<18 & l10_rate 0.7-0.9` n=76 +10.09c p_cons=0.0050; `l10_mean 1.0+` n=69 +7.68c p_cons=0.0752 (not fold-stable).

- **Post-game minutes:** missing props do not have lower minutes than their l5 baseline (miss mean minutes 18.77 vs l5 diff +0.12; hits 17.85 vs l5 diff -0.07); minutes drop >=3 share 9.10% with +2.35c (n=46, p_cons=0.8143).

- **Blowout (post-game only, NOT filter):** subject led by >=2 n=146 hit 82.88% edge -5.52c (p_cons=0.1399, mean minutes-vs-l5 -0.64); trailed by >=2 n=163 hit 95.09% edge +6.94c (p_cons=0.0035); margin>=3 n=207 edge +4.43c; margin<=1 n=195 edge +0.49c.

## Data files / reproducibility

- Work dir: `research/freebuff_runs/gb200_015_refill2_nhl_minutes_rest_work/` (scripts `common2.py`, `sched2.py`, `scan_family1_real.py`, `scan_family2_role.py`, `scan_family3_fs.py`, `scan_family4_kalshi.py`, `redteam_strength.py`, `freeze_rules_refill2.py`, `holdout_eval_refill2.py`, `combine_ledgers.py`, `write_report.py`; outputs ledgers, redteam JSONs, `frozen_rules_refill2.json`, `holdout_eval_refill2.json`, `combined_summary_refill2.json`). No raw prediction dumps were created, so no dump deletion was needed; shared input parquets and other studies' files were not touched.

- No database files were opened; no credential files read; no git commit/push; no bets or trading APIs called.

