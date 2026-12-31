historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-835 — Failure-mode and post-mortem review: follow-through on CLA-799 (live and sharp-market integration of CLA-731 leg rules, pass 3)

**Verdict: NO LIVE PROMOTION.** This pass translates CLA-799's live/sharp checks (R1/R2/V1/L1/L2/L3/L4/L5/L6, returns, staleness, Dabble swaps, pre-bet audit) into concrete failure-mode rules and an executable stdlib prototype, then adds an independent failure postmortem on the public 85–95¢ Kalshi leg dataset. The public proxy supports the direction of V1's 3¢ discount veto on wide game lines (especially NCAAB/NCAAF) but cannot test the actual NBA sharp `pwf` signal, L2 book count, L1 close line, L5 steam, or injury returns because those fields are absent. The prior CLA-799 settled evidence remains the authoritative source for V1/L2/L1/L5/returns: V1 and L2 are strong pre-registered candidates, L5 is killed, returns are shadow-only, R1 unchanged, and no rule reaches forward `t >= 3`.

Research/spec/prototype only: no bets, orders, RFQs, production edits, daemon restarts, databases/WAL/SHM, recorder/port 8787, credential reads, or git mutations. Core six sports only; all counts are sport-separated with no cross-sport calibration, ranking, or pooling. MLB has zero rows in the public file and is marked unavailable.

## 1. Evidence and exact data used

**Prior settled evidence (embedded CLA-799 report, not recomputed here).**
- **V1/L2 replication on disjoint tracked legs:** 761 tracked band legs (41 games), V1 vetoed 65/86 (75.6%) vs kept 632/675 (93.6%), difference −18.0pp, game-clustered z −3.68. With 2+ open books: vetoed 60/81 vs kept 592/633, −19.4pp, z −3.65; single-book opens were null (5/5 vetoed vs 40/42 kept). Pooled placed+tracked V1 vetoed residual −19.3pp (z −4.03); kept +0.3pp (z +0.21). L2 (`open books >= 2`) stays.
- **L1 freeze at first eligible open:** tracked open veto −19.3pp (z −3.63) beats close veto −10.0pp (z −1.51); close veto within open-vetoed legs points the wrong way (+9.2pp, z +0.83). `pwf` open Brier 0.0788 vs ask 0.0804 / mid 0.0801; no promotion/offset.
- **L5 steam rescue killed:** tracked vetoed legs with steam ≥+2pp hit 26/34 (76.5%) vs 91.9¢ ask; pooled 36/46 (78.3%) vs 92.0¢, hit−ask −13.7pp (z −1.69). Pooled rescued +8.2pp over non-rescued vetoed but still far below price; `steam_rescue_status = KILLED_OOS_CLA799`; never admits a leg.
- **Returns:** 83 persistent list removals (28 prior Out, 55 DTD); own-team return vetoed −18.9 vs −20.2pp; kept legs with Out teammate returning 132/148 vs 442/475 (−3.9pp, z −0.88); self-return 8/10 kept (too thin). Both shadow only; L4 re-lint widened to list removals.
- ***PROT vs standard 96¢:** placed `*PROT` YES at 96¢+ 71/71; standard non-`*PROT` legs at 96¢+ 229/243 = 94.2% vs 97.1¢ ask (NO −2.9pp z −1.70; YES −2.5pp). The 96¢ floor works because of `*PROT`, not price; Dabble standard 96c-equivalent should be priced ~94%, not 97%.
- **Prototype parity items:** CLA-799 supplied `cla799_live_sharp.py`, 17 tests unexecuted in its runner, schema `cla799.live_sharp_leg.v2`; this pass runs its own stdlib prototype/tests but does not edit or rerun CLA-799 scripts.

