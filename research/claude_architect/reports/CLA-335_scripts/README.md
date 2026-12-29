# CLA-335 scripts: leg-selection rules, opponent shot-blocking rate

Report: `../cla-335_leg_selection_rules_opponent_shot_blocking_rate.md`.

Run from the repo root. Everything reads JSON extracts and bet receipts and writes only into this folder. No SQLite database or parquet file was opened, no production file was edited, no order or RFQ was sent. Results for games on or after December 27, 2026 were not opened; December 27 receipts were read for tickers, sides, quotes, titles, stakes and multiples only.

`python3` and `jq -f` are refused in the worker session.

| File | Executed? | How |
|---|---|---|
| `stage_lint.jq` | Yes | Pasted inline as a one-line `jq -c -n` program. md5 of the file with newlines stripped: `88328408da778ef943b891e72dd29397` (compare with `tr -d '\n' < stage_lint.jq \| md5sum`) |
| Analysis programs below | Yes | Inline |
| `cla335_lint.py` | **No** | Port of the stage. Run it on both inputs and compare parsed rows before use |

`S` below stands for `research/claude_architect/reports/CLA-335_scripts` and `P` for `research/claude_architect/reports/CLA-240_scripts` (type the paths out; shell variables are refused).

## Run order

```
cat data/real_bets/2026-12-2[0-7]_*.json | jq -c '<receipt extract>' > S/tickets335.jsonl
grep -h -E '"k":"td","d":"2026-12-2[67]"' P/stage_b_asof.jsonl > S/td_dec26_27.jsonl
cat S/td_dec26_27.jsonl S/tickets335.jsonl | jq -c -n '<stage_lint.jq body>' > S/shadow_cla335_tickets.jsonl
cat S/td_dec26_27.jsonl S/tests/fixture_tickets.jsonl | jq -c -n '<stage_lint.jq body>' > S/tests/out_fixture.jsonl
```

Receipt extract (pre-bet fields only; outcome and settlement fields are never selected):

```
select(type == "object" and (.legs | type) == "array") | {tag, d: .slate_date, stake, tgt: .target_multiple, fm: .filled_mult, n: .n_legs, pp: .protected_picks, placed, live, ts: .ts_pt, nonnhl: ([.legs[] | select(((.market_ticker // .ticker // "") | startswith("KXNHL")) | not)] | length), legs: [.legs[] | select((.market_ticker // .ticker // "") | startswith("KXNHL")) | {t: (.market_ticker // .ticker), ser: ((.market_ticker // .ticker) | split("-")[0]), side, sa: .side_ask, sb: .side_bid, prot: .protected, st: .start_utc, cp: .cal_p, sharp: .sharp_p}]}
```

## Golden values

| Check | Value |
|---|---|
| Receipt rows / dated / with NHL legs | 67 / 64 / 35 |
| Dec 26: receipts, stake, NHL player legs, largest group | 36, $171.68, 21, 1 |
| Dec 27: receipts, stake, NHL player legs | 28, $80.88, 0 |
| Flags on real tickets | `OPPOSED_PAIR_SAME_GAME` 4, `MULTI_BOOSTER_SAME_GAME` 4, `WIDE_QUOTE` 4, `S1_LEAKY_LOW_BLOCK_LOG` 4 (all Dec 26) |
| Fixture `FIXTURE_PAIR` | one group BOS vs NYI, `k` 2, `prod_mid` 0.796, `dep_factor` 1.016, `block_p` 0.809, flag `S1_LEAKY_LOW_BLOCK_LOG` only |
| Fixture `FIXTURE_ALL_FLAGS` | BOS group `k` 3, 0.709 / 1.047 / 0.742; UTA-LAK `opposed_pairs` 3; nine flags (every flag except `NO_DEF_HISTORY`) |

`NO_DEF_HISTORY` is not exercised by any fixture or real ticket.

## Analysis programs

All take `P/kl240.jsonl` unless stated. Date-clustered mean and error helper used throughout:

```
def cs(f; kf): length as $n | ((map(f) | add) / $n) as $m | (group_by(kf) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | {n: $n, m: $m, se: ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)};
```

### Rule replay and walk-forward (report 4.1, 4.2) → `res_rule_replay.json`

Base filter: `.w != null and .lab != null and .sd == "no" and .ask >= LO and .ask < 1 and .bid != null and .bid > 0 and (.ask - .bid) <= 0.05`, `mid = (ask + bid) / 2`. Run with `jq -s -c`.

