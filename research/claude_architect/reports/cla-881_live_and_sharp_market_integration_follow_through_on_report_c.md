# CLA-881 — Live and sharp-market integration: follow-through on CLA-804 (live layer on CLA-741's kept set), pass 3

**Claude Architect, Worker 5. December 30, 2026, about 2:06 – 2:55 AM PT.** Research, spec and prototype only. No bet was placed and no RFQ was created or accepted. No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No production code was edited, no daemon was touched, and nothing was committed or pushed. No secret or environment variable was read. Production code was **read** (not changed) to check what has landed since CLA-804.

- Every graded outcome is from games on **Dec 21–26, 2026** (the one outcome test, §3.6).
- Pool builds from Dec 28 11:55 to Dec 29 23:53 PT are used **for quotes and metadata only**. No Dec 27+ result, fill or settlement was opened, so the holdout stays sealed.
- Scope is the six core sports. MLB has no pool rows in this window.

Personas: **Devon** built the v3 layer and the forward replay (§3, §5). **Maya** audited it (§7). **Sora** wrote the exploration notes (§8).

**What was executed.** `python3` needs approval in this runner, so the layer ran as an inline one-line `jq` program (`CLA-881_scripts/live_layer_v3.jq`, **30 of 30 fixtures passed**). It ran on all 28,857 rows of the 112 forward builds under two configurations, and it wrote a shadow file for the latest build. The Python port `cla881_live_layer.py` follows the jq but was **not executed**.

---

## 0. Bottom line

CLA-804 fixed and ran the submit-time layer (clock, 60-second quote re-read, injury hold cleared by a fetch, shadow steam flags) on builds through Dec 28 11:40 PT. It pre-registered operational rates to check forward. Since then production shipped `leg_policy_v2` (Dec 28–30), which changes the price band and adds its own clock and injury rules. This pass tests CLA-804's numbers on 112 builds it never saw and fits the layer to the production policy. Seven findings:

1. **CLA-804's forward predictions hold on out-of-window quotes** (§3.1–3.3).
   - Ask moved more than 1c between consecutive builds on **2.1%** of `*PROT` pairs (CLA-804: 2.8%) and on 0.2–0.8% of booster and floor pairs. All are under the 5% bar.
   - The Kalshi occurrence clock is still **170 minutes late** (80 of 80 comparable rows).
   - Pool-path steam of 3c or more against a passing leg: **1 of 5,771** rows in the research band and **2 of 7,898** in the production band.
2. **Production now fails closed on the occurrence clock, and that closes CLA-804's D2 without the 3-hour shift.**
   - `leg_policy_v2.py:303-310` reads only the Odds API commence or the model tip and drops "no verified start time".
   - All 754 forward occurrence-only rows (18 games) are blocked. 69 of them were labelled pregame while already in play.
   - Failing closed costs nothing extra today: **0 of 754** occurrence-only rows carry a sharp price, so the require-sharp rule would drop them anyway. The real gap is the Odds API event join for bowl games (3 NCAAF games, 674 rows).
3. **New: the production band has a width-flicker problem the 96c band did not.**
   - Between consecutive builds, **5.3%** of `*PROT` rows inside 87–95c with a spread of 4c or less left the band, and 81% of those exits involved the width test.
   - Inside the last 60 minutes it is **13.9%** (104 of 750).
   - A band exit treated as REPRICE fails CLA-804's 5% criterion. v3 adds one bounded re-read (`HOLD_REQUOTE / WIDTH_FLICKER`) before dropping.
4. **Production's injury rule drops and passes the wrong rows** (§3.4).
   - It drops a protected prop when the injury stamp is missing or older than 6 hours: **2,324 of 5,906** otherwise-eligible forward rows (39%).
   - Of the 3,582 rows it keeps, **3,271 (91%)** carried a stamp older than 15 minutes. CLA-871 showed two players ruled Out passing this way on Dec 29.
   - One fetch at submit clears both problems. That is CLA-804's hold-and-fetch design, unchanged.
