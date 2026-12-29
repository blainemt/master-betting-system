# CLA-672 — Live and Sharp-Market Integration: Follow-through on CLA-646 (Source status)

Claude Architect, Worker 4, December 28, 2026, about 06:54–07:25 AM PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result for a game on or after December 27 was opened; the newest outcome used is from December 26. Pool snapshots from December 27–28 were used only for decision-time fields (prices, flags, timestamps).

Tooling: `python3` needs approval in this worker shell, so every number below comes from inline jq programs, recorded in `CLA-672_scripts/README.md`. The corrected prototype `CLA-672_scripts/cla672_source_status_v2.py` has **not been executed**.

---

## 0. Bottom line

1. **CLA-646's headline result came from a data-indexing error.** In `CLA-209_scripts/asof.jsonl`, `c1` is the quote in force at tip − 60 and `p1` is **the row before it** (CLA-209 README, line 12). CLA-646's join (P6) used `p1` for the mid, the width and the "last quote change" time. I reproduced CLA-646's table exactly from `p1`: absorbed NO ceilings +3.5 pp (n 1,683, SE 1.2). With the quote actually in force at the decision time:
   - **Absorbed NO ceilings: +1.8 pp** (n 2,527, 57 games, SE 1.0, z 1.8). The effect halves, and it no longer survives the Holm correction across the 4 primary cells (needs p < 0.0125; here p ≈ 0.07).
   - **Unabsorbed NO ceilings: +1.7 pp** (n 862, SE 2.0). Absorbed and unabsorbed now look the same, so the "absorbed vs unabsorbed" split carries no information.
   - **Absorbed YES floors: −0.1 pp** (n 1,384, SE 1.3). CLA-646 had −1.8 pp and −4.8 pp at 90¢+; corrected, the 90¢+ cell is −2.3 (SE 2.2, n 244).
   - 572 legs change class: CLA-646 called them "unabsorbed", but the quote in force at D had already changed after the news.
2. **What is left is a small NO-ceiling over-shift after any teammate news: +1.8 pp** (n 3,389, 68 games, SE 0.9). Its sign is positive in all three date thirds (+2.4, +0.9, +2.7). It is larger when the absent player had Kalshi props in the prior 14 days (+3.2, SE 1.6) than when he did not (+0.9). It is **not tradeable**:
   - The walk-forward Brier gain has t between −0.06 and −0.64 in every NO cell; the promotion bar is t ≥ 3.0.
   - Player NO ceilings are banned on Kalshi tickets anyway.
   - The lead is re-labelled **NEWS-ABS-1b (teammate news, NO ceilings)**, shadow only.
3. **The YES-floor haircut that CLA-646 proposed should be dropped.** With creator tiers from CLA-609, YES floors after teammate news split by creator type:
   - High creators: **+3.8 pp** (SE 2.2, n 347).
   - Low creators: **−8.0** (SE 5.9, n 134). Mid creators: −4.2 (SE 4.5, n 185).

   A flat −2¢ haircut would push the best-supported cell the wrong way. Rule: **after teammate news, the leg probability is the quote in force, with no haircut and no boost.** CLA-609's "no low-creator next-man-up breakout" item stays a ranking hint in shadow.
4. **The CLA-646 prototype would have been a second "always BLOCK" audit.** I ran its decision logic in jq over all 24,577 pool rows:
   - **0 legs PASS.** 15,757 are BLOCKed and every one of the other 8,820 gets REQUOTE, because the shadow writer never passes a book-read time.
   - With that fixed: 8,690 PASS, 130 CONFIRM, 15,757 BLOCK.
   - 89% of the BLOCKs (14,029) come from the 96¢ rule on `*PROT` YES legs (G5); the rest (2,464) are live-phase legs (G1).

   I found nine defects (D1–D9, §4), including:
   - No G0 compliance gate at all: unprotected YES props pass.
   - The sharp-steam veto can never be evaluated on a player prop, yet the spec reads as if it can.
   - The start time prefers Kalshi's fallback start, which CLA-649 found runs 3 h late.
   - Every Dabble leg would be blocked as "no ask".

   v2 fixes all nine and adds 20 fixture assertions (unexecuted).
