# NFL factor round (`nfl_situ`) — results

Run 2026-10-21 (PT). Prereg commit `19d0d08` (+ pre-results amendment A1, commit `28ea966`), both before any outcome
join. Reproduce: `python3 -m nfl_factors.fetch && OPENBLAS_NUM_THREADS=1 python3 -m nfl_factors.run && python3 -m nfl_factors.report`.
Machine-readable: `results.json`. Costs: **Odds API credits 0, Firecrawl credits 0, Codex 0, Treg $0** (all data were
free nflverse GitHub release assets already used by nflreadr, plus the existing R2 prop cache).

**Clerical correction:** PREREG §3 states "53 tests" for props, but the enumerated list (binding) has **55**; the family
is therefore 84 + 30 + 55 + 24 + 12 + 2 = **207** tests, all in one BH pass at q = 0.10.

## Verdict

**Zero survivors (0/207; every q = 1.000).** Strongest counterargument to "these factors don't matter": many of them do
move outcomes in-sample (table at the end) — but the closing line already prices them, so no factor shifted
out-of-sample probability enough to pay the vig. Confidence: **high** that none of these is a standalone edge at NFL
closing prices; **medium** that combinations can't help (combined models lost to the market on log loss in every market).

| Family | Tests | With ≥1 bet | N ≥ 300 | Positive ROI | Smallest p (test, N, ROI) |
|---|---:|---:|---:|---:|---|
| Spread single-factor (2010–2026) | 42 | 31 | 4 | 13 | S-CLKL (west-coast night) 201 bets, +10.1%, p 0.064 |
| Moneyline single-factor (timing unverified) | 42 | 35 | 2 | 8 | S-OT (prev game OT) 363, +13.0%, p 0.029 |
| Total single-factor | 30 | 26 | 6 | 10 | T-INJDEF (starters out) 50, +18.3%, p 0.089 |
| Prop single-factor (2024–2025) | 55 | 31 | 2 | 10 | P-CLOCK rush yds 156 / 56 games, +11.4%, p 0.050 |
| Combined ridge/LightGBM | 24 | 24 | 24 | 9 | C-ML-lgbm-e05 1,982, +3.0%, p 0.111 |
| High-confidence (model side ≥ 70%) | 12 | 12 | 2 | 6 | HC-SPREAD-ridge 96, +15.7%, p 0.044, **0 bets in 2025+** |
| Alt-line distribution (calibration) | 2 | 2 | 2 | 0 | A-TOTAL: our shifted distribution *worse* than plain empirical |

46 tests placed zero bets: with ridge shrinkage and earlier-season fits, the factor never moved the probability ≥ 3
points. That is itself the finding: the market-residual signal from each factor is under 3 points.

## Calibration: does a predicted 80% hit 80%? (combined models, out of sample)

- **Moneyline is the only place 80% legs exist** (heavy favorites). The **market** is well calibrated there: closing
  no-vig 0.842 → realized 0.851 (N 390); 0.747 → 0.763 (N 1,066). **Our model is overconfident**: predicted 0.84 → hit
  0.807 (ridge, N 564); 0.92 → 0.87 (N 82). So for ML parlay legs, the de-vigged close is the better probability.
- **Spreads, totals, props never reach 80%** at the main line (market side probs sit at 0.50–0.64). When our model says
  70%+ on a spread/total/prop, realized is 0.42–0.65 — i.e., closer to the 50% market than to the model.
- **Calibrated gap (model − no-vig implied) buckets** (full tables below): in every market, realized hit rates in the
  10–20 and 20+ point buckets sit near the implied probability, not the model's. Example spread ridge: 10–20 pt gaps,
  model 0.637, implied 0.501, **realized 0.479 [0.441, 0.518]**; total ridge 20+: model 0.727, realized 0.442. **Big gaps
  versus closing lines are model error.** The few buckets with realized > implied have CIs that include the implied value.
- Out-of-sample log loss, model minus market (negative = worse): spread −0.009, total −0.006, ML −0.008, receptions
  −0.006, rec yds −0.004, rush yds −0.005 (ridge); all CIs exclude or touch 0 on the losing side. Injury/size-augmented
  2022+ variant: same (−0.002 to −0.007).

## Where real big gaps can plausibly exist (not at the close)

1. **Alt-line ladders priced off a too-fat Normal.** Measured fact (2020–2026, N ≈ 1,700 games): the margin-minus-spread
   residual SD is **12.2–12.8**, down from 13.8 in 2006–09; the commonly used 13.86 Normal overstates alt-tail probability:
   P(|margin − spread| > 7) real **0.526** vs Normal-13.86 **0.614**; > 10: 0.388 vs 0.471; > 14: 0.239 vs 0.312. In the
   2010–26 OOS strike table, P(home margin > spread − 7) realized 0.726 vs Normal 0.693 and P(> spread + 7) 0.267 vs 0.307.
   If a venue (Kalshi alt ladders, soft-book alt menus) prices alt spreads with a 13.5–14 SD Normal, **buying points is
   underpriced by ~3–4 pts and long alt (laying more) is overpriced by ~4 pts** — the gap Blaine wants. Totals show the
   same direction but smaller (≤ 2 pts). **Untested against real prices**: we have no historical NFL alt-ladder prices.
   This is the #1 forward test (see Next).
2. **Stale lines after Friday injury reports** (soft books / Dabble). T-INJDEF/T-INJOFF and S-INJ* point the right way
   in-sample (starters out → over at the close, curiously) but N is tiny (2022+ only); closing lines absorb it.
3. **Weather before the forecast is priced.** Realized wind is the largest in-sample totals factor (−4.4 pts at ~20 mph),
   OOS T-WIND +4.9% on 242 bets (p 0.22, 2025+ −9.4%). Realized wind is a PROXY; the edge, if any, is betting the
   forecast early, before the close moves.
4. Low-attention markets (kicker points, longest reception, team totals) — no historical prices here.

## Factor effect sizes (descriptive, **in-sample**, all seasons ≤ 2025 — not evidence of edge)

Single-feature offset fits on all data; "shift" = change in cover/over probability at +2 SD from a 50% line. These
tell you which factors the close under/over-weights historically, for pick reasons. Largest: T-WIND −4.4 (under),
T-INJDEF +4.5, T-INJOFF +3.9, P-TURF rush +3.9 (over on turf), P-PACE yds −3.9 (slower → under), P-CLOCK rush −3.8,
P-VACATE rush −3.6 (vacated carries are over-credited by the line), P-DOMECOLD rec/yds −3.5 (dome team in the cold →
under), S-SHORT spread +5.1, S-GO4 spread +3.1 (aggressive 4th-down coaches cover), S-CLKL +3.0 (west team at night),
S-LEAD +2.9, T-PEN +2.9 (flag-heavy teams → over), P-SHORT rec +2.5, P-HEIGHT yds +2.1 (taller WR vs CBs → over).

