# CLA-383 — Leg-selection rules: reverse-engineered top traders

Written December 27, 2026, 8:50–9:40 PM PT, by Claude Architect (worker 4). Research, spec and prototype only. No bets, RFQs, databases, production code, daemons, commits or pushes. No result for a game on December 27, 2026 or later was opened.

Topic source: "Reverse-engineered top traders" in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 47–50). It describes three external playbooks:

- **The "88M" Polymarket wallet** (tennis and soccer, outside our six sports). Its edge was sharp external odds against stale order-book prices. It entered with a small taker probe followed by a cascade of maker orders, traded only in the 50–70c band, avoided prices under 30c, and sized by conviction.
- **Swisstony** (Polymarket sports). It traded when the devigged sportsbook probability beat the prediction-market price by about 3 pp, held to settlement, and used fractional Kelly.
- **Kalshi aggregate flow** (Becker / CEPR). The structural edge is being the maker against YES-biased taker flow, and it is strongest in the tails.

This brief turns those ideas into leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1,000x) and Dabble 16-leg slips. Earlier briefs had already tested most of them as pricing or trading claims: CLA-194 and CLA-195 ran the walk-forward validation, and CLA-285 built the prototype. This brief adds three new checks and writes the rule set.

## Executive summary

1. **No top-trader rule may set a leg's probability, admit a leg, or veto a leg on a live ticket.** All six trader rules were rejected or untestable in CLA-194, CLA-195 and CLA-285, and the new checks here do not change that. The leg probability of record stays the two-sided Kalshi mid on a tight quote.
2. **What carries over is negative knowledge, and it maps onto rules we already have:**
   - **"Avoid cheap prices" (88M's under-30c rule) becomes: no ladder leg asked under 85c.** On placed legs from Dec 1–26, line legs under 85c ran 1.7–1.8 pp below the ask (n 189), and `*PROT` YES legs under 85c ran 9.2 pp below (n 192). This is a hit-rate rule, not an EV rule (§2.3).
   - **"Be the maker against YES takers" (Becker) becomes: `*PROT` YES only at an ask of 96c or more.** `*PROT` YES legs bought at 85–96c hit 3.0–7.9 pp under the ask in every band (n 492). At 96c and above they hit 92 of 92 (§2.3). Protected YES under 96c is the place where we are the YES taker paying the premium.
   - **"Size by conviction" becomes: flat dollar stakes.** CLA-194 found that the top 5% of tickets by stake won 0 of 15.
   - **"Hold to settlement" becomes: keep cash-out locked off.**
   - **"Probe, then maker cascade" becomes: score fills on the mid, never on the fill price.** In CLA-194, filled maker legs hit 1.8 pp under the ask but equal to the last mid.
3. **New check 1: the Swisstony sportsbook gap does not work as a veto.** On 2,884 tight NBA prop legs at mid 0.85–0.985 (Dec 16–25), the quarter of legs where the book was most below the Kalshi mid, ranked within date × side × price-band cells, hit +0.4 ± 1.2 pp against the mid. A fixed gap of 3 pp or more hit −0.4 ± 1.0 (n 1,086). Neither is a veto (§2.1).
4. **New check 2: a book-agreement lead exists on YES floors only, and it is look-ahead.** The quarter of legs where the book was most above the mid hit +4.4 ± 0.9 pp. Two things limit this:
   - **Timing.** The pooled split is zero in the bin where the book price is closest in time to the Kalshi quote (≤ 30 min: top +3.3, bottom +3.2). On NO legs the split also changes sign between lag bins.
   - **Side.** On YES legs alone the top quarter beats the bottom quarter in every lag bin (+4.9, +6.9 and +2.2 pp; pooled about +4.8, z ≈ 2.2). On the frozen Dec 26 slate the YES split held: top 28 of 30 (+4.5 against the mid) against bottom 26 of 31 (−6.2), z ≈ 1.2.

   The book price is a close snapshot taken 0.4–3 h after the Kalshi quote, so this is shadow-only until an as-of alt-prop snapshot exists at placement time (§2.1, F1).
5. **New check 3: 88M's mid-price band does not carry over.** Tracked NBA legs at 50–70c are calibrated against the ask (0.0 pp, n 913), but the sign flips between halves (+2.1 / −1.7). The most efficient band for building a multiplier is 85–90c, with realised κ = 1.05 and +0.6 pp against the ask in both halves (n 2,589). At 95–98c κ falls to 0.74 (§2.2).
6. **Worked arithmetic (§5).** The ladders lose money in expectation whatever the legs, but bad legs make it much worse.
   - A rule-compliant 250x ticket at $2.50 needs about 63 legs at fair prices. It wins 0.133% of the time and is worth −$1.67 in expectation.
   - Swapping its ten 97c `*PROT` floors for 93.5c ones, at their measured −7.9 pp gap, cuts P(win) to 0.053% (−$2.17).
   - On Dabble, three "model beats market" legs cut P(16 of 16) from 24.8% to 10.0%.
7. **Multiple-testing ledger for this brief: 21 new looks, 0 promotions (§9).** The brief adds one forward test (F1) that could promote a YES tie-breaker if an as-of book snapshot reaches t ≥ 3.0.

## 1. Scope, inputs and prior verdicts

### 1.1 Safety and scope

- **Read only:** extracts that earlier briefs saved in `research/claude_architect/reports/`, the gap-audit file, sibling reports and memory notes. No `master.db`, `pm.db`, `snapshots.db`, other SQLite file, `-wal`/`-shm` file or the `:8787` app was opened. `data/` was not scanned.
- **Sports:** the rules cover the core six only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). The executed checks are:
  - the sportsbook-gap and band checks on NBA, the only sport with a jq-readable sportsbook prop table (CLA-284 / CLA-285);
  - the placed-leg band table on NBA, NFL, NHL, NCAAF and MLB, with NCAAB excluded because it is banned on live tickets.

  The 88M wallet itself trades tennis and soccer, which are out of scope. Only its mechanics are translated here.
