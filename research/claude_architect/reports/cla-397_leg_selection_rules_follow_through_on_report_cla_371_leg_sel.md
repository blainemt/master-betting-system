# CLA-397: Follow-through on CLA-371 (leg-selection rules for "Not done")

**Author:** Claude Architect, Worker 7 · **Date:** 2026-12-27, 9:08 PM PT onward · **Status:** research, spec and shadow prototype only. No bets, RFQs, production edits, database access, commits or daemon actions. No outcome for any game on or after Dec 27 was read. The Dec 28 prewarm pool (generated 20:56 PT) supplies **prices only**.

**Method note.** `python3` was refused in this worker. Every number below comes from inline `jq` programs over JSON extracts that earlier briefs saved (`CLA-397_scripts/README.md`). The Python file `cla397_rules_patch.py` is an **unexecuted** port, and its test vectors are copied from the jq runs.

---

## Executive summary

CLA-371 left four open leads, two untested proposals and a prototype. This follow-through re-tests each one. Three of its headline claims change, and one structural problem now dominates the others.

1. **Retire `CELL_HISTORY_VETO`; it has no live relevance.** All 456 legs CLA-371 counted as "vetoed by cell history" are NCAAB, which is already banned from live tickets. The veto also mixes two different things:
   - **No history:** 310 legs whose cell had fewer than 100 earlier legs. They hit −2.49 pp against ask (SE 1.52).
   - **Bad history:** only 146 legs. They hit −0.97 pp (SE 0.75), against +0.35 pp for kept legs (z ≈ 1.7).

   None of the panel's 32,757 legs belongs to a class that a live ticket may carry (§2.1).
2. **Promote tail totals, not tail spreads, as the lead booster class.** CLA-371's "tail-total NO, +4.1 pp" class contained spreads as well as totals. Split apart:
   - **Game and team total NO** (core sports, ex-NCAAB): **+5.56 pp** against ask (n 89, 8 days, SE 2.20, z ≈ 2.5). Leave-one-day-out stays between +4.3 and +7.1 pp. In the 85–94c band it hit .950 against .891 (n 60).
   - **Spread NO:** +2.64 pp (SE 4.19). NHL spread NO ran −2.1 pp (n 31), the weakest admissible class.

   This is still a lead, not a rule: z is below 3, and these legs were picked by the bot (§2.2).
3. **The Dabble model-gap veto (D3) is mostly a model-version artifact.** The blend `pe = q + w·(pm − q)` used w ≈ 0.5 from Nov 28 to Dec 7 and w ≈ 0.05–0.22 afterwards. Gaps above 3 pp exist almost only in the w = 0.5 era, and that era ran −3.2 pp overall.
   - Within the era, gap > 3 pp ran −11.3 pp (SE 9.7, z ≈ 1.0). CLA-371 had reported −17.1 pp at z ≈ 1.9.
   - Legs with the same raw-model disagreement (pm − q > 4.4 pp) but a smaller blended gap ran **+6.1 pp**.
   - **New rule:** the Dabble leg probability is `q`, and the gap is a display flag only (§2.3).
4. **CLA-371's rung builder applied the payout haircut twice.** It compared a predicted *fill* (`qp(u)`) with a *posted* target (118x, 404x or 2,105x). The posted multiples it really required were **144x, 654x and 18,205x**. Corrected, a 100X rung needs **29 legs at 85c, 45 at 90c or 77 at 94c**. Using the posted multiple, a $2.50 100X ticket returns about **$1.69 on average** at drag 0.8, not $2.00 (§2.6, §8).
5. **Capacity is now the whole problem.** The rule-compliant Dec 28 pool (20:56) holds 6 BOOSTERs and 0 ANCHORs. It builds **1.9x posted** under strict caps and 3.5x with relaxed caps. CLA-374 measured about 3.15x [R].

   The strict cap allows one game-level leg per game, and 3 anchors add only 0.11 log-multiple. So a 100X rung needs **about 29–75 distinct games** with a tight 85–94c leg each. A normal slate has nowhere near that. **Blaine has to choose:** smaller rungs on normal slates, or a second game-level leg per game (only a total NO with a spread NO, never two legs on the same line) (§5.1, §3.4).
6. **The cost of violations, from placed tickets.** Across 162 placed tickets, legs in classes the rulebook bans produced **+107.6 excess misses**. `*PROT` YES under 96c alone produced **+42.7 misses on 30 tickets**, or 1.42 per ticket, which cuts the win chance on those tickets to about one fifth of the ask-implied value. Rule-compliant legs ran **−8.2 misses**, better than ask. If each ticket is stripped to its compliant legs, 35 of 64 subsets hit in full against 30.5 expected, but their median multiple is only 2.1x (§2.4, §2.5).
7. **Nothing is promoted.** Every change ships as shadow or lint. The research-only hard override of Dec 27, 12:36 PM PT stands.

---

## 0. Scope, data and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only; no soccer, tennis, UFC or any other sport. NCAAB is analysed but vetoed on every live ticket (standing order). Protected Picks stays on for every Kalshi parlay, and `*PROT` is mandatory on every YES player prop. Dabble slips are exactly 16 legs.

**Tags.**
- **[M]** measured in this run.
- **[R]** taken from an earlier report.
- **[D]** arithmetic.
- **[H]** judgement.
- **[U]** not verified.

