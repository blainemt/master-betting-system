<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:05 PT, tokens 8785 -->

# CLA-849 — Cross-Sport Transfer of Leg-Selection Rules (pass 3): follow-through on CLA-812

**Worker:** Claude Architect (failover) — research, specification and prototype only.
**Date:** 2026-12-28 (pass 3).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis, UFC or other sports.
**Labels:** **[M]** measured in this run · **[V]** read from a repo file or an earlier report · **[H]** design choice · **[U]** not verified.

> **Failover disclosure (read first).** This pass was rerouted from the Claude Architect queue and I have **no tools beyond my own environment**. The referenced input `research/claude_architect/reports/cla-812_leg_selection_rules_follow_through_on_report_cla_788_walk_fo.md` was supplied to me **only as an excerpt** (Executive summary + §1 + the first lines of §2). I could **not** open `CLA-754_scripts/gl754.jsonl`, `CLA-725_scripts/legs725.jsonl`, `CLA-788_scripts/bl788.jsonl`, `data/prewarm_pool/*`, `lsr812_shadow.py`, or any database. **Every number below is either quoted from the CLA-812 excerpt [V] or is a design specification [H]. Nothing in this pass is [M].** Where a measurement is required to promote a rule, the test plan says exactly what to measure and where. No SQLite database, `-wal`/`-shm` or box-store file was opened; no production file was edited; no bet, RFQ, daemon action or git write was made; no secret was printed.

---

## Summary

1. **The CLA-812 verdict stands and is the starting point, not the subject.** Nothing reached forward t ≥ 3; X1′/X2′/X3 are integrity rules; L0 (rung feasibility), L4 (NFL total k ≥ 2.0) and the never-tighter swap guard are shadow/integrity rules pending Blaine's yes; X2a is withdrawn. [V]
2. **This pass answers the question CLA-812 left open: does the *idea* behind the leg-selection rules transfer to the other five sports?** The idea decomposes into six transferable primitives — (P1) protected-star floor, (P2) right-tail breakout, (P3) independent extreme tail-total/spread booster, (P4) 16-leg Dabble accuracy, (P5) combo-multiplier efficiency, (P6) pre-bet/post-mortem audit. Each has a sport-specific analog, a data-availability grade, an expected effect on leg hit probability, and a test plan below.
3. **The single most transferable finding is P5 (width, not lead, decides multiplier efficiency).** CLA-812 measured the ask overstating the hit rate by 0.2 / 1.0 / 3.5 pp at 0–1c / 2–4c / ≥ 5c widths, compounding to a fair-value ratio of 0.97 / 0.88 / 0.63 on a 12-leg ticket. [V] That mechanism is **sport-agnostic** — it is a property of the quote, not the game — so it should transfer to all six sports with the same thresholds. **Expected effect on leg hit probability: 0 pp** (it is a pricing/efficiency rule, not a hit-probability rule). **Expected effect on combo-multiplier efficiency: large and positive** wherever the book's ask width is wide.
4. **The least transferable finding is P3 (independent extreme tail booster).** CLA-812 found NFL totals are the one fat tail (Normal overstates 93%+ bins by 0.6–0.7 pp; 1.17 pp at 2σ, SE 0.40) and set L4 = k ≥ 2.0σ for NFL total boosters. [V] The analog for the other sports is **not** "copy L4" — it is "run the same walk-forward Normal-vs-ECDF-vs-blend test per sport × family and only set a k-floor where the fat tail is measured." NHL totals and NCAAB totals are the two priors most likely to show a fat tail (high-variance, low-scoring, key-number-adjacent); NBA/NFL spreads and MLB totals are the priors least likely. **All [H] until measured.**
5. **P1 (protected-star floor) has a clean cross-sport analog but a different binding constraint per sport.** CLA-812 measured NBA *PROT floors narrowing from 79% wide (≥ 5c) at ~13 h before tip to 4% at ~5 h, with only 12.5% → 5.9% at ask ≥ 96c. [V] The analog: **NFL/NCAAB/NCAAF player props** (passing yards, receiving yards, rushing yards, points/rebounds/assists) have the same "protected floor widens as lead shrinks" structure; **NHL/MLB** have thinner prop markets and the floor may be *absent* rather than narrow — which is a different failure mode (no protected rung at all) and must be flagged, not silently skipped. Standing rule restated: *PROT stays mandatory on every YES player prop; if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung.
6. **P4 (Dabble 16-leg accuracy) is the hardest to transfer because the constraint is combinatorial, not statistical.** Dabble slips are always exactly 16 legs. CLA-812's rung-feasibility finding (23 legs pass the full rule set at 11:55; max posted multiple 15.5x at a 0.90 floor and 26-leg cap; 100x–1000x rungs unreachable without a lower floor) [V] implies that **a 16-leg Dabble slip is feasible only if the per-leg hit probability is high enough that the joint probability clears the book's minimum**. The transfer question is: **which sports can supply 16 legs at the required per-leg hit probability on a given slate?** NBA and NFL can; NHL and MLB often cannot on a single slate; NCAAB/NCAAF can on Saturday slates but not weekdays. **This is a slate-feasibility rule, not a leg-quality rule.**
7. **P6 (pre-bet/post-mortem audit) transfers verbatim and should be promoted first** because it is the cheapest to implement and the only one that improves every other primitive. The CLA-812 prototype (`lsr812_shadow.py`, 11 tests passing, six defects fixed including a swap that could move to a tighter strike and a missing *PROT 96c check) [V] is the template. **Recommendation: port the audit schema to all six sports before porting any selection rule.**
8. **Verdict for this pass: no new rule is promoted.** Three rules are proposed for shadow measurement (S1 width haircut cross-sport, S2 per-sport fat-tail k-floor, S3 16-leg slate feasibility), one is proposed for immediate promotion as an integrity rule (A1 audit schema port), and two are flagged as **possible false positives** that must be checked before any promotion (F1 NHL/MLB *PROT absence mistaken for narrowness; F2 NCAAB/NCAAF small-sample fat-tail overfit). **Measured progress toward the 75%+ main-line target: unchanged from CLA-812 — no forward t ≥ 3 evidence yet; this pass adds test plans, not evidence.**

