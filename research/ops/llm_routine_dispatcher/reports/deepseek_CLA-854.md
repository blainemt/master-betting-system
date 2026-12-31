<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:11 PT, tokens 7467 -->

# CLA-854 — Cross-Sport Transfer of Live Gate v2: Pass 3 Follow-Through

**Date:** 2026-12-28 PT
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research/spec/prototype only.
**Input status:** The referenced input file `research/claude_architect/reports/cla-803_implementation_prototype_follow_through_on_report_cla_762_cr.md` was provided as an excerpt only (truncated mid-section 2). I reason from that excerpt and from the standing brief. No database, snapshot, or production file was opened; no network call, order, RFQ, daemon restart, or git write was made. All evaluation data referenced is dated on or before 2026-12-26.

---

## Summary

CLA-803 established three things that constrain any cross-sport transfer: (1) NBA same-team coupling does not hold forward and its loading is set to 0; (2) NHL coupling is real and stable but lives almost entirely in points-NO ceilings, so it informs Dabble unders and exposure, not Kalshi YES legs; (3) ticket-level miss counts are *underdispersed* against independence, so no ticket-p multiplier is supported and `ticket_p_factor` stays display-only. The S762-5 exposure cap failed its pre-registered ≤2% expected-win cost bar and stays flag-only.

This pass extends CLA-803 by mapping the *idea* — a live gate that couples leg outcomes within a game and gates exposure — onto all six core sports. The central finding is that the transferable object is **not** the coupling factor itself (it is sport-specific and, in NBA, non-stationary). The transferable object is the **gate architecture**: a per-sport coupling diagnostic, a protected-star floor, a right-tail breakout detector, an independent extreme tail-total/spread booster, and a pre-bet/post-mortem audit — each with its own data-availability tier and promotion bar.

Measured progress toward the 75%+ main-line target: the tracker panels in CLA-803 show hit rates of 89.65% (NBA) and 88.47% (NHL) against mids of 88.74% and 86.55% — i.e., the main-line legs are already well-calibrated at the ~0.90 rung. The remaining gap to "near-perfect alt lines" is a calibration problem at the tails, not a hit-rate problem at the mid. That reframes the six-sport test plan: prioritize tail calibration and independent boosters over re-litigating mid-line accuracy.

---

## Findings

### F1. The transferable unit is the gate architecture, not the coupling constant

CLA-803's factor model is a within-game dependence structure. Its NBA loading is 0 and its NHL loading (λ ≈ 0.55) is panel-specific (points-NO ceilings). A cross-sport transfer that copies λ will fail. What transfers is the **four-part gate**:

1. **Coupling diagnostic** — per-sport, per-market, walk-forward h1→h2 rejection test (CLA-803 §3 method), with a sport-specific loading that is set to 0 unless it survives forward rejection.
2. **Protected-star floor** — a minimum leg hit probability for star-player props, enforced before any parlay is built.
3. **Right-tail breakout detector** — flags legs whose true probability is materially above the quoted mid (the "breakout" side of the distribution).
4. **Independent extreme tail-total/spread booster** — a leg whose outcome is *independent* of the rest of the ticket and sits in the extreme tail, used to lift ticket probability without adding correlation.

### F2. Per-sport analog, data availability, and expected effect on leg hit probability

