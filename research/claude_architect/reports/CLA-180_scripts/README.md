# CLA-180 scripts and reproduction

Every number in `../cla-180_walk_forward_validation_5_status_at_5_23_pm_pt.md` comes from these Python files, executed on 2026-12-27 between 1:19 and 1:45 AM PT. No database was opened and no parquet was read. Run from the repository root:

```
python3 research/claude_architect/reports/CLA-180_scripts/p1_build_panel.py
python3 research/claude_architect/reports/CLA-180_scripts/p2_analysis.py
python3 research/claude_architect/reports/CLA-180_scripts/p3_checks.py
python3 research/claude_architect/reports/CLA-180_scripts/p4_tracker_and_extension.py
python3 research/claude_architect/reports/CLA-180_scripts/p5_status_at_1723.py
python3 research/claude_architect/reports/CLA-180_scripts/p6_first_hour.py
python3 research/claude_architect/reports/CLA-180_scripts/p7_mid_check.py
python3 research/claude_architect/reports/CLA-180_scripts/cla180_status_stamp.py --selftest
python3 research/claude_architect/reports/CLA-180_scripts/cla180_status_stamp.py --replay research/claude_architect/reports/CLA-180_scripts/panel_units.jsonl --out research/claude_architect/reports/CLA-180_scripts/shadow_replay.jsonl
```

`p1` must run first; `p2` writes `panel_units.jsonl`, which `p3`, `p6` and the prototype read.

## Files

| File | Rows | What it is |
|---|---:|---|
| `panel.jsonl` | 9,944 | Graded placed Kalshi ticket-legs, Dec 1–26. `src` (`la` = `research/loss_autopsy/legs_all.jsonl`, `rk` = `data/real_kalshi_combos.jsonl` fill rows joined to the latest `leg_grades` row), `d` slate date, `tk` ticket, `m` leg ticker, `s` side, `ser` series, `sp` sport, `kind`, `prot`, `cl` leg class, `a` ask at placement (null when unpriced), `y` hit, `lead` hours from placement to scheduled start (negative = in play; null on many Dec 26 rows until `p2` fills it), `pl` placement time (PT), `live` ledger live marker, `w` quote width when logged, `c` calibrated p, `tag` |
| `panel_units.jsonl` | 5,891 | One row per leg, slate and lead bucket (ask averaged, `nt` tickets), leads filled from a game-code start map. `b` lead bucket (`LIVE`, `P0_1h`, `P1_3h`, `P3_6h`, `P6h+`, `UNK`), `lv` (`LIVE`/`PRE`/`UNK`), `clk` placement clock bucket |
| `wf_rows.jsonl` | 2,002 | Walk-forward test legs at ask 0.90+: `a`, `p_pool`, `p_lv`, `p_bk`, `p_cl`, `p_cllv`, `y`, `d` |
| `shadow_replay.jsonl` | 5,891 | Prototype output in the `cla180.status_stamp.v1` schema |
| `cla180_status_stamp.py` | | Prototype: status stamp, shadow flags, rule-status register lookup, shrunk shift fit, replay. Executed; `--selftest` prints `selftest ok` |
| `p0_profile.py`, `p0b_dec26.py` | | Ledger profiling used to find the fields |
| `t.py` | | One-line scratch file from a Python availability check. The runner refused `rm`, so it stays; it can be deleted |

## Method notes

- **Leg class:** series minus `KX`, sport prefix and `PROT`; `total` if it contains `TOTAL`, `spread` if `SPREAD` or `WINMARGIN`, `ml` if `GAME`, `ML`, `1H`, `1Q` or `1P`, else `prop`. Classes: `A_PROT_YES`, `B_STD_YES`, `C_NO_CEIL`, `D_LINE_YES`, `E_LINE_NO`, `H_ML`.
- **Gap and SE:** hit rate minus mean price; SE from slate-date cluster sums, `sqrt(D/(D-1) * sum(c^2)) / n`.
- **Walk-forward:** test slates from the sixth slate with at least 200 training legs; a cell's shift is `logit(shrunk hit) - logit(shrunk mean price)` with 200 pseudo-legs at the pooled values; training uses strictly earlier slates.
- **Start times:** fill-row `tip` or `start_time`; else the median implied start of other legs on the same game code; else `CLA-174_scripts/panel_dec26.jsonl`; NFL kickoffs for Dec 26 from `data/raw/nfl_games.csv` (used in `p5` only).
- **Oct–Nov extension (`p4`):** Kalshi game code = US Eastern date + away + home, matched to ESPN grading files with the aliases `WSH→WAS`, `UTAH→UTA`, `NO→NOP`, `GS→GSW`, `SA→SAS`, `NY→NYK`, `LAR→LA` (NBA and NFL only). 4,125 ticket-legs matched, 617 unmatched; college legs are not covered.

## Traps met

- `ts_pt` in the combo ledger comes in two formats (`2026-12-25T10:40:02-08:00` and `2026-12-25 16:50:59 PT`), and two tickets with `slate_date` Dec 26 were placed at 10:45 PM on Dec 25. Compare full timestamps, never the clock time alone.
- `live` on a fill row is a ticket-level value; `live_state_reason` in `legs_all.jsonl` is filled on 80 of 8,440 rows. Neither is a per-leg in-play marker. Use `lead < 0`.
- `build_legs.py:275-279` approximates a missing start as 10:00 AM PT and discards negative results, so a few positive leads on night-before tickets are lower bounds.
- A shell heredoc containing braces and quotes is refused by the runner; write script files with the editor tool and run them by path.
