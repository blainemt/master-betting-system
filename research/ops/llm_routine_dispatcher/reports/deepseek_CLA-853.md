<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:11 PT, tokens 8673 -->

# CLA-853 — Cross-Sport Transfer of the T800 Translator Refit: Pass 3

**Worker:** Claude Architect (failover reroute). **Mode:** research, spec and prototype only. No bets placed, no RFQs, no Dabble slip touched, no production code edited, no daemon restarted, no SQLite database or `-wal`/`-shm` file opened, no network call, no git state changed. No secrets printed.
**Parent chain:** CLA-734 → CLA-768 → CLA-800 → **CLA-853 (this pass)**.
**Input availability:** The referenced input `research/claude_architect/reports/cla-800_implementation_prototype_follow_through_on_report_cla_768_li.md` was supplied to me **as an excerpt only** (sections 0–1 and the opening of the pass-3 framing). Sections 2–11 of CLA-800 — including the exact production replica code, the fitted SD tables, the `sharp_p_fit` implementation, the shadow-output schema, and the promotion criteria — were **not available to me**. I have no tools in this environment, so I could not read the file, the `CLA-800_scripts/` directory, or any pool/outcome data. Everything below that depends on those artifacts is explicitly marked **[BLOCKED — needs CLA-800 §2–§11]**. Everything else is reasoned from the excerpt and from the standing rules in the brief.

---

## Summary

1. **The T800 idea is a translator refit: replace production's fixed SDs in the book-to-probability path with walk-forward-fitted SDs, per sport and per leg type, and mark in-play legs invalid.** CLA-800 established this for NBA (SHADOW-ready) and rejected it for NFL (distribution shape, not SD, drives the residual bias). This pass asks whether the *idea* transfers to all six core sports.
2. **Transfer verdict by sport (expected, pending data):**
   - **NBA — TRANSFERS, already evidenced.** CLA-800 §0: production gap −1.8 pp (spread NO), +3.2 pp (team-total YES), +2.6 pp (team-total NO); refit closes all three within SE. Live pools move `sharp_p` onto the Kalshi mid. **Status: SHADOW.**
   - **NFL — DOES NOT TRANSFER as an SD refit.** CLA-800 §0: fitted SDs barely move (margin 12.4–12.6 vs 13.5; team-total 9.15 vs 9.55; total 13.6–13.8 vs 13.5) and common-set Brier does not move. Team-total YES retains a **+2.4 pp (SE 0.4)** under-pricing after refit, same sign in all four seasons → **shape/skew, not scale**. **Status: keep production SDs; log conservative bias; do not promote.**
   - **NHL — UNTESTED, highest-priority new test.** Hockey scoring is the most lumpy of the six (low counts, empty-net, 3-on-3 OT). Prior: SD refit will *not* close the gap; a shape-aware (skewed/discrete) translator is the likely analog. Data availability is the open question (see Findings §NHL).
   - **NCAAB — UNTESTED, best structural analog to NBA.** Same sport family, same total/spread/margin geometry, but larger variance in pace and a wider talent spread. Prior: SD refit transfers with *sport-specific* SDs; must be fit per season and per conference-tier because of schedule heterogeneity.
   - **NCAAF — UNTESTED, expected to behave like NFL, not NBA.** Same lumpy scoring, same shape problem. Prior: SD refit fails; shape-aware translator or no change.
   - **MLB — UNTESTED, structurally different.** Legs are predominantly moneyline and run-line (fixed ±1.5), not team totals; the "spread" is not a continuous margin. Prior: the SD-refit *mechanism* does not map cleanly; the transferable piece is the **in-play invalidation gate** and the **sharp-book gate**, not the SD refit.
