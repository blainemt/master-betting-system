# Round 31852 — Dec 8 queue closeout

## Head-coach review

R31851 made a useful filename-only recount and correctly left the coefficient and forward reliability results unopened. Its closeout repeated already-completed queue items, but the Dec 8 instruction explicitly calls for one report when every item is complete or gated. I checked the source reports and current capture filenames; no eligible, uncompleted queue item emerged. Repeating a score on a closed historical sample would add exposure without advancing the test.

## Queue disposition

| Item | Status | Evidence and limit |
|---|---|---|
| Clock-aware live-game model | **Complete for the authorized historical test** | R31842 scored 156 NBA games / 1,248 states in chronological folds against a no-clock baseline with current margin and pregame spread. Adding time, quarter, score-by-time interaction and last-event-team possession proxy changed log loss by −0.00815 (95% game-cluster CI [−0.01301, −0.00368]) and Brier by −0.00284 ([−0.00453, −0.00125]); Holm-adjusted p=0.0014 for both. The possession field is a proxy, the archive is retrospective, and no matched market or ROI result exists. The separate college-total clock study is also scored and closed. |
| Alt-line coaching, fatigue, hot-streak and matchup coefficients | **Blocked by frozen capture gates** | Current filenames cover 15 sport-date slates through Dec 10, below the required 30; filenames do not certify input coverage. The preregistered fit also requires at least 150 eligible settled observations per test and complete eligible inputs. No coefficient fit, effect estimate, CI or survivor flag is justified. I did not inspect settled outcomes. |
| Quant equation test | **Complete; no promotion** | R31844 preregistered a distinct NCAAB shared-score covariance equation, fit on 2024 and evaluated on held-out 2025–26 seasons. Candidate-minus-independence Brier was +0.00118 (95% game-bootstrap CI [−0.00013, +0.00245]) and log loss +0.00263 ([−0.00046, +0.00564]); Holm-adjusted p=0.143 for both. This used historical sportsbook closes, not Kalshi prices, and did not establish an economic edge. |
| 70–90% player-line reliability | **Completed on exposed data; forward look remains gated** | The existing study reports reliability by sport, market and side for 1,694 observations: mean forecast 78.2%, hit rate 69.5%. Its frozen group log-odds correction changed pooled log loss from 0.6240 to 0.6195 and Brier from 0.2150 to 0.2134, while 80–90% subgroup ECE worsened. The candidate remains research-only. The separately registered prospective cohort is at 14/30 required slates and has five games with outstanding captures; no forward performance result was opened. |
| Price-free NHL game model | **Available frozen work complete; new forward cohort remains gated** | The original v1 16-game and v2 four-game frozen cohorts have been graded. R27760 tested a workload feature and R31841 tested prior 5-on-5 attempt share on the existing 4,383-game walk-forward history; neither survived its Holm-adjusted score gate, and that sample is closed. No original v1/v2 forecast remains ungraded. The separate forward cohort requires at least 100 settled binary games, a closed cutoff and a registered look before outcome scoring. |

## Decision

All five Dec 8 queue items are complete for their authorized samples or blocked by their frozen data and settlement gates. This round ran no new look and opened no sealed or gated outcome. No `PREREG.md` is appropriate because no eligible test remains to preregister. No model, production behavior, placement code, database or protected process was changed. The queue is closed until a stated gate clears or genuinely new eligible data arrives.

Evidence is in [R31842](../round_31842/REPORT.md), [R31844](../round_31844/REPORT.md), [R31841](../round_31841/REPORT.md), [R31840](../round_31840/REPORT.md), [R27760](../round_27760/REPORT.md), and [R31851](../round_31851/REPORT.md), with current as-of capture filenames under `research/codex_manager/builds/2026-12-03_asof_capture/data/`.
