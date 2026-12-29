# CLA-114 — Injury News Latency and Line Movement: How Fast Sharp Books and Kalshi React

**Worker:** Claude Architect, Worker 7 · **Run:** 2026-12-26, 20:51–21:25 PT · **Type:** research, specification and prototype. Nothing in production was changed, no bet or RFQ was sent, no database was opened.

**Evidence tags:** [M] measured in this run from files on disk · [R] taken from an earlier report, named · [P] proposed, not tested · [U] general knowledge, not verified against a file here.

**Scope:** the six core sports. Only the NBA has enough timestamped injury data on disk to measure; NHL, NFL, NCAAB, NCAAF and MLB get rules by structure and a measurement plan (§4.3). Soccer, tennis, UFC and other sports are excluded.

---

## 1. Findings and recommendation

**The Kalshi price is not the stale thing. Our own inputs are.**

1. **Kalshi reprices teammates within 10 to 20 minutes of the ESPN item stamp.** After a 20+ minute NBA player is ruled Out, teammates' prop mids are flat in the first 10 minutes (−0.1¢ ± 0.2, 2 events) and have moved the full +2.0¢ ± 0.4 toward "more usage" by minutes 10–20 (6 events). Nothing further follows (+1.3¢ to +1.9¢ for the rest of the pregame). Opponent legs do not move. [M §3.3]
2. **We see the news after the market has moved.** Our injury archive first shows an item a median 21 minutes after its stamp (p90 55). Measured against our capture time, +0.9¢ of the eventual ~1.5¢ was already in the price 30–60 minutes before we saw the item, and +1.3¢ in the last 15 minutes before. [M §3.1, §3.3]
3. **The pre-news price is not measurably worse calibrated.** On 1,192 teammate legs in 24 games, the Brier score of the last pre-news mid equals that of the last pregame mid (NO legs 0.1272 against 0.1281; YES legs 0.1354 against 0.1346), in each of three chronological folds. There is no stale Kalshi price to chase and no probability haircut to apply. [M §3.4]
4. **Our model snapshot is the stale input.** Inside the last hour before tip the model behind each quote is 26–28 minutes old. Two to six hours out it is a median 5.5 hours old. At the last pregame quote, 17% of legs exposed to a teammate's Out (310 of 1,807, in 21 of 35 events) still carried a model generated before the news. When the model was regenerated after the news, projected minutes changed by half a minute or more on none of 1,037 teammate legs. [M §3.5]
5. **A faster ESPN poll will not close the main gap.** With a snapshot under 20 minutes old at 30 minutes before tip, 11 of 51 players who then sat (22%) were still shown with a clean status. A clean-status player who played the previous game sits about 2% of the time at every horizon from six hours to 30 minutes before tip. 9 of 84 fresh Out stamps (11%) reached our archive only after tip. [M §3.7, §3.8]
6. **Waiting pays only through the questionable class.** A Day-To-Day tag means a 69% sit rate six hours out and 29% at 30 minutes; a player cleared from the list after missing a game still sits 29–33%. Walk-forward Brier of the status-class model improves from 0.075 at T−6h to 0.039 at T−30 (constant-rate baseline 0.144). [M §3.7]
7. **We place early relative to the news.** 45% of placed NBA legs went in 90 or more minutes before tip, and 27% of fresh Out stamps land inside the last 90 minutes. Legs placed 90+ minutes out hit 3.6 points below their ask (SE 2.3, 9 days); legs placed inside 90 minutes hit 0.7 above (SE 1.2). That gap is suggestive, not established. [M §3.6]
8. **Sharp books were not measured.** The Odds API archive is zstd parquet and neither Python nor DuckDB runs in this runner. The archive's own structure also caps what a replay can show: featured lines every 30–60 minutes, props at the close only. §7 gives the replay script and the table it must fill. The four DraftKings cases with a capture on both sides of a stamp are in §3.9; they settle nothing. [M]

**Recommendation.** Turn the pre-bet injury gate from one freshness number into seven timing rules (§4.2): a status-age cap that tightens toward tip, a 20-minute quiet period after any rotation-player status event, a model-freshness requirement, a block on YES legs for questionable and just-cleared players, a second source inside the last 90 minutes, an early-commitment cap in dollars, and a sharp-move tripwire. Run all seven in shadow first; §6 gives the pass marks.

---

## 2. Data and method

| Source | What it gave | Coverage |
|---|---|---|
| `data/_guardian_injury_archive/` | Copy of the raw ESPN snapshots. 46 files on disk in 12 date folders (4 empty); `index.csv` lists 155 items; 59 archive files show as deleted in the working tree | Used through its live originals below |
| `data/raw/nba_v2/injuries/` + `research/availability/snapshots/<date>/nba_inj_*PT.json` (via `CLA-091_scripts/inj_a/b/c.jsonl`) | ESPN NBA status rows with ESPN's own item stamp (minute precision) | 230 snapshots, Nov 25 – Dec 26; median gap 33 min, p90 13.7 h |
| `research/availability/snapshots/<date>/nba_official/*.txt` | Official NBA report editions | 270 editions, Dec 21–26 |
| `research/forward_tracker/log.jsonl` | Kalshi bid and ask per leg, with the model's generation time, injury label and projected minutes | 85,709 NBA prop quotes on 15,686 legs, 18 slates, Dec 3–26; median 5 quotes per leg |
| `research/forward_tracker/results.jsonl` (via `CLA-090_scripts/legs_fl.jsonl`) | Leg outcomes | Dec 3–25 |
| `research/loss_autopsy/legs_all.jsonl` | Placed tickets with placement time | 2,430 pre-tip NBA legs, 141 tickets, 14 days |
| `CLA-058_scripts/pg2.jsonl` | Tip time, minutes played, prior 10-game minutes, games missed before | 2026-27 through Dec 25 |
| `nba_sb_*PT.json` scoreboards | DraftKings spread and total | 75 captures, Dec 21–26 |
| `data/odds_api_historical/` | **Not readable here.** File names and one parquet footer only | 210 NBA featured snapshots in December |