| Sport | Analog of the live gate | Data availability (as of 2026-12-26) | Expected effect on leg hit probability | Priority |
|---|---|---|---|---|
| **NBA** | Same-team, same-direction coupling (SS). CLA-803: tracker SS 1.11× (z 1.17), h1 1.32 → h2 0.94; loading set to **0**. | **High.** 2,957 tracker legs / 117 games; 15,095 raw NBA prop legs in `g781.jsonl`. Both sides (1,433 over / 1,524 under). | **Neutral-to-negative** for coupling. Positive for protected-star floors and tail calibration (hit 89.65% vs mid 88.74%). | Medium — use NBA as the *calibration* sport, not the coupling sport. |
| **NFL** | Same-team coupling on player props (receiving yards, rushing yards, passing yards). CLA-803 placed NFL h2 only: SS 1.924 (z 3.41), SO 0.221 (z −2.37), OT 0.923. | **Low.** 12 games, h2 only, placed legs only. No tracker panel. | **Unknown but promising** — the SS/SO split is the strongest signal in the excerpt, but n=12 is below any promotion bar. | High — needs a tracker panel before any loading. |
| **NHL** | Points-NO ceiling coupling. CLA-803: tracker SS 1.465 (z 7.57), OT 0.571 (z −7.41); h1→h2 stable (SS 1.49→1.37, OT 0.55→0.66); λ 0.6 shrunk to **0.55**. | **High** for NO ceilings (1,702 of 1,717 legs); **very low** for YES floors (61 legs). | **Positive for Dabble NHL unders and exposure**; **near-zero for Kalshi YES legs** (the YES floor sample is too small). | High for Dabble; low for Kalshi YES. |
| **NCAAB** | Team-script coupling is weaker (more variance, shorter possessions, higher pace). Analog: same-team rebound/assist coupling on player props. | **Medium.** No tracker panel cited in CLA-803. College prop markets are thinner and mids are noisier. | **Expected small** — college pace and substitution patterns dilute same-team coupling. Protected-star floors matter more (star minutes are less predictable). | Medium — build tracker panel first. |
| **NCAAF** | Same-team coupling on receiving/rushing props; extreme tail-total booster (high-variance shootouts). | **Low.** One game per week per team; small samples; bowl-season variance. | **Expected small-to-moderate** — the extreme tail-total booster is the more promising analog than coupling. | Low-medium — tail booster test only. |
| **MLB** | Same-team coupling on hits/TB/RBI; **independent extreme tail-total booster** (run-line / total) is the natural analog because pitcher-vs-lineup outcomes are largely independent across games. | **Medium.** Daily slates give large samples; but weather, park, and lineup uncertainty add noise. | **Positive for the independent tail booster**; coupling expected small (batting order correlation is real but modest). | Medium-high — the tail booster is the best MLB analog. |

### F3. Protected-star floors

The protected-star floor is the one gate component with uniform data availability across all six sports: every sport has a star-player prop market with a quoted mid. The floor is a **pre-bet constraint**: if a star prop's calibrated probability (from the sport's own calibration curve) falls below a threshold, the leg is excluded from the ticket regardless of quote EV. This directly serves the "prioritize true leg hit probability and calibration over quote EV" rule.

Proposed floor (to be validated per sport): **calibrated p ≥ 0.80** for star props on Kalshi YES legs, with `*PROT` mandatory. For Dabble 16-leg slips, the floor is applied per leg before the 16-leg builder runs; if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung (standing rule).

### F4. Right-tail breakouts

A right-tail breakout is a leg whose calibrated probability exceeds the quoted mid by more than a sport-specific margin (proposed: **+0.05** on the 0.75–0.98 rung). CLA-803's tracker data shows NBA hit 89.65% vs mid 88.74% (+0.91 pp) and NHL 88.47% vs mid 86.55% (+1.92 pp) — both positive, NHL larger. The breakout detector is the mechanism that converts this calibration surplus into leg selection. It is **not** a coupling claim; it is a per-leg calibration claim and therefore transfers more cleanly.

### F5. Independent extreme tail-total/spread boosters

This is the component most likely to lift *ticket* probability without adding correlation. CLA-803 found ticket misses are **underdispersed** (squared deviation 428.5 vs variance 572.5, z −2.40), driven by cross-game pairs (z −3.08). An independent extreme tail leg — a total or spread in the extreme tail of its own distribution, uncorrelated with the player-prop legs — is the natural candidate to fill the 16th Dabble leg or the final Kalshi parlay leg. Expected effect: **small positive on ticket probability, near-zero on correlation penalty**, because the leg is chosen for independence.

### F6. Dabble 16-leg accuracy and combo multiplier efficiency

CLA-803 checked 31 complete 16-leg graded slips and found S762-6 (Dabble SO ban) uninformative. The 16-leg builder with exact P(16/16) is the right tool. Combo multiplier efficiency is a **quote-EV** concept; per the standing rule, it is subordinate to true leg hit probability. The test plan therefore evaluates the 16-leg builder on **calibration of P(16/16)** (Brier score against realized 16/16 outcomes), not on multiplier EV.

### F7. Pre-bet/post-mortem auditing

The combined shadow record `cla803.wave_exposure_audit.v1` is the audit backbone. Extending it across six sports requires a `sport` field and a per-sport `coupling_loading` field (0 for NBA, 0.55 for NHL, null for the rest until tested). The post-mortem audit compares predicted leg probability to realized outcome per sport, per rung, per side — the same walk-forward h1→h2 structure CLA-803 used.

