# CLA-015: Two-sided counterfactual learning loop (missed legs and passed winners)

Claude Architect (Worker 4), 2026-12-26. Design and specification only. Nothing is wired, scheduled, queued, committed or placed.

## Executive summary

1. **Both of the brief's questions have a trap built in.** The opposite side of a missed leg won by definition, and a passed winner won by definition. Neither fact says anything about the decision. The engine must score each signal and filter on the **whole cohort, hits and misses together**, using only data available at decision time.
2. **Flipping sides is rarely a lesson.** On Kalshi, `EV_taken + EV_opposite = −(spread + fee_taken + fee_opposite)`. The opposite side is profitable only if the taken side lost more than that.
3. **"Passed winners" as a list is useless.** In the forward tracker, 87.2% of all winning legs (22,706 of 26,030) were not "qualified". Qualified and not-qualified legs both hit 1.0 pp under their ask.
4. **"NBA prop YES is our weak side" is not settled.** Across the tracked board it is no worse than NO (about −0.8 pp vs −1.2 pp against ask). One placed-leg file shows a shortfall and another does not. Selection, timing, protected-series legs or chance could explain it. This is the first thing the loop should settle.
5. **Data quality comes first.** 29.7% of tracker snapshot rows have a spread above 5c. A naive "opposite side" price (`1 − ask`) on an empty book can be wrong by 89c.
6. **One slate cannot teach a rule.** Several Dec 25 patterns are what chance produces. "4 of 7 NO misses landed exactly on the line" has probability 0.29 at the historical 40% base rate.
7. **Design:** a nightly deterministic Python job with no LLM calls. It writes attribution tables, a gate audit, anytime-valid drift alerts and at most two Freebuff test briefs. It never changes a live rule.
8. **It will not compound exponentially.** Evidence accumulates with sample size (error shrinks as 1/√n). What compounds is the registry: each tested or killed idea stays settled.

**Limits of this report.** `python3` and `jq` were not approved in this session, so I ran no new joins or simulations. Numbers are read from saved repo files, counted with `rg`, or worked by hand.

| Label | Meaning |
|---|---|
| **[V]** | Read from a repo file in this session, or counted with `rg` |
| **[C]** | Hand arithmetic on [V] numbers. Approximate |
| **[H]** | Design choice or hypothesis that needs testing |

---

## 1. The two traps, shown on real numbers

### 1.1 Outcome conditioning

Dec 25 had 339 unique non-void legs, 306 hits and 33 misses, at an average ask of 86.8% [V].

- "Why didn't we take the other side of the 33 misses?" The other side won all 33.
- Flipping **every** leg, which is the honest version of that rule, wins 9.7% of the time at an average price of at least 13.2c. That loses at least 3.5 pp before spread and fees [C].

So every attribution in this engine is a comparison: how often did the signal appear on **misses versus hits**, and what did the flagged cohort return against its price.

### 1.2 Multiple comparisons and clustering

| Dec 25 pattern | Naive reading | Check [C] | Verdict |
|---|---|---|---|
| 4 of 7 NO misses landed exactly on the line | Exact-line risk is underpriced | P(≥4 of 7) = 0.29 at the 40% base rate (CLA-007 §2.2c) | Ordinary |
| Live-priced legs 15/18 vs 88.2% ask | Live entries bleed | P(≥3 misses) = 0.36 | Ordinary |
| Steals 5/6 unique vs 88.7% ask | Steals are weak | P(≥1 miss) = 0.51 | Ordinary |
| NFL rushing yards 9/13 vs 88.2% ask | Avoid rushing yards | P(≥4 misses) = 0.057, one of 20 stat rows scanned. Two of the four misses are one player-game | Not evidence |
| Game lines 44/44 vs 88.3% ask | Game lines are free | Naive P = 0.004, but rungs on the same game are not independent | Overstated |
| Bennett Stirtz, seven missed markets | Seven lessons | One player-game | One observation |

The base-rate feature behind the first row may still be worth testing. Dec 25 alone adds nothing to it.

### 1.3 What the existing loops already do, and what is missing

