# CLA-802 scripts: live/sharp integration of the CLA-733 compliant ticket, pass 3 (follow-through on CLA-770)

Claude Architect worker 2, Dec 28, 2026 PT. Every number came from read-only `jq` over extracts already on disk. There was no SQLite, no network, no orders or RFQs, no production edits and no commits.

`python3` needs approval in this runner, so `cla802_live_layer_v2.py` was **desk-checked, not executed**. Expected result: `python3 -I cla802_live_layer_v2.py --selftest` → `PASS` (18 cases).

**Holdout.** Graded rows come from Dec 3–26 games only (HZ, `contracts765`). The Dec 26–28 pool panel was read for **quotes only**, and only for pregame rows with pool lead ≥ 180 min. That margin absorbs the +3 h `start_utc` trap from CLA-303, so no in-game quote or result for a Dec 27+ game was read.

`R` = `/workspace/master-betting/research/claude_architect/reports`. Programs ran inline as `jq -s -c '<prog>' <abs path> [> out]`.

## Inputs

| Short | Path | Use |
|---|---|---|
| HZ | `R/CLA-648_scripts/hz648.jsonl` | F/E/L quote horizons, graded (NBA/NHL props, NCAAB game lines) |
| TIPS | `R/CLA-641_scripts/tips.jsonl` | game → tip (PT wall time) |
| C765 | `R/CLA-765_scripts/contracts765.jsonl` | per slate × contract: first and last placer mid (`pf`/`pl`), `span`, `np` |
| L765 | `R/CLA-765_scripts/l765.jsonl` | placed legs: `lead`, `tmK`, `m60`, `b` |
| PP | `R/CLA-676_scripts/pool_panel.jsonl` | 88 pool builds, Dec 26–28 (quotes only) |

## Outputs

| File | Rows | What |
|---|---|---|
| `p1_rows.jsonl` | 5,804 | HZ legs tight at E and L: `u` unit, `mE`, `mL`, `ri` = mL − mE, `n` unit size, `sL`/`sE`/`sS` = picked by L, by E, or by (E+L)/2 |
| `p4_dabble_asof_legs.jsonl` | 2,980 | Dabble candidates at 2:30 PM PT: as-of HZ row, games tipping ≥ 3:00 PM, tight, mid ≥ 0.90, no NCAAB; `age` = quote age in min at build |
| `stage_k60_pool.jq` | 1 line | `cla802.k60_pool.v1` stage. Paste it inline: `jq -s -c '<body>' R/CLA-676_scripts/pool_panel.jsonl` |
| `shadow_k60_pool.jsonl` | 6,920 | output of that stage (anchors 967, boosters 4,180, core game lines 1,773) |
| `cla802_live_layer_v2.py` | — | unexecuted v2 port: `live_leg_check`, `k_move_60`, `price_memory_flag`, `sticky_pick`, `dabble_build` (primary cap 2 plus shadow cap 3), `shadow_row`, `pool_k60_rows`, `--selftest`, `--pool-k60` |
| `multiple_testing_ledger.jsonl` | 7 | 93 looks, 0 promoted |

## Program bodies (as run)

Shared helpers (from CLA-770):

```
def ok: .a>=0.90 and .a<1 and .b>=0.30 and .w<=4 and .mid>0 and .mid<=.a;
def un: (.l|split(":")[0]|split("-")) as $p | (if (.se|test("SPREAD|TOTAL|GAME")) then .g+"|GL" else .g+"|"+$p[2] end);
def zc(f): if length==0 then null else (map(f)|add) as $s | (group_by(.g)|map((map(f)|add) as $u | $u*$u)|add|sqrt) as $se | (if $se>0 then ($s/$se*100|round/100) else null end) end;
```

**p1_rows:**

