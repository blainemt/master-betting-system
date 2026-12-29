# Deep parlay math for Blaine: alternate lines, shared risk, pick’em and exchange combos

Research date: October 21, 2026. Scope: long all-hit sportsbook tickets, Dabble All-In/Hedge, applicable PrizePicks products, and Kalshi combos. **This is pricing and risk research, not evidence that our forecasts beat the market.**

## Reading rules and assumptions

**Confidence: High for identities; Medium for numerical distribution approximations; Low for an unvalidated betting edge.** `[Sxx]` maps to author, year, title, venue, verified URL and access limitation in Sources. `[Lxx]` maps to inspected local evidence below. `[C]` means Codex (2026), *Original Python calculations for Deep parlay math*, this document, executable appendix; a synthetic calculation, never an externally measured effect. Every numerical example/table is `[C]` unless an external/local citation is explicitly attached. Inputs selected for an example are assumptions, not factual estimates about a named player, bookmaker or account. Methodological sources: distributions [S01,S02], dependence [S04], log-optimal allocation [S05–S07], binomial testing [S19].

The brief’s dollar strings are truncated. Use **$10/$100 ticket stakes and $1,000/$5,000 bankrolls** as explicit illustrative choices. Decimal payout includes returned stake. Net profit is stake times `(decimal_return × hit_indicator − 1)`. A probability edge in **percentage points** differs from a **relative expected-return edge**; both are examined. No pushes/voids, payout caps, taxes, stake restrictions or cash-out are assumed unless explicitly included. Real accepted-slip terms take precedence. [C; S11–S13]

**Central conclusion — High:** the only all-hit pricing test is `EV = stake × (P(all hit) × accepted_decimal_return − 1)`. A comfortable hit rate is not an edge. Shared injuries/news can correlate *probability errors* even when the outcomes are independent conditional on the true probabilities. More tickets do not diversify that shared bias. [C; S04–S07]

## Local evidence: what exists and what did not survive testing

| ID | Inspected local source | Consequence | Confidence |
|---|---|---|---|
| L01 | `research/library/STRATEGY_AND_MATH.md`; `research/PAPERS_REVIEW.md`; `research/STRATEGY_CONCLUSIONS.md` | Build on distribution, CLV and uncertainty work. The older claim that NBA correlations are universally tiny conflates teammate fantasy scores with same-player prop dependence. Rechecked external links used here. | High |
| L02 | `research/NEGATIVE_RESULTS.md`; `research/edge_lab/HYPOTHESES*.md`; `research/edge_lab/RESULTS*.md`; `research/projection/RESULTS.md` | Rejected/unconfirmed hypotheses remain so. R2 has no surviving confirmatory family; R-JOINT uses synthetic product payouts, not executable SGP quotes. Previously examined historical blocks are not blind confirmation. | High |
| L03 | `picks.py:true_prob`, `_decimal`, `_correlation`, `joint_prob`, `entry_ev`, `rollover_plan` | Joint simulation and per-entry Kelly inputs exist; sequential full-bankroll rollover assumes independent entries. This is not simultaneous allocation of overlapping tickets. | High |
| L04 | `models/angles/correlations.py:estimate`, `run`; retained `data/correlations.json`; `picks.py:load_correlations` | Pseudo-line binary correlations, binary-residual correlations and normal-score PIT correlations are distinct. Loader currently selects **outcome** correlation for latent Gaussian inputs. The stress tests below do not validate that mapping. | High |
| L05 | `models/pick_tracking.py:close_for`, `summary`, `paper_review` | Same-strike, same-capture paired closes and event-cluster diagnostics exist. `prob_clv` compares closing no-vig probability with entry market no-vig probability; it is not directly odds-based EV. | High |
| L06 | `models/v2/nba/modeling.py:sf`, `dispersion`; `models/projection_v4/run.py:distribution`; `edge_lab/r2.py:ladder`; `models/nhl_r2/run.py:calibrate` | Count/empirical distributions and ladder research exist. An unconditional historical variance is not automatically a conditional forecast-error variance. | High |

No app code changed. Code-use claims below mean an implementation was found by targeted `rg` over `models/`, including `projection_v4`, `nhl_r2`, `v2`, plus `edge_lab/`, `feeds/`, `recorder/`, and `picks.py`; they do not mean live use, calibration or profitability. “No” means none found in those searches.

## Factor inventory: exact granularity, market treatment, inputs, code use

Data keys are expanded immediately below. Every unmeasured sub-bucket stays unmeasured; do not manufacture position, usage, arena, spread or strength-state coefficients.

| Factor | Finest granularity supported | Effect size / evidence | Priced by market? | Exact data / cost key | Used in our code? | Confidence |
|---|---|---|---|---|---|---|
| NBA points alternate mean | Player × threshold × conditional minutes/role; not an NBA-wide curve | Complete worked ladder below [C]; historical scale anchor [S03]; universal player effect size not quantified in sources | Partly: derivative pricing exists [S09]; our assumed curve is not a book’s engine | N + Q | Yes: `models/v2/nba/modeling.py:sf`, `dispersion`; `edge_lab/r2.py:ladder` | High math; Low edge |
| NBA points dispersion | Excess variance parameter separately from mean; low-side and high-side tails | Perturbations below [C]; only a historical single-player covariance source is quantified [S03] | Unknown residual tail error; no verified universal alt hold curve | N + Q | Yes: `models/projection_v4/run.py:distribution` | Medium |
| NHL SOG alternatives | At least each integer shot; player/TOI separately; even strength, power play, penalty kill, empty net require separate histories | Synthetic NB ladder [C]; no quantified universal role/strength/rink adjustment found | Partly: displayed quotes price strikes; residual bias unknown | H + Q | Yes: `models/nhl_r2/pbp.py:parse_game`, `features.py:build`, `run.py:calibrate`; no verified market-hold-by-strength model | Medium math; Low transfer |
| NFL receiving yards | Each half-yard threshold; WR/TE/RB, target/route share, zero/negative outcomes separately | Synthetic lognormal ladder [C]; no universal role-specific tail effect quantified | Partly; hold at each strike must be measured | F + Q | Partial: `models/projection_v4/run.py:distribution` has empirical yard residuals; lognormal ladder: No | Medium math; Low model transfer |
| Alt strike margin | Same book/time/player/stat/side/strike and push rules | Assumed shading, not measured hold; no quantified general alt-line hold schedule found [S09,C] | Yes: quote contains margin; magnitude unknown without matched sides | Q | Partial: `edge_lab/r2.py:ladder`, `feeds/parsers.py:parse`; fitted hold-by-strike surface: No | High distinction |
| QB passing × WR receiving | Same team/game; receiver target tier must be separated prospectively | Local binary and PIT coefficients below [L04]; external PFF study is season fantasy scoring, not this estimand [S21] | Partly: SGP dependence priced, residual not established [S10] | F + Q | Yes: `picks.py:_correlation`; `models/angles/correlations.py:run` | Medium descriptive |
| NBA player points × team total | Same player/game; player’s contribution is part of team score | No transportable quantified prop correlation found; do not substitute team moneyline correlation | Partly/Unknown: actual joint quote needed [S10] | N + Q | No dedicated team-total correlation; `picks.py:_correlation` has `prop_total` for game total | Low effect |
| NBA PRA components | Same-player P/R, P/A, R/A; also points/PRA containment | Historical single-player covariance and local pseudo-line correlations below [S03,L04,C] | Partly: customized payouts/rules [S11,S12] | N + Q + E | Partial: same-player pairs in `picks.py:_correlation`; explicit joint PRA component simulator: No | Medium |
| NBA teammate/opponent dependence | Realized margin buckets, starter/bench combinations, rebounding role; pregame spread separately | Practitioner coefficients below [S20]; final-margin conditioning cannot be used as a pregame fact | Unknown residual; no priced edge demonstrated | N + Q | Partial: `models/angles/correlations.py:run`; full regime-specific joint engine: No | Low/Medium |
| NHL same-team SOG | Pair × shared line/PP unit × strength/TOI; do not pool goals/points with SOG | No verified external SOG-only coefficient found; local pooled same-stat coefficient below is **not** SOG-only [L04] | Partly/Unknown: actual SGP quote needed | H + Q | Partial: `picks.py:_correlation` pooled teammate stat fallback | Low specific effect |
| Game total × props | Same-game sport/stat/side/strike; below/above game total | NFL pooled pseudo-line estimate below; NBA/NHL missing [L04]; no universal external coefficient found | Partly [S10]; no demonstrated leftover | F/H/N + Q | Yes fallback: `picks.py:_correlation`; `models/angles/correlations.py:run` | Medium/Low |
| Shared model bias | Forecast bucket × stat × news/regime; each error size and ticket length separately | Dollar losses below [C]; not empirically estimated app bias | Unknown; bookmaker margin does not remove our estimation error | M + Q | Partial: `picks.py:uncertainty_components`, `true_prob`; portfolio-wide bias model: No | High math |
| Overlapping tickets | Exact leg incidence matrix, ticket pair overlap, common games/news | Exact daily distribution, covariance and effective count below [C] | Unknown: quoted tickets do not reveal portfolio risk | E + M | No joint ticket-portfolio distribution found; `rollover_plan` is sequential | High math |
| Simultaneous Kelly | Whole slate × joint settlement scenario × accepted payout | Joint optimum below [C; S05–S07] | Unknown; a risk allocation rule, not market alpha | E + M | No simultaneous portfolio optimizer found; `picks.py:rank_legs`, `entry_ev` are leg/entry calculations | High conditional math |
| Pick’em all-hit vs partial returns | Product/jurisdiction × leg count × all hit counts; adjusted pick multipliers | Current schedules and break-evens below [S11,S12,C] | Yes: entire displayed payout schedule is price | E | Yes: `picks.py:load_dabble_payouts`, `entry_ev`; schedule freshness and accepted quote still required | High math; Medium applicability |
| Kalshi fees | Series × maker/taker × contract price × size/rounding | General formula below [S13]; separate-leg compounding is a comparison, not actual combo fee identity | Yes: explicit charge; bid/ask separate | K + E | Partial: `picks.py:_decimal` hardcodes unrounded general taker formula | High |
| Kalshi combo markup | Cross-game only; each leg near game-end trading close, within studied horizon; leg count separately | Verified table below; no supported extrapolation to larger tickets [S14] | Yes observed wedge; not necessarily executable arbitrage | K + E | Partial: `picks.py:parlay_decimal` can accept combo quote; no measured markup fit | Medium preprint; Low sparse tails |
| Outcome tracking | Ticket × distinct settlement day; overlap clusters | Exact binomial and cluster-adjusted planning below [C,S19] | Unknown; evaluation method | M + E | Partial: `models/pick_tracking.py:summary`, `paper_review`; ticket-level power model: No | High conditional math |
| CLV tracking | Same contract/threshold/rules; no-vig paired close; unique pick/date | Assumed signal/noise power below [C]; soccer evidence supports benchmark, not a universal prop error variance [S08] | Partly: close is a useful benchmark, not known truth | Q + M | Yes: `models/pick_tracking.py:close_for` | Medium proxy; High formulas |

| Data key | Exact source / acquisition | Cost and limit |
|---|---|---|
| N | `stats.nba.com/stats/playergamelog` (PlayerID/Season/SeasonType; PTS/REB/AST/MIN); join same game/team box score and schedule for team points. Endpoint/schema documentation [S17]. | Public retrieval, no subscription required by this documented workflow; access/rate limits and data corrections remain possible. No guaranteed vintage prop prices. |
| H | NHL `api-web.nhle.com/v1/gamecenter/{gameId}/boxscore` [S16]; play-by-play `/v1/gamecenter/{gameId}/play-by-play` and NHL shift captures in `models/nhl_r2/fetch.py:pbp`, `shifts`. | Public collection; no paid monthly tier used. Example boxscore opened; other paths identified from code, not a completeness claim. |
| F | nflverse `nflreadr::load_player_stats(seasons, summary_level="week")`, keyed by game/team/player [S15]. | Open-source/public data. Timestamped routes, lineup news and historical executable odds are separate needs; paid-feed price not verified. |
| Q | Accepted odds receipts plus local `line_snapshot`, recorder raw captures; `feeds/parsers.py:parse`, `recorder/sources.py:Sources.get`. Exact same-strike opposite side and timestamp required. | Existing local data / prospective public collection, no incremental subscription assumed; complete same-book historical ladders absent in R2 availability audit [L02]. No invented vendor monthly price. |
| E | Actual entry slip: every hit-count return, total-return multiplier, size, fees, exclusions, void/push/reboot/correlation rules and cap; public schedule checks [S11–S13]. | Public schedule pages; actual stake/fees paid separately. Live customized quote governs. |
| K | Kalshi `GET /trade-api/v2/markets/trades`, plus orderbook and series/rules/fee metadata; endpoint [S18]. | Public documented data access; no subscription price stated on that endpoint. Trading fees [S13]; historical last trades are not simultaneous executable asks. |
| M | Immutable forecast/outcome/entry/close records, selection registry and ticket-leg mapping; `models/pick_tracking.py`, local research panels. | Local computation; no incremental data subscription. Reconstructing forecasts later can leak revised inputs. |

## Alternate-line ladders: specify the whole distribution