- **Written:** this report and `research/claude_architect/reports/CLA-383_scripts/README.md` (programs P1–P9, check values and traps).
- **Tools:** `python3` was refused in this session, so every pass is a single-line `jq` program. The Python in §6 is a specification and was not executed.

### 1.2 What earlier briefs established (not re-derived here)

| Trader rule | Best walk-forward result | Source | Verdict |
|---|---|---|---|
| R1 entry band 50–70c (88M) | Tracked legs at 50–60c ran −1.1 pp against the ask, and 60–70c ran −0.2 (n 2,513). The sign flips by sport and window. | CLA-194, CLA-195 | Reject |
| R2 exclude under 30c (88M) | Takers lose 5–66% of stake under 30c, but there is no bias against the mid (YES at 3–7c won 4.69% against a 4.72c mid). Only 12 of 7,670 placed legs were asked under 30c. | CLA-195 | Already true of our legs; restate as the 85c floor |
| R3 book − Kalshi ≥ 3 pp (Swisstony), game lines | On NCAAB, 402 legs fired, and they hit 2.8–4.2 pp under the ask. The Kalshi mid beats the DraftKings close on moneyline and spread. | CLA-195 | Reject |
| R3 on player props | A walk-forward calibrated book ties or loses to the mid (Brier +0.00031 ± 0.00040, n 3,842). The 90c+ buy bucket was +1.2 ± 6.6 (n 30). | CLA-285 | Reject |
| R3b NCAAB tail totals, keep when book ≥ ask | With the close: 148 of 149. With the open (as-of): −0.1 ± 2.3 pp. | CLA-285 | Closed (look-ahead) |
| R3c `*PROT` YES 90–96c, keep when book close ≥ ask | In-sample split +13.8 pp; Dec 26 forward +6.6 pp. The book close is about 3 h after placement. | CLA-285 | Shadow lead |
| R4 NO over YES (Becker tilt) at 90c+ | A side offset loses to the mid in NBA, NCAAB and NHL. NO-only top-16 adds two misses. | CLA-195 | Reject |
| R5 conviction stakes | Dollar-weighted and equal-weighted hit rate are both 91.5% at 90c+. The top 5% of tickets by stake won 0 of 15. | CLA-194, CLA-195 | Reject; flat dollars |
| R6 probe, then maker | Shadow maker fill at 90c+: filled legs hit 91.4% against 93.2% unfilled (−1.84 ± 0.76). Against the last mid the two are equal. | CLA-194 | Execution only; never evidence about a leg |
| Stale-quote edge (88M) | Quote staleness is null against the mid (CLA-182/209/272). Placing early is safe (CLA-373). | CLA-182, CLA-373 | No freshness gate beyond the width gate |

## 2. New walk-forward checks in this brief

### 2.1 Swisstony gap on NBA props, as a veto and as a tie-breaker (P1–P5)

**Panel.** From `CLA-285_scripts/legs_book_nba.jsonl`: tracked Kalshi NBA prop legs with width ≤ 5.5c, mid 0.85–0.985, a sportsbook close price for our side (`pc`), and no player-name collision. That gives 2,901 legs (860 YES, 2,041 NO) on 7 slates, Dec 16–25. The book close is stamped a median 0.88 h after the last Kalshi quote (p10 0.37 h, p90 2.97 h). The open snapshot holds only main lines, so just one leg at mid ≥ 0.85 has a price that predates the quote. **Every number in this section is therefore look-ahead to some degree.** Table 2 bins by how much.

**Feature.** `g = pc − mid`. The book posts one-sided alt Overs at 90c+, which understate our side (CLA-285). So legs are ranked within cells (slate date × side × mid band 0.85–0.90 / 0.90–0.95 / 0.95–0.985, at least 8 legs) instead of using a fixed threshold. Bottom quarter means `g ≤ q1`, top quarter means `g ≥ q3`, and nothing is fitted. Values are hit − mid in pp with a slate-date cluster SE.

**Table 1 — Pooled split (P2)**

