# CLA-667 scripts

Report: `../cla-667_live_and_sharp_market_integration_linked_github_repositories.md`. Research only: no database, no network, no order/RFQ, no Dec 27+ outcome.

| File | What |
|---|---|
| `cla667_live_sharp_repo_tests.py` | T1–T5 + calibration. Reads `CLA-638_scripts/{q_slim,j638,dk_join}.jsonl`. Executed with `python3 -I` (about 20 s). |
| `legs667.jsonl` | 24,761 graded legs (Dec 3–26) with screen quote at T−3h (`aD`,`mD`,`ldD`), T−6h mid (`mD6`), last pre-tip quote (`aP`,`mP`,`ldP`), honest steam `s_h = mD − mD6`, post-screen steam `s_L = mP − mD`, classes `c_h`/`c_L` (UP2/FLAT/DN2 at ±2c), injury labels at screen/last. Only tight screens (bid ≥ 0.30, width ≤ 5c). |
| `results667.json` | All result tables cited in the report. |
| `cla667_repo_live_gate.py` | Shadow gate prototype, schema `cla667.repo_live_gate.v1`. Executed on Dec 26 replay. |
| `test_cla667_gate.py` | 10 unit tests, all pass (`python3 -I test_cla667_gate.py`). |
| `shadow_cla667_dec26.jsonl` | 1,193 gate rows, Dec 26 graded replay (pre-holdout). `quote_age_min` not available in the replay, so G3 stale flags never fire there. |
| `multiple_testing_ledger.jsonl` | 86 cells across 6 families; 0 promotions. |

Clock: tracker `tip` and `logged_at` are both local strings, parsed on one clock. Screen time D = tip − 180 min.
