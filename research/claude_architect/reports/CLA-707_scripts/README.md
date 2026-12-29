# CLA-707 scripts (implementation prototype, pass 2 on CLA-673)

All numbers in the report come from the inline `jq` programs below. `python3` needed approval in this runner, so `cla707_gate_v3.py` has **not been executed**. Its self-test expectations are the jq outputs.

**Inputs.** Every input is a read-only extract made by an earlier brief. No SQLite database was opened. No result for a game on or after Dec 27, 2026 was read: Dec 27–28 pools were used for quotes and clocks only. Graded panels end Dec 26.

## Files

| File | What |
|---|---|
| `cla707_gate_v3.py` | Consolidated gate prototype with `--selftest`, `--pool`, `--replay-join` and `--ticket-out`. It covers CLA-648 L0–L5, CLA-673 D1–D3, CLA-696 D5/D6 and the new CLA-707 features |
| `v3_legs.jsonl` | J1 output: 24,577 shadow leg rows, schema `cla707.gap_live.v3` (a subset of the Python fields: no `rho`, `rho_efficient` or `anchor_requotes`) |
| `f1_run_feasibility.json` | J2: largest compliant ticket per pool run (accuracy-first, multiplier-first, 26-leg cap) |
| `f2_rung_feasibility.json` | J3: relaxation ladder S0/S1/S1b/S2 per run, with a summary |
| `v1_vig_share.json` | J4: rho by action and by anchor ask cent; ticket EV variants M/A/E/T |
| `c1_high_price_calibration.json` | J5: graded tight 90–99c last pre-tip quotes, hit vs mid vs ask |
| `r1_rfq_vig_passthrough.json` | J6: RFQ fill price vs placement mids and asks, 62 pregame tickets |
| `d1_dabble16_availability.json` | J8: 16 distinct-game gate-pass legs per run |

## Programs

Each program runs as a single line in the shell. `R` = `/workspace/master-betting/research/claude_architect/reports`.

**J1. Leg gate v3** (`R/CLA-673_scripts/pool_join.jsonl` → `v3_legs.jsonl`). Rules are applied in order; the first match wins.

1. Sport not in the core 6 → BLOCK_SPORT.
2. NCAAB → BLOCK_NCAAB.
3. Null ask or bid → BLOCK_NO_QUOTE.
4. No clock source → BLOCK_NO_CLOCK.
5. Verified minutes `m0` < 2, or pool phase is live → BLOCK_INPLAY.
6. `*PROT` legs:
   - ask < 0.96 → BLOCK_PROT_UNDER_96;
   - bid < 0.30 → BLOCK_ONE_SIDED;
   - width > 4c → HOLD_REQUOTE;
   - otherwise ANCHOR_OK.
7. Any other leg with bid < 0.30 → BLOCK_ONE_SIDED.
8. Width > 4c → HOLD_WIDE.
9. Mid ≥ 0.90 → CORE_OK.
10. Game-line NO with mid ≥ 0.85 → BOOSTER_OK.
11. Otherwise BELOW_FLOOR.

The independence unit is `game_key|player` for props and `game_key|GL` for game lines.