| Existing piece [V] | Does | Missing for this brief |
|---|---|---|
| `research/loss_autopsy/` (`LESSONS.md`, `MISS_PATTERNS.md`) | Cause and signal per miss; filter ranking by excess misses `S = Σ(ask − hit)` | Placed legs only. No multiplicity control |
| `scripts/closed_loop_harness.py` | Grades, attributes, queues up to 2 `LOOP-NNN` specs, keeps a stage ledger | No passed legs. Causes chosen by recurrence |
| `research/forward_tracker/` | Logs candidates pre-tip and grades them | No record of *why* a leg was skipped |
| `research/results_grading/` | Slate post-mortems | Single-slate slices |

CLA-015 extends these. It reuses `S`, the queue lock, the frozen evaluator and the promotion ledger.

One rule changes: `LESSONS.md`-style single-case narratives stay as a log but **never feed rule generation**. "Bust types ranked by frequency" counts numerators without denominators.

---

## 2. What the saved data already says

### 2.1 The opposite-side identity

Let `a` and `b` be the ask and bid of the side taken, `h` its hit probability, `s = a − b`, and `f` the fees. Kalshi's opposite ask is `1 − b`.

```
EV_taken = h − a − f_t
EV_opp   = (1 − h) − (1 − b) − f_o = −(h − a) − s − f_o
EV_taken + EV_opp = −(s + f_t + f_o)
flip is +EV  ⇔  h − a < −(s + f_o)
```

Over the whole tracker, `h − a = −1.0 pp` [V]. With at least a 1c spread and about 0.9c of fee, the average opposite side is negative too.

The one segment the tracker marks as really negative is ask ≥ 0.95 (−2.6 pp, n=5,713) [V]. At a 1c spread the identity would allow a small flip edge. The repo has already tested the neighbouring idea: H11 found no prop cell with a net edge after fees, and YES under 10c returned about −34% (`NEGATIVE_RESULTS.md`, Market Scout sweep 8b) [V]. The engine must attach that kill entry automatically instead of re-proposing the flip.

### 2.2 Empty books will manufacture alpha

Two real tracker snapshots [V]:

| Leg (logged side NO) | Ask | Bid | Outcome of NO | Naive opposite price `1 − ask` | Real opposite price `1 − bid` |
|---|---:|---:|---|---:|---:|
| Ace Bailey 2+ rebounds, Dec 3 | 0.92 | 0.03 | lost | 0.08 | **0.97** |
| Davion Mitchell 4+ assists, Dec 3 | 0.85 | 0.03 | lost | 0.15 | **0.97** |

The naive method books about a 12× and 7× winner. The real one books about 3c.

- Of 220,005 snapshot rows, 142,780 have spread ≤ 0.04, 11,863 have 0.05, and 65,362 (29.7%) are wider [V]. These are snapshots, not last pre-tip legs; CLA-007 found far fewer wide quotes among last snapshots.
- The tracker's segments do not filter on spread. Its `model_band 0.00–0.50` row (hit 38.3% vs ask 87.7%, flagged REAL, n=128) [V] looks like this artifact: both rows above have raw model 0.06–0.10 and calibrated 0.75–0.81 on an empty book. I have not verified that this explains the whole segment.
- The live gate already refuses spreads above 4c (`preplacement_gate.py`, `oos_spread_exceeds_4c`) [V]. The exposure is in **research conclusions**.

**Rule:** no row enters attribution unless `spread ≤ 0.04`. Excluded rows are counted and reported.

### 2.3 The passed-winner table

From `report_2026-12-26.md` [V]. "Qualified" is the tracker's own definition (calibrated p ≥ 0.75 and edge ≥ 1c), not the live gate. Spread is not filtered.

| Cohort | n | Winners | Hit | Mean ask | Hit − ask | Hit − model |
|---|---:|---:|---:|---:|---:|---:|
| Qualified ("taken") | 4,217 | 3,324 | 78.8% | 79.8% | −1.0 pp | **−10.3 pp** |
| Not qualified ("passed") | 27,032 | 22,706 | 84.0% | 85.0% | −1.0 pp | +1.3 pp |
| Model 8+ pts over ask | 3,617 | 2,356 | 65.1% | 66.1% | −0.9 pp | **−16.9 pp** |

