# Men's college basketball inventory — 2026-11-30

Read-only census. No bets, no money moves, no live-database writes. Kalshi was queried with `/tmp/kq.py`. All live prices below were pulled at **8:54 PM PT (America/Los_Angeles) on Monday, Nov 30, 2026** (2026-12-01T04:54:05Z). ESPN DraftKings quotes were pulled at **8:57 PM PT** the same evening. This is not a start-from-zero project: a CBB game-line model and a Kalshi-price replay already exist, and both failed their promotion gates.

Supporting files in this folder: `kalshi_open_summary_2026-11-30.json`, `kalshi_open_markets_2026-11-30.json`, `espn_scoreboard_2026-11-30.json`, `price_compare_2026-11-30.json`.

## 1. What Kalshi lists right now

132 men's CBB-related series are on the exchange (KXNCAAMB*, March Madness, and a few older KXNCAAB* tournament tickers). **79 of those series have at least one open market.** There are **15,529 open markets across 651 events**. That headline count is dominated by thinly quoted futures (AP poll, awards, KenPom, conference champs). Game-line liquidity has to be read separately.

### Game markets (open now)

| Series | What it is | Open markets | Events | Two-sided (bid>0 and ask<1) | Median yes bid–ask | Volume sum (`volume_fp`) | Markets with volume>0 |
|---|---|---:|---:|---:|---:|---:|---:|
| KXNCAAMBGAME | Game winner | 324 | 162 | 298 | 0.03 | 1,290,553.79 | 211 |
| KXNCAAMBSPREAD | Spread / alt spreads | 795 | 56 | 672 | 0.04 | 78,598.97 | 228 |
| KXNCAAMBTOTAL | Total / alt totals | 905 | 56 | 903 | 0.06 | 50,429.87 | 113 |
| KXNCAAMBTEAMTOTAL | Team totals | 90 | 3 | 84 | 0.20 | 9.28 | 1 |
| KXNCAAMB1H | 1st-half winner | 165 | 55 | 137 | 0.06 | 726.19 | 15 |
| KXNCAAMB1HSPREAD | 1st-half spread | 221 | 17 | 95 | 0.41 | 38.41 | 13 |
| KXNCAAMB1HTOTAL | 1st-half total | 221 | 17 | 181 | 0.58 | 3.00 | 3 |
| KXNCAAMB1HTEAMTOTAL | 1st-half team total | 0 | 0 | 0 | — | — | — |
| KXNCAAMB2H and 2H spread/total/team total | 2nd half | 0 | 0 | 0 | — | — | — |
| KXNCAAMBOT | Overtime yes/no | 25 | 25 | 24 | 0.03 | 78.18 | 1 |
| KXNCAAMBWINMARGIN | Winning margin | 0 | 0 | 0 | — | — | — |
| KXNCAAMBFIRST3PT / FIRST10 / FIRST25 / FIRST50 | First-to / first three | 0 | 0 | 0 | — | — | — |
| KXNCAAMBRACE | Race to points | 6 | 3 | 6 | 0.15 | 0 | 0 |

Occurrence times on the open moneyline markets run from 2026-12-01T19:00:00Z through later December games (and some futures go into 2027). Spreads and totals are listed for **56 games**, not the full 162 moneyline events. Team totals are listed for **3 games**.

On the **Tuesday Dec 1 PT slate** only (2026-12-01T08:00Z to 2026-12-02T08:00Z):

- 56 moneyline events, 112 markets, 96 two-sided; two-sided median yes spread **0.01**; **all 112 have volume**, median `volume_fp` **862.1**.
- 56 spread events, 795 markets (mostly alts); two-sided median yes spread **0.04**; volume is concentrated: median market volume **0**, 228 of 795 have any volume.
- 56 total events, 905 markets; two-sided median yes spread **0.06**; median market volume **0**, 113 of 905 have any volume.
- 1st-half spreads/totals are wide (median two-sided yes spread 0.46 and 0.54) and almost untraded.
- Team totals: median two-sided yes spread 0.20, total volume 9.28 across 90 markets.

### Player props

**No regular-season men's CBB player-points, rebounds, assists, threes, or PRA series is listed**, and no open markets of that type were found. NBA, by contrast, has open player-prop series (for example KXNBAPTS 77 markets / 2 events, KXNBAREB 76 / 2, KXNBAAST 61 / 2, plus protected and PRA markets). CBB "stat leader" and March Madness points series are season-long or tournament futures, not game player props.

### MVE / combo legs

