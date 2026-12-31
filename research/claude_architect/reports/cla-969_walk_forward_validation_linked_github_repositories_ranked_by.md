# CLA-969 — Walk-Forward Validation: Linked GitHub repositories (ranked by best thread score), pass 4

**Run:** Dec 30, 2026, 7:41 AM PT onward. Claude Architect, worker 6. Research only.
**Verdict: REJECT.** 253 looks, 0 promotions, 0 new shadow leads. Standing rules are unchanged.

I opened no SQLite database, made no network call, sent no order or RFQ, edited no production file, restarted nothing and ran no git command. Every graded outcome is from a game on or before Dec 26, 2026; the Dec 27+ holdout stays sealed (Dec 27–29 rows are used for counts and prices only). All numbers come from inline `jq`; Python needs approval in this runner, so the Python port in the scripts folder is unexecuted.

## Executive summary

1. **Nothing in the repository list improves a leg.** This is the eighth brief on the heading (CLA-203, 293, 391, 482, 574, 667, 713, now 969). It adds the one test the chain never had: the list's MLB pitcher repositories on MLB legs with real Kalshi quotes.
2. **New panel.** 26,098 Kalshi strikeout legs from 4,075 starts by 252 pitchers on 184 dates (Mar 25–Sep 27, 2026). The test window is May 1–Sep 27: 147 dates, 8,407 legs at 85c or better on the favoured side. Earlier briefs in this chain said "MLB has no Kalshi quotes"; that was true of their December panels.
3. **Bernoulli's "Zen / Drama / Meltdown" entropy is the strikeout rate under another name.** The Drama share of a pitcher's cumulative line correlates 0.993 with the binary entropy of his rate and 0.973 with the rate itself. The suppression score correlates 0.945 with the as-of strikeout rate the market already has. It measures no uncertainty the rate does not.
4. **No feature moves 90%+ legs.** Four as-of pitcher features (suppression z, mean Drama share, dispersion, a rating built on results against the market ladder) were cut into terciles. Of 48 class × tercile cells, 4 reach |z| ≥ 2 (chance expects 2) and none reaches 3. None of the four sits in a monotone low-to-high pattern.
5. **Walk-forward, every arm loses to the raw mid.** A cell haircut worsens Brier by 0.37 to 0.91 × 10⁻⁴ pooled (z 0.5 to 1.3). A continuous slope is worse in 21 of 24 cells; its best cell is z −0.56. The suppression score on YES floors is worse at z 2.1.
6. **"Bet only when the models agree" fails on MLB too.** Floors the mid rates 90%+ but the model does not hit 93.6% against a 91.6% mid (344 legs). Floors both rate 90%+ hit 92.7% against 92.3% (1,056). Agreement adds nothing; on floors it has the wrong sign.
7. **16-leg slates.** Ranking by mid gives 1,847 hits in 1,968 legs over 123 slates, with 40 perfect slips. No feature-adjusted ranking beats it (best +5 hits, t 0.93), and every one has fewer perfect slips (35 to 39).
8. **The "profitable bin" failure reproduces on five panels.** Bins picked in hindsight read +2.41 pp over the mid (z 3.0) as boosts and −2.01 pp (z −4.5) as vetoes. The same picker run walk-forward gives −0.29 pp (z −0.4) and −0.34 pp (z −0.7). Two of the five panels (period markets, MLB) are new to this audit.
9. **Protected floors.** Placed `*PROT` YES legs at a 90c+ ask hit 89.3% against a 93.5c ask (346 legs, 6 slates, z −1.7). The bin picker's veto does not separate them from their base (81 legs, −4.5 pp against −4.2). The standing 96c floor stays as it is; this brief adds no evidence for or against it.
10. **Deliverables:** exact feature definitions, a five-panel selector audit, a shadow schema, three sealed forward tests, a ledger, and an unexecuted Python port (`CLA-969_scripts/`).

---

## 1. Scope and what is new

The heading is at `research/discovery/reddit_alpha/catalog.md:817` (it was line 628 when CLA-203 ran; the catalog has grown). It is a link list sorted by a keyword score that awards points for containing a GitHub link, so rank is not evidence (CLA-203 §1.2).

