# Polymarket Sports Sharp-Trader Forensics — Dec 26, 2026

Generated 2026-12-26 05:35 PT by `harvest_polymarket_sports_traders.py` + `build_sharp_report.py` (local Python, zero LLM tokens). Read-only public data; no DB touched; no live wiring.

## Data source notes
- Polymarket **Data API v1 is retired** (`/v1/leaderboard`, `/trades`, `/positions`, `/closed-positions` and `lb-api.polymarket.com` return HTTP 410). Harvest uses **Data API v2**: `/v2/leaderboard`, `/v2/positions?status=CLOSED|OPEN`, `/v2/activity?type=TRADE`, `/v2/user-stats`.
- Settled book = `CLOSED` positions **plus** settled-but-unredeemed `REDEEMABLE` rows returned under `status=OPEN`. Using `CLOSED` alone would drop most losing positions (losers are usually never redeemed) and inflate win rates.
- Leaderboard `volume` is in shares; ROI here = settled sports position PnL / settled entry cost (avg_price × total_size).
- HTTP: {'requests': 1992}.

## Coverage
- Sports leaderboards pulled: ALL / MONTH / WEEK × PNL / VOLUME, top 250 rows each → **1056 unique wallets**, **836 profitable** on ≥1 board; universe kept (best rank) = **500**.
- Deep-analyzed (closed + open/redeemable positions + up to 3,000 recent trades + profile stats): **250** wallets, ranked by all-time sports PnL.
- Wallets whose position history exceeded the 5,000-row/status cap (metrics on most-recent slice): 73.

## Archetypes (sharps vs lucky whales)

| Archetype | Traders | Median settled sports markets | Median win rate (market) | Median settled ROI | Median top-1 share of gross wins | Median top-3 share | Median all-time sports PnL |
|---|---:|---:|---:|---:|---:|---:|---:|
| repeatable_sharp | 140 | 1338 | 52.1% | 4.7% | 4.1% | 10.7% | $1.10M |
| semi_concentrated | 81 | 1499 | 45.8% | -1.9% | 5.5% | 10.9% | $528.8k |
| lucky_or_concentrated_whale | 29 | 8 | 66.7% | 65.5% | 63.9% | 98.8% | $2.18M |

Definitions: `lucky_or_concentrated_whale` = <15 settled sports markets, or <30 with top-1 ≥50% of gross wins; `repeatable_sharp` = ≥30 markets, top-3 ≤50% of gross wins, settled sports PnL >0; rest = `semi_concentrated`.

Largest concentrated whales (high PnL, tiny market count):

| Handle | All-time sports PnL | Settled sports markets | Top-1 share of gross wins | Settled ROI |
|---|---:|---:|---:|---:|
| mintblade | $9.11M | 5 | 79.4% | 105.3% |
| fishalive | $9.00M | 2 | 52.2% | 210.1% |
| frostrizz | $8.80M | 5 | 65.4% | 62.5% |
| sparklingwater123 | $8.35M | 4 | 53.3% | 87.3% |
| GRIMDRIP | $7.51M | 2 | 65.4% | 123.3% |
| endlessFate | $7.25M | 9 | 31.6% | 52.5% |
| KeyTransporter | $5.71M | 14 | 29.6% | 45.7% |
| sainttroplay | $4.42M | 14 | 30.0% | 78.0% |

## How the repeatable sharps win

### Price buckets (entry = position avg_price; repeatable sharps only)

| Bucket | Positions | Entry cost | PnL | Pooled ROI | Median trader ROI | Traders ROI>0 | Median cost share |
|---|---:|---:|---:|---:|---:|---:|---:|
| <15c | 47817 | $41.81M | $23.15M | 55.4% | -14.0% | 51/113 | 0.5% |
| 15-35c | 54224 | $254.24M | $8.59M | 3.4% | 9.6% | 81/135 | 5.6% |
| 35-65c | 190570 | $2349.46M | $125.21M | 5.3% | 5.6% | 117/140 | 65.6% |
| 65-85c | 45424 | $669.52M | $41.23M | 6.2% | 6.6% | 110/134 | 15.5% |
| >85c | 53842 | $762.74M | -$17.50M | -2.3% | 2.3% | 75/112 | 4.0% |

Pooled <15c ROI is dominated by a handful of wallets; the median repeatable sharp loses on sub-15c longshots.

### Sport breakdown (repeatable sharps)

