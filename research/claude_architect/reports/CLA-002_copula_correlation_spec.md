# CLA-002: Cross-sport parlay correlation and Gaussian / Student-t copula engine (architecture spec)

## Executive summary

1. **Build this engine as a joint-probability accounting and constraint layer, not as a source of edge.** More than ten prior studies in this repo tested copulas, caps and stacking rules; none was promoted, and the only out-of-sample gain over the independent product was a small one on NHL same-game combinations (§1). The engine's job is honest joint probabilities, removal of redundant and conflicting legs, and control of how many ladder tickets one game can kill.
2. **Marginals matter roughly ten times more than correlations at these probabilities.** At p = 0.90 per leg, a same-game pair with latent ρ = +0.25 changes the pair's joint by +1.2%, and ρ = −0.04 by −0.15%. Overstating every leg by one point cuts a 10-pick by 10.6% and a 25-pick by 24.4% (computed, §1.2). Calibration at the *selected* top-25, with a selection shrink, is therefore the first module.
3. **Real dependence is concentrated in a few cells.** Same player across stats (latent ρ 0.26 NBA, 0.58 NFL, 0.22 NHL), nested rungs and ML/spread pairs (structural), NHL teammates same stat (+0.10), NBA teammates same stat (−0.04), NFL game total with player overs (+0.09). Opponent and cross-game pairs are about zero. NCAAB props, NCAAF and MLB have no estimates and get fail-closed priors.
4. **The Student-t copula is a downside tool, not a conservative win-probability choice.** With the same ρ it raises both the all-hit and the co-miss probability (p = 0.90, ρ = 0, ν = 3: both-hit +1.0%, both-miss ×1.8). Use a game-grouped t for wipe-out and co-miss risk; never let it add win credit. Default ν = ∞ until a cell passes its out-of-sample gate.
5. **Long tickets are very sensitive to a tiny cross-game factor.** At p = 0.90, a slate-wide ρ of +0.02 multiplies a 25-pick's joint by 1.23 and −0.02 multiplies it by 0.77; both values are inside the measured confidence intervals. Every joint probability is therefore reported as a band, not a point.
6. **Poison score** = marginal fragility × conditional miss odds ratio × correlation concentration, all read from one simulation, plus a ladder-level "sole-killer mass". Swaps are made only when the joint objective improves, because hard bans on small negative ρ lost hit rate historically (R1 rule C4).
7. **Ladder builder:** one rung per market, structural bans, then a staged MILP (greedy fallback) that keeps each game inside one of the 10/15/20 tickets. With no dependence and no constraints it reproduces today's rank-slice construction, which is the regression test.
8. **Honest ladder arithmetic:** at 80% per leg the chance that any of the 10/15/20 tickets wins is 15%; at 90% it is 55%; at 95% it is 86%. An "~80% target" cannot make the ladder win most days; the 10-pick needs legs at 93%+ for a coin-flip.
9. **Evaluation** is walk-forward by ET slate date with a pre-registered arm ladder (independence → calibrated → structural → Gaussian → slate factor → t), slate-clustered inference, and one test look. A six-phase plan with numeric acceptance tests for Freebuff and OpenCode is in §13.
10. **Not verified here:** no data file was opened for new estimation; every ρ quoted is taken from existing reports and artifacts. All priors for unestimated cells are labelled as such (Appendix C).

---

- **Author:** Claude (Chief Quant & Pre-Live Auditor), spec only, 2026-12-26 (PT). No production file was edited.
- **Method:** source and report review with line citations, each re-read against its file after drafting; numeric checks of the copula math by closed form and quadrature, plus two seeded simulation cross-checks (scipy 1.18.1, no repo data loaded). No database, recorder, service, trading API, secret or environment variable was touched.
- **Labels used below:** **[V]** verified in code or a report in this repo; **[C]** computed in this session from formulas; **[H]** hypothesis or design proposal; **[P]** unverified prior.

## 0. Definitions

- **Leg** = one binary contract side. **Hit** = it settles in our favour.
- **Latent orientation:** each leg has a standard latent variable Z_i and hits iff Z_i ≤ Φ⁻¹(p_i). All correlations in this spec are in this *hit orientation*: positive ρ means the two legs tend to hit together. A physical correlation between two stats becomes a hit correlation by multiplying by the two legs' signs (+1 for over/YES-on-N+, −1 for under/NO-on-N+), as `parlay_lab/tickets.py:13` already does.
- **ET slate date** = date in America/New_York of (scheduled start − 6 hours), so games that tip after midnight ET stay on the previous slate.
- **Ladder** (CoS-089 live construction, `research/slate_planner/cos089_10_15_20_25_ladder_spec.md:87-95`) **[V]**: 10-pick = ranks 1–10; 15-pick = ranks 11–25; 25-pick = ranks 1–25; 20-pick = ranks 26–45; each leg on at most 2 tickets.

## 1. What the repo's own evidence already says

### 1.1 Prior studies and their design consequences [V]

| Study | What was tested | Result | Consequence for this engine |
|---|---|---|---|
| Parlay lab R1, dependence (`research/parlays/RESULTS.md:13-18`, `301-340`; artifact `data/parlay_corr_v1.json`) | Latent Gaussian ρ by pair type, NBA/NFL/NHL props through 2026-10-20, closing-consensus marginals, game-clustered bootstrap | Same player, different stat: 0.257 / 0.583 / 0.223. NHL teammates same stat +0.105. NBA teammates same stat −0.039. NFL game total with player overs +0.094. Opponents and cross-game ≈ 0 (cross-game CIs ±0.01 to ±0.04) | These are the v1 values. Only four cell families are non-zero |
| Parlay lab R1, tickets (`RESULTS.md:359-367`, `377-394`) | Build rules at 10/12/16 legs, 1,705–1,713 slate tickets per rule | Top-p (C1) hit 0.734 / 0.693 / 0.594. Copula-greedy stacking (C3) 0.738 / 0.691 / 0.588. Skip any pair with ρ < −0.03 (C4) 0.714 / 0.659 / 0.548 | Correlation-aware selection gave no gain; a hard ban on small negative ρ was worse because it forced lower-p legs |
| W44, B6, COMBO-RULES, Wave I (`research/NEGATIVE_RESULTS.md:2164-2166`, `2284-2288`, `2612-2620`, `2996`) | Soft-stack Gaussian copula; residual pair lifts; 432 floor/cap/cluster configurations | No promotion. B6: NHL holdout joint Brier gain +0.0004 [0.00015, 0.0007]; NBA none. "No stack family passes" | Expect near-zero joint-score gain outside NHL same-team and same-player cells |
| Large-parlay joint, Dec 1 (`research/large_parlay_joint_2026-12-01/RESULTS.md:16`, `27-36`, `47`) | Day and game factor copula on Kalshi asks | Cross-game ρ 0.000–0.005. Copula arms worse than the ask product on test. Ask product overstated k≥5 all-hit by about one third on test, reversed in the barred window. Flagged "edge" sets realised 11–30% of model expectation | Marginal regime drift and winner's curse dominate; build a selection shrink |
| Correlation Analyst v2 (`research/correlation/README.md:23-52`) | phi on real Kalshi legs, Dec 1–8 | Same player aligned +0.46 / +0.38; opposed −0.16 to −0.21. NHL teammates points NO+NO +0.14. NCAAB spread with total ≈ 0. Nested and ML/spread pairs +0.37 to +0.81 | Orientation-specific same-player cells; structural bans. phi is not latent ρ (§6.4) |
| Ticket arrangement (`research/ticket_arrangement/REPORT.md:8-11`, `47-58`) | 11 ex-ante arrangement rules on 52 real tickets | No arrangement won a ticket. Leg rules held up: ask ≥ 0.85, one rung per game line, veto cal_p − ask > 0.05. One game killed up to 18 of 29 tickets | Arrangement limits damage; leg quality decides wins. Keep a game inside one ticket |
| FBQ-287 (`research/freebuff_runs/fbq287_archimedean_clayton_gumbel_student_t_copula_tail_parlays.md` §4.1–4.3) | Clayton, Gumbel, Student-t vs Gaussian vs independent, 97k same-game bundles | Independent product had the best OOS log-loss in both folds. Fitted ν = 10 in most cells; ν = 3 only for NBA YES same-player. Copulas amplify marginal miscalibration | Default ν = ∞; t is a stress tool |
| FBQ-069, FBQ-119, FBQ-015, FBQ-084 (same directory) | Tail copulas on unders, NHL power-play units, blowout/pace regimes, NFL script-conditioned pairs | No edge. NHL same-team NO residual correlation +0.05 to +0.07 in every regime | No regime-conditioned ρ in v1 |
| FBQ-013, GH-020 (same directory) | Same-player pairs vs RFQ; simultaneous Kelly on overlapping tickets | FBQ-013: same-player dependence is real (joint ÷ product 1.08–1.68) and shows a conditional edge at sportsbook-proxy prices for NBA and NFL, but it is not deployable because no 2–3 leg same-player RFQ fill has been observed; NHL no edge. GH-020: no edge | Same-player stacks earn no modelled price credit |
| FBQ-666 (`...fbq666_decorrelation_disagreement_noise_floor_alt_anchors.md:372-473`) | Filters plus a 10/15/20/25 ladder simulation | No filter family passed. Real-ask ladder base rates in §9.1 | Baseline numbers for the ladder |
| EXT-006 (`...ext006_kalshi_key_number_middle.md`) | Key-number corridors | Key number 3 is real in NFL margins but already priced | Hooks are a robustness tie-break, not an edge |

