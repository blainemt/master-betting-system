# GB200-015 — NHL G_minutes_rest — Refill pass 1

**Lane:** G_minutes_rest (NHL only) · **Refill pass 1** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

This is a new versioned report (`GB200-015_refill1.md`). No earlier `GB200-015.md` lane report exists (the original 015 launch failed with `submit_failed`); no existing `*.md`/`*.json` study file was overwritten or modified.

## Summary

- **Universe:** distinct real NHL Kalshi ticket legs in the 80–95% price band (`0.80 <= price < 0.95`). **Discovery** (`is_holdout == 0`, 2026-10-29..2026-12-27): **1,013 legs, 168 games, 23 slate dates**. **Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **42 legs, 17 games, 2 dates**, scored once after rules were frozen.

- **Variant count:** **2,663** new discovery variants logged across four families — real NHL legs 680 (177 fold-stable), role/minutes probe 827 (220 fold-stable), historical real-vig NHL 534 (166 fold-stable), Kalshi NHL 85–95c universe 622 (98 fold-stable). Plus **72 frozen rules** (39 candidates + 33 references) scored once on the real-leg holdout.

- **Multiple testing (BH q=0.10 and Bonferroni):** under the conservative p (`p_cons = max(game-cluster t p, two-sided binomial p vs mean price)`), **0 of 2,663 variants pass BH q=0.10 and 0 pass Bonferroni in any family**. Using cluster p alone, 30 (real), 13 (role probe), 0 (historical fs), 34 (Kalshi) pass BH, and 4/9/0/17 pass Bonferroni — but those cluster-only passes are concentrated in all-hit small cells where cluster residual variance is zero; they are not treated as certified.

- **No candidate filter is CONFIRMED on the holdout.** Of 39 frozen candidates: **INCONCLUSIVE = 36, NOT CONFIRMED = 3, CONFIRMED = 0** (real-rest 17 INCONCLUSIVE / 3 NOT CONFIRMED; role probe 10 INCONCLUSIVE; Kalshi-mapped 9 INCONCLUSIVE). Holdout BH q=0.10 on `p_cons`: **0 of 72** frozen rules pass. Because no discovery variant passed BH on `p_cons`, no rule can be CONFIRMED under the pre-declared verdict rule.

- **Baseline (80–95% band):** discovery hit **88.94%** vs mean price **87.69%** (edge **+1.26c**, cluster p=0.2722, p_cons=0.2722). Holdout hit **90.48%** vs price **90.31%** (edge **+0.17c**, p=0.9742, 17 games). No band-level mispricing.

- **Rest / three-in-four / four-in-six (new schedule-derived dims, 2026 real legs):** the strongest discovery signals are keep-direction: `market=prop_pts & rest_adv2=no & price 83–86` (n=117, hit 94.0% vs 84.2%, +9.85c, p_cons=0.0021, 2/2 folds stable), `four6_own=yes & b2b` (n=69, 98.6% vs 88.0%, +10.55c, p_cons=0.0026), `three4_game=yes & opp_b2b` (n=169, 94.7% vs 87.9%, +6.78c, p_cons=0.0044), and 1-way `three4_own=yes` (n=185, 94.1% vs 88.0%, +6.09c, p_cons=0.0089, 3/3 folds stable). **Caveats:** `three4_own=yes` is 101/185 rows (54.6%) on 2026-11-28, 173/185 are player props, excluding 11-28 gives +4.96c (n=84, p=0.076); and historical real-vig NHL shows the **opposite sign** (`three4_own=yes` n=71, 73.2% vs 87.9%, **-14.66c**, p_cons=0.0091, 2/2 folds). No rest rule is robust across universes.

- **Minutes / role (real ticket probe, Dec 1–27 2026, overlaps discovery, NOT independent/holdout):** new role splits over prior `l10_rate 0.7–0.9` are strong but small: `roadtrip=road2+ & l10_rate 0.7–0.9` (n=47, all hit, +12.36c, p_cons=0.0032, 23 games), `l5_18<18 & l10_rate 0.7–0.9` (n=76, 97.4% vs 87.3%, +10.09c, p_cons=0.0050, 3/3 folds), `l5_18<18 & l10_ppp 1–2` (n=59, 96.6%, +8.32c). Prior `l10_mean>=1` is not fold-stable (H1 +10.1c vs H2 +1.8c, n=20) and is 68/69 points. The holdout has **zero player props**, so all 10 frozen role candidates are structurally INCONCLUSIVE (n=0).

