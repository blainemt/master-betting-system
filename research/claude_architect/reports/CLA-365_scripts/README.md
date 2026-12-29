# CLA-365 scripts

Worker 7, 2026-12-27, started 20:04 PT. All numbers came from single-line inline `jq` programs. `python3` needed approval in this runner and was not used, so the Python in the report is an unexecuted spec. No database was opened. No result for a game dated 2026-12-27 or later was read: every input ends on or before 2026-12-26.

## Files

| File | Rows | Built from | Content |
|---|---|---|---|
| `uleg.jsonl` | 3,539 | `CLA-361_scripts/tickets.jsonl` (162 placed, graded core-sport tickets, Nov 30 – Dec 26) | One row per (placement day, leg ticker): `d`, `k`, mean ask `a`, outcome `y`, class `cls`, sport `sp`, game `g`, reuse count `r`, min and max same-game count on the carrying tickets (`kgmin`, `kgmax`), min ticket length `nmin`. |
| `class_band.jsonl` | 24 | `uleg.jsonl` | Class × ask band, all / F1 (to Dec 12) / F2 (Dec 16 – Dec 26): n, days, hit, ask, gap, day-clustered SE, Brier at ask. |

## Programs (paste inline; `jq -f` is refused)

1. Unique legs: `jq -c '. as $t | .legs[] | {d: $t.pd, k, a, y, cls, sp, g, kg, tk: $t.tk, n: $t.n}' tickets.jsonl | jq -s -c 'group_by([.d, .k]) | map({d: .[0].d, k: .[0].k, a: ((map(.a) | add) / length), y: .[0].y, cls: .[0].cls, sp: .[0].sp, g: .[0].g, r: length, kgmin: (map(.kg) | min), kgmax: (map(.kg) | max), nmin: (map(.n) | min)}) | .[]' > uleg.jsonl`
2. Class × band table: bands `<85`, `85–90`, `90–95.5`, `95.5–98`, `98+`; folds split at Dec 12; day-clustered SE `sqrt(D/(D−1)·Σ_d (s_d − n_d·gap)^2)/N`.
3. Game-clustered SE: same formula grouped by `g`.
4. Walk-forward class-band offset: for each test day from the 4th, offset = Σ(y − a)/(n + 50) on strictly earlier days for the same class × band; forecast clipped to [0.01, 0.995]; Brier vs ask.
5. Admission replay: rule set of report §4 applied to `uleg.jsonl` ex-NCAAB, ask ≥ 0.80.
6. Dabble: `CLA-088_scripts/legs_all.jsonl`, `size == 16`, graded, `pf` present; folds split at Dec 3.

## Golden values

- Unique legs 3,539; ex-NCAAB ask ≥ 0.80: 2,447.
- `*PROT` YES 90–95c: 119 legs, 15 games, hit 85.7% vs ask 92.5% (gap −6.8 pp, game SE 4.2).
- Team-level tail legs ex-NCAAB 85–95c: 144 legs, 50 games, hit 93.1% vs ask 89.5% (+3.6 pp, game SE 2.5). NBA +6.0 (3.3), NHL −4.2 (7.0).
- Player NO 90–95c: 710 legs, 96 games, 92.0% vs 92.2%.
- Walk-forward offset vs ask, all classes: Brier 0.1142 vs 0.1138 (worse by 3.8e-4), 5 of 12 days better.
- Dabble: 1,040 legs, 67 slips, 37 dates; 80%+ pf band 88.4% vs 87.9% (n = 121).
