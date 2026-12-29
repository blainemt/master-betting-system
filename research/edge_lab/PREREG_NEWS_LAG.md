# Preregistration: paper:news_lag

Start date: 2026-10-21. This specification is frozen before outcome inspection. No peeking-based changes; amendments require a separately dated preregistration and separate cohort.

## Events and timestamps
Events are injury status transitions OUT/doubtful/questionable to active or the reverse; lineup projected to confirmed; a confirmed starter scratched; and NHL starting goalie confirmed or changed. First-seen is the recorder observation timestamp of the first snapshot showing the transition, never an inferred publication time. prev_seen_at is the timestamp of the preceding observed state. Initial observations establish baseline and do not manufacture transitions. Duplicate observations must not create duplicate events.

## Trigger and execution
Pregame only, at least 3 minutes before scheduled commence. After news first-seen, at least one reference (Pinnacle, or multi-book consensus excluding the target book) must move in the implied direction by a fixed threshold, while the target line and price remain unchanged from its last quote strictly before news. Fixed thresholds: NBA player points 0.5 line or 3 percentage points no-vig probability; NBA rebounds/assists/threes 0.5 or 3pp; NFL receptions/rushing/receiving/passing yards 0.5 or 3pp; NHL shots on goal 0.5 or 3pp; other supported player markets 0.5 or 3pp. Consensus requires at least two other books. Side follows models/lab/vacated.py teammate usage direction; player return from OUT implies over and loss of availability implies under. Unsupported or ambiguous directions produce no pick. Bet at the target book's actual captured price. One pick per player/market/book/event (news-event identity retained in flags).

## Evaluation
Measure line CLV and no-vig probability CLV versus our last captured pregame quote at the target book and versus Pinnacle or multi-book consensus close. Also report hit rate and ROI at the actual captured execution price. Missing paired prices yield missing no-vig probability, never fabricated probabilities. Missing closes or outcomes remain pending.

Go rule: N >= 200 settled bets, CLV win-rate 95% confidence interval excluding 50% in the favorable direction AND actual-price ROI 95% game-clustered confidence interval lower bound > 0 before any real-money recommendation. Stop rule: N >= 100 evaluable bets and CLV win-rate 95% CI upper bound < 50% implies stop. Otherwise continue paper observation; no discretionary threshold changes or optional stopping for favorable results.

## Implementation clarification (2026-10-21 10:15 PT, before any news event or paper pick existed)
Injury-report membership counts as a status observation: a player newly listed out/doubtful/questionable on a team's already-captured report (same source) is an active→status transition; a listed player absent from that team's next captured report is a status→active transition. Source is tagged "(report membership)". No events, picks or outcomes had been recorded when this was added (news_event = 0 rows); thresholds, trigger, metrics and go/stop rules are unchanged.
