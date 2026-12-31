# GB200-015 R3 — NHL G_minutes_rest (minutes/role, rest, back-to-back, three-in-four, blowout)

**Lane:** GB200-015 (GB-200 zero-miss, NHL 80–95% legs) · **Sport:** NHL only (no cross-sport pooling) · **Pass:** Refill Pass 3
**Scope:** new pregame-knowable schedule/look-ahead dims, pregame blowout-model probability, model-vs-price gap, player prior-b2b TOI delta, cross-universe red-team of prior `pre_close10` and rest/look-ahead ideas. Research only; no bets, DB writes, or live changes.

## Summary
- **New variants tested this pass: 2,265** across 4 universes (real Kalshi ticket legs 688, role-probe legs 517, historical real-vig legs 507, Kalshi 85–95c pregame universe 553). All 2,265 have valid cluster-bootstrap p-values.
- **BH q=0.10 passes: 0. Bonferroni passes: 0** (combined Bonferroni α = 2.21e-5). Prior passes tested 10,025 rules; cumulative GB200-015 effort ≈ 12,290 variants.
- **Confirmed new rules: 0.** All 35 frozen candidate/reference rules were scored once on the untouched holdout (42 legs / 17 games, 2026-12-28/29): **0 CONFIRMED, 11 NOT CONFIRMED, 23 INCONCLUSIVE**. No rule cleared discovery BH, so no rule could be CONFIRMED under the pre-declared rule (BH + fold stability + same sign + holdout |edge| ≥ 0.5c).
- **Holdout baseline (NHL 80–95%):** n=42, 38 hits, hit=90.48%, mean price=90.31%, edge=+0.17c, p_cons=1.000, 17 games. Holdout mix: team_total 17, alt_spread 15, total 9, spread 1; 42/42 rows have pregame `p_blowout`.
- **Threshold-leakage correction (important):** in an earlier draft, `p_blowout_bin` cutoffs were computed as per-universe quantiles over frames that included holdout rows in memory. That produced 2 apparent Kalshi BH passes. We replaced those with fixed pregame cutoffs derived only from 2027 completed games (q40=0.4005, q70=0.4266; 625 completed games) and reran every scan and red-team check. **Both Kalshi BH passes disappeared** (0 BH in all families with fixed cutoffs), identifying them as quantile-threshold artifacts rather than a real blowout effect. The frozen rules and holdout evaluation use only the fixed cutoffs.
- **Blowout model caveat:** the pregame blowout logistic model (prior seasons → current, LOSO for 2024–2026) has validation AUC ≈ 0.485–0.503 and non-monotone quintiles. It does **not** discriminate blowouts; `p_blowout_bin=high` acts as a schedule-composition proxy, not a validated blowout forecast.
- **R3 red-team highlights:** `pre_close10_bin=high` remains NOT CONFIRMED (hist real-vig −3.80c; real team-FE OLS +1.25c p=0.66; holdout +4.65c is not confirmatory after discovery failures). `next_b2b=no`/`three4_pos=3` look-ahead signals do not generalize across universal/team-FE checks (real `next_b2b=yes` team-FE −6.24c p=0.026 is the strongest consistent-looking rest effect; hist and Kalshi do not corroborate). Role `toi_b2b_delta=steady AND strength_bin=hi` (n=64 all hit, +11.69c, p_cons=0.000636) is interesting but not BH, based on 71 games with 33% max-date share, and steady TOI alone is only +1.12c p=0.64; it is INCONCLUSIVE (role legs absent from the holdout).
- **Minutes diagnostic (2027 player_box):** mean TOI is lower in blowouts and symmetric between leading/trailing sides: close≤1 18.09 min (n=10,600) vs margin 2 17.70 (4,520) vs blowout≥3 17.71 (9,880); leading≥2 and trailing≥2 both 17.71 vs within-1 18.09. Prior-b2b TOI delta is near zero (mean −0.069 min, median −0.025, 50.4% negative; team b2b rows n=63 mean +0.14), so no usable fatigue signal in NHL minutes at this band.

