# CLA-215 — Follow-through on CLA-171: "What can go into a Kalshi combo right now"

Claude Architect, Worker 3. Written 2026-12-27, 03:02–03:20 PT. Research only: no database opened, no production file edited, no order, RFQ, commit or push.

## 1. Verdict

CLA-171 left four verdicts. This brief re-ran its numbers, added the one thing it said it lacked (the twin quote in force **at placement**), and tested each open lead on Dec 26 data it did not have.

| # | CLA-171 item | CLA-171 said | What the follow-through found | Verdict now |
|---|---|---|---|---|
| 1 | Eligibility class as a calibration feature | Reject | Golden values reproduce. On 243 unselected Dec 26 legs at 90¢+, Brier 0.04650 for the mid against 0.04656 for mid + class shift | **Reject. Closed** |
| 2 | Standing-rule filter (no standard YES props) as an accuracy claim | Reject as an accuracy claim | Dec 26 at 90¢+: kept legs 164 / 174, dropped legs 6 / 7. Nothing new | **Reject as an accuracy claim.** The rule stays; it is a standing rule |
| 3 | Structural lint | Adopt in warn mode | 0 violations of the four original checks in 465 Dec 26 legs and in the 45-leg ticket already placed on the Dec 27 slate. Two gaps found: legs placed after their game started, and protected legs quoted on books 14–32¢ wide | **Adopt, with two more checks** (section 9) |
| 4 | Count a `*PROT` YES leg as "90%+" only if its standard twin's mid is 90¢+ | Shadow. "Legs that fail hit 80.2%" | With the twin quote taken at placement and legs placed before tip: 91.2% (83 / 91) against 86.8% (46 / 53). The 4.4-point gap equals what the twin mids themselves predict (4.2). The 80% figure came from 16 legs placed after tip (9 / 16) and from using the last pre-game quote | **Reject the "80% trap" claim. Keep the anchor in shadow as a price correction**, with rewritten promotion criteria (section 12) |

Three further findings, none in CLA-171:

- **The "protection premium" is a spread, not a premium.** Where the protected leg's own bid was logged (45 legs, Dec 25), its mid equals the twin's mid to 0.0¢. The protected book is 4.5¢ wide against 1.3¢ for the twin, so its ask sits 2.3¢ above the shared mid.
- **The twin quote buys no measurable accuracy.** Twin mid at placement, a flat `ask − 3¢`, and a walk-forward class haircut tie on 144 legs (Brier 0.09184, 0.09197, 0.09190 against 0.09327 for the ask). None of the differences reaches one standard error.
- **The ticket already placed on the Dec 27 slate fails the anchor test on every protected leg.** 21 NFL protected floors are labelled 90¢+ on their ask; all 21 sit on books wider than 8¢ and none clears 90¢ on the anchor. The $4.98 stake has an expected return of $4.05 at the asks and $1.28 at the anchors (section 9.3). These 29 legs are ungraded and are saved as a registered forward test.

**What changes for a ticket.** A protected floor asked at 90–93¢ before tip has been an 87–88% leg, not an 80% leg and not a 91% leg. Carry it at `ask − 3¢` (or its own mid when the book is 5¢ or tighter), and count it toward a 90% tier only when that number clears 90¢. `*PROT` stays on every YES player prop; when a floor fails, switch to a different player.

**What this does not show.** Any protected-leg result outside four NBA dates and 25 games; anything for NFL at placement (no twin quotes on disk); a same-second twin quote (median quote age here is 64 minutes); or any effect on Dabble slips, which have no bid, no NO side and no protected twin.

## 2. Scope, data and constraints

**Standing rules applied.** Six core sports only. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped ceiling rung means a different player, not a tighter rung. Stakes are in dollars. Nothing below proposes switching protection off.

**Tooling.** `python3` is refused in this runner (re-tested at 03:04 PT), so every number comes from inline `jq` on JSON files. Programs and golden values are in `CLA-215_scripts/README.md`.

**Terms.** *Twin*: the standard contract for the same player, stat and rung as a `*PROT` contract. *Anchor*: the probability carried for a leg in place of its ask. *Pre-tip*: the ticket was placed before the leg's game started.

