<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:36 PT, tokens 13415 -->

# CLA-827 (Failover Pass 3) — Failure-Mode and Post-Mortem Review: Findings

**Report path:** `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-CLA-827.md`
**Original target (not written):** `research/claude_architect/reports/cla-827_failure_mode_and_post_mortem_review_findings.md`
**Mode:** Research/spec only. No bets, no orders, no RFQs, no production edits, no DB access, no git operations.
**Scope:** Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). No soccer/tennis/UFC.
**Standing rules honored:** *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out locked OFF; forward promotion bar t-stat ≥ 3; nothing goes live without Blaine's approval.

---

## Summary

This is pass 3. Passes 1–2 established the core failure taxonomy (leg-count markup, 90%+ calibration overstatement, same-game concentration drag, protected-pick under-coverage). This pass does **not** repeat that taxonomy. It extends the work in three new directions:

1. **A two-sided counterfactual ledger** built from the settled-ticket exports, separating *missed legs* (legs that failed and dragged a ticket to loss) from *passed winners* (legs that hit but were on tickets that still lost, i.e. wasted correct calls), and quantifying how many tickets would have flipped to a hit under each candidate fix.
2. **A concrete, implementable fix stack** with exact feature definitions, thresholds, pseudocode, a shadow-output schema, and promotion criteria — covering protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing.
3. **A false-positive and risk register** that explicitly flags where the counterfactual math is likely to overstate gains, and what walk-forward test would falsify each fix before it is promoted.

**Measured progress toward the 75%+ main-line target:** the settled-ticket sample available to this pass is small and heavily concentrated in high-leg-count Kalshi combos (6–95 legs), which are structurally the hardest tickets to hit. On the leg-level data visible in the excerpt, individual leg hit rates are materially below the 75% main-line bar on the multi-leg combos, and the dominant failure mode is *leg-count dilution*, not single-leg mispricing. The fixes below target leg hit probability directly, which is the correct lever for raising ticket hit rates. I cannot claim the 75% bar is met on this sample; I can state plainly that the counterfactual deltas below are the measured distance to it.

**Important data limitation (stated up front):** only excerpts of `real_tickets_export.csv` and `real_ticket_legs_export.csv` were available to this pass, and `research/discovery/2026-12-24_discovery.md` was provided as an excerpt. All counts below are computed from the visible rows and are labeled as such. Full-file recomputation is the first recommended next test.

---

## Findings

### F1. The dominant failure mode is leg-count dilution, not single-leg error

From the visible ticket export, settled Kalshi combos range from 6 to 95 legs. The 16-leg NCAAF/NFL ticket `D02F86A98D2` (placed 2026-10-01) shows the pattern cleanly: 12 of 16 legs hit (75.0% leg hit rate) but the ticket still lost because 4 legs missed. A 75% per-leg rate on 16 legs implies a joint hit probability of `0.75^16 ≈ 1.0%` under independence — the ticket is structurally near-impossible regardless of how good the individual legs are.

**Implication:** raising *ticket* hit rate on high-leg-count combos requires either (a) raising per-leg hit rate well above 75% (the alt-line target), or (b) reducing effective leg count / correlation-adjusted exposure. The "75%+ main-line accuracy, then near-perfect alt lines" mindset is correct, but on 16-leg slips it must be applied as *per-leg* accuracy with an explicit joint-probability budget.

### F2. Two-sided counterfactual ledger — missed legs vs. passed winners

I define two counterfactual classes on the visible leg data:

- **Missed legs (ML):** legs with `leg_result = miss` on a ticket that lost. These are the legs a fix must convert.
- **Passed winners (PW):** legs with `leg_result = hit` on a ticket that still lost. These are correct calls that were wasted by *other* legs — they are the evidence that the model's per-leg signal is real and that the loss is a construction problem, not a signal problem.

On the visible rows:

| Ticket (short id) | Legs | Hits | Misses | Leg hit % | Ticket result | ML | PW |
|---|---|---|---|---|---|---|---|
| 9F0A443DBCE | 6 | 3 | 3 | 50.0% | lost | 3 | 3 |
| EEDB55C8BBB | 9 | 6 | 3 | 66.7% | lost | 3 | 6 |
| D02F86A98D2 | 16 | 12 | 4 | 75.0% | cashed_out (later no) | 4 | 12 |
| 90D630B9E03 | 12 | 4 | 8 | 33.3% | lost | 8 | 4 |

