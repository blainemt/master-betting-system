# Dec 10 leg-selection autopsy: why six Kalshi tickets lost, and what to change

Written Thu Dec 10 2026, about 9:05 PM PT, from live box scores and Kalshi public GETs. Paper only. No bets, no pushes, no DB writes. Code and data are in this folder (`build_dataset.py`, `dec10_*.py`, `sim.py`, `leg_level.py`, `ft_*.py`, `oos_filters.py`, `pockets.py`).
Read-only sources: `data/real_kalshi_combos.jsonl` (leg_grades rows, 355 tickets, 5,843 distinct legs, Oct 28 to Dec 10), `research/forward_tracker/{log,results}.jsonl` (all logged NBA/NHL prop rungs with last pre-tip price and result, Dec 3 to Dec 10), ESPN box scores. I did not open master.db, odds_hist.db, pm.db or snapshots.db.

## 0. Headline (the honest version)

1. **The six losses were the expected outcome, not a near miss.** At the prices paid (product of the leg asks), the six tickets had win chances of 6.6%, 1.8%, 0.88%, 0.35%, 0.17%, 0.09%. The chance all six lose was **90%** before tip.
2. **Selection did better than price, not worse.** On the 215 distinct legs that are final or already determined, 16 missed. The asks imply 21.6 misses. No leg was reused across tickets (286 distinct legs, 286 slots). Misses do not cluster by game beyond chance (dispersion ratio 0.59).
3. **"Only one or two legs missed" is what a 40 to 70 leg ticket looks like when it is behaving.** GB100 had 1 miss against 3.6 expected on its 31 resolved legs. GB500 had 2 against 4.4. P(zero misses) with about 4 expected is about 2%. A ticket's win chance is about `edge / multiple` whatever the legs are. Better legs cannot make a 100x to 1000x ticket win often. They can only make it win slightly more often than its price says.
4. **What selection can change is edge per leg, and the biggest, cleanest lever in the data is the NO-side boundary leg** (section 3). Moving a NO prop one rung out turns 8 of the 9 known NO-prop misses into hits, but it converts miss risk into lower payout. It is not free (section 3.3).
5. **Low-threshold YES legs are not systematically mispriced** (section 4). A minutes filter is a weak candidate, not a pass.
6. **A "model p below ask" gate carries no information** (section 5). Do not adopt it.

## 1. Reconstruction of the six tickets (status as of about 8:50 PM PT, box scores plus Kalshi results)

Source of legs: `accept_fill*` rows in `data/real_kalshi_combos.jsonl` (GB100 has no leg_grades row yet, so its 39 legs come from its receipt row). Truth: ESPN box scores, cross-checked against Kalshi finalized results (zero disagreements). "Open" = game still in progress or threshold not yet reached.

| Ticket | Legs | Paid mult (Πask) | Hit | Miss | Open | Expected misses on resolved legs | Observed |
|---|---|---|---|---|---|---|---|
| DEC10B | 15 | 15x | 8 | 1 | 6 | 1.5 | 1 |
| GB50 | 47 | 56x | 38 | 2 | 7 | 3.3 | 2 |
| GB100 | 39 | 113x | 30 | 1 | 8 | 3.6 | 1 |
| GB250 | 53 | 283x | 31 | 5 | 17 | 3.6 | 5 |
| GB500 | 71 | 595x | 49 | 2 | 20 | 4.4 | 2 |
| GB1000 | 61 | 1159x | 43 | 5 | 13 | 5.2 | 5 |

The 16 distinct missed legs, full list. Five are not in the brief's list: GB50 Gui Santos, GB250 Gillespie and Miles Bridges, GB500 Dillon Brooks, GB1000 McDaniels. Isaiah Joe finished with 8 assists on ESPN (not 7).