## Candidate / frozen-rule table (NHL, 80–95% band)
Discovery `n / hit / price / edge` and holdout `n / hit / price / edge` are shown; fold stability = same sign across discovery time folds (F1/F2/F3 where populated). Verdict per pre-declared rule: CONFIRMED requires discovery BH q=0.10 + fold stability + same sign + holdout |edge| ≥ 0.5c with holdout n≥10 / games≥3; role/hist/Kalshi-only rules not holdout-scorable are INCONCLUSIVE.

| ID | Family | Rule | Role | Discovery n / hit / price / edge | Fold stable | Holdout n / hit / price / edge | Verdict |
|---|---|---|---|---|---|---|---|
| R3-001 | real_r3new | `p_blowout_bin=high AND three4_game=yes` | candidate | 160 / 95.6% / 87.4% / +8.23c | yes | 9 / 88.9% / 90.9% / -2.00c | INCONCLUSIVE |
| R3-002 | real_r3new | `next_b2b=no AND pre_close10_bin=high` | candidate | 326 / 93.2% / 88.1% / +5.18c | yes | 8 / 100.0% / 89.5% / +10.50c | INCONCLUSIVE |
| R3-003 | real_r3new | `market=prop_pts AND next_b2b=no AND band5=83-86` | candidate | 103 / 94.2% / 84.0% / +10.17c | yes | — | INCONCLUSIVE |
| R3-004 | real_r3new | `homestand=1 AND pre_close10_bin=high` | candidate | 299 / 93.7% / 88.3% / +5.31c | yes | 12 / 91.7% / 89.3% / +2.33c | NOT CONFIRMED |
| R3-005 | real_r3new | `model_edge_bin=pos0-2c AND pre_close10_bin=high` | candidate | 226 / 95.1% / 89.3% / +5.81c | yes | — | INCONCLUSIVE |
| R3-006 | real_r3new | `any_next_b2b_game=no AND three4_own=yes` | candidate | 156 / 94.9% / 87.6% / +7.31c | yes | 5 / 100.0% / 90.2% / +9.80c | INCONCLUSIVE |
| R3-007 | real_r3new | `next_g4=1 AND pre_close10_bin=high` | candidate | 245 / 93.5% / 87.7% / +5.76c | yes | 12 / 91.7% / 89.2% / +2.42c | NOT CONFIRMED |
| R3-008 | real_r3new | `three4_pos=3 AND home_away=away` | candidate | 87 / 96.5% / 87.8% / +8.78c | yes | 3 / 100.0% / 89.3% / +10.67c | INCONCLUSIVE |
| R3-009 | real_r3new | `p_blowout_bin=high AND any_b2b_game=yes` | candidate | 149 / 94.6% / 87.7% / +6.89c | yes | 7 / 85.7% / 90.4% / -4.71c | INCONCLUSIVE |
| R3-010 | real_r3new | `p_blowout_bin=high AND market=prop_pts` | candidate | 257 / 91.8% / 86.9% / +4.89c | no | — | INCONCLUSIVE |
| R3-011 | real_r3new | `p_blowout_bin=high AND side=no` | candidate | 396 / 91.2% / 87.6% / +3.57c | no | 17 / 82.3% / 90.5% / -8.12c | NOT CONFIRMED |
| R3-012 | real_r3new | `any_next_b2b_game=no AND pre_close10_bin=high` | candidate | 257 / 93.0% / 87.7% / +5.32c | yes | 7 / 100.0% / 89.6% / +10.43c | INCONCLUSIVE |
| R3-013 | real_r3new | `slate_size=big9+ AND any_b2b_game=yes` | candidate | 159 / 94.3% / 87.6% / +6.69c | yes | 12 / 91.7% / 90.8% / +0.83c | NOT CONFIRMED |
| R3-014 | real_r3new | `model_edge_bin=pos0-2c AND pre_close10_bin=low` | candidate_avoid | 114 / 75.4% / 88.6% / -13.21c | yes | — | INCONCLUSIVE |
| R3-015 | role_r3new | `toi_b2b_delta=steady AND strength_bin=hi` | candidate | 64 / 100.0% / 88.3% / +11.69c | yes | — | INCONCLUSIVE |
| R3-016 | role_r3new | `pre_close10_bin=high AND strength_bin=hi` | candidate | 49 / 100.0% / 89.1% / +10.94c | yes | — | INCONCLUSIVE |
| R3-017 | role_r3new | `homestand=1 AND strength_bin=hi` | candidate | 93 / 96.8% / 87.9% / +8.85c | yes | — | INCONCLUSIVE |
| R3-018 | role_r3new | `next_b2b=no AND l5_18=lt18` | candidate | 197 / 93.4% / 87.9% / +5.48c | yes | — | INCONCLUSIVE |
| R3-019 | role_r3new | `pre_close10_bin=low AND next_b2b=yes` | candidate_avoid | 52 / 73.1% / 89.0% / -15.92c | yes | — | INCONCLUSIVE |
| R3-020 | hist_realvig_r3new | `pre_close10_bin=high` | reference_mapped | 164 / 84.8% / 88.5% / -3.80c | yes | 17 / 94.1% / 89.5% / +4.65c | NOT CONFIRMED |
| R3-022 | hist_realvig_r3new | `three4_pos=3` | reference_mapped | 71 / 73.2% / 87.9% / -14.66c | yes | 5 / 100.0% / 90.2% / +9.80c | INCONCLUSIVE |
| R3-023 | hist_realvig_r3new | `homestand=1 AND three4_own=yes` | reference_mapped | 60 / 70.0% / 88.1% / -18.13c | yes | 4 / 100.0% / 90.0% / +10.00c | INCONCLUSIVE |
| R3-024 | hist_realvig_r3new | `next_b2b=no AND close_ml_bin=<.45` | reference | 44 / 63.6% / 88.8% / -25.18c | yes | — | INCONCLUSIVE |
| R3-025 | kalshi_r3new | `team_next_g4=1 AND band=85-88` | candidate | 299 / 91.6% / 85.9% / +5.73c | yes | — | INCONCLUSIVE |
| R3-026 | kalshi_r3new | `p_blowout_bin=high AND band=85-88` | candidate | 251 / 90.8% / 86.0% / +4.87c | yes | — | INCONCLUSIVE |
| R3-027 | real_r3new | `p_blowout_bin=high` | reference | 408 / 90.9% / 87.6% / +3.37c | no | 22 / 86.4% / 90.3% / -3.91c | NOT CONFIRMED |
| R3-028 | real_r3new | `next_b2b=no` | reference | 717 / 90.4% / 87.7% / +2.64c | no | 21 / 100.0% / 89.8% / +10.24c | NOT CONFIRMED |
| R3-029 | real_r3new | `next_b2b=yes` | reference | 201 / 84.6% / 88.2% / -3.68c | no | 12 / 75.0% / 90.2% / -15.17c | NOT CONFIRMED |
| R3-030 | real_r3new | `three4_pos=3` | reference | 185 / 94.0% / 88.0% / +6.09c | yes | 5 / 100.0% / 90.2% / +9.80c | INCONCLUSIVE |
| R3-031 | real_r3new | `homestand=1` | reference | 693 / 89.3% / 87.9% / +1.40c | no | 25 / 88.0% / 90.2% / -2.16c | NOT CONFIRMED |
| R3-032 | real_r3new | `slate_size=big9+` | reference | 594 / 89.2% / 87.0% / +2.22c | no | 19 / 94.7% / 91.2% / +3.58c | NOT CONFIRMED |
| R3-033 | real_r3new | `weekend=weekend` | reference | 270 / 88.1% / 87.2% / +0.93c | no | — | INCONCLUSIVE |
| R3-034 | real_r3new | `model_edge_bin=pos0-2c` | reference | 457 / 89.9% / 88.7% / +1.22c | no | — | INCONCLUSIVE |
| R3-035 | real_r3new | `pre_close10_bin=high` | reference | 399 / 92.7% / 88.2% / +4.48c | yes | 17 / 94.1% / 89.5% / +4.65c | NOT CONFIRMED |

