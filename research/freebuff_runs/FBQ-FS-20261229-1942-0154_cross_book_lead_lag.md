# FBQ-FS-20261229-1942-0154 — Cross-book lead-lag (ALL): do sharp-book moves lead Kalshi game lines?

**Verdict: EDGE = False (all variants).** In Dec-2026 pre-tip snapshots, sharp-book moves do **not**
lead Kalshi game-line prices. This run is an independent follow-up to lane 0130 (same fleet prompt,
queued 19:42 PT) with three new tests—per-book lead-lag for all 12 books, a pre/post precedence event
study, and per-book calibration—plus a corrected time-unit conversion (pandas 3 timestamp handling,
see §2/§7). Conclusions agree with 0130 and are stronger:

- **No book leads Kalshi.** Per-ticker correlation between Kalshi Δmid and the *previous* book move is
  −0.037…+0.033 across the 12 books (Pinnacle −0.008, p=0.64; sharp consensus +0.001, p=0.96);
  contemporaneous co-movement is +0.09…+0.20 and **Kalshi changes lead the next book change**
  (+0.085…+0.179, p<1e-10) at this snapshot cadence.
- **Kalshi moves first around sharp moves.** For Pinnacle moves ≥2 pp on main lines, the signed
  Kalshi mid move in the 30 min **before** the Pinnacle snapshot is **+1.23 pp** vs **+0.78 pp**
  in the 30 min after (post−pre = **−0.44 pp**, cluster-t −2.59, p=0.011; 60-min window:
  +1.56 vs +0.90 pp, post−pre −0.66 pp, p=0.0013). Near-miss lines agree (+1.32 vs +0.71 pp, p=0.021).
- **Following a stale sharp move at the real Kalshi ask loses money OOS.** Pre-registered primary
  (pin / main / follow, train-selected X=1.0 pp, G=0.5 pp): **TEST roi_post_fee = −16.94%**
  (n=276, 13 ET dates, 164 games; date-cluster 95% CI [−29.8%, −9.2%], game-cluster CI
  [−28.0%, −6.3%]). Near-miss follow +0.67% and near-miss inverse −7.18%; main inverse +4.03% —
  all CIs cross 0. No maker claim is made.
- **Calibration:** at T−30 the sharp fair probability is statistically identical to the Kalshi mid
  (test Brier skill pin +0.10%, p=0.65; sharp_cons +0.03%, p=0.87; best single book +0.20%,
  p=0.61). Adding sharp level or its recent move to a logistic model **hurts** OOS (−0.76% to −0.92%
  Brier skill vs the Kalshi mid itself, all p≥0.13).

Research only. No bets, no trading APIs, no live-model edits, no protected SQLite DBs opened.
Compute offloaded to Agent37 Tier 2 (8 GB sandbox, job 57 s, batch `7d4fea8a2b8b4d2c97990b10e5151962`).

## 1. Question and pre-registered design

- **H1 (lead-lag):** Δbook predicts the next ΔKalshi mid (same sign) more than ΔKalshi predicts the
  next Δbook. Tested for **every one of the 12 bookmakers** plus Pinnacle and sharp/soft consensus.
- **H1b (precedence):** around a sharp fair-prob move ≥X pp, the signed Kalshi mid change in the
  W-min window before the sharp snapshot is smaller than in the W-min window after it
  (positive `post − pre` would mean sharp leads). W ∈ {30, 60} min, X ∈ {1.0, 2.0} pp.
- **H2 (stale-price rule):** after a sharp move ≥X pp not yet fully priced (stale gap ≥G pp),
  following the sharp direction at the **real Kalshi ask** earns positive taker ROI net of the
  exact Kalshi fee.
- **H3 (near-miss / inverse):** same rule on near-miss lines (Kalshi line within 2.01 pts of the
  sharp median line for NBA/NCAAB/NFL, 1.51 for NHL) and the inverse side of every rule cell.

Panel definition (inherited from lane 0082, audited in §7): *main* = moneyline home ticker, or the
spread/total rung closest to the median sharp book point; *near* = further rungs within the distance
threshold; *mirror/other/unmatched* excluded from rule cells. Sources: `pin` (Pinnacle), `sharp_cons`
(Pinnacle+Circa/BetOnline/lowvig/Matchbook/Betfair median, ≥2 books), `soft_cons` (retail median,
≥3 books); per-book series use each bookmaker's two-way de-vigged fair probability.

