# FBQ-FS-20261228-1733-0019 — v4 refill: game_lines_spread_total (sport ALL, near-miss + inverse side)

**Status:** RESEARCH ONLY — no bets/orders, no DB writes, no live model/code edits, no git push.
**Study:** FBQ-FS-20261228-1733-0019 (family `game_lines_spread_total`)
**Date (PT):** 2026-12-28. **Data cap:** ET slate_date <= 2026-12-26 (panel max 2026-12-26).
**Family record as found** (hypothesis_families.jsonl, untracked): versions_tested 34,
dead_end 28, untested 6, verdict "NO EDGE / inconclusive" — not edited (convention from
the prior 0019 reports).

This study adds **21 new variants (V81–V101)**, all with **sport ALL** (no sport filter),
targeting the untested angles: near-miss ladder rows on both sides, the adjacent-to-main
rung (main_line_rank==2), cheap/expensive NO asks within near rows, the shape rule
(sigma_ratio>=1.25 -> NO; sigma_ratio<=0.75 -> YES), and walk-forward (expanding window,
prior-ROI gate) versions of the same masks. Near-miss and inverse-side calibration is
re-checked per (market x bucket) cell and for the rank-2 rung.

## 1. Variants and results (V81–V101; taker at real Kalshi ask, exact ceil fee,
cluster-robust t by ET slate date, BH q within this 21-test battery)

| id | rule | side | n | dates | roi | t(date) | p | q_BH | verdict |
|---|---|---|---|---|---|---|---|---|---|
| V81 | near & spread | NO | 3496 | 20 | -4.88% | -2.14 | 0.046 | 0.092 | NO EDGE |
| V82 | near & spread | YES | 3496 | 20 | -9.15% | -3.01 | 0.007 | 0.023 | NO EDGE |
| V83 | near & total | NO | 3575 | 20 | -5.94% | -1.77 | 0.093 | 0.165 | NO EDGE |
| V84 | near & total | YES | 3575 | 20 | -5.68% | -1.71 | 0.103 | 0.166 | NO EDGE |
| V85 | near (spread+total pooled) | NO | 7071 | 20 | -5.42% | -3.04 | 0.007 | 0.023 | NO EDGE |
| V86 | near (spread+total pooled) | YES | 7071 | 20 | -7.39% | -3.20 | 0.005 | 0.023 | NO EDGE |
| V87 | main_line_rank==2 (adjacent-to-main) | NO | 1792 | 20 | -4.83% | -3.43 | 0.003 | 0.023 | NO EDGE |
| V88 | main_line_rank==2 | YES | 1792 | 20 | -6.24% | -3.88 | 0.001 | 0.016 | NO EDGE |
| V89 | near & spread & no_ask<=0.40 | NO | 542 | 19 | -15.84% | -2.50 | 0.022 | 0.050 | NO EDGE |
| V90 | near & spread & no_ask>=0.60 | NO | 1825 | 19 | -2.50% | -1.38 | 0.185 | 0.269 | NO EDGE |
| V91 | near & total & no_ask<=0.40 | NO | 774 | 20 | -10.11% | -2.64 | 0.016 | 0.043 | NO EDGE |
| V92 | near & total & no_ask>=0.60 | NO | 1034 | 20 | -2.06% | -0.88 | 0.390 | 0.520 | NO EDGE |
| V93 | spread & sigma_ratio>=1.25 | NO | 3225 | 18 | +2.53% | 0.60 | 0.559 | 0.597 | POSITIVE but not significant |
| V94 | spread & sigma_ratio<=0.75 | YES | 1709 | 19 | -9.88% | -0.67 | 0.512 | 0.586 | NO EDGE |
| V95 | near & spread & sigma_ratio>=1.25 | NO | 861 | 18 | +2.38% | 0.42 | 0.681 | 0.681 | POSITIVE but not significant |
| V96 | WF: near & spread | NO | 0 | 0 | n/a | n/a | n/a | n/a | NO BETS (WF gate never opened) |
| V97 | WF: near & total | NO | 0 | 0 | n/a | n/a | n/a | n/a | NO BETS (WF gate never opened) |
| V98 | WF: near (spread+total pooled) | NO | 0 | 0 | n/a | n/a | n/a | n/a | NO BETS (WF gate never opened) |
| V99 | WF: near & spread | YES | 0 | 0 | n/a | n/a | n/a | n/a | NO BETS (WF gate never opened) |
| V100 | WF: near & total | YES | 0 | 0 | n/a | n/a | n/a | n/a | NO BETS (WF gate never opened) |
| V101 | WF: spread & sigma_ratio>=1.25 | NO | 196 | 2 | +10.27% | 0.997 | 0.501 | 0.586 | INSUFFICIENT SAMPLE (n=196, 2 dates) |

Battery summary: 21 variants; 3 positive ROI (V93 +2.53%, V95 +2.38%, V101 +10.27%);
0 candidates (promotion bar roi>0 AND cluster t>=3.0 AND BH q<0.05 unmet); 6 BH-significant
(q<0.05) — all negative; V96–V100 NO BETS (the prior-window ROI gate never opened for
the near/inverse masks, i.e. prior evidence for those masks was never profitable).

## 2. Near-miss and inverse side (sport ALL)

Per (market x bucket) cell, taker at real ask, leg ROI = (hit - ask - fee)/ask
(fee = ceil(0.07*P*(1-P)*100)/100). "near" cells = bucket 'near' (main_line_rank 2–5).

