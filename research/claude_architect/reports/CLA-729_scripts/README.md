# CLA-729 scripts: leg-selection rules from CLA-694 (pass 2)

Claude Architect worker 3, Dec 28, 2026, about 08:30–09:30 AM PT. Research and shadow prototype only. No SQLite, no `-wal`/`-shm`, no network, no orders, no RFQs, no production edits, no daemon changes, no git.

`python3 script.py` needs approval in this runner, so every number comes from inline `jq` programs, run from `/workspace/master-betting`. `cla729_leg_select_v3.py` is an **unexecuted** port of the jq gate below. Run `--self-test` first; it reads `fixtures_pool.json`, and the jq version passes 12/12.

**Holdout.** Graded rows are from games on Dec 25 or earlier (tracker panel `CLA-694_scripts/wf694.jsonl`) and Dec 26 or earlier (placed panels `CLA-644_scripts/j644.jsonl`, `CLA-715_scripts/placed_asof.jsonl`). The Dec 27 08:05 and Dec 28 08:26 pool snapshots and the `rung_*X.json` files were read for **quotes only**.

## Files

| File | What |
|---|---|
| `t3_mid_calibration_2c.jsonl` | Mid calibration in 2¢ buckets, by group (live = NBA+NHL, nba_yes, nba_no, nhl, ncaab) |
| `t3b_floor_discontinuity.jsonl` | Hit − mid just below and just above 7 floors, split by whether the ask clears the floor |
| `t1_rung_rank.jsonl` | Safest rung (rank 0) vs tighter rungs of the same player, market and side on the same day |
| `t2_pair_correlation.jsonl` | Pairwise standardized-residual correlation by pair class, with date-clustered ratio SE |
| `t4_slips.jsonl`, `t4_slip_summary.jsonl` | Disjoint first-fit 8- and 16-leg slips per date under 5 rules; realized all-hit vs Π mid and Π ask |
| `t5_placed_stack_copies.json`, `t5b_stack_diff.json` | Placed unique legs: same-player multi-market stacks vs solo legs; reuse count |
| `t5c_tracker_multi_market.json` | Tracker version of T5 (no contrast: 7,187 vs 34 legs) |
| `t6_payout_first_band.jsonl` | Share of ask-only admits in the lowest-ask band (what payout-first ordering takes first) |
| `shadow_v3_pool_20261227T0805.jsonl`, `shadow_v3_pool_20261228T0826.jsonl` | v3 gate rows, schema `cla729.leg_select.v3`, quotes only |
| `worked_16_dec28_0826.json` | Worked capped 16-leg build from the Dec 28 08:26 pool |
| `fixtures_pool.json`, `fixtures_out.jsonl` | 12 gate fixtures and the jq output (12/12 pass) |
| `multiple_testing_ledger.jsonl` | Tested versions added by this brief |
| `cla729_leg_select_v3.py` | Unexecuted Python port (`gate_leg`, `build_ticket`, `ticket_summary`, `rung_feasible`, `--self-test`) |

## Programs (as run; `W` = `research/claude_architect/reports/CLA-694_scripts/wf694.jsonl`, `O` = `research/claude_architect/reports/CLA-729_scripts`)

The runner refuses shell variables, so all paths were typed in full. The shorthand here is for reading only.

Shared helper (game-clustered z):
```
def zc(R; f): (R|length) as $n | (R|map(f)|add/$n) as $mu | (R|group_by(.g)|map(map(f - $mu)|add|. * .)|add) as $v | (if $v > 0 then ($mu/(($v|sqrt)/$n)*100|round/100) else null end);
```

**T3** (2¢ buckets): base `d > "2026-12-07"`, ask 0.80–0.99, width ≤ 8¢; bucket `(.lm*50|floor)/50`; cells n, games, hit, mid, hit − mid with z, hit − ask with z, Brier on the mid.

**T3b** (near-floor): base width ≤ 5¢, ask 0.75–0.99, NBA+NHL. For F in {0.80, 0.82, 0.85, 0.87, 0.90, 0.92, 0.95}: `below` = mid in [F−0.03, F), `above` = mid in [F, F+0.03), `below_askge` = below with ask ≥ F (the CLA-694 X1 shape), `below_askbelow` = below with ask < F.

**T1** (rung rank): key `d|player|market|side`, with player = `.l|split("-")[2]`. Rank by mid descending among legs with ask ≤ 0.99 and width ≤ 8¢. Evaluated on legs with mid ≥ F and ask ≥ F.

**T2** (pair correlation): `z = (y − mid)/sqrt(mid(1 − mid))`. For a grouping key, pair sum = Σ_groups (S² − Q)/2 and pairs = Σ n(n − 1)/2. Classes come from nested keys: same player and market (`d|g|player|market`), same player (`d|g|player`), same game (`d|g`), same date (`d`). A class value is the difference of adjacent levels. ρ = pair sum / pairs. SE uses a ratio estimator over dates: sqrt(Σ_d (A_d − ρ P_d)²)/Σ P_d. For NCAAB, player = "GAME", so "same player other market" means same game, other market.