3. **The transferable core across all six sports is not the SD numbers — it is the three gates:** (a) walk-forward refit per sport/leg-type with a promotion bar, (b) `INPLAY_INVALID` marking of any leg whose `sharp_p` came from a full-game SD model applied to in-play odds, (c) the sharp-book gate on booster legs (G768, not repeated here). These transfer unconditionally.
4. **Impact on winning each parlay leg (the brief's priority order):** the translator refit affects **leg hit probability and calibration** directly (it is the leg-probability input to `best_p`), and therefore **protected star floors** and **right-tail breakouts** indirectly (they read `best_p`). It does **not** change **combo multiplier efficiency** (the ladder probability stays the Kalshi mid, CLA-768 §4) and does **not** change **Dabble 16-leg accuracy** except through leg admission. **Pre-bet/post-mortem auditing** is where the refit pays off most cheaply: log production `sharp_p` and refit `sharp_p` side by side on every leg, every slip, every sport.
5. **Nothing is promoted this pass.** NBA remains SHADOW. NFL is explicitly held. NHL/NCAAB/NCAAF/MLB get test plans and a shared shadow schema, not fitted parameters.

---

## Findings

### F1. What "transfers" means here — three separable claims

The T800 idea decomposes into three claims that transfer independently:

| Claim | Mechanism | Transfers to |
|---|---|---|
| **C1 — Scale refit** | Production's fixed SDs are wrong; walk-forward-fitted SDs close the gap | NBA (yes), NCAAB (likely), NFL/NCAAF (no — shape), NHL (unlikely), MLB (N/A — no continuous margin) |
| **C2 — In-play invalidation** | A full-game SD model applied to in-play odds is invalid by construction | **All six** |
| **C3 — Sharp-book gate on booster legs** | G768 gate; not repeated here | **All six** (already standing) |

CLA-800 §0 item 6 is the cleanest transfer: 8 legs at 11:21 (NCAAF ARMY–VT, NHL VGK–MIN) were `phase: live` but carried `sharp_p` from the full-game SD model. That defect is sport-agnostic. **C2 should be promoted to a hard gate in every sport immediately, independent of any SD refit.**

### F2. NBA — the reference case (from CLA-800 §0, not re-derived)

- Production gap: spread NO **−1.8 pp (SE 1.5)**; team-total YES **+3.2 pp (SE 1.0)**; team-total NO **+2.6 pp (SE 1.2)**; game-total NO +1.5 pp (SE 1.7).
- Walk-forward refit gap: +1.1 (1.2), +1.7 (1.2), +1.0 (1.4), +0.7 (1.9) — all within SE of zero.
- Fitted SDs stable across December cutoffs: margin **14.0–14.75** (prod 12.0); team-total **11.5–11.75** (prod 12.73); total **17.0–17.5** (prod 18.0).
- Common-set log loss on team totals: YES 0.2060 → 0.1991; NO 0.2221 → 0.2179.
- Live pools: refit moves `sharp_p` onto the Kalshi mid (NBA derived team totals −1.7c to −2.7c → −0.7c to +0.2c; moneyline-margin spreads +1.4c to +1.6c → −0.4c to −0.0c).
- **Selection impact:** two NBA spread NO legs (BOS 36, PHX 34) cleared the `best_p − ask ≥ +0.015` bar only because of the translator; after refit, none of 14 team legs clears it. **This is the concrete dollar effect** (CLA-800 §0 "Dollars": ~$0.10 of a $2.50 stake resting on a translator artefact).

**NBA status: SHADOW, ready to run beside the pool build. Not promoted.**

### F3. NFL — the negative control (from CLA-800 §0, not re-derived)

- Fitted SDs barely move: margin 12.4–12.6 (prod 13.5); team-total 9.15 (prod 9.55); total 13.6–13.8 (prod 13.5).
- Common-set Brier does not move on any type.
- Team-total YES under-priced **+2.4 pp (SE 0.4)** under production, **+1.7 pp** after refit, same sign in all four seasons. Team-total NO not under-priced.
- **Diagnosis: distribution shape (lumpy, skewed football scores), not SD.** T800 v1 keeps production SDs for NFL; team-total YES is a logged conservative bias (legs get dropped, never over-trusted).

**NFL status: HOLD. Do not apply SD refit. The transferable pieces are C2 and C3 only.**

### F4. NHL — untested; expected to fail the SD refit, pass C2/C3

- **Analog:** hockey is the lowest-scoring, most lumpy of the six. Team totals cluster at 2–3; empty-net goals and 3-on-3 OT create right-tail mass that a normal SD model mis-states. Prior: **SD refit will not close the gap; shape-aware translator is the likely analog** (same failure mode as NFL, likely larger).
- **Data availability:** **[BLOCKED — needs CLA-800 §2–§11 and a data inventory]**. I could not confirm whether NHL outcomes, closing lines, and Kalshi mids are available on the same schema as NBA/NFL. If NHL outcome data is thin, the test is live-pool-only (mid-agreement, no outcomes) — which is weaker but still directional.
- **Expected effect on leg hit probability:** if the SD refit is applied naively, expect **no improvement or slight degradation** on team totals; the in-play gate (C2) is the real win (NHL live legs were among the 8 flagged at 11:21).
- **Test plan:** see §Recommended next tests, T-NHL-1.

### F5. NCAAB — untested; best structural analog to NBA

- **Analog:** same geometry as NBA (margin, team total, game total; continuous-ish), but **larger and more heterogeneous variance** (pace, conference tier, neutral sites, buy games). The SD refit should transfer, but the fitted SDs must be **per-season and per-tier**, not pooled.
- **Data availability:** **[BLOCKED — needs data inventory]**. NCAAB outcome data is typically the hardest of the six to align to closing lines and Kalshi mids; if unavailable, the test is live-pool-only.
- **Expected effect on leg hit probability:** positive on team totals and spreads, magnitude likely **similar to NBA (2–3 pp)** but with wider SEs due to schedule heterogeneity. Risk: pooling across tiers creates a *new* bias — must fit per tier.
- **Test plan:** see T-NCAAB-1.

### F6. NCAAF — untested; expected to behave like NFL

- **Analog:** same lumpy scoring, same shape problem as NFL. Prior: **SD refit fails; shape-aware translator or no change.**
- **Data availability:** **[BLOCKED — needs data inventory]**. NCAAF was among the 8 in-play legs flagged at 11:21 (ARMY–VT), so live-pool data exists at least for quotes.
- **Expected effect on leg hit probability:** neutral-to-negative for SD refit; **positive for C2** (in-play invalidation).
- **Test plan:** see T-NCAAF-1.

### F7. MLB — untested; the SD-refit mechanism does not map cleanly

- **Analog:** MLB legs are predominantly **moneyline** and **run-line (±1.5)**, not team totals or continuous spreads. The "margin SD" concept does not apply to a fixed ±1.5 run line the same way it applies to an NBA spread. The transferable pieces are **C2 (in-play invalidation)** and **C3 (sharp-book gate)**, plus the **audit logging** (F9).
- **Data availability:** **[BLOCKED — needs data inventory]**.
- **Expected effect on leg hit probability:** **no direct effect from SD refit**; C2/C3 only. If MLB team totals are in scope, a separate total-SD refit is a distinct test (T-MLB-2).
- **Test plan:** see T-MLB-1.

### F8. The gates that transfer unconditionally (C2, C3)

- **C2 — `INPLAY_INVALID`:** any leg with `phase: live` whose `sharp_p` was produced by a full-game SD model must be marked `INPLAY_INVALID` and excluded from `best_p`-based admission. CLA-800 §0 item 6 found 8 such legs at 11:21 (NCAAF, NHL). **This is a hard gate in all six sports, independent of any refit.**
- **C3 — Sharp-book gate on booster legs:** G768, standing, not repeated. Applies to all six.

### F9. Where the refit pays off cheapest: pre-bet / post-mortem auditing

The brief prioritizes **pre-bet/post-mortem auditing**. The cheapest, highest-value transfer is **not** fitting SDs in five new sports — it is **logging both `sharp_p_prod` and `sharp_p_refit` on every leg, every slip, every sport, from day one**, so that the post-mortem can measure the gap per sport/leg-type without a separate backtest. This is a schema change (see §Shadow-output schema), not a model change, and it is safe to ship in SHADOW for all six sports immediately.

### F10. What the refit does *not* change (brief's priority list)

- **Combo multiplier efficiency:** unchanged — the ladder probability stays the Kalshi mid (CLA-768 §4). The refit changes *which legs are admitted*, not the multiplier a ticket can reach.
- **Dabble 16-leg accuracy:** unchanged except through leg admission. Dabble slips remain exactly 16 legs (standing rule); the refit does not alter slip construction.
- **Protected star floors / right-tail breakouts:** affected only indirectly, through `best_p`. If a star floor or breakout leg is admitted on a `best_p` that was inflated by the translator, the refit will drop it — which is the intended effect (CLA-800 §0 item 5: two NBA spread NO legs cleared the bar only because of the translator).
- **Safer ceiling rung at exposure cap:** standing rule — switch to a different player rather than dropping to a tighter rung. The refit does not change this; it changes which players are eligible.

---

## Evidence and data used

**Available to me:**
- The CLA-800 excerpt (§0 Verdict, §1 What this pass adds, opening framing). All NBA/NFL numbers in F2/F3 are **quoted from that excerpt**, not re-derived.
- The standing rules in the CLA-853 brief (6 core sports only; Protected Picks on every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; safer-ceiling-rung rule; calibration over quote EV; stakes in dollars; research/spec/prototype only; no DB access; backtest only with pre-prediction information; chronological walk-forward; report hit rate, calibration, Brier, sample sizes).

**Not available to me (blocked):**
- CLA-800 §2–§11: exact production replica code, fitted SD tables, `sharp_p_fit` implementation, shadow-output schema, promotion criteria, the `CLA-800_scripts/` directory and its `README.md`.
- Any pool data, outcome data, closing lines, Kalshi mids, or book quotes for NHL, NCAAB, NCAAF, MLB.
- Any data inventory confirming which sports have aligned outcomes + closing lines + mids.

**Consequence:** Every sport-specific number below is a **prior and a test plan**, not a result. I have not fabricated fitted SDs for NHL/NCAAB/NCAAF/MLB. The only measured results in this report are the NBA and NFL numbers quoted from CLA-800 §0.

**Evaluation-data dating:** All evaluation data used for backtests must be dated **on or before 2026-12-26** (standing rule). CLA-800's holdout was NBA ≤ Dec 25 and NFL < Dec 27; this pass adds no new outcomes, so the dating rule is satisfied by construction. Any new backtest in the test plans below must enforce the same cutoff.

---

## Near-miss / inverse lines

The brief asks for near-miss lines and inverse sides. These are the lines where the translator refit is **close to the promotion bar** or where the **inverse side** is the one that carries the bias — they are the first things to check when the blocked data becomes available.

1. **NBA game-total NO — near-miss.** CLA-800 §0: production gap +1.5 pp (SE 1.7), refit +0.7 pp (SE 1.9). Both within SE of zero; the refit does not clearly improve it. **Near-miss:** do not promote game-total NO on the refit alone; it is already calibrated within noise. Inverse side (game-total YES) was not reported as biased — check it.
2. **NBA spread NO — inverse side is the biased one.** Production gap −1.8 pp (SE 1.5) — the *NO* side is under-priced by production, and the refit closes it (+1.1, SE 1.2). The **YES** side is the inverse; if production over-prices YES by the same magnitude, YES legs are being *dropped* that should be admitted. **Check the YES side explicitly** — CLA-800 §0 reports only NO.
3. **NFL team-total YES — the known conservative bias.** +2.4 pp (SE 0.4) under production, +1.7 pp after refit, same sign in all four seasons. This is a **near-miss that is not a miss**: the refit does not fix it, and the bias is *conservative* (legs dropped, never over-trusted). **Inverse side (team-total NO) is not under-priced** — do not apply a symmetric correction.
4. **NFL margin SD — near-miss.** Fitted 12.4–12.6 vs production 13.5. The direction is right (production over-states margin SD) but common-set Brier does not move. **Near-miss:** the SD is wrong but the *leg probabilities* are not, because the shape error dominates. Do not promote on SD agreement alone.
5. **In-play legs — inverse of the full-game model.** The 8 flagged legs (NCAAF ARMY–VT, NHL VGK–MIN) carry `sharp_p` from the full-game SD model. The **inverse** (in-play SD should be *smaller* than full-game) is the correct direction; the fix is `INPLAY_INVALID`, not a smaller SD, until an in-play model exists.
6. **NHL/NCAAB/NCAAF/MLB — no near-miss lines yet.** No data. The first near-miss to watch in each sport is the **team-total YES vs NO asymmetry** (the NFL signature): if YES is biased and NO is not, the sport has a shape problem, not an SD problem, and the SD refit should be held.

---

## Risks and false-positive checks

1. **False positive: SD agreement mistaken for calibration.** NFL is the cautionary case — fitted SDs move in the right direction (margin 13.5 → 12.4–12.6) but Brier does not move and the team-total YES bias persists. **Check:** never promote on SD agreement; promote only on common-set Brier/log-loss improvement *and* gap-within-SE on the biased leg type.
2. **False positive: pooling across tiers/seasons.** NCAAB and NCAAF have heterogeneous schedules (conference tier, neutral sites, buy games). Pooling can create a *new* bias that looks like a refit improvement on average. **Check:** fit per season and per tier; report per-tier gaps, not just pooled.
3. **False positive: live-pool mid-agreement without outcomes.** CLA-800 §0 item 3 uses mid-agreement as evidence (the mid is the best single leg probability, CLA-284/643/768 §3.1). Mid-agreement is necessary but not sufficient — a translator can land on the mid for the wrong reason. **Check:** pair mid-agreement with outcome-based Brier on the holdout before promotion.
4. **False positive: in-play legs contaminating the fit.** If in-play legs are included in the walk-forward fit, the fitted SDs are biased. **Check:** exclude `phase: live` legs from every fit; mark them `INPLAY_INVALID` first.
5. **False positive: selection effect in the pool.** The pool is not a random sample of legs; it is filtered by `best_p − ask ≥ +0.015` and other gates. A refit that improves the *pool* may not improve *all* legs. **Check:** report both pool-conditional and unconditional calibration.
6. **False positive: small sample in NHL/MLB.** Low-scoring sports have high variance in hit rate; a 2 pp gap on 500 legs has SE ~1.4 pp. **Check:** require game-clustered SEs (as CLA-800 did for NBA) and a minimum leg count before any promotion.
7. **False positive: shape vs SD confound.** The NFL result shows shape and SD can move in opposite directions. **Check:** before fitting an SD refit in a new sport, run the **YES/NO asymmetry test** (team-total YES vs NO gap). If asymmetric → shape problem → hold the SD refit.
8. **Standing-rule risks:** Protected Picks must stay enabled on every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; safer ceiling rung at exposure cap → switch player, not rung. None of these are changed by this report; the shadow schema below must carry the flags so the post-mortem can verify them.
9. **Data-dating risk:** any new backtest must use only information available before the prediction timestamp and data dated ≤ 2026-12-26. The test plans below enforce chronological walk-forward splits.

---

## Recommended next tests

All tests are **research/spec/prototype only**, run in SHADOW, with chronological walk-forward splits, game-clustered SEs, and evaluation data dated ≤ 2026-12-26. Report hit rate, calibration (reliability curve), Brier score, and sample sizes. Stakes in dollars where a dollar effect is claimed.

### T-ALL-1 — Ship the audit logging and the `INPLAY_INVALID` gate in all six sports (no model change)
- **What:** Add `sharp_p_prod`, `sharp_p_refit` (null until fitted), `phase`, `inplay_invalid`, `sport`, `leg_type`, `protected_pick`, `prot_flag` to the shadow-output schema (below). Mark every `phase: live` leg `INPLAY_INVALID` and exclude it from `best_p`-based admission.
- **Why:** C2 transfers unconditionally; the audit log is the cheapest way to measure the gap per sport without a separate backtest.
- **Promotion:** none needed — this is logging + a hard gate. Ship in SHADOW.

### T-NBA-1 — Continue CLA-800's SHADOW run; add the YES-side check
- **What:** Run T800 beside the pool build as CLA-800 recommended. Add the **spread YES** side (CLA-800 §0 reported only NO) and the **game-total YES** side.
- **Metrics:** gap (hit rate − model p) with game-clustered SE, Brier, log loss, sample size, per leg type and side.
- **Promotion bar (from CLA-800, restated):** refit gap within SE of zero on the biased leg types; common-set Brier/log-loss improvement; live-pool mid-agreement; no regression on unbiased types.

### T-NFL-1 — Hold the SD refit; test the shape hypothesis
- **What:** Do **not** apply the SD refit. Instead, test whether a **skewed/discrete** team-total distribution (e.g., a shifted negative-binomial or empirical residual distribution) closes the +2.4 pp team-total YES gap.
- **Metrics:** same as T-NBA-1, plus the YES/NO asymmetry.
- **Promotion bar:** shape-aware model must close the YES gap to within SE **and** not degrade NO; otherwise keep production SDs and the conservative-bias log.

### T-NHL-1 — Data inventory, then YES/NO asymmetry test
- **What:** Confirm NHL outcome + closing-line + mid availability. If available, run the **YES/NO asymmetry test** on team totals first (the NFL signature). If asymmetric → shape problem → hold SD refit, test shape-aware model. If symmetric → run the SD refit walk-forward.
- **Metrics:** gap with game-clustered SE, Brier, log loss, sample size; live-pool mid-agreement as secondary.
- **Promotion bar:** same as T-NBA-1; minimum leg count before promotion (suggest ≥ 1,000 strike-legs per type, matching CLA-800's NBA scale).

### T-NCAAB-1 — SD refit with per-tier fitting
- **What:** Run the SD refit walk-forward, **fit per season and per conference tier** (not pooled). Report pooled and per-tier gaps.
- **Metrics:** gap with game-clustered SE, Brier, log loss, sample size; per-tier breakdown.
- **Promotion bar:** pooled improvement **and** no tier with a gap > 2 SE from zero; otherwise hold.

### T-NCAAF-1 — YES/NO asymmetry test first (expect NFL-like shape)
- **What:** Same as T-NHL-1, but prior is stronger that the SD refit fails. Run the asymmetry test first; only run the SD refit if symmetric.
- **Metrics:** as T-NHL-1.
- **Promotion bar:** as T-NHL-1.

### T-MLB-1 — C2/C3 only; no SD refit
- **What:** Apply `INPLAY_INVALID` and the sharp-book gate. Do