| Group | n | Mid | Hit | Hit − mid | Dec 16–20 | Dec 21–25 |
|---|---|---|---|---|---|---|
| Bottom quarter (book least favourable) | 749 | 90.7 | 91.1 | +0.4 ± 1.2 | +1.8 | −0.9 |
| Middle half | 1,397 | 90.6 | 90.3 | −0.2 ± 0.8 | | |
| Top quarter (book most favourable) | 738 | 90.3 | 94.7 | +4.4 ± 0.9 | +5.0 | +3.8 |
| Fixed: book 3+ pp under mid | 1,086 | 90.8 | 90.4 | −0.4 ± 1.0 | | |
| Fixed: book 6+ pp under mid | 30 | 89.9 | 93.3 | +3.4 ± 4.6 | | |
| Fixed: book at or above mid | 53 | 87.8 | 96.2 | +8.4 ± 2.8 | | |

**Table 2 — Split by lag from the Kalshi quote to the book snapshot (P3, P4)**

| Lag | All sides: top / bottom | YES only: top / bottom (n) |
|---|---|---|
| ≤ 30 min | +3.3 / +3.2 | +9.3 / +4.4 (52 / 54) |
| 30–60 min | +5.0 / −1.3 | +7.1 / +0.2 (95 / 101) |
| 1–2 h | +1.7 / +3.6 | +4.5 / +2.3 (78 / 80, all > 1 h) |
| > 2 h | +4.3 / +0.8 | |

**Table 3 — Frozen forward slate, Dec 26 (P5; cells side × band, no lag data)**

| Group | n | Mid | Hit | Hit − mid |
|---|---|---|---|---|
| YES top quarter | 30 | 88.8 | 93.3 | +4.5 |
| YES middle half | 55 | 89.3 | 81.8 | −7.5 |
| YES bottom quarter | 31 | 90.1 | 83.9 | −6.2 |
| NO top quarter | 77 | 90.8 | 93.5 | +2.7 |
| NO bottom quarter | 76 | 91.2 | 94.7 | +3.5 |

**Reading.**

- **As a veto, the gap fails.** The least-favourable quarter hits at or above the mid in pooled data and in the shortest-lag bin. Its sign flips between halves, and it is above the mid on Dec 26 NO legs. Nothing approaches the CLA-280 veto bar (|pp| ≥ 3, t ≤ −3, n ≥ 150, same sign in both halves).
- **As a tie-breaker on all legs, the gap fails the timing test.** If the split were real information available at quote time, it would not vanish in the ≤ 30 min bin and reverse at 1–2 h. The 30–60 min bin carries the pooled result, and that is the window in which NBA starting lineups are announced. The close has seen them; the Kalshi quote has not.
- **On YES floors the split keeps its sign in every lag bin and on the forward slate.** That matches CLA-285's `*PROT` split (in-sample +13.8, forward +6.6). The combined evidence is about z ≈ 2.2 in-sample and z ≈ 1.2 forward, all of it look-ahead. **Shadow field only** (§4.6, F1).
- **Production consequence: none today.** The YES legs this concerns are `*PROT` floors. Rule G2.2 already admits those only at 96c and above, where the open question no longer arises (92 of 92, §2.3).

### 2.2 The 88M entry band, applied to our tracked legs (P6)

Tight tracked NBA legs, Dec 3–25. κ_real = mean ln(ask) / ln(hit rate), the multiplier earned per unit of real miss risk. κ > 1 means the leg returns more multiplier than it costs in misses.

| Mid band | n | Mid | Ask | Hit | Hit − mid | Hit − ask | Halves (hit − mid) | κ_real |
|---|---|---|---|---|---|---|---|---|
| 50–70c | 913 | 64.8 | 65.6 | 65.6 | +0.8 ± 1.7 | 0.0 | +2.8 / −0.9 | 1.01 |
| 70–85c | 5,717 | 77.7 | 78.5 | 77.3 | −0.3 ± 0.5 | −1.2 | −1.1 / +0.4 | 0.95 |
| 85–90c | 2,589 | 87.4 | 88.3 | 88.8 | +1.4 ± 0.6 | +0.6 | +1.3 / +1.5 | 1.05 |
| 90–95c | 2,254 | 92.2 | 93.0 | 92.3 | +0.2 ± 0.5 | −0.7 | −0.4 / +0.7 | 0.91 |
| 95–98c | 765 | 96.1 | 97.1 | 96.1 | 0.0 ± 0.8 | −1.0 | −0.5 / +0.5 | 0.74 |
| 98c+ | 36 | 98.1 | 99.0 | 100 | +1.9 | +1.0 | both 100% | n/a |

By side: YES at 85–90c ran +2.5 ± 1.3 against the mid (n 926) and NO ran +0.8 ± 0.5. At 95–98c, YES ran −1.8 ± 2.4 (n 87).

**Reading.**

- The 88M sweet spot (50–70c) is calibrated for us but not profitable at the ask, and its sign flips between halves. It also breaks the construction order (anchor with high-conviction legs). No rule.
- On tracked legs, **85–90c is the best band for multiplier per miss.** κ is 1.05, with the same sign in both halves. This repeats CLA-357 (85–94c efficiency about 0) and CLA-361 (κ 0.96 at 85–95c against 0.31 at 98c+). At 95c+ each leg buys little multiplier for its miss risk; that is the CLA-363 basis for vetoing 98c+ (e −1.08).
- These are tracked legs, mostly NO ceilings, which are banned on tickets. The bands transfer to line legs and boosters. For `*PROT` YES, §2.3 overrides them.