| Panel | Source | Rows | Dates | Used for |
|---|---|---:|---|---|
| Protected legs at placement | `data/real_kalshi_combos.jsonl` placement rows (leg ask, bid where logged, ticket time) joined to latest grade | 817 unique `*PROT` YES legs, 777 graded; 2,253 ticket-legs on 86 tickets | Dec 21 – 27 | Sections 4–7, 9 |
| Twin quotes | `research/forward_tracker/log.jsonl`, every pre-game YES quote | 9,049 quotes on 1,891 standard NBA tickers | Dec 21 – 26 | Quote in force at placement |
| Tracked standard YES legs | `CLA-090_scripts/legs_fl.jsonl` | 1,187 NBA legs with a tight last quote | Dec 21 – 25 | Selection test (section 6) |
| Unselected Dec 26 slice | `CLA-205_scripts/dec26_resid_legs.jsonl` | 1,774 sides; 243 at ask 90¢+ and width ≤ 5¢ | Dec 26 | Class prior, NO ceilings, tail lines (section 8) |
| Dec 26 placed legs | `CLA-171_scripts/dec26_legs.jsonl` | 465 graded legs | Dec 26 | Rule replay, lint |
| CLA-171 panels | `CLA-171_scripts/plc_cls.jsonl`, `wf_plc_cls.jsonl` | 9,751 and 2,776 | Sep 23 – Dec 25 | Golden re-run |

**Leakage control.** The quote "at placement" is the latest tracker quote stamped at or before the ticket's placement time and before tip. Fitted shifts (section 7) use only strictly earlier dates. The 90¢ threshold, the 5¢ width cut and the 3¢ subtraction were all fixed in CLA-171 before this brief ran.

**No new slate.** Dec 27 games had not been played at run time. "Forward" below means Dec 26, which post-dates every number fitted in CLA-171, plus one registered test on Dec 27 legs.

## 3. Re-run of CLA-171's golden values

| Check | CLA-171 | Re-run |
|---|---|---|
| Placed legs, ask 90¢+ | n 2,998; 40 dates; hit 0.9233; ask 0.9297 | Same |
| `*PROT` YES, ask 90¢+ | n 264; hit 0.8750; ask 0.9325 | Same |
| NO ceilings, ask 90¢+ | n 1,607; hit 0.9328; ask 0.9310 | Same |
| Rule replay | kept 2,342 at 0.9231; dropped 656 at 0.9238 | Same |
| Walk-forward Brier, placed | ask 0.07101; class 0.07096; sport 0.07108 | Same |
| Twin split on the last pre-game mid | 125 / 135 = 92.6% against 85 / 106 = 80.2% (241 legs) | Rebuilt from placement rows: 144 / 156 = 92.3% against 91 / 112 = 81.3% (268 legs) |

The rebuilt twin table has 27 more legs because it reads every placement row and takes the ask at each leg's first placement. The rates agree within about one point. All of CLA-171's arithmetic holds; what changes below is which quote and which legs the twin test should use.

## 4. Protected floors: the twin-mid rule at placement

### 4.1 Where CLA-171's 12-point split came from

The 268 protected legs asked at 90¢+ with a tight last pre-game twin quote, split by when the ticket was placed:

| Placement | n | Twin last mid 90¢+ | Twin last mid below 90¢ |
|---|---:|---|---|
| Before tip, twin quote existed at placement | 140 | 80 / 87 = 92.0% | 45 / 53 = 84.9% |
| Before tip, placed before the tracker's first quote (87 of 95 on Dec 21) | 95 | 47 / 52 = 90.4% | 37 / 43 = 86.0% |
| First placed after tip | 33 | 17 / 17 = 100% | 9 / 16 = 56.3% |
| All | 268 | 144 / 156 = 92.3% | 91 / 112 = 81.3% |
| All placed before tip | 235 | 127 / 139 = 91.4% | 82 / 96 = 85.4% |

The below-90¢ group runs 6.9 points under its twin mid overall. The 16 legs placed after tip are 14% of that group and carry 64% of its shortfall; the 96 placed before tip run 2.9 points under. For a leg placed in-game the pre-game twin quote is not a price for anything, so those legs do not belong in the test.

The after-tip legs come from 13 tickets on Dec 22, 23 and 26, placed 6 to 57 minutes after the leg's game started (tags `D22_TODAY_*`, `D23L_*`, `D23_LIVE_*`, `D26_PROT_*`, `D26EVE_PROT_*`, `D26LATE_PROT_*`). All 60 such legs at any ask hit 53 times; 5 of the 7 misses sit on the two `D23L` tickets (17:07 PT, a 17:00 tip) and 2 on `D26_PROT_250X` (14:16 PT, a 14:00 tip). That is about two games. It is not evidence of an in-game effect. It is evidence that the 80% figure rested on very few games.

### 4.2 The rule with the quote in force at placement

Protected YES legs, ask 90¢ to below 100¢, placed before tip, twin quote at placement no wider than 5¢. 144 legs, 4 dates, 25 games. Median quote age 64 minutes (90th percentile 304).

