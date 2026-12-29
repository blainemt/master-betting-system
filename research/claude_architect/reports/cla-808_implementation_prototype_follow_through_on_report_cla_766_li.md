# CLA-808: Implementation prototype, pass 3 on CLA-766: the `*PROT` twin gate at the placement second, plus steam, injury news and in-game state

Claude Architect (Worker 8), written December 28, 2026, 11:58 to about 12:35 PT. Research only. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, parquet file or protected app, made no network call, and changed no git state.

- **Outcomes** are graded games dated **Dec 26 or earlier**.
- **Dec 27–28 rows** were read for quotes and pool metadata only, never for results.
- **Python** is refused in this runner. The executed reference is an inline `jq` stage. The Python port and its unit tests are written but **not executed**.
- **Personas.** Devon built the stage and adapters. Maya red-teamed them (§11). Sora wrote the exploration notes (§12).

Scripts, extracts and fixtures: `research/claude_architect/reports/CLA-808_scripts/` (see its `README.md`).

## Executive summary

1. **The twin cannot come from the pool. Today it has to be fetched.**
   - None of the 105 prewarm builds on disk (Dec 26 19:19 to Dec 28 11:55) contains the standard twin of a single `*PROT` YES leg: 0 of 18,662 leg-build rows.
   - `prewarm_pool.market_kind` returns `None` for standard player-prop series (`prewarm_pool.py:127–143`), so those markets are never scanned.
   - The tracker is too slow to stand in. Of the 666 unique `*PROT` YES legs in the Dec 27 pools, only 174 (26%) had a twin quote 90 minutes old or less at build time. On Dec 28 it was 28 of 168 (17%), with a median twin age of 178 minutes.
   - CLA-766's stage-S fix (add the twin ticker to the `fetch_markets` batch at `fast_parlay_placer.py:277`) stands. The build stage needs the same extra GET.
2. **New mechanism: the `*PROT` premium is mostly the `*PROT` book's own half-spread. The `*PROT` mid is the twin mid.** This uses pre-bet quotes on 371 unique Dec 27–28 legs with a fresh twin:
   - The `*PROT` integer-cent mid sits within 1c of the twin mid on 74% of legs and within 2c on 82%.
   - The median premium (`*PROT` ask − twin mid) is 2c on Dec 27, against a median `*PROT` half-width of 2c. The `*PROT` book is wider than the twin (median 4c against 2c).
   - The protection itself should be worth about **1.0c** (point 3). The "excess premium" (`*PROT` mid − twin mid − protection value) has a median of −0.5c (Dec 27) and −1.5c (Dec 28). **The market does not even charge for the protection in the mid.**
   - So "the `*PROT` ask is the wrong p" (CLA-739/766) is mainly a **spread** effect. That matches CLA-303 (`*PROT` mid = standard mid).
3. **First measurement of how often the protection actually pays.**
   - Kalshi settles an early-exit `*PROT` leg as `result: "scalar"`, with text such as "0 rebounds; protected pre-tipoff fair price". The house grader books it as **void**.
   - Of 972 unique graded `*PROT` YES legs (Dec 1–26), 16 settled scalar. Five of those were cancellations, which void the standard twin too. **The real protection payout count is 11 legs on only 5 player-games: 1.1%** (NBA 0.85%, NFL 2.7%, the NFL figure from one game).
   - Expected protection value ≈ 1.1% × p ≈ **1.0c** per leg.
   - All 97 tickets containing a scalar leg lost on other misses, so **how a combo pays when a scalar leg is its only non-hit is still unobserved.**
4. **The standing `*PROT` YES under-96c block re-measures at full population** (785 non-cancelled unique legs, 44 games, Dec 21–26, including NFL and legs missing from the fill rows):
   - −5.5 pp against the ask (game-clustered t −3.14) with scalars dropped.
   - −6.2 pp (t −3.42) if scalars count as misses (the all-hit "twin view").
   - −5.4 pp (t −3.14) with scalars credited at the ask.
   - The grader's void convention moves calibration by at most 0.7 pp.
   - **NFL `*PROT` YES under 96c ran −18.0 pp** (76 legs, 7 games, t −2.28).
   - **96c+ went 93 for 93** (non-scalar, 31 games), plus one scalar leg.
5. **The CLA-766 premium ≥ 3c lead is a disagreement between books, not just a wide `*PROT` book.**
   - Pre-bet legs with premium ≥ 3c have a 4.8c `*PROT` width, and a `*PROT` **mid** 3.5c above the twin.
   - Premium < 3c legs have a 3.2c width and a mid −0.3c from the twin.
   - So when CLA-766's ≥ 3c arm hit +8.1 pp against the twin mid, the `*PROT` book's own mid was the better price. That is a coherent hypothesis: the `*PROT` book reprices first and the twin is stale. **Shadow only.** It rests on 50 legs that overlap CLA-739.