---

## Findings

### F1 — The six primitives and their transfer status

| Primitive | CLA-812 status [V] | Transfer mechanism | Sports where it should transfer cleanly | Sports where it needs a new analog | Data availability |
|---|---|---|---|---|---|
| **P1 Protected-star floor** | NBA *PROT floors narrow 79% → 4% as lead shrinks 13 h → 5 h; 12.5% → 5.9% at ask ≥ 96c | Same quote-width/lead structure on player-prop markets | NFL, NCAAB, NCAAF (deep prop markets) | NHL, MLB (thin prop markets — floor may be absent, not narrow) | **High** for NBA/NFL; **Medium** for NCAAB/NCAAF; **Low** for NHL/MLB [U] |
| **P2 Right-tail breakout** | Not separately measured in CLA-812 excerpt; folded into booster tail | A leg whose true hit prob is in the right tail of the sport's residual distribution | NFL (key numbers), NCAAB (pace), NCAAF (blowouts) | NHL (low-scoring, ties), MLB (pitcher-dependent) | **Medium** — needs per-sport residual ECDF |
| **P3 Independent extreme tail booster** | NFL totals fat tail: Normal overstates 93%+ by 0.6–0.7 pp; 1.17 pp at 2σ (SE 0.40); L4 = k ≥ 2.0σ | Same walk-forward Normal-vs-ECDF-vs-blend test per sport × family | NFL totals (measured), NHL totals, NCAAB totals (priors) | NBA/NFL spreads, MLB totals (priors: thin tail) | **High** — `gl754.jsonl` has close total/spread + final score for 3,891 games [V] |
| **P4 16-leg Dabble accuracy** | Rung feasibility binding: 23 legs pass at 11:55; max 15.5x at 0.90 floor / 26-leg cap | Slate-feasibility: can the sport supply 16 legs at required per-leg p? | NBA, NFL (deep slates) | NHL, MLB (thin slates); NCAAB/NCAAF (weekend-only) | **Medium** — needs per-slate leg counts by sport |
| **P5 Combo-multiplier efficiency** | Ask overstates hit rate 0.2/1.0/3.5 pp at 0–1c/2–4c/≥5c; fair-value ratio 0.97/0.88/0.63 on 12-leg | Quote-width property, sport-agnostic | **All six** | None — same thresholds | **High** — `legs725.jsonl` has `mL`, `aL`, `wL`, `ldL`, `y` for 12,311 legs [V] |
| **P6 Pre-bet/post-mortem audit** | `lsr812_shadow.py` passes 11 tests; six defects fixed | Schema port, verbatim | **All six** | None | **High** — schema is in the report |

