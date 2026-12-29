# GH-026 — PBP-conditioned drive/play Monte Carlo vs copula for same-game NFL parlay joint probabilities

Generated: 2026-12-27 (PT). Study: GH-026. Source GitHub Code Scout report: `research/discovery/github_scout/2026-12-26.md`.
Source repos reviewed: `nflverse/nflfastR`, `octonion/football`, `octonion/football-public`.

## Verdict: NO EDGE

- **EDGE = False. DEPLOYABLE FIX = False.**
- The PBP-conditioned drive/play Monte Carlo joint model (`PBP_MC`) does **not** beat the fair-probability independent (`INDEP`), Gaussian (`GAUSS`), or Student-t (`T`) copula baselines on out-of-sample joint Brier or log-loss with both clustered 95% CIs excluding 0 and BH/Holm q <= 0.05.
- It **does** significantly beat the real-vig ask product (`ASK_MKT`) baseline (6/24 primary tests), but only because the posted ask product is overpriced relative to outcomes. That is not a calibration improvement over the fair/copula baselines and cannot support an edge claim.
- No model selected a single ticket under any cost/fee/RFQ-haircut scenario (`n_selected = 0` in all arms). Unconditional ROI is strongly negative in every scenario.
- The mandatory Dec-2026 F3 real-ask NFL player-prop coverage gate is **False**: no NFL player-prop quote series or forward outcome rows exist in the Dec-2026 quote log / results.

## Hypothesis

A PBP-conditioned drive/play Monte Carlo model calibrated to posted market marginals should produce better-calibrated joint hit probabilities for correlated same-game NFL prop parlays than independent-leg or Gaussian/Student-t copula pricing, and should better predict whether the joint fair probability clears the empirical RFQ fill/fair haircut and exact fees.

## Data and coverage

### Prop panel (real-vig only)

- Source: `research/freebuff_runs/fs_parlay_scored_nfl.parquet` (saved prop panel), cross-checked read-only against `data/odds_hist.db` via URI `file:/workspace/master-betting/data/odds_hist.db?mode=ro`.
- Raw leg rows: **82,076** across **561** NFL games; after half-line filter: **82,068** legs (8 integer-line rows dropped).
- Price source: **100% `book_contract`**, real-vig; `ask > fair` on **100%** of rows; **0 rows** with `fair == ask` and **0 `translated_main_fair` rows** used.
- Sports: NFL 100%. Seasons: 2023-24 (25,252 legs / 173 games), 2024-25 (27,650 / 193), 2025-26 (29,166 / 195).
- Markets: reception yards 42,284; rush yards 20,208; receptions 19,576.
- Join integrity: player-id match 1.00, team match 1.00, position match 1.00, PBP date match 1.00, team implied missing 0, date PBP mismatch games 0.
- `odds_hist.db` (read-only): 1,010 NFL events in 2023-2025; 144,692 NFL prop-lines rows; 11 books; markets reception_yards 63,984 / receptions 57,351 / rush_yards 23,357. A 2,000-row contract sample matched the DB at 95.5% with median |fair diff| 0.0.
- All dates joined on **America/New_York ET slate dates**, not UTC slices.

### PBP inputs

- nflfastR play-by-play releases for seasons **2018-2025**, reduced to study inputs: drives, skill plays, player games, team games (EPA, win probability, CPOE, xYAC, drive/game state).
- Monte Carlo saw 560 of 561 candidate games; `2025_18_WAS_PHI` had fewer than 2 usable distinct-player legs (`no_candidates`).
- MC simulation diagnostics (8 cloud shards, B=4000): mean home points 22.10, mean away points 21.93; WP model mean R² 0.9548 (min 0.9542); mean unfinished fraction 0.0; mean drives ~37.8; mean receptions total 31.98; mean rush yards total 173.69; mean players per game 14.52.

### Candidate parlays

- **55,960** same-game 2-4 leg candidates built over 560 games: k=2: 28,000; k=3: 16,800; k=4: 11,160. Same-team flag: 38,207 (0) / 17,753 (1).
- By season: 2023-24 17,300 (173 games); 2024-25 19,260 (193); 2025-26 19,400 (194).
- 2023-24 is the initial season used for F1 copula fitting and is **not** counted as OOS.

## Methods

### Models

- `PBP_MC`: PBP-conditioned drive/play Monte Carlo. Each leg's marginal is calibrated to the real-vig fair probability; joint probabilities come from simulated game paths. Template libraries use seasons strictly before each game's season (2023 -> 2018-2022; 2024 -> 2018-2023; 2025 -> 2018-2024).
- Baselines: `INDEP` (product of fair leg probabilities), `GAUSS` (Gaussian copula), `T` (Student-t copula, nu=5), `ASK_MKT` (product of posted real-vig asks, overpriced benchmark).
- Copula correlation grid fit on training seasons only (rho grid 0.00..0.70 in 0.05 steps). Fitted global rho = 0.0 in both F1 and F2; by-k fitted rho: k=2 -> 0.05, k=3 -> 0.0, k=4 -> 0.0 in each fold. Gauss-Hermite nodes 24; t nodes 120.

