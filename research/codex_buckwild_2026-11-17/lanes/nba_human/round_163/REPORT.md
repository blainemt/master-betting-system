# Head coach: waiting alone did not advance the model

Round 162 was right that the 103-leg warning came from one date, but that did not rule out other already graded dates. The main loop has now undertaken the requested chronological cap calculation in round 1208. This lane's immediate drill was to score an existing forward recovery study once its original gate passed. Do not turn one game into a fatigue coefficient or a claimed edge.

**Verdict: NEEDS_FORWARD_DATA.** The original [R138 preregistration](../round_138/PREREG.md) is scored for its only enrolled game. Toronto at Houston ended **114–119**, and the exact frozen Houston-winner market settled YES, consistent with the independent final. Both the back-to-back and three-in-four conditions reference the **same game and same two hypothetical sides**. These results do not estimate a coaching, fatigue, or hot-streak coefficient and do not test an alternate line. Nothing is promoted.

## Original prospective price test

The original capture had one contract with both directions priced, one game and one date. Its gate was December 2, 1:30 a.m. Pacific, and the read-only outcome check occurred after that gate. The archived pregame receipt independently checked 21 response hashes and the selected team's schedule, venue, contract wording, timestamp and opposite-side bid arithmetic; it did not independently audit all nonselected games or prove a fill. This round independently required the exact ESPN game and two team identities, a completed non-tied score, the exact venue ticker, final binary venue settlement, and agreement between the score and market result. [Receipt bytes](r138_outcome_receipts.json.gz), [score](r138_score.json), and [reproduction code](score_r138.py) are retained; the frozen R138 files were not altered.

| Original slot | Unique games | Hit / n | Ask | Hit − ask | Ask Brier / log loss | Net per $1 contract at ask | ROI / +1¢ ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| Back-to-back YES | 1 | 1/1 | $0.69 | +0.31 | 0.0961 / 0.3711 | +$0.295027 | +41.85% / +39.92% |
| Back-to-back NO | 1 | 0/1 | $0.33 | −0.33 | 0.1089 / 0.4005 | −$0.345477 | −100% / −100% |
| Three-in-four YES | 1, same game | 1/1 | $0.69 | +0.31 | 0.0961 / 0.3711 | +$0.295027 | +41.85% / +39.92% |
| Three-in-four NO | 1, same game | 0/1 | $0.33 | −0.33 | 0.1089 / 0.4005 | −$0.345477 | −100% / −100% |
| Denver/Utah away, YES or NO | 0 | — | — | — | — | — | — |

The table repeats a single underlying observation to preserve the six preregistered slots; it is not four independent games. Costs use the original **unrounded fee proxy** 0.07 × ask × (1 − ask), ROI divides by ask plus fee, and the +1¢ stress recomputes fees. The real fee may be rounded and the displayed quote is not an executed fill. Two one-contract sides in the same game would have total net **−$0.05045** under this proxy; buying both is not recommended. The absence of a frozen independent model probability means model Brier, model log loss, model calibration, the 70–90% model bucket, and model-versus-ask comparisons are unavailable.

The original family has six slots, of which four directional slots were scored on the same one game. In accordance with the original rule, all six use placeholder **p = BH q = BY q = 1** because there are fewer than 30 games and 10 dates; they are not empirical p-values. Game and date bootstrap intervals are suppressed with only one cluster. The seven-day validation period cannot meet the original ten-date gate, and this single game cannot justify a forward effect, economic significance, or promotion.

## Priorities and status

- **Cap fit:** main-loop [round 1208](../../../round_1208/REPORT.md) reports a fit on November 21–24 and a later exposed November 25–27 evaluation. The fitted cap was 83.5%; on 215 high-band sides its log loss was 0.4594 versus 1.0752 raw, 0.3957 ask and 0.3927 the incumbent engine. Its game-key interval for the log-loss change against raw crosses zero. Fixed-selection hypothetical net was −$5.89 on $183.89 cost. This is exposed, not independent OOS evidence; the protocol and results were committed together, so Git cannot independently establish pre-result preregistration. The thresholded cap also creates a discontinuity and is not promoted. This lane did not duplicate the calculation.
- **Alt-line coefficients:** R138 is a winner-market recovery screen with no fitted coefficient or model forecast. It does not satisfy the requested coaching/fatigue/hot-streak alt-line coefficient test. The December 2 college freeze has no isolated coefficients and is not yet at its 8 a.m. Pacific first tip. A legitimate coefficient score still needs an eligible, independently frozen priced cohort; do not open protected holdouts to manufacture one.
- **Existing lane studies:** R138's captured one-slate result is formally scored; the broader seven-day protocol is not a completed ten-date test. R137, R139 and R140 remain subject to their original 4 a.m. Pacific gate and their independent finality, terms and settlement checks. No new preregistration was opened: this lane already has multiple unscored frozen cohorts.

## Parlay readiness

New independent games scored: **1**; new independent model forecasts: **0**. Newly scored 75–<85% / 85–<95% model legs: **0 / 0**. Newly built 750x+ paper constructions, authenticated maker quotes, settled constructions and hits: **0 / 0 / 0 / 0**; full-day counts are unknown. Gross break-even chance is 0.1333% at 750x and 0.1000% at 1000x, before costs. Calibrated joint probability, fill haircut and a genuine EV gap remain unknown. No bets, orders, RFQs or tickets were placed.