**Definitions.** *Stamp* `d`: the `date` ESPN puts on an injury item. *Capture* `tseen`: the first archived snapshot showing the new state. *Fresh Out event*: a player averaging 20+ minutes over his last 10 games, who played the previous team game, goes from not listed or Day-To-Day to Out with a stamp newer than the previous snapshot (15 minutes of slack), within 30 hours of tip, and then sat. 84 such events on 17 slates. *Signed move*: mid change oriented so that positive means "more usage for the teammate" (YES mid up, NO mid down).

**Method limits.** All numbers come from single-line `jq` programs (saved in `CLA-114_scripts/README.md`). The fresh-Out filter uses the realised absence to pick events for measurement; that is an event-study choice, not a live signal. The availability model in §3.7 uses nothing later than its horizon. Standard errors are clustered by event, game or day as stated.

---

## 3. Measured results (NBA)

### 3.1 The source clock: official report, ESPN stamp, ESPN feed, our archive

| Step | Measurement | n |
|---|---|---|
| Official edition versus ESPN stamp, player goes to Out | ESPN stamp within ±15 min of the edition's nominal time in 58 of 72 (81%); ESPN earlier in 30 of 72. Questionable→Out: median ESPN stamp 6 min before the edition (15 of 25 earlier). First listing as Out: median 4 min after | 72 matched, Dec 21–26 |
| ESPN stamp → visible in the feed | Stamps lead visibility by minutes. If items appeared the moment they were stamped, 38.6 of 279 would have been caught within 5 minutes and 77.0 within 10; observed 5 and 27. Shortest observed lag 77 s | 279 fresh items with a prior snapshot ≤ 90 min earlier |
| ESPN stamp → our archive | Median 21 min, p75 31, p90 55. For fresh Out events of 20+ minute players: median 27, p90 68 | 279; 37 |

The official report and the ESPN stamp are effectively the same clock (one 15-minute edition apart at most in four cases out of five). The delay that matters is ours: a 30-minute polling grid plus ESPN's publication delay.

### 3.2 When the news lands

Fresh Out events, minutes between stamp and tip (n = 84, 17 slates; 48 came from a Day-To-Day tag, 36 from no listing):

| p10 | p25 | p50 | p75 | p90 |
|---|---|---|---|---|
| 58 | 82 | 353 | 1,464 | 1,553 |

| Stamp inside | T−30 | T−60 | T−90 | T−180 | T−360 |
|---|---|---|---|---|---|
| Events | 2 (2%) | 10 (12%) | 23 (27%) | 35 (42%) | 43 (51%) |

Our archive first showed 23 of the 84 (27%) inside T−60, 17 (20%) inside T−30 and 9 (11%) only after tip.

Official Questionable, Doubtful and Probable tags that resolved on the report (Dec 21–25, n = 19, edition times are 15-minute steps): median 60 minutes before tip; 12 of 19 inside T−90, 7 inside T−60, none inside T−30. All 13 upgraded to Available played; all 6 moved to Out sat.

### 3.3 Kalshi reaction around a fresh Out stamp

Baseline is each leg's last quote between 12 hours and 2 hours before the stamp. Means are over events; ± is the standard error across events.

**Teammates' legs, signed move in cents, relative to the ESPN stamp**

| Minutes from stamp | Quotes | Events | Mean | SE |
|---|---|---|---|---|
| −120 to −60 | 640 | 21 | +0.2 | 0.1 |
| −60 to −30 | 240 | 8 | +0.4 | 0.2 |
| −30 to −15 | 256 | 9 | +0.3 | 0.3 |
| −15 to 0 | 227 | 6 | −0.2 | 0.5 |
| 0 to 10 | 94 | 2 | −0.1 | 0.2 |
| 10 to 20 | 218 | 6 | **+2.0** | 0.4 |
| 30 to 45 | 232 | 7 | +1.9 | 0.7 |
| 45 to 60 | 165 | 3 | +1.6 | 0.8 |
| 60 to 120 | 453 | 13 | +1.3 | 0.4 |
| 120+ | 1,417 | 10 | +1.4 | 0.4 |

(No quotes fell in the 20–30 minute bin.)

**The same legs relative to our capture time**

| Minutes from our capture | Quotes | Events | Mean | SE |
|---|---|---|---|---|
| −120 to −60 | 1,573 | 22 | +0.3 | 0.2 |
| −60 to −30 | 546 | 18 | +0.9 | 0.3 |
| −15 to 0 | 145 | 5 | +1.3 | 0.5 |
| 0 to 10 | 105 | 5 | +0.1 | 0.4 |
| 20 to 30 | 284 | 8 | +1.9 | 0.7 |
| 60 to 120 | 282 | 11 | +1.4 | 0.4 |
| 120+ | 846 | 8 | +1.7 | 0.5 |

