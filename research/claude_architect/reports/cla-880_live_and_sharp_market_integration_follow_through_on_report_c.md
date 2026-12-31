# CLA-880 — Live and sharp-market integration: follow-through on CLA-802 (implementation prototype for the CLA-733 compliant ticket), pass 3

Claude Architect, Worker 4. Written Dec 30, 2026, 2:04–2:45 AM PT. Research, specification and prototype only:

- I placed no bets and sent or accepted no RFQs.
- I opened no SQLite database and no `-wal`/`-shm` file.
- I edited no production code, restarted no daemon, and made no commit or push.
- No secrets were read or printed.

**Holdout.** Every graded number comes from games on Dec 3–26, 2026. The Dec 26–29 pool builds were read for **pregame quotes and pool metadata only**. No result and no in-game quote for a Dec 27+ game was opened.

**Tools.** `python3` needs approval in this runner, so every number comes from inline `jq` over extracts already on disk. The programs are in `CLA-880_scripts/README.md`. The Python in §4.4 is a specification sketch and **has not been executed**. The jq stage `stage_k60_pool_v2.jq` **was executed**; its 17,066 rows are in `k60v2.jsonl`.

**Labels.** **[M]** measured in this run. **[V]** read from an earlier report. **[U]** not verified.

**Personas.** Devon built the stage and the joins. Maya red-teamed CLA-802 and this pass (§7). Sora wrote §9.

**Scope.** NBA, NFL, NHL and NCAAF pool quotes; NBA graded anchors and NBA Dabble candidates. NCAAB is excluded from every compliant cut. MLB has no rows on disk (off-season). Nothing from soccer, tennis or UFC.

---

## 0. Bottom line

CLA-802 ended with one spec item waiting for data (L802-1, a 60-minute Kalshi price watch with a 95% coverage bar), one Dabble shadow (cap 3), and three of Sora's hypotheses untested. Since then two things landed on disk: 127 more pool builds on a regular 15-minute cadence, and a read-only Kalshi listener that snapshots every core-sport market every 5 minutes. This pass tests CLA-802's open items against both.

1. **The CLA-802 stage reproduces exactly, and its coverage result replicates forward: pool history alone still misses the 95% bar.** [M]
   - Reproduction on the original 88 builds: anchors 967 rows / 700 evaluated / 27 REPRICE, boosters 4,180 / 2,800 / 21, core game lines 1,773 / 1,229 / 15. Identical to CLA-802.
   - Forward, on 127 new builds (Dec 28 8:00 AM to Dec 29 11:53 PM PT, 10,146 compliant pregame rows): the check can run on **78.4%** of anchor rows, **81.7%** of boosters and **84.5%** of core game lines (82.1% overall, up from 68.3%).
   - After noon there is no missing-build gap at all, and coverage is 88.3%. The whole remaining gap is legs that were not in the pool an hour earlier (11.7% of rows).
   - Inside the 3–6 hour window before the start, anchors are covered on **99.3%** of rows from the pool alone; boosters and core game lines sit at 92%.
2. **When the check runs it still almost never fires, and it never fired as a bid-only move.** [M] REPRICE (a 2c move in an hour) hit 1.1% of evaluated anchor rows (10 rows, 6 legs, 8 upward), 1.0% of boosters and 0.4% of core game lines. Inside 3–6 hours it fired on 2 of 407 anchor rows and **0 of 1,292** booster and core rows. All 10 anchor fires were real ask moves; 6 were legs crossing up into 96c.
3. **The new listener is the right source for L802-1, but it dropped 9.5% of its snapshot rows in its first 70 minutes.** [M] It polls every open core-sport game-dated market every 300 seconds regardless of pool membership, which removes both of the pool's failure modes. Its status file showed writes paused from 2:04 AM PT and running again by 2:21 AM, with 19 GB free and an 86 MB lake, so neither disk guard explains the pause. I did not touch it. Its files are zstd, which this runner cannot read, so its actual coverage is **not measured** [U].
4. **The CLA-802 v2 fail-closed injury rule has no input for game lines.** [M] Of 8,972 forward booster and core game-line rows, **0** carry any injury field. On anchors, an injury stamp is present on 60.7% of rows and is 60 minutes old or less on only **8.2%**. As written, v2 would block every booster and core game line, and nine anchors in ten under a 60-minute freshness bar. The fix is a submit-time fetch, not a pool field (§4.2).
5. **Sora's hypothesis 1 is rejected: 96c+ anchor supply does not rise into the start.** [M] The share of protected YES rows at a 96c+ ask is flat at 9.4–10.0% in every lead bucket from 12 hours to 20 minutes. Hourly crossings net +1% to +3% inside 6 hours (109 up against 83 down, z 1.9) and negative beyond 12 hours. The R96 refill window stays where it is.
6. **Sora's hypothesis 2 cannot be decided yet.** [M] All 36 unique graded pregame 96c+ anchors with a two-sided book hit, 26 of them on 5–8c books with bids down to 88c. But the mid would have predicted 36 of 36 with probability 0.16, so the mid is not rejected. The ask stays the anchor's price (as CLA-741 found); a pre-registered test at 60 anchors is in §6.
7. **Sora's hypothesis 3, a second stat from the same player to fill thin Dabble slates, is closed.** [M] Second-stat legs for players already in the slip hit **89.3% against a 94.2% mid** (121 legs, z −1.78, negative in both halves). The first legs of those same players hit 95.0%. As a fill it completes one extra slate, which went 13/16. The cap-3 fill from a third player remains the better shadow (its fill legs went 19 of 20).

**Verdict.** Nothing is promoted, no live rule changes, and the research-only hold stands. This pass:

- changes the L802-1 source to the listener, with the pool as fallback (spec);
- replaces v2's "block when no injury check" with a three-state news status fed at submit time (spec);
- closes two families (anchor supply timing, same-player second-stat Dabble fill);
- leaves one test open with a fixed sample rule (anchor bid side).

