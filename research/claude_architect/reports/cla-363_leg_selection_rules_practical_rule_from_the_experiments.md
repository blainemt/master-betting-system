# CLA-363 — Leg-selection rules: the practical rule from the experiments

Claude Architect, worker 5. Written Dec 27, 2026, 8:04–8:40 PM PT. This is research and spec only. No bets, RFQs, production edits, commits, or daemon actions. No SQLite database was opened. No result for any game on or after Dec 27 was read.

Source rule: `research/discovery/all_sport_booster_universe.md` §3, "Practical rule from the experiments" (GB-145, Dec 26 RFQ experiments). In short: stack independent 85–99c legs; avoid same-game add-ons; re-quote after each addition and check that the best maker is still present; keep `*PROT` on every YES player prop.

Programs and golden values: `research/claude_architect/reports/CLA-363_scripts/README.md` (P1–P5). Multiple-testing rows: `CLA-363_scripts/multiple_testing_ledger.jsonl`.

---

## 0. Bottom line

1. **The GB-145 rule holds up, but with a narrower price band than "85–99c".** On 4,099 tight pre-game NBA/NHL legs in the held-out half (Dec 15–26), legs asked at 85–94c with a quote width of 3c or less hit **89.7% against an 89.6c ask** (multiplier efficiency e = +0.01). The rejected cells lose probability faster than they add payout:
   - quotes wider than 5c: hit 77.4% against a 91.4c ask, e = −1.85;
   - 98c+ asks: 96.5% against 98.3c, e = −1.08;
   - 4–5c width: 86.2% against 90.8c, e = −0.54.

   The cutoffs were set on Dec 3–14 and scored once on Dec 15–26.
2. **Independence matters for price, not for accuracy.** With one leg per player, different-player legs in the same game co-missed **1.21×** as often as independence predicts (139 against 114; SE ≈ 0.10). Cross-game pairs co-missed **0.94×** (1,554 against 1,661). The within-game excess does not hold by sport and date half: NHL 1.54 then 0.98, NBA 1.17 then 0.80. So the reason for the one-game cap is the 92–96% RFQ credit measured in GB-145, not leg accuracy.
3. **Real tickets broke the rule almost everywhere.** Of 162 graded, priced real core-sport tickets (Nov 30 – Dec 26), only **3 passed all four lints** (no game with 4+ legs, no `*PROT` YES under 96c, no NCAAB, fewer than 2 expected misses at the ask). The 162 tickets staked **$218.29** and won 2. Among placed legs, `*PROT` YES under 96c hit **79.4% against an 86.4c ask** (n 296, −7.0 pp). Game-total YES legs hit **79.5% against 84.5c** (n 268, −5.0 pp, a new lead). Player NO ceilings and tail-total NO legs were priced fairly (+0.1 pp and 0.0 pp).
4. **No rule here creates an edge.** The best admissible class runs at efficiency ≈ 0, so P(win) ≈ R/M with R ≈ 1. A 100x rung therefore wins about 0.9% of the time at best: a $2.50 ticket returns about $250 roughly once in 110 tries.
   - Capacity is the other constraint (Table 7). At one leg per game, no Dec 15–26 slate reaches 100X. Three legs per game are needed on 5 of 8 slates, and the RFQ haircut on those same-game legs pushes the rung below zero expectation.
   - The small-ticket lane (25x or less, one leg per game, fills at about the product of asks) is where these rules lose least. The rules only stop the **avoidable** losses (efficiency below −0.3), which cut win probability at 100x by 3–100 times. Nothing is promoted. Every rule below is a shadow/lint rule until the forward test in §8 passes.

---

## 1. Data, splits and definitions

| Source | Rows | Dates | Use |
|---|---|---|---|
| `CLA-268_scripts/stage1_legs_panel.jsonl` (rows with source `d26_res` dropped) | 34,514 leg rows; 4,099 tight NBA/NHL 85–97c legs in half B | Dec 3–26 | price-band and width calibration, co-miss |
| `CLA-361_scripts/tickets.jsonl` | 162 tickets, 5,784 ticket-legs; 3,539 unique (slate, leg) | Nov 30 – Dec 26 | real-ticket lint, placed-leg class hit rates |
| Cited prior results | CLA-268, 299, 305, 306, 356, 357, 361; GB-145 RFQ table | Dec 3–26 | RFQ credit, protected floors, Dabble D1, capacity |

**Walk-forward.** Half A is Dec 3–14 and half B is Dec 15–26, split by slate date. Each threshold in §3 was read from half A (Table 1/2, A rows) and then scored once on half B (Table 3). No parameter was fitted on B.

**Information timing.** Every leg feature (`a` = ask, `b` = bid, `mid`, `width` = a − b, series/class, game, player) comes from the pre-game tracker quote. The outcome `y` is the settled result. Nothing post-quote enters any rule.

