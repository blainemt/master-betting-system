# Option C: provisional side-aware dry run

**No live application is recommended. The Fri Dec 18 2026 7:00 AM PT Exp 177 IDEA-226 look decides whether a dog/fav split belongs in the builder.** The rates are derived from the same November discovery data and are not independently validated.

The two builders use the same current-HEAD snapshot and inputs, frozen at Dec 3 3 PM PT, MINLEAD=0, POSTED=1.6 × target, dry guards, and a sandbox-only empty livegate. No FORCE_HIGH_YES or quote-floor waiver was set. Inputs are refreshed copies from the live directory, not the earlier 3 PM pool; guard dry mode does not provide current injury clearance. Posted = 1/product(ask); ratio = cal_joint/ask_joint. Exits 5 indicate insufficient posted multiple; these rows are partial selections, not tickets that would be built.

Unique CBB spread NO tickers in the copied Dec 3/4 pool: dog 67, favourite 124, unclassified 24. Classification uses tight two-sided rungs, interpolation and two-sided ML fallback, without network calls. No forward outcomes were examined.

| Floor-target | Candidates B/C | Candidate drop/add | Selected B/C | Selected drop/add | Posted B/C | cal_joint B/C | cal_joint / ask_joint B/C | Exit B/C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.70-50 | 50/50 | 0/0 | 28/28 | 0/0 | 101.144/101.144 | 0.003455/0.003455 | 0.349460/0.349460 | 0/0 |
| 0.70-100 | 50/50 | 0/0 | 30/30 | 0/0 | 179.843/179.843 | 0.001866/0.001866 | 0.335619/0.335619 | 0/0 |
| 0.75-50 | 25/25 | 0/0 | 24/24 | 0/0 | 59.582/59.582 | 0.008827/0.008827 | 0.525934/0.525934 | 0/0 |
| 0.75-100 | 25/25 | 0/0 | 24/24 | 0/0 | 59.582/59.582 | 0.008827/0.008827 | 0.525934/0.525934 | 5/5 |
| 0.80-50 | 11/11 | 0/0 | 11/11 | 0/0 | 4.311/4.311 | 0.188476/0.188476 | 0.812523/0.812523 | 5/5 |
| 0.80-100 | 11/11 | 0/0 | 11/11 | 0/0 | 4.311/4.311 | 0.188476/0.188476 | 0.812523/0.812523 | 5/5 |
| 0.85-50 | 2/2 | 0/0 | 2/2 | 0/0 | 1.208/1.208 | 0.791700/0.791700 | 0.956506/0.956506 | 5/5 |
| 0.85-100 | 2/2 | 0/0 | 2/2 | 0/0 | 1.208/1.208 | 0.791700/0.791700 | 0.956506/0.956506 | 5/5 |

All buckets (dog-NO, fav-NO, spread YES, total, ML, unclassified and other sports) have zero candidate and selected drops/adds and zero common-leg cal_use changes. At floor .70 each candidate set includes one dog-NO, one fav-NO, one unclassified spread and three totals; no spread YES or ML. The .70 selected sets contain all six. At higher floors no classified dog-NO or fav-NO survives. Common CBB ticker, ask, bucket and B/C cal_use values, plus complete diff details and bucket counts, are in `dry_bc_comparison.json`. For the common dog-NO and fav-NO legs, p_cal caps both policies at 0.733950; the other common CBB legs use identical haircuts under B and C.

## November retrospective forecast scores

From `exp176_cbb_common.build()` on the specified replay parquet, tight book (≤.05) and ask ≥.80, each eligible side scored separately. Forecast is clip(ask − haircut, 1e-6, 1−1e-6); ML is included overall with no haircut. Brier and log loss are unweighted leg averages; rows from the same game are correlated. Full window is descriptive, not independent: C rates were chosen from it. Nov 21–27 is only a weak stability check inside the discovery window; Nov 1–13 is an in-window stress check.

### Nov 1–27: descriptive

