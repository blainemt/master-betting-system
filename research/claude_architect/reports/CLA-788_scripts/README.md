# CLA-788 scripts

All analysis was run as inline `jq` 1.6+ (`erf` available). `python3` needed approval in this runner, so `lsr788_shadow.py` is **unexecuted**. No SQLite database or -wal/-shm file was opened. No Dec 27+ outcome was read: inputs are CLA-725 `legs725.jsonl` (tracker, Dec 3–26), CLA-754 `gl754.jsonl` (graded games, Pacific date ≤ Dec 26) and CLA-594 `nfl_lines_v2.jsonl` (paths, used only for games in gl754).

## Files

- `bl788.jsonl`: 55,048 walk-forward booster legs (5 sports × 4 tail types × k ∈ {1.28, 1.5, 1.75, 2.0}). Fields: `sp, d, ev, k, typ` (tot_over_no, tot_under_no, mar_home_no, mar_away_no), `sig` (walk-forward SD from strictly earlier dates, ≥ 40 prior games), `S` (strike set from the open, rounded to .5), `Sc` (same-k strike from the close = the X2 swap target), `pb` (Φ at open), `pn` (Φ at close), `y` (NO wins at S), `ysw` (NO wins at Sc), `psw`, `mv` (line move toward the strike). NHL has no margin rows (puck line ±1.5).
- `multiple_testing_ledger.jsonl`: 8 families, 103 cells.
- `lsr788_shadow.py`: shadow scorer prototype (unexecuted).

## Programs (abridged; full text in the report session)

1. **bl788 build:** `jq -s -c` over gl754: sort by date, `reduce (group_by(.d)[])` with per-sport state `{n, ss, nm, sm}`. For each day, emit legs using the state **before** the day, then add that day's squared close residuals `(T − tc)²` and `(M + shc)²`. Φ(x) = 0.5·(1 + erf(x/√2)). Over strike = floor(open + kσ) + 0.5; under strike = ceil(open − kσ) − 0.5.
2. **X2 policy:** `yx = y if pn ≥ 0.90 else ysw`. Date-clustered SE: `sqrt(Σ_date (Σ (f − mean))²) / N`.
3. **NFL realistic leads:** join gl754 NFL rows to `nfl_lines_v2` paths by `ev`. The build line at lead L is the last path point with `hours ≥ L`, at L ∈ {24, 8, 3, 1}. σ is walk-forward over NFL dates.
4. **Tracker class split:** class = NBA YES floor / NBA NO ceiling / NHL NO ceiling / NCAAB total yes,no / NCAAB spread yes,no. Per date: hit(mL ≥ 0.90 set) − hit(mF ≥ 0.90 set), with ≥ 5 legs in each set.
5. **Walk-forward recalibration:** key = class × bin(mL) at 0.93/0.96/0.98. Offset = prior-date mean(y − mL), weight n/(n + 300), cap 0.995. Scored from the 6th date.
6. **Slates:** per date, NBA+NHL legs ≥ 0.90, greedy by price, ≤ 2 per game, one per player (ticker token 3 with trailing digits stripped). 16-leg (Dabble-style) and 6-leg NBA YES tickets.

## Check values

- bl788 rows 55,048. At k = 1.5: NBA 404 games, NCAAB 1,956, NCAAF 189, NFL 756, NHL 271.
- At k = 1.5, ALL totals: hitP0 0.930, hitX2 0.938, z 7.05. ALL margins: 0.923 → 0.933, z 7.51.
- NFL lead 24 h: 22 margin and 8 total swaps of 1,512 each.
- Tracker WF recalibration Brier (ALL, 5,710 legs): mF 0.07285, mL 0.05874, cal 0.05880.
