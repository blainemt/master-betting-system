# CLA-671 scripts: follow-through on CLA-641 (live/sharp × GB-145 findings)

Run from anywhere with `python3 <absolute path>`. In this session `python3` scripts ran (unlike CLA-641, which used jq only). Every input is a sibling extract or a single named JSON file. No SQLite database, `-wal`/`-shm` file or parquet was opened. No Dec 27+ outcome was read: `s3_panel.py` keeps `d <= 2026-12-26` and also drops any ticker carrying a `26DEC27`+ token (it found none). `s6_fill_meta.py` prints placement metadata only, with no result fields.

| Script | Output | What |
|---|---|---|
| `s0_inspect.py` | stdout | Event types and keys in `data/real_kalshi_combos.jsonl` (schema only) |
| `s1_coverage.py` | stdout | Date and in-play coverage of `j650`, `j644`, `tl_lead` and `pl_join` |
| `s2_dec26.py` | stdout | Dec 26 rows in `j650`: no `lead` on any row; tags show D26LIVE waves |
| `s3_panel.py` | `panel671.jsonl` (11,479 ticket-legs) | Dec 1–25 from CLA-641 `tl_lead` plus Dec 26 from CLA-650 `j650`. Dec 26 `lead` is recomputed from CLA-641 `tips.jsonl` and CLA-407 kickoffs, with tz-aware parsing. Adds the pregame anchor `pm_pre`: `pl_join.mlast`, or else the CLA-638 `path.jsonl` last pre-tip mid, with `*PROT` mapped to its standard twin. Also adds `pm_age_min`, `mnow`, and `posted` (1/Π ask) |
| `s4_analysis.py` | `s4_results.json`, `s4_digest.txt` | A1 reproduces CLA-641; A2 Dec 26 forward cells; A3 per-date; A4 pregame-anchor test; A5 ex-ante gate cells; A6 ticket replay; A7 markup robustness (numpy day-FE OLS, day-clustered); A8 CLA-641 vs CLA-655 reconciliation |
| `s5_pool_coverage.py` | stdout | Gate-input coverage on `data/prewarm_pool/latest_pool.json` (Dec 28 04:31 build) |
| `s6_fill_meta.py` | stdout | Placement metadata of `combo_fill` rows with slate ≥ Dec 27 (audit of the research-only hold) |
| `s7_replay.py` | `s7_replay.json`, `shadow_cla671_dec01_26.jsonl` | Replays `cla671_live_sharp_gate.py` on unique placed legs at floors 0.80, 0.85 and 0.90, in `live_ticket` and `shadow` modes |
| `s8_pooled.py` | `s8_pooled.json` | Pooled Dec 1–26 in-play cells with game- and day-clustered SE |
| `cla671_live_sharp_gate.py` | — | Gate v2 prototype, schema `cla671.live_sharp_gate.v1` |
| `test_cla671_live_sharp_gate.py` | — | 24 unit tests. `python3 -m unittest discover -s <this dir> -p "test_cla671*.py"` passes 24/24 |
| `multiple_testing_ledger.jsonl` | — | Principal looks of this brief |

## Check values
- A1 equals the CLA-641 check values: in play n 424, residual −0.0405, SE 0.0207; first 20 min n 117, −0.1018, SE 0.0379.
- A2 Dec 26 in play: n 66, 8 games, ask 0.879, hit 0.879, residual −0.0006, SE 0.033.
- A4 pooled anchor: n 180, residual vs ask −0.0599, residual vs anchor −0.0086, paired Brier difference −0.00015 (SE 0.0053).
- A7 base: b = [0.2724, 1.0107], se = [0.0657, 0.1885], n 147, 12 days. With controls the in-play share coefficient is 0.7346 (SE 0.3004).

## Caveats in the replay
- The panel has no bid for placed legs, so `s7` uses `bid = ask − 0.01`. The floor test is then on ask − 0.005.
- Sharp and news fields are absent from history, so every steam and news check comes out NOT_EVALUATED.
- `is_player_prop` is a series-name heuristic.
