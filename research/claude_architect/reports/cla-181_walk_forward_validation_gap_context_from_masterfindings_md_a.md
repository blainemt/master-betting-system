# CLA-181 — Walk-forward validation of the "Gap context" claims in the Dec 26 discovery note

Worker 6, 2026-12-27. Research and specification only. No bets, RFQs, database reads, production edits, commits or pushes.

## 1. Verdict

The "Gap context" paragraph of `research/discovery/2026-12-26_discovery.md` summarises what `MASTER_FINDINGS.md` and the Freebuff queue held as of Dec 16–17: four open gaps and two fixes called deployable. I treated each statement as a claim frozen on Dec 16 and scored it on legs and fills dated Dec 17–26, which none of the cited studies had seen.

| # | Claim or fix | Forward result, Dec 17–26 | Verdict |
|---|---|---|---|
| 1 | 90%+ legs hit below the Kalshi ask | Holds. Ask 0.90+ legs hit 1.4 pp under the ask (SE 0.5, 4,859 legs); the mid is calibrated (+0.3 pp, SE 0.4) | Confirmed |
| 2 | The NCAAB model is overconfident at 0.90+ | Holds and is slightly larger: claimed 95.0%, hit 91.5% (−3.4 pp, SE 0.8, 2,068 legs, 6 dates) | Confirmed |
| 3 | Fix: use the ask for NCAAB 0.90+ legs in joint math | Holds. Brier falls by 0.0036 (SE 0.0007). `min(cal_p, ask)` is as sharp and better calibrated (gap −0.6 pp against −2.0 pp for the ask alone) | **Promote as `min(cal_p, ask)`** |
| 4 | Fix, second half: or use a flat 0.94–0.95 | Fails as a replacement. Gap −2.5 to −3.5 pp, Brier no better than the raw model (+0.0004 and +0.0010) | **Reject**, keep only as a fallback when no quote exists |
| 5 | Calibrator drift: shorter windows do not fix it | Holds. A 7-day window is worse than an expanding one in all three sports | Confirmed; **reject** a window change |
| 6 | Discovery idea 1: a base-rate prior shift beats Platt and isotonic | Does not replicate. All three recover 18–28% of the NCAAB Brier gap to the price and are indistinguishable | **Reject** as a substitute for the price cap |
| 7 | Discovery idea 2: calibration error sits in thin contracts | Holds, with quote width as the liquidity measure. Legs quoted 6c or wider are 11% of legs and 57% of the shortfall | Confirmed; **promote** the 8c-wide audit flag, shadow the 6–7c one |
| 8 | Proxy or model edge does not survive real asks | Holds on the real-ask side. Legs the NCAAB model rated 2 pp or more above the ask hit 10.6 pp below the model | Confirmed (proxy side not re-measurable here) |
| 9 | RFQ haircut is predictable | Holds, but the form that transfers is additive dollars per contract, not a ratio. Under a fair multiple of 25x fills sit at the product of asks | Confirmed; **shadow** the additive predictor |
| 10 | Leg-count markup | No forward evidence. After the fair multiple, each extra leg adds 0.1–0.5% to price | **Reject** as a separate term |
| 11 | Fix: split 3-sport RFQ tickets | Direction replicates (3-sport tickets cost 1.37x more at equal fair multiple, against 1.84x in the fit window) on 21 fills over 2 dates. Adding it to the predictor did not lower forward error | **Keep** in force; not strong enough to promote further |

Overall: **promote one change** (price cap on NCAAB model probabilities in joint math and in the 0.90 screen), **promote one audit flag** (quote 8c or wider), **shadow two** (additive RFQ price predictor, 6–7c width haircut), and **reject five** (flat 0.94–0.95, prior shift, rolling windows, ask-anchored calibrators, per-leg markup).

Two things the owner should know that the gap paragraph does not say:

- None of these fixes touches the weakest leg class in the forward window. Placed protected YES floors asked 90c+ hit 88.7% against a 93.5c ask (380 legs, 5 dates, −4.8 pp, SE 1.6). The NBA model is already tied to the price, so a price cap changes nothing there (section 4.8).
- NO ceilings stayed calibrated to the ask in all three windows (+0.4, +0.5, −0.2 pp).

## 2. What was tested

The paragraph under test:

> Biggest open gaps: real-ask calibration of 90%+ legs (NCAAB overconfidence, FBQ-004/033), proxy-to-ask transfer (FBQ-031), RFQ haircut and leg-count markup (FBQ-005/016, GH-001, XRES-003), and calibrator drift across seasons (FBQ-043). Recent verdicts: every completed study is NO EDGE after fees on executable prices. The only DEPLOYABLE FIX items are the NCAAB ask-or-0.94-0.95 cap and the split-sport RFQ rule.

Each cited study used data through Dec 16 at the latest (FBQ-004, 005, 016, 031, 033 through Dec 16; FBQ-043 dated Dec 17). GH-001 and XRES-003 are queue entries with status `launched` and no result in `MASTER_FINDINGS.md`. The same note's "Findings" list adds two outside ideas that bear on these gaps (prior shift, liquidity weighting); I tested both because they are the note's proposed remedies.

Terms used below:

- **Ask, bid, mid**: the last pre-game Kalshi quote on the leg's own side; mid is their average; width is ask minus bid.
- **`cal_p`**: the production calibrated model probability logged with that quote.
- **Gap**: hit rate minus stated probability, in percentage points (pp). Negative means overconfident.
- **Claim window**: Dec 3–16, the data the cited studies could see. **Forward window**: Dec 17–26.
- **Fair multiple** of a combo: 1 divided by the product of its leg asks.

## 3. Data, split and method

