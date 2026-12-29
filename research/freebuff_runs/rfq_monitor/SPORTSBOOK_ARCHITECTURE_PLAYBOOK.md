# Institutional "Ins & Outs of Sportsbooks" Playbook

**Study:** 00_FBQ-SPORTSBOOK_PRICING_ENGINE_REVERSE_ENG  
**Owners:** Kai (Execution, RFQ & Cash-Out) + Nadia (Intel/Scanner) + Devon (Alpha/Sim) + Maya (Audit)  
**Generated:** 2026-12-28 (UTC)  
**Status:** Research and monitoring only. Zero live bets, zero edits to live code, no trading APIs.

**Evidence labels used below**
- **[M]** = measured in this study from read-only local data (numbers in the companion JSON/MD outputs).
- **[B]** = industry/background knowledge about feed vendors and book operations. Treat as a map to verify, not as measured fact.
- **[H]** = hypothesis / experiment to run with our data before relying on it.

---

## 0. Executive summary

1. **Sharp originators lead; retail does not fully catch up at the same snapshot.** On 400 pregame moneyline shocks (≥2pp; 287 events; Dec-2026 book snapshots), originator books (Pinnacle, Circa, lowvig, Matchbook, Betfair exchange) had already repriced 97.7% of the shock at the first post-shock snapshot; US retail books had repriced only 73.7%, international retail 68.3%, Kalshi 57.9%. Only 52% of US retail quotes were fully (≥90%) repriced at that snapshot versus 76% for originators. Remainder mispricing vs post-shock consensus: 0.92pp originators, 1.63pp US retail, 1.99pp international retail, 1.50pp Kalshi. **[M: Target 3]**
2. **Books and Kalshi use simple parametric shortcuts for alt tails, and the real tails are fatter.** For Kalshi player props the best-fitting curve family is Poisson in 3,618 / 5,394 fitted groups (tail MAE 3.67pp); for sportsbook player props Poisson wins 21,812 / 42,523 groups (tail MAE 5.00pp); for sportsbook game totals NegBin wins 607 / 996 groups (tail MAE 7.95pp; Normal 10.47pp). Where real outcomes exist, the true high-probability tail hits more often than the implied tail price: sportsbook NBA/NHL player under-ceilings 85–90% realized 91.9% vs book-implied 87.6% (+4.30pp); 90–95% 96.3% vs 92.8% (+3.49pp); 95–98% 99.0% vs 96.5% (+2.46pp); over-floors 85–90% +1.55pp and 90–95% +2.28pp. Kalshi YES floors 85–90% +2.02pp over 18 dates; NO ceilings 98–100% +1.97pp. **[M: Target 1]**
3. **Kalshi RFQ pricing is driven by leg count, same-game correlation share, cross-sport share and leg price level — not by a separate `*PROT` tax.** In 245 real multi-leg fills (17 days), `y = log(fill price / product of real leg side asks)` regressed on: `log K` +0.627 (day-cluster p=0.0009), same-game pair share +1.797 (p=0.020), cross-sport pair share +0.642 (p=0.016), log mean leg ask −2.841 (p=0.008), PROT indicator +0.082 (p=0.45, n.s.). Median retention `exp(y)` was 0.993 at K=2–10, 1.394 at 11–25, 1.445 at 26–50, 1.511 at 51–80, 3.080 at 81+; per-leg ratio is ~1.01 in every K bucket. PROT tickets have higher raw drag (median retention 1.603 vs 1.398) because they are higher-K and higher-ask floors (mean K 57.2 vs 33.3; mean leg ask 0.898 vs 0.834). **[M: Target 2]**
4. **1Q/1H lines are near-constant fractions of full-game lines, not true period distributions.** Kalshi NBA 1Q total ≈ 0.252 × full-game total (SD 0.007; 100% within 2pp of 0.25), 1H total ≈ 0.502 × full (SD 0.014; 93.9% within 2pp of 0.50). OLS slopes are compressed (0.173 vs 0.25 for 1Q; 0.350 vs 0.50 for 1H), so the book applies a near-fixed ratio with only partial scaling to each game's full total. Actual 2026-27 NBA games show 1Q/full = 0.249 ± 0.033 and 1H/full = 0.500 ± 0.039 — 4.7×/2.8× wider dispersion than the book's ratio. Kalshi NHL 1P total is essentially fixed at 1.5 goals regardless of full total (slope 0.0, ratio 0.242 ± 0.019); 1P spread is fixed at 1.5. Period-market tail calibration shows fatter realized tails on NBA 1H totals and 1H team totals (e.g., 1HTOTAL 90–95% +1.58pp; 1HTEAMTOTAL YES floors 90–95% +2.88pp). **[M: Target 4]**
5. **The monitor makes drift visible in <1 second.** `rfq_monitor/pricing_drift_monitor.py` (stdlib only) recomputes RFQ slices from real receipts, reads the Target-1 alt and Target-3 lag compact JSONs, compares against a rolling median baseline and writes `PRICING_DRIFT_REPORT.md` with explicit thresholds and pod actions. **[M]**

