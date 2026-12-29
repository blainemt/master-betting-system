# Deep multi-genre podcast crawl — 2026-12-25/26

Requested by Blaine (t2983u "you should be pulling information from hundreds of podcast episodes" and t2987u "we need to parse way more type of podcasts use firecrawl to deeply crawl the web for it").
Run window: Dec 25 2026, about 11:45 PM PT to Dec 26 2026, about 12:25 AM PT. Research only. No live DBs, :8787, daemons, orders or pushes were touched. **No audio or video was downloaded**: text transcripts only.

## Result
- **343 full episode transcripts** from **107 shows**, **3,061,748 words**.
- On disk: `corpus/episodes.jsonl.gz` is **5.38 MB**; `corpus/catalog.json` (metadata only) is 0.18 MB. The whole `podcast_alpha` folder is about 6.0 MB, not counting the local `.venv` (44 MB, not committed).
- None of the 37 video IDs cited in the earlier `2026-12-25_pricing_math_podcasts.md` pass are in this corpus (they are listed in `channels_manifest.json` → `exclude_ids`).
- Deduplicated by episode id and normalized title. 28 off-topic search hits were removed (gaming VODs, self-help compilations, residency-advice episodes, unrelated Odd Lots macro episodes, off-topic Data Skeptic episodes).

| Category | Episodes | Words | Shows |
|---|---:|---:|---:|
| 1. Sharp betting, sportsbook pricing & prediction markets | 86 | 602,311 | 19 |
| 2. Sports analytics & film study | 78 | 752,924 | 14 |
| 3. Quant trading, market making & volatility | 57 | 617,520 | 18 |
| 4. Poker, game theory & decision science | 36 | 343,137 | 11 |
| 5. Sports science, injury & workload | 35 | 287,492 | 21 |
| 6. Coaching, tactics, standings/incentives & front office | 51 | 458,364 | 26 |

Transcript sources: youtube-transcript-api auto captions 178, yt-dlp subtitle fallback 121 (used when youtube-transcript-api hit temporary IP blocks), youtube-transcript-api manual captions 7, Podscripts plain HTTP 37.

## How discovery and harvesting worked
1. **Channel discovery:** `discover_channels.py` ran 52 topical YouTube searches with yt-dlp flat search (metadata only) across the 6 categories. Output: `discovery_channels.json`.
2. **Firecrawl:** `firecrawl_search` (8 genre queries) surfaced transcript repositories, including Podscripts and podcasttranscript.ai. `firecrawl_map` listed episode pages for Podscripts shows (Odd Lots, The Athletic Football Show, Mind the Game, Effectively Wild). `firecrawl_scrape` confirmed Podscripts pages carry full transcripts. The Firecrawl Alexandria YouTube provider was also checked. Bulk transcript pulls then used free local caption fetching, with plain HTTP for Podscripts, to save credits.
3. **Manifest:** `channels_manifest.json` has 69 sources: YouTube channels, YouTube searches, curated YouTube video ids, and Podscripts show archives, each with a category, a per-source cap, and optional title filters.
4. **Harvester:** `harvest_podcasts.py` reads the manifest, lists candidates, fetches transcripts, dedupes, skips excluded ids, drops transcripts under 1,200 words or over 60,000 words (marathon streams), and writes the gzipped JSONL plus the catalog. Re-runs are incremental and respect per-source caps. Options: `--drop-ids`, `--only-category`, `--dry-list`, `--target`.
   - Run: `.venv/bin/python harvest_podcasts.py --workers 2 --target 345`
5. **Theme index:** `analyze_themes.py` scores passages for five themes. Output is in `analysis/`.

| Theme | Episodes with ≥3 distinct theme terms |
|---|---:|
| Standings / motivation / incentives | 77 |
| Scheme & play-type matchups | 150 |
| Distributions, tails, blowouts, minutes | 165 |
| Correlation, parlays, RFQ, market making | 180 |
| Pricing, calibration, decision | 112 |

