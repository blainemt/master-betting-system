# CLA-455 — Failure-mode and post-mortem review: marginal effect of adding one leg (best quote)

Claude Architect, Worker 5. Written 2026-12-27, 10:41–11:05 PM PT. Research only: no bets, no RFQs, no production edits, no database opened, no daemons touched. No result for any game on or after 2026-12-27 was opened; the Dec 27 holdout stays sealed.

Personas: **Devon** built the counterfactuals, **Maya** red-teamed each one (her objections are marked *Maya:* inline), and **Sora**'s note is in section 11.

---

## 0. Bottom line

1. **Our tickets die from the added legs, not from price.** Across 417 priced and graded tickets (Sep 23 – Dec 26), 9 won. The product of the asks implied 16.9. In December the gap is significant even after clustering by slate: 2 wins against 7.26 ask-implied over Dec 1–25 (slate-clustered z −2.53; 1 of 17 slates came in above expectation). The quote side of an added leg costs little: GB-145 credited independent tight add-on legs at 99.4–99.9% of their 1/ask. The survival side is where the tickets broke.
2. **Every December near-miss was caused by a leg that a current rule already blocks.** Over Dec 1–26, 20 tickets missed by exactly one leg. In all 20, that leg is now vetoed: 11 YES player props under 96c (`*PROT` or standard), 6 player NO ceilings, 2 NCAAB and 1 under 80c. In Sep–Nov, 13 of 20 were. The fix is enforcement: a hard BLOCK at the moment a leg is added, plus a pre-bet audit that blocks rather than warns. No new model is needed.
3. **Only two of the vetoes are justified by hit rate. The other two are justified by the standing orders.** On unique December legs, YES props under 96c hit 84.8% against an 88.4% ask (n 1,125, −3.6 pp) and NCAAB hit 86.4% against 89.4% (n 484, −3.0 pp). Player NO ceilings were calibrated (90.2% against 89.6%, n 2,133), and so were legs under 80c (69.6% against 70.6%). NO ceilings kill tickets through volume (45% of placed legs), not through bad pricing.
4. **The ask product is honest for about 10 compliant legs, then it breaks.** Taking each ticket's legs in descending-ask order, December survival ran at 1.03–1.13× the ask product for 1–10 compliant legs, 0.93× at 11–20 and 0.38× at 21–40. Concentration in one game is the visible mechanism. On prefixes of 11+ legs, those where one game held more than half the legs survived at 0.58× the ask product in December and 0.13× in Sep–Nov. One leg per game stays calibrated in both eras (0.99 Sep–Nov, 1.03 December, 1.41 on Dec 26).
5. **The conflict Blaine needs to see:** a ticket that stays calibrated (at most about 10 compliant legs, at most one or two per game) posts about 2–3x. The 50x–1,000x rungs need 35–65 legs at 90c, which is exactly where realized survival falls to 0.4–0.6× of the ask product. The high rungs are not mispriced by Kalshi. Our long builds are worse than their asks say, so they cost about half their stated survival.
6. **Nothing is promoted.** Proposed shadow gates: G-A (compliance hard block at add time), G-B (game concentration), G-C (length label with survival haircut). All are specified in section 9 with a schema and promotion criteria. The best forward evidence, Dec 26, is one correlated slate. No statistic here reaches the forward t ≥ 3.0 bar.

---

## 1. Scope, data, method

**Topic.** GB-145 (`research/discovery/all_sport_booster_universe.md` §3) measured what one added leg does to the best RFQ quote. This review asks the post-mortem version: on tickets that were actually placed and graded, what did each added leg do to the chance of the ticket paying, and which rule would have raised ticket hit rates? It counts both sides: misses avoided and winners given up.

**Sports.** Core six only. Priced tickets contain NBA, NHL, NFL, NCAAF, NCAAB and (in September–October) MLB legs. No soccer, tennis or UFC leg appears in any input.

**Inputs** (all existing jq-readable extracts; no new pull from any live source):

| Source | Rows | Window | Used for |
|---|---|---|---|
| `CLA-176_scripts/tl.jsonl` | 16,465 ticket-legs / 527 tickets; 383 tickets fully priced and graded (13,076 legs) | Sep 23 – Dec 25 | Every ticket counterfactual |
| `CLA-266_scripts/stage_c_loo_2026-12-26.jsonl` | 1,449 ticket-legs / 34 tickets | Dec 26 | Forward check (hit counts only; no stake field) |
| `CLA-182_scripts/panel.jsonl` | 31,103 tracker-universe legs with mid | Dec 3 – 25 | Placed against passed legs |
| GB-145 golden values via `CLA-266_scripts/README.md` | 34 RFQ variants | Dec 26 | Quote-side cost of an added leg |

**Walk-forward.** Sep 23 – Nov 30 is the training era and Dec 1–25 the test era. Dec 26 is a one-slate forward check, outside both. Every threshold used was either fixed by an earlier brief (80c floor, 96c YES-prop floor, credit 0.60, $0.0016 floor) or chosen on Sep–Nov only (the greedy-grid arm). Nothing is fitted on December.