**New public-data postmortem (this pass).** Named derived ticket exports/JSONL were absent from this checkout; no database/network retrieval. New quantitative checks use `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`, SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`: 50,022 raw rows; 47,391 base-eligible; 28,388 base-band (`0.90 <= ask < 0.96`); dates 2025-11-03..2026-12-26; 0 out-of-core, 0 after cutoff, 0 ticker/sport mismatches. All figures below are public proxy evidence, not placed-ticket proof.

### Exclusions and split coverage

| Check | Rows | Handling |
|---|---:|---|
| Non-core sport | 0 | Drop |
| Date > 2026-12-26 | 0 | Drop |
| Ticker / labelled sport mismatch | 0 | Drop |
| YES player props | 2,620 | Excluded by standing *PROT rule |
| — missing `*PROT` | 2,620 | Drop (NBA 2,048; NFL 571; NHL 1; train 33/test 538/holdout 2,049) |
| Tickers ending `*PROT` | 0 | R1 floor has zero public coverage |
| One-sided quotes | 11 | `REQUOTE` |
| Same date+ticker both sides | 16 pairs / 32 rows | Flagged; never co-selectable |
| Ask outside 0.85–0.95 | 0 | — |

Base counts train/test/holdout: NBA 0/4,657/6,910; NFL 369/4,467/503; NHL 0/702/1,500; NCAAB 2,004/9,636/5,829; NCAAF 523/10,291/0; MLB 0/0/0. Train `<=2026-09-30`, test `2026-10-01..2026-11-30`, holdout `2026-12-01..2026-12-26`. Train-only sport-local selection chose **NCAAB `BAND_FRESH`** (research-only); all other sports NONE (NBA/NHL no train; NFL 2 dates/7 games; NCAAF 15 dates; MLB absent).

## 2. New public-data failure postmortem and counterfactuals

### 2.1 V1-like public proxy

Without the sharp `pwf_open`/book fields, define `V1-like veto`: `mid <= ask - 0.03` (for integer-cent quotes this is `width >= 6c`; `V1-like keep` = `width <= 5c`). This is a spread proxy, **not** the CLA-799 sharp main-line test. `BASE_BAND` = base with `0.90 <= ask < 0.96`, all widths.

| Sport | Split | Band n | V1-like drop n | Drop hit / ask | Drop net profit | Kept net profit | Removed misses / winners | Ticket matched hit Δ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | test | 2,973 | 0 | — | — | -2.52pp | 0 / 0 | 0 |
| NBA | holdout | 4,094 | 96 | .9062 / .9255 | **-2.41pp** | -1.68pp | 9 / 87 | 0 |
| NFL | test | 2,967 | 4 | — | — | -1.22pp | 0 / 3 | 0 |
| NFL | holdout | 299 | 0 | — | — | +0.52pp | 0 / 0 | 0 |
| NHL | test | 319 | 0 | — | — | -0.82pp | 0 / 0 | 0 |
| NHL | holdout | 799 | 3 | — | — | -2.02pp | 0 / 3 | 0 |
| NCAAB | test | 6,030 | 1,168 | .8818 / .9313 | **-5.39pp** | -1.96pp | 138 / 1,030 | 0.00pp |
| NCAAB | holdout | 3,661 | 317 | .9085 / .9293 | **-2.53pp** | -2.19pp | 29 / 288 | 0.00pp |
| NCAAF | test | 5,620 | 1,574 | .8640 / .9296 | **-7.01pp** | -1.77pp | 214 / 1,360 | 0.00pp |

The public V1-like drop group is large only in NCAAB/NCAAF game lines; NBA/NFL/NHL player-prop widths are mostly 1–2c in this 85–95c extract, so the **NBA player-prop V1 sharp test cannot be replicated here**. In the large NCAAB/NCAAF game-line slices, wide quotes are substantially worse than kept quotes, in the same direction as CLA-799's V1/discount phenomenon, but they are not the same `pwf` signal. Matched 5-leg ticket hit rate does not improve because the kept ticket top-mid legs rarely draw wide quotes.

### Reference band and selected candidate (train-only selection; all splits for selected)

`REF_BAND` (base band, all widths) test/holdout: NBA test n2,973 hit .9065, p .9168, gap −1.03pp, Brier .0847, profit −2.52pp, t −3.11; NBA holdout n4,094 .9143, p .9162, gap −0.20pp, Brier .0782, profit −1.70pp, t −2.32; NFL test n2,967 .9205, p .9199, gap +0.06pp, Brier .0730, profit −1.21pp, t −1.56; NFL holdout n299 .9365, p .9212, gap +1.53pp, Brier .0596, profit +0.52pp, t +0.27; NHL test n319 .9185, p .9143, gap +0.42pp, Brier .0747, profit −0.82pp, t −0.53; NHL holdout n799 .9074, p .9131, gap −0.58pp, Brier .0843, profit −1.99pp, t −1.62; NCAAB test n6,030 .9060, p .9013, gap +0.46pp, Brier .0865, profit −2.63pp, t −4.25; NCAAB holdout n3,661 .9090, p .9115, gap −0.24pp, Brier .0819, profit −2.22pp, t −3.80; NCAAF test n5,620 .8975, p .8956, gap +0.19pp, Brier .0910, profit −3.24pp, t −5.57. All train rows and game/date clustered SEs are in `variant_ledger.csv`.

Train-only sport-local selection chose **NCAAB `BAND_FRESH`** (research-only; all other sports none): train n=1,033 (games=598, dates=120), hit .9235, p .9049, gap +1.87pp, Brier .0670, ECE .0201, profit −0.69pp, SE gap 0.0103/0.0104 (max .0104), t gap +1.79, SE profit 0.0105/0.0107 (max .0107), t profit −0.64; test n=5,785 (1,167/28), hit .9051, p .9054, gap −0.03pp, Brier .0850, ECE .0071, profit −2.67pp, SE gap 0.0048/0.0044 (max .0048), t gap −0.06, SE profit 0.0048/0.0059 (max .0059), t profit −4.56; holdout n=3,347 (647/17), hit .9083, p .9137, gap −0.54pp, Brier .0823, ECE .0107, profit −2.28pp, SE gap 0.0061/0.0052 (max .0061), t gap −0.88, SE profit 0.0062/0.0054 (max .0062), t profit −3.67. No live promotion; no t≥3 positive.

### 2.2 Standard high-price vs `*PROT` floor

The public file has **0 `*PROT` tickers** and no ask ≥96c, so R1's 96c `*PROT` floor is zero-coverage here. Standard player props at the highest observed ask (`95c`) still miss their ask:

| Sport/split | Standard player props ask>=.95 n | Hit | Mean ask | hit−ask | Brier | Net profit | t profit |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA test | 540 | .9222 | .9500 | -2.78pp | .0720 | -3.11pp | -2.77 |
| NBA holdout | 789 | .9328 | .9500 | -1.72pp | .0628 | -2.05pp | -1.76 |
| NFL test | 611 | .9444 | .9500 | -0.56pp | .0526 | -0.90pp | -0.91 |
| NFL holdout | 56 | .9286 | .9500 | -2.14pp | .0665 | -2.48pp | -0.58 |
| NHL holdout | 87 | .9310 | .9500 | -1.90pp | .0644 | -2.23pp | -0.85 |
| NCAAB test | 1,257 | .9284 | .9500 | -2.16pp | .0764 | -2.49pp | -2.43 |
| NCAAB holdout | 640 | .9219 | .9500 | -2.81pp | .0696 | -3.14pp | -2.79 |
| NCAAF test | 879 | .9352 | .9500 | -1.48pp | .0610 | -1.82pp | -2.07 |

This is consistent with CLA-799's standard 96c+ result (94.2% vs 97.1c ask, −2.9pp). Standard high-price legs are not protected floors; do not carry R1's *PROT 96c rule to ordinary YES/Dabble props. For Dabble standard 96c-equivalent pricing, use ~94% (leg p of record remains mid, not a floor-repriced 97%).

### 2.3 Priority families (test/holdout public proxy)

| Family | Sport/split | n | Hit | Ask | Mean p=mid | Gap hit−p | Brier | Net profit | t profit |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Player NO ceilings | NBA holdout | 4,057 | .8928 | .9002 | .8887 | +0.41pp | .0950 | -1.36pp | -2.79 |
| Player NO ceilings | NFL test | 4,467 | .9028 | .9090 | .9013 | +0.15pp | .0869 | -1.19pp | -1.49 |
| Player NO ceilings | NHL holdout | 1,058 | .8904 | .8994 | .8895 | +0.09pp | .0974 | -1.53pp | -1.18 |
| Tail-total NO | NBA test | 1,341 | .9075 | .9064 | .8946 | +1.29pp | .0836 | -0.48pp | -0.28 |
| Tail-total NO | NBA holdout | 773 | .9146 | .9059 | .8967 | +1.80pp | .0768 | +0.28pp | +0.15 |
| Tail-total NO | NCAAB test | 3,053 | .8847 | .9049 | .8801 | +0.46pp | .1014 | -2.61pp | -2.76 |
| Tail-total NO | NCAAF test | 2,251 | .8716 | .8988 | .8651 | +0.65pp | .1112 | -3.35pp | -3.31 |
| Alt-spread NO | NBA test | 2,004 | .8792 | .9070 | .8986 | -1.94pp | .1058 | -3.36pp | -2.32 |
| Alt-spread NO | NCAAB test | 2,490 | .8787 | .9045 | .8876 | -0.89pp | .1050 | -3.17pp | -3.77 |
| Alt-spread NO | NCAAF test | 5,346 | .8833 | .9012 | .8803 | +0.30pp | .1022 | -2.41pp | -3.09 |
| Missing-*PROT YES research | NBA holdout | 2,048 | .8940 | .8958 | .8838 | +1.02pp | .0944 | -0.82pp | -1.03 |
| Missing-*PROT YES research | NFL test | 538 | .9052 | .8810 | .8744 | +3.08pp | .0867 | +1.69pp | +1.15 |
| R1 *PROT floor | all | 0 | — | — | — | — | — | — | — |
| Right-tail YES research (ask≥.95) | NBA holdout | 113 | .9381 | .9500 | .9385 | -0.04pp | .0585 | -1.53pp | -0.69 |

Tail-total NO is better calibrated than alt-spread NO in NBA/NCAAB, but no sport reaches positive significant profit or `t>=3`; missing-*PROT YES rows remain forbidden; right-tail public coverage is thin and negative after fee. No boosters/floor/right-tail rule is promoted.

### 2.4 5-leg tickets, Dabble 16, multiplier efficiency

**5-leg band tickets** (single-ticket fee `0.07*P*(1-P)`, $1.00 shadow stake): NCAAB test 27 tickets, hit 0.7778, mean product p 0.7388, net -0.72pp (t -0.07); NCAAB holdout 19 tickets, hit 0.6842, p 0.7427, net -12.95pp (t -0.93); NBA test 26, hit 0.6154, p .7472, -21.66pp (t -1.75); NBA holdout 17, hit .8235, p .7487, +4.85pp (t .40); NHL test 20, .75, p .6857, +3.95pp (t .29); NHL holdout 17, .5882, p .7221, -23.94pp (t -1.50); NCAAF test 14, .7143, p .7488, -8.48pp (t -.53). `V1-like veto` matched ticket hit Δ = 0.00pp; `LOOSE_ALL` and cap variants also do not lift matched hits. No ticket fix raises hit rate.

**Dabble 16-leg proxies** (exactly 16, single sport, no duplicate player/family; $1 shadow stake): D16_REF NBA holdout n=6 hit .333, p .4017, -27.12pp; NHL holdout n=6 hit .333, p .3330, -12.11pp; NCAAB test n=24 hit .375, p .3601, -16.19pp; NCAAB holdout n=13 hit .308, p .3745, -31.32pp; NCAAF test n=8 hit .375, p .4034, -18.01pp. Loosening to V1-wide on NCAAB test adds one slip (n25 hit .400, p .3569, -10.24pp) but not uniform; cap1/cap3/uncapped variations do not promote. Exact 16 enforced; 15/17 reject; duplicate player/family reject.

**Combo multiplier efficiency:** NCAAB test/holdout band ticket hit rates by leg count: 2-leg .889/.895; 4-leg .852/.789; 5-leg .778/.684; 8-leg .667/.421; 16-leg .423/.286; net P&L turns strongly negative by 8–16 legs (e.g., 16-leg -3.24pp/-36.23pp). CLA-799's arithmetic remains: one rescued leg multiplies ticket expected payout by ~0.851, one vetoed leg by ~0.789, one kept leg ~1.00. V1 veto removes expected-loss legs; it does not support adding legs to chase multiplier. 100x–1000x combos face ≥44/53/59/66 leg requirements at 90% p and the long-ticket penalty; no ladder promotion is supported.

### 2.5 Two-sided counterfactuals (missed legs / passed winners)

| Fix / sport / split | Δhit vs REF_BAND | Removed misses | Removed winners | Added winners | Added misses |
|---|---:|---:|---:|---:|---:|
| V1-like veto NCAAB test | +0.58pp | 138 | 1,030 | 0 | 0 |
| V1-like veto NCAAB holdout | +0.01pp | 29 | 288 | 0 | 0 |
| V1-like veto NCAAF test | +1.30pp | 214 | 1,360 | 0 | 0 |
| V1-like veto NBA holdout | +0.02pp | 9 | 87 | 0 | 0 |
| BAND_FRESH NCAAB test | -0.09pp | 18 | 227 | 0 | 0 |
| BAND_FRESH NCAAB holdout | -0.08pp | 26 | 288 | 0 | 0 |
| LOOSE_ALL_BASE NCAAB test | -2.22pp | 0 | 0 | 3,053 | 553 |
| LOOSE_ALL_BASE NCAAF test | -2.45pp | 0 | 0 | 3,940 | 731 |
| ASK95_STD_HIGH NCAAB test | +0.24pp | 477 | 4,296 | 0 | 0 |
| RESEARCH missing-PROT YES NFL test | — | 0 | 0 | 487 | 51 |

V1-like veto improves hit rate modestly by dropping far more winning legs than losing legs; its value is removal of overpriced wide losers and expected-loss reduction, not free hit-rate gain. Freshness/ask floors remove many winners too; loosening band admits passed winners but adds comparable/larger misses and lowers calibration. No fix is promoted from this proxy.

## 3. Implementable rules (`cla799` consumer contract + postmortem)

### Feature definitions and thresholds

| Feature | Exact definition |
|---|---|
| `p_leg` | `mid = (bid+ask)/2`; ask is entry. Fee `0.07*P*(1-P)` in dollars; profit `y-ask-fee`. |
| `ask_used` | Decision ask at evaluation (for placed band legs first ask in 90–96c); never a stale/re-read ask. |
| `book_open_nb` | Number of books on the first two-way open main line; `>=2` required for V1; `<2 -> NOT_EVALUATED_L2`. |
| `pwf_open` | NB win probability on the **first** eligible two-way open main line; L1 freezes it; `pwf_last`/close never gates. |
| V1 veto | `pwf_open <= ask_used - 0.03` => `VET` (`V1_BLOCK`); else `PASS` (`R2_KEPT`); only evaluated if `book_open_nb >=2`. |
| L1 | Open snapshot frozen at first valid two-way capture at/before eval; close re-check is audit only. |
| L2 | `book_open_nb >= 2`; single-book open -> `NOT_EVALUATED_L2`; missing evidence never passes. |
| L3 | Sharp capture `polled_at < now`, two-way, same slate; otherwise missing. |
| L4 | Staleness/re-lint: quote ask ≤60s, twin ≤15min, injury poll ≤15min inside 2h of tip; any status change **or list removal** on either team after lint forces `REBUILD`, stale forces `RETRY_QUOTE`. |
| L5 | Steam ≥+2pp on vetoed leg is logged; `steam_rescue_status=KILLED_OOS_CLA799`; never admits; `steam_against_kept` is shadow only. |
| L6 | Pregame verified: placement < trusted tip − 5 min; otherwise `V3_TIMING_UNVERIFIED`. |
| R1 | Live only: `player_yes` with `*PROT` and `ask >= 0.96` and pregame verified => `R1_PASS`. Missing `*PROT`, player NO ceiling, NCAAB live, non-core, self Out/DTD => block. Game-level boosters use their standing gate, not this player-prop gate. |
| R2 | Shadow carve-out for 90–96c `*PROT`/tracked: only `V1 PASS`; never a live admission. |
| Injury returns | Partial snapshot filter: drop snapshot with < median−3 teams. Return = listed with Out/DTD in snapshot k and absent in both k+1,k+2; stamp at k+1. `teammate_out_return_after_open`, `self_return_72h` shadow only. |
| Dabble flags | `SWAP_SELF_STATUS` if self Out/DTD; `SWAP_L2_UNEVALUATED` if books<2; `SWAP_V1` if V1 VET; else `OK`. Slip exactly 16, core-6, single sport prototype, no duplicate player+family. Standard 96c-equivalent priced ~94%, not 97%; p_leg=mid. |
| Ceiling replacement | If capped safer rung, choose different active player at **same tier**; if none, refuse; never lower to tighter rung. |

**Vetoes/gates:** core-6; date<=2026-12-26; Kalshi `protected_picks=True`; `*PROT` mandatory on every YES player prop; no NCAAB live; no player NO ceiling on live Kalshi ticket; R1 floor for live YES props; R2/V1/L2 shadow; exact 16 Dabble; no duplicate player/family; no cross-sport calibration/ranking; no correlation credit; no probability offset; stale/one-sided -> REQUOTE.

**Exposure caps (plain dollars, shadow defaults):** per ticket $1.00; per player $1.00; per game $2.00; per sport $10.00; per slate $20.00; total open $50.00. Auto cash-out locked OFF. S803-5 team exposure cap is not part of this brief; no new cap rule promoted here.

### Prototype pseudocode (implemented stdlib in `analyze.py`)

```python
# L2 then V1 frozen at open
if book_open_nb < 2: v1 = "NOT_EVALUATED_L2"
else: v1 = "VET" if pwf_open <= ask_used - 0.03 else "PASS"
gate_shadow = "R1" if *PROT_YES and ask >= .96 else (
    "NOT_EVALUATED_L2" if books < 2 else
    "LT90_BLOCK" if ask < .90 else
    "V1_BLOCK" if v1 == "VET" else "R2_KEPT")
