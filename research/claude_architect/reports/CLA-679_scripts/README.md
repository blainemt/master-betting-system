# CLA-679 scripts: programs, inputs, outputs, check values

Session 2026-12-28, started 07:02 AM PT, Claude Architect parallel worker 3. `python3 -c` needed approval and was not run, so **every number came from the inline jq below**. The Python port (`cla679_rfq_live_gate_v2.py`) and its tests are **unexecuted**. No SQLite database or `-wal`/`-shm` file was opened. Placement records were read for placement-time fields only (asks, bids, start, phase, sharp, fill, fee); no settlement field was read, so Dec 27+ results stay sealed.

Abbreviations: `R = /workspace/master-betting/research/claude_architect/reports`, `S = $R/CLA-679_scripts`. The commands were run with absolute paths; they are shortened here only for reading.

## Files

| File | Rows | What |
|---|---:|---|
| `v1_ticket_cov.json` | 1 array, 68 entries (one has a null tag) | Per-ticket counts: no bid, no start, 5c+ wide, *PROT, *PROT YES < 96c, player NO (regex), median minutes to start |
| `d28_legs.jsonl` | 597 | D28_OPEN (490) and D28_CONV (107) ticket-legs: placement fields plus recorded and corrected (`st_true` from D28_OPEN's Odds API start, same game_key) minutes to start |
| `d28_ticket_pi.json` | 1 array, 10 tickets | Π ask, Π anchor, hidden spread per leg, wide share |
| `q_w.jsonl` | 132,023 | Tracker quote rows (CLA-182 q.jsonl) at ask 85–99c before tip: sport, width, horizon h, PT hour |
| `hz679.jsonl` | 39,713 | CLA-648 hz648 rows at mid 85–99c joined to the tracker tip, with PT hour of the quote |
| `v2_ticket_inputs.jsonl` | 1 array, 67 tickets | v2 replay inputs from the CLA-639 replay |
| `v2_replay_67.json` | 1 array, 67 tickets | Layered v2 verdicts (build vs live) |
| `desk_check_cla639.md` | — | Desk-check of the CLA-639 port (26 issues), written by a helper agent |
| `cla679_rfq_live_gate_v2.py`, `test_cla679_rfq_live_gate_v2.py`, `PORT_NOTES.md` | — | Unexecuted v2 port, tests and notes |

## 1. Per-ticket coverage → `v1_ticket_cov.json`

```
jq -s -c 'group_by(.tag) | map({tag: .[0].tag, n: length, nobid: (map(select(.bid == null))|length), nostart: (map(select(.min_to_start == null))|length), wide: (map(select(.spread != null and .spread > 0.0449))|length), prot: (map(select(.t|test("PROT")))|length), prot_lt96: (map(select((.t|test("PROT")) and .side=="yes" and .ask < 0.955))|length), pno: (map(select(.side=="no" and (.t|test("PTS|REB|AST|3PT|SOG|YDS|GOAL|HIT|KS|TB|BLK|STL|PRA")) ))|length), mts_med: (map(.min_to_start|select(.!=null))|sort|if length>0 then .[length/2|floor] else null end)})' $R/CLA-639_scripts/rfq_input_age_d26_28.jsonl > $S/v1_ticket_cov.json
```

Note: `prot_lt96` uses `< 0.955`, so a 0.955 ask counts as 96c here. The v2 port uses `ask >= 0.96 - EPS`.

## 2. Stake-weighted EV per day (CLA-639 check)

```
cat $R/CLA-639_scripts/mid_eff_d26_28.jsonl | jq -s -c 'group_by(.day) | map({day: .[0].day, n: length, stake: (map(.stake)|add), sw_ev_mid: ((map(.stake*.ev_per_dollar_mid)|add) / (map(.stake)|add)), sw_ev_ask: ((map(.stake*.ev_per_dollar_ask)|add) / (map(.stake)|add)), n_hidden1: (map(select(.spread_hidden == 1.0))|length), med_fop: (map(.fill_over_posted)|sort|.[length/2|floor])})'
```

Check values:

| Day | n | Stake | EV at mid | EV at ask | Tickets with spread_hidden = 1 |
|---|---:|---:|---:|---:|---:|
| Dec 26 | 34 | $169.88 | 0.562 | 0.711 | 9 |
| Dec 27 | 28 | $80.88 | 0.238 | 0.599 | 0 |
| Dec 28 (D28_OPEN) | 5 | $24.76 | 0.0617 | 0.697 | 0 |

## 3. EV only on tickets with every bid recorded

The first try failed with "Cannot use null (null) as object key" because one coverage row has a null tag. This is the version that ran:

```
cat $S/v1_ticket_cov.json $R/CLA-639_scripts/mid_eff_d26_28.jsonl | jq -n -c '[inputs] as $A | (reduce ($A[0][]) as $r ({}; if $r.tag == null then . else .[$r.tag] = $r end)) as $C | {nulltags: ($A[0]|map(select(.tag==null))|length), rows: ($A[1:] | map(. + {nobid: ($C[.tag // "x"].nobid), wide2: ($C[.tag // "x"].wide), mts: ($C[.tag // "x"].mts_med)}) | map(select(.nobid == 0)) | group_by(.day) | map({day: .[0].day, n: length, stake: (map(.stake)|add), sw_ev_mid: ((map(.stake*.ev_per_dollar_mid)|add) / (map(.stake)|add)), sw_ev_ask: ((map(.stake*.ev_per_dollar_ask)|add) / (map(.stake)|add)), legs: (map(.n)|add), wide: (map(.wide2)|add), mts_med: (map(.mts)|map(select(.!=null))|sort|if length>0 then .[length/2|floor] else null end)}))}'
```

Check values: nulltags 1.

| Day | n | EV at mid | EV at ask | Legs | Wide | Median minutes to start |
|---|---:|---:|---:|---:|---:|---:|
| Dec 26 | 25 | 0.583 | 0.787 | 701 | 46 | 1081.2 (only D26LATE_BIG_PROT_5 has starts) |
| Dec 27 | 28 | 0.238 | 0.599 | 2,085 | 205 | 155.1 |
| Dec 28 | 5 | 0.0617 | 0.697 | 490 | 316 | 757.7 |

## 4. Per-ticket composition table (horizon, width, sport mix)

The first form used `\(..)` string interpolation and was refused as "multiple operations". This array form ran:

```
jq -s -c 'map(select(.tag != null)) | group_by(.tag) | map([.[0].tag, length, (map(select(.bid==null))|length), ((map(select(.spread != null and .spread > 0.0449))|length)*100/length|round), (map(.min_to_start|select(.!=null))|min), (map(.min_to_start|select(.!=null))|max), (map(select(.t|test("PROT")))|length), (map(.t|split("-")[0]|.[0:6])|group_by(.)|map([.[0], length]))]) | .[]' $R/CLA-639_scripts/rfq_input_age_d26_28.jsonl
```

Columns: tag, n, no-bid, wide %, minimum minutes to start, maximum minutes to start, *PROT count, series prefixes.

Check values:
- Every Dec 26 ticket except D26LATE_BIG_PROT_5 has null minutes to start.
- D26EVE_PROT_*, D26_PROT_*, D26_ELYH3Y: every leg has no bid.
- D27 waves: minimum 4.7–81.3 min, wide 0–21%.
- D28_OPEN_*: 397.6–907.7 min, 64–66% wide.

## 5. Width at RFQ time by day × *PROT

```
jq -s -c 'map(select(.tag != null and .bid != null and .spread != null)) | map(. + {day: (if (.tag|startswith("D28")) then "D28" elif (.tag|startswith("D27")) then "D27" else "D26" end), fam: (.t|split("-")[0]|sub("PROT";"")), prot: (.t|test("PROT")), hs: ((.ask - (.ask - .spread/1)) )}) | group_by([.day, .prot]) | map({day: .[0].day, prot: .[0].prot, n: length, wide_pct: ((map(select(.spread > 0.0449))|length)*1000/length|round/10), mean_hs_over_ask: ((map((.spread/2)/.ask)|add)/length*10000|round/100), ask_ge96: (map(select(.ask > 0.955))|length)})' $R/CLA-639_scripts/rfq_input_age_d26_28.jsonl
```

| Day | Class | n | Wide % | Half-spread ÷ ask % | Ask ≥ 96c |
|---|---|---:|---:|---:|---:|
| D26 | STD | 629 | 1.6 | 0.98 | 0 |
| D26 | PROT | 72 | 50 | 6.1 | 5 |
| D27 | STD | 509 | 0 | 0.72 | 0 |
| D27 | PROT | 1,576 | 13 | 1.81 | 213 |
| D28 | STD | 116 | 0 | 1.24 | 65 |
| D28 | PROT | 374 | 84.5 | 3.07 | 90 |

## 6. Width by horizon band within waves

```
jq -s -c 'map(select(.tag != null and .bid != null and .spread != null and .min_to_start != null)) | map(. + {day: .tag[0:3], prot: (.t|test("PROT")), band: (if .min_to_start < 10 then "a<10" elif .min_to_start < 60 then "b10-60" elif .min_to_start < 180 then "c60-180" elif .min_to_start < 360 then "d180-360" elif .min_to_start < 720 then "e360-720" else "f720+" end)}) | group_by([.prot, .day, .band]) | map({k: [(if .[0].prot then "PROT" else "STD" end), .[0].day, .[0].band], n: length, wide_pct: ((map(select(.spread > 0.0449))|length)*1000/length|round/10), lnhs_pct: ((map(((.ask) / (.ask - .spread/2))|log)|add)/length*10000|round/100), uniq_t: (map(.t)|unique|length)})' $R/CLA-639_scripts/rfq_input_age_d26_28.jsonl
```

Check values:
- STD is 0% wide in every band, with ln hidden 0.54–1.47%.
- PROT D27: 10–60 min 21.9% wide (ln 2.00%); 60–180 min 9.5% (1.71%); 180–360 min 14.7% (1.95%).
- PROT D28 at 720+ min: 84.5% wide (3.12%, 85 unique).

## 7. Replay reason census (CLA-639 v1 replay)

```
jq -s -c 'map(select(.variant == "as_recorded")) | {n: length, reasons: (map(.reasons[] | gsub("[0-9.]+";"#")) | group_by(.) | map([.[0], length])), legreasons: (map(.leg_reason_counts | to_entries[]) | group_by(.key) | map([.[0].key, (map(.value)|add)]))}' $R/CLA-639_scripts/shadow_replay_d26_28.jsonl
```

Check values: n 67.

Ticket reasons:
- Legs BLOCK: 66
- Player swap needed: 34
- DOMINATED_RUNG: 5 reason strings
- EV at mid: 28
- STOP_ADDING_LEGS: 22
- In-play leg: 1
- Books too wide: 8 + 9 (the "-#%" variant)
- No re-read: 67
- Knee: 9
- Quote below target floor: 6
- Curve outlier: 4

Leg reasons:
- *PROT YES < 96c: 2,102
- YES without *PROT: 145
- Game started: 1
- No start time: 1,451
- Player NO: 596
- Spread ≥ 5c: 567
- Spread None: 762
- Starts within 10 min: 16

The desk-check found these counts are off: player NO is 614 once double-double tickers are counted, and the dominated rungs are 4 tickets, not 5.

## 8. D28 leg extract with corrected clocks → `d28_legs.jsonl`

```
cat /workspace/master-betting/data/real_bets/2026-12-28_D28_OPEN_*.json /workspace/master-betting/data/real_bets/2026-12-28_D28_CONV_*.json | jq -s -c '(map(select(.tag|startswith("D28_OPEN"))) | [.[].legs[]] | reduce .[] as $l ({}; .[$l.game_key] = $l.start_utc)) as $S | .[] | . as $T | (.ts_pt[0:19] + "Z" | fromdateiso8601 + 28800) as $pt | .legs[] | {tag: $T.tag, wave: $T.tag[0:8], tk: .ticker, side, sport, kind, leg_type, prot: (.protected == true or (.ticker|test("PROT"))), player: (.player != null and .player != ""), ask: .side_ask, bid: .side_bid, spread, phase, inj: .injury_status, ps: .prob_source, mp: .model_p, sharp: (has("sharp_p")), st_rec: .start_utc, st_true: $S[.game_key], mts_rec: (if .start_utc then ((.start_utc[0:19]+"Z"|fromdateiso8601) - $pt)/60 else null end), mts_true: (if $S[.game_key] then (($S[.game_key][0:19]+"Z"|fromdateiso8601) - $pt)/60 else null end)}' > $S/d28_legs.jsonl
```

The trusted start is D28_OPEN's `start_utc`. That is the Odds API commence: NYG@DET MNF is 01:15Z there, against 04:15Z in D28_CONV.

### Distinct game start times per wave (check)

```
cat .../2026-12-28_D28_CONV_*.json .../2026-12-28_D28_OPEN_*.json | jq -s -c '[.[] | .tag[0:8] as $w | .legs[] | {w: $w, g: .game_key, sport, st: .start_utc}] | group_by([.w, .g, .st]) | map([.[0].w, .[0].sport, .[0].g, .[0].st, length])'
```

Check values: CONV CLEBOS 04:00Z vs OPEN 01:10Z; CONV NYGDET 04:15Z vs OPEN 01:15Z; CONV NHL 03:00Z vs OPEN 00:10Z. OPEN also has VGKMIN at 19:10Z, which CONV does not use.

## 9. D28 wave composition

```
jq -s -c 'group_by(.wave) | map({wave: .[0].wave, n: length, uniq: (map(.tk+.side)|unique|length), prot: (map(select(.prot))|length), player_no: (map(select(.player and .side=="no"))|length), yes_prop_noprot: (map(select(.player and .side=="yes" and (.prot|not)))|length), prot_lt96: (map(select(.prot and .side=="yes" and .ask < 0.955))|length), nobid: (map(select(.bid==null))|length), wide: (map(select(.spread != null and .spread > 0.0449))|length), sharp_key: (map(select(.sharp))|length), shift_h: (map(select(.mts_true != null and .mts_rec != null) | ((.mts_rec - .mts_true)/60*100|round/100)) | unique), mts_true_min: (map(.mts_true|select(.!=null))|min|round), mts_true_max: (map(.mts_true|select(.!=null))|max|round), phase: (map(.phase)|group_by(.)|map([.[0], length])), inj: (map(.inj)|group_by(.)|map([.[0], length])), sports: (map(.sport)|group_by(.)|map([.[0], length]))})' $S/d28_legs.jsonl
```

| | D28_CONV | D28_OPEN |
|---|---|---|
| Legs (unique) | 107 (47) | 490 (112) |
| *PROT | 84, all under 96c | 374, 284 under 96c |
| Player NO / YES without *PROT | 0 / 0 | 0 / 0 |
| No bid | 0 | 0 |
| Wide | 14 | 316 |
| Legs with a sharp key | 23 | 116 |
| Clock shift (h) | 2.83 and 3.0 | 0 |
| True minutes to start | 566–776 | 397–908 |
| Phase | all pregame | all pregame |
| Injury | null 23 / Active 11 / Not listed 73 | null 116 / Active 5 / Not listed 369 |
| Sports | NBA 77, NFL 11, NHL 19 | NBA 419, NFL 20, NHL 51 |

### Ticket-level CONV placement summary

```
cat .../2026-12-28_D28_CONV_*.json | jq -c '{tag, ts: .ts_pt, posted: .posted_mult, fill: .fill_multiple, stake, fee, n: .n_legs, prot: .prot_legs, target: .target_multiple, pp: .protected_picks, audit: .prebet_audit_verdict} '
```

All five were placed 06:43:45–06:43:48 PT, all with `protected_picks` true and audit BLOCK.

| Ticket | Posted | Fill | Legs (*PROT) |
|---|---:|---:|---|
| 1000X | 1351.7x | 769.23x | 27 (27) |
| 100X | 169.35x | 108.7x | 18 (11) |
| 250X | 374.13x | 175.44x | 20 (11) |
| 500X | 658.95x | 454.55x | 26 (26) |
| 50X | 71.71x | 62.5x | 16 (9) |

## 10. Π ask and Π anchor per D28 ticket → `d28_ticket_pi.json`

```
jq -s -c 'map(select(.ask != null)) | map(. + {anc: (if (.bid != null and .bid >= 0.30) then ((.ask + .bid)/2) else .ask end)}) | group_by(.tag) | map({tag: .[0].tag, n: length, prot: (map(select(.prot))|length), pi_ask: (map(.ask|log)|add|exp), pi_anc: (map(.anc|log)|add|exp), hs_leg_pct: ((map((.ask/.anc)|log)|add)/length*10000|round/100), wide_pct: ((map(select(.spread > 0.0449))|length)*100/length|round)})' $S/d28_legs.jsonl > $S/d28_ticket_pi.json
```

## 11. *PROT width by true horizon, OPEN vs CONV

```
jq -s -c 'map(select(.prot and .spread != null)) | map(. + {band: (if .mts_true < 480 then "a<8h" elif .mts_true < 600 then "b8-10h" elif .mts_true < 720 then "c10-12h" else "d12h+" end)}) | group_by([.wave, .band]) | map({k: [.[0].wave, .[0].band], n: length, uniq: (map(.tk)|unique|length), wide_pct: ((map(select(.spread > 0.0449))|length)*1000/length|round/10), w_med: (map(.spread)|sort|.[length/2|floor]*100|round), hs_pct: ((map((.ask/((.ask+.bid)/2))|log)|add)/length*10000|round/100), ask_med: (map(.ask)|sort|.[length/2|floor])})' $S/d28_legs.jsonl
```

| Wave, band | n (unique) | Wide % | Median width | Hidden % | Median ask |
|---|---:|---:|---:|---:|---:|
| CONV 8–10h | 32 (10) | 15.6 | 4c | 2.50 | 0.78 |
| CONV 10–12h | 41 (19) | 22 | 4c | 2.26 | 0.78 |
| CONV 12h+ | 11 (4) | 0 | 2c | 1.84 | 0.66 |
| OPEN 12h+ | 374 (85) | 84.5 | 6c | 3.12 | 0.94 |

## 12. D28 EV table (ask vs mid vs fees)

```
cat $S/d28_ticket_pi.json .../2026-12-28_D28_OPEN_*.json .../2026-12-28_D28_CONV_*.json | jq -n -c '[inputs] | (map(select(type=="object" and has("fill_multiple"))) | reduce .[] as $t ({}; .[$t.tag] = $t)) as $F | map(select(type=="array"))[0] | map(. as $p | $F[$p.tag] as $f | {tag, n, prot, posted: $f.posted_mult, inv_pi_ask: (1/$p.pi_ask*10|round/10), fill: $f.fill_multiple, stake: $f.stake, fee: $f.fee, fop: ($f.fill_multiple/$f.posted_mult*1000|round/1000), ev_ask: ($f.fill_multiple*$p.pi_ask*1000|round/1000), ev_mid: ($f.fill_multiple*$p.pi_anc*1000|round/1000), ev_mid_net: (($f.fill_multiple*$p.pi_anc*$f.stake - $f.fee)/$f.stake*1000|round/1000), hs_leg_pct, wide_pct})'
```

**FLAG: the `ev_mid_net` column uses the wrong fee formula.** It computes `(fill × Π anchor × stake − fee) / stake`. The record's stake is all-in: `stake = taker_fill_cost + fee`, and `fill_multiple = contracts / taker_fill_cost` (D28_CONV_100X: 505.05 / 4.646 = 108.70). The correct formula is:

**EV per $1 all-in = fill_multiple × Π anchor × (1 − fee / stake).**

For example, CONV_100X is 0.479 × (1 − 0.3223/4.9688) = 0.448, not 0.414. Recompute before quoting net values. The `ev_mid` (before fees) and `ev_ask` columns are correct.

| Ticket | Legs | Posted | Fill | fill ÷ posted | EV at ask | EV at mid | Hidden per leg % | Wide % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CONV_1000X | 27 | 1351.7 | 769.23 | 0.569 | 0.569 | 0.304 | 2.33 | 15 |
| CONV_100X | 18 | 169.35 | 108.7 | 0.642 | 0.642 | 0.479 | 1.63 | 11 |
| CONV_250X | 20 | 374.13 | 175.44 | 0.469 | 0.469 | 0.339 | 1.62 | 10 |
| CONV_500X | 26 | 658.95 | 454.55 | 0.690 | 0.690 | 0.376 | 2.34 | 15 |
| CONV_50X | 16 | 71.71 | 62.5 | 0.872 | 0.872 | 0.660 | 1.74 | 13 |
| OPEN_1000X | 112 | 2515.29 | 1000 | 0.398 | 0.398 | 0.020 | 2.69 | 64 |
| OPEN_100X | 89 | 168.36 | 175.44 | 1.042 | 1.042 | 0.099 | 2.64 | 64 |
| OPEN_250X | 99 | 493.78 | 400 | 0.810 | 0.810 | 0.058 | 2.66 | 64 |
| OPEN_500X | 107 | 1312.32 | 158.73 | 0.121 | 0.121 | 0.007 | 2.72 | 66 |
| OPEN_50X | 83 | 91.48 | 101.01 | 1.104 | 1.104 | 0.123 | 2.64 | 64 |

`inv_pi_ask` equals `posted` on every ticket, which checks the Π ask.

## 13. Sharp source census

```
cat .../2026-12-28_D28_CONV_*.json .../2026-12-28_D28_OPEN_*.json | jq -s -c '[.[] | .tag[0:8] as $w | .legs[] | select(.sharp_p != null) | {w: $w, src: .sharp_source, gap: (.sharp_p - .side_ask), age: .sharp_age_min, tk: .ticker}] | group_by([.w, .src]) | map({k: [.[0].w, .[0].src], n: length, uniq: (map(.tk)|unique|length), gap_med_pp: (map(.gap)|sort|.[length/2|floor]*1000|round/10), gap_min: (map(.gap)|min*1000|round/10), gap_max: (map(.gap)|max*1000|round/10), age_max: (map(.age)|max)})'
```

Check values: every source is `odds_api_derived_team_total:*` or `odds_api_spreads:ml_margin_model`. There are no direct book prices for the exact line.
- **CONV:** sharp is 2.1 to 6.6 pp above the ask on all 23 ticket-legs. Age is at most 0.7 min.
- **OPEN:** NBA derived team totals sit 2.4 to 4.8 pp below the ask (30 ticket-legs, 6 unique). NHL team totals are 0 to +2.1. The ML-margin spreads run −1.4 to +4.0. Age is 0.0.

## 14. Dec 27 start-time check

```
cat /workspace/master-betting/data/real_bets/2026-12-27_*.json | jq -s -c '[.[] | .ts_pt as $ts | .legs[]? | select(.sport == "NFL" or .sport == "NHL") | {sport, g: .game_key, st: .start_utc}] | group_by([.sport, .g, .st]) | map([.[0].sport, .[0].g, .[0].st, length])'
```

Check values: JACDAL 01:20Z (true SNF), SFKC 21:25Z, TENLV 21:05Z, so no shift. Two formats occur ("Z" and "+00:00"), and NHL starts differ by 10 min between sources. Dec 27 clocks are trusted.

## 15. Tracker width rows → `q_w.jsonl`

```
jq -c 'select(.a != null and .b != null and .a >= 0.85 and .a <= 0.99 and .tip != null and .t != null and .t < .tip) | {s, w: (.a - .b), h: ((.tip - .t)/3600), hod: ((((.t - 28800) % 86400) / 3600)|floor), g, l}' $R/CLA-182_scripts/q.jsonl > $S/q_w.jsonl
```

132,023 rows. The tracker has no NBA/NHL rows between 0 and 5 AM PT, so D28_OPEN's 4:32 AM build sits outside the observed hours.

### 15a. NBA/NHL coarse horizon × hour

```
jq -s -c 'map(select(.s == "nba" or .s == "nhl")) | map(. + {hb: (if .h < 1 then "a<1" elif .h < 4 then "b1-4" elif .h < 8 then "c4-8" else "d8+" end), tb: (if .hod < 5 then "0-5" elif .hod < 7 then "5-7" elif .hod < 9 then "7-9" elif .hod < 12 then "9-12" else "12-24" end)}) | group_by([.hb, .tb]) | map({k: [.[0].hb, .[0].tb], n: length, legs: (map(.l)|unique|length), wide_pct: ((map(select(.w > 0.0449))|length)*1000/length|round/10), w_mean_c: ((map(.w)|add)/length*1000|round/10)})' $S/q_w.jsonl
```

Check values (wide %):
- 1–4h: 5–7 AM 19.4 (n 124), 7–9 2.9, 9–12 1.3, 12–24 3.4
- 4–8h: 12.8 / 7.8 / 3.8 / 4.2
- 8h+: 25.4 / 17.4 / 11.9 / 51.0

### 15b. NBA/NHL refined

```
jq -s -c 'map(select(.s == "nba" or .s == "nhl")) | map(. + {hb: (if .h < 1 then "a<1" elif .h < 4 then "b1-4" elif .h < 8 then "c4-8" elif .h < 12 then "d8-12" elif .h < 24 then "e12-24" else "f24+" end), tb: (if .hod < 7 then "a<7" elif .hod < 9 then "b7-9" elif .hod < 12 then "c9-12" else "d12+" end)}) | group_by([.hb, .tb]) | map([.[0].hb, .[0].tb, length, (map(.l)|unique|length), ((map(select(.w > 0.0449))|length)*1000/length|round/10), (map(.hod)|min)])' $S/q_w.jsonl
```

Check values (wide %):
- 8–12h: before 7 AM 24.2 (n 2,773), 7–9 14.5 (6,190), 9–12 6.4 (1,657)
- 12–24h: 21.8 / 21.0 / 0 (n 119) / 37.3
- 24h+: 48.4 / 59.0 / 50.5 / 85.8

### 15c. NCAAB

```
jq -s -c 'map(select(.s == "ncaab")) | map(. + {hb: (if .h < 1 then "a<1" elif .h < 4 then "b1-4" elif .h < 8 then "c4-8" else "d8+" end), tb: (if .hod < 7 then "0-7" elif .hod < 12 then "7-12" else "12-24" end)}) | group_by([.hb, .tb]) | map({k: [.[0].hb, .[0].tb], n: length, wide_pct: ((map(select(.w > 0.0449))|length)*1000/length|round/10)})' $S/q_w.jsonl
```

Check values (wide %):
- <1h: 8.2 (12–24) / 18.9 (7–12)
- 1–4h: 41.2 / 27.7 / 17.6
- 4–8h: 39.8 / 29.3 / 26.9
- 8h+: 38.9 / 58.0 / 94.1

NCAAB stays off Kalshi tickets regardless.

## 16. Split-sample hidden spread by cell (NBA/NHL, split at t = 1797235200)

```
jq -c 'select(.a != null and .b != null and .a >= 0.85 and .a <= 0.99 and .tip != null and .t != null and .t < .tip and (.s == "nba" or .s == "nhl")) | {w: (.a - .b), lh: (((.a)/((.a+.b)/2))|log), h: ((.tip - .t)/3600), hod: ((((.t - 28800) % 86400) / 3600)|floor), late: (.t > 1797235200), l}' $R/CLA-182_scripts/q.jsonl | jq -s -c 'map(. + {hb: (if .h < 1 then "a<1" elif .h < 4 then "b1-4" elif .h < 8 then "c4-8" elif .h < 12 then "d8-12" else "e12+" end), tb: (if .hod < 9 then "early<9" else "day9+" end)}) | group_by([.hb, .tb]) | map({k: [.[0].hb, .[0].tb], n: length, hs_pct: ((map(.lh)|add)/length*10000|round/100), wide_tr: ((map(select(.late|not))) as $A | if ($A|length) > 0 then (($A|map(select(.w > 0.0449))|length)*1000/($A|length)|round/10) else null end), wide_te: ((map(select(.late))) as $B | if ($B|length) > 0 then (($B|map(select(.w > 0.0449))|length)*1000/($B|length)|round/10) else null end), n_te: (map(select(.late))|length)})'
```

The split timestamp 1797235200 is 2026-12-14 08:00 UTC.

| Cell | n | ln hidden % | Wide % (train) | Wide % (test) | n test |
|---|---:|---:|---:|---:|---:|
| <1h day | 5,803 | 1.60 | 4.8 | 8.9 | 3,201 |
| 1–4h day | 10,949 | 1.21 | 1.9 | 4.6 | 5,495 |
| 1–4h early | 331 | 1.68 | 22.3 | 0.5 | 201 |
| 4–8h day | 11,500 | 1.23 | 3.6 | 4.4 | 4,871 |
| 4–8h early | 2,606 | 1.71 | 11.8 | 3.6 | 1,018 |
| 8–12h day | 1,693 | 1.41 | 7.1 | 4.4 | 544 |
| 8–12h early | 8,963 | 1.96 | 20.2 | 11.9 | 2,951 |
| 12h+ day | 7,473 | 4.68 | 54.6 | 40.0 | 2,138 |
| 12h+ early | 1,586 | 2.73 | 24.7 | 43.8 | 901 |

The <1h early cell has n 42.

## 17. Horizon rows with PT hour → `hz679.jsonl` (background, about 1 min)

```
cat $R/CLA-182_scripts/q.jsonl $R/CLA-648_scripts/hz648.jsonl | jq -n -c 'reduce inputs as $r ({t: {}, rows: []}; if ($r|has("tip")) then (if $r.tip != null then .t[($r.tk|split("-")[1])] = $r.tip else . end) elif ($r.mid != null and $r.mid >= 0.85 and $r.mid <= 0.99 and $r.ld != null) then .rows += [$r] else . end) | .t as $T | .rows[] | . as $r | ($T[$r.g]) as $tip | select($tip != null) | ($tip - $r.ld*60) as $qt | $r + {tip: $tip, hod: ((((($qt - 28800) % 86400) + 86400) % 86400 / 3600)|floor)}' > $S/hz679.jsonl
```

39,713 rows. In hz648, `w` is the width in cents and `h` is F (first quote), E, or L (last).

## 18. Hit vs mid and Brier by horizon × hour (NCAAB excluded, cells with n > 150)

```
jq -s -c 'map(select(.sp != "ncaab")) | map(. + {hb: (if .ld < 60 then "a<1h" elif .ld < 240 then "b1-4h" elif .ld < 480 then "c4-8h" elif .ld < 720 then "d8-12h" else "e12h+" end), tb: (if .hod < 9 then "early<9" else "day9+" end), wide: (.w > 4.5)}) | group_by([.h, .hb, .tb]) | map(select(length > 150)) | map({k: [.[0].h, .[0].hb, .[0].tb], n: length, g: (map(.g)|unique|length), wide_pct: ((map(select(.wide))|length)*1000/length|round/10), hit: ((map(.y)|add)/length*1000|round/10), mid: ((map(.mid)|add)/length*1000|round/10), bri_mid: ((map(pow(.y - .mid; 2))|add)/length*100000|round/100000), bri_last: ((map(pow(.y - .mL; 2))|add)/length*100000|round/100000)})' $S/hz679.jsonl
```

Check values, first quotes (F):

| Cell | n | Games | Wide % | Hit | Mid | Brier at that mid | Brier at last mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| <1h day | 422 | 56 | 21.1 | 90.5 | 90.3 | 0.08592 | 0.08592 |
| 1–4h day | 1,481 | 103 | 7.2 | 91.1 | 90.7 | 0.07960 | 0.07966 |
| 4–8h day | 649 | 87 | 10.5 | 91.2 | 90.6 | 0.08014 | 0.07984 |
| 4–8h early | 462 | 33 | 10.8 | 91.6 | 90.5 | 0.07666 | 0.07594 |
| 8–12h early | 2,484 | 144 | 25.8 | 91.6 | 90.4 | 0.07655 | 0.07699 |
| 12h+ day | 1,890 | 45 | 51 | 89.1 | 90.1 | 0.09625 | 0.09560 |
| 12h+ early | 408 | 18 | 29.9 | 90.0 | 90.7 | 0.08834 | 0.08807 |

The E and L rows show hit 90.6–91.7 against mid 89.6–90.5, with the two Briers within 0.0004 of each other.

## 19. Game-clustered gap and walk-forward offset, first quotes by horizon

```
jq -s -c 'map(select(.sp != "ncaab" and .h == "F")) | map(. + {c: (if .ld >= 720 then "F12h+" elif .ld >= 480 then "F8-12h" else "Fin8h" end)}) | group_by(.c) | map(. as $R | ($R|map(.d)|unique) as $D | {c: $R[0].c, n: length, games: ($R|map(.g)|unique|length), gap_pp: (($R|map(.y - .mid)|add)/length*1000|round/10), se_pp: (($R|group_by(.g)|map((map(.y - .mid)|add))) as $G | ($R|length) as $n | (($G|map(.*.)|add)|sqrt)/$n*1000|round/10), wf: (reduce ($D[1:][]) as $d ({b0: 0, b1: 0, n: 0, days_better: 0, days: 0}; ($R|map(select(.d < $d))) as $tr | ($R|map(select(.d == $d))) as $te | (($tr|map(.y - .mid)|add)/($tr|length)) as $off | ($te|map(pow(.y - .mid; 2))|add) as $q0 | ($te|map(pow(.y - ([0.995, ([0.5, (.mid + $off)]|max)]|min); 2))|add) as $q1 | .b0 += $q0 | .b1 += $q1 | .n += ($te|length) | .days += 1 | .days_better += (if $q1 < $q0 then 1 else 0 end)) | {n, days, days_better, dbrier_e5: ((.b1 - .b0)/.n*100000|round)})})' $S/hz679.jsonl
```

| Cell | n | Games | Hit − mid (pp) | Game-clustered SE | WF test n | Days | Days better | ΔBrier ×1e5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F12h+ | 2,298 | 48 | −1.0 | 0.6 | 2,253 | 11 | 7 | +22 (worse) |
| F8–12h | 2,520 | 148 | +1.1 | 0.6 | 2,272 | 13 | 6 | −3 |
| Fin8h | 3,048 | 186 | +0.5 | 0.6 | 3,022 | 17 | 7 | +46 (worse) |

The walk-forward offset (mean y − mid over earlier dates in the cell, clipped to [0.5, 0.995]) does not help in any horizon. Early mids are as accurate as later mids, so timing is a cost rule, not an accuracy rule.

## 20. v2 replay inputs → `v2_ticket_inputs.jsonl`

```
cat $S/v1_ticket_cov.json $R/CLA-639_scripts/shadow_replay_d26_28.jsonl | jq -n -c '[inputs] as $A | (reduce ($A[0][]) as $r ({}; if $r.tag == null then . else .[$r.tag] = $r end)) as $C | $A[1:] | map(select(.variant == "as_recorded")) | map(. as $t | ($t.leg_reason_counts) as $L | ($C[$t.ticket_id]) as $c | {tag: $t.ticket_id, day: $t.slate_date, n: $t.n_legs, b_so: (($L["player NO ceiling (standing order)"] // 0) + ($L["YES player prop without *PROT"] // 0)), b_prot96: ($L["*PROT YES ask # < # (switch player, never a tighter rung)"] // 0), nostart: ($c.nostart // 0), nobid: ($c.nobid // 0), mts_min: ($t.leg_verdicts // [] | map(.min_to_start) | map(select(. != null)) | min), H: ($t.n_legs * $t.hidden_spread_per_leg), piratio: (0 - ($t.n_legs * $t.hidden_spread_per_leg) | exp), ev_mid: $t.ev_per_dollar_anchor, posted: $t.posted_ask, quote: $t.quote_mult, dom: ($t.reasons | map(select(startswith("DOMINATED")))|length), qfloor: ($t.reasons | map(select(startswith("quote ") and test("below")))|length), inplay: ($t.reasons | map(select(startswith("a leg is already")))|length)})' > $S/v2_ticket_inputs.jsonl
```

`mts_min` is null on every row here: the stored replay rows carry no `leg_verdicts`. It is replaced in step 21 by the minimum from `rfq_input_age`.

## 21. v2 replay → `v2_replay_67.json`

The first run failed with "Cannot index array with string live", because a top-level `del(.live)` was applied to the array. The fixed run:

```
cat $S/v2_ticket_inputs.jsonl $R/CLA-639_scripts/rfq_input_age_d26_28.jsonl | jq -n -c '[inputs] as $A | (reduce ($A[1:][] | select(.tag != null and .min_to_start != null)) as $r ({}; .[$r.tag] = ([(.[$r.tag] // 99999), $r.min_to_start] | min))) as $M | $A[0] | map(. + {mts_min: $M[.tag]}) | map({tag, day, n, b_so, b_prot96, mts_min, piratio: (.piratio*1000|round/1000), ev_mid, build: (if .b_so > 0 then "REBUILD_SO" elif .b_prot96 > 0 then "REBUILD_PROT96" else "BUILD_OK" end), live: ([(if .inplay > 0 then [5,"REFUSE_INPLAY"] else empty end), (if (.dom + .qfloor) > 0 then [5,"REFUSE_QUOTE"] else empty end), (if .mts_min == null then [3,"CLOCK_NOT_EVALUATED"] elif .mts_min > 720 then [4,"DEFER_EARLY_12H"] elif 10 > .mts_min then [4,"DEFER_TIPPING"] elif .mts_min > 480 then [1,"WARN_8_12H"] else empty end), (if .nobid > 0 then [3,"WIDTH_NOT_EVALUATED"] elif 0.70 > .piratio then [2,"TRIM_HIDDEN_BUDGET"] else empty end), (if 0.30 > .ev_mid then [1,"WARN_EV_MID"] else empty end)] | sort | reverse)}) | map(. + {live_v: (if (.live|length) == 0 then "ACCEPT_OK" else .live[0][1] end), live_all: (.live|map(.[1]))}) | map(del(.live))' > $S/v2_replay_67.json
```

### Summary

The file is one array, so it is read without `-s`:

```
jq -c '{build: (group_by(.build)|map([.[0].build, length])), live: (group_by(.live_v)|map([.[0].live_v, length])), cross: (group_by([.build, .live_v])|map([.[0].build, .[0].live_v, length])), build_ok_rows: map(select(.build == "BUILD_OK") | [.tag, .live_v, .mts_min, .piratio, .ev_mid])}' $S/v2_replay_67.json
```

Check values:
- **Build:** REBUILD_PROT96 43, REBUILD_SO 24, BUILD_OK 0.
- **Live:** CLOCK_NOT_EVALUATED 20, DEFER_TIPPING 2, REFUSE_INPLAY 1, REFUSE_QUOTE 9, TRIM_HIDDEN_BUDGET 28, WIDTH_NOT_EVALUATED 7, ACCEPT_OK 0.
- **Cross:** PROT96 × {TIPPING 2, INPLAY 1, QUOTE 9, TRIM 24, WIDTH_NE 7}; SO × {CLOCK_NE 20, TRIM 4}.

D28_CONV is not in this file (it was not in CLA-639's 67); see §9–§12 for its inputs.

### Known limitations of the jq replay (see PORT_NOTES.md)

1. The window class uses only the earliest leg (`mts_min`). DEFER_EARLY_12H never fires: D28_OPEN's earliest leg is at 397.7 min, while 85–100% of its legs are at 12h+. The v2 port also defers on "any leg with true m > 720".
2. `mts_min` uses the recorded `min_to_start`, which is not clock-corrected. For D26–D28_OPEN it matches the trusted start (§14), but it would not for a D28_CONV-type wave.
3. DEFER_TIPPING (2 tickets) comes from legs at 4.7–5.6 min (D27_PROT_*_1000X). v1 treated those as BLOCK legs.
4. The replay's `piratio` uses CLA-639's `hidden_spread_per_leg`. That value is −0.00 for tickets with no bids, and those are already routed to WIDTH_NOT_EVALUATED.
5. REFUSE_QUOTE combines "quote below floor" (6) with DOMINATED reasons (5 strings over 4 tickets, after the desk-check) and drops the curve-outlier reason. Together that is 9 distinct tickets.
6. The rows hold no re-read data, so the re-read DEFER that v2 applies is not part of the replay. Every ticket would also DEFER on it.
