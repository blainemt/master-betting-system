# Round 055 report (paper only)
Prereg ea6ee08a3, committed after read-only data checks and before any round 055 scoring or build. Thirteenth round under EXPONENTIAL_LOOP.md. NHL in-sample branches stay parked. No messages, no live quote, preview or order, no process or capture started or restarted. Nothing on Dec 15 or later was scored, and no frozen rule was scored. Blaine's Dec 15 tickets are listed only as recorded outcomes.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- L28 NBA points 21+ NO alone: single-game stacks never reach 10x (the best single game, using every eligible leg, pays at most 3.05x before markup). Slate-wide stacks are below 1 in every band: after markup (FIT) 10x 0.44 [0.31, 0.58], 20x 0.29 [0.18, 0.40], 50x 0.16 [0.07, 0.26], and 100x–1000x have 0 hits. Even with no markup, 10x is 0.79 [0.55, 1.09] and every higher band is lower. REFUTED on exposed history, even though the legs themselves are about fair.
- L30 cash-out: no combo bid history and no combinable leg bid path for exposed slates before Dec 15 in non-protected files. UNTESTABLE; branch stopped.
- Real fills: before Dec 15, 376 graded combos; 12 won or were sold for a profit, 364 lost. Settled winners are short-payout tickets (median 3.7x) with high leg asks (median .91) and markup near 1.0. Sold-for-profit winners are YES moneyline/spread tickets with one leg per game at 135x–1429x, sold early, with no leg asks recorded. Across all fills, realized P&L is −$754. The differences are descriptive and based on 12 winners.
- Three child tests proposed, none run.

## T1 — L28 NBA points 21+ NO legs alone
Pool: round_017/rows_exposed.csv, KXNBAPTS, NO ask .80–.97, line 21+, Oct 20 – Dec 14: 2,178 legs, 381 games, 53 dates. One leg per player. 200 draws per unit, six seeds (55, 5501–5505). Markup FIT ln M = 0.2165 + 0.00515·legs (non-NHL fills), ADV = FIT + 1 se, NONE = no markup. Date-clustered bootstrap CI.

Single game (G1): 0 builds in every band under every markup. Taking every eligible leg in a game, the pre-markup payout has median 1.95x and maximum 3.05x (381 games; 0 games reach 8x). Single-game points 21+ stacks cannot reach Blaine's 10x–1000x bands.

Slate-wide (GS), seed 55:
| markup | band | build | dates | median legs | R before markup | R_adj [CI] | hits | top date | without top 2 (pass 158) | LOSO min | halves ≤Nov 17 / after | seeds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FIT | 10x | 95% | 41 | 21 | 0.61 | 0.44 [0.31, 0.58] | 420 | Nov 14 10% | 0.37 | 0.40 | 0.50 / 0.36 | 0.40–0.47 |
| FIT | 20x | 86% | 37 | 27 | 0.41 | 0.29 [0.18, 0.40] | 125 | Nov 11 11% | 0.24 | 0.26 | 0.33 / 0.24 | 0.25–0.31 |
| FIT | 50x | 72% | 31 | 35 | 0.24 | 0.16 [0.07, 0.26] | 23 | Nov 20 22% | 0.11 | 0.13 | 0.12 / 0.21 | 0.10–0.19 |
| FIT | 100x | 62% | 29 | 41 | 0.00 | 0.00 [0.00, 0.00] | 0 | — | — | — | 0 / 0 | 0.00–0.10 |
| FIT | 250x | 37% | 17 | 49 | 0.00 | 0.00 | 0 | — | — | — | 0 / 0 | 0.00–0.07 |
| FIT | 500x | 25% | 13 | 55 | 0.00 | 0.00 | 0 | — | — | — | 0 / 0 | 0.00–0.00 |
| FIT | 1000x | 15% | 7 | 62 | 0.00 | 0.00 | 0 | — | — | — | 0 / 0 | 0.00–0.00 |
| ADV | 10x | 95% | 41 | 22 | 0.56 | 0.35 [0.24, 0.47] | 337 | Nov 14 11% | 0.29 | 0.32 | 0.40 / 0.29 | 0.33–0.38 |
| ADV | 50x | 70% | 31 | 36 | 0.15 | 0.08 [0.03, 0.16] | 12 | Nov 20 25% | 0.05 | 0.07 | 0.06 / 0.11 | 0.08–0.11 |
| NONE | 10x | 99% | 43 | 18 | 0.79 | 0.79 [0.55, 1.09] | 788 | Nov 19 13% | 0.64 | 0.70 | 0.75 / 0.85 | 0.77–0.80 |
| NONE | 20x | 91% | 39 | 24 | 0.51 | 0.51 [0.34, 0.69] | 230 | Nov 20 10% | 0.43 | 0.47 | 0.59 / 0.40 | 0.48–0.56 |
| NONE | 50x | 73% | 33 | 31 | 0.31 | 0.31 [0.15, 0.50] | 46 | Oct 23 20% | 0.22 | 0.26 | 0.27 / 0.37 | 0.24–0.33 |
| NONE | 100x | 68% | 30 | 38 | 0.15 | 0.15 [0.03, 0.27] | 10 | Dec 10 30% | 0.08 | 0.11 | 0.11 / 0.20 | 0.13–0.15 |
| NONE | 250x–1000x | 21–49% | 13–22 | 45–57 | 0.00 | 0.00 | 0 | — | — | — | 0 / 0 | up to 0.15 |