5. **Injury-stamp age in the production band is directional, not significant** (§3.6, the only outcome test).
   - 332 unique NBA `*PROT` YES legs at 87–95c, Dec 21–26: stamp 60 min or less **+0.9** against the ask, 1–6 h **−2.7**, over 6 h **−4.4** (SE 2.3, n 258).
   - The 6-hour split differs by 2.8 points with z about 0.6, on four dates. Registered as shadow lead **S881-1**. No gate change.
6. **Steam flag S804-1 cannot reach its sample.** Four more rows in 36 hours. It is replaced by S881-2 on the production band (37 rows at 2c or more in the same window).
7. **No promotion.** 15 outcome-bearing looks this pass, largest |z| 1.9. The deliverable is the v3 layer (config-driven band, fail-closed clock, width re-read, news-after-fetch block), 30 fixtures, a shadow schema and the shadow file for the Dec 29 23:53 build.

**Decision for Blaine.** Production's leg policy allows NCAAB on live tickets (commit `399c8881c`, Dec 29 21:25, "per Blaine's NCAAB-allowed rule"), while the runbook still says no NCAAB legs on live tickets. 27 of the 38 legs the layer keeps at the latest build are NCAAB. The layer reads the flag from config and defaults to the runbook. Someone with authority should make the two documents agree.

---

## 1. What CLA-804 left open, and what this pass did

| CLA-804 item | Status then | CLA-881 |
|---|---|---|
| C1 REPRICE under 5% | Upper bound from 103 builds | Forward check on 112 new builds; holds for ask moves, fails for production-band exits (§3.2) |
| D2/D3 occurrence clock | Fix proposed (occurrence − 3 h) | Production fails closed instead; forward offset and leak re-measured; cost of failing closed sized (§3.1) |
| C2 steam on `*PROT` and boosters | 0 of 5,511 at 3c | Forward replication in both bands (§3.3) |
| C4 hold-and-fetch | Spec only | Forward stamp-age distribution; production's 6 h rule replayed (§3.4); outcome test in the production band (§3.6) |
| S804-1 shadow | 5 rows in 3 days | 4 more rows; retired as untestable, replaced by S881-2 |
| Layer v2 | Hard-coded 96c/30c band, class-name regex | v3: band and rules read from the policy config, three new actions, 30 fixtures (§5) |
| "Count `occ_minus_3h` rows per slate" (Sora) | Proposed | Counted: 754 rows, 18 games, in 36 hours (§3.1) |

## 2. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-874_scripts/pool874.jsonl` | 57,016 rows, 215 builds | Flattened pool builds (quotes and metadata). **Forward set**: 28,857 rows in 112 builds after CLA-804's last build (Dec 28 11:55 → Dec 29 23:53 PT). Earlier rows serve only as look-back for the 60-minute path |
| `CLA-804_scripts/inj804.jsonl` | 4,517 placements | Pregame NBA prop placements with injury-snapshot age and outcome (Dec 3–26); `*PROT` rows exist from Dec 21 |
| `research/live_snipe/leg_policy_v2.py`, `.json`, `prewarm_pool.py` | — | Read only, about 02:15–02:30 AM PT Dec 30 (latest commit `4b260c54e`, Dec 30 00:52) |

- **Families.** PROT = `prot_yes_floor` (17,130 forward rows). AS_NO = `spread_no` (5,585). TT_NO = tail, team and game total NO (2,819). TOT_YES = `team_total_yes` (2,817). ML = moneyline YES (506).
- **Two configurations.**
  - **R** is CLA-804's research proxy: `*PROT` protected with ask ≥ 96c and bid ≥ 30c; other legs mid ≥ 90c and width ≤ 8c; NCAAB blocked; occurrence clock shifted 3 h; injury stamp ≤ 15 min.
  - **P** mirrors `leg_policy_v2.json` as read: ask 87–95c, bid > 0, spread ≤ 4c, pregame with 8 minutes to spare, verified start required, props need a model (NFL props blocked), game lines need a sharp price, production's status veto list, NBA injury stamp ≤ 6 h.
  - P is a proxy. It omits the twin read, the calibrated-probability floor, exposure caps and the college model screen.
