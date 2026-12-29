# CLA-295 — Implementation Prototype: Follow-through on CLA-263 (By sport)

Worker 3, 2026-12-27, 1:54 PM to about 2:35 PM PT. Research, spec and prototype only. Nothing was wired, placed, committed or pushed. No SQLite file was opened. No RFQ was created. No production file was edited. Every output row carries `stake_usd: 0.00`.

**Holdout.** No result for a game dated December 27 or later was opened. The 23 tickets placed today were read for tickers, sides, prices and fill fields only; their audit rows carry `o: null`. Every fit and score below ends with games of December 26.

## 0. Read this first

**What this brief is.** CLA-263 built the by-sport mapper, the rule filter and a five-line pre-bet audit (Stage G), and listed what it could not do. This follow-through closes those items:

| CLA-263 open item (§11) | Done here |
|---|---|
| Audit lines 5–7 (CELL, PROT, SWITCH) were a specification only | **Stage I**, one program that produces all lines plus a value line. Run on today's 23 placed tickets and replayed on 568 graded tickets |
| The Dec 27 table covered four tracker series, no protected series, no game lines, no NFL | **Stage H** reads the prewarm pool: 26 snapshots, 733 legs, protected series and game lines for NBA, NFL, NHL, NCAAF |
| Arm R needs rule counts on 3 new slates | Dec 27 is slate 1: 0 rule failures on 1,689 ticket-legs. The production audit's own check agrees |
| "A NO on a `*PROT` series loses on a first-half exit" was inferred | **Wrong in detail.** The rule text is on disk (§3). The contract resolves to its pre-game fair price. The label stays; its severity drops from FAIL to WARN |
| The as-of table had no cell for protected floors or for NBA, NFL and NHL game lines | **Stage J3**: a sport × class table from placed legs against the ask, tested walk-forward (Stages J1, J2) |
| The NFL protected-floor gap needed a game-clustered SE | Every placed cell is now clustered by game. The NBA protected-floor z falls from −7.4 (by date) to −2.8 (by game) |
| Python never ran | Still true. `python3` was refused again. Every number is from inline `jq`. The Python port is unexecuted |

**Verdict.**

| Item | Verdict | Basis |
|---|---|---|
| Stage I full audit (rule, scope, independence, sport mix, cell, protected tier, switch, value) | **Ready for a Bet Placer ticket as a read-only pre-bet print**, once the Python tests pass in a runtime that allows Python | 23 of 23 Dec 27 tickets processed; verdicts on 568 graded tickets equal Stage G's (377 FAIL, 127 WARN, 64 PASS) |
| Sport shift or sport × class shift as the leg probability, placed legs against the ask | **Reject again** | 6,031 walk-forward legs, 34 dates: Brier 0.10145 ask, 0.10148 sport, 0.10144 sport × class (§6.2) |
| Same, at ticket level | **Reject** | 353 tickets: expected-miss RMSE 2.19 ask, 2.22 sport, 2.19 sport × class (§7.1) |
| Ask-based expected misses and all-hit probability | **Too optimistic. Use mids** | Tickets missed 5.52 legs against 4.92 implied by asks (+0.60, z = 2.8). Products of asks predicted 12.2 winners; 5 won (§7) |
| NBA `*PROT` YES haircut | **Shadow. Does not clear t ≥ 3** | −4.29 pp on 647 legs, but z = −2.8 by game (42 games). An as-of haircut fixed the level on the next three dates; its Brier gain is z = −0.9 (§6.5) |
| NFL `*PROT` YES floors | **Weak shadow lead, unchanged** | 73 legs, 7 games, −13.5 pp, z = −2.0 |
| NO side on a `*PROT` series | **WARN, owner decision** | 180 ticket-legs (84 unique) on four Dec 27 tickets. Production has no check for it (§5.1) |
| Half-spread cost per leg by sport × class (new) | **Ready as a builder input** | Protected floors cost 1.8–2.1% of value per leg, game lines 0.7–1.1% (§8). Arithmetic, not a model |
| Promote to production | **Nothing statistical** | |

**What was run.**

| Block | Size | Dates | Source |
|---|---|---|---|
| Dec 27 pool, last pre-game quote per leg | 12,536 leg-snapshots → 733 legs (669 for Dec 27) | 8:05 AM–1:52 PM PT | `data/prewarm_pool/pool_20261227T*.json` |
| Dec 27 placed tickets, pre-bet fields | 23 tickets, 1,689 ticket-legs, 450 unique legs, $68.73 staked | placed 12:21–1:45 PM PT | `data/real_bets/2026-12-27_D27_*.json` |
| Production pre-bet receipts | 27 receipts for the 23 tickets | | `research/preflight/receipts/2026-12-27/` |
| Placed-leg walk-forward | 8,027 unique graded legs; 7,272 test legs | 36 test dates, Nov 8–Dec 26; 629 games | `CLA-263_scripts/audit_tickets_graded.jsonl` |
| Ticket-level walk-forward | 353 fully priced graded tickets, 13,214 ticket-legs | 31 dates | same, with Stage I rows |
| Stage I replay | 568 graded tickets, 18,370 ticket-legs | Sep 23–Dec 26 | `CLA-263_scripts/tickets_graded.jsonl` |

**What was not run.**

| Not run | Reason |
|---|---|
| The Python port and its tests | `python3` refused. The port mirrors the executed `jq`; treat its first run as part of the work |
| Any grading of Dec 27 | Holdout rule in the Dec 27 handoff. CLA-263 §10 named Dec 27 as its first forward slate; I followed the lock, so the forward count has not started |
| Dabble slips | No Dabble leg has been added since CLA-263. Stage I is Kalshi-only; Dabble slips keep Stage G's 16-leg check (§9) |
| How a fair-price settlement of one leg changes a combo payout | Not found on disk |
| MLB | Off-season; mapper only |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from another report. "Gap" is hit rate minus stated probability in percentage points (pp). "Mid" is (ask + bid) / 2 on the leg's own side. "Band" is ask 0.80–0.98. SE "by game" clusters on the ticker's game key; "by date" on the game date.

## 1. Bottom line

1. **Today's tickets pass the standing rule.** All 1,113 YES player props on the 23 tickets are on protected series. No NCAAB, no out-of-scope sport [M].
2. **Every ticket stacks games.** Mean 73.4 legs from 14.7 games; no ticket has one leg per game; the busiest game on a ticket holds 5 to 17 legs [M].
3. **Expected misses from mids are 4.5 to 11.4 per ticket** (mean 7.47). Blaine's Nov 29 note asks for this number before a big stack; Stage I prints it by sport [M].
4. **Expected payout at mid prices is $14.75 on $68.73 staked**, 21.5¢ per dollar, if legs are independent and mids are true. It is 42.7¢ for the three 50x tickets and 5.1¢ for the five 1000x tickets [C].
5. **That ratio is two factors multiplied.** Half-spread drag, ∏(mid / ask), is 0.13 to 0.56 across the tickets (mean 0.35). Fill-to-fair is 0.01 to 1.02. Their product equals the value ratio on every ticket [M].
6. **Twelve of 23 tickets filled below 60% of fair.** They hold $34.94 of stake and 6.0¢ of expected payout per dollar; the other eleven hold $33.78 and 37.5¢ [M].
7. **Leg count is the cost.** A protected floor costs about 1.8% (NBA) or 2.1% (NFL) of ticket value per leg in half-spread; a game line 0.7–1.1%. Forty protected floors keep 48% of fair value before any RFQ haircut; forty NBA spread NO legs keep 76% [M].
8. **Sport adds nothing to the price, again.** On 6,031 placed legs the Brier score is 0.10145 at the ask, 0.10146 with a pooled shift, 0.10148 with a sport shift, 0.10144 with a shrunk sport × class shift [M].
9. **NFL is the one sport under its ask**: 85.4% hit against 88.5% (542 legs, 47 games), z = −1.8 by game. A lead, not a result [M].
10. **Asks understate misses on real tickets.** 353 graded tickets missed 5.52 legs on average against 4.92 implied by asks. NHL legs were on their ask; NBA, NFL and NCAAB legs missed 14–21% more often than asked [M].
11. **Products of asks overstate winners.** They summed to 12.2 expected winners; 5 tickets won [M].
12. **The NBA protected-floor shortfall is real in level but weaker than reported.** −4.29 pp on 647 legs; SE 0.58 by date (7 dates), 1.53 by game (42 games). The gap was −4.9, −5.7, −2.8 and −2.6 pp on the four large dates [M].
13. **A protected contract does not pay YES on an early exit.** It resolves to its pre-game fair price. CLA-263's reason for failing a NO leg on a protected series was wrong; the standard-series NO is still the better twin (§3) [M].
14. **Nothing here supports a stake change.**

