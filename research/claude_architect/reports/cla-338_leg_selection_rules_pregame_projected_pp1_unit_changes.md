# CLA-338: Leg-Selection Rules — Pregame projected PP1 unit changes (NHL-05)

Claude Architect, Worker 2. Written 2026-12-27, 4:29–5:15 PM PT. Research and specification only: nothing was placed, no RFQ was created or accepted, no production file was edited, no daemon was touched, no SQLite database was opened, nothing was committed. Results for Dec 27 games were not opened; tonight's legs appear only as ungraded examples.

All numbers were computed in this session with inline `jq` on JSON extracts. Python was refused by the runner, so the Python port in the scripts folder is unexecuted. Tags used below: **[M]** measured here, **[C]** carried from CLA-153, CLA-242 or CLA-243, **[P]** proposed by judgement without a hit-rate test.

## Executive summary

**A projected PP1 change is not a probability signal against the Kalshi mid. It is an exposure map, a rung-class table and a list of tempting rules to refuse.** Stake changes proposed: $0. Every rule below is a proposal for Blaine; none is live.

| Question | Answer | Evidence |
|---|---|---|
| Does the projected-change class improve the booked probability of a real leg? | **No.** Book the mid | Walk-forward, 974 test legs, 6 dates including Dec 26: Brier 0.1372 for the mid, 0.1382 with class offsets, 0.1378 with a member offset [M] |
| Do two points legs inside one projected PP1 unit behave as independent legs? | **No.** They move together | 1+ point indicators: phi 0.18 ± 0.03. 2+ points: 0.16 ± 0.02 (133 games) [M] |
| Is that dependence bad for a ticket? | **Only for opposite sides.** A floor on one unit member plus a ceiling on another hits 6% to 18% less often than the product of the two legs. Two same-side legs hit 3.5% to 15% more often | Joint-hit ratio 0.936 ± 0.009 (YES 1+ point with NO 2+ points); 1.035 ± 0.006 (two NO 2+ ceilings); same sign and size in both chronological halves [M] |
| Are goals legs and shots legs in one unit independent? | **Yes, near enough** | Goals phi 0.01 ± 0.02; shots 2+ phi 0.06 ± 0.02 [M] |
| Is a player the page drops from PP1 a safer ceiling? | **No.** He still scores like a unit member | 2+ points in 20.0% of 120 player-games against 5.0% for off-unit players; real NO legs at a 90c+ ask hit 17 of 22 [M] |
| Does a projected change move team goals or tail totals? | **No** | Teams with a changed projected five scored 3.41 ± 0.24 against 3.02 ± 0.14; 10+ goal games 5 of 51 against 7 of 51 [M] |
| Where does this bite today? | **Dabble, and the audit log.** Tonight's 28 Kalshi tickets hold 43 NHL legs, all team spreads and team totals. Kalshi lists no NHL `*PROT` player series | `data/real_bets/2026-12-27_*.json`; GB-145 series table [M] |

Three things to take away:

1. **Add one veto to the lint, in shadow: no opposite-side pair inside one projected PP1 unit** on points or assists. It is the only rule here with a large, stable, outcome-level effect.
2. **Use the class table in section 3.2 to pick the rung on Dabble**, where there is no price to lean on. For a PP1-touched player the first 90% ceiling is NO 3+ points, NO 2+ assists, NO 2+ goals, NO 5+ shots. Half of our Dabble NHL legs sat below those rungs and hit 65.6%.
3. **Do not build anything on the "change" itself.** Promotion, drop and vacancy classes are priced by the market, and each has 9 to 66 real legs. At 2 to 3 such legs a night they cannot reach a promotion test this season.

## 1. What to do

### 1.1 Rules the data supports

| ID | Rule | Status | Basis |
|---|---|---|---|
| PP-X-1 | No opposite-side pair (one YES, one NO) on points or assists inside one exposure group | Shadow veto; ready for a forward test | 3.6 [M] |
| PP-X-2 | Same-side pairs inside a group are allowed, at most two players per group per ticket, and count as one exposure | Log field | 3.6 [M]; the cap of two is [P] because only pairs were measured |
| PP-X-3 | Goals legs, shots legs and legs on opposing units count as separate exposures | Log field | 3.6 [M] |
| PP-V-1 | A projected drop is classed as a PP1 member for every ceiling screen | Shadow rule | 3.2, 3.3 [M] |
| PP-D-1 | Dabble: a ceiling ("less") leg must sit at or above the first tail rung for the player's class | Proposal for Blaine | 3.2, 3.8 [M] |
| PP-D-2 | Dabble: skip players whose projected status changed; switch to another player | Shadow rule | 3.5 [M] |
| PP-A-1..6 | Pre-bet and post-mortem fields | Log only | 4.3 |

### 1.2 Findings that change current practice

- **61 of 94 placed Kalshi tickets with NHL player legs (Dec 1–17) already carried two legs from one PP1 unit.** All 257 such pairs were same-side NO pairs, and they both hit 197 times against 188.4 expected from the asks. No ticket ever held an opposite-side pair. So the veto would have blocked nothing so far; it guards the case that appears once YES floors return to NHL. [M]
- **The production NHL model is least reliable on exactly the players this topic flags.** It is 14.4 ± 7.5 points low on 1+ point for projected drops and 7.1 ± 3.4 high on 3+ shots for projected promotions. Kalshi's mid shows no such gap. Dabble legs have no mid, so Dabble is where a changed role can hurt. [M]
- **Page age is not a quality signal.** Pages last edited more than 48 hours before capture named unit members as accurately as fresh ones (88.1% of 118 against 87.2% of 1,095). The "unconfirmed" tag stays informational. [M]
- **The post-fill counter `combo_prot` matches the text `PROT` anywhere in the market ticker** (`research/live_snipe/fast_parlay_placer.py:830`). Washington's Aliaksei and Ilya Protas have tickers such as `KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2`, so a leg on either would be counted as protected. The gate itself tests the series and is correct (`:189`, `:364`). CLA-242's `is_prot` field has the same fault on 18 legs. [M]

### 1.3 What the data does not support

- A probability shift for any class (3.4).
- A veto on NO ceilings for PP1 members at a 90c+ ask: 168 legs, 89.9% against a 92.8c ask, −2.9 ± 3.0 (3.3).
- A veto on projected drops as its own rule: 22 legs at 90c+, 17 hits. The gap is large (−14.6 ± 9.8) and the sample cannot carry it. PP-V-1 only stops the opposite mistake.
- Any use of projected changes for NHL tail totals, team totals or spreads (3.7).
- A freshness gate on page age (3.1).
- A floor veto for changed players on shots: 27 of 27 modelled-90% shots floors on changed players hit (3.5).

### 1.4 Decisions for Blaine

1. **Dabble rung rule (PP-D-1).** Yes or no to "NHL ceiling legs only at the first tail rung for the player's PP1 class". It would have kept 23 of 372 past NHL slip legs (all 23 hit, on three dates) and sent the other 349, which hit 69.1%, to other players or sports. Slips stay at 16 legs.
2. **Opposite-side pair veto (PP-X-1).** Yes or no to a forward paper test on outcomes. About 24 games with a pregame page reach the forward t of 3.0 (section 7).
3. **Capture schedule** (repeat of CLA-243 ticket 1). 233 of 248 usable pages were saved the night before. A late-morning and a pre-puck-drop capture are the only way this topic ever sees a morning-skate change.

## 2. Scope, data and method

NHL only; the topic has no counterpart in the other five core sports. No soccer, tennis or UFC data was touched.

