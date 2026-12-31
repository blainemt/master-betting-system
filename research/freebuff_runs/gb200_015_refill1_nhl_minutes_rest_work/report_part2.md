## Refill pass 1: what was new and red-team of earlier GB-200 candidates

Earlier GB-200 lane reports (`GB200-009.md`, `00_FBQ-GB200-009-R1.md`, `GB200-007.md`, `GB200-005_refill1.md`) and sweep ledgers were read first. Their rules used the supplied `rest_days`, `b2b`, `opp_b2b`, band and leg fields. To avoid duplicate tests, this refill added schedule-derived team/game dims never previously scanned — `three4_own`, `four6_own`, `rest4_own`, `rest_diff`, `roadtrip`, `opp_three4`, `rest_adv2`, `three4_game`, `four6_game`, `any_b2b_game`, `both_b2b_game`, `min_rest_game` — and their 2-way/3-way interactions, plus a minutes/role probe built from `base_l5_min`, `base_start_rate_l10`, `real_legs_preholdout.jsonl` role/trend fields, and a historical real-vig cross-check.

| Prior candidate / field | Recheck (discovery, 2026 real legs) | p (game / p_cons) | Folds | Stress test | Read |
|---|---|---|---|---|---|
| `b2b=b2b` (GB200-009) | n=200, 92.50%, 87.79%, **+4.71c** | 0.0325 / 0.0400 | 2/2 stable | Excl 2026-11-28: n=82, +3.83c, p=0.282; 33 games | Still date-fragile, not confirmed |
| `opp_b2b=opp_b2b` (GB200-009) | n=204, 93.14%, 88.15%, **+4.99c** | 0.0206 / 0.0294 | 2/2 stable | Excl 11-28: n=105? n=85, +3.42c, p=0.329; 29 games | Still date-fragile, not confirmed |
| `band 86-89 & opp_b2b` (GB200-009) | n=46, 97.83%, 87.11%, **+10.72c** | 0.0001 / 0.0137 | 2/2 stable | Excl 11-28: n=20, +8.15c, p=0.114; 21 games | Small; drops below significance without 11-28 |
| `band 83-86 & b2b` (GB200-009) | n=38, 97.37%, 84.05%, **+13.32c** | 0.0001 / 0.0112 | 1/1 unstable | Excl 11-28: n=17, all hit, +15.76c; 25 games | Tiny, not fold-stable |
| New `any_b2b_game=yes` | n=302, 92.38%, 87.91%, **+4.47c** | 0.0142 / 0.0167 | 2/2 stable | Excl 11-28: n=174, +3.53c, p=0.159; 42.4% of rows on 11-28 | Same date-driven pattern |
| New `three4_own=yes` | n=185, 94.05%, 87.97%, **+6.09c** | 0.0029 / 0.0089 | 3/3 stable | Excl 11-28: n=84, +4.96c, p=0.076; 54.6% rows on 11-28; 173/185 props; historical fs **opposite sign** | Discovery signal, not robust |
| Prior role `l10_mean>=1` (009-R1) | n=69, 94.20%, 86.52%, **+7.68c** | 0.0070 / 0.0356 | unstable (1/3? H1/H2 split) | H1 n=49 +10.10c vs H2 n=20 +1.75c (p=0.79); 68/69 points; rest 3+ n=22 +4.05c p=0.51; non-three4 n=58 +6.52c p=0.047 | Not fold-stable; H2 fade |
| Prior role `l10_rate 0.7–0.9` (009-R1) | n=154, 92.21%, 87.18%, **+5.03c** | 0.0266 / 0.0341 | 3/3 stable | H1 n=85 +4.21c (p=0.21) / H2 n=69 +6.04c (p=0.047); points n=88 +5.98c; non-points n=66 +3.77c; non-three4 n=135 +5.20c p=0.018 | Most consistent role hint; still below BH and no holdout coverage |
| Prior role `band 90-95 & l10_rate 0.7–0.9` | n=43, all hit, 91.60%, **+8.40c** | 0.0000 / 0.0230 | 2/2 stable (15 games) | 6 dates, max date share 41.9% (2026-12-21); leave-one-date +8.24..+8.64c | All-hit small cell; date-concentrated |
| Prior role `l5_min <15` | n=87, 93.10%, 88.69%, +4.41c | 0.1498 / 0.1498 | unstable | H1 +3.07c / H2 +5.93c; 30 games | Weak |
| Prior role `l5_min 20+` | n=145, 87.59%, 88.71%, **-1.12c** | 0.7261 / 0.7261 | unstable | H1 -1.52c / H2 -0.33c | No edge; high-minute legs slightly negative |
| Prior role `n_prior 20–30` | n=195, 90.77%, 87.51%, +3.26c | 0.1151 / 0.1151 | stable | H1 +2.63c / H2 +6.96c; 39 games | Weak, not significant |