| Ticket | Leg | Side | Ask | Model p | Actual | Proj min / played | Game (final margin; pregame line) | Status |
|---|---|---|---|---|---|---|---|---|
| DEC10B | Anfernee Simons: 1+ 3PM | YES | 0.83 | 0.854 | 0 | 22 / 28 | DET @ PHI (17) | final |
| GB50 | Sidy Cissoko: 4+ 3PM | NO | 0.93 | 0.953 | 4 | n/a / 27 | POR @ DAL (34) | final |
| GB50 | Gui Santos: 3+ 3PM | NO | 0.90 | 0.919 | 3 | 19 / 18 | DEN @ GS (17 live) | live: threshold already reached |
| GB100 | Kevin Durant: 4+ 3PM | NO | 0.89 | 0.900 | 4 | 33 / 16 | HOU @ LAC (16 live) | live: threshold already reached |
| GB250 | Zaccharie Risacher: 2+ reb | YES | 0.88 | 0.908 | 1 | 24 / 15 | POR @ DAL (34) | final |
| GB250 | Collin Gillespie: 5+ pts | YES | 0.86 | 0.861 | 3 | 26 / 27 | OKC @ PHX (19) | final |
| GB250 | Miles Bridges: 4+ reb | YES | 0.85 | 0.856 | 3 | 29 / 25 | OKC @ PHX (19) | final |
| GB250 | Isaiah Joe: 6+ ast | NO | 0.94 | 0.921 | 8 | 27 / 31 | DET @ PHI (17) | final |
| GB250 | Tre Jones: 2+ ast | YES | 0.93 | 0.917 | 1 | 22 / 20 | CHI @ ORL (5) | final |
| GB500 | Dillon Brooks: 5+ 3PM | NO | 0.92 | 0.916 | 5 | 30 / 36 | OKC @ PHX (19) | final |
| GB500 | Karl-Anthony Towns: 30+ pts | NO | 0.90 | 0.890 | 33 | 33 / 38 | NY @ CHA (11) | final |
| GB1000 | Mikal Bridges: 20+ pts | NO | 0.90 | 0.881 | 20 | 30 / 33 | NY @ CHA (11) | final |
| GB1000 | Ryan Rollins: 2+ reb | YES | 0.90 | 0.873 | 1 | 27 / 17 | TOR @ MIL (11) | final |
| GB1000 | Trae Young: 25+ pts | NO | 0.88 | 0.865 | 26 | 33 / 33 | IND @ WSH (1) | final |
| GB1000 | Tristan da Silva: 2+ reb | YES | 0.87 | 0.852 | 1 | 30 / 28 | CHI @ ORL (5) | final |
| GB1000 | Jaden McDaniels: 6+ ast | NO | 0.86 | 0.839 | 7 | 34 / 25 | MIN @ SAC (3 live) | live: threshold already reached |

Notes on the table:
- "Live" rows (Santos, Durant, McDaniels): the game is still in progress, but the player has already reached the NO line, so the NO leg is dead whatever happens next. Kalshi shows those markets at 0.99 YES and has not settled them yet. The jsonl does not have them as misses yet.
- The brief listed GB250 Risacher, Tre Jones, Joe; GB500 Towns; GB1000 Young, Bridges, da Silva, Rollins. All confirmed. GB1000 has 5 known misses, not 4, because McDaniels 6+ ast NO is dead.
- 9 NO misses: 5 landed exactly on the line (Cissoko 4, Santos 3, Durant 4, Brooks 5, Mikal Bridges 20), 2 one unit over (Young 26 vs 25, McDaniels 7 vs 6), Towns +3 on a 5-point rung, Joe +2.
- 7 YES misses: 4 had pregame projected minutes under 26 (Simons 21.5, Risacher 23.7, Jones 21.6, Gillespie 25.9). Four were in games decided by 17 or more (Simons, Risacher, Gillespie, Miles Bridges). Rollins played 17 of a projected 27. da Silva played his minutes (28) and took 1 rebound.
- Pregame lines were tight in the blowouts (POR@DAL was DAL -1.5 and finished +34; DET@PHI PHI -4.5, finished -17). Blowouts are **not predictable from the pregame spread** today. I could not test a spread-based blowout filter on earlier slates (only 2 of 26 cached ESPN events carry pregame lines).