### 1.2 Four computed facts that set the design [C]

Pair effect at high marginals (Gaussian copula, both legs at p):

| latent ρ | p = 0.80: joint ÷ product | p = 0.90: joint ÷ product | p = 0.90: P(both miss) |
|---:|---:|---:|---:|
| −0.21 | 0.976 | 0.993 | 0.0046 |
| −0.04 | 0.995 | 0.9985 | 0.0088 |
| 0 | 1.000 | 1.000 | 0.0100 |
| +0.10 | 1.013 | 1.004 | 0.0133 |
| +0.25 | 1.033 | 1.012 | 0.0193 |
| +0.58 | 1.089 | 1.034 | 0.0376 |

Marginal error (every leg overstated by e points, true p = stated − e):

| stated p | e = 1 pt: 10-pick / 25-pick | e = 2 pt | e = 3 pt |
|---:|---|---|---|
| 0.80 | 0.882 / 0.730 | 0.776 / 0.531 | 0.682 / 0.385 |
| 0.90 | 0.894 / 0.756 | 0.799 / 0.570 | 0.712 / 0.428 |
| 0.95 | 0.900 / 0.768 | 0.808 / 0.587 | 0.726 / 0.448 |

Slate-wide factor (equicorrelation ρ_x across all legs; joint ÷ independent product):

| p, n | ρ_x = −0.02 | −0.01 | +0.005 | +0.01 | +0.02 | +0.05 |
|---|---:|---:|---:|---:|---:|---:|
| 0.80, 10 | 0.89 | 0.95 | 1.03 | 1.06 | 1.11 | 1.27 |
| 0.80, 25 | 0.40 | 0.67 | 1.19 | 1.40 | 1.87 | 3.62 |
| 0.90, 10 | 0.97 | 0.98 | 1.01 | 1.02 | 1.03 | 1.08 |
| 0.90, 25 | 0.77 | 0.89 | 1.06 | 1.11 | 1.23 | 1.57 |
| 0.95, 25 | 0.93 | 0.96 | 1.02 | 1.04 | 1.07 | 1.17 |

Negative columns are the all-pairs bound (possible only for ρ_x ≥ −1/(n−1)). A single physical factor gives negative pairs only between legs with opposite signs, so these are a pessimistic corner, not a model.

Student-t vs Gaussian for one pair (same ρ, same marginals):

| p | ρ | ν | both hit ÷ product | both miss ÷ independent | tail dependence λ |
|---:|---:|---:|---:|---:|---:|
| 0.90 | 0 | ∞ | 1.000 | 1.00 | 0 |
| 0.90 | 0 | 10 | 1.003 | 1.25 | 0.007 |
| 0.90 | 0 | 5 | 1.006 | 1.50 | 0.050 |
| 0.90 | 0 | 3 | 1.010 | 1.82 | 0.116 |
| 0.90 | +0.25 | ∞ | 1.012 | 1.93 | 0 |
| 0.90 | +0.25 | 5 | 1.018 | 2.46 | 0.107 |
| 0.95 | +0.25 | 5 | 1.008 | 3.97 | 0.107 |

Reading: positive dependence *raises* a single ticket's all-hit probability. What hurts a ticket is negative dependence and overstated marginals. Positive dependence hurts at the *ladder* level, when correlated legs sit on different tickets and take several down together.

## 2. Review of existing code: what to reuse

| File | What it does [V] | Reuse | Issues to respect |
|---|---|---|---|
| `joint_dependence.py` | Paper exposure accounting. `game_key` namespaces events by league (`:5-8`). `factor_exposure` counts tickets per Player / Game / "Script (assumed)" over-under factor (`:11-42`). Docstring: "factor overlap is not a calibrated correlation" (`:1`) | **Reuse as the ladder exposure report** and the `game_key` convention | No team side, no spread legs, no probabilities. Keep it as the descriptive cross-check of the engine's concentration numbers |
| `parlay_lab/dependence.py` | `bvnorm` by Plackett integration, 20 Gauss–Legendre nodes (`:11-16`); binary pair log-likelihood (`:18-21`); grid + refinement MLE (`:25-51`); `pair_type` (`:53-58`); pair builder (`:60-83`); NFL game-total pairs (`:85-103`); estimate with game-cluster bootstrap and a two-way game bootstrap for cross-game pairs (`:105-128`) | **Reuse as estimator E1** (§6.1) and as the closed-form two-leg block probability | (a) ρ grid is −0.5 to 0.9 (`:23`); opposed same-player cells need −0.95. (b) Only over-side modal main legs are paired (`:62`); mixed sides rely on a sign flip. (c) `pair_type` never returns `GT` and returns `LAD` for same player and market (`:55`) |
| `parlay_lab/corr_v1.py` | Loads `data/parlay_corr_v1.json` and `data/parlay_calib_v1.json`; "deliberately not wired into the app" (`:1-9`) | **Reuse the pattern**: versioned artifact, loader only | — |
| `parlay_lab/payout_math.py` | Exact Poisson-binomial hit distribution (`:42-51`), gross EV on a payout schedule (`:54-57`), conditional break-even (`:79-96`). Independence is an explicit assumption (`:3-5`, `:181`) | **Reuse `validate_schedule` and the schedule tables.** Add a sibling that takes a simulated hit-count pmf instead of leg probabilities | Do not use `hit_distribution` for tickets with same-game legs |
| `parlay_lab/calib.py` | Platt and isotonic fit with n ≥ 30 (`:10-15`); walk-forward by month or season with pooled fallback under 500 rows (`:23-34`); clustered inference (`:36-38`); bucket reliability (`:44-52`); per-slate top-k hit rate (`:54-58`) | **Reuse `fit`, `predict`, `inference`, `buckets`, `topk`** | Isotonic failed its gates (`RESULTS.md:233-240`); use Platt. Pooled fallback spans sports and markets (`parlay_lab/run.py:109`); replace with hierarchical shrinkage (§4.3) |
| `parlay_lab/tickets.py` | Signed pair correlation, zero across sports (`:9-13`); rules C0–C5 including Genz sequential conditioning with common random numbers (`:30-60`); ticket joint by 20,000-draw MC with eigenvalue clipping (`:88-99`) | **Reuse the Genz conditional scorer** for greedy steps and the signed-ρ convention | 20,000 draws is below the blueprint's 100k minimum (`research/MODEL_BLUEPRINT.md:48`). `correlation()` returns 0 for `LAD` because the artifact has no `LAD` key; harmless there (one leg per player-market, `:62-63`) but unsafe if reused. By default `select_tickets` filters through `engine.parlay_rules.admit` and `combo_reasons` (`:19`, `:78`); research callers must pass `research_override_rules=True` |
| `parlay_lab/walkforward_dependence.py` | Fits ρ on strictly earlier dates, abstains under 20 games, asserts no leakage (`:14-26`) | **Reuse as the walk-forward skeleton** | Dates are PT (`:15`); switch to ET slate date |
| `parlay_lab/data.py` | Contract loader, main and derived alt legs, market-anchored NegBin mean solver (`:12-19`, `:57-91`) | **Reuse `nb_mean` and the dispersion fit** for the continuous-PIT estimator E2 | NBA, NHL, NFL props only (`:23`) |
| `engine/sim.py` | Gaussian-copula simulator: relationship types incl. `GT` (`:15-29`), `LAD` ρ = 1 (`:53-54`), missing pairs default to flagged zero (`:57-59`), PSD repair (`:32-43`), shared physical outcome for one player-stat (`:126-136`), 200k draws (`:97`) | **Closest existing core. Reuse its structure** for the new simulator | Gaussian only; no cross-sport or slate factor; repair is one-shot eigen-clipping |
| `engine/parlay.py` | Greedy ticket by expected log wealth on shared scenarios; `size_portfolio` joint Kelly over tickets (`:11-47`); refuses a third same-game leg when any pair lacks a fit (`:91-95`) | **Reuse `size_portfolio`** on the ladder's simulated win matrix if sizing is ever opened | `target_legs` limited to 10/12/16 (`:62`); needs true multiplicative prices (`:56-57`) |
| `engine/parlay_rules.py` | Kalshi admission and independent-product selector; one leg per player (`:254-257`); 2 legs per game (`:264-265`); same-game game-line joints not certified (`:266-271`); `MIN_JOINT_P = 0.10` (`:159`) | **Reuse the rule vocabulary**; do not route the ladder through it unchanged | A 25-pick needs every leg ≥ 0.912 to clear a 10% joint floor **[C]**. Whether the ladder touches `combo_reasons` was not verified |
| `models/gamelines_certified.py` | Bivariate-normal score model for NBA, NHL, CBB (`:26`); one covariance feeds ML, spread, total and team total (`:186-241`); `joint_probability` by ≥ 100k score draws, returned with `eligible=False` (`:327-372`) | **Reuse as the physical joint for same-game game-line blocks** | No NFL, NCAAF or MLB. `same_game_joint_certified` is false (`research/gamelines_certified_buckets.json:18`) |
| `research/live_snipe/preplacement_gate.py` | Live gate: model floor 0.80 (`:86`), no per-game cap unless passed (`:91`), 2 tickets per leg (`:95-96`), correlation flags `correlation_modeled` / `joint_correlation_model` (`:45-52`, `:1474-1514`) | **Integration target only.** Mirror its rules in pure functions with parity tests | Not to be imported or edited by the research package |

