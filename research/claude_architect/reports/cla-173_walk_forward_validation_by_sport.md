# CLA-173 — Walk-forward validation: "By sport"

Worker 3, 2026-12-27 (run 12:56–1:27 AM PT). Research and spec only. Nothing here was wired, placed, committed or pushed. No SQLite file was opened. No RFQ was created.

## 0. Read this first

**Verdict: reject sport as a calibration or selection feature. Keep it as an inventory and audit dimension. Shadow one lead (NHL player-prop NO ceilings). Flag the existing by-sport gate cells for a shadow A/B.**

"By sport" is the heading of the booster-count table in `research/discovery/all_sport_booster_universe.md` §2: how many 80–98¢ sides each sport offered on Dec 26. A count table cannot be backtested as such, so this brief tests the question behind it: **does knowing a leg's sport tell us anything about its true hit probability that its Kalshi price does not already say?** Three forms of that question were run chronologically:

| Form | What "by sport" means | Result |
|---|---|---|
| A. Calibrator | Refit the price with a sport-specific shift (or sport-specific slope) fitted on earlier dates | No gain over one pooled shift, and no gain over the raw mid |
| B. Selector | Rank or pick the 90%+ set using the sport-adjusted probability | Top-16 hit rate unchanged |
| C. Gate | Veto a leg when its sport × side × ask-band cell has under-performed. This is what `preplacement_gate.py` does today (CoS-085C cells) | Vetoed legs hit as often as passed legs, or more often, in every aggregate (one sub-cell excepted: college basketball YES) |

**What was run.**

| Block | Legs | Dates | Baseline probability |
|---|---|---|---|
| Tracked Kalshi candidates (NBA props, NHL points, NCAAB lines), ask 80–98¢, quote width ≤ 5¢ | 17,064 (12,678 in test folds) | Dec 3–25, 20 slates | last pre-game ask and mid |
| Placed Kalshi legs, ask 80–98¢ (NBA, NHL, NFL, NCAAB, NCAAF) | 6,178 (5,955 in test folds) | Oct 21–Dec 25, 43 slates | ask at placement |
| Dec 26 holdout: tracker legs graded by model_continuous round 549 | 829 (NBA 650 in 8 games, NHL 179 in 11 games) | Dec 26 only | last pre-game ask and mid; all parameters frozen on Dec 25 |
| Production gate table, frozen Dec 25 2:21 PM PT, applied to Dec 26 | 613 legs at ask 85–99¢, width ≤ 4¢ | Dec 26 | the table's own cells |
| Tail-total and alt-spread proxies from the CLA-084/085/086 as-of tables | NHL 1,740 games, NBA 147, NCAAB 1,630, NFL 2,989, MLB 8,665 | 2016–2026 by sport | strictly prior frequency table |
| Dabble graded unique legs (CLA-111) | 962 (693 in test folds) | Oct 21–Dec 25 | engine probability |
| Placed-ticket post-mortem ledger | 8,392 ticket-leg rows, 224 tickets | Dec 1–25 | ask |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| MLB on real Kalshi prices | No priced, settled MLB leg exists on disk (off-season). MLB appears only in the as-of tail tables |
| NCAAF tail-total table | No NCAAF walk-forward leg file exists in `CLA-086_scripts`. NCAAF has 45 placed legs in the band, on 3 dates |
| NFL and NCAAF in the tracked panel | The forward tracker logs NBA props, NHL points and NCAAB lines only |
| NHL totals, NBA totals, spreads and team totals on real quotes at scale | Not in the tracker. Placed legs give 118 NHL and 459 NBA game-line legs in test folds |
| The Dec 26 snapshot itself, side by side | The GB-145 pull kept counts per series, not tickers. The Dec 26 holdout uses the tracker's last pre-game quotes for the same slate, which cover NBA props and NHL points only |
| Python or DuckDB | Both are refused in this runner. Every number comes from inline `jq`. The Python file in §10 was written and never executed |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from another report or file. "Gap" always means hit rate minus stated probability, in percentage points (pp); negative means the legs hit less often than the price said. "Mid" is (ask + bid) / 2. Standard errors are clustered by slate date unless a line says "by game".

## 1. Bottom line

1. **The reference table reproduces exactly.** Summing `gb145_rfq_experiments/series_table.json` by sport gives every count in the "By sport" table (NBA 1,127 / 892 / 634 / 324, NHL 429 / 354 / 267 / 162, NFL 253 / 199 / 144 / 76, NCAAF 65 / 49 / 31 / 17) [M]. It is a correct inventory.
2. **Price already carries the sport.** Tracked legs sit within 0.2 pp of the mid in NBA (−0.17, SE 0.55) and NCAAB (−0.07, SE 0.39). NHL is +2.11 (SE 1.08). A test for real differences between sports does not reject "no difference": Q = 3.89 on 2 degrees of freedom (p = 0.14) on tracked legs, Q = 7.48 on 4 (p = 0.11) on placed legs [M].
3. **A sport-specific shift does not beat a pooled shift.** Paired Brier difference, sport minus pooled, negative is better: tracked 0.00000 (SE 0.00004) on 12,678 test legs; placed +0.00007 (SE 0.00007) on 5,955; Dec 26 holdout −0.00006 (SE 0.00035) on 829. A sport-specific slope (Platt) gives −0.00002 (SE 0.00006). Nothing beats the unadjusted mid (+0.00002, SE 0.00003) [M].
4. **90%+ legs do not get safer.** Top 16 per slate (at most two legs a game) hit 92.19% ranked by mid and 92.19% ranked by mid plus the sport shift on NBA + NHL (8 slates, 128 legs); 95.83% both ways with NCAAB included (12 slates, 192 legs). One leg of 128 changed [M].
5. **The by-sport gate cells do not separate good legs from bad.** Rebuilt walk-forward on tracked NBA + NHL legs at the 90% tier: passed legs hit 92.48% (2,313 legs); legs blocked for cell performance hit 94.95% (198 legs, 9 dates), which is 3.3 pp above their own mid. On Dec 26 the real, frozen production table passed 308 legs that hit 93.51% and blocked 85 that hit 97.65% [M].
6. **A sport-blind mid rule does better at equal volume.** Taking the same number of legs by highest mid, with no cell veto: 93.43% against the gate's 92.48% on tracked NBA + NHL (2,313 legs each); 94.16% against 93.51% on Dec 26 (308 legs each) [M].
7. **Protected floors: sport does not explain the shortfall.** Placed NBA `*PROT` YES legs hit 84.55% against an 88.99% ask (492 legs, 6 dates). Standard YES props on the same six dates ran −5.69 pp (132 legs); on other December dates −0.53 pp (511 legs). It is a YES-floor, bad-date effect and no sport shift fitted on earlier legs moved it (Brier 0.13649 raw, 0.13640 with the sport shift). NFL `*PROT` YES is 39 legs on 3 dates (71.8% against 87.0%) [M].
8. **NO ceilings: one lead, NHL.** NHL player-prop NO legs beat their price in three samples that do not overlap: +2.11 pp against the mid (SE 1.08; tracked, Dec 3–21), +2.35 against the ask (SE 2.09; placed, Oct 29–Dec 2), +2.71 against the mid (SE 2.68; Dec 26). Combined +2.2 pp, z = 2.5 [C]. NHL was picked after looking at five sports, the ask band carrying the effect moved between samples, and the shrunken estimate is +0.5 pp. Shadow, not promote.
9. **Tail-total boosters: the per-sport frequency tables are already calibrated.** Legs the strictly prior table rates 90%+ land within about 1 pp of it in every sport tested (NFL +0.1 to +0.9, MLB −0.5 to +0.6, NCAAB −0.6 to +0.2, NBA −0.1 to +1.9 on 147 games). NHL NO Over 10.5 runs 1.1 and 1.8 pp under its table in two successive seasons [M].
10. **Sport averages hide class differences inside a sport.** Placed NHL prop NO legs ran +0.9 to +2.4 pp; placed NHL total and spread NO legs hit 80.4% (74 of 92) against an ask near 87% [M]. Class is the more useful audit key.
11. **Dabble: a per-league shift makes the engine worse** (+0.0012 Brier against a pooled shift, SE 0.0005, 693 test legs) [M].
12. **Nothing in this report supports a stake change.** All proposed outputs are zero-dollar shadow rows.