| Test | market | train rows (all seasons ≤ 2025) | β (logit per SD) | shift at +2 SD from p=0.5 (pts) |
|---|---|---:|---:|---:|
| S-REST | spread | 4734 | +0.0079 | +0.39 |
| S-REST | ml | 4842 | +0.0216 | +1.08 |
| S-SHORT | spread | 4734 | +0.1025 | +5.11 |
| S-SHORT | ml | 4842 | -0.0062 | -0.31 |
| S-BYE | spread | 4734 | +0.0063 | +0.31 |
| S-BYE | ml | 4842 | +0.0301 | +1.51 |
| S-MINI | spread | 4734 | +0.0156 | +0.78 |
| S-MINI | ml | 4842 | -0.0138 | -0.69 |
| S-OT | spread | 4734 | -0.0399 | -1.99 |
| S-OT | ml | 4842 | -0.0807 | -4.03 |
| S-PMARG | spread | 4455 | -0.0364 | -1.82 |
| S-PMARG | ml | 4561 | -0.0015 | -0.07 |
| S-TRAV | spread | 4734 | -0.0122 | -0.61 |
| S-TRAV | ml | 4842 | -0.0250 | -1.25 |
| S-TZ | spread | 4734 | -0.0150 | -0.75 |
| S-TZ | ml | 4842 | -0.0061 | -0.30 |
| S-CLKE | spread | 4734 | +0.0088 | +0.44 |
| S-CLKE | ml | 4842 | -0.0120 | -0.60 |
| S-CLKL | spread | 4734 | +0.0608 | +3.03 |
| S-CLKL | ml | 4842 | +0.0110 | +0.55 |
| S-ALT | spread | 4734 | -0.0082 | -0.41 |
| S-ALT | ml | 4842 | +0.0117 | +0.59 |
| S-SURF | spread | 4692 | +0.0268 | +1.34 |
| S-SURF | ml | 4798 | +0.0226 | +1.13 |
| S-INTL | spread | 4734 | +0.0127 | +0.63 |
| S-INTL | ml | 4842 | +0.0151 | +0.75 |
| S-DIVDOG | spread | 4734 | +0.0242 | +1.21 |
| S-DIVDOG | ml | 4842 | -0.0086 | -0.43 |
| S-REV | spread | 4734 | +0.0455 | +2.27 |
| S-REV | ml | 4842 | +0.0206 | +1.03 |
| S-EPA | spread | 4734 | -0.0222 | -1.11 |
| S-EPA | ml | 4842 | +0.0217 | +1.08 |
| S-SR | spread | 4734 | -0.0008 | -0.04 |
| S-SR | ml | 4842 | +0.0295 | +1.47 |
| S-TRAIL7 | spread | 4734 | -0.0250 | -1.25 |
| S-TRAIL7 | ml | 4842 | +0.0100 | +0.50 |
| S-TRAIL14 | spread | 4734 | -0.0059 | -0.29 |
| S-TRAIL14 | ml | 4842 | -0.0178 | -0.89 |
| S-LEAD | spread | 4734 | +0.0586 | +2.92 |
| S-LEAD | ml | 4842 | +0.0296 | +1.48 |
| S-GO4 | spread | 4734 | +0.0629 | +3.14 |
| S-GO4 | ml | 4842 | +0.0401 | +2.00 |
| S-PRESS | spread | 4734 | -0.0382 | -1.91 |
| S-PRESS | ml | 4842 | -0.0382 | -1.91 |
| S-EXPL | spread | 4734 | -0.0201 | -1.00 |
| S-EXPL | ml | 4842 | +0.0133 | +0.67 |
| S-RZ | spread | 4734 | +0.0040 | +0.20 |
| S-RZ | ml | 4842 | +0.0027 | +0.13 |
| S-TO | spread | 4734 | +0.0137 | +0.68 |
| S-TO | ml | 4842 | +0.0307 | +1.54 |
| S-FUM | spread | 4734 | -0.0225 | -1.13 |
| S-FUM | ml | 4842 | -0.0063 | -0.31 |
| S-ONE | spread | 4455 | -0.0159 | -0.79 |
| S-ONE | ml | 4561 | +0.0102 | +0.51 |
| S-PYTH | spread | 4455 | -0.0205 | -1.03 |
| S-PYTH | ml | 4561 | +0.0115 | +0.58 |
| S-PEN | spread | 4734 | -0.0156 | -0.78 |
| S-PEN | ml | 4842 | +0.0137 | +0.69 |
| S-QBCHG | spread | 4455 | +0.0076 | +0.38 |
| S-QBCHG | ml | 4561 | -0.0425 | -2.12 |
| S-QBEXP | spread | 4734 | -0.0102 | -0.51 |
| S-QBEXP | ml | 4842 | +0.0299 | +1.49 |
| S-HFA | spread | 4734 | +0.0308 | +1.54 |
| S-HFA | ml | 4842 | +0.0309 | +1.54 |
| S-COACH | spread | 4734 | -0.0285 | -1.43 |
| S-COACH | ml | 4842 | -0.0421 | -2.10 |
| S-TANK | spread | 4734 | +0.0021 | +0.11 |
| S-TANK | ml | 4842 | -0.0397 | -1.99 |
| S-KICK | spread | 4734 | -0.0383 | -1.91 |
| S-KICK | ml | 4842 | -0.0008 | -0.04 |
| S-PRIME | spread | 4734 | +0.0370 | +1.85 |
| S-PRIME | ml | 4842 | +0.0321 | +1.61 |
| S-INJOL | spread | 1534 | +0.0213 | +1.07 |
| S-INJOL | ml | 1563 | -0.0378 | -1.89 |
| S-INJSK | spread | 1534 | +0.0290 | +1.45 |
| S-INJSK | ml | 1563 | -0.0272 | -1.36 |
| S-INJDB | spread | 1534 | -0.0249 | -1.24 |
| S-INJDB | ml | 1563 | +0.0169 | +0.84 |
| S-INJFR | spread | 1534 | +0.0123 | +0.61 |
| S-INJFR | ml | 1563 | +0.0208 | +1.04 |
| S-OLWT | spread | 1534 | -0.0237 | -1.19 |
| S-OLWT | ml | 1563 | -0.0291 | -1.45 |
| S-WRHT | spread | 1507 | -0.0272 | -1.36 |
| S-WRHT | ml | 1535 | +0.0221 | +1.10 |
| T-PACE | total | 4795 | -0.0418 | -2.09 |
| T-NOH | total | 4795 | -0.0082 | -0.41 |
| T-PROE | total | 4795 | +0.0111 | +0.55 |
| T-OEPA | total | 4795 | -0.0068 | -0.34 |
| T-DEPA | total | 4795 | -0.0661 | -3.30 |
| T-EXPL | total | 4795 | -0.0461 | -2.30 |
| T-RZ | total | 4795 | -0.0020 | -0.10 |
| T-TRAIL | total | 4795 | +0.0062 | +0.31 |
| T-GO4 | total | 4795 | +0.0096 | +0.48 |
| T-PRESS | total | 4795 | -0.0457 | -2.29 |
| T-PEN | total | 4795 | +0.0582 | +2.91 |
| T-KICK | total | 4795 | -0.0538 | -2.69 |
| T-WIND | total | 4570 | -0.0879 | -4.38 |
| T-COLD | total | 4570 | +0.0275 | +1.38 |
| T-PREC | total | 4793 | -0.0490 | -2.45 |
| T-WINDPROE | total | 4570 | -0.0072 | -0.36 |
| T-DOME | total | 4795 | +0.0433 | +2.16 |
| T-ALT | total | 4795 | +0.0036 | +0.18 |
| T-TURF | total | 4751 | +0.0516 | +2.58 |
| T-SHORT | total | 4795 | -0.0014 | -0.07 |
| T-THU | total | 4795 | +0.0101 | +0.51 |
| T-PRIME | total | 4795 | -0.0343 | -1.72 |
| T-DIV | total | 4795 | -0.0528 | -2.64 |
| T-TRAV | total | 4795 | +0.0374 | +1.87 |
| T-REFP | total | 4384 | -0.0390 | -1.95 |
| T-REFPEN | total | 4384 | +0.0296 | +1.48 |
| T-QBCHG | total | 4515 | -0.0191 | -0.96 |
| T-INJOFF | total | 1551 | +0.0775 | +3.87 |
| T-INJDEF | total | 1551 | +0.0899 | +4.48 |
| T-HT | total | 1523 | +0.0274 | +1.37 |
| P-SHORT | rec | 6260 | +0.0501 | +2.50 |
| P-SHORT | yds | 6595 | +0.0146 | +0.73 |
| P-SHORT | rush | 3144 | +0.0302 | +1.51 |
| P-WIND | rec | 5886 | -0.0460 | -2.30 |
| P-WIND | yds | 6197 | -0.0694 | -3.47 |
| P-WIND | rush | 2957 | -0.0102 | -0.51 |
| P-DOMECOLD | rec | 6260 | -0.0705 | -3.52 |
| P-DOMECOLD | yds | 6595 | -0.0696 | -3.47 |
| P-TZ | rec | 6260 | -0.0279 | -1.39 |
| P-TZ | yds | 6595 | -0.0338 | -1.69 |
| P-TZ | rush | 3144 | -0.0518 | -2.59 |
| P-CLOCK | rec | 6260 | -0.0107 | -0.53 |
| P-CLOCK | yds | 6595 | -0.0171 | -0.85 |
| P-CLOCK | rush | 3144 | -0.0758 | -3.78 |
| P-VACATE | rec | 6260 | +0.0079 | +0.39 |
| P-VACATE | yds | 6595 | +0.0258 | +1.29 |
| P-VACATE | rush | 3144 | -0.0716 | -3.58 |
| P-CB1 | rec | 3217 | -0.0364 | -1.82 |
| P-CB1 | yds | 3362 | +0.0286 | +1.43 |
| P-OLOUT | yds | 6595 | +0.0159 | +0.80 |
| P-OLOUT | rush | 3144 | +0.0089 | +0.44 |
| P-HEIGHT | rec | 4627 | -0.0130 | -0.65 |
| P-HEIGHT | yds | 4862 | +0.0425 | +2.12 |
| P-PACE | rec | 6260 | -0.0472 | -2.36 |
| P-PACE | yds | 6595 | -0.0778 | -3.88 |
| P-PACE | rush | 3144 | -0.0165 | -0.82 |
| P-PROE | rec | 6260 | +0.0019 | +0.10 |
| P-PROE | yds | 6595 | +0.0354 | +1.77 |
| P-PROE | rush | 3144 | +0.0043 | +0.21 |
| P-FUNNEL | rec | 6260 | +0.0136 | +0.68 |
| P-FUNNEL | yds | 6595 | +0.0131 | +0.66 |
| P-FUNNEL | rush | 3144 | -0.0128 | -0.64 |
| P-PRESSADOT | yds | 6591 | +0.0238 | +1.19 |
| P-DEEP | yds | 6591 | +0.0276 | +1.38 |
| P-STUFF | rush | 3144 | -0.0177 | -0.88 |
| P-TRAILPROE | rec | 6260 | -0.0148 | -0.74 |
| P-TRAILPROE | yds | 6595 | +0.0085 | +0.43 |
| P-TRAILPROE | rush | 3144 | +0.0339 | +1.70 |
| P-GO4 | rec | 6260 | -0.0194 | -0.97 |
| P-GO4 | yds | 6595 | -0.0254 | -1.27 |
| P-GO4 | rush | 3144 | +0.0056 | +0.28 |
| P-BLITZ | rec | 3007 | +0.0161 | +0.81 |
| P-BLITZ | yds | 3196 | +0.0262 | +1.31 |
| P-MANZONE | yds | 4121 | -0.0152 | -0.76 |
| P-DIV | rec | 6260 | +0.0105 | +0.53 |
| P-DIV | yds | 6595 | +0.0118 | +0.59 |
| P-DIV | rush | 3144 | +0.0134 | +0.67 |
| P-ALT | rec | 6260 | +0.0051 | +0.26 |
| P-ALT | yds | 6595 | -0.0013 | -0.07 |
| P-ALT | rush | 3144 | -0.0093 | -0.46 |
| P-TURF | rec | 6001 | -0.0074 | -0.37 |
| P-TURF | yds | 6315 | +0.0540 | +2.70 |
| P-TURF | rush | 3017 | +0.0773 | +3.86 |
| P-QBEXP | rec | 6260 | -0.0191 | -0.95 |
| P-QBEXP | yds | 6595 | +0.0141 | +0.71 |


## Full test table (one BH pass, 207 tests)