The multiple-testing ledger adds 34 graded looks with 0 promotions (§8).

---

## 1. What CLA-802 left open, and what this pass tested

| # | CLA-802 item | Pass-3 question | Test | Verdict |
|---|---|---|---|---|
| O1 | L802-1 coverage bar of 95%, measured on 1.4 days of irregular builds | Does coverage replicate forward on a regular cadence? Where is the gap? | T1: executed stage v2 on all 215 builds, era split | 78–85% forward; gap is pool churn, not cadence |
| O2 | L802-1(a) "15-minute GET poller" did not exist | Does the new listener satisfy it? | T7: listener doc, code and status file | Yes by design; a write pause seen; coverage unread |
| O3 | v2 fail-closed inputs (`news_own`, `team_injury_ok`, sharp, clock) | Do the pool rows carry them? | T1b: input presence on forward compliant rows | Game lines 0%; anchors 8% fresh |
| O4 | Sora 1: anchors drift up into the start | Does 96c+ supply rise in the last hours? | T2: 60-minute crossing matrix by lead | Rejected |
| O5 | Sora 2: the anchor bid carries no information | Hit against ask by book width, graded anchors | T3: 215 unique placed `*PROT` YES legs | Undecided; 36 of 36 |
| O6 | Sora 3: fill thin Dabble slates from a second market type | Does a same-player second stat fill slates and stay calibrated? | T4: 2:30 PM as-of rebuild, three fill rules | Closed |
| O7 | D802-1 cap-3 forward bar | Any new graded slates? | None: Dec 27+ results are sealed | Unchanged, waiting |

No CLA-802 table is re-run except as a reproduction gate.

---

## 2. Data and method

### 2.1 Inputs (read-only; no SQLite)

`R` = `research/claude_architect/reports`.

| Short | Path | Content |
|---|---|---|
| PL | `R/CLA-874_scripts/pl874.jsonl` | One row per two-sided pool leg from 215 pool builds, Dec 26 7:19 PM to Dec 29 11:53 PM PT: ask, bid, width, lead, start source, phase, injury stamp age, sharp p. **Quotes and metadata only** |
| A871 | `R/CLA-871_scripts/legs871.jsonl` | 215 unique placed `*PROT` YES legs, ticker dates Dec 26 or earlier, with fill ask and bid in whole cents, outcome, in-play flag |
| P4 | `R/CLA-802_scripts/p4_dabble_asof_legs.jsonl` | 2,980 Dabble candidates at 2:30 PM PT (as-of quote, games starting 3:00 PM or later, tight, mid ≥ 0.90, no NCAAB), graded, Dec 3–26 |
| LSN | `research/market_scout/kalshi_readonly_listener.md`, `scripts/kalshi_readonly_listener.py` (read only), `data/logs/kalshi_readonly_listener/status.json` | Listener design, universe filter, cadence and live counters |

### 2.2 Definitions

- **Families, tight, unit, REPRICE:** as in CLA-802 §2.2. ANCHOR is `prot_yes_floor` with ask ≥ 96c. BOOSTER is a team, tail or game total NO, or `spread_no`. CORE_GL is `moneyline_yes` or `team_total_yes`. NCAAB is excluded.
- **Compliant pregame row:** phase `pregame`, lead ≥ 180 minutes, two-sided book, sport in NBA, NFL, NHL, NCAAF, MLB. The 180-minute margin absorbs the fallback start clock that runs about 3 hours late (CLA-303, CLA-804).
- **k_move_60 (strict):** in integer half-cents, mid now minus the mid in the same leg's snapshot nearest 60 minutes back, inside [50, 70] minutes. REPRICE at |k| ≥ 4 half-cents.
- **Wide window:** the same, inside [30, 120] minutes. Reported for coverage only.
- **Status:** `EV` evaluated; `NB` no build in the window; `LA` a build exists but the leg was absent from it.
- **Eras.** A: builds up to Dec 28 4:31 AM PT (the 88 builds CLA-802 used). B: the 127 builds after that. Era B is forward data for the coverage claim. Nothing was tuned on either era.
- **Crossing matrix (T2).** Protected YES legs seen in two builds 50–70 minutes apart, classed by ask ≥ 96c at each end. For leads under 3 hours only rows whose start came from the Odds API are used, with lead ≥ 20 minutes.
- **Dabble fills (T4).** The base slip is CLA-802's cap 2 (best mid per player, at most 2 players per game, top 16 by mid). When it is short:
  - **Fill C** adds third players per game (cap 3), best mid first, only as many as needed.
  - **Fill B** adds a second leg from a *different stat series* for a player already in the slip, best mid first, at most one per player.
  - A slip counts only at exactly 16 legs. Nothing is padded.
- **z values** are clustered by game.

---

## 3. Results

### 3.1 L802-1 forward replication (T1, executed stage `cla880.k60_pool.v2`) [M]

**Reproduction gate (era A).** Identical to CLA-802 §3.4 in every cell: anchors 967 rows / 700 EV / 167 NB / 100 LA / 27 REPRICE (26 up) / 48 crossed; boosters 4,180 / 2,800 / 992 / 388 / 21; core 1,773 / 1,229 / 398 / 146 / 15.

**Forward (era B), compliant pregame rows.**

| Family | Rows | Legs | Evaluated | No build | Leg absent | Evaluated when a build exists | REPRICE (≥ 2c) | Width > 4c | Evaluated, wide window |
|---|---:|---:|---|---:|---:|---:|---|---|---|
| ANCHOR | 1,174 | 70 | **921 (78.4%)** | 148 | 105 | 89.8% | 10 (8 up, 2 down) | 386 (32.9%) | 1,000 (85.2%) |
| BOOSTER | 6,191 | 246 | **5,057 (81.7%)** | 513 | 621 | 89.1% | 49 (35 up, 14 down) | 737 (11.9%) | 5,485 (88.6%) |
| CORE_GL | 2,781 | 81 | **2,349 (84.5%)** | 221 | 211 | 91.8% | 10 (6 up, 4 down) | 504 (18.1%) | 2,515 (90.4%) |
| All | 10,146 | 397 | 8,327 (82.1%) | 882 | 937 | 89.9% | 69 | 1,627 | 9,000 (88.7%) |

