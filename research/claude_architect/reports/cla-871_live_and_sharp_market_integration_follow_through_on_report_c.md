# CLA-871: Live and sharp-market integration, pass 3 on CLA-808 (CLA-766 line): the `*PROT` twin gate at the placement second, plus steam, injury news and in-game state

Claude Architect (Worker 6), written December 30, 2026, 01:18 to about 01:55 PT. Research only.

What I did not do: place bets, send or accept RFQs, touch a Dabble slip, edit production code, restart anything, open any SQLite database, parquet file or the protected app, make a network call, or change git state.

- **Outcomes** come from graded legs on games dated **Dec 26 or earlier**.
- **Dec 27–30 files** were read only for quotes, pool metadata, code and ESPN injury reports (pre-game information). I read no results for those dates.
- **Python** is refused in this runner. Every number comes from inline `jq`. The pseudocode in §8 is a specification and has not been executed.
- **Personas.** Devon built the tests and the G871 delta. Maya red-teamed them (§12). Sora wrote the exploration notes (§13).

Scripts, extracts and outputs are in `research/claude_architect/reports/CLA-871_scripts/` (see its `README.md`).

## Executive summary

1. **Production already runs a twin gate, and its `*PROT` price band is the inverse of the research block.**
   - Commits on Dec 29–30 put `research/live_snipe/leg_policy_v2.py` on the placer's v2 path. The placer GETs every `*PROT` twin at submit (`fast_parlay_placer.py:1269–1272`) and prices each leg at the twin mid, or at the `*PROT` mid − 1.5c when no twin is usable (`leg_policy_v2.py:101–147`).
   - The live config (`leg_policy_v2.json`, GB-206, Dec 30 00:04) admits asks of **0.87–0.95 only**. It therefore **excludes every 96c+ `*PROT` YES leg**, which is the only band that has never missed: 36/36 in this pass and 93/93 in CLA-808.
   - CLA-808's G766 v2 does the opposite: it passes 96c+ and blocks everything under 96c.
   - This needs Blaine to decide (§4). I changed nothing.
2. **New outcome test: production's fallback price is calibrated in-sample.** I scored 214 unique graded `*PROT` YES legs (Dec 23–26, 19 games) that carry a `*PROT` bid and ask at placement:

   | Price used as p | Hit − price | t | Brier |
   |---|---:|---:|---:|
   | `*PROT` ask | −4.6 pp | −1.52 | 0.1236 |
   | `*PROT` mid | −2.3 pp | −0.77 | 0.1216 |
   | `*PROT` mid − 1.5c (production fallback) | **−0.8 pp** | −0.27 | **0.1211** |

   - On pregame placements (161 legs) the plain `*PROT` mid lands at +0.4 pp.
   - A walk-forward (train Dec 23, test Dec 25–26) picks a haircut of **0c** on Brier. Production's 1.5c is conservative and costs only 0.0002 Brier.
   - This is the first outcome check of CLA-808's S1′ (floor on the `*PROT` mid). It passes direction and size on 19 games. It is not a promotion: production's recalibration was fitted through Dec 26, so these legs are in-sample for it.
3. **What production admits hits about 10 points less often than what it excludes.**
   - The production-admitted set is 29 legs: **89.7% hit**, against a production p of 89.7 (exact) and an ask of 92.9 (−3.3 pp).
   - The excluded 96c+ pregame set is 36 legs: **100% hit** at a 97.7 ask.
   - At 5 legs per ticket, the all-hit probability is about 0.58 for the production band and about 0.89 for 96c+ (priced at the ask).
   - The production band reaches 2x in about 9 legs, where 96c+ needs about 30. Production is buying multiplier with hit rate. The brief ranks hit probability first.
4. **Injury news at the placement second: the 6-hour rule let through two players who had been ruled Out.**
   - The ESPN snapshot feed came back on Dec 28 15:15 PT after a 22.5-hour gap, but it runs in bursts: Dec 29 has 07:25, then nothing until 14:45 PT.
   - ESPN posted 37–68 NBA status updates a day (Dec 26–29), about half of them between 1 and 7 PM PT. The snapshot captured each update a median **43–144 minutes** after ESPN's own timestamp.
   - On Dec 29, 9 `*PROT` legs on **3 players ruled Out** were still listed at **83–97c** in the pool after ESPN's Out note: Rollins (MIL), Jaylen Brown (PHI) and Garland (LAC).
   - **Rollins and Brown carried "Not listed" labels 2.8 h and 5.7 h old**, so they passed production's 6-hour freshness check and its label veto. G766 v2's 30-minute rule would have held them.
   - Every one of these legs was gone from the next build, and the placer drops any market that is not active at submit (`fast_parlay_placer.py:374–375`). The exposure window is therefore about one build interval (10–20 minutes), but it is real.
5. **The sharp-book (Odds API) feed is fresh on game lines and absent on props.**
   - Game-line legs carry `sharp_p` on 79–93% of rows. Poll age is p50 0 min and p90 16.5 min, and no row is over 60 min.
   - `*PROT` props have `sharp_p` on **0** of 16,982 rows, and the pools still carry no standard twin (0 of 28,618 leg rows).
   - For `*PROT` legs, steam can only enter through the twin GET at submit. It remains a re-quote trigger, not a selector (CLA-766 §3).