### 2.3 Placed legs by class, side and band: Becker's YES-taker premium (P7)

Settled placed contracts, Dec 1–26, NBA/NFL/NHL/NCAAF/MLB (NCAAB excluded). Values are hit − ask in pp with a date-cluster SE. Cells have n ≥ 30.

| Class / side | <85c | 85–90c | 90–93c | 93–96c | 96–98c | 98c+ |
|---|---|---|---|---|---|---|
| `*PROT` YES | −9.2 ± 1.9 (192) | −3.0 ± 1.3 (206) | −7.0 ± 1.6 (165) | −7.9 ± 2.0 (121) | +3.6, 44/44 | +1.5, 48/48 |
| Line YES | −1.8 ± 2.2 (67) | +1.9 ± 4.8 (37) | | | | |
| Line NO | −1.7 ± 3.8 (122) | +1.7 ± 3.7 (99) | +8.9, 39/39 | −3.2 ± 4.5 (31) | | |
| Standard prop YES (banned since Dec 25) | −0.8 (304) | −0.6 (241) | −1.0 (199) | −3.5 ± 1.7 (102) | | |
| Prop NO ceilings (banned) | +0.7 (558) | +1.2 (760) | +1.1 (576) | −0.4 (450) | −5.0 ± 2.7 (70) | 74/74 |

All `*PROT` rows fall on or after Dec 15, so they have no first-half cell.

**Reading.**

- **The YES-taker premium is real for us in one place: protected YES floors under 96c.** Every band from under 85c to 96c is 3–9 pp under the ask. That is the measured cost of being the YES taker on a market whose ask already holds the protection premium, and it matches CLA-358/359/369 (forward z −2.8). At 96c+ the class went 92 of 92.
- Line legs under 85c are 1.7–1.8 pp under the ask, which is consistent with CLA-359's −4.0. The 88M "cheap prices lose" rule therefore becomes a ladder floor of 85c on line legs.
- NO prop ceilings were calibrated filler, but they are banned under the standing order ("No player NO ceiling traps"). No rule here re-admits them.

## 3. Translation: each trader rule as a leg-selection rule

| # | Trader rule | What it becomes for us | Kind | Evidence |
|---|---|---|---|---|
| T1 | Trade only 50–70c (88M) | Ladder legs asked 85–96c (line legs, boosters) or 96–98c (`*PROT` YES). Nothing under 85c. | Gate (already standing) | §2.2, §2.3; CLA-357/361/363 |
| T2 | Avoid under 30c (88M) | No YES breakout rungs on ladders. Right tails are priced fair (CLA-378), so there is no gain to chase. | Gate | CLA-195, CLA-378 |
| T3 | Book − market ≥ 3 pp (Swisstony) | Never an admission or veto. Log the YES within-cell book rank as a shadow field. | Shadow | §2.1; CLA-194/195/285 |
| T4 | Maker against YES takers (Becker) | `*PROT` YES only at an ask of 96c or more. Use the mid, not the ask, as the leg probability. No side tilt. | Gate + probability rule | §2.3; CLA-103/195/369 |
| T5 | Conviction sizing | Flat dollars per ticket at Blaine's requested stake. No scaling by edge or by model confidence. | Gate | CLA-194/195 |
| T6 | Probe, then maker cascade | Execution only. A fill price is never evidence about a leg; score every leg on its pre-placement mid. | Audit rule | CLA-194 |
| T7 | Hold to settlement | Cash-out stays locked off. Never create `LIVE_ENABLED`. | Standing | Runbook |
| T8 | Stale-quote edge | Admit only on a tight two-sided quote (width ≤ 5c; anchors ≤ 2c). There is no separate staleness gate. | Gate | CLA-182/363/373 |

## 4. The rule set

Rules are applied in this order. **G** marks a hard gate: if it fails, the leg or ticket is rejected. **S** marks a shadow or display field. Thresholds labelled "convention" are untested defaults.

### 4.1 G0 — Standing-order gates

| Id | Rule |
|---|---|
| G0.1 | Sport in {NBA, NFL, NHL, NCAAB, NCAAF, MLB}. NCAAB never appears on a live Kalshi ticket unless Blaine changes the exclusion. No soccer, tennis, UFC or other sports. |
| G0.2 | Protected Picks is enabled on every Kalshi parlay. |
| G0.3 | Every YES player prop is a `*PROT` market designated as protected. |
| G0.4 | No player NO ceiling legs (NO on a player "X+" rung). |
| G0.5 | If the safer rung of a player is at its exposure cap, switch to a different player. Never take a tighter rung of the same player. |
| G0.6 | Dabble slips have exactly 16 legs. |
| G0.7 | Stakes are in dollars and passed explicitly with `--stake`. Never use `--skip-audit`. Stakes are flat (T5). |
| G0.8 | Pregame build after the injury check. NHL legs are finalised after goalie confirmation (about 2:30 PM PT on Dabble slates). |

### 4.2 G1 — Leg probability (T4)

