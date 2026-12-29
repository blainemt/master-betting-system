# PREREG_joint_copula.md

Paper only. Written 2026-11-30 PT, before any outcome scoring in this folder. One declared look on the evaluation window. No production change.

## Question

Do same-game legs hit jointly more often than the independent product of their marginals, and does an explicit one-factor Gaussian copula (or a pairwise covariance term) improve joint-probability calibration against realized all-legs-hit, on real timed Kalshi asks?

## Unverified claim to recompute (diagnostic, not a promotion gate)

Strategy Lab Exp 45 reported: on NBA YES sides with ask in [0.70, 0.85), one rung per (game, player, series), misses are over-dispersed by game with dispersion ratio 1.465 versus an independent null 5-95% range of 0.83-1.17. That calculation used Exp 43 cache dates Nov 6-30, which includes the barred Nov 28-29 window. The number is UNVERIFIED here.

Exact formula (copied from `research/strategy_lab/exp45_nba_7080_overconf.py`, to be recomputed, not copied):

- Keep NBA YES (or the `k_legs` equivalent: `league=="nba"` and the YES/over side as stored), `0.70 <= ask < 0.85`, binary grades only, one rung per (game, player, family/mtype series): the rung with ask closest to 0.775 (ties: lower ticker lexicographically).
- Let `shift = mean(y) - mean(ask)` on the analysis set (so the null has the right mean). `p_i = clip(ask_i + shift, 0.01, 0.99)`. Miss `m_i = 1 - y_i`.
- Group by game. `M_g = sum m`, `E_g = sum (1-p)`, `V_g = sum p(1-p)`.
- Dispersion ratio `D = sum_g (M_g - E_g)^2 / sum_g V_g`.
- Null: 2000 independent Bernoulli draws with those `p_i`, seed 20261130, report 5th-95th percentiles of D and `P(D_sim >= D_obs)`.
- Also report the same grouping by (game, team) if a team code can be parsed; otherwise mark that cut blocked.

Report D on (a) train only, (b) eval only, (c) train+eval pooled excluding Nov 28-29. (a) is descriptive. (c) is the recompute of the claim on the legal window. (b) is the confirmatory look. Do not use (a) or (c) to pick rho.

## Models (equations)

Marginal for the joint test (pre-registered, not fitted in this file):

- Primary marginal `q_i = ask_i` (the executable Kalshi ask). `k_legs` has no bid, so we cannot de-vig a mid. Label this "ask marginal, not classically de-vigged".
- Secondary marginal `q_i = R_prod(model_p, ask)` with the frozen rule, not refit:
  - `R_prod = w*model_p + (1-w)*ask` if `model_p` is present and `model_p < 0.95` and `w > 0`, else `ask`.
  - `w` is 0.13 for NBA props, 0.35 for NHL props, 0 otherwise (game lines and NFL).

Independence (I):

```
P_I(all hit | legs L) = prod_{i in L} q_i
```

Same-game groups are independent of each other. Within a game, I still uses the product.

Pairwise covariance term (P), one rho, same-game pairs only (Fréchet-clamped), matches `engine/alt_ladder.py`:

```
j(p,s,r) = p*s + r * sqrt(p*(1-p)*s*(1-s))
j = min(max(j, max(0, p+s-1)), min(p,s))
```

For a game with 2 legs, joint = j(q1,q2,rho). For a game with k>2 legs, apply a vine of successive pairwise conditionals is NOT used (that would be an extra variant). Instead, for k>2, model P defers to model C below. Tickets that never have more than 2 legs in a game may be scored under P.

One-factor Gaussian copula (C), one rho >= 0, same-game only:

Leg i hits iff

```
sqrt(rho) * G + sqrt(1-rho) * e_i  <=  Phi^{-1}(q_i)
```

with `G, e_i` iid N(0,1). Then

```
P(hit_i | G) = Phi( (Phi^{-1}(q_i) - sqrt(rho)*G) / sqrt(1-rho) )
P_C(all hit in a game) = integral prod_i P(hit_i | G) dPhi(G)
```