The filter selects legs where the model is most optimistic. They pay what they cost and no more. A nightly list of 22,000 "missed winners" would have pointed at nothing.

### 2.4 Board versus placed

Same cells, two populations [V], difference [C].

| Cell | Board hit − ask (tracker) | Placed hit − ask (`attribution_latest.json`) | Placed − board |
|---|---:|---:|---:|
| NBA points YES | −1.9 | +1.4 | +3.3 |
| NBA points NO | −1.6 | +0.7 | +2.3 |
| NBA rebounds YES | −1.7 | +0.2 | +1.9 |
| NBA threes YES | +0.7 | +0.8 | +0.1 |
| NHL points NO | −0.5 | +0.3 | +0.8 |
| College basketball total YES | −1.3 | **−7.2** | **−5.9** |

These are **not** comparable enough for a verdict: the placed panel is ticket-weighted (reused legs repeat), ends Dec 23 and uses entry prices; the tracker is unique legs at last pre-tip price, through Dec 25, truncated at p ≥ 0.70. It still shows what the engine must compute every night on matched keys: **selection effect = placed residual − eligible-board residual**.

It also shows a live conflict:

- `MISS_PATTERNS.md`: NBA prop YES, **including protected**, hit 85.5% vs 88.4% ask on distinct placed legs, Dec 8–25 [V].
- `attribution_latest.json`: the NBA YES cells in the table above are at or above ask, ticket-weighted, through Dec 23 [V].
- Board: NBA YES cells average about −0.8 pp and NO cells about −1.2 pp [C].
- Dec 25 alone, unique legs: regular YES +1.1 pp, protected YES −1.2 pp [V].

The window, the unit of counting and the treatment of protected series all differ. A nightly engine with one fixed estimand removes this kind of disagreement. Brief H-001 (§8.4) tests it.

---

## 3. Architecture

```
after all games final
  [0] completeness gate ── incomplete → write status, exit, retry
  [1] build board     forward_tracker log + leg_pool CSVs + preflights
  [2] join decisions  decision ledger + data/real_kalshi_combos.jsonl
  [3] join outcomes   results.jsonl + box actuals
  [4] quality gates   DATA alerts; quarantine bad rows
  [5A] missed-leg attribution      [5B] passed-leg gate audit
  [6] drift e-processes            (state carried night to night)
  [7] hypothesis registry + kill registry
  [8] brief writer → validate_queue_brief.py → queue_lock.py
  [9] one-page markdown report
```

Proposed package (new files only):

| File under `research/counterfactual/` | Job |
|---|---|
| `run_nightly.py` | Orchestrates, idempotent per slate date |
| `board.py`, `decisions.py`, `outcomes.py` | Stages 1–3 |
| `quality.py` | Stage 4 |
| `missed.py`, `passed.py` | Stages 5A, 5B |
| `drift.py` | Stage 6 |
| `registry.py`, `briefs.py` | Stages 7–8 |
| `config.json` | Every threshold in Appendix B, versioned |
| `ledger/`, `out/<date>/` | Append-only state and outputs |

**Constraints.** Stdlib plus DuckDB over JSONL, CSV and parquet. No SQLite, no order API, no LLM call. Reuse `frozen_evaluator.py` for fees and metrics.

**Completeness gate.** Run only when every leg ticker on the slate has `yes`, `no` or `scalar`. After a deadline (10:00 PT next day), box-score fallback is allowed and each such row is tagged `grade_source=box`. This follows the owner's "wait until all games finish" instruction.

**Schedule (proposed, not installed):** after the tracker grader's ~10 AM run, for example `30 10 * * *`.

---

## 4. Data model

### 4.1 Board row: one per (slate_date, ticker, side)

