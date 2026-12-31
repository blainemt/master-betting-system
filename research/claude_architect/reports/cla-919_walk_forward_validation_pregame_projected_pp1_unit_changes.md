# CLA-919: Walk-Forward Validation, pass 4 — Pregame projected PP1 unit changes (NHL-05)

Claude Architect, Worker 6. Written 2026-12-30, 04:48–05:15 AM PT. Research only: nothing was placed, no RFQ was sent, no production file or daemon was touched, no SQLite database was opened, and no result for a game on or after Dec 27 was read.

Python was refused in this runner, so every number below came from inline `jq` programs. The Python in section 9 is a spec that has not been run.

## 1. Verdict

**Reject. Retire NHL-05 as a leg probability, a veto and a selector. Do not queue a pass 5 until the reopen conditions in section 10 are met.**

This pass added one slate that no earlier brief could use (Dec 12, 262 scored NO legs, page captured 14 to 23 hours before the games) and ran a per-date expanding walk-forward with the Kalshi mid as the baseline. The projected-change class made the forecast worse, on the new slate and overall.

| Use | Result in this pass | Decision |
|---|---|---|
| Class offset on the leg probability (NO points ceilings) | Walk-forward Brier 0.12738 against 0.12675 for the raw mid (1,491 test legs, 10 dates). Worse than a recalibrated mid at t = 2.5 | Reject |
| 90%+ ceilings | 0.06347 against 0.06342 for the mid (340 legs). The legs hit 93.2% against a 92.3% mid with no adjustment | Reject |
| New slate, Dec 12 | Mid 0.12195, class offsets 0.12302, ask 0.12560 | Reject |
| Veto on promoted or demoted players | Top-16 selection per slate: 150 of 160 with the veto, 149 of 160 without | Reject |
| "Demoted ceilings beat the price" (CLA-153 shadow tag) | Pooled 0.0 ± 4.1 points against the mid on 79 legs | Drop the tag |
| "PP1 member ceilings at 90c+ miss more" (CLA-153 shadow tag) | −1.2 ± 2.7 for members, +1.9 ± 1.4 for non-members. The gap is the 3+ rung, not the unit (section 5.3) | Drop as a unit tag; hand the rung fact to the rung table |
| Protected YES floors | No NHL `*PROT` leg exists in the tracked set; 40 standard YES legs | Not testable |
| Tail-total boosters | Games with a projected change: 9+ goals 17.2% against 18.9% without (66 games) | Reject |
| Dabble 16-leg slips | No graded Dabble NHL leg after Dec 11 on disk, so nothing new to test | Stands as CLA-338 left it |

About 125 cells were examined in this pass and none is promoted. No stake changes are proposed ($0 moved).

Two things limit the result:

- **Class labels for 12 of the 13 dates are inherited.** They come from the CLA-617 extract of the CLA-338 panel, whose own inputs are no longer on disk. I could not rebuild or audit them.
- **The stricter page-to-page label was built for Dec 12 only.** My attempt to decode the other capture days failed and pushed the box under its memory floor for about two minutes (section 12).

## 2. What this pass adds to the earlier six briefs

| Earlier brief | What it did | What pass 4 adds |
|---|---|---|
| CLA-153 | Box stand-in for the page, against the production forecast | The Dec 12 slate, which had no box score and so was outside every earlier sample |
| CLA-243, CLA-338 | Decoded pages; walk-forward on 6 test dates with class offsets (974 legs) | 10 test dates, 1,491 legs, logistic offsets refitted before every date, five arms, date-clustered t-statistics |
| CLA-432 | Placed-ticket post-mortem | A slate-level selection test (top 4, 8, 16 ceilings) with and without the class |
| CLA-617 | Kalshi and books do not reprice on the class | A forward check of the three CLA-153 shadow tags on a date they had not seen |
| All | Change measured against the last game's realised unit | A page-to-page change label on Dec 12, and a count of how often a real page change occurs |