6. **The injury feed on disk stopped.**
   - The ESPN NBA injury snapshots (`data/raw/nba_v2/injuries/`) end at **Dec 27 16:45 PT**. Every Dec 28 build sees a feed 19.4 hours old, and the model-file label is 15.7 hours old.
   - NFL has no injury source on disk at all.
   - Under G766's S4 rule, **every `*PROT` leg today is HOLD**. That is the correct fail-closed answer, and it is a supply outage.
7. **Supply under the full G766 v2 gate** (unique legs, last pregame build):

   | Slate | PASS | HOLD | BLOCK |
   |---|---:|---:|---:|
   | Dec 27 | 34 | 27 | 605 |
   | Dec 28 | 0 | 11 | 157 |

   Without the injury hold, Dec 27 would pass 61 and Dec 28 would pass 11, all of them 96c+. **G766 v2 reduces `*PROT` supply to the 96c+ band.** Dec 28 has only 11 such legs. That is enough for short tickets but not for 50X+ ladders (CLA-707: compliant tickets top out near 24.7x posted).
8. **Deliverable:**
   - an executed `jq` stage `stage_g766v2.jq` with schema `cla808.g766.v2` (§6), 13 fixtures covering every verdict path, the Protas trap and the future-stamp trap, and a pool + tracker adapter;
   - an unexecuted Python port `g766v2.py` with 14 rule tests and a parity test (`test_g766v2.py`);
   - a `dabble_p` field (the twin mid) for the Dabble 16-leg builder, and a `settle_value` helper for post-mortems;
   - updated promotion criteria (§9).

   **Nothing is promotable.** The research-only hold stands.

---

## 0. What this pass adds (not repeated from CLA-766)

| Question left open by CLA-766 | This pass | Section |
|---|---|---|
| Can the build stage find the twin without extra GETs? | No: 0 twins in 105 pools; the prewarm skips standard prop series | §1 |
| What is the premium made of? Is the ≥ 3c lead just width? | Decomposed on 371 pre-bet legs: width plus book disagreement; the protection is barely priced | §2 |
| How does a fair-price (early-exit) `*PROT` leg settle? (CLA-766 §6, "not verifiable") | `scalar` with an explicit text; the house grader books it void; 1.1% of legs; combo payout unobserved | §3 |
| Does the void convention bias CLA-766's hit rates? | At most 0.7 pp | §4 |
| NFL `*PROT` (CLA-766: "NFL untested") | 84 graded NFL legs, 7 games: −16.1 pp against the ask | §4 |
| Is a fresh injury read feasible from disk? | The feed stopped on Dec 27 16:45; NFL has none | §5 |
| A runnable gate with fixtures and schema | `stage_g766v2.jq` executed on 17,194 rows; port and tests | §6–8 |

## 1. The twin is not in the pool, and the tracker cannot supply it

**Pool contents** (`pool_twin_presence.jsonl`):
- 105 builds, 18,662 `*PROT` YES leg-build rows, **0 twins in the same pool**.
- Standard legs in the pool are game lines only (spread, team total, moneyline).
- The code reason: `market_kind` (`prewarm_pool.py:127–143`) returns `"prot_prop"` for any series containing `PROT`, and `None` for the standard player-prop series (`KXNBAPTS`, `KXNBAREB`, …). The latest pool's `series_scanned` lists only the `*PROT` prop series.

**Tracker coverage for the live pools** (`twin_path_d2728.jsonl`, `p1_shadow_summary_d2728.json`):

| Slate | Unique `*PROT` YES legs | Twin ever in tracker | Twin ≤ 90 min at build | Median twin age | Tracker stamps |
|---|---:|---:|---:|---:|---|
| Dec 27 | 666 (NBA 463, NFL 203) | 329 (49%) | 174 (26%) | 64 min | hourly, 06:08–17:11 |
| Dec 28 | 168 (NBA 141, NFL 27) | 103 (61%) | 28 (17%) | 178 min | hourly, 06:21–11:11 |

**Implementation consequence.** Both stages need a direct Kalshi GET of the twin:
- **Build (B):** derive `twin_ticker` with the series-only rule (Protas trap), then GET the twins in the same batch as the `*PROT` legs. That is about 150 extra GETs per build; today's builds make about 1,000 (`kalshi_get_calls`).
- **Submit (S):** add the twins to `fetch_markets` (`fast_parlay_placer.py:277`). `refresh_leg` (`:315–339`) already shows how to read bid and ask.
- Tracker twins stay as a shadow fallback with a 90-minute cap (`twin_src = tracker`).

