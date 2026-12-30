# CLA-839 scripts: failure-mode and post-mortem review of CLA-792 (pass 3)

Every number in `../cla-839_failure_mode_and_post_mortem_review_follow_through_on_report.md` comes from inline `jq` 1.7 run on 2026-12-30 between 01:00 and 01:40 AM PT, with absolute paths. No database was opened. Rows are kept only if `date < 2026-12-27` **and** the ticker date token is `26DEC01`–`26DEC26`, so the Dec 27+ holdout stays sealed. `legs_all.jsonl` now holds Dec 27–28 rows. They are dropped by the filter and none of their results were read. `cla839_shadow.py` is an **unexecuted** prototype; its `--selftest` was desk-checked, not run.

Paths below are relative to `/workspace/master-betting/research/`.

## Inputs (reused)

| File | Role |
|---|---|
| `loss_autopsy/legs_all.jsonl` | Placed Kalshi ticket-legs with ticket fields and pre-game context (`l10_side_rate`, `n_prior`, `l5_min`, `season_min`; history strictly before the game, `build_legs.py:239`) and post-game attribution fields (`minutes`, `margin`, `game_margin_abs`, `actual`) |
| `claude_architect/reports/CLA-792_scripts/P4_placed.jsonl` | Last pre-tip tracker mid `m` and width `w` per placed leg (PROT stripped for the join) |
| `loss_autopsy/dabble_audit.json` | Dabble slip grades |

## Outputs

| File | Rows | What |
|---|---:|---|
| `b839.jsonl` | 10,158 | Graded placed legs Dec 1–26 (identical count to CLA-792 P4) + mid + context fields + `c2` class |
| `f839b.jsonl` | 10,158 | `b839` + boolean flag object `f` (definitions below) |
| `f839.jsonl`, `j839.jsonl`, `la839.jsonl` | — | Left by an earlier CLA-839 attempt that stopped before writing a report. They were not used. |
| `cla839_shadow.py` | — | S839-A/B/C/D prototype (unexecuted) |

## Stage 1: base table

```
cat CLA-792_scripts/P4_placed.jsonl loss_autopsy/legs_all.jsonl | jq -n -c 'def c2: if (.mk | test("PROT")) then (if .side == "yes" then "PROT_YES" else "PROT_NO" end) elif (.mk | test("TOTAL|SPREAD|GAME|ML")) then "GAMELINE_" + (.side | ascii_upcase) elif .side == "no" then "PLAYER_NO" else "PLAYER_YES_UNPROT" end; reduce inputs as $r ({M: {}, L: []}; if ($r | has("market")) then .L += [$r] else .M[$r.combo + "|" + $r.ticker + "|" + $r.side] = {m: $r.m, w: $r.w} end) | .M as $M | .L[] | select(.ticker != null and (.result == "hit" or .result == "miss") and .date < "2026-12-27") | ([.ticker | capture("-(?<t>[0-9]{2}[A-Z]{3}[0-9]{2})")] | first | .t) as $tk | select($tk != null and ($tk | test("^26DEC")) and (($tk[5:7] | tonumber) < 27)) | ($M[.combo + "|" + .ticker + "|" + .side]) as $mm | {combo, tag, date, sport, ticker, side, mk: (.market // ""), player, ask, m: ($mm.m // null), w: ($mm.w // null), y: (if .result == "hit" then 1 else 0 end), lead_h, tnl: .ticket_n_legs, tw: .ticket_won, tmiss: .ticket_n_missed, pnl: .ticket_pnl, placed, reuse: .ticket_reuse, cp: .cal_p, mp: .model_p, stat, thr, l10s: .l10_side_rate, l10r: .l10_reach, l10m: .l10_mean, np: .n_prior, l5: .l5_min, smin: .season_min, mins: .minutes, dnp, gm: .game_margin_abs, mg: .margin, act: .actual} | . + {c2: c2}' > claude_architect/reports/CLA-839_scripts/b839.jsonl
```

(`--slurpfile` is refused in the runner, hence the stream join.)

## Stage 2: flags