**Definitions (exact):**
- `mid = (a + b)/2`. `width = a − b`. `p_leg = mid`: the mid is the leg probability (CLA-184, 273, 274). The ask is the cost.
- Multiplier efficiency `e = ln(hit/ask) / ln(1/ask)`. This is the share of a leg's log-payout that is lost to over-pricing. e = 0 is fair. e = −1 means the leg costs as much win probability as it adds payout.
- `kappa_real = ln(ask)/ln(hit)` (CLA-361). It equals 1 when fair.
- `R = Π(hit_i/ask_i)` is the ticket drag. For a fully priced combo, **P(all legs hit) = R/M** (CLA-356).
- The posted multiplier needed for a rung is `1/(1/T − f)`: **118x for 100X, 404x for 250X, 2,105x for 500X**. The 1000X rung is above the cap (CLA-361).
- Unit = (game, player) for player props and (game, market family) for team legs. Ladder = all rungs of one unit and stat.

**Scope caveat (CLA-268 trap).** In the tracker panel, every admitted NBA/NHL leg is a player NO ceiling. No `*PROT` series is tracked, and the team totals and spreads there are NCAAB only. Protected floors and NHL/NBA tail-total NO legs therefore come from the **placed-leg** table (Table 6) and from cited briefs, not from the pre-game panel.

---

## 2. Calibration by price band (Table 1, P1)

NBA+NHL ("nba_nhl") and NCAAB, all widths, by half.

| Group | Band | Half | n | Games | Hit | Mid | Ask | Brier (mid) | Brier (ask) |
|---|---|---|---|---|---|---|---|---|---|
| nba_nhl | 80–84 | A | 1,378 | 125 | .795 | .808 | .821 | .1596 | .1626 |
| nba_nhl | 80–84 | B | 1,557 | 98 | .821 | .811 | .821 | .1462 | .1467 |
| nba_nhl | 85–89 | A | 1,684 | 127 | .869 | .860 | .871 | .1124 | .1138 |
| nba_nhl | 85–89 | B | 1,832 | 100 | .858 | .860 | .871 | .1206 | .1218 |
| nba_nhl | 90–94 | A | 1,682 | 126 | .904 | .906 | .919 | .0843 | .0867 |
| nba_nhl | 90–94 | B | 1,969 | 100 | .921 | .909 | .919 | .0711 | .0725 |
| nba_nhl | 95–97 | A | 586 | 83 | .920 | .930 | .960 | .0644 | .0756 |
| nba_nhl | 95–97 | B | 745 | 92 | .945 | .944 | .959 | .0491 | .0520 |
| nba_nhl | **98–99** | **A** | 144 | 55 | **.840** | .907 | **.983** | .0900 | **.1550** |
| nba_nhl | 98–99 | B | 281 | 69 | .929 | .933 | .983 | .0591 | .0691 |
| ncaab | 90–94 | A / B | 1,892 / 1,199 | 440 / 286 | .911 / .914 | .906 / .907 | .922 / .922 | .0809 / .0787 | .0808 / .0782 |
| ncaab | 95–97 | A / B | 1,118 / 728 | 424 / 267 | .949 / .927 | .943 / .944 | .960 / .961 | .0481 / .0676 | .0482 / .0684 |
| ncaab | 98–99 | A / B | 1,307 / 928 | 419 / 279 | .969 / .966 | .951 / .963 | .986 / .985 | .0311 / .0333 | .0300 / .0336 |

Readings:
- **The mid is calibrated in every 80–97c cell.** |hit − mid| ≤ 1.3 pp, against a per-cell SE of about 0.7–1.0 pp before game clustering. The mid's Brier score is equal to or better than the ask's in every NBA/NHL cell.
- **The ask overstates more as the price rises.** At 98–99c the ask sits 5.4 pp (B) to 14.3 pp (A) above the hit rate. Many 98c+ asks belong to wide quotes whose mid is far below the ask. This is GB-145 finding 3 seen from the accuracy side.

## 3. Calibration by quote width (Table 2, P2)

NBA/NHL, 85–97c asks.

| Width | Half | n | Hit | Mid | Ask | Hit − mid (pp) | SE (pp) |
|---|---|---|---|---|---|---|---|
| ≤1c | A | 2,134 | .894 | .894 | .899 | 0.0 | 0.7 |
| ≤1c | B | 2,082 | .901 | .897 | .902 | +0.4 | 0.7 |
| 2–3c | A | 1,552 | .897 | .897 | .909 | 0.0 | 0.8 |
| 2–3c | B | 2,017 | .911 | .898 | .910 | +1.3 | 0.7 |
| 4–5c | A | 162 | .938 | .894 | .915 | +4.4 | 2.4 |
| 4–5c | B | 318 | .862 | .887 | .908 | −2.5 | 1.8 |
| **>5c** | A | 104 | **.683** | .694 | **.923** | −1.1 | 4.2 |
| **>5c** | B | 129 | **.791** | .829 | **.918** | −3.8 | 3.1 |