### Walk-forward (strict OOS)

- Fold F1: train 2023, test 2024 (n=19,260; 193 games; 51 ET dates; hit rate 0.1772, cluster CI [0.1725, 0.1819] game / [0.1720, 0.1818] date).
- Fold F2: train 2023-2024, test 2025 (n=19,400; 194 games; 48 ET dates; hit rate 0.1760).
- POOLED OOS: n=38,660; 387 games; 99 ET dates; hit rate 0.1766; game CI [0.1734, 0.1799]; date CI [0.1731, 0.1801].
- No fitting on Nov 28-29, 2026; zero future leakage; no UTC slice joins.

### Fees, haircuts, and uncertainty

- Exact Kalshi-style fee: `ceil(0.07 * p * (1-p) * 100) / 100` per 1-contract ticket.
- RFQ empirical fill/fair haircut meta from FBQ-005 fills: **210 fills**; prefee quantiles p05 0.120 / p10 0.199 / p25 0.440 / p50 0.628 / p75 0.902; all-in p50 0.587; live-stress p10 0.199; small-ticket (n=17) median 0.959. Headline 0.64 used as one scenario.
- ROI scenarios: `flat_fee_only`, `rfq_emp_prefee_fee`, `rfq_emp_allin`, `rfq_064_allin`, `rfq_live_stress`, `rfq_small_ticket`.
- Bootstrap: B=5000, 95% percentile CIs clustered separately by game (`gid`) and ET date; primary p-composite = max(p_gid, p_date); one-sided p convention; Benjamini-Hochberg and Holm corrections applied across stated test families.

## Results

### Pooled OOS joint calibration (n=38,660)

| Model | Brier | Log-loss | Mean pred |
|---|---:|---:|---:|
| PBP_MC | 0.137113 | 0.436505 | 0.17497 |
| INDEP | 0.137108 | 0.436462 | 0.17498 |
| GAUSS | 0.137114 | 0.436473 | — |
| T | 0.137115 | 0.436474 | — |
| ASK_MKT | 0.137882 | 0.439118 | — |

- PBP_MC vs INDEP Brier difference **+4.59e-6** (PBP slightly worse); game CI [-3.45e-5, +4.48e-5], date CI [-3.50e-5, +4.23e-5], p_composite=0.594, BH q=0.838, Holm q=1.0.
- PBP_MC vs GAUSS Brier difference **-1.40e-6**; game CI [-5.72e-5, +5.49e-5], p=0.495, BH q=0.838, Holm q=1.0.
- PBP_MC vs INDEP log-loss difference **+4.32e-5**; game CI [-1.03e-4, +1.94e-4], p=0.720, BH q=0.954, Holm q=1.0.
- Fold-level differences are consistent: F1 PBP vs INDEP Brier +3.04e-5 (p=0.875); F2 -2.11e-5 (p=0.235); neither survives multiplicity.
- Primary tests: 24 total (3 folds x 4 baselines x 2 metrics). **0** significant improvements over proper baselines (INDEP/GAUSS/T); **6** significant improvements over `ASK_MKT` only (e.g., POOLED Brier -7.69e-4, BH q=0.001, Holm q=0.005).
- Note: because the Monte Carlo calibrates each leg marginal to the fair probability, joint probabilities stay close to the fair product: mean `J_mc / fair_prod` by k = 1.0000 (k=2), 0.9994 (k=3), 1.0002 (k=4).

### Subgroups (POOLED)

- k=2 (n=19,350): PBP_MC Brier 0.186053 vs INDEP 0.186081.
- k=3 (n=11,610): 0.108324 vs 0.108260.
- k=4 (n=7,700): 0.057533 vs 0.057538.
- same-team=0 (n=26,306): 0.124576 vs 0.124575; same-team=1 (n=12,354): 0.163808 vs 0.163795.
- No subgroup shows a significant, multiplicity-adjusted improvement.

### ROI and post-haircut survival (POOLED, unconditional, n=38,660)

| Scenario | ROI | Game 95% CI | Date 95% CI | Selected n |
|---|---:|---|---|---:|
| flat_fee_only | -0.1944 | [-0.2094, -0.1795] | [-0.2113, -0.1786] | 0 |
| rfq_emp_prefee_fee | -0.7495 | [-0.7541, -0.7449] | [-0.7548, -0.7446] | 0 |
| rfq_emp_allin | -0.7604 | [-0.7648, -0.7560] | [-0.7654, -0.7557] | 0 |
| rfq_064_allin | -0.4456 | [-0.4558, -0.4353] | [-0.4572, -0.4347] | 0 |
| rfq_live_stress | -0.8292 | [-0.8324, -0.8260] | [-0.8328, -0.8258] | 0 |
| rfq_small_ticket | -0.2259 | [-0.2403, -0.2116] | [-0.2422, -0.2107] | 0 |

