# Polymarket SPORTS parlay / combo traders — Dec 26, 2026

Scope: strictly sports. Source universe = the sports leaderboards already harvested at 5:20 AM PT today (`corpus/leaderboards_raw.json.gz`, category=SPORTS, 1,056 unique wallets) plus the 250 wallets with full trade/position history (`corpus/traders_raw.jsonl.gz`, `trader_metrics.json`). Public API checks: 49 HTTP requests total (cap ~50). No production DBs, recorder, or :8787 touched. Local commit only.

Scripts: `parlay/find_parlay_traders.py` (corpus scan + capped probe, writes `parlay/probe_raw.json`), `parlay/build_parlay_report.py` (offline, writes `parlay_traders.json`).

## 1. How Polymarket exposes sports combos (API reality)

- A Polymarket **Combo** is a parlay-style instrument on Protocol V2: 2–50 legs, one YES and one NO token. YES pays only if every leg wins; NO pays if any leg loses. Pricing is by RFQ (market makers quote within ~400 ms). Sources: Polymarket Combos docs / predictefy explainer (Oct 2026). Polymarket US documents a separate authenticated `/v1/combos` instrument API (`caoc-...` / `crossd-...` symbols).
- **Legs ARE visible, as text.** `GET https://data-api.polymarket.com/v2/activity?user=..&type=TRADE` returns combo fills with `is_combo: true` and a `title` that joins every leg's market title with ` AND `, e.g. `"Will Everton FC win on 2026-12-26? AND Will Brentford FC win on 2026-12-26? AND Will Tottenham Hotspur FC vs. AFC Bournemouth end in a draw? AND Will Brighton & Hove Albion FC win on 2026-12-26?"`. The row also carries the combo `condition_id`, `token_id`, `side`, `outcome` (Yes/No = which side of the combo), `price`, `size`, `usdc_size`, `timestamp`, `transaction_hash`.
- **What is NOT exposed:**
  - No structured per-leg array (leg condition IDs / leg sides). Leg identity is only the title text, and for totals / "A vs. B" moneylines the title does not say which side of that leg (Over vs Under, which team) the combo uses.
  - `slug` and `event_slug` are empty on combo rows.
  - `/v2/positions?status=CLOSED` and `status=OPEN` returned **0 rows** for the combo specialists (MumiaTriste, trinity1248), so per-combo realized PnL / win-loss is not available from positions. `/v2/trades?user=` returned 0 rows for them.
  - Gamma `/markets?condition_ids=<combo cid>` and `?clob_token_ids=<combo token>` returned 0 rows; CLOB `/book` for the combo token returned 404. Combo markets are not in the normal market catalog.
  - v1 `/trades`, `/positions`, `/closed-positions` returned **410 Gone**.
  - `combos-rfq-api.polymarket.com/v1/rfq/combo-markets` is public but lists combo-ELIGIBLE single leg markets, not anyone's combo positions.
- **Account-level combo PnL IS exposed:** `GET /v2/user-stats?user=..` → `all_time_pnl.realized_combo_pnl` separate from `realized_market_pnl`. This is the cleanest way to find combo traders. It is account-wide (not sport-filtered).
- **Leaderboard signature:** combo specialists show **volume = 0** on the sports leaderboard even with large PnL (leaderboard volume excludes combos). 112 of 1,056 sports-leaderboard wallets have zero volume; only MumiaTriste was in the analyzed 250.
- Detection caveat: combo `condition_id`s end in zeros, but so do many ordinary v2 markets (170,342 non-combo trades share that suffix). Use `is_combo` or `" AND "` in the title.

## 2. Top profitable SPORTS combo traders