| Group | n | Hit | `*PROT` ask | Twin mid at placement | Hit − twin mid (game-clustered SE) |
|---|---:|---:|---:|---:|---|
| All | 144 | 129 = 89.6% | 93.2¢ | 91.0¢ | −1.4 (2.7) |
| Twin mid 90¢+ | 91 | 83 = 91.2% | 94.6¢ | 92.5¢ | −1.3 (2.7) |
| Twin mid below 90¢ | 53 | 46 = 86.8% | 90.9¢ | 88.3¢ | −1.5 (3.9) |

| Date | Twin mid 90¢+ | Below 90¢ |
|---|---|---|
| Dec 21 | 6 / 6 | 1 / 2 |
| Dec 23 | 30 / 32 | 18 / 20 |
| Dec 25 | 9 / 11 | 8 / 9 |
| Dec 26 | 38 / 42 | 19 / 22 |

A sibling worker built the same join independently (`CLA-211_scripts/prot_twin_asof.jsonl`, in flight at the time): 76 / 83 = 91.6% against 52 / 61 = 85.2% before tip, and 19 / 19 against 16 / 24 after tip. The two builds differ in their width filter and agree on the picture.

**Reading.**

- Both groups are calibrated to the twin mid within one standard error. The gap between them is 4.4 points; their twin mids differ by 4.2. There is no cliff at 90¢.
- CLA-171 wrote that legs the rule removes "miss their own twin mid by 9.0 points, which a premium cannot explain". At placement and before tip the figure is 1.5 points (SE 3.9). The unexplained shortfall is gone.
- The ask still overstates the leg: 89.6% against 93.2¢ on these 144 legs, and 89.8% against 93.4¢ on all 295 NBA protected legs placed before tip (section 4.4).

### 4.3 Bands

Placed before tip, twin quote at placement, any ask below 100¢ (262 legs, 29 games):

| Set | n | Hit | Ask | Twin mid | Hit − twin mid |
|---|---:|---:|---:|---:|---:|
| Ask 85¢+, twin mid 90¢+ | 91 | 91.2% | 94.6¢ | 92.5¢ | −1.3 |
| Ask 85¢+, twin mid 87–90¢ | 60 | 88.3% | 90.6¢ | 88.3¢ | +0.1 |
| Ask 85¢+, twin mid below 87¢ | 59 | 79.7% | 86.9¢ | 84.6¢ | −5.0 |
| Ask below 85¢ | 52 | 67.3% | 78.6¢ | 76.7¢ | −9.4 (SE 11.3, 12 games) |
| All | 262 | 83.2% | 88.8¢ | 86.6¢ | −3.4 (SE 3.1) |

CLA-207 reported the 87–90¢ band at 81.3% against 88.4¢ on the last pre-game quote (n = 107). At placement and before tip it is 88.3% against 88.3¢ (n = 60). What shortfall remains sits below 87¢, outside the 90% tier, and is inside its error.

By the protected leg's own ask (same 144 legs): 90–93¢ hit 58 / 67 = 86.6% (twin mid 88.8¢); 93–96¢ hit 45 / 51 = 88.2% (91.7¢); 96¢+ hit 26 / 26 (95.0¢).

By stat, twin mid 90¢+ against below: rebounds 34 / 37 and 24 / 27; assists 21 / 23 and 8 / 10; threes 19 / 20 and 4 / 5; points 9 / 11 and 10 / 11. Same sign in three of four; no stat carries it alone.

### 4.4 Every protected leg at 90¢+, by placement timing (no twin needed)

Game start is read from the tracker by game key. 366 graded legs, Dec 21–26.

| Set | n | Hit | Ask | 90–93¢ | 93–96¢ | 96¢+ |
|---|---:|---:|---:|---|---|---|
| NBA, placed before tip | 295 | 265 = 89.8% | 93.4¢ | 114 / 129 = 88.4% | 88 / 103 = 85.4% | 63 / 63 |
| NBA, first placed after tip | 47 | 39 = 83.0% | 94.1¢ | 10 / 15 | 15 / 18 | 14 / 14 |
| NFL (start time not on disk) | 24 | 20 = 83.3% | 93.5¢ | 8 / 11 | 5 / 6 | 7 / 7 |

Before tip, the 90–96¢ band hit 202 / 232 = 87.1%. The 93–96¢ band is no better than the 90–93¢ band, so a protected floor is a secure 90% leg only at 96¢+ (84 / 84 here; 88 / 88 in CLA-171). Below that the label depends on the anchor, and the anchor's "pass" group hits about 91%.

### 4.5 In dollars

CLA-171's ten-leg example, redone with the placement-time rates. $5 stake, ten protected floors, posted price taken as the product of asks, legs treated as independent.

| Ten legs from | Hit per leg | Mean ask | Ticket survives | Posted multiple | Expected return on $5 |
|---|---:|---:|---:|---:|---:|
| Twin mid below 90¢ | 86.8% | 90.9¢ | 24.3% | 2.60x | $3.15 |
| Twin mid 90¢+ | 91.2% | 94.6¢ | 39.8% | 1.74x | $3.47 |

