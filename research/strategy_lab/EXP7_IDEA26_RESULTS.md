# Exp 7: IDEA-26 staged rolling parlay (PAPER REPLAY ONLY)
Run Sun Nov 29 2026, ~2:20-2:45 AM PT. Scripts: `exp7_collect.py` (public unauthenticated Kalshi GETs only: /markets, /milestones, /candlesticks), `exp7_idea26_staged.py`. Output: `exp7_idea26_results.json`, cache `exp7_cache/`.
Exp number: "Exp 7" was only *proposed* for SCH-P15 in the cycle-3 log and never run, so this uses Exp 7. SCH-P15 can take the next free number.

## Verdict: KILL (high confidence)
**Strongest counter, which stays true even if the numbers had passed:** if the legs have no edge, a cheaper wrapper only loses more slowly. It is not +EV by itself. Here the wrapper is not even cheaper.

1. **Bar failed.** The bar was a median staged/long ratio >= 1.5. Across all 77 tickets, the median was **0.92** (feasible stages, markup 1.011), with a date-clustered CI of **[0.84, 1.31]**. Only 22% of tickets reach 1.5x.
2. **Kill switch tripped.** Only **6 of 77** tickets split into >=3 start-time windows of <=4 legs. **0 of 77** can do that once settlement lag is respected.
3. **Rolling is mostly impossible.** At **348 of 391** start-window boundaries (89%), the earlier window has not settled before the next window kicks off. Under real settlement times, **54 of 77** tickets collapse to a single stage. The median feasible stage count is 1, and the median longest stage is **26 legs**.

## Data
- Candidates: 84 placed rows with >=10 legs and a legs file. Excluded: 3 duplicate add-on orders on the same legs file, 2 in-game tickets, and 2 tickets with no `yes_price`. That leaves **n = 77 tickets** (2,464 legs).
- Leg asks come from three sources:
  - legs file: 2,141
  - `real_legs_graded.json`: 94
  - reconstructed from **public 1-min candlesticks** at placement time: 229 (yes_ask close, or 1 - yes_bid for NO). These cover the `blaine_*` and `kalshi_nov28_*` game-line files, which store no asks. These asks are less certain.
- Game start times come from Kalshi `/milestones` `start_date`. Kalshi's `occurrence_datetime` on NFL markets is start + 3h, so I did not use it.
- Leg settlement times come from `/markets` `settlement_ts`. For not-yet-settled legs (18 tickets, including Nov 29 NFL), I used the sport's median start-to-settlement lag from this sample: NBA 2.52h, NHL 2.90h, NFL 3.32h, CFB 3.62h, CBB 2.07h.
- **Long-quote comparison.** I used the **accepted fill `yes_price`** of each placed ticket, which is the maker quote we actually took, converted to a net multiple 1/(P·(1+0.07·(1-P))).
  - I never used `posted_mult` or 1/prod(asks).
  - `quoted_mult` exists only on Nov 29 T1-T4, and there it equals 1/yes_price (1000/1250/1000/1000).
  - Implied long markup (yes_price / prod asks) has a median of 1.747. By leg count: 10-12 legs 1.13 (n=7), 13-20 legs 1.21 (n=14), 21-40 legs 1.77 (n=35), 41+ legs 3.30 (n=21).
- **Fee check.** 0.07·C·P·(1-P) reproduces the `fees` field on 91 placement rows: 82 within $0.0001, median ratio 1.0005. The one outlier is blaine_nov27_anytimeTD (-$0.017).
  - T1: 0.07 × 963.63 × 0.001 × 0.999 = $0.06739 vs $0.06747 recorded.
  - **No cent rounding is visible on combos** (0 of 91 match ceil-to-cent). So the "$1-stake rounding" worry is at most about $0.0001 per order on combos.
  - Whether single-market orders round up to the cent is NOT verified from our data. I ran both variants (`_cent`).

