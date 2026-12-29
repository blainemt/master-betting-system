# Round 57 preregistration — frozen November 29 holdout

Before checking current game statuses or settlements, continue CURRENT 4 under the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). Confirm first-commit T0 and the frozen engine and configuration hashes. Include only games scheduled strictly after T0, with model probability and same-side real Kalshi ask each observed at or after T0 and strictly before start, and a known binary settlement after T0. Exclude untimed legs, voids from scores, and all sides previously scored in earlier rounds, including round 56. Do not score earlier games or exposed diagnostics.

Check existing included paper candidates against current final-game statuses and check previously unscored candidate markets for finalized settlements. Rely on round 47 for its separately identified untimed ticket sides and state search limits. Save newly eligible rows and timing and compute the frozen slices and Brier and log loss against recorded asks, separating ticket and paper sources. If no additional eligible sides are identified, report WAITING and zero new held-out comparisons and leave CURRENT 4 OPEN. A recorded ask is not a fill.

Do not fit, change production or the rule, promote, bet, order, RFQ, spend, use Firecrawl, or write to live databases.
