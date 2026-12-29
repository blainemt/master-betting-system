# coinflip_round_2: the missing NO side

Written before extracting round 2 outcomes. Paper research only. Source databases
are read-only. No orders, RFQs, account endpoints, service changes or data edits.

Question: did round 1 miss an 85% opportunity by checking only YES? Use the same
snapshot high-water mark (694595) and frozen context as round 1, so a comparison
does not silently change historical coverage. Discover on Oct 21-28; evaluate
chronologically on Oct 29-Nov 4, 2026, Pacific game dates. These games have been
researched already: call this retrospective validation, not untouched OOS.

Prices: recorded YES ask and recorded NO ask, never 1 minus YES ask. NO ask must
agree with 1 minus YES bid to rounding tolerance; invalid/crossed quotes are
rejected. Missing/nonpositive depth is reported and excludes tradable cohorts.
NO depth can be the captured YES bid size, since it is the same opposing order;
the archive's dedicated NO size columns are empty in the inspected schema rows.
The first eligible quote per ticker, side and rule is selected before attaching
outcomes. The official binary NO result is 1 minus YES result. Scalar/pending
settlements are neither wins nor losses. Do not infer fills from last trades.

Fixed rules, evaluated separately on YES and NO: all; pregame; scheduled live
proxy; out-news in preceding hour; same-team teammate out in preceding hour;
exact-rung pregame own-model p>=85%; own-model p>=90%; synchronous exact-rung
Pinnacle no-vig reference>=85%; NBA; NHL; NFL; game lines; player props. Empty
cells stay in the family. The sharp probability is a reference, never our model.
All rules require at least one displayed contract. All model rules require the
quote before scheduled start, and the forecast locked before both quote and tip.
No pregame probability may masquerade as a live probability.

Use existing frozen probabilities unchanged. Complement an exact binary YES
probability for NO; no fake injury bump, interpolation, refit, or outcome-derived
prediction. Report exact model matching coverage and raw probability calibration.
Also report sport/series breakdowns descriptively, without promoting subgroups.

Inference: one lexicographically first ticker/side per game selected without
outcomes; Wilson 95% intervals, exact one-sided binomial tests of p<=85%, and
Benjamini-Yekutieli over all 26 tests PLUS the 17 earlier tested rules. Distinct
contracts and correlated rungs do not count as independent games. Report Brier,
log loss and calibration for matched own-model cohorts (game-cluster inference).

Economics: observed asks plus 0/2/5c adverse slippage and the existing conservative
7% coefficient/whole-cent fee stress. These are scenarios, not current fee quotes
or realized profits. Keep missing settlements and unavailable quotes visible.

For first entries, inspect the next recorded observation (including out-of-band
quotes), without using it to choose historical bets. Report observation delay,
price/depth survival and missing coverage. Sparse snapshots cannot prove a 30s
fill. This diagnostic never conditions the primary cohort on later survival.

Promotion requires >=100 independent games, Wilson lower>=85%, BY q<=.05,
positive 5c/fee stress, correct exact model/contract/side identity, synchronized
timing, and positive CLV evidence. Historical model inputs are not fully certified;
no rule is automatically added to the live policy by this analysis.

Engineering: collect both sides in the paper scanner, retain YES-basis model p
and side-adjusted p, and prevent legacy YES certification from admitting NO. The
existing YES-only ticket interface remains YES-only until the execution consumer
can represent sides correctly and new evidence supports promotion. Never invoke
that consumer. Forward grading must deduplicate by ticker AND side, not ticker.
