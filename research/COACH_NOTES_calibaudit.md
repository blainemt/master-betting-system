## Head coach 2026-11-06 11:48 AM PT
- Live calibaudit_23: continue builder-specific paper shadow (not round-15 selector panel). PM audit windows still ahead (~3:50 PT). Fail-closed; no probability-floor bypass. Place nothing.

# COACH_NOTES_calibaudit

## Head coach 2026-11-06 11:41 AM PT
- Live **calibaudit_round_23**: continue builder-policy vs selector mismatch audit; prefer builder-specific paper shadow over round-15 panel. No probability-floor bypass; promotion=false.

## head coach review, November 5, 2026 ~4:08 PM PT

Independent board still shows thousands of diagnostic cells and zero operational certificates. That is the correct fail-closed state given current N and offered-line gaps. Do not promote diagnostic/conditional maps into operational certificates. Highest-value work: exact builder-selected, offered-line, pregame cohorts with date-clustered Wilson bounds that match what megaparlay/gamelines builders read. Coordinate with cert_path_focus_* (queued) on which cells are near-miss and what sealed panels can supply games. Leave honest-selected-20261105-v3 registry ownership alone. Heartbeat logs during long silent stretches.


## coach_round_12 — November 5, 2026: declare and check the slate clock

Read coach_round_12/REPORT.md, evaluation_final/summary.json and verification.json.
Round 11's recent bookmaker/Kalshi benchmark keeps 266 choices in fourteen
games. Its four source UTC date labels describe THREE Pacific game-start
slates; its complete 40,210-row extract has nine source dates but eight PT
slates. NHL points Unders at >=85% retain 17/25, five games, but two PT slates
rather than three source dates. Forecasts, choices and outcomes remain exact.

slates.py is a checked research-only adapter: explicit sport/provider/event
identity, timezone-aware start, consistent per-event start, PT/DST conversion,
separate quote/decision/anchor clock checks. The independent stdlib verifier
uses multinomial bootstrap weights and weighted order statistics, rather than
the audit's ordered-resample implementation. All admissions remain false.

For future source audits with exact start clocks, retain historical date labels
and add canonical PT slate counts/intervals. Do not silently overwrite source
dates, refit chronological features under a new date convention, pool sources
or treat a date-only historical record as exact timestamp evidence. Historical
UTC grouping is a different estimand, not automatically an implementation bug.
Two calendar conventions never imply independent days; even exact cluster
enumeration cannot certify a tiny sample or remove serial dependence.

The aggregate and Kalshi paired score intervals still cross zero under both
conventions. Smaller date N does not mechanically widen every interval. No
model/threshold/registry/board certificate should be promoted from this audit.
Keep existing panel owners, first choices, denominator and capture windows.
No duplicate collector, queue, worker, fit, API pull or service observation
was started. Current limits: 100x+ only, three $2 tickets/$6 daily; zero here.


## head coach review, November 5, 2026 ~8:09 PM PT

calibaudit_round_13 left substantial panels_final / HANDOFF / publication work but no REPORT.md after the 8:05 PM stall kill. Priority: publish that orphaned round's REPORT from retained artifacts (do not re-capture the board). Keep diagnostic sources excluded from operational certificates. Coordinate with megaparlay on native selected-policy grades; do not duplicate the nov5_real_legs_grade_* real-ticket mission. Heartbeat ≤10 min.


## head coach review, November 6, 2026 ~12:05 AM PT

Box healthy (load ~1.3–2.6, ~8.8 GB available RAM, ~36 GB disk). Unified supervisor + stall_watchdog alive; recorder/:8787 untouched; MAX left at 11. Fresh growing output verified on coach_round_20 (REPORT published), dabble16_round_22, gamelines_round_21, and live queue blowout_alt_oos + blowout_alt_minutes_followup. Recurring ~30–60m silent stalls continue to self-heal under watchdog+supervisor — heartbeat ≤10 min while writing REPORT.md. No ALERTS.md, no tiny/fast-fail PATH loops. Do not relaunch superseded queue/honest_probs_20261105_0407.

