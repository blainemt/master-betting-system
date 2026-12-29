# Wave16 W4 — explicit shadow model_p

DONE. Shadow schema 2 records model_p, ask, optional mid, model-minus-ask
gap, admission result and reasons for every converted observation, including
rejections, and for all proposed ticket legs. Ticket aggregates label their
independent joint model probability and estimated combo ask explicitly.
Explicit model fields take precedence; archived est is the unblended fallback.
No market-mid estimator rerun or mid substitution. Missing model fails closed.
Journal model fields take precedence over legacy est; cent bids normalize properly.

Uses the concurrently updated shared model-only admission rules: model >=89%,
0<ask<=90 cents, model-minus-ask<=15pp. No NBA softening; explicit lineup,
blowout, correlation, joint probability and EV gates remain.

Oct 21 offline replay: 38,763 observations / 136 exact scan batches; 427
admitted observations across 67 markets; 358 hits / 69 misses. These repeated
observations are correlated, not 427 independent bets. 152 paper proposals;
zero have complete live freshness evidence. Wave15 reported 171 admissions
and 81 proposals using market-backed conversion; these are different model
semantics, not evidence of improved performance.

Eight actual long-shot bets contain 95 journal legs. Zero stored entry legs
pass all current rules; none of the eight is an exact proposed YES ticket.
Twelve journal-leg occurrences overlap an admitted ticker in some scan, which
does not establish admission at placement. Missing entry evidence fails closed.
Per-leg model/ask/mid/gap/reasons are in W4_replay.json. Journals unchanged.

Validation: 76 passed in the five offline suites: shadow ledger, shadow,
dry run, confident picks rebuild and parlay rules. Added tests cover optional
mid, high-mid/low-model rejection, inclusive gap, archived model precedence,
missing model, and legacy bid units. No network calls, paid API credits,
Treg spend, orders or pushes. Local database is left untracked (large);
report and reproducible command are committed. Other workers' shared
admission changes and preexisting staged work are not included in this commit.