## 3. Architecture

```
derived leg panels ──► [A] leg schema + marginals ──► p_joint, sigma, certified, selection shrink
                                   │
derived pair panels ─► [B] taxonomy + estimation ──► parlay_corr_v2.json (rho, band, nu, status per cell)
                                   │
                       [C] dependence builder ─────► per-game blocks, slate-factor loadings, structural merges
                                   │
                       [D] joint engine ───────────► P_win band, hit-count pmf, co-miss, per-leg conditionals
                                   │
                       [E] poison score ───────────► F, D, C, PS, sole-killer mass, swap suggestions
                                   │
candidate pool ──────► [F] ladder builder ─────────► 10/15/20/25 tickets + ladder report
                                   │
                       [G] walk-forward evaluator ─► PREREG, results.json, gates
```

Proposed location **[H]**: a new subpackage `parlay_lab/cx/` (additive; imports from existing modules; edits none) and an artifact directory `research/copula_engine/`. Nothing is imported by the app, Bet Placer or the gate until §10.7 gates pass.

## 4. Module A: leg schema and marginal probabilities

### 4.1 Canonical leg record [H]

```
leg_id, venue, sport {nba,nfl,nhl,ncaab,ncaaf,mlb}, slate_date_et, event_id, start_utc
market_family {player_prop, spread, total, team_total, moneyline}, stat, player_id, team, opponent, line, side
sign_total, sign_margin, sign_player      # +1 / -1 / 0: how the leg moves with game total, own-team margin, the player's stat
p_model_raw, p_model_cal, p_mkt_nv, ask, bid, quote_ts, model_ts
p_joint, p_source, sigma_logit, cal_cell, certified
price_kind {real_two_sided, real_one_sided_ask, translated_fair, model_only}
flags: low_count_no_class, injury_tag, blowout_high, live, hook_class, structural_group
```

`price_kind` exists because several panels hold translated, non-executable prices (`fbq666...md:11`). Probability tests may use them; EV and ROI may not.

### 4.2 Vig-aware market probability

- Two-sided book quote: proportional de-vig, as in `parlay_lab/dependence.py:92-95` **[V]**.
- Kalshi with both sides: `p_mkt_nv = (yes_ask + 1 − no_ask) / 2`. With one side only: `p_mkt_nv = ask − o/2`, where o is the measured overround for that series (mean +2.8¢, `large_parlay_joint.../RESULTS.md:21`) **[V for the number, H for the rule]**.
- Fee-inclusive single-leg break-even for a taker at ask a: `a + 0.07·a·(1−a)` (fee form in `research/claude_architect/reports/CLA-001_cashout_audit.md` §3.1) **[V]**. At a = 0.90 this is 0.9063 **[C]**. The engine takes the fee as an injected function; combos are priced only from a real RFQ quote or the markup table in `engine/combo_haircut.py`.
- De-vig variants: check the W55 entry (`research/NEGATIVE_RESULTS.md:2223`) before testing any; its content was not read here.

### 4.3 Calibration map

1. Cell = sport × market family × side × line-distance bucket (`research/MODEL_BLUEPRINT.md:25`) **[V]**.
2. Walk-forward Platt per cell with `parlay_lab/calib.py:fit/predict`. Replace the pooled fallback by shrinking the cell's (intercept, slope) toward its parent (sport × family), then toward the identity map, with weight n/(n + 500) **[H]**. 500 matches the existing fallback threshold (`calib.py:31`).
3. `sigma_logit` = bootstrap SD over training slates of the calibrated logit at that p, plus a disagreement term k·|logit p_model_cal − logit p_mkt_nv| with k fitted walk-forward **[H]**.
4. `certified` follows the blueprint rule: OOS Wilson lower bound ≥ claimed p − 2 points with enough N (`MODEL_BLUEPRINT.md:26`) **[V]**. Uncertified legs never enter a real ladder.

### 4.4 Which probability feeds the joint

Model and market stay in separate columns (`MODEL_BLUEPRINT.md:13`) **[V]**. The joint uses `p_joint` with an explicit `p_source`:

- Gates inherited unchanged **[V]**: `p_model_cal ≥ ask` and `p_cal ≥ ask` (`cos089...md:53`); floor 0.80, 0.85 preferred (`cos089...md:52`).
- Ranking value `p_rank = min(p_model_cal, p_mkt_nv + 0.05)` **[H]**. The 5-point cap is the gap veto that held out of sample (`ticket_arrangement/REPORT.md:51`); standing orders already flag 8+ points (`BLAINE_STANDING_ORDERS.md:91`).
- `p_joint = p_rank` after the selection shrink below.

### 4.5 Selection shrink (winner's curse) [H]

The 25 highest-p legs of a slate are selected on a noisy estimate, so their mean p is biased upward. Evidence that this is material **[V]**: flagged model-over-price sets realised 11–30% of expectation (`large_parlay_joint.../RESULTS.md:47`); raw model 90–95% calls hit 87.5% (`parlays/RESULTS.md:9`); in FBQ-666's real-ask NBA panel the top-10 legs' implied mean model p was about 0.947 against a 0.913 realised leg hit rate over 8 dates (`fbq666...md:443`; implied p computed from the 0.5827 expected product **[C]**; 8 dates is descriptive only).

Rule: for each training slate take the top K by `p_rank` (K = 10, 25, 45) with `calib.topk`-style selection, pool those legs, and fit a second Platt map on them only. Apply it to today's selected legs. This calibrates the population that is actually bet.

### 4.6 Marginal sources by sport

| Sport | Props | Game lines | Status |
|---|---|---|---|
| NBA | Projection cache panels, NegBin / empirical (`parlay_lab/data.py`) | `models/gamelines_certified.py` | Props in ladder; game-line joints uncertified |
| NHL | Same | Same (discrete score mass, `:201-215`) | NHL/NCAAB YES and all NFL are hard-denied by the current tier gate (`cos089...md:18`) |
| NFL | Same; excluded while CoS-028 is open (`cos089...md:51`) | No graded model probability for NFL game lines (`research/nfl_specialist/CHECKLIST.md:62`) | Alt spreads rated by market price plus the hook module (§4.7) |
| NCAAB | None on Kalshi (`correlation/README.md:84`) | `gamelines_certified` (cbb) | Uncalibrated legs excluded (CoS-037, `cos089...md:51`) |
| NCAAF | None | No model found in the inputs read | Market-anchored only; 1 leg per game |
| MLB | None yet | None yet | Data contract only (§11); off until estimated |

### 4.7 Football alt-spread hook module [H]

Directive **[V]**: for ~80% football alt-spread legs favour −6.5, −2.5, +3.5, +7.5 (`BLAINE_STANDING_ORDERS.md:509`).

1. **Margin distribution.** Do not use a Normal: NFL margin-versus-spread SD is 12.2–12.8 and a 13.86-SD Normal misprices alt spreads by 3–9 points (`research/NEGATIVE_RESULTS.md:1970-1973`) **[V]**. Use `pmf(m | s) ∝ base(m − s) × κ(m)`: an empirical residual pmf around the closing spread s, times key-number multipliers κ fitted on strictly earlier seasons (NFL: `data/raw/nfl_games.csv`). The atoms at 3 and 7 belong to the scoring system, so they stay put when the mean moves.
2. **Rung probability.** p(L, side) = Σ_m pmf(m | s)·1{covers}. Half-point lines have no push.
3. **Hook robustness.** HR = (mass on the first winning integer) − (mass on the first losing integer). Favourite −2.5: P(win by 3) − P(win by 2) > 0. Favourite −3.5: P(4) − P(3) < 0. Good hooks: favourite −2.5, −6.5; underdog +3.5, +7.5. Bad hooks: favourite −3.5, −7.5; underdog +2.5, +6.5.
4. **Selection per game and side.** Among offered rungs with calibrated p in [0.78, 0.86] that pass every gate, choose the highest HR; break ties by higher p, then tighter spread. If none is in the band, take the nearest rung above 0.86. Never take a bad hook when a good one is within 3 points of probability.
5. **What this is not.** EXT-006 found the key number 3 is already priced **[V]**. The rule buys robustness to a one-point model error, not edge.
6. Illustration only (Normal, SD 12.5) **[C]**: 80% at −2.5 needs a ~13-point favourite; at −6.5 a ~17-point favourite; at +7.5 a ~3-point favourite; at +3.5 a ~7-point favourite. NCAAF needs its own pmf; none was found.

