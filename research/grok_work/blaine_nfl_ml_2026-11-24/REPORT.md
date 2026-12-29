# Blaine's NFL moneyline history — Nov 24, 2026

Source: read-only Kalshi portfolio pull (fills, settlements, orders, positions) plus official game results and pregame Kalshi/DraftKings quotes. No orders were placed or canceled. Credentials were not printed.

Blaine remembered going 10/12 last week and later said he cashed out but would have gone 10/12. The official results on his 12-leg moneyline parlay are **9/12**, not 10/12. Cashing out is what made the week profitable: if he had held those tickets to settlement, all three would have lost.

There are **no NFL moneyline singles** in the account. Fills from Sep 18, 2026 through Nov 24 show only combo markets, plus two routine P5 reception-yard NO singles (ours, not his). All of his NFL ML activity is in `KXMVECROSSCATEGORY0` parlays he placed himself (none of those order IDs are in `data/real_kalshi_combos.jsonl` or our receipt files).

## Last week (games of Nov 22–23)

He placed three of his own parlays on Saturday night, Nov 21, then sold all three at 12:36–12:37 PM PT Sunday, about 2.5 hours after the 10:00 AM PT early games kicked off and before the 1:05 PM PT late window. At the time of the cash-out the tickets were still live.

### Pick quality (final scores, not the cash-out)

The 12 unique NFL moneyline sides, graded on the official result vs the Kalshi yes-ask nearest entry (Saturday 6:42 PM PT, three minutes before the first fill). Cincinnati's first stored pregame quote is Sunday 7:55 AM PT (still well before Monday kickoff); that one is flagged.

| Result | Pick | Game (PT) | Score | Home/away | Fav/dog | Kalshi ask | DK ML |
|---|---|---|---|---|---|---|---|
| W | KC | ARI @ KC, Sun 10:00 AM | 7–34 | home | fav | 92¢ | -1620 |
| L | BAL | BAL @ CAR, Sun 10:00 AM | 33–35 | away | dog | 43¢ | +128 |
| W | BUF | MIA @ BUF, Sun 10:00 AM | 9–26 | home | fav | 92¢ | -1540 |
| W | CHI | NO @ CHI, Sun 10:00 AM | 13–21 | home | fav | 85¢ | -630 |
| W | DET | TB @ DET, Sun 10:00 AM | 21–31 | home | fav | 69¢ | -203 |
| W | DAL | TEN @ DAL, Sun 10:00 AM | 30–51 | home | fav | 77¢ | -336 |
| W | PHI | PIT @ PHI, Sun 10:00 AM | 16–19 | home | dog | 36¢ | +162 |
| W | NYJ | NYJ @ LAC, Sun 1:05 PM | 27–24 | away | dog | 40¢ | +142 |
| L | JAC | JAC @ NYG, Sun 1:25 PM | 18–23 | away | fav | 71¢ | -255 |
| W | DEN | LV @ DEN, Sun 1:25 PM | 24–38 | home | fav | 83¢ | -640 |
| W | SF | MIN @ SF, Sun 5:20 PM | 10–35 | home | fav | 62¢ | -172 |
| L | CIN | CIN @ WAS, Mon 5:15 PM | 20–22 | away | fav | 73¢* | -296* |

\*CIN price is the first Sunday-morning pregame quote, not Saturday night.

**Unique ML record last week: 9/12.** Misses: Baltimore (away dog, 33–35), Jacksonville (away favorite, 18–23), Cincinnati (away favorite, 20–22).

Ticket-level, if held to the final (every ticket needed every leg):

- 12-leg ML parlay (Sat 7:08 PM PT): **9/12** — would have lost
- 10-leg ML parlay (Sat 6:45 PM PT; same slate minus KC and BUF): **7/10** — would have lost
- Mixed 12-leg (Sat 9:12 PM PT; 4 MLs + 8 alt spreads): **8/12** overall (ML 3/4, spreads 5/8) — would have lost

The 10/12 memory is close but one win high. Possible mix-up: Baltimore was a one-score game that may still have been live at cash-out, and Cincinnati had not played yet.

### Did 9/12 beat the prices?

Using the Kalshi yes-ask on each of the 12 unique sides as the market probability:

- Expected wins: **8.23**
- Actual wins: **9**
- Poisson-binomial P(X ≥ 9 | those 12 prices): **0.44**

That's in line with the prices, not a statistically unusual week. A counterfactual of $1 singles on the same 12 sides at those asks plus Kalshi's taker fee would have been about +7% ($0.62 on $8.38 staked). That is *not* the parlay P&L — see cash-out below. Independence is assumed only for the p-value; several games were same-slate and two were division games (BUF and DEN, both wins).

### Cash-out P&L (what actually hit the account)

He bought YES, then sold YES mid-Sunday at a higher price. Settlement later marked all three tickets `no` with $0 revenue, because after the sale his net position was flat and the parlays did not hit. Realized P&L is from the fills:

| Ticket | Contracts | Bought | Sold | Cost (incl. fees) | Proceeds (after fee) | P&L |
|---|---|---|---|---|---|---|
| 10-leg ML | 1,000 | 0.74¢ | 2.10¢ | $7.91 | $19.56 | **+$11.65** |
| 12-leg ML | 1,014.49 | 0.64¢ | 2.00¢ | $6.94 | $18.90 | **+$11.95** |
| Mixed 12-leg | 2,608.69 | 0.21¢ | 0.75¢ | $5.86 | $18.21 | **+$12.34** |
| **Total** |  |  |  | **$20.72** | **$56.66** | **+$35.94 (ROI +173%)** |