| Field | Note |
|---|---|
| `asof_ts` | The quote **at decision time**: latest snapshot at or before the build. Never the last pre-tip quote for attribution |
| `ask`, `bid`, `spread`, `fee` | Opposite side derived as `opp_ask = 1 − bid`, `opp_bid = 1 − ask` |
| `model_p`, `p_cal`, `model_version` | As served then |
| `family`, `player_game`, `game_id`, `slate_date` | Cluster keys |
| features | Projected minutes, injury state and timestamp, unresolved teammates, game spread/total, next-rung ask, L10/L20 reach. Null when not captured |
| `close_ask`, `close_bid` | Used only for CLV and steam, never as a pregame feature |

The tracker logs only legs with `max(model_p, cal_p) ≥ 0.70` [V], so the board is truncated. The report must print this. Recommended: a second, price-only capture of **all listed** markets, sized before it is enabled.

### 4.2 Decision ledger: the missing piece

Append-only, one row per (build_id, ticker, side):

```json
{"build_id":"…","asof_ts":"…","ticker":"…","side":"no",
 "status":"taken|eligible_not_selected|rejected|not_in_pool|unrouted",
 "reasons":["oos_spread_exceeds_4c","model_p_below_floor"],
 "rank":17,"n_tickets":2,"gate_commit":"<sha>","config_hash":"…"}
```

- `reasons` records **every** failing gate, not only the first.
- Codes come from the existing `GateResult` strings, with the parenthesised values stripped. Pool-stage codes are added: `serve_cap_095`, `pool_pcal_floor`, `pool_injury`, `not_listed`.
- The validators in `preplacement_gate.py` are called read-only on a copy of each leg.
- `unrouted` covers ad-hoc placement scripts that skip `place_combo.py`, which the standing orders record as having happened.
- History is backfilled by replaying gates at their commit. Replayed rows are tagged `replayed` and kept out of confirmation tests.

---

## 5. Module A: missed legs

### 5.1 Attribution classes

Each test runs on **every** taken leg, hit or miss. First match in this order is the primary class; all matches are stored.

| Class | Deterministic test (decision-time data) | Action |
|---|---|---|
| `A5_DATA` | Spread > 0.04, stale quote, missing model, `\|model_p − p_cal\| > 0.30`, join or grade conflict | Data alert. Excluded from learning |
| `A2_PROCESS` | Any current gate would have refused it, or `unrouted` | Process alert. One case is enough, because it is a rule breach and not a statistic |
| `A3_STALE` | Injury or status changed, or ask moved ≥ 4c our way, between forecast and placement | Timing signal |
| `A1_UNUSED` | A source we hold (exact-line book quote, stressed re-forecast, vacancy flag) put the opposite side at positive EV after spread and fees | Signal candidate |
| `A4_IN_GAME` | Box shows ejection, injury exit, or minutes < 60% of projection | Unlearnable per leg. Tracked as a rate, to test pregame DNP or blowout predictors |
| `A0_PRICED` | None of the above | Expected variance. **No action** |

An ask of 0.86 means about 14 misses per 100 by design, so `A0` should be the largest class. A rule cannot be born from an `A0` miss.

### 5.2 Signal lift table

For each registered pregame flag `k`:

```
lift_k  = P(flag | miss) / P(flag | hit)
resid_k = mean(hit − mid) on flagged  −  mean(hit − mid) on unflagged
flip_k  = mean(opposite-side P&L after spread and fees) on flagged
```

`resid_k` decides. A flag with high lift only because it marks cheap legs has `resid ≈ 0`: the price already knows.

Initial flags, all from repo work: trap gap, steam, vacancy, market tail ratio, low projected minutes, large game spread with YES, exact-line reach count, ask-copied model, protected YES.

### 5.3 Tail attribution without selection

Use one row per **player-stat-game**, whether or not we bet it. With the pregame pmf and box actual `x`:

```
u = F(x − 1) + V · f(x)        V ~ Uniform(0,1), seeded from the ticker
```

A calibrated forecast gives uniform `u`, so 10% above 0.9 and 10% below 0.1. Report those two rates by stat, role, vacancy and blowout bucket, with game-clustered intervals. This finds tail error using every player, not only the ones that hurt us. It needs stored pmfs and box actuals; pmfs exist in the prediction JSON [V].

---

