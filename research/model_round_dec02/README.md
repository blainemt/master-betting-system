# Dec 2 2026 modeling round: tonight's slate (PAPER ONLY)
Snapshot 2026-12-02 16:14 PT (Kalshi asks re-fetched by public GET at build time; ESPN/Kalshi schedule; NBA official injury PDF edition 07_00PM ET + ESPN injuries re-checked). Nothing was placed, no RFQs, no live DB writes, no edits to NBA predict / candidate-builder / cal_prob files. Build: `build_round.py` (legs) then `tickets.py` then `make_md.py`.

## Bottom line (blunt)
1. **No prop leg tonight has a positive fee-adjusted edge after bias adjustment** (724 live untipped prop legs: 0 with edge_adj>0). 14 legs show a small engine edge (>0.5c) only because the model is above the ask; model p is not better than the ask out of sample (Brier +0.0065 to +0.0073 worse at leg level), so I do not credit it.
2. **No ticket from 50x to 1000x has EV >= $1.00 per $1 once measured biases are applied.** Best is the 8-leg diversified ~54x ticket: EV **0.72** per $1 (range 0.43 to 1.03). Under the engine's own cal_p and independence the 50x tickets print 1.03 to 1.05; I do not believe that (see caveats). 1000x pays at most ~668x (maker cap seen on Dec 2 fills), EV 0.23 to 0.34.
3. If Blaine still wants $1 lottery tickets with ~$2 bankroll: take the 50x/100x diversified ones (least fee/maker haircut), at most one of each. Expect to lose the dollar about 98% of the time (joint hit 1.3% at 50x, 0.5% at 100x). These are entertainment, not edge.
4. Confidence: high that EV<1 for 250x+; moderate that EV<1 at 50x/100x (the bias offsets are 1.5-pt estimates with SE ~1.1 pt per family; the sign of 'no edge' is robust, the exact EV is not).

## Which model per market (what I actually used)
| market | model used | probability I trust | why |
|---|---|---|---|
| NBA player props YES/NO (pts, reb, ast, 3PT) | v2 NBA pmf via `serve_cap` (saturated/raw>=.999 dropped), engine `cal_prob` w=0.13 toward ask | **p_adj = ask + -1.5 pt** (pooled measured hit-minus-ask, k_legs Nov 6-29 with Nov 28-29 barred/excluded) | family offsets are statistically homogeneous (Q=9.2 on 11 df, tau=0), so shrunk to the pooled value; NBA YES legs with model .90-.95 hit 76% (n=106) vs ask .86 / model .92; 95+ forecasts hit 82.5% vs 98.2% |
| NHL points NO | v2 NHL pmf, cal w=0.35 | p_adj = ask - 1.5 pt (pooled) | NO side measured hit-ask -1.3 pt (n=2,902) |
| NHL points YES | same, **report only** | p_adj = ask - 4.67 pt (family_offsets.json; cal_p overstated ~3 pt) | hit 54.5% vs ask 59.2%; excluded from tickets |
| NBA game lines | none better than ask | p = ask (edge = -fee) | engine w=0 for nba game; round_6 team-form baseline is a forward-watch only |
| NCAAB (winner/spread/total) | CBB shadow model **not used**: model no better than ask (n~41, Brier diff +0.0005) | p = ask | edge treated as zero |
| NHL game lines | no price-free model exists | none | not listed |

**Bug-class warning for Bet Placer (verified in files):** `pool.py` sets the NO-side bias offset to **minus** the YES offset (an assumption). Measured NO-side offsets are **negative** too (NBA NO hit-ask: ast -1.5, pts -0.8, PRA -2.0, reb -0.1, 3PT -2.5 pt; NHL pts NO -1.3 pt), so its NO p_hist (ask + positive offset) is wrong in sign. Also `placed_Ma.json` (40-leg, posted 274x, filled 183x all-in) carries stored cal EV 6.87, but that uses raw `model_p` 0.92 to 0.97 for NO legs and CBB reliability p 0.97 to 0.99 against asks of 0.90 to 0.95. At the ask product its EV is 0.67 and with the NBA -1.5-pt offset it is **0.37**. Treat the 6.87 as an artifact.

## Coverage and exclusions
- Tipped before snapshot: MEM@DET and DEN@PHI (4:00 PM PT), excluded. Towns (NYK) is OUT on the official report and has no leg here.
- CHA@BOS and TB@MTL tip 4:30 PM PT (16 min after snapshot): listed, tagged TIPS<20MIN, excluded from tickets.
- 5:00 PM PT: ORL@DAL, NY@MIL, LAL@NO, BKN@OKC, IND@ATL, TOR@SA, PIT@STL. 6:30 PM: WPG@UTA. **SAC@PHX (6 PM) and MIN@LAC (7:30 PM) have no prop legs**: the pool dropped them (forecast injury timestamp too stale), so they are not covered.
- YES overs in games whose favorite ML ask >= 0.80 (SAS, BOS, OKC; blowout minutes risk) are tagged and excluded from tickets.
- Legs: asks 0.50-0.94, one leg per player, no both-sides, <= 3 legs/game (variant A) or <= 2 (variant B), asks >= 0.60 in B.
- Tips come from ESPN schedule data (same source the pool uses); Kalshi tickers all carry 26DEC02. Re-verify tip times at placement; asks move.