| Source | Rows used | Dates | What it supplies |
|---|---:|---|---|
| `CLA-174_scripts/panel_ft.jsonl` | 31,103 graded tracked legs | Dec 3–25 | NBA props (4 series), NCAAB moneyline, spread and total, NHL points; ask, bid, `cal_p`, result |
| `CLA-174_scripts/panel_dec26.jsonl` | 1,265 graded legs | Dec 26 | NBA props and NHL points, box-score graded |
| `CLA-103_scripts/wf_trk_mod.jsonl`, `wf_trk_ask.jsonl` | 6,258 and 7,120 test legs | Dec 8–25 | Prior-shift, Platt and isotonic predictions fit on strictly earlier dates |
| `CLA-175_scripts/tl.jsonl` | 18,202 ticket-leg rows, 561 tickets | Sep 23–Dec 26 | Placed legs with ask, result and leg class |
| `CLA-080_scripts/fills.jsonl` joined to `tl.jsonl` | 223 December fills | Dec 1–26 | Fill price, product of asks, legs, games, sports |
| `CLA-088_scripts/legs_u.jsonl` | 962 graded Dabble legs | Oct 21–Dec 25 | Model and no-vig probabilities, result |

Method:

- **Chronological split.** Claims are scored separately in the claim window and the forward window. Anything fitted (logit shifts, base rates, regression coefficients, additive price floors) uses only dates strictly before the date being scored. Walk-forward rows start at each sport's fourth slate date so every fit has at least three dates behind it.
- **Standard errors** are clustered by slate date. Where a placed-leg cell has few dates and the clustered figure comes out below the plain binomial one, I quote the larger.
- **Metrics**: hit rate, gap, Brier score, log loss, paired Brier difference against the raw model, and for joint math the predicted against actual count of five-leg tickets that hit.
- **Tools.** The runner refused Python and DuckDB again, so every figure comes from inline `jq`. Programs and check values are in `CLA-181_scripts/README.md`. The prototype in section 5 has not been executed.

Coverage by sport: tracked legs with a model probability and a two-sided quote exist only for NBA, NCAAB and NHL. NFL, NCAAF and MLB appear only as placed legs (NFL 96 legs asked 0.90+ after Dec 16, NCAAF 2, MLB none). NCAAB tracked legs end Dec 23 and NHL tracked legs end Dec 21 plus Dec 26.

## 4. Results

### 4.1 Real-ask calibration of 90%+ legs

Tracked legs with ask 0.90 to 0.99:

| Sport | Window | Legs | Dates | Ask | Mid | Hit | Hit − ask (SE) | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | Dec 3–16 | 2,421 | 11 | 93.4 | 91.7 | 91.3 | −2.2 (0.7) | −0.4 (0.5) |
| NBA | Dec 17–25 | 1,935 | 6 | 93.6 | 91.9 | 92.6 | −1.0 (1.2) | +0.6 (1.0) |
| NBA | Dec 26 | 318 | 1 | 93.4 | 92.4 | 93.1 | −0.4 | +0.7 |
| NCAAB | Dec 3–16 | 4,761 | 14 | 95.1 | 93.0 | 93.9 | −1.2 (0.4) | +0.9 (0.4) |
| NCAAB | Dec 17–23 | 2,411 | 6 | 95.3 | 93.4 | 93.2 | −2.0 (0.7) | −0.2 (0.5) |
| NHL | Dec 3–16 | 539 | 11 | 92.6 | 90.0 | 89.2 | −3.3 (1.1) | −0.8 (0.9) |
| NHL | Dec 17–21 | 95 | 3 | 93.7 | 89.4 | 90.5 | −3.1 (1.4) | +1.1 (3.0) |
| NHL | Dec 26 | 100 | 1 | 93.1 | 91.9 | 97.0 | +3.9 | +5.1 |
| All three | Dec 3–16 | 7,721 | 14 | 94.4 | | 92.8 | −1.7 (0.4) | +0.4 (0.3) |
| All three | Dec 17–26 | 4,859 | 8 | 94.4 | | 93.0 | −1.4 (0.5) | +0.3 (0.4) |

The claim holds forward: buying 0.90+ legs at the ask loses 1 to 2 pp of hit rate against the price, and the mid is the calibrated number. The single-date Dec 26 rows carry no clustered error and should not be read alone.

Model-selected legs (`cal_p` 0.90 or higher):

| Sport | Window | Legs | Dates | `cal_p` | Hit | Hit − `cal_p` (SE) | Brier model / ask / mid |
|---|---|---:|---:|---:|---:|---:|---|
| NBA | Dec 3–16 | 2,059 | 11 | 93.5 | 92.8 | −0.7 (0.5) | 0.0664 / 0.0667 / 0.0662 |
| NBA | Dec 17–25 | 1,679 | 6 | 93.6 | 93.4 | −0.2 (1.2) | 0.0619 / 0.0620 / 0.0619 |
| NBA | Dec 26 | 277 | 1 | 93.5 | 93.1 | −0.4 | 0.0638 / 0.0638 / 0.0638 |
| NCAAB | Dec 3–16 | 3,948 | 14 | 94.7 | 92.0 | −2.7 (0.5) | 0.0740 / 0.0682 / 0.0686 |
| NCAAB | Dec 17–23 | 2,068 | 6 | 95.0 | 91.5 | −3.4 (0.8) | 0.0777 / 0.0741 / 0.0741 |
| NHL | Dec 3–16 | 537 | 11 | 92.5 | 90.5 | −2.0 (0.7) | 0.0864 / 0.0862 / 0.0860 |
| NHL | Dec 17–21 | 94 | 3 | 93.1 | 93.6 | +0.6 (2.9) | 0.0583 / 0.0580 / 0.0581 |
| NHL | Dec 26 | 94 | 1 | 93.1 | 98.9 | +5.8 | 0.0141 / 0.0141 / 0.0153 |