## Standout new niche episodes for Blaine
All URLs are in the harvested catalog.
1. [Chat With Traders — Sports Betting and Prediction Markets, Through a Trading Lens (Stefan Stadie)](https://www.youtube.com/watch?v=HvRI_lOZvJw): a trader's view of pricing, edge decay and prediction-market structure.
2. [Bet The Process — Henry Kerins (Novig)](https://www.youtube.com/watch?v=EGGMgYYHTjU): exchange/market-maker view of sports pricing and combo correlation.
3. [Odds on Open — Ex-SIG Trader: "Volatility is amazing for market makers"](https://www.youtube.com/watch?v=EuoTg-wra24): why volatility and spread width pay market makers, which maps to RFQ combo quotes.
4. [Odds on Open — Susquehanna Director: How We Train Top Traders with Poker](https://www.youtube.com/watch?v=o-bisBqlpqo): poker decision training applied to trading under uncertainty.
5. [Dunc'd On — Analytics expert reveals NBA standouts](https://www.youtube.com/watch?v=dcU2VTyfrZ8): tanking incentives. Teams that had traded away their draft rights played about 1.5 wins better after the deadline.
6. [Bet The Process — Tanner Buzick](https://www.youtube.com/watch?v=EM_bPu750AY): late-season NFL motivation ("teams that have nothing to play for") and adverse selection when market-making small games.
7. [Warren Sharp — NFL Week 15 Best Bets & Player Props](https://www.youtube.com/watch?v=S1Fqak0fgMA): receiver man-vs-zone splits (Nabers: 31% target share and 3.77 YPRR vs man, 23.4% and 1.77 vs zone).
8. [Half Court Hoops — How Defense Works In The Modern NBA](https://www.youtube.com/watch?v=gSHzPjE0z14): drop, switch and ball-screen coverages explained, useful for play-type matchup features.
9. [Circles Off — How Sharp Bettors Build NBA Season Simulators](https://www.youtube.com/watch?v=hYyKaftyv1A): season-simulation structure for standings and motivation context.
10. [Odd Lots — These Are the Sharps Actually Making Money on Prediction Markets](https://podscripts.co/podcasts/odd-lots/these-are-the-sharps-actually-making-money-on-prediction-markets): who wins on Kalshi/Polymarket and how.
11. [Odd Lots — Why Soccer Analytics Works Like Volatility Arbitrage Trading](https://podscripts.co/podcasts/odd-lots/why-soccer-analytics-works-like-volatility-arbitrage-trading): game-state modeling framed as a trading problem.
12. [QuantPy — A 20-Year Veteran Reveals the World of Options Market Making](https://www.youtube.com/watch?v=7UY6Yg53R2Q): quoting, hedging and adverse selection from an options market maker.
13. [Forcing Function — Size Your Bets Using the Kelly Criterion (Nicholas Yoder)](https://www.youtube.com/watch?v=on_CR2UHgnI): Kelly sizing under estimation error.
14. [The Hockey PDOcast — Young Goalies Getting Starts, Hellebuyck in New Jersey](https://www.youtube.com/watch?v=J6bSBGR8cHA): backup goalies on the second night of a back-to-back.

## Cross-genre implementable ideas (hypotheses to test, not proven edges)
1. **Draft-incentive / tanking flag (NBA).** A Dunc'd On analytics guest said teams that have already traded away their own draft rights play about 1.5 wins better after the deadline, and teams holding their pick play worse. Feature: own-pick ownership × post-deadline × lottery position. Apply it to spreads and to starter minutes.
2. **Late-season motivation mismatch (NFL Weeks 17–18, NBA play-in).** Bet The Process (Tanner Buzick) said teams with nothing to play for have historically been overpriced against teams that need the win. Week 18 shows discuss resting starters after building a lead. Feature: (need-to-win differential) → margin distribution and starter snap share. This matters for alt spreads and for star props on teams that may rest players.
3. **Contract-incentive usage bumps (NFL late season).** Week 18 incentive segments describe players close to a yardage/TD/sack bonus being fed the ball (e.g. a QB with $6M in incentives needing 185 passing yards). Feature: distance to incentive threshold × team motivation. Test on player receiving/rushing alt overs.
4. **Bowl attrition nonlinearity (CFB).** In the Bet The Process year in review, the guest found a nonlinear effect from missing starters through opt-outs and transfers, plus a motivation effect. Feature: count of opted-out starters/key players, weighted by usage, with a nonlinear term. This is directly relevant to the current bowl slate.
5. **Coverage-conditioned receiver props (NFL).** Warren Sharp cited Nabers at a 31% target share and 3.77 YPRR vs man vs 23.4% and 1.77 vs zone. The Athletic Football Show noted Cleveland ran man on 43% of snaps, far above the league. Feature: player man/zone split × opponent man-coverage rate, instead of generic defense-vs-WR averages.
6. **Ball-screen coverage matchups (NBA).** Dunc'd On, Half Court Hoops and BBALLBREAKDOWN describe drop, switch, ICE and hedge/under coverages changing who gets shots. Feature: ball-handler PnR efficiency by coverage type × opponent coverage tendencies, feeding points/assist alt rungs.
7. **Goalie back-to-back context (NHL).** The PDOcast describes a backup getting the second leg of a back-to-back in a hard road spot. Feature: backup or young goalie on a B2B × opponent shot quality → team totals and opponent skater points.
8. **Adverse selection and timing (quant/market making).** Trading-microstructure episodes split the spread into inventory and adverse-selection components. Bet The Process said small-game totals attract adverse selection, and Risk Takers said edge decays after a line is posted. Use: track our Kalshi combo/RFQ fills and cash-out quotes by time-to-start, leg count and liquidity, and avoid resting orders where informed flow is likely.
9. **Kelly under estimation error (quant/poker).** Kelly episodes and SIG poker-training episodes stress fractional Kelly when the edge is uncertain. Use: fractional Kelly with a correlation adjustment for sizing once the model is proven, keeping $ stakes explicit.

## Freebuff queue
Six extraction jobs were added to `research/freebuff_runs/queue/queue.json` through `queue_lock` (status `queued`, priority 2). All six briefs pass `validate_queue_brief.py`.
- FBQ-697 sharp betting & pricing → `queue/02_FBQ-697_podcast_sharp_betting_pricing_extraction.txt`
- FBQ-698 analytics & scheme matchups → `queue/02_FBQ-698_podcast_analytics_scheme_matchup_extraction.txt`
- FBQ-699 quant trading & market making → `queue/02_FBQ-699_podcast_quant_market_making_extraction.txt`
- FBQ-700 poker & decision science → `queue/02_FBQ-700_podcast_poker_decision_calibration_extraction.txt`
- FBQ-701 injury, workload & minutes → `queue/02_FBQ-701_podcast_injury_workload_minutes_extraction.txt`
- FBQ-702 standings, incentives & motivation → `queue/02_FBQ-702_podcast_standings_incentives_motivation_extraction.txt`

Each job writes an idea ledger under `research/discovery/podcast_alpha/freebuff_extracts/`.

## Files
- `harvest_podcasts.py`, `channels_manifest.json`, `discover_channels.py`, `discovery_channels.json`
- `corpus/episodes.jsonl.gz`, `corpus/catalog.json`, `corpus/harvest_log.json`
- `analyze_themes.py`, `analysis/theme_index.json`, `analysis/theme_passages.jsonl`, `analysis/theme_summary.md`
- `harvest_run1.log`, `harvest_run2.log`

## Caveats
- YouTube auto-captions misspell names. Treat quoted numbers as speaker claims until checked.
- Search-sourced episodes in the injury and coaching categories include some general sports talk. They are on-topic but less technical.
- The Particle podcast provider still requires org terms, so audio-only feeds without YouTube or Podscripts transcripts were not harvested.
