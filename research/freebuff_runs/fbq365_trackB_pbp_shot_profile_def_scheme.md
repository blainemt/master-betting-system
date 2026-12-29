# FBQ-365: PBP Shot-Profile vs Defensive-Scheme Tactical Interaction Model (NBA)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Residual bilinear/factorization-machine tactical interaction model on top of closing market `B1` fails to beat `B1` on OOS Brier and log-loss in F1 (`2023-24 -> 2024-25`) and F2 (`2023-24..2025-26 -> 2025-26`). The zero-refit Dec-2026 real Kalshi primary panel gives +16.6% ROI on 4 selected legs (all 4 winners), but the model does not pass the required Brier/log-loss gate in either fold, so the EDGE gate remains False.

## Data, coverage and causality
- Panel: `fbq206_matchup_panel.parquet`, 73,146 oriented main-line prop legs (`pts`, `reb`, `ast`, `tpm`) across 2023-24 (24,582), 2024-25 (25,016) and 2025-26 (23,548). Nov 28-29 excluded; no `gid` overlap in any fold; train date < test date asserted.
- Player offensive shot-profile source: `data/nba_factors/player_features.pkl` (79,146 player-game box rows, 2023-24..2025-26) plus 2026-27 `data/raw/nba_box/*.json` box logs (228 games, dates 2026-11-19..2026-12-23; 4,421 played player-games). Combined player logs: 82,595 rows.
- Opponent defensive-scheme source: `data/nba_factors/team_games.pkl` (7,390 team-game rows) plus 2026-27 team totals aggregated from `data/raw/nba_box`. Combined team-game rows: 7,709.
- No local PBP tracking/shot-zone table exists beyond player box components (`FGA, 3PA, FTA, AST, BLK, PF, MIN`); the shot-profile and scheme vectors are built from these verified box/PBP proxies. No SQLite database was opened.
- Strict causality: every player profile value for a prop at date `d` uses only that player's games dated strictly before `d` (shift-1 rolling 20-game window, minimum 3 games; `merge_asof` with `allow_exact_matches=False`). Every team scheme value uses only that defense's games dated strictly before `d` (shift-1 rolling 15-game window, minimum 5 games).
- Profile non-null coverage on the historical panel: player features 97.7-97.8%; defensive-scheme features 97.4% (center availability 99.0%); 2026-27 Dec-2026 primary panel coverage 100.0% for all 11 profile dimensions.

## Structural model
- Player vector `x` (5D): rim/2PA share `(FGA-3PA)/FGA`, 3PA rate `3PA/FGA`, FTA rate `FTA/FGA`, assisted-vs-self-created proxy `AST/FGM`, usage proxy `(FGA + 0.44*FTA + TOV)/MIN`.
- Defensive vector `d` (6D): rim-protection `BLK / opponent 2PA allowed`, 3PA allowed rate `opp 3PA / opp FGA`, opponent AST/FGM allowed, defensive foul rate `PF / possessions`, pace `possessions/game`, starting-center availability (prior 10-game share with a starting `C`).
- Residual bilinear factorization machine (rank `R=2`, L2 `lambda=10.0`, fixed before results), per stat:
  `eta_side = logit(p_market_side) + b0 + sign_side * (a.x + c.d + sum_r (U_r.x)(V_r.d))`,
  with `sign_side = +1` for the over/YES side and `-1` for the under/NO side. The linear-only (`U=V=0`) model is a sensitivity check, not the gate model.
- Baseline `B1`: `p_market` from `fbq206_matchup_panel.parquet` (no-vig oriented closing side probability).
- Multiplicity: pre-registered gate family = 40 FM-vs-market contrasts (2 folds x 5 groups x 2 metrics x 2 cluster types) + 4 F3 ROI tests (primary/supplemental x date/gid) = 44 tests, BH and Holm.

## OOS Brier and log-loss (walk-forward)
| fold | group | n | Brier B1 | Brier FM | Log-loss B1 | Log-loss FM |
|---|---|---:|---:|---:|---:|---:|
| F1 | PTS | 6,499 | 0.249059 | 0.249871 | 0.691262 | 0.692891 |
| F1 | REB | 6,405 | 0.246300 | 0.246255 | 0.685711 | 0.685616 |
| F1 | AST | 6,241 | 0.244849 | 0.245411 | 0.682747 | 0.683907 |
| F1 | 3PT | 5,871 | 0.238249 | 0.239920 | 0.668802 | 0.672291 |
| F1 | POOLED | 25,016 | 0.244765 | 0.245497 | 0.682445 | 0.683952 |
| F2 | PTS | 6,286 | 0.249531 | 0.249981 | 0.692215 | 0.693123 |
| F2 | REB | 6,140 | 0.246552 | 0.246215 | 0.686218 | 0.685542 |
| F2 | AST | 5,638 | 0.244618 | 0.244697 | 0.682336 | 0.682518 |
| F2 | 3PT | 5,484 | 0.240099 | 0.240066 | 0.672983 | 0.672890 |
| F2 | POOLED | 23,548 | 0.245381 | 0.245425 | 0.683807 | 0.683895 |

Pooled FM-minus-market contrasts (negative = FM better; B=1000 cluster bootstrap):