NCAAB is the only sport where the model is materially worse than the price, and it stayed that way after Dec 16. NBA `cal_p` tracks the price so closely that the three Brier scores agree to within 0.0005.

### 4.2 The NCAAB "ask or 0.94–0.95" fix

**As the probability used in joint math.** NCAAB legs with `cal_p` 0.90 or higher, walk-forward dates only. Hit rate was 92.0% in the claim window (2,871 legs, 11 dates) and 91.5% in the forward window (2,068 legs, 6 dates). Brier change is against the raw model; negative is better.

| Probability used | Claim window: mean, gap (SE) | Brier change (SE) | Forward: mean, gap (SE) | Brier change (SE) | Forward log loss |
|---|---|---:|---|---:|---:|
| Raw `cal_p` | 94.9, −2.9 (0.6) | 0 | 95.0, −3.4 (0.8) | 0 | 0.2967 |
| Ask | 93.6, −1.6 (0.5) | −0.0076 (0.0016) | 93.5, −2.0 (0.9) | −0.0036 (0.0007) | 0.2736 |
| **`min(cal_p, ask)`** | 92.2, −0.2 (0.5) | −0.0073 (0.0016) | 92.1, −0.6 (0.8) | −0.0038 (0.0008) | 0.2709 |
| Mid | 91.7, +0.3 (0.5) | −0.0069 (0.0022) | 91.8, −0.3 (0.7) | −0.0036 (0.0011) | 0.2699 |
| `min(cal_p, mid)` | 90.9, +1.0 (0.5) | −0.0065 (0.0022) | 91.1, +0.4 (0.7) | −0.0034 (0.0012) | 0.2710 |
| Flat 0.94 | 94.0, −2.0 (0.6) | −0.0002 (0.0003) | 94.0, −2.5 (0.8) | +0.0004 (0.0003) | 0.2947 |
| Flat 0.95 | 95.0, −3.0 (0.6) | +0.0003 (0.0003) | 95.0, −3.5 (0.8) | +0.0010 (0.0002) | 0.3005 |
| `min(cal_p, 0.94)` | 93.0, −1.0 (0.6) | −0.0008 (0.0004) | 93.0, −1.5 (0.8) | −0.0006 (0.0004) | 0.2876 |
| `min(cal_p, 0.95)` | 93.5, −1.5 (0.6) | −0.0008 (0.0003) | 93.5, −2.0 (0.8) | −0.0005 (0.0003) | 0.2878 |
| Trailing hit rate, flat | 92.1, −0.1 (0.7) | −0.0005 (0.0005) | 91.7, −0.2 (0.8) | −0.0002 (0.0007) | 0.2902 |
| Logit shift, all prior dates | 92.8, −0.8 (0.6) | −0.0004 (0.0002) | 92.1, −0.5 (0.8) | −0.0009 (0.0004) | 0.2867 |
| Logit shift, prior 7 days | 92.6, −0.6 (0.7) | −0.0004 (0.0003) | 90.7, +0.9 (1.0) | −0.0004 (0.0007) | 0.2880 |

Reading the table:

- The "ask" half of the fix is confirmed out of sample. The Brier gain is five standard errors in the forward window.
- `min(cal_p, ask)` keeps the same Brier gain and removes most of the remaining level error (gap −0.2 and −0.6 pp against −1.6 and −2.0 for the ask alone). It is within one standard error of calibrated in both windows.
- The "flat 0.94–0.95" half fails. A constant cannot rank legs, so its Brier is no better than the raw model's, and its level is 2.5 to 3.5 pp too high across the full 0.90+ set. The capped versions help by a tenth to a sixth of what the price does.
- Level-only corrections (trailing hit rate, logit shift) fix the average and leave the Brier nearly unchanged. The error is in which legs the model rates highly, not only in how highly.

**Where the error sits.** Splitting NCAAB `cal_p` 0.90+ legs by whether the model is more than 5 pp above the mid:

| Week | Legs | Model above mid by more than 5 pp: legs, gap (SE) | Others: gap (SE) |
|---|---:|---|---|
| Dec 3–9 | 2,136 | 432, −9.8 (2.0) | −0.4 (0.9) |
| Dec 10–16 | 1,812 | 563, −13.7 (2.7) | +1.6 (0.3) |
| Dec 17–23 | 2,068 | 575, −10.0 (1.2) | −0.9 (0.8) |

All of the overconfidence is in the disagreement legs, in every week. That is why a price cap works and a constant does not.

**As a screen for which legs count as 90%+.** A leg passes if the capped probability is still 0.90 or higher.

| Screen (NCAAB) | Claim window: kept, hit | Dropped legs hit | Forward: kept, hit | Dropped legs hit |
|---|---|---:|---|---:|
| `cal_p` ≥ 0.90 (today) | 2,871, 92.0% | | 2,068, 91.5% | |
| `min(cal_p, ask)` ≥ 0.90 | 2,364 (82%), 95.3% | 76.5% | 1,696 (82%), 93.6% | 82.0% |
| `min(cal_p, mid)` ≥ 0.90 | 2,150 (75%), 95.7% | 81.0% | 1,556 (75%), 93.9% | 84.4% |
| Same, quote width ≤ 5c | 1,970 (69%), 95.9% | 83.5% | 1,355 (66%), 94.4% | 86.1% |
| Shifted `cal_p` ≥ 0.90 | 1,511 (53%), 94.1% | 89.6% | 1,118 (54%), 94.3% | 88.3% |

The price-capped screen raised the realised hit rate of the NCAAB 90%+ set by 2.1 pp in the forward window (2.2 pp with the mid) and did so on 6 of 6 dates; in the claim window the gain was 3.3 pp on 10 of 10 dates. It costs 18% of candidates, and the legs it removes hit 82%. The shifted-model screen reaches a similar hit rate only by discarding 46% of legs.