| Source | Content | Size |
|---|---|---|
| `CLA-243_scripts/stage_b_asof.jsonl`, `stage_a_games.jsonl` | As-of unit state per team-game; ESPN box with power-play seconds, scores, closing total | 634 team-games, 317 games (Oct 28–Dec 11, Dec 16–17, Dec 26) |
| `CLA-243_scripts/dfo/dfo_*.jsonl` + `data/raw/lineups/runs/*.json` | Parsed DailyFaceoff pages and capture finish times | 21 capture days, 646 team pages |
| `CLA-153_scripts/kl153.jsonl` | Graded tracked `KXNHLPTS` legs, last pregame ask and bid | 2,136 legs; 1,284 with a pregame page (Dec 3–10) |
| `CLA-243_scripts/postmortem_nhl05_2026-12-26.jsonl` | Dec 26 tracked legs, graded from the box | 299 legs, 292 graded |
| `CLA-153_scripts/pj.jsonl` | Production v3 forecast per skater-game with outcome | 4,273 player-games with a page, 15 dates |
| `CLA-242_scripts/placed_nhl_parsed.jsonl` | Placed NHL player ticket-legs, Dec 1–22 | 1,055 joined legs on 94 tickets |
| `CLA-088_scripts/legs_u.jsonl`, `CLA-242_scripts/slip_in_dabble.jsonl` | Graded Dabble NHL legs with model probability | 394 legs with a PP1 call, 31 dates |
| `CLA-243_scripts/shadow_nhl05_2026-12-27.jsonl`, `legs_nhl05_2026-12-27.jsonl` | Tonight's feed and 108 annotated tracked legs | Ungraded |
| `data/real_bets/2026-12-27_*.json` | Tonight's placed tickets | 28 tickets, 2,085 legs, 43 NHL |

Method:

- **Pregame only.** A page counts when its capture run finished before the game's start and within 30 hours of it. 266 team-games qualify; 248 also have a realised last unit and a unit tonight. The build reproduces CLA-243's counts exactly (89 projected promotions on the unit, 37 of 120 dressed drops still on it; 1,284 legs in the Dec 3–10 panel).
- **Chronological.** Class labels are parameter-free rules. The one fitted test (3.4) learns offsets only from earlier dates. Pair statistics are shown for both chronological halves.
- **Errors** are clustered by game for legs and jackknifed by game for pair statistics. Hit rate, reference probability, Brier score and counts are given for every leg table.
- **Holdout.** Dec 27 legs are annotated and left ungraded.

Definitions used throughout (exact forms in 4.0):

- **Projected PP1**: players the page lists in group `pp1`, minus anyone it marks out or on injured reserve.
- **Last unit**: the five skaters with the most power-play seconds in the team's latest covered game.
- **Class**: `STAY` (in both), `PROMOTED` (page only), `DEMOTED` (last unit only), `OFF` (neither).
- **PP1-touched**: `STAY`, `PROMOTED` or `DEMOTED`.

## 3. Evidence

### 3.1 How good the pregame call is [M]

4,464 dressed skater rows in 248 team-games, Nov 25–Dec 26.

| Class | Rows | On tonight's unit | PP seconds | Share of team PP time |
|---|---:|---:|---:|---:|
| `STAY` | 1,094 | 88.7% | 194 | 68% |
| `PROMOTED` | 119 | 74.8% | 171 | 59% |
| `DEMOTED` | 120 | 30.8% | 117 | 40% |
| `OFF` | 3,131 | 4.6% | 35 | 12% |

- A team-game has about one changed player on average; 71 of 248 team-games (29%) project a different five from last game's.
- The drop call got sharper over the sample: 41.0% of projected drops stayed on the unit in the first half (78 rows, to Dec 3) and 11.9% in the second (42 rows).
- Page age does not matter: members listed on a page edited within 48 hours were on the unit 87.2% of the time (1,095); on an older page, 88.1% (118).

What a perfect call would be worth on real NO points legs (1,540 graded):

| Pregame call / what happened | Legs | Hit | Mid | Hit − mid |
|---|---:|---:|---:|---:|
| Off / off | 654 | 81.8% | 82.8% | −1.0 |
| Off / **on the unit** | 56 | 78.6% | 83.5% | −5.0 |
| On / **off the unit** | 141 | 85.8% | 81.7% | +4.2 |
| On / on | 689 | 81.6% | 81.4% | +0.2 |

A wrong call moves a NO leg by 4 to 5 points in the expected direction, and 197 of 1,540 legs (12.8%) had one. Averaged over all legs that is about 0.6 points. **That is the ceiling for this whole topic on Kalshi points legs, even with a perfect morning-skate feed.**

### 3.2 Base rates by class: where the first tail rung sits [M]

Hit rate of each leg with no other information, same 4,464 rows.

| Leg | `STAY` (1,094) | `PROMOTED` (119) | `DEMOTED` (120) | `OFF` (3,131) |
|---|---:|---:|---:|---:|
| NO 2+ points | 82.2% | 86.6% | 80.0% | **95.0%** |
| NO 3+ points | **95.1%** | **96.6%** | **96.7%** | 99.3% |
| NO 1+ assist | 61.2% | 62.2% | 64.2% | 80.9% |
| NO 2+ assists | **92.5%** | **94.1%** | **95.0%** | 98.2% |
| NO 1+ goal | 74.7% | 81.5% | 72.5% | 88.9% |
| NO 2+ goals | **95.8%** | **98.3%** | **95.0%** | 99.0% |
| NO 3+ shots | 62.7% | 73.1% | 74.2% | 84.4% |
| NO 4+ shots | 80.4% | 83.2% | 87.5% | **94.1%** |
| NO 5+ shots | **90.6%** | **95.0%** | **95.8%** | 98.3% |
| YES 1+ shot | 86.5% | 82.4% | 80.8% | 66.2% |
| YES 1+ point | 54.3% | 47.9% | 50.0% | 27.4% |

Bold marks the first rung at 90% or better.

- **A projected drop keeps a member's scoring profile.** 2+ points: 20.0% for `DEMOTED`, 17.8% for `STAY`, 5.0% for `OFF`. By half: 21.8% then 16.7% for `DEMOTED`, against 4.7% then 5.4% for `OFF`. He also keeps most of his ice time (1,038 seconds against 923 for `OFF`).
- **A projected promotion turns an extreme-tail rung into a mid rung.** NO 2+ points falls from 95.0% to 86.6% (difference 8.4 ± 3.2), stable at 86.3% and 87.0% in the two halves.
- **No class gives a 90% floor on points, assists or goals.** The only floor near 90% is 1+ shot for incumbents (86.5%). Among `OFF` players, defencemen are the safest goal ceiling: NO 1+ goal 93.9% (1,237 rows) against 85.6% for forwards (1,894).
- Blaine's Dec 26 rule keeps NO legs to extreme tail thresholds and off the low and mid rungs of active scorers. The table is that rule written out for NHL: the PP1 call says who the active scorers are.

### 3.3 Real Kalshi legs by class [M]

1,576 graded `KXNHLPTS` legs with a pregame page: 1,284 tracked (Dec 3–10) and 292 from Dec 26; 9 dates, 71 games. Ask and bid are the last pregame quote.

| Group | Legs | Hit | Mid | Hit − mid ± SE | Ask | Hit − ask ± SE | Brier (mid) | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All legs | 1,576 | 81.9% | 81.8% | +0.1 ± 1.3 | 83.1c | −1.1 ± 1.3 | 0.1379 | 0.1396 |
| NO, `STAY` | 764 | 82.2% | 81.4% | +0.8 ± 1.9 | 82.4c | −0.2 ± 1.9 | 0.1381 | 0.1385 |
| NO, `PROMOTED` | 66 | 83.3% | 81.4% | +1.9 ± 4.7 | 82.3c | +1.1 ± 4.7 | 0.1205 | 0.1208 |
| NO, `DEMOTED` | 60 | 80.0% | 84.4% | −4.4 ± 5.3 | 85.3c | −5.3 ± 5.3 | 0.1719 | 0.1728 |
| NO, `OFF` | 650 | 81.7% | 82.7% | −1.0 ± 1.7 | 84.0c | −2.3 ± 1.7 | 0.1360 | 0.1369 |