**Unit of evidence.** Ticket outcomes are correlated: legs are reused across tickets and slates share games. Leg hit rates are reported on unique `(date, leg)` pairs. Ticket comparisons use realized wins against the ask-implied expected wins (Σ product of asks), with a slate-clustered z (`Σ r_d / sqrt(Σ r_d²)`, where `r_d` is wins minus expected on slate d) where it matters.

**Price model for dollars.** For the price paid per contract, `P = stake / contracts`, `A` is the product of the ticket's asks and `A_k` the product over the legs kept. The counterfactual price is `P' = A_k + (P − A)` when `P ≥ A` (the ticket's own dollar floor, CLA-266), and `A_k · P/A` otherwise. Every dollar figure is also shown at the fair price `A_k` and at a 7% markup. *Maya:* dollars on rebuilt tickets assume the small rebuilt ticket would have filled near its asks. CLA-311 found that small tickets get worse RFQ prices, so the dollar columns are upper bounds. Read the hit counts first.

**Tooling.** `python3` needs approval in this runner, so every number comes from inline `jq`. Programs and golden values are in `CLA-455_scripts/README.md`.

---

## 2. Ticket-level calibration: the failure in one table

Realized wins against ask-implied wins, by posted multiple (priced tickets):

| Era | Posted | Tickets | Wins | Ask-implied | One-miss tickets | Staked | Returned |
|---|---|---|---|---|---|---|---|
| Sep–Nov | < 5x | 14 | 5 | 4.60 | 6 | $29 | $51 |
| Sep–Nov | 5–20x | 13 | 0 | 1.29 | 4 | $25 | $0 |
| Sep–Nov | 20–100x | 30 | 0 | 0.67 | 3 | $45 | $0 |
| Sep–Nov | 100–1,000x | 58 | 0 | 0.24 | 6 | $110 | $0 |
| Sep–Nov | 1,000x+ | 47 | 0 | 0.02 | 1 | $69 | $0 |
| Dec 1–25 | < 5x | 10 | 2 | 4.56 | 6 | $13 | $9 |
| Dec 1–25 | 5–20x | 14 | 0 | 1.39 | 6 | $26 | $0 |
| Dec 1–25 | 20–100x | 45 | 0 | 0.85 | 1 | $55 | $0 |
| Dec 1–25 | 100–1,000x | 98 | 0 | 0.42 | 1 | $140 | $0 |
| Dec 1–25 | 1,000x+ | 54 | 0 | 0.03 | 1 | $67 | $0 |
| Dec 26 | all | 34 | 2 | 2.80 | 5 | n/a | n/a |

- Totals Sep 23 – Dec 25: 383 tickets, 7 wins against 14.08, $578.80 staked, $59.06 returned. December alone: $300.34 staked, $8.55 returned.
- The December shortfall is in the small tickets. Those under 20x posted had 12 one-miss tickets out of 24, and 2 wins against 5.95 expected. Large tickets carry too little expected survival for their individual zeros to say much (0.45 expected wins over 152 tickets of 100x+). Section 6 shows that the leg-by-leg survival curve says the same thing for them.

---

## 3. Missed legs: anatomy of the one-miss tickets

40 tickets (35 to Dec 25, 5 on Dec 26) missed by exactly one leg. Thirty-three distinct legs account for them, because one leg can sink several tickets:

| Leg (date) | Ask | Class | Tickets sunk |
|---|---|---|---|
| `KXNBAREBPROT-26DEC25MIABOS-…ANTETOKOUNMPO7-8:yes` (Dec 25) | 0.90 | `*PROT` YES under 96c | 4 |
| `KXNBA3PTPROT-26DEC26MEMLAC-MEMCCOWARD23-3:yes` (Dec 26) | 0.84 | `*PROT` YES under 96c | 2 |
| `KXNBAPTS-26DEC26CHAATL-CHANREID0-25:no` (Dec 26) | 0.80 | player NO ceiling | 2 |
| `KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4:yes` (Dec 26) | 0.93 | standard YES prop (not `*PROT`) | 1 |
| `KXNBAPTS-26OCT31SACMEM-…PACHIUWA9-10:yes` (Oct 31) | 0.70 | standard YES, under 80c | 2 |
| `KXNBAREB-26NOV02DETCHA-CHABMILLER24-2:yes` (Nov 2) | 0.97 | standard YES | 2 |

**Which veto would have removed the sole miss** (first match wins: V1 under 80c, V2 NCAAB, V3 player NO, V4 YES player prop under 96c):

| Era | V1 < 80c | V2 NCAAB | V3 player NO | V4 YES prop < 96c | None | Total |
|---|---|---|---|---|---|---|
| Sep–Nov | 7 | 1 | 2 | 3 | 7 | 20 |
| Dec 1–25 | 1 | 2 | 4 | 8 | 0 | 15 |
| Dec 26 | 0 | 0 | 2 | 3 | 0 | 5 |

**The weakest leg is usually not the one that missed.** Of the 35 one-miss tickets to Dec 25, the lowest-ask leg was the miss on only 6 (rank 2 on 5 more). Misses came from anywhere in the price order, including a 0.99 leg on a 42-leg ticket (Oct 28) and 0.97 legs on 37–38-leg tickets (Nov 2). "Drop the weakest leg" is therefore a poor fix (section 4, R1), consistent with CLA-123.

*Maya:* five of the twenty December sole misses came from two legs reused across tickets. The count of independent failures is 14 legs, not 20 tickets.

---

## 4. Two-sided single-rule counterfactuals (drop legs from the placed set)

Applied to all 383 priced tickets (Sep 23 – Dec 25). "Dropped legs hit" counts the passed winners each rule gives up, against the sum of their asks.

| Rule | Tickets kept | Wins | Ask-implied | Median posted | Legs dropped | Dropped legs hit / Σask | Staked | Returned |
|---|---|---|---|---|---|---|---|---|
| R0 actual | 383 | 7 | 14.08 | 226x | 0 | — | $578.80 | $59.06 |
| R1 drop the lowest-ask leg | 383 | 11 | 17.77 | 146x | 383 | 270 / 278.7 | $578.80 | $53.29 |
| R2 drop every leg under 90c | 282 | 115 | 120.95 | 3x | 7,812 | 6,279 / 6,334.9 | $405.15 | $262.93 |
| R3 credit trim (drop the lowest leg while its credit `A₋ᵢ/(A₋ᵢ+0.0016)` < 0.60) | 383 | 9 | 14.27 | 226x | 794 | 611 / 624.7 | $578.80 | $904.47 |
| R4 drop every 98c+ leg | 383 | 8 | 14.13 | 219x | 189 | 185 / 186.0 | $578.80 | $173.86 |
| R5 R2 then R3 | 282 | 115 | 120.95 | 3x | 7,870 | 6,329 / 6,387.6 | $405.15 | $262.93 |

Reading:

- **R1** rescues 4 tickets but returns less money: the tickets it rescues are cheap and every winner loses multiple. The dropped legs ran 2.3 pp under their asks, which is not a selection signal (n 383).
- **R2** turns the book into 3x tickets that are calibrated (115 against 120.95, ratio 0.95). It removes price information only; the dropped sub-90c legs hit within 0.7 pp of their asks.
- **R3** looks large in dollars, but $846 of its $904 comes from two legacy tickets (Nov 29, 2,461x posted; Dec 2, 1,334x). In both, the trim removed the sole miss, a 0.61 or 0.58 leg. Legs under 62c are no longer placed. *Maya:* two lottery outcomes; keep it as a label (CLA-266 `ADD_INEFFICIENT`), not a gate.
- **R4** rescues one ticket (the Oct 28 0.99 miss). The 98c+ legs hit 97.9% against 98.4% (n 189), so they are fair. Their cost is a fifth of a point of survival each for about 1.5% of multiple (CLA-176 `kappa_mid`).

None of these rules uses class information, and none raises the hit rate beyond what is already in the price. Section 5 adds class.

---

## 5. Compliance vetoes, two-sided

### 5.1 Leg-level ledger (unique `(date, leg)`; Brier against the ask)

| Era | Veto class | Unique legs | Passed winners if vetoed | Misses removed | Hit | Ask | Hit − ask | Brier (ask) | Brier (base rate) |
|---|---|---|---|---|---|---|---|---|---|
| Dec 1–25 | KEEP | 391 | 347 | 44 | 88.7 | 88.0 | +0.7 | 0.0956 | 0.0999 |
| Dec 1–25 | V1 < 80c | 644 | 448 | 196 | 69.6 | 70.6 | −1.0 | 0.2088 | 0.2117 |
| Dec 1–25 | V2 NCAAB | 484 | 418 | 66 | 86.4 | 89.4 | **−3.0** | 0.1152 | 0.1178 |
| Dec 1–25 | V3 player NO | 2,133 | 1,924 | 209 | 90.2 | 89.6 | +0.6 | 0.0868 | 0.0884 |
| Dec 1–25 | V4 YES prop < 96c | 1,125 | 954 | 171 | 84.8 | 88.4 | **−3.6** | 0.1283 | 0.1289 |
| Sep–Nov | KEEP | 434 | 381 | 53 | 87.8 | 88.7 | −0.9 | 0.1046 | 0.1072 |
| Sep–Nov | V1 < 80c | 821 | 574 | 247 | 69.9 | 68.8 | +1.1 | 0.2034 | 0.2103 |
| Sep–Nov | V2 NCAAB | 40 | 38 | 2 | 95.0 | 90.1 | +4.9 | 0.0492 | 0.0475 |
| Sep–Nov | V3 player NO | 1,011 | 902 | 109 | 89.2 | 89.2 | 0.0 | 0.0930 | 0.0962 |
| Sep–Nov | V4 YES prop < 96c | 667 | 600 | 67 | 90.0 | 88.2 | +1.8 | 0.0872 | 0.0904 |
| Dec 26 | V4 | 187 | — | — | 82.4 | 88.5 | **−6.1** | — | — |
| Dec 26 | V3 | 85 | — | — | 89.4 | 88.2 | +1.2 | — | — |
| Dec 26 | KEEP (`*PROT` 96c+, tails, ML) | 88 | — | — | 95.5 | 93.6 | +1.9 | — | — |

- V4 is the one hit-rate veto that holds out of sample: −3.6 pp in December (SE 1.0, z −3.8 before clustering) and −6.1 pp on Dec 26 (SE 2.3). It runs the other way in Sep–Nov (+1.8), which is the regime break CLA-394 found ("96c cliff fails in Nov"; its G1 gate is ON from Dec 28). A Sep–Nov train would not have found it. December found it, and Dec 26 confirmed it.
- V2 NCAAB is already retired from live tickets.
- V3 and V1 are fairly priced in both eras. Vetoing them gives up winners in proportion to their asks. They remain vetoed because the standing orders say so ("no player NO ceiling traps"; placer floor 0.80), not because of hit rate.
- In every class, the ask itself has almost no skill beyond the base rate (Brier gaps of 0.0006–0.007). Ranking legs by ask does not separate winners from losers within a class. This is why section 4's ask-only rules move the price, not the hit rate.

### 5.2 Ticket-level arms against ask-matched controls

Each veto arm keeps the compliant legs of each ticket. Its control keeps the same number of legs per ticket, taken as the highest asks regardless of class, so the control has the same length and better prices and differs only in class information.

| Era | Arm | Tickets | Legs | Wins | Ask-implied | Ratio | Staked | Returned (own floor) | Fair | 7% markup |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 1–25 | actual | 221 | 8,382 | 2 | 7.26 | 0.28 | $300.34 | $8.55 | $9.24 | $8.60 |
| Dec 1–25 | veto V1–V4 | 92 | 668 | 53 | 48.41 | 1.09 | $124.74 | $126.92 | $128.95 | $119.92 |
| Dec 1–25 | control (same length) | 92 | 668 | 56 | 60.80 | 0.92 | $124.74 | $112.88 | $114.04 | $106.06 |
| Dec 1–25 | veto V2+V4 only | 200 | 4,973 | 24 | 18.53 | **1.30** | $277.64 | $227.06 | $238.88 | $222.16 |
| Dec 1–25 | control (same length) | 200 | 4,973 | 21 | 31.37 | 0.67 | $277.64 | $132.74 | $147.36 | $137.04 |
| Sep–Nov | actual | 162 | 4,694 | 5 | 6.82 | 0.73 | $278.47 | $50.51 | $61.35 | $57.06 |
| Sep–Nov | veto V1–V4 | 72 | 655 | 37 | 34.13 | 1.08 | $98.61 | $145.97 | $142.49 | $132.52 |
| Sep–Nov | control | 72 | 655 | 42 | 43.10 | 0.97 | $98.61 | $109.81 | $105.34 | $97.96 |
| Sep–Nov | veto V2+V4 only | 126 | 2,881 | 16 | 20.95 | 0.76 | $203.62 | $85.88 | $81.03 | $75.36 |
| Sep–Nov | control | 126 | 2,881 | 22 | 25.29 | 0.87 | $203.62 | $150.85 | $147.81 | $137.46 |
| Dec 26 | actual | 34 | 1,449 | 2 | 2.80 | 0.71 | | | | |
| Dec 26 | veto V1, V3, V4 | 15 | 285 | 12 | 7.56 | 1.59 | | | | |

Reading:

- In December, class information beats price information at equal length. V2+V4 won 24 against 18.5 expected, while the price-only control won 21 against 31.4. The control's 4,973 legs carried more nominal survival and delivered less.
- In Sep–Nov the V2+V4 arm loses to its control, as section 5.1 predicts. The V4 veto is regime-dependent, so it must run behind the CLA-394 G1 regime gate, not as a fixed rule.
- The full V1–V4 veto is about calibrated in both eras (1.08–1.09) but leaves only 92 and 72 tickets, almost all under 5x.
- *Maya:* the dollar columns favour every trimmed arm, because the actual book paid $8.55 on $300.34 in December. A trimmed book wins more simply by being shorter. The defensible claim is the calibration ratio, not the dollars.

---

## 6. The add-one-leg survival curve

For every priced ticket, sort its legs by descending ask (the "best quote first" build order) and take prefixes of length k. `surv` is the share of prefixes where every leg hit; `exp` is the mean product of asks.

| Era | Leg set | k | Prefix rows | Survival | Ask-implied | Ratio | Ask of the k-th leg |
|---|---|---|---|---|---|---|---|
| Dec 1–25 | all | 1 | 221 | 95.0 | 91.3 | 1.04 | 91.3 |
| Dec 1–25 | all | 2 | 221 | 87.3 | 82.8 | 1.06 | 90.1 |
| Dec 1–25 | all | 3 | 220 | 78.6 | 75.1 | 1.05 | 89.6 |
| Dec 1–25 | all | 4 | 220 | 71.8 | 68.0 | 1.06 | 89.1 |
| Dec 1–25 | all | 5 | 220 | 62.3 | 61.6 | 1.01 | 88.4 |
| Dec 1–25 | all | 6–10 | 1,078 | 38.4 | 46.3 | **0.83** | 87.0 |
| Dec 1–25 | all | 11–20 | 1,946 | 15.7 | 25.0 | **0.63** | 86.0 |
| Dec 1–25 | all | 21–40 | 2,677 | 4.4 | 9.0 | **0.48** | 86.2 |
| Dec 1–25 | compliant (ex V2, V4) | 1–5 | 988 | — | — | 1.03–1.13 | 87.6–90.4 |
| Dec 1–25 | compliant | 6–10 | 900 | 48.2 | 44.1 | 1.09 | 86.4 |
| Dec 1–25 | compliant | 11–20 | 1,334 | 24.3 | 26.0 | 0.93 | 86.7 |
| Dec 1–25 | compliant | 21–40 | 1,168 | 4.5 | 11.9 | **0.38** | 87.9 |
| Sep–Nov | all | 1–4 | 641 | — | — | 1.00–1.06 | 85.3–88.9 |
| Sep–Nov | all | 6–10 | 750 | 36.4 | 42.3 | 0.86 | 83.2 |
| Sep–Nov | all | 11–20 | 1,224 | 18.3 | 22.8 | 0.80 | 83.1 |
| Sep–Nov | all | 21–40 | 1,355 | 5.4 | 8.7 | 0.62 | 83.5 |
| Sep–Nov | compliant | 4–5 | 222 | — | — | 0.86 | 86.2–86.6 |
| Sep–Nov | compliant | 21–40 | 755 | 3.3 | 9.0 | 0.37 | 84.4 |

(Prefix rows of one ticket overlap. Read the ratios, not row-level z.)

**What breaks it: concentration in one game.** Here is the same prefix panel for k ≥ 6, compliant legs, split by the share of the prefix that comes from its most-represented game:

| Era | k | Top-game share | Rows | Survival | Ask-implied | Ratio |
|---|---|---|---|---|---|---|
| Dec 1–25 | 6–10 | ≤ 25% | 164 | 36.6 | 33.5 | 1.09 |
| Dec 1–25 | 6–10 | 26–50% | 545 | 51.2 | 45.0 | 1.14 |
| Dec 1–25 | 6–10 | > 50% | 191 | 49.7 | 50.7 | 0.98 |
| Dec 1–25 | 11–40 | ≤ 25% | 1,072 | 15.2 | 17.8 | 0.85 |
| Dec 1–25 | 11–40 | 26–50% | 1,072 | 15.1 | 19.2 | 0.79 |
| Dec 1–25 | 11–40 | > 50% | 358 | 14.5 | 24.9 | **0.58** |
| Sep–Nov | 6–10 | ≤ 25% | 212 | 36.8 | 33.3 | 1.10 |
| Sep–Nov | 6–10 | > 50% | 36 | 19.4 | 63.8 | **0.30** |
| Sep–Nov | 11–40 | ≤ 25% | 929 | 11.6 | 11.4 | 1.02 |
| Sep–Nov | 11–40 | 26–50% | 478 | 9.0 | 26.1 | **0.35** |
| Sep–Nov | 11–40 | > 50% | 95 | 3.2 | 25.2 | **0.13** |

Deduplicated same-game blocks (each distinct set of legs from one game on one date counted once) are close to calibrated up to 10 legs: December ratios 0.97, 1.04, 0.95 and 0.94 for blocks of 1, 2, 3–5 and 6–10 legs. Blocks of 11+ legs from one game ran 0.638 (n 119, z −2.15). In Sep–Nov the 11+ blocks ran 1.29 (n 58), so the large-block result is December-only. The prefix result (share above 50%) is the one that holds in both eras.

**Interpretation for "adding one leg".** Up to about 10 compliant, spread-out legs, an added leg costs exactly its ask in survival, and GB-145 says it gains close to its full 1/ask in quote. That is a fair trade, so adding it neither helps nor hurts. Past that point, and especially when the added leg comes from a game that already dominates the ticket, each added leg costs more survival than its ask says. Whatever it adds to the multiple is then paid for twice.

---

## 7. Passed winners: the legs we did not add

On the tracker universe (Dec 3–25, unique legs, last pre-start quote, 80–99c), legs that were placed are compared with legs at the same price that were passed over. The tracker holds no `*PROT` quotes (CLA-266 trap), so this covers standard markets only.

| Ask band | Placed? | Legs | Hit | Ask | Mid | Brier (mid) |
|---|---|---|---|---|---|---|
| 80–90 | no | 8,374 | 83.6 | 84.8 | 83.5 | 0.1348 |
| 80–90 | yes | 1,194 | 85.8 | 85.8 | 85.0 | 0.1216 |
| 90–95 | no | 5,469 | 91.1 | 92.1 | 90.6 | 0.0801 |
| 90–95 | yes | 987 | 92.1 | 91.8 | 90.9 | 0.0732 |
| 95–99 | no | 4,179 | 94.2 | 96.6 | 94.3 | 0.0514 |
| 95–99 | yes | 82 | **89.0** | 95.8 | 94.2 | 0.0998 |

- The legs passed over are calibrated to the mid (the standing rule that the mid is the leg's probability holds again). The standard legs we placed at 80–95c did a little better than their mids (+0.8 to +1.2 pp). Selection among standard legs is not the failure.
- The exception is the 82 placed standard legs at 95–99c, which hit 89.0% against a 94.2% mid (SE 2.6, z −2.0). These are the high-ask standard legs, mostly YES props. Under today's standing order they must be `*PROT`, which brings them back under V4/V5.
- Passed-winner cost of the vetoes (section 5.1): in December, enforcing V4 gives up 954 unique winning legs to remove 171 misses. That is the right trade only because those legs hit 3.6 pp under their asks. Enforcing V3 gives up 1,924 winners to remove 209 misses at fair prices. It is a rule, not an edge.

---

## 8. Leg reuse across tickets

Unique-leg hit minus ask, 80c+, by the number of same-slate tickets carrying the leg:

| Era | Reuse | Unique legs | Hit | Ask | Gap (SE) | Share that are `*PROT` < 96c |
|---|---|---|---|---|---|---|
| Dec 1–25 | 1 | 2,663 | 88.6 | 89.0 | −0.4 (0.6) | 7% |
| Dec 1–25 | 2–3 | 1,074 | 87.3 | 88.9 | −1.5 (0.9) | 17% |
| Dec 1–25 | 4–8 | 384 | 87.5 | 90.0 | −2.5 (1.5) | 28% |
| Dec 1–25 | 9+ | 22 | 81.8 | 89.3 | −7.5 (6.5) | 18% |
| Sep–Nov | 1 / 2–3 / 4–8 | 1,299 / 706 / 151 | | | 0.0 / +1.1 / +2.3 | 0% |
| Dec 1–25, compliant only | 1 / 2–3 / 4+ | 1,608 / 696 / 229 | 90.4 / 89.7 / 88.2 | 89.4 / 89.2 / 89.8 | +1.0 / +0.5 / −1.6 (2.0) | — |

The reuse gradient is mostly the V4 legs: the builder reused its `*PROT` anchors under 96c most. Among compliant legs the gradient is within noise. A reuse cap is exposure control: one bad leg sank 4 tickets on Dec 25 and 2 on Dec 26. It is not a hit-rate fix. Keep the existing wave-overlap cap and do not add a reuse haircut.

---

## 9. Walk-forward greedy rebuild (train Sep–Nov, test December)

Each ticket's own legs are re-added in descending-ask order under a per-game cap (1, 2 or 3 legs), a length cap K (5, 10 or 15), and with or without the V2/V4 compliance veto: 18 arms in total, all recorded in the ledger. The arm is picked on the Sep–Nov ratio closest to 1.00 (cap1_K10 and cap1_K15 tie at 0.99; ties go to fewer legs) and then frozen.

| Arm | Sep–Nov wins / exp (ratio) | Dec 1–25 wins / exp (ratio) | Dec 26 wins / exp (ratio) |
|---|---|---|---|
| **cap1_K10_askonly (train pick)** | 67 / 67.5 (0.99) | 99 / 96.5 (1.03) | 29 / 20.57 (1.41) |
| cap1_K10_compliant | 53 / 56.3 (0.94) | 104 / 99.2 (1.05) | 24 / 20.48 (1.17) |
| cap2_K10_askonly | 50 / 55.8 (0.90) | 66 / 86.8 (**0.76**) | 21 / 18.47 (1.14) |
| cap3_K10_askonly | 44 / 52.5 (0.84) | 54 / 83.8 (**0.64**) | 22 / 19.01 (1.16) |
| cap2_K10_compliant | 40 / 50.1 (0.80) | 87 / 77.6 (1.12) | — |
| cap1_K5_askonly | 90 / 94.5 (0.95) | 138 / 136.7 (1.01) | — |
| cap3_K15_askonly | 29 / 36.0 (0.81) | 38 / 57.4 (0.66) | — |

Slate-clustered z in December: actual −2.53, cap1_K10_askonly +0.29, cap1_K10_compliant +0.69, cap2_K10_askonly −1.52. The median posted multiple of the cap-1 rebuild is 2.2x in December (2.6x in Sep–Nov), against 228x for the actual book.

Reading: one leg per game gives tickets whose survival matches the ask product in both eras and on Dec 26. Two or three legs per game with ask-only selection breaks in December. With the V2/V4 veto, two or three per game held in December but not in Sep–Nov. The defensible combination is **one or two legs per game with V4 behind its regime gate**, and it posts single-digit multiples.

---

## 10. Fixes, specified (all shadow; none promoted)

### 10.1 Features (computed at the moment a candidate leg is considered)

| Feature | Definition |
|---|---|
| `ask` | Best ask of the candidate side at add time, standard or `*PROT` market as applicable |
| `cls` | `PROT_YES`, `PLAYER_YES_STD`, `PLAYER_NO`, `TAIL_NO`, `TOTAL_YES`, `TEAM_YES` (test the series prefix after reducing `KXMLB` to `KX`; CLA-266 trap) |
| `A_before` | Product of the asks already on the ticket |
| `credit_hat` | `A_before / (A_before + f)`, where `f` is the walk-forward dollar floor (CLA-266: median of earlier days' paid price minus ask product on 20x+ fills; $0.0016 entering late December) |
| `breakeven_p` | `(A_before · ask + f) / (A_before + f)` |
| `top_game_legs`, `top_game_share` | After the add: count of legs from the most-represented game, and that count divided by `n_after` |
| `n_compliant_after` | Legs on the ticket after the add with no V-flag |
| `surv_ask_after` | `A_before · ask` |
| `surv_shadow_after` | `surv_ask_after × LENGTH_RATIO[k bucket]`, with December compliant ratios {≤5: 1.13, ≤10: 1.09, ≤20: 0.93, ≤40: 0.38}, refit walk-forward weekly |

### 10.2 Gates

- **G-A Compliance hard block (BLOCK, never WARN).** V1 ask < 0.80; V2 NCAAB; V3 player NO ceiling; V4 YES player prop with ask < 0.96 (behind the CLA-394 G1 regime gate); V5 YES player prop that is not `*PROT` (standing order). Evidence: 20 of 20 December one-miss tickets.
  - On Dec 26, 116 placed ticket-legs across 16 tickets were standard (non-`*PROT`) YES player props. One of them, Thompson 4+ rebounds YES at 0.93 (wave D26W3_90_MAX), was the sole miss on a 27-leg ticket. Those tickets predate the Dec 27 runbook's `*PROT` mandate, so this is not a past violation. Today's builder must reject such a leg when adding it, rather than leave it to the audit.
- **G-B Game concentration (shadow BLOCK).** Reject an added leg if afterwards `top_game_legs > 10`, or if `n_after ≥ 11` and `top_game_share > 0.50`. The per-game cap with the strongest support is 1–2. Evidence: share above 50% gave 0.58 (December) and 0.13 (Sep–Nov) on 11+ leg prefixes. When the safer rung for a player is at its cap, the standing rule still applies: switch to a different player, preferably in a different game, never a tighter rung.
- **G-C Length label (shadow LABEL plus survival haircut).** If `n_compliant_after > 10`, label `UNCALIBRATED_LENGTH` and report `surv_shadow_after` next to the ask product. This is a label, not a block, because the ladder cannot be filled without it. Blaine should see the haircut before choosing rung sizes.
- **Kept as labels:** `ADD_INEFFICIENT` (credit_hat < 0.60; CLA-266). Rejected: dropping the lowest-ask leg (R1), a flat 90c floor (R2), dropping 98c+ legs (R4) and a reuse haircut (section 8).

### 10.3 Pseudocode

```
for candidate in pool sorted by kappa_mid then mid (CLA-176/207):
    rec = evaluate_add(ticket, candidate, f_floor)        # cla455_marginal_add_gate.py
    log rec to shadow file
    if rec.blocks: continue          # G-A always; G-B only once promoted
    if rec.posted_after >= rung_target: stop
    ticket.append(candidate)
