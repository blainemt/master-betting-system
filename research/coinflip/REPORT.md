# Coinflip research — coinflip_round_1

Evidence rendered 2026-11-05T09:12:33.433853+00:00.

**No 35–65c trigger is established as an 85–90% winner. No ticket qualifies.** The chronological native-contract holdout went 3,262/7,437 (43.9%, Wilson 95% 42.7%–45.0%). All 15 fixed trigger tests have BY-adjusted q=1 against the 85% target. This does not prove that short-lived mispricing never happens. It says our captures do not establish the proposed system.

We read 694,595 native Kalshi snapshots: NBA 365,935, NHL 196,776, NFL 131,884. 12,976 distinct contracts showed a 35–65c YES ask somewhere in the archive. The earlier-date discovery window contributed 2,549 first entries and the holdout 7,637; other contracts concern dates outside the evaluation window. Each trigger takes its first qualifying quote per native ticker, then attaches official public settlements. A winning outcome never chooses an entry. There are 200 holdout selections with missing, unresolved or scalar results; they remain visible but are excluded from binary hit rates. A fair-price settlement is not a YES win.

Discovery dates are before October 29; the holdout is October 29–November 4, Pacific game dates. These are chronological research partitions, not pristine independent confirmation: other runs already examined these games. The untouched test starts with this detector’s append-only paper log. No probabilities were refitted using these outcomes.

**Fixed trigger results, native YES contracts.** Frequency counts all selected contracts, including unresolved ones, per captured holdout slate night. These overlapping cohorts must not be added together. “Net scenario” assumes one contract at ask plus 2c adverse slippage and conservatively rounded taker fees; it is not actual earned ROI.

| Trigger | YES / binary settled | Rate, Wilson 95% | Distinct games | Contracts/night | Median ask | Net scenario |
|---|---:|---|---:|---:|---:|---:|
| All coinflip asks | 3262/7437 | 43.9%, 42.7%–45.0% | 115 | 1091.00 | 49.0% | -18.1% |
| Out news in preceding hour | 1493/3218 | 46.4%, 44.7%–48.1% | 53 | 470.00 | 48.0% | -12.5% |
| Lineup confirmation in preceding hour | 298/614 | 48.5%, 44.6%–52.5% | 9 | 89.29 | 49.0% | -9.0% |
| Prior-model star out in preceding hour | 146/293 | 49.8%, 44.1%–55.5% | 5 | 44.57 | 49.0% | -7.3% |
| Same-team teammate out in preceding hour | 847/1840 | 46.0%, 43.8%–48.3% | 53 | 270.14 | 49.0% | -13.7% |
| First 10 scheduled minutes (clock proxy) | 5/10 | 50.0%, 23.7%–76.3% | 3 | 1.43 | 47.5% | -5.1% |
| Exchange update at least 10 minutes old | 3224/7297 | 44.2%, 43.0%–45.3% | 115 | 1070.57 | 49.0% | -17.2% |
| Displayed ask size at most 5 | 1414/3183 | 44.4%, 42.7%–46.2% | 115 | 468.86 | 48.0% | -16.1% |
| First recorded pregame quote | 2063/4841 | 42.6%, 41.2%–44.0% | 114 | 709.43 | 48.0% | -19.3% |
| Previous-day team game in cached schedule | 546/1272 | 42.9%, 40.2%–45.7% | 20 | 189.86 | 48.0% | -19.1% |
| NHL | 540/1156 | 46.7%, 43.9%–49.6% | 48 | 166.14 | 46.0% | -9.6% |
| CBB | 0/0 | —, — | 0 | 0.00 | — | — |
| CFB | 0/0 | —, — | 0 | 0.00 | — | — |
| Exact-strike frozen model at least 85% | 0/1 | 0.0%, 0.0%–79.3% | 1 | 0.14 | 53.0% | -100.0% |
| Exact-strike frozen model at least 90% | 0/0 | —, — | 0 | 0.00 | — | — |