## 3. Data and labels

### 3.1 Sources

| File | Content | Rows used |
|---|---|---|
| `CLA-617_scripts/j617.jsonl` | Tracked `KXNHLPTS` legs with CLA-338 class, last pregame mid, ask, production probability, result | 1,508 legs, 11 dates, Dec 3–17 |
| `CLA-617_scripts/live617.jsonl` | Dec 26 NO legs with class and pregame mid | 285 legs |
| `CLA-781_scripts/g781.jsonl` | Tracker universe: mid, ask, production probability, result | 280 Dec 12 legs (new); asks for Dec 26 |
| `data/raw/lineups/dailyfaceoff/2026-12-11`, `2026-12-09` | DailyFaceoff team pages, decoded here | 64 team pages |
| `data/raw/lineups/runs/*.json` | Capture start times (metadata only) | 5 run files |
| `CLA-617_scripts/g617.jsonl` | ESPN goals by game, filtered to dates before Dec 27 | 66 games |

Every NHL row in the tracker extract is a points leg (`KXNHLPTS`): 2,339 NO ceilings and 61 YES floors. There are no shots, goals, assists or `*PROT` NHL legs to test.

Dec 18 and Dec 21 hold 149 more tracked NO legs, but no page was captured between Dec 12 and Dec 22, so they have no class and were left out.

### 3.2 The new slate: Dec 12

- 13 games, 280 tracked legs (269 NO, 11 YES). Start times run from 10:00 AM to 7:00 PM PT. The `tip` field in `g781.jsonl` reads as Pacific wall-clock time stored as UTC; read as true UTC the games would start between 2 and 11 AM PT, which cannot be right.
- The page capture started at 7:43 PM PT on Dec 11 (`runs/2026-12-11.json`). Lead time to each game is 14.3 to 23.3 hours, so no page could contain a result.
- Decode: the CLA-243 `od` + `jq` inflater, run on the Dec 11 and Dec 9 folders. 66 gzip members, every length check passed, 32 team pages per day, exactly 5 PP1 listings per team.
- 17 of the 32 Dec 11 pages cite "Last Game" as their source, 2 say "Projected" and 13 name a beat writer. More than half of the "projection" is a copy of the previous game.
- Match: 274 of 280 legs matched a page listing on team prefix plus first initial and surname. Five players did not match because Kalshi truncates long names (for example `DETMBRANDSEGGNYGRD28`, `MTLJSLAFKOVSK20`).

### 3.3 Class label

The label follows CLA-338 so the dates can be pooled.

- `proj`: the player is listed in group `pp1` on the latest page captured before the slate day.
- `il`: the player was in his team's realised first unit last game. For the inherited dates this is CLA-338's field. For Dec 12 it is the realised unit at the player's most recent tracked game in which his team had a defined unit (267 legs: 157 from Dec 10, 39 from Dec 9, 4 from Dec 11, 67 from Dec 3–8), or the Dec 9 page when no tracked game exists (6 legs).
- `PROMOTED` = `proj` and not `il`. `DEMOTED` = `il` and not `proj`. `STAY` = both. `OFF` = neither. `UNK` = no page match or no last unit (8 legs on Dec 12, dropped).

Dec 12 NO legs by class: STAY 137, OFF 106, PROMOTED 12, DEMOTED 7.

### 3.4 The label is noisy, and a true page change is rare

Five of the 12 promoted legs on Dec 12 are Pittsburgh's first unit (Crosby, Malkin, Rakell, Karlsson, Rust). Both the Dec 9 and the Dec 11 page list them on PP1. They are "promoted" only because the Dec 10 box score's five highest power-play ice times left them out. That is the same box artifact CLA-432 described, and it means part of the inherited `PROMOTED` class on every date is not a lineup change at all.

Comparing the Dec 11 page with the Dec 9 page directly gives 7 changed legs out of 272 with both pages (2.6%): four players new on PP1, two removed. Six of the seven hit against an average mid of 0.83. That is the whole Dec 12 supply of the feature as the catalog defines it.

