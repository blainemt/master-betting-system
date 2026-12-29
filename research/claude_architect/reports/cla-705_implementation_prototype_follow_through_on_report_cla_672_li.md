# CLA-705: Implementation prototype, follow-through on CLA-672 (Live and Sharp-Market Integration: Source status), pass 2

Claude Architect, Worker 4. December 28, 2026, 07:40 to about 08:10 AM PT. Research, spec and prototype only. I placed no bets and created no RFQs. I made no production edits, daemon restarts, commits or pushes, and opened no SQLite database.

**Holdout.** No result for a game dated December 27 or later was read. The Dec 27–28 files used here are placement records (`data/real_bets/2026-12-2{7,8}_*.json`) and pool and rung snapshots, and only their decision-time fields were read: prices, flags, timestamps, injury labels. Every outcome-based number ends on December 26.

**Tooling.** `python3` needs approval in this worker shell, so every number comes from inline `jq` stages. Those stages **were executed**: the v3 gate on 26 leg fixtures and 5 ticket fixtures (all pass), on 2,682 forward ticket-legs, and on the 04:31 pool and rung files. The Python port `CLA-705_scripts/cla705_source_status_v3.py` mirrors them, and its `--selftest` asserts equality with the stored jq outputs. The port **has not been executed**. Exact programs are in `CLA-705_scripts/README.md`.

---

## 0. Bottom line

CLA-646 wrote the source-status gate, and CLA-672 found its index error and wrote v2. CLA-695 then showed in time order that the gate works as a *filter*: kept legs are calibrated, blocked legs run −3 to −7 pp. **None of the three prototypes had ever run.** This pass runs the gate (now v3), adds three fixes and two new tests, and applies it to the first two forward slates.

1. **The gate now runs, with tests.** `stage_v3_gate.jq` gives the same decision, gate and `p_leg` as expected on 26 of 26 leg fixtures, covering every gate, every boundary (96¢ exactly, 5 min to start exactly, 8¢ width exactly, bid exactly 0.30) and the Dabble path. The ticket stage passes 5 of 5, including a Dabble slip of 16 legs (PASS) and one of 15 (BLOCK). Three defects were fixed:
   - **D10 (late start).** A leg with no Odds API commence fell back to the Kalshi start even when another leg of the same game had the commence time. 84 forward ticket-legs carried a Kalshi start 170–180 min late.
   - **D11 (Dabble).** The `*PROT` rules blocked Dabble legs. They now apply only to Kalshi paths.
   - **D12 (NO ceilings).** v2 had no rule for player NO ceilings, which the standing orders ban on Kalshi tickets.
2. **Forward shadow on Dec 27–28: the gate would have sent every ticket back for a rebuild.** That is 38 placed tickets with 2,682 ticket-legs and a total stake of **$130.45**.
   - **Decision: REBUILD on 38 of 38.**
   - **G5 (`*PROT` YES under 96¢): 1,545 ticket-legs on 34 tickets.** That is $117.08 of stake: 24 of the 28 Dec 27 tickets ($67.51) and all 10 Dec 28 tickets ($49.57). It includes 56 ticket-legs under 80¢: 19 unique legs, mostly the Dec 28 `D28_CONV_*` tickets, with asks from 65¢ to 77¢ (Rudy Gobert 2+ assists at 66¢, Christian Braun 2+ assists at 65¢).
   - **G0 player NO ceilings: 180 ticket-legs** on the four `D27_NBA_NO90_*` tickets. All of them are labelled `owner_requested_high_ceiling_no`.
   - **G1: 8 legs placed 4 minutes before the start of OKC @ HOU**, on `D27_PROT_A_1000X` and `D27_PROT_B_1000X`.
   - CLA-695 measured how such legs price against outcomes. Its per-class EV table (PASS 1.003, G5 0.921, G1 0.947) puts the median ticket's expected payout at **3.5% of fair on Dec 27 and 10.8% on Dec 28**. That is an extrapolation from Dec 1–26 outcomes, not a measured result; the Dec 27+ results stay sealed.
3. **Timing note for Blaine.** 23 of the 38 tickets ($88.69) were placed after the 12:36 PM PT Dec 27 research-only override in `CLAUDE.md`:
   - `D27_NBA_NO90/YES90` at 1:39–1:45 PM;
   - `D27_PM_PROT` at 2:42 PM;
   - `D28_OPEN` at 4:32 AM;
   - `D28_CONV` at 6:43 AM.

   All 38 records carry `prebet_audit_verdict: BLOCK` and `placed: true`. The `owner_requested_*` leg types suggest some of these were requested directly. I cannot see the request from here, so I am reporting the timing, not judging it.
