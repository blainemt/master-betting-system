# Exp 184 exploratory spec (NOT a formal prereg). Written Fri Dec 4 2026 ~1:35 AM PT, hash-locked BEFORE any Exp 184 script is run.
Paper only. No RFQs/orders/builder/engine/live changes. m stays 331 (all items exploratory, counted 0). Next free Exp number rechecked: 184 (Exp 183 is in the log).
Parts: A = IDEA-237 rescore of V-176a / Exp 180 EV cells with MR's recommended typed rhos; B = queue scout-185 (and only run an NHL live-path band split if MR's replica can score NHL SOG alts cheaply).

## Looked at BEFORE this spec (disclosed; no scoring yet)
- MR folder research/model_continuous/sgp_rho_by_pairtype_2026-12-04/ (commits 2871b6465 PREREG, 409a983ab scripts+deviations, 50356d381 REPORT), read only. Recommended PAPER set as in REPORT.md and the user message.
- Exp 180 cells: the quoted "best cell" is main|2026-12-02|.80 (PRIMARY)|750|45|point, EV/$1 cal_cap 1.054 / ask 1.092 (19 games, max 10 legs in one game, F 1374.2, P_cal_cap 0.001405). 90-vs-30 at 750x Dec 2: cal_cap 0.445 vs 0.990, ask 1.101 vs 0.991. Tickets were not stored; I will rebuild them with the same seeds and accept a cell only if F, games, max_legs_one_game and P_cal_cap (flat) match the stored JSON. The V-231a NBA-props-only 45@750 Dec 2 cell (EV cc 1.511, 9 games, max 12) is more stacked; I will rescore it as a labelled extra, not as the "best cell".
- engine/sim.py relationship() / nearest_psd() exist (read-only import OK). book_floor has an NHL SOG size but MR's live-path replica (floor_path_rescore score.py) is NBA-only (player_features.pkl mu). Scoring NHL SOG alts through that replica is NOT cheap; Part B is queue-only unless that assessment changes before the run (it will be rechecked once, then queued if still not cheap).
- Exp 183 spec is hash-locked; the V-176b look rule (one look at 15 nights, refuse a second) is frozen. Typed-rho columns will be added by a ledger addendum + script patch that does not change obs/ind/flat numbers or the look gate.

## Recommended paper rho set (frozen here; from MR REPORT, paper only)
SP by stat pair: pts|3PM 0.65, pts|reb 0.30, ast|pts 0.23, ast|reb 0.20, ast|3PM 0.14, reb|3PM 0.10 (pooled SP fallback 0.286 if a same-player pair is not in the table).
TM-S 0.00, TM-D 0.045, OP-S 0.025, OP-D 0.00.
Same-player same-stat (should not appear on a compat ticket): treated as nested/comonotone (rho 1, or dropped by running-max pe as in Exp 180).
Non-NBA-prop legs (NHL, CBB, NBA game lines/spreads/ML/totals), and any pair that includes one: OLD assumption, one-factor / pairwise rho = 0.1196 if same game, else 0. Every ticket/set reports n_nba_prop_legs, n_non_nba_legs, n_pairs_using_old_assumption.

## Copula and P(all-hit)
Gaussian copula: P(all hit) = Φ_R(z), z_i = Φ^{-1}(p_i), R_ij = typed or old rho. Games are independent; ticket P = product over games. R is projected to the nearest PD correlation matrix (engine.sim.nearest_psd, read-only) if needed; report if a repair happened.
p measures: cal_cap (primary) and ask. Nested groups: same (series, game, subject, side) already forbidden by compat on these tickets/sets; if any remain, apply Exp 180 pe (running-max p) and label.
Computation: scipy multivariate_normal.cdf (Genz) when k <= 12; otherwise (or as a check on the Exp 180 45-leg cell) Monte Carlo 200,000 draws, seed 237, Cholesky of R. Independent = product of p. Flat = all same-game pairs at 0.1196 (Exp 180 Pool.logP analytic, 48-node GH, is the reference; my Φ_R at constant 0.1196 must match it within 2% relative or 1e-6 absolute on each rebuilt ticket, else stop and report).

