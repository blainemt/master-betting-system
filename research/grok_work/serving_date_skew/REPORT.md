# NBA train/serve date skew (Grok, 2026-11-11 ~06:30 PT, paper only)
Root cause: `features.load_games` dates each game by box `date[:10]` = UTC start date (7 PM ET tips are next UTC day). Training uses that convention throughout. `predict_daily.run` serves with `build3(until=<local slate date>)` and `make3(..., date=<local slate date>)`.
Effect on serving: (1) last night's evening games (UTC date = slate date) are excluded from history -> back-to-back teams lose their latest game; (2) rest_days is off by one -> every team on 1 day of rest is flagged back_to_back=1 and every true B2B team is shown 2-3 days rest.
Nov 11 slate (compare.py, base model means, no lab/vacated/blowout terms): 299 non-OUT players; back_to_back mismatched for 210 (serving 127 B2B flags vs UTC-consistent 83). Teams flagged B2B wrongly: CLE DEN GS HOU IND LAL MEM NO SA TOR WSH; true B2B shown rested: BOS MIL NY OKC ORL POR UTAH. Mean shifts: points mean|d| 0.17 (p90 0.44), PRA 0.25 (p90 0.81), reb 0.07, ast 0.04, 3s 0.02; ~40 players/market move >5%.
Pre-stated (at analysis time) skew criterion: >=10% of active players mismatched -> CONFIRMED (70%). Accuracy impact NOT yet tested.
Proposed fix (not applied; production code not ours): in predict_daily, serve each team with date=event['date'][:10] (UTC) and build3(until=max event UTC date); today's games are excluded by the completed filter. No leakage: only completed prior games enter.
Next: retro grade old vs UTC-consistent means on frozen panels Nov 5/6/7/10 (same lines, LL vs outcomes), then prospective Nov 11.

## Retro accuracy grade (2026-11-11 ~07:05 PT) — NULL
Frozen panels Nov 5/6/7/10 (n 5,145 sides, 24 games), current vs UTC-consistent serving means, each rescored through its market pmf.
- Pooled LL: old 0.5029, new 0.5033, market 0.4820. new−old +0.00046 (game-cluster CI −0.00103..+0.00227). New better on 2/4 dates.
- B2B-flag-changed rows (n 3,712): new−old +0.00069 (CI −0.00138..+0.00342).
- Pre-stated criterion (CI<0 AND ≥3/4 dates) FAIL. The fix is justified on consistency only; it does not measurably move accuracy, and market stays clearly best. Staleness is not a material source of prop error.
