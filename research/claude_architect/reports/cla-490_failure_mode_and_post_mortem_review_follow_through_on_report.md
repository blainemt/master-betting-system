# CLA-490: Failure-Mode and Post-Mortem Review, Follow-Through on CLA-459 ("5. Status at 5:23 PM PT")

**Author:** Claude Architect, Worker 4 · **Written:** Sun Dec 27 2026, 11:30 PM to about midnight PT · **Status:** research and spec only.

**Guardrails.**
- No SQLite database was opened: not `master.db`, `pm.db` or `snapshots.db`, no `-wal`/`-shm` file, and not `odds_hist.db`.
- No order or RFQ was sent. No production code, daemon, commit or push was touched.
- The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing here enters a live ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Only legs graded on Dec 26 or earlier were read, all through sibling extracts with 0 sealed rows (`CLA-465_scripts/legs465b.jsonl`, `horizon465.jsonl`; `CLA-459_scripts/d26_legs.jsonl`). No Dec 27+ result was opened.

**Runner.** `python3` needed approval and was not used. Every number comes from inline `jq`; the programs are in `CLA-490_scripts/README.md`. The Python gate in §8 is an **unexecuted** prototype.

**Evidence tags.** **[M]** measured in this run · **[R]** from a named repo report · **[S]** spec or design proposal.

---

## 0. Bottom line

CLA-459 found that 9 tickets placed after GB-145's 5:23 PM status note on Dec 26 ($44.83) all lost. It proposed six rules (K1–K6). It also said that every threshold except the 96¢ `*PROT` rule was chosen with that one evening in view. This follow-through tests those rules **outside the window**: 239 placed tickets from Dec 3–25 and all 38 Dec 26 tickets, with two-sided ticket counterfactuals against a random-drop null.

1. **CLA-459 reproduces exactly** [M]: 345 placements, 65 misses against 40.1 expected, and all 9 replay rows in its §5.
2. **The standing rules carry all the rescue value.** These are: drop `*PROT` YES under 96¢ or unpriced, drop unprotected YES props, drop NCAAB.
   - Before Dec 26 they rescue **25 tickets against 15.7 by random drop**. On Dec 26 they rescue **12 against 1.2** [M].
   - On the 96¢ rule alone: **16 against 6.9** before Dec 26, **11 against 1.0** on Dec 26.
3. **K2 (booster band) is half wrong outside the window.**
   - The **total-YES-floor** part fails. Core-5 90–99¢ total floors hit **87.0% against a 92.0¢ ask** (23 unique legs). NBA alone: 78.6% against 91.6¢ (14). NCAAB: 81.8% against 92.4¢ (55) [M].
   - The **90¢ floor cuts the best cell**: NBA tail-total NO at 85–90¢ hit **94.4% against 86.8¢** (36 legs, before Dec 26) [M].
   - The corrected rule **K2b** (tail-total NO only, 85–99¢, one per game) hit **59 of 61 unique legs from Dec 16–26 against an 88.9¢ ask**. That is a game-clustered z of **3.33 at the ask**, but only **2.20 at the mid** (n 42). The mid is the standing leg probability, so K2b is **still below the t ≥ 3.0 bar** [M].
4. **V4 is contradicted.** V4 says no game-line leg in a game that also has player legs. Before Dec 26 such legs hit **+2.1 pp over the ask** (n 138) and +1.6 pp (n 309). Game-line legs alone in their game did −4.5 pp [M]. **Drop V4.**
5. **K5 (cap of 6 legs per game) is a price rule in disguise.**
   - Within a leg class, cell size has no gradient. Clean classes go +1.2 / −0.9 / +0.1 pp at 1–3 / 4–6 / 7+ legs per game. Sub-96¢ and unprotected YES legs are −8.5 / −5.6 / −7.2 at every size [M].
   - K5 rescues 10 pre-Dec 26 tickets. Dropping the same number of **lowest-ask** legs, ignoring game, rescues exactly the same 10 [M].
   - **Keep the cap as an exposure flag, not a hit-rate veto.**
6. **K3 (pregame only) now has an out-of-window reason** but no ticket-level effect.
   - Core-5 in-game legs before Dec 26 hit **84.3% against a 91.0¢ ask** (198 placements, 17 games, z −2.54). In-game NO ceilings: −6.0 pp, z −2.18 [M].
   - Dropping them rescues 1 ticket against 0.74 by random drop [M].
