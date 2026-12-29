# Market Scout Sweep 1 — Preregistration

**Written:** Tuesday, December 1, 2026, 2:58 AM PT (America/Los_Angeles), *before any outcome, hit-rate, P&L, or fill-fee analysis for this sweep.*  
**Author:** Kalshi Market Scout  
**Scope:** First sweep. Structural Kalshi mispricings only (market microstructure, fees, book-to-Kalshi gaps, RFQ maker behavior, liquidity, time-to-tip drift). Not a model-calibration study.  
**Metric (single primary):** net edge after Kalshi fees.  
**Hard limits:** no bets, no deposits/withdrawals, no external sends, no writes to live DBs or protected processes. Data reads use copies under `/workspace/scratch/market_scout_2026-12-01` or SQLite `mode=ro`. Heavy scans of live `master.db` / `snapshots.db` / `pm.db` are not run on the shared box; those get a Codex Manager job spec if extraction cannot be done with index-only or table-subset copies.

This file freezes hypotheses, data sources, metrics, buckets, sample thresholds, and confirmation rules. Findings that were not specified here are exploratory and cannot be called confirmed.

Prior context read before this prereg (orders, layout, risk report, schemas, official fee docs, JSONL *field inventories only*). `research/risk/RISK_REPORT.md` already states that 40+ leg alt parlays went 0-for-28 in its Sep 23–Nov 30, 2026 window. That is a *reason to test* H3c, not a result of this sweep. This sweep will re-count from source fills/settlements and will not treat the risk report’s tally as confirmed until it is independently reproduced.

---

## 1. Official fee formula (verified before outcomes)

Sources consulted on 2026-12-01, before outcome analysis:

- Kalshi fee schedule page: https://kalshi.com/fee-schedule  
- Kalshi fee schedule PDF (July 2026, “7.7.26 Update”): https://kalshi.com/docs/kalshi-fee-schedule.pdf  
- Fee rounding docs: https://docs.kalshi.com/getting_started/fee_rounding  
- Repo implementations: `engine/venue.py` (`kalshi_cost`), `models/lab/kalshi_alt.py` (`fee`), `docs/PREDICTION_MARKETS.md`

**Taker fee model (official July 7, 2026 schedule):**

```
fees = round_up(M × 0.07 × C × P × (1 − P))
```

- `P` = contract price in dollars (50¢ → 0.50)  
- `C` = number of contracts in the order  
- `M` = series fee multiplier (default 1 unless the schedule lists otherwise)  
- The PDF wording is: round up such that `fee + positionCost` is rounded to a **centicent** ($0.0001).  
- The same PDF’s 1-contract table shows a $0.50 contract fee of **$0.02** (raw 0.07×0.5×0.5 = 0.0175, which is a cent-level ceiling of the *fee*, not a centicent ceiling). The 100-contract table shows $1.75 at 50¢, which equals the unrounded formula exactly.  
- Fee-rounding documentation: trade fee is `ceil` of the model fee to $0.000001; a separate rounding fee then aligns the user’s balance to <redacted> (direct members) or $0.01 (non-direct / FCM). Net fee = trade fee + rounding fee − rebate, always ≥ 0.

**Repo one-contract helper** (`engine/venue.py`): `fee = ceil_to_cent(0.07 × P × (1−P))`, cost = P + fee. This matches the PDF’s *1-contract* table. It overstates the order-level fee when `C` is large if the official formula is applied once to the whole order and then rounded.

**Combos:** the fee-schedule page lists combos (excluding “uncorrelated NFL”) with taker multiplier 1 (same $0.07–$1.75 per 100 contracts range) and **maker fees at 50% of taker**. This sweep is taker-of-RFQ unless a fill is explicitly identified as maker. Uncorrelated-NFL combo exceptions will be marked unverified unless the schedule text for that exception is captured in the findings report.

**How fees will be applied in this sweep (frozen):**

1. If a real fill record has a fee field (`fees`, `fee`) and a cost/price/contracts that can be checked for internal consistency, **use the recorded fee**.  
2. Otherwise estimate taker fee at **order level**: `raw = M * 0.07 * C * P * (1-P)`, then compare two rounding conventions against any recorded fees of similar C and P, and use the convention that matches recorded fees. If no recorded fees exist for that comparison, report *both* the 1-contract-ceil-to-cent method (repo) and the order-level centicent method, and do not call an estimated-fee edge “confirmed.”  
3. Default `M = 1` for sports and standard combos. If a ticker’s series is on the non-standard list, use that M or mark the row excluded.  
4. Do not credit maker rebates.  
5. Net all-in cost for a YES taker = price paid + fee. Settlement of a winning YES contract is $1.00 per contract (ignore other payout conventions unless a fill/settlement record shows otherwise).

