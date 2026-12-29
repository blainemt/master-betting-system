# CLA-579 scripts (follow-through on CLA-551 "Status at 5:23 PM PT")

Run Dec 28, 2026 from `/workspace/master-betting` with `python3 <abs path>` (python3 worked in this runner; compound shell commands did not). Research/shadow only. No database (`*.db`, `-wal`, `-shm`) was opened. Inputs are JSONL extracts already on disk; every graded game is dated Dec 26, 2026 or earlier (`p1_build.py` asserts this; `pg234.jsonl` rows dated Dec 27+ are dropped on load).

| File | What it does / holds |
|---|---|
| `common579.py` | Shared helpers: ticker parser, game-clustered cell (CLA-551 convention), FE demeaning, OLS with game-clustered CR0 SEs |
| `p0_explore.py` | Field and overlap checks (rows551 vs CLA-305 ticket legs: 7,263 of 7,272 tickers present) |
| `p1_build.py` → `rows579.jsonl`, `res_p1_parity.json` | Executes CLA-551's `status_tier_shadow.py` for the first time (parity: 0 `n_own` and 0 `n_xs` mismatches on 7,272 legs). Adds `thr`, `player`, `fam`, `pbase`, `rung_rank`/`n_rungs` (same ladder, same date), `rr305_min`/`tighter305` (CLA-305 wave rank), `n_pl`/`n_pl_any`/`n_thr` (player novelty, earlier dates only), NBA SD headroom `zc` for PTS/3PT legs from `CLA-234_scripts/pg234.jsonl` (last 20 earlier games, 1,698 of 1,845 legs matched) |
| `p2_rung_control.py` → `res_p2_rung_control.json` | Composition of U0/T1/E30 NO ceilings; raw cells by rung, player novelty, sport; FE regressions with rung/player/threshold controls; NBA SD-headroom subset |
| `p3_robust.py` → `res_p3_robust.json` | Attenuation audit of CLA-551's demeaned-cell estimator; band FE; date-cluster SE; leave-one-sport-out; walk-forward Brier (coarse rounding, superseded by P4); NHL detail; tickets by U0 count |
| `p4_final.py` → `res_p4_final.json` | Band table, series-first-day control, precise walk-forward ΔBrier, coarse cross-sport borrowed status, date-paired ticket check, MLB rows in CLA-305 |
| `p5_dates.py` → `res_p5_dates.json` | Date-cluster SEs and drop-one-date robustness of the band-FE contrasts |
| `status_tier_v2.py` → `shadow_status_v2_hist.jsonl` | Shadow tagger v2 (schema `cla579.status_tier.v2`) + pure-Python within-group grader. `selftest` reproduces the golden values below without numpy |

## Golden values (80–99c placed legs, games Nov 8–Dec 26)
- Parity with CLA-551: U0 n 895 (ask < 0.99), raw −3.43 pp, z −2.29; CLA-551-style demeaned cell within date×sport×class −0.80 (z −0.64).
- Within-group regression, date×sport×class FE: U0 −5.87 pp (t −2.43). Adding band to the FE: props U0 −4.49 pp (SE 3.27, t −1.37; n 4,926, 623 U0); NO ceilings −3.53 (t −0.90); NBA props −7.98 (t −2.29; date-cluster t −2.55; drop Dec 21 → −6.04, t −1.57).
- `status_tier_v2.py selftest` must print exactly those three band-FE values.
