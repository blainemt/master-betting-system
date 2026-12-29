# CLA-126 scripts and extracts

Everything was run on 2026-12-26 as single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). Paths are relative to the repo root. Nothing here opens a database or the network.

## Files

- `lg.jsonl` — one row per `leg_grades` row of `data/real_kalshi_combos.jsonl` (combo tickets): ticket ticker, tag, grading time, counts, legs `{m, s, a side_ask, p calibrated p, mp model_p, o outcome, ser series, ev expiration_value, fr leg_floor_rule}`.
- `meta.jsonl` — one row per non-grading row: ticket ticker, tag, stake, contracts, timestamp, won, pnl, event, result.
- `tickets.jsonl` — 565 combo tickets (529 graded complete), Sep 23 – Dec 26. Per ticket: `tk, tag, gc, nl, nh, nm, nv, nu, stake, contracts, ts, sold, ld` (slate = modal leg game date) and `legs[]` with `sp` (nba, nfl, nhl, ncaab, ncaaf, mlb, other), `d` game date, `g` game key, `u` player or line segment.
- `tl.jsonl` — 11,476 December ticket-leg rows (300 tickets). Adds `prot`, `fam` (series minus sport prefix and `PROT`), `kind` (game or player), `line`.
- `ul.jsonl` — 4,813 distinct legs Dec 1–25 from `research/loss_autopsy/legs_all.jsonl`: `m, s, d, sp, fam, prot, kind, pl, y, k, a, mp, cp, thr, act, min, l5, smin, st, l10r, l10s, l10m, np, gm, tm, pig` (placed in game on any ticket), `psrc`.

## Builds

1. `grep '"row_type"' data/real_kalshi_combos.jsonl | jq -c 'select(.ticket_type == "combo") | {tk: .ticker, tag, ga: .graded_at, gc: .graded_complete, nl: .n_legs, nh: .n_hit, nm: .n_miss, nv: .n_void, nu: .n_unfinalized, legs: (.legs | map({m: .market_ticker, s: .side, a: .side_ask, p: (.p_cal // .cal_use // .model_p), mp: .model_p, o: .outcome, ser: .series, ev: .expiration_value, fr: .leg_floor_rule}))}' > lg.jsonl`
2. `grep -v '"row_type"' data/real_kalshi_combos.jsonl | jq -c '{tk: (.ticker // .market_ticker), mtag: .tag, stake: (.stake // .stake_allin // .allin // .all_in), contracts, ts: (.ts_pt // .placed_at // .created_time), sd: .slate_date, won, pnl, evt: .event, res: .result, rev: .revenue} | select(.tk != null)' > meta.jsonl`
3. `cat lg.jsonl meta.jsonl | jq -s -c '... group_by(.tk) ...' > tickets.jsonl`: per ticket take the last grading row sorted by `[gc == true, graded_at]`, the first positive stake and contracts among the other rows, the earliest timestamp; `sp` from the series prefix (`KXNBA`, `KXNFL`, `KXNHL`, `KXNCAAMB`, `KXNCAAF`, `KXMLB`); `ld` = modal leg date parsed from the second ticker segment.
4. `tl.jsonl` = December tickets exploded to legs.

**Line parse trap.** Moneyline tickers (`KXNBAGAME-26DEC07BKNCHI-CHI`) have no trailing number. A `capture("(?<n>[0-9]+)$")` on the third segment yields no output and silently drops the whole leg object (286 legs and 5 tickets in the first build). Use:

```
line: (if ($seg|length) >= 4 then ($seg[3]|tonumber? // null) else ([($seg[2] // "")|match("[0-9]+$").string]|first|if . == null then null else tonumber end) end)
```

Check after any rebuild: `tl.jsonl` must have 11,476 rows with outcomes 9,358 hit, 1,655 miss, 390 unfinalized, 73 void (as of the 9:22 PM PT Dec 26 source file).

## Core definitions

- Distinct leg: `group_by(.m + ":" + .s)`; `k` = group length; ask = mean of non-null `a`; priced = ask in (0.03, 0.995).
- Date-clustered gap and SE:

```
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, D: $D, ask: ((map(.a)|add)/$N*1000|round/10), hit: ((map(.y)|add)/$N*1000|round/10), diff: ($e*1000|round/10), se: (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N*1000|round/10) else null end)};
```

- Pattern assignment (first match wins):