## Part A1 — V-176a rescore (graded_complete Dec 1-3)
Sets: regenerate the same same-game NBA-prop k=5 and k=10 compat subsets as Exp 182 Part C / Exp 183 V-176b (graded_complete tickets, scalar legs voided, Pool.compat, up to 2000 greedy permutations, seed = k as in exp182_partC_samegame.py; ledger uses crc32(night|game|k) — I score BOTH generators and report if obs rates differ by >0.005). Only yes/no finalized NBA prop legs.
Per game: obs all-hit; predicted independent / flat .1196 / typed, at ask and at cal_cap.
Aggregate: equal-weight mean over games; game-clustered bootstrap B=4000, seed 237, 95% CI of rates and of obs/pred ratios and of (typed minus flat) predicted rate. Print date_min/date_max/n_days/n_games. 3 nights = TOO SHORT; wide CI = TOO THIN.
Also mean log score of the predicted all-hit probability vs the 0/1 all-hit (per subset, then mean per game, then equal-weight games): typed minus flat, game-clustered CI (same sign convention as MR: positive => typed better).

## Part A2 — Exp 180 EV cells under typed rhos
Rebuild, do not re-search: same SA (exp180_partA_longticket.build, same seeds, ITERS 6000, NREST 4). Cells:
  PRIMARY best cell: main|2026-12-02|.80 (PRIMARY)|750|45|point
  90-vs-30: main|2026-12-02|.80 (PRIMARY)|750|{30,90}|point (and lo/hi only if needed for the markup-band flag; point is the comparison)
  Extra, labelled: V231a|2026-12-02|NBA props|750|45|point
Identity gate: F, games, max_legs_one_game must match stored JSON exactly, and P_cal_cap under flat must match within 2% relative. If a cell fails the gate, do not invent a new ticket; report FAIL and skip the typed EV for that cell.
Then, on the SAME legs, evaluate P and EV/$1 = min(M, 780) * P at cal_cap and ask, under independent / flat / typed. Report n_non_nba_legs and max_legs_one_game. "Stacking-driven EV>1 survives" only if typed EV/$1 at cal_cap is still > 1 on the PRIMARY 45@750 cell. The 90-vs-30 ratio under typed (point, cal_cap and ask) is reported next to the stored flat ratio; this is descriptive (the formal flag used a markup CI that I will recompute only if both 90 and 30 pass the identity gate).
Dec 2 only, TOO SHORT.

## Part A3 — V-176b ledger typed-rho columns
Write exp183_ADDENDUM2_v176b_typed_rho.md (do NOT edit exp183_SPEC_exploratory.md). Patch exp183_v176b_ledger.py to compute typed_ask and typed_cal_cap (same rho set) for each (night,game,k) row. Existing numeric fields (obs, ind_*, rho_*) are never changed. Look rule unchanged: no look until 15 graded_complete nights; a second look is refused; existing exp183_v176b_look.json is not created or overwritten by this patch. Backfill Dec 1-3 rows in place only by adding the two new keys (or a sidecar JSONL if in-place is riskier; prefer in-place with a backup of the pre-patch ledger).

## Part B
Queue scout-185 in EXPERIMENT_CYCLE_NOTE.md: NHL SOG alts overconfident at p .80-.90 (~2-3pp in the scout's 2025 slice); calibrated at >=.90; NHL main-line unders by the near-Poisson fit at p>=.80 hit 92.6% vs p 82.4%, n=54 (scout185_nhl_alt.out.txt). Test wanted: live-path (floor_cal + Book-NB blend) on SOG alts, band split, game-clustered, 2025-26 and 2026-27, when a cheap replica exists.
Recheck once whether MR's live-path replica can score NHL SOG alts cheaply. If not (expected: replica is NBA-only), do not build a new NHL feature/mu path in this Exp; just queue.

## Counters to print first
Typed rhos were fit on MR's own ~80% floors (not Kalshi asks), and the RC estimator is a documented post-hoc fix (DEVIATIONS D1). Three Dec nights are TOO SHORT. Exp 180 tickets were selected under independence. EV at cal_cap cannot show a true edge (cal_cap <= ask). Non-NBA legs keep 0.12 and can leak residual stacking if a ticket is mixed (will be labelled).
