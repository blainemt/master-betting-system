# Strategy Conclusions — NFL / NBA / NHL (in season)

Written Oct 20, 2026 (PT). This builds on RESEARCH_NOTES.md, PAPERS_REVIEW.md, recommendations.json and USER_DIRECTIONS.md and does not repeat them. Every link below was opened and returned a page on Oct 20, 2026. MLB is covered only for lessons that carry over to other leagues (per Blaine's priority). No app code was changed.

Evidence grades used here:
- **[A]** peer-reviewed, an official rulebook, or our own computation from official numbers.
- **[B]** a transparent practitioner study with its data or code described.
- **[C]** a vendor or marketing claim, or unverified.

---

## 0. TL;DR (the ten things that matter)

1. **Your edge on Dabble and pick'em sites comes from line comparison, not from out-predicting the market.** Dabble pays a fixed multiplier, so each pick is only worth as much as the fair probability of its line, de-vigged from sharp books at the *same line*. The model is there to break ties and filter out bad picks. It does not need to be the main source of probability. [A]
2. **On Dabble's current payout table, 13-pick Hedge is the best entry, not 16.**
   - 13–16-pick Hedge has the lowest break-even per leg: about 52.8–53.4%.
   - 16-pick EV depends mostly on the 10,000× tier, which hits about 1 time in 6,000 at a 58% leg rate.
   - Dabble caps any lineup at **$50,000**, so the 16-pick top tier stops paying full value at any stake above $5.
   - At a $10 stake, a 13-pick Hedge beats a 16-pick Hedge on both EV and bankroll growth whenever legs are 57% or below. Math is in §3. [A]
3. **Dabble cancels "demonstrably highly correlated" picks** (rule 1.16) and reduces multipliers for related same-game picks. Correlation is not a free edge on Dabble. Treat it as a *risk to control*. [A]
4. **NBA player correlations are tiny** (|r| < 0.10 across 505k pairs), and the pre-game spread can't tell you in advance which game will have high correlation. NFL QB↔receiver correlation is the only large one, and that is exactly what Dabble penalizes. [B]
5. **For props, there is no single sharp reference book.**
   - A study of 8,327 same-line NFL prop pairs found Pinnacle's log loss no better than soft books'.
   - A leave-one-out consensus with power de-vig plus a sharp-book weighting (FanDuel, Pinnacle, Circa, BookMaker; Novig/Propbuilder for the NBA) is the defensible reference. [B]
6. **Use power or Shin de-vig, never proportional, on lopsided or one-sided markets** such as anytime TD. In one study, proportional de-vig turned a −4% EV bet into an apparent +7%. [B]
7. **Pick'em legs priced in the mid-50s won several points less often than the market implied** (6,327 graded legs). Shrink fair probabilities toward 50% before comparing them to a break-even. [B]
8. **Real, timestampable information edges in these leagues come from news timing**:
   - NBA injury reports: the day-before 5 p.m. report, the game-day 11 a.m.–1 p.m. local window, and updates every 15 minutes.
   - NHL goalie confirmations, usually 60–90 minutes before puck drop.
   - NFL inactives, 90 minutes before kickoff.

   Books do reprice teammates. The window you can exploit is the minutes before Dabble or Kalshi update, so you have to *measure* it. [A/B]
9. **Kalshi player props exist for NBA, NFL and NHL but are thin.**
   - Snapshot taken Oct 20, 2026 around 9 p.m. PT: the median rung in each NBA prop series had **0 volume**, and the median quoted spread was **6–11¢**. NHL points and assists ladders had a median spread of about 88¢, meaning effectively no market.
   - Post bids as a maker on the few liquid rungs; don't take wide spreads. [A, our own pull from the API]
10. **Most "90% accuracy" GitHub prop models measure the wrong thing.** The honest one found reports **+0.17% ROI and −11.5 bp CLV**. Expect your model, on its own, to be roughly break-even against the close. [B]

---

## 1. Where real edge most likely exists (ranked by how likely it is to be real)

| # | Edge | Why it can exist | Evidence | Leagues |
|---|------|------------------|----------|---------|
| 1 | **Dabble/pick'em fixed-payout line vs sharp consensus** | Dabble posts one line per player and pays a fixed multiplier no matter the juice. When sharp books price one side at 56–58% fair, that pick is worth more than the roughly 53% break-even of a 13–16-pick Hedge. | Dabble's official payout table [A]; oddsreference / theoddsgap / sharp.app pick'em EV write-ups [B] | NBA (deepest menu), NFL, NHL |
| 2 | **Stale DFS lines after news** | Sportsbooks reprice teammates on late scratches (in one NFL study, teammate lines rose 39% of the time vs a 14% baseline). Pick'em apps reprice by hand and may lag. | moneydawg late-scratch study [B]; NBA and NHL news timing rules [A] | NBA > NHL > NFL |
| 3 | **Derivative / ladder lag on Kalshi** | Kalshi player-prop ladders (e.g. points 15+/20+/25+) and combos are priced by thin maker liquidity. They can drift from the sportsbook ladder, especially right after news. | Drive "Section 2" derivative-lag design; our liquidity pull [A]; Le (2026), short-horizon calibration is fine but long-horizon markets show longshot bias [A] | NBA, NFL |
| 4 | **Bovada soft/stale props** | Bovada is an offshore retail book. In the NFL study, Bovada was rarely the low-line outlier (1% of scratch games), so it isn't systematically slow. Its edges come and go and carry counterparty risk. | moneydawg [B]; DR_11 (Drive) | All |
| 5 | **Model edge on low-attention markets** (NHL SOG/saves, NBA rebounds/assists, NFL kicker/INT props) | Lower limits mean less sharp money corrects these prices. This is the only place a stand-alone model plausibly adds value beyond the market. | Plausible but **unproven**. Feng's INT-prop claim is unaudited. | NHL, NFL, NBA |
| 6 | Main lines (spreads, totals) from a model | Very efficient. Feng's own record when he disagreed with the market by >1 point was 51.8% ATS, below the 52.4% break-even. | Drive docs [A from the data shown] | Don't prioritize |

**Edges that did *not* hold up in transparent tests** (from the NFL 2026 wk1–5 moneydawg study, 17k prop pairs):
- blindly betting overs or unders;
- star-player over-shading;
- soft books beating Pinnacle by ≥3% (−7.3% ROI);
- early-line outliers (convergence only paid back the vig);
- "no stale book" after scratches.

Apply the same tests to our own data before building alerts on any of these.

---

## 2. What to build next (ranked by expected impact for Dabble/Kalshi/Bovada in NFL/NBA/NHL)

1. **Odds snapshot ledger.** This is the foundation and blocks everything else.
   - Store each book × market × player × line × price with `first_seen`/`last_seen`, and add Dabble's own line and multiplier to every snapshot.
   - Capture times:
     - NBA: every 15 minutes from roughly 10 a.m. PT, then every 5 minutes in the 90 minutes before tip.
     - NHL: the same around morning skate and from T-90 minutes.
     - NFL: Tue–Sun, then every 5 minutes from T-120 minutes.
   - Without your own history, you cannot test edges #1–#3. (Drive DR_12 has the schema.)
2. **Fair-probability engine per (player, market, line).**
   - Power/Shin de-vig at each book.
   - A weighted leave-one-out consensus (weights learned per market type from log loss on our own captured closes).
   - Interpolate to Dabble's line when books post a different number, using a per-market count distribution (Poisson / negative binomial for counts, normal/skew for yards).
   - Calibration shrink toward 0.5, fit on graded legs.
3. **Dabble entry optimizer.**
   - Input: the candidate legs' fair probabilities.
   - Enforce rules 1.16/1.2/min-2-teams, the $50k cap and same-game exposure limits.
   - Choose the entry size (default 13-pick Hedge) and legs to maximize expected log growth.
   - Simulate jointly with a mild correlation matrix (same-game NBA ≈ ±0.03–0.10; NFL QB-WR large → exclude).
   - Output the payout distribution, P(any return), and a Kelly fraction.
4. **News-latency monitor.** Watch:
   - the NBA official injury report PDF (refreshed every 15 minutes);
   - NHL goalie confirmations;
   - NFL inactives.

   Log the time from the news to the first book move and to the Dabble/Kalshi move. If Dabble lags by several minutes, that becomes edge #2. Treat every source as untrusted and timestamp it.
5. **Grading and CLV dashboard.**
   - Per leg: fair probability at entry vs at close, plus the result.
   - Per entry: realized vs expected payout distribution.
   - The Drive "Blinded by the Win" checks: a side-concentration monitor, a CLV-vs-ROI divergence alert, and a stress test that removes the top 5 winners.
6. **Kalshi prop ladder scanner (maker-only).**
   - Compare each rung's mid to the sportsbook-implied ladder.
   - Post resting limit orders only on rungs with real volume.
   - Include the fee 0.07·P·(1−P) for takers. The current combo liquidity incentive rebates up to 25% of combo fees to makers, Sep 16 2026–Jan 1 2027.
7. **Stand-alone stat models (low priority, after 1–6).** Start with NHL SOG/saves and NBA rebounds/assists/minutes. Judge them only by whether *blending* them with the market beats the market alone on log loss over ≥1,000 graded legs out of sample.

---

## 3. Dabble: 16-pick Hedge vs smaller entries (the math)

**Source:** Dabble official US payout table (help article 12124973, updated Sep 3, 2026) and rules (12051143). [A]
- Hedge 16 pays: all correct 10,000×; 1 miss 250×; 2 misses 20×; 3 misses 8×; 4 misses 3×; 5 misses 1×; 6 misses 0.5×.
- Hedge 13 pays: 500 / 100 / 25 / 3 / 0.5.
- 13–16-pick entries are Hedge only.
- Rule 1.18: the maximum payout is **$50,000 per lineup or identical lineups**.

**Break-even per leg** (independent legs, all with equal probability p):

| Entry | All-In BE | Hedge BE |
|---|---|---|
| 3 | 55.0% | 57.4% |
| 6 | 54.1% | 54.9% |
| 8 | 53.5% | 55.7% |
| 10 | 53.7% | 56.1% |
| 12 | 54.4% | 56.1% |
| **13** | — | **52.8%** |
| 14 | — | 53.4% |
| 15 | — | 53.1% |
| **16** | — | **52.9%** |

**EV per $1 staked:**

| Leg p | 16H uncapped (≤$5 stake) | 16H at $10 (capped) | 16H at $20 (capped) | **13H (any stake ≤$100)** |
|---|---|---|---|---|
| 53% | +1.9% | −17.5% | −27.2% | **+4.3%** |
| 55% | +58% | +23% | +5.7% | **+48%** |
| 57% | +147% | +85% | +54% | **+106%** |
| 58% | +208% | +126% | +85% | **+143%** |

**Log-growth per entry at full Kelly (×1e-4, uncapped):**
- At p=57%: 13H 76 vs 16H 9.
- At p=60%: 13H 338 vs 16H 142.

At a 58% leg rate, 53% of the 16-pick's EV comes from a tier that hits 0.016% of the time, and you get at least 1× back only 27% of the time.

**Conclusions:**
- **Default to 13-pick Hedge.** It has the lowest break-even, the best growth, and the $50k cap never binds below a $100 stake.
- Keep 16-pick only as a **≤$5 lottery ticket**, so the cap doesn't bite, and size it as a small fraction of the Dabble bankroll. Dabble says identical lineups share the same cap, so don't duplicate them.
- Everything above assumes your 13–16 legs *each* really have p ≥ 55%. Real fair probabilities after the calibration haircut will mostly be 53–57%. **If you can't find 13 legs at ≥55% fair, play fewer legs** (6-pick Hedge or All-In 7/8) rather than padding with 52% legs, because each weak leg lowers the whole entry.
- Kelly sizes are small: a 16H at p=57% is about 0.6% of the bankroll at full Kelly. Use ¼–½ Kelly.
- Re-check `dabble_math.py` whenever Dabble changes its table. The old Ballislife table in PAPERS_REVIEW §5 (6=35×, 7=60×, 8=100×) is **out of date**. The current All-In table is 2=3×, 3=6×, 4=10×, 5=20×, 6=40×, 7=80×, 8=150×, 9=275×, 10=500×, 11=1000×, 12=1500×.

**Correlation in Dabble entries:**
- Two positively correlated legs that are both +EV raise the variance of a top-heavy Hedge payout and slightly raise P(all hit). That helps the 16-pick jackpot and hurts the lower Hedge tiers.
- Dabble cancels obvious correlation (rule 1.16) and reprices related same-game legs. The practical rules are:
  1. at most 2–3 legs per game;
  2. no QB+own WR overs;
  3. NBA is safe to mix because correlation is about 0.
  4. Spreading legs across games lowers variance and is what the Hedge tiers reward.
- Using the same player up to 4 times (NBA, rule 1.2) creates strong correlation. Avoid it.

---

## 4. Data to start collecting now (free or cheap)

| Data | Why | Source |
|---|---|---|
| Dabble lines and multipliers, every snapshot | The only way to test edges #1/#2 | Manual export or screen capture into our ledger. Use only what Dabble's ToS allows; don't automate login scraping without Blaine's ok. |
| Multi-book prop odds snapshots (FanDuel, DK, MGM, Caesars, Pinnacle, Circa, BookMaker, Bovada, Novig) | Consensus fair probabilities, CLV, latency | Current odds feed. Note: The Odds API is weak for props (DR_10). SportsGameOdds/SportsDataIO are stronger. Rotate the exposed Odds API key first. |
| NBA official injury report PDFs, timestamped | News latency | https://official.nba.com/nba-injury-report-2025-26-season/ |
| NHL starting goalies, with first-seen time | Saves/SOG/totals | Team beat reporters and lineup sites. Log the source and time. |
| NFL inactives and final injury reports | Teammate reprice | NFL.com/team PR. nflverse injuries are dead for 2025+. |
| Kalshi prop ladders (order book, trades) | Maker strategy, ladder lag | Public API, no auth needed for reads |
| Box scores / play-by-play | Grading and models | nba_api, NHL API, MoneyPuck, nflreadpy (CC-BY-4.0) |
| Historical prop closes (for a backtest seed) | Starting calibration | ParlayAPI free samples https://parlay-api.com/datasets (CC BY 4.0); Kaggle graded NFL props https://www.kaggle.com/datasets/andyt338/graded-player-props-mlb-nfl-23-sportsbooks; paid: DunkAPI (NBA, since May 2023) https://dunkapi.com/data/player-props, PuckAPI (NHL) https://puckapi.com/data/player-props. Vendor data quality is **unverified [C]**. |

**Sample sizes needed** (from the Drive Section B doc, consistent with the moneydawg SEs):
- about 500 graded legs to catch bugs;
- 1,000–2,500 to calibrate;
- about 2,500 to confirm a 4% ROI edge.

At about 50 Dabble legs a day in the NBA season, that is 1–2 months of capture before you should trust any new alert.

---

## 5. Hype to ignore

- **"88–92% accuracy" prop models on GitHub** (edge-nba, edge-nhl). The accuracy is measured on held-out labels, not against a betting line. That number is meaningless for betting.
- **"60–70%+" ensemble win rates** (Drive doc 04). These come from selection bias across seeds and tests.
- **"20,000 simulations per game"** marketing. More simulations don't add information to the inputs.
- **Tout records and Discord/X handles** (Drive tout bankroll sheets and the Bettors list). Small samples, affiliate promos, no CLV. The tout sheets show −14% / +5% / +5% ROI in single months.
- **"Bet unders when windy" / "fade the public" / Sharp%-Public% splits** with no test against the close. Moneydawg and the Drive wind doc both say to test the residual against the closing line.
- **Long favorite parlays and big Kalshi combos as "safe."** Kalshi parlays with more than 5 legs are overpriced by about 3% per extra leg (PAPERS_REVIEW §6). Stacking favorites compounds the vig.
- **Polymarket VWAP-arb threads.** The Drive doc itself marks them "not sure if legitimate".
- **CLV measured against a reference that barely moves.** For example, Pinnacle props posted only 2–6 hours before kickoff mostly just repeat your own signal (moneydawg). Measure CLV against the *consensus* close.

---

## 6. Claims in Blaine's docs that the evidence contradicts

| Claim (where) | Evidence | Verdict |
|---|---|---|
| A model can reach 90–95% accuracy / "95% north star" (Codex chats, ChatGPT script) | Pick'em break-evens are about 53–57% per leg (§3), so a model only needs to clear those, and no transparent source in this review shows sustained per-leg rates anywhere near 90%. Even the ChatGPT script says "don't imply 95% without proof". | **Contradicted.** Track calibration and CLV instead. |
| Feng's NFL ratings beat spreads | His own 2022–25 record when he differed from the market by >1 point: 396-369-21 = 51.8%, below the 52.38% break-even. | **Contradicted** for spreads. The INT-prop claim is **unaudited**. |
| Ensemble XGBoost with top-3 consensus gives 60–70%+ (doc 04) | No out-of-sample proof. The design invites selection bias. | **Unsupported / likely overstated.** |
| Home-field advantage ≈ 3 points | 2020–25 data shows ≈1.75 points (doc 02 itself). | **Contradicted.** Use the dynamic HFA function. |
| Blind home or favorite ATS wins | 49.0% / 48.2% cover rates | **Contradicted.** |
| Windy games → unders | Weather is partly priced in already. Only the residual vs the close matters. | **Unsupported as a rule.** |
| "April K-unders" edge (Section A, MLB) | +10.9% ROI on 184 bets, but only 39% beat the close, 86% were unders, and the top 5 winners were 105% of profit. | **Seasonal regime, not a proven edge.** The *lessons* carry over (§2 item 5). |
| Pinnacle is the single sharp reference for everything | For props, Pinnacle is no sharper than other books (8,327 same-line pairs; OddsJam quant study shows tiny differences). FanDuel/Circa/BookMaker are comparable. | **Contradicted for props.** |
| Dabble 6/7/8-pick payouts 35×/60×/100× (PAPERS_REVIEW §5, via Ballislife) | The official table now reads 40×/80×/150×. | **Out of date. Fix it.** |
| 16-pick Hedge is the best Dabble play | 13-pick Hedge has better growth and better EV at stakes above $5 because of the $50k cap. | **Contradicted** except as a ≤$5 lottery ticket. |
| Tout records prove skill (tout bankroll sheets) | Small, cherry-pickable monthly samples with affiliate incentives. | **Unsupported.** |
| Stacking correlated legs is free EV on pick'em | Dabble rule 1.16 cancels it and the app reprices related legs. NBA correlations are about 0. | **Mostly contradicted** for Dabble. |

---

## 7. League notes (in season)

**NBA**
- Deepest Dabble and Kalshi menu. The biggest prop markets on Kalshi are points, threes, assists and rebounds.
- Injury report rules (2025–26):
  - Report by 5 p.m. local the day before a game. On the second night of a back-to-back, report by 1 p.m. on game day.
  - Since Dec 2025, there is also a required game-day report between 11 a.m. and 1 p.m. local, and the league updates the public report every 15 minutes.
  - Sources: https://official.nba.com/nba-injury-report-2025-26-season/ and https://www.sportsbusinessjournal.com/Articles/2025/12/21/nba-changes-policy-on-teams-reporting-injuries/
- The NBA says it is pushing for limits on prop bets, including caps on unders and on which players can have props. Watch for rule changes.
- Minutes are the key input. Teammate correlation is about 0, with two exceptions:
  - starter vs own backup: −0.03 in close games;
  - same-team big men's rebounds: about −0.01.

  Source: https://kindoflost.com/2026/09/nba-dfs-correlation-measured/ [B]

**NHL**
- Goalie confirmation drives saves props, totals, and opposing SOG. The morning skate is the first clue, and public confirmation usually comes 60–90 minutes before puck drop. https://www.trueedgewire.com/article/nhl-goalies-and-betting-lines [C]
- Goalie-saves props usually void if the listed goalie doesn't start.
- Kalshi NHL player ladders (points, assists, goals) are very thin right now.

**NFL**
- Inactives come out 90 minutes before kickoff, and books reprice teammates.
- Use power de-vig on anytime TD.
- The rushing-yards under lean (−5.6 pp) is not significant after correcting for multiple tests.
- Kalshi has NFL receiving, rushing and passing yards and receptions ladders. Median spreads are 4–10¢, the tightest of the three leagues.
- NFL HFA ≈ 1.75 points, dynamic (Drive doc 02).
- Feng's bad-ball INT model is a reasonable *feature*, not a proven edge.

---

## 8. Kalshi liquidity snapshot (our pull, Oct 20 2026 ~9 p.m. PT, public API)

| Series | Open rungs | Total volume (contracts) | Median rung volume | Median quoted spread |
|---|---|---|---|---|
| KXNBAPTS | 398 | 891k | 0 | 8¢ |
| KXNBA3PT | 499 | 276k | 0 | 8¢ |
| KXNBAAST | 373 | 261k | 0 | 8¢ |
| KXNBAREB | 465 | 211k | 0 | 11¢ |
| KXNBAPRA | 177 | 36k | 0 | 38.5¢ |
| KXNFLRECYDS | 456 | 67k | 0 | 7¢ |
| KXNFLREC | 80 | 52k | 20 | 4¢ |
| KXNFLRSHYDS | 276 | 43k | 0 | 10¢ |
| KXNFLPASSYDS | 137 | 14k | 0 | 6¢ |
| KXNHLGOAL | 187 | 288k | 180 | 14.5¢ (22 rungs quoted) |
| KXNHLPTS / KXNHLAST | 164 / 132 | 116k / 52k | ~100 / 5 | ~88¢ |

**How to read it:**
- Volume sits on a few main rungs, and most rungs never trade.
- Taking an 8¢ spread on a ~50¢ contract costs about 8% before fees, more than any prop edge we can expect.
- So Kalshi props should be maker-only, and only on rungs with real volume.
- The "PROT" (protected) series exist but have almost no volume.

---

## 9. Key sources (all opened Oct 20 2026)

**Dabble**
- Payouts: https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks
- Rules: https://help.dabblefantasy.com/en/articles/12051143-general-game-rules
- 20,000× FAQ: https://help.dabblefantasy.com/en/articles/17182592-20-000x-payouts-faq
- States: https://help.dabblefantasy.com/en/articles/12051122-using-dabble-in-different-states

**Prop market studies**
- moneydawg NFL prop studies: https://moneydawg.io/research/backtests~nfl_props_bias~FINDINGS.md
- Book sharpness by market:
  - https://pikkit.com/blog/which-sportsbooks-are-sharp
  - https://pikkit.com/blog/which-sportsbooks-are-sharp-best-apps-sports-betting-2024
  - https://pikkit.com/blog/promoguys-which-sportsbooks-are-the-sharpest
- OddsJam quant challenge write-up: https://shaanchanchani.github.io/articles/sportsbook-props

**Pick'em EV**
- https://oddsreference.com/dfs/pickem/pickem-expected-value
- https://oddsreference.com/dfs/pickem/prizepicks-strategy
- https://theoddsgap.com/dfs
- https://sharp.app/academy/dfs-pickem-strategy-underdog-fantasy-similar
- https://sharp.app/sportsbooks/dabble-fantasy

**Kalshi**
- Combo liquidity incentive: https://help.kalshi.com/en/articles/17184676-sports-prop-combo-market-component-legs-liquidity-incentive-program
- CFTC filing: https://www.cftc.gov/filings/orgrules/rules09022622944.pdf
- Prop launch: https://www.ingame.com/kalshi-lists-player-prop-bets/
- Spread example: https://www.oddsshopper.com/articles/prediction-markets/kalshi-player-props
- Calibration paper: https://arxiv.org/abs/2602.19520

**Correlation**
- https://kindoflost.com/2026/09/nba-dfs-correlation-measured/
- Teammate pairs dataset: https://huggingface.co/datasets/Karmane/nba-same-game-parlay-teammate-stat-pairs

**Limits**
- https://betscope.substack.com/p/how-betscope-got-us-limited-at-almost (DK/PointsBet limited in about a week; FanDuel and Caesars more tolerant) [B/C]

**Open-source models**
- https://github.com/mattleonard16/nflalgorithm (honest: +0.17% ROI, −11.5 bp CLV)
- https://github.com/LeSingh1/edge-nhl (accuracy hype)
- https://github.com/KamranSHussain/NBA-Propositions-Forecasting-App

**Datasets**
- https://parlay-api.com/datasets
- https://www.kaggle.com/datasets/andyt338/graded-player-props-mlb-nfl-23-sportsbooks
- https://dunkapi.com/data/player-props
- https://puckapi.com/data/player-props

Not usable: the AP NBA-injury article blocks automated fetches (403), so SBJ is cited instead. A GitHub mirror of the ParlayAPI datasets returned 404 and is omitted.

---

## Appendix A — Google Drive doc verdicts (betting-related)

| Doc | Summary | Verdict |
|---|---|---|
| Ed Feng NFL | Opponent-adjusted ratings, QB success/explosiveness, bad-ball INT model, market priors weeks 1–3 | Method is sound. Spread profitability is **contradicted** by his own record. INT props are **unaudited**. |
| 02 NFL Home Field | HFA ≈ 1.75 points with a dynamic rest/division/postseason function. Blind home/fav ATS loses. Context adds nothing beyond the spread (RMSE 12.47 vs 12.48). Key numbers: 3 = 14.6%, 7 = 7.7%. | **Supported.** Use it. |
| 03 NFL Wind/Kicking | Wind matters most and is partly priced in. Test against the closing total. Use hierarchical kicker shrinkage. | **Supported** as a method. No proven edge. |
| 04 Sports Quant Ensemble audit | The 50-seed XGBoost "60–70%" claim | Audit conclusion **supported**. The claim itself is **unsupported**. |
| 05 NFL QB Injury | Three-model framework. nflverse injuries feed dead for 2025+. Inactives at T-90 minutes. | **Supported.** A good design. |
| 06 NFL ESPN feed | Undocumented API, odds vanish at kickoff, personal use only | **Supported.** Secondary feed only. |
| 07 NFL historical odds | Buy moneylines first, 2021–22 pilot | Reasonable. For props, prefer building our own capture. |
| 01 NFL data audit | nflverse CC-BY-4.0. Participation data post-season only. Line fields lack timestamps. | **Supported.** |
| 37 Combos / 41 Sports PM module | Kalshi MVE objects, cross-event-only combos, $100-bankroll caps ($25 open / $5 single / $2 combo) | Sensible risk caps. Combos are overpriced per leg, so keep them small. |
| 04_Le Calibration (arXiv 2602.19520) | 292M trades. Sports markets well calibrated at short horizons, longshot bias at long horizons. Sports ≈ 43% of Kalshi volume. | **Supported [A].** |
| Section A "Blinded by the Win" | April K-unders: +10.9% ROI but weak CLV and concentrated profit | Its self-critique is **supported**. The edge is **regime/noise**. |
| Section B | Proof ladder, frozen cohorts, sample sizes, reject "20k sims" | **Supported.** |
| Section 1 | Markets good but imperfect. Line moves show negative autocorrelation (store the path). Favorite bias in baseball and hockey. Three no-vig baselines. | **Supported.** |
| Section 2 | Derivative-lag engine (reference hierarchy, market graph, time-aware residual) | A plausible edge. **Untested.** Build it on the ledger. |
| Sections 3–7 / App Text pt 2 | Codex process, UI, MLB vendors and features | Skimmed (MLB deferred). No edge claims to judge. |
| ChatGPT script | "95% north star valid but don't imply 95% without proof" | Second half **supported**. Drop the 95% target. |
| DR_10 vendors / CLV | SportsDataIO strongest, SportsGameOdds best mid-tier, The Odds API weak for props. Pinnacle public API closed since Jul 23, 2025. Clustered-CI pCLV. | **Plausible [C]** (vendor comparison not re-verified). The CLV method is **supported**. |
| DR_11 California | No regulated books in CA. AG opinion (Jul 2025) says DFS/pick'em is illegal under CA law, yet operators still list CA. Kalshi is legally fluid. Bovada is offshore with the highest counterparty risk. | **Supported** as a risk summary. Dabble's own state page lists CA with full All-In and Hedge, so the legal risk is real but the product is available. |
| DR_12 / DR_14 / DR_15 | Snapshot ledger. Avoid regression bait. The best "weird" edges are timestampable and mechanistic. | **Supported.** |
| Chatgpt recs (Wylie PMKB bot) | Execution and accounting hygiene for a different bot | Useful engineering advice, not an edge. |
| Untitled (NBA YouTube tout transcript) | Opinions, no data | **Unsupported.** |
| Tout bankroll sheets (Oct 24 −14%, Dec 24 +5%, Jan 25 +5%) | Affiliate tout tracking | **Unsupported** as skill. |
| Bettors sheet | List of X prop touts | No evidence. Don't use as signal. |
| Twitter Write Ups | Polymarket VWAP arb threads | **Unverified**, self-flagged. |
| nba sheet | Feb 2025 odds plus Sharp%/Public% | Splits aren't validated against the close. Use only after testing. |

---

## Round 2 — Firecrawl research (Oct 20, 2026, ~10 p.m. PT)

**Method.**
- Firecrawl (Blaine's account) was used for searches and JS-heavy or blocked pages: Kalshi microstructure papers, Dabble help pages, ESPN, Medium, Unabated, and the moneydawg index.
- WebSearch, WebFetch and curl were used for everything else.
- The Kalshi public API was queried directly for fee types and spreads.
- Raw outputs are in `research/.firecrawl/`, which is git-ignored through its own `.gitignore`.
- Confidence labels: **High / Moderate / Low / Unknown**.
- Grades: [A] primary source, rulebook, or our own API pull; [B] transparent practitioner study with sample sizes; [C] vendor, marketing, or anecdote.

### R2.1 New conclusions

1. **Kalshi NFL props are *not* soft near kickoff. This corrects round 1.** — High for NFL; Unknown for NBA/NHL.
   - Evidence: moneydawg pulled 22,947 settled markets from 65 games, 2026 wks 1–5, with 1-minute bid/ask for the 3 hours before kickoff.
     - Kalshi's mid had the same log loss as Pinnacle (0.6456 vs 0.6456).
     - The bid-ask spread was typically 1¢.
     - Betting the disagreements after the taker fee gave −0.6% ± 8.3% ROI on 518 bets.
     - Ladders were internally consistent to the cent.
     - Arbs against sportsbooks came to about 4 per week worth ~$9 each, and the biggest ones were feed errors. [B]
   - Our own pull at 10 p.m. PT on Oct 20 explains why round 1's "6–11¢ spreads" was misleading:
     - Markets were 2–4 days from close.
     - The median over all 20–80¢ rungs was 8–12¢, but the 30 highest-volume rungs had median spreads of 2–4.5¢ (NBA PTS 3¢, REB 4.5¢, AST 4¢, 3PT 3.5¢, NFL REC YDS 2¢).
     - NHL goals, points and assists ladders really are empty: 55–93¢ spreads. [A]
   - Source: https://moneydawg.io/research/backtests~kalshi_nfl~FINDINGS.md
2. **Kalshi player-prop ladders have no maker fee, but game lines do.** — High (API pull Oct 20 2026).
   - `fee_type` for KXNBAPTS/REB/AST/3PT, KXNFLRECYDS/REC/RSHYDS/PASSYDS and KXNHLGOAL/PTS/SAVES is `quadratic` with multiplier 1. That is taker fee 0.07·C·P·(1−P) and maker fee 0.
   - KXNFLANYTD, KXNBAGAME, KXNFLGAME, KXNHLGAME, KXNBASPREAD and KXNBATOTAL are `quadratic_with_maker_fees`, where the maker fee is 0.0175·C·P·(1−P).
   - Fee schedule: https://kalshi.com/docs/kalshi-fee-schedule.pdf (July 7 2026) and https://kalshi.com/fee-schedule. [A]
   - The combo-leg incentive pays makers on prop legs 25% of combo fees as monthly trade credits, scored by share of maker volume. Live-event volume counts only after the start. https://help.kalshi.com/en/articles/17184676-sports-prop-combo-market-component-legs-liquidity-incentive-program [A]
3. **On Kalshi, the edge is structural (making markets), not forecasting.** — Moderate-High.
   - Becker (72.1M trades, $18.26B): sports takers earned −1.11% per trade and makers +1.12% (2.23 pp gap, 43.6M sports trades). Makers' returns barely depend on which side they take, so makers profit from the flow, not from better forecasts. https://jbecker.dev/research/prediction-market-microstructure [B]
   - Bürgi, Deng & Whelan (GWU WP 2026-001, >300k contracts) find a favorite–longshot bias: contracts under 10¢ lose more than 60%, and contracts over 70¢ earn small positive returns after fees. https://www2.gwu.edu/~forcpgm/2026-001.pdf [A]
   - Akey et al. (Polymarket, $67B): the top 1% capture 76.5% of profits, and winners use limit orders. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6443103 [A]
   - Implication: Kalshi longshots ("Yes" at ≤15¢) are the worst trade on the platform.
4. **The old Dabble payout table (6=35×, 7=60×, 8=100×) is not "outdated" — it is Dabble's Peer-to-Peer contest table.** — High.
   - Dabble's P2P page lists 2=3×, 3=6×, 4=10×, 5=20×, 6=35×, 7=60×, 8=100×, 9=175×, 10=300×, 11=500×, 12=1000×.
   - P2P applies in AZ, AR, CO, IL, KS, ME, MA, NH, TN, WV and WY. In P2P, entries that aren't perfect compete for a 1× contest prize (0.1× if 3 or fewer entries).
   - California uses the house table from round 1. Round 1 was right on the numbers for CA and wrong to call the PAPERS_REVIEW table a typo. https://help.dabblefantasy.com/en/articles/12051124-peer-to-peer [A]
5. **Dabble Boosts and Shields are per-pick alternate lines with their own multipliers.** — High that they exist; Unknown whether they are +EV.
   - Help-page example: a 3-pick 6× becomes 8.7× when Boosted and 2.7× when Shielded.
   - Boosts are blocked on overlapping same-team or same-game picks.
   - Rocket Boost: All-In only, 4+ picks, with a random hidden maximum ("crash"). Don't model it as EV — it's a variance toy.
   - https://help.dabblefantasy.com/en/articles/12007118-adjusted-picks-boosts-and-shields and https://help.dabblefantasy.com/en/articles/12007114-rocket-boost [A]
   - The app must read the *displayed per-entry multiplier* rather than assume the table. Dabble says payouts change "as a result of this combination of players".
6. **NBA memo (Oct 16 2026): partner sportsbooks may no longer offer under bets on players expected to play under 12 minutes, same-player under parlays, "first-of" markets, or bigger-payout alternate unders.** — High (ESPN/TSN, primary report).
   - The NBA says its partners are about 99% of US handle.
   - Consequence: for low-minute players there will be no two-sided sportsbook market to de-vig. Any Dabble "Less" on such a player has no market reference. The app must flag it as **unpriced**, not fill in a number.
   - https://www.tsn.ca/nba/article/nba-tells-sportsbooks-to-stop-certain-bets-restrict-parlays-n1-50196498/ [A]
7. **When a teammate sits, far less volume redistributes than heuristics assume.** — Moderate for NFL; Unknown for NBA/NHL.
   - NFL, 5,610 player-weeks: only k = 0.22 (95% CI 0.18–0.27) of a vacated target share reaches the remaining established players, not 1.0.
   - An uplift built on that k made 2025 holdout projections *worse*, because trailing baselines already include games with the teammate out.
   - https://moneydawg.io/research/backtests~fantasy_eval~FINDINGS_USAGE_REDISTRIBUTION.md [B]
   - Lesson for NBA: measure redistribution on our own data before hard-coding "star out → +X% usage". The trailing average may already contain it.
8. **More complex player models improve calibration, not accuracy, and show no edge against the market.** — Moderate.
   - NFL hierarchical usage model (88,724 walk-forward rows): its mean was *worse* than a trailing 8-game mean on 6 of 10 props and tied on 4.
   - Its probabilities were well calibrated (ECE 0.024), but on 167 real devigged closes it was indistinguishable from the market (Brier 0.2533 vs 0.2511).
   - DK closing lines beat both the in-sample and out-of-sample rushing and receiving models. [B]
   - NHL SOG: modeling ice time adds nothing overall (deviance −0.0010, CI spans 0). It helps only when a player's deployment changes (TOI moved ≥2 min, 13% of games): deviance −0.013, about 1–2 pp of probability. That is smaller than a typical prop hold. https://moneydawg.io/research/backtests~nhl_eval~FINDINGS_SOG_TOI.md [B]
   - Pass TDs are under-dispersed (Pearson 0.81), so a Poisson model is wrong for them.
9. **Remove vig with the power method by default. Shin is a sensitivity check, not an upgrade.** — Moderate-High.
   - Clarke, Kovalchik & Ingram (2017): power beats multiplicative on every dataset and matches or beats Shin. https://doi.org/10.11648/j.ajss.20170506.12 [A]
   - Štrumbelj (2014, IJF): Shin beats basic normalization across 5 team sports. https://doi.org/10.1016/j.ijforecast.2014.02.008 [A]
   - Moneydawg NHL test: switching multiplicative → Shin changed bet selection only. Brier was identical to 4 decimals, and clean seasons got worse. [B]
   - For one-sided anytime-TD-type markets, proportional de-vig overstates the longshot (round 1 finding, confirmed again in the Kalshi NFL study).
10. **Injuries and goalie changes are priced. The value is in reaction speed, not knowing the news.** — Moderate.
    - NFL: snap-weighted injury burden is worth about −1.4 points of margin, but it does not predict beating the close in weeks 1–14. The weeks 15–18 effect looks like late-season motivation, not mispriced injuries. https://moneydawg.io/research/backtests~injury_impact~FINDINGS.md [B]
    - NHL: Caesars' head of hockey says a goalie is worth "at most 3 to 5%" implied probability, with true tandems worth less. https://www.espn.com/espn/betting/story/_/id/42470775/nhl-odds-betting-goaltending-factor [C, bookmaker quote]
    - NFL late scratches: books reprice teammates (39% of lines rose vs a 14% baseline), and no book was stale beyond its usual offset (round 1, 6 team-games).
    - **No public evidence was found on how fast Dabble specifically reprices after news.** Vendor claims of "10–30 minute" pick'em lags (outpick, xclsvmedia) are unsourced. → **Unknown — we have to measure this ourselves.**
11. **There is no sharp book for props.** — Moderate.
    - Unabated: Pinnacle and Bookmaker hang about $250 pre-gameday and about $500+ on gameday on NFL props. Unabated says Pinnacle outsources its prop lines to Swish Analytics. That claim is unverified [C]. https://unabated.com/post/the-biggest-mistake-youre-making-when-betting-nfl-player-props
    - This agrees with moneydawg's log-loss tie between Pinnacle and soft books on 8,327 pairs.
    - Unabated's own "line" weights books by how fast and accurately each reaches the close, per sport. https://unabated.com/post/what-is-the-unabated-line [C, method only]
    - Practical: weight books per (league, market) by their own measured log loss and speed to the close. Never hard-code Pinnacle.
12. **Mean ≠ median for skewed props, and pick'em lines are medians.** — High (math). Feeding a *mean* projection into P(over) systematically produces too many overs. Unabated makes the same point [C]. The app must compute P(X > line) from a full distribution.
13. **Markets beat Elo/ratings for NFL, NBA and NHL game outcomes.** — High.
    - Lopez, Matthews & Baumer (2010s data): betting-market probabilities are calibrated in all four leagues. A state-space model fitted on those probabilities matched them but did not beat them. https://arxiv.org/abs/1701.05976 [A]
    - The NHL is the most random of the three: the better team wins a neutral-site game with median probability 57%, vs 64% in the NFL and 67% in the NBA.
    - Don't spend build time on team ratings for edge.
14. **Betting earlier is not automatically better.** — Low (NCAAB only, post-hoc).
    - Alerts more than an hour before tip averaged −0.56% CLV, and alerts within the last hour +0.36%. https://moneydawg.io/research/backtests~bet_timing~FINDINGS.md [B]
    - For Dabble, timing matters only relative to news and Dabble's repricing lag. Measure it.
15. **Hype seen in round 2.**
    - "Volatility (CV) not priced into NBA props" (Medium, 807,720 lines) — descriptive only. No test against outcomes or closes. [C]
    - "92.3% / 88% accuracy" models (LeSingh1 edge-nhl / edge-nba) — accuracy against labels, not against lines.
    - Copula articles with made-up SGP examples (bettorsearch) — fine for teaching, not evidence.
    - "OddsShopper: 1 point of line ≈ 4–5 pp" — a reasonable rule of thumb that the app should compute from a distribution instead [C].

### R2.2 What round 2 contradicts or refines from round 1

| Round-1 statement | Round-2 verdict |
|---|---|
| "Kalshi props are thin: median spread 6–11¢; maker-only" | **Refined.** That was measured 2–4 days before games and over all rungs. Near the line and close to game time, NFL props run about 1¢ spreads and are as accurate as Pinnacle. Kalshi is *not* a soft venue to pick off. The maker-only advice still holds, mainly because prop ladders carry no maker fee and takers lose structurally. |
| "PAPERS_REVIEW Dabble table is outdated" | **Corrected.** It is the P2P-state table. Show the correct table by state. CA = house table. |
| "Derivative/ladder lag on Kalshi is edge #3" | **Downgraded to Low.** NFL ladders were consistent to the cent, and top-down child-market models matched the books without beating them (pass TDs, anytime TD, alt spreads/totals; 65 games). |
| "Stale DFS lines after news is edge #2" | **Unchanged but still Unknown.** Still the most plausible source of edge, still unmeasured for Dabble. |
| "Model edge in low-attention markets (NHL SOG etc.)" | **Weakened.** TOI adds about 1–2 pp only on deployment changes, below the hold. Distribution models improve calibration, not edge. |
| "Power/Shin de-vig" | **Refined.** Power by default, Shin as a sensitivity check, multiplicative never on lopsided pairs. |
| "Use ¼–½ Kelly; 13-pick Hedge default" | **Unchanged.** Boosts/Shields and combination-adjusted multipliers mean the optimizer must use the *displayed* multiplier. |


## Round 2b — Our own data tests

Source for every measured number: [OWN_FINDINGS.md](analysis/OWN_FINDINGS.md) (§1–8); [methods/CIs](analysis/OWN_DETAILS.md). Earlier inputs only; fitted coefficients use earlier training partitions. No odds or actual prop lines: **out-predicting sportsbooks remains unknown**. These findings supersede conflicting earlier advice, not the original historical text.

| Test | Key result | Conclusion / confidence | Change versus rounds 1–2 |
|---|---|---|---|
| NHL B2B (§1) | Skater residual −0.0626 B2B vs −0.0221 rested; team −1.0694 vs −0.2152; goalie change 805/868 = 92.7419% | Small skater association, larger team association; record starter identity. Moderate descriptive / low causal. | Rest is now measured locally; do not turn residuals into fixed fatigue penalties or claim confirmation alpha. |
| NHL distribution (§2) | Later-season n=38,876; alpha=0.071506; ≥2 SOG Brier NB 0.2121 vs Poisson 0.2126 vs L10 0.2290; log loss 0.6135/0.6146/0.7630 | Mild NB gain; raw L10 is much worse. Moderate. | Concrete probability-core candidate replaces generic distribution advice; no market-edge proof. |
| NHL opponent shots (§3) | beta=0.8621; test n=38,649; MAE 1.0328→1.0298 | Small held-out improvement, require replication. Moderate. | Add shrunk opponent shots allowed as candidate; no justification for large matchup boosts. |
| NBA recency (§4) | n=21,186; points MAE EWMA 4.7052 vs L5 4.9260; assists rate 1.3755 vs EWMA 1.3770 | EWMA points/rebounds/PRA; minutes×rate assists candidate. Moderate. | Replaces generic last-five emphasis; winner choice needs fresh validation. |
| NBA L10 incremental (§4) | Points test n=10,165; log loss 0.6847→0.6787; ≥70% history actual 62.77% | Calibrated history adds signal; raw fraction is not a price. Moderate forecast / low betting inference. | Refines blanket dismissal of hit charts: retain feature, reject literal probabilities. |
| NBA absence (§5) | Participating bench minutes +3.2113, starters +0.1634; proportional FGA MAE 3.1398 vs zero-change 3.1345 | Favor bench opportunity in a learned minutes model; reject proportional allocation. Low. | NBA redistribution no longer wholly unknown descriptively; no fixed absorption percentage or timestamped news result. |
| NBA B2B (§6) | n=3,788 B2B; minutes residual +1.2753 vs +0.4171 rested; points +0.7446 vs +0.2549 | No blanket fatigue under; availability separate from conditional output. Moderate descriptive / low causal. | Reject automatic NBA B2B penalty; not evidence of a causal boost. |
| NFL usage (§7) | WR L3 targets→yards MAE 22.1427 vs L3 yards 22.8233; STD yards 21.7121 vs STD targets 21.7561 | Usage wins recent-window comparison; production still matters for WR/TE. Moderate. | Refines universal usage-over-production claims; target-share×team attempts for targets, position-specific yards mix. |
| NFL DvP (§8) | Delta MAE WR +0.0099, TE −0.0304, RB −0.0176; all 95% CIs include zero | Default tested receiving-yard DvP coefficients to zero. Moderate. | DvP sheets become rejected standalone adjustment, not a build priority. |

**Build consequence:** develop independent sport projections now, alongside the market baseline; promote only on frozen walk-forward Brier/log loss and prospective CLV. Improved box-score forecasts do not establish profitable Dabble/Kalshi/Bovada picks. See [IMPLEMENTATION_SPEC.md](IMPLEMENTATION_SPEC.md).
