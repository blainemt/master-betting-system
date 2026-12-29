# Live clock PMF fill of the 103 missing-PBP games

The strongest counterargument is that this still cannot beat a live ask, and clock versus ignore is still close to automatic late. n_ask=0 on every slice. Unresolved Q4 last-6, all 121 games: hit 0.0870 versus p_ignore 0.3856 versus p_clock 0.0953. The 94 newly scored games used `data/raw/grading/espn_nba_<gid>.json`, not the frozen SPEC path `data/raw/nba_v2/summary/<gid>.json`. Those grading files already existed on disk (mtime 2026-11-06 18:49 PT through 2026-11-29 07:29 PT). They were not fetched for this fill. They have the same ESPN plays/boxscore/header shape. On the previously scored games, period, clock, and participant ids matched the v2 summary on 26 of 27; the other game differed in one play's text only. That is still a second path, not the SPEC path. Rows are still conditioned on a later positive-minute box appearance, so this is not a test of whether the player plays. Do not promote. Do not rank live legs by p_clock. Do not call either p 90/90. This is not the production live p until it is this PMF formula.

94 of the 103 previously `missing_raw_summary` games now score. 9 still do not, and not because PBP is missing. All 9 are 2026-11-06 and have grading PBP and STATUS_FINAL, but they drop as `no_linked_candidate_pmf` under the same rule (no unique prediction player with a PMF for the candidate). They stay excluded. Gids: 401909287, 401909288, 401909289, 401909290, 401909291, 401909292, 401909293, 401909294, 401909295. `missing_raw_summary` is now 0. `bad_pbp_clock_order` is 0. The frozen clock-order rule was not relaxed. No PBP, PMF, or ask was invented.

The original 27 games still prefer `nba_v2/summary`. Their 16,420 rows match the previous csv on play_id, clock, remaining, current, final, y, p_ignore, p_clock, mean, sd, ticker, and line (0 mismatches). This fill does not change that sample.

**VERDICT_SUMMARY:** Exposed historical diagnostic, not held-out OOS, does not close CURRENT 4. Combined n=74,812 rows = 18,703 rungs × 4 snapshots, 121 games, 17 dates, n_ask=0. Hit 0.4057, p_ignore 0.5220, p_clock 0.4141, clock minus ignore Brier −0.04063, LL −0.11477. Fill-only n=58,392, 94 games, 12 dates, hit 0.4036, p_ignore 0.5217, p_clock 0.4140, Brier −0.04065, LL −0.11427. No promotion. Confidence: low.

On the 94 new games, PBP-text versus box still drops a large share of rungs under the same reconcile rule: +871 no positive-minute box, +828 threes mismatches, +642 points, +12 rebounds, +3 assists, of +16,954 unique rungs before those player checks (+14,598 scored). The scored rungs are still the ones that reconcile.

## Combined 121 games (27 v2 summary + 94 grading)

| Slice | n | games | Hit | Mean ignore | Mean clock | Δ Brier | Δ LL |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 74812 | 121 | 0.4057 | 0.5220 | 0.4141 | −0.04063 | −0.11477 |
| Current ≥ k | 16239 | 121 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |
| Unresolved | 58573 | 121 | 0.2409 | 0.3895 | 0.2517 | −0.05189 | −0.14658 |
| Unresolved Q1 | 17536 | 121 | 0.3661 | 0.3946 | 0.3716 | −0.01368 | −0.03875 |
| Unresolved Q2 | 15652 | 121 | 0.2898 | 0.3898 | 0.2993 | −0.02937 | −0.08415 |
| Unresolved Q3 | 13210 | 121 | 0.1585 | 0.3860 | 0.1802 | −0.06973 | −0.19877 |
| Unresolved Q4 last 6 | 12175 | 121 | 0.0870 | 0.3856 | 0.0953 | −0.11652 | −0.32554 |
| Fox current=0, ignore ≥ 0.80 | 1196 | 120 | 0.5736 | 0.8648 | 0.6170 | −0.12567 | −0.35746 |
| Fox Q1 | 639 | 120 | 0.7308 | 0.8679 | 0.7635 | −0.01879 | −0.07225 |
| Fox Q2 | 296 | 111 | 0.5439 | 0.8646 | 0.6033 | −0.10442 | −0.31700 |
| Fox Q3 | 148 | 86 | 0.2838 | 0.8572 | 0.3466 | −0.33133 | −0.89791 |
| Fox Q4 last 6 | 113 | 75 | 0.1416 | 0.8575 | 0.1786 | −0.51639 | −1.36840 |
| Points | 17032 | 121 | 0.3941 | 0.5189 | 0.3964 | −0.04413 | −0.12340 |
| Rebounds | 22476 | 121 | 0.4638 | 0.5693 | 0.4685 | −0.03833 | −0.10997 |
| Assists | 16884 | 121 | 0.4115 | 0.5147 | 0.4200 | −0.03797 | −0.10716 |
| Threes | 18420 | 121 | 0.3401 | 0.4739 | 0.3587 | −0.04263 | −0.11959 |