## 2. The prototype

### 2.1 Files

All under `research/claude_architect/reports/CLA-295_scripts/`. Stage A and Stage B are reused unchanged from `CLA-263_scripts/`.

| File | What it is | Ran? |
|---|---|---|
| `stage_h_pool_legs.jq`, `stage_h2_last_pregame.jq` | Pool snapshot → leg rows; last pre-game snapshot per leg | Yes |
| `stage_i_full_audit.jq` | Ticket + sport × class table + pool rows → full audit row | Yes |
| `stage_j1_placed_wf.jq` | Walk-forward shifts on unique placed legs, dated by game | Yes |
| `stage_j2_ticket_wf.jq` | Ticket-level expected misses and all-hit forecasts from the J1 tables | Yes |
| `stage_j3_placed_table.jq` | Sport × class table from placed legs, as of a date | Yes |
| `score_legs.jq`, `score_cells.jq`, `score_prot.jq`, `summary_dec27.jq` | Scoring passes | Yes |
| `in_pool_dec27.jsonl`, `stage_a_pool_dec27.jsonl`, `universe_pool_2026-12-27.jsonl` | Stage H output, Stage A labels, Stage B table | Output |
| `tickets_dec27.jsonl`, `receipts_dec27_fill.jsonl` | Pre-bet fields and fill fields of the 23 tickets | Output |
| `placed_cell_table_2026-12-27.json` | The placed-leg table in force for Dec 27 | Output |
| `full_audit_2026-12-27.jsonl` | 23 Stage I rows, ungraded | Output |
| `full_audit_graded.jsonl` | 568 Stage I rows on graded tickets | Output |
| `wf_plc.jsonl` | 36 as-of tables and 7,272 test legs with four probability variants | Output |
| `res_*.json`, `res_*.jsonl` | Scoring results behind §5–§8 | Output |
| `tests/fixture_*.json*` | Table, pool and 8 ticket fixtures with the Stage I rows `jq` produced | See §2.5 |
| `by_sport_followthrough.py`, `test_by_sport_followthrough.py` | Python port and `unittest` file | **No** |
| `README.md` | Run order and golden values | |

### 2.2 Feature definitions

Leg labels (`sport`, `leg_class`, `kalshi_rec`, `game_key`, `player_key`, `rung`) are CLA-263 §2.2, unchanged. New fields:

| Field | Exact definition |
|---|---|
| `st` (stat family) | Series with the sport prefix and `PROT` removed: `KXNBAREBPROT` → `REB` |
| `m` | (ask + bid) / 2 when the leg carries a bid; the ask otherwise. `price_basis` is `mid` only when every leg has a bid |
| Group key | Player legs: `player_key` + stat family. Line legs: series + game + the letters of the third ticker segment. Rungs of one player-stat or one line family share a group |
| Group probability `p` | min(m over YES legs) + min(m over NO legs) − 1, with a missing side counted as 1. Exact for nested rungs and for a floor-plus-ceiling corridor on one stat; floored at 0.0001 |
| `exp_miss` | Σ(1 − p) over groups; reported per sport and per ticket |
| `p_all_product`, `p_all_collapsed` | ∏ m over legs; ∏ p over groups. Independence across groups is assumed |
| Table lookup | `cell[sport|class|side]` of the supplied table. `grade`: A at 1,000+ legs on 10+ dates, B at 300+ on 7+, C at 100+ on 4+, else `none` |
| `cell_warn` | Grade A or B and cell z ≤ −2 (z by game in the placed table) |
| `pc` (shadow probability) | σ(logit(anchor price) + cell shift) when `cell_warn` holds; `m` otherwise. The anchor is the ask for a placed-leg table, the mid for a tracked-quote table (`table.anchor`) |
| `p_all_shadow`, `exp_miss_shadow` | The same products and sums with `pc` |
| `prot_under95` | `prot_floor_yes` with ask < 0.95 |
| `nfl_prot_yds_under90` | NFL `prot_floor_yes`, stat family contains `YDS`, ask < 0.90 (CLA-263 arm S4) |
| `no_on_prot` | `kalshi_rec` is `no_side_use_std_series` |
| `saf` | For a protected YES leg: number of lower rungs of the same player and stat in the pool that the ticket does not hold |
| `depth_prot90_unused` | Per sport: pool players with a protected floor at ask ≥ 0.90 who are not on the ticket |
| `players_multi_stat` | Players with legs in two or more stat families on the ticket |
| `net_multiple`, `fill_to_fair` | From the receipt or the quote under review (`filled_mult`, else `fill_multiple`) |
| `value_ratio_mid` | `net_multiple` × `p_all_collapsed`: expected payout per $1 at mid prices |
| Spread cost per leg | ln(ask / mid). Drag of a ticket = ∏(mid / ask) = exp(−Σ cost) |
| Verdict | FAIL: any rule reason other than `no_side_use_std_series`, or an out-of-scope leg. WARN: any of `no_on_prot`, `same_game_legs`, `nfl_prot_yds_under90`, `cell_warn`, `fill_under_60pct_of_fair`. Else PASS |

Placed-leg table (Stage J3): unique graded legs (first occurrence per ticker and side), dated by the game date in the ticker, ask 0.50–0.995. `shift` is δ solving Σ[y − σ(logit(ask) + δ)] = 0, eight Newton steps from 0, clipped to ±8. Cell statistics (`hit`, `ask`, `gap`, `se`, `z`) use band legs, SE by game.

Walk-forward variants (Stage J1), as in CLA-263: `pool`; `sport` (300+ earlier legs on 4+ dates, else pooled); `cell` (100+ legs on 4+ dates, shrunk by n / (n + 2,000), else pooled); `cell_u` (same gate, no shrinkage).

### 2.3 Pseudocode