Quoted contracts share games and nested rungs. The whole-game bootstrap interval for the overall rate is 41.6%–46.2%. To avoid counting every rung as independent, the inference test selects the lexicographically first eligible contract per game before looking at its result. Overall this gives 57/114 (41.0%–59.0%). The JSON retains this game-level Wilson interval, game-cluster bootstrap interval, BH and BY q-values for every cell. We use one-sided exact binomial tests against both 65% and 85%; BY controls arbitrary dependence across the fixed 15-test family. Empty tests get p=1. No lower Wilson bound supports 85% in a sufficiently large independent-game sample.

At observed asks with fees, the overall hypothetical return is -14.9%; with 2c slippage -18.1%; with 5c slippage -22.4%. 7,598/7,637 selections show at least one contract at the ask. That is displayed size at capture, not a reserved fill. There is no fill-latency experiment, full depth history, or verified combo quote here, so no positive executable edge or capacity claim follows.

**What the triggers actually mean.** Out and lineup news uses first-seen recorder times, not necessarily the original announcement time. Some out transitions reflect official injury-report membership. A star means an earlier-game frozen NBA points forecast had mean at least 20; it is not a hindsight list of important players. The broad out-news rows do not prove a causal opponent advantage. Teammate-out uses an exact captured team match and excludes the absent player; it does not invent a usage bump. Rest uses the cached schedule and can miss prior games. An old exchange update does not prove a stale executable quote. Small ask size does not establish bad pricing. First captured quote is not necessarily the exchange’s opening price, and the archive does not observe sharp-money flow.

**Directed follow-up diagnostics.** These were added after seeing the primary results and cannot promote a rule. There are 5,242 native quote observations with an exact-strike two-sided Pinnacle capture no more than five minutes old; none has proportional no-vig YES probability at least 85%. No interpolation or book probability is passed off as our model. The stricter star-out opponent ML/spread test requires the selected opponent, a pre-news quote within an hour, and an unchanged ask after the out news; it found zero eligible contracts. It reads out-of-band prices too, so a move away and back does not count as unmoved. Expanding BY to include these two exploratory cells still yields q=1. Missing directional timing evidence is not a 0% hit-rate finding.

**Our-model disagreement.** The exact-strike pregame model at least 85% cohort has one binary holdout entry: `KXNFLRSHYDS-26NOV02CHISEA-SEAEWILSON23-20`, Emanuel Wilson 20+ rush yards, 53c ask versus the saved `nfl_rb_rush_yds_v2` estimate of 89.5%. It lost. There are no at-least-90% entries. No probability was reconstructed at a different rung or retrospectively upgraded after an injury. This tiny sample does not calibrate a model for coinflip mispricing.

All 321 parseable JSON captures under `research/live_snipe` were enumerated and hashed. They contain 2,164 coinflip-price appearances, 1,192 distinct native tickers and six with a saved model estimate at least 85%. These six went 1/6, Wilson 95% 3.0%–56.4%. They come from two games, so even six is not an independent-game sample. Some were unplaced candidate files; the saved “p” may be an old raw model estimate. None has both explicit quote and live-state observation timestamps. This is selected forensic evidence, not a tradable backtest.

| Saved live disagreement | Saved p | Saved price | Official result |
|---|---:|---:|---|
| `KXNBAAST-26NOV02PHXGSW-PHXDBROOKS3-4` | 89.7% | 44.0% | YES |
| `KXNBAPTS-26NOV02MIALAL-MIAKTHOMPSON11-20` | 96.0% | 45.0% | NO |
| `KXNBA3PT-26NOV02MIALAL-MIADMITCHELL2-5` | 90.3% | 51.0% | NO |
| `KXNBATOTAL-26NOV02MIALAL-262` | 95.7% | 51.0% | NO |
| `KXNBATOTAL-26NOV02MIALAL-260` | 97.6% | 51.0% | NO |
| `KXNBATOTAL-26NOV02PHXGSW-244` | 88.7% | 58.0% | NO |

