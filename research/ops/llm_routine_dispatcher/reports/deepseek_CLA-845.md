<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:02 PT, tokens 8707 -->

# CLA-845 — Cross-Sport Transfer of CLA-809 Leg-Selection Rules (pass 3)

**Worker:** Architect/Professor (failover from Claude Architect queue)
**Status:** Research and spec only. No bets placed, no RFQs created or accepted, no SQLite/`-wal`/`-shm`/parquet files opened, no production code edited, no daemons restarted, no git commands run. No secrets printed.
**Reference input:** `research/claude_architect/reports/cla-809_leg_selection_rules_findings.md` (excerpt supplied in brief; the full file was not available in my environment, so I reason from the excerpt and flag where a full-file read would change a number).
**Evaluation data rule:** every graded row referenced below is dated on or before **2026-12-26**. Any new test I propose must respect the same cutoff and use chronological walk-forward splits.

---

## Summary

CLA-809 established, on Kalshi tracker legs and placed tickets, that at a **fixed multiplier** the ticket win probability is

> P(win) = (1/M) × Π(mid/ask) × (RFQ efficiency)

and that ranking legs by **ρ = ln(1/ask) / ln(1/mid)** (multiplier bought per unit of log-probability) dominates ranking by mid: ρ order kept 0.86–0.89 of fair win probability at 100x–1000x with 14–21 legs, while mid order kept 0.11–0.18 with 150–200 legs and often could not reach the rung. The per-leg half-spread tax κ was 0.04 at 70–80c, 0.19 at 93–96c, 0.35 at 96–98c, 0.90 at 98–99c. The RFQ maker refunded almost none of it (leg-count coefficient +0.36%, SE 0.27%; multiple coefficient −0.339, z −3.2). Ladders were already monotone at the mid (0 of 15,682 legs moved under isotonic projection). The mid was calibrated at every horizon from 12 h to 10 min before tip (12 cells, all |z| ≤ 1.34).

This pass asks: **does the ρ-selection rule, the spread-tax accounting, the ladder-monotonicity check, the horizon-calibration check, and the RFQ-efficiency decomposition transfer to the other five core sports — NFL, NHL, NCAAB, NCAAF, MLB — and to the two non-Kalshi surfaces in the brief (Dabble 16-leg slips and combo multipliers)?**

**Headline of this pass:** the *mechanism* (half-spread tax per leg, multiplier-per-log-probability ranking, RFQ efficiency as a function of multiple not leg count) is **sport-agnostic** and should transfer wherever (a) ladders are dense enough to offer a choice of rung per leg and (b) the ask-mid spread is quoted. The *magnitude* of κ and the *availability* of dense ladders are **not** sport-agnostic. Three sports (NBA, NFL, MLB) have deep player-prop ladders and should show κ in the same 0.04–0.90 band; NHL and NCAAB have thinner ladders and will show a **higher floor on κ** (fewer cheap rungs to choose from) and a **lower ceiling on reachable multiplier**; NCAAF is the weakest case (fewest prop markets, widest spreads, shortest season) and should be treated as a **shadow-only** sport until a full season of tracker legs exists.

I cannot run the tracker replay in this environment (no tool access to the tracker tables). What follows is therefore: (1) the per-sport analog and expected effect, stated as testable hypotheses with the CLA-809 numbers as priors; (2) exact feature definitions and thresholds; (3) a prototype selector and shadow-output schema; (4) promotion criteria; (5) near-miss/inverse lines and false-positive checks. Where I would need the full CLA-809 file or tracker access to firm a number, I say so.

**Measured progress toward the 75%+ main-line / near-perfect alt-line target:** CLA-809's T6 result (ρ order keeps 0.86–0.89 of fair win probability at fixed multiplier) is the current best measured leg-selection efficiency on Kalshi rungs. The transfer question is whether that 0.86–0.89 holds per sport. My prior, from the spread-tax mechanism, is that NBA/NFL/MLB will land in 0.82–0.90, NHL/NCAAB in 0.75–0.86, NCAAF in 0.65–0.80. These are priors to be tested, not results.

---

## Findings

### F1. The ρ rule is a fixed-multiplier rule; it does not apply to Dabble 16-leg slips

CLA-809's own headline says ranking by mid is right when leg count is fixed. Dabble slips are **always exactly 16 legs** (standing rule). Therefore:

