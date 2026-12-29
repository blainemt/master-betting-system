# REPORT: team surprise index vs closing lines (NBA)  -  VERDICT: NO EDGE

PREREG committed first (commit 7567e99f5, before any scoring). Scores run 2026-12-08 PT with `score.py`; raw output `results.json`, `results_table.csv`, `score.log`.
Paper only. No live change. Nothing pushed.

## Plain English
Tracking how much each NBA team has beaten (or missed) the closing line, in any of the six forms tested, does not predict its next game better than the closing line itself. Not for the winner, the spread, the total, or player floor legs. Nothing to promote.

## Counterarguments first
- Prior was a null: closing lines already price team form. The result matches the prior; it is not strong evidence of absence for small effects. OOS season has 1,231 games; the best-case log-loss CI half-width is ~2e-4 (undecayed variants) to ~1e-3 (decayed). A real 1pp probability shift is worth only ~2e-4 log loss, so effects of 1pp or less on win/cover/over are NOT ruled out. Bigger effects are.
- The comparison baseline is weaker in the OOS season than in training: 2021-23 closing p is a median of 10-12 books; 2024 (ESPN BET only) and 2025-26 (DraftKings or ESPN BET) are single-book final lines, and ESPN's last stored state is not proof of the true close. That bias favors finding something; nothing was found anyway. Single-book baseline sensitivity agrees (below).
- Kalshi could be less efficient than sportsbooks, which this cannot test: no Kalshi game-winner prices are stored for any regular season (only 322 postseason-2025 markets carry prices). So the Kalshi-priced after-fee return was NOT run (nothing to price: no variant passed).
- (d) uses the Exp 193 floor-leg panel (Pinnacle/consensus-prop-derived NB p_tc >= .80), not Kalshi alt prices, and not DNP legs. The forward 2026-27 slice (340 games) is partial and descriptive only.
- (c) is the GAME total. Team totals are not stored anywhere.