Battery: every band's CI upper bound is below 1 under FIT and ADV, and under NONE from 20x up. Pass 158 does not rescue any cell (removing the top 2 dates lowers R_adj). No single date carries a cell (top share 10–30%). Both halves are below 1. Seeds agree within about 0.07. Build rates fall with the band.

Why fair legs still lose (descriptive, post hoc, 10x NONE tickets rebuilt with seed 55): the selected legs are about fair (bust 11.35% vs implied 11.11%), but tickets hit 9.07% against an ask-product expectation of 11.66%. Using each player's own realized bust rate across the season gives 9.19%, close to the 9.07% observed. So the gap comes from player-level variation that the ask does not capture and that compounds over about 18 legs, not from leg-average mispricing. Same-game blocks of 2+ legs hit almost as independence predicts (0.992 of expectation), so it is not mainly same-game clustering. This uses outcomes and is not a pregame signal.

Looks: this is the third grok-round look at NBA high-alt NO parlays (053 points + threes, 054 OXWOEE-shape MIX, 055 points 21+). NBA points NO legs were also studied at leg level in rounds 014–019, and round 019 already noted NBA points high rungs were close to the ask (−0.53 pp).

Who missed (FIT, seed 55, legs that killed the most losing tickets):
- 10x: Nov 17 Keyonte George 30+ NO .84 (200), Nov 17 Ayo Dosunmu 25+ NO .82 (200), Oct 27 Jayson Tatum 35+ NO .86 (190), Nov 17 Daniss Jenkins 25+ NO .92 (183).
- 50x: Nov 8 Austin Reaves 35+ NO .87 (197), Nov 8 Paul George 25+ NO .85 (195), Oct 25 Ty Jerome 30+ NO .82 (194), Oct 25 Luka Dončić 40+ NO .82 (193).
- 100x: Dec 1 Darius Garland 25+ NO .84 (200), Nov 7 Donovan Mitchell 30+ NO .80 (198), Dec 1 Scottie Barnes 35+ NO .90 (198).
No pregame signal separates these legs; they are ordinary .80–.92 NO legs.

Call: REFUTED (exposed).

## T2 — L30 cash-out paths
See T2_CASHOUT_INVENTORY.md. In-game capture files hold ESPN state without prices. Joined files use game-line batches derived from master.db. Tracker history has model hit percentages, not sell prices. The OT736F 1-minute candles are Dec 15 legs. exp115 candles are 30-minute windows. The web_scout candle caches are hourly, Dec 3–10, and hold no combo markets. Call: UNTESTABLE; L30 branch stopped.

## T3 — real combo fills, winners vs losers (descriptive)
Source: data/real_kalshi_combos.jsonl grouped by combo ticker, legs from the row with the most recorded leg asks (or its legs file). 381 combos have an outcome; 5 have legs on Dec 15 and are excluded from the comparison. Before Dec 15: 376 combos; 6 settled wins, 6 sold for a profit, 2 sold at a loss, 362 settled losses. Winner = settled yes or sold with pnl > 0.

| group | combos | median legs | median games | legs per game | prop share | NO share | median leg ask | share of legs ≥ .90 | median payout multiple | median markup | sum P&L |
|---|---|---|---|---|---|---|---|---|---|---|---|
| settled loss | 362 | 24 | 11 | 2.1 | 0.59 | 0.36 | .84 (267 with asks) | 0.19 | 208x | 1.54 | |
| settled win | 6 | 11.5 | 5 | 2.0 | 1.00 | 0.48 | .91 | 0.74 | 3.7x | 1.01 | |
| sold at a loss | 2 | 26 | 26 | 1.0 | 0.00 | 0.00 | not recorded | — | 531x | — | |
| sold for profit | 6 | 14 | 14 | 1.0 | 0.00 | 0.00 | not recorded | — | 344x | — | |
| all losses | 364 | 24 | 11 | 2.1 | 0.58 | 0.35 | .84 | 0.19 | 208x | 1.54 | −$881.57 |
| all winners | 12 | 14 | 10.5 | 1.5 | 0.00 | 0.00 | .91 (settled only) | 0.74 | 70x | 1.01 | +$127.31 |