> No ROI or EDGE claim is made anywhere in this playbook. All findings are descriptive pricing-engine reverse engineering. Any tradable claim must be separately gated taker/maker with real-vig asks, full F3 coverage, multiplicity control, and the empirical maker adverse-selection simulator.

---

## 1. Odds-feed supply chain: who prices what, and who copies whom

### 1.1 Engine map (verify with [B] tags; measured evidence in [M])

| Tier | Typical participants | Role | What we measured locally |
|---|---|---|---|
| **Sharp originators** | Pinnacle, Circa Sports, lowvig, Bookmaker, Matchbook/Betfair exchanges | Discover price; move first on news, injury, lineup, sharp money | Treated as originator consensus in Target 3. Capture 97.7% of ≥2pp shocks at first post-shock snapshot; 76.1% fully repriced; residual 0.92pp vs post-shock consensus. **[M]** |
| **Sharp followers** | BetOnline, BetAnySports, GTBets, BetUS, Everygame | Fast copy/derivative books, sometimes their own risk | Capture 87.6% at first snapshot; 64.3% fully repriced; residual 1.09pp. **[M]** |
| **US retail books** | DraftKings, FanDuel, BetMGM, Caesars/William Hill US, BetRivers, Fanatics, Bovada | Scale distribution; feed or hybrid risk engines; public shading | Capture 73.7%; 52.2% fully repriced; residual 1.63pp; mean first-move lag +5.3 min vs originator +2.6 min (snapshot-grid resolution ~30 min). **[M]** |
| **International retail books** | bet365-class, Unibet group, Betsson/NordicBet, LeoVegas, Winamax, etc. | Regional retail, often one central feed | Capture 68.3%; 49.8% fully repriced; residual 1.99pp; mean lag +9.7 min. **[M]** |
| **Kalshi orderbook / RFQ makers** | MVE RFQ market makers + central limit order book | Quote multi-leg combos, hold inventory/skew | Capture 57.9% at first post-shock snapshot; 47.0% fully repriced; residual 1.50pp; Kalshi timestamps fall between book snapshots, so median lag (−25.6 min on 63 matched NBA shocks) is a grid-offset artifact, not evidence of lead. **[M]** |
| **Dabble** | DFS-style fixed-multiplier parlay board | Fixed payout table up to 16 legs | No Dabble quote time series in allowed local snapshots; **data gap** for lag monitoring. **[M: gap]** |
| **Feed & pricing vendors** | Sportradar, Genius Sports, Kambi, Betgenius, Don Best/Sports Insights, Swish Analytics (props), Angstrom (SGPs), other white-label feeds | Supply odds, player props, SGP correlation models and risk limits to retail books | Not separately observable in our logs; infer shared engines from cross-book residual correlation and identical move timing. **[B]/[H]** |

### 1.2 How to infer shared pricing engines from our logs (actionable blueprint)

1. **Cross-book lead-lag clustering:** For every originator shock, compute each book's `capture_at_first_snapshot`, `full90` step delay and residual to post-shock consensus (already produced in Target 3). Books that share an engine will have near-identical capture curves and step delays across all shocks. Cluster books on this vector; new tight clusters are probable feed-sharing groups. **[H]**
2. **Cross-book alt-curve residual correlation:** For each book/event/player/market rung, compute de-vigged alt implied probability minus the best-fitting Poisson/NegBin shortcut (Target 1). Correlate residuals across books by market and rung bucket. Synchronized residual spikes = shared alt-line feed or same extrapolation formula. **[H; Target-1 method ready]**
3. **Shared blind spots:** If two books share the same props engine, they share the same tail bias. Our empirical result — realized 85–98% player under tails exceed book-implied tail probability by 1.2–4.3pp — is a candidate shared shortcut error. Verify per book (Target 1 `book_best_family` and residual tables) before treating it as exploitable. **[M]/[H]**
4. **Kalshi RFQ maker fingerprint:** Target 2 shows retention rises with K and same-game pair share at ~+1% geometric per-leg multiplier. Changes in these coefficients across dates/sports are maker-ecosystem drift; the monitor tracks median y/retention per K, PROT and correlation slice. **[M]**

