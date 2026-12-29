# CLA-673: Live and sharp-market integration — follow-through on CLA-648 ("Current gaps")

Claude Architect, Worker 7. Written Dec 28, 2026, 06:53–07:40 AM PT. This is research, specification and prototype work only. I placed no bets and sent no RFQs. I opened no SQLite database, edited no production code, restarted no daemons and made no commit.

**Holdout:** no result for any game on or after Dec 27, 2026 was opened. Dec 27–28 prewarm pools were read for **quotes and clocks only**.

Personas: **Devon** ran the tests and wrote the gate deltas. **Maya** red-teamed them (§9). **Sora** wrote the exploration notes (§11).

---

## 0. Bottom line

CLA-648 tested the four "Current gaps" (G1 no after-fee edge, G2 calibrate 90%+ legs, G3 RFQ markup, G4 conditional NBA NO wins) against timing, steam and live state. It found no edge and specified a gate (`cla648.gap_live.v1`). It left six things open:

- an unexecuted prototype;
- a phase rule that trusts the pool clock;
- a "no `*PROT` anchor passes" verdict from one overnight pool;
- an NHL late in-game lead counted per side;
- a forward test (S648-2) sized at 40 games;
- Sora's reach-hazard idea.

This follow-through closes or corrects each one. **Nothing is promoted, and no live rule loosens.** Two rules tighten, and one CLA-648 recommendation is corrected.

1. **CLA-648's L1 phase rule leaks in-game legs. This is the most important finding.**
   - **Data:** CLA-649's verified clocks (Odds API commence, ESPN scheduled + 10, Kalshi occurrence − 180 min), joined row for row to all 88 pools (24,577 rows, 0 join mismatches).
   - **Result:** CLA-648's gate would pass **99 rows (58 unique legs, 16 games) that were already in progress** when the pool was built, up to 172 minutes after start. That includes **33 `*PROT` anchor rows** and 66 core or booster rows.
   - **At pool + 15 min** (the loop interval; the placer never recomputes phase), the leak is 220 rows, 146 legs and 31 games.
   - **A T_submit recompute from the pool's `start_utc` is not enough.** It still leaks 78 rows (42 legs, 11 games, 24 anchors), because the start time itself is wrong: Kalshi-fallback rows are 3 h late and early-evening rows had no start source.
   - **Rule (D1):** phase must come from a verified start source, recomputed at submit, with the `phase` / `live` / `is_live` keys aliased. This is a process fix. It needs Blaine's yes but no t-stat, because in-game legs already lose 6–7 pp against the ask (CLA-648 §2.1; CLA-641/644).
2. **"No protected anchor passes" on Dec 28 was a horizon artifact, not a market fact.**
   - Every `*PROT` game in the 04:31 pool was **729–909 min (12–15 h)** before start. Its 96c+ quotes were 5–8c wide.
   - Across the 88 pools, NBA run-games **inside 12 h** of tip had at least one tight 96c+ `*PROT` anchor **86–95% of the time**: about 2.2–2.5 anchors per game, with a median of 24 anchors per run across the slate.
   - Beyond 12 h, only 19% of 96c+ quotes were tight.
   - **Rule (D2):** report `NO_ANCHOR_YET` when T_build is more than 720 min before start, and rebuild inside 12 h. CLA-648's "rebuild closer to tip" advice stands, now with a concrete window: 60–720 min for NBA.
3. **Anchors churn by width, not by price.**
   - **Sample:** 41 NBA anchors seen 3–12 h out and re-quoted under 90 min out.
   - **Outcome:** 23 were still anchors, 16 had widened past 4c, and only 2 had fallen under 96c. The mean ask change was +0.2c.
   - **Rule (D3):** a widened anchor gets at most two re-quotes 5 min apart, then **SWITCH_PLAYER**. Never drop to a tighter rung on the same player.
4. **Anchor coverage by sport.**
   - **NFL:** run-games with an anchor are rare at any horizon (0–27%).
   - **NHL and MLB:** pools carry **no `*PROT` props at all** (0 of 24,577 rows).
   - **Consequence:** a non-NBA Kalshi ticket usually has no protected anchor. The gate must say so rather than relax the 96c rule.
5. **NHL late in-game lead (S648-2) is far weaker than "81 of 81".**
   - **Recount:** with first observation per side across the whole 120–600 s window, it is 38 sides in **14 games on 3 dates**, all hits. One side per game gives **14 of 14 at a 89.8c mid**. That happens by chance with p ≈ 0.22.
   - **Test size:** at a 90c price, even a perfect record needs **≥ 81 games** to reach z 3. A +7 pp true edge needs about 165 games.
   - **Rule (D4):** CLA-648's 40-game forward window could never pass. It is re-sized in §7.
