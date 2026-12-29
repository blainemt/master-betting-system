# CLA-734: Failure-mode and post-mortem review of CLA-703 (Booster Count v2.2, live and sharp-market integration of booster-leg counts), pass 2

**Worker:** Claude Architect, worker 5. **Run:** 2026-12-28, 08:37–09:05 PT. **Mode:** research, spec and prototype only. No bets, no RFQs, no production edits, no SQLite database opened, nothing committed.
**Parent:** CLA-703 (`cla-703_implementation_prototype_follow_through_on_report_cla_669_li.md`), which built Booster Count v2.2 on CLA-669.
**Scripts and outputs:** `research/claude_architect/reports/CLA-734_scripts/`. The `README.md` there holds every program body.
**Holdout:** the latest placed slate read is Dec 23 and the latest Dabble date is Dec 25. No result from a game on Dec 27 or later was opened.
**Runner note:** `python3` needed approval and was not used. Every number comes from inline `jq`. The new prototype stage (stage L) and the replay of CLA-703's stage F both ran in jq, on fixtures and on the real placed tickets.

---

## 0. Verdict

**SHADOW. Nothing is promotable. Pass 2 moves from tracker legs to the tickets Blaine actually placed, and it finds the main failure is the leg count, not quote freshness.**

1. **The placed tickets lost because of their leg count.**
   - The 190 priced tickets from Dec 1–23 averaged **38.1 legs**, and **1 won**.
   - Multiplying the asks paid predicts **5.76 wins**. If tickets were independent, P(1 or fewer wins) would be about 0.02. They share legs heavily, so the true tail is wider, but the direction is clear.
   - The median fair multiplier at the asks paid was **185x**.
   - On rule-clean legs, the product of asks is calibrated for 3, 5 and 8 legs (realised minus predicted clean: −0.000, +0.028, +0.079). Fill the same tickets from every class and the error grows with the count, reaching **−0.148 (SE 0.058) at 16 legs**.
2. **v2.2's Kalshi gate cannot build the ladder Blaine asks for.** I replayed CLA-703's stage F unchanged on all 7,233 priced ticket-legs:
   - **128 of 190 tickets keep no events at all.** The mean is 1.25 kept events per ticket, and the largest fair multiplier any ticket could reach is **3.2x**.
   - A new stage L (ladder feasibility, §5) returns `LADDER_INFEASIBLE` for **all 190 tickets**.
   - This is arithmetic, not a model result. A 50x ticket with an average leg probability of 0.90 needs 37 independent legs, and at 0.96 it needs 96 (§3.8).
   - Stage F is looser than the placer: 72 of its 219 KEEP legs would be blocked by CLA-735's strict G7 mirror. So these figures are upper bounds. CLA-735 found, independently, that the full strict pool reaches 100x on only 2 of 9 slates.
3. **Two-sided block accounting** (4,218 unique placed legs with an ask; excess = realised misses minus the misses the asks imply):
   - Two blocks carry all of the excess: **NCAAB +18.8** and **`*PROT` under 96c +19.7**. Both are already hard rules (CLA-296, CLA-715).
   - **Player NO ceilings (−3.0) and unprotected YES props (−0.3) are priced correctly.** Blocking them passes up about 2,490 winners to remove 363 misses that the asks already expected. Those blocks are standing-rule structure, not accuracy fixes. They stay, because Blaine's rules require them.
   - The legs that survive the gate (KEEP, 219 unique) missed 17 times against 20.1 expected.
4. **Post-placement drift carries no signal on placed legs.**
   - Most legs moved by 2c or less between placement and tip.
   - A "fell 3c after placement" drop rule removes 144 unique legs with 20 misses against 20.2 expected (excess **−0.2**).
   - The late floor re-read adds +7.4 excess misses on 455 non-`*PROT` legs, at a cost of 353 winners. That is weak and not promotable.
5. **`requote_priority` (CLA-703 hazard ordering) fails its own forward check on placed legs.** Only **40.8%** of movers fall in the first half of the queue (29 of 71, 5 dates). Random order gives 50%, and the target was 60% or more. It should be demoted to logging only, and requotes ordered by tip time instead.
6. **Placing late looks good, but it is a game-mix effect.**
   - Within the same date, legs placed 90 minutes or less before tip beat their ask by **+5.0 pp more** than earlier-placed legs (SE 1.4, 8 dates, 7 of them positive).
   - Within the same event the gap shrinks to **+2.0 pp (SE 3.3, 26 events)**, and for player NO it is −2.4 (SE 3.8).
   - So the date-level gap tracks which games tip late, not stale prices. No timing rule is proposed. The "late-tip game" idea goes to Sora (§9).
7. **Same-event stacks do not add their own failure.** For events with 4 or more legs on one ticket, P(any miss) was 0.562 against 0.520 if legs were independent. Single-leg events show a similar gap (0.194 against 0.162). The overstatement comes from leg class, not from stacking.
8. **Dabble.**
   - The 893 graded slip legs (Oct 21–Dec 25) averaged a model probability of about 0.65. At that level a 16-leg slip is clean about 0.1% of the time. 4 of 71 slips were clean, with 4.30 misses per slip against 4.08 predicted.
   - "Less" picks (v2.2 `STALE_SENSITIVE`) supply exactly their share of misses: 80.0% of misses from 80.4% of legs.
   - The 0.75–0.85 model band ran **−8.8 pp** (SE 3.9, 146 legs), while 0.85+ legs were calibrated (90.3% against 90.4%, 93 legs). This supports v2.2's 0.85 Dabble floor.

