# FBQ-148 PRE-REGISTRATION (written before any test-season simulation or refinement)

Timestamp: 2026-12-17 (OpenCode research worker). This file is immutable: all bins, thresholds,
model families, variants, and gates below are fixed before looking at 2024-25 / 2025-26 test
outcomes. Deviations, if any, are logged as post-hoc sensitivities and never used for the verdict.

## 1. Hypothesis and prediction
A 2-stage Efron-approved cross-game rollover (K=2 then K=2, and K=3 then K=2 on the next slate)
pays the Kalshi taker fee twice but avoids the SLQ-012 empirical RFQ markup of -0.3381 per extra
leg on log(fill/fair). Under a steep per-extra-leg RFQ markup the rollover should beat a
single-shot K=4/K=5 combo in post-fee ROI and log-wealth; under zero markup the single-shot
should win because it pays the taker fee once on a small premium. The per-extra-leg markup
breakeven is estimated on a fixed grid.

## 2. Data (read-only; no DB opened, no writes to shared inputs)
- `research/freebuff_runs/fs_nba_base.parquet`: NBA main-line props, seasons 2023-24 / 2024-25 /
  2025-26. Drop dates 2026-11-28/29 (none present). LEAKAGE columns never used as features:
  actual, min, pts, reb, ast, tpm, over, pf_actual, min_actual, margin_actual, t_blowout_game,
  t_garbage_game, hit_yes_k / hit_no_k, starter_pf. Only lagged/prior features and market proxies.
- `data/real_kalshi_combos.jsonl` (READ-ONLY) and its existing derived fill panel
  `research/freebuff_runs/slq012_fill_level.csv` (derived from that JSONL by FBQ-005/009/012):
  fields `fill_fair`, `n_legs`, `conc_max_game`, `date`. Exclude every row dated 2026-11-28 or
  2026-11-29 from fitting. No SQLite DB, no API, no order/RFQ call, no secrets.
- Secondary only: `research/freebuff_runs/fs_parlay_forward_legs.parquet`, Dec 1-16 2026 rows with
  `price_source == kalshi_ask` and sport NBA (zero-refit execution sanity check; never a gate,
  never pooled with F1/F2).

## 3. Pre-registered RFQ markup curve (Step 1)
- OLS: `log(clip(fill_fair,1e-9,inf)) = b0 + b1*log(max(n_legs,1)) + b2*conc_max_game`, unweighted,
  on the fill-level panel excluding flagged dates. Expect b1 < 0, b2 < 0.
- 95% cluster CIs: 1,000 draws, resampling date clusters and primary-game clusters independently.
- Descriptive bins ONLY (never used to fit): n_legs [1-2], [3-4], [5-7], [8-10], [11+];
  conc_max [1], [2], [3], [4+]. Report median fill_fair per bin.
- Extrapolation rule (fixed): the absolute fitted curve is out of support at K=2-5 with conc_max=1,
  where it can predict fill/fair > 1. Therefore:
  * PRIMARY regime `RFQ_REL`: apply only the incremental per-extra-leg markup relative to K=2,
    `m(K) = exp(b1*(log(K)-log(2)))` (b2*conc cancels because all simulated tickets are strictly
    cross-game, conc_max=1 in every stage). Effective combo ask `a_rfq = clip(a0/m(K), 1e-6, 0.999999)`.
  * SENSITIVITY regime `RFQ_ABS`: `m(K,1) = clip(exp(b0 + b1*log(K) + b2*1), 0, 1)` (cap at 1 =
    no better than posted price), `a_rfq = a0/m`.
  * Benchmark regime `ZERO`: `a = a0` (book implied-probability proxy, labeled proxy).
  `a0 = product of leg asks` (best_po/best_pu). All regimes are PROXY asks (not executable fills);
  they can never by themselves certify EDGE.

## 4. Pre-registered leg construction (fixed from FBQ-134/FBQ-074/FBQ-112)
- Primary probabilities: LightGBM (market-offset init_score=logit(nv_over); 350 rounds, lr 0.04,
  num_leaves 63, min_child_samples 50, colsample/subsample 0.8, reg_lambda 5, seed+100+bi) and
  logistic (C=0.5, 2000 iters) with the FBQ-074 PRIMARY_NUM feature set; fitted per fold.
- OOF splits: 2023-24 split into 4 chronological blocks, expanding train; F1 = fit 2023-24 ->
  test 2024-25; F2 = fit 2023-24..2024-25 -> test 2025-26. Zero shared gid/date. No test tuning.
- Candidate legs: chosen side by larger of (p_lgb - best_po) vs ((1-p_lgb) - best_pu);
  `claimed_edge = p_side - ask > 0`; ask is the book proxy best_po/best_pu.