6. **Sora's Beta-Binomial reach hazard for NBA NO legs is closed.**
   - **Test:** walk-forward on 2,945 training and 2,288 test legs (test dates Dec 17–25, 6 dates). The fitted weight on the hazard is **β = 0.03–0.18** (κ = 5–40).
   - **Result:** test Brier changes by −0.000017 to +0.000005 per leg (date-clustered t −0.76 to +0.10). Where hazard and mid disagree by more than 0.25 logit, the mid is closer in both directions.
   - **What stays:** the binary `zero_reach_flat` shadow tag (S648-1) is unchanged.
7. **The CLA-648 shadow file verifies exactly.** It has 171 rows: `*PROT` 109 BLOCK and 17 HOLD_REQUOTE; spread NO 13 CORE and 7 BOOSTER_ONLY; team total NO 11 CORE; team total YES 7 CORE and 7 BOOSTER_ONLY.
   - CLA-648's Python prototype still has not been executed, and neither has this brief's (python3 needed approval in this runner).

This brief adds about 30 looks to the ledger, with 0 promotions (§10).

---

## 1. What CLA-648 left open, and what this brief did with each

| # | CLA-648 item | Status before | This brief | Verdict |
|---|---|---|---|---|
| O1 | Shadow file and prototype (`cla648_gap_live_gate.py`) | jq stage only; Python unexecuted | Re-counted the shadow file; wrote the `cla673_gate_v2_delta.py` delta prototype with `--selftest` | Counts verified; prototypes still need a `python3 -I … --selftest` run |
| O2 | L1 `phase` from `minutes_to_start` on the pool's `start_utc` | assumed correct | Joined to CLA-649 verified clocks across 88 pools (§3.1) | **Leaks 58–146 in-game legs; replaced by D1** |
| O3 | "Zero placeable `*PROT` anchors" (Dec 28 04:31) | one pool, 12–15 h out | Anchor availability by verified horizon, 88 pools (§3.2) | **Horizon artifact; D2 window** |
| O4 | "Re-quote at submit" for anchors | rule only | Anchor persistence from 3–12 h out to under 90 min (§3.3) | Width churn dominates; **D3** |
| O5 | S648-2 NHL late in-game (81 of 81) | shadow; 40-game forward window | One-unit-per-game recount, leave-one-date-out (§3.4) | 14/14 games, p ≈ 0.22; **window re-sized** |
| O6 | Sora: Beta-Geometric/Binomial streak hazard for zero-reach NO | backlog idea | Walk-forward blend vs mid (§3.5) | **Closed (null)** |

---

## 2. Sources, method and constraints

### 2.1 Inputs (read-only)

