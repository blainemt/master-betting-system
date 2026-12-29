# Round 31843 — queue disposition

## Head-coach review

R31842 finally ran a scoreable live-state comparison instead of another gate report. Its clock candidate beat the no-clock baseline on both proper scores, but the evidence is still exposed historical data from one season. The event-team field is only a possession proxy, and the closing spread's as-of availability is unverified. That is a useful model signal, not a priced edge.

I checked the five items in the Dec 8 queue against the existing reports and the current registered coefficient plan. No item can be scored safely in this round without repeating completed work or crossing a frozen sample. The dispositions are:

1. **Clock-aware live-game model — completed in R31842.** The chronological test used 156 test games and 1,248 states. Clock minus no-clock log-loss was −0.00815 (95% game-clustered CI [−0.01301, −0.00368]); Brier was −0.00284 ([−0.00453, −0.00125]). Both passed that report's Holm-adjusted historical screen. The candidate used pregame spread, score, time, period and event-team proxy. It did not use a verified possession field, and no Kalshi price or executable ask was available. Do not promote from this result.

2. **Alt-line coaching/fatigue/hot-streak/matchup coefficients — blocked on prospective data.** The current `altcoef_fwd_dec9` preregistration permits scoring only for legs tipping at or after Dec 10 14:00 PT, and requires at least 150 settled legs, 30 games and three PT tip dates for a factor (and separately for each scored side). As of this round at Dec 10 20:28 PT, only one prospective tip date can exist. A1 coaching and A4 matchup also have no frozen as-of candidate; A2 fatigue and A3 form have candidates but cannot meet the three-date gate yet. No outcome values or fwd_dec3 cohort were opened.

3. **Quant equation tests — completed for this queue cycle; further safe tests are blocked on eligible data.** R31839 preregistered and tested the NHL shared-pace equation on a chronological historical holdout; neither proper-score comparison survived Holm correction. The Dec 10 quant report found that the historical archive does not establish served model probabilities or row-level settlement availability for its proposed equations. Its new beta-binomial and Skellam tests begin on captures tipping Dec 12 or later. No closed historical sample was reopened here.

4. **70–90% player-line reliability — completed as a descriptive curve and frozen paper proposal.** Round 74 reports the market/side reliability cells and freezes a two-point haircut for 0.70 ≤ p < 0.90. In its previously researched sample, mean forecast was 78.2% versus 69.5% observed over 1,694 observations. The adjustment remains unvalidated and unwired; no new reliability score was run.

5. **Price-free NHL model — completed for available frozen and historical work.** The Dec 4 v2 freeze was graded on four games in R27760. R31841 tested the 5-on-5 attempt-share v3 feature in a chronological historical walk-forward; neither score improvement survived Holm, and that exposed sample reached its three-look limit. R31841 proposed timestamped starter, shot-quality and lineup inputs for a future registered test. No new eligible NHL frozen forecast remains to grade in this queue.

## Disposition

All five queue items are completed for the available sample or blocked by their recorded data, registration, or look-cap gates. This report does not claim a new model result, market edge, ROI, or promotion. No preregistration was opened. No sealed outcomes, live databases, placement code, protected processes, or real-bet files were accessed or changed. The Dec 9 coefficient plan remains eligible for a later round only after its prospective date, game and leg gates are met; the Dec 12 quant samples remain future work.

The scoreboard is unchanged. This is the single queue disposition for R31843; no repeated status round is warranted before new eligible data arrive.
