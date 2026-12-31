# CLA-915 scripts (NHL-01 walk-forward validation, pass 4)

Report: `../cla-915_walk_forward_validation_shot_attempt_to_sog_conversion_block.md`. Run December 30, 2026, 4:32–4:50 AM PT in the Claude Architect runner (`python3` + numpy allowed there). Each script reads JSON/JSONL extracts only, drops rows dated 2026-12-27 or later, and writes one `res_*.json` beside itself. No database is opened.

| Script | Run as | Inputs | Output | What it does |
|---|---|---|---|---|
| `wf915.py` | `python3 wf915.py` | `../CLA-520_scripts/nhl_j520.jsonl`, `nhl_d26.jsonl` | `res_wf915.json`, `res_wf915_coef_path.json` | T1 nine-arm daily-refit walk-forward vs production (1+, 2+); T2 bucket tables and walk-forward terciles; row-level permutation; 16-leg slip proxy; sub-periods; Dec 26 frozen rows; power |
| `kalshi915.py` | `python3 kalshi915.py` | `../CLA-781_scripts/g781.jsonl`, `../CLA-436_scripts/boxtok.json`, CLA-520 extracts | `res_kalshi915.json` | Joins as-of `f_blk` to Kalshi `KXNHLPTS` legs with the pre-tip mid; slice tables; mid-offset walk-forward; player-level placebo on the production panel |
| `robust915.py` | `python3 robust915.py` | same as above | `res_robust915.json` | Robustness of lead L915-1 (cluster choices, player permutation within date, volume control, per-date and per-threshold tables, ask comparison, veto arithmetic); anchor/drift split; slope by games played |
| `pmf915.py` | `python3 pmf915.py` | CLA-520 panel + `data/predictions/nhl_<date>*.json` (dates in the panel only) | `res_pmf915.json` | Full production pmf joined on `generated` + `athlete_id` + `event_id`; half tilt on rungs 1+..4+; NO 3+ / NO 4+ ceiling buckets and terciles at 90%+ |
| `pbp915.py` | **not run** | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | — | Raw rebuild of blocked-share features and a last-10-games blocked-surplus test. The source folder was empty by 4:37 AM PT (600 files a minute earlier), so it stopped at the first line of output. Untested code; the event field names follow the NHL API layout from memory and were never checked against a file |

## Golden values

- Panel: 8,092 rows after the `mt` filter (21 dropped), 35 dates, 19 test dates; 2,708 F and 1,383 D test rows.
- `pmf915.py`: 42 prediction files, 8,092 of 8,092 rows matched, 0 P(1+) mismatches.
- Forwards half tilt: 1+ −23.05 ± 13.67, 2+ −37.47 ± 15.42 (×10⁻⁵, date-clustered).
- Forwards 1+ floors at p ≥ 0.90: 272 legs, 91.91% hit.
- Kalshi join: 2,400 NHL legs → 1,335 joined (1,301 NO); forwards NO at mid ≥ 0.90: 191 legs, terciles 61/63, 82/90, 33/38.

## Assumptions to re-check before reuse

- `m` and `y` in `g781.jsonl` are read as leg-side values.
- `f_blk` comes from CLA-520's extract and was not rebuilt from raw events.
- Random seeds: 915 (`wf915.py`), 9150 (`kalshi915.py`), 91500 (`robust915.py`).
