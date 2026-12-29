# Round 103 preregistration — November 29 frozen holdout

Before checking new game statuses or settlements, continue CURRENT 4 under the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). Verify T0 against its first commit, frozen production code and configuration hashes, and paper forecast seals. Include only November 29 games starting after T0, with recorded model probability and same-side native Kalshi ask observed at or after T0 and before start, and finalized binary settlement after T0. Exclude voids, untimed sides, and ticker-side pairs already scored in previous rounds. Do not score earlier dates or exposed diagnostics.

Check event statuses and included paper candidates, then request remaining market statuses. Save evidence and independently verify eligibility, overlap, settlements and scores. Report the frozen preregistered slices with sides, games, dates, hits, mean model probability, R_prod and ask, model-minus-ask and R_prod-minus-ask Brier and clipped log loss. Report ticket-associated sides separately. A recorded ask is not a fill. One date cannot support date-clustered intervals. If no new qualifying sides are found, report WAITING and leave CURRENT 4 OPEN.

No refitting, promotion, production changes, bets, orders, RFQs, spending, Firecrawl, or live database writes.