## 2. Fix scorecard on today's tickets (hindsight test; Dec 10 is in-sample for every rule here)

Rules, applied to every leg on the ticket, not just the missed ones:
- **A1**: every NBA player-prop NO leg moves one rung further out (3PM +1, pts +5, reb +2, ast +2). Monotone: it can only remove misses, never add them.
- **A2**: two rungs out.
- **L**: drop NBA lowest-rung YES legs (3PM 1+, reb 2+, ast 2+).
- **C**: drop NBA YES props with forward-tracker projected minutes under 26.
- Price after a shift = `1 - k*(1 - ask)` per rung. k is the share of the miss probability the next rung still prices. k = 0.30 is the central value from the forward tracker (section 3.3). Results for k = 0.36 differ by under 7 points of multiple.
- "Open" legs are unknown. A ticket only counts as saved if every known miss is gone. It would still need its open legs.

| Ticket | Known misses: base | A1 | A2 | L | C | A1+L | A1+C | Multiple: base to A1 (k .30) |
|---|---|---|---|---|---|---|---|---|
| DEC10B | 1 | 1 | 1 | **0** | **0** | **0** | **0** | 15x to 5x |
| GB50 | 2 | **0** | **0** | 2 | 2 | **0** | **0** | 56x to 11x |
| GB100 | 1 | **0** | **0** | 1 | 1 | **0** | **0** | 113x to 13x |
| GB250 | 5 | 5 | 4 | 3 | 2 | 3 | 2 | 283x to 18x |
| GB500 | 2 | **0** | **0** | 2 | 2 | **0** | **0** | 595x to 16x |
| GB1000 | 5 | 2 | 2 | 3 | 5 | **0** | 2 | 1159x to 45x |

Takeaways:
- **A1 alone clears every known miss on GB50, GB100 and GB500.** It clears 1 of 5 on GB1000's NO side and none on DEC10B (YES miss) or GB250 (4 YES misses plus Joe, who needed two rungs).
- **A1 + L clears every known miss on 5 of 6 tickets (all but GB250).** DEC10B (L only), GB50, GB100, GB500 and GB1000.
- The prices are the catch. A1 turns GB50 into an 11x ticket, GB100 into 13x, GB500 into 16x to 22x. Every saved ticket survives by paying much less. They are still not locks: they would still need their 8 to 20 open legs.
- L removes 60 of the NBA YES legs across the tickets (49 hit, 5 missed, 6 open). C removes 17 (11 hit, 4 missed, 2 open). Of the 61 resolved YES legs with projected minutes of 26+, 58 hit and 3 missed. This is a sharp split today (4 of 15 vs 3 of 61 missed, about p 0.02), but it is one slate.

## 3. Hypothesis 1: boundary NO legs, move one rung out

### 3.1 Out of sample hit rate (distinct NO prop legs, ticket legs, Oct 28 to Dec 9, from the jsonl leg_grades)
Deduped by ticker. n = 1,401 NO player-prop legs (NBA pts/reb/ast/3PM, NHL pts/goals), ask band 0.70 to 1.0.

| Slice | n | Hit now | Hit one rung out | Hit two rungs out |
|---|---|---|---|---|
| All | 1,401 | 0.875 | **0.966** | 0.994 |
| Oct 28 to Nov 30 | 772 | 0.887 | 0.966 | 0.991 |
| Dec 1 to Dec 4 | 394 | 0.835 | 0.957 | 0.995 |
| Dec 8 to Dec 9 | 103 | 0.835 | 0.961 | 1.000 |
| Dec 10 (in-sample, final legs) | 132 | 0.955 | 0.992 | 1.000 |

By construction, one rung out removes about 72% of the misses (misses left: 0.28x), and it does this consistently by slice and by series. The shifted hit rate is computed from the actual stat each player finished with, so it is exact. The only uncertain part is the price.