```
jq -c 'def fl: {ncaab: (.sport=="cbb"), unp: (.c2=="PLAYER_YES_UNPROT"), p96: (.c2=="PROT_YES" and .ask != null and .ask < 0.96), amf: (.ask != null and .ask >= 0.90 and .m != null and .m < 0.90), m90: (.m != null and .m < 0.90), nflp: (.sport=="nfl" and .c2=="PROT_YES"), nomid: (.m == null), l10lo: (.l10s != null and (.np // 0) >= 5 and .l10s < 0.7), mindrop: (.l5 != null and .smin != null and .smin > 0 and (.l5 / .smin) < 0.85), live: (.lead_h != null and .lead_h < 0), sub80: (.ask != null and .ask < 0.80)}; . + {f: fl}' b839.jsonl > f839b.jsonl
```

## Stage 3: analysis passes (all read `f839b.jsonl` with `jq -s -c`)

| Pass | Report § | Core expression |
|---|---|---|
| P1 leg confusion by flag | §2.1 | for each key `k` of `.f`: `nF`, `hit` of flagged/unflagged, share of all misses |
| P2 ticket drop/swap counterfactual | §3 | `group_by(.combo)`; F = flagged legs, K = kept; `dropClean = M>0 and KM==0 and nK>=2`; `Eswap = Σ_{KM==0} 0.918^{nF}`; `mK = Π_{K} 1/ask` |
| P3 rule groups | §2.2–2.4 | `grp = BLOCK_STANDING (unp or p96) / BLOCK_FLOOR (ask<0.90) / AMF_INCR / PASS`, NCAAB removed; unique legs = first row per `ticker+side` (`+grp` where stated) |
| P4 game-clustered z | §2 | `cz`: Σ(y−ask) per game (`ticker | split("-")[1]`), z = Σ / sqrt(G/(G−1) · Σ(g−mean)²) |
| P5 miss modes | §4 | `DNP` (mins 0 or dnp) > `MIN_COLLAPSE` (mins/l5 < 0.75; `BLOWOUT_MIN` if game margin ≥ 20) > `NEAR_1` (margin −1) > `CLEAR`; legs with `mins` only |
| P6 l10 buckets | §5 | `l10s` buckets 1.0/.9/.8/.7/<.7 within mid ≥ .90, mid < .90, no mid (n_prior ≥ 5) |
| P7 reuse | §3.3 | `group_by(.ticker+.side)`, tickets per unique leg; top missed legs by tickets |
| P8 coverage | §6 | per date share of non-null `m`, `l10s`, `mins`, `lead_h`, `gm` |
| P9 Dabble | §7 | `dabble_audit.json .slips`, status graded, 16 legs, not superseded, `date < 2026-12-27`, by `placement` |

## Golden values

| Check | Value |
|---|---|
| b839 rows; NBA PROT YES ask ≥ .90 mid ≥ .90 / < .90 | 10,158; 571 at 90.4% / 417 at 82.5% (equals CLA-792) |
| Total graded misses | 1,457 on 267 combos |
| PASS pool (no NCAAB/unprotected YES/PROT < 96¢/mid-fail, ask ≥ .90) | 2,343 slots 94.1% vs ask 93.5%; 1,205 unique 94.4%; z_cl +1.40 over 139 games |
| PROT YES ask ≥ .96, unique legs | 85 of 85 hit, 30 games, 4 dates |
| PROT YES < 96¢, unique | z_cl −2.65 over 39 games |
| Mid gate increment beyond standing rules (AMF_INCR) | 348 slots 90.5% vs ask 91.3%; 216 unique 89.4% vs 91.1% |
| RSF drop counterfactual | 7,467 of 10,158 slots flagged, holding 1,285 of 1,457 misses; dropClean 65 tickets, 2 of them with a kept multiplier ≥ 5× |
| RSF dollars (261 lost tickets, $607.25 stake) | 65 rescued, $181.80 stake, $442.79 gross posted; Dec 26 alone $317.32 |
| RS0 rescues at kept multiplier ≥ 5× | 11 of 34 (max 46.71×, D25A_500) |
