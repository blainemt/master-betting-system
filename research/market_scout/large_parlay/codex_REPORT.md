# Large-parlay pricing — preregistered score

**LP1 UNTESTABLE-n.** The observed sample is historical and highly clustered; it does not establish an out-of-sample betting edge. LP6 verdicts are shown for every cell below.

The analysis includes 94 RFQ rounds, split chronologically 47 / 47, from 2026-11-29: 65, 2026-11-30: 8, 2026-12-01: 21 PT. Every RFQ ID contributes its highest eligible quote once. Counts after the slash are the sum of known recorded quote counts; `+? N rounds` means the count is absent for N rounds, so the printed quote total is a lower bound. Confidence: high requires ≥50 rounds, a 95% CI excluding the relevant null, and consistent direction in both halves; moderate ≥25, low 15–24, insufficient <15 or <2 calendar days. A descriptive median alone does not get high confidence.

**Data integrity.** Of 94 scored rounds, 68 had a complete ask set verifying `posted_mult = 1/product(asks)` within the displayed multiplier's rounding precision; 26 lacked at least one leg ask and the logged multiplier is unverified. Mismatched complete ask sets are excluded, with any exclusions listed in JSON. The ask is the selected-side ask, including NO legs. Quotes were joined on RFQ ID, and measured ages or elapsed times over 15 minutes were excluded. Legacy summaries without an RFQ timestamp or explicit age are excluded from the primary quote analysis because the 15-minute join cannot be verified. A quote timestamp up to 0.5 seconds before a whole-second RFQ timestamp is treated as a timestamp-rounding tie and its derived age is clipped to zero. One quote summary can stand for multiple quotes, and maker identity is unavailable. This is an observational, convenience sample of earlier rounds, not a prospective test after the preregistration.

PCT = quoted multiplier / posted multiplier. PCT below 1 means the quote pays less than the ask-product payout, before fee. Ask products include leg vig and are not true joint probabilities. Cells below show 10,000 round-bootstrap resamples, seed 20261201; halves are global chronological halves, not separate optimised cuts. All intervals and counts, including observations, are in results.json.

## LP1 — leg count

| Cell | Rounds / quotes | Days | Median | 95% CI | First / second half median (rounds, known quotes) | Confidence |
|---|---:|---:|---:|---:|---|---|
| ≤10 | 13 / 126 | 2 | 1.000 | [0.737, 1.005] | — / 1.000 (0r,0q / 13r,126q) | insufficient |
| 11–25 | 50 / 302 (+? 3 rounds) | 3 | 0.244 | [0.227, 0.308] | 0.227 / 0.433 (28r,158q+?2 / 22r,144q+?1) | moderate |
| 26–39 | 4 / 12 (+? 2 rounds) | 1 | 0.242 | [0.201, 0.327] | 0.265 / 0.220 (3r,12q+?1 / 1r,0q+?1) | insufficient |
| 40+ | 27 / 105 (+? 6 rounds) | 2 | 0.174 | [0.145, 0.413] | 0.141 / 0.580 (16r,68q / 11r,37q+?6) | moderate |

Spearman ρ = -0.576, 95% CI [-0.722, -0.397], halves -0.515 / -0.454. The median difference ≤10 minus 40+ was 0.826 [0.351, 0.845]; halves — / 0.420; insufficient. Preregistered verdict: **UNTESTABLE-n**. The direction and magnitude do not imply that every intermediate bucket is ordered.

## LP2 — distinct games

| Leg bucket | Rounds / quotes | Days | Spearman ρ | 95% CI | First / second half ρ | Confidence | Verdict |
|---|---:|---:|---:|---:|---:|---|---|
| ≤10 | 13 / 126 | 2 | -0.803 | [-0.911, -0.475] | — / -0.803 | insufficient | no detectable effect, low power |
| 11–25 | 50 / 302 (+? 3 rounds) | 3 | 0.244 | [-0.088, 0.561] | 0.027 / -0.038 | moderate | no detectable effect, low power |
| 26–39 | 4 / 12 (+? 2 rounds) | 1 | — | — | — / — | insufficient | no detectable effect, low power |
| 40+ | 27 / 105 (+? 6 rounds) | 2 | -0.155 | [-0.566, 0.267] | -0.028 / 0.000 | moderate | no detectable effect, low power |
| pooled_partial | 94 / 545 (+? 11 rounds) | 3 | -0.087 | [-0.328, 0.170] | 0.136 / -0.505 | moderate | descriptive partial rank |

Pooled partial rank correlation controls leg count by residualizing ranked games and PCT on ranked leg count; bootstrap reranks within each resampled round set. Games use `(sport, ticker second segment)`. A significant association is not a causal effect; ticket composition and sessions differ.

