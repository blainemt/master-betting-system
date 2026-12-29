# Wave15 W5 — Status honesty and E2E ready gate

**SYSTEM READY (offline rebuild completed) · TONIGHT EMPTY · 0 admitted legs · 0 paper tickets. PAPER / not placed.** No orders were created. System readiness describes pipeline completion; it does not establish ticket availability or calibrated confidence.

Rebuilt `python3 scripts/confident_picks_rebuild.py --date 2026-10-28` at 2026-10-28T20:42:02.462644+00:00. [W5 receipt](W5_rebuild.json) preserves this run; the [canonical board](../../cal89/confident_board_2026-10-28.json) may advance when neartip captures genuine confirmation. Databases were opened read-only, no snapshot append requested, no external API calls made. Rules unchanged. Cached Odds API remaining: 10258 at 2026-10-28T18:03:45.467770+00:00 (above 10,000; not freshly queried).

Cached scan: 4720 candidates, 31 Model ≥89% / ask ≤90¢ intersections, 28 numeric qualifiers, 0 admitted. Retained final board: 408 candidates; all 408 fail confirmed starter evidence. Other exclusions overlap: {"Bench or back-to-back prop excluded": 12, "Current/projected blowout: minutes-dependent leg excluded": 51, "Kalshi yes ask must be > 0 and <= 0.90": 304, "Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price)": 3, "Model probability must be >= 0.89 and <= 1": 303, "Prop requires a starter in the confirmed lineup": 408}. Missing confirmation is not asserted to be the sole blocker where another safety gate fails. Numeric qualification alone cannot establish admission.

Saved neartip observation: 2026-10-28T20:37:03.938669+00:00 — confirmed_in **0**, projected **580**, inserted **0**. These are saved row counts, not unique players or present watcher health. Projected evidence does not establish confirmation.

NHL tip times for October 28: PHI @ WSH: 04:30 PM PT; CGY @ EDM: 05:30 PM PT; NJ @ COL: 06:00 PM PT; TOR @ SEA: 07:00 PM PT. The shared status card calculates a countdown from cached event times at request time and labels tips already passed.

cal89: **NOT-READY** — retain the [W6 calibration verdict](../../cal89/W6_CALIBRATION_2026-10-28.md); ticket availability cannot establish calibration. The live card separately shows the latest saved cal89 verdict. Readiness must be rechecked against a newer canonical rebuild after genuine confirmed skaters arrive, with quotes revalidated before considering execution.

Home, Status, Placeable and HC now show saved NHL confirmation/projected counts and tip countdowns. The phrase “Waiting on confirmed skaters” is shown only if all numeric qualifiers in the saved board have only the confirmation rejection. TICKETS READY (PAPER) requires nonzero admitted and ticket counts. Status reads the newest valid cal89 or wave handoff rebuild (including W1’s Wave15 output), so confirmed admissions can flip the board. A fixture verifies EMPTY → TICKETS READY (PAPER). HC uses a newer canonical rebuild rather than displaying stale frozen tickets.

[HTTP and test receipt](W5_verification.json): curl /, /status, /placeable, /hc, /games and /unders all returned **200**. Shared readiness copy verified over HTTP on all four surfaces. **28 tests passed, 4 subtests passed**. App restarted twice to load Python UI modules, preserving its environment, and verified serving on :8787 afterward. No push, Kalshi order, or admission-rule change.

W1 reports the legacy watcher remains alive with old code loaded; its new cadence and Wave15 receipts need activation after the existing process exits. W5 did not start or replace the watcher. See [W1 handoff](W1_SUMMARY.md). [W2 expansion audit](W2_SUMMARY.md) found no admitted non-prop observations; no expansion or rule edits were needed.