```
group_by(.l) | map((map({key:.h, value:.})|from_entries) as $h | select($h.L != null and $h.E != null) | select(($h.L|ok) and ($h.E|ok)) | {l, u:($h.L|un), g, d, sp, sd, y, mE:$h.E.mid, mL:$h.L.mid, mF, ri:($h.L.mid-$h.E.mid)}) | group_by(.u) | map(length as $n | (max_by(.mL).l) as $pL | (max_by(.mE).l) as $pE | (max_by((.mE+.mL)/2).l) as $pS | map(. + {n:$n, sL:(.l==$pL), sE:(.l==$pE), sS:(.l==$pS)})) | add | .[]
```

- **P1 rise × selection.** Rise buckets: `up2` (ri ≥ 0.0199), `up1` (≥ 0.0099), `down` (≤ −0.0099), else `flat`. The cells are grouped by `[bucket, sL]` on units with n ≥ 2.
- **P1b pick rules.** For each unit with n ≥ 2, take the legs picked by L, by E and by S. Score each pick's y against its own `mL`. z = `zc(yE − yL)` and `zc(yS − yL)`. Halves: H1 is d < 2026-12-17.
- **P1c price memory.** Risen legs (ri ≥ 0.0099). Compare Brier(y, min(mE, mL)) with Brier(y, mL); `dBr` is ×10⁴ and `dBr_z` is game-clustered.

**p4 legs:** input is `cat TIPS HZ | jq -n -c`.

1. Reduce the input into a tips map and the HZ rows. Keep rows with `sp != "ncaab"`.
2. Group by `.l`. Set B = `d + "T14:30:00Z"` and keep legs with tip ≥ B + 1800.
3. The as-of row is the row with the smallest `ld` among those where tip − ld·60 ≤ B.
4. Keep the leg if that row passes `ok` and has mid ≥ 0.90.

**P4 slips:**

```
def slip($k): group_by(.u)|map(max_by(.mid))|group_by(.g)|map(sort_by(-.mid)|to_entries|map(.value+{gi:.key})|.[0:$k])|add|sort_by(-.mid)|.[0:16];
```

Group by date. A slip is full only at exactly 16 legs. z = Σ_slip Σ(y − mid) / √Σ_slip (Σ(y − mid))².

**P2** runs on C765. It excludes NCAAB, needs both prices, and assigns a family:

- ANCHOR: `PROT_FLOOR_YES` with `af` or `al` ≥ 0.96;
- BOOSTER: `TAIL_TOTAL_NO`, `ALT_SPREAD_NO`, `MONEYLINE_NO`;
- CORE_GL: `MONEYLINE_YES`, `SPREAD_YES`, `TOTAL_FLOOR_YES`.

A move is ±0.0199 on pl − pf.

**P3 / stage.** See `stage_k60_pool.jq`. Mids are integer half-cents, (a + bi)·100. The history lookup uses every pregame compliant-family row, so anchors below 96c also count as history. Steam is `EVALUATED` when a snapshot of the same leg exists in [b − 70, b − 50] min.

## Check values

- p1: 5,804 legs (NBA 2,257, NCAAB 3,177, NHL 370). Units with n ≥ 2: 1,264. These reproduce CLA-770 Q2: E-build re-pick differs in 178, z(E − L) 1.15, H1 1.89, H2 −0.45.
- p4 at cap 2 reproduces CLA-770 Q4 (2:30 PM, width ≤ 4): 11 full slips, 15.38 expected against 15.36 real, 5 at 16/16 against 5.94 expected, z −0.09, 176 legs at 96.0 / 96.1, median age 137 min.
- Stage: anchors 700 / 100 / 167 (EVALUATED / LEG_ABSENT / NO_BUILD), REPRICE 27, crossed 96 48. Boosters 2,800 / 388 / 992, REPRICE 21. Core 1,229 / 146 / 398, REPRICE 15. The earlier float-based pass gave the same REPRICE counts.
- Float check: of 3,856 exact 2c mid moves built from integer-cent asks and bids, 684 give `(m1 − m0) < 0.02` in IEEE doubles. This is V1-D2.