| # | Handle | Wallet | Sports LB PnL | Realized combo PnL | Realized market PnL | Volume (USDC) | ROI on volume | Combo style (sampled fills) |
|---|---|---|---|---|---|---|---|---|
| 1 | MumiaTriste | 0x1109da04152c38666464f5adb5d7c55618810b2c | +$2,183,576 (#50 all-time sports PnL) | +$2,195,094 | +$231 | $46,010,103 | 4.75% | 3,000/3,000 sampled fills are combos; 100% BUY NO; 0 sells; median 3 legs; median price 75c; median fill $92; 2,704 distinct combos; active Sep 27 – Nov 3, 2026 (no fills since) |
| 2 | trinity1248 | 0x120640a1deffe6b53e291eba74acf1dbe8274528 | +$722,149 | +$745,441 | $0 | $42,132,820 | 1.71% | 500/500 latest fills combos; 96.1% of $ on NO, 3.9% YES; all BUY; median 3 legs; median price 76.5c; median fill $42; 460 distinct combos; active today Dec 26, 12:31–7:01 AM PT; mostly soccer |
| 3 | 38791873984189 | 0x0d2d845a6ff64e31e04a70afce8a573940767ff5 | +$357,856 | +$149,659 | +$69,991 | $208,787,058 | 0.17% | 68% of realized PnL from combos, but only 3 combo fills in latest 3,000 trades (BUY NO); 17.6% of settled positions non-sport |
| 4 | lightotunnel35 | 0xeecca68c6ba447d104fe8945aa143344dd858392 | +$147,827 | +$56,337 | +$22,258 | $3,202,367 | 4.62% | Buys combo YES (the parlay itself): 48 BUY YES / 11 SELL YES; mostly 2-leg NFL/CFB moneylines + spreads; median price 44.8c; median fill $3,879; Oct 17 – Dec 26 |
| 5 | CUTJALENHURTS | 0xf68a281980f8c13828e84e147e3822381d6e5b1b | +$786,094 | +$30,850 | +$1,572,686 | $126,689,583 | 0.62% | Combo side income (~2% of PnL) |
| 6 | sinasinner | 0x8a260ebadf8ef07e693dd1b0be120b3330dd73c3 | +$753,004 | +$18,745 | +$400,530 | $12,694,052 | 5.93% | Buys longshot combo YES: 24 fills, median 4 legs, median price 8.5c, median fill $2,871, NFL spreads/totals |
| 7 | 0x2c335066FE58fe9237c3d3Dc7b | 0x2c335066fe58fe9237c3d3dc7b275c2a034a0563 | +$4,871,224 | +$9,434 | +$8,107,122 | $950,710,605 | 0.51% | 38 combo fills, 91% of $ BUY NO at ~99c on 5–10 leg combos (near-certain NO) |
| 8 | gmpm2 | 0x67542c3219b37fd1610aad290676ff91cdbfe3bc | +$2,391,647 | +$5,392 | +$2,386,255 | $77,443,517 | 3.09% | 3 combo fills in sample |
| 9 | CandleHammerDrums | 0x7c1ee865a785de4c00ee90ed86a38489fb8bbab3 | +$2,329,019 | +$4,432 | +$2,321,561 | $50,232,301 | 4.64% | 35 combo fills, all BUY NO, median 2 legs, median 63c |

Positive combo PnL but NOT confirmed sports (excluded from the sports list): **curie** (0xd1ed12197b7dc22dede923727e9b714024dbd7cb, combo +$102,636, 62% of settled positions non-sport, 0 combo fills in sample), **0x66E7ce01…** (0x66e7ce01c6831b8a2503d09edd6167152ee68bcd, combo +$64,922, 33% non-sport, 0 combo fills in sample), **0x9b118664…** (+$5,272) and **one8tyfive** (+$881) have combo PnL but no combo fills in their latest samples.

Only two wallets are true combo specialists (≈100% of profit from combos): **MumiaTriste** and **trinity1248**. trinity1248 was missed by the earlier top-250 sharp study because zero-leaderboard-volume wallets fell outside the analyzed set.

### Combo losers (useful contrast)
- **Jsram** (0x83720820a8aa6c3f20ad71850e7a1a17d16c5223): sports LB +$1,651,435 overall, but **combo −$113,582**. 1,958 of 3,000 sampled fills are combos, 97.4% of combo $ on NO, median 3 legs — the same NO-combo style as the winners — yet median NO price only 63c (Mumia 75c, trinity 76.5c) and median fill $21. Buying combo NO is not automatically profitable; the price paid for NO matters.
- Other combo YES buyers lost: hbk1087 −$89,940, Latina −$61,965, tmoneeey −$61,021, jembolen −$40,815. In this sample the losing combo traders are mostly parlay BUYERS (YES), except Jsram.

### Legacy "Parlay" single markets (not combos)
Older Polymarket editorial markets titled "... Parlay" (e.g. "Big Game: 'Santa Clara Shootout' Parlay", "NBA: SGA Award Parlay") are ordinary single markets. Small positions: leegunner 16 (+$2,403), 11122 6 (+$3,978), geniusMC 8 (+$2,425). Not combo traders.

## 3. What we can learn

Observable:
- **The consistent combo winners sell parlays, they don't buy them.** MumiaTriste: 100% of 3,000 sampled fills are BUY NO on combos, zero sells (holds to settlement). trinity1248: 96% of combo $ on NO. Their profit is the other side of recreational parlay demand.
- **They buy NO at high prices but not extreme ones.** Mumia: 49.7% of sampled $ at >85c, 31.8% at 65–85c, 17.2% at 35–65c, median 75c. trinity: median 76.5c, 6+ leg combos are 57% of its sampled $ (93794.77 of 165752.57). Jsram, same NO style at median 63c, lost $113.6k on combos.
- **Many small tickets across thousands of distinct combos** (Mumia 2,704 distinct combos in 3,000 fills; trinity 460 in 500), median fill $92 / $42 — diversified, not concentrated.
- **Leg mix:** totals (O/U), moneylines, spreads, BTTS, draws, corners, tennis; Mumia and trinity lean soccer but cross sports and dates inside one combo.
- **Mumia stopped:** last fill Nov 3, 2026 05:26 AM PT (POLBOTS also reports 100% maker fills, i.e. resting quotes / RFQ quoting). trinity1248 is active today, so it is the live wallet to watch.
- ROI on volume is modest (Mumia 4.75%, trinity 1.71%), consistent with a spread/maker-style edge rather than big directional hits.

Not observable from public APIs:
- Per-combo win/loss and realized PnL (positions endpoints return nothing for combo wallets), so we cannot compute combo hit rate directly.
- Structured leg IDs and each leg's side; maker vs taker flag is not in the activity rows we pulled.
- Whether the NO buyer was the RFQ maker or requester.

Possible uses (research only, nothing wired live):
- Track trinity1248 combo NO fills via `/v2/activity` (`is_combo`) as a read on which multi-leg prices sharp combo sellers accept.
- Compare combo NO prices against the product of single-leg Kalshi/Polymarket prices to estimate the parlay premium recreational buyers pay.
- Treat heavy combo-YES (parlay-buying) flow as the losing side in this sample.

## 4. Limits
- Profiles are recent-fill samples (latest ≤3,000 corpus trades, or latest 500 activity rows), not full histories.
- Only the top 14 unanalyzed zero-leaderboard-volume wallets were checked via user-stats; smaller zero-volume wallets (≤ ~$11.8k PnL) were not checked.
- `realized_combo_pnl` is account-wide.