## 4. Walk-forward

### 4.1 Design

- NO points ceilings only, 13 slate dates (Dec 3–12, 16, 17, 26), 2,025 legs.
- Dates in order. The first three dates are training only. Before each later date, every arm is refitted on all earlier dates, then scored on that date. 10 test dates, 1,491 test legs.
- All arms are logistic in the log-odds of the last pregame mid, fitted by Newton steps. The intercept and slope are free; class weights carry a ridge penalty.

| Arm | Inputs | Penalty on class weights |
|---|---|---|
| Mid | raw mid, no fit | n/a |
| A | intercept + slope on the mid (recalibrated mid) | n/a |
| C | A + PROMOTED, DEMOTED, STAY indicators (OFF is the base) | 5 |
| U | same as C, almost unpenalised | 0.01 |
| P | A + page member indicator (`proj`) | 5 |
| I | A + last-unit indicator (`il`) | 5 |

The t-statistic is the mean per-date difference in summed squared error against the mid, divided by its standard error across the 10 test dates. Positive means the arm is worse than the mid.

### 4.2 Brier score by arm

| Arm | All (1,491) | Mid 90%+ (340) | Mid 85–90% (342) | Mid under 85% (809) | Dec 12 alone (262) | Dec 26 alone (285) |
|---|---:|---:|---:|---:|---:|---:|
| Mid | **0.12675** | 0.06342 | 0.08574 | **0.17070** | **0.12195** | 0.12175 |
| Ask | 0.12705 | **0.06330** | 0.08549 | 0.17141 | 0.12560 | **0.12069** |
| Production probability | 0.12673 | 0.06334 | **0.08518** | 0.17094 | 0.12343 | 0.12190 |
| A: recalibrated mid | 0.12689 | 0.06334 | 0.08566 | 0.17103 | 0.12273 | 0.12141 |
| C: class offsets | 0.12738 | 0.06347 | 0.08567 | 0.17187 | 0.12302 | 0.12137 |
| U: class offsets, unpenalised | 0.12784 | 0.06349 | 0.08580 | 0.17265 | 0.12306 | 0.12137 |
| P: member offset | 0.12730 | 0.06353 | 0.08556 | 0.17175 | 0.12306 | 0.12136 |
| I: last-unit offset | 0.12703 | 0.06348 | 0.08561 | 0.17125 | 0.12283 | 0.12142 |

| t against the mid (10 dates) | All | 90%+ | 85–90% | Under 85% |
|---|---:|---:|---:|---:|
| A | +0.45 | −0.24 | −0.60 | +0.60 |
| C | +1.41 | +0.15 | −0.30 | +1.56 |
| U | +1.90 | +0.18 | +0.17 | +2.01 |
| P | +1.24 | +0.33 | −0.79 | +1.38 |
| I | +0.72 | +0.17 | −0.88 | +0.83 |
| Ask | +0.42 | −0.31 | −1.76 | +0.55 |
| C against A (class alone) | **+2.50** | +0.81 | +0.03 | +2.32 |

- No arm beats the raw mid overall. Adding the class to a recalibrated mid makes it worse at t = 2.5.
- In the 90%+ band the five arms sit within 0.00011 of the mid. Nothing here moves a 90%+ leg.
- The production probability ties the mid (0.12673 against 0.12675).
- The class arm beat the mid on 4 of the 10 test dates (Dec 7, 8, 17, 26) and lost on 6 (Dec 6, 9, 10, 11, 12, 16).

### 4.3 Hit rate and calibration of the test legs