One caution: the legs that survive the ask screen still hit 2.4 pp under their ask in the forward window (SE 0.8). The screen improves leg accuracy; it does not create an edge over the price.

**At ticket level.** For each date I took the highest-`cal_p` leg of each game, sorted by `cal_p`, and cut the list into five-leg tickets from five different games. Predicted wins are the summed products.

| Window | Tickets | Won | Raw | Ask | `min(cal_p, ask)` | Flat 0.945 | Mid | Logit shift | Independence at realised leg rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NCAAB Dec 6–16 | 64 | 48 | 58.5 | 51.3 | 50.1 | 48.2 | 45.1 | 56.1 | 48.7 |
| NCAAB Dec 17–23 | 46 | 36 | 42.0 | 36.0 | 35.3 | 34.7 | 32.2 | 39.7 | 33.6 |
| NBA Dec 17–26 | 9 | 8 | 8.2 | 8.4 | 8.2 | 6.8 | 7.4 | 8.1 | |

Raw model probabilities over-predicted NCAAB five-leg wins by 22% and 17%. The ask and `min(cal_p, ask)` were within 7% in the claim window and within 2% forward. The standard deviation of the forward win count is about 2.8, so the ask, the cap, the flat 0.945 and the mid cannot be separated on tickets alone; the raw model (2.1 deviations high) can. The flat 0.945 does acceptably here because the best leg per game hits 93.9%, close to the constant. It fails on the wider set in the table above, which is why I keep it only as a fallback when a leg has no usable quote.

**Other sports.** The same rules on NBA change nothing (Brier change +0.00001; every leg kept, because `cal_p` is already at or below the ask). On NHL the changes are within noise (forward −0.0001 to +0.0006 on 188 legs). The fix is NCAAB-specific.

### 4.3 Prior shift against Platt and isotonic (discovery idea 1)

Re-scoring the CLA-103 walk-forward files by window, Brier change against the raw model on `cal_p` 0.90+ legs:

| Sport, window | Legs | Prior shift | Cell prior shift | Platt | Isotonic | Ask | Mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| NCAAB Dec 8–16 | 2,054 | −0.0005 (0.0003) | −0.0007 (0.0002) | −0.0010 (0.0003) | −0.0010 (0.0003) | −0.0085 (0.0014) | −0.0087 (0.0014) |
| NCAAB Dec 17–23 | 1,305 | −0.0011 (0.0007) | −0.0008 (0.0005) | −0.0012 (0.0007) | −0.0011 (0.0006) | −0.0042 (0.0013) | −0.0044 (0.0014) |
| NBA Dec 17–25 | 1,259 | +0.0001 (0.0001) | +0.0001 (0.0001) | −0.0000 (0.0001) | +0.0000 (0.0001) | +0.0000 (0.0001) | −0.0001 (0.0002) |
| NHL Dec 17–21 | 56 | +0.0014 (0.0007) | +0.0014 (0.0007) | +0.0024 (0.0007) | +0.0015 (0.0012) | −0.0001 (0.0001) | +0.0001 (0.0006) |

On NCAAB the three calibrators recover 6–11% of the gap to the mid in the claim window and 18–28% forward, and none is distinguishable from another. The cited paper's result (prior shift beats Platt and isotonic) does not carry over. On NHL every calibrator made the forward window worse.

The same calibrators applied to the ask instead of the model (the FBQ-033 idea) do nothing forward: pooled Brier change −0.00003 (prior shift), +0.00006 (cell shift), −0.00005 (Platt), −0.00009 (isotonic), each with SE 0.0001, on 2,954 legs. This matches the failed real-ask check in FBQ-033.

### 4.4 Calibrator drift (FBQ-043)

Weekly gap of `cal_p` 0.90+ legs:

| Sport | Dec 3–9 | Dec 10–16 | Dec 17–23 | Dec 24–26 |
|---|---:|---:|---:|---:|
| NBA | +0.2 (0.8) | −1.1 (0.6) | −0.5 (1.3) | +0.8 (1.4) |
| NCAAB | −2.3 (0.7) | −3.2 (1.0) | −3.4 (0.8) | no games tracked |
| NHL | −3.3 (0.8) | −0.1 (1.1) | +0.6 (2.9) | +5.8 (1 date) |

NCAAB drifted steadily more overconfident; the fitted expanding logit shift moved from −0.35 on Dec 6 to −0.50 on Dec 23. NHL moved the other way by about 9 pp in three weeks on small samples.

Does a shorter memory help? Forward-window Brier change against the raw model:

| Sport | Expanding shift | 7-day shift |
|---|---:|---:|
| NBA | +0.0001 (0.0001) | +0.0002 (0.0001) |
| NCAAB | −0.0009 (0.0004) | −0.0004 (0.0007) |
| NHL | +0.0013 (0.0007) | +0.0016 (0.0005) |

The 7-day window is worse in all three sports. On NCAAB it overshoots (gap +0.9 pp against −0.5). FBQ-043's conclusion, that maps drift but a shorter window is not the remedy, replicates inside December. The cross-season part of that claim cannot be tested from the files readable here (section 7).

### 4.5 Liquidity (discovery idea 2)

There is no volume field in the tracked panels, so I used quote width. Ask 0.90+ legs, all three sports:

| Width | Claim window: legs, hit − ask (SE) | Share of total shortfall | Forward: legs, hit − ask (SE) | Share of total shortfall |
|---|---|---:|---|---:|
| 2c or less | 4,273, −0.8 (0.3) | 28% | 3,256, −0.0 (0.4) | 2% |
| 3–5c | 2,852, −1.1 (0.4) | 24% | 1,047, −2.7 (0.7) | 41% |
| 6–7c | 255, −2.2 (1.1) | 4% | 255, −5.7 (1.5) | 21% |
| 8c or more | 341, −16.8 (4.2) | 45% | 301, −8.3 (3.9) | 36% |
| All, count-weighted | 7,721, −1.7 (0.4) | | 4,859, −1.4 (0.5) | |
| All, weighted by 1/width | −0.9 | | −0.5 | |