| Sport | Markets | Entry cost | PnL | Pooled ROI | Traders (≥10 mkts, ≥$5k cost) | Median trader ROI | Share traders ROI>0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Soccer | 119358 | $1217.48M | $65.06M | 5.3% | 113 | 5.0% | 83% |
| NBA | 71766 | $962.69M | $31.40M | 3.3% | 103 | 2.5% | 67% |
| NCAA | 30896 | $321.05M | $15.88M | 4.9% | 78 | 3.5% | 64% |
| NFL | 23475 | $460.83M | $33.70M | 7.3% | 88 | 4.4% | 73% |
| MLB | 17334 | $272.36M | $17.92M | 6.6% | 66 | 4.5% | 70% |
| Tennis | 16564 | $138.02M | $953.0k | 0.7% | 62 | 0.8% | 56% |
| Other/Unknown | 16500 | $74.68M | -$979.4k | -1.3% | 39 | 2.3% | 72% |
| NHL | 14484 | $253.31M | $6.30M | 2.5% | 73 | 1.8% | 59% |
| Esports | 9569 | $261.70M | $4.60M | 1.8% | 40 | 2.5% | 80% |
| UFC/MMA/Boxing | 3445 | $94.80M | $4.30M | 4.5% | 43 | 3.9% | 58% |
| Basketball (non-NBA) | 2376 | $2.82M | $37.5k | 1.3% | 16 | -0.9% | 50% |
| Golf/F1/Other | 1311 | $9.30M | $526.9k | 5.7% | 23 | 5.0% | 74% |
| Hockey (non-NHL) | 845 | $5.11M | $169.1k | 3.3% | 6 | -15.5% | 17% |
| Cricket | 289 | $3.62M | $790.6k | 21.9% | 8 | 1.5% | 62% |
| Combo/Parlay | 4 | $237 | $50 | 20.9% | 0 | n/a | n/a |

### Market type breakdown (repeatable sharps)

| Market type | Markets | Entry cost | PnL | Pooled ROI | Traders (≥10 mkts, ≥$5k cost) | Median trader ROI | Share traders ROI>0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Game ML | 127870 | $2844.21M | $117.11M | 4.1% | 138 | 4.6% | 86% |
| Total/BTTS | 92287 | $467.29M | $18.58M | 4.0% | 106 | 3.0% | 65% |
| Spread/Handicap | 65571 | $567.73M | $24.71M | 4.4% | 111 | 4.8% | 63% |
| Game Side/Derivative | 23632 | $77.09M | $7.66M | 9.9% | 66 | 7.5% | 73% |
| Season Future/Award | 14226 | $118.91M | $12.56M | 10.6% | 47 | 4.3% | 72% |
| Player Prop | 4630 | $2.54M | $64.2k | 2.5% | 16 | 2.9% | 62% |

### Trading style & timing (repeatable sharps)

| Style split | Traders | Median settled ROI | Median win rate | Median markets |
|---|---:|---:|---:|---:|
| Buy-and-hold (sell $ < 8%) | 106 | 4.7% | 52.3% | 1268 |
| Occasional seller (8–30%) | 21 | 4.3% | 51.9% | 869 |
| Active seller / early exit (≥30%) | 13 | 5.4% | 48.2% | 1508 |
| Both sides of market ≥25% | 28 | 2.6% | 51.9% | 3160 |
| Both sides <25% (directional) | 112 | 6.4% | 52.2% | 832 |
| Favorite buyer (avg entry ≥75c) | 11 | 1.5% | 66.6% | 2027 |
| Mid-price (35–75c avg entry) | 128 | 5.1% | 51.9% | 1130 |
| Heavy scaling (≥20 trades/market) | 68 | 7.3% | 52.7% | 430 |
| Few entries (<5 trades/market) | 25 | 4.3% | 50.8% | 4259 |

- Median sell ratio (USD) among repeatable sharps: **0.2%** → they overwhelmingly hold to settlement.
- When repeatable sharps do sell, 15457 sampled sells were at/above avg entry vs 10442 below (59.7% profit-taking).
- Median trades per market (recent-trade sample): 17.4; median cost-weighted entry 0.56; median hours from first entry to last position event 7.6h.
- Maker rebate > taker rebate for 76/140 repeatable sharps (profile-level, all categories).

## Verified shortlist — top 50 repeatable sports sharps