## Supporting family detail

### Family 2 — real ticket minutes/role probe (Dec 2–27 2026)

- **Universe:** `real_legs_preholdout.jsonl` NHL, ask 80–95%, dedup ticker, non-void hit: **621 legs, 71 games, 12 dates (2026-12-02..12-27)**. **Overlaps discovery dates — not independent and not holdout.** Market mix: KXNHLPTS 311, KXNHLGOAL 155, KXNHLAST 63, KXNHLTOTAL 42, KXNHLSPREAD 37, KXNHLTEAMTOTAL 10, KXNHLGAME 3. Role/minutes fields non-null on 504 rows.
- **Baseline:** hit 89.05% vs price 88.16% (**+0.89c**, p2=0.5531; 71 games).
- **Top new role/schedule cells (discovery, not BH):** `roadtrip=road2+ & l10_rate 0.7–0.9` n=47, all hit, +12.36c, p_cons=0.0032, 23 games, 3/3 folds; `l5_18<18 & l10_rate 0.7–0.9` n=76, 97.37% vs 87.28%, +10.09c, p_cons=0.0050, 37 games, 3/3 folds; `opp_b2b_s=no & l10_rate 0.7–0.9` n=130, 93.08%, +6.02c, p_cons=0.0368; `rest_diff=even & l10_rate 0.7–0.9` n=76, +7.71c, p_cons=0.0408; `l5_18<18 & l10_ppp 1–2` n=59, 96.61%, +8.32c, p_cons=0.0425; `pos=C` n=188, 91.97%, +4.37c, p_cons=0.0753. All are below BH q=0.10 on `p_cons` (827 variants).
- **Role-realization diagnostic (post-game):** misses did **not** have lower minutes than their l5 baseline (miss mean minutes **18.77** vs l5 **18.64**, +0.12; hits 17.85 vs 17.92, -0.07). L5-minute buckets are monotone in the wrong direction for high-minute legs: `<15` n=87 +4.41c; `15–17` n=122 +2.01c; `17–20` n=150 -0.30c; `20+` n=145 -1.12c. Share of rows where actual minutes <= l5-3: n=46, 91.3%, +2.35c, p=0.57. Role/minutes claims for misses are not supported; the signal is more about low-minute/utility roles than about “star minutes collapse”.
- **Blowout link:** props where subject team trailed by >=2: n=163, 95.09% vs 88.15%, **+6.94c**, p2=0.0001; led by >=2: n=146, 82.88%, **-5.52c**, p2=0.1399 (mean minutes 17.83 vs l5 18.47, -0.64); margin >=3: n=207, +4.43c, p2=0.0387. Post-game only.

### Family 3 — historical real-vig NHL legs (`fs_parlay_legs.parquet`)