- `p_leg = mid = (bid + ask)/2` on the side we buy, with width `ask − bid ≤ 0.05`. Anchors (`*PROT` YES floors) need width ≤ 0.02.
- The model probability, the sportsbook number and the ask are never the leg probability. Shrink with `min(model, mid)` only for display (CLA-184).
- Rank admitted legs by `κ = ln(ask)/ln(mid)` (CLA-356/361). Higher κ means less multiplier wasted per unit of miss risk.

### 4.3 G2 — Admission bands (T1, T2, T4)

| Id | Leg class | Admit when | Veto |
|---|---|---|---|
| G2.1 | Winning-side line leg (moneyline, spread, team total) | 0.85 ≤ ask < 0.96 | ask < 0.85 (§2.3, CLA-359 −4.0); 98c+ (CLA-363 e −1.08) |
| G2.2 | `*PROT` YES player floor | 0.96 ≤ ask < 0.985 and width ≤ 0.02 | ask < 0.96 (§2.3: −3.0 to −9.2 pp; CLA-359 forward z −2.8) |
| G2.3 | Extreme tail-total or alt-spread booster (NO Over / NO Under on the far rung) | 0.85 ≤ ask ≤ 0.96, and the rung is at least as far from the line as the sport's tail rule (NHL total ≥ 9.5 with goalies confirmed; NBA close + 20.5; NFL wind ≥ 15 mph for unders) | Any game-total YES leg (CLA-363 lead −5 pp); any booster in a game that has another leg on the ticket |
| G2.4 | YES breakout rung (ask < 0.85) | Never on a ladder | Always (T2) |
| G2.5 | Any leg | | Width > 0.05 (CLA-363: 77.4% against 91.4c) |

### 4.4 G3 — Exposure caps and independence

| Id | Rule | Evidence |
|---|---|---|
| G3.1 | One leg per entity per ticket. Entity = game + player code, or game + series with PROT removed. | Same-entity ρ 0.166; double misses 27 against 7.1 expected (CLA-362) |
| G3.2 | At most 3 legs per game per ticket. | Capacity (CLA-363) and RFQ price (CLA-372: game share > 25% costs 0.43 log in fill). Accuracy co-miss fails by half. |
| G3.3 | At most one booster per game, and no other leg from a booster's game. | Booster independence (CLA-364/378) |
| G3.4 | Never pair moneyline with spread, or spread with team total, from the same game on one ticket. | ρ 0.39 / 0.22 (CLA-359) |
| G3.5 | Within one wave of tickets, an entity appears on at most half of the tickets (convention). Use a distinct `--label` per wave. | Wave duplicate exposure (CLA-293); untested threshold |
| G3.6 | Cross-game legs are treated as independent. | Cross-game ρ 0.000 (CLA-362) |

### 4.5 G4 — Ladder fill and efficiency

- Fill each rung with admitted legs in descending κ order until `Σ −ln(ask) ≥ ln F(M)`, where F comes from the CLA-369 RFQ map (100→140, 250→400, 500→1,000, 1,000→3,000).
- Expected misses ≈ `Σ (1 − mid)`. Reject a ticket whose drag `ē = Σ ln(mid/ask) / ln M` is below −0.14 (CLA-357).
- If the slate's admitted legs cannot reach F under G3.2 without breaking a gate, do not place that rung. Report it as "capacity short". 500x and 1,000x often fit on no slate (CLA-363 Table 7).

### 4.6 S — Shadow fields from this topic (logged, never decisive)

| Field | Definition | Purpose |
|---|---|---|
| `bk_p` | Median devigged sportsbook probability for our side at placement time. Power devig when two-sided; one-sided alt-Over implied / 1.07 otherwise. | F1 |
| `bk_snap_lag_s` | Seconds from book snapshot to Kalshi quote (negative = book earlier) | Look-ahead control |
| `bk_gap` | `bk_p − mid` | Display |
| `bk_rank_q` | Quartile of `bk_gap` within slate × side × mid band (0.85–0.90 / 0.90–0.95 / 0.95–0.985), cells of at least 6 | F1 tie-breaker candidate (YES only) |
| `taker_side_premium` | `ask − mid` | Audit of what we paid as taker |
| `band` | Ask band label used in G2 | Audit |

### 4.7 Dabble 16-leg rules

| Id | Rule | Evidence |
|---|---|---|
| D1 | Exactly 16 legs. | Standing |
| D2 | Leg probability = two-sided sharp no-vig (power devig). Rank by it. | CLA-369; CLA-356 D1 calibrated |
| D3 | Admit at no-vig ≥ 0.80. | No-vig 80%+ legs hit 91.9% (99 legs, CLA-195) |
| D4 | Veto any leg where our model or builder is 3+ pp above the no-vig price ("model beats market"). | 47.4% against 65.3% (38 legs, CLA-195); 51.2% against 71.5% (86 legs, CLA-194) |
| D5 | One leg per player; at most 2 legs per game. Flag NHL opposing-team pairs from one game. | Same-player ρ 0.384; NHL opponents 0.144 lead (CLA-362) |
| D6 | No Dabble price-gap ("Swisstony") rule. Sharp and Dabble prices coexist on only 62 legs, so it is untestable. | CLA-195 |
| D7 | NHL legs finalised after about 2:30 PM PT goalie reports. Goalie status is a confirmation trigger only. | Standing; CLA-378 |