- `KXNCAAMB2ML` (2-moneyline combo), `KXNCAAMBSGP` (same-game parlay), and `KXMVECBCHAMPIONSHIP` all have **0 open markets** right now.
- CBB game-line tickers have been used as legs in prior real combo tickets (for example `data/real_bets/kalshi_nov28_GLonly60_63leg_legs.json` contains 13 `KXNCAAMBSPREAD` tickers). So Kalshi will accept at least some CBB game-line legs in an MVE combo even when the pre-pack series are empty. This inventory did not place a test RFQ, so current acceptance, payout, and fill quality are not re-measured here.

### Futures (open, but mostly wide)

Largest open counts include KXNCAAMBTOPAPRANK (5,894 markets / 48 events / 1 two-sided), KXNCAAMBAPRANK (1,780 / 47 / 115), KXNCAAMBAWARD (997 / 13 / 23), KXMARMADROUND (811 / 7 / 436, volume sum 543,508.12), KXNCAAMBKENPOMTOP (643 / 9 / 14), and KXNCAAMBWINS (172 / 32 / 118, volume sum 49,462.19). Conference-tournament and regular-season champion markets are listed months early, usually with single-digit to low-dozen contracts and mixed two-sided depth. These were not compared to a sportsbook.

## 2. What we already store

This is **not** a green field. Prior work lives mainly in `data/cbb/`, `research/cbb/`, and `research/college_pregame_2026-11-28/`.

### Results, boxes, and a score model

- `data/cbb/games.parquet`: 31,197 games, seasons 2023–2027 (season-ending year). Completed finals: 6,222 / 6,243 / 6,292 / 6,300 in 2022–23 through 2025–26. **2026–27 in this file has only 212 finals, all on or before 2026-11-03**, plus 5,858 scheduled/pre games. `coverage.json` matches that stale current-season final count.
- Possession boxes, first-half scores, rosters, and player boxes are present through 2025–26, with a partial 2026–27 player box (5,854 rows / 184 games).
- `cbb_efficiency_v1` (`research/cbb/`, `data/cbb/oos_predictions.parquet`): opponent-adjusted offense/defense/tempo model for moneyline, spread, total, and first half. Holdout is 12,592 finals in 2024–25 and 2025–26. The Nov 4 report's decision was **paper only**: the model lost to vig-removed closing-market Brier/log loss on moneylines, spreads, and totals. Example: moneyline 11,171 paired games, our Brier 0.1873 vs close 0.1777, 95% CI on the difference [0.0080, 0.0113]. A fixed ≥3 percentage-point edge rule lost money on all three types (moneyline ROI −3.6%, spread −4.9%, total −5.7%). High-probability buckets were overconfident (moneyline 85–90% predicted 87.5%, hit 83.5%).
- A v2 replay in `research/college_pregame_2026-11-28/` added recent-form and rest features and compared **actual Kalshi pregame mids**. Decision again: **do not promote**. CBB winner/spread/total model Brier was worse than Kalshi mid on the 2026 retrospective (winner: 0.18170 vs 0.16125, 1,034 games / 2,016 contracts; spread 0.16634 vs 0.14458; total 0.17603 vs 0.16846). A blend fit on earlier Kalshi observations also failed the gate for spreads and totals.
- `research/college_pregame_2026-11-28/cbb_2026_27_replay_forecasts.parquet`: 1,504 games, 2026-11-01 through 2026-11-27. That is more current-season forecasts than `data/cbb/games.parquet` has finals for. The two stores are not in sync.
- `data/cbb/current_predictions.parquet` (304 rows) only covers games through 2026-11-05 and is not a live upcoming-slate file. `features.parquet` also stops at 2026-11-05.
- `models/gamelines_certified.py` already routes `KXNCAAMBGAME` / `SPREAD` / `TOTAL` / `KXNCAAMB1H`, but CBB history is treated as stale (no refresh path; abstain rather than use stale snapshots).

### Odds history we have