**Confidence: High math; Medium historical scale; Low player-specific accuracy.** NBA NB example: mean **24.5**, variance **62.58**, excess-dispersion `alpha=(variance−mean)/mean²`, size `r=1/alpha`. The variance is a *scale anchor*, not a conditional fit: Thorrez reports LeBron’s historical mean **27.15** and variance **62.58** [S03]. It supports an overdispersed scoring example, not a claim that every player or current LeBron has these parameters. NHL SOG mean **2.9**, NB `alpha=.15`, and NFL receiving yards lognormal mean **65**, SD **40** are explicit synthetic assumptions [C]. No verified universal NHL/NFL dispersion estimate is asserted.

For NB, `variance=mu+alpha*mu²`, `P(X≥k)=nbinom.sf(k−1, 1/alpha, (1/alpha)/(1/alpha+mu))` [S01]. For the lognormal, `sigma_log=sqrt(log(1+(SD/mu)²))`, `scale=mu*exp(−sigma_log²/2)` [S02,C]. Continuous yards are only a positive-volume approximation: real receiving yards include exact zeros, negative outcomes and integer masses. Use a participation/target mixture plus empirical residuals for live pricing. Inactive-player voids are contract rules, not an outcome drawn from this distribution. [C; L06,S11,S12]

Sensitivity conventions [C]: change mean by **±1 stat unit**, holding NB alpha or lognormal log-SD fixed; change NB alpha or lognormal log-SD by **±20%**, holding arithmetic mean fixed. A dispersion-parameter change is **not** a change of the same size in outcome SD. Tables show signed probability changes in percentage points, plus proportional change in the over’s probability. For integer counts, `k+` means over `k−0.5`; for continuous yards, the listed strike is an over threshold. No push.

Fair American odds: `−100p/(1−p)` when `p≥.5`, otherwise `100(1−p)/p`; fair decimal `1/p`. Price shading is deliberately assumed: add **.05** to the logit of each side’s fair probability when the over has `p≥.70`, **.10** when `.30≤p<.70`, and **.20** when `p<.30`. Quote each side separately with the same shift; overround `H=q_over+q_under−1`. Over expected return per dollar is `p/q_over−1`. **Overround and bettor’s expected loss are different quantities.** This demonstrates strike-dependent hold without claiming a measured sportsbook hold curve. Public derivative-pricing guidance [S09] supplies no general empirically verified hold percentage by prop strike.

### NBA points: worked over ladder [C; S01–S03]

Mean 24.5; variance 62.58000; SD 7.91075; dispersion parameter 0.0634402. All values conditional on the stated assumptions.


| Over strike | Fair over p | Fair over American | Fair over decimal | Fair under American | Assumed logit shift | Two-way overround | Shaded over odds | Over ROI | Over EV / $10 | Shaded under odds | Under ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10+ | 98.8180% | -8360.4 | 1.0120 | +8360.4 | 0.05 | 0.1168% | -8789.1 | -0.0576% | -$0.01 | +7952.7 | -4.8194% |
| 15+ | 91.1208% | -1026.2 | 1.0974 | +1026.2 | 0.05 | 0.8092% | -1078.8 | -0.4330% | -$0.04 | +976.2 | -4.4440% |
| 20+ | 71.9746% | -256.8 | 1.3894 | +256.8 | 0.05 | 2.0169% | -270.0 | -1.3668% | -$0.14 | +244.3 | -3.5102% |
| 25+ | 46.5394% | +114.9 | 2.1487 | -114.9 | 0.10 | 4.9720% | +103.9 | -5.0874% | -$0.51 | -127.0 | -4.4288% |
| 30+ | 24.6350% | +305.9 | 4.0593 | -305.9 | 0.20 | 7.4208% | +250.5 | -13.6614% | -$1.37 | -373.7 | -4.4656% |
| 35+ | 10.8951% | +817.8 | 9.1784 | -817.8 | 0.20 | 3.8940% | +669.6 | -16.1520% | -$1.62 | -998.9 | -1.9749% |
| 40+ | 4.1263% | +2323.5 | 24.2348 | -2323.5 | 0.20 | 1.5905% | +1902.3 | -17.3790% | -$1.74 | -2837.9 | -0.7480% |
| 45+ | 1.3691% | +7204.2 | 73.0420 | -7204.2 | 0.20 | 0.5434% | +5898.3 | -17.8788% | -$1.79 | -8799.2 | -0.2482% |
| 50+ | 0.4057% | +24546.7 | 246.4671 | -24546.7 | 0.20 | 0.1627% | +20097.1 | -18.0534% | -$1.81 | -29981.4 | -0.0735% |
| 55+ | 0.1091% | +91532.3 | 916.3230 | -91532.3 | 0.20 | 0.0439% | +74940.3 | -18.1071% | -$1.81 | -111797.8 | -0.0198% |


Sensitivity: signed **percentage points** except relative columns [C]. Under/failure relative changes use the complementary probability, which is the relevant small tail for easy over legs.

| Strike | Mean −1 | Mean +1 | Dispersion −20% | Dispersion +20% | Mean +1 relative Δp | Dispersion +20% relative Δp | Baseline failure p | Mean +1 relative Δfailure | Dispersion +20% relative Δfailure |
|---|---|---|---|---|---|---|---|---|---|
| 10+ | -0.3607 | +0.2746 | +0.3795 | -0.4393 | +0.278% | -0.445% | 1.1820% | -23.236% | +37.163% |
| 15+ | -1.9671 | +1.6227 | +1.4662 | -1.4074 | +1.781% | -1.545% | 8.8792% | -18.276% | +15.850% |
| 20+ | -4.2379 | +3.7870 | +1.7165 | -1.5021 | +5.262% | -2.087% | 28.0254% | -13.513% | +5.360% |
| 25+ | -5.0900 | +4.9266 | +0.3262 | -0.3008 | +10.586% | -0.646% | 53.4606% | -9.215% | +0.563% |
| 30+ | -4.0798 | +4.2770 | -1.0351 | +0.8518 | +17.362% | +3.457% | 75.3650% | -5.675% | -1.130% |
| 35+ | -2.4287 | +2.7575 | -1.2964 | +1.1463 | +25.309% | +10.521% | 89.1049% | -3.095% | -1.286% |
| 40+ | -1.1506 | +1.4147 | -0.8850 | +0.8592 | +34.286% | +20.822% | 95.8737% | -1.476% | -0.896% |
| 45+ | -0.4548 | +0.6056 | -0.4360 | +0.4761 | +44.234% | +34.777% | 98.6309% | -0.614% | -0.483% |
| 50+ | -0.1552 | +0.2238 | -0.1715 | +0.2150 | +55.150% | +52.997% | 99.5943% | -0.225% | -0.216% |
| 55+ | -0.0469 | +0.0732 | -0.0569 | +0.0833 | +67.060% | +76.338% | 99.8909% | -0.073% | -0.083% |

### NHL SOG: worked over ladder [C; S01–S03]

Mean 2.9; variance 4.16150; SD 2.03998; dispersion parameter 0.1500000. All values conditional on the stated assumptions.


| Over strike | Fair over p | Fair over American | Fair over decimal | Fair under American | Assumed logit shift | Two-way overround | Shaded over odds | Over ROI | Over EV / $10 | Shaded under odds | Under ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1+ | 90.9984% | -1010.9 | 1.0989 | +1010.9 | 0.05 | 0.8193% | -1062.7 | -0.4390% | -$0.04 | +961.6 | -4.4380% |
| 2+ | 72.8070% | -267.7 | 1.3735 | +267.7 | 0.05 | 1.9797% | -281.5 | -1.3262% | -$0.13 | +254.7 | -3.5508% |
| 3+ | 51.6681% | -106.9 | 1.9354 | +106.9 | 0.10 | 4.9903% | -118.1 | -4.5994% | -$0.46 | -103.4 | -4.9169% |
| 4+ | 33.1563% | +201.6 | 3.0160 | -201.6 | 0.10 | 4.4301% | +182.4 | -6.3610% | -$0.64 | -222.8 | -3.1552% |
| 5+ | 19.5950% | +410.3 | 5.1033 | -410.3 | 0.20 | 6.3044% | +336.0 | -14.5750% | -$1.46 | -501.2 | -3.5520% |
| 6+ | 10.8250% | +823.8 | 9.2379 | -823.8 | 0.20 | 3.8721% | +674.5 | -16.1647% | -$1.62 | -1006.2 | -1.9622% |
| 7+ | 5.6557% | +1668.1 | 17.6813 | -1668.1 | 0.20 | 2.1440% | +1365.8 | -17.1017% | -$1.71 | -2037.5 | -1.0252% |
| 8+ | 2.8202% | +3445.9 | 35.4590 | -3445.9 | 0.20 | 1.1024% | +2821.3 | -17.6157% | -$1.76 | -4208.8 | -0.5112% |
| 9+ | 1.3518% | +7297.8 | 73.9778 | -7297.8 | 0.20 | 0.5367% | +5974.9 | -17.8819% | -$1.79 | -8913.5 | -0.2450% |


Sensitivity: signed **percentage points** except relative columns [C]. Under/failure relative changes use the complementary probability, which is the relevant small tail for easy over legs.

| Strike | Mean −1 | Mean +1 | Dispersion −20% | Dispersion +20% | Mean +1 relative Δp | Dispersion +20% relative Δp | Baseline failure p | Mean +1 relative Δfailure | Dispersion +20% relative Δfailure |
|---|---|---|---|---|---|---|---|---|---|
| 1+ | -9.7906 | +4.3621 | +0.6983 | -0.6942 | +4.794% | -0.763% | 9.0016% | -48.459% | +7.712% |
| 2+ | -19.3854 | +11.1377 | +1.0266 | -0.9771 | +15.298% | -1.342% | 27.1930% | -40.958% | +3.593% |
| 3+ | -21.8703 | +16.1251 | +0.6447 | -0.6067 | +31.209% | -1.174% | 48.3319% | -33.363% | +1.255% |
| 4+ | -18.4948 | +17.4156 | +0.0200 | -0.0342 | +52.526% | -0.103% | 66.8437% | -26.054% | +0.051% |
| 5+ | -13.0465 | +15.6163 | -0.4162 | +0.3673 | +79.695% | +1.875% | 80.4050% | -19.422% | -0.457% |
| 6+ | -8.1151 | +12.2915 | -0.5597 | +0.5117 | +113.548% | +4.727% | 89.1750% | -13.784% | -0.574% |
| 7+ | -4.6013 | +8.7808 | -0.5040 | +0.4765 | +155.257% | +8.426% | 94.3443% | -9.307% | -0.505% |
| 8+ | -2.4301 | +5.8193 | -0.3716 | +0.3654 | +206.346% | +12.958% | 97.1798% | -5.988% | -0.376% |
| 9+ | -1.2135 | +3.6325 | -0.2407 | +0.2478 | +268.725% | +18.328% | 98.6482% | -3.682% | -0.251% |

### NFL receiving yards: worked over ladder [C; S01–S03]

Mean 65; variance 1600.00000; SD 40.00000; dispersion parameter 0.5666919. All values conditional on the stated assumptions.


| Over strike | Fair over p | Fair over American | Fair over decimal | Fair under American | Assumed logit shift | Two-way overround | Shaded over odds | Over ROI | Over EV / $10 | Shaded under odds | Under ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| >9.5 | 99.9065% | -106874.6 | 1.0009 | +106874.6 | 0.05 | 0.0093% | -112354.2 | -0.0046% | $0.00 | +101662.3 | -4.8725% |
| >19.5 | 96.7205% | -2949.3 | 1.0339 | +2949.3 | 0.05 | 0.3173% | -3100.5 | -0.1599% | -$0.02 | +2805.4 | -4.7171% |
| >29.5 | 86.6652% | -649.9 | 1.1539 | +649.9 | 0.05 | 1.1558% | -683.2 | -0.6503% | -$0.07 | +618.2 | -4.2267% |
| >39.5 | 72.4276% | -262.7 | 1.3807 | +262.7 | 0.05 | 1.9968% | -276.1 | -1.3447% | -$0.13 | +249.9 | -3.5323% |
| >49.5 | 57.8229% | -137.1 | 1.7294 | +137.1 | 0.10 | 4.8738% | -151.5 | -4.0137% | -$0.40 | +124.0 | -5.5026% |
| >59.5 | 44.9338% | +122.5 | 2.2255 | -122.5 | 0.10 | 4.9447% | +110.9 | -5.2402% | -$0.52 | -135.4 | -4.2760% |
| >69.5 | 34.4037% | +190.7 | 2.9067 | -190.7 | 0.10 | 4.5109% | +172.5 | -6.2423% | -$0.62 | -210.7 | -3.2739% |
| >79.5 | 26.1513% | +282.4 | 3.8239 | -282.4 | 0.20 | 7.7167% | +231.2 | -13.3865% | -$1.34 | -344.9 | -4.7404% |
| >99.5 | 15.0411% | +564.8 | 6.6484 | -564.8 | 0.20 | 5.1194% | +462.5 | -15.4004% | -$1.54 | -689.9 | -2.7265% |
| >124.5 | 7.6328% | +1210.1 | 13.1013 | -1210.1 | 0.20 | 2.8309% | +990.8 | -16.7433% | -$1.67 | -1478.1 | -1.3836% |
| >149.5 | 3.9791% | +2413.2 | 25.1315 | -2413.2 | 0.20 | 1.5361% | +1975.7 | -17.4056% | -$1.74 | -2947.4 | -0.7213% |
| >174.5 | 2.1383% | +4576.5 | 46.7654 | -4576.5 | 0.20 | 0.8419% | +3747.0 | -17.7393% | -$1.77 | -5589.8 | -0.3876% |


