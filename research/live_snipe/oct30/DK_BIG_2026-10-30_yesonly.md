# Oct 30 DK Predictions — 2 YES-only $5 bets (built ~3:03 PM PT; Blaine [pt446u]: DK only offers YES on 'Player N+' boxes). Bot places nothing.

Prices = live Kalshi asks ~3:02 PM PT as DK proxy — **confirm payout in the DK app**. Model = calibrated prop score. Hit % treats legs as independent.
Rules: NBA only (no NJ@VGK / no live games), all props are **YES on N+** (no points), strict injury gate (KAT, Andrew Nembhard, Rui Hachimura and any listed player excluded), Model ≥ ask−4¢, |model−book|<15pp, ≤2 legs/game, Bet 1 and Bet 2 share **no** players or games' total sides. Teams verified on ESPN ~3:03 PM PT. DK app shows 4:40 PM for the 4:30 PM PT games.
**Game totals: UNVERIFIED on DK's Game Lines tab** (assumed both Over and Under exist; DK line may differ by 0.5–1 pt — use DK's line nearest to the one listed). Our NBA totals model is not calibrated, so totals are priced at market (no edge claimed); they're there for payout.
20% NBA Profit Boost (max $25 stake): boosted payout = $5 + 1.2 × profit. Likely one boost per bet/slip — check which bet DK applies it to (unverified).

## Bet 1 — ~18x

| Start (PT) | Game | Player / team | DK pick | Model | Price |
|---|---|---|---|---:|---:|
| 4:00 PM | CHA@WSH | Game total | Hornets/Wizards Over 219.5 | 48.5% (market) | 49¢ |
| 4:30 PM | NY@PHI | Tyrese Maxey (76ers) | 2+ assists | 94.2% | 94¢ |
| 4:30 PM | NY@PHI | Game total | Knicks/76ers Under 224.5 | 48.5% (market) | 49¢ |
| 5:00 PM | LAC@MIN | Ayo Dosunmu (Timberwolves) | 4+ rebounds | 61.8% | 59¢ |
| 7:00 PM | DEN@PHX | Christian Braun (Nuggets) | 4+ rebounds | 67.5% | 67¢ |
| 7:00 PM | DEN@PHX | Jamal Murray (Nuggets) | 4+ rebounds | 65.3% | 62¢ |

Multiplier **18.1x** → $5 pays **$90** (with 20% profit boost **$107**). Model hit **6.04%** (EV at price +9%). 6 legs. Overlap with placed Kalshi combos: Ayo Dosunmu, Christian Braun, Jamal Murray, Tyrese Maxey.

## Bet 2 — ~50x

| Start (PT) | Game | Player / team | DK pick | Model | Price |
|---|---|---|---|---:|---:|
| 4:30 PM | DET@BKN | Game total | Pistons/Nets Over 222.5 | 50.5% (market) | 51¢ |
| 4:30 PM | NY@PHI | Josh Hart (Knicks) | 1+ threes | 75.0% | 75¢ |
| 5:00 PM | HOU@DAL | Game total | Rockets/Mavericks Under 225.5 | 53.5% (market) | 54¢ |
| 5:00 PM | IND@MIA | Bam Adebayo (Heat) | 1+ threes | 73.8% | 74¢ |
| 5:00 PM | LAC@MIN | LaMelo Ball (Timberwolves) | 3+ threes | 64.8% | 65¢ |
| 5:00 PM | LAC@MIN | Game total | Clippers/Timberwolves Over 222.5 | 50.5% (market) | 51¢ |
| 7:00 PM | DEN@PHX | Aaron Gordon (Nuggets) | 1+ threes | 76.7% | 77¢ |
| 7:00 PM | DEN@PHX | Game total | Nuggets/Suns Over 231.5 | 50.5% (market) | 51¢ |

Multiplier **50.3x** → $5 pays **$251** (with 20% profit boost **$301**). Model hit **1.89%** (EV at price -5%). 8 legs. Overlap with placed Kalshi combos: Bam Adebayo, Josh Hart, LaMelo Ball.

## Notes
- ~20x props-only YES slips under the gate exist only at 18x with 7 placed-combo overlaps; 50x+ props-only YES slips are infeasible (YES floors that clear the gate are 60–94% legs), so totals carry the payout.
- Bet 2 is ~market EV (−5%) because 4 of 8 legs are coin-flip totals with vig; the 4 props carry the edge.
- If a box is missing on DK: swap to the nearest same-type YES leg in `dkbig/yesonly_tol0.04.json` (cands). Never add points.
- Builder: `dkbig/yesonly.py` (fixed bug: Over and Under of the same total can no longer appear together).

## Bet 3 — ~150x, the biggest payer (built ~3:02 PM PT; Blaine [pt448u])