NO legs at a 90c+ ask:

| Group | Legs | Hit | Ask | Hit − ask ± SE | Mid | Hit − mid ± SE | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `OFF` | 298 | 92.6% | 92.7c | −0.0 ± 1.5 | 91.0% | +1.6 ± 1.5 | 0.0666 |
| `STAY` | 159 | 89.3% | 92.8c | −3.5 ± 3.1 | 91.2% | −1.9 ± 3.0 | 0.0947 |
| `DEMOTED` | 22 | 77.3% | 91.9c | −14.6 ± 9.8 | 90.8% | −13.5 ± 9.7 | 0.1912 |
| `PROMOTED` | 9 | 100% | 93.4c | +6.6 | 92.2% | +7.8 | 0.0063 |
| Projected members (`STAY` + `PROMOTED`) | 168 | 89.9% | 92.8c | −2.9 ± 3.0 | 91.3% | −1.4 ± 2.9 | 0.0900 |
| Not projected | 320 | 91.6% | 92.6c | −1.0 ± 1.5 | 91.0% | +0.5 ± 1.6 | 0.0752 |

By rung, against the mid:

| Rung, call | Legs | Hit | Mid | Hit − mid ± SE | Dec 26 alone |
|---|---:|---:|---:|---:|---|
| NO 2+, off-unit | 480 | 88.8% | 89.3% | −0.6 ± 1.7 | 93.7% vs 90.4% (79) |
| NO 2+, projected member | 627 | 81.7% | 79.4% | +2.3 ± 1.9 | 83.0% vs 80.0% (100) |
| NO 3+, projected member | 185 | 87.6% | 90.1% | −2.6 ± 2.8 | 97.2% vs 92.1% (36) |
| NO 1+, off-unit | 230 | 66.5% | 69.3% | −2.8 ± 3.3 | 69.7% vs 70.9% (66) |

- The mid is calibrated in every class with a usable sample. The ask runs about a cent high, as everywhere else in our data.
- **Projected drops at a 90c+ ask hit 17 of 22.** It agrees with the base-rate table: these players are not off-unit players. It is 1.5 standard errors and cannot be a rule alone.
- The member shortfall on NO 3+ (−4.4 on Dec 3–10) reversed on Dec 26 (+5.1). No rung veto.
- **Shadow lead:** YES 1+ point on projected incumbents hit 26 of 30 against a 74.7c ask (+11.9 ± 6.4; 21 of 24, then 5 of 6 on Dec 26). These are plain `KXNHLPTS` legs, so the standing `*PROT` rule bars them. Log only.
- Goals and assists legs with a pregame page number 17 in total. They cannot be tested.

### 3.4 Walk-forward: class offsets against the mid [M]

Dates in order. For each test date from the fourth on, a shrunk log-odds offset is learned from all earlier dates and added to the mid (zero until a class has 20 legs).

| Arm | All test legs (974, 6 dates) | Mid 90%+ (234) | Dec 26 alone (292) |
|---|---:|---:|---:|
| Mid | **0.1372** | **0.0711** | 0.1215 |
| Ask | 0.1397 | 0.0711 | **0.1204** |
| Mid + one global offset | 0.1375 | 0.0711 | 0.1217 |
| Mid + four class offsets | 0.1382 | 0.0716 | 0.1217 |
| Mid + member / non-member offset | 0.1378 | 0.0717 | 0.1216 |

- Class offsets are worse than the mid by 0.0009 ± 0.0008; the member offset by 0.0005 ± 0.0007.
- In the 90%+ band the legs hit 92.3% against a 92.4% mid.
- **Reject every class adjustment.** Third brief in a row with the same answer (CLA-153, CLA-243).

### 3.5 The production model by class: what Dabble leans on [M]

4,273 player-games with a pregame page, 15 dates; errors clustered by date.

| Event | Class | Rows | Modelled | Actual | Difference ± SE | Brier |
|---|---|---:|---:|---:|---:|---:|
| 1+ point | `STAY` | 1,042 | 50.8% | 54.5% | +3.8 ± 1.8 | 0.2411 |
| 1+ point | `PROMOTED` | 122 | 43.6% | 48.4% | +4.7 ± 4.4 | 0.2427 |
| 1+ point | `DEMOTED` | 125 | 39.2% | 53.6% | **+14.4 ± 7.5** | 0.2546 |
| 1+ point | `OFF` | 2,984 | 26.5% | 27.8% | +1.3 ± 1.2 | 0.1945 |
| 3+ shots | `PROMOTED` | 122 | 30.1% | 23.0% | **−7.1 ± 3.4** | 0.1780 |
| 3+ shots | `STAY` | 1,042 | 36.8% | 36.8% | −0.1 ± 2.1 | 0.2288 |
| 2+ shots | `STAY` | 1,042 | 60.8% | 64.4% | +3.6 ± 1.6 | 0.2235 |

Floors and ceilings at a modelled 90%+:

| Leg | Group | Rungs | Modelled | Hit | Difference ± SE |
|---|---|---:|---:|---:|---:|
| YES 1+ shot | `STAY` | 292 | 92.7% | 91.4% | −1.3 ± 2.2 |
| YES 1+ shot | `PROMOTED` + `DEMOTED` | 27 | 92% | 100% | 27 of 27 |
| YES 1+ shot | `OFF` | 20 | 91.9% | 85.0% | −6.9 ± 7.3 |
| NO 2+ points | projected member | 217 | 92.9% | 92.6% | −0.3 ± 2.2 |
| NO 3+ points | projected member | 1,110 | 96.3% | 95.6% | −0.7 ± 0.4 |
| NO 4+ shots | projected member | 224 | 93.3% | 88.8% | **−4.4 ± 2.3** |
| NO 4+ shots | not projected | 2,650 | 96.4% | 95.8% | −0.6 ± 0.5 |
| NO 5+ shots | projected member | 741 | 94.8% | 95.5% | +0.7 ± 0.9 |

- **The 90% shots floor is an incumbent's leg**: 292 of 339 such floors belong to `STAY` players, and they are calibrated.
- The model is weakest on changed players (worst Brier, largest bias). The Kalshi mid shows none of it (3.3).
- Model ceilings on members at NO 4+ shots run 4.4 points high. NO 5+ is fine. This matches the base-rate table: 4+ shots is not a tail for a unit member.

### 3.6 Dependence inside a unit [M]

Outcome pairs, 133 games with a pregame page (2,550 pairs inside projected units).

| Pair type | 1+ point | 2+ points | 1+ assist | 1+ goal | 2+ shots | 3+ shots |
|---|---:|---:|---:|---:|---:|---:|
| Both in projected unit | **0.18 ± 0.03** | **0.16 ± 0.02** | 0.07 ± 0.02 | 0.01 ± 0.02 | 0.06 ± 0.02 | 0.06 ± 0.02 |
| Both in last game's unit | 0.16 ± 0.03 | 0.16 ± 0.03 | 0.07 ± 0.02 | −0.00 ± 0.02 | 0.06 ± 0.02 | 0.05 ± 0.02 |
| Both on tonight's unit (hindsight) | 0.22 ± 0.03 | 0.17 ± 0.03 | 0.10 ± 0.02 | 0.03 ± 0.02 | 0.07 ± 0.02 | 0.08 ± 0.02 |
| Member + other teammate | 0.05 ± 0.02 | 0.05 ± 0.01 | 0.02 ± 0.01 | −0.00 ± 0.01 | 0.01 ± 0.01 | 0.02 ± 0.01 |
| Two non-member teammates | 0.11 ± 0.01 | 0.06 ± 0.01 | 0.07 ± 0.01 | 0.02 ± 0.01 | 0.01 ± 0.01 | 0.00 ± 0.01 |
| Opposing units | −0.04 ± 0.03 | −0.04 ± 0.03 | −0.01 ± 0.02 | −0.03 ± 0.02 | 0.00 ± 0.02 | −0.02 ± 0.02 |