7. **K6 (skip-and-report) holds on every Dec 26 rung ticket.** None of the 26 tickets tagged 15X–1000X could reach its rung, or rung × haircut, after the standing rules. Their median remaining multiple is 14.8x [M].
8. **Two-sided dollars.** Gross payout at the ask product, before the fill haircut. Before Dec 26 the real tickets staked **$457.49** and paid back **$302.74**.
   - The standing rules alone would have left clean tickets paying **$589.06**.
   - Adding CLA-459's K2/K3/K5 on top cuts that to **$297.96** [M]. The extra rules remove more winning value than misses.
   - On Dec 26: $203.65 staked, $0 back; $157.33 under the standing rules; $149.71 with everything.
   - These are upper bounds. CLA-470 measured fills at about $0.41 per $1 of mid-fair value [R].
9. **Fix list that would have raised ticket hit rates, in order:**
   - (a) Enforce the standing rules (96¢ `*PROT`, no unprotected YES, no NCAAB). This is already on record.
   - (b) Skip any rung the admissible pool cannot reach (K6).
   - (c) Pregame only (K3), as a status rule.
   - (d) Keep K2b tail-total NO as the only booster candidate, in shadow.
   - Nothing new is promoted.

---

## 1. Scope, data and what changed since CLA-459

- **Sports.** The core six only. NCAAB is reported separately for reference and stays excluded from live tickets. No soccer, tennis or UFC rows exist in the inputs.
- **Placed legs.** `CLA-465_scripts/legs465b.jsonl`: 10,953 ticket-legs on 277 tickets, Dec 3–26, all graded, 0 sealed. Classes: PROP_CEILING_NO 4,922; PROT_FLOOR_YES 2,626 (Dec 20 onward); STD_PROP_YES 1,318; ALT_SPREAD_NO 684; TAIL_TOTAL_NO 561; TOTAL_FLOOR_YES 505; MONEYLINE_YES 202; SPREAD_YES 79; MONEYLINE_NO 56 [M]. 1,472 legs have no ask.
- **Horizon.** `CLA-465_scripts/horizon465.jsonl`: 4,994 legs with `h`, the hours from placement to tracker tip. It has **no Dec 26 in-game rows**, most likely because the `D26LIVE_*` and untracked tickets lack a tracker tip join. CLA-459's Dec 26 in-game numbers (ESPN scheduled starts) are therefore quoted, not recomputed.
- **What is new here.** CLA-459 looked at one evening (9 tickets, 11 games). This report tests the same rules on the **23 slates before it** and on all 38 Dec 26 tickets. Each rule is scored two-sided against a random-drop null and, where the rule drops low-priced legs, a price-matched null.
- **Not independent of earlier work.** CLA-452 and CLA-482 had already seen Dec 16–26 when they put the tail-total NO threshold at 85¢. So K2b's "forward" split is a re-test, not a clean forward test (§7).

## 2. Reproduction of CLA-459 [M]

Re-running CLA-459 §5's program on `d26_legs.jsonl` gives 345 window placements, 65 misses and 40.1 expected misses over 9 tickets. Every replay row matches CLA-459 §5 exactly: base, R1, R1+R2 and R1+R2+R3 (for example D26LIVE_PROT_1000X 65 / 13 / 2,635x → 31 / 4 / 24x → 27 / 3 / 12x → 9 / 0 / 2x). Its window class counts also match: total NO 53 of 54, spread NO 30 of 39, `*PROT` YES under 90¢ 91 of 129, 96¢+ 16 of 16.

**Caveat on the Dec 26 rows of `legs465b`.** `legs465b` leaves the ask null on many untracked and some `D26LIVE` legs. For example, J433's CBJ@WSH NO Over 9.5 miss has no ask, while the three `D26LIVE` copies of NO Over 12.5 carry 0.90. CLA-459 filled missing asks from the same leg's other placements. Dec 26 class counts in §3 therefore differ from CLA-459's tables. Window totals come from CLA-459's own file.

## 3. K2 booster band: tested on Dec 3–25 placed legs

### 3.1 By class and price band, core five vs NCAAB (unique legs, first placement's ask) [M]