| Brief | What it tested | Result |
|---|---|---|
| CLA-203 | sports-quant recipe on NFL totals; model/mid agreement on tracker legs; hindsight bins | Reject; four-part selection audit kept |
| CLA-293 | Selection-audit prototype | Tooling only |
| CLA-391 | Record and last-20 form as leg rules | Null against the mid |
| CLA-482 | Failure modes on placed tickets | Standing cuts rest on few slates |
| CLA-574 | Sport-by-sport transfer | Per-sport selector loses |
| CLA-667, 713 | Steam and live gates | Steam is a re-quote trigger |
| **CLA-969** | **MLB pitcher repos on MLB Kalshi legs; selector audit on five panels; sealed forward tests** | **Reject** |

Six repositories are now saved under `research/discovery/reddit_alpha/repos/`. Two are soccer and were not read (six-sport rule). I read `Bernoullis-on-the-Mound/methodology.md` and `fatigueDetector/README.md`.

| Repository (list rank) | Idea | Treatment here |
|---|---|---|
| Bernoullis-on-the-Mound (3) | League Bernoulli reference pitcher; entropy states | Built on strikeouts per batter (§3), tested §4 |
| playerElo family (5–7) | Rating updated on result minus expectation | Built as a rating on result minus market ladder (§3), tested §4 |
| sports-quant (1) | Consensus of top models; reviewer found hindsight bins | Consensus §4.5; bin picker §4.7 |
| fatigueDetector | Hawk-Eye release variance | Inputs not on disk. Leash and velocity verdicts stand (CLA-934, CLA-935) |
| Pitcher-Deception-Score (10) | Statcast delivery score | Covered by CLA-289 (null against the mid) |

Two transfers are my construction, not the authors'. Bernoulli's model runs on outs and runs; 2026 outs and runs by start are no longer on disk (raw MLB files were offloaded Dec 30), so I applied the same reference-pitcher arithmetic to strikeouts and batters faced. playerElo updates on plate appearances; I update on starts, against the Kalshi ladder. CLA-203 already tested the run-suppression form on MLB NO-over legs (worse, z 1.6 to 2.2).

## 2. Data

| File | Rows | Use |
|---|---:|---|
| `CLA-969_scripts/in_p934_legs.jsonl` (copy of the CLA-934 panel) | 26,098 | Strikeout legs: pre-game bid, ask, mid, rung, outcome, realized strikeouts and batters |
| `CLA-962_scripts/m3_wf.jsonl` | 22,313 | Poisson model and walk-forward isotonic probability per leg |
| `CLA-952_scripts/u_all.jsonl` | 64,282 | Four panels at mid 80c+: tracker 19,888 (Dec 3–26), period markets 27,919 (Nov 6–Dec 26), MLB 12,543, placed legs 3,932 (Dec 1–26, scored at the ask) |
| `CLA-957_scripts/shadow_fwd_dec27_29.jsonl` | 2,583 | Unseen period legs, no outcome field |

Timing. Each leg is scored at its last pre-game quote on file. A pitcher's features use only his starts on earlier dates, and the league rate uses only earlier dates. Tercile cuts come from starts before May 1 (315 starts) and are frozen; all tests are on May 1 onward. Legs are folded onto the favoured side: a YES floor when the mid is 0.5 or more, a NO ceiling otherwise. Standard errors are clustered by date.

No Protected strikeout series appears in the MLB panel, so protected floors are tested on the placed-leg panel only (§4.7).

## 3. Feature definitions

For a pitcher before date *d*, take his earlier 2026 starts *s* with strikeouts *k_s*, batters faced *n_s* and ladder residual *R_s* (rungs hit minus the sum of the rung mids). Let *K* = Σ*k_s*, *N* = Σ*n_s*, *r* = *K*/*N*. Features exist when he has 3 or more earlier starts, *N* ≥ 40 and *K* > 0 (3,356 of 4,075 starts).

| Feature | Formula | Pre-May tercile cuts |
|---|---|---|
| Suppression z | (*K* − *N*·*p_L*) / √(*N*·*p_L*·(1 − *p_L*)), with *p_L* the league strikeouts per batter on earlier dates (0.220 at season end) | −0.540, 0.621 |
| Drama share, cumulative | log₂ C(*N*, *K*) / *N* bits per batter | not tested alone (see below) |
| Drama share, per-start mean | mean over starts of log₂ C(*n_s*, *k_s*) / *n_s* | 0.599, 0.679 |
| Dispersion | Σ(*k_s* − *n_s*·*r*)² / (*N*·*r*·(1 − *r*)); 1 is binomial | 0.458, 0.841 |
| Market-residual rating | Σ 0.7^j · *R* over earlier starts (j = 0 most recent), divided by Σ 0.7^j | −0.499, 0.377 |

The repo's suppression is the tail probability of the same count under the league reference pitcher, which is monotone in the z above.

**The entropy identity.** By Stirling, log₂ C(*N*, *K*)/*N* tends to the binary entropy H(*K*/*N*). So "Drama" is a function of the rate, and Zen and Meltdown split the remainder by the same rate. Measured on 3,356 starts:

| Pair | Correlation |
|---|---:|
| Cumulative Drama share vs H(rate) | 0.993 |
| Cumulative Drama share vs rate | 0.973 |
| Per-start mean Drama share vs rate | 0.961 |
| Suppression z vs as-of strikeout rate | 0.945 |
| Dispersion vs rate | 0.145 |
| Market-residual rating vs suppression z | 0.330 |

Only dispersion and the rating carry information the rate does not, so those two are the real tests.

## 4. Results

### 4.1 Baseline: the mid by band (test window)

| Side | Band | Legs | Hit % | Mid % | Diff pp | z |
|---|---|---:|---:|---:|---:|---:|
| YES floor | 85–90 | 1,321 | 86.7 | 87.5 | −0.8 | −0.77 |
| YES floor | 90–93 | 1,068 | 92.8 | 91.5 | +1.3 | 1.66 |
| YES floor | 93–96 | 324 | 93.2 | 94.1 | −0.9 | −0.65 |
| YES floor | 96+ | 8 | 100 | 96.2 | +3.8 | n/a (8 legs) |
| NO ceiling | 85–90 | 1,831 | 87.1 | 87.5 | −0.4 | −0.53 |
| NO ceiling | 90–93 | 1,655 | 90.4 | 91.6 | −1.2 | −1.58 |
| NO ceiling | 93–96 | 1,710 | 93.6 | 94.4 | −0.8 | −1.48 |
| NO ceiling | 96+ | 490 | 95.5 | 96.7 | −1.2 | −1.18 |

Floors at 90%+ hit 92.9% against a 92.1% mid and a 93.3c ask (1,400 legs, z 1.21). NO ceilings at 90%+ hit 92.5% against 93.5% and a 94.4c ask (3,855 legs, z −2.12). The ceiling shortfall is the known lead S961-1; this brief does not add to it.

### 4.2 Feature terciles at 90%+

Diff is hit minus mid in points; z is date-clustered.

| Feature | Tercile | Floors: legs | Diff | z | Ceilings: legs | Diff | z |
|---|---|---:|---:|---:|---:|---:|---:|
| Suppression z | L | 422 | +0.9 | 0.71 | 1,350 | −0.4 | −0.59 |
| | M | 278 | +2.2 | 1.73 | 785 | −2.0 | −1.73 |
| | H | 614 | −0.2 | −0.23 | 1,413 | −1.4 | −1.56 |
| Market-residual rating | L | 313 | +1.0 | 0.66 | 923 | −0.4 | −0.33 |
| | M | 492 | +0.8 | 0.64 | 1,379 | −1.6 | −2.09 |
| | H | 509 | +0.3 | 0.26 | 1,246 | −1.3 | −1.33 |
| Dispersion | L | 121 | +2.8 | 1.26 | 342 | −2.1 | −1.28 |
| | M | 370 | +0.1 | 0.10 | 1,101 | +0.8 | 0.96 |
| | H | 823 | +0.5 | 0.62 | 2,105 | −2.0 | −2.78 |
| Mean Drama share | L | 394 | +0.2 | 0.13 | 1,259 | −1.0 | −1.35 |
| | M | 476 | +2.0 | 2.00 | 1,317 | −0.5 | −0.57 |
| | H | 444 | −0.4 | −0.34 | 972 | −2.3 | −2.04 |
| No feature yet | n/a | 86 | +3.2 | 1.43 | 307 | +0.6 | 0.42 |

The largest cell is high dispersion on ceilings (−2.0 pp, z −2.78). The low tercile reads −2.1 and the middle +0.8, so there is no dose response; it is the ceiling base rate with noise. The dispersion terciles are unbalanced because the frozen cuts come from pitchers with three to six starts.

The 85–90c band shows the same picture: 24 cells, largest |z| 1.68 (full table in `res_a1_buckets.json`).

### 4.3 In-sample slopes

Change in the YES outcome per one SD of the feature, in points, with the mid subtracted (date-clustered z in brackets). For ceilings a positive slope means the NO leg hits less.