**Live-state and other coverage limits.** The PBP archive has 9,992 reconstructed states, including 335 test games, with score, pace, foul and lineup information. Its cutoffs start at 12 minutes elapsed; there are zero first-10-minute states. The “first 10 scheduled minutes” cohort above has no verified clock, possession, fouls or pace and must remain a timing proxy. Existing PBP safe-rung tests do show high hit rates—for example 211/229 points and 160/165 rebounds—but lack synchronized Kalshi prices. A safely predictable rung is not evidence that it was available at 50c. Historical replay labels/final box scores are never used as current detector inputs.

All 26,522 `game_lines.db` rows were consumed for coverage and historical-book diagnostics. Opening home moneylines in the 35–65% book-implied band hit 26/57 NBA, 28/53 NFL and 37/77 NHL in the 2026 source data. None has a synchronized native Kalshi entry; retrospective opening/closing timestamps are often unverified. The older NFL book comparison is 1,172/2,403, Wilson 46.8–50.8%. These do not establish opening-line or rest arbitrage. `master.db` supplies additional game-line asks: its holdout finals-only proxy went 1,727/3,997 with a -21.3% 2c/fee scenario. Those rows lack native ticker/depth proof and are kept outside the primary test. Actual contract rules, pushes, postponed games and fair-price settlements could differ from this finals proxy.

The recorder has 2,666 news events, 44,776 injury snapshots, 17,344 lineup rows, and source-specific line/news-lag captures. `source_inventory.json` and `supplement.json` retain source counts and movement coverage. News-lag tables measure observed book response, not actual fills or outcomes. The master news log often lacks a unique event link, so it is inventoried rather than force-joined to a game.

NHL has actual native price history and the table above is unfavorable to this thesis. CBB and CFB have no historical native ladder rows in these source databases, although the public current-market scan includes both. Their 85% coinflip hit rate, frequency and net return are unmeasured. We do not borrow NBA accuracy or claim that loose pricing is proven. The same limitation applies to unsupported prop families and missing team-total contracts.

Last trades are kept separate: 9,793 contracts show a last trade in the band, including 602 that never show a band ask in the original extract. Holdout first-last-trade observations hit 1,663/3,402 NBA, 387/756 NHL and 346/777 NFL. A last trade can stay at 50c after the ask has moved and is not an executable entry.

**Paper detector and ticket builder.** `detect.py` performs public market GETs with pagination for NBA, NHL, NFL, CBB and CFB, including game moneylines, spreads and totals alongside props. Independent series requests run in four threads; pagination within a series stays sequential. It fetches current public scoreboards, live NBA PBP when available, and reads local news/frozen forecasts. It maps exact date, matchup and threshold, rejects missing or ambiguous mapping, and never substitutes market price for our probability. Current frozen NFL game-model outputs are retained in `game_forecasts.json` as 199 exact-contract predictions, max p=63.8%. They came from the existing read-only serving adapter; rebuilding team panels inside the scanner took too long, so the final scanner consumes these timestamped outputs instead. Supply refreshed outputs with `--game-forecasts` as needed.

Every model flag at least 85%, whether admitted or rejected, is appended to `research/paper_trading/coinflip_log.jsonl`, with native ticker, model and input provenance, news, quote/state times, depth, price, stressed fees and rejection reasons. Empty scans are also recorded, so silence is distinguishable from a stopped detector. HTTP server dates/cache age, clock/quote skew, pregame timing, model age relative to news and the evidence policy are checked. Fresh NBA PBP can produce research probabilities through the existing state model, but missing current role priors remains a rejection. There is no supported first-minutes spread/possession model, NHL live model or automatic injury usage adjustment. Missing evidence produces an abstention.

Qualification requires independent-game n at least 100, lower Wilson bound at least 85%, BY q at most .05, positive 5c/fee stress and valid quote/state/model identity. `policy.json` certifies no triggers. `grade.py` appends official public settlement records without rewriting flags; it separates rejected research flags from qualified flags and takes the first forward observation per contract.

The latest retained scan ran from 2026-11-05T08:20:08.881160+00:00 to 2026-11-05T08:20:23.553092+00:00, scanned 10,484 markets, exactly mapped 842 coinflip contracts, and produced 0 at-least-85% model flags and 0 qualified legs. Feed errors: 0. The full capture retains unmapped counts and errors. Future markets outside the scoreboard slate and college abbreviation mismatches are not silently assumed to match. No NBA/NHL game was in progress during these overnight scans. This does not measure daytime opportunity frequency.