| Group | Rule | Unique legs | Games | Hit % | Ask | Hit − ask (pp) | z | Brier |
|---|---|---|---|---|---|---|---|---|
| core 5 | **K2 as written** (total NO or total YES floor, 90–99¢) | 67 | 45 | 94.0 | 92.2 | +1.9 | 0.69 | 0.056 |
| core 5 | of which **total YES floor 90–99¢** | 23 | 16 | **87.0** | 92.0 | **−5.1** | −0.78 | 0.114 |
| core 5 | **K2b: tail-total NO 85–99¢** | 89 | 52 | **96.6** | 89.5 | **+7.1** | **3.53** | **0.038** |
| core 5 | all other game-line legs | 304 | 89 | 81.6 | 83.1 | −1.5 | −0.52 | 0.146 |
| NCAAB | K2 as written | 100 | 76 | 84.0 | 92.1 | −8.1 | −1.98 | 0.141 |
| NCAAB | of which total YES floor 90–99¢ | 55 | 45 | 81.8 | 92.4 | −10.6 | −1.72 | 0.161 |
| NCAAB | K2b | 83 | 59 | 90.4 | 89.8 | +0.5 | 0.14 | 0.089 |

These rows span Dec 3–26. The per-sport cells below are Dec 3–25 only (cells of at least 8 legs) [M]:

| Class | Sport | Band | Legs | Hit % | Ask | Gap (pp) |
|---|---|---|---|---|---|---|
| Tail-total NO | NBA | 85–90¢ | 36 | **94.4** | 86.8 | **+7.6** (z 1.92) |
| Tail-total NO | NBA | 90–99¢ | 18 | 100 | 91.8 | +8.2 |
| Tail-total NO | NHL | 90–99¢ | 15 | 93.3 | 93.1 | +0.2 |
| Tail-total NO | NBA | under 85¢ | 30 | 86.7 | 81.7 | +5.0 |
| Total YES floor | NBA | 90–99¢ | 14 | **78.6** | 91.6 | **−13.0** |
| Total YES floor | NBA | 85–90¢ | 23 | 91.3 | 87.2 | +4.1 |
| Spread NO | NBA | 85–90¢ | 43 | 88.4 | 87.5 | +0.9 |
| Spread NO | NBA | 90–99¢ | 12 | 91.7 | 92.5 | −0.8 |
| Spread NO | NHL | 90–99¢ | 11 | 90.9 | 93.1 | −2.2 |
| Spread NO | NBA | under 85¢ | 36 | 72.2 | 81.5 | −9.3 |

