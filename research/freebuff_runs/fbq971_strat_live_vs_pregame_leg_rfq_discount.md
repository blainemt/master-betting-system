# FBQ-971: Do live in-game legs get a smaller RFQ haircut than pregame legs on real Kalshi fills?

- Study: `FBQ-971` | generated: 2026-12-31T02:01:43Z | seed: 9712026 | B=2000
- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 217 | BH q<=0.05: 6 (negative-direction 0) | Holm<=0.05: 0

## Bottom Line (strongest counterargument first)
- **Counterargument:** The market may already price live-state information, and the exact taker fee plus bid/ask spread can exceed any remaining RFQ haircut advantage. In addition, Blaine's real fills are selected tickets (selection bias), not a random sample of live vs pregame opportunities, and local live fill dates are too few to separate the effect from a few slates.
- **Verdict basis:** Mandatory sample-size gate failed on field-based live flags: strict explicit per-leg live ET dates 5 < 15; ticket-level live ET dates 9 < 15. The inferred-or-explicit union reaches 16 ET dates only by adding inferred legs (placement time >= start time), which are not field flags and disagree with explicit flags; the primary ticket live panel has 31 live tickets over 6 ET dates. F3 quote_time_log is pregame only, so live contrast is unavailable there.
- **Confidence:** High that the live-vs-pregame fill haircut question is underpowered locally: ticket-level live flags cover 6520 legs over 9 ET dates; strict per-leg explicit live flags cover 422 legs over 5 ET dates; the inferred-or-explicit union reaches 16 ET dates only by inference. Moderate on pregame diagnostics, low on extrapolation to live execution.

## Data, Coverage and Guardrails
- Raw `data/real_kalshi_combos.jsonl` read-only: rows=2861, unique tickers=697, leg_grades tickers=674; brief export path exists=False (missing path /workspace/master-betting/research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv); alternate `research/claude_handoff/real_ticket_legs_export.csv` exists=True (read-only audit only).
- Row event types: {"settlement": 690, "NONE": 390, "missed_legs_final_regrade": 280, "combo_fill": 219, "accept_fill": 77, "accept_fill_reconstructed": 47, "leg_grades_update": 34, "close": 19, "ev_correction": 7, "fill_reconciliation": 5, "combo_group": 3, "correction": 3, "combo_placed": 3, "ticket_dead_unsettled": 1}.
- Ticket panel: tickets_total=674, primary_ok=339 (non-holdout 560), live_true=119, live_false=94, live_unknown=461, ET dates all=71 (2026-09-26..2026-12-30); price sources (primary_ok)={"yes_price/fill_yes_price": 218, "cost/contracts": 83, "chosen_quote_no_bid": 38}.
- Live sample gate (mandatory INCONCLUSIVE if live legs <50 or live ET dates <15):

| live definition | live legs | pregame legs | live ET dates | pregame ET dates |
|---|---:|---:|---:|---:|
| strict_leg_explicit | 422 | 2,317 | 5 | 6 |
| ticket_level_live | 6,520 | 2,611 | 9 | 12 |
| inferred_live | 820 | 10,276 | 8 | 17 |
| union_live | 7,092 | 13,674 | 16 | 44 |

- Gate: pass=False; reasons=['strict explicit per-leg live ET dates 5 < 15', 'ticket-level live ET dates 9 < 15']. Explicit-vs-inferred leg agreement n=807, agree=726.
- `posted_mult * product(ask)` identity check: n=386, median=1.0000, share within 1%=0.8886. `posted_mult` is not a market quote; `h_gross = fill_price/product(ask)` is the haircut measure.
- Holdout rule: Nov 28-29, 2026 never fitted/evaluated; Dec 28-30 reserve excluded from primary and F3 evaluation. ET dates from America/New_York timestamps. Read-only inputs; SQLite not opened; no translated_main_fair/synthetic-ask rows; no maker-ROI claim; no bets/APIs; no secrets; no live/model/recorder edits.

## Preregistered Primary Test (ticket-level real fills)
Primary panel: settled real Kalshi combo tickets, complete leg side_asks from leg_grades, recorded gross fill price, no void, n_legs>=2, non-holdout ET date, known ticket live flag. Primary metric = log(h_gross), live minus pregame; lower = smaller RFQ haircut.

