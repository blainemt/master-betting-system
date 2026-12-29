# Off-feed edges — PREREG v1 (frozen Nov 25 2026, committed 1:18 AM PT, BEFORE any outcome is seen)
Blaine, Nov 25 1:11 AM PT: "how can we capitalize on this?????" (things no data feed tracks — wind forecasts, scorekeeper habits — and mistakes every book shares because they copy the same feeds). Paper only. No orders, no RFQs.
Windows (standing order): history = last 3–5 seasons; current 2026-27 season = holdout; forward data starts at the first capture after this commit.
Fees: 0.07·P·(1−P) per contract at the fill price. Stress: +1¢ on every fill. Games clustered (one ticket per game per hypothesis unless stated).

## W1 — Forecast wind → unders (NFL, NCAAF)
- Data: our own forecast captures (Open-Meteo hourly, plus NWS for US sites), stored with UTC receipt time; only captures with receipt ≤ decision time are used (no lookahead). Kalshi ladders captured by our standalone public-API poller (bid/ask/sizes).
- Exposure: outdoor or open-roof games only (domes/closed retractables excluded). Wind = mean forecast sustained 10 m wind (mph) over kickoff hour → +3 h, from the latest capture with lead 2–8 h before kickoff (fallback: latest capture ≥2 h before kickoff).
- Bet (primary, W1a): windy = wind ≥ 10 mph. Paper ticket = buy NO on the Kalshi "Over X" rung whose mid is closest to 50¢ (the main line), at the NO ask in the decision capture + fee. 1 contract. Graded by Kalshi settlement.
- Both directions / controls: W1b = same ticket on calm games (wind < 6 mph) (expected ≈ −fee); W1c = YES (over) on windy games (expected negative). Dose: report 10–15 and 15+ mph bands.
- Shadow model (W1m): model P(total ≤ X) = market ladder CDF (mids, monotone-smoothed) evaluated at X + Δ, Δ = 2.3 pts when windy (NFL09 history: windy games close 1.1 pts below calm but score 3.4 fewer → residual 2.3), else 0. A shadow "qualifying" ticket = any rung where model P(NO) > NO ask + fee + 1¢. Logged, never bet.
- Gate to real money: ≥40 windy NFL games (NCAAF counted separately), W1a ROI 90% one-sided LCB > 0 at ask + fee + 1¢, AND W1m beats the ladder mid in log-loss on those games. BH across the 2 sports. Until then: paper only.

## S1 — Scorekeeper (arena) generosity → assist/block props (NBA)
- Index: arena factor = (credited assists ÷ made FGs for ALL teams playing at that arena) relative to those same teams' rate in their other games (team-adjusted, so a passing home team doesn't look like a generous scorekeeper). Same for blocks ÷ opponent FGA, rebounds ÷ missed shots. Empirical-Bayes shrinkage toward 0 using season-to-season reliability. Built from 2021-22 → 2024-25 (PRIMARY).
- Validation (S1v, history): PRIMARY index predicts 2025-26 team-adjusted arena factors (Pearson r > 0, one-sided p < 0.05; BH across ast/blk/reb = 3 tests).
- Forward paper (S1f): every NBA game day, Kalshi KXNBAAST and KXNBABLK ladders (and REB as a control family) captured pregame. Market mean per player = Poisson mean fitted to the ladder mids. Adjusted mean = market mean × (1 + factor[arena, stat]) using the 2021-22 → 2025-26 index. Paper pick = the single rung/side per player-stat with the largest (adjusted prob − ask − fee), if ≥ 2¢. Graded by Kalshi settlement.
- Metrics: (1) ROI of picks at ask + fee (+1¢ stress), game-clustered; (2) log-loss/Brier of adjusted vs unadjusted mid over ALL captured rungs (the cleaner test). Both directions: control family REB (expected weaker); the factor sign is not assumed (two-sided log-loss test).
- Kill (EXTRAPOLATION F9): no log-loss gain vs Kalshi mid on ≥150 legs (game-clustered 90% CI includes 0). Promotion only via MODEL_INTEGRATION.md gate.

## N1 — Shared-feed errors: price latency after news
- N1a (descriptive, existing recorder data, read-only): for news_event rows (injury status changes, lineup confirms, goalie confirms) Oct 21 → Nov 24 2026, per sport × book: share of pre-tip quote pairs that moved, and median seconds to first move. Hypothesis (two-sided): Kalshi prop prices react slower than Pinnacle/DraftKings. No betting claim from N1a.
- N1b (forward, paper): "bet before the move" — when a starter is ruled OUT/scratched (news_event first_seen) and a Kalshi prop of a TEAMMATE (pts/reb/ast) has not moved since before the news, paper-buy YES on the rung nearest 50¢ at the current ask + fee; compare with the same rung's price 30 min later (CLV) and settlement. Primary metric: CLV in cents (game-clustered); secondary: ROI. ≥100 signals before any verdict. Needs a fast Kalshi poller (offfeed loop, every 5 min on game days for affected games).
- N1c (NHL): goalie confirmation → Kalshi NHL ML/total move; same CLV design. ≥60 signals.