**Fee-drag tabulation (H0, mechanical):** for P in {0.01, 0.05, 0.10, …, 0.95, 0.99} and C in {1, 10, 100, 500}, report fee dollars, fee as % of price, and break-even hit rate `cost / 1.00`. This is a formula table, not a statistical claim.

---

## 2. Primary metric

For a settled YES taker position (one contract or a ticket of C contracts):

- `cost = price_paid + fee` (all-in dollars)  
- `payout = 1.00 * C` if the contract/ticket wins, else `0` (plus any documented void/partial rules; voids excluded from ROI denominator unless cash was kept at risk and not refunded)  
- `pnl = payout − cost`  
- **Net edge (ROI after fees)** = `sum(pnl) / sum(cost)`  
- Also report: n, total cost, total pnl, hit rate, fee-adjusted break-even (`mean(cost/C)` for contracts), hit rate minus break-even, and a 95% CI on ROI.

**Price used for “Kalshi price” when scoring a claim:**

- Real fill: the fill’s yes price (or the recorded all-in cost if price is missing but cost/contracts/fees exist).  
- No fill, market-level study: the executable **yes ask** at the preregistered snapshot rule below, never mid, never a model probability.

**Snapshot rule for market-level (non-fill) studies:** last pregame quote at least 2 minutes before `start_utc` / tip. If no such quote exists, the market is dropped for that study. Do not use in-game quotes for H1 or H2.

**Devig (H2 only):** two-way proportional (multiplicative) devig. For decimal (or American-converted) prices d1, d2 on the two sides: `q_i = 1/d_i`, `p_i = q_i / (q_i+q_j)`. Require both sides, both finite, both > 1.000 in decimal. If only one side exists, the row is unmatched and is not “devigged.” Do not use Shin or additive devig in the primary number; those may be shown as a sensitivity, labeled exploratory.

**Independence / correlation (H3):** “product of leg prices” means the product of executable yes-asks (or fill prices) of the legs, not model probabilities. Joint realized hit is the ticket result. Correlation overhit/underhit is `realized_ticket_hit_rate` vs `mean(product of realized-or-price leg probabilities)` as specified in H3c — model p is a secondary diagnostic only and cannot confirm a structural claim.

---

## 3. Price and sport buckets (frozen)

**Price buckets** (yes ask or fill yes price, in dollars):

| Bucket | Range |
|---|---|
| L1 longshot | [0.01, 0.20) |
| L2 | [0.20, 0.40) |
| mid | [0.40, 0.60) |
| F1 | [0.60, 0.80) |
| F2 | [0.80, 0.90) |
| F3 | [0.90, 0.95) |
| F4 chalk | [0.95, 0.99] |

**Sports:** NBA, NFL, NHL, NCAAF, NCAAB, other (grouped only if n is reported separately and then pooled).  
**Market types:** moneyline, spread (main), total (main), alt spread, alt total, team total, player prop (by family if n allows: points / reb / ast / threes / yards / rec / SOG / ATD / other).  
A market is “alt” when the line is not the main consensus line for that event and market family at the same snapshot (main = the line with the most books, ties broken by closest to 50/50). If main-line identity cannot be established, do not label it alt; call it “line (main unknown).”

---

## 4. Hypotheses (preregistered)

### H0 — Fee drag by price level (mechanical)

At mid prices, the taker fee is largest as a fraction of potential profit and as a lift in break-even. At 95¢+ chalk, the fee is small in dollars but large relative to residual edge (1−P). This is a formula identity, not a test. It is computed first so later net-edge numbers always use the same fee function.

### H1 — Fee-adjusted favorite-longshot bias on Kalshi

**Claim to test:** After fees, realized hit rate in high-price buckets (F2–F4) is below fee-adjusted break-even (favorites are expensive), and/or realized hit rate in L1–L2 is below or above break-even (longshot bias). Direction is not assumed to match the classical sportsbook FLB; both directions are allowed. The hypothesis is that *some* price buckets have net edge after fees that is structurally different from zero, by sport and by bucket, when betting the listed YES at the ask.

