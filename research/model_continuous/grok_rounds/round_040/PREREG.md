# Round 040 PREREG — 500x/1000x pairs re-run without small slates and with equal weight per date; top-line pairs with both rungs <= .93 at 500x; pregame closing-total quiet-night signal for pair cashing (paper)
Written Dec 16 2026 ~2:30 AM PT, before any round-040 build, score or signal-vs-outcome comparison. Before writing, only coverage was checked: tq040.py found a pregame DraftKings total (ESPN game captures in data/game_lines.db, last capture before tip, median 1.2 h before) for 325 of 354 eligible games; 37 of 50 dates have >= 4 eligible games; one free ESPN summary fetch (plain curl, 200) confirmed the pickcenter DraftKings total is available for past games. Paper only: no quotes, previews, orders, sells or messages; no recorder or capture touched or restarted; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored. Exposed data only (Oct 21 – Dec 14). Weak results are selection problems to solve, not evidence that big parlays don't work.

## Part A — tickets (SMOOTH+KINK band and pay, as rounds 037–039)
- **Dates: only slates with >= 4 eligible games.** 200 draws per date, 30 attempts, main seed 40, seeds 4001–4005.
- **Per-date cap:** each date gets equal weight. Primary statistic = mean over dates of that date's mean paired $1 diff (both built); date bootstrap 2,000 (seed 4039). Ticket-weighted mean reported as secondary.
- Arms (3-game): BASE (tier-1-first), PAIR (all pairs first), PAIRTOP93 (pairs first only for players whose role is TOP and both rungs <= .93; everything else tier-1-first).
- Jobs: 3-game 500x [400, 640]: BASE, PAIR, PAIRTOP93; 3-game 1000x [800, 1280]: BASE, PAIR.
Primary (3): 500x PAIR − BASE; 1000x PAIR − BASE; 500x PAIRTOP93 − BASE. EMPTY if < 500 matched tickets or < 3 hit dates across both arms; else SUPPORTED / REFUTED / INCONCLUSIVE by CI. Seeds SIGN-STABLE >= 4/5. Leave-one-date-out, top-date share.
Secondary: 500x PAIRTOP93 − PAIR; ticket-weighted versions; R_adj per arm.

## Part C — pregame quiet-night signal (closing total)
- TQ = last DraftKings NHL total captured before tip minus devigged P(under) (tq040.py). Lower TQ = quieter expected game.
- Pair-cash ratio PR_g = Σ both-cash / Σ (ask_P × ask_A) over the game's same-player PTS+AST NO pairs (as round 039).
- **Primary:** Spearman ρ(TQ, PR_g) over games with TQ and >= 3 pairs; date-clustered bootstrap 2,000 (seed 4041). SIGNAL if CI excludes 0 (expected ρ < 0). Also PR in the bottom-TQ third vs the rest, ratio with CI; and line 5.5 vs 6.5.
- Secondary: slate-level mean TQ vs PR_d (Spearman, CI); ρ(TQ, actual goals) as a validity check of the line; sensitivity filling missing games with the ESPN summary pickcenter DraftKings total (free plain curl; the line ESPN shows after the game, so close-ish).
- Secondary ticket test: QPAIR = 3-game 500x pairs-first with the 3 games drawn only from the date's games with TQ at or below the date median (needs >= 3 such games with TQ); compared with PAIR by date-equal mean $1 P&L (dates where both exist), date bootstrap.

## Not a promotion
Exposed only. No live ticket change regardless of result.
