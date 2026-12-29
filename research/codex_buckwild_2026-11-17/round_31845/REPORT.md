# Round 31845 — Dec 8 research queue audit

## Head-coach review

R31844 selected a genuinely distinct NCAAB score-covariance equation, preregistered it, and tested it on later seasons. The discipline was good; the model was not: both proper scores favored independence, neither adjusted comparison cleared the gate, and there was no price or execution evidence. The next move is not another variation on that exposed sample. The Dec 8 queue is now either completed or waiting on its stated prospective gates, so this round closes it without repeating a score.

## Queue disposition

| Dec 8 item | Status | Evidence and remaining limit |
|---|---|---|
| Clock-aware live-game model | **Completed** | R31842 preregistered and scored an NBA walk-forward test on 156 games / 1,248 states. Against the no-clock baseline, clock-model log loss improved by 0.00815 (95% game-cluster CI [-0.01301, -0.00368]) and Brier by 0.00284 (CI [-0.00453, -0.00125]); both Holm-adjusted p=0.0014. The model used score difference, time, quarter, pregame spread, and an event-team possession proxy. Historical possession was not directly verified; the sample was retrospective, with no matched Kalshi market or ROI. The separate NCAAB live-total clock test is already scored and closed.
| As-of alt-line coefficients | **Blocked by preregistered capture gate** | The current as-of capture filenames cover 15 distinct date/league pairs through Dec 10, below the required 30 distinct slates. The prereg also requires adequate input coverage, at least 150 eligible settled observations per test, a reconciled family/sample history, and registration before scoring. No outcomes or coefficient fits were opened. See `research/codex_manager/builds/2026-12-08_altcoef_wf/REPORT.md` and the capture preregistration.
| Quant equation on held-out seasons | **Completed; no promotion** | R31844 preregistered and scored an NCAAB shared-score covariance equation using 2024 training data and held-out 2025–26 seasons. Candidate-minus-independence Brier was +0.00118 (95% game-bootstrap CI [-0.00013, +0.00245]) and log loss +0.00263 (CI [-0.00046, +0.00564]); Holm p=0.143 for both. The candidate overpredicted the joint event and was not promoted. The separate Quant Eq Round 2 registrations are forward tests scheduled for Dec 12 or later and are not scoreable yet.
| 70–90% player-line reliability and proposed adjustment | **Completed; research only** | The Dec 3 reliability study reports 1,694 70–90% observations overall, with breakdowns by sport, market, side and their combinations, plus a chronological walk-forward correction. Raw mean p was 78.2% against 69.5% hits; the correction moved pooled log loss from 0.6240 to 0.6195 and Brier from 0.2150 to 0.2134. Its 80–90% subgroup ECE worsened, and the historical sample is exposed and correlated. Keep the correction research-only; no live wiring or promotion.
| Price-free NHL model and settled forecast grades | **Historical work completed; new forward assessment gated** | R31841 scored the NHL v3 prior-5v5 attempt-share feature on the exposed walk-forward sample: both Holm-adjusted proper-score comparisons were 1.000 and neither interval excluded zero. The v1 16-game and v2 four-game frozen assessments were already graded; no additional original forecast remained to grade. The new fixed-coefficient forward cohort requires at least 100 settled binary games, a fully closed cutoff, expired overlapping seals, and a separate registration before outcomes are opened. No forward outcomes were accessed here.

## Decision

All five Dec 8 items are completed or blocked by their stated gates. No new hypothesis, preregistration, ledger entry, outcome access, or score was warranted this round. No model or production behavior changed, and no bets were placed. Continue only when the as-of coefficient capture clears its slate and observation gates or the NHL forward cohort meets its settlement and seal conditions.

## Scoreboard

No new score was generated. Clock-model scores are against a historical no-clock baseline, not a market; the NCAAB equation did not beat independence; the NHL feature did not beat frozen v2 after Holm correction. There is no new ask-price ROI or parlay EV evidence from this round.