## 5. Module C: dependence model

### 5.1 Pair-type taxonomy

Status: **E** estimated in this repo, **S** structural, **P** unverified prior (Appendix C).

| Code | Pair | Latent ρ in hit orientation, with source | Status |
|---|---|---|---|
| `NEST` | Same player and stat at different rungs; two thresholds of one total; two spreads on one team | Comonotone on one physical latent. phi +0.37 to +0.65 (`correlation/README.md:52`) | S: one leg only |
| `ML-SPR` | Moneyline with a spread in the same game | Shared margin latent. phi +0.81 / +0.60 / −0.20 (`README.md:52`) | S: one leg only |
| `SP+` / `SP−` | Same player, different stat, aligned / opposed direction | NBA 0.257, NFL 0.583, NHL 0.223 (`data/parlay_corr_v1.json`); opposed = sign flip, confirmed negative on Kalshi (`README.md:31-34`) | E |
| `TM-S` | Teammates, same stat | NBA −0.039; NFL −0.003; NHL +0.105 | E |
| `TM-D` | Teammates, different stat | NBA −0.001; NFL −0.014; NHL −0.002 | E (≈ 0) |
| `OP-S`, `OP-D` | Opponents, same / different stat | All within ±0.02 | E (≈ 0) |
| `GT` | Game total with a player prop | NFL +0.094 [0.06, 0.12] | E for NFL; P elsewhere |
| `SIDE-TOT` | Spread or ML with the game total | NCAAB phi −0.04 [−0.08, +0.02] (`README.md:38`) | E for NCAAB (≈ 0); P elsewhere |
| `SIDE-PROP` | Team side with a player prop | Not estimable so far (`README.md:84`; `NEGATIVE_RESULTS.md:2620`). NHL team YES + same-team player YES is refused live unless modelled (`preplacement_gate.py:45-52`) | P |
| `QB-REC` | NFL/NCAAF quarterback with own receiver | Not measured in the inputs read | P |
| `XG` | Different games, same sport and slate | NBA 0.000 [−0.01, 0.01]; NFL −0.004 [−0.02, 0.01]; NHL +0.011 [−0.03, 0.04] | E (≈ 0, but see §5.4) |
| `XG-WX` | Outdoor games sharing weather | Weather rejected as a marginal factor (`NEGATIVE_RESULTS.md:1964`; FBQ-061); cross-game effect unmeasured | P |
| `XS` | Different sports | 0 by assumption (`parlay_lab/run.py:113`) | P |

### 5.2 Gaussian copula (default)

Z ~ N(0, R). R is block-diagonal by game, plus an optional slate factor (§5.4). Legs in different games are independent given the slate factor. This makes R positive semi-definite by construction across games; only small within-game blocks can need repair (§6.7).

### 5.3 Student-t copula: grouped by game

- X_i = Z_i / √W_g with W_g ~ χ²_ν/ν drawn once per game block g. Leg i hits iff X_i ≤ t_ν⁻¹(p_i).
- Tail dependence within a block: λ = 2·t_{ν+1}(−√((ν+1)(1−ρ)/(1+ρ))). Legs in different games share no W, so they have no tail dependence. A single global W would impose cross-game tail dependence that the data do not show.
- Policy, from §1.2 **[C]** and FBQ-287 **[V]**: the t-copula raises both corners. So (a) `P_win` used for gating and reporting comes from the Gaussian copula at the lower ρ band; (b) the grouped t is used for co-miss probabilities, the hit-count distribution's lower tail, the chance that all ladder tickets lose, and cash-out stress; (c) a cell's ν is ∞ unless it passes §10.7 gate G3; the stress run uses ν = 5.

### 5.4 Cross-game shared factors

Z_i = s_i·√ρ_x·F + √(1−ρ_x)·(block part), one factor F per sport and slate, where s_i is the leg's sign on league-wide scoring. Measured ρ_x is zero within ±0.01 to ±0.04 **[V]**, but that band is wide in ticket terms **[C]**: for a 25-pick at p = 0.90, the NBA interval [−0.01, +0.01] gives a joint multiplier of 0.89 to 1.11 and the NHL interval [−0.03, +0.04] gives 0.66 to 1.45. Rules:

- Carry ρ_x as a band [lo, hi] per sport from the `XG` bootstrap CI; report P_win at both ends.
- The lower end is the all-pairs bound and is deliberately pessimistic (§1.2 note). Narrowing the `XG` interval with more slates is the estimation task that most improves long-ticket probabilities.
- A per-slate calibration random effect and a slate factor are the same parameter. Estimate it once, as ρ_x; do not also add a per-slate random effect.
- Persistent calibration drift across weeks (hit minus ask −2.4, −2.8, then +0.7 points across three windows, `large_parlay_joint.../RESULTS.md:20`) is a *mean* shift, not a correlation. It is handled by rolling recalibration and by the bias scenarios in §9.4, step 6.

### 5.5 Structural pairs

`NEST` and `ML-SPR` pairs, and any same-game set of game-line legs, are not given a ρ. Their joint comes from the physical model: one latent with several thresholds (P(both) = min(p_a, p_b) when aligned; max(0, p_a + p_b − 1) when opposed), or `models/gamelines_certified.py:joint_probability` for ML/spread/total/team-total in NBA, NHL and CBB. The builder never selects them together; the simulator still handles them so a ticket that already holds such a pair can be priced for tracking or cash-out.

### 5.6 Version 2: game-script factor copula [H]

Regress each prop's normal score on the game's standardised total and signed margin residuals, by sport and stat: z = β_T·T* + β_M·s·M* + e. Pair correlations then follow from the loadings, which is the reduced form of the blueprint's "one joint simulation per game" (`MODEL_BLUEPRINT.md:15-16`). It needs game outcomes with closing spread and total per game, which exist for NFL (`data/raw/nfl_games.csv`) and are thin for NBA and NHL (`NEGATIVE_RESULTS.md:2288`). Build it only after v1 is evaluated.

## 6. Module B: estimating correlations

### 6.1 Estimators

- **E1, binary composite likelihood** (reuse `parlay_lab/dependence.py:rho_mle`, `estimate`). Input per pair: calibrated p₁, p₂ and outcomes. Fit marginal recalibration in the same fold first; R1 showed raw over-bias alone produces a lift of 0.93 with no dependence (`parlays/RESULTS.md:12`) **[V]**.
- **E2, continuous PIT** **[H]**. Where the realised stat and a predictive CDF exist (`actual`, `line`, market-anchored NegBin from `data.py:nb_mean`), compute a randomised PIT u, normal score z = Φ⁻¹(u), and estimate ρ by Kendall's τ: ρ = sin(πτ/2), averaged over 20 seeded randomisations. One continuous pair carries far more information than one binary pair at p ≈ 0.9, and the τ form is valid for the t-copula too.
- Both: cluster by game; cross-game cells use the two-way game bootstrap (`dependence.py:111-118`).
- **Threshold-stability test.** The copula assumption is that ρ fitted at main lines (p ≈ 0.5) holds at alt rungs (p ≈ 0.9). Fit each E cell separately on main-line pairs and on alt pairs (excluding `NEST`). FBQ-287's Gaussian fits on fair ≥ 0.80 NO pools (0.24 same player, 0.03–0.04 teammates, 0 opponents) agree with the main-line values **[V]**; re-check per fold.

### 6.2 Cell hierarchy and shrinkage [H]

Cell = sport × pair type × stat pair × side combination. Parents: sport × pair type; then pair type pooled across sports; then the Appendix C prior.

1. z_c = atanh(ρ̂_c); v_c = game-cluster bootstrap variance of z_c.
2. Parent mean μ = precision-weighted mean of its children; between-cell variance τ² by DerSimonian–Laird, floored at 0; with fewer than 3 children inherit τ² from the next level up.
3. Shrunk estimate: z̃_c = w_c·z_c + (1 − w_c)·μ with w_c = τ²/(τ² + v_c), subject to the cap in step 5. Mean-squared error: w_c²·v_c + (1 − w_c)²·τ². A cell with no data takes μ and variance τ² + Var(μ).
4. ρ̃ = tanh(z̃). Band [ρ_lo, ρ_hi] = tanh(z̃ ∓ 1.645·√MSE).
5. Cap: w_c may not exceed G_c/(G_c + 50), where G_c is the cell's game count. This is the form W44 used (`NEGATIVE_RESULTS.md:2166`); it stops a thin cell with an optimistic bootstrap variance from dominating its parent.

### 6.3 Degrees of freedom

With ρ̃ fixed, profile the pairwise t-copula likelihood over ν ∈ {3, 4, 5, 7, 10, 15, 30, ∞} per sport × pair type, on E2 scores where available. Keep ν = ∞ unless the gain over Gaussian has a game-clustered CI excluding 0 in validation.

### 6.4 phi is not latent ρ