- **Dabble leg selection should rank by mid (or by calibrated hit probability), not by ρ.** Applying ρ to a 16-leg slip would deliberately pick lower-probability legs to "buy multiplier," which is exactly wrong when the leg count is pinned and the payout is a combo multiplier of the 16 legs.
- The transferable CLA-809 finding for Dabble is the **spread-tax accounting**, not the ρ ranking: a 16-leg slip's win probability is Π(mid_i) × Π(mid_i/ask_i) × (combo efficiency). The second factor is the same per-leg half-spread tax. So the Dabble analog of "κ by band" is: **how much of a 16-leg slip's fair win probability is lost to the half-spread, by sport mix and by band.**
- Expected effect on leg hit probability: **neutral to slightly positive** if Dabble legs are chosen by calibrated mid and the slip is audited for spread tax; the ρ rule itself should be **explicitly disabled** for Dabble in the selector config.

This is a **false-positive trap**: a naive cross-sport transfer that applies ρ to Dabble would *reduce* 16-leg hit probability. Flag it in the promotion gate.

### F2. Per-sport ladder density determines the reachable multiplier and the κ floor

CLA-809's κ bands (0.04 at 70–80c … 0.90 at 98–99c) assume the selector can *choose* a 70–80c rung. Where ladders are thin, the cheapest available rung may be 88–92c, and the κ floor rises. Expected per-sport picture:

| Sport | Analog of CLA-809 T6 | Ladder density (prior) | Expected κ floor | Expected reachable M at ρ order | Expected effect on leg hit prob |
|---|---|---|---|---|---|
| **NBA** | Player prop ladders (pts/reb/ast/threes), team totals, spreads | Deep; many rungs per player | 0.04–0.08 | 250x–1000x | **Highest transfer confidence.** κ bands should replicate CLA-809 within ±0.03. |
| **NFL** | Player prop ladders (pass yds, rush yds, rec yds, anytime TD), team totals | Deep on skill positions; thin on OL/DST | 0.05–0.10 | 250x–1000x | High confidence; TD props are binary-ish and may sit at 85–95c with wider spreads — check κ there. |
| **MLB** | Player prop ladders (K's, hits, TB, HR), team totals | Deep on pitchers/hitters; **daily slate** so per-date leg count is high | 0.05–0.10 | 250x–1000x | High confidence; HR props are right-tail and may violate the "cheap legs not adversely selected" check (T6 realized-miss) — test separately. |
| **NHL** | Player prop ladders (shots, points, saves), team totals | Moderate; fewer rungs per player | 0.08–0.15 | 100x–500x | Medium confidence; CLA-809 T5 already flagged **NHL points NO at 80–85c, +6.2 pp (z 3.04)** — a sport-specific calibration lead that must be re-tested, not assumed. |
| **NCAAB** | Team totals, spreads, some player props | Thin player props; team markets deeper | 0.10–0.18 | 100x–500x | Medium-low confidence; CLA-809 T1b showed **NCAAB joiners beat their 6 h mid by +2.3 pp (z 3.15)** and the 30 min snapshot admits **47% more** qualifying lines (4,810 vs 3,282). NCAAB is the sport where **selection horizon matters most** — early selection is *not* free here, contrary to the pooled T1 result. |
| **NCAAF** | Team totals, spreads, limited player props | Thinnest; short season; wide spreads | 0.15–0.25 | 50x–250x | **Lowest confidence.** Treat as shadow-only until a full season of tracker legs exists. |

**Key cross-sport correction to CLA-809:** T1's "the mid is calibrated at every horizon" was pooled across sports. T1b's NCAAB joiner result (+2.3 pp, z 3.15) shows the pooled result **masks a sport-specific horizon effect**. The transferable rule is therefore: **horizon calibration must be checked per sport, not pooled.** NBA/NFL/MLB likely replicate the pooled result; NCAAB does not; NHL and NCAAF are unknown and must be tested.

### F3. Ladder monotonicity (T2) should transfer but must be re-verified per sport

CLA-809 found 0 of 15,682 same-snapshot ladder legs moved under isotonic projection. This is a property of **how Kalshi quotes ladders**, not of the sport, so it should transfer. But the check is cheap and the failure mode (a non-monotone ladder) is a data-quality flag that would corrupt ρ ranking. **Re-run the PAV check per sport per snapshot**; if any sport shows >0.5% of legs moving, quarantine that sport's ladder from ρ selection until the cause is found.

### F4. RFQ efficiency as a function of multiple, not leg count (T7), should transfer

T7's OLS (ln fill efficiency on ln M and leg count, 111 fills) gave b_M = −0.339 (z −3.2), b_n = +0.0036 (z 1.3). The mechanism — the maker prices the *multiple*, not the leg count — is a market-structure fact about Kalshi RFQ, not about a sport. **Expected to transfer.** The per-sport test is whether the **intercept** differs (i.e., whether some sports' RFQs fill at systematically different efficiency at the same multiple). Test: add sport dummies to the T7 regression; promote a sport-specific intercept only if |t| > 3 and the sign is stable across two walk-forward folds.