| Class | Legs | Suppression z | Rating | Dispersion | Mean Drama | As-of K rate |
|---|---:|---:|---:|---:|---:|---:|
| Floor 90+ | 1,314 | −0.62 (−0.78) | −1.04 (−1.43) | −0.20 (−0.30) | −0.37 (−0.48) | −0.72 (−0.93) |
| Floor 85–90 | 1,227 | −0.25 (−0.26) | −1.69 (−1.79) | −0.75 (−0.85) | −0.20 (−0.21) | −0.26 (−0.27) |
| Ceiling 90+ | 3,548 | +0.60 (1.24) | +0.18 (0.33) | +0.07 (0.16) | +0.50 (0.97) | +0.29 (0.66) |
| Ceiling 85–90 | 1,700 | −0.68 (−0.87) | −0.03 (−0.04) | −0.18 (−0.22) | −0.91 (−1.15) | −0.35 (−0.46) |
| Under 85c | 12,899 | −0.32 (−0.45) | +0.52 (0.75) | −0.99 (−1.45) | −0.09 (−0.13) | −0.06 (−0.09) |

No slope reaches |z| 2 in 25 looks. The nearest is the rating on floors: pitchers who have recently beaten the market ladder see their YES floors hit a little less than the mid says. §4.4 tests whether that survives walk-forward.

### 4.4 Walk-forward against the raw mid

Arm A (cell haircut): p = mid + Σ(earlier residuals in the cell) / (n + 200), cells = class × tercile. Arm B (slope): p = mid + b·(x − mean), with b fitted on all earlier dates and shrunk by n/(n + 200). Entries are the Brier change × 10⁻⁴ against the raw mid; positive is worse.

| Arm A | Legs | Mid Brier | Class only | Suppression z | Rating | Dispersion | Mean Drama |
|---|---:|---:|---:|---:|---:|---:|---:|
| Floor 90+ | 1,400 | 0.06586 | +0.06 (0.05) | +0.33 (0.35) | +1.09 (1.21) | +0.90 (0.77) | +0.17 (0.17) |
| Floor 85–90 | 1,321 | 0.11538 | +3.09 (1.09) | +1.00 (0.34) | +1.63 (0.88) | +2.51 (1.03) | +2.78 (1.61) |
| Ceiling 90+ | 3,855 | 0.06922 | −0.63 (−0.99) | +0.07 (0.09) | +0.12 (0.11) | −0.91 (−0.74) | −0.26 (−0.32) |
| Ceiling 85–90 | 1,831 | 0.11209 | +0.75 (1.78) | +1.94 (1.87) | +1.92 (1.47) | +1.46 (0.85) | +0.55 (0.33) |
| **All 85c+** | **8,407** | **0.08525** | **+0.37 (0.61)** | **+0.67 (0.98)** | **+0.91 (1.28)** | **+0.44 (0.52)** | **+0.47 (0.70)** |

Against the class-only haircut, the feature arms are +0.30, +0.54, +0.07 and +0.10 (z 0.1 to 0.9): no feature adds to a plain class shift, and the class shift itself does not beat the mid.

| Arm B | Legs | Suppression z | Rating | Dispersion | Mean Drama |
|---|---:|---:|---:|---:|---:|
| Floor 90+ | 1,400 | +1.25 (1.74) | +0.83 (0.88) | +0.86 (0.74) | +1.18 (1.14) |
| Floor 85–90 | 1,321 | +1.94 (1.83) | −1.18 (−0.39) | +0.58 (0.67) | +1.42 (1.61) |
| Ceiling 90+ | 3,855 | +0.30 (0.51) | +0.71 (0.81) | +0.28 (2.10) | +0.32 (0.73) |
| Ceiling 85–90 | 1,831 | +0.79 (0.94) | +1.11 (0.77) | +0.97 (1.15) | −0.02 (−0.01) |
| All floors | 2,721 | +1.10 (2.14) | −0.76 (−0.56) | +0.45 (0.57) | +0.76 (1.57) |
| All ceilings | 5,686 | +0.54 (1.15) | +0.65 (0.72) | +0.36 (1.36) | +0.46 (0.93) |

21 of 24 cells are worse than the mid. The rating's in-sample floor slope (z −1.8) becomes a Brier gain of 0.76 × 10⁻⁴ at z −0.56. The promotion bar is z −3.

### 4.5 Consensus of estimators (the sports-quant rule)

Three estimators: the Kalshi mid, the open-style Poisson model and its walk-forward isotonic map (both from CLA-962). 8,401 of the 8,407 test legs join.

