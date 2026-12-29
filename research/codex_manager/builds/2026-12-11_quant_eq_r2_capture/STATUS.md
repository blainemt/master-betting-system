# quant_eq_r2 capture — STATUS

## 2026-12-16 ~12:25 AM PT — settlement join + CSV converter built (counts only, NO look)
Built `join_settlement.py` (Grok Bot). For each archived leg (contract x side) it takes the addendum-A1 decision row (last archived
snapshot >= 3 min before tip), joins the Kalshi market settlement, and writes `joined/<date>.csv` (date, sport, market, ticker, side,
ask, model_p_asof, outcome + extras: settle_status, settled_at, expiration_value, decision_at, tip_at, mins_before_tip, ...).
`outcome` = Kalshi market result yes/no/void (scalar->void), not side-relative. Sources: forward_tracker/results.jsonl (read-only),
then this folder's append-only `settlements.jsonl`, then free public Kalshi GET per event. No paid APIs. Stdout = counts only; nobody
computed or viewed hit rates, Brier, ROI or outcome-vs-p. Frozen files (asof_archiver.py sha OK, capture.py, prereg) untouched.

First run: 3,412 legs (12-12: 2,100; 12-13: 1,228; 12-15: 84; 12-14 lost in the box restore), all 3,412 settled, 0 unsettled,
0 unmatched; every settled leg has a Kalshi expiration_value cached.

## Remaining before the first look
1. **Converter to score_forward.py schema** (2026-12-10_quant_eq_r2/score_forward.py) is NOT done yet. Gaps to settle *without reading outcomes*:
   - Decision-time rule conflict: score_forward requires decision >= 30 min before tip; addendum A1 fixes the decision row at the last
     snapshot >= 3 min. 3,388 legs have a >= 30 min snapshot, 24 have only < 30 min snapshots. This needs a written (pre-look) addendum
     picking one rule.
   - Field mapping: market_type `team_total_alt` -> `team_total`, `nhl_spread` -> `game_spread`; threshold/main_threshold/main_line_asof_at;
     event_id; quote_side; settled_y (side-relative); settlement_status=binary; settle_available_at (from settled_at);
     team_score (from expiration_value, needs a check that it is the team count); NHL spread needs home_team/away_team/home_handicap and
     home/away scores (Kalshi spread contracts are "TEAM wins by over s", not a home handicap).
   - score_forward scope filters: NBA rows before 2026-12-18 and NCAAB team-total rows before 2026-12-17 are excluded (overlap windows),
     main_threshold must be a half-integer (incumbent k* is an interpolated real), so most current rows may be ineligible.
2. **Ledger registration** of the look (manifest frozen from settled STATUS only) and commit, before any outcome scoring.
3. **Gate**: preregistered sample-size gate must pass; then one scored look.
