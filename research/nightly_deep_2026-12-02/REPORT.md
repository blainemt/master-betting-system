# Nightly deep pass — December 2, 2026 Pacific

No promotion or rollback. Dec 1 provided a new 51-game college shadow cohort, but only one date against a 30-date minimum. The tempo challenger did not distinguish itself from its baseline in 64 historical evaluation games. All loss differences below are model or candidate minus the same-side ask; negative is better. Intervals are 95%.

## Grading (Dec 1)

The standard `data/paper_trial_2026-11-06_to_2026-12-05/days/2026-12-01/` freeze was absent when checked. `research/daily_grading_2026-12-01/frozen_grade.log` says 0 legs, and is a morning run, not an evening-slate grade. No broader Dec 1 paper candidate inventory was established; absence from the checked locations does not prove that none exists elsewhere. The CBB shadow source below is a separate cohort. The six ticket receipts were recorded before their games, but individual leg ask timestamps are not individually established, and five stored calibrated values differ from a fresh `cal_prob` replay on the recorded ask. Accordingly this is a selected-ticket replay of current production, not proof that each replayed mapping was issued at that exact ask, and not a preregistered primary calibration test. Each ticker-side is deduplicated across overlapping tickets; native Kalshi final binary results were returned for all 49. Game-cluster bootstrap 10,000 draws, one date and only 3–6 game clusters per segment. [Receipts and calculations](ticket_results.json).

| Sport / selected ticket market | Sides / games | Production − ask Brier [game CI] | Production − ask log loss [game CI] |
|---|---:|---:|---:|
| NBA / KXNBA3PT | 10 / 3 | +0.00308 [+0.00102, +0.00506] | +0.00653 [+0.00234, +0.01055] |
| NBA / KXNBAAST | 5 / 4 | +0.00194 [-0.00084, +0.00814] | +0.00584 [-0.00114, +0.01844] |
| NBA / KXNBAPTS | 4 / 3 | +0.00581 [+0.00056, +0.00925] | +0.01790 [+0.00345, +0.02891] |
| NBA / KXNBAREB | 17 / 6 | +0.00139 [+0.00008, +0.00354] | +0.00341 [+0.00057, +0.00752] |
| NHL / KXNHLPTS | 13 / 3 | -0.00169 [-0.01363, +0.00521] | -0.00382 [-0.02835, +0.00890] |

Ledger settlement for the six Dec 1 tickets: T1a −$1.0145; T2a −$1.0149; T3a +$0.8722; H50 −$1.0357; H100 −$1.0491; H250b −$1.0339. The six cost $6.1659 including fees, returned $1.89, and realized −$4.2759, or **−69.35% ROI on all-in combo cost**. This is ticket-level ROI at actual combo fills, not single-leg ROI at quoted asks. The ledger inventory is not asserted to cover every older multi-day ticket containing a Dec 1 leg.

The separate recorder cohort uses last valid T−60 asks and final-score-derived contract outcomes, not native settlement receipts or forecasts issued before play. It contains both sides and multiple dependent strikes. The promoted NBA/NHL game-line mapping returns the same ask on each row, so production−ask Brier and log loss and their game intervals are identically zero by construction:

| Recorder market | Sides / games | Production − ask Brier / LL [game CI] | Reconstructed model − ask Brier [game CI] / LL [game CI] |
|---|---:|---|---|
| nba / SPREAD | 526 / 8 | 0 [0, 0] / 0 [0, 0] | +0.00053 [-0.03821, +0.04049] / +0.01239 [-0.08182, +0.11467] |
| nba / TOTAL | 464 / 8 | 0 [0, 0] / 0 [0, 0] | +0.01306 [-0.03883, +0.06646] / +0.04297 [-0.09041, +0.19708] |
| nhl / SPREAD | 72 / 9 | 0 [0, 0] / 0 [0, 0] | +0.01999 [+0.00289, +0.03816] / +0.04876 [+0.00555, +0.09522] |
| nhl / TOTAL | 162 / 9 | 0 [0, 0] / 0 [0, 0] | -0.00702 [-0.01395, -0.00036] / -0.01825 [-0.03565, -0.00141] |