- **Opponent legs (control):** between −0.2¢ and 0.0¢ in every bin, SE 0.1–0.2 (8 to 21 events per bin).
- **Before the stamp** there is a small drift (+0.2¢ to +0.4¢, one to two standard errors): some of the market knows before ESPN writes the item.
- **Size.** The whole effect is 1.5¢ to 2¢ on legs priced around 82¢. It is a re-pricing, not a dislocation.
- **Own-player legs.** Of 194 legs quoted on a player before his Out stamp (18 events), 145 had no later pregame quote; the other 49 (5 events) were last quoted no more than 15 minutes after the stamp. The tracker therefore stops listing an Out player within 15 minutes. The few post-stamp quotes are a selected sample, so for the own-player price path use GH-021 [R]: YES price down 3.5 points inside the first 15 minutes (18 events), and a non-appearance settles at a fair value near the entry ask, which removes the gain from being early.

The 0–10 minute bin rests on two events. Read "10 to 20 minutes" as the best estimate with an upper bound of 20 minutes, not as a measured floor of 10.

### 3.4 Is the pre-news price worse calibrated? (chronological folds)

Legs on teammates of a fresh-Out player, one row per leg. `m0` = last mid before the stamp, `mL` = last pregame mid. No parameter is fitted, so each fold is an out-of-sample read.

| Fold | Side | Legs | Games | Hit | m0 | mL | Hit − m0 | Brier m0 | Brier mL |
|---|---|---|---|---|---|---|---|---|---|
| Dec 3–12 | NO | 256 | 8 | 84.4% | 0.828 | 0.810 | +1.6 | 0.1239 | 0.1280 |
| Dec 3–12 | YES | 153 | 8 | 79.1% | 0.813 | 0.829 | −2.2 | 0.1592 | 0.1599 |
| Dec 13–18 | NO | 414 | 13 | 84.1% | 0.834 | 0.832 | +0.7 | 0.1257 | 0.1251 |
| Dec 13–18 | YES | 224 | 13 | 83.9% | 0.814 | 0.818 | +2.5 | 0.1354 | 0.1338 |
| Dec 21–25 | NO | 93 | 3 | 82.8% | 0.835 | 0.820 | −0.7 | 0.1430 | 0.1419 |
| Dec 21–25 | YES | 52 | 3 | 94.2% | 0.817 | 0.831 | +12.5 | 0.0652 | 0.0632 |
| **All** | **NO** | **763** | **24** | **84.0%** | **0.832** | **0.823** | **+0.8 (SE 1.7)** | **0.1272** | **0.1281** |
| **All** | **YES** | **429** | **24** | **83.5%** | **0.814** | **0.824** | **+2.0 (SE 3.0)** | **0.1354** | **0.1346** |
| All, opponent control | NO | 776 | 23 | 86.9% | 0.841 | 0.845 | +2.8 (SE 1.0) | 0.1098 | 0.1094 |
| All, opponent control | YES | 392 | 23 | 82.7% | 0.817 | 0.816 | +0.9 (SE 1.9) | 0.1410 | 0.1417 |

The market moved the right way (NO down 0.9¢, YES up 1.0¢), and the Brier scores did not change by more than 0.004 in any cell. The sign of `hit − m0` flips between folds for YES legs (−2.2, +2.5, +12.5), so a fitted "stale-price correction" from earlier folds would have been wrong in the next one. **Conclusion: re-quote after news; do not shift probabilities.**

### 3.5 How stale is our model at quote time?

Age of the model snapshot (`logged_at − model_generated`) behind each NBA tracker quote:

| Time to tip | Quotes | p25 | Median | p75 | p90 | Older than 60 min | Older than 3 h |
|---|---|---|---|---|---|---|---|
| 0–30 min | 3,302 | 26 | 28 | 54 | 58 | 0% | 0% |
| 30–60 min | 6,780 | 22 | 26 | 28 | 29 | 0% | 0% |
| 1–2 h | 8,121 | 22 | 28 | 137 | 459 | 30.9% | 14.8% |
| 2–6 h | 22,468 | 58 | 331 | 1,008 | 1,188 | 74.7% | 62.5% |
| 6–12 h | 28,722 | 156 | 735 | 888 | 1,011 | 86.5% | 73.8% |
| 12 h+ | 16,316 | 116 | 254 | 612 | 828 | 89.4% | 68.8% |

After a fresh Out stamp (35 events with any 12+ minute player, 1,807 teammate and own-player legs with a later quote), share of first post-news quotes still carrying a pre-news model:

| First quote after the stamp | Legs | Events | Model predates the news |
|---|---|---|---|
| 0–15 min | 553 | 11 | 93% |
| 15–30 min | 114 | 3 | 56% |
| 30–60 min | 864 | 21 | 43% |
| 1–2 h | 176 | 22 | 57% |
| 2 h+ | 100 | 17 | 59% |

At the **last** pregame quote (median 49 minutes before tip), 310 of 1,807 legs (17%), in 21 of 35 events, still had a model generated before the stamp.

Regeneration does not fix the content. On 1,037 teammate legs whose model was regenerated after the news (23 events), projected minutes changed by 0.5 or more on **none**. The calibrated probability did move (+0.7¢ YES, −1.1¢ NO) by about the same amount as the mid (+1.1¢, −1.0¢). CLA-090 found NBA `cal_p` never more than 7 points from the Kalshi mid [R]; this is the same anchoring seen from another side. Our NBA probability follows the price after injury news; it does not re-project the rotation.