Notes: "—" means no holdout rows matched or the rule is structurally unscorable on holdout (role-probe features and player props absent; Kalshi band strings not mapped to real-leg price bands; historical `close_ml_bin` absent from real legs). R3-020 and R3-035 are the same mapped `pre_close10_bin=high` rule in hist/real universes.

## Multiple-testing ledger
- Per-family ledgers: `ledger_family1_real_r3.csv` (688), `ledger_family2_role_r3.csv` (517), `ledger_family3_fs_r3.csv` (507), `ledger_family4_kalshi_r3.csv` (553); combined `combined_ledger_r3.csv` + `combined_summary_r3.json`.
- Combined BH q=0.10: 0; Bonferroni: 0 (α=2.21e-5). Smallest p-values are the avoid-direction `model_edge_bin=pos0-2c AND pre_close10_bin=low` (p=0.000415, 75.4% hit vs 88.7% price, −13.2c) and role `toi_b2b_delta=steady AND strength_bin=hi` (p=0.000636).
- Holdout evaluation scored 34 frozen rules once; holdout BH/Bonferroni pass: 0.

## Red-team findings
- **Kalshi blowout high (fixed thresholds):**
  - `p_blowout_bin=high & side=no`: n=770, hit=91.95%, price=89.97%, edge=+1.98c, p_cons=0.1465, LOO +1.36..+2.60c (p_max 0.347), folds F1 +4.47c(n=55), F2 +1.76c(n=98), F3 +1.79c(n=617); OLS controls ind -0.14c p=0.920; team FE +2.43c p=0.0132
  - `p_blowout_bin=high & width=1c`: n=509, hit=91.94%, price=89.38%, edge=+2.56c, p_cons=0.0789, LOO +2.11..+3.06c (p_max 0.159), folds F1 +6.95c(n=58), F2 +1.76c(n=99), F3 +2.07c(n=352); OLS controls ind +0.18c p=0.785; team FE +2.21c p=0.0000
  - `p_blowout_bin=high` 1-way: n=917, hit=91.28%, price=89.75%, edge=+1.53c, p_cons=0.1857, LOO +1.16..+2.03c (p_max 0.343), folds F1 +5.67c(n=87), F2 -1.56c(n=149), F3 +1.67c(n=681); OLS controls ind -1.12c p=0.333; team FE +1.82c p=0.0624
  - Profile: 917 rows (41.6%), 133 games, 44 dates, max date share 12.2%, top game share 2.1%, width 0.016 vs non-high 0.016.
  - Interpretation: with fixed pregame thresholds the Kalshi blowout-high edge is only +1.5..+2.6c and generally p>0.05; it fails price/width-controlled OLS and is not robust. Not a candidate.