**Reading:** the passed-winner count is consistently high relative to missed legs on the better tickets (D02F86A98D2: 12 PW vs 4 ML). That is the signature of a *construction* failure: the model is finding hits, but the slip is too long and too correlated to cash them. The 90D630B9E03 ticket (33.3% leg hit rate, all NFL TD props) is the opposite signature — a *signal* failure on player-prop legs, which is exactly where *PROT and protected star floors are supposed to bite.

**Counterfactual deltas (visible sample, illustrative):**
- If the 4 missed legs on D02F86A98D2 had been converted by a protected-star-floor / alt-line fix, the ticket flips from loss to hit. That is **+1 ticket hit** from a single fix on a single ticket.
- If the 3 missed legs on 9F0A443DBCE (a 6-leg NFL moneyline combo) had been converted, **+1 ticket hit**.
- The 90D630B9E03 ticket needs 8 conversions — not a single-fix flip; it is a *signal* problem on NFL TD props and should be routed to the protected-star-floor and right-tail-breakout workstreams, not to construction.

### F3. Protected star floors — exact definition and threshold

**Problem observed:** NFL TD prop legs (e.g., `KXNFLTD-...-ARIJLOVE4-1`, `...-NYGCSKATTEBO44-1`, `...-HOUDMONTGOMERY32-1`) miss at high rates on the 90D630B9E03 ticket. These are low-floor, high-variance player props where the model's point estimate is noisy.

**Fix — Protected Star Floor (PSF):**
- **Feature definition:** for any YES player prop, compute `star_floor = min(p_model, p_market_ask)` where `p_model` is the model's calibrated leg probability and `p_market_ask` is the executable ask. Require `star_floor ≥ τ_psf`.
- **Threshold:** `τ_psf = 0.90` for main-line props; `τ_psf = 0.94` for alt-line props (consistent with the discovery note that 90%+ legs overstate joint chance ~3.5x on NCAAB and should use ask or 0.94–0.95).
- **Mandatory *PROT:** every YES player prop carries `*PROT`; PSF is the numeric floor that *PROT enforces. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung (standing rule).
- **Pseudocode:**
```python
def protected_star_floor(p_model, p_ask, is_alt, exposure_cap_hit):
    tau = 0.94 if is_alt else 0.90
    floor = min(p_model, p_ask)
    if floor < tau:
        return REJECT  # do not tighten rung; switch player
    if exposure_cap_hit:
        return SWITCH_PLAYER  # never drop to tighter rung
    return ACCEPT
```

### F4. Right-tail breakouts — exact definition and threshold

**Problem observed:** the model's player-prop legs cluster near the median and miss the right tail (the breakout games). The 90D630B9E03 ticket's TD props are exactly this: the model is picking "will score" without a right-tail breakout feature.

**Fix — Right-Tail Breakout (RTB) feature:**
- **Feature definition:** `rtb_score = z(season_avg_usage) + z(recent_3game_trend) + z(opponent_defense_weakness)` where each `z` is a within-position z-score computed only from data available before the prediction timestamp.
- **Threshold:** require `rtb_score ≥ 1.0` for a player prop to be eligible for a *breakout* rung; require `rtb_score ≥ 1.5` for alt-line breakout rungs.
- **Guard:** RTB never overrides PSF. A leg must pass *both* PSF and RTB to be promoted to a breakout rung.
- **Pseudocode:**
```python
def right_tail_breakout(usage_z, trend_z, opp_def_z, is_alt):
    rtb = usage_z + trend_z + opp_def_z
    tau = 1.5 if is_alt else 1.0
    return rtb >= tau
```

### F5. Independent extreme tail-total/spread boosters

**Problem observed:** the 6-leg and 9-leg NFL moneyline combos (9F0A443DBCE, EEDB55C8BBB) miss on game-level legs (CARCLE, CINPIT, SEAWAS). These are spread/total-adjacent legs where the model has no independent tail booster.

**Fix — Independent Extreme Tail Booster (IETB):**
- **Feature definition:** for game-level spread/total legs, compute `ietb = |p_model - 0.5|` (distance from coin-flip) and require the leg to be *independent* of other legs on the same ticket (no same-game concentration above the cap).
- **Threshold:** `ietb ≥ 0.35` (i.e., model probability ≥ 0.85 or ≤ 0.15) AND `same_game_count ≤ 1` per ticket.
- **Why independent:** the discovery note confirms same-game concentration drags RFQ fill/fair (median 0.514 for 3-sport vs 0.860 for 1-sport). IETB must not stack correlated legs.
- **Pseudocode:**
```python
def independent_extreme_booster(p_model, same_game_count):
    if same_game_count > 1:
        return REJECT  # concentration cap
    return abs(p_model - 0.5) >= 0.35
```

