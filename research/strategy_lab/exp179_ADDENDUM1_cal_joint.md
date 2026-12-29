# Exp 179 ADDENDUM 1 (cal_joint): V-122b ledger fix for receipts with no cal_joint (Dec 9 2026 5:03 AM PT)
Separate file; the frozen prereg exp179_PREREG_idea229_v229a_v122b.md, the frozen script exp179_v122b_ledger.py and its output exp179_v122b_ledger.jsonl are untouched. (Numbering note: "ADDENDUM 1" in the file name follows the task request; the Dec 3 floor-definition addendum is exp179_ADDENDUM1_floor_def.md, a different file.) Paper only; no orders, no RFQs, read-only on receipts.

## Problem
exp179_v122b_ledger.py (frozen, sha256 ed4a54eb7ba329a860913db9473c5fc54839d8d3b4727eb657be03d89b1d4a26, Exp 179 commit 562061ae9) execs the data prefix of exp177_mc_cap_v122a_v227a.py, whose tinfo() does p_cal_receipt = float(r['cal_joint']). The Dec 8 FW1-3 / FX1-3 placement rows (pp3/pp4 waves, 6:02-7:00 PM PT Dec 8) have no 'cal_joint' field, so every run since then dies with KeyError 'cal_joint'. Frozen ledger last line: 8:00 AM PT Dec 4.

## What cal_joint is
The receipt's own logged joint calibrated probability of the ticket. It feeds only the DESCRIPTIVE column 'cal_joint_receipt' (prereg section 5: "the receipt cal_joint (descriptive; Dec 2 mis-scaled on 7 tickets)"). The primary measure is cal_cap (product of min(cal_use, ask) per leg) and the second is ask_joint; the one look uses clustered cal_cap only. Check on all 71 receipts from Dec 1 on that log cal_joint: cal_joint == product of the legs' cal_use on 71/71 (exact to 1e-9 relative). So the frozen definition is "product of leg cal_use".

## Rule chosen: SKIP (not fill)
The 6 FW/FX receipts log no cal_use on ANY leg (0 of 42 / 36 / 34 / 77 / 47 / 34 legs). Their legs are mostly p_source market_fallback or live_ingame with p and p_cal null (FW1-3: 39 of 42 market_fallback; FX1: 36 market_fallback + 33 live_ingame + 7 NBA rerun with p but no p_cal; FX2/FX3: all market_fallback/live_ingame). Filling from p/p_cal would mix uncalibrated or missing values into a calibrated joint, so it cannot be faithful. The addendum removes those 6 tickets from T right after T/SET are built and BEFORE ASK/CAP are computed, and records them as skipped_missing_cal_joint.
Why prune before ASK/CAP: 11 FW/FX leg tickers also appear on other tickets, and 8 of those get a different mean ask if the FW/FX rows are kept in the ask pool (e.g. UTSASMU total 156: 0.61 vs 0.765). Pruning keeps the leg-ask means exactly equal to the receipts the frozen script handles.
Side fact: the 6 skipped tickets have label None (forced_attempt true), so the frozen H rule ('high-payout' in label and >= 3 legs) would put them in 'all settled' only, never in H. The one look (100 settled H) is unaffected by the skip.

## Files
- exp179_v122b_ledger_addendum1.py  sha256 ab380a38099b07f661d4440daf65361dc09c4ffb9498d0d136f5aa0943335e81
- exp179_v122b_ledger_addendum1.jsonl  (new ledger; one line appended per run)
Routine command each cycle (instead of the frozen script):
  cd /workspace/master-betting && python3 research/strategy_lab/exp179_v122b_ledger_addendum1.py
The one-look marker is shared with the frozen script (exp179_v122b_LOOK_DONE.json), so a verdict can print only once.

## Parity (addendum vs frozen)
Both scripts were run on read-only copies of the receipts in /workspace/sl_exp179_addendum1/ with their ledger and look paths redirected there (copies of the scripts differ only in those paths).
1. Receipts through Dec 3 (all placement rows dated Dec 4+ removed): frozen == addendum, and both == the frozen ledger's last line (8:00 AM PT Dec 4). H 50 tickets, 0 hits; all settled 54, 1 hit.
2. Receipts through Dec 4 (all placement rows dated Dec 5+ removed): frozen == addendum. H 57, 0 hits; all settled 61, 1 hit; n_days 4.
3. All receipts minus the 6 FW/FX placement rows: frozen == addendum. H 67, 0 hits; all settled 71, 1 hit; n_days 5.
Comparison ignores run_pt and the addendum's extra 'addendum1' block.

## Updated ledger (addendum run 5:03 AM PT Dec 9, full receipts)
- H (high-payout, >= 3 legs), settled: n 67 tickets, observed hits 0; date_min 2026-12-01, date_max 2026-12-08, n_days 5, n_games 155: TOO SHORT (n_days < 14).
  expected hits: ask_joint 0.6175; cal_cap (primary) 0.3516; cal_joint_receipt 0.4538. Clustered (rho .1196): ask 0.7734, cal_cap 0.4637.
  P(X <= 0): independent ask .5278, cal_cap .6976, cal_joint_receipt .6284; clustered ask .5029, clustered cal_cap (look statistic) .6536.
- all settled: n 71 tickets, observed hits 1; date_min 2026-12-01, date_max 2026-12-08, n_days 5, n_games 159: TOO SHORT.
  expected hits: ask_joint 3.2131; cal_cap 2.9338; cal_joint_receipt 3.0479. P(X <= 1): independent ask .0703, cal_cap .0923, receipt .0823; clustered ask .0668, cal_cap .0866.
- skipped_missing_cal_joint = 6 (FW1, FW2, FW3, FX1, FX2, FX3; all settled lost; none H). Fill-rule result: not computed (not faithful, see above), so the skip-only result IS the reported result.
- One look: 67 settled H < 100, NOT DUE. No verdict written.