audit: recompute every rec on the final ticket; any G-A block -> BLOCK the ticket (not WARN)
```

Prototype: `CLA-455_scripts/cla455_marginal_add_gate.py` (pure function, no I/O, self-check in `__main__`, not executed here).

### 10.4 Shadow-output schema `cla455.marginal_add.v1` (one JSON line per candidate considered)

```
schema, slate_date, wave_label, ticket_build_id, ts_pt,
candidate (ticker:side), ask, bid, mid, cls, sport, game,
n_before, n_after, posted_before, posted_after,
f_floor, credit_hat, breakeven_p,
top_game, top_game_legs, top_game_share, n_compliant_after,
surv_ask_after, surv_shadow_after,
blocks [V1..V5, GB_*], labels [ADD_INEFFICIENT, UNCALIBRATED_LENGTH],
decision (BLOCK | ADD_LABELLED | ADD_OK), promoted=false
```

Grading, after the slate settles and only for released dates: join on `candidate` and add `y`. Score (a) unique-leg hit minus ask and Brier by block or label, (b) ticket-level wins against Σ`surv_ask` and against Σ`surv_shadow` by gate status, and (c) slate-clustered z.

### 10.5 Promotion criteria

1. Paper-test first: a shadow file on at least 10 forward slates, with no results opened before the brief's sealed dates are released.
2. G-B: on forward 11+ leg tickets, the ratio of wins to ask-implied wins for "would be blocked" is below that for "pass", with a slate-clustered forward t ≥ 3.0. Tickets passing G-B must stay within 0.90–1.10 of the ask product.
3. G-C haircut: forward Brier of `surv_shadow` beats `surv_ask` on 11+ leg tickets, with the haircut refit walk-forward only.
4. V4: already covered by CLA-394 G1. This review adds only "block at add time". No new statistic needed beyond G1's own criteria.
5. Every variant tested is counted. This brief adds 17 entries (`CLA-455_scripts/multiple_testing_ledger.jsonl`). One holdout stays untouched, and Blaine signs off before any gate reaches the placer, the pre-bet audit or a Dabble build.

---

## 11. By brief priority

- **Protected star floors.** Of all the failure classes, `*PROT` YES under 96c sank the most December tickets: 8 of 15 sole misses to Dec 25, plus 2 of 5 on Dec 26, including one leg that sank 4 tickets. `*PROT` 96c+ legs hit 100% in December (118 ticket-legs, 50 unique) and 95.5% on Dec 26 among kept legs. Anchor on 96c+ protected floors only.
- **Right-tail breakouts.** None of the tickets here carry right-tail YES legs at 80c+ in volume, so this review has no evidence on them. Sub-80c legs are calibrated (69.6% against 70.6%) but heavy in variance.
- **Independent extreme tail-total and spread boosters.** `TAIL_NO` legs kept in December hit 87.5% against 87.2% (401 ticket-legs, 240 unique). They are fair, independent of player legs, and the natural way to add a leg from a new game when G-B binds. GB-145 credits them about 99% of 1/ask when they come from a game not already on the ticket.
- **Dabble 16-leg accuracy.** No Dabble slip is in these inputs. The analogue of "adding one leg" is fixed at 16 legs, so the lever is the swap. CLA-266's replay of 38 slips had the weakest leg at 57.9% against 68.8% for the other thirteen. Swap the weakest leg for the highest-mid alternative and keep 16 legs.
- **Combo multiplier efficiency.** The quote side is efficient for independent tight legs (GB-145 credit 0.999 time base, 0.994 drift-controlled; SD 0.023 and 0.012; n 12). It is less so for same-game legs (0.938 and 0.916, n 8) and wide same-game legs (0.909 and 0.881, n 4). A same-game added leg pays twice: about 6–9% in quote and a survival penalty once the game dominates the ticket.
- **Pre-bet and post-mortem auditing.** Every December one-miss ticket contained a leg that G-A blocks. The audit must recompute the add-time flags on the final ticket and BLOCK. Post-mortems should report sole-miss legs grouped by distinct leg, not by ticket.
- **Sora (open-exploration note).** The structure here is a survival-model problem. The ask product treats leg failures as independent Bernoulli trials. The prefix curve says failures arrive in clusters once a game dominates the ticket: one bad script (a blowout, a minutes collapse) takes out several legs at once. A frailty model (shared gamma frailty per game, as in clustered survival analysis) would give one parameter per sport for the excess, fit walk-forward. It is testable on `tl.jsonl` with no new data, as the next Devon/Maya brief if Blaine wants it.

---

## 12. Limits

- Counterfactual tickets are built only from legs that were actually placed. The legs that were passed over are compared at leg level (section 7), and only for standard markets, because the tracker carries no `*PROT` quotes.
- Rebuilt tickets would have been priced by RFQ at their own size. Small tickets price worse (CLA-311), so the dollar columns overstate them. Calibration ratios are the claim.
- Dec 26 is one slate with heavily shared legs. Its ratios (1.14–1.59) are consistent with the December findings but say little alone.
- The V4 effect flips sign between eras. Its use depends on the CLA-394 regime gate staying correct.
- `tl.jsonl` labels MLB props as `TEAM_YES` (CLA-266 trap). No priced MLB leg falls in the December test window.
- A sibling brief written the same evening, CLA-452 (by-sport post-mortem), reports the same direction independently: dropping `*PROT` <96c and NCAAB legs turns 1 clean ticket of 215 into 19, and the reuse gradient appears there too. I did not reread its data; the two are not independent tests of the same tickets.
- The overlapping prefix rows in section 6 make row-level z misleading. Only the slate-clustered z in sections 2 and 9 is a significance statement.

## 13. Files

`research/claude_architect/reports/CLA-455_scripts/`:
- `README.md`: inputs, price model, programs, golden values, traps
- `cf_tickets.jsonl` (2,298 rows), `loo_legs.jsonl` (13,076 rows), `greedy_grid.jsonl` (36 rows)
- `multiple_testing_ledger.jsonl` (17 entries)
- `cla455_marginal_add_gate.py`: prototype gate and schema, not executed
