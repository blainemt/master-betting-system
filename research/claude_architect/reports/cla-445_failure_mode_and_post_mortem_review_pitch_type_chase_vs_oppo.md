# CLA-445: Failure-mode and post-mortem review — pitch-type chase vs opponent O-swing % (MLB-02)

Written 2026-12-27, 22:29 to about 22:50 PT, by Claude Architect worker 7. Research, spec and prototype only. Nothing here changes a live ticket, a Dabble slip or model code. MLB is out of season; the first slate any proposal here could touch is Opening Day 2027, and only after Blaine signs off.

Labels: **[M]** measured in this session, **[P]** taken from an earlier brief, **[H]** judgement or hypothesis, **[U]** could not be verified.

## 1. Bottom line

1. **No placed ticket has ever lost because of a strikeout leg, because none was ever placed [M].** The whole real-money MLB record is one Kalshi combo: 9 moneyline legs on 2026-09-23, stake $0.99, about 100x, 6 of 9 hit, lost $0.99. It had no strikeout leg, no pre-bet ask and no model probability on any leg. Dabble ledgers hold no MLB leg. A post-mortem of chase on *placed* tickets is therefore empty. The review below runs on the 2026 graded market legs instead: 2,037 one-per-starter YES strikeout floors and 3,944 NO ceilings, all real Kalshi quotes.
2. **Chase explains none of the floor misses [M].** Misses fall across the chase tags in the same proportions as the legs: low-chase floors are 22.9% of legs and 21.6% of misses, high-chase 46.4% and 46.9%. Miss rates are 7.5% (low), 8.3% (middle) and 8.0% (high).
3. **Every chase veto that was tried lowers ticket hit rates [M].** Vetoing low-chase floors (the catalog's own hypothesis) and replacing them with the next floor by ask cut the two-floor all-hit rate from 88.7–89.9% to 86.9–87.5%, and the three-floor rate by 1.3–1.9 points. Putting the best-looking cell first cut it too. Ranking by ask stays best. On a $5 ticket priced fairly, the low-chase veto costs about $0.08 to $0.13 of expected value per ticket.
4. **Only one cell holds up, and it points the opposite way from the hypothesis [M].** When the starter and the opposing lineup are both below the as-of chase centre ("BB", 9% of starts), strikeouts run *above* the market on both sides of the ladder: floors +3.8 points (SE 1.8), NO ceilings −3.2 (SE 1.4), and every YES price band +2.0 to +4.0. In a month-by-month walk-forward it has not held up. The prior-month z reaches 2 only from August, and after that the two test months gave +1.5 points (SE 2.6). A tilt fitted on prior months changed Brier by −2.4 × 10⁻⁴ (SE 12.1 × 10⁻⁴). It stays in shadow as lead L1. Ticket rules do not change.
5. **The real failure modes are structural, not chase [M].** (a) Warm-up NO ceilings, from the first days of the season, hit 85.9% against a 94.1c mid. This confirms the standing ban on player NO ceilings. (b) Protected-eligible floors at 96c+ are scarce: 184 in a season, 9 misses, with tags spread 3 high / 5 middle / 1 low. (c) The only placed MLB ticket has no pre-bet snapshot, yet the loss autopsy labelled its three misses `model_market_disagreement` with no model or price to disagree. That label is unsupported.

### 1.1 Fixes, ranked by impact on winning legs

| # | Fix | Effect in the 2026 replay | Type |
|---|---|---|---|
| X1 | Keep chase out of selection, ranking, vetoes and tilts (`chase_action = "none"`) | Avoids a 1.3–2.4 point all-hit loss per two- or three-floor block (§6) | Confirm CLA-351 R1 |
| X2 | Keep the ban on player NO ceilings, with a hard warm-up veto for MLB strikeout ceilings before 150 season starts | Warm-up ceilings 85.9% vs 94.1c mid (78 legs, z −2.1); ceilings overall −0.7 vs mid | Confirm standing order; audit flag |
| X3 | Loss autopsy: emit `NO_PREBET_SNAPSHOT`, not `model_market_disagreement`, when a missed leg has neither ask nor model probability | 3 of 3 MLB missed-leg rows are mislabelled | Pipeline fix (spec only) |
| X4 | Pre-bet audit: block any MLB leg on a live ticket that has no recorded side ask in the immutable snapshot | The only placed MLB ticket could not be reconstructed | Standing order restated for MLB |
| X5 | Log the shadow post-mortem row (§10) for every 2027 strikeout leg, tagged with the chase cell, so L1 gets a clean forward test | Gives the forward sample for L1 in about two seasons | Shadow |
| X6 | No change for Dabble: at most 2 MLB strikeout floors per 16-leg slip, at 93c+ equivalent, picked by ask | 93c+ floors hit 93.0% vs 92.9c mid, Brier 0.0653 | Confirm CLA-351 R6/R9 |

Standing rules are unchanged. Protected Picks stay on for every Kalshi parlay. `*PROT` stays mandatory on every YES player prop, at 96c or more. Dabble slips are exactly 16 legs. If a safer rung is at its exposure cap, switch to another starter rather than moving to a tighter rung. Stakes are in dollars.

## 2. Scope, inputs and method

**Scope.** MLB only: MLB-02 is a pitching statistic, and the other five core sports have no chase analogue. No soccer, tennis or UFC.

**Inputs [M].**

| File | Rows | Use |
|---|---|---|
| `data/real_kalshi_combos.jsonl` | 1 combo with MLB legs (fill, settlement, `leg_grades` rows) | Placed-ticket post-mortem |
| `research/loss_autopsy/counterfactuals_all.jsonl` | 3 MLB missed-leg rows | Autopsy audit |
| `CLA-256_scripts/shadow_legs_twin_2026.jsonl` | 28,034 real 2026 Kalshi strikeout legs, pre-game quotes, as-of chase features | Ladder, walk-forward, realised-K bounds |
| `CLA-351_scripts/starters351.jsonl` | 4,423 starter-games: safest 90c+ floor and NO ceiling per starter | Floor and ceiling counterfactuals |
| `CLA-445_scripts/st445.jsonl` | 4,423 | Built here: `starters351` + realised-K bounds, month, half, sign cell |

Searched and empty for MLB [M]: `research/loss_autopsy/` other than the rows above, `data/real_bets/`, and the Dabble graded-leg sources (the Dabble data on disk starts after the MLB season).

**No database was opened. No network call was made. No result from a game on or after 2026-12-27 was read.** The tools were inline `jq` only (every `python3` form was refused in this runner). Programs are saved verbatim in `CLA-445_scripts/README.md`.

**Definitions** (unchanged from CLA-166 §3 and CLA-351 §3 [P]).

```
f_pch  = as-of centred log-odds deviation of the chase rate the starter induces (prior 400 out-of-zone pitches)
f_och  = as-of centred log-odds deviation of the chase rate the opposing team gives (prior 1,500)
ch_sum = f_pch + f_och                        "chase match"
ch_cls = warmup (< 150 earlier season starts) | lo (<= lower as-of third) | hi (> upper third) | mid
dp     = sign cell: first letter starter, second opponent; A = above centre, B = below
floor  = YES strikeout rung with pre-game ask >= 0.90; safest floor = starter's lowest such rung
ceiling= NO strikeout rung with NO ask (1 - YES bid) >= 0.90; safest = starter's highest such rung
resid  = y - mid_pre    (y = 1 if the leg won; on ceilings y is the NO outcome)
SE     = clustered by slate date: sqrt(sum_d (sum of resid on date d)^2) / n
```

**Chronology.** Chase features and tags use only earlier dates of the same season. Quotes are pre-game. Counterfactual vetoes use the as-of tag. The walk-forward passes (§8) fit on months before the test month only.

**Power.** With 2,037 floors, a high-minus-low contrast has an SE of about 1.5 points. An effect under about 3 points per season cannot be told apart from zero.

## 3. Placed-ticket post-mortem (the only real MLB money)

| Field | Value |
|---|---|
| Ticket | `KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`, backfilled 2026-12-01 from a Sep 24 pull |
| Legs | 9 × `KXMLBGAME` YES (MIL, NYY, BOS, ATL, CHC, AZ, LAA, SEA, LAD), all 2026-09-23 |
| Result | 6 hit, 3 missed (CHC lost 2–3 to MIA, LAA lost 3–7 to ATH, LAD lost 1–5 to SD) |
| Stake and payout | $0.9945 stake, $100 maximum payout, P&L −$0.99 |
| Pre-bet fields | `side_ask`, `model_p`, `p_cal` all null on all 9 legs |

**What can be said [M/H].** A $100 payout on a $0.99 stake prices the 9-leg all-hit at about 1%. That implies a geometric-mean leg price near 60c and about 5.4 expected hits; 6 hit [H: assumes the combo was priced near the product of leg prices]. The ticket did not fail on leg accuracy. It failed on its structure: nine coin-flip-sized legs. No pitcher prop was on it, so chase has nothing to explain here.

**What cannot be said [U].** No starter can be matched to these games. The strikeout leg file carries `game_pk` and pitcher id but no team codes, and no 2026 schedule is on disk. Without pre-bet asks, neither the price-implied hit rate nor the autopsy's "disagreement" can be checked.

**Autopsy defect [M].** All three missed-leg rows in `counterfactuals_all.jsonl` carry `root_cause = "model_market_disagreement"`, `sub_tags = ["unmodeled"]` and `opposite_price_source = "unavailable"`. A disagreement label needs both a model and a price, and this ticket had neither. Fix X3: when `side_ask` and `model_p` are both null, emit `NO_PREBET_SNAPSHOT` and exclude the row from root-cause tallies.

## 4. Failure-mode taxonomy on the graded 2026 legs

Stage S (§10) writes one shadow post-mortem row per starter floor and per starter ceiling (5,981 rows) and attributes every miss.

### 4.1 Miss attribution [M]

| Leg kind | Attribution | Misses | Share of misses | Share of legs in that tag | Miss rate in tag |
|---|---|---|---|---|---|
| Floor (YES) | `MISS_CHASE_CONSISTENT` (low tag) | 35 | 21.6% | 22.9% | 7.5% |
| Floor | `MISS_CHASE_CONTRARY` (high tag) | 76 | 46.9% | 46.4% | 8.0% |
| Floor | `MISS_CHASE_NEUTRAL` (middle) | 51 | 31.5% | 30.1% | 8.3% |
| Floor | `MISS_TAG_WARMUP` | 0 | 0% | 0.5% | 0% (11 legs) |
| Ceiling (NO) | `MISS_CHASE_CONSISTENT` (high tag) | 104 | 39.5% | 43.5% | 6.1% |
| Ceiling | `MISS_CHASE_CONTRARY` (low tag) | 60 | 22.8% | 24.4% | 6.2% |
| Ceiling | `MISS_CHASE_NEUTRAL` | 88 | 33.5% | 30.1% | 7.4% |
| Ceiling | `MISS_TAG_WARMUP` | 11 | 4.2% | 2.0% | 14.1% |

"Consistent" means the miss is what the chase hypothesis predicts: a floor missing against a low-chase match, or a ceiling missing against a high-chase match. Consistent misses run at their leg share (21.6% vs 22.9%; 39.5% vs 43.5%). Chase adds no information about which legs miss. The only miss rate that stands out is warm-up ceilings, at twice the base rate.

### 4.2 Miss depth is not observable [M]

The safest floor is the lowest rung Kalshi lists, so a floor miss tells us only that K was below that rung. Only 4 of 162 floor misses have an exact K. The safest ceiling is the top listed rung, so a ceiling miss tells us only that K reached that rung. Its `miss_margin` is a lower bound of 1 on all 263. Telling an early-exit blow-up from a one-strikeout near-miss needs a 2026 box line per start (K, outs, pitch count). That line is not on disk, so the taxonomy cannot split misses by mechanism. **Data gap G1:** a per-start 2026 box table (MLB Stats API boxscore, free) is the single most useful addition for any MLB pitcher-leg post-mortem.

## 5. Two-sided leg counterfactuals (missed legs vs passed winners)

Each veto removes legs. "Rescued" counts the misses it removes; "winners lost" counts the winners it removes. A veto only helps if the vetoed set hits *below its own mid*. If it hits above, the veto throws away fairly priced or underpriced legs.

### 5.1 Floors (YES, 2,037 legs: 92.0% hit vs 91.5c mid, +0.6, SE 0.6) [M]

| Veto | Vetoed n | Rescued misses | Winners lost | Vetoed hit vs mid | Resid (SE) | H1 resid | H2 resid | Kept hit |
|---|---|---|---|---|---|---|---|---|
| V1 low tag (hypothesis) | 467 | 35 | 432 | 92.5 vs 91.3 | +1.2 (1.1) | −0.2 | +2.5 | 91.9 |
| V2 opponent below centre (hypothesis) | 570 | 38 | 532 | 93.3 vs 91.5 | +1.8 (1.1) | +2.8 | +0.7 | 91.5 |
| V3 starter below centre (hypothesis) | 652 | 51 | 601 | 92.2 vs 91.2 | +1.0 (0.9) | +0.2 | +1.7 | 92.0 |
| V4 high tag (reverse) | 945 | 76 | 869 | 92.0 vs 91.6 | +0.4 (0.9) | +1.2 | −0.3 | 92.1 |
| V5 both below (BB) | 185 | 9 | 176 | 95.1 vs 91.3 | +3.8 (1.8) | +4.2 | +3.3 | 91.7 |
| V6 both above (AA) | 1,000 | 82 | 918 | 91.8 vs 91.6 | +0.2 (0.9) | +1.4 | −0.6 | 92.3 |
| V7 warm-up | 11 | 0 | 11 | 100 vs 91.5 | — | — | — | 92.0 |

Every hypothesis-direction veto (V1–V3) removes legs that hit *at or above* their mid. The best kept hit rate is V6 (92.3%), against 92.0% for all floors. That 0.3-point difference costs half the supply and flips sign between halves (+1.4 / −0.6).

### 5.2 NO ceilings (3,944 legs: 93.3% hit vs 94.0c NO mid, −0.7, SE 0.4) [M]

| Veto | Vetoed n | Rescued misses | Winners lost | Vetoed hit vs mid | Resid (SE) | H1 | H2 |
|---|---|---|---|---|---|---|---|
| V1 low tag | 964 | 60 | 904 | 93.8 vs 93.9 | −0.2 (0.8) | +0.7 | −1.2 |
| V2 opponent below | 1,089 | 81 | 1,008 | 92.6 vs 94.0 | −1.5 (0.7) | −1.4 | −1.6 |
| V3 starter below | 1,423 | 101 | 1,322 | 92.9 vs 93.9 | −1.0 (0.7) | −1.2 | −0.8 |
| V4 high tag (hypothesis) | 1,715 | 104 | 1,611 | 93.9 vs 94.1 | −0.1 (0.5) | −0.6 | +0.3 |
| V5 both below | 395 | 36 | 359 | 90.9 vs 94.1 | −3.2 (1.4) | −3.1 | −3.2 |
| V6 both above (hypothesis) | 1,827 | 117 | 1,710 | 93.6 vs 94.1 | −0.5 (0.5) | −0.4 | −0.5 |
| V7 warm-up | 78 | 11 | 67 | 85.9 vs 94.1 | −8.2 (3.9) | −8.2 | — |

The chase hypothesis predicts that NO ceilings fail against high-chase matches (V4, V6). They don't. Ceilings instead fail most where chase is *low* on both sides (V5) and early in the season (V7). NO ceilings are banned from live tickets anyway, so these rows confirm the ban (X2) and add nothing to selection.

### 5.3 Coherence of the BB cell across the ladder [M]

The BB floor (+3.8) and BB ceiling (−3.2 on the NO side) describe the same thing: more strikeouts than the market priced. The full ladder agrees in every YES price band:

| YES mid band | All legs n, resid (SE) | BB n, resid (SE) | AA n, resid (SE) | High tag | Low tag |
|---|---|---|---|---|---|
| 0.02–0.15 (right tail) | 7,021, +0.7 (0.4) | 673, **+2.8 (1.5)** | 3,343, +0.1 (0.6) | +0.2 (0.6) | +1.1 (0.9) |
| 0.15–0.35 | 5,880, +0.7 (0.7) | 568, **+4.0 (2.1)** | 2,778, +0.6 (1.0) | 0.0 (1.0) | +0.9 (1.2) |
| 0.35–0.65 | 6,841, −0.6 (0.7) | 671, +3.2 (2.5) | 3,217, −1.0 (1.0) | −0.6 (1.1) | +1.0 (1.5) |
| 0.65–0.90 | 6,135, −0.2 (0.6) | 547, **+3.3 (1.8)** | 3,014, −1.2 (0.9) | −1.1 (0.9) | +1.8 (1.1) |
| 0.90+ | 1,618, +0.7 (0.6) | 135, +2.0 (2.0) | 808, +0.9 (0.9) | +0.7 (0.9) | −0.2 (1.3) |

Rungs of one starter share an outcome path, so the five BB bands are not five independent confirmations. Clustering by date absorbs that in each SE but not across rows. Read the table as one finding: in BB matchups the K distribution sat about 3 points of probability to the right of the market at every rung. A mechanism is plausible [H]: zone-pounding starters against patient lineups give deeper counts and more called third strikes, and an O-swing-based model reads that matchup as low-K. The data here cannot test that mechanism. The direction is the reverse of the catalog's hypothesis.

## 6. Ticket-level counterfactuals (replacement included)

Each slate's one-per-starter floors are sorted by ask (whole-cent ties broken by pitcher id, both directions). The top k form a block, as a Kalshi ticket's MLB floor slice would. Each rule vetoes or re-ranks, and the next floor by ask replaces any removed leg. A slate is scored only when both baseline and rule fill k legs.

| k | Rule | Slates | Changed | Base all-hit (tb+ / tb−) | Rule all-hit (tb+ / tb−) | Rule Π mid | Base Π ask | Rule Π ask |
|---|---|---|---|---|---|---|---|---|
| 2 | Baseline (by ask) | 172 | 0 | 88.4 / 89.5 | — | 87.5 | 90.4 | 90.4 |
| 2 | F1 veto low tag | 168 | 55 / 65 | 88.7 / 89.9 | 86.9 / 87.5 | 87.2 | 90.5 | 89.9 |
| 2 | F2 veto opponent below | 163 | 77 / 84 | 88.3 / 89.6 | 88.3 / 89.0 | 87.0 | 90.5 | 89.7 |
| 2 | F3 BB first, then ask | 172 | 96 / 93 | 88.4 / 89.5 | 87.2 / 87.2 | 85.6 | 90.4 | 88.1 |
| 2 | F4 veto AA | 161 | 126 / 121 | 88.2 / 89.4 | 86.3 / 85.7 | 86.4 | 90.6 | 89.0 |
| 2 | F5 veto high tag | 163 | 120 / 113 | 88.3 / 89.6 | 89.0 / 89.6 | 86.4 | 90.6 | 89.0 |
| 3 | Baseline | 165 | 0 | 82.4 / 84.2 | — | 81.3 | 85.2 | 85.2 |
| 3 | F1 veto low tag | 161 | 74 / 86 | 82.0 / 83.9 | 80.7 / 82.0 | 80.8 | 85.3 | 84.5 |
| 3 | F2 veto opponent below | 156 | 93 / 102 | 82.1 / 84.0 | 81.4 / 83.3 | 80.4 | 85.3 | 84.1 |
| 3 | F3 BB first | 165 | 90 / 83 | 82.4 / 84.2 | 81.2 / 84.2 | 79.5 | 85.2 | 83.1 |
| 3 | F4 veto AA | 150 | 129 / 129 | 84.0 / 86.0 | 80.0 / 81.3 | 79.4 | 85.5 | 82.8 |
| 3 | F5 veto high tag | 147 | 124 / 121 | 83.7 / 85.7 | 79.6 / 78.2 | 79.5 | 85.5 | 83.0 |

**Reading [M].**
- No rule raises the all-hit rate beyond the tie-break range. F5 at k = 2 ties (89.0/89.6 against 88.3/89.6) and loses 4.1 to 7.5 points at k = 3.
- The catalog's veto (F1) loses 1.8 to 2.4 points at k = 2 and 1.3 to 1.9 at k = 3. Relative to the block, that is a 1.6–2.7% cut in the ticket's win probability. On a $5 ticket priced fairly, that is about $0.08 to $0.13 of expected value per ticket, before fees.
- F3 (BB first) has the best price match: realised 87.2% against a 88.1% product of asks, so the multiplier pays close to fair. It still lowers the hit rate, because BB floors sit at lower asks. The brief ranks true leg hit probability first, so F3 is rejected for live use. It stays as the shadow measure for L1.
- Look only at the slates where a rule changed the block. In 19 of 20 rule × k × tie-break combinations, the rule won fewer of those blocks than the baseline or tied. Examples: F1 at k = 2, 45 vs 48 and 52 vs 56; F4 at k = 3, 103 vs 109 and 104 vs 111. The one exception is F5 at k = 2 with the ascending tie-break: 107 against 106.

## 7. Protected-eligible floors (96c+): where *PROT YES legs would come from

Only floors at 96c or more may anchor a Kalshi ticket as `*PROT` YES legs. No MLB Protected quote is on disk, so the plain-series ask stands in for it (CLA-351 trap 6) [P].

| Tag | n | Misses | Hit | Mid |
|---|---|---|---|---|
| High | 97 | 3 | 96.9% | 94.6 |
| Middle | 49 | 5 | 89.8% | 94.3 |
| Low | 38 | 1 | 97.4% | 94.5 |
| All | 184 | 9 | 95.1% | 94.5 |

All 9 misses were quoted at 96–97c, on dates from May 24 to Sep 8, with no clustering. A low-tag veto would have rescued 1 miss and cost 37 winners; a high-tag veto would have rescued 3 and cost 94. The middle-tag shortfall (−4.5, n 49, SE about 4.3) is noise, and it is not monotone in chase. Supply is the binding fact: about one 96c+ floor per slate and none on 90 of 184 dates [P]. MLB strikeout floors cannot be a protected anchor family, and chase cannot change that.

## 8. Calibration, Brier and walk-forward

### 8.1 Calibration by class [M/P]

| Set | n | Hit | Mid | Brier of mid |
|---|---|---|---|---|
| Floors, all 90c+ | 2,037 | 92.0% | 91.5 | 0.0730 [P] |
| Floors 93c+ (Dabble-eligible), non-warm-up | 996 | 93.0% | 92.9 | 0.0653 |
| … high tag | 491 | 92.9% | 93.0 | 0.0661 |
| … middle tag | 300 | 92.3% | 92.8 | 0.0710 |
| … low tag | 205 | 94.1% | 92.9 | 0.0551 |
| … BB cell | 85 | 95.3% | 92.8 | 0.0450 |
| NO ceilings, all | 3,944 | 93.3% | 94.0 | — |

### 8.2 Month table [M]

| Month | Floors n | Floor hit vs mid | Resid (SE) | BB floor resid | Ceilings n | Ceiling hit vs NO mid | Resid (SE) | BB ceiling resid |
|---|---|---|---|---|---|---|---|---|
| Mar (warm-up) | 11 | 100 vs 91.5 | — | — | 63 | 84.1 vs 94.1 | −9.9 (4.8) | — |
| Apr | 187 | 93.6 vs 91.2 | +2.4 (1.7) | +5.4 | 585 | 94.4 vs 94.6 | −0.3 (1.0) | −0.7 |
| May | 305 | 90.2 vs 91.5 | −1.3 (2.2) | +1.6 | 706 | 93.3 vs 94.5 | −1.1 (0.8) | −0.8 |
| Jun | 426 | 93.7 vs 91.6 | +2.1 (1.2) | +5.4 | 679 | 94.3 vs 93.9 | +0.4 (1.0) | −7.7 |
| Jul | 400 | 92.0 vs 91.6 | +0.4 (1.2) | +9.5 | 648 | 93.1 vs 93.7 | −0.7 (0.8) | −5.3 |
| Aug | 424 | 92.9 vs 91.4 | +1.5 (1.3) | +3.8 | 731 | 93.2 vs 93.7 | −0.6 (1.0) | −2.6 |
| Sep | 284 | 89.1 vs 91.5 | −2.4 (1.8) | −3.5 | 532 | 92.7 vs 93.5 | −0.9 (1.1) | −1.9 |

The March ceiling row is the warm-up failure (X2). September floors at −2.4 (SE 1.8) are the weakest month. A watch item [H]: late-season workload management and expanded rosters plausibly shorten starts. It is not a rule at z −1.3.

### 8.3 Walk-forward of the BB lead (full ladder, YES legs with mid 0.02+ and width ≤ 5c) [M]

| Test month | Prior-months resid (SE, z) | Adopt at prior z ≥ 2? | Test n | Test resid (SE) | Tilt b (fitted on prior) | Brier mid → tilt |
|---|---|---|---|---|---|---|
| Apr | — | no | 606 | +3.1 (2.9) | — | — |
| May | +3.1 (2.9, 1.07) | no | 604 | −0.5 (3.2) | 0.189 | 0.16414 → 0.16589 |
| Jun | +1.3 (2.2, 0.61) | no | 404 | +11.3 (4.5) | 0.082 | 0.18563 → 0.18269 |
| Jul | +3.8 (2.0, 1.94) | no | 300 | +4.0 (4.0) | 0.236 | 0.16049 → 0.15917 |
| Aug | +3.8 (1.8, 2.17) | yes | 338 | +3.2 (3.6) | 0.239 | 0.15270 → 0.15118 |
| Sep | +3.7 (1.6, 2.34) | yes | 342 | −0.2 (3.7) | 0.233 | 0.16817 → 0.16981 |

- After adoption (Aug + Sep, 680 legs) the forward residual is +1.5 (SE about 2.6). Most of the in-sample signal is June, before the rule could have been adopted.
- Pooled walk-forward Brier change across the five test months is −2.41 × 10⁻⁴ (date-clustered SE 12.14 × 10⁻⁴; 1,988 legs). On 90c+ floors only it is +0.41 × 10⁻⁴ (SE 7.13; 106 legs). **Null.**
- Verdict: L1 stays a shadow lead with no tilt. Its 2026 evidence is spent (CLA-166, 256, 351 and this brief all read it). Only 2027 can test it.

## 9. Impact by objective

| Objective | Chase effect found | Action |
|---|---|---|
| Protected star floors (`*PROT` YES 96c+) | None. 9 misses of 184, spread across tags | X1. Strikeout floors stay a supplementary family at most |
| Right-tail breakouts (YES at 2–35c) | Tags null (high +0.2/0.0, low +1.1/+0.9). BB +2.8/+4.0, already counted in L1 | No chase input to right-tail picks (CLA-351 R10) |
| Extreme tail-total and spread boosters | Not tested: no MLB game-total legs were placed, and chase is a pitcher-batter stat. CLA-166/256 found no game-level signal [P] | None |
| Dabble 16-leg accuracy | 93c+ floors: 93.0% vs 92.9 mid. Low tag +1.2 (1.5), BB +2.5 (2.3), not significant. With at most 2 MLB legs per slip, even a true +1.2 would change slip all-hit by about 2.6% relative | X6; rank by ask |
| Combo multiplier efficiency | Baseline blocks realise 88.4–89.5% against a 90.4% product of asks, so asks overstate by 0.9–2.0 points. Product of mids (87.5) is the honest price [P] | Price MLB floor blocks at the product of mids (CLA-351 R8) |
| Pre-bet and post-mortem auditing | The only placed MLB ticket has no pre-bet asks; the autopsy mislabels its misses | X3, X4, shadow row (§10) |

## 10. Shadow output and prototype

### 10.1 Schema `cla445.mlb02.postmortem.v1` (one row per starter floor and per starter ceiling)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla445.mlb02.postmortem.v1"` |
| `slate_date`, `game_pk`, `pitcher_id` | str, int, int | Keys. Group by all three (CLA-256 trap: one matchup can appear on two dates) |
| `leg_kind` | `FLOOR` \| `CEILING` | Safest 90c+ YES floor or safest 90c+ NO ceiling |
| `side`, `rung` | str, int | `yes`/`no`; strikeout threshold |
| `ask_pre`, `mid_pre` | float | Last pre-game quote, dollar fraction, on the leg's side |
| `y`, `resid` | int, float | 1 = leg won; `y − mid_pre` |
| `ch_sum`, `f_pch`, `f_och`, `ch_cls`, `dp_cell` | | As-of chase features, tag, sign cell (§2) |
| `k_lo`, `k_hi`, `depth_observed`, `miss_margin` | int, int, bool, int\|null | Realised-K bounds from the ladder. `miss_margin` is exact on floors only when `depth_observed`; on ceilings it is a lower bound |
| `attribution` | enum | `HIT`, `MISS_CHASE_CONSISTENT`, `MISS_CHASE_CONTRARY`, `MISS_CHASE_NEUTRAL`, `MISS_TAG_WARMUP` (2027 adds `NO_PREBET_SNAPSHOT`) |
| `would_veto` | object of bool | V1–V6 flags for the two-sided ledger |
| `policy` | object | `chase_action` (always `"none"`), `prot_eligible` (floor and ask ≥ 0.96), `dabble_eligible` (floor and ask ≥ 0.93), `ceiling_banned` |

The 2026 file `CLA-445_scripts/shadow_postmortem_2026.jsonl` (5,981 rows) was produced by the jq stage S in the README.

### 10.2 Pseudocode for the 2027 nightly post-mortem

```
for each settled MLB strikeout leg L (and each placed ticket leg with an MLB ticker):
    snap = immutable pre-bet snapshot for L
    if snap.ask is null and snap.model_p is null:
        attribution = NO_PREBET_SNAPSHOT; exclude from root-cause tallies; raise AUDIT_MLB_NO_SNAPSHOT
    st = as-of starter row (chase features from dates < slate_date only)
    write shadow row (schema above), policy.chase_action = "none"
nightly:
    P2 ledger: for each veto V, vetoed resid with date-clustered SE, rescued misses, winners lost
    P3 replay: top-k-by-ask blocks with and without V, both tie-breaks
    L1 tracker: cumulative BB floor resid, ceiling resid, ladder resid (2027 only)
    warm-up monitor: ceilings with ch_cls == warmup -> must be absent from every ticket and slip
```

### 10.3 Prototype Python

`CLA-445_scripts/mlb02_postmortem.py` ports stage S, the P2 ledger and the P3 replay. **It was not executed** (python3 refused in this runner). Before use, run it on `st445.jsonl` and check it against `shadow_postmortem_2026.jsonl` and the `res_p2`/`res_p3` files.

## 11. Promotion criteria

Nothing from this brief is proposed for promotion. The bar for L1 (or any chase rule) to reach a live ticket:

1. **Forward data only:** 2027 regular season, from the first slate after the warm-up tag clears. The second half of 2027 stays an untouched holdout until the first half passes.
2. **Leg level:** BB floors forward t ≥ 3.0 on at least 350 one-per-starter floors, same sign in both halves, and BB ceilings with the matching sign (strikeouts above market).
3. **Calibration:** walk-forward tilt Brier improvement with date-clustered z ≥ 2 on floors at 90c+, not just on the whole ladder.
4. **Ticket level:** the P3 replay on forward slates must raise the k = 2 and k = 3 all-hit rate under both tie-breaks. A better residual at a lower ask does not count, because the brief ranks hit probability first.
5. **Ledger:** every version tested is counted in the multiple-testing ledger. Blaine sees the result and says yes before any wiring.

## 12. Multiple-testing ledger (this session)

About 140 cells were read: 7 vetoes × 2 leg kinds × 3 splits (42), 6 rules × 2 k × 2 tie-breaks (24), 5 bands × 5 groups (25), 6 walk-forward months, 5 tilt folds, 7 months × 5 columns (35), plus the 96c and 93c tables. At |z| ≥ 2 by chance, about 7 are expected. Cells at |z| ≥ 2:
- BB floors +3.8 (z 2.1) and BB ceilings −3.2 (z 2.3): the same lead L1, first read in CLA-351.
- Warm-up ceilings −8.2 (z 2.1): known since CLA-256.
- Opponent-below ceilings −1.5 (z 2.1): overlaps BB.
- June BB ladder +11.3 (z 2.5): a single month.

**None is new independent evidence.** Earlier reads of the same 2026 legs: CLA-166 (seven models, five markets, three folds), CLA-256 (five folds, thirds), CLA-351 (about 80 cells). The 2026 season is spent for MLB-02.

## 13. Reproduction and caveats

- Every number labelled [M] comes from the inline jq programs saved verbatim in `CLA-445_scripts/README.md`, with outputs `res_p2` to `res_p9` beside them.
- Caveats:
  - Plain-series quotes stand in for Protected quotes.
  - Asks are whole cents, so top-k results are given under both tie-breaks.
  - Ladder rows within a starter are correlated, and leg counts in §5.3 and §8.3 overstate independent information by roughly the rungs per starter (about 6).
  - The placed-ticket interpretation in §3 assumes the combo was priced near the product of leg prices [H].
- What would change the conclusions: a 2026 per-start box table (data gap G1) to split misses by mechanism, multi-season pitch-level Statcast rows to test the pitch-type and lineup-weighted form of MLB-02, and 2027 forward legs.
