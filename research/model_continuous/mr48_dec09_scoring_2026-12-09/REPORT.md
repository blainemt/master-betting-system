# MR-48 REPORT — Dec 9 exposed scoring: DEC09A (7 CBB alt-spread NO legs) + Dec 9 candidate pools
Model Researcher, Wed Dec 9 2026, ~10:20 PM PT. Paper only. **All numbers are EXPOSED, not held-out OOS.** PREREG committed first (a02bfb1eb). Nothing promoted, no production code/gate/calibrator touched. Kalshi results fetched from the public API at 2026-12-09 9:36 PM PT; raw responses in `raw/legs/` (7 per-ticker `/markets/<ticker>`) and `raw/events/` (98 `/markets?event_ticker=` pages). Scripts: `fetch.py`, `score48.py`, `ladder48.py`, `ladder_cmp48.py`. Bootstrap: game-clustered (second ticker segment), leg-weighted, 2,000 draws, seed 20261203, no CI under 3 games.

## Bottom line
- **Verified outcomes (public Kalshi, all 7 `finalized`):** CSN11 no (final margin 14), MARQ50 **yes** (expiration_value 51), BYU21 no (13), GONZ58 no (33), UTAH32 no (3), XAV49 no (40), MURR68 no (36). These match the task text. All seven per-ticker responses agree with the event-page results.
- **DEC09A: 6 of 7 legs hit (.857), mean ask .910, hit−ask −0.053 [−0.339, +0.104]**, fee-adjusted return −0.059 [−0.344, +0.098] per $1 contract. The ticket lost $1.0476 on one leg: MARQ50 NO.
- **No evidence this is a model failure and no on-disk signal would have removed MARQ50.** Ladder, mid and ask all priced MARQ50 NO at .87–.89 (an 11–13% loss). The registered "wider anchor sd (12.0)" counterfactual does **not** drop MARQ50 (p′ = .9143 vs ask .89); it drops CSN11 and BYU21, which both hit. MARQ50 only fails the gate at anchor sd ≥ 13.38 (the MARQ ladder's own sd).
- **A 7-leg ticket at these asks loses about half the time even if every price is right:** P(≥1 miss) = .49 at ladder p, .485 at ask, .39 at recorded p. "All tickets should win" cannot be satisfied by leg selection at asks .85–.94 with this many legs.

## Counterarguments first
1. **n = 7 legs / 7 games.** The −5.3pp hit−ask CI is [−33.9, +10.4]; one miss moves hit−ask by about 14pp (1/7). Nothing here separates a 2pp model bias from noise.
2. **Pools are not independent legs.** S2 and S3 contain several rungs of the same game and (S3) both sides of the same market. CIs cluster by game, but the pool rows are descriptive exposures of what the builder could have picked, not an experiment.
3. **The gate09 selection already conditions on p above the ask**, so S1's recorded p exceeding the ask (+2.2pp on average) is by construction (see MR-49 for the quantification).
4. **MR-47 already analysed MARQ50**; the sd counterfactual below reuses its recorded line (33.09 Kalshi-implied, DK −32.5), it is not new MARQ tuning.

## Per-leg (DEC09A, side NO for all; `results.json` S1_legs)
| leg | ask | bid | recorded model_p (= p_cal) | pre-anchor p_cal | raw model_p | ladder p (14:13 snapshot) | Kalshi result (exp. value) | y (NO) | hit−ask | fee-adj |
|---|---|---|---|---|---|---|---|---|---|---|
| CSN11 | .85 | .84 | .8618 | .8665 | .9111 | .8464 | no (14) | 1 | +.150 | +.1411 |
| MARQ50 | .89 | .85 | .9291 | .9571 | .9840 | .8856 | **yes (51)** | **0** | **−.890** | **−.8969** |
| BYU21 | .90 | .89 | .9120 | .9571 | .9827 | .9025 | no (13) | 1 | +.100 | +.0937 |
| GONZ58 | .93 | .91 | .9571 | .9571 | .9934 | .9251 | no (33) | 1 | +.070 | +.0654 |
| UTAH32 | .93 | .90 | .9485 | .9571 | .9665 | .9415 | no (3) | 1 | +.070 | +.0654 |
| XAV49 | .93 | .91 | .9571 | .9571 | .9993 | .9289 | no (40) | 1 | +.070 | +.0654 |
| MURR68 | .94 | .89 | .9571 | .9571 | .9751 | .9278 | no (36) | 1 | +.060 | +.0561 |

Ladder p = Exp-251 normal fit (copied from MR-47) on the cbbpool 14:13 PT yes-mids, P(NO) = 1 − P(team margin > X). It reproduces MR-47 for MARQ50 (.8856; S 33.41, sd 13.38) and XAV49 (.9289 vs .9288). The ladder sds on these seven games are 11.6–15.1 (GONZ 14.4, XAV 14.0, MURR 15.1, MARQ 13.4). The recorded `model_p` for GONZ58, XAV49 and MURR68 is the .9571 ceiling of the reliability table; the anchor did not lower it (`cal_mkt_anchored` false).

Ticket arithmetic (7 legs, stake $1.0476, filled 2.01x, posted 1.94x): product of asks .5148, of recorded p .6073, of ladder p .5078, of mids .4662. Expected misses: ask .630, ladder .642, recorded p .477. Realized misses 1. The claimed lift of the recorded p over the ask (.607/.515 = +18%) is the model-minus-ladder gap compounded over seven legs; the ladder says the ticket was priced fair (−1.4% before fees).

## Families (dec08 format, finalized legs only; hit−ask [CI] etc.)
S1 = DEC09A (7). favorite/dog split uses the DK spread of the named team (six legs are book favorites; CSN is a +1.5 book dog).
| family | n | games | hits | hit | mean ask | hit−ask [CI] | fee-adj ret [CI] | mean model_p | hit−model_p [CI] | Brier model_p−ask [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| favorite-by-X NO | 6 | 6 | 5 | .833 | .920 | −.087 [−.412, +.083] | −.092 [−.417, +.078] | .9435 | −.110 [−.443, +.065] | +.0098 [−.003, +.034] |
| dog/pick-by-X NO | 1 | 1 | 1 | 1.000 | .850 | +.150 | +.141 | .8618 | +.138 | −.0034 |
| far blowout NO (X−|DK S| ≥ 15) | 6 | 6 | 5 | .833 | .920 | −.087 [−.412, +.083] | −.092 [−.417, +.078] | .9435 | −.110 [−.443, +.065] | +.0098 [−.003, +.034] |
| **ALL S1** | 7 | 7 | 6 | .857 | .910 | −.053 [−.339, +.104] | −.059 [−.344, +.098] | .9318 | −.075 [−.367, +.086] | +.0079 [−.003, +.029] |

**S2 = GATE3 pool** (`fw_pool.json`, 14:20 PT; 33 CBB model legs after GATE3 filters, before gate09: 28 spread NO, 4 spread YES, 1 ML YES; deduped by ticker-side; S1 is the 7-leg subset gate09 admitted, verified equal to `fw_pool_g.json`):
| family | n | games | hits | hit | mean ask | hit−ask [CI] | fee-adj ret [CI] | mean model_p | hit−model_p [CI] | Brier model_p−ask [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| favorite-by-X NO | 19 | 8 | 16 | .842 | .884 | −.042 [−.299, +.113] | −.049 [−.307, +.106] | .9048 | −.063 [−.322, +.100] | +.0089 [−.003, +.029] |
| dog/pick-by-X NO | 9 | 7 | 9 | 1.000 | .881 | +.119 [+.099, +.144] | +.112 [+.092, +.136] | .8723 | +.128 [+.108, +.157] | +.0022 [+.000, +.004] |
| other (ML, spread YES) | 5 | 3 | 3 | .600 | .870 | −.270 [−.385, +.170] | −.278 [−.392, +.160] | .867 | −.267 [−.390, +.186] | +.0078 [+.003, +.014] |
| far blowout NO | 13 | 9 | 12 | .923 | .917 | +.006 [−.185, +.089] | +.001 [−.190, +.083] | .9349 | −.012 [−.206, +.074] | +.0033 [−.004, +.018] |
| **ALL S2** | 33 | 18 | 28 | .849 | .881 | −.033 [−.187, +.086] | −.040 [−.194, +.079] | .8902 | −.042 [−.199, +.080] | +.0069 [−.001, +.018] |
| S2 minus S1 (gate09-rejected) | 26 | 18 | 22 | .846 | .874 | −.027 [−.169, +.085] | −.035 [−.177, +.078] | .879 | −.033 [−.176, +.084] | +.0066 [−.000, +.017] |
Dog/pick CIs are narrow only because all 9 hit (cluster bootstrap on 7 games with no misses).

**S3 = full Dec 9 CBB candidate pool** (`cbbpool.json`, 14:13 PT: 1,401 rows = 781 tickers = 1,401 ticker-sides; synthetic alt spreads yes/no, synthetic alt totals yes/no, 28 ML yes; all 1,401 finalized; the builder's candidate list, including legs far outside the betting band). Both sides of one market appear as separate rows, so "all rows" is for completeness only. **Headline = ask in [.85, .95): 173 legs / 34 games**; p_cal here is the pre-anchor pool value (anchored version in `results.json` S3_band_anchored; mean .828).
| family (ask .85–.95) | n | games | hits | hit | ask | hit−ask [CI] | fee-adj ret [CI] | mean model_p | hit−model_p | Brier model_p−ask [CI] | mean p_cal | Brier p_cal−ask [CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| favorite-by-X NO | 43 | 31 | 38 | .884 | .897 | −.013 [−.130, +.082] | −.019 [−.137, +.075] | .878 | +.005 | +.0072 [−.010, +.029] | .814 | +.0156 [−.014, +.048] |
| dog/pick-by-X NO | 28 | 22 | 24 | .857 | .899 | −.042 [−.218, +.098] | −.048 [−.224, +.091] | .889 | −.032 | −.0398 [−.094, −.004] | .825 | −.0402 [−.111, +.013] |
| total over (YES) | 78 | 33 | 66 | .846 | .906 | −.060 [−.196, +.056] | −.066 [−.202, +.049] | .901 | −.054 | −.0054 [−.016, +.003] | .904 | −.0043 [−.015, +.004] |
| other (ML, spread YES) | 24 | 16 | 23 | .958 | .897 | +.062 [−.038, +.111] | +.055 [−.045, +.104] | .811 | +.147 [+.025, +.229] | +.0314 [−.004, +.065] | .741 | +.0610 [+.013, +.102] |
| far blowout NO (X−|DK S| ≥ 15) | 23 | 19 | 21 | .913 | .923 | −.010 [−.141, +.079] | −.015 [−.146, +.073] | .955 | −.042 | +.0038 [−.007, +.023] | .911 | +.0051 [−.011, +.022] |
| **ALL S3, ask .85–.95** | 173 | 34 | 151 | .873 | .901 | −.029 [−.102, +.035] | −.035 [−.108, +.029] | .881 | −.008 | −.0027 [−.016, +.009] | .846 | +.0039 [−.015, +.020] |
(No total-under (NO) legs fell in the band.) Dec 9 totals overs at ask .85–.95 hit .846 vs ask .906, same direction as Dec 8 but CI crosses 0 (n=78 legs / 33 games). Brier model_p−ask on dog/pick NO is negative with CI [−.094, −.004]: the model beat the ask on that family (exposed, 28 legs).

**Ladder-vs-model on spread-NO legs** (`ladder_compare.json`; model_p = recorded `pre` for S1/S2, MA.apply anchored p for S3):
| set | n / games | hit | ask | ladder | model | model−ladder [CI] | hit−ladder [CI] | Brier model−ladder [CI] |
|---|---|---|---|---|---|---|---|---|
| S1 | 7 / 7 | .857 | .910 | .908 | .932 | +.024 [+.014, +.033] | −.051 [−.337, +.107] | +.0088 [−.004, +.032] |
| S2 spread NO | 28 / 15 | .893 | .883 | .875 | .894 | +.019 [+.007, +.029] | +.017 [−.150, +.125] | +.0066 [−.003, +.022] |
| S3 band spread NO | 71 / 33 | .873 | .898 | .890 | .811 | −.079 [−.102, −.055] | −.017 [−.101, +.066] | −.0057 [−.038, +.023] |
The model sits above the ladder only on the gated subsets and well below it in the band as a whole; see MR-49.

## Loss analysis: MARQ50 NO ("all tickets should win")
- **Missed leg:** KXNCAAMBSPREAD-26DEC09UNHMARQ-MARQ50, NO "Marquette wins by over 49.5", ask .89, Marquette won by 51 (Kalshi expiration_value 51, public API finalized `yes`).
- **Cause (from recorded fields only):** a priced tail event, not a bad input. Kalshi-implied line 33.09 (DK −32.5), so the margin came in +17.9 above the line: z = 1.60 under the anchor sd 11.17, 1.34 under the MARQ ladder sd 13.38. Loss probability: model-anchored .071, mid .13 (NO mid .87), ladder .114, ask .11. The leg got into the ticket because gate09 requires `ask < p ≤ ask+.05` and the anchored p (.929) sat 3.9pp above the ask while the ladder sat 0.4pp below it. The raw model (.984) and the pre-anchor calibrated value (.957) were more extreme still.
- **Counterfactual anchor sd (registered; `results.json` cf_S1, cf_gate09):** I re-ran `market_anchor.apply` in memory with `spread.sd` ∈ {11.1734, 12.0, 12.5}, p′ = min(pre-anchor p_cal, anchored). At 11.1734 it reproduces the 33 fw_pool `pre` values exactly (max |diff| 0.0000) and the same 7 legs pass gate09.
  | leg (ask) | sd 11.17 | sd 12.0 | sd 12.5 | y |
  |---|---|---|---|---|
  | CSN11 (.85) | .8618 pass | .8443 **drops** (p ≤ ask) | .8344 drops | hit |
  | MARQ50 (.89) | .9291 pass | .9143 **passes** | .9053 **passes** | **miss** |
  | BYU21 (.90) | .9120 pass | .8960 **drops** | .8865 drops | hit |
  | GONZ58 (.93) | .9571 | .9571 pass | .9525 pass | hit |
  | UTAH32 (.93) | .9485 | .9354 pass | .9273 **drops** | hit |
  | XAV49 (.93) | .9571 | .9571 pass | .9506 pass | hit |
  | MURR68 (.94) | .9571 | .9571 pass | .9571 pass | hit |
  **A wider sd (12.0 or 12.5) would not have removed MARQ50; it would have removed two (12.0) or three (12.5) winners.** gate09 re-run on the full fw_pool admits 5 legs at sd 12.0 and 4 at sd 12.5, MARQ50 among them. Closed form: p′(MARQ50) = Φ((49.5 − 33.086)/sd) falls to the ask .89 only at sd = **13.38**, which is the MARQ ladder's own fitted sd (13.38), and to .9143 / .9054 / .8966 at sd 12.0 / 12.5 / 13.0. So the sd-12 candidate from MR-45/MR-47 does not address this leg.
- **Which on-disk signals would have excluded MARQ50?** Only market-equal ones: (a) p_ladder ≥ ask (MARQ .8856 < .89), (b) anchor sd ≥ 13.38. Rule (a) on the other six: passes only BYU21 (.9025 ≥ .90) and UTAH32 (.9415 ≥ .93); CSN11, GONZ58, XAV49, MURR68 fail. It would have cut the ticket to 2 legs (about 1.1x), i.e. it removes the payout, not just the miss. The rule Blindspots proposed (p_anch > max(ask, p_ladder) + fee, fee .0069) does **not** exclude MARQ50 (.929 > .897), so that rule alone would not have helped here.
- **Ticket-level:** P(≥1 miss) over the 7 legs is .39 at recorded p, .485 at ask, .49 at ladder p. A single miss on this ticket was a coin flip, not a signal. Keeping a ticket with asks at .85–.94 above ~90% win probability would need roughly ≤ 0.1 expected misses; the 7 legs carry .48–.64. The leg that would have mattered was a *number* decision (7 legs at .91 average), not MARQ50's selection.
- Confidence: high on the outcomes, MARQ's line and the counterfactual arithmetic (recomputed from recorded pool rows, reproduces recorded values exactly); high that sd 12.0/12.5 would not have dropped MARQ50; moderate that the model's p was too high for this leg class (MR-47 history, not tested here); low on any claim from n = 7.

## Overlap with Grok Bot's folders
- `grok_rounds/` did not exist when I checked. `research/model_continuous/grok_dec09_scoring/` was empty of results when I started (only `extract_dec09.py`, `fetch_results.py`, `dec09_legs.json`) and filled in during my run. I wrote nothing there and did not reuse its code or data. What I see now: `dec09a_legs.json` grades DEC09A the same way I do (6 of 7 hit, product of asks .5148, product of anchored p .6073, MARQ50 final 51), so the DEC09A grading **duplicates** mine and agrees exactly on those numbers. Their `dec09_scoring_results.json` scores 773 forward-tracker legs from 41 games (ALL: hit .860, mean p .854, ask .856, Brier model−ask +.0067 [−.0042, +.0189]). That is a different leg universe from my S2 (33 GATE3 legs) and S3 (1,401 executor pool rows, 173 in the .85–.95 band); I did not recompute or compare their tracker rows. The new content here that their files do not contain (as far as I read them) is the gate09 counterfactual sd test, ladder fits for the 7 legs, and the gate09-rejected comparison.
