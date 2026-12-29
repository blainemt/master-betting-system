# Head coach review: if we cannot see size, we cannot call the price executable

Round 132 did the right cost decomposition, but it still left the key tradeability question unanswered. Its selected six-date sample cannot establish that anyone could actually buy the NO side at its saved ask. This round drills the source join and recorded size, before wasting another round fitting a better curve to an unverified execution assumption.

**Verdict: NEEDS_FORWARD_DATA for C5.5 and C1.8; NOT_GO for any promotion or claim of executable profit from this archive.** High confidence in the measured missing fields and source-join arithmetic; low confidence in any trading inference. The two claims remain OPEN / SPEC. This is a precommitted, outcome-blind source-custody diagnostic, not their original frozen validation test. [Preregistration](PREREG.md) was committed as `705f5bb6f` before the audit.

## What the quote audit found

All **775 ticker pairs** (1,550 side records) matched uniquely to the small upstream parquet on ticker, date, game proxy, side and the saved ask and YES bid/ask, within the original source's pregame lead rule. The source selected contracts on other criteria including their settled outcomes before this round; this audit did not read or use the outcome field. The result covers only the exposed, selected Nov 6 and Nov 10–14 archive, not a representative market universe.

| Nominal NBA threes floor | Pairs / game proxies / dates | YES recorded size ≥1 | NO recorded size ≥1 | YES minus NO positive-size availability, 95% game-proxy CI |
|---|---:|---:|---:|---:|
| 1+ | 304 / 43 / 6 | 302/304 | 0/304, all missing | +99.34 pp [+98.34, +100.00] |
| 2+ | 471 / 43 / 6 | 469/471 | 0/471, all missing | +99.58 pp [+98.93, +100.00] |

The remaining two YES sizes per rung were finite but below one; all **775 NO sizes were null**, not zero. Hence the measured difference is **availability of a positive recorded size**, not a difference in market liquidity. No conclusion follows about actual NO depth. Each two-sided centered bootstrap p was 0.000200; BH q=0.000200 and BY q=0.000300 across the fixed family of **m=2**. Five thousand game-proxy resamples produced the intervals; game identity remains unauthenticated, only six dates are represented, and these local adjustments do not cover prior adaptive research. Significance of missingness is not evidence of a pricing edge.

The upstream builder explicitly copies `no_ask_size` to NO-side `ask_size`; the parquet's `no_ask_size` is null-typed. That locates the information gap in this extract, but does not prove whether another authenticated native source could supply the missing depth. The builder's `quote_stale_min` is time since the last recorded change in **YES ask**, not a verified NO quote age. Median recorded YES-ask unchanged age was 5.54 minutes for 1+ and 34.65 minutes for 2+; it describes sampled changes, not absolute exchange freshness. Saved decision lead was about 20 minutes median in both rungs, but receipt and actual game-start times have not been independently authenticated.

[Results](results.json), [study](study.py) and [independent point verification](verification.json) include source hashes and counts. The verification checked all joins and size categories, but did not independently reproduce bootstrap intervals or authenticate native execution, clocks or settlement. Previous round NO fee-adjusted ROI values remain hypothetical saved-price arithmetic, not realized paper execution. No newly scored model-versus-ask log loss, Brier, calibration or ROI exists here.

## Next drill and parlay readiness

Get a strictly bounded, future, point-in-time native two-sided capture with synchronized receipt times, separate side-specific ask and displayed quantity, verified physical game/start, and final native settlement including DNP/void/corrections. Freeze model probabilities and cohort before games; then use the original C1.8 and C5.5 rules without accessing sealed windows early. Size alone is still no proof of a fill. Resolve venue fee/rounding on actual paper notional and stress the ask by 1 cent. A real multi-season predictive comparison and independent native-priced OOS economic check remain outstanding.

The [scoreboard entry](SCOREBOARD_ENTRY.md) preserves the previous exposed NBA threes market baselines and flags the missing NO size. This round created **0** paper 750x+ constructs, observed **0** maker fills, and graded **0** paper tickets with **0** hits; whole-day counts are unknown. Gross payout-implied probabilities are 0.133333% at 750x and 0.100000% at 1000x. No calibrated model joint probability or actual payout is available, so the edge to break even is unknown.

[Handoff](PLAYBOOK_HANDOFF.md) records unchanged claim status and an [OURS] candidate involving same-price depth withdrawal. It overlaps an existing ideas-bank prompt, so novelty is not established; the operational forward version still needs its own freeze before enrollment. The explicit round-only write boundary prevents editing the shared playbook, claims registry, integration map, class outline, model engine or feature universe. The required 671 prior main-round reports were not all substantively reviewed; unrestricted reading could expose sealed summaries. While reading the historical-trends report, previously published aggregate holdout summaries were displayed inadvertently; none were used by this audit. No protected raw pool or sealed outcome was queried for the study. No bet, order, RFQ, venue ticket, deletion, protected-service edit or push occurred.