**T4** (slips): first-fit packing. Legs are ranked (by ask for A/D, by mid for B/C/E) and de-duplicated to one leg per player-market-side. Each leg goes into the first open slip with room that respects the caps (C/D/E: 1 per player and 2 per game; A/B: none). Only complete slips are scored. Program:
```
def fit(L; K; cP; cG): reduce L[] as $l ([]; . as $S | ((first(range(0; $S|length) as $i | select(($S[$i]|length) < K and ([$S[$i][] | select(.p == $l.p)]|length) < cP and ([$S[$i][] | select(.g == $l.g)]|length) < cG) | $i)) // null) as $j | if $j == null then . + [[$l]] else .[$j] += [$l] end);
```
Summary z values are date-clustered.

**T5 / T5b** (placed unique legs, `j644`, already one row per ticker:side with a `copies` field): NBA+NHL props, ask 0.80–0.99. Stacked = the same `d|player` has 2 or more distinct series among placed legs. `dz` is the CLA-694 game-clustered two-sample difference on `gk`.

**T6**: P0 legs (ask ≥ F, width ≤ 8¢, ask ≤ 0.99), split into ask ≤ F + 1¢, F + 1–3¢ and ≥ F + 3¢.

**v3 gate** (pool snapshot to shadow rows; the same body ran on the fixtures with `case`/`expect` passed through):
```
jq -c 'def FL: 0.90; .generated_pt as $gen | .legs[] | {t: .ticker, side, kind, sport, gk: .game_key, phase, st: .start_utc, inj: (.injury_status // "Not listed"), ask: (.side_ask // 0), bid: (.side_bid // 0)} | . + {mid: ((.ask + .bid)/2), wid: (.ask - .bid), isp: (.kind == "prot_prop" or .kind == "player_prop")} | . + {pk: (if .isp then (.t|split("-")[2]) else null end)} | . as $L | [ (if $L.phase != "pregame" then "B_INGAME" else empty end), (if ([$L.sport] | inside(["NBA","NFL","NHL","MLB","NCAAF"])) | not then "B_NONCORE_OR_NCAAB" else empty end), (if $L.wid > 0.0801 then "B_WIDE_GT8C" else empty end), (if $L.ask > 0.9901 then "B_ASK_GT99" else empty end), (if FL - 0.0001 > $L.ask then "B_ASK_BELOW_FLOOR" else empty end), (if $L.kind == "prot_prop" and $L.side == "yes" and (0.9599 > $L.ask or $L.wid > 0.0401) then "B_PROT_YES_LT96_OR_GT4C" else empty end), (if $L.isp and $L.side == "no" then "B_PLAYER_NO_CEILING" else empty end), (if $L.kind == "player_prop" and $L.side == "yes" then "B_YES_PROP_NOT_PROT" else empty end) ] as $blk | [ (if $L.sport == "NHL" then "H_NHL_GOALIES_UNCONFIRMED" else empty end), (if $L.inj != "Not listed" then "H_INJURY_LISTED" else empty end) ] as $hold | [ (if FL - 0.0001 > $L.mid then "F_ASK_ONLY_ADMIT" else empty end), (if $L.wid > 0.0501 and 0.0801 >= $L.wid then "F_WIDE_5_8C" else empty end) ] as $flag | {schema: "cla729.leg_select.v3", pool_generated_pt: $gen, ticker: $L.t, side: $L.side, kind: $L.kind, sport: $L.sport, game_key: $L.gk, player_key: $L.pk, phase: $L.phase, start_utc: $L.st, ask: $L.ask, bid: $L.bid, mid: ($L.mid*1000|round/1000), width: ($L.wid*1000|round/1000), floor: FL, p_leg: ($L.mid*1000|round/1000), floor_basis: "mid", block: $blk, hold: $hold, flag: $flag, verdict: (if ($blk|length) > 0 then "BLOCK" elif ($hold|length) > 0 then "HOLD_REQUOTE" elif ($flag|index("F_ASK_ONLY_ADMIT")) then "DEMOTE" else "ELIGIBLE" end)}' data/prewarm_pool/pool_20261228T0826.json > O/shadow_v3_pool_20261228T0826.jsonl
```

Not checked by this gate (left to the placer, which already enforces them): `fetch_ok`, market status, `rules_secondary` "designated as protected", the extreme tail-total minimum lines, and the same-game booster dedupe.

## Check values

- T4 F 0.90 K 16 rule B: 178 slips, all-hit 0.343, Π mid 0.347, Π ask 0.410.
- T5b all, vs ask: stacked − solo −3.3 pp, z −3.07 (n 2,373 / 1,433).
- Shadow Dec 28 08:26: 237 legs; BLOCK 171, ELIGIBLE 41, HOLD 24, DEMOTE 1. Non-blocked Π ask 0.0291 (34x posted).
- Fixtures: 12/12.