| Band | Legs | Hit | Mean mid | Hit minus mid |
|---|---:|---:|---:|---|
| All | 1,491 | 83.8% | 82.0% | +1.8 points |
| 90%+ | 340 | 93.2% | 92.3% | +0.9 points |
| 85–90% | 342 | 90.6% | 87.5% | +3.1 points |
| Under 85% | 809 | 77.0% | 75.3% | +1.7 points |
| Dec 12 | 262 | 84.7% | 81.3% | +3.5 ± 3.7 points (13 games) |
| Dec 12, 90%+ | 51 | 90.2% (46 of 51) | 92.0% | −1.8 points |

The raw mid runs a little low in every band except the Dec 12 90%+ cell, and the recalibrated mid (arm A) does not turn that into a reliably better score (t between −0.6 and +0.6 in every band).

### 4.4 Fold weights are stable and still earn nothing

Class-arm weights `[intercept, slope, PROMOTED, DEMOTED, STAY]`:

| Fold (test date) | Training legs | Weights |
|---|---:|---|
| Dec 6 | 534 | −0.49, 1.20, +0.27, −0.23, +0.27 |
| Dec 9 | 925 | −0.38, 1.11, +0.21, −0.02, +0.21 |
| Dec 12 | 1,238 | −0.23, 1.10, +0.12, −0.20, +0.08 |
| Dec 17 | 1,578 | −0.05, 1.05, +0.10, −0.11, −0.01 |
| Dec 26 | 1,740 | −0.06, 1.09, +0.16, −0.08, +0.02 |

The PROMOTED weight is positive in all 10 folds (0.10 to 0.27) and the DEMOTED weight is zero or negative in all 10. A reader of the fitted weights would call that a stable effect. Scored forward it loses. This is the same pattern CLA-904 found on NBA rebounds: a weight that keeps its sign in training is not evidence.

## 5. Bucket tables

Gap = hit rate minus mean mid, in points. The standard error is clustered by game.

### 5.1 All NO ceilings, 13 dates, by class

| Class | Legs | Games | Hit | Mid | Ask | Gap ± SE |
|---|---:|---:|---:|---:|---:|---:|
| OFF | 820 | 101 | 83.8% | 83.0% | 84.1% | +0.8 ± 1.4 |
| STAY | 1,033 | 101 | 82.3% | 81.1% | 81.9% | +1.2 ± 1.7 |
| PROMOTED | 93 | 46 | 86.0% | 81.7% | 82.5% | +4.3 ± 3.7 |
| DEMOTED | 79 | 45 | 84.8% | 84.8% | 85.6% | 0.0 ± 4.1 |

PROMOTED minus OFF is +3.5 ± 4.0 (t = 0.9). By halves it is +6.4 on Dec 3–9 and +1.1 on Dec 10–26. The sign is opposite to the "veto promoted ceilings" idea from CLA-153.

### 5.2 Class by price band

| Class | Band | Legs | Hit | Mid | Gap ± SE | Misses |
|---|---|---:|---:|---:|---:|---:|
| OFF | 90–96 | 281 | 94.3% | 92.1% | +2.2 ± 1.4 | 16 |
| OFF | 85–90 | 207 | 88.9% | 87.8% | +1.1 ± 2.4 | 23 |
| OFF | under 85 | 329 | 71.4% | 72.0% | −0.6 ± 2.5 | 94 |
| STAY | 90–96 | 141 | 90.1% | 92.2% | −2.1 ± 3.0 | 14 |
| STAY | 85–90 | 224 | 88.4% | 87.1% | +1.3 ± 2.5 | 26 |
| STAY | under 85 | 661 | 78.4% | 76.5% | +1.8 ± 2.0 | 143 |
| PROMOTED | 90–96 | 11 | 100% | 92.4% | +7.6 | 0 |
| PROMOTED | 85–90 | 21 | 85.7% | 87.3% | −1.6 ± 7.4 | 3 |
| PROMOTED | under 85 | 61 | 83.6% | 77.8% | +5.8 ± 5.0 | 10 |
| DEMOTED | 90–96 | 17 | 88.2% | 92.1% | −3.9 ± 8.0 | 2 |
| DEMOTED | 85–90 | 30 | 76.7% | 88.1% | −11.5 ± 8.4 | 7 |
| DEMOTED | under 85 | 32 | 90.6% | 77.7% | +12.9 ± 4.8 | 3 |