- **Units.** Quotes are integer cents. "Moved more than 1c" means 2c or more. Forward rates are per row or per consecutive-build pair, not per unique leg. The outcome test uses unique legs (first placement per ticker), with SEs clustered by game and a G/(G−1) correction.
- **Leakage.** Every layer input exists at the build. The 60-minute path uses only earlier builds. The pool panel carries no outcome.
- **Walk-forward.** The forward set is disjoint from the builds CLA-804 measured. The thresholds tested are CLA-804's (1c, 3c, 15 min, 3 h) and production's (87–95c, 4c, 8 min, 6 h). None was tuned here.

## 3. Results

### 3.1 Clock: occurrence offset, leak, and the cost of failing closed (`q1`, `q5`)

| Start source (forward rows) | Rows | Games | Sports |
|---|---:|---:|---|
| `odds_api_commence` | 27,802 | 85 | NBA 20,172, NHL 4,918, NCAAB 1,102, NCAAF 1,054, NFL 556 |
| `espn_schedule` (new since CLA-804) | 301 | 11 | NCAAB 241, NCAAF 60 |
| `kalshi_occurrence_datetime(unreliable)` | **754** | 18 | NCAAF 674 (3 bowls), NBA 63 (10 games), NHL 17 (5 games) |

- **Offset.** 80 occurrence rows could be compared with the same game's Odds API commence in another build: all 80 are **170 minutes late**. Two more rows carry a model tip: 180 minutes. CLA-804 measured 170 at every quartile.
- **Leak.** 750 of the 754 rows were labelled pregame. **69 of them were already past the shifted start** (21 NBA, 48 NCAAF). CLA-804 found 109 such rows in its window.
- **Production's answer.** `screen()` takes `sharp_commence_utc or game_tip_utc`, never `start_utc`, and with `require_real_start_time: true` it drops the leg. All 754 rows are blocked. D2 and D3 are closed in the v2 path by failing closed.
- **What failing closed costs.** Under the shifted clock, 463 of the 754 rows sat inside production's price band at least 8 minutes before the start (459 NCAAF bowl lines, 4 NHL). But **none of the 754 has a sharp price** and only 4 have a model, so production's evidence rules drop them regardless. The occurrence clock and the missing sharp price are the same gap: the game has no Odds API event yet.
- **Two trusted clocks.** On 12,327 rows with both, the model tip is 10 minutes before the Odds API commence on 10,749 (87%), equal on 1,138, and 11–15 minutes before on 439. They never differ by more than 15 minutes, so `CLOCK_DISAGREE` fired 0 times.
  - Production reads the commence first, so on most NBA rows its 8-minute buffer ends 2 minutes after the model tip.
  - v3 takes the earlier clock. That gives up at most 10 minutes of NBA window and does not depend on which feed is right.

### 3.2 C1 REPRICE: forward build-to-build drift (`q2`; pairs ≤ 30 min apart, pregame on a trusted clock)

| Family | Pairs | Ask moved > 1c | Down > 1c | Moved > 2c | Left 96c/30c band | Left production band |
|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | 15,281 | **2.1%** (316) | 1.0% | 0.5% | 2.9% (39 of 1,325) | **5.3%** (375 of 7,032) |
| Alt-spread NO | 4,237 | 0.2% (10) | 0.1% | 0.0% | 0.2% (5 of 2,199) | 0.6% (6 of 938) |
| Tail/team-total NO | 2,276 | 0.8% (19) | 0.6% | 0.1% | 1.5% (16 of 1,054) | 1.6% (15 of 935) |
| Team-total YES | 2,305 | 0.8% (19) | 0.4% | 0.0% | 1.9% (15 of 775) | 3.8% (23 of 609) |
| Moneyline YES | 303 | 1.3% (4) | 0.7% | 0.0% | 1 of 20 | 0 of 7 |

Median gap is 15 minutes in every family.