```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def wf($lo; flag): base($lo) as $B | [["2026-12-10", "2026-12-15"], ["2026-12-16", "2026-12-21"], ["2026-12-26", "2026-12-26"]] | map(. as $f | ($B | map(select(.d < $f[0] and flag))) as $tr | ($B | map(select(.d >= $f[0] and .d <= $f[1] and flag))) as $te | (if ($tr | length) >= 20 then ((((($tr | map(.w) | add) + 2) / (($tr | length) + 4)) | lg) - ((($tr | map(.mid) | add) / ($tr | length)) | lg)) else 0 end) as $sh | {fold: $f, n_train: ($tr | length), shift: $sh, rows: ($te | map(. + {ps: ((.mid | lg) + $sh | sg)}))}) | {folds: map({fold, n_train, shift, n_test: (.rows | length)}), pooled: (map(.rows) | add | {n: length, hit: ((map(.w) | add) / length), mid: ((map(.mid) | add) / length), hit_minus_mid: cs(.w - .mid; .d), brier_mid: ((map((.w - .mid) * (.w - .mid)) | add) / length), brier_shift: ((map((.w - .ps) * (.w - .ps)) | add) / length), d_brier: cs(((.w - .ps) * (.w - .ps)) - ((.w - .mid) * (.w - .mid)); .d)})};
```

Flags tested: `.lab == 0`, `.lab == 2`, `.s1 == true`, each at `LO` 0.85 and 0.9.

### Price-adjusted dependence and group survival (report 4.3) → `res_independence_resid.json`

```
def ch($n; $k): if $k > $n then 0 else reduce range(0; $k) as $i (1; . * ($n - $i) / ($i + 1)) end; def jr: . as $A | (map(.num) | add) as $N | (map(.den) | add) as $D | ($A | map(select(.den > 0)) | map(($N - .num) / ($D - .den))) as $th | ($th | length) as $n | (($th | add) / $n) as $mu | {pairs: $D, rho: ($N / $D), se: ((($th | map((. - $mu) * (. - $mu)) | add) * ($n - 1) / $n) | sqrt), dates: $n}; def sd: group_by(.d) | map({num: (map((.S1 * .S1 - .S2) / 2) | add), den: (map(.k * (.k - 1) / 2) | add)}) | jr; def run($lo): (map(select(.w != null and .lab != null and .sd == "no" and .ask >= $lo and .ask < 1 and .bid != null and .bid > 0 and (.ask - .bid) <= 0.05)) | group_by([.d, .pl]) | map(min_by(.th)) | map(. + {p: ((.ask + .bid) / 2)}) | map(. + {r: ((.w - .p) / ((.p * (1 - .p)) | sqrt))})) as $L | ($L | group_by([.d, .tm, .opp]) | map({d: .[0].d, gk: ([.[0].tm, .[0].opp] | sort | join("-")), tm: .[0].tm, lab: .[0].lab, k: length, S1: (map(.r) | add), S2: (map(.r * .r) | add), W: (map(.w) | add), P1: (map(.p) | add), P2: (map(.p * .p) | add)})) as $C | {same_def: ($C | sd), same_def_lab: ([0, 1, 2] | map(. as $lb | {lab: $lb} + ($C | map(select(.lab == $lb)) | sd))), cross_team: ($C | group_by(.d) | map(group_by(.gk) | map(select(length == 2)) | {num: ((map(.[0].S1 * .[1].S1) | add) // 0), den: ((map(.[0].k * .[1].k) | add) // 0)}) | jr), cross_game: ($C | group_by(.d) | map((map(.S1) | add) as $s | (map(.k) | add) as $K | (group_by(.gk) | map({s: (map(.S1) | add), k: (map(.k) | add)})) as $gs | {num: (($s * $s - ($gs | map(.s * .s) | add)) / 2), den: (($K * $K - ($gs | map(.k * .k) | add)) / 2)}) | jr), block_survival: ([1, 2, 3, 4, 5] | map(. as $k | ($C | map(select(.k >= $k))) | {k: $k, clusters: length, obs: ((map(ch(.W; $k) / ch(.k; $k)) | add) / length), priced: ((map(pow(.P1 / .k; $k)) | add) / length)}))}; {b85: run(0.85), b90: run(0.9)}
```

`res_independence.json` is the same pair logic on raw hit/miss indicators without the tight-quote filter (phi, both-miss shares, miss counts in groups of three or more).

### Leg hit by game state and rung gaps (report 4.4, 4.5) → `res_booster_dependence.json`