## Data coverage
Closing implied p, spread, total from ESPN core API per-book final pregame lines (see INVENTORY.md; the 2011-2021 NBA history in the repo's game_lines.db was dropped for terms reasons, not re-ingested). 6,503 regular-season games: 2021 1,231; 2022 1,231; 2023 1,232; 2024 1,234; 2025 1,235 (OOS); 2026 340 (forward, to Dec 8). ML/spread/total coverage 99.9-100% per season; 0 favorite/spread contradictions dropped.
Kalshi KXNBAGAME prices: only the 2025 postseason is stored (322 markets); none for any regular season. KXNBASPREAD/TOTAL ladders exist from 2026-10-21 but were not needed.

## Main table (fit seasons 2021-24 [(d): 2023-24], OOS 2025, forward 2026-27)
b = standardized coefficient on logit scale (training z in brackets; (d) z is naive and overstated, legs repeat within game). Gains are LL(closing p) - LL(model), x1e-4 (positive = better than the line). CI = game-clustered bootstrap (2,000 draws, seed 20261203), p = one-sided "improves", Holm over all 22 tests.

| test | b (z) | n OOS | OOS gain LL e-4 | 95% CI | p | Holm | Brier gain e-4 | n fwd | fwd gain LL e-4 |
|---|---|---|---|---|---|---|---|---|---|
| a_win|W_U | -0.011 (-0.3) | 1,231 | -0.30 | [-2.74, 2.04] | 0.603 | 1.00 | +0.06 | 340 | -1.48 |
| a_win|W_D5 | -0.055 (-1.8) | 1,231 | -3.52 | [-15.94, 8.59] | 0.716 | 1.00 | -0.55 | 340 | -19.88 |
| a_win|W_D10 | -0.049 (-1.6) | 1,231 | -0.38 | [-11.52, 10.44] | 0.533 | 1.00 | +1.02 | 340 | -14.40 |
| a_win|W_D20 | -0.037 (-1.2) | 1,231 | +0.70 | [-7.37, 8.83] | 0.445 | 1.00 | +1.18 | 340 | -8.73 |
| a_win|M_U | +0.007 (+0.2) | 1,231 | +0.32 | [-1.39, 2.0] | 0.351 | 1.00 | +0.03 | 340 | +0.92 |
| a_win|M_D10 | -0.001 (-0.0) | 1,231 | -0.06 | [-0.23, 0.11] | 0.774 | 1.00 | -0.02 | 340 | -0.11 |
| b_cover|W_U | +0.019 (+0.7) | 1,229 | -0.59 | [-5.81, 4.79] | 0.578 | 1.00 | -0.30 | 340 | -2.73 |
| b_cover|W_D5 | -0.021 (-0.7) | 1,229 | +2.28 | [-3.31, 7.72] | 0.219 | 1.00 | +1.14 | 340 | +1.05 |
| b_cover|W_D10 | -0.012 (-0.4) | 1,229 | +1.49 | [-1.8, 4.67] | 0.193 | 1.00 | +0.75 | 340 | +1.64 |
| b_cover|W_D20 | -0.001 (-0.0) | 1,229 | +0.06 | [-0.1, 0.22] | 0.236 | 1.00 | +0.03 | 340 | +0.10 |
| b_cover|M_U | +0.033 (+1.2) | 1,229 | +2.43 | [-7.0, 11.95] | 0.299 | 1.00 | +1.21 | 340 | -0.82 |
| b_cover|M_D10 | +0.028 (+1.0) | 1,229 | +0.08 | [-8.39, 8.12] | 0.467 | 1.00 | +0.04 | 340 | -1.19 |
| c_total|T_U | -0.051 (-1.8) | 1,231 | -8.70 | [-21.76, 5.02] | 0.896 | 1.00 | -4.34 | 340 | +10.52 |
| c_total|T_D5 | -0.003 (-0.1) | 1,231 | -0.09 | [-0.86, 0.68] | 0.589 | 1.00 | -0.05 | 340 | +0.55 |
| c_total|T_D10 | -0.013 (-0.4) | 1,231 | -0.97 | [-4.31, 2.36] | 0.709 | 1.00 | -0.49 | 340 | +3.34 |
| c_total|T_D20 | -0.027 (-1.0) | 1,231 | -2.93 | [-10.01, 4.14] | 0.777 | 1.00 | -1.46 | 340 | +7.28 |
| d_legs|W_U | +0.045 (+4.2) | 55,427 | +0.02 | [-1.58, 1.61] | 0.488 | 1.00 | -0.02 | 22,871 | +0.75 |
| d_legs|W_D5 | +0.048 (+4.5) | 55,427 | +0.20 | [-1.56, 1.95] | 0.406 | 1.00 | +0.01 | 22,871 | +0.36 |
| d_legs|W_D10 | +0.047 (+4.4) | 55,427 | +0.46 | [-1.23, 2.16] | 0.293 | 1.00 | +0.06 | 22,871 | +0.65 |
| d_legs|W_D20 | +0.046 (+4.3) | 55,427 | +0.49 | [-1.15, 2.12] | 0.280 | 1.00 | +0.07 | 22,871 | +0.80 |
| d_legs|M_U | +0.024 (+2.3) | 55,427 | +0.54 | [-0.5, 1.55] | 0.153 | 1.00 | +0.11 | 22,871 | +0.30 |
| d_legs|M_D10 | +0.034 (+3.2) | 55,427 | +1.31 | [-0.27, 2.92] | 0.048 | 1.00 | +0.26 | 22,871 | -0.07 |

Pass rule (PREREG): Holm p<.05 + positive OOS gain + same sign forward (+ single-book agreement for (a)). Smallest Holm-adjusted p across all 22 = 1.00. No test passes. No variant even has a raw p below .05 except (d) M_D10 at .0475 (Holm 1.0, one of 22 looks).

Signs: (a) winner coefficients are slightly NEGATIVE for the win-surprise indices (mean reversion, z -0.3 to -1.8; not significant, OOS gain ~0 or negative); margin-based is ~0. (b) cover mixed sign, |z|<1.2. (c) totals negative (reversion) z -0.1 to -1.8, OOS loses. (d) floor legs POSITIVE (momentum), clustered training z ~2.3 (W_D10) / 1.7 (M_D10) (post-hoc, `posthoc_d.py`): a +1 SD index gap moves the hit probability by only +0.3-0.4pp at p ~ .91; OOS gain +0.5 to +1.3 e-4 with CIs covering 0, forward ~ +0.3 to +0.8 e-4.

## Secondary / descriptive (not in the verdict family)
- Placebo (a), 100 within-season random relabellings of which team's index applies: OOS gain mean -0.9e-4 (W_U, 5-95%: -6.2 to +3.2) and -0.6e-4 (W_D10, -6.7 to +4.3). The real gains (-0.3, -0.4) sit inside the noise-fitting cloud.
- Both-teams >=10 games subset (a): W_U -0.32e-4 [-3.2, +2.6]; W_D10 -0.05e-4 [-13.1, +13.6].
- Single-book baseline (DraftKings else ESPN BET) (a): W_U -0.34e-4 [-2.4, +1.6]; W_D10 -1.25e-4 [-12.8, +9.6]. Agrees with the primary.

## Verdict and confidence
NO EDGE for (a) winner, (b) cover, (c) total: HIGH confidence (~90%) that there is no effect larger than ~1-2pp; effects below that are untestable at this n.
NO EDGE for (d) player floor legs: MODERATE (~75%). There is a small in-sample momentum signal on floor legs (+0.3-0.4pp per SD) that did not show up out of sample or forward. Not worth gating on; revisit only with Kalshi alt prices and a larger 2026-27 sample.
Did not test: Kalshi-priced after-fee returns (no stored game-winner prices; nothing passed), index vs Kalshi mid, carry-over/shrinkage variants, team-level on/off or roster-change adjustments, team totals.

## Files
`PREREG.md`, `INVENTORY.md`, `fetch_espn.py`, `fetch_teams.py`, `build_panel.py`, `lib_kpi.py`, `score.py`, `posthoc_d.py`, `data/panel.csv.gz`, `data/odds_*.jsonl.gz` (parsed per-book rows), `data/player_team.tsv`, `results.json`, `results_table.csv`, `score.log`.