Sensitivity: signed **percentage points** except relative columns [C]. Under/failure relative changes use the complementary probability, which is the relevant small tail for easy over legs.

| Strike | Mean −1 | Mean +1 | Dispersion −20% | Dispersion +20% | Mean +1 relative Δp | Dispersion +20% relative Δp | Baseline failure p | Mean +1 relative Δfailure | Dispersion +20% relative Δfailure |
|---|---|---|---|---|---|---|---|---|---|
| >9.5 | -0.0090 | +0.0082 | +0.0905 | -0.5489 | +0.008% | -0.549% | 0.0935% | -8.749% | +587.233% |
| >19.5 | -0.2055 | +0.1925 | +2.5225 | -4.3498 | +0.199% | -4.497% | 3.2795% | -5.869% | +132.638% |
| >29.5 | -0.5980 | +0.5714 | +6.8574 | -7.2278 | +0.659% | -8.340% | 13.3348% | -4.285% | +54.203% |
| >39.5 | -0.9215 | +0.8928 | +8.4119 | -7.1645 | +1.233% | -9.892% | 27.5724% | -3.238% | +25.984% |
| >49.5 | -1.0732 | +1.0512 | +6.7648 | -5.4077 | +1.818% | -9.352% | 42.1771% | -2.492% | +12.821% |
| >59.5 | -1.0806 | +1.0678 | +3.8033 | -3.2506 | +2.376% | -7.234% | 55.0662% | -1.939% | +5.903% |
| >69.5 | -1.0013 | +0.9968 | +1.0042 | -1.3508 | +2.898% | -3.926% | 65.5963% | -1.520% | +2.059% |
| >79.5 | -0.8822 | +0.8840 | -1.0356 | +0.0832 | +3.380% | +0.318% | 73.8487% | -1.197% | -0.113% |
| >99.5 | -0.6300 | +0.6381 | -2.8570 | +1.6581 | +4.242% | +11.024% | 84.9589% | -0.751% | -1.952% |
| >124.5 | -0.3849 | +0.3940 | -2.7897 | +2.1205 | +5.162% | +27.781% | 92.3672% | -0.427% | -2.296% |
| >149.5 | -0.2292 | +0.2367 | -2.0277 | +1.9021 | +5.948% | +47.803% | 96.0209% | -0.247% | -1.981% |
| >174.5 | -0.1364 | +0.1419 | -1.3296 | +1.5166 | +6.634% | +70.925% | 97.8617% | -0.145% | -1.550% |

**Conclusion — High:** relative error can explode in a small-probability tail; absolute percentage-point sensitivity often peaks nearer the middle. The blanket statement “tail strikes are most sensitive” is false unless the metric and tail direction are specified. Low-threshold favorite overs instead inherit error in their *small failure probability*. The under’s mean sensitivity has the opposite sign; its dispersion sensitivity does too because `P(under)=1−P(over)`. [C; S01–S04]

**Conclusion — High:** do not put nested alternatives for the same player/stat into an independent product. For `a<b`, `{X≥b}` is contained in `{X≥a}`, so the joint is `P(X≥b)`, not `P(X≥a)P(X≥b)`. Joint dependence can be almost deterministic at some thresholds; a single Pearson coefficient cannot replace the containment identity. [C; S04]

## Correlation evidence: identify the random variable first

**Confidence: High on the distinction; Medium/Low on transport.** Raw stat correlation, residual correlation after pregame information, binary hit correlation at particular strikes, and latent Gaussian correlation are not interchangeable [S04]. PFF’s season-level QB/receiver fantasy analysis reports **R²=.41** for its selected **20** receivers [S21]; it does **not** identify game-level passing-yard/receiving-yard prop correlation. No portable external coefficient for that exact conditional estimand was verified. Avoid unsourced universal QB/WR rules.

### External NBA evidence

Thorrez’s historical single-player covariance produces the following conversions; it is not a league-wide fit [S03,C].

| Pair / quantity | Covariance / variance | Derived correlation / SD | Meaning |
|---|---|---|---|
| Points / rebounds | 3.56 | +0.149924 | Historical raw stats [S03,C] |
| Points / assists | -0.68 | -0.029747 | Historical raw stats [S03,C] |
| Rebounds / assists | 1.59 | +0.183312 | Historical raw stats [S03,C] |
| PRA variance with covariance | 88.88 | SD 9.42762 | Sum of all covariance entries [C,S03] |
| PRA variance if independent | 79.94 | SD 8.94092 | Drops covariance terms [C,S03] |

**Confidence: Medium descriptive; Low pregame edge.** Kind of Lost reports the following practitioner estimates; these are paired *fantasy scores* except the explicit rebound rows, not points-only prop coefficients. The pooled study covers regular seasons **2023–24 through 2025–26**, **505,721** pair observations [S20]. Repeated players/games mean those are not independent betting trials.

| Conditioning variable | Teammates | Opponents | Qualification |
|---|---:|---:|---|
| Final margin ≤8 | −.001 | +.021 | Postgame fact [S20] |
| Final margin 9–14 | +.017 | +.017 | Postgame fact [S20] |
| Final margin ≥15 | +.074 | −.009 | Postgame fact [S20] |
| Two starters / two bench, final margin ≥15 | +.099 / +.101 | Not reported | Same role moves together [S20] |
| Starter–own backup, final margin ≤8 | −.028 | Not applicable | Substitution overlap [S20] |
| Top-third rebound-rate bigs, rebounds only | −.012 | +.022 | Raw rebound statistic, not PRA [S20] |
| Other teammate rebound pairs | +.005 | Not reported | Not a global prop coefficient [S20] |
| Pregame spread ≤2.5 / 4.5–8.5 / ≥11 | +.037 / +.025 / +.029 | +.003 / +.012 / +.023 | Spread buckets do not reproduce realized-margin pattern [S20] |

No arena, rest-day, usage-tier or finer within-spread coefficient is quantified by these sources. No quantified external SOG-only pair coefficient or player-points/team-total coefficient was found. That is an evidence gap, not proof of zero dependence.

### Retained local estimates: useful warnings, not published edge

The following are read directly from retained out-of-sample pseudo-line diagnostics [L04]; not newly fit or externally published. CIs are the stored date-cluster bootstrap intervals. Pair-observation counts are not independent games. The NHL teammate pool mixes SOG and points; NFL game-total pool mixes stat types. Conditioning on today’s alt strike, line/PP role, usage and pregame totals can change these numbers. [L04]

| Pool / pair | Pair rows | Binary r | Stored 95% CI | Residual r | Normal-score PIT r | Source |
|---|---|---|---|---|---|---|
| nfl qb_wr | 8388 | +0.17583 | [+0.15509, +0.19691] | +0.16270 | +0.24819 | [L04] |
| nfl receptions_rec_yds | 13213 | +0.62864 | [+0.61541, +0.64248] | +0.62091 | +0.77145 | [L04] |
| nfl prop_total | 33617 | +0.08007 | [+0.06643, +0.09348] | Unavailable | Unavailable | [L04] |
| nba points_rebounds | 25845 | +0.22787 | [+0.21519, +0.24052] | +0.21040 | +0.33152 | [L04] |
| nba same_player:player_assists:player_points | 25845 | +0.15824 | [+0.14602, +0.17046] | +0.14435 | +0.21868 | [L04] |
| nba same_player:player_assists:player_rebounds | 25845 | +0.17494 | [+0.16222, +0.18685] | +0.16433 | +0.23695 | [L04] |
| nba teammates_same_stat | 503340 | +0.01399 | [+0.00973, +0.01893] | -0.00151 | -0.00318 | [L04] |
| nhl teammates_same_stat | 802672 | +0.05662 | [+0.05207, +0.06085] | +0.04309 | +0.03764 | [L04] |
| nhl same_player:player_points:player_shots_on_goal | 47224 | +0.13964 | [+0.12950, +0.14930] | +0.14624 | +0.14885 | [L04] |

**Conclusion — High:** `picks.py:load_correlations` selects outcome correlations, but `joint_prob` treats matrix values as latent-normal correlations. Even a perfectly estimated binary coefficient is generally the wrong Gaussian input. To calibrate a pair, solve `Phi2(Phi^-1(p_i), Phi^-1(p_j); rho_latent) = p_i*p_j + r_binary*sqrt(p_i(1−p_i)p_j(1−p_j))`, respecting Fréchet bounds and whole-matrix feasibility. Fitting pairs separately can yield a non-positive-semidefinite matrix. Shrinking/repairing the matrix changes the model and should be disclosed. Pairwise correlations alone do not identify higher-order tail dependence. [C; S04,L03,L04]

### Gaussian-copula tickets: explicit stress tests

Assume identical marginal hit probability and equicorrelated standard normal latent variables; hit when `Z≤Phi^-1(p)`. These are **stress scenarios**, not empirical whole-ticket sports correlations. For positive rho, `Z_i=sqrt(rho)F+sqrt(1−rho)epsilon_i`; integrate `E[Phi((Phi^-1(p)−sqrt(rho)F)/sqrt(1−rho))^n]`. Independence gives `p^n`. A valid equicorrelation matrix requires `rho≥−1/(n−1)`; therefore applying **−.10** uniformly is invalid for the larger requested tickets. The negative scenario **−.05** is feasible for all requested sizes. [C; S04]

Monte Carlo uses **1,000,000** draws per p/rho/length cell and reports sampling SE in percentage points; positive-rho quadrature is included as an independent numerical check. Monte Carlo rows share random numbers within a p/rho run; that improves comparisons but does not create independent evidence. Fair payout is `1/P(all)`; the table’s EV assumes the book still pays the *independent fair product*. A real SGP will usually quote a different payout. [C; S10]

| Marginal p | Legs | Latent rho | MC all-hit p | SE (pp) | Quadrature / exact | Independent p | MC fair return | Independent fair return | ROI at independent payout |
|---|---|---|---|---|---|---|---|---|---|
| 0.75 | 10 | -0.05 | 3.4271% | 0.0182 | MC only | 5.6314% | 29.179x | 17.758x | -39.1425% |
| 0.75 | 12 | -0.05 | 1.4499% | 0.0120 | MC only | 3.1676% | 68.970x | 31.569x | -54.2277% |
| 0.75 | 16 | -0.05 | 0.1882% | 0.0043 | MC only | 1.0023% | 531.350x | 99.775x | -81.2224% |
| 0.75 | 10 | +0.00 | 5.5943% | 0.0230 | 5.6314% | 5.6314% | 17.875x | 17.758x | -0.6579% |
| 0.75 | 12 | +0.00 | 3.1380% | 0.0174 | 3.1676% | 3.1676% | 31.867x | 31.569x | -0.9356% |
| 0.75 | 16 | +0.00 | 0.9777% | 0.0098 | 1.0023% | 1.0023% | 102.281x | 99.775x | -2.4504% |
| 0.75 | 10 | +0.10 | 10.3189% | 0.0304 | 10.3371% | 5.6314% | 9.691x | 17.758x | 83.2402% |
| 0.75 | 12 | +0.10 | 7.3350% | 0.0261 | 7.3304% | 3.1676% | 13.633x | 31.569x | 131.5608% |
| 0.75 | 16 | +0.10 | 3.9589% | 0.0195 | 3.9419% | 1.0023% | 25.260x | 99.775x | 294.9975% |
| 0.75 | 10 | +0.20 | 15.2421% | 0.0359 | 15.2451% | 5.6314% | 6.561x | 17.758x | 170.6650% |
| 0.75 | 12 | +0.20 | 12.0530% | 0.0326 | 12.0309% | 3.1676% | 8.297x | 31.569x | 280.5047% |
| 0.75 | 16 | +0.20 | 7.9798% | 0.0271 | 7.9846% | 1.0023% | 12.532x | 99.775x | 696.1810% |
| 0.75 | 10 | +0.30 | 20.3048% | 0.0402 | 20.2954% | 5.6314% | 4.925x | 17.758x | 260.5671% |
| 0.75 | 12 | +0.30 | 17.0829% | 0.0376 | 17.0715% | 3.1676% | 5.854x | 31.569x | 439.2951% |
| 0.75 | 16 | +0.30 | 12.7706% | 0.0334 | 12.7445% | 1.0023% | 7.830x | 99.775x | 1174.1809% |
| 0.80 | 10 | -0.05 | 7.7406% | 0.0267 | MC only | 10.7374% | 12.919x | 9.313x | -27.9100% |
| 0.80 | 12 | -0.05 | 4.1412% | 0.0199 | MC only | 6.8719% | 24.148x | 14.552x | -39.7376% |
| 0.80 | 16 | -0.05 | 0.9796% | 0.0098 | MC only | 2.8147% | 102.082x | 35.527x | -65.1976% |
| 0.80 | 10 | +0.00 | 10.7282% | 0.0309 | 10.7374% | 10.7374% | 9.321x | 9.313x | -0.0859% |
| 0.80 | 12 | +0.00 | 6.8740% | 0.0253 | 6.8719% | 6.8719% | 14.548x | 14.552x | 0.0299% |
| 0.80 | 16 | +0.00 | 2.8137% | 0.0165 | 2.8147% | 2.8147% | 35.540x | 35.527x | -0.0373% |
| 0.80 | 10 | +0.10 | 16.5251% | 0.0371 | 16.5113% | 10.7374% | 6.051x | 9.313x | 53.9020% |
| 0.80 | 12 | +0.10 | 12.5054% | 0.0331 | 12.4809% | 6.8719% | 7.997x | 14.552x | 81.9775% |
| 0.80 | 16 | +0.10 | 7.5404% | 0.0264 | 7.5023% | 2.8147% | 13.262x | 35.527x | 167.8888% |
| 0.80 | 10 | +0.20 | 22.0894% | 0.0415 | 22.0803% | 10.7374% | 4.527x | 9.313x | 105.7236% |
| 0.80 | 12 | +0.20 | 18.1627% | 0.0386 | 18.1305% | 6.8719% | 5.506x | 14.552x | 164.3021% |
| 0.80 | 16 | +0.20 | 12.8967% | 0.0335 | 12.8531% | 2.8147% | 7.754x | 35.527x | 358.1828% |
| 0.80 | 10 | +0.30 | 27.4467% | 0.0446 | 27.5406% | 10.7374% | 3.643x | 9.313x | 155.6173% |
| 0.80 | 12 | +0.30 | 23.7261% | 0.0425 | 23.8039% | 6.8719% | 4.215x | 14.552x | 245.2602% |
| 0.80 | 16 | +0.30 | 18.5052% | 0.0388 | 18.5707% | 2.8147% | 5.404x | 35.527x | 557.4368% |
| 0.85 | 10 | -0.05 | 16.2198% | 0.0369 | MC only | 19.6874% | 6.165x | 5.079x | -17.6135% |
| 0.85 | 12 | -0.05 | 10.5699% | 0.0307 | MC only | 14.2242% | 9.461x | 7.030x | -25.6906% |
| 0.85 | 16 | -0.05 | 4.0835% | 0.0198 | MC only | 7.4251% | 24.489x | 13.468x | -45.0042% |
| 0.85 | 10 | +0.00 | 19.6847% | 0.0398 | 19.6874% | 19.6874% | 5.080x | 5.079x | -0.0139% |
| 0.85 | 12 | +0.00 | 14.2442% | 0.0350 | 14.2242% | 14.2242% | 7.020x | 7.030x | 0.1408% |
| 0.85 | 16 | +0.00 | 7.4489% | 0.0263 | 7.4251% | 7.4251% | 13.425x | 13.468x | 0.3204% |
| 0.85 | 10 | +0.10 | 25.9572% | 0.0438 | 25.9817% | 19.6874% | 3.852x | 5.079x | 31.8465% |
| 0.85 | 12 | +0.10 | 20.9221% | 0.0407 | 20.9377% | 14.2242% | 4.780x | 7.030x | 47.0883% |
| 0.85 | 16 | +0.10 | 14.0774% | 0.0348 | 14.0875% | 7.4251% | 7.104x | 13.468x | 89.5918% |
| 0.85 | 10 | +0.20 | 31.7881% | 0.0466 | 31.7618% | 19.6874% | 3.146x | 5.079x | 61.4639% |
| 0.85 | 12 | +0.20 | 27.1967% | 0.0445 | 27.1683% | 14.2242% | 3.677x | 7.030x | 91.2005% |
| 0.85 | 16 | +0.20 | 20.6384% | 0.0405 | 20.6280% | 7.4251% | 4.845x | 13.468x | 177.9542% |
| 0.85 | 10 | +0.30 | 37.2100% | 0.0483 | 37.2433% | 19.6874% | 2.687x | 5.079x | 89.0037% |
| 0.85 | 12 | +0.30 | 33.0919% | 0.0471 | 33.1177% | 14.2242% | 3.022x | 7.030x | 132.6455% |
| 0.85 | 16 | +0.30 | 27.0309% | 0.0444 | 27.0657% | 7.4251% | 3.699x | 13.468x | 264.0472% |