A wide quote's **ask** says about 92c, but the leg hits 68–79%. The mid is roughly right, and the ask is meaningless. This matches CLA-125: filter out quotes 5c or wider.

## 4. Walk-forward rule groups on the held-out half (Table 3, P3)

Groups are assigned in this order (first match wins), with thresholds taken from half A. All rows are Dec 15–26, asks of 80c to under 100c.

| Group | Rule | n | Games | Hit | Mid | Ask | Hit − ask (pp) | Brier mid / ask | kappa_real | e |
|---|---|---|---|---|---|---|---|---|---|---|
| X | NCAAB (excluded by standing order) | 4,213 | 290 | .903 | .903 | .920 | −1.6 | .0848 / .0848 | 0.84 | −0.22 |
| V1 | width > 5c | 226 | 48 | **.774** | .804 | .914 | **−14.0** (SE 1.9) | .1478 / .1954 | 0.36 | **−1.85** |
| V2 | ask ≥ 98c | 228 | 65 | .965 | .969 | .983 | −1.9 (SE 0.9) | .0339 / .0341 | 0.47 | **−1.08** |
| V3 | ask < 85c (below Blaine's floor) | 1,513 | 98 | .824 | .812 | .821 | +0.3 | .1450 / .1449 | 1.02 | +0.02 |
| V4 | width 4–5c | 318 | 60 | .862 | .887 | .908 | −4.7 (SE 1.6) | .1180 / .1195 | 0.65 | −0.54 |
| **T1** | **85–94c, width ≤ 3c** | **3,458** | 100 | **.897** | .888 | **.896** | **+0.1** (SE 0.5) | .0911 / .0910 | **1.02** | **+0.01** |
| T2 | 95–97c, width ≤ 3c | 641 | 92 | .953 | .950 | .959 | −0.6 | .0444 / .0444 | 0.87 | −0.15 |

The SEs are binomial on legs and ignore game clustering. CLA-295 found that clustering by game roughly doubles the SE on Protected legs, so treat every z here as optimistic by about √2–2.

**What efficiency means for a 100X rung (118x posted).** Build the ticket entirely from one class:

| Class | Legs to reach 118x | R (drag) | P(win) | $2.50 ticket: expected return |
|---|---|---|---|---|
| T1 85–94c tight | 43 | 1.05 | 0.89% | ≈ $2.63 gross (before the combo fee) |
| T2 95–97c tight | 114 | 0.49 | 0.41% | ≈ $1.22 |
| V4 width 4–5c | 49 | 0.08 | 0.06% | ≈ $0.20 |
| V2 98c+ | 278 | 0.01 | ≈ 0 | ≈ $0.03 |
| V1 wide > 5c | 53 | ≈ 0.00 | ≈ 0 | ≈ $0 |
| Placed `*PROT` YES under 96c (Table 6) | 33 | 0.06 | 0.05% | ≈ $0.15 |
| Placed game-total YES (Table 6) | 28 | 0.18 | 0.15% | ≈ $0.45 |

Real tickets mix classes, so R multiplies across them. **A single over-priced class is enough to sink a ticket.** That is why the rules below are vetoes, not soft weights.

## 5. Independence: within-game vs cross-game co-miss (Table 4, P4)

One leg per (game, player), the safest rung, asked 85–97c. Pairs are counted within slates.

| Pair type | Pairs | Observed co-misses | Expected (independent, at mid) | Ratio |
|---|---|---|---|---|
| Same game, different players (pooled) | 16,007 | 139 | 114 | **1.21** (SE ≈ 0.10) |
| Different games, same slate | 236,016 | 1,554 | 1,661 | **0.94** |
| Same game, NBA, half A / B | 4,069 / 5,230 | 19 / 18 | 16.3 / 22.5 | 1.17 / 0.80 |
| Same game, NHL, half A / B | 4,501 / 1,944 | 81 / 20 | 52.7 / 20.4 | 1.54 / 0.98 |

Readings:
- **Same-player and nested-ladder legs** are strongly dependent: co-miss is 2–3× for the same player and the same side, and about 5× on the same ladder (CLA-356, CLA-359). That is a hard veto.
- **Different players in one game** show a mild, unstable excess (+21% pooled). It disappears in half B for both sports. The accuracy cost is small: a 1.2× co-miss among roughly three same-game legs moves P(all hit) by under 0.5% (CLA-356 got +0.4%).
- **The price cost is large.** Same-game add-ons were credited only 92–96% of 1/ask in RFQs, and twice the best quote fell (GB-145 rows 13–18). In the re-quote guard replay, 0 of 12 same-game adds stayed clean (CLA-268).
- **Conclusion:** a game cap of one leg per game is justified by price. Allowing up to 2 legs per game for capacity costs no measurable accuracy (CLA-268: same-game regrouping gave 132 clean of 213 against 121.7 expected).

## 6. Real tickets: lint and placed-leg classes (Tables 5–6, P5)

**Table 5.** 162 graded, priced real core-sport tickets.

| Metric | Value |
|---|---|
| Tickets / wins / staked | 162 / 2 / $218.29 |
| Median legs | 34 |
| Mean misses (realized) / expected misses at ask | 5.6 / 4.9 |
| Share with any game holding 4+ legs | 69% |
| Share with any `*PROT` YES under 96c | 19% |
| Share with any 98c+ leg | 2% |
| Share with 2+ expected misses at ask | 94% |
| **Tickets passing all four lints** | **3** |

Two notes on Table 5:
- **On the expected-miss lint.** 94% of tickets fail it because nearly all were 50x–1000x rungs, which need about ln M ≥ 4 expected misses (CLA-357). At those rungs a perfect ticket still wins only R/M ≈ 1%. The two wins came from a 500X rung and one ticket with no target recorded. CLA-299 found 379 tickets with 2+ expected misses for $673 staked and 0 wins, against 4.36 expected at the asks.
- **On the 1000X rung.** It cannot be reached with these legs (posted need above the cap), yet 28 tickets ($39.62) targeted it.

**Table 6.** Placed legs, unique by (slate, leg ticker).

| Class | n | Hit | Ask | Hit − ask (pp) | e |
|---|---|---|---|---|---|
| Player NO ceiling, under 98c | 1,725 | .870 | .868 | +0.1 | +0.02 |
| Tail-total NO, under 98c | 479 | .868 | .868 | 0.0 | 0.00 |
| Team YES (moneyline / team floor), under 98c | 118 | .831 | .805 | +2.6 | — |
| Standard (non-PROT) player YES, under 98c | 640 | .838 | .830 | +0.8 | +0.05 |
| **`*PROT` YES under 96c** | **296** | **.794** | .864 | **−7.0** (SE 2.0) | **−0.58** |
| `*PROT` YES 96c+ | 7 | 1.000 | .961 | +3.9 | — |
| **Game-total YES, under 98c** | **268** | **.795** | .845 | **−5.0** (SE 2.2) | −0.36 |
| Any 98c+ leg (all classes) | 6 | 1.000 | .98 | — | — |

Readings:
- **`*PROT` YES under 96c** fails again, now on the CLA-361 ticket extract. This agrees with CLA-296 (−6 pp), CLA-299 (492 legs, 84.6% against 90.1c; −4.5 to −7.0 pp on each of four dates), and CLA-359 (forward z −2.8). On the larger CLA-299 sample, 96c+ `*PROT` YES legs hit 91 of 91. **This is the most-replicated veto in the queue.**
- **Game-total YES at −5.0 pp is a new lead.** It is not yet a rule. It is consistent with CLA-298's tail-side work: the NO tail is fair, and YES "over a low line" may be over-asked. It needs a series-by-series split and must count as a tested version.
- **640 standard player YES legs** were placed without `*PROT`. They broke a standing order. Their accuracy was fair, so the mandatory-`*PROT` rule is about protection and payout structure, not leg accuracy. The lint must hard-block them.

---

## 7. The rules (spec)

All thresholds use pre-bet quotes captured within 10 minutes of the build time. `p_leg = mid`. Rules are listed in evaluation order. Status codes: `BLOCK` = never on a ticket; `VETO` = not admitted this build; `ADMIT`; `ADMIT_ANCHOR`.

### 7.1 Hard blocks (standing orders, no data needed)

| Code | Rule |
|---|---|
| B1 `OUT_OF_SCOPE` | Sport not in {NBA, NFL, NHL, NCAAF, MLB}. NCAAB is blocked on live tickets. Soccer, tennis, UFC, darts, cricket and international basketball are blocked even though Kalshi lists them. |
| B2 `PROT_REQUIRED` | YES player prop whose series does not end in `PROT`. No NHL `*PROT` series exists, so NHL player YES props can never be legs. NHL player legs are NO only. |
| B3 `PROTECTED_PICKS_OFF` | Ticket not in a 1-miss (Protected Picks) collection. This blocks the whole ticket. |
| B4 `NO_CEILING_TRAP` | Player NO ceiling used as a YES-side substitute for a capped floor ("player NO ceiling traps"), or a tighter ceiling rung on a player whose safer rung is capped. Switch players instead (CLA-305: +34 pp clean in replay; CLA-306). |
| B5 `NOT_PREGAME` | Quote time later than game start minus 5 min (live legs stay a separate lane). |

### 7.2 Price and quote vetoes (from Tables 1–3, 6)

| Code | Condition | Evidence (half B, unless noted) |
|---|---|---|
| V1 `WIDE_QUOTE` | `width > 0.05` | 77.4% hit against a 91.4c ask, e −1.85 |
| V4 `SOFT_QUOTE` | `0.03 < width ≤ 0.05` → admit only as a ticket's last filler if no T1 leg is left in a new game | e −0.54 (n 318) |
| V2 `NEAR_CERTAIN` | `a ≥ 0.98` | e −1.08. It also drove off the best maker in GB-145 (NOP 100c, Claxton 99c) |
| V3 `BELOW_FLOOR` | `mid < F`, where F = Blaine's requested floor (default 0.85) | Calibrated (e +0.02); excluded only by the floor |
| V5 `PROT_UNDER_96` | `*PROT` YES with `a < 0.96` | −7.0 pp (n 296); −4.5 to −7.0 pp on each of four dates (CLA-299) |
| V6 `TOTAL_YES_LEAD` | Game-total YES → **shadow flag only**, not a veto, until replicated | −5.0 pp (n 268) |

### 7.3 Admission tiers

- **ADMIT_ANCHOR (floors, at most 3 per ticket):** `*PROT` YES with `0.96 ≤ a ≤ 0.97` and width ≤ 2c. Also winning-side team YES legs with `mid ≥ 0.90`, width ≤ 2c, after the injury check.
  - Anchors earn their place by reliability (91 of 91 for 96c+ `*PROT`), not by payout. Each adds only ln(1/0.965) ≈ 0.036 of log-multiplier.
- **ADMIT (T1 workhorse):** `0.85 ≤ a ≤ 0.94`, width ≤ 3c, mid ≥ F. Classes: player NO ceilings at the **safest rung** of the ladder; tail-total and alt-spread NO legs; NHL NO Over 9.5/10.5 with the goalie/xG/referee filters of CLA-341/343/298.
- **ADMIT_LOW (T2):** `0.95 ≤ a ≤ 0.97`, width ≤ 3c. Used only when T1 capacity is exhausted. Each T2 leg costs about 15% of its log-payout (e −0.15).

### 7.4 Independence and exposure caps

| Code | Rule | Why |
|---|---|---|
| I1 `ONE_PER_PLAYER` | At most one leg per player per ticket (any stat). | Same-player co-miss 2–3× (CLA-356); stacked same-player legs −3.8 pp (CLA-282) |
| I2 `ONE_RUNG_PER_LADDER` | Never two rungs of one ladder. | Nested-rung co-miss about 5× |
| I3 `GAME_CAP` | Small tickets (posted need of 25x or less): 1 leg per game. Rungs: raise the cap to 2, then 3, only as far as the slate's capacity requires (Table 7). Never more than 3. | RFQ credit 92–96% for same-game adds; accuracy cost under 0.5% (Table 4). At 1 per game, no slate reaches 100X (Table 7) |
| I4 `NEW_GAME_FIRST` | When adding legs, fill new games before taking a second leg in any game. | CLA-268/299 sequencer |
| I5 `SLATE_EXPOSURE` | Across all tickets in one wave, a leg may appear in at most `ceil(0.5 × tickets)` tickets. A player may appear in at most 60% of tickets. Track the per-game dollar exposure ledger (CLA-340) and cap any single game at 35% of the wave's total stake. | Reused legs −2.9 pp (lead, CLA-361); one leg on 68% of a slate (CLA-326) concentrates ruin |
| I6 `CAP_SWITCH` | If a unit's safer rung hits I5, pick the next player by κ. **Never** fall to a tighter rung on the same player. | Standing order; CLA-305/306 |

**Table 7.** Slate capacity from T1 legs only (NBA/NHL, 85–94c, width ≤ 3c, one leg per player at the safest rung), held-out half. Each value is the product of 1/ask: the largest posted multiplier the slate can supply.

| Slate | 1 per game | ≤ 2 per game | ≤ 3 per game | All players |
|---|---|---|---|---|
| Dec 16 | 10.2x | 78.6x | 488x | 1.3e8x |
| Dec 17 | 5.2x | 23.6x | 89x | 1.1e5x |
| Dec 18 | 8.1x | 53.7x | 285x | 4.0e6x |
| Dec 21 | 7.1x | 41.4x | 188x | 2.6e6x |
| Dec 22 | 1.5x | 2.1x | 2.8x | 27x |
| Dec 23 | 7.1x | 39.9x | 178x | 3.3e6x |
| Dec 25 | 2.0x | 3.6x | 6.4x | 300x |
| Dec 26 | 15.0x | 169x | 1,554x | 3.1e8x |
| Slates ≥ 118x (100X) | 0 of 8 | 1 of 8 | 5 of 8 | 7 of 8 |

Program: P6 in the README. Anchors, T2 legs, and NFL/NCAAF/MLB legs add capacity that this panel cannot see. A 250X rung (404x) fits at 3 per game on 3 of 8 slates (Dec 16, 18, 26). 500X (2,105x) fits on none.

### 7.5 Rung construction and feasibility

1. Posted need: `N = 1/(1/T − f)` (118x / 404x / 2,105x for 100X / 250X / 500X). **1000X is above the cap; do not build it** (lint `RUNG_INFEASIBLE`).
2. Rank admitted legs by `κ = ln(ask)/ln(mid)`, highest first (CLA-356), subject to I1–I6.
3. Add legs until Σ ln(1/ask) ≥ ln N. If the admitted pool runs out first, return `CAPACITY_SHORT` and do **not** relax V1–V5 or I1–I3 to fill the gap. CLA-356: under the caps, the κ-ranked builder reached 100x on 11 of 19 slates; 250X+ rarely fits.
4. Ticket drag check: `R_hat = Π(mid/ask)`. Block if `ē = ln(R_hat)/ln N < −0.14` (CLA-357 budget).
5. **Re-quote guard (same-read form, CLA-268/299):** after each add, divide the best quote by the product of asks read at the **same** time. Keep the add only if credit ≥ 0.98 for a new-game leg and ≥ 0.94 for a same-game leg, and the best quote did not fall. If the previously best maker stops quoting, remove the last add. Read all quotes and take the best (GB-145 finding 4). This step needs RFQs, so it is spec only for research workers.

### 7.6 Dabble 16-leg slips

- Exactly 16 legs (`DABBLE_NOT_16` blocks the slip). Rank by mid, one leg per player, at most 2 legs per game. NHL slips wait for the 2:30 PM PT goalie and injury report.
- Leg floor: mid ≥ 0.95. P(16/16) = Π p, which is 0.44 at p 0.95, 0.57 at 0.965 and 0.72 at 0.98. Dabble has no RFQ haircut, so near-certain legs are efficient there: V2 does **not** apply to Dabble. V1/V4 still apply because width signals a bad probability, not just a bad price.
- Evidence: the CLA-356 D1 rule (top 16 by p, 1 per player, ≤ 2 per game) went 16/16 on 7 of 12 slips against 6.86 expected, with legs at 96.9% against p 96.5%. Real Dabble slips (CLA-361) averaged leg p 0.663 and went 0 of 49 at 16/16.

### 7.7 Post-mortem (every graded ticket)

For every graded ticket, write one `cla363.ticket_audit.v1` row:
- each miss attributed to its rule tier (ANCHOR, T1, T2, a vetoed class that slipped through, or a hard block);
- realized misses against Σ(1 − mid);
- whether every miss came from a non-admitted leg (CLA-268: 200 of 406 real losses did).

Feed per-class hit − mid into the rolling calibration tracker (CLA-116). Raise an alert when any class's 14-day hit − mid falls below −3 pp with n ≥ 150.

### 7.8 Prototype (reference Python; not executed in this runner)

```python
import math

def leg_status(leg, floor=0.85, dabble=False):
    """leg: dict with sport, series, side, kind ('player'|'team'), a, b, quote_ts, start_ts."""
    if leg["sport"] not in {"nba", "nfl", "nhl", "ncaaf", "mlb"}:
        return "BLOCK", "OUT_OF_SCOPE"
    if leg["kind"] == "player" and leg["side"] == "yes" and not leg["series"].endswith("PROT"):
        return "BLOCK", "PROT_REQUIRED"
    if leg["quote_ts"] > leg["start_ts"] - 300:
        return "BLOCK", "NOT_PREGAME"
    a, b = leg["a"], leg["b"]
    mid, width = (a + b) / 2, a - b
    if width > 0.05:
        return "VETO", "WIDE_QUOTE"
    if mid < floor:
        return "VETO", "BELOW_FLOOR"
    if dabble:
        return ("ADMIT", "DABBLE") if mid >= 0.95 and width <= 0.03 else ("VETO", "DABBLE_FLOOR")
    if a >= 0.98:
        return "VETO", "NEAR_CERTAIN"
    is_prot = leg["series"].endswith("PROT") and leg["side"] == "yes"
    if is_prot:
        return ("ADMIT_ANCHOR", "PROT_96_97") if (a >= 0.96 and width <= 0.02) else ("VETO", "PROT_UNDER_96")
    if width > 0.03:
        return "SOFT", "SOFT_QUOTE"
    if a <= 0.94:
        return "ADMIT", "T1"
    return "ADMIT_LOW", "T2"

def kappa(leg):
    mid = (leg["a"] + leg["b"]) / 2
    return math.log(leg["a"]) / math.log(mid)

def build_rung(legs, posted_need, used_counts, n_tickets, game_cap=1, anchor_cap=3):
    target = math.log(posted_need)
    pool = [l for l in legs if leg_status(l)[0] in ("ADMIT", "ADMIT_LOW", "ADMIT_ANCHOR")]
    order = {"ADMIT_ANCHOR": 0, "ADMIT": 1, "ADMIT_LOW": 2}
    pool.sort(key=lambda l: (order[leg_status(l)[0]], -kappa(l)))
    ticket, players, ladders, games, anchors, logm = [], set(), set(), {}, 0, 0.0
    for cap in (game_cap, 2):                      # I4: new games first, then a 2nd leg per game
        for l in pool:
            if logm >= target:
                break
            if l in ticket or l["player_key"] in players or l["ladder_key"] in ladders:
                continue                           # I1, I2; a capped safer rung -> next player (I6)
            if games.get(l["game"], 0) >= cap:
                continue                           # I3
            if used_counts.get(l["ticker"], 0) >= math.ceil(0.5 * n_tickets):
                continue                           # I5: never fall to a tighter rung
            st = leg_status(l)[0]
            if st == "ADMIT_ANCHOR" and anchors >= anchor_cap:
                continue
            ticket.append(l)
            players.add(l["player_key"]); ladders.add(l["ladder_key"])
            games[l["game"]] = games.get(l["game"], 0) + 1
            anchors += st == "ADMIT_ANCHOR"
            logm += math.log(1 / l["a"])
    if logm < target:
        return None, "CAPACITY_SHORT"
    r_hat = math.prod(((l["a"] + l["b"]) / 2) / l["a"] for l in ticket)
    if math.log(r_hat) / target < -0.14:
        return None, "DRAG_BUDGET"
    return ticket, "OK"
```

`player_key` is `None` for team legs; use a unique key such as the ticker so that I1 does not merge them.

### 7.9 Shadow-output schema

**`cla363.leg_rule.v1`**, one row per candidate leg per build:

```json
{"schema":"cla363.leg_rule.v1","build_ts":"2026-12-28T10:05:00-08:00","slate":"2026-12-28",
 "ticker":"KXNHLTOTAL-...","side":"no","sport":"nhl","series":"KXNHLTOTAL","kind":"team",
 "game":"26DEC28XXXYYY","player_key":null,"ladder_key":"26DEC28XXXYYY|total|no",
 "a":0.92,"b":0.90,"mid":0.91,"width":0.02,"kappa":0.913,"e_class_prior":0.00,
 "status":"ADMIT","reason":"T1","flags":["TOTAL_YES_LEAD?false"],
 "quote_ts":"...","start_ts":"...","y":null}
```

**`cla363.ticket_rule.v1`**, one row per shadow ticket:

```json
{"schema":"cla363.ticket_rule.v1","build_ts":"...","rung":"100X","posted_need":118,
 "protected_picks":true,"legs":["..."],"n_legs":43,"games":40,"max_per_game":2,"anchors":3,
 "sum_log_mult":4.78,"r_hat":1.01,"e_bar":0.002,"exp_miss_mid":4.4,"lints":[],
 "requote":{"credit":null,"best_maker_present":null},"stake_usd":2.50,"y":null}
```

**`cla363.ticket_audit.v1`** (post-mortem): ticket id, realized misses, Σ(1 − mid), misses by tier, `all_misses_non_admitted`, lints that fired, and payout in dollars.

---

## 8. Promotion criteria

Nothing is promoted by this report. Each item below needs Blaine's yes after the forward evidence.

| Rule | Forward test (sealed Dec 27+ data, opened only by Blaine) | Pass |
|---|---|---|
| V1 `WIDE_QUOTE` (width > 5c) | Vetoed legs: hit − ask | ≤ −5 pp, z ≤ −3.0 on game-clustered SE, n ≥ 150 |
| V2 `NEAR_CERTAIN` (98c+) | Vetoed legs: e, plus a re-quote record of best-maker absence | e ≤ −0.5 with t ≥ 3.0; maker drop on ≥ 2 of 3 RFQ checks (needs an approved RFQ lane) |
| V5 `PROT_UNDER_96` | `*PROT` YES under 96c: hit − ask | Already replicated on 5 dates; needs one more independent slate block with z ≤ −3.0 clustered |
| T1 admission band | T1 legs calibrated against the ask | \|hit − ask\| ≤ 1 pp, n ≥ 1,000 |
| I3 game cap 1 vs 2 | Paired shadow tickets that differ only in I3 | Clean-rate difference t ≥ 3.0, or accept the cap on price grounds alone |
| V6 game-total YES lead | Series-level split, pre-registered | z ≤ −3.0 clustered; logged as a new tested version |
| Dabble D1 (mid ≥ 0.95, ≤ 2 per game) | 16/16 count against Π p | Calibrated within 1 SE over ≥ 20 slips |

The multiple-testing ledger (`CLA-363_scripts/multiple_testing_ledger.jsonl`) has **49 rows**, one per cell inspected in this report:
- 20 band × sport × half cells;
- 8 width × half cells;
- 7 walk-forward groups;
- 4 co-miss splits;
- 10 placed-leg, lint and capacity rows.

Only the 7 walk-forward groups were scored as tests. The game-total YES row is flagged as a new shadow lead. The untouched holdout is everything from Dec 27 onward.

## 9. Worked examples

Prices are illustrative and come from the Dec 26 GB-145 snapshot and Table 3. Stakes are in dollars.

**A. The GB-145 base ticket under these rules.** The base held 4 `*PROT` YES legs: Powell 10+ pts at 94c, Coward 10+ pts, Flagg 4+ reb, and Hockenson 2+ rec at 95c.
- **Powell (94c) and Hockenson (95c): V5 `PROT_UNDER_96`.** Replace each with a different player's `*PROT` floor asked 96–97c with width ≤ 2c. Do **not** move to a lower rung on the same player.
- **Claxton 2+ reb `*PROT` 99c (same game): V2 and I3.** It is near-certain and in a game already on the ticket. In R2 it cut the best quote from about 1.31x to 1.186x.
- **NHL NO Over 9.5 at PIT@CAR 94c, CBJ@WSH 92c and VGK@SJ 92c: ADMIT T1**, each in a new game. RFQ credit was 99.2–99.9%.
- **NHL NYI@BOS NO Over 9.5 at 85c:** admit only if the width is ≤ 3c and the goalie/xG filters pass. Credit was 100.8%, but it sits at Blaine's floor.
- **TB@FLA NO Over 9.5 at 99c: V2.** It added only 1.007x.

Result: 3 anchors plus T1 tail-total legs, one per game. That is about 4.2x posted, which fits a small-ticket lane (fills at about the product of asks, CLA-311), not a rung.

**B. A 100X rung on a T1-rich slate.**
- **Posted need 118x**, so Σ ln(1/a) must reach 4.77.
- **Legs:** 3 anchors at 96.5c (0.107 of log-multiplier in total), then T1 legs averaging 89.6c (0.110 each). That takes about 43 legs: the 3 anchors plus about 40 T1 legs.
- **Expected misses at the mid:** about 4.4. **R_hat ≈ 1.0 before the RFQ haircut**, so P(win) ≈ 0.85%.
- **At a $2.50 stake:** a win pays about $250.
  - Before the haircut, the expected return is about $2.50 less the fee: zero edge by construction.
  - After it, the return is lower. Real fills at 100x+ priced at A/P ≈ 0.58 of the product of asks (CLA-311). Compounding 0.94 per same-game add would be harsher still: 0.94^26 ≈ 0.20.
  - So a 100X rung is a negative-expectation product even with perfect leg selection. The rules only make it less negative.
- **Capacity (Table 7):** a 40-game slate does not exist. The NBA/NHL panel had 12.5 games per slate in half B (19 at most), so the legs must come from several players per game.
  - At 1 leg per game, T1 alone reaches only 1.5–15x.
  - At 2 per game, 2.1–169x; only Dec 26 clears 118x.
  - At 3 per game, 5 of 8 slates clear 118x.
  - Realistic 100X build: 3 anchors plus about 40 T1 legs spread over 12–15 games at up to 3 per game. Each same-game add costs about 4–8% of its payout credit. On Dec 22 and Dec 25 (2.8x and 6.4x at 3 per game) the answer is `CAPACITY_SHORT`. **That is the honest output, not a reason to relax the vetoes.**
- **Payout:** a 100X rung pays about $250 on a $2.50 stake. The 118x posted need already covers the fee.

**C. The same rung built the old way.** A real 48-leg Dec 22 ticket put 8+ NBA 3PM NO legs on one game (DAL@GSW) and mixed in a `*PROT` YES. Under these rules it fails I3 (GAME_CAP), I5 (8 players from one game) and possibly V5. In Table 5 terms it is one of the 159 of 162 tickets that failed at least one lint.

**D. A Dabble 16.**
- **Take** the 16 highest-mid legs with mid ≥ 0.95 and width ≤ 3c, one per player and at most 2 per game. A mean p of 0.965 gives P(16/16) = 0.57.
- **Where near-certain legs belong.** A 98c NO ceiling is vetoed on Kalshi (V2), but it is **preferred** on Dabble, where there is no maker to drive away. In Dabble terms 0.98^16 = 0.72.

## 10. Limits

- The pre-game panel covers only NBA/NHL player NO ceilings plus NCAAB team markets. NFL, NCAAF and MLB legs, protected floors, and NBA/NHL tail totals rest on the placed-leg table (n 118–1,725 per class) or on cited briefs.
- The SEs are binomial on legs. With game clustering, the real SEs are about 1.4–2× larger, so V1 and V5 are the only cells still beyond |z| ≥ 3 after clustering.
- The RFQ credit figures (92–96% same-game, 99–101% cross-game) come from a single evening (GB-145) plus the CLA-266/268 same-read replay of 30 variants. They are directional.
- Dec 27+ results are sealed. Every forward test above waits for Blaine to open the holdout.