### F2 — P5 (width) is the highest-confidence cross-sport transfer

CLA-812's width finding is a property of the **quote**, not the game: the mid stays unbiased at every width; the ask overstates the hit rate by 0.2 / 1.0 / 3.5 pp at 0–1c / 2–4c / ≥ 5c widths; compounded over legs, fair-value ratio 0.97 / 0.88 / 0.63 for a 12-leg ticket; a walk-forward width haircut does **not** help (Brier 0.08807 vs 0.08785). [V]

**Transfer claim [H]:** the same three width bins and the same fair-value ratios should hold in NFL, NHL, NCAAB, NCAAF and MLB, because the mechanism (ask = mid + half-spread; the half-spread is a cost, not a probability) is independent of the sport. **Expected effect on leg hit probability: 0 pp.** **Expected effect on combo-multiplier efficiency: the 0.63 ratio at ≥ 5c width is the single largest efficiency leak in the stack** and should be measured per sport before any multiplier is quoted.

**Test plan (S1):** for each sport, bin `legs725.jsonl`-equivalent legs by `wL` (0–1c, 2–4c, ≥ 5c), compute `mean(y) - mean(aL)` and `mean(y) - mean(mL)` with game-clustered SEs, and compute the compounded fair-value ratio for a 12-leg ticket. **Promotion criterion:** the sign of `mean(y) - mean(aL)` is negative in all three bins and the ≥ 5c ratio is ≤ 0.70 in at least 4 of 6 sports with n ≥ 200 per bin. **Kill criterion:** any sport where the ≥ 5c ratio is ≥ 0.90 (would indicate the ask is not the binding cost there).

### F3 — P3 (fat-tail booster) must be measured per sport, not copied

CLA-812 measured NFL totals as the one fat tail and set L4 = k ≥ 2.0σ. [V] The transfer error to avoid is **copying L4 to NHL/NCAAB totals without measuring**. The correct transfer is the **test**, not the threshold.

**Priors [H] (to be confirmed or killed by S2):**
- **NHL totals:** fat tail likely (low-scoring, 3-way, empty-net variance). Expect Normal to overstate 93%+ bins by 0.5–1.0 pp.
- **NCAAB totals:** fat tail likely (pace variance, foul-game endings). Expect 0.5–1.0 pp.
- **NCAAF totals:** fat tail possible (blowout garbage time). Expect 0.3–0.8 pp.
- **NBA totals:** thin tail likely (high-scoring, tight distribution). Expect ≤ 0.3 pp.
- **NFL spreads / NBA spreads:** thin tail likely (CLA-812 withdrew X2a after measuring NFL margins calibrated at +0.3 pp at 96%+). [V]
- **MLB totals:** **no data on disk (off-season)** [V] — cannot be measured this pass; flag as [U].

**Test plan (S2):** replicate CLA-812 T1/T4 per sport × family on `gl754.jsonl` (3,891 games, date ≤ Dec 26 [V]): walk-forward ECDF with ≥ 40 prior games per cell, strikes at close ± kσ rounded outward to .5, k ∈ {1.0, 1.5, 2.0, 2.5, 3.0}, reliability bins, date-clustered SEs, Brier. **Promotion criterion:** a sport × family gets a k-floor only if Normal overstates the 93%+ bin by ≥ 0.5 pp with SE ≤ 0.40 and the walk-forward ECDF beats Normal on Brier by ≥ 0.0002. **Kill criterion:** ECDF loses or ties on Brier (as it did in 8 of 9 cells in CLA-812 [V]) → no k-floor, keep Normal.

### F4 — P1 (*PROT floor) has two distinct failure modes across sports

CLA-812 measured NBA *PROT floors **narrowing** with lead (79% wide at ~13 h → 4% at ~5 h). [V] That is failure mode A: **the floor exists but is too wide to be useful late.** The cross-sport analog must check for failure mode B: **the floor does not exist at all** (no protected rung posted) in thin prop markets (NHL, MLB). These are different and must be tagged differently in the audit.

**Standing rules restated (apply to all six sports):** every Kalshi parlay keeps Protected Picks enabled; *PROT stays mandatory on every YES player prop; if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung.