The app's `data/correlations.json` holds binary Pearson values used as latent ρ; "these are different estimands" (`parlays/RESULTS.md:299`) **[V]**. Conversion: solve Φ₂(Φ⁻¹p, Φ⁻¹q; ρ) = pq + φ·√(p(1−p)q(1−q)). Examples **[C]**: φ = +0.14 is ρ = 0.22 at p = q = 0.5 but 0.32 at 0.9; φ = +0.46 is ρ = 0.66 at 0.5 and 0.75 at 0.9; φ = −0.21 is impossible at p = q = 0.9 (the bound is −0.111). Every phi-based rule in `research/correlation/correlation_rules.json` must be converted with its own cell marginals (`hit_a`, `hit_b`) before use.

### 6.5 Sample rules and fail-closed defaults

- A cell is **E** only with ≥ 30 games (`dependence.py:128`), ≥ 100 pairs, and the same sign in both halves of the training window (`correlation/README.md:20`) **[V]**. Otherwise it takes its parent's value and status.
- **P cells:** band = [min(0, μ − 2σ), max(0, μ + 2σ)], so it always contains zero.
- **Pessimistic-band rule.** By Slepian's inequality the Gaussian all-hit probability is non-decreasing in every pairwise ρ; the same holds for the grouped t, which is Gaussian given its mixing variables. So a ticket's conservative `P_win` uses ρ_lo for every pair, and a pair's conservative co-miss probability uses ρ_hi. Neither needs a search. Ladder-level events (at least one ticket wins; all tickets lose) are not monotone in ρ, because the same correlation helps inside a ticket and hurts across tickets. They are evaluated at both band ends and the worse value is reported (§9.4, step 6).
- A sport whose within-game cells are all P (NCAAF, MLB; NCAAB props) is limited to **one leg per game** until estimated.

### 6.6 Artifact `research/copula_engine/parlay_corr_v2.json` [H]

```
{version, fit_through_slate_et, estimator, folds,
 cells: {"nba|SP+|points+threes|over_over": {rho, rho_lo, rho_hi, nu, status, n_pairs, n_games,
                                             parent, shrink_weight, threshold_stability_p}},
 slate_factor: {"nba": {rho_x, lo, hi}, ...}}
```

### 6.7 Building R

