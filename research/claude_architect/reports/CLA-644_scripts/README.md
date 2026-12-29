# CLA-644 scripts: live and sharp-market integration of "5. Status at 5:23 PM PT"

Run from `/workspace/master-betting`. Every pass is a read-only, one-line `jq` program over JSONL files already on disk. No SQLite, no network, no orders, no RFQs. `python3` needed approval in this runner, so `cla644_status_live_gate.py` is an **unexecuted** shadow prototype.

Holdout: every graded row is from a game dated Dec 26, 2026 or earlier.

## Inputs (reused, not modified)

| File | Rows | Use |
|---|---|---|
| `reports/CLA-551_scripts/rows551.jsonl` | 7,272 | Placed legs with the as-of status count `n_own` |
| `reports/CLA-635_scripts/st635.jsonl` | 29,674 | Tracker F/H/L mids, widths, hours to tip, ESPN labels |
| `reports/CLA-182_scripts/placed_status.jsonl` | 4,334 | Placement epoch, `hz_m` minutes to tip, `qage_m` |

## Outputs

| File | What |
|---|---|
| `j644.jsonl` | Joined panel, one row per placed leg: tier, quote path, placement timing |
| `p1_factor_tier.jsonl` | Factor × level × tier cells against the ask (game-clustered z) |
| `p2_steam_slope_tier.json` | Steam slope by tier and sport × tier: against the ask, the last mid, and within date × sport × class; class mix by tier |
| `p3_horizon_tier_fe.json` | Horizon × tier within date × sport × class; in-game legs by class; U0 by class × horizon |
| `p4_live_vs_pregame_mid.json` | In-game legs: Brier at the live ask against the last pregame mid |
| `p5_wf_steam_tier.json` | Walk-forward steam offset, pooled and per tier, four subsets |
| `p6_live_pre_calibration.json` | Live and pregame calibration by ask band and tier; in-game class × 96¢ split |
| `p7_wf_live_haircut.json` | Walk-forward live haircut `p = ask − h` |
| `cla644_status_live_gate.py` | Shadow gate prototype (schema `cla644.status_live_gate.v1`), not executed |

## Programs (bodies as run)

Join (writes `j644.jsonl`):

```
cat reports/CLA-551_scripts/rows551.jsonl reports/CLA-635_scripts/st635.jsonl reports/CLA-182_scripts/placed_status.jsonl | jq -c -n 'reduce inputs as $r ({S:{}, P:{}, R:[]}; if ($r|has("n_own")) then .R += [$r] elif ($r|has("fm")) then .S[$r.l] = $r elif ($r|has("pt")) then .P["\($r.tk):\($r.sd)"] = $r else . end) | . as $A | $A.R[] | . as $x | ("\($x.t):\($x.sd)") as $k | ($A.S[$k]) as $s | ($A.P[$k]) as $p | {t, sd, sp, cls, a, y, d, gk, copies, n_own, tier:(if .n_own == 0 then "U0" elif .n_own < 30 then "T1" else "E30" end), ins:($s != null), fm:$s.fm, hm:$s.hm, lm:$s.lm, fw:$s.fw, hw:$s.hw, lw:$s.lw, fh:$s.fh, hh:$s.hh, lmin:$s.lmin, fi:$s.fi, hi:$s.hi, li:$s.li, inp:($p != null), hz:$p.hz_m, qage:$p.qage_m, pt:$p.pt}'
```

The clustered cell function used in P1, P3 and P6:

```
def cl(rs; f): (rs|length) as $n | (rs|map(f)|add/$n) as $m | (rs|group_by(.gk)|map(map(f - $m)|add|. * .)|add) as $v | {n:$n, g:(rs|map(.gk)|unique|length), hit:..., ask:..., d:($m*1000|round/10), z:($m/(($v|sqrt)/$n))};
```

- **P1:** band 0.80–0.99. Factor rows are built for `steamFH` (F→H at least 2 h apart, ±0.02), `finalHL` (±0.02), `book` (bid `lm − lw/2 < 0.30` is one-sided, `lw > 0.05` is wide), `injlab`, `horizon` and `qage`, then grouped by [factor, level, tier], with `cl(.; .y − .a)`.
- **P2:** OLS slope of r on `s = hm − fm` with a game-cluster sandwich SE. r is `y − a`, `y − lm`, or `y − lm` demeaned within `d|sp|cls`.
- **P3:** placement-stamped band legs. `ra = y − a`, demeaned within `d|sp|cls`, then grouped by horizon × tier.
- **P4:** in-game legs with `lm`. The per-leg Brier difference `(y − a)² − (y − lm)²` gets a game-clustered SE.
- **P5:** `fitb(rs) = Σ s(y − lm) / (Σ s² + 0.5)`. Each test date fits on strictly earlier dates (first 5 dates are burn-in), pooled and per tier, with `p = clip(lm + b·s, 0.01, 0.99)` and a ΔBrier against `lm` with game-clustered SE.
- **P6:** placement-stamped band legs without NCAAB, grouped by phase × band, phase × tier, and in-game class × (ask ≥ 0.96).
- **P7:** in-game legs without NCAAB. `h_d = Σ_{earlier}(a − y) / (n_earlier + 20)`, `p = a − h_d`, ΔBrier against the ask with game-clustered SE.

Degenerate cells: a cell where every leg hit, or that has a single game, has zero within-cluster variance, so its printed z is meaningless (for example the U0 live, NCAAB live and NFL single-game cells). The report does not use those z values.