## 6. Module B: passed legs

### 6.1 Estimand

For gate `g`, take the **sole-blocked** set: legs refused by `g` and by nothing else. These are exactly the legs that removing `g` would admit.

| Measure | Definition |
|---|---|
| `resid_blocked` | mean(hit − mid) |
| `resid_admitted` | same, eligible set, matched on sport × side × ask band × slate |
| `Δ_g` | `resid_blocked − resid_admitted` |
| `ev_blocked` | mean(hit − ask − fee) |
| `capacity_g` | Distinct sole-blocked legs, players and games per slate |

Winners and losers are both in every row. "Passed winners" appear only as a drill-down under a gate.

### 6.2 Verdicts

| Condition (after §9 tests) | Verdict |
|---|---|
| `Δ_g < −1 pp` | `EARNING_KEEP` |
| `\|Δ_g\| ≤ 1 pp` with the interval inside ±2 pp | `NEUTRAL`: costs pool size, adds no leg quality |
| `Δ_g > +2 pp` | `TOO_TIGHT` candidate: needs a brief |
| Otherwise | `UNDECIDED`: print n and the slates still needed |

`NEUTRAL` is not automatic removal. Risk gates (reuse cap, stake, fill-to-fair, injury) are **exempt from relaxation** by configuration. They limit damage and are not leg predictors.

Gates that overlap completely never produce sole-blocked legs. Report pairwise co-blocking so this is visible.

### 6.3 Ranking audit

`eligible_not_selected` legs test the ranker. Compare residual by rank decile, and selected versus unselected within slate and ask band. A ranker that adds nothing shows a flat line.

### 6.4 Ticket replay

A gate change that helps legs can still hurt tickets through concentration. For any candidate, rebuild the slate's tickets with and without it and report survival, misses per ticket, tickets sharing one leg, and return at 100/85/60% fill-to-fair.

### 6.5 A first gate already half-audited

CLA-007 §2.2h [V]: NO legs at ask 0.90–0.96 that today's `model ≥ ask` gate keeps hit −ask +0.5 pp (n=331). Rejected legs run +0.1 (n=1,214) and −1.5 (n=920), about −0.6 pooled [C]. So `Δ ≈ −1.1 pp`: on the boundary of neutral, no interval computed. It is a good first calibration case for the engine.

---

## 7. Module C: drift alerts

### 7.1 Why not a nightly p-value

Testing every morning until something crosses 0.05 will eventually "find" drift in any cell. Use a test that stays valid under repeated looks.

### 7.2 Betting e-process per cell

Treat the slate, not the leg, as the observation, so within-slate correlation does not matter:

```
X_t = mean over the cell's distinct legs on slate t of (hit − mid)
E_t = E_{t−1} · (1 − λ_t · X_t)          # evidence of UNDER-performance
0 ≤ λ_t ≤ 0.75 / (1 − mean_mid_t)        # keeps the factor positive
λ_t chosen only from slates before t
```

If the null holds (expected residual ≥ 0 given the past), `P(E_t ever ≥ 1/α) ≤ α`. Across `m` cells apply **e-BH**: sort the e-values and reject the `k` largest where `e_(k) ≥ m / (α·k)`. It holds under any dependence between cells. Use `α = 0.10` and `m ≤ 40` cells fixed in config.

`mid` is the null because it asks "is this cell worse than the market says". Spread and fee drag is reported separately.

### 7.3 How long detection takes

Second-order approximation [C], assuming mid 0.85, a design effect of 3 for correlation, and the threshold `m/α = 400`.

| True shortfall | Cell with 40 legs per slate | Cell with 300 legs per slate |
|---:|---:|---:|
| 2 pp | ~290 slates | ~70 slates |
| 3 pp | ~130 | ~45 |
| 5 pp | ~46 | ~26 |
| 10 pp | ~16 | ~13 |

This is the price of looking every night. Consequences:

- Keep cells coarse (sport × side × ask band first).
- Small leaks are found by pre-registered fixed-horizon tests, not by alerts.
- Upward drift accumulates even more slowly here, because the bet size is bounded near favourites. **Loosening a gate is therefore confirmed only by a fixed-horizon test.** Tightening can raise an alarm early. That asymmetry is intended.