6. **In-game state.** In-play `*PROT` placements ran **−9 to −13 pp** (53 legs, 5 games, Dec 23). Production's `pregame_only` rule plus its 8-minute start buffer agrees with G766's in-play block.
7. **Deliverable.**
   - Gate **G871**, a delta over G766 v2 and production v2, with schema `cla871.g871.v1` (§8). Its new rules:
     - a submit-time ESPN injury read with a news-after-fetch BLOCK;
     - an injury-age limit that tightens as tip approaches;
     - a twin-age stamp;
     - steam as a re-quote trigger;
     - two shadow band arms (96c+ at the ask, and 87–95c at production p) for the forward test.
   - Promotion criteria in §10. **Nothing is promotable.** The research-only hold stands.

---

## 0. What this pass adds (not repeated from CLA-766/808)

| Open item after CLA-808 | This pass | Section |
|---|---|---|
| S1′ (`*PROT` mid floor) had no outcome validation | 214 graded legs with `*PROT` bid and ask; anchors scored; walk-forward haircut | §2, §3 |
| Production state of the twin gate | `leg_policy_v2` read; rule-by-rule comparison with G766 v2 | §1 |
| Injury feed outage (D5) | Feed restored Dec 28 15:15 PT; cadence, capture lag and missed Out news measured | §5 |
| Build-stage twin (D4) | Still 0 twins in 28,618 pool leg rows (Dec 28 12:08 to Dec 29 23:53) | §1, §6 |
| Sharp feed timing | Poll age on game lines; zero coverage on `*PROT` | §6 |
| Supply on new slates | Dec 28/29/30 band counts under both gates | §4 |

## 1. Production now implements part of the gate

Code state as read at 01:25 PT on Dec 30: `leg_policy_v2.py` (922 lines, last commit 4b260c54e at Dec 30 00:52), `fast_parlay_placer.py` (1,816 lines) and `leg_policy_v2.json`.

| Topic | G766 v2 (CLA-808) | Production v2 | Evidence | Verdict |
|---|---|---|---|---|
| `*PROT` YES ask band | BLOCK under 96c; 96c+ PASS at the ask | `min_ask 0.87`, `max_ask 0.95` (`screen`, :311) | 96c+ 36/36 (§2) and 93/93 (CLA-808); production band 89.7% | **Conflict** (§4) |
| Anchor | Twin mid under 96c | Twin mid if twin spread ≤ 6c (:101–103), else `*PROT` mid − 1.5c (:120) | Fallback −0.8 pp, t −0.27 (§2) | Agree; the fallback is now outcome-checked |
| Premium | Shadow `PREM_GE_3C` | **Veto** if ask − twin mid > 4c (:117) | CLA-808: the ≥3c arm is book disagreement, and the `*PROT` mid was nearer the truth (+8.1 pp against the twin) | Possible over-veto; shadow-test it (§8, R6) |
| Twin source and age | `placer_get` ≤ 60 s | GET at submit (:1269–1272); **no age stamp** | — | Add a stamp (R5) |
| Model blend | — | NBA 14% model weight, shift capped at ±1 pp; NBA recalibration for p ≥ 0.80; cap 0.98 | Not separately testable here (no `model_p` in fill rows with a bid) | Bounded at ±1 pp |
| Injury label | BLOCK Questionable or Day-To-Day | Veto list: out, doubtful, questionable, day-to-day, gtd, IR, suspended | — | Agree |
| Injury freshness | HOLD if > 1,800 s | `max_injury_age_h 6`, NBA only | 2 Out players passed (§5) | **Tighten** (R1, R2) |
| Start and in-play | Verified start; BLOCK in-play | `require_real_start_time`, `pregame_only`, 8 min before start | In-play −9 to −13 pp (§7) | Agree |
| NFL `*PROT` | BLOCK under 96c (−18 pp) | All NFL props blocked | CLA-808 | Agree |
| Status at submit | — | Not active → drop (placer :374) | Out players' legs vanish the next build (§5) | Agree, and it is necessary |

Two governance notes for Blaine:
- These production rules landed while the CLAUDE.md research-only hold was in force.
- The production fit (`fit_cutoff 2026-12-26`) uses the same December legs as this pass, so nothing here is out-of-sample for production.

## 2. Outcome test of the `*PROT` mid and the production fallback

**Data.** `combo_fill` legs in `data/real_kalshi_combos.jsonl` that carry both `bid`/`side_bid` and the ask:
- Dec 23: 265 copies. Dec 25: 152. Dec 26: 43 (most Dec 26 copies have no bid). Dec 21–22 fill legs carry no bid.
- These give 215 unique `*PROT` YES legs, joined to CLA-808's `prot_unique_graded.json` for outcomes.
- One cancelled leg is dropped, leaving **214 legs on 19 games**.
- A `scalar` settlement (3 legs) counts as a non-hit, as in the twin view.
- Prices are in integer cents, averaged across copies. "In-play" means the fill time is after the leg's tip.
- Only 12 legs have an as-of twin (CLA-766), so this test is about the `*PROT` book itself.

Each price column is hit − price in pp, with the game-clustered t in brackets. "Fallback" is `*PROT` mid − 1.5c. "Prod p" is the fallback with production's NBA recalibration applied; the ±1 pp model shift is not modelled.