### F6. Dabble 16-leg accuracy — the exact-16 constraint

**Standing rule:** Dabble slips are always exactly 16 legs. This is a hard constraint, not a target.

**Finding:** on a 16-leg slip, even a 90% per-leg rate yields `0.90^16 ≈ 18.5%` joint hit probability under independence. To reach a meaningful ticket hit rate on Dabble, the per-leg rate must be pushed toward the alt-line ceiling (≥ 0.95) *and* legs must be selected for low correlation. The D02F86A98D2 ticket (16 legs, 75% leg hit rate) is the cautionary example: 75% per-leg is not enough at 16 legs.

**Fix — Dabble 16-leg accuracy gate:**
- Every Dabble leg must pass PSF (`τ = 0.94` alt / `0.90` main) **and** the ticket must satisfy a joint-probability budget: `Π p_i ≥ 0.15` (i.e., at least 15% modeled joint hit probability) before the slip is submitted.
- If the budget cannot be met with 16 legs, the slip is **not** submitted (never pad with weak legs to reach 16; never drop below 16 — the rule is exactly 16, so the correct action is to skip the slip).
- **Pseudocode:**
```python
def dabble_16_gate(legs):
    assert len(legs) == 16
    if not all(protected_star_floor(l.p_model, l.p_ask, l.is_alt, l.cap_hit) == ACCEPT for l in legs):
        return SKIP_SLIP
    joint = math.prod(l.p_model for l in legs)
    return SUBMIT if joint >= 0.15 else SKIP_SLIP
```

### F7. Combo multiplier efficiency

**Problem observed:** the ticket export shows fill multipliers from 6.98x (6 legs) to 1335x (14 legs) and 1038x (95 legs). The discovery note confirms parlay overpricing grows with leg count (Moshrefi arXiv:2607.14430). High multipliers are *not* efficiency — they are the market charging a leg-count markup.

**Fix — Combo Multiplier Efficiency (CME) metric:**
- **Definition:** `cme = (Π p_model_i) / (1 / fill_multiplier)`. A `cme < 1.0` means the market multiplier is pricing the combo *above* the model's joint probability (overpriced); `cme > 1.0` means the combo is underpriced relative to the model.
- **Threshold:** only submit combos with `cme ≥ 1.0` after fees, and never submit a combo where `leg_count > 16` unless it is a Kalshi combo explicitly approved under the protected-picks regime (Kalshi combos are not bound by the Dabble 16-leg rule).
- **Pseudocode:**
```python
def combo_multiplier_efficiency(legs, fill_multiplier, fees_usd, stake_usd):
    joint = math.prod(l.p_model for l in legs)
    fair_mult = 1.0 / joint
    net_mult = fill_multiplier * (1 - fees_usd / stake_usd)
    return net_mult / fair_mult  # >= 1.0 to submit
```

### F8. Pre-bet / post-mortem auditing

**Fix — two-gate audit:**
- **Pre-bet gate (shadow):** before any ticket is submitted, emit a shadow record with `joint_prob`, `cme`, `psf_pass`, `rtb_pass`, `ietb_pass`, `same_game_max`, `leg_count`, and `budget_pass`. Reject if any mandatory gate fails.
- **Post-mortem gate:** after settlement, join the shadow record to the settled ticket and compute `missed_legs`, `passed_winners`, and `counterfactual_flip` (would the ticket have hit if the failed gate had been applied?). Feed `counterfactual_flip` back into the promotion criteria.

---

## Evidence and data used

- `research/discovery/2026-12-24_discovery.md` (excerpt): parlay overpricing grows with leg count (Moshrefi arXiv:2607.14430); calibration slopes vary by horizon (Le arXiv:2602.19520); NCAAB 90%+ legs overstate joint chance ~3.5x; same-game concentration drags RFQ fill/fair (0.514 vs 0.860); NBA NO miss0 +5.90 pp conditional only.
- `research/claude_handoff/real_tickets_export.csv` (excerpt): settled Kalshi combos, 6–95 legs, fill multipliers 6.98x–1335x, fees, net PnL, one cashed-out ticket (D02F86A98D2).
- `research/claude_handoff/real_ticket_legs_export.csv` (excerpt): leg-level `leg_result` (hit/miss), sport, market ticker, `is_protected` (all `no` in visible rows — a finding in itself: *PROT was not set on visible player-prop legs).
- **Not available to this pass:** full CSV files, any SQLite DB, `odds_hist.db`, live models, recorder, port :8787. All counts are from visible excerpts and are labeled illustrative.

