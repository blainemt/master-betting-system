# CLA-586 scripts: follow-through on CLA-555 (cross-sport "Current gaps")

All passes ran inline with `jq` on Dec 28, 2026, about 3:53 to 4:25 AM PT. `python3` needed approval in this runner, so this folder has no Python. No SQLite database was opened and no result dated Dec 27 or later was read. Every input row is dated Dec 26, 2026 or earlier.

`P` below is `/workspace/master-betting/research/claude_architect/reports`. Paste each program on one line inside single quotes. `jq -f` is refused in this runner, so the `.jq` file bodies must be pasted inline.

## Inputs (read-only sibling extracts)

| File | Use |
|---|---|
| `P/CLA-264_scripts/panel_cls.jsonl` | Tracker legs for NBA, NCAAB and NHL, Dec 3–26: ask `a`, bid `b`, `mid`, quote class `qc`, tracker calibrated probability `c`, result `y` |
| `P/CLA-068_scripts/prod.jsonl` | Production NHL v3 points pmf `pp` per player-game (50 slates to Dec 26), with `asof` data date and generation time `gen` |
| `P/CLA-053_scripts/fc_rows.jsonl` | Production NBA forecast mean and SD per stat, per player, per fetch `f` |
| `P/CLA-453_scripts/legs453.jsonl` | Placed ticket-legs with placement bid/ask (used for NFL, NHL, NBA unique legs) |

## Shared helpers

The same as `P/CLA-555_scripts/README.md`: `r4`, `cs(f)` (game-clustered mean of hit minus anchor), `bd(f)` (game-clustered Brier difference, anchor minus mid), `j10(f)`.

## Extracts built here

| File | Rows | How |
|---|---|---|
| `nhl_prod_join.jsonl` | 2,429 (all NHL tracker legs, all matched, 7 duplicate-key rows flagged `dup`) | `cat prod.jsonl panel_cls.jsonl \| jq -n -c` reduce. Key = date + first initial + surname (letters only). The Kalshi player code has its team prefix (3 or 2 letters, checked against the game string) removed. Only prod rows with `asof < d` are used. `pno = sum(pp[0:k])` for rung k; `pr` = side probability |
| `nba_raw_fc_join.jsonl` / `nba_raw_fc_join_sp.jsonl` | 15,313 NBA tracker legs, 11,119 with a raw probability | `cat fc_rows.jsonl panel_cls.jsonl \| jq -n -c` reduce. Key = date + team + first initial + surname, with team aliases both ways (GS/GSW, NO/NOP, NY/NYK, SA/SAS, UTAH/UTA, WSH/WAS, PHO/PHX, BRK/BKN). Latest fetch with `f < d + "T17:00:00Z"` (9 AM PT on game day). P(stat ≥ k) = 1 − Φ((k − 0.5 − mean)/sd), with Abramowitz–Stegun Φ. The `_sp` copy adds `sp: "nba"` for the stage |

## Passes