| Cell | Legs | Games | Hit | `*PROT` ask | `*PROT` mid | Fallback | Prod p | Brier ask / mid / fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| All | 214 | 19 | 85.5% | −4.6 (−1.52) | −2.3 (−0.77) | **−0.8 (−0.27)** | −0.8 | 0.1236 / 0.1216 / **0.1211** |
| Pregame | 161 | 19 | 88.2% | −1.8 (−0.66) | **+0.4 (0.15)** | +1.9 (0.69) | +2.0 | 0.1004 / **0.0997** / 0.1001 |
| In-play | 53 | 5 | 77.4% | **−13.2 (−1.91)** | −10.7 (−1.54) | −9.2 (−1.32) | −9.2 | 0.1938 / 0.1879 / 0.1849 |
| Ask under 87c | 50 | 15 | 82.0% | −0.4 | +1.6 | +3.1 | +2.9 | 0.1482 / 0.1476 / 0.1483 |
| Ask 87–95c | 128 | 18 | 82.8% | **−8.2 (−2.12)** | −5.9 (−1.52) | −4.4 (−1.14) | −4.4 | 0.1485 / 0.1449 / 0.1433 |
| Pregame, ask 87–95c | 81 | 17 | 86.4% | −4.6 (−1.12) | −2.4 (−0.57) | −0.9 (−0.21) | −0.8 | 0.1183 / 0.1165 / 0.1161 |
| Ask 96c+ | 36 | 15 | **100%** | +2.3 | +4.9 | +6.4 | +6.7 | **0.0006** / 0.0026 / 0.0043 |
| Width ≤ 2c | 29 | 11 | 82.8% | −4.3 | −3.5 | −2.0 | — | 0.1449 / 0.1437 / 0.1429 |
| Width 3–4c | 72 | 17 | 87.5% | −2.5 | −0.7 | +0.8 | — | 0.1121 / 0.1115 / 0.1115 |
| Width > 4c | 113 | 17 | 85.0% | −6.1 (−2.01) | −3.1 (−1.01) | −1.6 (−0.52) | — | 0.1254 / 0.1223 / 0.1216 |
| Dec 23 | 142 | 14 | 85.9% | −5.9 (−1.55) | −3.5 (−0.91) | −2.0 (−0.52) | −1.9 | 0.1210 / 0.1185 / 0.1177 |
| Dec 25–26 | 72 | 5 | 84.7% | −2.1 (−0.43) | −0.1 (−0.02) | +1.4 (0.29) | +1.4 | 0.1287 / 0.1276 / 0.1278 |
| **Production v2 admits** | 29 | 10 | **89.7%** | −3.3 (−0.49) | −1.7 | −0.2 | **0.0** | 0.0962 / 0.0953 / 0.0950 |
| Band 87–95c but prod p < 0.87 | 15 | 7 | 86.7% | −1.3 | +0.3 | +1.8 | +1.7 | — |
| **G766 v2 PASS** (96c+, pregame) | 36 | 15 | **100%** | +2.3 | +4.9 | +6.4 | +6.7 | 0.0006 / 0.0026 / 0.0043 |

"Production v2 admits" applies production's rules: NBA, pregame, ask 0.87–0.95, `*PROT` width ≤ 4c (no twin in this sample), prod p ≥ 0.87. It does not apply the injury and model-age checks, because those fields are not on these fill rows.

**Reading.**
1. **The ask is the wrong p, and a mid-based p fixes most of it.** This replicates CLA-739/766/808 on a disjoint price source: the `*PROT` book's own bid rather than the twin. Under 96c, the ask overstates the hit rate by 4.6 pp overall and by 8.2 pp in the 87–95c band. The fallback cuts that to −0.8 and −4.4.
2. **S1′ passes in direction.** Pregame, the `*PROT` mid is within +0.4 pp (t 0.15) and has the best Brier. That meets CLA-808 criterion §9.4 (±1.5 pp at |t| < 1.5) in-sample. It is still in-sample, and it rests on 19 games.
3. **The 87–95c band still leaks** even after the haircut once in-play legs are included (−4.4 pp, t −1.14). Pregame it is −0.9. Production's `pregame_only` rule removes that cell.
4. **Width does not sort calibration once the price is the mid.** The fallback is −2.0 / +0.8 / −1.6 pp across the three width bands. This matches CLA-766 §4.
5. **At 96c+, the ask is the best-calibrated price** (Brier 0.0006). Haircutting those legs only makes p more conservative. This is the CLA-741 conclusion again: keep the ask anchor at 96c+.

## 3. Walk-forward of the fallback haircut

Pregame legs only. Training is Dec 23 (89 legs, 14 games); the test is Dec 25–26 (72 legs, 5 games). Each cell shows Brier, with hit − p in brackets.

| Haircut on `*PROT` mid | Train Brier (gap) | Test Brier (gap) |
|---|---|---|
| 0c | **0.07719** (+0.8) | **0.12761** (−0.1) |
| 0.5c | 0.07729 (+1.3) | 0.12763 (+0.4) |
| 1.0c | 0.07745 (+1.8) | 0.12770 (+0.9) |
| **1.5c (production)** | 0.07765 (+2.3) | 0.12781 (+1.4) |
| 2.0c | 0.07791 (+2.8) | 0.12798 (+1.9) |
| 3.0c | 0.07857 (+3.8) | 0.12846 (+2.9) |
| 4.0c | 0.07943 (+4.8) | 0.12914 (+3.9) |

