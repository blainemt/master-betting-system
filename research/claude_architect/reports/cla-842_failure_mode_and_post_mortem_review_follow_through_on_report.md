# CLA-842: Failure-mode and post-mortem review. Follow-through on CLA-785 (walk-forward validation of CLA-755, cross-sport transfer of the CLA-723 leg-selection rules), pass 3

**Worker 6, 2026-12-30, 00:59 to about 01:40 PT. Research, spec and prototype only.**

- No bets were placed. No RFQs were created or accepted. No production code was edited. No daemon was touched. Nothing was committed or pushed.
- No SQLite database and no `-wal`/`-shm` file was opened.
- Every number comes from inline `jq` passes over the read-only placed-leg ledger (`research/loss_autopsy/legs_all.jsonl`), the CLA-785 extracts and the tracker join `CLA-842_scripts/j842.jsonl`. An earlier, interrupted attempt at this brief built that join; it holds the last tight tracker quote per leg plus a placed flag, Dec 3–26. `python3` cannot run in this runner. The prototype `CLA-842_scripts/cla842_postmortem_audit.py` is **unexecuted**. The programs are in `CLA-842_scripts/README.md`.
- **Holdout incident, disclosed.** While checking why one ticket looked all-hit, a raw `grep` on its combo id printed one leg row from a sealed Dec 27 game: a single NBA moneyline leg, with its result. That row enters no table, count or rule in this report. The ticket it belongs to is excluded, along with the two other tickets that carry sealed legs (§1). From now on, ticket greps go through a `jq` select that drops sealed tickers before anything is printed. That is the CLA-396 rule, and I broke it once here.

**What this pass adds.** CLA-785 tested the v755 rules leg by leg and found **0 realized ticket rescues**, but it only looked at R755-1/R755-2 (tighter rung, over-cap stem). This pass reviews the **tickets themselves**:

1. **Settlement truth.** Of CLA-785's 6 "won" tickets, 2 were cash-outs and 3 settled as won although Kalshi grades one leg on each as a miss. CLA-785 also counted 3 tickets whose outcome depends on sealed legs.
2. **The complete v785 rule set.** It includes R755-5 (`*PROT` YES under 96c), the ban on unprotected YES props and the NCAAB exclusion, not only R1/R2. Every one-miss ticket is attributed to the rule that would have removed its killing leg.
3. **Two-sided counterfactuals.** On one side, each flagged leg is swapped for **passed** tracker legs at the same 2c ask band (the passed winners and losers). On the other, flagged legs are dropped and the ticket keeps only clean legs.
4. **A placed-vs-passed selection test** at matched date × sport × class × mid band.
5. **A stem-concentration (kill-share) test** at the leg level.

---

## 0. Verdict

**No probability change and no promotion.** The finding is about compliance and the audit: **the v785 rule set, applied before placement, would have removed the killing leg on 12 of the 16 settled one-miss losses.** By the swap counterfactual, it would also have raised expected ticket wins from 5 settled to 9.2 (8.1 expected at the ask). Most of that gain sits in one rule, R755-5 (`*PROT` YES at 96c or more), and on one slate (Dec 25). So it is a strong in-sample replay, not forward evidence. This pass adds **about 210 looks with 0 promotions**, and the topic now stands at **about 1,120 looks, 0 promotions**.

