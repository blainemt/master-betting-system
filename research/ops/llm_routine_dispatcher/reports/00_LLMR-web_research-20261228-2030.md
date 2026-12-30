# Web Research Synthesis — 2026-12-28 2030 PT

**Lane:** Paused-routine offload (web research synthesis)
**Window:** newest material since the previous web-research run (2026-12-28 0830 PT). The 0830 report file is **not present on disk** (only its run log `/workspace/master-betting/research/freebuff_runs/logs/00_LLMR-web_research-20261228-08.log` exists), so the baseline used here is the 0830 log summary plus the crawler outputs current at that run: alpha scanner cycles 1–5, hidden-sharp crawls 1–10 (11 candidates), 2026-12-27 Reddit harvest, and the morning sharp-trader refresh.
**Data cutoff:** evaluation and backtest evidence cited is dated **on or before 2026-12-26**. Dec 27–28 inputs (alpha cycles 26–31 / 20:57 digest, hidden-sharp crawl 11–31, 20:40 sharp-consensus refresh, live Polymarket positions) are marked **live / post-cutoff context** and are not used as evaluation data. No backtest was run in this cycle.
**Mode:** research and analysis only. No SQLite database opened (no `*.db`, `-wal`, `-shm`, or port 8787); only derived markdown, JSON, JSONL and log files were read. No bets, orders, RFQs, Dabble slips, external messages, live-model or tracker edits, process changes, or git commit/push. No credentials or environment values read.
**Rules in play:** Scope NBA, NFL, NHL, NCAAB, NCAAF, MLB only; Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.
**Status of every item below:** **PENDING AUDIT / UNVERIFIED**. Nothing here is `EDGE=True`.

---

## 1. Bottom line

- **No new certified leg edge and 0 promotions.** The newest material is mostly negative or structural: published evidence that Kalshi sports moneylines are well calibrated mid-life and that long cross-game parlays carry a leg-count markup; strong public evidence that **maker fills on Kalshi sports are adversely selected**; and evidence that the **Kalshi longshot-seller edge decayed to zero after trading costs by Aug–Oct 2026**.
- **One useful new screen (construction-level, not a leg edge):** the cross-game parlay leg-count markup (arXiv 2607.14430). Test on the existing real-ask combo/ticket archive; do not claim a leg edge. Existing SLQ-007 (360 settled realized tickets, all-in ROI **−50.66%**) already points the same direction.
- **One hard guardrail reconfirmed by outside research:** any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (local known fill-conditional adverse selection −0.81pp to −2.19pp). No maker claim is made here.
- **Most apparent winners in the inputs are false positives or already-tested negatives:** NBA favorites 50–69¢ (multiple-testing p 0.83), NBA crew-chief O/U tendencies, "NHL 10–17% edge / 5%+ edge = 100% win rate" repo claim, 39% ROI parlay repo claim, 77% bracket-accuracy repo, and all 11 hidden-sharp candidates are unverified (several self-report honest negative results).
- **No new podcast/video sports insight** landed in the inputs since 0830. The video/podcast learner only holds an AI-agent seed video; the Dec 26 podcast-alpha batches (FBQ-740/741/742/744/745) are already written **NO EDGE**.

### Verdict summary

| Verdict | IDs |
|---|---|
| **NOMINATE (research-only screen, no stakes)** | WR-2030-02 cross-game parlay leg-count markup (existing combo archive, real asks) |
| **WATCH (data gate / forward shadow only)** | WR-2030-01 TTE-calibration near expiry (live-only); WR-2030-05 combo-vs-legs fee math; WR-2030-07 NBA minutes-spike/Achilles; WR-2030-09 NHL penalty-rate tail-total veto; WR-2030-10 MLB full BUM/SELL (2027 geometry data); WR-2030-11 live underreaction to scoring news; WR-2030-13 NFL CLV slope (overlaps ER2-11/ER-15); WR-2030-14 NFL wind / situational totals |
| **KILL / false positive / already tested** | WR-2030-03 longshot seller (taker; maker stale); WR-2030-06 NBA favorites 50–69¢; WR-2030-08 NBA crew-chief totals; WR-2030-12 pre-game 24h/early-listing; WR-2030-15 NBA B2B + NFL bye rest |
| **GUARDRAIL / method** | WR-2030-04 maker adverse selection (must use fill simulator) |

**Mechanism read:** sports prices at Kalshi are efficient enough mid-life that only clear structure-level fees/markups (parlay markup by leg count) and information-timing gaps (live in-game response, injury news) remain testable — and both need real executable quotes on ≥15 ET dates, not trade prints or synthetic prices.

---

## 2. What is new since 0830 PT (source status)

| Input | Latest state | New since 0830 |
|---|---|---|
| `research/alpha_scanner/ALPHA_DIGEST.md` | cycles 5–26 (08:35–20:57 PT, 73.8 KB); cycle 26 kept 0 | Yes: cycles 6–26 items (list below) |
| `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` | generated 20:39 PT, 31 cycles; 11 candidates | Tools only: crawls 11–31 added ~20 tools; **no new hidden-sharp candidates** (still 11) |
| `research/alpha_scanner/hidden_sharp_candidates/` | 12 files (index + 11 cards), all 2026-12-27 | No |
| `research/sandbox_league/TOOL_SCOUT.md` | 20:39 PT, 31 cycles, 157 tools | Yes: cycles 11–31 tools (section 4) |
| `research/discovery/reddit_alpha/catalog.md` | 10:59 PT; 6,350 threads scored; 35 discoveries; BUM thread notes | Yes: updated harvest (BUM, referee, props, ROI threads) |
| `research/discovery/sharp_traders/live_sharp_consensus.json` | 20:40 PT; 50 wallets, 22 with positions, 780 live sports positions, 1,613 markets, 91 markets with ≥2 sharps same side | Yes: refreshed; core-6 subset has 55 markets ≥2 sharps same side |
| `research/discovery/2026-12-28_discovery.md` (+ experiments JSON) | Dec 28 discovery run | Yes: 4 papers (TTE/parlay, base-rate prior, Polymarket FLB by grouping, Polymarket fees) |
| `research/discovery/github_scout/2026-12-28.md` | 14:09 PT, 20 repos | Yes: Tabularium data lead, prop simulators, arbitrage fee rules |
| Public web (live search) | fetched 2026-12-28 | Yes: 11 relevant sports/prediction-market sources (section 5) |

