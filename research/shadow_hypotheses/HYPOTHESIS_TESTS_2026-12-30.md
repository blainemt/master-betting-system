> **Manager Review Note (2026-12-30):** "0 of 12 passed" in this v1 run means **no effect larger than ~4.0–19.2 pp was found** (underpowered for 1–2 pp effects; taken legs only, mostly NBA). See **`HYPOTHESIS_TESTS_V2_2026-12-30.md`** for the pooled 6,076-leg (taken + skipped, all 5 active sports) continuous-feature, MDE, and hierarchical Empirical Bayes rerun.

# Shadow Hypothesis Tests (Strictly Pregame-Available Features, Pre-Holdout < 2026-12-28)

> **Mode:** SHADOW ONLY. **Holdout (`2026-12-28`–`2027-02-25`):** Untouched.
> **Method:** Evaluated on **ALL** pre-holdout taken legs (`research/leg_veto/pre_holdout_ge85.jsonl`, `n = 3,311`), never a miss-enriched sample. Every feature is strictly causal / pre-tip (prior-date box scores from `data/lake/` and `fetched_at < start_utc` from `snapshots.db`). Inference uses **game-clustered bootstrap 95% CIs & p-values**, chronological expanding-window OOS log-loss/Brier delta, and **Benjamini-Hochberg FDR (`alpha = 0.05`)** across all 12 tests.

## Headline Result

**0 of 12 pregame-only hypotheses passed BH-FDR (`alpha = 0.05`).** Every game-clustered 95% confidence interval straddles zero, and chronological OOS log-loss deltas are near zero (`|delta| <= 0.00013`). **No feature is promoted to live.** This confirms the manager review's warning: post-game box-score tags overstate pregame predictability, and the existing pre-tip model already absorbs coarse pregame signals.

## Results Table (Approved Test Order 1 → 4)

| Order | Hypothesis ID | Exposed / Sub (Games) | Hit % Exposed vs Unexposed | Diff, pp [95% Cluster CI] | Cluster p | BH q | BH Pass | OOS LL Delta | OOS Brier Delta |
|---:|---|---:|---:|---|---:|---:|---|---:|---:|
| 1 | `H1a_pretip_teammate_out_no` | 52 / 514 (12g) | 94.23% vs 91.77% | +2.46 [-7.4, 8.1] | 0.543875 | 0.944352 | **FAIL** | -0.00002 | 0 |
| 1 | `H1b_causal_min_volatility_no` | 317 / 1066 (73g) | 93.69% vs 91.32% | +2.37 [-1.4, 6.1] | 0.203263 | 0.944352 | **FAIL** | -0.00005 | -0.00001 |
| 1 | `H1c_causal_low_min_role_yes` | 112 / 864 (56g) | 88.39% vs 90.43% | -2.03 [-10.2, 4.8] | 0.58856 | 0.944352 | **FAIL** | 0.00006 | 0.00001 |
| 2 | `H2a_causal_blowout_spread_yes` | 320 / 1008 (48g) | 90.31% vs 89.68% | +0.63 [-3.4, 5.0] | 0.768585 | 0.944352 | **FAIL** | 0.00001 | 0 |
| 2 | `H2b_causal_slow_pace_yes` | 336 / 1008 (44g) | 91.37% vs 89.14% | +2.23 [-1.7, 5.9] | 0.256192 | 0.944352 | **FAIL** | 0.00005 | 0.00001 |
| 2 | `H2c_causal_close_spread_ot_no` | 226 / 1215 (22g) | 92.04% vs 91.30% | +0.73 [-4.0, 5.0] | 0.75745 | 0.944352 | **FAIL** | 0.00001 | 0 |
| 2 | `H2d_altitude_venue_all` | 425 / 3311 (46g) | 89.88% vs 90.09% | -0.21 [-2.7, 2.8] | 0.884788 | 0.965223 | **FAIL** | 0.00001 | 0 |
| 3 | `H3a_causal_high_foul_rate_yes` | 221 / 864 (84g) | 89.59% vs 90.36% | -0.76 [-6.4, 5.0] | 0.78696 | 0.944352 | **FAIL** | 0.00004 | 0.00001 |
| 3 | `H3b_causal_ref_prior_miss_all_nba` | 743 / 1817 (37g) | 89.77% vs 91.43% | -1.66 [-4.7, 1.4] | 0.274474 | 0.944352 | **FAIL** | 0.00001 | 0 |
| 3 | `H3c_pretip_nhl_goalie_unconfirmed_or_backup` | 0 / 11 (0g) | — (too small) | — | 1 | 1 | **FAIL** | — | — |
| 4 | `H4a_causal_opp_3pt_defense_yes` | 34 / 191 (22g) | 85.29% vs 91.72% | -6.43 [-18.5, 8.3] | 0.3368 | 0.944352 | **FAIL** | 0.00013 | 0.00003 |
| 4 | `H4b_causal_opp_overall_defense_yes` | 387 / 1008 (94g) | 88.63% vs 90.66% | -2.03 [-6.9, 2.5] | 0.398644 | 0.944352 | **FAIL** | -0.00007 | -0.00001 |

## Honest Interpretation by Group

1. **Order 1 — Minutes Redistribution & Teammate Absences (`H1a`, `H1b`, `H1c`):** None passed. Confirmed pre-tip Out/Doubtful teammates on Dec 23–27 (`H1a`, n=52/514) actually hit **+2.46 pp higher** (94.23% vs 91.77%, p=0.544). Low causal prior-10g minutes (`H1c`, <24 min on NBA YES) was directionally negative (-2.03 pp, p=0.589) but noisy. *Data gap:* `snapshots.db` `injury_snapshot` starts Dec 23 UTC; Step 2 telemetry will accumulate forward pre-tip teammate-absence data.
2. **Order 2 — Pace & Blowout Risk (`H2a`, `H2b`, `H2c`, `H2d`):** None passed. Pregame expected blowout spread (`H2a`, +0.63 pp, p=0.769), slow causal pace (`H2b`, +2.23 pp, p=0.256), close OT spread (`H2c`, +0.73 pp, p=0.757), and altitude venues (`H2d`, -0.21 pp across all 3,311 legs, p=0.885) all showed null effects.
3. **Order 3 — Fouls, Referees & Goalies (`H3a`, `H3b`, `H3c`):** None passed. High causal prior-10g player foul rate (`H3a`, -0.76 pp, p=0.787) and causal prior-game ref crew miss rate (`H3b`, -1.66 pp across all 1,817 NBA legs with officials, p=0.274) were null. NHL pre-tip `goalie_snapshot` (`H3c`) had only 11 matched Dec 26–27 legs with 0 unconfirmed/backup flags (insufficient coverage before Dec 26).
4. **Order 4 — Defender Matchups (`H4a`, `H4b`):** None passed. Strong causal opponent 3P defense (`H4a`, -6.43 pp on NBA 3PM YES, n=34/191, CI `[-18.5, +8.3]`, p=0.337) and strong overall opponent defense (`H4b`, -2.03 pp, n=387/1,008, p=0.399, OOS LL `-0.00007`) are directionally consistent with the matchup hypothesis but underpowered / non-significant.

## Artifacts
- `research/shadow_hypotheses/run_pregame_hypothesis_tests.py`
- `research/shadow_hypotheses/pregame_hypothesis_results.json`
- All 12 tests logged in `research/leg_veto/multiple_testing_ledger.jsonl`.
