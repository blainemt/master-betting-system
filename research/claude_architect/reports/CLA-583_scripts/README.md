# CLA-583 scripts and outputs

Follow-through on CLA-545 (cross-sport transfer of "By series, Dec 26 (tight liquidity)"). Written 2026-12-28 by Claude Architect worker 7. Research only.

**Runner notes.** `python3 <script>` was refused, and so were `jq -f`/`--from-file` and `jq -L` ("dangerous flags"). Every number came from inline `jq -s` programs, run from `research/claude_architect/reports/`. `cla583_dependence_stage.py` is a port of the shadow stage and has **not been executed**. No SQLite, no Dec 27+ results, no RFQs and no production edits.

**Inputs (read-only):**
- `../CLA-264_scripts/panel_cls.jsonl`: 32,368 graded tracker legs, Dec 3–26. Fields: `l` (ticker:side), `se`, `sd`, `sp`, `d`, `g` (game), `a`, `b`, `w` (width in cents), `mid`, `qc`, `y`, `ent` (game|player), `lead` (minutes from last quote to start).
- `../CLA-453_scripts/legs453.jsonl`: 10,953 graded placed legs, Dec 3–26, with the placement quote and the `ticket`, `unit`, `game` fields.
- `../CLA-545_scripts/shadow_cla545_2026-12-27.jsonl`: Dec 27 quotes to 8:15 AM PT, **ungraded**.

**Shared jq definitions** (pasted at the start of each program):
```
def r(n): (. * pow(10; n) | round) / pow(10; n);
def cl(f): (map(f)|add/length) as $m | length as $n | (group_by(.g)|map((map(f - $m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n, games:(group_by(.g)|length), mean:$m, se:$se, z:($m/$se)};
def fitk: (map((.y - .a)*(.w/100))|add) as $sxy | (map((.w/100)*(.w/100))|add) as $sxx | (-$sxy/$sxx);   # p = ask - k*width
def team($gk; $pc): ($gk[7:]) as $T | ([4,3,2] | map($pc[0:.]) | map(select(. as $t | ($T|startswith($t)) or ($T|endswith($t)))) | first) // null;
```
Trap: `def team(gk; pc)` with filter parameters, not `$` parameters, re-evaluates `pc` against the inner input and fails with "Cannot index number with unit". Bind the parameters as `$vars`.

In-band universe: `b >= 0.30`, `0.80 <= a <= 0.98`, width not null. Game-clustered SE throughout.

