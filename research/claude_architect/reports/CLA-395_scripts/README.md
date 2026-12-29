# CLA-395 scripts: follow-through on CLA-359 (leg-selection rules by series)

Written Dec 27, 2026. Python ran in this session (`python3 -I`). No database was opened; inputs are JSONL extracts made by earlier briefs. Every input row is dated before Dec 27, 2026, and each script asserts it, so the Dec 27+ holdout stays sealed.

| File | What it does | Output |
|---|---|---|
| `analysis.py` | Reproduces CLA-359 section 6. Adds date-clustered SEs, fine Protected price bands, a walk-forward floor re-discovery, line legs by kind, player NO ceilings, `pcal`, a 162-ticket lint replay and the Dabble Dec 12–25 out-of-sample check | `results.json`, `ticket_replay.jsonl` |
| `analysis2.py` | Player NO-ceiling trap screen (by series, walk-forward), NHL same-team pairs, and slate capacity under 3 rule variants × per-game caps 1/2/3 | `results2.json` |
| `cla395_leg_rules.py` | Rules v2 prototype: leg lint, construction caps, kappa ranking, the L1 capacity gate and wave caps. `--selftest` runs the fixture asserts (PASS); `--replay` builds waves from placed-leg pools for Dec 20–26 | `replay_v2.jsonl` |
| `example_tickets.py` | Composition of the replay tickets used as worked examples | `example_tickets.json` |
| `multiple_testing_ledger.jsonl` | 23 tested variants from this brief | — |

Inputs:
- `../CLA-359_scripts/placed_legs_d26.jsonl`
- `../CLA-361_scripts/tickets.jsonl`
- `../CLA-088_scripts/legs_u.jsonl`

To run, from the repo root:

```
python3 -I research/claude_architect/reports/CLA-395_scripts/analysis.py
python3 -I research/claude_architect/reports/CLA-395_scripts/analysis2.py
python3 -I research/claude_architect/reports/CLA-395_scripts/cla395_leg_rules.py --selftest --replay
python3 -I research/claude_architect/reports/CLA-395_scripts/example_tickets.py
```

Golden values:
- R1 dropped arm, Dec 20–26: 639 legs, gap −6.16, game SE 2.03, date SE 3.57.
- Protected YES at 96¢+, Dec 20–26: 92 of 92.
- Strict lint replay: 2.1% of ticket-legs kept.
- `--selftest` prints `"selftest": "PASS"`.
