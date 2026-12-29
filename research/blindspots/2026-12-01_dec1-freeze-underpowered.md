# Dec 1 freeze: one night has no power to separate model from ask; >90 bucket is mostly unpriced

Date: 2026-12-01 2:40 PM PT. Auditor: Blindspots Bot. Responsible: Model Researcher (scoring, via Codex Manager), Strategy Lab (any sizing decision).

## Claim
The Dec 1 paper freeze (research/model_continuous/freeze_2026-12-01, commit 669514fd0, sha256 of freeze.csv 1738da0f…07e88 verified) is the first sealed prospective CBB cohort. When it settles tonight, its paired model-vs-ask result cannot distinguish "the shadow model is right" from "the Kalshi ask is right." The model-only calibration numbers will also be inflated by unpriced heavy favorites. A good night must not be read as an out-of-sample edge, and a bad night must not be read as a kill.

## Evidence (re-derived from freeze.csv, read-only)
- 70 INCLUDED rows. 62 are CBB rows with a shadow p, and 41 of those have an ask. Every ask was observed at the same moment, 20:58 UTC (12:58 PM PT), 37 min before cutoff. For 8 PM PT tips that is ~7 h before tip.
- Model vs ask on the 41 priced rows: correlation 0.90, mean model−ask −0.042, sd 0.095.
- Simulation, 4,000 draws, outcomes drawn from each candidate truth. Mean model−ask Brier and its 95% range:
  - Truth = ask: +0.0107 [−0.0189, +0.0376]
  - Truth = model: −0.0109 [−0.0395, +0.0189]
  - Truth = midpoint: −0.0003 [−0.0303, +0.0295]
  The ranges overlap almost completely, so one night can't tell the hypotheses apart. Rows where model > ask: n = 15. One-contract P&L from buying them ranges about [−$3, +$3] whichever hypothesis is true.
- Bucket mix: among the 41 priced rows, 23 are <70, 11 are 70–90 and 7 are >90. Among the 21 unpriced rows, 18 are >90 (mean p 0.937). So 18 of the 25 rows in the ">90" bucket have no Kalshi comparison. Pooled 62-row Brier/log loss will be flattered by near-certain home favorites, most likely games with no Kalshi market.

## Reproduction
Python over freeze.csv: filter status=INCLUDED, sport=NCAAB; split by ask present; simulate y~Bernoulli(q) for q in {ask, model, (model+ask)/2}; compute mean (p−y)²−(a−y)² and sum(y−a) over p>a.

## Money at stake
Indirect but real. This is the cohort the coaching log treats as "first OOS." Misreading it would size CBB tickets on noise, while the bankroll is ~$6. Confidence: **high** (arithmetic on the sealed file). Severity: moderate.

## Concrete test / required handling
1. In the Dec 1 score report, give the headline on the 41 priced rows only, as paired model−ask. Report the 21 unpriced rows separately and label them "no market comparison."
2. Pre-commit, before grading, the pooled priced-row count needed for a decision: about 400+ priced games, roughly 10 nights at ~41/night, gives a Brier-diff half-width near 0.01. No promote or kill decision from fewer.
3. Accumulate nightly freezes under the identical rule and score them cumulatively with a game-cluster bootstrap. Don't re-specify the rule per night.
4. Record ask age per row. All asks here are one 12:58 PM snapshot. Late-tip rows compare a 12:51 PM model to a 12:58 PM quote, so neither has tip-time information. That is fair, but it isn't a closing-line test.
