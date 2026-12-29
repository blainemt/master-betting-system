# Post-slate grading — 2026-12-27 (PT)

Run: `2026-12-28T08:20:34-08:00` PT (`grade_slate.py --date 2026-12-27`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 0`).
Paper only — no live bets, no DB access, no git-tracked source edits.

## Slate check & completion status

All **12 NBA games** on `2026-12-27` (PT) are `STATUS_FINAL`. **11 of 12** qualified as both clean blowout-minutes games and clean Q/DTD-mixture games. **0 starter mismatches**.

| Matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|
| OKC@HOU | 12:30 PM | HOU 102 – OKC 119 (mgn -17) | — | — | no | 0 | NO | NO |
| WSH@CLE | 3:00 PM | CLE 123 – WSH 104 (mgn +19) | -10.5 / 227.5 | 12.9 | yes / yes | 340 | YES | YES |
| CHA@MIA | 3:00 PM | MIA 123 – CHA 129 (mgn -6) | -10.5 / 216.5 | 12.9 | yes / yes | 312 | YES | YES |
| BKN@NY | 3:00 PM | NY 115 – BKN 106 (mgn +9) | -10.5 / 212.5 | 12.9 | yes / yes | 362 | YES | YES |
| MIL@ORL | 3:00 PM | ORL 113 – MIL 92 (mgn +21) | -8.5 / 222.5 | 12.9 | yes / yes | 380 | YES | YES |
| UTAH@SAC | 3:00 PM | SAC 117 – UTAH 122 (mgn -5) | +3.5 / 234.5 | 12.9 | yes / yes | 372 | YES | YES |
| POR@DET | 4:00 PM | DET 104 – POR 97 (mgn +7) | -1.5 / 219.5 | 5.9 | yes / yes | 362 | YES | YES |
| ATL@SA | 4:00 PM | SA 132 – ATL 96 (mgn +36) | -5.5 / 218.5 | 5.9 | yes / yes | 388 | YES | YES |
| IND@DEN | 5:00 PM | DEN 125 – IND 102 (mgn +23) | -12.5 / 231.5 | 9.1 | yes / yes | 366 | YES | YES |
| MIN@GS | 5:30 PM | GS 105 – MIN 104 (mgn +1) | -1.5 / 229.5 | 9.1 | yes / yes | 340 | YES | YES |
| PHI@LAC | 6:00 PM | LAC 117 – PHI 119 (mgn -2) | +11.5 / 221.5 | 10.2 | yes / yes | 406 | YES | YES |
| MEM@LAL | 6:00 PM | LAL 110 – MEM 98 (mgn +12) | -1.5 / 223.5 | 10.2 | yes / yes | 364 | YES | YES |

- First logger run `12:49:50 PM PT` was after OKC@HOU tipped at 12:30 PM PT, so that game has 0 graded legs and is not clean.
- Script counts: **4,096** ladder legs, **3,992** hit/miss, **104 DNP**, **0** Kalshi-vs-box mismatches. Scorecard filter: **3,990** legs, **2** ungraded (ask = 1.00).
- Blowouts at |margin| >= 20: MIL@ORL +21, ATL@SA +36, IND@DEN +23.
- DNP voids (104 legs): PHI LeBron James 34 (OUT all day, stale `proj_min` 33.0), LAC Brandon Ingram 34 (OUT, stale `proj_min` 29.4), LAC Baba Miller 22 (Q then OUT, `proj_min` 15.9), MEM Kris Murray 14 (Q -> OUT by T-39, `proj_min` 24.4). DNP is excluded from hit rate. The stale minute projections on OUT stars are a logging issue, not graded misses.

## Injury-listed players (Dec 27)

Consensus latest: **128 players**. **113 OUT -> 0 played**. **1 DTD -> 0 played** (MEM Lawson Lovering). **AVAILABLE: 14**, **13 played**, **1 did not**: MIL Caris LeVert, AVAILABLE, 0.0 min. No OUT player appeared.

## Empty-book quotes (data bug, not a price)

**34** graded Dec 27 legs have `yes_ask` and `no_ask` both about 0.98, bids 0.02, and `last_price` 0. Both sides cannot be 98c. These are empty/placeholder books on Nate Ament, Svi Mykhailiuk, Tre Johnson, and Will Riley (points/assists alts). They are inside the official `ask >= 0.85` buckets: 17 of those legs missed and 17 hit, because YES and NO of the same strike are both marked ~0.98.

Official low-alt YES (includes them): all n=272 hit=0.882 ask=0.913 (-0.031); dropped n=90 hit=0.733.
Excluding the 34 wide quotes: low-alt YES all n=255 hit=0.918 ask=0.909 (+0.009 CI[-0.030,+0.047] roi=+0.004); kept unchanged n=182 hit=0.956 ask=0.918 (+0.038 CI[+0.004,+0.067] roi=+0.036); dropped n=73 hit=0.822 ask=0.885 (-0.063).
The >=15% miss-rate drop already removed the wide YES legs from the kept set. Do not treat the official "all" or "dropped" low-alt YES rates as clean until these quotes are excluded. Grader source was not edited.

## Dec 27 single-slate ladder metrics (official grader, includes the 34 empty-book legs)

| Bucket | n | g | hit | ask | hit - ask | ROI (fee) |
|---|---|---|---|---|---|---|
| YES mid 40–60c | 340 | 11 | 0.488 | 0.495 | -0.006 | -0.046 |
| NO mid 40–60c | 338 | 11 | 0.462 | 0.500 | -0.039 | -0.108 |
| YES alt 70–85c | 253 | 11 | 0.810 | 0.770 | +0.040 | +0.036 |
| YES alt 85–95c | 232 | 11 | 0.910 | 0.902 | +0.008 | +0.002 |
| Low alt YES all | 272 | 11 | 0.882 | 0.913 | -0.031 CI[-0.077,+0.018] | -0.040 |
| — kept (`!drop_miss15`) | 182 | 11 | 0.956 | 0.918 | +0.038 CI[+0.004,+0.067] | +0.036 |
| — dropped | 90 | 11 | 0.733 | 0.904 | -0.170 | -0.194 |
| — `lowalt_thr` kept / dropped | 162 / 74 | 11 | 0.963 / 0.784 | 0.920 / 0.900 | +0.043 / -0.116 | +0.041 / -0.135 |
| `model_below_ask` low alt YES kept / dropped | 22 / 226 | 8 / 11 | 1.000 / 0.867 | 0.899 / 0.911 | +0.101 / -0.043 | +0.105 / -0.053 |
| NO alt 70–85c | 333 | 11 | 0.787 | 0.777 | +0.010 | -0.002 |
| NO alt 85–95c | 380 | 11 | 0.879 | 0.903 | -0.024 | -0.033 |
| NO >=85c trap kept / dropped | 502 / 83 | 11 | 0.914 / 0.771 | 0.935 / 0.899 | -0.020 / -0.128 CI[-0.251,-0.005] | -0.026 / -0.148 |

- `blend40` (n=248, g=11): cal Brier `0.1007` / LL `0.3387` vs blend40 Brier `0.0875` / LL `0.3034`. Blend better on this slate (Brier diff `-0.0132 CI[-0.0319,+0.0028]`), CI still crosses 0. Raw Brier `0.0804` was better still.
- Mid: YES cal Brier `0.2479` vs ask `0.2483`; NO cal Brier `0.2495` vs ask `0.2494`. NO mid hit only 46.2%.
- `raw_model_p - ask >= 10pt`: n=269, hit `0.435` vs mean ask `0.414`.

## Notable high-rated misses (ask >= 0.85), excluding the 34 empty-book legs: 77 (21 YES / 56 NO)

| Game | Player | Leg | Actual (min / proj / delta) | Ask | Prior miss | Flags | Why / rule |
|---|---|---|---|---|---|---|---|
| MIL@ORL | Kevin Porter Jr. | 3PT NO 4 (also NO 3) | 4 (24m / 18.5m / +5.5m) | 0.99 | 0.0% | none | Exact threshold plus extra minutes. Blowout +21 did not cut his minutes. |
| MIL@ORL | Wendell Carter Jr. | AST NO 6 | 6 (28m / 30.7m) | 0.99 | 0.0% | none | Exact-threshold NO. |
| PHI@LAC | Brook Lopez | 3PT NO 5 (also NO 4) | 6 (35m / 23.5m / **+11.5m**) | 0.98 | 6.9% | none | Large minutes jump; also REB NO 8 and PTS NO 20 missed. |
| PHI@LAC | Kobe Sanders | 3PT NO 5 | 5 (29m / 19.3m / **+9.7m**) | 0.98 | 3.6% | none | Minutes jump, exact 3PT threshold. |
| IND@DEN | Kris Dunn | REB NO 8 | 8 (26m / 21.1m / +4.9m) | 0.98 | 0.0% | none | Exact-threshold NO. |
| MIN@GS | Stephen Curry | REB NO 8 | 8 (32m / 29.1m) | 0.97 | 11.1% | none | Exact threshold. |
| ATL@SA | Nickeil Alexander-Walker | PTS YES 15; REB YES 2 | 7 PTS, 1 REB (26m / 32.3m / **-6.3m**) | 0.86 | 13.8%; 3.5% | none | 36-point blowout, minutes cut. Blowout-minutes mixture is the relevant unpromoted test. |
| IND@DEN | Andrew Nembhard | PTS YES 10; 3PT YES 1 | 2 PTS, 0 3PM (26m / 32.2m / -6.2m) | 0.85 | 26.9%; 19.2% | drop15, trap | Caught. 23-point game. |
| IND@DEN | Nikola Jokić | REB YES 8 | 7 (30m / 34.9m / -4.9m) | 0.85 | 31.0% | drop15, trap | Caught. |
| BKN@NY | Trey Murphy III | 3PT YES 1 | 0 (26m / 33.7m / -7.7m) | 0.92 | 0.0% | none | Minutes shortfall, not flagged. |
| ATL@SA | Zuby Ejiofor | REB NO 8 | 10 (29m / 17.7m / **+11.3m**) | 0.85 | 13.0% | none | Bench rebound spike vs low minute projection, in a 36-point game. |

Of the 21 real YES ask>=0.85 misses, **13** were flagged by `drop15`/trap. Of the 56 real NO ask>=0.85 misses, **13** were flagged by trap. Exact-threshold NO misses and minutes spikes are mostly unflagged. The 17 empty-book misses (11 YES / 6 NO) are excluded from these counts.

## Gate

Dec 27 adds **+11** clean blowout and **+11** clean Q/DTD games. No verified actionable edge on the full forward sample. The kept low-alt YES slice is positive on Dec 27, but the cumulative CI cannot be recomputed because Dec 17–23 graded logs are missing (see summary addendum).