**Conclusion — High conditional math:** positive dependence raises an all-over ticket’s hit probability at the same marginal probabilities; it also lowers its fair payout. It creates an edge only against a quote that undercharges for the dependence. Negative dependence can destroy ticket EV. Mixed overs/unders reverse appropriate covariance signs; structural exclusions must be handled exactly. [C; S04,S10]

## Shared model-error compounding: dollar losses

Let quoted model probability be `p_hat`, true probability `p_hat−delta`, and all-hit payout initially `D=p_hat^(−n)`. Then `ROI=((p_hat−delta)/p_hat)^n−1`. This isolates shared optimism with **zero** modeled edge before error. A second column grants a claimed **+2% relative ROI per leg**, i.e. `D=(1.02/p_hat)^n`; its true ticket ROI is `1.02^n*((p_hat−delta)/p_hat)^n−1`. All legs are assumed conditionally independent; this is a systematic calibration error, not a copula effect. [C]

| Model leg p | Legs | Optimism (pp) | True ticket p | ROI, model-fair quote | EV / $10 | EV / $100 | ROI, claimed +2%/leg | EV / $10, +2% quote | EV / $100, +2% quote |
|---|---|---|---|---|---|---|---|---|---|
| 0.75 | 10 | 1 | 4.9240% | -12.5611% | -$1.26 | -$12.56 | 6.5875% | $0.66 | $6.59 |
| 0.75 | 10 | 2 | 4.2976% | -23.6839% | -$2.37 | -$23.68 | -6.9711% | -$0.70 | -$6.97 |
| 0.75 | 10 | 3 | 3.7439% | -33.5167% | -$3.35 | -$33.52 | -18.9573% | -$1.90 | -$18.96 |
| 0.75 | 10 | 5 | 2.8248% | -49.8388% | -$4.98 | -$49.84 | -38.8538% | -$3.89 | -$38.85 |
| 0.75 | 12 | 1 | 2.6964% | -14.8773% | -$1.49 | -$14.88 | 7.9562% | $0.80 | $7.96 |
| 0.75 | 12 | 2 | 2.2902% | -27.6999% | -$2.77 | -$27.70 | -8.3059% | -$0.83 | -$8.31 |
| 0.75 | 12 | 3 | 1.9408% | -38.7290% | -$3.87 | -$38.73 | -22.2936% | -$2.23 | -$22.29 |
| 0.75 | 12 | 5 | 1.3841% | -56.3040% | -$5.63 | -$56.30 | -44.5830% | -$4.46 | -$44.58 |
| 0.75 | 16 | 1 | 0.8086% | -19.3272% | -$1.93 | -$19.33 | 10.7465% | $1.07 | $10.75 |
| 0.75 | 16 | 2 | 0.6504% | -35.1088% | -$3.51 | -$35.11 | -10.9183% | -$1.09 | -$10.92 |
| 0.75 | 16 | 3 | 0.5216% | -47.9597% | -$4.80 | -$47.96 | -28.5598% | -$2.86 | -$28.56 |
| 0.75 | 16 | 5 | 0.3323% | -66.8420% | -$6.68 | -$66.84 | -54.4812% | -$5.45 | -$54.48 |
| 0.80 | 10 | 1 | 9.4683% | -11.8198% | -$1.18 | -$11.82 | 7.4912% | $0.75 | $7.49 |
| 0.80 | 10 | 2 | 8.3358% | -22.3670% | -$2.24 | -$22.37 | -5.3659% | -$0.54 | -$5.37 |
| 0.80 | 10 | 3 | 7.3267% | -31.7650% | -$3.18 | -$31.76 | -16.8219% | -$1.68 | -$16.82 |
| 0.80 | 10 | 5 | 5.6314% | -47.5540% | -$4.76 | -$47.55 | -36.0686% | -$3.61 | -$36.07 |
| 0.80 | 12 | 1 | 5.9092% | -14.0105% | -$1.40 | -$14.01 | 9.0554% | $0.91 | $9.06 |
| 0.80 | 12 | 2 | 5.0715% | -26.2002% | -$2.62 | -$26.20 | -6.4040% | -$0.64 | -$6.40 |
| 0.80 | 12 | 3 | 4.3440% | -36.7866% | -$3.68 | -$36.79 | -19.8302% | -$1.98 | -$19.83 |
| 0.80 | 12 | 5 | 3.1676% | -53.9048% | -$5.39 | -$53.90 | -41.5402% | -$4.15 | -$41.54 |
| 0.80 | 16 | 1 | 2.3016% | -18.2301% | -$1.82 | -$18.23 | 12.2526% | $1.23 | $12.25 |
| 0.80 | 16 | 2 | 1.8772% | -33.3080% | -$3.33 | -$33.31 | -8.4462% | -$0.84 | -$8.45 |
| 0.80 | 16 | 3 | 1.5270% | -45.7485% | -$4.57 | -$45.75 | -25.5243% | -$2.55 | -$25.52 |
| 0.80 | 16 | 5 | 1.0023% | -64.3926% | -$6.44 | -$64.39 | -51.1187% | -$5.11 | -$51.12 |
| 0.85 | 10 | 1 | 17.4901% | -11.1610% | -$1.12 | -$11.16 | 8.2942% | $0.83 | $8.29 |
| 0.85 | 10 | 2 | 15.5160% | -21.1881% | -$2.12 | -$21.19 | -3.9288% | -$0.39 | -$3.93 |
| 0.85 | 10 | 3 | 13.7448% | -30.1849% | -$3.02 | -$30.18 | -14.8958% | -$1.49 | -$14.90 |
| 0.85 | 10 | 5 | 10.7374% | -45.4606% | -$4.55 | -$45.46 | -33.5167% | -$3.35 | -$33.52 |
| 0.85 | 12 | 1 | 12.3410% | -13.2390% | -$1.32 | -$13.24 | 10.0339% | $1.00 | $10.03 |
| 0.85 | 12 | 2 | 10.6890% | -24.8533% | -$2.49 | -$24.85 | -4.6958% | -$0.47 | -$4.70 |
| 0.85 | 12 | 3 | 9.2420% | -35.0261% | -$3.50 | -$35.03 | -17.5973% | -$1.76 | -$17.60 |
| 0.85 | 12 | 5 | 6.8719% | -51.6883% | -$5.17 | -$51.69 | -38.7290% | -$3.87 | -$38.73 |
| 0.85 | 16 | 1 | 6.1442% | -17.2504% | -$1.73 | -$17.25 | 13.5974% | $1.36 | $13.60 |
| 0.85 | 16 | 2 | 5.0728% | -31.6802% | -$3.17 | -$31.68 | -6.2115% | -$0.62 | -$6.21 |
| 0.85 | 16 | 3 | 4.1785% | -43.7246% | -$4.37 | -$43.72 | -22.7459% | -$2.27 | -$22.75 |
| 0.85 | 16 | 5 | 2.8147% | -62.0915% | -$6.21 | -$62.09 | -47.9597% | -$4.80 | -$47.96 |

**Conclusion — High:** longer tickets amplify common probability optimism. Errors are not diversified away by adding more sports or more tickets if the same model/news interpretation drives them. The repeated-bias scenario above is distinct from independent zero-mean parameter noise, which requires integrating a joint posterior rather than subtracting a fixed error everywhere. [C; S04,S07]

## Overlapping tickets: exact daily P/L, not a ticket-count illusion

Assume **20** independent base picks with equal true probability. Construct **five 12-leg** all-hit tickets as circular windows starting at picks **0,4,8,12,16**, each taking the next **12** indices modulo **20**. All tickets quote `D=.80^(−12)`. Each stake is **$10**, so the daily cost is **$50**. No payout cap. The appendix enumerates all **2^20** base-outcome patterns and aggregates the exact joint settlement distribution. This is more precise than Monte Carlo for this small universe. The independence is among *base picks*, never among the overlapping tickets. [C]

| Winning tickets | Daily P/L, five $10 stakes | p=.78 | p=.80 | p=.82 |
|---|---|---|---|---|
| 0 | -$50.00 | 83.3338% | 78.5611% | 72.7933% |
| 1 | $95.52 | 10.0596% | 11.9768% | 13.8709% |
| 2 | $241.04 | 5.9118% | 8.3091% | 11.4466% |
| 3 | $386.56 | 0.0000% | 0.0000% | 0.0000% |
| 4 | $532.08 | 0.0000% | 0.0000% | 0.0000% |
| 5 | $677.60 | 0.6949% | 1.1529% | 1.8892% |

| True p | Mean daily P/L | Daily SD | P(all tickets lose) | P(daily profit) | 5th pct | Median | 95th pct | Mean ticket r | N_eff |
|---|---|---|---|---|---|---|---|---|---|
| 0.78 | -$13.10 | $97.23 | 83.3338% | 16.6662% | -$50.00 | -$50.00 | $241.04 | 0.21370 | 2.6957 |
| 0.80 | $0.00 | $114.79 | 78.5611% | 21.4389% | -$50.00 | -$50.00 | $241.04 | 0.23620 | 2.5710 |
| 0.82 | $17.24 | $134.58 | 72.7933% | 27.2067% | -$50.00 | -$50.00 | $241.04 | 0.25986 | 2.4516 |

Overlap pairs and their ticket correlations at assumed p=.82 [C]:

| Shared legs | Ticket outcome / P/L r | P(both tickets hit) |
|---|---|---|
| 4 | 0.123399 | 1.8892% |
| 8 | 0.396331 | 4.1785% |

Exact quoted return **14.55191523x**; independence across tickets would instead give P(no win) **61.5778%**, P(all five win) **0.0007%**. The actual overlap gives **72.7933%** and **1.8892%**, respectively. Exactly three or four ticket wins are impossible for this chosen window geometry; other overlap structures differ. [C]

Pairwise tickets sharing `m` picks have joint hit probability `p^(24−m)` and binary/return correlation `(p^(24−m)−p^24)/(p^12(1−p^12))`. For equal stakes and returns, the variance-equivalent independent ticket count is `N_eff=5/(1+4*r_bar)`. It is a variance diagnostic, not proof that the whole tail distribution behaves like that many independent bets. Exact overlap geometries can force impossible hit-count combinations, as this construction does. [C; S04]