Where NO misses land (units of rung step above the line): 3PM 16 of 21 misses exactly on the line, NHL points 64 of 94, rebounds 16 of 22, assists 8 of 14, NBA points 19 of 20 within one 5-point step (only 4 of 21 exactly on the number). Exactly-on-line is the dominant miss for count stats (3PM, NHL points) and much less so for points.

### 3.2 What it costs: the real next-rung price (forward tracker, Dec 6 to Dec 10, n = 758 rung pairs, last pre-tip quotes)
This is a full-population test, not just selected legs. Both rungs have a logged price and a Kalshi result.

| Rung N NO ask band | n | N: ask / hit / EV per $ incl fee | N+1: ask / hit / EV per $ incl fee | k (share of miss risk still priced) |
|---|---|---|---|---|
| 0.80 to 0.85 | 153 | 0.819 / 0.778 / -6.2% | 0.947 / 0.922 / -3.0% | 0.29 |
| 0.85 to 0.90 | 83 | 0.868 / 0.843 / -3.7% | 0.966 / 0.964 / -0.4% | 0.26 |
| 0.90 to 0.95 | 16 | 0.909 / 1.000 / +9.3% | 0.974 / 1.000 / +2.5% | 0.29 |
| 3PM, .85 to .95 | 59 | 0.880 / 0.881 / -0.6% | 0.961 / 0.966 / +0.2% | 0.32 |

(`ft_pairs.py`; the earlier pool-based k of about 0.4 was biased high because the pools excluded asks of 0.95 and above, so I use k = 0.26 to 0.36.)

So the next rung is priced fairly or slightly cheap relative to its hit rate, and the current rung runs about 2.5 pts rich. A one-rung shift multiplies a leg's payout by about `ask / (1 - 0.3*(1-ask))`, about 0.93x per leg at a 0.90 ask. That is why GB50 goes from 56x to 11x.

### 3.3 Is the shift an edge or just less risk for less payout?
- Edge per unit of multiple used (ln hit/ask-with-fee over ln-multiple), measured on the 1,401 ticket legs: now +0.09, shifted +0.17 at k = 0.30, +0.38 at k = 0.40. **Break-even k is 0.25.** The forward tracker measures k at 0.26 to 0.32, so the real gain is small and sits close to break-even.
- Verdict: **not a free edge.** It is a risk-for-payout trade that is roughly price neutral and modestly better than the rung it replaces (the original rung is 2 to 3 pts rich in the forward tracker). Use it to choose among NO rungs, not to expect free money.
- At the ticket level on the 77 fully final tickets from Dec 1 to Dec 9, A1 would have saved **6 of 76 lost tickets**, all six from the same Dec 3 slate (they lost only on NO-prop near-line misses), and cut the median multiple from 161x to about 34x. A1 plus dropping lowest-rung YES "saves" 11 of 76, but five of those become 1 to 7 leg tickets paying 1x to 4x, so ignore that number. On Dec 8 to Dec 9 it saves 0 of 17 because those tickets lost on CBB totals, CBB spreads and YES legs.

## 4. Hypothesis 2: low-threshold YES legs (1+ 3PM, 2+ reb, 2+ ast, More 0.5)

Forward tracker, NBA YES props, ask 0.80 to 0.96, hit vs ask, EV per $ incl fee, last pre-tip quote:

| Family | n | Hit | Ask | EV | Dec 3 to 6 / Dec 7 to 10 EV |
|---|---|---|---|---|---|
| 3PM 1+ YES | 116 | 0.897 | 0.863 | **+2.9%** | +2.2% / +4.5% |
| Reb 2+ YES | 127 | 0.874 | 0.879 | -1.4% | +0.4% / -5.1% |
| Ast 2+ YES | 66 | 0.894 | 0.891 | -0.4% | +6.3% / -17.3% |
| Pts 10 or lower YES | 94 | 0.830 | 0.856 | -4.0% | +4.0% / -16.9% |

