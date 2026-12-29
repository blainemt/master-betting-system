# CLA-251 — Implementation prototype: bench-depth minutes stability

2026-12-27, Claude (Chief Quant & Pre-Live Auditor). Catalog row NCAAB-03 (`research/discovery/niche_micro_stats_catalog.md:88`); follows the validation brief CLA-161.

## Executive summary

- **A working, tested prototype now exists**: `CLA-251_scripts/bench_minutes_stability.py` (Python 3, standard library only). It builds as-of team bench state and player minutes-stability state from box scores on disk, writes one shadow row per player and per game, and has read-side helpers for the parlay builder, the Dabble 16-leg builder, the pre-bet audit and the post-mortem. **25 unit tests pass**, including exact parity with all 1,376 team-state blocks and 13,591 leg joins of the CLA-161 `jq` tables and with 5,514 NCAAB team-games.
- **The verdict on the features does not change: shadow only, $0 stake change, no probability shift, no veto.** Team bench features (bench-minutes SD, rotation count, overlap, starter changes, composite) add nothing to walk-forward Brier on 90¢+ legs. The player-level volatile-minutes starter flag on NO ceilings reproduces exactly in Python: 532 as-of flagged legs hit 83.5% against an 89.1¢ ask (−5.7 ± 1.6 points), with a Brier change that is not significant (−0.0003 ± 0.0002).
- **One CLA-161 finding is corrected.** Its "the flag reverses on placed tickets" result (110 flagged NO legs at 90.9%) came from a name join that matched 907 of 1,466 placed NO legs and missed six whole slates. Joined by the ledger's player id, placed flagged NO legs hit 150 of 170 (88.2% against 89.0¢) and unflagged 1,166 of 1,296 (90.0% against 89.0¢). The placed-ticket evidence is neutral (gap −1.8 points, about 0.6 standard errors): no reversal and no confirmation.
- **First forward day (Dec 26, unseen by CLA-161)**: 8 flagged NO legs at 80¢+, 7 hit (87.5% against 85.2¢); 49 unflagged, 43 hit (87.8% against 87.8¢). Far too few to judge; the forward ledger is seeded with these rows.
- **Protected floors**: bench features do not separate safe \*PROT YES legs from unsafe ones on the panel (351 legs) or on Dec 26 (144 legs). \*PROT stays mandatory on every YES player prop and the audit helper reports a missing \*PROT series as a rule violation.
- **Today's shadow file is written** (`shadow_nba_2026-12-27.jsonl`, 424 player rows and 12 game rows) but is provisional: the NBA box folder has no games for slates Dec 22–24 or Dec 26, so 352 of 424 rows rest on a team window that ends 6–7 days ago. A complete nightly box pull is the first prerequisite for a real forward test.
- Promotion criteria stay frozen as CLA-161 wrote them; status after one forward day: 1 of 12 dates, 8 of 300 flagged legs.

Research and prototype only. No database was opened, no production file was edited, nothing was placed, and nothing outside `research/claude_architect/reports/` was written.

---

## 1. What was built and what ran

All files are in `research/claude_architect/reports/CLA-251_scripts/`. Python 3.13.5 was available in this session, so everything below was executed (the CLA-161 numbers came from `jq`, and its Python port had never been run).

| File | Purpose | Ran? |
|---|---|---|
| `bench_minutes_stability.py` | The prototype: loaders, as-of state, flags, shadow rows, schema validator, consumer helpers, CLI | Yes |
| `test_bench_minutes_stability.py` | 25 unit tests (hand-worked examples, leak tests, parity, schema, consumer rules) | Yes, 25 of 25 pass (`test_output.txt`) |
| `backtest_cla251.py` | Walk-forward check on the tracked panel, placed tickets and the Dec 26 forward day | Yes (`backtest_results.json`) |
| `followup_checks.py` | Join-route audit, placebo splits, tag base rates, Dabble legs | Yes (`followup_results.json`) |
| `demo_consumers.py` | Pre-bet audit and post-mortem view of one real 46-leg Dec 25 ticket | Yes (`demo_audit_output.json`) |
| `shadow_nba_2026-12-27.jsonl` | Today's shadow rows (424 player, 12 game) | Built by the CLI |
| `forward_ledger_2026-12-26.jsonl` | 248 graded Dec 26 legs with frozen flags (the forward ledger seed) | Built |
| `postmortem_placed_misses_dec01_dec25.jsonl` | 270 missed placed NBA legs with minutes tags | Built |

Commands (from the repo root; `S` = `research/claude_architect/reports/CLA-251_scripts`, `R` = `research/claude_architect/reports`):

```
python3 -B -m unittest discover -v -s S -p "test_*.py"
python3 -B S/bench_minutes_stability.py selftest --box R/CLA-147_scripts/g147.jsonl --ref R/CLA-161_scripts/nba_bench_state.jsonl
python3 -B S/bench_minutes_stability.py shadow --box R/CLA-147_scripts/g147.jsonl --targets R/CLA-236_scripts/targets_2026-12-27.jsonl --slate 2026-12-27 --out S/shadow_nba_2026-12-27.jsonl
python3 -B S/backtest_cla251.py
python3 -B S/followup_checks.py
python3 -B S/demo_consumers.py
```

Inputs read (all JSON or JSONL):