- **Kalshi NHL 85–95c pregame universe (supporting, Oct 21–Dec 26 2026, no holdout):** baseline 2,203 quotes / 373 games, hit 89.24% vs ask 89.62% (-0.38c). Strong new rest cells: `Spread & any_four6_game & ask 85–88` (n=50, all hit, +13.64c, p_cons=0.00135), `any_four6_game & Spread` (n=91, 97.8%, +9.20c), `team_four6=yes & Spread` (n=65, 98.5%, +10.25c), `any_b2b_game=yes & Spread` (n=70, 98.6%, +9.49c), `Total & b2b & ask 91–93` (n=43, all hit, +7.56c). All Spread legs are side=no (320/320); these are supporting-universe hypotheses with no independent holdout.

- **Blowout (post-game diagnostic, NOT a filter):** across all four datasets, legs on the **leading** side underperform in blowouts (2026 real legs: subject led >=2 `-8.14c` n=251 vs trailed `+7.53c` n=253; historical fs: led >=2 `-13.43c` n=129 vs trailed `+1.70c` n=123; Kalshi: points subject led >=2 `-12.88c` n=338 vs trailed `+7.18c` n=283). Pregame blowout proxies are weak/unavailable: `abs_spread` is constant (1.5) in real legs; historical `close_ml` blowout rate is 31.2% (<.45) vs 40.6% (.45–.60) vs 37.2% (.60+); role probe has no pregame spread. Blowout risk is real for props/unders on leading teams but cannot be filtered pregame from these inputs.

- **Bottom line for the 4:30 AM NHL ladder:** no NHL minutes/role, rest, back-to-back, three-in-four, four-in-six or blowout filter is **CONFIRMED**. Rest-density signals (3-in-4, 4-in-6, any-b2b) look positive in 2026 real legs and in the Kalshi 85–95 universe, but they are date-concentrated (2026-11-28), prop-heavy, opposite in the historical real-vig sample, and too thin on the 42-leg holdout to score. The band itself is close to fairly priced (+1.26c discovery, +0.17c holdout). Keep these as forward-test candidates only; do not deploy as proven edges.

## Data and method

- **Sport filter:** `sport == "nhl"` only; never pooled with other sports. Real ticket, role probe, historical real-vig and Kalshi universes are reported separately.

- **Schedule rest features:** derived from `data/lake/sport=nhl/table=schedule/season=2027/part.parquet` (regular season `R`) for 2026-27, and seasons 2024/2025/2026 for `fs_parlay_legs`. Team rest = days since previous regular-season game; b2b = rest 1; three-in-four = >=3 games in the 4-day window ending on game date; four-in-six = >=4 games in the 6-day window; rest_diff = own rest - opponent rest; roadtrip = consecutive away games ending at this game. Game keys (`26OCT29BOSSTL`) were parsed to schedule games (100% match in real and Kalshi universes).

- **Validation:** real-leg subject-team schedule rest matches supplied `rest_days`, `b2b`, `opp_b2b` on **951/951 = 100%** (the 104 total legs have no team rest; they get game-level rest features). In historical fs, team mapping via `player_box` + game_id is 426/427 = 99.8%; schedule rest matches `f_rest` 94.4% and `f_b2b` 100%.

- **ET slate-date guardrail:** schedule joins use the parsed game key (game slate date), not raw UTC slicing; one holdout leg carrying game key `26DEC28LAVAN` starts 2026-12-29T05:30Z (after ET midnight) and is correctly matched to its 2026-12-28 game. No `nba_box/*.json` slicing is used.

- **Stats:** mean(hit − price) with game-cluster robust t SE (`game_key`); folds are date tertiles on discovery (F1/F2/F3); fold-stable = >=2 valid folds (n>=10; 8 for the 12-date role probe) all same sign with min |fold edge| >= 0.5c. `p_binom` is the two-sided exact binomial test against mean price; `p_cons = max(p_game, p_binom)`. BH q=0.10 and Bonferroni 0.05/m are applied per family on `p_cons`. Cluster-only BH counts are reported separately to show the small all-hit zero-variance effect.