| Side | Cell | Legs | Hit % | Mid % | Diff | z |
|---|---|---:|---:|---:|---:|---:|
| Floor | Mid 90+ (all) | 1,400 | 92.9 | 92.1 | +0.8 | 1.21 |
| Floor | Mid and model 90+ | 1,056 | 92.7 | 92.3 | +0.4 | 0.54 |
| Floor | All three 90+ | 918 | 92.3 | 92.4 | −0.1 | −0.12 |
| Floor | Mid 90+, model under 90 | 344 | 93.6 | 91.6 | +2.0 | 1.57 |
| Floor | Model 90+, mid 85–90 | 456 | 85.7 | 88.0 | −2.2 | −1.38 |
| Ceiling | Mid 90+ (all) | 3,851 | 92.5 | 93.5 | −1.0 | −2.14 |
| Ceiling | Mid and model 90+ | 2,664 | 93.2 | 94.0 | −0.7 | −1.50 |
| Ceiling | All three 90+ | 2,357 | 93.3 | 94.0 | −0.8 | −1.50 |
| Ceiling | Mid 90+, model under 90 | 1,187 | 90.8 | 92.5 | −1.7 | −1.87 |
| Ceiling | Model 90+, mid 85–90 | 429 | 86.2 | 87.9 | −1.6 | −0.99 |

A leg the model lifts to 90%+ while the mid says 85–90 hits like an 86% leg on both sides. Requiring agreement removes floors that hit above their mid. On ceilings the agreed legs are 1.0 pp better than the mid-only legs, inside noise (z about 1). This matches CLA-203 on tracker legs and CLA-962 on the 6-hour quote.

### 4.6 16-leg slates

For each test date with 16 or more starts carrying an 85c+ leg (123 slates, 24.1 starts on average), take one leg per start and the 16 highest-ranked. This is a 16-leg accuracy proxy on Kalshi prices; no Dabble MLB lines are on disk.

| Ranking | Hits of 1,968 | Perfect slips of 123 | Paired t vs mid |
|---|---:|---:|---:|
| Mid | 1,847 (93.9%) | 40 | n/a |
| Mid + class haircut | 1,841 | 39 | −1.10 |
| Mid + suppression cell | 1,852 | 39 | 0.93 |
| Mid + rating cell | 1,842 | 35 | −0.76 |
| Mid + dispersion cell | 1,841 | 37 | −0.90 |
| Mid + Drama cell | 1,844 | 37 | −0.58 |

The mid expected 1,866.7 hits and the ask 1,885.8. Slates landed 16 of 16 on 40 dates, 15 on 54, 14 on 21, 13 on 7 and 12 on 1.

### 4.7 The bin picker on five panels

The sports-quant reviewer's finding was that bins chosen for past profit do not hold. The picker here: a cell (class × price band, or feature tercile × side × band) is boosted when its earlier legs number 30+ with leg-level z ≥ 2, and vetoed at z ≤ −2. "Hindsight" applies the full-sample picks to the same sample. "Walk-forward" applies only what was known before each date.

| Panel | Legs | Dates | Cells | Hindsight boost | Walk-forward boost | Hindsight veto | Walk-forward veto | Untouched |
|---|---:|---:|---:|---|---|---|---|---|
| MLB feature cells | 9,714 | 184 | 84 | none | −3.47 (133; z −1.06) | −2.01 (2,523; z −3.11) | −0.71 (1,611; z −0.91) | −0.27 |
| Period markets | 27,919 | 49 | 30 | +3.85 (378; z 2.51) | −1.15 (922; z −1.13) | −1.52 (3,839; z −2.44) | −0.26 (3,318; z −0.34) | +0.06 |
| Placed legs (at ask) | 3,932 | 17 | 18 | none | −0.12 (77) | −5.88 (413; z −2.14) | −1.83 (132; z −0.62) | −0.39 |
| Tracker universe | 19,888 | 22 | 37 | +2.11 (1,813; z 2.32) | +0.54 (1,434; z 0.53) | −3.32 (209; z −1.44) | +0.35 (738; z 0.34) | +0.18 |
| **Pooled (four above)** | **61,453** | | **169** | **+2.41 (2,191; z 3.02)** | **−0.29 (2,566; z −0.42)** | **−2.01 (6,984; z −4.46)** | **−0.34 (5,799; z −0.67)** | **+0.02** |
| MLB class cells (same legs as row 1, wider band) | 12,543 | 184 | 9 | none | +1.11 (233; z 0.45) | −1.27 (1,922; z −1.79) | +8.28 (18) | −0.50 |