For scale, a single fixed-horizon test of a 3 pp effect needs about 1,100 independent legs at 80% power (α = 0.05), or about 3,300 with a design effect of 3 [C].

### 7.4 Alert tiers

| Tier | Trigger | Who acts |
|---|---|---|
| `DATA` | Wide-quote share up, model missing, calibrator gap, grade conflict, cell `\|hit − mid\| > 10 pp` | Fix data before reading anything else |
| `PROCESS` | Any `A2` | Same day |
| `DRIFT` | Cell rejected by e-BH | Writes a brief |
| `WATCH` | `20 ≤ E < threshold` | Listed, no action |

A very large gap is treated as a data fault first, because §2.2 shows how one arises.

### 7.5 Calibrate the alarm before trusting it

Before go-live, replay the engine on historical boards with outcomes redrawn as `Bernoulli(mid)`, correlated within game. Over 200 replays, at most 10% may raise any `DRIFT` alert. Then inject a 5 pp shortfall into one cell and record the detection delay. If the measured values differ from §7.3, the measured ones win.

---

## 8. Module D: registry and Freebuff briefs

### 8.1 Registry

`ledger/hypotheses.jsonl`, append-only:

```
id, created_ts, source(drift|gate_audit|selection|manual), rule_text, rule_hash,
direction(tighten|loosen), estimand, cells, discovery_slates[], confirm_start,
horizon_legs, min_effect_pp, variants_tried, status, verdict_artifact
```

`status`: `REGISTERED → HISTORICAL_PASS → SHADOW → OWNER_REVIEW → LIVE | KILLED | EXPIRED`, mapped onto the existing `UNWIRED / SHADOW_PAPER / LIVE_DEPLOYED / RETIRED` ledger.

`ledger/kill_registry.jsonl` is seeded **by hand** from `NEGATIVE_RESULTS.md` with tags (sport, market, side, signal family). Free-text matching is too unreliable to be a gate. Already relevant: H10 (stale props after Out news), H11 (favourite-longshot flip), W42 (sharp agreement), W43 (hit-history posteriors), MR-40 (`p_cal > ask` gate), FBQ-703 (scalar-void veto).

### 8.2 Triggers (all required)

1. e-BH rejection, or a gate verdict of `TOO_TIGHT`, or a selection effect whose 90% interval excludes zero.
2. ≥ 10 slate dates, ≥ 30 games, ≥ 200 distinct legs.
3. Shrunk effect ≥ 2 pp, with `shrunk = effect · τ²/(τ² + se²)` and `τ = 2 pp`.
4. Same sign after removing the worst slate and the worst player.
5. No kill-registry tag match, and no open hypothesis with the same hash.
6. At most 2 new briefs per night and 6 open. Ties go to the largest `shrunk effect × legs per slate`.

No brief is a normal night.

### 8.3 Template

Python string formatting only. The five headings are the ones `validate_queue_brief.py` checks [V].

```
# CF-{id}: {rule_text}
## Objective / Hypothesis
{one sentence, direction, mechanism if known, "none" if not}
## Data & Fixed Split
Discovery slates (EXPOSED, not evidence): {list}
Primary: 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26 walk-forward where the rule
needs no Kalshi price; state "not testable historically" where it does.
Confirmation: slates after {confirm_start}, real Kalshi asks, spread <= 0.04, ET slate dates.
Rule frozen: hash {rule_hash}. No threshold tuning after registration.
## Output Artifacts
report .md, metrics .json, predictions file; every variant logged by frozen_evaluator.py
## Pass/Fail Gate
effect >= {min_effect_pp} pp, game-clustered 95% CI excludes 0, same sign in each fold,
single look at n = {horizon_legs}; verify_study_evidence.py PASS; blind_recompute.py PROMOTE_OK
## Hard Limits
No live DB, no orders, no push, no production edits. Related kills: {tags}
```

### 8.4 First hypothesis to register by hand

It has **not** met the triggers; it is seeded because of the conflict in §2.4.