| Short name | Path under `research/claude_architect/reports/` | Rows | Used for |
|---|---|---|---|
| POOLS | `CLA-649_scripts/p1_pool_legs.jsonl` | 24,577 | Pool fields per run: `lt`, ask, bid, width, pool `phase`, pool-clock minutes to start |
| CLK0, CLK15 | `CLA-649_scripts/shadow_lag0.jsonl`, `shadow_lag15.jsonl` | 24,577 each | Verified start (`clock.start_utc`, `start_source`) and true minutes to start at pool time and at pool + 15 min |
| SHADOW648 | `CLA-648_scripts/shadow_cla648_pool_20261228_0431.jsonl` | 171 | Verification of CLA-648 counts |
| NBX | `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 NBA legs, Dec 3–25 | `R20` (reaches in the last 20 games), `n20`, ask/bid, `hit` |
| LIVE | `CLA-638_scripts/live_sides.jsonl` | 9,241 in-game sides | NHL in-game spread and total sides, Dec 9–14 |

The joined extract is `CLA-673_scripts/pool_join.jsonl`. Ticker and side match on all 24,577 rows across the three files. Every program is in `CLA-673_scripts/README.md`.

### 2.2 Method

- **CLA-648 gate classes on pool rows (approximation).** NCAAB is excluded. Every class needs bid ≥ 0.30 and width ≤ 4c.
  - **ANCHOR_OK:** `*PROT` YES with ask ≥ 0.96.
  - **BOOSTER_OK:** spread, tail-total, game-total or team-total NO with mid 0.85–0.90.
  - **CORE_OK:** any other leg with mid ≥ 0.90.
  - **CLA-648's L1:** pool `phase == "pregame"` and pool-clock minutes ≥ 1.
  - **Leak:** a pass whose verified minutes to start is under 2.
- **Walk-forward (hazard).** Train on slate dates up to Dec 16 and test on Dec 17–25. Fit a one-parameter Newton logistic offset on the training set only. Report the test Brier change per leg and a date-clustered t (Σ_d ΔB_d / √Σ_d ΔB_d²).
- **Clustered z (NHL).** Σ(y − mid) / √Σ_g(Σ_{i∈g}(y − mid))², plus an exact one-per-game binomial tail.
- **Tools.** Inline `jq` only. `python3` needed approval, so neither prototype was run.

---

## 3. Results

### 3.1 The pool clock leaks in-game legs through CLA-648's L1 (O2)

Of 7,405 pool rows (871 unique legs) that pass CLA-648's quote and class rules, 6,062 also pass its L1. Of those:

| Cut | rows | unique legs | games | runs | ANCHOR | CORE | BOOSTER | start source of the leaked rows |
|---|---|---|---|---|---|---|---|---|
| **In progress at pool build** (verified min < 2) | **99** | **58** | 16 | 12 | 33 | 59 | 7 | Kalshi −180: 50; ESPN + 10 (runs with no start source): 43; Odds API: 6 |
| In progress at pool + 15 min | 220 | 146 | 31 | — | 61 | 144 | 15 | Odds API 127 (would be caught by a recompute); the same 93 bad-clock rows |
| **Still leaking after a T_submit recompute from the pool clock** (pool min − 15 ≥ 1, verified min at + 15 < 2) | **78** | **42** | 11 | — | 24 | — | — | Kalshi −180: 44; ESPN + 10: 34 |

By sport, the build-time leak is NBA 43, NHL 29, NFL 20 and NCAAF 7. The worst case was 172 minutes after start. The gap between pool-clock and verified minutes is 0 to 180.1, and 320 pregame pass rows are off by more than 5 minutes.

**Reading.**

- A recompute at T_submit fixes the 127 rows whose start time was right but whose pool was stale.
- It cannot fix the **78 rows whose start time was wrong**. For those, the gate needs a verified start source.
- This is the path CLA-649 traced to the Dec 26 `D26LATE_PROT_*` tickets ($19.98 across 4 tickets, 0 won), whose MEM@LAC legs were bought 28–35 min after tip.
- It matters most for:
  - `*PROT` star floors (33 leaked anchor rows);
  - independent boosters (spread and team-total NO legs are most of the 66 core/booster rows).

  In-game legs on pregame tickets hit about 85% whatever the ask (CLA-641/644). That converts a 96c anchor into a coin-weighted liability.

### 3.2 Protected anchors exist inside 12 h; the Dec 28 04:31 "zero" was too early (O3)

This counts `*PROT` YES rows with verified minutes ≥ 2, grouped by pool run and game. An **anchor** is ask ≥ 0.96, width ≤ 4c and bid ≥ 0.30.

| Sport | Verified minutes to start | run-games | share with ≥ 1 anchor | anchors / game | 96c+ quotes / game | `*PROT` YES legs / game | 96c+ quotes that are tight | median 96c+ width |
|---|---|---|---|---|---|---|---|---|
| NBA | 0–60 | 56 | 80.4% | 2.13 | 3.82 | 28.7 | 55.6% | 4c |
| NBA | 60–180 | 95 | **89.5%** | 2.54 | 3.79 | 26.8 | 66.9% | 4c |
| NBA | 180–360 | 135 | 85.9% | 2.20 | 3.41 | 26.8 | 64.4% | 4c |
| NBA | 360–720 | 103 | **95.1%** | 2.17 | 2.86 | 27.2 | 75.6% | 4c |
| NBA | 720+ | 39 | 69.2% | 0.72 | 3.77 | 24.5 | **19.0%** | 5c |
| NFL | 0–60 | 36 | 25.0% | 0.25 | 0.25 | 15.7 | 100% (9) | 3c |
| NFL | 60–180 | 48 | 12.5% | 0.13 | 0.17 | 16.0 | 75% (8) | 3c |
| NFL | 180–360 | 30 | 26.7% | 0.27 | 0.80 | 18.2 | 33% (24) | 5c |
| NFL | 360–720 | 61 | 0% | 0 | 0.05 | 12.6 | 0% (3) | 6c |
| NFL | 720+ | 98 | 0% | 0 | 0.34 | 6.2 | 0% (33) | 5c |

The Dec 28 04:31 pool, per `*PROT` game:

| Game | verified min | `*PROT` YES | 96c+ | widths of 96c+ (c) | anchors |
|---|---|---|---|---|---|
| CLE@BOS | 759 | 38 | 2 | 7, 7 | 0 |
| GSW@PHX | 819 | 31 | 6 | 6, 8, 6, 7, 7, 5 | 0 |
| MIN@DEN | 909 | 22 | 3 | 6, 7, 6 | 0 |
| NOP@TOR | 729 | 33 | 6 | 5, 6, 5, 6, 5, 6 | 0 |
| NYG@DET | 764 | 2 | 0 | — | 0 |

**Reading.**

- The 04:31 zero is the 720+ row: overnight books are 5–8c wide on exactly the legs that would anchor.
- Inside 12 h, NBA slates almost always have anchors, with a median of 24 per run (range 4–33) and about 24 distinct players. That is enough to vary players across waves.
- Widths widen again in the last hour: only 55.6% of 96c+ quotes are tight inside 60 minutes.
- **NBA build window: 60–720 min before tip, best at 360–720.** That matches CLA-648's "place early once quote and news gates pass" (no markup cost to placing early, §2.4 there).
- **On NFL slates, expect no anchor in most run-games.** The gate should report that rather than lower the 96c floor. CLA-648 §2.6: `*PROT` 90–95c hit 85.0% against a 92.3c ask (z −2.13).
- **NHL and MLB `*PROT` props do not appear in any pool.** An NHL-only Kalshi ticket cannot meet the anchor requirement from pool data.

### 3.3 Anchor persistence: width churn, not price churn (O4)

Sample: NBA `*PROT` YES legs observed as anchors 180–720 min out and quoted again under 90 min out.

| Outcome at the last quote under 90 min | legs |
|---|---|
| still an anchor (≥ 96c, tight) | 23 (56%) |
| still ≥ 96c, but wider than 4c | 16 (39%) |
| fell under 96c | 2 (5%) |
| **total** | 41 (mean ask change +0.2c) |

In reverse, of 44 legs that were anchors under 90 min, 22 had already been anchors 3–12 h out (mean early ask 96.5c).

**Reading.**

- Price rarely leaves the 96c+ band. Width is what breaks an anchor.
- The re-quote rule (≤ 120 s, ≤ 4c) is the right gate, and a wide anchor is usually worth one or two re-quotes before switching player.
- Under the standing rule, a capped or wide safer rung means **switch player, never a tighter rung**. Waiting does not change the leg's probability, because the mid is calibrated at every horizon (CLA-648 §2.2).

### 3.4 NHL late in-game sides, one unit per game (O5)

Filter: LIVE NHL, tight, tape age < 120 s, no mismatch, mid 0.85–0.95, 120–600 regulation seconds left, first observation per side.

| Cut | sides | games | hits | mean mid | mean ask |
|---|---|---|---|---|---|
| all | 38 | 14 | 38 | 90.1 | 90.7 |
| one per game (first) | 14 | 14 | 14 | 89.8 | — |
| SPREAD NO | 16 | 12 | 16 | 89.9 | — |
| TOTAL NO | 15 | 11 | 15 | 91.2 | — |
| SPREAD YES | 6 | 4 | 6 | 88.7 | — |
| TOTAL YES | 1 | 1 | 1 | 87.5 | — |
| UTC date Dec 11 / 12 / 13 | 10 / 13 / 15 | 4 / 5 / 5 | all | 90.3 / 90.4 / 89.8 | — |

- **Leave-one-date-out game-clustered z:** 3.06, 2.86, 2.84.
- **After a taker fee,** the mean net is +$0.087 per $1 contract on the 38 sides.
- **One per game,** the chance of 14 of 14 at 89.8c is 0.898¹⁴ ≈ **0.22**.

**Reading.**

- Several sides per game are nearly the same bet: a late NHL spread NO and a total NO on the same game both pay when nobody scores.
- The honest sample is 14 games on 3 dates, which is not evidence of mispricing.
- **Power.** At a 90c price under the null, a perfect record gives z = √n / 3, so it needs n ≥ 81 games to reach z 3. A true +7 pp edge needs about (3 × 0.30 / 0.07)² ≈ 165 games. CLA-648's 40-game window was structurally unable to pass.
- **Re-sized S648-2:** at least 165 new games, one side per game, on at least 15 dates (§7).
- This lead is for a separate in-game ticket type only, which needs Blaine's sign-off. It never applies to pregame tickets.

### 3.5 Sora's reach hazard vs the mid (O6), NBA NO

The hazard is the reach rate shrunk toward the market: h = (R20 + κ·(1 − mid)) / (n20 + κ), so q_NO = 1 − h. The blend is p = σ(logit mid + β·(logit q − logit mid)), with β fitted on the training window only.

| κ | β (train) | train n | test n | test dates | test hit | test mid | test blend | test Brier, mid | ΔBrier per leg | t (date) |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 0.026 | 2,945 | 2,288 | 6 | 88.8 | 88.4 | 88.4 | 0.09646 | −0.000017 | −0.76 |
| 10 | 0.047 | 2,945 | 2,288 | 6 | 88.8 | 88.4 | 88.4 | 0.09646 | −0.000014 | −0.46 |
| 20 | 0.089 | 2,945 | 2,288 | 6 | 88.8 | 88.4 | 88.4 | 0.09646 | −0.000007 | −0.17 |
| 40 | 0.178 | 2,945 | 2,288 | 6 | 88.8 | 88.4 | 88.5 | 0.09646 | +0.000005 | +0.10 |

Calibration on the test window by disagreement band (κ = 10; the mid is the reference):

| Band (logit q − logit mid) | n | games | hit | mid | hazard q | z (hit − mid) |
|---|---|---|---|---|---|---|
| hazard below mid (< −0.25) | 525 | 47 | 90.7 | 89.3 | 83.6 | 1.24 |
| agree | 802 | 48 | 86.0 | 87.3 | 87.3 | −0.86 |
| hazard above mid (> +0.25) | 961 | 48 | 90.0 | 88.7 | 93.5 | 1.12 |

**Reading.**

- Where the hazard says a NO leg is riskier, the leg hits *more* than the mid, not less. Where it says safer, the leg hits only 1.3 above the mid, against the 4.8 the hazard implies.
- The mid already contains the reach history, so the hazard adds nothing. **Closed.**
- This matches CLA-648 §2.5 and CLA-184: the zero-reach lead is conditional at best. The binary S648-1 shadow tag stays as pre-registered.

---

## 4. How the follow-through changes the live/sharp integration

The table lists only the changes to CLA-648 §3. Everything else there stands.

| Input | Timing / staleness check | Gate or boost on the leg | Change |
|---|---|---|---|
| **Game clock** | Start from Odds API `commence_time`; else ESPN scheduled + 10 (NBA) or ESPN scheduled; Kalshi occurrence only shifted −180 min and flagged; no source → BLOCK. Recompute at T_submit. Read `phase`, `live` and `is_live` | BLOCK_INPLAY if verified minutes < 2 or any key says live | **New (D1)**: CLA-648 L1 trusted the pool clock |
| **Kalshi quote, anchors** | Build window 60–720 min (NBA). At submit: ≤ 120 s old, ≤ 4c, bid ≥ 0.30 | Wide anchor: ≤ 2 re-quotes 5 min apart, then SWITCH_PLAYER | **New (D2, D3)** |
| **Odds API 5M sharp steam** | `book_last_update` per leg (still missing in pools, CLA-635/649) | Veto only; never a boost. No change | unchanged |
| **Injury news** | Model-file labels can be 8–28 h old (CLA-649); NHL has no labels in pools | Hold the game 20 min after any status change; on NHL, wait for goalie confirmations (~2:30 PM PT) | unchanged; the label source must be ESPN, not the model file |
| **Live in-game state** | n/a for pregame tickets | In-game legs blocked on pregame tickets; the NHL late lead stays a shadow for a separate ticket type, counted per game | **Re-sized (D4)** |
| **History features** (zero-reach, reach hazard) | as-of last 20 games | Shadow tag only; hazard blend closed | **Hazard closed** |

### 4.1 Pre-placement timeline for a requested Kalshi ticket (NBA slate)

1. **T − 12 h to T − 6 h.** Build the pool. If the first start is more than 720 min away, report `NO_ANCHOR_YET` and schedule a rebuild. Do not report "no anchor passes".
2. **T − 6 h to T − 1 h (preferred placement window).** Re-run the gate with verified clocks.
   - Anchors: ≥ 96c, tight.
   - Core legs: mid ≥ 0.90.
   - Boosters: independent tail-total or spread NO at mid ≥ 0.85, at most one per game.
3. **News sweep.** Any availability change in a ticket game inside the last 20 min → hold that game, then re-quote it.
4. **T_submit (≤ 120 s before the order or RFQ).**
   - Re-quote every leg.
   - Recompute verified minutes to start.
   - Confirm `protected_picks = true` and `inplay_share = 0`.
   - Write the immutable pre-bet snapshot.
5. **Inside 60 min.** Allowed, but 44% of anchors are wide here, so expect more SWITCH_PLAYER actions.
6. **Post-mortem tags per missed leg:**
   - `in_play_at_submit` (verified clock);
   - `prot_under_96`;
   - `wide_or_stale`;
   - `news_after_place`;
   - `moved_after_place`;
   - `start_source` (new);
   - other.

---

## 5. Gate v2 deltas: exact definitions and pseudocode

The prototype is `CLA-673_scripts/cla673_gate_v2_delta.py`. It uses pure functions with no network or database access, and it has **not been executed**. Run `python3 -I cla673_gate_v2_delta.py --selftest` and expect `PASS`. The self-test covers eleven cases:

- Kalshi-shifted start → BLOCK_INPLAY;
- Odds API start → ANCHOR_OK;
- pool `phase: live` wins;
- wide anchor → HOLD_REQUOTE, then SWITCH_PLAYER;
- under 96c → BLOCK;
- unprotected YES prop → BLOCK;
- no clock → BLOCK;
- the two anchor-status cases;
- one side per game.

### 5.1 New or changed features

| Feature | Definition |
|---|---|
| `best_start_utc` | First available of: Odds API `commence_time` for the matched event; ESPN scheduled start + 10 min (NBA) or + 0 (other sports); Kalshi occurrence − 180 min (flag `START_SHIFTED_KALSHI_MINUS_180`). None → `NO_CLOCK` |
| `start_source` | `odds_api_commence`, `espn_scheduled_plus`, `kalshi_occurrence_minus_180` or null |
| `verified_min_to_start` | (best_start_utc − T_submit)/60, recomputed at T_submit, never copied from the pool |
| `pool_says_live` | `live` or `is_live` truthy, or `phase` in {live, inplay} |
| `anchor_requotes` | Count of re-quotes already spent on a wide anchor in this build |
| `ticket_anchor_status` | ANCHOR_PRESENT, NO_ANCHOR_YET_REBUILD_INSIDE_720 or NO_PROTECTED_ANCHOR_PASSES |

### 5.2 Rule changes (inserted into CLA-648 §4.2)

```
L1' phase (replaces L1)
  best_start_utc is None                                   -> BLOCK_NO_CLOCK
  verified_min_to_start < 2 or pool_says_live              -> BLOCK_INPLAY   (pregame tickets)
  start_source == kalshi_occurrence_minus_180              -> flag START_SHIFTED (keep, audit)
