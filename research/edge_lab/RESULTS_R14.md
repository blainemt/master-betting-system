# Edge R14 — exposure/rate dependence

**NOT_GO. No FDR survivor, no promotion. All R14 flags OFF.**

Preregistered `65d4aab` before R14 feature construction, fits or tests. Six hypotheses / 24 endpoints, one BH family at q=.10. Fixed 2023/2024 season training, completed 2025 season chronological OOS. Actual lower observed median sportsbook payouts with vig; 9,999 whole-game bootstrap draws per endpoint. Zero network/Odds API calls or spend.

The candidate retains the pairing between prior minutes/TOI and smoothed per-minute production. The matched base receives the independent product of exactly those two marginal observations. Both mixture means equal the prior mean count. Candidate adds only paired-minus-independent logit tail to the matched market-offset regression. This isolates dependence beyond independent exposure/rate mixtures; variance and higher moments can differ. No dispersion or zero-hurdle parameter is fitted. Prior starter/reserve groups are disjoint and use earlier boxes only.

| ID / target | OOS rows/games | Bets/games | Median ROI [95% CI] | ROI p/q | Incremental LL [95% CI] / q |
|---|---:|---:|---|---|---|
| R14-01 NBA points, prior starters | 3948/425 | 54/49 | -12.85% [-36.08%, +10.39%] | 0.8593/1.0000 | -0.00058440 [-0.00115528, -0.00003363] / 1.0000 |
| R14-02 NBA points, prior reserves | 2242/421 | 16/13 | -29.49% [-70.50%, +19.96%] | 1.0000/1.0000 | -0.00037386 [-0.00070689, -0.00005456] / 1.0000 |
| R14-03 NBA rebounds | 5930/425 | 281/168 | -4.96% [-17.24%, +7.33%] | 0.7831/1.0000 | -0.00003175 [-0.00010504, +0.00004239] / 1.0000 |
| R14-04 NBA assists | 4862/424 | 7/7 | -16.70% [-73.81%, +57.56%] | 1.0000/1.0000 | -0.00009225 [-0.00031257, +0.00012573] / 1.0000 |
| R14-05 NBA threes | 5125/425 | 20/20 | -28.20% [-75.35%, +21.90%] | 1.0000/1.0000 | -0.00017359 [-0.00051054, +0.00016171] / 1.0000 |
| R14-06 NHL SOG | 1345/92 | 9/8 | +53.62% [+0.25%, +108.70%] | 1.0000/1.0000 | -0.00012137 [-0.00037197, +0.00013412] / 1.0000 |

All six incremental log-loss and Brier point estimates deteriorate. NBA rebounds alone clears the selected size minimum: 281 bets/168 games, 139 wins/142 losses, ROI −4.96% [−17.24%, +7.33%]. It fails both profit and incremental forecast gates. Every incremental-score and ROI q-value is 1.0. No live change is warranted.

NBA threes improves LL versus raw no-vig by +.00105113 [+.00002289, +.00206600], nominal p=.0212 but round-wide q=.5088, while losing to the matched independent-mixture base. NHL SOG has descriptive +53.62% ROI [+0.25%, +108.70%], but only 9 bets/8 games; the preregistered <30-game rule assigns p=q=1. It is not a statistical survivor or independent evidence for NHL points. No NHL points historical target or known 66-bet family was retested.

## Coverage and exact inference

