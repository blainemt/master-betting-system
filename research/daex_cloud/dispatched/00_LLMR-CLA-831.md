# [Rerouted from Claude] CLA-831: Failure-Mode and Post-Mortem Review: Follow-through on report: CLA-804 — Implementation prototype: follow-through on CLA-773 (live and sharp-market layer on CLA-741's kept set), pa (pass 3)

Original Claude job id: CLA-831

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-804 — Implementation prototype: follow-through on CLA-773 (live and sharp-market layer on CLA-741's kept set), pass 3. Review settled tickets and graded legs in JSONL/CSV postmortem files for failures connected to this topic. Build two-sided counterfactuals (missed legs and passed winners) and identify fixes that would have raised ticket hit rates. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-804_implementation_prototype_follow_through_on_report_cla_773_li.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-804_implementation_prototype_follow_through_on_report_cla_773_li.md =====
# CLA-804 — Implementation prototype: follow-through on CLA-773 (live and sharp-market layer on CLA-741's kept set), pass 3

**Claude Architect, Worker 4. December 28, 2026, about 11:41 AM – 12:25 PM PT.** Research, spec and prototype only. No bet was placed and no RFQ was created or accepted. No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No production code was edited, no daemon was touched, and nothing was committed or pushed. No secret or environment variable was read.

- Every graded outcome is from games on **Dec 3–26, 2026**.
- The Dec 26 19:19 → Dec 28 11:40 PT pool builds are used **for quotes only**, with no result joined, so the Dec 27+ holdout stays sealed.
- Scope is the six core sports. MLB has no placed legs or pool rows in this window.

Personas: **Devon** built the executable layer and the replays (§3, §5). **Maya** audited CLA-773's prototype and this one (§4, §7). **Sora** wrote the exploration notes (§8).

**What was executed.** `python3` needs approval in this runner, so the layer was written and **executed as an inline one-line `jq` program**: `CLA-804_scripts/live_layer_v2.jq`, 16 of 16 fixture tests passed. It was run on two inputs:
- CLA-773's 1,741 kept ticket-legs (927 unique legs);
- all 28,159 rows from 103 prewarm pool builds.

The Python port `cla804_live_layer.py` follows the jq line for line, but it was **not executed**. It ships with a `--selftest` that runs the same fixtures.

---

## 0. Bottom line

CLA-773 specified a submit-time layer on top of CLA-741's v2 gate plus F1 (*PROT YES needs ask ≥ 0.96 and bid ≥ 0.30). The layer has five checks:
- a fail-closed clock (C0);
- a ≤ 60 s quote re-read that returns REPRICE if the ask moved (C1);
- a hold if the injury snapshot is more than 15 min old (C4);
- shadow flags for steam (C2), sharp-book freshness (C3) and re-buy after a rise (C5).

CLA-773 never ran its prototype, and its steam check was blind on every *PROT and booster leg. This pass ran the layer, audited the code, and filled the blind spot with pool-build quote paths. Six findings:

1. **CLA-773's prototype had 14 defects. Two would have made it silently wrong on real rows** (§4).
   - **D1 (class names).** It tests `cls == "PROT_YES_96"`, but placed rows say `PROT_FLOOR_YES` and pool rows say `prot_yes_floor`. So the *PROT band re-check and the injury hold **never fire on any of the 67 kept *PROT legs** (218 ticket-legs). This is the same failure type as CLA-693's `is_prop` miss.
   - **D2 (occurrence clock).** It takes the earliest of the clocks it is given. But when the pool has no Odds API start, its `start_utc` is Kalshi's occurrence time, which sits **170 minutes after the true start** (p0–p75 = 170, max 180, 703 rows; §3.2). The CLA-773 code would treat that time as a trusted clock.
   - v2 fixes both. It maps every class spelling to one name, and it shifts any occurrence-derived time back 3 h before comparing clocks.
2. **The occurrence-clock trap is live, not historical.** In the Dec 26–28 builds, **109 rows (65 legs, 15 games, 10 builds) passed the v2.1 proxy as "pregame" while the game was already 20–179 minutes old** (median 141). That includes 44 *PROT YES rows. The fixed clock blocks all of them (`BLOCK_INPLAY`). This is the mechanism behind CLA-700's "Dec 26 D26LATE waves all in-game" and CLA-303's "+3 h start" trap.
3. **The pool path fills CLA-773's steam blind spot, and steam is still a non-event.**
   - A 60-minute pool-build path exists for **1,454 of 1,795 (81%)** *PROT 96c+ passing rows. The tracker covered **0 of 67** kept *PROT legs.
   - **None** of 5,511 passing *PROT, tail-total, alt-spread or YES-floor rows with a path had steam of 3c or more against them; 8 had 2c or more.
   - So STEAM_AGAINST stays a shadow flag. CLA-773's "the mid floor absorbs steam" now holds on the legs it could not see.
4. **C1 REPRICE is cheap.** Between consecutive builds (median gap 15 min), the ask moved more than 1c on:
   - **2.8%** of *PROT rows;
   - **≤ 1.6%** of the other families.

   3.6% of *PROT rows left the 96c/30c band. A 60-second re-read will fire less often than this 15-minute upper bound, which meets CLA-773's < 5% promotion test before shadow even starts (§3.1).
5. **C4 as written would hold 87% of the kept set, and the held legs were not worse.**
   - Against our stored NBA injury snapshots, only **61 of 663 (9%)** kept NBA prop legs were placed with a snapshot 15 min old or less. The median age at a pool build is 127 min.
   - Replayed, C4 returns HOLD on 731 unique kept legs and DROP_STALE on 71 (under 10 min to start). The held legs hit **94.9% against a 93.9c ask (+1.0, SE 0.9)**.
   - Snapshot age is **not a selector**. The fresh-versus-stale gap flips sign between halves (fresh ≤ 60 min: Dec 3–16 +5.3, Dec 17–26 −1.1). A walk-forward offset on stale legs **worsens** Brier (+9.7e-5 per leg, 620 legs).
   - **Spec change:** C4 is cleared by a fresh injury fetch at submit (one GET). It is never a gate on archive age.
6. **No promotion.** 57 looks this pass (about 360 with CLA-741 and CLA-773). The largest |z| on outcomes is 1.8, apart from the ticket replay's z against expectation. The deliverable is v2 of the layer: executable, fixture-tested, with a shadow schema and today's shadow file. Fixes D1 and D2 are **defect fixes**, and they need owner review and Blaine's yes before any live use.

---

## 1. What CLA-773 left open, and what this pass did

| CLA-773 item | Open because | CLA-804 |
|---|---|---|
| `cla773_live_layer.py` | Not executed | Ported to jq, executed, 16 fixtures; 14 defects found (§4) |
| C0 clock fixture | Only the NFL null clock was known | Occurrence-clock offset measured (170 min), and 109 in-play rows were passing in live pools (§3.2) |
| C1 REPRICE < 5% criterion | No build-vs-submit quotes | Build-to-build drift rate by family and lead (§3.1) |
| C2 steam blind on *PROT and boosters | No tracker path | Pool-build 60-min path: 81% *PROT coverage (§3.3) |
| C3 sharp staleness | No change stamps | Coverage only: `sharp_age_min` is cache age (0–19.8 min) on boosters, and about 2 h on the 0.8% of *PROT rows that have it (§3.3) |
| C4 injury HOLD | Never sized | HOLD rate and outcomes vs our snapshot age, halves, walk-forward (§3.4) |
| Ticket effect of v2 | — | Four-policy ticket replay (§3.5) |

## 2. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-773_scripts/j773.jsonl` | 10,953 ticket-legs | Kept set (`keep_b2`), placement quote, clock, steam, news flags, outcome `y` (Dec 3–26) |
| `CLA-676_scripts/pool_panel.jsonl` + Dec 28 pool files | 28,159 rows, 103 builds | Quote-only panel: ask/bid per build, start and source, sharp age, injury status |
| `data/raw/nba_v2/injuries/*_THHMM.json` (names only) | 145 timed snapshots | Snapshot times (the files were not opened) |

- **Units.** Calibration is on unique legs (the first placement per ticker and side), because copy inflation is 2–4x. SEs are clustered by game with a G/(G−1) correction. Residual = hit − ask, in percentage points (pp).
- **Leakage.** Every layer input exists before submit. The injury snapshot used is the latest one at or before placement, and outcomes are used only for scoring. The pool panel joins no outcome.
- **Walk-forward.** Every threshold is pre-registered: 60 s, 1c, 3c, 15 min, 10 min, 5 min, the 96c/30c band, and a 3 h occurrence shift. The occurrence shift was set from a quote-only clock comparison, not from outcomes. Stability is checked by half (E = Dec 3–16, L = Dec 17–26). The offset test uses an expanding window, shrinks by n + 50, and scores ΔBrier on each next date.

## 3. Results

### 3.1 C1 REPRICE firing rate (`q1`; consecutive builds ≤ 30 min apart, pregame)

| Family | Pairs | Median gap | Ask moved > 1c | Moved down > 1c | Moved > 2c | Left 96c/30c band | Mid fell under 0.90 |
|---|---:|---:|---:|---:|---:|---:|---:|
| *PROT YES | 15,845 | 15 min | **2.8%** | 1.3% | 0.7% | **3.6%** (of 1,644 in band) | 1.6% |
| Tail-total NO | 1,878 | 14 | 0.4% | 0.2% | 0.1% | 1.6% | 0.1% |
| Alt-spread NO | 3,542 | 14 | 0.3% | 0.1% | 0.2% | 0.2% | 0.3% |
| Total YES floor | 2,098 | 14 | 0.8% | 0.4% | 0.1% | 1.2% | 0.1% |

*PROT 96c+ by lead: under 60 min 5.2% moved / 4.8% exits; 60–180 min 0.5% / 2.7%; 3–6 h 3.8% / 3.8%; 6 h+ 4.7% / 3.6%. These are upper bounds for a re-read seconds after the build. They only count legs present in both builds, so CLA-676's dedupe churn (legs dropping out of the pool) is not included.

### 3.2 C0: the occurrence clock (`q2`, `q6`)

| Pool start source | Pregame rows | Legs | Offset vs Odds API commence, same game (min) |
|---|---:|---:|---|
| `odds_api_commence` | 24,809 | 1,121 | — |
| `kalshi_occurrence_datetime(unreliable)` | 361 | 117 | 170 / 170 / 170 / 170 / 180 (p0 / p25 / p50 / p75 / max, n 291) |
| `null` (start still set) | 505 | 190 | 170 / 170 / 170 / 170 / 180 (n 412) |

- Rows with a null start source are occurrence-derived too. They have the same offset.
- 163 rows (9 games: 2 NBA, 2 NCAAF, 1 NFL, 4 NHL) had no Odds API clock at all.
- Under the fixed clock (occurrence − 3 h), **109 of the 431 v2.1-proxy PASS rows timed only by occurrence were already in play**. They were 20–179 min after the true start (median 141). By family: 44 *PROT, 30 alt-spread, 21 tail-total, 9 YES floor, 5 other.
- A 3 h shift is conservative. It puts the clock at most 10 min early, which can only block a leg earlier.

### 3.3 C2/C3: pool-path steam and sharp coverage (`q5`, `q6`)

| Family (v2.1-proxy PASS rows) | With 60-min pool path | Steam ≤ −3c | ≤ −2c | ≥ +3c |
|---|---:|---:|---:|---:|
| *PROT YES | 1,454 of 1,795 | **0** | 5 | 10 |
| Tail-total NO | 1,334 | 0 | 0 | 0 |
| Alt-spread NO | 1,707 | 0 | 2 | 0 |
| Total YES floor | 1,001 | 0 | 1 | 1 |

- **Sharp-book coverage.** `sharp_age_min` exists on 94–96% of booster rows (median 0.1–1.6 min, max 19.8), but it is the age of the cache file, not the time the line last changed (CLA-635). It exists on only 138 of 17,110 *PROT rows (median 119 min).
- Every booster row therefore flags `SHARP_CHANGE_UNKNOWN` until a snapshot-diff store exists. A 10-minute threshold on cache age would flag about 30% of booster rows for a reason that has nothing to do with line changes.

### 3.4 C4: injury snapshot age at placement (`q3`, `q8`; NBA props, unique legs)

| Kept set, snapshot age | n | Games | Hit | Ask | Hit − ask (SE) | Misses / expected |
|---|---:|---:|---:|---:|---:|---:|
| ≤ 15 min | 61 | 13 | 96.7 | 92.2 | +4.5 (2.5) | 2 / 4.8 |
| 15–60 min | 184 | 24 | 95.7 | 96.0 | −0.3 (1.7) | 8 / 7.4 |
| 1–3 h | 72 | 10 | 93.1 | 94.6 | −1.5 (4.5) | 5 / 3.9 |
| 3–12 h | 197 | 35 | 93.9 | 92.6 | +1.3 (1.6) | 12 / 14.6 |
| ≥ 12 h | 149 | 43 | 96.6 | 93.9 | +2.8 (1.7) | 5 / 9.1 |

- **By class.** NO ceilings: fresh ≤ 60 min +0.8 (SE 1.7, n 230), stale +1.1 (1.4, n 369). *PROT 96c+: 15/15 fresh and 49/49 stale.
- **Blocked *PROT 90–95c band.** The ≥ 12 h cell runs −6.4 (SE 3.5, n 156, 22 games). The fresher cells together run about −2.2 on 61 legs. That is the same broad shortfall CLA-773 found, and no subset is clean enough to re-admit.
- **Walk-forward.** In-play legs were excluded. Halves: E n 387, hit 94.6 vs ask 92.7, Brier at the ask 0.052; L n 508, 94.9 vs 94.4, Brier 0.048. Fresh ≤ 60 min: E +5.3 (n 82), L −1.1 (n 167). The expanding-window offset on stale legs scored ΔBrier **+0.0599 over 620 legs (worse)**.
- **Replay (`q4`).** C4 holds 731 unique legs, which hit 94.9 vs 93.9 (+1.0, SE 0.9). It drops 71 (DROP_STALE), which hit 91.5 vs 93.4 (−1.8, SE 4.7; 6 misses against 4.7 expected). Only **93 of 927** kept legs reach KEEP outright.
- **Conclusion.** An archive-age gate costs supply and buys nothing. A fetch at submit costs one GET per leg (or per team) and loses no legs.

### 3.5 Ticket replay (`q7`; ≥ 2 legs per ticket, z against Σ Π ask)

| Policy | Tickets | All-hit | Expected | z | Survival |
|---|---:|---:|---:|---:|---:|
| A: CLA-741 kept set (v2 + F1) | 116 | 68 | 58.65 | +2.05 | 58.6% |
| B: v2 layer, HOLD cleared by fetch, DROP_STALE drops | 109 | 64 | 56.19 | +1.76 | 58.7% |
| C: v2 layer, only BLOCK_INPLAY applied | 109 | 62 | 54.50 | +1.70 | 56.9% |
| D: block only legs already started | 113 | 66 | 56.44 | +2.12 | 58.4% |

- **Supply cost of failing closed on the clock.** 22 kept legs had no clock: 20 NHL legs from 3 games on Dec 21–22, plus 2 NFL. **All 22 hit.** Blocking them costs 4 tickets and 4 all-hit tickets (D → C).
- **Why it stays.** Across the full placed set, no-clock legs ran −9.5 (CLA-773). Failing closed stays, and the fix is to **fill the clock**: join Odds API commence, or occurrence − 3 h. Do not open the gate.
- **Blocking started legs.** The 10 NFL legs placed after kickoff (9/10 hit) cost 3 tickets (A → D), with z unchanged. It is the standing in-play rule, not an edge test.

### 3.6 Today's shadow output (`shadow_d28_1140.jsonl`, Dec 28 11:40 PT build, quotes only)

- The build has 239 legs. The v2.1 proxy blocks or drops 188: 139 *PROT under 96c or flagged unprotected, 41 under the 0.90 mid floor, 8 in a live phase.
- Of the 51 that pass: **42 KEEP** (18 alt-spread NO, 15 tail-total NO, 9 YES floor) and **9 HOLD_REFRESH** (all *PROT, injury snapshot older than 15 min; the latest NBA snapshot is 08:01 PT).
- No row was in play under the fixed clock at this build.

### 3.7 Boosters, right tail and Dabble 16

- **Boosters.** There is no new outcome evidence. The layer can see them now (67–71% of passing booster rows have a pool path), and steam never fired on them. CLA-643 and CLA-751 still govern.
- **Right-tail breakouts.** None was placed at 85c or more.
- **Dabble.** The layer applies unchanged. A slip finalizes only when all 16 legs are KEEP, so a HOLD blocks the slip until its fetch clears. On NHL slates, build after the goalie and injury window (about 2:30 PM PT). Exactly 16 legs or no slip.

## 4. Maya's audit of `cla773_live_layer.py` (fixed in v2)

| # | Defect | Effect on real rows | v2 fix |
|---|---|---|---|
| D1 | `cls == "PROT_YES_96"`; data says `PROT_FLOOR_YES` / `prot_yes_floor` | *PROT band re-check and C4 never fire (0 of 67 kept *PROT legs) | `canon_class` maps every spelling |
| D2 | Kalshi occurrence time treated as a trusted clock | 109 in-play pool rows pass as pregame | `tip_occ − 3 h` |
| D3 | Pool `start_source = null` not recognized as occurrence-derived | Same 170-min offset on 412 rows | Adapter routes null-source starts to `tip_occ` |
| D4 | REPRICE has no loop cap | Can spin on a moving book | `DROP_REPRICE_LOOP` after 2 |
| D5 | HOLD_REFRESH has no bound | Holds a leg past tip, or forever | `DROP_STALE` after 5 min or under 10 min to start |
| D6 | No NCAAB exclusion on live tickets | Relies on upstream filters only | `BLOCK_RULE_NCAAB` unless `live_ticket == false` |
| D7 | Player's own status ignored | An Out or Doubtful player could pass | `BLOCK_OWN_STATUS`; Questionable → flag |
| D8 | C4 sports exclude MLB | No lineup check | MLB included (confirmed-lineup snapshot) |
| D9 | STEAM_BLIND on every *PROT/booster leg | Flag is pure noise | Pool-build path fallback (81% *PROT coverage) |
| D10 | Docstring says *PROT uses the ask; code applies min(ask, first wave) | Ambiguous p_leg | min() is kept for all legs and documented (conservative) |
| D11 | Expects `sharp_snapshot_change_ts`, which nothing produces | Silent SHARP_BLIND | Flag named `SHARP_CHANGE_UNKNOWN`; cache age is never used as a change time |
| D12 | `if t` drops a 0 timestamp | Edge case only | Explicit `is not None and > 0` |
| D13 | `abs(...) > 0.01` is float-fragile (0.96 − 0.95 = 0.0100000000000000089) | A 1c move fires REPRICE | `> 0.0101` |
| D14 | `assert sport in core6` crashes a batch | One bad row kills the run | `BLOCK_RULE_SPORT` |

## 5. Prototype and shadow output

### 5.1 Order at submit (v2)

```
sport not core-6 -> BLOCK_RULE_SPORT
ncaab on a live ticket -> BLOCK_RULE_NCAAB
v21_action != PASS -> v21_action                     (never re-admit)
tip = min(sched, espn, oddsapi, occurrence - 3h)
tip None -> BLOCK_INPLAY/TIP_SOURCE_MISSING; now >= tip -> BLOCK_INPLAY/STARTED
quote age > 60 s -> HOLD (bounded: DROP_STALE after 5 min or < 10 min to tip)
|ask_submit - ask_build| > 1c -> REPRICE (re-run v2.1); third time -> DROP_REPRICE_LOOP
*PROT and (ask < .96 or bid < .30) -> REPRICE
own status Out/Doubtful -> BLOCK_OWN_STATUS
(*PROT or NO ceiling) in nba/nfl/nhl/mlb and injury snapshot > 15 min -> HOLD; clear by fetching now
else KEEP
flags (shadow): NEWS_PUBLIC_UNSEEN, OWN_STATUS_QUESTIONABLE, SHARP_CHANGE_UNKNOWN / SHARP_STALE,
               STEAM_BLIND / STEAM_AGAINST (tracker, else pool path), REBUY_AFTER_RISE
p_leg = min(ask_submit, first_wave_price); p_ticket = product over KEEP legs only
```

Executable: `live_layer_v2.jq` (pasted inline; 16/16 fixtures). Port: `cla804_live_layer.py` (stdin JSONL to stdout JSONL, `--selftest`).

### 5.2 Input and shadow schema `cla804.live_layer.v2` (one row per candidate leg per submit attempt)

| Field | Type | Meaning |
|---|---|---|
| `tk`, `sd`, `sport`, `cls`, `game`, `ticket`/`ticket_label` | str | Identity. `cls` in any spelling; output `cls_canon` ∈ PROT_YES, PROP_CEILING_NO, TAIL_TOTAL_NO, ALT_SPREAD_NO, TOTAL_YES_FLOOR, OTHER |
| `v21_action` | enum | CLA-741 v2.1 action at build |
| `live_ticket` | bool | False only for research and paper |
| `now` | epoch s | Submit wall clock, UTC |
| `tip_sched`, `tip_espn`, `tip_oddsapi`, `tip_occ` | epoch s | Clock inputs; `tip_occ` = Kalshi occurrence, or any pool start whose source is not `odds_api_commence` |
| `ask_build`, `ask_submit`, `bid_submit`, `quote_ts` | float / epoch | Kalshi side book |
| `reprice_n`, `hold_started` | int / epoch | Retry state |
| `mid_now`, `mid_60` | float | Tracker path |
| `pool_mid_now`, `pool_mid_60` | float | Pool-build path (45–75 min back, nearest 60) |
| `inj_snap_ts`, `inj_unseen`, `own_status` | epoch / bool / str | Injury inputs (C4) |
| `sharp_change_ts` | epoch | Change time from stored snapshot diffs only. **Never** `last_update` or `sharp_age_min` |
| `first_wave_price` | float | Price memory (C5) |
| **out:** `schema`, `tip_eff`, `tip_src`, `lead_min`, `action`, `reason`, `flags[]`, `p_leg` | | As in §5.1. The post-mortem job adds `y` after settlement |

- **Ticket row `cla804.ticket_live.v2`:** `n_keep`, `n_hold`, `n_reprice`, `n_block_inplay`, `n_drop_stale`, `n_flagged`, `p_ticket_keep` = Π p_leg, `mult_keep` = 1/p_ticket_keep, and `submit_ok` = (n_hold + n_reprice = 0).
- **Dabble:** `submit_ok` additionally requires n_keep = 16.

### 5.3 Who reads it

- **Parlay builder:** submit only legs with `action == KEEP`. Re-run on REPRICE and HOLD, and use `p_leg` for the ticket.
- **Dabble builder:** finalize only when 16 KEEP legs are ready.
- **Pre-bet audit:** store the row in the immutable snapshot, and fail the audit on any BLOCK_INPLAY or occurrence-sourced `tip_src` that is missing its shift.
- **Post-mortem:** join `y` and track the flag cells against S773-1/2/3 and S804-1.

## 6. Promotion criteria (nothing is promoted here)

| Item | Needs |
|---|---|
| D1/D2/D3 defect fixes (class map, occurrence − 3 h clock) | Owner review and Blaine's yes before any live-code change. Fixture: every pool row with a non-Odds-API start must emit `tip_src = occ_minus_3h` |
| C1 REPRICE | Shadow on ≥ 3 slates: REPRICE < 5% of legs at a ≤ 60 s re-read (historical upper bound 2.8% for *PROT) |
| C4 as HOLD-and-fetch | Shadow: ≥ 95% of holds cleared by a fetch within 5 min. No gate on archive age (rejected here) |
| Any flag turned into an action (STEAM_AGAINST, NEWS_PUBLIC_UNSEEN, REBUY_AFTER_RISE, SHARP_*) | Forward t ≥ 3.0 on unique legs, a game-clustered SE, both halves the same sign, and an untouched holdout |
| S804-1 (new shadow) | Pool-path *PROT 96c+ legs with steam ≤ −2c hit below the ask. Test after ≥ 60 such unique legs; kill if calibrated. Only 5 rows in three days, so this mainly counts coverage |

## 7. Maya's red team on this pass

- **The v2.1 proxy is not v2.1.** In the pool replay, `v21_action` is a proxy: phase, *PROT 96c/30c band, 0.90 mid floor and 8c width. The rates in §3.1–3.3 describe the pool, not the exact gate.
- **REPRICE cannot be tested on history.** In the kept-set replay, `ask_build = ask_submit`, because no build-quote snapshot was stored for placed legs. The pool drift is the only REPRICE evidence.
- **Archive age is not production age.** The injury "snapshot" is our stored archive. The prewarm process may fetch more often in memory. That is the point of the HOLD-and-fetch design: production must stamp `inj_snap_ts` from its own fetch.
- **Pool quotes are Dec 26–28.** That is three slates, with no outcomes by design, so it gives operational rates only. Dec 27 quotes were read, but no Dec 27+ result, fill or settlement was opened.
- **Copy inflation.** The ticket replay uses ticket-legs, and the one-sided z values are against Σ Π ask. Policies differ by at most 0.4 z, so no policy is shown to beat another.
- **Multiple testing.** 57 looks (`multiple_testing_ledger.jsonl`), with 37 of them outcome-bearing. The largest outcome |z| is 1.8, against about 2 cells expected at |z| ≥ 2 by chance. No new effect is claimed.

## 8. Exploration log entry (Sora, 15% slot)

For whoever owns `research/alpha_scanner/EXPLORATION_LOG.md` (outside this worker's write scope):

- **The worst live/sharp bug is a clock, not a signal.** A 170-minute occurrence offset turns late-game legs into "pregame" pool rows. *Testable:* the count of `tip_src = occ_minus_3h` rows per slate, which should go to 0 once the Odds API commence join covers every game.
- **The pool is a free quote tape.** Fifteen-minute builds already give an 81% steam path on *PROT 96c+ legs, where the tracker has none. *Hypothesis for Maya:* pool-path steam on *PROT 96c+ is as rare forward as here (0 of 1,454 at 3c), so STEAM_AGAINST can retire for that class after 2 weeks.
- **News staleness is a fetch problem.** Snapshot age does not predict misses (the sign flips by half). Make freshness a precondition met by fetching, not a selector.
- **Dead end:** "fresh snapshot → better legs" (the +4.5 at ≤ 15 min is 13 games and flips in the late half).

## 9. Files

`research/claude_architect/reports/CLA-804_scripts/`: `README.md`, `live_layer_v2.jq`, `cla804_live_layer.py`, `fixtures804.jsonl`, `p804.jsonl`, `pool_d28.jsonl`, `nba_inj_snap_ts.json`, `inj804.jsonl`, `replay_in.jsonl`, `replay_out.jsonl`, `pool_layer_in_rows.jsonl`, `pool_layer_out.jsonl`, `shadow_d28_1140.jsonl`, `q1`–`q8` JSON outputs, `multiple_testing_ledger.jsonl`. Programs and check values are in the README.

===== END PRIOR REPORT research/claude_architect/reports/cla-804_implementation_prototype_follow_through_on_report_cla_773_li.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