| File | Program (summary) | Check values |
|---|---|---|
| `t2_loso_width_law.json` | Leave one sport out: fit k on the other two sports (all widths; ≤7c and 8c+ fitted separately), score the held-out sport against the mid (k = 0.5) and the ask (k = 0) | NBA held out: k_train 0.312, k2 − mid z 0.01. NCAAB: k_train 0.438, k1 − mid z −1.74. NHL: k_train 0.329, k1 − mid z 0.58 |
| `t2b_chrono_width_law.json` | Chronological: fit k on all sports with dates before the test date, test dates Dec 10–26 | 14,879 test legs over 15 dates; k 0.235–0.413; pooled k1 − mid Brier +0.000009 (z 0.17); ask − mid +0.000226 (z 1.48); NBA ask − mid z 1.97 |
| `t3_lead_time_by_sport.json` | TIGHT legs by lead bucket (<30, 30–90, 90–360, 360+ min, null) | NBA 360+ gap vs mid −1.61 (z −0.97); NCAAB 360+ +1.25 (0.95); NHL 30–90 +2.01 (1.52) |
| `t4_no_by_strike.json` | TIGHT NO legs by series and strike (last ticker segment), cells of at least 40 legs | KXNHLPTS strike 2: n 1,301, hit 89.3, mid 86.8, z 2.28; strike 3: n 274, −1.51 |
| `t4b_nhl_pts2_no_stability.json` | NHL 2+ points NO tight: halves, weeks, bands, one per game | Halves +2.02 / +3.65; four weeks +0.97 / +4.06 / +4.32 / +2.15; 85–90c band −0.44 |
| `t5_nhl_poisson_ladder.json` | Poisson-implied P(<2) from the 1+ rung NO mid, compared with the 2+ rung | 61 pairs; Brier mid 0.01934, Poisson 0.02062; too small |
| `t6_design_effect_tracker.json` | Design effect and ICC of (y − mid), TIGHT legs | NBA 1.34, or 0.98 with one leg per player; NCAAB 2.11; NHL 1.79 (ICC 0.059) |
| `t7_same_game_pairs.json` | All different-entity same-game pairs, highest-mid leg per entity | NHL residual cov z 4.58; NBA −0.31 |
| `t7b_pairs_team_split.json` | The same, split into teammates and opponents (team parsed from the game key) | NHL teammates corr 0.1296, z 4.58, both-miss lift 1.63; opponents −0.0097; NBA teammates 0.0058, opponents −0.0093 |
| `t8_ticket_mix_calibration.json` | Placed tickets whose legs all have a mid, grouped by sport mix: observed misses and clean tickets against expectations at the mid and at the ask | 223 tickets; observed misses 1,321, mid 1,270.5, ask 1,105.7; clean 1 against 4.66 (mid) and 5.78 (ask) |
| `t8b_placed_by_sport_ticket_weighted.json` | Placed misses against the mid by sport, ticket-weighted and per unique leg | NBA ticket-weighted 804 vs 757.1 at the mid, unique 385 vs 405.5; NHL 251 vs 309.5 (ask 245.4) |
| `t9_placed_nhl_teammate_units.json` | Ticket × team units with 2+ NHL teammate points legs | 187 units; any miss 52 (67.38 expected if independent at the mid); 2+ misses 14 (9.86 expected) |
| `t10_placed_teammate_pairs_by_sport.json` | Unique placed legs: same-game pairs, teammates and opponents | NHL teammates 0.109 (z 2.42); NBA −0.022; NFL 0.079 (9 games) |
| `shadow_cla583_2026-12-27.jsonl` | Stage over the CLA-545 Dec 27 rows (program below) | 1,883 rows; NHL PTS2 flags 65, teammate stack 46; NFL stack watch 52 |
| `shadow_cla583_summary_2026-12-27.json` | Per-sport counts | NHL 13 game × team units with 2 or more tight 85c+ players, at most 6 players |
| `cla583_dependence_stage.py` | Python port of the stage plus `ticket_clean_p` | Not executed |

**Stage program (step 1, the tags).** It writes `shadow_cla583_2026-12-27.jsonl` from the CLA-545 rows:
```
jq -s -c 'def team(gk; pc): ... ; map(. as $r | ($r.ticker|split("-")) as $p | (($r.family // "") == "PLAYER_PROP" or (($r.series // "")|test("PTS|REB|AST|3PT|REC|RSH|PASS|TD"))) as $isprop | ($p|last|tonumber? // null) as $k | ... $r + {schema:"cla583.xsport_quote_dependence.v1", strike:$k, player_code, team, teammate_unit, coupling_class, rho_teammate, rho_opponent, needs_no_leg_gate}) | ... | .[]'
```
- The ticker's third segment is the player code.
- `coupling_class` is one of `NHL_TEAMMATE_SCORING` (KXNHLPTS), `NBA_PROP_INDEPENDENT`, `FOOTBALL_SAME_TEAM_UNTESTED`, `MLB_RUN_EVENT_UNTESTED` or `GAME_LINE`.
- Step 1 used filter parameters in `team`. That worked here only because `game_key` and the player code came from `$r` and `$p`. Use `$` parameters in new code.

**Stage program (step 2, the counts and flags).**
- `teammate_unit_tight85_count` is the number of **distinct players** in the unit (game|team) with a TIGHT quote and `p_use` ≥ 0.85.
- Flags:
  - `S583_NHL_PTS2_NO_TIGHT`: KXNHLPTS, NO, strike 2, TIGHT.
  - `S583_NHL_TEAMMATE_STACK`: NHL points, count ≥ 2, the leg itself TIGHT at 85c+.
  - `S583_FOOTBALL_TEAMMATE_STACK_WATCH`: the same test for NFL/NCAAF props.
- Step 2 was run as a second `jq -s` pass and written over the file atomically with a temporary file and `mv`.