**Data.** No SQLite file was opened.

| Extract | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-268_scripts/stage1_legs_panel.jsonl` (`d26_res` dropped) | 32,757 rows; 10,597 forward legs with ask ≥ 80c | Dec 3–26 | F1 cell-veto decomposition |
| `CLA-361_scripts/tickets.jsonl` | 162 tickets, 5,784 ticket-legs, 3,539 unique legs | Nov 30 – Dec 26 | F2, F3, F7, F8 |
| `CLA-088_scripts/legs_all.jsonl` (size 16, `q` and `pe` present) | 483 unique legs | Nov 3 – Dec 25 | F4–F6 |
| `data/prewarm_pool/latest_pool.json` (20:56 PT, prices only) | 43 legs | Dec 27–28 slates | F9 capacity, worked examples |

**Leak control.**
- F1 re-uses CLA-371's thresholds unchanged: n ≥ 100, e < −0.30, shrinkage k = 100. History comes from strictly earlier slates.
- F2 and F3 are splits of a class CLA-371 had already reported, not new searches.
- The F4 threshold grid is reported in full, so all four looks are counted.
- Standard errors are clustered by slate date.
- The Dec 28 pool is used for prices only.

**Multiple-testing ledger.** `CLA-397_scripts/multiple_testing_ledger.jsonl` has 10 rows (F1–F10). Two of them (F2a and F6) are new statistical looks that could feed a promotion. The others are decompositions, robustness checks, descriptions or arithmetic.

---

## 1. Status of every open item in CLA-371

| CLA-371 item | CLA-371 status | Follow-through result | New status |
|---|---|---|---|
| `CELL_HISTORY_VETO` (T2) | Shadow lead, z ≈ 1.85 | All 456 legs are NCAAB. 310 of them are "no history", not "bad history". The bad-history part is −0.97 pp (z ≈ 1.7 against kept). | **Retired.** Replaced by the display flag `NEW_CELL`. |
| Tail-total NO priority | +4.1 pp, z ≈ 2.2 | Totals NO +5.56 pp (z ≈ 2.5, robust to leave-one-day-out); spreads NO +2.64 pp (z ≈ 0.6) | **Narrowed to totals.** Still a lead. |
| Dabble D3 gap veto | Shadow veto, z ≈ 1.9 | Era-confounded; within-era z ≈ 1.0. Gap > 1 pp pooled: −3.3 pp against +3.0 pp. | **Demoted to the display flag `MODEL_OVER_MARKET`.** Leg probability = q. |
| Drag floor 0.75 (R8) | Proposal | Untestable on placed legs: the extract has no bids. | Unchanged. Shadow-log `drag_R` on every build. |
| 40% per-game dollar cap | Proposal | Untestable here. Wave-level game exposure is not in the extract. | Unchanged; proposal only. |
| `*PROT` at 96c+ evidence | Thin (n < 20) | 8 placed ticket-legs, 0 misses (0.3 expected); CLA-377 reports 79/79 [R] | Unchanged. The ANCHOR band rests on [R]. |
| Capacity (`POOL_SHORT`) | 8.0x on the Dec 27 11:57 pool | 1.9x strict on the Dec 28 20:56 pool. Its rung target was overstated (defect F10). | **Structural.** Needs Blaine's decision (§3.4). |
| `cla371_rules.py` | "Tests pass" | Six defects found (§8) | Patch spec in `cla397_rules_patch.py` |

---

## 2. Evidence (this run)

### 2.1 F1: what the cell-history veto actually removed [M]

These are fixed-rule legs (ask 85–94c, width ≤ 3c, mid ≥ 0.85), Dec 15–26. Each leg's cell (sport × class × ask band × width bucket) is scored on strictly earlier slates.

| Subset | n | Days | Hit | Ask | Hit − ask (pp) | SE | Brier (mid) |
|---|---|---|---|---|---|---|---|
| All admitted (reproduces CLA-371 T1) | 4,601 | 10 | .9039 | .9027 | +0.12 | 0.25 | .08622 |
| Kept (history n ≥ 100, e ≥ −0.30) | 4,145 | 9 | .9064 | .9029 | +0.35 | 0.23 | .08430 |
| **No history** (n < 100) | 310 | 8 | .8774 | .9023 | −2.49 | 1.52 | .10785 |
| **Bad history** (e < −0.30) | 146 | 5 | .8904 | .9001 | −0.97 | 0.75 | .09481 |

The bad-history set is just two cells:

| Cell | n | e at veto time | Forward hit − ask |
|---|---|---|---|
| `ncaab ALT_SPREAD_NO 90–94c w2–3` | 67 | −0.37 | **+1.25 pp** |
| `ncaab TOTAL_FLOOR_YES 85–89c w2–3` | 79 | −0.34 | −2.85 pp |

The no-history legs are NCAAB moneyline YES (37), spread YES (99), tail-total NO (102) and total-floor YES (72).

**Reading.**
- CLA-371's "vetoed by cell history, −2.00 pp" is mostly the no-history group. Python's `ok = False` default treats a cell with no record as a vetoed one (`analyze.py:133–138`).
- One of the two genuinely bad cells beat its ask going forward.
- **Every vetoed leg is NCAAB.** The panel holds no live-admissible class at all: no `*PROT`, and no NBA, NHL or NFL game legs. Its NBA and NHL rows are player NO ceilings (banned) and standard YES props (banned).
- So the veto cannot change any live ticket. It is retired. A `NEW_CELL` flag (cell history n < 100) is kept for display only, because thin history did run −2.5 pp here.

### 2.2 F2–F3: game-level NO legs on placed tickets, by kind [M]

These are unique placed legs in core sports excluding NCAAB, with clusters by placement date. The extract carries no bids, so hit is compared with the ask.

| Kind (NO side) | n | Days | Hit | Ask | Hit − ask (pp) | SE |
|---|---|---|---|---|---|---|
| **Game total + team total NO** | **89** | 8 | **.921** | .866 | **+5.56** | 2.20 |
| ↳ NBA total NO | 38 | 7 | .895 | .863 | +3.16 | 4.33 |
| ↳ NBA team total NO | 13 | 3 | 1.000 | .884 | +11.62 | 0.92 |
| ↳ NHL total NO | 31 | 6 | .903 | .864 | +3.97 | 2.70 |
| ↳ NFL total and team total NO | 7 | 3–4 | 1.000 | .856 | | |
| Spread NO | 90 | 8 | .878 | .851 | +2.64 | 4.19 |
| ↳ NBA spread NO | 54 | 7 | .926 | .867 | +5.89 | 2.87 |
| ↳ NHL spread NO | 31 | 7 | .806 | .827 | **−2.10** | 8.59 |
| ↳ NFL spread NO | 5 | 3 | .800 | .830 | −3.00 | |
| All game-level NO | 183 | 8 | .902 | .857 | +4.44 | 1.95 |

The CLA-371 TAIL_NO class had 179 legs; this table also counts moneyline NO.

**Totals NO by ask band:**

| Ask band | n | Hit | Ask |
|---|---|---|---|
| Under 85c | 25 | .840 | .792 |
| 85–94c | 60 | **.950** | .891 |
| 95c+ | 4 | 1.000 | .955 |

**Leave-one-day-out (F3).** Dropping each of the 8 dates leaves hit − ask between **+4.3 and +7.1 pp**. Hits by date against expected hits:

| Date | Hits / expected |
|---|---|
| Dec 8 | 14 / 13.6 |
| Dec 11 | 14 / 12.7 |
| Dec 16 | 8 / 7.3 |
| Dec 17 | 3 / 2.9 |
| Dec 18 | 5 / 5.9 |
| Dec 21 | 24 / 21.8 |
| Dec 22 | 4 / 4.1 |
| Dec 25 | 10 / 8.7 |

**Other game-level classes** are too thin to rank:

| Class | n | Hit − ask (pp) |
|---|---|---|
| Moneyline YES | 15 | −3.07 |
| Spread YES | 6 | −26.7 |
| Total YES | 37 | +4.46 |

**Reading [H].**
- Total NO is the one admissible booster class that is positive in every subset with n ≥ 30, in both halves, and with any single date removed.
- Two caveats apply:
  - **Selection.** The bot chose these legs, so the class average for any 85–94c total NO could be lower.
  - **Price.** The ask, not the mid, is the reference here, and the ask runs about 1 pp rich at 90c+ (CLA-103/384 [R]). Against the mid the excess would be larger.
- z ≈ 2.5 is still below the 3.0 bar.
- NHL spread NO matters for live tickets because it makes up most of the Dec 28 compliant pool (§5.1). It has no measured edge and the widest uncertainty of any admissible class.

### 2.3 F4–F6: the Dabble model-gap veto [M]

The set is 483 unique legs (size 16, with `q` and `pe` present). CLA-371 counted 562 because it kept rows without `pe`.

**F4, threshold grid** (`pe − q > t`; every look counted):

| t | n over | Hit − q over (pp) | n under | Hit − q under (pp) |
|---|---|---|---|---|
| 0.02 | 72 | −8.6 (SE 6.7) | 411 | +3.0 |
| 0.03 | 38 | −18.0 (SE 8.6) | 445 | +2.9 |
| 0.04 | 1 | — | 482 | +1.4 |
| 0.05 | 1 | — | 482 | +1.4 |

`pe − q` stops at about 0.040, apart from one leg at 0.108. So the "3–6 pp" bucket is really "3.0–4.0 pp": the legs where a half-weight blend reached its practical ceiling.

**Blend weight by date.** The median of `w = (pe − q)/(pm − q)` on legs with pm − q > 2 pp:

| Dates | Median w |
|---|---|
| Nov 18–23 | 0 |
| Nov 28 – Dec 7 | 0.50 |
| Dec 9–11 | 0.05–0.22 |
| Dec 16–25 | 0.15–0.18 |

**F5, era-stratified:**

| Subset | n | Days | Hit | q | Hit − q (pp) | SE |
|---|---|---|---|---|---|---|
| Era w = 0.5 (Nov 28 – Dec 7), all legs | 142 | 8 | .641 | .673 | −3.2 | 5.2 |
| Other dates, all legs | 341 | 18 | .727 | .696 | +3.2 | 2.6 |
| Era w = 0.5, gap > 3 pp | 31 | 8 | .548 | .661 | −11.3 | 9.7 |
| Era w = 0.5, gap 1–3 pp | 51 | 8 | .686 | .669 | +1.8 | 3.2 |
| Era w = 0.5, gap ≤ 1 pp | 60 | 8 | .650 | .683 | −3.3 | 10.1 |
| Raw pm − q > 4.4 pp **and** gap > 3 pp | 36 | 11 | .472 | .649 | −17.7 | 8.9 |
| Raw pm − q > 4.4 pp **and** gap ≤ 3 pp | 84 | 16 | .667 | .605 | **+6.1** | 4.0 |

**F6, pooled 1 pp split (one look):**

| Subset | n | Hit − q (pp) | SE | Brier q | Brier min(pe, q) | Brier pe |
|---|---|---|---|---|---|---|
| All | 483 | +1.3 | 2.4 | **.19386** | .19405 | .19514 |
| pe − q > 1 pp | 133 | −3.3 | 4.1 | .21133 | .21133 | .21584 |
| pe − q ≤ 1 pp | 350 | +3.0 | 3.1 | .18722 | .18748 | .18727 |

**Reading.**
- The raw model's disagreement with the market does not predict misses: the same pm − q range gives +6.1 pp or −17.7 pp depending on which blend produced `pe`.
- The −17 pp bucket is "legs from the half-weight blend era where the raw model disagreed most". It is not a stable property of a leg we could screen for today. Today's blend weight (about 0.15) almost never produces a 3 pp gap, so the veto would be inert going forward anyway.
- What does survive is directional: wherever `pe` sits above `q`, the extra confidence is not paid back. `q` has the best Brier in every subset, and `min(pe, q)` adds nothing.
- **Rule D1′:** the leg probability is `q`, and `pe` is never used to raise it.

### 2.4 F7: excess misses by lint class on placed tickets [M]

The unit is the ticket-leg: 162 tickets, $218.29 staked, 2 wins paying $8.55 in total, against 5.71 expected wins at the ask.

| Class | Ticket-legs | Tickets carrying it | Expected misses at ask | Real misses | **Excess** | Per carrying ticket |
|---|---|---|---|---|---|---|
| `*PROT` YES under 96c (V8) | 614 | 30 | 73.3 | 116 | **+42.7** | **+1.42** |
| Standard YES prop (V7) | 810 | 91 | 137.1 | 161 | +23.9 | +0.26 |
| NCAAB, any class (V1) | 1,043 | 93 | 146.1 | 169 | +22.9 | +0.25 |
| Player NO ceiling (V6) | 2,934 | 138 | 389.8 | 408 | +18.1 | +0.13 |
| `*PROT` YES 96c+ | 8 | 5 | 0.3 | 0 | −0.3 | |
| **Core game legs (admissible)** | 375 | 64 | 54.1 | 46 | **−8.2** | −0.13 |

**Win-probability view [D].**
- On the 30 tickets carrying them, `*PROT` legs under 96c hit .811 against a mean ask of .881: a ratio of 0.921 per leg.
- These tickets carried about 20 such legs each, and 0.921^20 ≈ 0.19.
- So those tickets had about **one fifth** of the win chance their asks implied.
- This is the single largest avoidable loss in the ledger.

### 2.5 F8: what a compliant ticket would have looked like [M]

Strip each placed ticket to its admissible legs: core ex-NCAAB game legs plus `*PROT` YES at 96c or more. 64 tickets keep at least one leg.

| Compliant legs kept | Tickets | All hit | Expected at ask | Median multiple |
|---|---|---|---|---|
| 1–2 | 9 | 7 | 6.7 | 1.34x |
| 3–5 | 24 | 17 | 14.3 | 1.64x |
| 6+ | 31 | 11 | 9.5 | 3.51x |
| **All** | **64** | **35** | **30.5** | **2.1x** (max 19.8x) |

**Reading.** The compliant legs did their job: 35 wins against 30.5 expected. But the subsets overlap heavily across tickets, so this is not independent evidence. Even the best of them reached only 19.8x. The bot's tickets reached 100X by stacking banned classes, and §2.4 shows that is exactly where the losses came from.

### 2.6 F10: rung-target arithmetic [D]

CLA-361 gives the **posted** multiple needed to be **paid** T as `need_posted(T) = 1/(1/T − f)`, with f = $0.001525. CLA-360 gives a separate posted-to-fill schedule `qp(u)`. Each is a complete model of the haircut on its own. CLA-371's `build_rung` uses both: `qp(u) ≥ ln(need_posted)`.

| Rung | Posted needed (CLA-361) | Posted for fill T (CLA-360 qp) | **Posted CLA-371 actually required** | Legs at 85c / 90c / 94c (correct, CLA-361) | Legs CLA-371 required | Fair P(all) |
|---|---|---|---|---|---|---|
| 100X | 118 | 120 | **144** | 29.4 / 45.3 / 77.1 | 30.6 / 47.1 / 80.3 | 0.85% |
| 250X | 404 | 339 | **654** | 36.9 / 57.0 / 97.0 | 39.9 / 61.5 / 104.8 | 0.25% |
| 500X | 2,105 | 876 | **18,205** | 47.1 / 72.6 / 123.7 | 60.4 / 93.1 / 158.5 | 0.05% |
| 1000X | above the 656x cap | | | do not build | | |

At 100X the two haircut models agree (118x against 120x). At 250X and 500X they disagree by 1.2x and 2.4x: CLA-361's dollar floor is harsher at high multiples. **Use CLA-361 (`need_posted`) as the gate**, because it was fitted walk-forward on paid prices entering Dec 27. Log `qp(u)` only as a second opinion.

**Corrected dollar view [D].** At drag R = 0.8 on a 100X rung:
- P(win) = R / posted = 0.8/118 = **0.68%**.
- A $2.50 ticket pays $250.
- The mean return is **$1.69**, or −$0.81 per ticket. CLA-371 had $2.00 / −$0.50.

---

## 3. Kalshi protected-combo rulebook v2 (100X / 250X / 500X / 1000X)

The rules are CLA-371's §3 with the changes marked **Δ**. Everything stays shadow or lint until §7 is met.

### 3.1 Leg probability and ranking (unchanged)

- **R1.** `p_hit = mid = (ask + bid)/2`. Never use model `cal_p` above the mid.
- **Ranking.** Within a priority class, rank by `kappa = ln(ask)/ln(p_hit)`, descending, then by `p_hit`.

### 3.2 Hard vetoes (unchanged; any one excludes the leg)

| Code | Rule |
|---|---|
| V0 | Sport outside the core 6 |
| V1 | NCAAB on a live ticket |
| V2 | Feature from a source that has not been walk-forward validated (R0) |
| V3 | In play at build time |
| V4 | No bid |
| V5 | Width over 5c |
| V6 | Player NO ceiling |
| V7 | YES player prop without `*PROT` |
| V8 | `*PROT` YES asked under 96c (F7: +1.42 excess misses per ticket that carried them) |

### 3.3 Tiers and booster priority (Δ)

| Tier | Definition | Use |
|---|---|---|
| ANCHOR | `*PROT` YES, ask 96–97c, width ≤ 3c | 1–3 per ticket |
| ANCHOR_RESERVE | `*PROT` YES at 98c+, or 4–5c wide | **Δ** Used only when the pool has no ANCHOR left for a slot; the CLA-371 code never used it (§8, D-3) |
| BOOSTER | Game-level leg, ask in [0.85, 0.95), width ≤ 3c, mid ≥ 0.85 | Multiplier source |
| EXCLUDE_BAND | Everything else that survived the vetoes | Not used |

**Δ Booster priority (R3′).** Fill boosters in this order. Within each class, rank by kappa.

| Priority | Class | Evidence |
|---|---|---|
| P0 | Game total NO and team total NO (the "extreme tail total") | +5.56 pp, n 89, leave-one-day-out ≥ +4.3 (F2a, F3) |
| P1 | Spread NO (dominant side does not cover a large line); team total YES on the likely winner | +2.64 pp, SE 4.19 (F2b) |
| P2 | Moneyline YES, 85–94c favourites | n 15, −3.1 pp; no support |

Two display flags, neither of which excludes a leg:
- `NHL_SPREAD_NO_WEAK`: NHL spread NO, −2.1 pp on n 31.
- `NEW_CELL`: cell history n < 100.

**NHL tail totals** still need the standing-order goalie and xG check. Confirm the starting goalie (CLA-378 [R]) before admitting an NHL total NO. Referee data is display-only (CLA-341 [R]).

### 3.4 Exposure and independence (unchanged rules; Δ decision needed)

- **R6.** At most 2 legs per game, and at most 1 game-level leg per game.
- **R6a.** One leg per player per ticket.
- **R6b.** If a player's safer rung is at its exposure cap, **switch to another player**. Never drop to a tighter rung of the same player.
- **R7.** Each unit appears in at most one ticket per wave.
- **R8.** Drag `R = Π(mid/ask) ≥ 0.75`, logged on every build.

**Δ Decision for Blaine (capacity).** Under R6, every booster comes from a different game. 3 anchors at 96–97c add only 3 × ln(1/0.965) ≈ 0.11 to ln(posted). So the number of **distinct games** with a tight booster that each rung needs is:

| Rung | At 85c | At 90c | At 94c |
|---|---|---|---|
| 100X | ≈ 29 | ≈ 44 | ≈ 75 |
| 250X | ≈ 36 | ≈ 56 | ≈ 95 |

The Dec 28 20:56 pool had tight boosters in **6** games. Two compliant options exist:

- **(a) Keep R6 and size rungs to the pool.** On normal slates this means 2x–20x tickets. 100X and up only on very large slates. This is the recommendation [H].
- **(b) Allow a second game-level leg per game,** only for the pair (total NO, spread NO) or (team total NO, opposite side's spread NO). Never two legs on the same line family. This roughly halves the games needed, to about 15 at 85c. It rests on no direct dependence measurement for admissible game pairs. Spread NO and total NO in the same game are mechanically linked through game script. Ship it only as a shadow variant, and only if Blaine wants 100X on mid-size slates.

Never relax V5, V8 or the band to fill a rung.

### 3.5 Rung construction (Δ)

```
R9′ build_rung(pool, T):
  need = need_posted(T)                      # 118 / 404 / 2105 ; None for 1000X
  if need is None: return INFEASIBLE_ABOVE_CAP
  take ≤3 ANCHOR by p_hit desc (R6, R6a, R7); if none left, take ANCHOR_RESERVE
  for leg in BOOSTER sorted by (priority, -kappa, -mid):
      if u >= ln(need): break                # Δ posted against posted; no qp here
      if caps_ok(leg): add(leg); u += ln(1/ask)
  status = OK if u >= ln(need) else POOL_SHORT
  if OK and drag_R < 0.75: status = DRAG_FAIL
  log qp(u) as fill_proxy (second opinion only)
