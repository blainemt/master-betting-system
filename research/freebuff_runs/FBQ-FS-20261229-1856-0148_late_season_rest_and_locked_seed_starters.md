# FBQ-FS-20261229-1856-0148 — NFL late-season rest and locked-seed starters: player prop hit rates, market line adjustment, open-to-close line movement, near-miss lines, and inverse side

**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`; high confidence for NO EDGE).
**Study:** FBQ-FS-20261229-1856-0148 (independent refill replication with extensions; focus sport NFL).
**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26 for fitting. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push. No existing git-tracked study report was overwritten.

**Strongest counterargument first:** the core mechanism is real and large. In weeks 17–18, `seed_locked` starters lose **35.9 pp** of snap share and **31.0 pp** of played rate versus alive starters (game-cluster 95% CI [-47.476%, -24.016%], p<0.001). Official-report Out/Doubtful starters did not play at all in W17–18 (mean snap share 0.000), unlike practice "rest" text. The broader testable prop cells point in the expected direction (`clinched_not_locked` starter-under: 58.3% hit, +7.9 pp vs fair, +4.3% post-fee ROI, n=120). But the core `seed_locked` class has only **4 prop legs** in 2023–2025 real-vig consensus (3 starter/backup/other legs in the registered cells: n=2 starter-under, n=1 backup-over, n=1 other-over), no cell survives Benjamini-Hochberg or the price-matched placebo, **official Out/Doubtful prop legs are absent (0 rows)** because books pull those lines, and walk-forward models do not beat the market. Near-miss losses are common (22.1% of legs) and the inverse side wins 100% of them by construction, but that is a post-game-selected mechanical diagnostic, not a tradable edge; every pregame-observable inverse rule loses after the real ask and taker fee.

## 1. Data, coverage, and validation

- **Schedules / lock states (2012–2026):** REG schedules from nflverse; pre-kickoff clinch / seed-lock / eliminated state built by scenario enumeration over remaining games in weeks 17–18 (29 `seed_locked` team-weeks 2012–2026; 322 `nothing_to_play` team-weeks; W18 exists only from 2021). Tiebreakers: win% + division% + conference% + point differential (approximate, not full NFL rules).
- **Snap/stat panel (2013–2026, strictly-prior features):** 148,481 player-weeks (77 columns); 11,815 W17–18 locked-state player-weeks with snap data. Roles come from strictly prior 5-week snap share (starter, backup, other). Added fields: official injury report status (`Out`/`Doubtful`/`Questionable`/DNP) and `official_out_or_doubtful`.
- **Historical prop lines (2023–2025):** real-vig `consensus_main` main lines from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet` (median of ≥4 books, vig 1%–15%), joined to outcomes by ET `slate_date_et` and `game_id`; **11,771 matched legs** (2023, 2024, 2025; receptions 5,657; reception yards 4,285; rush yards 1,829). No `translated_main_fair` / synthetic-ask rows; 0 integer-line legs (pushes excluded).
- **Open-to-close line movement extension:** computed on events with ≥2 snapshot timestamps and ≥4 books at each snapshot; 204 of 857 W17–18 locked-state legs (1,791 legs overall) have an open-to-close line move (`close_line - open_line`).
- **W17–18 locked-state prop legs:** 857 legs in 2023–2025 real-vig consensus; `seed_locked` subset is tiny (**4 legs**; all 4 fell in the 35–70c band on both sides, giving 6 starter/backup/other side-rows).
- **Official report-status extension:** W17–18 locked-state prop legs had **0 Out/Doubtful rows** and 39 Questionable rows; 4 Questionable legs were clinched-not-locked starter-under in the 35–70c band. This confirms books withdraw lines for Out/Doubtful players.
- **Kalshi / F3 coverage audit (derived files only, read-only):** `quote_time_log` has 624 snapshots and **18 ET dates** 2026-12-03..2026-12-26 with **565,138** matched pregame leg rows (global 15+ dates / 23k+ legs gate = **True**). NFL series seen are only KXNFLSPREAD (86,724), KXNFLTOTAL (64,258), KXNFLGAME (6,764); **Kalshi NFL prop rows in quote_time_log = 0**. `results.jsonl` has 35,508 lines, 35,017 settled, **32,063 finalized Dec-2026 rows over 23 dates**, and **0 settled KXNFL rows**. `snapshots.db` was not opened per the hard no-SQLite rule. NFL-prop F3 is **INCONCLUSIVE**; historical pricing uses real-vig consensus ask plus the exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity (not a real Kalshi-ask claim).
- **Strict walk-forward splits:** season expanding window 2023 → 2024 and 2023–24 → 2025. Train/test game overlap = 0; all train kickoffs strictly before test kickoffs. Features are strictly prior (rolling stats use `shift(1)`; lock state uses only pre-week results; no future information). All joins use ET `slate_date_et` / `game_id`; no raw UTC slicing. Fitting data are dated ≤ 2026-12-26; 2026 week 17/18 context is descriptive only.

