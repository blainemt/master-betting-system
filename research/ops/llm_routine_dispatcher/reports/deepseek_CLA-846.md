<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:03 PT, tokens 8738 -->

# CLA-846 — Cross-Sport Transfer of the `*PROT` Twin Gate (pass 3 on CLA-766 / follow-through on CLA-808)

**Author:** Claude Architect (Worker 8), failover run. **Research and specification only.**
**Date of writing:** 2026-12-28 (post-CLA-808). **Evaluation data cutoff:** all graded outcomes dated **≤ 2026-12-26**; Dec 27–28 rows used for quotes/pool metadata only.

**Environment disclosure (failover).** This runner has no tools beyond its own environment. The referenced input `research/claude_architect/reports/cla-808_implementation_prototype_follow_through_on_report_cla_766_li.md` was supplied to me only as the excerpt reproduced in the brief. I did **not** have access to `CLA-808_scripts/`, `stage_g766v2.jq`, `g766v2.py`, `test_g766v2.py`, the prewarm pool, the tracker, the ESPN injury snapshots, or any database. Everything below that is labelled *measured* is quoted from the CLA-808 excerpt; everything labelled *design* or *expected* is my reasoning and is explicitly not measured. I opened no SQLite database, parquet file, or `-wal`/`-shm` file; made no network call; placed no bet; created or accepted no RFQ; edited no production code; restarted nothing; changed no git state; printed no secret.

---

## Summary

1. **The CLA-808 mechanism is sport-agnostic in structure and sport-specific in magnitude.** The three claims that carry the `*PROT` twin gate — (a) the twin must be fetched because the pool never scans standard player-prop series, (b) the `*PROT` premium is mostly the `*PROT` book's own half-spread and the `*PROT` mid ≈ twin mid, (c) the protection payout rate is small and its expected value is ≈ payout-rate × p — are all properties of the *market microstructure of the `*PROT` book*, not of basketball. They should transfer to all six sports. What does **not** transfer is the *number*: the 1.1% protection payout rate, the −5.5 pp under-96c block, and the 96c+ 93-for-93 are NBA/NFL measurements on 44 games and must be re-measured per sport before any sport-specific threshold is set.

2. **The single highest-impact transfer is the twin-fetch fix, and it is identical in all six sports.** CLA-808 measured 0 of 18,662 leg-build rows containing a standard twin, and only 26% (Dec 27) / 17% (Dec 28) of `*PROT` YES legs having a twin quote ≤ 90 minutes old. That is a *plumbing* failure in `prewarm_pool.market_kind` returning `None` for standard player-prop series. It is not sport-specific. **Expected effect on leg hit probability: zero directly; large indirectly**, because without a fresh twin the gate cannot run at all and every `*PROT` leg falls to HOLD. This is the first thing to fix in every sport.

3. **The `*PROT` mid ≈ twin mid result (74% within 1c, 82% within 2c) is the load-bearing calibration claim and it is the one most likely to break in low-liquidity sports.** NBA and NFL player-prop books are deep. NHL, NCAAB, NCAAF and MLB player-prop books are thinner, so the `*PROT` half-spread will be wider and the "mid ≈ twin mid" identity will degrade. **Prediction: the within-2c rate falls monotonically with book depth, roughly NBA > NFL > MLB > NHL > NCAAB > NCAAF.** This is testable and is the first cross-sport test I would run.

4. **The protection payout rate (1.1% overall; NBA 0.85%, NFL 2.7% from one game) is the number that most needs per-sport measurement.** It is the only input to the "protection is worth ≈ 1.0c" claim. A 1.1% rate on a 50c leg is 0.55c; on a 90c leg it is ~1.0c. In sports with more late scratches (NFL, NCAAF, NCAAB) the rate should be **higher**; in sports with fewer (MLB, NHL) it should be **lower**. Until measured per sport, the "excess premium" calculation in CLA-808 §2 is an NBA/NFL number and must not be applied to the other four sports.

5. **The under-96c block (−5.5 pp, t −3.14) and the 96c+ 93-for-93 are the two results that decide whether the gate is worth running at all.** Both are measured on NBA+NFL only. The 96c+ 93-for-93 is the more fragile: 93 legs on 31 games is a small sample and a 93/93 result is exactly the kind of near-perfect cell that a false-positive check should attack first (see §5). **I would not promote a 96c+ floor in any sport until it is re-measured with at least 200 legs and a game-clustered confidence interval.**