Entries are hit minus mid in points (legs; date-clustered z). The pooled z combines the four panels' date-clustered errors.

A hindsight boost that reads z 3.0 is worth −0.3 pp forward. A hindsight veto that reads z −4.5 is worth −0.3 pp forward, against +0.0 for untouched legs.

**Why the vetoes look so strong in hindsight.** At the end of the graded window the picker holds 17 cells at leg-level |z| ≥ 2 (3 boosts, 14 vetoes). With 178 cells, chance alone expects about 4 on each side. Clustering by date leaves 6 or 7 of the 17 at |z| ≥ 2. Legs on one slate fail together, so leg-level z overstates a cell built from few dates.

| Cell held at Dec 26 | Legs | Dates | Diff pp | Leg-level z | Date-clustered z |
|---|---:|---:|---:|---:|---:|
| Placed `*PROT` YES, 93–96c | 115 | 5 | −6.87 | −3.06 | −1.66 |
| Placed `*PROT` YES, 90–93c | 148 | 6 | −5.94 | −2.54 | −1.62 |
| Placed standard YES, 93–96c | 150 | 13 | −5.06 | −2.56 | −2.03 |
| Period NBA spread NO, 90–93c | 2,782 | 48 | −1.07 | −2.03 | −1.57 |
| Period NBA spread NO, 96c+ | 411 | 46 | −2.21 | −2.40 | −1.59 |
| Period NBA total YES, 96c+ | 46 | 23 | −7.18 | −2.59 | −1.59 |
| Period NHL spread NO, 90–93c | 600 | 45 | −2.69 | −2.34 | −1.91 |
| Period NBA team total YES, 85–90c | 378 | 39 | +3.85 | 2.26 | 2.51 |
| Tracker NCAAB total NO, 96c+ | 209 | 18 | −3.32 | −2.86 | −1.44 |
| Tracker NCAAB spread NO, 96c+ | 1,398 | 19 | +0.99 | 2.19 | 1.83 |
| Tracker NHL NO ceiling, 80–85c | 415 | 15 | +5.89 | 3.16 | 2.16 |
| MLB K ceiling, 90–93c | 1,922 | 184 | −1.27 | −2.01 | −1.79 |

The five MLB feature cells the picker holds are all NO-ceiling cells (−2.1 to −3.7 pp; `res_g3b_mlbf_cells.json`), which is the ceiling base shortfall split five ways.

