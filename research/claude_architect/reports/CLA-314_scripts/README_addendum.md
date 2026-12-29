# CLA-314 scripts: addendum (programs run after the README was written)

Written 2026-12-27 (PT) by the main thread. The README was written by a fork that could only see commands run before it was launched. These five programs ran afterwards. All are `jq`, run inline from the repository root. None reads an outcome for a game on or after 2026-12-27: P19–P21 read the 8:05 AM PT pre-game pool and the shadow rows; P22–P23 read the ticket receipts, which hold quotes and model fields only.

## Golden values

- P19: vetoed legs asking 0.90+: 27 legs, 22 player-games, 14 offenses; mean ask 0.921, mid 0.897, lookup 0.785; 23 on Dec 27 games, 4 on the Dec 28 game.
- P20: pool generated `2026-12-27T08:05:23-08:00`; 99 NFL receiving legs, all `prot_yes_floor`; `prob_source` is `model` on 91 and `NO_MODEL_P` on 8 (the running backs); `rank_p` equals the ask only on those 8.
- P21: 91 modelled legs: mean ask 0.877, `model_p` 0.848, `rank_p` 0.862, lookup 0.772. The 28 asking 0.90+: ask 0.921, mid 0.897, `model_p` 0.856, lookup 0.791; none has `model_p` ≥ 0.96; 2 have `model_p` ≥ ask. `rank_p` is the average of `model_p` and the ask (0.925 and 0.94 give 0.9325). Correlation of `model_p` with the lookup: 0.218.
- P22: 28 receipts for slate 2026-12-27; each leg carries `side_ask`, `side_bid`, `model_p`, `best_p`, `rank_p`, `player_key`, `player_team`, `rules_secondary` (the Protected contract text). `player_team` shows the prefix fault (`LVT` for a Las Vegas player in `TENLV`).
- P23: 20 of 28 tickets carry an NFL receiving leg ($53.913 of $80.88 staked); 92 ticket-legs, 26 unique, 16 players; all YES, all Protected. Unique-leg decisions: VETO 16, REVIEW 1, PASS_THROUGH 4, not in the 8:05 pool 5. Means: ask 0.900, `model_p` 0.843 (22 legs), lookup 0.756 (17 legs). Tickets with two legs on one player 1; with two or more on one offense 16 (largest 3). Most-copied leg: Parker Washington 25+ yards on 14 tickets. Tickets per offense: JAX 14, DAL 9, TEN 9, KC 8, LV 6.

## Programs

`D` stands for `research/claude_architect/reports/CLA-314_scripts`; the paths were typed in full when run.

### P19. Sealed forward summary of vetoed legs asking 0.90+

```
jq -s -c 'map(select(.decision == "VETO" and .ask >= 0.90)) | {n: length, player_games: (map(.caps.player_key) | unique | length), team_games: (map(.caps.offense_key) | unique | length), ask_mean: ((map(.ask) | add) / length * 1000 | round / 1000), mid_mean: ((map(.mid) | add) / length * 1000 | round / 1000), q_mean: ((map(.q_vol) | add) / length * 1000 | round / 1000), dec27: (map(select(.game_key | startswith("26DEC27"))) | length), dec28: (map(select(.game_key | startswith("26DEC28"))) | length)}' D/shadow_legrules_dec27_0805.jsonl
```

### P20. How the pool labels NFL receiving legs

```
jq -c '{generated_pt, nflrec: ([.legs[] | select(.ticker | test("NFLREC"))] | {n: length, prob_source: (group_by(.prob_source) | map([.[0].prob_source, length])), rank_eq_ask: (map(select(.rank_p == .side_ask)) | length), kinds: (group_by(.leg_type) | map([.[0].leg_type, length]))})}' data/prewarm_pool/pool_20261227T0805.json
```

### P21. Production model against the ask and the lookup

```
cat D/shadow_legrules_dec27_0805.jsonl data/prewarm_pool/pool_20261227T0805.json | jq -s -c 'def r3: (. * 1000 | round / 1000); (map(select(.schema != null)) | reduce .[] as $s ({}; .[$s.ticker] = $s)) as $S | (.[] | select(.legs != null) | .legs | map(select((.ticker | test("NFLREC")) and .prob_source == "model"))) as $P | {n: ($P | length), all: {ask: (($P | map(.side_ask) | add) / ($P | length) | r3), best_p: (($P | map(.best_p) | add) / ($P | length) | r3), rank_p: (($P | map(.rank_p) | add) / ($P | length) | r3), q: (($P | map($S[.ticker].q_vol) | map(select(. != null)) | add) / ($P | map($S[.ticker].q_vol) | map(select(. != null)) | length) | r3)}, ask90: ($P | map(select(.side_ask >= 0.90)) | {n: length, ask: ((map(.side_ask) | add) / length | r3), mid: ((map((.side_ask + .side_bid) / 2) | add) / length | r3), best_p: ((map(.best_p) | add) / length | r3), q: ((map($S[.ticker].q_vol) | add) / length | r3), best_ge_96: (map(select(.best_p >= 0.96)) | length), best_ge_ask: (map(select(.best_p >= .side_ask)) | length)}), rows: ($P | map(select(.side_ask >= 0.93)) | map([.player, .rung, .side_ask, .side_bid, (.best_p | r3), (.rank_p | r3), $S[.ticker].vol4, $S[.ticker].q_vol])), corr_inputs: ($P | map(select($S[.ticker].q_vol != null)) | (map(.best_p) | add / length) as $mb | (map($S[.ticker].q_vol) | add / length) as $mq | {r_best_q: ((map((.best_p - $mb) * ($S[.ticker].q_vol - $mq)) | add) / ((map((.best_p - $mb) * (.best_p - $mb)) | add) * (map(($S[.ticker].q_vol - $mq) * ($S[.ticker].q_vol - $mq)) | add) | sqrt) | r3)})}'
```