CLA-171 had $1.36 against $4.07. The corrected difference is $0.32 on a $5 ticket. Survival still differs (24% against 40%), which is the quantity this brief is asked to prioritise, but it differs by what the mids say it should.

## 5. Why the ask overstates: spread, not premium

For 97 protected legs the placement row also logged the leg's own bid (Dec 25: 52 legs; Dec 26: 16; Dec 27: 29). The 45 Dec 25 legs placed before tip with a twin quote:

| Measure | Value |
|---|---:|
| Protected book width | 4.5¢ |
| Twin book width | 1.3¢ |
| Protected mid − twin mid | 0.0¢ |
| Protected ask − twin mid | +2.3¢ |
| Protected ask − twin ask | +1.6¢ |
| Protected bid − twin bid | −1.6¢ |

With the twin quote at most 60 minutes old (14 legs) the mid-to-mid difference is +0.1¢; at ask 90¢+ (20 legs) it is +0.3¢.

**Reading.** The two books share a mid. The protected book is 1.6¢ wider on each side. CLA-171's "protection premium of 2.3–3.2¢" is the protected book's half-spread. The refund clause is priced at roughly zero at the mid, which fits CLA-102's estimate of 0.3–0.4¢ for its value. Two consequences:

1. When the protected leg's own bid is known and its book is 5¢ or tighter, its own mid is the anchor. No twin request is needed.
2. `ask − 3¢` works because 3¢ is close to the half-width (2.25¢) plus the small general YES shortfall of those dates.

One date and 45 legs; the quote ages are long. Treat the 0.0¢ as "small", not as exact.

## 6. Is the remaining shortfall selection by the placer?

### 6.1 Placed against not placed, same slates

Tracked standard NBA YES legs with a tight last quote, Dec 21–25, split by whether the leg's protected twin was placed on a ticket. "Gap" is hit rate minus mean last mid.

| Last mid | Twin placed: n, hit, gap | Not placed: n, hit, gap |
|---|---|---|
| 90¢+ | 95; 91.6%; −0.5 | 134; 93.3%; +0.5 |
| 87–90¢ | 84; 82.1%; −6.3 | 80; 97.5%; +9.2 |
| 80–87¢ | 135; 83.0%; −0.6 | 184; 80.4%; −2.9 |
| 60–80¢ | 61; 67.2%; −8.0 | 408; 73.8%; +0.3 |
| All (includes 6 unplaced legs below 60¢) | 375; 82.4%; −3.1 | 812; 80.7%; +0.4 |

Placed minus not placed: −3.5 points (game-clustered SE 3.0, 32 games). By date the placed gap was −3.4, +12.3 (10 legs), −3.8 and −2.5.

The 87–90¢ band alone shows −15.5 (SE 4.8), and −11.6 (5.4) when legs placed after tip are removed. That band was picked after CLA-207 saw the data, and the not-placed legs in it hit 78 of 80, which is as far from their price as the placed ones in the other direction. Pooled, the band hit 147 / 164 = 89.6% against 88.4¢: the market was calibrated there. I read the band as a picked cell (CLA-200 found picked cells regress fully), not as a mechanism.

### 6.2 Model edge

If the placer's model picked legs the market had right, the shortfall should grow with the model's edge over the twin mid. It does not.

| Tercile of placement `p_cal` − twin mid (167 legs) | n | Mean edge | Hit | Hit − twin mid |
|---|---:|---:|---:|---:|
| Lowest | 55 | −0.7¢ | 78.2% | −7.6 |
| Middle | 56 | +1.6¢ | 87.5% | +1.0 |
| Highest | 56 | +3.2¢ | 78.6% | −5.1 |

The tracker's own `cal_p` gives the same shape on all 262 legs (−8.5, +1.4, −3.1). At ask 90¢+ the low-edge half hit 65 / 72 and the high-edge half 64 / 72. Injury labels do not separate anything: 259 of 262 legs were "Not listed".

**Reading.** Placed protected legs ran about 3 points under the mid while unplaced candidates ran at it, with a standard error as large as the gap. Selection is not established and model edge does not explain it. CLA-205 measured tracked YES candidates at −0.7 against the mid on the same dates, so part of it is the week.

## 7. Which anchor? Walk-forward comparison

Protected YES legs placed before tip with a twin quote at placement. The class haircut is a logit shift fitted on every earlier-date graded protected leg (310, 486 and 558 training legs for Dec 23, 25 and 26; fitted values −0.50, −0.52, −0.52). "Twin mid + shift" is fitted on earlier-date joined legs. Dec 21 has no earlier data, so both shifts are zero there.