The one-date NHL reconstructed spread warning and total improvement are exposed diagnostics, not proof of a live mapping change. No independently verified pregame game-line model issue is implied by the reconstruction. [Recorder results](recorder_results.json).

## Prereg scoring

The Dec 1 calibration freeze was committed 01:09:00 PT (fc32a0e91), before the Dec 1 games. Its college rule is an ask blend and college has no current `cal_prob` production comparator. We matched same-run shadow forecast and exact YES ask observations after the freeze and before the scheduled start, with the same frozen-model hash, then obtained binary native results and settlement timestamps after the freeze. Earliest eligible post-freeze observation per ticker-side; no claim of fills. Forecast-custody and exact contract semantics still need independent audit before promotion. The shadow model is not the crew-foul experiment. [Source receipts](cbb_prereg_receipts.json.gz), [scoring](cbb_prereg_results.json).

| Dec 1 frozen calibration / college | Sides / games / dates | Candidate − ask Brier [game CI] | Candidate − ask LL [game CI] |
|---|---:|---:|---:|
| CBB spread | 750 / 51 / 1 | -0.00105 [-0.00201, -0.00024] | -0.01261 [-0.03061, -0.00130] |
| CBB total | 896 / 51 / 1 | -0.00382 [-0.01017, +0.00086] | -0.03431 [-0.08395, +0.00053] |
| CBB winner | 93 / 51 / 1 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

The minimum is 100 games **and 30 dates per cell**. Each CBB cell has 51 games on one date, so date-bootstrap CIs and date-based Holm tests are not estimable; the family has 24 tests with missing tests p=1 and a five-set correction for this freeze. Game CIs are sensitivity only, and a winner rule with weight zero is ask-identical. No CFB, NBA/NHL game or NBA/NFL high-prop primary pair satisfying the same freeze/custody requirements was located for the Dec 1 freeze. For five selected Dec 1 NBA high-prop ticket sides across four games, the frozen candidate−production = candidate−ask Brier is +0.00280 [+0.00217, +0.00385] and LL +0.02026 [+0.01843, +0.02294]; this separate ticket sensitivity lacks authenticated individual ask times and is ineligible for the primary gate. [All five frozen-set ticket sensitivities](prereg_results.json).

For both Nov 29 calibration sets, the earlier authenticated Nov 29 paper sample remains 39 NBA high-prop sides / 8 games / 1 date and 85 NFL high-prop sides / 4 games / 1 date, with no additional qualifying primary paper cohort located for Nov 30 or Dec 1. Nov 29 v1 NBA candidate−ask Brier −0.00024 [−0.00698, +0.00209], LL −0.00054 [−0.02555, +0.00986]; v2 +0.00049 [−0.00507, +0.00396], +0.00127 [−0.01832, +0.01094]. Both NFL sets +0.00094 [−0.00255, +0.00339], +0.00441 [−0.00686, +0.01230]. The Nov 30 v1/v2 primary paper sets have zero located qualifying sides; the four game-line cells in each earlier set also have zero qualifying primary pairs in the located paper source. The Nov 29/30 rules have 12 endpoint tests per set, missing tests p=1, with their own frozen 1–4-set correction and minimum 100 games / 30 dates; no date-based corrected significance can be established. Older Nov 30 ticket results are separate ineligible sensitivities in the previous report. This is not a repository-wide census of every possible archive.

The Nov 29 road-trip, Nov 30 goalie rebound × skater share, and Dec 1 CBB crew-foul experiments require independently frozen pregame features **and predictions**. None was located for later settled games in the checked sources: accrued authenticated forward predictions 0 for each; no forward effect, CI or Holm result can be computed. The Dec 1 crew experiment did score 325 exposed later historical games in the previous pass, but that replay is not post-prereg prospective evidence. A broader archive search remains open. No promotion.

## Health/Rollbacks

