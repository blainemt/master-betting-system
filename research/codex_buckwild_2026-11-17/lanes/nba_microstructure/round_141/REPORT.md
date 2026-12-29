# Head coach: stop opening studies that nobody finishes

Round 140 preserved real pregame NBA winner prices for eight games but found zero width changes, selected no sides, and had neither a settlement scorer nor a continuation across dates. That is not a model improvement. Finish the registered work before starting another cohort, and kill protocols whose own rules make success impossible.

## Verdict: NEEDS_FORWARD_DATA; R137 RETIRED

**Confidence: high** that R137's fixed discovery gate cannot be met and that the seven synthetic checks pass; **unknown** for NBA predictive or economic edge. No new preregistration or cohort was opened. One already-open study was formally retired, none scored, and R138–140 remain open. The reason is mechanical: [R137's frozen protocol](../round_137/PREREG.md) has one discovery date but requires ten distinct discovery dates to pass its mandatory inference and promotion gates. Its entire future enrollment has been retired without reading settlements or changing its frozen files. Its prior one-date price screen still stands as descriptive only. [Decision and frozen implementation plan](PREREG.md) and [retirement record](RETIREMENT_R137.md) were committed locally as `da5728225`.

R140 remains governed by its original, unmodified [preregistration](../round_140/PREREG.md): discovery Dec 1–14, validation Dec 15–28, and an unopened Dec 29–Jan 11 sealed holdout. Its first capture contains **16 contracts across eight games**, **zero observed width changes** and **zero scenario selections**. All reported prices are recorded indications, not authenticated fills. Outcomes are unknown and must not be fetched before **Dec 2, 4:00 a.m. PT**, with every eligible market terminal; no probability, ROI, interval, significance test or promotion has been inferred. One slate cannot satisfy the registered 100-game, ten-date and 30-changed-game inference gate, and the capture program is not scheduled to collect subsequent dates.

[Future-only scorer](grade_r140.py) pins the original preregistration, cohort and compressed receipt by SHA-256, refuses before the time gate before reading inputs or issuing requests, preserves raw public GET settlement responses with local request clocks and hashes, refuses partial-terminal dates or mismatched tickers and contradictory opposing winner results, excludes voids and reports unresolved opponent parity. It calculates the registered YES/NO scenario and ask log loss, Brier, calibration and fee-proxy ROI on the fixed selections, with +1¢ stress, only after the gate. It deliberately gives no inference or promotion from one date. Run it only once the gate has passed; a nonterminal attempt is retained and a later separately named attempt is allowed. It does not verify quote arrival, liquidity, fills, official rule parity, source completeness, price rounding or future collection. Terminal labels can be revised, so independently confirm settlement and rules before any economic inference.

Seven [synthetic tests](test_grade_r140.py) pass: pre-I/O cutoff, YES/NO log loss and complements, zero selections, fixed-selection fee and +1¢ arithmetic, incomplete/mismatched/contradictory outcomes, void exclusion, unpaired contracts and stress-ineligible costs. The actual scorer was also invoked before its gate and exited as intended without opening outcomes or making a network request. Pin verification reproduced the 16/8/0/0 cohort counts and file hash. These checks prove neither future source behavior nor an edge; no real test outcomes were used.

## Scoreboard

| Sport / market | Newly settled independent legs | Model / ask log loss; calibration | Hypothetical ask + fee / +1¢ ROI |
|---|---:|---|---|
| NBA game winner, R140 | 0 | Unknown; no final outcomes or trained model | Unknown / unknown; zero selections |
| NBA total ladders, R137 | 0 | Not measured; no probabilistic model | Unknown / unknown; study retired unscored |
| Other sport / market | Not assessed | Unknown | Unknown |

The earlier selected Nov 13–15 mixed-sport reference is **473 legs**, model/ask log loss approximately **0.375/0.313**, and hit/model/ask **89.6%/79.8%/90.6%**; this is not a new NBA estimate or independent validation. Round-built 750x+ paper constructions, maker-priced, proven positive EV, newly settled and hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, actual maker payout, calibrated joint and transferable fill haircut remain unknown. Gross payout-implied chance is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; no reliable model joint exists to compare.

Next: honor all seals, grade a fully terminal eligible cohort under its own original protocol, and continue R140 on new eligible dates only if actual capture is arranged under that protocol. A one-minute overnight snapshot may be too quiet, but changing the clock or coefficient requires a separate future registration after the backlog permits it. No model promotion is justified.

Prior main-round reports were mechanically read and hashed: **730 reports, 4,010,984 bytes**, path-and-content SHA-256 `f4f187fc3dd52cbf34df206746bf62232452f122a2532c1f486d8f2b13a5d4a1`. This is not a substantive review of each report. Targeted prior lane work and R137–140 informed the decision. No bet, order, RFQ, venue ticket, push, deletion, protected-service modification, or sealed-outcome read occurred. Local commits only.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; R137 retired as impossible by design; R140 8 games / 16 indications / 0 changed / 0 selected / 0 settled; 7 synthetic checks pass; no promotion.