Alignment is strictly causal backward `merge_asof`: each Kalshi tick (pre-tip only) is matched to the
last book snapshot ≤ Kalshi snapshot (≤90 min tolerance). An *entry* is the first Kalshi tick after a
new sharp snapshot (gap-to-book ≤45 min, previous book snapshot gap ≤90 min, previous Kalshi tick
strictly before the book snapshot and ≤60 min before). `stale_gap_pp = sign(ΔS)·(expected_mid − Kalshi_mid)`
where `expected_mid` applies the sharp logit move to Kalshi's pre-move mid. Takers pay the real ask
(`yes_ask` if following YES, else `no_ask`) with the exact fee `ceil(0.07·C·p·(1−p)·100)/100` on a
flat $1 stake; CIs are cluster bootstraps by ET date (B=400 grid, B=2000 selected) and by game;
`p_used = max(p_date, p_game)`.

Split (ET slate dates): **train ≤2026-12-07, test ≥2026-12-08**, max date 2026-12-26. Thresholds
X∈{1.0,1.5,2.0,3.0}, G∈{0.5,1.0,2.0} are selected **on train only** (pin/main/follow, n≥20, ≥3 dates).

## 2. Data (derived, read-only; reused 0082 staging)

Staged by `fbq_fs_20261229_1353_0082_cross_book_lead_lag_stage_inputs.py` (duckdb, ET `slate_date_et`,
≤2026-12-26) and reused read-only here:

| Input | Rows | Coverage |
|---|---|---|
| Kalshi game ticks (quote_time_log, pregame, side=yes) | 966,608 | 37,022 tickers, 3,268 events, 541 snaps, slate 2026-12-03…26 |
| Kalshi game meta | 37,022 | NBA 132 / NCAAB 779 / NFL 39 / NHL 144 games |
| Book ticks (12 books, h2h/spreads/totals, pre-tip) | 681,544 | 799 events, slate 2026-12-01…26 |
| Historical scores | 37,350 | NBA/NCAAB/NFL/NHL through 2026-12-26 |
| results.jsonl game-line settlements | 15,099 | plus scores-derived outcomes |

**F3 gate (CoS-064 ¶2): PASS.** Full Dec-2026 coverage audit in staging: quote_time_log 616 snap files,
3,119,484 pregame rows, 69,540 unique tickers, **22 ET dates**; results.jsonl 32,206 binary rows,
**24 dates** (≥15 dates / ≥23k legs). No single-date file is used alone.

Matches: Kalshi→book events **608 games** (NBA 132/132, NFL 39/39 exact codes+date within 120 min;
NHL 135/144—9 events excluded by the strict 120-min start-time tolerance; NCAAB 302/779 fuzzy names).
Kalshi→scores 1,087 games; score-derived vs results.jsonl outcomes agree **100%** on 14,590 overlapping
tickers. Settled tickers 36,776/37,022. Panels (tickers): main 1,817, near 1,721, mirror 607,
other 17,636, unmatched 15,241. Matched Kalshi tick rows 546,670; valid-quote (both sides, spread ≤5¢)
443,065 (81.0%). Fixed T−30 panel: 17,460 tickers (main 1,419, near 1,448).

Books are de-vigged two-way per snapshot; h2h fair = normalized q_home; spreads/totals implied means
use normal inversion with **train-only sigmas** (≤2026-12-07 ET): NBA spread σ=15.92/total σ=20.03,
NCAAB 18.06/19.14, NFL 14.21/13.74, NHL 2.60/2.33.

**Timestamp-unit fix (vs 0130):** pandas 3 parses second-precision ISO strings to `datetime64[us]`, so a
naive `.astype("int64")` yields microseconds. All timestamps here are converted explicitly to
`datetime64[ns, UTC]` before minute arithmetic, so the 45/60/90-min tolerances are exact. This is why
the entry set is tighter than 0130's (whose minute thresholds were effectively unconstrained).

## 3. Per-book lead-lag correlations and VAR (main panel, ALL sports)

Per-ticker Δ correlations, mean over tickers with game-cluster t (main panel):