## 2. What the `*PROT` premium is made of (pre-bet quotes, no outcomes)

Definitions are in integer cents (CLA-718):
- `prem = c(prot_ask) − twin_mid`
- `prot_value = r_prot × twin_mid`, with `r_prot = 0.011` (§3)
- `excess = prot_mid − twin_mid − prot_value`

Rows are unique legs, taking the last pregame build with a fresh twin.

| Quantity (cents) | Dec 27 p10 / p50 / p90 (mean) | Dec 28 p10 / p50 / p90 (mean) |
|---|---|---|
| Premium (ask − twin mid) | 0.5 / **2** / 4.5 (3.0) | 0 / **0.5** / 2 (0.9) |
| `*PROT` half-width | 0.5 / **2** / 3.5 (2.0) | 0.5 / **1.5** / 2.5 (1.3) |
| `*PROT` mid − twin mid | −1 / **0.5** / 2 (1.0) | −1.5 / **−0.5** / 0.5 (−0.4) |
| Excess premium | −2 / **−0.5** / 1.1 (0.0) | −2.5 / **−1.5** / −0.4 (−1.4) |
| `*PROT` width (all legs) | 2 / 4 / 7 | 1 / 3 / 6 |
| Twin width (fresh) | 1 / 2 / 5 | 1 / 1 / 2 |

**Agreement between books** (371 unique legs over both slates):
- \|`*PROT` mid − twin mid\| ≤ 1c on 275 (74%), and ≤ 2c on 303 (82%).
- Premium split, `*PROT` YES under 96c:

| Arm | Legs | Mean `*PROT` width | Mean `*PROT` mid − twin mid |
|---|---:|---:|---:|
| Premium ≥ 3c | 51 | 4.8c | **+3.5c** |
| Premium < 3c | 259 | 3.2c | −0.3c |

**Reading.**
1. On most legs, the gap between the `*PROT` ask and the twin mid is just the `*PROT` spread. The `*PROT` mid and the twin mid are the same number. A gate that floors on the **two-sided `*PROT` integer-cent mid** would land on the twin mid for about 3 legs in 4 **without an extra GET**.
2. The protection is worth about 1c, and the market's mid does not price it in (median excess is negative). Mechanically, that makes a `*PROT` leg priced at its mid slightly *cheaper* than its twin.
3. The premium ≥ 3c legs are where the two books **disagree**: the `*PROT` mid is 3.5c above the twin. CLA-766's +8.1 pp for that arm, measured against the twin mid, therefore says the `*PROT` mid was closer to the truth on those legs. One explanation is that the twin was the staler book (CLA-766: median twin age 52–164 min at placement). That is a hypothesis, not a result.
4. **Mid-floor against twin-floor at 90c** (101 legs under 96c with both mids): both pass 70, only the `*PROT` mid passes 17, only the twin passes 14. They disagree on 31% of marginal legs. Only the twin mid has an outcome validation (CLA-766 H2: −0.8 pp against the twin mid). The `*PROT` mid floor is therefore a **shadow alternative S1′**, not a replacement (§9).

## 3. How the protection actually settles

Source: `leg_grades` rows in `data/real_kalshi_combos.jsonl`. Every leg in every row used is dated Dec 1–26. A first pass that did not filter all legs was discarded unread (it mixed in Dec 27+ tickets); the stored file `scalar_tickets.jsonl` is filtered.

**`*PROT` YES legs with ticker dates Dec 1–26, all graded copies:** hit 4,555, miss 696, `scalar` (graded `void`) 71, unfinalized 1,106.

| Unique scalar `*PROT` YES legs | Count | Detail |
|---|---:|---|
| Cancelled | 5 | Garland Dec 21 (×3 stats), Hachimura Dec 25, Kuminga Dec 25. These would void the standard twin too. |
| "protected pre-tipoff / pre-kickoff fair price" | **11** | Garland Dec 23 (3PT, AST, PTS); C. White Dec 23 (3PT); J. Collins Dec 26 (3PT, REB); Morant Dec 21 (REB); St. Brown Dec 20 (REC ×2, REC YDS ×2) |

**Protection rates** (`prot_unique_graded.json`, 972 unique legs):

| Group | Unique legs | Early-exit scalar | Rate |
|---|---:|---:|---:|
| All | 972 | 11 (5 player-games) | 1.1% |
| NBA | 823 | 7 | 0.85% |
| NFL | 149 | 4 (one player-game) | 2.7% |