## LP3 — same-game stacking

SG≥2 appears in 94.7% of 94 rounds with identifiable games. SG = legs / distinct games. SG between 1.2 and 2 is outside both comparison cells.

| Cell | Rounds / quotes | Days | Median | 95% CI | First / second half median (rounds, known quotes) | Confidence |
|---|---:|---:|---:|---:|---|---|
| ≤10 SG≥2 | 10 / 84 | 2 | 0.766 | [0.702, 1.003] | — / 0.766 (0r,0q / 10r,84q) | insufficient |
| ≤10 SG≤1.2 | 3 / 42 | 1 | 1.008 | [1.000, 1.015] | — / 1.008 (0r,0q / 3r,42q) | insufficient |
| 11–25 SG≥2 | 48 / 287 (+? 3 rounds) | 3 | 0.242 | [0.222, 0.303] | 0.227 / 0.367 (28r,158q+?2 / 20r,129q+?1) | moderate |
| 11–25 SG≤1.2 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 26–39 SG≥2 | 4 / 12 (+? 2 rounds) | 1 | 0.242 | [0.201, 0.327] | 0.265 / 0.220 (3r,12q+?1 / 1r,0q+?1) | insufficient |
| 26–39 SG≤1.2 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 40+ SG≥2 | 27 / 105 (+? 6 rounds) | 2 | 0.174 | [0.145, 0.413] | 0.141 / 0.580 (16r,68q / 11r,37q+?6) | moderate |
| 40+ SG≤1.2 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |

| Leg bucket | Comparison | Difference, 95% CI; first / second half; confidence | Verdict |
|---|---|---|---|
| ≤10 | SG≥2 minus SG≤1.2 | -0.243 [-0.298, 0.000]; halves — / -0.243; insufficient | no detectable effect, low power |
| 11–25 | SG≥2 minus SG≤1.2 | — —; halves — / —; insufficient | no detectable effect, low power |
| 26–39 | SG≥2 minus SG≤1.2 | — —; halves — / —; insufficient | no detectable effect, low power |
| 40+ | SG≥2 minus SG≤1.2 | — —; halves — / —; insufficient | no detectable effect, low power |

## LP4 — geometric mean leg-ask band

Leg count and price band co-move, so these matched coarse buckets do not remove all confounding. Band derives from the logged posted multiplier.

| Cell | Rounds / quotes | Days | Median | 95% CI | First / second half median (rounds, known quotes) | Confidence |
|---|---:|---:|---:|---:|---|---|
| ≤10 <0.50 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| ≤10 0.50–0.80 | 6 / 48 | 1 | 0.731 | [0.570, 0.766] | — / 0.731 (0r,0q / 6r,48q) | insufficient |
| ≤10 0.80–0.90 | 1 / 12 | 1 | 1.011 | — | — / 1.011 (0r,0q / 1r,12q) | insufficient |
| ≤10 ≥0.90 | 6 / 66 | 2 | 1.003 | [1.000, 1.012] | — / 1.003 (0r,0q / 6r,66q) | insufficient |
| ≤10 combined <0.80 | 6 / 48 | 1 | 0.731 | [0.570, 0.766] | — / 0.731 (0r,0q / 6r,48q) | insufficient |
| 11–25 <0.50 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 11–25 0.50–0.80 | 47 / 274 (+? 3 rounds) | 2 | 0.241 | [0.217, 0.303] | 0.227 / 0.365 (28r,158q+?2 / 19r,116q+?1) | moderate |
| 11–25 0.80–0.90 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 11–25 ≥0.90 | 3 / 28 | 1 | 1.013 | [1.007, 1.026] | — / 1.013 (0r,0q / 3r,28q) | insufficient |
| 11–25 combined <0.80 | 47 / 274 (+? 3 rounds) | 2 | 0.241 | [0.217, 0.303] | 0.227 / 0.365 (28r,158q+?2 / 19r,116q+?1) | moderate |
| 26–39 <0.50 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 26–39 0.50–0.80 | 4 / 12 (+? 2 rounds) | 1 | 0.242 | [0.201, 0.327] | 0.265 / 0.220 (3r,12q+?1 / 1r,0q+?1) | insufficient |
| 26–39 0.80–0.90 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 26–39 ≥0.90 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 26–39 combined <0.80 | 4 / 12 (+? 2 rounds) | 1 | 0.242 | [0.201, 0.327] | 0.265 / 0.220 (3r,12q+?1 / 1r,0q+?1) | insufficient |
| 40+ <0.50 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 40+ 0.50–0.80 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| 40+ 0.80–0.90 | 21 / 87 (+? 4 rounds) | 2 | 0.174 | [0.137, 0.413] | 0.136 / 0.580 (12r,50q / 9r,37q+?4) | low |
| 40+ ≥0.90 | 6 / 18 (+? 2 rounds) | 1 | 0.178 | [0.141, 0.588] | 0.163 / 0.588 (4r,18q / 2r,0q+?2) | insufficient |
| 40+ combined <0.80 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |

| Leg bucket | Comparison | Difference, 95% CI; first / second half; confidence | Verdict |
|---|---|---|---|
| ≤10 | ≥0.90 minus <0.80 | 0.272 [0.237, 0.433]; halves — / 0.272; insufficient | UNTESTABLE-n |
| 11–25 | ≥0.90 minus <0.80 | 0.772 [0.708, 0.799]; halves — / 0.648; insufficient | UNTESTABLE-n |
| 26–39 | ≥0.90 minus <0.80 | — —; halves — / —; insufficient | UNTESTABLE-n |
| 40+ | ≥0.90 minus <0.80 | — —; halves — / —; insufficient | UNTESTABLE-n |

## LP5 — RFQ hour and best-quote age

Pooled median PCT = 0.289, 94 / 545 (+? 11 rounds) rounds / known quotes. Hour uses confirmed RFQ timestamps in PT; 0 rounds / 0 known quotes have no RFQ time. Age is the chosen best quote’s logged or timestamp-derived age; 0 rounds / 0 known quotes have no age. Boundaries are left-inclusive and right-exclusive.

| Cell | Rounds / quotes | Days | Median | 95% CI | First / second half median (rounds, known quotes) | Confidence |
|---|---:|---:|---:|---:|---|---|
| hours 00–06 | 0 / 0 | 0 | — | — | — / — (0r,0q / 0r,0q) | insufficient |
| hours 06–12 | 1 / 5 | 1 | 0.162 | — | 0.162 / — (1r,5q / 0r,0q) | insufficient |
| hours 12–18 | 92 / 540 (+? 10 rounds) | 3 | 0.289 | [0.229, 0.365] | 0.201 / 0.679 (46r,233q+?3 / 46r,307q+?7) | moderate |
| hours 18–24 | 1 / 0 (+? 1 rounds) | 1 | 0.398 | — | — / 0.398 (0r,0q / 1r,0q+?1) | insufficient |
| age <20 s | 52 / 312 | 2 | 0.239 | [0.205, 0.331] | 0.165 / 0.644 (29r,154q / 23r,158q) | moderate |
| age 20–60 s | 20 / 143 (+? 5 rounds) | 3 | 0.935 | [0.687, 1.008] | — / 0.935 (0r,0q / 20r,143q+?5) | low |
| age ≥60 s | 22 / 90 (+? 6 rounds) | 1 | 0.216 | [0.192, 0.261] | 0.208 / 0.411 (18r,84q+?3 / 4r,6q+?3) | insufficient |

Predeclared test: a median at least 0.05 above the pooled median, its CI entirely above that median, ≥15 rounds and ≥2 days.

hours: 00–06: no time-of-day effect detectable; 06–12: no time-of-day effect detectable; 12–18: no time-of-day effect detectable; 18–24: no time-of-day effect detectable.
age: <20 s: no time-of-day effect detectable; 20–60 s: PASS; ≥60 s: no time-of-day effect detectable.

The chronological halves and counts are shown above; effects missing one half are not replicated across both halves. Age, session and ticket mix are confounded. Maker analysis: **UNTESTABLE**; `rfq_creator_id` identifies the requester, not the maker. Arrival-order proxy from timestamped individual quote objects: 55 rounds / 311 individual quotes; first-quote median PCT 0.164, last 0.029. This is a descriptive proxy, not maker attribution.

## LP6 — after-fee hurdle

The side-correct fee formula matches 294 of 296 raw fill records; the two exceptions are zero-fee maker fills, and the pricing exercise uses the preregistered taker formula. At each observed quote, `p = 1/quoted_mult`, the exact fee is `ceil_centicent(Cp + 0.07Cp(1-p)) − Cp`. Contracts are rounded down to 0.01 and maximized subject to the stated all-in budget. `p_req = (Cp + fee)/C`; net PCT = PCT × p/p_req. The $5 column is the sensitivity. A tradeable gap requires net PCT ≥1, lower CI ≥1, ≥20 rounds across ≥2 days and no dominant tag; as a conservative explicit operational rule, the largest known tag must represent under half of rounds, with at least two tags. This is still only against ask product, not true probability.

