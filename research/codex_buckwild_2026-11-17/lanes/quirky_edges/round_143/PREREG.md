# Round 143 protocol — synthetic gate and formal closeout, no new market cohort

Freeze before running checks. This is a software-validation protocol, not an economic preregistration or a new frozen forward cohort. The original R141 protocol remains immutable. Its single snapshot can cover at most one date; its inferential gate requires 30 games and 10 dates, and its economic gate requires 150 games and 20 dates. Its full selector was never implemented and it specified rejection of stale quotes without a quantitative, prospectively frozen freshness criterion. Formally retire its one-shot inferential and economic study now on these design facts, not on any outcome, while preserving all original records and the Dec 4 2026 noon PT embargo and all terms/finality rules. No extension or replacement threshold is authorized. Its descriptive disposition after embargo is separate from a promotion or any claim of a representative sample. This retirement must not be used to peek into any sealed data.

R136 v1 remains open and its Jan 5 noon PT embargo remains. R136 v2 and R137 v3/R140 were previously retired. This cycle opens zero new economic preregs, and formally reports two prior cohorts, of which one is retired. Protect H_SPREAD, PREREG_R18F_NFL_QBREC, r191/r202/r209/r213/r217, r223, r101/r119 and all other sealed data; do not read their outcomes.

## Candidate mechanisms, not enrolled tests

Five local ORIGINAL ideas, novelty beyond the lane unverified, all bidirectional and none tested or preregistered for economics:
1. Arena PA microphone interference with referee communication may increase or decrease marginal foul calls relative to native game-total asks; PA disruptions and assignments need pregame provenance.
2. A team playing a road game after a prior same-venue neutral tournament game may gain familiarity or become fatigued relative to native win asks; venue chronology must be frozen pregame.
3. A public venue shot-clock replacement before a game could shift recorded turnover frequency in either direction; reliable installation timestamp and settlement mapping are required.
4. Announced team bus arrival at an unusual arena entrance could affect warm-up access in either direction; exact team arrival and team schedule must predate the market capture.
5. A captured player-assist ladder with a sudden symmetric bid-depth reduction at multiple rungs might signal inventory withdrawal or routine market maintenance; side-specific repeat observations and actual asks are essential.

These are hypotheses only. A later authorized economic test must prospectively fix feature observability, both directions, 2021–25 discovery, 2025–26 recent validation, untouched 2026–27 prospective final check, one side per game, real timestamped Kalshi asks/depth, settlement terms, game/date clustering, multiplicity (BH/BY and actual family and cumulative counts), fees `0.07*p*(1-p)` and +1 cent stress. None is a finding or model input.

## Offline exercise

Implement a tiny pure function, with no network, filesystem outcome reads or actual R141 prices, to assess a *synthetic* R141-like record against objective proof gates: explicit frozen numeric quote-age threshold and side-specific evidence; selector implementation frozen before capture; embargo elapsed; terminal market and authenticated void/settlement terms. A post-capture threshold or timestamp for generic market updates alone cannot cure the eligibility problem. The function never computes economics and must report all applicable blockers rather than silently assuming eligibility. No claim is made that a hypothetical newly specified threshold would apply to R141.

Run predetermined synthetic cases: all evidence true after embargo; missing numerical age rule; generic update only; selector absent or committed after capture; before embargo; incomplete terminal/terms; all blockers together. Check the exact noon PT boundary with aware UTC timestamps (Dec 4 20:00 UTC), independent of machine timezone. Test harness has fixed in-memory synthetic data and no user-supplied outcome inputs. Failure is a software defect, not evidence about any market. Local test count is zero economic tests; inherited lane lower bound at least 313, global unknown. No BH/BY, calibration, interval or ROI exists for these checks.

Do not alter protected processes, frozen materials, other lanes, databases or shared files. No orders, RFQs, bets, tickets, or pushes. Commit only files in round_143 using `git commit --only` after checking cached paths.