Bands are by mid. Ten legs have a mid of 96% or more (OFF 3, STAY 7); all ten hit. The DEMOTED row flips from −11.5 to +12.9 between neighbouring bands, which is what noise on 30 legs looks like.

### 5.3 The 90%+ band and the member tag

460 legs on 99 games: 93.0% hit against a 92.2% mid (+0.8 ± 1.4), 32 misses, mean ask 93.1c.

| Group at mid 90%+ | Legs | Hit | Mid | Gap ± SE |
|---|---:|---:|---:|---:|
| Page member (`proj`) | 159 | 91.2% | 92.4% | −1.2 ± 2.7 |
| Not a member | 301 | 94.0% | 92.1% | +1.9 ± 1.4 |
| Member, 3+ points ceiling | 135 | 89.6% | 92.5% | −2.9 |
| Member, 2+ points ceiling | 23 | 100% | 91.2% | +8.8 |
| Not a member, 2+ points ceiling | 301 | 94.0% | 92.1% | +1.9 |
| Member who then played on the unit | 117 | 91.5% | 92.4% | −0.9 |
| Member who did not | 23 | 91.3% | 92.4% | −1.1 |

- Members minus non-members is −3.1 ± 3.0 (t = −1.0).
- At 90%+ nearly every member leg is a 3+ ceiling and every non-member leg is a 2+ ceiling. The member tag is a rung label. Inside the member group, whether the player actually skated on the unit changes nothing (91.5% against 91.3%).
- By date the member gap is negative on 7 dates and positive on 6. Over the last four dates (Dec 12–26) members went 60 of 63 against 58.5 expected.
- On Dec 12 alone: members 17 of 19 (mid 91.9%), non-members 29 of 32 (mid 92.0%). No difference.

### 5.4 The three CLA-153 shadow tags on the unseen slate

| Tag | Dec 12 | 13 dates pooled | Outcome |
|---|---|---|---|
| Demoted ceilings beat the price | 7 of 7, mid 85.9% | 0.0 ± 4.1 on 79 legs | Not confirmed; drop |
| Promoted ceilings should be vetoed | 12 of 12, mid 82.3% | +4.3 ± 3.7 on 93 legs; 11 of 11 at 90%+ | Wrong sign; a veto removes winners |
| Member ceilings at 90c+ miss more | 17 of 19 against 29 of 32 | −3.1 ± 3.0, explained by rung | Drop as a unit tag |

## 6. Slate selection: does the class help pick the legs for a ticket?

For each of the 10 test dates, take the N NO ceilings with the highest score, one leg per player. Ties are broken by file order.

| Rule | Top 4: hits (slates with no miss) | Top 8 | Top 16 |
|---|---:|---:|---:|
| Highest mid | 36 of 40 (7 of 10) | 74 of 80 (5) | 149 of 160 (4) |
| Highest class-arm probability | 34 of 40 (5) | 73 of 80 (5) | 148 of 160 (3) |
| Highest mid, promoted and demoted players removed | 36 of 40 (7) | 75 of 80 (6) | 150 of 160 (5) |
| Highest mid, page members removed | 39 of 40 (9) | 77 of 80 (7) | 151 of 160 (5) |
| Highest mid, members only | 33 of 40 (5) | 71 of 80 (3) | 141 of 160 (2) |

- Ranking by the class model is worse than ranking by the mid at every size.
- Removing changed players adds one hit in 160 at top 16.
- Removing members adds 0.2 to 0.3 hits per slate (paired t across dates, worked by hand from the per-date counts: 1.15 at top 4, 1.4 at top 8, 1.0 at top 16). This is the rung effect from section 5.3 again: it removes the 3+ ceilings. It is a fourth look at a tag first seen in CLA-153 and it is not significant.
- Price: the non-member top 4 has a mean ask of 94.6c against 95.3c for the plain top 4, so a four-leg product of asks is 0.80 against 0.82. The multiplier difference is under 3%.
- For a 16-leg Dabble-style set built only from NHL ceilings, the plain mid ranking had no miss on 4 of 10 slates; the class rules change that by one slate at most.

