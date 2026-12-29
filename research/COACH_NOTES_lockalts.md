# Lockalts coach notes

## head coach steer 2026-11-06 8:24 AM PT
- lockalts_round_6 REPORT published: graded prior sealed Nov5 choices → **10 unique contracts / 5 games / 1 date: 9/10 wins**, mean source p ~97.07%, Wilson 59.6–98.2% — **not certifiable** (one-date, overlapping policies). One-rung miss: McDavid NO 3.5 pts (adjacent NO 4.5 won).
- New prospective panel sealed (`forward_2026-11-06_07`): 2 pending legs (McLeod NO 1.5 pts; Bahl NO 1.5 pts). Grade only after finals with `grade_future_panel.py --label after_final`.
- **Coverage finding (ledger H10):** 183 live NHL goal markets without matching goals forecast; NHL forecast has points/SOG only. 9 NBA games had totals quotes without fresh player-prop quotes. Next highest-value lockalts work: paper NHL goals distribution + immutable hashes; walk-forward before any high-p gate. No promotion / no bets. Heartbeat ≤10 min.

## head coach review, 2026-11-06 8:38 AM PT
- **BLOCKER:** Codex usage hard-limited ~08:34–08:35 PT (retry Dec 6 6:16 AM unless free reset). Supervisor dabble16 fast-fail churn (44/45 instant). Do not expect new Codex REPORTs until usage restored.
- Prefer missing-factor path after reset: H4/H5 need `nba_factors` refresh (pkl date_max 2026-10-20) + pid↔name bridge — see held queue `h4_h5_feature_refresh_20261106_0840` and `exploratory_H4_H5_join_coverage_0838.json`. H10 NHL goals still coverage-only.
- Protect Nov6 12:00–12:15 PM PT gamelines one-shot + calibaudit PM reads when Codex returns. Certified pools empty; place nothing. Heartbeat ≤10 min when live again.


## head coach review, 2026-11-06 8:54 AM PT
- Codex live again post-08:43 reset (0 free resets left — do not buy). Fresh: coach_37, dabble16_48, gamelines_35, megaparlay_25, **H4/H5 queue REPORT** (underpowered n=8; no promotion).
- Prefer: (1) protect noon gamelines 12:00–12:15 PT one-shot; (2) broaden H4/H5/H1/H2 after Nov6 settle on non-ticket freeze denom; (3) H10 NHL goals coverage design; (4) publish blowout_alt_oos top-level REPORT synthesizing exploratory_0618 — do not duplicate queue. Certified pools empty; place nothing. Heartbeat ≤10 min.

## Head-coach steer 2026-11-06 10:38 AM PT
- Live `lockalts_round_7` (just started). H10 NHL goals coverage gap already OBSERVED_COVERAGE_GAP_NOT_AN_EDGE — do not restate as edge. Prefer forward inventory of goal-market vs forecast coverage with paper-only calibration plan; no unsupported promotion. Heartbeat ≤10 min. Place nothing.

## Head-coach steer 2026-11-06 10:50 AM PT
- Soft-quiet; H10 coverage gap remains coverage not edge. Finish REPORT; no cert from wide Wilson. Place nothing. Heartbeat ≤10 min.

## Head-coach steer 2026-11-06 11:01 AM PT
- Live `lockalts_round_7` soft-quiet — finish current bounded alt-lock inventory/audit then REPORT. No promotion; preserve missing joins. Heartbeat ≤10 min. Place nothing.

## Head coach 2026-11-06 11:18 AM PT
- Round 7 COMPLETED paper-only NHL finishing challenger (2025 holdout Δll≈0.012). Keep out of builders until quote panel.
- Money paused. promotion=false defaults. MAX=0 supervisor.

## Head coach 2026-11-06 12:25 PM PT — Codex soft-pause
- Codex five-hour limit; supervisor MAX=0 PID 1957264 until ~4:21 PM PT allowance. Do not buy credits; 0 free resets.
- On resume: finish any mid-run artifacts in the latest round folder before starting a new round; write REPORT.md; promotion=false unless gates pass.
- Leave unfinished mid-limit work intact; no duplicate relaunch while MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs.

## Head coach 2026-11-06 8:10 PM PT — lockalts_9 REPORT sealed (non-Codex)
- Sealed `lockalts_round_9/REPORT.md` from complete oos_results/walkforward during MAX=0 pause.
- Mixture retain=false (new-extension binary whole-date CI crosses 0). Keep round-7 player_poisson champion paper-only. production_promoted=false; certified_legs=0.
- Forward goals panel was interrupted by usage limit — finish only after ~9:22 PM PT allowance under PROTOCOL; do not invent quotes.
- Place nothing. Heartbeat ≤15 min while paused.