| Bucket | n | games | days | Brier B → C | Log loss B → C |
|---|---:|---:|---:|---:|---:|
| overall | 13434 | 1145 | 27 | 0.093534 → 0.093463 | 0.326174 → 0.326321 |
| spread dog-NO | 2106 | 851 | 27 | 0.090032 → 0.089763 | 0.315278 → 0.314194 |
| spread fav-NO | 2714 | 941 | 27 | 0.078339 → 0.078200 | 0.284443 → 0.286012 |
| spread YES | 603 | 319 | 26 | 0.087408 → 0.087408 | 0.311886 → 0.311886 |
| totals | 6507 | 1090 | 27 | 0.104626 → 0.104626 | 0.359616 → 0.359616 |
| unclassified | 594 | 144 | 26 | 0.093446 → 0.093446 | 0.330070 → 0.330070 |
| ML | 910 | 469 | 26 | 0.071755 → 0.071755 | 0.243646 → 0.243646 |

### Nov 21–27: weak stability check

| Bucket | n | games | days | Brier B → C | Log loss B → C |
|---|---:|---:|---:|---:|---:|
| overall | 4183 | 317 | 7 | 0.095501 → 0.095314 | 0.333263 → 0.332418 |
| spread dog-NO | 703 | 268 | 7 | 0.111060 → 0.110243 | 0.379619 → 0.374043 |
| spread fav-NO | 867 | 288 | 7 | 0.079966 → 0.079727 | 0.289294 → 0.289737 |
| spread YES | 112 | 55 | 7 | 0.086362 → 0.086362 | 0.317532 → 0.317532 |
| totals | 2214 | 311 | 7 | 0.101053 → 0.101053 | 0.349435 → 0.349435 |
| unclassified | 123 | 24 | 7 | 0.070477 → 0.070477 | 0.258497 → 0.258497 |
| ML | 164 | 83 | 7 | 0.060971 → 0.060971 | 0.215503 → 0.215503 |

### Nov 1–13: stress check

| Bucket | n | games | days | Brier B → C | Log loss B → C |
|---|---:|---:|---:|---:|---:|
| overall | 4857 | 530 | 13 | 0.085426 → 0.085510 | 0.300676 → 0.302126 |
| spread dog-NO | 740 | 351 | 13 | 0.058166 → 0.058951 | 0.217287 → 0.224491 |
| spread fav-NO | 981 | 396 | 13 | 0.081164 → 0.080984 | 0.292703 → 0.294449 |
| spread YES | 302 | 171 | 12 | 0.085800 → 0.085800 | 0.308684 → 0.308684 |
| totals | 2084 | 482 | 13 | 0.104958 → 0.104958 | 0.357836 → 0.357836 |
| unclassified | 244 | 83 | 12 | 0.082943 → 0.082943 | 0.302537 → 0.302537 |
| ML | 506 | 264 | 12 | 0.054086 → 0.054086 | 0.196988 → 0.196988 |

On the leftover builder grid the side-aware change is a no-op because the only remaining classified spread-NO candidates (UCD8 dog-NO ask 0.88 and UTRGV16 fav-NO ask 0.89) are both capped at p_cal 0.73395, which is below both ask-0.02 and ask-0.035. In the full copied cbbpool, 40 of 724 legs with a p_cal would change cal_use under C (12 dog-NO, 28 fav-NO); those rungs are almost all already used, pending, or filtered before the candidate set. That full-pool count is context only and is not a pick diff.

## Independent check (Codex Manager, 11:40 PM PT)

Re-ran the 7 tests (all passed) and `patch -p1 --dry-run` for option C on current HEAD (clean; live `build5.py` left untouched, no live `cbb_haircut.py`). Recomputed the Nov 1–27 / Nov 21–27 / Nov 1–13 Brier and log-loss overall and dog-NO / fav-NO / totals / ML figures from `exp176_cbb_common.build()`; they match IMPACT_C.md and holdout_c.json. Days stay inside 2026-11-01..2026-11-27. No Dec 4+ or sealed looks were scored. Unique-ticker spread-NO classes in the live cbbpool copy are 67 dog / 124 favourite / 24 unclassified, matching dry_bc_comparison.json.