- Every model selected **0** tickets in every scenario (joint model probability never exceeded ticket cost).
- Mean post-haircut survival for PBP_MC is 0.0 (flat fee), 0.00023 (rfq_emp_prefee_fee), and 0.00058 (rfq_emp_allin); `ASK_MKT` survival is 0.039 in haircut scenarios (it is selected by construction), still with no positive ROI.
- All 0 positive significant ROI tests; no ROI claim is made.

### Frozen evaluator and blind recompute

- Frozen evaluator (`frozen_evaluator/1.0.1`) on OOS predictions (p_model = `J_mc`, p_market = real-vig ask product): n=38,660; Brier 0.137113; log-loss 0.436505; ECE 0.00299; hit rate 0.17659.
- Frozen evaluator ROI: pre-fee -0.13368; post-fee **-0.19440**; fees $593.99; post-fee cluster bootstrap 95% CI [-0.2089, -0.1797]; p_value (ROI <= 0) = 1.0. This matches the study `flat_fee_only` ROI exactly.
- `brier_skill_vs_market` = 0.00558 is measured against the **overpriced ask product**, not against the fair product; against fair INDEP the Brier difference is +5e-6 with CI including 0.
- Blind recompute: **PROMOTE_OK**, `reproduction_ok=true`, all claimed metrics MATCH (n, hit_rate, brier, log_loss, ROI pre/post fee). Label sanity OK; split dates parseable 2024-09-05..2026-01-04.

### F3 real-ask coverage audit (mandatory gate)

- Dec-2026 `quote_time_log` NFL series present: `KXNFLSPREAD` (80,944 rows), `KXNFLTOTAL` (60,002), `KXNFLGAME` (6,316). **No NFL player-prop quote series.**
- Dec-2026 forward results NFL rows: **0**.
- `F3_real_ask_NFL_prop_coverage = False` -> no real-ask validation of NFL prop parlays is possible; no EDGE claim is made.

## Guardrails and hygiene

- SQLite read-only URI only (`odds_hist.db?mode=ro`); no writes/vacuum/checkpoint. No other databases touched.
- Prop panel used only real-vig `book_contract` asks (ask > fair 100%); `translated_main_fair` rows used = 0; no synthetic-ask ROI claims.
- No maker-priced ROI/EDGE claim (maker-fill adverse-selection sim not applicable because no maker claim).
- No Nov 28-29 2026 fitting; strict season-by-season walk-forward; ET slate-date joins; exact ceil fee; B=5,000 cluster bootstrap; BH/Holm multiplicity correction.
- Compute offloaded to Agent37 cloud sandboxes (8 MC shards B=4000 + 1 evaluation reduce B=5000); local Python only assembled summaries.
- Disk hygiene: raw shard prediction parquet, combined OOS prediction table, raw PBP downloads, and intermediate PBP parquet files were deleted after frozen-evaluator/blind-recompute checks. Only scripts, compact eval JSONs, and this report remain.
- No bets, RFQs, trading APIs, or live process/recorder touches. No secrets read. No existing git-tracked study report overwritten. No git commit/push was performed by this study.

## Counterargument / limitations

- Strongest counterargument: a PBP-conditioned simulator should capture within-game dependences (game script, pace, garbage time, same-driver correlations) that a Gaussian/Student-t copula misses. The data do not show it: calibration to the market marginals shrinks joint probabilities to almost exactly the fair product (J_mc/fair_prod ~1.000), and the PBP-generated dependence produces no measurable OOS calibration gain.
- The model's calibration to fair marginals means the MC's apparent edge versus the ask product is simply the ask overprice; it is not evidence of a better joint model.
- The study is limited to 2-4 leg parlays on 3 NFL seasons (2023-2026) with real-vig book contract prices; there is no Dec-2026 real-ask NFL prop quote panel for F3 validation.
- All ROI scenarios remain deeply negative even under the flat-fee-only case, so no pricing or execution claim survives costs and RFQ haircuts.

## Artifacts

- Report: `research/freebuff_runs/gh026_pbp_monte_carlo_same_game_parlay_joint_p.md`
- JSON metrics: `research/freebuff_runs/gh026_pbp_monte_carlo_same_game_parlay_joint_p.json`
- Scripts: `research/freebuff_runs/gh026_build_pbp_inputs.py`, `gh026_pbp_mc_engine.py`, `gh026_evaluate.py`, `gh026_pbp_mc.py`, `gh026_pbp_monte_carlo.py`
- Compact evaluation logs: `research/freebuff_runs/gh026_work/final_draft.json`, `gh026_inputs_audit.json`, `mc_run_audit.json`, `frozen_eval.json`, `blind.json`, `gh026_eval_metrics.json`