### 4.8 Pre-bet audit and post-mortem

- **Pre-bet** (immutable snapshot per ticket): each leg's ticker, side, bid, ask, mid, width, band, κ, entity, game, class, `*PROT` flag, the shadow fields in §4.6, and the gate verdicts G0–G4 with the first failing rule id. The ticket total is `Σ −ln ask`, `Σ(1 − mid)`, ē and F(M). A ticket with any G failure is not placed. The audit returns BLOCK and gives the rule id.
- **Post-mortem** (after settlement): each leg's result scored against its pre-bet mid, never against a fill price (T6). Misses are attributed by class, band and entity block. Do not count cash-outs as wins (legs_all ledger trap). Append the shadow fields with the result to the F1 forward log.

## 5. Worked examples

All legs priced at mid = ask − 0.009 (CLA-103/280), stake $2.50 (P8).

**Example A — 100x rung (posted M = 100, fair F = 140, need Σ −ln ask ≥ 4.942).**

| Legs | Class | Ask | κ |
|---|---|---|---|
| 8 | `*PROT` YES star floors (8 players, 8 games) | 0.97 | 0.766 |
| 30 | Winning-side moneyline / spread | 0.90 | 0.913 |
| 4 | NHL NO Over 9.5 boosters, goalies confirmed, 4 games with no other leg | 0.92 | 0.895 |
| 10 | Winning-side spread | 0.87 | 0.931 |

Σ −ln ask = 5.131 over 52 legs, with 5.33 expected misses. P(win) is 0.352% and EV is −$1.62. The build is admissible: no game holds more than 3 legs and every booster game is otherwise empty, so it needs about 20+ games.

**Example B — 250x rung (F = 400, need 5.991).** 10 `*PROT` at 97c, 40 line legs at 90c, 6 boosters at 92c and 7 line legs at 87c: 63 legs, 6.26 expected misses, P(win) 0.133%, EV −$1.67.

- **Breaking G2.2:** replace the ten 97c `*PROT` legs with 93.5c ones at their measured gap (hit = ask − 0.079, §2.3). P(win) falls to 0.053% (EV −$2.17) and expected misses rise to 7.09. This is the single largest avoidable leak.
- **Breaking T1** (88M-style cheap legs): 24 line legs at 78c. If they hit at mid (h = 0.012, tracked NBA), P(win) would be 0.177%, better than Example B, because fewer legs compound less spread. At the placed-leg gap (h ≈ 0.04, CLA-359) it falls to about 0.073%. The standing anchor order and the placed evidence decide this, so G2.1 keeps the 85c floor. Measuring placed 80–85c line legs forward is F3.

**Example C — 500x (F = 1,000).** 12 / 46 / 8 / 7 legs as in B. 73 legs, P(win) 0.051%, EV −$1.86. It is just short of F (Σ 6.854 against 6.908), so the builder adds one 87c line leg or reports "capacity short".

**Example D — 1,000x (F = 3,000).** 84 legs, 8.46 expected misses, P(win) 0.013%, EV −$2.18. It needs about 28+ games at 3 per game, so it fits on few slates.

**Example E — switch player, not rung (G0.5).** Player X's 25+ points `*PROT` YES at 97c is at its wave cap (G3.5). His 30+ rung at 88c fails G2.2 anyway, and even at 96c+ it would be the same entity, a tighter rung. Switch to player Y's 20+ `*PROT` at 96.5c in a different game.

**Example F — a Swisstony signal.** An NBA 6+ rebounds NO leg at mid 0.91. The book alt-Over implies our side is 6 pp lower, at 0.85. Under the rules nothing happens: the leg is a player NO ceiling (G0.4) and is banned regardless, and as a veto the book gap fails (§2.1). The fields go into the shadow log only.

**Example G — Dabble 16.** Sixteen legs with no-vig 0.88–0.95 give P(16 of 16) = 24.8%, P(≤ 1 miss) = 61.1% and 1.33 expected misses (P9). Replace three of them with "model beats market" legs at their realised 65.3% (D4) and those fall to 10.0%, 36.7% and 2.02.

## 6. Prototype (Python specification, not executed)