```
def pat: if .a == null then "Z unpriced" elif .a < 0.80 then "I ask<80c" elif .sp == "nba" and .kind == "player" and .s == "yes" then (if .fam == "PTS" and .line <= 5 then "A" elif (.fam == "PTS" or .fam == "PRA") then "B" elif (.fam == "REB" and .line <= 2) or (.fam == "AST" and .line <= 2) then "C" else "D" end) elif .sp == "nfl" and .kind == "player" and .s == "yes" then "E" elif .sp == "ncaab" and .fam == "TOTAL" then "F " + .s elif .sp == "nhl" and .fam == "AST" and .s == "no" then "H" elif .kind == "player" and .s == "no" then "J " + .sp elif .kind == "game" then "K " + .sp else "L" end;
```

- Walk-forward offsets: dates sorted, `$dates[5:]` are test dates; for test date `$D`, per cell `off = sum(y − a over d < $D) / (n + 100)`; watchlist = `n >= 30 and sum/n <= -0.04`; adjusted p = ask + off clipped to [0.02, 0.995]. Cells: `c1 = sp/kind/side(/PROT)`, `c2 = sp/fam/side` plus `/lo` or `/hi` for NBA YES props (lo = PTS ≤ 5, REB ≤ 2, AST ≤ 2, 3PT ≤ 1).
- Repeat-offender flag: for each player-prop leg on date D, counts over the same player's legs with `d < D`: legs, dates, busts, bust dates, busts on the same side, busts on the same side and family.
- Same-player pairs: within a ticket, group player legs by `sp + ":" + u`, take all pairs, dedupe pairs across tickets by the sorted leg keys; phi from the 2x2 bust table; expected both-bust = sum of `(1 − a1)(1 − a2)`.
- Dec 26 holdout: keep games where no held leg is `unfinalized`, then distinct legs.
- Quote width test: distinct legs of `research/loss_autopsy/legs_all.jsonl` with `ask >= 0.80` and a non-null `spread` (a fraction, 0.01 = 1c); mid = `ask − spread/2`; split by `spread > 0.04` and by pattern (the ledger uses `thr` for the line and `market` for the series). Golden: 1,045 of 4,007 legs have a width; 2c or less n 869, ask 87.9, hit 87.8; 3–4c n 135, 89.1, 84.4; 5–7c n 39, 90.4, 82.1; pattern B at 4c or less n 54, 88.9, 88.9; pattern C n 67, 89.6, 85.1.

## Golden values (Dec 1–25 unless noted)

- 263 tickets, $482.61; 9,697 final ticket-leg rows; 5,489 distinct legs; 819 busts; 1,492 breaks; breaks by k: 529 / 258 / 234 / 148 / 230 (k 5–9) / 93 (k 10+).
- 264 graded-complete December tickets, $497.49: clean 5, one miss 18, two 25, 3–5 79, 6–9 107, 10+ 30; mean legs 37.1, mean misses 5.67.
- All priced legs: n 4,775, 19 dates, ask 86.6, hit 85.6, gap −1.0 (0.6), Brier 0.1166.
- Pattern A: 49 legs, 85.0 / 63.3, −21.7 (4.8). B: 205, 88.5 / 82.0. C: 375, 90.2 / 85.6. D: 492, 88.5 / 90.4. E: 57, 86.8 / 75.4.
- Walk-forward: 14 test dates, 3,504 legs, Brier ask 0.10966, class offset 0.10963, family offset 0.10964, watchlist-only 0.10957; watchlist legs 382, hit 86.4, ask 89.0.
- In-game (from `ul.jsonl`): 573 legs, 87.8 / 83.6, −4.2 (1.9); pre-game 4,053, −0.1 (0.6).
- Repeat-offender: two or more earlier bust dates n 458, ask 89.0, hit 90.0.
- Same-player pairs: YES/YES 157 priced, 17 both-bust, 3.6 expected, phi 0.373; NO/NO 227, 9, 3.0, phi 0.252.
- Dec 26 holdout: 21 games, 344 legs, 290 priced, ask 88.4, hit 86.2.

## Traps

- `ticket_won` in the loss-autopsy ledger counts cash-outs as wins; use leg outcomes.
- 21 first-half-winner rows (`fam == "1H"`) fall into `kind == "player"` under the family list used here; add `"1H"` to the game list in any rebuild.
- Dec 26 grading is partial; a YES leg can settle as a hit and a NO leg as a miss before the game ends, so use only fully final games for calibration.
- Protected legs have four or five priced dates; clustered SEs on them are unstable.