| item | live | pregame |
|---|---:|---:|
| tickets | 31 | 55 |
| ET dates | 6 | 11 |
| median n_legs | 49.0 | 27.0 |
| median h_gross | 1.559 | 1.192 |
| median h_allin (rule fee) | 4.688 | 2.329 |
| mean log(h_gross) | 0.8361 | 0.5970 |
| median fill_over_fair | 0.7010 | 0.8851 |
| wins / n | 2/31 | 2/55 |
| mean fee-adjusted ROI (rule, per ticket) | -0.8311 | -0.8506 |
| aggregate fee-adjusted ROI (sum P&L / sum stake) | 0.5793 | -0.9715 |
| P&L / stake dollars (rule) | 560.20 / 967.06 | -433.86 / 446.58 |

- Unmatched mean log(h_gross) diff (live - pregame) = 0.2391, ET-date CI [-0.4862, 0.6231] p=0.5267, game CI [-0.3100, 0.8409] p=0.3818.
- Matched (n_legs bin x price band) mean log(h_gross) diff = -0.5016, ET-date CI [-2.3791, 0.7196] p=0.6476, n_live_cell=31, n_pregame_cell=55, strata=9; game-cluster p=0.0400.
- Price-matched placebo (permute live labels within strata): obs=-0.5016, perm_mean=0.0020, p_placebo=0.0679 (n_perm=1000).
- OLS log(h_gross) ~ live + log(n_legs) + log(fill_price): n=86, live coef=-0.0332 date CI [-1.3330942149412854, 1.03572821966266], game CI [-0.8043772567971779, 0.6272190714915115], p=0.9785.
- Fee-adjusted ROI (exact ceil rule): live mean=-0.8311 date CI [-1.0000, -0.7382]; pregame mean=-0.8506 date CI [-1.0000, -0.4699]; diff p=1.0000.
- Reserve/holdout counts: {"nov_holdout_tickets": 39, "reserve_tickets": 69, "reserve_live_true": 67, "reserve_live_false": 0}.

## Live vs Pregame Leg Calibration (hit rate vs side_ask)
Leg-level: y=hit (1/0) vs side_ask, matched on ticket n_legs bin x ask band; residual=hit-ask (positive = legs hit more than ask), Brier vs ask, log-loss vs ask. Strict = explicit per-leg live flag; ticket_level = all legs of live-flagged tickets; union = explicit or inferred (placement time >= leg start).

### strict_explicit

| metric | live mean | pregame mean | matched diff | date CI | game CI | p_date | BH q | Holm |
|---|---:|---:|---:|---|---|---:|---:|---:|
| resid | -0.0297 | -0.0167 | -0.0150 | [-0.1126, 0.0961] | [-0.0761, 0.0539] | 0.8116 | 1.0000 | 1.0000 |
| brier | 0.1151 | 0.1138 | 0.0084 | [-0.0695, 0.0960] | [-0.0378, 0.0545] | 0.8186 | 1.0000 | 1.0000 |
| ll | 0.3876 | 0.3897 | 0.0171 | [-0.1835, 0.2775] | [-0.1126, 0.1474] | 0.8916 | 1.0000 | 1.0000 |
- n_live=422, n_pregame=2317, live_dates=5, live hit=0.8649, live ask mean=0.8947, pregame hit=0.8679, pregame ask mean=0.8847.
- NBA-only: n_live=331, n_pregame=1754, live resid=-0.0302, pregame resid=-0.0252, live Brier=0.1223, pregame Brier=0.1180.

### ticket_level

| metric | live mean | pregame mean | matched diff | date CI | game CI | p_date | BH q | Holm |
|---|---:|---:|---:|---|---|---:|---:|---:|
| resid | 0.0014 | 0.0068 | -0.0232 | [-0.0525, -0.0078] | [-0.0504, 0.0023] | 0.0150 | 0.2169 | 1.0000 |
| brier | 0.0778 | 0.1108 | 0.0079 | [-0.0058, 0.0342] | [-0.0154, 0.0307] | 0.2299 | 0.8908 | 1.0000 |
| ll | 0.2848 | 0.3697 | 0.0177 | [-0.0200, 0.0944] | [-0.0552, 0.0829] | 0.2799 | 0.9070 | 1.0000 |
- n_live=6520, n_pregame=2611, live_dates=9, live hit=0.9107, live ask mean=0.9094, pregame hit=0.8621, pregame ask mean=0.8553.
- NBA-only: n_live=4536, n_pregame=1290, live resid=0.0132, pregame resid=0.0057, live Brier=0.0656, pregame Brier=0.1123.

