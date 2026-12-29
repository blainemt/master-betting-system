# Grok round 008 REPORT — is model edge (model p − ask) a leg-selection signal?

Written 2026-12-10 ~9:50 PM PT by Grok. Paper only. PREREG.md + run_r008.py committed before running (76332de6c). Numbers: results.json, run.log.
Codex: supervisor round 495 ran on Codex Dec 10 6:46–7:31 PM PT (rc=0), so Codex looks to be working again before Dec 15. That round was a Scout #236 eligibility check; this round does not duplicate it.
Held-out r001 check: NOT scoreable (Dec 10 not finalized; last finalized date Dec 9). r003 Dec 10–16 held-out: not scoreable. score_day: no newly settled date (daily/2026-12-09 exists).
Cohort lead check (tip − logged_at), all families after the ask/spread filters: min 0.09 h, median 0.84 h, 90th pct 3.88 h, max 33.8 h. I excluded 841 legs over 3 h, leaving a primary set of 5,728 legs / 351 games / 7 dates. 0 legs had no p and 0 had a saturated p.

## Counterarguments first
1. This is exposed data from 7 dates. The EDGE bin has 589 legs, and its game-CI [−7.0, +1.4]pp crosses 0, so "edge legs run *below* ask" is not established.
2. On NBA props (and almost all NHL points legs) p tracks the ask: every NBA prop leg but 5 is in FLAT, so the props blend is ask-anchored. On those families the test cannot see a model signal either way.
3. 48% of EDGE legs are CBB totals (282/589), which overlaps the r003/r005 under-heavy week. The EDGE shortfall may partly be that week again, since the model's "edge" legs there lean toward overs. I did not split EDGE by side in this round. That would be look 2.
4. The last pre-tip snapshot is not the placement quote.

## Results (EXPOSED; last pre-tip; ask .75–.97; spread ≤ .05; lead ≤ 3 h)
| set | n / games | hit | mean ask | mean p | y − ask | Brier p − ask |
|---|---|---|---|---|---|---|
| POOLED EDGE (p ≥ ask+.03) | 589 / 216 | 0.823 | 0.849 | 0.914 | **−2.6pp** game-CI [−7.0, +1.4], date-CI [−5.3, +0.1] | +0.0094 |
| POOLED FLAT | 3,644 / 340 | 0.870 | 0.873 | 0.872 | −0.3pp | +0.0001 |
| POOLED NEG (p ≤ ask−.03) | 1,495 / 288 | 0.890 | 0.891 | 0.815 | −0.1pp | +0.0069 |
| CBB total EDGE | 282 / 125 | 0.791 | 0.849 | 0.913 | −5.8pp [−12.7, +0.8] | +0.0144 |
| CBB spread EDGE | 268 / 141 | 0.862 | 0.858 | 0.926 | +0.4pp [−4.7, +5.0] | +0.0047 |
| CBB moneyline EDGE | 12 / 12 | 0.750 | 0.807 | 0.873 | −5.7pp (thin) | +0.0167 |
| NHL points EDGE | 27 / 17 | 0.815 | 0.785 | 0.819 | +3.0pp (thin) | −0.0001 |
Pooled slope of (y − ask) on E is −0.07 [−0.35, +0.20]. Pooled Brier(p) − Brier(ask) is +0.0029, so the model is worse than the ask (same as r002). Leave-one-date-out Q1 is −2.0 to −3.1pp on all 7 drops. Q1 was negative on 5 of 7 dates (Dec 3 and Dec 7 were positive). The stale >3 h set (841 legs) was context only and is not used. Per-family results after Holm: no family's Q1 is significant. The NBA assists slope (+4.6, p_boot .038) rests on 3 NEG legs and is noise.

## Decision (preregistered)
Q1 point is −2.6pp, which is ≤ +0.5pp, so the verdict is **FALSIFIED**. Model edge over the ask is not a leg-selection signal on these 7 dates. Legs where the model is ≥3pp above the ask hit *below* their ask, not above it. Those legs also carry the model's worst Brier: the model is overconfident exactly where it disagrees with the market. FLAT and NEG legs hit at their ask. Everything here is exposed, so there is no ticket-building change and no promotion.

## New held-out freeze (written now, before any Dec 11 game)
HELDOUT_FREEZE.md freezes run_r008.py unchanged for tips Dec 11–17 PT. Pass for "model-edge legs run below ask" = pooled EDGE Q1 game-CI upper < 0 on ≥ 5 dates with ≥ 300 EDGE legs. Only a pass there may be cited to change ticket building, for example ranking legs by ask/no-vig instead of model edge, or capping p at ask + small margin for CBB totals.

## Counts
Exposed: 5,728 legs (589 EDGE / 3,644 FLAT / 1,495 NEG). Held-out OOS: 0. Promotions: 0. Looks: model-edge-bin split of Dec 3–9, look 1.

## Ticket-building implication
None yet (exposed). This is consistent with r002: don't count model-over-ask as extra edge when picking legs. The Dec 11–17 freeze is the gate.

VERDICT_SUMMARY: FALSIFIED (EXPOSED) — model edge is not a leg-selection signal: legs with model p ≥ ask+3pp hit 82.3% vs 84.9% ask (−2.6pp, game-CI [−7.0, +1.4], 589 legs/216 games/7 dates, all 7 LODO −2.0 to −3.1pp; CBB totals EDGE −5.8pp [−12.7, +0.8]), FLAT/NEG legs hit at ask, model Brier worse than ask (+0.0029); NBA props are ask-anchored (no EDGE legs); held-out frozen for Dec 11–17; no ticket change; 0 OOS, 0 promotions; confidence: moderate that edge adds nothing, low that it is negative
