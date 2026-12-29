# Round 56 preregistration — frozen November 29 holdout

Before checking game or market outcomes, continue CURRENT 4 under the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Verify its first-commit T0 and frozen engine/configuration hashes. Include only Nov 29 games scheduled strictly after T0 with probability and same-side native Kalshi ask observed at or after T0 and strictly before start, and binary settlement after T0. Exclude voids from scores, untimed sides, and sides previously scored in rounds 48 and 53. Do not score earlier games or exposed diagnostics.

Check existing paper candidates against current game statuses and recheck unscored candidate markets for final settlements. Rely on round 47 for the previously identified untimed ticket sides and state search limits. Save any newly eligible rows and timestamps; calculate frozen slices and Brier/log loss against recorded asks, separating ticket and paper sources. If no new eligible sides are found, report WAITING and zero new held-out comparisons, leaving CURRENT 4 OPEN. Recorded asks are not fills.

Do not fit, change the rule or production, promote, bet, order, RFQ, spend, use Firecrawl, or write live databases.