### 3.6 Our placed legs

2,430 pre-tip NBA legs, 141 tickets, 14 days (618 ledger rows with a date-only placement time are excluded).

| Placed | <30 min | 30–60 | 60–90 | 90–180 | 180–360 | 360+ |
|---|---|---|---|---|---|---|
| Legs | 528 (22%) | 508 (21%) | 301 (12%) | 488 (20%) | 587 (24%) | 18 (1%) |

Median lead 74 minutes (p10 13, p90 276). 1,093 legs (45%) were placed 90+ minutes before tip.

Hit rate against the ask (legs with a recorded ask, voids dropped, error clustered by day):

| Placed | Legs | Days | Hit | Mean ask | Hit − ask | SE |
|---|---|---|---|---|---|---|
| <30 min | 514 | 9 | 88.1% | 0.886 | −0.5 | 1.9 |
| 30–90 min | 789 | 9 | 86.6% | 0.851 | +1.5 | 2.5 |
| 90–180 min | 467 | 8 | 82.0% | 0.864 | −4.4 | 4.8 |
| 180+ min | 601 | 8 | 84.9% | 0.879 | −3.1 | 1.7 |
| **Inside 90 min** | **1,303** | **10** | **87.2%** | **0.865** | **+0.7** | **1.2** |
| **90+ min** | **1,068** | **9** | **83.6%** | **0.873** | **−3.6** | **2.3** |

The 4.3-point gap between early and late placement is about 1.6 standard errors on 9–10 days. It is consistent with stale inputs costing hit rate; it could equally be a difference in leg mix. The ledger also counts cash-outs as wins (known trap). Treat it as a reason to shadow-test rule T5, not as proof.

**Voids.** 9 of 2,430 legs (0.37%) voided because the player did not appear, across five player-games. In none was the Out visible on ESPN at placement:

| Player-game | Placed | ESPN Out stamp | What happened |
|---|---|---|---|
| Melton, George (Dec 16) | 56–58 min before tip | 19–22 min before tip | News after placement |
| Pritchard (Dec 16), 3 legs | 58, 48 and 5 min before tip | 10 min **after** tip | Cleared from the list earlier that day after missing two games; sat |
| Green (Dec 10), 2 legs | 180–185 min before tip | 19 min **after** tip | Never listed before tip |
| Tyson (Dec 12), 2 legs | 186 min before tip | none found | Never listed |

All nine settled void, not lost: protection did its job. The cost of own-player latency on Kalshi is a shrunken ticket. On Dabble it is a slip that is no longer 16 legs (§4.5).

**Teammate news after placement.** 35 NO legs were placed before a teammate's fresh Out stamp: 28 hit (80.0%) against a mean ask of 0.891, −9.1 points (SE 7.0, 3 days). Six of the seven misses are one game (MIN–PHX, Dec 12). Direction agrees with CLA-091's ceiling warning (−2.9 ± 2.7) [R]; the sample cannot carry more than a flag.

### 3.7 Availability by horizon: walk-forward test

Universe: player-games with 15+ prior-10 minutes. Class at each horizon = ESPN status in the newest snapshot at or before the horizon (snapshot at most 6 hours older), crossed with whether the player played the previous team game (`g0`) or missed it (`g1+`). Prediction for a test row = the class's sit rate on all earlier folds, `(sat + 0.5) / (n + 1)`. Baseline = the overall sit rate on earlier folds. Test folds: Dec 6–12, Dec 13–18, Dec 19–25; training is everything before each fold.

| Horizon | Test rows | Games | Sat | Brier, class model | Brier, baseline |
|---|---|---|---|---|---|
| T−360 | 468 | 24 | 17.3% | 0.0750 | 0.1440 |
| T−180 | 793 | 41 | 16.5% | 0.0574 | 0.1386 |
| T−90 | 1,434 | 73 | 17.7% | 0.0500 | 0.1464 |
| T−60 | 1,683 | 86 | 17.4% | 0.0451 | 0.1440 |
| T−30 | 1,702 | 87 | 17.5% | 0.0394 | 0.1447 |

On the 247 rows (13 games) covered at all five horizons the same model scores 0.0978, 0.0925, 0.0880, 0.0871, 0.0797 (baseline 0.1535): an 18% fall from six hours to thirty minutes on identical rows. Per fold the T−30 scores are 0.0455, 0.0350, 0.0361 against baselines 0.1297, 0.1441, 0.1739. The first fold at T−360 had no training rows and falls back to a constant.

**Calibration by class (predicted / realised sit rate, test rows)**

| Class | T−360 | T−180 | T−90 | T−60 | T−30 |
|---|---|---|---|---|---|
| Clean, played last game (`NL\|g0`) | 2.9 / **1.9** (n 361) | 3.6 / **2.7** (621) | 3.8 / **2.1** (1,102) | 3.2 / **2.1** (1,300) | 3.1 / **1.9** (1,314) |
| Clean, missed last game (`NL\|g1+`) | 42.1 / 28.0 (25) | 32.0 / 33.3 (45) | 30.2 / 32.9 (79) | 26.7 / 30.6 (98) | 26.1 / 29.2 (106) |
| Day-To-Day, played last game | 70.3 / 68.8 (16) | 68.4 / 52.0 (25) | 52.9 / 43.5 (46) | 32.9 / 35.7 (42) | 30.5 / 29.4 (34) |
| Day-To-Day, missed last game | 51.3 / 50.0 (14) | 59.9 / 43.8 (16) | 46.7 / 50.0 (18) | 52.3 / 47.4 (19) | 51.2 / 46.7 (15) |
| Out, played last game | 72.5 / 100 (10) | 91.7 / 100 (17) | 97.8 / 100 (42) | 98.5 / 100 (60) | 98.5 / 100 (68) |
| Out, missed last game | 68.1 / 92.9 (42) | 93.4 / 89.9 (69) | 93.6 / 91.2 (147) | 94.3 / 92.1 (164) | 95.7 / 94.5 (165) |

