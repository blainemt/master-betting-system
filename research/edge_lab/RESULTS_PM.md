# PM1 results — prediction markets vs outcomes (frozen HYPOTHESES_PM.md + Addendum A)

Generated 2026-10-21T20:14:25.776690+00:00 (UTC). Single BH family of 213 IDs, q=0.10. Untestable IDs have p=1 and stay in the denominator.

## Coverage

Mapping audit: `{"not single-game winner series": 97, "matched": 2851, "unparseable title/date (summer league, series, exhibition)": 719, "no unique verified-start match": 280, "start conflict ESPN vs Odds API (>20 min)": 11, "void/tie/unsettled (excluded, refunded)": 5}`

Kalshi game-winner markets with minute candles: 1031 (by period: {'initial': 73, 'dev': 622, 'oos': 336}).

Execution caveat: historical Kalshi candles give bid/ask closes without depth, and dated fee schedules are unverified, so by the registration no historical test can be a survivor; `would_pass_stats` shows whether the statistics alone would pass.

## Scored tests (Kalshi, OOS 2026-01-01 → cutoff)

| ID | Sport | Test | OOS N | Clusters | Avg ask | Hit | ROI | 95% CI | p | q | Dev N / ROI | 2025+ N / ROI |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---|
| H3-049 | NBA | H3 .05-.20 | 9 | 9 | 0.160 | 0.333 | +91.1% | – | 1.0000 | 1.000 | 10 / -100.0% | 20 / -10.7% |
| H3-050 | NBA | H3 .20-.40 | 32 | 32 | 0.311 | 0.375 | +13.3% | [-38.1%, +66.8%] | 0.2988 | 1.000 | 49 / -26.5% | 110 / -0.3% |
| H3-051 | NBA | H3 .60-.80 | 43 | 43 | 0.683 | 0.651 | -7.4% | [-28.2%, +12.2%] | 0.7652 | 1.000 | 58 / -1.1% | 121 / -5.9% |
| H3-052 | NBA | H3 .80-.95 | 23 | 23 | 0.842 | 0.783 | -8.5% | – | 1.0000 | 1.000 | 18 / -2.5% | 44 / -6.9% |
| H3-053 | NFL | H3 .05-.20 | 4 | 4 | 0.148 | 0.000 | -100.0% | – | 1.0000 | 1.000 | 0 / – | 4 / -100.0% |
| H3-054 | NFL | H3 .20-.40 | 3 | 3 | 0.367 | 0.000 | -100.0% | – | 1.0000 | 1.000 | 2 / -100.0% | 5 / -100.0% |
| H3-055 | NFL | H3 .60-.80 | 8 | 8 | 0.670 | 0.125 | -81.9% | – | 1.0000 | 1.000 | 3 / -4.3% | 11 / -60.6% |
| H3-056 | NFL | H3 .80-.95 | 4 | 4 | 0.863 | 1.000 | +14.6% | – | 1.0000 | 1.000 | 0 / – | 4 / +14.6% |
| H3-057 | NHL | H3 .05-.20 | 0 | 0 | – | – | – | – | 1.0000 | 1.000 | 0 / – | 0 / – |
| H3-058 | NHL | H3 .20-.40 | 16 | 16 | 0.355 | 0.500 | +33.3% | – | 1.0000 | 1.000 | 61 / +10.4% | 77 / +15.2% |
| H3-059 | NHL | H3 .60-.80 | 26 | 26 | 0.645 | 0.538 | -19.0% | – | 1.0000 | 1.000 | 66 / -11.3% | 92 / -13.5% |
| H3-060 | NHL | H3 .80-.95 | 0 | 0 | – | – | – | – | 1.0000 | 1.000 | 0 / – | 0 / – |
| H4-073 | NBA | H4 continue | 15 | 15 | 0.521 | 0.733 | +35.5% | – | 1.0000 | 1.000 | 20 / -30.6% | 35 / -3.3% |
| H4-074 | NBA | H4 fade | 15 | 15 | 0.489 | 0.267 | -47.6% | – | 1.0000 | 1.000 | 20 / +26.1% | 35 / -6.8% |
| H4-075 | NFL | H4 continue | 2 | 2 | 0.615 | 1.000 | +58.7% | – | 1.0000 | 1.000 | 0 / – | 2 / +58.7% |
| H4-076 | NFL | H4 fade | 2 | 2 | 0.395 | 0.000 | -100.0% | – | 1.0000 | 1.000 | 0 / – | 2 / -100.0% |
| H4-077 | NHL | H4 continue | 0 | 0 | – | – | – | – | 1.0000 | 1.000 | 3 / +17.6% | 3 / +17.6% |
| H4-078 | NHL | H4 fade | 0 | 0 | – | – | – | – | 1.0000 | 1.000 | 3 / -31.0% | 3 / -31.0% |