## Joint probability method
Gaussian one-factor copula with a day factor and a game factor, **signed** (YES/over = +1, NO/under = -1, so an over and an under in one game are negatively dependent). Latent x_i = sqrt(rho_x) F + sqrt(rho_g - rho_x) G_game + sqrt(1-rho_g) e_i, hit iff sign_i * x_i <= Phi^-1(p_i); integrated by 20x20 Gauss-Hermite quadrature (checked: rho=0 equals the product exactly; rho 0.04/0.02 matches a 2M-draw Monte Carlo, 0.013345 vs 0.013267 +-0.00008).
rho settings: low (0.0086 same-game, 0.005 cross) = Strategy Lab pooled D 1.482 converted via rho=(D-1)/(m-1) with m~57 legs/game in that sample (the 1.1787 pair-count D gives 0.006 at m~29); central (0.04, 0.02) = Large-Parlay-Joint real-leg fits (U2 same-game 0.04, cross-game 0.02); high (0.10, 0.03) = NHL 0.095 / NBA blowout 0.085 stress. Caveat: D is a dispersion ratio on mostly same-sign legs and my D to rho conversion is an assumption; the answer is insensitive here because tickets cap same-game legs and mix YES/NO (B 50x joint moves 1.2% to 1.4% across the whole rho range). Independence vs central-rho difference is small; the dominant losses are the 7% fee, the maker haircut and the ~1.5-pt per-leg overpricing.

## Payout method
All-in payout multiple = min(668, pct(posted) x posted / 1.07). pct(posted) fitted on the six Dec 2 real fills (80x to 1334x posted: pct .96, .88, .76, .72, .54, .55; n=6, one day, one maker). Conservative alt = params.json haircut fit (n=164 RFQs): pct = e^1.0353 posted^-0.329. 668x cap = the 667.61x both ~1300x-posted tickets filled at on Dec 2 (n=2). 1.07 = fee+cost ratio observed (1.0585/0.9893). A 1000x payout is **not available**; the 1000x tickets are built to the cap.

## Tickets (stake $1 each)
EV columns: independence+engine cal_p; corr-adj+engine cal_p (rho central); corr+bias-adj (my headline, p_adj, rho central, observed payout). Range low = p_adj - 1 pt/leg, rho high, conservative payout; high = best of all variants.

| ticket | legs | games | posted x | payout x per $1 (obs fit) | payout x (conservative fit) | joint P ask-product | joint P bias-adj, corr (central) | EV/$1 independence, engine cal | EV/$1 corr-adj, engine cal | EV/$1 corr + bias-adj | EV range (low-high) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_evmax_50x | 6 | 4 | 64 | 58.0 | 42.9 | 1.562% | 1.234% | 1.05 | 1.00 | **0.72** | 0.44 to 1.05 |
| A_evmax_100x | 7 | 4 | 128 | 104.1 | 68.3 | 0.781% | 0.590% | 0.94 | 0.88 | **0.61** | 0.32 to 0.94 |
| A_evmax_250x | 9 | 4 | 512 | 321.4 | 173.0 | 0.195% | 0.135% | 0.73 | 0.67 | **0.43** | 0.17 to 0.73 |
| A_evmax_500x | 10 | 4 | 1004 | 539.8 | 271.9 | 0.100% | 0.068% | 0.64 | 0.59 | **0.37** | 0.13 to 0.64 |
| A_evmax_1000x | 11 | 5 | 1968 | 667.6 | 427.2 | 0.051% | 0.034% | 0.40 | 0.38 | **0.23** | 0.10 to 0.40 |
| B_diversified_50x | 8 | 5 | 59 | 53.8 | 40.4 | 1.708% | 1.334% | 1.03 | 0.99 | **0.72** | 0.43 to 1.03 |
| B_diversified_100x | 10 | 6 | 155 | 122.0 | 77.6 | 0.646% | 0.503% | 0.90 | 0.90 | **0.61** | 0.32 to 0.90 |
| B_diversified_250x | 12 | 7 | 396 | 262.4 | 145.7 | 0.252% | 0.184% | 0.77 | 0.76 | **0.48** | 0.20 to 0.77 |
| B_diversified_500x | 14 | 8 | 968 | 525.1 | 265.3 | 0.103% | 0.077% | 0.63 | 0.66 | **0.40** | 0.16 to 0.66 |
| B_diversified_1000x | 15 | 8 | 1512 | 667.6 | 357.9 | 0.066% | 0.050% | 0.51 | 0.56 | **0.34** | 0.14 to 0.57 |

Per-leg files: `ticket_<A_evmax|B_diversified>_<target>x_legs.csv`. A = lowest-bias-drag selection (ask ~0.5 coin-flip legs, up to 3/game, 4-5 games); B = diversified (<=2/game, 5-8 games). Neither has an edge; B is safer on same-game and injury concentration. 20-40 legs were **not** needed: because the loss per leg is roughly constant (~1.5 pt), fewer, lower-ask legs reach a given payout cheaper than 20-40 high-ask legs. A 20-40 leg ticket at asks .85-.94 needs more legs per payout and each leg carries the same ~1.5-pt drag, so it is worse by roughly (1-0.015/ask)^extra legs (not separately built); the file `legs_ranked_props.csv` lets you build one.

## Files
- `legs_ranked_props.csv` (724 prop legs, ranked by engine edge; includes tag/confidence/ticker), `LEGS_TOP.md` (top YES/NO, NHL points YES report, highest-probability legs, game-line summary), `legs_gamelines_noedge.csv`
- `tickets_summary.csv`, `ticket_*_legs.csv`, `offset_heterogeneity.json`, `payout_and_rho_params.json`, `round_meta.json`
## Limits
Offsets come from k_legs Nov 6-27 (Nov 28-29 barred) (exposed samples; not a certification). Pool legs already exclude model p < ask - 0.05. No certified selected-policy probabilities exist today (official lists empty), so everything here is uncertified diagnostic. Prices move; re-pull asks and tip times at placement.