**Dollars (illustrative, at fair pricing before RFQ markup).**
- Placed tickets returned about 1/5.76 of their ask-implied value: roughly **$0.43 back per $2.50 staked**, in line with CLA-290's "big tickets $0.40 per $1".
- A rule-clean ticket of 3 to 8 legs is calibrated, so it returns about **$2.50 per $2.50** before markup. Its fair multiplier is only 1.3x to 2.9x.
- The fix that would have raised ticket hit rates is fewer, cleaner legs. That trades away the 50x–1000x ladder. **The trade is Blaine's decision, not this worker's.**

---

## 1. What CLA-703 left open, and what this pass tests

| Open item | Source | Test here | Section |
|---|---|---|---|
| Kalshi-relevant conclusions were nulls on tracker proxies; no `*PROT` paths | CLA-703 Maya 1, 6 | Replay on real placed tickets; `*PROT` legs read through their standard twin (CLA-303) | §3.1, §3.2 |
| Fresh vs stale shown on tracker top-of-pool picks only | CLA-703 §3.1–3.3 | Placement-to-tip drift on placed legs; two-sided drop rules | §3.2, §3.3 |
| Budget count only on synthetic one-leg-per-event tickets | CLA-703 §3.1 | Truncation of real tickets to K legs; v2.2 KEEP-only tickets per date | §3.4, §3.8 |
| `requote_priority` forward check (target 60% or more) | CLA-703 §7.5 | Placed legs with hazard and post-placement quotes | §3.5 |
| Anchors and boosters share one budget (defect 8) | CLA-703 §5.3 | Same-event stack co-miss test | §3.7 |
| Dabble `STALE_SENSITIVE` tag | CLA-703 §4 | Graded Dabble legs: share of misses by side and band | §3.9 |
| Stage T shows a number even when STALE (defect 13) | CLA-703 §5.3 | Specification fix | §4 |

Not repeated: CLA-715's hard-block replay (in-play, `*PROT` under 96c, NCAAB) and its soft-signal nulls, and CLA-703's tracker haircut, hazard veto and offset re-rank rejections. The counts in §3.1 are recomputed only so the two-sided totals can be quoted.

---

## 2. Data, timing and leakage controls

| Input | Rows | Window | Use |
|---|---|---|---|
| `CLA-715_scripts/placed_asof.jsonl` | 7,358 placed ticket-legs; 4,338 unique legs; 195 tickets | Slates Dec 1–23 (18 dates); NBA 4,370, NHL 1,815, NCAAB 1,173 | Ask paid `a`, outcome `y`, placement time, tracker quote at or before placement |
| `CLA-715_scripts/placed_paths.jsonl` | 16,293 quote rows for 2,457 placed legs | Dec 3–23 | Last pre-tip quote; whether a quote exists after placement |
| `CLA-703_scripts/c703.jsonl` | 27,844 tracker legs | Dec 3–26 | Last pre-tip mid and hazard `hz`; standard twins for `*PROT` legs (193 of 429 found) |
| `CLA-734_scripts/x734b.jsonl` | 7,358 | same | Joined panel (P0, P0b) |
| `CLA-088_scripts/legs_u.jsonl` | 893 graded Dabble legs with model p; 71 slips | Oct 21–Dec 25 | Dabble side, band and slip analysis |
| `CLA-055_scripts/legs_graded.jsonl` | 704 legs (315 with p and decimal) | Nov 28–Dec 11 | Dabble cross-check |

- **Leg classes** follow v2.2 stage F, applied to the series code:
  - `TOTAL` in the series gives `tail_total`;
  - `SPREAD` or `GAME` gives `team_line`;
  - a YES leg on a `…PROT` series gives `prot_yes`;
  - any other YES gives `unprot_yes_prop`;
  - a NO leg gives `player_no`.
  - CLA-715's `cls` field (player present or absent) mislabels many props as lines, so it is not used.