Values are phi (correlation of two yes/no outcomes).

- The projected unit and last game's unit define the group equally well. The rule uses their union.
- Two non-member teammates also co-score (0.11 on 1+ point): linemates at even strength. That is outside this topic; the same page lists the lines, so it is a cheap follow-up.

What matters for a ticket is the joint hit rate against the product of the two legs:

| Leg A | Leg B (other unit member) | Joint hit | Product | Ratio ± SE | First half | Second half |
|---|---|---:|---:|---:|---:|---:|
| NO 2+ points | NO 2+ points | 70.3% | 67.9% | **1.035 ± 0.006** | 1.029 | 1.041 |
| NO 3+ points | NO 3+ points | 90.8% | 90.3% | 1.006 ± 0.002 | | |
| NO 1+ assist | NO 1+ assist | 39.1% | 37.4% | 1.047 ± 0.014 | | |
| NO 1+ goal | NO 1+ goal | 56.7% | 56.6% | 1.001 ± 0.007 | 1.004 | 0.996 |
| NO 1+ goal | NO 2+ points | 63.9% | 62.0% | 1.031 ± 0.006 | | |
| NO 3+ shots | NO 3+ shots | 42.3% | 40.9% | 1.034 ± 0.013 | | |
| YES 1+ point | YES 1+ point | 33.6% | 29.2% | **1.150 ± 0.029** | 1.152 | 1.140 |
| YES 2+ shots | YES 2+ shots | 40.8% | 39.5% | 1.031 ± 0.014 | | |
| **YES 1+ point** | **NO 2+ points** | 41.7% | 44.5% | **0.936 ± 0.009** | 0.946 | 0.928 |
| **YES 1+ point** | **NO 1+ point** | 20.5% | 24.8% | **0.823 ± 0.029** | | |
| **YES 1+ point** | **NO 1+ assist** | 29.5% | 33.0% | **0.895 ± 0.017** | 0.891 | 0.903 |
| YES 1+ point | NO 1+ goal | 38.1% | 40.6% | 0.937 ± 0.012 | | |
| YES 2+ shots | NO 2+ points | 51.0% | 51.8% | 0.983 ± 0.007 | | |
| YES 2+ shots | NO 3+ shots | 39.0% | 40.2% | 0.969 ± 0.011 | | |

The same pairs in the other groups: a member with a non-member teammate, 0.974 to 1.067, the same direction at a third of the size or less; opposing units, 0.966 to 1.040, every one within two standard errors of 1.

- **Same side helps the ticket.** Two NO 2+ ceilings in one unit both hit 70.3% of the time, above the 67.9% two independent legs would give. Their combined failure chance (29.7%) is lower than for two independent ceilings (32.1%).
- **Opposite sides hurt.** A points floor on one member with a points or assist ceiling on another loses 6% to 18% of the pair's joint hit rate. The effect is 7 standard errors on the main pair and the same in both halves.
- Real tickets agree on the same-side case: 257 same-unit NO pairs on 61 placed tickets both hit 197 times against 188.4 expected from the asks (ratio 1.046); both missed 7 times against 6.4.
- Dabble slips held 26 same-unit pairs: 10 both hit, 4 both missed, 12 split. Too few to read.

### 3.7 Team totals and tail totals [M]

| Projected five vs last game's | Team-games | Goals ± SE | 2+ goals | 4+ goals | Team PP seconds |
|---|---:|---:|---:|---:|---:|
| Same five | 167 | 3.02 ± 0.14 | 79.0% | 32.9% | 281 |
| At least one change | 64 | 3.41 ± 0.24 | 85.9% | 42.2% | 246 |
| Open PP1 slot (listed player out) | 2 | 5.5 | 2 of 2 | 2 of 2 | 373 |

| Changed players in the game (both teams) | Games | Total goals ± SE | Total − closing line ± SE | 10+ goals |
|---|---:|---:|---:|---:|
| 0 | 51 | 6.06 ± 0.38 | −0.21 ± 0.37 | 7 |
| 1–2 | 30 | 6.17 ± 0.43 | +0.03 ± 0.44 | 2 |
| 3 or more | 21 | 6.76 ± 0.47 | +0.50 ± 0.48 | 3 |

- No effect on team goals (difference +0.39 ± 0.28), on the closing-line residual, or on the 10-goal tail. **No booster or team-total rule.**
- Side note for the booster owner: 12 of these 102 games and 29 of all 317 covered games (9.1%) reached 10 goals. I did not audit the ESPN score field against a second source; compare with CLA-084 before relying on it.

### 3.8 Dabble legs [M]

394 graded NHL slip legs with a PP1 call (190 from a pregame page, 204 from the carried-forward unit), 31 dates.

| Call | Stat, side, line | Legs | Hit |
|---|---|---:|---:|
| PP1 | points less 1.5 | 32 | 59.4% |
| PP1 | points more 0.5 | 47 | 68.1% |
| PP1 | shots less 2.5 | 40 | 52.5% |
| PP1 | shots more 1.5 | 16 | 56.3% |
| PP1 | assists less 0.5 | 28 | 82.1% |
| PP1 | assists more 0.5 | 13 | 69.2% |
| PP1 | goals less 0.5 | 5 | 100% |
| Off | goals less 0.5 | 30 | **96.7%** |
| Off | assists less 0.5 | 101 | 78.2% |
| Off | shots less 2.5 | 14 | 85.7% |
| Off | shots less 1.5 | 14 | 64.3% |
| Off | points less 0.5 | 25 | 52.0% |

| Legs inside 16-leg slips | Legs | Hit | Mean model probability |
|---|---:|---:|---:|
| On a PP1 player | 186 | 65.6% | 63.0% |
| On an off-unit player | 186 | 76.3% | 75.3% |

- **The model was calibrated on these legs; the legs were just weak.** Half of our NHL slip legs were on PP1 players at rungs the class table calls mid rungs, with a mean model probability of 63%.
- Only one cell reached 90%: goals less 0.5 on off-unit players (29 of 30; defencemen 21 of 21, forwards 8 of 9, mean model probability 91.7%). Every other cell sits below the first tail rung for its class in 3.2, and none reached 86%.
- Legs on changed players: 19, 12 hit. Too few to read.

### 3.9 Protected floors and right-tail breakouts

- **Protected star floors.** The GB-145 series table lists `KXNHLPTS`, `KXNHLGOAL`, `KXNHLAST`, `KXNHLF10G`, `KXNHLFIRSTGOAL` and game-level series; none is a `*PROT` series. No NHL YES player prop can go on a Kalshi ticket today. The spec in 4.1 is for the day one lists. [M]
- **Right-tail breakouts.** A projected promotion is the pregame form of a role-up. Its right tail is real against the base rate (2+ points 13.4% against 5.0%) and already in the price (NO legs +1.9 ± 4.7 against the mid). The right use is to refuse the extreme-tail classification, not to bet it. [M]

## 4. The rules

Everything here is shadow or a proposal. Protected Picks stays on for every Kalshi ticket; every YES player prop is on a `*PROT` series; Dabble slips have exactly 16 legs; no NCAAB on live Kalshi tickets. Nothing below loosens any of that.

### 4.0 Feature definitions