Three facts for the gate:

- **Clean and played last game: about 2% at every horizon.** Waiting does not reduce it.
- **Cleared but missed the last game: 28–33% sit.** A clean status on a returning player is not a clean status. The Pritchard voids in §3.6 are this class.
- **Day-To-Day: 69% → 29%** as the tag ages toward tip. It never gets near a level that supports a YES floor.

### 3.8 Does a fresher snapshot help?

Sit rate of clean-status players who played the last game, by the age of the snapshot used:

| Snapshot age | At T−90 | At T−60 | At T−30 |
|---|---|---|---|
| 0–20 min | 13 / 576 (2.3%) | 21 / 1,050 (2.0%) | 11 / 503 (2.2%) |
| 20–45 min | 9 / 337 (2.7%) | 14 / 462 (3.0%) | 20 / 821 (2.4%) |
| 45–90 min | 8 / 258 (3.1%) | 0 / 12 | 2 / 214 (0.9%) |
| 90–180 min | 2 / 134 (1.5%) | 1 / 30 | 1 / 30 |

No gradient that these samples can see. What the snapshot showed for the players who did sit (played last game, snapshot 0–20 minutes old):

| Horizon | Sat | Shown Out | Shown Day-To-Day | Shown clean |
|---|---|---|---|---|
| T−90 | 59 | 35 | 11 | 13 (22%) |
| T−60 | 92 | 61 | 10 | 21 (23%) |
| T−30 | 51 | 38 | 2 | 11 (22%) |

Between T−90 and T−30 the Day-To-Day tags resolve; the clean misses stay at 22%. ESPN's list, however fresh, does not see about one fresh absence in five before tip. That argues for a second source inside the last 90 minutes, not for polling ESPN harder. The case for a tighter age cap (T1) rests on §3.2, the share of news that arrives late, not on this table.

### 3.9 Book lines

**DraftKings via ESPN scoreboards (Dec 21–26).** 15 fresh Out events fall in the window; only four have a capture on both sides of the stamp, and two of those brackets are 20 hours wide:

| Event | Before | After | Read |
|---|---|---|---|
| Watson (CLE), stamp 48 min before tip | CLE −1.5, 218.5 at −44 and −15 min | CLE −2.5 at +8 min; total 219.5 at +42 | Line moved toward the team that lost the player; Brunson (NY) had been listed Out the day before. Not attributable |
| Shannon (MIN), stamp 26 h before tip | MIN −5.5, 224.5 at −54 min | MIN −5.5, 223.5 at +61 min | Total −1 inside a two-hour bracket |
| Kuminga (MIN, same game), stamp 5.7 h before tip | MIN −5.5, 223.5 at −1,037 min | MIN −4.5, 223.5 at +181 min | Spread −1 for his team, inside a 20-hour hole in the captures |
| Hachimura (DEN), stamp 7 h before tip | DEN −4.5, 233.5 at −1,110 min | DEN −4.5, 235.5 at +108 min | 20-hour hole in the captures |

Not estimable. GH-021 [R] reached the same wall from the book-prop side: 0 events with both a pre and post anchor at the planned offsets; a relaxed pairing showed sub-point moves no larger than a placebo.

**Sharp books (Pinnacle, Circa, BetOnline).** Not measured. What the archive can support, from file names and one footer:

- `game_snapshots/sport=nba`: 210 December files. Gaps between consecutive snapshots on game days: median 30 minutes, p75 60; 9 gaps of 10 minutes or less.
- Columns include `book_last_update` and `market_last_update` per row. They date a book's last change more finely than the snapshot grid, so a first-move time can be bracketed.
- `event_odds/sport=nba/kind=close_alts` (3,039 files) is one closing snapshot per event. **Prop-ladder latency at sharp books cannot be measured from this archive at any tool speed.**

So the question "do sharp books lead Kalshi after injury news" is answerable only for moneyline, spread and total, at roughly 30-minute resolution, by the script in §7. The live answer needs CLA-090's five-minute scanner.

---

## 4. Timing rules for the pre-bet injury gate

### 4.1 Feature definitions

| Feature | Definition |
|---|---|
| `min_to_tip` | `(tip − now) / 60` |
| `status_age_min` | `now −` fetch time of the newest injury source consulted for the leg's sport |
| `t_price` | Timestamp of the quote the ticket builder used for the leg |
| `t_model` | `model_generated` of the probability attached to the leg |
| `own_class` | `OUT`, `DTD` (Day-To-Day, Questionable, Doubtful, game-time decision) or `NL`, joined with `g0` (played the previous team game) or `g1+` (missed it) |
| `p_sit` | Walk-forward sit rate for `own_class` at the nearest horizon at or beyond `min_to_tip` (§3.7; table in the prototype) |
| S1 event | A player with 20+ prior-10 minutes becomes Out, or such a player returns (cleared, or Out → Day-To-Day), with the item stamp newer than the previous snapshot. Fields: `team`, `stamp`, `seen` |
| `t_last_s1` | Latest S1 `stamp` on the leg's team (either team for game lines); `seen` when the stamp is missing |
| `second_source_ts` | Time of the newest official edition, inactive list or confirmed lineup that includes the player's team |
| `own_market_quote_ts` | Last time the player's own Kalshi market showed a two-sided quote |