## 2. The reference table, audited

### 2.1 Reproduction [M]

`jq` over `series_table.json`, grouped by its `sport` field:

| Sport | D26 80%+ | 85%+ | 90%+ | 95%+ | `*PROT` YES 80%+ (90%+) | YES / NO sides at 80%+ | All dates 80%+ / 90%+ | Matches the table |
|---|---:|---:|---:|---:|---|---|---|---|
| NBA | 1,127 | 892 | 634 | 324 | 76 (31) | 315 / 812 | 1,208 / 683 | yes |
| NHL | 429 | 354 | 267 | 162 | 0 | 33 / 396 | 494 / 282 | yes |
| NFL | 253 | 199 | 144 | 76 | 21 (6) | 57 / 196 | 2,190 / 1,222 | yes |
| NCAAF | 65 | 49 | 31 | 17 | 0 | 7 / 58 | 153 / 83 | yes |
| NCAAB/WCBB | 0 | 0 | 0 | 0 | 0 | — | 58 / 39 | yes |
| MLB | none listed (off-season) | | | | | | | — |

Between 72% (NBA) and 92% (NHL) of the booster sides are NO sides.

One caveat on what the counts mean [V]: the sibling brief CLA-174 found that at the 5:00 PM PT pull 11 of the 19 open core-sport games were already in play and 4 were starting. The Dec 26 columns are therefore mostly in-play supply, where a side reaches 95¢ because of the score, and they overstate what a pre-game builder could have used. The "all open dates" column (later slates) is the cleaner pre-game inventory.

### 2.2 The same counts by leg class [M]

| Sport | Class | 80%+ | 85%+ | 90%+ | 95%+ | YES / NO |
|---|---|---:|---:|---:|---:|---|
| NBA | Player props, standard series | 477 | 372 | 266 | 155 | 111 / 366 |
| NBA | `*PROT` series | 235 | 185 | 126 | 66 | 76 / 159 |
| NBA | Game lines (totals, spreads, team totals, halves, quarters) | 415 | 335 | 242 | 103 | 128 / 287 |
| NHL | Player props (goals, points, assists) | 300 | 248 | 200 | 123 | 0 / 300 |
| NHL | Game lines (incl. 18 first-goal NO sides) | 129 | 106 | 67 | 39 | 33 / 96 |
| NFL | Player props, standard series | 149 | 115 | 88 | 54 | 23 / 126 |
| NFL | `*PROT` series | 38 | 28 | 14 | 2 | 21 / 17 |
| NFL | Game lines | 66 | 56 | 42 | 20 | 13 / 53 |
| NCAAF | Game lines | 65 | 49 | 31 | 17 | 7 / 58 |

### 2.3 How much evidence stands behind each row [M]

| Sport | Class | Priced, settled real legs in the 80–98¢ band (placed counts are test folds) | Verdict on evidence |
|---|---|---|---|
| NBA | Standard props | 8,018 tracked; 2,899 placed | Strong. Calibrated to the mid |
| NBA | `*PROT` YES | 492 placed, 6 dates | Thin. 4.4 pp under the ask |
| NBA | Game lines | 459 placed in test folds, 18 dates | Thin. +0.8 pp (SE 2.3) |
| NHL | Props NO | 1,275 tracked; 876 placed | Moderate. Above the price in three samples |
| NHL | Game lines | 118 placed in test folds | Thin. −2.1 pp (SE 4.5) |
| NFL | Props and `*PROT` | 549 placed, 16 dates; none tracked | Thin. −2.3 pp (SE 1.3) |
| NFL | Game lines | 28 placed | None usable |
| NCAAF | Game lines | 45 placed, 3 dates | None usable |
| MLB | all | 0 | None |

Standard NBA props (266 of the 634 NBA sides at 90%+ on Dec 26) are the only large row with strong real-price evidence, and the tracker covers points, rebounds, assists and threes only. The NFL, NCAAF and game-line rows of the table rest on almost none.

## 3. Data and method

**Booster definition.** As in the reference: one market side with ask 0.80–0.98 and a bid-ask width of 5¢ or less. Displayed size is not in any panel, so the 5-contract rule is not applied. Gate-tier tests use the gate's own 4¢ cap and its bands (0.85–0.90, 0.90–0.95, 0.95–0.99).

**Panels.**

- *Tracked*: `CLA-116_scripts/panel_trk.jsonl`, 25,712 graded tracker legs, last quote before the first recorded start. 17,064 fall in the band; every one is 5¢ wide or less (the upstream build keeps narrow quotes; the wider tracker extract `CLA-097_scripts/ft_micro.jsonl` has 1,250 more band legs over 5¢, not all graded).
- *Placed*: `CLA-103_scripts/panel_plc.jsonl`, 7,676 priced placed legs in the five sports; 6,178 in the band. No bid is recorded, so placed legs are scored against the ask.
- *Dec 26*: `research/model_continuous/round_549/legs_dec26.csv`, 1,265 settled tracker legs from 19 games, extracted and graded by that round. 839 are in the band; 829 are 5¢ wide or less (the 10 wider ones hit 80% against a 94% ask). 495 of the 829 were last quoted inside the final hour before the start; 36 more than six hours before.

**Walk-forward.** Dates in order. Test folds start at the sixth date (the eighth for gate cells, which need seven dates of history). Every fit uses only legs from strictly earlier slate dates.

**Calibrators compared** (x is the ask or the mid, clipped to 0.005–0.995):

| Key | Definition |
|---|---|
| `raw` | x unchanged |
| `pool` | σ(logit x + δ), one δ fitted on all earlier band legs by eight Newton steps |
| `sport` | σ(logit x + δ_s), δ_s fitted on the sport's own earlier legs; falls back to `pool` below 300 legs or 4 dates |
| `sport_shrunk` | δ = δ_pool + n_s / (n_s + 2,000) × (δ_s − δ_pool) |
| `sport×band` | CLA-103's cell shift: sport and ask band, shrunk to the sport with 400 pseudo-legs |
| `platt_pool`, `platt_sport` | σ(a + b · logit mid), pooled or per sport |

**Scores.** Hit rate, mean probability, gap with a date-clustered SE, Brier score, log loss, and band ECE (the sum over the four ask bands of the absolute calibration error, divided by the leg count). Paired Brier differences use the same clusters.

**Clustering matters by sport** [M]. Variance of the hit count relative to independent legs, tracked panel against the mid:

| Sport | Legs per game (80–98¢) | Inflation, game clusters | Inflation, date clusters | At 90–98¢: game / date |
|---|---:|---:|---:|---|
| NBA | 77.1 | 1.32 | 2.22 | 1.24 / 0.84 |
| NCAAB | 11.4 | 2.16 | 1.20 | 1.71 / 0.92 |
| NHL | 13.3 | 1.63 | 1.88 | 1.22 / 0.88 |

At 90%+ there is no slate-wide shock in any of the three sports (date factor below 1). Leg counts overstate independent evidence by 20–70% at 90¢ and above (up to 2.2 times across the whole band), which is why every interval here is clustered. This factor describes the variance of a total, not the correlation of two legs on one ticket (see CLA-087 and CLA-104 for that).

## 4. Realized hit rate by sport

### 4.1 The reference table's layout, filled with outcomes [M]

Cumulative thresholds, as in the source table. "Per slate" is legs divided by slate dates.

**Tracked candidates, Dec 3–25 (against the mid):**

| Sport | Threshold | Legs | Per slate | Hit | Mean ask | Mean mid | Gap to mid |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | 80%+ | 8,018 | 472 | 87.52% | 88.56% | 87.69% | −0.17 |
| NBA | 85%+ | 5,974 | 351 | 90.06% | 90.78% | 89.89% | +0.17 |
| NBA | 90%+ | 3,552 | 209 | 92.43% | 93.30% | 92.38% | +0.05 |
| NBA | 95%+ | 1,140 | 67 | 94.65% | 96.29% | 95.26% | −0.61 |
| NHL | 80%+ | 1,280 | 91 | 89.22% | 87.96% | 87.11% | +2.11 |
| NHL | 85%+ | 951 | 68 | 89.70% | 89.94% | 89.08% | +0.61 |
| NHL | 90%+ | 515 | 37 | 92.04% | 92.38% | 91.48% | +0.56 |
| NHL | 95%+ | 72 | 6 | 93.06% | 95.60% | 94.37% | −1.31 |
| NCAAB | 80%+ | 7,766 | 409 | 89.40% | 90.61% | 89.47% | −0.07 |
| NCAAB | 85%+ | 6,525 | 343 | 91.02% | 92.23% | 91.06% | −0.04 |
| NCAAB | 90%+ | 4,702 | 247 | 93.13% | 94.21% | 93.01% | +0.12 |
| NCAAB | 95%+ | 2,145 | 113 | 95.52% | 96.66% | 95.47% | +0.06 |