| Book | sharp leads (`dS_{t-1}`) | p | contemporaneous | Kalshi leads (`dS_{t+1}`) | VAR lag sharp→Kalshi β | p |
|---|---|---|---|---|---|---|
| Pinnacle | −0.008 | 0.64 | +0.157 | +0.171 | −0.003 | 0.89 |
| Circa | −0.009 | 0.75 | +0.192 | +0.179 | −0.008 | 0.75 |
| BetOnline | −0.002 | 0.92 | +0.163 | +0.156 | −0.008 | 0.69 |
| LowVig | +0.002 | 0.92 | +0.166 | +0.161 | −0.007 | 0.74 |
| Matchbook | +0.003 | 0.94 | +0.122 | +0.106 | −0.017 | 0.61 |
| Betfair Ex EU | +0.033 | 0.53 | +0.172 | +0.155 | −0.001 | 0.80 |
| DraftKings | +0.010 | 0.56 | +0.180 | +0.171 | −0.049 | 0.08 |
| FanDuel | +0.006 | 0.72 | +0.162 | +0.168 | −0.056 | 0.03 |
| BetMGM | −0.001 | 0.96 | +0.155 | +0.174 | −0.020 | 0.27 |
| BetRivers | −0.037 | 0.06 | +0.089 | +0.085 | −0.043 | 0.05 |
| WilliamHill US | −0.004 | 0.82 | +0.160 | +0.175 | +0.002 | 0.93 |
| Bovada | −0.010 | 0.58 | +0.196 | +0.167 | −0.020 | 0.27 |
| sharp_cons | +0.001 | 0.96 | +0.154 | +0.161 | −0.020 | 0.16 |

No book has a positive, significant sharp→Kalshi lead; the only p<0.05 lag coefficients are **negative**
(FanDuel, BetRivers—opposite of continuation). Kalshi→next-book correlation is positive and highly
significant for every book (+0.085…+0.179; p<1e-10), and VAR confirms it: `dS_t ~ dK_{t-1}` β = +0.339
(Pinnacle, p=2.8e-20), sharp_cons +0.226 (p=3.7e-19). `dK_t ~ dS_{t-1}` β = −0.003 (Pinnacle, p=0.89)
and −0.020 (sharp_cons, p=0.16). Contemporaneous terms dominate (Pinnacle dK~dS_t β=+0.281, p=1e-17).
**H1 is rejected for all 12 books.**

## 4. Pre/post precedence event study around sharp moves

Signed Kalshi mid change (pp, in the sharp-move direction) from the last tick ≤ (T−W) to the last tick
≤ T ("pre") and from that tick to the last tick ≤ (T+W) ("post"), where T is the sharp snapshot time:

| Source / panel / threshold / W | n | pre signed (pp) | post signed (pp) | post−pre (pp) | cluster-t | p | share pre>post |
|---|---|---|---|---|---|---|---|
| pin main X=2.0, W=30 | 180 | +1.225 | +0.781 | **−0.444** | −2.59 | 0.011 | 0.44 |
| pin main X=2.0, W=60 | 192 | +1.557 | +0.901 | **−0.656** | −3.29 | 0.0013 | 0.54 |
| pin main X=1.0, W=30 | 490 | +0.735 | +0.549 | −0.186 | −2.12 | 0.035 | 0.35 |
| pin near X=2.0, W=30 | 163 | +1.322 | +0.706 | **−0.617** | −2.35 | 0.021 | 0.49 |
| pin near X=2.0, W=60 | 186 | +1.683 | +0.798 | **−0.884** | −3.19 | 0.0019 | 0.54 |
| sharp_cons main X=2.0, W=30 | 195 | +0.946 | +0.921 | −0.026 | −0.15 | 0.88 | 0.42 |
| sharp_cons main X=2.0, W=60 | 201 | +1.326 | +1.040 | −0.286 | −1.36 | 0.17 | 0.48 |
| sharp_cons near X=2.0, W=30 | 171 | +0.842 | +0.953 | +0.111 | +0.42 | 0.68 | 0.35 |

For Pinnacle the Kalshi mid has already moved **more** in the 30–60 min *before* the snapshots that
record a ≥2 pp Pinnacle move than after it (all Kalshi ticks strictly pre-tip). This rejects sharp→Kalshi
precedence on both main and near-miss lines. By sport (pin main X=2, W=30): NBA pre +2.04 vs post +1.04
(n=25); NCAAB +1.09 vs +0.74 (n=147, p=0.033). Sports/market subgroups are in `..._precedence.csv`.

## 5. Calibration and OOS probability models

At fixed T−30 entry (main/near panels), Brier skill of sharp fair probability vs the Kalshi mid:

| Source/panel (test) | n | Brier skill vs mid | p (cluster) | ECE sharp / mid |
|---|---|---|---|---|
| pin main | 1,072 | +0.10% | 0.65 | 0.0196 / 0.0145 |
| sharp_cons main | 1,098 | +0.03% | 0.87 | 0.0247 / 0.0142 |
| soft_cons main | 1,110 | −0.02% | 0.92 | 0.0261 / 0.0146 |
| pin near | 1,037 | −0.16% | 0.66 | 0.0173 / 0.0150 |
| sharp_cons near | 1,038 | −0.17% | 0.64 | 0.0111 / 0.0156 |

Per-book calibration (T−30 main, test): best is Betfair Ex EU +0.20% (n=140, p=0.61) and Pinnacle
+0.10% (n=1,072, p=0.65); every retail book is 0 to −0.23% (all p≥0.35). No book beats the Kalshi mid.
Logistic OOS (train ≤Dec 7 → test ≥Dec 8, main panel): MID-recalibrated Brier skill −0.92% (p=0.13),
MID+PIN −0.76% (p=0.21), MID+PIN+MOVE −0.87% (p=0.16), MID+sharp_cons −0.88% (p=0.14). Calibration
bins (pin main full) are well behaved (e.g., pred 0.47→obs 0.47, 0.53→0.55, 0.75→0.79).

## 6. Rule grid and the confirmatory OOS test

Train selection (pin/main/follow, train n≥20): no cell reached n≥20 in the 5-date train window
(Dec 3–7), so the fallback rule selected the loosest threshold **X=1.0, G=0.5** (train n=11,
roi_post=+7.6%). All eight selected cells fail the OOS gate:

| Selected rule TEST | n / dates / games | hit vs ask | roi_pre | **roi_post_fee** | CI date | CI game |
|---|---|---|---|---|---|---|
| **pin main follow (PRIMARY)** | 276 / 13 / 164 | 45.3% / 51.3¢ | −13.66% | **−16.94%** | [−29.8%, −9.2%] | [−28.0%, −6.3%] |
| pin main inverse | 276 / 13 / 164 | 54.7% / 49.8¢ | +8.23% | +4.03% | [−5.8%, +18.8%] | [−6.6%, +15.7%] |
| pin near follow | 234 / 13 / 124 | 53.0% / 51.4¢ | +4.59% | +0.67% | [−9.3%, +14.6%] | [−13.2%, +13.7%] |
| pin near inverse | 234 / 13 / 124 | 47.0% / 49.8¢ | −3.46% | −7.18% | [−20.9%, +8.1%] | [−20.8%, +8.1%] |
| sharp_cons main follow | 294 / 14 / 178 | 49.3% / 52.5¢ | −6.48% | −9.96% | [−27.7%, +4.4%] | [−20.1%, +0.2%] |
| sharp_cons main inverse | 294 / 14 / 178 | 50.7% / 48.9¢ | +1.72% | −2.28% | [−18.2%, +16.2%] | [−12.6%, +8.3%] |
| sharp_cons near follow | 253 / 14 / 116 | 50.6% / 51.8¢ | −2.21% | −5.84% | [−18.5%, +4.4%] | [−18.5%, +6.3%] |
| sharp_cons near inverse | 253 / 14 / 116 | 49.4% / 49.7¢ | −0.43% | −4.26% | [−16.0%, +14.0%] | [−18.1%, +9.9%] |

Primary Holm p = 1.0. By sport (pin main follow, test): NBA −7.5% (n=48), NCAAB −17.0% (n=212),
NFL +69.1% (n=2), NHL −61.1% (n=14) — no significant sport pocket. Main inverse by sport: NBA −4.0%
(n=48), NCAAB +2.9% (n=212), NHL +63.4% (n=14), NFL −100% (n=2); all CIs cross 0 or are undefined.
Near-miss and inverse do not rescue the rule. No grid cell survives Holm.

## 7. Multiple testing, leakage, guardrails

**Ledger:** 1,287 variants counted (`..._multiple_testing_ledger.csv`): calibration 18,
calibration_book 24, model 4, leadlag 324, leadlag_var 488, precedence_event 103, rule_grid 288,
rule_selected 24, rule_selected_breakdown 14. Of 1,230 with p-values, 290 are Holm-significant —
**all** in leadlag/leadlag_var (contemporaneous and Kalshi-leads terms); **0** calibration, model,
precedence-event, or rule cells survive Holm.