## 2. Mechanism: snap share and stats collapse only for seed-locked starters

Weeks 17–18, 2013–2025 (season baseline W10–16 starters mean snap share 0.689, played rate 0.906):

| Lock class | Role | n | Mean snap share | Played rate | Share snap ≤50% |
|---|---|---:|---:|---:|---:|
| seed_locked | starter | 115 | 0.313 | 0.591 | 72.2% |
| clinched_not_locked | starter | 714 | 0.625 | 0.868 | 29.4% |
| eliminated | starter | 1,214 | 0.636 | 0.848 | 26.4% |
| alive | starter | 818 | 0.672 | 0.901 | 23.7% |
| seed_locked | backup | 92 | 0.421 | 0.761 | 56.5% |
| clinched_not_locked | backup | 563 | 0.377 | 0.829 | 69.6% |
| eliminated | backup | 1,054 | 0.368 | 0.749 | 65.2% |
| alive | backup | 678 | 0.389 | 0.855 | 63.9% |
| seed_locked | other | 253 | 0.245 | 0.522 | 76.7% |
| clinched_not_locked | other | 1,571 | 0.120 | 0.433 | 93.3% |
| eliminated | other | 2,959 | 0.096 | 0.368 | 94.6% |
| alive | other | 1,784 | 0.091 | 0.372 | 95.2% |

- Starter `seed_locked` vs `alive`: snap share difference **-35.9 pp** (95% CI [-47.5%, -24.0%], p=0.0000); played rate difference **-31.0 pp** (CI [-45.2%, -17.5%]); vs W10–16 baseline snap share difference **-37.6 pp** (CI [-49.1%, -25.6%]).
- **Starter stat collapse (`seed_locked` vs alive means; game-cluster 95% CI):**
  - receptions: 1.24 vs 2.49 (diff -1.24, CI [-1.70, -0.74], p=0.0000).
  - targets: 1.81 vs 3.69 (diff -1.88, CI [-2.54, -1.15], p=0.0000).
  - receiving_yards: 12.09 vs 28.79 (diff -16.70, CI [-21.59, -11.37], p=0.0000).
  - rushing_yards: 3.85 vs 14.62 (diff -10.76, CI [-13.63, -7.50], p=0.0000).
  - carries: 0.91 vs 3.06 (diff -2.14, CI [-2.70, -1.49], p=0.0000).
  - passing_yards: 16.68 vs 38.13 (diff -21.45, CI [-30.67, -11.29], p=0.0000).
  - anytime_td: 0.13 vs 0.22 (diff -0.09, CI [-0.15, -0.02], p=0.0053).
- **Backup volume does not rise:** backup snap share on `seed_locked` teams is 0.421 vs 0.389 for alive (+3.2 pp). The deep-depth "other" role absorbs snaps: 0.091 → 0.245. This explains weak backup-over legs.
- **Rest flag caveat:** injury-report "rest" text exists in 2021–2025 and flags practice rest, not game-day inactive/Out. Official report status extension: among W17–18 `seed_locked` starters, Out/Doubtful rate is 17.4% (n=20/115), and those Out/Doubtful players had mean snap share 0.000 and played rate 0.000; Questionable rate is 3.5%, DNP 12.2%.