- **Real-leg blowout combo `p_blowout_bin=high AND three4_game=yes`:** n=160, 95.63% hit vs 87.40% price (+8.23c), p_cons=0.000740, LOO +7.83..+9.50c, max date share 33.8%, ex-top-date n=106 +7.97c p=0.012, team-FE OLS +8.26c p=0.0035. But no discovery BH (with 2,265 variants, BH q=0.10 is roughly p<1e-4 or lower), and holdout has only n=9, 88.9% vs 90.9% (−2.00c). Not confirmed; likely a concentrated three-in-four/schedule interaction worth revisiting with more seasons, not a deployable filter.
- **`pre_close10_bin=high` (prior R2 lead):** role probe n=240 +4.65c p=0.024 (max date share 37.9%); hist real-vig n=164 −3.80c p=0.254 (2023-24 −4.38c); real legs n=399 +4.48c p=0.00395 but team-FE OLS +1.25c p=0.664; holdout n=17 +4.65c. Cross-universe and cross-season failure → NOT CONFIRMED.
- **Look-ahead rest dims:** real `next_b2b=yes` team-FE −6.24c p=0.026 (`no` +6.24c); `three4_pos=3` real +6.09c, team-FE +7.69c p=0.016; role `next_b2b` no +2.65c / yes −5.10c; Kalshi `team_next_b2b` no −0.11c / yes −0.24c; hist `next_b2b` no −3.38c / yes −5.69c; `three4_pos=3` hist −14.66c; Kalshi +1.59c p=0.52. Effects do not replicate across universes → no confirmed rest filter.
- **Role `toi_b2b_delta=steady AND strength_bin=hi`:** n=64, 64/64 hit vs 88.31% price (+11.69c), p_cons=0.000636, folds +14.5/+11.7/+8.7c, LOO +10.83..+13.14c, max date share 32.8%, ex-top-date n=43 +13.14c p=0.005, 45 players, top player share 6.2%. Not BH (0/517 family, 0/2,265 combined); standalone `toi_b2b_delta=steady` only +1.12c p=0.639, so the signal is in the `strength_bin=hi` interaction and may be a small-sample role-probe artifact. Holdout has no player-prop legs → INCONCLUSIVE; revisit only with more role-probe dates and a pre-registered interaction.

