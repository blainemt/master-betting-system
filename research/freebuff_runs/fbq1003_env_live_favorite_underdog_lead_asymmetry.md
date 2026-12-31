# FBQ-1003 — Live lead survival for pregame favorites versus underdogs

**Study ID:** FBQ-1003 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

**Verdict: INCONCLUSIVE.** No fee-adjusted ROI, EDGE, or deployment claim is made.

**Strongest counterargument.** Live prices likely already combine pregame strength and current score, and the local data contain no timestamped live Kalshi asks aligned to these snapshots. The NCAAB model improvement below covers one 15-day December 2026 window (298 OOS games / 10 ET dates), not the required multi-season walk-forward; NFL has only 17 OOS games; NCAAF has 0 live-state rows. The evidence is therefore a promising calibration diagnostic in one sport/window, not a replicated deployable fix and not an executable edge.

**Confidence:** High that the EDGE/ROI gate cannot pass on current data (no live game asks; n < 50 executable bets; no multi-season live states). Moderate for the NCAAB December 2026 H1 diagnostic (BH/Holm significant, 3/3 folds same direction). Low for out-of-season generalization and for NFL.

## 1. Data audit and fixed split

Inputs (all read-only):
- `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`: NCAAB 598 games / 70,802 rows / 16 ET dates (2026-12-09..12-27); NFL 32 games / 6,606 rows / 9 ET dates (2026-12-10..12-27); **NCAAF 0 rows**; NBA/NHL rows exist but are outside this study's listed primary inputs.
- NCAAB schedule `season=2027` join: **598/598** event IDs matched. Pregame closing spread: **492/598** matched in `data/cbb/closing_lines.parquet`. Primary spread-available, non-tied regulation sample: **484 games / 54,537 states / 15 ET dates**. OOS test rows: **298 games / 27,611 states / 10 ET dates**.
- NFL `games/season=2026` join via `espn`: **32/32** games matched; spread and total present **32/32**. Primary sample **32 games / 5,500 states**; OOS **17 games / 2,769 states / 6 ET dates**.
- ET date rule: every `start_utc` was converted to `America/New_York` before assigning `et_date`; raw UTC date slices were not used. Joins use event IDs, not date strings.
- Historical live snapshots for 2023-24..2025-26 are not present in local tables (no PBP live-state tables for these seasons). Therefore the fixed **multi-season live walk-forward is INCONCLUSIVE**. The preregistered fallback was chronological expanding folds inside December 2026 with a pregame anchor fit only on prior seasons:
  - NCAAB prior seasons 2024-2026 (2023-24..2025-26): 16,920 historical games.
  - NFL prior seasons 2023-2025 REG: 815 historical games.
  - No fitting on Nov 28-29, 2026; no holdout access.
- Spread sign verified before use: NCAAB `home_spread` negative = home favorite (`home_fav = -home_spread`); NFL `spread_line` positive = home favorite (`home_fav = spread_line`).

## 2. Preregistered primary test (H1)

Preregistration file: `research/freebuff_runs/fbq1003_preregistration.json` (written before scoring).

- Unit: non-tied, non-final regulation live snapshot; leader-oriented target (leader wins). Each game is weighted equally (`state_weight = 1 / non-tied states in game`) so repeated snapshots do not inflate evidence.
- `M0` margin/time-only: `leader_margin_scaled`, `t_remaining_frac`, interaction.
- `M1` pregame-anchored: `M0` + `leader_spread_scaled` + spread×margin + spread×time + pregame anchor logit.
- Pregame anchor: logistic home-win model on prior-season closing spreads only, frozen before December 2026 scoring.
- Walk-forward: expanding ET-date folds, zero game overlap between train and test:
  - NCAAB: train ≤ Dec 13 → test Dec 14-18; train ≤ Dec 18 → test Dec 19-21; train ≤ Dec 21 → test Dec 22-27.
  - NFL: train ≤ Dec 15 → test Dec 16-21; train ≤ Dec 21 → test Dec 22-26; train ≤ Dec 26 → test Dec 27.
- Metrics: game-equal OOS Brier and log-loss; paired game- and ET-date-clustered 95% bootstrap CIs (2,000 draws); two-sided sign-flip permutation p; BH q and Holm adjusted p across all 24 tested cells (48 p-values when both Brier and log-loss are included in the conservative family).

### H1 results