The table uses the latest seven observed game dates and previous seven where available, 3,000 date-cluster bootstrap draws. Reconstructed NBA/NHL game lines and college replays are exposed retrospective model predictions with recorded asks; paper probabilities are a current-mapping replay on earlier frozen sides. Values are not newly issued forecasts. Dates end Dec 1 only for NBA/NHL reconstruction, Nov 29 for paper, and Nov 27 for the college replay. None is a sealed OOS certification. Multiple monitored cells are unadjusted; directional intervals are warnings.

| Scope | Latest sides / dates | Model − ask Brier [date CI] | Model − ask LL [date CI] | Prior Brier / LL |
|---|---:|---:|---:|---:|
| college_replay / cbb / spread | 3845 / 11-21–11-27 | +0.01070 [+0.00445, +0.01701] | +0.02879 [+0.01162, +0.04496] | +0.01398 / +0.03998 |
| college_replay / cbb / total | 5416 / 11-21–11-27 | +0.00513 [+0.00022, +0.00886] | +0.01482 [+0.00298, +0.02446] | +0.00449 / +0.00860 |
| college_replay / cbb / winner | 592 / 11-21–11-27 | +0.01670 [+0.00654, +0.02576] | +0.04406 [+0.01721, +0.06830] | +0.00599 / +0.02863 |
| college_replay / cfb / spread | 2268 / 11-18–11-27 | +0.00769 [+0.00503, +0.02849] | +0.02308 [+0.01749, +0.06167] | +0.01397 / +0.03326 |
| college_replay / cfb / total | 1577 / 11-18–11-27 | +0.00395 [-0.02317, +0.01113] | +0.01229 [-0.05952, +0.03063] | +0.01610 / +0.03798 |
| college_replay / cfb / winner | 154 / 11-18–11-27 | +0.01433 [+0.00791, +0.06497] | +0.03544 [+0.01206, +0.17160] | +0.01350 / +0.02738 |
| paper / nba / prop | 11476 / 11-22–11-29 | -0.00025 [-0.00049, -0.00003] | -0.00080 [-0.00140, -0.00023] | +0.00016 / +0.00032 |
| paper / nfl / game | 604 / 11-19–11-29 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | +0.00000 / +0.00000 |
| paper / nfl / prop | 2345 / 11-19–11-29 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | +0.00000 / +0.00000 |
| paper / nhl / prop | 2063 / 11-22–11-29 | -0.00063 [-0.00129, -0.00006] | -0.00251 [-0.00407, -0.00105] | +0.00001 / -0.00020 |
| reconstructed / nba / SPREAD | 3486 / 11-24–12-01 | +0.01264 [-0.00636, +0.03087] | +0.03147 [-0.01610, +0.07797] | +0.01424 / +0.03409 |
| reconstructed / nba / TOTAL | 3074 / 11-24–12-01 | +0.00737 [-0.01051, +0.02007] | +0.01539 [-0.03389, +0.05132] | +0.02837 / +0.07728 |
| reconstructed / nhl / SPREAD | 480 / 11-24–12-01 | +0.00586 [-0.00076, +0.01263] | +0.01466 [-0.00302, +0.03173] | +0.00684 / +0.02047 |
| reconstructed / nhl / TOTAL | 1080 / 11-24–12-01 | -0.00164 [-0.00411, +0.00171] | -0.00546 [-0.01059, +0.00020] | +0.00164 / +0.00589 |

CBB spread/total/winner and CFB spread/winner remain above ask on both replay date intervals, but that replay stops Nov 27. NBA reconstructed spread latest intervals and latest-minus-prior intervals span zero; Dec 1 NHL reconstructed total reverses the prior one-day Brier warning, while its latest-seven-date intervals span zero. NBA ticket rebounds remain an exploratory selected warning in the grading table; NBA 3-point and points selected tickets also have both game CIs above zero on only three games each. NHL Dec 1 reconstructed spread is above ask on both game intervals across nine games, a new one-date warning. The fitted NFL prop blend is not production and remains +0.00235 [+0.00044, +0.00482] Brier and +0.00583 [+0.00193, +0.01246] LL versus ask on 1,098 sides / 3 dates; production NFL game and prop zeros are ask fallback, not skill. The NBA total latest-minus-prior intervals indicate improvement, not degradation; see [health details](analysis_results.json) and [earlier-date-only blends](walkforward_results.json).