- **Universe:** book_contract real-vig legs with `fair < ask`, 80–95%: **427 legs, 88 games**, seasons 2023-24 = 413, 2024-25 = 12, 2025-26 = 2 (effectively one season). **No holdout overlap and no 2026-27 season.**
- **Baseline:** hit 84.31% vs ask 88.10% (**-3.79c**, p2=0.0547; vs fair **+1.65c**). The ask-level deficit is mostly 2023-24 and partly selection/timing of this extract; fair edge is positive and small.
- **Key result — opposite sign to 2026:** `three4_own=yes` n=71, hit **73.24%** vs ask 87.90% (**-14.66c**, p2=0.0091, p_cons=0.0091, 2/2 folds stable, 22 gids; vs fair -9.00c; leave-one-gid -16.41..-12.00c). `three4_own=yes & b2b_bin=no` n=35, **-25.20c** p2=0.0089; `three4_own=yes & market=player_points` n=70, -13.69c; `four6_own=yes` n=78, -8.10c p2=0.1569; `rest_diff=tired` n=80, -5.58c p2=0.251. This directly conflicts with the +6.09c `three4_own=yes` in 2026 real legs; the historical sample says already-tired teams underperform their prices, not outperform.
- **Red-team of prior fs hints:** `pp_share>=0.5` n=118, 76.27% vs 85.07%, **-8.80c**, p2=0.0183, fair -3.56c, 60 games, 118/118 in 2023-24, leave-one-gid -9.61..-7.69c; `rate_prior>=2` n=233, 81.12%, **-6.31c**, p2=0.0151, fair -0.79c; `close_ml<0.45` n=64, 71.88% vs 88.80%, **-16.92c**, p2=0.0112, fair -10.86c, 14 games; `toi<16` n=84, -7.24c p=0.0815; `shifts 19-23` n=283, -5.61c p2=0.0280; `ga10 high` n=221, -5.66c p2=0.0252; `rest 2d` n=262, -5.59c p2=0.0393. None pass BH (534 variants, min p_cons=0.0089 vs BH threshold ~0.0002), and all are one-season 2023-24 artifacts.
- **Cross-check with real 2026:** prior fs hints point to *avoid* on high-PP-share, high-prior-rate, low-close-ML, low-TOI legs. In the 2026 real discovery rows these fields are absent or show different signs; role probe `l5_18<18` and `l10_rate 0.7–0.9` are **keep**-direction. They are not the same feature, but the disagreement reinforces that these are unstable across eras/universes.

### Family 4 — Kalshi NHL 85–95c pregame universe (supporting)

- **Universe:** `kalshi_legs_85_95.csv.gz` NHL, ask 85–95c, 2026-10-21..2026-12-26: **2,203 quotes, 373 games, 51 dates**; includes all three stat families (Points 1,059; Total 824; Spread 320). **Supporting only; no independent holdout.**
- **Baseline:** hit 89.24% vs ask 89.62% (**-0.38c**, p2=0.6348, 373 games). Spread quotes are all `side=no` (320/320), hit ~90.6%, about +2.4c; Points are ~-0.9c; Totals are ~-1c to -1.2c by side.
- **Top new rest interactions:** `Spread & any_four6_game & ask 85–88` n=50, all hit, +13.64c, p_cons=0.0013, 50 games, 3/3 folds; `any_four6_game & Spread` n=91, 97.80%, +9.20c, p_cons=0.0025; `team_four6=yes & Spread` n=65, 98.46%, +10.25c, p_cons=0.0058; `any_b2b_game=yes & Spread` n=70, 98.57%, +9.49c, p_cons=0.0061; `Total & any_b2b_game & ask 91–93` n=43, all hit, +7.56c, p_cons=0.0750. Cluster-only BH passes 34 (Bonferroni 17) — all-hit heavy; conservative BH 0 (622 variants).
- **Validation:** game-key rest join 100%; team attribution 62.6% overall (Points 100%, Spread 100%, Total 0% because totals are game-level). Totals rules therefore use game-level rest only. These Spread results overlap the real-leg game-market rest findings and are consistent in sign with 2026 real legs, but are not independent confirmation.