| ID | Label | N bets / games | ROI at actual price [95% CI] | hit − implied | 2025+ N / ROI | p | q | Verdict |
|---|---|---:|---|---:|---|---:|---:|---|
| S-REST:spread |  | 124/124 | -1.2% [-18.4%, +16.1%] | +0.4% | 0 / NA | 0.5568 | 1.000 | underpowered |
| S-REST:ml | ML-TIMING-UNVERIFIED | 250/250 | -3.6% [-16.5%, +9.4%] | +1.5% | 0 / NA | 0.7105 | 1.000 | underpowered |
| S-SHORT:spread |  | 5/5 | +17.2% [-62.5%, +96.8%] | +9.7% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-SHORT:ml | ML-TIMING-UNVERIFIED | 2/2 | -100.0% [-100.0%, -100.0%] | -32.6% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-BYE:spread |  | 205/205 | -8.1% [-21.5%, +5.0%] | -3.2% | 0 / NA | 0.8858 | 1.000 | underpowered |
| S-BYE:ml | ML-TIMING-UNVERIFIED | 210/210 | -7.8% [-22.1%, +7.1%] | -0.7% | 0 / NA | 0.8604 | 1.000 | underpowered |
| S-MINI:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-MINI:ml | ML-TIMING-UNVERIFIED | 87/87 | -9.7% [-29.3%, +10.7%] | +0.4% | 0 / NA | 0.8310 | 1.000 | underpowered |
| S-OT:spread |  | 262/262 | +1.1% [-10.4%, +12.9%] | +2.0% | 12 / +22.3% | 0.4252 | 1.000 | underpowered |
| S-OT:ml | ML-TIMING-UNVERIFIED | 363/363 | +13.0% [+0.0%, +26.4%] | +5.5% | 37 / +41.7% | 0.0291 | 1.000 | rejected |
| S-PMARG:spread |  | 154/154 | -0.6% [-16.2%, +14.7%] | +0.5% | 0 / NA | 0.5273 | 1.000 | underpowered |
| S-PMARG:ml | ML-TIMING-UNVERIFIED | 28/28 | -29.9% [-76.5%, +24.8%] | -12.1% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-TRAV:spread |  | 299/299 | -5.5% [-16.6%, +5.5%] | -2.2% | 0 / NA | 0.8384 | 1.000 | underpowered |
| S-TRAV:ml | ML-TIMING-UNVERIFIED | 10/10 | -34.3% [-100.0%, +31.7%] | -11.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-TZ:spread |  | 85/85 | -2.7% [-23.1%, +17.5%] | -0.2% | 0 / NA | 0.5999 | 1.000 | underpowered |
| S-TZ:ml | ML-TIMING-UNVERIFIED | 53/53 | -18.6% [-42.6%, +6.4%] | -5.9% | 0 / NA | 0.9342 | 1.000 | underpowered |
| S-CLKE:spread |  | 153/153 | -8.2% [-23.6%, +7.2%] | -3.5% | 0 / NA | 0.8549 | 1.000 | underpowered |
| S-CLKE:ml | ML-TIMING-UNVERIFIED | 141/141 | -8.7% [-25.0%, +8.0%] | -4.1% | 0 / NA | 0.8554 | 1.000 | underpowered |
| S-CLKL:spread |  | 201/201 | +10.1% [-3.3%, +23.1%] | +7.0% | 20 / +39.4% | 0.0638 | 1.000 | underpowered |
| S-CLKL:ml | ML-TIMING-UNVERIFIED | 129/129 | +0.7% [-16.8%, +18.3%] | +0.6% | 0 / NA | 0.4691 | 1.000 | underpowered |
| S-ALT:spread |  | 97/97 | +1.7% [-17.5%, +20.7%] | +1.8% | 0 / NA | 0.4330 | 1.000 | underpowered |
| S-ALT:ml | ML-TIMING-UNVERIFIED | 36/36 | -26.0% [-63.1%, +15.6%] | -3.6% | 0 / NA | 0.9054 | 1.000 | underpowered |
| S-SURF:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-SURF:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-INTL:spread |  | 38/38 | -12.0% [-43.0%, +19.2%] | -4.5% | 0 / NA | 0.7923 | 1.000 | underpowered |
| S-INTL:ml | ML-TIMING-UNVERIFIED | 28/28 | -19.7% [-55.9%, +18.6%] | -9.4% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-DIVDOG:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-DIVDOG:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-REV:spread |  | 233/233 | +2.1% [-10.0%, +14.3%] | +2.1% | 0 / NA | 0.3580 | 1.000 | underpowered |
| S-REV:ml | ML-TIMING-UNVERIFIED | 121/121 | -3.6% [-23.8%, +17.3%] | -1.2% | 0 / NA | 0.6348 | 1.000 | underpowered |
| S-EPA:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-EPA:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-SR:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-SR:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-TRAIL7:spread |  | 49/49 | -14.7% [-41.7%, +12.4%] | -6.5% | 0 / NA | 0.8594 | 1.000 | underpowered |
| S-TRAIL7:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-TRAIL14:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-TRAIL14:ml | ML-TIMING-UNVERIFIED | 23/23 | -30.6% [-68.5%, +10.5%] | -8.4% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-LEAD:spread |  | 183/183 | -4.9% [-19.0%, +9.2%] | -1.2% | 25 / +14.9% | 0.7513 | 1.000 | underpowered |
| S-LEAD:ml | ML-TIMING-UNVERIFIED | 57/57 | +10.0% [-26.1%, +47.6%] | +2.4% | 1 / +170.0% | 0.2937 | 1.000 | underpowered |
| S-GO4:spread |  | 435/435 | +0.9% [-8.1%, +10.0%] | +1.7% | 20 / +5.3% | 0.4236 | 1.000 | rejected |
| S-GO4:ml | ML-TIMING-UNVERIFIED | 1/1 | +74.1% [+74.1%, +74.1%] | +44.9% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-PRESS:spread |  | 251/251 | -3.4% [-15.3%, +8.4%] | -0.7% | 4 / -3.9% | 0.7125 | 1.000 | underpowered |
| S-PRESS:ml | ML-TIMING-UNVERIFIED | 80/80 | -0.0% [-19.9%, +19.9%] | +3.9% | 0 / NA | 0.4987 | 1.000 | underpowered |
| S-EXPL:spread |  | 8/8 | -75.6% [-100.0%, -26.8%] | -37.5% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-EXPL:ml | ML-TIMING-UNVERIFIED | 18/18 | +29.6% [-13.4%, +70.4%] | +12.7% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-RZ:spread |  | 11/11 | +25.5% [-29.5%, +79.4%] | +13.8% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-RZ:ml | ML-TIMING-UNVERIFIED | 25/25 | -8.7% [-41.5%, +24.8%] | -2.1% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-TO:spread |  | 93/93 | +4.3% [-15.3%, +23.3%] | +3.6% | 0 / NA | 0.3339 | 1.000 | underpowered |
| S-TO:ml | ML-TIMING-UNVERIFIED | 74/74 | -6.8% [-32.3%, +20.8%] | +1.0% | 1 / -100.0% | 0.6923 | 1.000 | underpowered |
| S-FUM:spread |  | 404/404 | +0.6% [-8.7%, +10.0%] | +1.4% | 0 / NA | 0.4497 | 1.000 | rejected |
| S-FUM:ml | ML-TIMING-UNVERIFIED | 148/148 | -5.2% [-22.2%, +12.4%] | +0.4% | 0 / NA | 0.7177 | 1.000 | underpowered |
| S-ONE:spread |  | 81/81 | -15.2% [-36.0%, +5.7%] | -7.7% | 0 / NA | 0.9231 | 1.000 | underpowered |
| S-ONE:ml | ML-TIMING-UNVERIFIED | 6/6 | -23.5% [-80.2%, +38.0%] | -5.5% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-PYTH:spread |  | 123/123 | -5.0% [-22.2%, +12.4%] | -2.0% | 0 / NA | 0.7101 | 1.000 | underpowered |
| S-PYTH:ml | ML-TIMING-UNVERIFIED | 51/51 | -11.0% [-42.2%, +22.4%] | -7.2% | 0 / NA | 0.7451 | 1.000 | underpowered |
| S-PEN:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-PEN:ml | ML-TIMING-UNVERIFIED | 2/2 | -1.5% [-100.0%, +97.1%] | -3.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-QBCHG:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-QBCHG:ml | ML-TIMING-UNVERIFIED | 25/25 | -16.6% [-53.4%, +23.0%] | -7.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-QBEXP:spread |  | 164/164 | -1.7% [-16.4%, +12.8%] | -0.1% | 0 / NA | 0.5862 | 1.000 | underpowered |
| S-QBEXP:ml | ML-TIMING-UNVERIFIED | 21/21 | -4.8% [-56.6%, +50.7%] | -1.2% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-HFA:spread |  | 145/145 | -3.4% [-19.5%, +12.4%] | -0.6% | 0 / NA | 0.6584 | 1.000 | underpowered |
| S-HFA:ml | ML-TIMING-UNVERIFIED | 78/78 | -9.7% [-30.7%, +12.4%] | -5.5% | 0 / NA | 0.8205 | 1.000 | underpowered |
| S-COACH:spread |  | 68/68 | -19.5% [-42.4%, +3.1%] | -9.4% | 0 / NA | 0.9535 | 1.000 | underpowered |
| S-COACH:ml | ML-TIMING-UNVERIFIED | 2/2 | +95.3% [+92.6%, +98.0%] | +51.1% | 2 / +95.3% | 1.0000 | 1.000 | underpowered |
| S-TANK:spread |  | 67/67 | +1.5% [-21.7%, +24.5%] | +1.7% | 0 / NA | 0.4438 | 1.000 | underpowered |
| S-TANK:ml | ML-TIMING-UNVERIFIED | 51/51 | -20.6% [-43.8%, +3.1%] | -11.5% | 14 / -26.3% | 0.9590 | 1.000 | underpowered |
| S-KICK:spread |  | 400/400 | +0.1% [-9.6%, +9.4%] | +1.0% | 0 / NA | 0.5000 | 1.000 | rejected |
| S-KICK:ml | ML-TIMING-UNVERIFIED | 332/332 | -4.4% [-15.0%, +6.3%] | -0.3% | 0 / NA | 0.7953 | 1.000 | rejected |
| S-PRIME:spread |  | 307/307 | -2.3% [-12.7%, +8.6%] | -0.1% | 0 / NA | 0.6656 | 1.000 | rejected |
| S-PRIME:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-INJOL:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-INJOL:ml | ML-TIMING-UNVERIFIED | 74/74 | -14.9% [-35.8%, +6.9%] | -2.9% | 4 / -62.0% | 0.9193 | 1.000 | underpowered |
| S-INJSK:spread |  | 7/7 | +35.7% [-20.3%, +90.8%] | +21.5% | 3 / +26.2% | 1.0000 | 1.000 | underpowered |
| S-INJSK:ml | ML-TIMING-UNVERIFIED | 34/34 | +2.2% [-33.5%, +38.6%] | -1.0% | 2 / -2.4% | 0.4511 | 1.000 | underpowered |
| S-INJDB:spread |  | 1/1 | -100.0% [-100.0%, -100.0%] | -50.4% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-INJDB:ml | ML-TIMING-UNVERIFIED | 1/1 | -100.0% [-100.0%, -100.0%] | -68.1% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-INJFR:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-INJFR:ml | ML-TIMING-UNVERIFIED | 5/5 | -67.1% [-100.0%, -1.3%] | -17.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-OLWT:spread |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-OLWT:ml | ML-TIMING-UNVERIFIED | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| S-WRHT:spread |  | 42/42 | +0.3% [-27.5%, +28.0%] | +2.4% | 0 / NA | 0.4597 | 1.000 | underpowered |
| S-WRHT:ml | ML-TIMING-UNVERIFIED | 25/25 | +0.1% [-44.6%, +47.8%] | +1.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-PACE |  | 458/458 | -1.8% [-10.7%, +7.0%] | +0.4% | 10 / -4.5% | 0.6579 | 1.000 | rejected |
| T-NOH |  | 71/71 | -16.9% [-39.2%, +5.5%] | -7.6% | 0 / NA | 0.9335 | 1.000 | underpowered |
| T-PROE |  | 78/78 | -10.0% [-32.0%, +11.9%] | -3.8% | 0 / NA | 0.8087 | 1.000 | underpowered |
| T-OEPA |  | 2/2 | -100.0% [-100.0%, -100.0%] | -50.6% | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-DEPA |  | 501/501 | -1.4% [-9.8%, +7.4%] | +0.7% | 36 / -13.8% | 0.6234 | 1.000 | rejected |
| T-EXPL |  | 746/746 | -1.7% [-8.6%, +5.2%] | +0.3% | 2 / +93.1% | 0.6822 | 1.000 | rejected |
| T-RZ |  | 101/101 | -0.7% [-19.5%, +18.3%] | +0.8% | 0 / NA | 0.5252 | 1.000 | underpowered |
| T-TRAIL |  | 29/29 | +4.5% [-29.7%, +39.3%] | +3.6% | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-GO4 |  | 548/548 | -1.1% [-9.1%, +7.0%] | +0.6% | 0 / NA | 0.6033 | 1.000 | rejected |
| T-PRESS |  | 293/293 | +1.2% [-9.8%, +12.3%] | +2.0% | 14 / -5.2% | 0.4257 | 1.000 | underpowered |
| T-PEN |  | 284/284 | -4.6% [-15.6%, +6.6%] | -1.1% | 15 / -9.6% | 0.7792 | 1.000 | underpowered |
| T-KICK |  | 435/435 | -2.4% [-11.7%, +6.7%] | +0.1% | 12 / -20.7% | 0.6964 | 1.000 | rejected |
| T-WIND | PROXY | 242/242 | +4.9% [-7.2%, +17.2%] | +4.3% | 23 / -9.4% | 0.2163 | 1.000 | underpowered |
| T-COLD | PROXY | 107/107 | -1.7% [-20.2%, +17.1%] | +0.3% | 0 / NA | 0.5753 | 1.000 | underpowered |
| T-PREC | PROXY | 49/49 | -1.6% [-28.8%, +24.8%] | +1.1% | 21 / -0.4% | 0.5406 | 1.000 | underpowered |
| T-WINDPROE | PROXY | 5/5 | +17.9% [-61.3%, +97.2%] | +9.9% | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-DOME |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-ALT |  | 56/56 | -11.7% [-37.4%, +13.6%] | -4.7% | 0 / NA | 0.8146 | 1.000 | underpowered |
| T-TURF |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-SHORT |  | 43/43 | -15.6% [-43.6%, +13.6%] | -6.9% | 0 / NA | 0.8507 | 1.000 | underpowered |
| T-THU |  | 33/33 | -19.2% [-52.1%, +13.5%] | -9.0% | 0 / NA | 0.8722 | 1.000 | underpowered |
| T-PRIME |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-DIV |  | 765/765 | +3.2% [-3.7%, +10.0%] | +2.8% | 0 / NA | 0.1958 | 1.000 | rejected |
| T-TRAV |  | 126/126 | -4.6% [-21.6%, +12.7%] | -1.2% | 0 / NA | 0.7036 | 1.000 | underpowered |
| T-REFP | PROXY | 47/47 | +1.7% [-25.4%, +29.0%] | +2.1% | 0 / NA | 0.4740 | 1.000 | underpowered |
| T-REFPEN | PROXY | 16/16 | +19.4% [-28.3%, +67.0%] | +12.5% | 0 / NA | 1.0000 | 1.000 | underpowered |
| T-QBCHG |  | 43/43 | +4.9% [-23.9%, +33.2%] | +3.7% | 0 / NA | 0.3616 | 1.000 | underpowered |
| T-INJOFF |  | 13/13 | +18.2% [-27.0%, +63.3%] | +11.9% | 13 / +18.2% | 1.0000 | 1.000 | underpowered |
| T-INJDEF |  | 50/50 | +18.3% [-8.3%, +44.2%] | +12.0% | 13 / +32.8% | 0.0889 | 1.000 | underpowered |
| T-HT |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-SHORT:rec |  | 287/25 | -7.5% [-18.4%, +3.7%] | +0.3% | 121 / -5.6% | 1.0000 | 1.000 | underpowered |
| P-SHORT:yds |  | 113/14 | -9.0% [-27.5%, +8.1%] | -1.5% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-SHORT:rush |  | 165/25 | -8.4% [-25.3%, +7.5%] | -1.7% | 72 / -14.1% | 1.0000 | 1.000 | underpowered |
| P-WIND:rec | PROXY | 5/3 | +8.8% [-11.5%, +87.0%] | +11.2% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-WIND:yds | PROXY | 430/47 | -1.8% [-10.5%, +7.0%] | +2.4% | 144 / +4.5% | 0.6603 | 1.000 | rejected |
| P-WIND:rush | PROXY | 568/123 | -3.8% [-11.1%, +3.4%] | +1.3% | 115 / -10.2% | 0.8452 | 1.000 | rejected |
| P-DOMECOLD:rec | PROXY | 52/11 | +7.9% [-19.0%, +35.9%] | +8.2% | 11 / -20.1% | 1.0000 | 1.000 | underpowered |
| P-DOMECOLD:yds | PROXY | 59/11 | +7.9% [-16.0%, +32.1%] | +8.0% | 15 / +12.6% | 1.0000 | 1.000 | underpowered |
| P-TZ:rec |  | 132/28 | +1.3% [-15.8%, +18.2%] | +4.1% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TZ:yds |  | 47/4 | +3.7% [-6.2%, +15.0%] | +5.5% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TZ:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-CLOCK:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-CLOCK:yds |  | 138/25 | -11.8% [-21.8%, -1.7%] | -2.8% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-CLOCK:rush |  | 156/56 | +11.4% [-2.0%, +25.0%] | +9.7% | 92 / +5.6% | 0.0503 | 1.000 | underpowered |
| P-VACATE:rec |  | 31/22 | -20.1% [-52.4%, +14.5%] | -6.1% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-VACATE:yds |  | 32/24 | -6.1% [-31.2%, +19.3%] | +0.0% | 32 / -6.1% | 1.0000 | 1.000 | underpowered |
| P-VACATE:rush |  | 84/66 | +4.9% [-14.5%, +25.0%] | +6.1% | 54 / -9.8% | 0.3231 | 1.000 | underpowered |
| P-CB1:rec |  | 22/8 | -25.5% [-62.5%, +14.6%] | -10.0% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-CB1:yds |  | 44/15 | -11.2% [-46.5%, +24.6%] | -2.4% | 44 / -11.2% | 1.0000 | 1.000 | underpowered |
| P-OLOUT:yds |  | 260/49 | -14.5% [-26.6%, -2.8%] | -4.3% | 0 / NA | 0.9908 | 1.000 | underpowered |
| P-OLOUT:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-HEIGHT:rec |  | 1/1 | -100.0% [-100.0%, -100.0%] | -35.5% | 1 / -100.0% | 1.0000 | 1.000 | underpowered |
| P-HEIGHT:yds |  | 58/53 | -18.8% [-40.6%, +3.0%] | -6.8% | 1 / +89.3% | 0.9557 | 1.000 | underpowered |
| P-PACE:rec |  | 223/33 | -22.3% [-35.8%, -7.5%] | -8.0% | 0 / NA | 0.9998 | 1.000 | underpowered |
| P-PACE:yds |  | 14/2 | -19.4% [-100.0%, +2.6%] | -7.1% | 11 / +2.6% | 1.0000 | 1.000 | underpowered |
| P-PACE:rush |  | 36/11 | +3.2% [-23.6%, +34.4%] | +5.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-PROE:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-PROE:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-PROE:rush |  | 3/2 | -36.4% [-100.0%, -4.5%] | -16.5% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-FUNNEL:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-FUNNEL:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-FUNNEL:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-PRESSADOT:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-DEEP:yds |  | 4/4 | -53.3% [-100.0%, +40.2%] | -25.7% | 1 / -100.0% | 1.0000 | 1.000 | underpowered |
| P-STUFF:rush |  | 3/1 | +37.3% [+37.3%, +37.3%] | +19.6% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TRAILPROE:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TRAILPROE:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TRAILPROE:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-GO4:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-GO4:yds |  | 8/3 | -6.0% [-100.0%, +41.2%] | -0.2% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-GO4:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-BLITZ:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-BLITZ:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-MANZONE:yds |  | 127/92 | -15.6% [-32.8%, +1.6%] | -5.0% | 0 / NA | 0.9610 | 1.000 | underpowered |
| P-DIV:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-DIV:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-DIV:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-ALT:rec |  | 17/4 | -20.9% [-44.4%, +2.2%] | -5.1% | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-ALT:yds |  | 77/8 | -12.0% [-22.5%, +0.4%] | -3.0% | 31 / -14.9% | 1.0000 | 1.000 | underpowered |
| P-ALT:rush |  | 16/4 | +6.2% [-32.8%, +52.0%] | +6.5% | 16 / +6.2% | 1.0000 | 1.000 | underpowered |
| P-TURF:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TURF:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-TURF:rush |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-QBEXP:rec |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| P-QBEXP:yds |  | 0/0 | NA NA | NA | 0 / NA | 1.0000 | 1.000 | underpowered |
| C-SPREAD-ridge-e03 |  | 2807/2807 | +0.7% [-2.8%, +4.2%] | +1.7% | 187 / +3.4% | 0.3385 | 1.000 | rejected |
| C-SPREAD-ridge-e05 |  | 1984/1984 | +1.4% [-2.9%, +5.5%] | +2.0% | 104 / -0.9% | 0.2557 | 1.000 | rejected |
| C-SPREAD-lgbm-e03 |  | 2920/2920 | -0.7% [-4.2%, +2.8%] | +1.0% | 221 / -1.8% | 0.6572 | 1.000 | rejected |
| C-SPREAD-lgbm-e05 |  | 2106/2106 | +1.2% [-2.8%, +5.5%] | +1.9% | 143 / -5.3% | 0.2936 | 1.000 | rejected |
| C-TOTAL-ridge-e03 |  | 2978/2978 | +1.0% [-2.5%, +4.4%] | +1.9% | 208 / -0.7% | 0.2949 | 1.000 | rejected |
| C-TOTAL-ridge-e05 |  | 2163/2163 | +1.3% [-2.9%, +5.2%] | +2.1% | 123 / -8.3% | 0.2678 | 1.000 | rejected |
| C-TOTAL-lgbm-e03 |  | 3027/3027 | +1.2% [-2.3%, +4.6%] | +2.0% | 230 / -0.8% | 0.2547 | 1.000 | rejected |
| C-TOTAL-lgbm-e05 |  | 2250/2250 | +1.5% [-2.5%, +5.6%] | +2.2% | 136 / -5.4% | 0.2290 | 1.000 | rejected |
| C-ML-ridge-e03 | ML-TIMING-UNVERIFIED | 2289/2289 | -1.7% [-6.0%, +2.5%] | +0.7% | 127 / +11.4% | 0.7837 | 1.000 | rejected |
| C-ML-ridge-e05 | ML-TIMING-UNVERIFIED | 1397/1397 | -3.3% [-8.7%, +2.1%] | +0.0% | 47 / -3.4% | 0.8936 | 1.000 | rejected |
| C-ML-lgbm-e03 | ML-TIMING-UNVERIFIED | 2820/2820 | +0.8% [-3.1%, +4.7%] | +1.9% | 197 / +9.7% | 0.3469 | 1.000 | rejected |
| C-ML-lgbm-e05 | ML-TIMING-UNVERIFIED | 1982/1982 | +3.0% [-1.7%, +7.9%] | +2.4% | 118 / +7.0% | 0.1111 | 1.000 | rejected |
| C-REC-ridge-e03 |  | 2186/385 | -5.1% [-9.2%, -0.9%] | +1.2% | 902 / -1.0% | 0.9930 | 1.000 | rejected |
| C-REC-ridge-e05 |  | 1535/358 | -4.2% [-9.0%, +0.6%] | +1.6% | 547 / -1.4% | 0.9621 | 1.000 | rejected |
| C-REC-lgbm-e03 |  | 2778/386 | -1.2% [-4.8%, +2.5%] | +2.9% | 1384 / -1.7% | 0.7408 | 1.000 | rejected |
| C-REC-lgbm-e05 |  | 2209/384 | -0.4% [-4.4%, +3.5%] | +3.3% | 1061 / -0.4% | 0.5870 | 1.000 | rejected |
| C-YDS-ridge-e03 |  | 2397/375 | -2.0% [-6.0%, +1.9%] | +2.4% | 993 / +2.5% | 0.8424 | 1.000 | rejected |
| C-YDS-ridge-e05 |  | 1635/336 | -3.0% [-7.8%, +1.9%] | +1.9% | 554 / +4.7% | 0.8877 | 1.000 | rejected |
| C-YDS-lgbm-e03 |  | 2899/387 | -4.2% [-7.6%, -0.6%] | +1.2% | 1369 / -0.5% | 0.9926 | 1.000 | rejected |
| C-YDS-lgbm-e05 |  | 2246/386 | -3.3% [-7.0%, +0.5%] | +1.7% | 971 / -0.7% | 0.9572 | 1.000 | rejected |
| C-RUSH-ridge-e03 |  | 1348/358 | -3.5% [-7.9%, +0.9%] | +1.7% | 669 / -6.9% | 0.9414 | 1.000 | rejected |
| C-RUSH-ridge-e05 |  | 1085/324 | -2.5% [-7.8%, +2.5%] | +2.2% | 519 / -10.3% | 0.8329 | 1.000 | rejected |
| C-RUSH-lgbm-e03 |  | 1483/380 | -4.0% [-8.4%, +0.5%] | +1.5% | 768 / -4.5% | 0.9581 | 1.000 | rejected |
| C-RUSH-lgbm-e05 |  | 1179/371 | -4.8% [-9.7%, +0.2%] | +1.0% | 594 / -4.7% | 0.9749 | 1.000 | rejected |
| HC-SPREAD-ridge |  | 96/96 | +15.7% [-3.0%, +33.5%] | +9.6% | 0 / NA | 0.0442 | 1.000 | underpowered |
| HC-SPREAD-lgbm |  | 54/54 | +16.7% [-8.2%, +41.3%] | +9.9% | 0 / NA | 0.0921 | 1.000 | underpowered |
| HC-TOTAL-ridge |  | 53/53 | -15.3% [-41.1%, +10.6%] | -6.9% | 1 / +87.0% | 0.8927 | 1.000 | underpowered |
| HC-TOTAL-lgbm |  | 56/56 | -7.2% [-34.4%, +17.2%] | -2.3% | 0 / NA | 0.7316 | 1.000 | underpowered |
| HC-ML-ridge | ML-TIMING-UNVERIFIED | 742/742 | -5.1% [-9.6%, -0.6%] | -1.7% | 33 / -9.1% | 0.9864 | 1.000 | rejected |
| HC-ML-lgbm | ML-TIMING-UNVERIFIED | 952/952 | +0.3% [-3.4%, +3.9%] | +2.2% | 62 / +0.9% | 0.4411 | 1.000 | rejected |
| HC-REC-ridge |  | 87/62 | -5.8% [-20.9%, +8.4%] | +0.9% | 18 / -33.5% | 0.7787 | 1.000 | underpowered |
| HC-REC-lgbm |  | 138/106 | +0.1% [-12.4%, +12.6%] | +4.2% | 76 / -2.8% | 0.4953 | 1.000 | underpowered |
| HC-YDS-ridge |  | 16/9 | +16.2% [-49.0%, +47.2%] | +12.3% | 0 / NA | 1.0000 | 1.000 | underpowered |
| HC-YDS-lgbm |  | 42/33 | -11.9% [-38.3%, +14.6%] | -2.9% | 0 / NA | 0.8043 | 1.000 | underpowered |
| HC-RUSH-ridge |  | 46/40 | +4.8% [-15.0%, +24.7%] | +7.8% | 21 / -2.3% | 0.3236 | 1.000 | underpowered |
| HC-RUSH-lgbm |  | 33/28 | -3.4% [-27.2%, +19.7%] | +2.9% | 13 / -4.6% | 1.0000 | 1.000 | underpowered |
| A-MARGIN | CALIBRATION-ONLY | 4267/4267 | -0.7% [-0.9%, -0.4%] | NA | 365 / -0.1% | 1.0000 | 1.000 | rejected |
| A-TOTAL | CALIBRATION-ONLY | 4267/4267 | -0.5% [-0.8%, -0.2%] | NA | 365 / +0.1% | 0.9998 | 1.000 | rejected |