Fresh Dec 1 CBB shadow **raw model**, separate from the candidate above, compared with the same ask and native outcomes:

| Market | Sides / games / dates | Shadow − ask Brier [game CI] | Shadow − ask LL [game CI] |
|---|---:|---:|---:|
| spread | 750 / 51 / 1 | -0.00498 [-0.02128, +0.01112] | -0.03231 [-0.10449, +0.02390] |
| total | 896 / 51 / 1 | -0.00588 [-0.02869, +0.01206] | -0.03859 [-0.12797, +0.02527] |
| winner | 93 / 51 / 1 | +0.00734 [-0.02210, +0.04062] | +0.04189 [-0.04259, +0.15831] |

The shadow source is a different frozen CBB model from the old exposed replay and is not a comparable multi-date rolling window. No new CFB or NFL game dates were found in the checked sources. No rollback: the flagged replays are exposed, the selected ticket asks lack independent leg-level time custody, and the small single-date diagnostics do not establish deterioration of an independently issued promoted mapping after its promotion. No operational certificate or production config was changed.

## Calibration refits/preregs

The new [calibration preregistration](CALIBRATION_PREREG.md) and [exact frozen coefficients and input hashes](frozen_refits.json) were committed 01:30:17 PT on Dec 2 (acc3dad6c), before Dec 2 games. Fits use only games through Dec 1 PT. NBA/NHL game fits are reconstructed, prop data end Nov 29, and college source ends Nov 27; college has no live cell. All are exposed training and cannot support same-data promotion. The new prereg fixes a 24-test Holm family, six-set correction, 100-game / 30-date gates and pregame custody.

| Candidate cell | Fixed coefficients | Training sides / games |
|---|---|---:|
| cbb / spread | w=0.05 | 14238 / 1140 |
| cbb / total | w=0.19 | 19008 / 1145 |
| cbb / winner | w=0.00 | 2016 / 1034 |
| cfb / spread | w=0.00 | 14528 / 819 |
| cfb / total | w=0.00 | 9897 / 831 |
| cfb / winner | w=0.00 | 1036 / 660 |
| nba / SPREAD | w=0.00 | 16791 / 256 |
| nba / TOTAL | w=0.00 | 14843 / 256 |
| nba / high_prop | intercept=-0.03075245; slope=0.90725169 | 229 / 48 |
| nfl / high_prop | intercept=+0.01863158; slope=0.93533543 | 492 / 18 |
| nhl / SPREAD | w=0.04 | 1976 / 247 |
| nhl / TOTAL | w=1.00 | 4446 / 247 |

Training reliability below groups the **same rows by before-refit probability** (production for NBA/NFL props and game lines, ask for college), then reports n, mean before, mean refit, and observed win rate. Empty bins are omitted. The bucket is based on before probability so the rows remain directly comparable; the high-prop raw-p selection occurs before this grouping. These are in-sample, not forward results. [Machine-readable buckets](reliability.json).

