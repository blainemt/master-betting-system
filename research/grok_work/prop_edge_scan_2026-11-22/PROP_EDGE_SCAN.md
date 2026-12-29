# Prop + game-line edge scan — 2026-11-22/23 (Blaine: "think about all of the different props and if there's an edge there")

Read-only. No bets, no orders, no DB writes. Scripts in this folder regenerate every number below.
Scope additions from Blaine at 11:43, 11:45 and 11:46 PM PT (game lines, scoring-event props, blowout alt spreads, college football) are included.

## Data used (sample sizes)
| Source | What | n |
|---|---|---|
| snapshots.db Kalshi ladders → `edge_hunt_2026-11-22/legs_*.json` (last quote ≤6h pregame, settled by Kalshi's public results) | NFL rec yds / receptions / rush yds / pass yds, spreads, totals | 39 games (Oct 29–Nov 22 PT) |
| same | NBA points / rebounds / assists / threes / PRA, spreads, totals | 173 games (Oct 21–Nov 22) |
| same | NHL goals / points, spreads, totals | 163 games (Oct 21–Nov 22) |
| master.db `quotes` | Kalshi game moneylines (NFL 112 legs, NBA 432, NHL 390); Underdog NFL anytime TD | 467 games; 92 graded TD player-games |
| master.db `forecasts` | our models, locked before start and graded after (games the model had not seen) | 35,513 graded forecasts |
| master.db `pick_log` | Dabble More/Less lines with `actual` | 24,936 graded lines; 9,625 NBA lines with a verified standard price |
| odds_hist.db | sportsbook props, last pre-kick snapshot, de-vigged consensus | NFL 16,742 (2023–25), NBA 76,711 (2023–26) |
| game_lines.db | NFL closes 2006–2026 (nflverse); NBA/NHL DraftKings 2026 | 5,549 / 230 / 219 games |
| data/cbb | CBB closing lines + finals | 17,096 games (2024–27 seasons) |
| CFB ESPN odds + finals (Drive cold archive `data_raw_cfb`, sha256 verified, restored to `/workspace/cfb_restore_2026-11-22` outside the repo) | CFB spreads / ML / totals | 3,447 games (2022–26) |

Not available anywhere locally: Kalshi CFB or CBB markets of any kind, Kalshi NFL TD ladders, Kalshi team totals, CFB/CBB player props with prices, NHL shots/saves/assists on Kalshi. Those slices could not be tested; there are no numbers for them.

## Method (preregistered in each script's docstring)
- Unit = one contract at the side's **ask** (taker), fee 0.07·P·(1−P). ROI = Σ(hit − ask − fee) / Σ(ask + fee). Also reported: calibration vs mid (hit − mid) and a hypothetical limit order filled at mid.
- SE clustered by game; 95% CI. Two-sided tests. Benjamini–Hochberg q = 0.10 across each family of discovery slices.
- Time split: discovery = games before **Nov 13 2026**; confirmation = Nov 13–22 (most recent games). Historical book data: discovery = older seasons, confirmation = latest two seasons.
- **SURVIVOR** = BH-significant in discovery AND same sign with CI excluding 0 in confirmation. **LEAD** = BH-significant but confirmation CI includes 0, or nominal p<0.05 in discovery and p<0.10 same sign in confirmation. Same rule for negatives → **AVOID**.
- Family sizes: Kalshi props 231 slices (127 BH rejections, every one negative); Kalshi alt lines 76 (5); book game lines 113 (45).

## Headline
**No prop or game-line slice shows a positive edge that survives the multiple-testing correction and the recent-games check.** Every BH-significant slice is negative. The market (Kalshi and books) is better calibrated than every one of our models on games they had not seen.

## (a) Market calibration — Kalshi props, taker at ask
### Promising leads (positive, not proven)
| Slice | ROI [95% CI] | n / games | Discovery → Confirmation | Notes |
|---|---|---|---|---|
| NFL receptions NO, 15–40¢ | **+16.3% [−1.6, +34.2]** | 478 / 39 | +17.0% (185) → +15.9% (293) | hit − mid +6.9 pts [+1.6, +12.1]; at mid +19.2% [+0.8, +37.6] |
| NFL all props NO, 15–40¢ | +11.2% [−4.8, +27.1] | 1,879 / 39 | +14.1% → +9.3% | hit − mid +5.3 pts [+0.7, +9.9] |
| NFL all props NO, 40–60¢ | +4.5% [−3.6, +12.6] | 1,725 / 39 | +9.2% → +1.7% | hit − mid +4.7 pts [+0.5, +8.8] |
| NFL rec yds NO, 15–40¢ | +10.6% [−8.0, +29.2] | 897 / 39 | +8.2% → +12.1% | |
| NHL game TOTAL YES just above the ladder median (depth 0–1 goal) | +14.5% [−3.0, +32.1] | 158 / 158 | +8.0% → +22.3% | hit − mid +8.6 pts [+0.9, +16.4]; same direction as the anytime-goal finding below |
| NHL anytime goal YES (0.5 rung) | −5.5% [−11.4, +0.4] at ask | 5,584 / 163 | | hit − mid +1.1 pts [+0.1, +2.1]: slightly underpriced vs mid, spread eats it; at mid +1.6% [−4.5, +7.8] |
The NFL NO 15–60¢ lead from the psychology review holds up in both halves, but with only 39 games every CI still includes 0. All of NFL NO combined is +0.9% [−2.7, +4.6] (n=10,911). The edge sits only in the 15–60¢ NO band (YES priced 40–85¢), and is strongest on receptions.

### Clearly losing (avoid) — confirmed in both halves
| Slice | ROI [95% CI] | n |
|---|---|---|
| NBA props, YES, all bands | −7.4% [−9.2, −5.6] | 39,362 |
| NBA props, NO, all bands | −6.4% [−7.8, −5.0] | 38,253 |
| NBA props NO 15–40¢ | −17.9% [−22.2, −13.7] | 8,649 |
| NBA PRA YES (all) | −11.7% [−14.9, −8.4] | 5,497 |
| NBA expensive NO 85–98¢ | −4.5% [−5.5, −3.5] | 8,531 |
| NBA threes NO (0.5 rung = "no three") | −18.0% [−24.5, −11.6] | 1,897 |
| NBA threes 0.5 YES / 1.5 YES / 1.5 NO / 2.5 NO | −4.6% / −5.4% / −7.0% / −5.1% | ~1,900 each |
| NBA assists NO at 1.5 | −23.3% [−29.1, −17.4] | 1,731 |
| NBA rebounds NO at 1.5 | −39.4% [−48.4, −30.5] | 1,678 |
| NHL props NO 85–98¢ | −3.7% [−4.8, −2.6] | 6,142 |
| NHL "no goal" NO (0.5 rung) | −3.3% [−4.5, −2.2] | 5,479 |
| NHL points NO (all) | −5.5% [−7.7, −3.3] | 7,251 |
| NFL props YES (all) | −12.5% [−19.7, −5.2] | 10,936 |
| NFL rec yds YES (all) | −12.4% [−20.2, −4.5] | 4,939 |
Long shots at 1–15¢ lose 15–60% on every sport (e.g., NBA YES 5–15¢ −21.8%, NHL points YES 5–15¢ −17.8%).

Scoring-event props both ways: NHL anytime goal YES −5.5% vs NO −3.3% (both lose; YES is closer to fair vs mid). NHL 1+ point YES −4.1% [−8.8, +0.6] vs NO −7.7% [−11.7, −3.7]. NBA 0–1 threes: both sides lose (see table). NFL anytime TD: no Kalshi data; at Underdog (92 player-games, 35 games) YES hit 42.4% vs no-vig 42.0%, YES ROI −13.3% [−32.9, +6.3], NO −10.3% [−25.6, +4.9]. Far too few to call.

## Game lines
- **Kalshi alt spreads / alt totals, depth beyond the ladder's own median** (`kalshi_altlines_scan.py`): no survivor.
  - NFL deep YES (fav wins by 14–21 more than expected): hit 5.7% vs 9¢ ask, ROI −39.9% [−83.8, +3.9], n=194, 39 games. 7–14 deep: hit − mid +0.3 pts [−6.9, +7.5], ROI −6.4%.
  - NBA deep YES 14–21: hit − mid +2.0 pts [−1.0, +5.0], ROI +5.0% [−22, +32], n=1,200. 21+: +1.6 pts [−0.5, +3.7], ROI +4.5% [−36, +45], n=1,069. Slightly cheap at mid, not significant.
  - Fading blowouts (deep NO) loses in NBA: 21+ NO −2.9% [−5.0, −0.8]; 14–21 NO −3.6% [−6.9, −0.3]. NFL 14–21 NO +1.8% [−2.7, +6.2].
  - Kalshi NFL alts priced against the empirical 2006–2025 NFL margin-residual tail: rungs where that tail says the price is too low returned −7.3% [−26.3, +11.8] on deep rungs (n=294, 38 games), and −49.8% at >3¢ claimed edge (n=41). The fat-tail model adds nothing over Kalshi's price.
- **Blowout tail shape** (fav margin − closing spread; book closes): NFL sd 13.2, P(beat spread by >21) 5.8% vs Normal 5.5%, so the tails are about normal. CFB sd 15.0: 9.3% vs Normal 8.1%; FBS-vs-FCS 11.9% (n=472) vs 8.9% in same-division games. **CBB big favourites (|spread| ≥ 14): P(>21 past the number) 4.9% (discovery 5.3%, confirmation 4.3%, n=2,784) vs 3.1% on the dog side and 3.1% Normal.** Yet big favourites lose at the main number (CBB fav 14.5–21 ATS −7.1% [−11.8, −2.5]; CFB fav 21+ −3.5%). So big favourites' margins are right-skewed: deep fav alts could be underpriced if a venue prices them symmetrically. We have no CBB/CFB alt prices to test this against.
- **Blowout scripts and player props** (correlation, conditioned on the outcome so not a bet by itself): when the favourite covered median+7, the underdog's player YES rungs (15–85¢) settled −10.7 pts below mid in NBA [−13.6, −7.9] (47 blowout games), vs +3.8 otherwise. NFL −12.5 [−20.4, −4.6] (14 games), NHL −12.7. Favourite players in NHL +17.8. This is the size of dependence a "deep alt + losing-team NO" combo carries. It is an edge only if the combo is quoted as if the legs were independent; we have no combo quotes to check.
- **Book game lines, both sides** (`book_gamelines_scan.py`): nothing beats the vig. Avoid: CBB ML dogs −13.7% [−16.4, −10.9] (n=16,583), CBB ML 5–15% dogs −26.8%, CFB ML dogs −16.8% [−23.2, −10.4] (2,931), CFB 5–15% dogs −46.2%, NFL ML favs −3.6% [−5.5, −1.7], NFL spread favs −5.3% [−7.9, −2.7] (5,377, 2006–26). NBA/NHL 2026 (≈220 games each): nothing significant.
- **Kalshi moneylines**: favourite–longshot shape. NFL favs +10.8% [−2.9, +24.5] (n=58), NFL dogs −37.3% [−68.9, −5.8]; NBA favs +3.8% [−4.3, +11.9], dogs −19.9% [−37.4, −2.5]. Kalshi NFL spread YES 60–85¢ (favourites covering short alts) +25.1% [+12.2, +37.9], n=111, 28 games (confirmation +27.9% [+16.4, +39.4]). But discovery was under the size floor, and 20 years of NFL closes show favourites losing (−3.6% ML, −5.3% ATS). Treat it as a 2026-season run, not an edge; watch only.

## (b) Our models vs the price, on games the models had not seen
- Every model has a **higher (worse)** log-loss than Kalshi's mid on the same rung (positive = model worse; for a few NFL models the CI includes 0): nba_assists +0.014 [+0.000, +0.029], nba_points +0.021 [+0.005, +0.038], nba_rebounds +0.028 [+0.015, +0.040], nba_threes +0.017 [+0.006, +0.028], nhl_points_v2 +0.013 [+0.003, +0.023], nfl_wr_yds_v2 +0.059 [+0.006, +0.112]; v2 NBA models are worse than v1.
- Betting the model's "edge" at the Kalshi ask: at >5¢ claimed edge, nba_rebounds −9.3% [−18.3, −0.3] (n=504), nhl_points_v2 −13.8% [−26.9, −0.7] (n=371), nba_assists +2.2% [−7.5, +11.9]. No threshold or model is positive in both halves with a CI above 0.
- Vs sportsbooks: also worse in log-loss. One weak lead: nba_assists_v2 at >5% EV, best price across books, +8.3% [+1.1, +15.4] (n=723, 135 games; discovery +8.7%, confirmation +7.3%, each CI includes 0). This is 1 of ~48 model/threshold tests, so it does not survive BH. "Best price" includes offshore books.
- **Dabble More/Less:** on lines with a verified standard price (|price| ≤ 115), Dabble is close to 50/50. NBA Less 53.1% [51.8, 54.4] (n=9,625; discovery 54.0%, confirmation 51.7%), NFL More 51.5%, NHL ~50%. All are below the 57.7% per-leg break-even for a 3x 2-pick (54.1% for a 6-pick 40x). The model's ≥60% picks on standard legs hit 51.8–52.9% NBA and 44–54% NFL: no edge, and the model is overconfident (it says ~67%). Two small things to watch: NBA standard legs where the model and the book no-vig both say ≥57.7% hit 63.0% [50.4, 75.7] (n=73), and NHL assists MORE (all standard legs) hit 59.0% [50.1, 68.0] (n=166; discovery 59.6%, confirmation 58.4%). Both CIs include the break-even. In NBA and NHL, the 67–73% hit rates show up only on legs where no Dabble price was captured, mostly low-line Less picks that are likely shielded (pay < 1x). They cannot be counted as an edge until the payout is known.

## Replication outside Kalshi/2026: are overs overpriced at books?
- NBA 2023–26 books (76,711 props, 1,297 games): overs hit **1.79 pts below** the de-vigged consensus [−2.20, −1.39]; discovery −1.87, confirmation (2025–26) −1.64. Threes −2.35, rebounds −2.01, points −1.51, assists −1.34. All are significant in both halves except points in 2025–26 (−1.04 [−2.13, +0.05]). **Real, replicated bias, but smaller than the vig.** Under at the best price across books: −0.5% overall (rebounds +0.2%, threes +0.5%, threes 15–40% +0.8%).
- NFL 2023–25 books (16,742): rush yds overs −2.38 pts [−4.03, −0.73] (discovery −2.73, confirmation −1.72), Under at best price −0.0%. Receptions −0.61 (2025 alone −2.10 [−4.16, −0.05]). Rec yds −0.03.
- Kalshi NBA, by contrast, shows no clear over-bias vs mid (all YES rungs −0.0 pts [−0.8, +0.8]; 40–60¢ YES −1.4 pts [−2.9, +0.05]). The overs bias is consistent across sports and years, but no venue we have pays enough to beat it as a taker.

## Structural angles
- Ladder consistency (same snapshot, adjacent rungs): non-monotone mids in 2 of 11,204 NFL pairs (0.02%), 99 of 38,240 NBA (0.26%), 0 of 7,661 NHL. **Zero fee-inclusive arbs** (YES low + NO high < $1). In the 99 NBA inversions the higher rung's settlement ran 19 pts below its mid, consistent with stale quotes. Too rare to matter at the last-snapshot resolution.
- NHL game total vs scoring props (125 games): the listed anytime-goal prices sum to 5.09 against an implied total of 6.21 (33.7 listed players). Whether that ratio is high or low predicts nothing (goal-prop residual slope −0.23 [−9.5, +9.3]; total residual slope +3.1 [−6.7, +13.5]). Anytime-goal YES settled +0.51 goals/game above mid in total, matching the +1.1 pt per-rung finding above.
- Scoring quirks checked: Dabble shielded/adjusted picks (above) are the one quirk that changes conclusions. Integer-line pushes were dropped. DNP/void handling on Kalshi player props was not tested (no inactive-player flag in the leg files).

## What this means for the $12 → growth plan
1. Keep the paper/forward test on **NFL NO 15–60¢, receptions first, as limit orders at or below mid.** It is the only positive lead with the same sign in both halves. It needs about 3x more games (Thanksgiving onward) before the CI can clear 0.
2. Stop expecting the model to find prop edges at Kalshi's taker prices. It is behind the market on every sport. The model-edge parlay idea needs a better model before it gets real money.
3. Never: Kalshi NBA props as taker (either side), cheap long shots under 15¢, NBA "no three" / "under 1.5 assists or rebounds" NO, NHL expensive NO 85–98¢, CBB/CFB moneyline dogs.
4. Worth capturing data for: Kalshi CBB/CFB alt spreads (CBB big-favourite right tail), Kalshi combo quotes (blowout-script dependence), and Dabble payout multipliers for the unpriced legs.

## Caveats
Kalshi data covers only Oct 21–Nov 22 2026 PT (NFL from Oct 29, 39 games). Taker fills assume the last quote ≤6h pregame was fillable; displayed size was not checked. The fee formula ignores per-order rounding up to the cent, which makes 1-contract bets slightly worse than shown. Mid-fill ROI is hypothetical (adverse selection). Discovery/confirmation is a time split of the same season, not a true forward test. The NFL NO lead was found on data that includes the confirmation window, so only games after Nov 22 count as independent.

## Files
`common.py` helpers · `kalshi_scan.py` (a) props by stat × side × band × scoring rung → `kalshi_scan.json/.log` · `kalshi_altlines_scan.py` alt spreads/totals depth + blowout correlation · `book_gamelines_scan.py` NFL/CFB/CBB/NBA/NHL ML/spread/total + tails + Kalshi-vs-empirical-tail · `kalshi_ml_td_scan.py` Kalshi ML + Underdog anytime TD · `model_edge_scan.py` (b) models vs Kalshi/books + Dabble · `dabble_drilldown.py` Dabble price-status split · `structural_hist_scan.py` ladder arbs, NHL total-vs-goal props, odds_hist replication.