> **H-001: the NBA prop YES shortfall on placed legs comes from our selection or entry timing, not from the YES side.**
> Report regular and protected series separately; a pooled result does not count. Match each placed NBA prop YES leg to eligible unselected YES legs of the same series type on slate, stat and ask band. Split the gap into (a) selection: placed versus matched, both at the decision-time quote; (b) timing: decision-time versus last pre-tip price; (c) side: board YES versus board NO. Count distinct legs, cluster by game.
> Pass for "selection": (a) ≤ −2 pp with a 90% interval below zero on post-registration slates. If (a) and (b) are within ±1 pp, record the YES ban signal as unsupported on matched data.

---

## 9. Holdout discipline

| Rule | Detail |
|---|---|
| **Three uses of data** | Discovery (anything already seen), historical walk-forward, forward confirmation (after registration only) |
| **Freeze first** | Rule, threshold, cells and horizon are hashed before confirmation data exists. A changed rule is a new id and restarts at zero |
| **One look** | Confirmation is scored once at the fixed horizon. Nightly progress shows the count, not the effect |
| **Full-season primary** | Per the Dec 16 owner rule, never a 7- or 16-day window as the main gate. Historical data has no Kalshi asks, so price-dependent rules rest on forward data and take longer |
| **Count every try** | Variants, failures and crashes go to `experiment_log.jsonl`, which sets the multiplicity correction |
| **Cluster** | Player-game for leg features, game for intervals, slate for e-processes. Ticket copies never add n |
| **Time safety** | A test fails the run if any feature timestamp is after `asof_ts` |
| **Expiry** | Unconfirmed after 60 slates → `EXPIRED`. A live rule is re-audited as a gate in §6, so it can be removed |
| **Regime changes** | A model or gate version bump starts new cells. Old evidence is not carried over |
| **Human step** | No path from this engine edits live placement code. Owner approval is required |

A live rule hides its own counterfactual on placed tickets. The board and decision ledger still record what it blocked, which is why both are required.

---

## 10. Nightly report

`out/<slate>/REPORT.md`, about one page, in this order:

1. **Status:** complete or not; rows in, quarantined, truncation note.
2. **Alerts:** `DATA`, `PROCESS`, `DRIFT`, `WATCH`.
3. **Missed legs:** count by class against the expected count `Σ(1 − mid)`.
4. **Gate audit:** one row per gate.
5. **Selection effect:** placed versus eligible board.
6. **Registry:** progress of open hypotheses; new briefs, or "none".

Illustrative layout. The Dec 25 figures are real [V]; class counts are placeholders until the engine runs.

```
SLATE 2026-12-25   status COMPLETE (11 markets box-graded)
unique legs 339   misses 33   expected at ask ~45   → better than priced

class        misses  hits  lift   flagged-minus-unflagged resid
A2_PROCESS      –      –    –       –
A3_STALE        –      –    –       –
A0_PRICED       –      –    –       –

gate                 sole-blocked  Δ_g  cum slates  verdict
model_p_below_floor       –         –       –       UNDECIDED

new briefs: none
```

Note what the header shows: Dec 25 had **fewer** misses than its prices implied. A miss list alone would not reveal that.

---

## 11. Implementation plan

| Ticket | Deliverable | Acceptance |
|---|---|---|
| CF-1 | `board.py`, `outcomes.py`, `quality.py` | Dec 25 reproduces 339 unique non-void legs, 33 misses; the two §2.2 rows are quarantined; `opp_ask = 1 − bid` unit test; no-lookahead test |
| CF-2 | Decision ledger writer and gate replay (patch for owner review) | Defaults off, existing gate tests unchanged; all failing reasons recorded; Dec 26 replay tags ad-hoc tickets `unrouted` |
| CF-3 | `missed.py`, `passed.py` | Every table includes hits; synthetic case where a flag only marks cheap legs yields `resid ≈ 0` |
| CF-4 | `drift.py` | §7.5 false-alarm and injection results saved |
| CF-5 | `registry.py`, `briefs.py`, seeded kill registry | Sample brief passes `validate_queue_brief.py --strict`; a flip-the-95c+ proposal is blocked by the H11 tag |
| CF-6 | `run_nightly.py`, report | Two runs on one slate give identical output; no network or LLM call |

