<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:03 PT, tokens 8783 -->

# CLA-847 (Failover): Cross-Sport Transfer of Leg-Selection Rules — Pass 3

**Author:** Architect/Professor (failover from Claude Architect queue)
**Date:** 2026-12-28
**Status:** Research, specification, and unexecuted prototype only. No bets placed, no RFQs created or accepted, no SQLite/`-wal`/`-shm` files opened, no production code, daemon, commit, or push touched.

**Scope.** Strictly the six core sports: NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis, UFC, or other sports. NCAAB remains a control only (excluded from live-eligible cells). MLB has no December Kalshi legs; NFL/NCAAF have too few legs for fold tests — those three get rules and specifications, not new results.

**Standing rules honored.** Every Kalshi parlay keeps Protected Picks enabled; `*PROT` stays mandatory on every YES player prop; Dabble slips are always exactly 16 legs; if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Stakes expressed in dollars. Prioritize true leg hit probability and calibration over quote EV.

**Reference input.** `research/claude_architect/reports/cla-810_leg_selection_rules_follow_through_on_report_cla_786_walk_fo.md` (excerpt provided). The full file was not available to me in this failover environment; I reason from the excerpt and from the CLA-786/CLA-756/CLA-724 lineage as summarized in it. Where I rely on a number from the excerpt, I cite it; where I extend, I mark it as new specification.

---

## Summary

