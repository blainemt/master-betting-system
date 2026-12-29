# CLA-758 scripts: cross-sport transfer of the CLA-715 G715 gate

Claude Architect worker, 2026-12-28, from 09:22 AM PT. Research and shadow prototype only.

- Every number in the report came from the inline single-line `jq` programs below, run exactly as shown. `cla758_cross_sport_gate.py` is an **unexecuted** Python layer over the CLA-715 port (`python3` needs approval in this runner).
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** `legs758.jsonl` keeps only rows with `slate_date <= 2026-12-26` **and** a ticker game-date token `26DECdd` with dd <= 26. Dec 27+ games are excluded before any outcome is read. (Disclosure: one exploratory count of `result` labels per sport over the whole ledger, run before the filter, included Dec 27 rows as aggregate counts. No Dec 27+ row entered any table.)

`L` = `/workspace/master-betting/research/loss_autopsy/legs_all.jsonl`, `S` = this directory. Type them in full when pasting.

## Files

| File | What |
|---|---|
| `legs758.jsonl` | 9,790 graded placed ticket-legs (NBA 6,217, NHL 1,875, NCAAB 1,173, NFL 509, NCAAF 16); 5,031 unique legs; hard-rule flags `B_*`, `blk` |
| `a1_rules_by_sport.json` | Hard-rule cells by sport, unique legs |
| `b1_dec26_split.json` | Pre-Dec 26 vs Dec 26 (unseen by G715) split |
| `c1_model_vs_ask.json` | `model_p` vs ask by sport: Brier, min(model, ask), gap >= 2c, walk-forward offset |
| `d1_excess_by_sport.json` | Excess misses on ticket-legs, blocked vs clean |
| `e1_lead_time.json` | Lead-time buckets (unique per leg x bucket) on legs clean of the three non-timing blocks |
| `e2_within_ticket_near_tip.json` | Within-ticket contrast: legs placed < 30 min out minus the same ticket's legs placed 30 min+ out, by sport of the near-tip legs |
| `f1_same_game_dispersion.json` | Same-game miss dispersion ratio by sport and leg class |
| `g1_tickets.json` | Complete tickets by sport mix, block status, length |
| `h1_dabble_model_vs_q.json` | Dabble model `pm` vs no-vig `q` (CLA-088 `legs_u.jsonl`) |
| `cla758_cross_sport_gate.py` | Cross-sport config + shadow flags + ticket audit over G715 (unexecuted, 4 unit tests) |
| `multiple_testing_ledger.jsonl` | 9 families, 171 cells |

## Programs (one line each)

### X1 extract
```
jq -c 'select(.slate_date <= "2026-12-26" and (.result == "hit" or .result == "miss") and .ticker != null and .side != null and .ask != null) | (.ticker|split("-")) as $p | ($p[1][0:7]) as $gd | select(($gd|test("^26DEC[0-9]{2}")) and (($gd[5:7]|tonumber) <= 26)) | {s: (if .sport == "cbb" then "ncaab" else .sport end), leg: (.ticker + ":" + .side), g: $p[1], d: .slate_date, gd: $gd, c: .combo, tag, side, prop: (.player != null), prot: (.ticker|test("PROT")), a: .ask, y: (if .result == "hit" then 1 else 0 end), mp: .model_p, cp: .cal_p, mk: .market, stat, thr, lh: .lead_h, live: ((.lead_h != null and .lead_h < 0) or .live_state_reason != null), timed: (.lead_h != null or .live_state_reason != null), tn: .ticket_n_legs, tw: .ticket_won, inj: (.injury_at_entry != null)} | . + {B_NCAAB: (.s == "ncaab"), B_NOPROT: (.prop and .side == "yes" and (.prot|not)), B_PROT96: (.prot and .side == "yes" and .a < 0.96), B_INPLAY: .live} | . + {blk: (.B_NCAAB or .B_NOPROT or .B_PROT96 or .B_INPLAY)}' L > S/legs758.jsonl
```
`lead_h` = hours from placement to scheduled start (negative = in play). Dec 25 and Dec 26 rows have no `lead_h`, so `B_INPLAY` is false there by construction ("untimed").

### A1 rules by sport (unique legs = first copy by slate date; game cluster = ticker event segment)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cl: length as $n | (map(.y - .a)|add/$n) as $m | (group_by(.g) | map(map(.y - .a - $m)|add) | map(. * .)|add|sqrt/$n) as $se | {pp: ($m*100|r4), z: (if $se > 0 then (($m/$se)*100|round)/100 else null end)}; def cell: if length == 0 then {n: 0} else {n: length, games: (map(.g)|unique|length), dates: (map(.d)|unique|length), hit: (map(.y)|add/length|r4), ask: (map(.a)|add/length|r4), r: cl, brier: (map(pow(.a - .y;2))|add/length|r4)} end; group_by(.leg) | map(sort_by(.d)|.[0]) | group_by(.s) | map({s: .[0].s, all: cell, clean: (map(select(.blk|not))|cell), NOPROT: (map(select(.B_NOPROT))|cell), PROT96: (map(select(.B_PROT96))|cell), PROT96plus: (map(select(.prot and .side == "yes" and .a >= 0.96))|cell), INPLAY: (map(select(.B_INPLAY))|cell), untimed: (map(select(.timed|not))|cell)})' S/legs758.jsonl > S/a1_rules_by_sport.json
```

### B1 Dec 26 split
Same `cl`/`cell` definitions; `group_by(if .d == "2026-12-26" then "D26" else "pre" end)`, unique legs inside each window, cells all/clean/blocked/PROT96/PROT96plus/NOPROT and by sport.

### C1 model vs ask
Unique legs with `0 < model_p < 1` and ask 0.50–0.99; Brier of ask, clipped model, `min(model, ask)`; game-clustered ΔBrier; gap >= 2c cell; walk-forward offset `ask + b·(model − ask)` with `b` fitted by ridge (λ = 0.5) on strictly earlier dates, first 3 dates burn-in.

### D1, E1, F1, G1, H1
Exactly as in the session log; each is a single `jq -s -c` program over `S/legs758.jsonl` (H1 over `research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl`). Definitions:
- D1 excess = Σ(1 − y) − Σ(1 − ask) on ticket-legs.
- E1 lead buckets: in play; 0–30 min; 30 min–2 h; 2–6 h; 6 h+; legs with `lh` present and not blocked by NCAAB / YES-without-`*PROT` / `*PROT` < 96c; unique per (leg, bucket).
- F1 dispersion ratio = Σ_games (misses − Σ(1 − ask))² / Σ_games Σ ask(1 − ask); 1.0 = independent legs priced at the ask.
- G1 complete tickets = every ticket-leg present (`n == ticket_n_legs`); expected wins = Σ Π ask.