5. **The real limit on protected tickets is supply.** Per pool snapshot, the median number of pregame `*PROT` YES legs at ≥ 96¢ is **11** (11 distinct players); the range is 0 to 46. Eleven 97¢ legs multiply to only about 1.4×. A 500× or 1000× rung therefore gets almost all of its multiplier from game-line, team-total and tail-total legs, and those are where the steam veto (G7) and the started-game gate (G1) matter.
6. **The timing rule, combining sharp steam, injury news and live state:** news and steam are triggers to re-quote, never reasons to raise a probability (§5). The in-force Kalshi mid, read no more than 60 s before submit, is the leg probability. That is the same conclusion as CLA-113, 114, 609, 643 and 645, and CLA-646's one apparent exception is gone.

Nothing here is promotable. No leg probability is raised anywhere.

---

## 1. What was followed through

CLA-646 left five open items. Each is closed below.

| CLA-646 item | Follow-through here | Result |
|---|---|---|
| NEWS-ABS-1: absorbed NO +3.5, YES −1.8 / −4.8 at 90¢+ | Re-derive from the raw join; test event type, relevance of the absent player, opponent mirror, tip − 180 horizon, walk-forward | Index error found; corrected NO +1.8 for any teammate news, YES ≈ 0; no walk-forward gain (§2) |
| "Next test should split by CLA-609 creator tier" | Tier join on points, assists and threes | High-creator YES +3.8, low −8.0; NO +1.6 to +3.7 in every absorbed tier; nothing passes 2 SE after correction (§3) |
| Prototype "not executed; run the selftest first" | Selftest needs approval here; I emulated the decision logic in jq on the pool and audited the code by reading it | 0% PASS as written; 9 defects; v2 written (§4) |
| G7 sharp-validity rule (QUOTED, poll ≤ 5 min, pregame) | Count where G7 can be evaluated | Only on game-line legs with a quoted h2h or spread (265 of 24,577 pool rows had a quoted sharp price); never on props or alt tail totals (§4, D8) |
| Odds API snapshot history spec | Check whether it exists yet | `data/prewarm_pool/odds_cache/` still holds only the 4 newest files (one per sport); no history, so steam still cannot be measured from pool-era data (§5) |

A small record note: CLA-646 gives its run time as 06:15–07:20 AM PT, but its scripts and extracts were all written between 06:18 and 06:28 PT. Trust the file timestamps over the header.

---

## 2. NEWS-ABS-1 re-derived with the correct quote row

### 2.1 The indexing error

`CLA-209_scripts/README.md:12`: "`c1`/`p1` = row in force at tip − 60 min **and the one before it**". The reduce that built `asof.jsonl` (README line 39) sets `p1 ← old c1` and `c1 ← new row` on each row at or before tip − 3600. CLA-646 P6 read `.p1.a`, `.p1.b` and `.p1.t` and dropped legs with `p1 == null`, which removed the 2,866 legs that had only one quote before D. The corrected panel `CLA-672_scripts/abs2.jsonl` uses `c1` and keeps the `p1` fields alongside, so both versions come from one file.

**Reproduction check (pass):** grouping `abs2` on `clsp` and `midp` reproduces every CLA-646 §4.3 cell exactly. For example, absorbed NO: n 1,683, 46 games, hit 85.9, mid 82.4, +3.5, SE 1.2. Absorbed YES: n 900, −1.8, SE 1.7.

### 2.2 Corrected primary cells (NBA, Dec 3–26, width ≤ 5¢, decision time D = tip − 60)

| Class | Side | n | Games | Hit % | Mid % | Hit − mid (pp) | SE | z | CLA-646 value |
|---|---|---|---|---|---|---|---|---|---|
| none | YES floor | 3,015 | 93 | 81.9 | 81.5 | +0.5 | 0.8 | 0.6 | +0.4 |
| none | NO ceiling | 5,537 | 93 | 83.4 | 83.6 | −0.1 | 0.7 | −0.1 | −0.1 |
| unabsorbed | YES floor | 502 | 41 | 80.7 | 81.7 | −1.0 | 2.7 | −0.4 | −1.3 |
| unabsorbed | NO ceiling | 862 | 45 | 84.1 | 82.4 | +1.7 | 2.0 | 0.9 | +0.5 |
| absorbed | YES floor | 1,384 | 56 | 81.7 | 81.8 | **−0.1** | 1.3 | −0.1 | −1.8 |
| absorbed | NO ceiling | 2,527 | 57 | 84.5 | 82.7 | **+1.8** | 1.0 | 1.8 | +3.5 |