| fold | metric | cluster | estimate | 95% CI | p (2-sided) | BH q | Holm p |
|---|---|---|---:|---|---:|---:|---:|
| F1 | Brier | gid | +0.000732 | [+0.000418, +0.001059] | 0.0020 | 0.0839 | 0.0088 |
| F1 | Brier | date | +0.000732 | [+0.000418, +0.001027] | 0.0020 | 0.0839 | 0.0088 |
| F1 | log-loss | gid | +0.001507 | [+0.000773, +0.002199] | 0.0020 | 0.0839 | 0.0088 |
| F1 | log-loss | date | +0.001507 | [+0.000818, +0.002175] | 0.0020 | 0.0839 | 0.0088 |
| F2 | Brier | gid | +0.000044 | [-0.000161, +0.000269] | 0.6074 | 1.0000 | 0.9189 |
| F2 | Brier | date | +0.000044 | [-0.000150, +0.000237] | 0.6314 | 1.0000 | 0.9189 |
| F2 | log-loss | gid | +0.000088 | [-0.000382, +0.000524] | 0.6913 | 1.0000 | 0.9189 |
| F2 | log-loss | date | +0.000088 | [-0.000285, +0.000455] | 0.6553 | 1.0000 | 0.9189 |

Per-stat direction: in F1 the FM is worse on PTS and 3PT (Brier +0.000812 / +0.001671), flat on REB (-0.000045) and worse on AST (+0.000562); in F2 REB improves (-0.000337, CI crosses 0), PTS is worse (+0.000451), AST (+0.000079) and 3PT (-0.000033) are flat. No per-stat contrast has BH q <= 0.05 in the FM-better direction. Linear-only sensitivity gives the same pattern: F1 pooled Brier +0.000732, F2 pooled +0.000044.

## Historical proxy-ask ROI (sportsbook ask + exact Kalshi taker fee)
Pooled legs selected when `p_model > ask + fee`. Historical asks are sportsbook best-price implied probabilities, not executable Kalshi quotes.

| fold | strategy | n selected | ROI post-fee | date 95% CI | gid 95% CI |
|---|---|---:|---:|---|---|
| F1 | FM | 2,210 | -4.29% | [-8.18%, -0.53%] | [-8.25%, -0.71%] |
| F1 | market | 95 | -7.05% | [-23.69%, +10.25%] | [-26.81%, +11.71%] |
| F2 | FM | 842 | -0.19% | [-6.06%, +5.69%] | [-5.98%, +5.23%] |
| F2 | market | 97 | +4.94% | [-14.82%, +25.38%] | [-14.06%, +26.22%] |

## Zero-refit Dec-2026 real Kalshi ceil-fee ask check
- Primary panel: `data/real_kalshi_combos.jsonl` Dec-2026 NBA single-stat legs, deduplicated by ticker, settled from `data/raw/nba_box` (slate date or slate+1 box file, team match), DNP excluded, live excluded, `ask - bid <= 0.05`, exact fee `ceil(0.07 * ask * (1-ask) * 100)/100`.
- Funnel: 778 unique Dec-2026 NBA stat legs -> 577 settled liquid legs (pts 147, reb 175, ast 114, tpm 141; dates 12-17, 12-18, 12-21, 12-22). All 577 have complete profile vectors.
- Calibration: model Brier 0.099092 vs ask 0.099105; model log-loss 0.346581 vs ask 0.347211; hit rate 0.8856, mean ask 0.8829.
- Model-selected (p_model > ask + fee): 4 legs, 3 dates, 3 games; ROI +16.62% (CI date/gid [+12.36%, +19.05%], p_le0 = 0.0010, discrete because n=4). All-liquid ROI on 577 legs: -0.96% (date CI [-4.72%, +0.19%]).
- Supplemental `fs_parlay_forward_legs.parquet` NBA Dec 1-16 2026 kalshi_ask panel (ask=fair, no spread column, box-matched DNP exclusion): n=7,157; model-selected 409; ROI -3.59% (date CI [-8.13%, +0.07%]); Brier 0.140722 vs 0.140703.
- Multiplicity: primary F3 ROI p=0.0010 has BH q=0.0440 and Holm p=0.0088 in the 44-test family, but the 4-leg sample is too small to support an edge claim and the required F1/F2 Brier/log-loss gate fails.

## Gate assessment
- EDGE: FAIL. DEPLOYABLE FIX fails in both F1 and F2; therefore EDGE is False even though the primary Dec-2026 selected-leg ROI is positive.
- DEPLOYABLE FIX, F1: FAIL (pooled Brier and log-loss are worse than B1; CIs entirely above 0; BH q = 0.0839).
- DEPLOYABLE FIX, F2: FAIL (pooled estimates are positive/near-zero with CIs crossing 0; BH q = 1.0000).

## Why it missed
- Closing no-vig `B1` already absorbs most tactical mismatch information. Adding 5D x 6D rank-2 bilinear terms (34 parameters per stat) on top of the market logit adds variance: pooled Brier worsens by +0.00073 in F1 and +0.00004 in F2. The only consistent per-stat improvement is a small F2 REB gain whose CI crosses 0.
- The shot-profile and defensive-scheme vectors are box-score proxies, not player-tracking shot zones or PBP defensive-coverage labels (drop/blitz/switch), so the specific mismatch interactions in the hypothesis are only coarsely measured.
- The F3 primary selected set has only 4 legs; the positive ROI is not evidence of an edge.

## Verified artifacts
- Script: `fbq365_trackB_pbp_shot_profile_def_scheme.py`
- Metrics JSON: `fbq365_trackB_pbp_shot_profile_def_scheme.json`
- Compact frozen-evaluator and blind-recompute JSONs: `fbq365_work/fbq365_trackB_pbp_shot_profile_def_scheme_F{1,2}_{frozen_eval,blind}.json` (both blind results PROMOTE_OK; raw prediction CSV dumps deleted after evaluation)
- No bets, no live APIs, no SQLite writes, no secrets, no git push.