L5' anchors (replaces the two *PROT lines)
  is_prot_yes and ask < 0.96                               -> BLOCK_PROT_UNDER_96
  is_prot_yes and width_c > 4 and anchor_requotes < 2      -> HOLD_REQUOTE (retry in 5 min)
  is_prot_yes and width_c > 4 and anchor_requotes >= 2     -> SWITCH_PLAYER (never a tighter rung)
  is_prot_yes and ask >= 0.96 and width_c <= 4             -> ANCHOR_OK
Ticket (adds to CLA-648 section 4.3)
  no ANCHOR_OK and minutes_to_first_start > 720            -> NO_ANCHOR_YET_REBUILD_INSIDE_720
  no ANCHOR_OK otherwise                                   -> NO_PROTECTED_ANCHOR_PASSES (do not build)
  any leg with start_source null                           -> ticket BLOCK
```

### 5.3 Where this would attach in production (spec only; nothing was edited)

The line references come from CLA-649's 06:30 PT reading of these files.

- `prewarm_pool.py:1143-1166`: write `start_source` per leg. Apply −180 min on the Kalshi-occurrence fallback, or prefer the ESPN scoreboard.
- `fast_parlay_placer.py` `refresh_leg` (`:315-339`): recompute `verified_min_to_start` at refresh. `standing_rule_problems` (`:342-382`): add L1'.
- `preplacement_gate.leg_is_live` (`:482-487`): alias `phase`.
- Prebet audit: make the started-game BLOCK binding by default (today it binds only with `--enforce-audit-pass`).

---

## 6. Shadow-output schema `cla673.gap_live.v2`

This is the same line-per-leg record as `cla648.gap_live.v1` (CLA-648 §5) plus these keys:

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla673.gap_live.v2` |
| `start_source` | string/null | See §5.1 |
| `best_start_utc` | string/null | ISO UTC |
| `pool_min_to_start` | number | What the pool said (audit only) |
| `verified_min_to_start` | number/null | Recomputed at the gate run |
| `clock_disagree_min` | number/null | pool − verified; flag if > 5 |
| `pool_says_live` | bool | Key-alias result |
| `anchor_requotes` | int | Re-quotes spent on this anchor |
| `build_window` | string | `too_early` (>720), `preferred` (60–720), `late` (<60) |
| `ticket_anchor_status` | string | Ticket-level record only |
| `nhl_late_unit_first` | bool/null | S648-2: first qualifying side of the game |