NCAAB is shown as calibration evidence only. It stays excluded from Kalshi parlays.

**Dec 26 holdout (against the mid; SE by game):**

| Sport | Threshold | Legs | Hits | Hit | Mean ask | Mean mid | Gap to mid |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA (8 games) | 80%+ | 650 | 573 | 88.15% | 88.68% | 87.76% | +0.40 (SE 1.08) |
| NBA | 85%+ | 482 | 433 | 89.83% | 90.98% | 90.04% | −0.21 |
| NBA | 90%+ | 304 | 284 | 93.42% | 93.31% | 92.35% | +1.07 (SE 1.50) |
| NBA | 95%+ | 90 | 86 | 95.56% | 96.43% | 95.32% | +0.23 |
| NHL (11 games) | 80%+ | 179 | 163 | 91.06% | 89.24% | 88.35% | +2.71 (SE 2.68) |
| NHL | 85%+ | 142 | 132 | 92.96% | 91.13% | 90.24% | +2.71 |
| NHL | 90%+ | 98 | 95 | 96.94% | 92.98% | 92.05% | +4.89 (SE 1.62) |
| NHL | 95%+ | 29 | 29 | 100.00% | 95.69% | 94.67% | +5.33 |

The table's Dec 26 counts were 634 NBA and 267 NHL sides at 90%+. The graded slice covers 304 and 98 legs from a different quote time, limited to NBA props and NHL points.

**Placed legs, Oct 21–Dec 25 (against the ask):**

| Sport | Threshold | Legs | Dates | Hit | Mean ask | Gap to ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | 80%+ | 4,031 | 34 | 88.84% | 89.14% | −0.31 (SE 0.57) |
| NBA | 90%+ | 2,017 | 34 | 92.27% | 92.88% | −0.61 |
| NBA | 95%+ | 388 | 24 | 96.65% | 96.26% | +0.39 |
| NHL | 80%+ | 1,031 | 22 | 89.14% | 88.16% | +0.97 (SE 1.14) |
| NHL | 90%+ | 399 | 17 | 93.23% | 92.60% | +0.63 |
| NHL | 95%+ | 70 | 9 | 94.29% | 95.60% | −1.31 |
| NFL | 80%+ | 549 | 16 | 85.97% | 88.27% | −2.30 (SE 1.30) |
| NFL | 90%+ | 226 | 10 | 93.36% | 93.80% | −0.44 |
| NFL | 95%+ | 94 | 7 | 96.81% | 96.16% | +0.64 |
| NCAAB | 80%+ | 522 | 15 | 86.97% | 89.38% | −2.40 (SE 0.98) |
| NCAAB | 90%+ | 275 | 12 | 90.91% | 92.51% | −1.60 |
| NCAAF | 80%+ | 45 | 3 | 86.67% | 90.78% | −4.11 (SE 5.63) |
| NCAAF | 90%+ | 30 | 3 | 83.33% | 91.67% | −8.33 |
| MLB | any | 0 | | | | |

### 4.2 Bucket table by sport and ask band, tracked [M]

| Sport | Band | Legs | Dates | Hit | Ask | Gap to ask (SE) | Mid | Gap to mid (SE) |
|---|---|---:|---:|---:|---:|---|---:|---|
| NBA | 80–85 | 2,044 | 17 | 80.09% | 82.10% | −2.01 (1.31) | 81.25% | −1.16 (1.32) |
| NBA | 85–90 | 2,422 | 17 | 86.58% | 87.08% | −0.50 (0.66) | 86.24% | +0.34 (0.67) |
| NBA | 90–95 | 2,412 | 17 | 91.38% | 91.88% | −0.51 (0.52) | 91.02% | +0.36 (0.50) |
| NBA | 95–98 | 1,140 | 17 | 94.65% | 96.29% | −1.64 (0.66) | 95.26% | −0.61 (0.66) |
| NHL | 80–85 | 329 | 14 | 87.84% | 82.23% | +5.61 (2.07) | 81.40% | +6.44 (2.09) |
| NHL | 85–90 | 436 | 14 | 86.93% | 87.06% | −0.13 (2.36) | 86.25% | +0.67 (2.38) |
| NHL | 90–95 | 443 | 14 | 91.87% | 91.86% | +0.02 (1.25) | 91.01% | +0.86 (1.28) |
| NHL | 95–98 | 72 | 13 | 93.06% | 95.60% | −2.54 (2.39) | 94.37% | −1.31 (2.37) |
| NCAAB | 80–85 | 1,241 | 19 | 80.90% | 82.10% | −1.20 (0.88) | 81.11% | −0.20 (0.89) |
| NCAAB | 85–90 | 1,823 | 19 | 85.57% | 87.11% | −1.54 (0.73) | 86.03% | −0.46 (0.71) |
| NCAAB | 90–95 | 2,557 | 19 | 91.12% | 92.16% | −1.04 (0.58) | 90.96% | +0.16 (0.57) |
| NCAAB | 95–98 | 2,145 | 19 | 95.52% | 96.66% | −1.13 (0.41) | 95.47% | +0.06 (0.41) |
| All | 80–98 | 17,064 | 20 | 88.50% | 89.45% | −0.95 (0.26) | 88.46% | +0.05 (0.25) |

In every sport the ask overstates the hit rate by about half the quote width and the mid does not. That is a sport-blind fact and it is the whole correction.

### 4.3 Are the sports really different? [C]

Inverse-variance test on the sport-level gaps of §4.1 (DerSimonian–Laird):

| Panel | Sports | Common gap | Q (df) | p | Between-sport SD | Shrunken gap per sport |
|---|---:|---:|---|---:|---:|---|
| Tracked, against mid | 3 | +0.07 (SE 0.31) | 3.89 (2) | 0.14 | 0.58 pp | NBA −0.05, NCAAB −0.03, NHL +0.53 |
| Placed, against ask | 5 | −0.76 (SE 0.43) | 7.48 (4) | 0.11 | 1.01 pp | NBA −0.42, NCAAB −1.60, NFL −1.34, NCAAF −0.87, NHL 0.00 |

Neither test rejects "one common gap". The best estimate of the spread of true sport gaps is 0.6–1.0 pp, which is smaller than every sport's own standard error except NBA's and tracked NCAAB's.

### 4.4 Do sport gaps hold still? [M]

| Panel | Sport | Period 1 | Period 2 | Period 3 |
|---|---|---|---|---|
| Tracked, mid | NBA | Dec 3–8: +0.49 (1.27), 1,721 legs | Dec 10–16: −0.75 (1.06), 3,202 | Dec 17–25: +0.06 (0.75), 3,095 |
| Tracked, mid | NCAAB | Dec 3–9: +0.38 (0.67), 3,345 | Dec 10–16: 0.00 (0.22), 2,324 | Dec 17–23: −0.86 (1.10), 2,097 |
| Tracked, mid | NHL | Dec 3–9: +0.35 (1.35), 680 | Dec 10–16: +3.19 (0.32), 439 | Dec 17–21: +6.56 (3.74), 161 |
| Placed, ask | NBA | to Nov 15: +1.48 (0.88), 784 | Nov 20–Dec 2: +0.19 (1.02), 589 | Dec 3–25: −0.95 (0.68), 2,658 |
| Placed, ask | NFL | to Nov 15: −3.52 (1.08), 139 | Nov 22–29: −0.41 (2.31), 221 | Dec 17–25: −3.61 (2.27), 189 |
| Placed, ask | NHL | to Nov 15: −0.73 (5.25), 98 | Nov 21–Dec 2: +1.98 (2.43), 342 | Dec 3–22: +0.67 (1.08), 591 |

Placed NBA went from +1.5 to −1.0 over the season. A sport shift fitted in November was pointing the wrong way in December; that is why it lost in §5.2.

