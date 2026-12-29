# Round 31840 — queue audit

## Head-coach review

R31839 did the work after the Dec 9 equation audit stopped at eligibility: it preregistered and scored a shared Gamma–Poisson NHL total model on 4,383 historical games. Neither threshold passed the Holm-adjusted proper-score gate. The execution was complete, but the source seasons were already exposed and had no matched executable market prices. The next useful result must come from an eligible, timestamped cohort; another equation on the same history would add exposed evidence, not fresh confirmation.

## Latest Dec 8 queue

| Item | Status | Evidence and boundary |
|---|---|---|
| Clock-aware live-game model | **Blocked on eligible inputs** | The Dec 9 walk-forward scored 717 college games / 2,867 states and improved log loss from 0.61610 to 0.51034 and Brier from 0.21456 to 0.16607, with game-clustered intervals and Holm adjustment. It is a retrospective college-total diagnostic: it has no possession input or matched pregame spread and its reconstructed play states are not verified as received live. The NBA moneyline capture lacks a compliant unsealed cohort for the requested state model; the frozen Dec 5–18 residual cohort remains sealed until its registered gate. No sealed outcomes were read. |
| Alt-line coefficients | **Blocked on capture gate** | The Dec 8 report requires at least 30 distinct captured slates before fitting. A filename-only inventory through Dec 10 shows 8 men's-college dates and 7 NBA dates (15 league-date files at most), still below 30; filenames do not establish input coverage. No coefficient was fit and no outcomes were opened. |
| Quant equation | **Completed for this queue cycle** | R31839 tested the preregistered shared Gamma–Poisson equation against direct Poisson on the 2023–24 through available 2026–27 NHL walk-forward seasons. Neither over-5.5 nor over-6.5 passed both proper-score tests after Holm adjustment. It is exposed historical evidence, not a new market edge. |
| 70–90% player-line reliability | **Completed** | The Dec 3 report has reliability curves by sport, market and side, including the 70–90% band, plus a saved walk-forward recalibration candidate using group-specific log-odds offsets. On 1,694 raw 70–90% observations, mean forecast was 78.2% and hit rate 69.5%; the candidate modestly improved pooled scores but remains research-only and is not wired live. |
| NHL price-free model | **Completed for available frozen work** | The frozen 16-game v1 cohort and 4-game v2 cohort were graded. V3 workload was tested walk-forward on the existing 4,383-game history; neither paired metric survived Holm adjustment. The prior report identifies higher-value v3 inputs (confirmed starters, 5v5/xG and special-teams data), but the compact history lacks them. The workload family and sample are closed; no new variant or shifted window was run. |

## Next highest-value drill

The best next study is the clock model with source-received possession, period and clock states plus a timestamp-matched pregame spread. It stays blocked until those fields exist in an eligible, unsealed cohort. The as-of coefficient fit is next once its 30-slate and coverage gates are met. I did not register or score a new look, revisit a closed sample, read a sealed outcome, query a live database, or alter a protected process.

No model change is promoted. This report closes the queue audit for this round; there is no additional score or model-to-market ROI to add to the scoreboard.