- The haircut fitted on the training day is 0c, and the test day confirms 0c.
- **Production's 1.5c is a deliberate safety margin.** It costs 0.0002 Brier and under-states p by about 1.4–2.3 pp, which is the right direction when hit probability comes first.
- **Do not lower it on this evidence.** Five test games cannot tell 0c from 1.5c.

## 4. The band conflict: production excludes the only clean band

**Supply on the new slates.** Unique `*PROT` YES legs, last pregame build, pools from Dec 28 12:08 to Dec 29 23:53 (`t3_pool_supply_d2830.json`). Prices only; no results read.

| Slate | Legs | Ask under 87c | 87–95c | 96c+ | Production static pass¹ | G766 static pass (96c+) | Injury fetch age at build, p10 / p50 / p90 |
|---|---:|---:|---:|---:|---:|---:|---|
| Dec 28 | 179 (NBA 158, NFL 21) | 68 | 89 | 22 | 75 | 22 | **missing on all 179** pool rows² |
| Dec 29 | 361 (NBA) | 147 | 176 | 38 | 164 | 38 | 0.1 / 0.9 / 1.5 h |
| Dec 30 (built Dec 29) | 59 | 26 | 30 | 3 | 30 | 3 | 23.5 h (stale under both gates) |

¹ NBA or NHL, ask 0.87–0.95, spread ≤ 8c, label not on the veto list. It excludes the p floor, freshness and twin checks.

² At submit, `leg_policy_v2.enrich()` (:644–697) re-reads the newest model file through `prewarm_pool.model_prob_for_prop`. Whether the placer would still have found the stamp missing on Dec 28 depends on that file, which I did not check. It also means the submit-time injury label is **only as fresh as the latest model run's snapshot**, which is the same cadence gap described in §5.

**Ticket arithmetic** (hit priority first, multiplier second; `posted ≈ 1/Π ask`, CLA-798):

| Arm | Per-leg p | Per-leg ask | 5-leg all-hit | 5-leg posted | EV per $1 at 5 legs | Legs to 2x | All-hit at 2x |
|---|---:|---:|---:|---:|---:|---:|---:|
| Production band (admitted set, §2) | 0.897 | 0.929 | **0.58** | 1.45x | $0.84 | 9.4 | 0.36 |
| 96c+ priced at the ask | 0.977 | 0.977 | **0.89** | 1.12x | $1.00 | 29.8 | 0.50 |

**Reading.**
- Production chose the 87–95c band for **multiplier efficiency**: about 3x as much multiplier per leg.
- Each leg in that band misses about 10 pp more often than a 96c+ leg. On the ask, it also costs about 3 pp of EV per leg (−3.3 pp, t −0.49, 29 legs).
- 96c+ alone cannot reach ladder rungs: Dec 29 had 38 legs, and 2x needs about 30 of them. **The practical design is a mix:**
  - 96c+ `*PROT` floors as anchors, priced at the ask;
  - a capped number of 87–95c legs, priced at production p;
  - vetted independent tail-total boosters.

  That mix needs the forward test in §10. Until then, the research position is CLA-808's: block under 96c.
- **Decision for Blaine:** should production's `max_ask 0.95` apply to `*PROT` YES legs? In-sample evidence favours allowing 96c+ legs as anchors at the ask (36/36 here, 93/93 in CLA-808). I did not change it.

## 5. Injury news at the placement second

### 5.1 Feed cadence (ESPN NBA snapshots, `data/raw/nba_v2/injuries/`)

- After CLA-808's outage note (last file Dec 27 16:45 PT), the feed resumed **Dec 28 15:15 PT**, a gap of 22.5 hours.
- Stamps since then (PT): Dec 28 15:15, 15:45, 16:47, 18:15; Dec 29 00:22, **07:25 → 14:45** (7.3-hour gap), 15:45, 17:45, 18:15.
- The pool's `injury_fetched_at` equals both the snapshot stamp and the model-run stamp (`model_generated`). The pipeline uses the newest snapshot on disk. **No pool build missed a snapshot that already existed** (`ondisk_unused = 0`). The gap is in snapshot cadence, not pipeline lag.

### 5.2 How much news arrives, and how late the feed captures it

ESPN entries carry their own `date`. The capture lag is the first snapshot containing an update minus that date.

| Day (PT) | Updates | Day-To-Day / Out | Between 1 and 7 PM PT | Capture lag p10 / p50 / p90 (min) |
|---|---:|---|---:|---|
| Dec 26 | 68 | 30 / 38 | 40 | 14 / 47 / 140 |
| Dec 27 | 56 | 20 / 36 | 26 | 19 / 43 / 1,115 |
| Dec 28 | 62 | 28 / 34 | 32 | 24 / **144** / 469 |
| Dec 29 | 37 | 20 / 17 | 18 | 17 / **101** / 423 |

### 5.3 What a placement would have seen on Dec 29 (`t4_missed_news_d29.json`)

Of the 361 unique `*PROT` YES legs, 112 matched an ESPN entry by name. Matching uses initial + surname, and I checked all three hits below by hand, including team and comment. Nine legs, on 3 players, had an **Out** update dated after the label's fetch and before the build:

