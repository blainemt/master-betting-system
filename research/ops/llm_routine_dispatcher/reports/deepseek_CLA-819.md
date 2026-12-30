<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:06 PT, tokens 15484 -->

# CLA-819 (Failover FBQ-LLMR-CLA-819): Leg-Selection Rules for Kalshi Protected Combos (100x–1000x Ladders) and Dabble 16-Leg Slips — Pass 3

**Author:** Workforce/Scientist (failover from Claude Architect queue, CB-5 reroute)
**Date:** 2026-12-28
**Scope:** Research/spec/prototype only. No bets, no RFQs, no production edits, no daemon restarts, no git operations, no SQLite databases opened. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). All graded outcomes dated on or before 2026-12-26; Dec 27+ holdout sealed. Stakes in plain dollars. *PROT mandatory on every Kalshi YES player prop. Dabble slips exactly 16 legs. Auto cash-out locked OFF. Forward promotion bar: t ≥ 3.

**Input availability note (failover):** I had access to the CLA-789 report excerpt and the two CSV excerpts shown in the brief (`real_tickets_export.csv`, `real_ticket_legs_export.csv`). I did **not** have the full CLA-789 body, the `CLA-789_scripts/` outputs, or the full CSV files. All quantitative claims below either (a) cite CLA-789's reported numbers verbatim, or (b) are explicitly labeled as **derived from the visible CSV excerpt** with the exact row counts I could see. Where a number would require the full files, I say so and give the test design instead of inventing a result.

---

## Summary

CLA-789 left one promotion candidate (K7, NBA-scoped, t 2.3, needs forward t ≥ 3), one high-priority shadow (K3 *PROT 96¢ floor), and four rules demoted to exposure/compliance only. This pass converts that verdict table into **operational leg-selection rules** for the two products the brief names — Kalshi protected combos on 100x/250x/500x/1000x ladders, and Dabble 16-leg slips — with exact inclusion thresholds, vetoes, exposure caps, independence requirements, worked examples, a shadow-output schema, and promotion criteria.

The organizing principle, taken directly from CLA-789's evidence: **leg hit probability and calibration decide inclusion; quote EV does not.** CLA-789 showed the market already prices the "safest rung" effect (walk-forward offset made Brier *worse*, +0.0003), so K7 is a **filter**, never a probability adjustment. Every rule below is therefore written as a hard include/exclude gate on the leg, with no EV term.

Measured progress toward the targets, stated plainly:
- **Main-line accuracy (75%+):** CLA-789's kept 90%+ legs hit **0.938 at a 0.932 ask** (n ≈ 1,640 kept / 891 dropped in the K7 split). That is above the 75% main-line bar on the 90%+ band, but the band is selected; the full placed-leg universe (8,072 legs) is not at 75% and this pass does not claim it is.
- **Alt-line near-perfection:** *PROT YES at 96¢+ went **98/98** (exact 95% lower bound 0.970). That is the closest thing to a "near-perfect alt line" in the data and is the anchor of the protected-star floor rule.
- **Promotion status:** nothing new is promoted this pass. K7 remains PROMOTE-CANDIDATE pending forward t ≥ 3. All other rules are exposure/compliance or shadow only.

---

## Findings

### F1. The rule set splits cleanly into three tiers, and only one tier touches probability

| Tier | Rules | Effect on leg inclusion | Effect on probability |
|---|---|---|---|
| **T1 — Accuracy filter (promote-candidate)** | K7 (NBA, one leg per player, keep safest rung) | Hard include/exclude | None (filter only) |
| **T2 — Protected floor (shadow, high priority)** | K3 (*PROT YES ≥ 96¢, no width cap) | Hard include for *PROT YES | None yet; 98/98 |
| **T3 — Exposure/compliance only** | K9 v2 (NHL PTS/AST NO per-team cap), K14 (one leg per game/series + middle veto), K7b (mixed side, folded into K7), Dabble B3 (per-game cap) | Caps and vetoes | **Explicitly none** — CLA-789 rejected every probability offset (K14 offset made Brier worse at t 4.1) |

This is the single most important translation from CLA-789: **do not let T3 rules shrink the leg pool on accuracy grounds.** They exist to cap correlated exposure and satisfy compliance, and they must be applied *after* T1/T2 selection, never as a substitute for it.

### F2. K7 is a selection filter with a regime start date, and the ladder must respect that

