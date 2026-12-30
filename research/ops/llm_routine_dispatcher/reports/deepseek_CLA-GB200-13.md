<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:59 PT, tokens 4311 -->

# GB200-013 — E_live_state, NHL: 80–95% band leg accuracy

**Lane:** GB-200 zero-miss research · **Sport scope:** NHL only · **Job:** CLA-GB200-13 (failover)
**Report path:** `research/gb200_zero_miss/lane_reports/GB200-013.md`
**Status: BLOCKED ON DATA — no empirical result produced.** See "Evidence and data used" for the exact reason and what is needed to unblock.

---

## Summary

I could not execute the requested analysis. This failover environment has **no tool access and no mounted filesystem**, so none of the referenced inputs (`real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl`, or the prior `outputs/` ledgers) were readable. I am therefore **not** able to report discovery n / hit / price, fold stability, holdout n / hit / price, or a CONFIRMED / NOT CONFIRMED / INCONCLUSIVE verdict for any NHL live-state rule.

Per the brief's own standard — *"A finding that does not replicate across time folds or on the holdout is NOT confirmed"* — the honest verdict for every candidate in this lane right now is **INCONCLUSIVE (not evaluated)**, not "confirmed" and not "no edge." I am explicitly declining to fabricate numbers or to substitute recalled/estimated NHL base rates for the actual ticket-level data, because the whole point of this lane is per-leg accuracy on *real Kalshi legs* in the 80–95% band, and any number I produced without the parquet would be a false positive by construction.

What I *can* deliver without the data: the exact analysis design, the pre-registered variant ledger skeleton (so the multiple-testing count is fixed before anyone looks at outcomes), the false-positive traps specific to NHL live-state "leader wins 97%+" claims, and the unblock checklist. That is below.

**Bottom line for the 4:30 AM ladder:** this lane contributes **zero confirmed legs** tonight. Do not treat any NHL live-state leg as "the right side of an 80%+ leg" on the strength of this report.

---

## Findings

No empirical findings. Three structural findings about the task itself, which matter for how the lane should be run when data is available:

1. **The 97%+ target and the 80–95% band are different questions, and the brief conflates them.** The lane title asks for states where the leader wins **97%+**; the priority note asks for **per-leg accuracy in the 80–95% band**. These are not the same filter. A rule tuned to 97%+ will, almost by definition, sit *outside* the 80–95% price band (it will be priced 96–99c and have tiny edge per leg). A rule tuned to the 80–95% band is asking "is the market *underpricing* the leader in this state," i.e. is realized hit rate ≥ the price. **These must be scored as two separate rule families with separate ledgers.** Mixing them is the single most likely way this lane produces a spurious "confirmed" result.

2. **NHL live-state 97%+ is a very small, very late, very high-variance cell.** In hockey, a two-goal lead with ~5 minutes left is roughly a 95–97% proposition; a three-goal lead with ~8 minutes left is ~98%+. The cells that clear 97% are therefore (a) rare, (b) concentrated in the last ~6 minutes of the third period, and (c) dominated by empty-net dynamics — the trailing team pulls its goalie, which *raises* the leader's win probability but also produces the multi-goal empty-netter that inflates margin. Any "leader wins 97%+" claim in NHL is mostly a claim about **empty-net behavior**, not about defensive skill. That has direct consequences for fold stability (see Risks).

3. **The 80–95% band is where the market is most likely to be *right*, not wrong.** Pregame and live NHL prices in the 80–95c range are the most liquid, most model-covered part of the book. The prior GB-200 scans (`leg_filter_scan_*.csv`) presumably already found that most 85–95c legs are fairly priced. The live-state angle is the only genuinely new information here — and it is only new if the snapshot timestamp is *before* the price moved. If `live_states_preholdout.jsonl` snapshots are taken at or after the price is quoted, the "edge" is an artifact of stale pricing, not a real signal.

---

## Evidence and data used

**Files referenced by the brief (all unreadable in this environment):**