**By build hour (era B, all families).**

| Build hour (PT) | Builds | Rows | Evaluated | No build | Leg absent |
|---|---:|---:|---:|---:|---:|
| 8–11 AM | 32 | 3,574 | 70.6% | 882 | 170 |
| 12–3 PM | 32 | 2,650 | **92.4%** | 0 | 202 |
| 4–7 PM | 32 | 1,736 | 83.2% | 0 | 292 |
| 8–11 PM | 31 | 2,186 | 87.5% | 0 | 273 |

**By lead (era B).**

| Family | Lead | Rows | Evaluated | Leg absent | REPRICE | Width > 4c |
|---|---|---:|---:|---:|---:|---:|
| ANCHOR | 3–6 h | 410 | **99.3%** | 0.7% | 2 | 35.6% |
| ANCHOR | 6–12 h | 593 | 73.7% | 1.3% | 7 | 28.2% |
| ANCHOR | 12 h+ | 171 | 45.0% | 55.0% | 1 | 42.7% |
| BOOSTER | 3–6 h | 975 | 91.8% | 7.3% | **0** | 0% |
| BOOSTER | 6–12 h | 1,086 | 68.7% | 5.0% | 4 | 0% |
| BOOSTER | 12 h+ | 4,130 | 82.7% | 12.0% | 45 | 17.8% |
| CORE_GL | 3–6 h | 433 | 91.7% | 6.9% | **0** | 0% |
| CORE_GL | 6–12 h | 468 | 68.6% | 4.9% | 1 | 0% |
| CORE_GL | 12 h+ | 1,880 | 86.8% | 8.4% | 9 | 26.8% |

**k_move_60 on evaluated anchor rows (era B), half-cents.**

| k | −4 | −3 | −2 | −1 | 0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rows | 2 | 3 | 26 | 146 | 533 | 162 | 33 | 8 | 1 | 3 | 3 | 1 |

**Reading.**

- **The regular cadence closed the build gap and nothing else.** After noon no row lacks a build in the window, and the reference snapshot is always 50–69 minutes old (mode 61). All 882 no-build rows are in the 8–11 AM bucket: the builder starts at 8:00 AM, so its first hour has nothing to compare against.
- **The gap that remains is pool churn.** After noon 767 of 6,572 rows (11.7%) are legs that were not in the pool an hour earlier. No pool cadence fixes that, and CLA-802's "last-seen retention" does not either: a leg that was absent an hour ago has no quote from an hour ago to retain. Only a source that quotes the market whether or not it is in the pool can close it. Widening the window to 30–120 minutes adds 6–7 points and still stops at 85–90%.
- **Anchors in the placement window are already covered.** At 3–6 hours 407 of 410 anchor rows are evaluated. The anchor gap is at 12 hours or more, where 55% of rows are first appearances.
- **The fire rate fell.** Anchor REPRICE went from 3.9% of evaluated rows (era A) to 1.1%; boosters 0.75% to 1.0%; core 1.2% to 0.4%. Anchor upward drift weakened too: 211 rows up against 177 down, compared with 199 against 114. The share of evaluated anchor rows that were under 96c an hour earlier was 4.9% (45 of 921), down from 6.9%.
- **CLA-802's WIDTH_CHANGE case did not occur.** All 10 anchor REPRICE rows had an ask move. None was a bid-only move. Six were crossings up into 96c, which R96 already decides on the current ask.
- **Cost of making "evaluated" a hard requirement.** On the 95 afternoon and evening builds, a median 52 compliant rows per build have a placeable width (anchors ≤ 8c, others ≤ 4c) and a median 47 are evaluated; in total 5,210 of 5,718 (91.1%). A hard requirement would remove about 1 leg in 11 for a check that fires on 1% of rows. This is why §4 keeps `NOT_EVALUATED` as a logged third state, neither a pass nor a block.

### 3.2 The read-only listener as the L802-1 source (T7) [M, coverage U]

What the code and status file show:

- **Universe.** Every open game-dated market whose series starts with a core-sport prefix (`KXNBA`, `KXNHL`, `KXNFL`, `KXNCAAF`, `KXMLB`, plus the two NCAAB prefixes) and expires within 72 hours: 15,332 markets in 186 series at 2:06 AM PT. Protected series carry the same prefixes, so anchors are inside the universe. The filter (`is_game_market`) tests only the series prefix, a date token in the event ticker and the 72-hour expiry. Pool membership plays no part.
- **Cadence.** A REST snapshot of the whole universe every 300 seconds (`--snapshot-sec 300`), plus a websocket ticker and a top-of-book stream on up to 1,000 markets, pool legs first.
- **Consequence for k_move_60.** A [50, 70] minute window holds 4 or 5 snapshots of every market. The leg-absent failure cannot happen, and a missing reference needs a write gap longer than 20 minutes.
- **Observed gap.** In its first 70 minutes the listener wrote 94,078 snapshot rows and dropped 9,825 (9.5%). The status file showed `writes_paused: true` from 2:04:31 AM PT; by 2:21:35 AM it was writing again. At 2:13 AM the volume had 19 GB free against a 6 GB guard, and the lake was 75–86 MB against a 3 GB cap, so neither guard condition was true when I looked. The listener log holds no pause line. The cause is undetermined. A pause of up to 17 minutes is inside the 20-minute tolerance above; a longer one would not be.
- **Also seen:** 10 websocket connects, 16 sequence gaps and 2 polling-fallback cycles in 70 minutes.
- **Not measured.** The stream files are `.jsonl.zst`. This runner refuses `zstd` and `python3`, so I could not read one row. Listener coverage of the compliant legs is unverified, and the L802-1 forward bar in §6 is where it gets measured.

