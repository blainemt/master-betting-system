# FBQ-157 PRE-REGISTRATION (written before any test-season metric is computed)

Hypothesis: some NBA same-game pair archetype has OOS joint-hit lift J = P(A&B)/(P(A)P(B)) > 1.1348
(= exp(0.1262), SLQ-012 Kalshi RFQ same-game tax per pair) in BOTH F1 and F2, with cluster-bootstrap 95% CI LB > 1.1348.

Data: research/freebuff_runs/fs_nba_base.parquet, NBA main-line props (stat in pts/reb/ast/tpm). Outcome
over = (actual > line) (verified). Market proxy per leg: nv_over (Over) or 1-nv_over (Under). Proxy only.

Folds (strict chronological, zero gid overlap by construction of season split):
- F1: train 2023-24 -> test 2024-25
- F2: train 2023-24 + 2024-25 -> test 2025-26
- 2026-27 YTD is NOT present in fs_nba_base (last date 2026-04-12); forward Dec 2026 panel is secondary only.
- Rows dated 2026-11-28/29: none in these folds; none used.
- Tercile thresholds (pace_game, blowout_proxy) computed on TRAIN rows of each fold only.

Archetypes / variants (24 total, fixed now):
(a) same-player cross-stat, 6 pairs x {OO, UU}: (pts,reb),(pts,ast),(pts,tpm),(reb,ast),(reb,tpm),(ast,tpm)  -> 12
(b) teammates, per (gid,team): scorer = argmax pts line; guard = argmax ast line != scorer.
    b_scorer_guard_OO, b_scorer_guard_UU; rebounders R1 = argmax reb line, R2 = 2nd: b_reb_OU (R1 over, R2 under), b_reb_OO -> 4
(c) opponents: top-pts player per team, one pair per game (team pair), c_OO, c_UU x conditions
    {uncond, pace_top_tercile, blowout_bottom_tercile, both} -> 8
Total = 24 lift variants.

Primary statistic: J on test; BH and Holm over all 24 lift tests AND the 96 copula-vs-independence tests (4 copulas x 24).
Copulas (fit on TRAIN only, per variant, applied to latent U with P(A=1)=m_A): Gaussian (rho), Student-t (rho, nu in {3,5,10,30} chosen by train LL),
Clayton (theta in (0.01,20)), Gumbel (theta in [1,20]). Joint P11 = 1 - qA - qB + C(qA,qB), qA = 1-m_A. Fit by max train log-lik of the 2x2 table.
Secondary metric: test log-loss of joint outcome, copula vs independence (paired cluster-bootstrap CI on the difference).

Bootstrap: B = 1000 cluster bootstrap draws, RNG seed 20261217, clustered by gid and by date_et separately; report 95% CI (2.5/97.5 pct).

Headline slice (pre-registered, chosen by TRAIN-only lift, never by test): the variant with the highest TRAIN lift
(within its fold's train season) is the headline; its test rows are the canonical preds slice.
Verdict rule: a variant "clears hurdle" if test J > 1.1348 AND gid-cluster CI LB > 1.1348 in F1 AND F2.

Economic proxy (labelled PROXY): combo ask a = min(0.99, m_A*m_B*1.1348) (RFQ-tax proxy, not an observed quote).
Taker fee per contract = ceil(7*a*(1-a))/100. ROI = sum(y - a - fee)/sum(a + fee). Trade rule (pre-registered): buy iff P11 >= a.
Proxy ROI can never earn EDGE. Verdict labels: EDGE / DEPLOYABLE FIX / NO EDGE per task spec.

Dec 2026 forward (secondary, zero refit): fs_parlay_forward_legs NBA slice (7,280 alt-line legs, Kalshi asks). Same-entity and
teammate pairs only; realized joint hit vs product of asks. Not used for gating.

Hard limits: read-only data, no bets, no RFQ calls, no edits to frozen_evaluator.py / blind_recompute.py / experiment_log.jsonl.