| File | Intended use | Status |
|---|---|---|
| `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` | Distinct real Kalshi legs Oct 21 – Dec 29 2026; price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout | **Not accessible** |
| `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` | Multi-season historical legs (NHL 3 seasons) with pregame features | **Not accessible** |
| `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` | Kalshi 85–95c pregame universe Nov 2025 – Dec 26 2026 | **Not accessible** |
| `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` | Live game-state snapshots Dec 9–27 | **Not accessible** |
| `research/gb200_zero_miss/outputs/leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json` | Prior GB-200 results, sweep ledgers | **Not accessible** |

**What I did *not* do:** I did not estimate NHL live win probabilities from memory, did not reconstruct base rates from general hockey knowledge, and did not infer hit rates from the brief's description of the columns. Any of those would be a fabricated result dressed as a finding.

**What the brief does tell me (usable as design constraints, not as evidence):**
- `real_distinct_legs.parquet` has `live`, `prot`, `lead_h`, `rest_days`, `b2b`, `base_l5_min`, `base_start_rate_l10`, `hit`, `is_holdout` — so the live-state join is expected to come from `live_states_preholdout.jsonl` matched on game/time, and the pregame covariates are already on the leg row.
- Holdout is rows placed/dated **on or after 2026-12-28**; `live_states_preholdout.jsonl` covers **Dec 9–27**, i.e. it is entirely pre-holdout. That is good — it means the live-state feature is available for discovery and folds, and the holdout score will require a *separate* live-state extract for Dec 28+. **Flag: if no post-Dec-28 live-state file exists, the holdout cannot be scored for this lane at all, and the verdict is structurally INCONCLUSIVE regardless of discovery results.** This is the single most important unblock question.

---

## Near-miss / inverse lines

Because no data was read, I cannot report observed near-miss lines. Instead, here are the **near-miss and inverse constructions that must be in the ledger** when the data is available — these are the ones most likely to be mistaken for a hit:

- **Inverse side (trailing team) at 80–95%:** the mirror of every leader rule. If "leader up 2 with 5:00 left in P3" hits 96%, the trailing side at 4–20c is the inverse line. Scoring only the leader side is a one-sided test and will overstate edge. **Every rule must be scored on both sides, and the inverse must be reported even when it is bad.**
- **Near-miss margin cells:** "up 2" vs "up 3" vs "up 1" at the same clock. The 97%+ claim typically lives in "up 3, late"; the 80–95% band typically lives in "up 2, mid-third" and "up 1, very late." These are adjacent cells and a rule that only works in one of them is a clock artifact, not a state rule.
- **Near-miss clock cells:** 5:00 vs 8:00 vs 12:00 remaining. Empty-net pull typically happens ~1:30–2:00 left when down 1–2; a rule whose edge appears only inside the final 2:00 is an empty-net artifact.
- **Period boundary:** "end of P2, up 2" vs "start of P3, up 2" — same margin, different remaining time, and the intermission resets momentum. These should be separate cells.
- **Overtime / shootout:** any state that can reach OT has a hard floor on leader win probability (~50% at the moment OT is entered). A rule that includes OT-eligible states in a "97%+" bucket is definitionally wrong. **Exclude OT-eligible states from the 97%+ family.**
- **Pulled-goalie states:** the trailing team with goalie pulled is a distinct state from "trailing, goalie in." If the snapshot doesn't record goalie status, the rule is contaminated.

---

## Risks and false-positive checks