| Field | Definition |
|---|---|
| `proj_pp1` | player listed in page group `pp1` and not marked `out` or `ir`, on the latest capture whose run finished before the game's scheduled start; with no such page, membership of the last unit |
| `in_last_unit` | top five by power-play seconds in the team's latest covered game with 120+ team PP seconds |
| `pp1_call` | `ON` (`STAY`), `CHANGED_UP` (`PROMOTED`), `CHANGED_DOWN` (`DEMOTED`), `OFF`, `UNKNOWN` (no row, ambiguous name, no unit history) |
| `touched` | `proj_pp1` or `in_last_unit` |
| `confirmed` | unit source is the page, and the row carries neither `PP1_PROJECTION_PAGE_OLD` nor `PP1_DFO_INJURY_TAG` |
| `exposure_group` | `nhl:pp1:<slate_date>:<team>` when `touched`, else null |
| `linked_stat` | market is points or assists. Goals and shots are not linked |
| `first_tail_rung` | lowest NO rung with a 90%+ base rate for the class (below) |

| `first_tail_rung` | Points | Assists | Goals | Shots |
|---|---|---|---|---|
| Touched (`ON`, `CHANGED_UP`, `CHANGED_DOWN`) | NO 3+ | NO 2+ | NO 2+ | NO 5+ |
| `OFF` | NO 2+ | NO 2+ | NO 2+ (NO 1+ for defencemen) | NO 4+ |
| `UNKNOWN` | treat as touched | | | |

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Booked probability.** `p_book` = mid of a pregame quote under 5c wide (existing rule). `p_shift` = 0 for every PP1 class.

**Inclusion**

| ID | Rule | Threshold | Level |
|---|---|---|---|
| PP-IN-1 | PP1 class never qualifies a leg | Price, `*PROT` and the existing gates decide | — |
| PP-IN-2 | YES player floor (when an NHL `*PROT` series exists) | Blaine's requested floor on the mid; shots floors at 90% are in practice `ON` players | Standing + log |
| PP-IN-3 | YES points or assists floor on a player who is not `ON` and `confirmed` | Tagged `FLOOR_NEEDS_CONFIRMED_INCUMBENT` | Shadow veto [P]. Being off the unit costs about 14 points of 1+ point (55.9% on, 41.9% off, for `STAY`). Evidence so far on shots floors runs the other way (27 of 27) |
| PP-IN-4 | NO ceiling: rung must be at or above `first_tail_rung` for the class | Table in 4.0 | Shadow; the mid still decides the probability |
| PP-IN-5 | `UNKNOWN` call | Treated as touched for ceilings; no leg dropped for a missing page | Log |

**Vetoes**

| ID | Code | Trigger | Level |
|---|---|---|---|
| PP-V-0 | `YES_PLAYER_PROP_NOT_PROT` | YES player prop off a `*PROT` series (test the series, not the ticker) | Standing order |
| PP-V-1 | `DROP_IS_NOT_A_SAFER_CEILING` | NO leg on `CHANGED_DOWN`: class him as touched; never count him as `OFF` | Shadow |
| PP-V-2 | `ROLE_RISING_CEILING` | NO leg on `CHANGED_UP`: the `OFF` rung table no longer applies | Shadow |
| PP-X-1 | `OPPOSITE_SIDE_UNIT_PAIR` | One YES and one NO linked leg on different players in one exposure group | Shadow veto |
| — | None for totals, team totals or spreads | | 3.7 |

**Exposure caps and independence**

| ID | Rule | Value | Basis |
|---|---|---|---|
| PP-X-2 | Different players with linked legs per exposure group per ticket | At most 2, same side | Pairs measured; triples were not [P] |
| PP-X-3 | A group's linked legs count as one exposure | `effective_exposures` = legs − (linked legs in groups − groups) | 3.6 |
| PP-X-4 | Across a wave, two linked legs from one group count as copies of each other | Apply the live copy cap (CLA-269 found one copy per leg beat four) | [C] + 3.6 |
| PP-X-5 | Goals legs, shots legs, opposing units, different games | Separate exposures | 3.6 |
| PP-X-6 | Same-player rung stack on a linked stat | Tagged `SAME_PLAYER_RUNG_STACK`; existing rules decide | Standing practice |

**Rung switch.** When a ceiling rung is at its exposure cap, replace the leg with a different player: first choice a player outside every exposure group already on the ticket, second choice a same-side teammate in the group while it holds fewer than two players. Never a tighter rung on the same player. The class table shows why: for a unit member, NO 2+ points has an 82.2% base rate against 95.1% for NO 3+.

**By ladder.** The pair ratios are multipliers on a ticket's win chance, so they cost the same share of a 100x ticket as of a 1000x ticket. The data gives no reason to vary the caps by ladder.

| Ladder | Linked players per group | Opposite-side pairs | Legs on changed players | PP1 action on team-total, total, spread legs |
|---|---|---|---|---|
| 100x | ≤ 2, same side | 0 | allowed, tagged | none |
| 250x | ≤ 2, same side | 0 | allowed, tagged | none |
| 500x | ≤ 2, same side | 0 | allowed, tagged | none |
| 1000x | ≤ 2, same side | 0 | allowed, tagged | none |

**Multiplier efficiency.** Two same-side NO 2+ ceilings in one unit are worth 3.5% more than the product of their prices. If the RFQ quote for the pair is cut by more than about 3.4% for being same-game, two legs from different games are the better buy. An opposite-side pair would need a quote 6.8% above the product to break even; refuse it. This is a check on a quote someone else requested; research workers send no RFQs.

### 4.2 Dabble 16-leg slips

Slips are always exactly 16 legs. A rule that removes a leg names its replacement type; it never shortens the slip.

| ID | Rule | Threshold | Level |
|---|---|---|---|
| PP-D-1 | Ceiling ("less") legs only at or above `first_tail_rung` for the class | Dabble line ≥ rung − 0.5: touched players need points 2.5, assists 1.5, goals 1.5, shots 4.5; `OFF` players need points 1.5, assists 1.5, shots 3.5, and goals 0.5 for a defenceman or for a forward with model probability ≥ 0.90 (else goals 1.5) | Proposal; the forward exception is [P] |
| PP-D-2 | No leg on a `CHANGED_UP` or `CHANGED_DOWN` player | Switch player | Shadow |
| PP-D-3 | Floor ("more") legs | Only "more 0.5 shots" on an `ON` player with model probability ≥ 0.90. Points and assists floors never reach 90% for any class | Proposal |
| PP-D-4 | No opposite-side linked pair inside an exposure group | 0 | Shadow veto |
| PP-D-5 | Different players with linked legs per exposure group | At most 2, same side | [P] |
| PP-D-6 | Wait for the pregame page | On NHL slates, finalize after the roughly 2:30 PM PT goalie and injury check and re-read the page; if a leg's player changed class, switch player | Standing order + log |
| PP-D-7 | `UNKNOWN` call | Treat as touched | Log |

Replay of PP-D-1 and PP-D-3 on the 372 graded NHL legs that sat in 16-leg slips [M]:

| Rule result | Legs | Hit | Dates |
|---|---:|---:|---:|
| Pass (all off-unit goals less 0.5: 18 defencemen, 5 forwards) | 23 | 100% (23 of 23) | 3 |
| Fail | 349 | 69.1% (241 of 349) | 30 |
| Fail, slips to Nov 24 | 116 | 72.4% | 14 |
| Fail, slips from Nov 25 | 233 | 67.4% | 16 |

The failing side is the solid number: 349 legs at 69.1%, the same in both halves. The passing side is 23 legs on three November dates, all classed from the carried-forward unit, so it shows the rule is not absurd and nothing more. The thresholds come from player-game base rates, not from these legs, but the dates overlap. This is a consistency check and not a forward test.

### 4.3 Pre-bet audit and post-mortem