Reading:
- **Missed legs (fix):** total YES floors at 90¢+ and spread NO under 85¢ are the game-line legs that miss more than their price says. CLA-459's K2 admitted the first of these.
- **Passed winners (cost of K2's 90¢ floor):** NBA tail-total NO at 85–90¢ is the best-calibrated excess in the table. CLA-459's floor would have cut all 36 legs (34 hits).
- **Spread NO** sits at its ask at 85¢+. It has no edge and no shortfall. CLA-459's "shadow" status for it is right.
- **Moneylines** are too few in core 5 to read (≤ 5 per cell). The NCAAB ML YES under 85¢ cell is 84.2% against 74.4¢ (n 19), but NCAAB is excluded live.

### 3.2 K2b chronology [M]

| Period | Unique legs | Games | Hit % | Ask | Gap (pp) | z |
|---|---|---|---|---|---|---|
| Dec 3–15 | 29 | 17 | 96.6 | 90.6 | +5.9 | 1.56 |
| Dec 16–25 | 49 | 26 | 95.9 | 88.4 | +7.5 | 2.57 |
| Dec 26 | 11 | 9 | 100 | 91.5 | +8.5 | — |
| **Dec 16–26 at the ask** | **61** | 35 | **96.7** | 88.9 | **+7.8** | **3.33** |
| Dec 16–26 at the **mid** (rows with a bid) | 42 | 25 | 95.2 | 87.8 | +7.4 | **2.20** |
| same 42 rows at the ask | 42 | 25 | 95.2 | 88.7 | +6.5 | 1.92 |

- By sport (Dec 3–26): NBA 55 of 57, NHL 25 of 26, NFL 6 of 6, NCAAF 1 of 1.
- The three misses: UTA@BOS NO Over 244 at 85¢ (Dec 18), SAC@ORL NO Over 237 at 88¢ (Dec 21), CHI@PIT NHL NO Over 8 at 93¢ (Dec 8).
- The two NHL NO Over 9.5 misses in GB-145's Dec 26 menu (CLA-459 §3.5) were not placed through this class at 85¢+, apart from J433's CBJ@WSH leg, which `legs465b` holds without an ask.
- **Verdict.** K2b is the strongest booster lead in the repo. It replicates across three periods, and its Brier (0.038) beats every other game-line class. Two things keep it from promotion. At the mid it is below t = 3.0. And its 85¢ threshold was set by reports that had already seen Dec 16–26.
- Dabble's graded slip legs (`CLA-055_scripts/legs_graded.jsonl`) are player props only, so K2b has no Dabble counterpart to test.

## 4. Same-game rules: V4, V5, K5 [M]

### 4.1 V4: game-line leg in a game that also carries player legs (core 5, Dec 3–25, placements)

| Cell | Placements | Games | Hit % | Ask | Gap (pp) | z |
|---|---|---|---|---|---|---|
| game-line leg alone in its game on the ticket | 86 | 40 | 74.4 | 78.9 | −4.5 | −0.76 |
| 1 game-line leg + player legs in that game | 138 | 46 | 87.0 | 84.8 | **+2.1** | 0.58 |
| 2+ game-line legs + player legs in that game | 309 | 36 | 89.0 | 87.4 | **+1.6** | 0.51 |
| 2+ game-line legs, no player legs in that game | 50 | 15 | 82.0 | 87.1 | −5.1 | −0.94 |

The rule's premise is wrong in this sample. Game-line legs that share a game with player legs did as well as or better than their price. **V4 is dropped in v2 (§8).** GB-145 kept boosters off player games because of the price: same-game additions get a haircut in the RFQ (CLA-459 §3.6 [R]). That is a multiplier-efficiency question for the RFQ shadow, not a leg-accuracy rule.

### 4.2 V5: one game-line leg per game. Dependence, not accuracy

Same-ticket, same-game game-line pairs, unique pairs, all dates:

| Group | Pairs | Both missed | Expected if independent | Ratio | Any miss | Expected any miss |
|---|---|---|---|---|---|---|
| core 5 | 348 | 11 | 6.7 | **1.65** | 84 | 86.9 |
| NCAAB | 139 | 0 | 2.2 | 0 | 34 | 31.9 |

- Misses cluster: the same game script beats both legs, about 1.65 times as often as independence predicts. CLA-451 measured 2.2 times on boosters [R].
- **The chance that a pair costs the ticket (any miss) is at its independent expectation.** So V5 does not raise a single ticket's hit rate. It cuts **wave** variance (all tickets die together) and avoids paying the same-game RFQ haircut twice. Keep V5 for those reasons, and label it that way.

### 4.3 K5: per-game cap of 6, with class control (core 5, Dec 3–25, placements)

| Legs from that game on the ticket | Clean classes: n / gap (pp) / z | Sub-96¢ `*PROT` + unprotected YES: n / gap / z |
|---|---|---|
| 1–3 | 1,002 / +1.2 / 0.52 | 303 / −8.5 / −1.99 |
| 4–6 | 1,366 / −0.9 / −0.71 | 817 / −5.6 / −2.66 |
| 7+ | 2,456 / +0.1 / 0.05 | 905 / −7.2 / −2.82 |

- No size gradient inside either class. The shortfall travels with the leg class, not the cell size.
- **Price-matched ticket control.** After the standing rules, K5 rescues 10 pre-Dec 26 tickets (88 tickets capped). Dropping the same number of lowest-ask legs from each ticket, ignoring game, also rescues 10. On Dec 26: 14 tickets capped, 0 rescued by either.
- **K5 has no hit-rate content beyond price.**

### 4.4 Wave share over 25%

At the **day** level, legs in a game holding over 25% of that day's unique core-5 legs did worse: clean classes 320 placements, −4.8 pp. But that is only **6 games**, so the clustered z of −2.75 is not reliable. **No Dec 26 game crossed 25% of the day's unique legs.** So CLA-459's 25% rule, written per day, would not have flagged MEM@LAC. MEM@LAC was 58 of the window's 124 unique legs (47%), so the share has to be taken **per wave** (the tickets of one placement burst). The v2 gate computes it per wave (`wave_flags`) and only flags.

## 5. K3: in-game legs, out of window [M]

Core 5, `horizon465` (placements with an ask):

| State at placement | Period | Placements | Games | Hit % | Ask | Gap (pp) | z |
|---|---|---|---|---|---|---|---|
| in-game | Dec 3–25 | 198 | 17 | **84.3** | 91.0 | **−6.7** | **−2.54** |
| 0–1 h pre | Dec 3–25 | 1,030 | 68 | 86.4 | 87.6 | −1.2 | −0.50 |
| 1–6 h pre | Dec 3–25 | 1,793 | 97 | 84.7 | 86.2 | −1.5 | −0.85 |
| 6 h+ pre | Dec 3–25 | 192 | 18 | 89.1 | 84.5 | +4.6 | 1.45 |
| in-game, player NO ceilings | Dec 3–25 | 149 | — | 85.2 | 91.3 | −6.0 | −2.18 |
| in-game, unprotected YES props | Dec 3–25 | 49 | — | 81.6 | 90.3 | −8.7 | −1.59 |

- Before Dec 26, in-game legs missed **31 times against 17.8 expected**. On Dec 26 CLA-459 measured 30 against 19.2 [R]. CLA-459 read "pregame also missed" as evidence that in-game was not the cause. Out of window, pregame legs were near their ask while in-game legs were not.
- **Interpretation.** The in-game ask on a near-certain leg (91¢ average) lags the game state. That fits CLA-114's finding that Kalshi lags ESPN injury news by 10–20 minutes [R].
- **Ticket level.** Dropping in-game legs after the standing rules rescues 1 ticket against 0.74 by random drop. Most in-game legs sat on tickets that also carried other misses.
- **Verdict.** K3 stays a status rule (no live-cushion verdict exists), now with a measured leg-level reason. Ticket-level evidence is nil.

## 6. Two-sided ticket counterfactuals [M]

`stand` drops `*PROT` YES under 96¢ or unpriced, unprotected YES props and NCAAB legs. The rules after it are applied to the legs it kept, so their rescues are incremental. "Rescued" means the ticket had at least one miss, every miss was dropped, and at least one leg remains. The random-drop null for a ticket with n legs, m misses and k dropped legs is `Π_{i<m} (k−i)/(n−i)`.

### 6.1 Dec 3–25: 239 tickets, 235 with a miss, 4 clean (3 at ≥10x)

| Rule | Rescued | Random-drop null | Ratio | Legs dropped | Misses removed | Hits removed | Emptied | Clean after | Clean ≥10x |
|---|---|---|---|---|---|---|---|---|---|
| K1 only (96¢ `*PROT`) | 16 | 6.94 | 2.3 | 1,509 | 278 | 1,231 | 4 | 20 | 6 |
| **stand** | **25** | 15.66 | 1.6 | 3,851 | 711 | 3,140 | 19 | **29** | **7** |
| stand + K2 as written | 9 | 8.41 | 1.07 | 752 | 146 | 606 | 17 | 34 | 7 |
| stand + K2b | 9 | 7.14 | 1.26 | 657 | 144 | 513 | 17 | 34 | 7 |
| stand + K3 | 1 | 0.74 | 1.35 | 203 | 31 | 172 | 0 | 30 | 7 |
| stand + K5 | 10 | 3.69 (price-matched: **10**) | 1.0 vs price | 1,037 | 141 | 896 | 0 | 39 | 4 |
| stand + K2 + K3 + K5 | 40 total | 25.39 | 1.58 | 5,582 | 994 | 4,588 | 36 | 44 | **3** |
| stand + K2b + K3 + K5 | 40 total | 24.11 | 1.66 | 5,530 | 992 | 4,538 | 36 | 44 | **3** |

Multiples of rescued tickets under the K2 variants are 1.0–3.0x. Under K5 they are 1.6–11x.

### 6.2 Dec 26: 38 tickets, all with a miss

| Rule | Rescued | Null | Rescued multiples | Clean ≥10x |
|---|---|---|---|---|
| K1 only | 11 | 1.00 | 1.3–4.9x | 0 |
| stand | 12 | 1.17 | 1.3–7.1x | 0 |
| stand + K2 as written | 6 | 2.58 | 1.0–1.8x | 0 |
| stand + K2b | 6 | 2.13 | 1.0–2.4x | 0 |
| stand + K3 | 0 | 0 (no horizon data) | — | 0 |
| stand + K5 | 0 | 0 | — | 0 |
| everything | 15 | 2.97–3.29 | 1.0–… | 0 |

### 6.3 Dollars (gross at the ask product; an upper bound)

| Period | Staked | Real payout | Clean under `stand` | Clean under everything |
|---|---|---|---|---|
| Dec 3–25 | $457.49 | $302.74 | **$589.06** | $297.96 |
| Dec 26 | $203.65 | $0.00 | $157.33 | $149.71 |

Each counterfactual assumes the same stake on the shortened ticket. Fills on short Kalshi parlays run well under the ask product: CLA-470 measured $0.41 per $1 of mid-fair value [R]. The comparison between columns is what counts. **Before Dec 26, CLA-459's extra rules cost half the standing-rule payout**, because they shorten tickets that would already have won (clean ≥10x tickets fall from 7 to 3).

### 6.4 Rung capacity (K6) [M]

| Dec 26 rung tickets | Reach rung × haircut after `stand` | Reach the bare rung | Median remaining multiple |
|---|---|---|---|
| 26 (15X 1, 17X 1, 50X 2, 99X 1, 100X 6, 250X 4, 500X 6, 1000X 5) | **0** | **0** | 14.8x |

No ticket before Dec 26 carries an `NNNX` rung tag, so this check is Dec 26 only. K6 holds on all 26, not just CLA-459's 9: under the rules on record, the Dec 26 pool could not fund any requested rung. The correct output for each was **SKIP_AND_REPORT**, and the $203.65 would have stayed unspent.

## 7. Verdicts on CLA-459's rules

| Rule | CLA-459 status | Out-of-window evidence (this report) | New status |
|---|---|---|---|
| **K1** 96¢ `*PROT` | On record; enforce | 16 vs 6.9 rescued before Dec 26; 11 vs 1.0 on Dec 26 | **Unchanged: enforce** (already on record) |
| **K2** booster band | Shadow | Total YES floor 90–99¢ −5.1 pp (core 5), −13.0 (NBA); the 90¢ floor cuts NBA tail NO 85–90¢ (+7.6 pp) | **Replace with K2b.** Total YES floors, spread NO/YES and ML → shadow log only |
| **K2b** tail-total NO 85–99¢, ≤5¢ wide, 1 per game | (new) | Dec 16–26: 59/61, z 3.33 at the ask, 2.20 at the mid; ticket rescue 9 vs 7.1 | **Shadow lead.** Needs t ≥ 3.0 at the mid on a clean forward run |
| **K3** pregame only | Enforce as a status rule | In-game −6.7 pp, z −2.54 (17 games); ticket rescue 1 vs 0.74 | **Unchanged: status rule**, now with a measured reason |
| **K4** status binding | Spec; Blaine's call | Not testable from ledgers (rule timelines exist only for Dec 26) | Unchanged |
| **K5** cap of 6 per game | Shadow | No within-class gradient; rescues equal a price-matched drop | **Demote to exposure flag E1.** Never a veto |
| K5 wave share 25% | Shadow | Day-level version would not have flagged MEM@LAC; 6-game lead | **Exposure flag E2, per wave** |
| **K6** rung capacity | On record; enforce | 0 of 26 Dec 26 rung tickets reachable | **Unchanged: enforce** |
| **V4** no game-line leg in a player game | Veto in prototype | +2.1 / +1.6 pp; the opposite of the premise | **Drop** |
| **V5** one game-line leg per game | Veto | Miss clustering 1.65x, any-miss at expectation | **Keep, labelled as wave variance and price** |

**Multiple-testing ledger.** 14 looks are in `CLA-490_scripts/multiple_testing_ledger.jsonl`. No threshold was chosen in this report: every one was fixed by CLA-459, CLA-452/482 or CLA-365 before these runs. K2b's 85¢ floor was set with Dec 16–26 in view (CLA-452), so the first clean forward test is the first slates scored by the shadow gate after the hold lifts. The Dec 27+ holdout stays untouched.

## 8. Prototype: status gate v2 (shadow only)

File: `CLA-490_scripts/cla490_status_gate_v2.py`. Unexecuted; run `--selftest` where Python is allowed. It replaces CLA-459's gate.

### 8.1 Defects found in CLA-459's `cla459_status_window_gate.py` (desk check)

| ID | Defect | Effect | v2 fix |
|---|---|---|---|
| D1 | `gl_tail_*` merges spreads and totals, so 90–99¢ spread NO and spread YES pass, despite the spec saying "spread NO stays shadow" | Spread legs placed as boosters | Separate `gl_spread_*` / `gl_total_*`; only `gl_total_no` can be allowed |
| D2 | The total-YES floor is admitted in-band | Admits the class that fails out of window (§3.1) | `gl_total_yes` → shadow (S2) |
| D3 | `BOOSTER_MIN_ASK = 0.90` | Cuts NBA tail NO 85–90¢ winners | 0.85 for tail NO |
| D4 | V4 vetoes game-line legs in player games | Contradicted (§4.1) | Removed |
| D5 | V5 ranks **all** game-line legs, including out-of-band ones. A 99.5¢ leg ranks first and is blocked by V2, so the in-band leg ranks second and is blocked by V5 | Every game-line leg in that game blocked | Rank only band-eligible tail NO legs |
| D6 | No width check, though K2's text says ≤ 5¢ | Wide quotes pass | `width_c ≤ 5` required |
| D7 | `p_leg = min(ask, mid)` with no empty-book guard | Low mids on empty books (CLA-470 trap) | Mid only when bid ≥ 30¢, else the ask |
| D8 | Posted multiple from the `p_leg` (mid) product, while the CLA-365 haircuts are ratios on the posted (ask) multiple | Overstates capacity slightly | Posted = 1/Π ask; p_leg product reported separately |
| D9 | Unknown `start_utc` → `in_game = False` (fail-open) | Unknown starts treated as pregame | `V6_start_unknown_fail_closed` |
| D10 | `kept` includes **shadow** legs in the posted multiple | Contradicts K4: an untested-rule leg "goes to shadow, not to the ticket" | Only `allow` legs count |
| D11 | No NCAAB or core-6 check | Live exclusion not enforced | `V0_ncaab_live_excluded`, `V0_out_of_scope_sport` |
| D12 | `*PROT` NO legs are classed `prop_no` without saying so | Correct block, unclear reason | Explicit `prot_no` class, blocked as a NO ceiling |
| D13 | No per-game or wave exposure output | K5 not implemented | E1 (per ticket game > 6 legs) and E2 (`wave_flags`, share > 25%), flags only |
| D14 | `datetime.fromisoformat` fails on a trailing `Z` before Python 3.11 | Crash on ISO-Z start times | `.replace("Z", "+00:00")` |

### 8.2 Exact feature definitions (v2)

- `cls`:
  - `prot_yes` / `prot_no` if the series is protected.
  - Else `gl_spread_{side}` if the series contains `SPREAD` or `WINMARGIN`.
  - Else `gl_total_{side}` if it contains `TOTAL` (game or team total).
  - Else `gl_ml_{side}` if it ends in `GAME`.
  - Else `prop_no` / `std_yes`.
- `width_c = round((ask − bid) × 100)`. `p_leg` = (ask + bid)/2 if bid ≥ 0.30, else the ask.
- `tail_no_eligible`: `cls == gl_total_no` and `0.85 ≤ ask ≤ 0.99` and `width_c ≤ 5`.
- `gl_rank`: rank by ask, descending, among `tail_no_eligible` legs of the same game on the ticket (ties broken by ticker).
- `in_game`: `placed_at ≥ start`. A null start is a block (fail closed).
- `game_leg_count`: legs from that game on the ticket. `wave_game_share`: share of the wave's unique (ticker, side) legs.
- `rule_status_at_placement`: the rule's verdict status if `verdict_t ≤ placed_at`, else `untested`.

### 8.3 Gate

- **Block (V):**
  - V0: out of scope, NCAAB, unprotected YES, or player NO ceiling.
  - V1: `*PROT` YES under 96¢ or unpriced.
  - V2: total NO outside 85–99¢, wider than 5¢, or unpriced.
  - V5: second eligible tail NO in the game.
  - V6: in-game or unknown start.
- **Shadow (S):**
  - S1: the governing rule is untested or rejected at placement.
  - S2: any game-line class other than total NO.
- **Exposure flags (E, never block):**
  - E1: game leg count > 6.
  - E2: wave game share > 25%.
- **Ticket.** Posted = 1/Π ask over `allow` legs. `PLACEABLE` only if posted ≥ rung × {1.40, 1.45, 1.61, 1.53} for {100, 250, 500, 1000}. Otherwise `SKIP_AND_REPORT`. Never relax a veto to fill a rung.

```
for ticket in wave:
    rank tail-NO-eligible legs per game by ask
    for leg in ticket: cls, flags = classify(leg), V/S/E flags; gate = block|shadow|allow
    allowed = [l for l in ticket if l.gate == allow]
    posted = 1 / prod(l.ask for l in allowed)
    decision = PLACEABLE if posted >= rung * HAIRCUT[rung] else SKIP_AND_REPORT
wave_flags(wave) -> E2 per game
write leg rows + ticket rows to shadow; place nothing
```

### 8.4 Shadow schema

- `cla490.status_gate.leg.v2`: `ticker, side, game, sport, cls, ask, bid, width_c, p_leg, rule_id, rule_status_at_placement, in_game, start_known, gl_rank, game_leg_count, flags[], gate`.
- `cla490.status_gate.ticket.v2`: `placed_at, rung, n_in, n_allow, n_shadow, n_block, posted_mult_allow_ask, posted_needed, p_clean_allow, exp_misses_allow, max_game_legs, decision, never_relax_vetoes_to_fill`.
- Wave row: `{game: {share, E2_wave_game_share_over_25pct}}`.
- After settlement, the grader appends `y` per leg, plus `n_missed_allow`, `n_missed_block`, `n_hit_block`, `n_missed_shadow` per ticket. It then scores the **two-sided** ledger (misses avoided against winners removed), with the random-drop and price-matched nulls of §6.

## 9. Promotion criteria

Nothing here changes a live ticket, a Dabble slip or live code until Blaine has seen it and said yes.

1. **K2b (tail-total NO 85–99¢) as a booster.** It needs all of the following:
   - At least 10 slates scored by the v2 shadow gate after the hold lifts, with at least 60 unique allowed legs from at least 30 games.
   - Hit − **mid** ≥ +3 pp with game-clustered **t ≥ 3.0**.
   - Brier no worse than the ask on the same legs.
   - In a two-sided ticket replay of each slate's real requests, adding the K2b leg must not lower the count of clean tickets at the requested rung.
   - Every variant goes in the ledger. Dec 27+ results are opened only through that forward run.
2. **E1/E2 exposure flags** stay flags. A cap is proposed only if flagged legs show a within-class shortfall at t ≥ 3.0 **and** beat a price-matched drop at ticket level.
3. **K3 and K4** are process rules for Blaine to accept or reject directly. §5 gives K3 a measured reason (−6.7 pp in-game before Dec 26); it is not an edge claim.
4. **K1 and K6** are already on record.

## 10. Limitations

- **Placement-level clustering.** Cell-size and V4 tables count placements, so a leg reused across tickets counts more than once. The z clusters by game, which absorbs most of this, but counts overstate independent evidence.
- **Unique-leg asks.** Unique-leg tables use the first placement's ask. For a leg first placed outside the band, P2 and P3 can differ by one leg (89 against 90 in K2b).
- **In-game coverage.** The horizon data has no Dec 26 in-game rows, and pre-Dec 26 in-game legs come from 17 games.
- **Payouts.** Dollar counterfactuals use the ask product and the same stake. Real short-ticket fills are lower (CLA-470), and the hold means no counterfactual ticket could have been placed anyway.
- **Rung tags.** Rung capacity is Dec 26 only, because earlier tickets carry no rung tag.
- **Dabble.** The graded Dabble data has no game-line legs, so the booster rules cannot be checked on 16-leg slips. CLA-393 and CLA-466 still govern Dabble [R]: rank by probability, mid ≥ 0.965 hits about 95%, 16 legs exactly, and on NHL slates wait for the 2:30 PM goalie report.

## 11. Files

`research/claude_architect/reports/CLA-490_scripts/`:
- `README.md`: every program (P0–P10) and its traps.
- `tcf490.jsonl`: per-ticket counterfactual blocks for 277 tickets.
- `multiple_testing_ledger.jsonl`: 14 looks.
- `cla490_status_gate_v2.py`: unexecuted shadow gate with a self-test covering D1–D14.