### union_explicit_or_inferred

| metric | live mean | pregame mean | matched diff | date CI | game CI | p_date | BH q | Holm |
|---|---:|---:|---:|---|---|---:|---:|---:|
| resid | -0.0016 | -0.0123 | 0.0086 | [-0.0201, 0.0229] | [-0.0141, 0.0293] | 0.4218 | 0.9384 | 1.0000 |
| brier | 0.0812 | 0.1222 | -0.0113 | [-0.0238, 0.0166] | [-0.0278, 0.0065] | 0.1959 | 0.8175 | 1.0000 |
| ll | 0.2945 | 0.4019 | -0.0336 | [-0.0702, 0.0358] | [-0.0821, 0.0180] | 0.2079 | 0.8512 | 1.0000 |
- n_live=7092, n_pregame=13674, live_dates=16, live hit=0.9065, live ask mean=0.9082, pregame hit=0.8464, pregame ask mean=0.8587.
- NBA-only: n_live=5020, n_pregame=7991, live resid=0.0084, pregame resid=-0.0095, live Brier=0.0715, pregame Brier=0.1142.

## Mandatory Feature Discovery (strict WF OOS, all candidates in BH/Holm)
Invented candidates (verified source columns): `pbp_rot_stint_vol_prior20`; `pbp_coach_hook_rate_prior20`; `pbp_q4_close_usage_prior20`; `pbp_q4_stint_sec_prior20`; `pbp_luck_resid_prior20`; `pbp_team_pace_prior20`; `pbp_blowout_rest_prior20`; `mkt_vig_total`; `sched_travel_stack`.
- Source tables: {'landmarks': 'research/freebuff_runs/fbq959_work/landmarks.parquet: gid,pid,date_et,season,team,landmark,stint_sec,pts_so_far,min_so_far,margin_abs,pace_pts,elapsed_min,box_pts,box_min', 'transitions': 'research/freebuff_runs/fbq959_work/transitions.parquet: gid,pid,date_et,landmark,k,on_start,exit_cause', 'fs_nba_base': 'research/runpod_gpu/batch16_build/data/fs_nba_base.parquet: gid,pid,date_et,season,stat,line,nv_over,po,pu,actual,over,b2b,three_in_four,four_in_six,games_last7,travel_miles,tz_shift'}.
- Coverage in fs_nba_base: {"pbp_rot_stint_vol_prior20": 0.654, "pbp_coach_hook_rate_prior20": 0.671, "pbp_q4_close_usage_prior20": 0.563, "pbp_q4_stint_sec_prior20": 0.72, "pbp_luck_resid_prior20": 0.691, "pbp_team_pace_prior20": 0.933, "pbp_blowout_rest_prior20": 0.516, "mkt_vig_total": 1.0, "sched_travel_stack": 1.0}.

| candidate | coverage | cells | median dBrier | median dLL | share improve Brier | min p (date) |
|---|---:|---:|---:|---:|---:|---:|
| pbp_rot_stint_vol_prior20 | 0.654 | 10 | 0.0000 | 0.0000 | 0.20 | 0.4018 |
| pbp_coach_hook_rate_prior20 | 0.671 | 10 | 0.0000 | 0.0000 | 0.40 | 0.1649 |
| pbp_q4_close_usage_prior20 | 0.563 | 10 | 0.0000 | 0.0001 | 0.20 | 0.0210 |
| pbp_q4_stint_sec_prior20 | 0.720 | 10 | 0.0000 | 0.0000 | 0.40 | 0.1259 |
| pbp_luck_resid_prior20 | 0.691 | 10 | 0.0000 | 0.0001 | 0.30 | 0.0690 |
| pbp_team_pace_prior20 | 0.933 | 10 | -0.0000 | -0.0000 | 0.50 | 0.1759 |
| pbp_blowout_rest_prior20 | 0.516 | 10 | 0.0001 | 0.0001 | 0.20 | 0.0860 |
| mkt_vig_total | 1.000 | 10 | -0.0000 | -0.0000 | 0.50 | 0.0050 |
| sched_travel_stack | 1.000 | 10 | -0.0000 | -0.0000 | 0.60 | 0.0020 |