| ID | Field or check | Reads |
|---|---|---|
| PP-A-1 | Per leg: `pp1_call`, `confirmed`, `realized_fresh`, `exposure_group`, `linked_stat`, rule codes | Stage R leg row |
| PP-A-2 | Per ticket: `groups`, `same_side_unit_pairs`, `opposite_side_unit_pairs`, `max_players_in_unit`, `effective_exposures`, `dabble_16_ok` | Stage R ticket row |
| PP-A-3 | `*PROT` test on the series prefix only | Fix the `combo_prot` counter; a Protas leg must not count as protected |
| PP-A-4 | Snapshot the page capture time and `updatedAt` beside the pre-bet receipt | Immutable record of what was known |
| PP-A-5 | Post-mortem class per NHL player leg: `UNIT_AS_CALLED`, `SURPRISE_ON_UNIT`, `SURPRISE_OFF_UNIT`, `NO_PP_TIME` (team PP under 120 seconds) | Next-day box |
| PP-A-6 | Two-sided counterfactual for a missed linked leg: did a unit-mate's opposite-side leg hit? | Same row |

Expected rates for PP-A-5 on NO points legs: 12.8% of legs carry a surprise; surprise-on legs hit 5.0 points under the mid, surprise-off legs 4.2 over (3.1).

## 5. Worked examples

No Dec 27 result was opened. Examples show annotations only.

### 5.1 Tonight's pregame state [C]

Feed: `shadow_nhl05_2026-12-27.jsonl`, page captured 6:20 PM PT on Dec 26, before all seven games.

| Team | Realised unit | Page age | Projected changes | Reading |
|---|---|---|---|---|
| BOS, MTL, NJD, NYI | from Dec 26 (fresh) | 2 h | none | `ON` calls confirmed |
| ANA, STL | 3 games old | 7 h, 0 h | none | confirmed by page, realised unit stale |
| EDM | 2 games old | 0 h | Brazeau up, Kapanen down | one change |
| NYR | 3 games old | 9 h | Tarasenko down | one drop |
| CBJ | fresh | 79 h | Del Bel Belluz up, Nichushkin down | page old |
| OTT | 4 games old | 9 h | Burakovsky, Greig up; Cozens, Halliday down | two changes vs a stale unit |
| COL | 2 games old | 130 h | MacKinnon, Kadri up; Lehkonen, Nelson down | stars returning to a stale unit; page old |
| DAL | 6 games old | 97 h | Benn, Hryckowian up; Robertson, Rantanen down | page old; unit-mate out |
| PHI | 3 games old | 107 h | Konecny, Foerster up; Michkov, Sanheim down | page old |
| CHI | 3 games old | 7 h | Bertuzzi up; Frondell, Greene down; Kane listed on PP1 and out | open slot |

Most of tonight's "changes" are measured against a unit two to six games old, because ESPN summaries are missing for Dec 12–15 and Dec 18–22.

### 5.2 Tonight's real tickets [M]

The 28 placed tickets hold 7 distinct NHL legs, none on a player:

| Leg | Tickets | Ask | PP1 state of the team | Rule outcome |
|---|---:|---:|---|---|
| `KXNHLTEAMTOTAL-26DEC27BOSNJ-NJ2` YES | 4 | 90c | NJD: fresh, no change | none |
| `KXNHLTEAMTOTAL-26DEC27COLANA-COL2` YES | 4 | 91c | COL: two projected promotions vs a stale unit, page 130 h old | none; teams with a changed five scored 2+ in 85.9% of 64 team-games against 79.0% of 167 |
| `KXNHLSPREAD-…-NYI3` NO | 14 | 90c | NYI fresh; OTT two changes | none |
| `KXNHLSPREAD-…-MTL3` NO | 6 | 85c | MTL fresh; DAL page old | none |
| `KXNHLSPREAD-…-BOS3`, `-ANA3`, `-CBJ3` NO | 5 each | 87–89c | as above | none |

The PP1 feed changes nothing on tonight's tickets. That is the correct output: the topic has no rule for game-level legs (3.7).

### 5.3 Four example tickets through the lint [M]

Built from tonight's 108 tracked `KXNHLPTS` legs to exercise each rule. These are illustrations; nothing was placed and under the standing rules the player NO legs would also need to pass the extreme-tail rule. Output: `CLA-338_scripts/out_rules_2026-12-27.jsonl`.

| Ticket | Legs | Lint result |
|---|---|---|
| `EX_100X_CLEAN` | NO 3+ L. Hughes (NJD, `ON`), NO 3+ Schaefer (NYI, `ON`), NO 2+ Ekholm (EDM, `OFF`), NO 2+ Poehling (ANA, `OFF`), NJ team total 2+ YES | No rule fires. Two exposure groups with one player each; 5 effective exposures. Every rung is at its class's first tail rung |
| `EX_250X_UNIT_PAIR` | NO 3+ L. Hughes + NO 3+ Hischier (both NJD, `ON`), NO 2+ Tarasenko (NYR, `CHANGED_DOWN`), NO 2+ Greig (OTT, `CHANGED_UP`), NO 3+ Johnston (DAL, page old) | Allowed. One same-side pair, counted once: 4 effective exposures from 5 legs. Tags: `DROP_IS_NOT_A_SAFER_CEILING` on Tarasenko, `ROLE_RISING_CEILING` on Greig, `PP1_UNCONFIRMED` on Johnston. Under PP-IN-4 the Tarasenko and Greig legs are below the touched rung (NO 3+), so both would be switched |
| `EX_500X_CONFLICT` | YES 1+ J. Hughes, NO 3+ L. Hughes, NO 3+ and NO 2+ Hischier (NJD); YES 1+ McDavid, NO 3+ Bouchard, NO 3+ Draisaitl (EDM) | `YES_PLAYER_PROP_NOT_PROT` (standing block), `OPPOSITE_SIDE_UNIT_PAIR` (5 leg pairs, 4 pairs of teammates), `UNIT_CAP_EXCEEDED` (3 players in each group), `SAME_PLAYER_RUNG_STACK`. 7 legs, 2 effective exposures |
| `EX_DABBLE_SHORT` | 15 legs, two of them BOS unit members | `DABBLE_NOT_16` (standing block) |

Tarasenko is the live case for PP-V-1. His NO 2+ points leg is quoted 91c bid, 97c ask, the price of an off-unit player. The page drops him from the Rangers' first unit, but he was in it last game. Players in that position scored 2+ points 20.0% of the time.

### 5.4 Rung switch [P]

Suppose NO 3+ points on Nico Hischier (90c bid, 94c ask) is at its exposure cap.

- **Do not** move to his NO 2+ rung (75c bid, 78c ask). For a unit member that rung has an 82.2% base rate against 95.1%.
- **Do** switch to another player at his own first tail rung: Matthew Schaefer NO 3+ (NYI, a different group), or Luke Hughes NO 3+ (same group, same side, group then holds two players).

### 5.5 A four-ticket wave in dollars [M + P]

Four tickets at $2.50 each: 100x, 250x, 500x, 1000x; $10.00 staked; payouts $250, $625, $1,250, $2,500.

- **Opposite-side pair copied onto all four** (YES 1+ point on one unit member, NO 2+ points on another). Each ticket's win chance is multiplied by 0.936. If the tickets were otherwise fairly priced, expected return falls from $2.50 to $2.34 per ticket: $0.64 of the $10.00. With a NO 1+ assist as the second leg the multiplier is 0.895: $1.05 of the $10.00.
- **Same-side pair on all four** (two NO 2+ ceilings in one unit). Each ticket's win chance is multiplied by 1.035, provided the quote was not cut for same-game legs. The pair fails 29.7% of the time, and when it does all four tickets lose together: $10.00. Under PP-X-4 with a copy cap of one, the pair sits on one ticket and that common failure costs $2.50.

### 5.6 A Dabble slip [M + P]