## 3. Registered prop-leg hit rates vs market price, and extensions

B1 = real-vig consensus close no-vig fair; ask = real-vig consensus ask (fee sensitivity shown post-fee with the exact Kalshi taker fee). Price band 35–70c. All 29 variants below are counted in the ledger (including 0-row and n<30 extension cells); min n for BH = 30.

| Look | n | Hit | Fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q | Insuff. n |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| seed_locked_starter_under | 2 | 50.000% | 0.506 | 0.540 | -0.62 | -9.18% | [-9.177%, -9.177%] | 1.000 | Y |
| seed_locked_backup_over | 1 | 100.000% | 0.500 | 0.535 | +50.00 | +79.77% | [+79.766%, +79.766%] | 1.000 | Y |
| clinched_not_locked_starter_under | 120 | 58.333% | 0.504 | 0.537 | +7.94 | +4.30% | [-11.571%, +19.960%] | 1.000 | N |
| clinched_not_locked_backup_over | 66 | 56.061% | 0.491 | 0.524 | +6.98 | +2.61% | [-21.365%, +34.242%] | 1.000 | N |
| eliminated_starter_under | 222 | 52.703% | 0.502 | 0.535 | +2.49 | -5.31% | [-18.393%, +9.357%] | 1.000 | N |
| eliminated_backup_over | 97 | 41.237% | 0.494 | 0.527 | -8.16 | -24.69% | [-47.366%, -2.842%] | 1.000 | N |
| alive_starter_under | 173 | 54.335% | 0.508 | 0.542 | +3.53 | -2.18% | [-14.281%, +9.064%] | 1.000 | N |
| alive_backup_over | 105 | 51.429% | 0.493 | 0.526 | +2.16 | -5.69% | [-20.234%, +9.743%] | 1.000 | N |
| late_rest_starter_under | 13 | 38.462% | 0.498 | 0.531 | -11.34 | -31.87% | [-100.000%, +25.081%] | 1.000 | Y |
| late_rest_backup_over | 7 | 28.571% | 0.508 | 0.542 | -22.18 | -53.10% | [-100.000%, +23.541%] | 1.000 | Y |
| seed_locked_other_over | 1 | 100.000% | 0.497 | 0.533 | +50.26 | +80.53% | [+80.530%, +80.530%] | 1.000 | Y |
| clinched_not_locked_other_over | 13 | 53.846% | 0.471 | 0.503 | +6.75 | +3.98% | [-36.944%, +53.754%] | 1.000 | Y |
| eliminated_other_over | 31 | 32.258% | 0.479 | 0.511 | -15.66 | -40.67% | [-74.597%, -1.129%] | 1.000 | N |
| alive_other_over | 25 | 48.000% | 0.486 | 0.518 | -0.62 | -12.09% | [-51.952%, +32.515%] | 1.000 | Y |
| late_rest_other_over | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 | Y |
| seed_locked_starter_under_line_ge_prior | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 | Y |
| clinched_not_locked_starter_under_line_ge_prior | 60 | 58.333% | 0.511 | 0.545 | +7.20 | +3.49% | [-22.891%, +29.478%] | 1.000 | N |
| eliminated_starter_under_line_ge_prior | 96 | 59.375% | 0.512 | 0.546 | +8.13 | +4.73% | [-14.978%, +24.561%] | 1.000 | N |
| alive_starter_under_line_ge_prior | 71 | 47.887% | 0.525 | 0.560 | -4.60 | -16.45% | [-33.398%, +1.782%] | 1.000 | N |
| nothing_to_play_starter_under_line_ge_prior | 156 | 58.974% | 0.512 | 0.546 | +7.77 | +4.25% | [-12.182%, +19.894%] | 1.000 | N |
| nothing_to_play_starter_under_line_dropped_ge1 | 114 | 49.123% | 0.494 | 0.526 | -0.24 | -10.75% | [-25.351%, +5.077%] | 1.000 | N |
| seed_locked_starter_under_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 | Y |
| clinched_not_locked_starter_under_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 | Y |
| eliminated_starter_under_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 | Y |
| nothing_to_play_starter_under_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 | Y |
| clinched_not_locked_starter_under_questionable | 4 | 75.000% | 0.505 | 0.539 | +24.46 | +36.05% | [-9.934%, +82.040%] | 1.000 | Y |
| nothing_to_play_starter_under_open_to_close_down | 18 | 66.667% | 0.511 | 0.545 | +15.52 | +16.18% | [-32.437%, +58.741%] | 1.000 | Y |
| clinched_not_locked_starter_under_open_to_close_down | 3 | 66.667% | 0.478 | 0.509 | +18.83 | +20.71% | [-100.000%, +81.064%] | 1.000 | Y |
| nothing_to_play_starter_under_open_to_close_flat_up | 73 | 54.795% | 0.504 | 0.538 | +4.36 | -2.53% | [-20.266%, +17.597%] | 1.000 | N |