## Method / data / reproducibility
- **Work dir:** `research/freebuff_runs/gb200_015_r3_nhl_minutes_rest_work/`
- **Inputs (read-only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` (NHL 80–95: 1,055 rows; 1,013 discovery / 42 holdout), `real_legs_preholdout.jsonl` (role probe), `fs_parlay_legs.parquet` (NHL real-vig 80–95: 427 rows), `kalshi_legs_85_95.csv.gz` (NHL 2,203 rows), schedule lake `data/lake/sport=nhl/table=schedule/season=2024..2027`, player_box `season=2027` (25,000 rows through 2026-12-28). No DB opened; no credentials read.
- **Features:** pregame schedule look-ahead (`next_b2b`, `next_g4`, `next_g6`, `homestand`, `roadtrip_end`, `three4_pos`, `four6_pos`, `slate_size`, `weekend`, `start_slot`), blowout-model bin (fixed thresholds 0.4005/0.4266 from 2027 completed games), model-vs-price gap, prior-b2b TOI delta, `pre_close10_bin` cross-universe.
- **Stats:** game-clustered bootstrap p-values (`p_cons`) with per-date/time folds; BH q=0.10 and Bonferroni applied within family and combined. Holdout scored once after freezing 34 rules.
- **Scripts:** `common_r3.py`, `sched_r3.py`, `build_blowout_model.py`, `scan_family1_real_r3.py`, `scan_family2_role_r3.py`, `scan_family3_fs_r3.py`, `scan_family4_kalshi_r3.py`, `redteam_r3.py`, `combine_r3.py`, `freeze_rules_r3.py`, `holdout_eval_r3.py`.
- **Outputs:** family ledgers/summaries, `combined_ledger_r3.csv`, `combined_summary_r3.json`, `blowout_model.json`, `redteam_r3.json`, `frozen_rules_r3.json`, `holdout_eval_r3.json`, `holdout_eval_r3_table.csv`.
- **Disk hygiene:** no raw prediction dumps (`*_preds.csv`, `*_predictions.*`, `*_oos_predictions.*`) were created; only compact ledgers/JSON/markdown/scripts remain. No shared input parquet or existing study report was modified.
- **Guardrails:** no synthetic-ask/zero-vig ROI claim; real Kalshi ticket legs and Kalshi 85–95c universe evaluated separately from historical real-vig and role probe; holdout untouched until single frozen scoring; no bets/live changes/git commit.
