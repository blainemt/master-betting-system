# PREREG Hunt B: category survivors, forward test Nov 14–20 2026 (written 2026-11-14 ~11:30 AM PT, before any Nov 14 results)
Universe: last pregame Kalshi ladder quote per ticker (`kalshi_ladder_snapshot`), settled via the public Kalshi API. DNP counts at its
fair settlement value. Dabble legs: last pre-start `pick_log` row per leg_key with sharp `market_nv`.
Metric: payoff − price (Kalshi: side ask; Dabble: no-vig). Game-cluster bootstrap 95% CI (4,000 reps, seed 14).
Evaluator: `hunt_b_forward_eval.py`. Games starting Nov 14–20 PT. Each test needs at least 30 games.
PASS iff CI upper < 0 (every hypothesis below predicts "overpriced").

| id | hypothesis (overpriced at the price we'd pay) | discovery Oct 21–Nov 7 | holdout Nov 8–13 | if PASS → proposed rule |
|---|---|---|---|---|
| B1 | NBA pts/reb/ast/3PT **NO** legs, ask .85–.95, ask−bid ≤ .06 | −1.2pp (n=2,168, 95 g, p=.10) | −1.4pp (n=1,318, 37 g, p=.10) | Haircut each such leg 1.5pp when computing the joint chance at asks |
| B2 | NBA prop legs (both sides) in **wide** books (ask−bid > .06) | −7.8pp (n=12,874, p≈0) | −8.2pp (n=2,587, p≈0) | Keep the ask−bid ≤ .06 rule (confirmation of an existing rule) |
| B3 | **Dabble NBA Points+Rebounds More** vs sharp no-vig | −6.5pp (n=775, 85 g, BH-pass) | −8.6pp (n=360, p<.001) | No PR More on Dabble slips; prefer PR Less |
| B4 | NHL goals **NO** ask ≥ .95 | −3.1pp (n=1,702, p≈0) | −1.1pp (n=526, p=.06) | Treat NHL "no goal" legs as ~1–3pp below ask |

B1 is the only test that is new and not already ticket policy. Untightened B1 (all widths) ran −3.6 / −3.4pp, but most of that is wide books, which B2 covers.
H_SPREAD stays on its own pre-registration (`grok_work/daily_panel/PREREG_SPREAD_2026-11-14.md`, Nov 14–16) and is not counted here.
Independent pre-lead check (all Kalshi alt-spread NO legs with ask ≥ .75, Oct 21–Nov 9, not the model-filtered pool):
- favorite "won't win by over N": −6.0pp (n=1,147, 185 games, p=.02)
- underdog: +1.1pp (p=.57)

This supports the favorite version but isn't used as confirmation.