| cell | side | n | ask | hit | overpricing | fee | roi | t(date) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| spread\|main | yes | 907 | 0.4882 | 0.4818 | +0.64c | 2.00c | -4.80% | -1.64 |
| spread\|main | no | 907 | 0.5228 | 0.5182 | +0.46c | 2.00c | -4.45% | -1.57 |
| spread\|near | yes | 3496 | 0.4222 | 0.4125 | +0.97c | 1.96c | -9.15% | -3.01 |
| spread\|near | no | 3496 | 0.5899 | 0.5875 | +0.24c | 1.96c | -4.88% | -2.14 |
| spread\|far | yes | 8761 | 0.2193 | 0.2106 | +0.87c | 1.30c | -21.65% | -3.22 |
| spread\|far | no | 8761 | 0.7975 | 0.7894 | +0.81c | 1.28c | -6.26% | -5.12 |
| total\|main | yes | 896 | 0.5048 | 0.5067 | -0.19c | 2.00c | -3.86% | -0.93 |
| total\|main | no | 896 | 0.5063 | 0.4933 | +1.30c | 2.00c | -6.83% | -1.68 |
| total\|near | yes | 3575 | 0.5001 | 0.4945 | +0.56c | 1.98c | -5.68% | -1.71 |
| total\|near | no | 3575 | 0.5130 | 0.5055 | +0.76c | 1.98c | -5.94% | -1.77 |
| total\|far | yes | 11072 | 0.5117 | 0.4989 | +1.28c | 1.41c | -10.91% | -2.71 |
| total\|far | no | 11072 | 0.5087 | 0.5011 | +0.76c | 1.41c | -9.19% | -2.21 |

Adjacent-to-main rung (main_line_rank==2, n=1792): YES roi -6.24% (t=-3.88),
NO roi -4.83% (t=-3.43). Inverse-side asymmetry (roi_no - roi_yes, overpricing_no - overpricing_yes):

| cell | roi_diff | overpricing_diff |
|---|---:|---:|
| spread\|main | +0.35pp | -0.17c |
| spread\|near | +4.27pp | -0.74c |
| spread\|far | +15.38pp | -0.06c |
| total\|main | -2.97pp | +1.49c |
| total\|near | -0.27pp | +0.20c |
| total\|far | +1.72pp | -0.53c |

NO is less bad than YES in 4 of 6 cells (spread cells), i.e. the inverse-side pattern is
systematic but sub-fee: it does not overcome the vig drag.

## 3. Walk-forward note

WF variants reuse the v1 expanding-window rule (min 6 prior ET dates, >=200 prior rows,
gate: mean prior-window ROI > 0) and are evaluated OOS date-by-date. For the near/inverse
masks the prior-window ROI is negative on every date, so the gate never opens
(V96–V100: 0 rows). Only the shape mask (sigma_ratio>=1.25, NO) opened, on 2 dates
(n=196, INSUFFICIENT SAMPLE). Conclusion: no walk-forward-rescued edge for the
near-miss/inverse family.

## 4. Leakage / validation checks (re-run on the reused panel)

- Panel: `fbq_fs_20261228_1733_0019_work/entry_panel.parquet` (31,015 rows, 958 games,
  20 ET dates 2026-12-03..2026-12-26); max sd <= 2026-12-26 (holdout lock respected).
- Synthetic ask: none — the panel has no `translated_main_fair` column; all prices are
  real Kalshi yes/no bid/ask.
- ET slate dates: sd from game_start_utc via ET conversion (no UTC `[:10]` slicing).
- sigma_hist fit cutoff pre-2026-12-01 (from sigma_fit.json); live model rows require
  model_generated_utc <= snapshot_ts_utc.
- Graded legs: 30,408/31,015 (98.0%) across 20 ET dates (>= 15 dates, >= 23k legs).
- No DB access (no master.db/pm.db/snapshots.db/odds_hist.db opened); no protected
  processes touched.

## 5. Multiple-testing ledger

- This study: `research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv` (21 rows).
- Full detail: `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v4/variant_results_v4.json`.
- Near-miss diag: `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v4/diag_nearmiss.json`.
- Combined with the prior refills (v1 53 + v2 59 + v3 21 = 133 rows) the family totals
  34 (audit) + 133 + 21 (this v4) = 188 accounted rows; none passes the promotion bar.

## 6. Verdict

**NO EDGE / INCONCLUSIVE.** All near-miss / inverse-side / rank-2 variants are negative
or insignificant; the only positive sub-batteries (V93, V95, V101) are small, not
significant (q > 0.05), and date-unstable. The inverse-side (NO) discount observed in
spread cells (+4.3pp on near ROI, -0.74c overpricing) is systematic but smaller than the
~1.3–2.0c fee in every cell, so it does not clear the promotion bar. No maker-ROI or
EDGE=True claim is made (all numbers are taker-at-real-ask).

## 7. Files

| file | purpose |
|---|---|
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv` | v4 multiple-testing ledger (21 rows) |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/run_v4_variants.py` | v4 variant battery script (reuses run_variants.py helpers) |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v4/variant_results_v4.json` | per-variant detail |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v4/diag_nearmiss.json` | near-miss/inverse cell diagnostics |
| this report | — |

Not touched: `hypothesis_families.jsonl`, the prior 0019 ledgers/reports, any `*.db`,
any live model code, no git push.