- **Holdout discipline:** selection, tuning and rule freezing used discovery outputs only (`frozen_rules.json` written before `holdout_eval.py`). Holdout was scored once. Verdict rule: INCONCLUSIVE if holdout n<10 or games<3; CONFIRMED requires discovery BH pass on `p_cons` + fold-stable + holdout same sign with |edge|>=0.5c; otherwise NOT CONFIRMED.

- **Guardrails:** no synthetic-ask/zero-vig rows: `fs_parlay_legs` was gated to `price_source=book_contract` and `fair < ask` (427/427 real-vig); Kalshi uses real asks; no taker/maker ROI or EDGE=True claim is made and no maker-fill simulation is triggered. No DB files were opened; local compute only (all scripts <512 MB RAM, no heavy training/join offload needed).

## Candidate filters (39 frozen candidates, scored once on holdout)

| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |
|---|---|---|---|---|---|---|
| NHL | real_new | market=prop_pts AND rest_adv2=no AND band5=83-86 | 117 / 94.0% / 84.2% / +9.85c (p_cons=0.0021) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new | four6_own=yes AND rest_prior=b2b | 69 / 98.6% / 88.0% / +10.55c (p_cons=0.0026) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new | four6_own=yes AND b2b=b2b | 69 / 98.6% / 88.0% / +10.55c (p_cons=0.0026) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new | three4_game=yes AND opp_b2b=opp_b2b | 169 / 94.7% / 87.9% / +6.78c (p_cons=0.0044) | 2/2 stable | 4 / 100.0% / 90.0% / +10.00c (g=3) | INCONCLUSIVE |
| NHL | real_new | four6_game=yes AND home_away=away | 120 / 95.8% / 88.0% / +7.84c (p_cons=0.0047) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new | opp_three4=yes AND opp_b2b=opp_b2b | 151 / 94.7% / 87.8% / +6.91c (p_cons=0.0061) | 2/2 stable | 4 / 100.0% / 90.0% / +10.00c (g=3) | INCONCLUSIVE |
| NHL | real_new | three4_own=yes AND rest_diff=even | 133 / 95.5% / 88.1% / +7.36c (p_cons=0.0067) | 3/3 stable | 2 / 100.0% / 91.5% / +8.50c (g=2) | INCONCLUSIVE |
| NHL | real_new | three4_game=yes AND any_b2b_game=yes | 228 / 93.4% / 87.7% / +5.72c (p_cons=0.0073) | 2/2 stable | 12 / 91.7% / 90.8% / +0.83c (g=5) | NOT CONFIRMED |
| NHL | real_new | four6_game=yes AND any_b2b_game=yes | 144 / 94.4% / 87.3% / +7.10c (p_cons=0.0080) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new | three4_own=yes AND home_away=away | 87 / 96.5% / 87.8% / +8.78c (p_cons=0.0081) | 2/2 stable | 3 / 100.0% / 89.3% / +10.67c (g=3) | INCONCLUSIVE |
| NHL | real_new | three4_own=yes AND side=no | 185 / 94.0% / 88.0% / +6.09c (p_cons=0.0089) | 3/3 stable | 3 / 100.0% / 91.3% / +8.67c (g=3) | INCONCLUSIVE |
| NHL | real_new | three4_own=yes | 185 / 94.0% / 88.0% / +6.09c (p_cons=0.0089) | 3/3 stable | 5 / 100.0% / 90.2% / +9.80c (g=5) | INCONCLUSIVE |
| NHL | real_new | three4_own=yes AND live=pregame | 181 / 93.9% / 87.9% / +6.04c (p_cons=0.0116) | 3/3 stable | 5 / 100.0% / 90.2% / +9.80c (g=5) | INCONCLUSIVE |
| NHL | real_new | min_rest_game=b2b AND side=no | 295 / 92.5% / 87.9% / +4.64c (p_cons=0.0122) | 2/2 stable | 12 / 91.7% / 91.3% / +0.33c (g=6) | NOT CONFIRMED |
| NHL | real_new | any_b2b_game=yes AND side=no | 295 / 92.5% / 87.9% / +4.64c (p_cons=0.0122) | 2/2 stable | 12 / 91.7% / 91.3% / +0.33c (g=6) | NOT CONFIRMED |
| NHL | real_new | three4_own=yes AND b2b=b2b | 153 / 94.1% / 87.8% / +6.36c (p_cons=0.0132) | 2/2 stable | 4 / 100.0% / 90.0% / +10.00c (g=4) | INCONCLUSIVE |
| NHL | real_new | three4_own=yes AND rest_prior=b2b | 153 / 94.1% / 87.8% / +6.36c (p_cons=0.0132) | 2/2 stable | 4 / 100.0% / 90.0% / +10.00c (g=4) | INCONCLUSIVE |
| NHL | real_new | opp_three4=yes | 188 / 93.6% / 87.8% / +5.86c (p_cons=0.0137) | 2/2 stable | 6 / 100.0% / 90.2% / +9.83c (g=5) | INCONCLUSIVE |
| NHL | real_new | opp_three4=yes AND side=no | 188 / 93.6% / 87.8% / +5.86c (p_cons=0.0137) | 2/2 stable | 6 / 100.0% / 90.2% / +9.83c (g=5) | INCONCLUSIVE |
| NHL | real_new | opp_three4=yes AND live=pregame | 188 / 93.6% / 87.8% / +5.86c (p_cons=0.0137) | 2/2 stable | 6 / 100.0% / 90.2% / +9.83c (g=5) | INCONCLUSIVE |
| NHL | role_probe | roadtrip=road2+ AND l10_rate=0.7-0.9 | 47 / 100.0% / 87.6% / +12.36c (p_cons=0.0032) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | l5_18=lt18 AND l10_rate=0.7-0.9 | 76 / 97.4% / 87.3% / +10.09c (p_cons=0.0050) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | opp_b2b_s=no AND l10_rate=0.7-0.9 | 130 / 93.1% / 87.1% / +6.02c (p_cons=0.0368) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | rest_diff=even AND l10_rate=0.7-0.9 | 76 / 94.7% / 87.0% / +7.71c (p_cons=0.0408) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | l5_18=lt18 AND l10_ppp=1-2 | 59 / 96.6% / 88.3% / +8.32c (p_cons=0.0425) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | l5_18=lt18 AND band=80-85 | 51 / 92.2% / 82.2% / +9.96c (p_cons=0.0668) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | three4_own=no AND l10_rate=0.7-0.9 | 135 / 92.6% / 87.4% / +5.20c (p_cons=0.0696) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | pos=C | 188 / 92.0% / 87.6% / +4.37c (p_cons=0.0753) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | pos=C AND side=no | 188 / 92.0% / 87.6% / +4.37c (p_cons=0.0753) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_probe | roadtrip=road2+ AND n_prior=20-30 | 49 / 95.9% / 87.4% / +8.51c (p_cons=0.0830) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_mapped | any_b2b_game=yes AND stat=Spread [mapped] | 70 / 98.6% / 89.1% / +9.49c (p_cons=0.0061) | 3/3 stable | 3 / 100.0% / 90.0% / +10.00c (g=3) | INCONCLUSIVE |
| NHL | kalshi_mapped | any_four6_game=yes AND stat=Spread [mapped] | 91 / 97.8% / 88.6% / +9.20c (p_cons=0.0025) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_mapped | stat=Spread AND any_b2b_game=yes AND band=85-88 [mapped] | 35 / 100.0% / 86.5% / +13.46c (p_cons=0.0112) | 3/3 stable | 1 / 100.0% / 88.0% / +12.00c (g=1) | INCONCLUSIVE |
| NHL | kalshi_mapped | stat=Spread AND any_three4_game=yes AND band=85-88 [mapped] | 48 / 97.9% / 86.5% / +11.38c (p_cons=0.0175) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_mapped | stat=Spread AND any_four6_game=yes AND band=85-88 [mapped] | 50 / 100.0% / 86.4% / +13.64c (p_cons=0.0013) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_mapped | stat=Total AND any_b2b_game=yes AND band=91-93 [mapped] | 43 / 100.0% / 92.4% / +7.56c (p_cons=0.0750) | 3/3 stable | 3 / 66.7% / 91.7% / -25.00c (g=3) | INCONCLUSIVE |
| NHL | kalshi_mapped | team_b2b=yes AND stat=Spread [mapped] | 42 / 97.6% / 89.0% / +8.64c (p_cons=0.0828) | 2/2 stable | 2 / 100.0% / 89.5% / +10.50c (g=2) | INCONCLUSIVE |
| NHL | kalshi_mapped | team_four6=yes AND stat=Spread [mapped] | 65 / 98.5% / 88.2% / +10.25c (p_cons=0.0058) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_mapped | opp_b2b_team=yes AND stat=Spread [mapped] | 39 / 100.0% / 88.8% / +11.21c (p_cons=0.0190) | 2/2 stable | 1 / 100.0% / 91.0% / +9.00c (g=1) | INCONCLUSIVE |