`parlay.py` rechecks freshness and qualification, keeps one leg per canonical game across all series, and builds 4–10-leg paper scenarios in the `prod_ask` / `joint_model` / `legs` format read by `place_ab.py`. Every output has `paper_only=true`, `order_ready=false` and no execution quote. The default requires at least 250x after a specified maker-retention/fee scenario. No qualifying legs means no `chosen_*.json` ticket; `current_tickets_verified/build_summary.json` records the abstention. Neither the placement script nor any RFQ or order code is imported or called.

One leg per game removes same-game duplication but does not prove independence. Tickets report the conditional product, the Frechet dependence lower bound, and a shared 8-percentage-point probability-error stress. Ticket alternatives can overlap; their chance of at least one cash is not computed as independent. A separate portfolio/exposure study would be required before treating them as a diversified book.

| Example, every leg 50c | Posted multiplier | Joint if each leg 85% | Joint if each leg 90% |
|---|---:|---:|---:|
| 4 legs | 16x | 52.2% | 65.6% |
| 6 legs | 64x | 37.7% | 53.1% |
| 8 legs | 256x | 27.2% | 43.0% |
| 10 legs | 1024x | 19.7% | 34.9% |

A 10-leg ticket at 90% per leg hits only 34.9% under independence. At 85% per leg it hits 19.7%. For ten 50c legs, 80% maker payout retention reduces 1,024x posted to 819.2x before fees. At the default 100-contract fee scenario it becomes 757.2x. These are hypothetical economics; without an actual combination quote they are not promised prices.

The fee stress uses coefficient .07 and rounds fees upward at the order quantity to whole cents, following the published fee-table convention conservatively. The July schedule also describes centicent precision and series multipliers; actual rounding, series fees and the actual combo fill must replace this stress assumption before any monetary claim. Sources: [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), [market API](https://docs.kalshi.com/api-reference/market/get-markets), [orderbook semantics](https://docs.kalshi.com/getting_started/orderbook_responses). The orderbook supplies YES/NO bids; a YES ask is the complement of the best NO bid, not a last trade.

**Reproduce and continue.** All commands below are paper/read-only against source data. The detector is a one-shot command; no service was installed or restarted. Run it repeatedly through an existing scheduler if desired. Do not lower the evidence gate to manufacture tickets.

```bash
python3 research/coinflip/analyze.py --reuse-extract
python3 research/coinflip/supplement.py
python3 research/coinflip/directed.py
python3 research/coinflip/detect.py --output research/coinflip/scan_NEW.json
python3 research/coinflip/parlay.py --flags research/coinflip/scan_NEW.json --output-dir research/coinflip/tickets_NEW
python3 research/coinflip/grade.py --output research/coinflip/forward_grade_NEW.json
python3 -m pytest -q research/coinflip/test_coinflip.py
```

To refresh historical official settlements, add `--refresh-settlements` to the analysis command. To re-extract the growing source stores, omit `--reuse-extract`; that creates a different research snapshot. Retained quote extracts and request hashes preserve this run. Game-model input rows require `ticker`, `event_id`, `market`, `selection`, `line`, `prob`, `source="our_model"`, `model_at`, `features_asof` and `model_version`; dates/times must have timezones. Pregame prop probabilities are exact-line frozen forecasts from `master.db`. No missing model input is guessed.

Validation: the focused tests cover scalar settlement, Wilson/FDR, fee rounding, public endpoint restrictions, stale/future quotes, missing depth, news invalidation, evidence gating, exact game/strike mapping, one-game ticket construction and payout/dependence arithmetic. Public scans and the builder’s zero-ticket path were run. Source SQLite handles are query-only. No real bets, RFQs, account actions, pushes, deletions, frozen-list edits, `data/real_bets` edits, :8787 restart or recorder restart were performed. The local commit is restricted to `research/coinflip` and its new paper ledger.