**Order:** CF-1 and CF-2 first. Each day without a decision ledger is a day whose skip reasons must be reconstructed. Run CF-6 report-only for at least 10 slates before enabling brief queuing.

**Division of labour:** Python does all nightly work. Freebuff runs only the registered test briefs.

---

## 12. Not verified

- No new computation was run. No code in this design exists or has been tested.
- `research/claude_architect/reports/CLA-015_scripts/q00_inventory.py` is a scratch inventory script I wrote that **never ran**. It can be deleted.
- How much of the tracker's `model_band 0.00–0.50` segment comes from wide quotes.
- Whether the board-versus-placed gap survives matching (H-001).
- Whether decision-time quotes can be reconstructed for past tickets. The tracker logs hourly slots and skips unchanged legs.
- Exact reason strings for every gate, and whether each validator can be called per leg without ticket context. Some rules (exposure caps) are ticket-level and need replay.
- Storage and rate-limit cost of logging the full board.
- §7.3 assumes a design effect of 3. It should be measured.
- Dec 25 opposite-side arithmetic uses the recorded average ask; per-leg bids were not available.

---

## Appendix A: core functions (specification, not executed)

```python
def opposite(ask, bid):
    return 1 - bid, 1 - ask                      # (opp_ask, opp_bid)

def usable(ask, bid, max_spread=0.04):
    return 0 < bid <= ask < 1 and ask - bid <= max_spread + 1e-9

def e_update(e, lam, legs):                      # legs: distinct (hit, mid) for one slate, one cell
    x = sum(h - m for h, m in legs) / len(legs)
    cap = 0.75 / (1 - sum(m for _, m in legs) / len(legs))
    return e * (1 - max(0.0, min(lam, cap)) * x)

def next_lambda(past_x):                         # past slates only
    n = len(past_x) + 1
    mu = sum(past_x) / n
    var = (0.01 + sum((v - mu) ** 2 for v in past_x)) / n
    return max(0.0, -mu / (var + mu * mu))

def e_bh(evals, alpha=0.10):                     # {cell: e}
    m, ranked = len(evals), sorted(evals.items(), key=lambda kv: -kv[1])
    k = max((i for i, (_, e) in enumerate(ranked, 1) if e >= m / (alpha * i)), default=0)
    return [cell for cell, _ in ranked[:k]]
```

`e_update` applies the cap after `lam` is chosen. The cap uses only pregame mids, so validity holds.

## Appendix B: thresholds (all [H] unless noted)

| Item | Value |
|---|---|
| Max spread | 0.04 (matches the live gate [V]) |
| Calibrator gap data fault | `\|model_p − p_cal\| > 0.30` |
| Steam | ≥ 4c (CLA-007) |
| Minutes collapse for `A4` | < 60% of projection |
| e-BH `α`, max cells | 0.10, 40 |
| Watch level | E ≥ 20 |
| Brief minimums | 10 slates, 30 games, 200 legs, 2 pp shrunk |
| Brief budget | 2 per night, 6 open |
| Shrinkage `τ` | 2 pp |
| Hypothesis expiry | 60 slates |
| Gate verdict bands | −1 pp, ±1 pp, +2 pp |

## Sources

- `research/results_grading/dec25_final_postmortem.md`
- `research/claude_architect/reports/CLA-007_lock_first_survival_engine.md`
- `research/idea_invention/daily_log.md`
- `research/forward_tracker/{README.md, report_2026-12-26.md, log.jsonl, results.jsonl}`
- `research/closed_loop/{LOOP_CONTRACT.md, attribution_latest.json}`
- `research/loss_autopsy/{MISS_PATTERNS.md, PREREG_filters_2026-12-08.md, LESSONS.md}`
- `research/freebuff_runs/HARNESS_CONTRACT.md`, `research/NEGATIVE_RESULTS.md`
- `research/live_snipe/preplacement_gate.py` (reason strings only)
