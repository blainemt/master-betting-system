# Head coach: R142 measured the price hurdle, not the play

A lower paper bid can look attractive and still lose after queue selection, fees and settlement. R142 did not identify a fill or score a market outcome; this round does not either. The next drill is to finish the existing prospective studies under their own rules, with genuine execution evidence, not to add a third cohort or call an arithmetic saving profit.

## Verdict: NEEDS_FORWARD_DATA

**No economic hypothesis was scored, no edge was established, and no model or order strategy was promoted.** Both open preregistrations are formally reported below; neither is closed, scored, extended or retired. There are 0 new economic preregistrations, 0 new frozen cohorts, 0/8 R139 and 0/16 R140 economic slots scored. Their fill rate, wait, adverse selection, net per contract, ROI, model-versus-market log loss, calibration, 95% CIs and adjusted p-values are **not estimable** from this round. Absence of those numbers is not proof of negative EV. The Dec 1 manager rule prohibits another lane economic prereg while two frozen cohorts remain unscored.

The [analysis plan and coaching board](PREREG.md) were committed as `32f0546a0` before the checks below. It is an administrative audit, not a new economic preregistration; it changes neither cohort. Calendar calculations and four deterministic boundary/DST/error tests passed; see [code](readiness.py), [tests](test_readiness.py) and [machine-readable certificate](readiness.json). No settlement, sealed NBA cohort, fill, injury news or historical replay was inspected.

## Existing studies and the binding date gate

| Cohort | What exists | Original inclusive discovery / validation date ceilings | Current economic status |
|---|---|---:|---|
| [R139](../round_139/PREREG.md), college game winner, four prices × both sides | 43 games and 532 overlapping paper labels captured on Dec 1; no evidenced fills | 1 / 6 dates | 0 / 8 economic slots scored; outcome embargo until Dec 11 noon PT and any later applicable seal; independently committed audited scorer and official finality still required |
| [R140](../round_140/PREREG.md), college game winner, price × side × depth | 42 games and 512 overlapping paper labels captured on Dec 1; no evidenced fills | 7 / 7 dates | 0 / 16 slots scored; validation Dec 15–21 is in the future; outcome embargo, independently committed audited scorer, official finality and later applicable seals still required |

Each original protocol requires **at least 20 independent dates, 40 games and 200 authenticated/queue-supported fills per cell**, discovery and independent validation, full BY family, game/date dependence, actual fee and separately reevaluated 1¢ stress. Since each calendar maximum is below 20, no amount of fills inside those fixed windows can make that original inference gate pass. Counts are maxima, not evidence that every date was captured. A future expansion would require its own prospective registration after the two-cohort restriction permits it; this round authorizes none. R140’s untouched final dates Dec 22–28 are not validation. The earliest general embargo clock is **Dec 11, 12:00 PM PT / 8:00 PM UTC**, not automatic permission to read outcomes: all other applicable gates still bind. The R139 scorer stub explicitly calls for an independently committed grader **after** the embargo; no grader was implemented here.

R37's separate NBA player-prop protocol remains prospectively scheduled for discovery Oct 2027–Jan 2028, validation Feb–Apr 2028, and separately sealed final Oct 2028–Jan 2029. The 2026–27 NBA holdout remains sealed. College-game maker observations cannot establish NBA-prop maker profitability.

## Independent official-rule and fee check

Kalshi's current public [July 7, 2026 fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) states a default maker multiplier of zero and a maker formula of `0.0175 × multiplier × contracts × P × (1−P)`, subject to rounding; general taker pricing uses `0.07`. Its [fee page](https://kalshi.com/fee-schedule) lists exceptions including most combos. The public PDF's searchable text does not find `KXNCAAMBGAME` or `KXNBAPTS` among named exceptions, but the dynamic non-standard table was not recovered in full and neither historical series/account fees nor effective changes were authenticated. Consequently **do not infer the actual fee for these hypothetical fills**. The protocols' unrounded `0.07 P(1−P)` is a stress, not a measured maker charge; trade size, rounding and +1¢ re-eligibility matter.

A [published college game winner example](https://kalshi.com/markets/kxncaambgame/campbell-vs-kansas-state/kxncaambgame-26nov20campksu) states that cancellation or failure to start within 48 hours resolves at fair price. This is a non-cohort example and does **not** authenticate the specific frozen contracts or establish any cohort outcome. Kalshi's distinct [basketball statistics contract](https://assets.kalshi.com/contract_terms/BASKETBALLWHOSTAT.pdf) similarly discusses fair-price and finality exceptions, but is not the winner contract. Therefore a future grader must match each exact original series' dated rules and official terminal cash payout, including fractional results, rather than equate a generic ESPN final with binary settlement. An independent outcome-blind rules audit and a grader committed at the permitted time remain required; this source check is not that complete audit.

## Next rep

After the latest relevant seal and once the original protocol permits it, commit the separately audited scorer, verify venue finality and each dated series rule, and formally report all fixed 8 and 16 economic slots, retaining unestimable slots in BY. If queue evidence remains absent, state bounds and censoring; do not call sampled ask-through an execution or infer nonfills from sparse polls. Obtain independent as-known schedule, quote and trade sequence, queue-ahead/arrival, interruptions, fee schedule and timestamped injury evidence before testing future NBA fills. A prospective extension needs a new permissible registration and genuinely independent dates. No conclusions about long-ticket EV follow without calibrated joint probabilities and authentic combo fills.

[OURS, OPEN] A passive maker strategy with a positive apparent quote cushion can become negative conditional on fill; the reverse is also possible. Falsify either direction with an independently registered cohort of queue-evidenced fills, official cash settlements, dated fees, game/date clustering and untouched validation. No effect was measured here.

## Scoreboard and long tickets

The [round scoreboard](SCOREBOARD_ENTRY.md) carries prior exposed R812 sport/market metrics, with no new independent observations. The separate Nov 13–15 selected mixed-sport reference remains n=473, model/ask log loss 0.375/0.313 and hit/model/ask 89.6%/79.8%/90.6%; it is not this audit.

Round-built 750x+ paper tickets / authenticated combo payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, actual fill haircut and calibrated joint probabilities remain unknown. Gross payout-implied chance before costs is **0.133333% for 750x** and **0.100000% for 1000x**.