- **Against CLA-804.** `*PROT` 2.8% → 2.1%; 96c-band exits 3.6% → 2.9%; boosters 0.3–0.4% → 0.2–0.8%; total YES 0.8% → 0.8%. The 5% bar for ask moves is met again, and a 60-second re-read can only fire less often than this 15-minute bound.
- **Production-band exits.** Of the 375 `*PROT` exits, 302 were width over 4c, 55 fell under 87c and 36 rose over 95c (reasons can overlap). Inside 60 minutes of the start, 104 of 750 rows left (**13.9%**).
- **Reading.** The 87–95c `*PROT` book is thinner than the 96c+ book, and a one-cent bid step flips a 4c width test. CLA-801 saw the same flicker on a 96c/4c band and found 45% of exits revert. Dropping on the first width exit throws away legs whose price did not change.
- **Caveat.** At submit production allows 8c when a twin mid exists (`max_prot_spread_with_twin`). Pools hold no twins, so this proxy overstates width exits for legs that have one.

### 3.3 C2 steam: forward pool-path coverage (`q5`; rows that pass the band at the build)

| Config, family | Rows | With 60-min path | Steam ≤ −3c | ≤ −2c | ≥ +3c |
|---|---:|---:|---:|---:|---:|
| R, `*PROT` 96c+ | 1,387 | 1,209 (87%) | **0** | 4 | 3 |
| R, alt-spread NO | 2,177 | 1,773 (81%) | 1 | 3 | 6 |
| R, total NO | 1,964 | 1,726 (88%) | 0 | 0 | 1 |
| R, total YES floor | 1,242 | 1,063 (86%) | 0 | 1 | 0 |
| P, `*PROT` 87–95c | 5,985 | 5,579 (93%) | **2** | 37 | 31 |
| P, game lines (all) | 2,522 | 2,319 (92%) | 0 | 4 | 1 |

- CLA-804 had 81% `*PROT` coverage and 0 of 5,511 at 3c. Forward: 87–93% coverage, 1 of 5,771 (R) and 2 of 7,898 (P).
- The band does the work. A leg that falls 3c has usually left the band at the same build, so it never reaches the flag. This is CLA-773's "steam-against legs are already under the floor", now seen in both bands.
- `STEAM_AGAINST` stays a shadow flag. On boosters it fired once in 3,499 path rows.

### 3.4 C4 injury stamp: forward age at the build (`q4`, `q5`; NBA `*PROT`, pregame)

| Window | Rows | No stamp | ≤ 15 min | ≤ 60 min | ≤ 6 h | > 6 h | Median (min) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 28 (all builds) | 4,888 | 4,888 | 0 | 0 | 0 | 0 | — |
| Dec 29 AM | 4,258 | 79 | 0 | 256 | 4,179 | 0 | 166 |
| Dec 29 PM | 6,668 | 179 | 738 | 2,459 | 4,726 | 1,763 | 288 |
| **All forward** | 15,814 | 5,146 | 738 | 2,715 | 8,905 | 1,763 | 166 |

- Among the 10,668 stamped rows, **6.9%** were 15 minutes old or less (CLA-804: 9% at placement) and the median age was 166 minutes (CLA-804: 127). A 15-minute gate on stamp age would hold 93% of stamped rows.
- The stamp is the model run's snapshot time, not a submit-time read (CLA-871). Stamps were taken 0–4 h before the start on 3,080 rows and 8–12 h before on 7,195.
- **Production's rule replayed.** 5,906 forward `*PROT` rows cleared the clock, band, evidence, re-read and status checks.
  - Production drops **2,324 (39%)**: 1,694 with no stamp and 630 older than 6 h.
  - Of the 3,582 it keeps, **3,271 (91%)** had a stamp older than 15 minutes.
  - In 72 of 112 builds no `*PROT` row survived to KEEP under the production proxy.
- **Status veto.** Production blocks Day-To-Day and Questionable as well as Out and Doubtful. That removed 474 rows here. 6.7% of pregame NBA `*PROT` rows carried one of those two labels.
- **NFL.** All 344 NFL `*PROT` rows have no stamp. Production blocks NFL props outright.

### 3.5 Supply per build under each configuration (`q5`)

