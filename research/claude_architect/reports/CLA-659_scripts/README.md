# CLA-659 scripts: top-trader rules x live/sharp integration

Research and shadow only. No database, network, production edit, bet, RFQ or git change. All scripts ran with python3 in this session (2026-12-28, about 06:36 to 07:05 PT). No result for Dec 27+ games was read (inputs end Dec 26).

## Rerun (absolute paths, in order)

```
python3 /workspace/master-betting/research/claude_architect/reports/CLA-659_scripts/asof_book_inversion.py   # E1 -> e1_legs_asof.jsonl, e1_results.json (a few minutes; scipy)
python3 /workspace/master-betting/research/claude_architect/reports/CLA-659_scripts/e2_veto_checks.py        # E2 -> e2_results.json, e2_prot_legs.jsonl
python3 /workspace/master-betting/research/claude_architect/reports/CLA-659_scripts/e3_ticket_attribution.py # E3 -> e3_results.json
python3 /workspace/master-betting/research/claude_architect/reports/CLA-659_scripts/e4_calibration.py        # E4 -> e4_results.json
python3 /workspace/master-betting/research/claude_architect/reports/CLA-659_scripts/cla659_tt_live_gate.py --selftest   # prints "selftest ok"
```

Inputs: `../CLA-285_scripts/book_rows_nba.jsonl`, `../CLA-285_scripts/legs_book_nba.jsonl`, `../CLA-285_scripts/legs_book_nba_p26.jsonl`, `../CLA-177_scripts/tl.jsonl`.

## Check values

- E1: 20,887 graded legs; 8,354 with an open main line; 453 ambiguous; 47 not as-of (dropped). Fit r: points 8, rebounds 48, assists 512, threes 512; shifts yes -0.2484, no +0.2724.
- E1 walk-forward (tracked tight, Dec 21-26): 3,693 legs, Brier pinv - mid +0.00180 (SE 0.00171); ask 90c+ 1,163 legs -0.00013 (SE 0.00073).
- E2 pooled *PROT YES 90c+: vetoed 89/113, kept 184/196, diff -15.1 pp, SE 4.6, z -3.32 (30 games).
- E3: 72 tickets Dec 21-25; 29 with a vetoed leg ($43.97), 0 won; 43 without, 4 won; 0 lost only by vetoed legs.
- Gate parity: pure-Python NB in `cla659_tt_live_gate.py` equals the scipy path to 6 decimals on 4 cases.

## Traps

- `pwc` in the CLA-285 leg file is the one-sided close /1.07 for alt rungs (about 3 pp low); do not subtract it from the calibrated `pinv`. E2 inverts the close main line the same way instead.
- Dec 26 placed rows have no ticket time; the as-of check is assumed for them (open about 12 h before tip).
- Points r = 8 makes almost every points floor at 90-96c a veto; the family split has only 8 kept points legs.
