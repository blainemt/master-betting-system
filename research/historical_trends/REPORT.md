# Historical betting trends: carried over, faded, or flipped? (Nov 24 2026, ~9:45 PM PT)

Blaine (Nov 24): "use it to see if you can anlayze historical trends that have carried over into modern day games or maybe its quite the oppsoite and thats interesting too."
Paper research only — no Kalshi orders. Preregistration: PREREG.md (commit 5c9cd026, written before any outcome was computed). Code: harvest.py, espn_backfill.py, load.py, trends.py, extras.py, make_report.py. Full numbers: results/trend_results.csv, results/table.md, results/extras.json.

## What was done
- **Firecrawl harvest:** 57 searches (114 credits, collector `historical_trends`) across Covers, Action Network/Bet Labs, Sports Insights, VSiN, BetIQ/TeamRankings, Boyd's Bets, The Athletic, NBER/JSTOR/ScienceDirect/RePEc papers. **TRENDS_CATALOG.csv: 70 trends** (claimed rule, era, claimed record, source URL). No hidden AI-agent instructions were detected on any harvested page (HIDDEN_INSTRUCTIONS.md has 0 `historical_trends` entries).
- **Data (≈200k graded games):** nflverse NFL 1999–2026 (closing spread/total/ML, rest, kickoff, roof, wind, temp); SportsbookReviewsOnline free archives (robots allow) for NBA/NHL/CFB 2007–2022, CBB 2007–2021, MLB 2010–2021 and NFL open lines 2007–2021; new free ESPN backfill (open+close, fixed provider priority) for NBA/NHL/CFB 2023–2026 and MLB 2022–2025; existing data/cbb closes for CBB 2023-24 → 2026-27.
- **Tests:** 67 preregistered mechanical tests (62 catalog trends; FLB split into dog/favorite sides) + NFL key-number check + live fade-the-public check. One side per game (game-level clustering by construction), graded at the close at real prices; both directions reported (ROI of the opposite side in trend_results.csv); BH and BY across all modern tests and across all era-change tests.
- Eras: OLD ≤2014 · MODERN 2018–2024 · HOLDOUT 2025-26 (MLB 2025) · LIVE 2026-27 YTD (descriptive).

## Scoreboard (67 tests)
| Verdict | Count |
|---|---|
| PERSISTED (modern q_BH<0.10 in claimed direction) | **2** (NFL09 wind unders; MLB07 overall unders — but MLB07 loses to the vig) |
| DECAYED (old p<0.05 in claimed direction → modern not significant) | **5** (NFL02, NFL10, NBA13a, NBA13b, CBB03) |
| REVERSED (modern significantly opposite) | **0** |
| NULL — no reliable effect in either era | **60** (of which 3 actually ran *opposite* to the claim in the old era and drifted to ~0 now: CBB01, CFB02, MLB05) |

## Highlights
| ID | Trend | OLD era | MODERN 2018–24 | modern p / q_BH / q_BY | Verdict | HOLDOUT 2025-26 |
|---|---|---|---|---|---|---|
| NFL09 | Unders, outdoor wind ≥10 mph | 633-561-20 (53.0%), ROI +2.5% | 253-173-5 (59.4%), ROI **+15.0%** | 8e-5 / 0.005 / 0.026 | **PERSISTED (got stronger)** | 29-24 (54.7%), ROI +4.2% ✔ |
| NFL10 | Unders, wind ≥15 mph | 257-192-7 (57.2%), +10.5% | 80-58-2 (58.0%), +11.9% | 0.059 / 0.56 | DECAYED (small n; same size, not significant) | 11-10, −0.8% |
| NFL02 | Home dogs +7 or more | 153-115-7 (57.1%), +9.1% | 88-72-4 (55.0%), +4.5% | 0.21 / 0.76 | DECAYED | 18-9, +27.5% |
| NBA13a | ML dogs +300 or longer (FLB: longshots overpriced) | 14.7% wins, ROI **−13.8%** | 17.4%, ROI −2.3% | 0.72 / 0.97 | DECAYED — the longshot tax shrank | 15.4%, −18.6% |
| NBA13b | ML favorites −300 or shorter | 82.8%, −1.8% (beat fair odds, p=0.02) | 79.8%, −4.8% | 0.40 / 0.87 | DECAYED | 82.7%, −2.7% |
| CBB03 | March neutral-site unders | 53.0%, +1.2% | 52.6%, +0.4% | 0.033 / 0.56 | DECAYED | 54.8%, +4.7% |
| MLB07 | All MLB unders | 50.9%, −2.6% | 51.4%, −1.9% | 0.001 / 0.039 / 0.19 | PERSISTED statistically, **never beats the vig** | 51.8%, −0.9% |
| NFL13 | West Coast team at 1 PM ET (folklore: fade them) | they covered 52.7% | they covered only **39.8%** (35-53) | 0.051 / 0.56 | NULL after correction (closest thing to a flip toward the folklore) | n=16 |
| NBA08 | Fade 8+ game win streaks (VSiN: 91-119-1) | fade 48.7% | fade 56.6% (99-76) | 0.080 / 0.58 | NULL after correction | 28-26 |
| CBB01 | CBB home dogs | covered only 48.7% (p=0.048, opposite of claim) | 50.6% | 0.27 / 0.82 | NULL (old era opposite, now ~0) | 51.1% |
| CFB02 | CFB dogs of 21+ | 46.6% (p=0.03, opposite) | 49.7% | 0.82 / 0.98 | NULL (old era opposite, now ~0) | 49.0% |

