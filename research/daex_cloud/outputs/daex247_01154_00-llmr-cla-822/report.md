historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-822 — Leg-Selection Rules: Live and Sharp-Market Integration of CLA-728/CLA-777, pass 3

Research, spec and prototype only. Written in the DAEX cloud lane for task `daex247_01154_00-llmr-cla-822`. I placed no bets or orders, created or accepted no RFQs, opened no SQLite database or WAL/SHM file, accessed no protected service, printed no secret and edited no production code. This pass follows CLA-777 on live and sharp-market integration of CLA-728 (leg-selection rules from the CLA-695 source-status walk-forward). It does **not** repeat CLA-777's placed-ticket markup, NBA news/re-quote dependence, or steam panels; it adds tests on the local Kalshi 85–95c pregame extract for source-status/quote lead time, quote width, real-quote player dependence, width-filtered Dabble 16-leg proxy slips, and CLA-728/777 markup arithmetic.

**Worked examples are illustrative arithmetic, not observed bets or fills.** All calendar dates in the local extract are historical and already researched; this is not blind and no forward result is claimed.

## 0. Verdict

**NO NOMINATION.** This pass predeclares **79 new variants `V4300-V4378`** (237 ledger rows):

| Outcome | Count | What it covers |
|---|---:|---|
| `UNTESTABLE (train sample below floor)` | 41 | Mostly NBA/NHL (zero train rows), thin NFL cells, MLB (zero rows), wide/short timing cells, and small sample splits. |
| `diagnostic only` | 31 | 6 all-pregame comparators, 12 Dabble-16 proxy slips (full and width<=3c), 13 real-quote pair diagnostics. |
| `KILL (fails train calibration)` | 6 | NCAAB timing 5–30m, NCAAB timing 30–120m, NCAAB width <=1.5c, 1.5–3c, >3c, and NCAAF width <=1.5c fail train calibration t/edge. |
| `NO NOMINATION (holdout empty)` | 1 | NCAAF timing 30–120m: train calibration +3.55pp, t 2.22, test +0.53pp, but NCAAF has no December/holdout rows. |

- **Source-status/timing has no stable leg-selection edge.** Most populated timing cells are near zero or negative after mid comparison; NFL late quotes look positive in test (<=5m: +2.97pp, t 2.17) but have only 2 train dates and 17 negative holdout legs; NCAAF 30–120m is the only train-positive/train-t, and its **holdout is empty**. NCAAB 5–30m and 30–120m are KILL (train t 0.30). Place early after injury/confirmation as CLA-777 says; do not turn timing into a probability adjustment.
- **Quote width is telemetry/tie-break, not a hit-probability feature.** Width buckets are mixed in calibration and Brier. NCAAF width >3c looks +8.10pp over mid in train (t 3.29) but its mid is 0.770 while ask is 0.903; after ask + fee ROI is **−6.38% train / −7.76% test** and train dates are only 8 (<10), so it is untestable and not a selection edge. Wide quotes carry execution cost; use width only for `MARKUP_WIDE` and the tighter-book tie-break when mids are within 0.5c.
- **Real-quote dependence supports K-F1 and extends K-F4 outside NBA, with one important NHL exception.** NBA same-team different-player same-side rho **−0.0013** (SE 0.0044; 39,206 pairs / 109 games) and NFL **+0.0139** (SE 0.0122; 6,853 pairs / 63 games) are within ±0.03, matching CLA-777 K-F4. Same-player nested lines remain strongly dependent: NBA rho **+0.455** (SE 0.167) and NFL **+0.548** (SE 0.063; R 5.86); same-player different-stat NBA rho **+0.137** (SE 0.020; R 1.92). **NHL same-team different-player is +0.156 (SE 0.042; R 2.25) because 1,058 of 1,059 NHL local player rows are NO points ceilings**—this is the CLA-782 same-team NO-points stack, not evidence for mixing NO ceilings; the live guard already blocks player NO ceilings. Opponent pairs are near independent in NBA/NFL/NHL.
- **Dabble 16-leg proxy accuracy remains weak and noisy.** NBA test all-hit 25.0% vs product-mid 37.3% (16 slips), NHL test 15.4% vs 23.4% (13), NCAAB holdout 21.1% vs 36.4% (19). Restricting to width<=3c changes little and sometimes reduces sample: NCAAB train 12 slips 41.7% vs 21.2% product (t 1.40), test 26 slips 34.6% vs 34.3%, holdout 18 slips 22.2% vs 36.3%. Exact-16 and caps stay hard; do not promote a slip rule.
- **CLA-728/777 markup model materially compresses ladders.** A 30-leg 85c ticket has gross fair **131.05x** but model realized **89.86x** pregame (68.6% of gross), **59.70x** at 50% in-play, **39.66x** at 100% in-play. At $2.50 stake and ask-calibrated 0.763% hit, expected return is **$1.71 pregame**, **$1.14 half-live**, **$0.76 all-live** (on a $2.50 stake). The 35-leg illustrative 100x mix (gross 116.27x) models to **78.90x** pregame and expected return **$2.07 on $5.00** at assumed p; the 250x mix models to **164.96x** and **$1.85 on $5.00**. High gross multiples do not imply positive expected return.
- **Accounting:** prior global cumulative index **4,299 → 4,378**; prior/cumulative by sport: NBA **793→809**, NFL **916→932**, NHL **786→800**, NCAAB **868→879**, NCAAF **766→777**, MLB **8→19**. New variants 79; ledger rows 237; global two-sided Bonferroni z at 4,378 = **4.235**.

## 1. Data, checksum, isolation and missing live inputs