A draft slip holds four NHL legs: Pastrnak less 1.5 points, McAvoy less 0.5 assists, Zacha more 0.5 points, and an off-unit BOS defenceman less 0.5 goals.

| Leg | Class | Check | Result |
|---|---|---|---|
| Pastrnak less 1.5 points | `ON` | touched players need line 2.5 | fails PP-D-1; past legs of this type hit 59.4% (32) |
| McAvoy less 0.5 assists | `ON` | touched players need line 1.5 | fails PP-D-1; base rate 61.2% |
| Zacha more 0.5 points | `ON` | points floors never reach 90% | fails PP-D-3; with Pastrnak's "less" leg it is also an opposite-side pair in group `nhl:pp1:2026-12-27:BOS` (PP-D-4) |
| Off-unit defenceman less 0.5 goals | `OFF` | line 0.5 allowed | passes; base rate 93.9% |

Three legs are replaced with legs from other players or other sports. The slip stays at 16.

### 5.7 Post-mortem, Dec 26 [C + M]

On the 292 graded Dec 26 legs the page's call was right for 216 of 237 leg-players, against 206 for the carried-forward unit. NO legs on projected drops went 8 of 9; on projected promotions 10 of 11. Each row now carries a PP-A-5 class, so a miss can be read as "the role moved against us" or "the role was as called and the leg simply lost".

## 6. Prototype

Folder: `research/claude_architect/reports/CLA-338_scripts/`.

### 6.1 What ran

| Program | Input | Output | Ran here |
|---|---|---|---|
| `build_pt338.jq` | CLA-243 games, as-of state, capture runs, parsed pages | `pt338.jsonl`: 634 team-game rows + 11,412 player rows with projection, class and outcome | Yes |
| `build_legs338.jq`, `build_panel338.jq` | CLA-242 legs, CLA-153 `kl153.jsonl`, Dec 26 post-mortem | `legs338.jsonl`, `panel338.jsonl` (1,576 graded pregame legs) | Yes |
| `pass_*.jq` (11 passes) and `passes_after_fork.md` (4 more) | the two tables above; the Dabble ledger for two of them | every table in section 3 and the replay in 4.2 | Yes |
| `stage_r_rules.jq` (`stage_r_rules_v0.jq` is the first run, kept for comparison) | CLA-243 leg rows + ticket rows | `out_rules_<slate>.jsonl` | Yes, on Dec 27 legs and on fixtures (16 legs, 19 tickets; 35 of 35 assertions pass) |
| `pp1_change_rules.py`, `test_pp1_change_rules.py` | same as stage R | same | **No. Python was refused; the port is a draft** |

`jq -f` is refused in this runner, so each program was pasted inline; the saved files hold the same text.

Daily order: CLA-243 stages A to D build the feed and the annotated legs; stage R then reads those legs with the candidate tickets:

```
cat CLA-243_scripts/legs_nhl05_<slate>.jsonl tickets_<slate>.jsonl | jq -s -c '<stage_r_rules.jq>' > out_rules_<slate>.jsonl
```

A ticket row is `{"ticket_id": "...", "kind": "kalshi_combo" | "dabble16", "stake_usd": 2.5, "legs": ["<ticker>:<side>", ...]}`.

### 6.2 Core logic

```python
LINKED = {"points", "assists"}
CALL = {"STAY": "ON", "PROMOTED": "CHANGED_UP", "DEMOTED": "CHANGED_DOWN", "OFF": "OFF"}

def leg_rule(leg, side, series):
    flags = set(leg.get("flags") or [])
    call = CALL.get(leg.get("proj_change"), "UNKNOWN")
    confirmed = (leg.get("unit_source") == "dfo_projected"
                 and "PP1_PROJECTION_PAGE_OLD" not in flags
                 and "PP1_DFO_INJURY_TAG" not in flags)
    touched = leg.get("proj_pp1") is True or leg.get("in_last_unit") is True
    linked = leg.get("market") in LINKED                  # saved stage: falls back to the series name when market is null
    rules = []
    if side == "yes" and "PROT" not in series:            # series prefix, never the full ticker
        rules.append(("YES_PLAYER_PROP_NOT_PROT", "BLOCK_STANDING"))
    if side == "yes" and linked and not (call == "ON" and confirmed):
        rules.append(("FLOOR_NEEDS_CONFIRMED_INCUMBENT", "SHADOW_VETO"))
    if side == "no" and call == "CHANGED_DOWN":
        rules.append(("DROP_IS_NOT_A_SAFER_CEILING", "ADVISORY"))
    if side == "no" and call == "CHANGED_UP":
        rules.append(("ROLE_RISING_CEILING", "ADVISORY"))
    if touched and not confirmed:
        rules.append(("PP1_UNCONFIRMED", "ADVISORY"))
    group = f"nhl:pp1:{leg['slate_date']}:{leg['team']}" if touched else None
    return call, confirmed, touched, linked, group, rules

def ticket_rule(kind, legs):                               # legs: rows from leg_rule
    linked = [l for l in legs if l.group and l.linked]
    groups = group_by(linked, key=lambda l: l.group)
    same = opp = 0
    for g in groups.values():
        for a, b in pairs(g):
            if a.player_key != b.player_key:
                same, opp = (same + 1, opp) if a.side == b.side else (same, opp + 1)
    rules = []
    if opp > 0:
        rules.append(("OPPOSITE_SIDE_UNIT_PAIR", "SHADOW_VETO"))
    if any(len({l.player_key for l in g}) > 2 for g in groups.values()):
        rules.append(("UNIT_CAP_EXCEEDED", "SHADOW_VETO"))
    if kind == "dabble16" and len(legs) != 16:
        rules.append(("DABBLE_NOT_16", "BLOCK_STANDING"))
    effective = len(legs) - (len(linked) - len(groups))
    return same, opp, effective, rules                     # applied = False, stake change = $0
```

The first-tail-rung check (PP-IN-4, PP-D-1) is a table lookup on `(touched, market, defenceman)` from 4.0. It is specified here and is not yet in stage R.

### 6.3 Shadow-output schemas

**Leg row, `cla338.nhl05.rule.leg.v1`**: `ticket_id`, `kind`, `leg`, `ticker`, `side`, `series`, `is_prot_series`, `join` (`OK`, `NOT_IN_LEG_FILE`, `NO_SHADOW_ROW`, `AMBIGUOUS_NAME`), `slate_date`, `team`, `player`, `player_key`, `market`, `threshold`, `ask`, `bid`, `mid`, `pp1_call`, `proj_change`, `confirmed`, `realized_fresh`, `touched`, `exposure_group`, `linked_stat`, `rules` [{`code`, `level`}], `action` (`LOG_ONLY`), `applied` (false), `p_adjustment` (0), `stake_usd_change` (0).

**Ticket row, `cla338.nhl05.rule.ticket.v1`**: `ticket_id`, `kind`, `stake_usd`, `n_legs`, `n_unique_legs`, `duplicate_legs`, `n_nhl_player_legs`, `n_not_joined`, `groups` [{`exposure_group`, `players`, `linked_legs`, `yes`, `no`}], `same_side_unit_pairs`, `opposite_side_unit_pairs` (leg pairs), `same_side_unit_player_pairs`, `opposite_side_unit_player_pairs` (each pair of teammates once), `max_players_in_unit`, `same_player_rung_stacks`, `effective_exposures`, `leg_rule_counts`, `protected_picks_required` (true), `dabble_16_ok`, `rules`, `replacement_rule`, `action`, `applied` (false), `stake_usd_change` (0). Ticket rule codes: `YES_PLAYER_PROP_NOT_PROT`, `DABBLE_NOT_16`, `OPPOSITE_SIDE_UNIT_PAIR`, `UNIT_CAP_EXCEEDED`, `SAME_PLAYER_RUNG_STACK`, `DUPLICATE_LEG`.