### 3.3 Do the pool rows carry what the v2 checks need? (T1b, era B compliant rows) [M]

| Input the v2 check needs | ANCHOR (1,174) | BOOSTER (6,191) | CORE_GL (2,781) |
|---|---|---|---|
| Injury stamp present | 713 (60.7%) | **0** | **0** |
| Injury stamp ≤ 60 min old | 96 (8.2%) | 0 | 0 |
| Sharp p present | 0 | 5,554 (89.7%) | 2,485 (89.4%) |
| Sharp age reported as exactly 0 min | — | 2,948 | 1,324 |

Start source over all 10,146 rows: Odds API 9,213 (90.8%), Kalshi fallback 873 (8.6%), ESPN schedule 60 (0.6%).

**Reading.**

- **`team_injury_ok` does not exist as data.** CLA-802 fixed V1-D1 by asking game lines for a team-level injury check and failing closed without one. No pool row carries one, so v2 would block all 8,972 booster and core rows. It replaced a wrong block with a correct block that still stops everything.
- **The anchor stamp is the model run's snapshot time** (CLA-871), not a read at submit. Under a 60-minute bar it clears 8.2% of anchor rows.
- **Sharp input now exists on about 90% of game-line rows**, which CLA-770 did not have. Its age field is the cache file's age (CLA-635, CLA-801): exactly 0 on 53% of the rows that have a sharp p. It cannot serve as a staleness check. Anchors have no sharp input at all.
- **8.6% of compliant rows rest on the fallback clock** that has run 170–180 minutes late. They pass here only because of the 180-minute margin.

### 3.4 Sora 1: does 96c+ anchor supply rise into the start? (T2) [M]

Protected YES legs present in two builds 50–70 minutes apart, all 215 builds.

| Lead now | Pairs | 96c+ an hour ago | 96c+ now | Share at 96c+ now | Crossed up | Crossed down | Net |
|---|---:|---:|---:|---:|---:|---:|---:|
| 20–60 min | 2,473 | 227 | 234 | 9.5% | 22 | 15 | +7 |
| 1–3 h | 6,235 | 618 | 625 | 10.0% | 34 | 27 | +7 |
| 3–6 h | 8,906 | 824 | 836 | 9.4% | 53 | 41 | +12 |
| 6–12 h | 6,344 | 621 | 618 | 9.7% | 33 | 36 | −3 |
| 12 h+ | 1,694 | 177 | 167 | 9.9% | 7 | 17 | −10 |

**Reading.**

- The share of protected rows at a 96c+ ask is the same at every lead. Inside 6 hours, crossings run 109 up against 83 down (sign-test z 1.9, and rows repeat legs across builds, so the true z is smaller). That is a net inflow of 1–3% of the 96c+ stock per hour.
- An hour-old 96c+ ask is gone an hour later 4.4–6.6% of the time inside 12 hours. CLA-874 measured the larger loss: width, not ask (an anchor with ask ≥ 96c and width under 5c survives to the next build 67% of the time inside 30 minutes).
- **Verdict:** rejected. There is no late supply wave to wait for. CLA-765's 3–6 hour window and CLA-874's width-loss rule stand, and R96 keeps deciding on the current ask.
- Every 96c+ row in this panel had a width of 8c or less. That is consistent with an 8c spread cap upstream (CLA-675 [V]); I did not check the pool builder's code.

### 3.5 Sora 2: does the bid side of a 96c+ protected book carry information? (T3) [M]

Unique placed `*PROT` YES legs, pregame, two-sided fill book, cancelled events dropped, ticker dates Dec 26 or earlier (161 of the 215 legs).

| Ask band | Book width | Legs | Games | Hit | Mean ask | Mean mid | Lowest bid | Exp. misses at ask / at mid | P(this many hits or all hit) |
|---|---|---:|---:|---|---:|---:|---:|---|---|
| **96c+** | ≤ 4c | 10 | 9 | 10 of 10 | 97.5 | 95.9 | 92 | 0.25 / 0.41 | all-hit: 0.77 at ask, 0.66 at mid |
| **96c+** | 5–8c | 26 | 13 | 26 of 26 | 97.8 | 94.8 | 88 | 0.57 / 1.36 | all-hit: 0.56 at ask, **0.25 at mid** |
| 87–95c | ≤ 4c | 44 | 12 | 39 (88.6%) | 91.2 | 89.7 | 83 | 3.86 / 4.55 | — |
| 87–95c | 5–8c | 36 | 14 | 31 (86.1%) | 90.7 | 87.8 | 80 | 3.35 / 4.40 | — |
| < 87c | ≤ 4c | 27 | 11 | 23 (85.2%) | 81.4 | 80.0 | 67 | 5.03 / 5.39 | — |
| < 87c | 5–8c | 16 | 6 | 13 (81.3%) | 82.8 | 79.9 | 69 | 2.75 / 3.21 | — |

Two single legs on books wider than 8c both missed (asks 90c and 85c).

**Reading.**

- **96c+ anchors: 36 of 36.** Over both width rows, the mid predicts 1.77 misses and gives a clean sweep probability of 0.16. The ask predicts 0.82 misses and gives 0.43. Neither is rejected. The bid cannot be shown to be uninformative on 36 legs with no misses.
- **Below 96c the mid is the better price, and width does not rescue the ask.** Tight 87–95c legs hit 88.6% against an 89.7% mid and a 91.2% ask. Wide ones hit 86.1% against 87.8% and 90.7%. This matches CLA-871 and the standing R96 rule.
- **Decision.** No change. Anchors at 96c+ keep the ask as `p_leg` (CLA-741), and legs under 96c stay out. The open question gets a fixed sample rule in §6 rather than another look.

### 3.6 Sora 3: thin-slate Dabble fill from a second stat (T4) [M]

**Reproduction gate.** Cap 2 gives 11 full slips with 169 hits against 169.2 expected, identical to CLA-802 §3.5.