A v2 run over the 88 historical pools would reproduce §3.1. With pool flags it gives 99 BLOCK_INPLAY rows that v1 passed. With the T_submit recompute only, 78 rows still leak.

---

## 7. Promotion criteria and pre-registered tests (updates to CLA-648 §6)

Nothing here goes live without Blaine's yes. Accuracy and edge items need a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first.

| ID | Type | Hypothesis / requirement | Pass rule | Fail / stop rule |
|---|---|---|---|---|
| **P673-D1** | process (no t-stat; Blaine sign-off) | Verified clock and phase recompute at submit | On a replay of the 88 pools, 0 BLOCK_INPLAY misses against CLA-649's verified clock. On the next 10 live tickets, 0 legs with verified minutes < 2 at submit and `start_source` non-null on 100% of legs | Any in-game leg on a pregame ticket → stop and report |
| **P673-D2/D3** | process | Anchor window and re-quote/switch | On the next 10 ticket requests, every "no anchor" verdict states its horizon, no anchor is placed wider than 4c, and no same-player tighter rung follows a wide or capped anchor | Any violation → stop |
| S648-1 | accuracy (unchanged) | NBA zero-reach FLAT NO hits above the last mid | As CLA-648 | As CLA-648. **The hazard variant is closed** |
| **S648-2 (re-sized)** | accuracy, separate in-game ticket type | NHL 85–95c sides with 120–600 regulation seconds left are under-priced | **One side per game; ≥ 165 games on ≥ 15 dates; game z ≥ 3; walk-forward offset Brier t ≥ 3**; hit > mid in ≥ 4 of 5 chronological blocks | Hit < mid in any 30-game block, or z < 1 after 80 games → close |
| S648-3 | monitor (unchanged) | `*PROT` 96c+ tight anchors hit at or above ask − 1 pp | ≥ 60 legs | Two misses in the first 40 → re-audit |
| **M673-1** | monitor | NBA anchor availability inside 12 h | Share of run-games with ≥ 1 anchor at 60–720 min stays ≥ 80% over the next 10 NBA slates | < 60% on 3 slates → re-check RFQ/maker behaviour on `*PROT` series |

