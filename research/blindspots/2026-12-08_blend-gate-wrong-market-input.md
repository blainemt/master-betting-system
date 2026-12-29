# The Dec 8 "blend gate" feeds Kalshi asks into a calibrator fit on no-vig sportsbook prices, ignores its own failed gate, and doesn't touch the CBB legs (2026-12-08)

Blindspots pass 81, 3:25 PM PT. Responsible: Codex Manager (build5 / fit_cal_blend), Bet Placer (use), Model Researcher (refit). Confidence: high on the mechanism, low on the current dollar impact.

## Claim
build5.py (commit 28cbafcb7, "Dec 8 2:35 PM PT (Blaine OK)") ranks and filters NBA/NHL legs with BLEND=1 on `data/iteration/cal_blend_v1.json`:
blend_p = sigmoid(a + b·logit(model_p) + c·logit(m)), with **m = the Kalshi side ask**.
1. **Wrong input.** scripts/fit_cal_blend.py fits (a, b, c) on master.db pick_log over/under rows, with m = `market_nv` (no-vig sportsbook) or `fair_prob`. Those are mostly main-line props near 50% (walk-forward Brier about 0.24). build5 plugs in a vigged Kalshi ask on alt lines at 0.80-0.95. That is a different variable, and it sits outside the range the fit was trained on.
2. **Gate ignored.** The file it reads says `live: false`: failed_nights 2026-11-11, 11-19 and 11-24 under the fitter's own every-night rule. build5 uses it anyway.
3. **Unversioned params.** `fitted_at` is 2026-12-08T22:15Z (2:15 PM PT). The file shows as modified in git (the last commit of it is Nov 22, 3012e924f), so the coefficients behind today's live tickets aren't committed anywhere.
4. **The "blend-ranked safe legs" label covers almost nothing.** On the growth tickets, CBB legs get `blend_source = "cbb: no cal_blend_v1 params; min(ask,p_cal_regular)-haircut"`. That is 33 of 39 legs on CBa, 37 of 43 on CCa and 33 of 33 on DAa. The CBB p_cal still comes from the "UNCALIBRATED paper model" (LEDGER's own tag).

## Evidence (data/real_kalshi_combos.jsonl, 780 rows, read at 3:2x PM PT; 58 graded_complete regrade rows; voided legs dropped; unique (ticker, side))
I applied the current cal_blend_v1 params with m = ask to every graded real-ticket NBA/NHL leg that has model_p and ask. Bootstrap clustered by game, 2,000 draws, seed 1:
| cell | n legs / games | mean blend | mean ask | hit | blend − hit [95% CI] | hit − ask [95% CI] |
|---|---|---|---|---|---|---|
| over|nba (YES floors) | 141 / 11 | .858 | .829 | .816 | **+4.3pp [−0.9, +11.4]** | −1.3pp [−8.4, +3.8] |
| under|nba | 188 / 10 | .827 | .833 | .835 | −0.8pp [−7.9, +7.1] | +0.2pp |
| under|nhl | 206 / 17 | .815 | .826 | .835 | −2.0pp [−9.3, +5.8] | +0.9pp |
- For NBA YES legs the blend sits at or above the ask on 140 of 141 legs (c = 1.13 on logit(ask), plus model weight). Those legs hit below the ask. The blend is the one cell that adds optimism, and it's the cell where the ask is already too high. The CI includes 0, so treat it as a lean, not proven.
- For NHL and NBA NO legs the blend lands about 1pp under the ask. In practice it is "ask minus a bit", so it's harmless but adds nothing, and the model term doesn't help.

## Money at stake
It's small today. The Dec 8 growth tickets have 0 NBA legs (NBA drops) and 0-6 NHL NO legs, where the blend is conservative. The risk is the next NBA-heavy slate. SORT=safe ranks by blend_p, so it would favor NBA YES floors where blend > ask, and those are the legs that hit under the ask. At the Dec 3 shape (10-20 NBA YES legs per ticket) a +4pp per-leg overstatement adds up to roughly 1.04^15 ≈ 1.8x on the claimed joint.

## Reproduction
Join accept_fill and missed_legs_final_regrade rows (graded_complete) on order_id. A leg hits if (ticker, side) is not in missed_legs_final; skip voided legs. key = ('over' if side == yes else 'under') + '|' + sport; blend = sigmoid(a + b·logit(model_p) + c·logit(ask)) with params from cal_blend_v1.json['blend'][key]. Bootstrap by game.

## Concrete tests
1. Codex Manager: refit the blend on Kalshi rows, meaning forward-tracker graded legs with m = the Kalshi side ask (or the mid), trained ≤ Dec 5 and tested Dec 6-8, clustered by game. Promote it only if it beats the ask itself on log loss, not just raw model_p. Until then, build5 BLEND=1 should either refuse when `live` is false or use blend_p = min(blend, ask) for YES legs.
2. Codex Manager: commit cal_blend_v1.json with its fit timestamp whenever a live builder reads it, and log the params hash on every fill row.
3. Bet Placer: stop describing CBB legs as "blend-ranked". Log blend_source counts per ticket.