Per game block: fill from the artifact; merge structural legs onto shared latents; project to the nearest correlation matrix by alternating projections (Higham) only if the smallest eigenvalue is negative. Report the Frobenius distance of the repair and **fail closed above 0.05** (drop the block's lowest-ranked leg and retry).

## 7. Module D: joint probability of a ticket

### 7.1 Two estimators

1. **Block-conditional (primary for `P_win`).** Conditional on the slate factors F and bias draws δ, games are independent: P_win = E[Π_g P_g(F, δ)]. P_g is exact for one leg, closed form for two (`bvnorm`), and a small Genz or MC integral for three or more. Integrate F by Gauss–Hermite (48 nodes, as `large_parlay_joint.../PREREG.md:29`). This has no rare-event problem even at P_win = 0.004. For a band end with ρ_x < 0, use the same integral with an imaginary loading and take the real part (valid for ρ_x ≥ −1/(n−1); reference value in Appendix B, confirmed here by simulation).
2. **Full copula Monte Carlo (for everything else).** Draw hits for every leg on the slate once; read all tickets, the hit-count pmf, co-miss frequencies, ladder events and per-leg conditionals from the same draws.

```
for each draw:
    F_s ~ N(0,1) per sport                     # slate factor
    delta_f ~ N(-b_f, 0) by default            # bias scenario; b_f = 0 in the base run
    for each game block g:
        e ~ N(0, I);  Z_g = sqrt(rho_x)*s*F + sqrt(1-rho_x)*(L_g @ e)
        if grouped_t:  W_g ~ chi2(nu_g)/nu_g;  U = T_nu(Z_g / sqrt(W_g))
        else:          U = Phi(Z_g)
    hit_i = U_i <= expit(logit(p_i) + delta_f(i))
```

- Antithetic pairs; seed = hash(slate_date_et, artifact version); common random numbers across candidate tickets.
- Draws: at least 200,000 (matches `engine/sim.py:97`; blueprint minimum is 100k). Plain MC needs N ≥ (1 − P)/(P·r²) for relative SE r; for r = 2% that is 4,642 at P = 0.35 and 655,394 at P = 0.0038 **[C]**, which is why `P_win` uses estimator 1.
- Acceptance: estimators 1 and 2 agree within 3 MC standard errors.

### 7.2 Outputs per ticket

`p_indep`, `p_win_lo`, `p_win_hi` (Gaussian, ρ and ρ_x bands), `p_win_t` (stress), `hit_pmf`, `p_one_miss`, `n_eff`, per-leg conditionals, `mc_se`, `psd_repair`, `missing_cells`. Report `p_win_lo` as the headline. `n_eff = n² / Σ_ij R_ij²` implements the "log effective_n_bets" lesson (`BLAINE_STANDING_ORDERS.md:312`).

### 7.3 Consumers outside the ladder

Live Tracker's `hit_pct` is an independence product and the cash-out rule applies a correlation penalty with the wrong sign for positively dependent legs (CLA-001 finding H4) **[V]**. The same engine, called on the remaining open legs with live p, supplies the missing joint. That wiring belongs to the cash-out redesign brief, not this one.

## 8. Module E: poison-leg score

For leg i on ticket T, all from the §7 run:

- **Marginal fragility** F_i = (1 − p_i^L) / (1 − 0.80), with p_i^L = expit(logit p_i − 1.2816·σ_i), the 10th percentile. F_i > 1 means the lower bound is under the 0.80 floor. To keep F_i ≤ 1 a leg needs p ≥ 0.846 at σ = 0.25 and p ≥ 0.862 at σ = 0.35 **[C]**, in line with "0.85 preferred".
- **Joint downside contribution** D_i = [(1 − c_i)/c_i] ÷ [(1 − p_i)/p_i], where c_i = P(leg i hits | all other legs hit) = P_win(T) / P_win(T without i), at ρ_lo. D_i is the factor by which the rest of the ticket changes this leg's miss odds. D_i > 1: the leg fights the ticket. D_i < 1: aligned.
- **Correlation concentration** C_i = 1 + Σ_j |ρ̄_ij| over every other leg on the whole ladder in the same game, with ρ̄ the larger band end in absolute value.
- **Poison score** PS_i = F_i × D_i × C_i.
- **Sole-killer mass** SK_i = Σ_{tickets t containing i} P_win(t)·(1 − c_{i,t})/c_{i,t}: the expected number of ladder tickets lost with this leg as the only miss.

Reference values at p = q = 0.90 **[C]**: ρ = −0.21 → c = 0.894, D = 1.07; ρ = −0.04 → D = 1.015; ρ = +0.25 → D = 0.89; ρ = +0.58 → D = 0.67; ρ = −0.50 → D = 1.12 (1.26 at p = 0.80).

Worked example **[C]**: a 0.90 leg with σ = 0.25 has p^L = 0.867 and F = 0.66. Alone: PS = 0.66. With an opposed same-game partner at ρ_lo = −0.21: D = 1.07, C = 1.21, PS = 0.86. A 0.82 leg with σ = 0.35 has p^L = 0.744 and F = 1.28: dropped on fragility alone.

Actions (initial thresholds, to be validated in §10) **[H]**:

| Condition | Action |
|---|---|
| F_i > 1 | Remove from the pool |
| D_i > 1.05 | Run the replacement test |
| C_i > 1.5 | Check the per-game cap and game exclusivity |
| PS_i in the slate's top decile, or SK_i in the top 3 | Run the replacement test; if kept, place the leg on the ticket with the lowest P_win |

**Replacement test:** swap leg i for the best eligible substitute; accept only if the ladder objective (§9.1) improves by more than 2 MC standard errors. This is the decision rule; PS is the screen. The reason is R1's C4 result: banning small negative ρ outright cost about 2–5 points of ticket hit rate.

## 9. Module F: ladder construction

### 9.1 Objective and honest base rates

Blaine's wording is "to guarantee a win" (`BLAINE_STANDING_ORDERS.md:484`). No parlay is guaranteed (`cos089...md:46`). The matching objective is **U = P(at least one of the four tickets wins)**, with Σ log P_win(t) as tie-break. The 25-pick wins only when the 10- and 15-pick both win, so U = P(10-pick ∪ 15-pick ∪ 20-pick).

Independent legs, equal p **[C]**:

| per-leg p | 10-pick | 15-pick | 20-pick | 25-pick | P(≥ 1 wins) |
|---:|---:|---:|---:|---:|---:|
| 0.80 | 10.7% | 3.5% | 1.2% | 0.4% | 14.9% |
| 0.85 | 19.7% | 8.7% | 3.9% | 1.7% | 29.5% |
| 0.90 | 34.9% | 20.6% | 12.2% | 7.2% | 54.6% |
| 0.93 | 48.4% | 33.7% | 23.4% | 16.3% | 73.8% |
| 0.95 | 59.9% | 46.3% | 35.8% | 27.7% | 86.2% |
| 0.97 | 73.7% | 63.3% | 54.4% | 46.7% | 95.6% |
| 0.98 | 81.7% | 73.9% | 66.8% | 60.3% | 98.4% |

Per-leg p needed for a 50% ticket: 0.933 (10), 0.955 (15), 0.966 (20), 0.973 (25). A realistic mix (ranks 1–10 at 0.95, 11–25 at 0.90, 26–45 at 0.85) gives 59.9% / 20.6% / 3.9% / 12.3% and P(≥ 1) = 69.4%.

Real-ask ladder base rates already in the repo (`fbq666...md:434-473`; 5–16 dates each, descriptive) **[V]**. These are the top K legs by model p from each panel's whole 80c+ pool, with no ladder gates applied:

| FBQ-666 panel | Dates | Top-10 / 15 / 20 / 25 ticket hit | Leg hit |
|---|---:|---|---:|
| `NCAAB_F3` | 15–16 | 93.8% / 93.8% / 93.3% / 93.3% | 0.98–1.00 |
| `F3_audit_NCAAB` | 7–8 | 87.5% / 75.0% / 75.0% / 71.4% | 0.96–0.97 |
| `F3_audit_NBA` | 8 | 50.0% / 37.5% / 25.0% / 25.0% | 0.90–0.91 |
| `F3_audit_NHL` | 5–7 | 42.9% / 28.6% / 14.3% / 20.0% | 0.94–0.95 |

### 9.2 Constraints (inherited, not re-derived) [V]

1. Each leg on ≤ 2 open same-slate tickets, counting grid tickets (`cos089...md:22`; `preplacement_gate.py:95-96`).
2. All CoS-089 leg gates (`cos089...md:48-57`) and CoS-094 low-count NO rules (`:59-72`).
3. One leg per player (`cos089...md:55`).
4. No per-game cap exists in the live gate by default (`preplacement_gate.py:91`). This spec proposes `max_legs_per_game = 2` for ladder tickets **[H]**; it is a parameter and must be reconciled with Blaine Rule 7 before any wiring.

New constraints **[H]**: one rung per (game, market family, side); no `NEST` or `ML-SPR` pair on a ticket; same-game pair allowed only if both players differ and ρ_lo ≥ 0; no pair with ρ_lo < −0.15; one leg per game where within-game cells are P; `n_eff ≥ 0.9·n` per ticket; at most 40% of a ticket from one sport × market family when the pool allows (GH-020 used a 0.4 sport cap).

### 9.3 Three structural results [C]

1. **Under independence the top-10 nest is optimal.** With the 25 legs fixed and product c, the chance that the 10- or 15-pick wins is x + c/x − c, where x is the product of the 10-pick's probabilities. This is convex in x, so the best split is an extreme: the ten highest (product a) or the ten lowest (product b). With m the product of the middle five, the difference is (a + bm) − (b + am) = (a − b)(1 − m) ≥ 0, in favour of the top ten. A sampling check agreed: none of 600,000 random splits beat it. So today's rank slices are the correct no-dependence solution.
2. **Aligned same-game legs belong on the same ticket.** Pair at p = 0.90, other legs 0.90: ρ = +0.25 gives U = 0.4860 together vs 0.4820 split (independent 0.4828); ρ = +0.58 gives 0.4922 vs 0.4803.
3. **A conflicting pair is better split or dropped.** ρ = −0.10: 0.4818 together vs 0.4830 split.

Effects per pair are fractions of a point. They become large for structural overlap: on Dec 8 three rungs of one total sat on four tickets and one result killed all four (`ticket_arrangement/REPORT.md:57`). Hence the rule: **a game appears in at most one of the 10-, 15- and 20-pick.**

Also **[C]**: full nesting (Design A) has P(≥ 1) = P(10-pick) = 34.9% at p = 0.90; the live construction has 54.6%. The live design is the better structure for this objective.

### 9.4 Algorithm

1. **Pool.** Apply §9.2 gates. Collapse to one rung per (game, family, side): highest p^L, except football alt spreads, which use §4.7. Remove legs with F_i > 1.
2. **Configurations.** Per game: every eligible single leg, plus every eligible aligned pair. Value v = log P_block at ρ_lo (singles: log p; pairs: log `bvnorm`). Size 1 or 2.
3. **Stage 1, best 25.** Choose configurations (at most one per game) totalling 25 legs to maximise Σ v, under sport/family and CoS-094 caps and with prior grid exposure 0. This is a multiple-choice knapsack; solve with `scipy.optimize.milp` or by dynamic programming over (games, legs used).
4. **Stage 2, split.** Choose which Stage-1 configurations total exactly 10 legs to maximise their Σ v (dynamic programming). They form the 10-pick; the rest form the 15-pick; the union is the 25-pick. Each game is then on exactly one of the two.
5. **Stage 3, 20-pick.** Repeat Stage 1 for 20 legs on the remaining pool, excluding Stage-1 games when the pool allows (soft penalty otherwise), prior exposure ≤ 1. If fewer than 20 qualify, drop the 20-pick and log why (`cos089...md:93`).
6. **Stage 4, poison pass.** Run §7 on the ladder under a small scenario set: (ρ_lo, ρ_hi) × (base; each calibration family biased by −0.25 logit, one at a time). Objective = mean U − 0.5·(mean U − min U). Run §8 replacement tests until no accepted swap.
7. **Report.** Per ticket: §7.2 fields. Per leg: p columns, σ, F, D, C, PS, SK, hook class. Ladder: U band, P(0 wins) under the grouped t, expected wins, tickets-per-game table (`joint_dependence.factor_exposure`), every constraint value.

CoS-094 interaction: a capped low-count NO leg may sit on only one ticket per slate. The current spec keeps it on one ticket and substitutes another leg on the second (`cos089...md:76-80`), so the 25-pick stops being exactly the 10-pick plus the 15-pick. Simpler alternative **[H]**: make capped NO legs eligible for the 20-pick only, which keeps the nest intact; fall back to the documented substitution rule if the pool is thin.

Greedy fallback (no solver): repeatedly add the configuration with the largest v per leg that keeps all constraints, then 1-swap local search. Regression test: with all ρ = 0, no same-game pairs and no caps binding, both paths return ranks 1–10, 11–25, 26–45.

### 9.5 Diversification across sports

Under mean-zero calibration error, concentrating in one model family does not lower expected P_win. It raises the chance the whole ladder rests on one broken model. The sport × family cap and the "one family biased" scenarios are a robustness choice, labelled as such.

## 10. Module G: evaluation protocol

### 10.1 Time and leakage rules

1. Unit of time: ET slate date (§0). Expanding window. Artifacts used on slate D have `fit_through < D`, and every training outcome was final before D's first decision time.
2. Decision-time inputs only. Marginals for the test slate come from quotes time-stamped before the build (after the T-75m injury refresh, before first tip − 15 min, `cos089...md:98-102`). Closing lines may train ρ but may not score a test slate.
3. Everything fitted is fitted in-fold: calibrators, selection shrink, ρ, ν, τ², key-number multipliers, thresholds, RFQ markup.
4. One rung per player-market in every pair fit; `NEST` pairs excluded.
5. Scratches: report a sensitivity with did-not-play counted as a loss, the Kalshi case (`nfl_alt_dispersion_2026-12-04/PREREG.md:33`).
6. Keep the repo's exclusion of 2026-11-28 and 11-29 from fits (LPJ PREREG `:19`; FBQ-287 §2). Season 2025+ is not blind for the projection panels (`parlays/PREREG.md:11`).
7. PREREG committed before scoring; one test look enforced by a stamp file (LPJ pattern); BH q = 0.10 across the confirmatory family (`parlays/PREREG.md:83`).

### 10.2 Arms

| Arm | Marginals | Dependence |
|---|---|---|
| M0 | Decision-time vig-free market p | Independent |
| M1 | Calibrated p with selection shrink | Independent |
| M2 | M1 | Structural pairs only |
| M3 | M1 | M2 + Gaussian pair-type ρ̃ |
| M4 | M1 | M3 + slate factor |
| M5 | M1 | M3 with grouped t |

Builders: B0 = current rank slices; B1 = rung collapse + structural bans + game exclusivity; B2 = B1 + poison pass.

Stated prior **[H]**: M1 can beat M0; M3–M5 will be close to M2 on one-leg-per-game tickets and can only separate on tickets holding same-game pairs.

### 10.3 Metrics

- **Leg:** Brier, log-loss, bucket reliability for p ≥ 0.80, top-K hit minus mean p for K = 10, 25, 45.
- **Pair, by type:** predicted vs realised P(both hit) and P(both miss). The both-miss comparison is the direct test of t against Gaussian.
- **Ticket joint:** Brier and log-loss of the all-hit indicator against each arm's `p_win`; calibration ratio Σy/Σq with slate-clustered bootstrap (method of `parlay_lab/run.py:92-97`); reliability by predicted decile.
- **Hit count:** log score of the realised number of hits under the predicted pmf, and dispersion ratio Σ(k − E k)² / Σ Var(k). This uses every ticket, including losers, and is the most powerful dependence test available.
- **Ladder:** realised vs predicted hit rate per K, P(≥ 1), expected wins, legs-missed distribution; paired by slate across builders.
- **Poison validation:** do legs in the top PS decile miss more than their p_joint implies, and do tickets holding a flagged leg fail more than predicted?
- Tickets for calibration scoring: the builder's ladders plus 200 random eligible tickets per slate and size (overlapping, so the cluster is the slate).

### 10.4 Power

Ticket wins are a weak endpoint. Detecting 35% → 40% on the 10-pick at 80% power needs about 1,470 slates per arm in an unpaired comparison **[C]**. Promotion therefore rests on leg-level and hit-count scores; ticket hit rates are reported with intervals and not used alone.

### 10.5 Gates

| Gate | Requirement |
|---|---|
| G1 marginals | M1 vs M0 leg Brier difference < 0 with slate-clustered CI excluding 0; no top-K hit decline over 1 point (R1's gate) |
| G2 joint calibration | Calibration-ratio CI covers 1 and lies inside [0.85, 1.15] for each K on ≥ 30 test slates |
| G3 dependence, per cell | Arm with the cell's ρ̃ (or ν) beats the arm without it on joint log-loss, CI excluding 0, on tickets containing that pair type. Otherwise the cell is set to 0 (or ν = ∞) |
| G4 builder | B1/B2 vs B0: selected-leg hit rate not worse (CI lower bound ≥ −0.5 point), realised P(≥ 1) not worse, G2 holds on its tickets |
| G5 operations | Deterministic re-run, under 60 s per slate, parity with the live gate on fixtures |

Status path: `UNWIRED` → `SHADOW_PAPER` → `LIVE_DEPLOYED` through the closed-loop ledger (`BLAINE_STANDING_ORDERS.md:466`). Any live wiring is a separate, owner-approved change.

### 10.6 Do not retest

Positive stacking as a hit-rate lever; blanket bans on small negative ρ; Archimedean tail copulas on same-game bundles; blowout or pace regime-conditioned ρ; weather as a marginal factor; key-number corridors as an edge. All are logged negatives (§1.1).

## 11. Data inputs (names only; no database is to be opened)

Existence checked by directory listing only; contents are as described by the cited reports, not inspected here.

| Artifact | Described content | Use |
|---|---|---|
| `data/projection_cache/{nba,nhl,nfl}_*_scored.pkl`, `*_raw.pkl` | Prop contracts with consensus vig-free p, line, actual, outcome (`parlays/PREREG.md:7-9`) | Historical props: E1, E2, calibration |
| `data/raw/nfl_games.csv` | nflverse scores, closing total and odds (`dependence.py:89-97`) | NFL totals, margin pmf |
| `research/freebuff_runs/fs_parlay_legs.parquet` | Multi-season derived leg panel with fair, ask, hit, game, player, market, side (FBQ-287 §2) | Main historical leg panel |
| `research/freebuff_runs/fs_parlay_forward_legs.parquet`, `corr_legs.parquet` | Dec 2026 forward legs; `corr_legs.parquet` has NBA 7,280, NCAAB 51,799, NHL 1,492 rows (`research/freebuff_runs/corr_build_summary.json`) | Forward pair estimation, NCAAB game lines |
| `research/freebuff_runs/corr_pair_stats.csv`, `corr_oos_stats.csv`, `corr_rules.json` | Pair statistics with fit/test phi | Cross-check of E cells |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` | Timestamped Kalshi quote snapshots from 2026-12-03 (`fbq666...md:9`) | Decision-time marginals for test slates |
| `research/mass_search/data/k_legs.parquet`, `g_lines.parquet` | Kalshi legs with ask, model_p, outcome, game (LPJ PREREG `:13`); game lines | Kalshi-ask cells, slate factor |
| `research/forward_tracker/log.jsonl`, `results.jsonl` | Pre-tip snapshots and results (`correlation/README.md:9`) | Forward legs |
| `data/real_kalshi_combos.jsonl` | Real combo orders and leg grades | RFQ markup, real-ticket scoring |
| `data/parlay_corr_v1.json`, `data/parlay_calib_v1.json`, `data/parlay_alt_calib_v1.json`, `data/parlay_side_calib_v1.json` | R1 and R2 artifacts | v1 priors, replication target |
| `research/correlation/correlation_rules.json`, `pair_stats.csv` | Kalshi and Dabble phi rules | Orientation cells after §6.4 conversion |
| `research/gamelines_certified_buckets.json` | Game-line certification registry | `certified` flag |
| `data/dabble_payouts.json` | Payout schedules | Partial-payout EV from the hit pmf |

Gaps: no NBA/NHL historical totals panel (`NEGATIVE_RESULTS.md:2288`); no NCAAF or MLB leg panel found; NFL props and NFL game-line probabilities are not ladder-eligible today. If a needed field exists only in a database, the request goes to the data owner for a derived export.

## 12. Interfaces

```python
# parlay_lab/cx/schema.py
@dataclass(frozen=True)
class Leg: ...                                   # fields of section 4.1
def from_kalshi_row(row: Mapping) -> Leg
def structural_group(a: Leg, b: Leg) -> str | None          # 'NEST' | 'ML-SPR' | None

# parlay_lab/cx/marginals.py
def devig_two_sided(over_price: float, under_price: float) -> float
def kalshi_mid_nv(yes_ask: float, no_ask: float | None, overround: float) -> float
def fit_cell_calibrators(train: pd.DataFrame, cells: Sequence[str]) -> dict
def fit_selection_shrink(train: pd.DataFrame, ks=(10, 25, 45)) -> dict
def joint_input(leg: Leg, calibrators: dict, shrink: dict) -> tuple[float, float, str]   # p_joint, sigma_logit, p_source
def football_alt_rung(rungs: Sequence[Leg], margin_pmf: Mapping[int, float], band=(0.78, 0.86)) -> Leg | None

# parlay_lab/cx/taxonomy.py
def pair_type(a: Leg, b: Leg) -> str                         # codes of section 5.1
def hit_sign(a: Leg, b: Leg, pair_type: str) -> int

# parlay_lab/cx/estimate.py
def build_pairs(legs: pd.DataFrame, seed: int) -> pd.DataFrame
def fit_cell_e1(pairs: pd.DataFrame) -> dict                 # wraps parlay_lab.dependence.estimate
def fit_cell_e2(pit_pairs: pd.DataFrame, n_random=20) -> dict
def shrink_cells(raw: dict, priors: dict) -> dict
def phi_to_latent(phi: float, p: float, q: float) -> float
def fit_nu(pairs: pd.DataFrame, rho: float, grid=(3, 4, 5, 7, 10, 15, 30, math.inf)) -> dict
def walk_forward_artifacts(panel: pd.DataFrame, slates: Sequence[date]) -> Iterator[dict]

# parlay_lab/cx/dependence.py
def block_matrix(legs: Sequence[Leg], corr: dict, band: str) -> tuple[np.ndarray, dict]   # band in {'lo','mid','hi'}
def nearest_correlation(R: np.ndarray, tol=1e-8) -> tuple[np.ndarray, float]

# parlay_lab/cx/joint.py
def block_prob(p: np.ndarray, R: np.ndarray, nu: float = math.inf) -> float
def p_win_conditional(ticket: Sequence[Leg], corr: dict, band: str, scenario: dict | None = None) -> float
def simulate_slate(legs: Sequence[Leg], corr: dict, n=200_000, seed=0, copula='gaussian',
                   band='mid', scenario: dict | None = None) -> np.ndarray     # bool (n, legs)
def ticket_report(hits: np.ndarray, idx: Sequence[int], legs: Sequence[Leg], corr: dict) -> dict
def ev_from_pmf(pmf: Sequence[float], payouts: Mapping[int, float]) -> float

# parlay_lab/cx/poison.py
def poison_scores(ticket: Sequence[Leg], ladder: Mapping[str, Sequence[Leg]], corr: dict) -> pd.DataFrame
def replacement_test(ladder: dict, leg_id: str, pool: Sequence[Leg], corr: dict) -> dict

# parlay_lab/cx/ladder.py
def collapse_rungs(pool: Sequence[Leg], margin_pmfs: dict) -> list[Leg]
def game_configs(pool: Sequence[Leg], corr: dict) -> dict
def build_ladder(pool: Sequence[Leg], corr: dict, prior_exposure: Mapping[str, int],
                 sizes=(10, 15, 20), caps: dict | None = None, solver='milp') -> dict
def ladder_report(ladder: dict, hits: np.ndarray) -> dict

# parlay_lab/cx/evaluate.py
def slate_date_et(start_utc: datetime) -> date
def run_walk_forward(prereg_path: Path) -> dict
```

## 13. Phased plan with acceptance tests

Tiers per `research/claude_architect/README.md`: Freebuff for data and backtests, OpenCode for implementation. Every phase: additive files only, no database, fixed seeds, tests under `tests/` using `tmp_path`.

| Phase | Tier | Deliverable | Acceptance tests |
|---|---|---|---|
| **P0** numeric core | OpenCode | `joint.block_prob`, `estimate.phi_to_latent`, t pair by quadrature, one-factor integral | Match Appendix B to the stated tolerances. `block_prob` equals `parlay_lab.dependence.bvnorm` within 1e-6 for \|ρ\| ≤ 0.9. All-hit probability is monotone in each ρ on 100 random 3-leg blocks |
| **P1** panels | Freebuff | Unified leg panel from §11; pair builder with taxonomy and signs; QA report | Zero pairs typed `UNKNOWN` inside a game for NBA/NHL/NFL props. Opposite sides of one contract have sign −1 and ρ = −1. Every structural pair in `correlation_rules.json` is detected. Row counts by sport match `corr_build_summary.json` |
| **P2** estimation | Freebuff | E1 and E2 walk-forward, shrinkage, `parlay_corr_v2.json` | Replication: with R1's settings reproduce `parlay_corr_v1.json` within its CIs (NBA SP 0.257, NFL SP 0.583, NHL TM-S 0.105, NBA TM-S −0.039, NFL GT 0.094). E2 recovers ρ within ±0.02 on simulated NegBin pairs (ρ = 0.25, n = 20k). A cell with 5 games is shrunk by ≥ 85% toward its parent. No fold uses a slate ≥ its test slate (assert) |
| **P3** simulator | OpenCode | `simulate_slate`, `p_win_conditional`, `ticket_report`, poison scores | Simulated marginals within 3 SE of inputs. Estimators 1 and 2 agree within 3 SE. Grouped-t legs in different games have empirical co-miss ratio 1.00 ± 0.03. `NEST` pair returns min(p_a, p_b). D_i matches Appendix B. Same seed gives identical output |
| **P4** ladder | OpenCode | `collapse_rungs`, `build_ladder`, report | Independence regression test returns the rank slices. No game on two of the 10/15/20 tickets. Every leg ≤ 2 tickets including prior exposure. CoS-094 fixtures pass and fail exactly as `validate_cos094_lowcount_no` does. Hook fixture: with −2.5 and −3.5 both in band, −2.5 is chosen. MILP and greedy objectives agree within 1% on 50 synthetic slates |
| **P5** evaluation | Freebuff | PREREG, one-look walk-forward, `RESULTS.md`, `results.json` | PREREG hash recorded before scoring. All §10.1 assertions pass. Every arm and gate of §10 reported with slate-clustered CIs. Failures appended to `research/NEGATIVE_RESULTS.md` by the owning bot |
| **P6** shadow | Freebuff | Daily shadow report beside the live ladder; no placement change | ≥ 30 slates. Predicted vs realised tables. Review against G1–G5 before any wiring proposal |

## 14. Risks, open questions, and what was not verified

1. **No new estimation was run.** Every ρ, phi and hit rate is quoted from existing artifacts and reports, as reported; none was re-derived from data. Numbers marked [C] are closed-form, quadrature or seeded-simulation results on stated inputs.
2. **Sample depth for the cells that matter to the ladder is thin.** The Kalshi orientation cells rest on about 8 slates (`correlation/README.md:13`); real-ask ladder base rates on 5–16 dates.
3. **Appendix C priors are judgment.** The fail-closed rules mean they barely affect decisions, by design.
4. **The copula assumption** (ρ constant across thresholds) is only partly supported (§6.1) and is a P2 test.
5. **Unverified interactions:** whether the ladder path calls `engine/parlay_rules.combo_reasons` and its 10% joint floor; how `scripts/place_combo.py` assembles tickets; current contents of the OOS tier gate table. `preplacement_gate.py` was grepped for constants and signatures, not read in full.
6. **The 2-legs-per-game proposal conflicts with the current no-cap default** and needs an owner decision.
7. **NCAAF, MLB and NFL game lines have no marginal model in the inputs read.** The engine can price their tickets only at market-anchored p with one leg per game.
8. **Maker pricing.** Makers discount stacked tickets (`MODEL_BLUEPRINT.md:35`; `ticket_arrangement/REPORT.md:58`). The engine does not model RFQ price response; any EV figure needs a real quote.
9. **Session limits:** three shell calls were refused by the runner's permission rules (a loop with a variable, a heredoc containing quoted braces, a `cd` outside the repo). Each was redone another way; nothing was skipped.

## Appendix A: formulas

- Two-leg Gaussian block: P(both hit) = Φ₂(Φ⁻¹p, Φ⁻¹q; ρ) = pq + ∫₀^ρ φ₂(a, b; r) dr.
- t pair: P = E_W[Φ₂(t_ν⁻¹(p)·√W, t_ν⁻¹(q)·√W; ρ)], W ~ χ²_ν/ν.
- Tail dependence: λ = 2·t_{ν+1}(−√((ν+1)(1−ρ)/(1+ρ))).
- One-factor ticket: P = ∫ Π_i Φ((Φ⁻¹p_i − s_i√ρ_x·f)/√(1−ρ_x)) φ(f) df. For −1/(n−1) ≤ ρ_x < 0 with all s_i = 1, replace √ρ_x by i·√|ρ_x| and take the real part.
- Effective legs: n_eff = n² / Σ_ij R_ij².
- phi to latent: Φ₂(Φ⁻¹p, Φ⁻¹q; ρ) = pq + φ·√(p(1−p)q(1−q)); lower bound φ ≥ (max(0, p+q−1) − pq)/√(pq(1−p)(1−q)).
- MC size: N ≥ (1 − P)/(P·r²).

## Appendix B: numeric reference values for acceptance tests [C]

| Quantity | Value | Tolerance |
|---|---:|---:|
| Φ₂ block, p = q = 0.90, ρ = +0.25 | 0.8193 | 1e-4 |
| same, ρ = −0.21 / −0.04 / +0.58 / −0.50 | 0.8046 / 0.8088 / 0.8376 / 0.8007 | 1e-4 |
| p = q = 0.80, ρ = +0.25 / −0.50 | 0.6614 / 0.6084 | 1e-4 |
| p = 0.90, q = 0.80, ρ = +0.25 | 0.7339 | 1e-4 |
| Three legs p = (0.90, 0.85, 0.80), ρ₁₂ = 0.25, ρ₁₃ = 0.10, ρ₂₃ = −0.04 | 0.6234 (product 0.6120) | 5e-4 |
| t pair, p = q = 0.90, ρ = 0, ν = 3 / 5 / 10 | 0.8182 / 0.8150 / 0.8125 | 5e-4 |
| t pair, p = q = 0.90, ρ = 0.25, ν = 5 | 0.8246 | 5e-4 |
| t pair, p = q = 0.95, ρ = 0.25, ν = 5 | 0.9099 | 5e-4 |
| λ at ρ = 0, ν = 3; ρ = 0.25, ν = 5 | 0.116; 0.107 | 1e-3 |
| One-factor ratio, p = 0.90, n = 25, ρ_x = 0.02 | 1.228 | 5e-3 |
| One-factor ratio, p = 0.80, n = 25, ρ_x = 0.02 | 1.865 | 1e-2 |
| Equicorrelation ratio, p = 0.90, n = 25, ρ_x = −0.03 (simulation: 0.657 ± 0.001) | 0.657 | 5e-3 |
| phi +0.14 at p = q = 0.90 → ρ | 0.321 | 2e-3 |
| phi +0.46 at p = q = 0.50 → ρ | 0.661 | 2e-3 |
| D_i at p = q = 0.90, ρ = −0.21 / +0.25 / +0.58 | 1.067 / 0.886 / 0.670 | 5e-3 |
| Ladder U, p = 0.90, pair ρ = +0.25 together / split | 0.4860 / 0.4820 | 5e-4 |

## Appendix C: initial priors for unestimated cells [P]

Domain judgment, not measured in this repo. Latent ρ in physical orientation (both legs "over"/team-favourable), mean ± SD. Bands are built per §6.5 and always include zero.

| Cell | Prior | Applies to |
|---|---|---|
| `GT` game total with own skill-player over | +0.10 ± 0.10 | NBA, NHL, NCAAF, MLB batters (NFL is estimated) |
| `GT` game total with pitcher strikeouts over | −0.10 ± 0.10 | MLB |
| `SIDE-TOT` favourite covers with over | +0.05 ± 0.10 | All except NCAAB |
| `SIDE-PROP` team covers with own scorer over | +0.15 ± 0.15 | All |
| `SIDE-PROP` team covers with opposing scorer over | −0.10 ± 0.15 | All |
| `QB-REC` quarterback pass yards with own receiver yards | +0.35 ± 0.15 | NFL, NCAAF |
| `SP+` same player, different stat | NFL value × 0.5 ± 0.20 for NCAAF; +0.30 ± 0.20 for MLB | NCAAF, MLB |
| `TM-S` teammates same stat | 0.00 ± 0.05 | NCAAB, NCAAF, MLB |
| `XG` same sport, same slate | 0.00 ± 0.01 | NCAAB, NCAAF, MLB |
| `XG-WX` outdoor totals sharing weather | +0.02 ± 0.02 | NFL, NCAAF, MLB |
| `XS` different sports | 0.00 ± 0.005 | All |
