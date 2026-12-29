# CLA-549 scripts and outputs

Written 2026-12-28, 01:52–02:35 AM PT, by Claude Architect worker 8. Everything here came from read-only, single-line inline `jq` over JSONL extracts saved by earlier briefs. `python3` was refused in this runner. No database was opened, no RFQ or order was sent, no production file was edited, and nothing was committed.

## Files

| File | Content |
|---|---|
| `results.jsonl` | Every number in the report, schema `cla549.result.v1`, one row per table and sport (T1–T8). Arrays are `[estimate, SE, pairs]` for correlations and `[n, wins, expected, ratio, SE]` for blocks |
| `multiple_testing_ledger.jsonl` | 96 looks registered by this brief, grouped by family |
| `cla549_cluster_rule.py` | Shadow linter prototype for the cluster rule (report section 7). **Never executed.** Run `python3 cla549_cluster_rule.py --selftest` first |

## Inputs (all read-only)

- `../CLA-178_scripts/wf_legs.jsonl`: 8,300 unique priced placed legs, with an independence flag and walk-forward offsets.
- `../CLA-178_scripts/blocksB.jsonl`: 2,267 unique same-game leg sets at 85–99c.
- `../CLA-178_scripts/tix.jsonl`: 561 real tickets with replay variants.
- `../CLA-080_scripts/fills.jsonl` joined to `../CLA-175_scripts/tl.jsonl` on the middle block of `mve`.
- `../CLA-266_scripts/stage_a_rfq_marginal.jsonl`: GB-145 marginal quote rows (30 in scope).
- `../CLA-103_scripts/panel_trk.jsonl`: 25,712 tracked legs with ask and mid.
- `../CLA-111_scripts/wf_slips.jsonl`: 66 graded Dabble 16-leg slips used here.
- `../CLA-542_scripts/shadow_pool_legs_20261228.jsonl`: Dec 28 pool. Quotes only; outcomes were not opened.

## Programs (paste inline; keep them on one line)

Pair correlation split into player and game-line units (T2). `u == "T"` marks a game-level leg:

```
def ps: {s: (map(.r)|add), q: (map(.r*.r)|add), n: length} | {pp: ((.s*.s - .q)/2), np: (.n*(.n - 1)/2)}; def sm(f): {pp: (map(f.pp)|add // 0), np: (map(f.np)|add // 0)}; ... group_by(.d) | map(group_by(.sp) | map(. as $S | ($S|map(select(.u != "T"))|group_by([.g,.u])|map(ps)|sm(.)) as $PU | ($S|map(select(.u == "T"))|group_by(.g)|map(ps)|sm(.)) as $LN | ($S|map(select(.u != "T"))|group_by(.g)|map(ps)|sm(.)) as $PG | ($S|group_by(.g)|map(ps)|sm(.)) as $G | ($S|ps) as $W | {...}))
```

The residual is `r = y - p2`: the outcome minus the ask plus the class-by-rule-status offset learned from earlier dates. Each leg is kept once (`group_by([.m,.s]) | map(.[0])`), test dates run from Nov 1, and the ask band is 0.85–0.99. Correlation is pair covariance divided by the sport's mean squared residual, with the SE clustered by date. The full program is in the report appendix.

Within-date-and-class independence effect (T1): `x = 1` for a leg that was the only one from its game on its ticket, `e = y - a`, both demeaned within the `date|class` cell; the slope has a date-clustered sandwich SE.

Walk-forward sport × independence × class offset (T1 Brier): offset = `sum(y - a) / (n + 200)` over strictly earlier dates in the cell `sp|ind|cls`, clipped to [0.5, 0.995].

## Golden values

| Quantity | Value |
|---|---|
| Test legs (85–99c, Nov 1+) NBA / NFL / NHL / NCAAB / NCAAF | 3,463 / 418 / 826 / 511 / 47 |
| Cross-game pair correlation, NBA | −0.002 (0.001), 410,854 pairs |
| Same-game line-cluster correlation, NBA / NHL / NCAAB | 0.156 / 0.112 / 0.208 |
| Different-player same-game correlation, NBA / NFL / NHL | 0.000 / 0.009 / 0.029 |
| GB-145 same-game credit, NBA (n 12) | 0.905 |
| NBA tracker legs asked 98–99c | 268 legs, hit 94.8% |