| Input | Use |
|---|---|
| `R/CLA-147_scripts/g147.jsonl` | 344 NBA games of 2026-27 in slim layout (box minutes, starters, scores) |
| `data/raw/nba_v2/summary/*.json` | Raw ESPN summaries; the loader is tested against the slim table on every 12th file (29 of 29 equal) |
| `R/CLA-161_scripts/nba_bench_state.jsonl`, `nba_legs161.jsonl`, `ncaab_bench_state.jsonl`, `dabble_nba161.jsonl` | Parity references and the tracked-leg panel (13,215 tracked legs, 376 \*PROT) |
| `R/CLA-069_scripts/pbp_game_2027.jsonl`, `R/CLA-044_scripts/analysis_2027.jsonl` | NCAAB player lists and game table |
| `research/loss_autopsy/legs_all.jsonl` | Placed tickets, Dec 1–25 |
| `R/CLA-236_scripts/fwd26_legs.jsonl`, `targets_2026-12-27.jsonl` | Graded Dec 26 legs; today's player list |

The CLA-161 port (`CLA-161_scripts/cla161_bench_stability_shadow.py`) was also run once, read-only: its self-test passes (568 team-games, 0 mismatches). The new module supersedes it.

---

## 2. Feature definitions (exact)

**Point-in-time rule.** Slate date = tip time (UTC) minus 10 hours. A state for slate *d* uses only games whose slate date is strictly before *d*. A player's team is the last team he appeared for before *d*. Two tests enforce this (`test_same_slate_game_is_not_used`, `test_future_games_do_not_change_the_state`).

**Team state** (`bench_state`), from the team's last *W* games before the slate. NBA: *W* = 10, needs 5, blowout margin 15. NCAAB: *W* = 8, needs 4, blowout margin 20. A player counts in a game only with more than 0 minutes.