**Ticket consequence.** 97 tickets (Dec 1–26) contained a scalar leg. **All 97 lost**, and none had zero misses. So it is still unobserved whether Kalshi pays a combo that has one scalar leg (for example at the fair price × the rest), or treats the leg as a miss. The prototype therefore:
- prices the ticket all-hit probability with `p_hit` (a scalar leg is not a hit);
- carries `p_ev = p_use × (1 + r_prot)` as a shadow EV field only.

**Standard legs also settle scalar**, on 50 copies: "Cancelled" 28, "Confirmed DNP" 8, and 13 copies with the text "Sleeper OUT in Q2 or later". So DNP is not part of the `*PROT` protection value. The "Sleeper" text on standard markets was not investigated (§13).

## 4. The standing under-96c block, re-measured with scalar accounting

Population: 785 unique non-cancelled `*PROT` YES legs with an ask, Dec 21–26, 44 games. Every priced leg is from Dec 21 onward. Values are hit − ask in pp, with t clustered on the Kalshi game token (`p2b_prot_calibration_ex_cancel.json`).

| Cell | Legs | Games | Scalars | Scalar dropped | Scalar = miss (twin view) | Scalar = ask (EV view) |
|---|---:|---:|---:|---:|---:|---:|
| All | 785 | 44 | 7 | **−5.5 (−3.14)** | −6.2 (−3.42) | −5.4 (−3.14) |
| NBA | 701 | 37 | 7 | −4.2 (−2.55) | −5.0 (−2.88) | −4.1 (−2.56) |
| NFL | 84 | 7 | 0 | **−16.1 (−2.15)** | −16.1 | −16.1 |
| Ask 90–96c | 284 | 42 | 4 | −6.6 (−2.85) | −7.9 (−2.95) | −6.6 (−2.86) |
| NBA under 96c | 615 | 36 | 6 | −5.1 (−2.74) | −5.9 (−2.98) | −5.1 (−2.75) |
| NFL under 96c | 76 | 7 | 0 | **−18.0 (−2.28)** | −18.0 | −18.0 |
| Ask 96c+ | 94 | 31 | 1 | **93/93 hit** (+2.5) | +1.4 | +2.5 |

By band (all sports, scalar dropped; from `p2_…json`, which still includes the 4 cancellations):

| Band | Legs | Result vs ask |
|---|---:|---|
| Under 85c | 198 | −9.1 pp (t −2.19) |
| 85–90c | 210 | −4.0 pp (t −1.54) |
| 90–96c | 287 | −6.6 pp (t −2.85) |
| 96c+ | 94 | 100% hit |

**Reading.**
1. **The void convention is immaterial for calibration** (≤ 0.7 pp at the population level). It matters for the ticket all-hit event, where a scalar leg is not a hit.
2. **This is a re-measurement, not new evidence.** It overlaps CLA-739/766 almost completely on NBA. It adds 84 NFL legs and legs absent from the fill rows. It confirms the standing block's size at t −3.1 on 44 clusters.
3. **NFL `*PROT` under 96c is the worst cell measured so far** (−18 pp on 7 games). It agrees with CLA-105 (NFL late-season floors fail) but carries a sample-size warning. The NFL twin is untested, because the tracker carries no NFL standard twins for these legs.
4. **96c+ stays clean: 93/93**, against CLA-741's 67/67 and CLA-766's 25/25. Keep the ask anchor there.

## 5. Injury news: the source on disk stopped

- The `data/raw/nba_v2/injuries/` snapshots ran every 30–60 minutes through the afternoon (Dec 26: 08:45 to 19:33; Dec 27: 11:16 to 16:45). The last file was written **Dec 27 16:45 PT**.
- `2026-12-28_T0001.json` is the Dec 28 slate file, written Dec 27 00:01.
- Measured in the replay:

| Slate | Injury snapshot age at build: p10 / p50 / p90 | Model-file label age (median) |
|---|---|---|
| Dec 27 | 6 / 25 / 95 min | 0.7 h |
| Dec 28 | **1,164 min (19.4 h)** at every build | 15.9 h |

- NFL legs have no injury source on disk, so `inj_ts = null` → HOLD.
- **Consequence.** G766 S4 HOLDs every `*PROT` leg on Dec 28, so a placer running G766 v2 today would place no `*PROT` leg. That is the intended fail-closed behaviour. The operational fix is to restore the snapshot job, or fetch the status at submit. This is noted for Blaine; nothing was restarted.
- Labels seen at build on Dec 27–28: Not listed 13,052 rows, Active 2,457, Day-To-Day 259, Questionable 58, none 1,223. Day-To-Day and Questionable are `INJURY_DESIGNATED` BLOCKs (21 unique legs on Dec 27).

## 6. The prototype: gate G766 v2

### 6.1 Rules