6. **Steam, injury news and in-game state are the three inputs CLA-808 could not fully evaluate** (injury feed stopped Dec 27 16:45 PT; NFL has no injury source on disk; in-game state was not in the excerpt). Their transfer is the weakest part of this brief and I flag it as such. The *design* transfers; the *data* does not yet exist for four of six sports.

7. **Dabble 16-leg accuracy and combo multiplier efficiency are downstream of leg hit probability and should not be tuned directly.** The standing rule is 16 legs exactly. A 16-leg slip's hit probability is the product of 16 leg probabilities; improving any leg's calibration improves the slip. The combo multiplier is a payout function, not a probability, and CLA-808's finding that all 97 tickets containing a scalar leg lost on other misses means **the combo-pays-on-scalar question is still unobserved** — that is a gap in every sport, not just NBA.

8. **Nothing is promotable.** The research-only hold from CLA-808 stands. This pass adds a cross-sport test plan, a shadow schema, and promotion criteria; it does not add a measured edge in any of the six sports.

---

## Findings

### F1. What transfers structurally (all six sports)

The CLA-808 gate has four components. Three are sport-agnostic:

| Component | Sport-agnostic? | Why |
|---|---|---|
| Twin must be fetched (pool never scans standard player-prop series) | **Yes** | `prewarm_pool.market_kind` returns `None` for the series class; the class exists in all six sports. |
| `*PROT` premium ≈ `*PROT` half-spread; `*PROT` mid ≈ twin mid | **Yes in structure, no in magnitude** | Microstructure of a protected book vs a standard book; depth differs by sport. |
| Protection value ≈ payout-rate × p | **Yes in structure, no in magnitude** | Payout rate is a per-sport empirical quantity. |
| Under-96c block / 96c+ floor | **No** | Measured on NBA+NFL only; thresholds are sport-specific. |

### F2. Per-sport analog, data availability, expected effect, test plan

The table below is the core deliverable. "Data availability" is judged against what CLA-808 reported on disk; where I say "unknown" it is because the excerpt did not cover that sport and I could not inspect the filesystem.

| Sport | Analog of the `*PROT` twin gate | Data availability | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | The reference case. `*PROT` YES player props (points/rebounds/assists) with a standard twin; injury feed from ESPN NBA snapshots. | **Best.** CLA-808 measured 972 graded `*PROT` YES legs Dec 1–26, 785 non-cancelled unique legs over 44 games Dec 21–26. Injury feed exists but **stopped Dec 27 16:45 PT**. | Reference: −5.5 pp under 96c (t −3.14); 96c+ 93/93; protection payout 0.85%. | Re-run CLA-808 §4 on a fresh window (Jan 2027) with ≥ 200 legs per cell; game-clustered t; report Brier and calibration slope. |
| **NFL** | Same gate on NFL player props (passing/rushing/receiving yards, receptions, TDs). | **Partial.** CLA-808 measured 76 under-96c legs over 7 games (t −2.28, −18.0 pp) and 2.7% protection payout **from one game**. **No injury source on disk at all.** | Under-96c block likely **larger** than NBA (fewer games, more late scratches → more scalars). 96c+ floor unmeasured at scale. | (1) Build an NFL injury source before any gate run — the S4 HOLD rule makes every NFL `*PROT` leg HOLD today. (2) Re-measure under-96c on ≥ 20 games. (3) Measure protection payout on ≥ 10 games; expect > NBA's 0.85%. |
| **NHL** | Same gate on NHL player props (shots on goal, points, saves). | **Unknown / likely thin.** Not covered in CLA-808 excerpt. NHL prop books are thinner than NBA/NFL. | `*PROT` mid ≈ twin mid likely **degrades** (wider half-spread). Under-96c block direction unknown; protection payout likely **lower** than NBA (fewer late scratches). | (1) Measure within-2c rate of `*PROT` mid vs twin mid; predict < 82%. (2) Measure protection payout rate on ≥ 30 games. (3) Do **not** import the 96c threshold; fit per-sport. |
| **NCAAB** | Same gate on NCAAB player props. | **Unknown / likely thin.** Large slate, low per-game liquidity, frequent late scratches (lineup uncertainty). | Protection payout likely **higher** than NBA (late scratches). `*PROT` mid ≈ twin mid likely **degrades**. Under-96c block direction unknown. | (1) Measure protection payout first — it is the input most likely to differ. (2) Measure twin freshness; expect worse than NBA's 26%. (3) Fit threshold per sport; do not pool with NBA. |
| **NCAAF** | Same gate on NCAAF player props. | **Unknown / likely thinnest.** Small number of games per week; very thin prop books. | Protection payout likely **highest** of the six (late scratches, weather, opt-outs). `*PROT` mid ≈ twin mid likely **worst**. | (1) Treat as a **shadow-only** sport until ≥ 20 games of data. (2) Measure protection payout and twin freshness before any threshold. (3) Expect the gate to HOLD most legs — that is the correct fail-closed answer. |
| **MLB** | Same gate on MLB player props (strikeouts, hits, total bases, HR). | **Unknown.** Daily slates, deep prop books in season, but the excerpt is Dec (off-season). | `*PROT` mid ≈ twin mid likely **good** (deep books). Protection payout likely **low** (fewer late scratches than NFL/NCAAB). Under-96c block direction unknown. | (1) Wait for in-season data (Mar/Apr 2027). (2) Measure within-2c rate; predict ≥ NBA's 82%. (3) Measure protection payout on ≥ 50 games. (4) Fit threshold per sport. |