**The six short dates.** `c2` is the cap-2 base. Fills are hits of legs used, then expected hits.

| Date | Games | Cap-2 legs (hits / exp.) | Needed | Fill B available → used (hits / exp.) | Fill C available → used (hits / exp.) |
|---|---:|---|---:|---|---|
| Dec 4 | 6 | 12 (12 / 11.28) | 4 | 3 → 3 (2 / 2.86), still 15 | 6 → 4 (3 / 3.76), **full: 15/16** |
| Dec 7 | 6 | 12 (10 / 11.47) | 4 | 8 → 4 (3 / 3.79), **full: 13/16** | 6 → 4 (4 / 3.85), **full: 14/16** |
| Dec 9 | 2 | 4 (2 / 3.65) | 12 | 0 | 2 → 2 (2 / 1.81), still 6 |
| Dec 11 | 5 | 10 (10 / 9.34) | 6 | 2 → 2 (1 / 1.85), still 12 | 5 → 5 (5 / 4.64), still 15 |
| Dec 13 | 3 | 6 (5 / 5.79) | 10 | 5 → 5 (4 / 4.67), still 11 | 3 → 3 (3 / 2.87), still 9 |
| Dec 25 | 2 | 4 (4 / 3.90) | 12 | 4 → 4 (4 / 3.74), still 8 | 2 → 2 (2 / 1.92), still 6 |

**Slips completed.** Cap 2: 11. Fill B alone: 12. Fill C alone: 13. B and C together: 14 (Dec 11 reaches 16 with one second-stat leg; its two candidates split 1–1).

**Fill legs used.** Fill B: **14 of 18** against 16.91 expected. Fill C: **19 of 20** against 18.85 expected.

**Every second-stat candidate for a player in a cap-2 slip, all 17 dates** (the larger sample behind the fill-B result):

| Cut | Legs | Games | Second-stat hit / mid | z | Same players' first leg hit / mid | Both hit: real / exp. if independent | Co-misses: real / exp. |
|---|---:|---:|---|---:|---|---|---|
| All (all NBA) | 121 | 74 | **89.3 / 94.2** | −1.78 | 95.0 / 97.0 | 103 / 110.5 | 1 / 0.22 |
| Short dates | 22 | 12 | 81.8 / 93.5 | −1.44 | 90.9 / 96.9 | 16 / 19.9 | 0 / 0.05 |
| Full dates | 99 | 62 | 90.9 / 94.3 | −1.20 | 96.0 / 97.0 | 87 / 90.6 | 1 / 0.17 |
| Dec 3–16 | 75 | 43 | 88.0 / 94.0 | −1.65 | 93.3 / 96.9 | 62 / 68.3 | 1 / 0.14 |
| Dec 17–26 | 46 | 31 | 91.3 / 94.5 | −0.75 | 97.8 / 97.2 | 41 / 42.2 | 0 / 0.07 |
| Both legs NO | 85 | 60 | 90.6 / 94.2 | −1.19 | 95.3 / 97.0 | 73 / 77.8 | 0 / 0.15 |
| Opposite sides | 32 | 27 | 87.5 / 94.2 | −1.11 | 93.8 / 97.0 | 27 / 29.2 | 1 / 0.06 |

**Reading.**

- **A player's second-best stat leg is a weaker leg than its mid says.** It runs 4.9 points under the mid overall, and under the mid in every cut and both halves. No cell reaches |z| 2, so this is a direction, not a proven effect. But the fill has to be at least as good as the alternative, and the third-player fill (cap 3) is calibrated: 95.3% against 95.9% in CLA-802, 19 of 20 here.
- **It does not help all-hit slips.** CLA-807 found same-player coupling helps a ticket that needs every leg. Here the pair lands both legs 103 times against 110.5 expected under independence, because the second leg's own shortfall outweighs any coupling.
- **Most of these second legs are NO ceilings** (85 of 121 pairs are NO with NO). The standing order bans player NO ceilings on Kalshi tickets; this is the same family showing the same weakness in the Dabble candidate set.
- **Supply.** Fill B completes one slate on its own (Dec 7, the same one cap 3 completes) and adds one more only on top of cap 3.
- **Verdict:** closed. D802-1 (cap 3, shadow) is unchanged and remains the only thin-slate candidate. SHORT stays the live answer.

---

## 4. Specification: live layer v3 for the compliant ticket (shadow or spec; nothing live without Blaine's yes)

### 4.1 L880-1: source order for the Kalshi 60-minute watch (replaces L802-1(a))

```
history(leg) = LISTENER market_snapshot rows (300 s cadence, every core market)   # primary
             + POOL build snapshots of the leg (any price, including *PROT < 96c)  # fallback
ref = snapshot nearest now-60 min inside [now-70, now-50]         -> k60_window = STRICT
      else nearest inside [now-120, now-30]                       -> k60_window = WIDE (logged; same 4 hc threshold)
      else                                                         -> steam_status = NOT_EVALUATED
k60_hc = mid_hc(now) - mid_hc(ref)            # integer half-cents, never floats
|k60_hc| >= 4 and ask_c(now) == ask_c(ref)   -> WIDTH_CHANGE (flag only)
|k60_hc| >= 4 otherwise                       -> REPRICE: p_leg from the submit quote; re-run class floors
never boost; NOT_EVALUATED is logged as a third state: not PASS, not BLOCK
```

`CLA-802`'s last-seen retention is dropped: it cannot supply a 60-minute-old quote for a leg that was absent 60 minutes ago (§3.1).

### 4.2 How each live input gates a leg before placement