## Gap buckets and reliability (combined models, e03 bets and all OOS predictions)

**spread:ridge** — OOS non-push N 4155: log loss model 0.702 vs market 0.694 (gain -0.0088, CI [-0.0136, -0.0035]); Brier 0.254 vs 0.250; 2025+ N 358 gain +0.0020

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 823 | 0.539 | 0.500 | 0.510 [0.475, 0.543] | -0.8% |
| 5-10 | 1248 | 0.573 | 0.501 | 0.541 [0.513, 0.568] | +5.0% |
| 10-20 | 659 | 0.637 | 0.501 | 0.479 [0.441, 0.518] | -6.6% |
| 20-+ | 77 | 0.740 | 0.504 | 0.566 [0.461, 0.671] | +9.8% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3392 | 0.541 → 0.518 | 2637 | 0.512 → 0.521 |
| 0.6-0.7 | 671 | 0.636 → 0.489 | 0 | NA → NA |
| 0.7-0.8 | 88 | 0.732 → 0.602 | 0 | NA → NA |
| 0.8-0.9 | 3 | 0.821 → 0.667 | 0 | NA → NA |
| 0.9-1.0 | 1 | 0.903 → 1.000 | 0 | NA → NA |

**spread:lgbm** — OOS non-push N 4155: log loss model 0.702 vs market 0.694 (gain -0.0079, CI [-0.0126, -0.0032]); Brier 0.254 vs 0.250; 2025+ N 358 gain -0.0052

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 814 | 0.540 | 0.500 | 0.484 [0.451, 0.518] | -5.7% |
| 5-10 | 1326 | 0.573 | 0.501 | 0.516 [0.488, 0.544] | +0.3% |
| 10-20 | 736 | 0.634 | 0.501 | 0.521 [0.485, 0.557] | +1.6% |
| 20-+ | 44 | 0.729 | 0.499 | 0.619 [0.476, 0.762] | +21.4% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3333 | 0.543 → 0.504 | 2644 | 0.512 → 0.511 |
| 0.6-0.7 | 771 | 0.633 → 0.523 | 0 | NA → NA |
| 0.7-0.8 | 51 | 0.728 → 0.608 | 0 | NA → NA |
| 0.8-0.9 | 0 | NA → NA | 0 | NA → NA |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**total:ridge** — OOS non-push N 4226: log loss model 0.699 vs market 0.693 (gain -0.0060, CI [-0.0108, -0.0014]); Brier 0.253 vs 0.250; 2025+ N 365 gain -0.0058

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 815 | 0.540 | 0.500 | 0.517 [0.483, 0.551] | +0.2% |
| 5-10 | 1362 | 0.572 | 0.500 | 0.503 [0.476, 0.529] | -2.4% |
| 10-20 | 749 | 0.632 | 0.499 | 0.558 [0.523, 0.591] | +8.8% |
| 20-+ | 52 | 0.727 | 0.499 | 0.442 [0.308, 0.577] | -13.0% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3409 | 0.543 → 0.502 | 2602 | 0.507 → 0.509 |
| 0.6-0.7 | 764 | 0.632 → 0.555 | 0 | NA → NA |
| 0.7-0.8 | 52 | 0.727 → 0.423 | 0 | NA → NA |
| 0.8-0.9 | 1 | 0.840 → 1.000 | 0 | NA → NA |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**total:lgbm** — OOS non-push N 4226: log loss model 0.701 vs market 0.693 (gain -0.0080, CI [-0.0128, -0.0032]); Brier 0.254 vs 0.250; 2025+ N 365 gain -0.0060

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 777 | 0.540 | 0.500 | 0.516 [0.478, 0.550] | +0.0% |
| 5-10 | 1388 | 0.573 | 0.500 | 0.519 [0.492, 0.544] | +0.8% |
| 10-20 | 806 | 0.630 | 0.500 | 0.528 [0.494, 0.562] | +2.9% |
| 20-+ | 56 | 0.720 | 0.502 | 0.509 [0.382, 0.636] | -0.9% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3375 | 0.544 → 0.518 | 2616 | 0.507 → 0.515 |
| 0.6-0.7 | 795 | 0.632 → 0.517 | 0 | NA → NA |
| 0.7-0.8 | 56 | 0.722 → 0.482 | 0 | NA → NA |
| 0.8-0.9 | 0 | NA → NA | 0 | NA → NA |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**ml:ridge** — OOS non-push N 4253: log loss model 0.619 vs market 0.610 (gain -0.0084, CI [-0.0124, -0.0045]); Brier 0.215 vs 0.211; 2025+ N 363 gain -0.0012

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 892 | 0.583 | 0.544 | 0.561 [0.529, 0.593] | +0.8% |
| 5-10 | 1013 | 0.604 | 0.534 | 0.529 [0.498, 0.560] | -4.4% |
| 10-20 | 353 | 0.626 | 0.496 | 0.504 [0.453, 0.555] | -1.1% |
| 20-+ | 31 | 0.654 | 0.422 | 0.484 [0.323, 0.645] | +4.5% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 1260 | 0.551 → 0.545 | 1099 | 0.557 → 0.570 |
| 0.6-0.7 | 1319 | 0.649 → 0.650 | 1394 | 0.648 → 0.636 |
| 0.7-0.8 | 1028 | 0.746 → 0.727 | 1066 | 0.747 → 0.763 |
| 0.8-0.9 | 564 | 0.840 → 0.807 | 390 | 0.842 → 0.851 |
| 0.9-1.0 | 82 | 0.919 → 0.866 | 31 | 0.915 → 0.968 |