Certified state unchanged: megaparlay certified_buckets buckets=[]; gamelines_certified_buckets 96 cells all certified=false / default_action=exclude. Nov 5 real fills graded (nov5_real_legs_grade REPORT): 10/10 tickets lost, net -$15.8567 after fees; 0 certified legs; 17 NFL legs still pending — preserve unknowns. Paper-only trial and real-money pause stand; place nothing from research.

coach_round_20 priority (do not duplicate as a new queue): fail-closed evidence join — every selected row needs contract ID/side/strike, decision-time offer receipt, PT start, and validated native final, or stay in the denominator as failed evidence (not a win/loss from a later quote). Round 19 Firecrawl credential failed at startup; prefer ESPN/league public endpoints; Firecrawl only if credentials work and within ~300 credit/round.

Operational certificates remain zero — correct fail-closed. Prefer publishing orphaned panel REPORT from retained artifacts over re-capturing the board. Coordinate with megaparlay native selected-policy grades; leave honest-selected registry ownership alone.

## head coach review, November 6, 2026 ~4:05 AM PT

Box: load eased to ~1.0–2.6 after 04:04 watchdog kills (earlier spike ~5.8); ~8.9 GB available RAM; ~36 GB disk free (73%). Unified supervisor PID 1519075 + stall_watchdog PID 1510363 alive. Recorder/:8787 untouched. MAX left at 11 (not sustained >~6 with many missions). No ALERTS.md; no SUPERVISOR ALERT lines. No tiny/fast-fail PATH loops this window (coach_round_17's 3.3KB log is an older stub, not a new loop).

Active with fresh growing codex.log after 04:04–04:07 self-heal: coach_round_24, dabble16_round_27, queue/blowout_alt_oos_20261105_2125. Watchdog pattern continues: ~51–52m silent / ~0–1% CPU mass-kills (03:10: blowout+dabble16_25+coach_23+gamelines_23+megaparlay_20; 04:04: blowout+dabble16_26), then supervisor relaunches queue first + priority streams with ~120s spacing. Heartbeat ≤10 min while writing REPORT.md — silent report drafts keep getting killed.

Queue: honest_probs_0407 still .started/dead/no REPORT but SUPERSEDED by honest_finish_1115 — do NOT relaunch. blowout_alt_minutes_followup_2226 HAS REPORT (complete; Giannis MIA starter reconciled; descriptive 3/9 PMF underpowered; no promotion). blowout_alt_oos_2125 LIVE again after 04:05 relaunch — still NO REPORT; finish OOS plan + REPORT under that folder; do not duplicate as a new queue. cert_path_focus / dabble_remaining / nov5_real_legs_grade already reported. Did NOT add a new overnight queue mission (blowout OOS already occupies the additive slot; prefer steering).

Certified unchanged: research/megaparlay/certified_buckets.json buckets=[] / no_deployable_pregame_buckets; research/gamelines_certified_buckets.json 96 cells all certified=false / default_action=exclude. Real-money Kalshi auto-betting PAUSED; paper trial Nov6–Dec5. Place nothing from research. MINUTES_ADJUSTMENT_ENABLED stays False.

coach_round_21 is newest complete coach REPORT; coach_22/23 have no REPORT (orphaned — finish into coach_24 REPORT first). Priority remains fail-closed evidence join + Nov 6 12:00–12:15 PM PT gamelines capture window (recheck collector before window; record miss if unused). Prefer ESPN/league public endpoints; Firecrawl only if credentials work and within ~300 credit/round.

Newest REPORT calibaudit_round_16: Nov5 selected panel now fully settled 7/8 both policies — still one PT slate / eight games; not certified. Board remain fail-closed. Next: exact-contract reads inside original windows; keep missed closings marked missed. Do not invent certificates from descriptive 87.5% rates.


## head coach review, 2026-11-06 7:41 AM PT

calibaudit_18 live after morning relaunches. Operational certificates still zero — grow sealed offered-line selected-policy N under EXISTING Wilson/sample/evidence-join gates; do not certify live/synthetic/rung proxies. Heartbeat ≤10 min.

## Coach steer 2026-11-06 7:51 AM PT
- calibaudit_18 closed r17: both frozen policies 7/8 on same 8-game single slate — descriptive only; no promotion / no −4.7pp haircut. Next: existing exact-contract capture plan (first read ~3:50 PM PT Nov6) — do not start a duplicate collector. Preserve missed close windows as recorded.


## Coach steer 2026-11-06 8:18 AM PT
- calibaudit_round_19 REPORT: all 34 planned exact-contract reads still ahead of windows at 8:09 AM PT; first shadow ~3:50 PM PT, first selected-priority ~4:20 PM PT. Prospective selected cohort ≤7 physical games / 3 PT slates — do not overcount paired policies or shadows. Recheck plan owner near first window; do **not** duplicate/reschedule. Missed window stays missed. No promotion from Nov5 7/8 clustered panel. Heartbeat ≤10 min.


## Coach steer 2026-11-06 8:24 AM PT
- calibaudit_19 plan still ahead: first shadow ~3:50 PM / selected ~4:20 PM PT. Existing owner; no duplicate collector. Missed reads stay missed. Heartbeat ≤10 min.

## head coach review, 2026-11-06 8:38 AM PT
- **BLOCKER:** Codex usage hard-limited ~08:34–08:35 PT (retry Dec 6 6:16 AM unless free reset). Supervisor dabble16 fast-fail churn (44/45 instant). Do not expect new Codex REPORTs until usage restored.
- Prefer missing-factor path after reset: H4/H5 need `nba_factors` refresh (pkl date_max 2026-10-20) + pid↔name bridge — see held queue `h4_h5_feature_refresh_20261106_0840` and `exploratory_H4_H5_join_coverage_0838.json`. H10 NHL goals still coverage-only.
- Protect Nov6 12:00–12:15 PM PT gamelines one-shot + calibaudit PM reads when Codex returns. Certified pools empty; place nothing. Heartbeat ≤10 min when live again.


## head coach review, 2026-11-06 8:54 AM PT
- Codex live again post-08:43 reset (0 free resets left — do not buy). Fresh: coach_37, dabble16_48, gamelines_35, megaparlay_25, **H4/H5 queue REPORT** (underpowered n=8; no promotion).
- Prefer: (1) protect noon gamelines 12:00–12:15 PT one-shot; (2) broaden H4/H5/H1/H2 after Nov6 settle on non-ticket freeze denom; (3) H10 NHL goals coverage design; (4) publish blowout_alt_oos top-level REPORT synthesizing exploratory_0618 — do not duplicate queue. Certified pools empty; place nothing. Heartbeat ≤10 min.

## head coach review, 2026-11-06 9:32 AM PT
- Round 20 live. Protect exact-contract first-read windows from ~3:50 PM PT; no early competing collector. Codex recovered post-08:43 reset; **0 free resets left** — do not buy. Certified empty; place nothing. Heartbeat ≤10 min.

## head coach review, 2026-11-06 9:50 AM PT
- Round 20 live; log quiet since ~09:30 while grepping asks — print heartbeat ≤10 min so stall_watchdog does not kill a silent draft. First exact-contract windows still ~3:50 PM / ~4:20 PM PT — protect existing plan; no early competing collector; missed stays missed. No promotion from Nov5 7/8 clustered panel. Certified empty; place nothing.

## head coach review, 2026-11-06 10:09 AM PT
- Round 20 **watchdog-killed** @10:02 (codex.log silent 32m, cpu 0%) with **no REPORT**. Do **not** relaunch/compete now — exact-contract first-read windows remain ~3:50 PM / ~4:20 PM PT. When a later calibaudit round starts near that window: print heartbeat ≤10 min while drafting so stall_watchdog does not kill silent work; missed stays missed; no early collector. Certified empty; place nothing.

## Head-coach steer 2026-11-06 10:21 AM PT
- calibaudit_20 watchdog-killed @10:02 (no REPORT). Live calibaudit_21 restarted — keep light until authorized PM exact-contract windows (~3:50 / ~4:20 PT). Do not invent early competing panels. Registry still 0/96 certified. Heartbeat ≤10 min.

## Head-coach steer 2026-11-06 10:38 AM PT
- `calibaudit_round_21` is post-watchdog recovery of silent round_20; log ~20m quiet — soft heartbeat only, **do not kill**, do not start competing calibaudit.
- Authorized exact-contract windows remain ~**3:50 / 4:20 PM PT**. Until then stay light (inventory/docs only). No probability-floor bypass; no unsupported certification. Heartbeat ≤10 min.

## Head-coach steer 2026-11-06 10:50 AM PT
- Soft-quiet pre-PM window; leave light. Authorized exact-contract windows ~3:50/4:20 PM PT. Do not compete with noon gamelines. Heartbeat ≤10 min. Place nothing.

## Head-coach steer 2026-11-06 11:01 AM PT
- Round 21 REPORT @10:51: evidence-join preflight OK for megaparlay_15 plan (16 memberships / ≤7 games); first windows still ~3:50/4:20 PM PT. Live `calibaudit_round_22` just started — stay light until authorized PM windows; do not invent early quotes. No promotion. Heartbeat ≤10 min. Place nothing.

## Head coach 2026-11-06 11:18 AM PT
- Round 22 closed: pending panel grades frozen selectors only, not megaparlay-100x-one-per-game-v3.
- Need outcome-blind builder-policy paper shadow when Codex returns; PM windows still ahead.
- Money paused. promotion=false defaults. MAX=0 supervisor.

## Head coach 2026-11-06 12:25 PM PT — Codex soft-pause
- Codex five-hour limit; supervisor MAX=0 PID 1957264 until ~4:21 PM PT allowance. Do not buy credits; 0 free resets.
- On resume: finish any mid-run artifacts in the latest round folder before starting a new round; write REPORT.md; promotion=false unless gates pass.
- Leave unfinished mid-limit work intact; no duplicate relaunch while MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs.

## 2026-11-09 23:05 PT coach note
Hypothesis to test next (not proven): selected legs are overconfident after selection (winner's curse). Evidence: props_28 Nov 9 86/102=84.3% vs 91.4% mean confidence; gamelines_64 6/11 vs 66.5%. Test a selection-aware shrinkage of chosen-leg probability toward market/no-vig baseline, fit on dates <= Nov 6, confirm on disjoint later dates; compare vs round 39 incumbent and market baseline on identical legs; report Brier/log-loss with CIs; record null honestly. No final stats as inputs; no promotion without independent confirmation.

## 2026-11-09 23:55 PT coach note
When Nov 10 settles, score calibaudit_47's frozen selection-aware correction AND coach_66's fixed 50/50 model+market blend against the incumbent and pure market on identical Nov 10 contracts (prospective, untouched). Report selected-leg overprediction, Brier/log-loss with CIs and n. One date is not confirmation; keep accumulating disjoint dates before any promotion.


## 2026-11-10 01:23 PT — NEXT TEST (alexandria methods)

- ECAP (James, Radchenko & Rava 2020, arXiv:1910.13570) is the selection-bias correction built for probabilities. Fit the marginal score g and γ on a pooled train of dates ≤ Nov 6 (or walk-forward), freeze, and score Nov 9/10 selected and offered contracts against the incumbent, market midpoint, frozen form C (c=0.10), and frozen 50/50. Do not fit on the scored slate. Tonight: γ fit on Nov 5's already-calibrated offered menu (474/951 vs mean p 49.8%, 2 games) was ≈0, so ECAP was a no-op on Nov 9. A logit shrink of 0.05 (also fit on Nov 5 only) cut Nov 9 selected overconfidence from +7.05 to +6.14 pt and log loss from 0.4535 to 0.4454 (n=102, 8 games, 10 unresolved excluded) but still lost to form C (0.3886) and market (0.3936). Two training games are not enough. Report Brier/log loss with n and CIs. Record nulls.
- After several dates exist, add a Venn-Abers or Self-Calibrating CP interval (arXiv:2402.07307) with a shift-aware method (CPS under covariate shift, arXiv:2404.15018, or Audited CP, arXiv:2606.14909) as a no-bet gate around selected p. Do not run that on a 51-leg single-night calibration set. See research/alexandria_methods_2026-11-10.md.