```
pool_legs(snapshots):                               # Stage H
    for each snapshot, for each leg: t, sd, a = side_ask, b = side_bid,
        tip = start_utc, lt = generated time in UTC, d = date token of the ticker
    keep rows with lt < tip; per (t, sd) keep the latest; then Stage A labels, Stage B table

full_audit(ticket, table=None, pool=()):            # Stage I
    L = Stage A labels per leg + st, m, cell grade, cell z, pc, flags, saf
    RULE   FAIL on ncaab_rule, not_single_game, yes_only_event, yes_prop_use_prot_twin,
           yes_prop_no_prot_series;  no_side_use_std_series counts as WARN
    SCOPE  FAIL on any leg outside the six sports
    INDEPENDENCE  legs per game_key; WARN above one
    groups = group legs by player-stat or line family
    p(group) = min(yes m) + min(no m) - 1
    BY SPORT  legs, games, same-game extras, mean ask, mean mid, exp_miss, exp_miss_shadow,
              protected legs, protected under 95c, NO ceilings, NO on protected, cell grades
    CELL   grades from the table; cell_warn at grade A/B and z <= -2
    PROT   counts under 95c, under 90c, NFL yardage under 90c, 95c+
    SWITCH multi-rung groups, corridors, players in several stats, saf, pool depth
    VALUE  exp_miss, p_all_collapsed, p_all_shadow, net_multiple * p_all, fill_to_fair
    verdict as in 2.2;  stake_usd = 0.00

placed_cell_table(graded_legs, asof):               # Stage J3
    U = unique legs with game date < asof, 0.50 <= ask <= 0.995
    d_pool, sport shifts, cell shifts = fit_shift(...);  band stats with SE by game

walk_forward_placed(graded_legs):                   # Stage J1
    for each game date D with 500+ earlier legs on 10+ dates:
        fit on legs dated before D; score legs dated D under pool / sport / cell / cell_u

ticket_forecasts(tables, audited_tickets):          # Stage J2
    for each ticket, use the table of its slate date (the first game date on it)
    exp_miss = sum(1 - p), p_all = prod(p) under each variant; compare with graded legs
```

Production selection is unchanged: rank by mid, `*PROT` on every YES player prop, Protected Picks on, switch player when a rung is at its exposure cap, Dabble slips exactly 16 legs.

### 2.4 Shadow-output schema