Same rules (YES on N+ only, NBA, all games unstarted, strict injury gate, no points, Model ≥ ask−2¢), and no player or game total from Bets 1/2. 150x+ was infeasible with the ≥60% leg floor, so this pool lowers the YES-prop floor to Model ≥45% and adds moneylines/spreads at Kalshi mid (no edge claimed; **moneyline availability on DK's Game Lines tab is unverified**). Teams verified on ESPN 3:01 PM PT.

| Start (PT) | Game | Pick (team) | Model | Price |
|---|---|---|---:|---:|
| 4:00 PM | CHA@WSH | Anthony Davis (Wizards) 1+ threes | 58.9% | 57¢ |
| 5:00 PM | HOU@DAL | P.J. Washington (Mavericks) 6+ rebounds | 59.6% | 59¢ |
| 5:00 PM | HOU@DAL | Naji Marshall (Mavericks) 1+ threes | 58.4% | 53¢ |
| 5:00 PM | IND@MIA | Davion Mitchell (Heat) 2+ threes | 46.6% | 46¢ |
| 5:00 PM | LAC@MIN | Darius Garland (Clippers) 3+ threes | 54.2% | 52¢ |
| 5:00 PM | LAC@MIN | Clippers to win (moneyline) | 29.5% (market) | 30¢ |
| 7:00 PM | DEN@PHX | Devin Booker (Suns) 2+ threes | 54.1% | 52¢ |

Multiplier **150.4x** → $5 pays **$752** (with 20% profit boost **$901**). Model hit **0.83%** (~1 in 121; EV at price +24%). 7 legs (8th leg only lowered hit %). Overlap with placed Kalshi combos: Anthony Davis, Darius Garland, Davion Mitchell, P.J. Washington (different legs).
Stacks: Clippers ML + Garland 3+ threes (Garland hot from three is how the Clippers upset Minnesota); Marshall 1+ threes + P.J. Washington 6+ rebounds (both Mavericks, mild).
Starts first: Davis/CHA@WSH at 4:00 PM PT. Builder: `dkbig/bet3b.py` → `dkbig/bet3b.json`.
If the Clippers moneyline isn't offered: the best no-ML alternative ≥150x wasn't built; swap ML for a Darius Garland 2+ threes box only if DK shows a similar payout.

## Safest 8-pick slip — $25 with 20% NBA Profit Boost (built 3:47 PM PT; Blaine [pt460u] "make sure it hits")

Rules: YES on N+ only, no points, 4:30 PM PT games or later (no 4:00 games, no CHI@BOS — no clean start/row data), strict injury gate (KAT, Andrew Nembhard, Rui Hachimura, **and Naji Marshall — newly listed since Bet 3 was built; he is IN Bet 3, so swap that leg**). Props = calibrated Model; alt lines = Kalshi mid (market, ~95%). Teams verified on ESPN 3:46 PM PT. Builder: `dkbig/safe8.py` → `dkbig/safe8.json`.

| Start (PT) | Game | Pick (team) | Model | Price |
|---|---|---|---:|---:|
| 4:30 PM | NY@PHI | LeBron James (76ers) 2+ assists | 97.7% | 99¢ |
| 4:30 PM | NY@PHI | Jalen Brunson (Knicks) 2+ assists | 97.6% | 99¢ |
| 4:30 PM | ORL@TOR | Scottie Barnes (Raptors) 2+ assists | 97.0% | 98¢ |
| 4:30 PM | DET@BKN | Cade Cunningham (Pistons) 4+ assists | 94.1% | 98¢ |
| 4:30 PM | DET@BKN | Alt spread: Pistons +13.5 (Nets don't win by 14+) | 95.0% (market) | 96¢ |
| 5:00 PM | HOU@DAL | Alt total: Rockets/Mavericks Under 255.5 | 95.0% (market) | 96¢ |
| 7:00 PM | DEN@PHX | Devin Booker (Suns) 2+ assists | 95.9% | 99¢ |
| 7:00 PM | LAL@GS | Austin Reaves (Lakers) 2+ assists | 95.0% | 99¢ |

Expected combo: **~1.18x** (Kalshi proxy; DK's alt-line prices may differ — check app). $25 pays **~$29.40** (profit ~$4.40); with the 20% boost **~$30.28** (profit ~$5.28). Model hit **~71.6%** (independent legs; Cade 4+ ast and Pistons +13.5 correlate positively). All-props version (backups in place of the 2 alt lines): 69.1%, same ~1.18x.
Backups: **Amen Thompson (Rockets) 2+ assists** — 5:00 PM PT, Model 93.6%, 97¢; **Julius Randle (Nets) 2+ assists** — 4:30 PM PT, Model 93.1%, 95¢.
Caveat: 8 near-locks still fail ~28% of the time; a single early foul-trouble or blowout-rest night sinks it. There is no "sure hit".

## $25 8-pick slip, rebuilt to pay more — model-edge legs only (built 3:50 PM PT; Blaine [pt461u])

Rule (parent steer): every leg has calibrated Model ≥ price; no market-only alt spreads/totals. Games 4:30 PM PT+, no CHI@BOS, strict injury gate (KAT, Nembhard, Hachimura, Naji Marshall). Teams ESPN-verified 3:46–3:50 PM PT. **~4x is NOT reachable with 8 edge-only legs**: the near-lock 2+ assist legs price at 99¢ with Model 97–98% (just under price), and only 4 edge legs cost ≥84¢, so the lowest 8-leg edge slip is 9.7x. Builder `dkbig/mid8.py` → `mid8.json`.

| Start (PT) | Game | Pick (team) | Model | Price |
|---|---|---|---:|---:|
| 4:30 PM | NY@PHI | Jalen Brunson (Knicks) 4+ assists | 85.1% | 84¢ |
| 4:30 PM | NY@PHI | Tyrese Maxey (76ers) 2+ assists | 94.2% | 94¢ |
| 4:30 PM | DET@BKN | Michael Porter Jr. (Nets) 2+ assists | 63.3% | 59¢ |
| 5:00 PM | LAC@MIN | Jaden McDaniels (Timberwolves) 2+ assists | 74.8% | 73¢ |
| 5:00 PM | LAC@MIN | Darius Garland (Clippers) 2+ threes | 73.5% | 73¢ |
| 5:00 PM | IND@MIA | Bam Adebayo (Heat) 2+ assists | 86.5% | 86¢ |
| 7:00 PM | DEN@PHX | Christian Braun (Nuggets) 4+ rebounds | 67.5% | 67¢ |
| 7:00 PM | DEN@PHX | Aaron Gordon (Nuggets) 2+ assists | 80.3% | 72¢ |

**9.71x** → $25 pays **$243** (with boost **$286**). Model hit **13.1%**. Backups: Josh Hart (Knicks) 1+ threes 75.0% / 74¢; Mikal Bridges (Knicks) 1+ threes 69.8% / 69¢.
Closest-to-4x alternative (allows Model up to 2¢ under price on 3 near-locks): Brunson 2+ ast, LeBron 2+ ast, Barnes 2+ ast, Durant 4+ ast, Adebayo 2+ ast, Lendeborg (Warriors) 4+ reb, Gordon 2+ ast, Murray 1+ threes → **3.58x**, $25 pays $89 ($102 boosted), Model hit **33.6%** (`dkbig/mid8_alt2c.json`).
Caveat: our older calibration rule only trusted assist overs at ≥93%; 5 of 8 legs above are assist overs at 63–87%, so the edges there are less proven.

## Big Kahuna — $5, 8 legs, model-edge legs only (built 3:50 PM PT)

| Start (PT) | Game | Pick (team) | Model | Price |
|---|---|---|---:|---:|
| 4:30 PM | DET@BKN | Michael Porter Jr. (Nets) 2+ assists | 63.3% | 59¢ |
| 4:30 PM | NY@PHI | Jalen Brunson (Knicks) 4+ assists | 85.1% | 84¢ |
| 4:30 PM | NY@PHI | Mikal Bridges (Knicks) 2+ assists | 73.0% | 69¢ |
| 5:00 PM | HOU@DAL | Kevin Durant (Rockets) 6+ assists | 30.7% | 23¢ |
| 5:00 PM | LAC@MIN | Darius Garland (Clippers) 4+ threes | 37.1% | 29¢ |
| 5:00 PM | IND@MIA | Bam Adebayo (Heat) 2+ threes | 43.5% | 39¢ |
| 7:00 PM | DEN@PHX | Aaron Gordon (Nuggets) 4+ assists | 40.2% | 32¢ |
| 7:00 PM | DEN@PHX | Jamal Murray (Nuggets) 4+ threes | 41.4% | 35¢ |

**1003.7x** → $5 pays **~$5,019** (with boost **~$6,021**). Model hit **0.32%** (~1 in 310). Stacks: Gordon 4+ ast + Murray 4+ threes (Denver hot-shooting night); Brunson + Bridges assists (Knicks ball movement).
Safer big alt (302x, Model 0.91%, $5 → $1,511 / $1,812 boosted): Brunson 4+ ast, Maxey 2+ ast, Durant 6+ ast, Garland 4+ threes, LaMelo Ball (Timberwolves) 5+ threes, Adebayo 2+ ast, Gordon 2+ ast, Murray 4+ threes.
Backups: LaMelo Ball (Timberwolves) 5+ threes 34.5% / 29¢; Kevin Durant (Rockets) 4+ assists 63.0% / 55¢ (if 6+ is missing).
Caveat: high-threshold overs (6+ ast, 4+ threes) are the least-graded part of our model; the shown edges (~+7–8¢ each) may be optimistic. Prices = Kalshi proxy; confirm payout in the DK app. Builder `dkbig/kahuna8.py` → `kahuna8.json`.