**ml:lgbm** — OOS non-push N 4253: log loss model 0.617 vs market 0.610 (gain -0.0068, CI [-0.0118, -0.0020]); Brier 0.214 vs 0.211; 2025+ N 363 gain +0.0020

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 838 | 0.595 | 0.555 | 0.562 [0.528, 0.595] | -4.5% |
| 5-10 | 1348 | 0.615 | 0.544 | 0.564 [0.538, 0.589] | +1.6% |
| 10-20 | 594 | 0.609 | 0.477 | 0.507 [0.465, 0.549] | +5.5% |
| 20-+ | 40 | 0.647 | 0.420 | 0.475 [0.325, 0.625] | +11.5% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 1381 | 0.551 → 0.538 | 1014 | 0.556 → 0.568 |
| 0.6-0.7 | 1253 | 0.647 → 0.636 | 1345 | 0.649 → 0.636 |
| 0.7-0.8 | 913 | 0.748 → 0.737 | 1065 | 0.747 → 0.762 |
| 0.8-0.9 | 572 | 0.846 → 0.795 | 390 | 0.842 → 0.851 |
| 0.9-1.0 | 134 | 0.925 → 0.918 | 31 | 0.915 → 0.968 |

**rec:ridge** — OOS non-push N 4424: log loss model 0.686 vs market 0.681 (gain -0.0056, CI [-0.0091, -0.0022]); Brier 0.247 vs 0.244; 2025+ N 2318 gain -0.0005

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 651 | 0.521 | 0.480 | 0.482 [0.444, 0.521] | -7.1% |
| 5-10 | 1152 | 0.569 | 0.500 | 0.523 [0.494, 0.552] | -3.0% |
| 10-20 | 372 | 0.624 | 0.494 | 0.495 [0.443, 0.545] | -7.0% |
| 20-+ | 11 | 0.653 | 0.430 | 0.273 [0.111, 0.556] | -39.6% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3246 | 0.546 → 0.547 | 3050 | 0.551 → 0.571 |
| 0.6-0.7 | 1087 | 0.635 → 0.585 | 549 | 0.625 → 0.636 |
| 0.7-0.8 | 90 | 0.726 → 0.600 | 1 | 0.716 → 1.000 |
| 0.8-0.9 | 1 | 0.802 → 1.000 | 0 | NA → NA |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**rec:lgbm** — OOS non-push N 4424: log loss model 0.685 vs market 0.681 (gain -0.0038, CI [-0.0081, +0.0008]); Brier 0.246 vs 0.244; 2025+ N 2318 gain -0.0020

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 569 | 0.521 | 0.479 | 0.492 [0.449, 0.533] | -4.1% |
| 5-10 | 1435 | 0.572 | 0.500 | 0.534 [0.508, 0.560] | -0.2% |
| 10-20 | 750 | 0.619 | 0.490 | 0.517 [0.482, 0.553] | -1.1% |
| 20-+ | 24 | 0.665 | 0.445 | 0.542 [0.348, 0.727] | +11.9% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3013 | 0.547 → 0.551 | 2753 | 0.551 → 0.586 |
| 0.6-0.7 | 1266 | 0.637 → 0.587 | 533 | 0.625 → 0.638 |
| 0.7-0.8 | 145 | 0.727 → 0.648 | 1 | 0.716 → 1.000 |
| 0.8-0.9 | 0 | NA → NA | 0 | NA → NA |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**yds:ridge** — OOS non-push N 4642: log loss model 0.697 vs market 0.693 (gain -0.0040, CI [-0.0078, -0.0003]); Brier 0.252 vs 0.250; 2025+ N 2382 gain +0.0026

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 762 | 0.543 | 0.502 | 0.535 [0.500, 0.570] | +0.1% |
| 5-10 | 1193 | 0.571 | 0.502 | 0.528 [0.498, 0.558] | -1.6% |
| 10-20 | 425 | 0.630 | 0.502 | 0.499 [0.453, 0.547] | -7.5% |
| 20-+ | 17 | 0.724 | 0.501 | 0.588 [0.200, 0.786] | +9.6% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 4147 | 0.537 → 0.523 | 2917 | 0.506 → 0.524 |
| 0.6-0.7 | 477 | 0.629 → 0.493 | 4 | 0.644 → 0.250 |
| 0.7-0.8 | 17 | 0.726 → 0.647 | 0 | NA → NA |
| 0.8-0.9 | 1 | 0.812 → 1.000 | 1 | 0.821 → 1.000 |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**yds:lgbm** — OOS non-push N 4642: log loss model 0.699 vs market 0.693 (gain -0.0066, CI [-0.0109, -0.0025]); Brier 0.253 vs 0.250; 2025+ N 2382 gain +0.0005

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 653 | 0.541 | 0.500 | 0.493 [0.456, 0.532] | -7.5% |
| 5-10 | 1553 | 0.573 | 0.501 | 0.506 [0.483, 0.530] | -5.6% |
| 10-20 | 659 | 0.633 | 0.503 | 0.551 [0.510, 0.591] | +2.5% |
| 20-+ | 34 | 0.719 | 0.503 | 0.500 [0.333, 0.667] | -7.0% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 3894 | 0.543 → 0.501 | 2957 | 0.506 → 0.517 |
| 0.6-0.7 | 704 | 0.631 → 0.560 | 4 | 0.644 → 0.250 |
| 0.7-0.8 | 44 | 0.719 → 0.500 | 0 | NA → NA |
| 0.8-0.9 | 0 | NA → NA | 1 | 0.821 → 1.000 |
| 0.9-1.0 | 0 | NA → NA | 0 | NA → NA |