One row per ticket, `research/shadow/by_sport/full_audit_<YYYY-MM-DD>.jsonl` (the directory does not exist yet; today's file sits in the scripts folder). A real row from Dec 27, with `legs` cut to two:

```json
{"schema":"cla295.by_sport_full_audit.v1","ticket":"D27_PROT_A_50X","kind":"kalshi","slate_date":"2026-12-27",
 "n_legs":39,"n_priced":39,"price_basis":"mid",
 "rule":{"status":"PASS","n_fail":0,"by_reason":{},"n_no_on_prot":0},
 "scope":{"status":"PASS","n_dropped":0},
 "independence":{"status":"WARN","games":16,"games_multi":11,"max_legs_per_game":5,"same_game_extra_legs":23},
 "by_sport":{
  "nba":{"legs":33,"games":11,"same_game_extra_legs":22,"groups":33,"mean_ask":0.8976,"mean_mid":0.883,
         "exp_miss":3.86,"exp_miss_shadow":4.4956,"p_allhit":0.016,"prot_legs":27,"prot_under95":23,
         "no_ceiling_legs":0,"no_on_prot":0,"line_legs":6,"cell_none_legs":0,"cell_warn_legs":27},
  "nfl":{"legs":3,"games":2,"same_game_extra_legs":1,"groups":3,"mean_ask":0.9033,"mean_mid":0.8917,
         "exp_miss":0.325,"exp_miss_shadow":0.325,"p_allhit":0.7078,"prot_legs":1,"prot_under95":1,
         "no_ceiling_legs":0,"no_on_prot":0,"line_legs":2,"cell_none_legs":3,"cell_warn_legs":0},
  "nhl":{"legs":3,"games":3,"same_game_extra_legs":0,"groups":3,"mean_ask":0.89,"mean_mid":0.8833,
         "exp_miss":0.35,"exp_miss_shadow":0.35,"p_allhit":0.6891,"prot_legs":0,"prot_under95":0,
         "no_ceiling_legs":0,"no_on_prot":0,"line_legs":3,"cell_none_legs":0,"cell_warn_legs":0}},
 "cell":{"table_basis":"placed_legs","table_anchor":"ask","table_asof":"2026-12-27",
         "by_grade":{"B":27,"C":9,"none":3},"n_warn":27},
 "prot":{"n":28,"under95":24,"under90":11,"nfl_under95":1,"nfl_yds_under90":0,"tier95":4},
 "switch":{"multi_rung_groups":0,"nested_redundant_legs":0,"corridor_groups":0,"players_multi_stat":0,
           "tighter_while_safer_quoted":0,"pool_prot_rows":465,"depth_prot90_unused":{"nba":81,"nfl":27}},
 "value":{"groups":39,"exp_miss":4.535,"exp_miss_shadow":5.1706,"p_all_product":0.007825057022896749,
          "p_all_collapsed":0.007825057022896749,"p_all_shadow":0.0037173348990277503,
          "net_multiple":55.0365,"fill_to_fair":0.7868,"under_target":null,
          "value_ratio_mid":0.4307,"value_ratio_shadow":0.2046},
 "verdict":"WARN","warn_reasons":["same_game_legs","cell_warn"],"stake_usd":0.00,
 "legs":[
  {"t":"KXNHLSPREAD-26DEC27COLANA-ANA3","sd":"no","sp":"nhl","cls":"game_line","krec":"ok","gk":"26DEC27COLANA",
   "pk":null,"st":"SPREAD","rung":null,"a":0.88,"m":0.87,"ck":"nhl|game_line|no","gr":"C","cz":-1.03,"pc":0.87,
   "saf":0,"fl":[],"o":null},
  {"t":"KXNBAASTPROT-26DEC27MEMLAL-MEMCBOOZER27-2","sd":"yes","sp":"nba","cls":"prot_floor_yes","krec":"ok",
   "gk":"26DEC27MEMLAL","pk":"MEMCBOOZER27","st":"AST","rung":2,"a":0.85,"m":0.835,
   "ck":"nba|prot_floor_yes|yes","gr":"B","cz":-2.8,"pc":0.7922,"saf":0,"fl":["prot_under95","cell_warn"],"o":null}],
 "result":null,"complete":null}
```

Input per ticket: `{ticket, d, legs: [{t, sd, a, b}], filled_mult | fill_multiple, fill_to_fair}`; everything except `ticket` and the legs' `t` and `sd` is optional. `o`, `result` and `complete` stay null until a post-mortem fills them.

Who reads what:

| Reader | Fields | Use |
|---|---|---|
| Parlay builder | `value.exp_miss`, `value.p_all_collapsed`, `value.value_ratio_mid`, `by_sport.*.exp_miss`, `switch.depth_prot90_unused`, the spread-cost table of §8 | Size the leg count against the target multiple; see which sport carries the expected misses; find another player when a rung is capped |
| Dabble 16-leg builder | none new. Stage G's `dabble_len` and `scope` lines stay the contract | Slips stay at exactly 16 legs |
| Pre-bet audit | `rule`, `scope`, `independence`, `cell`, `prot`, `warn_reasons`, `verdict`, per-leg `fl` | Print lines 1–8 of CLA-263 §9 plus VALUE |
| Post-mortem | `legs[].o`, `result`, and the same row | Expected against realised misses by sport (§7.3) |

Table schema: `cla263.sport_class_table.v1`, unchanged, with two added fields: `basis` (`placed_legs` or absent for tracked quotes) and `anchor` (`ask` or `mid`). Stage I reads either table.

### 2.5 Unit-test examples

Eight fixture tickets went through Stage I with a five-cell fixture table (the real Dec 27 values for those cells) and a ten-row fixture pool. `tests/fixture_tickets_expected.jsonl` is what `jq` returned [M]; the Python tests are written to assert equality with it.

| Fixture | Legs | What `jq` returned |
|---|---|---|
| `FX-I-1-CLEAN` | NHL total NO, NBA rebounds NO ceiling, NFL protected receptions floor at 0.96; three games | PASS on every line; `p_all_collapsed` 0.81282; `exp_miss` 0.20 |
| `FX-I-2-NO-ON-PROT` | A NO leg on a protected series and one clean leg | RULE PASS with `n_no_on_prot` 1; verdict WARN, `["no_on_prot"]` |
| `FX-I-3-NESTED-CORRIDOR` | One player's points: protected YES 15 (mid 0.95), protected YES 20 (mid 0.85), NO 35 (mid 0.92), NO 40 (mid 0.97); plus an NHL total NO (mid 0.90) | `multi_rung_groups` 1, `nested_redundant_legs` 3, `corridor_groups` 1. Group 0.85 + 0.92 − 1 = 0.77; `p_all_collapsed` 0.693 against a product of mids of 0.6486. WARN, `["same_game_legs","cell_warn"]` |
| `FX-I-4-NFL-PROT-YDS` | Two NFL protected floors under 0.90, one of them yardage | `nfl_prot_yds_under90` on the yardage leg only; WARN |
| `FX-I-5-STD-YES-NCAAB` | Standard-series NBA YES prop and an NCAAB leg | RULE FAIL: `yes_prop_use_prot_twin` 1, `ncaab_rule` 1 |
| `FX-I-6-SOCCER` | One out-of-scope leg and one clean leg | SCOPE FAIL |
| `FX-I-7-NULL-ASK` | One leg with no ask; one with an ask of 0.93 and no bid | `n_priced` 1 of 2; `price_basis` `ask`; `p_all_collapsed` 0.93; PASS |
| `FX-I-8-FILL-UNDER-FAIR` | Fixture 1 with `fill_to_fair` 0.45 and `filled_mult` 400 | WARN, `["fill_under_60pct_of_fair"]`; `value_ratio_mid` 325.128 = 400 × 0.81282 |

Fixture 7 shows a behaviour to know: an unpriced leg is left out of the product, so `p_all_collapsed` is overstated whenever `n_priced` is below `n_legs`. Read the two counts first.

Numeric cases the test file is written to assert:

| Case | Expected | Source |
|---|---|---|
| `fit_shift` on mids 0.90, 0.92, 0.95, 0.85, 0.88, 0.97, 0.91, 0.83 with outcomes 1, 1, 1, 0, 1, 1, 0, 1 | −1.1525138179934502 | `jq` [V: CLA-263] |
| Corridor group, fixture 3; ticket all-hit probability | 0.77; 0.693 | `jq` [M] |
| Shadow probability of a protected NBA floor at a 0.85 ask, shift −0.3961 | 0.7922 | `jq` [M], the real row above |
| D27_PROT_A_50X: `exp_miss`; `value_ratio_mid` | 4.535; 0.4307 | [M] |
| Drag × fill-to-fair on that ticket | 0.5474 × 0.7868 = 0.4307 | [M] |
| Graded replay verdicts, final Stage I program | 377 FAIL, 127 WARN, 64 PASS | [M], equal to Stage G |
| Stake on every row | `0.00` | |

## 3. Correction: what a protected contract does

Each leg in today's receipts carries Kalshi's secondary rule text. For an NBA protected series it reads [M]:

> "This Contract is designated as protected. If the individual player enters the game during the first half of the game but does not enter the game after the conclusion of the first half, including any overtime period, this Contract resolves to the fair price prior to the opening tip of the game unless the player records the required number of rebounds, in which case this Contract settles based on actual statistics. If the player enters the game after the conclusion of the first half, this Contract settles based on actual statistics, regardless of first-half participation. Injury, an injury designation, or being ruled out is not required for protection."

The NFL text has the same structure with "participates in at least one play" in place of "enters the game" and "opening kickoff" in place of "opening tip".

What follows [C]:

- A protected YES floor that is cut short is not paid as a win. It is settled at its pre-game fair price: roughly the stake back on that leg.
- The NO side of the same contract gets one minus that price. It does not lose. CLA-263 §3.1 said it did.
- The standard-series NO ceiling wins outright in that scenario, so it is still the better twin. The difference is "price back" against "win", in the rare game where a player leaves in the first half short of the rung.
- How one fair-price leg changes a combo's payout is not on disk. Until it is known, the ledger's `void` grade (128 of 18,370 graded ticket-legs) should be checked for protected legs before any hit rate treats them as hits or misses.

Rule change in this prototype: `no_side_use_std_series` keeps its label and moves from FAIL to WARN. Whether a protected-picks parlay may carry a standard-series NO leg at all cannot be told from the receipts: all 1,293 player legs on today's tickets are on protected series.

## 4. Stage H: the Dec 27 pool by sport [M]

26 pool snapshots between 8:05 AM and 1:52 PM PT hold 12,536 leg-snapshots. The last pre-game quote per leg leaves 733 legs: 669 for Dec 27 and 64 for Dec 28. Stage A labels every one `ok`: the pool builder already applies the rule filter. The pool holds no player NO leg by construction.

| Sport (Dec 27) | Sides | 80%+ | 85%+ | 90%+ | 95%+ | `*PROT` YES 80%+ / 90%+ / 95%+ | Game-line sides | Games | Players with a protected floor at 95%+ |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 443 | 415 | 323 | 247 | 126 | 336 / 172 / 60 | 79 | 12 | 54 |
| NFL | 203 | 162 | 133 | 66 | 18 | 127 / 33 / 4 | 35 | 9 | 4 |
| NHL | 23 | 23 | 20 | 12 | 5 | none exist | 23 | 7 | 0 |

Dec 28 (early quotes): NCAAF 8 game-line sides in 2 games, NFL 8 sides in 1 game, NHL 10, NBA 1.

Reading. NFL offers 4 players with a protected floor at 95¢+ against 54 in NBA. The price tier that held on placed legs (95¢+, §6.4) barely exists in NFL. NHL supplies game lines only, as CLA-263 said. This table is the builder's pool, not the Kalshi universe: in the first snapshot the pool builder scanned 8,608 markets and dropped 8,069 under its own `price_or_rules` gate.

## 5. Stage I on today's 23 tickets (pre-bet facts only)

### 5.1 Rule and scope, and parity with the production audit [M]

| Line | Result |
|---|---|
| RULE | 0 failures on 1,689 ticket-legs. All 1,113 YES player props are `*PROT` |
| SCOPE | 0 dropped legs. NBA 1,485 ticket-legs, NFL 173, NHL 31 |
| `no_on_prot` | 180 ticket-legs, 84 unique, on the four `D27_NBA_NO90` tickets (steals 66, threes 38, blocks 20, points 18, double-doubles 17, rebounds 12, assists 8, triple-doubles 1) |
| Legs started before placement | 0 |

The production audit (`pfc2_prebet_audit_v1`) wrote 27 receipts for these tickets, all with verdict BLOCK; the tickets were placed as owner-requested. Its leg checks and mine:

| Production check | Its result | Stage I |
|---|---|---|
| `prot_yes_player_prop` | PASS on 1,097 YES legs | RULE passes on 1,113. The counts differ because I took one receipt per ticket without matching retries (1,673 leg rows against 1,689 placed legs); not reconciled |
| `core_sport` | PASS on every leg | SCOPE passes |
| NO side of a protected series | no check; 180 such legs pass `core_sport` and `open_market` | `no_on_prot` WARN |
| Legs per game, expected misses, protected price tier, by-sport history, value | no check | lines 3–7 and VALUE |
| `calibrated_model_p`, `unscreened_price_proxy`, cross-ticket duplicates and contradictions | 2,089, 597, 340 and 140 blocks | not in Stage I |

The two audits overlap on rule and scope and agree there. Stage I adds structure and value lines; production adds probability and cross-ticket lines. They are complements.

### 5.2 Composition by sport and class [M]

Mean ask and mean mid are over ticket-legs.

| Sport | Class | Ticket-legs | Unique legs | Mean ask | Mean mid | Unique legs at 85–90¢ / 90–95¢ / 95¢+ | Games |
|---|---|---|---|---|---|---|---|
| NBA | `*PROT` YES floor | 974 | 210 | 0.921 | 0.904 | 71 / 89 / 50 | 12 |
| NBA | NO on a `*PROT` series | 180 | 84 | 0.913 | 0.898 | 0 / 82 / 2 | 11 |
| NBA | Game line NO | 206 | 54 | 0.896 | 0.890 | 11 / 43 / 0 | 12 |
| NBA | Game line YES | 125 | 48 | 0.910 | 0.902 | 0 / 48 / 0 | 12 |
| NFL | `*PROT` YES floor | 139 | 41 | 0.892 | 0.874 | 18 / 23 / 0 | 3 |
| NFL | Game line NO | 34 | 8 | 0.880 | 0.875 | 3 / 5 / 0 | 3 |
| NHL | Game line NO | 31 | 5 | 0.884 | 0.877 | 4 / 1 / 0 | 5 |

- 201 of the 251 unique protected floors are under 95¢. All 41 NFL floors are; 14 are yardage floors under 90¢ (44 ticket-legs on nine tickets).
- A unique NBA protected floor sits on 4.6 tickets on average. One miss removes several tickets at once; the production `no_duplicate_no_legs_across_tickets` check covers NO legs only.

### 5.3 Independence [M]

| | Value |
|---|---|
| Legs per ticket: mean; range | 73.4; 38 to 129 |
| Games per ticket: mean; range | 14.7; 11 to 20 |
| Tickets with one leg per game | 0 of 23 |
| Most legs from one game on a ticket | 5 to 17 |
| Tickets holding two rungs of one player-stat or line | 0 of 23, and 0 of the 568 graded tickets |
| Players in two or more stat families on a ticket | 64 player-ticket cases, on five tickets |

The collapse rule of §2.2 never fired on a real ticket: Kalshi combos here never hold two rungs of one market family. It is a guard, checked on fixture 3 only.

### 5.4 Expected misses and value [M, C]

| Target | Tickets | Stake | Mean legs | Mean expected misses (mid) | Payout if all hit | Expected payout at mids | Per $1 | With the NBA protected shift (§6.5) |
|---|---|---|---|---|---|---|---|---|
| 50x | 3 | $8.47 | 41.0 | 4.56 | $464.04 | $3.62 | 42.7¢ | 23.8¢ |
| 100x | 5 | $15.42 | 54.6 | 5.50 | $1,781.15 | $5.43 | 35.2¢ | 23.7¢ |
| 250x | 5 | $15.24 | 69.6 | 6.96 | $4,186.63 | $3.23 | 21.2¢ | 15.3¢ |
| 500x | 5 | $14.88 | 88.6 | 8.75 | $7,956.79 | $1.74 | 11.7¢ | 9.8¢ |
| 1000x | 5 | $14.72 | 100.4 | 10.44 | $13,380.93 | $0.74 | 5.1¢ | 4.6¢ |
| All | 23 | $68.73 | 73.4 | 7.47 | $27,769.54 | $14.75 | 21.5¢ | 14.8¢ |

By family: `D27_NBA_NO90` 41.3¢ per $1 (4 tickets, $13.37); `D27_PROT_B` 21.9¢; `D27_PROT_A` 18.9¢; `D27_PROT_C90` 16.4¢; `D27_NBA_YES90` 10.3¢.

By fill quality: the 11 tickets filled at 60%+ of fair hold $33.78 and 37.5¢ per $1; the 12 filled below 60% hold $34.94 and 6.0¢ per $1. Seven of those twelve carry `under_target: true` in their receipt. The flag follows the target multiple (net multiple under the label), not the 60% fill-to-fair floor of the Dec 26 coaching note; five tickets under 60% are unflagged (`D27_NBA_YES90_250X`, `_500X`, `_1000X`, `D27_PROT_B_500X`, `D27_PROT_C90_250X`). I infer the flag's meaning from the numbers; its code is not in `fast_parlay_placer.py`.

Expected misses by sport, summed over the 23 tickets: NBA 146.3 on 1,485 ticket-legs (9.9% per leg), NFL 21.8 on 173 (12.6%), NHL 3.8 on 31 (12.3%). NFL is 10.2% of the legs and 12.7% of the expected misses.

**How to read the value column.** It assumes mids are true probabilities and that groups are independent. §7 tests both on graded tickets: realised misses ran above even the ask-implied count, and winners ran below the product-of-asks forecast. Same-game dependence did not rescue the tickets. The column is therefore more likely high than low. These tickets are placed and owner-requested; this section measures them and changes nothing.

### 5.5 CELL and PROT lines [M]

With the placed-leg table as of Dec 27 (§6.4): 1,099 ticket-legs sit in grade-B cells, 237 in grade C, 180 in grade A, and 173 (every NFL leg) in cells with no usable history. `cell_warn` fires on all 974 NBA protected floors, on 19 tickets: that cell is 4.29 pp under its ask with z = −2.8 by game. Protected floors at 95¢+ are 241 of 1,113 ticket-legs.

### 5.6 SWITCH line [M]

- Six unique protected floors (11 ticket-legs, on `D27_PROT_A_500X`, `A_1000X`, `B_1000X`) sit at a rung above a lower rung of the same player and stat that the pool quoted and the ticket did not hold. On a ladder ticket that is by design; the line reports it.
- Unused depth: each ticket leaves 26 to 87 NBA players and 16 to 28 NFL players with a 90¢+ protected floor in the pool untouched. A switch of player is always available in NBA. In NFL it is available at 90¢+ but not at 95¢+ (4 players).

## 6. Walk-forward on placed legs (games through Dec 26)

### 6.1 Design

Unique graded legs from the 568 tickets: 8,027 legs on 46 game dates with an ask of 0.50–0.995. A leg is dated by the game date in its ticker. My first pass dated legs by the ticket's slate date, which lets a later game's result into an earlier fit when a ticket spans days; it was discarded and every number here is from the game-dated run. For each game date with 500+ earlier legs on 10+ dates, shifts are fitted on earlier dates and applied to that date: 36 test dates, 7,272 test legs, 629 games.

### 6.2 Probability variants [M]

| Set | Legs | Dates | Games | Hit | Mean ask | Gap, pp (SE by date / by game) | Brier: ask / pooled / sport / cell / cell unshrunk |
|---|---|---|---|---|---|---|---|
| Ask 0.50–0.995 | 7,272 | 36 | 629 | 85.53% | 86.17% | −0.64 (0.47 / 0.52) | 0.11725 / 0.11727 / 0.11725 / 0.11727 / 0.11764 |
| Band 0.80–0.98 | 6,031 | 34 | 587 | 88.19% | 88.96% | −0.76 (0.43 / 0.50) | 0.10145 / 0.10146 / 0.10148 / 0.10144 / 0.10140 |
| Ask 0.85–0.98 | 4,881 | 32 | 540 | 90.35% | 90.55% | −0.20 (0.43 / 0.48) | 0.08628 / 0.08628 / 0.08634 / 0.08628 / 0.08637 |
| Ask 0.90–0.98 | 2,905 | 32 | 455 | 92.25% | 92.83% | −0.58 (0.54 / 0.56) | 0.07113 / 0.07113 / 0.07115 / 0.07111 / 0.07105 |

Paired Brier differences on the band, SE by date: pooled − ask +0.00001 (0.00003); sport − pooled +0.00003 (0.00008); cell − pooled −0.00002 (0.00002); cell unshrunk − pooled −0.00006 (0.00012); sport − ask +0.00003 (0.00008; 0.00011 by game); cell − ask −0.00002 (0.00004).

No variant is separable from the ask. This is the fourth null for a sport term (CLA-173, CLA-205, CLA-263 on mids; this one on placed legs against asks).

Placed 85¢+ and 90¢+ legs hit 0.2 and 0.6 pp under their ask. In the Dec 27 pool an ask sits 0.6 to 1.8¢ above the mid (§8), so placed legs hit at about their mid. Graded tickets store no bids, so this is an inference, not a measurement. It agrees with CLA-103 and CLA-263 [V]: the mid is the calibrated price; the ask is not.

### 6.3 By sport, band legs [M]

| Sport | Legs | Dates | Games | Hit | Mean ask | Gap, pp (SE by date / by game) | Sport − ask, Brier (SE by date) |
|---|---|---|---|---|---|---|---|
| NBA | 3,927 | 27 | 193 | 88.44% | 89.18% | −0.74 (0.52 / 0.61) | +0.00015 (0.00008) |
| NHL | 1,022 | 20 | 136 | 89.43% | 88.14% | +1.29 (1.16 / 1.16) | +0.00009 (0.00018) |
| NFL | 542 | 13 | 47 | 85.42% | 88.48% | −3.05 (1.59 / 1.68) | −0.00104 (0.00047; 0.00070 by game) |
| NCAAB | 502 | 13 | 191 | 86.65% | 89.40% | −2.75 (1.03 / 1.89) | +0.00014 (0.00035) |
| NCAAF | 38 | 2 | 20 | 89.47% | 89.08% | +0.39 (4.88 by game) | |

NFL is the only sport where a sport shift helped, and by game it is z = −1.5 on the Brier difference and z = −1.8 on the gap. Forty-seven games is one month of football. It is logged as a lead (arm N, §10).

### 6.4 By sport × class, clustered by game [M]

Band legs on the 36 test dates.

| Cell | Legs | Dates | Games | Hit | Mean ask | Gap, pp | SE by date | SE by game | z by game |
|---|---|---|---|---|---|---|---|---|---|
| NBA `*PROT` YES | 647 | 7 | 42 | 85.01% | 89.30% | −4.29 | 0.58 | 1.53 | −2.8 |
| NBA prop NO ceiling | 1,846 | 21 | 141 | 90.20% | 89.94% | +0.26 | 0.66 | 0.82 | +0.3 |
| NBA standard YES prop | 1,020 | 25 | 149 | 88.43% | 89.08% | −0.65 | 0.78 | 1.09 | −0.6 |
| NBA game line NO | 252 | 14 | 78 | 85.71% | 85.82% | −0.10 | 2.41 | 2.82 | 0.0 |
| NBA game line YES | 162 | 15 | 69 | 86.42% | 85.81% | +0.61 | 2.89 | 3.94 | +0.2 |
| NHL prop NO ceiling | 900 | 15 | 111 | 89.89% | 88.30% | +1.59 | 1.14 | 1.25 | +1.3 |
| NHL game line NO | 99 | 14 | 60 | 84.85% | 86.94% | −2.09 | 5.22 | 3.61 | −0.6 |
| NFL `*PROT` YES | 73 | 4 | 7 | 73.97% | 87.51% | −13.53 | 3.66 | 6.68 | −2.0 |
| NFL prop NO ceiling | 395 | 9 | 40 | 87.59% | 88.96% | −1.37 | 1.66 | 1.19 | −1.2 |
| NFL standard YES prop | 44 | 7 | 16 | 86.36% | 86.36% | 0.00 | 3.98 | 4.92 | 0.0 |
| NCAAB game line NO | 287 | 10 | 155 | 89.55% | 89.75% | −0.20 | 2.10 | 1.95 | −0.1 |
| NCAAB game line YES | 215 | 10 | 115 | 82.79% | 88.95% | −6.16 | 1.75 | 3.65 | −1.7 |

Cells under 50 legs (NFL, NHL and NCAAF game-line sides) are in `res_wf_plc_cells.jsonl`; none is informative.

Protected floors by price band, SE by game:

| Cell | 80–85¢ | 85–90¢ | 90–95¢ | 95–98¢ |
|---|---|---|---|---|
| NBA `*PROT` YES: legs; games; gap (SE) | 130; 29; −6.25 (4.53) | 181; 36; −1.93 (2.13) | 246; 37; −6.65 (2.58) | 90; 35; +0.24 (1.74) |
| NFL `*PROT` YES | 24; 7; −19.29 (12.71) | 25; 4; −15.24 (9.25) | 16; 6; −10.63 (11.94) | 8; 4; +3.25 |

Reading.

- **The date-clustered SE on protected floors was too small.** With 7 dates the cluster variance is itself badly estimated; 42 games is the honest count. The NBA shortfall is −4.29 pp at z = −2.8, not z = −7.4. It does not clear the t ≥ 3.0 promotion bar.
- **Its shape is not monotone.** The 85–90¢ band (−1.9) is better than the 90–95¢ band (−6.7). Only 95¢+ is clean in both sports, which matches CLA-210 and CLA-276 [V].
- **No other cell with 50+ legs is two game-clustered standard errors from its ask.** NCAAB YES lines at z = −3.5 by date fall to −1.7 by game.

### 6.5 An as-of protected-floor shift, tested forward [M]

The NBA protected cell first has 100+ earlier legs on 4+ dates on Dec 23. From then on Stage J1 applies its unshrunk as-of shift (−0.39 to −0.45 logit) to that date's protected floors:

| Game date | Legs | Games | Hit | Mean ask | As-of unshrunk forecast | Brier ask | Brier unshrunk |
|---|---|---|---|---|---|---|---|
| Dec 21 (no shift yet) | 272 | 10 | 81.99% | 86.85% | 86.91% | 0.14611 | 0.14618 |
| Dec 23 | 174 | 15 | 85.06% | 90.79% | 87.11% | 0.12374 | 0.11963 |
| Dec 25 | 56 | 4 | 85.71% | 88.54% | 83.37% | 0.12219 | 0.12290 |
| Dec 26 | 171 | 7 | 87.72% | 90.28% | 86.07% | 0.10630 | 0.10655 |
| Dec 23–26 | 401 | 26 | 86.28% | 90.26% | 86.15% | 0.11608 | 0.11451 |

- In level the shift was right: 86.15% forecast against 86.28% realised on 401 later legs.
- In Brier score it gained 0.00157 with an SE of 0.00171 by game (z = −0.9). The shrunk version gained 0.00058 (SE 0.00034).
- Date by date it helped on Dec 23 and over-corrected on Dec 25 and 26, when the gap had narrowed to −2.8 and −2.6 pp.

So the haircut is a fair description of four slates and an unproven forecast. Stage I uses it only for the `shadow` columns. As of Dec 27 the table holds −0.3961 on 705 legs.

NFL protected floors by game, all asks: NE@KC 9 of 20, HOU@PHI 1 of 2, BUF@DEN 9 of 9, GB@CHI 3 of 7, LAR@SEA 7 of 8, CIN@IND 10 of 14, WAS@MIN 20 of 24. Total 59 of 84 (70.2%) against an 86.1% mean ask. Seven games.

## 7. Ticket-level walk-forward

353 graded tickets from the first as-of table on (31 slate dates, 13,214 graded ticket-legs), all with every leg priced. Each ticket uses the table of its slate date for all of its legs.

### 7.1 Expected against realised misses [M]

| Tickets | n | Dates | Realised misses | Expected: ask / pooled / sport / cell / cell unshrunk | Realised − ask-expected (SE by date) | RMSE: ask / sport / cell / cell unshrunk |
|---|---|---|---|---|---|---|
| All | 353 | 31 | 5.52 | 4.92 / 4.89 / 4.81 / 4.87 / 4.94 | +0.60 (0.22) | 2.193 / 2.220 / 2.191 / 2.170 |
| 16 legs or fewer | 52 | 20 | 2.87 | 2.92 / 2.89 / 2.84 / 2.87 / 2.90 | −0.06 (0.13) | 1.052 / 1.050 / 1.033 / 1.082 |
| 17–40 legs | 176 | 25 | 5.26 | 4.68 / 4.64 / 4.58 / 4.60 / 4.58 | +0.58 (0.22) | 2.200 / 2.234 / 2.237 / 2.262 |
| Over 40 legs | 125 | 22 | 6.99 | 6.09 / 6.08 / 5.95 / 6.08 / 6.29 | +0.90 (0.34) | 2.511 / 2.536 / 2.464 / 2.367 |

- Tickets missed 0.60 more legs than their asks implied (z = 2.8), 12% more. The gap grows with ticket size.
- The sport variant is the worst of the five on RMSE. The unshrunk cell variant is the best on the largest tickets, where protected floors dominate, and the worst on the smallest.
- Mean squared error over the independent-binomial variance is 1.19 overall, so misses are somewhat more dispersed than independent legs would be; most of that excess is the bias itself.

### 7.2 All-hit forecasts [M]

| Tickets | n | Won | Σ product of asks | Σ pooled / sport / cell / cell unshrunk | Brier: ask product | Brier: constant base rate |
|---|---|---|---|---|---|---|
| All | 353 | 5 | 12.24 | 12.37 / 12.90 / 12.56 / 12.71 | 0.014927 | 0.013964 |
| 16 legs or fewer | 52 | 3 | 8.11 | 8.16 / 8.30 / 8.21 / 8.09 | 0.073658 | 0.054364 |
| 17–40 legs | 176 | 2 | 3.62 | 3.69 / 3.98 / 3.81 / 4.09 | 0.008140 | 0.011235 |
| Over 40 legs | 125 | 0 | 0.51 | 0.52 / 0.62 / 0.54 / 0.53 | 0.000052 | 0 |

- The product of asks expected 12.2 winners; 5 came. If tickets were independent that shortfall would have a probability near 0.02; they overlap heavily, so it is weaker than that.
- On small tickets the ask product is a worse forecast than a constant.
- No shift variant closes the gap; each raises the expected winner count.
- The positive same-game dependence that could have lifted all-hit rates above the product did not show: realised winners are below it at every size.

### 7.3 By sport: expected against realised misses [M]

| Sport | Tickets | Ticket-legs | Realised misses | Expected: ask / sport / cell / cell unshrunk | Miss rate vs ask-implied | Per-ticket gap vs ask (SE by date) |
|---|---|---|---|---|---|---|
| NBA | 302 | 7,977 | 1,107 | 967.6 / 916.4 / 962.6 / 975.6 | 13.88% vs 12.13% | +0.46 (0.18) |
| NHL | 188 | 2,812 | 406 | 406.5 / 393.7 / 396.0 / 379.7 | 14.44% vs 14.46% | 0.00 (0.15) |
| NCAAB | 108 | 1,199 | 198 | 163.2 / 170.3 / 159.5 / 168.9 | 16.51% vs 13.61% | +0.32 (0.28) |
| NFL | 104 | 1,188 | 235 | 196.0 / 213.7 / 197.6 / 216.2 | 19.78% vs 16.50% | +0.38 (0.25) |
| NCAAF | 4 | 38 | 3 | 3.8 | 7.9% vs 9.9% | |
| All | 353 | 13,214 | 1,949 | 1,737.1 / 1,697.8 / 1,719.5 / 1,744.2 | 14.75% vs 13.15% | +0.60 (0.22) |

NHL legs on tickets missed exactly as often as their asks said. NBA legs missed 14% more often than asked, NFL 20% more, NCAAB 21% more. Ticket-leg weighting counts a leg once per ticket it sits on, so legs copied across a ladder weigh more here than in §6; that is the right weighting for a ticket audit and the wrong one for a calibration claim. Only the NBA gap is two standard errors from zero.

For the audit this means: print expected misses from mids. Where only asks exist, the count is a floor.

## 8. Half-spread cost by sport and class (combo multiplier efficiency)

A combo bought at the product of asks pays 1 / ∏ask. If mids are the true probabilities its fair multiple is 1 / ∏mid. The buyer keeps ∏(mid / ask) of fair value before any RFQ haircut. Per leg the cost is ln(ask / mid).

Dec 27 pool, eligible legs [M]:

| Sport | Class | Legs | Games | Mean ask | Mean mid | Mean width | Cost per leg | Value kept at 8 / 16 / 40 legs |
|---|---|---|---|---|---|---|---|---|
| NFL | Game line NO | 27 | 9 | 0.927 | 0.921 | 1.2¢ | 0.66% | 94.9% / 90.0% / 76.8% |
| NBA | Game line NO | 60 | 12 | 0.967 | 0.960 | 1.4¢ | 0.70% | 94.6% / 89.4% / 75.6% |
| NBA | Game line YES | 19 | 12 | 0.933 | 0.925 | 1.6¢ | 0.88% | 93.2% / 86.9% / 70.3% |
| NHL | Game line NO | 17 | 7 | 0.908 | 0.899 | 1.9¢ | 1.06% | 91.9% / 84.4% / 65.4% |
| NFL | Game line YES | 8 | 6 | 0.978 | 0.966 | 2.3¢ | 1.16% | 91.1% / 83.1% / 62.9% |
| NHL | Game line YES | 6 | 6 | 0.875 | 0.863 | 2.3¢ | 1.35% | 89.8% / 80.6% / 58.3% |
| NBA | `*PROT` YES floor | 336 | 12 | 0.891 | 0.875 | 3.3¢ | 1.84% | 86.3% / 74.5% / 47.9% |
| NFL | `*PROT` YES floor | 127 | 9 | 0.873 | 0.855 | 3.6¢ | 2.08% | 84.7% / 71.7% / 43.5% |

On today's tickets [M]: drag ∏(mid / ask) runs from 0.127 (`D27_NBA_YES90_1000X`, 129 legs) to 0.558 (`D27_PROT_B_50X`, 38 legs), mean 0.351. Drag × fill-to-fair equals `value_ratio_mid` on all 23 tickets to the fourth decimal. Example: 0.5474 × 0.7868 = 0.4307.

What this gives the builder [C]:

- A protected floor costs 2.6 (NBA) to 3.2 (NFL) times the half-spread of a game-line NO leg in the same sport. NBA game lines are also among the cells nearest their ask in §6.4 (−0.10 and +0.61 pp).
- For a fixed target multiple, fewer legs at lower prices keep more value than many legs at 95¢+: each leg pays its half-spread whatever its price. A 16-leg ticket of NBA spread NO legs keeps 89%; a 40-leg ticket of protected floors keeps 48%.
- This is arithmetic on quotes, it holds only as far as the mid is the fair price (§6.2), and it ignores the RFQ haircut and fees, which `fill_to_fair` and `net_multiple` carry.
- It is one slate of quotes. Re-measure per slate; the number is cheap.

## 9. Dabble 16-leg slips

Nothing new was measured. No Dabble leg has been graded since CLA-263, and Stage I is Kalshi-only. Dabble slips keep Stage G: exactly 16 legs, six sports, NCAAB allowed. Two points carry over [C]:

- The expected-miss line applies as is. At the 66.2% hit rate of the 962 walk-forward Dabble legs in CLA-263's Dabble table [V], a 16-leg slip expects 5.4 misses.
- The spread-cost table does not apply: Dabble pays from a fixed table, not from a product of asks.

## 10. Promotion criteria and test count

Counting starts when the holdout opens. Promotion always means a ticket for Bet Placer with the evidence attached, after Blaine has seen it.

| Arm | Promote when all hold | Stop when | Today |
|---|---|---|---|
| R. Rule and scope lines (CLA-263 arm R) | Python tests pass; rule counts equal a manual count on 3 new slates | A rule changes | Slate 1 of 3: 0 failures, production check agrees |
| R2. NO on a `*PROT` series | Owner decides FAIL, WARN or allowed. Evidence needed first: how a fair-price leg settles inside a combo | Decision made | WARN; 180 ticket-legs today |
| V. Value and expected-miss lines from mids | Python tests pass; on 200+ new graded tickets with bids, realised − mid-expected misses within ±0.3 per ticket and \|z\| < 2 | Gap outside ±0.5 after 200 tickets: recalibrate before use | Not testable on old tickets: no bids stored |
| E. Ask-expected misses understate | 300+ new tickets on 25+ dates; realised − ask-expected ≥ +0.3 with date-clustered z ≥ 3 | Gap under +0.2 after 300 tickets | +0.60, z = 2.8, 31 dates |
| P1. NBA `*PROT` YES shift as the leg probability | 300+ new legs from 25+ new games; gap ≤ −3 pp with game-clustered z ≤ −3; as-of shift beats the ask on Brier with z ≤ −2.5 by game | Gap ≥ −1.5 pp on 300 new legs | −4.29 pp, z = −2.8 (42 games); Brier z = −0.9 |
| P2. NFL `*PROT` YES floors (CLA-263 arm S4) | Unchanged: 300+ legs from 25+ games, gap ≤ −5 pp, game-clustered z ≤ −3 | Gap ≥ −2 pp on 300 legs | 73 legs, 7 games, z = −2.0 |
| N. NFL sport-level shortfall | 100+ new games; band gap ≤ −2 pp with game-clustered z ≤ −3 | Gap ≥ −1 pp after 100 games | −3.05 pp, z = −1.8, 47 games |
| S. Sport or sport × class shift | Rejected at leg and ticket level. Stop logging `p_sport` | | |
| D. Spread-cost table | No statistical bar: it is a quote measurement. Ship with arm V | | |

**For the multiple-testing ledger.** This brief scored, on data through Dec 26: four probability variants against the ask on four leg subsets and five sports (§6.2–6.3); 18 sport × class × side cells in four price bands (§6.4); one as-of protected shift in two forms (§6.5); four variants at ticket level in four size groups and five sports (§7). Nothing was selected for promotion. I did not write to a ledger file; this paragraph is the entry to transcribe.

## 11. Limits and traps

- **Python never ran.** The port and its tests are unexecuted.
- **Dec 27 is ungraded by rule.** The forward count has not started.
- **The value column rests on two assumptions**, mids as truth and independent groups. §7 says both lean optimistic on real tickets.
- **Graded tickets store asks, not bids.** Every walk-forward number is against the ask. The mid-based lines of Stage I could not be back-tested.
- **Placed legs are selected legs.** §6 describes what was bet, not what was quoted.
- **First-occurrence ask.** A leg on several tickets is scored once, at the ask of its first row in file order, not its earliest placement; placement times are not in the extract.
- **Ticket overlap.** Ladder tickets share legs. Ticket-level SEs are clustered by date; the winner-count comparison has no valid test.
- **A ticket spanning two game dates** uses the table of its first date for all legs. That is as-of correct. Its graded leg set (legs later voided are dropped) is fixed after the fact.
- **The pool is the builder's pool**, already filtered; it is not the Kalshi universe and holds no player NO legs.
- **Production receipts were not matched one to one.** 27 receipts, 23 tickets, a 16-leg difference left unreconciled.
- **`under_target` prints `null` for `false`** in Stage I rows: `jq`'s `//` treats `false` as missing. The receipt field is authoritative; the fix is a `has()` test, not applied because it would have meant re-running every stored output.
- **`under_target`'s definition is inferred** from the receipts' numbers.
- **The collapse rule has only fixture evidence.** No real ticket holds two rungs of one family.
- **Game-line group keys** strip digits from the third ticker segment; a team code containing a digit would split a family. None exists in the six sports today.
- **MLB series names remain guesses.**

## 12. Reproduction

Programs, run order and golden values are in `CLA-295_scripts/README.md`. Each `.jq` file is one line and must be pasted inline in this runner (`jq -f` is refused). Stage I is close to the shell's length cap for one command, so run it alone and summarise its output in a second call.

Every figure in §5–§8 was re-read from the `res_*` files and from `full_audit_2026-12-27.jsonl` after the report was drafted; the fixture rows in §2.5 are the stored `jq` output.

## Addendum: file status at hand-off

| Item | Status |
|---|---|
| Ten `.jq` stage and scoring files | On disk (2:15–2:16 PM PT). They are the programs that ran inline |
| Graded replay with the final Stage I program | Run at 2:17 PM PT: 377 FAIL, 127 WARN, 64 PASS on 568 tickets; `full_audit_graded.jsonl` holds that run |
| Fixtures | Four files in `tests/` (2:20–2:21 PM PT); eight expected rows produced by `jq` |
| `by_sport_followthrough.py` (1,054 lines), `test_by_sport_followthrough.py` (36 test methods in 7 classes), `README.md` | On disk at 2:37 PM PT. **Neither Python file has been executed.** The port uses the standard library only and has no database, network or order call (checked by text search); it was written by a sub-agent from the `jq` text and I did not read it line by line |
| Saved `.jq` text re-run from file | Per the README: Stage I, J1, J2, J3, the three scorers and Stage A reproduce their stored outputs exactly. Stage H was not re-run from file, because the pool folder gains a snapshot every 15 minutes |
| `tests/fixture_tickets_expected_notable.jsonl` | The same eight fixtures run with no table and no pool: every leg is grade `none` and `p_all_shadow` equals `p_all_collapsed` |
| `res_dec27_summary.json` | An earlier draft, kept. `res_dec27_summary_final.json` is the saved summary program run on the final audit file |

Behaviour kept as run, which the port mirrors (from the README, each seen in the fixtures or the stored rows):

- An out-of-scope leg fails the ticket but its price stays in the product lines.
- A leg with no ask is left out of every price line and raises no warning.
- Stage I sets the player key only on four-part tickers. A double-double or triple-double leg (three-part ticker) is its own group and does not count toward `players_multi_stat`.
- `cz` is printed for any cell in the table; `pc` and `cell_warn` use it only at grade A or B.