---

## 8. Impact by leg class and ticket type

| Class | What changes | Why it matters for winning the leg |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | Build inside 12 h; anchors must be ≥ 96c and tight at submit; wide → ≤ 2 re-quotes → switch player | The 96c+ tight band went 47 of 47 (CLA-648 §2.6) and 73 of 73 (CLA-649). The leak in §3.1 would have bought 33 anchor rows after tip, where that record does not apply |
| **Right-tail breakouts** | No change. The hazard closure confirms the mid already prices reach history | Leg p = current tight mid |
| **Independent extreme tail-total/spread boosters** | Same clock fix. Most of the 66 leaked core/booster rows are spread and team-total legs | Live NBA spreads and YES totals leak (CLA-643). A booster bought in play is not the bet it was priced as |
| **Dabble 16** | Each leg needs a verified pregame clock at slip freeze. On NHL, still wait for goalie confirmations | Blaine places Dabble slips himself. The list stays exactly 16 legs, and a gated-out leg is replaced from another team |
| **Combo multiplier efficiency** | No change. Placing early (60–720 min) costs nothing in markup (CLA-648 §2.4); in-play legs cost +1.04 log markup (CLA-641) | The clock fix also protects the multiplier |
| **Pre-bet / post-mortem audit** | Add `start_source`, `verified_min_to_start` and `clock_disagree_min` to the immutable snapshot; add an `in_play_at_submit (verified)` miss tag | Makes the Dec 26 failure mode visible on every ticket |