| Pass | Output | What |
|---|---|---|
| P1 | `p1_stage_compliance_replay.json` | NBA and NHL tight, in-band legs with mid ≥ 0.85 (the v1 `kalshi_leg_ok` universe), split into unprotected YES prop / BP-87-blocked NBA NO / allowed NO. `cs(.mid)`, vs ask, periods A (≤ Dec 16) and B, Dec 26 only |
| P2 | `p2_s555_decomposition.json` | S555-1 (`c − mid ≥ 0.03`) and S555-2 (NBA `c ≥ 0.9`, mid < 0.9) split by tight vs wide quote; overlap; matched 85–90¢ tight band |
| — | printed only | `c − a` and `c − mid` quantiles by sport × quote class (report §2.1) |
| P4 | `p4_nhl_prod_model_vs_mid.json` | NHL NO legs, in-band, mid ≥ 0.8: raw production `pr` vs mid (Brier, calibration, pr ≥ 0.9 by period, j10, disagreement bands, rungs) |
| P5 | `p5_nhl_wf_blend.json` | Expanding-window walk-forward from the 6th date: blend `mid + w(pr − mid)`; intercept only `mid + b0` (b0 shrunk by n + 200); blend plus intercept |
| P6 | `p6_nhl_within_date_contrast.json` | Within (date × rung) contrast of `pr − mid ≥ 0.03` vs other tight NO legs, weight n1·n0/(n1 + n0), date jackknife |
| P7 | `p7_nba_raw_model_vs_mid.json` | NBA in-band, mid ≥ 0.8: raw `pr` vs mid by side, series, pr ≥ 0.9 by period, disagreement bands |
| P8 | `p8_nba_wf_blend.json` | NBA walk-forward blend, pooled weight and per series × side weight |
| P9 | `p9_placed_unique_legs_by_sport.json` | Placed legs (unique ticker + side, dates ≤ Dec 26, ticker date token not Dec 27+) by sport × `*PROT` YES × tight × mid ≥ 0.85 |
| Stage v2 | `stage_gap_xsport_v2.jq`, `shadow_gap_xsport_v2_dec03_26_graded.jsonl` | `cat nba_raw_fc_join_sp.jsonl nhl_prod_join.jsonl \| jq -c '<stage body>'` |
| P10 | `p10_stage_v2_summary.json` | Stage v2 counts, blocks, `kalshi_leg_ok` hit vs mid, Dec 26 and S586-1 cells |

### P5 walk-forward program (NHL)

```
jq -s -c 'def cl: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end); def bd(f): <as helpers>; map(select(.dup != true and .pr != null and .mid != null and .mid >= 0.8 and .a != null and .a < 0.99 and .qc != "OUT_OF_BAND" and .qc != "NO_BID" and .sd == "no")) | . as $A | ($A|map(.d)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $dd | ($A|map(select(.d < $dd))) as $tr | ((($tr|map((.y - .mid)*(.pr - .mid))|add) / (($tr|map((.pr - .mid)*(.pr - .mid))|add) + 0.5)) | if . < 0 then 0 elif . > 1 then 1 else . end) as $w | (($tr|map(.y - .mid)|add) / (($tr|length) + 200)) as $b0 | ($tr|map(. + {e:(.y - .mid - $b0)})) as $tr2 | ((($tr2|map(.e*(.pr - .mid))|add) / (($tr2|map((.pr - .mid)*(.pr - .mid))|add) + 0.5)) | if . < 0 then 0 elif . > 1 then 1 else . end) as $w2 | $A[] | select(.d == $dd) | . + {w:$w, b0:$b0, w2:$w2, pb:((.mid + $w*(.pr - .mid))|cl), pi:((.mid + $b0)|cl), pbi:((.mid + $b0 + $w2*(.pr - .mid))|cl)}] | {blend:bd(.pb), intercept_only:bd(.pi), blend_plus_intercept:bd(.pbi), raw_pr:bd(.pr), cal_c:bd(.c), ask:bd(.a)}' P/CLA-586_scripts/nhl_prod_join.jsonl
```

P8 is the same with no side filter and an extra per-`se + sd` weight map.

## Golden values

- NHL join: 2,429 of 2,429 legs matched. P4 all: n 1,511, `pr` vs mid ΔBrier −0.00015 (z −0.19).
- P5 NHL blend: n 990, 10 dates, w 0.21 → 0.47, ΔBrier −0.00040 (z −1.33).
- P7 NBA: 6,791 legs, `pr` vs mid +0.00224 (z 3.72), hit − pr +3.21 pp (z 7.6).
- P8 NBA blend: n 5,336, 9 dates, w 0.17 → 0.22, ΔBrier −0.00017 (z −1.10).
- Stage v2: NBA 2,252 `kalshi_leg_ok` of 15,313 (Dec 26: 145, against 432 under v1); NHL 1,085 (Dec 26: 134).