- No registered look survives BH (min q = 1.000; min hit-vs-fair q = 1.000). `clinched_not_locked_starter_under` (n=120, hit 58.3%, +7.9 pp vs fair, +4.3% post-fee ROI) has a game-cluster CI crossing zero and placebo p=0.339; `eliminated_backup_over` is negative (n=97, ROI −24.7%, placebo p=0.043 in the wrong direction).
- Extension cells: official Out/Doubtful looks have n=0 (books pull those lines); `clinched_not_locked_starter_under_questionable` n=4; open-to-close moved-down starter-under (`nothing_to_play`) n=18, hit 66.7%, ROI +16.2%, CI [−32.4%, +58.7%], insufficient n; flat/up n=73, ROI −2.5%, q=1.0. None are certifiable.

## 4. Near-miss lines and their inverse side (diagnostic + pregame rule)

Half-point lines: over-loss near-miss = `actual = line − 0.5`; under-loss near-miss = `actual = line + 0.5`. Pushes excluded in prep (0 integer-line legs). The inverse side at the same line wins 100% of near-miss rows by construction; these rows are selected after the final stat is known and are **diagnostics only**, excluded from EDGE claims and from the formal BH family.

| Scope | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Inverse cond. post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| all_hist_2023_2025 | 11,771 | 22.09% | 23.22% | 20.91% | 2600 | +82.18% |
| season_2023 | 4,027 | 19.62% | 19.61% | 19.62% | 790 | +82.43% |
| season_2024 | 3,879 | 24.90% | 27.93% | 21.75% | 966 | +82.38% |
| season_2025 | 3,865 | 21.84% | 22.14% | 21.49% | 844 | +81.71% |
| w17_18_locked_state_all | 857 | 21.47% | 20.65% | 22.42% | 184 | +83.10% |
| market_player_receptions | 5,657 | 41.38% | 43.50% | 39.13% | 2341 | +82.40% |
| market_player_reception_yds | 4,285 | 4.08% | 3.82% | 4.35% | 175 | +80.29% |
| market_player_rush_yds | 1,829 | 4.59% | 4.75% | 4.42% | 84 | +79.98% |

**Pregame-observable inverse rule R1** (strictly prior played-game stat = today's line − 0.5 → bet under; = today's line + 0.5 → bet over; real ask; price band 0.10–0.90; cluster bootstrap):

