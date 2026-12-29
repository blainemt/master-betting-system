# Post-slate grading — 2026-12-26 (PT)

Run: `2026-12-28T08:20:05-08:00` PT (`grade_slate.py --date 2026-12-26 --no-summary`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 4`).
Paper only — no live bets, no DB access, no git-tracked source edits.

This slate was not graded by the Dec 27 morning post-slate run (no `POST_SLATE_2026-12-26.md` and no `grade_slate` row for Dec 26 before this run). Graded here as a catch-up together with Dec 27.

## Slate check & completion status

All **8 NBA games** on `2026-12-26` (PT) are `STATUS_FINAL`. **5 of 8** qualified as both clean blowout-minutes games and clean Q/DTD-mixture games.

| Event / matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|
| POR@WSH | 10:00 AM | WSH 123 – POR 113 (mgn +10) | — | — | no | 0 | NO | NO |
| CHA@ATL | 12:30 PM | ATL 107 – CHA 111 (mgn -4) | — | — | no | 0 | NO | NO |
| IND@UTAH | 2:00 PM | UTAH 114 – IND 118 (mgn -4) | — | — | no | 354 | NO | NO |
| NO@BKN | 3:00 PM | BKN 113 – NO 110 (mgn +3) | -2.5 / 222.5 | 14.1 | yes / yes | 428 | YES | YES |
| TOR@ORL | 4:00 PM | ORL 94 – TOR 84 (mgn +10) | -4.5 / 215.5 | 8.4 | yes / yes | 432 | YES | YES |
| DET@CHI | 5:00 PM | CHI 106 – DET 115 (mgn -9) | +4.5 / 225.5 | 10.2 | yes / yes | 394 | YES | YES |
| PHX@DAL | 5:00 PM | DAL 117 – PHX 109 (mgn +8) | -2.5 / 220.5 | 10.2 | yes / yes | 430 | YES | YES |
| MEM@LAC | 7:30 PM | LAC 100 – MEM 122 (mgn -22) | +9.5 / 221.5 | 10.9 | yes / yes | 426 | YES | YES |

- First `log_pregame.py` run on Dec 26 was `12:52 PM PT`, after POR@WSH (10:00 AM) and CHA@ATL (12:30 PM) had tipped. IND@UTAH (2:00 PM) has ladder legs but no confirmed starters and no T-30/T-5 injury coverage, so it is not clean. Same schedule gap pattern as the Dec 25 matinées.
- Ladder rows graded by the script: **2,464** hit/miss rows, **0 DNP**. Scorecard filter (hit present and `0 < ask < 1`): **2,443** legs; **21** ungraded because ask = 1.00.
- Starter mismatches on logged lineups: **4**, all in IND@UTAH (Kelly Oubre Jr. and Brice Sensabaugh started but were logged bench; Jalen Slawson and Jusuf Nurkic logged starters but did not start; Nurkic did not play).
- Blowout: **MEM@LAC** finished home margin -22 (MEM 122, LAC 100). It still counts as clean because the clean flag is coverage, not competitiveness.
- **4 Kalshi-vs-box mismatches**, both sides of two rebound markets in DET@CHI:
  - Matas Buzelis `KXNBAREB-26DEC26DETCHI-CHIMBUZELIS14-8` (8+ rebounds): ESPN box **8 REB**, Kalshi result **no**.
  - Josh Giddey `KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-8` (8+ rebounds): ESPN box **7 REB**, Kalshi result **yes**.
  - ESPN summary refetch matches the cached box (Buzelis 8, Giddey 7). CBS game log also lists Giddey with 7 rebounds on Dec 26 vs DET. Kalshi rules text says 8+ resolves Yes. Box grade kept; mismatch flagged, not rewritten.

## Injury-listed players (Dec 26)

`graded_injuries.jsonl`: **1,140 rows**, **71** consensus-latest players. **59 OUT -> 0 played**. **1 DTD -> 0 played** (MEM Lawson Lovering). **QUESTIONABLE: 2**, Lauri Markkanen played 37 min, Jusuf Nurkic did not play. **AVAILABLE: 9**, of which **6 played** and **3 did not**:

| Game | Team | Player | Latest consensus | Played | Box min |
|---|---|---|---|---|---|
| NO@BKN | NO | Bennedict Mathurin | AVAILABLE (14.1m) | NO | 0.0 |
| NO@BKN | NO | Karlo Matkovic | AVAILABLE (14.1m) | NO | 0.0 |
| PHX@DAL | DAL | Tarik Biberovic | AVAILABLE (10.2m) | NO | 0.0 |

No OUT player appeared. John Collins (DET) was not on the pre-tip injury log; he started and played **1.0 min**.

## Dec 26 single-slate ladder metrics (paper only, fee = `0.07*a*(1-a)`)

| Bucket | n | g | hit | ask | hit - ask | ROI (fee) |
|---|---|---|---|---|---|---|
| YES mid 40–60c | 205 | 6 | 0.483 | 0.499 | -0.016 | -0.064 |
| NO mid 40–60c | 212 | 6 | 0.486 | 0.498 | -0.012 | -0.057 |
| YES alt 70–85c | 147 | 6 | 0.796 | 0.771 | +0.025 | +0.017 |
| YES alt 85–95c | 124 | 6 | 0.879 | 0.899 | -0.020 | -0.029 |
| Low alt YES all (ask >= .85) | 136 | 6 | 0.882 | 0.906 | -0.023 CI[-0.061,+0.007] | -0.032 |
| — kept (`!drop_miss15`) | 97 | 6 | 0.907 | 0.914 | -0.007 CI[-0.057,+0.025] | -0.013 |
| — dropped (`drop_miss15`) | 39 | 6 | 0.821 | 0.885 | -0.065 CI[-0.125,-0.025] | -0.080 |
| — `lowalt_thr` kept / dropped | 94 / 36 | 6 | 0.904 / 0.806 | 0.916 / 0.884 | -0.012 / -0.079 | -0.018 / -0.097 |
| `model_below_ask` low alt YES kept / dropped | 15 / 108 | 6 | 0.933 / 0.870 | 0.894 / 0.900 | +0.039 / -0.030 | +0.036 / -0.040 |
| NO alt 70–85c | 195 | 6 | 0.841 | 0.773 | +0.068 CI[+0.016,+0.111] | +0.072 |
| NO alt 85–95c | 239 | 6 | 0.891 | 0.902 | -0.011 | -0.018 |
| NO >=85c `trap_gt15` kept / dropped | 338 / 59 | 6 | 0.932 / 0.898 | 0.938 / 0.895 | -0.006 / +0.004 | -0.011 / -0.003 |
| NO 70–85c `trap_gt15` kept / dropped | 50 / 145 | 6 | 0.860 / 0.835 | 0.797 / 0.764 | +0.063 / +0.070 | +0.064 / +0.074 |

- `blend40` on low alt YES (n=123, g=6): cal Brier `0.1060` / LL `0.3642` vs blend40 Brier `0.1063` / LL `0.3703` (blend slightly worse; Brier diff `+0.00036 CI[-0.0034,+0.0047]`).
- Mid calibration: YES cal Brier `0.2462` vs ask `0.2479`; NO cal Brier `0.2474` vs ask `0.2488`. Both close to the ask, neither a clear edge.
- `raw_model_p - ask >= 10pt`: n=118, hit rate `0.449` vs mean ask `0.389`. Not an actionable result on one slate, and many of the largest gaps are longshot NO/YES tails with high prior miss rates.

## Notable high-rated misses (ask >= 0.85): 45 (16 YES / 29 NO)

| Game | Player | Leg | Actual (min / proj / delta) | Ask / Cal / Raw | Prior miss | Flags | Why / rule |
|---|---|---|---|---|---|---|---|
| DET@CHI | John Collins | REB YES 2 | 0 (1.0m / 26.5m / **-25.5m**) | 0.98 / — / 0.956 | 13.3% (30) | none | Left-ankle sprain <30 seconds after tip (landed on Nic Claxton's foot); ruled out before Q2. Pregame injury/minutes filters could not see this. |
| DET@CHI | John Collins | REB YES 4 | 0 (1.0m / 26.5m) | 0.85 / 0.834 / 0.723 | 30.0% (30) | drop15, trap | Same early exit. This higher threshold was already flagged by the 15% miss-rate filters. |
| NO@BKN | Saddiq Bey | REB NO 8 | 8 (25m / 27.3m) | 0.99 / 0.979 / 0.906 | 6.3% (32) | none | Landed exactly on the NO threshold. |
| DET@CHI | Matas Buzelis | AST NO 6 | 6 (27m / 27.8m) | 0.98 | 0.0% (30) | none | Exact-threshold NO. |
| IND@UTAH | Pascal Siakam | AST NO 8 | 8 (34m / 30.9m / +3.1m) | 0.98 | 3.5% (29) | none | Exact-threshold NO in a close game. |
| DET@CHI | Nic Claxton | PTS NO 15; REB NO 10 | 18 PTS, 15 REB (35m / 22.1m / **+12.9m**) | 0.89; 0.87 | 15.0%; 0.0% | none | Minutes spike after Collins exited; backup/role minutes redistribution. A teammate early-exit is in-game, not a pregame flag. |
| TOR@ORL | Nikola Vučević | REB NO 12 | 12 (28m / **18.6m** / +9.4m) | 0.90 / 0.904 / 0.934 | 0.0% | none | Projection minutes far below actual. |
| NO@BKN | Jalen Green | REB YES 2; AST YES 2 | 1 REB, 0 AST (19m / 30.0m / **-11.0m**) | 0.88 | 10.3%; 27.6% | AST caught by drop15/trap | Minutes shortfall. |
| PHX@DAL | Dejounte Murray | AST YES 2 | 1 (22m / 26.2m) | 0.91 | 17.7% | drop15, trap | Caught by the YES miss-rate filters. |
| DET@CHI | Matas Buzelis | REB NO 8 | box 8 | 0.85 | 10.0% | none | **Kalshi settled NO as a win** (see mismatch). Box grade marks this a miss. |

Of 16 YES ask>=0.85 misses, **7** were flagged by `drop_miss15` / trap. Of 29 NO ask>=0.85 misses, **6** were flagged by trap. Exact-threshold NO tails and minutes shocks remain the main unflagged misses.

## Gate

Dec 26 adds **+5** clean blowout and **+5** clean Q/DTD games. See `summary.md` addendum for the cumulative count. Not a verified actionable edge.
