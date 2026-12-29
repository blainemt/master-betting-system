# CLA-056: Post-slate two-sided counterfactual automation

Claude Architect (Worker 6), 2026-12-26. Specification only. Nothing here is wired, scheduled, queued, committed or placed. No SQLite file was opened and no production file was edited.

This report turns the CLA-015 design into a nightly pipeline: what goes in, which jobs are generated for Freebuff and Claude workers, what each job must return, how the returns become ranked model-change proposals, and how each proposal is later scored against what actually happened. It also runs the two-sided analysis for real on the Dec 25 slate and on the Dec 1–25 placed-leg ledger, so the example outputs are actual numbers.

## Executive summary

1. **The pipeline has two layers.** A deterministic layer (zero tokens) answers both of Blaine's questions for 100% of legs with a reason code and a cohort table. An LLM layer (Freebuff nightly, Claude weekly) does the deep dives, but its output is treated as **candidate flags to test**, never as evidence. A flag only becomes a proposal after the deterministic layer scores it on hits and misses together.
2. **"Why didn't we take the opposite side" has a concrete answer on Dec 25.** For the 9 missed legs I could match to a clean board quote, the opposite side cost 13c to 36c. By our own model it was −5.5c to −15c on six of them, about zero on one, and positive on two. Those two were live entries that copied the ask (0.88 and 0.93) while a pregame model we held said 0.72 and 0.65. The lesson on the six is "pass", not "flip". The lesson on the two is a process fix.
3. **"Why did we pass on winners" cannot be answered from today's files.** The Dec 25 board had 615 passed legs: 508 winners and 107 losers, against 108.9 losers expected from the price. Passing cost nothing on average (hit − ask −0.45 pp). The only pass rule I could reconstruct (the tracker's `edge ≥ 1c`) also "blocks" all 64 legs we actually took, so it is not the rule the builder used. **The decision ledger from CLA-015 §4.2 is a hard prerequisite.**
4. **The board is too narrow.** Only 67 of the 342 unique legs placed on Dec 25 (19.6%) appear in the forward tracker. NFL, protected series, PRA, steals and game lines are not logged. Passed-winner analysis does not exist for those markets until capture widens.
5. **Ranking metric: expected survival lift at constant payout (ESL).** `ESL = exp(k · Δρ) − 1`, where `ρ = ln(hit rate / ask)` per leg, `Δρ` is the shrunk difference between replacement legs and the flagged cohort, and `k` is the number of affected legs per ticket. Long tickets amplify small leg effects: on the average 38.7-leg ticket, +1 pp of leg hit rate multiplies survival by 1.56.
6. **Real ranking, Dec 1–25 (4,626 priced distinct legs, 349 games).** Two cohorts reach the watch tier as weak: protected-YES NBA props (84.3% vs 88.5% ask, shrunk ESL +11.0% if replaced) and in-game entries (83.9% vs 87.2%, +7.3%). Two reach it as strong: NO props (88.5% vs 88.0%) and NO props on a line of 3 or less. None passes multiplicity control (best one-sided p = 0.043 against a threshold of 0.0083). The other eight, including "regular NBA YES", "model below ask", "ask-copied" and "low-minute YES", show nothing.
7. **Replaying tickets with a cohort removed cannot rank proposals.** Dropping the *best* cohort (NO props, +0.5 pp vs ask) "creates" 27 surviving tickets, more than dropping the worst (14). Shorter tickets always survive more. The replay is kept as a sanity check only.
8. **Feedback ledger.** Every proposal records its predicted lift before confirmation data exists and is scored once at a fixed horizon. Every worker is scored on how many of its flags were computable at decision time and how many survived testing. The ledger is what stops the same lesson being re-learned every week.
9. **Job volume is small if legs are clustered.** Dec 25 had 33 missed legs but 21 player-games. One dive per player-game, ordered by how many tickets the miss killed.

**Limits of this report.** `python3` and DuckDB were not approved in this session. All new numbers were computed with `jq` over repo JSONL files; the programs are in `CLA-056_scripts/README_queries.md`. I could not read parquet. No pipeline code exists or was run.

| Label | Meaning |
|---|---|
| **[V]** | Computed with `jq` in this session from a repo file, or read directly from one |
| **[C]** | Arithmetic on [V] numbers |
| **[H]** | Design choice or hypothesis that needs testing |

Terms used throughout:

