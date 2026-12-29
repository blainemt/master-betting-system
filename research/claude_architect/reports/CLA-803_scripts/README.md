# CLA-803 (CLA-762 pass 3): scripts and outputs

Report: `../cla-803_implementation_prototype_follow_through_on_report_cla_762_cr.md`.
This is research only:
- No database was opened and no network call was made.
- No order or RFQ was sent, and no production file was edited.
- Inputs are the JSON/JSONL extracts listed below, plus `data/real_kalshi_combos.jsonl` (`leg_grades` rows only).
- Every graded leg is from games before 2026-12-27 00:00 PT. The holdout stays sealed.

Every script here was **executed** with `python3` (no pytest needed).

| File | What it is |
|---|---|
| `p3_coupling.py` → `p3_coupling.json`, `p3_coupling_stdout.txt` | Calibration-free within-game permutation test (SS / SO / OT pairs, same player excluded, 3,000 shuffles per game). It runs on the **CLA-781 tracker panel** (`CLA-781_scripts/g781.jsonl`): NBA 2,957 and NHL 1,717 player-prop legs, one per game, player and direction. It also runs on placed legs (`CLA-762_scripts/pl762.jsonl`) split h1 (Dec 3–15) / h2 (Dec 16–26). |
| `p3_fit.py` → `p3_fit.json`; `p3_fit_nhl_ext.py` → `p3_fit_nhl_ext.json` | Simulated-moments fit of the team-script factor model (lam, rho_ot), using the same permutation statistics on simulated outcomes. Each fit is h1, then a predictive check on h2. The second script widens the grid for NHL tracker and NFL placed, which hit the lam = 0.5 edge. |
| `cla803_team_factor.py` | **Prototype.** Normal helpers (`phi_inv`, `both_miss`, `solve_rho`, `fit_sport`), exact factor-model ticket probability `ticket_p_factor` (2-D quadrature per game, memoised), `leg_var_cov`, `simulate_wave`, `exposure_cap` (S803-5), `apply_swaps_synthetic` and `dabble16_factor` (S762-6 plus exact P(16/16)). `LAMBDA_TABLE` holds the shrunk loadings. |
| `cla803_shadow.py` | Shadow writer CLI. It takes a candidate wave (tickers, sides, p) and writes `cla803.wave_exposure_audit.v1`. |
| `test_cla803_team_factor.py` (18 tests), `test_cla803_shadow.py` (4 tests) | All 22 pass. |
| `fixture_wave_d21_kc.json` → `shadow_fixture_wave_d21_kc.json` | A synthetic wave shaped like D21 KC, and its shadow output. |
| `p3_waves.py` → `p3_waves.json`, `p3_waves_stdout.txt` | **C** ticket miss-count dispersion on 140 complete tickets. **D** cap policies × factor tables, simulated (400 sims per wave). **E** Dabble slips with and without SO pairs. The null-table wipe metric in this file predates a fix. Use `p3_extra.json → cap_null_fixed`. |
| `p3_extra.py` → `p3_extra.json` | Within-ticket pair-residual decomposition, swap feasibility per h2 wave, and the null-table cap study rerun after the wipe-metric fix. |
| `p3_exact.py` → `p3_exact.json`, `p3_exact_stdout2.txt` | Exact E[wins] per cap policy and table (the simulated E[wins] carries about ±5% Monte Carlo noise in h2). Also the robustness of the cross-game residual. |
| `p3_ledger.py` → `p3_ledger.jsonl` | 102 ledger rows (59 z-cells). Cumulative with CLA-762 that is 335 z-cells, so the Bonferroni bar is \|z\| ≥ 3.792. |
| `_sim_block.py` | Source block that was spliced into `cla803_team_factor.py` (kept for audit). |

Reproduce, from this folder:

```bash
python3 test_cla803_team_factor.py && python3 test_cla803_shadow.py
python3 p3_coupling.py && python3 p3_fit.py && python3 p3_fit_nhl_ext.py
python3 p3_waves.py && python3 p3_extra.py && python3 p3_exact.py && python3 p3_ledger.py
python3 cla803_shadow.py --wave fixture_wave_d21_kc.json --out shadow_fixture_wave_d21_kc.json --cap-min 2
```

`p3_exact_stdout.txt` came from a first, slower run: the exact pass before memoisation. It was left running because the session could not stop it. It writes the same deterministic `p3_exact.json`.