**Persistence** [M]. Across 35 sport-date cells of the tracked walk-forward, the correlation between a sport's trailing shift (relative to the pooled shift) and its next-slate gap to the mid is +0.05, and the trailing sign matched the next gap on 18 of 35 cells (47% of legs). On placed legs: 25 of 47 cells, 39% of legs.

**Same-slate contrasts** [M]. On the 12 slates with 20+ band legs in both sports, NHL minus NBA gap to the mid averaged +1.88 pp (SE 1.20) and was positive on 6 of 12. NBA minus NCAAB: −0.08 (SE 0.88) on 16 slates.

## 5. Form A: does a sport-specific calibrator help?

### 5.1 Tracked candidates, 12,678 test legs, 15 test slates (Dec 8–25) [M]

| Sport | Predictor | Mean p | Gap (SE) | Brier | Log loss | Band ECE |
|---|---|---:|---|---:|---:|---:|
| All (hit 88.48%) | ask | 89.46% | −0.98 (0.24) | 0.09921 | 0.34351 | 0.98 |
| | mid | 88.49% | −0.01 (0.23) | **0.09908** | **0.34260** | **0.21** |
| | ask + pooled shift | 88.60% | −0.13 (0.26) | 0.09912 | 0.34304 | 0.26 |
| | ask + sport shift | 88.53% | −0.05 (0.28) | 0.09912 | 0.34303 | 0.31 |
| | ask + shrunken sport shift | 88.52% | −0.04 (0.27) | 0.09913 | 0.34305 | 0.33 |
| | ask + sport × band shift | 88.59% | −0.11 (0.27) | 0.09914 | 0.34304 | 0.26 |
| | mid + pooled shift | 88.66% | −0.18 (0.25) | 0.09909 | 0.34266 | 0.29 |
| | mid + sport shift | 88.53% | −0.06 (0.28) | 0.09909 | 0.34268 | 0.23 |
| | production `cal_p` | 88.17% | +0.30 (0.26) | 0.10134 | 0.35485 | 0.82 |
| NBA (6,504; hit 87.36%) | ask / mid | 88.58 / 87.69 | −1.22 / −0.33 | 0.10761 / 0.10747 | | 1.22 / 0.48 |
| | ask + pooled / + sport | 87.64 / 87.65 | −0.28 / −0.29 | 0.10748 / 0.10753 | | 0.42 / 0.41 |
| NHL (772; hit 89.90%) | ask / mid | 87.84 / 86.97 | +2.05 / +2.92 | 0.09109 / 0.09141 | | 2.35 / 3.10 |
| | ask + pooled / + sport | 86.94 / 87.98 | +2.95 / +1.92 | 0.09169 / 0.09097 | | 3.22 / 2.23 |
| NCAAB (5,402; hit 89.61%) | ask / mid | 90.75 / 89.66 | −1.13 / −0.04 | 0.09025 / 0.09007 | | 1.13 / 0.24 |
| | ask + pooled / + sport | 90.00 / 89.65 | −0.38 / −0.04 | 0.09013 / 0.09016 | | 0.42 / 0.27 |
| NBA + NHL (7,276; hit 87.63%) | ask / mid | 88.50 / 87.61 | −0.87 / +0.02 | 0.10586 / 0.10576 | | 0.87 / 0.40 |
| | ask + pooled / + sport | 87.57 / 87.69 | +0.06 / −0.06 | 0.10580 / 0.10578 | | 0.46 / 0.35 |

Paired Brier differences, date-clustered (negative favours the first-named):

| Contrast | NBA | NHL | NCAAB | All | NBA + NHL |
|---|---|---|---|---|---|
| sport shift − pooled shift, 80–98¢ | +0.00006 (0.00003) | −0.00072 (0.00048) | +0.00003 (0.00006) | 0.00000 (0.00004) | −0.00002 (0.00006) |
| sport shift − pooled shift, 90–98¢ only (6,532 legs) | +0.00003 (0.00001) | −0.00021 (0.00024) | −0.00001 (0.00003) | 0.00000 (0.00002) | 0.00000 (0.00002) |
| mid + sport shift − raw mid | +0.00007 (0.00004) | −0.00062 (0.00042) | +0.00004 (0.00001) | +0.00002 (0.00003) | 0.00000 (0.00006) |
| Platt by sport − Platt pooled (on the mid) | +0.00001 (0.00008) | −0.00056 (0.00066) | +0.00002 (0.00003) | −0.00002 (0.00006) | −0.00005 (0.00011) |
| raw mid − raw ask | −0.00014 (0.00011) | +0.00031 (0.00024) | −0.00018 (0.00013) | −0.00013 (0.00006) | −0.00009 (0.00010) |

The only reliable improvement in the table is the last row: moving from the ask to the mid. The sport shift makes NBA and NCAAB slightly worse (z about 2 and 0.5) and NHL slightly better (z = −1.5 on 772 legs). The last NHL Platt fit had slope 0.46, a sign it was fitting one band (§7.2), not a stable curve.

Fitted shifts over time (logit units on the ask): pooled −0.07 to −0.11 throughout; NBA −0.03 → −0.14 → −0.11; NCAAB −0.10 to −0.16; NHL +0.01 → −0.04 → +0.05 → +0.15. Frozen after Dec 25: pooled −0.0997, NBA −0.1023, NCAAB −0.1393, NHL +0.1269 (on the mid: +0.0046, −0.0161, −0.0076, +0.2058).

### 5.2 Placed legs, 5,955 test legs, 38 test slates [M]

| Sport | Legs (dates) | Hit | Ask: gap, Brier | Pooled shift: gap, Brier | Sport shift: gap, Brier | Sport − pooled (SE) |
|---|---|---:|---|---|---|---|
| NBA | 3,850 (29) | 88.81% | −0.39, 0.09706 | −0.59, 0.09704 | −1.12, 0.09721 | +0.00017 (0.00008) |
| NHL | 995 (21) | 89.25% | +1.14, 0.09442 | +0.86, 0.09443 | +0.20, 0.09445 | +0.00002 (0.00014) |
| NFL | 543 (15) | 85.82% | −2.46, 0.11709 | −2.76, 0.11736 | −2.07, 0.11697 | −0.00039 (0.00037) |
| NCAAB | 522 (15) | 86.97% | −2.40, 0.11066 | −2.72, 0.11087 | −1.91, 0.11087 | 0.00000 (0.00045) |
| NCAAF | 45 (3) | 86.67% | −4.11, 0.11860 | −4.47, 0.11939 | never 300 legs: pooled | — |
| All | 5,955 (38) | 88.43% | −0.53, **0.09980** | −0.76, 0.09984 | −1.08, 0.09991 | +0.00007 (0.00007) |
| All, ask 90–98¢ | 2,849 (35) | 92.17% | −0.68, 0.07177 | −0.85, 0.07178 | −1.08, 0.07178 | 0.00000 (0.00004) |

On placed legs both shifts are worse than the raw ask, and the sport shift is the worst of the three. CLA-103 saw the same thing for placed-leg calibrators in general.

### 5.3 Dec 26 holdout, every parameter frozen on Dec 25 [M]

| Set | Legs (games) | Hit | Ask: gap, Brier | Mid: gap, Brier | Ask + pooled: Brier | Ask + sport: Brier | Sport − pooled (SE by game) |
|---|---|---:|---|---|---:|---:|---|
| NBA | 650 (8) | 88.15% | −0.52, 0.10248 | +0.40, 0.10264 | 0.10254 | 0.10254 | 0.00000 (0.00001) |
| NHL | 179 (11) | 91.06% | +1.82, 0.07693 | +2.71, 0.07738 | 0.07720 | 0.07690 | −0.00030 (0.00165) |
| Both | 829 (19) | 88.78% | −0.02, 0.09697 | +0.89, 0.09719 | 0.09707 | 0.09701 | −0.00006 (0.00035) |
| Both, ask 90–98¢ | 402 (19) | 94.28% | +1.05, 0.05396 | +2.00, 0.05432 | 0.05419 | 0.05393 | −0.00025 (0.00018) |

One slate, 19 games. The sign favours the NHL shift again and the size is inside the noise.

### 5.4 Verdict on form A

Reject. No sport-specific level or slope improves calibration in a walk-forward test on 12,678 tracked legs, 5,955 placed legs or the Dec 26 holdout. Use the mid, unshifted.