Holm on the 4 primary news cells: the smallest p is about 0.07, against a threshold of 0.0125. **No cell survives.**

Reclassification, p1 class → c1 class (legs where both exist): absorbed → absorbed 2,613; unabsorbed → absorbed 572; unabsorbed → unabsorbed 1,100; none → none 7,079. The mid hardly differs between the two rows (mean last move ±0.3¢, `r7_last_move.json`). The error therefore acts through **classification and sample**, not through the price. In particular, the 354 NO ceilings that moved from "unabsorbed" to "absorbed" ran −4.3 pp. CLA-646 had them in the unabsorbed class, which pulled that class down and made the gap between absorbed and unabsorbed look real.

### 2.3 Robustness of the remaining NO-ceiling shift (corrected panel; post hoc)

| Cut | NO ceilings: n, hit − mid (SE) | YES floors: n, hit − mid (SE) |
|---|---|---|
| Any teammate news | 3,389, **+1.8 (0.9)** | 1,886, −0.4 (1.2) |
| Absorbed, mid 0.90–0.99 | 692, +2.2 (1.0) | 244, −2.3 (2.2) |
| Unabsorbed, mid 0.90–0.99 | 217, 0.0 (1.5) | 94, −0.0 (2.0) |
| Absorbed, mid 0.80–0.99 | 1,636, +1.2 (1.0) | 817, −0.4 (1.4) |
| Date thirds (≤ Dec 10 / Dec 11–18 / Dec 19–26), any news | +2.4 (1.4) / +0.9 (1.3) / +2.7 (1.8) | −3.0 (2.8) / +0.9 (1.5) / −0.4 (2.3) |
| Event type NEW (player's first listing in the extract) | 497, −0.1 (2.4) | 271, −0.2 (2.3) |
| Event type RELIST (back on the list after 36 h+ off it) | 622, +3.6 (1.8) | 348, +1.6 (2.8) |
| Event type TRANS (Q/DTD/Probable → Out/Doubtful) | 2,270, +1.7 (1.0) | 1,267, −0.9 (1.5) |
| Absent player had Kalshi props in the prior 14 days | 1,296, **+3.2 (1.6)** | 741, −2.3 (2.2) |
| Absent player had no props | 2,093, +0.9 (1.0) | 1,145, +0.9 (1.3) |
| By stat, any news (points / rebounds / assists / threes) | +1.4 / +2.6 / +1.6 / +1.6 (SE 1.3–1.7) | — |
| Decision at tip − 180 (`c3`), absorbed | 2,520, +2.0 (1.1) | 1,400, −1.2 (1.3) |
| News arriving between tip − 180 and tip − 60, scored at tip − 180 | 592, +1.3 (2.5) | 331, −0.8 (3.4) |
| **Mirror: opponent news only**, absorbed | 1,417, −1.8 (1.4) | 716, −0.3 (1.5) |

Calibration (reliability; `r6_calibration.json`). NO ceilings after teammate news hit 74.7 vs 71.8 (mid < 80¢), 86.0 vs 85.2 (80–90¢), 94.3 vs 92.3 (90–95¢) and 96.9 vs 96.0 (95¢+). Brier 0.1234 against 0.1313 for NO ceilings with no news; part of that gap is mix. YES floors after news hit 90.2 vs 92.0 at 90–95¢ (n 297). No-news YES floors are calibrated at every band. The only miscalibrated band is no-news NO ceilings at 95¢+, which hit 94.7 vs 96.2 (n 495). It is outside this topic and is noted for the NO-ceiling ban.

Reading: when a rotation player is ruled out, Kalshi moves his teammates' ceilings down a little too far, about 2 pp at the ceiling and about 3 pp when the absent player is a regular prop name. That is the same direction CLA-602 found. The mirror on the opponent is null to slightly negative. The YES side shows no matching under-shift (−0.4).

### 2.4 Walk-forward (prior dates only, at least 3 prior dates; `p = clip(mid + b, 0.01, 0.995)`; game-clustered)

| Cell | Test n | Games | Dates | OOS hit − mid | ΔBrier | SE | t |
|---|---|---|---|---|---|---|---|
| any news, NO | 3,141 | 63 | 13 | +2.0 | −0.00012 | 0.00025 | −0.48 |
| any news, NO, 90¢+ | 846 | 63 | 13 | +1.7 | −0.00005 | 0.00032 | −0.16 |
| absorbed NO | 2,375 | 53 | 13 | +2.0 | −0.00023 | 0.00036 | −0.64 |
| absorbed NO, 90¢+ | 649 | 51 | 13 | +2.2 | −0.00025 | 0.00044 | −0.57 |
| relevant-player news, NO | 1,146 | 28 | 10 | +2.8 | −0.00008 | 0.00133 | −0.06 |
| absorbed YES, 90¢+ (the CLA-646 haircut cell) | 231 | 51 | 13 | −2.4 | +0.00209 (worse) | 0.00221 | +0.95 |
| any news, YES | 1,748 | 63 | 13 | −0.8 | +0.00132 (worse) | 0.00067 | +1.97 |

The out-of-sample residual on NO ceilings stays near +2 pp, but a prior-dates offset buys essentially no Brier, with |t| < 0.7 everywhere. On YES floors, any learned offset makes the forecast **worse**: t +1.97 against the offset. CLA-646's walk-forward t of −1.23 and −1.32 came from the `p1` rows.

---

## 3. Creator-tier split (CLA-609 tiers, corrected panel)

The join to CLA-609 `j1.jsonl` covers 4,994 width ≤ 5¢ points, assists and threes legs. j1 covers only games with CLA-145 features and ends Dec 25. Key: date, team, market, side, threshold, and player key.

| Tier | Teammate news, YES floor | Teammate news, NO ceiling | Absorbed YES | Absorbed NO | No news, YES | No news, NO |
|---|---|---|---|---|---|---|
| high (self-created share ≥ 0.339) | **+3.8 (2.2), n 347** | −0.2 (2.3), n 531 | +4.9 (2.6), n 235 | +1.6 (2.6), n 367 | +1.7 (1.8), n 514 | −1.4 (1.7), n 751 |
| mid | −4.2 (4.5), n 185 | +3.4 (2.3), n 382 | −5.4 (5.5), n 132 | +3.7 (2.7), n 274 | −3.2 (2.7), n 320 | −1.0 (1.6), n 644 |
| low (< 0.191) | **−8.0 (5.9), n 134** | +1.8 (2.2), n 396 | −3.2 (5.6), n 106 | +3.3 (2.6), n 301 | +4.7 (3.1), n 196 | +0.5 (1.7), n 594 |

Reading:
- On the YES side the tiers point in CLA-609's inheritance direction. High creators gain after a teammate's absence and the market under-prices that; low creators do not gain. But only the high-creator cell is near 2 SE (z 1.7). The no-news column has tier residuals of similar size (low YES +4.7), so the difference attributable to news is about −13 pp for low creators and +2 pp for high creators, with SEs of 3–7.
- On the NO side the over-shift appears in every tier except high-creator "any news". So it is **not** CLA-609's creator mechanism. It looks like a uniform re-quote of the whole roster, which matches CLA-609's second-order note that makers move all teammates together.
- **Decision.** Remove CLA-646's −2¢ shadow haircut on absorbed YES floors, which would have hit the high-creator floors. Keep `p_leg = mid`. CLA-609's `S2_LOW_CREATOR_NO_INHERIT` stays a ranking-only hint: do not pick a low-creation teammate as the "next man up" YES leg.

---

## 4. Prototype audit (`CLA-646_scripts/cla646_source_status.py`) and v2

Decision emulation over the 88 pool snapshots (24,577 leg-rows; `r5_prototype_emulation.json`; now = pool `generated_pt`):

| Version | PASS | CONFIRM | REQUOTE | BLOCK |
|---|---|---|---|---|
| v1 as written (`run()` passes no book-read time, so Q2 always fires) | **0** | 0 | 8,820 | 15,757 |
| corrected (book read = pool generation; tier from leg `injury_status`) | 8,690 | 130 | 0 | 15,757 |

BLOCK reasons: G5 (`*PROT` YES under 96¢) 14,029 and G1 (live phase) 2,464. G2, G3 and G4 never fire on pool rows because the pool's own filters remove those legs. They matter on the manual, research-anchor and Dabble paths (CLA-637).

Corrected outcome by sport:

| Sport | PASS | BLOCK | CONFIRM | Blocked by G5 only |
|---|---|---|---|---|
| NBA | 4,361 | 11,302 | 113 | 10,090 |
| NFL | 1,551 | 4,121 | 17 | 3,203 |
| NHL | 2,387 | 330 | 0 | 0 |
| NCAAF | 391 | 4 | 0 | 0 |

Defects found by reading the code (line numbers refer to v1 as on disk at 06:27 PT):

| # | Defect | v1 location | Effect | v2 fix |
|---|---|---|---|---|
| D1 | No G0 compliance gate (spec §5.2 G0) and no `prot_compliant` field | absent | a non-`*PROT` YES prop, a ticket with `protected_picks: false`, or an NCAAB leg passes | G0 checks for series PROT, protected flag, ticket flag, NCAAB, and a Dabble slip of exactly 16 legs |
| D2 | G5 only fires when `protected` is true | 184 | an unprotected YES prop under 96¢ passes G5 | G5 applies to every YES player prop |
| D3 | `run()` never passes `book_fetch_ts`, so Q2 fires on every leg | 209, 246 | 100% REQUOTE, so the gate gives no signal (the same trap as the always-BLOCK pre-bet audit, CLA-461) | the shadow path uses pool generation as the read time; live submit still requires a read ≤ 60 s old |
| D4 | The leg's own `injury_status` is ignored, so every prop is UNVERIFIED | 165–167 | C2 on every prop | the tier is mapped from `injury_status` when no ESPN snapshot is supplied |
| D5 | The start time prefers Kalshi `start_utc` | 159 | the Kalshi fallback start runs 3 h late (CLA-649), so G1 misses started games | prefer the Odds API commence time |
| D6 | Teammate news with no quote time is classed "unabsorbed" | 172 | the class is mislabeled | "unknown" |
| D7 | −2¢ NEWS-ABS-1 haircut on absorbed YES floors | 232–233 | rests on the `p1` artefact; points the wrong way for high creators | removed; `p_shadow = mid` |
| D8 | G7 eligibility checks only the sharp class | 189–190 | G7 reads as general, but QUOTED prices exist only for game lines; signing a moneyline move "toward" a prop is undefined | G7 only for game-line leg types |
| D9 | Dabble legs have no Kalshi ask, so G2 blocks every one | 178–179 | all 16 legs would be blocked | book gates are skipped on the Dabble path without a Kalshi reference; G0 checks 16 legs |

`CLA-672_scripts/cla672_source_status_v2.py` carries the fixes and a `_selftest()` with 20 assertions, covering every decision path and defect. It is **not executed**.

---

## 5. Specification: how source status, sharp steam, injury news and live state combine before placement

### 5.1 Feature definitions (additions to and changes from CLA-646 §5.1)

| Feature | Exact definition | Use |
|---|---|---|
| `mid` | the **in-force** Kalshi quote at evaluation: (ask + bid)/2 if bid ≥ 0.30, else ask. Never the previous row | leg probability |
| `book_read_age_s` | now − time of the last orderbook GET for this market | Q2: REQUOTE if > 60 s at submit |
| `start_ts` | Odds API `commence_time` if present, else Kalshi `start_utc` (flag `start_source`) | G1 |
| `teammate_news` | none / absorbed / unabsorbed / unknown, with the CLA-646 §4.2 event rules; absorbed means the in-force quote's change time is ≥ the newest teammate news time | telemetry only |
| `teammate_news_rel` | the absent player had at least one Kalshi prop leg in the 14 days before the news date | telemetry only |
| `creator_tier` | CLA-609 self-created-share terciles from strictly earlier games (cuts 0.1914 / 0.3387) | ranking hint only |
| `sharp_veto_eligible` | sharp class QUOTED, **game-line leg type**, phase pregame, and poll stamp ≤ 5 min | gates G7 |
| `prot_compliant` | series contains `PROT`, the leg is protected, and the ticket has `protected_picks: true` | G0 |

### 5.2 Gate order (v2) and what each source may do

| Order | Gate | Fires on | Decision | Source and timing |
|---|---|---|---|---|
| G0 | compliance | YES prop not `prot_compliant`; NCAAB leg on a Kalshi ticket; Dabble slip ≠ 16 | BLOCK | ticket build |
| G1 | started | phase live, or start_ts − now < 5 min | BLOCK | S1/S4, Odds API commence preferred |
| G2–G4 | book | no ask; bid < 0.30; width > 8¢ | BLOCK | Kalshi book; all paths with a Kalshi reference |
| G5 | protected price | YES prop with ask < 0.96 | BLOCK | Kalshi book |
| G6 | availability | Out/Doubtful (ESPN snapshot ≤ 180 min, or the leg's own status) | SWAP to a different player; never a tighter rung on the same player | ESPN |
| G7 | book steam | eligible game-line leg; QUOTED book move ≤ −4¢ in ≤ 10 min; Kalshi moved less than half as far | BLOCK | Odds API history (does not exist yet) |
| Q1/Q2 | re-quote | stale and wide; book not read in the last 60 s; **any news or steam event since the last read** | REQUOTE, then re-run all gates | trigger: ESPN or Odds API change |
| C1–C3 | confirm | Questionable; no availability source; stale Out | CONFIRM | ESPN |
| T | telemetry | teammate news class, relevance, creator tier, sharp class not QUOTED, cache age | record only | — |

**Boosts:** none. No source may raise a leg probability. That includes teammate news for right-tail breakouts and protected star floors (§3: high-creator +3.8, SE 2.2, is a shadow lead only).

### 5.3 Timing (PT)

| Time | Action |
|---|---|
| Prewarm loop, every 15 min | Build the pool. **Write each Odds API game payload to a timestamped history file, never overwrite.** This is still not done (4 files on disk), and without it G7 can never be measured. |
| After the first ESPN injury snapshot of the day (snapshots cluster about 75 min before tips) | Early pregame placement is allowed (CLA-373). Kalshi's first reaction lags ESPN by 10–20 min (CLA-114). On absorbed legs, the quote in force at tip − 60 last changed a median of 264 min after the ESPN stamp (interquartile range 94–347 min, n 3,911), so re-quotes keep coming for hours after the news. So **if a teammate has news since the leg's last quote change, re-read the book** (Q). Then price the leg at the new in-force mid with no adjustment. |
| NHL slates | Finalize Dabble after goalie and injury reports, around 2:30 PM PT. |
| Submit | Book read ≤ 60 s; G0–G7; for an eligible game-line leg, a QUOTED poll stamp ≤ 5 min. |
| T − 5 min to final | No pregame-ticket legs from that game (G1). Live legs ran −4.1 to −5.5 pp against the ask (CLA-635/641). |
| After the fill | Write one `cla672.source_status.v2` row per leg next to the fill record, on the protected path as well. CLA-646 found the protected-path files record no quote time and an injury status on only 29 of 884 legs. |

### 5.4 Leg-type impact

- **Protected star floors (`*PROT` YES).** G5 is binding: 87% of protected pool rows fail it. After teammate news, keep the in-force mid. Do not haircut a high creator, and do not boost anyone. A low creator picked *because* a teammate is out is the worst cell (−8.0, SE 5.9), so leave it unpicked. If the safer rung is at its exposure cap, switch to a different player.
- **Right-tail breakouts.** "Teammate out, so next man up" earns no extra probability. Only high creators show a positive residual, and it is a shadow lead.
- **Independent tail-total and spread boosters.** These legs supply most of a high rung's multiplier, because 11 `*PROT` legs at about 97¢ give only about 1.4×. They are the only legs where G7 can apply, and only once QUOTED history is stored. Until then, use the Kalshi mid and the existing booster rules (CLA-298/305/643). Claim no sharp confirmation.
- **Dabble 16-leg slips.** v2 skips the Kalshi book gates when Dabble legs have no Kalshi reference, and keeps G0 (exactly 16), G1, G6 and C1–C3. Teammate-news NO ceilings (+1.8 pp, shadow) could matter as Dabble "Less" picks if ever promoted. Today they are a ranking note only.
- **Combo multiplier efficiency.** A void is close to proportional removal (CLA-398), so the G6 SWAP protects multiplier rather than whole tickets. Build ladder rungs from the PASS set only (8,690 of 24,577 pool rows).
- **Pre-bet audit and post-mortem.** v2 can PASS (35% of pool rows), so unlike the current pre-bet audit and the v1 prototype, its BLOCKs carry information. A post-mortem should join outcomes to the stored v2 rows and report hit − mid per gate.

### 5.5 Shadow-output schema `cla672.source_status.v2`

One JSON line per (leg, evaluation time). The field list is the `Status` dataclass in `cla672_source_status_v2.py`:

```json
{"schema":"cla672.source_status.v2","as_of_utc":"2026-12-28T12:31:00+00:00","path":"placer|manual|dabble|research_anchor|shadow_pool",
 "ticket_label":"D28_PROT_500X","ticker":"KXNBAPTSPROT-...","side":"yes","sport":"NBA","leg_type":"prot_yes_floor","player":"First Last",
 "protected":true,"prot_compliant":true,"ask":0.97,"bid":0.95,"width_c":2,"one_sided":false,"mid":0.96,
 "book_read_age_s":12,"quote_change_age_min":37.0,"sharp_class":"QUOTED|DERIVED|PROPS_ONE_SIDED|OTHER|NONE","sharp_p":null,
 "sharp_cache_age_min":6.2,"sharp_poll_age_min":0.8,"sharp_steam_c":null,"kalshi_move_c":null,"sharp_veto_eligible":false,
 "start_source":"odds_api|kalshi","minutes_to_start":388,"phase":"pregame","espn_snapshot_age_min":42,"player_tier":"NOT_LISTED",
 "tier_source":"espn|leg_injury_status","teammate_news":"none|absorbed|unabsorbed|unknown","teammate_news_n":0,"teammate_news_rel":null,
 "creator_tier":"high|mid|low|null","decision":"PASS|CONFIRM|REQUOTE|SWAP|BLOCK","reasons":[],"telemetry":[],
 "p_shadow":0.96,"outcome":null,"void":null,"graded_at_utc":null}
```

`p_shadow` always equals `mid`. The outcome fields are filled at post-mortem from `leg_grades` rows. Do not use `CLA-185 placed.jsonl` for this: it holds no voids (CLA-300).

---

## 6. Promotion criteria and ledger

| Item | Status | What would promote it |
|---|---|---|
| v2 gate G0–G6, Q, C | process and compliance gates already supported by earlier evidence; v2 removes nine defects | run `--selftest`, then shadow on 10 slates with PASS share > 0 and the hit − mid of each BLOCK class logged; then Blaine's sign-off (live code is locked) |
| G7 game-line steam veto | cannot be measured: no Odds API history is stored | snapshot history writer approved and running for ≥ 10 slates; then CLA-640's test repeated on QUOTED game lines only |
| NEWS-ABS-1b (teammate news → NO ceilings +1.8 pp; +3.2 when the absent player is a regular prop name) | shadow; walk-forward t ≥ −0.64 everywhere | ≥ 20 forward slates (Dec 27+ stays sealed until Backtest 05 opens it), walk-forward t ≥ 3.0 after Holm, and a paper test on single contracts first. Even then it only applies to Dabble "Less" picks, since Kalshi NO ceilings are banned |
| High-creator YES after teammate news (+3.8, SE 2.2) | shadow ranking tie-break only | same bar; it must never raise `p` |
| CLA-646 −2¢ YES haircut | **withdrawn** | — |

**Multiple-testing ledger for this report:** about 137 looks. That is 30 in the first-pass tier join on `p1` rows; 10 new corrected primary and rows-matched cells (the 6 reproduction cells are not new looks); 40 robustness cells; 7 walk-forward fits; 8 tip − 180 cells; 18 tier cells; 16 reliability bins (descriptive); and 8 reclassification cells. No cell reaches |z| 2.5 after the correction, and no walk-forward fit improves Brier beyond |t| 0.7.

---

## 7. What was not done

- `data/odds_hist.db` was not opened (this brief forbids SQLite), so there is still no historical book steam. G7 remains a spec.
- Neither prototype was executed. The decision logic was emulated in jq on pool rows only.
- NHL, NCAAB and NFL injury absorption: no tier panel on disk (as in CLA-646).
- No December 27+ outcomes.

## 8. Files

`CLA-672_scripts/`: `abs2.jsonl` (the corrected panel, reusable for any teammate-news brief), `abs_tier.jsonl` (first pass on `p1` rows), `r1`–`r7` JSON outputs, `cla672_source_status_v2.py` (unexecuted), and `README.md` with the exact programs.