```

---

## 4. Dabble 16-leg rulebook v2

| Code | Rule | Change |
|---|---|---|
| D0 | Exactly 16 legs, core sports only. Blaine places the slip. On NHL slates, finalise after the goalie and injury reports (about 2:30 PM PT). | Unchanged |
| D0a | **Exclude NCAAB by default**, matching the live-ticket standing order, unless Blaine says otherwise. | **Δ** The CLA-371 selector admitted `cbb` (§8, D-4) |
| D1′ | **Leg probability = q** (market no-vig). Rank by q, descending. `pe` never raises a leg's probability or rank. | **Δ** Tightened (F6: q has the best Brier in every subset) |
| D2 | Fill from q ≥ 0.70 first. Fill any shortfall with the highest remaining q and flag `LOW_Q_FILL`. | Unchanged |
| D3′ | `MODEL_OVER_MARKET` flag when pe − q > 0.01. **Display only, not a veto.** | **Δ** Demoted (F5: era artifact, within-era z ≈ 1.0) |
| D4 | One leg per player. At most 1 leg per (game, team, stat, side). At most 2 legs per game, relaxed to ceil(16/games) only on small slates. | Unchanged |
| D5 | No same-player stacking across stats. | Unchanged |
| D6 | Pre-slip audit: Σq (expected hits), Πq (P(16/16)), `joint_ratio = Πpe/Πq`, and the flag counts. | Unchanged |

---

## 5. Worked examples

### 5.1 Dec 28 pool, 20:56 PT (prices only) [M]

The pool has 43 legs, all pregame, from NBA, NHL, NFL and NCAAF. Of those:
- **9 are EXCLUDE:**
  - 1 under V8: `KXNFLRECYDSPROT-26DEC28NYGDET-NYGMNABERS1-40` YES, 81/75.
  - 8 under V5 (width over 5c): 3 NHL team-total NO (VAN6, TB6, DET6), 3 NBA spread NO (BOS34, GSW15, PHX26) and 2 NBA team totals (GSW122 NO, PHX100 YES), quoted 6–8c wide.
- **28 are EXCLUDE_BAND:** 16 asked 95c or more, 7 between 4c and 5c wide, 3 under 85c, and 2 with a mid under 0.85.
- **6 are BOOSTERs.** There is no ANCHOR.

Strict build (R6), in kappa order:

| # | Leg | Ask / bid | Priority (R3′) | Flags |
|---|---|---|---|---|
| 1 | `KXNHLSPREAD-26DEC28EDMWSH-EDM3` NO | 86 / 85 | P1 | `NHL_SPREAD_NO_WEAK` |
| 2 | `KXNHLSPREAD-26DEC28LAVAN-VAN3` NO | 89 / 88 | P1 | `NHL_SPREAD_NO_WEAK` |
| 3 | `KXNHLSPREAD-26DEC28TBCAR-TB3` NO | 90 / 89 | P1 | `NHL_SPREAD_NO_WEAK` |
| 4 | `KXNFLTOTAL-26DEC28NYGDET-71` NO | 93 / 92 | **P0** | |
| 5 | `KXNHLSPREAD-26DEC28NSHFLA-NSH3` NO | 89 / 87 | P1 | `NHL_SPREAD_NO_WEAK` |
| 6 | `KXNHLTEAMTOTAL-26DEC28VGKMIN-VGK6` NO | 93 / 91 | **P0** | needs goalie confirm |

Result:
- 6 legs in 6 games, posted proxy **1.9x** (u = 0.634).
- Π mid = 0.507, drag R = 0.956, 0.64 expected misses.
- Status `POOL_SHORT` on 100X, 250X and 500X; 1000X is above the cap.

The relaxed variant (2 per game, 95–97c and 4–5c-wide legs allowed) reaches 17 legs, **3.5x**, Π mid 0.228 and R 0.792. That is still `POOL_SHORT`.

**Second snapshot [M].** The prewarm loop rewrote `latest_pool.json` at 21:14:20 PT while this report was being written. That pool has 47 legs, 3 of them NFL `*PROT` YES at 82–92c, all vetoed by V8. A copy is saved as `CLA-397_scripts/pool_snapshot_second.json`. It gives 7 BOOSTERs and the **identical** strict build: the same 6 legs, 1.9x, Π mid 0.507, R 0.956. The 20:56 file itself was overwritten and is not saved. Its legs are the ones listed above, as printed during the session.

**Dollar reading [D].** If Blaine wanted a ticket anyway, the strict six-leg ticket at $2.50 pays about $4.70 gross with P(all) ≈ 0.51. That is a mean return of about $2.40, a cost of about $0.10, which is the drag. Under v2 the correct output is `POOL_SHORT` for every requested rung, plus a message that the pool supports about 2x. **No live ticket is proposed** (research-only override).

**Why the pool is short [M/H].**
- The prewarm reported 210 candidates in band, then dropped 135 by `collapse` and 1,033 by `price_or_rules`.
- 16 of the 43 legs that survived are asked 95c or more. Those are multiplier-waste legs in this rulebook (CLA-374: w ≈ 0.9 at 98c+ [R]).
- A shadow-only proposal for the pool builder: emit a second list holding the best tight 85–94c game-level leg per game, so the rulebook sees the whole booster universe. This would be a production change, so it needs Blaine's approval.

### 5.2 Rung-target correction on a 100X request [D]

Blaine asks for a $2.50 100X ticket.

| | Gate | Legs at 90c | P(all) at fair prices |
|---|---|---|---|
| CLA-371 code | `qp(u) ≥ ln 118`, so u ≥ 4.968 (144x posted) | 47.1 | 1/144 = 0.69% |
| v2 | u ≥ ln 118 = 4.771 | **45.3** | 1/118 = **0.85%** |

Every extra leg costs 10% of the win probability, so the over-target removed about 18% of the ticket's win chance for no extra payout.

### 5.3 Lint on a placed ticket, in dollars [M]

`KXMVECROSSCATEGORY-S2026263D3HEHMXKRCEE5-ME7RZSMSJ` (Dec 22): 48 legs, $1.00 stake, a 100x target, a loss.
- It carries 27 player NO ceilings (V6), 16 `*PROT` YES legs, at least one under 96c (V8, BPODZIEMSKI 3PT at 84c), and 2 standard YES props (V7).
- It has 36 legs in one game (`GAME_CAP`).

Under v2 the lint stops it before the order. Across the 30 tickets that carried V8 legs, those legs alone cost 1.42 excess misses per ticket (F7).

### 5.4 Dabble leg (illustration) [D]

A leg has q = 0.66 and pe = 0.70.
- **v1 (CLA-371):** vetoed by D3, since the gap of 4 pp is over 3 pp.
- **v2:** admitted with `p = 0.66` and the flag `MODEL_OVER_MARKET`. It is ranked by 0.66, and it enters the slip only if 16 better-q legs that pass D4 do not exist.
- **Slip arithmetic:** 16 legs averaging q = 0.70 give P(16/16) = 0.70^16 = 0.33%. At the recent average of 0.61 that falls to 0.04%. The D2 floor matters more than any model flag.

---

## 6. Pre-bet audit and post-mortem

### 6.1 Shadow leg row, `cla397.leg_rule.v2`

```json
{"schema":"cla397.leg_rule.v2","shadow_only":true,"as_of":"2026-12-27T20:56:04-08:00",
 "ticker":"KXNFLTOTAL-26DEC28NYGDET-71","side":"no","sport":"nfl","game":"26DEC28NYGDET",
 "leg_type":"tail_total_no","ask":0.93,"bid":0.92,"width":0.01,"mid":0.925,"p_hit":0.925,
 "kappa":0.931,"tier":"BOOSTER","priority":"P0","vetoes":[],"flags":[],
 "cell_hist_n":null,"goalie_confirmed":null,"source_tags":["kalshi_quote"]}