**Alpha digest cycles 6–26 new items (all PENDING AUDIT, none is evidence):**
- **Calibration/microstructure:** r/Kalshi passive limit orders on NBA/WNBA player props and adverse selection (cycle 25, post-cutoff); Daily Kalshi BTC microstructure (cycle 25, **out of scope: BTC**); Polymarket CLOB `/orderbook-history` endpoint returning no data (cycle 11, tooling risk).
- **Methods/papers:** "Forecast Sports Outcomes under Efficient Market Hypothesis" (arXiv 2604.17194, cycle 8); "The Reliability Horizon: A Temporal Stress Test for Forecast Recalibration" (arXiv 2612.37000, cycle 17); "Measuring Trade Direction in a Prediction Market" (arXiv 2610.06412, cycle 17); "Time-Varying Favorite-Longshot Bias in Polymarket Weather" (arXiv 2610.13593, cycle 17, not sports); "Expected Hypothetical Completion Probability" (arXiv 1910.12337, cycle 7); "Gamblers Learn from Experience" (arXiv 2011.00432, cycle 12, behavior only); PredictionMarketBench (arXiv 2602.00133, cycle 19).
- **Health/mechanics:** NBA Achilles tear retrospective — minutes spiked in 10–15 games before rupture across 19 players 2014–2025 (r/nba 1va7ip2, cycle 6) and NBA disputes the study (NYT, cycle 6); Spencer Martin lower-body injury / Rangers goalie depth (r/hockey, cycle 18); MLB umpire-batter rappport API (cycle 6).
- **Same-game parlay press:** "How Are Same Game Parlay Odds Calculated? 9 SGPs, 9 Underpays" (OddsShopper, cycle 11); DraftKings mispriced SGP (Action Network, cycle 11); ProphetX SGP no extra fees (Sporting News, cycle 11); two tout SGP articles rejected.
- **Tools/plumbing:** Synpath, dr-manhattan(-ts), pmxt, homerun, polymarket bots, Oracle3, sportsdata-agents, kalshi-interface, kalshi-cli, poly-edge, BetTrack (section 4).
- **Out of scope / discarded:** politics paper, BTC microstructure, hockey fan frustration, referee scandal news, removed post, LLM-agent papers.

---

## 3. New hypotheses (testable leg-hit-rate, with source link)

Each row: **testable leg hit-rate hypothesis**, **near-miss line** (what looked close), **inverse side** (a line that barely hit means the opposite side would have easily hit), and **false-positive risk**. No hypothesis is a live recommendation.