```
jq -c 'def gl: (.lt=="spread_no" or .lt=="tail_total_no" or .lt=="game_total_no" or .lt=="team_total_no"); .sport as $sp | (if .ask!=null and .bid!=null then ((.ask+.bid)/2) else null end) as $mid | (if .prot then (.t|split("-")[2]) else "GL" end) as $pl | (if (["NBA","NFL","NHL","NCAAF","MLB","NCAAB"]|index($sp))==null then "BLOCK_SPORT" elif .sport=="NCAAB" then "BLOCK_NCAAB" elif .ask==null or .bid==null then "BLOCK_NO_QUOTE" elif .src==null then "BLOCK_NO_CLOCK" elif .m0<2 or .ph=="live" then "BLOCK_INPLAY" elif .prot then (if .ask<0.96 then "BLOCK_PROT_UNDER_96" elif .bid<0.30 then "BLOCK_ONE_SIDED" elif .w>0.0401 then "HOLD_REQUOTE" else "ANCHOR_OK" end) elif .bid<0.30 then "BLOCK_ONE_SIDED" elif .w>0.0401 then "HOLD_WIDE" elif $mid>=0.90 then "CORE_OK" elif gl and $mid>=0.85 then "BOOSTER_OK" else "BELOW_FLOOR" end) as $act | {schema:"cla707.gap_live.v3", run, ticker:.t, side:.sd, sport, leg_type:.lt, prot, ask, bid, width:.w, mid:$mid, start_source:.src, pool_phase:.ph, pool_min_to_start:.pm, verified_min_to_start:.m0, clock_disagree_min:(if .pm!=null and .m0!=null then ((.pm-.m0)*10|round/10) else null end), start_shifted:(.src=="kalshi_occurrence_minus_180"), build_window:(if .m0==null then null elif .m0<2 then "in_play" elif .m0<60 then "late" elif .m0<=720 then "preferred" else "too_early" end), game_key:.gk, indep_unit:(.gk+"|"+$pl), action:$act, l1v1_pass:(.ph=="pregame" and .pm>=1)}' R/CLA-673_scripts/pool_join.jsonl > R/CLA-707_scripts/v3_legs.jsonl
```

Sanity checks on the input: there are 0 rows with a null `m0`, 0 rows whose `w` differs from ask − bid by more than 0.0005, and 0 null quotes. So the Python port (which computes width as ask − bid) must reproduce the J1 counts exactly. Those counts are `REPLAY_COUNTS` in the self-test:

| Action | Rows |
|---|---|
| ANCHOR_OK | 931 |
| CORE_OK | 4,387 |
| BOOSTER_OK | 645 |
| HOLD_REQUOTE | 623 |
| HOLD_WIDE | 1,167 |
| BLOCK_INPLAY | 2,672 |
| BLOCK_PROT_UNDER_96 | 13,234 |
| BELOW_FLOOR | 918 |

**J2. Largest compliant ticket per run.** Take OK legs with 2 ≤ `m0` ≤ 720 and group them by unit. Pick one leg per unit:

- **A** (accuracy-first): the leg with the highest mid;
- **M** (multiplier-first): the leg with the lowest ask;
- **M26**: M sorted by ask, first 26 legs.

Report posted multiple = Π 1/ask and fair multiple = Π 1/mid.

```
jq -s -c 'def prod(f): reduce .[] as $x (1; . * ($x|f)); [ .[] | select((.action|endswith("_OK")) and .verified_min_to_start>=2 and .verified_min_to_start<=720) ] | group_by(.run) | map( . as $r | (group_by(.indep_unit) | map(max_by(.mid))) as $A | (group_by(.indep_unit) | map(min_by(.ask))) as $M | ($M|sort_by(.ask)|.[0:26]) as $M26 | {run:.[0].run, sports:(map(.sport)|unique|join("+")), n_ok_rows:length, n_units:($A|length), n_games:(map(.game_key)|unique|length), n_anchor_units:($A|map(select(.action=="ANCHOR_OK"))|length), n_gl_units:($A|map(select(.action!="ANCHOR_OK"))|length), postA:($A|prod(1/.ask)), fairA:($A|prod(1/.mid)), postM:($M|prod(1/.ask)), fairM:($M|prod(1/.mid)), postM26:($M26|prod(1/.ask)), fairM26:($M26|prod(1/.mid)), rows_all_post:(prod(1/.ask))})' R/CLA-707_scripts/v3_legs.jsonl > R/CLA-707_scripts/f1_run_feasibility.json
```

**J3. Relaxation ladder** (`f2_rung_feasibility.json`). Rows need 2 ≤ `m0` ≤ 720, two-sided quotes and bid ≥ 0.30.

- **S0:** OK legs, one per unit (min ask).
- **S1:** S0 plus HOLD_REQUOTE and HOLD_WIDE legs, as if a re-quote made them tight; one per unit.
- **S1b:** the anchors of S1 plus at most 2 game-line legs per game.
- **S2:** the anchors of S1 plus every game-line OK or HOLD_WIDE leg (no D6; one row per ticker).