| Input | Source and timing | Staleness check | Effect on the leg | Evidence |
|---|---|---|---|---|
| **Kalshi own-market steam** | L880-1, read at the placement second | Reference 50–70 min old (else WIDE, else not evaluated); a listener write gap over 20 min makes it not evaluated | `REPRICE` to the submit quote, then floors re-run. Never a boost | §3.1: fires on 0.4–1.1% of rows; current mid calibrated after moves (CLA-648, CLA-725) [V] |
| **Sharp-book steam, Odds API 5-minute feed** (game lines only) | Line at pool build against line at the submit-time read | The line's own poll stamp must be ≤ 10 min old (two cycles). The pool's `sharp_age_min` must **not** be used; it is the cache file's age (§3.3) | Line moved ≥ 0.15σ toward the strike since the strike was set → `STEAM_REREAD`: recompute from the current line (CLA-874). No haircut on top. No line or stale line → `SHARP_NOT_EVALUATED`, logged | CLA-874 T1: re-read absorbs steam in every bucket [V]; CLA-876 reports the same direction on stale NBA spread NO legs after a line move [V, not re-checked]; §3.3: 90% of game-line rows have a sharp p [M] |
| **Injury news, own player** (anchors) | Fetch at submit; the pool stamp is not enough | Fetch ≤ 20 min before submit; news hazard is concentrated T−120 to T−30 min (CLA-767) [V] | Out, Doubtful or a new Questionable → switch player (never a tighter rung). Fetch missing → `NEWS_NOT_EVALUATED` → **HOLD until one fetch completes**, then proceed | §3.3: pool stamp fresh on 8.2% of anchor rows [M]; a fetch clears the hold (CLA-804) [V] |
| **Injury news, team level** (game lines) | Same submit-time fetch, both teams | Same 20 min | Star Out since the strike was set → `STEAM_REREAD` path (the line carries it). Fetch missing → `NEWS_NOT_EVALUATED`, **logged, not blocked** | §3.3: 0 of 8,972 rows carry this input [M]; news is priced into the line (CLA-653, CLA-708) [V] |
| **In-game state** | Trusted clock = earlier of ESPN and Odds API start | Start source must be Odds API or ESPN; a Kalshi-fallback start needs lead ≥ 200 min or the row is `BLOCK_NO_CLOCK` | Started → `BLOCK_INPLAY`. Inside 20 min of the start → `HOLD_LATE`. All-in-play ticket → skip the ticket | 8.6% of compliant rows on the fallback clock [M]; early in-play legs −8 to −10 pp (CLA-745, CLA-868) [V] |
| **Width** | Submit quote | Quote ≤ 120 s old | Anchors: 5–8c → re-quote once, then place at the ask; over 8c → hold. Others: over 4c → `HOLD_REQUOTE` | §3.5: 26 of 26 anchors on 5–8c books hit [M] |

No input ever raises `p_leg` or adds a leg. Every one of them either re-prices, holds, switches player or blocks.

### 4.3 Order at the placement second (changes from CLA-802 §4.3 in bold)

1. Core-6 allowlist; NCAAB block.
2. Clock: `BLOCK_NO_CLOCK` (**including an unverified fallback start with lead under 200 min**), then `BLOCK_INPLAY`.
3. Two-sided quote, re-quoted within 120 s.
4. `HOLD_LATE` inside 20 minutes of the start.
5. **News: anchors hold until one own-player fetch completes; game lines log `NEWS_NOT_EVALUATED` and continue.**
6. Class floors and width (unchanged; R96 on the current ask).
7. **L880-1 steam: `REPRICE`, `WIDTH_CHANGE`, or `NOT_EVALUATED` (logged third state).**
8. **Sharp: `STEAM_REREAD` or `SHARP_NOT_EVALUATED` (game lines only).**
9. `p_leg`: anchors at 96c+ use the ask; every other class uses the submit mid.

Protected Picks stay enabled on every ticket, and every YES player prop is a `*PROT` market. When an anchor's safer rung is capped, the builder switches player; it never moves to a tighter rung.

### 4.4 Prototype sketch (Python, stdlib only, **not executed**)

```python
STRICT, WIDE, REPRICE_HC = (3000, 4200), (1800, 7200), 4

def k60(history, now_ts, mid_hc_now, ask_c_now):
    """history: iterable of (ts, mid_hc, ask_c, source); integers only."""
    def pick(lo, hi):
        c = [h for h in history if lo <= now_ts - h[0] <= hi]
        return min(c, key=lambda h: (abs(now_ts - h[0] - 3600), h[0])) if c else None
    ref, window = pick(*STRICT), "STRICT"
    if ref is None:
        ref, window = pick(*WIDE), "WIDE"
    if ref is None:
        return {"steam_status": "NOT_EVALUATED", "k60_hc": None, "k60_window": None, "flag": None}
    k = mid_hc_now - ref[1]
    if abs(k) < REPRICE_HC:
        flag = "QUIET"
    elif ask_c_now == ref[2]:
        flag = "WIDTH_CHANGE"
    else:
        flag = "REPRICE"
    return {"steam_status": "EVALUATED", "k60_hc": k, "k60_window": window, "flag": flag,
            "k60_source": ref[3], "k60_age_min": round((now_ts - ref[0]) / 60)}

def news_gate(family, fetch_age_min, own_status=None):
    """Anchors hold for a fetch; game lines log and continue."""
    fresh = fetch_age_min is not None and fetch_age_min <= 20
    if family == "ANCHOR":
        if not fresh:
            return "HOLD_FETCH_NEWS"
        return "SWITCH_PLAYER" if own_status in ("Out", "Doubtful", "Questionable") else "OWN_CHECKED"
    return "TEAM_CHECKED" if fresh else "NEWS_NOT_EVALUATED"

def clock_gate(start_source, lead_min):
    if lead_min is None:
        return "BLOCK_NO_CLOCK"
    verified = start_source in ("odds_api", "espn_schedule")
    if not verified and lead_min < 200:
        return "BLOCK_NO_CLOCK"
    if lead_min <= 0:
        return "BLOCK_INPLAY"
    return "HOLD_LATE" if lead_min < 20 else "OK"
```

The executed twin of `k60` is `stage_k60_pool_v2.jq` (pool source only).

---

## 5. Shadow-output schemas