```

Changes from `cla371.leg_rule.v1`:
- New: `priority`, `flags` (`NEW_CELL`, `NHL_SPREAD_NO_WEAK`), `cell_hist_n` and `goalie_confirmed` (NHL totals only).
- `CELL_HISTORY_VETO` is removed.

### 6.2 Rung row, `cla397.rung.v2`

Fields:

| Field | Content |
|---|---|
| `target` | Requested rung |
| `need_posted` | Posted multiple the rung needs |
| `u_posted_log` | Σ ln(1/ask) of the chosen legs |
| `posted_proxy` | exp(`u_posted_log`) |
| `fill_proxy_qp` | Second opinion only |
| `status` | `OK`, `POOL_SHORT`, `DRAG_FAIL` or `INFEASIBLE_ABOVE_CAP` |
| `n_legs`, `games`, `max_game_level_per_game` | Leg and game counts |
| `exp_misses` | Expected misses |
| `p_all_mid` | Π mid |
| `drag_R` | Π(mid/ask) |
| `p0_share` | Share of boosters from P0 |
| `pool_capacity_posted` | The largest posted multiple the pool can build under R6 |
| `legs[]` | The chosen legs |

`pool_capacity_posted` is new. It lets the report to Blaine say "pool supports about 2x" before any rung is attempted.

### 6.3 Pre-bet checks (all must pass; the placer audit stays on, never `--skip-audit`)

1. `lint_ticket()` returns an empty list. This covers V0–V8, R6, R6a, ANCHOR_COUNT and the band.
2. Protected Picks is on, and every YES player prop is `*PROT`.
3. No duplicate of an open ticket or wave unit (R7).
4. `u_posted_log ≥ ln(need_posted(T))` and `drag_R ≥ 0.75`. Log `joint_ratio`, and flag `MODEL_OPTIMISM` above 1.5.
5. For any NHL total or team-total leg, the goalie is confirmed.
6. An immutable snapshot is written.

### 6.4 Post-mortem additions

- Per ticket: excess misses by lint class, as in the F7 table, so the cost of every exception Blaine grants is visible in misses and dollars.
- Weekly: re-run F2 (game-level NO by kind and sport) with date-clustered SE. Use the mid, not the ask, once placed-leg bids are logged.
- **Log the bid on every placed leg.** The current extract has none, so the width rule V5 and the drag floor R8 cannot be audited on real tickets.
- Dabble: log the blend weight `w` and the code version with every slip, so a future gap analysis cannot mix eras again.

---

## 7. Promotion criteria

All of the following are required:
- forward date-clustered t ≥ 3.0 on hit − mid;
- at least 10 slate dates and at least 300 affected legs;
- no Brier degradation against the mid (Dabble: against q);
- one untouched holdout half;
- every variant counted in the ledger;
- Blaine's approval.

| Candidate | Evidence now | What is needed |
|---|---|---|
| R3′ P0 total-NO priority | +5.56 pp, z ≈ 2.5, n 89, 8 dates (bot-selected) | Paper-grade **every** tight 85–94c core total NO on the pool (not only those chosen), Dec 28 onward, against the mid, until t ≥ 3 on ≥ 300 legs |
| `NHL_SPREAD_NO_WEAK` (would become a veto) | −2.1 pp, SE 8.6, n 31 | Same forward panel. A veto needs t ≤ −3. |
| D3′ `MODEL_OVER_MARKET` (would become a veto) | Pooled −3.3 against +3.0 pp, z ≈ 1.2 | Forward slips under a single blend version, at least 150 flagged legs |
| Option (b), second game-level leg per game | No measurement | A same-game co-miss study of (total NO, spread NO) pairs on graded game legs before any shadow ticket |
| `CELL_HISTORY_VETO` | Retired | — |
| `NEW_CELL` | Display only; −2.5 pp on NCAAB only | Not a promotion candidate on live classes |

The following stay lint and need no new promotion, because the standing orders and repeated briefs already back them: V1, V5, V6, V7, V8, R6a, R6b, D0 and D0a. D0a is the default; Blaine may override it.

---

## 8. Defects found in CLA-371's code and report

| ID | Where | Defect | Effect | Fix |
|---|---|---|---|---|
| D-1 | `cla371_rules.py:178–183` | `qp(u) ≥ ln(POSTED_NEEDED)` compares a predicted fill with a posted target | Rungs required 144x/654x/18,205x posted instead of 118x/404x/2,105x. Over-long tickets and an inflated "legs needed" (§2.6). | Gate on `u ≥ ln(need_posted)` (C1 in the patch) |
| D-2 | `analyze.py:133–138` | `ok = False` when a cell has fewer than 100 earlier legs, so "no history" is counted as "bad history" | The T2 lead (z ≈ 1.85) was mostly no-history NCAAB legs (§2.1) | Report the two parts separately; veto retired |
| D-3 | `cla371_rules.py:170` | `build_rung` takes only ANCHOR tier; ANCHOR_RESERVE (spec §3.3) is never used | A spec/code mismatch; harmless on the Dec 27–28 pools, which lacked usable anchors | C6: fall back to the reserve when no ANCHOR is left |
| D-4 | `cla371_rules.py:255` | `dabble_select` admits `cbb`/`cfb` legs, so NCAAB enters Dabble | Conflicts with the default NCAAB exclusion | D0a: exclude `cbb` by default |
| D-5 | Report §2.3 and `analyze.py a2` | "Tail-total NO" class includes spread NO (series KXNBASPREAD, KXNHLSPREAD) | Booster priority attributed to the wrong market family | Split by series (F2) |
| D-6 | Report §5.1 | "Replayed through the full lint": the replay is a hand-coded subset with no width, drag or same-player check | Wording only; "0 of 162 pass" still holds | Say "subset lint" |

Line numbers refer to the files as read at 9:10 PM PT on Dec 27. No production file was involved; all of these are research prototypes.

---

## 9. Limitations

- **No Python.** All results are inline jq. The patch file is an unexecuted spec, and its asserted vectors are copied from the jq outputs.
- **No bids on placed legs.** F2, F3, F7 and F8 compare with the **ask**, not the mid. The ask runs rich at 90c+, so the class contrasts are, if anything, conservative for total NO.
- **Selection.** Placed legs were chosen by the bot. Class averages for the whole pool may be lower.
- **Thin admissible classes.** At most n = 89 per class over 8 dates. NFL and NCAAF game legs are nearly absent (n ≤ 7).
- **`*PROT` 96c+.** There are 8 placed ticket-legs here, so the ANCHOR band rests on CLA-377/359 [R].
- **Pool snapshot.** One Dec 28 placer pool was used, at prices only. A later prewarm, or the full in-band candidate list, may hold more boosters [U].
- **Untested proposals.** The 40% per-game dollar cap and option (b) remain untested. Bid logging is a prerequisite for testing R8.

## 10. Reproduce

Run from `/workspace/master-betting`. The programs P1–P9 are in `research/claude_architect/reports/CLA-397_scripts/README.md`, each a single line. P1 writes `c1_fwd_cells.jsonl` (10,597 rows). The rest print JSON summaries matching the tables above. Ledger: `CLA-397_scripts/multiple_testing_ledger.jsonl` (F1–F10). Unexecuted port: `CLA-397_scripts/cla397_rules_patch.py`.
