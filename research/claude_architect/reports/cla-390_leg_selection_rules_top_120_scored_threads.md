# CLA-390 — Leg-Selection Rules: "Top 120 scored threads" (Reddit alpha catalog)

Claude Architect, Worker 6 · written 2026-12-27 (PT) · research only, $0 at risk, nothing placed, no production code touched

Reference input: `research/discovery/reddit_alpha/catalog.md`, section "Top 120 scored threads" (lines 503–626). Programs and check values: `research/claude_architect/reports/CLA-390_scripts/README.md`. Unexecuted Python port: `CLA-390_scripts/cla390_leg_rules.py`.

---

## 0. Verdict

**The 120 threads yield no new rule that raises the hit rate of an admissible leg. They do map cleanly onto the leg rules already measured in this repo, and I've written those out below as one rule set for each ladder rung and for Dabble. This brief's four new tests produced no promotions and two shadow flags.**

This is the fourth brief on this heading. CLA-202 labelled all 120 threads and tested the claims nobody else had tested. CLA-292 built a four-stage prototype. This brief turns the 42 leg-mappable threads into rules for selection, vetoes, exposure and independence, and it tests the four thread claims that were still open on our data.

| # | Thread claim (current rank, thread id) | Our test (Dec 3–26 tracked legs, walk-forward) | Result | Status |
|---|---|---|---|---|
| T1 | Hot hand / momentum (#70 `1kj678m`, #93 `12t6lj`) | Prior-game "hot" or "cold" flag on 5,586 NBA/NHL prop legs at 85–98.5c | No momentum. NBA floors after a hot game run **−3.4 pp** against the mid (238 legs, SE 2.2). That is reversion, not momentum, and the sign holds in all three windows. In walk-forward the flag makes Brier **worse** (0.09181 vs 0.09161, 1,364 legs) | Reject as a selection rule. Shadow flag `HOT_PRIOR_FLOOR` |
| T2 | Trust closing-line movement (#14 `1r2hqhh`, #103 `1yrg6bw`, #117 `1yndpk0`) | Mid drift from first to last pre-game quote as a placement-time feature | It does not beat the last mid. Walk-forward Brier for NBA+NHL is 0.07756 for the mid alone, 0.07757 with drift and 0.07758 with a ≤ −3c flag. The falling-price cell is −3.6 pp in NCAAB, which is excluded from tickets anyway | Reject. Drift is a post-mortem column only |
| T3 | "95–100% confidence under-performs" (#1 `1r21vru`) | Calibration by price band, 85–98.5c, by sport | NBA 97–98.5c: 95.8% vs a 97.4 mid (−1.6, SE 1.4) and −2.6 vs the ask. Every band below 97c is within ±1.1 pp of the mid | Confirms the 98c+ veto already proposed (CLA-363). No new threshold |
| T4 | Stacking signals and top confidence for 16-leg slips (#7 `1u2j070`, #1) | Dabble 16-leg replay with a top-price cap chosen walk-forward | Over 10 test slips the walk-forward cap (≤ 97c, then ≤ 96c) got **156 hits vs 153.1 expected and 6 perfect slips**. The uncapped greedy slip got 152 vs 154.5 and 3 perfect. That is +4 legs out of 160, too few slips to test | Shadow `DABBLE_TOP_CAP_96` |

The rule set in section 5 is built from measured facts (mostly earlier briefs, tagged [R]). It changes no live rule. Standing rules are untouched:

- Protected Picks stays on for every Kalshi parlay.
- `*PROT` stays mandatory on every YES player prop.
- No NCAAB legs go on live tickets.
- No player NO ceilings go on Kalshi tickets.
- Dabble slips stay at exactly 16 legs.
- When a safer rung is at its exposure cap, switch to a different player; never drop to a tighter rung.

Three caveats before relying on this:

- All tests ran as inline `jq`. Python was not available to this runner. The Python port in section 8 **has not been executed**.
- The tracked panel covers only NBA props, NHL points and NCAAB lines. Most of its legs are not admissible on a live ticket: NO ceilings, standard (non-`*PROT`) YES props and NCAAB. I use it to measure accuracy, not to build tickets. NFL, NCAAF and MLB have no tracked panel.
- No game from Dec 27 onward was opened. The holdout stays sealed.

Evidence tags: **[M]** measured in this run · **[R]** from an earlier report or its saved extract · **[C]** a thread's claim, not verified · **[D]** arithmetic on other numbers · **[H]** my judgment or proposal.

---

## 1. What the topic is and what was already done

The section is a table of 120 Reddit threads, ranked by a keyword score (`harvest_reddit_alpha.py:412-445`): points for words like "model", "calibrat" and "clv", plus link bonuses. It states no hypothesis [R, CLA-202]. The score measures how much a post talks about models. It does not measure whether a claim is true or maps to a leg.

| Brief | What it did | Result relevant to leg selection |
|---|---|---|
| CLA-096 | Whole catalog, with Python | Price anchor, NFL wind and an NBA floor cell kept in shadow |
| CLA-202 | Labelled all 120 rows (`CLA-202_scripts/labels.psv`); tested agreement gate, record confidence, CLV vs record, ledger duplication | 42 leg-mappable rows; 0 new accuracy rules; "unique legs, game-clustered errors" adopted as a reporting rule |
| CLA-292 | Four-stage prototype (thread ledger, leg annotation, CLV post-mortem, evidence gate) | 35.6% of "last tracked quotes" are more than 60 min before start; MODEL_ONLY_90 legs hit 84.0% vs model 92.6% (z −6.6) |
| **CLA-390 (this)** | Rules for selection, exposure and audit; four open claims tested | Section 0 |

**Census (from CLA-202 labels, joined on thread id):** 78 rows are in the six core sports, 14 general betting, 18 excluded sport, 7 non-sport prediction markets, 3 off topic. 59 rows have no leg mapping. No NHL, NCAAB or NCAAF subreddit reaches the top 120, and MLB (42 rows) dominates the six-sport rows. MLB is out of season, so the MLB-derived rules here are 2027 shadow items only.

Ranks in this report are the **current** catalog ranks. The catalog was regenerated after CLA-202 and 14 ranks moved by one place [R, CLA-292], so join on thread id, never on rank.

---

## 2. Data and method

| Panel | Rows | Content | Used for |
|---|---|---|---|
| `CLA-292_scripts/fl_all.jsonl` | 26,899 | Tracked Kalshi legs, games Dec 3–26: first and last pre-game quote, `cal_p`, result | T1–T4 |
| `CLA-390_scripts/t1_momentum_rows.jsonl` (new) | 5,586 | NBA/NHL prop legs at 85–98.5c with the player's prior-date hot/cold flag | T1, T4 |
| CLA-202/292/356/357/362/363/374/377/381 extracts | — | Placed legs, ticket legs, pool capacity | Rule thresholds [R] |

Definitions:

- **Mid** = (bid + ask)/2 at the last pre-game tracked quote. **Gap** = hit rate − mid, in percentage points (pp).
- **Entity** = game + third ticker segment (player code), or game + series for line markets [R, CLA-362].
- **Hot / cold.** For one player, one market family and one date, *cold* means some rung with YES-probability ≥ 0.80 missed. *Hot* means some rung with YES-probability ≤ 0.25 hit. A leg inherits the flag from the player's most recent **earlier** date in the same family. Only past dates are used.
- **Drift** = round(100 × (last mid − first mid)), in cents, computable at the time of the last quote.
- **Walk-forward.** Rolling origin. For each test date D, any parameter is fitted on dates before D only. T1 test dates are Dec 10–26. T2 test dates are Dec 15–26. In T4 the cap is chosen on earlier slip dates only.
- Standard errors are clustered by game, because a date cluster with fewer than about 10 dates comes out too small [R, CLA-202]. A z-score is gap/SE.

Thresholds (0.80 and 0.25 for the flags, −3c for drift, the cap grid 0.96/0.97/0.985) were fixed before the first summary was computed. Every variant tried is counted in the ledger in the README.

---

## 3. From threads to rules

These are the 42 leg-mappable rows, grouped by the leg rule each one bears on. "In force" means the rule is already applied in production or by standing order. "Spec" means it was measured earlier and proposed, but not promoted.

| Rule | Threads (rank `id`) | Thread claim [C] | Our evidence | Leg rule | Status |
|---|---|---|---|---|---|
| A1 Price anchor | #1 `1r21vru`, #8 `1upss5h`, #11 `1xngnab`, #12 `1yf7jy5`, #3 `1ubletl`, #22 `1l0r0vs` | Ensembles agree; almost everything fails out of sample; no model beats the market | Mid calibrated within ±1.1 pp below 97c in all three sports [M, T3]; min(model, mid) holds [R, CLA-184]; agreement gate adds nothing over the mid [R, CLA-202] | Leg probability = min(`cal_p`, mid). Admit on mid only | In force (CLA-184) |
| A2 Model-only veto | #1, #43 `1ylswcs` (Kalshi NBA + college basketball) | Model confidence above market is where losses come from | Model ≥ 0.90 with mid < 0.90: 84.0% vs model 92.6%, z −6.6, 1,473 legs [R, CLA-292]; NCAAB model-only 82% [R, CLA-202] | Never admit a leg because the model is above the mid | Spec. Forward test MODEL_ONLY_90 open |
| A3 Top-of-book veto | #1 (extreme confidence) | 95–100% confidence under-performs | NBA 97–98.5c −1.6 pp vs mid, −2.6 vs ask [M]; 98c+ legs waste multiplier, w ≈ 0.9 [R, CLA-374]; 98c+ veto walk-forward [R, CLA-363] | No leg above 98c on Kalshi; Dabble cap 96–97c (T4) | Spec (Kalshi); shadow (Dabble) |
| A4 Independence | #7 `1u2j070` (stacking weak signals), #105 `1pqwuqj` (single-game parlay odds) | Correlated signals add less than they seem; SGP odds need joint pricing | Same-entity residual correlation 0.166, double misses 27 vs 7.1 expected; other players in the same game 0.005; cross-game 0.000 [R, CLA-362]; only anti-aligned pairs cost [R, CLA-380] | One leg per entity; ≤ 3 legs per game; anti-aligned veto | Spec (CLA-356/362) |
| A5 Ledger statistics | #5 `1tc3o7h` (bootstrap 88%) | Bootstrap on rows gives confidence | Row-level errors 1.8–2.2× too small; track-record confidence cells reverse (+3.3 → −1.7 pp) [R, CLA-202] | Grade on unique legs, game-clustered; no record-based promotion or veto | Adopted reporting rule |
| A6 Closing-line-first audit | #14 `1r2hqhh`, #103 `1yrg6bw`, #111 `1yri958`, #117 `1yndpk0`, #76 `1yio09t`, #40 `1yil9sj` | Trust CLV over record; handle missing closes; prop closes are noisy | Pooled record = pooled CLV, with 3–10× smaller error [R, CLA-202]; 35.6% of last quotes stale [R, CLA-292]; drift is no selection signal [M, T2] | Post-mortem grades CLV first, with a close only if quoted ≤ 60 min before start; drift is never a selection input | Shadow (post-mortem) |
| A7 No momentum | #70 `1kj678m` (HotStreak), #93 `12t6lj` (momentum and slumps) | Streaks carry over | Reversion on NBA floors (−3.4 pp after hot, SE 2.2), none on ceilings (0.0, SE 1.2); walk-forward Brier worse [M, T1] | No hot-hand admission; `HOT_PRIOR_FLOOR` shadow flag only | New, shadow |
| A8 Small samples | #66 `1m8z91` (one NFL game), #41 `1tldcqg` (end-of-season collapse) | One game says little; accuracy drifts late in a season | THIN_HISTORY standard YES −11 pp on 8 players [R, CLA-381]; NFL floors fail late season [R, CLA-105]; rolling tracker [R, CLA-116] | No leg admitted on < 10 prior games unless at mid ≥ 0.96; rolling calibration alarm per sport × family | Shadow |
| A9 Volatility cushion | #9 `1sf6qac` (entropy), #82 `1qft4sg` (game environments, variance) | Uncertainty should be measured per player | SD cushion sorts points floors [R, CLA-329] | Rank floors by (projection − line)/SD among legs that pass the mid floor | Spec (CLA-329) |
| A10 Books and devig | #27 `1ymk169` (Pinnacle power devig, shut down), #61 `1yoy7r6` (Kalshi vs books after fees) | Devigged sharp price finds edge | Power devig calibrates but a tight Kalshi mid beats it [R, CLA-188, CLA-281]; book gap is no veto [R, CLA-383] | Book price only as a fallback when the Kalshi quote is wider than 5c | In force |
| A11 Referees | #52 `1bbefyw` (refs monitor lines) | Officials matter | Crew whistle null [R, CLA-148/156/238/246]; NHL rules [R, CLA-341] | Referees only as a booster filter (NHL tail totals, per standing order) | In force |
| A12 MLB metrics | #10 `1yja7zz` (BUM), #95 `1u990dp` (BBI), #77 `1s26jte` (framing), #17 `1u45t5a`, #32 `1w0d9kh`, #73 `1w1u641` | Umpire, bullpen, framing metrics | BUM null vs mid [R, CLA-289]; umpire/CSW null; bullpen live-totals claims are in-play | MLB 2027: shadow only; no in-play legs [R, CLA-375] | Shadow 2027 |
| A13 Prop tools | #6 `1rsftm6`, #28 `1hhc0x2`, #119 `1r1k8e6`, #39 `1hw38vo` | Prop models win 60–65% | Null vs mid [R, CLA-096, CLA-193] | None | Rejected |

Rows with no leg mapping (tools, apps, draft metrics, World Cup, tennis, KBO, soccer) produce no rule. The 18 excluded-sport rows (ranks 2, 4, 13, 15, 16 and others) are dropped before anything else, by scope.

---

## 4. New measurements

### 4.1 T1 — momentum and slumps (threads #70, #93)

**Claim [C].** Players who just ran hot keep running hot (HotStreak "heat check"), and teams have momentum and slumps.

**Leg translation.** If momentum is real, after a hot game a player's NO ceiling should break more often than its mid says, and after a cold game a YES floor should miss more often.

**Table [M]** (legs at mid 0.85–0.985 with a prior date in the same family; game-clustered SE):

| Sport | Direction | Prior flag | Legs | Games | Hit % | Mid % | Gap pp (SE) |
|---|---|---|---|---|---|---|---|
| NBA | Floor (YES) | Hot | 238 | 86 | 86.1 | 89.6 | **−3.4 (2.2)** |
| NBA | Floor (YES) | Cold | 126 | 70 | 91.3 | 89.4 | +1.9 (2.6) |
| NBA | Floor (YES) | Neutral | 1,093 | 100 | 89.6 | 89.8 | −0.2 (0.9) |
| NBA | Ceiling (NO) | Hot | 499 | 98 | 91.2 | 91.2 | 0.0 (1.2) |
| NBA | Ceiling (NO) | Cold | 200 | 83 | 90.5 | 90.8 | −0.3 (2.2) |
| NBA | Ceiling (NO) | Neutral | 2,638 | 100 | 91.7 | 90.9 | +0.8 (0.6) |
| NHL | Ceiling (NO) | Hot | 75 | 46 | 90.7 | 89.8 | +0.9 (3.2) |
| NHL | Ceiling (NO) | Neutral | 716 | 95 | 90.5 | 89.6 | +0.9 (1.3) |

NHL has almost no YES floors at 85c+ (1 leg), because 1+ point is rarely priced that high.

**By window, NBA floors after a hot game [M]:** W1 (Dec 3–14) −2.4 (SE 3.3, 88 legs), W2 (Dec 15–25) −4.6 (3.2, 130), Dec 26 −0.5 (5.0, 20). **By family:** rebounds −5.6 (3.8, 81), assists −3.9 (4.2, 62), threes −3.0 (4.4, 49), points +0.4 (4.4, 46).

**Walk-forward [M].** Offset logit, logit p = logit(mid) + b·hot, refitted before each test date from Dec 10 to Dec 26 (12 dates, 1,364 floor legs, 217 hot):

| Test set | Brier, mid | Brier, mid + hot flag | Hot legs: hit vs mid |
|---|---|---|---|
| NBA floors, Dec 10–26 | **0.09161** | 0.09181 | 86.6% vs 89.5% |

**Reading.**
- Momentum is absent. Ceilings after a hot game hit at their mid. Floors after a cold game run slightly *above* the mid.
- What remains is a weak reversion on floors after a hot game (z ≈ −1.5 pooled). The likely mechanism is that a big game lifts the next line or the price of the same rung more than the player's level moved. That is a price effect, and the mid partly absorbs it.
- The fitted coefficient shrank from −0.81 to −0.35 as data accrued, and it over-corrects out of sample. The flag is a shadow annotation, not a probability adjustment. It is a reason to prefer another player on a `*PROT` floor when two candidates tie, never a reason to admit.

### 4.2 T2 — drift since the first quote (threads #14, #103, #117)

**Claim [C].** Closing-line value predicts results better than the record does, so price movement carries information.

**Leg translation.** At placement time, the change from the first quote to now is known. If it carries information beyond the current mid, falling legs should under-hit their current mid.

**Table [M]** (legs at mid 0.85–0.985, first quote earlier than last):

| Sport | Drift | Legs | Hit % | Last mid % | First ask % | Hit − last mid (SE) | Hit − first ask |
|---|---|---|---|---|---|---|---|
| NBA | ≤ −3c | 171 | 87.7 | 87.8 | 92.7 | −0.1 (2.8) | −5.0 |
| NBA | −1 to +1c | 4,171 | 91.5 | 90.9 | 92.1 | +0.5 (0.5) | −0.6 |
| NBA | ≥ +3c | 487 | 88.3 | 89.5 | 87.0 | −1.2 (1.5) | +1.3 |
| NCAAB | ≤ −3c | 233 | 84.5 | 88.1 | 93.2 | −3.6 (2.7) | −8.7 |
| NCAAB | −1 to +1c | 4,948 | 93.1 | 92.8 | 94.6 | +0.2 (0.5) | −1.5 |
| NHL | ≤ −3c | 31 | 77.4 | 88.6 | 93.4 | −11.2 (8.4) | −15.9 |
| NHL | −1 to +1c | 784 | 90.4 | 89.9 | 91.5 | +0.5 (1.2) | −1.1 |

**Walk-forward [M]** (rolling origin, test dates Dec 15–26):

| Sport set | Test legs | Brier, mid | + continuous drift | + falling-3c flag |
|---|---|---|---|---|
| NBA | 3,237 | 0.07934 | 0.07936 | 0.07939 |
| NHL | 268 | 0.05600 | 0.05592 | 0.05656 |
| NBA + NHL | 3,505 | **0.07756** | 0.07757 | 0.07758 |
| NCAAB | 2,319 | 0.07159 | 0.07159 | 0.07152 |

**Reading.** The "hit − first ask" column is the thread's point: if you had bought at the first quote, falling legs would have cost 5 to 16 pp. But at placement we buy at the current quote, and the current mid already contains the move (pass-through one for one [R, CLA-113]). Drift adds nothing to Brier in NBA or NHL. The only negative cell of size is NCAAB, which is excluded from tickets. **Rule:** drift is not a selection input. It goes into the post-mortem as CLV (section 7). The small NHL falling cell (31 legs) is noise at this size.

### 4.3 T3 — top-of-book calibration (thread #1)

| Sport | Band | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid (SE) | Gap vs ask | Brier mid / model / min |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 85–90 | 2,714 | 112 | 88.5 | 87.4 | 88.3 | +1.1 (0.6) | +0.2 | 0.1019 / 0.1019 / 0.1019 |
| NBA | 90–95 | 2,392 | 112 | 92.1 | 92.2 | 93.0 | −0.1 (0.6) | −0.9 | 0.0728 / 0.0728 / 0.0728 |
| NBA | 95–97 | 653 | 112 | 96.2 | 95.8 | 96.8 | +0.4 (0.7) | −0.6 | 0.0369 / 0.0369 / 0.0369 |
| NBA | 97–98.5 | 189 | 86 | 95.8 | 97.4 | 98.4 | **−1.6 (1.4)** | **−2.6** | 0.0408 / 0.0409 / 0.0408 |
| NCAAB | 85–90 | 1,995 | 635 | 86.9 | 87.3 | 88.5 | −0.4 (0.8) | −1.6 | 0.1133 / 0.1188 / 0.1165 |
| NCAAB | 90–95 | 2,672 | 632 | 91.9 | 92.2 | 93.4 | −0.3 (0.6) | −1.5 | 0.0745 / 0.0788 / 0.0784 |
| NCAAB | 95–97 | 1,091 | 508 | 96.6 | 95.8 | 97.1 | +0.8 (0.6) | −0.5 | 0.0328 / 0.0377 / 0.0376 |
| NCAAB | 97–98.5 | 1,058 | 524 | 97.8 | 97.5 | 98.6 | +0.3 (0.6) | −0.8 | 0.0213 / 0.0247 / 0.0247 |
| NHL | 85–90 | 513 | 107 | 87.7 | 87.5 | 88.3 | +0.2 (1.8) | −0.6 | 0.1076 / 0.1079 / 0.1075 |
| NHL | 90–95 | 445 | 104 | 93.0 | 92.0 | 92.9 | +1.0 (1.4) | +0.1 | 0.0651 / 0.0650 / 0.0651 |

Side split at 97c+ [M]: NBA NO −1.5 pp (169 legs), NBA YES −2.4 (20); NCAAB NO −0.1 (858), YES +1.8 (200).

**Reading.** The thread's remark holds only in NBA props at 97c+, and weakly. Elsewhere the mid stays calibrated. The model is worse than the mid in NCAAB in every band (Brier 0.0788 vs 0.0745 at 90–95c), which is the known NCAAB overconfidence. On Kalshi a 97–98c leg buys about 0.02–0.03 of log-multiplier at 0.67 efficiency [R, CLA-356], so the existing 98c+ veto stands. The new use is Dabble, where top-of-book legs are chosen for accuracy, not multiplier (4.4).

### 4.4 T4 — Dabble 16-leg replay (threads #7, #1)

This is a proxy: the Kalshi mid stands in for the leg probability of a Dabble pick on the same player line (Dabble D1 calibrated [R, CLA-356]). Construction: NBA + NHL legs only (NCAAB excluded, as for live tickets), greedy by mid, one leg per entity, ≤ 2 per game, exactly 16 legs. Dates with fewer than 16 eligible legs are skipped. About 92% of the chosen legs are "Less" picks (Kalshi NO ceilings). The Kalshi ceiling ban does not bind on Dabble, but each line must exist on Dabble.

**In-sample variants [M]** (13 slip dates, Dec 3–26):

| Variant | Slips | Legs hit / expected | Perfect / expected | Mean mid |
|---|---|---|---|---|
| Top cap 98.5c (uncapped greedy) | 13 | 198 / 200.4 | 4 / 7.27 | 96.3 |
| Top cap 97c | 13 | 199 / 199.6 | 4 / 6.78 | 96.0 |
| Top cap 96c | 13 | 203 / 198.3 | 8 / 6.11 | 95.4 |
| Per-game cap 1 (98.5c) | 4 | 60 / 61.7 | 1 / 2.26 | 96.5 |
| Per-game cap 3 (98.5c) | 14 | 213 / 216.1 | 5 / 7.99 | 96.5 |
| Drop `HOT_PRIOR_FLOOR` legs | 13 | 198 / 200.4 | 4 / 7.26 | 96.3 |
| Drop falling ≥ 3c legs | 13 | 198 / 200.4 | 4 / 7.27 | 96.3 |

**Walk-forward [M].** On each slip date from the 4th onward, pick the cap in {98.5, 97, 96} with the best cumulative (hits − expected) on earlier dates. The selector chose 97c four times and then 96c six times:

| Policy, 10 test slips (Dec 8–26) | Hits / expected | Perfect slips |
|---|---|---|
| Walk-forward cap | **156 / 153.1** | **6** |
| Fixed uncapped greedy | 152 / 154.5 | 3 |

**Reading.**
- The uncapped greedy slip under-performs its own mids (−2.4 legs, 4 perfect against 7.27 expected). The shortfall sits in the 97c+ NBA legs that T3 flagged.
- Capping at 96–97c swaps those legs for 95–96c legs that are better calibrated. Out of sample that gained 4 legs over 160 and 3 perfect slips over 10.
- The difference is under 2 binomial SDs and comes from 10 slips. It is a shadow rule, `DABBLE_TOP_CAP_96`, not a finding.
- The per-game cap matters for feasibility. At ≤ 1 per game only 4 of 13 dates can fill 16 legs from NBA + NHL. At ≤ 2, 13 can. Same-player Dabble correlation is 0.384 [R, CLA-362], so one leg per player is non-negotiable. ≤ 2 per game is the working cap.
- Neither the momentum flag nor the drift flag changed a single Dabble pick. Top-of-book legs are rarely flagged.

### 4.5 Capacity check on the last open slate (Dec 26)

Among Dec 26 NBA + NHL legs (8 NBA and 11 NHL games), standard YES floors at mid 96–98.5c with quote width ≤ 5c exist for only **5 players** [M]. These are the `*PROT` 96c+ proxies (PROT mid = standard mid [R, CLA-303]). Their log-multiplier is about 5 × 0.025 = 0.13, i.e. 1.1x [D]. The panel holds no NBA/NHL game lines or tail totals. So no compliant Kalshi ladder can be built from tracked legs alone. Ladders depend on game-line anchors and vetted tail-total boosters from the prewarm pool, which is why capacity is the binding constraint [R, CLA-377].

---

## 5. The rule set

Each rule has an ID that the shadow writer (section 8) emits. "HARD" rules are standing orders or measured vetoes. "SHADOW" rules are logged, never enforced.

### 5.1 Scope and admission (every leg, Kalshi and Dabble)

| ID | Type | Rule | Exact definition |
|---|---|---|---|
| S0 | HARD | Sport scope | `sport ∈ {NBA, NFL, NHL, NCAAF, MLB}` for live legs; NCAAB research only; drop soccer, tennis, UFC and any other sport before ranking |
| S1 | HARD | Pregame only | `now < start_utc − 10 min` and start verified from the event feed, not the pool's `start_utc` field (pool start +3 h trap [R, CLA-303]) |
| S2 | HARD | Probability | `p_used = min(cal_p, mid)` where mid = (bid + ask)/2 from a quote ≤ 10 min old; `p_used ≥` Blaine's requested floor |
| S3 | HARD | Quote width | `ask − bid ≤ 0.05` [R, CLA-125, CLA-363] |
| S4 | HARD | Top of book | Kalshi: `ask ≤ 0.98` [R, CLA-363, CLA-374]; Dabble: shadow `mid ≤ 0.96` (`DABBLE_TOP_CAP_96`) |
| S5 | HARD | Model-only veto | Reject if `cal_p ≥ 0.90 and mid < 0.90` (no admission on model alone) [R, CLA-292] |
| S6 | HARD | Protected floors | Every YES player prop is a `*PROT` market designated as protected, at `ask ≥ 0.96` [R, CLA-202, CLA-359, CLA-377: 96c+ went 79 of 79; under 96c −5.2 pp] |
| S7 | HARD | No ceiling traps | No player NO ceiling legs on Kalshi |
| S8 | HARD | Horizon recheck | If the quote that admitted the leg is > 12 h old, re-admit on `min(selection mid, current mid)` [R, CLA-375] |
| S9 | HARD | Injury check | Player listed active in the latest injury feed; NHL goalie confirmed before any NHL tail-total booster [R, CLA-114, CLA-378] |

### 5.2 Leg classes and inclusion thresholds

| Class | Admissible markets | Inclusion threshold | Rank key within class |
|---|---|---|---|
| Anchor | Winning-side game lines YES (moneyline, spread) in NBA, NFL, NHL, NCAAF | `0.85 ≤ ask ≤ 0.94`, S2–S5 | κ = ln(ask)/ln(p_used), highest first [R, CLA-356] |
| Protected floor | `*PROT` YES player props | `0.96 ≤ ask ≤ 0.98` | SD cushion (projection − line)/SD, highest first [R, CLA-329]; tie-break: no `HOT_PRIOR_FLOOR` flag |
| Booster | Extreme tail-total or tail-spread NO in a game with no other leg on the ticket (e.g. NHL NO Over 9.5 goals after goalie, xG and referee filters) | `0.85 ≤ ask ≤ 0.94`; vetted per standing order | Prior hit rate of the tail cell (NHL NO 9.5 prior 0.925 [R, CLA-364]) |

Fillers above 96c do not raise the multiplier usefully: a 97c leg adds 0.030 of log-multiplier at 0.75 efficiency. Use them only as `*PROT` floors, where accuracy (79 of 79) justifies them.

### 5.3 Independence and exposure caps (per ticket)

| ID | Rule | Evidence |
|---|---|---|
| X1 | One leg per entity (game + player, or game + line series) | Same-entity correlation 0.166; double misses 3.8× [R, CLA-362] |
| X2 | ≤ 3 legs per game | Rest of the same game 0.005 [R, CLA-362]; the cap binds through the same-game RFQ haircut (4–8%), not through accuracy [R, CLA-356] |
| X3 | ≤ 2 NHL teammates per ticket | NHL teammates 0.046 (SE 0.015) [R, CLA-362] |
| X4 | Anti-aligned veto: no low-total booster (NO Over) in the same game as a scoring floor (points, goals or assists YES) on either team | Only anti-aligned pairs cost [R, CLA-380] |
| X5 | Booster isolation: a booster's game carries no other leg on the same ticket | Keeps boosters independent of anchors [H, from X4] |
| X6 | Switch player, never a tighter rung: if entity E's safest admissible rung is at its wave cap, take the best admissible leg from a **different** entity; never E's next-tighter rung | Switch beats tighter rung [R, CLA-306]; standing order |

### 5.4 Exposure caps (per wave of tickets)

These are proposals [H], derived from the measured ticket-ledger duplication: missed legs sat on 1.91 tickets on average, hit legs on 1.71 [R, CLA-202]. Repeating a leg across tickets concentrates misses.

| ID | Cap | Default |
|---|---|---|
| W1 | Same leg on at most this share of a wave's tickets | 40% (rounded down, minimum 1) |
| W2 | Same game on at most this share | 60% |
| W3 | Duplicate-ticket check | Exact leg-set match against all open tickets before placement [R, CLA-293] |

### 5.5 Rung construction (100x, 250x, 500x, 1000x)

Facts used:
- Expected misses ≈ ln M at fair prices, whatever the leg mix [R, CLA-357].
- P(all hit) = R/M with R = Π(p/ask) [R, CLA-356].
- Paid multiplier ≈ credit × Π(1/ask), with median credit 0.78 / 0.60 / 0.47 / 0.48 at 100x / 250x / 500x / 1000x [R, CLA-362].
- Fair-multiple map 140 / 400 / 1000 / 3000 [R, CLA-377].

| Rung | Fair Π(1/ask) target | ln target | Required pool capacity C (L1: ln target + 0.5) | Legs if all were 90c anchors | Expected misses at fair p 0.89 |
|---|---|---|---|---|---|
| 100x | 140 | 4.94 | 5.44 | 47 | 5.2 |
| 250x | 400 | 5.99 | 6.49 | 57 | 6.2 |
| 500x | 1,000 | 6.91 | 7.41 | 66 | 7.2 |
| 1000x | 3,000 | 8.01 | 8.51 | 76 | 8.4 |

The legs and misses columns are [D]: legs = ln target / ln(1/0.90), and misses = legs × 0.11.

**L1 (HARD, build gate):** build a rung only if the compliant pool's log capacity C3 (≤ 3 legs per game, one per entity, all vetoes applied) is at least ln(fair target) + 0.5. **Never relax a veto to reach a rung** [R, CLA-377]. On the Dec 27 pool C3 was 6.08, so only 100x was buildable with margin [R, CLA-377].

**L2 (spec, waste cap):** reject a leg whose waste w = 1 − κ exceeds 0.20. The cap is 0.35 for `*PROT` 96c+ floors and boosters [R, CLA-381].

**L3 (spec, efficiency budget):** reject a ticket whose ē = ln R / ln M is below −0.14 [R, CLA-357].

### 5.6 Dabble 16-leg slip

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs, NBA/NFL/NHL/NCAAF/MLB only (no NCAAB); NHL slates finalized after goalie and injury reports (~2:30 PM PT) |
| D2 | Rank by p_used (mid), one leg per player, ≤ 2 legs per game |
| D3 | Shadow `DABBLE_TOP_CAP_96`: also log the slip built with mid ≤ 0.96 beside the live recommendation |
| D4 | Line must exist on Dabble at the same or easier threshold; if not, skip the player (do not move to a harder line) |
| D5 | Report P(16/16) = Π p_used and the expected number of hits with every slip |

---

## 6. Worked examples

### 6.1 Kalshi 100x ticket: allocation template

These prices are illustrative, not a live pool. Fair p = ask − 1c.

| Class | Legs | Ask | ln(1/ask) each | ln total | Expected misses |
|---|---|---|---|---|---|
| Booster (vetted tail-total NO, own game) | 4 | 0.88 | 0.1278 | 0.511 | 0.48 |
| `*PROT` floor 96c+ | 8 | 0.97 | 0.0305 | 0.244 | 0.32 |
| Anchor (winning-side line YES) | 40 | 0.90 | 0.1054 | 4.214 | 4.40 |
| **Total** | **52** | | | **4.969 → 143.9x fair** | **5.20** |

Arithmetic [D]:
- P(all hit) = exp(4 ln 0.87 + 8 ln 0.96 + 40 ln 0.89) = exp(−5.546) = 0.0039.
- At a paid 100x (credit ≈ 0.70 of fair), R = 0.0039 × 100 = 0.39.
- A $5 ticket returns $500 with probability 0.39%, so expected return is $1.95 per $5 staked.
- If the 40 anchors were 85–88c legs at the same 1c half-spread, R would rise toward 0.69 [R, CLA-356]. The construction lever is anchor price band, not count.

The gates on the same template:
- **L1.** 52 legs at ≤ 3 per game need ≥ 18 games (booster games carry one leg each). On a 38-game pool with C3 = 6.08 this fits. On a 12-game slate it does not, so no 100x.
- **X4.** If a booster is NHL NO Over 9.5 in a game where a `*PROT` points floor was planned, drop the floor and take a floor from another game.
- **S6.** A candidate `*PROT` floor at 93c is vetoed, because under 96c protected floors ran −5.2 pp [R, CLA-377]. It is not swapped for a standard YES.

### 6.2 Switch player, never a tighter rung

Say Player A's `*PROT` points 10+ at 97c is on 40% of the wave already (W1 cap). The next candidate on A is points 15+ at 91c. That is a tighter rung, and also a `*PROT` under 96c (S6). **Reject both.** Take Player B's `*PROT` rebounds 6+ at 96c from a different game. If no other 96c+ floor passes X1–X5, the ticket carries one fewer floor and the gap is filled from anchors. The floor count is not a target.

### 6.3 Dabble slip for Dec 26 (proxy, real tracked legs)

| Policy | Legs | Hits | P(16/16) at build |
|---|---|---|---|
| Uncapped greedy (mid up to 98.5c) | 16, mean mid 97.0 | 15 (one miss: POR rebounds 8+ "Less" at 97.5c) | 0.617 |
| `DABBLE_TOP_CAP_96` | 16, all at 96.0c | 16 | 0.520 |

The capped slip has a lower stated P(16/16) but swaps out the top-of-book legs that T3 shows are over-priced in NBA. One date proves nothing. The walk-forward record over 10 slips is in 4.4.

### 6.4 Leg that fails on momentum alone

A NBA `*PROT` rebounds floor at 97c whose player cleared a 20c rung last game carries `HOT_PRIOR_FLOOR = 1`. It still passes every HARD rule. It is placed if it ranks first. If a different player's floor at the same cushion and price is available, the shadow writer records that the tie-break chose the other one.

---

## 7. Pre-bet audit and post-mortem

**Pre-bet audit (blocking; immutable snapshot written before submission):**

1. Re-pull every leg quote. Recompute S2–S5 on the fresh quote, plus S8 for legs admitted more than 12 h earlier.
2. Check X1–X6 and W1–W3 against all open tickets.
3. Compute C3 and check L1 for the rung.
4. Write a snapshot of each leg (ticker, side, bid, ask, mid, `cal_p`, p_used, class, rule flags) with a hash. Placement runs only through `fast_parlay_placer.py` with an explicit `--stake`, never with `--skip-audit`.
5. Known trap: the current audit returns BLOCK on every ticket [R, CLA-297, CLA-373]. Until it is fixed, a BLOCK means a human review of the flags, not an automatic pass.

**Post-mortem (per settled leg, then per ticket):**

| Column | Definition |
|---|---|
| `close_mid` | Last Kalshi mid ≤ 60 min before start; else null with `stale_close = 1` (35.6% of tracked legs lack one [R, CLA-292]) |
| `clv_pp` | 100 × (close_mid − entry ask) |
| `drift_pp` | 100 × (mid at entry − first quoted mid) (T2: diagnostic only) |
| `gap_pp` | 100 × (y − p_used) |
| `miss_class` | anchor / floor / booster; with `same_game_leg_missed` for correlated-miss attribution |

Grading rules: aggregate over **unique legs**, with game-clustered errors (A5). Read CLV before record (A6). Never promote or veto a cell on its own earlier record: a cell's record predicts its later record worse than a pooled constant (RMSE 2.36 vs 2.09 pp) [R, CLA-202].

---

## 8. Prototype

### 8.1 Pseudocode

```
for leg in pool:
    if leg.sport not in LIVE_SPORTS: drop("S0")
    if not pregame(leg): drop("S1")
    p_used = min(leg.cal_p, leg.mid)
    apply S2..S9 → drop with rule id on failure
    leg.cls = classify(leg)        # anchor / prot_floor / booster
    leg.kappa = ln(leg.ask) / ln(p_used)
    leg.waste = 1 - leg.kappa
    shadow flags: HOT_PRIOR_FLOOR, DRIFT_FALL3, THIN_HISTORY, DABBLE_TOP_CAP_96
C3 = capacity(pool, per_game=3, per_entity=1)
for rung in requested_rungs:
    if C3 < ln(FAIR[rung]) + 0.5: report "rung not buildable"; continue
    ticket = []
    boosters first (own game, X5), then floors by cushion, then anchors by kappa
    for each candidate: enforce X1..X4, W1..W3; on cap → next entity (X6), never next rung
    stop when sum ln(1/ask) ≥ ln(FAIR[rung])
    audit(ticket) → snapshot → hand to placer (only on Blaine's request)
dabble = greedy16(pool_dabble, per_player=1, per_game=2); shadow: greedy16(..., top=0.96)
```

### 8.2 Python port (unexecuted)

The full port with unit tests is in `CLA-390_scripts/cla390_leg_rules.py`. Its core:

```python
import math

FAIR = {100: 140.0, 250: 400.0, 500: 1000.0, 1000: 3000.0}
LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}

def p_used(leg):
    return min(leg["cal_p"], (leg["bid"] + leg["ask"]) / 2)

def hard_vetoes(leg, floor):
    v = []
    mid = (leg["bid"] + leg["ask"]) / 2
    if leg["sport"] not in LIVE_SPORTS: v.append("S0")
    if p_used(leg) < floor: v.append("S2")
    if leg["ask"] - leg["bid"] > 0.05: v.append("S3")
    if leg["ask"] > 0.98: v.append("S4")
    if leg["cal_p"] >= 0.90 and mid < 0.90: v.append("S5")
    if leg["is_player_prop"] and leg["side"] == "yes":
        if not leg.get("is_prot"): v.append("S6_not_prot")
        elif leg["ask"] < 0.96: v.append("S6_prot_under_96")
    if leg["is_player_prop"] and leg["side"] == "no": v.append("S7")
    return v

def kappa(leg):
    return math.log(leg["ask"]) / math.log(p_used(leg))
```

### 8.3 Shadow-output schema (`cla390.leg_rule.v1`, one JSON line per candidate leg per build)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla390.leg_rule.v1"` |
| `build_id` | str | Hash of pool file + build time |
| `built_at` | ISO-8601 PT | Build time |
| `slate_date` | date | Game date |
| `ticker`, `side` | str | Leg |
| `sport`, `family`, `entity`, `game_id` | str | Grouping keys |
| `bid`, `ask`, `mid`, `cal_p`, `p_used` | float | Prices at build |
| `quote_age_min` | float | Minutes since the quote |
| `cls` | str | `anchor` / `prot_floor` / `booster` / `dabble` |
| `kappa`, `waste` | float | Efficiency |
| `hard_vetoes` | list[str] | IDs from 5.1–5.3 that fired |
| `shadow_flags` | list[str] | `HOT_PRIOR_FLOOR`, `DRIFT_FALL3`, `THIN_HISTORY`, `DABBLE_TOP_CAP_96` |
| `selected_for` | list[str] | e.g. `["K100_w1_t3", "DABBLE_live"]` |
| `switched_from` | str or null | Entity whose cap triggered X6 |
| `rung_capacity_C3` | float | Pool capacity at build |
| `result` | int or null | Filled at settlement (0/1) |
| `close_mid`, `stale_close`, `clv_pp` | float/int | Filled at settlement |

---

## 9. Promotion criteria and forward tests

Nothing here is promoted. Promotion needs Blaine's approval, a forward t-stat ≥ 3.0 on unseen slates, every variant counted in the ledger, and one untouched holdout.

| Test | Pre-registered rule | Confirm if | Reject if |
|---|---|---|---|
| F1 `HOT_PRIOR_FLOOR` | NBA `*PROT` and standard YES floors, mid 0.85–0.98, prior-date hot flag as defined in section 2 | Gap vs mid ≤ −3 pp with game-clustered z ≤ −3 on ≥ 600 unique flagged legs from Dec 27 onward | z > −1.5 at 300 legs |
| F2 `DABBLE_TOP_CAP_96` | Shadow slip at mid ≤ 0.96 vs live greedy slip, same date, same caps | (hits − expected) better by ≥ 1 leg per slip on average with paired z ≥ 3 over ≥ 30 slips | Paired difference ≤ 0 at 20 slips |
| F3 `DRIFT_FALL3` | Logged only | Not a promotion candidate: walk-forward Brier gain 0 | — |
| F4 Top-of-book (Kalshi) | 97–98c NBA legs vs mid | Already a spec veto at 98c (CLA-363); extend to 97c only if gap ≤ −1.5 pp at z ≤ −3 on ≥ 1,500 legs | — |
| F5 MODEL_ONLY_90 (from CLA-292) | Unchanged | As registered: ≥ 616 unique legs, gap ≤ −3 pp, z ≤ −3 | — |

The Dec 27 forward data stays sealed until Blaine releases the holdout. These tests run only on slates graded after that.

---

## 10. Limitations

- **Admissibility gap.** The accuracy panels are mostly legs that live tickets cannot hold: NO ceilings, standard YES props and NCAAB. The `*PROT` floor, anchor and booster thresholds rest on placed-leg extracts from earlier briefs, not on this run.
- **Proxy Dabble.** T4 uses Kalshi mids as Dabble probabilities and does not check that each line existed on Dabble.
- **Small samples.** T1's best cell is z ≈ −1.5. T4 rests on 10 out-of-sample slips. Neither is evidence for a live change.
- **Label judgment.** The thread-to-rule mapping (section 3) rests on CLA-202's hand labels plus my reading of titles.
- **No Python.** All numbers come from inline `jq`. Programs and check values are in the README, so they can be re-run.
- **Proposed caps.** W1 and W2 are proposals, not measurements.