Payout multiple buckets (losses / winners): ≤ 5x 14 / 6; 5–10x 10 / 0; 10–50x 55 / 0; 50–100x 46 / 0; 100–1000x 200 / 5; > 1000x 39 / 1. Leg count: no winner had more than 30 legs (142 losers did). NO share: 8 of 12 winners are all-YES, 2 are all-NO.

Winners before Dec 15:
- Settled: Oct 21 NBA 4 legs, 2 games, all YES, ask .69, 3.8x; Oct 29 NBA-led 17 legs, 7 games, all YES, ask .93, 3.7x; Nov 14 NHL 2 legs, both NO, 1.6x; Nov 22 NFL yardage T2 and T3, 22 legs each, 10–11 games, 95–100% NO, ask .94, 4.4–4.6x; Dec 1 NBA rebounds 6 legs, all YES, 1.9x (not Blaine-tagged).
- Sold for profit: Oct 3 NFL/NCAAF moneyline 16 legs, 213x, +$13.79; Nov 22 NFL spread/moneyline 10–12 legs, 135x–476x, about +$12 each; Nov 26 NCAAF moneyline/spread 19 legs, 909x, +$40.18; Nov 28 NCAAF 25 legs, 1429x, +$0.88.
- Blaine-tagged: 11 of the 12 winners and 247 of the 364 losers carry a Blaine tag or owner.

Dec 15, recorded only, not scored: OT736F (28 legs, 3 games, NHL points + NBA points, all NO, 22.7x, sold +$18.18); PKOKQD (22 NBA threes legs, 2 games, all NO, 14.9x, sold +$11.16); OXWOEE (38 legs, 1 NBA game, all NO, 22.0x, sold +$31.80); two all-NO losers (34 legs 34.5x, 24 legs 196x).

Pregame-knowable: leg count, games, legs per game, league, stat types, NO share, payout multiple, and leg asks where recorded. Not pregame: the sale decision and sale price. Leg asks are missing for all 8 sold tickets, so ask mix cannot be compared for them.

Reading: the settled winners were mostly short-payout tickets with safer legs and little markup, well below Blaine's 10x–1000x target. The sold-for-profit winners before Dec 15 were YES favorites/spreads, one leg per game, at large multiples, and their profit came from selling, which cannot be studied without price paths. With 12 winners, none of these differences is strong evidence. Nothing here shows a pregame edge in the 10x–1000x settlement outcome.

## T4 — proposed child tests (not run)
1. L31 (payout band, real fills): among real combo fills before Dec 15, compare settlement-only outcomes for tickets at ≤ 5x against 10x–1000x, with markup and leg asks as covariates. Pregame-buildable version: NBA/NFL high-ask NO or YES prop stacks targeting 3x–5x. Not refuted: earlier rounds scored 10x and up. Caveat: 6 settled winners.
2. L32 (NFL yardage NO): NFL receiving/rushing yards and receptions NO legs, the shape of the Nov 22 settled winners (one leg per player, ≤ 4 legs per game, asks about .94). Exposed pregame asks exist in research/model_continuous/nfl_alt_dispersion_2026-12-04/holdout_rungs.pkl (18,622 rungs, 72 games, Oct 29 – Nov 30, latest pre-tip snapshot). A quick leg check there: NO .80–.97 legs hit 0.2 pp below the ask for receiving yards and 0.05 pp below for receptions, 2.4 pp below for rushing yards. Test parlays at 3x–5x and 10x–50x with markup. Not refuted as parlays.
3. L28 (player-rate compounding): check whether a pregame player filter (for example, drop players whose earlier NO legs busted more than their asks) lifts slate-wide points 21+ 10x. Uses only prior games. Low priority: the family is refuted in every band, and this is exposed.

## Ledger changes
- L28 updated: points 21+ NO alone REFUTED as parlays; single game cannot reach 10x.
- L30 closed: cash-out UNTESTABLE, branch stopped.
- New L31 and L32 proposed (OPEN, not run).
- NHL parking note unchanged.

## Next tests (tagged)
1. L32 (NFL yardage NO): NFL yardage/receptions NO parlays in the Nov 22 winner shape, 3x–5x and 10x–50x, full battery and pass 158.
2. L31 (real-fill payout band): settled outcomes of real fills by payout band, then a 3x–5x high-ask stack if the band difference holds.
3. L29 (forward): read-only check after Dec 16 3 PM PT whether overconf_fwd wrote Dec 16 NBA prop rows, and whether the quote-time log resumed.
4. L28 (player-rate filter): optional, low priority.