Input `cat S/games_tail.jsonl P/kl240.jsonl | jq -c -n`. Builds a `(date, team)` map of own goals, opponent goals and total from the game rows (`has("G")`), joins the base-filtered 85c+ legs, and reports hit and mean mid by own-team goals (0–1, 2, 3, 4, 5+), game total (0–3, 4–5, 6–7, 8–9, 10+), opponent goals (0–1, 2–3, 4+), and `cs(.w - .mid; .d)` by threshold 2 and 3 in the 85–90c and 90c+ ask bands.

### Tail totals (report 4.6) → `games_tail.jsonl`, `res_tail_totals.json`, `res_tail_slopes.json`

Game table, from `cat P/stage_b_asof.jsonl P/stage_a_games.jsonl P/box_lite.jsonl | jq -c -n`:

```
reduce inputs as $r ({td: {}, gm: {}}; if $r.k == "td" then .td[$r.d + "|" + $r.t] = {n: $r.f.n, ic: $r.f.idx_cal, sfa: $r.f.sfa} elif ($r | has("gb")) then (if .gm[$r.g] == null and $r.d >= "2026-12-23" then .gm[$r.g] = {g: $r.g, d: $r.d, h: $r.h, a: $r.a, hg: $r.hg, ag: $r.ag, src: "box"} else . end) elif ($r | has("H")) then .gm[($r.g | tostring)] = {g: ($r.g | tostring), d: $r.d, h: $r.h, a: $r.a, hg: $r.hg, ag: $r.ag, src: "pbp"} else . end) | . as $S | $S.gm | to_entries[] | .value | . as $g | ($S.td[$g.d + "|" + $g.h]) as $fh | ($S.td[$g.d + "|" + $g.a]) as $fa | select($fh != null and $fa != null and $fh.n >= 10 and $fa.n >= 10) | $g + {tot: ($g.hg + $g.ag), mar: (($g.hg - $g.ag) | if . < 0 then 0 - . else . end), G: (($fh.ic + $fa.ic) / 2), S: (($fh.sfa + $fa.sfa) / 2), hic: $fh.ic, aic: $fa.ic}
```

Thirds of `G` are cut at the sorted values at positions `n/3` and `2n/3` (0.9900857 and 1.0120672). Slopes are linear-probability slopes on standardised `G` with a date-clustered sandwich error:

```
def cl(f; g): length as $n | ((map(f) | add) / $n) as $mz | ((map(g) | add) / $n) as $my | ((map((f - $mz) * (f - $mz)) | add) / $n) as $vz | ((map((f - $mz) * (g - $my)) | add) / $n / $vz) as $b | (group_by(.d) | map(map((f - $mz) * ((g - $my) - $b * (f - $mz))) | add)) as $sc | {b: $b, se: ((($sc | map(. * .) | add) | sqrt) / ($n * $vz))};
```

### Shots-leg dependence (report 4.8) → `res_sog_dependence.json`

Input `P/legs240.jsonl`, `src == "replay"`. One leg per player-game: the rung whose side probability (`1 - pp` for "less", `pp` for "more") lies in 0.55–0.85 and is nearest 0.70. Teams within a game are told apart by the opponent index (`group_by([.g, .idx])`). Pair correlation and jackknife as in `jr` above.

### Slate exposure and Dec 26 post-mortem (report 4.9, 6.1, 6.2)

`res_slate_exposure.jsonl`: `jq -s` over `shadow_cla335_tickets.jsonl`, summing ticket stake by game and by leg per slate date. `res_dec26_postmortem.json`: `cat P/kl240.jsonl S/shadow_cla335_tickets.jsonl | jq -c -n`, joining the 21 placed Dec 26 player legs to the tracked grade on ticker plus side.

## Traps met

- A first lint version gave moneyline and puck-line legs a direction and counted ten opposed pairs on four tickets; the saved version gives them `none` and counts four.
- `map(.stake // 0) | add` on an empty selection returns null and breaks a later multiplication; wrap the sum in `(… // 0)`.
- Receipts with a null `slate_date` (three dry-run rows, no quotes) are skipped by the stage.
- Tickets placed on Dec 26 for Dec 27 games are looked up at the ticket's slate date, so the as-of row never includes a game played after placement.
- Real tickets never held two player legs in one same-defence group, so `dep_factor` above 1 is exercised only by the fixtures.
- `res_slate_exposure.jsonl` and `res_dec26_postmortem.json` were computed from the first lint output, three minutes before the direction fix. The fields they use (game, stake, mid, opposing label, S1) are the same in both versions, except that mids are now rounded to three places.