## Method
- **Exact windows:** legs grouped by identical game start time. This is the finest split possible and ignores settlement.
- **Feasible stages:** a greedy chain. A new stage starts only when the next game kicks off at least 5 min after every leg of the current stage has settled.
- **Stage price:** prod(asks) × markup.
  - 1 leg: 1.000 (single market).
  - 2-4 legs: m ∈ {1.000, 1.011, 1.044} (the Exp 6 2-4 median and IQR).
  - Stages longer than 4 legs, which bunching forces, use the Exp 6 bucket medians: 5-7 legs 1.121 (n=2), 8-12 legs 1.112, 13-20 legs 1.334, 21-40 legs 2.034, 41+ legs 2.778.
  - Each stage pays the taker fee. Proceeds roll into the next stage.
- Ratio = staged net multiple / long net multiple. CI = bootstrap of the median over placement dates (4,000 resamples).

## Results (ratio staged / actual long, net of fees)
| variant | median | date-clustered 95% CI | share >= 1.5 |
|---|---|---|---|
| exact windows, m=1.000 | 0.950 | [0.879, 1.205] | 28.6% |
| exact windows, m=1.011 | 0.925 | [0.854, 1.156] | 27.3% |
| exact windows, m=1.044 | 0.856 | [0.800, 1.050] | 26.0% |
| feasible stages, m=1.000 | 0.920 | [0.850, 1.306] | 22.1% |
| feasible stages, m=1.011 | 0.920 | [0.839, 1.306] | 22.1% |
| feasible stages, m=1.044 | 0.920 | [0.819, 1.306] | 22.1% |
| feasible, m=1.011, fee ceil to cent | 0.915 | [0.829, 1.303] | 22.1% |
| singles, idealized (each leg its own stage, ignores simultaneity) | 1.228 | [0.989, 1.606] | 41.6% |
| singles, idealized, fee ceil to cent | 1.163 | [0.938, 1.541] | 37.7% |

**Subsets:**
- Tickets with >=2 feasible stages (n=23): feasible m=1.011 gives **0.890** [0.740, 0.972].
- The 6 tickets that satisfy the idea as written (>=3 windows, all <=4 legs), ignoring settlement lag: m=1.011 gives **0.877** [0.852, 0.919], and m=1.000 gives 0.919. Staging **loses** even here.
  - Their long combos were already near fair (implied markup 1.06-1.24).
  - Every stage pays roughly 0.07·(1-P) of cost in fees, so 5-7 stages pay compounded fees, against one ~7% fee on the long combo.
  - 4 of these 6 are `blaine_*` tickets with candle-reconstructed asks.
- **Singles cannot be done:** a singles chain is feasible on **0 of 77** tickets, because legs in the same game or window cannot be rolled. Even the idealized singles median, 1.23, misses the 1.5 bar.

**Nov 29 NFL T1-T4** (feasible m=1.011, estimated settle):
| ticket | windows (exact) | feasible stages | ratio |
|---|---|---|---|
| T1 | 27/4/8/4 legs | 39 + 4 legs | 0.851 |
| T2 | 18/2/6/3 legs | 26 + 3 legs | 0.861 |
| T3 | 21/4/8/4 legs | 33 + 4 legs | 0.973 |
| T4 | 21/4/6/3 legs | 31 + 3 legs | 1.074 |

The 10 AM PT games (18:00Z) do not settle before the 1:05/1:25 PM PT kickoffs. Only SNF (5:20 PM PT) is a real roll point, with about 36 min of slack.

## Kill-check summary
- Tickets that split into >=3 windows of <=4 legs: **6/77** (exact) and **0/77** (feasible).
- Tickets with a window of >4 legs: **71/77**. Median largest window: **13 legs**.
- Feasible stage counts: 1 stage 54, 2 stages 10, 3 stages 9, 4 stages 4. The forced longest stage has a median of 26 legs, range 5-96.
- Settlement lag: 89% of window boundaries cannot be rolled. **Practicality is killed independently of the paper multiple.**

## Caveats
- Stage markups for >4 legs come from Exp 6 bucket medians, which are mostly same-game combos.
- The 2-4 leg markup rests on n=8, only 2 of them cross-game.
- 229 asks are candle reconstructions.
- None of this changes the conclusion: the binding constraints are bunching, settlement and per-stage fees, not the markup assumption.