- **Source:** local `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; dataset not committed; no network or fallback used.
- **SHA-256 expected and observed:** `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` (verified before parsing).
- **Rows:** 50,022 raw, **50,022 retained**. Non-core excluded 0; date >2026-12-26 excluded 0; invalid outcome/parse 0; non-pregame `minutes <= 0` 0; ask outside 0.85–0.95 inclusive 0; duplicate `(sport, ticker, side)` 0.
- **Strict sport isolation:** every feature, bucket, calibration, Brier score, ROI, pair test, slip and SE is computed **inside one sport only**. No sport is pooled in fitting, calibration, ranking or backtest. Ticker prefix + token whitelist verified per sport; mismatched tickers 0 in every sport.

| Sport | Prefix | Raw / retained | Train | Test | Holdout | Min–max retained date | Player rows / with team | Max ask | `*PROT` rows |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| NBA | `KXNBA` | 13,615 | 0 | 4,657 | 8,958 | 2026-10-21..2026-12-26 | 6,105 / 6,105 | 0.95 | 0 |
| NFL | `KXNFL` | 5,910 | 402 | 5,005 | 503 | 2026-09-27..2026-12-26 | 5,407 / 5,407 | 0.95 | 0 |
| NHL | `KXNHL` | 2,203 | 0 | 702 | 1,501 | 2026-10-21..2026-12-26 | 1,059 / 1,059 | 0.95 | 0 |
| NCAAB | `KXNCAAMB` | 17,478 | 2,004 | 9,644 | 5,830 | 2025-11-03..2026-12-23 | 0 / 0 | 0.95 | 0 |
| NCAAF | `KXNCAAF` | 10,816 | 523 | 10,293 | 0 | 2026-08-27..2026-11-28 | 0 / 0 | 0.95 | 0 |
| MLB | `KXMLB` | 0 | 0 | 0 | 0 | none | 0 / 0 | n/a | 0 |

- **Ticker tokens:** NBA GAME 6 / SPREAD 3,340 / TOTAL 4,164 / REB 1,769 / 3PT 1,593 / PTS 1,530 / AST 1,213; NFL GAME 5 / SPREAD 295 / TOTAL 203 / PASSYDS 391 / REC 1,642 / RECYDS 2,260 / RSHYDS 1,114; NHL PTS 1,059 / SPREAD 320 / TOTAL 824; NCAAB GAME 2,194 / SPREAD 5,466 / TOTAL 9,818; NCAAF GAME 433 / SPREAD 6,030 / TOTAL 4,353.
- **Source-status/timing distribution** (quote minutes before start): NBA le5m 57 / 5–30m 8,114 / 30–120m 4,364 / 120–360m 549 / >360m 531; NFL 992 / 4,742 / 127 / 11 / 38; NHL 3 / 1,446 / 604 / 107 / 43; NCAAB 36 / 7,378 / 9,220 / 206 / 638; NCAAF 21 / 3,436 / 7,217 / 76 / 66; MLB 0.
- **Quote-width distribution** (ask − bid): NBA <=1.5c 5,417 / 1.5–3c 6,926 / >3c 1,272; NFL 3,792 / 2,028 / 90; NHL 1,243 / 878 / 82; NCAAB 4,644 / 7,271 / 5,563; NCAAF 5,574 / 2,122 / 3,120; MLB 0.
- **Missing inputs — cannot be tested from this extract:** `live_phase`, `commence_utc`, `book_read_timestamp`, `sharp_book_quote`, `steam_60m_delta`, `injury_snapshot`, `rfq_fill_fair`, `actual_ticket_payout`. Every retained row is **pregame** (`live_share = 0`) and no row contains a `*PROT` suffix; max retained ask is **0.95**, below the live `*PROT` YES floor of **96c**. The local tests are therefore pregame-proxy evidence; live/sharp fields default to block/telemetry as CLA-777 specifies.
- **Definitions:** `mid = (bid+ask)/2` is the tight placement mid / `p_leg` baseline; `width = ask-bid`; fee = `0.07*P*(1-P)` per contract with P in dollars; profit = `outcome_hit - ask - fee`; ROI denominator = `ask+fee`; Brier = `mean((mid-outcome_hit)^2)`; SE = larger finite game/date-clustered SE. `R` = joint misses / sum of independent expected misses using mids; `rho` = `sum(r_i r_j)/sum(sqrt(v_i v_j))` with `r = hit-mid`, `v = mid*(1-mid)`, clustered by game (same-game) or date (cross-game).
- **Splits:** train `<=2026-09-30`; test `2026-10-01..2026-11-30`; holdout `2026-12-01..2026-12-26`.

## 2. What this pass adds to CLA-777

CLA-777 established the live/sharp layer: pregame-only block, in-play RFQ tax shadow term, news/dependence tests on NBA tracker legs, K-F1/K-F4 family rules, L0 re-read, L2 injury swaps, L3 steam telemetry, L4 width tie-break, and promotion gate t >= 3. This pass does not repeat those panels. It adds:

1. **Source-status/quote-lead buckets** (`<=5m`, `5–30m`, `30–120m`, `120–360m`, `>360m`) on real Kalshi 85–95c legs, with chronological train/test/holdout calibration, Brier and ask+fee ROI.
2. **Width buckets** (`<=1.5c`, `1.5–3c`, `>3c`) to test whether quote width is a selection feature or only telemetry/tie-break.
3. **Real-quote dependence outside CLA-777's NBA tracker sample**: same-team different-player, opponent, same-player different-stat, nested same-player/same-stat, and deterministic cross-game control, separately for NBA, NFL and NHL.
4. **Dabble 16-leg proxy slips** with and without the width<=3c filter, exact 16, max 3/game, max 1/player, deduped exposure.
5. **CLA-728/777 markup arithmetic** folded into ladder and expected-return worked examples, including in-play share shadow sensitivity (all live tickets remain blocked).

## 3. Explicit leg-selection and live/sharp rulebook

### 3.1 Live/sharp layer order (extends CLA-777)

| Step | When | Input / check | Action |
|---|---|---|---|
| L-G0 | build | Core-6 sport only; single sport per ticket/slip; NCAAB off live tickets; YES player props need **`*PROT`**; **no player NO ceilings live**; optional player props/breakouts blocked unless supported; auto cash-out OFF | BLOCK |
| L1 phase | build and RFQ | `commence_utc > now` and phase pregame; live_share forced to 0 | BLOCK if in-play/unknown; in-play also has RFQ tax and reliability loss |
| L2 injury | build; NHL/Dabble after ~2:30 PM PT goalie/injury report | OUT/DOUBTFUL -> swap to a **different player** at the same safer rung; Questionable <24h -> confirm | SWAP_PLAYER; never tighten rung on same player; no teammate cap or boost |
| L0 re-read | RFQ time | book read timestamp age <=60 s; re-run K-G2–G6 and family pick on fresh book | REREAD then BLOCK/BUILD |
| K-G2–G6 | after L0 | bid >=0.30; width <=8c; `*PROT` YES floor **>=96c**; price band 80–99c; ticker/sport match | BLOCK |
| L3 steam | after L0 | mid now − mid 60m ago; <=−2c is telemetry only | log `steam_60`; no veto, no boost |
| L4 width | family pick | ask-bid >3c -> `MARKUP_WIDE`; within family, among mids within 0.5c choose tighter book | telemetry + tie-break only |
| K-F1–F3 / K-X1–X4 | family pick | one leg per player; one line per game; one total per game; legs used on >=2 tickets skipped; exposure caps | unchanged / BLOCK excess |
| K-R1–R5 | rung build | realized target with CLA-728 markup; `live_share=0` under L1; if safer rung at cap switch player same rung; no supply -> SKIP | BUILD or SKIP_RUNG_NO_SUPPLY |

**Leg probability is never changed by timing, width, steam, news or source age.** `p_leg` is the calibrated probability; absent a promoted model it is tight mid `(bid+ask)/2` from the L0 re-read. Quote EV is not a selector. CLA-777's `coupling_factor_twin` stays audit-only (`p_leg` unchanged).

### 3.2 Kalshi protected combo ladder rules

Every Kalshi combo keeps **Protected Picks enabled**; every YES player prop keeps `*PROT` (case-sensitive); all stakes are plain USD; **auto cash-out stays locked OFF**.

| Ladder | Min `p_leg` star floor/booster | Max legs/game | Max player legs | Breakout share cap | Max tickets per leg | Status |
|---|---:|---:|---:|---:|---:|---|
| **100x** | 0.90 | 3 | 1 | <=40% and <=9 legs | 2 | Shadow only |
| **250x** | 0.90 | 3 | 1 | <=40% and <=9 legs | 2 | Shadow only |
| **500x** | 0.91 | 3 | 1 | <=40% and <=9 legs | 2 | Only on Blaine request |
| **1000x** | 0.92 | 3 | 1 | <=40% and <=9 legs | 2 | Only on Blaine request |

- `*PROT` YES floor is **96c** live per K-G2–G6; because local 85–95c rows never reach 96c, the local player tests are offline proxies, and no live YES prop from this extract would pass.
- **One leg per player (K-F1).** Nested same-player lines show rho 0.455 (NBA) and 0.548 (NFL); same-player different-stat NBA rho 0.137. Never stack a player's stats/floors as independent legs. If a star's safest family member is capped, switch to another player's safest same-rung member; never move to a tighter rung.
- **One line per game and one total per game (K-F2/K-F3)**; total legs per game <=3 (T-GAME). Cross-game independent extreme tail Total/Spread boosters are the default. Same-game Total+Spread only in shadow when prior real-quote R is 0.80–1.25 with >=100 pairs / 20 games / 10 dates; otherwise log inconclusive and keep one.
- **Right-tail breakouts:** no live low-probability YES breakout is authorized by this dataset (local extract starts at 85c and live guard blocks unprotected YES). Any future sub-85c shadow breakout needs calibrated `p_cal >= 0.70`, positive calibration on >=100 prior legs, max 9 per combo and <=40% share; live promotion requires the §7 forward gate.
- **Structural pair vetoes (CLA-782/CLA-777, shadow/Blaine review):** NFL same-team QB pass leg × receiver leg opposite directions (U-NFL-SCRIPT v2); NHL same-team YES points floor × different-skater teammate NO points ceiling (U-NHL-SCRIPT). Keep higher-`p_leg` leg, refill at `m_place >= min(m_a,m_b)-0.005`; if no equal/better replacement, keep/skip rather than weaken. RB×WR exempt; same-direction QB×WR stack capped at 2 same-team stacks. U-NHL-STACK (same-team NO ceilings) log only; local real-quote NHL shows why it must not be ignored (rho +0.156, R 2.25).
- **Two-sided / opposite market rule:** never take both sides of the same market/line or duplicate a player's same exposure. `K-X1` skip any leg already used on 2 tickets.
- **Combo multiplier efficiency:** at N legs average ask must satisfy `avg_ask <= target^(-1/N)` to reach the gross target. At 35 legs ceilings are 100x `<=0.8767`, 250x `<=0.8541`, 500x `<=0.8373`, 1000x `<=0.8209`; at 30 legs `0.8577 / 0.8319 / 0.8129 / 0.7943`. Apply the CLA-728/777 markup model in rung planning; a gross target above realized is not a hit edge.
- **Exposure caps (shadow defaults, dollars):** Kalshi **$50/player, $100/game, $250/slate**; Dabble **$25/player, $50/game, $100/slate**. If the safer ceiling rung is at its exposure cap, **switch to a different player at the same rung** (never drop to a tighter rung); if no same-rung substitute fits, return `VETO_EXPOSURE_CAP_NO_SUBSTITUTE` and `do_not_drop_rung=true`.

### 3.3 Dabble 16-leg slip rules

- **Always exactly 16 legs.** A vetoed, injured, capped or unavailable leg is replaced by a same-sport eligible leg; never submit 15 and never add 17.
- Max **3 legs per game**, max **1 per player**, max **2 per team**, max **2 correlated same-team stacks**; no duplicate player/opposite same-market sides. Live guard blocks player NO ceilings and NCAAB live tickets.
- Pregame only (L1); NHL/Dabble finalise after the 2:30 PM PT goalie/injury report; injury swap changes player, not rung. Flat USD stake per slip (illustrative `$5.00`); no auto cash-out; do not treat product-of-mids as guaranteed payout/EV.
- Width/filter: keep `MARKUP_WIDE` logging and tighter-book tie-break; do **not** drop a leg solely because width >3c unless a same-or-better `p_leg` alternative exists, because local width<=3c filtering did not consistently improve all-hit accuracy or Brier.

### 3.4 Prototype guard and exposure router

Executable in `analyze.py`: `guard_ticket`, `route_exposure`, `required_legs`, `required_avg_ask`, `cla728_excess_markup`, `cla777_realized_multiple`, `joint_hit_probability`. Core guard checks: core sport, no NCAAB live, positive USD <=2 decimals, auto cash-out off, L1 live-phase block, Kalshi Protected Picks true, Kalshi length 1–35, Dabble length exactly 16, YES player prop `*PROT` + >=96c, no player NO ceiling live, bid >=0.30, width <=8c, price 80–99c, duplicate player and max 3/game.

## 4. Empirical results

### 4.1 Source-status / quote-lead timing

Each cell is `n; hit% / mid%; cal pp; ROI%; Brier; t_cal` (cal = hit minus tight mid; ROI after ask+fee; blank = no rows). Full 30 timing variants × 3 splits are in the ledger.

| Sport / bucket | Train | Test | Holdout |
|---|---|---|---|
| NBA <=5m | 0 | 0 | 57; 96.49/89.25; +7.24; +6.45; .0403; t n/a (1 date) |
| NBA 5–30m | 0 | 0 | 8114; 89.27/89.00; +0.26; -1.56; .0952; t .41 |
| NBA 30–120m | 0 | 3802; 89.24/89.71; -0.47; -2.19; .0954; t -.51 | 562; 90.04/90.14; -0.11; -1.86; .0884; t -.06 |
| NBA >360m | 0 | 343; 83.67/89.33; -5.66; -8.36; .1383; t -1.87 | 188; 91.49/91.32; +0.17; -1.23; .0767; t .05 |
| NFL <=5m | 134; 90.30/90.07; +0.23; -1.35; .0871; t .14 | 841; 92.63/89.66; +2.97; +1.68; .0690; t 2.17 | 17; 82.35/90.68; -8.32; -10.28; .1499; t -3.41 |
| NFL 5–30m | 264; 91.29/90.05; +1.24; -0.21; .0785; t .34 | 4137; 89.82/89.87; -0.05; -1.50; .0907; t -.06 | 341; 90.03/89.77; +0.26; -0.96; .0890; t .10 |
| NHL <=5m | 0 | 0 | 3; 100/88.17; +11.83; +14.63; .1190; small |
| NHL 5–30m | 0 | 0 | 1446; 88.80/88.90; -0.10; -1.79; .0993; t -1.52 |
| NHL 30–120m | 0 | 552; 90.22/88.63; +1.33; +0.29; .0875; t 1.24 | 52; 88.46/88.58; -0.12; -1.56; .1028; t -.03 |
| NHL >360m | 0 | 43; 95.35/88.99; +6.36; +5.34; .0479; t 2.00 | 0 |
| NCAAB 5–30m | 344; 87.50/86.84; +0.66; -3.29; .1026; t .30 | 1795; 87.52/88.53; -1.01; -4.01; .1058; t -.77 | 5239; 89.31/89.35; -0.04; -2.04; .0943; t -.07 |
| NCAAB 30–120m | 1650; 88.06/87.73; +0.33; -2.66; .1014; t .30 | 7521; 88.51/88.58; -0.07; -2.91; .1004; t -.13 | 49; 75.51/88.95; -13.44; -17.20; .1988; t -1.29 |
| NCAAB >360m | 7; 100/64.71; +35.29; +13.04; .1613; t 3.27 | 114; 93.86/66.01; +27.85; -0.90; .1803; t 3.94 | 517; 90.33/86.72; +7.80; -0.97; .0881; t 2.16 |
| NCAAF 5–30m | 109; 87.16/88.99; -1.83; -4.01; .1105; t -.38 | 3327; 86.96/88.68; -1.72; -3.98; .1129; t -1.47 | 0 |
| NCAAF 30–120m | 390; 91.79/88.24; +3.55; +0.93; .0751; t 2.22 | 6827; 87.43/86.90; +0.53; -3.57; .1078; t .73 | 0 |
| NCAAF >360m | 1; 100/84.50; +15.50; +7.00; .0240; tiny | 65; 87.69/85.88; +1.81; -7.07; .1052; t .45 | 0 |

**Reading.** No timing bucket has positive train+test+holdout support. The apparently large NBA/NFL/NHL late or >360m cells have tiny games/dates and unstable holdout; NCAAB 5–30m and 30–120m pass sample floor but have train t 0.30 and negative test ROI; only NCAAF 30–120m passes train calibration (t 2.22), but it has no holdout and test t only 0.73. This supports CLA-777's timing rule: place early after injury/confirmation; timing/source-age is not a probability feature. The local `quote_minutes_before_start` is not an actual book-read timestamp, so L0 60-second re-read remains a hard live requirement.

### 4.2 Quote width (ask − bid)

| Sport / width | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| NBA <=1.5c | 0 | 1525; 87.34/89.76; -2.41; -3.87; .1098; t -2.02 | 3892; 88.98/89.57; -0.59; -1.89; .0973; t -.63 | UNTESTABLE |
| NBA 1.5–3c | 0 | 2864; 89.66/89.67; -0.00; -1.89; .0921; t -.00 | 4062; 89.91/89.14; +0.77; -1.09; .0901; t 1.33 | UNTESTABLE |
| NBA >3c | 0 | 268; 86.57/89.15; -2.58; -5.68; .1180; t -.86 | 1004; 89.14/87.51; +1.63; -1.91; .0964; t 1.45 | UNTESTABLE |
| NFL <=1.5c | 218; 90.37/90.01; +0.36; -0.81; .0869; t .11 | 3100; 89.87/89.59; +0.28; -0.93; .0907; t .30 | 474; 90.93/89.86; +1.07; -0.04; .0814; t .54 | UNTESTABLE |
| NFL 1.5–3c | 160; 92.50/90.35; +2.15; +0.52; .0687; t 1.13 | 1839; 90.97/90.30; +0.67; -1.06; .0809; t .77 | 29; 86.21/89.86; -3.66; -5.72; .1196; t -.55 | UNTESTABLE |
| NFL >3c | 24; 87.50/88.50; -1.00; -4.40; .1043; t -.16 | 66; 92.42/88.90; +3.52; +0.34; .0748; t 1.10 | 0 | UNTESTABLE |
| NHL <=1.5c | 0 | 465; 90.97/88.41; +2.56; +1.54; .0827; t 1.68 | 778; 88.82/88.84; -0.02; -1.31; .0994; t -.02 | UNTESTABLE |
| NHL 1.5–3c | 0 | 236; 88.56/89.14; -0.58; -2.45; .0989; t -.29 | 642; 89.25/88.95; +0.30; -1.60; .0961; t .22 | UNTESTABLE |
| NHL >3c | 0 | 1; 100/92.00; +8.00; +5.94; .0064; tiny | 81; 85.19/88.89; -3.70; -7.09; .1240; t -.70 | UNTESTABLE |
| NCAAB <=1.5c | 1429; 89.85/89.48; +0.38; -0.83; .0884; t .33 | 1605; 89.03/88.96; +0.07; -1.20; .0962; t .07 | 1610; 89.32/89.45; -0.14; -1.39; .0944; t -.16 | KILL train |
| NCAAB 1.5–3c | 265; 88.30/89.51; -1.21; -3.11; .1043; t -.46 | 3947; 89.36/89.25; +0.11; -1.89; .0942; t .18 | 3059; 89.05/89.67; -0.62; -2.57; .0969; t -.87 | KILL train |
| NCAAB >3c | 310; 79.03/76.68; +2.35; -11.48; .1624; t .93 | 4092; 87.15/87.12; +0.02; -5.07; .1129; t .03 | 1161; 89.66/87.20; +2.46; -1.91; .0905; t 2.15 | KILL train |
| NCAAF <=1.5c | 316; 91.14/90.08; +1.06; -0.03; .0801; t .51 | 5258; 88.86/89.22; -0.36; -1.66; .0982; t -.47 | 0 | KILL train |
| NCAAF 1.5–3c | 106; 90.57/88.52; +2.04; +0.25; .0840; t .72 | 2016; 87.80/88.83; -1.03; -3.04; .1057; t -1.03 | 0 | UNTESTABLE (train dates 8) |
| NCAAF >3c | 101; 85.15/77.04; +8.10; -6.38; .1093; t 3.29 | 3019; 84.20/83.46; +0.74; -7.76; .1312; t .73 | 0 | UNTESTABLE (train dates 8) |

**Reading.** Width is not monotone in accuracy/calibration; e.g. NBA <=1.5c test cal −2.41pp while holdout +? mixed; NCAAB >3c shows positive mid calibration (+2.35pp train, +2.46pp holdout) yet negative ROI (−11.48% train, −1.91% holdout) because mid is far below ask (ask 0.886 vs mid 0.767). NCAAF >3c has +8.10pp over mid train t 3.29 but ask 0.903 vs mid 0.770, ROI −6.38%/−7.76%, train only 8 dates (<10) and no holdout. **Do not use width as a probability adjustment or blanket filter; keep it as `MARKUP_WIDE` telemetry and the tighter-book tie-break when mids are within 0.5c.** Width classes that passed sample floor fail train calibration (NCAAB all widths, NCAAF <=1.5c).

### 4.3 Real-quote player dependence (extension of CLA-777 K-F1/K-F4)

Primary player exposure = safest quote per `(game, player, stat_family, side)`; nested lines intentionally use multiple lines of the same exposure. Same-game pairs restricted to same side; R and rho computed vs tight mid; game-clustered SE for same-game, date-clustered for cross-game control.

| Sport / pair class | Split | Pairs / games / dates | Joint / expected misses | R | rho (SE) | Label |
|---|---|---|---:|---:|---:|---|
| NBA same-team diff player, same side | holdout | 39206 / 109 / 17 | 437 / 488.68 | 0.894 | -0.0013 (0.0044) | K-F4 CONSISTENT |
| NBA opponent diff player, same side | holdout | 45468 / 109 / 17 | 465 / 566.25 | 0.821 | -0.0074 (0.0055) | OPPONENT NEAR INDEPENDENT |
| NBA same-player diff-stat, same side | holdout | 5513 / 109 / 17 | 130 / 67.84 | 1.916 | +0.1367 (0.0203) | SAME-PLAYER DEPENDENCE |
| NBA same-player nested, same stat/side | holdout | 108 / 68 / 17 | 5 / 1.10 | 4.541 | +0.4552 (0.1671) | NESTED-LINE DEPENDENCE |
| NBA cross-game placebo | holdout | 5932 / 108 / 16 | 61 / 76.37 | 0.799 | +0.0058 (0.0124) | PLACEBO NEAR ZERO |
| NFL same-team diff player, same side | train | 511 / 7 / 2 | 2 / 2.60 | 0.770 | +0.0104 (0.0230) | K-F4 CONSISTENT |
| NFL same-team diff player, same side | test | 6853 / 63 / 27 | 40 / 38.15 | 1.048 | +0.0139 (0.0122) | K-F4 CONSISTENT |
| NFL opponent diff player, same side | test | 7889 / 63 / 27 | 45 / 44.52 | 1.011 | +0.0087 (0.0103) | OPPONENT NEAR INDEPENDENT |
| NFL same-player diff-stat, same side | test | 347 / 63 / 27 | 0 / 1.93 | 0.000 | -0.0959 (0.0214) | WEAK / INCONCLUSIVE |
| NFL same-player nested, same stat/side | test | 6364 / 63 / 27 | 359 / 61.28 | 5.859 | +0.5484 (0.0630) | NESTED-LINE DEPENDENCE |
| NFL cross-game placebo | test | 1250 / 48 / 10 | 5 / 9.57 | 0.523 | +0.0163 (0.0207) | PLACEBO NEAR ZERO |
| NHL same-team diff player, same side | holdout | 2682 / 99 / 14 | 73 / 32.46 | 2.249 | +0.1557 (0.0418) | K-F1/F4 DEPENDENCE REVIEW |
| NHL opponent diff player, same side | holdout | 2816 / 99 / 14 | 28 / 34.46 | 0.813 | -0.0178 (0.0310) | OPPONENT NEAR INDEPENDENT |
| NHL cross-game placebo | holdout | 1058 / 99 / 14 | 2 / 12.39 | 0.161 | -0.0951 (0.0229) | PLACEBO DEPENDENCE REVIEW |

- **K-F1 one leg per player is strongly supported.** NBA nested lines rho 0.455 and NFL nested lines 0.548; NBA different-stat 0.137. Stacking a player's stat families or rungs on one ticket is a single game-script bet; never count them as independent.
- **K-F4 same-team different-player is supported in NBA and NFL** (rho within ±0.03; 109 and 63/69 games). No teammate-news cap or boost is added; CLA-777's news null already stood.
- **NHL same-team different-player is not independent for the rows available** (rho +0.156, R 2.25), but 1,058 of 1,059 NHL player rows are NO points ceilings, which is the CLA-782 same-team NO-points stack. This reinforces the live guard's block on player NO ceilings and the T-GAME cap; it is not a reason to drop K-F4 for mixed YES/NO props, which this extract does not contain.
- **Opponent pairs are near independent** in all three sports. The NHL cross-game placebo is negative/unstable with only 14 dates and deterministic pairing; treat it as inconclusive/placebo-diagnostic and do not build a selection rule from it.
- **Sample limits:** NBA/NHL have no train rows; NFL train has 7 games/2 dates; NHL has only one stat family (`NHL Points`) and almost all NO. K-F4 outside NBA is a forward-shadow confirmation, not live authorization.

### 4.4 Dabble 16-leg proxy slips with and without width filter

One deterministic slip per sport-date where feasible: dedupe exposure, rank by highest mid, select exactly 16 with max 3/game, max 1/player and max 1 game Total/Spread market per game; `width_le3c` restricts pool to `ask-bid <=3c`. Predicted = product of mids; won = all 16 hit. Overlap dates are not independent live entries.

| Sport | Split | Full slips / all-hit% / product% / cal pp / Brier / t | Width<=3c slips / all-hit% / product% / cal pp / Brier / t |
|---|---|---:|---:|
| NBA | test | 16 / 25.00 / 37.31 / -12.31 / .2025 / -1.10 | 16 / 25.00 / 37.31 / -12.31 / .2025 / -1.10 |
| NBA | holdout | 11 / 36.36 / 39.05 / -2.68 / .2263 / -0.18 | 11 / 36.36 / 39.03 / -2.67 / .2262 / -0.18 |
| NFL | train | 1 / 0.00 / 40.24 / -40.24 / .1619 / n/a | 1 / same |
| NFL | test | 4 / 0.00 / 39.29 / -39.29 / .1545 / tiny | 4 / same |
| NFL | holdout | 2 / 50.00 / 38.97 / +11.03 / .2663 / 0.22 | 2 / same |
| NHL | test | 13 / 15.38 / 23.35 / -7.97 / .1433 / -0.75 | 13 / 15.38 / 23.27 / -7.89 / .1429 / -0.74 |
| NHL | holdout | 11 / 18.18 / 30.38 / -12.20 / .1583 / -1.02 | 11 / 18.18 / 30.37 / -12.19 / .1585 / -1.02 |
| NCAAB | train | 22 / 27.27 / 15.61 / +11.66 / .1920 / 1.27 | 12 / 41.67 / 21.23 / +20.43 / .2777 / 1.40 |
| NCAAB | test | 27 / 33.33 / 35.22 / -1.88 / .2235 / -0.20 | 26 / 34.62 / 34.32 / +0.29 / .2337 / 0.03 |
| NCAAB | holdout | 19 / 21.05 / 36.40 / -15.35 / .1854 / -1.62 | 18 / 22.22 / 36.31 / -14.09 / .1896 / -1.41 |
| NCAAF | train | 6 / 16.67 / 27.73 / -11.06 / .1458 / -0.68 | 5 / 20.00 / 32.91 / -12.91 / .1742 / -0.65 |
| NCAAF | test | 10 / 50.00 / 39.53 / +10.47 / .2588 / 0.63 | 10 / 50.00 / 39.53 / +10.47 / .2588 / 0.63 |
| NCAAF | holdout | 0 | 0 |
| MLB | all | 0 | 0 |

**Reading.** As in the prior Dabble calibration work: product-of-mid is not reliable for 16 legs at these sample sizes; width filter does not consistently improve all-hit calibration or Brier (NCAAB train looks better but test/holdout remains negative; sample shrinks). Exact 16, max 3/game, max 1/player, no player NO ceilings and no auto cash-out remain mandatory; no Dabble rule is nominated.

### 4.5 Combo multiplier efficiency with CLA-728/777 markup

Gross multiple = product of `1/ask`. CLA-728/777 shadow model (from CLA-777, in-sample fit): `e = -0.1088 + 0.0039*n + 0.0757*ln(fair) + 0.818*live_share`, `ln(realized) = ln(fair) - e`; live_share forced 0 under L1.

| Average ask | Legs 100x | 250x | 500x | 1000x | Max gross at 35 legs |
|---:|---:|---:|---:|---:|---:|
| 0.85 | 29 | 34 | 39 | 43 | 295.35x |
| 0.90 | 44 | 53 | 59 | 66 | 39.95x |
| 0.92 | 56 | 67 | 75 | 83 | 18.51x |
| 0.95 | 90 | 108 | 122 | 135 | 6.02x |

| Legs N | Max avg ask 100x | 250x | 500x | 1000x |
|---:|---:|---:|---:|---:|
| 20 | 0.7943 | 0.7588 | 0.7329 | 0.7079 |
| 25 | 0.8318 | 0.8018 | 0.7799 | 0.7586 |
| 30 | 0.8577 | 0.8319 | 0.8129 | 0.7943 |
| 35 | 0.8767 | 0.8541 | 0.8373 | 0.8209 |

**Worked dollar examples (illustrative):**
- **30-leg 85c ticket, $2.50:** gross fair = `0.85^-30 = 131.05x`; gross after illustrative 7% profit fee = 121.95x; CLA-728/777 realized model = **89.86x** pregame (live_share 0), **59.70x** at 0.5, **39.66x** at 1.0. At ask-calibrated p=0.85^30=0.7631%, expected return = **$1.71 / $1.14 / $0.76** on $2.50. Live is blocked by L1; this is shadow pricing telemetry only.
- **35-leg 100x mix, $5.00:** 20 star (0.92, p 0.91) + 9 booster (0.90, p 0.89) + 6 breakout (0.70, p 0.68) = gross **116.27x**, modeled realized **78.90x** pregame / **52.42x** at 0.5 / **34.82x** at 1.0; independence joint hit 0.005253; expected return **$2.07 / $1.38 / $0.91** on $5 (all below the $5 stake).
- **35-leg 250x mix, $5.00:** 18 star + 8 booster + 9 breakout = gross **258.22x**, modeled realized **164.96x** / **109.59x** / **72.80x**; joint hit 0.002241; expected return **$1.85 / $1.23 / $0.82** on $5.
- **Exposure-cap example:** Player A has $40 exposure, cap $50, $15 stake at 500x -> would be $55; B ($10 existing, 500x, p_cal .94) and C (500x, p_cal .95) fit; D is 1000x. Router selects **C at 500x**, `rung_changed=false`, exposure after $15. If no 500x substitute exists, returns `VETO_EXPOSURE_CAP_NO_SUBSTITUTE` and `do_not_drop_rung=true`; never move to 1000x/tighter rung.
- **Dabble pair example:** 16 independent legs at p=0.90 -> all-hit 18.53%; three opposite-direction pairs at CLA-782 R=0.30 -> 18.15%; three same-direction stacks R=1.60 -> 18.87%, R=2.36 -> 19.30%. At $5 flat stake this is hit-rate arithmetic only; no Dabble payout/EV claim.
- **Width tie-break example:** two candidate legs within 0.5c of mid; one width 1.2c, one 3.5c. Choose the 1.2c book and flag the ticket `MARKUP_WIDE` if mean width >3c; do not change p_leg or reject the leg solely for width unless a same-or-better p_leg replacement exists.

## 5. Shadow output schema, pre-bet and post-mortem audit

One JSON row per event (leg/ticket/slip), `action="log_only"`, `shadow_stake_usd=0.0` until promotion. Required fields (`SHADOW_SCHEMA_FIELDS` in `analyze.py`):

```json
{
  "schema_version": "cla822.source_status_live.v1",
  "as_of_utc": 1798567200,
  "run_id": "string",
  "slate_date": "YYYY-MM-DD",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "platform": "kalshi|dabble",
  "ticket_id": "string",
  "stake_dollars": 5.0,
  "protected_picks_enabled": true,
  "auto_cashout_off": true,
  "live_share": 0.0,
  "earliest_lead_min": 45.0,
  "max_book_age_s": 22,
  "commence_source": "odds_api|kalshi_fallback",
  "espn_tier": "CONFIRMED|QUESTIONABLE|DOUBTFUL|OUT|NONE",
  "espn_snapshot_age_min": 48,
  "steam_60": -0.025,
  "mean_width_c": 1.8,
  "flag_markup_wide": false,
  "fair_x": 131.0,
  "pred_realized_x": 89.9,
  "legs": [
    {"leg_id": "string", "ticker": "KX...", "side": "yes|no",
     "is_player_prop": true, "stat_family": "string", "team": "string",
     "bid": 0.90, "ask": 0.92, "mid": 0.91, "width_c": 2.0,
     "quote_minutes_before_start": 45.0, "p_leg": 0.91,
     "archetype": "protected_star_floor|right_tail_breakout|extreme_tail_total_booster|extreme_tail_spread_booster|other",
     "vetoes": [], "outcome": null}
  ],
  "vetoes": [],
  "pair_classes": {"same_team_diff_player": 0, "same_player_nested": 0, "game_total_spread_same": 0},
  "max_legs_per_game": 3,
  "exposure_checks": {"player_cap_usd": 50.0, "game_cap_usd": 100.0, "slate_cap_usd": 250.0, "substitutions": [], "rung_changed": false},
  "action": "log_only",
  "shadow_stake_usd": 0.0,
  "pre_bet_checks": {"guard_errors": [], "book_age_ok": true, "protected_rule_ok": true, "live_phase_blocked": true},
  "postmortem": {"outcomes": [], "hit_rate": null, "calibration": null, "brier_mid": null, "veto_false_negatives": 0}
}
```

**Pre-bet checks (hard):** verify core-6 single sport; no NCAAB live; pregame phase/commence; book age <=60s; bid >=0.30; width <=8c; price 80–99c; Protected Picks true on Kalshi; case-sensitive `*PROT` and >=96c on every YES player prop; no player NO ceilings live; USD positive <=2 decimals; auto cash-out OFF; Kalshi 1–35 legs; Dabble exactly 16; max 3/game, max 1/player, max 1 line/game, max 1 total/game, max 2/team and max 2 same-team stacks; exposure caps with same-rung substitution; no padding, no override to tighter rung.

**Post-mortem:** grade each leg from settled outcome only (never cash-out field); log `hit - mid`, Brier, calibration and clustered t by sport × archetype × timing/width band × split; log pair `rho`/`R` and veto false-positive/false-negative cost; log all-hit/Brier for Dabble slips without treating overlapping slips as independent; log `live_share`, `book_age_s`, width, steam, `pred_realized_x` vs actual fill/payout; enforce `fill/fair >=0.60` (never silently relax; explicit under-target exception); report cap substitutions and verify `rung_changed=false`.

## 6. Promotion criteria, kill rules and multiple testing

Standing **forward promotion bar: t ≥ 3**. Historical exploratory nomination gate is train n>=100/games>=30/dates>=10, train calibration >0 with clustered t_cal >=1.645, test and holdout calibration >0 and populated; no rule met it here.

| Item | Promotion requirement | Kill / hold |
|---|---|---|
| Timing/source-status selection rule | Forward shadow separate by sport, >=300 legs/30 dates/100 games, calibration t ≥3 vs tight mid, positive Brier skill and positive ROI after ask+fee | Kill if forward t_cal <0 or Brier worse; keep timing as execution timing only, not probability |
| Width selection/probability adjustment | Not proposed. Only `MARKUP_WIDE` / tighter-book tie-break; promote width only after >=60 new pregame fills with per-leg bid/ask and width slope t≥3 out of sample (CLA-777) | Kill any width probability multiplier; do not blanket-filter >3c without replacement check |
| K-F1 one leg/player | Already confirmed in NBA/NFL nested/stat dependence; keep hard veto in live/shadow | No stacking; same-player candidate only replaces, never adds |
| K-F4 same-team different-player | NBA/NFL consistent within ±0.03 on >=40 games; NHL NO points not (rho +0.156) and live player NO block remains. Forward NHL/NFL mixed YES/NO check: within ±0.03 on >=40 games each | Keep no teammate cap/boost; keep no player NO ceilings live; recheck after forward shadow |
| Hemisphere/opponent pair | Near independent in NBA/NFL/NHL; no veto | Kill if forward opponent \|rho\|>0.05 with clustered CI excluding 0 |
| Dabble 16-leg slip | Forward shadow >=100 slips across >=30 dates per sport, all-hit calibration positive and t≥3, Brier no worse than product-mid, exact16/caps clean; NCAAB excluded | Kill if calibration t<0 at n>=100 or two consecutive 4-week windows negative; never fill to 16 with weaker rung/leg |
| Live/sharp layer (L-G0..L4) in placer | Blaine sign-off; shadow rows on >=10 forward slates showing no lost compliant supply except intended blocks, same-rung swaps, no `rung_changed=true` | No live deployment from research; any probability adjustment rejected |
| CLA-728/777 markup/ladder term | Shadow accounting only; forward refit requires unsealed fills with t≥3; fill/fair >=60% never relaxed | Do not display gross targets as +EV; stop if realized/markup drift exceeds model bands |

All 79 new variants are recorded in `variant_ledger.csv`; cumulative global index 4,378 gives two-sided Bonferroni z 4.235. The historical extract ends 2026-12-26; forward shadow must use strictly new unsealed dates and only pre-prediction information. No live change, bet, RFQ, production edit or remote push was made.

## 7. Verified vs hypothesised / limits

**Verified on local data:** SHA-256 and strict per-sport filtering; ticker/token counts; date cap and split counts; timing and width bucket counts; fee/mid/Brier/ROI and game/date clustered SE; 79 variants (237 ledger rows) and exact key values; real-quote player dependence by sport and class; deterministic exact-16 proxy slips with and without width filter; CLA-728/777 markup arithmetic, in-play shadow sensitivity and ladder ceilings; prototype guards, `*PROT`/96c/1–35/16-leg rules and achievable same-rung exposure substitution.

**Hypothesised / limits:** local data is only Kalshi 85–95c pregame quotes; no live phase, commence UTC, book-read timestamps, sharp quotes, steam deltas, injury snapshots, RFQ fill/fair or actual ticket payouts. All rows are pregame (`live_share=0`), so CLA-777's in-play tax is applied only as shadow arithmetic, not re-estimated. No local row reaches the 96c live `*PROT` floor and historical tickers carry no `*PROT` suffix; suffix/floor enforcement is a payload guard, not a historical fact. NBA/NHL have zero train rows, NFL train is thin, NCAAF has no December holdout, NCAAB/NCAAF have no player props, MLB has zero rows. Player pair tests are high-price 85–95c same-side pairs with small NFL/NHL samples; NHL is almost entirely NO points ceilings and cross-game placebo is unstable. Dabble slips overlap dates and are not independent live slips. CLA-728/777 markup coefficients are inherited in-sample model parameters, not newly fitted; illustrative probabilities/asks are assumptions. `p_leg` changes for no rule; all worked examples are research arithmetic, not observed outcomes. Nothing goes live without Blaine's approval.