File and verify.py game-clustered 2,000-draw seed 20261129 percentile 95% intervals, combined. verify.py passed on all 74,812 rows, including PBP prefixes, box y, custody, and both probability formulas. All Brier [−0.04324, −0.03812], LL [−0.12179, −0.10754]. Unresolved Brier [−0.05482, −0.04893], LL [−0.15500, −0.13839]. Fox Brier [−0.15190, −0.09923], LL [−0.43502, −0.28263]. Point estimates in the tables were also independently recomputed from the csv and match results.json. I did not run a third bootstrap.

## Fill-only 94 games

Dates 2026-11-10, 11-11, 11-13, 11-14, 11-15, 11-18, 11-22, 11-23, 11-24, 11-25, 11-27, 11-28. No Nov 29. No event 401910059.

| Slice | n | games | Hit | Mean ignore | Mean clock | Δ Brier | Δ LL |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 58392 | 94 | 0.4036 | 0.5217 | 0.4140 | −0.04065 | −0.11427 |
| Unresolved | 45694 | 94 | 0.2379 | 0.3888 | 0.2512 | −0.05195 | −0.14603 |
| Unresolved Q1 | 13686 | 94 | 0.3639 | 0.3943 | 0.3713 | −0.01321 | −0.03752 |
| Unresolved Q2 | 12207 | 94 | 0.2868 | 0.3890 | 0.2985 | −0.02891 | −0.08265 |
| Unresolved Q3 | 10316 | 94 | 0.1561 | 0.3849 | 0.1792 | −0.06937 | −0.19654 |
| Unresolved Q4 last 6 | 9485 | 94 | 0.0821 | 0.3847 | 0.0951 | −0.11854 | −0.32923 |
| Fox | 952 | 93 | 0.5609 | 0.8636 | 0.6141 | −0.13546 | −0.38128 |
| Fox Q1 | 507 | 93 | 0.7258 | 0.8668 | 0.7621 | −0.01968 | −0.07593 |
| Fox Q2 | 233 | 84 | 0.5365 | 0.8635 | 0.6026 | −0.10721 | −0.32237 |
| Fox Q3 | 120 | 68 | 0.2583 | 0.8559 | 0.3460 | −0.35727 | −0.95827 |
| Fox Q4 last 6 | 92 | 58 | 0.1087 | 0.8561 | 0.1771 | −0.55577 | −1.46069 |

n_ask=0. Rest family on combined scored rows: 74,228 negative binomial, 584 Poisson. Pregame PMF versus moments tail mean abs gap 0.00465. Families v3_glm 35,304 rows, v3_glm_empirical 39,508.

Same frozen probability rule as the previous diagnostic. See SOURCE.md. SPEC.md in this directory is a copy of the frozen spec; the only code change is the grading fallback when v2 summary is absent, plus recording pbp_source, path, sha256, and mtime on custody. Original diagnostic files were not rewritten. Grading files were not copied into `nba_v2/summary`.

Next, still paper: n_ask stays 0 until a timestamped snapshot ask actually joins. Do not promote. Do not rank live legs by p_clock. Do not open Nov 29 live ticket settlements. The 9 Nov 6 games stay excluded unless a custodied prestart PMF join exists. Do not invent one.