### F3. The three inputs CLA-808 could not fully evaluate

**Steam.** CLA-808's premium ≥ 3c lead (+8.1 pp against twin mid, 50 legs overlapping CLA-739) is described as "a disagreement between books, not just a wide `*PROT` book" and is **shadow only**. The steam hypothesis — the `*PROT` book reprices first and the twin is stale — is sport-agnostic in structure. But the 50-leg sample is NBA/NFL and the effect is not established even there. **Cross-sport transfer: design transfers, evidence does not.** Test plan: for each sport, define steam as a ≥ 3c move in the twin mid within a fixed window before the placement second; measure the `*PROT` mid − twin mid gap conditional on steam; require ≥ 100 legs per sport before any promotion.

**Injury news.** CLA-808 found the ESPN NBA injury feed stopped Dec 27 16:45 PT and NFL has **no injury source on disk at all**. Under G766's S4 rule every `*PROT` leg is HOLD today. This is a **supply outage, not a model result**. Cross-sport transfer: the S4 HOLD rule is sport-agnostic and correct; the *data* exists only for NBA and is stale. **Test plan: build injury sources for NFL, NHL, NCAAB, NCAAF, MLB before any gate run in those sports.** Until then, every `*PROT` leg in those sports is HOLD by rule — which is the right answer.

**In-game state.** Not covered in the CLA-808 excerpt. The placement-second gate is a pre-bet gate; in-game state matters only for live/alt lines. **Cross-sport transfer: unknown; flag as a gap.** Test plan: define in-game state as (score differential, time remaining, foul/penalty state) at the placement second; measure whether it improves calibration of the leg probability. Do not build until the pre-bet gate is stable.

### F4. Prioritized impact on winning each parlay leg

The brief asks to prioritize: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, pre-bet/post-mortem auditing. My ranking by expected impact on **true leg hit probability and calibration** (not quote EV):

1. **Protected star floors** — highest. The 96c+ 93-for-93 (NBA/NFL) is the closest thing to a star floor; if it replicates per sport, it is the single biggest leg-hit-probability lever. **But it is the most fragile cell** (93 legs, 31 games) and must be re-measured before promotion.
2. **Pre-bet/post-mortem auditing** — second. The `settle_value` helper and the scalar-void convention (CLA-808 §3: grader books scalar as void; 97 tickets with a scalar leg all lost on other misses) are the audit backbone. Without correct scalar handling, every calibration number is off by up to 0.7 pp (CLA-808 §4).
3. **Dabble 16-leg accuracy** — third, and **downstream**. 16 legs exactly; slip hit probability = product of 16 calibrated leg probabilities. Improving leg calibration improves the slip; tuning the slip directly is not a leg-probability lever.
4. **Independent extreme tail-total/spread boosters** — fourth. These are alt-line boosters; they affect the right tail, not the main line. CLA-808's 75%+ main-line target is the priority; alt lines come after.
5. **Right-tail breakouts** — fifth. Same reasoning: right-tail is a secondary target.
6. **Combo multiplier efficiency** — lowest for leg hit probability. The multiplier is a payout function. CLA-808's finding that the combo-pays-on-scalar question is **unobserved** (all 97 scalar tickets lost on other misses) is a gap, but it is a payout gap, not a leg-probability gap.

### F5. What the 75%+ main-line target looks like after this pass