| Cell | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| prior_game_nm_inverse_all_hist | 2602 | 51.922% | 0.506 | 0.539 | +1.36 | -7.27% | [-10.531%, -4.044%] | 1.000 |
| prior_game_nm_inverse_w17_18 | 209 | 50.718% | 0.510 | 0.545 | -0.33 | -9.19% | [-20.556%, +2.034%] | 1.000 |
| prior_game_nm_inverse_w17_18_locked | 136 | 52.206% | 0.512 | 0.547 | +0.96 | -7.65% | [-22.478%, +8.969%] | 1.000 |
| prior_game_nm_inverse_w17_18_starter_locked | 81 | 53.086% | 0.508 | 0.542 | +2.30 | -4.68% | [-24.400%, +17.272%] | 1.000 |
| prior_game_nm_inverse_w17_18_clinched_starter | 25 | 40.000% | 0.496 | 0.530 | -9.62 | -29.21% | [-58.993%, +4.507%] | 1.000 |
| prior_game_nm_inverse_w17_18_other_locked | 12 | 41.667% | 0.540 | 0.576 | -12.29 | -37.04% | [-85.282%, +4.992%] | 1.000 |
| prior_game_nm_inverse_late_rest_news | 42 | 54.762% | 0.499 | 0.533 | +4.83 | +1.06% | [-30.251%, +31.014%] | 1.000 |
| prior_game_nm_inverse_w17_18_market_receptions | 124 | 51.613% | 0.514 | 0.548 | +0.25 | -8.90% | [-24.646%, +8.570%] | 1.000 |
| prior_game_nm_inverse_w17_18_market_rec_yds | 10 | 50.000% | 0.501 | 0.534 | -0.06 | -10.05% | [-80.182%, +59.318%] | 1.000 |
| prior_game_nm_inverse_w17_18_market_rush_yds | 2 | 100.000% | 0.499 | 0.529 | +50.13 | +81.63% | [+80.872%, +82.391%] | 1.000 |
| prior_game_nm_inverse_w17_18_backup_locked | 43 | 53.488% | 0.514 | 0.548 | +2.12 | -5.06% | [-30.400%, +17.801%] | 1.000 |
| prior_game_nm_inverse_w17_18_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.000 |

- No inverse rule cell is BH-significant (min q = 1.000). New extension slices (receptions n=124, rec_yds n=10, rush_yds n=2, backup-locked n=43, official-out n=0) are also negative/insignificant. The 100% inverse-conditional diagnostic must not be read as an exploitable signal.

## 5. Market line adjustment and open-to-close line movement

Consensus main line minus strictly-prior 5-week average of the same stat; negative = market already lowered the line relative to recent production.

| Lock class | Role | n | Mean line−prior5 | 95% CI (game) | Share line ≥ prior |
|---|---|---:|---:|---|---:|
| seed_locked | starter | 2 | -21.60 | [-21.60, -21.60] | 0.0% |
| seed_locked | backup | 1 | +20.30 | [+20.30, +20.30] | 100.0% |
| seed_locked | other | 1 | +35.70 | [+35.70, +35.70] | 100.0% |
| clinched_not_locked | starter | 120 | -0.64 | [-1.96, +0.43] | 50.0% |
| clinched_not_locked | backup | 66 | -0.20 | [-2.03, +1.59] | 50.0% |
| clinched_not_locked | other | 13 | +6.65 | [+2.26, +13.88] | 92.3% |
| eliminated | starter | 222 | -2.05 | [-2.99, -1.08] | 43.2% |
| eliminated | backup | 97 | +0.76 | [-0.82, +2.30] | 64.9% |
| eliminated | other | 31 | +5.38 | [+2.45, +9.32] | 83.9% |
| alive | starter | 173 | -1.85 | [-2.86, -0.97] | 41.0% |
| alive | backup | 106 | +1.59 | [-1.01, +4.76] | 60.4% |
| alive | other | 25 | +8.60 | [+3.91, +13.88] | 76.0% |

- W10–16 alive starter baseline: n=2,800, mean line−prior5 -1.99, share line≥prior 40.3%. `seed_locked` starter legs (n=2) show mean -21.60 vs alive -1.85; insufficient N (<30), no test performed.
- **Open-to-close line movement extension** (events with ≥4 books at open and close; `line_move = close_line - open_line`, negative = line dropped):