| Field | Definition |
|---|---|
| `bmm`, `bsd` | Mean and sample SD of bench minutes (sum of non-starters' minutes) per game |
| `bsdnb` | SD of bench minutes over window games with absolute margin under the blowout line; needs 4 |
| `n10m`, `n10sd` | Mean and SD of the count of players with 10+ minutes |
| `jac` | Mean Jaccard overlap of the 10+ minute sets of consecutive games |
| `stchg` | Mean number of starters not in the previous game's starting five |
| `bpl`, `nbp` | Mean over qualifying bench players of the SD of each one's minutes across the window (0 for a missed game). Qualifying: appeared in 3+ window games, started under half, window mean 5+ minutes. `nbp` is how many qualify |
| `inst` | Mean of four z-scores: `bsd`, `bpl`, −`jac`, `stchg`. NBA constants (mean / SD): 13.86 / 4.43, 7.22 / 1.44, 0.79 / 0.07, 0.68 / 0.43. NCAAB: 17.12 / 6.52, 6.08 / 1.50, 0.77 / 0.09, 0.50 / 0.46 |

**Player state** (`player_state`), from the player's last 10 appearances before the slate.

| Field | Definition |
|---|---|
| `pn`, `psr` | Games in the window; share started |
| `pmm`, `pmsd`, `pmed` | Mean, sample SD and median of minutes |
| `pmin_lo`, `pmin_hi` | Lowest and highest minutes in the window |
| `pmm_nb` | Mean minutes over window games that were not blowouts; needs 3. This is the blowout-free reference CLA-161 §5.3 recommended for minutes floors |
| `n_short` | Window games with minutes at least 8 below `pmm` (new in this brief; descriptive only) |

**Flags** (cuts frozen from CLA-161, not re-tuned):

- `is_starter` = `pn ≥ 5` and `psr ≥ 0.5`.
- `flag_vol_starter` = `is_starter` and `pmsd ≥ 6.0`.
- `flag_deep_rot` = team `n10m ≥ 9.6`.
- `vol_starter_fresh` = `flag_vol_starter` and `status == "OK"` (an added column; it does not replace the frozen flag).

**Row status**: `NO_HISTORY` (player never seen), `THIN_HISTORY` (`pn` < 5), `TEAM_CHANGED` (history team differs from tonight's listed team), `STALE` (last game more than 7 days before the slate), else `OK`.

**Game row** (for totals and spreads): `stchg_game`, `n10m_game`, `inst_game`, `bsd_game`, `jac_game` = mean of the two teams' values; null unless both teams have a state.

---

## 3. Shadow-output schema

Schema id `cla251.bench_minutes_stability.v1`. JSON Lines, one object per line, file name `shadow_nba_<slate>.jsonl`. `validate_row` rejects any row whose `action` is not `LOG_ONLY` or whose `p_shift` or `stake_shift_usd` is not 0.

### 3.1 Player row (`row_type: "player"`), one per player per scheduled game

| Field | Type | Meaning |
|---|---|---|
| `schema`, `row_type`, `sport`, `mode`, `action` | string | Fixed: schema id, `player`, `NBA`, `shadow`, `LOG_ONLY` |
| `generated_at_utc`, `slate_date` | string | Build time; slate the row is for |
| `state_cutoff`, `cutoff_lag_days` | string, int | Newest slate in the box index; days of box scores missing before the slate (0 = yesterday is in) |
| `event_id`, `tip_utc` | string | ESPN event id and tip time |
| `player_id`, `player_name` | string | ESPN athlete id and display name |
| `player_key` | string | Lowercase letters-only name (the join key the leg panels and Dabble rows use) |
| `kalshi_player_token` | string | First initial + surname, upper case; a heuristic for Kalshi tickers |
| `team`, `opponent` | string | Tonight's listed team and opponent |
| `status`, `stale_days`, `last_game_sd` | string, int, string | §2 status; days since the player's last game on disk |
| `pn`, `psr`, `pmm`, `pmsd`, `pmed`, `pmin_lo`, `pmin_hi`, `pmm_nb`, `n_short` | number | §2 player state |
| `team_games`, `team_last_sd`, `team_stale_days` | int, string, int | Window size; last team game on disk; its age |
| `n10m`, `n10sd`, `bsd`, `bsdnb`, `bmm`, `bpl`, `jac`, `stchg`, `inst` | number | §2 team state |
| `is_starter`, `flag_vol_starter`, `flag_deep_rot`, `vol_starter_fresh` | bool | §2 flags |
| `p_shift`, `stake_shift_usd` | number | Always 0.0 in v1 |
| `audit_note` | string or null | Ready-made advisory line when `flag_vol_starter` is true |

Example (from today's file, numbers shortened):

```json
{"schema":"cla251.bench_minutes_stability.v1","row_type":"player","sport":"NBA","mode":"shadow","action":"LOG_ONLY",
 "slate_date":"2026-12-27","state_cutoff":"2026-12-25","cutoff_lag_days":1,"event_id":"401910195",
 "player_id":"4432639","player_name":"Jabari Smith Jr.","player_key":"jabarismithjr","kalshi_player_token":"JSMITH",
 "team":"HOU","opponent":"OKC","status":"OK","stale_days":7,"last_game_sd":"2026-12-20",
 "pn":10,"psr":1.0,"pmm":28.7,"pmsd":7.4841,"pmed":29.5,"pmin_lo":12,"pmin_hi":38,"pmm_nb":28.2857,"n_short":1,
 "team_games":10,"team_last_sd":"2026-12-20","team_stale_days":7,"n10m":9.0,"bsd":19.9388,"jac":0.7066,"stchg":1.0,"inst":0.8035,
 "is_starter":true,"flag_vol_starter":true,"flag_deep_rot":false,"vol_starter_fresh":true,"p_shift":0.0,"stake_shift_usd":0.0}
```

### 3.2 Game row (`row_type: "game"`), one per scheduled game

`schema`, `row_type`, `sport`, `mode`, `action`, `generated_at_utc`, `slate_date`, `state_cutoff`, `cutoff_lag_days`, `event_id`, `tip_utc`, `teams` (two abbreviations), `team_last_sd` (two dates), `status` (`OK` or `NO_TEAM_STATE`), `stchg_game`, `n10m_game`, `inst_game`, `bsd_game`, `jac_game`, `p_shift`, `stake_shift_usd`.

### 3.3 Forward-ledger row (`…v1.ledger`) and post-mortem row (`…v1.pm`)

- Ledger: `slate_date`, `ticker`, `side`, `ask`, `tickets`, `player_id`, `team`, `pn`, `psr`, `pmm`, `pmsd`, `n10m`, `flag_vol_starter`, `flag_deep_rot`, `placed`, `result`. This is the table the promotion criteria (§9) count.
- Post-mortem: `slate_date`, `ticker`, `side`, `ask`, `player_id`, `minutes`, `pmm`, `pmsd`, `tags`. Tags: `MIN_HIGH` / `MIN_LOW` / `MIN_NORMAL` (tonight's minutes 4+ above, 4+ below, or within 4 of `pmm`), `BLOWOUT` (final margin at or over the blowout line), `VOL_STARTER`, `DEEP_ROT`, `MISS_CEILING_ON_EXTRA_MINUTES` (missed NO leg with `MIN_HIGH`), `MISS_FLOOR_ON_SHORT_MINUTES` (missed YES leg with `MIN_LOW`), `NO_STATE`.

### 3.4 How each consumer reads it

| Consumer | Join | What it gets | What it must not do in v1 |
|---|---|---|---|
| Kalshi parlay builder (`research/live_snipe/fast_parlay_placer.py:543` `build_wave`) | `index_rows(rows)` then `find_row(leg, lookup)` by `player_id`; fallback by name | `annotate_leg(leg, row)` → flags, notes, `prot_ok`, `swap_policy` | Change a price, a rung, a stake or the leg set |
| Dabble 16-leg builder (`research/dabble_tracking/build_dabble16_v2.py:601` `constraint_violations`, `N_LEGS = 16` at `:79`) | Dabble legs carry `player` names, so `find_row` uses `name:<player_key>` | Flags as extra columns on each leg | Change selection; a slip is exactly 16 legs |
| Pre-bet audit (`fast_parlay_placer.py:709` `run_prebet_audit`, which calls `audit_ticket_prebet` in `preplacement_gate.py`) | `audit_ticket(legs, lookup, venue)` | `violations` (standing rules) and `advisories` (bench flags); `block_from_bench_flags` is always false | Turn an advisory into a block |
| Tail-total booster builder (`research/live_snipe/tail_total_boosters.py`) | Game row by `event_id` | `stchg_game` and the other game means | Filter boosters on them |
| Post-mortem (loss-autopsy pipeline) | Player row by `player_id` + `slate_date` | `postmortem_tags(leg, row, minutes, margin)` | — |

Notes on the helpers:

- `annotate_leg` accepts `ask` or `side_ask` (the placer's field, `preplacement_gate.py:140`) and treats a leg as protected with the same test production uses (`tail_total_boosters.py:190-193`: `protected_picks is True` or a series ending in `PROT`). A Kalshi YES player prop that is not protected gets `prot_ok: false` and the audit lists it under `violations`.
- `audit_ticket(..., "dabble")` lists a violation when the slip is not exactly 16 legs.
- `pick_replacement(leg, candidates, on_ticket_players, capped_keys)` implements the standing switch rule for later use: it returns a **different player** in the same market and side with an ask within 2¢, not flagged, not capped and not already on the ticket, ranked by true probability; it never returns the same player at another rung, and returns nothing when no such leg exists (the leg is then dropped, never tightened). It is not called by anything in v1.
- `find_row` matches by id first. The Kalshi token is a heuristic: on today's slate one token is shared by two players (`OKC|JWILLIAMS`), and `index_rows` maps a shared token to no match so that a wrong row is never attached.
- The shadow ledger at `research/live_snipe/shadow_ledger.py:19` is a SQLite file; this prototype neither reads nor writes it. Rows go to JSONL.

Demo on a real ticket (`demo_audit_output.json`): the largest all-NBA placed ticket of Dec 25 (46 legs) returns 0 violations (every YES player prop is a \*PROT series), 4 volatile-starter advisories on NO legs, 3 deep-rotation advisories on YES legs at 90¢+, and no block.

---

## 4. Unit tests

`python3 -B -m unittest discover -s S -p "test_*.py"` → 25 tests, all pass in about 3 seconds.

| Group | Examples |
|---|---|
| Numerics (3) | `sd([2,4,4,4,5,5,7,9]) = 2.13809`; `jaccard([1,2,3],[2,3,4]) = 0.5`; tip 03:30 UTC Dec 26 → slate Dec 25; `kalshi_token("Jaren Jackson Jr.") = "JJACKSON"` |
| Hand-worked team state (5) | Five synthetic games with bench minutes 80, 80, 64, 80, 80 and rotation counts 9, 8, 8, 9, 9 → `bmm` 76.8, `bsd` 7.15542, `bsdnb` 8.0 (the +20 game removed), `n10m` 8.6, `jac` 8/9, `stchg` 0.5, `bpl` 2.60332, `nbp` 4. A game on the slate itself is excluded. Appending a later game leaves the state unchanged |
| Flags (3) | Minutes 36, 35, 12, 34, 36, 20, 35, 37, 33, 36 → SD above 6, flagged; same SD with start share 0.4 → not flagged; SD 5.99 → not flagged; 4 games → not flagged; boundaries 6.0 and 0.5 flag. `n10m` 9.6 flags, 9.5 does not |
| Shadow rows (5) | Row validates and is `LOG_ONLY`; the four statuses; a row edited to `action: "VETO"` or `p_shift: −0.05` fails validation; minutes 36, 12, 36, 12, 36 → `pmsd` 13.1453, `n_short` 2, and the frozen flag stays true when the row is stale while `vol_starter_fresh` turns false |
| Consumers (5) | YES prop on `KXNBAPTS-…` → violation, on `KXNBAPTSPROT-…` → none; NO legs need no \*PROT; Dabble 15 legs → violation, 16 → none; replacement is another player and never the same player at a tighter rung; post-mortem tags |
| Parity with `jq` (2) | 1,376 team-state blocks (`pre` and `post` of 688 team-games), 10 fields each, within 1e-9; 13,591 leg joins (`pn`, `psr`, `pmm`, `pmsd`, team, five team fields) with 0 mismatches |
| Raw loader (1) | Every 12th ESPN summary (29 files): teams, scores and every `(team, player, started, minutes)` equal the slim table |
| NCAAB (1) | 5,514 team-games: `pre` state equals the CLA-161 table on seven fields |

---

## 5. Walk-forward results

One season; tracked panel of 12,154 legs after filters (quote under 5¢ wide, team state present, player has 5+ games), 17 slate dates, Dec 3–25. Standard errors are clustered by slate date. "[WF]" means the cut or shift came only from earlier dates (first four dates are training only, 13 test dates). "[IS]" means the frozen cut applied to all dates. All numbers were recomputed by the prototype.

### 5.1 Volatile-minutes starter flag on NO legs at 80¢+

| Test | Flagged: legs, hit %, ask %, gap ± SE | Unflagged |
|---|---|---|
| Cut = 80th percentile of earlier dates (5.88–6.20) [WF] | 532, 83.5, 89.1, **−5.7 ± 1.6** | 4,186, 88.7, 89.2, −0.6 ± 0.8 |
| Frozen 6.0 cut, test dates only | 596, 82.6, 89.2, −6.6 ± 1.6 | 4,122, 88.9, 89.2, −0.4 ± 0.8 |
| Frozen 6.0 cut, all dates [IS] | 665, 82.9, 89.2, −6.3 ± 1.5 | 4,790, 88.8, 89.2, −0.5 ± 0.7 |
| … 90¢+ [IS] | 323, 87.6, 93.6, −6.0 ± 1.4 | 2,342, 93.9, 93.8, +0.2 ± 0.6 |
| … 80–90¢ [IS] | 342, 78.4, 84.9, −6.5 ± 1.8 | 2,448, 83.9, 84.9, −1.1 ± 0.8 |

Flagged legs did worse than unflagged legs on 10 of the 12 test dates that had both. The first and third rows match CLA-161 to the leg.

Calibration on the 13 test dates, frozen flag [WF shift]. "Shifted" is the mid plus the flag-cell miss learned on earlier dates, shrunk with weight 50.

| Ask band | Flagged: legs / ask / mid / shifted / realised | Unflagged: legs / ask / mid / shifted / realised |
|---|---|---|
| 80–85¢ | 136 / 82.3 / 81.5 / 76.8 / 71.3 | 937 / 82.1 / 81.2 / 81.6 / 80.1 |
| 85–90¢ | 169 / 87.1 / 86.3 / 81.2 / 83.4 | 1,165 / 87.1 / 86.3 / 86.6 / 87.0 |
| 90–95¢ | 183 / 91.8 / 90.9 / 86.1 / 85.8 | 1,248 / 92.1 / 91.2 / 91.6 / 93.0 |
| 95¢+ | 108 / 96.8 / 95.7 / 90.7 / 89.8 | 772 / 96.6 / 95.5 / 95.8 / 95.5 |

Brier score, 4,718 test legs: mid 0.10159; mid plus the average earlier miss 0.10168; flag-shift arm 0.10137. Arm minus baseline −0.00032 ± 0.00018 (z = −1.7); arm minus mid −0.00022 ± 0.00022 (z = −1.0). On the 596 flagged legs alone: mid 0.14269, shifted 0.14022, production calibrated probability 0.14327. **The hit-rate gap is clear on the panel; the Brier gain is not significant**, so there is still no case for a probability shift.

### 5.2 Team bench features (the catalog's own features)

Walk-forward Brier with a tercile shift, 13 test dates. Negative is better.

| Family | Test legs | Hit % | Brier mid | `inst` arm − baseline | `n10m` arm − baseline | `pmsd` (player) arm − baseline |
|---|---|---|---|---|---|---|
| YES 90¢+ | 899 | 91.2 | 0.07993 | +0.00043 ± 0.00028 | −0.00026 ± 0.00039 | +0.00002 ± 0.00044 |
| NO 90¢+ | 2,311 | 93.1 | 0.06371 | +0.00014 ± 0.00015 | −0.00001 ± 0.00012 | −0.00016 ± 0.00008 |

No team arm beats the raw mid (arm minus mid: +0.00080, +0.00011, +0.00021, +0.00005). The only arm below the mid is the player's own minutes SD on NO 90¢+ (−0.00010 ± 0.00010). This agrees with CLA-161 §6.3: **reject the team features as probability inputs.**

### 5.3 Protected (\*PROT) YES floors

| Sample | Split | Legs | Hits | Hit % | Ask % | Gap |
|---|---|---|---|---|---|---|
| Panel, Dec 21–25 | All | 351 | 299 | 85.2 | 88.9 | −3.7 ± 1.0 |
| | Deep rotation / not | 161 / 190 | 138 / 161 | 85.7 / 84.7 | 88.4 / 89.4 | −2.7 ± 2.1 / −4.6 ± 1.8 |
| | Volatile starter / not | 43 / 308 | 35 / 264 | 81.4 / 85.7 | 88.4 / 89.0 | −7.0 ± 4.0 / −3.3 ± 1.0 |
| | Ask 96¢+ / under 96¢ | 37 / 314 | 37 / 262 | 100 / 83.4 | 97.6 / 87.9 | +2.4 / −4.5 ± 1.2 |
| Forward, Dec 26 | All | 144 | 126 | 87.5 | 90.8 | −3.3 |
| | Deep rotation / not | 78 / 66 | 67 / 59 | 85.9 / 89.4 | 88.9 / 93.0 | −3.0 / −3.6 |
| | Volatile starter | 15 | 13 | 86.7 | 91.5 | −4.9 |

Protected floors run 3–5 points under their ask whatever the bench looks like, on the panel and on the forward day. The only split that separates them is price (96¢+ went 37 of 37), which earlier briefs already reported. **No bench feature is a protected-floor filter.**

### 5.4 Deep-rotation flag on YES legs at 90¢+ (a rejected lead, still logged)

| Sample | Flagged: legs, hit %, ask %, gap | Unflagged |
|---|---|---|
| Panel [IS] | 413, 88.9, 92.3, −3.5 ± 1.3 | 598, 93.6, 92.6, +1.0 ± 0.8 |
| Placed tickets, Dec 1–25 | 151, 86.1, 91.9, −5.8 ± 2.8 | 160, 94.4, 92.2, +2.2 ± 2.2 |
| Placed, 80–90¢ (placebo) | 154, 86.4, 86.3, +0.1 ± 2.6 | 168, 83.9, 85.5, −1.6 ± 3.4 |
| Placed 90¢+, before Dec 16 / from Dec 16 | 70, −8.9 ± 5.2 / 81, −3.1 ± 2.5 | 76, +4.3 ± 3.5 / 84, +0.4 ± 2.5 |
| Placed 90¢+ by market (hits/legs) | assists 25/32, points 21/25, rebounds 55/63, threes 28/30 | 27/28, 24/27, 75/79, 25/26 |
| Forward, Dec 26 | 37, 91.9, 94.7, −2.8 | 57, 93.0, 94.7, −1.7 |

New here: the pattern also shows on the legs we bought. That is not independent evidence, because the placed legs come from the same 13 slates and the same market universe as the panel. The 80–90¢ placebo fails again, assists carry most of it, protected legs do not show it (§5.3), and the first forward day shows no separation. **Stays log-only** under CLA-161's criteria (§9.2).

---

## 6. Placed tickets: a correction to CLA-161 §8.3

CLA-161 matched placed legs to players by name and reported that flagged NO legs beat their ask (110 legs, 90.9%), and it made that sign a blocking condition. The ledger carries an ESPN `player_id` on most rows, and on six slates (Dec 15, 17, 18, 21, 22, 23) the name route matches no leg at all.

| Placed NBA NO legs, unique, player has 5+ games | Legs | Hits | Hit % | Ask % | Gap ± SE |
|---|---|---|---|---|---|
| Name route only (reproduces CLA-161): flagged | 110 | 100 | 90.9 | 87.7 | +3.2 ± 2.4 |
| … unflagged | 797 | 712 | 89.3 | 88.1 | +1.2 ± 1.2 |
| Legs the name route missed: flagged | 60 | 50 | 83.3 | 91.3 | −8.0 ± 6.8 |
| … unflagged | 499 | 454 | 91.0 | 90.3 | +0.6 ± 1.0 |
| **All, joined by player id: flagged** | **170** | **150** | **88.2** | **89.0** | **−0.8 ± 2.8** |
| **… unflagged** | **1,296** | **1,166** | **90.0** | **89.0** | **+1.0 ± 0.8** |
| All at 80¢+: flagged / unflagged | 159 / 1,205 | 143 / 1,096 | 89.9 / 91.0 | 90.3 / 90.2 | −0.3 ± 2.9 / +0.7 ± 0.8 |

Flagged placed NO legs by market (hits/legs): threes 38/43, assists 21/23, points 41/49, rebounds 37/41, steals 10/10, blocks 2/2, steals + blocks 1/2.

Reading: with the full join the flagged legs sit 1.8 points below the unflagged ones in hit rate, about 0.6 standard errors. The placed-ticket evidence neither contradicts the panel nor supports it. The gap between the panel (−5.7) and the placed set (−0.8) is still real and still unexplained: placed legs pass the live gates, are priced at placement and include markets the panel lacks.

---

## 7. First forward day: Dec 26

Source: 328 unique graded legs from real Dec 26 combos (`CLA-236_scripts/fwd26_legs.jsonl`, built from `data/real_kalshi_combos.jsonl`, whose rows carry `source: "kalshi_api_fill"`, so these are legs we bought), of which 248 have a matched player, an ask and a grade. Whether any of them was placed after its game started was not checked. State is as of the Dec 26 slate (games through Dec 25 on disk). Cuts frozen. No leg of this slate was in CLA-161. The ask is the median ask across the tickets carrying the leg; no bid is recorded, so the 5¢ width filter cannot be applied.

| Legs | Flagged: legs, hits, hit %, ask % | Unflagged |
|---|---|---|
| NO, all prices (volatile starter) | 9, 8, 88.9, 84.6 | 69, 59, 85.5, 84.4 |
| NO at 80¢+ (the promotion sample) | 8, 7, 87.5, 85.2 | 49, 43, 87.8, 87.8 |
| YES at 90¢+ (deep rotation) | 37, 34, 91.9, 94.7 | 57, 53, 93.0, 94.7 |

The nine flagged NO legs are on six players (Murray-Boyles three, Ingram two, Bailey, Flemings, Jackson, Gafford one each); the one miss is Bailey under 8 rebounds. Nothing can be concluded from eight legs. They are the first rows of `forward_ledger_2026-12-26.jsonl`.

---

## 8. Added columns and the post-mortem view

### 8.1 Short games in the window (`n_short`) [IS, descriptive]

CLA-161 proposed a mechanism: a starter's wide minutes range usually means shortened games sit in his window, so his trailing mean understates a normal night. The new column measures that directly.

| Starters' NO legs at 80¢+ | Panel: legs, hit %, ask %, gap | Placed: legs, hit %, ask %, gap |
|---|---|---|
| `n_short` = 0 | 2,289, 88.3, 88.9, −0.6 ± 0.5 | 498, 91.6, 89.9, +1.6 ± 1.5 |
| `n_short` = 1 | 1,351, 87.5, 89.0, −1.5 ± 1.1 | 378, 89.7, 90.1, −0.4 ± 0.8 |
| `n_short` ≥ 2 | 331, 81.6, 89.6, −8.0 ± 2.6 | 67, 86.6, 90.7, −4.1 ± 5.7 |

- 625 of the 665 flagged panel legs have at least one short game; flagged legs with none: 40 legs, −3.8 ± 7.8.
- A short game without a high SD does nothing: 1,057 unflagged legs with `n_short` ≥ 1 sit at −0.7 ± 0.8.
- Median minus mean of 2+ minutes: 368 legs, −6.1 ± 2.3; the rest −1.1 ± 0.6.
- Staleness: flagged legs whose player last appeared more than 7 days before the slate are only 29 legs (−0.5 ± 8.5); fresh flagged legs 636 (−6.6 ± 1.6).

The ordering is the same on the panel and on placed tickets, and it is not significant on placed tickets. `n_short ≥ 2` was found by looking at this panel, so it is a second, pre-registered shadow column (§9.3), not a rule.

### 8.2 Post-mortem tags on placed legs

On placed legs with a recorded minutes value:

| Side | Tag | Legs | Share of hits | Share of misses | Hit % when tagged | Hit % otherwise |
|---|---|---|---|---|---|---|
| NO | `MIN_HIGH` (4+ minutes above the window mean) | 1,444 | 27.6% | 42.9% | 85.0 | 91.8 |
| YES | `MIN_LOW` (4+ minutes below) | 752 | 14.8% | 35.7% | 69.6 | 88.0 |

Of 152 missed placed NO legs, 65 came with extra minutes and 9 with short minutes; of 118 missed YES legs, 42 came with short minutes and 17 with extra minutes. These are realised minutes, so they explain misses after the fact and predict nothing. They give the post-mortem a consistent label for "missed because the minutes were different" (`postmortem_placed_misses_dec01_dec25.jsonl`, 270 rows).

### 8.3 Dabble NBA legs

359 graded Dabble NBA legs with a state: Less legs on volatile starters 29 of 42 (69.0% against a builder probability of 67.0%), other Less legs 156 of 242 (64.5% against 66.6%); More legs on deep-rotation teams 27 of 39, others 21 of 36. Nothing distinguishable at these sizes. **No change to Dabble selection; slips stay at exactly 16 legs.** The flags are available to the builder as extra columns only.

---

## 9. Promotion criteria and status

### 9.1 Volatile-minutes starter flag on NO legs (criteria frozen in CLA-161 §11.1, unchanged)

Sample: forward ledger rows only, from Dec 26 on; NO legs asked at 80¢+; quote under 5¢ wide where a bid exists; 6.0 cut frozen. Promote to a switch-player advisory (via `pick_replacement`; never a tighter rung on the same player, never a probability shift) only if all six hold.

| # | Condition | Status after Dec 26 |
|---|---|---|
| 1 | 12+ new slate dates, 300+ flagged legs, 60+ of them placed | 1 date, 8 flagged legs, 8 placed |
| 2 | Flagged hit rate minus ask ≤ −3.0 points, date-clustered z ≤ −2.0 | +2.2 on 8 legs; not assessable |
| 3 | Flagged minus unflagged gap ≤ −3.0 points | +2.2 on 8 legs; not assessable |
| 4 | Flagged worse than unflagged on 60%+ of dates with 10+ flagged legs | no qualifying date yet |
| 5 | Placed flagged NO legs hit 2.0+ points below placed unflagged NO legs | Dec 1–25 baseline is −1.8 (CLA-161 reported +1.6 from the partial join); forward −0.3 on 8 legs |
| 6 | Walk-forward Brier of the shifted probability on flagged legs no higher than the mid's | not assessable |

Retire if the gap is above −1.5 points at 300 flagged legs, or if condition 5 has the wrong sign at 100 placed flagged legs. Pace: the tracked panel produced about 42 flagged NO legs per slate and placed tickets about 14, so the 12-date minimum binds if every tracked candidate leg is logged (about two to three weeks of complete slates), and 300 legs takes five weeks or more if only bought legs are logged. The shadow build should therefore log every candidate leg, not only placed ones.

### 9.2 Deep-rotation flag on YES floors (CLA-161 §11.2, unchanged)

Log only. Revisit only if 300 forward flagged YES legs at 90¢+ show ≤ −3.0 points with z ≤ −2.5, and the 80–90¢ band shows the same sign at z ≤ −1.5, and \*PROT legs show the same sign. Status: 37 forward legs, −2.8; the 80–90¢ and \*PROT conditions currently fail on existing data. Retire at 300 legs otherwise.

### 9.3 `n_short ≥ 2` starter column on NO legs (new, set now before any forward data)

Same sample and thresholds as §9.1 conditions 1–4, with z ≤ −2.3 in condition 2 because it is a second look at the same idea. It is judged only alongside §9.1: if §9.1 retires, this retires with it.

### 9.4 Team bench instability, starter-change rate on NBA totals, NCAAB bench depth

Unchanged from CLA-161 §11.3–11.5: rejected, logged for post-mortems, no criteria. `stchg_game` is written on every game row so that the NBA total-floor cell can be checked once 150 real YES-over legs at 90¢+ with quotes exist.

### 9.5 Data gate that applies to all of the above

No forward count is valid on stale states. A slate counts toward §9.1 only if at least 95% of its player rows have `team_stale_days ≤ 3` and `cutoff_lag_days = 0`. Dec 26 is counted here with that caveat stated: its states were complete only through Dec 21 for most teams.

---

## 10. What this means for each product

| Product | Finding | Action |
|---|---|---|
| Protected star floors (\*PROT YES) | No bench feature separates safe from unsafe floors on 351 panel legs or 144 forward legs | None. \*PROT stays mandatory on every YES player prop; Protected Picks stays enabled on every Kalshi parlay; the audit helper flags a missing \*PROT series |
| NO ceilings | Panel −5.7 ± 1.6 on flagged starters; placed legs −0.8 ± 2.8; forward 7 of 8 | Advisory line in the pre-bet audit, $0. If promoted later and a flagged rung is in play or at its exposure cap, switch to a different player; never drop to a tighter rung |
| Right-tail breakouts | Missed NO ceilings came with 4+ extra minutes 43% of the time (28% for hits). Volatile starters are where extra-minute nights are least expected by a trailing mean | `pmin_hi`, `pmed`, `n_short` are on every row for the breakout study to test; no YES tail claim is made here |
| Tail-total and spread boosters | Team features null (CLA-161); nothing new | Game rows carry `stchg_game`; no filter |
| Dabble 16-leg | Flat on 359 legs | Columns only; slips stay exactly 16 legs |
| Combo multiplier efficiency | Swapping one flagged 89¢ NO leg for an unflagged one at the same ask costs no multiplier. On a $10 six-leg ticket of 89¢ legs paying about $20.12, the swap is worth about $0.57 of expected return if the panel gap is true and about $0.20 if the placed-leg gap is | Not claimed; decided by §9.1 |
| Pre-bet audit | `audit_ticket` returns standing-rule violations and bench advisories separately | Wire as a read-only lookup beside `run_prebet_audit` (owner's decision; no production file was touched) |
| Post-mortem | Minutes tags label 107 of 270 placed misses as minutes-driven | Add `tags`, `pmm`, `pmsd` to the missed-leg record |
| NCAAB | State builder verified on 5,514 team-games; the feature is closed for NCAAB (CLA-161 §5) | `pmm_nb` is the blowout-free reference mean for whoever owns the NCAAB minutes projection |

Stake impact of everything in this report: $0.

---

## 11. Data prerequisites and known gaps

- **Box-score holes.** `data/raw/nba_v2/summary/` holds 344 games. It has none for slates Nov 18–30, Dec 22–24 or Dec 26, and 2 for Dec 25. "Last 10 games" therefore means last 10 on disk. For today's file the newest team game on disk is Dec 21 for 18 teams, Dec 20 for 7, Dec 25 for 4 and Dec 19 for 1, so 352 of 424 player rows have `team_stale_days` of 6 or 7, 85 rows are `STALE`, and only 22 of the 33 flagged starters are `vol_starter_fresh`. Treat today's flags as a format sample.
- **Prerequisite for a real forward test:** a complete nightly ESPN summary pull before the shadow build (owner's job; the module reads the raw summaries directly through `load_espn_summary`).
- **Tracked quotes are not fills.** The panel uses the last pre-tip quote of every tracked leg; placed legs are a gated subset priced at placement (§6).
- **Dec 26 legs** have no bid, and their ask is a median over tickets.
- **Kalshi token** is a heuristic; join by `player_id` where the leg has one.

---

## 12. Limits and what was not verified

- One season, 17 slate dates on the panel and 13 on placed tickets; date-clustered errors rest on 12–17 clusters. One forward day.
- Both leads were found by searching in CLA-161 (about 530 tests); neither clears a multiplicity cut of |z| ≥ 3.9. `n_short ≥ 2` was found on the same panel in this brief.
- The as-of percentile in §5.1 uses the value at index `int(0.8 × n)` of the sorted earlier-date values; it reproduces CLA-161's counts exactly, but a different percentile rule would move a few legs.
- The Brier arm in §5.1 uses the frozen flag where CLA-161 used the as-of flag, so its arm value (0.10137) differs slightly from CLA-161's (0.10151); mid and baseline match.
- Not verified: why the ledger's `player` field fails the name join on six slates (only the effect was measured); whether the ledger's `result` for late-December legs has the cash-out and slip-death issues other briefs reported for ticket-level fields (leg-level `result` was used, as in CLA-161); the Kalshi ticker token format beyond the examples seen.
- No NCAAB shadow file was produced: the feature is closed for NCAAB, there is no Kalshi NCAAB player market on disk, and the NCAAB box extract ends Dec 23. Only the state builder was verified for NCAAB.
- NFL, NCAAF, NHL and MLB have no bench-rotation counterpart in the box data on disk; nothing here applies to them.
- The saved worker note for CLA-161 still says the flag "reverses on placed tickets". This session's write guard confines writes to `research/claude_architect/reports/`, so that note was not corrected; §6 and the scripts `README.md` carry the correction.
- Production line numbers cited in §3.4 are from the working tree as read at about 7:48 AM PT on Dec 27; other agents edit those files.

---

## 13. Files

All under `research/claude_architect/reports/CLA-251_scripts/`.

| File | Content |
|---|---|
| `README.md` | How to run, inputs, outputs |
| `bench_minutes_stability.py` | Prototype module and CLI |
| `test_bench_minutes_stability.py`, `test_output.txt` | 25 tests and their verbose output |
| `backtest_cla251.py`, `backtest_results.json`, `backtest_stdout.txt` | §5, §6 (headline), §7 |
| `followup_checks.py`, `followup_results.json`, `followup_stdout.txt` | §5.4, §6 (join routes), §8 |
| `demo_consumers.py`, `demo_audit_output.json`, `demo_stdout.txt` | §3.4 demo |
| `shadow_nba_2026-12-27.jsonl` | 424 player rows, 12 game rows |
| `forward_ledger_2026-12-26.jsonl` | 248 forward legs with frozen flags and results |
| `postmortem_placed_misses_dec01_dec25.jsonl` | 270 missed placed legs with tags |