**90%+ legs by category** (base rate, then the picker's walk-forward subsets):

| Panel | Category | Legs | Hit % | Price % | Diff | z | Walk-forward boost | Walk-forward veto |
|---|---|---:|---:|---:|---:|---:|---|---|
| Placed | `*PROT` YES floor | 346 | 89.3 | 93.5 | −4.23 | −1.67 | none | −4.53 (81) |
| Placed | Standard YES floor | 405 | 89.4 | 92.1 | −2.70 | −1.34 | none | +2.45 (51) |
| Placed | NO ceiling | 1,068 | 93.4 | 92.3 | +1.08 | 1.41 | −0.12 (77) | none |
| Placed | Spread/total (1 date) | 216 | 94.0 | 95.0 | −0.99 | n/a | none | none |
| Tracker | YES floor | 914 | 92.2 | 92.5 | −0.23 | −0.35 | none | none |
| Tracker | NO ceiling | 3,247 | 93.7 | 93.2 | +0.53 | 1.17 | none | none |
| Tracker | Tail spread/total | 5,375 | 94.5 | 94.3 | +0.20 | 0.48 | −0.29 (444) | +0.16 (276) |
| Tracker | Winner | 147 | 97.3 | 96.1 | +1.18 | 1.00 | none | none |
| Period | Tail spread/total | 10,949 | 92.1 | 92.6 | −0.42 | −1.12 | −0.84 (199) | −0.25 (3,133) |
| Period | Winner | 1,596 | 95.1 | 95.6 | −0.47 | −0.81 | none | +0.79 (48) |
| MLB | YES floor | 1,543 | 93.0 | 92.1 | +0.89 | 1.45 | none | none |
| MLB | NO ceiling | 4,502 | 92.6 | 93.5 | −0.89 | −2.03 | none | +8.0 (7) |

Placed legs are scored at the ask (no mid on file), the others at the mid. In no category does a flagged subset differ from its base by more than noise. Tail spread and total legs at 90%+ hit at their mid on both the tracker (94.5 against 94.3) and the period panel (92.1 against 92.6); the picker neither finds nor improves a booster.

### 4.8 Outcome-free forward check and sealed tests

On the Dec 27–29 period legs (2,537 tight quotes, no outcome read), the cells the picker holds cover 373 legs:

| Test | Cells | Unseen legs | Expected hits at mid | If the graded gap carried |
|---|---|---:|---:|---:|
| T969-1 | Four veto cells | 323 | 296.3 | 291.4 |
| T969-2 | One boost cell | 50 | 43.8 | 45.7 |
| T969-3 | MLB features frozen on 2026 | 2027 season | n/a | n/a |

T969-1 separates its two readings by 4.9 hits, about one SD, so three slates cannot settle it. It is registered so the count accumulates. Details are in `CLA-969_scripts/sealed_forecast_dec27_29.json`. Score only after Blaine opens Dec 27+ results.

## 5. What this means for each leg type

| Target | Finding | Action |
|---|---|---|
| 90%+ legs | Mid is the leg probability on MLB floors and ceilings within 1 pp; no repo feature moves it | Price and rank by the tight mid |
| Protected star floors | No Protected K series in the panel. Placed `*PROT` YES at 90c+ ask: 89.3% against 93.5c on 6 slates | Keep the 96c floor; no change |
| NO ceilings | MLB ceilings 90%+ run about 1 pp under the mid overall; no feature tercile explains or sharpens it | No player NO ceiling traps; existing lead S961-1 only |
| Right-tail breakouts | Dispersion (start-to-start volatility) does not mark breakouts: slope z 0.16 on 90%+ ceilings | None |
| Tail-total and spread boosters | 90%+ tail legs hit at their mid on tracker and period panels; picker adds nothing | Keep existing vetting; no new booster |
| Dabble 16-leg accuracy | No ranking beats the mid beyond noise (best +5 hits of 1,968, t 0.93); the mid has the most perfect slips | Rank by mid; slips stay at exactly 16 legs |
| Combo multiplier efficiency | The repositories contain no pricing or fill content | Nothing to test |
| Pre-bet and post-mortem auditing | The bin-picker replay catches a z 3 to 4.5 illusion on five panels | Keep as a research audit (§6.2) |

At a capped ceiling rung, switch to a different player; nothing here changes that. All amounts in this report are probabilities, so no stake is implied; any later paper test is on single contracts in dollars.

## 6. Implementable output

### 6.1 Feature code (prototype; mirrors the jq that produced §4)

```python
from math import lgamma, log, sqrt

def log2_choose(n, k):
    return (lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)) / log(2)

def asof_features(prior_starts, league_k, league_pa, decay=0.7):
    """prior_starts: this pitcher's starts on EARLIER dates, oldest first.
    Each start: {"k": strikeouts, "pa": batters faced, "R": rungs hit - sum of rung mids}.
    league_k, league_pa: totals over all starts on earlier dates."""
    n = len(prior_starts)
    K = sum(s["k"] for s in prior_starts)
    PA = sum(s["pa"] for s in prior_starts)
    if n < 3 or PA < 40 or K <= 0 or league_pa <= 0:
        return None
    p_l, r = league_k / league_pa, K / PA
    e = w = 0.0
    for s in prior_starts:                      # oldest first
        e, w = e * decay + s["R"], w * decay + 1.0
    per_start = [log2_choose(s["pa"], s["k"]) / s["pa"] for s in prior_starts if s["pa"] > 0]
    return {
        "supp_z": (K - PA * p_l) / sqrt(PA * p_l * (1 - p_l)),
        "drama_cum": log2_choose(PA, K) / PA,
        "drama_mean": sum(per_start) / len(per_start),
        "dispersion": sum((s["k"] - s["pa"] * r) ** 2 for s in prior_starts) / (PA * r * (1 - r)),
        "mkt_rating": e / w,
    }
```

### 6.2 Bin-picker replay (audit procedure)

Run this before any class, band or feature bin is proposed as a boost or veto.

```python
def replay(legs, min_n=30, zcut=2.0):
    """legs: dicts with date, cell, p (mid), hit (0/1), sorted by date.
    Returns per-leg flags using only earlier dates."""
    state, out = {}, []
    for date in sorted({l["date"] for l in legs}):
        today = [l for l in legs if l["date"] == date]
        for l in today:
            se, var, n = state.get(l["cell"], (0.0, 0.0, 0))
            z = se / sqrt(var) if n >= min_n and var > 0 else 0.0
            out.append({**l, "wf_boost": z >= zcut, "wf_veto": z <= -zcut})
        for l in today:                         # update only after the whole date is flagged
            se, var, n = state.get(l["cell"], (0.0, 0.0, 0))
            state[l["cell"]] = (se + l["hit"] - l["p"], var + l["p"] * (1 - l["p"]), n + 1)
    return out
```

Report four numbers for any proposed bin: the hindsight gap, the walk-forward gap, the date-clustered z of the walk-forward gap, and the count of cells scanned (chance gives 2.3% of them at z ≥ 2 on each side). Measured here: a hindsight gap of 2.0 to 2.4 pp shrinks to about −0.3 pp forward.

### 6.3 Shadow schema `cla969.repo_feature_shadow.v1`

One JSON line per leg. The writer never changes a price, rank or ticket.

| Field | Type | Note |
|---|---|---|
| `schema` | string | `cla969.repo_feature_shadow.v1` |
| `leg` | string | ticker and side |
| `slate` | date | Pacific date |
| `sport`, `leg_class`, `side` | string | six core sports only |
| `mid`, `ask`, `width_c` | number | quote at decision time |
| `supp_z`, `drama_mean`, `dispersion`, `mkt_rating` | number or null | §6.1; null before 3 starts and 40 batters |
| `tercile` | object | L, M or H per feature, frozen cuts of §3 |
| `wf_boost`, `wf_veto` | boolean | §6.2 state at quote time |
| `cells_scanned` | integer | for the chance count |
| `action` | string | always `shadow_only` |
| `result` | null | filled only by the grader after the holdout opens |

### 6.4 Promotion criteria

A feature or bin from this family moves from shadow to a paper test on single contracts only if all of these hold, and to live use only after Blaine says yes:

1. Forward, frozen parameters: date-clustered z of the Brier change against the raw tight mid is −3.0 or beyond on 2,000+ legs at 85c+.
2. Same sign in both halves of the forward window and on quotes 2c wide or tighter.
3. The gain holds against the ask, at real fees.
4. Bin rules: the walk-forward gap is at least half the hindsight gap and its date-clustered z is 3.0 or more.
5. Every look is in the ledger, and one holdout stays untouched.

Nothing in this brief meets item 1. The nearest cell is z −0.99, and it is the plain class shift on ceilings, not a repository feature.

## 7. Limits

- **One season of MLB.** The features and the test are both 2026. A frozen 2027 test is registered (T969-3).
- **My transfers, not the authors' code.** No repository was run. The strikeout form of the Bernoulli model and the start-level rating are my constructions (§1).
- **Quote time.** MLB legs are scored at the last pre-game quote, often minutes before first pitch. CLA-962 found the same nulls at the 6-hour quote.
- **Placed panel.** It is scored at the ask and spans 17 dates; its `*PROT` cells rest on 5 or 6 slates.
- **Frozen tercile cuts** come from 315 early-season starts, so the dispersion terciles are unbalanced later in the season. The continuous arm (§4.4, arm B) does not depend on the cuts and agrees.
- **16-leg slates** use Kalshi strikeout legs as a proxy; they are not Dabble slips.
- **Unexecuted code.** The Python in §6 and in the scripts folder has not been run here.

## 8. Files

`research/claude_architect/reports/CLA-969_scripts/`:

| File | Content |
|---|---|
| `in_p934_legs.jsonl` | Input copy (26,098 legs) |
| `st969.jsonl` | 4,075 starts with as-of features |
| `l969.jsonl` | 26,098 legs folded, with features and terciles |
| `wf969.jsonl`, `wfc969.jsonl` | Walk-forward haircut and slope rows |
| `wfg969.jsonl` | 64,282 four-panel legs with picker flags |
| `res_a1_buckets.json`, `res_a1b_slopes.json` | §4.1–4.3 |
| `res_a2_wf_haircut.jsonl`, `res_a2c_wf_slope.jsonl` | §4.4 |
| `res_a5_consensus.json`, `res_a4_slates16.json` | §4.5–4.6 |
| `res_g_selector_audit.jsonl`, `res_g2_cat90.jsonl`, `res_g3_final_cells.jsonl`, `res_g3b_mlbf_cells.json` | §4.7 |
| `sealed_forecast_dec27_29.json` | T969-1 to T969-3 |
| `multiple_testing_ledger.jsonl` | 253 looks, 0 promoted |
| `README.md`, `cla969_repo_feature_audit.py` | jq programs and the unexecuted port |