If he had held to settlement: **−$20.72** (all three tickets lost). Cashing out turned a total loss into a $35.94 profit. The pick-quality analysis above uses final results; this section is the money that actually settled.

### What the picks share

- **Almost all pregame, Saturday night.** First fill 6:45 PM PT Saturday, about 15 hours before the 10:00 AM PT Sunday kickoffs. Not live.
- **Home teams went 8/8.** Every home side he took won (KC, BUF, CHI, DET, DAL, PHI, DEN, SF). The three losses were all on the road (BAL, JAC, CIN). The only road win was the Jets.
- **A mix of heavy chalk and a few mid-priced dogs, not a pure favorite card.** Favorites 7/9, dogs 2/3. The dogs were mid-priced (PHI 36¢, NYJ 40¢, BAL 43¢), not long shots. PHI and NYJ both won close games; BAL lost 33–35.
- **Price bands (Kalshi ask):** 85%+ heavy favs 3/3 (KC, BUF, CHI); 70–84% favs 2/4 (DEN and DAL won; JAC and CIN lost); 50–69% short favs 2/2 (SF, DET); 35–49% dogs 2/3.
- **Division:** only BUF (AFC East) and DEN (AFC West); both won.
- **He stacked the same weekend into 10–13 leg parlays**, sometimes with a second ticket of alt spreads on similar sides, at a very small joint price (0.21–0.74¢). Then he sold mid-Sunday rather than waiting for Monday.

## Earlier manual NFL ML parlays (as far back as fills go)

Unique moneyline sides across his `CROSSCATEGORY0` tickets, including last week, graded on final results only (one count per game/side): **27/48**. By game date:

- Sep 27: 3/6 (SF, KC, BUF won; CAR, CIN, SEA lost)
- Oct 11: 0/3 (CHI, CLE, IND)
- Oct 18–19: 7/14
- Oct 22–26: 7/12
- Nov 15: 1/1 (CAR)
- Nov 22–23: 9/12

Older tickets also include alt-spread and a few TD parlays, reported separately and not mixed into the 27/48 ML record. Several mixed tickets add extra ML sides in weeks where he also bet spreads. All of those settled combo tickets lost if held; we did not reconstruct cash-outs in earlier weeks (only last week's three tickets have sell fills).

Fills only go back to Sep 18, 2026. Twelve executed June 23–26 orders (mostly `KXMVESPORTSMULTIGAMEEXTENDED`) no longer have fills, settlements, or live market objects, so those cannot be graded.

## Open (not graded)

Two of his own tickets from Monday night, Nov 23, ~11:04–11:06 PM PT, still open, settling around Dec 1:

- 13-leg NFL ML (LAR, CHI, BUF, DAL, DEN, MIN, NE, CIN, NYG, NYJ, …): 1,000 contracts at 0.46¢, cost $4.92 including fees, ~217x if it hits
- 13-leg NFL alt-spread: 5,000 contracts at 0.09¢, cost $4.81 including fees

Left untouched.

## Preregistered hypotheses and first historical check

Written down before looking at 2006–2025 results. Data: `game_lines.db` nflverse moneylines (posted American prices, timing tagged `source_final_unverified_close` — not a verified close, and not Kalshi). Ties dropped. Splits: discovery seasons ≤ 2016, validation 2017–2020, holdout 2021–2025. 2026 and last week were excluded (last week generated the ideas). Stake $1 at the posted American price. A first-check "hold" required ROI > 0 on all three splits with a minimum sample; that is not a promotion decision.

| Hypothesis | Rule (captures his approach) | Discovery | Validation | Holdout | Hold? |
|---|---|---|---|---|---|
| H1 Home ML | Bet every home moneyline | 1591/2796, ROI −3.3% | 582/1065, −6.6% | 776/1420, −4.2% | No |
| H2 Mid-priced dogs | Bet the side with no-vig p in [0.35, 0.50) | 570/1290, **+4.0%** (p=0.039 vs expected) | 221/488, **+6.5%** | 306/743, **−5.4%** | No — dies in 2021–25 |
| H3 Heavy favs ≥85% no-vig | Bet that side | 132/144, +1.6% | 46/54, −5.7% (n=54) | 66/70, +3.5% | No (fails val; small n) |
| H4 Road favs 70–84% | Bet the away side in that band | 153/217, −8.8% | 91/109, +8.3% | 96/126, −3.3% | No |
| H5 "Blaine basket" | Every home ML, plus away dogs 35–49% | 1528/2796, +1.6% | 558/1065, −2.3% | 703/1420, −4.6% | No |

Nothing held. The most interesting lead was mid-priced dogs (H2), which looked good in-sample and in 2017–2020, then went negative in 2021–2025 — exactly the kind of false win the holdout is there to catch. Home moneylines are a slight loser vs the posted price in every split (homes win a bit less often than they are priced). These remain research only; do not bet them.

Scripts and raw pulls: `research/grok_work/blaine_nfl_ml_2026-11-24/` (`analyze.py`, `first_check.py`, `analysis.json`, `first_check.json`, `REPORT.md`, `raw/`).