- **Unique legs.** A placed leg can sit on as many as 13 tickets. Every leg-level test uses the first placement of each leg (CLA-715's copy-inflation rule). SEs are clustered by event code. Ticket-level tests cluster by slate date.
- **Timing.** Placement time, tracker `t` and `tip` share one clock frame (Pacific wall clock read as UTC), so lead times are exact. For a `*PROT` leg, the last-quote time is the twin's tip minus its quoted lead.
- **No look-ahead.** Every rule uses the ask paid, or a quote stamped before tip, and the outcome is only the label. The drop-rule counterfactuals (§3.3) use a quote from *after* placement on purpose. They answer "what would a later requote have changed", and that information would exist at a later placement time.
- **Sports.** The placed panel covers NBA, NHL and NCAAB. NFL legs were excluded from CLA-715's panel, and December has no MLB or NCAAF Kalshi tickets with quote paths. Nothing here covers other sports.
- **Halves.** H1 is Dec 1–13 and H2 is Dec 14–23.

---

## 3. Results

### 3.1 Two-sided accounting of the v2.2 Kalshi block list on placed legs (P5, P10)

Each row is one first block reason, over unique legs. "Excess" is realised misses minus the misses implied by the ask.

| First block reason (stage F) | Unique legs | Events | Dates | Misses | Excess misses | Hit − ask, pp (z) | H1 / H2, pp |
|---|---|---|---|---|---|---|---|
| `NCAAB` | 634 | 184 | 10 | 112 | **+18.8** | −3.0 (−1.5) | −2.7 / −3.9 |
| `PROT_FLOOR_96` | 390 | 24 | 3 | 68 | **+19.7** | −5.0 (−1.9) | — / −5.0 |
| `PLAYER_NO_CEILING` | 2,132 | 137 | 13 | 251 | −3.0 | +0.1 (0.2) | −0.2 / +0.5 |
| `UNPROT_YES_PROP` | 723 | 94 | 13 | 112 | −0.3 | 0.0 (0.0) | +0.4 / −0.5 |
| DROP_BAND (ask under 0.85) | 120 | | | 24 | −0.7 | +0.5 | |
| **KEEP** | **219** | | 7 | **17** | **−3.1** | +1.4 (0.6) | |

KEEP legs by class:

| Class, sport | Legs | Dates | Ask | Hit |
|---|---|---|---|---|
| `prot_yes` (96c+), NBA | 39 | 2 | 97.5 | 100.0 |
| `tail_total`, NBA | 81 | 7 | 88.8 | 91.4 |
| `tail_total`, NHL | 26 | 5 | 91.2 | 96.2 |
| `team_line`, NBA | 53 | 6 | 88.7 | 88.7 |
| `team_line`, NHL | 20 | 6 | 91.4 | 85.0 |

Passed winners in DROP_BAND: tail totals bought under 85c (54 legs, ask 80.9) hit 85.2%, and team lines under 85c (66 legs, ask 78.2) hit 75.8%. Neither differs from its ask by more than its noise.

Reading:
- The whole excess on blocked legs (+35.2 misses) comes from two blocks that are already hard rules.
- The player NO and unprotected YES blocks remove **363 misses and about 2,490 winners**, and the asks had already priced those misses. On accuracy alone, these blocks neither help nor hurt the leg hit rate. Their cost shows up in the count (§3.8).
- **Ticket rescues are an artefact.** Applying the full v2.2 block list "rescues" 154 of the 189 tickets that had a miss, against 34 under the CLA-715 set. But 114 of those tickets keep no legs at all. Emptying a ticket is not a fix.

### 3.2 Placement-to-tip drift on placed legs (P2)

There are 1,471 unique pregame legs with a tracker quote after placement. "Fell 3c" means the last pre-tip mid sat 2.5c or more below the ask paid.

| Group | Legs | Hit | Ask | Last mid | Hit − ask (pp) | Hit − last mid (SE) | Fell 3c: n, hit − ask | Rest: n, hit − ask | H1 / H2 hit − ask |
|---|---|---|---|---|---|---|---|---|---|
| Player NO | 806 | 86.7 | 86.6 | 86.0 | +0.1 | +0.7 (1.5) | 43, **+3.9** | 763, −0.1 | −1.1 / +1.8 |
| Unprotected YES | 178 | 86.0 | 87.3 | 86.5 | −1.4 | −0.5 (2.1) | 7, +13.0 | 171, −2.0 | −1.2 / −1.8 |
| NCAAB | 367 | 82.8 | 85.6 | 84.7 | −2.8 | −1.9 (2.4) | 37, −7.8 | 330, −2.2 | −2.7 / −3.2 |
| `*PROT` (twin mid) | 120 | 77.5 | 86.4 | 83.8 | −8.9 | −6.3 (4.8) | 57, +0.9 | 63, −17.8 | — / −8.9 |

By drift bucket, over all 1,351 non-`*PROT` legs:

| Last mid − ask paid (c) | Legs | Hit | Hit − ask | Hit − last mid (SE) |
|---|---|---|---|---|
| −5 or lower | 7 | 85.7 | −0.3 | +4.3 (14.2) |
| −4 to −3 | 80 | 85.0 | −0.4 | +2.5 (4.5) |
| −2 to −1 | 856 | 85.2 | −1.5 | −0.4 (1.3) |
| 0 to +1 | 341 | 87.1 | +0.7 | +0.4 (2.0) |
| +2 or more | 67 | 83.6 | −1.5 | −3.9 (4.7) |

- Mids barely move after placement. 89% of legs (1,197 of 1,351) end between 2c below and 1c above the ask paid, which is mostly the half-spread.
- Legs that fell 3c did not miss more, except in NCAAB (37 legs, −7.8, SE 8.4), which is already blocked on Kalshi.
- On real tickets, the CLA-703 tracker result that "stale selection, not drift, is the shortfall" shows up as **no drift effect at all**.
- The player NO H1/H2 pattern (−1.1 then +1.8) has the same sign as CLA-703's selection shortfall, but it is a third of the size and within noise.
- The `*PROT` "rest" cell (−17.8, 63 legs) sits on few events and dates. Its SE is 9.4, and it is the PROT-under-96c effect seen through the twin (§3.3).

### 3.3 Two-sided counterfactual: what a late requote would have dropped (P3)

The rules are applied at the last pre-tip quote to the same 1,471 legs. "Rescued" means every miss on the ticket was dropped. 194 tickets had a miss.

| Rule at late requote | Legs dropped | Misses dropped | Winners dropped | Ask-implied misses | Excess | Tickets rescued | Legs dropped per ticket |
|---|---|---|---|---|---|---|---|
| Floor re-read: non-PROT under 0.85, `*PROT` twin under 0.96 | 573 | 129 | 444 | 110.9 | +18.1 | 12 | 4.9 |
| Non-PROT under 0.85 only | 455 | 102 | 353 | 94.6 | +7.4 | 10 | 3.6 |
| `*PROT` twin under 0.96 only | 118 | 27 | 91 | 16.3 | +10.7 | 2 | 1.3 |
| Fell 3c or more after placement | 144 | 20 | 124 | 20.2 | **−0.2** | 2 | 1.4 |
| Fell 3c, NCAAB only | 37 | 9 | 28 | 6.1 | +2.9 | 1 | 0.4 |

- **The twin-under-96 row is the existing `*PROT`-under-96c rule seen again.** Only 7 of the `*PROT` legs with a post-placement quote were bought at 96c or more, and all 7 hit.
- The non-PROT floor re-read is about +1.6 pp per dropped leg, at 3.5 winners lost per miss removed. That is close to CLA-725's tracker re-read result (+0.44 pp per leg, t 1.4) and is not promotable.
- **Drift itself (the fell-3c rule) is worth nothing.** No rule rescues more than 12 of 194 tickets, because the tickets carry about 5 misses each (§3.4).

### 3.4 Leg count: truncating each placed ticket to its K safest legs (P4)

For each K, take the K highest-ask legs of each ticket, one per event. "Cal" is realised clean minus predicted clean, where predicted clean is the product of asks. SEs are clustered by date.

| Leg set | K | Tickets | Dates | Clean | Predicted | Cal (SE) | Excess misses per ticket |
|---|---|---|---|---|---|---|---|
| All classes | 3 | 182 | 15 | .714 | .741 | −0.027 (0.042) | +0.02 |
| All classes | 5 | 165 | 14 | .521 | .592 | −0.071 (0.048) | +0.03 |
| All classes | 8 | 138 | 12 | .362 | .444 | −0.081 (0.060) | +0.06 |
| All classes | 12 | 100 | 11 | .240 | .308 | −0.068 (0.058) | +0.14 |
| All classes | 16 | 47 | 7 | .064 | .211 | **−0.148 (0.058)** | +0.83 |
| All classes | 24 | 13 | 3 | .000 | .122 | −0.122 (0.007) | +1.04 |
| **CLA-715 rule-clean** (no NCAAB, no unprot YES, `*PROT` 96c+, pregame) | 3 | 151 | 13 | .715 | .716 | **−0.000 (0.033)** | −0.02 |
| same | 5 | 118 | 10 | .602 | .573 | +0.028 (0.042) | −0.12 |
| same | 8 | 68 | 9 | .471 | .392 | +0.079 (0.073) | −0.10 |
| same | 12 | 17 | 6 | .353 | .437 | −0.085 (0.094) | +0.01 |
| Player NO only | 3 / 5 / 8 / 12 | 138 / 106 / 59 / 15 | 13 / 10 / 9 / 4 | | | −0.018 / −0.001 / +0.087 / −0.095 | |
| v2.2 Kalshi-eligible | 1 / 2 / 3 / 4 / 5 | 76 / 70 / 57 / 47 / 29 | 8 / 8 / 8 / 7 / 6 | | | −0.061 / −0.045 / −0.085 / −0.084 / +0.028 | |

By half, all classes, Cal at K = 3 / 5 / 8 / 16:
- H1: −0.014 / −0.049 / −0.074 / −0.142.
- H2: −0.044 / −0.106 / −0.093 / −0.170.

The actual tickets, grouped by the product of their asks:

| Ask-implied P(clean) | Tickets | Wins | Ask-implied wins | Mean legs |
|---|---|---|---|---|
| 0.02 or more (50x or less) | 34 | 1 | 4.96 | 24 |
| 0.005–0.02 (50x–200x) | 63 | 0 | 0.66 | 31 |
| under 0.005 (200x or more) | 93 | 0 | 0.15 | 48 |
| **All** | **190** | **1** | **5.76** | **38.1** |

- **On rule-clean legs, the product of asks is an honest ticket probability up to about 8 legs.** CLA-703's "show ∏`p_fresh`" spec is therefore safe for short rule-clean tickets.
- Mixing in blocked classes produces an error that grows with K. It is about 15 points at 16 legs, in both halves.
- Tickets of 24 or more legs, where most of the money went, sit in the region where nothing can be calibrated on this sample: 13 tickets, 3 dates.
- The tickets priced at 50x or less are the only ones with meaningful expected wins. They produced 1 win against 4.96 expected (Poisson tail about 0.04 if independent).

### 3.5 `requote_priority` forward check on placed legs (P7)

There are 452 unique pregame legs with both a hazard value and a post-placement quote. A "mover" is a leg whose last mid sat 3c or more below, or 2c or more above, the ask paid.

| `hz` bucket | Legs | Mean `hz` | Fell 2.5c+ below ask | Movers |
|---|---|---|---|---|
| under 0.07 | 102 | .042 | .108 | .176 |
| 0.07–0.15 | 253 | .071 | .146 | .194 |
| 0.15 or more | 97 | .168 | **.010** | **.052** |

Queue check, on 5 dates with 10 or more legs: sorting each date's legs by `hz`, highest first, puts **29 of 71 movers (40.8%)** in the first half. That is below the 50% random baseline and the 60% target in CLA-703 §7.5.

The placed-leg move is measured against the ask paid, not CLA-703's first-to-last mid, so the definitions differ. Even so, the top hazard bucket held the fewest movers, so the ordering points the wrong way here.

**Spec change:** order requotes by tip time, earliest first. Keep `move_hazard` as a logged field only.

### 3.6 Placement lead time (P8)

Unique legs by minutes from placement to tip:

| Lead | Legs | Dates | Hit | Ask | Hit − ask (SE) |
|---|---|---|---|---|---|
| In play (under 0) | 228 | 8 | 87.3 | 90.1 | −2.9 (1.7) |
| 0–90 min | 858 | 9 | 90.6 | 89.0 | **+1.6 (1.1)** |
| 90–240 min | 939 | 10 | 84.0 | 86.7 | −2.7 (1.4) |
| over 240 min | 542 | 9 | 82.8 | 84.5 | −1.7 (2.0) |

The same split for player NO (0–90, 90–240, over 240) is +2.9 (1.2), −0.7 (2.0) and −1.8 (3.0). For unprotected YES it is +0.4, −3.8 and −3.6.

Two contrasts of 0–90 min against more than 90 min, each comparing mean (hit − ask):

| Contrast | Units | Legs (late / early) | Mean difference, pp (SE) | Positive units |
|---|---|---|---|---|
| Within date | 8 dates | 650 / 1,335 | **+5.0 (1.4)** | 7 of 8 |
| Within date, non-NCAAB | 7 dates | 560 / 772 | +5.2 (1.4) | 7 of 7 |
| Within date, player NO | 7 dates | 428 / 534 | +3.5 (1.8) | 5 of 7 |
| **Within event** | 26 events, 6 dates | 201 / 300 | **+2.0 (3.3)** | 14 of 26 |
| Within event, player NO | 22 events | 147 / 179 | −2.4 (3.8) | 10 of 22 |

- A ticket is placed at one moment, so inside a ticket the lead is set by each game's tip time. Early-placed legs are therefore mostly legs on later games. Across dates, those games tipped on average 78 minutes later than the late-placed legs' games.
- Holding the event fixed removes most of the gap. The date-level +5 pp is a **game-composition** effect: which games tip late, or which games were chosen for which wave. It is not evidence that prices went stale. With 26 events the within-event SE of 3.3 cannot rule out a real +5, so this is "not shown", not "zero".
- No placement-timing rule is proposed beyond v2.2's existing requote in the injury window. A `lead_min` field is added to the post-mortem schema (§6).

### 3.7 Same-event stacking on placed tickets (P9)

| Legs per ticket × event | Groups | P(any miss) | Independent prediction | Misses per group | Predicted misses | Share of missing groups with 2+ misses |
|---|---|---|---|---|---|---|
| 1 | 1,029 | .194 | .162 | 0.19 | 0.16 | 0 |
| 2–3 | 654 | .313 | .317 | 0.36 | 0.36 | .141 |
| 4+ | 649 | .562 | .520 | 0.94 | 0.79 | .422 |

By sport, for groups of 2 or more legs (P(any miss) against the independent prediction): NBA .491 against .456, NCAAB .291 against .234, NHL .418 against .460.

- Misses cluster inside an event: 42% of missing 4+ groups miss twice or more. But for a parlay only the first miss matters, and P(any miss) is over-predicted by about 3–4 points whether the event carries 1 leg or 4+.
- **Stacking adds no failure of its own.** The general overstatement comes from leg class (§3.1).
- v2.2's one-leg-per-event rule is still worth keeping for exposure, but on this evidence it does not raise the hit rate. CLA-703 defect 8 (count anchors first, then one booster per event on a different player) remains the right v2.3 change.

### 3.8 How many rule-clean legs exist, and what multiplier they reach (P11, P12)

**Legs needed for a fair multiplier M at a mean leg probability p̄,** n = ln M / −ln p̄:

| M | p̄ = 0.90 | 0.93 | 0.96 | 0.975 |
|---|---|---|---|---|
| 50x | 37 | 54 | 96 | 155 |
| 100x | 44 | 63 | 113 | 182 |
| 250x | 52 | 76 | 135 | 218 |
| 1,000x | 66 | 95 | 169 | 273 |

v2.2 anchors are 96c+ `*PROT` YES legs and boosters run 85–97c. With one leg per event and about 8 eligible events per date, no rung of 50x or more is reachable.

**v2.2 KEEP legs from the placed universe, one ticket per date** (highest ask per event, budget rule):

| Date | KEEP events | Target 0.75: legs, pred, clean | Target 0.50: legs, pred, clean | Full pool: pred, clean |
|---|---|---|---|---|
| Dec 8 | 12 | 6, .775, 1 | 10, .555, 0 | .429, 0 |
| Dec 11 | 5 | 3, .813, 1 | 5, .688, 1 | .688, 1 |
| Dec 16 | 4 | 2, .818, 1 | 4, .598, 1 | .598, 1 |
| Dec 18 | 6 | 2, .801, 1 | 5, .527, 1 | .448, 0 |
| Dec 21 | 15 | 6, .783, 1 | 12, .501, 0 | .345, 0 |
| Dec 22 | 3 | 3, .848, 1 | 3, .848, 1 | .848, 1 |
| Dec 23 | 12 | 12, .783, 1 | 12, .783, 1 | .783, 1 |
| **Total** | mean 8.1 | **7 clean of 7, 5.62 predicted** | **5 of 7, 4.50 predicted** | **4 of 7, 4.14 predicted** |

- On these 7 dates, rule-clean tickets are calibrated, or slightly conservative. Their fair multiplier is **1.2x–2.9x**.
- That is the dollar trade: about $3.11 back on a clean $2.50 ticket at target 0.80, against a 1-in-185 shot at about $460.
- KEEP legs here are only the eligible legs that were actually placed. The real eligible pool is larger, especially 96c+ `*PROT` anchors. Even so, at p̄ = 0.975 a 50x ticket needs 155 independent legs.
- **Cross-check with CLA-735** (a sibling finished mid-run). Its strict mirror of the placer's G7 rules blocks game-total NO legs that are not tail-certified, period (1H/1Q) NO legs and NHL puck-line NO legs. CLA-703's stage F keeps all three.
  - Of my 219 KEEP legs, 72 are of those kinds: NBA total NO 30, NHL total NO 20, NHL spread NO 16, period NO 6. So strict KEEP is about 147 legs, and every multiplier above is an upper bound.
  - Against the whole strict pool (not just placed legs), CLA-735 reached 100x on only 2 of 9 slates. That is the same conclusion: supply binds, not selection.
  - **v2.3 must import CLA-735's `g735_strict_g7.jq` class rules into stage F** (C9 in §4).
- **Stage L on the 190 real tickets:** every one is `LADDER_INFEASIBLE`.
  - Median fair target multiplier: 185x (quartiles 72x and 768x).
  - Median reachable multiplier: 1.0x (no KEEP leg). Maximum: 3.2x.
  - Block counts over the ticket-legs: 3,715 `PLAYER_NO_CEILING`, 1,173 `NCAAB`, 905 `UNPROT_YES_PROP`, 888 `PROT_FLOOR_96`, 149 DROP_BAND, 403 KEEP.

### 3.9 Dabble post-mortem (`STALE_SENSITIVE`, 16-leg accuracy)

`CLA-088_scripts/legs_u.jsonl`: 893 graded legs with a model probability, 71 slips, Oct 21–Dec 25. SE is clustered by event.

| Cell | Legs | Hit | Model p | Hit − p (SE) |
|---|---|---|---|---|
| Less, all | 718 | 66.0 | 69.8 | −3.7 (1.8) |
| Less, Oct–Nov | 507 | 66.7 | 73.0 | **−6.3 (2.1)** |
| Less, December | 211 | 64.5 | 61.9 | +2.5 (3.4) |
| More, all | 175 | 65.1 | 58.4 | +6.7 (3.6) |
| p under 0.75 | 654 | 61.5 | 61.8 | −0.3 (2.0) |
| p 0.75–0.85 | 146 | 69.9 | 78.7 | **−8.8 (3.9)** |
| p 0.85 or more | 93 | 90.3 | 90.4 | −0.1 (3.0) |

- **Slips.** 71 slips, of which 31 have all 16 legs graded with a model probability; the rest are missing grades, which says nothing about slip size. They averaged 4.30 misses against 4.08 predicted. 4 were clean, 16 had 1 miss or fewer, and 24 had 2 or fewer.
- **"Less" picks** produced 80.0% of misses from 80.4% of legs, so they do not concentrate slip failures.
- **Cross-check** on CLA-055's 315 legs (Nov 28–Dec 11, 20 slips): less −2.1 (SE 3.8), more +1.5 (SE 5.3), 5.85 misses against 5.72 predicted.
- **Reading:**
  - The Dabble failure is the probability level of the legs. About 73% of historical legs sat under 0.75, where a 16-leg slip is clean about 0.1% of the time. Freshness has nothing to do with it.
  - The model overstated the 0.75–0.85 band by 8.8 pp, and the 0.85+ band was calibrated. **v2.2 stage D's 0.85 floor is supported.**
  - `STALE_SENSITIVE` stays as a tag with no action. It cannot be tested for freshness on Dabble, because Dabble legs have no Kalshi quote path.
  - The October–November "less" overstatement turned positive in December. That matches CLA-703's player NO regime change around mid-December.

---

## 4. Specification changes: Booster Count v2.3 (against CLA-703 v2.2)

| # | Item | v2.2 | v2.3 | Evidence |
|---|---|---|---|---|
| C1 | **Ladder feasibility (new stage L)** | none | Before stage T, compute `max_mult_eligible` = 1 / ∏`p_fresh` over KEEP legs, best leg per event. If the requested rung exceeds it, return `LADDER_INFEASIBLE` and build no ticket. Report the reachable rung and `k_needed`. Never fill a rung with blocked classes | §3.1, §3.4, §3.8 |
| C2 | Headline probability | ∏`p_fresh` even under STALE (defect 13) | `predicted_clean_fresh = null` unless `prob_status == "FRESH"` | CLA-703 §5.3 |
| C3 | Calibration scope | implicit | Label ∏`p_fresh` `CALIBRATED_RANGE` only if n_legs ≤ 8 and every leg is KEEP; otherwise `UNCALIBRATED_COUNT` | §3.4 |
| C4 | Requote order | `requote_priority` = cell hazard | Earliest tip first, then ticker; `move_hazard` logged only | §3.5 |
| C5 | Late drop rules | not in v2.2 | Fell-3c and late floor re-read rules tested and **rejected** (excess −0.2; +7.4 for 353 winners) | §3.3 |
| C6 | Anchors and boosters | shared budget | Count anchors first (96c+ `*PROT` YES, one per player); then one booster per event, not on an anchor's player; then the budget. Unchanged from CLA-703 defect 8. Stacking is not penalised | §3.7 |
| C7 | Post-mortem fields | v2.2 | Add `lead_min`, `post_drift_c`, `first_block_reason`, `ladder_status`, `fair_mult_at_ask` | §3.2, §3.6 |
| C9 | Stage F class rules | `TOTAL` / `SPREAD\|GAME` substring classes (CLA-703 defect 5) | Use CLA-735's strict G7 mirror: block game-total NO unless tail-certified, period (1H/1Q) NO and NHL puck-line NO, matching `fast_parlay_placer.py` | §3.8 cross-check; CLA-735 |
| C8 | Dabble | 16 legs exactly, 0.85–0.97 band | Unchanged. Add a shadow tag `DABBLE_MID_BAND` for legs between 0.75 and 0.85 that are offered but dropped, so the −8.8 pp band is tracked forward | §3.9 |

Stage L pseudocode:

```
stage L (input: ticket {c, d, protected_picks, target_mult, legs[stage-F rows]}):
  E = KEEP legs; best p_fresh per event; sort by p_fresh desc
  max_mult_eligible = 1 / product(E.p_fresh)
  walk E adding legs until 1/product >= target_mult -> k_needed, pred_clean_at_target
  status = PROTECTED_PICKS_REQUIRED if protected_picks != true
         ; OK if reached
         ; LADDER_INFEASIBLE otherwise (no ticket; tell Blaine the reachable rung)
  block_counts = histogram of first kalshi_block reason (or decision) over input legs
```

---

## 5. Prototype

| File | Executed? | What |
|---|---|---|
| `stage_l_ladder_check.jq` | yes (jq), on 4 fixtures and 190 real tickets | Stage L (C1) |
| `fixtures_ladder.jsonl` → `expected_ladder.jsonl` | yes | The test oracle |
| `replay_placed_stage_f.jsonl` | yes | CLA-703 stage F run unchanged on 7,233 real ticket-legs (venue kalshi, ask paid as a fresh requote) |
| `replay_placed_ladder.jsonl` | yes | Stage L shadow rows for the real tickets |

**Fixture results** (all as intended):

| Fixture | Input | Output |
|---|---|---|
| L01 | 6 KEEP legs at 0.90 on distinct events, 1 blocked leg, target 1.6x | `OK`, `k_needed` 5, pred 0.5905, max 1.88x |
| L02 | Two KEEP legs on one event, one other event, one NCAAB, one DROP_BAND, target 50x | `LADDER_INFEASIBLE`, 2 events, max 1.07x |
| L03 | `protected_picks: false` | `PROTECTED_PICKS_REQUIRED`, even though feasible |
| L04 | Only an unprotected YES prop | `LADDER_INFEASIBLE`, 0 events, max 1.00x |

**Replay caveats.**
- Stage F used `k_mid_now` = ask paid with `requote_age_s` = 0, because the placer's ask was live. Width was unknown for 3,116 of 4,218 unique legs and was set to 1c, so width never forced a REQUOTE.
- `target_mult` is the fair multiplier at the asks paid, a proxy for the requested rung. The actual RFQ multiplier is not in the panel.
- Some tickets miss NFL or void legs, so their target is understated (the minimum was 1.4x). That only makes the feasibility failure conservative.

No Python port is written for stage L. It is about 20 lines, and the jq body plus four fixtures are the reference. A port belongs with the v2.2 port (CLA-703 D5) once Python can run.

---

## 6. Shadow output schemas

**`cla734.ladder_check.v1`** (one per ticket attempt, beside `cla703.ticket_count.v22`):

```json
{
  "schema": "cla734.ladder_check.v1", "c": "D29a-01", "d": "2026-12-29",
  "target_mult": 100.0, "n_legs_in": 41, "n_keep_events": 6,
  "max_mult_eligible": 1.74, "feasible": false, "k_needed": null, "pred_clean_at_target": null,
  "status": "LADDER_INFEASIBLE",
  "block_counts": {"KEEP": 9, "PLAYER_NO_CEILING": 18, "UNPROT_YES_PROP": 6, "PROT_FLOOR_96": 5, "DROP_BAND": 3}
}
```

**Post-mortem leg fields** (appended at settlement to `cla703.leg_features.v22` rows):

```json
{
  "lead_min": 212, "post_drift_c": -1.5, "first_block_reason": "PLAYER_NO_CEILING",
  "outcome": 1, "ask_paid": 0.89, "k_mid_last_pregame": 0.875
}
```

**Post-mortem ticket fields:** `ladder_status`, `fair_mult_at_ask`, `n_legs`, `excess_misses` (realised minus Σ(1 − ask)), `excess_by_reason` (map), and `calibration_scope` (`CALIBRATED_RANGE` or `UNCALIBRATED_COUNT`).

The pre-bet audit should refuse to quote a ticket probability unless `ladder_status == "OK"` and `prob_status == "FRESH"`.

---

## 7. Promotion criteria and multiple testing

Nothing goes live without Blaine's explicit yes.

1. **Stage L (C1)** is a fail-closed guard and a counting identity, not an edge. It needs no t-stat. It needs Blaine's decision on the trade in §0: rule-clean tickets at 1.2x–2.9x, or keep building 50x–1000x tickets that the standing rules cannot fill.
   - Shadow it for 10 slates.
   - Report the share of requested rungs that are infeasible, and the reachable rung per slate.
2. **C3 calibration scope.** Over 30 or more forward slates, rule-clean tickets of 8 legs or fewer must show |realised clean − ∏`p_fresh`| ≤ 0.05 per ticket, by half and by class (the CLA-703 §7 rules).
3. **C4 requote order** needs no promotion. Forward-log the share of movers reached in the first half of the queue, earliest tip first.
4. **Rejected items stay rejected** unless a new hypothesis is logged: the late fell-3c drop, the late floor re-read, hazard ordering, a placement-lead timing rule and a stacking penalty.
5. **The ledger** (`ledger_entry_cla734.json`) records about 150 looks over 13 programs, so the Bonferroni bar is about |z| ≥ 3.6. None is promoted.

| Cell | z | Why it does not qualify |
|---|---|---|
| Within-date late placement +5.0 pp | 3.6 | Within event +2.0 (SE 3.3); game-composition confound |
| Dabble "less", Oct–Nov, −6.3 pp vs model | −3.0 | Reversed in December (+2.5); model p, not market |
| Rule-clean placed legs, H1, +7.1 pp | 3.0 | 49 legs; H2 +0.1 on 288 |
| All-class K = 16 calibration −0.148 | −2.6 | Explained by blocked classes; 7 dates |
| `PROT_FLOOR_96` −5.0 pp | −1.9 | Already a hard block |

---

## 8. Maya (red-team) review

1. **The placed panel is a selected sample.** These are the legs the bot chose, and tickets share legs. Leg tests are de-duplicated, but ticket-level cells (§3.4, §3.8) rest on 7 to 15 dates with heavy overlap between tickets. A date SE of 0.04–0.06 on calibration is the honest scale.
2. **The 7-for-7 clean result at target 0.75 (§3.8) is 7 tickets.** It shows the spec does not overstate. It is not evidence of an edge.
3. **The `*PROT` twin read assumes CLA-303** (protected mid equals standard mid). It covers only 193 of 429 `*PROT` legs, and only 7 legs bought at 96c+ have a post-placement quote. Every `*PROT` drift cell is thin. The `*PROT`-under-96c finding itself comes from CLA-296 and CLA-715.
4. **Ask against mid.** Placed-leg drift is measured from the ask paid to the last mid, so about 1c of every "fell" is the half-spread. The 3c threshold allows for that, but bucket edges near zero mix spread and movement.
5. **Within-event power is low** (26 events). The +5 pp within-date gap could partly be real staleness. The test cannot separate staleness from game choice below about 6 pp.
6. **`target_mult` is a proxy.** The real rung came through RFQ pricing with a markup (CLA-290, CLA-311). The infeasibility verdict does not depend on it: no ticket reaches even 3.3x on KEEP legs.
7. **Coverage.** NFL, MLB and NCAAF are absent from the placed-and-tracked panel. The count arithmetic (§3.8) holds for every sport, but the class excesses are NBA, NHL and NCAAB only.
8. **Dabble probabilities are model outputs,** not market mids. The band result says the model overstated 0.75–0.85 legs. It does not test the market.
9. **Stage F is looser than the placer.** It keeps 72 legs that CLA-735's strict G7 mirror blocks (§3.8). KEEP calibration (17 misses against 20.1 expected) and every reachable multiplier are therefore upper bounds. The infeasibility verdict only gets stronger.
10. **Drift results differ from CLA-735 by definition.** CLA-735 found legs that moved before placement still miss 7.9 pp against their last mid. My drift is measured *after* placement and is null. The two agree that a requote cannot fix a leg that has already moved: the fix is to pick a different leg, not to reprice the same one.

---

## 9. Sora (open exploration): three contrarian hypotheses

These are for `research/dreamer/CONTRARIAN_BACKLOG.md`. This worker writes only its report.

1. **Late-tip penalty (circadian and travel).** The date-level gap of +5 pp for late placements fades within event, which points at *which games* miss: those that tip later in the Pacific evening.
   - Test, walk-forward on the tracker panel (c703, NBA/NHL props): hit − last mid by tip hour (ET 7:00, 7:30–8:30, 9:00+) and by away-team time-zone shift, with event-clustered SEs.
   - If a late-tip cell sits 3 pp or more under its mid in both halves, it becomes a ranking feature for anchors, not a haircut.
2. **Slate shock and cross-day rollover.** Ticket-level calibration errors are date-clustered (§3.4), which suggests a common per-slate shock.
   - A $10 rollover across days at about 1.25x per day reaches 3x in 5 days with independent slates. A same-slate 3x ticket carries the shock.
   - Test: estimate the intra-date correlation of leg residuals (y − ask) on placed legs, then compare P(5-day rollover clean) with P(one same-day ticket of equal multiplier) in a block bootstrap by date.
3. **Order-statistic curse inside a ticket.** Truncating to the highest-ask legs over-predicted more as K grew, but only when blocked classes were present.
   - Test, unique legs: (y − ask) by rank within the ticket's ask order, controlling for class.
   - If the top ranks are over-quoted only in NCAAB and in `*PROT` under 96c, the existing blocks already cover it. If the effect also appears in rule-clean legs, ranking should use the mid minus a rank penalty.

---

## 10. Devon: build list (proposals for Blaine; nothing is wired)

| # | Item | Where (proposal) | Size |
|---|---|---|---|
| D1 | Stage L ladder check before every ticket. Show "reachable rung = X" when the requested rung is infeasible | placer dry-run summary, pre-bet audit | small |
| D2 | Null the headline probability unless FRESH; add `calibration_scope` | stage T, pre-bet audit | small |
| D3 | Order requotes by tip time | prewarm or placer helper | small |
| D4 | Settlement-time post-mortem fields (§6) and a running ledger of ask-implied against realised wins per rung (CUSUM) | loss autopsy | small |
| D5 | Shadow-track `DABBLE_MID_BAND` | Dabble builder | small |
| D6 | Carried from CLA-703 (D5–D7): run the v2.2 Python tests; fix `prop_max_age_min=720.0` and the snapshot-age check on `load_consensus_totals`; log real `*PROT` quote paths | research or production; Blaine's call | small to medium |

---

## Appendix: answers to the brief's priority list

| Priority | Finding |
|---|---|
| Protected star floors | `*PROT` YES under 96c: −5.0 pp, +19.7 excess misses (already blocked). 96c+ KEEP anchors: 39 legs, 0 misses (2 dates). Reaching 50x at 96c+ needs 96 or more independent legs |
| Right-tail breakouts | Not tested here: no placed right-tail YES legs were rule-clean |
| Independent extreme tail-total or spread boosters | KEEP tail totals: NBA 81 legs at 91.4% against 88.8 ask; NHL 26 at 96.2% against 91.2. Team lines are at their ask. Counts per date (about 8 events) cap the multiplier |
| Dabble 16-leg accuracy | Leg level is the failure (about 73% of legs under 0.75). The 0.75–0.85 band runs −8.8 pp; the 0.85 floor is supported; "less" picks are not over-represented in misses |
| Combo multiplier efficiency | Placed tickets returned about $0.43 per $2.50 at fair pricing; rule-clean tickets of 8 legs or fewer are calibrated but reach only 1.2x–2.9x |
| Pre-bet and post-mortem auditing | Stage L plus the §6 fields; `prob_status` plus `calibration_scope` gate the quoted probability |