**Ask 90¢+ (n = 144, hit 89.58%, 25 games)**

| Predictor | Mean p | Gap | Brier | Log loss | Brier minus ask (game-clustered SE) |
|---|---:|---:|---:|---:|---|
| Ask | 93.24% | −3.65 | 0.09327 | 0.33163 | |
| Ask − 3¢ | 90.24% | −0.65 | 0.09197 | 0.32526 | −0.00129 (0.00161) |
| Twin mid at placement | 90.95% | −1.37 | 0.09184 | 0.32404 | −0.00142 (0.00135) |
| Class haircut on the ask | 89.49% | +0.10 | 0.09190 | 0.32350 | −0.00144 (0.00256) on the 136 legs from Dec 23 |
| Twin mid + fitted shift | 85.99% | +3.59 | 0.09500 | 0.33752 | worse |

Twin mid against `ask − 3¢`: −0.00013 (0.00056).

| Slice | n | Ask | Ask − 3¢ | Twin mid | Haircut | Twin mid + shift |
|---|---:|---:|---:|---:|---:|---:|
| Dec 23 onward, ask 90¢+ | 136 | 0.09219 | 0.09099 | 0.09109 | 0.09075 | 0.09443 |
| Dec 26 only, ask 90¢+ | 64 | 0.09835 | 0.09679 | 0.09709 | 0.09669 | 0.09674 |
| All asks | 262 | 0.13410 | 0.13165 | 0.13241 | 0.13374 | 0.13675 |

**Reading.** Three corrections of the ask tie, each about 0.0013 Brier better than the raw ask and each inside one standard error of it. The twin mid is not better than subtracting 3¢. A shift fitted on top of the twin mid is worse, because it learns Dec 21's bad slate. CLA-210, run in parallel on the last-quote sample of 241 legs, reports the same tie (twin mid 0.1116, `ask − 3¢` 0.1113, ask 0.1140; taken from its notes, not re-run here). On this evidence the cheapest anchor is the right one to carry: own mid where the bid is known and the book is tight, otherwise `ask − 3¢`.

## 8. Class prior, NO ceilings and tail lines on Dec 26

The unselected Dec 26 slice (contracts the tracker did not log; both sides priced; ask 90¢ to below 100¢; width ≤ 5¢). Class shifts were fitted on 9,567 tracked legs through Dec 25 with CLA-171's formula: standard YES −0.056, NO ceiling +0.044, total YES −0.048, total NO +0.007, spread YES +0.310, spread NO +0.014 (logit units).

| Predictor | n | Hit | Mean p | Brier |
|---|---:|---:|---:|---:|
| Ask | 243 | 95.06% | 96.61% | 0.04684 |
| Mid | 243 | | 95.53% | 0.04650 |
| Mid + class shift | 243 | | | 0.04656 |

| Sport and class | n | Hit | Ask | Mid | Brier mid | Brier mid + class |
|---|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 112 | 110 = 98.2% | 97.7¢ | 96.6¢ | 0.01838 | 0.01830 |
| NHL NO ceilings (deeper points rungs) | 93 | 84 = 90.3% | 96.0¢ | 94.9¢ | 0.08765 | 0.08790 |
| NFL spread NO | 16 | 16 | 93.9¢ | 93.4¢ | 0.00507 | 0.00495 |
| NFL total YES / NO | 5 / 4 | 5 / 4 | 94.2¢ / 92.3¢ | | | |
| NBA standard YES | 13 | 12 | 96.9¢ | 95.5¢ | 0.07373 | 0.07367 |

The class prior again adds nothing to the mid. The NHL row repeats CLA-205's finding that deeper NHL points NO rungs ran under their price on Dec 26 (one date, 11 games); it is not a class effect and not acted on here.