Candidates passing shortlist filters: 110. Full detail in `verified_sharp_wallets.json`.

| # | Handle | Wallet | All-time sports PnL | Mkts | Win rate | ROI | Top-3 share | Sport | Type | Style |
|---:|---|---|---:|---:|---:|---:|---:|---|---|---|
| 1 | GetsOnBase | `0x018d6c652ca2f1d428a1186faafcf03b537eac8a` | $1.39M | 68 | 61.8% | 62.3% | 27.0% | Soccer | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 2 | 0xb14d2301f9efb07805f82c7348c1f38721395b38 | `0xb14d2301f9efb07805f82c7348c1f38721395b38` | $298.7k | 199 | 54.8% | 35.5% | 15.9% | NBA | Total/BTTS | buy_and_hold_to_settlement, single_or_few_entries |
| 3 | definitelyNotBot | `0x99c4fb1f78881601075bc25b13c9af76bc5918e7` | $165.4k | 3360* | 49.7% | 33.1% | 28.6% | Soccer | Season Future/Award | both_sides_holder, buy_and_hold_to_settlement, scales_in, high_frequency |
| 4 | Po1yamory | `0x56280cd4cf8f902b3971338ddb04038e9dbfabbc` | $1.19M | 8868* | 40.0% | 26.6% | 9.8% | NBA | Spread/Handicap | buy_and_hold_to_settlement, single_or_few_entries, high_frequency |
| 5 | LuckyLoo | `0x52d93dcf81444f793dda7fedc370f7a35101fb1a` | $348.8k | 8918* | 49.7% | 21.5% | 5.7% | Soccer | Game ML | buy_and_hold_to_settlement, single_or_few_entries, high_frequency |
| 6 | 248188374 | `0x3de4543d599ffb09386aac2eab198a295511b032` | $979.8k | 130 | 46.9% | 37.2% | 25.6% | Soccer | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 7 | Hugewinner | `0xc8ec6d4cef5c5fe8409ef69303c37f05b678e8f1` | $1.13M | 341 | 29.0% | 30.6% | 26.8% | NBA | Game ML | active_seller_early_exit, single_or_few_entries |
| 8 | 0x5966Db1fE50763C9e3C014d756369BAd07E1F804-1777648534241 | `0x5966db1fe50763c9e3c014d756369bad07e1f804` | $3.46M | 192 | 58.3% | 27.7% | 20.6% | Soccer | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 9 | Supah9ga | `0x57cd939930fd119067ca9dc42b22b3e15708a0fb` | $1.94M | 659 | 52.0% | 22.0% | 11.5% | Soccer | Game ML | occasional_seller, heavy_scaling_or_mm |
| 10 | Venusian | `0x2559b5bae55fc693e15896e816aae2761d8eb2e3` | $697.7k | 8463* | 51.1% | 17.4% | 5.9% | Soccer | Total/BTTS | buy_and_hold_to_settlement, single_or_few_entries, high_frequency |
| 11 | 0x99F0d31fdced5B3A0e5Ee2867730A6644a6C9495-1779037126382 | `0x99f0d31fdced5b3a0e5ee2867730a6644a6c9495` | $401.9k | 4836* | 48.7% | 18.1% | 11.9% | Soccer | Game Side/Derivative | buy_and_hold_to_settlement, scales_in, high_frequency |
| 12 | hot2trot | `0xb61b2079b95f6b7476fd3203e0274ffb93308a06` | $2.09M | 59 | 59.3% | 31.5% | 29.0% | Soccer | Total/BTTS | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 13 | WoofMaster | `0x916f7165c2c836aba22edb6453cdbb5f3ea253ba` | $1.02M | 72 | 55.6% | 28.8% | 26.5% | Soccer | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 14 | afghj2421 | `0xb91aeb5accc33a5f9a8615b8ed6b2d352e913987` | $1.57M | 138 | 60.9% | 20.0% | 8.6% | MLB | Total/BTTS | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 15 | 0x006cc834Cc092684F1B56626E23BEdB3835c16ea-1729683673397 | `0x006cc834cc092684f1b56626e23bedb3835c16ea` | $4.68M | 463 | 46.4% | 17.7% | 14.0% | Soccer | Spread/Handicap | buy_and_hold_to_settlement, scales_in |
| 16 | cnyek | `0x65018f9fc473f6e920b8929a375d39c26a461220` | $1.61M | 99 | 56.6% | 21.2% | 21.3% | Soccer | Game ML | occasional_seller, heavy_scaling_or_mm |
| 17 | COMEONDUDE | `0x054964a95e2cb3fc2105a62a1edf3da44979c052` | $1.05M | 258 | 52.3% | 15.8% | 9.0% | NFL | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 18 | Limousin | `0x32bb3f0f842da76d3c3bba7d6d76376334733c1a` | $324.9k | 8484* | 51.1% | 12.5% | 7.2% | Soccer | Game ML | buy_and_hold_to_settlement, single_or_few_entries, high_frequency |
| 19 | TimeTraveler | `0x51fd8f0358cc9e8a1ee5f87a0c7e3b07ed634272` | $110.8k | 6579* | 40.2% | 14.1% | 11.8% | NBA | Game ML | occasional_seller, scales_in, longshot_buyer, high_frequency |
| 20 | Allezpapa | `0xe549581668a5751c1972d3ad2d1991d900bd2d54` | $4.15M | 156 | 51.9% | 22.3% | 29.2% | Soccer | Season Future/Award | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 21 | ErnstBlofeld | `0x9b3dcd99eec7fe11602e6534e6302c0f318d7422` | $1.07M | 178 | 55.1% | 15.2% | 10.0% | NHL | Game ML | buy_and_hold_to_settlement, scales_in |
| 22 | chongchong37 | `0x2879ded7fe05df00eddbb2fba412a0d30964411a` | $114.1k | 472 | 51.3% | 10.6% | 6.2% | NBA | Spread/Handicap | buy_and_hold_to_settlement, scales_in |
| 23 | lo34567Taipe | `0xf195721ad850377c96cd634457c70cd9e8308057` | $1.13M | 59 | 54.2% | 19.3% | 22.1% | NHL | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 24 | primm | `0xd38b71f3e8ed1af71983e5c309eac3dfa9b35029` | $3.66M | 7050 | 48.0% | 10.1% | 4.3% | NFL | Game ML | buy_and_hold_to_settlement, single_or_few_entries |
| 25 | Ems123 | `0xb889590a2fab0c810584a660518c4c020325a430` | $960.8k | 179 | 60.9% | 14.0% | 11.3% | NFL | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 26 | juice-fruit | `0x5fdd66ffd0325d4e8d1d86fbec50caa31770a747` | $1.40M | 172 | 56.4% | 9.6% | 14.7% | NFL | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 27 | ilovecircle | `0xa9878e59934ab507f9039bcb917c1bae0451141d` | $2.13M | 1334 | 72.0% | 9.2% | 9.0% | NFL | Game ML | active_seller_early_exit, scales_in |
| 28 | tmoneeey | `0xa974826f82380f9bb3d5b9c722c50f82fb1aef79` | $112.4k | 820 | 39.3% | 7.6% | 12.7% | NHL | Spread/Handicap | occasional_seller, scales_in |
| 29 | soonand | `0xb4d250f58c26840e09723a83ce9c8149aa32ce99` | $118.5k | 4227* | 48.1% | 7.7% | 7.4% | NCAA | Game ML | buy_and_hold_to_settlement, scales_in, high_frequency |
| 30 | 0x6e82b93eb57b01a63027bd0c6d2f3f04934a752c | `0x6e82b93eb57b01a63027bd0c6d2f3f04934a752c` | $1.52M | 1483 | 55.2% | 8.5% | 5.7% | NBA | Total/BTTS | buy_and_hold_to_settlement, scales_in |
| 31 | frankfrankfrank | `0xea2b4224411e723499a803ce3f4758779fb31fc6` | $1.38M | 1652 | 55.3% | 8.7% | 8.9% | Soccer | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 32 | leegunner | `0xe542afd3881c4c330ba0ebbb603bb470b2ba0a37` | $370.1k | 6481* | 48.2% | 8.7% | 13.0% | Soccer | Season Future/Award | active_seller_early_exit, scales_in, high_frequency |
| 33 | ax2026 | `0xaa6c296af0ceea224b56fb7ee1e9cab1ccabe2d0` | $379.9k | 3125 | 52.3% | 8.1% | 18.9% | Soccer | Game ML | buy_and_hold_to_settlement, single_or_few_entries |
| 34 | cozyfnf | `0x1ff26f9f8a048d4f6fb2e4283f32f6ca64d2dbbd` | $1.36M | 132 | 55.3% | 11.0% | 14.7% | NFL | Game ML | active_seller_early_exit, heavy_scaling_or_mm |
| 35 | 0x75dd80d38fa3c36c4b55836eb8cdfbde35f8b19 | `0x65e4246d770fd503ea97caa47e84db7fb5aba3bd` | $1.48M | 109 | 45.0% | 11.6% | 18.8% | MLB | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 36 | kch123 | `0x6a72f61820b26b1fe4d956e17b6dc2a1ea3033ee` | $11.45M | 2612 | 54.5% | 7.6% | 4.1% | NCAA | Spread/Handicap | both_sides_holder, buy_and_hold_to_settlement, heavy_scaling_or_mm, high_frequency |
| 37 | gmpm | `0x14964aefa2cd7caff7878b3820a690a03c5aa429` | $3.54M | 844 | 55.2% | 8.3% | 12.2% | NFL | Game ML | both_sides_holder, buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 38 | WTSA | `0x04d5524a0a5af2eca6e39e03defc261d42fe66d8` | $937.5k | 199 | 52.3% | 9.9% | 13.8% | Soccer | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 39 | 0xE30E74595517de48f1FB19f4553dd3d9F1E96B87-1772612985000 | `0xe30e74595517de48f1fb19f4553dd3d9f1e96b87` | $1.13M | 121 | 56.2% | 11.5% | 27.4% | Tennis | Game ML | occasional_seller, heavy_scaling_or_mm |
| 40 | ndb1 | `0xfea31bc088000ff909be1dfd8d0e3f2c7ef2d227` | $3.81M | 2966 | 62.5% | 6.3% | 14.2% | Soccer | Season Future/Award | buy_and_hold_to_settlement, scales_in |
| 41 | 0x9982F8D01f0b1A746d4e9b50Bd-c8c5C5Ff268a5 | `0x7ee1b64be7016b0b0234ab6cabcaa689fd18dae8` | $1.19M | 65 | 56.9% | 11.6% | 24.0% | MLB | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 42 | VirIntrepidus | `0x45185b026c729f2caf1b01f6230db5d22e81db24` | $760.2k | 238 | 53.4% | 8.0% | 22.5% | NBA | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 43 | LightParadox | `0x051adea0d16c85df8a8a9c7e400e0655905d1db9` | $531.0k | 8501* | 50.8% | 4.7% | 4.1% | Soccer | Spread/Handicap | buy_and_hold_to_settlement, single_or_few_entries, high_frequency |
| 44 | Gucky-45 | `0xe613b515bd46b1585a8b137a4d291d9b80bd540e` | $93.4k | 2832 | 29.5% | 6.5% | 22.8% | Soccer | Season Future/Award | active_seller_early_exit, heavy_scaling_or_mm, high_frequency |
| 45 | Mikal25 | `0xe5b70fd855af9258d9463992e4f1ed7987905ee3` | $652.5k | 470 | 43.6% | 5.9% | 11.2% | NFL | Game ML | buy_and_hold_to_settlement, heavy_scaling_or_mm |
| 46 | Kyn008 | `0xd29312e2446a746bbd94408e1c475f1ec6d7d683` | $735.1k | 1220 | 48.6% | 4.4% | 13.3% | Soccer | Game ML | buy_and_hold_to_settlement, scales_in |
| 47 | Mentallyillgambld | `0x2b3ff45c91540e46fae1e0c72f61f4b049453446` | $1.38M | 155 | 61.9% | 8.7% | 24.5% | NCAA | Spread/Handicap | occasional_seller, heavy_scaling_or_mm |
| 48 | gambamaster | `0x9ee8bbc36d378af72e5f6b8e2ea2eb67c05a89de` | $1.02M | 155 | 40.0% | 7.8% | 33.9% | Soccer | Game ML | occasional_seller, heavy_scaling_or_mm |
| 49 | PinoPlast | `0x08a0669cbac171dd04a05e8afcdc1af34a6ed057` | $107.3k | 524 | 47.3% | 4.9% | 9.2% | Soccer | Game ML | buy_and_hold_to_settlement, single_or_few_entries |
| 50 | MadridTime | `0xbb6418f9db6d1c765965dc4c9d48cd5b4d2bdb86` | $280.8k | 8432* | 50.7% | 3.3% | 4.9% | Soccer | Game ML | buy_and_hold_to_settlement, single_or_few_entries, high_frequency |

