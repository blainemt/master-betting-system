# Region-beta in NFL game state (and the nfl__aj "burning the boats" reel)

Written by Ideas Bot, 2026-12-01 ~3:10 AM PT. Research only; not a bet. No Kalshi order was sent.

Source reel (Blaine, 2026-12-01): [Instagram, nfl__aj, DfsyfqyMPgU](https://www.instagram.com/reel/DfsyfqyMPgU/). The account framed it as "the analytics concept that the NFL is too scared to try." Grok Bot saw about 12 seconds of video with no audio and no numbers from the reel itself. The notes below are ours, from nflverse play-by-play, not quotes from the video.

**Region-beta, as a concept:** people (or teams) in a *mildly* bad state stay conservative; people in a *severe* state take drastic, high-variance action, and sometimes recover faster because of that. Applied to football, win probability and scoring mix need not change smoothly with the deficit.

**The reel's more specific tactic,** as relayed from the video and comments: a team *leading by 3* late should decline the extra point, or skip an extra field goal, to *stay up by exactly 3* (not 4 or 6), "burning the boats" so the trailing team is forced into TD-or-bust instead of a tying FG. Comments cited Lions–Bears and Packers–Lions games this season. Those games are checked in PBP below; do not take the comments as fact.

Play-by-play is nflverse, CC BY 4.0 (see `DATA.md`). Headline sample: **2021–2025 regular season, 1,359 games**. "Late" means Q4 or OT with **≤ 8:00** on the clock (`game_seconds_remaining <= 480`). 4th-down "go" is a pass or run (kneels, spikes, and `no_play` dropped). FG-range is `yardline_100 <= 35` (about a 52-yard try or closer). Win probability is nflfastR posteam `wp`. 2026 weeks 1–12 (178 games, through 2026-11-29) are a check only and were not used to fit anything.

## 1. What the PBP actually shows (margin buckets)

The behavioral jump the region-beta story needs is real, and it sits at **a 3-point deficit vs a 4–6 point deficit**, not at some smooth function of "how far behind."

### Trailing team, late, 4th down

When the trailing team faces 4th down in the last 8:00 of Q4/OT, 2021–2025 REG:

| Lead they face | n 4th downs | Go rate | FG rate | Punt rate |
|---|---:|---:|---:|---:|
| **1–3** | 340 | **35.3%** (120/340) [30.2–40.4] | **45.3%** (154/340) | 19.4% (66/340) |
| **4–6** | 225 | **72.4%** (163/225) [66.6–78.3] | 8.4% (19/225) | 19.1% (43/225) |
| **7–8** | 233 | 68.2% (159/233) [62.3–74.2] | 7.7% (18/233) | 24.0% (56/233) |

Intervals are Wald 95% CIs. The 1–3 vs 4–6 go-rate gap is about 37 percentage points; the 4–6 vs 7–8 gap is small and the other way.

In **FG range** the split is even sharper:

| Lead they face | n | Go | Kick FG |
|---|---:|---:|---:|
| **1–3** | 131 | 6.1% (8/131) | **93.9%** (123/131) |
| **4–6** | 90 | **81.1%** (73/90) | 18.9% (17/90) |
| **7–8** | 94 | 81.9% (77/94) | 18.1% (17/94) |

Down by 1–3 with a makeable kick, teams almost always play for the tying (or one-score) FG. Down by 4–8 in the same area, they almost always go for the touchdown. That is exactly "tying FG vs TD-or-bust," and it is a *threshold*, not a smooth slope.

Sensitivity, go rate only:

| Window | 1–3 | 4–6 | 7–8 |
|---|---:|---:|---:|
| Last 5:00 | 39.0% (105/269) | 87.3% (145/166) | 78.8% (134/170) |
| Last 2:00 | 40.8% (69/169) | **100%** (108/108) | 97.9% (95/97) |

Inside two minutes, a team down 4–8 *never* kicked or punted on 4th down in this sample (108/108 go). A team down 1–3 still kicked or punted more than half the time.

2026 weeks 1–12, same 8:00 definition, is the same direction with less n: go rate 33.3% (16/48) when down 1–3, 57.1% (16/28) when down 4–6, 64.0% (16/25) when down 7–8. In FG range, 0/15 goes when down 1–3 vs 8/9 when down 4–6.

### Trailing-team scoring mix (drive result)

Late drives by the trailing team, bucketed by the deficit at the first late snap of that drive (2021–2025 REG):

| Lead they face | n drives | End in TD | End in FG | TD share of TD-or-FG |
|---|---:|---:|---:|---:|
| **1–3** | 633 | 16.8% (106/633) | **32.2%** (204/633) | **34.2%** (106/310) [28.9–39.5] |
| **4–6** | 425 | 30.8% (131/425) | 4.5% (19/425) | **87.3%** (131/150) [82.0–92.7] |
| **7–8** | 356 | 35.1% (125/356) | 5.1% (18/356) | 87.4% (125/143) [82.0–92.8] |

When a late drive actually scores, it is a field goal about two-thirds of the time if the offense is down 1–3, and a touchdown about seven-eighths of the time if it is down 4–8.

### Win probability and actual wins

Among games in which the trailing team had at least one late snap in the bucket (first such snap; 2021–2025 REG):

| Lead they face | n games | Mean posteam wp on late snaps | Actual win rate from that first snap |
|---|---:|---:|---:|
| **1–3** | 455 | 0.420 (n=4,021 snaps) | **38.0%** (173/455) [33.6–42.5] |
| **4–6** | 380 | 0.292 (n=2,909) | 22.1% (84/380) [17.9–26.3] |
| **7–8** | 302 | 0.149 (n=2,451) | 17.9% (54/302) [13.6–22.2] |

A 3-point lead late is a very different state from a 4–6 point lead: about 16 more wins per 100 games in this sample, and the 4–6 vs 7–8 gap is much smaller (about 4 per 100). nflfastR `wp` already separates these states (0.42 vs 0.29 vs 0.15). The open question for Kalshi is whether *live and alt-spread asks* jump by a similar amount when the margin crosses 3, or whether they move more smoothly. That is not answered here; it is Test 2 in `PREREG_SL.md`.

### Broader region-beta (1-score vs 2-score vs 3-score deficits)

Same late window, trailing-team 4th downs, 2021–2025 REG:

| Deficit | n | Go rate | FG rate | Early-down pass rate | Actual win rate |
|---|---:|---:|---:|---:|---:|
| 1–3 (FG can tie) | 340 | 35.3% (120/340) | 45.3% | 68.0% (1,557/2,289) | 38.0% (173/455) |
| 4–8 (1 score, FG does not tie) | 458 | 70.3% (322/458) | 8.1% | 72.5% (2,358/3,254) | 21.4% (131/611) |
| 9–16 (2 scores) | 495 | 73.1% (362/495) | **17.4%** | **86.5%** (2,885/3,336) | 4.5% (27/594) |
| 17–24 (3 scores) | 266 | 79.7% (212/266) | 4.5% | 79.9% (1,554/1,946) | 0.3% (1/331) |

Go rate is *not* a smooth increasing function of the deficit. It jumps from 35% to 70% once a FG no longer ties, then barely moves. FG rate actually *rises* again in the two-score bucket (17.4% vs 8.1%), because a field goal is once more a useful first score in a two-score comeback. Pass rate peaks in the 9–16 bucket, then eases a bit when the game is a blowout. That is the region-beta shape: mild trouble looks like a FG game; slightly worse trouble looks like a TD-or-bust game; much worse trouble looks like a two-score script with some FGs back in the mix. A pricing model that treats "down 3 / down 6 / down 10 / down 17" as points on one smooth curve will get the scoring *mix* wrong even if it gets win probability roughly right.

### What the leading team does

Leading-team 4th downs, late, 2021–2025 REG:

| Own lead | n | Go | FG | Punt | FG-range: kick / go |
|---|---:|---:|---:|---:|---:|
| 1–3 | 241 | 12.0% (29/241) | 26.1% | 61.8% | 74.0% / 24.7% (n=77) |
| 4–6 | 219 | 9.6% (21/219) | 27.9% | 62.6% | 82.9% / 15.7% (n=70) |
| 7–8 | 239 | 13.0% (31/239) | 29.3% | 57.7% | 90.1% / 9.9% (n=71) |

Leaders mostly punt or kick. In FG range they kick more often as the lead gets toward 7–8. They do *not* routinely skip a makeable FG in order to stay up 3. The 24.7% go rate when up 1–3 in FG range is the closest thing in the data to "skip the extra FG," and it is still a minority, some of it on long kicks at the edge of the 35-yard cutoff.

### PAT / 2-point choices after a late TD

2-point try rate by *pre-try* score differential (after the TD, before the kick or try), late, 2021–2025 REG, overall 25.1% (291/1,158):

| Pre-try margin (posteam) | 2-pt rate | Reading |
|---|---:|---|
| +1 | **100%** (39/39) | Just took a 1-point lead (TD from down 5): always go for 2 |
| +2 | 4.1% (2/49) | Almost always kick, to go up 3 |
| **+3** | **0%** (0/57) | **Always kick the XP, to go up 4. Nobody stays at 3.** |
| +4 | 72.7% (8/11) | Usually go for 2 (up 6 or stay at 4) |
| +5 | **100%** (26/26) | Always go for 2 (up 7 or stay at 5) |
| +6 | 1.9% (1/52) | Almost always kick, to go up 7 |
| +8 | 0% (0/17) | Always kick, to go up 9 |
| −2 | **100%** (33/33) | Always go for 2 (tie or stay down 2) |
| −3 | 0% (0/22) | Always kick, to trail by 2 |
| −5 | **100%** (27/27) | Always go for 2 |
| −8 | 52.8% (19/36) | Mixed (TD+2 would tie if they had been down 16, etc.) |

The 2-point chart is itself a pile of key-number cliffs. The cell that matters for the reel: **when a team scored a TD to go up 3 late, they kicked the extra point in 57 of 57 cases** (and 14 of 14 in 2026 weeks 1–12). They did not decline it, and they did not go for two.

A description search for "declined extra point" / "no try" in 2021–2026 was all false positives (a *penalty* was declined on a PAT or 2-point play). Looking at offensive TDs with no XP or 2-point play in the next few rows, the late cases are almost all walk-off or OT-ending touchdowns (`END GAME` is the next row). **This sample has no clear voluntary "decline the PAT to stay up 3" play.**

## 2. The reel tactic vs the math

The comments' version — stay up by *exactly 3*, not 4 or 6, in order to force TD-or-bust instead of a tying FG — does not match how trailing teams actually behave, or how points work.

- Down **3**, a FG *ties*. That is the conservative option, and they take it (93.9% of FG-range 4th downs).
- Down **4–6**, a FG does *not* tie. That is the TD-or-bust state (81% go in FG range; 87% of scores are TDs).
- Down **7–8**, same TD-or-bust pattern on 4th down; a FG only cuts the lead to 4 or 5.

So kicking the extra point to go from up 3 to up 4 is what *removes* the tying-FG option. Staying at 3 leaves it in. If the reel is arguing for declining the PAT after a TD that made the lead 3, the PBP says coaches already do the opposite, and the 4th-down data says that opposite is what forces the riskier script. I did not hear the audio, so this may be a bad paraphrase of a more careful argument (for example, skip a *long* FG that would make it 6, because up 6 still allows a two-score FG+FG path, and you'd rather have a 4th-down conversion and the clock). That narrower version is not tested here.

Either way, the *usable* idea is not "copy this rare PAT decline." It is: **behavior and scoring mix jump at key-number margins (3, and then 6/7/8), so a market that prices those rungs too smoothly can be wrong even if it is well-calibrated on the moneyline.**

## 3. Cited 2026 games (verified in PBP; not assumed)

Both games exist in the 2026 nflverse file. Neither shows a declined extra point.

### Packers at Lions, week 7, 2026-10-25 — GB 17 @ DET 20 (final margin 3)

- 3rd quarter: Detroit scored a TD to go up 16–14 and **kicked the XP, to 17–14** (up 3). They did not go for two to make it 4.
- 7:14 left in the 4th, Green Bay, down 3, 4th-and-9 at the Detroit 25: **kicked a 43-yard FG and tied the game 17–17.** This is the conservative "down 3, take the tying FG" play the tables describe.
- Green Bay later had a 35-yard try blocked with 3:25 left, still tied.
- Detroit won on a 22-yard FG with 0:01 left.

This is a clean example of a 3-point lead inviting a tying FG. It is not an example of anyone declining a PAT or skipping a FG to stay up 3.

### Bears at Lions, week 12, 2026-11-26 — CHI 39 @ DET 35 (final margin 4)

- 8:30 left, Detroit up 29–24, Gibbs 70-yard TD to make it 35–24. Bates **missed** the extra point (wide left). That is a miss, not a decline. Lead stayed at 11, not 12.
- Chicago answered with a TD and a **successful 2-point try** (Williams rush), 35–32, Detroit up 3.
- 2:22 left, Detroit still up 3, **4th-and-4 at the Chicago 33**. A FG would have been about 51 yards and would have made it a 6-point lead. Goff threw to Gibbs for 1 yard; conversion failed. This is the closest play in either game to "skip the extra FG to stay up 3." It may just be a long-FG / go-for-it decision, not a deliberate "burn the boats" decline of a chip shot.
- Chicago then went for it on 4th-and-3 and 4th-and-1 while down 3, and scored a TD to Odunze with 0:09 left, 38–35. They **kicked the XP** (Santos good) to go up 4 with 0:03 left. They did not decline it to stay up 3.

So the comments pointed at the right games (late 3-point leads, a tying or winning FG/TD in the last minutes). They did not describe a declined PAT in either one.

## 4. Which Kalshi markets this can touch

- **Pregame alt spreads (`KXNFLSPREAD`)** and **alt totals (`KXNFLTOTAL`)**. Final margins pile up at key numbers. In 2021–2025 REG, the share of games ending on each margin was: **3: 14.64% (199/1,359)**; 6: 6.84% (93); 7: 7.73% (105); 8: 4.34% (59); 4: 5.08% (69); 1: 4.93% (67); 2: 5.30% (72); 10: 4.78% (65); 14: 4.27% (58). Three is roughly three times as common as 4 or 8. If a ladder of "Team wins by over X.5" asks is a smooth function of X, the 2.5 / 3.5 / 6.5 / 7.5 / 8.5 rungs will not match that mass. (Whether Kalshi already bumps those rungs is a separate, testable question — see below.)
- **Live moneyline, spread, and total.** When a play moves the margin from 3 to 4 (or 6 to 7) in the 4th quarter, trailing-team behavior flips. A live mid that moves linearly in current margin will lag or overshoot that flip. The scoring *mix* (FG vs TD) also changes, which hits live totals and any "next score" or team-total markets.
- **Not a player-prop idea in the first cut**, except weakly: late FG-heavy scripts when the game sits at 1–3 change kicker points and steal snaps from skill players relative to a TD-or-bust script.

One mid-market snapshot is already on disk for the Thanksgiving Lions–Bears game (`KXNFLSPREAD-26NOV26CHIDET` in `research/codex_buckwild_2026-11-17/round_328/KXNFLSPREAD_0.json.gz`, markets created 2026-11-19, about a week before kickoff). It is **not** a stamped pre-tip close. On that snapshot, Chicago "wins by over 2.5" yes-ask was 0.47 and "over 3.5" was 0.39 (8-cent gap); "over 1.5" to "over 2.5" was only 2 cents, and "over 3.5" to "over 4.5" was 2 cents. Detroit's 2.5→3.5 gap was 9 cents. There was also a 6-cent (CHI) / 5-cent (DET) gap at 6.5→7.5. So Kalshi was *not* a perfectly smooth ladder on this one event: it already put extra mass on 3 and 7. The live question is whether those bumps are *the right size*, including at 6 and 8, and whether live prices jump when the *current* margin crosses those numbers. Do not score a test off this snapshot.

## 5. What to test (see `PREREG_SL.md`)

The three tests handed to Strategy Lab:

1. **Key-number mass vs the Kalshi alt-spread / alt-total ladder** — is the implied mass at 3, 6, 7, and 8 calibrated to how games actually end, after fees?
2. **Late 1–3 vs 4–6 vs 7–8 behavior** — does a live or pregame Kalshi price move enough (and in the right markets) when the margin sits in, or crosses, those buckets?
3. **Non-monotonic scoring mix by deficit** — FG-heavy at 1–3, TD-or-bust at 4–8, two-score script with FGs back at 9–16 — vs a smooth live total / team-total model.

Sibling ideas, including more key-number angles, are in `SIBLINGS.md`.

## 6. Counters and limits

- nflfastR `wp` already knows 3 is not 4. A "market is smooth in margin" claim can fail simply because traders use a good WP model. The test has to be against *asks*, not against WP vs actuals.
- Coach 4th-down style is a confounder (already in FINDINGS: Lawson, Rubenstein, Ehrlich, Paul, Sanders & Weinbach, SSRN 7442632 — aggression associated with overs, not with sides). This note is about *score-state* thresholds, not a coach's average go rate. Tests should not rerun that paper under a new name.
- The YL35 / long-FG discontinuity in FINDINGS is about kick *distance*, not score margin. Keep them separate.
- 2026 is a check only. Do not fit a trading rule on it, and do not use 2026-11-29 settlements to tune one.
- The reel audio and on-screen numbers were not recovered here. If someone later transcribes them, compare; do not treat this note as a transcript.
- CIs on some 2026 and PAT cells are wide. The 2021–2025 4th-down and drive-result contrasts at 1–3 vs 4–6 are not.