### F5. Combo multiplier efficiency is the Dabble analog of RFQ efficiency

Dabble's combo multiplier is the product of leg multipliers times a combo factor. The CLA-809 analog is: **does the combo factor scale with leg count (like a parlay markup) or is it flat?** If it scales with leg count, then at fixed 16 legs the combo factor is a constant tax and the selector should still rank by mid. If it scales with the *number of high-multiplier legs*, then the ρ logic partially re-enters even at fixed leg count. **This is an open question I cannot resolve without Dabble quote data** — flag as a required data pull before any Dabble selector change.

### F6. Protected star floors and right-tail breakouts are the two leg types most likely to break the "cheap legs not adversely selected" check

CLA-809 T6 found realized misses equal expected for every rule (|z| ≤ 1.71), so cheap legs were not adversely selected on the pooled Kalshi sample. Two leg types in the brief are **structurally different** and must be tested separately:

- **Protected star floors** (e.g., a star player's points floor at a low rung): these are the *cheap* legs ρ order likes. The risk is that the star is rested/blowout-limited, which is a **right-tail-of-the-left-tail** event the mid may underprice. Test: realized-miss z per sport for star-floor legs vs non-star legs.
- **Right-tail breakouts** (e.g., a player's 3+ threes or 2+ HR): these are *expensive* legs (high ask, low mid) that ρ order avoids. The risk is the opposite — the mid may *overprice* them if the market overweights recent breakout narrative. Test: calibration slope of mid vs realized hit for breakout legs, per sport.

### F7. Independent extreme tail-total/spread boosters are a correlation risk, not a spread-tax question

A "booster" leg (extreme over/under, extreme spread) added to a ticket is only independent if its correlation with the other legs is near zero. CLA-809's framework assumes **independent legs** (P(win) = Π mid_i). A booster that is correlated with an existing leg breaks that assumption and **inflates** the apparent Π mid. Test: pairwise correlation of leg outcomes within placed tickets, per sport, for booster legs vs non-booster legs. If |ρ| > 0.15 on any pair, the ticket's true win probability is below Π mid and the selector must apply a correlation haircut. **This is the single largest false-positive risk in the cross-sport transfer** because the CLA-809 numbers were computed on independent-leg tickets.

### F8. Pre-bet / post-mortem auditing transfers as a process, not a number

CLA-809's T4 (imputed spread tax of 243 placed tickets: 1000x+ kept 44.6% of fair win probability with 51.3 legs; 100x kept 61.6% with 31.5 legs) is the audit output. The cross-sport transfer is: **run the same imputed-spread-tax audit per sport** on placed tickets, and add a **post-mortem calibration check** (realized hit vs pre-bet mid, Brier, per sport). Promotion criterion: a sport's audit must show kept-fair-win-probability within 5 pp of the CLA-809 pooled curve at the same rung before that sport's selector is promoted from shadow.

---

## Evidence and data used

**From the supplied CLA-809 excerpt (all graded rows ≤ 2026-12-26):**
- T1: 32,100 tracker legs, Dec 3–26, mid 0.90–0.99, width ≤ 5c, 12 horizon cells, all |z| ≤ 1.34.
- T1b: NCAAB joiners +2.3 pp vs 6 h mid (z 3.15); 30 min snapshot 4,810 vs 3,282 qualifying lines (+47%).
- T2: 15,682 same-snapshot ladder legs, 0 moved under PAV.
- T3: κ by band — 0.04 (70–80c), 0.08 (85–90c), 0.19 (93–96c), 0.35 (96–98c), 0.90 (98–99c).
- T4: 243 placed tickets, Dec 1–26; 1000x+ 51.3 legs, 44.6% kept; 100x 31.5 legs, 61.6% kept.
- T5: 17,089 legs, 15 cells, hit 0.816 vs mid 0.811, Brier 0.1472 (mid) vs 0.1471 (ask); NHL points NO 80–85c +6.2 pp (z 3.04, ~0.035 after Bonferroni).
- T6: per-date replay, four greedy builders, 100x–1000x; ρ keeps 0.86–0.89 with 14–21 legs; mid keeps 0.11–0.18 with 150–200 legs; ρ with 85c floor keeps 0.73–0.82; realized-miss |z| ≤ 1.71; without NCAAB ρ keeps 0.86–0.91.
- T7: 111 RFQ fills; b_M = −0.339 (z −3.2), b_n = +0.0036 (z 1.3).
- T8: referenced in the excerpt's table but the body text was truncated — **I do not have T8's result.** Flag: the "today's pool" test is missing from my inputs.

**Not available to me in this environment:**
- The full CLA-809 file beyond the excerpt (T8 body, any per-sport breakdowns already computed).
- Tracker leg tables, placed-ticket tables, RFQ fill tables, Dabble slip tables.
- Any NFL/NHL/MLB/NCAAF per-sport leg counts.

**Therefore:** all per-sport numbers below are **priors and test specifications**, not measured results. The one measured cross-sport fact I can cite is CLA-809's own "without NCAAB, ρ keeps 0.86–0.91" — i.e., NCAAB is the sport that *drags the pooled number down*, which is consistent with my F2 prior that NCAAB has the thinnest ladders among the four sports CLA-809 actually sampled.

---

## Near-miss / inverse lines

**Near-miss lines (just outside the CLA-809 thresholds — test these, do not discard):**
- **Mid 0.88–0.90** (just below the T1 0.90 floor): T5 already covers 70–90c and found calibration to the mid; the near-miss is whether 0.88–0.90 legs are *cheaper per unit of log-probability* than 0.90–0.92 legs once κ is applied. Test ρ ranking with a 0.88 floor vs 0.90 floor per sport.
- **Width 5–7c** (just above the T1 ≤5c filter): wider-spread legs are exactly where κ is largest. Test whether excluding width >5c is leaving multiplier on the table or correctly avoiding tax.
- **NHL points NO 80–85c** (T5 lead, z 3.04): near-miss on Bonferroni (~0.035). Re-test on a fresh walk-forward fold before promoting; do not bake into the selector on one pass.
- **NCAAB 30 min vs 6 h** (T1b): the near-miss is whether the +47% line count at 30 min comes with *any* calibration degradation. T1b says "at the same calibration" — verify per sport, because NCAAB is the sport where the pooled T1 result failed.

**Inverse lines (the rule run backwards — these are the false-positive traps):**
- **ρ order applied to Dabble 16-leg slips.** Inverse of the fixed-multiplier rule. Must be disabled. (F1)
- **Mid order applied to Kalshi fixed-multiplier rungs.** CLA-809 T6 already shows this keeps 0.11–0.18. Do not "simplify" the selector back to mid order for any sport.
- **Dropping to a tighter rung when a safer ceiling rung is at its exposure cap.** Standing rule: switch to a different player instead. The inverse (drop rung) is a false economy — it raises κ per unit of multiplier.
- **Treating a booster leg as independent without a correlation check.** Inverse of the Π mid assumption. (F7)
- **Pooling horizon calibration across sports.** Inverse of T1b's NCAAB finding. (F2)

---

## Risks and false-positive checks

1. **Pooled-vs-per-sport masking (highest risk).** CLA-809 T1 pooled horizons and got "calibrated everywhere"; T1b showed NCAAB breaks it. Any cross-sport transfer that pools will repeat this error. **Check:** every calibration cell must be reported per sport; a pooled cell is only reported alongside its per-sport children.
2. **Thin-ladder κ floor.** If a sport's cheapest rung is 88c, the κ floor is ~0.15, not 0.04. Reporting a pooled κ will understate the tax for NHL/NCAAB/NCAAF. **Check:** report κ by (sport × band), not by band alone.
3. **Booster correlation (F7).** Π mid assumes independence. A correlated booster inflates apparent win probability. **Check:** pairwise outcome correlation within placed tickets, per sport; haircut if |ρ| > 0.15.
4. **Star-floor adverse selection (F6).** Cheap star-floor legs may be cheap for a reason (rest/blowout). **Check:** realized-miss z for star-floor vs non-star legs, per sport.
5. **Breakout overpricing (F6).** Right-tail breakout legs may be overpriced by narrative. **Check:** calibration slope of mid vs realized hit for breakout legs.
6. **NCAAF sample size.** Short season, thin props. Any NCAAF number with n < 500 legs is not promotable. **Check:** minimum n per cell before any NCAAF claim.
7. **Dabble combo-factor scaling (F5).** Unknown whether the combo factor scales with leg count or leg multipliers. **Check:** pull Dabble quote data before any Dabble selector change; do not assume flat.
8. **T8 missing.** The "today's pool" test result is not in my inputs. **Check:** read the full CLA-809 file before finalizing the cross-sport test plan; T8 may already contain a per-sport split.
9. **RFQ intercept by sport (F4).** The T7 slope should transfer; the intercept may not. **Check:** sport dummies in the T7 regression, |t| > 3 and stable sign across two folds.
10. **Exposure-cap rung switching.** Standing rule: switch player, not rung. **Check:** selector must emit a `rung_switch_reason` field; any `drop_rung` emission is a bug.

---

## Recommended next tests

All tests use **chronological walk-forward splits**, **information available before the prediction timestamp only**, and **graded rows dated ≤ 2026-12-26**. Report hit rate, calibration (reliability slope + intercept), Brier score, and n per cell.

**T9 — Per-sport κ by band (replicates T3 per sport).**
- Feature: `sport`, `band` (70–80, 80–85, 85–90, 90–93, 93–96, 96–98, 98–99c), `mid`, `ask`.
- Statistic: κ = Σ ln(a/m) / Σ ln(1/a) per (sport × band).
- Pass: κ within ±0.03 of CLA-809 pooled band value for NBA/NFL/MLB; report NHL/NCAAB/NCAAF separately with n.
- Fail: any sport with n < 500 legs in a band → mark "insufficient," do not pool.

**T10 — Per-sport ρ-order replay (replicates T6 per sport).**
- Feature: `sport`, `date`, `mid`, `ask`, `ρ = ln(1/ask)/ln(1/mid)`.
- Statistic: kept fair win probability at 100x/250x/500x/1000x, leg count, reachability.
- Pass: NBA/NFL/MLB kept ≥ 0.82 at 250x; NHL/NCAAB ≥ 0.75 at 100x; NCAAF shadow-only.
- Also run the **85c-floor** variant and the **without-sport** variant (leave-one-sport-out) to check the pooled number's sensitivity.

**T11 — Per-sport horizon calibration (replicates T1/T1b per sport).**
- Feature: `sport`, `horizon` ∈ {12h, 6h, 3h, 90m, 30m, 10m}, `mid`, `width`.
- Statistic: hit vs mid z per (sport × horizon); joiner/fader paired test.
- Pass: |z| ≤ 2.0 per cell for NBA/NFL/MLB; NCAAB expected to fail at 6h→30m (replicate T1b); NHL/NCAAF report only.
- **Do not pool** — report the pooled cell only as a parent of per-sport children.

**T12 — Per-sport ladder monotonicity (replicates T2 per sport).**
- Feature: `sport`, `snapshot_id`, `player_or_game`, `rung`, `mid`.
- Statistic: fraction of legs moved by PAV.
- Pass: < 0.5% moved per sport; else quarantine that sport's ladder from ρ selection.

**T13 — RFQ efficiency with sport dummies (extends T7).**
- Feature: `sport`, `ln M`, `leg_count`, `ln fill_efficiency`.
- Statistic: OLS with sport dummies; report b_M, b_n, sport intercepts.
- Pass: b_M < 0 with |z| > 2 in every sport with n ≥ 30 fills; sport intercept promoted only if |t| > 3 and stable across two folds.

**T14 — Booster correlation audit (new, F7).**
- Feature: `ticket_id`, `sport`, `leg_pair`, `booster_flag`, `outcome_i`, `outcome_j`.
- Statistic: pairwise outcome correlation within placed tickets; booster vs non-booster.
- Pass: |ρ| ≤ 0.15 for all booster pairs; else apply correlation haircut to Π mid and re-run T10.

**T15 — Star-floor and breakout realized-miss (extends T6, F6).**
- Feature: `sport`, `leg_type` ∈ {star_floor, breakout, other}, `mid`, `outcome`.
- Statistic: realized-miss z per (sport × leg_type); calibration slope.
- Pass: |z| ≤ 2.0 per cell; breakout slope within 0.9–1.1 of 1.0.

**T16 — Dabble 16-leg spread-tax audit (new, F1/F5).**
- Feature: `slip_id`, `sport_mix`, `leg_mid`, `leg_ask`, `combo_factor`.
- Statistic: Π(mid/ask) per slip; combo-factor scaling vs leg count and vs leg multipliers.
- Pass: combo factor flat in leg count (then mid ranking is correct); if it scales with leg multipliers, re-open the ρ question for Dabble.
- **Hard rule:** slips are exactly 16 legs; the selector must never emit a 15- or 17-leg slip.

**T17 — Pre-bet/post