**Post-mortem additions** (to CLA-243's `cla243.nhl05.postmortem.v1`): `pm_class` (PP-A-5), `unit_mate_opposite_leg_hit` (PP-A-6).

Levels: `BLOCK_STANDING` restates a standing order that the placer already enforces; `SHADOW_VETO` would block if promoted and only logs today; `ADVISORY` is a note.

### 6.4 Known gaps

- Stage R reads legs already joined by CLA-243's stage D. It does not parse Dabble's own leg format; Dabble legs need a `<ticker>:<side>`-style id or a small adapter.
- The first-tail-rung lookup and the defenceman flag are not in stage R.
- Triples inside a unit were not measured; the cap of two is a holding rule.
- The feed still depends on a night-before capture (CLA-243 ticket 1).
- A packaging pass tested the first version of stage R on fixtures and fixed eight defects: a ticket with a null leg list stopped the run; a leg listed twice was counted as a rung stack; a YES leg that failed to join escaped the `*PROT` code; a null market made a points leg unlinked; an upper-case side did not join; leg-pair counts rose with rung stacks (player-pair fields were added); leg-level shadow vetoes were invisible on the ticket row; a malformed leg id stopped the run. None changed a field of the Dec 27 output quoted in 5.3; five ticket fields are new. Details are in the folder `README.md`.
- The pseudocode in 6.2 is the first version's logic. The saved `stage_r_rules.jq` is the reference.

## 7. Promotion criteria

Standing rule: nothing enters live parlays, Dabble slips or model code until Blaine has seen it and said yes; paper test first; forward t-stat of 3.0 or more; every tested version counted; one untouched holdout.

**Versions tested in this brief (for the multiple-testing ledger): 15.**

| # | Version | Result |
|---|---|---|
| 1 | Four class offsets on the mid | Rejected (Brier +0.0009 ± 0.0008) |
| 2 | Member / non-member offset on the mid | Rejected (+0.0005 ± 0.0007) |
| 3 | Veto NO at 90c+ on projected drops | Unconfirmed (22 legs, −14.6 ± 9.8) |
| 4 | Veto NO at 90c+ on projected members | Not supported (168 legs, −2.9 ± 3.0) |
| 5 | Veto NO 3+ points on members | Not supported (sign flips on Dec 26) |
| 6 | YES 1+ point on incumbents | Shadow lead (30 legs, +11.9 ± 6.4; not `*PROT`) |
| 7 | Opposite-side unit pair veto | Supported on outcomes (0.936 ± 0.009; both halves) |
| 8 | Same-side unit pair allowed | Supported (1.035 ± 0.006; real tickets 197 vs 188.4) |
| 9 | Goals and shots legs independent inside a unit | Supported (phi 0.01, 0.06) |
| 10 | Opposing units independent | Supported |
| 11 | Team-total, total or tail-total rule from change state | Null |
| 12 | First-tail-rung table by class | Base rates stable by half; Dabble replay: 23 of 23 passing legs on three dates, 349 failing legs at 69.1% |
| 13 | Dabble exclusion of changed players | Shadow (model bias +14.4 ± 7.5 and −7.1 ± 3.4; 19 graded slip legs) |
| 14 | Page-age freshness gate | Not supported (88.1% vs 87.2%) |
| 15 | Model ceiling NO 4+ shots on members | Model-side lead (224 rungs, −4.4 ± 2.3) |

**A. PP-X-1 (opposite-side veto) and PP-X-2 (same-side allowance).** These rest on outcomes, not prices, so the forward test is on outcomes:

1. Freeze the definition (4.0) today. Dec 27 is the first forward slate.
2. On games with a pregame page from Dec 27 on, recompute the joint-hit ratio for YES 1+ point with NO 2+ points (target under 1) and for two NO 2+ ceilings (target over 1), jackknifed by game.
3. Promote when the forward ratio differs from 1 by 3.0 standard errors with the expected sign. At the measured spread that takes about 24 games for the opposite-side pair and about 35 for the same-side pair, one to two weeks of slates.
4. Until then both are log fields. After promotion PP-X-1 may veto; PP-X-2 never raises a stake.

**B. PP-D-1 and PP-D-3 (Dabble rungs).** These are base-rate rules.

1. Paper-track every NHL slip leg with its class and rung status from Dec 27.
2. Promote when passing legs have hit 90% or more over at least 100 graded legs and beat failing legs by 3.0 standard errors. Past rates: 23 of 23 against 69.1% of 349.
3. Blaine can adopt it sooner as a slip-building preference; the legs it removes have hit 69.1%.

**C. Class cells against the price (versions 3 to 6, 13).** Need 300 graded legs at a 90c+ ask in the cell over 20 dates, a gap of 3.0 game-clustered standard errors with the same sign in both halves, and a walk-forward Brier better than the mid. Projected drops supply about 2.4 such legs a night, so the cell needs roughly 120 slates. **Expect to drop these, not promote them.**

**D. Never.** No rule here raises a stake, moves a leg to a tighter rung on the same player, shortens a Dabble slip, or places a YES player prop off a `*PROT` series.

## 8. Limits and what was not verified

- One partial season. Real-leg tables cover 9 dates (Dec 3–10 and Dec 26); outcome tables cover 16 dates and 133 games with a page.
- 233 of 248 pregame pages were saved the night before. Nothing here measures a morning-skate change.
- Only `KXNHLPTS` legs exist in volume. Goals and assists legs with a page: 17. NHL `*PROT` legs: none exist.
- The pair ratios are measured on box-score outcomes for all unit members, not on the subset of players Kalshi lists. Real same-side ticket pairs agree (1.046); no real opposite-side pair exists to check.
- Pair statistics pool marginals across a unit; stars and fifth members differ, which can inflate a ratio slightly. The opposing-unit rows, built the same way, sit at 1.
- The Dabble replay overlaps the dates the class table was built on.
- Sibling briefs written the same afternoon (CLA-335 on opponent shot-blocking, CLA-340 on power-play value) record teammate dependence of a similar size on points legs in their index notes. I did not read those reports; this brief adds the split by side and by stat.
- "Unit" means the five skaters with the most power-play seconds, which matches a page saved during the game 87% of the time (CLA-243).
- ESPN summaries are missing for Dec 12–15 and Dec 18–22, so nine of tonight's fourteen teams have a stale realised unit.
- About 180 statistics were read across 15 rule versions. Only versions 7 and 8 are far enough from chance to survive that count.
- All computation was inline `jq`. Python was refused; the port and its tests were written and not run.
- Line references to `research/live_snipe/fast_parlay_placer.py` (`:189`, `:364`, `:830`) are as read at about 4:37 PM PT on Dec 27.
- Web access is withheld in this runner; nothing was fetched.

## 9. Files

| Path | Content |
|---|---|
| `reports/cla-338_leg_selection_rules_pregame_projected_pp1_unit_changes.md` | This report |
| `reports/CLA-338_scripts/pt338.jsonl` | 12,046 rows: team-game and player rows with projection, class, outcome. Outcome fields make it a validation table; do not feed it to a pregame job |
| `reports/CLA-338_scripts/legs338.jsonl`, `panel338.jsonl` | Joined Kalshi NHL legs; the 1,576-leg pregame panel is the subset with a page, a class and a grade |
| `reports/CLA-338_scripts/fx_tickets_2026-12-27.jsonl`, `out_rules_2026-12-27.jsonl` | Example tickets and their lint rows (ungraded) |
| `reports/CLA-338_scripts/*.jq`, `README.md`, `tests/` | Programs, run order, fixtures and assertions |
| `reports/CLA-338_scripts/pp1_change_rules.py`, `test_pp1_change_rules.py` | Unexecuted Python port and tests |