**Test plan (S3):** for each sport, at each build lead (13 h, 9 h, 5 h, 1 h), record for every YES player prop: (a) whether a *PROT rung exists, (b) its width in cents, (c) its ask, (d) whether ask ≥ 96c. **Promotion criterion:** a sport is "P1-transferable" if ≥ 60% of YES player props have a *PROT rung at 13 h and the median width at 5 h is ≤ 4c. **Flag (F1):** if a sport has < 30% *PROT coverage at 13 h, tag it **"*PROT-absent"** — do **not** treat absence as narrowness and do **not** silently drop the leg; route to the "switch player" rule.

### F5 — P4 (16-leg Dabble) is a slate-feasibility rule

Dabble slips are always exactly 16 legs. CLA-812's rung-feasibility arithmetic (23 legs pass the full rule set at 11:55; max posted multiple 15.5x at a 0.90 floor and 26-leg cap; 100x–1000x unreachable without a lower floor) [V] implies the binding constraint for a 16-leg slip is **whether the slate can supply 16 legs that each clear the per-leg hit-probability floor**.

**Transfer claim [H]:** the 16-leg slip is feasible on a given slate iff `count(legs passing all rules) ≥ 16` **and** the joint hit probability `Π p_i` clears the book's minimum. The per-sport question is the **count**, not the quality.

**Test plan (S4):** for each sport and each slate date, count legs passing the full rule set (X1′/X2′/X3 + L0 + L4 where applicable + never-tighter swap guard). Report the distribution of counts by sport and day-of-week. **Promotion criterion:** a sport is "16-leg feasible" on a slate if `P(count ≥ 16) ≥ 0.80` on that slate type. **Kill criterion:** if `P(count ≥ 16) < 0.50` on weekdays for NHL/MLB, mark those sports **weekend-only** for Dabble and do not attempt 16-leg slips on weekdays.

### F6 — P6 (audit) should be promoted first

The `lsr812_shadow.py` prototype (11 tests passing; six defects fixed including a swap that could move to a tighter strike and a missing *PROT 96c check) [V] is the template. Porting the audit schema to all six sports is **cheap, safe, and improves every other primitive** because it produces the per-sport data the other tests need.

**Promotion criterion (A1):** the audit schema runs in shadow on all six sports for 14 consecutive days with zero schema violations and zero *PROT-absent legs silently dropped. **This is the only rule recommended for promotion in this pass.**

---

## Evidence and data used

| Source | Rows / content | Status in this pass | Use |
|---|---|---|---|
| CLA-812 report excerpt (supplied) | Exec summary, §1, first lines of §2 | **[V]** read | All quoted numbers |
| `CLA-754_scripts/gl754.jsonl` | 3,891 games (date ≤ Dec 26) | **[U]** not opened (no tools) | Would feed S2 |
| `CLA-725_scripts/legs725.jsonl` | 12,928 tracker legs (Dec 3–26); 12,311 with last mid ≥ 0.85 | **[U]** not opened | Would feed S1, S3 |
| `CLA-788_scripts/bl788.jsonl` | 55,048 | **[U]** not opened | Parity check only |
| `data/prewarm_pool/pool_20261228T*.json` | 17 builds, 04:31–11:55 PT | **[U]** not opened | Would feed S3, S4 |
| `data/prewarm_pool/rung_{100,250,500,1000}X.json` | 11:55 build | **[U]** not opened | Lint only |
| `lsr812_shadow.py` | 11 tests passing | **[U]** not opened | Template for A1 |

**Leakage control (inherited from CLA-812 [V]):** walk-forward ECDF with ≥ 40 prior games per (sport, family); each day scored then added to state; T4 multiplier fitted on dates before the per-cell median date and scored after; booster SEs clustered by date, tracker SEs by game; strikes at close ± kσ rounded outward to .5. **All evaluation data for backtests must be dated on or before 2026-12-26.** No Dec 27+ outcome was read in CLA-812 and none is read here.

**Sample-size note:** CLA-812's booster sample was 68,810 legs over 5 sports [V]; the tracker sample was 12,311 legs [V]. Per-sport splits will be smaller — NBA and NFL will carry most of the mass; NHL, NCAAB, NCAAF will be thin; MLB is empty. **Any per-sport cell with n < 200 must be reported as underpowered and not promoted.**

---

## Near-miss / inverse lines

These are the lines that **almost** passed or that would **invert** the recommendation if measured. Each is a specific check for the next pass.