Full 67-row table with era-change tests and CLV: results/table.md.

### Most interesting "flips"
- **Nothing reached a statistically significant reversal** after correction. The near-flips: West Coast teams at 1 PM ET went from slightly *beating* the number (52.7%) to covering only 39.8% in 2018–24 (raw p=0.051; q=0.56). Fading 8-game NBA win streaks went from losing (48.7%) to winning (56.6%, p=0.08). Both are worth watching but are not proven.
- **Popular "systems" that were never real in the data:** home dogs in all sports, NBA/NHL back-to-back fades, rest edges, revenge, letdown, bounce-back after blowouts, zig-zag (NBA and NHL), Thursday/Monday-night angles, ATS-streak fades and "home-field advantage" — all NULL in both eras at real closing prices. The published records (e.g. "157-127-8 off blowout losses", "zig-zag 40-26") don't survive mechanical re-tests at the close.
- **NFL key numbers didn't change:** 3 = 15.3% → 14.6% → 16.1% (old/modern/holdout), 7 = 9.3% → 8.4% → 9.1%; χ² p = 0.50 and 0.28. The 2015 extra-point move didn't measurably shift the mass on 3/7.
- **Fade the public (live 2026-27 only, Action Network final splits, side with ≥65% of tickets, moneyline):** NBA fades went 57-158 (26.5%), ROI −20.6%, 4.8 points worse than fair odds (p=0.10); NHL fades 78-122 (39.0%), ROI −9.2% (p=0.57). This season the public has been *right*, but it's only 7 weeks of data and there's no older split history to test decay.

## Candidate for Kalshi PAPER tracking only (passed correction + holdout)
- **NFL09 — unders in outdoor games with wind ≥10 mph.** Modern 59.4% (ROI +15.0%, q_BY 0.026), holdout 2025-26 54.7% (+4.2%); CLV is positive in both eras (+0.4/+0.8 total points: the market *does* move the total down toward the under between open and close, just not enough). Modern windy games close only ~1.1 points below calm games but score ~3.4 fewer.
  - **Big caveat:** nflverse/PFR wind is the wind *measured at kickoff*, not the forecast you'd bet on hours earlier. Part of the edge may be hindsight. The 5–10 mph band was negative (46.0%) and 20+ mph was 44% (n=27), so the dose-response isn't clean.
  - **Next step (preregistered in the lane):** forward paper test using forecast wind captured ≥3 h before kickoff (Firecrawl/NWS), Kalshi NFL totals at real asks + fee, ≥40 games before any money. Paper only.
- Nothing else qualifies. MLB unders are "real" (51.4%, q=0.039) but lose to the vig every era, so it's useless as a bet.

## Why trends decay (what the data show)
1. **The market learns, and it prices the obvious first.** The favorite-longshot tax on NBA +300 dogs fell from −13.8% to −2.3% ROI; big NFL home dogs fell from +9.1% to +4.5%; March neutral-site CBB unders fell from 53.0% to 52.6%. Once an angle is published (Sports Insights, Bet Labs, VSiN), books and sharp money push the closing line until it's gone.
2. **CLV tells you who already priced it.** For most decayed angles, the closing line moves *against* the trend side (e.g. big home dogs −1.33 pts from open to close in the modern era vs −0.45 before). The trend's value moved to whoever bets at the open, then disappeared at the close.
3. **Most published records are selection artifacts.** 60 of the 67 mechanical tests show nothing in either era once you grade at the close with one side per game. Small samples, cherry-picked start dates ("since 2003"), and no multiple-test correction make a trend look real.
4. **What persisted is physical, not psychological.** Wind is a measurable force the market underweights (and only partly knowable pregame). Behavioral angles (revenge, letdown, streaks, public fade) are the first to be arbitraged away.

## Gaps (documented, not invented)
- No historical public ticket % → NFL23/24, CFB06 (contrarian, reverse line movement) can't be era-tested; only the 2026-27 live check above. NFL25 (follow 2+ pt line moves) used SBR opens 2007–2021 only: NULL.
- MLB06 (Wrigley wind) needs historical MLB wind: none on the box.
- SBR NBA 2022-23 and NHL 2022-23 are partial (664/342 games); CBB 2022-23 has no lines (data/cbb starts closes in 2023-24). The NBA 2019-20 bubble is excluded from playoff detection. MLB starts in 2010 (OLD = 2010–2014).
- Wind is measured at kickoff, not forecast (see the NFL09 caveat). ESPN stores some totals only in its "american" field; fixed by re-fetching 8,085 MLB rows and treating 0-valued ESPN opens as missing. CLV moves larger than 7 points were dropped as parse errors.
- ESPN closes are one provider (ESPN BET → DraftKings), not the sharpest close (no Pinnacle).

## Credits
- This lane used 114 Firecrawl credits. Live account balance was 72,013 at 9:10 PM PT (floor 15,000; daily budget 3,800; spent today across all collectors ≈1,306).
