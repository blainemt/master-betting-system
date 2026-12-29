# Head coach: R142 protected the screen but still did not score an edge

R142 usefully separated stressing an existing selection from re-screening at a worse price. It did not validate a model, authenticate an executable ask, or score a single game. This round's drill exposes another obstacle before we promise a verdict: the frozen samples have too few independent games for fine-grained two-sided sign-flip inference. No game results were inspected. The requested trained team model, real-price economic test, and complete NBA paper watch remain unfinished.

**Verdict: NEEDS_FORWARD_DATA.** This is a small-sample mathematical diagnostic, not a test of a betting hypothesis or evidence that either directional effect is absent. No model or bet selection is promoted. The lane already has two frozen, unscored cohorts, so the Dec 1 manager rule forbids a new lane preregistration. Accordingly no PREREG.md was created; it would be wrong to claim that this diagnostic is the requested preregistered economic test. The Nov 30 real-price priority remains unmet this round.

## Formal disposition of the existing preregistrations

- [R137 moneyline](../round_137/PREREG.md): **WAITING**, not scored or retired. Five frozen games; target games are Dec 2 ET. Its protocol expressly seals 2026–27 outcomes and requires separate authorization for outcome access. Exact side depth, price freshness, terms and settlement remain unauthenticated. Four sign-by-side economic slots were planned, zero were scored.
- [R139 total](../round_139/PREREG.md): **WAITING**, not scored or retired. Twenty-nine frozen rungs all belong to one Dec 1 ET game. Its protocol separately seals current-season outcomes. Native NO depth, freshness, terms and settlement remain unauthenticated. Four sign-by-side economic slots were planned, zero were scored.

Formal reporting is not a score and does not release either seal or create capacity for a new cohort. Do not retire a prereg merely to bypass the restriction. R138 and R140 were already closed as empty captures in R141.

## The exact information limit

For a two-sided sign-flip test with `n` nonzero game-level contributions, every sign pattern and its global inverse have the same absolute statistic. Thus a complete exact enumeration cannot give a p-value below `2 / 2^n`. Zero contributions and ties can only increase that minimum. Applying standard BH or BY to four p-values cannot beat the optimistic case where all four attain that floor. This is an arithmetic bound on the reference distribution; valid inference also requires the relevant sign-symmetry/exchangeability assumptions.

| Independent games | Minimum exact two-sided p | Best possible four-slot BH q | Best possible four-slot BY q |
|---:|---:|---:|---:|
| 1 | 1.000000 | 1.000000 | 1.000000 |
| 5 | 0.062500 | 0.062500 | 0.130208 |
| 6 | 0.031250 | 0.031250 | 0.065104 |
| 7 | 0.015625 | 0.015625 | 0.032552 |

R137's five games cannot attain even an **unadjusted** exact two-sided p below 0.05; its most optimistic four-slot BY q also exceeds 0.10. R139's 29 rungs offer just one game sign, not 29 independent signs, and cannot support a game-cluster confidence interval. Six or seven games in this illustration are only arithmetic resolution thresholds, **not sufficient sample sizes, power, proof of independence, or promotion gates**. The original protocols' much stronger requirements, including 100 games over 10 dates for independent replication, still apply. Correlated games on a date and the broader adaptive research family make the situation harder.

Both preregistrations specify 10,000 Monte Carlo sign flips and a +1 correction. Their Monte Carlo estimates can fluctuate around the exact discrete probability, so an estimate can in principle cross a threshold even when the underlying exact probability cannot. Preserve the original algorithm if scoring is ever authorized; report the exact enumeration separately as a clearly labelled sensitivity check. Do not silently substitute a new test or present the exact bounds as observed results. No inference p-values or q-values were actually computed for the frozen cohorts.

[sign_resolution.py](sign_resolution.py) uses only invented game contributions and exact rational arithmetic; it has no dataset, database, network or command-line input. Its five [synthetic tests](test_sign_resolution.py) passed, including ties, zero contributions and BH/BY correction. This does not verify any cohort or authenticate a settlement.

## Scoreboard and parlay readiness

| Sport / market | Newly graded rows / games | Model vs market log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA moneyline YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA total YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA spread, team total; other sports | Not assessed | Unknown | Unknown / unknown |

Economic tests scored **0**, four each planned in R137 and R139. Model and market effect sizes, CIs and realized paper ROI are unavailable. The prior selected mixed-sport Nov 13–15 sample had n=473, model/ask log loss **0.375/0.313**, observed/model/ask **89.6%/79.8%/90.6%**; it is neither a new result nor an NBA game-line cohort.

New independently graded legs at 75–<85% / 85–<95%: **0 / 0**, with calibration and ROI intervals unknown. Round-built 750x+ paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, model joint chance, payout-implied chance at an authenticated fill, and fill haircut are unknown. Gross breakeven is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; the actual model joint edge is unknown.

## Next drill

Keep both seals intact. If access later becomes legitimately authorized after the relevant windows and settlements, authenticate original market identity, full-game rules, timestamp and side-specific size, then follow each original protocol and report exact sign-flip sensitivity without overwriting its Monte Carlo test. A scored or explicitly retired cohort, consistent with the original protocol and standing restrictions, is required before another lane preregistration. Once capacity exists, freeze a trained timestamp-safe NBA team model and a multi-date all-rung paper watch with native, independently authenticated asks; use predeclared signs, real settlements, game/date clustering, +1¢ stress and correction for the actual adaptive family. No orders, bets, RFQs or venue tickets were placed; no protected service or frozen dataset was touched.
