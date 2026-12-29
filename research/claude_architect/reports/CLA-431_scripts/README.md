# CLA-431 scripts: PP1 time-on-ice share post-mortem (NHL-04)

Built December 27, 2026, 10:01–10:15 PM PT. Run from the repo root. `python3` was refused in the worker session, so everything ran as inline one-line `jq` programs. The bodies below are the executed programs (paste them inside single quotes; they contain no apostrophes). No SQLite, parquet or network source was opened. Sealed dates: any ticket with a leg dated 26DEC27 or later is dropped in step 2 before any grade is read.

`S` = `research/claude_architect/reports/CLA-431_scripts`. Type the paths out (shell variables are refused in the runner).

## Build

1. Leg-grade rows to tickets: `grep '"leg_grades"' data/real_kalshi_combos.jsonl | jq -c '<P1>' > S/tk_raw.jsonl`

   P1: `select(.legs != null) | def dk: (split("-")[1] // "") as $t | ({"OCT":"10","NOV":"11","DEC":"12"}[$t[2:5]] // "00") as $m | ("20" + $t[0:2] + "-" + $m + "-" + $t[5:7]); {tk: .ticker, tag, corr: (.is_correction // false), ga: .graded_at, tr: .ticket_result, stake, pnl, n: .n_legs, nh: .n_hit, nm: .n_miss, nv: .n_void, legs: [.legs[] | {mt: .market_ticker, s: .side, a: .side_ask, r: .result, o: .outcome, sp: .sport, ser: .series, pc: .p_cal, d: (.market_ticker | dk)}]} | . + {dmax: (.legs | map(.d) | max), dmin: (.legs | map(.d) | min)}`

2. Latest grade per ticket, sealed dates out: `jq -s -c 'group_by(.tk) | map(max_by(.ga)) | map(select(.dmax <= "2026-12-26" and .dmin >= "2026-10-01" and (.tr == "yes" or .tr == "no"))) | .[] | . + {nhl: (.legs | map(select((.ser // "") | startswith("KXNHL"))) | length)}' S/tk_raw.jsonl > S/tk_all.jsonl`

3. Money: `grep -v '"leg_grades"' data/real_kalshi_combos.jsonl | jq -c '{t: (.market_ticker // .ticker // .combo_ticker), e: .event, st: (.stake // .stake_usd // .cost_usd // null), rev: (.revenue // null), won: (.won // null), pay: (.max_payout // .payout // null)} | select(.t != null)' | jq -s -c 'group_by(.t) | map({t: .[0].t, st: (map(.st | select(. != null)) | first), rev: (map(.rev | select(. != null)) | last), won: (map(.won | select(. != null)) | last), pay: (map(.pay | select(. != null)) | first)}) | .[]' > S/money.jsonl`, then `cat S/money.jsonl S/tk_all.jsonl | jq -c -n 'reduce inputs as $r ({M: {}, T: []}; if ($r | has("rev")) then .M[$r.t] = $r else .T += [$r] end) | .M as $M | .T[] | . + {stake: ($M[.tk].st), rev: ($M[.tk].rev), pay: ($M[.tk].pay)}' > S/tk_all2.jsonl` (567 tickets, all matched).

4. Feature lookup from CLA-242: `jq -c 'select(.kalshi_code_key != null) | {k: (.slate_date + "|" + .team + "|" + .kalshi_code_key), src: .source, pri: ({"replay_game": 0, "replay_placed": 1, "replay_leg": 2, "slate_forecast": 3}[.source]), cls: .pp_class, sh: .features.pp_share_l10, p1u: .p_first_unit_tonight, rc: .pp_role_change, st: .status, fa: .coverage.feature_age_days, uk: .pp1_unit_key, opp: .opponent, nm: .player_name, out: (if .source == "replay_game" then .outcome else null end)}' research/claude_architect/reports/CLA-242_scripts/shadow_all.jsonl | jq -s -c 'group_by(.k) | map(sort_by(.pri) | .[0] + {out: (map(.out | select(. != null)) | first)}) | .[]' > S/lk.jsonl`

5. Team-days: `jq -c 'select(.source == "replay_game") | {d: .slate_date, t: .team, g: .outcome.goals, p: .outcome.points, cls: .pp_class}' research/claude_architect/reports/CLA-242_scripts/shadow_all.jsonl | jq -s -c 'group_by(.d + "|" + .t) | map({tk: (.[0].d + "|" + .[0].t), tg: (map(.g)|add), pp1_2p: (map(select(.cls == "PP1" and .p >= 2))|length), any_2p: (map(select(.p >= 2))|length)}) | .[]' > S/teamday.jsonl`