**rush:ridge** — OOS non-push N 2244: log loss model 0.691 vs market 0.686 (gain -0.0052, CI [-0.0111, +0.0005]); Brier 0.249 vs 0.247; 2025+ N 1153 gain -0.0114

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 263 | 0.540 | 0.499 | 0.494 [0.438, 0.553] | -7.6% |
| 5-10 | 691 | 0.576 | 0.504 | 0.505 [0.472, 0.539] | -6.3% |
| 10-20 | 380 | 0.637 | 0.505 | 0.563 [0.519, 0.608] | +3.8% |
| 20-+ | 14 | 0.711 | 0.496 | 0.571 [0.312, 0.786] | +7.9% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 1797 | 0.541 → 0.495 | 1224 | 0.509 → 0.530 |
| 0.6-0.7 | 383 | 0.634 → 0.567 | 21 | 0.644 → 0.667 |
| 0.7-0.8 | 34 | 0.730 → 0.618 | 6 | 0.757 → 1.000 |
| 0.8-0.9 | 16 | 0.856 → 0.938 | 23 | 0.851 → 0.957 |
| 0.9-1.0 | 14 | 0.927 → 0.929 | 3 | 0.910 → 0.667 |

**rush:lgbm** — OOS non-push N 2244: log loss model 0.694 vs market 0.686 (gain -0.0082, CI [-0.0146, -0.0019]); Brier 0.251 vs 0.247; 2025+ N 1153 gain -0.0100

| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |
|---|---:|---:|---:|---|---:|
| 0-5 | 304 | 0.542 | 0.500 | 0.533 [0.480, 0.587] | -0.6% |
| 5-10 | 756 | 0.578 | 0.505 | 0.513 [0.481, 0.548] | -5.3% |
| 10-20 | 412 | 0.634 | 0.503 | 0.517 [0.469, 0.565] | -4.1% |
| 20-+ | 11 | 0.720 | 0.502 | 0.545 [0.273, 0.818] | +2.7% |

| Side-prob bin | model N | model pred → hit | market N | market pred → hit |
|---|---:|---|---:|---|
| 0.5-0.6 | 1743 | 0.545 → 0.509 | 1356 | 0.508 → 0.533 |
| 0.6-0.7 | 442 | 0.633 → 0.529 | 22 | 0.642 → 0.682 |
| 0.7-0.8 | 30 | 0.728 → 0.600 | 6 | 0.757 → 1.000 |
| 0.8-0.9 | 18 | 0.861 → 0.944 | 23 | 0.851 → 0.957 |
| 0.9-1.0 | 11 | 0.917 → 0.909 | 3 | 0.910 → 0.667 |


## Next (forward only; nothing goes live)