## 7. Other leg families

**Protected YES floors.** No NHL `*PROT` leg exists in the tracked set. The 40 classed standard YES floors: page members 29 of 36 (80.6% against a 74.9% mid, +5.7 ± 5.8), non-members 2 of 4, one promoted leg. Nothing to act on.

**Right-tail breakouts.** A NO ceiling miss is the breakout. Changed players miss no more often than others at the 2+ rung (87.2% hit on 149 legs against 85.3% on 1,356) and went 9 of 9 at the 3+ rung.

**Tail-total boosters.** 66 games on 12 dates had both teams matched between the leg panel and the ESPN goal file.

| Game group | Games | Mean total goals | 7+ | 8+ | 9+ |
|---|---:|---:|---:|---:|---:|
| No projected change among tracked players | 37 | 6.14 | 40.5% | 24.3% | 18.9% |
| At least one | 29 | 6.55 | 55.2% | 27.6% | 17.2% |

The mean differs by +0.41 goals, about 0.6 standard errors if a game total has a spread near 2.3 goals (assumed, not measured here). By halves it is −0.06 then +1.02. The 9+ tail, which is what a NO Over 8.5 or 9.5 booster needs, is flat. Teams with a change scored 3.41 goals against 3.07 (34 and 98 team-games), with 5+ goals 32.4% against 19.4% (13.0 ± 9.0 points). No booster rule follows; these counts carry no closing total, so they are base rates only.

**Dabble.** The graded Dabble NHL legs on disk end on Dec 11 and CLA-338 already scored them by class. There is no new slate, so nothing was added.

**Page source on Dec 12.** Pages that copy the last game (171 NO legs) and pages sourced from a beat writer or marked projected (93 legs) show the same gaps within error. One of four cells reads +8.2 ± 3.6 (non-members on writer-sourced pages, 39 legs); on a slate where every class ran about 3 points over the mid that is not a finding.

## 8. Supply and power

- Changed (promoted or demoted) NO legs: 172 of 2,025 over 13 slates, about 13 a slate, on 163 of 1,781 player-slates (9.2%).
- At a 90%+ mid: 28 legs in 13 slates, 2.2 a slate.
- Under the page-to-page definition, Dec 12 supplied 7 legs at any price.
- The PROMOTED minus OFF gap has a standard error of 4.0 points on 13 slates. Reaching t = 3.0 on a true 3.5-point gap needs a standard error near 1.2, which is about 11 times the sample, roughly 150 slate dates.
- A 300-leg cell of changed players at 90%+ needs about 136 slates at the current supply.

Even a real effect of the size seen here could not clear the promotion bar this season, and the walk-forward says the effect is not there.

## 9. Feature definitions, thresholds and shadow output

These are logging definitions. None changes a probability, a pick or a stake.

### 9.1 Fields

| Field | Definition | As-of rule |
|---|---|---|
| `page_cap_utc` | start time of the capture run that produced the page | must be earlier than the game start |
| `page_lead_h` | game start minus `page_cap_utc`, hours | log; flag `STALE_PAGE` above 30 |
| `page_src` | `last_game`, `projected` or `writer`, from the page's source name | none |
| `pp1_now` | player listed in group `pp1` on that page | none |
| `pp1_prev_page` | same, on the previous captured page for that team (1 to 3 days earlier) | previous page must also predate the game |
| `pg_change` | `UP` if `pp1_now` and not `pp1_prev_page`; `DOWN` for the reverse; `SAME_ON`; `SAME_OFF`; `UNK` | none |
| `il_box` | in the realised first unit of the team's last game with 120+ power-play seconds | box score of an earlier game only |
| `chg_338` | CLA-338 class from `pp1_now` and `il_box` | kept only for continuity |
| `whole_unit_flip` | 4 or more of a team's 5 `pp1_now` players have `il_box` false | marks the Pittsburgh-type box artifact; such rows are not changes |

