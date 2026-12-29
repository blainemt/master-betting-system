# Edge R12 results — 2026-10-31 PT

**No FDR survivors. NOT_GO for all six hypotheses. No promotion; all R12 flags OFF.**

Preregistered in `72b33e8` before feature construction, fitting or statistical tests. Six NFL compound-play projections, 24 inferential endpoints, ONE Benjamini–Hochberg family at q=.10. Zero network / Odds API calls / spend.

The candidate sums individual play marks using exact finite convolution. Its comparator uses the same projected opportunity count, empirical marks, mean and variance, with a Gaussian tail approximation. Each raw tail is separately fitted as a single distribution-logit contrast plus strike calibration around the book-logit offset (ridge20). This tests higher-order distribution shape; no zero-hurdle or dispersion parameter is fitted. It is one mechanism in six position/market populations.

Sources: archived nflverse PBP 2020–2025 and weekly totals, conservative original modal odds contracts from read-only odds_hist.db. Train only 2023/2024; test2025 regular weeks1–18. Predictors use last25 earlier-day appearances, min10 games/30 play marks, and precede the earliest retained quote day. Missing/ambiguous/reconciliation-failed histories abstain. Played records with no opportunities can contribute zero opportunity counts; absent/DNP athletes are not zeros. Negative gains and recorded kneels are retained. Training priors/features never use future games. No October2026 outcomes or refits.

Actual lower observed median sportsbook decimal on each side, >=2 books >=5min prestart, paired median multiplicative no-vig benchmark. Fixed maximum-EV side policy: EV>=3% and probability gap>=3pp, ties Over. Whole-game bootstrap,9999 PCG64 draws; sampled sums divided by sampled counts, marginal95%CIs, centered one-sided p. Empty/<30-game endpoints keep p=1 in the full24-test BH family.

| ID | Market/cohort | Train n/g | OOS n/g | Bets/g | W–L | ROI [95% CI] | ROI p/q | Incremental LL / q |
|---|---|---|---|---|---|---|---|---|
| R12-01 | player_reception_yds WR | 1904/366 | 979/194 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | -0.000173 / 0.9949 |
| R12-02 | player_reception_yds TE | 844/362 | 406/187 | 26/26 | 14–12 | +0.010558 [-0.350976, +0.371965] | 1.0000/1.0000 | +0.000433 / 0.2704 |
| R12-03 | player_reception_yds RB | 888/362 | 386/188 | 2/2 | 1–1 | -0.049550 [-1.000000, +0.900901] | 1.0000/1.0000 | +0.000386 / 0.7073 |
| R12-04 | player_rush_yds RB | 1100/365 | 561/193 | 115/98 | 62–53 | +0.012899 [-0.159493, +0.184244] | 0.4510/0.9174 | -0.000197 / 0.9949 |
| R12-05 | player_rush_yds QB | 536/339 | 293/184 | 80/71 | 40–40 | -0.059552 [-0.260142, +0.138434] | 0.7241/0.9949 | +0.000082 / 0.9079 |
| R12-06 | player_receptions WR/TE/RB | 3442/366 | 1721/192 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | +0.000213 / 0.4325 |

All six have >=184 OOS games before selection; none yields200 selected bets/100games. WR receiving and receptions select zero bets; TE/RB receiving are underpowered at26/26 and2/2. RB rushing115/98 ROI+1.29% spans losses; QB rushing80/71 loses5.96%. No incremental LL/Brier endpoint survives FDR. No NHL target was tested: these are distinct exposed NFL observations, not a retest or independent replication of the known NHL points family.

A=LL(raw median no-vig)−LL(candidate); B=LL(moment-matched fitted base)−LL(candidate); C=selected median-price ROI; D=Brier(base)−Brier(candidate). Positive favors candidate.

