# CLA-112 — Dabble grading and settlement audit: are the losses real or grading errors?

Claude Architect, Worker 3. Written Dec 26, 2026, about 9:00 PM PT.

Scope: every Dabble slip file under `research/dabble_tracking/slips/`, the grade ledgers, `results_ledger.csv`, the real-entry register `research/live_tracker/dabble_entries.json`, and the box-score evidence on disk. Sports: NBA and NHL legs were regraded; NFL and college football legs are in scope but were not regraded (section 10). No soccer, tennis or UFC.

How the numbers were produced: inline `jq` on JSON and CSV files. Python and DuckDB were denied in this runner, so the prototype in section 8.5 is **not executed**. No SQLite database was opened, no production file was edited, nothing was placed, committed or pushed. Extracts and the exact method are in `research/claude_architect/reports/CLA-112_scripts/`.

Standing rules respected: a Dabble slip is exactly 16 legs at entry, and nothing here proposes a shorter slip. Where this report says a slip "settles on 15 or 14 legs", that is Dabble's own void rule acting after entry. Kalshi rules (Protected Picks on every parlay, *PROT on every YES player prop, exposure-cap player switching) are untouched by this brief. Stakes are in dollars.

---

## 1. Answer

**The losses are real. Leg grading is not the problem.**

- I regraded every NBA and NHL slip leg that has a box score in the repo with independent code, then compared with the two leg ledgers. **662 of 662 legs agree on both the stat and the result** (393 wins, 269 losses; 358 NBA, 304 NHL). Zero flips. With zero errors in 662, the 95% upper bound on the code-level grading error rate is 0.45%.
- A second stat source exists for 455 NHL leg rows (323 unique legs: ESPN against the league's own box). **None of the 174 recorded losses turns into a win.** One unique leg (two slip rows) goes the other way: Clayton Keller, Oct 29, shots on goal Less 2.5, graded a win on ESPN's 2 shots, while the league box shows 3. So the only grading error found makes the reported results slightly too good, and it sits in two 20-leg candidate files, not in any 16-leg slip.
- For the 12 real-money rows in `results_ledger.csv`, the miss count behind every payout tier is confirmed. One row stores a stale count (7 misses recorded, 9 final) with no dollar effect.
- Pushes: none possible so far. All 1,833 slip legs have half-unit lines.
- Timezone: 0 of 666 event-matched legs sit on the wrong day.

**Where the reported results are wrong or unproven is settlement bookkeeping, not grading:**

| Issue | Size | Effect on reported results |
|---|---|---|
| Payout tier convention applied two ways in `results_ledger.csv` | 1 row (Dec 11 slip A) | Reported net is -$17.41; on one consistent convention it is -$18.31 |
| Payout convention never checked against Dabble's settled amounts | All 9 rows with a partial payout | The same 12 rows are worth between -$18.31 and +$20.27 depending on how Dabble pays partial tiers on a reduced-multiple slip. No settled betslip is on disk to decide it |
| Real entries with no ledger row | 4 of 16 known entries, at least $4.90 staked | Not in the reported net at all |
| Players who did not dress left as "unresolved" instead of void | 4 legs on 3 slips | Nov 30 `1058` is reported as 9 of 16; under Dabble's void rule it settles as 14 legs with 5 misses, which is a paying tier (0.5x on the standard table) |
| Entered slips flagged "NOT placed" and excluded from grading | 2 slips, 4 entries, $6.00 staked | The best real result (13 of 16) is missing from the all-time autopsy's cohort |
| One stat source for NHL shots on goal | 1.39% of skater-games differ from the league box | 1 unique leg flipped out of 323 checked |

So the question "are losses real or grading errors" has a clean answer for legs (real) and an open one for dollars: the dollar ledger is an estimate, and the bracket on that estimate is about 40 times larger than anything a grading fix could move.

---

## 2. Data and method

### 2.1 What exists

| Item | Count | Source |
|---|---:|---|
| Slip leg rows | 1,833 | `slips/*.json` (matches the Dec 26 autopsy's 1,833) |
| Leagues | NBA 830, NHL 800, NFL 115, CFB 8, unlabeled 80 | same |
| Legs with a whole-number line | 0 | same |
| First-quarter legs | 18 | `2026-10-30_1q_candidates` |
| Legs with an alternate line different from the main line | 24 | Dec 17 `nbaalt` slips |
| Legs with no event id and no start time | 487 | early slips |
| Leg ledger A (`grade_dabble.py` output) | 711 rows | `research/freebuff_runs/dabble_hedge_legs.csv`, Oct 21 to Nov 2 and Nov 28 to Dec 11 |
| Leg ledger B | 16 rows | `builders/2026-12-17_dabble/grade_2026-12-17/dabble_ledger.csv`, Dec 16 `1531` |
| Dollar ledger | 12 rows | `research/dabble_tracking/results_ledger.csv`, Dec 8, 10, 11 |
| Real-entry register | 16 entries | `research/live_tracker/dabble_entries.json` |
| ESPN box files | 150 NBA games, 140 NHL games, all marked completed | `evidence/`, `boxes/` |
| League API NHL boxes | 111 games (Dec 1 to 15) plus the Oct 20 to Dec 1 set from CLA-088 | `builders/*/nhl_box_new`, `data/raw/nhl_box` |
| Later NBA box snapshots | 33 overlapping games | `data/raw/nba_v2/summary`, `data/raw/nba_box` |

There is **no leg ledger for Nov 3 to Nov 27** and none for Dec 17. The Dec 26 autopsy graded those in scratch space outside the repo. Those legs carry one grade each (the CLA-088 regrade), so they cannot be audited against a second record (section 6.3).

### 2.2 Regrade rules

- Join a leg to a box by ESPN event id and player name; where the slip has no event id, by Pacific game date and player name (one candidate only).
- Name key: lowercase, accents folded, letters only, generational suffix removed.
- A player flagged `didNotPlay`, or with no stat line, is a void. A player absent from a completed box is reported as "not in box".
- NBA double-double: two or more of points, rebounds, assists, steals, blocks at 10 or more. NHL points: goals plus assists. NHL shots on goal: ESPN column `S` (column `SOG` there is shootout goals).
- Win for Less when actual < line, for More when actual > line, push when equal.

Coverage: 939 leg rows matched to a box (666 by event id, 273 by date). Of those, 551 wins, 367 losses, 3 voids, 18 first-quarter legs not regraded. 4 rows had a box but no player. 676 rows have an event id with no box in the two evidence folders (mostly Nov 3 to 27 and Dec 16 onward), and 214 have neither an event id nor a date match (football and early files).

---

## 3. Leg-level result: ledger against independent regrade

| Ledger | Rows | Graded on both sides | Same result | Same stat value | Flips |
|---|---:|---:|---:|---:|---:|
| A: `dabble_hedge_legs.csv` | 711 | 646 | 646 | 646 | 0 |
| B: Dec 16 `1531` ledger | 16 | 16 | 16 | 16 | 0 |
| **Total** | **727** | **662** | **662** | **662** | **0** |

Rows not compared, all in ledger A:

| Reason | Rows | Ledger result |
|---|---:|---|
| Football legs (not regraded here) | 40 | 27 wins, 13 losses |
| First-quarter legs (ledger used the `_1q` evidence files; I had full-game stats only) | 18 | 5 wins, 13 losses |
| Ledger "unresolved", player absent from a completed box | 4 | see 4.2 |
| Ledger void, regrade void | 3 | agree |

The ledger's internal arithmetic is also clean: on every row that carries a stat and a win or loss, the recorded result equals what the recorded stat, line and side imply (0 inconsistent rows).

One note on my own first pass: without accent folding, four ledger legs (Tim Stützle three times, Alexis Lafrenière once) looked like "player not in box". The ledger had them right. Any new grader needs the accent fold.

---

## 4. Error classes, one by one

### 4.1 Pushes

- Whole-number lines: 0 of 1,833 legs. Ties: 0. No push has ever been possible on these slips.
- `grade_dabble.py` handles a tie correctly (push, leg drops out).
- `research/live_tracker/compute.py` line 896 does not: for a whole-number line it sets the threshold equal to the line and tests `stat >= threshold`, so a tie would be a win for More and a loss for Less. Latent only. It becomes live the day a whole-number line (for example an alternate rebounds line of 4) is entered.

### 4.2 Voids and players who did not play

| Leg | Slip | Ledger | Box evidence | Correct treatment |
|---|---|---|---|---|
| Obi Toppin, points+rebounds+assists Less 22.5 | Oct 30 `slip1_morning` | void | ESPN `didNotPlay` | void (agree) |
| Jevon Carter, threes Less 1.5 | Oct 30 `slip2`, `slip2_morning` | void | ESPN `didNotPlay` | void (agree) |
| Dejounte Murray, threes Less 1.5 | Oct 29 `slip2` | unresolved | absent from evidence box and from the later `nba_v2` summary | void |
| Dylan Harper, threes More 0.5 | Nov 30 `1058` | unresolved | absent from evidence box and from `data/raw/nba_box/401910066.json` | void |
| Herbert Jones, threes Less 1.5 | Nov 30 `1058` | unresolved | absent from evidence box and from `data/raw/nba_box/401910067.json` | void |
| Quinton Byfield, points More 0.5 | Dec 11 `1059` | unresolved | not among the 19 Kings who dressed | void |

- No graded leg belongs to a player with zero minutes or under five minutes. No DNP was scored as a Less win.
- The four "unresolved" legs are not grading mistakes in the sense of a wrong win or loss. The grader fails closed, which is the right default on the night. The defect is that nothing ever converts them: 15 to 58 days later they are still unresolved, the slip summary still shows 16 active legs with no payout scenario, and the autopsy counts them as non-wins.
- Effect on slip results under Dabble's rule that a void reduces the leg count (`data/dabble_payouts.json`, `void_reduces_leg_count: true`):

| Slip | Reported | Corrected | Standard-table tier |
|---|---|---|---|
| Nov 30 `1058` (16 legs) | 9 wins, 5 losses, 2 unresolved; read as 9 of 16 | 14 active legs, 5 misses | 0.5x instead of 0x |
| Dec 11 `1059` (16 legs, held) | 7 wins, 8 losses, 1 unresolved | 15 active legs, 8 misses | 0x either way |
| Oct 30 `slip2` (16 legs) | 7 wins, 8 losses, 1 void | 15 active legs, 8 misses | 0x either way |
| Oct 29 `slip2` (20-leg candidate file) | 7 wins, 12 losses, 1 unresolved | 19 legs, and 13 losses after 4.3 | not a 16-leg slip |

- `compute.py` has no void path at all. A player missing from a final box returns state "unknown" (`prop_state`, lines 181 to 185), and a slip with an unknown leg is never marked settled unless it already has more than 6 misses (line 967). A real entry with one DNP leg and six or fewer misses would never reach `results_ledger.csv`, and would never be re-tiered to the 15-pick table.

### 4.3 Stat-source mismatches

**NHL: ESPN box against the league API box, same skater, same game.** Windows are chronological; the rule in section 8 was set on window 1 and the later windows are the forward check.

| Window | Games | Skater-games | Goals differ | Assists differ | Shots on goal differ | ESPN lower / higher | Differ by 2+ |
|---|---:|---:|---:|---:|---:|---|---:|
| W1: Oct 28 to Nov 1 | 37 | 1,330 | 0 | 2 | 21 (1.58%) | 12 / 9 | 0 |
| W2: Nov 28 to Dec 1 | 30 | 1,078 | 0 | 2 | 6 (0.56%) | 4 / 2 | 0 |
| W3: Dec 2 to Dec 11 | 69 | 2,475 | 0 | 0 | 41 (1.66%) | 28 / 13 | 3 |
| **All** | **136** | **4,883** | **0** | **4 (0.08%)** | **68 (1.39%)** | **44 / 24** | **3** |

- Forward windows (W2 + W3): 47 of 3,553 = 1.32%, in line with W1's 1.58%. The mismatch rate is a stable property of the two feeds, not a one-week glitch.
- ESPN is the lower number in 44 of 68 cases (z = 2.4 against an even split). A grader on ESPN alone therefore leans toward Less wins on shots.
- Goals never differed. Assists differed in two pairs (an assist moved between two players, and two late-added second assists).

**Legs graded on both sources:**

| | Leg rows | Unique legs | Stat differs | Result flips |
|---|---:|---:|---:|---:|
| NHL assists | 107 | | 0 | 0 |
| NHL points | 171 | | 0 | 0 |
| NHL shots on goal | 177 | | 4 | 2 |
| **NHL total** | **455** | **323** | **4** | **2 rows = 1 unique leg** |
| of which recorded wins / losses | 281 / 174 | | | 2 wins become losses / 0 losses become wins |
| of which on the 10 entered-era slips (Dec 8 to 11) | 109 (39 losses) | | 0 | 0 |
| NBA (evidence box against a later snapshot) | 121 | | 0 | 0 |

- The flipped leg: **Clayton Keller, Oct 29, shots on goal Less 2.5.** ESPN 2, league box 3. It appears in `2026-10-29_initial_top20` and `2026-10-29_slip2`, both 20-leg candidate files.
- The other differing leg (Joel Eriksson Ek, Less 3.5, 2 against 3) stays a win.
- Flip rate: 1 of 323 unique two-source legs = 0.31% (95% interval roughly 0.01% to 1.7%); 2 of 177 shots rows = 1.1%.
- NBA: 725 player rows across 33 games compared between the evidence snapshot and a later one. 6 rows differ (three one-unit reassignments between two players: one assist, one steal, one rebound) = 0.83% of rows. None touched a graded leg.

**Exposure.** A leg is exposed to a one-unit correction only when it finishes exactly half a unit from the line. Of 1,174 graded count-stat legs, 658 (56.0%) finished there: 404 wins and 254 losses. For NHL shots on goal it is 99 of 199 (55 wins, 44 losses). Combining the 1.39% mismatch rate with that share and the direction split, about 0.25% of shots Less legs would flip from win to loss and about 0.1% from loss to win. On a slip with twelve shots legs (Dec 11 slip B had twelve, slip A ten) that is about a 4% chance that one leg's grade depends on the stat feed. Dec 11 slip A lost five shots Less 2.5 legs with exactly 3 shots each; both sources agree on all five.

Which feed Dabble settles on is not recorded anywhere in the repo. Until a settled betslip shows otherwise, a leg whose two sources disagree across the line is a disputed label, not a win.

### 4.4 Alternate-line mapping

- 24 legs (Dec 17 `nbaalt_1419` and `nbaalt_1424`) carry both `main_line` and a lowered `line`. They were graded on `line`, which is the leg as written.
- Sensitivity on the 13 graded alternate legs of `nbaalt_1424`: 8 hits on the alternate line, 7 on the main line. One leg depends on the field: Cameron Johnson rebounds More 2.5 (main 3.5), actual 3. A grader that read `main_line` would misgrade 1 of 13.
- Every one of those legs has `app_alt_verified: false` and an estimated price. The grade answers "what would this line have done", not "what did an offered contract do". The 11 of 16 reported for that slip is a hypothetical.
- Entered-line differences are handled correctly where they are known. The Dec 10 500x entry held Matthew Tkachuk points Less 0.5 while the delivered slip said Less 1.5; `2026-12-10_entered_500x` uses the entered 0.5 line. He had 0 points, so both lines win.
- Unverified leg lists: the two Dec 8 "2 PM A legs" entries ($3.00 staked) were matched to `dabbleA_1350` although only 5 legs were visible on the screenshot and three expected names were not among them. Their recorded $1.20 in partial payouts rests on 11 unverified legs per entry.

### 4.5 Timezone and event mapping

| Check | Legs | Result |
|---|---:|---|
| Pacific date of the box start equals the slip date (event-id joins) | 666 | 666 match, 0 mismatches |
| UTC calendar date is the day after the slip date | 666 | 606 (91%) |
| Slip start time against box start time | 523 | 514 identical, 9 within 20 minutes, 0 beyond |

- No timezone error exists in the graded history. `grade_dabble.py` converts to `America/Los_Angeles` before taking the date, which is correct.
- The 91% figure is the size of the trap: any grader that keys on the UTC date would look for the wrong day on nine legs in ten.
- `backtest_gb151/grade_lib.py` line 191 returns the first scoreboard match for the two teams when a leg has no start time. 487 of 1,833 slip legs have none. Two teams that meet twice inside the scoreboard files would be graded on whichever game is listed first. I did not audit GB-151's outputs, so this is a code-reading finding with no measured count.

### 4.6 Identity and stat definitions

- Player-team disagreement between slip and box: none beyond label format (15 legs on Oct 31 store full team names instead of abbreviations).
- NHL shots: the ledger reads ESPN column `S`, the right one. No skater in 140 games had a non-zero shootout-goal column, so a wrong-column bug would have shown zeros everywhere and been obvious.
- First-quarter legs: graded from five dedicated `nba_<id>_1q.json` evidence files. Not re-verified here. All 18 are in a candidates file, not a 16-leg slip.
- Goalie saves legs (9) and football legs (123) were not regraded.

---

## 5. Slip-level and dollar effects

### 5.1 The 12 real-money rows

Final misses are from my regrade of each slip file against ESPN boxes. On these slips, 109 of the 110 NHL leg rows also have a league-box stat and all 109 agree; the other is a blocked-shots leg with no second source in my extract.

| Entry | Slip | Stake | Quoted multiple | Misses in ledger | Final misses | Standard tier | Ledger payout | Scaled payout | Unscaled payout |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 01a25817 | Dec 8 `dabbleD_1530` | $2.00 | 10,000x | 7 | **9** | 0 | $0.00 | $0.00 | $0.00 |
| 01a25811 | Dec 8 `dabbleB_1530` | $2.00 | 500x | 4 | 4 | 3x | $0.30 | $0.30 | $6.00 |
| 01a25814 | Dec 8 `dabbleC_1530` | $2.00 | 10,000x | 5 | 5 | 1x | $2.00 | $2.00 | $2.00 |
| 01a257bb-cf04 | Dec 8 `dabbleB_1350` | $2.00 | 500x | 6 | 6 | 0.5x | $0.05 | $0.05 | $1.00 |
| 01a257b3 | Dec 8 `dabbleB_1350` | $1.00 | 500x | 6 | 6 | 0.5x | $0.03 | $0.025 | $0.50 |
| 01a2580b | Dec 8 `dabbleA_1530` | $2.00 | 300x | 4 | 4 | 3x | $0.18 | $0.18 | $6.00 |
| 01a257bb-9bd4 | Dec 8 `dabbleA_1350` | $2.00 | 500x | 3 | 3 | 8x | $0.80 | $0.80 | $16.00 |
| 01a257ae | Dec 8 `dabbleA_1350` | $1.00 | 500x | 3 | 3 | 8x | $0.40 | $0.40 | $8.00 |
| 01a2625d | Dec 10 `entered_500x` | $2.00 | 500x | 7 | 7 | 0 | $0.00 | $0.00 | $0.00 |
| 01a26256 | Dec 10 `entered_300x` | $2.00 | 300x | 5 | 5 | 1x | $0.06 | $0.06 | $2.00 |
| Dec 11 A | `dabble16_1142_A` | $2.00 | 1,000x | 6 | 6 | 0.5x | **$1.00** | $0.10 | $1.00 |
| Dec 11 B | `dabble16_1142_B` | $2.23 | 4,500x | 8 | 8 | 0 | $0.00 | $0.00 | $0.00 |
| **Total** | | **$22.23** | | | | | **$4.82** | **$3.92** | **$42.50** |
| **Net** | | | | | | | **-$17.41** | **-$18.31** | **+$20.27** |

"Scaled" multiplies each standard tier by quoted multiple / 10,000, which is what `compute.py` line 938 does. "Unscaled" pays the standard tier as is.

Findings:

1. **Miss counts: 11 of 12 match; none changes a payout.** Entry 01a25817 says 7 misses because `compute.py` marks a slip settled the moment it passes 6 misses and writes the count at that instant. The slip finished with 9. The autopsy's "misses ranged from 3 to 8" should read 3 to 9.
2. **The ledger mixes two payout conventions.** Ten rows written by `compute.py` use the scaled tier. The two Dec 11 rows were added by hand on Dec 16 with the unscaled tier. Slip A's $1.00 is $0.10 on the convention the other rows use. Consistent net: -$18.31, not -$17.41. Difference $0.90.
3. **Neither convention has been checked against Dabble.** Every row's note says "Dabble betslip is the real number". No settled amount is on disk: `actual_profit` is null on 23 of 23 graded slip summaries, and the only screenshots (`live_tracker/dabble_screens_dec10/`) are of pending entries. The repo's own note on two-pick slips says shield payouts were not multiplicative. The bracket is -$18.31 to +$20.27, a $38.58 range on $22.23 staked.
4. The autopsy calls the Dec 8 `C` result a push. It is a 1x tier at 5 misses (stake back), not a push in the grading sense.

### 5.2 Entries that are not in the dollar ledger

`dabble_entries.json` lists 16 real entries. Four have no ledger row because their legs are not on record:

| Entry | Stake | Quoted | Status |
|---|---:|---:|---|
| 01a257bc, "2 PM 7000x" | $1.90 | 7,000x | 5 of 16 legs known |
| 01a257ba, "2 PM 7000x" | $1.00 | 7,000x | 5 of 16 legs known |
| Dec 10 12-pick All-In | $2.00 | 700x | legs unknown |
| Dec 8 Football All-In 12 | unknown | 700x | legs and stake unknown |

At least $4.90 of real stake has no recorded outcome. If all four lost, net on the recorded convention is -$22.31 or worse. Separately, the grade summary records "Blaine says every delivered slip was placed". If so, real-money results for every delivered slip outside Dec 8 to 11 are also absent from the dollar ledger, and "all-time real-money result" cannot be stated from the repo.

### 5.3 Slip metadata that contradicts the entries

- All six Dec 8 slip files say `placed_status: "NOT placed"`. Eight real entries reference them.
- `dabbleA_1350` and `dabbleB_1350` are `superseded: true` and `exclude_from_grading: true`. They carry four real entries and $6.00. They are missing from leg ledger A and from the autopsy's final-slip cohort. `dabbleA_1350` went 13 of 16, the best real-money result on record.
- Across 112 slip ids there are 14 different `placed_status` strings, and 5 slips with none.

### 5.4 Effect on the autopsy's headline numbers

| Autopsy figure | Audit result |
|---|---|
| Final 16-leg slips average 10.82 of 16 | Unchanged. No final-slip leg flipped |
| 16 of 16 once, 15 of 16 five times | Unchanged |
| Unique legs hit about 66% to 69% | One unique leg moves from win to loss: 637 of 962 becomes 636 of 962 (66.2% to 66.1%) in the CLA-088 table; the 16-leg subset stays 603 of 902 |
| Entered slips: 12 rows, -$17.41 | 12 rows confirmed on misses; -$18.31 on one convention; bracket to +$20.27; 4 more entries unrecorded |
| Three voids, nine unresolved | Four of the unresolved are confirmed absences and should be voids; Nov 30 `1058` moves to a paying tier on the standard table |

---

## 6. Hit rate, calibration and Brier with audited labels

No model is introduced by this brief, so there is nothing to fit. The table shows how much the label audit moves the standard scores, in chronological blocks, on the 962 graded unique legs of the CLA-088 table. Probabilities are the ones recorded on the slip before the games (market no-vig `q`, slip probability `p_est`, raw `model_p`).

### 6.1 By chronological block

| Block | Legs | Hit rate | `q` n | `q` mean | `q` hit | `q` Brier | `p_est` n | `p_est` mean | `p_est` hit | `p_est` Brier | `model_p` n | `model_p` mean | `model_p` hit | `model_p` Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 Oct 21 to Nov 6 | 303 | 60.1% | 4 | | | | 4 | | | | 289 | 67.6% | 59.9% | 0.2493 |
| E2 Nov 10 to 27 | 253 | 76.7% | 172 | 81.4% | 83.1% | 0.1275 | 157 | 83.1% | 84.1% | 0.1202 | 97 | 72.7% | 68.0% | 0.1915 |
| E3 Nov 28 to Dec 11 | 294 | 62.9% | 293 | 63.2% | 62.8% | 0.2292 | 230 | 65.3% | 62.2% | 0.2322 | 259 | 65.5% | 63.7% | 0.2325 |
| E4 Dec 16 to 25 | 112 | 67.9% | 96 | 55.7% | 67.7% | 0.2276 | 96 | 55.8% | 67.7% | 0.2284 | 108 | 60.9% | 68.5% | 0.2174 |

With the one corrected label (Keller, block E1): E1 hit rate 181 of 303 = 59.7% (was 60.1%), `model_p` hit 59.5%, `model_p` Brier 0.2510 (was 0.2493). Blocks E2, E3 and E4 do not change.

### 6.2 Market no-vig calibration, all blocks (565 legs)

| `q` band | Legs | Mean `q` | Hit rate | Brier |
|---|---:|---:|---:|---:|
| under 55% | 83 | 51.4% | 56.6% | 0.2472 |
| 55% to 65% | 193 | 59.9% | 63.2% | 0.2325 |
| 65% to 75% | 115 | 68.3% | 68.7% | 0.2110 |
| 75% to 85% | 102 | 78.8% | 78.4% | 0.1664 |
| 85% and up | 72 | 90.0% | 93.1% | 0.0635 |

The market number stays calibrated after the audit. Grading error does not explain any gap between predicted and realized hit rates. The slips lost because their legs were priced near 55% to 65% and hit at about that rate.

### 6.3 How well each block's labels are verified

| Label basis | Unique legs | Share | Blocks |
|---|---:|---:|---|
| Ledger grade, rechecked by independent regrade except football and first-quarter legs (two code paths, same ESPN file) | 556 | 57.8% | E1 (through Nov 2), E3, Dec 16 |
| One grade only (CLA-088 regrade from league and ESPN boxes; no ledger exists) | 353 | 36.7% | Nov 3 to 6, all of E2, Dec 17 |
| Dec 25 reconciliation (ESPN, not rechecked here) | 53 | 5.5% | E4 |

E2, the only stretch that worked, has no second record. Its grades come from code that reproduced the ledger on 662 of 662 legs elsewhere, so there is no specific reason to doubt them, but it is the block to regrade first once a ledger run is allowed.

---

## 7. Code defects found by reading

Line numbers refer to the working tree at 8:50 PM PT Dec 26 (`compute.py` last commit bcfaa9fe9, 1,308 lines; `grade_dabble.py` last commit ce71ad1d6, 1,301 lines; `grade_lib.py` 191 lines). None of these files was edited.

| # | Where | Defect | Observed impact so far |
|---|---|---|---|
| D1 | `research/live_tracker/compute.py:896` and `prop_state` | Whole-number line: tie is a More win and a Less loss | 0 legs (no whole-number line yet) |
| D2 | `compute.py:181-185`, `:967` | No void path. A player missing from a final box leaves the leg unknown, and the slip never settles unless it has more than 6 misses | No entered slip had such a leg; Dec 11 `1059` (held) did |
| D3 | `compute.py:967` and the ledger writer | Miss count frozen when the slip passes 6 misses | 1 row: 7 recorded, 9 final |
| D4 | `compute.py:938` | Every partial tier scaled by quoted multiple / 10,000; unverified against Dabble | 9 rows carry an estimated payout |
| D5 | `results_ledger.csv` hand rows | Dec 11 rows use the unscaled tier | $0.90 |
| D6 | `research/dabble_tracking/grade_dabble.py:1120-1126` | "Unresolved" never ages into void; slip stays at 16 active legs with no payout scenario | 4 legs, 3 slips |
| D7 | `backtest_gb151/grade_lib.py:14-31` | `load_box` accepts any box with players, with no completed check, and reads `/tmp/gb151_bt/evidence`, which is outside the repo | Not observed: all 290 repo boxes are completed |
| D8 | `grade_lib.py:191` | No start time means first scoreboard match wins | Not measured; 487 legs have no start time |
| D9 | All graders | One stat source (ESPN) | 1 unique leg flipped of 323 two-source NHL legs |
| D10 | Slip JSON | `placed_status` and `exclude_from_grading` contradict the entry register | 2 slips, 4 entries, $6.00 left out of the graded cohort |

---

## 8. Spec: shadow settlement audit

Purpose: a second, read-only pass that runs after the existing grader, writes its own rows, and changes nothing. It decides whether each leg label is trustworthy and whether each slip's dollar result is proven.

### 8.1 Checks, with exact definitions and thresholds

| Id | Check | Definition | Threshold or rule | Flag when failed |
|---|---|---|---|---|
| C1 | Final box | `header.competitions[0].status.type.completed` is true on the primary box | must be true | `BOX_NOT_FINAL`, result `UNRESOLVED` |
| C2 | Event day | Pacific date of box start equals slip `date` | exact | `EVENT_DATE_MISMATCH` |
| C3 | Start time | absolute difference between slip `start_utc` and box start | at most 20 minutes (largest seen on 523 legs) | `START_TIME_MISMATCH` |
| C4 | Identity | accent-folded letters-only name matches exactly one athlete in that event; team abbreviation agrees when the slip has one | one candidate | `IDENTITY_AMBIGUOUS`, result `UNRESOLVED` |
| C5 | Participation | `didNotPlay`, empty stat line, NBA minutes "0", NHL ice time "0:00", or absent from a completed box | any one | result `VOID` (`VOID_DNP` or `VOID_NOT_DRESSED`) |
| C6 | Push | stat equals line | exact | result `PUSH` |
| C7 | Stat definition | NHL shots from `S`; NHL points = goals + assists; NBA combos by sum; double-double from five categories; period legs need period stats | fixed map | `PERIOD_LEG` or `UNSUPPORTED_STAT`, result `UNRESOLVED` |
| C8 | Line field | grade on `line`; if `main_line` exists and differs, store both grades | | `ALT_LINE`; add `ALT_UNVERIFIED` when `app_alt_verified` is false |
| C9 | Second source | NHL: league API box, joined on Eastern date, team, first initial, surname, one-to-one. NBA: a second ESPN pull at least 12 hours after the first | compare stat | `source_status` = `AGREE`, `DIFF_SAME_SIDE`, `DIFF_FLIP`, or `SINGLE_SOURCE` |
| C10 | Knife edge | absolute (stat - line) equals 0.5 | for NHL shots on goal, a knife-edge leg needs C9 before its label is final | `KNIFE_EDGE_SINGLE_SOURCE` |
| C11 | Slip re-tier | active legs = 16 - voids - pushes; misses = final losses; tier from `data/dabble_payouts.json` at the active leg count | | `VOID_RETIER` |
| C12 | Ledger reconciliation | ledger misses equal final misses; ledger payout equals scaled payout within $0.006 | | `LEDGER_MISS_COUNT_DIFFERS`, `PAYOUT_CONVENTION_MISMATCH` |
| C13 | Entry coverage | every entry in `dabble_entries.json` has a ledger row, and its slip is not `exclude_from_grading` | | `ENTRY_WITHOUT_LEDGER_ROW`, `ENTERED_BUT_EXCLUDED` |
| C14 | App truth | Dabble's settled payout typed in from the app | absolute difference from the modeled payout | `payout_gap_usd` |

Label quality, used by every calibration fit downstream:

- **A**: two sources agree on the result (`AGREE` or `DIFF_SAME_SIDE`).
- **B**: one source, completed box, no flags.
- **C**: `UNRESOLVED`, `DIFF_FLIP`, or `KNIFE_EDGE_SINGLE_SOURCE` older than 24 hours. Excluded from hit-rate, calibration and Brier until resolved.

Timing: run once when the last game on the slip is final (provisional), again at start + 18 hours (league stat corrections and the second NBA pull). An `UNRESOLVED` leg whose game has been final for 24 hours and whose player is absent from both sources becomes `VOID_NOT_DRESSED`.

### 8.2 Pseudocode

```
for leg in slip.legs:                                  # slip has 16 legs at entry
    box  = primary_box(leg.event_id) or by_pt_date(leg.date, leg.player)
    if leg.period != full_game:           result = UNRESOLVED (PERIOD_LEG)
    elif box is None and event_has_box:   result = VOID (not dressed)
    elif box is None or not box.final:    result = UNRESOLVED
    elif box.dnp or box.minutes == 0:     result = VOID
    else:
        v = stat_value(box, leg.stat)                  # None is never zero
        result = PUSH if v == leg.line else WIN/LOSS by side
        v2 = second_source(leg)                        # league API or later pull
        source_status = compare(v, v2, leg.line, leg.side)
    flags += date, start, alt-line, knife-edge checks
    label_quality = A | B | C

active = 16 - voids - pushes
misses = losses
tier   = hedge_table[active][misses] (0 if absent)     # None while any leg is UNRESOLVED
payout_scaled   = stake * tier * quoted_multiple / hedge_table[active][0]
payout_unscaled = stake * min(tier, quoted_multiple)
compare with results_ledger row and with the typed-in Dabble amount
```

### 8.3 Shadow output schema

Two append-only JSONL files per slate under `data/shadow/dabble_settlement_audit/` (new directory; nothing reads it yet).

`legs_<YYYY-MM-DD>.jsonl`, one row per slip leg:

| Field | Type | Meaning |
|---|---|---|
| `audit_version` | string | `cla112-0.1` |
| `graded_at_utc` | string | time of this pass |
| `pass` | string | `provisional` or `t_plus_18h` |
| `slip_id`, `slip_date_pt`, `leg_number` | string, string, int | identity |
| `league`, `player`, `team`, `stat_norm`, `period`, `side` | string | leg as normalised |
| `line`, `main_line` | number, number or null | graded line and the main line if different |
| `event_id`, `event_start_utc`, `start_delta_min` | string, string, number | event mapping |
| `primary_source`, `primary_value`, `primary_minutes`, `primary_final` | string, number, string, bool | ESPN box |
| `secondary_source`, `secondary_value`, `secondary_result` | string, number, string | league API or later pull |
| `result` | string | `WIN`, `LOSS`, `PUSH`, `VOID`, `UNRESOLVED` |
| `result_reason` | string | for example `final_box_stat`, `explicit_dnp_or_zero_minutes`, `not_dressed_in_final_box` |
| `result_on_main_line` | string or null | only for alternate-line legs |
| `knife_edge` | bool | finished half a unit from the line |
| `source_status` | string | `AGREE`, `DIFF_SAME_SIDE`, `DIFF_FLIP`, `SINGLE_SOURCE` |
| `label_quality` | string | `A`, `B`, `C` |
| `flags` | array of string | from 8.1 |
| `ledger_result`, `ledger_actual`, `ledger_match` | string, number, bool | existing grader's row |
| `p_est`, `market_novig_p` | number | recorded before the game, for scoring |

`slips_<YYYY-MM-DD>.jsonl`, one row per slip (and per entry when entered):

| Field | Type | Meaning |
|---|---|---|
| `slip_id`, `slip_date_pt`, `entry_id` | string | `entry_id` null for paper slips |
| `stake_usd`, `quoted_multiple`, `mode` | number, number, string | from the entry register |
| `original_legs`, `active_legs`, `wins`, `losses`, `pushes`, `voids`, `unresolved` | int | |
| `misses_ledger`, `miss_count_match` | int, bool | against `results_ledger.csv` |
| `table_picks`, `tier_x_standard` | int, number | Dabble standard table at the active count |
| `payout_usd_scaled`, `payout_usd_unscaled`, `payout_usd_ledger` | number | modeled bracket and recorded figure |
| `payout_usd_dabble_actual`, `payout_gap_usd` | number or null | typed in from the app; null until then |
| `legs_verified_vs_screenshot` | string | for example `5/5`, `2/5` |
| `label_quality_counts` | object | counts of A, B, C |
| `flags` | array of string | from 8.1 |

### 8.4 Promotion criteria

The audit stays shadow-only until all of the following hold over one continuous window:

1. At least 14 slate days and at least 300 graded NBA or NHL legs, including at least 100 NHL shots-on-goal legs.
2. `ledger_match` is true on at least 99.5% of legs graded by both. (Today: 662 of 662. One mismatch in 300 passes; two does not.)
3. No leg is `UNRESOLVED` 24 hours after its game is final.
4. Second-source coverage of at least 95% of NHL legs and 90% of NBA legs; `DIFF_FLIP` on no more than 1.0% of two-source legs. (Today: 0.31% of unique NHL legs.)
5. Every real entry in the window has a ledger row, a final miss count, and a typed-in Dabble payout.
6. The payout convention is chosen from evidence: at least 5 settled entries with a partial payout, each matching one convention to the cent. Until then both figures are reported and neither is called profit or loss.
7. `--selftest` of the prototype prints `PASS` and its output on the Dec 8 to 11 slips reproduces the "Final misses" column in section 5.1.

After promotion, three production changes become eligible, each as its own reviewed ticket: `results_ledger.csv` rows written from the audited slip row (final misses, both payout figures, the app figure); a void path and a push branch in `compute.py`; calibration and autopsy code restricted to label quality A and B.

Rollback: if `ledger_match` falls below 99% on any 7-day stretch, or any `EVENT_DATE_MISMATCH` appears, the audit goes back to shadow and the ledger writer reverts to its current behaviour.

### 8.5 Prototype

`research/claude_architect/reports/CLA-112_scripts/cla112_settlement_audit.py` implements 8.1 to 8.3 for NBA and NHL: name and stat normalisation, Pacific-date conversion, leg grading with void, push and second-source logic, slip re-tiering and both payout figures. `--selftest` checks five facts from this report: the tie rule, the Keller disputed leg, the Nov 30 `1058` re-tier to 14 legs at 0.5x, the three payout totals in section 5.1 ($3.915 scaled, $42.50 unscaled, one mismatching row), and the accent fold. **It has not been run.** Usage once Python is available:

```
python3 cla112_settlement_audit.py --selftest
python3 cla112_settlement_audit.py --legs slip_legs.jsonl \
    --boxes box_nba.jsonl box_nhl.jsonl --alt nhlapi_dec.jsonl --out /tmp/cla112_shadow
```

It reads the JSONL extracts beside it, not the raw ESPN files; a production version needs the fetch step and the `graded_at_utc`, `pass` and ledger-comparison fields.

---

## 9. The one input only Blaine can supply

Dabble's settled amount for each of the 12 entries in section 5.1 (the app's entry history shows it), and whether the four entries in 5.2 paid anything. Three numbers would already settle the convention question: what the two "2 PM A legs" entries (3 misses at 500x) and the Dec 8 `B` 3:30 entry (4 misses at 500x) actually returned. If they returned $0.80, $0.40 and $0.30, the scaled convention is right and the 12 rows net -$18.31. If they returned $16.00, $8.00 and $6.00, the rows net +$20.27 and the "Dabble has only lost" reading is wrong.

---

## 10. Limits

- NFL and college football legs (123 slip rows, 40 ledger rows) were not regraded. The ledger's football grades are unaudited.
- Nov 3 to Nov 27 and Dec 17 have no leg ledger, so 353 unique legs carry a single grade.
- The two ESPN-based code paths read the same evidence file. Their agreement proves the arithmetic, the joins and the stat columns, not the file. Source independence comes only from the league API comparison (NHL) and the later snapshot (NBA), which cover 455 and 121 leg rows.
- The league API comparison covers 136 of the 140 ESPN NHL games on disk in the windows listed; games outside those dates were not compared.
- Which stat feed Dabble settles on is unknown. "League box is right" is an assumption.
- First-quarter legs, goalie saves legs and GB-151's backtest grades were not re-verified.
- The slip-to-screenshot match for real entries rests on at most 5 visible legs per entry.
- Dabble's payout rules for reduced-multiple slips were not looked up; web access is withheld in this runner. The two conventions in 5.1 are a bracket, not a ruling.
- The prototype script is unexecuted.

## 11. Files

- Report: `research/claude_architect/reports/cla-112_dabble_grading_and_settlement_audit_are_losses_real_or_gradi.md`
- Extracts, method notes, prototype: `research/claude_architect/reports/CLA-112_scripts/` (`README.md`, `slip_legs.jsonl`, `box_nba.jsonl`, `box_nhl.jsonl`, `nhlapi_dec.jsonl`, `ev_games.jsonl`, `regrade.jsonl`, `cla112_settlement_audit.py`)
