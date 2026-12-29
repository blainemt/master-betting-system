# Next NCAAB segments to test (ranked)

Written 2026-12-01, America/Los_Angeles. These are market/sample slices, not a second copy of Strategy Lab work. **Do not re-run NCAAB entry-point timing.** Exp 53 already found that every entry point (open / first-usable / last) lost to the ask after fees by **−2.5 to −4.8 pts** on 2026-11-01..11-27; waiting only avoids the 18–32c open book. That is settled enough. Do not spend Codex time on it.

All of the slices below still need **real pre-tip Kalshi asks** (see `KALSHI_ASK_CAPTURE_DESIGN.md`). Until that capture is running, every vs-ask cell is BLOCKED.

Rank, with why:

1. **Alt totals (then alt spreads).** This is the richest offered ladder (median 14 total strikes / 11 spread strikes per event in the Nov 28 last-ask file). coaching_pace is a total mechanism and should be scored on the offered alt totals, not on an unpriced synthetic grid. Official model−ask Brier was smallest on totals (+0.00647 in the rebuilt exposed replay) and worst on winners/spreads (~+0.022). First test: coaching_pace adj p vs ask on KXNCAAMBTOTAL alts (`PREREG_COACHING_PACE_TOTAL_ALTS.md`). Companion: same official/factor p vs KXNCAAMBSPREAD alts, but that is not the pace primary. Do not confuse this with Exp 48’s “hit minus ask” (the raw taker loses ~3 pts in every total/spread band). The question here is whether *our factor-adjusted model* beats the ask.

2. **Rest / travel / fatigue, as a priced residual.** Vs-actuals associations already exist and rest’s sign was opposite the original “rest helps” hypothesis. That is the most interesting unresolved factor result. Test on new T0 spread and winner asks only (`PREREG_FACTORS_VS_KALSHI_ASK.md`). Travel still has 21.9% missing miles; drop missing, do not zero-fill.

3. **Early-season / short-prior games (current 2026–27 window is this).** Features with short form/pace histories were dropped in the Nov 30 study, which shrinks n just when variance is highest. Official early/regular margin SD in the frozen calib is 15.72 vs 11.83. Slice the sealed ask sample by the less-experienced team’s prior-game count (0–2, 3–5, 6–8, 9+). This overlaps the already-preregistered shadow secondary test; do not invent a third early-season protocol — use this ranking as the scoring slice once n_ask>0 exists. Non-conference games mostly sit in this same November–December window; see #5 rather than a separate first look.

4. **First-half markets (KXNCAAMB1H / 1HSPREAD / 1HTOTAL).** Not in the main pregame parquet. Exp 54 (last candle, 11-01..11-27): thinner than full game (usable 16–24%) and more overpriced (hit−ask −3.1 to −4.9 pts; 70–85% band even worse). Worth a **factor** test only after capture exists and only for a mechanism that should appear in the first half (pace, maybe foul tendency). Do not treat Exp 54’s one “positive” 1H 0.90–0.93 cell as a lead; it was one of 32 cells and the neighbor band was −5.85.

5. **Non-conference (and, if n allows, a team-total cell last).** Non-conference is a schedule slice, not a new market: early-season quality gaps, travel, and short scouting history. Score it as a pre-declared subgroup of #1–#3 (same metrics, same sealed window), not as a standalone fishing expedition. **Team totals** (`KXNCAAMBTEAMTOTAL`) are last, not a top-four market: Exp 54 usable 7.5%, hit−ask −5.44 [−6.02, −4.95], only 63 games. Capture them so the cell is not missing, but do not prioritize compute until full-game alt totals and rest/travel are scored.

Hot streaks and matchup are in the factor prereg, not a separate segment rank. They ride on the same winner/spread/total asks as #1–#3.