**Conclusion — High:** overlap leaves the sum of individual EVs unchanged but concentrates good and bad days. A shared pick can kill several tickets at once. The example’s base-pick independence is optimistic if injuries, game pace, forecast calibration or a common market feed link the picks. [C; S04]

## Simultaneous-bet Kelly: optimize the slate, then fraction it

Thorp’s log-growth framework and the simultaneous-games literature require the *joint* distribution of returns [S05,S06]. Grant, Johnstone and Kwon’s replication result depends on multiplicative payouts and available combinations; it does not tell us to multiply standalone stakes for an arbitrary restricted slate. Their accessible abstract, not paywalled full derivation, is the support used here. Fractional Kelly reduces exposure but does not turn a wrongly estimated edge into a real one [S07].

For scenario `s`, ticket return `R_sj=D_j*hit_sj−1`, and fraction vector `f`, solve `maximize Σ_s pi_s log(1+Σ_j f_j R_sj)` subject to `f_j≥0`, `Σf_j<1`. The exact scenario probabilities above permit a direct concave optimization. Use the same **.82** true probability and **.80** price benchmark as the positive-edge portfolio illustration. These probabilities are assumed known for calculation, not known in practice. The numerical solution is checked against the budget constraint and analytic gradient. [C; S05–S07]

| Policy (symmetric tickets) | Bankroll / ticket | Total exposed | Each / $1,000 | Total / $1,000 | Each / $5,000 | Total / $5,000 | Expected daily log growth |
|---|---|---|---|---|---|---|---|
| Standalone Kelly added together | 2.54495% | 12.72473% | $25.45 | $127.25 | $127.25 | $636.24 | 0.0048001 |
| Joint full Kelly | 1.37249% | 6.86247% | $13.72 | $68.62 | $68.62 | $343.12 | 0.0104725 |
| Joint half Kelly | 0.68625% | 3.43123% | $6.86 | $34.31 | $34.31 | $171.56 | 0.0081268 |
| Joint quarter Kelly | 0.34312% | 1.71562% | $3.43 | $17.16 | $17.16 | $85.78 | 0.0049214 |

Stress the same quarter-Kelly dollar allocations, without pretending the model updates [C]:

| True p | EV daily / $1,000 bankroll | Expected daily log growth | Worst daily loss / $1,000 |
|---|---|---|---|
| 0.78 | -$4.49 | -0.0050266 | $17.16 |
| 0.80 | $0.00 | -0.0007198 | $17.16 |
| 0.82 | $5.92 | +0.0049214 | $17.16 |

**Conclusion — High conditional math; Low actionable stakes:** use dollar stakes from a simultaneous objective, not five independent Kelly recommendations added together. A uniform fraction of the joint optimum is the fractional policy illustrated here; it is not an independently reoptimized utility model. At the fair **.80** probability benchmark the optimum is **$0**; under the pessimistic **.78** case it is also **$0**. Rounding a small recommended stake up to a platform minimum changes the exposure. [C; S05–S07]

## Dabble / PrizePicks versus sportsbook parlays

For identical all-hit legs with fixed total-return multiplier `D`, equal independent per-leg break-even is `p_BE=D^(−1/n)`. For American odds `−a`, decimal return is `1+100/a`, break-even is `a/(a+100)`. These are **price thresholds**, not estimates of true probability. Pick’em beats a sportsbook on the same legs if its actual all-hit payout is larger. Different thresholds, correlations, void rules, cap or partial-return payouts invalidate that direct comparison. [C; S11,S12]

### All-hit schedules and equal-leg comparisons

Dabble schedule is the official live All-In table [S11]. No listed All-In schedule beyond its displayed maximum is inferred. PrizePicks figures below are **Power Play minimum guarantees**, not a leaderboard win probability; the live page conditions eligibility on product terms and not using Early Payout [S12]. Its leaderboard payouts, possible ties, and adjusted projections are separate. The ratio columns are fixed pick’em payout divided by the independently multiplied sportsbook payout: above **1** favors the pick’em payout *for identical legs*. [C]

| Applicable schedule | Legs | Gross return | Equal-leg BE p | Payout ratio vs −110 legs | vs −120 | vs −150 |
|---|---|---|---|---|---|---|
| Dabble All-In [S11] | 2 | 3x | 57.7350% | 0.8231 | 0.8926 | 1.0800 |
| Dabble All-In [S11] | 3 | 6x | 55.0321% | 0.8623 | 0.9737 | 1.2960 |
| Dabble All-In [S11] | 4 | 10x | 56.2341% | 0.7528 | 0.8852 | 1.2960 |
| Dabble All-In [S11] | 5 | 20x | 54.9280% | 0.7887 | 0.9657 | 1.5552 |
| Dabble All-In [S11] | 6 | 40x | 54.0742% | 0.8262 | 1.0534 | 1.8662 |
| Dabble All-In [S11] | 7 | 80x | 53.4724% | 0.8656 | 1.1492 | 2.2395 |
| Dabble All-In [S11] | 8 | 150x | 53.4550% | 0.8501 | 1.1753 | 2.5194 |
| Dabble All-In [S11] | 9 | 275x | 53.5751% | 0.8164 | 1.1753 | 2.7714 |
| Dabble All-In [S11] | 10 | 500x | 53.7159% | 0.7775 | 1.1656 | 3.0233 |
| Dabble All-In [S11] | 11 | 1000x | 53.3670% | 0.8145 | 1.2716 | 3.6280 |
| Dabble All-In [S11] | 12 | 1500x | 54.3658% | 0.6400 | 1.0404 | 3.2652 |
| PrizePicks Power minimum guarantee [S12] | 2 | 3x | 57.7350% | 0.8231 | 0.8926 | 1.0800 |
| PrizePicks Power minimum guarantee [S12] | 3 | 6x | 55.0321% | 0.8623 | 0.9737 | 1.2960 |
| PrizePicks Power minimum guarantee [S12] | 4 | 10x | 56.2341% | 0.7528 | 0.8852 | 1.2960 |
| PrizePicks Power minimum guarantee [S12] | 5 | 20x | 54.9280% | 0.7887 | 0.9657 | 1.5552 |
| PrizePicks Power minimum guarantee [S12] | 6 | 37.5x | 54.6590% | 0.7746 | 0.9876 | 1.7496 |

Sportsbook leg price break-evens [C]: −110: **52.3810%**, −120: **54.5455%**, −150: **60.0000%**. A sportsbook all-hit parlay of those independently paid legs has the same equal-leg price threshold at every length; the total return still grows exponentially.

**Conclusion — High math; Medium product applicability:** do not transfer the easy alt-line probabilities in the ladder example into a standard pick’em payout table. If an alternate/discounted selection makes a leg easier, the platform may lower the displayed multiplier. Compare the actual same strikes. PrizePicks lists a **25x** leaderboard payout versus **37.5x** minimum guarantee for its **6-pick Power** in the fetched page; these are different outcome mechanisms, not interchangeable quotes [S12]. No verified PrizePicks all-hit schedule for the long ticket sizes is asserted.

### Hedge / Flex: full return distribution

For independent equal-probability legs, with `g_m` the total-return multiplier at `m` misses, `G(p)=Σ_m comb(n,m) p^(n−m)(1−p)^m g_m`; solve `G(p)=1`. With dependence, replace binomial probabilities with simulated/exact miss-count probabilities. A **1x** result is a refund, **0.5x** is a loss of half the stake. “Any payout” is not “profit.” Dabble’s verified Hedge tables [S11] and PrizePicks minimum-guarantee Flex schedules [S12] are used below; missing payouts are zero. [C]

| Schedule | Legs | Return multipliers, 0 misses onward | Equal-leg BE p | ROI at p=.55 | ROI at p=.60 |
|---|---|---|---|---|---|
| Dabble Hedge [S11] | 3 | 2.5 / 1.25 | 57.4281% | -7.3594% | 8.0000% |
| Dabble Hedge [S11] | 4 | 5 / 1.5 | 56.8902% | -9.3256% | 16.6400% |
| Dabble Hedge [S11] | 5 | 10 / 1.5 / 0.4 | 55.8287% | -5.3118% | 30.4640% |
| Dabble Hedge [S11] | 6 | 25 / 1.5 / 0.4 | 54.9239% | 0.7026% | 57.0752% |
| Dabble Hedge [S11] | 7 | 35 / 2.5 / 1 | 55.3578% | -3.5141% | 56.7642% |
| Dabble Hedge [S11] | 8 | 50 / 5 / 1.5 | 55.6631% | -7.1868% | 60.1234% |
| Dabble Hedge [S11] | 9 | 50 / 10 / 2 / 0.4 | 56.1520% | -12.3886% | 53.1362% |
| Dabble Hedge [S11] | 10 | 75 / 15 / 4 / 0.4 | 56.0581% | -12.7365% | 62.7884% |
| Dabble Hedge [S11] | 11 | 125 / 20 / 5 / 1 | 56.5163% | -19.2737% | 60.6385% |
| Dabble Hedge [S11] | 12 | 250 / 40 / 7.5 / 1 | 56.0698% | -16.1308% | 86.1552% |
| Dabble Hedge [S11] | 13 | 500 / 100 / 25 / 3 / 0.5 | 52.7617% | 47.4610% | 234.1151% |
| Dabble Hedge [S11] | 14 | 1000 / 100 / 25 / 5 / 1.5 / 0.5 | 53.3838% | 32.2331% | 206.5696% |
| Dabble Hedge [S11] | 15 | 2500 / 200 / 50 / 5 / 2 / 0.5 | 53.1039% | 46.4605% | 287.6391% |
| Dabble Hedge [S11] | 16 | 10000 / 250 / 20 / 8 / 3 / 1 / 0.5 | 52.9160% | 58.3343% | 381.4502% |
| PrizePicks Flex minimum guarantee [S12] | 2 | 2 / 0.5 | 61.8034% | -14.7500% | -4.0000% |
| PrizePicks Flex minimum guarantee [S12] | 3 | 3 / 1 | 57.7350% | -9.2500% | 8.0000% |
| PrizePicks Flex minimum guarantee [S12] | 4 | 6 / 1.5 | 55.0321% | -0.1750% | 29.6000% |
| PrizePicks Flex minimum guarantee [S12] | 5 | 10 / 2 / 0.4 | 54.2525% | 4.9826% | 43.4240% |
| PrizePicks Flex minimum guarantee [S12] | 6 | 25 / 2 / 0.4 | 54.2060% | 7.4970% | 66.4064% |

Cap sensitivity is calculated as a **hypothetical $50,000 gross-return cap**, because `picks.py:entry_ev` implements that cap; it is **not** independently reverified as a universal current Dabble rule [L03]. At a cap, use `g_m(stake)=min(g_m, cap/stake)` in every expectation. Stake size can change break-even on jackpot-heavy entries. [C]

| Entry | Stake | Uncapped jackpot | Hypothetical capped jackpot | Capped equal-leg BE | ROI at p=.60 |
|---|---|---|---|---|---|
| 12 All-In | $10.00 | 1500x | 1500x | 54.3658% | 226.5174% |
| 12 All-In | $100.00 | 1500x | 500x | 59.5780% | 8.8391% |
| 12 Hedge | $10.00 | 250x | 250x | 56.0698% | 86.1552% |
| 12 Hedge | $100.00 | 250x | 250x | 56.0698% | 86.1552% |
| 16 Hedge | $10.00 | 10000x | 5000x | 53.9603% | 240.3947% |
| 16 Hedge | $100.00 | 10000x | 500x | 55.5059% | 113.4448% |

**Conclusion — High:** comparing Hedge/Flex with an all-or-nothing sportsbook requires the full payoff vector and risk preference. Its headline jackpot alone cannot settle which product is better. Correlation can move mass into both jackpot and total-loss states while reducing intermediate-return states. [C; S04,S11,S12]

## Kalshi: distinguish per-leg costs from a combo’s own fee

General unrounded taker fee per contract is `f(P)=.07*P*(1−P)` when the series multiplier is **1**; the official schedule applies size/rounding and series exceptions, and maker coefficients/multipliers differ [S13]. Buying a contract at `P` costs `P+f`, so fair `p=P` yields ROI `1/(1+.07*(1−P))−1`. Fees are cash costs, not subtractions from event probability. The code’s unrounded formula is only this general case [L03].

A hypothetical chain of independently priced legs retaining winnings has fee-only expected return factor `Π_i[1/(1+.07*(1−P_i))]`. **Buying separate contracts simultaneously does not create an all-or-nothing parlay payoff**; a rollover additionally requires sequential availability, reusable cash and stable prices. The product below is a comparable multiplicative fee budget, not a claim that Kalshi charges every combo leg separately. A single combo contract priced `C` has its own applicable fee, often modeled here as `.07*C*(1−C)` only for the explicit general-fee scenario. Actual series and fill fees govern. [C; S13]