**Data:** settled Kalshi market quotes (yes ask under the snapshot rule) joined to settlement, or real YES fills with settlement. Preferred sources, in order: (a) `pm.db` `pm_markets.result` + last pregame `pm_prices.yes_ask` or `pm_alt_prices.yes_ask`; (b) `master.db` quotes where `book` is Kalshi (or equivalent) joined to `events` scores / `forecasts` actuals / `pick_log` settlements, only if a reliable join key exists; (c) real fills in `research/risk/raw/settlements.json` + `fills.json` and `data/real_kalshi_combos.jsonl` (these are selected tickets, not a market-wide sample — they may be used for fill-quality checks, not as the sole H1 confirmation).

**Unit of analysis:** one settled market-side (YES at the snapshot ask), clustered by event for CIs.  
**Primary number:** net ROI after fees, by sport × price bucket (and, if n allows, by market type).  
**Not allowed as confirmation:** model probability vs ask; mid-price studies; in-game prices.

### H2 — Kalshi vs devigged sportsbook / Pinnacle / Dabble gaps on alt spreads and totals

**Claim to test:** On matchable alt (and main) spreads and totals, Kalshi’s fee-adjusted yes ask differs from the contemporaneous devigged book probability by enough that buying Kalshi YES (or the cheaper side, specified below) has positive net edge after fees *and* that gap is confirmed by settlement, not just by the book line.

**Side rule (frozen):** at each matched snapshot, consider the Kalshi side whose ask is below the devigged book probability by at least the fee (i.e., `devig_p > cost`). If both sides clear that bar, take the side with larger `devig_p − cost`. If neither clears, the market has no executable book-gap trade for this hypothesis.

**Books, in preference order for the “sharp” line:** Pinnacle if present; else a pre-registered sharp proxy of (Pinnacle if found in `master.db` quotes, otherwise Circa / BookMaker / BetOnline if present, otherwise a multi-book vig-removed consensus of all books with both sides at that snapshot). DraftKings alone is *not* the sharp primary. Dabble is a separate comparator (Dabble pricing is not a two-way American book; use documented Dabble decimal / push rules, do not force the same devig).

**Known availability going into the sweep (schema/inventory only):**

- `data/odds_hist.db` has **player props only** (NBA, NFL, NHL), books include BetMGM, DraftKings, BetOnline, William Hill US, FanDuel, Bovada, BetRivers, PointsBet, Fanatics, Unibet, MyBookie, Barstool, WynnBET. **No Pinnacle, no Dabble, no Kalshi, no game lines.** Snapshot range 2023-09-08 to **2026-10-21** (stale relative to today).  
- `data/game_lines.db` has main moneyline / spread / total for NBA, NFL, NHL. Books/sources are **DraftKings and nflverse**, plus ESPN captures. **No Pinnacle, no Dabble, no Kalshi.** Useful as a DK / historical NFL close, not as a Pinnacle gap.  
- `master.db` `quotes` has a `book` column and is the only plausible place Pinnacle/Dabble/Kalshi game-line quotes might live. Presence will be checked *after* this file is written, via an extracted subset copy, not a live full-table scan. If Pinnacle is absent, H2 is reported as untestable vs Pinnacle and is run vs the sharp-proxy rule above, or marked untestable if no two-way book quotes can be time-matched to a Kalshi ask.

**Match key:** same event, market family, line (within 0.0 for totals/spreads; 0.5 allowed only if explicitly half-point and both sources use that line), side, and snapshot within 15 minutes (primary) or same pregame close window (sensitivity). Unmatched rows are dropped, not imputed.

**Primary number:** settled net ROI after fees on the book-gap side rule, by sport × (alt spread / alt total / main spread / main total). Quote-only gaps (no settlement) may be described as “price disagreement,” not as edge.

### H3 — Combo RFQ / maker quote behavior, safe legs, and the 40+ leg record

Three linked claims:

**H3a — Quote vs posted / product, by leg count.** Quoted YES price (or `quoted_mult = 1/best_yes` pre-fee, and all-in multiple after fee) departs systematically from the product of leg asks (`prod_ask` / posted multiple) as `n_legs` changes. Measure: `quoted_mult / posted_mult` and `allin_mult / posted_mult`, and `best_yes / prod_ask`, binned by n_legs: 2–9, 10–19, 20–29, 30–39, 40–49, 50+.