- **There is no class-wide problem with low-threshold YES legs.** 3PM 1+ YES is the only family positive in both halves. Today it was 21 of 22.
- Today's reb 2+ YES was 21 of 24 and ast 2+ YES 7 of 8: roughly priced, with 4 misses in 32 legs vs about 3.2 expected.
- **Minutes filter (proj_min < 26, YES NBA props, ask .80 to .96)**: Dec 3 to Dec 8 n = 553. Removed 140 legs hit 0.843 vs ask 0.860 (-1.7 pts, game-cluster 95% CI -8.7 to +4.1). Kept 413 legs hit 0.889 vs ask 0.872. Split: TRAIN removed -1.8 pts, kept +5.1; TEST removed -1.7, kept -6.2. TEST fails the pre-registered bar (kept is worse than removed). With today (4 of 15 missed vs 3 of 61) the direction agrees. **Verdict: candidate, not a pass.** Low-rung YES only (reb/ast 2+, 3PM 1+) with proj_min < 26: TRAIN removed -3.0 vs kept +4.7; TEST -6.8 vs -0.5 (n 49 and 36 removed). Same sign both halves, wide CI.
- Other tags I looked for did not help: spread (bid-ask) bands, `cal_p - ask`, and the injury flag (7 legs flagged). Loss Autopsy's L10-side-rate features in `legs_all.jsonl` (Dec 1 to Dec 9, n = 275 YES prop legs) show no clean break: reb 0.9+ L10 rate hit .862 vs ask .892.
- What it would wrongly remove: 11 hits for 4 misses today, and 84% hits in the broader forward-tracker sample. The filter does not pay for itself as a leg gate. It is a weight on tail risk only.

## 5. Hypothesis 3: legs bought above model probability

- Today: 115 resolved distinct legs had model p below ask: 9 missed, hit rate 0.922 vs ask 0.909. The 100 legs with model p at or above ask: 7 missed, hit 0.930 vs ask 0.888. The "7 of 9 GB misses" figure is real (9 of 16 distinct misses had model p below ask) but those legs missed at their ask-implied rate. No signal.
- Out of sample: 3,324 ticket legs with a model p and an ask, hit minus ask by (model p - ask) bucket: -0.06 or lower (n 644) +0.001, -0.06 to -0.03 +0.022, -0.03 to 0 +0.016, 0 to +0.03 -0.004, +0.03 to +0.06 -0.020, +0.06 or higher +0.004. At ask 0.85+: +0.000, +0.009, +0.013, +0.008, +0.005, -0.017. **The market price predicts the hit rate; the model gap adds nothing in either direction.**
- Do not adopt a "model >= ask" gate. It would remove 115 of 215 legs today (53%) and 1,627 of 3,324 historically (49%), and it would not change the hit rate. The model is not useless as a leg ranker (it picked well versus the asks today), but it is not informative against the ask on these ladders.

## 6. Hypothesis 4: creative angles tested

- **Correlation / game script**: today's misses sit 2 to 3 per game at most and track expected counts (dispersion ratio 0.59, below the independence benchmark of 1). Today's misses come from 10 of 13 games, and no leg was reused. So correlation is not what killed these six. Historical autopsy (Loss Autopsy MISS_PATTERNS) lists correlated pairs as the top cause, but that was on tickets built from CBB totals and NHL points NO. Different mix.
- **Blowouts**: 4 of 7 YES misses and 7 of 13 final misses came in games with a margin of 17 or more (POR@DAL +34, OKC@PHX +19, DET@PHI +17). The pregame lines were -1.5, -3.5 and -4.5. Not selectable from the spread today.
- **Family map (forward tracker, ask .80 to .97, EV per $ incl fee, TRAIN Dec 3 to 6 / TEST Dec 7 to 10):**
  - Positive in both halves: **CBB total NO** (n 939, +2.1% / +2.7%), **NBA 3PM YES 1+** (n 116, +2.2% / +4.5%).
  - Negative in both halves: **CBB total YES** (n 966, -4.1% / -8.0%), **NBA reb NO** (n 268, -3.7% / -4.3%), NHL points NO (n 716, -1.9% / -1.4%).
  - Mixed: NBA 3PM NO higher rung (+1.2% / -1.5%), NBA pts NO (-2.8% / +3.1%), NBA ast NO (-5.8% / +2.4%).
  - Per-leg EV of about +2% compounds to about 1.5x at 20 legs. A per-leg EV of about -2% compounds to about 0.67x. At 40 or more legs, the choice of family matters far more than anything about individual legs.
