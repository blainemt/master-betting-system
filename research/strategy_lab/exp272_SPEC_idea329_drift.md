# Exp 272 SPEC — IDEA-329: CBB season-to-date drift re-center on far NO total rungs (exploratory; retro IN-SAMPLE + forward on the Exp 270 ledger) — hash-locked 6:08 PM PT Dec 9 2026, before any run
Claimed 272 via claim_exp.py at 6:07 PM PT. Paper only, read-only. Exp 270 files are READ ONLY (frozen.jsonl); nothing in exp270_forward/ is written.
## Drift
drift(d) = mean over season-2027 (2026-27) final games in data/cbb/games.parquet with game_day < d of (home_score + away_score - close total), close = data/cbb/closing_lines.parquet total (season 2027, one row per game, DraftKings). Requires >= 200 games; else no tag.
## Legs and tag
Legs = NO side of far rungs (|X - T_fit| >= 8) of Kalshi CBB total ladders, exactly as Exp 267/270 (ask = 1 - yb, 0 < bid < ask < 1, 0.03 < mid < 0.97, e = y - ask - .07*ask*(1-ask), y Kalshi settlement only, None never void). TOWARD = sign(X - T_fit) == sign(drift(d)); AWAY otherwise (drift == 0: untagged).
## Cells
PRIMARY = AWAY minus TOWARD mean e, game-cluster CI. Side-specific: above-T NO (under cushions) e by tag; below-T NO (longshot unders) e by tag; within-tail slope of e on drift (game bootstrap). Stated before data: if drift keeps one sign, AWAY = one tail and TOWARD = the other every day, so the primary becomes "below-T NO minus above-T NO" (a price-structure contrast, not a drift effect); only the within-tail cells test drift.
Retro: Exp 267 ladders (exp267_data/ladders.json, Dec 1-9; settled via the shared cache) = IN-SAMPLE (scout #265's side note used these seasons). Forward: tip dates >= 2026-12-10 from exp270_forward/frozen.jsonl (latest pre-tip run per event). Keep only if the forward primary CI lower > 0 at one look: >= 14 tip dates AND >= 150 games (with both drift signs present >= 3 dates each, else report "not testable" for within-tail cells). KILL if forward point <= 0.
Cells: retro primary 1 + tails x tag 4 + within-tail slope 2 = 7; forward 7 at the look.