Stakes stay in dollars. No stake recommendation changes.

---

## 9. Maya's red-team notes

1. **Leak counts depend on CLA-649's clock.**
   - The verified start for Kalshi-fallback rows is itself a −180 min shift, checked by CLA-649 on 169 of 169 rows against the Odds API and ESPN.
   - The 43 "ESPN + 10" rows come from the 19:19–19:22 Dec 26 runs, where the pool had no start source. Those runs were written by an older pool build, so part of the leak may be a one-off.
   - Even excluding them, 50 Kalshi-fallback rows leak at build and 44 after a recompute.
2. **Class approximation.** I re-derived CLA-648's classes from pool fields; I did not run its gate. Differences are possible at the edges (for example `moneyline_yes` counted as CORE at mid ≥ 0.90, and NHL player-points team caps ignored). The leak direction and order of magnitude do not depend on these.
3. **Anchor availability ≠ anchor accuracy.** §3.2 counts quotes, not hits. Accuracy for 96c+ tight anchors rests on CLA-648/649 (pre-Dec 27). Dec 27–28 outcomes stay sealed.
4. **Persistence sample is small (41 legs).** The width-vs-price split (16 vs 2) is clear, but the 56% survival rate has a wide interval (about 40–71%).
5. **NHL recount.** The 14 games come from 3 UTC dates. NHL in-game logging does not exist in the tracker today (CLA-622), so S648-2 cannot even start until it does. The re-sizing is a power calculation, not a result.
6. **Hazard test.** There are only 6 test dates, so the date-clustered t has few degrees of freedom. But β itself is small on training data (≤ 0.18), and both disagreement bands point the wrong way for the hazard. That is two independent reasons to close.
7. **Leakage.** Pool quotes and clocks are pre-decision by construction. NBX features use only prior games (CLA-053). No Dec 27+ result was read.