### 4.2 Rules

| Rule | Condition | Action | Basis |
|---|---|---|---|
| **T1 status age** | `status_age_min` above 30 when `min_to_tip > 180`; above 15 when 90–180; above 5 when ≤ 90 | FLAG outside T−90, **BLOCK** inside. Replaces the single `INJURY_STALE_MIN = 90.0` (`prebet_audit.py:67`) | 27% of fresh Out stamps land inside T−90; our 30-minute grid saw 20% of them inside T−30 and 11% after tip [M §3.2] |
| **T2 quiet period** | `now − t_last_s1 < 20 min`, or `t_price < t_last_s1 + 20 min` | **HOLD** every leg of that team's game until 20 minutes after the stamp, then re-quote. Game-line legs priced before the stamp: BLOCK | Kalshi is flat at 0–10 minutes and done by 10–20 [M §3.3] |
| **T3 model freshness** | `t_model` earlier than the capture of the last S1 event | **BLOCK** until regenerated | 17% of exposed legs at the last pregame quote [M §3.5] |
| | `now − t_model > 45 min` | FLAG | Production already holds 26–28 minutes inside the last hour [M §3.5] |
| **T4 own-player class** | `p_sit ≥ 10%`: every `DTD`, every `OUT`, and `NL\|g1+` | **BLOCK** YES legs; FLAG NO legs (void risk). Only `NL\|g0` passes | Sit rates 29–69% and 28–33% against 2% [M §3.7] |
| **T5 early commitment** | Leg placed more than 90 minutes before its tip | Cap: of each $100 of planned NBA stake on a slate, at most **$40** before T−90; the other $60 between T−60 and T−20. Shadow first | 45% of legs are placed that early; −3.6 points against the ask (SE 2.3) [M §3.6] |
| **T6 second source** | `min_to_tip ≤ 90` and neither an official edition (or inactive list, or confirmed lineup) under 15 minutes old nor an own-market quote under 5 minutes old | FLAG. If the player's own market had quotes and has gone dark: **BLOCK** | ESPN shows 22% of fresh absences as clean at T−30 [M §3.8]; the tracker stops quoting an Out player within 15 minutes [M §3.3] |
| **T7 sharp tripwire** | CLA-090 scanner reports a spread move of 1.0+ or a total move of 1.5+ inside 30 minutes at two sharp books, and no S1 event is on file for that game | HOLD the game 20 minutes and force a status refresh | [P]; no sharp data was readable. The Watson case in §3.9 is the pattern |

What changes against today's gate: the audit currently FLAGs a questionable player (`:1232-1235`) and treats a 90-minute-old report as fresh (`:1176`). T4 makes the first a BLOCK for YES legs; T1 makes the second a BLOCK inside T−90. The audit has no notion of T2, T3, T5 or T6. Line numbers refer to `prebet_audit.py` at 1,567 lines, read 21:13 PT on Dec 26.

### 4.3 Per-sport parameters

| Sport | Hard information on disk | Quiet period | Late-window second source | Status |
|---|---|---|---|---|
| NBA | Official editions every 15 minutes on game days (270 in six days); ESPN list | 20 min [M] | Official edition ≤ 15 min old, or own market quoted ≤ 5 min ago | Measured |
| NHL | Near-tip goalie sidecar: captured a median 55 minutes before puck drop, both goalies confirmed in 39% of games, a recorded flip in 6 of 41 [R CLA-091] | 20 min [P] | Confirmed starter record ≤ 15 min old inside T−60 (the audit allows 180, `:68`) | Rule by structure; goalie-change price reaction not measured |
| NFL | 14 ESPN snapshots in a month; inactive lists not on disk | 20 min [P] | Inactive list (published about 90 minutes before kickoff [U]) | Not measurable yet |
| NCAAB | ESPN snapshots since Dec 21 only; no official report on disk | 30 min [P] | None: FLAG only | Not measured; NCAAB stays banned on Kalshi tickets by the audit |
| NCAAF | Bowl season; opt-out labels in `CLA-062_scripts` | 30 min [P] | None: FLAG only | Not measured |
| MLB | Off-season | 20 min [P] | Confirmed lineup and probable starter | Not measurable until spring |

For every sport other than the NBA the first deliverable is the shadow log (§5), which records the stamps and prices needed to replace [P] with [M].

### 4.4 Pseudocode