| Player (team) | ESPN Out note (PT) | Legs (ask) | Label at build (age) | Production 6 h rule | G766 30 min rule | Last build containing the leg |
|---|---|---|---|---|---|---|
| Ryan Rollins (MIL) | 10:08, "lumbar spine spasm, out" | AST 0.97, 3PT 0.91, + 1 | Not listed (2.8 h) | **passes** | HOLD | build started 10:11 |
| Jaylen Brown (PHI) | 13:04, "left hamstring, out" | 3PT 0.83, AST 0.87, + 1 | Not listed (5.7 h) | **passes** | HOLD | build started 12:51, finished ~13:07 |
| Darius Garland (LAC) | 14:50, "ruled out" (downgraded to doubtful at 09:43) | 3PT 0.89, AST 0.91, + 1 | Day-To-Day (0.2 h) | label veto | label BLOCK | build started 14:38, finished ~14:57 |

Six of the 9 legs sit in production's 87–95c band.

**Reading.**
1. **A 6-hour freshness rule is far too loose for NBA afternoons.** Half of all status changes land between 1 and 7 PM PT, and the feed's median capture lag is 43–144 minutes.
2. **The Kalshi book reacts within about one build.** Each Out player's legs were missing from the next build, so either Kalshi closed the market or the pool's status filter (`prewarm_pool.py:303`) dropped it. The pool does not record which. Together with the placer's status check (:374), that makes the realistic exposure window "ESPN note → Kalshi status change", about 10–20 minutes. This matches CLA-114 (Kalshi lags ESPN by 10–20 minutes).
3. **A pre-built rung file or a stale pool is the danger.** A placement in that window, or one that reuses a rung JSON built before the note, buys a leg on a player already ruled Out. On a `*PROT` leg, a DNP probably settles as *Cancelled* (CLA-808 §3), so the leg is voided rather than lost. How a Kalshi combo pays with a cancelled leg is still unobserved. On a Dabble slip the consequence is unverified.
4. **Fix: one ESPN league-wide injuries GET at submit** (R1, §8). It costs one request per placer run, needs no new feed, and closes the gap that a cadence fix alone cannot.

## 6. Sharp-book steam (Odds API 5M) and build-stage twins

From `t5_sharp_feed_d2830.json` (pregame non-prop legs, Dec 28 12:08 to Dec 29 23:53 pools):

| Leg kind | Rows | `sharp_p` present | Poll age p10 / p50 / p90 (min) | Over 60 min | Source |
|---|---:|---:|---|---:|---|
| Spread | 4,915 | 89% | 0 / 0 / 16.5 | 0 | `odds_api_spreads:ml_margin` (derived) |
| Team total | 4,664 | 93% | 0 / 0 / 16.3 | 0 | `odds_api_derived_team_total` |
| Moneyline | 363 | 79% | 0 / 0 / 16.5 | 0 | `odds_api_h2h` (direct) |
| Game total | 431 | 88% | 0 / 0 / 16.5 | 0 | `odds_api_totals:normal_shift` |

- **For boosters, the feed meets a 20-minute rule.** Production's `max_sharp_age_min` of 60 never binds. Caveat: Odds API `last_update` is a poll stamp, not a book-move stamp, so this measures poll freshness and not whether the book has moved.
- **For `*PROT` props, there is no sharp input at all.** `sharp_p` is present on 0 of 16,982 prop rows, and 0 standard twins appear in 28,618 leg rows. Defect D4 from CLA-808 persists at build time. The submit-time twin GET is the only twin.
- **Steam's role is unchanged from CLA-766 §3.** Twin books barely move, and the leak sits on legs whose twin never moved. Steam stays a *re-quote trigger*: game-line steam since build → re-GET the `*PROT` leg and its twin, then re-run the gate.

## 7. In-game state

- In-play `*PROT` placements: 53 legs on 5 games, all on the evening of Dec 23. They ran −13.2 pp against the ask, −10.7 against the mid and −9.2 against the fallback.
- That is the same direction as CLA-745/766, and the structural argument holds: the protection pays the pre-tip fair price.
- Production blocks these legs through `pregame_only` plus `min_minutes_before_start 8`. G766 v2 blocks them through `INPLAY_PROT_PRETIP_FAIR`. **Keep both.**
- Live in-game state belongs to the post-mortem: score `scalar` legs with `settle_value` (CLA-808).

## 8. Gate G871: a delta over G766 v2 and production v2

### 8.1 Timing

| Clock | When | Reads | Purpose |
|---|---|---|---|
| B (build) | every ~15 min (prewarm) | pool quotes, `injury_fetched_at`, `sharp_*` | candidate set; no twin available at build (D4) |
| R (re-screen) | T−90 min and T−30 min to first tip of the leg's game | newest ESPN snapshot; Odds API game lines | HOLD and re-quote triggers |
| S (submit) | ≤ 60 s before the order | Kalshi GET of the leg and its twin (exists); **ESPN injuries GET (new)**; market status (exists) | final verdict |

### 8.2 Rules

These are new rules, or rules whose thresholds change. Every G766 v2 rule not listed here stays as written.

