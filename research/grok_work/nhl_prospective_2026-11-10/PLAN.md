# NHL fresh-vs-stale totals — prospective freeze (Nov 10, 2026)

Frozen ~8:25 AM PT by `freeze.py` → `frozen.json` (sha256 018a01f0186e651e5551689f1e4528530c0001dd2b5dafb2d5281241a1974232). Kalshi KXNHLTOTAL capture batch 377ac75d…, observed 8:15 AM PT. History check FRESH, 35 finals appended.

- **Primary set:** the 7 Nov 10 PT games (TOR–COL, MTL–MIN, OTT–WSH, CBJ–FLA, STL–DET, WPG–NJD, LAK–NSH), 63 over-k.5 contracts.
- **Secondary set:** 6 Nov 11 PT games, 54 contracts. Their "fresh" arm is missing the Nov 10 results, so report them separately.
- **What's in it:** model P(over), stale vs fresh, and the Kalshi two-sided mid, which is (yes ask + 1 − no ask)/2.
- **Shifts are small:** the mean |fresh − stale| is 0.64 pt, so one night has very little power.
- **Grading, after finals:** log loss and Brier per arm, plus game-clustered means. ESPN finals already count a shootout as one goal, which matches the Kalshi rules.
- **Success:** fresh < stale AND fresh < market on log loss. Otherwise, record a null. No promotion on one night.

## RESULT (graded 2026-11-11 ~07:40 PT, grade.py → grade.json) — NULL
Primary Nov 10 set, 63 contracts / 7 games (master.db finals). Game-weighted LL: stale 0.4151, fresh 0.4216, market 0.3973 (Brier .1369/.1396/.1293). fresh−stale +0.0065 (CI +0.0022..+0.0112, fresh WORSE); fresh−market CI +0.013..+0.034. Criterion FAIL. Secondary Nov 11 set awaits finals (report separately).

## SECONDARY RESULT (graded 2026-11-11 ~22:08 PT, grade_secondary.py → grade_secondary.json)
Nov 11 PT set, 54 contracts / 6 games, ESPN finals (master.db had 2 games not yet marked final). LL stale 0.3939 / fresh 0.3862 / mkt 0.3937. fresh−stale CI −0.0155..−0.0008 (fresh better); fresh−mkt CI −0.024..+0.007 (n.s.). Point criterion passes, but 6 games, the market benchmark is a quote from ~33h before puck drop (weak), and the primary Nov 10 set went the other way. Overall: no reliable fresh-history edge for NHL totals.