| Cell | Before probability bucket | n | Before mean | Refit mean | Hit rate |
|---|---:|---:|---:|---:|---:|
| cbb/spread | 0.00–0.50 | 10439 | 0.2031 | 0.2034 | 0.1824 |
| cbb/spread | 0.50–0.75 | 2124 | 0.6039 | 0.5983 | 0.5654 |
| cbb/spread | 0.75–0.90 | 741 | 0.8178 | 0.8081 | 0.7908 |
| cbb/spread | 0.90–1.00 | 934 | 0.9542 | 0.9448 | 0.9304 |
| cbb/total | 0.00–0.50 | 9413 | 0.2608 | 0.2614 | 0.2388 |
| cbb/total | 0.50–0.75 | 4318 | 0.6160 | 0.6093 | 0.5994 |
| cbb/total | 0.75–0.90 | 2550 | 0.8221 | 0.8123 | 0.7937 |
| cbb/total | 0.90–1.00 | 2727 | 0.9415 | 0.9302 | 0.9094 |
| cbb/winner | 0.00–0.50 | 970 | 0.2418 | 0.2418 | 0.2619 |
| cbb/winner | 0.50–0.75 | 508 | 0.6024 | 0.6024 | 0.5512 |
| cbb/winner | 0.75–0.90 | 213 | 0.8204 | 0.8204 | 0.7465 |
| cbb/winner | 0.90–1.00 | 325 | 0.9600 | 0.9600 | 0.9785 |
| cfb/spread | 0.00–0.50 | 11063 | 0.2323 | 0.2323 | 0.2302 |
| cfb/spread | 0.50–0.75 | 2516 | 0.6096 | 0.6096 | 0.5910 |
| cfb/spread | 0.75–0.90 | 818 | 0.8094 | 0.8094 | 0.8117 |
| cfb/spread | 0.90–1.00 | 131 | 0.9189 | 0.9189 | 0.8855 |
| cfb/total | 0.00–0.50 | 5331 | 0.2875 | 0.2875 | 0.2782 |
| cfb/total | 0.50–0.75 | 2468 | 0.6015 | 0.6015 | 0.5823 |
| cfb/total | 0.75–0.90 | 1420 | 0.8259 | 0.8259 | 0.8007 |
| cfb/total | 0.90–1.00 | 678 | 0.9250 | 0.9250 | 0.9115 |
| cfb/winner | 0.00–0.50 | 490 | 0.2671 | 0.2671 | 0.2694 |
| cfb/winner | 0.50–0.75 | 283 | 0.6194 | 0.6194 | 0.6078 |
| cfb/winner | 0.75–0.90 | 158 | 0.8168 | 0.8168 | 0.8418 |
| cfb/winner | 0.90–1.00 | 105 | 0.9477 | 0.9477 | 0.9238 |
| nba/SPREAD | 0.00–0.50 | 8269 | 0.2249 | 0.2249 | 0.2218 |
| nba/SPREAD | 0.50–0.75 | 3602 | 0.6217 | 0.6217 | 0.6177 |
| nba/SPREAD | 0.75–0.90 | 1999 | 0.8253 | 0.8253 | 0.8084 |
| nba/SPREAD | 0.90–1.00 | 2921 | 0.9545 | 0.9545 | 0.9315 |
| nba/TOTAL | 0.00–0.50 | 7307 | 0.2335 | 0.2335 | 0.2232 |
| nba/TOTAL | 0.50–0.75 | 2984 | 0.6271 | 0.6271 | 0.6304 |
| nba/TOTAL | 0.75–0.90 | 2453 | 0.8259 | 0.8259 | 0.8113 |
| nba/TOTAL | 0.90–1.00 | 2099 | 0.9339 | 0.9339 | 0.9152 |
| nba/high_prop | 0.00–0.50 | 81 | 0.2907 | 0.2993 | 0.3086 |
| nba/high_prop | 0.50–0.75 | 51 | 0.6165 | 0.5993 | 0.6078 |
| nba/high_prop | 0.75–0.90 | 79 | 0.8410 | 0.8154 | 0.7848 |
| nba/high_prop | 0.90–1.00 | 18 | 0.9000 | 0.8768 | 0.9444 |
| nfl/high_prop | 0.00–0.50 | 31 | 0.3906 | 0.4016 | 0.4516 |
| nfl/high_prop | 0.50–0.75 | 192 | 0.6476 | 0.6431 | 0.6562 |
| nfl/high_prop | 0.75–0.90 | 241 | 0.8300 | 0.8182 | 0.7967 |
| nfl/high_prop | 0.90–1.00 | 28 | 0.9000 | 0.8883 | 0.9286 |
| nhl/SPREAD | 0.00–0.50 | 985 | 0.2498 | 0.2499 | 0.2345 |
| nhl/SPREAD | 0.50–0.75 | 393 | 0.6641 | 0.6636 | 0.6667 |
| nhl/SPREAD | 0.75–0.90 | 534 | 0.8143 | 0.8137 | 0.8202 |
| nhl/SPREAD | 0.90–1.00 | 64 | 0.9219 | 0.9208 | 0.8906 |
| nhl/TOTAL | 0.00–0.50 | 2152 | 0.2015 | 0.1928 | 0.1933 |
| nhl/TOTAL | 0.50–0.75 | 697 | 0.5963 | 0.5836 | 0.5768 |
| nhl/TOTAL | 0.75–0.90 | 795 | 0.8221 | 0.8069 | 0.8075 |
| nhl/TOTAL | 0.90–1.00 | 802 | 0.9629 | 0.9537 | 0.9514 |