| Fair leg price | Legs | Unrounded leg fee | One-leg ROI | Hypothetical multiplied fee ROI | Effective multiplied return | One fair combo, general fee ROI |
|---|---|---|---|---|---|---|
| 0.50 | 10 | $0.017500 | -3.3816% | -29.1081% | 725.9329x | -6.5361% |
| 0.50 | 12 | $0.017500 | -3.3816% | -33.8217% | 2710.6644x | -6.5406% |
| 0.50 | 16 | $0.017500 | -3.3816% | -42.3294% | 37794.9986x | -6.5420% |
| 0.75 | 10 | $0.013125 | -1.7199% | -15.9271% | 14.9294x | -6.1965% |
| 0.75 | 12 | $0.013125 | -1.7199% | -18.7942% | 25.6361x | -6.3480% |
| 0.75 | 16 | $0.013125 | -1.7199% | -24.2384% | 75.5908x | -6.4807% |
| 0.80 | 10 | $0.011200 | -1.3807% | -12.9797% | 8.1044x | -5.8809% |
| 0.80 | 12 | $0.011200 | -1.3807% | -15.3661% | 12.3159x | -6.1200% |
| 0.80 | 16 | $0.011200 | -1.3807% | -19.9442% | 28.4415x | -6.3696% |
| 0.85 | 10 | $0.008925 | -1.0391% | -9.9182% | 4.5756x | -5.3226% |
| 0.85 | 12 | $0.008925 | -1.0391% | -11.7806% | 6.2021x | -5.6642% |
| 0.85 | 16 | $0.008925 | -1.0391% | -15.3905% | 11.3950x | -6.0859% |
| 0.90 | 10 | $0.006300 | -0.6951% | -6.7379% | 2.6747x | -4.3604% |
| 0.90 | 12 | $0.006300 | -0.6951% | -8.0300% | 3.2564x | -4.7828% |
| 0.90 | 16 | $0.006300 | -0.6951% | -10.5607% | 4.8267x | -5.3952% |

Sportsbook comparison: if each exact alt leg has expected-loss fraction `h`, independent multiplication gives ticket ROI `(1−h)^n−1`. These **2%/5%/10%** per-leg losses are assumptions, not measured alternate-line holds [C]. Equal `h` for different probability buckets is not implied by equal American juice.

| Assumed per-leg expected loss | Legs | Ticket ROI | EV / $10 | EV / $100 |
|---|---|---|---|---|
| 2.0000% | 10 | -18.2927% | -$1.83 | -$18.29 |
| 2.0000% | 12 | -21.5283% | -$2.15 | -$21.53 |
| 2.0000% | 16 | -27.6202% | -$2.76 | -$27.62 |
| 5.0000% | 10 | -40.1263% | -$4.01 | -$40.13 |
| 5.0000% | 12 | -45.9640% | -$4.60 | -$45.96 |
| 5.0000% | 16 | -55.9873% | -$5.60 | -$55.99 |
| 10.0000% | 10 | -65.1322% | -$6.51 | -$65.13 |
| 10.0000% | 12 | -71.7570% | -$7.18 | -$71.76 |
| 10.0000% | 16 | -81.4698% | -$8.15 | -$81.47 |

### Verified Moshrefi table: no long-ticket extrapolation

Moshrefi’s preprint matches cross-game combo executions with recent individual-leg executions; all eligible legs have **30–240 minutes to trading close**, not time to game start. The sample is **April 29–May 13, 2026**, with last-leg trades allowed within **300 seconds** [S14]. Its ratio is execution price divided by the product of matched leg prices, not an executable no-vig arbitrage measure. The conditional calibration claim belongs to the paper; it is not a proof that each leg price equals true probability.

| Legs | Trades N [S14] | Median price/product [S14] | Implied prefee ROI if leg product were true [C] |
|---|---|---|---|
| 2 | 5846 | 0.991 | 0.9082% |
| 3 | 3111 | 0.995 | 0.5025% |
| 4 | 1523 | 0.999 | 0.1001% |
| 5 | 928 | 1.005 | -0.4975% |
| 6 | 584 | 1.013 | -1.2833% |
| 7 | 371 | 1.037 | -3.5680% |
| 8 | 140 | 1.066 | -6.1914% |
| 9 | 67 | 1.105 | -9.5023% |
| 10 | 57 | 1.223 | -18.2339% |
| 11 | 12 | 1.305 | -23.3716% |

**Conclusion — Medium descriptive; Low long-tail precision:** the table verifies an observed price wedge, not a universal fee schedule. Its longest cells are sparse. No measured **12-/16-leg** markup was verified; effect size not quantified in sources. Do not extrapolate the paper’s regression into an actionable fee estimate. Means versus medians and asynchronous last prices versus actual asks matter [S14].

Illustration applying the observed median ratios to assumed independent **.80** legs, plus the general single-combo fee; not an observed trade or a claim that the source’s series charged that fee [C; S13,S14]:

| Legs | Assumed fair combo p | Synthetic marked-up price | General combo fee | Net ROI |
|---|---|---|---|---|
| 6 | 0.262144 | 0.265552 | $0.013652 | -6.1103% |
| 8 | 0.167772 | 0.178845 | $0.010280 | -11.2905% |
| 10 | 0.107374 | 0.131319 | $0.007985 | -22.9209% |
| 11 | 0.085899 | 0.112099 | $0.006967 | -27.8556% |

**Conclusion — High math; Medium fee applicability:** applying the separate-leg fee product and the combo’s own fee to the same quote would double-count costs unless the accepted contract actually charges both. Compare sportsbook `D` with exchange total cash cost and payoff directly; include actual combo markup, spread, rounding and execution size. [C; S13,S14]

## Tracking power: outcomes versus CLV

There are two plausible meanings of “+2% per leg.” At a fair price benchmark **p0=.80**, **+2% relative leg ROI** means `p1=.80*1.02=.816`; **+2 percentage points** means `p1=.82`, a relative return of **2.5%** per leg. For independent **12-leg** all-hit tickets, null hit rate `q0=p0^12`, alternative `q1=p1^12`; fixed payout `D=1/q0`. [C]

For ticket wins/losses, the appendix scans integer sample sizes and uses an exact one-sided binomial upper-tail critical value, significance **5%**, target power **80%** [C; S19]. This is a simple prespecified fixed-horizon test, not a sequential peeking plan. Counts below exclude selection, drifting probabilities, missing tickets and estimation of the benchmark. Real heterogeneous odds require scenario-specific likelihood or block simulation.

| Specified leg edge | Null ticket p | Alternative ticket p | True ticket ROI | Exact independent tickets | Reject at wins ≥ | Actual power | Days at 1 independent ticket/day | Days at 5 independent tickets/day | Overlapping 5/day: normal mean-test days |
|---|---|---|---|---|---|---|---|---|---|
| +2% relative ROI / leg | 6.8719% | 8.7153% | 26.8242% | 1298 | 105 | 80.0949% | 1298 | 260 | 496 |
| +2 percentage points / leg | 6.8719% | 9.2420% | 34.4889% | 806 | 68 | 80.1157% | 806 | 162 | 307 |

The overlapping-day count uses exact daily count means/variances in `(z_alpha*SD0+z_power*SD1)^2/(mean1−mean0)^2`, then rounds up; it is a **normal planning approximation**, not exact discrete power or an optimal likelihood-ratio test. It assumes new independent base picks on every day. [C]

CLV measures a noisy price signal without waiting for the rare all-hit outcome. Assume mean probability CLV is the same **.016/.020** signal as the specified edge, per-pick noise SD explicitly chosen in the table, **20** unique picks per day, and within-day correlation **.20**, independent days. Normal planning gives unique-observation requirement `ceil((z_.95+z_.80)^2*SD^2/signal^2)`; daily mean variance is `SD^2*(1+19*.20)/20`. The unknown CLV SD is an assumption, **not** a published empirical constant. Tiny normal-approximation sample requirements do not make inference reliable on a few real days. [C; S08]

| Edge signal assumption | Per-pick CLV noise SD | Independent unique observations, normal plan | Days, 20 picks/day and r=.20 | Outcome-overlap days / CLV days |
|---|---|---|---|---|
| +2% relative ROI / leg | 1.0 pp | 3 | 1 | 496.0x |
| +2% relative ROI / leg | 3.0 pp | 22 | 6 | 82.7x |
| +2% relative ROI / leg | 5.0 pp | 61 | 15 | 33.1x |
| +2% relative ROI / leg | 10.0 pp | 242 | 58 | 8.6x |
| +2 percentage points / leg | 1.0 pp | 2 | 1 | 307.0x |
| +2 percentage points / leg | 3.0 pp | 14 | 4 | 76.8x |
| +2 percentage points / leg | 5.0 pp | 39 | 10 | 30.7x |
| +2 percentage points / leg | 10.0 pp | 155 | 38 | 8.1x |

**Conclusion — High conditional math; Medium diagnostic:** CLV can converge much faster under the stated noise assumptions. It need not: a noisy, biased, stale or bettor-influenced close can invalidate the comparison. Positive CLV is evidence of price skill only against a relevant close, not proof of true probability or net profit on adjusted pick’em/Kalshi contracts. There is no universal tickets-to-days conversion or guaranteed convergence multiplier. [C; S08,L05]

**Conclusion — High:** settle and track *every unique leg as well as every ticket*. Leg outcomes provide much more information about marginal calibration than the rare all-hit result. Repeated legs across tickets do not count again. The unique-leg benchmark below explains why “we need thousands of losing parlays” is the wrong research design; forward paper tracking can collect evidence without staking those tickets. [C; S19,L02,L05]

| Same marginal hypothesis | Exact unique leg outcomes | Reject at wins ≥ | Actual power | Days at 20 independent unique picks/day |
|---|---|---|---|---|
| +2% relative ROI / leg | 3769 | 3056 | 80.0166% | 189 |
| +2 percentage points / leg | 2398 | 1951 | 80.0852% | 120 |

### Tracking fields and tests that make the analysis identifiable

| Record/test | Required finest detail | Why | Confidence |
|---|---|---|---|
| Forecast vintage | Player/stat/strike/side; participation treatment; mean and full distribution; parameter/model version; exact as-of time | Detect mean versus tail-shape error and revised-data leakage [L02,L06] | High |
| Executable entry | Book/product/jurisdiction; displayed and accepted payout; every leg; every partial-return tier; stake; fee; maximum gross/net return | Separates actual price from synthetic product and cap effects [S11–S14,L02] | High |
| Overlap graph | Unique pick ID, player and game/news cluster; ticket incidence matrix | Calculates scenario wealth and effective evidence; duplicate legs are not new samples [C,S04] | High |
| Same-contract close | Same strike/rules, opposite quote in same capture, de-vig method, depth/size, timestamp | Different thresholds require CDF translation; market CLV is a proxy [S08,L05] | High |
| Marginal calibration | Reliability/Brier/log loss by sport/stat/role, forecast bucket, alt strike, direction; held-out by date | A main-line fit does not establish calibration in selected tails [L02,L05,L06] | High |
| Joint calibration | Pair and all-hit frequencies, miss distribution, PIT/residual checks; event/date clustered intervals | Marginal calibration cannot identify the copula [S04,L04] | High |
| Robustness | Remove largest winners, stress common probability bias and fees, show P/L quantiles, untouched forward block | Avoid jackpot-driven narratives and recycled holdouts [L02,C] | High |

## Top 5 takeaways for big parlays

| Takeaway | Confidence |
|---|---|
| Price the actual joint event against the actual accepted payout. A high leg hit rate alone says nothing about value. | High [C,S04] |
| Audit common probability bias before multiplying legs. Small optimism compounds across the whole ticket and every overlapping ticket. | High [C,S07] |
| Fit and test the full alt-line distribution. Tail **relative** errors and favorite failure-probability errors matter; absolute sensitivity need not peak in tails. | High math; Medium model transfer [C,S01–S04] |
| Optimize one slate-level wealth distribution. Overlap can make several tickets much closer to one concentrated position than the ticket count suggests. | High conditional math [C,S05–S07] |
| Track unique legs, same-contract CLV and fees prospectively. Treat Dabble schedules, PrizePicks guarantees and Kalshi combo markups as different prices with different settlement rules. | High method; Medium live applicability [C,S08,S11–S14,L02,L05] |

## Executed calculation appendix

The following Python was actually run in this environment using Python 3, NumPy and SciPy. It prints/generates the tables inserted above; no external source result is inferred from a synthetic simulation. Seeds and assumptions are fixed. Monte Carlo precision is reported separately from model uncertainty. The exact enumeration and optimization require no proprietary data. `[C]` is the local original-calculation citation for every generated table.

