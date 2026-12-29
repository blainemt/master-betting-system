# Wave22 W3 — confirm flip integration

Synthetic fixture only; all database writes target pytest temporary SQLite files.

Extended `tests/test_nhl_confirm_to_tickets.py::test_projected_confirm_handoff_writes_all_ticket_sizes` with hostile market mids of 0.12 and 0.98 and stale p=0.99. Each case starts with projected skaters, asserts zero admitted legs/tickets, appends explicit confirmed starter evidence, and exercises the real handoff, rebuild, and ticket dump. Both cases admit 28 legs and produce 2-, 3-, and 4-leg paper tickets. Repeat polling remains idempotent.

Every admitted leg retains the original fixture model probability and meets model >=89%, ask >0 and <=90c, and model-minus-ask <=15pp. Each rendered ticket row is compared with the original frozen p_model, independently of the probability normalizer. Neither mid nor stale p appears as Model %. The dump includes the model_p column and freshness checks still fail closed.

Validation: `python3 -m pytest -q tests/test_nhl_confirm_to_tickets.py tests/test_nhl_confirmed_lineup.py tests/test_confident_picks_rebuild.py tests/test_dump_confident_tickets.py` — 26 passed. `git diff --check` passed.

No production database writes, API calls, orders, NBA rule changes, or pushes. Odds API quota is unchanged by this offline test; remaining quota was not queried. Port 8787 was left untouched; socket creation is forbidden by the execution sandbox, preventing a health check.