| ID | Training rows/games | Training dates | OOS dates | W–L / selected sides |
|---|---:|---|---|---|
| R14-01 | 7284/800 | ['2023-11-14', '2025-04-13'] | ['2025-10-21', '2026-04-12'] | 25–29 / {'under': 54} |
| R14-02 | 4369/799 | ['2023-11-14', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | 6–10 / {'under': 16} |
| R14-03 | 11593/799 | ['2023-11-14', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | 139–142 / {'under': 276, 'over': 5} |
| R14-04 | 9344/799 | ['2023-11-14', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | 3–4 / {'under': 7} |
| R14-05 | 10465/800 | ['2023-11-14', '2025-04-13'] | ['2025-10-21', '2026-04-12'] | 6–14 / {'under': 20} |
| R14-06 | 2611/189 | ['2023-11-02', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | 7–2 / {'under': 9} |

The panel has 45,666 training rows and 23,452 OOS forecasts. Games overlap across targets and hypotheses; these sums are not independent game counts. All unquoted earlier valid appearances are eligible history, last25/min10, strictly before the earliest quote UTC date and target UTC date. Missing counts, DNP and zero exposure do not become statistical zeros. Source revisions and historical first-publication times remain uncertified.

Policy is frozen: highest candidate side EV, >=3% EV and >=3pp absolute candidate–no-vig gap, one modal player/game/market contract. Games are drawn whole, keeping every contribution and using sampled sum/count ratios. CIs are marginal; p-values test positive gains and are corrected once across all24 endpoints. Fixed-fit bootstrap omits training uncertainty.

| ID | Endpoint | N/games | Effect [95% CI] | p | BH q |
|---|---|---:|---|---:|---:|
| R14-01 | A | 3948/425 | -0.00110700 [-0.00261985, +0.00040464] | 0.9269 | 1.0000 |
| R14-01 | B | 3948/425 | -0.00058440 [-0.00115528, -0.00003363] | 0.9773 | 1.0000 |
| R14-01 | C | 54/49 | -12.85% [-36.08%, +10.39%] | 0.8593 | 1.0000 |
| R14-01 | D | 3948/425 | -0.00028992 [-0.00057760, -0.00001345] | 0.9751 | 1.0000 |
| R14-02 | A | 2242/421 | -0.00044324 [-0.00185336, +0.00092825] | 0.7294 | 1.0000 |
| R14-02 | B | 2242/421 | -0.00037386 [-0.00070689, -0.00005456] | 0.9851 | 1.0000 |
| R14-02 | C | 16/13 | -29.49% [-70.50%, +19.96%] | 1.0000 | 1.0000 |
| R14-02 | D | 2242/421 | -0.00018570 [-0.00035323, -0.00002210] | 0.9842 | 1.0000 |
| R14-03 | A | 5930/425 | +0.00074935 [-0.00056312, +0.00205725] | 0.1290 | 1.0000 |
| R14-03 | B | 5930/425 | -0.00003175 [-0.00010504, +0.00004239] | 0.8057 | 1.0000 |
| R14-03 | C | 281/168 | -4.96% [-17.24%, +7.33%] | 0.7831 | 1.0000 |
| R14-03 | D | 5930/425 | -0.00001553 [-0.00005168, +0.00001976] | 0.8008 | 1.0000 |
| R14-04 | A | 4862/424 | +0.00037592 [-0.00052722, +0.00126585] | 0.2037 | 1.0000 |
| R14-04 | B | 4862/424 | -0.00009225 [-0.00031257, +0.00012573] | 0.7931 | 1.0000 |
| R14-04 | C | 7/7 | -16.70% [-73.81%, +57.56%] | 1.0000 | 1.0000 |
| R14-04 | D | 4862/424 | -0.00004620 [-0.00015466, +0.00006138] | 0.7968 | 1.0000 |
| R14-05 | A | 5125/425 | +0.00105113 [+0.00002289, +0.00206600] | 0.0212 | 0.5088 |
| R14-05 | B | 5125/425 | -0.00017359 [-0.00051054, +0.00016171] | 0.8389 | 1.0000 |
| R14-05 | C | 20/20 | -28.20% [-75.35%, +21.90%] | 1.0000 | 1.0000 |
| R14-05 | D | 5125/425 | -0.00008499 [-0.00025002, +0.00007695] | 0.8446 | 1.0000 |
| R14-06 | A | 1345/92 | +0.00039749 [-0.00166406, +0.00243940] | 0.3509 | 1.0000 |
| R14-06 | B | 1345/92 | -0.00012137 [-0.00037197, +0.00013412] | 0.8324 | 1.0000 |
| R14-06 | C | 9/8 | +53.62% [+0.25%, +108.70%] | 1.0000 | 1.0000 |
| R14-06 | D | 1345/92 | -0.00005943 [-0.00018251, +0.00006479] | 0.8220 | 1.0000 |

A=LL gain over median paired no-vig; B=incremental LL gain over independent mixture; C=median-price flat-unit ROI; D=incremental Brier gain. Full coefficients, standardization, scores, exclusions, prices, source and artifact hashes are in `results_r14.json`.

## Easy rungs and 80%+ probabilities

The registered descriptive standard-rung cohorts have 469 NBA points rows, 1,468 rebounds, 1,966 assists, 959 threes and 752 NHL SOG rows. These are actual posted strikes, often the modal line for low-volume players; a small numeric rung does not make it an 80% proposition. There are zero Over p0>=.80 contracts and zero candidate Over>=.80 forecasts. The only candidate 80%+ bucket is 3 threes Unders/3 games, all hits, descriptive and insufficient.

Consequently R14 does not test or repair the observed live 80%+ alt-line overconfidence. X3/W38 already tested broad explicit-book shrinkage and high/easy-floor tiers; R14 does not recycle those exposed fits. A new forward high-tail study needs immutable issued probabilities joined to exact-strike contemporaneous paired median-book quotes, plus later captured closes. Do not manufacture a no-vig anchor by extrapolating a main line.

## GO, current live and prior-state review

GO requires >=200 bets/100 selected games AND positive lower CIs and q<=.10 on all A/B/C/D. None passes. Historical matched base is not the live model; archived current-live pairs are unavailable for this cohort. No superiority over current live is demonstrated. Archived pregame prices are closing proxies; no independent later close or entry-to-close CLV was measured. All R14 flags remain OFF; no serving hook or next-slate promotion was created.

The full negative index and R5–R13 state were reviewed before registration. W31/N absence roles, W36/N minutes mixtures, E early-clinch, G intensity (including NFL/CFB), O2 NHL/Kalshi, generic rest/travel and W37/X4/DEEP recorded movement were excluded as already exposed. Exposure–rate pairing at a fixed mean is the narrow new test. It is historical exploratory evidence, not a blind prospective replication.

November2 review contains 19 recent real combos, all labeled lost, and source-specific high-tail overconfidence. The current pick scorecard has 95,187 settled rows/161 games, ROI −2.93% [−10.54%, +5.44%]. News-lag has zero picks; outside-model providers have zero forward captures. Existing paper angles remain unqualified; plans are paper rather than executed evidence. Matchup FINAL_REPORT and GAP_REGISTER promote nothing and require current-incumbent/as-of/selector certification. None of this supplies R14 GO.

## Forward capture and validation

Start unmodified capture: **24 entries / 2 settled selected bets / 1 settled game / 0 added**, with 12 pending forecasts. The ledger count is all eligible forecasts; settlement count is selected bets, so these are different denominators. This supersedes the prompt’s earlier 12/0 snapshot. End capture and full-suite outcomes are recorded in the requested run STATUS. No frozen forward model, protocol or existing ledger bytes were manually edited.

Independent validation PASS: 69,118 raw history/quote/outcome rows, 23,452 OOS forecasts, 12 fit/gradient/forecast checks, all24 bootstrap/BH endpoints, 8,488 hashed source files. Validator reconstructs cohort completeness, raw histories and mixed tails using incomplete gamma rather than runner Poisson survival, and independently checks fits, actual observed median prices, policies and inference. It never imports the R14 runner.

The initial full suite had two fixture failures: feed override and first-name alias tests inherited current real injury statuses through the default snapshot database. Their fixture environments now point MB_SNAPSHOT_DB at their own temporary directory. Both modules pass (30 tests/16 subtests); the final complete-suite result is in STATUS and pytest.log. Initial failure evidence is preserved in pytest_initial.log. These edits change tests only.

```bash
OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r14_run.py
OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r14_validate.py
python3 research/edge_lab/r14_report.py
OPENBLAS_NUM_THREADS=1 pytest -q
```

Canonical result: `research/edge_lab/results_r14.json`. The requested `results_r13.json` basename is also written inside `research/loop_runs/edge_r14_2026-11-02/`, preserving the original R13 result. Raw receipts/panels/predictions and audit logs are there. The previous R13 STATUS is retained as `previous_R13_STATUS.md` before the explicitly requested STATUS destination receives the R14 summary. Local commits only; no push.