### 1.3 Feed-chain operational rules

- **Do not assume retail books lag by “many minutes.”** In Dec-2026 snapshots, most US retail books reprice within the same ~30-min snapshot window as sharp originators; the lag is in **completeness** (partial adjustment, 52% full90) and **residual mispricing persistence** (~1.6pp), not in multi-hour staleness. Stale-quote snipers must target partial-adjustment residuals, not just “old” quotes.
- **Kalshi is not a lagging copy of the originator consensus at the snapshot level.** Its first-snapshot capture is 57.9% and residual 1.50pp; treat Kalshi as a separate microstructure with its own RFQ maker skew and inventory, and compare at exact timestamps when quote log provides sub-snapshot resolution.
- **Snapshot cadence is the limiting instrument.** Book snapshots are ~30-min median apart (p25 30m, p75 60m). Any claim of <30-min latency needs the dense quote_time_log/Kalshi orderbook or new logging; currently our lag numbers are grid-resolution bounds.

---

## 2. Risk-desk & liability mechanics

### 2.1 Shading toward public bias and tail shaping

**Where the book short-cuts the true distribution [M: Target 1 & 4]**

| Tail bucket | Sportsbook player over-floor realized − book | Sportsbook player under-ceiling realized − book | Kalshi props YES floor realized − book | Kalshi props NO ceiling realized − book |
|---|---:|---:|---:|---:|
| 80–85% | +0.73pp | +3.04pp | — | — |
| 85–90% | +1.55pp | +4.30pp | +2.02pp | +0.24pp |
| 90–95% | +2.28pp | +3.49pp | −0.64pp | +0.52pp |
| 95–98% | — | +2.46pp | +0.08pp | −0.31pp |
| 98–100% | — | +1.23pp | — | +1.97pp |

Interpretation: the realized high-probability tail is **fatter than the book's tail shortcut** for player-prop ceilings/floors (0.7–4.3pp). This is consistent with books using crude count-distribution extrapolation (Poisson/NegBin fitted near the main line) and/or shading/limiting the tail rather than fitting true player-specific variance. It is **not** an ROI claim: vig, real asks, and selection must be evaluated separately.

**Risk-desk implications**
- **Public-bias shading [B]/[H]:** retail books shade toward popular favorites, overs and star players; that pushes the main line and nearby rungs, while the deep alt tails are often priced with a parametric shortcut. Our Target-1 residuals show where that shortcut is systematically off.
- **Exposure caps on alt rungs [B]/[H]:** alt rungs at 85–95%+ de-vig probability are where books cap or refuse liability first, because the public can ladder many high-prob legs into a parlay. Expect limit reductions / quote delays / max-payout caps on the exact tail buckets where the model error is largest. If an alt rung suddenly widens or disappears, treat it as an exposure event, not a pricing opportunity.
- **Favorite/star overs vs unpopular unders [B]/[H]:** popular overs carry higher vig and get shaded up; unpopular unders and alt ceilings are where the tail residual is largest in our data (+3.5 to +4.3pp at 85–95% under ceilings). Pods should scan the under-side and alt ceilings for value only after real-ask and vig gating.

### 2.2 Kalshi RFQ market-maker inventory & skew

- **Observed price structure [M: Target 2]:** RFQ fill price rises above the product of real leg asks with leg count (`log K` β=+0.627) and same-game pair share (β=+1.797). Cross-sport pair share is also positive (β=+0.642), and lower mean leg ask produces a larger multiplicative drag (`log mean ask` β=−2.841). Per-leg ratio is stable at ~1.01 across K buckets, so the total drag compounds roughly geometrically with leg count: median retention 0.993 at 2–10 legs → 1.394 at 11–25 → 1.445 at 26–50 → 1.511 at 51–80 → 3.080 at 81+.
- **Inventory/skew before and during games [H]:** makers quote wider / demand more correlation premium when they expect inventory imbalance from many similar public tickets (e.g., 64-leg PROT star-floor stacks). The `*PROT` flag is **not** an extra conditional tax in our regression (is_prot β=+0.082, p=0.45); PROT tickets look expensive because they are long high-probability floor stacks (mean K 57.2, mean leg ask 0.898) whose product-of-asks is tiny and whose fill price includes correlation drag. Monitor the PROT vs non-PROT median retention spread for drift.
- **Realized check [M]:** among 203 settled matched fills, 3 hit (1.48%) vs mean fill price 2.99% (median 0.78%). This says fill prices on these selected longshot tickets were above realized frequency (maker premium / adverse selection); it is not an ROI claim because the sample is strategy-selected and mostly longshot.