### 9.2 Prototype (Python, not run)

```python
def page_src(name: str) -> str:
    n = (name or "").lower()
    if n.startswith("last game"):
        return "last_game"
    if n.startswith("projected"):
        return "projected"
    return "writer"

def pg_change(now: bool | None, prev: bool | None) -> str:
    if now is None or prev is None:
        return "UNK"
    if now and not prev:
        return "UP"
    if prev and not now:
        return "DOWN"
    return "SAME_ON" if now else "SAME_OFF"

def shadow_row(leg, page, prev_page, il_box, game_start_utc):
    """leg: dict with ticker, side, mid, ask. page/prev_page: dict keyed by
    player key -> {"pp1": bool}, plus "cap_utc" and "source_name"."""
    if page is None or page["cap_utc"] >= game_start_utc:
        return None                      # never use a page captured after the start
    key = leg["player_key"]
    now = page["players"].get(key, {}).get("pp1")
    prev = None
    if prev_page is not None and prev_page["cap_utc"] < game_start_utc:
        prev = prev_page["players"].get(key, {}).get("pp1")
    lead_h = (game_start_utc - page["cap_utc"]) / 3600.0
    return {
        "ticker": leg["ticker"], "side": leg["side"],
        "mid": leg["mid"], "ask": leg["ask"],
        "page_cap_utc": page["cap_utc"], "page_lead_h": round(lead_h, 1),
        "page_src": page_src(page.get("source_name")),
        "pp1_now": now, "pp1_prev_page": prev,
        "pg_change": pg_change(now, prev),
        "il_box": il_box,
        "stale_page": lead_h > 30,
        "action": "LOG_ONLY", "applied": False, "stake_usd_change": 0,
    }
```

Player key: team prefix plus first initial plus surname, letters only, upper case, diacritics folded to ASCII; match a ticker's third segment with its digits removed. Expect about 2% of legs to fail on truncated names and log them as `UNK` (do not guess).

### 9.3 Shadow-output schema

One JSON line per leg per slate, written before the first game:

```
{slate_date, ticker, side, mid, ask, page_cap_utc, page_lead_h, page_src,
 pp1_now, pp1_prev_page, pg_change, il_box, chg_338, whole_unit_flip,
 stale_page, action: "LOG_ONLY", applied: false, stake_usd_change: 0}
```

Graded later with `hit` added. The pre-bet audit reads `stale_page` and `pg_change` as notes only; the post-mortem counts misses by `pg_change`.

## 10. Promotion criteria and reopen conditions

Nothing is promoted. The topic reopens only when all of these hold:

1. The capture job runs before games, not after. It still starts between 6:18 and 7:43 PM PT (Dec 11, 26, 28, 29), and the Dec 23 and Dec 27 runs wrote no rows. A capture near 1:00 PM PT and a second near 3:30 PM PT on each slate day would catch morning-skate changes, which no brief has yet been able to test.
2. At least 60 slate dates of such pages exist with `pg_change` logged.
3. The `UP` or `DOWN` cell holds 300 graded legs at a 90c+ ask.

A cell would then need all of: a gap of 3.0 game-clustered standard errors against the mid, the same sign in both halves, a walk-forward Brier better than the raw mid with a date-clustered t of 3.0 or more, and a top-16 selection gain that is positive on at least two thirds of slates. Blaine's sign-off comes after that, on single contracts first.

At 2.2 changed legs a slate at 90%+, condition 3 is more than a season away. My recommendation is to stop spending worker time on NHL-05 and leave only the log.

## 11. Multiple-testing ledger