\* = position history truncated at cap; metrics computed on most-recent slice.

## Kalshi public leaderboard

- `https://kalshi.com/social/leaderboard`: plain HTTP returned **429 Vercel Security Checkpoint**. One Firecrawl scrape loaded the page but it shows **“Unlock the leaderboard — available to verified Kalshi users. Sign up or log in”**. No public trader rows are readable without a logged-in Kalshi account, so no Kalshi leaderboard data was harvested.

## Caveats
- Survivorship: wallets are drawn from leaderboards, so ROI is conditional on having won.
- Sport/market-type labels are slug/title heuristics (~4% of positions remain Other/Unknown, mostly non-sport 'will-' markets and niche leagues).
- Trade style uses up to the 3,000 most recent TRADE activity rows per wallet.
- Combo/parlay specialists (e.g. MumiaTriste) hold combo positions not served by `/v2/positions`; they show 0 single-market positions.

## Live sharp-consensus monitor

`monitor_sharp_trades.py` (`--once`, `--status`, optional `--loop --interval`) tracks the 50 shortlisted wallets' live open sports positions and last-24h trades, and writes `live_sharp_consensus.json` (gitignored, ~2.3 MB) with per-market/side: distinct sharps holding, sharp entry notional, avg entry, current price, and 24h sharp buys/sells. Dust positions (<$100 entry cost) are ignored; a sharp holding both sides counts only on its larger side when the net is ≥$100.