### 2.3 Operational rulebook for pods

| Situation | What the desk is doing | What we should do |
|---|---|---|
| Alt tail at 85–95% suddenly widens | Limit cap / exposure trigger or engine update | Check monitor alt alert; do not chase stale quote; re-fit tail family; route to maker/limit orders only after real-ask gating |
| Sharp originator moves, retail quote only partially adjusts | Retail partial adjustment / feed lag | Sniper window exists only while residual vs post-shock consensus > threshold; Kalshi residual is 1.50pp vs originator 0.92pp — size small and verify fill |
| RFQ retention rises across K bucket without K change | Maker tightens correlation haircut / inventory skew | Reduce same-game share per ticket, split K, or renegotiate target multiple; monitor refresh alerts |
| PROT median retention diverges from non-PROT after controlling K/ask | Structural change in protected-pick pricing or mix | Re-check protected leg selection (floors vs mid), not just flag; adjust floor thresholds |
| Period line ratio drifts from ~0.25 / ~0.50 | Book changes period scaling model | Re-price 1Q/1H totals and spreads; true empirical SD is 3–4× wider than book ratio SD, so tail opportunities reappear |

---

## 3. Parlay & SGP margin architecture

### 3.1 Retail sportsbooks vs exchange/RFQ vs DFS fixed table

| Feature | Retail sportsbook SGP | Kalshi MVE RFQ | Dabble fixed-multiplier board |
|---|---|---|---|
| Price discovery | Correlation-adjusted SGP engine; heavy favorite/over shading | Maker quotes on full multi-leg ticket; real orderbook/RFQ | Fixed published payout table (all-in and hedge tables) |
| Leg limit | Usually modest (varies; often capped in app) | Very high K seen in receipts (up to 129 legs) | Max 16 legs; one stat per player; void reduces leg count (from `data/dabble_payouts.json`) |
| Margin location | Baked into leg prices + correlation haircut; high on popular overs/stars | Correlation drag rises with K, same-game share, cross-sport share, low leg ask; PROT floors are mix-driven | Fixed table overround is structural; correlated same-game combos can change multiplier shown in betslip (per Dabble help note in `data/dabble_payouts.json`) |
| Reference data | No public alt curve; infer from snapshot residual | Real receipts/fills + quote log; full F3 coverage gate | `data/dabble_payouts.json` all-in: 2=3x, 3=6x, 4=10x, 5=20x, 6=40x, 7=80x, 8=150x, 9=275x, 10=500x, 11=1000x, 12=1500x; hedge tables 13–16 legs |

**Where books bury vig [B]/[H] and what our data show [M]**
- **Popular overs / stars / big favorites:** books shade the main line and charge more on the public side; the deep alt tail then gets a parametric shortcut. In our Target-1 data, the book tail probability is below realized tail frequency on high-prob ceilings/floors, which is the mirror image of “over-charging public overs”: the unpopular under/alt side is where the residual lives.
- **Same-game correlation:** In Kalshi RFQ, same-game pair share has the largest standardized effect (+1.80 log retention per unit share). In retail SGP engines [B], same-game correlation is where the largest margin is hidden; cross-sport combos are usually priced closer to independent, consistent with our smaller but positive cross-sport coefficient (+0.64; note selection).
- **Leg-count compounding:** Kalshi retention doubles from K=11–25 (1.394) to 81+ (3.080); per-leg ratio only rises ~1%, but it compounds. Dabble's fixed table also steepens super-linearly (2→3→6→10→20→40→80→150→275→500→1000→1500 for 2..12 legs). Both structures punish long tickets via compounding; our data show the Kalshi RFQ drain is real and visible in receipts.
- **`*PROT` structure:** PROT is a **product mix marker** (high-prob floors, long tickets), not a separate pricing penalty. When evaluating PROT vs non-PROT EV, match K, leg ask level and same-game share first; otherwise you will attribute mix to the flag.

### 3.2 Actionable pricing rules for Kai/Devon

