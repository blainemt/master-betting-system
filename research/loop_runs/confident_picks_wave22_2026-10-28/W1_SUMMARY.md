# Wave22 W1 — OUR model vs ask at ≥89%

Read-only local burn: 14,649 earliest-contract source rows; 209 binary graded legs with OUR model_p ≥0.89. Sources are reported separately, never pooled.

| Source / timing / league / kind | Subset | N | Model Brier | Ask Brier | Δ Brier | Model logloss | Ask logloss | Δ logloss |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| list_snapshots/pregame/nba/props | all_valid_asks | 91 | 0.052277 | 0.044512 | 0.007765 | 0.218441 | 0.178446 | 0.039995 |
| list_snapshots/pregame/nba/props | ask_le90 | 24 | 0.152422 | 0.123383 | 0.029038 | 0.541186 | 0.406894 | 0.134292 |
| list_snapshots/pregame/nba/props | numeric_unchanged | 22 | 0.125340 | 0.115814 | 0.009527 | 0.454843 | 0.391434 | 0.063409 |
| list_snapshots/pregame/nba/props | full_admission | 0 | — | — | — | — | — | — |
| list_snapshots/pregame/nhl/props | all_valid_asks | 19 | 0.049997 | 0.049805 | 0.000191 | 0.206507 | 0.204010 | 0.002497 |
| list_snapshots/pregame/nhl/props | ask_le90 | 0 | — | — | — | — | — | — |
| list_snapshots/pregame/nhl/props | numeric_unchanged | 0 | — | — | — | — | — | — |
| list_snapshots/pregame/nhl/props | full_admission | 0 | — | — | — | — | — | — |
| live_scans_v1/live/nba/game_lines | all_valid_asks | 25 | 0.002968 | 0.009408 | -0.006440 | 0.047023 | 0.086796 | -0.039773 |
| live_scans_v1/live/nba/game_lines | ask_le90 | 9 | 0.005092 | 0.021200 | -0.016108 | 0.071643 | 0.154078 | -0.082434 |
| live_scans_v1/live/nba/game_lines | numeric_unchanged | 9 | 0.005092 | 0.021200 | -0.016108 | 0.071643 | 0.154078 | -0.082434 |
| live_scans_v1/live/nba/game_lines | full_admission | 9 | 0.005092 | 0.021200 | -0.016108 | 0.071643 | 0.154078 | -0.082434 |
| live_scans_v1/live/nba/props | all_valid_asks | 14 | 0.122689 | 0.111221 | 0.011467 | 0.401547 | 0.346020 | 0.055527 |
| live_scans_v1/live/nba/props | ask_le90 | 1 | 0.829921 | 0.672400 | 0.157521 | 2.419119 | 1.714798 | 0.704320 |
| live_scans_v1/live/nba/props | numeric_unchanged | 1 | 0.829921 | 0.672400 | 0.157521 | 2.419119 | 1.714798 | 0.704320 |
| live_scans_v1/live/nba/props | full_admission | 0 | — | — | — | — | — | — |
| pick_log/pregame/nba/props | all_valid_asks | 0 | — | — | — | — | — | — |
| pick_log/pregame/nba/props | ask_le90 | 0 | — | — | — | — | — | — |
| pick_log/pregame/nba/props | numeric_unchanged | 0 | — | — | — | — | — | — |
| pick_log/pregame/nba/props | full_admission | 0 | — | — | — | — | — | — |
| pick_log/pregame/nhl/props | all_valid_asks | 0 | — | — | — | — | — | — |
| pick_log/pregame/nhl/props | ask_le90 | 0 | — | — | — | — | — | — |
| pick_log/pregame/nhl/props | numeric_unchanged | 0 | — | — | — | — | — | — |
| pick_log/pregame/nhl/props | full_admission | 0 | — | — | — | — | — | — |
| real_kalshi/pregame/nba/props | all_valid_asks | 1 | 0.008737 | 0.008100 | 0.000637 | 0.098131 | 0.094311 | 0.003821 |
| real_kalshi/pregame/nba/props | ask_le90 | 0 | — | — | — | — | — | — |
| real_kalshi/pregame/nba/props | numeric_unchanged | 0 | — | — | — | — | — | — |
| real_kalshi/pregame/nba/props | full_admission | 0 | — | — | — | — | — | — |

Pregame NBA props at ask≤90 (N=24): ask beats OUR model on Brier (0.123383 vs 0.152422) and logloss (0.406894 vs 0.541186). Nine fully admitted live game-line legs favor OUR model, but are a small correlated sample. No fully admitted graded props.

Port 8787 was unreachable from this sandbox; app startup failed with PermissionError on socket binding. Existing external service state cannot be verified here.

Lower scores are better; negative Δ favors OUR model. Empty subsets have no evidence. Full-admission evidence remains too small and correlated for promotion; broader diagnostics cannot waive starter/lineup or NBA restrictions.

OUR model_p only, never Kalshi mid. Earliest contract captures selected before thresholds/outcomes; later grades supply outcomes only; conflicting/nonbinary grades excluded.
Paired metrics use identical rows. Brier=mean((p-y)^2); logloss uses natural log and clips probabilities to [1e-15,1-1e-15]. Negative model-minus-ask favors OUR model.
Broad and ask<=90 cohorts are diagnostics, not admission. Numeric subset retains gap<=15pp; full admission retains confirmed starters/lineups and all NBA gates.
Sources overlap and are never pooled. Timing/sport/props separated. Repeated alternate contracts and shared games are correlated; no independent held-out inference.
pick_log ask is logged Kalshi execution-price proxy, not proven historical best ask. Other archived asks inherit source semantics. Prices are not no-vig fair probabilities; no fees adjustment.
No model refitting, reconstructed asks, retrospective role enrichment, network grading or outcome-based threshold changes. Missing grades/asks remain missing.

Odds API calls: 0. Latest locally logged remaining: 10255 (not a fresh quota request). No orders, rule changes, or push.

Reproduce: `python3 -m research.loop_runs.confident_picks_wave22_2026-10-28.W1_model_vs_ask`. JSON contains row-level inputs, exclusions, nightly metrics and source hashes.
