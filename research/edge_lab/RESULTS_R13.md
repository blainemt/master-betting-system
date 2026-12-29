# Edge R13 — crossed player/opponent identities

**NOT_GO. No FDR survivor; no promotion. All R13 flags OFF.**

Preregistered `d0679a9` before any R13 panel/fit/test. Six fixed hypotheses, exactly 24 endpoints, ONE Benjamini–Hochberg family at q=.10. Strict season-start 2023/2024 training and completed 2025 chronological OOS; previously exposed history, not blind confirmation. Actual lower observed median-book prices with vig; 9,999 whole-game bootstrap draws per endpoint. Zero network/Odds API calls or spend.

Candidate adds player × inferred opponent coefficients to a matched logistic-offset base with player, own-team, opponent, home and strike main effects. Pair columns need three distinct earlier training games. No outcome-dependent category selection or holdout refit. This tests the interaction, rather than attributing base player or generic opponent effects to it.

| ID / target | OOS rows/games | Bets/games | Median ROI [95% CI] | ROI p/q | Incremental LL [95% CI] / q |
|---|---:|---:|---|---|---|
| R13-01 basketball_nba player_points | 6083/421 | 1296/377 | -4.68% [-9.56%, +0.39%] | 0.9695/1.0000 | +0.00006709 [-0.00020770, +0.00034402] / 1.0000 |
| R13-02 basketball_nba player_rebounds | 5825/420 | 964/297 | +0.10% [-5.27%, +5.51%] | 0.4811/1.0000 | +0.00002116 [-0.00021928, +0.00027475] / 1.0000 |
| R13-03 basketball_nba player_assists | 4784/419 | 918/306 | +1.42% [-4.81%, +7.57%] | 0.3275/1.0000 | +0.00005891 [-0.00020997, +0.00033401] / 1.0000 |
| R13-04 basketball_nba player_threes | 5036/420 | 1268/334 | -1.07% [-6.72%, +4.31%] | 0.6460/1.0000 | -0.00015289 [-0.00041627, +0.00010610] / 1.0000 |
| R13-05 basketball_nba player_points_rebounds_assists | 0/0 | 0/0 | NA [NA, NA] | 1.0000/1.0000 | NA [NA, NA] / 1.0000 |
| R13-06 icehockey_nhl player_shots_on_goal | 1290/89 | 348/69 | -1.43% [-12.09%, +10.05%] | 0.5984/1.0000 | -0.00002530 [-0.00018421, +0.00009937] / 1.0000 |

All 24 q-values are 1.0. Four NBA measured markets exceed 200 bets and 100 selected games, but every ROI interval includes zero and all incremental proper-score intervals include zero. NHL shots has 348 bets but only 69 selected games; its ROI and score intervals also include zero. PRA has no eligible real quotes (all four endpoints unavailable p=1); it is not a measured null and was not replaced.

No NHL points target was constructed or tested. The recurring 66-bet/47-game family was not retested. R13 supplies no independent positive evidence and no blind prospective replication.

## Data coverage and interpretation

| ID | Training rows/games | Training dates | OOS dates | OOS seen-pair rows | W–L |
|---|---:|---|---|---:|---:|
| R13-01 | 12177/836 | ['2023-10-28', '2025-04-13'] | ['2025-10-23', '2026-04-12'] | 1306 | 660–636 |
| R13-02 | 12134/834 | ['2023-10-28', '2025-04-13'] | ['2025-10-23', '2026-04-10'] | 1254 | 513–451 |
| R13-03 | 9832/834 | ['2023-10-28', '2025-04-13'] | ['2025-10-23', '2026-04-10'] | 956 | 486–432 |
| R13-04 | 10976/835 | ['2023-10-28', '2025-04-13'] | ['2025-10-23', '2026-04-12'] | 1101 | 660–608 |
| R13-05 | 0/0 | [None, None] | [None, None] | 0 | 0–0 |
| R13-06 | 2704/196 | ['2023-10-16', '2025-04-17'] | ['2025-10-11', '2026-04-16'] | 13 | 176–172 |

Only about one fifth of NBA OOS rows have an admitted training pair (NHL: 13/1290). Pair-sparse candidate refitting can change main effects even for unseen pairs; such rows are retained, as preregistered. No post-hoc seen-pair-only test was run. The size rule counts selected bets/games, not all contracts or nominal category counts.

Own franchise is the last-known franchise from two strictly earlier played boxes, agreeing and recent within 14 days. All quote teams must agree; unmatched, short, stale and changing membership abstain. The inferred opponent is the other quoted team. A trade directly between those two franchises can fool this proxy; no target box was used to repair membership. Raw historical box revision times and as-issued roster identity are uncertified. These are predictive proxy tests, not causal player-defender estimates.

Exclusion counts by market, full price/history receipts, all fitted category dictionaries/coefficients, forecast probabilities, and all 24 effect/CI/p/q values are in `results_r13.json` and the loop artifacts. Shared source DB was unchanged across the extraction snapshot.

## GO, live comparator and closing lines

Every hypothesis fails the frozen GO rule: >=200 bets/100 games plus positive lower CIs and q<=.10 on A (LL versus median no-vig), B (incremental LL), C (median ROI) and D (incremental Brier). No current-live comparison is available on this historical cohort; separate base effects are not the live model. No candidate qualifies for promotion. No flags or serving hooks were created; existing live configuration is retained.

The saved pregame prices are closing proxies. No independent later closing snapshot or entry-to-close CLV was measured. Neither beating closing lines nor beating the current live model was demonstrated.

## Prior-state and forward review

R9/R10/R11/R12 add no independent historical edge. Matchup E already covers early-clinch; N covers minutes mixtures, announced absences/on-off and role/archetype interactions; G covers NFL/CFB intensity, O2 covers granular NHL/Kalshi candidates. None is rerun here. Paper news/capper angles lack certified forward GO: current news_lag has 0 picks; outside_models has 0 forward captures for both providers. Frozen pick scorecard is 86,497 settled rows/132 games, ROI −3.08% with CI crossing zero, and cannot certify a new angle. Numeric gap-scan counts do not repair missing payout/close integrity. Early-season spreads lack a qualifying real-price/independent-close test; existing paper angles remain NOT_GO.

Forward capture at start: **12 entries / 0 settled / 0 added**, all 12 pending. Frozen R7 model/protocol/ledger were not manually edited. End capture: **12 entries / 0 settled / 0 added**, all 12 pending. The command ran exactly twice. Final status is recorded in `research/loop_runs/edge_r13_2026-10-31/STATUS.md`.

## Reproduce and audit

```bash
OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r13_run.py
OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r13_validate.py
OPENBLAS_NUM_THREADS=1 pytest -q
```

The independent validator does not call the R13 fitter, feature builder or inference code. It reconstructs membership from raw boxes, checks original modal quote/outcome receipts and observed median payouts, rebuilds sparse designs, checks training gradients/objectives and OOS forecasts, and independently reproduces all whole-game draws and the single BH adjustment. Validation and full-suite logs are in the loop directory. No frozen picks, real bets, placement code or shared data writes are part of R13.

Independent validation **PASS**: 70,841 raw identity/quote/outcome rows, 23,018 OOS forecasts, 10 fit/forecast checks, 24 endpoints, 8,460 hashed source files. Full `pytest -q`: **1,973 passed, 1 skipped, 58 subtests passed** (149.20 seconds). No new broken tests or R13 operational blocker needs Blaine.
