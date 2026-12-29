# W2-D27 — Role-Locked Player Floors with Close-Spread Q4 Safety

Research only. No bets, no live/model changes, no external messages, no git commit/push. Read-only inputs; new files only inside `research/freebuff_runs/`. Generated: 2026-12-27T21:18:28.312650+00:00

## Verdict

**No deployable edge (EDGE=False). No actionable rule made money out-of-sample on independent data.**

- The only positive out-of-sample real-Kalshi cell is the same post-hoc rule from `outputs/win_on_85_95_legs.md`: `KXNBAREB YES (player over), line 3.5-4.5 (in this panel only line 3.5 = 4+ rebounds), ask 0.85<a<=0.90`. On F3 (Dec-2026, cutoff <= 2026-12-26) it gives n=96 / 70 games / 17 dates, mean ask 0.884, hit 95.8%, fee ROI +7.3% (train +5.7%, test +8.3%, n=60). It is **not deployable**: on 2023-24..2025-26 real-vig book outcomes the same line bucket (selection by 85-90c fair; outcome-only, no ROI claim) hits 87.4% (n=1960, seasons 86.3% / 86.9% / 89.1%), at/below the ~88.5-89.2c break-even; on real Kalshi forward legs (Dec 2026) the narrow pool loses after the RFQ haircut at k=3-12 (-1.7% to -8.2%); and adjacent lines are negative or worse.
- Broad role-locked NBA floors at 85-90c and 90-95c are mostly flat-to-negative after Kalshi fees: only KXNBAREB line 3.5 at 85-90 is positive; 90-95c is negative for every market except the small KXNBAREB 3.5 slice (+2.8%, q=0.51). Role-lock raises hit rates in AST/PTS/REB (+2 to +6pp) but not 3PT (non-role n=61 hit 96.7%) and the ask already prices most of it.
- Close pregame spreads reduce losses (NBA 85-90c: spread<=3 ROI +2.3% vs mismatch -1.2%; role+spread<=3 +4.4% test +7.6%, t=1.45, q=0.58; at 90-95c mismatch >3 is reliably negative -3.4%, BH q=0.044). Close-spread is a useful safety filter, not a standalone edge.
- NFL/PRA/NHL YES floors at 85-95c cannot be tested with real Kalshi prices at meaningful n: PRA 44 legs total across all extra sources; NFL passing 22 legs; NHL SOG zero; NHL points YES 85-95 = 1 F3 leg (Kalshi quotes high-price NHL points almost only on the NO side). Available real-vig book and real-Kalshi samples are negative or insignificant.
- Protected (*PROT) legs have real prices but do not beat regular legs on recorded outcomes (same asks, lower hit rates in most cells; e.g. combo-legs NBA AST 90-95 PROT hit 82.1% vs regular 94.0%, PTS 90-95 79.5% vs 87.3%). Per FBQ-742, *PROT adds only 1H early-exit protection (missed line settles to scalar p0); the recorded hit/miss flag cannot credit that scalar, so no protected edge is claimed.
- Ticket construction after real fees + empirical RFQ haircut: broad NBA 85-95 pools lose at 3/5/8/12 legs (-11.6% to -17.3% for role-locked test pool); combo-legs, legs-all and protected pools lose at every leg count; only the narrow KXNBAREB 3.5 85-90 test pool stays positive (+11.6% at k=3, +11.1% k=5, +11.1% k=8, +27.0% k=12; 4 date clusters at k=12, 45 games, heavy reuse), and its forward-legs counterpart loses after haircut.

## 1. Strongest counterargument first

- **The candidate is a single-month selection artifact.** The F3 candidate is 102 legs over 17 dates; with the prior report's spread<=0.05 filter it is exactly n=96 / 70 games / 17 dates, hit 95.8%, ROI +7.3%, matching the prior n=96 / +7.3%. Across 3 prior seasons (466 dates) the same line bucket at 85-90c fair hits only 87.45%; at an 88.4c ask plus ~0.8c fee break-even is ~89.2%. The 96-98% F3 hit rate is 8-10pp above prior seasons and is not reproduced.
- **All tested real-vig book high-price cells are negative or insignificant.** NFL book_contract YES 85-90: reception yards -12.7% (n=31), receptions -2.4% (n=75), rush yards -17.8% (n=15); the only positive role cell (receptions, role-locked n=58, +4.8%, t=1.36, q=0.57) is not significant. NFL 80-85 cells are decisively negative (receptions -13.3%, q=0.017; spread<=3 -14.2%, q=0.007). NHL YES 85-90 is n=3 (hit 1/3).
- **Delta between close and mismatch games is modest and unstable.** At 85-90c role-locked, spread<=6 gives +1.3% (test +2.6%, t=0.84) vs mismatch +0.4% (test -3.5%); the cleanest positive is role+spread<=3 at 85-90 (+4.4%, n=218, 33 games, q=0.58). This does not survive BH as a standalone rule and spread<=9 removes the effect.
- **The 90-95c band is where high-price legs reliably lose.** Unfiltered NBA 90-95 mismatch >3 is -3.4% (BH q=0.044, t=-3.58); NBA REB 90-95 base is -1.6%; NBA PTS 90-95 role is -4.8% (n=100); NBA 3PT 90-95 role -1.6%. Adding price above 90c without the narrow line-3.5 exception increases vig + overround loss.
- **Coverage gates fail for mandated markets.** The F3 panel has 18 ET dates / 16,374 settled YES legs (32,748 sides counting NO) through 2026-12-25, but only 1,854 YES legs in 85-95 (1,077 at 85-90; 777 at 90-95), all NBA except 1 NHL leg. NFL player props, NBA PRA, NHL SOG are absent from `quote_time_log`; extra sources give only 44 PRA and 22 NFL passing legs at 85-95. No claim can be made that those mandates were refuted; they are data gaps.

## 2. Data audit and guardrails