- **Taken leg**: a (market, side) placed on at least one ticket. **Passed leg**: on the board, not placed.
- **Board**: every (market, side) we logged with a pre-tip quote.
- **Residual**: hit rate minus price. Stated each time whether the price is the ask or the mid.
- **Usable quote**: bid-ask spread of 4c or less (the live gate's own cut-off, CLA-015 §2.2).

---

## 1. What changes from CLA-015

| CLA-015 | CLA-056 |
|---|---|
| Nightly job has no LLM calls | Kept for everything that counts as evidence. LLM dives are added as a separate, budgeted stage whose output is hypothesis-only |
| Classes `A0`–`A5` for missed legs | Kept. A second axis is added: was the signal **missed, misread or underweighted** (Blaine's wording). Passed legs get their own `B` codes |
| Gate audit on sole-blocked legs | Kept. Shown here to be impossible without the decision ledger |
| Briefs ranked by `shrunk effect × legs per slate` | Replaced by expected survival lift, which is in ticket units |
| Hypothesis registry and kill registry | Kept. A feedback ledger is added that scores predictions and workers |
| No job spec for dives | Job types, templates, budgets, schema and validator specified |

---

## 2. A real run: Dec 25, and Dec 1–25

### 2.1 Inputs that exist today

| Input | File | What I found [V] |
|---|---|---|
| Graded tickets | `data/real_kalshi_combos.jsonl` | 1,927 rows. Mixed row types: 550 `settlement`, 169 `missed_legs_final_regrade`, fills, corrections. Placement rows carry per-leg `side_ask`, `side_bid`, `model_p`, `p_cal`, `has_model`, `live` |
| Leg grades summary | `research/results_grading/leg_grades_summary.json` | 534 tickets, 16,609 leg slots, 13,639 hits, 2,851 misses, 119 voids |
| Placed-leg ledger | `research/loss_autopsy/legs_all.jsonl` | 8,440 slots, 217 tickets, 20 slates. **213 of the 217 tickets lost**, so this is a loss-selected subset of the 534 |
| Board snapshots | `research/forward_tracker/log.jsonl` | 220,324 rows. NBA, NHL and NCAAB only. Kept only when `max(model_p, cal_p) ≥ 0.70` |
| Outcomes | `research/forward_tracker/results.jsonl` | 31,540 rows: ticker, `yes`/`no`/`scalar` |
| Slate post-mortem | `research/results_grading/dec25_final_postmortem.md` | 28 tickets, 849 slots, 342 unique legs, 33 unique misses |
| Causal tags | `research/loss_autopsy/legs_causal_tags.jsonl` | 849 rows, Dec 25 only, hits and misses |
| Decision ledger | none | Does not exist. Skip reasons are not recorded anywhere |

Two consequences for the spec:

- The pipeline must read the full graded-ticket source, not `legs_all.jsonl`. Conditioning on a lost ticket lowers leg hit rates. The bias is negligible at 38 legs and large for short tickets [C].
- The board must cover every market we place. On Dec 25, 67 of 342 placed unique legs matched a board row [V].

### 2.2 Side A: the missed legs we can price on both sides

The Dec 25 board (last pre-tip snapshot per leg) has 747 legs across 5 NBA games. 22 voided, 49 had a spread above 4c, and 679 are usable [V]. Ten missed taken legs match the board; one of them is quarantined for spread.

`opp_ask = 1 − bid`. `Model flip EV = (1 − model_p) − opp_ask − fee`, which is what our own number said the opposite side was worth at the last pre-tip quote.

| Missed leg (side taken) | Ask paid | Last pre-tip ask / bid | First ask | Raw model | Calibrated | Proj. min → actual | Opp. ask | Model flip EV |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bennett Stirtz 1+ threes YES | 0.81 | 0.80 / 0.79 | 0.85 | 0.857 | 0.807 | 22.7 → 18 | 0.21 | −7.8c |
| Bennett Stirtz 5+ points YES | 0.79 | 0.79 / 0.77 | 0.85 | 0.843 | 0.797 | 22.7 → 18 | 0.23 | −8.5c |
| Kenrich Williams 1+ threes YES | 0.76 | 0.76 / 0.75 | 0.75 | 0.791 | 0.764 | 26.0 → 28 | 0.25 | −5.5c |
| Kenrich Williams 5+ points YES | 0.84 | 0.84 / 0.82 | 0.85 | 0.871 | 0.844 | 26.0 → 28 | 0.18 | −6.1c |
| Aday Mara 2+ assists YES | 0.65 | 0.65 / 0.64 | 0.62 | 0.736 | 0.661 | 26.7 → 25 | 0.36 | −11.2c |
| Charles Bassey 5+ points YES | 0.76 | 0.74 / 0.73 | 0.76 | 0.866 | 0.756 | 21.2 → 5 | 0.27 | −15.0c |
| Derrick Jones Jr. 8+ rebounds NO | 0.85 (0.96 once) | 0.88 / 0.87 | 0.99 | 0.858 | 0.877 | 25.5 → 33 | 0.13 | +0.4c |
| Ziaire Williams 5+ points YES | 0.88 live | 0.78 / 0.75 | 0.81 | 0.722 | 0.772 | 21.4 → 19 | 0.25 | +1.5c |
| Jaylen Brown 4+ rebounds YES | 0.93 live | 0.78 / 0.74 | 0.80 | 0.653 | 0.764 | 30.9 → 26 | 0.26 | +7.3c |
| Bennett Stirtz 2+ rebounds YES | 0.66 | 0.72 / 0.59 | 0.71 | 0.693 | 0.717 | 22.7 → 18 | quarantined, spread 13c | n/a |

All values [V].

What the table says:

- **Six of nine: the opposite side was clearly negative by our own model.** There was no flip to take. On each of the six, the raw model was 3 to 11 points above the ask while the calibrated number was within about 1c of the ask. The raw number supplied the confidence; the calibrated number said there was no edge.
- **Two of nine: a model we held disagreed with the price we paid.** Ziaire Williams and Jaylen Brown were placed in-game at the live ask with `model_p` set equal to that ask. The pregame forecast for the same market was 16 and 28 points lower than the price paid. This is a **missed** signal in the strict sense: it existed in our files and was not in the decision row. The in-game state was different from pregame, so the pregame number is not a fair in-game price; the point is only that nothing checked.
- **One of nine: priced, and reused.** Derrick Jones Jr. 8+ rebounds NO was near fair at 0.85–0.88 and landed exactly on the line. On one ticket it was bought at 0.96 against a model of 0.858. It sat on 8 tickets.
- **Bassey** is the only minutes collapse (5 of 21 projected, 24%). Stirtz played 79% of projection, which is ordinary.

**Was this more misses than the price implied?** For the 64 usable taken legs, the mid-price implies 10.3 misses; there were 9 [C]. By side it splits sharply:

| Taken, usable | Legs | Misses expected at mid | Misses seen | Naive tail probability |
|---|---:|---:|---:|---:|
| YES | 22 | 4.4 | 8 | P(≥8) = 0.057 |
| NO | 42 | 5.9 | 1 | P(≤1) = 0.014 |
| All | 64 | 10.3 | 9 | ordinary |

Tail probabilities are [C], binomial at the mean mid, and too small because legs on one player are not independent: the 8 YES misses come from 6 players. One slate where YES ran cold and NO ran hot by about the same amount is not a side effect. §2.5 checks it on 16 slates.

**Flipping every taken leg** would have returned −3.7c per contract after spread and fee. Flipping the taken YES legs alone would have returned +14.3c on this one slate, and flipping the taken NO legs −13.1c [V]. The second number is the trap CLA-015 §1.1 describes: it is the same cold-YES night read twice.

### 2.3 Side B: the legs we passed

| Dec 25 board, usable quotes [V] | Legs | Winners | Losers | Hit | Mean ask | Hit − ask | EV after fee | Flip EV |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 679 | 563 | 116 | 82.9% | 83.2% | −0.3 pp | −1.2c | −2.2c |
| Taken | 64 | 55 | 9 | 85.9% | 84.7% | +1.2 pp | +0.3c | −3.7c |
| Passed | 615 | 508 | 107 | 82.6% | 83.1% | −0.5 pp | −1.4c | −2.1c |
| Passed, YES | 216 | 172 | 44 | 79.6% | 82.2% | −2.6 pp | −3.6c | +0.1c |
| Passed, NO | 399 | 336 | 63 | 84.2% | 83.5% | +0.7 pp | −0.2c | −3.2c |

- There were **508 passed winners**. There were also 107 passed losers, against 108.9 expected from the mid-price [C]. The passed set paid exactly what it cost.
- Selection effect on this slate (taken minus passed, against mid): +1.7 pp [V]. One slate, 4 to 5 games. Not evidence.

**Why did we pass?** I tried to rebuild a reason for each passed leg from the tracker's own fields at the last pre-tip snapshot:

| Reconstructed reason | Passed legs it fires on | Hit vs ask on those | Taken legs it also fires on (of 64) |
|---|---:|---:|---:|
| `cal_p − ask − fee < 1c` | 608 of 615 | 83.1% vs 83.4% | **64** |
| `model_p < 0.80` | 293 | 72.4% vs 76.3% (−4.0 pp) | 8 |
| `cal_p < 0.75` | 146 | 67.1% vs 69.9% (−2.7 pp) | 6 |
| `ask > 0.95` | 42 | 97.6% vs 97.0% | 2 |
| `ask < 0.70` | 42 | 54.8% vs 61.9% (−7.1 pp) | 2 |
| injury tag present | 36 (4 players) | 88.9% vs 83.4% | 0 |
| Blocked by the edge rule and nothing else | 253 | 90.9% vs 88.8% (+2.1 pp, +1.5c after fee) | n/a |

All [V]. Two findings:

1. **The reconstruction fails.** The tracker's edge rule fires on every leg we took. Whatever the builder used at decision time, it was not this rule at this quote. A post-hoc reason code is a guess, and the gate audit in CLA-015 §6 cannot run on guesses.
2. **The shape of a real finding is visible anyway.** 253 legs were blocked by the edge rule alone; 230 won. That is the `TOO_TIGHT` pattern. It is one slate and five games, so it goes to the registry as a discovery, not to anyone's rule file. The floors (`model_p < 0.80`, `cal_p < 0.75`, `ask < 0.70`) blocked legs that did worse than their price, which is the `EARNING_KEEP` pattern.

The same eligibility filter applied to both groups gives the matched comparison the nightly job should print:

| Proxy-eligible legs (`model_p ≥ 0.80`, `cal_p ≥ 0.75`, ask 0.70–0.95, no injury tag) [V] | Legs | Hit | Ask | Hit − ask |
|---|---:|---:|---:|---:|
| Taken YES | 15 | 73.3% | 83.9% | −10.5 pp |
| Passed YES | 85 | 88.2% | 88.8% | −0.6 pp |
| Taken NO | 38 | 97.4% | 87.2% | +10.2 pp |
| Passed NO | 168 | 92.3% | 88.7% | +3.5 pp |

The taken YES legs are 11 players in 2 games. This is the H-001 question from CLA-015 §8.4 (is our YES shortfall selection or side?) with one slate of data in it.

A passed winner and a passed loser from the same bucket show why single cases teach nothing [V]:

| Passed leg | Ask / bid | Raw model | Calibrated | Result |
|---|---:|---:|---:|---|
| Collin Sexton 20+ points NO | 0.84 / 0.83 | 0.950 | 0.854 | Won |
| Josh Hart 10+ rebounds NO | 0.79 / 0.77 | 0.874 | 0.801 | Lost |
| Giannis Antetokounmpo 8+ rebounds YES (regular series) | 0.88 / 0.87 | 0.940 | 0.888 | Lost |

The third row is the regular-series twin of the protected leg we put on 10 tickets. The board holds both; the pipeline must link twins so one event is not counted as a miss on one side and a "good pass" on the other.

### 2.4 Signal lift table, Dec 25 board

Every flag is computed from decision-time fields and scored on all 679 usable legs: 116 misses and 563 hits [V]. `Lift = P(flag | miss) / P(flag | hit)`. Residual is against mid.

| Flag | Legs | Lift | Residual, flagged | Residual, unflagged | Reading |
|---|---:|---:|---:|---:|---|
| Raw model 8+ pts over ask | 46 | 2.35 | +2.2 pp | +0.3 pp | High lift, no residual. The flag marks cheap legs (mean ask 0.66). The price already knows |
| Model 2+ pts under ask | 393 | 0.91 | −0.3 pp | +1.6 pp | Nothing |
| Ask fell 4c+ since first snapshot | 154 | 0.90 | +5.1 pp | −0.9 pp | Opposite to the "steam against us" story on this slate |
| Ask rose 4c+ | 13 | 1.46 | −0.9 pp | +0.5 pp | 13 legs |
| YES with projected minutes under 24 | 44 (21 players) | 1.82 | −3.6 pp | +0.8 pp | Candidate. Register and track |
| YES side | 238 | 1.36 | −3.2 pp | +2.4 pp | One slate; see §2.5 |

The first row is the reason lift alone is never used: a flag that appears on misses 2.35 times as often as on hits turns out to carry no information beyond the price.

### 2.5 Sixteen slates of placed legs

From `legs_all.jsonl`, distinct (slate, market, side) legs with a recorded ask [V]. Standard errors are clustered by game.

- All: 4,626 legs, 349 games, 16 slates. Hit 86.2% vs ask 86.9%. Residual −0.6 pp, SE 0.7 pp.
- Tickets: 217, averaging 38.7 legs and 5.5 misses. One ticket had zero misses, 21 had exactly one, 132 had five or more.

| Cohort (decision-time definition) | Legs | Games / slates | Hit | Ask | Residual | Residual of all other legs |
|---|---:|---:|---:|---:|---:|---:|
| NBA prop YES, protected series | 485 | 29 / 4 | 84.3% | 88.5% | −4.1 pp | −0.2 pp |
| Placed in-game | 491 | 58 / 7 | 83.9% | 87.2% | −3.3 pp | −0.3 pp |
| Game lines | 962 | 256 / 14 | 84.1% | 85.6% | −1.5 pp | −0.4 pp |
| Ask under 0.80 | 633 | 169 / 12 | 69.5% | 70.9% | −1.4 pp | −0.5 pp |
| Raw model 5+ pts over ask | 344 | 127 / 9 | 75.6% | 76.8% | −1.2 pp | −0.6 pp |
| No model (`model_p` null) | 1,725 | 167 / 8 | 86.0% | 87.2% | −1.1 pp | −0.3 pp |
| NBA prop YES, regular series | 733 | 90 / 14 | 84.6% | 85.3% | −0.7 pp | −0.6 pp |
| Model under ask | 1,297 | 191 / 11 | 89.4% | 89.4% | 0.0 pp | −0.9 pp |
| Prop NO | 2,344 | 144 / 14 | 88.5% | 88.0% | +0.5 pp | −1.8 pp |
| Ask-copied (`model_p` = ask) | 151 | 32 / 10 | 88.7% | 87.0% | +1.8 pp | −0.7 pp |
| YES with last-5 minutes under 22 | 65 | 35 / 10 | 75.4% | 73.5% | +1.9 pp | −0.7 pp |
| Prop NO with line of 3 or less | 135 | 25 / 3 | 93.3% | 90.2% | +3.1 pp | −0.7 pp |

Read against the Dec 25 takeaways:

- **"YES player props are the weak side"** holds for protected YES only. Regular NBA YES props are level with everything else over 14 slates. Excluding Dec 25, protected YES is still −4.3 pp (429 legs, 25 games), so Dec 25 is not driving it [V]. Protected legs exist on only four slates (Dec 21, 22, 23, 25).
- **"Ask-copied legs", "low-minute YES", "exact-line NO on low counts"** each ran *above* their price over the ledger. The Dec 25 misses in those groups were real; the groups are not bad.
- **A leg-level `model ≥ ask` gate** would have removed a cohort that hit its price exactly. This agrees with the standing MR-40 kill.

### 2.6 Ticket survival arithmetic

Using the ledger averages [C]:

| Quantity | Value |
|---|---:|
| Survival of a 38.7-leg ticket at 86.23% per leg | 0.325% |
| Survival implied by the asks (86.85%) | 0.429% |
| Ratio (survival edge `Λ`) | 0.76 |
| `Λ` at the ends of the ±1.96 SE range for the leg residual | 0.42 to 1.36 |
| Survival multiplier for +1 pp leg hit rate | ×1.56 |
| Survival of a 20-leg ticket at the same hit rate | 5.2% |
| Observed zero-miss tickets | 1 of 217 (0.46%) |

Two points follow. First, a ±1.3 pp uncertainty in the leg residual is a factor of three in ticket survival, so leg-level precision is what the loop must buy. Second, on a 39-leg ticket almost every loss has several missed legs; the question "which leg killed it" has a clean answer only for the 21 one-miss tickets.

---

## 3. Pipeline

```
after the 10:00 PT grader run, slate D
 S0  completeness gate            all legs yes/no/scalar, else exit and retry
 S1  normalize inputs             tickets, board, decisions, outcomes, box
 S2  quality gates                quarantine wide/stale/conflicting rows
 S3  dossiers                     one evidence pack per leg, both sides
 S4  deterministic attribution    class + signal status for 100% of legs
 S5  cohort engine                lift tables, gate audit, selection effect, drift
 S6  job generation               Freebuff dives (clustered, budgeted); Claude job if triggered
 ── workers run ──
 S7  validate worker output       schema, citations, decision-time check
 S8  flag intake                  new candidate flags → flag registry (status CANDIDATE)
 S9  aggregation                  proposals ranked by expected survival lift
 S10 feedback ledger update       score matured proposals and workers
 S11 report                       one page markdown + JSON
```

S0–S5 and S7–S11 are plain Python with DuckDB over JSONL, CSV and parquet. No SQLite, no order endpoint, no LLM. S6 only writes prompt files and queue entries. Stages are idempotent per slate date: a rerun overwrites `out/<slate>/` and appends nothing twice to a ledger (ledger rows carry a content hash).

Proposed layout (new files only; extends the CLA-015 package):

| Path under `research/counterfactual/` | Purpose |
|---|---|
| `run_nightly.py` | Orchestrator |
| `normalize.py`, `quality.py` | S1, S2 |
| `dossier.py` | S3 |
| `attribute.py` | S4 |
| `cohorts.py`, `drift.py` | S5 (CLA-015 §5–7) |
| `jobs.py`, `templates/` | S6 |
| `validate_output.py` | S7 |
| `aggregate.py` | S8, S9 |
| `ledger.py` | S10 |
| `config.json` | Thresholds, budgets, flag definitions, versioned |
| `ledger/*.jsonl` | Append-only state |
| `out/<slate>/` | Dossiers, attribution, tables, report |

---

## 4. Inputs and normalized schemas

### 4.1 Graded tickets → `ticket_legs`

One row per (ticket, leg slot). Built from placement rows joined to the latest settlement or regrade row per ticket.

| Field | Source | Note |
|---|---|---|
| `slate_date`, `ticket_id`, `tag`, `placer` | placement row | `placer` separates bot from manual |
| `stake`, `realized_result`, `pnl`, `cashed_out` | settlement and close rows | A cash-out is graded on its legs, not its P&L |
| `ticker`, `side`, `series`, `is_protected`, `is_game_line` | leg | |
| `side_ask`, `side_bid`, `model_p`, `p_cal`, `has_model`, `live` | leg at placement | The opposite side is `opp_ask = 1 − side_bid` |
| `placed_ts` | placement row | Decision time for this slot |
| `result` | Kalshi result, else box | `hit`, `miss`, `void`; `grade_source` recorded |
| `n_miss_ticket`, `kill_share` | derived | `kill_share = 1 / n_miss_ticket` on a missed slot, else 0 |

`kill_share` sums to 1 per dead ticket, so its total over a slate equals the number of tickets that had a miss. A leg with `n_miss_ticket = 1` is a **sole killer**.

Rules:

- Latest correction wins. Rows with `is_correction`, `supersedes_ref_id` or `corrects_ref_id` replace what they point to.
- Manual tickets are kept and labelled. They have no model fields, so they enter miss counts and not model attribution.
- A leg seen at several asks keeps every slot's own ask. Distinct-leg tables use the mean (the post-mortem's convention).

### 4.2 Board → `board`

One row per (slate, ticker, side, snapshot). Two derived views:

- `board_decision`: latest snapshot at or before each ticket build. Used for attribution.
- `board_close`: last pre-tip snapshot. Used only for closing-line value and steam.

Required additions, in priority order:

1. Every series we place: NFL, protected series, PRA, steals, blocks, game lines.
2. A price-only capture of all listed markets, without the `p ≥ 0.70` truncation (CLA-015 §4.1).
3. `twin_key`: links a protected market to its regular-series twin and links rungs of one player-stat ladder.

Accepted file forms: JSONL (tracker), CSV (pool exports), and markdown tables from post-mortems as a last resort. A markdown-sourced row is tagged `src=md` and never enters a confirmation test.

### 4.3 Decision ledger → `decisions`

As CLA-015 §4.2, one row per (build, ticker, side) with `status` and **every** failing reason. §2.3 is the evidence that it cannot be reconstructed afterwards. Token strings present in `research/live_snipe/preplacement_gate.py` include `model_p_below_floor`, `oos_spread_exceeds_4c`, `oos_ask_below_tier_floor`, `oos_mid_below_tier_floor`, `oos_empirical_hit_rate_below_tier`, `oos_calibration_bin_missing`, `oos_calibration_table_stale`, `oos_low_floor_banned`, `oos_negative_net_taker_roi`, `oos_nba_std_no_95_requires_mid_ge_94` and `fill_to_fair_below_floor` [V]. I matched strings only; which of them are emitted as reasons was not verified.

### 4.4 Outcomes and box

`outcomes`: ticker → `yes`/`no`/`scalar`, settle time, source. `box`: player-game minutes, stat lines, starter flag, ejection or injury exit, final margin.

---

## 5. Attribution taxonomy

Every leg gets one primary class by precedence and any number of secondary tags. Every test uses decision-time data, except the two classes that are defined by what happened in the game.

### 5.1 Side A: taken legs (run on hits and misses alike)

| Code | Deterministic test | Meaning | Action |
|---|---|---|---|
| `A5_DATA` | Spread > 4c at decision, stale quote, grade conflict, `\|model_p − p_cal\| > 0.30` | Row cannot be trusted | Quarantine. Data alert |
| `A2_PROCESS` | A gate in force would have refused it; or placed outside the gate path; or `model_p` copied from the ask while a model forecast existed | A rule was broken | Process alert. One case is enough |
| `A3_TIMING` | Injury or status changed, or our side's ask moved 4c or more, between forecast and placement | Decision used old information | Timing flag |
| `A1_UNUSED` | A source we held put the opposite side at more than +1c after spread and fee | We had the information to pass or flip | Candidate. Scored in the lift table |
| `A6_STRUCTURE` | Loss came from contract mechanics: landed exactly on an inclusive line; protected leg where the player played both halves; void | The contract was not what the model priced | Structural flag, tested as a cohort |
| `A4_IN_GAME` | Ejection, injury exit, or minutes under 60% of projection | Not knowable pregame | Tracked as a rate |
| `A0_PRICED` | None of the above | The price said this happens | No action |

`A6_STRUCTURE` is new. The Dec 25 post-mortem's exact-line and protected findings are about contract terms, not player forecasts, and they need their own bucket.

**Signal status** is a separate tag on every taken leg, whatever its class. This is the "missed, misread, underweighted" question made testable. First match wins, in this order:

| Status | Test | Dec 25 example |
|---|---|---|
| `MISSED` | The signal's inputs existed in a repo file with a timestamp before the decision, and the signal was not in the decision row | Jaylen Brown 4+ rebounds YES bought live at 0.93; pregame model 0.653 was on file and not consulted |
| `MISREAD` | The signal was in the decision row with a value that differs from the best value available at that time by more than its tolerance (4 points for a probability) | Charles Bassey 5+ points YES: raw `model_p` 0.866 recorded; calibrated value 0.756 against an ask of 0.76 |
| `UNDERWEIGHTED` | The signal was in the decision row, correct, pointing against the leg, and no rule gave it weight | Derrick Jones Jr. 8+ rebounds NO bought at 0.96 on one ticket with model 0.858 |
| `NONE` | No registered flag pointed against the leg | Kenrich Williams 5+ points YES at 0.84, calibrated 0.844, played 28 minutes |

A status is a statement about the decision process. It is not a claim that the flag predicts misses. That claim is made only by the cohort engine. Whether the builder acted on the raw or the calibrated probability for the `MISREAD` legs was not verified; the test compares the recorded `model_p` with the tracker's calibrated value.

**Ticket-level tags** (secondary, never primary): `T_SOLE_KILLER`, `T_REUSED_n` (leg on n tickets), `T_SAME_GAME_n` (n missed legs from one game on the ticket), `T_TWIN` (the twin of this leg was also taken or passed).

### 5.2 Side B: passed legs (run on winners and losers alike)

| Code | Test | Meaning | Action |
|---|---|---|---|
| `B9_DATA` | Unusable quote at decision | Could not be traded as quoted | Excluded. Counted |
| `B1_NOT_ON_BOARD` | Market settled but was never captured | Coverage gap | Coverage alert with count by series |
| `B2_NO_MODEL` | No model forecast existed | Could not be priced | Count by series; feeds model-coverage proposals |
| `B6_RISK` | Blocked only by a risk control: reuse cap, per-game cap, stake, fill-to-fair, injury hold | Blocked by design | Reported. Exempt from loosening |
| `B4_GATE` | Blocked by gate `g` and nothing else | The sole-blocked set | Enters the gate audit for `g` |
| `B4M_MULTI` | Blocked by two or more gates | No single gate is responsible | Reported in the co-blocking matrix |
| `B7_TIMING` | Eligible at some snapshot, not at build time | Price or status moved | Timing table |
| `B5_RANKER` | Eligible, not selected | The ranker left it out | Ranker audit by rank decile |
| `B3_MODEL_LOW` | Sole-blocked by a probability floor, in a cell where the model's reliability gap exceeds 3 pp | The number was wrong, not the rule | Calibration proposal |

"What was miscalculated" for a passed winner is answered by which of `B2`, `B3`, `B4`, `B5`, `B7` it falls in, together with that cohort's residual. A `B4` winner under a gate whose blocked cohort underperforms was a correct pass that happened to win.

### 5.3 How the two questions map

| Blaine's question | Answered by | Unit |
|---|---|---|
| Why did we not take the opposite side? | Dossier fields `opp_ask`, `opp_fee`, `model_flip_ev`, plus the kill-registry tag for flips | Per leg |
| What signals were missed, misread or underweighted? | Signal status per leg; then the lift table says whether the signal matters | Per leg, then per cohort |
| Why did we pass on a winner? | `B` code and the full list of failing reasons | Per leg |
| What was miscalculated? | Gate audit `Δ_g`, ranker audit, reliability gap | Per cohort |

---

## 6. Job generation

### 6.1 Job types

| Type | Worker | Cadence | Input | Output | Counts as evidence |
|---|---|---|---|---|---|
| `CFD` leg dive | Freebuff | Nightly | One cluster dossier plus one matched control | Attribution JSON | No. Proposes flags |
| `CFP` pre-mortem | Freebuff | At lock, optional | Decision-time dossiers, no outcomes exist yet | Risk list and a probability per leg | Scored forecast |
| `CF` hypothesis test | Freebuff | When a proposal is registered | CLA-015 §8.3 brief | Study report and metrics JSON | Yes, through the frozen evaluator |
| `CFA` adjudication | Claude | Weekly, or on trigger | Cohort tables, proposal list, ledger extracts | Model-change spec for the top proposals | No. Design document |

### 6.2 Clustering and priority

A dive job covers one **player-game** (or one game, for game lines). Dec 25: 33 unique missed legs form 21 clusters; Bennett Stirtz alone is seven legs [V].

Priority of a missed cluster is the sum of `kill_share` over its legs and tickets, with sole-killer count as the tie-break. Dec 25 [C from the post-mortem ticket table]:

| Cluster | Missed legs | Tickets | Sole-killer tickets | Kill share |
|---|---:|---:|---:|---:|
| Giannis Antetokounmpo, MIA@BOS | 1 | 10 | 4 | 5.7 |
| Derrick Jones Jr., DEN@GSW | 2 | 11 | 3 | 5.2 |

Nine of the 28 tickets had exactly one miss. Giannis accounts for four and the Jones steals leg for three.

### 6.3 Budgets [H]

| Item | Per night |
|---|---|
| Missed clusters | All if 40 or fewer; otherwise the top 40 by kill share. The rest keep their deterministic row and are marked `dive_status: deferred` |
| Passed pairs | 12. Each pair is one passed winner and one passed loser matched on gate, side and ask band |
| Taken-hit controls | One per missed cluster, matched on cohort and ask band |
| `CF` test briefs | 2 new, 6 open (CLA-015 §8.2) |
| Claude `CFA` jobs | At most 1 per day |

Passed winners are sampled, not enumerated. Dec 25 had 508 on four NBA prop markets alone, and as a group they paid exactly their price. Every one of them still gets a deterministic `B` row. Sampling is stratified by `B` code so each block reason is seen every week.

Claude `CFA` triggers: a proposal changes tier; or `A2_PROCESS` exceeds 20% of a slate's misses; or seven days since the last one.

### 6.4 Hindsight controls

A worker who knows a leg lost will find a reason. Three controls:

1. **Matched control in every job.** The worker applies the same checklist to the missed leg and to a hit from the same cohort and ask band. A signal present on both is not a cause.
2. **Decision-time citation.** Every claimed signal must cite a dossier field and its timestamp. The validator rejects any field stamped after the decision.
3. **Pre-mortems.** `CFP` jobs run at lock on a sample of taken and passed legs, before outcomes exist. The worker lists failure risks and gives a probability. This is the only truly blind read, and it is what the worker skill score in §9 is built on.

### 6.5 `CFD` template

The five headings are the ones `validate_queue_brief.py` requires [V].

```
# CFD-{slate}-{nn}: two-sided dive, {cluster_label}

## Objective / Hypothesis
Classify each leg in the attached dossier. For taken legs: was the opposite side
positive EV at decision time by any source we held, and which signal was MISSED,
MISREAD or UNDERWEIGHTED. For passed legs: which rule blocked it and whether the
blocked value was wrong. Propose at most 3 decision-time flags that would separate
the case leg from the control leg. Hypothesis: none; this job generates candidates.

## Data & Fixed Split
Dossier: {dossier_path} (case legs, control legs, box summary).
Use only fields with ts <= asof_ts for any causal claim. Box fields may be used only
to assign A4_IN_GAME or A6_STRUCTURE. Do not open any other data. No model fitting.
Expected misses in this cohort at the quoted prices tonight: {expected_misses};
observed: {observed_misses}.

## Output Artifacts
{out_path}.json matching schema cfd_attribution_v1. No markdown narrative.

## Pass/Fail Gate
validate_output.py exits 0: schema valid, every number cited to a dossier path,
no post-decision field in a causal claim, control leg classified with the same rubric.

## Hard Limits
No live DB, no orders, no RFQs, no push, no production edits, no web lookups of
the result. Related kills: {kill_tags}. This is not a study and is never appended
to MASTER_FINDINGS.md.
```

Queue item fields follow the existing Freebuff item shape [V]: `id`, `priority`, `status: "queued"`, `pillar`, `domain`, `title`, `parent_studies`, `prompt_file`, `output_report`, `output_json`, `authored_by`, `created_pt`. Registration goes through `queue_lock.py` only.

A dive is exempt from `verify_study_evidence.py`, which requires out-of-sample metrics on 50 or more rows. Its done-check is `validate_output.py`. This exemption must be explicit in the queue item (`kind: "dive"`) so the grader does not treat a dive as a failed study.

### 6.6 `CFA` queue item (Claude)

Same shape as existing `CLA-*` items [V]:

```json
{"id":"CFA-2026W53","priority":2,"kind":"architecture","status":"queued",
 "title":"Counterfactual adjudication, week 53",
 "report":"research/claude_architect/reports/cfa-2026w53_adjudication.md",
 "model":"fable","effort":"high","max_turns":60,
 "inputs":["research/counterfactual/out/weekly/2026W53/proposals.json",
           "research/counterfactual/out/weekly/2026W53/cohorts.json",
           "research/counterfactual/ledger/feedback.jsonl"],
 "brief":"Review the top 5 proposals by ESL. For each: restate the rule, check the cohort definition uses decision-time fields only, check twins and reuse are not double-counted, name the cheapest confirmation test, and write the model-change spec for any proposal at tier A. Flag any proposal that matches a kill-registry entry. Spec only."}
```

The inputs must be pre-computed JSON. In this session the parallel runner refused `python3` and DuckDB, so a Claude job cannot be assumed to compute anything from raw ledgers.

---

## 7. Output schemas

### 7.1 Dossier (S3, input to jobs)

Real values for one Dec 25 leg; the ticker is abbreviated.

```json
{
  "schema": "cf_dossier_v1",
  "slate_date": "2026-12-25",
  "cluster": "26DEC25DENGSW|Derrick Jones Jr.",
  "leg": {"ticker": "KXNBAREB-26DEC25DENGSW-…-8", "side": "no", "series": "KXNBAREB",
          "line": 8, "inclusive": true, "is_protected": false, "twin_key": null},
  "book_side": "A_TAKEN",
  "placements": [
    {"tag": "D25A_250", "side_ask": 0.96, "model_p": 0.858, "live": false},
    {"tag": "D25W4_35", "side_ask": 0.85, "model_p": 0.858, "live": false}
  ],
  "n_tickets": 8,
  "quote": {"first_ask": 0.99, "close_ask": 0.88, "close_bid": 0.87, "spread": 0.01},
  "model": {"model_p": 0.858, "p_cal": 0.877, "proj_min": 25.5},
  "opposite": {"opp_ask": 0.13, "opp_fee": 0.008, "model_flip_ev": 0.004,
               "breakeven_p_opp": 0.138},
  "flags_at_decision": ["model_lt_ask@D25A_250", "ask_moved_ge_4c", "line_exact_risk"],
  "decision_rows": [],
  "outcome": {"result": "miss", "actual": 8, "minutes": 33, "grade_source": "box"},
  "ticket_impact": {"sole_killer_tickets": 0, "kill_share": 2.17},
  "cohort_context": {"cohort": "NO_REG props", "expected_misses_at_mid": 5.9,
                     "observed_misses": 1}
}
```

`decision_rows` is empty because no decision ledger exists. `placements` lists two of the eight tickets.

### 7.2 Attribution row (S4 deterministic, S7 worker)

```json
{
  "schema": "cf_attribution_v1",
  "slate_date": "2026-12-25", "leg": "…:no", "cluster": "26DEC25DENGSW|Derrick Jones Jr.",
  "book_side": "A_TAKEN", "outcome": "miss",
  "source": "deterministic",
  "primary_class": "A3_TIMING",
  "secondary": ["A6_STRUCTURE", "T_REUSED_8"],
  "signal_status": "UNDERWEIGHTED",
  "signals": [
    {"flag": "model_lt_ask", "value": -0.102, "ts_ok": true,
     "cite": "placements[0].model_p - placements[0].side_ask"},
    {"flag": "line_exact_risk", "value": null, "ts_ok": true, "cite": "leg.inclusive"}
  ],
  "opposite_side": {"verdict": "NOT_POSITIVE", "model_flip_ev": 0.004,
                    "kill_tags": ["H11"]},
  "proposed_flags": [],
  "confidence": null,
  "validator": {"schema_ok": true, "cites_ok": true, "post_decision_leak": false}
}
```

Worker rows use the same schema with `source: "freebuff:<job id>"` and may fill `proposed_flags`:

```json
{"name": "yes_bench_proj_min_lt_24", "definition": "side == 'yes' and proj_min < 24",
 "fields_used": ["leg.side", "model.proj_min"], "computable_at_decision": true,
 "present_on_case": true, "present_on_control": false, "mechanism": "role volatility"}
```

Enumerations are closed: `primary_class` from §5, `signal_status` from §5.1, `verdict` in `POSITIVE` (more than +1c), `NOT_POSITIVE`, `UNPRICEABLE`. Free text is limited to `mechanism` (120 characters) and is never parsed.

### 7.3 Dec 25 deterministic rows for the ten board-matched misses

Classes assigned by the §5 tests, in precedence order, from the §2.2 fields [V inputs, H rule thresholds]. "Ask move" is first snapshot to the price paid.

| Leg | Primary | Secondary | Signal status | What fired |
|---|---|---|---|---|
| Stirtz 1+ threes YES | `A3_TIMING` | | `MISREAD` | Ask fell 4c (0.85 to 0.81); raw model 4.9 pts above calibrated |
| Stirtz 5+ points YES | `A3_TIMING` | | `MISREAD` | Ask fell 6c; raw model 4.6 pts above calibrated |
| Stirtz 2+ rebounds YES | `A5_DATA` | | n/a | Spread 13c at close |
| Kenrich Williams 1+ threes YES | `A0_PRICED` | | `NONE` | Nothing. Raw model 2.7 pts above calibrated, under tolerance |
| Kenrich Williams 5+ points YES | `A0_PRICED` | | `NONE` | Nothing |
| Aday Mara 2+ assists YES | `A0_PRICED` | | `MISREAD` | Raw model 7.5 pts above calibrated |
| Charles Bassey 5+ points YES | `A4_IN_GAME` | | `MISREAD` | Minutes 24% of projection; raw model 11.0 pts above calibrated |
| Derrick Jones Jr. 8+ rebounds NO | `A3_TIMING` | `A6_STRUCTURE`, `T_REUSED_8` | `UNDERWEIGHTED` | Ask ranged 0.99 to 0.85; exact landing; model under the ask on one ticket |
| Ziaire Williams 5+ points YES | `A2_PROCESS` | `A1_UNUSED` | `MISSED` | Live ask copy; pregame model 0.722 on file; opposite side +1.5c |
| Jaylen Brown 4+ rebounds YES | `A2_PROCESS` | `A1_UNUSED` | `MISSED` | Live ask copy; pregame model 0.653 on file; opposite side +7.3c |

Counts: `A0` 3, `A2` 2, `A3` 3, `A4` 1, `A5` 1. Status: `MISSED` 2, `MISREAD` 4, `UNDERWEIGHTED` 1, `NONE` 2.

Five of the ten were bought under 0.80. `MISS_PATTERNS.md` records that Wave 3 ran with the floor lowered to 0.65 [V], so they are not classed `A2` here; I did not trace each leg to its wave. A floor exception is a ticket-level decision and belongs in the decision ledger, where the classifier can read it.

The ask-move test classifies the two Stirtz legs as `A3_TIMING`, yet §2.4 shows that legs whose ask fell did *better* than the rest on this slate. This is the two-step logic working as intended: the class records what the decision process did not react to, and the lift table decides whether that mattered.

---

## 8. Aggregation into proposals ranked by expected survival lift

### 8.1 From attributions to proposals

1. Collect every registered flag and every worker-proposed flag marked `computable_at_decision`.
2. Deduplicate by a hash of the normalized definition. Check the kill registry. A match attaches the kill entry and stops.
3. Compute the flag on **every** leg in scope (taken and passed, hits and misses) for all slates since the flag's inputs existed.
4. Build a proposal: a rule (tighten, loosen, re-price or re-rank), the cohort it affects, and the replacement cohort.
5. Score it (§8.2), assign a tier (§8.3), write it to `proposals.jsonl`.

A worker's count of how often it "saw" a signal is never used. Only step 3 produces numbers.

### 8.2 Expected survival lift

For leg `i` with hit probability `h_i` and ask `a_i`, let `ρ_i = ln(h_i / a_i)`. A ticket's survival relative to its price is

```
Λ_T = P(all legs hit) / Π a_i = exp( Σ ρ_i )
```

under independence across player-games. A proposal `p` replaces `k_p` legs per ticket from flagged cohort `F` with legs from replacement cohort `R` at the same price. Then

```
survival ratio = exp( k_p · (ρ_R − ρ_F) )
ESL_p          = exp( k_p · Δρ_shrunk ) − 1
Δρ_shrunk      = (ρ_R − ρ_F) · τ² / (τ² + se_Δ²)          τ = 2 pp
se_Δ           = sqrt( se_F² + se_R² )                    game-clustered
ESL_p10        = exp( k_p · (Δρ_shrunk − 1.2816 · sqrt(w) · se_Δ / a_F) ) − 1
```

with `w = τ² / (τ² + se_Δ²)`.

Why price-normalized: dropping a leg always raises survival and always lowers payout. `ρ` nets the two. A proposal that only shortens tickets has `Δρ = 0` and `ESL = 0`; ticket length is the owner's risk choice and is reported separately as raw survival change.

`k_p` is the mean number of affected slots per ticket over the trailing 10 slates [H]. The table below uses all 217 tickets because I did not window it.

For a loosening proposal (admit the sole-blocked set of gate `g`), `F` is the lowest-ranked currently selected legs that would be displaced, and `R` is the sole-blocked set.

Correlation: legs of one player-game are not independent. The engine computes `ρ` per cluster-deduplicated leg and applies `k_p` in clusters when a proposal's cohort is concentrated (for example, a seven-market stack on one bench player counts as one). [H: the exact dedup rule needs the CLA-002 correlation spec.]

### 8.3 Tiers

| Tier | Condition | Consequence |
|---|---|---|
| `A` confirmed | Passed a pre-registered fixed-horizon test on post-registration slates | Goes to owner review with a `CFA` spec |
| `B` watch | `z ≥ 1.5`, at least 25 games and 3 slates, same sign with the worst slate removed, no kill match | Registered. Confirmation horizon set. One `CF` brief may be issued |
| `C` noise | Everything else | Listed with n. No action |
| `K` killed | Kill-registry match, or failed confirmation | Listed with the kill reference |

Ranking is by `ESL_shrunk` within tier. Tier comes first so that a large `k` cannot lift a weak effect to the top (see "no model" below).

### 8.4 Real ranking, Dec 1–25

ESL of replacing the cohort with legs of average other quality at the same price. Inputs from §2.5 [V]; ESL columns [C].

| Rank | Cohort | Δ residual (rest − cohort) | SE | z | k | ESL raw | ESL shrunk | ESL p10 | Tier |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | NBA prop YES, protected | +3.9 pp | 2.3 | 1.72 | 5.3 | +27.3% | **+11.0%** | −1.1% | B |
| 2 | Placed in-game | +3.0 pp | 1.9 | 1.59 | 3.8 | +14.4% | **+7.3%** | −0.7% | B |
| 3 | No model | +0.8 pp | 1.4 | 0.57 | 16.1 | +16.3% | +10.6% | −16.0% | C |
| 4 | Game lines | +1.1 pp | 1.7 | 0.62 | 7.7 | +10.3% | +5.8% | −9.0% | C |
| 5 | Ask under 0.80 | +0.9 pp | 2.1 | 0.42 | 5.0 | +7.4% | +3.4% | −9.3% | C |
| 6 | Raw model 5+ pts over ask | +0.7 pp | 2.9 | 0.23 | 3.4 | +3.4% | +1.1% | −8.0% | C |
| 7 | NBA prop YES, regular | +0.1 pp | 1.6 | 0.05 | 4.5 | +0.5% | +0.3% | −7.7% | C |
| 8 | YES with last-5 minutes under 22 | −2.6 pp | 4.9 | −0.52 | 0.4 | −1.2% | −0.2% | −1.4% | C |
| 9 | Ask-copied | −2.5 pp | 2.7 | −0.91 | 1.1 | −2.9% | −1.0% | −3.5% | C |
| 10 | Prop NO, line of 3 or less | −3.8 pp | 2.4 | −1.57 | 0.9 | −3.7% | −1.5% | −3.4% | B (reverse) |
| 11 | Model under ask | −0.8 pp | 1.3 | −0.65 | 8.4 | −7.7% | −5.5% | −17.0% | C |
| 12 | Prop NO | −2.3 pp | 1.4 | −1.71 | 19.6 | −41.2% | −30.5% | −49.5% | B (reverse) |

Reading it:

- **Nothing is confirmed.** Twelve cohorts were examined. The best one-sided p-value is 0.043 (protected YES). Benjamini-Hochberg at 10% needs 0.0083 for the top rank [C]. Both tier-B items are discoveries on exposed data.
- **A negative ESL is a reason to add, not remove.** Replacing NO props with average other legs would cut survival by about 30%. Read the other way: moving slots toward NO props is the largest lift on the table, and it is the same tier-B strength (z = 1.71) as the protected-YES finding.
- **"No model" shows why tier precedes rank.** Its ESL is large only because 16 legs per ticket are affected; the effect is 0.8 pp with z = 0.57.
- **In absolute terms the lifts are small.** From a base survival of 0.325%, +11% is 0.36%: 3.6 surviving tickets per 1,000 instead of 3.3 [C].
- **Low-line NO props are in the reverse watch tier too.** NO on a line of 3 or less beat its price by 3.1 pp over 135 legs. The Dec 25 exact-landing misses came from a cohort that has paid so far.
- **Tier B is provisional.** The leave-one-slate-out check was run only for protected YES (still −4.3 pp without Dec 25). The other tier-B rows need it before registration.
- **In-game entries are recorded as banned**, with zero on Dec 25, in `MISS_PATTERNS.md` [V]. The post-mortem lists 18 `live` slots on that slate, including the Ziaire Williams and Jaylen Brown misses [V]. The ledger's `placed_in_game` and the placement row's `live` disagree. The pipeline needs one definition before this proposal's status can be set to `LIVE`.

Confirmation cost for the top item [C]. If the true protected-YES gap is the raw 3.9 pp, reaching z = 2.5 needs about 61 cohort games, 32 more than the 29 on file, or roughly five NBA slates at the Dec 21–25 rate. If the truth is the shrunk 1.7 pp, it needs about 330 games.

### 8.5 The replay check, and why it does not rank

Realized replay over the 217 ledger tickets: remove the cohort's legs, keep the rest, and count tickets with no remaining miss. "Payout-equivalent" multiplies each survivor by the product of the removed legs' asks, which is the share of the original payout that would remain [V].

| Cohort removed | Tickets touched | Legs removed per touched ticket | Survivors (base: 1) | Payout-equivalent survivors (base: 1.0) |
|---|---:|---:|---:|---:|
| Prop NO | 182 | 23.3 | 27 | 3.1 |
| All prop YES | 169 | 13.4 | 16 | 3.9 |
| NBA prop YES, protected | 61 | 18.8 | 14 | 4.6 |
| Ask under 0.80 | 95 | 11.4 | 9 | 1.1 |
| NBA prop YES, regular | 107 | 9.1 | 4 | 0.4 |
| Raw model 5+ pts over ask | 104 | 7.1 | 3 | 1.7 |
| Placed in-game | 39 | 21.1 | 2 | 1.1 |

Each row was evaluated on 212 to 217 tickets; a ticket is skipped when a removed leg has no recorded ask.

Removing the best cohort produces the most survivors. Even after the payout adjustment, removing NO props (3.1) looks nearly as good as removing protected YES (4.6). The sums are a handful of rare events with large weights. The replay stays in the report as a check that a proposal does not *destroy* tickets, and it is never used for ranking. The ledger is also loss-selected (§2.1), which a replay cannot correct.

### 8.6 Proposal record

```json
{
  "schema": "cf_proposal_v1",
  "proposal_id": "P-0001", "created_slate": "2026-12-25",
  "rule_text": "Cap protected-series NBA prop YES legs per ticket; refill from eligible NO props in the same ask band",
  "rule_hash": "…", "direction": "tighten",
  "cohort_def": "sport=='nba' and side=='yes' and is_protected",
  "replacement_def": "eligible, not selected, same ask band, not in cohort",
  "evidence": {"n_legs": 485, "games": 29, "slates": 4, "hit": 0.8433, "ask": 0.8847,
               "resid_cohort": -0.0414, "resid_rest": -0.0020, "se_delta": 0.0229, "z": 1.72},
  "k_per_ticket": 5.28,
  "esl": {"raw": 0.273, "shrunk": 0.110, "p10": -0.011},
  "tier": "B", "discovery_slates": ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25"],
  "confirm": {"start_slate": "2026-12-27", "horizon_games": 61, "min_effect_pp": 2.0, "looks": 1},
  "kill_matches": [], "source_flags": ["prot_yes"], "worker_sources": [],
  "status": "REGISTERED"
}
```

The rule text is illustrative. The owner's protected-ticket strategy is a product decision that this proposal does not override; it only measures the cohort.

---

## 9. Feedback ledger

Four append-only files under `ledger/`. Rows are never edited; a change is a new row.

| File | One row per | Key fields |
|---|---|---|
| `attributions.jsonl` | leg × slate × source | §7.2 row plus `content_hash` |
| `flags.jsonl` | flag event | `flag_hash`, `definition`, `fields_used`, `first_seen`, `proposed_by`, `status` (`CANDIDATE`, `REGISTERED`, `REJECTED_NOT_DECISION_TIME`, `DUPLICATE`, `KILLED`) |
| `proposals.jsonl` | proposal event | §8.6 record, or a status transition with reason |
| `feedback.jsonl` | scoring event | See below |

Proposal lifecycle: `REGISTERED → CONFIRMING → CONFIRMED → OWNER_REVIEW → LIVE → AUDITED`, or `KILLED` / `EXPIRED` from any state before `LIVE`. This maps onto the existing `UNWIRED / SHADOW_PAPER / LIVE_DEPLOYED / RETIRED` ledger in `research/closed_loop/`.

### 9.1 What gets scored

**Proposals.** At registration the record stores `predicted_delta_pp` and `predicted_esl`. At the fixed horizon, once:

```json
{"type": "proposal_score", "proposal_id": "P-0001", "scored_slate": "2027-01-09",
 "games": 61, "realized_delta_pp": 2.1, "se": 1.5, "predicted_delta_pp": 1.7,
 "realized_over_predicted": 1.24, "realized_esl": 0.13, "verdict": "CONFIRMED"}
```

This example is illustrative; no proposal has been scored.

**Live rules.** After a rule goes live its blocked set is audited as a gate (CLA-015 §6). A rule whose blocked legs stop underperforming is flagged `AUDIT_FAIL` and returned to owner review. A live rule hides its own effect on tickets, so this audit is the only way it is ever removed.

**Workers.** Per job source, rolling 30 days:

| Measure | Definition | Use |
|---|---|---|
| Validator pass rate | Rows passing S7 / rows returned | Below 90%: fix the template before reading anything |
| Decision-time rate | Proposed flags with `computable_at_decision` verified true / proposed | Low means the worker is explaining outcomes with outcomes |
| Novelty rate | Proposed flags not duplicate and not killed / proposed | Low means the dive budget can shrink |
| Flag survival | Flags reaching tier B or better / flags registered | The real yield |
| Pre-mortem skill | Brier score of `CFP` probabilities minus Brier score of the mid | Negative means the worker adds information beyond price |
| Control discrimination | Share of proposed flags present on the case and absent on the control | Near 50% means noise |

**The loop itself.** Weekly:

- Share of misses in `A0_PRICED`. It should be the largest class. If it is not, either prices are being beaten badly or the classifier is over-assigning causes.
- Share in `A2_PROCESS`. It should fall toward zero.
- Proposals registered, confirmed, killed, expired.
- Re-proposals blocked by the kill registry.
- Calibration of ESL: once five or more proposals are scored, regress realized on predicted lift and update `τ`.

### 9.2 Recurrence check

For each confirmed and live proposal, compare the cohort's share of misses and its residual before and after the live date, against the same change in untouched cohorts. This is a difference-in-differences on slates. It answers "did the fix work" without crediting the fix for a hot week.

---

## 10. Nightly report

`out/<slate>/REPORT.md`. Real numbers for Dec 25 where the data exists [V]; "n/a" where the pipeline's inputs do not exist yet.

```
SLATE 2026-12-25   status COMPLETE   11 markets box-graded   3 voids
tickets 28   dead 28 (3 cashed out first)   one-miss tickets 9
unique legs 339   misses 33 in 21 player-games

COVERAGE   placed legs on board 67 / 342 (19.6%)    ALERT: NFL, PROT, PRA, STL, game lines not captured
BOARD      747 legs   usable 679   quarantined 49 (spread)   void 22

SIDE A  taken legs on board (usable 64)
           legs  expected misses  seen   hit-mid
  YES       22        4.4           8    -16.3 pp
  NO        42        5.9           1    +11.6 pp
  all       64       10.3           9     +2.0 pp
  class     A0 3   A2 2   A3 3   A4 1   A5 1 (quarantined)
  status    MISSED 2   MISREAD 4   UNDERWEIGHTED 1   NONE 2
  opposite side positive by our model: 2 of 9 (both live ask copies)

SIDE B  passed legs (usable 615)
  winners 508   losers 107   expected losers 108.9   hit-ask -0.5 pp
  reasons: decision ledger missing -> gate audit n/a
  proxy only: edge rule sole-blocks 253, hit-ask +2.1 pp (1 slate, 5 games)

SELECTION  taken - passed, vs mid: +1.7 pp (1 slate)

PROPOSALS (Dec 1-25, 4,626 legs, 349 games)        ESL shrunk   tier
  P-0001 protected NBA prop YES                      +11.0%       B
  P-0002 in-game entries (rule already live)          +7.3%       B
  none confirmed; best p 0.043 vs BH threshold 0.0083

JOBS (would be generated; nothing was queued)
  CFD 21 (all missed clusters)   passed pairs 12   CF briefs 0   CFA no
```

---

## 11. Pseudocode

Specification. None of this has been executed.

```python
def run_nightly(slate):
    if not complete(slate): write_status("INCOMPLETE"); return
    T  = normalize_tickets(slate)            # ticket_legs, corrections applied
    B  = normalize_board(slate)              # all snapshots + decision/close views
    D  = load_decisions(slate)               # may be empty until CF-2 ships
    O  = load_outcomes(slate); X = load_box(slate)
    B, T, quarantine = quality_gates(B, T)
    legs = join_all(T, B, D, O, X)           # one row per (ticker, side), taken or passed
    link_twins(legs)
    dossiers = [build_dossier(l) for l in legs]
    rows = [attribute_taken(d) if d.taken else attribute_passed(d) for d in dossiers]
    append(ledger.attributions, rows)
    cohorts = cohort_engine(history_plus(legs))        # hits and misses together
    jobs = generate_jobs(dossiers, rows, cohorts)
    write_jobs(jobs)                                   # prompt files + queue_lock
    ingest_worker_outputs(slate_minus_1)               # yesterday's dives
    proposals = aggregate(ledger.flags, history_plus(legs))
    score_matured(proposals, ledger.feedback)
    write_report(slate, rows, cohorts, proposals, jobs, quarantine)
```

```python
def build_dossier(l):
    q = l.board_decision or l.placement_quote          # decision-time quote only
    opp_ask = 1 - q.bid
    opp_fee = 0.07 * opp_ask * (1 - opp_ask)
    return Dossier(
        leg=l.key, taken=l.taken, placements=l.slots, quote=q,
        model=dict(model_p=l.model_p, p_cal=l.p_cal, proj_min=l.proj_min),
        opposite=dict(opp_ask=opp_ask, opp_fee=opp_fee,
                      model_flip_ev=(1 - l.model_p) - opp_ask - opp_fee if l.model_p else None),
        flags={f.name: f.eval(l) for f in REGISTERED_FLAGS},   # each eval asserts ts <= asof
        decision_rows=l.decisions, outcome=l.outcome, box=l.box,
        ticket_impact=kill_shares(l))
```

```python
def attribute_taken(d):
    cls, sec = None, []
    if not usable(d.quote) or grade_conflict(d) or calibrator_gap(d) > 0.30: cls = "A5_DATA"
    elif gate_would_refuse(d) or unrouted(d) or ask_copy_with_model_on_file(d): cls = "A2_PROCESS"
    elif status_changed(d) or abs(ask_move(d)) >= 0.04:                        cls = "A3_TIMING"
    elif opposite_verdict(d) == "POSITIVE":                                    cls = "A1_UNUSED"
    elif d.outcome.known and structural(d):                                    cls = "A6_STRUCTURE"
    elif d.outcome.known and in_game_event(d):                                 cls = "A4_IN_GAME"
    else:                                                                      cls = "A0_PRICED"
    sec = [c for c in later_classes_that_also_match(d, cls)]                   # all matches are stored
    status = ("MISSED" if signal_on_file_not_in_row(d) else
              "MISREAD" if value_differs_from_best(d) else
              "UNDERWEIGHTED" if against_flag_in_row_without_weight(d) else "NONE")
    return Row(d, cls, sec + ticket_tags(d), status, opposite_verdict(d))

def attribute_passed(d):
    r = reasons(d.decision_rows)                       # every failing gate, not the first
    if not usable(d.quote):        return Row(d, "B9_DATA")
    if d.not_captured:             return Row(d, "B1_NOT_ON_BOARD")
    if d.model.model_p is None:    return Row(d, "B2_NO_MODEL")
    if not d.decision_rows:        return Row(d, "B_UNKNOWN")     # today: every passed leg
    if r and all(g in RISK_GATES for g in r): return Row(d, "B6_RISK")
    if len(r) == 1:
        g = r[0]
        return Row(d, "B3_MODEL_LOW" if g in PROB_FLOORS and reliability_gap(d) > 0.03 else "B4_GATE", gate=g)
    if len(r) > 1:                 return Row(d, "B4M_MULTI", gates=r)
    if eligible_earlier(d):        return Row(d, "B7_TIMING")
    return Row(d, "B5_RANKER", rank=d.rank)
```

```python
def generate_jobs(dossiers, rows, cohorts):
    missed = cluster_by_player_game([d for d in dossiers if d.taken and d.outcome.result == "miss"])
    missed.sort(key=lambda c: (-c.kill_share, -c.sole_killers))
    jobs = []
    for c in missed[:CFG.max_missed_clusters]:
        ctrl = match_control(c, pool=taken_hits(dossiers), on=("cohort", "ask_band"))
        jobs.append(cfd_job(case=c, control=ctrl, expected=cohorts.expected_misses(c.cohort)))
    for c in missed[CFG.max_missed_clusters:]:
        mark_deferred(c)
    for code in B_CODES_TO_SAMPLE:
        for w in sample(passed_winners(dossiers, code), CFG.pairs_per_code, seed=slate_seed):
            lose = match_control(w, pool=passed_losers(dossiers, code), on=("gate", "side", "ask_band"))
            if lose: jobs.append(cfd_job(case=w, control=lose))
    for j in jobs:
        assert validate_queue_brief(j.prompt, strict=True)
    return jobs
```

```python
def validate_output(row, dossier):
    assert schema_ok(row, "cf_attribution_v1")
    for s in row.signals:
        v = resolve(dossier, s.cite)                   # the path must exist
        assert v is not None and close(v, s.value)
        assert field_ts(dossier, s.cite) <= dossier.asof_ts or row.primary_class in ("A4_IN_GAME", "A6_STRUCTURE")
    for f in row.proposed_flags:
        f.computable_at_decision = all(is_decision_time(x) for x in f.fields_used)
    return row
```

```python
def aggregate(flags, legs):
    out = []
    for f in dedupe(flags):
        if kill_registry.match(f): record(f, "KILLED"); continue
        F = [l for l in legs if f.eval(l)]; R = replacement(f, legs)
        sF, sR = stats(F), stats(R)                    # h, a, resid, game-clustered se
        d_rho = log(sR.h / sR.a) - log(sF.h / sF.a)
        se = sqrt(sF.se**2 + sR.se**2); w = TAU**2 / (TAU**2 + se**2)
        k = mean_slots_per_ticket(f, trailing_slates=10)
        esl = exp(k * d_rho * w) - 1
        p10 = exp(k * (d_rho * w - 1.2816 * sqrt(w) * se / sF.a)) - 1
        z = (sR.resid - sF.resid) / se
        tier = ("B" if abs(z) >= 1.5 and sF.games >= 25 and sF.slates >= 3
                       and same_sign_without_worst_slate(f, legs) else "C")
        out.append(Proposal(f, sF, sR, k, esl, p10, z, tier))
    return sorted(out, key=lambda p: (TIER_ORDER[p.tier], -p.esl))
```

---

## 12. Implementation tickets

Extends CLA-015 §11. CF-1 and CF-2 there are unchanged and come first.

| Ticket | Deliverable | Acceptance |
|---|---|---|
| CF-2 (existing, now blocking) | Decision ledger writer | On a replayed slate, zero passed legs are `B_UNKNOWN`; every taken leg has a row with no failing reason |
| CF-7 | Board coverage for all placed series, and `twin_key` | On the next slate, at least 95% of placed unique legs match a board row; the Giannis regular and protected markets share a `twin_key` |
| CF-8 | `normalize.py` on the full graded-ticket source | Dec 25 reproduces 849 slots, 342 unique legs, 33 unique misses, 9 one-miss tickets; winners and losers both present |
| CF-9 | `dossier.py`, `attribute.py` | The ten rows in §7.3 are reproduced; `opp_ask = 1 − bid` unit test; a feature stamped after `asof_ts` fails the run |
| CF-10 | `jobs.py`, templates, `validate_output.py` | Dec 25 yields 21 missed-cluster jobs; every prompt passes `validate_queue_brief.py --strict`; a row citing a missing dossier path is rejected |
| CF-11 | `aggregate.py` with ESL | §2.5 and §8.4 reproduced to the printed precision; a synthetic cohort that only marks cheap legs gets `ESL ≈ 0`; a kill-tagged flip proposal is stopped |
| CF-12 | `ledger.py` and scoring | Rerunning a slate appends nothing; a proposal cannot be scored before its horizon or twice |
| CF-13 | Pre-mortem `CFP` jobs at lock | Jobs are timestamped before first tip; Brier comparison against mid is computed on 100 or more legs before the score is shown |

Run report-only for 10 slates before any job is queued automatically, as in CLA-015.

---

## 13. Not verified

- No pipeline code exists. Every schema, threshold and budget marked [H] is a proposal.
- `legs_all.jsonl` holds 217 of the 534 graded tickets and 213 of those lost. The cohort table in §2.5 should be recomputed on the full graded source before any proposal is registered.
- Standard errors are clustered by game key taken from the ticker. Legs of one player across rungs and stats are inside a game cluster, but slate-level dependence is not modelled.
- The board quotes in §2.2 are last pre-tip snapshots, not the quotes at each ticket's build time. The "ask paid" column is from placement rows.
- The pass reasons in §2.3 are my reconstruction from tracker fields. They are not the live gate's reasons.
- The class assignments in §7.3 apply thresholds from §5 by hand to ten legs.
- The leave-one-slate-out check for tier B was run only for protected YES.
- `placed_in_game` in the autopsy ledger and `live` on placement rows disagree for Dec 25 (0 legs against 18 slots). The in-game cohort in §2.5 uses the ledger field.
- `k` in §8.4 is averaged over all tickets, including slates before protected series existed. Windowing it will change the ESL values, not the tiers.
- One of the nine one-miss tickets (D25A_50) was not traced to its missed leg.
- I did not verify which token strings in `preplacement_gate.py` are emitted as rejection reasons, or that every gate can be evaluated per leg.
- Whether Freebuff workers can be prevented from looking up results during a dive. The template forbids it; nothing enforces it. Pre-mortems are the only enforced blind read.
- The independence assumption in `Λ_T`. Same-game legs are correlated, and the CLA-002 copula work should replace the plain product.
- Extract files left in `CLA-056_scripts/` (about 4.6 MB, copies of repo data for Dec 25) can be deleted.

## Appendix A: thresholds (all [H] unless noted)

| Item | Value |
|---|---|
| Usable spread | 4c or less (live gate value [V]) |
| Ask move for `A3_TIMING` | 4c |
| Minutes collapse for `A4` | Under 60% of projection |
| Calibrator gap data fault | Over 0.30 |
| Reliability gap for `B3` | Over 3 pp |
| Shrinkage `τ` | 2 pp |
| Tier B | `\|z\| ≥ 1.5`, 25 games, 3 slates, sign holds without the worst slate |
| Missed-cluster dive budget | 40 per night |
| Passed pairs | 12 per night |
| `k` window | Trailing 10 slates |
| Worker validator floor | 90% |

## Appendix B: sources

- `research/claude_architect/reports/CLA-015_two_sided_counterfactual_loop.md`
- `research/results_grading/dec25_final_postmortem.md`, `leg_grades_summary.json`, `CHECKLIST.md`
- `research/forward_tracker/{README.md, log.jsonl, results.jsonl, report_2026-12-26.md}`
- `research/loss_autopsy/{legs_all.jsonl, MISS_PATTERNS.md, CHECKLIST.md, legs_causal_tags.jsonl}`
- `research/closed_loop/LOOP_CONTRACT.md`
- `research/freebuff_runs/HARNESS_CONTRACT.md`, `research/freebuff_runs/queue/queue.json` (item shape)
- `research/claude_architect/{README.md, queue.json}`
- `research/live_snipe/preplacement_gate.py` (token strings only)
- `data/real_kalshi_combos.jsonl` (row types and field names)
- Queries: `research/claude_architect/reports/CLA-056_scripts/README_queries.md`