## Reference rules (33 frozen references, scored once on holdout)

| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |
|---|---|---|---|---|---|---|
| NHL | baseline | baseline_all_discovery | 1013 / 88.9% / 87.7% / +1.26c | 0/0 unstable | 42 / 90.5% / 90.3% / +0.17c (g=17) | NOT CONFIRMED |
| NHL | real_new_1way | three4_own=no | 733 / 87.9% / 87.8% / +0.04c | 1/3 unstable | 28 / 89.3% / 89.9% / -0.57c (g=13) | NOT CONFIRMED |
| NHL | real_new_1way | three4_own=yes | 185 / 94.0% / 88.0% / +6.09c | 3/3 stable | 5 / 100.0% / 90.2% / +9.80c (g=5) | INCONCLUSIVE |
| NHL | real_new_1way | four6_own=no | 777 / 88.4% / 87.8% / +0.64c | 1/3 unstable | 33 / 90.9% / 89.9% / +1.00c (g=17) | NOT CONFIRMED |
| NHL | real_new_1way | four6_own=yes | 141 / 92.9% / 88.3% / +4.62c | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new_1way | rest4_own=rest4+ | 68 / 91.2% / 88.1% / +3.09c | 1/2 unstable | 1 / 100.0% / 91.0% / +9.00c (g=1) | INCONCLUSIVE |
| NHL | real_new_1way | rest4_own=rest<4 | 850 / 88.9% / 87.8% / +1.11c | 1/3 unstable | 32 / 90.6% / 89.9% / +0.75c (g=16) | NOT CONFIRMED |
| NHL | real_new_1way | rest_diff=even | 513 / 89.3% / 87.9% / +1.40c | 1/3 unstable | 23 / 87.0% / 89.9% / -2.96c (g=10) | NOT CONFIRMED |
| NHL | real_new_1way | rest_diff=rested | 200 / 87.5% / 87.7% / -0.16c | 2/3 unstable | 5 / 100.0% / 89.8% / +10.20c (g=4) | INCONCLUSIVE |
| NHL | real_new_1way | rest_diff=tired | 205 / 90.2% / 88.0% / +2.26c | 2/3 unstable | 5 / 100.0% / 90.0% / +10.00c (g=4) | INCONCLUSIVE |
| NHL | real_new_1way | roadtrip=not_road2+ | 677 / 88.3% / 87.7% / +0.60c | 1/3 unstable | 25 / 96.0% / 89.4% / +6.56c (g=13) | NOT CONFIRMED |
| NHL | real_new_1way | roadtrip=road2+ | 241 / 91.3% / 88.2% / +3.09c | 1/3 unstable | 8 / 75.0% / 91.4% / -16.38c (g=6) | INCONCLUSIVE |
| NHL | real_new_1way | opp_three4=no | 730 / 87.9% / 87.9% / +0.07c | 1/3 unstable | 27 / 88.9% / 89.8% / -0.96c (g=13) | NOT CONFIRMED |
| NHL | real_new_1way | opp_three4=yes | 188 / 93.6% / 87.8% / +5.86c | 2/2 stable | 6 / 100.0% / 90.2% / +9.83c (g=5) | INCONCLUSIVE |
| NHL | real_new_1way | rest_adv2=no | 848 / 89.1% / 87.8% / +1.34c | 1/3 unstable | 30 / 90.0% / 89.9% / +0.07c (g=16) | NOT CONFIRMED |
| NHL | real_new_1way | rest_adv2=yes | 70 / 88.6% / 88.4% / +0.17c | 1/2 unstable | 3 / 100.0% / 89.7% / +10.33c (g=2) | INCONCLUSIVE |
| NHL | real_new_1way | three4_game=no | 701 / 87.7% / 87.7% / +0.07c | 1/3 unstable | 27 / 88.9% / 89.9% / -1.04c (g=10) | NOT CONFIRMED |
| NHL | real_new_1way | three4_game=yes | 312 / 91.7% / 87.7% / +3.93c | 3/3 stable | 15 / 93.3% / 91.0% / +2.33c (g=7) | NOT CONFIRMED |
| NHL | real_new_1way | four6_game=no | 748 / 88.4% / 87.7% / +0.63c | 1/3 unstable | 42 / 90.5% / 90.3% / +0.17c (g=17) | NOT CONFIRMED |
| NHL | real_new_1way | four6_game=yes | 265 / 90.6% / 87.5% / +3.01c | 2/3 unstable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new_1way | any_b2b_game=no | 711 / 87.5% / 87.6% / -0.11c | 2/3 unstable | 27 / 88.9% / 90.0% / -1.11c (g=11) | NOT CONFIRMED |
| NHL | real_new_1way | any_b2b_game=yes | 302 / 92.4% / 87.9% / +4.47c | 2/2 stable | 15 / 93.3% / 90.9% / +2.47c (g=6) | NOT CONFIRMED |
| NHL | real_new_1way | both_b2b_game=no | 887 / 88.6% / 87.7% / +0.91c | 2/3 unstable | 40 / 90.0% / 90.2% / -0.18c (g=16) | NOT CONFIRMED |
| NHL | real_new_1way | both_b2b_game=yes | 126 / 91.3% / 87.5% / +3.72c | 1/1 unstable | 2 / 100.0% / 93.0% / +7.00c (g=1) | INCONCLUSIVE |
| NHL | real_new_1way | min_rest_game=2d | 594 / 86.2% / 87.4% / -1.22c | 2/3 unstable | 27 / 88.9% / 90.0% / -1.11c (g=11) | NOT CONFIRMED |
| NHL | real_new_1way | min_rest_game=3d+ | 117 / 94.0% / 88.5% / +5.50c | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_new_1way | min_rest_game=b2b | 302 / 92.4% / 87.9% / +4.47c | 2/2 stable | 15 / 93.3% / 90.9% / +2.47c (g=6) | NOT CONFIRMED |
| NHL | prior_rest | b2b=b2b | 200 / 92.5% / 87.8% / +4.71c | 2/2 stable | 6 / 100.0% / 90.3% / +9.67c (g=5) | INCONCLUSIVE |
| NHL | prior_rest | opp_b2b=opp_b2b | 204 / 93.1% / 88.1% / +4.99c | 2/2 stable | 4 / 100.0% / 90.0% / +10.00c (g=3) | INCONCLUSIVE |
| NHL | prior_rest | rest_prior=b2b | 200 / 92.5% / 87.8% / +4.71c | 2/2 stable | 6 / 100.0% / 90.3% / +9.67c (g=5) | INCONCLUSIVE |
| NHL | prior_rest | rest_prior=3d+ | 254 / 89.0% / 88.0% / +0.98c | 2/3 unstable | 4 / 100.0% / 89.8% / +10.25c (g=3) | INCONCLUSIVE |
| NHL | prior_rest | band5=86-89 AND opp_b2b=opp_b2b | 46 / 97.8% / 87.1% / +10.72c | 2/2 stable | 1 / 100.0% / 87.0% / +13.00c (g=1) | INCONCLUSIVE |
| NHL | prior_rest | band5=83-86 AND b2b=b2b | 38 / 97.4% / 84.0% / +13.32c | 1/1 unstable | 0 / — / — / — (g=0) | INCONCLUSIVE |