- **Real Kalshi F3 panel:** `quote_time_log/log/*.parquet` latest pregame snapshot per ticker+side (min minutes_to_tip), settled from `results.jsonl`, UTC `game_start_utc` -> ET `slate_date`, cutoff `<= 2026-12-26`. Pregame YES settled rows=16,374; ET dates=18 (2026-12-03..2026-12-25); 85-95 band rows=1854 (85-90=1077, 90-95=777); spread<=0.05 rows=1781 (96.1%). Full multi-date F3 gate met (18 ET dates >=15; 32,748 settled side-legs >=23k, 16,374 unique settled props). Covers NBA PTS/REB/AST/3PT + NHL PTS only.
- **Extra real-Kalshi sources (secondary, labelled):** `legs_all.jsonl` real ticket legs (deduped repeated legs by ticker; 492 regular + 294 PROT floor rows in 85-95), `kalshi_combo_legs.parquet` graded combo legs (deduped by market_ticker; 959 regular floor rows + protected), `fs_parlay_forward_legs.parquet` (`price_source=kalshi_ask`; 1,025 NBA YES 85-95 legs Dec 1-16). All ask_valid=real asks; no synthetic ask used.
- **Historical real-vig book:** `fs_parlay_legs.parquet` `price_source in {book_contract, consensus_main}` only; YES 0.80-96 rows=461 (NFL 446, NHL 15, NBA 0 — book data never quotes NBA YES >=0.85; `odds_hist_nba_closing` max over implied 0.78). `translated_main_fair` (242,223 selected NBA YES rows) used ONLY for outcome hit-rate replication; **no ROI claim** and excluded from all ROI cells.
- **Role evidence (strictly lagged pregame):** F3 NBA prior box features strictly before slate_date (n_prior, prior minutes mean/CV, starter rate, prior stat mean/SD, floor z=(line-mean)/sd, prior over rate) + `proj_minutes` / `injury_status`; F3 NHL prior box TOI/points/skater flag; historical `f_*` lagged features. Box NBA names match 269/270 F3 players. No current-game starter/minutes/actual used as features.
- **Close-spread:** pregame spread magnitude from real Kalshi `KXNBASPREAD/KXNFLSPREAD/KXNHLSPREAD` latest pregame snapshot, mid crossing 0.5, 208 F3 prop games matched (1.0); 314 Dec-2026 games total for extra panel. Historical NFL uses `f_abs_spread`.
- **Fees/ROI:** exact taker `ceil(7*p*(1-p)*100)/100` per $1 contract; ROI=(hit-ask-fee)/ask; no maker claim, so no `maker_fill_simulator` run. Date-cluster and game-cluster t-stats (t with df=date clusters-1); BH q across all 351 single-leg formal tests.
- **Guardrails:** no `master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, recorders, :8787, live models, or bets. `odds_hist.db` opened read-only (`?mode=ro`, PRAGMA query_only) only for schema/coverage checks. No git commit/push. No existing git-tracked report overwritten (`w2_d27_floors_report.md` and outputs copy untracked at start). No secrets printed.
- **Agent37 offload:** ticket Monte Carlo (B=1000, 37 pool/split keys, 3/5/8/12 legs) ran remotely in 26s (~$0.00022); local Python stayed lightweight.

## 3. Walk-forward splits and multiple-testing ledger

- F3 chronological split: train 2026-12-03..2026-12-12 (9 dates), test 2026-12-13..2026-12-25 (8 dates). Extra real Kalshi/forward: train <= 2026-12-12, test > 2026-12-12. Historical: train 2023-24+2024-25, test 2025-26.
- Predeclared families: F3 base sport x series x band; role-locked; floor-distance; NBA spread cuts <=3/<=6/<=9 and mismatch; KXNBAREB line buckets and candidate rules; extra base/role/spread/protected/replication; historical NFL/NHL real-vig cells; historical NBA outcome-only replication.
- Formal single-leg tests logged: **351** (321 ROI-based, 30 outcome-only). p<=0.05: **54**; BH q<=0.05: **22**; certified (q<=0.05, n>=50, >=5 dates, ROI>0): **5**, all the same F3 KXNBAREB line-3.5 (4+ rebounds) 85-90c slice and its post-hoc subsets. Ticket configurations logged separately: **143** (`family=TICKET_SIM`). Ledger: append-only `experiment_log.jsonl` via `frozen_evaluator.append_log`; revised EX rows for deduplicated `legs_all` were appended with the same variant_id (latest authoritative in `frozen_evaluator.multiplicity`).

## 4. Replication of the post-hoc KXNBAREB candidate

| rule | n | games | dates | ask | hit | fee ROI | t(date) | BH q | train ROI | test n | test hit | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3 base (ask 0.85<a<=0.90) | 102 | 71 | 17 | 0.884 | 96.1% | +7.6% | 3.69 | 0.035 | +6.0% | 65 | 96.9% | +8.5% |
| F3 spread<=0.05 (exact prior rule) | 96 | 70 | 17 | 0.884 | 95.8% | +7.3% | - | - | +5.7% | 60 | 96.7% | +8.3% |
| F3 role-locked | 65 | 52 | 17 | 0.884 | 96.9% | +8.4% | 3.57 | 0.042 | +3.9% | 37 | 100.0% | +11.8% |
| F3 floor_far (z<=-0.8 or prior_over>=0.85) | 81 | 60 | 17 | 0.883 | 98.8% | +10.7% | 7.40 | 0.000 | +8.5% | 49 | 100.0% | +12.1% |
| F3 close spread <=6 | 54 | 39 | 16 | 0.885 | 96.3% | +7.6% | 3.00 | 0.104 | +3.3% | 28 | 100.0% | +11.6% |
| F3 band 90-95 | 79 | 60 | 17 | 0.926 | 96.2% | +2.8% | 1.60 | 0.511 | +3.7% | 47 | 95.7% | +2.1% |

**Adjacent F3 KXNBAREB lines at 85-90c (and 90-95c):**
| line interval (right-closed) | band | n | games | dates | ask | hit | fee ROI | t | BH q | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.5-1.5 | 85-90 | 248 | 98 | 17 | 0.883 | 85.9% | -3.9% | -1.41 | 0.570 | -6.0% |
| 0.5-1.5 | 90-95 | 223 | 98 | 17 | 0.928 | 91.0% | -3.0% | -1.76 | 0.440 | -1.3% |
| 2.5-3.5 | 85-90 | 102 | 71 | 17 | 0.884 | 96.1% | +7.6% | 3.69 | 0.035 | +8.5% |
| 2.5-3.5 | 90-95 | 79 | 60 | 17 | 0.926 | 96.2% | +2.8% | 1.60 | 0.511 | +2.1% |
| 4.5-5.5 | 85-90 | 23 | 23 | 10 | 0.880 | 87.0% | -2.5% | -0.24 | 1.000 | -9.8% |
| 4.5-5.5 | 90-95 | 18 | 17 | 11 | 0.926 | 88.9% | -4.8% | -0.63 | 0.874 | -3.8% |
| 6.5-7.5 | 85-90 | 24 | 23 | 14 | 0.877 | 75.0% | -15.8% | -1.64 | 0.511 | -20.1% |
| 6.5-7.5 | 90-95 | 3 | 3 | 3 | 0.920 | 100.0% | +7.6% | 76086956.52 | 0.000 | +7.6% |

Note: F3 KXNBAREB YES lines present in 85-90 are 1.5 (n=248), 3.5 (n=102), 5.5 (n=23), 7.5 (n=24); the candidate line 3.5-4.5 contains line 3.5 only (4+ rebounds). So the “adjacent” 2.5-3.5 mask is the same 102 legs, not an independent line; the true adjacent lines 1.5 and 5.5 and 7.5 are not positive.

**Other seasons / other real-Kalshi slices:**
| variant | n | games | dates | ask | hit | fee ROI | t | BH q | train ROI | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EX_D_forward_nbareb_lines|line_bucket=3.5-4.5|band=85-90 | 62 | 42 | 12 | 0.882 | 90.3% | +1.3% | 0.33 | 0.968 | -1.5% | 13 | +11.9% |
| EX_D_forward_nbareb_lines|line_bucket=3.5-4.5|band=90-95 | 44 | 33 | 13 | 0.927 | 97.7% | +4.4% | 1.65 | 0.511 | +3.8% | 9 | +6.7% |
| legsall_nbareb_35_45_85_90 | 12 | 11 | 4 | 0.887 | 91.7% | +2.3% | 0.24 | 1.000 | -14.6% | 8 | +10.8% |

Historical NBA outcome-only replication (2023-24..2025-26, `translated_main_fair` selection only, **NO ROI claim**): candidate hit 87.45% (n=1960, 451 dates, 1046 games); by season 2023-24 86.25% (n=618), 2024-25 86.92% (n=665), 2025-26 89.07% (n=677). Role-locked subset hits 88.71% (n=1240, test 91.26% n=446); role-locked + floor_far has only n=5 (60.0%). At 88.4c ask and ~0.8c fee, break-even hit is ~89.2%, so the full historical bucket is negative and the role subset is at break-even before any model risk. Adjacent historical line hit rates: line 1.5 90.5%, 2.5 87.5%, 3.5 87.1%, 4.5 87.9%, 5.5 82.9%, 7.5 88.0% — no anomaly at the candidate bucket.

## 5. Role-locked floors by market (F3 real Kalshi YES, 85-90c and 90-95c)

| cell | n | games | dates | ask | hit | fee ROI | t | BH q | train ROI | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sport=NBA|series=KXNBA3PT|band=80-85 | 294 | 103 | 17 | 0.825 | 81.0% | -3.7% | -2.48 | 0.201 | -1.9% | 184 | -4.8% |
| sport=NBA|series=KXNBA3PT|band=85-90 | 231 | 102 | 17 | 0.881 | 92.2% | +3.5% | 2.41 | 0.215 | +4.0% | 138 | +3.2% |
| sport=NBA|series=KXNBA3PT|band=90-95 | 141 | 84 | 16 | 0.922 | 90.8% | -2.6% | -1.10 | 0.680 | -3.5% | 93 | -2.2% |
| sport=NBA|series=KXNBAAST|band=80-85 | 164 | 86 | 17 | 0.827 | 81.1% | -3.7% | -1.08 | 0.680 | -8.6% | 94 | -0.1% |
| sport=NBA|series=KXNBAAST|band=85-90 | 194 | 96 | 17 | 0.883 | 89.2% | -0.0% | -0.02 | 1.000 | +2.1% | 117 | -1.5% |
| sport=NBA|series=KXNBAAST|band=90-95 | 196 | 100 | 17 | 0.931 | 91.3% | -3.0% | -1.88 | 0.392 | -2.9% | 126 | -3.0% |
| sport=NBA|series=KXNBAPTS|band=80-85 | 330 | 100 | 17 | 0.826 | 81.5% | -3.1% | -1.23 | 0.628 | +0.8% | 201 | -5.6% |
| sport=NBA|series=KXNBAPTS|band=85-90 | 254 | 100 | 17 | 0.879 | 87.8% | -1.2% | -0.72 | 0.813 | -1.5% | 157 | -1.1% |
| sport=NBA|series=KXNBAPTS|band=90-95 | 117 | 74 | 17 | 0.925 | 89.7% | -3.9% | -1.39 | 0.570 | -1.1% | 78 | -5.4% |
| sport=NBA|series=KXNBAREB|band=80-85 | 329 | 106 | 17 | 0.827 | 81.2% | -3.6% | -1.51 | 0.541 | -4.1% | 195 | -3.2% |
| sport=NBA|series=KXNBAREB|band=85-90 | 397 | 107 | 17 | 0.883 | 87.9% | -1.6% | -0.78 | 0.809 | -0.1% | 221 | -2.8% |
| sport=NBA|series=KXNBAREB|band=90-95 | 323 | 107 | 17 | 0.927 | 92.3% | -1.6% | -1.49 | 0.551 | -3.3% | 207 | -0.6% |
| sport=NBA|series=KXNBA3PT|band=85-90|role_locked=False | 61 | 48 | 17 | 0.883 | 96.7% | +8.5% | 3.31 | 0.065 | +3.6% | 34 | +12.3% |
| sport=NBA|series=KXNBA3PT|band=85-90|role_locked=True | 170 | 95 | 17 | 0.881 | 90.6% | +1.7% | 0.85 | 0.774 | +4.1% | 104 | +0.2% |
| sport=NBA|series=KXNBA3PT|band=90-95|role_locked=False | 32 | 28 | 13 | 0.922 | 87.5% | -6.1% | -1.01 | 0.697 | -7.5% | 18 | -5.0% |
| sport=NBA|series=KXNBA3PT|band=90-95|role_locked=True | 109 | 74 | 16 | 0.922 | 91.7% | -1.6% | -0.62 | 0.874 | -1.8% | 75 | -1.5% |
| sport=NBA|series=KXNBAAST|band=85-90|role_locked=False | 48 | 41 | 15 | 0.880 | 87.5% | -1.7% | -0.32 | 0.970 | +2.6% | 25 | -5.6% |
| sport=NBA|series=KXNBAAST|band=85-90|role_locked=True | 146 | 89 | 17 | 0.884 | 89.7% | +0.5% | 0.18 | 1.000 | +1.9% | 92 | -0.3% |
| sport=NBA|series=KXNBAAST|band=90-95|role_locked=False | 51 | 46 | 15 | 0.927 | 88.2% | -6.0% | -1.29 | 0.616 | -8.9% | 30 | -3.9% |
| sport=NBA|series=KXNBAAST|band=90-95|role_locked=True | 145 | 89 | 17 | 0.932 | 92.4% | -2.0% | -1.19 | 0.644 | -0.4% | 96 | -2.8% |
| sport=NBA|series=KXNBAPTS|band=85-90|role_locked=False | 69 | 55 | 17 | 0.874 | 84.1% | -5.0% | -0.88 | 0.766 | -11.4% | 45 | -1.5% |
| sport=NBA|series=KXNBAPTS|band=85-90|role_locked=True | 185 | 91 | 17 | 0.881 | 89.2% | +0.1% | 0.06 | 1.000 | +1.8% | 112 | -0.9% |
| sport=NBA|series=KXNBAPTS|band=90-95|role_locked=False | 17 | 16 | 11 | 0.921 | 94.1% | +1.2% | 0.18 | 1.000 | +8.4% | 11 | -2.7% |
| sport=NBA|series=KXNBAPTS|band=90-95|role_locked=True | 100 | 69 | 16 | 0.925 | 89.0% | -4.8% | -1.41 | 0.570 | -2.8% | 67 | -5.8% |
| sport=NBA|series=KXNBAREB|band=85-90|role_locked=False | 168 | 82 | 16 | 0.882 | 84.5% | -5.3% | -1.99 | 0.369 | -4.7% | 95 | -5.7% |
| sport=NBA|series=KXNBAREB|band=85-90|role_locked=True | 229 | 98 | 17 | 0.883 | 90.4% | +1.1% | 0.46 | 0.950 | +3.2% | 126 | -0.6% |
| sport=NBA|series=KXNBAREB|band=90-95|role_locked=False | 99 | 67 | 17 | 0.924 | 92.9% | -0.5% | -0.26 | 0.994 | -7.9% | 71 | +2.4% |
| sport=NBA|series=KXNBAREB|band=90-95|role_locked=True | 224 | 99 | 17 | 0.928 | 92.0% | -2.0% | -1.42 | 0.566 | -1.8% | 136 | -2.1% |

Floor-distance (`floor_far`: z<=-0.8 or prior_over>=0.85): helps hit rate (e.g. 3PT 85-90 +4.7% ROI, n=208, q=0.16; REB 85-90 still -0.8%; PTS 85-90 +0.3%; AST 85-90 +0.4%) but is mostly priced; 90-95 floor_far cells are negative (-2.2% 3PT, -3.0% AST, -4.6% PTS, -1.7% REB). No floor-distance rule is BH-certified.

## 6. Close-spread vs mismatch (Q4/garbage-time test)

| NBA F3 cut | n | dates | ask | hit | fee ROI | t | BH q | test ROI |
|---|---|---|---|---|---|---|---|---|
| 3 band=85-90 spread_le3=False | 748 | 16 | 0.882 | 88.1% | -1.2% | -1.00 | 0.699 | -2.3% |
| 3 band=85-90 spread_le3=True | 328 | 14 | 0.881 | 91.2% | +2.3% | 1.29 | 0.616 | +3.5% |
| 3 band=90-95 spread_le3=False | 547 | 16 | 0.926 | 90.5% | -3.4% | -3.58 | 0.044 | -3.7% |
| 3 band=90-95 spread_le3=True | 230 | 14 | 0.928 | 93.5% | -0.3% | -0.14 | 1.000 | +2.2% |
| 6 band=85-90 spread_le6=False | 455 | 13 | 0.881 | 88.6% | -0.6% | -0.43 | 0.958 | -3.2% |
| 6 band=85-90 spread_le6=True | 621 | 17 | 0.882 | 89.4% | +0.2% | 0.14 | 1.000 | +1.5% |
| 6 band=90-95 spread_le6=False | 308 | 13 | 0.927 | 89.9% | -4.1% | -1.99 | 0.380 | -3.0% |
| 6 band=90-95 spread_le6=True | 469 | 17 | 0.927 | 92.3% | -1.4% | -0.88 | 0.766 | -1.6% |
| 9 band=85-90 spread_le9=False | 286 | 10 | 0.882 | 89.2% | +0.0% | 0.02 | 1.000 | -3.7% |
| 9 band=85-90 spread_le9=True | 790 | 17 | 0.882 | 89.0% | -0.2% | -0.18 | 1.000 | +0.4% |
| 9 band=90-95 spread_le9=False | 178 | 10 | 0.927 | 92.1% | -1.7% | -0.74 | 0.813 | -1.5% |
| 9 band=90-95 spread_le9=True | 599 | 17 | 0.927 | 91.2% | -2.7% | -2.54 | 0.183 | -2.5% |

Role-locked + close spread (F3 NBA): 85-90 spread<=3 +4.4% (n=218, 33 games, q=0.58, test +7.6% n=104, t=2.27); 85-90 spread<=6 +1.3% (n=416, test +2.6%); 90-95 spread<=3 -1.2% vs mismatch >3 -3.0%; spread<=6 -1.7% vs mismatch -3.5%; spread<=9 -2.7% vs mismatch -1.5%. Mismatch (>3) at 90-95 is reliably negative (BH q=0.044). Direction supports close-game safety, but the positive close-cell is not BH-certified and is driven by the line-3.5 REB bucket.

NFL/other close-spread: historical real-vig book NFL 85-90 all spread groups are negative (<=3 -7.1% n=51; 3-7 -6.9% n=47; >7 -6.5% n=23), showing no mismatch penalty in that book sample; 80-85 spread<=3 is -14.2% (BH q=0.007). Extra real-Kalshi Dec-2026 NFL cells are tiny (combo_legs only 20 RECYDS 85-90; legs_all NFL 4-5 rows per market); no significant NFL close-spread result exists.

## 7. NFL / PRA / NHL coverage and results

| mandated market | real Kalshi F3 85-95 | extra real Kalshi 85-95 (regular, deduped) | historical real-vig book 85-90 | result |
|---|---|---|---|---|
| NBA PTS/REB/AST/3PT YES | 1,076 / 777 legs | legs_all 492 floor rows; combo 959; forward 1,025 | book has 0 YES >=85 | only REB line 3.5 85-90 positive in F3; others flat/negative |
| NBA PRA YES | 0 (not in quote_time_log) | 44 rows total (legs_all 8, combo 9, combo PROT 27) | 0 | insufficient; observed ROI negative (-22% to -35%) |
| NFL rush/rec/pass YES | 0 (not in quote_time_log) | rush 7, rec 10, rec yds 26, pass yds 12 | 121 YES 85-90 (rec yds 31, rec 75, rush 15) | book cells negative except receptions role-locked +4.8% (n=58, q=0.57); passing n=22 total |
| NHL SOG/points YES | 1 leg (points 85-90) | 0 in 85-95 | 15 rows (points 13, SOG 2; 85-90 only 3) | cannot test: no real Kalshi YES 85-95 coverage; book n=3 at 85-90 (hit 1/3) |

NHL filter evidence: `quote_time_log` has no confirmed-goalie field and only 1 YES band leg; historical `f_backup==0 & f_toi>=15 & f_pp_toi>=1` role/goalie cell in NHL points 80-85 is n=7, hit 71.4%, ROI -14.4% (n=3 at 85-90, hit 33%). No confirmed-goalie YES-floor edge can be established.

## 8. Protected vs regular settlement (actual *PROT prices and outcomes)

| source | market | band | type | n | games | dates | ask | hit | fee ROI | t | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| combo_legs | KXNBA3PT | 85-90 | regular | 121 | 70 | 21 | 0.882 | 90.9% | +2.0% | 0.58 | 0.886 |
| combo_legs | KXNBA3PT | 85-90 | PROT | 28 | 22 | 4 | 0.880 | 85.7% | -3.7% | -0.77 | 0.832 |
| combo_legs | KXNBA3PT | 90-95 | regular | 72 | 58 | 20 | 0.924 | 93.1% | -0.4% | -0.10 | 1.000 |
| combo_legs | KXNBA3PT | 90-95 | PROT | 40 | 23 | 4 | 0.929 | 95.0% | +1.2% | 0.62 | 0.886 |
| combo_legs | KXNBAAST | 85-90 | regular | 70 | 53 | 18 | 0.883 | 85.7% | -3.9% | -0.80 | 0.802 |
| combo_legs | KXNBAAST | 85-90 | PROT | 28 | 16 | 6 | 0.882 | 92.9% | +4.0% | 0.85 | 0.802 |
| combo_legs | KXNBAAST | 90-95 | regular | 83 | 67 | 24 | 0.932 | 94.0% | -0.2% | -0.10 | 1.000 |
| combo_legs | KXNBAAST | 90-95 | PROT | 39 | 22 | 4 | 0.926 | 82.1% | -12.6% | -1.84 | 0.556 |
| combo_legs | KXNBAPRA | 85-90 | regular | 8 | 4 | 3 | 0.874 | 62.5% | -29.2% | -1.56 | 0.644 |
| combo_legs | KXNBAPRA | 85-90 | PROT | 10 | 8 | 4 | 0.880 | 70.0% | -22.0% | -1.82 | 0.556 |
| combo_legs | KXNBAPTS | 85-90 | regular | 78 | 59 | 18 | 0.880 | 89.7% | +0.9% | 0.34 | 0.962 |
| combo_legs | KXNBAPTS | 85-90 | PROT | 43 | 24 | 4 | 0.877 | 81.4% | -8.5% | -1.84 | 0.556 |
| combo_legs | KXNBAPTS | 90-95 | regular | 63 | 51 | 19 | 0.923 | 87.3% | -6.5% | -1.29 | 0.616 |
| combo_legs | KXNBAPTS | 90-95 | PROT | 39 | 25 | 5 | 0.927 | 79.5% | -15.2% | -4.01 | 0.150 |
| combo_legs | KXNBAREB | 85-90 | regular | 182 | 104 | 25 | 0.883 | 90.1% | +1.0% | 0.40 | 0.958 |
| combo_legs | KXNBAREB | 85-90 | PROT | 48 | 24 | 5 | 0.882 | 85.4% | -4.2% | -1.27 | 0.662 |
| combo_legs | KXNBAREB | 90-95 | regular | 238 | 128 | 27 | 0.929 | 95.8% | +2.1% | 1.37 | 0.570 |
| combo_legs | KXNBAREB | 90-95 | PROT | 92 | 34 | 5 | 0.926 | 89.1% | -4.9% | -2.31 | 0.392 |
| legs_all | KXNBA3PT | 85-90 | regular | 73 | 44 | 12 | 0.883 | 91.8% | +2.8% | 0.73 | 0.813 |
| legs_all | KXNBA3PT | 85-90 | PROT | 24 | 19 | 3 | 0.882 | 87.5% | -1.9% | -0.37 | 0.969 |
| legs_all | KXNBA3PT | 90-95 | regular | 39 | 30 | 9 | 0.922 | 92.3% | -0.9% | -0.19 | 1.000 |
| legs_all | KXNBA3PT | 90-95 | PROT | 34 | 19 | 3 | 0.927 | 94.1% | +0.5% | 0.21 | 1.000 |
| legs_all | KXNBAAST | 85-90 | regular | 38 | 27 | 9 | 0.887 | 81.6% | -8.9% | -1.57 | 0.551 |
| legs_all | KXNBAAST | 85-90 | PROT | 24 | 13 | 4 | 0.885 | 95.8% | +7.1% | 2.83 | 0.369 |
| legs_all | KXNBAAST | 90-95 | regular | 39 | 31 | 11 | 0.924 | 92.3% | -1.1% | -0.30 | 0.977 |
| legs_all | KXNBAAST | 90-95 | PROT | 30 | 18 | 4 | 0.925 | 76.7% | -18.3% | -4.01 | 0.215 |
| legs_all | KXNBAPRA | 85-90 | PROT | 8 | 6 | 2 | 0.883 | 75.0% | -16.4% | -2.22 | 0.662 |
| legs_all | KXNBAPTS | 85-90 | regular | 46 | 36 | 11 | 0.880 | 89.1% | +0.2% | 0.07 | 1.000 |
| legs_all | KXNBAPTS | 85-90 | PROT | 31 | 19 | 3 | 0.879 | 77.4% | -13.2% | -4.23 | 0.329 |
| legs_all | KXNBAPTS | 90-95 | regular | 38 | 32 | 10 | 0.918 | 86.8% | -6.5% | -0.89 | 0.766 |
| legs_all | KXNBAPTS | 90-95 | PROT | 24 | 15 | 4 | 0.928 | 75.0% | -20.1% | -5.08 | 0.144 |
| legs_all | KXNBAREB | 85-90 | regular | 93 | 49 | 11 | 0.885 | 87.1% | -2.7% | -0.80 | 0.803 |
| legs_all | KXNBAREB | 85-90 | PROT | 42 | 21 | 4 | 0.884 | 85.7% | -4.0% | -0.97 | 0.766 |
| legs_all | KXNBAREB | 90-95 | regular | 106 | 60 | 11 | 0.927 | 92.5% | -1.3% | -0.41 | 0.958 |
| legs_all | KXNBAREB | 90-95 | PROT | 73 | 27 | 4 | 0.926 | 89.0% | -4.9% | -1.82 | 0.556 |

Protected asks are similar to regular asks (~0.88-0.93) but recorded hit rates are lower in most cells (AST 90-95 82.1% vs 94.0%; PTS 90-95 79.5% vs 87.3%; REB 90-95 89.1% vs 95.8%; REB 85-90 85.4% vs 90.1%), so recorded ROI is worse or mixed (no cell positive and BH-certified). Per FBQ-742, *PROT only protects a missed line after a 1H-only injury exit by settling to scalar p0; recorded hit/miss flags do not isolate the scalar p0 payment, and protected markets cover only 4-6 dates in these panels. No protected edge is claimed; no net routing recommendation.

## 9. Historical real-vig book cross-check (labelled separately)

| cell | n | games | dates | ask | hit | fee ROI | t | BH q |
|---|---|---|---|---|---|---|---|---|
| HIST_NFL_base|market=player_reception_yds|band=80-85 | 79 | 69 | 39 | 0.819 | 73.4% | -12.4% | -2.04 | 0.312 |
| HIST_NFL_base|market=player_reception_yds|band=85-90 | 31 | 28 | 16 | 0.875 | 77.4% | -12.7% | -1.61 | 0.511 |
| HIST_NFL_base|market=player_receptions|band=80-85 | 194 | 157 | 59 | 0.818 | 72.7% | -13.3% | -3.56 | 0.017 |
| HIST_NFL_base|market=player_receptions|band=85-90 | 75 | 54 | 25 | 0.877 | 86.7% | -2.3% | -0.70 | 0.831 |
| HIST_NFL_base|market=player_rush_yds|band=80-85 | 52 | 50 | 37 | 0.820 | 73.1% | -12.9% | -1.69 | 0.440 |
| HIST_NFL_base|market=player_rush_yds|band=85-90 | 15 | 14 | 8 | 0.879 | 73.3% | -17.8% | -1.19 | 0.662 |
| HIST_NFL_role|market=player_reception_yds|band=80-85|role_locked=False | 12 | 12 | 11 | 0.811 | 66.7% | -20.2% | -1.10 | 0.680 |
| HIST_NFL_role|market=player_reception_yds|band=80-85|role_locked=True | 67 | 59 | 35 | 0.820 | 74.6% | -11.0% | -1.79 | 0.392 |
| HIST_NFL_role|market=player_reception_yds|band=85-90|role_locked=False | 2 | 2 | 2 | 0.870 | 50.0% | -44.2% | -0.77 | 0.886 |
| HIST_NFL_role|market=player_reception_yds|band=85-90|role_locked=True | 29 | 26 | 16 | 0.875 | 79.3% | -10.6% | -1.18 | 0.644 |
| HIST_NFL_role|market=player_receptions|band=80-85|role_locked=False | 56 | 54 | 27 | 0.816 | 64.3% | -23.4% | -2.88 | 0.099 |
| HIST_NFL_role|market=player_receptions|band=80-85|role_locked=True | 138 | 120 | 54 | 0.818 | 76.1% | -9.2% | -2.12 | 0.266 |
| HIST_NFL_role|market=player_receptions|band=85-90|role_locked=False | 17 | 16 | 12 | 0.871 | 64.7% | -26.8% | -1.81 | 0.440 |
| HIST_NFL_role|market=player_receptions|band=85-90|role_locked=True | 58 | 48 | 23 | 0.879 | 93.1% | +4.8% | 1.36 | 0.570 |
| HIST_NFL_role|market=player_rush_yds|band=80-85|role_locked=False | 27 | 26 | 24 | 0.821 | 70.4% | -16.4% | -1.51 | 0.541 |
| HIST_NFL_role|market=player_rush_yds|band=80-85|role_locked=True | 25 | 24 | 20 | 0.820 | 76.0% | -9.0% | -0.73 | 0.813 |
| HIST_NFL_role|market=player_rush_yds|band=85-90|role_locked=False | 9 | 9 | 5 | 0.877 | 77.8% | -12.5% | -0.71 | 0.853 |
| HIST_NFL_role|market=player_rush_yds|band=85-90|role_locked=True | 6 | 6 | 6 | 0.883 | 66.7% | -25.7% | -1.07 | 0.697 |
| HIST_NFL_spread|band=80-85|spread_group=3to7 | 128 | 80 | 38 | 0.818 | 76.6% | -8.4% | -1.23 | 0.625 |
| HIST_NFL_spread|band=80-85|spread_group=gt7 | 72 | 48 | 33 | 0.820 | 68.1% | -19.1% | -2.83 | 0.099 |
| HIST_NFL_spread|band=80-85|spread_group=le3 | 125 | 87 | 45 | 0.818 | 72.0% | -14.2% | -3.98 | 0.007 |
| HIST_NFL_spread|band=85-90|spread_group=3to7 | 47 | 26 | 18 | 0.881 | 83.0% | -6.9% | -1.06 | 0.680 |
| HIST_NFL_spread|band=85-90|spread_group=gt7 | 23 | 15 | 12 | 0.872 | 82.6% | -6.5% | -0.74 | 0.813 |
| HIST_NFL_spread|band=85-90|spread_group=le3 | 51 | 36 | 19 | 0.875 | 82.4% | -7.1% | -1.22 | 0.628 |
| HIST_NFL_8590_role_by_market|market=player_reception_yds|role_locked=False | 2 | 2 | 2 | 0.870 | 50.0% | -44.2% | -0.77 | 0.886 |
| HIST_NFL_8590_role_by_market|market=player_reception_yds|role_locked=True | 29 | 26 | 16 | 0.875 | 79.3% | -10.6% | -1.18 | 0.644 |
| HIST_NFL_8590_role_by_market|market=player_receptions|role_locked=False | 17 | 16 | 12 | 0.871 | 64.7% | -26.8% | -1.81 | 0.440 |
| HIST_NFL_8590_role_by_market|market=player_receptions|role_locked=True | 58 | 48 | 23 | 0.879 | 93.1% | +4.8% | 1.36 | 0.570 |
| HIST_NFL_8590_role_by_market|market=player_rush_yds|role_locked=False | 9 | 9 | 5 | 0.877 | 77.8% | -12.5% | -0.71 | 0.853 |
| HIST_NFL_8590_role_by_market|market=player_rush_yds|role_locked=True | 6 | 6 | 6 | 0.883 | 66.7% | -25.7% | -1.07 | 0.697 |
| HIST_NFL_8590_spread|spread_group=3to7 | 47 | 26 | 18 | 0.881 | 83.0% | -6.9% | -1.06 | 0.680 |
| HIST_NFL_8590_spread|spread_group=gt7 | 23 | 15 | 12 | 0.872 | 82.6% | -6.5% | -0.74 | 0.813 |
| HIST_NFL_8590_spread|spread_group=le3 | 51 | 36 | 19 | 0.875 | 82.4% | -7.1% | -1.22 | 0.628 |
| HIST_NHL_base|market=player_points|band=80-85 | 10 | 10 | 10 | 0.824 | 80.0% | -4.1% | -0.25 | 0.999 |
| HIST_NHL_base|market=player_points|band=85-90 | 3 | 3 | 3 | 0.873 | 33.3% | -63.8% | -1.71 | 0.625 |
| HIST_NHL_base|market=player_shots_on_goal|band=80-85 | 2 | 2 | 2 | 0.824 | 50.0% | -42.8% | -0.72 | 0.917 |
| HIST_NHL_role_goalie_toi|market=player_points|band=80-85|role_locked=False | 3 | 3 | 3 | 0.821 | 100.0% | +19.9% | 11.64 | 0.099 |
| HIST_NHL_role_goalie_toi|market=player_points|band=80-85|role_locked=True | 7 | 7 | 7 | 0.826 | 71.4% | -14.4% | -0.64 | 0.874 |
| HIST_NHL_role_goalie_toi|market=player_points|band=85-90|role_locked=True | 3 | 3 | 3 | 0.873 | 33.3% | -63.8% | -1.71 | 0.625 |
| HIST_NHL_role_goalie_toi|market=player_shots_on_goal|band=80-85|role_locked=False | 1 | 1 | 1 | 0.848 | 100.0% | +16.8% | - | 1.000 |
| HIST_NHL_role_goalie_toi|market=player_shots_on_goal|band=80-85|role_locked=True | 1 | 1 | 1 | 0.800 | 0.0% | -102.5% | - | 1.000 |

All BH q<=0.05 historical cells are negative: NFL receptions 80-85 -13.3% (q=0.017), NFL spread<=3 80-85 -14.2% (q=0.007). The only positive historical cell is NFL receptions role-locked 85-90 (+4.8%, n=58, 48 games, 23 dates, q=0.57); it is not significant and is a selected cell among ~30 historical tests.

## 10. Cross-game ticket construction (3/5/8/12 legs, real Kalshi fees + RFQ haircut)

Agent37 simulation: B=1000 tickets per (pool, split, leg count), one leg per game, one per player/entity, cross-game independent; ticket ask=product of leg asks; fee=`ceil(7*prod*(1-prod)*100)/100`; empirical haircut k=3 10%, k=5 20%, k=8 32.24%, k=12 17.27% (Exp335 sensitivity identical for these k). OOS test period for F3 = 2026-12-13..2026-12-25; extra pools = dates > 2026-12-12.

| pool|split | legs | n tickets | prod ask | ticket hit | ROI no haircut | ROI haircut | cluster t (hc) | date clusters | pool games |
|---|---|---|---|---|---|---|---|---|---|
| f3_nba_all_8595|test | 3 | 1000 | 0.734 | 70.9% | -4.5% | -11.6% | -6.28 | 8 | 67 |
| f3_nba_all_8595|test | 5 | 1000 | 0.598 | 58.0% | -3.8% | -15.4% | -14.32 | 6 | 67 |
| f3_nba_all_8595|test | 8 | 1000 | 0.438 | 43.4% | -2.4% | -16.4% | -39.76 | 5 | 67 |
| f3_nba_all_8595|test | 12 | 1000 | 0.291 | 27.0% | -4.1% | -8.7% | -14.81 | 4 | 67 |
| f3_nba_role_8595|test | 3 | 1000 | 0.740 | 70.6% | -5.4% | -12.4% | -6.17 | 7 | 67 |
| f3_nba_role_8595|test | 5 | 1000 | 0.603 | 56.3% | -6.0% | -17.3% | -24.17 | 7 | 67 |
| f3_nba_role_8595|test | 8 | 1000 | 0.446 | 39.9% | -6.7% | -19.6% | -43.01 | 5 | 67 |
| f3_nba_role_8595|test | 12 | 1000 | 0.299 | 23.0% | -8.9% | -12.9% | -7.72 | 4 | 67 |
| f3_nba_role_8590|test | 3 | 1000 | 0.690 | 72.0% | +1.0% | -6.2% | -4.26 | 7 | 67 |
| f3_nba_role_8590|test | 5 | 1000 | 0.536 | 52.1% | -3.5% | -14.0% | -18.12 | 7 | 67 |
| f3_nba_role_8590|test | 8 | 1000 | 0.368 | 39.4% | +0.6% | -12.1% | -27.22 | 5 | 67 |
| f3_nba_role_8590|test | 12 | 1000 | 0.224 | 21.5% | -2.9% | -6.6% | -10.42 | 4 | 67 |
| f3_nba_role_9095|test | 3 | 1000 | 0.802 | 70.1% | -11.9% | -18.9% | -47.23 | 7 | 67 |
| f3_nba_role_9095|test | 5 | 1000 | 0.692 | 58.0% | -13.2% | -24.8% | -18.19 | 7 | 67 |
| f3_nba_role_9095|test | 8 | 1000 | 0.556 | 36.5% | -21.1% | -32.8% | -37.32 | 5 | 67 |
| f3_nba_role_9095|test | 12 | 1000 | 0.413 | 25.9% | -17.4% | -21.8% | -17.32 | 4 | 67 |
| f3_nba_floorfar_8595|test | 3 | 1000 | 0.739 | 70.4% | -5.5% | -12.6% | -11.17 | 7 | 67 |
| f3_nba_floorfar_8595|test | 5 | 1000 | 0.604 | 57.1% | -5.3% | -16.8% | -11.76 | 6 | 67 |
| f3_nba_floorfar_8595|test | 8 | 1000 | 0.449 | 43.9% | -3.0% | -17.2% | -14.31 | 4 | 67 |
| f3_nba_floorfar_8595|test | 12 | 1000 | 0.298 | 27.4% | -4.4% | -9.1% | -9.74 | 4 | 67 |
| f3_nbareb_35_45_8590|test | 3 | 1000 | 0.692 | 92.0% | +20.8% | +11.6% | 6.95 | 7 | 45 |
| f3_nbareb_35_45_8590|test | 5 | 1000 | 0.540 | 83.8% | +27.8% | +11.1% | 16.02 | 6 | 45 |
| f3_nbareb_35_45_8590|test | 8 | 1000 | 0.371 | 74.1% | +35.0% | +11.1% | 9.02 | 4 | 45 |
| f3_nbareb_35_45_8590|test | 12 | 1000 | 0.226 | 62.3% | +37.7% | +27.0% | 31.72 | 4 | 45 |
| f3_nbareb_35_45_8590_role|test | 3 | 1000 | 0.696 | 100.0% | +28.4% | +18.4% | 58.37 | 7 | 30 |
| f3_nbareb_35_45_8590_role|test | 5 | 1000 | 0.546 | 100.0% | +43.4% | +23.4% | 153.83 | 6 | 30 |
| f3_nbareb_35_45_8590_role|test | 8 | 1000 | 0.379 | 100.0% | +60.1% | +27.9% | 333.23 | 5 | 30 |
| f3_nbareb_35_45_8590_role|test | 12 | 515 | 0.234 | 100.0% | +74.6% | +57.4% | 831.77 | 3 | 30 |
| f3_nbareb_line15_8590|test | 3 | 1000 | 0.692 | 53.4% | -17.8% | -23.2% | -9.25 | 8 | 59 |
| f3_nbareb_line15_8590|test | 5 | 1000 | 0.542 | 33.4% | -22.8% | -29.5% | -27.57 | 7 | 59 |
| f3_nbareb_line15_8590|test | 8 | 1000 | 0.374 | 17.2% | -22.2% | -27.8% | -74.54 | 5 | 59 |
| f3_nbareb_line15_8590|test | 12 | 1000 | 0.229 | 7.6% | -17.3% | -18.6% | -24.40 | 5 | 59 |
| ex_combo_nba_8595|test | 3 | 1000 | 0.731 | 67.2% | -7.9% | -14.6% | -5.02 | 7 | 52 |
| ex_combo_nba_8595|test | 5 | 1000 | 0.591 | 51.4% | -9.7% | -20.0% | -15.40 | 7 | 52 |
| ex_combo_nba_8595|test | 8 | 1000 | 0.435 | 35.1% | -10.4% | -21.7% | -15.57 | 5 | 52 |
| ex_combo_nba_8595|test | 12 | 1000 | 0.285 | 19.1% | -11.4% | -14.7% | -7.96 | 4 | 52 |
| ex_legsall_nba_all_8595|test | 3 | 1000 | 0.726 | 65.6% | -9.0% | -15.5% | -6.43 | 6 | 48 |
| ex_legsall_nba_all_8595|test | 5 | 1000 | 0.585 | 51.8% | -8.7% | -19.1% | -17.66 | 6 | 48 |
| ex_legsall_nba_all_8595|test | 8 | 1000 | 0.426 | 33.3% | -11.3% | -22.0% | -32.61 | 4 | 48 |
| ex_legsall_nba_all_8595|test | 12 | 1000 | 0.277 | 16.3% | -13.4% | -16.2% | -10.03 | 3 | 48 |
| ex_legsall_nba_role_8595|test | 3 | 1000 | 0.735 | 69.1% | -6.4% | -13.3% | -5.69 | 4 | 33 |
| ex_legsall_nba_role_8595|test | 5 | 1000 | 0.599 | 55.7% | -6.2% | -17.4% | -10.68 | 4 | 33 |
| ex_legsall_nba_role_8595|test | 8 | 1000 | 0.439 | 36.8% | -9.1% | -20.9% | -10.88 | 3 | 33 |
| ex_legsall_nba_role_8595|test | 12 | 1000 | 0.293 | 23.1% | -8.2% | -12.2% | -68.25 | 3 | 33 |
| ex_legsall_nba_prot_8595|test | 3 | 1000 | 0.750 | 68.7% | -8.3% | -15.2% | -5.36 | 4 | 28 |
| ex_legsall_nba_prot_8595|test | 5 | 1000 | 0.620 | 47.8% | -16.2% | -25.7% | -95.82 | 4 | 28 |
| ex_legsall_nba_prot_8595|test | 8 | 1000 | 0.465 | 32.8% | -15.7% | -26.3% | -44.10 | 2 | 28 |
| ex_legsall_nba_prot_8595|test | 12 | 1000 | 0.317 | 18.9% | -14.8% | -18.1% | -58.31 | 2 | 28 |
| ex_forward_nba_all_8595|test | 3 | 1000 | 0.732 | 54.9% | -20.3% | -25.8% | -27.60 | 2 | 19 |
| ex_forward_nba_all_8595|test | 5 | 1000 | 0.598 | 37.2% | -24.6% | -32.1% | -637.78 | 2 | 19 |
| ex_forward_nba_all_8595|test | 8 | 1000 | 0.436 | 16.9% | -28.7% | -34.1% | - | 1 | 19 |
| ex_forward_nba_all_8595|test | 12 | 1000 | 0.288 | 4.8% | -26.0% | -26.9% | - | 1 | 19 |
| ex_forward_nbareb_35_45_8590|all | 3 | 1000 | 0.688 | 76.7% | +5.9% | -1.7% | -0.73 | 11 | 42 |
| ex_forward_nbareb_35_45_8590|all | 5 | 1000 | 0.535 | 63.6% | +8.1% | -4.6% | -1.74 | 7 | 42 |
| ex_forward_nbareb_35_45_8590|all | 8 | 1000 | 0.367 | 45.0% | +6.3% | -8.2% | -9.98 | 6 | 42 |
| ex_forward_nbareb_35_45_8590|all | 12 | 1000 | 0.221 | 26.4% | +2.3% | -2.2% | -1.40 | 5 | 42 |

Read: broad pools (F3 all, F3 role, combo, legs-all, protected) lose after fees+haircut at every k>=3; adding legs scales survival below 1 and the haircut grows. The narrow KXNBAREB 3.5 85-90 test pool is positive at k=3-12, but 45 games / 4 date clusters at k=12 and heavy leg reuse make cluster t unreliable; its 30-game role subset is all-hit in test (100% hit, 3-5 date clusters), which is exactly the small-sample instability warned about. The forward-legs counterpart (all dates, 62 legs, 42 games) has no-haircut ROI +5.9% (k=3) to +2.4% (k=12) but loses -1.7% to -8.2% after haircut. Adjacent line-1.5 pool loses -23% (k=3) to -19% (k=12).

## 11. Artifacts, disk hygiene, and next step

- Scripts: `w2_d27_floors_build_f3.py`, `w2_d27_floors_build_gamespread.py`, `w2_d27_floors_build_extra.py`, `w2_d27_floors_build_hist.py`, `w2_d27_floors_stage1.py`, `w2_d27_floors_tickets.py`, `w2_d27_floors_ticket_sim_agent37.py`, `w2_d27_floors_finalize.py`.
- Compact outputs kept: `w2_d27_floors_stage1_results.json` (all 351 formal tests + metrics), `w2_d27_floors_ticket_sim_results.json` (143 ticket configs), this report (`w2_d27_floors_report.md`) and identical copy `outputs/w2_d27_floors_report.md`. Intermediate panels/parquet/CSV and raw ticket pool CSV deleted after evaluation; no raw prediction dumps belong to an EDGE winner (none certified deployable).
- Ledger: 351 single-leg variants + 143 ticket configurations appended under study `FBQ-W2-FLOORS` in `experiment_log.jsonl` (append-only via `frozen_evaluator.append_log`).
- Next step (research only): forward shadow on new dates after 2026-12-26 for `KXNBAREB YES line 3.5 (4+ rebounds) ask 85-90c` only if it clears the historical 87.45% base rate warning; require ≥15 new ET dates and real-Kalshi NFL/NBA-PRA/NHL-SOG coverage before testing those mandates.