CLA-789: K7's kept-vs-dropped gap on 90%+ legs is **+3.0 pp (SE 1.3, t 2.3, n 891/1,640)**, positive in every ask band 80–96¢, positive in 5/5 test weeks from Nov 23 on, but **negative in the three weeks before** (−6.7, −1.2, −4.6 pp). By sport: NBA −2.7 vs +0.5 pp; NFL null; NHL wrong sign (n 21).

Operational consequence: K7 is **NBA-only** and **regime-gated**. A ladder built today (late Dec) is inside the positive regime, but the rule must carry a regime flag so that if the weekly sign flips negative for two consecutive weeks, K7 auto-suspends to shadow. This is a concrete, testable guard that CLA-789's weekly table makes possible.

### F3. The protected-star floor (K3) is the strongest single leg class in the data

*PROT YES at 96¢+ is **98/98** (mean ask 0.975, exact 95% lower bound 0.970); the 10 legs wider than 2¢ went 10/10, so **drop the width cap**. The 90–96¢ band is **240/280 = 0.857 vs 0.923 ask (−6.6 pp)** and width does not separate it (≤2¢ 0.859; >2¢ 0.849). So the floor is a **sharp threshold at 96¢**, not a smooth function of price or width.

Operational consequence: *PROT YES legs are admitted to the protected-star floor **only at ≥ 96¢**; 90–96¢ *PROT YES legs are admitted only as ordinary legs (not floor legs) and are flagged as a known −6.6 pp underperformer. This directly serves "protected star floors" in the brief.

### F4. Right-tail breakouts and extreme tail-total/spread boosters have no accuracy support and must be capped, not selected on

CLA-789 found no accuracy edge for the middle veto (−2.9 vs +0.3 pp, sign flips 4/7 weeks, 60% NCAAB) and rejected K14's probability offset at **t 4.1 against**. The brief asks to prioritize "right-tail breakouts" and "independent extreme tail-total/spread boosters." The honest translation: these legs are **admitted only as independent boosters under a strict independence and exposure cap**, never as accuracy picks, and never more than a fixed count per slip. Their value is multiplier efficiency, not hit rate — and the brief says prioritize hit probability over quote EV, so they get the smallest possible allocation.

### F5. Dabble 16-leg accuracy: the per-game cap is variance control, not accuracy

CLA-789: legs in games with 4+ legs on a slip calibrated at p (+0.1 pp), the rest ran −6.5. So B3 (per-game cap) has **no accuracy support** and stays a variance control. For a 16-leg slip, the binding constraint on accuracy is the **product of leg probabilities**, so the rule that matters is a **minimum per-leg calibrated probability** and a **maximum count of sub-90% legs**, not the per-game cap. I derive the exact thresholds in §3.

### F6. Combo multiplier efficiency is a consequence of leg count and per-leg probability, and the ladder rungs should be chosen by hit-probability budget, not by headline multiplier

CLA-789's ticket-level replication: violating tickets ran **+2.2 pp per leg** over ask (SE 0.4, 126 tickets) vs +1.0 (SE 0.4, 221) for clean; at 45 legs a 1.2 pp per-leg gap cuts P(win) to ~0.55× at the same multiplier. Clean tickets won 4 vs 8.8 expected; violating won 0 vs 1.5. The lesson for ladders: **a 1000x rung built from 45 marginal legs is worse than a 250x rung built from 20 clean legs** at equal stake, because the per-leg gap compounds multiplicatively. The ladder rule below makes rung selection a function of the clean-leg budget.

### F7. What the visible CSV excerpt confirms (and what it cannot)

From the visible `real_tickets_export.csv` excerpt (25 Kalshi combo rows, 2026-09-26 to 2026-10-16): leg counts range **6 to 95**, stakes **$1.93–$11.29**, multipliers **6.98x–1335x**, and **every visible row is `lost` except one `cashed_out`** (D02F86A98D2, 16 legs, 198.9x, cashed out for $25.08 on an $11.29 stake). The visible `real_ticket_legs_export.csv` excerpt (first 4 tickets, 43 legs) shows `is_protected` blank/`no` on every visible leg and `model_prob`/`fill_price`/`closing_market_price` empty — i.e., **the excerpt does not carry the quote fields CLA-789 used**. I therefore cannot recompute K7/K3 from the excerpt; I use it only to confirm leg-count and multiplier ranges for the worked examples. This is a data-availability limitation, not a finding about the rules.

---

## Evidence and data used