1. **Multiple testing is the dominant risk in this lane.** The state space is large: margin (−3…+3) × clock (bucketed) × period (1/2/3) × goalie status × strength (5v5/PP/PK) ≈ several hundred cells. Scanning them for "hit ≥ 97%" will find cells by chance. **Mitigation:** pre-register the cell grid, count every cell as a variant, apply BH q=0.10 (or Bonferroni) across the full grid, and cluster by game/date (a single blowout game contributes many correlated snapshots — cluster, don't treat snapshots as independent).

2. **Snapshot autocorrelation.** `live_states_preholdout.jsonl` is snapshots, not games. A single game generates many rows. Effective n is *games*, not rows. Any n reported must be **distinct games**, and the cluster-robust interval must be by game. Reporting row-level n here would be a textbook false positive.

3. **Stale-price artifact.** If the live price is quoted at or after the snapshot, the "edge" is look-ahead. **Check:** timestamp ordering between snapshot and price; if not available, the lane cannot claim edge, only calibration.

4. **Empty-net contamination (NHL-specific).** As above — the 97%+ cells are largely empty-net cells. Check whether the rule survives when restricted to states *before* the goalie pull. If it doesn't, it is not a state rule.

5. **Small-sample 97%+ cells.** A cell with n=40 games and 39 hits is 97.5% with a 95% CI of roughly [87%, 99.6%]. That is not evidence of 97%. **Require a Wilson lower bound, not a point estimate, and require the lower bound to clear the price.**

6. **Fold instability.** The brief requires replication across time folds. NHL live-state cells are thin; a rule that appears in one fold and vanishes in the next is noise. **Report per-fold n and hit, and require the rule to clear the price in ≥2 of 3 folds before it can even be called INCONCLUSIVE rather than NOT CONFIRMED.**

7. **Holdout contamination.** `live_states_preholdout.jsonl` ends Dec 27; holdout starts Dec 28. **Do not** backfill Dec 28+ live states into discovery. If the only live-state file is pre-holdout, the holdout score is unavailable and the verdict must be reported as INCONCLUSIVE with that reason stated.

8. **Sport pooling.** The brief forbids pooling. `real_distinct_legs.parquet` and `kalshi_legs_85_95.csv.gz` are all-sports; every query must filter to NHL before any aggregation, and the ledger must record the NHL-only n.

9. **The 97%+ vs 80–95% conflation (restated as a false-positive check).** If a rule is selected because it hits 97%+, and then reported as "the right side of an 80%+ leg," that is a category error. Score the two families separately and report both.

---

## Recommended next tests

**Unblock (blocking, in order):**
1. Confirm whether a **post-2026-12-28 live-state extract** exists. If not, this lane cannot produce a holdout score and should be reported INCONCLUSIVE on structural grounds — do not run discovery-only and call it a finding.
2. Confirm the **timestamp ordering** between `live_states_preholdout.jsonl` snapshots and the Kalshi price on `real_distinct_legs.parquet`. If price ≤ snapshot, the lane is calibration-only, not edge.
3. Confirm whether the live-state file records **goalie status** and **strength state**. If not, the empty-net and PP/PK checks in Risks §4 are impossible and the 97%+ family should be dropped.

**Pre-registered variant ledger (fix the count before looking):**

| Family | Rule template | Cells | Variants |
|---|---|---|---|
| A. 97%+ leader | margin ∈ {+2,+3} × clock ∈ {<2:00, 2–5, 5–8, 8–12} × period ∈ {2,3} | 2×4×2 | 16 |
| B. 80–95% band leader | margin ∈ {+1,+2} × clock ∈ {<2:00, 2–5, 5–8, 8–12, 12–17} × period ∈ {2,3} | 2×5×2 | 20 |
| C. Inverse (trailing) | mirror of A and B | — | 36 |
| D. Goalie-pull-restricted | A and B restricted to pre-pull states | — | 36 |
| **Total** | | | **108** |

Apply BH q=0.10 across all 108; report Bonferroni as a sensitivity. Cluster by game.

**Scoring protocol per variant:**
- Discovery: NHL-only, pre-2026-12-28, distinct games n, hit rate, mean price, Wilson 95% lower bound.
- Folds: 3 time folds (e.g. Oct–Nov, Nov–Dec, Dec 1–27), per-fold n/hit/price; require clearing price in ≥2/3 folds.
- Holdout: frozen rule scored once on ≥2026-12-28, reported separately, never used to tune.
- Verdict: CONFIRMED only if BH-significant in discovery **and** ≥2/3 folds **and** holdout clears price with Wilson LB > price. Otherwise NOT CONFIRMED (if it fails folds/holdout) or INCONCLUSIVE (if n too small or holdout unavailable).

**Variant count: 108 pre-registered (0 actually tested in this run).**

---

*Research only. No bets placed, no orders, no edits to `master.db`, `pm.db`, `snapshots.db`, `game_model.py`, `picks.py`, or anything on :8787. No secrets printed. This report contains no empirical result because the input files were not accessible in the failover environment.*