## 6. Forms B and C: does sport improve which 90%+ legs we take?

### 6.1 Top 16 per slate [M]

Test legs with mid ≥ 0.90, at most two legs per game, best 16 by each key, slates with 16 available.

| Universe | Rank key | Slates | Legs | Hit | Perfect 16s | 15+ of 16 | NHL legs chosen |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA + NHL | ask | 8 | 128 | 92.97% | 2 | 5 | 25 |
| NBA + NHL | mid | 8 | 128 | 92.19% | 2 | 5 | 22 |
| NBA + NHL | mid + sport shift | 8 | 128 | 92.19% | 2 | 5 | 23 |
| NBA + NHL + NCAAB | ask | 12 | 192 | 93.75% | 5 | 7 | 0 |
| NBA + NHL + NCAAB | mid | 12 | 192 | 95.83% | 6 | 10 | 0 |
| NBA + NHL + NCAAB | mid + sport shift | 12 | 192 | 95.83% | 6 | 10 | 0 |

The sport shift changes one leg in 128 and no outcome.

### 6.2 The by-sport gate that already exists

`research/live_snipe/preplacement_gate.py` (4,060 lines, no uncommitted change at 1:09 AM PT) judges every 85%+ and 90%+ leg on cells keyed by sport: `sport|STD or PROT|side|ask band` from placed legs (lines 1353–1373), `sport|series|side|band` as an override (1375–1380) and `sport|side|band` from the tracker (1382–1391). `_eval_cos085c_cell` (1087–1133) fails a cell on fewer than 30 contracts or 7 dates, hit rate under the tier, Wilson or cluster lower bound more than 5 points under the tier, or a calibration error against `p_cal` below −0.025. The table is `research/model_researcher/cos085c_downside_cal_gate_2026-12-25/empirical_oos_gate_table.json`, generated Dec 25 at 2:21 PM PT.

This is "by sport" in production, so it was tested twice.

**Test 1: the frozen production table on the next slate, Dec 26** [M]. Tracker legs, standard series, width ≤ 4¢, the table's own flags and thresholds, including the series override and the mid floors:

| Tier | Set | Legs (games) | Hit | Mean ask | Mean mid | Gap to mid (SE by game) |
|---|---|---|---:|---:|---:|---|
| 90% (ask 0.90–0.99) | all | 393 (19) | 94.40% | 93.22% | 92.31% | +2.09 (1.25) |
| | **passed** | 308 (19) | 93.51% | 92.74% | 91.86% | +1.64 (1.38) |
| | **blocked** | 85 (18) | 97.65% | 94.98% | 93.92% | +3.72 (1.41) |
| 85% (ask 0.85–0.90) | all | 220 (19) | 83.64% | 87.00% | 86.13% | −2.50 (1.56) |
| | passed | 143 (19) | 83.22% | 87.09% | 86.20% | −2.99 (2.32) |
| | blocked | 77 (8) | 84.42% | 86.82% | 86.00% | −1.58 (2.01) |