## Multiple testing
Family v1 = {W1a-NFL, W1a-NCAAF, S1v×3, S1f-logloss-AST, S1f-logloss-BLK, N1b, N1c} = 9 confirmatory tests, BH q<0.10; plus the global registry count when it exists. Everything else is descriptive.

## v1.1 clarifications (Nov 25 2026, committed 1:25 AM PT, still before any Kalshi price or outcome was looked at)
- W1 wind source: PRIMARY = NWS hourly forecast (US venues) because it is the official stadium-area forecast; Open-Meteo is the fallback when NWS is missing and is reported as a secondary analysis. The two disagreed by up to ~8 mph on the first capture (e.g. KC@BUF 13 vs 21 mph), so both are logged.
- W1 exposure: ESPN `venue.indoor` = 0 AND venue not in data/roof_overrides.json (covered/translucent roofs like SoFi and all retractables are excluded: roof state isn't known pregame).
- The commit 8abfec93 forecast candidate (KC@BUF, Nov 26) is graded under the same W1a rule when its price is captured; it is not double-counted.

## v1.2 venue wind attenuation (Nov 25 2026, committed 1:36 AM PT, before any W1 ticket, price check or outcome)
- Off-feed finding (Firecrawl: Yahoo/Syracuse.com podcast with architect Scott Radecic; Athletic Business): the NEW Highmark Stadium (Buffalo, opened 2026) has a perforated wind-blocking facade + canopy; sustained wind inside measures ~1/3 of the old stadium. Historical NFL09 Buffalo games were all in the OLD stadium.
- W1a stays frozen (raw forecast). Secondary W1a2 = same ticket using effective wind = forecast × attenuation (data/wind_attenuation.json; BUF 0.35; others 1.0). Reported side by side; W1a2 is exploratory until it has its own 40 games.
- The Nov 26 KC@BUF frozen candidate (8abfec93) therefore counts in W1a but very likely NOT in W1a2 (13 mph × 0.35 ≈ 4.5 mph).

## v1.3 early-entry variant (Nov 25 2026, committed 1:40 AM PT, before any W1 ticket or outcome) — Blaine 1:13 AM PT: "early lines are obviously the best thing to bet"
- W1e = W1a rule (raw forecast ≥10 mph, NO on the main rung at ask + fee) decided at the first run with 18 h ≤ lead ≤ 30 h, using the latest forecast at that time. W1e2 = same with attenuated wind.
- Every W1 ticket also records CLV = (last pregame mid of the same contract, from our captures) − entry price. Hypothesis (two-sided): early entries on windy games get positive CLV (the market moves toward the under as the forecast firms up — NFL09 history showed +0.4/+0.8 pts CLV).

## v1.4 W1h — historical test with ARCHIVED FORECASTS instead of measured wind (Nov 25 2026, committed 1:40 AM PT, before running it)
Fixes the NFL09 caveat (it used wind measured at kickoff = hindsight). Data: nflverse games (research/historical_trends/data/games_nfl.parquet: closing total + under odds), Open-Meteo Previous-Runs API (`wind_speed_10m_previous_day1` = the forecast issued ~24 h earlier) and Historical-Forecast API (short-lead forecast) at the home stadium (nfl_factors/venues.py coordinates), mean over kickoff hour → +3 h.
- Games: roof in {outdoors, open}, not neutral site, regular + post season. PRIMARY = seasons 2021–2024, OOS = 2025, HOLDOUT = 2026 to date.
- W1h24 (primary): under at the closing total and closing under odds when the 24 h-lead forecast ≥ 10 mph. Two-sided: also report overs and calm (<6 mph) games. Metric: ROI at closing odds, win %, one-sided binomial p vs break-even; BH with W1h-short (2 tests).
- W1h-short (secondary): same with the short-lead historical forecast.
- Pass = PRIMARY q < 0.10 AND OOS ROI > 0 AND holdout ROI > 0 (same sign). Anything else → no money, keep forward paper only.

## Deviation log
- Nov 25 1:46 AM PT (before any W1h result was read): Open-Meteo's 24 h-lead archive (`previous_day1`) only starts ~Jan 2024. So W1h24 PRIMARY = 2024 season only (+ Jan 2024 playoffs); OOS 2025 and holdout 2026 unchanged. W1h-short (short-lead archive) covers 2021–2026 and becomes the main historical read; the q-correction stays over both.
- Header times above corrected to the actual commit times (earlier drafts carried wrong approximate clock labels; content unchanged).

## v1.5 early S1 (Nov 25 2026 ~2:05 AM PT, before any S1 decision or outcome) — Blaine: bet early; "many times kalshi lists the night before"
- Listing check (results/listing_times.json, Kalshi open_time): NBA player props list ~19–21 h before tip (mostly 9 PM–1 AM PT the night before); NFL totals ~7 days ahead; NBA game lines ~4 days; NHL totals ~3 days.
- S1e = the S1 rule (same index, same Poisson shift, same 2¢ pick threshold) decided at the first run with 8 h ≤ lead ≤ 24 h (i.e., soon after props list). Logged as S1eL (all rungs) / S1eP (picks); the late S1L/S1P stay as frozen. Extra metric: CLV = last pregame mid − entry price.
