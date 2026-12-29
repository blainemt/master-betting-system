# CLA-741 scripts: failure-mode and post-mortem review of CLA-709 on real placed Kalshi legs

Report: `../cla-741_failure_mode_and_post_mortem_review_follow_through_on_report.md`. Research only. No SQLite file was opened, no order or RFQ was sent, no daemon was touched, and no Dec 27+ outcome was read. Everything was computed with inline single-line jq (`python3` needs approval in this runner; `jq -f` is refused).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-741_scripts`. Type both in full when pasting, because the runner refuses shell variables.

## Inputs

| File | Rows | Use |
|---|---:|---|
| `R/CLA-453_scripts/legs453.jsonl` | 10,953 ticket-legs, 277 tickets (232 fully priced), Dec 3–26 | Placed legs: `a`, `b`, `w` (cents), `qc`, `cls`, `ticket`, `stake`, `ts`, `y` |
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tip per game code (`.l|split("-")[1]`), PT parsed as Z |
| `research/loss_autopsy/dabble_audit.json` | 118 slips | Dabble leg results (no Kalshi join) |

## P0: panel `j741.jsonl` (10,953 rows)

`cat R/CLA-645_scripts/e645.jsonl R/CLA-453_scripts/legs453.jsonl | jq -n -c '<lib709 cls + gate709 core> reduce inputs as $r ({T:{}, L:[]}; if ($r|has("tip")) then .T[($r.l|split("-")[1])] = $r.tip else .L += [$r] end) | ...' > S/j741.jsonl`

The full one-line program is the second successful call in the session log. Its gate core is `lib709.jq` with flags removed. Key steps:
- `.cls as $cl` must be bound before `index($cl)`. Writing `index(.cls)` evaluates `.cls` against the array (jq trap).
- `now` = `(.ts[0:10] + "T" + .ts[11:19] + "Z") | fromdateiso8601`. Some `ts` values use a space separator and a ` PT` suffix, and 181 are null (now = null, which fails closed).
- Gate input: `ask_screen = ask_last = a`, `bid_last = b`, `quote_age_min = 0`, `floor` 0.90 (`act90`) or 0.85 (`act85`). `act90_tipopen` forces an unknown tip open.
- `market` = `player_x` for `PROP_CEILING_NO`, `PROT_FLOOR_YES` and `STD_PROP_YES`; otherwise `game`.

Check: tips known 9,660 (NFL 0/857, NCAAF 0/13); `act90` PASS 1,467, BLOCK_INPLAY 2,596 (1,293 of them tip-unknown), BLOCK_RULE 1,087, DROP_BOOK 1,258, DROP_FLOOR_ON_MID 4,545; `substr_trap` 10 rows.

## Analysis programs (each `jq -s -c '<prog>' S/j741.jsonl > S/<out>`)

Shared definitions: `rd` (×100, 1 dp), `cse(f)` (game-clustered SE of f with G/(G−1)), `cell` (n, unique, games, hit, ask, misses, residual vs ask and vs `mid_v2`).

| Output | What | Check value |
|---|---|---|
| `b1_leg_two_sided.json` | Ticket-leg cells by v2 action, and by action × class; Protas rows | PASS 1,467, hit 93.5, r_ask +0.2 (1.5); BLOCK_INPLAY r_ask −4.0 (1.2) |
| `b2_prot_anchor.json` | `PROT_FLOOR_YES` by phase × band (A96_MID96, A96_MIDSUB96, A96_WIDE, A96_NOBID, A90_95, A_LT90), unique by `tk` at first placement, halves (E ≤ Dec 23) | pre A90_95 239, 86.6 vs 92.3, −5.6 (2.6); A96 all bands 100% |
| `b3_ticket_two_sided.json` | Ticket pruning: v2 / v2+B2 / v2+B2 at 0.85, min legs 2 or 3 | 232 priced; 183 lost only on removed legs; v2+B2 m2 68 all-hit |
| `b4_ticket_z_and_excess.json` | Pruned survival z by half; leg excess misses kept vs removed | v2+B2 m2 z +2.05 (E −0.17, L +2.67); removed excess +230.94 |
| `b5_pass_failure_attrib_and_leak.json` | Unique PASS (v2+B2) by class, sport, width, lead, NO-ceiling series; full-ticket survival leak | 927 unique, 94.8 vs 93.7; leak 1 vs 5.83 (z −2.30) vs 4.70 (z −1.98) |
| `b6_supply_by_date.json` | Unique compliant legs per date; top-8 one-per-player multiplier | 1.08x–1.70x |
| `b7_actions_by_half_unique.json` | Unique priced legs by action × half (E ≤ Dec 16) with Brier at ask | PASS E +1.8 (1.5), L +0.0 (1.3) |
| `b8_prot96_dropped_zero_miss.json` | Pregame *PROT ask ≥ 0.96 (filter, then unique): all, and those v2 drops; P(0 misses) at ask and mid | 67/67; dropped 54/54, p0_mid 0.046, p0_ask 0.193 |

Policies:
- `keep_v2` = `(if .tip == null then .act90_tipopen else .act90 end) == "PASS"`
- `keep_b2` = `keep_v2 or (cls == PROT_FLOOR_YES and a >= 0.96 and b >= 0.30 and pregame)`
- `keep_b2_85` = `keep_b2 or (act85 == PASS and tip known)`

## jq traps met here

- `index(.cls)` inside a pipe on an array literal evaluates `.cls` on the array. Bind with `as $cl` first.
- A cell function that returns null (a single-game cell's SE) breaks `* 1000`. Wrap it with `def rd: if . == null then null else ... end`.
- `| tee` needs approval. Redirect with `>` and `cat` the result in a second call.
- When you count unique legs, filtering then de-duplicating (b8: 67) differs from de-duplicating then banding at the first placement (b2: 66).
