# CLA-800 scripts

Everything that produced a number ran as inline `jq`. `python3` needed approval in this runner, so the Python port and its tests were **not executed**. Paths are relative to `research/claude_architect/reports/CLA-800_scripts/`.

| File | Rows | What |
|---|---|---|
| `nba_g800.jsonl` | 344 | One row per 2026-27 NBA game (Oct 20 to Dec 25 PT), from `CLA-768_scripts/nba_book.jsonl`. DK open and close main total, devigged over probability (`po_*`), devigged home moneyline (`pwh_*`), final scores |
| `nba_leg800.jsonl` | 65,195 | Every integer strike per game, priced by an **exact replica of production** (`prewarm_pool.py:800-905`): ML-margin spread NO (SD 12), derived team total YES/NO (total SD 18, team SD 18/sqrt2, ML share heuristic clamped 0.2-0.8), normal-shift total NO (SD 18). Open lines. Kept if production p is 0.70-0.995. Fields: `a` = recovered parameter (z_win, team mean, or z_under), `x` = strike minus main, `y` = outcome, `p0` = production p |
| `q1_wf_sd_fits.json` | 12 | NBA expanding walk-forward SD fits (grid 8-20 step 0.25, Brier on legs with production p 0.80-0.99), cutoffs Dec 1, 8, 15, 22 |
| `q3_nba_wf_eval.json` | 4 | NBA Dec 1-25 out-of-sample calibration by leg type: production, frozen (Dec 1 fit), walk-forward, by half |
| `nfl_g800.jsonl` | 2,998 | nflverse games 2016-2026 (`data/raw/nfl_games.csv`), closing lines, devigged moneyline and over/under. Dec 27+ games excluded downstream (sealed holdout) |
| `nfl_leg800.jsonl`, `nfl_leg800_fitband.jsonl` | 456,086 / 337,400 | NFL strike legs under production NFL SDs (13.5 / 13.5 / 9.55); fit-band subset |
| `q2_nfl_wf_sd_fits.json` | 12 | NFL expanding fits (golden-section on Brier), test seasons 2023-2026 |
| `q4_nfl_wf_eval.json` | 4 | NFL out-of-sample calibration by season and common-set Brier/log loss |
| `t800_translator.jq` | | **The prototype stage.** One line. Run as `jq -c '{legs: .legs, prod: {...}, fit: {...}, floors: [0.85, 0.90], fit_version: "..."} \| <body>' pool.json` |
| `t800_fixtures.json` -> `t800_fixture_out.json` | 11 legs | Fixtures and the executed jq golden output |
| `shadow_t800_pool1121_nbaonly.json` | 239 rows | T800 v1 (NBA fit only, the recommended table) on the 11:21 PT Dec 28 pool |
| `shadow_t800_pools.jsonl` | 7 | T800 with NBA and NFL fits on 7 pools (Dec 27 23:50 to Dec 28 11:21), for the quote-only cross-check |
| `t800_translator.py`, `test_t800.py` | | Python port (mirrors the jq) and 10 unittest cases, including parity with `t800_fixture_out.json` and the identity test. Not executed |
| `multiple_testing_ledger.jsonl` | 3 | Looks counted here (135) |

## Executed checks

- Identity: with fitted SDs set to production's, the jq refit reproduces `sharp_p` on all 7 NBA fixture legs (max abs diff 2.1e-10).
- Hand checks: FX02 (GSW team total 85.5 YES, sharp 0.9437): implied team mean 105.69, refit 0.9605. FX04 (total NO 240.5, main 230.5, sharp 0.709): implied mean 230.59, refit 0.7172.

## Inversion formulas (production SD P, fitted SD F, strike line L)

- `ML_MARGIN` (spread NO): z_win = L/P.m - PhiInv(sharp_p); p_fit = Phi(L/F.sp - z_win).
- `DERIVED_TT`: s = P.t/sqrt2. YES: mu = L - s*PhiInv(1 - sharp_p), p_fit = 1 - Phi((L - mu)/F.tt). NO: mu = L - s*PhiInv(sharp_p), p_fit = Phi((L - mu)/F.tt).
- `NORMAL_SHIFT` (total NO): mu = L - P.t*PhiInv(sharp_p); z_u = (main - mu)/P.t; p_fit = Phi((L - main)/F.to + z_u).
- `EXACT` (exact alternate, h2h): passthrough.