## Experiment

NHL referee PP tendency was the primary candidate. Before choosing the fallback, the checked NHL public gamecenter boxscore, landing and play-by-play response for one Dec 1 game lacked `gameInfo.referees`, and a usable prior-crew archive had not been established. After scoring the fallback, a further check found four named officials in the corresponding ESPN NHL game summary. That retrospective summary does not establish prequote crew availability or prior PP rates, but it shows the initial availability check was incomplete: the requested NHL primary hypothesis remains untested and should be pursued using the cached ESPN lead. [Coverage probe](nhl_probe_manifest.json). The preregistered fallback is CBB opponent-adjusted pace mismatch plus centered pace product against real recorded Kalshi total asks, distinct from the previous CBB referee experiment. [Preregistration](EXPERIMENT_PREREG.md) was committed at 01:10:25 PT (931840fec) before this factor was scored. Of 2,101 priced historical total games, 1,145 matched valid game boxes; the fixed prior-only support filters yielded 185 priced games over 9 dates. Initial fitting could not begin until 100 eligible games existed, so 121 games / 7 dates train the first evaluable forecast; 64 games / 2 dates constitute the chronological later test. Both coefficients refit strictly on earlier calendar dates; assignments and quote history remain retrospective, and these are exposed outcomes.

| Factor coefficient | Initial 121-game training estimate [game CI] | Descriptive 64-game later-outcome estimate [game CI] |
|---|---:|---:|
| Absolute adjusted-pace difference / 10 | +0.095 [-0.82834, +0.98130] | -0.307 [-1.20162, +0.56889] |
| Centered pace product | +0.391 [-0.10968, +0.83379] | +0.271 [-0.14668, +0.67048] |

The later-outcome coefficient is descriptive, fit on those later outcomes, not a prospective prediction. Ten thousand game-bootstrap fits per interval; coefficients in the actual expanding forecasts are saved in [results](experiment_results.json).

| Later 64 games | Brier difference [game CI] | Log-loss difference [game CI] |
|---|---:|---:|
| Challenger − baseline | +0.00020 [-0.00139, +0.00175] | +0.00038 [-0.00290, +0.00365] |
| Challenger − ask | +0.00213 [-0.01161, +0.01629] | +0.00423 [-0.02321, +0.03226] |

All four two-sided Holm-adjusted date-bootstrap p-values equal 1.00; only two dates make that sensitivity weak. The fixed ≥4¢ rule selected 16 hypothetical YES contracts, 6 hits, mean cost $0.515625 and ROI −27.27% after rounded per-contract taker fees; asks have no demonstrated fills. This is an inconclusive negative diagnostic, not a proven absence of a factor. Zero post-prereg prospectively frozen feature/prediction cases accrued; no promotion. Forward capture instructions are in the preregistration, and the negative registry and idea backlog were updated.

Verification checked 1,224 Dec 1 recorder sides and 612 complementary pairs, 49 unique ticket sides, 1,739 dated CBB shadow sides, frozen fits, and chronological experiment prediction counts. `tests/test_alt_ladder.py`: 10 passed. Source and contract semantics still require the stated independent custody audit. No bets, RFQs, money movements, Firecrawl, pushes, live-daemon changes, or live-database writes were made.

COMMITS: 931840fec, acc3dad6c, e3eab3e12, c860d1e14

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=CBB spread total winner replay, CFB spread winner replay, NFL fitted prop blend, NBA selected ticket rebounds points 3-point, NHL reconstructed spread; key_learning=The Dec 1 CBB shadow calibration cohort has 1739 settled sides across 51 games but only 1 of the required 30 dates; confidence=moderate