gate_live = "R1_PASS" only for *PROT YES ask>=.96, pregame confirmed, active status
# prebet
if protected_picks is not True: BLOCK
if any leg gate_live != R1_PASS: BLOCK
if duplicate(player, family): BLOCK
if relint_games: REBUILD
if stale: RETRY_QUOTE
else PASS
# Dabble
flag = SWAP_SELF_STATUS / SWAP_L2_UNEVALUATED / SWAP_V1 / OK
assert len(legs)==16 and no duplicate player+family; never fill with lower tier
```

## 4. Worked examples (actual public rows / independent arithmetic)

### Example 1 — V1-like veto on actual NCAAB test

NCAAB test band has 6,030 legs: 1,168 V1-like-wide drop legs hit **0.8818** at ask **0.9313** (hit−ask **−4.95pp**, net profit after fee **−5.39pp**); 4,862 kept legs hit **0.9118** at ask **0.9267** (net profit −1.96pp). Vetoing the 1,168 wide legs removes **138 misses and 1,030 winners**; hit rate rises +0.58pp, but matched 5-leg ticket hit rate changes 0.00pp. This is the actual two-sided trade: the veto improves leg calibration and cuts expected loss, not free ticket wins. Actual public sharp `pwf`/book count are unavailable; the 3¢ discount is proxied by width≥6c.

### Example 2 — L2 single-book and L1 freeze boundary

A leg with ask 94¢, `pwf_open=91¢` (≤94−3=91), `book_open_nb=2` -> **V1_BLOCK**. Same leg with `book_open_nb=1` -> **NOT_EVALUATED_L2** (single book is a quote, not a market; never admit). If open is 92¢ > 91 -> **R2_KEPT**. Capture list `[ts=10 two-sided, ts=5 one-sided, ts=20 two-sided]`, `now=15` -> first valid open is ts=10; post-now ts=20 is ignored. `pwf_close` is logged only; if close would pass but open vetoed, leg stays vetoed (prior CLA-799 close-within-open-vetoed +9.2pp wrong-way evidence).

### Example 3 — Steam rescue killed

A vetoed leg with steam +5.1pp remains `V1_BLOCK`; `steam_rescue_shadow` logs the fact but `steam_rescue_status=KILLED_OOS_CLA799`. Prior settled: rescued vetoed legs 26/34 (76.5%) vs 91.9¢ ask; one rescued leg costs expected ticket payout factor `0.783/0.920=0.851`, so a $5.00 ticket expects about $4.26, not $5.00. Never admit on steam.

### Example 4 — Standard 96c is not `*PROT`; Dabble pricing

Public standard player props at ask 95c hit 0.922–0.944 depending sport/split, below 95c ask (e.g., NBA test −2.78pp, NCAAB test −2.16pp). Prior CLA-799 standard 96c+ hit 94.2% vs 97.1c ask (−2.9pp), while `*PROT` 96c+ went 71/71. Therefore a standard Dabble 95–96c leg is priced near **94%**, not 97%; p_leg remains mid; only `*PROT` YES has the R1 floor. Public R1 `*PROT` rows = 0; standing rule still blocks all missing-`*PROT` YES props (2,620 rows).

### Example 5 — Dabble 16-leg and replacment

A public NBA holdout D16_REF slip has exactly 16 legs, product p 0.4017, all-hit 0.333 (n=6); NCAAB test n=24, hit .375, p .3601, net -16.19pp. 15 or 17 legs reject; duplicate player/family reject; if a leg is `SWAP_V1`/`SWAP_L2_UNEVALUATED`/`SWAP_SELF_STATUS`, replace it with a different player's leg; never shorten to 15 or add a sub-90 leg. If the safer ceiling rung is capped, switch to a different active player at the same tier; if none, refuse. All shadow only; no Dabble promotion.

## 5. Shadow schema `cla799.live_sharp_leg.v2`

One row per candidate leg per evaluation; `selection_effect="none_shadow_only"` and `would_order=false` in this prototype. Actual fields from the contract:

```json
{
  "schema": "cla799.live_sharp_leg.v2",
  "ticker": "KXNBAPTS-26DEC10G0-P0*PROT",
  "side": "yes", "sport": "NBA", "d": "2026-12-10", "g": "NBA:26DEC10G0",
  "fam": "PTS", "rung_n": 1, "player": "P0",
  "ask_used": 0.97, "book_open_nb": 3, "pwf_open": 0.99,
  "v1_state": "PASS", "v1_missing": null,
  "steam_rescue_shadow": false, "steam_rescue_status": "KILLED_OOS_CLA799",
  "teammate_out_return_after_open": 0, "self_return_72h": 0,
  "self_status": "Active", "placement_ts": 0.0, "trusted_tip": null,
  "pregame_verified": true, "gate_live": "R1_PASS", "gate_shadow": "R1",
  "dabble_flag": "OK", "selection_effect": "none_shadow_only",
  "would_order": false, "y": 1.0
}
```

(Example values beyond identity are fixture values; public file has no `*PROT` ticker, so actual public shadow rows will have missing-PROT drop or R2/V1 shadow states.) **Public audit coverage:** base_band 28,388; V1-like drop 3,316; R1 `*PROT` floor rows 0; missing fields: `book_open_nb`, `pwf_open`, close line, steam/last, injury snapshots, `self_status`, `placement_ts`—these cannot be reconstructed from the public extract and are covered by fixture tests, not historical re-estimation.

## 6. Risks, limitations, and false-positive checks

1. **Public proxy is not CLA-799's sharp signal.** No `pwf`, close, book count, steam, injury snapshots or status in the public file; V1-like spread proxy cannot replace the NBA sharp test. Keep CLA-799's V1/L2 evidence as prior-pass, not re-confirmed here.
2. **Wide game-line proxy** is concentrated in NCAAB/NCAAF; NBA/NFL/NHL prop widths are mostly 1–2c, so public result cannot promote V1 across sports. NCAAB is research-only; game-line boosters are not NBA player props.
3. **L2 single-book** never passes; missing evidence is not a pass. Do not use one-sided/tiny-book quotes.
4. **V1 multiple testing / z below 3 on public proxy**: prior CLA-799 pooled z −4.18 clears Holm only partly because it reuses placed discovery sample; forward Dec 27+ remains sealed. No live change.
5. **Return detection** is cadence-lagged and shadow-only; partial-pull filter essential (false returns otherwise); self-return n=10 too thin.
6. **Standard 96c confusion** is a known trap: R1 floor applies only to `*PROT` YES; Dabble standard 96c priced ~94% not 97%. Keep `p_leg=mid`; no floor-price override.
7. **Dabble proxy sample small** (NBA/NHL 6 slips, NCAAF 8, NCAAB 13–24); no actual Dabble odds/settlement. Exact 16, no duplicates; shadow only.
8. **Source gap / multiple testing** — derived exports absent; 594 ledger rows across variants/splits; all effects are historical proxies, no `t>=3` promotion. Use game/date clustered SEs (larger) and forward holdout only.

## 7. Promotion criteria and recommended next tests (nothing live without Blaine)

Forward data = games Dec 27, 2026+ (currently sealed); report hit rate, calibration, Brier, sample sizes, game/date clustered SEs (larger), and require `t>=3` plus Blaine's explicit yes. No production edits from this report.

1. **V1 as live block on R2 carve-out:** ≥150 forward band legs with 2+ books; vetoed hit−ask ≤−8pp, kept≥−1pp, game-clustered t≥3, game-bootstrap 95% CI excludes 0, Holm across cumulative ledger.
2. **L2:** no statistical bar; log ≥40 forward single-book legs to confirm null; missing evidence never passes.
3. **L1:** open V1 must beat close re-check on two-group Brier over ≥120 forward legs; if close wins at bootstrap 95%, revisit.
4. **L5 rescue:** killed; revive only if forward rescued legs ≥40 and hit≥ask.
5. **Returns:** shadow only; reconsider only if ≥150 forward kept legs with Out teammate returning show hit−ask ≤−4pp at t≤−3; own-return needs enough sample.
6. **R1 / standard distinction:** continue *PROT YES 96c floor (prior 71/71, forbids missing PROT); monitor standard 96c-equivalent props separately; Dabble standard ~94% pricing, no promotion until actual Dabble odds/settlement forward.
7. **Prototype parity:** run `analyze.py` and `test_analyze.py`; tests must cover V1/L2/L1, R1, stale, returns, prebet audit, Dabble exact16/no duplicate. Parity with CLA-799 scripts still requires their `python3 -m unittest` in an authorized runner.

## 8. Reproduce

From `/home/node/Projects/daex-cloud-bundles`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-835/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daexretry1_00-cla-835 -p 'test_*.py' -v
```

Deliverables: `report.md`, `analyze.py`, `test_analyze.py`, `variant_ledger.csv` (594 rows: leg rules/families, ticket proxies, multiplier efficiency, Dabble proxies; every sport/split separate; zero MLB rows). No `__pycache__`, databases, network, orders, or git mutations.