| Lock class | Role | n | Mean line move | Share moved down ≥0.5 | Share moved up ≥0.5 |
|---|---|---:|---:|---:|---:|
| seed_locked | starter | 2 | -5.00 | 100.0% | 0.0% |
| clinched_not_locked | starter | 28 | +0.32 | 10.7% | 28.6% |
| clinched_not_locked | backup | 9 | +1.33 | 0.0% | 33.3% |
| eliminated | starter | 61 | -0.11 | 21.3% | 16.4% |
| eliminated | backup | 29 | +0.10 | 13.8% | 24.1% |
| eliminated | other | 6 | +0.67 | 0.0% | 33.3% |
| alive | starter | 44 | +0.02 | 18.2% | 18.2% |
| alive | backup | 20 | +0.45 | 5.0% | 20.0% |
| alive | other | 5 | +0.30 | 0.0% | 20.0% |

- Open-to-close test `seed_locked` vs alive starter: n=2 vs 44; mean move -5.00 vs +0.02; insufficient N (<30). The market already adjusts the line; no tradable residual is shown.

## 6. Walk-forward models, calibration, and OOS results

Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close no-vig fair; B1 ask shown for fee context; B2 = Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; 0 settled KXNFL outcomes). Features: line, strictly prior 5-week usage/stat averages, prior-game stat minus line, spread, total, week, rest flags, role, position, market, lock class, official report flags, open-to-close line move.

| Scope | Model | OOS n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs fair | ECE(10) | Cal slope |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| W17–18 | glm | 691 | 0.25033 | 0.24697 | 0.25071 | -1.36% | 0.0544 | 0.20 |
| All legs | glm | 7,744 | 0.25024 | 0.24680 | 0.24910 | -1.39% | 0.0294 | 0.22 |
| W17–18 | lgbm | 691 | 0.25044 | 0.24697 | 0.25071 | -1.40% | 0.0543 | 1.02 |
| All legs | lgbm | 7,744 | 0.25031 | 0.24680 | 0.24910 | -1.42% | 0.0293 | 0.28 |
| W17–18 | nb | 691 | 0.24881 | 0.24697 | 0.25071 | -0.74% | 0.0528 | 0.42 |
| All legs | nb | 7,744 | 0.25046 | 0.24680 | 0.24910 | -1.48% | 0.0285 | 0.10 |
| W17–18 | market_fair | 691 | 0.24697 | 0.24697 | 0.25071 | +0.00% | 0.0407 | 0.26 |
| All legs | market_fair | 7,744 | 0.24680 | 0.24680 | 0.24910 | +0.00% | 0.0189 | 0.30 |
| W17–18 | market_ask | 691 | 0.25071 | 0.24697 | 0.25071 | -1.52% | 0.0735 | 0.25 |
| All legs | market_ask | 7,744 | 0.24910 | 0.24680 | 0.24910 | -0.93% | 0.0523 | 0.28 |

- Models do not beat the market close fair; NB2 is slightly better than the consensus ask on W17–18 (Brier 0.24881 vs ask 0.25071) but its ROI is still negative. Calibration slopes are well below 1 (shrunk predictions), ECE ≈ 0.053–0.054 on W17–18 vs market fair 0.041.
- OOS strategy looks on W17–18 (3 models × 3 strategies = 9 cells): no BH-significant look (min q=0.864). Best cells are small-n positive ROI (`hyp_side_edge5`: GLM n=33 ROI +12.5%, LGBM n=30 ROI +17.3%) with CIs crossing zero; all-sides edge5 is negative.
- **Canonical OOS hypothesis slice (n=453 rows / 40 games / 11 ET dates 2024-12-25..2026-01-04, hit 53.42%, mean ask 0.532):**