- **Today's family mix** (resolved distinct legs): 3PM NO 49 legs hit .918 vs ask .901; pts NO 40 legs .925 vs .908; reb NO 28 legs 1.000 vs .905; reb YES lowest 24 legs .875 vs .900; 3PM YES lowest 22 legs .955 vs .886. So the slate was fine at the family level.

## 7. Recommended leg-selection change for the next tickets (paper first)

1. **Stop reading 1 to 2 misses on a 40+ leg ticket as "so close".** At `expected misses about Σ(1 - ask)`, a 47 leg ticket carries about 3.3 and has about a 2% chance of zero misses. State each ticket's honest win chance (about `1 / multiple`) at placement, and size the ticket count to that, not to the best-case story.
2. **NO prop legs: price both the line rung and the next rung, and prefer the next rung when its ask is 0.95 to 0.97.** Skip the NO leg entirely if the next rung is at 0.98+ (the 1c tick and the fee make it worth about nothing). This would have cleared 8 of the 9 known NO-prop misses today (Joe needs two). Expect the ticket's multiple to fall by about 6 to 8% per NO leg. Treat it as a risk-for-payout trade near break-even in EV, not an edge. Rule applies to NBA 3PM, pts, ast, reb and NHL points (NHL pts NO is -1.7% EV at the line rung, so shift it or skip it).
3. **Pick families by measured EV, not by hit rate.** Prefer CBB total NO and NBA 3PM YES 1+ (positive in both halves). Drop CBB total YES (already S8), NBA reb NO and NBA lowest-rung points YES unless the shifted rung clears it. Both of the positive pockets are small samples: n 116 and n 939 across 8 slates.
4. **YES legs: require projected minutes of 26 or more for NBA reb 2+ and ast 2+ (paper-tracking candidate, not an adopted rule).** It would have removed 4 of today's 7 YES misses, at the cost of 11 hits (15 resolved legs removed). It is not statistically supported across slates.
5. **Do not gate on model p versus ask.** No signal, and it would delete half the pool.
6. **Match legs to the multiple Blaine is aiming for.** Dec 8 asked for 10x to 50x. All of today's tickets except DEC10B were 56x to 1159x. A one-rung NO shift plus 15 to 25 legs lands in that 10x to 50x range, which is the multiple at which a ~5% to 10% win rate is a fair price. Selection cannot buy a win rate above `edge / multiple`.

## 8. Honest limits

- Every hypothesis came from looking at today's misses, so Dec 10 is in-sample for A1, A2, L and C. The out-of-sample parts are Oct 28 to Dec 9 ticket legs (rung shift hit rates) and the forward tracker, Dec 3 to Dec 10 (price, k, minutes, families).
- The shifted hit rate is exact (from final stat lines). The shifted price is estimated with k = 0.30, between 0.26 and 0.36 measured in the forward tracker. Break-even k is 0.25. If real next-rung asks were richer than k = 0.25, A1 loses EV.
- The forward tracker `proj_min` only exists on logged rows and `results.jsonl` had no Dec 10 results yet, so Dec 10 does not appear in the forward-tracker splits (TEST = Dec 7 to Dec 8 for the minutes filter, Dec 7 to Dec 10 for pairs).
- Ticket "saved" counts ignore the open legs and ignore that a shifted/replaced leg is a new bet. 22 legs on GB250, 20 on GB500 and others are still open.
- Tickets with unfinalized legs on live games can still change. GB100 is not in the jsonl leg_grades yet; I used its receipt row for the legs and the live results for outcomes.
- NHL is not in today's tickets; the NHL results are from historical tickets only.