| Exact hypothetical quote | Stake | Contracts | Fee | p_req | p_req / maker price |
|---|---:|---:|---:|---:|---:|
| 750× | $1 | 700.99 | $0.065347 | 0.00142655 | 1.06992 |
| 750× | $5 | 3504.97 | $0.326707 | 0.00142655 | 1.06991 |
| 1000× | $1 | 934.64 | $0.065360 | 0.00106993 | 1.06993 |
| 1000× | $5 | 4673.20 | $0.326800 | 0.00106993 | 1.06993 |

These four rows are exact target-price arithmetic, not observations: 0 rounds / 0 quotes. Observed quotes at or above each target follow. Median hurdles are calculated separately, so dividing the shown medians need not reproduce another median.

| Observed quoted multiplier | Rounds / quotes | Days | Stake | Median p_req | Median p_req / p | Median p_req / ask product | Median net PCT [CI] | First / second half net PCT | Confidence |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| ≥750× | 2 / 12 | 1 | $1 | 0.0010699 | 1.070 | 1.450 | 0.744 [0.543, 0.946] | — / 0.744 | insufficient |
| ≥750× | 2 / 12 | 1 | $5 | 0.0010699 | 1.070 | 1.450 | 0.744 [0.543, 0.946] | — / 0.744 | insufficient |
| ≥1000× | 1 / 7 | 1 | $1 | 0.0007490 | 1.070 | 1.843 | 0.543 — | — / 0.543 | insufficient |
| ≥1000× | 1 / 7 | 1 | $5 | 0.0007490 | 1.070 | 1.843 | 0.543 — | — / 0.543 | insufficient |

All LP1–LP4 category cells, at $1 and $5; LP2’s continuous distinct-game variable has no separate categorical game-count cell in the preregistration.

| Leg bucket / cell | Rounds / quotes | Days | $1 median net PCT [CI] | $5 median net PCT [CI] | First / second half ($1) | Confidence | Verdict |
|---|---:|---:|---|---|---|---|---|
| ≤10 — all | 13 / 126 | 2 | 0.974 [0.690, 0.978] | 0.974 [0.690, 0.978] | — / 0.974 | insufficient | no gap |
| ≤10 — SG≥2 | 10 / 84 | 2 | 0.716 [0.657, 0.977] | 0.716 [0.657, 0.977] | — / 0.716 | insufficient | no gap |
| ≤10 — SG≤1.2 | 3 / 42 | 1 | 0.995 [0.989, 0.997] | 0.996 [0.989, 0.997] | — / 0.995 | insufficient | no gap |
| ≤10 — <0.50 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| ≤10 — 0.50–0.80 | 6 / 48 | 1 | 0.684 [0.533, 0.716] | 0.684 [0.533, 0.716] | — / 0.684 | insufficient | no gap |
| ≤10 — 0.80–0.90 | 1 / 12 | 1 | 0.978 — | 0.978 — | — / 0.978 | insufficient | no gap |
| ≤10 — ≥0.90 | 6 / 66 | 2 | 0.984 [0.976, 0.996] | 0.984 [0.976, 0.996] | — / 0.984 | insufficient | no gap |
| 11–25 — all | 50 / 302 (+? 3 rounds) | 3 | 0.228 [0.212, 0.290] | 0.228 [0.213, 0.288] | 0.213 / 0.405 | moderate | no gap |
| 11–25 — SG≥2 | 48 / 287 (+? 3 rounds) | 3 | 0.226 [0.208, 0.283] | 0.226 [0.208, 0.283] | 0.213 / 0.343 | moderate | no gap |
| 11–25 — SG≤1.2 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 11–25 — <0.50 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 11–25 — 0.50–0.80 | 47 / 274 (+? 3 rounds) | 2 | 0.226 [0.203, 0.283] | 0.226 [0.203, 0.283] | 0.213 / 0.341 | moderate | no gap |
| 11–25 — 0.80–0.90 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 11–25 — ≥0.90 | 3 / 28 | 1 | 0.975 [0.963, 0.980] | 0.975 [0.963, 0.980] | — / 0.975 | insufficient | no gap |
| 26–39 — all | 4 / 12 (+? 2 rounds) | 1 | 0.227 [0.188, 0.306] | 0.227 [0.188, 0.306] | 0.247 / 0.206 | insufficient | no gap |
| 26–39 — SG≥2 | 4 / 12 (+? 2 rounds) | 1 | 0.227 [0.188, 0.306] | 0.227 [0.188, 0.306] | 0.247 / 0.206 | insufficient | no gap |
| 26–39 — SG≤1.2 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 26–39 — <0.50 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 26–39 — 0.50–0.80 | 4 / 12 (+? 2 rounds) | 1 | 0.227 [0.188, 0.306] | 0.227 [0.188, 0.306] | 0.247 / 0.206 | insufficient | no gap |
| 26–39 — 0.80–0.90 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 26–39 — ≥0.90 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 40+ — all | 27 / 105 (+? 6 rounds) | 2 | 0.162 [0.135, 0.386] | 0.162 [0.135, 0.386] | 0.132 / 0.543 | moderate | no gap |
| 40+ — SG≥2 | 27 / 105 (+? 6 rounds) | 2 | 0.162 [0.135, 0.386] | 0.162 [0.135, 0.386] | 0.132 / 0.543 | moderate | no gap |
| 40+ — SG≤1.2 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 40+ — <0.50 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 40+ — 0.50–0.80 | 0 / 0 | 0 | — — | — — | — / — | insufficient | no gap |
| 40+ — 0.80–0.90 | 21 / 87 (+? 4 rounds) | 2 | 0.162 [0.128, 0.386] | 0.162 [0.128, 0.386] | 0.127 / 0.543 | low | no gap |
| 40+ — ≥0.90 | 6 / 18 (+? 2 rounds) | 1 | 0.166 [0.132, 0.549] | 0.166 [0.132, 0.549] | 0.152 / 0.549 | insufficient | no gap |