Plainly: **we do not have a measured 75%+ main-line accuracy in any of the six sports from this pass.** CLA-808's 96c+ 93-for-93 is a 100% cell on 93 legs in NBA/NFL — it is a candidate, not a confirmed target, and it is exactly the kind of near-perfect cell that §5 attacks. The under-96c block (−5.5 pp) is a measured *negative* that the gate correctly excludes. The measured progress toward the target is: **the gate correctly identifies a losing band (under 96c) and a candidate winning band (96c+), in two sports, on 44 games.** That is real progress on calibration; it is not yet the target.

---

## Evidence and data used

**From CLA-808 excerpt (measured, quoted):**

- 105 prewarm builds on disk (Dec 26 19:19 – Dec 28 11:55); 0 of 18,662 leg-build rows contain a standard twin of a `*PROT` YES leg.
- `prewarm_pool.market_kind` returns `None` for standard player-prop series (`prewarm_pool.py:127–143`).
- Twin freshness: 174 of 666 unique `*PROT` YES legs (26%) had a twin quote ≤ 90 min old on Dec 27; 28 of 168 (17%) on Dec 28, median twin age 178 min.
- `*PROT` mid vs twin mid: within 1c on 74%, within 2c on 82% (371 unique Dec 27–28 legs with fresh twin).
- Median premium (`*PROT` ask − twin mid): 2c (Dec 27) vs median `*PROT` half-width 2c; `*PROT` book wider than twin (median 4c vs 2c).
- Protection payout: 16 of 972 unique graded `*PROT` YES legs (Dec 1–26) settled scalar; 5 were cancellations; **11 real payouts on 5 player-games = 1.1%** (NBA 0.85%, NFL 2.7% from one game).
- Under-96c block: −5.5 pp vs ask (game-clustered t −3.14, scalars dropped); −6.2 pp (t −3.42) if scalars count as misses; −5.4 pp (t −3.14) if scalars credited at ask. 785 non-cancelled unique legs, 44 games, Dec 21–26.
- NFL under-96c: −18.0 pp (76 legs, 7 games, t −2.28).
- 96c+: 93 for 93 (non-scalar, 31 games) plus one scalar leg.
- Premium ≥ 3c: 4.8c `*PROT` width, `*PROT` mid 3.5c above twin; premium < 3c: 3.2c width, mid −0.3c from twin. 50 legs, overlaps CLA-739.
- Injury feed: ESPN NBA snapshots end Dec 27 16:45 PT; Dec 28 build sees feed 19.4 h old, model-file label 15.7 h old. NFL has no injury source on disk.
- Supply under G766 v2: Dec 27 PASS 34 / HOLD 27 / BLOCK 605; Dec 28 PASS 0 / HOLD 11 / BLOCK 157. Without injury hold: Dec 27 PASS 61, Dec 28 PASS 11 (all 96c+).
- 97 tickets containing a scalar leg all lost on other misses; combo-pays-on-scalar unobserved.

**From this pass (design, not measured):**

- Per-sport transfer table (F2).
- Prioritization (F4).
- Shadow schema and promotion criteria (§ below).

**Not available to me:** `CLA-808_scripts/`, `stage_g766v2.jq`, `g766v2.py`, `test_g766v2.py`, prewarm pool, tracker, ESPN injury snapshots, any database. I could not verify any CLA-808 number independently; I quote it as given.

---

## Near-miss / inverse lines

- **Near-miss: 96c+ 93-for-93.** A 100% cell on 93 legs is a near-miss for the 75%+ target in the *good* direction, but it is also the classic false-positive shape. The inverse line is: **if the 96c+ cell is actually ~90% and the sample is 93, the probability of observing 93/93 is 0.90^93 ≈ 5.6e-5 — small, but the cell was selected after seeing the data.** The honest statement is: 93/93 is consistent with a true rate anywhere from ~96% to 100% at 95% confidence (Clopper-Pearson lower bound on 93/93 is ~96.1%). It does **not** establish 100%.
- **Near-miss: NFL under-96c −18.0 pp on 76 legs / 7 games.** Seven games is a small cluster count; the game-clustered t (−2.28) is borderline. The inverse line: **the NFL under-96c effect could be a 7-game artifact.** Re-measure on ≥ 20 games before using it.
- **Inverse side: the `*PROT` mid ≈ twin mid claim.** If the within-2c rate is 82% in NBA/NFL, the inverse is that **18% of legs have a `*PROT` mid more than 2c from the twin mid** — those are the legs where the "mid ≈ twin mid" shortcut fails and the gate must use the twin mid directly, not the `*PROT` mid. The gate should **flag** those legs, not silently use the `*PROT` mid.
- **Inverse side: protection value.** CLA-808 says protection is worth ≈ 1.0c. The inverse is that **if the payout rate is 0.85% (NBA) and the leg is 50c, protection is worth 0.43c, not 1.0c.** The "excess premium" calculation must use the per-sport payout rate, not the pooled 1.1%.
- **Near-miss: premium ≥ 3c lead (+8.1 pp, 50 legs).** 50 legs overlapping CLA-739 is not an independent sample. The inverse line: **the +8.1 pp could be the same 50 legs CLA-739 already counted.** Shadow only, as CLA-808 says.