```
gate(leg, now, ctx):
    status = PASS; codes = []
    mtt = (leg.tip - now) / 60

    # T1
    age = (now - ctx.status_ts) / 60
    cap = 30 if mtt > 180 else 15 if mtt > 90 else 5
    if age > cap: raise_to(BLOCK if mtt <= 90 else FLAG, "T1_STATUS_STALE")

    # T2, T3
    teams = {leg.team, leg.opp} if leg.kind == "game_line" else {leg.team}
    ev = [e for e in ctx.s1_events if e.team in teams]
    if ev:
        last = max(e.stamp or e.seen for e in ev); seen = max(e.seen for e in ev)
        if now - last < 20 min:            raise_to(HOLD, "T2_QUIET_PERIOD"); release_at = last + 20 min
        if leg.t_price < last + 20 min:    raise_to(BLOCK if game_line else HOLD, "T2_PRICE_PREDATES_NEWS")
        if leg.t_model < seen:             raise_to(BLOCK, "T3_MODEL_PREDATES_NEWS")
        if leg.kind == "no_ceiling":       raise_to(FLAG, "CEILING_TEAMMATE_OUT")
    if (now - leg.t_model) / 60 > 45:      raise_to(FLAG, "T3_MODEL_STALE")

    # T4, T6 (player legs)
    if leg.player:
        p_sit = SIT_RATE[own_class(ctx.own_status, ctx.own_gap)][horizon(mtt)]
        if p_sit >= 0.10: raise_to(BLOCK if leg.kind == "yes_floor" else FLAG, "T4_OWN_CLASS")
        if leg.kind == "yes_floor" and not leg.protected: raise_to(BLOCK, "PROT_MISSING")
        if mtt <= 90:
            ok2 = age_min(ctx.second_source_ts) <= 15
            okq = age_min(ctx.own_market_quote_ts) <= 5
            if not (ok2 or okq): raise_to(FLAG, "T6_NO_SECOND_SOURCE")
            if ctx.own_market_quote_ts and not okq: raise_to(BLOCK, "T6_OWN_MARKET_DARK")
    return status, codes, release_at, p_sit
```

Order of severity: PASS < UNVERIFIED < FLAG < HOLD < BLOCK. HOLD is new: the leg is acceptable once `release_at` has passed and the price and model have been refreshed. The full prototype, with the event differ and a self-check, is `CLA-114_scripts/injury_timing_gate_proto.py`. **It has not been executed**: Python is refused in this runner.

### 4.5 Interaction with the standing rules

- **Protected Picks and \*PROT.** Unchanged and assumed throughout. The gate adds `PROT_MISSING` as a BLOCK so an unprotected YES player prop cannot pass on timing alone. Protection is why the nine late scratches in §3.6 were voids instead of losses.
- **Dabble, exactly 16 legs.** A late scratch removes a leg, and the slip is no longer a 16-leg slip. At our realised void rate (0.37% per placed leg) a 16-player slip carries about a 5.8% chance of at least one void if legs were independent; at the 1.9% sit rate of the clean class for 15+ minute players it would be about 26%. Voids cluster by slate (five of nine on Dec 16), so the true figure sits between. Rule: a Dabble slip takes NBA player legs only from `NL|g0` players, and is submitted after T2 and T6 clear for its earliest NBA game. How Dabble re-prices a voided leg was not checked here [U].
- **Ceiling rung at its exposure cap.** When T2 or the ceiling flag removes a NO ceiling leg, or the safer rung is capped, the replacement is a leg on a **different player**. The gate never suggests a tighter rung on the same player.
- **Hit probability over quote EV.** None of the rules uses edge against the ask. T4 is a sit-probability rule; T2 and T3 exist so that the probability we act on was formed after the news.
- **Stakes.** No rule raises a stake. T5 only moves when dollars are committed: $40 of each $100 before T−90, $60 after.

---

## 5. Shadow output schema

Proposed path: `research/preflight/injury_timing_shadow/<YYYY-MM-DD>.jsonl`, one row per leg per audit call, append-only. Nothing reads it for enforcement.

```json
{
  "schema": "injury_timing_shadow_v1",
  "logged_at_utc": "2026-12-27T00:14:05Z",
  "ticket_tag": "D27_250",
  "venue": "kalshi",
  "leg": {
    "sport": "nba", "kind": "yes_floor", "ticker": "KXNBAREBPROT-…", "side": "yes",
    "player_id": "4711294", "team": "CHI", "opp": "NY", "tip": "2026-12-27T01:00:00Z",
    "t_price": "2026-12-27T00:13:40Z", "t_model": "2026-12-26T23:48:02Z",
    "mid": 0.935, "ask": 0.95, "cal_p": 0.948, "protected": true
  },
  "ctx": {
    "status_ts": "2026-12-27T00:12:55Z", "status_source": "espn",
    "own_status": null, "own_gap": 0, "own_class": "NL|g0",
    "second_source_ts": "2026-12-27T00:00:00Z", "second_source": "nba_official_07_00PM",
    "own_market_quote_ts": "2026-12-27T00:13:40Z"
  },
  "s1_events": [
    {"team": "CHI", "player_id": "…", "from": "Day-To-Day/GTD", "to": "Out/OUT",
     "stamp": "2026-12-26T23:41:00Z", "seen": "2026-12-26T23:52:10Z", "base_min": 31.2}
  ],
  "gate": {
    "status": "PASS", "codes": [], "release_at": null, "p_sit": 0.021,
    "min_to_tip": 45.9, "status_age_min": 1.2, "model_age_min": 26.1,
    "min_since_last_s1": 33.1, "stake_before_t90_per_100": 22.0
  },
  "enforced": false,
  "outcome": {"played": null, "minutes": null, "result": null, "void": null,
              "mid_at_release": null, "last_pregame_mid": null}
}
```