- `data/cbb/closing_lines.parquet` / `closing_all_books.parquet`: retrospectively fetched ESPN Core **explicit closes** for 17,096 games (5,445 / 5,763 / 5,748 / 140 in 2023–24 through early 2026–27). Books present: ESPN BET, DraftKings, Unibet, several Caesars skins, MGM, SugarHouse, BetfairSportsbook, PointsBet, and others. **No Pinnacle, Circa, or Bookmaker rows.** These are provider-labeled closes retrieved later, not contemporaneous bid/ask.
- `research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet`: 323,341 candle rows (CFB + CBB). CBB only: **170,280 rows, 6,190 games, 49,732 last-horizon markets** on KXNCAAMBGAME / SPREAD / TOTAL, scheduled starts 2025-11-03 through 2026-11-28. Last-horizon yes bid–ask: median 0.02, mean 0.038. Last-horizon volume is skewed (median 0, 75th percentile 350.25, max about 4.08 million). Historical alt coverage is incomplete: many older spread/total rungs were not candle-fetched (see that folder's INVENTORY.md).
- `data/cbb/kalshi/`: 454 receipt snapshots, only on **2026-11-04 and 2026-11-28**, covering 174 event-file keys in GAME / SPREAD / TOTAL / 1H. Not a continuous recorder.
- The Nov 28 inventory probed `game_lines.db`, `master.db` quotes, and `snapshots.db` with bounded ESPN-ID checks and reported **no CFB/CBB event rows** in `game_lines.db` and no hits under the tested IDs. This inventory did not reopen those live databases.

### What is missing

- A current-season results refresh after 2026-11-03 in `data/cbb/games.parquet` (replay files go to Nov 27; live games have continued since).
- Continuous pregame Kalshi and sportsbook capture for CBB (no CBB path in the live game-line recorder, per the Nov 28 probe).
- Any Pinnacle-style sharp close or live sharp feed.
- Injury, availability, transfer-value, or travel features (the v1/v2 reports already flag this).
- First-half historical sportsbook prices (v1 could not benchmark 1H against a close).
- Regular-season CBB player-prop markets on Kalshi, so there is nothing to train or bet of that type there.
- A sealed, prospective R383-style custody ledger for college forecasts (the Nov 28 report was explicit that the 2026 replay is not a sealed holdout).

## 3. Kalshi vs a sportsbook on tomorrow's slate

**Reference used:** ESPN scoreboard DraftKings quotes, not Pinnacle. ESPN's core odds endpoint returned only DraftKings on a five-game check. There is no Pinnacle series in our stored closes. Fair DK probabilities below are both-sides vig-removed. Kalshi mid is `(yes_bid + yes_ask) / 2`. The comparison is the **Tuesday, Dec 1, 2026 PT** slate.

ESPN listed 66 D1 CBB games that day, 52 with DraftKings numbers, and 8 NBA games, all with DraftKings numbers. Name matching found 54 CBB games on Kalshi (50 of them with DK) and 7 of 8 NBA games. Two CBB games that exist on both books were missed by the matcher (`University at Albany` vs `UAlbany`, and `Southeastern Louisiana` vs `SE Louisiana`); they are **not** in the gap stats. Several unmatched CBB games are non-D1/low-major opponents without DK and often without a Kalshi moneyline (Creighton vs Oral Roberts had no KXNCAAMBGAME market in this pull). Kalshi `occurrence_datetime` was systematically 2–3 hours after the ESPN start time; games were matched on names and the same PT date, not on equal timestamps.

Same-strike price gaps (Kalshi mid vs DK fair) on this one slate:

| Market | CBB n | CBB median \|mid − DK fair\| | CBB median yes spread | CBB median volume | NBA n | NBA median \|mid − DK fair\| | NBA median yes spread | NBA median volume |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Moneyline (home YES) | 43 (50 quoted; 45 two-sided) | 0.0080 | 0.01 | 340.38 | 7 | 0.0080 | 0.01 | 15,622.38 |
| Spread, exact same strike as DK | 32 (33 quoted, all two-sided) | 0.0092 | 0.01 | 451.17 | 7 | 0.0102 | 0.01 | 2,318.92 |
| Total, exact same strike as DK | 32, all two-sided | 0.0092 | 0.02 | 119.04 | 3 | 0.0100 | 0.02 | 162.90 |

Kalshi's implied main spread (the two-sided rung with mid closest to 0.50) matched the DK home line exactly in 32 of 49 CBB games, was off by 1 point in 12, by 2 in 4, and by 4 in 1 (Michigan −44.5 at DK vs a 0.55 mid on −40.5 at Kalshi; that 4-point figure is sensitive to how a 50/50 line is defined on a blowout). NBA: 6 of 7 exact, 1 off by 1 point.

**On this sample, Kalshi–DraftKings probability gaps are not visibly larger in CBB than in NBA.** Both sports sit around 0.8–1.0 percentage points at the median on the main moneyline, spread, and total. The NBA sample is only 7 games (3 for totals), so this is a one-slate observation, not a proof that CBB is equally efficient. What *is* clearly different is traded volume on moneylines (CBB median 340 vs NBA 15,622, about 46×) and displayed size on spreads/totals (CBB spread bid-size median 310 vs NBA 1,435 on the matched mains). Main CBB moneylines can still be 1-cent wide with four-digit displayed size; alt rungs, team totals, and first-half spreads/totals are the thin markets.

Today's (Nov 30 PT) CBB and NBA slates were already finished or in progress in this pull, and ESPN had no live DK quotes left to compare.

## 4. Strongest argument against leaning in

Blaine's premise is that Kalshi CBB prices may have bigger discrepancies than NBA. The strongest case against treating that as a reason to bet more CBB, on the evidence we already have:

1. **Two independent tests already lost to the market.** The efficiency model lost to sportsbook closes on 11k+ holdout games. The later v2 model, and a Kalshi-fitted blend, lost to actual Kalshi pregame mids on the 2026 season. Having more discrepancy vs a soft book would not, by itself, overturn those results.
2. **Tonight's live check did not find larger Kalshi–DK gaps in CBB than in NBA** on main lines. If there is extra edge, it is not obvious in mid-vs-fair on tomorrow's featured lines.
3. **Liquidity and coverage are worse where a discrepancy story is most tempting.** Spreads and totals exist for 56 games, not every moneyline. Team totals exist for 3. First-half alts are 40–60 cents wide and almost untraded. Player props do not exist. Many mid-major or non-D1 games have no Kalshi market or no DK quote.
4. **College basketball is a noisy, information-poor setting for our stack.** Transfers, true freshmen, early-season small samples, and thin injury reporting are already called out as missing model inputs. `data/cbb` current-season results have not been updated past Nov 3, and there is no continuous CBB quote recorder, so a new model would be fitting and scoring on a stale operational pipeline.
5. **Wide markets and stale or uncertified probabilities are exactly how previous parlays got hurt.** CBB legs have already appeared in large Kalshi combos. An uncalibrated 80–95% college leg is not a "safe" add-on.

None of that proves there is *no* CBB edge. It does mean the default should stay paper until a pre-registered test wins, not a shift of bankroll into college lines because they "look softer."

## 5. OOS-testable ideas (ranked)

1. **Pre-register a Kalshi-vs-DraftKings (or sharper book, if we get one) discrepancy test, and do not bet it until a holdout settles.** Hypothesis: when Kalshi mid and a sportsbook fair probability disagree by more than a fixed threshold on a same-strike CBB moneyline, spread, or total, one side is mispriced. Tonight's median disagreement was only ~1 percentage point and looked similar in NBA, so the bar has to be set in advance (for example ≥3pp, main line only, two-sided, minimum displayed size and minutes-to-tip). Data needed: timestamped Kalshi bid/ask plus the same-time sportsbook quote, then the game result. We do **not** yet have a continuous paired capture; the live files in this folder are one snapshot. A sharp book (Pinnacle or equivalent) would be better than DraftKings; we do not have it.
2. **Rebuild and freeze a current-season CBB game-line forecast, then score it only on post-freeze Kalshi asks.** The v1/v2 models are the baseline to beat, not a green light. First job is to update `data/cbb` finals and boxes past Nov 3, write forecasts to custody *before* looking at later prices, and use only markets that were two-sided and open before tip. Data needed: refreshed ESPN/SportsDataverse results, a pregame Kalshi candle or snapshot through tip, and the already-written v1/v2 code. Do not use `current_predictions.parquet` as if it were live.
3. **Split power-conference vs mid-major / large-spread games, pre-registered.** The only 2–4 point Kalshi–DK line gaps on this slate were blowouts or mid-tier games (Michigan, Marquette, Providence, Seattle, Western Kentucky). That may be a line-definition artifact, or it may be where Kalshi is slower. Test line error and mid-vs-fair by favorite margin and conference, on future slates, not on tonight's five examples. Data needed: the same paired quotes as (1), plus a fixed conference or closing-spread bucket rule.
4. **Do not spend model time on CBB player props until Kalshi lists them.** There is no market. If the question is "where might discrepancy be largest," the listed-but-wide markets are first-half spreads/totals and team totals. Those need a new historical quote capture (we have almost no 1H sportsbook closes and almost no live volume). An OOS test there is only useful after a few weeks of pregame snapshots; it is not testable from the files we have today.
5. **Season-long futures (AP poll, KenPom, win totals, March Madness round odds) are a separate research track.** Some March Madness round markets already have substantial volume. They need a different model (ratings + tournament simulation), a different holdout (weeks or months), and an explicit liquidity filter. They should not be mixed into same-day parlays with uncertified probabilities.

## Confidence and limits

- Kalshi open-market counts, bid–ask, volume, and open interest: **high confidence** (direct API pull at the timestamp above).
- "No CBB player props listed": **high confidence** for this pull of the series catalog and open markets.
- Stored data counts: **high confidence** for the files named; `data/cbb` current-season finals are stale relative to the Nov 28 replay folder.
- Kalshi vs DraftKings gap comparison: **moderate confidence** on this one Dec 1 PT slate (50 CBB games with DK, 7 NBA). Not a season-long result. DraftKings is not a sharp book. Two CBB overlaps were omitted by the name matcher. Line-gap "50/50" definition can overstate disagreement on extreme favorites.
- Whether a future CBB model can beat Kalshi: **unknown**. Existing tests say the current models do not.
