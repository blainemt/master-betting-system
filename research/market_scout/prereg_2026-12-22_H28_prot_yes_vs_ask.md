# Preregistration H28: Kalshi Protected YES Props (`*PROT*`) Realized Hit Rate vs Ask

- **Preregistered:** Dec 22, 2026 ~10:00 PM PT (BEFORE grading any Dec 22+ ticket outcomes).
- **Trigger (in-sample observation, Dec 21 2026):** On Dec 21 (27 tickets, 0/27, -$39.80), unique `YES PROT` legs (n=292) hit 79.45% vs 86.56% mean `side_ask` (-7.11 pp), whereas unique `NO` legs (n=437) hit 88.79% vs 88.80% (-0.02 pp) and unique `YES non-PROT` legs (n=55) hit 87.27% vs 86.96% (+0.31 pp). Even excluding NFL MNF, unique `NBA YES` hit -4.18 pp below ask while `NBA NO` hit +2.70 pp above ask.
- **Hypothesis (H28):** On forward slates (Dec 22–31, 2026), Kalshi Protected YES player-prop legs (`ticker` containing `PROT`, `side == "yes"`, excluding `scalar` finalized voids) realize a hit rate strictly below their `side_ask` by at least 3.0 pp, and strictly worse relative to ask than non-PROT `NO` legs on the same slates.
- **Sample & Scoring:**
  - All placed tickets in `data/real_kalshi_combos.jsonl` with `slate_date >= "2026-12-22"` and `slate_date <= "2026-12-31"`, deduplicated to unique `(ticker, side)` pregame legs.
  - Leg ask = `side_ask` (fallback `ask` / `live_ask`, never `ask_at_place`).
  - Graded via public Kalshi markets API (`result in ('yes','no')`; `scalar` voids reported separately and excluded from binary hit rate).
  - Primary metric: `delta_prot = mean(hit - ask)` on unique `YES PROT` legs, with 95% game-clustered bootstrap CI, plus difference-in-differences vs unique `NO` legs (`delta_prot - delta_no`).
  - Minimum OOS sample before calling: `n >= 150` unique `YES PROT` legs across `>= 3` slates.
- **Decision rule:** If `delta_prot <= -0.03` and its 95% game-clustered CI upper bound is `< 0`, recommend banning unmodeled `*PROT*` YES props as combo filler (require calibrated `model_p >= side_ask + 0.03`).
