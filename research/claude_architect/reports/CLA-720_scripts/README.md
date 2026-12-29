# CLA-720 scripts (leg-selection rules from CLA-690, pass 2)

Every number in the report was produced by **inline jq** in this worker. `python3` needed approval in this session, and `jq --slurpfile` is refused, so the leg × ESPN-Out join reads both files through `jq -n '[inputs]'`. `leg_rules_720.py` is a prototype that was **not executed** here. Run `python3 -I <abs path>/leg_rules_720.py` before using it.

No SQLite database was opened. No result for any game on or after 2026-12-27 was read: `e645.jsonl` ends on Dec 26, the extract applies `.d <= "2026-12-26"` again, and `placed690.json` runs Dec 1–21.

## Inputs (read-only)

| File | Use |
|---|---|
| `../CLA-645_scripts/e645.jsonl` | Graded Kalshi tracker legs, Dec 3–26 (last pre-tip quote `t1`, mid `m1`) |
| `../CLA-114_scripts/ev.jsonl` | ESPN NBA status transitions (ESPN stamp `d`, true UTC; `b10` = minutes over the last 10 games) |
| `../CLA-690_scripts/placed690.json` | 2,529 real placed NBA legs in covered games, with relation and age of the most recent own or teammate Out at placement (built by CLA-690 `extra690.py`) |

Clock: e645 + 28,800 s = true UTC (CLA-653 README).

## Outputs

| File | What |
|---|---|
| `e720.jsonl` | 15,312 NBA tracker legs with `clean1`, `cov`, `team`, `pkey`, own flag, `tmo` (teammate 20+ min Outs: `a1`/`a0` age in minutes at last/first quote, `b10`, `conf`) and `opo` (opponent Outs) |
| `tracker720_out.json` | S690-2 reproduction and dose, mechanism, mirror and age-profile splits, plus the 180-minute window scan |
| `placed720_out.json` | The same flag on real placed legs, scored against the ask |
| `wf720_out.json` | Walk-forward veto (switches on when prior dates show n ≥ 30 and t ≤ −2) |
| `ladder720_out.json` | Hypergeometric all-hit probability per date for 100/250/500/1000x rungs, with and without the veto |
| `dabble720_out.json` | Dabble 16 replay (top-16 by mid, 1 per player, ≤ 2 per game) with the veto and refill |
| `rho720_out.json` | Same-team cross-player residual correlation, by Out status |
| `multiple_testing_ledger.jsonl` | 54 rows (cells and scenarios), 0 promoted |
| `leg_rules_720.py` | Shadow rule prototype plus self-test (not executed) |

## Check values

- 90c+ covered clean NBA panel: 2,751 legs, 87 games, hit 93.42, mid 93.22, Brier 0.06127. This matches CLA-690 exactly.
- S690-2 (YES, mid ≥ 0.85, teammate Out 180–360 min before `t1`): 99 legs, 19 games, −11.2 pp, SE 3.9, t −2.88. This matches CLA-690.
- Same flag on placed legs: 24 legs, 9 games, +4.8 pp vs ask, SE 4.5, t +1.07.

## Core jq extract (shape)

```
jq -c -n '<name-key and team helpers>; [inputs] as $all
  | ($all|map(select(has("ty") and .g!=null))) as $ev   # ev.jsonl rows
  | ... Out events: to ~ "Out" and fr !~ "Out" ...
  | $all[] | select(has("l") and .s=="nba" and .d<="2026-12-26") | ...' \
  ../CLA-114_scripts/ev.jsonl ../CLA-645_scripts/e645.jsonl > e720.jsonl
```

The full command is in the CLA-720 report appendix.