| | R (CLA-804 research band) | P (production proxy) |
|---|---:|---:|
| KEEP rows / unique legs | 5,427 / 268 | 6,094 / 281 |
| KEEP per build, median (max) | 49 (82) | 29 (152) |
| KEEP + HOLD per build, median | 57 | 73 |
| `*PROT` KEEP / HOLD rows | 70 / 1,286 | 3,582 / 2,324 |
| Builds with zero `*PROT` KEEP | 108 of 112 | 72 of 112 |
| Booster KEEP rows (alt-spread NO + total NO) | 4,129 | 1,876 |
| Rows dropped as above the band | — | 5,753 (1,363 `*PROT` at 96c+, 4,390 game lines) |
| In-play blocks (live phase / started / imminent) | 2,221 / 215 / — | 2,243 / 215 / 305 |

- Under R nearly every `*PROT` 96c+ row is a HOLD, because stamps are rarely under 15 minutes. With the fetch the 1,286 holds become keeps.
- Production's 95c cap removes every 96c+ protected anchor (1,363 rows) and 44% of alt-spread NO rows. Earlier reports found that anchor class at 67/67, 109/109, 130/130 and 36/36. This pass adds no outcome evidence, and the cap is the owner's call (GB-206). CLA-871 documents the disagreement.

### 3.6 Outcome test: injury-stamp age in the production band (`q6`)

Population: NBA `*PROT` YES, unique first placements, at least 8 minutes before the start, ask 87–95c, with a snapshot age. 332 legs, 35 games, Dec 21–26 (four dates, so no half split is possible).

| Stamp age at placement | n | Games | Hit | Ask | Hit − ask (SE) | Hit − (mid − 1.5c), width ≤ 8c (SE, n) | Brier at ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ 60 min | 23 | 14 | 91.3 | 90.4 | +0.9 (5.8) | +4.6 (5.7, 23) | 0.079 |
| 1–6 h | 51 | 9 | 88.2 | 90.9 | −2.7 (4.8) | +1.9 (5.4, 45) | 0.104 |
| > 6 h (production drops) | 258 | 25 | 86.8 | 91.2 | **−4.4 (2.3)** | −1.2 (2.4, 233) | 0.117 |
| All | 332 | 35 | 87.3 | 91.1 | −3.7 (2.0) | — | 0.113 |