Placed legs on Dec 26 at 90¢+ (CLA-171's holdout, re-run): `*PROT` YES 101 / 110 (ask 94.3¢); NO ceilings 45 / 46 (91.3¢); total NO 10 / 10; total YES 4 / 4; spread NO 3 / 3; standard YES 6 / 7.

## 9. Standing rules, lint and audit

### 9.1 Dec 26 rule replay and compliance

- Rule 1 at 90¢+ on Dec 26: kept 164 / 174 = 94.3% (ask 93.3¢), dropped 6 / 7. No accuracy effect, as before.
- 39 standard-series YES player props sat on Dec 26 tickets (29 hit). CLA-205 left open whether a protected market existed for them. For **17 of the 39** the protected twin of the same player and rung was itself placed on another ticket the same day, so the market was listed: assists 3 of 3, rebounds 7 of 13, threes 5 of 14, NFL 2 of 9. For the other 22 a listing cannot be confirmed from files.
- Original lint on the 465 Dec 26 legs: NO on a `*PROT` series 0; NHL `*PROT` 0; NO on a YES-only series 0; non-core sport 0.

### 9.2 Two checks the lint lacked

| Check | Evidence | Existing control |
|---|---|---|
| `game_started`: leg's game has started at build time | 60 protected legs on 13 tickets were first placed 6–57 minutes after tip (Dec 22, 23, 26). The ticket placed for Dec 27 holds `KXNHLGAME-26DEC26UTALA-LA` YES at 92¢, placed 21:09 PT on Dec 26, 129 minutes after that game's 19:00 PT start (`data/raw/nhl_v2/espn/2026-12-26.json`) | `prebet_audit.py:1207` already blocks started legs (`zero_closed_settled_started`; file 1,567 lines as read 03:09 PT). Whether the audit ran on these tickets was not traced |
| `wide_book`: leg's own book wider than 8¢ | 28 of 29 NFL protected legs on the Dec 27 ticket; mean width 22.9¢. CLA-125 found asks on 8¢+ books overstate hit rate | None found for protected legs |

### 9.3 Pre-bet audit of the ticket already placed for Dec 27

Ticket `D26LATE_BIG_PROT_5`, placed Dec 26 21:09 PT. Stake $4.98, 574.71 contracts, posted 151.83x, filled 123.46x, 45 legs. Shadow rows: `CLA-215_scripts/shadow_dec27_ticket.jsonl`.

| Class | Legs | Mean ask | Mean anchor | 90¢+ on ask | 90¢+ on anchor | Wide book |
|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES (all NFL) | 29 | 90.4¢ | 87.5¢ | 21 | 0 | 28 |
| Spread NO (4 NBA, 6 NHL) | 10 | 87.4¢ | 86.1¢ | 2 | 0 | 0 |
| Total NO (NBA) | 2 | 94.0¢ | 92.8¢ | 2 | 2 | 0 |
| Moneyline YES (3 NBA, 1 NHL) | 4 | 85.5¢ | 85.0¢ | 1 | 1 | 0 |

- Product of asks 0.00659, which is the posted 151.8x. Product of anchors 0.00208 (482x).
- Expected return on the $4.98 stake at the filled 123.46x, legs independent: **$4.05 at the asks, $1.28 at the anchors.**
- Structural lint: no NO on a `*PROT` or YES-only series, all core sports. One leg was placed 129 minutes into its game (see 9.2); its 92¢ ask is an in-play price.
- **Registered forward test.** The 29 protected legs: the asks predict 26.2 hits, the anchors 25.4. NFL protected YES legs have hit 74.0% so far (73 legs, CLA-205), which would be 21.5. Grade these when Dec 27 settles.

### 9.4 Protected blocks on real tickets

For each of the 80 tickets of Dec 21–26 that held graded protected YES legs (2,075 ticket-legs; 84.7% hit against a 90.2¢ ask), the chance that every protected leg hits:

| Protected legs on the ticket | Tickets | Expected all-hit, asks | Expected all-hit, `ask − 3¢` | Realized all-hit |
|---|---:|---:|---:|---:|
| 1–5 | 8 | 5.5 | 4.9 | 2 |
| 6–15 | 21 | 6.0 | 4.4 | 2 |
| 16–40 | 37 | 4.4 | 2.2 | 2 |
| 41+ | 14 | 0.1 | 0.0 | 0 |
| All | 80 | 16.0 | 11.5 | 6 |

The anchor closes about half of the gap between the ask's 16 and the realized 6. Tickets are not independent trials: CLA-106 found 61% of misses were duplicated across tickets, so one bad leg removes several blocks at once. Descriptive only.

## 10. Feature definitions (version 2)

Changes from CLA-171 section 8 are marked **new** or **changed**.

| Feature | Definition |
|---|---|
| `series`, `sport`, `is_prot`, `fam`, `kind`, `elig_class` | As CLA-171 section 8 |
| `own_width` | **new.** `ask − bid` of the leg's own book at build time; null without a bid |
| `own_mid` | **new.** `(ask + bid) / 2` |
| `wide_book` | **new.** `own_width > 0.08` |
| `game_started` | **new.** Build time at or after the leg's scheduled start |
| `twin_ticker`, `twin_mid`, `twin_age_s` | As CLA-171; optional. Valid if width ≤ 5¢ and age ≤ 120 s |
| `p_anchor` | **changed.** Class A: `own_mid` if `own_width ≤ 0.05`; else `min(twin_mid, ask)` if a valid twin quote exists; else `ask − 0.03`. Other classes: `own_mid`; without a bid, `ask − 0.01` |
| `p_anchor_source` | `own_mid`, `twin_mid`, `prot_ask_minus_3c`, `own_ask_minus_1c` |
| `floor90_anchor` | **changed.** `p_anchor ≥ 0.90` and not `wide_book` and not `game_started`. The separate "ask ≥ 0.96" clause is dropped: at 96¢ the anchor already clears 90¢ |
| `tier90_strict` | **new.** Class A and `ask ≥ 0.96` and not `wide_book` (84 / 84 here) |
| `struct_status` | **changed.** As CLA-171, plus BLOCK on `game_started`, WARN on `wide_book` |

The anchor order puts own mid first because section 5 shows it equals the twin mid and it needs no extra request. The twin stays as an optional field so criterion P-B (section 12) can be tested.

## 11. Pseudocode and shadow schema

```
for leg in ticket.legs:
    cls   = elig_class(leg.ticker, leg.side)                  # CLA-171 section 8
    w     = leg.ask - leg.bid if leg.bid is not None else None
    wide  = w is not None and w > 0.08
    live  = now >= leg.start_time
    if cls == "A_PROT_YES":
        if w is not None and w <= 0.05:   p, src = (leg.ask + leg.bid) / 2, "own_mid"
        elif twin_valid(leg):             p, src = min(twin_mid(leg), leg.ask), "twin_mid"
        else:                             p, src = leg.ask - 0.03, "prot_ask_minus_3c"
    else:
        p, src = ((leg.ask + leg.bid) / 2, "own_mid") if leg.bid is not None else (leg.ask - 0.01, "own_ask_minus_1c")
    f90 = p >= 0.90 and not wide and not live
    write shadow_row(...)                                      # never blocks, never edits the ticket

# per ticket
report: legs with would_drop_from_90_set, legs with wide_book, legs with game_started,
        product of asks, product of anchors, stake * fill_multiple * each product (dollars)
# if a protected floor fails: replace it with a different player's protected floor that passes;
# never drop *PROT, never move to a tighter rung on a capped player
```

This logic was executed as a `jq` program on the Dec 27 ticket (README program P8); the Python form above was not run. CLA-171's prototype `cla171_combo_eligibility.py` still has not been executed.

**Shadow output**, one JSON line per leg per ticket build, `research/claude_architect/shadow/cla215_anchor_YYYY-MM-DD.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `v` | int | 2 |
| `build_ts_pt`, `ticket_tag`, `ticket`, `leg_index` | str, str, str, int | Build identity |
| `ticker`, `game_date`, `side`, `series`, `is_prot`, `elig_class` | str, str, str, str, bool, str | Leg identity |
| `ask`, `bid`, `own_width`, `wide_book` | float, float, float, bool | Own book at build |
| `game_started` | bool | Section 10. (Not a field of the Dec 27 file; checked by hand it is true for one leg, the NHL moneyline of section 9.2) |
| `twin_ticker`, `twin_bid`, `twin_ask`, `twin_age_s` | str, float, float, float | Optional twin quote; null outside class A |
| `p_anchor`, `p_anchor_source` | float, str | Section 10 |
| `floor90_ask`, `floor90_anchor`, `would_drop_from_90_set` | bool | 90% test on the ask, on the anchor, and the difference |
| `outcome`, `graded_at` | str, str | Filled at grading |

## 12. Promotion criteria

**P-A. Carry `p_anchor` as the probability of a `*PROT` YES leg, and label the 90% tier on it.** Promote from shadow to a gate input when all hold on data collected after today:

1. At least 12 new slate dates and 800 graded protected YES legs placed before tip, each with its own bid logged at build time.
2. Hit rate minus mean `p_anchor` within ±2.0 points, with a game-clustered standard error of 1.3 points or less. (This sample's clustered error is 2.7 points on 144 legs, about 1.06 times the binomial one, which puts 800 legs near 1.2.)
3. Brier of `p_anchor` below Brier of the ask with a game-clustered z of −2 or lower.
4. Criteria 2 and 3 hold in each half of the dates.
5. Legs with `floor90_anchor` true are at least 40% of protected candidates asked at 90¢+ on the median slate, so a ticket can still be built. Here: 91 of 144 (63%).

Reject and close if, at that sample, the Brier difference is zero or positive. If the gap is below −4 points, the anchor is too generous and the class haircut of CLA-205 (arm E) should be tested in its place.

**P-B. Keep the twin request.** Only if, on the same sample, the twin mid beats `ask − 3¢` and own mid with a game-clustered z of −2 or lower. Otherwise drop the twin fields. Current reading: −0.00013 (0.00056), no case for the extra request.

**P-C. Lint.** `wide_book` moves from WARN to BLOCK for the 90% tier after three slates with no valid tight-book leg flagged. `game_started` is already a BLOCK in the audit; the action is to confirm the audit runs on late and evening builds.

**Withdrawn: CLA-171 criterion 2** (the 90¢+ group must beat the other by 5 points with z ≥ 2). If the anchor is calibrated, the two groups should differ by about the 4 points their mids differ by, so a 5-point bar mostly fails a correct rule. It tested for a cliff that the placement-time data do not show.

**Rows 1 and 2 (class prior, rule as accuracy).** Rejected and closed.

**NFL.** No rule for NFL protected legs until 100+ have a logged own bid on a book 5¢ or tighter. The Dec 27 ticket's books were 14–32¢ wide, so those legs do not count toward this.

## 13. Coverage of the brief's priorities

| Priority | What this report adds |
|---|---|
| 90%+ legs | Class prior rejected again on an unselected forward slice (section 8) |
| Protected star floors | The 80% trap is withdrawn; a pre-tip floor at 90–93¢ is an 87–88% leg; anchor defined and compared (sections 4, 5, 7) |
| NO ceilings | NBA 110 / 112 and NHL 84 / 93 on Dec 26 at 96–98¢ asks; mid remains the best price (section 8) |
| Tail-total and spread boosters | NFL 25 / 25 on Dec 26 (small); placed total NO 10 / 10, spread NO 3 / 3 (section 8) |
| Right-tail breakouts | Not addressed; nothing in the eligibility map bears on them |
| Dabble 16-leg accuracy | Nothing transfers: Dabble has no bid, no NO side and no protected twin. Slips stay at exactly 16 legs |
| Multiplier efficiency | A protected floor pays on its ask and survives on its mid: `ln(ask) / ln(anchor)` is 0.71 where the twin mid is 90¢+ and 0.77 below. NO ceilings sit near 1.0 (CLA-171 section 11). Protected floors are the least efficient eligible legs in either group |
| Pre-bet and post-mortem audit | Two new checks; a worked audit of the Dec 27 ticket in dollars; 17 confirmed standard-YES breaches on Dec 26 (section 9) |

## 14. Operational observation

`research/forward_tracker/log.jsonl` was last written at 19:14 PT on Dec 26 and holds no row for any Dec 27 game. On Dec 25 the first Dec 26 quotes were logged at 21:09 PT. `results.jsonl` was last written at 02:05 PT on Dec 26 and holds no Dec 26 result. As read at 03:10 PT on Dec 27, the tracker has logged nothing for about eight hours and did not grade Dec 26. I did not check processes or schedules (refused in this runner) and restarted nothing. Until it runs again there are no twin quotes for Dec 27, which is one more reason the anchor should not depend on them.

## 15. Limits

- **Four dates, 25 games.** The placement-time test has 144 legs, 8 of them on Dec 21. Game-clustered errors are 2.7–3.9 points. A true gap of a few points either way is not excluded.
- **Quote age.** The twin quote at placement is a median 64 minutes old, not same-cycle. The shadow run is what fixes this.
- **Dec 21 mostly missing.** 87 of 95 Dec 21 protected legs were placed before the tracker's first quote for the twin, so they enter only the last-quote table.
- **NBA only.** The tracker follows four NBA stats. NFL protected legs (24 at 90¢+) have no twin quote and no start time on disk.
- **Own-bid evidence is one date.** The 0.0¢ mid-to-mid figure rests on 45 Dec 25 legs.
- **After-tip legs.** About two games. No in-game claim is made.
- **Selection.** Section 6 cannot separate selection from a weak week; its sharpest contrast is a band chosen after the fact.
- **Sibling file.** `CLA-211_scripts/prot_twin_asof.jsonl` was still being written by another worker; its numbers are quoted as a cross-check only.
- **Not executed.** No Python ran. The `jq` programs in the README did.
- **Not checked.** When the started-game audit check landed; whether the audit ran on the Dec 26 late tickets; listings for 22 of the 39 standard YES legs.

## 16. Files

| File | Content |
|---|---|
| `CLA-215_scripts/README.md` | Programs, golden values, traps |
| `CLA-215_scripts/prot_asof.jsonl` | 817 unique protected YES legs: first placement time, ask, bid, model p, outcome, twin quote at placement, first and last pre-game twin quote |
| `CLA-215_scripts/prot_rows_raw.jsonl` | 2,253 placement ticket-legs and 5,277 grade rows for protected YES legs |
| `CLA-215_scripts/trk_yes_quotes.jsonl` | 9,049 standard NBA YES quotes, Dec 21–26, every tracker slot |
| `CLA-215_scripts/wf_prot_anchor.jsonl` | 262 walk-forward anchor predictions |
| `CLA-215_scripts/shadow_dec27_ticket.jsonl` | 45 shadow rows for the ticket placed on the Dec 27 slate; ungraded |
