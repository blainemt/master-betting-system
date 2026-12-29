# CLA-187 — Walk-Forward Validation: "Verdict" (discovery note of 2026-12-24)

Worker 7, Claude Architect. Written 2026-12-27 (PT). Research only: no bets, no RFQs, no production edits, no SQLite, no commits.

Reference input: `research/discovery/2026-12-24_discovery.md`, section "Verdict", and the three candidate experiments it points to in `research/discovery/2026-12-24_experiments.json`.

---

## 0. Bottom line

The note's verdict reads: *"No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses that match our existing gaps. Candidate experiments are in 2026-12-24_experiments.json."*

**That verdict holds. All three candidate experiments fail their own pass rules on our data, and none of them raises the hit rate or the calibration of 90%+ legs. Nothing is promoted.**

| Claim or experiment | Test on our files | Result | Decision |
|---|---|---|---|
| "No new edge" | All three experiments below, plus two dates after the note (Dec 25, Dec 26) | No rule beats the plain Kalshi mid on Brier or on realized hit rate | **Confirmed** |
| Horizon-dependent calibration of 90%+ legs (experiment 2) | 8,542 tight 90c+ legs, 608 games, 15 test dates, fits on strictly earlier dates; scored two ways (28,552 as-of leg-checkpoints and 21,410 changed-quote rows, §2) | Horizon-specific slope vs pooled slope: Brier −0.03 ×10⁻⁴ (SE 0.07) as-of and +0.07 (SE 0.13) on changed quotes; better on 6 and 7 of 15 days. Both fits lose to the raw mid (+0.54 and +0.57 ×10⁻⁴ as-of, SE 0.21 and 0.25) | **Reject** |
| Leg-count markup curve for parlay prices (experiment 1) | 283 real tickets, 32 test days, fits on strictly earlier tickets | Monotone step in leg count vs flat markup: error −0.026 (SE 0.022). It loses to a one-slope curve in the posted multiple by 0.100 (SE 0.035). Leg count added on top of the posted-multiple curve makes error worse (+0.015, SE 0.005) | **Reject** as a pricing model |
| Ask-shrink weight for NCAAB 90%+ legs (experiment 3) | 4,564 NCAAB legs, 510 games, 15 test dates | Fitted shrink beats the raw ask on 7 of 15 days (needed: every fold). A flat 0.945 cap on top of the ask is worse than the raw ask (+4.3 ×10⁻⁴, SE 1.5) | **Reject** |

What the two papers say is true in direction on our data, and it is already in what we do:

- Markup over the product of leg asks does rise with leg count in the raw table (median price 1.00x the ask product at 6–10 legs, 1.97x at 46+ legs). Leg count is a stand-in for the posted multiple, which predicts the price far better.
- Calibration slopes are close to 1 at every same-day horizon (0.89 to 1.14 across sports and buckets), as the second paper reports for short horizons. There is no horizon bucket where a correction helps.

Three observations go to shadow logging, not to rules (§7): a placement-time re-check of the 90c floor, a flag for legs placed more than an hour before start, and a leg-count field on the existing price-curve residual.

Standing rules are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, a different player when a safer ceiling rung is capped.

---

## 1. What "Verdict" contains and how each part was tested

The heading has three testable parts.