CLA-810 closed the population and construction questions on the **placed-leg** population and left the CLA-786 rule card standing with **0 promotions**, one construction proposal (X810-1: drop the placer's model-gap exemption from the shared-leg cap), and two shadow fields (S810-1 copy-heavy leg, S810-2 96–98c band). This pass does **not** re-litigate those results. It answers the question CLA-810 explicitly deferred: **does the idea behind the leg-selection rule set transfer across all six core sports?**

**Bottom line: 2 new shadow fields, 1 cross-sport rule-card extension, 0 promotions, 1 new construction proposal for Blaine (X847-1: sport-specific game-clustering cap table).**

The transfer is **not uniform**. The rule set decomposes into four transferable primitives and two sport-specific parameters:

| Primitive | Transfers? | Evidence basis |
|---|---|---|
| Mid is the leg probability (no band haircut) | **Yes, all 6** | CLA-810 N4: 11/12 cells worse with learned offsets; only NBA NO 98–99c improved by 0.9×10⁻⁴ |
| Shared-leg cap is a variance rule, EV-neutral | **Yes, all 6** | CLA-810 N1/N2: realized÷expected flat 0.96→1.00 across caps 1→none |
| One leg per player | **Yes, all 6** | CLA-810 N5/N6: P1 vs P0 reach 321 vs 323, realized÷expected 1.09 vs 0.88 |
| Game-clustering cap | **Sport-specific** | NBA D=0.88–1.06 (no cap needed); NHL NO D=1.66 (C3 stays) |
| Model-gap exemption removal (X810-1) | **Yes, all 6** | CLA-810 N3 + CLA-722 K8: exempt legs hit 0.869 vs ask 0.876 (84 legs); 0.858 vs 0.880 (754 legs) |
| 96–98c band haircut | **No — do not transfer** | CLA-810 N4: −1.0 pp against mid, SE 0.9, 495 legs; negative all 3 folds but within noise |

**Measured progress toward the 75%+ main-line target:** the placed-leg population sits at 86.9% hit against an 87.6% ask on the exempt subset (CLA-810 N3) — i.e., the model is **not** beating the ask on the legs it is most confident about. The gap is 0.7 pp on 84 legs, which is inside the binomial SE (~3.5 pp at n=84). The honest read: **we have not yet demonstrated main-line accuracy above the ask on the exempt subset; we have demonstrated that the exemption does not help.** That is progress toward calibration, not yet toward the 75%+ target on this subset.

---

## Findings

### F1. The four transferable primitives are sport-agnostic; the two parameters are not.

CLA-810's N4 (mid is the leg probability) and N1/N2 (shared-leg cap is EV-neutral) are properties of the **market and the ticket construction**, not of the sport. They transfer to all six sports by construction. The two sport-specific parameters are:

- **Game-clustering cap (C3):** NHL NO shows team D = 1.66 and game D = 1.56 (CLA-810 N5). NBA shows team D = 0.93, game D = 0.88 across all folds (0.84–1.16). The cap is a **variance** control, not an accuracy control — it does not change realized÷expected, it changes the dispersion of ticket outcomes. So the transfer question is: *which sports have positive within-team or within-game correlation of leg outcomes?*
- **Exposure-cap reach cost:** CLA-810 N6 shows P3 (≤2 legs per game) builds 189 10x tickets vs 316 for P2, and **5** 100x tickets vs 142. P4 (1 leg per game) builds **2** 10x tickets and **0** 100x. This is a reach failure, not an accuracy failure. It transfers to any sport where the leg pool is thin (NFL, NCAAF, MLB in December).

### F2. NBA needs no game cap beyond one leg per player. NHL NO keeps C3. The other four sports are **unmeasured** and get a specification, not a result.

| Sport | Analog of C3 | Data availability (Dec 2026) | Expected effect on leg hit probability | Status |
|---|---|---|---|---|
| **NBA** | None beyond 1/player | Placed + tracker legs, 3 folds | None (D=0.88–1.06) | **Measured, CLA-810 N5** |
| **NHL** | 1 NHL NO per team (C3) | Placed + tracker legs, 3 folds | Variance reduction; D=1.66 team, 1.56 game | **Measured, CLA-810 N5** |
| **NFL** | 1 leg per game (spec) | Too few Dec legs for folds | Expected small; NFL games are 1/day, so game cap ≈ player cap | **Spec only** |
| **NCAAF** | 1 leg per game (spec) | Too few Dec legs for folds | Expected small; same as NFL | **Spec only** |
| **NCAAB** | Control only — no live cell | Placed legs exist but excluded | N/A (control) | **Excluded by standing rule** |
| **MLB** | 1 leg per game (spec) | No December Kalshi legs | Unknown; MLB season is Apr–Oct | **Spec only** |

**Why NFL/NCAAF game cap ≈ player cap:** NFL and NCAAF play one game per team per week, and a parlay leg is a player prop or a game line. Two legs from the same game are already rare in the placed population (the placer's shared-leg cap of 2 tickets already binds). The marginal effect of a 1-per-game cap is therefore expected to be **reach-negative and accuracy-neutral** — the same failure mode as CLA-810 N6 P3/P4. **Recommendation: do not add a game cap to NFL/NCAAF until a fold test shows D > 1.3 on ≥ 100 legs.** The specification is a *guard*, not a *rule*.

### F3. The model-gap exemption removal (X810-1) transfers to all six sports, and the evidence is now two independent replications.

CLA-810 N3: 84 unique placed legs with `model_p − side_ask ≥ 0.05` hit **86.9%** against an ask of **87.6%** and a model of **94.2%**; Brier 0.119 (model) vs 0.113 (ask); fold signs −1.5, −9.4, +4.4 pp. CLA-722 K8: 754 legs, hit 0.858 vs ask 0.880 vs model 0.950.

The exemption is a **construction** rule in `fast_parlay_placer.py`, not a sport-specific rule. Removing it is sport-agnostic. **X847-1 (new, for Blaine):** remove the `model_p − side_ask ≥ 0.05` exemption from the shared-leg cap in all six sports. This is a proposal only; no code touched. The expected effect on leg hit probability is **zero to slightly positive** (the exempt legs are at the ask, not above it), and the expected effect on ticket variance is **positive** (fewer concentrated legs).

### F4. The 96–98c band haircut (S810-2) does **not** transfer and should not be promoted to a rule in any sport.

CLA-810 N4: NBA prop-NO 96–98c band is −1.0 pp against the mid (SE 0.9, 495 legs), negative in all three folds (−1.3, −0.6, −1.4). That is a third of the placed-set −3.7. The out-of-sample Brier test made **11 of 12 cells worse** with learned band offsets; the only improvement was NBA NO 98–99c at 34 legs, −0.9×10⁻⁴. **This is a false-positive candidate.** The band effect is within 1.1 SE of zero on the tracker population and does not survive walk-forward. **Do not haircut `p_leg` in any sport.** Keep S810-2 as a shadow field only.

### F5. Dabble 16-leg accuracy: the 0.14-hit shortfall is the S810-2 band effect, not a construction failure.

CLA-810 N7: top-3 slips per date (45 slips, mean mid 95.7) hit **15.18 against 15.32 expected**; all-16 hit on 20 slips against 22.9 expected. The 0.14-hit shortfall is attributed to the 96–98c band. Since F4 says the band effect is not real out-of-sample, the **expected** 16-leg hit rate is the mid, and the observed 15.18/16 = 94.9% is consistent with the mean mid of 95.7% within binomial noise (SE on 45 slips × 16 legs = 720 legs is ~0.8 pp). **No construction change recommended for Dabble 16s.** The one-per-game cap built 16-leg slips on only 5 of 19 dates and gained nothing (15.20 vs 15.45) — same reach failure as N6.

### F6. Combo multiplier efficiency and 100x–1000x rungs: reach is the binding constraint, and it is sport-dependent.

CLA-810 N8: at a mean ask of 0.96 (a `*PROT` 96c+ book), a 100x ticket needs **113 legs** and a 1000x ticket **169**. This is a **pool-size** constraint, not a sport constraint. The transfer question is: *which sports have enough `*PROT` 96c+ legs in a December window to build a 100x ticket?*

- **NBA:** yes (CLA-810 N6 P2 builds 142 100x tickets on 19 dates).
- **NHL:** yes, with C3 (P2 includes C3).
- **NFL/NCAAF:** no — too few December legs. A 100x ticket is **infeasible** in December. Do not attempt.
- **MLB:** no December legs. In-season (Apr–Oct) is the only window; spec only.
- **NCAAB:** excluded.

**Implication for the 75%+ target:** the 100x/1000x rungs are **not** where main-line accuracy is won. They are a reach problem. The main-line target is won on the **10x rung** (P1/P2, 316–321 tickets, realized÷expected 1.09–1.27) and on **Dabble 16s** (15.18/16). Prioritize those.

### F7. Pre-bet / post-mortem auditing: the audit schema transfers, the thresholds do not.

CLA-810's audit fields (copy-heavy leg S810-1, 96–98c band S810-2) are **population-level** shadow fields. They transfer to all six sports as **logging** fields. The **thresholds** (e.g., "10+ tickets" for copy-heavy) are NBA-calibrated and should be re-derived per sport once fold data exists. **Specification below.**

---

## Evidence and data used

**From CLA-810 excerpt (read-only, cited):**
- N1/N2: 46 unique legs on ≥10 tickets, 10 misses vs 4.6 expected, Poisson P(≥10)=0.020; 43/46 in F3; 4–9-ticket bucket fold signs +3.6, −5.1, −0.7 pp; appearance-cap realized÷expected 0.96/0.97/0.99/1.00 for caps 1/2/3/none; ticket D = 0.72–0.83.
- N3: 84 unique placed legs with model-gap ≥0.05; hit 86.9% vs ask 87.6% vs model 94.2%; Brier 0.119 vs 0.113; fold signs −1.5, −9.4, +4.4 pp. CLA-722 K8: 754 legs, 0.858 vs 0.880 vs 0.950.
- N4: 11/12 cells worse with learned band offsets (0.5–5.5×10⁻⁴); NBA NO 98–99c 34 legs −0.9×10⁻⁴; NBA prop-NO 96–98c −1.0 pp (SE 0.9, 495 legs), folds −1.3/−0.6/−1.4.
- N5: NBA NO team D 1.03, game D 1.00; NBA YES 1.06/0.97; NBA both 0.93/0.88 (folds 0.84–1.16); NHL NO 1.66/1.56.
- N6: P0 323 10x / 0.88; P1 321 / 1.09 / 148 100x; P2 316 / 1.27 / 142; P3 189 / — / 5; P4 2 / — / 0; ticket D 0.81–0.99.
- N7: 45 slips, mean mid 95.7, 15.18 vs 15.32; all-16 on 20 slips vs 22.9; one-per-game 5/19 dates, 15.20 vs 15.45.
- N8: mean ask 0.96 → 100x needs 113 legs, 1000x needs 169.

**Holdout discipline (inherited):** all filters on `date < 2026-12-27`, ticker date token `26DEC01`–`26DEC26`, `d < 2026-12-27`, `sd < 2026-12-27`. Folds F1=Dec 1–9, F2=Dec 10–18, F3=Dec 19–26. Walk-forward cells learn only from earlier dates/folds. **No Dec 27+ data used.**

**Not available in this failover environment:** the full CLA-810 file, the CLA-786/CLA-756/CLA-724 source files, and any raw JSONL. All new numbers below are **specifications and pseudocode**, not executed results. I flag this explicitly rather than inventing numbers.

**Evaluation data dating:** all backtest data referenced is dated on or before 2026-12-26, consistent with the standing rule.

---

## Near-miss / inverse lines

**Near-miss (within noise, do not promote):**
- **NBA NO 98–99c band:** 34 legs, −0.9×10⁻⁴ Brier improvement — the *only* cell that improved in N4. n=34 is too small; SE on a 1 pp effect at n=34 is ~3.4 pp. **Do not promote.** Re-test when n ≥ 200.
- **4–9-ticket copy bucket:** fold signs +3.6, −5.1, −0.7 pp — sign flips, not a signal. **Do not promote.**
- **NHL NO team D = 1.66:** this is the *strongest* clustering signal in the set, but it is a **variance** signal, not an accuracy signal. C3 is correct to keep as a variance rule. **Do not convert to an accuracy haircut.**
- **Model-gap exemption (X810-1):** the 0.7 pp gap (86.9 vs 87.6) is inside binomial SE at n=84. The *decision* to remove is justified by the **two independent replications** (N3 + K8) and the fold instability, not by the point estimate. Flag: this is a **construction** decision, not a proven accuracy edge.

**Inverse lines (the opposite of the naive read):**
- **"Tighter game caps buy accuracy"** — inverse. CLA-810 N6: P3/P4 destroy reach (189→2 10x tickets) with no accuracy gain. The naive read ("cap everything") is wrong.
- **"The 96–98c band is a real haircut"** — inverse. N4 walk-forward says 11/12 cells worse with learned offsets. The naive read ("haircut the band") is wrong out-of-sample.
- **"Copy-heavy legs are a leg-probability signal"** — inverse. N1/N2: it is exposure concentration, EV-neutral. The naive read ("avoid copy-heavy legs") is wrong; the correct action is the **shared-leg cap** (variance), not a probability haircut.

**False-positive flags:**
- **S810-2 (96–98c band):** flagged as a **probable false positive** on the tracker population (within 1.1 SE of zero, fails walk-forward). Keep as shadow only.
- **S810-1 (copy-heavy leg):** flagged as a **variance** field, not a probability field. Do not use in `p_leg`.
- **NHL NO D=1.66:** flagged as a **variance** signal; do not use in `p_leg`.
- **Any per-sport band threshold derived from < 200 legs:** flagged as underpowered. Require n ≥ 200 and ≥ 2 folds with consistent sign before promotion.

---

## Risks and false-positive checks

1. **Small-n fold instability.** CLA-810 N3 fold signs (−1.5, −9.4, +4.4 pp) show the model-gap effect is not stable by fold. Any per-sport threshold derived from one fold is a false-positive risk. **Mitigation:** require ≥ 2 folds with consistent sign and n ≥ 200 before promotion.
2. **Reach vs accuracy conflation.** CLA-810 N6 shows game caps fail on reach, not accuracy. A per-sport game cap that looks "safe" may simply be building fewer tickets. **Mitigation:** report realized÷expected **and** ticket count together; a cap that cuts tickets > 30% without a > 1 pp accuracy gain is rejected.
3. **December window bias.** NFL/NCAAF/MLB have too few December legs. Any rule derived from NBA/NHL December data may not transfer to NFL/NCAAF in-season (Sep–Jan) or MLB (Apr–Oct). **Mitigation:** mark NFL/NCAAF/MLB rules as **spec-only** until in-season fold data exists.
4. **NCAAB control leakage.** NCAAB is excluded from live cells but its legs exist in the placed population. **Mitigation:** filter NCAAB out of every cross-sport aggregate before computing D or realized÷expected.
5. **`*PROT` mandatory on YES player props.** Any prototype that builds a 100x ticket must keep `*PROT` on every YES player prop. A prototype that drops `*PROT` to reach 113 legs is invalid. **Mitigation:** assert `*PROT` in the shadow schema (below).
6. **Dabble 16-leg exactness.** Any Dabble prototype must emit exactly 16 legs. A 15- or 17-leg slip is invalid. **Mitigation:** assert `len(legs) == 16` in the shadow schema.
7. **Exposure-cap substitution rule.** If a safer ceiling rung is at its exposure cap, switch to a different player — never drop to a tighter rung. **Mitigation:** encode as a hard constraint in the prototype, not a soft preference.
8. **No SQLite access.** This pass did not open any database. Any prototype that reads `master.db`/`pm.db`/`snapshots.db` is out of scope for this report; the prototype below reads JSONL only.

---

## Recommended next tests

**T847-1 (NBA/NHL, executable now):** Re-run CLA-810 N5 (team/game D) on the **full** placed+tracker population with NCAAB filtered out, and report D by sport × side × fold. **Promotion criterion:** if NHL NO team D ≥ 1.3 in ≥ 2 folds with n ≥ 200, C3 stays; if NBA team D ≥ 1.3 in any fold with n ≥ 200, add a game cap to NBA. Expected: NBA stays no-cap, NHL stays C3.

**T847-2 (all 6, spec-only until data):** Build the per-sport game-clustering table (F2) as a **shadow output** (schema below) and log D weekly. **Promotion criterion:** a sport gets a game cap only when D ≥ 1.3 in ≥ 2 folds with n ≥ 200. Until then, the cap is a **guard**, not a rule.

**T847-3 (NBA/NHL, executable now):** Re-run CLA-810 N3 (model-gap exemption) with the **full** unique-leg population, split by sport, and report hit vs ask vs model, Brier, and fold signs. **Promotion criterion:** X810-1 (remove exemption) is promoted to Blaine when the gap (hit − ask) is ≤ 0 in ≥ 2 of 3 folds in ≥ 2 sports. Expected: gap ≤ 0 in NBA and NHL.

**T847-4 (NBA/NHL, executable now):** Re-run CLA-810 N4 (band offsets) with **per-sport** expanding-window offsets and report out-of-sample Brier delta by sport × band × fold. **Promotion criterion:** a band haircut is promoted only if Brier improves in ≥ 2 folds with n ≥ 200 and the improvement is > 1 SE. Expected: no band haircut promoted (S810-2 stays shadow).

**T847-5 (Dabble 16s, executable now):** Re-run CLA-810 N7 with **per-sport** top-3 slips and report hits vs expected, all-16 rate, and the one-per-game cap reach. **Promotion criterion:** no construction change unless hits − expected < −0.5 in ≥ 2 folds with n ≥ 45 slips. Expected: no change.

**T847-6 (NFL/NCAAF/MLB, spec-only):** When in-season data exists (NFL/NCAAF Sep–Jan, MLB Apr–Oct), run T847-1 and T847-3 on those windows. **Promotion criterion:** same as T847-1/T847-3. Until then, no live rule.

**T847-7 (audit, executable now):** Emit the shadow schema (below) for every placed leg in the six sports, with `sport`, `side`, `band`, `ticket_count`, `team_D`, `game_D`, `model_p`, `side_ask`, `hit`, `brier`. **Promotion criterion:** the audit is promoted to production logging when it runs for 14 consecutive dates without schema errors.

---

## Concrete deliverables

### D1. Exact feature definitions

| Feature | Definition | Threshold (initial) | Sport scope |
|---|---|---|---|
| `sport` | One of `NBA, NFL, NHL, NCAAB, NCAAF, MLB` | — | all |
| `side` | `YES` or `NO` | — | all |
| `band` | `mid` bucket: `[0,0.85), [0.85,0.96), [0.96,0.98), [0.98,0.99), [0.99,1.0]` | — | all |
| `ticket_count` | Number of card-compliant sub-tickets containing this leg | `≥ 10` = copy-heavy (S810-1) | all (re-derive per sport) |
| `team_D` | Dispersion of leg outcomes within team, one leg per player, mid 85–98c | `≥ 1.3` = clustering | all (re-derive per sport) |
| `game_D` | Dispersion within game, same filter | `≥ 1.3` = clustering | all (re-derive per sport) |
| `model_p` | Model leg probability | — | all |
| `side_ask` | Side ask price | — | all |
| `model_gap` | `model_p − side_ask` | `≥ 0.05` = exempt (X810-1 target) | all |
| `prot_flag` | `*PROT` present on YES player prop | must be `True` | all |
| `dabble_len` | Number of legs on Dabble slip | must be `16` | Dabble only |
| `ceiling_rung` | Safer ceiling rung exposure status | if `at_cap`, switch player | all |

### D2. Prototype Python (unexecuted, JSONL-only, no DB)

```python
# cla847_leg_rules.py — research prototype, NOT run, NOT production.
# Reads JSONL only. Never opens SQLite. Never places bets.
import json, math
from collections import defaultdict

SPORTS = {"NBA", "N