`--once` verification (Dec 26, 2026 05:35 PT): 50 wallets, 0 errors, 123 requests, 19.2 s; 22 wallets had live sports positions; 1,113 live positions kept (2,262 dust and 175 hedged both-sides excluded); 1,978 markets touched; 160 markets with ≥2 sharps on the same side. Examples: 6 sharps on **Under** Everton vs Sunderland O/U 2.5 (0 opposing, avg entry 54.8¢, $16.0k); 4 sharps on **Under** Aston Villa vs Leeds O/U 3.5 (0 opposing, avg 47.5¢, $52.7k); 4 sharps on **No** "Will Manchester City win on 2026-12-26?" (0 opposing, avg 50.7¢, $9.4k); 5 sharps on **No** "Will Aston Villa win" vs 3 on Yes ($126.8k).

## Next-step live edges for Kalshi (research proposals, not wired)

1. **Sharp-wallet consensus signal.** Poll `monitor_sharp_trades.py` every few minutes; when ≥3 verified sharps hold the same side with 0–1 opposing and combined notional is meaningful, compare the Polymarket avg entry / current price with the matching Kalshi market or alt rung. Flag only when Kalshi is cheaper than the sharps' price by more than fees. Backtest by logging snapshots (`corpus/sharp_monitor_history.jsonl`) and grading after settlement before any use.
2. **Poison-leg anti-shark filter.** For each candidate Kalshi ladder leg, check whether ≥2–3 verified sharps hold the opposite side (or sold our side in the last 24h). Downgrade or drop that leg. Needs a Polymarket↔Kalshi market matcher (team names + date + market type + line).
3. **Exit-timing lessons for CLA-005.** Repeatable sharps' median sell ratio is ~0.2% of USD flow: they overwhelmingly hold to settlement, and 59.7% of the sells they do make are at/above entry (profit-taking, not panic). Heavy-favorite entries (>85¢) lost money in aggregate (−2.3% pooled ROI), so a cash-out rule should not treat "price near certainty" as safe, and should not copy early exits from sharps because sharps rarely exit. Supports keeping auto cash-out locked and biased toward HOLD.
4. **Price-bucket prior.** Median repeatable sharp ROI by entry bucket: <15¢ −14.0%, 15–35¢ +9.6%, 35–65¢ +5.6%, 65–85¢ +6.6%, >85¢ +2.3%. Longshot YES legs under 15¢ are where even sharps lose most often; candidate penalty for sub-15¢ ladder legs, test out-of-sample first.
5. **Sport/market priors.** Among repeatable sharps, strongest median trader ROI: game derivatives (draw / halftime / exact score) +7.5%, spreads +4.8%, game ML +4.6%; by sport soccer +5.0%, MLB +4.5%, NFL +4.4%, NCAA +3.5%, NBA +2.5%, NHL +1.8%, tennis +0.8%.