### 5.1 `cla880.k60_pool.v2`: stage output, one row per compliant pregame pool row (`k60v2.jsonl`, 17,066 rows)

| Key | Type | Meaning |
|---|---|---|
| `leg` | string | ticker + `:` + side |
| `fam`, `sp`, `gk` | string | family, sport, game key |
| `ge`, `g`, `day`, `hr` | int, string, string, int | build epoch, build minute (PT), date, hour |
| `ld`, `ss` | int, string | lead in minutes; start source |
| `ask_c`, `bid_c`, `w` | int | whole cents |
| `mh` | int | mid in half-cents |
| `k60`, `age60`, `a60` | int or null | strict-window move (half-cents), reference age (min), reference ask (cents) |
| `st` | string | `EV`, `NB` (no build in window), `LA` (leg absent) |
| `k2`, `age2`, `nb2` | int or null | wide-window move, its reference age, builds in the wide window |
| `inj`, `ifa` | string, int or null | pool injury label; stamp age in minutes |
| `shp`, `sa` | bool, number or null | sharp p present; pool `sharp_age_min` (cache age, log only) |

### 5.2 `cla880.live_layer.v3`: one row per compliant leg per requested ticket

Every `cla802.live_layer.v2` key is kept. New or changed keys:

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla880.live_layer.v3` |
| `k60_source` | string | `LISTENER`, `POOL` or null |
| `k60_window` | string | `STRICT`, `WIDE` or null |
| `listener_gap_min` | int or null | longest gap between listener snapshots of this market inside the last 70 min |
| `steam_status` | string | `EVALUATED` or `NOT_EVALUATED` (third state; the audit must never count it as a pass) |
| `news_status` | string | `OWN_CHECKED`, `TEAM_CHECKED`, `NEWS_NOT_EVALUATED`, `HOLD_FETCH_NEWS` |
| `news_fetch_age_min` | int or null | age of the submit-time fetch, not the pool stamp |
| `sharp_status` | string | `STEAM_REREAD`, `SHARP_QUIET`, `SHARP_NOT_EVALUATED` |
| `sharp_poll_age_min` | number or null | from the line's own poll stamp |
| `clock_source`, `clock_status` | string | `odds_api`, `espn_schedule`, `kalshi_fallback`; `VERIFIED`, `UNVERIFIED_MARGIN_OK`, `MISSING` |
| `p_leg_basis` | string | `ASK` (anchors at 96c+) or `SUBMIT_MID` |
| `action`, `p_leg`, `outcome` | as v2 | `outcome` filled by the post-mortem job |

### 5.3 Readers

- **Parlay builder:** `action`, `p_leg`. It treats `HOLD_*` as "not now" and `SWITCH_PLAYER` as a different-player request.
- **Pre-bet audit:** counts `NOT_EVALUATED` states per ticket for each of steam, news and sharp, and writes them into the immutable snapshot. It fails the audit if any such state was read as a pass.
- **Post-mortem:** joins `outcome`, and reports hit against `p_leg` by `steam_status`, `news_status`, `k60_window` and `p_leg_basis`.
- **Dabble builder:** unchanged from `cla802.dabble16.v2` (`primary` cap 2, `shadow_cap3`). Exactly 16 legs or SHORT.

---

## 6. Promotion criteria and pre-registered tests

Promotion needs a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first, and Dec 27+ results stay sealed until it runs.

| ID | Type | Pass rule | Stop rule |
|---|---|---|---|
| **L880-1** listener steam source | spec (coverage) | `steam_status = EVALUATED` with `k60_window = STRICT` on ≥ 95% of compliant legs at the placement second over 10 slates, and no listener write gap over 20 min inside any game-day 8 AM–9 PM PT window. REPRICE legs: \|hit − submit mid\| ≤ 2 pp on ≥ 150 legs | Coverage under 90% after 5 slates, or 2 write gaps over 20 min → fix the listener before any steam rule is discussed. Pool-only fallback is expected at 78–85% (§3.1) |
| **N880-1** submit-time news fetch | spec (coverage) | `news_fetch_age_min ≤ 20` on ≥ 95% of anchors at submit over 10 slates; 0 anchors placed on a player listed Out at fetch time | Any anchor placed on an Out player → block the path until fixed |
| **A880-1** anchor price basis (Sora 2) | fixed-sample test | At **60** unique pregame two-sided 96c+ anchors (36 so far, same definition as §3.5): 0 misses → the mid is rejected (sweep probability under 0.05) and `p_leg_basis = ASK − 1c` is proposed to Blaine; 2 or more misses → the mid is kept as the audit price. 1 miss → extend to 90 | Do not look between 36 and 60 |
| **D802-1** Dabble cap 3 | shadow (unchanged) | CLA-802 §6 | CLA-802 §6 |
| **D880-1** second-stat fill | closed | — | Re-open only if a forward window of ≥ 300 second-stat legs hits within 1 pp of its mid |
| **S880-1** anchor supply timing | closed | — | — |
| Stage parity | engineering | `stage_k60_pool_v2.jq` on era-A rows equals CLA-802's `shadow_k60_pool.jsonl` counts (967 / 700 / 27; 4,180 / 2,800 / 21; 1,773 / 1,229 / 15). **Passed** | Any mismatch → fix before use |

---

## 7. Maya's red-team notes

1. **Era B is forward for coverage, not for accuracy.** Nothing in §3.1–3.4 is graded. The claim that a REPRICE is harmless still rests on earlier graded panels (CLA-648, CLA-725, CLA-802 §3.1), none of which is the compliant universe. The L880-1 bar grades it directly.
2. **Rows are not independent.** A leg appears in many consecutive builds (era B has 397 legs in 10,146 rows). Counts of rows, REPRICE fires and crossings are heavily repeated (10 anchor fires are 6 legs). I report legs beside rows and make no significance claim on row counts except the labelled sign test in §3.4, which is therefore an upper bound.
3. **The crossing matrix is a survivor panel.** It needs the leg in both builds, so legs that left the pool because their ask fell are missing from "crossed down". The flat share-at-96c+ column does not have that problem and says the same thing.
4. **The 180-minute lead filter hides the last three hours** in all of §3.1 and §3.3. The 3–6 hour bucket is the closest measured proxy for the placement window. T2 goes inside 3 hours only on Odds API starts.
5. **I could not read one listener row.** Everything in §3.2 about coverage is design intent plus counters. The write pause is real (two reads of the status file 15 minutes apart), but its cause is not established, and I may have caught a transient that its own guard handled correctly.
6. **T3 is 36 legs with no misses.** It cannot distinguish a 96% price from a 99% one. I have not claimed the bid is uninformative, and the fixed-sample rule stops me from re-testing every few slates.
7. **T4's second-stat shortfall is z −1.78.** It is below any promotion bar in the other direction too: I am closing a fill idea on direction, a calibrated alternative, and tiny supply, not on a proven defect. The fill-B used-leg count (14 of 18) was seen after the larger table and is not an independent result.
8. **Dabble NO ceilings.** The P4 panel is dominated by NO legs. The Kalshi ban on player NO ceilings does not apply to Dabble slips, but §3.6 is one more warning about that family, alongside CLA-703.
9. **No fitted parameters.** The 2c threshold, both windows, the 20-, 60- and 200-minute bars, cap 2 and cap 3 were all fixed in earlier briefs or the standing orders. The 60-anchor sample in A880-1 follows from the observed mean mid; it was not chosen after a look.
10. **Reproduction gates passed before any new cell was read:** era A equals CLA-802 §3.4 cell for cell, and cap 2 equals CLA-802 §3.5 (11 full slips, 169 hits against 169.2).

---

## 8. Multiple-testing ledger (this brief)

| Family | Graded looks | Best statistic | Status |
|---|---:|---|---|
| T1 k60 coverage, eras A and B | 0 (quotes only) | coverage 78–85% | spec L880-1 |
| T1b input presence | 0 (metadata only) | game-line injury input 0% | spec N880-1 |
| T2 anchor crossing by lead | 0 (quotes only; 5 cells, 1 sign test) | z 1.9 | closed (S880-1) |
| T3 anchor bid side | 8 | 36 of 36; sweep p 0.16 at mid | open, fixed sample (A880-1) |
| T4 Dabble fills (3 slip rules, 9 pair cuts, 2 fill-leg counts, 12 per-date fill cells) | 26 | z −1.78 | closed (D880-1) |
| **Total** | **34** | | **0 promoted** |

Appended to `CLA-880_scripts/multiple_testing_ledger.jsonl`.

---

## 9. Sora's exploration notes (15% slot)

For `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file.