`outcome` is filled by the grader after settlement. `mid_at_release` (the mid 20 minutes after the last S1 stamp) is what lets T2 be judged. Two sidecar files make the feed itself measurable: `events_<date>.jsonl` (every status event with `stamp`, `seen`, source) and, once the CLA-090 scanner runs, `sharp_moves_<date>.jsonl`.

---

## 6. Promotion criteria

Shadow for at least **15 slate days, 60 S1 events and 1,500 gated NBA legs**. Each rule is promoted on its own.

| Rule | Promote to enforcement when | Reject when |
|---|---|---|
| T1 | Median stamp-to-capture ≤ 5 min and p90 ≤ 12 min over 40+ events (today 21 and 55), and no fresh Out stamp older than the cap went unseen at an audit call | The poller cannot meet the cap on 3 or more slates; fix the feed first |
| T2 | On held legs the mid 20 minutes after the stamp differs from the mid at hold by ≥ 1.0¢ in the predicted direction, event-clustered t ≥ 2, and Brier(release mid) ≤ Brier(hold mid) | Mean move under 0.5¢ after 60 events |
| T3 | Zero placed legs with `t_model` earlier than the last S1 capture for 10 consecutive slates in shadow; regeneration inside 10 minutes of capture on 90% of events | — (a pipeline requirement, not a hypothesis) |
| T4 | Blocked YES legs' sit-or-miss rate exceeds passed legs' by ≥ 10 points, game-clustered lower 90% bound above 0, on 40+ blocked legs | Blocked players sat under 10% on 40+ legs |
| T5 | Legs placed 90+ minutes out trail legs placed inside 90 by ≥ 2 points of hit-minus-mid, day-clustered t ≥ 2, on 2,000+ legs and 15+ days | Gap inside ±1 point at that sample |
| T6 | At least one FLAG or BLOCK from T6 preceded a void that T1–T4 passed, and the false-alarm share is under 5% of late-window legs | No such case in 60 events |
| T7 | The scanner tripwire preceded our first sight of an S1 event by a median of ≥ 5 minutes on 20+ events | Tripwire fires without a later S1 event more than twice per slate |

Guards that apply to all: the gate may not block more than **8% of otherwise eligible NBA legs** on a slate; passed legs' hit rate stays within ±2 points of their mid on 1,000+ legs; Brier on passed legs is not worse than the pre-gate set by more than 0.002. Calibration is judged against the mid, not the ask (CLA-097 [R]: the ask overstates by about half the spread).

---

## 7. Sharp-book latency replay (to run where Python is available)

`sharp_latency_replay()` in the prototype reads `game_snapshots/sport=<sport>/*.parquet` with DuckDB, takes each S1 event's game, and for each book and market finds the first snapshot whose line differs from the last pre-stamp value by 0.5 on the spread, 1.0 on the total or 2 points of implied home probability. It returns the latency as a bracket: from the previous snapshot's `book_last_update` to the moving snapshot's.

Run it on the 84 events in `ev.jsonl` (fresh-Out filter in the README) and fill:

| Quantity | How to read it |
|---|---|
| Share of events where Pinnacle or Circa moved before the ESPN stamp (`lat_hi_min < 0`) | Sharp books lead ESPN: T7 has value |
| Median bracket midpoint by book tier (sharp, major US) | The sharp-to-retail gap |
| Share of events where Kalshi's 10–20 minute move (§3.3) falls after the sharp bracket closes | Whether a sharp move can serve as an early warning for Kalshi legs |
| Events with no move at any book | The news did not matter to the line; candidates for exemption from T2 |

Expect coarse answers: half the December snapshot gaps are 30 minutes. With fewer than 20 events bracketed inside 15 minutes, report "not estimable" instead of a median. Prop ladders are out of reach of this archive (§3.9).

---

## 8. Limits

- **One sport, three weeks.** Every measured number is NBA, Dec 3–26 2026. Event counts per time bin are 2 to 22.
- **Quote grid.** The tracker quotes each leg about hourly (30 minutes near tip), so reaction time is bracketed, not observed. The finer Kalshi log (`research/model_continuous/quote_time_log`, 543 parquet snapshots) could not be read here; it would tighten §3.3.
- **Selection in the tracker.** It logs legs that pass its filters, so a leg that moves out of band disappears. Opponent legs under the same filter stayed flat, which is the control.
- **ESPN is the event source.** Events ESPN never showed before tip (22% of fresh absences) are missing from the reaction study; those are the latest scratches and plausibly the largest moves.
- **Day-clustered errors on 9–10 days** (§3.6) are themselves imprecise.
- **Sharp books not measured**; T7 is untested.
- **The prototype has not been run.**

What would change the conclusions: a sharp-book replay showing lines moving 15+ minutes before the ESPN stamp would make T7 the primary trigger and shorten T2's useful hold; a shadow log showing held legs do not move would remove T2; a larger ledger closing the early-placement gap would remove T5.

## 9. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/CLA-114_scripts/README.md` | Programs, filters, field guides, traps |
| `…/ev.jsonl`, `rx.jsonl`, `avail_h.jsonl`, `placed.jsonl`, `ft.jsonl` | Event table, event-leg join, status by horizon, placed-leg timing, slim tracker quotes |
| `…/official_rows.jsonl`, `off_ev.jsonl`, `sb_lines.jsonl` | Official editions, their status changes, DraftKings lines |
| `…/injury_timing_gate_proto.py` | Untested prototype: differ, gate, shadow row, sharp replay |