---

## Evidence and data used

- **CLA-803 excerpt (provided):** tracker NBA 2,957 legs / 117 games (SS 1.107, z 1.17; h1 1.321 → h2 0.944); tracker NHL 1,717 legs / 109 games (SS 1.465, z 7.57; OT 0.571, z −7.41; λ 0.6 → 0.55); placed NFL h2 12 games (SS 1.924, z 3.41; SO 0.221, z −2.37); ticket-level underdispersion (z −2.40, cross-game z −3.08); S762-5 cap cost 2.8–5.4% expected wins vs ≤2% bar; 31 complete 16-leg slips; 22 unit tests; 335 cumulative z-cells, Bonferroni |z| ≥ 3.792, 0 promotions.
- **Standing rules applied:** 6 core sports only; Protected Picks enabled on every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; safer ceiling rung at exposure cap → switch player, not rung; calibration over quote EV; stakes in dollars; no DB/snapshot access; no production edits; backtests use pre-prediction information only, chronological walk-forward, report hit rate / calibration / Brier / sample sizes.
- **Not available to me:** the full CLA-803 file beyond the excerpt; any tracker panel for NCAAB, NCAAF, MLB; any NFL tracker panel. These gaps are flagged in the test plan.

---

## Near-miss / inverse lines

- **NFL SS 1.924 (z 3.41) is a near-miss on promotion** — it clears the Bonferroni bar (|z| ≥ 3.792? No: 3.41 < 3.792, so it does **not** clear). It is the closest coupling signal in the excerpt and the top candidate for a tracker panel. **Inverse side:** NFL SO 0.221 (z −2.37) is the mirror — same-team, opposite-direction legs are *under*-correlated. If the SS signal is real, the SO signal should be tested as its inverse before any loading is set.
- **NHL OT 0.571 (z −7.41) is an inverse line that clears the bar** — it is dependence structure, not leg edge, and is already captured in the λ 0.55 fit. It is the one cell that clears Bonferroni and it is *not* a promotion.
- **NBA h1 SS 1.321 (z 2.34) → h2 0.944 (z −0.46)** is the canonical near-miss: a signal that looked real in h1 and inverted in h2. It is the reason the NBA loading is 0 and the reason every new sport must pass a forward rejection test before any loading is set.
- **Ticket-level underdispersion (z −2.40)** is an inverse finding: the naive expectation (positive correlation → overdispersion) is wrong. Any cross-sport ticket-p multiplier built on positive correlation is therefore suspect until the cross-game deficit is explained (CLA-803 sent this to Maya).

---

## Risks and false-positive checks

1. **Small-sample NFL signal.** n=12 games, h2 only, placed legs only. The SS z=3.41 is below the Bonferroni bar and could be a false positive. **Check:** build an NFL tracker panel (all props, both sides, Dec 3–26 window) before any loading; require h1→h2 forward rejection at |z| ≥ 3.792.
2. **NHL YES-floor gap.** 61 YES legs vs 1,702 NO ceilings. The λ 0.55 fit is a NO-ceiling fit. Applying it to Kalshi YES legs would be a false transfer. **Check:** keep NHL coupling scoped to Dabble unders and exposure; do not apply to Kalshi YES until a YES-floor panel exists.
3. **NBA non-stationarity.** The h1→h2 inversion (1.32 → 0.94) is a false-positive generator. **Check:** any NBA gate component must be re-tested on a rolling h1→h2 split; the coupling loading stays 0.
4. **NCAAB/NCAAF/MLB data absence.** No tracker panel is cited. Any claim of transfer to these sports is a hypothesis, not a finding. **Check:** build tracker panels first; do not set loadings from placed-leg-only samples.
5. **Quote-EV contamination.** Combo multiplier efficiency and quote EV can mask poor calibration. **Check:** every promotion decision uses Brier score and calibration curves, not EV; report hit rate, calibration, Brier, and n for every cell.
6. **Exposure-cap false positive.** S762-5 failed its ≤2% bar and stays flag-only. **Check:** do not re-tune `cap_share` on h1 waves (CLA-803: h1 waves cannot be used to tune it); any re-test uses h2 reuse waves only.
7. **Cross-game underdispersion unexplained.** Until the z −3.08 cross-game deficit is explained, any ticket-p multiplier is display-only. **Check:** `ticket_p_factor` stays display-only across all six sports.