| Sport | Model | OOS games | OOS states | Brier | Log-loss |
|---|---|---:|---:|---:|---:|
| NCAAB | M0 margin/time | 298 | 27,611 | 0.12579 | 0.37854 |
| NCAAB | **M1 pregame-anchored** | 298 | 27,611 | **0.09508** | **0.29086** |
| NCAAB | Pregame anchor alone | 298 | 27,611 | 0.12799 | 0.38628 |
| NFL | M0 margin/time | 17 | 2,769 | 0.17555 | 0.50719 |
| NFL | **M1 pregame-anchored** | 17 | 2,769 | **0.16863** | **0.49243** |
| NFL | Pregame anchor alone | 17 | 2,769 | 0.18522 | 0.56297 |

- **NCAAB M1 − M0:** ΔBrier **−0.03071**, game-cluster 95% CI **[−0.04232, −0.01838]**, date-cluster 95% CI **[−0.04232, −0.01838]**; Δlog-loss **−0.08767**, game CI **[−0.11729, −0.05709]**; p = **0.0005** (both metrics); BH q = **0.0120**, Holm = **0.0120**; conservative both-metric BH q = 0.0120, Holm = 0.0240. Fold ΔBrier: −0.03447 (100 games), −0.00903 (114), −0.05566 (84) — **3/3 folds improve**, consistent direction. M1 also beats the pregame anchor alone by −0.03290 Brier and −0.09541 log-loss.
- **NFL M1 − M0:** ΔBrier **−0.00692**, game CI **[−0.08176, +0.07008]**, date CI identical; Δlog-loss −0.01476, CI **[−0.19442, +0.17369]**; p = **0.8606**; BH q = 0.9750, Holm = 1.0000. All three folds point negative but n = 17 OOS games (3/5/9) — **INCONCLUSIVE**, no statistical support.

## 3. H2: lead construction style

Direct live turnover/free-throw lead composition for the December 2026 snapshots is unavailable locally (no linked live PBP/composition table for these games). H2 was therefore tested as a preregistered prior-style proxy for NCAAB using rolling l10 team differentials (leader minus opponent), added to M0. NFL H2 is **INCONCLUSIVE** (no turnover/free-throw live composition; pass/rush EPA style pilots only as candidate discovery).

| NCAAB H2 proxy cell | ΔBrier vs M0 | Δlog-loss | p | BH q | Holm | Last-fold interaction coef (std) |
|---|---:|---:|---:|---:|---:|---:|
| `h2_tov_diff` | −0.00324 | −0.00941 | 0.0330 | 0.1319 | 0.6267 | −0.505 |
| `h2_ft_diff` | −0.00004 | +0.00058 | 0.9750 | 0.9750 | 1.0000 | −0.199 |
| `h2_efg_diff` | −0.00241 | −0.00526 | 0.4258 | 0.7861 | 1.0000 | +0.775 |
| `h2_orb_diff` | −0.00484 | −0.01373 | 0.0215 | 0.1031 | 0.4298 | +0.296 |

Direction is qualitatively consistent with the hypothesis (higher leader turnover rate lowers lead survival; higher eFG%/ORB possession control raises it), but **none survive BH/Holm** and the proxy is pregame style, not in-game lead composition. H2 overall: **INCONCLUSIVE**.

## 4. Mandatory autonomous feature discovery (all candidates logged)

Every candidate was added to M0 with its margin interaction, using the same folds and game weights. All are in the BH/Holm family (24 cells; 48 p-values when Brier and log-loss are both included).