- **Kalshi NFL alt-spread/total ladders vs our empirical residual distribution** (SD ≈ 12.5, key-number pmf). Register
  `paper:nfl_alt_dist`: at T-60m, for each Kalshi NFL spread/total strike, model p from the empirical pmf of
  (margin − close) fit on seasons ≤ t−1, bet when model p − Kalshi ask ≥ 0.05 after fees. Needs Kalshi NFL spread/total
  ladder capture (the Kalshi worker currently captures NBA player ladders; NFL game ladders `KXNFLSPREAD`/`KXNFLTOTAL`
  would need adding — coordination item, no fetch done here to respect that worker's 429 backoff).
- **NWS forecast archive** (free API) for every outdoor game at T-72h/T-24h/T-2h, to turn T-WIND from PROXY into a
  testable pregame input.
- No `paper:nfl_situ` angle was wired (no survivor). Top lists unchanged. Factors are available as descriptive
  "context, unproven" pick reasons via `nfl_factors.reasons`.

## Round 2 (player-prop factors)

Reproduce: `OPENBLAS_NUM_THREADS=1 python3 -m nfl_factors.round2`. Frozen protocol: PREREG_R2.md; sources: LITERATURE.md. Machine output: results_r2.json. Registered tests: 22; survivors: 0. No production changes were wired in.

Confirmation is later-season historical evaluation, not a blind holdout: these seasons were examined in prior rounds. All listed tests were retained in the BH family. Probability scores exclude pushes; actual-price returns use nonpush rows (pushes have zero return and no model bet). The selected cache contains no push contracts; no refunded contract was recovered or fabricated. Weekly corrected boxes lack publication vintages. Route participation is unavailable: targeted route labels and on-field snaps are not all-player route counts. Implied team totals use final game closes and are not verified as available at the earlier prop quote. C1 is a retrospective research projection, selected on the selection season, not production Model %. No such diagnostic may ship.

Production archive coverage (all NFL picks, model probability availability, actual availability, then eligible rows by start year): `{'all_nfl_picks': 143, 'with_model_prob': 0, 'with_actual': 0, 'eligible_by_year': []}`. This archive supplies no earlier-season production calibration training panel; production calibration remains untestable. No R-DIST or market probability was substituted.

| Market | Test | Selection N / Brier gain / LL gain | Confirmation N | Baseline Brier / LL | Candidate Brier / LL | Reliability ECE baseline / candidate | Bets / ROI | p / BH q | Verdict |
|---|---|---|---:|---|---|---|---|---|---|
| receptions | AIR_SHARE | 2110 / -0.000133 / -0.000280 | 2306 | 0.243299 / 0.679668 | 0.243267 / 0.679605 | 0.029378 / 0.027850 | 0 / NA | 1.0000 / 1.0000 | failed |
| receptions | ADOT | 2108 / 0.000008 / 0.000017 | 2304 | 0.243341 / 0.679754 | 0.243419 / 0.679913 | 0.029357 / 0.028878 | 0 / NA | 1.0000 / 1.0000 | failed |
| receptions | WOPR | 2110 / -0.000303 / -0.000635 | 2306 | 0.243299 / 0.679668 | 0.243254 / 0.679578 | 0.029378 / 0.026656 | 0 / NA | 1.0000 / 1.0000 | failed |
| receptions | RZ_TARGET_SHARE | 2110 / 0.000055 / 0.000093 | 2306 | 0.243299 / 0.679668 | 0.243232 / 0.679543 | 0.029378 / 0.024042 | 0 / NA | 1.0000 / 1.0000 | failed |
| receptions | ROUTE_PARTICIPATION | 0 | 0 | NA | NA | NA | NA | 1.0000 / 1.0000 | insufficient |
| receptions | WOPR_SNAP | 2110 / -0.000316 / -0.000659 | 2305 | 0.243233 / 0.679533 | 0.243220 / 0.679507 | 0.029460 / 0.028505 | 0 / NA | 1.0000 / 1.0000 | failed |
| receptions | IMPLIED_TEAM_TOTAL | 2106 / 0.000004 / 0.000008 | 2318 | 0.243678 / 0.680441 | 0.243678 / 0.680443 | 0.029160 / 0.026384 | 0 / NA | 1.0000 / 1.0000 | failed / diagnostic |
| receptions | CAL_C1 | 2148 / 0.012762 / 0.036971 | 2338 | 0.254621 / 0.715296 | 0.247474 / 0.688081 | 0.068631 / 0.032151 | 1483 / -0.081166 | 0.0002 / 0.0015 | failed / diagnostic |
| receptions | CAL_PRODUCTION | 0 | 0 | NA | NA | NA | NA | 1.0000 / 1.0000 | no earlier-season vintage archive |
| reception_yds | AIR_SHARE | 2266 / 0.000048 / 0.000096 | 2375 | 0.249672 / 0.692468 | 0.249874 / 0.692870 | 0.017565 / 0.017264 | 0 / NA | 1.0000 / 1.0000 | failed |
| reception_yds | ADOT | 2263 / 0.000108 / 0.000216 | 2373 | 0.249647 / 0.692418 | 0.249703 / 0.692528 | 0.017596 / 0.017351 | 5 / 0.503445 | 1.0000 / 1.0000 | failed |
| reception_yds | WOPR | 2266 / -0.000011 / -0.000023 | 2375 | 0.249672 / 0.692468 | 0.249870 / 0.692862 | 0.017565 / 0.017315 | 0 / NA | 1.0000 / 1.0000 | failed |
| reception_yds | RZ_TARGET_SHARE | 2266 / -0.000023 / -0.000045 | 2375 | 0.249672 / 0.692468 | 0.249701 / 0.692524 | 0.017565 / 0.017546 | 0 / NA | 1.0000 / 1.0000 | failed |
| reception_yds | ROUTE_PARTICIPATION | 0 | 0 | NA | NA | NA | NA | 1.0000 / 1.0000 | insufficient |
| reception_yds | WOPR_SNAP | 2266 / -0.000077 / -0.000154 | 2375 | 0.249672 / 0.692468 | 0.249799 / 0.692720 | 0.017565 / 0.017352 | 0 / NA | 1.0000 / 1.0000 | failed |
| reception_yds | IMPLIED_TEAM_TOTAL | 2260 / 0.000101 / 0.000203 | 2382 | 0.249605 / 0.692332 | 0.249392 / 0.691905 | 0.017691 / 0.018780 | 0 / NA | 1.0000 / 1.0000 | failed / diagnostic |
| reception_yds | CAL_C1 | 2306 / 0.014904 / 0.038873 | 2053 | 0.259792 / 0.722373 | 0.249984 / 0.693115 | 0.086329 / 0.024789 | 72 / -0.082039 | 0.0001 / 0.0011 | failed / diagnostic |
| reception_yds | CAL_PRODUCTION | 0 | 0 | NA | NA | NA | NA | 1.0000 / 1.0000 | no earlier-season vintage archive |
| rush_yds | RZ_CARRY_SHARE | 1093 / 0.000268 / 0.000619 | 1129 | 0.248620 / 0.690624 | 0.249166 / 0.691737 | 0.036496 / 0.017741 | 14 / -0.466763 | 1.0000 / 1.0000 | failed |
| rush_yds | IMPLIED_TEAM_TOTAL | 1091 / -0.000108 / -0.000253 | 1153 | 0.248762 / 0.690903 | 0.249211 / 0.691801 | 0.032121 / 0.021894 | 13 / -0.279176 | 1.0000 / 1.0000 | failed / diagnostic |
| rush_yds | CAL_C1 | 1119 / 0.018217 / 0.048253 | 1177 | 0.272916 / 0.769722 | 0.249867 / 0.692885 | 0.106690 / 0.014886 | 713 / -0.051722 | 0.0001 / 0.0011 | failed / diagnostic |
| rush_yds | CAL_PRODUCTION | 0 | 0 | NA | NA | NA | NA | 1.0000 / 1.0000 | no earlier-season vintage archive |

Calibration interpretation: all research C1 calibrations improve their raw baseline with BH significance, but every calibrated candidate still loses to the closing market on both probability scores. The receptions and receiving-yard calibrations fail the occupied-bucket reliability guard despite improved aggregate ECE. The rushing calibration passes reliability, but fails the market benchmark and vintage/selection requirements. These are diagnostic successes at correcting a weak raw model, not production survivors. All factor-test p-values equal one: their fixed bet gates produce too few independent games for the registered inference. This is underpowered closing-edge evidence, not proof that opportunity is unrelated to production.

| Calibration market | N | Raw Brier / LL | Calibrated Brier / LL | Closing market Brier / LL | BH q | Reliability gate |
|---|---:|---|---|---|---:|---|
| player_receptions | 2338 | 0.254621 / 0.715296 | 0.247474 / 0.688081 | 0.243306 / 0.679688 | 0.001467 | False |
| player_reception_yds | 2053 | 0.259792 / 0.722373 | 0.249984 / 0.693115 | 0.249580 / 0.692280 | 0.001100 | False |
| player_rush_yds | 1177 | 0.272916 / 0.769722 | 0.249867 / 0.692885 | 0.248743 / 0.690860 | 0.001100 | True |

Reliability tables below use fixed over-probability deciles and identical eligible contracts. N is per method/bucket; distributions across bins can change after calibration. Full selection and confirmation bins, game counts, bootstrap intervals, closing-market scores and fit counts are in JSON.

| Market / test | Method | Bucket lower | N | Mean probability | Observed hit |
|---|---|---:|---:|---:|---:|
| player_receptions / AIR_SHARE | baseline | 0.2 | 1 | 0.283806 | 0.000000 |
| player_receptions / AIR_SHARE | baseline | 0.3 | 202 | 0.373281 | 0.396040 |
| player_receptions / AIR_SHARE | baseline | 0.4 | 1050 | 0.451449 | 0.397143 |
| player_receptions / AIR_SHARE | baseline | 0.5 | 947 | 0.546348 | 0.552270 |
| player_receptions / AIR_SHARE | baseline | 0.6 | 106 | 0.624858 | 0.622642 |
| player_receptions / AIR_SHARE | candidate | 0.2 | 1 | 0.284815 | 0.000000 |
| player_receptions / AIR_SHARE | candidate | 0.3 | 201 | 0.373781 | 0.393035 |
| player_receptions / AIR_SHARE | candidate | 0.4 | 1050 | 0.451302 | 0.399048 |
| player_receptions / AIR_SHARE | candidate | 0.5 | 944 | 0.546097 | 0.550847 |
| player_receptions / AIR_SHARE | candidate | 0.6 | 110 | 0.624677 | 0.618182 |
| player_receptions / ADOT | baseline | 0.2 | 1 | 0.283806 | 0.000000 |
| player_receptions / ADOT | baseline | 0.3 | 202 | 0.373281 | 0.396040 |
| player_receptions / ADOT | baseline | 0.4 | 1050 | 0.451449 | 0.397143 |
| player_receptions / ADOT | baseline | 0.5 | 946 | 0.546388 | 0.551797 |
| player_receptions / ADOT | baseline | 0.6 | 105 | 0.624941 | 0.619048 |
| player_receptions / ADOT | candidate | 0.2 | 2 | 0.289430 | 0.000000 |
| player_receptions / ADOT | candidate | 0.3 | 205 | 0.373628 | 0.400000 |
| player_receptions / ADOT | candidate | 0.4 | 1046 | 0.451773 | 0.397706 |
| player_receptions / ADOT | candidate | 0.5 | 950 | 0.546468 | 0.550526 |
| player_receptions / ADOT | candidate | 0.6 | 101 | 0.625154 | 0.623762 |
| player_receptions / WOPR | baseline | 0.2 | 1 | 0.283806 | 0.000000 |
| player_receptions / WOPR | baseline | 0.3 | 202 | 0.373281 | 0.396040 |
| player_receptions / WOPR | baseline | 0.4 | 1050 | 0.451449 | 0.397143 |
| player_receptions / WOPR | baseline | 0.5 | 947 | 0.546348 | 0.552270 |
| player_receptions / WOPR | baseline | 0.6 | 106 | 0.624858 | 0.622642 |
| player_receptions / WOPR | candidate | 0.2 | 1 | 0.286612 | 0.000000 |
| player_receptions / WOPR | candidate | 0.3 | 201 | 0.374789 | 0.393035 |
| player_receptions / WOPR | candidate | 0.4 | 1053 | 0.451397 | 0.399810 |
| player_receptions / WOPR | candidate | 0.5 | 938 | 0.546015 | 0.549041 |
| player_receptions / WOPR | candidate | 0.6 | 113 | 0.625158 | 0.628319 |
| player_receptions / RZ_TARGET_SHARE | baseline | 0.2 | 1 | 0.283806 | 0.000000 |
| player_receptions / RZ_TARGET_SHARE | baseline | 0.3 | 202 | 0.373281 | 0.396040 |
| player_receptions / RZ_TARGET_SHARE | baseline | 0.4 | 1050 | 0.451449 | 0.397143 |
| player_receptions / RZ_TARGET_SHARE | baseline | 0.5 | 947 | 0.546348 | 0.552270 |
| player_receptions / RZ_TARGET_SHARE | baseline | 0.6 | 106 | 0.624858 | 0.622642 |
| player_receptions / RZ_TARGET_SHARE | candidate | 0.2 | 1 | 0.293880 | 0.000000 |
| player_receptions / RZ_TARGET_SHARE | candidate | 0.3 | 188 | 0.377181 | 0.372340 |
| player_receptions / RZ_TARGET_SHARE | candidate | 0.4 | 1067 | 0.450430 | 0.402999 |
| player_receptions / RZ_TARGET_SHARE | candidate | 0.5 | 927 | 0.545388 | 0.549083 |
| player_receptions / RZ_TARGET_SHARE | candidate | 0.6 | 123 | 0.627673 | 0.626016 |
| player_receptions / WOPR_SNAP | baseline | 0.2 | 1 | 0.283806 | 0.000000 |
| player_receptions / WOPR_SNAP | baseline | 0.3 | 202 | 0.373281 | 0.396040 |
| player_receptions / WOPR_SNAP | baseline | 0.4 | 1050 | 0.451449 | 0.397143 |
| player_receptions / WOPR_SNAP | baseline | 0.5 | 947 | 0.546348 | 0.552270 |
| player_receptions / WOPR_SNAP | baseline | 0.6 | 105 | 0.624821 | 0.628571 |
| player_receptions / WOPR_SNAP | candidate | 0.2 | 1 | 0.284567 | 0.000000 |
| player_receptions / WOPR_SNAP | candidate | 0.3 | 202 | 0.373847 | 0.396040 |
| player_receptions / WOPR_SNAP | candidate | 0.4 | 1052 | 0.451516 | 0.398289 |
| player_receptions / WOPR_SNAP | candidate | 0.5 | 943 | 0.546327 | 0.550371 |
| player_receptions / WOPR_SNAP | candidate | 0.6 | 107 | 0.624962 | 0.635514 |
| player_receptions / IMPLIED_TEAM_TOTAL | baseline | 0.2 | 1 | 0.283806 | 0.000000 |
| player_receptions / IMPLIED_TEAM_TOTAL | baseline | 0.3 | 207 | 0.373123 | 0.396135 |
| player_receptions / IMPLIED_TEAM_TOTAL | baseline | 0.4 | 1057 | 0.451641 | 0.398297 |
| player_receptions / IMPLIED_TEAM_TOTAL | baseline | 0.5 | 947 | 0.546002 | 0.551214 |
| player_receptions / IMPLIED_TEAM_TOTAL | baseline | 0.6 | 106 | 0.624760 | 0.613208 |
| player_receptions / IMPLIED_TEAM_TOTAL | candidate | 0.2 | 1 | 0.282447 | 0.000000 |
| player_receptions / IMPLIED_TEAM_TOTAL | candidate | 0.3 | 207 | 0.373365 | 0.391304 |
| player_receptions / IMPLIED_TEAM_TOTAL | candidate | 0.4 | 1049 | 0.451577 | 0.399428 |
| player_receptions / IMPLIED_TEAM_TOTAL | candidate | 0.5 | 952 | 0.545824 | 0.548319 |
| player_receptions / IMPLIED_TEAM_TOTAL | candidate | 0.6 | 109 | 0.624599 | 0.623853 |
| player_receptions / CAL_C1 | baseline | 0.0 | 32 | 0.043652 | 0.343750 |
| player_receptions / CAL_C1 | baseline | 0.1 | 70 | 0.157752 | 0.400000 |
| player_receptions / CAL_C1 | baseline | 0.2 | 211 | 0.260692 | 0.421801 |
| player_receptions / CAL_C1 | baseline | 0.3 | 458 | 0.355984 | 0.403930 |
| player_receptions / CAL_C1 | baseline | 0.4 | 662 | 0.449975 | 0.457704 |
| player_receptions / CAL_C1 | baseline | 0.5 | 504 | 0.544995 | 0.492063 |
| player_receptions / CAL_C1 | baseline | 0.6 | 258 | 0.641899 | 0.550388 |
| player_receptions / CAL_C1 | baseline | 0.7 | 116 | 0.739576 | 0.594828 |
| player_receptions / CAL_C1 | baseline | 0.8 | 23 | 0.843690 | 0.608696 |
| player_receptions / CAL_C1 | baseline | 0.9 | 4 | 0.913664 | 1.000000 |
| player_receptions / CAL_C1 | candidate | 0.3 | 26 | 0.353406 | 0.384615 |
| player_receptions / CAL_C1 | candidate | 0.4 | 1177 | 0.478161 | 0.429057 |
| player_receptions / CAL_C1 | candidate | 0.5 | 1130 | 0.521776 | 0.507965 |
| player_receptions / CAL_C1 | candidate | 0.6 | 5 | 0.608940 | 0.800000 |
| player_reception_yds / AIR_SHARE | baseline | 0.1 | 1 | 0.178771 | 0.000000 |
| player_reception_yds / AIR_SHARE | baseline | 0.3 | 4 | 0.356009 | 0.750000 |
| player_reception_yds / AIR_SHARE | baseline | 0.4 | 913 | 0.493900 | 0.475356 |
| player_reception_yds / AIR_SHARE | baseline | 0.5 | 1457 | 0.504482 | 0.488675 |
| player_reception_yds / AIR_SHARE | candidate | 0.1 | 1 | 0.174485 | 0.000000 |
| player_reception_yds / AIR_SHARE | candidate | 0.3 | 4 | 0.350372 | 0.750000 |
| player_reception_yds / AIR_SHARE | candidate | 0.4 | 1169 | 0.492312 | 0.468777 |
| player_reception_yds / AIR_SHARE | candidate | 0.5 | 1201 | 0.507674 | 0.497918 |
| player_reception_yds / ADOT | baseline | 0.1 | 1 | 0.178771 | 0.000000 |
| player_reception_yds / ADOT | baseline | 0.3 | 4 | 0.356009 | 0.750000 |
| player_reception_yds / ADOT | baseline | 0.4 | 912 | 0.493947 | 0.474781 |
| player_reception_yds / ADOT | baseline | 0.5 | 1456 | 0.504479 | 0.489011 |
| player_reception_yds / ADOT | candidate | 0.1 | 1 | 0.168010 | 0.000000 |
| player_reception_yds / ADOT | candidate | 0.3 | 4 | 0.350370 | 0.750000 |
| player_reception_yds / ADOT | candidate | 0.4 | 1091 | 0.489608 | 0.470211 |
| player_reception_yds / ADOT | candidate | 0.5 | 1277 | 0.509197 | 0.494910 |
| player_reception_yds / WOPR | baseline | 0.1 | 1 | 0.178771 | 0.000000 |
| player_reception_yds / WOPR | baseline | 0.3 | 4 | 0.356009 | 0.750000 |
| player_reception_yds / WOPR | baseline | 0.4 | 913 | 0.493900 | 0.475356 |
| player_reception_yds / WOPR | baseline | 0.5 | 1457 | 0.504482 | 0.488675 |
| player_reception_yds / WOPR | candidate | 0.1 | 1 | 0.174601 | 0.000000 |
| player_reception_yds / WOPR | candidate | 0.3 | 4 | 0.350658 | 0.750000 |
| player_reception_yds / WOPR | candidate | 0.4 | 1111 | 0.492794 | 0.475248 |
| player_reception_yds / WOPR | candidate | 0.5 | 1259 | 0.506638 | 0.490866 |
| player_reception_yds / RZ_TARGET_SHARE | baseline | 0.1 | 1 | 0.178771 | 0.000000 |
| player_reception_yds / RZ_TARGET_SHARE | baseline | 0.3 | 4 | 0.356009 | 0.750000 |
| player_reception_yds / RZ_TARGET_SHARE | baseline | 0.4 | 913 | 0.493900 | 0.475356 |
| player_reception_yds / RZ_TARGET_SHARE | baseline | 0.5 | 1457 | 0.504482 | 0.488675 |
| player_reception_yds / RZ_TARGET_SHARE | candidate | 0.1 | 1 | 0.178235 | 0.000000 |
| player_reception_yds / RZ_TARGET_SHARE | candidate | 0.3 | 4 | 0.355318 | 0.750000 |
| player_reception_yds / RZ_TARGET_SHARE | candidate | 0.4 | 993 | 0.494235 | 0.478348 |
| player_reception_yds / RZ_TARGET_SHARE | candidate | 0.5 | 1377 | 0.504821 | 0.487291 |
| player_reception_yds / WOPR_SNAP | baseline | 0.1 | 1 | 0.178771 | 0.000000 |
| player_reception_yds / WOPR_SNAP | baseline | 0.3 | 4 | 0.356009 | 0.750000 |
| player_reception_yds / WOPR_SNAP | baseline | 0.4 | 913 | 0.493900 | 0.475356 |
| player_reception_yds / WOPR_SNAP | baseline | 0.5 | 1457 | 0.504482 | 0.488675 |
| player_reception_yds / WOPR_SNAP | candidate | 0.1 | 1 | 0.176138 | 0.000000 |
| player_reception_yds / WOPR_SNAP | candidate | 0.3 | 4 | 0.352213 | 0.750000 |
| player_reception_yds / WOPR_SNAP | candidate | 0.4 | 1092 | 0.493378 | 0.467033 |
| player_reception_yds / WOPR_SNAP | candidate | 0.5 | 1278 | 0.506005 | 0.497653 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | baseline | 0.1 | 1 | 0.178771 | 0.000000 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | baseline | 0.3 | 4 | 0.356009 | 0.750000 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | baseline | 0.4 | 918 | 0.493812 | 0.473856 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | baseline | 0.5 | 1459 | 0.504500 | 0.489376 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | candidate | 0.1 | 1 | 0.178565 | 0.000000 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | candidate | 0.3 | 3 | 0.345001 | 0.666667 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | candidate | 0.4 | 989 | 0.491028 | 0.448938 |
| player_reception_yds / IMPLIED_TEAM_TOTAL | candidate | 0.5 | 1389 | 0.509694 | 0.508279 |
| player_reception_yds / CAL_C1 | baseline | 0.0 | 11 | 0.035220 | 0.636364 |
| player_reception_yds / CAL_C1 | baseline | 0.1 | 11 | 0.157186 | 0.454545 |
| player_reception_yds / CAL_C1 | baseline | 0.2 | 49 | 0.267614 | 0.367347 |
| player_reception_yds / CAL_C1 | baseline | 0.3 | 207 | 0.357811 | 0.478261 |
| player_reception_yds / CAL_C1 | baseline | 0.4 | 491 | 0.456584 | 0.454175 |
| player_reception_yds / CAL_C1 | baseline | 0.5 | 696 | 0.550647 | 0.479885 |
| player_reception_yds / CAL_C1 | baseline | 0.6 | 438 | 0.644297 | 0.511416 |
| player_reception_yds / CAL_C1 | baseline | 0.7 | 122 | 0.737794 | 0.549180 |
| player_reception_yds / CAL_C1 | baseline | 0.8 | 21 | 0.831584 | 0.619048 |
| player_reception_yds / CAL_C1 | baseline | 0.9 | 7 | 0.917274 | 0.714286 |
| player_reception_yds / CAL_C1 | candidate | 0.4 | 203 | 0.493239 | 0.463054 |
| player_reception_yds / CAL_C1 | candidate | 0.5 | 1850 | 0.511224 | 0.487027 |
| player_rush_yds / RZ_CARRY_SHARE | baseline | 0.0 | 1 | 0.096386 | 1.000000 |
| player_rush_yds / RZ_CARRY_SHARE | baseline | 0.1 | 2 | 0.108545 | 0.000000 |
| player_rush_yds / RZ_CARRY_SHARE | baseline | 0.3 | 10 | 0.357364 | 0.200000 |
| player_rush_yds / RZ_CARRY_SHARE | baseline | 0.4 | 459 | 0.490534 | 0.429194 |
| player_rush_yds / RZ_CARRY_SHARE | baseline | 0.5 | 656 | 0.506161 | 0.521341 |
| player_rush_yds / RZ_CARRY_SHARE | baseline | 0.6 | 1 | 0.604029 | 1.000000 |
| player_rush_yds / RZ_CARRY_SHARE | candidate | 0.0 | 1 | 0.090088 | 1.000000 |
| player_rush_yds / RZ_CARRY_SHARE | candidate | 0.1 | 2 | 0.101543 | 0.000000 |
| player_rush_yds / RZ_CARRY_SHARE | candidate | 0.2 | 1 | 0.289123 | 0.000000 |
| player_rush_yds / RZ_CARRY_SHARE | candidate | 0.3 | 12 | 0.359503 | 0.250000 |
| player_rush_yds / RZ_CARRY_SHARE | candidate | 0.4 | 547 | 0.485050 | 0.482633 |
| player_rush_yds / RZ_CARRY_SHARE | candidate | 0.5 | 566 | 0.514118 | 0.485866 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | baseline | 0.0 | 1 | 0.096386 | 1.000000 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | baseline | 0.1 | 2 | 0.108545 | 0.000000 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | baseline | 0.3 | 10 | 0.357364 | 0.200000 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | baseline | 0.4 | 467 | 0.490438 | 0.432548 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | baseline | 0.5 | 672 | 0.506085 | 0.516369 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | baseline | 0.6 | 1 | 0.604029 | 1.000000 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | candidate | 0.0 | 2 | 0.097964 | 0.500000 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | candidate | 0.1 | 1 | 0.103427 | 0.000000 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | candidate | 0.3 | 7 | 0.349377 | 0.285714 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | candidate | 0.4 | 485 | 0.484811 | 0.455670 |
| player_rush_yds / IMPLIED_TEAM_TOTAL | candidate | 0.5 | 658 | 0.514828 | 0.500000 |
| player_rush_yds / CAL_C1 | baseline | 0.0 | 31 | 0.039353 | 0.483871 |
| player_rush_yds / CAL_C1 | baseline | 0.1 | 34 | 0.155735 | 0.529412 |
| player_rush_yds / CAL_C1 | baseline | 0.2 | 63 | 0.253688 | 0.428571 |
| player_rush_yds / CAL_C1 | baseline | 0.3 | 141 | 0.359244 | 0.446809 |
| player_rush_yds / CAL_C1 | baseline | 0.4 | 300 | 0.451667 | 0.480000 |
| player_rush_yds / CAL_C1 | baseline | 0.5 | 363 | 0.549543 | 0.495868 |
| player_rush_yds / CAL_C1 | baseline | 0.6 | 182 | 0.638718 | 0.516484 |
| player_rush_yds / CAL_C1 | baseline | 0.7 | 37 | 0.734937 | 0.270270 |
| player_rush_yds / CAL_C1 | baseline | 0.8 | 20 | 0.828191 | 0.600000 |
| player_rush_yds / CAL_C1 | baseline | 0.9 | 6 | 0.956378 | 0.333333 |
| player_rush_yds / CAL_C1 | candidate | 0.4 | 1176 | 0.465101 | 0.479592 |
| player_rush_yds / CAL_C1 | candidate | 0.5 | 1 | 0.520592 | 1.000000 |