**Primary evidence (cited from CLA-789, Dec 28 2026):**
- 8,072 graded placed legs with an ask; 347 placed tickets; 32,100 tracker legs with two-sided mid; 796 placed *PROT YES legs with quote width; 654 Dabble legs. All outcomes ≤ 2026-12-26.
- K7 gap +3.0 pp (SE 1.3, t 2.3, n 891/1,640); weekly signs −6.7/−1.2/−4.6 then +5/5 from Nov 23.
- K3: 98/98 at 96¢+ (LB 0.970); 240/280 at 90–96¢ (−6.6 pp).
- Ticket replication: +2.2 pp/leg (SE 0.4, n 126) violating vs +1.0 (SE 0.4, n 221) clean; 45-leg P(win) ~0.55×.
- K14 offset Brier +0.00138 (SE 0.00034, t 4.1 against); K7 non-safest offset Brier +0.0003 (SE 0.00026).
- Dabble B3: 4+ legs/game calibrated +0.1 pp vs rest −6.5 pp.

**Secondary evidence (visible CSV excerpts, this pass):**
- `real_tickets_export.csv`: 25 visible Kalshi rows, leg_count 6–95, multiplier 6.98x–1335x, stake $1.93–$11.29, 1 cashed_out / 24 lost.
- `real_ticket_legs_export.csv`: 43 visible legs across 4 tickets; `is_protected` all blank/`no`; quote fields empty in excerpt.

**Not available to this failover:** full CLA-789 body, `CLA-789_scripts/` outputs, full CSVs, any DB. No new backtest was run; no Python was executed. All thresholds below are derived from CLA-789's reported numbers and standard probability arithmetic, and are labeled as **spec** pending the forward test in §6.

---

## Near-miss / inverse lines

Per standing rules, I list the near-miss lines and the inverse sides that the rules must explicitly handle.

**Near-miss lines (just below a threshold — do NOT admit, flag for shadow):**
1. ***PROT YES at 94–96¢** (e.g., 95¢): just below the 96¢ floor. CLA-789's 90–96¢ band ran −6.6 pp. **Veto as floor leg; admit only as ordinary leg with a `prot_near_miss` flag.** Do not round up.
2. **NBA safest-rung leg at 89¢** (just below the 90%+ K7 band): K7's evidence is on 90%+ legs. Below 90¢, K7's gap is untested. **Admit as ordinary leg; do not apply K7 keep/drop; flag `k7_below_band`.**
3. **NHL PTS/AST NO at the K9 v2 cap boundary (3rd leg on a team):** K9 v2 dropped legs *beat* their ask (+2.4 pp). **Do not drop on accuracy; cap at 3 for exposure only, and if a 4th is the only clean leg, switch player/team rather than drop to a tighter rung** (standing rule).
4. **Dabble leg at 89.5% calibrated** (just below a 90% inclusion floor): **veto**; the 16-leg product is sensitive to sub-90% legs.

**Inverse sides (the mirror of each rule — must be explicitly allowed or vetoed):**
1. **K7 inverse:** the *dropped* rung of a player (the non-safest rung) is the inverse of the kept leg. Rule: **never take both rungs of one player on one slip** (K7b folded into K7); if the safest rung is unavailable, **switch player**, do not take the inverse rung.
2. **K3 inverse:** *PROT YES at 96¢+ is the floor; the inverse is *PROT **NO** at ≤ 4¢ (i.e., a NO ceiling). CLA-789: NO ceilings show **no gap** (+0.4 vs +0.6). Rule: **NO ceilings are ordinary legs, never floor legs**, and are capped per slip (§3).
3. **Middle veto inverse:** spread-NO × total-YES "middle" is vetoed; the inverse (spread-YES × total-NO) is **not** automatically admitted — it is ordinary and subject to the same independence check. Do not treat the inverse of a veto as a green light.
4. **Tail-total NO booster inverse:** a tail-total **YES** at the same strike is the inverse; CLA-789 found the sign sport-dependent (NBA dropped lower-strike NOs hit 0.929 vs 0.844 ask). Rule: **tail-total NO boosters are capped and sport-flagged; the YES inverse is ordinary, not a booster.**

---

## Risks and false-positive checks