## Calibration: Kalshi game-winner ask at T−60m vs realized (all periods, canonical side)

| Ask bucket | N | Avg ask | Hit rate | Break-even incl. fee |
|---|---:|---:|---:|---:|
| 0.00-0.05 | 1 | 0.020 | 0.000 | 0.030 |
| 0.10-0.20 | 24 | 0.153 | 0.125 | 0.167 |
| 0.20-0.30 | 43 | 0.248 | 0.209 | 0.268 |
| 0.30-0.40 | 149 | 0.349 | 0.403 | 0.369 |
| 0.40-0.50 | 279 | 0.446 | 0.480 | 0.466 |
| 0.50-0.60 | 251 | 0.546 | 0.566 | 0.566 |
| 0.60-0.70 | 164 | 0.640 | 0.579 | 0.660 |
| 0.70-0.80 | 60 | 0.743 | 0.683 | 0.763 |
| 0.80-0.85 | 23 | 0.815 | 0.696 | 0.832 |
| 0.85-0.90 | 23 | 0.865 | 0.913 | 0.875 |
| 0.90-0.95 | 2 | 0.910 | 1.000 | 0.920 |

## H1C descriptive (report-only): Kalshi NFL T−60m mid vs nflverse close no-vig

`{"n": 0}`

## Untestable / report-only families

- H1C kalshi: report-only by registration: nflverse closes are date-only (no decision-time pairing)
- H1C polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H1R kalshi: untestable: recorder Pinnacle game-market history begins 2026-10-21; no overlap with settled PM history
- H1R polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H2 kalshi: untestable: news_event + simultaneous sharp/PM quotes only exist from 2026-10-21; no settled overlap
- H2 polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H3 polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H4 polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H5 cross: untestable: needs two simultaneous historical books; Polymarket history has no bid/ask
- H6 kalshi: untestable: needs simultaneous Pinnacle (none before 2026-10-21)
- H6 polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H7 kalshi: untestable: needs simultaneous Pinnacle (none before 2026-10-21)
- H7 polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- H8 kalshi: untestable: needs simultaneous Pinnacle (none before 2026-10-21)
- H8 polymarket: untestable: Polymarket price history is last-trade only (bid/ask NULL); no executable ask
- AL1 kalshi: untestable now: historical Kalshi alt-ladder candles not yet acquired (pm_alt_prices empty at cutoff); forward paper tracking only
- AL2 kalshi: untestable now: historical Kalshi alt-ladder candles not yet acquired (pm_alt_prices empty at cutoff); forward paper tracking only
- AL3 kalshi: untestable: no public Kalshi combo price history acquired; forward capture only
- AL4 kalshi: untestable now: historical Kalshi alt-ladder candles not yet acquired (pm_alt_prices empty at cutoff); forward paper tracking only

## Verdict

Survivors: 0. Statistically passing (execution unverified): none.


## Run log
- **13:13 PT:** first run. Zero bets were formed because of a unit bug: the PM collector stored the historical tier's dollar-string `close` divided by 100 (checked against the raw cache, e.g. "0.4000" was stored as 0.004). No outcome statistics were computed or viewed. The scorer was fixed to rescale per market, and the run was repeated once at 13:16 PT; this file is that rerun.
- **Kalshi coverage:** history acquisition was stopped at 13:08 PT (see PM_DATA.md) with about 1/3 of game-winner histories collected. OOS (2026-01-01+) has 143 NBA, 127 NHL and 23 NFL games with candles, so most cells have fewer than 30 OOS clusters and are untestable by rule.
- **H1C descriptive:** N=0, because the nflverse close join returned no rows (`book_or_source` naming). It is report-only by registration and was not pursued.
- **Verdict:** 0 survivors among 213 IDs (min q = 1.0). The two scorable cells (NBA H3 .20–.40 and .60–.80) are not significant. On calibration, Kalshi game-winner asks at T−60m track realized rates within noise. There is no favorite–longshot pattern big enough to beat the fee: the 0.60–0.85 asks hit slightly below break-even and the 0.30–0.40 asks slightly above. Coverage is too thin to say more.