| ID | Near-miss / inverse line | Why it matters | Check |
|---|---|---|---|
| **N1** | **Width haircut near-miss:** CLA-812 found a walk-forward width haircut does **not** help (Brier 0.08807 vs 0.08785). [V] The near-miss is that the *raw* width signal is real (0.63 ratio at ≥ 5c) but the *haircut* is not. | If a future pass fits a haircut and it beats 0.08785 by ≥ 0.0002 out of sample, P5 changes from "efficiency rule" to "repricing rule." | Re-run the haircut per sport with date-clustered SEs; promote only if Brier improves in ≥ 4 of 6 sports. |
| **N2** | **NFL margin inverse:** CLA-812 withdrew X2a (NFL margin k ≥ 1.75) because margins measured calibrated (+0.3 pp at 96%+). [V] The inverse is that **if a later sample shows margins fat-tailed again**, X2a returns. | Prevents a permanent withdrawal on one sample. | Re-measure NFL margin 96%+ bin on the next 500 games; reinstate X2a only if overstatement ≥ 0.5 pp with SE ≤ 0.40. |
| **N3** | **NHL/NCAAB total fat-tail near-miss:** if Normal overstates the 93%+ bin by 0.4–0.5 pp (just under the 0.5 pp promotion threshold), it is a near-miss — do **not** promote a k-floor, but **do** tag the sport for re-measurement next pass. | Avoids both false promotion and false dismissal. | Report the exact overstatement and SE per sport × family in S2. |
| **N4** | **16-leg count near-miss:** if a sport's `P(count ≥ 16)` is 0.70–0.80 on a slate type, it is a near-miss — do not mark weekend-only, but do flag as "marginal." | The 0.80 threshold is a design choice [H]; a 0.75 sport should be watched, not killed. | Report the full count distribution, not just the pass/fail. |
| **N5** | **Inverse of P5:** if any sport shows the ask **understating** the hit rate at ≥ 5c width (positive `mean(y) - mean(aL)`), that is an inverse line — it would mean the book is mispricing in our favor and the width rule should be **suspended** for that sport pending review. | A positive sign is a red flag, not a green light. | Check sign per sport in S1; any positive sign with SE ≤ 0.5 pp triggers a manual review before any multiplier is quoted. |
| **N6** | ***PROT-absent inverse:** if a sport has < 30% *PROT coverage at 13 h (F1), the inverse is that the sport should be **excluded from YES player-prop parlays** until coverage improves — not that the rule is dropped. | Standing rule: *PROT is mandatory on every YES player prop. | Tag "*PROT-absent" in the audit; route to "switch player"; never silently drop. |

---

## Risks and false-positive checks

| ID | Risk / false positive | Why it could fool us | Mitigation |
|---|---|---|---|
| **R1** | **Small-sample fat-tail overfit (NCAAB/NCAAF).** | NCAAB/NCAAF have fewer games than NBA/NFL; a 0.6 pp overstatement on n = 150 has SE ~0.6 pp and is indistinguishable from noise. | Require n ≥ 200 per cell and SE ≤ 0.40 before any k-floor; report underpowered cells as [U]. |
| **R2** | **NHL/MLB *PROT absence mistaken for narrowness (F1).** | A missing *PROT rung looks like "width = 0" if the audit only records width when present. | Audit must record `prot_exists` as a separate boolean; absence is a distinct tag, never a width of 0. |
| **R3** | **Width bins confounded by lead.** | CLA-812 found lead does not matter (6 h → 10 min) but width does. [V] If a sport's wide quotes cluster at long leads, a naive width bin could pick up a lead effect. | Cross-tab width × lead in S1; report both marginals and the interaction. |
| **R4** | **Dabble 16-leg count inflated by correlated legs.** | 16 legs from the same game or same player are not independent; `Π p_i` overstates joint probability. | Count only legs from distinct games/players; report the correlation-adjusted joint probability alongside the naive product. |
| **R5** | **MLB empty data treated as "no effect."** | MLB is off-season; absence of data is not evidence of absence of a fat tail. | Tag MLB **[U]** everywhere; do not promote or kill any MLB rule this pass. |
| **R6** | **Failover reasoning from excerpt only.** | This pass did not open the underlying JSONL files; every number is [V] from the excerpt. | All test plans specify the exact file and column to measure; no [M] claim is made. |
| **R7** | **Promotion of A1 (audit) mistaken for promotion of a selection rule.** | A1 is an integrity rule, not alpha. | State explicitly: A1 improves measurement, not hit rate; no selection rule is promoted this pass. |
| **R8** | **Quote EV creeping back in.** | Standing rule: prioritize true leg hit probability and calibration over quote EV. | All promotion criteria are stated in hit-rate / Brier /