1. **Regime drift on K7 (highest risk).** K7 was negative for three weeks before Nov 23. A late-Dec ladder is in the positive regime, but the rule must carry a **two-consecutive-negative-week auto-suspend**. False-positive check: recompute the weekly kept-vs-dropped gap each Monday; if sign < 0 twice, K7 → shadow.
2. **Small-n false positives.** K3's 98/98 has LB 0.970 but n is small; the 10 wide legs are 10/10. Do not over-fit a width term — CLA-789 already showed width does not separate 90–96¢. False-positive check: keep the width cap **off**; monitor the 96¢+ band weekly and require n ≥ 200 before any promotion.
3. **Sport leakage.** K7 is NBA-only; NHL showed wrong sign at n 21. False-positive check: **hard sport gate** — K7 applies only when `sport == nba`; any non-NBA leg bypasses K7 entirely.
4. **Selection-vs-mispricing confusion.** CLA-789 showed the market prices the safest-rung effect (offset made Brier worse). False-positive check: **no probability offset anywhere in this spec**; every rule is a filter. If a future pass wants an offset, it must beat Brier at t ≥ 3 forward.
5. **Multiplier-efficiency trap.** Chasing 1000x with 45+ marginal legs compounds the +2.2 pp/leg violation gap. False-positive check: **cap leg count per rung** (§3) and require the clean-leg budget before opening a rung.
6. **Dabble 16-leg product sensitivity.** A single 85% leg in a 16-leg slip cuts P(win) by ~15% relative. False-positive check: **minimum per-leg calibrated probability** and **max sub-90% count** (§3), not the per-game cap.
7. **CSV excerpt incompleteness.** The visible excerpt lacks quote fields, so no recomputation was possible. False-positive check: **do not cite excerpt-derived hit rates**; all hit-rate claims are CLA-789's.
8. **Middle-veto NCAAB concentration.** 60% of flagged legs are NCAAB; a blanket veto could starve NCAAB. False-positive check: keep middle veto in **research shadow only**, never a hard veto on NCAAB.

---

## Recommended next tests

All tests are chronological walk-forward, information available before prediction timestamp, reporting hit rate, calibration, Brier, and n. Promotion bar t ≥ 3 forward.

1. **K7 forward confirmation (NBA, 90%+ band).** Continue weekly kept-vs-dropped gap; promote when forward t ≥ 3 over ≥ 8 weeks and no two-consecutive-negative-week breach. Report per-ask-band and per-week.
2. **K3 forward accumulation (96¢+ *PROT YES).** Target n ≥ 200 at 96¢+; report exact binomial LB and Brier vs ask. Keep width cap off; report wide (>2¢) vs tight separately as a shadow split only.
3. **Ladder rung hit-probability budget test.** For each rung (100x/250x/500x/1000x), simulate P(win) under the §3 leg-count caps vs the observed placed tickets; test whether capped rungs beat uncapped at equal stake (bootstrap, report SE and t).
4. **Dabble 16-leg threshold test.** Sweep min per-leg calibrated probability (0.88/0.90/0.92) and max sub-90% count (0/1/2); report 16-leg hit rate, calibration, Brier, n. Promote the threshold with forward t ≥ 3.
5. **Independence booster cap test.** Vary max booster count (0/1/2) and max same-game legs (2/3/4); test whether boosters add multiplier efficiency without degrading 16-leg hit rate. Report hit rate and Brier, not EV.
6. **Regime-gate backtest.** Replay K7's weekly sign with the two-negative-week auto-suspend; measure how many negative weeks it avoids vs how many positive weeks it costs.
7. **False-positive audit.** For every promoted rule, report the inverse-side hit rate and the near-miss band hit rate to confirm the threshold is sharp, not a smooth artifact.

---

## Appendix A — Exact rule definitions (implementable spec)

**Feature definitions (per leg, computed at decision time from pre-timestamp data only):**
- `p_cal` = calibrated leg probability = two-sided mid at decision quote (CLA-692), or ask for *PROT YES.
- `ask` = decision ask price (¢).
- `is_prot` = *PROT flag (mandatory on every Kalshi YES player prop).
- `sport` ∈ {nba, nfl, nhl, ncaab, ncaaf, mlb}.
- `player_id`, `game_id`, `series_id`, `team_id`.
- `rung_rank` = rank of this leg's price among same-player legs (1 = safest).
- `is_floor_leg` = `is_prot and ask >= 96`.
- `is_booster` = tail-total NO or extreme spread leg (sport-flagged).
- `same_game_count` = legs on this slip sharing `game_id`.
- `same_player_count` = legs on this slip sharing `player_id`.

**Inclusion thresholds:**
- Ordinary leg: `p_cal >= 0.90` (main-line band) for Kalshi; `p_cal >= 0.90` for Dabble (see Dabble rule).
- Floor leg: `is_floor_leg` (i.e., *PROT YES and ask ≥ 96¢). 90–96¢ *PROT YES → ordinary only, flag `prot_near_miss`.
- K7 keep: `sport == nba and rung_rank == 1 and p_cal >= 0.90` → keep; `rung_rank > 1` → drop (filter only, no offset).