```python
import math, json
from pathlib import Path
import numpy as np
from scipy.stats import nbinom, lognorm, norm, binom
from scipy.special import expit, logit
from scipy.integrate import quad
from scipy.optimize import minimize, brentq

out = {}
def table(headers, rows):
    return '| ' + ' | '.join(headers) + ' |\n|' + '|'.join(['---']*len(headers)) + '|\n' + '\n'.join('| ' + ' | '.join(map(str,row)) + ' |' for row in rows)
def pct(x): return f'{100*x:.4f}%'
def money(x):
    x=0. if abs(x)<.005 else x
    return ('-$' if x<0 else '$')+f'{abs(x):,.2f}'
def american(p): return f'{(-100*p/(1-p)) if p>=.5 else (100*(1-p)/p):+.1f}'
def survival(kind, x, mu, a):
    if kind=='NB': return nbinom.sf(x-1,1/a,(1/a)/(1/a+mu))
    return lognorm.sf(x,a,scale=mu*math.exp(-a*a/2))

# All distribution parameters below are example choices.
examples = [
 ('NBA points','NB',24.5,(62.58-24.5)/24.5**2,list(range(10,56,5))),
 ('NHL SOG','NB',2.9,.15,list(range(1,10))),
 ('NFL receiving yards','LN',65.,math.sqrt(math.log(1+(40/65)**2)),[9.5,19.5,29.5,39.5,49.5,59.5,69.5,79.5,99.5,124.5,149.5,174.5])]
sections=[]
for name,kind,mu,a,strikes in examples:
    odds=[]; sensitivity=[]
    variance=mu+a*mu**2 if kind=='NB' else mu**2*math.expm1(a*a)
    sections.append(f'### {name}: worked over ladder [C; S01–S03]\n\nMean {mu:g}; variance {variance:.5f}; SD {math.sqrt(variance):.5f}; dispersion parameter {a:.7f}. All values conditional on the stated assumptions.\n')
    for x in strikes:
        p=float(survival(kind,x,mu,a)); shade=.05 if p>=.7 else .10 if p>=.3 else .20
        qo=float(expit(logit(p)+shade));qu=float(expit(logit(1-p)+shade))
        odds.append([f'{x}+' if kind=='NB' else f'>{x}',pct(p),american(p),f'{1/p:.4f}',american(1-p),f'{shade:.2f}',pct(qo+qu-1),american(qo),pct(p/qo-1),money(10*(p/qo-1)),american(qu),pct((1-p)/qu-1)])
        vals=[float(survival(kind,x,mu-1,a)),float(survival(kind,x,mu+1,a)),float(survival(kind,x,mu,a*.8)),float(survival(kind,x,mu,a*1.2))]
        sensitivity.append([f'{x}+' if kind=='NB' else f'>{x}']+[f'{100*(v-p):+.4f}' for v in vals]+[f'{100*(vals[1]/p-1):+.3f}%',f'{100*(vals[3]/p-1):+.3f}%',pct(1-p),f'{-100*(vals[1]-p)/(1-p):+.3f}%',f'{-100*(vals[3]-p)/(1-p):+.3f}%'])
    sections.append(table(['Over strike','Fair over p','Fair over American','Fair over decimal','Fair under American','Assumed logit shift','Two-way overround','Shaded over odds','Over ROI','Over EV / $10','Shaded under odds','Under ROI'],odds))
    sections.append('\nSensitivity: signed **percentage points** except relative columns [C]. Under/failure relative changes use the complementary probability, which is the relevant small tail for easy over legs.\n\n'+table(['Strike','Mean −1','Mean +1','Dispersion −20%','Dispersion +20%','Mean +1 relative Δp','Dispersion +20% relative Δp','Baseline failure p','Mean +1 relative Δfailure','Dispersion +20% relative Δfailure'],sensitivity))
out['ALT']='\n\n'.join(sections)

# Historical raw-stat covariance from Thorrez, not a current conditional fit.
C=np.array([[62.58,3.56,-.68],[3.56,9.01,1.59],[-.68,1.59,8.35]])
rows=[]
for i,j,label in [(0,1,'Points / rebounds'),(0,2,'Points / assists'),(1,2,'Rebounds / assists')]:
    rows.append([label,f'{C[i,j]:.2f}',f'{C[i,j]/math.sqrt(C[i,i]*C[j,j]):+.6f}','Historical raw stats [S03,C]'])
rows += [['PRA variance with covariance',f'{C.sum():.2f}','SD '+f'{math.sqrt(C.sum()):.5f}','Sum of all covariance entries [C,S03]'],['PRA variance if independent',f'{np.trace(C):.2f}','SD '+f'{math.sqrt(np.trace(C)):.5f}','Drops covariance terms [C,S03]']]
out['EXTERNAL_CORR']='Thorrez’s historical single-player covariance produces the following conversions; it is not a league-wide fit [S03,C].\n\n'+table(['Pair / quantity','Covariance / variance','Derived correlation / SD','Meaning'],rows)

# Existing local data are read, not altered or refit.
d=json.loads(Path('data/correlations.json').read_text())
select=[('nfl','qb_wr'),('nfl','receptions_rec_yds'),('nfl','prop_total'),('nba','points_rebounds'),('nba','same_player:player_assists:player_points'),('nba','same_player:player_assists:player_rebounds'),('nba','teammates_same_stat'),('nhl','teammates_same_stat'),('nhl','same_player:player_points:player_shots_on_goal')]
rows=[]
for lg,k in select:
    v=d['leagues'][lg][k];b=v['outcome'];res=v.get('binary_residual',{});pit=v.get('pit') or {}
    val=lambda z:'Unavailable' if z.get('value') is None else f"{z['value']:+.5f}"
    rows.append([lg+' '+k,str(b['n']),val(b),f"[{b['ci_lo']:+.5f}, {b['ci_hi']:+.5f}]",val(res),val(pit),'[L04]'])
out['LOCAL_CORR']=table(['Pool / pair','Pair rows','Binary r','Stored 95% CI','Residual r','Normal-score PIT r','Source'],rows)

# Latent Gaussian stress tests. Each cell is one million simulations.
rows=[];N=1_000_000
for p in [.75,.8,.85]:
    zcrit=norm.ppf(p)
    for rho in [-.05,0.,.1,.2,.3]:
        rng=np.random.default_rng(20261021+round(p*1000)+round(rho*100))
        eps=rng.standard_normal((N,16))
        factor=rng.standard_normal(N) if rho>0 else None
        for n in [10,12,16]:
            a=eps[:,:n]
            if rho>0: z=np.sqrt(rho)*factor[:,None]+np.sqrt(1-rho)*a
            elif rho<0:
                mean=a.mean(axis=1,keepdims=True)
                z=np.sqrt(1-rho)*(a-mean)+np.sqrt(1+(n-1)*rho)*mean
            else:z=a
            q=float((z<=zcrit).all(axis=1).mean());se=math.sqrt(q*(1-q)/N);q0=p**n
            exact=q0 if rho==0 else quad(lambda f:norm.pdf(f)*norm.cdf((zcrit-np.sqrt(rho)*f)/np.sqrt(1-rho))**n,-10,10,epsabs=1e-11)[0] if rho>0 else None
            rows.append([f'{p:.2f}',n,f'{rho:+.2f}',pct(q),f'{100*se:.4f}',pct(exact) if exact is not None else 'MC only',pct(q0),f'{1/q:.3f}x',f'{1/q0:.3f}x',pct(q/q0-1)])
out['COPULA']=table(['Marginal p','Legs','Latent rho','MC all-hit p','SE (pp)','Quadrature / exact','Independent p','MC fair return','Independent fair return','ROI at independent payout'],rows)

rows=[]
for ph in [.75,.80,.85]:
 for n in [10,12,16]:
  for delta in [.01,.02,.03,.05]:
   roi=((ph-delta)/ph)**n-1;edge=(1.02*(ph-delta)/ph)**n-1
   rows.append([f'{ph:.2f}',n,f'{100*delta:.0f}',pct((ph-delta)**n),pct(roi),money(10*roi),money(100*roi),pct(edge),money(10*edge),money(100*edge)])
out['BIAS']=table(['Model leg p','Legs','Optimism (pp)','True ticket p','ROI, model-fair quote','EV / $10','EV / $100','ROI, claimed +2%/leg','EV / $10, +2% quote','EV / $100, +2% quote'],rows)

# Enumerate base-pick outcomes exactly, using integer masks.
sets=[[(4*j+k)%20 for k in range(12)] for j in range(5)]
x=np.arange(1<<20,dtype=np.uint32);wins=np.zeros(len(x),dtype=np.uint8)
for k in range(20): wins+=((x>>k)&1).astype(np.uint8)
pattern=np.zeros(len(x),dtype=np.uint8)
for j,t in enumerate(sets):
 mask=sum(1<<k for k in t);pattern+=(((x&mask)==mask).astype(np.uint8)<<j)
H=((np.arange(32)[:,None]>>np.arange(5))&1)
def scenario(p):
 return np.bincount(pattern,weights=p**wins*(1-p)**(20-wins),minlength=32)
def counts(p): return np.bincount(H.sum(axis=1),weights=scenario(p),minlength=6)
D=.8**-12
rows=[]
for k in range(6):rows.append([k,money(10*(D*k-5))]+[pct(counts(p)[k]) for p in [.78,.8,.82]])
text=table(['Winning tickets','Daily P/L, five $10 stakes','p=.78','p=.80','p=.82'],rows)
rows=[]
for p in [.78,.8,.82]:
 dist=counts(p);v=10*(D*np.arange(6)-5);mu=dist@v;sd=np.sqrt(dist@(v-mu)**2)
 q=p**12;rs=[]
 for j in range(5):
  for k in range(j+1,5):
   m=len(set(sets[j])&set(sets[k]));rs.append((p**(24-m)-q*q)/(q*(1-q)))
 rbar=float(np.mean(rs));neff=5/(1+4*rbar)
 quant=lambda a:money(v[min(5,int(np.searchsorted(np.cumsum(dist),a)))])
 rows.append([f'{p:.2f}',money(mu),money(sd),pct(dist[0]),pct(1-dist[0]),quant(.05),quant(.5),quant(.95),f'{rbar:.5f}',f'{neff:.4f}'])
text+='\n\n'+table(['True p','Mean daily P/L','Daily SD','P(all tickets lose)','P(daily profit)','5th pct','Median','95th pct','Mean ticket r','N_eff'],rows)
rows=[]
p=.82;q=p**12
for m in [4,8]:rows.append([m,f'{(p**(24-m)-q*q)/(q*(1-q)):.6f}',pct(p**(24-m))])
text+='\n\nOverlap pairs and their ticket correlations at assumed p=.82 [C]:\n\n'+table(['Shared legs','Ticket outcome / P/L r','P(both tickets hit)'],rows)
text+=f'\n\nExact quoted return **{D:.8f}x**; independence across tickets would instead give P(no win) **{pct((1-q)**5)}**, P(all five win) **{pct(q**5)}**. The actual overlap gives **{pct(counts(p)[0])}** and **{pct(counts(p)[5])}**, respectively. Exactly three or four ticket wins are impossible for this chosen window geometry; other overlap structures differ. [C]'
out['PORTFOLIO']=text

# Concave simultaneous Kelly optimization using exact scenario weights.
p=.82;pi=scenario(p);R=D*H-1
objective=lambda f:-pi@np.log1p(R@f)
grad=lambda f:-(pi/(1+R@f))@R
opt=minimize(objective,np.full(5,.01),jac=grad,method='SLSQP',bounds=[(0,.199)]*5,constraints=[{'type':'ineq','fun':lambda f:.999-f.sum(),'jac':lambda f:-np.ones(5)}],options={'ftol':1e-13,'maxiter':1000})
assert opt.success and max(abs(grad(opt.x)))<1e-5 and opt.x.sum()<1
f=opt.x;individual=(D*p**12-1)/(D-1)
rows=[]
for label,fs in [('Standalone Kelly added together',np.full(5,individual)),('Joint full Kelly',f),('Joint half Kelly',.5*f),('Joint quarter Kelly',.25*f)]:
 wealth=1+R@fs
 rows.append([label,f'{100*fs[0]:.5f}%',f'{100*fs.sum():.5f}%',money(1000*fs[0]),money(1000*fs.sum()),money(5000*fs[0]),money(5000*fs.sum()),f'{pi@np.log(wealth):.7f}'])
out['KELLY']=table(['Policy (symmetric tickets)','Bankroll / ticket','Total exposed','Each / $1,000','Total / $1,000','Each / $5,000','Total / $5,000','Expected daily log growth'],rows)
rows=[]
for ptrue in [.78,.80,.82]:
 ps=scenario(ptrue);fq=.25*f;wealth=1+R@fq
 rows.append([f'{ptrue:.2f}',money(1000*(ps@(R@fq))),f'{ps@np.log(wealth):+.7f}',money(1000*fq.sum())])
out['KELLY']+='\n\nStress the same quarter-Kelly dollar allocations, without pretending the model updates [C]:\n\n'+table(['True p','EV daily / $1,000 bankroll','Expected daily log growth','Worst daily loss / $1,000'],rows)

# Verified schedules copied from official fetched pages. All derived outputs are C.
dabble={2:3,3:6,4:10,5:20,6:40,7:80,8:150,9:275,10:500,11:1000,12:1500}
prize={2:3,3:6,4:10,5:20,6:37.5}
rows=[]
for product,schedule in [('Dabble All-In [S11]',dabble),('PrizePicks Power minimum guarantee [S12]',prize)]:
 for n,g in schedule.items():rows.append([product,n,f'{g:g}x',pct(g**(-1/n))]+[f'{g/(1+100/a)**n:.4f}' for a in [110,120,150]])
out['PICKEM']=table(['Applicable schedule','Legs','Gross return','Equal-leg BE p','Payout ratio vs −110 legs','vs −120','vs −150'],rows)
out['PICKEM']+='\n\nSportsbook leg price break-evens [C]: '+', '.join(f'−{a}: **{pct(a/(a+100))}**' for a in [110,120,150])+'. A sportsbook all-hit parlay of those independently paid legs has the same equal-leg price threshold at every length; the total return still grows exponentially.'
hedge={3:[2.5,1.25],4:[5,1.5],5:[10,1.5,.4],6:[25,1.5,.4],7:[35,2.5,1],8:[50,5,1.5],9:[50,10,2,.4],10:[75,15,4,.4],11:[125,20,5,1],12:[250,40,7.5,1],13:[500,100,25,3,.5],14:[1000,100,25,5,1.5,.5],15:[2500,200,50,5,2,.5],16:[10000,250,20,8,3,1,.5]}
flex={2:[2,.5],3:[3,1],4:[6,1.5],5:[10,2,.4],6:[25,2,.4]}
def expected(p,n,g):return sum(math.comb(n,m)*p**(n-m)*(1-p)**m*gm for m,gm in enumerate(g))
rows=[]
for prod,sch in [('Dabble Hedge [S11]',hedge),('PrizePicks Flex minimum guarantee [S12]',flex)]:
 for n,g in sch.items():
  root=brentq(lambda p:expected(p,n,g)-1,1e-10,1-1e-10)
  rows.append([prod,n,' / '.join(f'{v:g}' for v in g),pct(root),pct(expected(.55,n,g)-1),pct(expected(.60,n,g)-1)])
out['HEDGE']=table(['Schedule','Legs','Return multipliers, 0 misses onward','Equal-leg BE p','ROI at p=.55','ROI at p=.60'],rows)
rows=[]
for n,g,label in [(12,[1500],'12 All-In'),(12,hedge[12],'12 Hedge'),(16,hedge[16],'16 Hedge')]:
 for stake in [10,100]:
  capg=[min(gm,50000/stake) for gm in g]
  be=brentq(lambda p:expected(p,n,capg)-1,1e-10,1-1e-10)
  rows.append([label,money(stake),f'{g[0]:g}x',f'{capg[0]:g}x',pct(be),pct(expected(.60,n,capg)-1)])
out['CAP']=table(['Entry','Stake','Uncapped jackpot','Hypothetical capped jackpot','Capped equal-leg BE','ROI at p=.60'],rows)

rows=[]
for p in [.50,.75,.80,.85,.90]:
 fee=.07*p*(1-p)
 for n in [10,12,16]:
  retention=(1+.07*(1-p))**(-n)
  combo=p**n;single_ret=1/(1+.07*(1-combo))
  rows.append([f'{p:.2f}',n,f'${fee:.6f}',pct(1/(1+.07*(1-p))-1),pct(retention-1),f'{retention/p**n:.4f}x',pct(single_ret-1)])
out['FEES']=table(['Fair leg price','Legs','Unrounded leg fee','One-leg ROI','Hypothetical multiplied fee ROI','Effective multiplied return','One fair combo, general fee ROI'],rows)
rows=[]
for h in [.02,.05,.10]:
 for n in [10,12,16]:rows.append([pct(h),n,pct((1-h)**n-1),money(10*((1-h)**n-1)),money(100*((1-h)**n-1))])
out['HOLD']=table(['Assumed per-leg expected loss','Legs','Ticket ROI','EV / $10','EV / $100'],rows)
markups=[(2,5846,.991),(3,3111,.995),(4,1523,.999),(5,928,1.005),(6,584,1.013),(7,371,1.037),(8,140,1.066),(9,67,1.105),(10,57,1.223),(11,12,1.305)]
out['MARKUP']=table(['Legs','Trades N [S14]','Median price/product [S14]','Implied prefee ROI if leg product were true [C]'],[[n,N,f'{m:.3f}',pct(1/m-1)] for n,N,m in markups])
rows=[]
for n,N,m in markups:
 if n not in [6,8,10,11]:continue
 pjoint=.8**n;price=m*pjoint;fee=.07*price*(1-price)
 rows.append([n,f'{pjoint:.6f}',f'{price:.6f}',f'${fee:.6f}',pct(pjoint/(price+fee)-1)])
out['COMBO_FEE']='Illustration applying the observed median ratios to assumed independent **.80** legs, plus the general single-combo fee; not an observed trade or a claim that the source’s series charged that fee [C; S13,S14]:\n\n'+table(['Legs','Assumed fair combo p','Synthetic marked-up price','General combo fee','Net ROI'],rows)

# Exact fixed-horizon one-sided binomial power. Scan, because discrete power can dip.
def exact_n(q0,q1,limit=100000):
 ns=np.arange(1,limit+1)
 # isf gives k with P(X>k)<=alpha: rejection is X>=k+1.
 critical=binom.isf(.05,ns,q0).astype(int)+1
 powers=binom.sf(critical-1,ns,q1)
 ix=np.flatnonzero(powers>=.8)[0]
 return int(ns[ix]),int(critical[ix]),float(powers[ix])
q0=.8**12;power_rows=[];leg_rows=[];clv_rows=[]
za,zp=norm.ppf(.95),norm.ppf(.80)
for label,p1 in [('+2% relative ROI / leg',.816),('+2 percentage points / leg',.82)]:
 q1=p1**12;N,k,power=exact_n(q0,q1)
 # Mean daily K (number of ticket wins) using exact overlapping distributions.
 kgrid=np.arange(6);dist0=counts(.8);dist1=counts(p1)
 mu0=dist0@kgrid;mu1=dist1@kgrid
 sd0=math.sqrt(dist0@(kgrid-mu0)**2);sd1=math.sqrt(dist1@(kgrid-mu1)**2)
 days=math.ceil(((za*sd0+zp*sd1)/(mu1-mu0))**2)
 power_rows.append([label,pct(q0),pct(q1),pct(q1/q0-1),N,k,pct(power),N,math.ceil(N/5),days])
 nl,kl,powl=exact_n(.8,p1)
 leg_rows.append([label,nl,kl,pct(powl),math.ceil(nl/20)])
 for sd in [.01,.03,.05,.10]:
  signal=p1-.8;un=math.ceil((za+zp)**2*sd**2/signal**2)
  cd=math.ceil((za+zp)**2*sd**2*(1+19*.2)/(20*signal**2))
  clv_rows.append([label,f'{100*sd:.1f} pp',un,cd,f'{days/cd:.1f}x'])
out['POWER']=table(['Specified leg edge','Null ticket p','Alternative ticket p','True ticket ROI','Exact independent tickets','Reject at wins ≥','Actual power','Days at 1 independent ticket/day','Days at 5 independent tickets/day','Overlapping 5/day: normal mean-test days'],power_rows)
out['POWER']+='\n\nThe overlapping-day count uses exact daily count means/variances in `(z_alpha*SD0+z_power*SD1)^2/(mean1−mean0)^2`, then rounds up; it is a **normal planning approximation**, not exact discrete power or an optimal likelihood-ratio test. It assumes new independent base picks on every day. [C]'
out['CLV']=table(['Edge signal assumption','Per-pick CLV noise SD','Independent unique observations, normal plan','Days, 20 picks/day and r=.20','Outcome-overlap days / CLV days'],clv_rows)
out['LEG_POWER']=table(['Same marginal hypothesis','Exact unique leg outcomes','Reject at wins ≥','Actual power','Days at 20 independent unique picks/day'],leg_rows)

```