The paper's direction holds: weighting toward tight quotes cuts the favourite shortfall by half to two-thirds, though the sign does not flip. Legs quoted 8c or wider are 4–6% of legs and 36–45% of the shortfall in both windows; their mid is not badly off (+2.6 and +2.9 pp), so the ask on a wide quote is simply not a price anyone trades at. The 3–5c and 6–7c rows got worse in the forward window but were mild in the claim window, so I treat them as unconfirmed.

### 4.6 Does model edge survive real asks? (FBQ-031)

All tracked legs with ask 0.02 to 0.99, bought at the ask, with the 7% fee:

| Sport | Dec 10–16 (FBQ-031's test dates) | Dec 17–25 | Dec 26 |
|---|---|---|---|
| NBA: hit − ask, return | −1.3 (0.9), −2.6% | −1.0 (0.7), −2.2% | 0.0, −1.1% |
| NCAAB: hit − ask, return | −1.3 (0.6), −2.4% | −0.7 (1.0), −1.7% | |
| NHL: hit − ask, return | +0.3 (1.3), −0.7% | +1.6 (2.7), +0.8% | +1.3, +0.5% |

FBQ-031 reported −1.43 pp for Dec 10–16; NBA and NCAAB stayed at −0.7 to −1.0 pp afterwards. NHL was positive on 640 legs over four dates, which is inside its error.

Legs the model liked (forward window):

| Selection | Legs | Hit − ask (SE) | Hit − model (SE) | Return after fee |
|---|---:|---:|---:|---:|
| NCAAB, `cal_p` ≥ ask + 2 pp | 1,677 | +0.9 (1.6) | −10.6 (1.8) | −0.4% |
| NBA, `cal_p` ≥ ask | 1,809 | −1.5 (0.9) | | −3.4% |
| NBA, `cal_p` ≥ ask + 2 pp | 108 | +3.3 (6.8) | +0.5 (6.8) | +2.7% |
| NHL, `cal_p` ≥ ask + 2 pp | 62 | +3.4 (4.1) | +0.3 (4.2) | +2.8% |

The NCAAB model's claimed advantage over the ask vanished on real prices: those legs hit about where the ask said, 10.6 pp below the model. The NBA and NHL cells are too small to read. The proxy half of the claim (sportsbook-derived prices against Kalshi asks) needs the zstd parquet closes, which this runner cannot open.

### 4.7 RFQ haircut, leg-count markup and the split-sport rule

223 priced December combo fills: 130 on Dec 1–16 (10 dates, $186 staked) and 93 on Dec 17–26 (7 dates, $221 staked). `r` is the product of asks divided by the fill price; 1.0 means no markup.

| Sports on ticket | Dec 1–16: fills, median `r`, median fair multiple | Dec 17–26: fills, median `r`, median fair multiple |
|---|---|---|
| 1 | 32, 0.92, 307x | 15, 0.78, 128x |
| 2 | 43, 0.72, 326x | 57, 0.63, 336x |
| 3 or more | 55, 0.55, 156x | 21, 0.47, 1,470x |

FBQ-016 reported 0.86 for one sport and 0.51 for three on Dec 1–16; my rebuild gives 0.92 and 0.55. The ordering persisted forward, but the forward 3-sport tickets also had a fair multiple ten times larger, so the raw comparison is confounded.

By fair multiple:

| Fair multiple | Dec 1–16: fills, median `r`, median price minus product | Dec 17–26: fills, median `r`, median price minus product |
|---|---|---|
| Under 25x | 18, 1.00, $0.0002 | 5, 1.02, −$0.0013 |
| 25–99x | 24, 0.71, $0.0066 | 20, 0.84, $0.0029 |
| 100–399x | 40, 0.69, $0.0024 | 23, 0.78, $0.0021 |
| 400x and up | 48, 0.55, $0.0009 | 45, 0.40, $0.0009 |

Under 25x, fills sat at the product of asks in both windows (forward range 1.01 to 1.06). Above 100x the dollar gap per contract was stable across windows ($0.0024 and $0.0021; $0.0009 and $0.0009) while the ratio was not.

**Forward test of price models.** Each model was fitted on Dec 1–16 and scored on the 93 later fills. Error is in log units of price (0.10 is roughly 10%).

| Model for ln(price / product) | Coefficients, Dec 1–16 | Same model refit on Dec 17–26 | Forward bias | Forward mean abs. error | Forward RMSE |
|---|---|---|---:|---:|---:|
| Product of asks (no markup) | | | +0.73 | 0.73 | 1.09 |
| Constant | 0.52 | 0.73 | +0.21 | 0.55 | 0.84 |
| a + b·ln(fair multiple) | −0.54, 0.20 | −1.39, 0.35 | +0.05 | 0.35 | 0.56 |
| + 3-sport and 2-sport flags | 3-sport +0.61, 2-sport +0.04 | +0.32, +0.19 | +0.16 | 0.38 | 0.57 |
| + legs (no sport flags) | +0.001 per leg | +0.005 per leg | +0.05 | 0.35 | 0.55 |
| + sport flags, legs, games | 3-sport +0.66, games −0.019 | +0.58, −0.041 | +0.05 | 0.33 | 0.48 |
| Product + $0.0006 at 100x and up (CLA-040 rule, nothing fitted) | | | +0.26 | 0.29 | 0.45 |
| Product + one constant fitted at 100x and up ($0.00107) | | | +0.07 | 0.25 | 0.37 |
| **Product + constant by fair-multiple bucket** ($0.0002, $0.0066, $0.0024, $0.0009) | | | +0.01 | **0.23** | **0.36** |
| Product × bucket median ratio | | | +0.27 | 0.45 | 0.78 |

Findings:

- **The haircut is predictable, and the additive form transfers best.** A fixed dollar amount per contract by fair-multiple bucket, fitted on Dec 1–16, predicted Dec 17–26 prices with a mean error of 0.23 and almost no bias. The bucket-ratio model was twice as far off and the log-linear models about one and a half times. The fitted under-25x constant ($0.0002) is indistinguishable from zero and is set to $0 in section 5.
- **Leg count adds nothing once the fair multiple is known**: +0.1% of price per leg in the fit window, +0.5% forward, and no change in forward error. There is no forward support for a per-leg markup term.
- **The 3-sport penalty has the right sign in both windows** (price 1.84x higher at equal fair multiple in Dec 1–16, 1.37x in Dec 17–26). Adding it removed the forward bias for 1-sport tickets (−0.24 to +0.03, 15 fills) and for 3-sport tickets (+0.31 to −0.03, 21 fills) but worsened 2-sport tickets, so overall error rose from 0.35 to 0.38. With 21 three-sport fills on 2 dates this is support for keeping the rule, not for a larger claim.
- **Concentration matters in both windows**: each additional game on the ticket lowered the price by about 2–4% at equal fair multiple and legs.
- The unfitted $0.0006 rule's forward error by sport count shows what a pure floor leaves out: mean bias +0.04 (1 sport), +0.30 (2 sports), +0.32 (3 or more). By date its miss was largest on Dec 21–25 and nearly zero on Dec 26 (27 fills, mean abs. error 0.08).

What the floor costs in dollars, for a $5 ticket, using the contract-sizing rule checked in CLA-080 (all-in cost per contract = price × (1 + 0.07 × (1 − price)), rounded up to $0.0001; payout = contracts):

| Fair multiple | Payout at the product of asks | Payout at product + $0.0006 | Payout at the Dec 1–16 bucket constant |
|---|---:|---:|---:|
| 20x | $93 | $93 (under 25x, no floor) | $93 |
| 100x | $467 | $438 | $375 |
| 250x | $1,162 | $1,000 | $724 |
| 1000x | $4,545 | $2,777 | $2,380 |

So a ticket built to a fair 1000x delivers roughly 475x to 555x on $5. Splitting into tickets under 25x avoids the floor entirely, but only a rolled sequence reproduces the large multiple; that trade is the owner's (FBQ-005 covers staging).

Realised outcomes are too few to say anything: 2 of 130 fills won in Dec 1–16 against 5.3 expected from the product of asks (probability of 2 or fewer: 0.11), and 0 of 93 in Dec 17–26 against 1.0 expected (probability 0.38).

### 4.8 The leg classes that decide tickets

Placed legs asked 0.90 to 0.99, one row per unique leg, from the 561 graded tickets:

| Class | Before Dec 1: legs, hit − ask (SE) | Dec 1–16 | Dec 17–26 |
|---|---|---|---|
| NO ceilings (player prop, NO side) | 488, +0.4 (1.4) | 569, +0.5 (1.1) | 628, −0.2 (1.1) |
| Tail totals, spreads, margins | 125, +0.2 (2.3) | 248, −1.1 (1.8) | 91, −0.6 (3.0) |
| Standard YES props | 366, +0.8 (1.2) | 190, −2.3 (2.5) | 122, −0.5 (2.5) |
| Protected YES floors | 3 legs | none | 396, −4.8 (1.6) |

Protected floors were placed only on Dec 21, 22, 23, 25 and 26. On those same five dates:

| Class | Ask 90–99c: legs, ask, hit, gap (SE) | Ask 85–89c: legs, ask, hit, gap (SE) |
|---|---|---|
| Protected YES floors | 380, 93.5, 88.7, −4.8 (1.6) | 208, 87.0, 83.7, −3.4 (2.6) |
| Standard YES props | 48, 92.8, 89.6, −3.2 (4.4) | 63, 87.1, 84.1, −3.0 (4.6) |
| NO ceilings | 554, 93.5, 94.0, +0.5 (1.0) | 278, 87.2, 87.4, +0.2 (2.5) |
| Tail totals and spreads | 90, 91.9, 91.1, −0.8 (3.0) | 160, 87.5, 88.8, +1.2 (2.5) |

- **Protected star floors** are the one class clearly below its ask in the forward window. Standard YES props on the same dates were about as weak on a fifth of the sample, so this is not evidence against protection itself (earlier briefs reached the same reading). It is evidence that the gap paragraph's fixes miss the class that cost the most: the NBA model sits at the price, so capping at the price is a no-op, and protected series have no bid history on disk to build a mid from. In the tracked standard markets, forward NBA points YES legs with `cal_p` 0.90+ hit 87.7% against a 92.7c ask (81 legs, −5.0 pp, SE 2.7), while assists, rebounds and threes YES were at or above the ask.
- **NO ceilings** matched the ask in every window. Tracked NO legs with `cal_p` 0.90+ in the forward window: threes −0.3 (2.1), assists −0.5 (0.7), rebounds 0.0 (1.4), points −2.3 (1.8), NHL points +3.3 (2.0).
- **Tail-total boosters**: placed tail legs ran within 1.1 pp of the ask in every window. In the tracked NCAAB markets, forward `cal_p` 0.90+ legs hit 91.6% on totals YES (ask 91.8, model 94.9), 90.8% on totals NO (ask 93.5, model 94.3) and 91.7% on spreads NO (ask 94.4, model 95.2; 1,050 legs, −2.7 pp against the ask, SE 1.6). With the `min(cal_p, mid)` screen those three cells hit 93.2%, 91.0% and 94.8%.
- **Dabble 16-leg slips**: no Dabble leg carried a probability of 0.90 or more in December, so the 90%+ claims do not apply. For the record, Dec 17 and Dec 25 (96 graded legs, 9 sixteen-leg slips) hit 68.8% against a model mean of 60.8% and a no-vig mean of 55.5%; on the 78 legs with both, Brier was 0.2219 for the model and 0.2256 for the no-vig line. In Dec 1–16 the no-vig line was better (0.2248 against 0.2314, 226 legs). Two slates are not enough to change anything.
- **Combo multiplier efficiency**: section 4.7. Build to the delivered multiple after the additive floor, not the fair one.
- **NFL**: 96 placed legs asked 0.90+ after Dec 16 hit 90.6% against 92.7c (−2.1 pp, binomial SE 3.0). NCAAF and MLB have no usable forward sample.

## 5. Specification

### 5.1 Feature definitions

For every candidate leg at decision time, from the order book snapshot used to build the ticket:

| Field | Definition |
|---|---|
| `ask`, `bid` | Best own-side ask and bid in dollars; `bid` null if none |
| `width` | `ask − bid`; null if no bid |
| `mid` | `(ask + bid) / 2`; null if no bid |
| `anchor` | `mid` if `width ≥ 0.08`, otherwise `ask`. With no bid, `ask` |
| `p_joint` | `min(cal_p, anchor)` |
| `model_above_price` | `cal_p − anchor` |
| `fair_multiple` | 1 / product of leg asks on the ticket |
| `price_hat` | product of asks + additive constant for the ticket's `fair_multiple` bucket |

### 5.2 Thresholds

| Rule | Threshold | Status proposed |
|---|---|---|
| NCAAB joint math and 0.90 screen use `p_joint` instead of `cal_p` | `p_joint ≥ 0.90` to count as a 90%+ leg | Promote |
| NCAAB leg with no usable ask | use `min(cal_p, 0.945)` | Fallback only |
| Wide-quote audit flag, all sports | `width ≥ 0.08`: flag the leg, never treat its ask as a hit-rate estimate | Promote as a warning |
| Mid-width haircut | `0.06 ≤ width < 0.08`: log only | Shadow |
| Disagreement flag, NCAAB | `model_above_price > 0.05` | Shadow (the cap already handles it) |
| Additive floor constants | under 25x: $0; 25–99x: $0.0066; 100–399x: $0.0024; 400x and up: $0.0009 | Shadow; refit on all fills each Monday |
| All other sports | log `p_joint` beside `cal_p`; no gate change | Shadow |

Standing rules are unchanged: Protected Picks stay enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, and Dabble slips stay at 16 legs. When the screen removes a leg, or a safer ceiling rung is at its exposure cap, the replacement is a different player or game that passes the same screen, never a tighter rung of the same player.

### 5.3 Prototype (not executed in this runner)

```python
"""CLA-181 prototype. Research only; not run. First test: the asserts at the bottom."""
import math

WIDE = 0.08
SCREEN = 0.90
NO_QUOTE_CAP = 0.945
ADD_FLOOR = [(25.0, 0.0), (100.0, 0.0066), (400.0, 0.0024), (math.inf, 0.0009)]

def price_capped(cal_p, ask, bid=None):
    """Return (p_joint, anchor, flags)."""
    flags = []
    if ask is None or not (0.0 < ask < 0.995):
        return min(cal_p, NO_QUOTE_CAP), None, ["no_usable_ask"]
    if bid is None:
        anchor = ask
        flags.append("no_bid")
    else:
        width = round(ask - bid, 4)
        if width >= WIDE:
            anchor = (ask + bid) / 2.0
            flags.append("wide_quote")
        else:
            anchor = ask
            if width >= 0.06:
                flags.append("width_6_7c")
    if cal_p - anchor > 0.05:
        flags.append("model_above_price_5pp")
    return min(cal_p, anchor), anchor, flags

def screen_leg(sport, cal_p, ask, bid=None):
    """NCAAB uses the capped value; other sports log it and keep cal_p."""
    p_joint, anchor, flags = price_capped(cal_p, ask, bid)
    p_used = p_joint if sport == "ncaab" else cal_p
    return {"p_used": p_used, "p_joint": p_joint, "anchor": anchor,
            "passes_90": p_used >= SCREEN, "flags": flags}

def price_hat(asks):
    """Predicted RFQ fill price per contract for a list of leg asks."""
    product = math.prod(asks)
    fair_multiple = 1.0 / product
    for upper, add in ADD_FLOOR:
        if fair_multiple < upper:
            return product + add, fair_multiple

def delivered_payout(stake_usd, price):
    """Contracts (= payout in dollars) for an all-in stake."""
    all_in = math.ceil(price * (1 + 0.07 * (1 - price)) * 10000) / 10000
    return math.floor(stake_usd / all_in)

assert price_capped(0.95, 0.92, 0.90)[0] == 0.92
assert price_capped(0.91, 0.94, 0.93)[0] == 0.91
assert abs(price_capped(0.97, 0.97, 0.85)[1] - 0.91) < 1e-9  # wide quote uses the mid
assert screen_leg("ncaab", 0.95, 0.88, 0.86)["passes_90"] is False
assert screen_leg("nba", 0.95, 0.88, 0.86)["passes_90"] is True
assert abs(price_hat([0.1, 0.1, 0.1])[0] - 0.0019) < 1e-9   # fair 1000x
assert delivered_payout(5.0, 0.0016) == 2777
```

### 5.4 Shadow output schema

One JSON line per candidate leg per build, appended to `research/claude_architect/shadow/cla181_price_cap.jsonl`:

| Field | Type | Note |
|---|---|---|
| `ts_pt` | string | Build time, Pacific |
| `slate_date` | string | Game date |
| `ticket_tag` | string or null | Null for candidates not placed |
| `sport`, `series`, `market_ticker`, `side` | string | Six core sports only |
| `leg_class` | string | `PROT_YES`, `NO_CEIL`, `TAIL`, `YES_PROP`, `ML` |
| `cal_p`, `ask`, `bid`, `width`, `mid`, `anchor`, `p_joint` | number or null | Section 5.1 |
| `flags` | array of strings | From the prototype |
| `passes_90_raw`, `passes_90_capped` | boolean | Both screens, every sport |
| `placed` | boolean | |
| `result` | 0, 1 or null | Filled by the grader, with `graded_at` |

One line per RFQ fill, appended to `cla181_rfq_price.jsonl`: `ts_pt`, `ticket_tag`, `stake_usd`, `n_legs`, `n_games`, `n_sports`, `product_of_asks`, `fair_multiple`, `price_hat`, `fill_price`, `log_error` (ln of fill over predicted), `delivered_multiple`, `in_play` (any leg started).

## 6. Promotion criteria

**NCAAB price cap (promote).** It has now passed on two consecutive windows: paired Brier change −0.0073 (z −4.4, 11 dates) and −0.0038 (z −4.8, 6 dates), and a higher hit rate for the kept set on 16 of 16 dates. Hand it to the Bet Placer as a ticket, with the shadow log as its monitor and these checks on the next 6 NCAAB dates with at least 1,500 `cal_p` 0.90+ legs:

- paired Brier change against raw `cal_p` at or below −0.0015 with date-clustered z at or below −2;
- `p_joint` within 1.5 pp of the hit rate;
- capped-screen hit rate at least 1.0 pp above the raw-screen hit rate on at least 5 of 6 dates;
- five-leg predicted wins within 15% of actual.

Roll back if the Brier change is positive over those 6 dates. Re-test in January, when conference play changes the mix of games.

**Wide-quote flag (promote as a warning).** Already replicated in two windows (−16.8 and −8.3 pp). No further gate.

**Additive RFQ predictor (shadow).** Promote to the pre-bet audit when, on the next 60 pre-game fills, mean absolute log error is at or below 0.25 and bias is within ±0.10, with constants refit weekly on prior fills only. Report 1-, 2- and 3-sport bias separately; if the 2- and 3-sport bias stays above +0.20 on 40 or more fills, add a sport term then.

**Width 6–7c and 3–5c (shadow).** Promote a haircut only if hit minus ask is below −2 pp with z at or below −2 on 10 further dates.

**Rejected, with what would reopen them:**

| Item | Reopen if |
|---|---|
| Flat 0.94–0.95 | Never as a replacement; it stays the no-quote fallback |
| Prior shift, Platt, isotonic on the model | A version recovers more than half the Brier gap to the mid on 10 forward dates |
| Calibrators on the ask | A forward Brier gain with z at or below −2 on 10 dates |
| Rolling calibration window | It beats the expanding fit in at least 2 of 3 sports over 10 dates |
| Per-leg RFQ markup | A leg coefficient above 2% per leg, same sign, in two consecutive windows after controlling for fair multiple |

## 7. What this run could not test

- **Cross-season drift.** FBQ-043 is about calibrators trained on earlier seasons. Only December 2026 legs are readable with `jq`; the within-month result is consistent with it but is not the same test.
- **Proxy prices.** The sportsbook closes behind FBQ-031 are in zstd parquet files. Only the real-ask half was re-measured.
- **Volume weighting.** No volume or depth field exists in the tracked panels; width stands in for liquidity.
- **Protected floors, tail totals and spreads in the tracker.** The tracked panel covers standard NBA props, NCAAB lines and NHL points. Protected series and non-NCAAB totals have asks only on placed legs and no bids, so no mid-based rule could be scored for them.
- **NFL, NCAAF, MLB.** No tracked legs with a model probability and a two-sided quote.
- **Short forward window.** Six NCAAB dates, six NBA dates plus Dec 26, four NHL dates, seven fill dates. The 3-sport fills come from two dates.
- **In-play fills.** Earlier briefs found many Dec 26 RFQ quotes were taken with games in progress. I did not separate them; the Dec 26 fills fit the additive rule best, so they do not drive its error.
- **Whether production already caps NCAAB probabilities.** A pattern search of `research/live_snipe/*.py` (including `preplacement_gate.py`, 4,060 lines at 01:32 PT) found no cap constant. That is a text search, not a code review.
- **GH-001 and XRES-003.** Both are `launched` queue entries with no results to validate.
- **Prototype.** The Python in section 5.3 was not run.

### Agreement with briefs that finished during this run

- CLA-103 found on Dec 3–25 as a whole that the mid is calibrated, the ask about 1 pp high, and that NCAAB model error sits where the model is above the mid. This brief adds the chronological split: each of those held in Dec 17–23 after being visible by Dec 16.
- CLA-173 measured NBA protected YES floors at −4.4 pp (492 legs, 6 dates) with standard YES props equally weak on the same dates. Section 4.8 reaches the same reading from a different build of the ticket table.
- CLA-177 found a per-same-game-leg price coefficient of 0.0006 (SE 0.0024) on 219 tickets and a curve in the posted multiple as the best price model. That agrees with the null on leg count here. The posted multiple is known only after the quote, so section 4.7 uses the fair multiple, which is known before it.

## 8. Reproduction

Extracts, the exact `jq` programs and check values are in `research/claude_architect/reports/CLA-181_scripts/` (`README.md`, `wf90.jsonl`, `fills_sp.jsonl`). Inputs are the saved extracts of CLA-080, CLA-088, CLA-103, CLA-174 and CLA-175 named in section 3. Nothing outside the reports folder was written.
