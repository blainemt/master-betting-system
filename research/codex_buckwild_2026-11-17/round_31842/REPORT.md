# Round 31842 — NBA clock-aware in-game states

## Head-coach review

R31839 ran the frozen NHL shared-pace equation and found no Holm-adjusted improvement; its dispersion estimate collapsed to the Poisson limit in every fold. The lesson is to demand a useful feature signal instead of treating a new equation run as model progress.

R31840 correctly protected sealed cohorts and documented that the live capture lacked a compliant sample. Its queue review stopped before checking the static NBA summary archive for a usable pregame spread and in-game state. This round found that bounded historical source and ran the requested comparison without opening a live database.

R31841 tested the available NHL 5v5 feature and found no surviving score improvement. It closed that exposed sample correctly. The next NHL step still needs timestamped goalie, shot-quality or lineup inputs.

## Hypothesis selection

Five candidates were reviewed:

1. Add game clock, period and a possession proxy to in-game home-win forecasts, controlling for pregame spread and current score. **Selected.**
2. Measure how quickly live quotes move after possession changes. The current tape is too sparse and the forward window is embargoed.
3. Refit coaching, fatigue, hot-streak and matchup effects on point-in-time alt-line captures. The capture gate still requires 30 distinct slates.
4. Recalibrate 70–90% player-line forecasts by market and side. The Dec 3 reliability report already completed that queue item.
5. Add confirmed goalies, expected-goal quality or timestamped lineup availability to the NHL model. R31841 closed the available historical feature sample; the archive lacks these as-of inputs.

The clock model was the first unfinished queue item with eligible data. Its protocol and scorer were frozen and registered before scoring in commit `7b7ce3a0a`, family look 1 of 3 (`nba|live_state_home_win|clock_period_possession_spread`).

## Walk-forward result

The analysis used static ESPN summaries dated Oct 20–Dec 4, 2026. It retained 232 completed games with a DraftKings home closing spread and eight valid PBP states per game: one near 9:00 and one near 3:00 in each regulation quarter. The first 76 games formed the rolling warm-up. The remaining **156 games / 1,248 states**, from Oct 31–Dec 4 across 21 target dates, were scored chronologically. Each test date trained only on earlier game dates.

The no-clock model used the pregame expected home margin and current score difference. The candidate added time remaining, quarter indicators, score-by-time interaction and the home/away team credited with the selected event. That team field is a **possession proxy**; the archive does not give a verified current-possession field.

| Game-weighted metric | No-clock baseline | Clock candidate | Candidate − baseline (95% game-clustered CI) | Holm-adjusted p |
|---|---:|---:|---:|---:|
| Log loss | 0.45822 | 0.45007 | −0.00815 [−0.01301, −0.00368] | 0.0014 |
| Brier | 0.15450 | 0.15166 | −0.00284 [−0.00453, −0.00125] | 0.0014 |

Both differences pass the preregistered historical screen. At the Q4 3:00 snapshot, the no-clock mean forecast was 52.52%, the clock candidate mean was 50.79%, and the home win rate was 52.56% (156 games; descriptive only).

## Interpretation and limits

The added clock/period/event-team features improved both proper scores on this chronological historical test. This is one exposed season with retrospective PBP and closing spreads. The archive does not establish that each line or state was available to a forecaster at the stated time, and the event-team value is not verified possession. Shared teams and dates also create dependence beyond the game-cluster bootstrap.

No matched Kalshi market log loss, executable ask, fee-adjusted ROI, fill or combo EV was available. The result supports further paper research; it does not justify production wiring or a claim of betting edge. No model, placement behavior or live process changed.

| Scoreboard item | Result |
|---|---|
| Model vs market log loss | Unavailable; comparator was a no-clock model |
| Calibration | Q4 3:00: candidate 50.79% mean p vs 52.56% home wins; descriptive |
| Paper ROI at ask | Unavailable; no matched Kalshi asks |
| 750x+ tickets built / graded / hits | 0 / 0 / 0; joint EV unavailable |

## Dec 8 queue disposition

| Queue item | Status after R31842 |
|---|---|
| Clock-aware live-game model | Completed here: historical walk-forward with spread, clock, period and event-team proxy |
| As-of alt-line coefficients | Blocked: the existing 30-distinct-slate capture gate remains unmet; no coefficient or outcome was opened |
| Quant equation test | Completed for this queue cycle in R31839 |
| 70–90% player-line reliability | Completed in the Dec 3 reliability report, as summarized in R31840 |
| Price-free NHL game model | Completed for available frozen work and the current historical feature sample in R31841 |

All five Dec 8 items are now completed or blocked. This report records the completed clock study and the remaining capture gate so the loop can pause instead of writing another status-only round.

Reproduce with:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_31842/study.py
```

Inputs were the existing static `data/raw/nba_v2/summary/*.json` files strictly before Dec 5. No database or API was queried, no sealed-look outcome was read, and no protected process or real-bet file was accessed. The model and results remain research-only.