| # | Question | Result | Consequence |
|---|---|---|---|
| 1 | Are the ticket outcomes CLA-785 used correct? | 251 eligible tickets, not 254: 3 carry sealed Dec 26–27 legs. Of the 6 "wins": **2 cash-outs** (one had 4 graded misses), **3 settled won with one leg Kalshi grades a miss** (all the same D. Jones Jr. steals 3+ NO leg, value exactly 3), **1 clean full win** (6 legs, 2×). | **New audit rule A842-1 (settlement reconciliation).** Post-mortems must tag every ticket as `won_full`, `won_with_graded_miss`, `cashed_out` or `lost`, and must never use `ticket_won` alone. |
| 2 | What killed the one-miss tickets? | 16 settled one-miss losses (21 minus 2 sealed minus 3 won-with-miss). **12 died on a v785-flagged leg**: 5 on `*PROT` YES under 96c (4 on one stem, G. Antetokounmpo REB 8+ at 90c, carried on 10 of 27 Dec 25 tickets), 5 on unprotected YES props, 2 on NCAAB. 4 died on clean legs (NHL NO ceilings ×2, NBA PTS and STL NO ceilings). | CLA-785's "0 rescues" applied to R1/R2 only. **The full rule set touches 75% of one-miss losses.** |
| 3 | How do flagged legs perform? (ticket-leg weighted, event-clustered) | **`*PROT` YES under 96c: −6.5 pp vs ask (SE 1.7, 1,777 ticket-legs, 39 events), F3 −7.7, F4 −5.7.** Unprotected YES −2.6 (2.5). NCAAB −2.9 (2.4). R1 tighter rung only −0.5 (2.4). **Clean legs +0.1 (1.0, 5,131).** `*PROT` 96c+: 299 ticket-legs, all hit. | Replicates CLA-296/559/785 (same window). R755-5 is the rule that matters. R1 alone has no hit-rate effect (as CLA-785 found). |
| 4 | Swap flagged legs for passed legs at the same ask band (multiplier unchanged) | Expected wins **9.25** with a walk-forward replacement table (earlier dates only) vs 5 settled vs 8.10 at Π ask. The pooled table gives 9.30. Swapping only the **`*PROT` under 96c legs gives 8.20**, all of it in F4. Without Dec 25: swap 5.19 vs 2 settled vs 6.73 at Π ask. | The swap restores roughly the ask-implied win count. The gain is real in direction but rests on F4 and one stem, and 6 wins cannot be tested. **Swap at the same band, never drop**, if the target multiplier is to be kept. |
| 5 | Drop flagged legs and keep the clean ones (shorter tickets) | **64 of 251 tickets (25.5%) would have settled won** vs 5 (2.0%). The mean ticket shrinks from 39.0 to 20.4 legs. Expected at Π clean ask: 57.5. | Raises ticket hit rate 13× at a lower multiplier. Not an EV claim: outside Dec 25 the clean legs ran slightly below their asks at ticket level (47 won vs 52.7 expected). |
| 6 | Payout per $1 staked per ticket (posted 1/Π ask proxy) | Settled: $422.5 back on $251. **$418 of that is the 3 won-with-graded-miss Dec 25 tickets.** Without Dec 25: settled $4.19 on $226, swap $80.4, drop $91.2. | The headline December return comes from the 3 tickets whose settlement contradicts the leg grades. Until A842-1 explains them, no ROI claim stands. |
| 7 | Does the builder pick worse legs than it passes? | Placed minus passed at matched date × sport × class × mid band, non-NCAAB: **+0.5 pp (SE 0.9, 1,353 legs, 124 games)**. NCAAB **−5.0 (2.9, 197)**. NBA unprotected YES −1.9 (2.0). | Leg picking is neutral against the mid outside NCAAB, and adverse in NCAAB, which supports the exclusion. The losses come from **which classes** are admitted, not from picking within a class. |
| 8 | Stem concentration (share of the wave's tickets carrying the stem) | Clean unique legs: share ≤ 25% **+1.3 (0.7, 2,355)**; 25–50% −1.9 (2.6, 231); **> 50% −8.7 (2.7, 41 legs, 6 events)**. | Same direction as CLA-785 R2 (−5.5). It rests on 6 events, 37 of the 41 legs in F4. R755-2 stays a shadow audit, now with a kill-share alarm. |
| 9 | Passed-winner supply for swaps | Ask-band matched supply covers **70% of flagged unique legs** (2,408 needed, 713 short). There is none on Dec 1–2 (tracker starts Dec 3) and little below 80c. Passed tracker legs at 90–96c hit at their ask (91.2 / 91.6 / 94.0 vs 90.5 / 92.5 / 94.5). | Swaps are feasible on most slates for 85c+ legs. Low-price flagged legs (tighter rungs at 60–80c) have no calibrated replacement. Those tickets must change rung structure, not swap. |
| 10 | Dabble | No new pre-holdout Dabble grades (44 slips, Nov 28–Dec 11, as in CLA-785 W8). | No change. Slips stay exactly 16 legs. |

**Bottom line for winning each parlay leg.** The rule that would have saved the most tickets in December is already written: **YES player props only on `*PROT` at 96c or more** (R755-5). The December failure is that it was not enforced before placement. On Dec 25 a 90c `*PROT` rebound leg sat on 10 of 27 tickets and killed 4 one-miss tickets by itself. The new fixes are audit fixes: reconcile settlements, keep sealed legs out of post-mortems, and enforce the class rules with a same-band swap rather than a drop. Within admitted classes, the builder picks legs no better and no worse than the mid.

---

## 1. Data and leakage control

| Extract | Rows | Window | Use |
|---|---|---|---|
| `CLA-842_scripts/e842_legs.jsonl` (built here from CLA-785 `e785` + `t785`) | 9,790 ticket-legs, 254 combos; rule flags `b_prot96`, `b_unprot`, `b_cbb`, `b_r1`, `bad` | Dec 1–26 | C1–C5 |
| `CLA-785_scripts/tk785_tickets.jsonl` | 254 tickets, `won` from `ticket_won` | Dec 1–26 | settlement flag |
| `CLA-842_scripts/j842.jsonl` (earlier attempt of this brief) | 19,888 tight tracker legs (last mid `m`, ask `a`, width `w`, outcome `y`), 2,179 placed; NBA, NHL, NCAAB | Dec 3–26 | passed-leg swap pool, C6 |
| `legs_all.jsonl` (raw; read only through `jq` filters that drop sealed tickers) | settlement fields `ticket_won`, `ticket_pnl`, `cashed_out`, `kalshi_value` | Dec 1–26 | A842-1 audit |

Leakage controls:
- Placed legs keep `date < 2026-12-27` and tickers that do not match `26DEC2[789]|26DEC3`.
- **New in this pass: tickets that carry any sealed leg are dropped** (`XKABV3R2D`, `CB3VL4OFU`, `4Y2WL4CGT`, 68 rows in total). Their settled outcome depends on sealed games, so it cannot be used. CLA-785 kept all three in its 254, and two of them were among its 21 one-miss tickets.
- The swap pool uses **passed** legs only (`pl == false`), never NCAAB. It is restricted to classes a live ticket may carry: NO ceilings, plus YES floors at a mid of 96c or more as the `*PROT` proxy (CLA-808: the `*PROT` mid equals the twin mid within 1c on 74% of legs).
- The walk-forward swap table uses only dates **strictly before** the ticket date, with at least 30 legs per 2c band. Otherwise it falls back to the ask.
- No outcome enters a flag. Flags depend only on class, ask, sport and wave structure.

Standard errors are clustered by event (placed legs) or game (tracker legs). `gap` is hit minus price, in pp. NCAAB appears only as a research cell; every live-relevant number excludes it or reports it separately.

---

## 2. Results

### C0. Settlement audit (A842-1)

| Combo (last 9) | Date | Legs | Graded misses | `ticket_won` | `cashed_out` | `ticket_pnl` | Π ask → posted × | Status |
|---|---|---|---|---|---|---|---|---|
| 7GL3BFDWF | Dec 1 | 6 | 0 | true | — | $0.87 | 0.530 → 2× | **won_full** |
| FI7VAYTV7 | Dec 26 | 10 | 0 | true | **true** | $5.45 | 0.443 → 2× | **cashed_out** (all legs hit; held, it would have won) |
| NTDGYIK6W | Dec 26 | 27 | **4** | true | **true** | $3.28 | 0.0042 → 237× | **cashed_out** (would have lost) |
| MZNGRATHN | Dec 25 | 45 | 1 | true | — | $364.27 | 0.0061 → 164× | **won_with_graded_miss** |
| PSPHSHSCH | Dec 25 | 50 | 1 | true | — | $69.28 | 0.0151 → 66× | **won_with_graded_miss** |
| E2I2NMAUR | Dec 25 | 45 | 1 | true | — | $97.25 | 0.0052 → 194× | **won_with_graded_miss** |

- On all three `won_with_graded_miss` tickets, the miss is `KXNBASTL-26DEC25DENGSW-DENDJONES5-3` NO, with `kalshi_value` "3" and `kalshi_outcome` "miss".
- Across all other pre-holdout rows where the settled value equals the strike, grading is consistent: 400+ rows with YES = hit and NO = miss, and every one of those tickets lost when it had a miss. So the three tickets are not a general at-strike convention problem.
- Two explanations remain open: (a) a stat correction after settlement (3 steals revised to 2), or (b) a Protected Picks settlement path that forgave this leg. Neither can be checked without Kalshi settlement detail. **Until it is explained, these three tickets carry 99% of December's settled payout on the ledger, and no December ROI number is trustworthy.**
- `legs_all.jsonl` marks cash-outs as `ticket_won: true`. That is the known loss-autopsy trap, and CLA-785 inherited it (6 wins instead of 4 settled).

### C1. One-miss autopsy with the full v785 rule set

16 settled one-miss losses (21 one-miss in CLA-785, minus 2 sealed, minus the 3 won-with-miss):

| Killing leg's flag | Tickets | Legs (ask) |
|---|---|---|
| `*PROT` YES under 96c (R755-5) | **5** | G. Antetokounmpo `KXNBAREBPROT` 8+ at 90c on Dec 25, killing 4 tickets (the stem sat on 10 of 27 tickets that day); B. Stirtz `KXNBAPTSPROT` 5+ at 80c on Dec 25 |
| Unprotected YES prop | **5** | Dec 1 Adebayo PTS 10+ (92c), Dec 1 Dosunmu PTS 10+ (91c), Dec 2 Wiggins AST 2+ (58c), Dec 10 Simons 3PT 1+ (83c), Dec 26 A. Thompson REB 4+ (93c) |
| NCAAB | **2** | Dec 3 total YES 148 (82c), Dec 9 spread NO (89c) |
| Clean | 4 | NHL Roy PTS 2+ NO (90c), NHL Raymond AST 2+ NO (88c), NBA Marshall PTS 15+ NO (87c), NBA Vassell STL 3+ NO (86c) |

- 12 of 16 (75%) killing legs would not have been on a v785-compliant ticket. CLA-785's "0 of 21" was correct only for R1/R2.
- **Concentration is the force multiplier.** One 90c `*PROT` leg on 37% of a slate's tickets produced 4 of the 16 one-miss losses.
- Only 7 of 251 tickets were fully compliant (0 flagged legs). The mean flagged share per ticket was 50%.

### C2. Leg calibration by rule (ticket-leg weighted, event-clustered)

| Rule cell | Ticket-legs | Events | Hit | Ask | Gap (SE) | Brier | By fold |
|---|---|---|---|---|---|---|---|
| `*PROT` YES under 96c | 1,777 | 39 | 82.6 | 89.0 | **−6.5 (1.7)** | 0.146 | F3 −7.7 (3.8), F4 −5.7 (1.5) |
| `*PROT` YES 96c+ | 299 | 30 | 100 | 97.9 | +2.1 (0.2) | 0.0006 | F3 +4.0 (n 9), F4 +2.1 |
| Unprotected YES prop | 1,187 | 108 | 81.4 | 84.0 | −2.6 (2.5) | 0.138 | −5.9, −3.1, 0.0, −0.5 |
| NCAAB (any class) | 1,173 | 184 | 83.5 | 86.3 | −2.9 (2.4) | 0.134 | +0.9, −5.6, −3.5 |
| R1 tighter rung (no other flag) | 522 | 73 | 82.2 | 82.6 | −0.5 (2.4) | 0.143 | −1.5, +1.9, −7.9, +3.8 |
| **Clean** | 5,131 | 175 | 88.7 | 88.6 | **+0.1 (1.0)** | 0.095 | +1.1, −0.8, +0.1, +0.4 |

By 2c ask band, clean vs flagged hit rate: 90c 92.5 vs 87.9; 92c 92.2 vs 85.6; 94c 94.7 vs 87.3. **Flagged legs priced at 90–95c hit like 86–88c legs.** That band is where the long tickets are built.

### C3. Ticket counterfactuals (251 tickets, settlement-true outcomes)

Arms:
- **Settled** is the ledger with cash-outs held to settlement. FI7VAYTV7 counts as won (every leg hit); NTDGYIK6W counts as lost.
- **Swap** keeps each clean leg's realized outcome and replaces each flagged leg with the hit rate of passed tracker legs in its 2c ask band (fallback: the ask), so the multiplier is unchanged. For a won ticket the kept legs count as 1.
- **Drop** keeps only the clean legs: the ticket wins if all of them hit.

| Arm | All 251 | F1 (61) | F2 (47) | F3 (62) | F4 (81) | Without Dec 25 (226) |
|---|---|---|---|---|---|---|
| Settled wins | **5** | 1 | 0 | 0 | 4 | 2 |
| Expected at Π ask | 8.10 | 3.15 | 1.35 | 0.72 | 2.88 | 6.73 |
| Swap, all flags (walk-forward table, reference) | **9.25** | 3.02 | 0.74 | 0.06 | 5.43 | 5.19 |
| Swap, all flags (pooled table) | 9.30 | 2.94 | 0.83 | 0.06 | 5.47 | 5.21 |
| Swap `*PROT` under 96c only (walk-forward) | **8.20** | 1.00 | 0 | 0.05 | 7.15 | 2.30 |
| Swap unprotected YES only | 5.47 | 1.92 | 0.31 | 0 | 3.24 | 3.41 |
| Swap NCAAB only | 6.40 | 1.91 | 0.49 | 0 | 4.00 | 3.40 |
| Swap R1 only | 3.32 | 1.00 | 0 | 0 | 2.32 | 2.00 |
| **Drop flagged legs: settled wins** | **64** | 20 | 6 | 9 | 29 | 47 |
| Drop: expected at Π clean ask | 57.5 | 21.6 | 8.0 | 11.1 | 16.8 | 52.7 |
| Payout per $1 ticket, settled | $422.54 total | $1.89 | $0 | $0 | $420.65 | $4.19 |
| Payout, swap | $216.20 | $43.91 | $8.71 | $8.27 | $155.31 | $80.43 |
| Payout, drop | $245.64 | $43.18 | $11.03 | $11.70 | $179.74 | $91.19 |

(n/c: not computed. The stake column is $1 per ticket, so the payout column reads as dollars returned on $251, $61 and so on. Payouts use the posted 1/Π ask and ignore the fill-efficiency haircut, CLA-798.)

Readings:
- **Swap is the multiplier-neutral fix.** It lifts expected wins above both the settled count and the ask-implied count, because the clean legs ran at their asks while the flagged legs did not. Swapping R1 or unprotected-YES legs alone *lowers* the count below settled. On the few won tickets those legs had hit, and swapping a realized hit for a 0.9 probability costs expectation. That is why R1 earns no hit-rate credit (CLA-785 agrees).
- **The `*PROT` under 96c swap carries the gain, and only in F4.** In F1–F2 there were no `*PROT` legs (they start Dec 15). F3's tickets had other misses as well.
- **Drop raises ticket hit rate from 2.0% to 25.5%.** It does so at about half the leg count, so the multiplier falls sharply (mean Π clean ask 0.23 vs Π ask 0.032). It is a hit-rate fix, not an EV fix.
- **Every payout comparison is dominated by the three Dec 25 won-with-graded-miss tickets.** Without Dec 25, both rule arms return about 20 times the settled ledger. With Dec 25, the settled ledger looks best only because of those three settlements. **No arm is EV-positive outside Dec 25** ($80–$91 back on $226). Removing bad legs does not fix 39-leg ticket economics.
- Six wins cannot carry a ticket-level significance test. A Poisson z on 9.25 against 5 is about 1.4. The evidence for the rules is the leg table (C2), not this one.

### C4. Passed-winner supply

Unique flagged legs needing a replacement, against passed tracker legs in the same date and 2c band:
- Total need 2,408; **short 713 (30%)**.
- Dec 1–2: tracker coverage starts Dec 3, so all 310 needed are short.
- Dec 21: short 112 of 441.
- Most shortfalls fall below an 80c ask (tighter rungs and low-price YES).
- Dec 9–11, 18, 22–23 and 25–26 were 87–100% covered.

Passed tracker legs (non-NCAAB, allowed classes) by 2c ask band, hit vs ask: 80c 76.5 vs 81.0; 84c 81.8 vs 84.5; 86c 86.5 vs 86.5; 88c 87.4 vs 88.5; **90c 91.2 vs 90.5; 92c 91.6 vs 92.5; 94c 94.0 vs 94.5; 96c 95.5 vs 96.5**; 98c 96.3 vs 98.3. Passed legs are calibrated at the mid and run about half the width below the ask, the CLA-545 fill-ask effect.

### C5. Placed vs passed at matched cells (selection skill)

For each placed tracker leg, `diff` = (y − mid) minus the mean (y − mid) of passed legs in the same date × sport × class × mid band (only cells with at least 10 passed legs).

| Cell | n | Games | Placed gap vs mid | diff (SE) |
|---|---|---|---|---|
| Non-NCAAB, all | 1,353 | 124 | +1.2 | **+0.5 (0.9)** |
| NBA NO ceiling | 903 | 92 | +1.6 | +1.3 (1.1) |
| NBA YES floor (unprotected) | 343 | 72 | −0.3 | −1.9 (2.0) |
| NHL NO ceiling | 107 | 32 | +2.5 | +1.3 (3.1) |
| NCAAB | 197 | 115 | −2.1 | **−5.0 (2.9)** |
| Folds F1–F4 (non-NCAAB) | | | | −1.6, **+3.5 (1.2)**, 0.0, −1.9 |
| Mid band 90–93 / 93–96 | 510 / 79 | | | +2.7 (1.2) / −6.2 (3.8) |

- Within admitted non-NCAAB classes, the builder's leg choice is neutral against the mid. No fold sign is stable, so there is no selection edge to protect or fix.
- **NCAAB placed legs did 5 pp worse than the NCAAB legs we passed.** That is the third independent reason for the exclusion (after CLA-785 W5 and C2).
- The tracker sample places few legs at 93c+ (79 legs). The −6.2 cell has n < 100 and is noted only.

### C6. Stem concentration

Unique non-NCAAB legs on dates with at least 4 tickets, by share of the date's tickets carrying the stem:

| Share | Clean: n, gap (SE) | Flagged: n, gap (SE) |
|---|---|---|
| ≤ 25% | 2,355, **+1.3 (0.7)** | 1,602, −2.0 (1.1) |
| 25–50% | 231, −1.9 (2.6) | 133, −8.5 (3.8) |
| > 50% | 41, **−8.7 (2.7)**, 6 events | 36, +5.9 (2.9), 4 events |

- Clean legs carried on more than half of a wave miss more. That cell rests on 6 events, and 37 of the 41 legs are F4. It is consistent in sign with CLA-785's R2-only −5.5, but it is not a calibration finding: it is too few events, and the flagged > 50% cell has the opposite sign.
- The operational point stands without the gap: a leg on a share s of the tickets kills that share of the wave when it misses. With 27 tickets and s = 0.37, one 90c leg holds a 10% chance of killing 10 tickets.

### C7. Stat-family check on the clean one-miss killers

Three of the four clean killers were NO ceilings on low-count stats (steals, assists, points 2+ in NHL). By stat family:
- NBA STL NO: 59 unique placed legs, 91.5 vs 90.5.
- NHL AST NO: 69, 84.1 vs 91.3; ticket-weighted −9.2, F2 −10.7, F3 +0.8.
- NHL PTS NO: 412, 84.0 vs 83.7.
- Tracker NO ceilings by stat (NBA 3PT, AST, PTS, REB; NHL PTS; 989–1,350 legs each): −0.2 to +1.3 vs mid, no fold-stable sign.

**No stat-family veto is justified.** NHL assists NO is the one cell to keep watching (CLA-340 already notes same-unit dependence).

---

## 3. Fixes, rules and shadow spec (v842)

All items are research or shadow only. None changes a live leg probability.

| Code | Type | Rule | Evidence |
|---|---|---|---|
| **A842-1 SETTLE_RECONCILE** | Post-mortem audit (new) | For each ticket, `status` = `cashed_out` if any row has `cashed_out`; else `won_full` if `ticket_won` and 0 graded misses; else `won_with_graded_miss` if `ticket_won` and at least 1 graded miss; else `lost`. Report `won_with_graded_miss` as an alarm, with the leg, `kalshi_value` and strike. Hit-rate and ROI tables count only `won_full` (cash-outs are held to settlement by leg grades). | C0: 2 cash-outs and 3 conflicts among 6 "wins" |
| **A842-2 SEALED_TICKET_GUARD** | Post-mortem audit (new) | Drop the **whole ticket** if any leg ticker matches the sealed tokens, not just the leg. Never print a raw ticket row before this filter. | 3 tickets, 68 rows; one incident this pass |
| **R842-1 PREBET_CLASS_BLOCK** | Pre-bet audit (enforces standing rules) | Block placement if any leg is (a) `*PROT` YES with ask < 0.96, (b) a YES player prop not on a `*PROT` series, or (c) NCAAB. Repair with R842-2. | C1 12/16; C2 −6.5 (1.7) |
| **R842-2 SAME_BAND_SWAP** | Construction (shadow) | Replace a blocked leg with an unused candidate in the same 2c ask band (keeps Π ask within ±2% per swap) from an allowed class, a different game and stem, sorted mid first (R785-2). If none exists, rebuild the ticket at a lower rung; never drop to a tighter ceiling rung on the same player (switch players). | C3 swap 9.25 vs 5; C4 70% supply |
| **R842-3 KILL_SHARE_ALARM** | Pre-bet audit (shadow) | Alarm when any stem's share of the wave's tickets exceeds 0.25 and its ask is below 0.96. Hard flag above 0.50 (R755-2). | C6; Dec 25 stem 10/27 |
| R755-5, R785-1/2/3, RESCREEN | Carried | Unchanged | C2 replicates R755-5 |

### 3.1 Pseudocode

```
def postmortem_ticket(rows):                      # rows: legs_all rows of one combo, sealed filter applied first
    if any(SEALED.search(r.ticker) for r in rows): return None          # A842-2
    misses = [r for r in rows if r.result == "miss"]
    if any(r.cashed_out for r in rows): status = "cashed_out"
    elif rows[0].ticket_won and not misses: status = "won_full"
    elif rows[0].ticket_won: status = "won_with_graded_miss"            # alarm
    else: status = "lost"
    flags = {r.key: classify(r) for r in rows}    # prot_under_96 / unprot_yes / ncaab / r1 / clean
    killer = misses[0] if len(misses) == 1 else None
    return {status, n_miss: len(misses), killer_flag: flags.get(killer.key) if killer else None, ...}

def prebet_block_and_swap(ticket, pool, wave):    # pool: current candidate legs with mid, ask, cls, game, stem
    out = []
    for leg in ticket.legs:
        if not blocked(leg): out.append(leg); continue                 # R842-1
        band = floor(round(leg.ask*100)/2)*2
        cands = [c for c in pool if allowed(c) and band_of(c) == band
                 and c.game not in games(out) and c.stem not in stems(out)
                 and share(c.stem, wave) <= 0.25]
        if cands: out.append(max(cands, key=lambda c: (floor(c.mid*50), c.kappa, -c.width)))  # R785-2 order
        else: return {"action": "REBUILD", "reason": "no same-band candidate", "leg": leg.key}
    return {"action": "PLACE_SHADOW", "legs": out, "pi_ask_ratio": prod(a for out)/prod(a for ticket.legs)}
```

### 3.2 Shadow-output schema `cla842.postmortem.v1`

Ticket rows:

| Field | Type | Meaning |
|---|---|---|
| `combo`, `slate_date`, `fold` | str | |
| `status` | enum | `won_full`, `won_with_graded_miss`, `cashed_out`, `lost` |
| `n_legs`, `n_graded_miss` | int | |
| `sealed_legs` | int | must be 0, otherwise the row is not emitted |
| `n_flag_prot96`, `n_flag_unprot`, `n_flag_ncaab`, `n_flag_r1` | int | R842-1 / R755-1 counts |
| `killer_leg`, `killer_flag` | str | only when `n_graded_miss == 1` |
| `pi_ask`, `pi_ask_clean` | float | |
| `exp_win_swap`, `exp_win_drop` | float | the C3 arms; the swap table is walk-forward |
| `swap_short` | int | flagged legs with no same-band candidate |
| `max_kill_share` | float | max stem share in the wave |
| `settle_conflict_detail` | obj | leg, strike, `kalshi_value`, `kalshi_outcome` when the status is `won_with_graded_miss` |

Wave rows: `n_tickets`, `n_compliant`, `max_kill_share`, `stems_over_025`, `stems_over_050`, `status_counts`.

The prototype is `CLA-842_scripts/cla842_postmortem_audit.py`: stdlib only, unexecuted, with a unittest block over constructed fixtures. It implements A842-1, A842-2, the R842-1 classifier, the R842-2 same-band swap and the C3 swap and drop expectations.

---

## 4. Promotion criteria

| Item | Bar (post-holdout data only, paper, Blaine's yes before wiring) |
|---|---|
| A842-1, A842-2 | Audit-only, with no probability effect. Ready for shadow on Blaine's yes. Done when 5 consecutive slates show 0 sealed tickets in any post-mortem table and every `won_with_graded_miss` is explained from Kalshi settlement detail. |
| R842-1 | `*PROT` YES 90–96c gap ≤ −3 pp at forward t ≥ 3.0 on ≥ 300 unique legs over ≥ 10 slates (the in-sample replication is at z ≈ 3.8 ticket-weighted, about 2.7 unique). Unprotected YES and NCAAB are already barred live; R842-1 only enforces those bars. |
| R842-2 | 10 slates in shadow: the swapped build must keep Π ask within ±5% of the original, raise its mean leg mid by ≥ 1 pp, and leave ≤ 20% of flagged legs short. Scored on mids, never outcomes. |
| R842-3 | 15 waves in shadow: report realized kill share. Promote only with R755-2. |
| Ticket-level claims | No promotion from ticket wins until at least 30 `won_full` tickets exist in the forward sample. |

---

## 5. Multiple-testing ledger (`CLA-842_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest \|z\| (n ≥ 20) | Promoted |
|---|---|---|---|
| T0 placed vs passed by sport × class × mid band × placed flag (descriptive) | 59 | n/a (no SE) | No |
| C2 rule cells × fold | 26 | 3.8 (`*PROT` under 96c, replication of a standing rule) | No |
| C3 ticket arms × fold (incl. walk-forward and without Dec 25) | 45 | about 1.4 (Poisson, swap vs settled) | No |
| C5 placed vs passed (matched) | 13 | 2.9 (F2 +3.5); NCAAB 1.7 | No |
| C6 stem-share cells | 17 | 3.2 (clean > 50%, 6 events) | No |
| C7 NO ceiling stat families (placed and tracker, × fold) | about 50 | about 2 | No |
| **Total** | **about 210** | Holm 5% bar for 210 looks ≈ \|z\| 3.7; topic-wide (about 1,120) ≈ 4.1 | **0** |

The only cell above 3.7 is the `*PROT` under 96c gap, the same window and rule as CLA-296/559/785. It is a replication, not new evidence.

---

## 6. Red team (Maya) and limitations

1. **Everything is in-sample to the rule-making window** (Dec 1–26). R755-5 was written from these fills. The real test is the sealed Dec 27+ holdout.
2. **The swap gain sits on one slate and one stem.** Without Dec 25, swap gives 5.19 against 6.73 at Π ask and 2 settled. That is above settled, but below the ask-implied count, so outside Dec 25 the flagged legs were not the whole story.
3. **The swap pool is the tracker, not the live candidate pool.** It covers NBA, NHL and NCAAB only. It has no NFL, no `*PROT` series (the 96c YES-floor proxy stands in) and no tail-total boosters outside NCAAB. On a real slate the builder may lack a same-band candidate more often than the 30% shortfall measured here.
4. **Drop arm wins are not comparable to settled wins**, because the multiplier falls about 7× on average. They are reported only because the brief asks for ticket hit rates.
5. **The three won-with-graded-miss tickets are unexplained.** If Protected Picks forgives one leg, every one-miss analysis (here and in CLA-401/785) needs re-reading: one-miss tickets would be wins, not losses. That makes A842-1 the first thing to settle.
6. **Payouts use the posted 1/Π ask**, not realized fill efficiency (CLA-798 shows realized efficiency below 1).
7. **C6 and C5 cells are small** where they are interesting (6 events; 79 legs).
8. **The holdout incident** (§ header) exposed one sealed leg result to this session. It was not used. Any later brief that tests NBA moneylines on Dec 27 should note that one Claude session saw one such result.
9. **Ask bands use rounded cents.** The descriptive passed-leg band table in C4 used floor binning on raw floats, which can shift a few legs by one band. The counterfactual passes use rounding.

---

## 7. Files

- Report: this file.
- `research/claude_architect/reports/CLA-842_scripts/`:
  - `j842.jsonl`: tracker legs with placed flags (earlier attempt; reused).
  - `e842_legs.jsonl`: 9,790 ticket-legs with v785 rule flags, rung rank and stem share.
  - `c1_ticket_counterfactual.json`: first pass (ledger `ticket_won`, before the cash-out and sealed fixes; superseded).
  - `c1b_ticket_counterfactual.json`: sealed tickets dropped, cash-outs still counted as won (superseded).
  - `c5_ticket_counterfactual_settled.json`: **reference** ticket arms (settlement-true, walk-forward swap table).
  - `c5b_pooled_table_settled.json`: the same arms with the pooled swap table.
  - `c3_rule_gaps.jsonl`, `c4_supply_and_wf_swap.json`, `c6_placed_vs_passed.json`.
  - `cla842_postmortem_audit.py`: unexecuted prototype with unittest.
  - `multiple_testing_ledger.jsonl`, `README.md` (programs).

The research-only hold (Dec 27, 12:36 PM PT) applies. Nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
