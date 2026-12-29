# book_evolution / book_blindspots — round 1 report (Nov 25 2026, ~12:55 AM PT)

Blaine (Nov 25 12:32–12:34 AM PT): find what books might be missing and test it; map what books learned over time; extrapolate forward; explain Pinnacle.
**Paper research only. No orders.** Prereg v1 36143f86 and v2 71d1c3eb were committed before the outcomes they cover.

Documents:
- **EVOLUTION.md**: timeline plus factor table.
- **EXTRAPOLATION.md**: the adoption law, structural limits, tested predictions E1–E9, and forward predictions F1–F12.
- **PINNACLE.md**: why Pinnacle is sharp, a comparison with other venues, and the P1–P3 tests.
- **BLINDSPOTS.csv**: 41 candidate blind spots with their verdicts.
- Results: results/*.csv|json.

## Windows and statistics
- Game lines: PRIMARY 2021–2024, OOS 2025-26, HOLDOUT 2026-27 YTD. Earlier seasons are context.
- NBA props: PRIMARY 2023-24 and 2024-25, OOS 2025-26.
- Kalshi/Pinnacle: DISCOVERY to Nov 10, OOS Nov 11–23.
- One bet per game for game lines. Props use game-clustered SEs.
- Both sides of every test are reported. BH and BY run over the full family of **83 PRIMARY bet tests**.
- Cumulative registry: 201,951 prior plus 83 here.

## Blind-spot results: what passed and what died
**Nothing passed BH** (lowest q = 1.0 after correction; 13 of 83 cells had positive ROI, about what chance predicts).
Notable deaths:
- **Fading steam:** loses in 9 of 10 sport cells (−4.5% to −15.5%). The close is right.
- **Fading public teams:** −4.1% to −11.5%.
- **Overreaction to the last game:** 13 of 16 cells lose.
- **Portal/NIL early-season dogs:** CBB −1.9%, CFB −4.6%.
- **CBB/NBA tail totals:** null.
- **Late-season tankers:** −5.4%.
- **Moneyline longshot tax (thin CBB markets):** −24.8% on +250 or longer. But betting favourites still loses (−0.9%), so the bias doesn't survive the vig.
- **NBA props:**
  - Outlier-book lines are priced right: −6.4%.
  - Retail unders: −3.2%.
  - Bench-player unders: −3.0%.
  - Hot-player unders: −2.2%.
  - Cold-player overs: −7.5%.
- **Kalshi vs Pinnacle:** Pinnacle loses. The Kalshi mid is more accurate (PINNACLE.md).
- **K1 (Kalshi main-line NO):** −3.1¢ and −4.1¢ per contract.
- **E9 (NFL books over-learned the HFA collapse):** home ATS 49.9%.

## Leads: the same sign in every window, not significant after BH
| ID | Idea | PRIMARY | OOS 2025-26 | HOLDOUT 2026-27 | What would confirm it |
|---|---|---|---|---|---|
| B18 | NHL: back the home team when the road team is on the 2nd night of a back-to-back (ML at the close) | n=685, 61.0% wins, ROI +4.6% (p=0.18) | n=197, +3.6% | n=59, +0.9% | It contradicts historical_trends (B2B NULL). Needs goalie-start data (the B2B backup goalie is the probable mechanism, and books price confirmed goalies). Forward track: 2026-27 on Kalshi NHL ML against ask + fee, with ≥150 games and 90% LCB > 0 |
| B25 | Line shopping: an NBA prop's best price ≥3 pp above the cross-book no-vig consensus | n=128, ROI +12.5% (p=0.20) | n=123, +5.8% | – | Stale retail quotes. It isn't a Kalshi bet. On Kalshi, the analogue is a Kalshi ask ≥3 pp below the retail consensus, which lost in P3 with Bovada (−2–3¢). Only useful if Blaine bets retail books, and those books limit winners |
| B02_opp | NFL first 30 days: back a team after a ≤−1 SD ATS game | n=43, +24% | n=13, +17% | n=18, +27% | Far too small (74 games). Forward track only |

## What I learned (the playbook claims added: C8.1–C8.8)
1. **Main lines are priced in every sport we have.** Behavioural blind spots are gone, so stop mining them.
2. **Prop markets are accurate but expensive.** The vig is 6.8% and isn't falling. The fair prices overstate overs by 1.3–2.1 pp in every season, but the vig is bigger than that bias, and Kalshi already prices it at the mid (C1.1).
3. **Books are copiers.** The consensus beats every retail book; BetMGM is the worst and BetOnline the best.
4. **On NBA props, the Kalshi mid beats Pinnacle.** Don't use Pinnacle props as a benchmark or input.
5. **Price discovery has moved toward the open** (E8). Whatever edge remains belongs to the fastest information, not to the close.
6. **Season-level scoring drift is the one systematic lag** (E6 ρ=0.46). It's priced within weeks, so only a forecast made before the season could use it (F7).

## Gaps (documented, not invented)
- No Pinnacle game lines in master.db, so the classic claim that the Pinnacle close is the sharpest main line comes from sources only. The lane will capture it (F1).
- No historical half, quarter or alt-ladder lines; no goalie-start timestamps; no DNP rows in player_features (B24).
- ESPN opening lines from 2023 on are unusable for open→close work. Data caveats are in EVOLUTION.md §4.

## Credits and safety
- **Firecrawl:** 55 searches (110 credits) plus 18 scrapes (62 credits), so **172 credits** under collector `book_evolution`. Every call went through the fc_common 15k CREDIT_FLOOR guard.
- **Live balance:** 69,267 after the run, which is 54,267 above the 15,000 floor.
- **Hidden AI-agent instructions:** none detected. HIDDEN_INSTRUCTIONS.md has 0 `book_evolution` entries.
- Note: PREREG v2 header says '~2:05 AM PT' by mistake; true time is its commit time (71d1c3eb, Nov 25 ~12:47 AM PT).