**Leakage checks (computed):**

| Check | Result |
|---|---|
| Kalshi snap < tip | 100% of 546,670 matched rows; book snap < commence 100% of 681,544 |
| Max ET slate date | 2026-12-26 (cutoff respected; ET dates everywhere, no UTC `[:10]` slicing on joins) |
| Sigma | train-only (≤2026-12-07) |
| Panel definition | median sharp point over full pregame (known only at tip) — stratification only; earliest-vs-median points agree within 0.51 pt in 78.6% of event/markets |
| Alignment | backward merge_asof only (ns-exact tolerances); entries require prior Kalshi tick strictly before the book snapshot |
| Outcome agreement | scores vs results.jsonl 100% (n=14,590) |
| Threshold selection | train dates only (≤Dec 7); test evaluated once at the selected X,G |

**Guardrails (CoS-064/108):** (1) No synthetic-ask ROI: taker ROI uses only real `yes_ask/no_ask`
(spread ≤5¢) with exact ceil fees; `translated_main_fair` is never touched; zero rule cells claim EDGE.
(2) ET slate-date joins + full F3 coverage (§2) — not a single-date slice. (3) Maker: **no maker-priced
ROI/EDGE is claimed**, so the FBQ-400 fill-conditional adverse-selection simulator is not triggered.
Compute was offloaded to Agent37; no raw prediction dumps were written (compact JSON/CSV only), and
stale intermediate Agent37 output dirs from the unit-fix iterations were removed.

## 8. Limitations

1. **Train/test imbalance:** Dec-only staging gives 5 train slate dates (Dec 3–7) vs 13 test dates, so
   the train-selected rule rests on n=11 and effectively defaults to the loosest threshold. The
   confirmatory test is decisive, but threshold search is underpowered; a Jan-2027 replication with a
   longer train window is the right follow-up.
2. **Snapshot cadence:** both Kalshi and book data are captured in ~30-min snapshots (541/547 unique
   timestamps; median gap ~30 min). Lead-lag at lag 1 therefore partly measures sampling timing, and
   the 30-min precedence windows are coarse. Contemporaneous co-movement, the negative/zero lagged
   sharp coefficient, and the pre>post Kalshi move are cadence-robust evidence against a tradable lag.
3. **Panel look-ahead (stratification only):** main/near uses the full-window median book point;
   entry-time signals (ΔS, stale gap, asks) are all causal.
4. NCAAB book coverage is partial (302/779 Kalshi games matched); NFL test cells are tiny (n=2).
5. Sigma is a single normal per sport/market (train-only); spread/total fair probs near the tails are
   approximations — calibration shows they are adequate at T−30 for main lines.
6. The 120-min start-time tolerance excludes 9 NHL games whose Kalshi start time and book commence
   time differ by more than 2 h.

## 9. Files and reproduction

- Script: `research/freebuff_runs/fbq_fs_20261229_1942_0154_cross_book_lead_lag.py`
- This report: `FBQ-FS-20261229-1942-0154_cross_book_lead_lag.md`; machine summary `..._cross_book_lead_lag.json`
- Ledger: `..._multiple_testing_ledger.csv` (1,287 variants, Holm/BH columns)
- Variant summary: `..._variant_summary.csv` (selected-rule cells)
- Per-book lead-lag: `..._per_book_leadlag.csv`; precedence: `..._precedence.csv`;
  calibration: `..._calibration.csv`, `..._book_calibration.csv`
- Raw Agent37 outputs (compact): `fbq_fs_20261229_1942_0154_work/agent37_out3/000/output/`

Reproduce (off-box): `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1942_0154_cross_book_lead_lag.py --parallel 1 --memory 8 --timeout 3600 --pip numpy --pip pandas --pip scipy --pip pyarrow --input research/freebuff_runs/fbq_fs_20261229_1353_0082_cross_book_lead_lag_work/inputs --output-dir <new_dir>`

**Bottom line:** across all 12 books and four sports in Dec 2026 pre-tip snapshots, Kalshi game lines
move with—and slightly ahead of—sharp-book updates. Sharp moves do not lead Kalshi prices; following
residual sharp moves at real asks loses −17% OOS after fees, the inverse is not significant, and
near-miss lines are no exception. Do not deploy a sharp-lead-lag taker rule.