What it blocked at the 90% tier: 29 NHL points NO legs at 95–99¢ (tracker cell hit 87.5%, below tier), all 29 hit; 21 NBA threes NO at 95–99¢, all hit; 16 NBA points YES at 90–95¢, 15 hit; 16 NBA assists YES, 15 hit; 3 NBA points NO at 95–99¢ (mean mid 0.935, under that cell's 0.94 mid floor), all hit. 83 of 85 blocked legs hit.

**Test 2: the same rule rebuilt walk-forward** [M]. Cells recomputed before each test slate from earlier slates only, with the gate's thresholds; the cluster bound is a date-clustered normal bound in place of the bootstrap, so this is an emulation, not the production table.

*Tracked candidates, 13 test slates:*

| Tier | Universe | Set | Legs (dates) | Hit | Mean mid | Gap to mid (SE) |
|---|---|---|---|---:|---:|---|
| 90% | NBA + NHL | passed | 2,313 (10) | 92.48% | 92.38% | +0.09 (0.61) |
| | | blocked, cell performance | 198 (9) | 94.95% | 91.65% | +3.30 (0.55) |
| | | blocked, fewer than 7 dates | 472 (1) | 91.95% | 92.36% | −0.41 |
| 90% | all three | passed | 4,951 (13) | 92.83% | 92.85% | −0.02 (0.20) |
| | | blocked, cell performance | 219 (10) | 95.43% | 91.61% | +3.82 (0.77) |
| 85% | all three | passed | 2,194 (13) | 85.82% | 86.24% | −0.42 (0.76) |
| | | blocked, cell performance | 504 (12) | 87.30% | 85.97% | +1.33 (1.44) |

A sport-blind version of the same cells (side and band only) blocked nothing in this panel.

*Placed legs, 33 test slates, standard-series cells (as the gate judges `*PROT` YES since BP-85):*

| Tier | Set | Legs (dates) | Hit | Mean ask | Gap to ask (SE) | Sports |
|---|---|---|---:|---:|---|---|
| 90% | passed | 1,870 (27) | 91.76% | 92.62% | −0.85 (0.63) | NBA 1,616, NHL 218, NCAAB 36 |
| | blocked, cell performance | 84 (4) | 88.10% | 93.67% | −5.58 (5.12) | NCAAB 44, NBA 21, NHL 19 |
| | — of which NBA + NHL | 40 (3) | 97.50% | 95.34% | +2.16 (2.93) | |
| | — of which NCAAB [C] | 44 | 79.5% (35 of 44) | about 92% | about −13 | |
| | blocked, sparse cell | 829 (25) | 93.49% | 93.24% | +0.25 (0.84) | NBA 238, NFL 221, NCAAB 195, NHL 145, NCAAF 30 |
| 85% | passed | 1,238 (27) | 88.05% | 87.22% | +0.83 (0.72) | NBA 967, NHL 271 |
| | blocked, cell performance | 304 (9) | 90.13% | 87.27% | +2.86 (1.26) | NBA 176, NCAAB 67, NHL 42, NFL 19 |
| | blocked, sparse cell | 373 (22) | 85.79% | 87.16% | −1.37 (1.44) | NFL 119, NCAAB 112, NHL 76, NBA 51, NCAAF 15 |
| 90%, `*PROT` YES | passed on the standard cell | 242 (5) | 87.60% | 93.07% | −5.47 (0.30) | NBA |

Reading:

- In the sports Kalshi tickets may use, legs blocked for cell performance went on to hit **more** often than the legs that passed, in the tracked panel, in the placed panel and on Dec 26. A cell that has just run cold is not a cell that will run cold.
- The one place the performance veto was right is NCAAB YES (35 of 44). That is the known NCAAB YES overconfidence, and NCAAB is already banned from Kalshi tickets.
- Sparse-cell denial (NFL, NCAAF, thin NHL cells) is a fail-closed policy and not a calibration claim. The legs it denied hit at their ask at the 90% tier (+0.25) and 1.4 pp under it at the 85% tier. This report takes no position on that policy.
- The gate's sport cells passed the worst-calibrated class on the board: 242 NBA `*PROT` YES legs at 90%+ that hit 87.6% against a 93.1% ask.

### 6.3 Against a sport-blind rule at equal volume [M]

| Sample | Rule | Legs | Hit | Mean mid | All 8 of 8 [C] | 7+ of 8 with Protected Picks [C] |
|---|---|---:|---:|---:|---:|---:|
| Tracked NBA + NHL, 11 test slates | ask ≥ 0.90 and sport cell passes (today's gate logic) | 2,313 | 92.48% | 92.38% | 53.5% | 88.3% |
| | ask ≥ 0.90, no cell veto | 2,983 | 92.56% | 92.33% | | |
| | mid ≥ 0.90, no cell veto | 2,455 | 93.16% | 93.01% | | |
| | highest 2,313 by mid, no cell veto | 2,313 | 93.43% | 93.19% | 58.1% | 90.7% |
| Dec 26 | production gate passes, 90% tier | 308 | 93.51% | 91.86% | 58.5% | 90.9% |
| | mid ≥ 0.90, no cell veto | 321 | 94.39% | 93.01% | | |
| | highest 308 by mid, no cell veto | 308 | 94.16% | 93.14% | 61.8% | 92.5% |

The last two columns turn the per-leg hit rate into an eight-leg ticket with independent legs, for scale only. The gain from ranking on the mid is what a calibrated price predicts (higher mid, higher hit rate); the point is that the sport cells add nothing on top and remove a fifth of the supply (670 of 2,983 legs; 85 of 393 on Dec 26). Supply matters under the standing rule to switch player when a rung is capped.

### 6.4 Verdict on forms B and C

Reject sport as a selector. The existing sport-keyed performance veto shows no out-of-sample value in Kalshi-eligible sports and should be put through a shadow A/B (§9, arm C) before anyone extends it to new sports or classes. No production change is proposed from one month of data and one emulation.

## 7. By leg class

### 7.1 Protected star floors (`*PROT` YES) [M]

| Set, placed legs 80–98¢ | Legs | Dates | Hit | Ask | Gap (SE) |
|---|---:|---:|---:|---:|---|
| NBA `*PROT` YES | 492 | 6 | 84.55% | 88.99% | −4.44 (0.74) |
| NBA standard YES props, the same 6 dates | 132 | 6 | 81.82% | 87.51% | −5.69 (1.30) |
| NBA standard YES props, other December dates | 511 | 9 | 88.45% | 88.98% | −0.53 (0.93) |
| NBA standard NO props, the same dates | 603 | 5 | 91.21% | 90.07% | +1.14 (0.90) |
| NBA `*PROT` YES, ask 90–98¢ | 242 | 5 | 87.60% | 93.07% | −5.47 (0.30) |
| NFL `*PROT` YES | 39 | 3 | 71.79% | 87.04% | −15.24 (7.20) |

The six dates are Nov 10, Nov 27 and Dec 21, 22, 23, 25. Protected and standard YES floors fell together on them while NO ceilings held. Walk-forward on these 531 test legs: Brier 0.13649 raw ask, 0.13644 pooled shift, 0.13640 sport shift. No shift trained on earlier legs sees it coming, and sport is not the axis: it is YES against NO on particular slates. `*PROT` stays mandatory on every YES player prop; the usable control is the one CLA-125 measured (choose by mid, refuse quotes wider than 4¢, switch player when the protected quote is wide). CLA-171, written in parallel, reaches the same place from the class side [V]: a class prior adds nothing, and protected YES legs that reach 90¢ only through the protection premium hit about 80%.

There is no NHL `*PROT` series, so NHL contributes no protected floor at all.

### 7.2 NO ceilings [M]

| Sport | Source | Band | Legs | Dates | Hit | Price | Gap (SE) |
|---|---|---|---:|---:|---:|---:|---|
| NBA props NO | tracked, mid | 80–90 | 2,788 | 17 | 83.32% | 84.05% | −0.73 (0.79) |
| NBA props NO | tracked, mid | 90–98 | 2,606 | 17 | 92.90% | 92.67% | +0.23 (0.52) |
| NBA props NO | placed test folds, ask | 80–98 | 1,782 | 20 | 90.35% | 90.04% | +0.30 (0.67) |
| NHL props NO | tracked, mid | 80–90 | 760 | 14 | 87.24% | 84.18% | +3.05 (1.66) |
| NHL props NO | tracked, mid | 90–98 | 515 | 14 | 92.04% | 91.48% | +0.56 (1.18) |
| NHL props NO | placed test folds, ask | 80–98 | 876 | 14 | 89.84% | 88.27% | +1.57 (1.12) |
| NFL props NO | placed test folds, ask | 80–98 | 395 | 9 | 87.59% | 88.98% | −1.39 (1.66) |
| NCAAB lines NO | tracked, mid | 90–98 | 3,125 | 19 | 93.38% | 93.22% | +0.15 (0.53) |

**The NHL lead, in full.**

| Sample (no overlap between rows) | Legs | Dates or games | Gap (SE) |
|---|---:|---|---|
| Tracked NHL points NO, Dec 3–21, against the mid | 1,275 | 14 dates | +2.11 (1.08) |
| Placed NHL prop NO, Oct 29–Dec 2, against the ask | 369 | 7 dates | +2.35 (2.09) |
| Dec 26 holdout, against the mid | 179 | 11 games | +2.71 (2.68) |
| Combined, inverse-variance [C] | 1,823 | | +2.22 (0.90), z = 2.46 |

Why it is not promoted:

- NHL was chosen after looking at three sports in one panel and five in the other. A z of 2.46 needs to clear about 2.4 (three looks) to 2.6 (five looks).
- The location moves. In the tracked panel all of it is the 80–85¢ band (+6.4 pp on 329 legs; +0.7, +0.9 and −1.3 in the other three). On Dec 26 it is the 90–98¢ bands (+4.7 and +5.3) and the 85–90¢ band is −2.1.
- It grew week by week (+0.35, +3.19, +6.56) on shrinking samples (680, 439, 161 legs), which reads as a run more than a level.
- Placed legs in the overlap period (Dec 3–22) show +0.94 (SE 1.12).
- By family on placed legs: points NO +2.24 (634 legs), goals NO +1.98 (188), assists NO −6.35 (68, SE 5.3).
- Shrunk toward the common gap, the estimate is +0.5 pp (§4.3).

CLA-174, working by series on a wider-quote version of the same tracker data, independently lists KXNHLPTS NO as its only repeated positive gap (+1.8 pp against the mid, z = 1.9) and also leaves it on shadow watch [V]. The two briefs share most of their legs, so this is agreement on the reading, not a second sample.

It is the best lead in this brief and the right response is a pre-registered shadow flag (§9, arm B).

### 7.3 Tail-total and alt-spread boosters [M]

Legs that each sport's strictly prior frequency table rates at 90% or better. These tables are sport-specific by construction, because rungs are measured in each sport's own scoring units; there is no pooled alternative to compare with. Standard errors by game.

| Sport | Test span | Leg family | Legs | Games | Hit | Table says | Gap (SE) |
|---|---|---|---:|---:|---:|---:|---|
| NHL | 2025-26 | NO Over 9.5 | 1,225 | 1,225 | 92.98% | 93.14% | −0.16 (0.68) |
| NHL | 2026-27 | NO Over 9.5 | 515 | 515 | 92.43% | 93.06% | −0.63 (1.06) |
| NHL | 2025-26 | NO Over 10.5 | 1,225 | 1,225 | 95.27% | 96.33% | −1.06 (0.66) |
| NHL | 2026-27 | NO Over 10.5 | 515 | 515 | 93.98% | 95.80% | −1.82 (0.88) |
| NBA | 2026-27 | NO Over, line + k | 441 | 147 | 96.83% | 94.97% | +1.85 (1.31) |
| NBA | 2026-27 | YES Over, line − k | 441 | 147 | 96.60% | 95.05% | +1.54 (1.28) |
| NBA | 2026-27 | NO favourite by k+ | 441 | 147 | 96.15% | 94.57% | +1.57 (1.36) |
| NBA | 2026-27 | NO underdog by k+ | 448 | 147 | 96.21% | 96.32% | −0.11 (1.16) |
| NCAAB | 2026-27 | NO Over | 5,193 | 1,630 | 95.05% | 95.55% | −0.50 (0.46) |
| NCAAB | 2026-27 | NO favourite by k+ | 6,355 | 1,630 | 95.37% | 95.93% | −0.55 (0.38) |
| NCAAB | 2026-27 | YES Over | 4,890 | 1,630 | 96.52% | 96.33% | +0.19 (0.38) |
| NFL | 2016–2026 | NO Over, close + k | 8,967 | 2,989 | 95.35% | 95.01% | +0.34 (0.35) |
| NFL | 2016–2026 | YES Over, close − k | 5,978 | 2,989 | 93.78% | 93.45% | +0.32 (0.40) |
| NFL | 2016–2026 | NO favourite by k+ | 8,967 | 2,989 | 96.91% | 95.99% | +0.92 (0.27) |
| NFL | 2016–2026 | NO underdog by k+ | 10,843 | 2,989 | 96.77% | 96.64% | +0.13 (0.27) |
| MLB | 2022–2025 | NO Over, absolute | 17,330 | 8,665 | 93.01% | 92.75% | +0.27 (0.26) |
| MLB | 2022–2025 | NO Over, line-relative | 28,360 | 8,665 | 94.10% | 94.06% | +0.04 (0.23) |
| MLB | 2022–2025 | NO favourite by X.5+ | 17,330 | 8,665 | 92.88% | 92.23% | +0.64 (0.26) |
| MLB | 2022–2025 | NO underdog by X.5+ | 22,042 | 8,665 | 93.08% | 93.62% | −0.54 (0.26) |
| NCAAF | | | no leg file on disk | | | | |

Two things stand out. NFL "NO favourite by k+" has beaten its table by 0.9 pp over eleven seasons (z = 3.4). NHL NO Over 10.5 has run under its table in both seasons (z = −1.6 and −2.1); the 2026-27 season is scoring above the prior-season base, so the booster's table for that rung should be read as about 94%, not 96%.

Real placed game-line legs, test folds, against the ask: NBA +0.81 (SE 2.34; 459 legs), NHL −2.11 (SE 4.51; 118), NFL +2.14 (SE 9.87; 28), NCAAF −4.11 (SE 5.63; 45), NCAAB −2.40 (SE 0.98; 522). Inside NHL the classes point opposite ways: total and spread NO legs hit 74 of 92 (80.4%) against an ask near 87%, while prop NO legs ran above their ask. None of the game-line numbers is significant; all of them say the sample is too thin to rank sports.

The sport shift on placed game-line legs: Brier 0.11183 raw, 0.11183 pooled, 0.11199 sport. No gain.

### 7.4 Dabble 16-leg accuracy by league [M]

| League | Legs | Dates | Hit | Engine p | Gap (SE) | Brier |
|---|---:|---:|---:|---:|---|---:|
| NBA | 476 | 31 | 63.66% | 62.28% | +1.37 (3.43) | 0.2240 |
| NHL | 446 | 32 | 68.83% | 67.56% | +1.27 (2.77) | 0.2037 |
| NFL | 40 | 2 | 67.50% | 59.06% | +8.44 (7.31) | 0.2251 |
| All | 962 | 39 | 66.22% | 64.60% | +1.62 (2.29) | 0.2146 |

The NBA and NHL gaps are the same (+1.4 and +1.3). Walk-forward on 693 NBA and NHL test legs (31 slates): engine Brier 0.2048; pooled shift 0.2052; league shift 0.2064 (+0.0012 against pooled, SE 0.0005); shrunken league shift 0.2056. A league-specific correction hurts. NHL legs hit 5 points more often than NBA legs, and the engine already prices that. Slips stay at exactly 16 legs; nothing here changes how they are filled.

### 7.5 Combo multiplier efficiency by sport [V]

From the reference §3 (one base ticket, one evening): added legs from another game were paid 99.0–100.8% of their standalone odds when the leg was NHL (six legs, mean 99.65%), 99.6% and 100.5% for NBA legs from another game, 101.0% for the one NCAAF leg. Same-game additions were paid 92–96%. The haircut follows the game, not the sport. Nothing in this brief gives a reason to prefer one sport for multiplier efficiency.

### 7.6 Post-mortem by sport [M]

`research/loss_autopsy/legs_all.jsonl`, 224 graded tickets, Dec 1–25, rows graded hit or miss:

| Sport | Ticket-leg rows | Share of rows | Share of misses | Miss share ÷ row share | Unique priced legs | Hit | Mean ask | Gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 4,982 | 59.4% | 57.0% | 0.96 | 3,008 | 87.50% | 87.76% | −0.26 |
| NHL | 1,815 | 21.6% | 21.4% | 0.99 | 764 | 84.69% | 84.79% | −0.10 |
| NCAAB | 1,173 | 14.0% | 16.1% | 1.15 | 634 | 82.33% | 85.30% | −2.97 |
| NFL | 422 | 5.0% | 5.4% | 1.07 | 220 | 85.45% | 85.93% | −0.48 |

Each sport's share of misses matches its share of legs except NCAAB, which is already off Kalshi tickets. Sport does not explain why tickets died in December.

## 8. Verdicts

| Item | Verdict | Basis |
|---|---|---|
| Sport-specific shift or slope on the ask or the mid | **Reject** | §5: no walk-forward gain on three samples; worse on placed legs |
| Sport-adjusted ranking of the 90%+ set | **Reject** | §6.1: top-16 hit rate unchanged |
| Sport × side × band performance veto (existing gate cells) | **Do not extend; shadow A/B** | §6.2–6.3: blocked legs hit as well or better; a sport-blind mid rule beats it at equal volume |
| NHL player-prop NO premium | **Shadow** | §7.2: combined z = 2.5 after selection; unstable by band |
| Sport-specific correction for `*PROT` YES floors | **Reject** | §7.1: the shortfall is YES-side and date-driven; no sport shift moved it |
| Per-sport tail-total frequency tables (CLA-084/085/086) | **Keep as they are** | §7.3: within about 1 pp at 90%+ |
| NHL NO Over 10.5 table value | **Mark down in shadow** to the current-season rate | §7.3: −1.1 and −1.8 pp in two seasons |
| Per-league shift for Dabble | **Reject** | §7.4: +0.0012 Brier |
| "By sport" count table | **Keep as inventory**, add class and evidence columns | §2 |
| NFL, NCAAF, MLB sport-level claims of any kind | **Not testable yet** | 549, 45 and 0 priced settled legs |

## 9. Spec: what to build (all zero-dollar shadow)

### 9.1 Definitions

| Name | Exact definition |
|---|---|
| `sport` | From the ticker prefix: `KXNBA` nba, `KXNFL` nfl, `KXNHL` nhl, `KXNCAAMB` or `KXNCAAWB` ncaab, `KXNCAAF` ncaaf, `KXMLB` mlb. Ledger labels `cbb` and `cfb` map to ncaab and ncaaf. Anything else is out of scope and dropped |
| `leg_class` | `prot_floor_yes` (series ends `PROT`, side yes); `std_prop_yes`; `prop_no_ceiling` (player series, side no); `game_line_tail` (series contains TOTAL, SPREAD, TEAMTOTAL, WINMARGIN, 1H, 1Q, 1P) |
| `mid` | (ask + bid) / 2 on the leg's own side |
| `booster_eligible` | 0.80 ≤ ask ≤ 0.98, ask − bid ≤ 0.05, displayed size ≥ 5, game not started |
| `tier` | 0.90 if mid ≥ 0.90; 0.85 if 0.85 ≤ mid < 0.90 (tier on the mid, not the ask) |
| `shift_pool` | δ solving Σ[y − σ(logit(mid) + δ)] = 0 over all booster-eligible legs graded before the fit time; eight Newton steps from 0 |
| `shift_sport[s]` | The same on sport s. Valid at 300+ legs and 4+ dates, otherwise equal to `shift_pool` |
| `p_mid`, `p_pool`, `p_sport` | mid; σ(logit mid + shift_pool); σ(logit mid + shift_sport) |
| `nhl_no_prop_flag` | sport nhl, series in KXNHLPTS, KXNHLGOAL (not KXNHLAST), side no, booster-eligible, width ≤ 0.04 |
| `cell_gate` | Decision of the current CoS-085C sport cells for the leg: `pass`, `block_perf`, `block_sparse`, with the cell key |
| `mid_rule` | `pass` when width ≤ 0.04 and mid ≥ tier; no sport cell consulted |

Fit time is the grade timestamp, not the event date (CLA-116 trap).

### 9.2 Pseudocode

```
on each slate, before the first start:
    L  = booster-eligible legs in the six core sports           # NCAAB logged, never recommended on Kalshi
    H  = graded shadow legs with graded_at < now
    d0 = fit_shift(H)                                            # pooled
    for s in sports: ds[s] = fit_shift(H[sport == s]) if n >= 300 and dates >= 4 else d0
    for leg in L:
        leg.p_mid   = leg.mid
        leg.p_pool  = sigmoid(logit(leg.mid) + d0)
        leg.p_sport = sigmoid(logit(leg.mid) + ds[leg.sport])
        leg.cell_gate = current_gate_cell_decision(leg)          # read-only call, no ticket built from it
        leg.mid_rule  = "pass" if leg.width <= 0.04 and leg.mid >= leg.tier else "block"
        leg.nhl_no_prop_flag = is_nhl_no_prop(leg)
        append leg to shadow/by_sport_legs_<slate>.jsonl with stake_usd = 0.00
    write shadow/by_sport_slate_<slate>.json                     # the "By sport" table plus class split and expected hits
after grading:
    fill y and graded_at; recompute the scorecards of §9.4
production selection is unchanged: rank by mid, width <= 4 cents, *PROT on every YES player prop,
Protected Picks on, switch player when a rung is at its exposure cap.
```

### 9.3 Shadow-output schema

Leg rows, `research/shadow/by_sport/by_sport_legs_<YYYY-MM-DD>.jsonl`:

```json
{"schema": "cla173.by_sport_leg.v1", "logged_at_utc": "2026-12-28T00:41:07Z", "slate_date": "2026-12-27",
 "ticker": "KXNHLPTS-26DEC27NYIBOS-BOSDPASTRNAK88-2", "side": "no", "sport": "nhl",
 "leg_class": "prop_no_ceiling", "series": "KXNHLPTS", "game_key": "26DEC27NYIBOS",
 "ask": 0.87, "bid": 0.85, "mid": 0.86, "width": 0.02, "size": 40, "lead_min": 34, "tier": 0.85,
 "p_mid": 0.86, "p_pool": 0.8606, "p_sport": 0.8830,
 "shift_pool": 0.0046, "shift_sport": 0.2058, "n_train_sport": 1280, "dates_train_sport": 14, "fallback": false,
 "nhl_no_prop_flag": true,
 "cell_gate": "block_perf", "cell_key": "nhl|no|0.85-0.90", "mid_rule": "pass",
 "stake_usd": 0.00, "y": null, "graded_at_utc": null}
```

The ticker and prices in the example are illustrative; the two shifts are the frozen Dec 25 values of §5.1.

Slate rows, `by_sport_slate_<YYYY-MM-DD>.json`, one object per sport × class × threshold (0.80, 0.85, 0.90, 0.95):

```json
{"schema": "cla173.by_sport_slate.v1", "slate_date": "2026-12-27", "sport": "nba", "leg_class": "std_prop_yes",
 "threshold": 0.90, "n_sides": 111, "n_games": 9, "n_effective": 90, "mean_ask": 0.934, "mean_mid": 0.925,
 "expected_hits_mid": 102.7, "hits": null, "n_cell_pass": 88, "n_mid_rule_pass": 97, "evidence_legs": 8018,
 "evidence_grade": "strong"}
```

`n_effective` is `n_sides` divided by the game-cluster inflation of §3 (NBA 1.24, NHL 1.22 at 90%+; 1.5 as a placeholder where unmeasured). `evidence_grade` is `strong` at 2,000+ priced settled legs on 15+ dates for that sport and class, `thin` at 300+ on 7+, otherwise `none`.

### 9.4 Promotion criteria (pre-registered here; counting starts with the Dec 27 slate)

| Arm | Promote when all hold | Stop when |
|---|---|---|
| A. Sport shift on the mid | 30+ new slates; 3,000+ test legs in the sport; paired Brier difference against the pooled shift ≤ −0.0003 with date-clustered z ≤ −2.5; also better than the raw mid at z ≤ −2; the sign holds in both halves; top-16 hit rate not lower | 30 slates without a z of −1.5 |
| B. NHL prop NO premium | 26+ new NHL slates; 1,500+ flagged legs; gap to the mid ≥ +1.5 pp with date-clustered z ≥ 2.5; positive in both halves; positive in at least three of the four ask bands; assists excluded from the start | Gap ≤ 0 after 15 slates |
| C. Sport-cell veto against the mid rule | Keep the performance veto only if, over 20+ slates, legs it blocks hit at least 2 pp under passed legs of the same mid band with z ≤ −2. If instead blocked legs hit at or above passed legs with 500+ blocked legs, hand Bet Placer a ticket to replace the performance test with the mid rule and keep sparse-cell denial as a separate, explicit policy | — |
| D. NHL NO Over 10.5 table | Replace the prior-season base with the season-to-date rate once the current season has 600+ games; until then log both | — |

Why these numbers [C]. One slate of NBA band legs has a gap SD of about 2.3 pp (0.55 × √17), so 32 slates bring the SE to 0.4 pp. One NHL slate has about 4.0 pp (1.08 × √14), so 26 slates bring it to 0.8 pp, enough for a 2 pp effect at z = 2.5. Confirming the shrunken +0.5 pp would take about 360 slates, which is why arm B asks for +1.5 or nothing.

Promotion means a ticket for Bet Placer with this evidence attached. No arm changes a stake, a rung or a gate on its own, and every shadow row carries `stake_usd: 0.00`.

## 10. Pre-bet and post-mortem audit additions

**Pre-bet (extend the audit's report block; read-only):**

1. A by-sport block per ticket: legs, games, mean mid, expected hits, class mix, and the `evidence_grade` of each sport × class on the ticket. A ticket whose legs are mostly `none` (today: NFL and NCAAF game lines, any MLB leg) gets a WARN that names the count, not a block.
2. Print `cell_gate` and `mid_rule` side by side for every leg, so a human sees when a sport cell is the only thing refusing a 94¢ mid.
3. Print quote width beside every `*PROT` YES leg. Protected books are the wide ones (CLA-125), and §7.1 shows where the YES shortfall sits.

**Post-mortem (add to the pm_*.py summary; read-only):**

1. The §7.6 table every week: row share, miss share and their ratio by sport, on unique legs as well as ticket-leg rows. Alert when a sport's ratio leaves 0.8–1.25 on 300+ unique legs.
2. The same split by `leg_class` inside each sport. §7.3 shows a sport average can hide opposite classes.
3. For every blocked candidate the shadow log kept, the realized result, so arm C scores itself.

**Prototype.** `CLA-173_scripts/cla173_by_sport_shadow_proto.py` implements `fit_shift`, the walk-forward of §5, the slate table and the leg rows. **It has not been executed** (Python is refused in this runner). First test: `python3 cla173_by_sport_shadow_proto.py --selftest` must print `selftest ok`; then `--panel CLA-116_scripts/panel_trk.jsonl` must reproduce the golden values in the README.

## 11. Limits and traps

- **One month.** The tracked panel is 20 slates in December. Date-clustered intervals are wide and every sport-level claim rests on 14–19 clusters.
- **Coverage is NBA props, NHL points and NCAAB lines.** NFL, NCAAF and MLB have 549, 45 and 0 priced settled legs. The reference table's NFL and NCAAF rows and all game-line rows are close to unvalidated on real prices.
- **Placed legs are a selected sample** and are scored against the ask because no bid was stored. Their sport gaps moved by 2.4 pp within the season (§4.4).
- **The gate rebuild is an emulation.** It uses a normal date-clustered bound where production uses a bootstrap, recomputes cells every slate where production holds one table, and tests one rule of a gate that has many. The Dec 26 test uses the real table but is one slate, and its legs are tracker candidates, not tickets.
- **The NHL lead was found by looking.** Its z-value is after choosing the best of several sports.
- **`cal_p` for NBA is anchored to the price** (CLA-090), so its near-tie with the mid on NBA is not independent evidence.
- **Displayed size is missing** from every panel; the 5-contract rule of the booster definition is untested.
- **The reference counts are mostly in-play** (CLA-174), while every hit rate here is for pre-game quotes. The table and the outcomes describe different moments of the same slate.
- **Dec 26 quotes vary in age**: 495 of 829 holdout legs were last quoted within an hour of the start, 36 more than six hours before.
- **The series table classes** put NHL first-goal NO sides under game lines and NFL touchdown markets under player props (a regex choice in §2.2).

## 12. Reproduction

All programs, golden values and file notes are in `research/claude_architect/reports/CLA-173_scripts/README.md`.

| File | Rows | What it is |
|---|---:|---|
| `wf_trk.jsonl` | 12,678 | Tracked test legs with pooled, sport, shrunken and sport × band predictions on the ask, pooled and sport on the mid, and the shifts used |
| `wf_trk_platt.jsonl` | 12,678 | The same legs with pooled and by-sport Platt predictions on the mid |
| `wf_plc.jsonl` | 5,955 | Placed test legs with pooled and sport predictions on the ask |
| `wf_gate_trk.jsonl` | 8,673 | Tracked legs at ask 85–99¢ with the rebuilt sport-cell and sport-blind decisions and the block reason |
| `wf_gate_plc.jsonl` | 4,698 | The same for placed legs |
| `dec26.jsonl` | 1,265 | The round-549 Dec 26 graded legs as JSONL |
| `cla173_by_sport_shadow_proto.py` | | Prototype, not executed |