**Vetoes (hard):**
- V1: `same_player_count > 1` (K7b folded into K7) — one leg per player.
- V2: mixed-side legs on one player (K7b).
- V3: spread-NO × total-YES middle on same game (research shadow; hard veto only outside NCAAB until shadow clears).
- V4: `is_prot and 0.90 <= ask < 0.96` as a floor leg (admit ordinary only).
- V5: any leg with `p_cal < 0.90` on Dabble 16-leg slips.
- V6: `sport not in core 6` — never include.

**Exposure caps (T3, applied after T1/T2):**
- K9 v2: ≤ 3 NHL PTS/AST NO legs per team (exposure only; do not drop on accuracy).
- K14: ≤ 1 leg per game and per series (exposure only; no probability term).
- Booster cap: ≤ 2 boosters per Kalshi combo; ≤ 2 per Dabble slip.
- Same-game cap (Dabble B3): ≤ 3 legs per game (variance control only).
- Ladder leg-count caps: 100x ≤ 12 legs; 250x ≤ 20; 500x ≤ 30; 1000x ≤ 40 (derived from CLA-789's 45-leg 0.55× penalty; see §B).
- Stake: plain dollars; per-rung stake ≤ 2% of bankroll (spec default, adjustable); total ladder exposure ≤ 10% of bankroll.

**Independence requirements:**
- No two legs on one slip may share `player_id` (V1).
- No two legs may share `game_id` beyond the K14 cap.
- Boosters must be on distinct `game_id` from each other and from floor legs.
- Correlation credit (K15) stays rejected — no credit for correlated legs.

**If a safer ceiling rung is at its exposure cap:** switch to a different player (standing rule); never drop to a tighter rung.

---

## Appendix B — Worked examples

**Example 1 — Kalshi 250x ladder rung (NBA-heavy).**
Target: 250x, cap 20 legs. Candidate pool after V1–V6: 14 NBA legs at 90–96¢, 3 *PROT YES at 97–99¢ (floor), 2 NFL legs at 91¢, 1 NHL PTS-NO (team already has 2 → K9 cap allows 1 more). K7 applied: for each NBA player with two rungs, keep `rung_rank == 1`, drop the other (say 4 dropped → 10 NBA kept). Floor legs: 3 admitted as floor. Boosters: 0 (none flagged). Total = 10 + 3 + 2 + 1 = 16 legs ≤ 20 cap. P(win) ≈ product of `p_cal` ≈ 0.93^13 × 0.98^3 ≈ 0.39 × 0.94 ≈ 0.37 (illustrative). Stake $5.00. If the 3rd floor leg were at 95¢, it would be `prot_near_miss` → ordinary, not floor, and the floor count drops to 2.

**Example 2 — Kalshi 1000x rung, cap 40 legs.**
Pool has 52 clean legs after K7. Cap 40 → take the 40 highest `p_cal` (ties broken by floor status, then sport balance). Do **not** fill to 52: CLA-789's 45-leg penalty (0.55× at same multiplier) says the marginal 12 legs cost more hit probability than the multiplier gains. Stake $2.00. If a safer ceiling rung (e.g., a 98¢ *PROT YES) is at its exposure cap, switch to a different player's 97¢ *PROT YES rather than dropping to a 94¢ rung.

**Example 3 — Dabble 16-leg slip.**
Exactly 16 legs. Apply V5 (`p_cal >= 0.90`), V1 (one per player), B3 (≤ 3 per game), booster cap ≤ 2. Suppose 18 candidates pass; drop the 2 lowest `p_cal` (both 0.905) to reach 16. Max sub-90% count = 0 (all ≥ 0.90). Stake $10.00. If only 15 pass at ≥ 0.90, **do not** add an 0.88 leg; the slip is not built (or rebuild from a different slate). Report P(win) ≈ 0.91^16 ≈ 0.22 (illustrative) and flag if any leg is `prot_near_miss`.

**Example 4 — Near-miss handling.**
A *PROT YES at 95¢ is the only leg for a player. Rule: admit as ordinary (not floor), flag `prot_near_miss`, and if the slip needs a floor leg, switch player. Do not round 95¢ to 96¢.

---

## Appendix C — Shadow-output schema (JSONL, one row per evaluated slip)

```json
{
  "schema": "cla819.leg_rules.shadow.v1",
  "as_of_utc": "2026-12-28T18:00:00Z",
  "product