The stage runs once per candidate leg per clock: B (build), R (re-screen) or S (submit). Order of evaluation does not matter; every rule is evaluated and reported.

| Code | Type | Rule | Evidence |
|---|---|---|---|
| `START_UNVERIFIED` | BLOCK | `start_src` ∉ {odds_api_commence, espn, espn_scoreboard, verified} or start missing | CLA-704/745 fail-closed start |
| `INPLAY_PROT_PRETIP_FAIR` | BLOCK | verified start and `now ≥ start` (unless Blaine enables in-play `*PROT`) | CLA-766 §6; protection pays pre-tip fair |
| `PROT_YES_LT_96` | BLOCK | `prot_ask < 0.96` (standing research block, unchanged) | §4: −5.5 pp, t −3.14; CLA-739/741 |
| `NO_FRESH_TWIN` | BLOCK | ask < 0.96 and no twin within the source cap: placer_get 60 s, pool_get 900 s, tracker 5,400 s | §1 |
| `P_USE_BELOW_FLOOR` | BLOCK | `p_use < floor` (floor = Blaine's requested floor; default 0.90) | CLA-766 S1 |
| `INJURY_DESIGNATED` | BLOCK | label not in {active, not listed, available, probable} | standing injury check |
| `INJ_SOURCE_STALE` | HOLD | injury stamp missing, **in the future**, or older than 1,800 s | §5; defect D1 (§8) |
| `INJ_CHANGED_REQUOTE` | HOLD | status changed since build → re-fetch and re-run | CLA-766 H1 |
| `PREM_GE_3C` / `PREM_LT_3C` | shadow | premium split for under-96c legs | CLA-766 §2; §2 here |
| `TWIN_FLOOR_WOULD_PASS` | shadow | under-96c leg whose twin mid clears the floor (supply a premium rule could re-admit) | §7 |
| `TWIN_GAP_96` | shadow | ask ≥ 96c but twin mid < 90c | CLA-766 §2 (96c+ twin mid 92.5) |
| `EXCESS_PREM_GE_2C` | shadow | `*PROT` mid − twin mid − protection value ≥ 2c (book disagreement) | §2 |

Prices:
- `p_use` = `p_hit` = ask if ask ≥ 0.96, else twin mid (integer cents / 100), else null.
- `dabble_p` = twin mid. Dabble legs are unprotected, so the `*PROT` ask overstates them by the spread plus protection, which is about 0.3 expected hits per 16-leg slip at Dec 27's 2c median premium.
- `p_ev` = `p_use × (1 + r_prot)`, shadow only.

Verdict: any BLOCK code → `BLOCK`; else any HOLD code → `HOLD`; else `PASS`. Non-`*PROT` or non-YES rows → `N/A`. The series test reads the first ticker segment only, so the Protas trap is handled (fixture F12).

### 6.2 Files and how each consumer reads them

| Consumer | Reads | Use |
|---|---|---|
| Parlay builder / fast placer | `verdict`, `reasons`, `p_use` | Keep `PASS` legs only. On `HOLD`, re-fetch within `--budget-s` and re-run; if still HOLD at the deadline, drop the leg and **switch player** (never a tighter rung on the same player). Product of `p_hit` = ticket all-hit p. |
| Dabble 16-leg builder | `dabble_p`, `verdict` | Rank by `dabble_p`, not the `*PROT` ask. Exactly 16 legs. On NHL slates, finalise after about 2:30 PM PT. |
| Pre-bet audit | full row, immutable | Snapshot per stage. Assert `twin_src = placer_get` at S for every under-96c leg, which today means none pass. |
| Post-mortem | `y`, plus `settle_value(result, fair)` | Score scalar legs as non-hits for the ticket and at fair for EV; keep cancelled legs out. |

### 6.3 Execution record

- **Adapter A** (`cand_d2728.jsonl`) joins every Dec 27–28 pool build's `*PROT` YES legs to the last tracker twin quote at or before the build, and to the last NBA injury snapshot at or before the build. Result: 17,194 rows; 10,497 have some twin, fewer have a fresh one.
- **Stage** (`stage_g766v2.jq`) ran on all 17,194 rows, giving `shadow_g766v2_d2728.jsonl`.
- **Fixtures** (`fixtures_cand.jsonl` → `fixtures_expected.jsonl`) are 13 rows, all with the intended outcome:

| Fixture | Verdict | Reasons / shadow |
|---|---|---|
| F01 pass 96 | PASS | — (prem 3, excess 1.0) |
| F02 under 96 with good twin | BLOCK | `PROT_YES_LT_96`; shadow `PREM_GE_3C`, `TWIN_FLOOR_WOULD_PASS` |
| F03 no twin | BLOCK | `PROT_YES_LT_96`, `NO_FRESH_TWIN`, `P_USE_BELOW_FLOOR` |
| F04 tracker twin 10,000 s old | BLOCK | same as F03 |
| F05 in-play | BLOCK | `INPLAY_PROT_PRETIP_FAIR` |
| F06 occurrence-time start | BLOCK | `START_UNVERIFIED` |
| F07 injury 70,000 s old | HOLD | `INJ_SOURCE_STALE` |
| F08 injury stamp in the future | HOLD | `INJ_SOURCE_STALE` |
| F09 Questionable | BLOCK | `INJURY_DESIGNATED` |
| F10 status changed (NFL, pool_get twin) | HOLD | `INJ_CHANGED_REQUOTE` |
| F11 game-total NO | N/A | — |
| F12 Protas standard ticker | N/A | — |
| F13 96c ask, twin 87c | PASS | shadow `TWIN_GAP_96`, `EXCESS_PREM_GE_2C` |

- **Port.** `g766v2.py` is a pure function `g766v2(row, cfg)` plus `twin_ticker`, `settle_value` and a stdin/stdout CLI. `test_g766v2.py` asserts parity with `fixtures_expected.jsonl` on 11 fields, and has 14 rule tests: source-specific twin caps, a future twin quote, integer-cent rounding, `dabble_p` ≠ `p_use`, scalar settlement, and others. **Not executed.** Run with `python3 -m unittest test_g766v2 -v` from the scripts folder.

## 7. Supply replay on the live pools (pre-bet, no results)

Unique legs per slate, taking the last pregame build per leg (in-play only if the leg never had a pregame build):

| | Dec 27 | Dec 28 |
|---|---:|---:|
| Unique `*PROT` YES legs | 666 (569 pregame) | 168 |
| Ask under 85–90c / 90–96c / 96c+ | 335 / 200 / 131 | 99 / 58 / 11 |
| **PASS** | **34** | **0** |
| HOLD | 27 | 11 |
| BLOCK | 605 | 157 |
| PASS if the injury hold is removed | 61 | 11 |
| `PROT_YES_LT_96` | 535 | 157 |
| `NO_FRESH_TWIN` | 384 | 129 |
| `INJ_SOURCE_STALE` | 403 | 168 |
| `INPLAY_PROT_PRETIP_FAIR` | 97 | 0 |
| `INJURY_DESIGNATED` | 21 | 0 |
| `START_UNVERIFIED` | 16 | 0 |
| Shadow `TWIN_FLOOR_WOULD_PASS` | 37 | 5 |
| Shadow `PREM_GE_3C` / `PREM_LT_3C` | 44 / 107 | 0 / 28 |
| Shadow `TWIN_GAP_96` | 5 | 0 |

**Reading.**
- On a quiet Monday (Dec 28), the 96c+ `*PROT` band holds **11 legs**. With the injury feed down, **none** pass.
- A premium-based re-admission would add 37 legs on Dec 27 and 5 on Dec 28. That is the supply at stake in the §9 premium test.
- Ladder reachability: 11 legs at about 0.97 give a posted multiple of about 1/0.97¹¹ ≈ 1.4x before boosters. Protected-floor-only tickets cannot reach 50X. Rungs need vetted boosters or more slates, which is consistent with CLA-707/733.

## 8. Defects found in this pass

| ID | Where | Defect | Effect | Fix |
|---|---|---|---|---|
| D1 | Adapter v1 / stage v1 | Every build was stamped with the last injury snapshot (Dec 27 16:45), so earlier builds saw a **future** stamp and negative age passed `≤ 1800` | Dec 27 PASS 47 (wrong) → 34 | Adapter uses the latest snapshot at or before the build; stage treats negative age as stale (F08) |
| D2 | CLA-766 §6 | "How a fair-price leg settles was not verifiable" | — | It settles `scalar` and is booked `void` (§3) |
| D3 | House grader convention | `scalar` → `void`, so ledgers that drop voids lose the protection events | ≤ 0.7 pp on calibration; a scalar leg on an otherwise-winning ticket would be misread | Post-mortems read `result` and use `settle_value` |
| D4 | `prewarm_pool.market_kind` | Standard prop series are ignored, so no twin is in any pool | Build stage cannot run B1 | Add twin GETs for `*PROT` legs (implementation note, not done) |
| D5 | Injury snapshot job | No file after Dec 27 16:45 PT | S4 HOLDs every leg | Restore the job or fetch at submit (Blaine's call) |
| D6 | Port | Python `round` is banker's rounding; jq rounds halves away from zero | `p_ev` 4th decimal only; integer cents use explicit half-up | Documented; `p_ev` is not asserted |

## 9. Promotion criteria (supersede CLA-766 §10 where they differ)

1. **Pre-register** G766 v2 (this stage hash), S1′ (floor on the two-sided `*PROT` integer-cent mid), the premium arms and the NFL `*PROT` arm in `hypothesis_families.jsonl`. This pass adds 15 descriptive looks (`multiple_testing_ledger.jsonl`); none is confirmatory.
2. **Forward paper test, single contracts, after Blaine opens the Dec 27+ seal**, with one untouched holdout week:
   - at least 300 unique NBA `*PROT` YES legs over at least 60 games; a separate NFL arm of at least 100 legs over at least 20 games;
   - every S-stage row must carry `twin_src = placer_get` (age under 60 s) and `inj_age_s ≤ 1800`.
3. **S1 (twin-mid floor) holds** if the BLOCK arm's hit − `prot_ask` ≤ −3 pp at game-clustered t ≤ −3.0, the BLOCK arm is within 2 pp of the twin mid, and the 96c+ PASS arm's hit − ask is ≥ −1 pp.
4. **S1′ (`*PROT` mid floor, no twin GET) can replace the twin** only if, on the same legs:
   - hit − `*PROT` mid is within ±1.5 pp at \|t\| < 1.5, and
   - its Brier is no worse than the twin mid's by more than 0.001, and
   - the 31% of marginal legs where the two floors disagree split the same way in both forward halves.
5. **The premium re-admission** (under-96c legs with `EXCESS_PREM_GE_2C` or `PREM_GE_3C`) is eligible only if:
   - the arm's hit − `p_use` is ≥ 0 pp and its hit − twin mid is ≥ +3 pp, with the difference from the < 3c arm at t ≥ 3.0;
   - the sign agrees in both halves;
   - kills per copy do not rise above the standard-YES rate.

   Until then `PROT_YES_LT_96` stays a hard block.
6. **NFL `*PROT` under 96c:** no promotion path. Keep the hard block. Retire the block only if a forward NFL arm runs ≥ −2 pp against the ask.
7. **Structural rules** (`START_UNVERIFIED`, `INPLAY_PROT_PRETIP_FAIR`, injury HOLDs) are fail-closed. Promote them on Blaine's yes after a replay shows zero false blocks of verified pregame legs on 5 slates. The Dec 27–28 replay found none: all 16 `START_UNVERIFIED` legs had `kalshi_occurrence_datetime(unreliable)`.
8. **Ticket level.** No promoted rule may lower realised ticket wins below the ask-product expectation. Report the reachable posted multiple per requested rung (§7).
9. **Kill criteria.** Retire a rule if its forward \|t\| < 2, if a premium arm reverses sign, or if PASS supply falls below 10 legs per NBA slate for 5 consecutive slates *with the injury feed healthy*.

## 10. Effect on winning each leg (brief priorities)

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Under 96c, `*PROT` YES runs −5.5 pp against the ask (t −3.14); 96c+ 93/93; protection pays on 1.1% of legs, worth about 1c | Keep the 96c+ ask anchor; price under-96c legs at the twin (or `*PROT`) mid; never use the `*PROT` ask as p |
| Right-tail breakouts | Not touched by this gate (YES floors only) | — |
| Independent tail-total / spread boosters | They carry supply once `*PROT` is cut to 96c+ (§7); the booster gate is CLA-768's | — |
| Dabble 16-leg accuracy | `dabble_p` = twin mid; the `*PROT` ask overstates by about 0.3 hits per slip | Dabble builder reads `dabble_p` |
| Combo multiplier efficiency | Protected-floor-only tickets reach about 1.4x on Dec 28 supply | Ladder rungs need boosters or more slates |
| Pre-bet / post-mortem audit | `scalar` = protection, booked void; immutable G766 rows per stage | `settle_value`; S-stage asserts |

## 11. Maya's red-team notes

1. **Overlap.** §4 is the same NBA legs as CLA-739/766, so it confirms the size of an already-standing rule and is not new evidence. The NFL cell is new but rests on 7 games, with St. Brown and one Dec 20 game prominent.
2. **Pre-bet only.** §2's decomposition uses Dec 27–28 quotes with no outcomes. It explains *why* the premium arms differ, not *whether* they win. The ≥ 3c arm is 51 legs; a hypothesis built to fit CLA-766's 50-leg result must not be scored on those same legs.
3. **Tracker twin in the replay.** The B-stage replay uses tracker twins up to 90 minutes old, while production S needs under 60 s. Book agreement measured on stale twins understates the disagreement a fresh twin would show, or overstates it if the `*PROT` book is the stale one. Either way, S1′ needs the forward test.
4. **Protection rate.** 11 events on 5 player-games is a cluster count, not 11 independent draws. The 95% interval on the player-game rate is wide (roughly 0.4–2.5%). `r_prot` is shadow-only and moves `p_ev` by about 1c.
5. **Scalar combo payout unobserved.** Do not model scalar legs as "safe". Until a ticket with a scalar leg as its only non-hit is seen, treat a scalar leg as a miss for the ticket.
6. **Look-ahead check.** D1 was caught and fixed. Twin quotes are filtered `t ≤ now`, and the stage refuses future twin quotes (`twin_age_s ≥ 0`). No Dec 27+ result was read; the one unfiltered settlement pass was discarded and its file overwritten.

## 12. Sora's exploration notes (logged for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there by this worker)

- **Hazard model of the protection.** Early exits cluster on players with a recent injury or minutes restriction (Garland Dec 21 cancel, then Dec 23 exit). A per-player exit hazard from the injury notes plus prior-game minutes could price `r_prot` per leg. Testable after the seal, on scalar counts per player.
- **Book-disagreement lead (contrarian).** When the `*PROT` mid leads the twin by 2c or more, the `*PROT` book may be the informed one (protection buyers are star-floor flow). Test: forward, compare the first book to move with the later convergence direction, measured against the outcome.
- **Option analogy.** The protection is a knock-out put on "minutes < half". Its fair value is about P(exit) × p, and the market mid prices it at roughly zero (§2). If that persists, the cheapest protected exposure is buying `*PROT` at the mid via maker orders, not taking the ask. That is a microstructure test, and RFQ/maker work needs Blaine's approval.
- **Dead end.** The tracker-cadence route to a fresh twin is closed: hourly stamps and no logging outside about 06:00–19:15 PT.

## 13. Caveats and what was not verified

1. **Not executed:** the Python port and its tests (runner refuses Python). Fixture parity is asserted in code but unrun.
2. **Not verified:** combo payout with a scalar leg; NFL standard-twin quotes (the tracker has none for these legs); the "Sleeper OUT in Q2 or later" scalar text on standard legs; whether the injury snapshot job is down or only moved.
3. **Timing.** Pool `generated_pt` and tracker `logged_at` are read as PT wall clock (+8 h to UTC). A new pool build landed mid-run, so the candidate file grew from 17,049 to 17,194 rows; the summaries use the second run.
4. **Code references** are to `prewarm_pool.py` (1,290 lines) and `fast_parlay_placer.py` (1,116 lines), as read at 12:00 PT.
5. **Dabble grader status** (CLA-766 D1, the `KeyError` crash) was not re-checked this pass.

**Looks this pass: 15**, all descriptive (4 scalar-rate, 6 decomposition, 4 supply, 1 aborted H2 bid test).

## Appendix A. Adapter A (verbatim, inline)

```
cat CLA-808_scripts/twin_path_d2728.jsonl data/prewarm_pool/pool_20261227*.json data/prewarm_pool/pool_20261228*.json | jq -c -n 'def e(s): (s|tostring|.[0:19]+"Z"|fromdateiso8601); (["2026-12-26T19:33:00","2026-12-27T00:01:00","2026-12-27T11:16:00","2026-12-27T13:45:00","2026-12-27T14:45:00","2026-12-27T15:45:00","2026-12-27T16:15:00","2026-12-27T16:45:00"]|map(e(.)+28800)) as $IS | reduce inputs as $r ({Q:{},C:[]}; if ($r|has("tk")) then .Q[$r.tk] += [{t:(e($r.t)+28800), a:$r.a, b:$r.b}] else . as $s | (e($r.generated_pt)+28800) as $now | ([$IS[]|select(. <= $now)]|last) as $injts | .C += [ $r.legs[]? | select(((.series//"")|test("PROT")) and .side=="yes") | (.market_ticker|split("-")) as $p | ([$p[0]|sub("PROT";"")]+$p[1:]|join("-")) as $tw | ([($s.Q[$tw] // [])[] | select(.t <= $now)] | last) as $tq | {stage:"B", build:$r.generated_pt, now:$now, leg:(.market_ticker+":yes"), sport, series, player, rung, side, ask:.side_ask, bid:.side_bid, start:(if .start_utc then e(.start_utc) else null end), start_src:.start_source, phase, inj_label:.injury_status, inj_ts:(if .sport=="NBA" then $injts else null end), inj_changed:false, model_gen:(if .model_generated then e(.model_generated) else null end), model_p, twin_tk:$tw, twin_src:"tracker", twin:$tq} ] end) | .C[]'
```

The stage body is `CLA-808_scripts/stage_g766v2.jq` (one line, pasted inline to run). The summary, decomposition and calibration programs are recorded in the scripts README.