6. NHL ticket-legs: `cat S/lk.jsonl S/teamday.jsonl S/tk_all2.jsonl | jq -c -n '<P6>' > S/legs431.jsonl` (3,751 rows). P6 dispatches on `pri` / `pp1_2p` / `nhl > 0`, splits the matchup on the 32 Kalshi team codes (`ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LA MIN MTL NJ NSH NYI NYR OTT PHI PIT SEA SJ STL TB TOR UTA VAN VGK WPG WSH`) by trying a 2- then 3-letter split, takes the player team as the matchup team that prefixes the digit-stripped player code (longer prefix wins a tie, as in CLA-242's placed parser), and emits `{tk, d, tr, stake, n, nm_all, nm_oth, mt, ser, kind, s, a, o, aw, hm, team, nk, rung, cls, sh, p1u, rc, st, fa, fsrc, uk, out, tg, mates2p, g_aw, g_hm}` with features from `lk[d|team|nk]`.

7. Ticket rows: `cat S/tk_all2.jsonl S/legs431.jsonl | jq -c -n '…' > S/tickets431.jsonl`: per NHL ticket `em` (Σ 1 − ask), `m_all`, `m_nhl`, `m_pl`, `m_pp1`, `m_pp1_ast`, `m_yes`, `m_game`, `m_oth`, `pts_no`, `teams`, `maxteam`.

8. Rule tags (Nov 1+): `jq -s -c '<P8>' S/legs431.jsonl > S/legs431_rules.jsonl` (3,185 rows). P8 groups by ticket, finds per ticket the highest-ask points NO (`kp`), highest-ask player NO (`kn`), the highest-ask leg per team group (`ktg`), the top two player NO legs on different teams (`k2`), same-team game YES legs and game Over YES legs, then tags each leg with R01–R17 exactly as defined in report §5. Price rules require `.a != null` (the first pass, `res_rules.jsonl`, let null asks through; superseded).

## Passes (report section → output)

| Section | Input | Program summary |
|---|---|---|
| §4.1–4.3 | `tickets431.jsonl` | counts of `tr`, `m_oth == 0`, `m_all == m_pl`, `m_all == m_pp1`, `m_all == 1` |
| §4.2 | `tk_all2.jsonl` + `lk.jsonl` | family = NHL player/game × side, else `sport_side[_prot]`; Σ(1 − a) against misses |
| §4.4 | `tickets431.jsonl`, `d >= 2026-11-01` | group by `pts_no` bucket |
| §5.1 → `res_rules_legs.jsonl` | `legs431_rules.jsonl` | for each rule: removed ticket-legs `st` (hit, ask, gap, date-clustered SE `sqrt(Σ_d (h_d − e_d)^2)/n`, Brier), Nov/Dec halves, unique legs, kept player legs |
| §5.2 → `res_rules_tickets.jsonl` | `tk_all2` + `tickets431` + `legs431_rules` | per ticket and rule: removed misses, `mult = Π ask(removed, non-null)`, rescued = lost and all misses removed and `m_oth == 0`; payout `pay × mult` |
| §5.3 | `legs431_rules.jsonl` | groups by ticket + date + team of player NO legs; all-hit against Π ask |
| §5.4 | `tickets431` + `legs431_rules` | per team-day: tickets, tickets with a miss in the group, tickets whose only misses were in the group |
| §6 | `legs431_rules.jsonl` | unique player NO legs with box: shares of `tg >= 4`, mates with 2+ (self excluded), `dshare >= ±0.25`, team PP seconds |
| §6.1 → `legs_ig.jsonl` | `CLA-339_scripts/gm339.jsonl` + rules file | `ig = ou/2 + 1.5(p − 0.5)`; NHL codes LAK, NJD, SJS, TBL mapped to LA, NJ, SJ, TB; band tables; walk-forward log-odds offset per band (≥ 30 earlier legs, `log((h+2)/(n+4))` minus log-odds of mean ask), Brier against the ask, split Dec 8 |
| §7 | `legs431.jsonl` + `CLA-242_scripts/shadow_legs_all.jsonl` | tracked `trk_dec03_21` / `ft_dec26` NO legs, `quote_before_start`, `round(width × 1000) < 50`; `placed` = contract on any ticket |
| §8.1 | `CLA-152_scripts/dabble.jsonl` | class from `f` (`na < 5` or `sh10` null → unknown; `rk5 <= 5` and `sh10 >= 0.45` → PP1; `sh10 >= 0.15` → PP2; else noPP) |
| §8.2 | `dabble.jsonl` + `CLA-242_scripts/slip_in_dabble.jsonl` | accent fold, key `date|player|stat|side`; slips with `size == 16` |

## Golden values

| Check | Value |
|---|---|
| Tickets finalised, dated ≤ Dec 26 / with NHL leg / Nov 1+ | 567 / 258 / 232 |
| NHL ticket-legs / unique contracts | 3,751 / 1,926 |
| NHL player NO ticket-legs, expected / actual misses | 335 / 326 |
| Unique placed player NO (graded, ask) | 1,087: hit 87.2, ask 86.1 |
| R13 rescued / paying above stake | 20 / 14 |
| Walk-forward Brier, total band | 0.1122 vs ask 0.1117 (839 legs) |
| Dabble 16-leg slips / all-16 / mean hits | 71 / 0 / 8.41 |

## Traps met

- `null < 0.85` is true in jq, so a price floor without `.a != null` removes every October leg (no ask recorded). The first rule pass did exactly that.
- A long single program with `sort_by(-(.a // 0))` and many nested `if` arms failed with `INVALID_CHARACTER`; splitting it into a tagging stage and an aggregation stage (and `sort_by(.a // 0) | reverse`) fixed it.
- `map(...) | add / (length + eps)` fails on an empty array (`null / number`); guard with `if length > 0`.
- `data/real_kalshi_combos.jsonl` leg-grade rows carry no stake; take it from fill rows (`market_ticker`, `stake`, `max_payout`) and revenue from settlement rows.