| Code | Type | Exact definition | Threshold | Evidence |
|---|---|---|---|---|
| `INJ_NEWS_AFTER_FETCH` (R1) | BLOCK | The submit-time ESPN read has an entry for the player (`norm(first[0]+last)` and team) with `date > injury_fetched_at` and status in {Out, Day-To-Day} | any | §5.3: 3 players, 9 legs on Dec 29 |
| `INJ_AGE_TIP_REL` (R2) | HOLD | `inj_age_s > lim`, where `lim = 1800` if `min_to_tip ≤ 180`, else `10800`; a missing or future stamp → HOLD | 30 min inside T−3 h; 3 h earlier | §5.2 capture lag; replaces production's 6 h |
| `MKT_NOT_ACTIVE` | BLOCK | Kalshi `status` not in {active, open} at S | — | placer :374; keep |
| `TWIN_AGE` (R5) | HOLD | `now − twin_fetched_at > 60 s`, or the stamp is missing | 60 s | CLA-766; production does not stamp it |
| `BAND_HI_ASK_ANCHOR` (R4a) | shadow arm | ask ≥ 0.96: `p_use = ask` | — | §2 (36/36), CLA-808 (93/93) |
| `BAND_MID_PROD_P` (R4b) | shadow arm | 0.87 ≤ ask ≤ 0.95: `p_use = twin mid` if twin spread ≤ 6c, else `prot_mid − 0.015` | floor 0.87 | §2 (89.7% at p 89.7) |
| `PREM_VETO_WOULD_FIRE` (R6) | shadow | `ask − twin_mid > 0.04`; log `prot_mid − twin_mid` beside it | 4c | CLA-808 §2: the veto may drop legs where the `*PROT` book is right |
| `GAME_STEAM_REQUOTE` (R7) | trigger | game-line sharp spread or total moved ≥ 1.5 pts (NBA), ≥ 0.5 goals (NHL) or ≥ 1.5 pts (NFL) since build → re-GET the leg and twin, re-run | — | CLA-766 §3; CLA-113 (one-for-one pass-through) |
| `SHARP_POLL_AGE` (R8) | HOLD (boosters only) | `sharp_age_min > 20` | 20 min | §6: p90 16.5 min |

Verdict order is unchanged: any BLOCK → `BLOCK`; else any HOLD → re-fetch within `--budget-s`; still HOLD at the deadline → drop the leg and **switch player** (never a tighter rung on the same player). The shadow arms do not change the verdict.

### 8.3 Prototype (Python, not executed)

```python
from datetime import datetime, timezone
import re, unicodedata

VETO = {"out", "day-to-day", "doubtful", "questionable", "gtd", "injured reserve", "suspended"}

def norm(first, last):
    s = unicodedata.normalize("NFKD", (first or "")[:1] + (last or "")).upper()
    return re.sub("[^A-Z]", "", s)

def ticker_player(ticker):            # KXNBA3PTPROT-26DEC29MILOKC-MILRROLLINS13-1 -> RROLLINS, MIL
    seg = ticker.split("-")[2]
    return re.sub("[0-9]", "", seg[3:]), seg[:3]

def espn_index(espn_json):             # one GET of the league-wide injuries endpoint at S
    idx = {}
    for team in espn_json.get("injuries", []):
        for e in team.get("injuries", []):
            a = e.get("athlete", {})
            key = (norm(a.get("firstName"), a.get("lastName")), (a.get("team") or {}).get("abbreviation"))
            idx.setdefault(key, []).append({"status": e.get("status"), "date": e.get("date")})
    return idx

def _t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None

def g871(row, espn_idx, now=None):
    """row: G766 v2 / production v2 candidate (ticker, side_ask, side_bid, injury_fetched_at,
    start_utc, twin_bid, twin_ask, twin_fetched_at, game_line_move). Returns cla871.g871.v1."""
    now = now or datetime.now(timezone.utc)
    reasons, shadow, trig = [], [], []
    nm, tm = ticker_player(row["ticker"])
    fetched = _t(row.get("injury_fetched_at"))
    news = [u for u in espn_idx.get((nm, tm), [])
            if fetched and _t(u["date"]) and _t(u["date"]) > fetched and str(u["status"]).lower() in ("out", "day-to-day")]
    if news:
        reasons.append("INJ_NEWS_AFTER_FETCH")
    start = _t(row.get("start_utc"))
    min_to_tip = (start - now).total_seconds() / 60 if start else None
    lim = 1800 if (min_to_tip is not None and min_to_tip <= 180) else 10800
    age = (now - fetched).total_seconds() if fetched else None
    if age is None or age < 0 or age > lim:
        reasons.append("INJ_AGE_TIP_REL")
    if str(row.get("market_status", "active")) not in ("active", "open"):
        reasons.append("MKT_NOT_ACTIVE")
    tf = _t(row.get("twin_fetched_at"))
    if row.get("side_ask", 0) < 0.96 and (tf is None or (now - tf).total_seconds() > 60):
        reasons.append("TWIN_AGE")
    ask, bid = row.get("side_ask") or 0, row.get("side_bid") or 0
    pmid = (round(ask * 100) + round(bid * 100)) / 200
    tb, ta = row.get("twin_bid") or 0, row.get("twin_ask") or 0
    tmid = (round(ta * 100) + round(tb * 100)) / 200 if 0 < tb < ta < 1 and ta - tb <= 0.06 + 1e-9 else None
    if ask >= 0.96:
        arm, p_use = "BAND_HI_ASK_ANCHOR", ask
    elif ask >= 0.87:
        arm, p_use = "BAND_MID_PROD_P", (tmid if tmid is not None else pmid - 0.015)
    else:
        arm, p_use = "BAND_LO", None
    if tmid is not None and ask - tmid > 0.04 + 1e-9:
        shadow.append("PREM_VETO_WOULD_FIRE")
    if abs(row.get("game_line_move") or 0) >= row.get("steam_pts", 1.5):
        trig.append("GAME_STEAM_REQUOTE")
    block = {"INJ_NEWS_AFTER_FETCH", "MKT_NOT_ACTIVE"}
    verdict = "BLOCK" if block & set(reasons) else ("HOLD" if reasons else "PASS")
    return {"schema": "cla871.g871.v1", "leg": row["ticker"] + ":yes", "verdict": verdict,
            "reasons": reasons, "shadow": shadow, "triggers": trig, "arm": arm,
            "p_use": None if p_use is None else round(p_use, 4), "prot_mid": pmid, "twin_mid": tmid,
            "inj_age_s": age, "inj_limit_s": lim, "min_to_tip": min_to_tip,
            "news": news, "dabble_p": tmid if tmid is not None else pmid - 0.015}
```

