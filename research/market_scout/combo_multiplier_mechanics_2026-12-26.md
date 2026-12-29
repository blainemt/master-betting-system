# KMS-14: Kalshi combo multiplier mechanics (Dec 26, 2026)

Read-only. No DB opened, no API calls, no RFQs, no orders. Reproduce with:

`python3 research/market_scout/combo_multiplier_mechanics_2026-12-26.py`

Outputs `research/market_scout/combo_multiplier_mechanics_2026-12-26.json`.

## Definitions

- **posted_mult** = 1 / product(side asks). Side ask = `side_ask`, else `live_ask`, else side-specific `no_ask`/`yes_ask`, else `ask`. Never `ask_at_place`.
- **fill/fair pre-fee** = (1 / P) / posted_mult, P = fill YES price.
- **fill/fair all-in** = (contracts / (cost + fee)) / posted_mult. This is the net number.
- CIs are cluster bootstraps (wave for fills, session for quotes and pairs, game for legs), 95%.

Sample: 327 real fills (322 audited + 5 later). One untracked fill excluded (`D26_ELYH3Y`). 266 fills have leg asks, so safe-leg share is known for those. Quote side: 324 unique quoted leg sets; 70 RFQs with full quote lists.

## Bottom line

1. **The maker haircut is set by the posted multiple, not by leg count or safe-leg share.** All-in fill/fair falls from 0.959 below 25x to 0.283 at 1000x+. Spearman(posted, fill/fair) = -0.701. Once posted multiple is controlled, leg count and safe share add nothing (coefficients' CIs include 0).
2. **Fees match the standard taker formula on the order total**, about 7.0% of premium below 5c. No extra low-price fee.
3. **Ticks:** below $0.01 prices move in $0.0001; at or above $0.01 in $0.001. One tick is worth ~9% of the multiplier at 1000x and ~20% at 2500x.
4. **Adding 92-99c legs passes through essentially all of the theoretical lift** (median retention 1.013, n=6 pairs, 4 sessions). No 92-99c addition lowered the realized multiplier. Sample is small.
5. **Adding legs below ~90c keeps only ~81-87% of the theoretical lift**, and sometimes lowers the realized multiplier.
6. **92-99c legs bust more often than their ask implies** in the broad forward tracker: hit 93.45% vs mean ask 95.47% (n=9,664). Best per-bust multiplier: NCAAB moneyline YES and NCAAB spread YES. Bust traps: NBA points YES, NBA threes YES, NHL points (both sides in the tracker), PROT legs, and YES-side legs generally.

## Q1. Maker haircut

### Real fills, all-in fill/fair by posted multiple

| posted | n | median all-in | 95% CI | median pre-fee | median legs |
|---|---|---|---|---|---|
| <25x | 44 | 0.959 | [0.906, 0.978] | 1.009 | 18.5 |
| 25-100x | 59 | 0.706 | [0.620, 0.864] | 0.755 | 34 |
| 100-300x | 71 | 0.629 | [0.574, 0.772] | 0.673 | 32 |
| 300-1000x | 66 | 0.586 | [0.463, 0.647] | 0.627 | 44 |
| >=1000x | 87 | 0.283 | [0.230, 0.411] | 0.303 | 42 |
| all | 327 | 0.588 | [0.518, 0.682] | 0.629 | |

Overall, the median fill keeps 58.8% of the posted multiple after fees. Below 25x, makers pay about fair before fees (1.009) and about 96% after fees.

### By leg count (raw, confounded by posted multiple)

| legs | n | median all-in |
|---|---|---|
| <=5 | 2 | 0.968 |
| 6-10 | 12 | 0.978 [0.878, 0.986] |
| 11-20 | 57 | 0.723 [0.605, 0.896] |
| 21-40 | 139 | 0.582 [0.467, 0.685] |
| 41-70 | 90 | 0.542 [0.499, 0.680] |
| >70 | 27 | 0.252 [0.182, 0.470] |

### By share of 92-99c legs (raw)

| safe share | n | median all-in |
|---|---|---|
| 0 | 88 | 0.548 [0.485, 0.628] |
| (0, 0.25] | 66 | 0.607 [0.510, 0.842] |
| (0.25, 0.5] | 70 | 0.621 [0.499, 0.758] |
| (0.5, 0.75] | 36 | 0.746 [0.627, 0.922] |
| (0.75, 1] | 6 | 0.863 [0.714, 0.978] |

Raw safe share correlates positively with fill/fair (Spearman +0.185) because tickets with more safe legs tend to have lower posted multiples. Within posted buckets the sign flips between buckets:

| posted | low safe share | high safe share | Spearman |
|---|---|---|---|
| <25x | 0.977 (n=17) | 0.956 (n=16) | -0.272 |
| 25-100x | 0.695 (n=25) | 0.748 (n=25) | -0.035 |
| 100-300x | 0.611 (n=29) | 0.708 (n=28) | +0.336 |
| 300-1000x | 0.621 (n=30) | 0.577 (n=29) | -0.011 |
| >=1000x | 0.364 (n=35) | 0.264 (n=32) | -0.147 |

Regression of log all-in fill/fair (n=266 with leg asks): log posted -0.281 (CI [-0.365, -0.214]), log legs +0.129 (CI [-0.090, +0.376]), safe share -0.396 (CI [-0.941, +0.158]), R2 0.503. Posted multiple alone gives R2 0.505. **Leg count and safe share have no detectable independent effect on the haircut.** Confidence: high for the posted-multiple gradient; medium that leg count and safe share are not independent drivers.

Within posted buckets, more legs went with lower fill/fair below 25x (0.977 vs 0.918, Spearman -0.456) and at >=1000x (0.395 vs 0.242, Spearman -0.349), but not in the middle buckets. Not consistent.

### Quotes (best quote / posted, pre-fee), 324 unique leg sets

| posted | n | median quote/fair |
|---|---|---|
| <25x | 21 | 1.009 [1.006, 1.024] |
| 25-100x | 30 | 0.746 [0.566, 0.949] |
| 100-300x | 68 | 0.553 [0.396, 0.829] |
| 300-1000x | 64 | 0.402 [0.357, 0.651] |
| >=1000x | 141 | 0.258 [0.195, 0.463] |

Same shape as fills.

### Competing quotes and shopping (70 RFQs with quote lists)

Quote lists carry no maker identity, so "n_quotes" is the number of quotes received, a proxy for competition, not distinct makers.

- Best quote vs second-best: median multiplier gain **+12.0%** [7.6%, 18.2%], n=70.
- Best quote vs median quote: median gain +73.3% [66.7%, 109.1%]. Many quotes in a list are far off the best.
- First quote in time was the best in only 43.6% of 55 timestamped lists; median gain of best vs first +3.3% (only 2 sessions, no CI).
- Re-quoting the same tag later: 27 tags, only 2 improved; median gain 0. Waiting and re-asking does not reliably improve the price.
- Quote/fair by number of quotes: 2-3 quotes 0.432 (n=16), 4-5 quotes 0.473 (n=20), 6-7 quotes 0.765 (n=14), 8+ quotes 1.007 [0.772, 1.023] (n=21). Spearman 0.651. This is confounded: small, low-multiple tickets likely attract more quotes. Treat as association only. Confidence low.

### Fees

321 of 327 fills match the order-total formula (fee rounded up to $0.0001 on the total) within $0.0001. Largest miss $0.00068. The per-contract rounded formula matches only 19 of 327, so fees are computed on the total, not per contract.

| fill price | n | median fee / premium | 0.07 x (1-P) |
|---|---|---|---|
| <0.001 | 17 | 7.00% | 6.99% |
| 0.001-0.002 | 59 | 6.99% | 6.99% |
| 0.002-0.005 | 66 | 6.98% | 6.98% |
| 0.005-0.01 | 50 | 6.95% | 6.94% |
| 0.01-0.05 | 89 | 6.90% | 6.89% |
| 0.05-0.20 | 30 | 6.41% | 6.40% |
| >=0.20 | 16 | 4.55% | 4.55% |

No low-price fee surcharge. Fees cost roughly 6-7% of the multiplier on longshot combos, which is the gap between pre-fee and all-in fill/fair. Confidence: high.

## Q2. Tick and rounding

1,606 observed combo prices (fills and quotes).

| price band | n | on $0.0001 | on $0.001 | off $0.001 |
|---|---|---|---|---|
| < $0.01 | 884 | 100% | 16.1% | 742 |
| $0.01-0.05 | 419 | 100% | 100% | 0 |
| $0.05-0.10 | 76 | 100% | 100% | 0 |
| $0.10-0.20 | 64 | 100% | 100% | 0 |
| >= $0.20 | 151 | 100% | 100% | 0 |

Below 1c the grid is $0.0001 (deci-cent). At or above 1c it is $0.001. Nothing is priced in whole cents only.

Multiplier lost if the price is one tick worse:

| multiple | price | tick | one tick worse | loss |
|---|---|---|---|---|
| 10x | 0.100 | 0.001 | 9.90x | 1.0% |
| 25x | 0.040 | 0.001 | 24.39x | 2.4% |
| 50x | 0.020 | 0.001 | 47.62x | 4.8% |
| 100x | 0.010 | 0.001 | 90.91x | 9.1% |
| 250x | 0.0040 | 0.0001 | 243.9x | 2.4% |
| 500x | 0.0020 | 0.0001 | 476.2x | 4.8% |
| 1000x | 0.0010 | 0.0001 | 909.1x | 9.1% |
| 1250x | 0.0008 | 0.0001 | 1111.1x | 11.1% |
| 1667x | 0.0006 | 0.0001 | 1428.6x | 14.3% |
| 2500x | 0.0004 | 0.0001 | 2000.0x | 20.0% |

The worst cliff is just above the $0.01 boundary on the coarse side (100x) and at very low prices on the fine side.

Fractional contracts: 204 of 230 fill records with `count_fp` are fractional, 26 whole. All-in stake per fill: min $0.655, p10 $0.981, median $1.057, max $5.00. Fractional contracts let a stake land near the target, so there is no visible minimum-contract cliff; the smallest observed all-in stake was $0.66. Confidence: high on the grid; medium on the absence of a minimum-cost rule, since only filled orders are observed.

## Q3. Marginal multiplier lift from added legs

Pair = two quoted or filled combos in the same session whose leg sets nest, adding 1-4 legs. retention = realized lift / theoretical lift. 137 unique nested pairs (136 quote, 5 fill, 4 fill pairs duplicate quote pairs and were dropped).

### Added legs all 92-99c (deduplicated): 6 pairs, 4 sessions

| session | base -> ext | added asks | relation | base | theo lift | real lift | retention |
|---|---|---|---|---|---|---|---|
| nov29 | B2_hard40_x1 -> x2 | 0.97 (inferred) | same game | >=500x | 1.031 | 1.000 | 0.970 |
| nov30 | A14 -> A14x | 0.98, 0.98 | same game | <25x | 1.041 | 1.059 | 1.017 |
| dec01 | T2b -> T2a | 0.92, 0.93, 0.93 | same game | <25x | 1.257 | 1.246 | 0.991 |
| dec03 | MFa -> MAa | 0.93 | cross game | 25-100x | 1.075 | 1.094 | 1.017 |
| dec03 | MGa -> MAa | 0.93, 0.93 | cross game | 25-100x | 1.156 | 1.188 | 1.027 |
| dec03 | MGa -> MFa | 0.93 | cross game | 25-100x | 1.075 | 1.086 | 1.010 |

Median retention **1.013** [0.970, 1.017]. Median theoretical lift 1.075, median realized lift 1.090. **0 of 6 lowered the realized multiplier**; one left it unchanged (the >=500x same-game case, where the quote sat on the same tick).

- Same game: n=3, median retention 0.991 [0.970, 1.017].
- Cross game, same sport: n=3, one session, median retention 1.017.
- Cross sport: **0 pairs. Not measurable from existing logs.**

The Dec 3 fills confirm the Dec 3 quotes (fill retentions 1.017, 1.027, 1.009).

Including 90-92c legs: 14 pairs, 6 sessions, median retention 1.017 [0.970, 1.047], none lowered the multiplier.

### All nested pairs by added-leg ask band (includes the 4 duplicate fill pairs)

| added asks | n | sessions | median retention | 95% CI | share retention >= 1 |
|---|---|---|---|---|---|
| 92-99c | 9 | 5 | 1.017 | [0.991, 1.017] | 78% |
| 90-99c incl. 90-92 | 8 | 3 | 1.043 | [0.911, 1.050] | 75% |
| 85-92c mixed | 26 | 6 | 0.865 | [0.813, 1.004] | 12% |
| <85c or mixed | 98 | 10 | 0.808 | [0.748, 0.916] | 4% |

Single-leg additions: <85c retention 0.867 (n=50), 85-90c 0.956 (n=8), 90-92c 1.039 (n=3), 92-99c 1.010 (n=3).

By base multiple: <25x 1.015, 25-100x 1.008, 100-500x 0.879, >=500x 0.812. By relation: same game 0.833 (n=113), cross game same sport 1.010 (n=19), mixed 0.805 (n=9). These broader splits are dominated by non-safe added legs.

Where adding legs destroyed the multiplier: dec03 PCa (47.6x) + 0.88 leg -> 41.7x; PCa + 0.89 leg -> 43.5x; nov29 B_m62_t1000 (357.1x) + 0.69 same-game leg -> 333.3x. All three added legs were below 90c.

Confidence: low-to-medium that 92-99c legs pass through fully (6 pairs, 4 sessions, no cross-sport). Medium that sub-90c additions are haircut harder.

## Q4. Which 92-99c legs give the most multiplier per bust

`log_mult_per_bust` = ln(1 / mean ask) / bust rate. Higher is better. Legs with zero misses are not ranked.

### Forward tracker, last pre-tip snapshot, 9,664 graded 92-99c legs, 934 games

Overall: mean ask 0.9547, hit 93.45% [92.80, 94.13], bust 6.55%, hit minus ask -2.02 pts [-2.68, -1.33], EV after fee -2.42% [-3.11%, -1.70%].

| type | n | games | mean ask | theo lift | bust | log mult per bust | EV after fee [CI] |
|---|---|---|---|---|---|---|---|
| NCAAB moneyline YES | 142 | 142 | 0.969 | 1.032 | 2.8% | 1.128 | +0.05% [-2.9, +2.4] |
| NCAAB spread YES | 509 | 189 | 0.969 | 1.032 | 3.1% | 1.011 | -0.2% [-3.0, +1.9] |
| NBA rebounds YES | 289 | 100 | 0.940 | 1.064 | 6.9% | 0.895 | -1.3% [-4.6, +1.7] |
| NBA threes NO | 686 | 109 | 0.948 | 1.055 | 6.6% | 0.821 | -1.7% [-3.8, +0.3] |
| NCAAB total NO | 1246 | 585 | 0.950 | 1.052 | 6.7% | 0.758 | -2.2% [-4.9, +0.2] |
| NBA assists NO | 549 | 109 | 0.953 | 1.049 | 6.4% | 0.756 | -2.1% [-4.3, +0.1] |
| NBA points NO | 571 | 108 | 0.946 | 1.058 | 7.5% | 0.744 | -2.5% [-5.0, -0.3] |
| NCAAB spread NO | 2913 | 705 | 0.967 | 1.034 | 4.7% | 0.718 | -1.7% [-2.7, -0.7] |
| NCAAB total YES | 1331 | 683 | 0.948 | 1.055 | 7.9% | 0.684 | -3.1% [-5.5, -1.1] |
| NBA assists YES | 225 | 105 | 0.948 | 1.055 | 8.0% | 0.668 | -3.3% [-7.2, +0.2] |
| NBA rebounds NO | 604 | 109 | 0.950 | 1.052 | 8.3% | 0.617 | -3.8% [-7.1, -1.0] |
| NHL points NO | 397 | 94 | 0.939 | 1.065 | 10.6% | 0.599 | -5.1% [-8.6, -1.9] |
| NBA points YES | 94 | 65 | 0.933 | 1.072 | 13.8% | 0.505 | -8.0% [-15.4, -1.2] |
| NBA threes YES | 96 | 63 | 0.932 | 1.073 | 14.6% | 0.484 | -8.8% [-16.5, -1.3] |
| NHL points YES | 12 | 7 | 0.979 | 1.021 | 66.7% | 0.032 | -65.9% |

By ask band: 0.92-0.95 bust 8.2%, lift 1.075, log mult per bust 0.884; 0.95-0.97 bust 7.2%, 0.638; 0.97-0.99 bust 4.4%, 0.435. In the tracker, 92-95c legs give more log-multiplier per bust than 97-99c legs, but every band is negative EV after fee.

### Placed combo legs, 2,162 graded 92-99c legs, 430 games

Overall: mean ask 0.940, hit 92.88%, bust 7.12%, EV after fee -1.62% [-2.94%, -0.31%].

- **PROT vs REG:** PROT n=210, bust 11.4%, log mult per bust 0.532, EV after fee -6.35% [-11.4%, -0.9%]. REG n=1,952, bust 6.7%, 0.930, EV -1.11% [-2.5%, +0.1%]. PROT is worse.
- **YES vs NO:** YES n=821, bust 8.8%, 0.714, EV -3.31% [-5.9%, -1.1%]. NO n=1,341, bust 6.1%, 1.004, EV -0.58% [-2.3%, +1.0%].
- Placed types with n >= 20 and misses, best: NBA threes YES PROT n=31 bust 3.2% (2.142); NCAAB spread NO n=82 bust 4.9% (1.386); NHL points NO n=97 bust 5.2% (1.324); NBA rebounds NO n=157 bust 5.1% (1.221); NBA points NO n=180 bust 5.6% (1.200); NBA rebounds YES n=232 bust 5.2% (1.166).
- Placed types with n >= 20, worst: NBA points YES PROT n=29 bust 24.1% (0.293); NBA assists YES PROT n=41 bust 14.6% (0.377); NCAAB total YES n=67 bust 16.4% (0.422).
- Zero-miss small groups (NBA spread NO n=12, NBA total NO n=11, NFL rush yds NO n=24, NCAAB spread YES n=10) look perfect but are too small to rank.
- Placed ask bands: 0.92-0.95 bust 8.5% (0.856); 0.95-0.97 bust 3.9% (1.200); 0.97-0.99 bust 4.0% (0.585). This disagrees with the tracker on 0.95-0.97, so the band ranking is not stable.

Conflicts to note: NHL points NO is a trap in the tracker (bust 10.6%, n=397) but fine in placed legs (bust 5.2%, n=97). NBA rebounds NO is weak in the tracker (bust 8.3%) but good in placed legs (bust 5.1%). Selection differs between the two sources. Do not treat either as settled.

Audit leg-grade cross-check (n=850, overlaps 839 placed legs): bust 7.5%, consistent with placed legs overall.

## Rules for using 92-99c legs

1. The haircut depends on the posted multiple. Keep the ticket's posted multiple in the range where makers pay near fair: below 25x, median all-in fill/fair 0.959. At 1000x+ it is 0.283.
2. Adding 92-99c legs kept about 100% of their theoretical lift in the observed pairs, and never lowered the realized multiplier. Adding legs under 90c kept only about 81-87% and sometimes cut the multiplier. Prefer 92-99c over 85-90c add-ons. Low confidence (6 pairs).
3. Same-game vs cross-game made no clear difference for 92-99c legs (0.991 vs 1.017, tiny n). Cross-sport is unmeasured.
4. Pick legs by bust rate, not just price. Prefer NCAAB moneyline YES and NCAAB spread YES (bust about 3%). Avoid NBA points YES, NBA threes YES, NHL points YES, PROT legs, and YES-side legs in general.
5. Even the best 92-99c types are about break-even after fee as standalone legs. Their value is multiplier, and each one adds its bust risk to the whole ticket. A ticket with k such legs survives with roughly the product of their hit rates.
6. Take the best quote in the RFQ, not the first: the best beat the second-best by a median 12%, and the first in time was best only 44% of the time. Re-asking the same ticket later rarely helped (2 of 27).
7. Near tick cliffs, one tick matters: about 9% of the multiplier at 100x and at 1000x, 20% at 2500x.

## Limits

- Q3 rests on 6 deduplicated 92-99c nested pairs from 4 sessions, with no cross-sport pair.
- Quote counts are not distinct makers.
- Placed-leg groups are selected by our own ticket construction; the forward tracker is broader but covers a different mix.
- Fill/fair uses posted side asks as fair; 243 of 266 fills with leg asks have posted within 2% of the product of side asks.