| Model | n | Brier model | Brier market ask | Skill vs ask | ECE | ROI pre-fee | ROI post-fee [bootstrap 95%] | p(ROI≤0) | Blind gate |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| GLM | 453 | 0.25140 | 0.24476 | -2.71% | 0.0439 | +0.13% | -3.58% [-12.48%, +4.80%] | 1.000 | REPRO_OK_NO_EDGE / CLEAN |
| LightGBM | 453 | 0.25037 | 0.24476 | -2.29% | 0.0364 | +0.13% | -3.58% [-12.48%, +4.80%] | 1.000 | REPRO_OK_NO_EDGE / CLEAN |
| NB2 count | 453 | 0.24948 | 0.24476 | -1.93% | 0.0425 | +0.13% | -3.58% [-12.48%, +4.80%] | 1.000 | REPRO_OK_NO_EDGE / CLEAN |

- **Frozen evaluator (`frozen_evaluator/1.0.1`):** all 3 canonical rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates. Canonical SHA-256: `a66719a7a8513ee388821195baa52422611b7fc931e3ae5b1413e910a34ccf92`.
- **Blind recompute (`blind_recompute.py`):** all 3 **`REPRO_OK_NO_EDGE`**, `reproduction_ok=true`, `promotion_edge=FAIL`, 0 numeric mismatches, split CLEAN (dates 2024-12-25..2026-01-04).
- Raw canonical prediction parquet dumps (`canonical_oos_side_rows.parquet`, `oos_w17_18_legs.parquet`) were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not EDGE winners); canonical SHA-256 recorded in `fbq_fs_20261229_1856_0148_work/canonical_sha256.txt`.

## 7. Live 2026 week 17/18 context (descriptive; not used for fitting)

- Schedule on disk: W17 slate 2026-12-31..2027-01-04 (16 games); W18 slate 2027-01-10 (16 games). Run-date lock states use all completed W16 games through 2026-12-28; strict-cutoff lock states mask games dated after 2026-12-26.
- **Run-date 2026 lock counts:** {'W17|alive': 7, 'W17|clinched_not_locked': 9, 'W17|eliminated': 16, 'W18|alive': 5, 'W18|clinched_not_locked': 8, 'W18|eliminated': 16, 'W18|seed_locked': 3}.
- **Strict-cutoff (fitting rules) 2026 lock counts:** {'W17|alive': 7, 'W17|clinched_not_locked': 9, 'W17|eliminated': 16, 'W18|alive': 4, 'W18|clinched_not_locked': 9, 'W18|eliminated': 17, 'W18|seed_locked': 2}.
- **2026 W18 provisional `seed_locked` teams:** ['BUF', 'CIN', 'SF'] (W17 unplayed, provisional; differs from the earlier 2026-12-28 snapshot as W16 completed).
- **Injuries 2026 W16 official report status counts (latest nflverse file):** {'None': 190, 'Out': 90, 'Questionable': 60, 'Doubtful': 3}.
- **Kalshi NFL prop asks on disk for 2026 W17/W18:** none (0 NFL prop rows in quote_time_log; `snapshots.db` not opened; 0 settled KXNFL outcomes). Live ladder snapshot is not available for NFL props.

## 8. Leakage checks, multiplicity, and guardrails

- **Leakage checks:** strictly prior rolling features (`shift(1)`); lock states from pre-week standings only; chronological season folds with zero shared game IDs and all train kickoffs < test kickoffs; pregame-only consensus lines (hours_before_commence ≥ 0); ET slate dates; holdout max 2026-12-26 for fitting; 2026 context descriptive only; 0 synthetic-ask rows; official report status from the injury report only (no game-day inactive leakage).
- **Multiple testing:** `multiple_testing_ledger.csv` has **132 rows** across 9 families: {'registered_prop_look': 29, 'price_matched_placebo': 23, 'near_miss_diagnostic': 20, 'near_miss_inverse_pregame_rule': 12, 'market_line_adjustment_diagnostic': 12, 'official_status_diagnostic': 12, 'walk_forward_model_strategy': 9, 'line_movement_diagnostic': 9, 'walk_forward_model_calibration': 6}. **Formal family size = 73** (diagnostic and calibration rows listed with blank p and excluded from BH); global BH q ≤ 0.05 count = **0**; min BH q = 1.000; min Holm p = 1.000. Every tested variant is counted (including 0-row and n<30 extension cells).
- **Guardrails:** no synthetic-ask ROI claim (real-vig consensus ask + Kalshi taker fee sensitivity only); no maker claim (taker/consensus only, so maker_fill_simulator not required); no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit/push; no existing git-tracked report overwritten.
- **F3 coverage:** quote_time_log global gate True (18 ET dates, 565,138 matched pregame legs); NFL prop rows = 0; results.jsonl Dec-2026 finalized = 32,063 over 23 dates; settled KXNFL = 0. NFL prop F3 is inconclusive; historical real-vig consensus is the pricing test.