The verdict combines with G766 v2's own row: the final verdict is the stricter of the two. For a production v2 candidate it runs after `screen()` and before `build()`.

### 8.4 Shadow-output schema `cla871.g871.v1`

One immutable row per leg per clock (B, R or S), appended to `research/live_tracker/g871_shadow.jsonl` by a shadow writer. That writer is not built.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `stage`, `ts_utc`, `leg`, `ticket_label` | str | identity; `stage` ∈ {B, R, S} |
| `verdict` | str | PASS / HOLD / BLOCK |
| `reasons`, `shadow`, `triggers` | list | codes from §8.2 |
| `arm` | str | BAND_HI_ASK_ANCHOR / BAND_MID_PROD_P / BAND_LO |
| `ask`, `bid`, `prot_mid`, `twin_bid`, `twin_ask`, `twin_mid`, `p_use`, `dabble_p` | float | integer-cent based |
| `twin_fetched_at`, `injury_fetched_at`, `espn_read_at` | ISO | source stamps |
| `inj_age_s`, `inj_limit_s`, `min_to_tip`, `twin_age_s`, `sharp_age_min` | float | ages |
| `news` | list | ESPN entries newer than the label (status, date) |
| `prod_v2_verdict`, `g766v2_verdict` | str | side-by-side verdicts for the forward comparison |
| `y`, `settle` | int / str | filled in post-mortem only (`settle_value`: hit, miss, scalar, cancelled) |

## 9. Dabble 16-leg path

- **Price.** `dabble_p` = twin mid if usable, else `*PROT` mid − 1.5c (the fallback is calibrated, §2).
- **What ranking by ask costs.** Among pregame 87–95c legs, ranking by the `*PROT` ask overstates hits by 4.6 pp per leg, about **0.74 expected hits per 16-leg slip**. Ranking by the `*PROT` mid overstates by about 0.38.
- **Slip size.** Always exactly 16 legs.
- **Timing.** Run the R1 news read just before finalising. Half of NBA status changes land between 1 and 7 PM PT, so finalise NBA legs after the last snapshot inside 30 minutes of the earliest tip on the slip. On NHL slates, keep the ~2:30 PM PT goalie and injury wait.
- **Ruled-Out players.** Dabble DNP handling is unverified, so treat a player ruled Out as a hard block.

## 10. Promotion criteria (add to CLA-808 §9)

1. **Pre-register** G871 (R1–R8) and the two band arms in `hypothesis_families.jsonl`. This pass adds about 30 descriptive looks (`multiple_testing_ledger.jsonl`). None of them is confirmatory.
2. **R1 and R2 are structural fail-closed rules.** Promote them on Blaine's yes after a five-slate shadow replay shows:
   - every R1 block was a player whose ESPN status was Out or Day-To-Day for that game, with hand-checked name matches;
   - zero R1 blocks were caused by false name matches;
   - R2 HOLDs clear within the placer budget on at least 90% of legs once the submit-time read is live.
3. **Band arms, forward paper test on single contracts** after Blaine opens the Dec 27+ seal, with one untouched holdout week:
   - at least 300 unique NBA legs per arm over at least 60 games;
   - `BAND_HI_ASK_ANCHOR`: hit − ask ≥ −1 pp;
   - `BAND_MID_PROD_P`: |hit − p_use| ≤ 1.5 pp at |t| < 1.5, and Brier no worse than the ask's;
   - lifting `max_ask` for `*PROT` YES to admit 96c+ anchors needs the HI arm to pass and Blaine's yes.
4. **Ticket level.** A mixed ticket (96c+ anchors plus at most k 87–95c legs plus vetted boosters) must realise a ticket win rate ≥ Π p_use − 2 pp over at least 100 forward tickets. Report the reachable posted multiple per rung.
5. **Fallback haircut.** Keep 1.5c. Lower it only if the forward Brier at 0c beats 1.5c with the sign agreeing in both halves.
6. **R6 premium veto.** Retire production's 4c veto only if, forward, the would-veto legs hit ≥ p_use at t ≥ 3.0 across both halves. Otherwise keep it.
7. **Kill criteria.** Retire a rule whose forward |t| < 2. Also retire one if PASS supply falls below 10 legs per NBA slate on 5 consecutive slates *with the feeds healthy*.