| ID | Endpoint | N/g | Effect [95% CI] | p/q | State |
|---|---|---|---|---|---|
| R12-01 | A | 979/194 | -0.002086 [-0.004156, +0.000007] | 0.9758/1.0000 | measured |
| R12-01 | B | 979/194 | -0.000173 [-0.000706, +0.000348] | 0.7385/0.9949 | measured |
| R12-01 | C | 0/0 | NA [NA, NA] | 1.0000/1.0000 | empty |
| R12-01 | D | 979/194 | -0.000087 [-0.000351, +0.000181] | 0.7462/0.9949 | measured |
| R12-02 | A | 406/187 | +0.000733 [-0.003968, +0.005445] | 0.3783/0.9079 | measured |
| R12-02 | B | 406/187 | +0.000433 [-0.000008, +0.000903] | 0.0338/0.2704 | measured |
| R12-02 | C | 26/26 | +0.010558 [-0.350976, +0.371965] | 1.0000/1.0000 | underpowered |
| R12-02 | D | 406/187 | +0.000215 [-0.000007, +0.000443] | 0.0332/0.2704 | measured |
| R12-03 | A | 386/188 | +0.000177 [-0.003494, +0.003784] | 0.4587/0.9174 | measured |
| R12-03 | B | 386/188 | +0.000386 [-0.000538, +0.001320] | 0.2063/0.7073 | measured |
| R12-03 | C | 2/2 | -0.049550 [-1.000000, +0.900901] | 1.0000/1.0000 | underpowered |
| R12-03 | D | 386/188 | +0.000193 [-0.000264, +0.000654] | 0.1969/0.7073 | measured |
| R12-04 | A | 561/193 | -0.001934 [-0.008484, +0.004445] | 0.7203/0.9949 | measured |
| R12-04 | B | 561/193 | -0.000197 [-0.001740, +0.001307] | 0.5987/0.9949 | measured |
| R12-04 | C | 115/98 | +0.012899 [-0.159493, +0.184244] | 0.4510/0.9174 | measured |
| R12-04 | D | 561/193 | -0.000099 [-0.000869, +0.000677] | 0.6071/0.9949 | measured |
| R12-05 | A | 293/184 | -0.005544 [-0.015302, +0.004031] | 0.8685/1.0000 | measured |
| R12-05 | B | 293/184 | +0.000082 [-0.000390, +0.000544] | 0.3669/0.9079 | measured |
| R12-05 | C | 80/71 | -0.059552 [-0.260142, +0.138434] | 0.7241/0.9949 | measured |
| R12-05 | D | 293/184 | +0.000042 [-0.000188, +0.000270] | 0.3727/0.9079 | measured |
| R12-06 | A | 1721/192 | +0.000982 [-0.000046, +0.002009] | 0.0309/0.2704 | measured |
| R12-06 | B | 1721/192 | +0.000213 [-0.000092, +0.000524] | 0.0901/0.4325 | measured |
| R12-06 | C | 0/0 | NA [NA, NA] | 1.0000/1.0000 | empty |
| R12-06 | D | 1721/192 | +0.000104 [-0.000049, +0.000256] | 0.0893/0.4325 | measured |

GO requires >=200 selected bets/100games and all four endpoints q<=.10 with lower95%CIs>0, followed by prospective validation. No GO. The fitted Normal comparator is not the current live model. No timestamp-safe current-live archived pairs are available for this cohort; no hindsight reconstruction. Independent later closing snapshots are absent, so this cannot measure entry-to-close CLV. No live promotion or production/selector changes.

## Forward infrastructure (Part A)

Implemented `forward_capture.py`: offline, zero-spend, idempotent first capture, append-only JSONL and short research-only lock. It loads EXACT frozen R7-05 coefficients from `cc4536b` and checks the original `4c5d006` protocol. Same modal/median-book rules, >=2 books, >=4 other names per exact-book/time menu, quotes >=5min prestart. Every append rechecks the game is future; no historical backfill and no existing entry rewrite. It embeds source quotes, menus, official schedule/roster identity receipts and capture time. Quote age is visible; no extra R5 freshness restriction is imposed on R7.

**Initial capture at2026-11-01 00:03:49UTC (Oct31 PT):12 forecasts frozen,2 selected Unders,0settled,12pending.** Both selected games remain future at capture. Repeat added0 and preserved the ledger bytes. R7 grading now uses the existing `r5_paper.grade()` implementation via `grade --family r7`; R5 default behavior and its frozen model/protocol/ledger remain intact. R5 and R7 differ and must not be pooled as independent selections. R7 forward review waits for200settled bets/100games; pending entries establish no performance evidence.

Run on every edge-loop fire: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/forward_capture.py`. It also grades existing entries. Full operating instructions: FORWARD_CAPTURE.md. No crontab additions or scheduled-output edits.

## Review, validation and limits

Latest paper-angle review promotes nothing: same-line CLV−.63pp; NHL early-SOG ROI−22.25%, NFL residual30 outcomes and NHL B2B15. News-lag observations do not supply a qualified frozen-bet GO; outside models have no certified forward GO. Plans are paper, not executed evidence. Matchup FINAL_REPORT promotes nothing; GAP_REGISTER records missing current-incumbent/as-of/source/selector certification. Existing live blend/TOI changes remain separate.

Audit PASS: 13060 quote/history receipts, 4346 OOS forecasts, 4346 independent direct (non-FFT) convolution checks, all24 bootstrap endpoints and independent BH reconstruction. All prior histories rebuilt from raw PBP and weekly reconciliation, including unquoted appearances. Full hashes, coefficients, splits, exclusions and scores: results_r12.json; detailed receipts and validation in the run directory.

Historical PBP/weekly cache publication vintage is uncertified; revised historical data may differ from as-issued data. Weekly position is a retrospective role label, not certified pregame injury/lineup information. Fixed opportunities and iid play marks ignore within-game dependence and current role changes. Bootstrap conditions on fitted parameters. Previously exposed seasons are chronological OOS, not blind confirmation. Source reconciliation excluded97 receiving/catch player-games and16 rushing player-games; missingness is not random.

Reproduce with OPENBLAS_NUM_THREADS=1: r12_run.py, r12_validate.py, r12_report.py. No shared-database writes, betting/Kalshi placement paths, real bets, frozen pick lists or scheduled-job outputs changed. Full-suite evidence and final local commits: run STATUS.md. Local commits only; no push.