1. **Always compute independent product from real leg side asks** and report `retention = p_fill / prod_real_ask`; never use synthetic/zero-vig translated fair rows for ROI.
2. **Model expected retention by K and same-game share** using our regression/stratified tables as a baseline; treat fills materially above predicted retention as maker premium and re-check target multiple.
3. **For PROT tickets**, control for K and mean leg ask; do not apply an extra PROT penalty until a conditional coefficient is significant on an out-of-sample date window.
4. **For alt tails**, fit Poisson/NegBin near the main line but treat the 85–95% tail as model-uncertain; empirical tail residual is +1 to +4pp on player props. Use real asks and vig before any bet decision.
5. **For period markets**, remember Kalshi 1Q/1H totals are near-fixed fractions (0.25/0.50) with compressed slope and tiny cross-game SD; true empirical period ratios have SD 3–4pp. That is a structural mispricing candidate for period-specific scripts/lineups, not a blanket bet.

---

## 4. Continuous drift-monitor playbook

### 4.1 Monitor operation

- **Location:** `research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py` (copy to `research/rfq_monitor/` if Blaine's 8:00 AM PT Morning Brief reads that fixed path; the script uses relative root discovery so it runs from either directory).
- **Command:** `python3 research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py`
- **Cost:** ~0.2s, stdlib only, no DBs, no APIs, no Grok. Scans `data/real_bets/*.json` receipts, reads Target-1/3 compact JSONs, appends a snapshot to `drift_metrics_history.json`, writes `PRICING_DRIFT_REPORT.md`.
- **History/baseline:** rolling median of previous up to 7 runs; first run sets baseline. Cap 60 snapshots.

### 4.2 Drift thresholds and pod actions

| Trigger | Threshold | Likely meaning | Action |
|---|---:|---|---|
| RFQ median log drag `y` | \|Δ\| ≥ 0.15 log units | Maker tightened/loosened correlation haircut or multiplier ladder | Re-check same-game / high-K ticket EV vs real asks; adjust target multiple / skip tight cells |
| RFQ median retention | \|relative Δ\| ≥ 25% | Payout multiple shift | Same as above; inspect K / PROT / sport slice responsible |
| Alt tail residual | \|Δ\| ≥ 2.0pp | Book changed alt extrapolation model or moved tail floor/ceiling | Re-price 85–95% alt legs; check newly fatter tail cells for value; stop claiming tightened cells |
| Originator/Kalshi full90 lag | Δ ≥ 30 min | Feed/repricing model change or execution delay | Tighten stale-quote sniper windows / reduce resting exposure while repricing is slow |
| Kalshi/retail shock capture | Δ ≥ 0.10 | Slower/faster partial adjustment | Adjust sniper threshold and size; alert Devon for model update |
| Post-shock residual | Δ ≥ 0.50pp | Persistent mispricing regime change | Re-fit execution model; check whether originator set changed |
| Data freshness | latest fill day > 3 days old | Pipeline/receipt logging stall | Alert data-ops before trusting monitor |

### 4.3 Escalation cadence

- **Daily (Blaine 8:00 AM PT brief):** read `PRICING_DRIFT_REPORT.md` status line and alerts.
- **Alert:** Kai checks RFQ slices; Devon checks alt/period model residuals; Nadia updates feed-chain map if lag slice moved.
- **3 consecutive alerts in same slice:** Maya audit freezes that slice's claims and requires a fresh frozen evaluation before any pod treats it as an edge.
- **Data gaps to close:** Dabble quote time series (for lag monitor); dense sub-30-min book/Kalshi quote capture for tick-level lag; full quote_time_log F3 coverage for period-market drift.

---

## 5. Files and evidence map

| Artifact | Contents |
|---|---|
| `fbq_pe_target1_alt_extrapolation.py/.json/.md` | Family fits vs alt curves, tail MAE/bias by bucket, empirical tail calibration (sportsbook NBA/NHL and Kalshi Dec-2026) |
| `fbq_pe_target2_rfq_haircut.py/.json/.md` | 245 real RFQ fills, regressions, stratified haircuts by K/PROT/sport/prop/correlation, settled-outcome check |
| `fbq_pe_target3_repricing_lag.py/.json/.md` | 400 sharp-originator shocks, book/group lag and response-curve tables, Kalshi NBA comparison, injury-news subsample |
| `fbq_pe_target4_period_scaling.py/.json/.md` | Kalshi 1Q/1H ratio tests, empirical 2026-27 NBA ratios, period tail calibration |
| `rfq_monitor/pricing_drift_monitor.py` | Zero-Grok recurring drift monitor + history writer |
| `rfq_monitor/PRICING_DRIFT_REPORT.md` | Latest monitor output for Morning Brief |
| `rfq_monitor/SPORTSBOOK_ARCHITECTURE_PLAYBOOK.md` | This playbook |

**Hard safety locks observed:** no live bets, no trading APIs, no edits to live code, no protected DBs opened, no credentials read, no git commit/push. All new files under `research/freebuff_runs/`.