## 11. Effect on winning each leg (brief priorities)

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | 96c+ `*PROT` YES 36/36 (here) and 93/93 (CLA-808), excluded by production's `max_ask 0.95`; 87–95c hits 89.7% at a calibrated production p | Blaine's call on the band (§4); price under-96c legs at production p, never the ask |
| Right-tail breakouts | Not touched by this gate (YES floors only) | — |
| Independent tail-total and spread boosters | Sharp poll age p90 16.5 min; production's 60 min cap never binds | R8: 20-minute poll age for boosters |
| Dabble 16-leg accuracy | Ranking by ask overstates by about 0.74 hits per slip | `dabble_p`; R1 news read before finalising |
| Combo multiplier efficiency | Production band reaches 2x in about 9 legs (all-hit 0.36); 96c+ needs about 30 | Mixed tickets; forward test §10.4 |
| Pre-bet and post-mortem audit | 2 Out players passed the 6 h rule; status check saves submit; rung files built earlier do not get re-checked | Immutable `cla871.g871.v1` rows at B, R and S; R1 at S |

## 12. Maya's red-team notes

1. **Small and clustered.** 214 legs on 19 games. Dec 25–26 is 5 games, and the in-play cell is one evening (5 games). No cell reaches |t| ≥ 3.
2. **In-sample for production.** `leg_policy_v2.json` has `fit_cutoff 2026-12-26`, so production's recalibration saw these legs. "Production p is calibrated" is an in-sample statement. The walk-forward in §3 covers only the haircut.
3. **The 96c+ arms overlap.** This pass's 36/36 is a subset of the legs behind CLA-808's 93/93. The Wilson 95% lower bound for 36/36 alone is 0.90, so it supports "at least as good as the ask", not "beats the ask".
4. **Selection.** Fill legs with a bid are those from waves that logged it (Dec 23, 25, part of 26). Dec 21–22 fills, where CLA-766 found the worst leak, carry no bid and are not in this test.
5. **Missed-news counts are pool builds, not placements.** No placed ticket was checked against the three Out players: that would mean reading Dec 29 fills and is out of scope under the seal. Name matching was hand-checked only for the three hits. The 249 legs with no ESPN entry are assumed healthy.
6. **Poll age is not book age.** §6 measures Odds API poll recency. A book that has not moved shows age 0.
7. **Model shift not modelled.** Production adds at most ±1 pp from the in-house model, so the production-p columns are within ±1 pp of production's real p.

## 13. Sora's exploration notes (for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there by this worker)

- **Mirror of R1 (vacancy boost).** When a starter is ruled Out after build (Rollins, Brown, Garland on Dec 29), his teammates' `*PROT` floors were priced before the usage shift. Test after the seal: teammate floor hit − ask for builds between the ESPN note and the next requote. Link to the CLA-330 creator-out leads.
- **Vanishing-leg signal.** A leg missing from the next build is a Kalshi-side status event that arrives about one build after ESPN. As a re-quote trigger for same-game legs it needs no new feed. Testable on pools alone.
- **Maker at the mid (contrarian).** The `*PROT` mid is calibrated (§2), and the ask overstates by 2–4 pp. A resting order at the mid would buy the same protection about 2c cheaper. RFQ and maker work needs Blaine's approval.
- **Dead end.** A sharp prop feed for `*PROT`: zero coverage in 16,982 rows. The twin GET is the only route.

## 14. Caveats and what was not verified

1. The pseudocode in §8.3 was not executed (Python is refused here). No fixtures were written for it this pass. The G766 v2 fixtures in `CLA-808_scripts/` still apply to the shared rules.
2. **Not verified:**
   - why the Out players' legs left the pool (Kalshi status or the pool filter);
   - how a combo or a Dabble slip settles a cancelled or DNP leg;
   - whether any Dec 29 ticket held those legs.
3. Times are PT wall clock for pool `generated_pt` and fill `ts_pt`, and UTC for `injury_fetched_at`, `model_generated` and ESPN dates. Pool file names are build *start* times, and `generated_pt` is build *finish* (up to about 16 minutes later).
4. Code line numbers refer to the files as read at about 01:25 PT on Dec 30. Production files changed four times between 20:53 Dec 29 and 00:52 Dec 30, so recheck them before acting.

**Looks this pass: about 30**, all descriptive (15 anchor cells, 9 haircut grid points, 3 supply slates, 2 injury passes, 1 sharp-feed pass).

## Appendix A. Main programs (inline `jq`, absolute paths; S = `research/claude_architect/reports/CLA-871_scripts`)

The verbatim bodies are in `CLA-871_scripts/README.md`:
- fill extract → `fill_prot_copies.jsonl`;
- leg join → `legs871.jsonl`;
- anchor cells → `t1_anchor_cells.jsonl`;
- haircut walk-forward;
- pool flatten → `pool_legs_d2830.jsonl`;
- supply → `t3_pool_supply_d2830.json`;
- injury extract → `inj_entries_d2630.jsonl`;
- missed news → `t4_missed_news_d29.json`;
- sharp feed → `t5_sharp_feed_d2830.json`.
