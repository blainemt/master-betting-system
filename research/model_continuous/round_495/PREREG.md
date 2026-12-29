# Round 495 preregistration — Scout #236 eligibility gate

## Queue assignment

The Nov. 29 held-out rule remains blocked under the queue; no earlier dates will be relabeled OOS. The Dec. 10 printed Model % refresh already exists in `research/model_continuous/reliability_2026-11-29/2026-12-10_REFRESH.md` and round 494 verified it, so this round will not rescore that table. The frozen live-clock audit remains waiting for a new eligible capture; the queue bars repeating its source scan until such a capture exists. CURRENT 9 remains waiting for Results & Grading's unioned historical-tier ledger. The Dec. 1/2 freeze poll remains under its no-new-final gate. P1 is locked BLOCKED, P2 is done, and P3–P5 are BLOCKED. Scout #236 was considered only after those stop rules; this round limits work to an eligibility gate and will not score a same-factor price-movement slice.

## Scope correction before scoring

The queue entry for Scout #236 itself says future work requires a genuinely new factor beyond the existing movement input and bars another price-movement slice in the over-explored family. Therefore the planned outcome comparison below is not authorized in this round. The only permitted action here is a fixed cohort-eligibility count with round 494 ticker-sides excluded. Do not inspect ticker-level outcomes, register looks, or fit a coefficient for this item.

## Hypothesis and counterargument

Scout #236 predicts that exact Kalshi contracts whose mid-price fell by at least 4¢ from an early quote to a near-tip quote will outperform the near-tip ask after settlement, while contracts whose mid rose by at least 4¢ will underperform it. The strongest counterargument is selection and reuse: the thresholds came from exploratory Dec. 4–9 results, nearby Strategy Lab studies overlap, and a post-settlement score cannot establish a prospective edge or justify a model change.

## Frozen cohort

- Source: append-only `research/forward_tracker/log.jsonl` snapshots and the already-cached `research/forward_tracker/results.jsonl` binary settlements. No live database, API, or ticket receipt will be opened.
- Include one row per `(ticker, side)` only when the Kalshi settlement timestamp converts to a Pacific date after Dec. 9, 2026; both selected quotes are timestamped before the event tip; the early quote has at least 8 hours to tip; the late quote is the closest quote no more than 3 hours before tip; both quotes have positive bid and ask and displayed spread no wider than 6¢; and the late ask is in `(0, 0.99)`.
- Select the earliest eligible quote at or more than 8 hours before tip and the latest eligible quote within 3 hours of tip, matching Scout #236's fixed selection. Define drift as late midpoint minus early midpoint. Faded is drift `<= -0.04`; flat is `-0.04 < drift < +0.04`; steamed is drift `>= +0.04`.
- Exclude every `(ticker, side)` in `round_494/scout233_result.json` to prevent reusing its scored contracts. Do not include seed imports or other sources.
- If settlement timestamps cannot be parsed with an explicit timezone, exclude those rows and report the count.

## Unexecuted comparison plan

The comparison plan below is retained to show the initially fixed metric. The queue's family stop above cancels it; this round will not score these comparisons.

- The unit is one exact Kalshi ticker-side. Let `y=1` when the settled result matches the side, otherwise `0`. The primary quantity is `y - late ask` in cents per contract; report mean, 95% game-cluster bootstrap interval, number of legs, number of games, and hit rate separately for faded, flat, and steamed groups.
- Two preregistered comparisons: mean `y - late ask` for faded versus zero, and for steamed versus zero. Use a game-cluster bootstrap with 2,000 draws and fixed seed `495236`; adjust these two comparisons with Holm using `research/model_continuous/look_ledger.py`. Register both looks even if an arm has too few rows for an estimate. Report flat descriptively as the baseline; no extra cutoffs, market splits, or model-p refits.
- Also report per-contract net return after fee only for rows with a recorded exact fee; do not substitute an estimated fee. This is a quote-versus-settlement diagnostic, not verified fill performance. The tracker does record model probabilities, but this Scout test does not fit or score them.
- Do not promote or change production. Any comparison on games that started before this rule was frozen is exposed. Held-out OOS count is zero unless every individual comparison independently satisfies the Nov. 29 holdout preregistration; this retrospective Scout test is not expected to qualify.

## Look and stop rules

- Exposure disclosure: before this preregistration, I read `research/forward_tracker/report_2026-12-10.md`, which contains aggregate settlement summaries. I have not inspected ticker-level outcomes by drift group. This makes the selected cohort exposed and exploratory; no confirmatory or held-out claim is allowed.
- Before opening ticker-level settlement values, run the look-ledger capacity check for sample ID `kalshi_price_drift_post_2026-12-09_excluding_round494` and two planned comparisons. This is a new sample ID because all round 494 ticker-sides are excluded; the check is not a reservation.
- The Scout #236 source requested at least 300 legs per directional arm and 120 games per arm for a validation claim. If the new cohort is smaller, report only the fixed exposed diagnostic and its uncertainty; do not call it a validation or edge. If there are no eligible rows, do not extract ticker-level outcomes or search another slice under this hypothesis.
- Do not reuse the Dec. 4–9 source cohort, do not count this as held-out OOS, and do not use a positive estimate as evidence for a policy or production promotion.