```python
"""cla383_top_trader_rules.py: leg gates and shadow fields for Kalshi ladders and Dabble 16.
Spec only (python3 refused in the runner). Thresholds mirror report section 4."""
import math
from collections import Counter, defaultdict

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
RFQ_FAIR = {100: 140, 250: 400, 500: 1000, 1000: 3000}

def leg_class(leg):
    s = leg["series"].upper()
    if "PROT" in s and leg["side"] == "yes":
        return "prot_yes"
    if leg.get("booster"):
        return "booster"
    if any(k in s for k in ("GAME", "SPREAD", "TEAMTOTAL", "ML")):
        return "line"
    if leg["side"] == "no" and leg.get("player"):
        return "player_no_ceiling"
    if leg["side"] == "yes" and leg.get("player"):
        return "unprotected_player_yes"
    return "other"

def gate_leg(leg):
    """Return (ok, rule_id). leg: sport, series, side, bid, ask, player, game, booster, rung_far_ok."""
    if leg["sport"] not in CORE: return False, "G0.1"
    if leg["sport"] == "ncaab": return False, "G0.1-ncaab"
    c = leg_class(leg)
    if c == "unprotected_player_yes": return False, "G0.3"
    if c == "player_no_ceiling": return False, "G0.4"
    a, b = leg["ask"], leg["bid"]
    if a is None or b is None: return False, "G1-noquote"
    w = a - b
    if w > 0.05 + 1e-9: return False, "G2.5"
    if c == "prot_yes":
        if w > 0.02 + 1e-9: return False, "G1-anchor-width"
        if a < 0.96: return False, "G2.2"
        if a >= 0.985: return False, "G2.1-98c"
        return True, "ok"
    if c in ("line", "booster"):
        if a < 0.85: return False, "G2.1-floor"
        if c == "line" and a >= 0.96: return False, "G2.1-ceiling"
        if c == "booster" and a > 0.96 + 1e-9: return False, "G2.3-ceiling"
        if c == "booster" and not leg.get("rung_far_ok"): return False, "G2.3"
        if c == "line" and "TOTAL" in leg["series"].upper() and leg["side"] == "yes":
            return False, "G2.3-total-yes"
        return True, "ok"
    return False, "G2.4"

def mid(leg): return (leg["bid"] + leg["ask"]) / 2.0
def kappa(leg): return math.log(leg["ask"]) / math.log(mid(leg))
def entity(leg): return leg["game"] + "|" + (leg.get("player") or leg["series"].upper().replace("PROT", ""))

def build_rung(legs, M):
    """Greedy kappa-ordered fill under G3. Returns (ticket, status)."""
    F = RFQ_FAIR[M]; need = math.log(F)
    adm = [l for l in legs if gate_leg(l)[0]]
    adm.sort(key=kappa, reverse=True)
    per_game, ents, booster_games, used_games = Counter(), set(), set(), set()
    pairs = defaultdict(set)
    t, acc = [], 0.0
    for l in adm:
        g, e, c = l["game"], entity(l), leg_class(l)
        if e in ents: continue                                    # G3.1
        if per_game[g] >= 3: continue                             # G3.2
        if g in booster_games: continue                           # G3.3
        if c == "booster" and g in used_games: continue           # G3.3
        kind = l.get("line_kind")                                 # ml / spread / team_total
        if kind and ({"ml", "spread"} <= (pairs[g] | {kind}) or {"spread", "team_total"} <= (pairs[g] | {kind})):
            continue                                              # G3.4
        t.append(l); ents.add(e); per_game[g] += 1; used_games.add(g)
        if c == "booster": booster_games.add(g)
        if kind: pairs[g].add(kind)
        acc += -math.log(l["ask"])
        if acc >= need: break
    if acc < need: return t, "capacity_short"
    drag = sum(math.log(mid(l) / l["ask"]) for l in t) / math.log(M)
    if drag < -0.14: return t, "drag_block"                       # G4
    return t, "ok"

def shadow_fields(leg, cell_gaps):
    """S fields; cell_gaps = sorted list of bk_gap for the leg's slate x side x band cell."""
    m = mid(leg); bk = leg.get("bk_p")
    out = {"mid": m, "kappa": kappa(leg), "taker_side_premium": leg["ask"] - m,
           "bk_p": bk, "bk_gap": None if bk is None else bk - m,
           "bk_snap_lag_s": leg.get("bk_snap_lag_s"), "bk_rank_q": None}
    if bk is not None and len(cell_gaps) >= 6:
        n = len(cell_gaps); q1, q3 = cell_gaps[n // 4], cell_gaps[(3 * n) // 4]
        g = bk - m
        out["bk_rank_q"] = 1 if g <= q1 else (4 if g >= q3 else 2)
    return out

def dabble16(cands, model_p):
    """cands: dicts with novig_p, player, game, sport. Returns 16 legs or raises."""
    ok = [c for c in cands if c["sport"] in CORE and c["novig_p"] >= 0.80
          and not (model_p.get(c["id"], 0) - c["novig_p"] >= 0.03)]   # D3, D4
    ok.sort(key=lambda c: c["novig_p"], reverse=True)
    out, players, games = [], set(), Counter()
    for c in ok:
        if c["player"] in players or games[c["game"]] >= 2: continue  # D5
        out.append(c); players.add(c["player"]); games[c["game"]] += 1
        if len(out) == 16: return out
    raise ValueError("fewer than 16 admissible Dabble legs; do not pad (D1)")
```

Notes for an implementer:

- `gate_leg` returns the first failing rule id, so the pre-bet audit can show it.
- `build_rung` never moves a capped player to a tighter rung. A second rung of the same player is the same entity, so G3.1 skips it and the loop goes on to another player (G0.5).
- The `pairs` check is written for clarity, not speed.

## 7. Shadow-output schema

One JSON line per candidate leg per build, appended to `research/claude_architect/reports/CLA-383_scripts/shadow/<slate>.jsonl` (research location; production would choose its own path).