---

## Recommended next tests

**T1 — NFL tracker panel (highest priority).** Build a tracker panel for NFL player props (receiving, rushing, passing yards), both sides, Dec 3–26, using the CLA-803 leg-selection rule (rung closest to 0.90 within [0.75, 0.98], exclude same-player pairs). Run the CLA-803 shuffle null (3,000 shuffles/game) and the h1→h2 forward rejection test. **Promotion bar:** SS or SO clears |z| ≥ 3.792 on h2 *and* the h1 fit predicts h2 within the 5th–95th percentile band. **Expected effect:** if SS holds, a positive loading on same-team same-direction legs; if SO holds, the inverse.

**T2 — Protected-star floor calibration (all six sports).** For each sport, fit a calibration curve (predicted mid vs realized hit) on the tracker panel, then set the star-prop floor at the calibrated p that yields ≥ 0.80 true probability. **Deliverable:** per-sport floor table, Brier score, n. **Pseudocode:**

```python
def star_floor(sport, tracker_df, target_p=0.80):
    # tracker_df: columns [game_id, player, side, mid, hit, is_star]
    bins = calibrate(tracker_df.mid, tracker_df.hit)  # isotonic or binned
    floor_mid = invert(bins, target_p)
    return {"sport": sport, "floor_mid": floor_mid, "n": len(tracker_df)}
```

**T3 — Right-tail breakout detector (NBA, NHL first).** Flag legs where calibrated p − mid ≥ 0.05 on the 0.75–0.98 rung. Measure realized hit rate of flagged vs unflagged legs, h1→h2. **Promotion bar:** flagged legs beat unflagged by ≥ 2 pp with z ≥ 2.0 on h2 and Brier improvement. **Expected effect:** positive on leg hit probability; no correlation claim.

**T4 — Independent extreme tail-total/spread booster (MLB, NCAAF).** Select total/spread legs in the extreme tail (e.g., top/bottom 5% of the sport's total distribution) that are independent of the player-prop legs on the ticket. Measure ticket P(16/16) with and without the booster on the 31 complete Dabble slips (and any new slips). **Promotion bar:** ticket P(16/16) calibration (Brier) improves without increasing the cross-game underdispersion deficit. **Expected effect:** small positive on ticket probability.

**T5 — Dabble 16-leg builder calibration.** Run the exact P(16/16) builder on all graded 16-leg slips, report Brier score and calibration by slip, h1→h2. **Promotion bar:** Brier ≤ 0.25 and calibration slope within [0.8, 1.2] on h2. **Note:** combo multiplier efficiency is reported but not used for promotion.

**T6 — Pre-bet/post-mortem audit schema extension.** Extend `cla803.wave_exposure_audit.v1` with `sport`, `coupling_loading` (0 NBA, 0.55 NHL, null others), `star_floor_applied`, `breakout_flag`, `tail_booster_flag`. **Shadow-output schema:**

```json
{
  "schema": "cla854.cross_sport_gate_audit.v1",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "game_id": "string",
  "leg_id": "string",
  "side": "YES|NO",
  "rung_mid": 0.0,
  "calibrated_p": 0.0,
  "coupling_loading": 0.0,
  "star_floor_applied": true,
  "breakout_flag": false,
  "tail_booster_flag": false,
  "protected_picks": true,
  "prot_flag": true,
  "ticket_p_factor_display_only": 0.0,
  "prediction_ts": "2026-12-26T00:00:00-08:00"
}
```

**T7 — Promotion criteria (global).** A gate component promotes only if: (a) h2 forward rejection clears Bonferroni |z| ≥ 3.792; (b) Brier score improves vs the null; (c) calibration slope within [0.8, 1.2]; (d) n ≥ 100 legs (or ≥ 30 games) on h2; (e) no increase in the cross-game underdispersion deficit. Components failing (a)–(e) stay flag-only or display-only.

**T8 — Stakes reporting.** All exposure and cap simulations report stakes in dollars. The S762-5 cap remains flag-only at (share 0.5, min 3) until a re-test on h2 reuse waves clears the ≤2% expected-win cost bar.

---

*Research, spec, and prototype only. No database, snapshot, or production file was opened; no bet, RFQ, daemon restart, or git write was performed. All evaluation data is dated on or before 2026-12-26.*