**H3b — Adding 90%+ “safe” legs.** In `safe_leg_requote_log.jsonl` records that quote a base ticket and variants that add legs, the maker’s quoted multiple increases by more or less than the fair factor `1 / added_leg_ask` (primary) and `1 / added_leg_model_p` (diagnostic only). A structural maker-misprice is: `quoted_mult_variant / quoted_mult_base` exceeds `1 / added_leg_ask` by enough that all-in EV improves after fees, *or* the reverse (makers underpay for added chalk). Unit: one base-vs-variant quote set on the same RFQ round.

**H3c — 40+ leg alt parlays (the 0-for-N question).** Independently recount settled tickets with n_legs ≥ 40 from live-derived sources (`research/risk/raw/settlements.json` + `fills.json`, cross-checked to `data/real_kalshi_combos.jsonl`, noting the risk report’s warning that jsonl is incomplete). Then decompose losses into mutually exclusive diagnostic buckets (a ticket may contribute evidence to more than one diagnostic, but the *primary* cause label is the first that applies):

1. **Maker price already implied a low joint:** `prod_ask` or posted implied probability already made the all-in multiple unfair before any correlation (all-in cost ≥ product of asks, or model-free: payout odds worse than prod of asks).  
2. **Maker markup:** fill yes price (or best quote) is materially worse than `prod_ask` (pre-registered threshold: fill_yes > prod_ask × 1.10, i.e. more than 10% worse than the product of asks).  
3. **Leg marginals miss the Kalshi ask:** among decided legs, hit rate is below the fee-adjusted ask (structural longshot/favorite or just bad legs). Report by leg type (prop floor, ATD NO, alt spread, alt total, ML, other).  
4. **Correlation / clustering:** even if each leg’s hit rate matches its ask, ticket hit rate is below the product of realized-frequency-or-ask independencies because misses cluster (same game, same player, same slate). Measure: compare observed all-hit rate to the product of *empirical* leg hit rates within sport-type, and report fraction of tickets that died on 1 vs 2+ legs when full leg resolutions exist.  
5. **Void-leg / settlement rules:** a void or cancelled leg changed payout or caused a full loss in a way the ticket construction did not account for. Document official combo void rules and every observed void.

H3c is not confirmed as “makers are the problem” or “correlation is the problem” unless the decomposition above, on the recounted tickets, attributes the shortfall primarily to (2) or (4) respectively, with the sample-size rules in §5. “0-for-N” alone does not distinguish these.

**Data:** `research/bankroll_scaling/safe_leg_requote_log.jsonl` (210 lines; field inventory already taken), `data/real_kalshi_combos.jsonl` (193 lines), `data/real_bets/*` legs files referenced by jsonl, `research/risk/raw/fills.json` and `settlements.json` (and `raw_live` as a freshness check). Jsonl is a cross-check only when it conflicts with the API pull.

### H4 — Time-to-tip price drift

**Claim to test:** Kalshi yes asks move in a systematic, tradable way as tip approaches (e.g., chalk shortens, or late fade), net of fees, on settled markets.

**Measure:** for markets with at least two pregame quotes, record yes ask at T-6h, T-3h, T-1h, T-30m, and last qualifying pregame snapshot (T-2m rule). Drift = later ask − earlier ask. Primary tradable test: a preregistered rule “buy YES at first quote in the window if later close is more than fee-worse / fee-better” is *not* used as a trading bot; the statistical claim is whether mean close-minus-early, by sport and bucket, exceeds fee-adjusted noise and whether buying the early ask and settling has different net ROI than buying the close.

**Data:** timestamped Kalshi asks in `pm_prices` / `pm_alt_prices`, or `master.db` quotes if Kalshi is present, or `snapshots.db` `kalshi_offer_capture` / `kalshi_ladder_snapshot` / `kalshi_alt_cache` *after copying a needed subset to scratch*. If those tables cannot be extracted without a heavy live scan, H4 is handed to Codex Manager and marked untested in this sweep.

**News-staleness add-on (exploratory unless n≥80 with a news timestamp join):** quotes that do not move within 15 minutes after a `news_log` / `news_lag` injury-or-lineup event on that team/player. Confirmed only if the stale ask is still executable and settlement ROI after fees is computed. Otherwise describe as untestable.