## 9. Limitations and next branch

- The core `seed_locked` starter-under / backup-over leg class is nearly unobservable in historical player-prop markets (books pull resting/Out starter lines; only 4 `seed_locked` prop legs in 2023–2025 consensus, 0 Out/Doubtful prop legs). The mechanism is real, but prop-market mispricing cannot be certified from this data.
- Backup volume does not absorb the vacated snaps; deep-depth "other" does, but after the real ask and taker fee other-over is not profitable (`eliminated_other_over`: n=31, 32.3% hit, −40.7% post-fee ROI, CI [−74.6%, −1.1%]).
- Open-to-close line movement data are available for only 204 of 857 W17–18 locked legs and just 2 seed-locked starter legs, too thin to test the rest-shock line move directly; the broader direction is consistent with market adjustment.
- Near-miss inverse-conditional ROI is 100% by construction and post-game selected; pregame-observable inverse rules fail fees. No tradable near-miss edge.
- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for 2026 W17 (slate Dec 31–Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over / deep-depth alt-line YES; alternatively test team-level locked-seed lines (spread/total) where real Kalshi asks exist, because player-prop markets already de-list resting starters.

## 10. Artifacts and reproducibility

- Report: `research/freebuff_runs/FBQ-FS-20261229-1856-0148_late_season_rest_and_locked_seed_starters.md` (this file)
- Report JSON: `research/freebuff_runs/FBQ-FS-20261229-1856-0148_late_season_rest_and_locked_seed_starters.json`
- Multiple-testing ledger: `research/freebuff_runs/FBQ-FS-20261229-1856-0148_multiple_testing_ledger.csv` (also `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/multiple_testing_ledger.csv`)
- Prep script: `research/freebuff_runs/fbq_fs_20261229_1856_0148_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261229_1856_0148_compute.py`
- Finalize script: `research/freebuff_runs/fbq_fs_20261229_1856_0148_finalize.py`
- Full results JSON: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/results.json`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/calibration_bins.csv`
- Frozen evaluator evals: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/evals/eval_glm.json`, `eval_lgbm.json`, `eval_nb.json`
- Blind recompute: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/evals/blind_result_glm.json`, `blind_result_lgbm.json`, `blind_result_nb.json`, claims `blind_claims_glm.json`, `blind_claims_lgbm.json`, `blind_claims_nb.json`
- Coverage audit: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/inputs/coverage_audit.json`
- Live 2026 context: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/inputs/live_2026_context.json`
- Run logs: `research/freebuff_runs/fbq_fs_20261229_1856_0148_work/prep.log`, `agent37_run.log`, `compute_stdout.log`
- Experiment log (append-only): `research/freebuff_runs/experiment_log.jsonl`

**Disk hygiene:** raw nflverse downloads, intermediate study input parquets, Agent37 payload/output copies, and non-winner OOS prediction parquets (`oos_w17_18_legs.parquet`, `canonical_oos_side_rows.parquet`) were deleted after frozen_evaluator and blind_recompute finished (NO EDGE; no winner raw dumps kept). Shared input parquets were not modified or deleted. Existing git-tracked reports were not overwritten.
