# arxiv3_hier_calib — Preregistered Spec: Hierarchical Calibration by Sport × Market × Side, Legs Priced 0.85–0.95

- Written: 2026-12-30, before any outcome (hit/miss) was joined or inspected for this study. Only coverage counts (rows, settlement availability, spreads, dates) were inspected beforehand.
- Requested by Grok Bot after Blaine's arXiv review (`research/papers/ARXIV_REVIEW_2026-12-30.md`, section C, arXiv 2612.17083 "Hierarchical Calibration via Graph Regularization"). Prior exploratory test: scout #335 (small overall log-loss gain, concentrated in college basketball; NBA/NHL high-confidence legs slightly worse).
- Paper only. Read-only data. No live endpoints, no orders/RFQs, no live DBs.
- **HOLDOUT: no market with slate date on or after 2026-12-28 (ET) is loaded into the analysis frame.** Dec 28 – Feb 25 stays untouched.

## 1. Data and unit of observation

- Quotes: `research/model_continuous/quote_time_log/log/snap_*.parquet` (real Kalshi bid/ask, both YES and NO sides), using the same decision-quote rule as the verified loader in `research/strategy_lab/cos065_tail_bust_99pct.py`: `pregame == True`, `minutes_to_tip >= 5`, valid bid/ask in [0.01, 0.99], bid <= ask; keep, per (ticker, side), the snapshot with the **smallest** `minutes_to_tip` (closest to tip).
- Supplement: `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` rows whose ticker never appears in quote_time_log (adds NHL goals/assists, NBA PRA/steals/blocks, a few others). Same rule: minutes to tip = (hours_to_occ − 3) × 60 ≥ 5 (chalk occurrence = start + 3h), keep smallest minutes to tip per (ticker, side). Chalk rows are flagged `src=chalk`.
- Slate date: the date encoded in the Kalshi ticker (`YYMONDD`), which is the ET slate date. A market is dropped if its ticker date ≥ 2026-12-28 **or** its game start converted to America/New_York is ≥ 2026-12-28.
- Outcomes: union of `research/forward_tracker/results.jsonl`, `research/strategy_lab/chalk_capture/data/settled.jsonl`, `research/results_grading/from_forward_tracker/results.jsonl`, `data_pack_for_review/kalshi_contracts.csv` (dataset `live_quotes_dec2026`), `research/data_guardian/backups/exp43_cache_pre_2026-12-29T054408PT/mk_*.json`, and cached public market files `research/**/kalshi_hist/markets/*.json`, `research/freebuff_runs/ess001_cache/markets/*.json`. A binary yes/no result wins over a scalar record for the same ticker; conflicts between sources are counted and reported. `scalar` / `void_scalar` (DNP / void) legs are dropped, never graded as win or loss. Unsettled legs are dropped and counted.
- Side outcome: y = 1 if the side's result matches (YES side: result yes; NO side: result no).
- Band: side ask in [0.85, 0.95] inclusive.
- Primary liquidity: spread = ask − bid ≤ 0.02 (+1e-9). Sensitivity (descriptive only): 0.02 < spread ≤ 0.05.
- Sport from series prefix: NBA, NHL, NFL, NCAAB (NCAAMB). Market family: `game` (…GAME moneyline), `spread`, `total`, `prop` (player props), `PROT` (series ending in PROT). PROT: quote_time_log has no PROT series; PROT appears only in placed-ticket records (builder-selected). PROT cells are therefore reported as NOT TESTABLE unless ≥ 30 settled, unselected PROT quotes are found locally; no live fetch.
- Cell = sport × market family × side. Prop stats are pooled into `prop` (stat-level splits are descriptive only).

## 2. Models (all predict P(side hits))

Let o = logit(ask), clipped to [1e-4, 1 − 1e-4].

