# Round 054 preregistration (paper only)
Written Dec 16 2026 ~4:45 AM PT, after read-only data checks and before any round 054 scoring or build. Ledger read first (as of 1fb8865c7). NHL in-sample branches stay parked. No messages, no live quote/preview/order, no process started or restarted. Nothing on Dec 15 or later scored; no frozen rule scored.

## T1 — L29 capture check (read-only)
List, from file mtimes, logs and capture contents: whether near-tip NBA prop asks exist for Dec 13–16 in the quote-time log, overconf_fwd, forward tracker; what overconf_fwd plans for Dec 16. No process touched.

## T2 — L28 NBA shortfall by ask age and threes rung (descriptive)
round_017/rows_exposed.csv, NBA points and threes NO, ask .80–.97, Oct 20 – Dec 14.
- Ask age: age_h bins ≤ 0.5 h, 0.5–2 h, 2–4 h, > 4 h before tip (also the win column).
- Threes rung: k = 3, 4, 5, 6+.
- Points rung: k 16–20, 21–25, 26–30, 31+.
Hit − ask in pp, game-clustered bootstrap 95% CI (2000), and halves (split Nov 17).
Timing reading if the shortfall concentrates in older asks; pricing reading if it is similar across ages and concentrated in particular rungs.

## T3 — L28 OXWOEE shape: single-game NBA all-NO stacks including assists and rebounds
Data check found: quote-time log has pregame NBA assists and rebounds asks (Dec 3–13, within 6 h of tip); overconf_fwd forward_grades.jsonl has settled Kalshi results by capture id → ticker. Join by ticker.
Pool: KXNBAPTS, KXNBA3PT, KXNBAAST, KXNBAREB NO side; for each ticker take the last snapshot with 0 < minutes_to_tip ≤ 360; NO ask .80–.97; graded result yes/no (scalar/void dropped). Low rungs dropped: points k ≤ 15, threes k ≤ 2 (assists/rebounds kept as listed, since OXWOEE's assists lines were 6+ to 14+; report assists/rebounds by rung).
Build: per NBA game with ≥ 8 eligible legs, 200 draws; random leg order, one leg per player per stat (a player may appear in several stats, as OXWOEE did); add until payout after markup is in band. Bands 10x, 20x (OXWOEE 20.6x, OT736F 21.3x), 50x; windows [8,13], [16,26], [40,64]. Markup: round 053 non-NHL fill fit ln M = 0.2165 + 0.00515·legs; adverse +1 se; no markup reference.
Arms: MIX = all four stats; PT3 = points + threes only (same games). Seeds 54 + 5401–5405.
Score R_adj with game-clustered bootstrap CI; battery: pricing, leave-one-game-out, top-game share, pass 158 (without top 2 games, top-game share), seeds, halves (split Dec 8), build rate, looks. Paired MIX − PT3 per game.

## T4 — L29 NCAAB alt spread/total NO parlays
Style fit: NO on an alt spread = the listed team does not win by more than the line; NO on an alt total over = game stays under a high total. Game-level, not player props, but it is "NO on a high alternate line". Treat as a partial fit and test at leg and parlay level.
Data: research/ncaab/capture/settled_last_pretip.parquet (last pre-tip quote, outcomes), Dec 1–14.
Pool: KXNCAAMBSPREAD and KXNCAAMBTOTAL, NO ask .80–.97. Alt = strike at least 6.5 away from the game's main line (strike whose YES mid is closest to .5) for spreads, and at least 10 points above the main total for totals.
Leg level: hit − ask by series. Parlay: slate-wide random NO parlays at 10x, 20x, 50x, one leg per game, same markup, seeds 54 + 5401–5405, game-clustered CI, full battery and pass 158.

## T5 — cash-out angle (read-only inventory)
Check non-protected files for intraday/live price paths of combo tickets or their legs (e.g. live_tracker/ot736f_study/candles_1m.json). Say whether a paper cash-out study is possible, and on which tickets/dates. No scoring of Dec 15.
