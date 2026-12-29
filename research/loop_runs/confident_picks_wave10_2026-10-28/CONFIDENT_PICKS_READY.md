# Confident picks — 2026-10-28 final checklist

**NOW: TONIGHT EMPTY — 0 admitted placeable legs, 0 confident paper tickets. No orders.**

**SYSTEM READY means the offline rebuild completed and admission gates are configured. It does not mean live service health, calibrated confidence, or executable quotes. Calibration remains NOT-READY.**

- [x] End-to-end dry run: `python3 scripts/confident_picks_rebuild.py --date 2026-10-28 --dry-run`.
- [x] Report refresh: `python3 scripts/confident_picks_rebuild.py --date 2026-10-28`. Generated 2026-10-28T19:12:51.413283+00:00. See [board](../../cal89/confident_board_2026-10-28.json).
- [x] No `--write-placeable`: admissions are zero; no empty snapshot append or frozen-row mutation.
- [x] HC 2–4-leg paper scan: zero tickets because zero legs fully admit. No synthetic tickets.
- [x] `/`, `/placeable`, `/status` direct render checks: SYSTEM READY (offline rebuild completed), TONIGHT EMPTY, admitted 0, paper tickets 0.
- [x] Focused regression suite: 10 passed.
- [x] W1 completion polled: [W1 summary](W1_SUMMARY.md) and [capture receipt](nhl_capture_receipt.json). Final recorder check still zero NHL lineup rows; no new rows required another rebuild. W1 owns the shared storage lock fix; W5 did not duplicate it.
- [ ] Live HTTP smoke passed: **blocked**. Ran `bash scripts/smoke_app.sh http://127.0.0.1:8787`; all 24 routes returned 000. Independent socket probe returns `PermissionError: [Errno 1] Operation not permitted`, including loopback connect and bind. This is no evidence that the app itself is down.
- [ ] :8787 verified healthy: **unverified from this sandbox**. Invoked only `RECORDER=0 KALSHI_REFRESH_LOOP=0 bash scripts/ensure_running.sh`; exit 0. No blind kill or alternate launcher. A healthy existing process is not reloaded by this helper; UI code changes need the operator's normal restart to take effect.
- [ ] Local commit: blocked by read-only `.git`; requested message `Wave10 W5: e2e rebuild + ready checklist`. No push.

## Algorithm and evidence blockers

346 frozen input rows were considered; none acquired new lineup evidence. The cached builder scored 4,489 candidates: 135 model ≥89%, 3,802 ask ≤90¢, 31 in both sets, 28 also within the ≤15 percentage-point disagreement gate, **0 fully admitted**. All 4,489 scored cached props fail confirmed-starter lineup admission. Other overlapping failures include 4,354 below model threshold, 687 invalid/expensive asks, 393 disagreement failures, 741 blowout exclusions, and 440 bench/back-to-back exclusions. Another 3,617 candidates have no cached model; 34 are listed Out. These are overlapping diagnostics, not disjoint totals. The final board combines frozen inputs with accepted/near-miss cached rows, so its exclusion totals differ from the full cached scan.

NHL has zero confirmed, projected or unknown production skater rows for all four games. W1's live retrieval failed DNS; historical fixture replay remains test evidence only. NBA's latest saved rows are projected; old confirmed rows do not establish tonight's roles. Even confirmed evidence cannot override probability, ask, disagreement, risk, correlation, joint-probability or EV gates.

[Wave10 backtest](../../cal89/W10_BACKTEST.md) remains NOT-READY: the archived pregame joint numeric slice is 19/22 wins (86.4%; descriptive Wilson 66.7%–95.3%), and full admission has n=0. [W4](W4_SUMMARY.md) records zero qualifying nights/observations/grades in the new live calibration archive. Neither supports a validated ≥89% claim.

## What Blaine must change

Restore network/DNS and use a runtime that permits loopback health checks, then have the recorder load W1's updated capture/storage code. Capture fresh, explicit confirmed skater/starter evidence before tip (existing T-15m/T-3m hooks), with dated raw receipts and exact event identities; projected lines or goalie confirmations cannot substitute. Refresh valid quote/model evidence through the established capture workflow, then rerun the dry rebuild. If admissions become positive, rerun with `--write-placeable` to append a new version and review resulting 2–4-leg paper tickets. If they remain zero, keep TONIGHT EMPTY.

For a calibrated confident product, accumulate and independently review timestamped multi-night observations and final grades under the unchanged gates. There is no demonstrated threshold change that makes this feasible tonight; lowering gates would define a different product and would not establish confidence. Restore writable Git metadata to create the requested local commit. Verify the deployed UI after the normal operator restart and rerun the exact HTTP smoke command. No orders are authorized by this checklist.

## Parent follow-up (2026-10-28 ~12:20 PT)

- Restored network + restarted recorder with Wave10 storage/parser code; :8787 stayed up.
- Live RotoWire HTML saved (`nhl_lineups_live.html`, 380KB). Parsed **80 projected** skaters across PHI@WSH, CGY@EDM, NJ@COL, TOR@SEA; **0 confirmed** (page still goalie-only `is-confirmed`).
- Inserted into `data/snapshots.db`. Rebuild still **0 admitted / 0 paper tickets** — projected ≠ admit().
- Near-tip loop running: `python3 scripts/nhl_neartip_capture.py` (pid in `neartip.pid`), polls ~3 min, rebuilds only when confirmed_in > 0, writes placeable only if admissions > 0. No orders.
- Local commits: `b811e72` W1, `3345424` W2, `9378e0c` W3, `828b62d` W4, `bb13198` W5 (+ neartip script commit pending).

**Still TONIGHT EMPTY until RotoWire (or equivalent) publishes Confirmed Lines for skaters.** NBA props YES remain structurally infeasible at 89∩90 without a rule change (see ALGO_FEASIBILITY.md).

## W6 fixture proof (production untouched)

Injecting confirmed skater rows for the 28 numeric NHL points unders into an **isolated temp DB** yields:
- **28/28 full admits** under unchanged `parlay_rules.admit`
- Paper HC tickets of size **2, 3, and 4** (example 2-leg joint_p≈0.96)
- Ticket-level blockers among all combos: some EV floor fails on 2-legs; many 3/4-leg fail “at most two legs per game”
- No joint-probability floor failures on correlation-compatible tickets in the scan

**Conclusion:** pipeline is ticket-ready; only missing production evidence is real `status=confirmed` NHL skater captures. Near-tip loop continues until tip.
