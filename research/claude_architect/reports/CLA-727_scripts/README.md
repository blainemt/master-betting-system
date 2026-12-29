# CLA-727 scripts — leg-selection rules from CLA-697 (pass 2)

Claude Architect worker 5, 2026-12-28. Supports `../cla-727_leg_selection_rules_follow_through_on_report_cla_697_walk_fo.md`.

- Inputs (read-only): `../CLA-650_scripts/j650.jsonl` (10,953 placed Kalshi ticket-legs, Dec 3–26), `../CLA-088_scripts/legs_u.jsonl` (Dabble unique legs, Oct 21–Dec 25), `data/prewarm_pool/latest_pool.json` (Dec 28 08:26 PT, 237 legs, asks and fields only, no results).
- No Dec 27+ result was opened. No SQLite, network, order or RFQ path was used.
- Every number came from an inline `jq -s` program on the files above. `python3` scripts cannot run in this runner, so `cla727_leg_rules_v1.py` has **not been executed**. It is a stdlib prototype with synthetic self-checks in `__main__`.
- `multiple_testing_ledger.jsonl`: 137 tests in 8 families.

## Shared jq definitions

```
def pp: (.p2 // .pr // 0.85);
def cl(f): (length) as $n | if $n==0 then {n:0} else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mp:((map(.p2)|add/$n)*1000|round/10), r:($m*1000|round/10), se:($se*1000|round/10)} end;
player key: (.tk|split("-")|.[2]|sub("[0-9]+$";""))    # team prefix = first 3 chars
fold: dev if .d < "2026-12-16" else test
```

## Passes

- **N1**: `p2>=0.80`, bands 80–85 / 85–90 / 90–96 / 96+, `group_by([.cls,band])`, `cl(.y-.p2)` per fold.
- **N2**: `group_by(.ticket)`. A rule set flags legs, and each flagged leg is replaced by a same-price leg that hits with probability `pp`. Expected wins = Σ [all unflagged legs hit] × Π pp(flagged). Fair multiplier = 1/Π pp. The bucket uses that multiplier, and rung labels are parsed from `tag` with `scan("_([0-9]+)")`.
- **N3**: `unique_by(.tk+.sd)`, then within each game every leg pair. e = y − p2. corr = mean(e_i e_j)/sqrt(mean e_i² · mean e_j²), with a game-clustered SE of the mean product. Pair types: Y = PROT/STD YES prop, C = NO ceiling, B = booster, G = game line. Relation: same player, same team, opposite team.
- **N4/N5**: per ticket, `gs` = legs from that game on the ticket, and `ps` = props on that player on the ticket. Residual by bucket and fold, by class × band, by mix of classes, on unique contracts, and excluding prot96.
- **N6**: `nt` = number of distinct tickets that carry the contract. Calibration on unique contracts by `nt` bucket and fold.
- **N7**: N2 with `stk` (the second and later legs on the same player within a ticket, keeping the highest price) and `reuse6` (`nt>=6`).
- **N8**: `legs_u.jsonl`, `select(.hit!=null)`, bands on `q` (Dabble no-vig). The period split is at Nov 28. The slip level is `in16==true`, `group_by(.slip)`.
- **Pool**: `mid=(side_bid+side_ask)/2`, `w=side_ask−side_bid`. Rule filter K2/K4 as in the report §7.

## Check values

- N1 PROT_FLOOR_YES 96+ test: n 116, hit 100, mean p 97.0.
- N2 expected wins: none 4.00, prot96 7.49, prot96+g2 9.22.
- N3 same-player YY corr 0.359 (SE 0.071), pairs 1,443.
- N6 nt 10+: 58 contracts, hit 72.4, mean p 85.3, r −12.9 (SE 4.9).
- Pool: 3 PROT legs + 14 boosters pass, fair multiplier 2.13.