- Approval: FBQ-074 meta-logit (15 META_COLS, train-only 80/20 date threshold tuning),
  `approved = meta_logit_score > 0.55` (FBQ-134's train-only thresholds; re-verified, not tuned).
  Only approved legs are used for the headline tickets. Unfiltered arms are NOT registered for
  the headline verdict (FBQ-134 already established the filter gain); they are not run here.
- Ticket sampling: FBQ-134 `sample_tickets`, 200 tickets per test date, K legs from K distinct gids,
  one leg anchored on the date, remaining legs sampled uniformly from the fold pool without
  repeating a game, seeds = 20261217 + 10000*(fold) + 100*K + const. Identical draws across regimes.
- LEG-MATCHED PAIRING (fixed): each rollover path and its single-shot comparator use the SAME legs.
  roll_2x2 = stage-1 K=2 legs on date t + stage-2 K=2 legs on the next available slate date t'
  (4 distinct gids across stages); paired single_K4 uses exactly those 4 legs in one ticket.
  roll_3x2 = stage-1 K=3 + stage-2 K=2 (5 distinct gids); paired single_K5 uses exactly those 5 legs.
  Stage-2 ticket index for stage-1 ticket i is `i mod n_tickets(t')`; stage-2 games must be disjoint
  from stage-1 games (resampled with a fixed seed if overlapping). This makes every paired delta
  a same-leg architecture/pricing comparison rather than a comparison of different random draws.

## 5. Pre-registered architectures and staking
- `single_K4`: one K=4 cross-game ticket, $1 face, one fee `f4=ceil(7*a4*(1-a4))/100`.
- `single_K5`: one K=5 cross-game ticket, $1 face, one fee `f5`.
- `roll_2x2`: stage 1 K=2 ticket on anchor date t; on win, reinvest the ENTIRE payout
  `1/(a1+f1)` into a stage-2 K=2 ticket with legs from the NEXT available slate date t' > t
  (cross-game vs stage 1, seed fixed). All-in cost of the path `c=(a1+f1)*(a2+f2)`;
  final payout `1/c` if both stages hit else 0; profit per $1 initial = `1/c - 1` or `-1`.
- `roll_3x2`: same but stage 1 K=3, stage 2 K=2; compare to single_K5.
- Staking families: `flat_$1` (fixed $1 per initial ticket, stop when wealth < $1) and
  `kelly25` (stake = 0.25*wealth, cap 25% of wealth; stage-2 reinvests full proceeds by definition).
  Bankroll <redacted>; ruin threshold wealth < $1; log-wealth growth = mean log(W_end/10) over 1,000
  date-block bootstrap paths; report median and mean.

## 6. Pre-registered metrics and tests
- ROI per variant: `sum(y - c)/sum(c)` with c = all-in cost (ask + exact taker fee; for rollovers
  c already contains both stage fees). Frozen evaluator preds put all-in cost in `p_market` with
  `fee_type=maker` (zero fee) to avoid double-counting; documented in outputs.
- Game-clustered and date-clustered 95% bootstrap CIs (1,000 draws) on every ROI and on paired
  deltas `roll_2x2 - single_K4` and `roll_3x2 - single_K5` (game cluster = anchor gid, date cluster
  = anchor date). One-sided p = P(delta <= 0); p_used = max(game p, date p).
- Variants evaluated: 3 regimes x 4 architectures x 3 windows (F1,F2,pooled) = 36 ROI tests;
  plus 12 paired delta tests (2 regimes [ZERO, RFQ_REL] x 2 pairs x 3 windows) = 48 registered
  tests; RFQ_ABS is a sensitivity only and its 12 ROI values are reported but excluded from the
  multiplicity family (declared here before running). BH and Holm applied over all 48 primary tests.
- Breakeven markup grid: b1 grid {-0.50,-0.45,...,0.00}; report the value where paired rollover-minus-
  single ROI delta crosses zero (pooled), with linear interpolation.
- EDGE gate (pre-registered): post-fee ROI > 0 with BOTH game- and date-clustered CI lower bound > 0
  on EXECUTABLE prices, n >= 50, BH q <= 0.05, blind_recompute PROMOTE_OK. All asks here are
  proxies/modelled, so EDGE cannot be certified unless an executable ask is supplied.
- Verdict: EDGE / DEPLOYABLE FIX (supported calibration, pricing, execution or risk change) / NO EDGE.

## 6b. Counting clarification (before running)
48 tests are registered in total: 36 ROI (12 per regime x 3 windows) + 12 paired deltas. The
pre-declared RFQ_ABS sensitivity ROI tests (12) are excluded from the primary multiplicity family,
so the primary BH/Holm family has 36 tests (24 ZERO/RFQ_REL ROI + 12 deltas); the 12 RFQ_ABS tests
receive their own separate correction. No test is added after seeing results.

## 7. Evaluator and promotion protocol
- Canonical row-level preds `outcome,date,gid,p_market,p_model[,fee_type]` saved for every variant;
  `frozen_evaluator.py eval --preds ... --study-id FBQ-148 --variant-id ...` run for every variant.
- Headline slice: pooled `roll_2x2` under RFQ_REL; `blind_recompute.py --preds <headline csv>
  --claimed <headline claims json> --claims-path headline` must return PROMOTE_OK before any claim.
- Nov 28-29 rows excluded from every fit; Dec 1-16 2026 is a secondary sanity check only.

## 8. Runtime / disk discipline
45-minute wall-clock budget; <200 MB intermediate files; write only under
`research/freebuff_runs/fbq148_*` and `research/freebuff_runs/fbq148_work/`; no commit until finished.