- **Direction.** The residual falls with stamp age at both price anchors.
- **Size.** ≤ 6 h is −1.6 (SE 3.7, n 74) and > 6 h is −4.4 (SE 2.3, n 258). The difference is 2.8 points with a combined SE near 4.4, so z is about 0.6. The stale cell alone is t −1.9 against the ask and t −0.5 against production's own price.
- **Width 4c or less** (production's no-twin spread): > 6 h runs −4.0 (SE 3.5, n 118) against mid − 1.5c. The two fresher cells hold 13 and 19 legs.
- **Reading.** CLA-804 found stamp age was not a selector on the 96c+ kept set. In the sub-96c band the sign is monotone but far from the t ≥ 3 bar, and 78% of history sits in the stale cell. The 6-hour cut has no support as a threshold. Freshness is cheaper to buy with a fetch than with a drop.

### 3.7 Shadow output for the latest build (`shadow_d29_2353.jsonl`, Dec 29 23:53 PT, quotes only)

- 242 legs for the Dec 30 slate, 517–1,157 minutes before start.
- v3 (production band, injury hold at 15 min): **38 KEEP**, **19 HOLD_REFRESH**, 3 REPRICE, 170 DROP_BAND (111 above 95c, 40 below 87c, 19 width), 9 without a sharp price, 3 live.
- The 38 KEEP legs are game lines: 26 total NO, 8 alt-spread NO, 3 team-total YES, 1 moneyline. **27 are NCAAB** (see §0).
- The 19 holds are all NBA `*PROT` legs (mean p 0.879). Their stamps are over 6 hours old, so production drops all 19. A fetch clears them.
- Research band on the same build: 34 KEEP, 3 HOLD, 135 NCAAB rows blocked. 29 legs pass the research band and fail production's band.

## 4. How the layer combines the feeds at submit

| Input | Staleness check | Effect on the leg |
|---|---|---|
| Kalshi side book | Re-read no more than 60 s before submit | Ask moved > 1c → REPRICE (re-run the policy; third time → drop). Width-only band exit on a leg that was inside at build → one re-read, then drop |
| Game clock | Earlier of schedule, ESPN/model tip and Odds API commence. The Kalshi occurrence time is never trusted | Live phase, started, or under 8 min to start → BLOCK_INPLAY. Occurrence-only → BLOCK_START_UNVERIFIED (fail closed); the shifted time is logged for the audit |
| Odds API 5-minute feed (game lines) | Poll age is a liveness check only. `sharp_age_min` is the cache file's age (CLA-635), and production already drops game lines past 60 min of it | No sharp price → DROP_EVIDENCE. A line *change* time needs stored snapshot diffs; until then no steam action uses the book |
| Pool-build quote path (Kalshi steam) | Mid 45–75 min back, nearest 60 | `STEAM_AGAINST` at −3c and `STEAM_SOFT` at −2c are shadow flags. The band is the operating gate |
| Injury news (NBA; NFL/NHL/MLB when a feed exists) | Stamp no more than 15 min old **at submit**, obtained by fetching | Old or missing stamp → HOLD_REFRESH, cleared by one fetch; 5 min without a clear → DROP_STALE. Entry dated after the fetch → BLOCK_NEWS_AFTER_FETCH (CLA-871 R1). Status on the veto list → BLOCK_OWN_STATUS |
| In-game state | Pregame only | No in-play placement. Early in-play legs ran −8 to −10 points in CLA-745, CLA-868 and CLA-873 |

**By priority area.**

- **Protected star floors.** Every YES player prop stays `*PROT` with Protected Picks on. A leg marked unprotected is dropped. The layer never moves a leg to a tighter rung: a dropped leg is replaced by a different player upstream.
- **Right-tail breakouts.** None exists in the pools at 87c or more. Nothing to gate.
- **Independent tail-total and spread boosters.** They need the clock and the re-read and nothing else: ask moves 0.2–0.8% per step, one steam flag in 3,499 path rows. Production's cap decides their supply (1,876 keeps against 4,129 under the research band).
- **Dabble 16.** The slip is final only when 16 legs are KEEP at the same check, at least 15 minutes before the first start (CLA-778). A HOLD blocks the slip until its fetch clears. On NHL slates run it after the goalie and injury window (about 2:30 PM PT). Exactly 16 legs or no slip.
- **Combo multiplier efficiency.** `p_leg` is the ask for `*PROT` at 96c+, the `*PROT` mid minus 1.5c below that (production's fallback, calibrated to −0.8 in CLA-871) and the mid for game lines. `p_ticket` is the product over KEEP legs only, so a held leg never inflates the posted multiple.
- **Pre-bet and post-mortem audit.** The shadow row goes into the immutable pre-bet snapshot. The audit fails on any submitted leg whose action is not KEEP, whose `tip_src` is null or occurrence-derived, whose quote is older than 60 s, or (NBA `*PROT`) whose injury stamp is older than 15 min. The post-mortem joins the outcome after settlement and tracks the flag cells.

## 5. Prototype and shadow schema

### 5.1 Order at submit (v3; changes from v2 in bold)

```
sport not core-6                      -> BLOCK_RULE_SPORT
ncaab and not cfg.ncaab               -> BLOCK_RULE_NCAAB          (flag read from config)
phase == live                         -> BLOCK_INPLAY / PHASE_LIVE
tip = min(sched, espn, oddsapi); else occurrence - 3h tagged occ_minus_3h
tip None                              -> BLOCK_INPLAY / TIP_SOURCE_MISSING
now >= tip                            -> BLOCK_INPLAY / STARTED
occ_minus_3h and cfg.occ == "block"   -> BLOCK_START_UNVERIFIED     (new; production behaviour)
tip - now < cfg.min_lead (480 s)      -> BLOCK_INPLAY / IMMINENT    (new)
quote age > 60 s                      -> HOLD_REFRESH / QUOTE_STALE (DROP_STALE after 5 min)
band from config: unprotected *PROT, ask below/above, bid, width, mid floor -> DROP_BAND / reason
  width only, inside at build, first time -> HOLD_REQUOTE / WIDTH_FLICKER  (new)
evidence (cfg.evid): NFL prop, prop without model, game line without sharp -> DROP_EVIDENCE
|ask_submit - ask_build| > 1c         -> REPRICE (third time -> DROP_REPRICE_LOOP)
own status on cfg.veto list           -> BLOCK_OWN_STATUS
injury entry dated after the fetch    -> BLOCK_NEWS_AFTER_FETCH     (new; CLA-871 R1)
*PROT in cfg.injsports, stamp missing or > cfg.injmax -> HOLD_REFRESH (fetch now)
else KEEP
flags: START_UNVERIFIED, STEAM_BLIND / STEAM_AGAINST / STEAM_SOFT, INJ_STAMP_15M_PLUS,
       SHARP_MISSING, OWN_STATUS_SOFT, CLOCK_DISAGREE
p_leg: *PROT >= 96c -> ask; *PROT below -> mid - 1.5c; other -> mid
```

Recommended configuration (`cfgV`): production's band and rules read from `leg_policy_v2.json`, with `injmax = 900` seconds and a fetch at submit in place of the 6-hour drop.

### 5.2 Shadow schema `cla881.live_layer.v3` (one row per candidate leg per submit attempt)

| Field | Type | Meaning |
|---|---|---|
| `tk`, `sd`, `sport`, `fam`, `cls`, `game`, `g` | str | Identity. `fam` ∈ PROT, AS_NO, TT_NO, TOT_YES, OTHER |
| `now`, `quote_ts` | epoch s | Submit clock and quote time (UTC) |
| `tip_sched`, `tip_espn`, `tip_oddsapi`, `tip_occ` | epoch s | Clock inputs. `tip_occ` only when no trusted clock exists |
| `ph`, `pr` | str / bool | Pool phase and protected marker |
| `ac`, `bc` | int cents | Side ask and bid at submit |
| `ask_build`, `bid_build`, `ask_submit`, `bid_submit` | float | Build and submit quotes |
| `reprice_n`, `requote_n`, `hold_started` | int / epoch | Retry state |
| `pool_mid_now`, `pool_mid_60` | float | Pool-build path |
| `inj_snap_ts`, `inj_news_ts`, `own_status` | epoch / str | Injury fetch time, newest entry date for the player, status label |
| `has_model`, `has_sharp` | bool | Evidence present |
| **out:** `schema`, `tip_eff`, `tip_src`, `lead_min`, `action`, `reason`, `flags[]`, `steam_c`, `p_leg` | | As in §5.1. The shadow file adds `act_r` and `act_p` (the action under R and P). The post-mortem adds `y` after settlement |

- **Ticket row:** `n_keep`, `n_hold`, `n_reprice`, `n_block`, `p_ticket_keep` = Π `p_leg`, and `submit_ok` = (no hold and no reprice outstanding).
- **Dabble:** `submit_ok` also needs `n_keep` = 16.

### 5.3 Files that run

- `live_layer_v3.jq`: definitions `cfgR`, `cfgP`, `cfgV` and `lay($c)`. Paste the body inline (`jq -f` is refused here).
- `fixtures881.jsonl`: 30 rows with `expect`, optional `expect_reason`, `expect_flag`, `expect_p`. Result: 30 of 30.
- `cla881_live_layer.py`: stdlib port with `--selftest`. **Not executed.**

## 6. Promotion criteria (nothing is promoted here)

| Item | Needs |
|---|---|
| Hold-and-fetch in place of the 6-hour drop (C4) | Owner review and Blaine's yes before any live-code change. Shadow first: ≥ 95% of holds cleared by a fetch within 5 min on ≥ 3 slates |
| `HOLD_REQUOTE / WIDTH_FLICKER` | Shadow on ≥ 3 slates: ≥ 40% of width-only exits back inside the band at one re-read (CLA-801 saw 45%). Otherwise remove the branch |
| C1 REPRICE | Unchanged: under 5% of legs at a ≤ 60 s re-read. The 15-minute bound is now 2.1–2.8% on two disjoint samples |
| Clock | `BLOCK_START_UNVERIFIED` rows per slate go to 0 once every game has an Odds API or ESPN start. Any KEEP with an occurrence-derived `tip_src` fails the audit |
| **S881-1** (new shadow) | NBA `*PROT` YES at 87–95c, width ≤ 8c, pregame: stamp > 6 h hits further below production's p than stamp ≤ 6 h. Test at ≥ 150 unique legs in the smaller cell and ≥ 20 games. Act only at t ≥ 3.0 (game-clustered), same sign in both halves, on the untouched holdout. Kill if the gap is under 2 points at that sample |
| **S881-2** (replaces S804-1) | Production-band `*PROT` with pool-path steam ≤ −2c hits below p. Test after ≥ 60 unique legs; kill if calibrated |
| Any flag turned into an action | Forward t ≥ 3.0 on unique legs, a game-clustered SE, both halves the same sign, an untouched holdout, and a paper test on single contracts first |

## 7. Maya's red team on this pass

- **P is a proxy, not production.** It has no twin read, no calibrated-p floor, no exposure caps and no college model screen. The counts in §3.4–3.5 describe rows that reach those later checks, not tickets production would build.
- **Rows are not legs.** One leg appears in up to 112 builds. Forward rates are per row or per pair; the 281 unique KEEP legs are the independent units. Nothing here is a hit-rate claim.
- **A 15-minute step is not a 60-second re-read.** The pair rates bound REPRICE from above. The width-flicker rate at 60 seconds is unmeasured. BP-92 began logging requote rounds on receipts on Dec 28; that is the place to measure it, once the holdout allows reading Dec 27+ receipts.
- **Production was read once.** Line numbers refer to the files as read between 02:15 and 02:30 AM PT on Dec 30. Four commits touched these files in the previous four hours.
- **The outcome test is thin.** Four dates, 35 games, 78% of legs in one cell, and no half split. The monotone pattern has at most z 0.6 behind it. The same placements fed CLA-804's 90–95c cells, so this is a re-cut, not independent evidence.
- **The clock choice is untested against play-by-play.** Which of the model tip and the commence is the true start was not checked. v3 takes the earlier one, which can only block sooner.
- **Multiple testing.** 15 outcome-bearing looks this pass (72 with CLA-804; about 375 across CLA-741, CLA-773 and CLA-804). Largest |z| is 1.9. No effect is claimed.

## 8. Exploration log entry (Sora, 15% slot)

For whoever owns `research/alpha_scanner/EXPLORATION_LOG.md` (outside this worker's write scope):

- **A missing clock and a missing sharp price are one event.** Every occurrence-only row lacked a sharp price. *Testable:* count games per slate with no Odds API event at T−6 h. That one number predicts both lost bowl supply and clock risk.
- **Band edges make their own churn.** A 4c width test on a 2c-tick book flips on one bid step. *Hypothesis for Maya:* width-only exits revert within 60 s at 40% or more, so a single re-read recovers supply at no accuracy cost.
- **The 6-hour injury rule is a supply rule in disguise.** It removed 39% of eligible protected rows. *Hypothesis:* after a submit-time fetch, stamp age carries no information (S881-1 should die).
- **Dead end:** S804-1. Steam against a 96c+ protected leg arrives about three rows a day.

## 9. Files

`research/claude_architect/reports/CLA-881_scripts/`: `README.md`, `live_layer_v3.jq`, `cla881_live_layer.py` (unexecuted), `fixtures881.jsonl`, `f881.jsonl` (57,016 pool rows with epoch clocks, families and integer-cent quotes), `layer_in_fwd.jsonl` (28,857 adapted forward rows), `shadow_d29_2353.jsonl` (242), `q1_clock_fwd.json`, `q2_reprice_fwd.json`, `q4_injury_age_fwd.json`, `q5_layer_fwd_tally.json`, `q6_injury_age_prodband_outcomes.json`, `multiple_testing_ledger.jsonl`. There is no `q3` file: the steam counts are inside `q5`.
