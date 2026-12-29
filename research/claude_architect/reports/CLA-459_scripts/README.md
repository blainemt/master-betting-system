# CLA-459 scripts: post-mortem of the GB-145 "status window" (Dec 26, 5:23 PM PT onward)

Report: `../cla-459_failure_mode_and_post_mortem_review_5_status_at_5_23_pm_pt.md`

Every number in the report comes from inline single-line `jq` run from the repo root on 2026-12-27 (PT). `python3` needed approval in this runner, so `cla459_status_window_gate.py` was **not executed**. Self-check: `python3 -I research/claude_architect/reports/CLA-459_scripts/cla459_status_window_gate.py --selftest`.

No SQLite database, network endpoint, order or RFQ was touched. Only Dec 26 game results were read. For NHL, the ESPN grading files were first opened for their header date alone, and scores were read only after each file was confirmed to be a Dec 26 PT game. Results from Dec 27 onward stay sealed; `D26LATE_BIG_PROT_5` holds Dec 27 legs and is excluded.

| File | Built from | Content |
|---|---|---|
| `d26_tickets.jsonl` | `data/real_kalshi_combos.jsonl` rows with a `01a2…` order id and a D26/20261226 tag | 41 Dec 26 tickets. `pt` is the **Pacific** placement time decoded from the UUIDv7 order id (first 48 bits = Unix ms, minus 8 h). The trailing `Z` in the string is a formatting artefact, not UTC. |
| `d26_legs.jsonl` | `CLA-453_scripts/shadow_cla453_dec26.jsonl` | 1,718 placed Dec 26 ticket-legs. Added fields: `a2` = ask, or the mean ask of the same ticker+side on other Dec 26 tickets when this row has none; `win` = `day` (placed before 4:30 PM), `eve_pre` (4:31–4:53 PM, D26EVE_* and J433), `post` (6:36–8:15 PM, after the 5:23 PM status note); `c`/`c2` = leg class. One JSON string per line: read it with `jq -c 'fromjson? // empty'`. |
| `d26_finals.jsonl` | `data/raw/grading/espn_{nhl,nba,nfl}_*.json` for the Dec 26 event ids | Final scores for 11 NHL, 5 NBA and 1 NFL Dec 26 games, used to grade GB-145's named example legs |
| `cla459_status_window_gate.py` | — | Shadow gate prototype (report §7). Unexecuted. |

## Key programs

UUIDv7 → Pacific placement time:
```
jq -c 'def hx: ascii_downcase | explode | reduce .[] as $c (0; . * 16 + (if $c >= 97 then $c - 87 else $c - 48 end)); select((.tag // "")|test("D26|20261226")) | select(.order_id != null and (.order_id|test("^01a2"))) | {tag, oid:.order_id, ms:(.order_id|gsub("-";"")|.[0:12]|hx)}' data/real_kalshi_combos.jsonl | jq -s -c 'group_by(.oid) | map({tag:.[0].tag, pt:((.[0].ms/1000 - 28800)|todate)})'
```

Window × class calibration (report §3.1): group `d26_legs` by `[.win, .c2]`, then report placements, hits, mean `a2` and misses. For unique legs, group by `win|ticker:side` first and take the mean `a2`. The game-clustered z is `mean(y−a) / (sqrt(Σ_g R_g²)/n)`.

Counterfactual replay (report §5): R1 drops `*PROT` YES with `a2` null or under 0.96. R2 drops game-line legs that are unpriced, priced under 0.85, or moneylines. R3 keeps at most one game-line leg per game (the highest ask) and none in a game that also carries a `*PROT` leg on the ticket. The program is in the report's §5 footnote.

In-game split (report §3.3): scheduled starts (PT minutes after midnight) come from the ESPN scoreboard and grading headers: CBJWSH/DETCHI/PHXDAL/WASMIN 1020, NYIBOS/TORMTL 960, UTALA/VANCGY/VGKSJ 1140, MEMLAC 1170. Placement minutes come from `d26_tickets.jsonl`. MINNUCF is `unknown`.