Execution environment: Python 3; NumPy **2.5.4**, SciPy **1.18.1** (queried locally). All inserted tables were generated by this code. [C]

## Sources

Every URL below was successfully opened by the live web tool or directly fetched with HTTP 200 during this run. A later direct-fetch block does not erase a successful browser open; both are disclosed. “Abstract only” limits the claims accordingly. Counts exclude local evidence and original calculations. All sources were checked on the research date stated above.

| ID | Author, year, title, venue and verified URL | Verification note |
|---|---|---|
| S01 | SciPy contributors (live; accessed 2026), *scipy.stats.nbinom*, SciPy Manual. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.nbinom.html | HTTP 200 direct fetch; full parameterization text read. Browser fetch initially timed out. |
| S02 | SciPy contributors (live; accessed 2026), *scipy.stats.lognorm*, SciPy Manual. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.lognorm.html | Opened official manual; direct HTTP 200. |
| S03 | Clayton Thorrez (undated; accessed 2026), *27/7/7, The Intriguing Statistics of LeBron James*, author analysis. https://cthorrez.github.io/lebron_27_7_7/index.html | HTTP 200; full article including variance/covariance tables read. Unreviewed historical analysis; no publication year invented. |
| S04 | Paul Embrechts, Alexander McNeil, Daniel Straumann (2002), *Correlation and Dependency in Risk Management: Properties and Pitfalls*, in *Risk Management: Value at Risk and Beyond* / author manuscript. https://people.math.ethz.ch/~embrecht/ftp/pitfalls.pdf | Opened PDF; direct HTTP 200. General dependence reference, not measured sports coefficients. |
| S05 | Edward O. Thorp (2006), *The Kelly Criterion in Blackjack Sports Betting, and the Stock Market*, *Handbook of Asset and Liability Management*, Elsevier. https://gwern.net/doc/statistics/decision/2006-thorp.pdf | Opened full PDF and metadata; direct HTTP 200. Earlier conference presentation and later chapter are the same research lineage. |
| S06 | Andrew Grant, David Johnstone, Oh Kang Kwon (2008), *Optimal Betting Strategies for Simultaneous Games*, *Decision Analysis*. https://pubsonline.informs.org/doi/10.1287/deca.1080.0106 | Opened publisher page with author/year/abstract (abstract only). Direct requests received 403; web open resolved successfully. No unread full-text numerical result used. |
| S07 | Leonard C. MacLean, Edward O. Thorp, William T. Ziemba (2010), *Good and bad properties of the Kelly criterion*, author manuscript. https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf | Opened PDF; direct HTTP 200; log-growth, estimation-risk and fractional-allocation discussion. |
| S08 | Joseph Buchdahl (2016), *Using Pinnacle.com’s Closing Line to Predict Profits*, Football-Data (browser title: *The Efficiency of the Pinnacle.com Closing Line*). https://www.football-data.co.uk/blog/pinnacle_efficiency.php | Opened article; direct HTTP 200. Empirical soccer benchmark, not a prop-specific CLV noise estimate. |
| S09 | Unabated (2026), *When Using Unabated’s Tools—Avoid These 5 Common Mistakes*, practitioner documentation. https://www.unabated.com/post/using-unabated-tools-avoid-these-common-mistakes | Opened article; direct HTTP 200. Sport/period-specific derivative guidance; no universal measured alt hold schedule. |
| S10 | Jack Andrews (2026 page date), *Knowing The Limits Of Your Advantage: Both Bettors And Bookmakers*, Unabated. https://www.unabated.com/post/knowing-the-limits-of-same-game-parlays | Opened article; direct HTTP 200. SGP risk/pricing discussion, not a universal numerical correlation-tax estimate. |
| S11 | Dabble (2026, September 3), *Payout Calculations for Voided or Adjusted Picks*, official Fantasy Help Center. https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks | Opened full article and both payout tables; direct HTTP 200. Customized entries may differ. Universal maximum cash payout not verified here. |
| S12 | PrizePicks (live; accessed 2026), *Potential Outcomes*, official Help Center. https://www.prizepicks.com/help-center/potential-outcomes | Opened full page; direct HTTP 200. Read distinct leaderboard and minimum-guarantee Power/Flex terms; not a universal schedule for every jurisdiction/product. |
| S13 | Kalshi (2026), *Fee Schedule for July 2026—July 7 update*, official exchange schedule. https://kalshi.com/docs/kalshi-fee-schedule.pdf | Opened full PDF with general and maker formulas and exceptions. Direct re-fetch was rate-limited (429); successful web PDF open is the resolving verification. Actual series and rounded order fee govern. |
| S14 | Niusha Moshrefi (2026), *Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets*, arXiv preprint, version 1. https://arxiv.org/html/2607.14430v1 | Opened full HTML; direct HTTP 200; read Table I, TTE definition and matching/filter methodology. Preprint, not peer-reviewed confirmation. |
| S15 | nflverse/nflreadr contributors (live; accessed 2026), *Load Player Level Stats*, nflreadr reference. https://nflreadr.nflverse.com/reference/load_player_stats.html | Opened API/function documentation; direct HTTP 200. Data source, not a documented betting effect size. |
| S16 | National Hockey League (historical game data; accessed 2026), *Gamecenter boxscore*, official public JSON API. https://api-web.nhle.com/v1/gamecenter/2024020001/boxscore | Opened actual JSON; direct HTTP 200. Verifies SOG/TOI and team/player fields, not completeness or vintage availability. |
| S17 | nba_api contributors (live; accessed 2026), *PlayerGameLog*, project endpoint documentation. https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/playergamelog.md | Opened schema and endpoint documentation; direct HTTP 200. Maintainer documentation for NBA endpoint; no claim the NBA endpoint itself was successfully queried this run. |
| S18 | Kalshi (live; accessed 2026), *Get Trades*, official API documentation. https://docs.kalshi.com/api-reference/market/get-trades | Opened endpoint reference; direct HTTP 200. Trade history alone does not prove executable asks or free trading. |
| S19 | SciPy contributors (live; accessed 2026), *binomtest*, SciPy Manual. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html | Opened official binomial-test reference; direct HTTP 200. Numerical power scan is original calculation [C]. |
| S20 | Kind of Lost (2026; author publishes under this name), *NBA DFS Correlation: 3 Seasons, 500,000 Pairs*, author blog. https://kindoflost.com/2026/09/nba-dfs-correlation-measured/ | Opened full article including corrected regime/spread tables via live web. Direct requests received 403; successful web open verifies resolution. Practitioner evidence; game-cluster inference not independently reproduced. |
| S21 | nachmany5 (2014; published byline), *Correlation Between No. 1 Receiver and Quarterback Point Totals*, PFF. https://www.pff.com/news/correlation-between-no-1-receiver-and-quarterback-point-totals | Opened article and tables; direct HTTP 200. Season fantasy-score comparison, not conditional game-level yardage correlation. |

**Verified external sources: 21.** `[C]`: Codex (2026), *Original Python calculations for Deep parlay math*, this repository document, executable appendix. `[L01–L06]`: local documents/code identified above; local evidence is not independently published external confirmation.