F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test 2025-26; per-stat and pooled cells; Delta Brier and Delta log-loss vs recalibrated market (`nv_over` real-vig consensus); negative = model better.

## Dec-2026 F3 Secondary Execution Check
- Coverage audit: quote_time_log files=648, results.jsonl lines=38257, full pregame ask_valid target-prop join rows=734149 tickers=19146 ET dates=20.
- Derived `fbq970_work/f3_fresh.parquet`: rows=66208, unique ticker-sides=66208, ET dates=23 (2026-12-03..2026-12-28), settled=66208.0; results.jsonl agreement matched=66208 agree=1.0000.
- Derived `fbq945_work/f3_dec2026_legs.parquet`: rows=37485, dates=20, ask_nonnull=37485.0. Coverage gate (15+ dates, 23k+ legs)=True.
- F3 canonical NBA prop panel rows=33052, name->pid matched share=0.995. quote_time_log is pregame-only (all rows pregame=True), so F3 cannot test live-vs-pregame contrast; reported as execution diagnostic.
- F3 frozen prior-season transfer feature tests: cells=6 (PBP candidates only, since market/schedule fields are not in the F3 panel); test rows cover up to 11 ET dates with non-null PBP history (landmarks end 2026-12-25).
- Design B rolling-origin pooled OOS (NBA props): n=28324, dates=15, Brier mid=0.1370, base=0.1371, model=0.1371; log-loss mid=0.4377, base=0.4380, model=0.4380; dBrier(model-mid)=0.0000, dLL(model-mid)=0.0003.
- Design B fee-adjusted ROI rule (p_model > ask + exact ceil fee): selected n=26, dates=4, wins=18, sum P&L=-3.9700, sum stake=21.9700, ROI=-0.1807, date CI=[-0.4908, 0.0496], p=0.0520.
- B1 close subset: n=1836, dates=8, Brier mid=0.2216 vs B1=0.2216; log-loss mid=0.6345 vs B1=0.6348.

## Multiplicity
Global BH/Holm across all 217 formal p-value cells: BH q<=0.05 = 6 (negative-direction 0), Holm<=0.05 = 0. All BH-significant cells are degradation/not-improvement cells (tiny positive dBrier/dLL vs baseline), not beneficial edges.
- live_ticket: n=4, BH<=0.05=0, Holm<=0.05=0, min_p=0.5267.
- live_leg: n=18, BH<=0.05=0, Holm<=0.05=0, min_p=0.0150.
- feature_hist: n=180, BH<=0.05=0, Holm<=0.05=0, min_p=0.0020.
- feature_f3: n=12, BH<=0.05=4, Holm<=0.05=0, min_p=0.0010.
- f3_exec: n=3, BH<=0.05=2, Holm<=0.05=0, min_p=0.0010.

## Limitations and Next Branches
- The brief-referenced `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` is missing locally; the alternate `research/claude_handoff/real_ticket_legs_export.csv` was audited but not used as a price source. No live quote panel exists locally (quote_time_log is pregame only), so the live RFQ haircut can only be studied from recorded fills.
- Blaine's fills are selected tickets; live flags exist only on a subset of dates and tickets; per-leg explicit live flags cover 5 ET dates. Matching and bootstrap CIs are wide and should be read as descriptive, not deployable.

1. Collect 15+ ET dates of real live-leg combo fills with per-leg live timestamps and complete asks, or a live quote panel (quote_time_log is pregame only).
2. Use live RFQ quotes including skipped/rejected quotes and bid/ask mid (not only accepted fills) to separate RFQ pricing from selection.

Report: `/workspace/master-betting/research/freebuff_runs/fbq971_strat_live_vs_pregame_leg_rfq_discount.md` | JSON: `/workspace/master-betting/research/freebuff_runs/fbq971_strat_live_vs_pregame_leg_rfq_discount.json` | Script: `/workspace/master-betting/research/freebuff_runs/fbq971_strat_live_vs_pregame_leg_rfq_discount.py` | Prereg: `/workspace/master-betting/research/freebuff_runs/fbq971_preregistration.json`