- **(a) ASK**: p = ask.
- **(b) FLAT**: logit(p) = o + μ, μ = MLE of the offset logistic on training rows (all cells pooled).
- **(c) UNPOOLED**: logit(p) = o + μ + α_cell, α_cell = MLE per cell with no pooling (cells unseen in training get α = 0).
- **(h) HIER (primary)**: additive crossed hierarchy
  logit(p) = o + μ + s_sport + m_market + d_side + u_sport×market + v_sport×side + w_market×side + c_cell
  with Gaussian penalties: s, m, d ~ N(0, τ1²); u, v, w ~ N(0, τ2²); c ~ N(0, τ3²); μ unpenalized. Fit by penalized IRLS (Newton). Variance components (τ1, τ2, τ3) are chosen **on training data only** from the grid {0.02, 0.05, 0.10, 0.20, 0.40, 0.80}³ by maximizing the Laplace marginal likelihood (penalized log-likelihood − ½ log|H_pen| + ½ Σ_level k_level·log(1/τ_level²)). This is the partial-pooling analogue of the paper's shrinkage of small groups toward parent groups, with the market price as a fixed offset (slope 1), so the map stays monotone in the ask.
- **(h2) HIER-EB (secondary, descriptive)**: two-stage empirical Bayes: per-cell offset-logistic MLE α̂_cell with Hessian variance, shrunk toward the FLAT μ by factor τ²/(τ² + v_cell), τ² = max(0, Var(α̂) − mean(v)) across cells with ≥ 20 training rows.

## 3. Walk-forward

- Expanding window by slate date: for each slate date d, train on all primary-sample rows with slate date < d, predict all rows on d.
- Scoring starts at the 6th distinct slate date (first 5 dates are burn-in training only).
- Every scored row gets predictions from (a), (b), (c), (h), (h2).

## 4. Scoring and inference

- Forward log loss and Brier per model, pooled over scored rows.
- Paired differences Δ = loss(baseline) − loss(HIER) for baselines (a), (b), (c); positive = HIER better.
- 95% CIs: cluster bootstrap, B = 2000, resampling whole slate dates; separately resampling whole games (game_key). Two-sided bootstrap p = 2·min(share(Δ* ≤ 0), share(Δ* ≥ 0)), floored at 1/(B+1).
- BH and Holm across the 3 primary log-loss comparisons (HIER vs a, b, c). Brier comparisons are secondary.
- Also report: scored-row calibration (mean y − mean p) per model; results by ask bin 0.85–0.88, 0.88–0.92, 0.92–0.95; one-representative-rung-per-(game, cell) scoring (rung with ask closest to 0.90) as descriptive robustness; spread 2–5c band descriptively.

## 5. Cell table and fee test

For every cell (all observed cells reported):
- n, n_games, date_min, date_max, n_days (n_days < 14 ⇒ TOO SHORT), mean ask, hit rate.
- Posterior gap (HIER): mean over the cell's scored rows of p_HIER − ask, with a date-clustered bootstrap 95% CI of that mean.
- Realized forward gap: mean(y − ask), date- and game-clustered 95% CIs.
- Net of fee: mean(y − ask − fee), fee = exact Kalshi ceil taker fee ceil(0.07·ask·(1 − ask)·100)/100 per contract (1c throughout 0.85–0.95; Exp 331 fee cliff at p ≥ 0.83).
- One-sided date-clustered bootstrap p for H1: net > 0.
- Formal cells = cells with n ≥ 30 scored rows. **N_cells = number of formal cells**; BH and Holm are applied across the formal cells' one-sided net-of-fee p-values.
- A cell is **fee-clearing / forward-stable** only if all hold: n_days ≥ 14; net > 0; date-clustered 95% CI lower bound of net > 0; game-clustered 95% CI lower bound of net > 0; BH q ≤ 0.05; and net > 0 in both halves of its scored dates (split at the median scored slate date).

## 6. Success criteria and verdict

- **CALIBRATION_FIX**: HIER beats ASK on forward log loss with date-clustered 95% CI lower bound > 0 and BH q ≤ 0.05, and HIER is not worse than FLAT (Δ vs FLAT ≥ 0 or CI includes 0). This is a probability-quality fix, not a betting edge.
- **SHADOW_LEAD**: at least one cell is fee-clearing / forward-stable as defined in §5 (shadow only; needs the untouched holdout before any promotion).
- **NO_EDGE**: neither holds.
- If both CALIBRATION_FIX and SHADOW_LEAD hold, report both, headline SHADOW_LEAD.

## 7. Reconciliation targets (reported, not used for fitting)

- CoS-085C: nba|PROT|yes|0.90–0.95 hit 84.12% (PROT YES hard-deny).
- Exp 332 (PROT audit), Exp 333 (nba|STD|no|0.85–0.90 negative taker ROI on independent data; mid nearly unbiased), Exp 331 (1c fee cliff at p ≥ 0.83).