| Cell | Family | ΔBrier | Δlog-loss | p (Brier) | BH q | Holm |
|---|---:|---:|---:|---:|---:|---:|
| H1_ncaab_M1_vs_M0 | H1 | −0.03071 | −0.08767 | 0.0005 | 0.0120 | 0.0120 |
| candidate_ncaab_pregame_total | candidate | +0.00023 | +0.00090 | 0.6767 | 0.8486 | 1.0000 |
| candidate_ncaab_live_pace | candidate | +0.00071 | +0.00198 | 0.0065 | 0.0520 | 0.1429 |
| candidate_ncaab_recent_margin_velocity | candidate | +0.00013 | +0.00033 | 0.5407 | 0.8111 | 1.0000 |
| candidate_ncaab_lead_age | candidate | +0.01200 | +0.03097 | 0.0105 | 0.0630 | 0.2204 |
| candidate_ncaab_rest_diff | candidate | +0.00050 | +0.00343 | 0.6497 | 0.8486 | 1.0000 |
| candidate_ncaab_prior_margin_form | candidate | −0.00494 | −0.01455 | 0.1584 | 0.3168 | 1.0000 |
| candidate_ncaab_style_tempo_diff | candidate | −0.00003 | −0.00047 | 0.9515 | 0.9750 | 1.0000 |
| candidate_ncaab_neutral_site | candidate | +0.00096 | +0.00420 | 0.1374 | 0.2999 | 1.0000 |
| H2_ncaab_h2_tov_diff | H2 | −0.00324 | −0.00941 | 0.0330 | 0.1319 | 0.6267 |
| H2_ncaab_h2_ft_diff | H2 | −0.00004 | +0.00058 | 0.9750 | 0.9750 | 1.0000 |
| H2_ncaab_h2_efg_diff | H2 | −0.00241 | −0.00526 | 0.4258 | 0.7861 | 1.0000 |
| H2_ncaab_h2_orb_diff | H2 | −0.00484 | −0.01373 | 0.0215 | 0.1031 | 0.4298 |
| H1_nfl_M1_vs_M0 | H1 | −0.00692 | −0.01476 | 0.8606 | 0.9750 | 1.0000 |
| candidate_nfl_pregame_total | candidate | +0.00714 | +0.02295 | 0.4703 | 0.8062 | 1.0000 |
| candidate_nfl_live_pace | candidate | +0.00735 | +0.01925 | 0.1224 | 0.2939 | 1.0000 |
| candidate_nfl_recent_margin_velocity | candidate | +0.00293 | +0.00812 | 0.0705 | 0.1986 | 1.0000 |
| candidate_nfl_lead_age | candidate | +0.00040 | +0.00407 | 0.9460 | 0.9750 | 1.0000 |
| candidate_nfl_rest_diff | candidate | +0.03797 | +0.09216 | 0.0615 | 0.1986 | 1.0000 |
| candidate_nfl_prior_margin_form | candidate | −0.01955 | −0.04476 | 0.7001 | 0.8486 | 1.0000 |
| candidate_nfl_pass_epa_diff | candidate | +0.00813 | +0.01995 | 0.7071 | 0.8486 | 1.0000 |
| candidate_nfl_rush_epa_diff | candidate | −0.02696 | −0.05593 | 0.5342 | 0.8111 | 1.0000 |
| candidate_nfl_lead_changes | candidate | +0.04382 | +0.10807 | 0.0745 | 0.1986 | 1.0000 |
| candidate_nfl_abs_spread | candidate | +0.08196 | +0.75433 | 0.0015 | 0.0180 | 0.0345 |

Multiplicity summary: 24 Brier cells; BH/Holm significant at 0.05 in **2 cells**: `H1_ncaab_M1_vs_M0` (**improvement**) and `candidate_nfl_abs_spread` (**degradation**, +0.08196 Brier, tiny NFL sample). In the conservative both-metric family, only `H1_ncaab_M1_vs_M0` survives Holm (adjusted p = 0.0240). No candidate feature produces a reliable OOS edge; `live_pace` and `lead_age` are degradations (positive ΔBrier); no feature survives correction in the improving direction.

## 5. H3: live versus pregame execution — INCONCLUSIVE

- `research/model_continuous/quote_time_log/` is pregame-only: its README states rows are refused once start has passed and `pregame` is always True; a sample snapshot parquet has all rows `pregame=True` (NBA/NHL/NCAAB/NFL). It cannot test live-vs-pregame returns.
- `real_distinct_legs.parquet` has sparse live *ticket entries*: 64 NFL rows (props dominate: 40 prop rows; only 11 game spread/total/ML rows) and 43 CBB rows (3 ML, 16 spread, 24 total), no continuous timestamped live ask series aligned to the live snapshots, and CBB n < 50. These are not a 15+ date/50+ bet executable sample.
- `research/strategy_lab/shadow_quotes.db` is 0 bytes and `research/freebuff_runs/fbq404_work/shadow_sim.parquet` is absent, so no maker-ROI claim is made.
- No `translated_main_fair` synthetic rows were used. No real-vig consensus live game price, no Kalshi mid, no price-matched placebo, and no fee-adjusted ROI could be computed. **H3 and all execution claims: INCONCLUSIVE.**