The run also printed the key names and one sample leg; that part is omitted here.

### P22. Receipt layout

```
cat data/real_bets/2026-12-27_D27_PROT_A_100X.json | jq -c '{keys: keys, legs_n: (.legs | length), leg_keys: (.legs[0] | keys), sample: ([.legs[] | select((.ticker // "") | test("NFLREC"))] | .[0])}'
```

### P23. Pre-bet lint of the Dec 27 tickets

```
cat D/shadow_legrules_dec27_0805.jsonl data/real_bets/2026-12-27_*.json | jq -s -c 'def r3: (. * 1000 | round / 1000); (map(select(.schema != null)) | reduce .[] as $s ({}; .[$s.ticker] = $s)) as $S | (map(select(.legs != null and .schema == null)) | map({tag: (.tag // .ticket // .ticket_id), mult: .target_multiple, stake: (.stake // .requested_stake), n_legs: (.legs | length), rec: (.legs | map(select((.ticker // "") | test("NFLREC")) | . as $l | $S[$l.ticker] as $s | {tk: $l.ticker, pk: $l.player_key, pl: $l.player, side: $l.side, prot: ($l.ticker | test("PROT")), ask: $l.side_ask, model_p: $l.model_p, gk: $l.game_key, tm: ($s.team // null), dec: ($s.decision // "NOT_IN_0805_POOL"), q: ($s.q_vol // null), vol4: ($s.vol4 // null)}))})) as $T | ($T | map(select((.rec | length) > 0))) as $R | ($R | map(.rec[]) ) as $L | ($L | unique_by(.tk)) as $U | {tickets: ($T | length), tickets_with_rec: ($R | length), stake_all: ($T | map(.stake) | add | r3), stake_with_rec: ($R | map(.stake) | add | r3), rec_ticket_legs: ($L | length), unique_rec_legs: ($U | length), unique_players: ($U | map(.pk) | unique | length), sides: ($U | group_by(.side) | map([.[0].side, length])), non_prot_yes: ($U | map(select(.side == "yes" and (.prot | not))) | length), decisions_unique: ($U | group_by(.dec) | map([.[0].dec, length])), unique_means: {ask: (($U | map(.ask) | add) / ($U | length) | r3), model_p: (($U | map(select(.model_p != null) | .model_p)) | if length > 0 then (add / length | r3) else null end), model_n: ($U | map(select(.model_p != null)) | length), q: (($U | map(select(.q != null) | .q)) | if length > 0 then (add / length | r3) else null end), q_n: ($U | map(select(.q != null)) | length), vol4: (($U | map(select(.vol4 != null) | .vol4)) | if length > 0 then (add / length | r3) else null end)}, per_ticket: {rec_legs_dist: ($R | map(.rec | length) | group_by(.) | map([.[0], length])), E1_same_player: ($R | map(select((.rec | group_by(.pk) | map(length) | max) >= 2)) | length), E2_same_offense: ($R | map(select(((.rec | map(select(.tm != null)) | group_by(.gk + "|" + .tm) | map(length) | max) // 0) >= 2)) | length), max_same_offense: ($R | map((.rec | map(select(.tm != null)) | group_by(.gk + "|" + .tm) | map(length) | max) // 0) | max)}, wave: {copies_per_leg_top: ($L | group_by(.tk) | map({tk: .[0].tk, pl: .[0].pl, n: length, ask: .[0].ask, model_p: .[0].model_p, q: .[0].q, vol4: .[0].vol4}) | sort_by(0 - .n) | .[0:6]), copies_per_player_dist: ($L | group_by(.pk) | map(map(.tk) | length) | group_by(.) | map([.[0], length])), tickets_per_offense_top: ([$R[] | . as $t | ($t.rec | map(select(.tm != null) | .gk + "|" + .tm) | unique | .[]) ] | group_by(.) | map([.[0], length]) | sort_by(0 - .[1]) | .[0:5]), stake_on_top_offense: null}, pass_gate: ($U | map(select(.dec == "INCLUDE" or .dec == "REVIEW")) | map([.pl, .tk, .ask, .q]))}' > D/d27_ticket_prebet_lint.json
```

Notes on P23:

- The offense comes from the shadow row's team, joined by ticker, so the receipts' `player_team` prefix fault does not enter. Legs with no shadow row (running backs and the 5 legs not in the 8:05 pool) are left out of the offense counts, so `E2_same_offense` is a lower bound.
- `copies_per_player_dist` counts ticket-legs per player, not tickets.
- `stake_on_top_offense` was left unset.
- Ask and `model_p` are as recorded on the receipt at placement, which is later than the 8:05 pool (Meyers 2+ receptions: 0.91 on the receipts, 0.93 in the pool).