1. **"No new edge."** Tested by checking whether either hypothesis, turned into a rule, improves realized hit rate, Brier score or calibration of 90%+ legs, on chronological splits and on the two dates after the note was written.
2. **"Parlay-markup hypothesis"** (Moshrefi, arXiv:2607.14430): parlay price over the product of leg prices rises with leg count. Experiment 1 turns this into a leg-count markup curve that must beat a flat and a linear baseline out of sample.
3. **"Horizon-calibration hypothesis"** (Le, arXiv:2602.19520, and Moshrefi's time-to-expiry result): calibration depends on time to start. Experiment 2 turns this into a horizon-specific calibration slope for 90%+ legs that must beat a pooled slope. Experiment 3 is a cross-validated ask-shrink for NCAAB 90%+ legs.

The papers were not re-read (web access is withheld in this runner). Their claims are taken as the note states them.

Terms used throughout:

- **Ask, bid, mid**: the leg's own-side quote. Mid = (ask + bid) / 2.
- **Tight**: ask − bid of 5c or less. All 90c+ tables use tight quotes, because wide quotes overstate hit rates badly (CLA-125, CLA-174).
- **90c+**: ask of 0.90 or more at the quote being scored.
- **Lead**: time from the quote to the scheduled start.
- **Gap**: realized hit rate minus the mid, in percentage points (pp).
- **Brier**: mean squared error of a probability against the 0/1 outcome. Lower is better. Differences are shown ×10⁻⁴.
- **SE**: date-clustered standard error (all legs on one slate date form one cluster).
- **Posted multiple**: 1 / product of leg asks. **Markup**: ln(price paid / product of leg asks).

---

## 2. Data, splits and controls

| Panel | Built from | Size | Used for |
|---|---|---|---|
| `hz1.jsonl` | `research/forward_tracker/log.jsonl` (220,855 quote rows) joined to `results.jsonl` | 100,736 leg-quote rows: one per leg per lead bucket. 31,103 settled legs, 943 games, 21 slate dates (Dec 3–25). NBA props 14,341 legs, NCAAB lines 14,626, NHL points 2,136 | Horizon tests (§3), NCAAB shrink (§5) |
| `asof.jsonl` | `hz.jsonl` | 134,472 leg-checkpoint rows: the quote in force 10 min, 1h, 3h, 6h, 12h and 24h before start | Horizon tests, decision-time view (§3) |
| `wf.jsonl`, `wf_asof.jsonl` | `hz1.jsonl`, `asof.jsonl` | 69,583 and 94,020 test rows on 15 dates (Dec 9–25), each with predictions fit on earlier dates only | Walk-forward scoring (§3.3) |
| `tk.jsonl` | `CLA-175_scripts/tl.jsonl` (561 graded real Kalshi combo tickets, Sep 23 – Dec 26) | 339 tickets with every leg priced, graded and in the six core sports; Oct 21 – Dec 26, 42 placement days, $584.35 staked | Markup tests (§4) |
| `mk_wf.jsonl` | `tk.jsonl` | 283 test tickets on 32 days (Nov 10 – Dec 26); first fit uses 56 earlier tickets | Walk-forward pricing (§4.2) |
| `plc_hz.jsonl` | `tl.jsonl` joined to start times from `CLA-090_scripts/legs_fl.jsonl` by game code | 7,363 placed ticket-leg rows on 195 tickets (Dec 3–25) with hours from placement to start | Placement timing (§3.8) |
| Dec 26 holdout | `CLA-174_scripts/panel_dec26.jsonl` | 407 tight 90c+ pre-game legs, 19 games (NBA 8, NHL 11) | Forward check (§3.5) |

Controls:

- **Chronological walk-forward.** Every fitted number is estimated on slate dates strictly before the test date, with an expanding window. The first six tracker dates (Dec 3–8) and the first ten ticket days are training only.
- **Information timing.** A leg-quote row uses only the ask and bid logged at that time. The outcome joins afterwards by ticker.
- **Six core sports only.** The tracker follows NBA, NCAAB and NHL. NFL, NCAAF and MLB have no pre-game quote history on disk, so the horizon tests say nothing about them. Tickets holding any leg outside the six sports were dropped.
- **NCAAB is reported apart.** It is half of the tracked legs and is not allowed on Kalshi tickets by the pre-bet audit.
- **Two ways of placing a quote in time.** The tracker runs about hourly but writes a row only when a leg's ask, bid or model probability has changed (`research/forward_tracker/ft_common.py:63-64`). So this report uses two views:
  - **Changed-quote rows** (`hz1.jsonl`): each logged row sits in the lead bucket where it was written (under 1h, 1–3h, 3–6h, 6–12h, 12–24h, 24h+). At most one row per leg per bucket (4 duplicates removed out of 100,740). This view isolates fresh quotes.
  - **As-of checkpoints** (`asof.jsonl`, 134,472 rows): the last logged quote is carried forward to 10 minutes, 1h, 3h, 6h, 12h and 24h before start. This is the quote a builder would have seen at that time, so it is the decision-relevant view.

Both views are reported, and they agree.

Limits of this test against the plans in `2026-12-24_experiments.json`:

- The plans freeze fits on 2024-25 and 2025-26. No readable Kalshi leg-quote or parlay-fill history exists for those seasons, so everything here is within-season (Dec 3–26 for legs, Oct 21 – Dec 26 for tickets).
- The plans name 0–24h, 24–72h and 72h+ buckets. Our quotes are same-day: 415 tight 90c+ rows sit beyond 24h and none meaningfully beyond 72h. The long-horizon slope of 1.74 in the paper cannot be tested here and does not apply to how we place.
- The plans ask for bootstrap intervals and a Benjamini-Hochberg correction. Only `jq` runs in this runner, so intervals are date-clustered sandwich errors. No comparison passes even before correction, so the correction changes nothing.
- Python was refused in this runner (DuckDB was refused in earlier runs and not retried), so every number comes from inline `jq` programs, saved in the scripts README. The prototype in §7.3 was written but not executed.

---

## 3. Test A — does calibration of 90%+ legs depend on time to start?

### 3.1 Bucket table, all dates (tight quotes, ask 0.90+)

As-of checkpoints (the quote in force at that time; 12,060 distinct legs):

| Checkpoint before start | Legs | Games | Days | Ask | Mid | Hit | Gap vs mid (pp) | SE | Mean quote age (h) |
|---|---|---|---|---|---|---|---|---|---|
| 10 min | 11,021 | 916 | 21 | 94.3 | 93.1 | 93.4 | +0.2 | 0.2 | 1.9 |
| 1h | 10,467 | 899 | 21 | 94.2 | 93.1 | 93.2 | +0.1 | 0.2 | 2.3 |
| 3h | 8,763 | 844 | 21 | 94.3 | 93.1 | 93.2 | +0.1 | 0.3 | 2.5 |
| 6h | 6,922 | 741 | 20 | 94.3 | 93.0 | 93.0 | −0.1 | 0.3 | 2.5 |
| 12h | 3,005 | 510 | 20 | 94.5 | 92.9 | 92.1 | −0.8 | 0.6 | 5.4 |
| 24h | 415 | 155 | 18 | 94.8 | 93.3 | 93.5 | +0.2 | 0.9 | 2.2 |

Changed-quote rows (12,062 distinct legs; a leg appears in each lead bucket where a changed quote at 90c+ was logged):

| Lead | Leg-quotes | Games | Days | Ask | Mid | Hit | Gap vs mid (pp) | SE | Brier at ask | Brier at mid |
|---|---|---|---|---|---|---|---|---|---|---|
| Under 1h | 6,703 | 831 | 19 | 94.0 | 92.8 | 92.9 | 0.0 | 0.2 | 0.06581 | 0.06568 |
| 1–3h | 7,316 | 838 | 19 | 94.1 | 92.9 | 92.7 | −0.1 | 0.3 | 0.06696 | 0.06670 |
| 3–6h | 7,005 | 764 | 18 | 94.1 | 92.9 | 93.0 | +0.1 | 0.4 | 0.06468 | 0.06455 |
| 6–12h | 6,286 | 607 | 18 | 94.1 | 92.9 | 92.8 | −0.1 | 0.3 | 0.06630 | 0.06602 |
| 12–24h | 2,951 | 493 | 19 | 94.5 | 92.9 | 92.0 | −0.9 | 0.6 | 0.07338 | 0.07270 |
| 24h+ | 415 | 155 | 18 | 94.8 | 93.3 | 93.5 | +0.2 | 0.9 | 0.05926 | 0.05911 |

Reading: in both views the mid is calibrated to within 0.2 pp at every lead under 12 hours. Quotes 12 hours or more out run 0.8–0.9 pp under the mid (SE 0.6, z about 1.4), which is not a result on its own. The ask overstates at every lead, by 1.1–1.4 pp under 12 hours and 2.5 pp at 12–24h, where quotes are wider.

Inside the last hour: 30–60 minutes before start the gap is +0.2 pp (SE 0.3; 4,917 leg-quotes); 10–30 minutes, −0.7 pp (SE 0.6; 1,760). The tracker has only 26 tight 90c+ rows inside the last 10 minutes, so the paper's "step-like in the last 10 minutes" claim cannot be tested pre-game. In-play evidence is in §3.8.

### 3.2 By leg class and lead

Changed-quote rows. Columns: leg-quotes / mid / hit / gap vs mid (SE).

| Class | Under 1h | 1–3h | 3–6h | 6–12h | 12–24h | All leads |
|---|---|---|---|---|---|---|
| NBA YES props (unprotected twin of `*PROT` floors) | 666 / 91.6 / 91.0 / −0.6 (1.1) | 694 / 91.7 / 91.2 / −0.4 (0.7) | 642 / 91.7 / 91.0 / −0.8 (0.9) | 723 / 91.6 / 90.7 / −0.9 (1.0) | 363 / 91.2 / 89.5 / −1.7 (2.0) | 3,137 / 91.6 / 90.7 / −0.9 (0.7) |
| NBA NO props (NO ceilings) | 2,110 / 92.7 / 92.9 / +0.2 (0.5) | 2,145 / 92.8 / 93.0 / +0.2 (0.7) | 1,774 / 92.7 / 93.1 / +0.3 (0.6) | 1,843 / 92.8 / 93.3 / +0.5 (0.7) | 970 / 92.5 / 91.5 / −0.9 (1.1) | 9,041 / 92.7 / 92.9 / +0.2 (0.6) |
| NCAAB totals and spreads (tail lines) | 3,608 / 93.2 / 93.2 / 0.0 (0.4) | 4,099 / 93.2 / 93.0 / −0.2 (0.5) | 4,150 / 93.3 / 93.4 / +0.1 (0.6) | 3,235 / 93.4 / 93.2 / −0.2 (0.5) | 1,514 / 93.4 / 92.5 / −0.8 (1.0) | 16,648 / 93.3 / 93.2 / −0.1 (0.5) |
| NHL points | 309 / 91.7 / 92.2 / +0.6 (1.2) | 361 / 91.5 / 91.4 / −0.1 (1.2) | 407 / 91.4 / 91.4 / 0.0 (1.5) | 425 / 91.3 / 91.1 / −0.2 (1.1) | none | 1,502 / 91.4 / 91.5 / 0.0 (1.0) |
| NCAAB moneyline | 10 | 17 | 32 | 60 / 94.9 / 96.7 / +1.8 (2.0) | 104 / 95.0 / 96.2 / +1.1 (1.4) | 348 / 95.0 / 95.7 / +0.7 (1.5) |

The as-of view gives the same picture. Gap vs mid at the 10 min / 1h / 3h / 6h / 12h checkpoints:

- NBA YES props: −0.2 / −0.3 / −0.7 / −1.0 / −1.6 (1,113 legs at 10 min, 365 at 12h).
- NBA NO props: +0.3 / +0.2 / +0.3 / +0.6 / −0.9 (3,044 to 976).
- NCAAB totals and spreads: +0.2 / +0.2 / +0.1 / −0.2 / −0.8 (6,104 to 1,518).
- NHL points: +0.1 / −0.1 / +0.4 / −0.2 / none (600 to 425).

Reading:

- In the four classes with 300 or more leg-quotes per bucket, no bucket under 12 hours sits more than one standard error from that class's all-lead gap. NCAAB moneylines have 10–60 rows per bucket under 12 hours and are too thin to read.
- The 12–24h shortfall has the same sign in three classes (−1.7, −0.9, −0.8). The buckets share slate dates, so this is one weak observation, not three.
- NBA YES floors run slightly under the mid at every lead (−0.4 to −0.9 under 12h). This is the known YES-side shortfall, not a horizon effect. Protected tickers have no bid history on disk, so the protected floors themselves are measured only on placed legs (§3.8, §4.5).

### 3.3 Walk-forward model comparison

For each test date (Dec 9–25) and sport, fitted on all leg-quotes from earlier dates:

- **Pooled**: `logit(p) = a + b·logit(mid)`, one fit per sport.
- **Horizon slope**: the same form, one fit per sport and lead bucket (the experiment's proposal).
- **Horizon offset**: `logit(p) = c + logit(mid)`, one constant per sport and lead bucket.

All fits use Newton steps with a ridge penalty of 2 toward `a = 0, b = 1`. The whole procedure was run twice, once on as-of checkpoints and once on changed-quote rows, fitting and scoring inside each view. Both score the same 8,542 distinct tight 90c+ legs in 608 games on 15 dates.

- As-of: 28,552 leg-checkpoints. Hit rate 93.2%, mean mid 93.2%, mean ask 94.3%. Brier at the mid 0.062172.
- Changed-quote: 21,410 rows. Hit rate 92.8%, mean mid 92.9%, mean ask 94.1%. Brier at the mid 0.065897.

| Comparison (Brier ×10⁻⁴; negative = first is better) | As-of: difference (SE), days first is better of 15 | Changed-quote: difference (SE), days first is better of 15 |
|---|---|---|
| Ask vs mid | +2.09 (0.67), 4 | +2.72 (0.72), 4 |
| Pooled vs mid | +0.57 (0.25), 6 | +0.48 (0.22), 4 |
| Horizon slope vs mid | +0.54 (0.21), 6 | +0.56 (0.21), 3 |
| Horizon offset vs mid | +0.27 (0.19), 8 | +0.29 (0.11), 5 |
| **Horizon slope vs pooled** (the experiment's pass test) | **−0.03 (0.07), 6** | **+0.07 (0.13), 7** |
| Horizon offset vs pooled | −0.30 (0.12), 9 | −0.19 (0.23), 8 |

The experiment passes only if the horizon-specific slope beats the pooled slope with a confidence bound clear of zero. It does not in either view. Every fitted calibrator is slightly worse than using the mid as it stands. The offset-only version does beat the pooled fit on as-of checkpoints (z = 2.5), but only because the pooled fit is itself worse than the mid; against the mid the offset still loses (+0.27, SE 0.19).

On all prices, not only 90c+: horizon slope vs pooled +0.13 (SE 0.09) on 94,020 as-of rows and +0.13 (SE 0.18) on 69,583 changed-quote rows; horizon offset vs mid −0.25 (SE 0.69) and −0.15 (SE 0.44). Nothing there either.

CLA-185, a sibling brief on another heading of the same note, ran an as-of checkpoint shift independently and reports a Brier change of 0.00000 (SE 0.00001) on 31,988 test leg-checkpoints, per its summary. The two briefs agree.

By class, tight 90c+, changed-quote rows (Brier difference ×10⁻⁴, SE in brackets):

| Class | Rows | Legs | Games | Days | Hit | Mid | Pooled vs mid | Horizon slope vs mid | Horizon slope vs pooled | Days better |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA NO (ceilings) | 6,855 | 2,676 | 89 | 11 | 92.7 | 92.7 | +0.81 (0.33) | +0.86 (0.33) | +0.05 (0.17) | 6 of 11 |
| NBA YES (floor twin) | 2,497 | 1,035 | 89 | 11 | 90.7 | 91.6 | −0.11 (0.17) | −0.12 (0.39) | −0.01 (0.41) | 5 of 11 |
| NCAAB totals and spreads | 11,032 | 4,362 | 460 | 13 | 93.3 | 93.4 | +0.48 (0.39) | +0.53 (0.30) | +0.04 (0.18) | 4 of 13 |
| NCAAB moneyline | 245 | 126 | 126 | 14 | 95.9 | 94.7 | −0.68 (0.81) | −1.54 (1.70) | −0.86 (0.98) | 11 of 14 |
| NHL points | 781 | 343 | 51 | 8 | 93.1 | 91.4 | −0.17 (1.42) | +1.14 (1.61) | +1.31 (0.91) | 2 of 8 |

As-of, horizon slope vs pooled by class: NBA NO −0.10 (0.16); NBA YES +0.08 (0.22); NCAAB totals and spreads 0.00 (0.08); NHL points +0.13 (0.20); NCAAB moneyline −0.40 (0.20) on 126 games, where the gain against the mid is still not significant (−1.14, SE 1.23).

By lead, horizon slope vs pooled:

- Changed-quote buckets: under 1h −0.08 (0.21); 1–3h +0.06 (0.37); 3–6h +0.17 (0.19); 6–12h +0.15 (0.23); 12–24h +0.15 (1.45); 24h+ −0.36 (1.48).
- As-of checkpoints: 10 min −0.02 (0.09); 1h −0.02 (0.13); 3h −0.03 (0.10); 6h +0.19 (0.16); 12h −0.44 (1.39); 24h −0.56 (1.17).

No bucket or checkpoint shows a gain.

**Effect on realized hit rate.** Selecting legs with a predicted probability of 0.93 or more from the tight 90c+ set:

| Probability used | As-of: selected / hit rate | Changed-quote: selected / hit rate |
|---|---|---|
| Mid | 13,512 / 95.8% | 9,528 / 95.5% |
| Pooled fit | 15,017 / 95.6% | 10,371 / 95.2% |
| Horizon slope | 15,091 / 95.6% | 10,281 / 95.2% |
| Horizon offset | 14,669 / 95.7% | 10,451 / 95.2% |

The calibrators admit 8–12% more legs and the admitted set hits 0.1–0.3 pp less often. That is the opposite of what a hit-rate-first rule should do.

### 3.4 Fitted coefficients (latest fits, changed-quote rows)

| Sport (training dates) | Pooled a, b | Under 1h | 1–3h | 3–6h | 6–12h | 12–24h | 24h+ |
|---|---|---|---|---|---|---|---|
| NBA (Dec 3–23) slope b | 0.109, 0.942 | 0.943 | 0.939 | 0.923 | 0.980 | 0.888 | 0.965 |
| NBA offset c | | +0.049 | +0.049 | +0.038 | +0.026 | −0.059 | −0.034 |
| NCAAB (Dec 3–22) slope b | 0.092, 0.970 | 0.973 | 0.952 | 0.983 | 0.961 | 0.977 | 1.009 |
| NCAAB offset c | | +0.021 | +0.024 | +0.032 | +0.019 | +0.093 | +0.151 |
| NHL (before Dec 21) slope b | −0.035, 1.077 | 1.085 | 1.136 | 1.126 | n/a | n/a | n/a |
| NHL offset c | | +0.118 | +0.115 | −0.017 | n/a | n/a | n/a |

Training rows per NBA cell: 8,886 / 9,023 / 7,743 / 8,503 / 4,484 / 1,154.

Slopes sit between 0.89 and 1.14 with no ordering by lead. An offset of 0.05 logit units at a 93% leg is 0.33 pp. The NBA offsets fall from +0.05 under 3 hours to −0.06 at 12–24h, a swing of 0.7 pp, which the out-of-sample test above shows is not usable. This matches the paper's statement that sports slopes are near 1 at short horizons and that about half of raw slope variation is noise.

### 3.5 Dates after the note (Dec 25 and Dec 26)

The note is dated Dec 24, so these two dates are a forward check, using the §3.4 coefficients frozen before each date.

| Date | Legs or rows | Games | Hit | Mid | Brier: mid | ask | pooled | horizon slope | horizon offset |
|---|---|---|---|---|---|---|---|---|---|
| Dec 25 (NBA only; one row per leg per lead bucket) | 840 | 5 | 95.8 | 92.4 | 0.040938 | 0.040328 | 0.041092 | 0.041198 | 0.040844 |
| Dec 26 (NBA + NHL; last pre-game quote per leg) | 407 | 19 | 94.3 | 92.3 | 0.053664 | 0.053298 | 0.053483 | 0.053301 | 0.053351 |
| Dec 26 NBA | 308 | 8 | 93.5 | 92.4 | 0.061046 | 0.060779 | 0.061085 | 0.061047 | 0.060940 |
| Dec 26 NHL (all NO) | 99 | 11 | 97.0 | 92.1 | 0.030695 | 0.030021 | 0.029830 | 0.029203 | 0.029742 |

Legs ran 2–3 pp above the mid on both dates, so any forecast that sits higher scored better, the ask included. The spread across methods is at most 0.0006 on Dec 25 and 0.0004 on Dec 26. With 5 and 19 games these two dates cannot separate the methods and do not change the 15-date result.

### 3.6 The same legs, early price against late price

As-of quotes. 6,922 legs were tight 90c+ on the quote in force 6 hours before start; each is compared with the quote in force 10 minutes before start (741 games, 20 dates).

| | Mid at 6h | Mid at 10 min | Hit |
|---|---|---|---|
| All 6,922 legs | 93.0 | 93.0 | 93.0 |

Late minus early Brier: +0.6 ×10⁻⁴ (SE 1.3). The price six hours out is as good a probability as the price at the start, on average.

By price drift between the two quotes:

| Drift in mid | Legs | Games | Mid at 6h | Mid at 10 min | Hit | Gap vs late mid (SE) | NBA + NHL: legs / hit | NCAAB: legs / hit |
|---|---|---|---|---|---|---|---|---|
| Fell 3c or more | 95 | 63 | 91.0 | 86.8 | 83.2 | −3.7 (4.5) | 48 / 91.7 | 47 / 74.5 |
| Fell 1–3c | 1,212 | 460 | 92.4 | 91.0 | 92.7 | +1.6 (0.7) | 579 / 92.2 | 633 / 93.0 |
| Flat (within 0.75c) | 4,412 | 692 | 93.5 | 93.5 | 93.7 | +0.2 (0.3) | 1,957 / 93.0 | 2,455 / 94.2 |
| Rose 1c or more | 1,203 | 476 | 92.2 | 93.5 | 91.4 | −2.1 (1.1) | 499 / 90.2 | 704 / 92.3 |

Reading:

- Moves of 1–3c in either direction were not confirmed. Fallers hit at their earlier price (92.7 against 92.4 early and 91.0 late). Risers hit below both prices (91.4 against 92.2 early and 93.5 late). At this price level a 1–3c move between midday and start is mostly quote noise.
- A fall of 3c or more was followed by a low hit rate in NCAAB (74.5% on 47 legs) and not in NBA and NHL (91.7% on 48 legs). Both samples are small. This repeats the CLA-090 warning that pooled "price fell" effects come from NCAAB.
- A rising price on a 90c+ leg has not meant a safer leg (−2.1 pp against the late mid, SE 1.1; NBA and NHL −2.7, SE 1.3). CLA-185 reports the same for rises of 2c or more between first and last quote.

### 3.7 A placement-time re-check of the 90c floor

Rule: a leg chosen on the quote in force 6 hours out is dropped if, 10 minutes before start, its ask is under 0.90 or its quote is wider than 5c.

| Set | Legs | Games | Mid at selection | Mid at re-check | Hit |
|---|---|---|---|---|---|
| All selected at 6h | 6,922 | 741 | 93.0 | 93.0 | 93.0% |
| Kept by the re-check | 6,409 | 738 | 93.3 | 93.4 | 93.3% |
| Dropped | 513 | 311 | 89.4 | 87.8 | 88.3% |
| NBA + NHL: all | 3,083 | 155 | 92.3 | 92.2 | 92.4% |
| NBA + NHL: kept | 2,829 | 154 | 92.5 | 92.6 | 92.6% |
| NBA + NHL: dropped | 254 | 107 | 89.5 | 87.9 | 89.4% |

Reading: the re-check lifts the realized hit rate of the kept set by 0.3 pp across the three sports and by 0.2 pp in NBA and NHL. The dropped NBA and NHL legs hit 89.4%, which is their 6-hour price (89.5), not their lower late price (87.9). The re-check costs nothing and removes legs that no longer meet the floor on the current quote, so it belongs in the audit log; it is not a hit-rate gain.

### 3.8 Placed legs by time from placement to start

Placed ticket legs at ask 0.90+, Dec 3–25, one row per distinct leg per lead bucket. No bid is recorded for placed legs, so the comparison is against the ask. In the tracked universe the ask overstates by 1.1–1.4 pp at this price level under 12 hours, so a gap near −1.1 is "on the mid".

| Placement lead | Legs | Tickets | Days | Ask | Hit | Gap vs ask (pp) | SE |
|---|---|---|---|---|---|---|---|
| In play (after start) | 213 | 21 | 6 | 92.9 | 89.2 | −3.7 | 1.0 |
| Under 1h | 690 | 67 | 10 | 92.7 | 92.5 | −0.2 | 0.7 |
| 1–3h | 716 | 67 | 9 | 92.8 | 91.5 | −1.3 | 0.7 |
| 3–6h | 473 | 63 | 11 | 92.5 | 90.9 | −1.6 | 0.9 |
| 6–12h | 92 | 20 | 5 | 92.4 | 89.1 | −3.3 | 2.8 |
| 12h+ | 10 | 1 | 1 | 94.2 | 90.0 | −4.2 | n/a |

Under 1h against 1h or more (pre-game only), with the difference clustered by date:

| Set | Legs under 1h | Legs 1h+ | Days | Gap under 1h | Gap 1h+ | Difference (pp) | SE |
|---|---|---|---|---|---|---|---|
| All classes | 690 | 1,102 | 13 | −0.2 | −1.4 | +1.2 | 0.7 |
| Excluding NCAAB | 638 | 946 | 11 | −0.1 | −1.1 | +1.1 | 0.7 |
| NBA | 586 | 763 | 11 | 0.0 | −1.3 | +1.3 | 0.8 |
| NO ceilings | 395 | 632 | 11 | 0.0 | −0.2 | +0.2 | 1.4 |
| `*PROT` YES floors | 107 | 188 | 3 | −1.4 | −3.7 | +2.2 | 4.1 |
| Unprotected YES props | 131 | 92 | 9 | +1.3 | −4.7 | +5.9 | 4.0 |
| Tail totals and spreads | 54 | 185 | 8 | −3.4 | −1.4 | −1.9 | 4.1 |

Reading:

- Legs placed inside the last hour ran 1.2 pp better against their ask than legs placed earlier (z = 1.7). The sign holds in NBA and for YES props; it is absent for NO ceilings and reversed for tail lines. This is a lead, not a finding. The tracked universe (§3.1) shows no such gap under 12 hours, so if it is real it is about which legs we pick early, not about the market's calibration.
- Legs placed after the start hit 89.2% against a 92.9c ask (−3.7 pp, SE 1.0; 213 legs on 6 days). `*PROT` YES floors placed in play: 81.0% against 92.1c (42 legs, 2 days). This is the one place where the "calibration breaks down close to expiry" claim shows on our book, and it agrees with CLA-100 and CLA-124. CLA-185 splits these legs by ticket tag and reports that the shortfall sits on tickets not tagged `LIVE` (−6.2 pp, SE 2.2, 211 legs), per its summary. It supports the live restrictions already in place; it adds no new rule.

---

## 4. Test B — does parlay markup rise with leg count, and is leg count a usable pricing input?

### 4.1 Raw table

339 real tickets, every leg priced and graded. Price per contract `P` is backed out of the all-in cost per contract `c = stake / contracts` by removing the fee: `P = (1.07 − sqrt(1.1449 − 0.28·c)) / 0.14`. `A` is the product of leg asks.

| Legs on ticket | Tickets | Days | Median markup ln(P/A) | Price as multiple of A | Mean markup | Median posted multiple | Median legs per game |
|---|---|---|---|---|---|---|---|
| 2–5 | 9 | 6 | 0.017 | 1.02x | 0.049 | 4.8x | 2.0 |
| 6–10 | 19 | 12 | 0.000 | 1.00x | −0.049 | 4.1x | 2.0 |
| 11–15 | 40 | 20 | 0.111 | 1.12x | 0.315 | 156x | 1.8 |
| 16–20 | 44 | 18 | 0.304 | 1.36x | 0.322 | 129x | 2.0 |
| 21–30 | 61 | 21 | 0.419 | 1.52x | 0.734 | 189x | 3.0 |
| 31–45 | 99 | 28 | 0.564 | 1.76x | 0.727 | 273x | 3.5 |
| 46+ | 67 | 21 | 0.678 | 1.97x | 0.877 | 665x | 5.0 |

The direction the paper reports is there: from 6–10 legs upward the median markup rises at every step. Leg count, posted multiple and legs per game all rise together in this table (correlation of leg count with log posted multiple 0.48; of log posted multiple with markup 0.66; of leg count with markup 0.36).

### 4.2 Walk-forward pricing comparison

Each model predicts `ln(P/A)` for a ticket from tickets placed on earlier days only. 283 test tickets on 32 days. Error is in log units (0.10 is roughly 10% of price).

| Model | Mean abs error | RMSE | Bias | Median abs error |
|---|---|---|---|---|
| M0: product of asks (no markup) | 0.655 | 1.038 | +0.628 | 0.438 |
| M1: flat markup (earlier median) | 0.535 | 0.890 | +0.282 | 0.337 |
| M2: linear in leg count | 0.539 | 0.809 | −0.062 | 0.392 |
| M3: monotone step in leg count (the experiment's curve; seven buckets, earlier medians, forced non-decreasing) | 0.509 | 0.832 | +0.129 | 0.350 |
| M4: one slope above 20x posted, `s·(u − ln 20)⁺` | 0.409 | 0.631 | −0.011 | 0.302 |
| M5: three-knot posted-multiple curve (CLA-079 slopes, not refit here) | 0.332 | 0.485 | +0.040 | 0.215 |
| M7: M5 plus a fitted `ln(leg count)` term | 0.346 | 0.502 | +0.047 | 0.216 |

Paired differences in absolute error, clustered by placement day:

| Comparison | Difference | SE | Days first is better (of 32) |
|---|---|---|---|
| M3 step in legs vs M1 flat | −0.026 | 0.022 | 17 |
| M3 step in legs vs M2 linear in legs | −0.030 | 0.031 | 22 |
| M2 linear vs M1 flat | +0.004 | 0.048 | 15 |
| M4 posted-multiple slope vs M3 step in legs | −0.100 | 0.035 | 23 |
| M5 curve vs M3 step in legs | −0.177 | 0.052 | 28 |
| M7 curve + leg count vs M5 curve | +0.015 | 0.005 | 11 |

The experiment passes only if the leg-count curve beats both the flat and the linear baseline with a lower bound above zero. It beats neither (z = 1.2 and 1.0). A single slope in the posted multiple, fit the same walk-forward way, beats the leg-count curve by 0.10 (z = 2.9). Adding leg count to the posted-multiple curve raises the error and helps on only 11 of 32 days.

M5 uses slopes that CLA-079 chose on a sample overlapping these tickets, so it is a reference line here, not a clean out-of-sample score. CLA-177 refit those slopes day by day and reported 0.306 on its 219-ticket set. M4 is fully walk-forward and already settles the comparison.

Tickets placed after the note (Dec 25–26; 40 tickets, 8–50 legs): mean abs error 0.412 product, 0.421 flat, 0.463 linear in legs, 0.402 step in legs, 0.263 posted-multiple slope, 0.231 curve, 0.231 curve plus leg count. Same ordering.

### 4.3 Leg count inside a posted-multiple zone

| Posted multiple | Up to 30 legs: tickets / median legs / median markup | Over 30 legs: tickets / median legs / median markup |
|---|---|---|
| Under 20x | 46 / 15 / −0.007 | 6 / 34 / 0.058 |
| 20–300x | 74 / 19 / 0.196 | 61 / 39 / 0.316 |
| 300–3,000x | 51 / 18 / 0.583 | 78 / 46 / 0.723 |
| 3,000x+ | 2 / 24.5 / 4.208 | 21 / 45 / 2.046 |

Inside the two middle zones the longer tickets paid 0.12–0.14 more in log markup. Longer tickets inside a zone also sit higher in that zone and carry more legs per game (median 3.5–5 against 2–3), and CLA-177 found the legs-per-game term (+0.058, SE 0.015) while leg count entered negative once that was controlled. The fitted `ln(leg count)` slope after the curve ranged from 0.006 to 0.136 across the 32 fits. There is no stable leg-count effect to build on.

### 4.4 What the markup cost, in dollars

| Legs on ticket | Tickets | Staked | Returned | Wins | Wins needed to break even (sum of P) | Expected wins at asks (sum of A) | Expected wins at ask − 1.1c per leg | Mean misses per ticket |
|---|---|---|---|---|---|---|---|---|
| 2–10 | 28 | $51.90 | $41.43 | 4 | 7.07 | 7.13 | 6.63 | 1.9 |
| 11–30 | 145 | $255.59 | $12.72 | 2 | 6.22 | 5.15 | 4.11 | 4.3 |
| 31+ | 166 | $276.87 | $0.00 | 0 | 2.08 | 1.48 | 0.93 | 6.1 |
| All | 339 | $584.35 | $54.15 | 6 | 15.36 | 13.75 | 11.67 | 5.0 |

The "ask − 1.1c" column is an approximation of mid-calibrated legs (1.1c is the half-spread of tight 90c+ quotes in the tracked panel; cheaper legs are wider, so this column is generous).

Reading: on tickets of 31 or more legs we paid for 2.08 wins, the asks implied 1.48, and legs that hit at their mids would deliver about 0.93. Actual: none in 166 tickets and $276.87. The shortfall has two parts that this brief measures separately. In aggregate the price is 1.4x the ask product (markup), and the ask product is about 1.6x the mid-calibrated chance (each ask overstates by its half-spread, compounded over 40–60 legs). Both grow with length. Neither is new, and neither is fixed by a leg-count curve.

### 4.5 Do legs on longer tickets hit less often?

Placed legs at ask 0.90+, one row per distinct leg per ticket-length bucket, all dates:

| Legs on ticket | Legs | Tickets | Days | Ask | Hit | Gap vs ask (pp) | SE | December only: legs / gap (SE) |
|---|---|---|---|---|---|---|---|---|
| 6–10 | 52 | 11 | 9 | 92.8 | 92.3 | −0.5 | 2.8 | 31 / −2.0 (3.8) |
| 11–15 | 64 | 16 | 13 | 93.0 | 96.9 | +3.8 | 1.8 | 24 / +3.7 (3.9) |
| 16–20 | 114 | 25 | 17 | 92.3 | 93.9 | +1.6 | 2.1 | 49 / +2.0 (1.7) |
| 21–30 | 266 | 41 | 19 | 92.8 | 94.4 | +1.5 | 1.4 | 107 / −0.4 (2.7) |
| 31–45 | 1,014 | 99 | 29 | 92.7 | 91.5 | −1.2 | 0.9 | 698 / −2.3 (1.0) |
| 46+ | 2,358 | 91 | 23 | 93.0 | 91.9 | −1.1 | 0.5 | 1,840 / −1.4 (0.6) |

Legs on tickets of 31 or more legs hit about 1.1 pp under their ask, which is the mid. Legs on 11–30 leg tickets ran 1.5–3.8 pp over their ask across all dates, but those tickets are mostly October and November, when placed NBA legs beat the ask (the CLA-103 period effect). In December the gap between 11–30 leg tickets (180 legs, +0.8 pp) and 31+ leg tickets (2,538 legs, −1.7 pp) is about 2.5 pp with a standard error near 1.8 (combined from the bucket errors, treating buckets as independent). No leg-count rule follows.

By class, same legs (distinct legs at 0.90+):

| Class | Legs | Tickets | Days | Ask | Hit | Gap vs ask (pp) | SE |
|---|---|---|---|---|---|---|---|
| NO ceilings | 1,685 | 141 | 25 | 93.0 | 93.2 | +0.2 | 0.6 |
| `*PROT` YES floors | 401 | 52 | 6 | 93.5 | 88.8 | −4.7 | 0.5 |
| Tail totals and spreads | 464 | 90 | 24 | 92.5 | 91.8 | −0.7 | 0.8 |
| Unprotected YES props | 679 | 109 | 32 | 92.8 | 92.5 | −0.3 | 0.8 |
| Moneylines | 29 | 16 | 11 | 92.7 | 96.6 | +3.8 | 3.6 |

The protected-floor shortfall (−4.7 pp on six dates) is the largest number in this report and neither hypothesis in the note touches it. It is covered in CLA-103, CLA-171 and CLA-178.

---

## 5. Test C — a cross-validated ask-shrink for NCAAB 90%+ legs

One row per leg (last pre-game quote, tight, ask 0.90+). For each test date a single weight `w` is fit on earlier dates in `p = sigmoid(w · logit(ask))`, clipped to [0.01, 0.99]. The plan asks for season-grouped folds; one season of quotes exists, so folds are slate dates in order.

| Sport | Legs | Games | Test days | Hit | Mean ask | Mean mid | Brier: ask | mid | fitted w | 0.945 cap | Fitted w range |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | 4,564 | 510 | 15 | 94.2 | 95.1 | 93.9 | 0.053868 | 0.053747 | 0.053806 | 0.054296 | 0.899–0.942 |
| NBA | 3,477 | 91 | 12 | 92.6 | 93.4 | 92.5 | 0.067938 | 0.067851 | 0.067957 | 0.067906 | 0.908–0.962 |
| NHL | 358 | 60 | 9 | 92.7 | 92.5 | 91.5 | 0.067566 | 0.067700 | 0.068257 | 0.067537 | 0.849–0.956 |

Paired differences against the raw ask (×10⁻⁴, SE, days better):

| Sport | Fitted w vs ask | 0.945 cap vs ask | Mid vs ask | Fitted w vs mid |
|---|---|---|---|---|
| NCAAB | −0.62 (0.88), 7 of 15 | **+4.29 (1.54)**, 4 of 15 | −1.21 (0.97), 9 of 15 | +0.59 (0.60) |
| NBA | +0.19 (1.10), 5 of 12 | −0.32 (0.99), 6 of 12 | −0.87 (1.38), 6 of 12 | +1.06 (0.66) |
| NHL | +6.91 (5.38), 5 of 9 | −0.29 (1.18), 2 of 9 | +1.34 (2.48), 5 of 9 | +5.58 (3.08) |

Log loss tells the same story for NCAAB: ask 0.21220, mid 0.21145, fitted w 0.21167, cap 0.21758.

Reading:

- The pass rule is that the fitted shrink beats the raw ask on every held-out fold. It wins 7 of 15. **Fail.**
- The fitted weight lands the forecast on the mid (mean 93.9% for both). It is a noisy way of computing the mid.
- A flat 0.945 cap applied to a price-anchored probability is worse than doing nothing (z = 2.8). The note's "use ask or 0.94–0.95" is right in its first half only. Two sibling briefs report the same conclusion on a Dec 17–26 window, per their summaries (CLA-184 on this note, CLA-181 on the Dec 26 note); their numbers were not re-derived here.

---

## 6. What this means for each priority

| Priority | What this brief shows | Action |
|---|---|---|
| 90%+ leg calibration | The mid is calibrated at every lead under 12 hours; no fitted calibrator, pooled or by horizon, beats it | Keep the mid as the leg probability. No horizon term |
| Protected star floors (`*PROT` YES) | Not helped by either hypothesis. Unprotected twins run −0.9 pp vs mid at all leads; placed protected floors run −4.7 pp vs ask on six dates | No change from this brief. `*PROT` stays mandatory on every YES player prop |
| NO ceilings | On the mid across leads (+0.2 pp, SE 0.6 tracked; +0.2 pp vs ask placed). Placement timing makes no measurable difference (+0.2 pp, SE 1.4) | No change. If a safer rung is at its exposure cap, switch player; nothing here supports dropping to a tighter rung |
| Right-tail breakouts | Not addressed by this section of the note | Not tested |
| Independent tail-total and spread boosters | NCAAB lines are on the mid at every lead. Placed tail legs: −0.7 pp vs ask (SE 0.8), no measurable timing effect (−1.9 pp, SE 4.1). NBA, NHL, NFL, NCAAF and MLB lines have no bid history | No change |
| Dabble 16-leg accuracy | Dabble pays a fixed table, so the markup curve does not apply. No timestamped Dabble quote history exists to test a horizon effect | Not tested; slips stay at exactly 16 legs |
| Combo multiplier efficiency | Price is set by the posted multiple, not the leg count. Tickets of 31+ legs: $276.87 staked, $0 returned, 0.93 wins expected at mid-calibrated legs against 2.08 paid for | Use the CLA-177 posted-multiple curve as the quote check. Do not build a leg-count curve |
| Pre-bet and post-mortem auditing | Re-checking the floor at placement and logging placement lead are free and catch a small number of legs | Shadow fields in §7.4 |

---

## 7. Implementable output

Nothing below changes a live rule. It is a shadow log and the conditions under which any item would be put forward.

### 7.1 Feature definitions

| Field | Definition |
|---|---|
| `lead_min` | (scheduled start − quote time) in minutes, both in PT. Negative means in play |
| `hz_bucket` | `live` (< 0), `u60` (0–60), `h1_3`, `h3_6`, `h6_12`, `h12_24`, `h24p` |
| `mid` | (ask + bid) / 2 for the leg's own side. For a NO leg: ask = 1 − YES bid, bid = 1 − YES ask |
| `width`, `tight` | ask − bid; `tight` = `width <= 0.05` |
| `p_leg` | `mid` when `tight`, else null (no probability issued from a wide quote) |
| `quote_age_min` | placement time − time of the quote the leg was selected on |
| `mid_drift` | mid at placement − mid at selection |
| `recheck_fail` | at placement: `ask < floor_ask` or `width > 0.05` or `mid_drift <= -0.03` |
| `early_flag` | `lead_min >= 60` at placement |
| `A`, `u` | product of leg asks; `u = −ln A` (log posted multiple) |
| `P` | `(1.07 − sqrt(1.1449 − 0.28·c)) / 0.14` with `c` = all-in dollars per contract |
| `ln_markup` | `ln(P / A)` |
| `curve_markup` | `0.149·max(u − ln 20, 0) + 0.284·max(u − ln 300, 0) + 0.407·max(u − ln 3000, 0)` (CLA-079 / CLA-177; value at 1,000x = 0.925) |
| `resid` | `ln_markup − curve_markup` |
| `n_legs`, `legs_per_game` | leg count; leg count / distinct games |

### 7.2 Thresholds

| Item | Value | Source |
|---|---|---|
| Width screen | 5c | CLA-125, CLA-174; used for every table here |
| 90c+ floor for the re-check | ask 0.90 | §3.7 |
| Drift that triggers the re-check flag | mid down 3c or more | §3.6 |
| Early-placement flag | 60 minutes or more before start | §3.8 |
| Horizon correction to the mid | none | §3.3 |
| Leg-count term in the price check | none | §4.2 |
| Cap on a price-anchored NCAAB probability | none (use the mid) | §5 |

### 7.3 Prototype

`research/claude_architect/reports/CLA-187_scripts/cla187_horizon_shadow.py` holds fuller versions of the functions below (with imports, the NO-side quote helper, the JSONL writer and a post-mortem gap function). It was written but **not executed** (Python is refused in this runner); the golden values in its docstring come from the jq runs in this report and from hand checks of the formulas.

```python
BUCKETS = [(0, "live"), (60, "u60"), (180, "h1_3"), (360, "h3_6"),
           (720, "h6_12"), (1440, "h12_24")]

def hz_bucket(lead_min: float) -> str:
    if lead_min < 0:
        return "live"
    for hi, name in BUCKETS[1:]:
        if lead_min < hi:
            return name
    return "h24p"

def leg_row(leg, sel_quote, now_quote, start, now, floor_ask=0.90):
    mid0 = (sel_quote.ask + sel_quote.bid) / 2
    mid1 = (now_quote.ask + now_quote.bid) / 2
    width1 = now_quote.ask - now_quote.bid
    lead = (start - now).total_seconds() / 60
    return {
        "leg": leg, "lead_min": round(lead, 1), "hz_bucket": hz_bucket(lead),
        "ask": now_quote.ask, "bid": now_quote.bid, "mid": mid1,
        "width": width1, "tight": width1 <= 0.05 + 1e-9,
        "p_leg": mid1 if width1 <= 0.05 + 1e-9 else None,
        "quote_age_min": round((now - sel_quote.ts).total_seconds() / 60, 1),
        "mid_drift": round(mid1 - mid0, 4),
        "recheck_fail": (now_quote.ask < floor_ask or width1 > 0.05 + 1e-9
                         or mid1 - mid0 <= -0.03 + 1e-9),
        "early_flag": lead >= 60,
    }

def ticket_row(asks, stake_allin, contracts, n_games):
    A = math.prod(asks); u = -math.log(A)
    c = stake_allin / contracts
    P = (1.07 - math.sqrt(1.1449 - 0.28 * c)) / 0.14
    curve = (0.149 * max(u - math.log(20), 0) + 0.284 * max(u - math.log(300), 0)
             + 0.407 * max(u - math.log(3000), 0))
    return {"n_legs": len(asks), "legs_per_game": len(asks) / n_games,
            "posted_mult": 1 / A, "ln_markup": math.log(P / A),
            "curve_markup": curve, "resid": math.log(P / A) - curve}
```

The shadow writer must not block, veto or reorder anything. It reads the same quotes the placer already has and appends one line per leg and one per ticket.

### 7.4 Shadow output schema

One JSON line per leg at placement, to `research/claude_architect/shadow/cla187_legs_<date>.jsonl` (path is a proposal; the directory does not exist yet):

```json
{"ts_pt": "2026-12-28T16:02:11-08:00", "ticket_tag": "D28_PROT_250X", "leg": "KXNBAREB-26DEC28LALDEN-DENNJOKIC15-8:yes",
 "sport": "nba", "cls": "PROT_YES", "prot": true, "start_pt": "2026-12-28T18:00:00-08:00",
 "lead_min": 117.8, "hz_bucket": "h1_3", "ask": 0.93, "bid": 0.91, "mid": 0.92, "width": 0.02,
 "tight": true, "p_leg": 0.92, "quote_age_min": 41.0, "mid_drift": -0.01,
 "recheck_fail": false, "early_flag": true, "result": null, "graded_at": null}
```

One JSON line per ticket:

```json
{"ts_pt": "2026-12-28T16:02:11-08:00", "ticket_tag": "D28_PROT_250X", "stake_usd": 5.38,
 "contracts": 900, "n_legs": 28, "n_games": 9, "legs_per_game": 3.11, "posted_mult": 251.3,
 "price": 0.00559, "ln_markup": 0.34, "curve_markup": 0.377, "resid": -0.037,
 "n_recheck_fail": 0, "n_early": 19, "protected_picks": true, "all_yes_props_prot": true,
 "won": null}
```

`protected_picks` and `all_yes_props_prot` are asserted, not chosen: a `false` in either is an audit error under the standing rules. The example values are illustrations, not real quotes.

### 7.5 Promotion criteria

| Item | Status now | Promote when | Drop when |
|---|---|---|---|
| Horizon-specific calibration of 90%+ legs | **Rejected** | Re-open only if 30 or more new slate dates show the horizon fit beating both the pooled fit and the raw mid on paired Brier with date-clustered z of 2 or more | Already dropped |
| Leg-count markup curve | **Rejected** | Re-open only if, on 100 or more new tickets over 20 or more days, adding `ln(n_legs)` to the posted-multiple curve cuts mean abs error by 5% or more and wins on 70% of days | Already dropped |
| Fitted ask-shrink or flat cap for NCAAB | **Rejected** | No path; the mid does this job | Already dropped |
| S1: re-check the 90c floor at placement (`recheck_fail`) | Shadow | Over 20 or more new slate dates and 300 or more flagged legs outside NCAAB, flagged legs hit 3 pp or more under their selection-time mid with z of 2 or more. Today: 254 flagged NBA/NHL legs hit 89.4% against a selection mid of 89.5 (not met) | Flagged legs within 1 pp of their selection mid after 300 legs |
| S2: early-placement flag (`early_flag`) | Shadow | Over 20 or more new slate dates with 1,500 or more placed 90c+ legs in each arm, legs placed under 1h beat legs placed earlier by 1.0 pp or more against the mid at placement, z of 2 or more, same sign for NO ceilings and for `*PROT` floors. Today: +1.2 pp vs ask, SE 0.7, absent for NO ceilings (not met). At the current spread per day, 33 dates would bring the SE to about 0.45 | Difference under 0.5 pp after 20 dates |
| S3: in-play 90c+ legs | Existing restrictions stand | Not a candidate for loosening: −3.7 pp vs ask (SE 1.0) on 213 legs | n/a |
| Price check | Use CLA-177's curve (its own criteria R5/R6 apply) | Unchanged by this brief | n/a |

### 7.6 Audit lines

Pre-bet, per ticket: count of `recheck_fail` legs (list them), count of `early_flag` legs, oldest `quote_age_min`, `posted_mult`, `resid`, Protected Picks flag, `*PROT` check on every YES player prop, Dabble leg count equal to 16 where the slip is Dabble.

Post-mortem, per slate: hit rate against mid for `recheck_fail` and for `early_flag` legs beside the unflagged legs, by class (protected floors, NO ceilings, tail lines), with leg and date counts; stake and return in dollars by ticket-length bucket; `resid` by day.

---

## 8. Limitations

1. **One season, 21 slate dates.** Everything about legs is Dec 3–25, 2026. Fifteen test dates give standard errors near 0.2 ×10⁻⁴ on paired Brier, enough to rule out a useful horizon effect, not enough to rule out a tiny one.
2. **Three sports for quotes.** NFL, NCAAF and MLB have no pre-game bid and ask history on disk. The horizon result is for NBA props, NCAAB lines and NHL points.
3. **Same-day leads only.** Nothing here speaks to quotes days or weeks out.
4. **Protected tickers have no bids.** Protected floors are measured against the ask on placed legs only, on six dates.
5. **Placed-leg timing is observational.** We chose when to place each ticket, and ticket design changed over the month, so the +1.2 pp under-1h difference may be a ticket-mix effect.
6. **Tickets are observational too.** Leg count, posted multiple and legs per game were chosen together. The Nov 29 controlled ladder (CLA-079) was not re-used here.
7. **Start times are scheduled times.** A late start shifts a quote by a few minutes between the two shortest buckets at most.
8. **Leg-quote rows are not independent.** A leg appears in up to six lead buckets or checkpoints. Errors are clustered by slate date for that reason.
9. **As-of quotes assume the logger looked.** A carried-forward quote is the last change the tracker wrote. The tracker's heartbeat file (`runs.jsonl`) was not read here; CLA-185 used it and reports no effect of last-look gaps, per its summary. A logger outage would leave a stale quote in an as-of row.
10. **The papers were not re-read**, and the 0.925 golden value for the curve is carried from CLA-177 rather than recomputed.

---

## 9. Files

All under `research/claude_architect/reports/CLA-187_scripts/`:

| File | Rows | Content |
|---|---|---|
| `hz_raw.jsonl` | 105,522 | One quote per leg per fine lead bucket, before joining outcomes. Intermediate; deleted after the build to save disk (README program P1 rebuilds it in about two minutes) |
| `hz.jsonl` | 100,740 | The same with settled outcome `y` |
| `hz1.jsonl` | 100,736 | One row per leg per lead bucket `hk` (0 = under 1h … 5 = 24h+) |
| `wf.jsonl` | 69,583 | Walk-forward test rows (changed-quote view) with `p2` pooled, `p3` horizon slope, `p4` horizon offset and the coefficients used |
| `asof.jsonl` | 134,472 | As-of view: the quote in force at 10 min, 1h, 3h, 6h, 12h, 24h before start (`hk` 0–5), with quote `age` in seconds |
| `wf_asof.jsonl` | 94,020 | Walk-forward test rows for the as-of view, same fields as `wf.jsonl` |
| `tk.jsonl` | 339 | One row per ticket: legs, games, `A`, `P`, `yv` = ln(P/A), `u` |
| `mk_wf.jsonl` | 283 | Walk-forward pricing errors `e0`–`e7` per test ticket |
| `plc_hz.jsonl` | 7,363 | Placed ticket legs with hours from placement to start |
| `README.md` | | Build programs and golden values |
| `cla187_horizon_shadow.py` | | Prototype, not executed |
