# CLA-756 scripts and reproduction

The runner refuses `python3`, so every number in the report comes from the inline `jq` programs below, run on 2026-12-28. `cla756_xsport_timing_capacity.py` is a desk-checked prototype and **has not been executed**.

Inputs (read only):

- `T` = `research/claude_architect/reports/CLA-688_scripts/p688.jsonl`: tracker legs, NBA, NHL and NCAAB, Dec 3–26. Fields include the first and last pre-tip quotes (`m0`, `m1`, `w0`, `w1`), `t0`, `t1`, `tip`, `y` and `g`.
- `L` = `research/loss_autopsy/legs_all.jsonl`: placed ticket-legs. Fields include `ask`, `lead_h`, `placed`, `combo`, `event_id`, `result`, `minutes` and `l5_min`.

Holdout filter on every `L` pass: `date < "2026-12-27"`, plus a ticker date token matching `^26DEC(0[1-9]|1[0-9]|2[0-6])$`. This drops 1,863 NBA, 255 NFL, 55 NHL and 24 NCAAF ticket-legs whose game is Dec 27 or later. On every `T` pass: `d < "2026-12-27"`.

Disclosure: the first coverage call (P0) printed whole-file result tallies by sport, and those tallies included the sealed rows. Only those counts were seen. No sealed leg or outcome was used in any test.

Unique placed legs are de-duplicated on `ticker+side`, keeping the earliest `placed` (the CLA-715 copy-inflation guard).

Helper used in most passes. It gives a game-clustered (or `g`-clustered) mean residual and SE:

```
def cse(rs): (rs|length) as $n | if $n==0 then {n:0} else (rs|map(.r)|add/$n) as $mu | (rs|group_by(.g)|map((map(.r-$mu)|add))|map(.*.)|add|sqrt/$n) as $se | {n:$n,g:(rs|map(.g)|unique|length),res:($mu*1000|round/10),se:($se*1000|round/10)} end;
```

Helper for within-cluster contrasts. It gives the weighted mean of (late group mean − early group mean), weighted by min(n_late, n_early):

```
def wd(G): (G|map(select((map(select(.late))|length)>0 and (map(select(.early))|length)>0))|map({w:([(map(select(.late))|length),(map(select(.early))|length)]|min),dd:((map(select(.late))|map(.r)|add/length)-(map(select(.early))|map(.r)|add/length))})) as $D | if ($D|length)==0 then {k:0} else (($D|map(.dd*.w)|add)/($D|map(.w)|add)) as $m | {k:($D|length),diff:($m*1000|round/10),se:((($D|map(.w*.w*(.dd-$m)*(.dd-$m))|add)|sqrt)/($D|map(.w)|add)*1000|round/10),pos:($D|map(select(.dd>0))|length)} end;
```

## Passes

| Pass | File(s) | Program core | Check value |
|---|---|---|---|
| P1 paired early/late quote (X1) | T | legs with w0,w1 ≤ 0.05; admit early `m0 ∈ [0.85,0.98)`, score `y−m0` and `y−m1`; Brier at m0 and m1; `late_drop` = early admits with `m1<0.85`; `late_add` = late admits with `m0<0.85` | NBA n 5,496, Brier 0.0823 / 0.0822 |
| P2 moved legs and first-quote lead (X1b) | T | `|m1−m0| ≥ 0.02`, split up/down; buckets on `(tip−t0)/3600` | NBA moved2 n 1,000, b0 0.1098, b1 0.1086 |
| P3 placed lead buckets (X2) | L | unique, pregame, ask 0.85–0.98, `cse` vs ask by `lead_h` bucket {0–0.5, 0.5–1.5, 1.5–3, 3–6, 6+} | NBA 0.5–1.5 h n 589, +3.0 (1.2) |
| P4 NBA class × lead, half × lead | L | `cls` from market regex (`PROT` → prot_yes) | prop_no 0.5–1.5 h +3.5 (1.5), 3–6 h −1.1 (1.6) |
| P5 placed vs tracker m0/m1 by lead (X3) | T + L (`jq -s`, two files) | map tracker legs by `l`, join placed non-PROT legs on `ticker+":"+side` | NBA 0.5–1.5 h n 377: vs ask +2.9, vs m0 +3.9 |
| P6 within date and within game (X3b) | L | `wd(group_by(.d))`, `wd(group_by(.g))`; late = 0.5–1.5 h, early = 3–6 h | within date k 7, +7.1; within game k 19, +4.4 (3.1) |
| P7 within ticket (X4) | L | late = `lead_h<1.5`, early = `lead_h≥3`; `wd(group_by(.combo))` per sport, half and class | NBA k 25, +5.9 (2.4), 20 positive |
| P8 tip hour | L | tip = `(placed[0:19]+"Z")|fromdateiso8601 + lead_h*3600` → local hour (the offset is ignored on purpose, so this is PT wall-clock) | four buckets, +0.9 / +2.5 / −0.5 / −0.5 |
| P9 band × sport × half (X5) | T | `m1 ∈ [0.85,0.98)`, w1 ≤ 0.05, bands 85–88, 88–91, 91–94, 94–98 | NBA 85–88 n 1,772, +1.3 (0.8) |
| P10 placer selection within game (X6) | L + T | placed key set from L, tracker legs flagged `p`; within-game placed − unplaced residual vs m1 | NBA +1.1 (1.1); NHL +0.5 (3.4); NCAAB −3.3 (2.7) |
| P11 capacity and spread drag (X7) | T | safest rung (max m1) per player per date (NCAAB: per game × market); `maxx = exp(Σ −ln a1)`; half-spread `a1−m1` | NBA median 74x; 8 of 18 dates ≥ 100x |
| P12 NBA + NHL reach under C3 (X7b) | T | NHL top-1 (lower bound) and top-2 (upper bound for one per team) per game | NHL ×1 median (top-1), ×2 (top-2) |
| P13 minutes shocks by lead (X8) | L | NBA non-PROT props; shock = DNP or `minutes < 0.7·l5_min`; bump = `minutes > 1.2·l5_min` | long n 396, shock 22, miss 11.2% |

The exact one-line bodies are in this session's tool transcript. They are reproduced in abbreviated form above because the runner cannot run `jq -f`. Each check value lets a re-run confirm the same filter.

A note on P11: the Dec 26 NBA capacity here is 197x, while CLA-724 found 303x. The two filters differ: this pass uses mid 0.85–0.98 with ask < 0.98 and takes the safest rung by mid, and CLA-724 used ask 85–97c.