Integrate with Gauss-Hermite (60 nodes, probabilists' Hermite, weights renormalized to 1). Across games, multiply. `rho = 0` recovers I.

## Parameters and fitting

- Fit `rho` by maximum likelihood of each training game's full binary outcome vector under C, grid `rho = 0, 0.0025, ..., 0.60`, one global rho (variant C1).
- Variant C2: separate rho by league (nba, nhl, nfl) on train, same grid. Games with <2 legs in the analysis set are ignored for the fit (they do not identify rho).
- No other grids, no sign-allowed negative rho in C (a one-factor copula with rho<0 is not in this prereg). If the MLE is on the boundary 0 or 0.60, report that and still score, but the model cannot be a survivor.
- Pairwise P uses the same train rho as C1 (not a separately tuned pairwise moment), so it is not an extra fitted look; it is a computational approximation reported beside C1.

Fitted looks that count for multiplicity: C1 and C2 (two). I is the baseline, not a look. Primary and secondary marginals are two scoring columns of the same looks, not four models.

## Windows

All 2026-27 Kalshi-priced data. There is no 2021+ priced history on disk, so the "hold out 2026-27 only" design is not feasible. We use a within-season temporal split:

- Train (fit rho only): event `day` in 2026-11-06 through 2026-11-21 inclusive.
- Eval (the single confirmatory look): `day` in 2026-11-22 through 2026-11-27 inclusive.
- Barred: 2026-11-28 and 2026-11-29 are not opened for fitting or for choosing a rule (no paper-trial grades, no live ticket settlements from those dates). `k_legs` Nov 28 rows are dropped unread for y. Nov 29 is absent from `k_legs`.

Eval is 6 days, which fails a 14-day forward-holdout bar (IDEA-56). Promotion is therefore impossible this round even if C beats I. Results are exploratory OOS, labelled so.

## Sample (stated before testing)

Primary sample: `research/mass_search/data/k_legs.parquet`.

- Excluding Nov 28-29: 59,874 legs, 261 games, days 2026-11-06..2026-11-27 (18 days; no 11-07, 11-08, 11-09, 11-16).
- Every row has `ask` in (0, 0.90], `model_p`, graded `y`, and `tts_h > 0` (quote before start; tts min about 0.98 h, median about 5.85 h).
- Leagues: NBA 45,540, NHL 8,710, NFL 5,624. Families are mostly player props; a small game-line set (SPREAD 640, TOTAL 460) is included only in secondary cuts, not in the primary NBA/NHL/NFL prop copula fit.
- Train size (row counts, not outcomes): 38,708 legs. Eval: 21,166 legs.
- Ask coverage above 0.90: zero rows. The 0.90-0.99 band is blocked-no-data in this file.

Analysis set for C: for each (game, player, family), keep one rung — the ask closest to 0.85 if ask>=0.60, else drop. Favored side as stored in `k_legs` (`y` already aligned to the priced side). If `side`/`direction` is required to identify YES, use the row as already aligned (`y` is the outcome of the priced side). Document the exact filter in the results file.

Ticket-level samples (secondary; may be underpowered):

- Paper-trial `data/paper_trial_2026-11-06_to_2026-12-05/days/YYYY-MM-DD/tickets.json` plus that day's grades, for days in train/eval only. Nov 28-29 grade files are not opened. About 3 tickets per night, 17 legal nights with tickets (Nov 26 listed 0 embedded legs).
- `data/real_kalshi_combos.jsonl` (193 records) joined to existing `legs_file`s. Use only tickets whose placement date is before 2026-11-28 and whose settlement is present and is not a Nov 28-29 settlement. If the legal settled n is <20 tickets, ticket-level calibration is labelled non-evidence (still report the numbers).

Do not RFQ, do not fetch live quotes. Public files only. Exp 43 cache may be read-only reused if date-filtered to the same windows (exclude Nov 28-29); it is not the primary sample.

## Metrics (eval only for the decision)

On eval games, for k in {2,3,4,5,6,8,10}: for each game with at least k analysis legs, draw 30 random k-subsets (seed 20261131). Outcome = all k legs hit. Score P_I vs P_C (C1 and C2).

- Log loss and Brier, pooled and per k.
- Difference (I minus C): game-clustered bootstrap, B=2000, seed 20261132, percentile 95% CI. Positive favors C.
- Calibration: mean predicted joint vs realized all-hit rate, per k; and a logistic `y ~ a + b*logit(P)` (b ideal 1), reported, not used to pick a model.
- Ticket-level (if n allows): same log loss / Brier / calibration on whole tickets, clustering by the set of games on the ticket (bootstrap over tickets grouped by first game date if needed).

Kill / survive (exploratory; promotion still blocked by n_days < 14):

- C "survives" only if, on the eval k-subset bundle test using the ask marginal, BOTH log-loss and Brier differences (I minus C) have 95% CI strictly above 0, rho is interior (0, 0.60), and n_ask > 0 (here, every k_legs row has an ask).
- Otherwise C failed. Expect failure or a small, fragile gain.
- Ticket-level cannot promote a failed bundle test, and cannot promote on its own if n_tickets < 20.

## Multiplicity

Two fitted looks (C1, C2). Report both. No extra unofficial rhos. If a bug forces a rerun with the same prereg, say so and do not count a new look.

## Hard rules

No bets, no RFQs, no production edits, no Nov 28-29 grades or Nov 29 live settlements to fit or choose. Write Python to files; grep new files for ` ind` (allow independent, index, individual). No unbounded network. Verify every number from files. Confidence: high/moderate/low on each result.
