# CLA-812 scripts

Python 3 ran in this session, so every script here was **executed**. No SQLite database (including `odds_hist.db`), `-wal`/`-shm` or box-store file was opened. No production file was edited. No order, RFQ or trading call was made. No Dec 27+ outcome was read: graded inputs are CLA-754 `gl754.jsonl` (Pacific date <= 2026-12-26) and CLA-725 `legs725.jsonl` (Dec 3–26). The Dec 28 pool and rung files were read for **prices only**.

| File | What | Run |
|---|---|---|
| `t1_tail_shape_wf.py` | Walk-forward Normal vs empirical-residual (ECDF) vs 50/50 blend, booster tails from the close; per (sport, family, k); reliability bins; NFL date halves | `python3 t1_tail_shape_wf.py` -> `t1_tail_shape.json`, `t1_legs.jsonl` (68,810 legs) |
| `t2_reread_quote_quality.py` | Tracker re-read quote by width, lead and price × class; walk-forward width haircut | -> `t2_quote_quality.json` |
| `t3_pool_drift_and_rung_lint.py` | 17 Dec 28 builds: first-vs-last drift per (sport, leg type), *PROT ask/width persistence; lint of the 11:55 rung files | -> `t3_drift.json`, `t3_lint.json`, `t3_lint_legs.jsonl` |
| `t4_sigma_mult_and_ladder.py` | σ multiplier fitted on the first half, scored on the second; ladder leg-count arithmetic; width compounding | -> `t4.json` |
| `lsr812_shadow.py` | Shadow scorer `lsr812_v1` (fixes CLA-788 defects D1–D6) | library + CLI |
| `test_lsr812.py` | 11 tests, including the first execution of CLA-788's `lsr788_shadow.py`: parity with `bl788` on 7,152 total legs (max diff 2.2e-16) and two defect demonstrations | `python3 test_lsr812.py` -> OK |
| `run_pool_shadow.py` | Adapter from a prewarm pool build to lsr812, plus rung feasibility | `python3 run_pool_shadow.py <pool.json> <out.jsonl>` |
| `shadow_pool_1155.jsonl` | lsr812 output on `pool_20261228T1155.json` (239 legs) | — |
| `peek_pool.py` | Structure peek | — |
| `multiple_testing_ledger.jsonl` | 8 families, 351 cells | — |

## Check values

- t1: 68,810 legs; pooled total k 1.5 hit 0.9364, mean Normal p 0.9332; NFL total k 2.0 hit 0.9656 vs 0.9773.
- t2: 12,311 legs with mL >= 0.85; width w5+ ALL hit − ask −3.54 pp; WF haircut Brier 0.08807 vs 0.08785.
- t3: 17 builds, 281 leg keys; NBA *PROT 136 legs, wide ≥ 5c 79.4% first -> 4.4% last.
- lsr812 on 11:55: PASS 23, CAP 13, BLOCK 195, HOLD 8; PASS posted 2.22x.
- t4: NFL total multiplier fitted on H1 = 1.08; H2 Brier 0.035947 vs plain 0.035846 (fit loses).