### H5 — Thin liquidity / wide spreads (descriptive, confirmation-optional)

If bid/ask exists, report spread and quoted size by sport, market type, and price bucket, and time-to-tip. A tradable claim (buy the ask in wide markets) is confirmed only under §5 and only with settlements. Quote-only width is descriptive.

---

## 5. Sample thresholds, CIs, and what counts as confirmed

**Confidence labels** (use these words only):

| Label | Rule |
|---|---|
| **High / confirmed** | Preregistered hypothesis, metric computed as specified, **n ≥ 200** settled market-sides (H1, H2, H4) or **n ≥ 40** settled tickets (H3c) or **n ≥ 40** base-vs-variant quote sets (H3b), 95% CI on net ROI after fees (or on the H3a/H3b quote-ratio minus 1, when the claim is about quotes not settlements) **excludes 0**, and the **same sign** holds in a chronological 50/50 split by event start (or by quote timestamp for H3a/b). Scored against real asks or real fills. |
| **Medium** | n ≥ 80 market-sides or n ≥ 20 tickets / quote-sets, and either (CI excludes 0 but the split is missing or disagrees in magnitude only) or (CI includes 0 but \|point ROI\| ≥ 3 percentage points and the split agrees in sign). |
| **Low** | Any smaller sample, or no settlement (quotes only) for a claim that needs edge, or fee was estimated and did not match recorded fees, or join quality is loose (15–60 min snapshot mismatch). |
| **Untestable** | Required fields, joins, books, or settlements are missing. State what is missing. Do not substitute a model or a mid. |

**CI method:** for ROI, bootstrap 95% interval resampling *events* (or tickets) 2,000 times, seed 20261201. If n_events < 15, do not report a CI as if it were stable; say “CI unstable, n_events < 15.”

**Multiple slices:** sport × bucket × market-type cuts are pre-allowed, but a slice cannot be “confirmed” unless it meets the table above *on its own n*. Do not hunt slices and then promote the winner.

**Real fills vs market-wide quotes:** a result that exists only on our selected tickets is labeled “on our fills, selected sample” and cannot be called a market-wide structural bias (H1/H2). It can confirm H3 (our RFQs and tickets are the population of interest).

**Negative results** are first-class. A hypothesis that fails the threshold is “not confirmed,” with the numbers.

---

## 6. What this sweep will not do

- Will not place, cancel, or size a bet.  
- Will not treat model edge as structural edge.  
- Will not invent Pinnacle or Dabble lines that are not in the data.  
- Will not run full-table scans or writes on live `master.db`, `snapshots.db`, `pm.db`, `odds_hist.db`.  
- Will not use Firecrawl beyond free/public doc fetches already done for the fee schedule.  
- Heavy remaining extraction (full Kalshi quote history from 14GB `master.db` or 31GB `snapshots.db`) is a Codex Manager handoff, not a shared-box job.

---

## 7. Planned artifacts

- This prereg file (frozen first).  
- Scripts under `research/market_scout/` (read-only inputs, write only under `research/market_scout/` and `/workspace/scratch/market_scout_2026-12-01`).  
- Findings: `research/market_scout/sweep1_findings_2026-12-01.md` with ranked testable findings, net edge after fees, n, confidence, caveats, untestable list, and handoff notes for Strategy Lab, Bet Placer, and Model Researcher.  
- Optional Codex job spec: `research/market_scout/codex_handoff_sweep1.md` if a heavy extract is required.  
- Commit with `git commit --only` on Market Scout files only. No push.

---

## 8. Analysis order after this file is committed to the working tree

1. Write fee-formula helper and verify it against the PDF table and against recorded fill fees (risk raw fills / combo jsonl fee fields).  
2. H3 from jsonl + risk raw (small files, no live DB). Recount 40+ leg tickets; decompose.  
3. H0 fee-drag table.  
4. Extract any needed subsets from copies/readonly of smaller DBs (`odds_hist.db` 218MB, `game_lines.db` 47MB) and from risk raw.  
5. H1/H2/H4 only on data that can be extracted without hammering live 14GB/31GB files; otherwise mark untested and write the Codex handoff.  
6. Write findings. No hypothesis changes retroactively; any extra cuts are exploratory.