---

## 10. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| Gate clock leak (build, + 15, residual) | 3 | descriptive counts | process fix D1 |
| Anchor availability by sport × horizon | 10 | descriptive | process D2, monitor M673-1 |
| Anchor persistence | 2 | descriptive | process D3 |
| NHL late in-game recount (pooled, LODO, type, per game) | 9 | z 3.06 (LODO); per-game p 0.22 | shadow S648-2, re-sized |
| Beta-Binomial hazard (4 κ + 3 bands) | 7 | t 0.10 / z 1.24 | **closed** |
| CLA-648 shadow verification | 1 | exact match | process |
| **Total** | **about 32** | | **0 promoted** |

Running total for the live/sharp sub-index: CLA-648 added 10 families. This brief adds 1 accuracy family (hazard, closed) and re-scopes 1 (S648-2). Every accuracy family so far has 0 promotions.

---

## 11. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file in this run.

- **Maker-width clock.** 96c+ `*PROT` widths are tight 6–12 h out (76%), loose overnight (19% beyond 12 h) and loose again in the last hour (56%). This looks like maker inventory and risk hours, not information. Testable hypothesis: RFQ fill/fair on tickets whose anchors were tight at submit beats wide-anchor tickets at equal posted multiple. To Maya for audit; it needs the fills extract (`CLA-641_scripts/fills_rows.jsonl`) joined to submit-time widths, which are not logged today.
- **Same-game late NHL sides behave as one bet.** For any future in-game ticket type, the correlation unit is the game state ("no more goals"), not the contract. Any in-game booster logic must cap at one late side per game.
- **Dead end:** a shrunk reach hazard on NBA NO props. The market mid already prices reach history (§3.5).
- **Mirror check:** if anchors are abundant inside 12 h, the binding constraint on NBA tickets is the *non-anchor* legs (core and booster), where CLA-648 found 31 CORE_OK at 04:31. The next useful count is CORE/BOOSTER availability per independent game by horizon. That is the queue suggestion for Devon.

---

## 12. What Blaine needs to know

- **One safety gap is confirmed and quantified.** CLA-648's gate, as written, would have let 58 in-game legs through on these pools, including 33 protected anchor rows. Recomputing at submit is not enough, because the start time itself is wrong on Kalshi-fallback legs.
  - The fix is a verified start source (Odds API or ESPN, Kalshi time shifted by 3 h) plus a recompute at submit.
  - It is a process change, so it needs your yes but no backtest.
- **This morning's "no protected anchor" was just too early.** The pool was 12–15 h before tip, when 96c+ quotes are 5–8c wide. On NBA slates, tight 96c+ `*PROT` anchors exist in 86–95% of games inside 12 h.
  - **Build NBA tickets 1–12 h before tip.**
  - NFL rarely has anchors.
  - NHL and MLB have none in the pools.
- **If an anchor widens at submit,** re-quote it up to twice, then switch to a different player. Never move to a tighter rung on the same player.
- No edge found, nothing promoted, and no stake changes. Stakes stay in dollars.