### WR-2030-01 — Kalshi TTE calibration departs near expiry (live-only)
- **Source:** https://arxiv.org/html/2607.14430 (Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets, 2026-07-15); also filed as experiment `tte_bucket_real_ask_calibration_multiseason` in `research/discovery/2026-12-28_experiments.json`.
- **Testable hypothesis (leg hit rate):** In the last 0–10 minutes of a live game, NBA/NHL/MLB game-winner favorite legs at ask 0.85–0.95 resolve YES **more often than the ask** (the paper's curves imply contracts near 1 resolve favorably more often near expiry), while longshot legs near 0 resolve far less often than priced. Equivalently: TTE-bucketed calibration slope is >1 for favorites in the final minutes. Requires live in-game quotes; pregame-only data cannot test it.
- **Near-miss line:** In the 5-minute bucket the paper reports γ∈[1.27,1.31] and Platt `a` of **1.62 (NBA), 2.05 (MLB), 4.56 (NHL)**; at NHL `a=4.57` a contract at p=0.40 has empirical win rate "near zero". Mid-life (30–240 min TTE) parameters sit at ≈1.0 (calibrated).
- **Inverse side:** Near-expiry longshot YES (0.05–0.15) is the overpriced side under the same curve; its complement (the favorite) is the "easy" side. If the `a=4.56` curve is a trade-print artifact, both sides revert to fair and neither side clears fee.
- **False-positive risk:** **Very high.** Trade prints, not executable asks; in-game spreads/liquidity; the p=0.4≈0 claim is implausible and suggests thin-print selection. Moneyline only (not props). Already-tested neighbors: DISC-011 (TTE buckets, NO EDGE), FBQ-910 (near-tip moneyline population match, NO EDGE).
- **Data/guardrail:** Need continuous in-game real Kalshi quote capture on ≥15 ET dates; compare against the exact taker fee; date- and game-clustered CI; BH over TTE × league × price cells. **Verdict: WATCH / DATA GATE (live only).**

### WR-2030-02 — Cross-game parlay leg-count markup (NOMINATE screen)
- **Source:** https://arxiv.org/html/2607.14430 (Section V); corroborated by https://www.ingame.com/kalshi-longest-parlay-odds (2026-09-25) and https://www.researchtesseract.com/resources/prediction-market-combos-vs-single-bets (2026-12-22).
- **Testable hypothesis (leg hit rate):** For cross-game Kalshi combos with all legs 30–240 min TTE, the combo price exceeds the product of contemporaneous leg prices by an amount growing with leg count; therefore the combo-implied leg hit rate is above the realized leg hit rate for **≥8-leg** combos (median ratio 1.07 at 8 legs, 1.22 at 10, 1.31 at 11), while 2–4-leg combos are ≈fair (0.991 / 0.995 / 0.999). Actionable form: on real asks, the NO side of long combos (or simply avoiding ≥8-leg combos in Kalshi parlay construction) has better post-fee EV than picking long combos.
- **Near-miss line:** 5-leg median ratio **1.01** (barely above fair) versus 4-leg **0.999** (fair) — the markup only becomes clearly material beyond ~6–8 legs.
- **Inverse side:** Combo YES at 2–4 legs is essentially fairly priced; at 11 legs YES is the losing side. If leg-count markup is real, the "inverse side" is selling/NO on long cross-game combos (but that is a maker/RFQ-side ask, so fees and fills apply).
- **False-positive risk:** High. Trade prices vs executable RFQ quotes; Kalshi's parlay price floor (≈0.1¢ on longest parlays, per ingame) compresses the quoted-vs-product ratio at the extreme tail; same-game correlation excluded by the paper but our Dabble/Kalshi props often share a game. Local combo archive is Dec 1–16 tickets, not a full leg-price tape. Existing SLQ-007 on 360 settled realized tickets is **−50.66% all-in ROI**, consistent with combo YES being a bad buy.
- **Data/guardrail:** Use only real combo/RFQ quotes with leg list and timestamps; run `maker_fill_simulator.py` on `shadow_sim.parquet` if any maker-side NO claim; no synthetic `translated_main_fair`; BH across leg-count × TTE × same-game/cross-game cells; ≥15 ET dates. **Verdict: NOMINATE research-only screen (construction rule), no EDGE claim.**

### WR-2030-03 — Kalshi longshot overpricing (taker KILL; maker stale)
- **Source:** https://anarcap.co/research/kalshi-longshots.html (2026-12-20); earlier Reddit claim r/PredictionsMarkets 1xk9jdd (makers +1.9%/$) is now stale.
- **Testable hypothesis (leg hit rate):** Pre-game Kalshi sports legs bought at 2–10¢ resolve YES **less often than their price** (overpriced longshots), so the high-price complement (NO ~90–98¢) is the side with positive hit-minus-ask. Exclude MLB (seller lost money there per the study).
- **Near-miss line:** 5–10¢ contracts priced at 6.79% won **3.66%** (2025–mid 2026). But by June 2026 the calibration slope was **0.992 (z −1.3, not significant)**, and two-outcome longshots from July won 97% as often as priced. Seller profit decayed: **2.79¢ → 1.90¢ → 1.20¢ → 0.38¢/contract** (2025 → Dec25–Jun26 → Jul–Oct26 → Aug–Oct26, before pick-off cost). After a 0.5¢/contract adverse-selection allowance, Aug–Oct 2026 **lost money at every tested size**.
- **Inverse side:** Buying the 5–10¢ longshot YES is the losing side while the bias exists; when the bias is gone, neither side clears fee. The complement (sell NO/high-price side) is maker-side and must pay maker fee + pick-off.
- **False-positive risk:** **Very high today.** This was a real 2025–mid-2026 maker bias that was competed away; the residual is below the measured pick-off cost. Our own F3 results already show low-price YES and high-price NO legs negative after exact fees. Any revival claim must use `maker_fill_simulator.py`.
- **Verdict: KILL for taker; WATCH maker-only with fill simulator (no claim).**

### WR-2030-04 — Maker adverse selection on Kalshi sports (GUARDRAIL)
- **Sources:** r/Kalshi 1vlx9l1 (NBA/WNBA player-prop passive limit orders, post-cutoff cycle 25); https://github.com/akilatrades/sports-market-maker/blob/main/RESEARCH_LOG.md; https://github.com/pranay123-stack/kalshi-rfq-market-maker-volume-optimizer; https://github.com/marcdebary/pythia/blob/main/docs/FINDINGS.md; https://conference.nber.org/conf_papers/f243677.pdf (Bartlett & O'Hara, 41.6M trades); https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7546718; https://github.com/damianabrol/kalshi-calibration-study.
- **Testable hypothesis (leg hit rate):** Passive maker bids on sports legs fill selectively: `E[y | ask crosses bid pretip]` is materially negative versus the unconditional leg hit rate, so a maker ROI computed on fills without conditioning overstates performance.
- **Near-miss lines:** Self-reported studies show the gap is large: filled resting orders +3.1¢/contract (t=4.1) versus non-filled counterfactual **+15.0¢** (akilatrades, 14,516 orders / 31% filled / 4,541 fills); won flow **−0.0155** vs passed flow **+0.0048**, selection cost **−0.0204/contract** and passive RMS ROI **−0.96%** (pranay, 977 tests); filled **−0.090pp** (n=7) vs unfilled **+0.179pp** (n=39), queue depth 71,589 contracts ahead in MLB game market, fill rate 15–26% (pythia); damianabrol's maker bid upper bound (+$12.25/$100) assumes every order fills with zero adverse selection. Local known: fill-conditional adverse selection **−0.81pp to −2.19pp** on `fbq404_work/shadow_sim.parquet`.
- **Inverse side:** Taker at the ask pays the taker fee but avoids the fill-conditional adverse-selection haircut; when a maker claim ignores adverse selection, the taker comparison is the honest baseline.
- **False-positive risk:** Some maker studies still show positive filled-order EV (akilatrades t=4.1); those are in-sample 2025–26, self-reported, and do not net the same pick-off cost. NBER/SSRN results are all-market (not sports-only).
- **Verdict: GUARDRAIL confirmed; no maker ROI/EDGE claim. Any future maker claim must run `maker_fill_simulator.py` on `shadow_sim.parquet` (strict min ask ≤ L at bid and bid+1c).**

### WR-2030-05 — Combo vs single-leg fee math (construction rule)
- **Sources:** https://www.researchtesseract.com/resources/prediction-market-combos-vs-single-bets (2026-12-22); https://www.ingame.com/kalshi-longest-parlay-odds (2026-09-25); https://news.delphimarkets.com/p/how-to-lose-170k-in-95-minutes (2026-04-15).
- **Testable hypothesis (leg hit rate):** For 2–3-leg combos, the combo is cheaper than the same legs bought separately when `K = P + 0.07·P·(1−P)` < sum of leg all-in costs `R`; the leg-level edge is only the fee saving, not a hit-rate edge. In the worked example, a 3-leg combo at 30.3¢ costs 31.8¢ per $1 payout vs 32.7¢ for three singles (**~3% cheaper**; $78.66 vs $76.38 returned on $25; one combo fee vs three leg fees).
- **Near-miss line:** the ~3% saving sits exactly at the fee boundary — it disappears if the combo RFQ price is 1–2¢ worse than the product of leg asks.
- **Inverse side:** buy legs separately when K > R; sell/fade combo YES when an RFQ quotes above the product of legs plus fee saving.
- **False-positive risk:** One worked example; RFQ fill/fair on our archive is already ~0.640 (RFQ execution study: median fill/fair 0.640; EV given up $56.46 on $169.13 staked), and realized tickets SLQ-007 are −50.66%. Delphimarkets documents an NHL 4-leg parlay that cost makers $171k in 95 minutes (201,921 contracts at 10–15¢, paid $1.00) — a correlated/selection warning, not a repeatable edge. Same-game correlation invalidates the independence product.
- **Verdict: CONSTRUCTION RULE ONLY / WATCH (no leg edge).**

### WR-2030-06 — NBA favorites 50–69¢ underperformance (KILL)
- **Source:** https://github.com/damianabrol/kalshi-calibration-study (2026-11-26 stress test).
- **Testable hypothesis (leg hit rate):** NBA favorites priced 50–69¢ 24h before close win **less often than priced**; fade them (buy the cheaper of NO on the favorite or YES on the underdog at the ask).
- **Near-miss line:** Raw gap **−5.6pp** (50–59¢) and **−4.5pp** (60–69¢); pooled raw −5.0pp; de-vigged pooled **−4.0pp (95% CI −7.4 to −0.6)**. Fade at the real ask net of taker fee: **+$4.15 per $100 risked (CI −$3.71 to +$12.26)**. By halves: first half −0.7pp, second half −7.4pp. Multiple testing: 41 non-NFL bins, smallest p=0.032, Holm/Bonferroni threshold 0.00122, pooled p=0.020 → **0.83**.
- **Inverse side:** backing the NBA favorite at 50–69¢ is the opposite of the fade; neither side clears the fee with a CI excluding 0.
- **False-positive risk:** **Very high** (post-hoc bin selection after two bins missed; 101.78¢ NBA overround explains most raw gap; maker-bid "+$12.25/$100" upper bound assumes no adverse selection).
- **Verdict: KILL — false positive.**

### WR-2030-07 — NBA minutes spike before Achilles tear (WATCH; low priority)
- **Source:** r/nba 1va7ip2 (Dr. Nirav Pandya, Dec 2026) "We studied every NBA Achilles tear from 2014–2025 (19 players)"; NBA disputes study r/nba 1ven7l9 (The Athletic, Aug 2026); alpha cycle 6.
- **Testable hypothesis (leg hit rate):** NBA players whose minutes load spikes sharply over the prior 10–15 games (vs their season norm) have elevated next-game minutes drop / UNDER rates on points, threes, rebounds, assists (and minutes) legs in the following games. Test with `nba_box_player_games.parquet` rolling minutes z-scores joined to Kalshi player-prop asks (`quote_time_log`) and `results.jsonl`, ET slate dates (convert UTC timestamps, never slice `[:10]`).
- **Near-miss line:** Reported minutes "spiked significantly in the 10–15 games before rupture — even though season-long workload looked totally normal"; **7 Achilles tears in 2024–25**, 3 in playoffs; only **19 events across 11 years**.
- **Inverse side:** OVER legs for high-minute-spike players if they compensate (or if the effect is only a rule-out failure); fading low-minute players is the opposite bet.
- **False-positive risk:** **Very high**: 19 events, post-hoc, disputed by the NBA (training-staff load management vs injury); local NBA player box only starts **2026-11-18** (6,579 player-games), so no multi-season test; DNP/minutes interaction can manufacture artifacts. No Achilles event in the local window.
- **Verdict: WATCH / low-priority data gate (feature candidate, not a leg edge).**

### WR-2030-08 — NBA crew-chief total tendencies (KILL / already tested)
- **Source:** r/SportsAnalytics 1ruguog (catalog notes: Ed Malloy games average **+10.9 pts** vs posted total, Mark Lindsay **−10.0 pts**, minimum 10 crew-chief games, 2025-26); r/NBAanalytics 1q52cdh; catalog section 1 cross-sport official recipe.
- **Testable hypothesis (leg hit rate):** Totals legs in games officiated by high-total crews (Malloy) hit OVER above ask; low-total crews (Lindsay) hit UNDER above ask.
- **Near-miss line:** ±10-point average deviations vs posted total, on as few as 10 games; no season-by-season check.
- **Inverse side:** fade the same crew (the opposite total side) — a symmetric bet with the same tiny sample.
- **False-positive risk:** **Very high.** Prior local tests are already negative: FBQ-761 (referee crew physicality/foul bonus, NO EDGE), FBQ-085/FBQ-298 (points props, NO EDGE), referee/totals study (closing totals already price assignments, crew samples regress, NO EDGE), GH-032 (crew priors no edge); the Oct 16 fourthandvalue study also finds low-scoring officials show no persistent tendency.
- **Verdict: KILL — false positive / already tested family.**

### WR-2030-09 — NHL referee penalty-rate veto on tail totals (DATA GATE)
- **Source:** `research/discovery/reddit_alpha/catalog_notes.md` section 1 cross-sport official-skill recipe (NHL referee crew minor-penalty rate / power plays per game; high-penalty crews raise P(Over) and hurt "NO Over 9.5" tail boosters); thread basis: r/hockeyrefs / crew dispersions.
- **Testable hypothesis (leg hit rate):** Extreme-tail "NO Over" legs on high totals hit less often than ask when the assigned crew's penalty/minor rate is in the top decile; use crew penalty rate only as a veto/confirm on NHL tail-total legs (or OVER on high-penalty crews).
- **Near-miss line:** no quantitative line in the notes; effect is small per game (extra power plays), and prior NHL totals studies show closing totals close to unbiased (+0.17 goals mean miss).
- **Inverse side:** low-penalty crew → UNDER / low-scoring tail; the opposite side has the same uncertainty.
- **False-positive risk:** High; crew assignments for Dec-2026 are not on disk in the derived files (prior referee studies state Dec-2026 assignments absent for NFL; NHL crew coverage unverified); crew samples regress heavily.
- **Verdict: WATCH / DATA GATE (veto only, no standalone claim).**

### WR-2030-10 — MLB full BUM / SELL umpire skill (DATA GATE for 2027)
- **Source:** r/Sabermetrics 1yja7zz (BUM, YoY r = 0.71); https://umpiremetrics.com/methodology/ ; note: local rebuild FBQ-822 (Dec 27) used zone-count proxy only → **INCONCLUSIVE/NO EDGE** because true geometry + original ABS calls are missing.
- **Testable hypothesis (leg hit rate):** Low-BUM / high-SELL umpires expand the called-strike zone → pitcher strikeout OVER legs and walk UNDER legs hit above ask; high-BUM / low-SELL umpires push the opposite direction. Test as a small adjustment on K/BB distributions, mainly for sinker/slider pitchers on the deception list.
- **Near-miss line:** BUM YoY r = 0.709–0.726, CALL YoY r = 0.647, SELL YoY r = 0.550; the Dec 27 proxy found outside-zone proxy YoY r = 0.610/0.552/0.555 (2024/2025/2026); F3 selected taker n=7,153, stake $3,851.96, **ROI −8.07%**; 85c+ prior-BUM tercile high-minus-low success −0.0070 (CI −0.0244 to +0.0088).
- **Inverse side:** low-BUM/high-SELL → hitter/walk OVER and pitcher K UNDER (opposite of the K-over hypothesis); both lack real-vig MLB close baselines in F1/F2.
- **False-positive risk:** **High today**: proxy cannot reproduce BUM; markets likely already price the zone; 2026 ABS challenge reshuffle (r 0.608 pre-All-Star → 0.393 after) breaks the prior. Needs pitch-level Statcast geometry/original calls, catcher framing, and a real-vig consensus baseline for 2027.
- **Verdict: DATA GATE (2027, real geometry only; do not retest the zone-count proxy).**

### WR-2030-11 — Live underreaction to scoring news on Kalshi NBA/NFL (DATA GATE)
- **Source:** https://sciencedirect.com/science/article/pii/S2214635026001218 (Underreaction, salience, and hot-hand beliefs in sports prediction markets: Evidence from Kalshi NBA and NFL event contracts, Dec 2026).
- **Testable hypothesis (leg hit rate):** After a scoring play, Kalshi NBA transaction prices under-react and climb toward the benchmark over the next ~2 minutes (NBA drift is clearer than NFL); so taking the scoring side at the current ask immediately post-play beats holding to settlement at a rate above ask + fee, and the effect is larger for larger shocks.
- **Near-miss line:** "In the NBA … prices climb toward the benchmark over the two minutes after a play"; "less complete adjustment for larger shocks"; NFL settles flatter and less completely.
- **Inverse side:** fade the post-play move (bet the non-scoring side) if the drift is actually overreaction; the paper's own direction is continuation, so the inverse is the losing side under its claim.
- **False-positive risk:** High; trade-print transaction prices vs executable asks; in-game quote capture is not in local derived data (`quote_time_log` is pregame snapshots); latency and Kalshi in-game fees. Also "salience" patterns were not identified in the abstract.
- **Data/guardrail:** live in-game quote capture on ≥15 ET dates, event timestamps from play-by-play (no UTC `[:10]` slicing; ET slate date), exact fee, game-clustered CI; pre-register the 2-minute window and shock threshold. **Verdict: DATA GATE (live only).**

### WR-2030-12 — Pre-game 24h / early-listing improvement (KILL / already tested)
- **Sources:** https://arxiv.org/html/2606.07811 (When Do Markets Fully Process Public Information?); https://bampel.com/uploads/papers/Ampel_Buckman_2027_HICSS_Prediction-Markets-Dislocated-in-Motion.pdf (Sep 14, 2026); https://therundown.io/sports-odds-statistics (Dec 28, 2026).
- **Testable hypothesis (leg hit rate):** Legs quoted 24h before game (or opening) are less calibrated than the close; taking the favorite side at the 24h ask should NOT beat the ask+2 fee (i.e., early-listing does not create a leg edge), and Kalshi closing moneyline is equivalent to Polymarket/sportsbook median.
- **Near-miss line:** Brier improves from **0.204 → 0.199** in final 24h (Δ −0.0046, SE 0.0013; 2,839 obs / 1,421 games); MAE 0.406 → 0.397; Kalshi and Polymarket calibration slopes both **0.91** (difference −0.003, p=0.46); matchup correlation **0.998**, mean abs cross-venue gap **0.006**; Kalshi no-vig ML median **0.47pp** from sportsbook median (3,062 sides); 91.9% of moneyline prices move open→close.
- **Inverse side:** take the close (late leg) instead of the open; that is already the default and our F3 data shows close/first-ask differences do not clear fees.
- **False-positive risk:** Calibration improvement is not ROI; FBQ-902 (early listing first hour vs close) was NO EDGE (first-ask exact-taker ROI negative in most sport×band cells); FBQ-910 near-tip moneyline NO EDGE; DISC-011 TTE buckets NO EDGE.
- **Verdict: KILL (confirmatory negative / guardrail).**

### WR-2030-13 — NFL CLV slope as a leg filter (WATCH; overlaps ER2-11/ER-15)
- **Source:** https://open-familyoffice.com/research/closing-line-value-nfl/paper.pdf (Nov 30, 2026).
- **Testable hypothesis (leg hit rate):** NFL moneyline legs with positive closing-line value (realized return implied by CLV) have hit-rate/profit slope near 0.98; a leg filter requiring positive CLV before bet should raise hit rate above ask. (Paper: slope **0.98**, 95% interval **0.73–1.23**; a moneyline bet's profit is about **57× noisier** than its CLV vs ~300× in football; line/total markets had too few unmoved half-point bets.)
- **Near-miss line:** slope 0.98 with CI 0.73–1.23 spans 1.0 and profit noise is 57× CLV — CLV predicts sign/direction, not a clean leg hit rate.
- **Inverse side:** negative-CLV legs are the mirror; the filter is symmetric and does not create alpha without a CLV source.
- **False-positive risk:** CLV definition uses closing prices; our derived data lacks Pinnacle/real-vig closing consensus for most Dec-2026 props; `book_game_snapshots_dec.parquet` (33 books) covers game markets only. Prior local sharp-line tests (FBQ sharp_line_signals OOS, NO EDGE) and ER2-11 (NCAAB Kalshi vs sharp late divergence) / ER-15 (T18 sharp consensus) already occupy this space.
- **Verdict: WATCH (data gate for props; do not duplicate ER2-11/ER-15).**

### WR-2030-14 — NFL strong wind under; situational totals (WATCH; veto only)
- **Source:** https://fourthandvalue.com/research/low-scoring-games-situational-factors.pdf (Oct 16, 2026).
- **Testable hypothesis (leg hit rate):** NFL UNDER totals legs in games with strong wind hit above ask (the paper's clearest exception: "+8.0% return at recorded closing prices in 2016–2025"); other situational leans are priced. MLB day-after-night getaway unders (**52.5%**) and NBA final-two-week overs (**54.1%** 2016–25 vs **50.0%** before) are not reliable.
- **Near-miss line:** MLB D/N 52.5% unders "not repeated in 2026"; officials low-scoring showed "no persistent tendency"; closing totals nearly unbiased (+0.65 NFL, +0.36 NBA, +0.17 NHL, +0.44 MLB mean miss).
- **Inverse side:** OVER in calm/dome games; fade the MLB D/N under (over side, failed persistence); fade NBA late-season over.
- **False-positive risk:** High for everything except strong NFL wind (single-season 2026 replication absent in the paper for MLB D/N; NBA last-two-weeks weak 54.1%). Weather data availability in derived files unverified; no current wind rule locally. ER2-14 already nominates "NFL extreme alt totals/spreads + weather veto".
- **Verdict: WATCH (NFL wind veto only; data gate).**

### WR-2030-15 — NBA back-to-backs and NFL bye rest are priced (KILL)
- **Sources:** https://betbetter.world/studies/nba-back-to-backs-2021-2026 (Oct 30, 2026; 5,897 games, 5 seasons); https://www.frontiersin.org/journals/behavioral-economics/articles/10.3389/frbhe.2024.1479832/full (Frontiers 2024).
- **Testable hypothesis (leg hit rate):** NBA team on second night of a back-to-back vs a rested opponent wins **less** than the spread/total implies; NFL team off a bye wins/cover more than priced.
- **Near-miss line:** NBA B2B vs rested won **42.5%** vs odds expected **43.6%** (1,472 games; gap **1.1pp**, 95% range **−3.4 to +1.2pp**); both B2B 50.0% vs 50.0%; rested vs B2B 57.5% vs 56.4%. NFL bye advantage was **+2.2 ppg before 2011** and "mitigated" after the 2011 CBA; bye/mini-bye now show no significant edge.
- **Inverse side:** rested team wins 57.5% vs 56.4% expected — same 1.1pp gap on the other side; fading the rested team is symmetric noise.
- **False-positive risk:** Market has already priced rest (both sides within noise); prior local FBQ-918 (NHL B2B SOG under, season replication NO EDGE), FBQ-905 (team_rest_days / team_b2b features no pass), and NFL rest analyses are negative.
- **Verdict: KILL as a standalone leg edge (tiebreaker only).**

---

## 4. New tools and sharp-builder intel (PENDING AUDIT / plumbing, not alpha)

### 4.1 Tools discovered in hidden-sharp crawls 11–31 (TOOL_SCOUT, 20:39 PT)
- **Data/API leads (read-only; audit licenses/terms before any wiring):**
  - **Tabularium** (`GuoweiWu4279/tabularium-examples`, MIT, 0 stars, last push 2026-12-28): Kalshi + Polymarket order books/trades, sportsbook odds, closing lines since 1952, injuries, referees, weather, rest/travel, news timestamps, results; REST + Parquet/JSONL + MCP. Highest-value lead for the injury/CLV/referee data gaps; third-party data service — verify license, coverage, and cost.
  - **Kalshi sports series feed** (public endpoint, HTTP 200): 1,071 core-6 series of 4,497; use read-only snapshots only, no trading calls.
  - **sportsdataverse-py** (MIT, 142 stars), **sportsipy** (MIT, 579 stars), **nba_api** (MIT v1.12.0), **nfl-data-py**, **MLB Stats API**, **pybaseball**, **NHL public web API** (api-web.nhle.com), **balldontlie**, **basketball_reference_web_scraper** (MIT), **Hockey-Scraper**, **NHL_DB** HF dataset (parquet, 10M–100M rows): play-by-play/box-score feature feeds; cache derived parquet and offload heavy joins to Agent37.
  - **DraftKings scraper / API explorer**, **Bovada coupon JSON**, **Pinnacle guest Arcadia matchups (NBA)**, **prizepicks-scraper**, **statsbombpy** (soccer, out of scope): odds/prop feeds — ToS/terms risk; validate before any automation.
- **Prediction-market plumbing:** `pykalshi` (6.91), `polymarket-apis` (6.26), `Jon-Becker/prediction-market-analysis` (largest public Polymarket/Kalshi market+trade dataset; check license), `PredictionMarketBench` (arXiv 2602.00133, replay benchmark with maker/taker and fee modeling), `sportsdata-agents` (32 agents over 64 providers; includes a bet placement mode — **do not wire trading**), `AKCodez/prediction-market-alpha-playbook` (MIT, 42 stars: Wilson lb95 small-N, exhaustive cohort search, fee floors ~400bps — methodology checklist only). Earlier baseline already listed Synpath, dr-manhattan, pmxt, homerun.
- **Simulation/calibration:** `pyvinecopulib`, `numpyro`, `jax`, `propsim` (C++ Monte Carlo NBA props), `lydiaslab` (open CC BY 4.0 graded prediction datasets), `calibrate` / `calibrated-probability-scoring-lab` (calibration helpers).
- **Verdict:** all are plumbing/tooling, not edges. No production or live code touched; wiring goes through owners.

### 4.2 Hidden sharps with small followings (11 candidates, unchanged since 0830; all PENDING AUDIT)
Top by substance score (clout proxy all low): **Nishant-Iyer** (NFL Elo+rest/travel/weather, 5,460-game walk-forward; 6.32), **JonJonz7** (NFL Elo walk-forward; explicitly "Result: no edge"; 6.00), **hrishikeshkochale** (MLB 3.3M PA / 32,870 games closing odds; "does not beat the closing line"; 6.00), **JacobiusMakes** (NBA spread model, 360 fictional games; CLV/no-vig; 5.77), **u/LiveLife2027** (MLB first-5; 5.76), **u/Aggressive-Builder21** (multi-rule portfolio: parlay correlation mispricing, over-bias in totals, HFA decay; 6-year backtest, ~2 months live; 5.35), **MirageGiri/SportsProps** (NFL possession-level MC, player-prop distributions, walk-forward 2018–2025; 5.32), **u/Antique_Skirt6824** (NFL walk-forward Elo; 5.28), **u/Obvious_Reflection99** (MLB HGB/RF/XGB ensemble; author admits ELO/H2H leakage and "barely above 50%"; 5.21), **lucasolsen23** (NFL Polars walk-forward vs close + live Kalshi scanner; 4.77), **u/mangoman40114** (bootstrap 421 picks: 88% confidence long-run +ROI but 42.8% straight up; 4.70).
- **Flag:** several of the highest-scoring sources self-report **no edge**; u/mangoman40114's 88% confidence with 42.8% win rate is a selection/CLV-based claim, not a priced leg hit rate. They are idea sources only; hypotheses are linked to `hidden_sharp_candidates/CAND-HS-20261227-*.md`.

### 4.3 Sharp-trader live consensus (Dec 28 20:40 PT; live/post-cutoff observation only)
- Monitor state: 50 verified wallets, 0 errors, 22 wallets with live sports positions, **780 live sports positions**, 1,613 markets, **91 markets with ≥2 sharps on the same side** (core-6 subset: **55**). Note on file: "leaderboard-conditioned and survivorship-biased."
- Core-6 game-level consensus (Polymarket open positions, not Kalshi): NFL **Giants +6.5** 5 sharps (avg entry 0.459, $83,249, 1 opposing); **Giants +9.5** 5 sharps (0.596, $2,627); **Lions ML** 4 sharps (0.89, $3,436, 2 opposing); **Giants +20.5/+17.5/+14.5** 4/3/2 sharps; **O/U 50.5 Under** 2 sharps vs 2 opposing. NBA: **Nuggets −5.5** 2 sharps ($10,420), **Suns** 2 (0.83), **Warriors/Suns O/U 221.5 Over** 2 (0.405), futures Spurs 3 (0.22, $11,416), Hawks/Cavs/Knicks/Clippers 3 each. NHL: Hurricanes Cup 3 (0.104, $1,835).
- **Near-miss / inverse read:** these are live positions, not a graded record; the opposite side (e.g., Lions −6.5, Under 50.5 if following Over) is the inverse. The Dec 26 forensics report adds priors (repeatable sharps, survivorship-conditioned): median trader ROI by entry bucket **<15¢ −14.0%**, 15–35¢ +9.6%, 35–65¢ +5.6%, 65–85¢ +6.6%, >85¢ +2.3%; median sell ratio **0.2%** (hold to settlement); 59.7% of sells at/above entry. These numbers are self-selected wallet profiles — use as a poison-leg filter hypothesis (drop legs with ≥2 verified sharps on the opposite side) only after pre-registration and a Polymarket↔Kalshi matcher.
- **False-positive warning:** the r/Polymarket 224-wallet audit (1yp0pbe, Dec 19) found 94 wallets hide **$86M** in unrealized losses; 31/81 of 90%+ win-rate wallets fail open-exposure checks. Copy-trading leaderboard wallets is a documented trap.

---

## 5. Public web research found this cycle (sports only; source links)

| Source | Key number / claim | Used for |
|---|---|---|
| https://arxiv.org/html/2607.14430 (2026-07-15) | Kalshi ML (NBA/MLB/NHL) trade data; TTE calibration ≈ perfect mid-life, departs sharply near expiry; **cross-game parlay median overpricing ratio 0.991/0.995/0.999 at 2/3/4 legs → 1.01 at 5 → 1.07 at 8 → 1.22 at 10 → 1.31 at 11** (153,173 parlay trades; legs 30–240 min TTE) | WR-2030-01, WR-2030-02 |
| https://www.ingame.com/kalshi-longest-parlay-odds (2026-09-25) | Longest Kalshi parlays detached from probability; 0.1¢ floor persists for 20+ leg parlays; minimum parlay price 0.01¢ since Sep 3 | WR-2030-02, WR-2030-05 |
| https://www.researchtesseract.com/resources/prediction-market-combos-vs-single-bets (2026-12-22) | 3-leg combo 30.3¢ all-in 31.8¢ vs three singles 32.7¢ per $1 payout (~3% cheaper); formula `K=P+0.07·P·(1−P)` | WR-2030-05 |
| https://news.delphimarkets.com/p/how-to-lose-170k-in-95-minutes (2026-04-15) | NHL 4-leg combos cost makers ~$171k in one 95-min ticker (201,921 contracts at 10–15¢, paid $1.00) | WR-2030-02/05 caution |
| https://anarcap.co/research/kalshi-longshots.html (2026-12-20) | 440M trades; <10¢ longshots ~55% of implied; 5–10¢ priced 6.79% won 3.66%; seller edge 2.79¢→1.90¢→1.20¢→0.38¢; slope 0.992 June 2026; dead after 0.5¢ pick-off cost Aug–Oct | WR-2030-03 |
| https://github.com/damianabrol/kalshi-calibration-study (2026-11-26) | 12,732 markets, 44/46 bins calibrated; NBA fav 50–69¢ gap fails de-vig/fee/multiple-test stress (p 0.020→0.83) | WR-2030-06 |
| https://sciencedirect.com/science/article/pii/S2214635026001218 (2026-12) | Kalshi NBA/NFL transaction prices **underreact** to scoring news; NBA drift ~2 min; NFL flatter; larger shocks less complete | WR-2030-11 |
| https://arxiv.org/html/2606.07811 (2026-08-24) | Pre-game forecast accuracy improves final 24h: Brier 0.204→0.199 (Δ0.0046***, SE 0.0013), 2,839 obs / 1,421 games | WR-2030-12 |
| https://bampel.com/uploads/papers/Ampel_Buckman_2027_HICSS_Prediction-Markets-Dislocated-in-Motion.pdf (2026-09-14) | 5,038 ML contracts / 2,519 games; Kalshi & Polymarket calibration slopes both 0.91; closing corr 0.998, MAD 0.006; no cross-venue lead; live dislocations transient | WR-2030-12 |
| https://open-familyoffice.com/research/closing-line-value-nfl/paper.pdf (2026-11-30) | NFL ML CLV→profit slope 0.98 (CI 0.73–1.23); profit ~57× noisier than CLV (vs ~300× football) | WR-2030-13 |
| https://therundown.io/sports-odds-statistics (2026-12-28) | Best ML price median 8.4% above worst; Kalshi no-vig ML median 0.47pp from sportsbook median (3,062 sides); 91.9% of ML move open→close | WR-2030-12 |
| https://betbetter.world/studies/nba-back-to-backs-2021-2026 (2026-10-30) | 5,897 games; B2B vs rested won 42.5% vs odds 43.6%, gap 1.1pp (95% −3.4..+1.2); rest priced | WR-2030-15 |
| https://www.frontiersin.org/journals/behavioral-economics/articles/10.3389/frbhe.2024.1479832/full (2024) | NFL bye edge +2.2 ppg pre-2011, mitigated post-2011 CBA; bye/mini-bye not significant now | WR-2030-15 |
| https://fourthandvalue.com/research/low-scoring-games-situational-factors.pdf (2026-10-16) | Closing totals nearly unbiased across 4 sports; strong NFL wind clearest exception; MLB D/N unders 52.5% not repeated 2026; NBA late-season overs 54.1% vs 50.0% before | WR-2030-14 |
| https://conference.nber.org/conf_papers/f243677.pdf + https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7546718 | Kalshi 41.6M trades: single-name markets have more informed price impact; SSRN: public news exposes resting limit orders to adverse selection | WR-2030-04 |
| https://github.com/akilatrades/sports-market-maker/blob/main/RESEARCH_LOG.md; https://github.com/pranay123-stack/kalshi-rfq-market-maker-volume-optimizer; https://github.com/marcdebary/pythia/blob/main/docs/FINDINGS.md | Maker fills adversely selected: +3.1¢ filled vs +15.0¢ unfilled; selection cost −2.04¢/contract, passive ROI −0.96%; filled −0.090pp vs unfilled +0.179pp; MLB queue 71,589 contracts | WR-2030-04 |
| `research/discovery/2026-12-28_discovery.md` (already on disk) | arXiv 2612.15568: Polymarket taker strategies −14% to −53% after fees; maker profits collapse above $15 capital. arXiv 2609.12878: favorite-longshot bias **absent in Sports**; per-contract vs parent-event grouping flips sign (+4.1c grouped vs −6.3c per contract). arXiv 2611.26716: base-rate shift helped an 88-week Nasdaq model | Guardrail: game-clustered weighting; no FLB edge in sports; maker capacity |

---

## 6. Near-miss line and inverse/mirror registry

A line that barely hit means the opposite side would have easily hit; because asks sum above 1 and both sides pay fees, the complement is usually fee-heavy. Each mirror is listed explicitly.

| Primary line / cell | Primary hit vs price (real) | Near-miss size | Inverse side (mirror) | Mirror read | Verdict |
|---|---|---|---|---|---|
| Kalshi cross-game combo 11 legs (WR-2030-02) | median price 1.31× product of legs | +31% markup; 5-leg 1.01, 4-leg 0.999 | combo YES at 2–4 legs; NO of long combos | YES long combo is losing side; NO is maker/RFQ-side | **NOMINATE screen** |
| Kalshi 5–10¢ longshots pre-game (WR-2030-03) | priced 6.79%, won 3.66% (2025–mid 2026) | −3.1pp; but slope 0.992 in June 2026 | buy longshot YES; sell NO | seller edge 0.38¢ < 0.5¢ pick-off in Aug–Oct 2026 | **KILL taker; maker WATCH** |
| NBA favorites 50–69¢ 24h (WR-2030-06) | raw gap −5.6 / −4.5pp; de-vig −4.0pp | fade at ask +$4.15/$100, CI −3.71..+12.26 | back the favorite at 50–69¢ | opposite side; neither clears fee with CI | **KILL false positive** |
| NBA crew chief Malloy / Lindsay (WR-2030-08) | +10.9 / −10.0 pts vs total (min 10 games) | ±10 pts on 10+ games | fade the same crew | symmetric tiny sample | **KILL** |
| NFL strong wind UNDER (WR-2030-14) | +8.0% at closing prices 2016–25 (paper) | only persistent situational cell | OVER in calm/dome | opposite side | **WATCH veto** |
| MLB D/N getaway UNDER (WR-2030-14) | 52.5% unders 2016–25 | did not repeat in 2026 | OVER on D/N | failed persistence | **KILL** |
| NBA last-2-weeks OVER (WR-2030-14) | 54.1% (2016–25) vs 50.0% before | thin edge | UNDER final two weeks | opposite side | **KILL** |
| NBA B2B vs rested (WR-2030-15) | 42.5% won vs 43.6% expected | gap 1.1pp, CI −3.4..+1.2 | rested team 57.5% vs 56.4% expected | same gap, symmetric | **KILL** |
| NFL bye team (WR-2030-15) | +2.2 ppg pre-2011 only | mitigated after 2011 CBA | fade bye team | no current edge | **KILL** |
| NBA minutes-spike UNDER props (WR-2030-07) | no line test yet; 19 Achilles events | minutes spike 10–15 games before tear | OVER prop for spike player | no effect size, tiny n | **WATCH data gate** |
| MLB BUM/SELL umpire K-OVER (WR-2030-10) | proxy F3 selected taker ROI −8.07% | BUM YoY r 0.71; tercile success −0.0070 (CI −0.0244..+0.0088) | walk/hitter OVER; K-UNDER | both need real geometry | **DATA GATE 2027** |
| Near-expiry favorite legs (WR-2030-01) | paper: Platt a 1.62 NBA / 2.05 MLB / 4.56 NHL at 5-min TTE | p=0.40 win rate "near zero" (NHL) = implausible | near-expiry longshot YES | overpriced longshot under same curve | **WATCH live only** |
| Pre-game 24h vs close (WR-2030-12) | Brier 0.204→0.199 | −0.0046 (0.6% rel), SE 0.0013 | take close (late leg) | close already the default; no fee clearing | **KILL** |
| Kalshi maker bid vs taker (WR-2030-04) | filled +3.1¢ vs unfilled +15.0¢ (one study) | −11.9¢ fill haircut; local −0.81..−2.19pp | taker at ask | taker pays fee, avoids AS | **GUARDRAIL** |
| Combo vs 3 singles (WR-2030-05) | combo 31.8¢ vs singles 32.7¢ per $1 | ~3% cheaper (fee boundary) | separate legs when K>R | RFQ fill/fair 0.640; SLQ-007 −50.66% | **CONSTRUCTION RULE** |
| Live scoring-news drift (WR-2030-11) | NBA 2-min drift (paper) | continuation after shock | fade scoring side | no local in-game quotes | **DATA GATE live** |
| Polymarket sharp copies: Giants +6.5 / Lions ML (live, Dec 28) | 5 sharps avg 0.459; 4 sharps avg 0.89 | live positions, no graded record | Lions −6.5 / fade Giants | live only, survivorship-biased | **LIVE OBSERVATION only** |

**"Barely hit" warning:** the strongest-looking numbers in this cycle are the most fragile: the NHL near-expiry `a=4.56` (trade prints, p=0.4→~0), the 5-leg parlay ratio 1.01 (a 1-cent rounding effect), the 5–10¢ longshot bias (competed to 0.38¢ before pick-off), the NBA 50–69¢ favorites gap (multiple-testing p 0.83), the NFL +10.9/−10.0 crew points (10-game samples, already NO EDGE), and the 52.5% MLB D/N unders (did not repeat in 2026). None of the complements is a free win: the opposite side sits at a longshot ask and pays the same exact fee, and maker complements pay fill adverse selection.

---

## 7. False-positive flags (do not trust these)

1. **"NHL systematically overpriced 10–17% edges; 5%+ edge signals = 100% win rate"** (`LuciferForge/polymarket-odds-scanner`, cycle 8) — obvious false positive: tiny sample, ESPN odds vs Polymarket, no fees, no walk-forward.
2. **"39% ROI parlay correlation"** (`cpsanzone/nba-player-projection-backtester`, cycle 5) — unverified, likely overfit; no real-ask execution.
3. **"77% accuracy" NCAAB March Madness bracket** (`seang1121`, cycle 8) — bracket accuracy, not a leg hit rate against market prices.
4. **NBA crew-chief O/U tendencies** (Malloy +10.9 / Lindsay −10.0, min 10 games) — already-tested family (FBQ-761, FBQ-085/298, GH-032) NO EDGE; small samples.
5. **NBA favorites 50–69¢** — post-hoc bin, multiple-testing p 0.83, de-vig/fee eats the gap.
6. **Kalshi longshot-seller claims** — edge decayed to 0.38¢ before a 0.5¢ adverse-selection cost; any maker claim needs `maker_fill_simulator.py`.
7. **Parlay/parlay-RFQ "edge" claims** — our own RFQ fill/fair median 0.640 and SLQ-007 −50.66% on 360 realized tickets; combo YES is the wrong side; Delphimarkets' single-ticker NHL 4-leg loss is a selection warning, not alpha.
8. **Naive "dropping odds" scanners** — r/algobetting 1yu2o2d (85,018 soccer matches, out of scope): naive % drops on longshots (open ≥6.50, naive ≥15%, de-vig ΔP <2.5pp) gave **7.0% win rate and −36.68% ROI** (N=961); use de-vig ΔP if anyone reuses line-move signals in core 6.
9. **Copy-trading sharp wallets** — r/Polymarket 224-wallet audit: 94 wallets hide $86M unrealized losses; 31/81 of 90%+ win-rate wallets fail open-exposure checks; the sharp monitor itself warns "survivorship-biased".
10. **Hidden-sharp self-reports** — several top candidates state "no edge" or admit leakage (JonJonz7, hrishikeshkochale, u/Obvious_Reflection99); u/mangoman40114's 88% bootstrap confidence with 42.8% straight-up is a selection/CLV claim, not a priced leg hit rate.
11. **Out-of-scope / hype items discarded:** politics (Political Leanings), BTC hourly microstructure, weather prediction-market FLB, Art of War/LLM-agent papers, SaaS "Parallax"/OpticOdds vendor profile, Scott Foster scandal news, removed post, tout SGP articles (BettingPros/Sports Betting Dime), "PolySwarm"/"CourtMotion"/NBA salary graph, Gamblers-Learn-from-Experience (behavior only), DraftKings scraper/explorer (ToS risk, tooling only).
12. **Reference-class caution:** `research/discovery/2026-12-28_discovery.md` flags that per-contract vs parent-event weighting can flip sign (+4.1¢ grouped vs −6.3¢ per contract; favorite-longshot bias absent in sports) — report ROI game-clustered, never flat per-leg only.

---

## 8. Multiple-testing / next-step notes (research only)

- **No new formal tests were run; no new BH family is opened here.** The only nominated screen is WR-2030-02 (parlay leg-count markup) on existing real-ask combo archive; pre-register leg-count × TTE × same/cross-game cells; BH over the full grid; require ≥15 ET dates, real asks, exact fee, game+date clustered CI; report the YES mirror and the combo-NO maker case only with `maker_fill_simulator.py`.
- **Do not re-test existing NO EDGE families:** TTE pregame buckets (DISC-011, FBQ-910), early listing (FBQ-902), referee crews (FBQ-761, FBQ-085/298, GH-032), NHL B2B (FBQ-916/918), sharp consensus/line signals (ER-15, FBQ sharp_line_signals), BUM proxy (FBQ-822), 90%+ prior shift (FBQ-913/914).
- **Data gates to close before the WATCH items can be tested:** in-game real Kalshi quote capture ≥15 ET dates (WR-2030-01/11); hockey crew penalty/assignment data (WR-2030-09); pitch-level Statcast geometry + original ABS calls + catcher framing for 2027 (WR-2030-10); NFL closing consensus/no-vig CLV for props (WR-2030-13); NFL weather data (WR-2030-14).
- **Compliance with the validation guardrails:** no synthetic-ask (`translated_main_fair`) ROI is quoted anywhere; no maker-ROI/EDGE claim is made; ET slate-date joins required in any future test (never `[:10]` on UTC); Dec 27–28 inputs are labeled live context only and were not used as evaluation data; the full F3 coverage gate (15+ ET dates, 23k+ legs) applies to any future test.
- **Podcast/video:** no new sports-betting podcast/video transcript since 0830. The video learner's only seed is an AI-agent talk; the Dec 26 podcast-alpha batches are already tested NO EDGE. The only video-format item in the fresh catalog is a soccer World Cup Polymarket post-mortem (out of scope).

---

## 9. Compliance statement

- No SQLite database, `-wal`/`-shm` file, `data/master.db`, `data/pm.db`, `data/snapshots.db`, or port 8787 was opened or queried.
- Only derived files on disk were read (markdown, JSON, JSONL, logs) plus public web pages via the search/read tools; no credential or environment value was read.
- No live model, recorder, placer, tracker, process, script, port, or production code was touched; nothing was restarted or killed.
- No bet, order, RFQ, or Dabble slip was created, accepted, or modified; no trading API was called; no external message was sent.
- No git commit, push, or tracked-report overwrite was made. Target `research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261228-2030.md` was checked with `git ls-files --error-unmatch` (not tracked) and was not present before writing.
- No heavy compute was run locally; only lightweight JSON/JSONL parsing and web fetches.
- Evidence used for evaluation claims is dated on or before 2026-12-26. Dec 27–28 crawler/monitor items are live context only. All items remain PENDING AUDIT / UNVERIFIED; nothing goes live without Blaine's explicit yes.

## Appendix A — Inputs read

- `research/alpha_scanner/ALPHA_DIGEST.md` (cycles 1–26, 73.8 KB, 20:57 PT)
- `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` (20:39 PT, 31 cycles)
- `research/alpha_scanner/hidden_sharp_candidates/` (index + 11 cards, CAND-HS-20261227-*)
- `research/alpha_scanner/candidates/CAND-20261228-*.md` (28 stubs, incl. cycles 3–25)
- `research/alpha_scanner/hidden_sharp_state.json`, `followup_queue.json`, `seen.jsonl` (metadata only)
- `research/sandbox_league/TOOL_SCOUT.md` (20:39 PT)
- `research/discovery/reddit_alpha/catalog.md`, `catalog_notes.md`, `posts.jsonl` (filtered)
- `research/discovery/sharp_traders/live_sharp_consensus.json`, `corpus/sharp_monitor_status.json`, `corpus/sharp_monitor_history.jsonl`, `2026-12-26_polymarket_sports_sharps_forensics.md`, `2026-12-26_polymarket_parlay_traders.md`
- `research/discovery/2026-12-28_discovery.md`, `2026-12-28_experiments.json`, `github_scout/2026-12-28.md`
- `research/freebuff_runs/MASTER_FINDINGS.md` (recent 2026-12-28 entries: FBQ-901/902/905/906/907/913/914/916/918, GH-031/032, FBQ-822)
- `research/freebuff_runs/00_FBQ-VIDEO_PODCAST_LEARNING_PIPELINE_summary.md`; `fbq741/742/744/745*` (headlines only)
- `research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261228-1515.md` (format + prior statuses)
- `research/freebuff_runs/logs/00_LLMR-web_research-20261228-08.log` (0830 baseline summary; report file absent)
- Public web: arXiv 2607.14430, 2606.07811; ScienceDirect S2214635026001218; Ampel & Buckman HICSS 2027; open-familyoffice CLV-NFL; therundown.io odds stats; betbetter.world NBA B2B; Frontiers NFL bye rest; fourthandvalue low-scoring factors; anarcap Kalshi longshots; GitHub damianabrol/kalshi-calibration-study, akilatrades/sports-market-maker, pranay123-stack/kalshi-rfq-market-maker-volume-optimizer, marcdebary/pythia; NBER Bartlett & O'Hara; SSRN Mace & Johnson; delphimarkets; researchtesseract; ingame.com.