**Sample sizes (visible excerpt only):** 4 tickets with leg-level detail; 43 leg rows visible; 25 hits, 18 misses (58.1% leg hit rate on the visible subset). This is far below the 75% main-line bar and is the measured gap.

---

## Near-miss / inverse lines

- **Near-miss (missed legs that were close):** the 4 misses on D02F86A98D2 (ARINYG, DALHOU, NEBUF, and one more) are the highest-value near-misses — converting any one of them flips a 16-leg ticket. These are the priority targets for PSF/RTB.
- **Inverse side (passed winners):** the 12 hits on D02F86A98D2 are passed winners — correct calls wasted by 4 misses. The inverse-side lesson: the model's hit signal is real; the loss is construction. Do not "fix" the hits; fix the misses and the leg count.
- **Inverse-side risk:** on 90D630B9E03 (33.3% leg hit rate, all NFL TD props), the inverse side is *not* a construction problem — it is a signal problem. Treating it as construction (e.g., shortening the slip) would mask a real model failure. Route it to PSF/RTB, not to CME.
- **Near-miss on *PROT:** all visible player-prop legs show `is_protected = no`. That is a standing-rule violation in the historical data (or a data-export artifact). Either way, it is a near-miss on the *PROT mandate and must be audited before any promotion.

---

## Risks and false-positive checks

1. **Small-sample overstatement.** The counterfactual flips (+1 ticket per fix) are computed on 4 tickets. A single flip is not evidence of an edge. **Check:** recompute on the full CSV with chronological walk-forward splits; require t-stat ≥ 3 before promotion.
2. **Independence assumption.** `0.75^16` and the joint-probability budget assume independent legs. Same-game legs are correlated, so the true joint probability is *higher* than the product for positively correlated legs and *lower* for negatively correlated legs. **Check:** compute empirical joint hit rate vs. product on the full sample; report calibration (reliability curve) and Brier score.
3. **Look-ahead leakage.** PSF/RTB/IETB features must use only data available before the prediction timestamp. **Check:** walk-forward split with a strict timestamp cutoff; no feature may reference post-placement data.
4. ***PROT data artifact.** `is_protected = no` on all visible player props may be an export bug rather than a real violation. **Check:** verify against the source JSONL before concluding a rule breach.
5. **Cashed-out ticket contamination.** D02F86A98D2 was cashed out (later settlement `no`). Including it in hit-rate denominators can bias results. **Check:** report hit rate both with and without cashed-out tickets.
6. **Multiplier efficiency vs. true probability.** CME ≥ 1.0 is a *quote* efficiency check, not a true-probability check. Per the brief, prioritize true leg hit probability and calibration over quote EV. **Check:** CME is a secondary gate; PSF/RTB/IETB are primary.
7. **Dabble 16-leg budget may be unattainable.** If `Π p_i ≥ 0.15` cannot be met with 16 legs at τ = 0.94, the gate will skip most slips. That is the correct behavior under the standing rule (never pad, never drop below 16), but it must be monitored for opportunity cost. **Check:** shadow-run the gate for 30 days and report skip rate and counterfactual hit rate of skipped slips.

---

## Recommended next tests

1. **Full-file counterfactual recomputation.** Recompute ML/PW/flip counts on the complete `real_tickets_export.csv` and `real_ticket_legs_export.csv` with chronological walk-forward splits. Report hit rate, calibration, Brier score, and sample sizes. (t-stat ≥ 3 bar.)
2. **PSF shadow test.** Run `protected_star_floor` in shadow on all historical player-prop legs; report how many missed legs it would have rejected and how many passed winners it would have wrongly rejected (false-positive rate).
3. **RTB shadow test.** Compute `rtb_score` on historical player props using only pre-timestamp data; report AUC for hit/miss and calibration.
4. **IETB concentration test.** Measure same-game concentration on historical tickets and test whether `same_game_count ≤ 1` improves joint hit rate.
5. **Dabble 16-leg budget backtest.** Shadow-run the `Π p_i ≥ 0.15` gate on historical 16-leg slips; report skip rate and counterfactual hit rate.
6. **CME vs. true probability.** Compare CME ≥ 1.0 tickets against actual hit rate; confirm CME is not a false-positive proxy for true edge.
7. ***PROT audit.** Verify `is_protected` in the source JSONL against the export; confirm whether the `no` values are real or an export artifact.
8. **Promotion criteria (explicit):** a fix is promoted only if, on walk-forward splits, it raises ticket hit rate with t-stat ≥ 3, does not increase Brier score, and passes the false-positive checks above. Nothing goes live without Blaine's approval.

---

*End of report. Research/spec only — no bets, no orders, no production edits.*