---

## Risks and false-positive checks

1. **Selection on the outcome.** The 96c+ 93/93 and the under-96c −5.5 pp were both computed after seeing the data. **Check:** pre-register the threshold (96c) and the sport before the next window; report the out-of-window result separately.
2. **Small game clusters.** NFL 7 games, 96c+ 31 games. **Check:** require ≥ 20 game clusters per cell before promotion; report game-clustered t, not leg-level t.
3. **Scalar-void convention.** CLA-808 says the grader books scalar as void and this moves calibration by ≤ 0.7 pp. **Check:** report all three conventions (scalars dropped, scalars as misses, scalars credited at ask) for every cell, every sport.
4. **Pooled vs per-sport.** Pooling NBA+NFL hides the −18.0 pp NFL under-96c effect. **Check:** never pool across sports for threshold fitting; pool only for the structural claims (twin fetch, mid ≈ twin mid).
5. **Twin freshness confound.** 26% / 17% fresh-twin rates mean most legs in the measurement had a stale twin. **Check:** condition every `*PROT` mid vs twin mid result on twin age ≤ 90 min; report the stale-twin subset separately.
6. **Injury-feed outage.** Every Dec 28 `*PROT` leg is HOLD under S4. **Check:** do not interpret the Dec 28 PASS 0 as a model result; it is a supply outage. Report supply and model results separately.
7. **Combo-pays-on-scalar unobserved.** 97 scalar tickets all lost on other misses. **Check:** do not claim any combo-multiplier efficiency until a scalar-only-miss ticket is observed; flag as a gap in every sport.
8. **Cross-sport liquidity.** The `*PROT` mid ≈ twin mid result is an NBA/NFL result. **Check:** measure within-2c rate per sport before applying the shortcut; predict degradation NHL < MLB < NCAAB < NCAAF.
9. **Failover data gap.** I could not inspect the scripts or data. **Check:** every number quoted from CLA-808 should be re-verified against `CLA-808_scripts/` by a runner with filesystem access before promotion.

---

## Recommended next tests

Ordered by expected impact on leg hit probability and calibration. All are shadow-only; none is a promotion.

1. **Twin-fetch fix, all six sports (highest impact, lowest risk).** Add the standard twin ticker to the `fetch_markets` batch at the build stage (CLA-808 §1) and to `fast_parlay_placer.py:277`. Measure twin freshness per sport after the fix; target ≥ 90% of `*PROT` YES legs with a twin ≤ 90 min old. **Promotion criterion:** twin freshness ≥ 90% in a sport before any gate run in that sport.
2. **Per-sport `*PROT` mid vs twin mid.** For each sport, measure within-1c and within-2c rates on legs with fresh twin. **Prediction:** NBA > NFL > MLB > NHL > NCAAB > NCAAF. **Promotion criterion:** within-2c ≥ 80% in a sport before using the `*PROT` mid shortcut in that sport; otherwise use the twin mid directly.
3. **Per-sport protection payout rate.** For each sport, count scalar settlements on graded `*PROT` YES legs, excluding cancellations. **Promotion criterion:** ≥ 30 games per sport; report rate with Clopper-Pearson CI; use the per-sport rate in the protection-value calculation.
4. **Per-sport under-96c and 96c+ re-measurement.** Pre-register the 96c threshold per sport; measure on a fresh window (Jan 2027 for NBA/NFL, in-season for MLB/NHL, ≥ 20 games for NCAAB/NCAAF). Report hit rate, calibration slope, Brier score, game-clustered t, and all three scalar conventions. **Promotion criterion:** ≥ 200 legs and ≥ 20 game clusters per cell; out-of-window result confirms in-window sign.
5. **Injury sources for NFL, NHL, NCAAB, NCAAF, MLB.** Build before any gate run in those sports. **Promotion criterion:** feed age ≤ 2 h at build time; otherwise S4 HOLD applies and the sport is not testable.
6. **Steam shadow test