4. **Supply is the binding constraint, and it decides the ladder.**
   - **The 04:31 pool.** 62 of its 171 legs PASS: 17 `*PROT` YES at 96¢+, 20 game lines and 25 team totals. Using every PASS leg gives only 35.5×.
   - **The prebuilt rung files.** The 100×, 250×, 500× and 1000× files keep 11.5×, 15.5×, 22× and 35.5× of multiplier once G5 legs are removed. Every high rung on disk depends on sub-96¢ protected floors.
   - **Across all 88 pool snapshots (Dec 26–28)**, with asks ≥ 85¢ and one leg per player:
     - with **at most 2 non-prop legs per game**, the median PASS-only ceiling is **10×**, and 100× is reachable in 1 snapshot of 88;
     - with no per-game cap, the median is 166×, and 500× is reachable in 27 of 88 snapshots and 1000× in 18. That height comes from stacking spread and team-total rungs of the same game, which are nested and correlated legs.
     - At asks ≥ 90¢, no snapshot reaches 500×.
5. **Re-quote after news is worth doing, but the "unabsorbed" trigger is the wrong selector (new test, NBA tracker, Dec 3–26).** Re-reading the book at tip − 15 instead of using the tip − 60 quote lowers Brier by 0.0002 overall (t −1.67, n 14,230, 112 games).
   - The gain sits in legs whose team had news that was **already absorbed**: ΔBrier −0.00041, t −2.93, negative in all three date thirds.
   - It does **not** sit in "unabsorbed" legs (news after the leg's last quote change): ΔBrier −0.00024, t −0.36, with the sign flipping by fold. Those legs do move about twice as much (1.0¢ vs 0.6¢).
   - Every gain is under 0.5% of Brier, and no hit rate moves by more than 0.5 pp.
   - **Rule: re-read every leg within 60 s of submit (Q2) and price it at the new mid. Q3 ("news since last change") becomes telemetry.**
6. **v3 against v2 on December outcomes (CLA-695 placed panel, Dec 1–26).**
   - v3 keeps 773 ticket-legs: +1.2 pp vs the ask (SE 1.8), Brier 0.0754.
   - At 90¢+, v3 keeps 416 ticket-legs: 99.5% hit vs a 95.3¢ ask, +4.2 pp (SE 0.5).
   - The 4,387 legs that v3 newly blocks are player NO ceilings. They are **exactly calibrated** (87.6% hit vs 87.6¢; +0.1 pp, SE 1.2; at 90¢+ −0.1, n 1,963).
   - So D12 removes supply, not edge. When Blaine explicitly asks for NO ceilings, an owner override can downgrade that one reason to telemetry. The evidence says those legs are worth their ask, before the RFQ markup.
7. **RFQ markup, forward.** Fill-to-fair on the 38 forward tickets had a median of 0.669. In log terms the per-leg markup was −0.012 to −0.019 (the CLA-577 figure was −0.0137). A 100-leg ticket therefore gives up about 70% of fair value before a single leg is played. Fewer, cleaner legs is the efficient direction.

**Promote nothing.** No leg probability is raised or lowered anywhere. `p_leg` is always the in-force mid. The v3 gate is ready for Blaine's review as a shadow pre-bet check.

---

## 1. What this pass adds

| Earlier | Did | Left open | This pass |
|---|---|---|---|
| CLA-646 | gate spec G0–G7, NEWS-ABS-1 | prototype never run | — |
| CLA-672 | `p1` index error; v2 with fixes D1–D9; jq emulation on pools | v2 never executed; Q3 "news since last change" re-quote untested | **v3 executed** with fixtures; **Q3 tested on outcomes** (§3) |
| CLA-695 | gate scored in time order on Dec 1–26 placed and tracker legs; G5 96¢ held out of sample on 3 slates | port never executed; no forward slate; no builder-supply view | **forward shadow on Dec 27–28 placements** (§2); **PASS supply and rung audit** (§4); NO-ceiling rule scored (§5) |

---

## 2. Forward shadow: v3 on the 38 Dec 27–28 placed tickets (decision-time only)

Input: every `data/real_bets/2026-12-27_D27_*.json` and `2026-12-28_D28_*.json`. Each leg was normalised with the start time (Odds API commence, else Kalshi `start_utc`, then the game-level fix D10), its ask, bid, phase, protected flag, ticket `protected_picks` and injury label. Each leg's decision time is the placement `ts_pt`. No result or settlement field was read.

### 2.1 Leg decisions

| First gate | Ticket-legs | Unique legs | Notes |
|---|---|---|---|
| PASS | 949 | — | 302 `*PROT` YES at 96¢+, 312 game lines, 239 team totals, 54 game totals, 42 period lines |
| G5 `*PROT` YES under 96¢ | 1,545 | 313 (of 366 unique protected YES legs) | 1,552 legs carry the reason; 7 of them hit G0/G1 first |
| G0 player NO ceiling | 180 | — | all `owner_requested_high_ceiling_no` (`D27_NBA_NO90_*`) |
| G1 started / ≤ 5 min | 8 | 8 | OKC @ HOU, placed 4 min before the commence time; 7 `*PROT` floors and 1 moneyline |
| C2 no status (secondary reason) | 27 | — | protected floors with no injury label; all are also blocked by G5 |

No G2, G3 or G4 fired: the placer already filters empty, one-sided and wide books. No player was listed Out, Doubtful or Questionable (labels: 1,862 "Not listed", 145 "Active", 675 none).

`*PROT` YES ticket-legs by ask:

| Ask | < 80¢ | 80–84¢ | 85–89¢ | 90–92¢ | 93–95¢ | 96¢+ |
|---|---|---|---|---|---|---|
| Ticket-legs (unique) | 56 (19) | 12 (6) | 289 (106) | 576 (101) | 619 (95) | 302 (57) |
| CLA-695 Dec 21–26 hit − ask for this band | −6.6 (< 90¢) | | | −5.9 | −11.0 (94–95¢) | +1.5 to +4.0 |

### 2.2 Ticket roll-up (`r2_fwd_tickets.jsonl`)

| Slate | Tickets | Stake | Tickets with G5 legs | G5 stake | Median filled multiple | Median PASS-only multiple | Median shadow EV factor |
|---|---|---|---|---|---|---|---|
| Dec 27 | 28 | $80.88 | 24 | $67.51 | 311.6× | 7.1× | 0.035 |
| Dec 28 | 10 | $49.57 | 10 | $49.57 | 164.0× | 5.4× | 0.108 |

- Ticket decision: **REBUILD on all 38**.
- The four `D27_NBA_NO90_*` tickets are blocked only by G0 NO-ceiling legs. If the owner override applies, they become PASS, and their shadow EV factor is about 1.0 before the RFQ markup.
- `D28_CONV_500X` and `D28_CONV_1000X` are 26 and 27 legs, **all of them** `*PROT` YES under 96¢. They are the extreme case: the whole posted multiple came from cheap protected floors.

How to read the EV factor: it is Π over legs of CLA-695's per-class hit ÷ price (PASS 1.003, G5 0.921, G1 0.947, other 1). It is a shadow forecast of realized payout ÷ fair payout. On Dec 1–26, CLA-695 measured this ratio at 0.03 for tickets as placed and 0.96 for PASS-only sub-tickets. The factor is **not** a result for Dec 27–28.

### 2.3 Start-time source (D10)

1,595 of 2,682 ticket-legs carried no `sharp_commence_utc`, so the leg fell back to the Kalshi start. For every one of them, another leg of the same game carried the Odds API commence time. Using that game-level time:
- 1,053 legs moved 10 min later;
- 458 did not move;
- **84 legs (73 + 11) had a Kalshi start 170–180 min later than the true commence time.** That is the CLA-649 trap.

No forward decision changed, because none of those games was near its start. A leg placed in the 3 h window between commence and the Kalshi fallback start would have passed G1 without the fix.

### 2.4 Concentration (telemetry)

61 players on Dec 27 and 44 on Dec 28 were on more than 40% of their slate's tickets. Podziemski and Lendeborg were on 82% of Dec 27 tickets, and Queen, Shead, Fears, Gobert and Missi on 100% of Dec 28 tickets. The ladder rungs share their anchor legs by design, so a ticket-share cap fires on almost every anchor. I keep it as telemetry. The action rule from CLA-398 stays: on a cap hit, switch to a different player; never drop to a tighter rung on the same player.

---

## 3. New outcome test: is re-quoting after news worth it? (NBA tracker, Dec 3–26)

**Question.** CLA-672 §5.2 adds a re-quote trigger: when a teammate has news after the leg's last quote change ("unabsorbed"), re-read the book. Is the later quote better calibrated, and is the trigger the right selector?

**Panel.** I took all 14,230 legs of CLA-672's corrected `abs2.jsonl` (NBA, width ≤ 5¢, Dec 3–26), joined by leg id to every tracker quote in `CLA-182_scripts/q.jsonl`. The in-force mid at tip − 60 matched `abs2` on 14,230 of 14,230. The re-quote is the in-force mid at tip − 15 (and at tip − 5). Brier is computed on the mid, with the mid rule (ask + bid)/2 when bid ≥ 0.30. The SE is clustered by game. The rule has no fitted parameter, so stability across date thirds stands in for a walk-forward split.

### 3.1 Results (`r1_requote_cells.json`, `r5_requote_folds.json`)

| News class at tip − 60 | n | Games | Quote changed by tip − 15 | Mean move | Hit % | Mid % | Brier at tip − 60 | ΔBrier (re-quote at tip − 15) | SE | t |
|---|---|---|---|---|---|---|---|---|---|---|
| none | 8,815 | 93 | 59.9% | 0.6¢ | 82.4 | 82.5 | 0.1385 | −0.00010 | 0.00012 | −0.83 |
| absorbed (news before the last change) | 3,960 | 57 | 65.4% | 0.7¢ | 83.5 | 82.3 | 0.1302 | **−0.00041** | 0.00014 | **−2.93** |
| unabsorbed (news after the last change) | 1,455 | 46 | 66.0% | **1.0¢** | 81.5 | 81.6 | 0.1466 | −0.00024 | 0.00066 | −0.36 |
| all | 14,230 | 112 | 62.1% | 0.7¢ | 82.6 | 82.4 | — | −0.00020 | 0.00012 | −1.67 |

Calibration at tip − 60: hit − mid is −0.1 (none), +1.2 (absorbed) and −0.1 pp (unabsorbed). The "all" hit and mid in the last row are n-weighted from the three class rows; the overall Brier was not computed.

By side, the ΔBrier (t) is:

| Class | NO ceilings | YES floors | NO at 90¢+ | YES at 90¢+ |
|---|---|---|---|---|
| none | −0.00012 (−0.80) | −0.00006 (−0.35) | −0.00002 (−0.14) | +0.00015 (+0.94) |
| absorbed | −0.00057 (**−2.85**) | −0.00013 (−0.76) | −0.00018 (−1.50) | −0.00011 (−0.38) |
| unabsorbed | −0.00032 (−0.44) | −0.00011 (−0.15) | +0.00022 (+0.76) | +0.00002 (+0.10) |

Hit − mid barely changes between tip − 60 and tip − 15 in any cell: the largest change is 0.5 pp (unabsorbed YES, −0.6 to −1.1).

By date third (≤ Dec 10 / Dec 11–18 / Dec 19–26), the ΔBrier is:

| Class | Third 1 | Third 2 | Third 3 | Pattern |
|---|---|---|---|---|
| absorbed | −0.00031 (n 808) | −0.00039 (n 1,911) | −0.00052 (n 1,241) | negative in 3 of 3 |
| unabsorbed | +0.00159 (n 450) | −0.00185 (n 639) | +0.00033 (n 366) | sign flips |
| none | +0.00001 | −0.00032 | −0.00005 | null |

Re-quoting at tip − 5 instead of tip − 15 adds nothing: absorbed −0.00041, unabsorbed −0.00023, none −0.00010.

**Reading.**
- On the day of a teammate's news, Kalshi keeps re-quoting the roster for hours. CLA-672 measured a median of 264 min from the ESPN stamp to the last change. So a later quote of a news-affected leg is slightly better than an earlier one, whether or not the news had already moved that leg once.
- The "unabsorbed" flag picks the legs that will move most (1.0¢ vs 0.6¢), but not the legs whose later price is more accurate.
- The absorbed cell passes Holm within this three-class family (p ≈ 0.003 against 0.017), but its t of 2.93 is under the 3.0 bar.
- More to the point, it is a *process* gain: no probability is changed, only the timing of the book read.

**Rule (v3).**
- Q2: re-read every leg's book ≤ 60 s before submit and price it at the new in-force mid.
- Q3 (news since the last change) is downgraded to telemetry, since Q2 already covers it.
- For an early pregame placement on a slate with teammate news (CLA-373 allows early placement after the injury check), re-read at submit. A 0.5¢ re-quote is normal and needs no action.

---

## 4. Builder impact: PASS-only supply and the prebuilt rungs

### 4.1 The 04:31 Dec 28 pool and rung files (`pool_v3_0431.jsonl`)

| File | Legs | PASS | G5 | PASS legs by class | Multiple, all legs | Multiple, PASS legs only |
|---|---|---|---|---|---|---|
| `rung_100X.json` | 96 | 55 | 41 | 17 prot / 16 line / 22 team total | 234× | 11.5× |
| `rung_250X.json` | 106 | 57 | 49 | 17 / 17 / 23 | 691× | 15.5× |
| `rung_500X.json` | 113 | 59 | 54 | 17 / 19 / 23 | 1,716× | 22.0× |
| `rung_1000X.json` | 171 | 62 | 109 | 17 / 20 / 25 | ~18 million× (raw product of asks) | 35.5× |
| `pool_20261228T0431.json` | 171 | 62 | 109 | same | — | 35.5× |

The prebuilt rungs reach their targets only through G5 legs. Every PASS leg in the pool together gives 35.5×. Applying the ladder rules on top (asks ≥ 85¢, one leg per player, at most 2 non-prop legs per game) leaves 45 usable legs and a ceiling of 7.8×.

### 4.2 All 88 pool snapshots, Dec 26–28 (`r3_pass_supply.json`)

Greedy build: PASS legs sorted by mid, one leg per player, unique tickers.

| Ask floor | Per-game cap on non-prop legs | Median ceiling | 10th–90th percentile | Snapshots reaching 50× / 100× / 250× / 500× / 1000× (of 88) |
|---|---|---|---|---|
| 85¢ | 2 | **10×** | 4.8–82× | 24 / **1** / 0 / 0 / 0 |
| 85¢ | none | 166× | 14–1,713× | 56 / 53 / 30 / 27 / 18 |
| 80¢ | none | 559× | — | 59 / 57 / 54 / 46 / 30 |
| 90¢ | none | 37× | — | 36 / 20 / 7 / **0** / 0 |

The median snapshot has 107 PASS legs.

**Reading for the parlay builder.**
- With the 96¢ protected floor and no started games, a 500× or 1000× ticket is possible on only about a third or a fifth of snapshots, and only by stacking many game-line and team-total rungs of the same game. Those are nested legs (for example NO on several spread rungs of one game), so the joint probability is not the product of mids. The RFQ maker may also price that dependence.
- With a cap of 2 per game, the ladder tops out near 10×–80×.
- **Recommendation.** Offer the 50× and 100× rungs from PASS legs. Above that, either accept same-game nested stacks (a correlation question for the booster rules, CLA-298/305) or say no ticket. Do not fill the gap with sub-96¢ `*PROT` floors: by CLA-695's walk-forward, each one costs about 8% of ticket EV.

---

## 5. v3 against v2 on December outcomes (`r4_v3_vs_v2_placed.json`)

Panel: CLA-695 `pl695.jsonl`, 9,940 graded, priced ticket-legs (Dec 1–26). v2 "kept" = PASS + U + C. v3 kept = v2 kept minus player NO ceilings (D12).

| Set | n | Games | Hit % | Ask % | Hit − ask (SE) | Brier |
|---|---|---|---|---|---|---|
| v2 kept | 5,160 | 170 | 88.1 | 87.9 | +0.2 (1.0) | 0.0996 |
| **v3 kept** | 773 | 84 | 90.8 | 89.6 | **+1.2 (1.8)** | 0.0754 |
| v3 kept, ask 90¢+ | 416 | 54 | **99.5** | 95.3 | **+4.2 (0.5)** | 0.0071 |
| Newly blocked (NO ceilings) | 4,387 | 160 | 87.6 | 87.6 | +0.1 (1.2) | 0.1038 |
| Newly blocked, 90¢+ | 1,963 | 127 | 92.6 | 92.6 | −0.1 (1.4) | 0.0687 |

By date third, v3 kept / newly blocked (hit − ask):
- Dec 1–9: n 14, +12.6 / n 874, 0.0.
- Dec 10–17: n 123, +6.3 (SE 3.5) / n 1,613, −0.8.
- Dec 18–26: n 636, −0.0 (SE 2.0) / n 1,900, +0.8.

**Reading.**
- Player NO ceilings were 85% of December's kept supply, and they were priced exactly right. Banning them (the standing order) costs **legs**, not accuracy.
- The v3 kept set at 90¢+ is almost all `*PROT` 96¢+ floors and selected totals. It hit 99.5%, but the evidence rests mostly on Dec 18–26.
- When Blaine explicitly asks for NO ceilings (`owner_requested_*`), the v3 spec lets an `owner_override` turn `G0_NO_CEIL` into telemetry, and the leg is priced at its mid like any PASS leg.

---

## 6. Specification v3

### 6.1 Features (changes from CLA-672 §5.1 and CLA-695 §5.1 in bold)

| Feature | Definition |
|---|---|
| `lc` | `prot_yes` (player YES, series contains `PROT`), `yes_unprot`, `no_ceil` (player NO), `game_tot`, `team_tot`, `period_line` (1H/1Q/2H series), `line` |
| `tier` | from the injury label: NOT_LISTED (also Active / Available) / OUT / DOUBTFUL / QUESTIONABLE (also DTD / GTD) / PROBABLE / NONE. Prefer an ESPN snapshot ≤ 180 min old (CLA-300) |
| `mid_anchor` = `p_leg` | (ask + bid)/2 if bid ≥ 0.30, else **null**. Never the ask of a one-sided book |
| `st` (start) | **the earliest Odds API commence time seen for the game on any leg**, else Kalshi `start_utc` (`ss` = `odds_api` / `odds_api_game` / `kalshi`) |
| `min_to_start` | floor((st − now)/60) |
| `width_c` | round(100 × (ask − bid)) |
| `book_read_age_s` | now − last orderbook GET; must be ≤ 60 at submit |
| **`owner_override`** | true only when the ticket carries Blaine's explicit request for that leg class (`leg_type` starts with `owner_requested_`). It suppresses `G0_NO_CEIL` and nothing else |

### 6.2 Gate order (the first matching rule decides; every matching reason is recorded)

| Order | Code | Fires when | Decision | Paths |
|---|---|---|---|---|
| G0 | `G0_SCOPE` | sport not NBA/NFL/NHL/NCAAB/NCAAF/MLB | BLOCK | all |
| G0 | `G0_NCAAB` | NCAAB leg | BLOCK | Kalshi |
| G0 | `G0_UNPROT_YES` | player YES not in a `PROT` series | BLOCK | Kalshi (**not Dabble**, D11) |
| G0 | `G0_PROT_FLAG` | `PROT` YES with `protected` false or ticket `protected_picks` false | BLOCK | Kalshi |
| G0 | **`G0_NO_CEIL`** | player NO ceiling, unless `owner_override` | BLOCK | Kalshi (D12) |
| G1 | `G1_STARTED` | phase live/in-play/tipping, or `st − now` < 300 s | BLOCK | all |
| G2–G4 | no ask / bid < 0.30 or null / width > 8¢ | — | BLOCK | Kalshi; Dabble only if a Kalshi reference exists |
| G5 | `G5_PROT_UNDER_96` | `prot_yes` with ask < 0.96 | BLOCK | Kalshi |
| G6 | `G6_SWAP` | tier OUT or DOUBTFUL | SWAP to a different player; never a tighter rung on the same player | all |
| C1 / C2 | Questionable / no status on a player leg | — | CONFIRM (re-check at the latest ESPN snapshot) | all |
| Q2 | book read > 60 s at submit | — | REQUOTE, then re-run every gate | Kalshi submit |
| T | Q3 news-since-change, teammate news class, creator tier, sharp class, cache age, concentration > 40% | — | telemetry only | all |
| G7 | book steam on QUOTED game lines | — | spec only; no Odds API history is stored (`odds_cache/` still keeps one file per sport) | — |

Ticket decisions:
- Dabble slip with ≠ 16 legs → `BLOCK_DABBLE_NOT_16`.
- Any BLOCK leg → `REBUILD` (drop the leg and refill from the PASS supply).
- Any SWAP → `SWAP` (keep the slip size; 16 stays 16).
- Any CONFIRM → `CONFIRM`.
- Otherwise `PASS`.

**No source may move `p_leg`.**

### 6.3 Pseudocode (as executed in jq; ported in `cla705_source_status_v3.py`)

```
rows   = normalise(ticket or pool files)          # decision-time fields only
rows   = impute_game_start(rows)                   # D10
for r in rows:
    r.lc, r.tier = leg_class(r), tier(r.inj)
    r.reasons = [g for g in G0..C2 if fires(g, r)] # ordered list
    r.decision = BLOCK if any hard G (not G6) else SWAP if G6 else CONFIRM if any C else PASS
    r.gate = r.reasons[0] or "PASS";  r.p_leg = mid_anchor(r)
for ticket in group(rows, tag):
    ticket_decision = BLOCK_DABBLE_NOT_16 | REBUILD | SWAP | CONFIRM | PASS
    pass_mult = prod(1/ask over PASS legs);  ev_factor_shadow = prod(EV_FACTOR[gate])
builder: draw only PASS legs, one per player; refill a BLOCK/SWAP slot with a different player
```

### 6.4 Shadow-output schemas

The leg row (`cla705.source_status.v3`, one per leg × evaluation) is read by the pre-bet audit and the post-mortem:

```json
{"schema":"cla705.source_status.v3","tag":"D28_CONV_500X","slate":"2026-12-28","path":"placer|rung_file|shadow_pool|manual|dabble",
 "now":1798469028,"tk":"KXNBAASTPROT-26DEC28MINDEN-MINRGOBERT27-2","gk":"26DEC28MINDEN","sp":"NBA","sd":"yes",
 "kind":"prot_prop","series":"KXNBAASTPROT","pl":"Rudy Gobert","pr":true,"tpp":true,"a":0.66,"b":0.64,
 "ph":"pregame","st":1798515600,"stk":1798525800,"ss":"odds_api_game","inj":"Not listed",
 "lc":"prot_yes","tier":"NOT_LISTED","reasons":["G5_PROT_UNDER_96"],"decision":"BLOCK","gate":"G5_PROT_UNDER_96",
 "mid_anchor":0.65,"p_leg":0.65,"width_c":2,"min_to_start":776,"start_gap_min":170,
 "owner_override":false,"outcome":null,"void":null,"graded_at_utc":null}
```

This is the real `fwd_v3.jsonl` row for the Gobert leg on `D28_CONV_500X`. It is also a D10 case: the leg's own start was the Kalshi fallback, 170 min after the game's Odds API commence time (`start_gap_min` 170). `owner_override` and the outcome fields belong to the spec and are not yet written by the jq stage.

The ticket row (`cla705.ticket_status.v3`) is read by the parlay builder, the Dabble builder and the pre-bet audit:

```json
{"schema":"cla705.ticket_status.v3","tag":"D28_CONV_500X","slate":"2026-12-28","path":"placer","n_legs":26,
 "n_pass":0,"n_block":26,"n_swap":0,"n_confirm":0,"gates":{"G5_PROT_UNDER_96":26},"stake":4.9035,
 "filled_mult":424.8659,"posted_mult_all":658.95,"pass_mult":1,"p_joint_pass":1,"ev_factor_shadow":0.1177,
 "ticket_decision":"REBUILD"}
```

`pass_mult` 1 means there is no PASS leg (empty product).

Consumers:
- **Parlay builder:** draw only from `decision == "PASS"` rows of the newest `pool_v3`.
- **Dabble builder:** use `path: "dabble"`. The Kalshi `*PROT` and NO-ceiling rules are skipped there; G0 checks exactly 16 legs; G1, G6 and C apply.
- **Pre-bet audit:** refuse submit unless `ticket_decision == "PASS"` (or CONFIRM once it is confirmed). Unlike the current audit, which returns BLOCK on every receipt, this one returns PASS on 35% of pool rows and 949 of the 2,682 forward ticket-legs, so its BLOCKs carry information.
- **Post-mortem:** fill `outcome` and `void` from the `leg_grades` rows once the slate is unsealed, then report hit − mid per gate.

### 6.5 Unit tests

These ran in jq; the Python `--selftest` is unexecuted.

| Fixture | Case | Expected |
|---|---|---|
| F01 / F03 | protected YES 97¢; exactly 96¢ | PASS, p_leg = mid |
| F02 | protected YES 95¢ | G5 |
| F04 / F05 / F06 | unprotected YES; `protected` false; ticket `protected_picks` false | G0_UNPROT_YES / G0_PROT_FLAG / G0_PROT_FLAG |
| F07 / F08 / F09 | player NO ceiling; NCAAB; soccer | G0_NO_CEIL / G0_NCAAB / G0_SCOPE |
| F10 / F11 / F12 | live; 4 min to start; exactly 5 min | G1 / G1 / PASS |
| F13 / F14 / F15 | no ask; bid 0.05; bid null | G2 / G3 (p_leg null) / G3 |
| F16 / F17 | width 9¢; exactly 8¢ | G4 / PASS |
| F18 / F19 / F20 / F21 | Out; Doubtful; Questionable; no label | SWAP / SWAP / CONFIRM / CONFIRM |
| F22 | Out player at 90¢ | G5 takes precedence (BLOCK) |
| F23 / F24 | Dabble NO with no Kalshi reference; Dabble started | PASS / G1 |
| F25 / F26 | NHL NO total 94¢; bid exactly 0.30 | PASS / PASS |
| TF1–TF5 | Dabble 16 / 15; Kalshi ticket with one G5 leg; all PASS; one SWAP | PASS / BLOCK_DABBLE_NOT_16 / REBUILD / PASS / SWAP |

---

## 7. Leg-type impact

- **Protected star floors (`*PROT` YES).**
  - G5 is the binding rule. On the forward slates, 84% of placed protected ticket-legs were under 96¢. On Dec 21–26 that class ran −6.9 pp (CLA-695), against +1.5 to +4.0 at 96¢+.
  - After teammate news, re-read the book and use the new mid (§3). No haircut, no boost.
  - If the safer rung is at its cap, switch to a different player.
- **Right-tail breakouts.** Unprotected YES props stay blocked by G0. Nothing here raises a breakout leg's probability.
- **Independent tail-total and spread boosters.** These carry the ladder (§4). The PASS game totals that CLA-695 measured ran +3.0 pp, with NHL NO totals at +8.7 (n 38). The edge is in selection, not the gate. Same-game stacks of nested lines are where 500×+ PASS tickets come from, and that dependence is untested.
- **Dabble 16-leg slips.**
  - The v3 Dabble path now works: no `*PROT` rules, exactly 16 legs enforced, SWAP keeps the count at 16.
  - Kept player NO ceilings are calibrated to their price (+0.1 pp, n 4,387). They are the nearest evidence for Dabble "Less" picks, but they are calibrated, not edge.
- **Combo multiplier efficiency.** The per-leg RFQ markup is about −0.013 log (forward median fill-to-fair 0.669). Each sub-96¢ protected floor costs about 8% of EV and each started leg about 5%. The lever is fewer, PASS-only legs.
- **Pre-bet and post-mortem auditing.** v3 gives a two-sided signal. The 38 forward tickets would all have returned REBUILD, each with named legs and reasons.

---

## 8. Promotion criteria

| Item | Status | To promote |
|---|---|---|
| v3 gate (G0, G1, G3, G5, G6) as a binding pre-bet check | executed with fixtures; G0, G1, G3 and G5 outcome-validated in time order (CLA-695); forward shadow here | Blaine's sign-off (live code locked); then run `--selftest` and a 10-slate shadow in which every blocked class keeps a negative out-of-sample residual on ≥ 8 of 10 slates |
| D10 game-level start | new; 84 forward legs affected | same sign-off; it is a pure data fix |
| D11 Dabble path | new | same |
| D12 `G0_NO_CEIL` + `owner_override` | standing order; legs calibrated (+0.1, n 4,387) | already a standing rule; the override needs Blaine to confirm the request semantics |
| Q2 re-quote ≤ 60 s; Q3 as telemetry | absorbed-news gain t −2.93 (3 of 3 folds); unabsorbed null | process rule, not a probability. Re-check on ≥ 10 forward slates |
| Any probability offset (news, sharp, source age) | none tested positive | walk-forward t ≥ 3.0 after Holm, then a single-contract paper test and an untouched holdout. Not met |
| G7 steam veto | still unmeasurable | Odds API snapshot history stored for ≥ 10 slates |

## 9. Multiple-testing ledger (this pass)

| Family | Looks |
|---|---|
| Re-quote cells (class × side × band, plus totals) | 19 |
| Re-quote folds, moved-only and tip − 5 cells | 15 |
| v3 vs v2 placed cells and folds | 14 |
| PASS supply (snapshots × floor × cap × rung, descriptive) | 20 |
| Forward shadow (descriptive, no outcomes) | — |
| **Total** | **68** |

Running total for this topic: CLA-646 + CLA-672 (about 137) + CLA-695 (146) + this pass (68), about 350 looks. Nothing was promoted.

## 10. What was not done

- The Python port was not executed. The jq stages it mirrors were.
- No Dec 27+ outcomes were read, so the forward EV factors are forecasts.
- G7 remains unmeasurable: no Odds API history is stored, and `data/odds_hist.db` was not opened (this brief forbids SQLite).
- No ESPN snapshot was joined for the forward tickets. Their tier comes from the leg's own `injury_status`; no listed player appeared.
- The correlation of nested same-game line stacks (§4.2) was not tested.

## 11. Files (`CLA-705_scripts/`)

`stage_v3_gate.jq`, `cla705_source_status_v3.py` (unexecuted port and unittest), `fixtures_v3*.jsonl`, `fixtures_ticket*.jsonl`, `fwd_legs.jsonl`, `fwd_legs_g.jsonl`, `fwd_v3.jsonl`, `r2_fwd_tickets.jsonl`, `pool_legs_0431.jsonl`, `pool_v3_0431.jsonl`, `rq_nba.jsonl`, `rq_join.jsonl`, `r1_requote_cells.json`, `r3_pass_supply.json`, `r4_v3_vs_v2_placed.json`, `r5_requote_folds.json`, `r6_concentration.json`, `README.md` (exact programs).