| Family | Cells this pass | Best | Promoted |
|---|---:|---|---:|
| Walk-forward arms × bands (7 arms, 4 bands, plus two single dates) | 42 | ask at 85–90%, t = −1.76 | 0 |
| Class, band, rung and realised-unit buckets | 31 | OFF at 90–96, +2.2 ± 1.4 | 0 |
| Dec 12 forward cells | 11 | none | 0 |
| Selection rules × sizes | 12 | members removed at top 8, t = 1.4 | 0 |
| YES floors | 5 | none | 0 |
| Rung × changed, split halves | 15 | none | 0 |
| Totals and team goals | 8 | 5+ team goals, t = 1.45 | 0 |
| **Total** | **about 125** | | **0** |

Across the seven briefs on NHL-05 the count is now several hundred cells with no promotion.

## 12. Limits and one operational note

- **jq only.** Python was refused, so the section 9 code is unexecuted.
- **Inherited labels.** `chg`, `proj`, `il` and `inow` for Dec 3–17 and Dec 26 come from CLA-617's copy of the CLA-338 panel. The CLA-338 source files are gone, so I could not check them. The Dec 12 Pittsburgh case shows the label includes box artifacts.
- **Dec 12 last unit is approximate.** It uses the player's most recent tracked game with a defined unit, which is the team's previous game for most but not all players.
- **One baseline.** Everything is scored against the last pregame mid. The ask and the production probability are shown for reference.
- **Selection ties.** Many legs share a mid, and ties were broken by file order, not at random.
- **Totals test.** 66 of the tracked games matched on team code; the rest were dropped because some club codes differ between the two extracts. No closing total was joined.
- **Sealed data.** No game result from Dec 27 onward was read. The ESPN goal file contains three Dec 27 games and was filtered on date before use. Capture-run files for Dec 27–29 were read for start times and row counts only.

**Memory incident.** To build the page-to-page label for the other dates I started three page-decode jobs side by side at about 05:01 AM PT (11 capture folders in all). The watchdog log shows available memory at 3,820 MiB at 05:01:40, 1,845 MiB at 05:02:41 and 750 MiB at 05:03:42, under the 3 GiB floor in the standing orders. Two of the jobs ended with exit code 137 (killed); I stopped the third and deleted the three partial files. The log reads 2,586 MiB at 05:04:42 and 3,114 MiB at 05:05:42. Every watchdog line through 05:09:17 shows workers 2 to 8 present and `restarted=none`, so I found no sign that another lane was hit. The same log shows dips that were not mine (1,194 MiB at 04:45:11, before this session began, and 773 MiB at 05:06:46, after my jobs had ended), so the box was already running close to its floor. Separately, the watchdog log has no line between 05:11:53 (787 MiB available) and 05:28:54 (2,163 MiB), and one of my own file writes took 16 minutes over the same window, so the box appears to have stalled for about a quarter of an hour. That began some seven minutes after my jobs had ended; I do not know its cause and cannot rule out a link. The 05:28:54 line again shows workers 2 to 8 present and `restarted=none`. I did not retry, so the page-to-page label exists for Dec 12 only. The earlier single decode (two folders) finished normally; the inflater should be run one folder at a time, never in parallel, or sent to cloud compute.

## 13. Files

All under `research/claude_architect/reports/CLA-919_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `dfo_d11_d09.jsonl` | 66 | decoded DailyFaceoff pages, capture days Dec 11 and Dec 9 |
| `g_new.jsonl` | 724 | tracker NHL legs for Dec 12, 18, 21, 26 from `g781.jsonl` |
| `p_old.jsonl` | 1,793 | class panel for the 12 inherited dates |
| `p_d12.jsonl` | 280 | Dec 12 legs with page fields, last unit and class |
| `wf919.jsonl` | 1,501 | 10 fold-weight rows + 1,491 out-of-fold legs with every arm's probability |
| `README.md` | n/a | the jq programs |