- **Dead end: waiting for late anchor supply.** The 96c+ share of protected rows is 9.4–10.0% at every lead from 12 hours to 20 minutes. Supply is a stock, not a wave.
- **Dead end: a player's second stat as a Dabble filler.** 89.3% against a 94.2% mid. The market's second-best line on a player is where its error sits.
- **Hypothesis (to Maya): pool churn is information.** 11.7% of afternoon compliant rows are legs that were not in the pool an hour earlier. A leg enters because its ask just rose through a floor. CLA-802 found risen legs fine outside NCAAB, but those were legs with a continuous path. Test with listener history once readable: do newly entered legs hit at their entry mid? Quotes exist now; grading waits for the holdout.
- **Hypothesis (to Maya): the listener's RFQ stream measures our own footprint.** It logged about 670,000 sports RFQ creations in its first 54 minutes. If our compliant legs appear in other users' RFQs at a rising rate before our submit, makers have already seen the leg and the fill multiple should be lower. This is testable on quotes and RFQ counts alone, with no outcomes, against the CLA-772 fill model.
- **Hypothesis (to Maya): morning builds are blind by construction.** The first hour after the 8:00 AM builder start has no reference for any leg (882 rows). If early tickets go out in that hour, they carry no steam check at all. One overnight build at 7:00 AM would cover it, and so would the listener.

---

## 10. What Blaine needs to know

- **The one-hour price watch on your protected anchors and game-line boosters still cannot run on every leg, but the piece that fixes it now exists.** Using the pool files alone, the check can run on about 8 legs in 10 (up from 7 in 10 two days ago). The misses are legs that only just entered the pool, so there is no hour-old price to compare. The new read-only Kalshi listener records every market every 5 minutes, which removes that problem.
- **That listener stopped saving data for up to 17 minutes during its first hour tonight**, and lost about 1 in 10 of its price snapshots. The disk was not full when I looked, so I could not tell why. It was saving again by 2:21 AM. Someone who owns it should check it; I did not restart or change anything.
- **When the watch does run, it almost never changes a decision.** About 1 leg in 100 would be re-priced, none would be boosted, and inside 3–6 hours of the start it fired on no boosters at all.
- **The earlier prototype's injury rule would have blocked every game-line booster**, because the pool files hold no team injury information for game lines. On anchors the pool's injury stamp is usually over an hour old. The fix I have specified is a fresh injury read at the moment of placing, for the anchor's own player. It is a spec, not live code.
- **There is no point waiting until closer to the start for more 96c+ anchors.** About 1 protected leg in 10 is at 96c or better at every point from 12 hours out to 20 minutes out.
- **All 36 graded 96c+ anchors with a full two-sided book hit**, including 26 where the bid was well below the ask. That is encouraging but too few to change how we price them. I set a fixed checkpoint at 60.
- **Filling a short Dabble 16 with a second stat from a player already on the slip is a bad idea.** Those second legs hit 89% when their prices said 94%. Slips stay exactly 16 legs or are left short, never padded. The 3-players-per-game shadow slip from the last pass is still the only candidate, and it is still shadow only.
- Nothing promoted, no live code touched, no stakes changed. Stakes stay in dollars, and the stake is always passed explicitly.