The program is the J2 skeleton with the four sets built inside `group_by(.run) | map(...)`. The S1b game-line set is:

```
(map(select((.prot|not) and ((.action|endswith("_OK")) or .action=="HOLD_WIDE")))|group_by(.ticker)|map(min_by(.ask))|group_by(.game_key)|map(sort_by(.ask)|.[0:2])|flatten) as $GL2
```

The placer's posted targets come from `fast_parlay_placer.py:60` and `:487`: 50X → 110, 100X → 220, 250X → 650, 500X → 1,600, 1000X → 2,200.

**J4. Vig share** (`v1_vig_share.json`). rho = ln(ask/mid) / ln(1/ask), over OK legs in the window. Ticket variants, one leg per unit:

- **M:** min ask;
- **A:** max mid;
- **E:** min rho;
- **T:** E restricted to rho ≤ 0.15.

`ev_at_posted` = Π mid/ask. `slope_X` = Σ ln EV / Σ ln posted across runs with ≥ 20 units.

**J5. High-price calibration** (`R/CLA-648_scripts/hz648.jsonl`). Filter: `h=="L"` (last pre-tip quote), 0.90 ≤ ask < 1, bid ≥ 0.30, width ≤ 4c, graded. z is game-clustered: Σ(y − p) / √Σ_g(Σ_g(y − p))². Brier is computed for p = mid and for p = ask. Results are split by ask cent, by half (H1 ≤ Dec 16) and sport, and by width.

**J6. RFQ vig pass-through.** Run `cat R/CLA-641_scripts/fills_rows.jsonl R/CLA-641_scripts/pl_join.jsonl | jq -s`:

- Join fills (`mve`) to placement legs (`tk`).
- Keep tickets where every leg has a placement mid `mnow`.
- x = Σ ln ask − Σ ln mid (the quote vig); y = ln P − Σ ln mid (fill price over fair).
- Fit OLS y = a + b·x and report SE(b).

**J7. Same-game game-line pairs** (`R/CLA-641_scripts/tl_lead.jsonl`). Filter: unique graded non-PROT, non-NCAAB game-line legs (series matching SPREAD, TOTAL or GAME) with ask ≥ 0.85.

- Form every pair within a game.
- Compare the joint hit with Π ask.
- The z statistic is game-clustered on (y1·y2 − a1·a2).

Result:

| Cut | Pairs | Games | Joint hit | Π ask |
|---|---|---|---|---|
| All | 722 | 39 | 85.9% | 78.5% |
| H1 | 162 | — | 99.4% | 81.2% |
| H2 | 560 | — | 82.0% | 77.7% |

- Game-clustered z = 0.98.
- Both legs missed in 11 pairs, against 9.5 expected under independence at the asks.
- By sport: NBA 669 pairs in 20 games; NFL 26 pairs in 3 games; NHL 27 pairs in 16 games.

**J8. Dabble-16 availability** (`d1_dabble16_availability.json`). For each run, take OK legs in the window and find the best-mid leg per game (per_game = 1), or the best two units per game (per_game = 2). A run "has a 16" if it has ≥ 16 such legs. Report the expected hits and Π mid of the top 16.

## Prototype

```
python3 -I cla707_gate_v3.py --selftest          # expect PASS (also replays pool_join and checks REPLAY_COUNTS)
python3 -I cla707_gate_v3.py --replay-join ../CLA-673_scripts/pool_join.jsonl --out /tmp/v3.jsonl --ticket-out /tmp/v3_tickets.jsonl
python3 -I cla707_gate_v3.py --pool /workspace/master-betting/data/prewarm_pool/latest_pool.json --out /tmp/v3_latest.jsonl
```

The `--pool` reader shifts `kalshi_occurrence_datetime(unreliable)` starts back by 180 min. That is the CLA-673 D1 fix, which production `prewarm_pool.py:1160-1166` still only labels.
