DATA: the attached file kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz (SHA-256 1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28, 50,022 rows). Before anything else, copy it into outputs/lane26b/data/, run sha256sum and print the hash. If it does not match, STOP and report.
Columns: date, sport, game, player, team, stat_family, leg_type, kalshi_ticker (it encodes the line), side, bid, ask (dollars, 0.85-0.95), quote_minutes_before_start (every quote is pregame), outcome_hit (1/0).
This is public Kalshi market data only: no account, ticket, stake or order data.

RULES (all required):
- Entry price = ask. Taker fee = 0.07*P*(1-P) per contract, P = ask. Profit per $1 contract = hit - ask - fee.
- Use only prices from before the start (every row qualifies). Never use a later row to pick an earlier one.
- Date splits: train = dates <= 2026-09-30, test = 2026-10-01..2026-11-30, holdout = 2026-12-01..2026-12-26. Choose rules on train only; report all three splits.
- Standard errors: cluster by game and by date and report the LARGER one. Give t-stats.
- Count every variant you try in a ledger table (variant id, rule, n, mean, t, split). Report all of them, not just the best.
- These dates have all been used in earlier research. Results can only KILL an idea or NOMINATE it for a forward paper test on new games. Say so in the first line of your report.
- No network fetches, no git push, no PRs, no new computers. Work only in outputs/lane26b/. Commit locally when done.
- Deliverables: a script, a test file, report.md with the ledger and verdict (KILL / NOMINATE-FOR-FORWARD-PAPER), and a short summary in chat.

JOB (lane 26b, dominant-side alt lines): for game legs (leg_type game_team / game_total, families ML/Spread/Total), define each game's dominant side from Kalshi itself: the team whose ML ask is highest in that game at that quote time (no ML row means skip the game). Test whether 85-95c Spread/alt-line legs on the dominant team beat the same price band on the non-dominant team, and whether Total NO legs differ. Break down by sport and by ask band (0.85-0.89, 0.90-0.95). Main metric: mean profit per $1 contract after the fee.