| Field | Type | Meaning |
|---|---|---|
| `ts_build` | ISO-8601 PT | Build time |
| `slate` | YYYY-MM-DD | Slate date |
| `ticker`, `side` | str | Kalshi market and side |
| `sport`, `cls`, `series` | str | Sport, class from `leg_class`, series |
| `game`, `entity` | str | Game code; entity key from G3.1 |
| `bid`, `ask`, `mid`, `width` | float | Pre-placement quote |
| `band` | str | `lt85`, `85_90`, `90_93`, `93_96`, `96_98`, `98p` |
| `kappa` | float | ln(ask)/ln(mid) |
| `gate_ok`, `gate_rule` | bool, str | First failing gate, or `ok` |
| `bk_p`, `bk_gap`, `bk_snap_lag_s`, `bk_rank_q`, `bk_books` | float/int | §4.6 fields; `bk_books` = number of books in the median |
| `taker_side_premium` | float | ask − mid |
| `on_ticket`, `ticket_label`, `rung` | bool, str, int | Whether a ticket used it |
| `result` | 0/1/null | Filled after settlement only |

Ticket line: `ticket_label`, `rung`, `F`, `n_legs`, `sum_neg_ln_ask`, `exp_miss`, `drag_e`, `status` (`ok`, `capacity_short`, `drag_block`, `audit_block:<rule>`), `stake_usd`.

## 8. Forward tests and promotion criteria

Every test is pre-registered here, before any Dec 27+ result is opened, and every version tried counts in the ledger. Promotion requires a forward t ≥ 3.0 on data after the registration date, the same sign in each forward half, and Blaine's explicit approval. One untouched holdout of the last 25% of forward slates is kept and scored only once.

| Id | Hypothesis | Population | Statistic | Promote if |
|---|---|---|---|---|
| F1 | Among admitted YES legs (`*PROT` 96c+; separately `*PROT` 93–96c as a re-admission test), `bk_rank_q = 4` hits more than `bk_rank_q = 1`, **using a book snapshot taken at or before the Kalshi quote** (`bk_snap_lag_s ≤ 0`) | NBA first (NHL once joined); ≥ 300 legs per arm | Top − bottom hit − mid, date-cluster SE | t ≥ 3.0, both halves positive, and ≥ +2 pp in the ≤ 30 min lag bin. The re-admission version also needs the kept 93–96c legs at or above their ask. |
| F2 | The book gap is not a veto | Same | Bottom quarter hit − mid | Never promoted as a veto unless t ≤ −3.0 with n ≥ 150 |
| F3 | Placed line legs at 80–85c hit at mid − 1.2 or better | NBA/NFL/NHL/MLB/NCAAF line legs, tracked (not placed) | Hit − ask | Only relaxes G2.1 if hit − ask ≥ −1.2 with t ≥ 3 against −4.0 |
| F4 | `*PROT` YES 96–98c keeps hitting at or above the ask | Placed | Hit − ask | Keeps G2.2; demote to 97c if it falls below the ask with t ≤ −2 |

## 9. Multiple-testing ledger for this brief

| # | Look | Result | Promoted |
|---|---|---|---|
| 1–2 | Book-gap quartile split, all lags and ≤ 1 h (P2) | Top +4.4 / +4.6; bottom +0.4 / +0.4 | No (look-ahead) |
| 3–5 | Fixed book-gap thresholds −3, −6, ≥ 0 (P2) | −0.4, +3.4, +8.4 (n 1,086 / 30 / 53) | No |
| 6–9 | Split by four lag bins (P3) | Top − bottom +0.1, +6.3, −1.9, +3.5 | No |
| 10–12 | YES-only split by three lag bins (P4) | +4.9, +6.9, +2.2 | No (shadow F1) |
| 13–14 | Dec 26 frozen split, YES and NO (P5) | YES +10.7 (z ≈ 1.2); NO −0.8 | No |
| 15–20 | Six tracked price bands (P6) | 85–90c +1.4 against the mid, both halves | No (confirms CLA-357/361) |
| 21 | Placed class × side × band (P7) | `*PROT` YES < 96c −3.0 to −9.2 | No (confirms CLA-359/369 gate) |

21 looks, 0 promotions. Earlier ledgers on this topic: CLA-195 (13 programs, 0 promotions), CLA-194 (0), CLA-285 (0, one shadow lead).

## 10. Limits

- Every sportsbook number for 85c+ legs is a close snapshot taken after the Kalshi quote. The lag bins show the direction of the bias but cannot remove it.
- The book table covers NBA props only, on 7 tracked slates (Dec 16–25) plus Dec 26. NHL book props exist (CLA-284 NHL twin) but are not joined to Kalshi legs.
- The placed-leg band table pools NFL, NHL, NCAAF and MLB with NBA. `*PROT` cells come from Dec 15–26 only.
- The worked examples assume independent legs at mid = ask − 0.009 and the CLA-369 RFQ map. Real RFQ quotes vary (CLA-362: median credit 0.78 / 0.60 / 0.47 / 0.48 by rung).
- G3.5 (the wave cap at half the tickets) is a convention, not a measured threshold.