## 6. Verdict, gate audit, and next branches

- **Gate audit:** EDGE requires fee-adjusted OOS ROI at real prices > 0, both game- and ET-date-clustered 95% CI lower bounds > 0, BH ≤ 0.05 and Holm ≤ 0.05 over n ≥ 50 bets / ≥ 15 ET dates, direction consistency across full-season folds, and beating B1_market_close and Kalshi mid on Brier/log-loss. **FAILS:** no live asks/ROI, executable n = 0, no multi-season live folds, NCAAF missing, NFL n = 17.
- **Verdict: INCONCLUSIVE.** NCAAB H1 is a strong single-window calibration/process signal (pregame-anchored live model beats margin/time-only after BH/Holm, 3/3 folds), but it is not multi-season replicated and has no execution proof. NFL is underpowered; H2 direct composition is unavailable; NCAAF and H3 are data-limited.

**Next branches (2):**
1. Collect timestamped live Kalshi game ML/spread asks matched to live snapshots for NCAAB/NFL over ≥ 15 ET dates and ≥ 50 bets; rerun live-vs-pregame fee-adjusted returns with a price-matched placebo and the maker/adverse-selection simulator once a non-empty shadow panel exists.
2. Build multi-season historical PBP live-state panels for 2023-24..2025-26 (and NCAAF from available ESPN summaries with ET-date joins) and rerun the preregistered frozen 3-fold season walk-forward plus BH/Holm before any deployment claim.

## 7. Compliance and artifacts

- Read-only on all inputs and databases; no writes to any `*.db`, WAL/SHM, recorder, live daemon, port 8787, or trading API; no secrets read/printed; no git commit/push.
- ET dates computed from UTC timestamps with `America/New_York`; no raw UTC date slicing on joins.
- No holdout or Nov 28-29, 2026 fitting; zero game overlap between train and test folds asserted in code.
- Artifacts:
  - Script: `research/freebuff_runs/fbq1003_env_live_favorite_underdog_lead_asymmetry.py`
  - Metrics JSON: `research/freebuff_runs/fbq1003_env_live_favorite_underdog_lead_asymmetry.json`
  - Preregistration: `research/freebuff_runs/fbq1003_preregistration.json`
  - Report: `research/freebuff_runs/fbq1003_env_live_favorite_underdog_lead_asymmetry.md`
  - OOS predictions CSV was generated and then removed under disk hygiene because the verdict is INCONCLUSIVE (not EDGE/DEPLOYABLE FIX); no intermediate prediction dumps remain. The metrics JSON contains compact per-cell/fold summaries.
- Parent reports read: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-037-R3_ncaaf_E_live.md`, `.../00_FBQ-GB200-021-R3.md`, `.../00_FBQ-GB200-029-R3_nfl_E_live_s.md`, and `research/freebuff_runs/fbq971_strat_live_vs_pregame_leg_rfq_discount.md`.

### 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS)

1. FBQ-1003 OOS primary (NCAAB diagnostic): M1 pregame-anchored − M0 margin/time-only ΔBrier = −0.03071 (game 95% CI −0.04232, −0.01838), Δlog-loss = −0.08767 (95% CI −0.11729, −0.05709), p = 0.0005, BH q = 0.0120, Holm = 0.0120; 3/3 folds improve.
2. OOS sample: NCAAB 298 games / 27,611 states / 10 ET dates (input 598 games; 492 spread-matched; 484 games primary); NFL 17 games / 2,769 states / 6 ET dates (ΔBrier = −0.00692, 95% CI −0.08176, +0.07008, p = 0.8606); NCAAF 0 live-state rows.
3. Verdict: **INCONCLUSIVE** — no timestamped live game asks; no multi-season live states; NCAAF missing; executable n = 0 (<50 bets; <15 dates for execution); H2 direct composition unavailable; NFL underpowered.
4. Artifacts: `research/freebuff_runs/fbq1003_env_live_favorite_underdog_lead_asymmetry.{py,json,md}`, `fbq1003_preregistration.json`; OOS preds CSV removed under disk-hygiene rule for non-winners.
5. Next branches: (a) align real timestamped live Kalshi asks to live snapshots over ≥15 ET dates/≥50 bets and run fee-adjusted live-vs-pregame ROI with maker adverse-selection sim; (b) build multi-season historical PBP live states for frozen season walk-forward and replication.
