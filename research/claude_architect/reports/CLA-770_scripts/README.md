# CLA-770 scripts — live/sharp integration of the CLA-733 compliant ticket and Dabble 16 (pass 2)

Claude Architect worker 6, Dec 28, 2026 PT. Read-only `jq` over earlier extracts; no SQLite, no network, no orders or RFQs, no production edits. Graded outcomes Dec 1–26 only. `python3` needs approval in this runner, so `cla770_live_layer.py` is **not executed** (`python3 -I cla770_live_layer.py --selftest` → expect `PASS`).

`R` = `/workspace/master-betting/research/claude_architect/reports`. All programs ran inline as `jq -s -c '<prog>' files > out` (absolute paths, no `cd`).

## Inputs

| Short | Path |
|---|---|
| A1 | `R/CLA-696_scripts/a1_legs.jsonl` (9,761 graded ticket-legs with CLA-696 gate action/class) |
| L765 | `R/CLA-765_scripts/l765.jsonl` (10,953 placed legs with placer quote, tracker steam, news, placement epoch) |
| HZ | `R/CLA-648_scripts/hz648.jsonl` (81,641 F/E/L quote-horizon rows, graded) |
| TIPS | `R/CLA-641_scripts/tips.jsonl` |
| FILLS, TLL | `R/CLA-641_scripts/fills_rows.jsonl`, `R/CLA-641_scripts/tl_lead.jsonl` |

Join A1 × L765: key `(A1.tk|split("-")[1]) + "|" + A1.m` = `L765.ticket + "|" + L765.tk` (9,235 of 9,761; all 335 v3-kept legs).
v3-kept = `act=="ANCHOR_OK" or act=="BOOSTER_OK" or (act=="CORE_OK" and (cls|startswith("game")))`.

## Outputs

| File | What | Check values |
|---|---|---|
| `q1_kept_live_coverage.json` | Unique v3-kept legs by placer quote class, lead bucket; anchors by teammate news; in-play blocked legs by class and first-20-min split | Anchors WIDE_5_7C 27, hit 100 vs ask 97.3; boosters TIGHT 67, 86.6 vs 87.3; lead 0–20 25 legs 88.0 vs 91.5 |
| `q2_unit_repick_build_vs_place.json` | Paired units: build pick (max mid at E or F) vs placement pick (max mid at L); build pick by drift | E: 178 differ, 97.2 vs 94.9, z −1.15; F: 140, 94.3 vs 89.3, z −1.30 |
| `q2b_repick_cause.json` | Same units by cause (B fell / P rose / both / tick) | both: E 22 units B 100 P 86.4; F 27 units B 100 P 77.8 |
| `q7_sticky_pick_halves.json` | Q2 by H1 (< Dec 17) / H2 with Brier | E-H1 z −1.89, E-H2 +0.45, F-H1 −0.83, F-H2 −1.00 |
| `q3_top_band_freshness.json` | NBA 97c+ last-quote legs by movement (≥ 1c from E/F), last-quote age (ld > 60), width, side; NBA 93–97 and NHL 93+ controls | 164 legs, 95.1 vs 97.4; stale 44 legs 93.2; 1c width 38 legs 92.1 |
| `q4_dabble16_build_time.json` | Dabble 16 replay, 7 variants (mode L/B, width cap, game gate, quote-age cap) | L w≤4 no gate reproduces CLA-733: 12 full, 15.08 vs 15.41, 3 vs 6.70; B 2:30 PM w≤4: 11 full, 15.36 vs 15.38, z −0.09 |
| `q5_markup_timing.json` | OLS ln(P/A) on [1, ln n, ln maxg, ln(1+first-lead h), lead spread h], 127 pregame fills, date-clustered SE | timing t 0.75 / −1.22 |
| `q6_one_miss_live_context.json` | The 18 one-miss losing legs with placer quote, steam, news, live flags | 0 in play, 0 news in flight, steam 0 to −2c where present |
| `multiple_testing_ledger.jsonl` | 89 looks, 0 promoted | |
| `cla770_live_layer.py` | Unexecuted port: `live_leg_check`, `sticky_pick`, `dabble_build`, `--selftest` | 9 assertions |

## Key program bodies

Shared helpers (pasted inline in each program):

```
def ok: .a>=0.90 and .a<1 and .b>=0.30 and .w<=4 and .mid>0 and .mid<=.a;
def un: (.l|split(":")[0]|split("-")) as $p | (if (.se|test("SPREAD|TOTAL|GAME")) then .g+"|GL" else .g+"|"+$p[2] end);
def zc(f): (map(f)|add) as $s | (group_by(.g)|map((map(f)|add) as $u | $u*$u)|add|sqrt) as $se | (if $se>0 then ($s/$se*100|round/100) else null end);
```

Q2 (per build horizon `$h` in E, F): per leg `{L,E,F}` rows from `group_by(.l)`; candidates = legs with both `.L` and `.[$h]` passing `ok`; `group_by(.u)|map(select(length>=2))|map({B:max_by(.[$h].mid), P:max_by(.L.mid)})|map(select(.B.l != .P.l))`; z = `zc(.P.y - .B.y)`.

Q4 Dabble (input `cat TIPS HZ | jq -n -c`): tips → epoch of local wall time (`.tip[0:19]+"Z"|fromdateiso8601`); build `$B` = `($d+"T14:30:00Z"|fromdateiso8601)`; legs grouped **per date** (`$XD[$d]`); game gate `tip >= $B+1800`; as-of row = `rows|map(select((tip - .ld*60) <= $B))|min_by(.ld)`; then `group_by(.u)|map(max_by(.q.mid))|group_by(.g)|map(sort_by(-.q.mid)|.[0:2])|add|sort_by(-.q.mid)|.[0:16]`; full slips only.
**Trap hit and fixed:** the first version omitted the per-date filter, so every date reused the month-wide top 16 (304/304 hits). Always check that the L/no-gate variant reproduces CLA-733 before reading new variants.

Q5: Gauss-Jordan inverse of X'X in jq, cluster meat Σ_g (X_g'e_g)(X_g'e_g)', SE scaled by G/(G−1). Pregame = `live==0` and every leg lead ≥ 0 (null leads excluded).