For observed 750×–1000× quotes: 1 rounds / 5 known quotes; model_joint / ask_joint: n=0, median —; cal_joint / ask_joint: n=0, median —. Logged values only; these are descriptive, not calibrated proof.

## LP7 — accepted fills

All-in fill multiple / posted multiplier, using actual contract counts and the exact fee on each raw fill. For real combos without a logged posted multiplier, the complete stored selected-side asks supply its reciprocal; they are historical recorded asks and may not establish RFQ-time provenance. Logged accepted fills enter only when their posted multiplier verifies against complete asks. Same ticker is deduplicated, raw buy fills on that ticker are aggregated. Quote counts are absent for most historical fills. These are accepted tickets, so one fill ticket is the round here.

| Cell | Rounds / quotes | Days | Median | 95% CI | First / second half median (rounds, known quotes) | Confidence |
|---|---:|---:|---:|---:|---|---|
| ≤10 | 8 / 8 (+? 7 rounds) | 4 | 0.981 | [0.827, 1.041] | 0.997 / 0.981 (4r,0q+?4 / 4r,8q+?3) | insufficient |
| 11–25 | 23 / 21 (+? 20 rounds) | 8 | 0.766 | [0.370, 0.875] | 0.784 / 0.646 (13r,0q+?13 / 10r,21q+?7) | low |
| 26–39 | 19 / 0 (+? 19 rounds) | 6 | 0.436 | [0.326, 0.508] | 0.417 / 0.443 (9r,0q+?9 / 10r,0q+?10) | low |
| 40+ | 20 / 7 (+? 19 rounds) | 6 | 0.347 | [0.171, 0.502] | 0.122 / 0.505 (9r,0q+?9 / 11r,7q+?10) | low |

| Leg bucket | Matched settled tickets / known quotes | Hits | Hit rate | Expected hits in sweep 2 |
|---|---:|---:|---:|---:|
| ≤10 | 0 / 0 (+? 0 rounds) | 0 | — | not available |
| 11–25 | 0 / 0 (+? 0 rounds) | 0 | — | not available |
| 26–39 | 0 / 0 (+? 0 rounds) | 0 | — | not available |
| 40+ | 16 / 7 (+? 15 rounds) | 0 | 0.000 | not available |

Ticket outcomes are reused only from sweep 2’s individually listed, fully graded 40+ ticket records; no results were regraded. Sweep 2’s broader `allhit` output is game-level leg subsets, not full-ticket outcomes, and is not substituted for them. No matching ticket-level results were available in its other buckets. Sweep 2 does not provide ticket-level expected all-hit probabilities, so its expected-hits comparison is unavailable. POST-HOC: for the matched 40+ tickets the complete asks in the leg files imply a sum of 0.02380 expected hits; this is recomputed from the stored asks, not a sweep 2 result. Only 4 of those tickets had all leg prices in sweep 2, so the recomputed sum must not be presented as its estimate. Exclusions: {'real_missing_asks': 46}.

The fee and quote comparison do not establish a positive expected return: correlated leg outcomes and true probabilities remain unknown, and repeated overlapping variants share games and sessions. Round bootstrap follows the preregistration but does not account for clustering across related rounds.
