# CLA-377 — Leg-selection rules: "Top gaps we are NOT doing yet (prioritized)"

**Worker:** Claude Architect, Worker 8 · **Session:** 2026-12-27, 20:37 PST onward · **Status:** research and shadow only. Nothing is wired. Shadow stake is $0. The Dec 27 12:36 PM PT hold (research only) applies to every rule below.

**Topic source:** the section of that name in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 21–58: thirteen numbered ideas, the simulation note, and the reverse-engineered trader notes).
**Predecessors:** CLA-189 tested the thirteen ideas walk-forward (Dec 3–25). CLA-279 built four of them as a shadow prototype and scored them on Dec 26. **This brief turns the list into leg-selection rules.** Each rule is an inclusion threshold, a veto, an exposure cap or an independence requirement, applied to Kalshi protected combos (100x, 250x, 500x, 1000x) and Dabble 16-leg slips. Where the earlier work left a rule-relevant question open, I ran new walk-forward checks on data up to Dec 26.

---

## 0. Summary

**Verdict.** None of the thirteen external ideas earns a place as a leg **inclusion** rule. Every one either ties the leg's own mid or loses to it. The gap list does three useful things:

1. It **confirms and sharpens three vetoes we already have**:
   - fair price is the last mid;
   - worst acceptable ask is bid + 5c;
   - `*PROT` YES floors only at 96c or above.
2. It supplies **four shadow flags**: the last-10 swap, NHL backup-goalie team tails, the sharp-book gap and protected short history.
3. Combined with the existing vetoes, it shows a **capacity limit** that decides which ladder rungs can be built at all.

**New measurements in this brief** (Dec 21–26 placed legs and the Dec 27 morning pool; prices only, no Dec 27+ result was opened):

| # | Finding | Numbers | Rule consequence |
|---|---|---|---|
| N1 | The last-10 light does **not** rescue `*PROT` YES floors under 96c | 85–95c pooled: green −3.8 ± 2.8 pp against the ask (147 legs), not green −4.3 ± 2.2 (257). The 90–92c and 93–95c sub-bands give opposite orderings | Keep V2 (`*PROT` YES < 96c veto). No re-admission by light |
| N2 | `*PROT` YES at 96c+ went **79 of 79** on Dec 21–26 | Mean ask 97.6c. P(0 misses at the asks) = 0.14 | Keep 96c+ protected floors as the only admitted protected YES legs |
| N3 | `*PROT` floors under 96c drag at **hit ≈ ask^1.58** | 429 legs, 85.1% against 90.3c, −5.2 ± 1.9 pp | A 93c protected floor is worth about 89c, not 93c |
| N4 | Short history (under 10 prior games) is a protected-floor problem only | `*PROT` < 96c: 25 legs at 68% (−22 ± 13). Standard tracked 5–9 games: −7.1 ± 4.1 (98 legs). Placed standard 5–9 games: +5.6 (43). Tracked 1–4 games: −0.2 (30) | Shadow flag only (G11-S) |
| N5 | **Capacity binds.** Compliant legs on the Dec 27 8:53 AM pool supply at most ln 6.08 (437x fair) at ≤ 3 legs per game | 1 per game: 27x. 2 per game: 173x. 3 per game: 437x. All compliant legs: 766x | Only the **100x** rung (fair ≈ 140x) is buildable with room to swap players. 250x leaves no margin. 500x and 1000x are not buildable without breaking a veto |
| N6 | The sharp-book discount pocket is thin | 4 of 100 legs with a sharp probability had sharp ≥ ask + 3c (all spread NO). 18 of 100 had sharp ≤ ask − 3c | Shadow tie-break and premium veto lead only (GS) |

**Prioritised rule list.** Ranked by impact on winning each leg (details in section 5):

| Rank | Rule | Type | Status |
|---|---|---|---|
| 1 | V2: `*PROT` YES only at 96c+. No feature re-admits a sub-96c protected floor | veto | existing rule; N1–N3 reinforce it |
| 2 | L1: ladder capacity check. Build a rung only if compliant capacity ≥ ln(fair) + 0.5. **Never relax a veto to reach a rung** | ticket feasibility | new; design margin untested |
| 3 | I1 / X1: one leg per entity. Switch player at the cap, never a tighter rung | independence and exposure | existing; CLA-362 same-entity double misses 3.8x |
| 4 | V4 / V5: price off the last quote. Width ≤ 5c (worst ask = bid + 5c). Re-quote if older than 10 min | veto | existing width rule; staleness bound is a design value |
| 5 | G2: NHL backup-likely team-goals tail. No veto on game-total boosters | shadow (team tails); no-veto (game totals) | shadow |
| 6 | G11: last-10 red swap on standard legs | shadow | fading (+5.8 → +0.8 → −4.2) |
| 7 | GS: sharp-book gap of ±3c | shadow tie-break / premium-veto lead | forward test registered |
| 8 | G5: ladder inversion (m = 0.5) as fallback price for unquoted rungs and Dabble alt lines | pricing fallback | shadow |
| 9 | G1: per-stat half-lives | model rebuild only | never a selector |
| 10 | G6 / G7 / G3: recency-of-move weighting, maker NO tail, talent-adjusted xG | not selection rules | untested, execution-only and not doing respectively |

**Recommendation.** Promote nothing. Log the four shadow flags and the capacity check beside every candidate ticket, $0 shadow stake. Section 9 lists four forward tests (F1–F4), each with a t ≥ 3.0 bar. Tell Blaine plainly that on a Dec 27-sized slate, compliant legs support a 100x ticket. A 250x ticket uses the whole pool. 500x and 1000x tickets cannot be built without legs the rules veto.

---

## 1. Scope and standing rules

| Rule | How this brief applies it |
|---|---|
| Six core sports only | S1 vetoes anything else. Leg-level evidence is NBA (props) plus the NBA/NFL/NHL/NCAAF game legs in the pool. No soccer, tennis, UFC or other sports were read |
| No NCAAB legs on live Kalshi tickets | S2 vetoes NCAAB on Kalshi. NCAAB stays research-only |
| Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop | S3 vetoes an unprotected YES prop. S4 flags a ticket with Protected Picks off. No rule here removes protection. V2 restricts which protected floors are admitted; it does not unprotect anything |
| Dabble slips are exactly 16 legs | D7: a flagged Dabble leg is replaced, never dropped |
| Safer rung capped → switch player, never a tighter rung | X1 is that rule. Worked example 6.2 |
| Hit probability and calibration over quote EV | Every test compares hit rate with the leg's own price (mid where a bid exists, else ask) and reports Brier and n. No EV ranking is used |
| Dollars | Stakes are in dollars. No stake changes are proposed |
| Research only | No SQLite file, order, RFQ, daemon, production file, git command or web call was used. Dec 27+ results were not opened. The Dec 27 pool was read for prices only |

Terms:

- **Mid:** the average of bid and ask.
- **Tight:** width ≤ 5c.
- **pp:** percentage points.
- **c(leg) = −ln(ask):** the leg's contribution to the ln multiplier.
- **Fair multiplier:** 1 / ∏ask.
- **Posted multiplier:** what the RFQ pays. Per CLA-369, posted 100 / 250 / 500 / 1000 ≈ fair 140 / 400 / 1000 / 3000+.
- **Entity:** game + player for props; game + market family + team for game legs (CLA-362).
- **± figures:** standard errors, clustered by player-slate for placed legs and by slate for tracked legs, unless marked otherwise.

---

## 2. What the gap list is, and what is already known

Each item, its status before this brief, and what it means for leg selection. Bold rows are the ones with any leg-level signal.

| Gap (audit #) | Measured before (source) | Leg-selection reading |
|---|---|---|
| 1. Per-stat decay half-lives (DARKO) | Minutes want a 2–3-game half-life (RMSE 6.15 vs 6.44 flat, z −5.9). Rates want 40 games or flat. On 90c+ YES floors the per-stat projection beats a global one (Brier −0.0013, z −3.2) and loses to the mid (+0.0049 floors, +0.0012 ceilings) (CLA-189, CLA-279) | Model-build input. **Never admit a leg because a projection exceeds the mid** |
| **2. NHL starting-goalie probability (MoneyPuck)** | Walk-forward cell model: Brier 0.195–0.202 vs 0.248 base. A No.1-unlikely team allows 5+ goals 17.6% vs 12.2% (z 2.2, repeats by season). Game total 10+: 6.8% vs 6.9%, no move (CLA-189, CLA-279) | No veto on game-total NO Over boosters. Shadow on team-goals NO tails (G2) |
| 3. Shooting-talent-adjusted xG | Not run. As-of xG and goalie features failed on tail totals (CLA-120) | Not doing |
| 4. Team-total anchoring, usage surge (Dimers) | Production forecasts sum to 276 projected minutes per team, not 240. Market team total beats the player sum (RMSE 10.8 vs 11.7). No change on points legs (CLA-189) | Audit telemetry only (A3). Team-level tails were the one component that beat its ask (+4.1 ± 2.3 pp, CLA-364): a lead, not a rule |
| **5. Median-to-mean inversion (Unabated)** | Readings tie on floors. Neither beats a quoted mid. With dispersion m = 0.5 fitted to quotes, the inversion lands 1.67 points from Dec 26 quotes vs 3.86 at production dispersion (CLA-279) | Fallback price for unquoted rungs and Dabble alt lines (G5). Never overrides a tight quote |
| 6. Recency-of-move book weighting | Not tested. Needs a multi-book quote history, held in zstd parquet; the CLA-255 decoder now makes it reachable | No rule. Build item |
| 7. Maker NO against YES-biased flow | NO ceilings vs YES floors at 90–99c: +0.5 ± 0.8 vs mid, sign flips by half. No longshot bias in our NBA tails. Bid-side gap 0.56 pp, no fill data (CLA-189) | **No NO-side preference in selection.** The maker question is execution (C2 step 2), not selection |
| **8. Win-chance-point line move, no-news flag** | After a 3+ point no-news move the last mid is calibrated (NBA+NHL −0.3 ± 1.3 down, +0.7 ± 1.3 up). The first price is wrong by the size of the move (CLA-189) | **Price every leg off its latest quote** (V5). No move-based selector |
| C. Joint player simulation | Same-game overlay did not beat the product of asks (CLA-104). Dependence is per entity: same-entity residual correlation 0.166 vs 0.005 for the rest of the game (CLA-362) | One leg per entity (I1). No game-level correlation haircut |
| 9. Pick card (model vs market, edge, grade) | Display. Model never promotes or demotes against the mid (CLA-369) | Audit display only |
| **10. Fair price + worst acceptable price** | Fair price = mid. Legs 8c+ wide hit 61.5% vs a 95.5c ask (109 legs). The mid is fair up to 7c width (CLA-279) | **V4: width ≤ 5c; worst_ask = bid + 5c** |
| **11. Last-10 traffic light (Outlier)** | Standard tracked legs: red −1.3 ± 1.1 Dec 3–25, all in Dec 3–14 (−3.6), none Dec 15–25 (+0.4), Dec 26 +2.6. Red→green swap +5.8 / +0.8 / −4.2 by period. `*PROT` floors: green −0.2 vs not green −7.6 on Dec 21–25, both about −3 on Dec 26 (CLA-279) | Shadow swap (G11). This brief: no protected re-admission (N1) |
| 12. Copy-bet deep link | Display | None |
| 13. User-selectable devig | Power devig calibrates on live (CLA-188). Tight mid beats every devig arm (CLA-281) | None. Mid is the anchor |
| Swisstony: devigged book vs prediction market, trade at > 3% | Book props lose to the Kalshi mid (CLA-284). Game legs not graded | Shadow tie-break / premium flag (GS). Inventory in N6 |
| 88M: probe-then-maker, 50–70c band, < 30c exclusion | Outside the 85%+ leg universe | None. We never buy < 30c legs |

---

## 3. Data and walk-forward protocol

| Dataset | Rows | Dates | Role |
|---|---|---|---|
| Placed NBA prop legs, Stage A rows (`CLA-279_scripts/out_placed.jsonl`) | unique by leg and slate; protected floors on Dec 21, 22, 23, 25 | Dec 1–25 | protected-floor fitting window |
| Placed legs, Dec 26 (`CLA-279_scripts/out_tl26.jsonl`) | 307 | Dec 26 | first holdout day for protected floors |
| Tracked NBA legs with bid/ask (`out_trk.jsonl`, `out_d26.jsonl`) | 13,215 + 972 | Dec 3–25, Dec 26 | short-history check |
| Dec 27 morning prewarm pool (`data/prewarm_pool/pool_20261227T0853.json`) | 593 legs, 38 games | generated Dec 27 08:53 PT | **prices only**: capacity and sharp-gap inventory; no grading |

Information rule:

- Last-10 shares and `n_prior` come from box rows strictly before the leg's slate (CLA-279 Stage A).
- Prices are the last pre-game quote (tracked) or the placement ask (placed).
- The 96c cut-point and the 85c floor were fixed by CLA-210 / CLA-363 / CLA-369 before this brief. This brief only tests whether a gap feature changes them.

Holdout: Dec 27+ results stay sealed. Every Dec 27 number below is a price, a count or a sum of −ln(ask); none uses an outcome.

Programs P1–P7, with check values, are in `research/claude_architect/reports/CLA-377_scripts/README.md`. All were run inline in `jq`; `python3` is refused in this runner.

---

## 4. New evidence

### 4.1 Protected YES floors: band × last-10 light (P1, P2)

Unique placed `*PROT` YES legs asked 85c+, Dec 21–25 and Dec 26. "Short" means fewer than 10 prior games.

| Window | Band | Light | Legs | Misses | Hit | Ask | Ask² |
|---|---|---|---|---|---|---|---|
| Dec 21–25 | 85–89c | green | 31 | 6 | 80.6% | 87.1c | 75.9 |
| Dec 21–25 | 85–89c | not green | 90 | 12 | 86.7% | 86.8c | 75.3 |
| Dec 21–25 | 90–92c | green | 43 | 2 | 95.3% | 91.2c | 83.1 |
| Dec 21–25 | 90–92c | not green | 63 | 14 | 77.8% | 91.0c | 82.9 |
| Dec 21–25 | 93–95c | green | 39 | 5 | 87.2% | 93.8c | 88.0 |
| Dec 21–25 | 93–95c | not green | 45 | 4 | 91.1% | 93.9c | 88.1 |
| Dec 21–25 | 96c+ | any | 43 | 0 | 100% | 97.4c | — |
| Dec 26 | 85–89c | green / not green | 15 / 19 | 3 / 2 | 80.0% / 89.5% | 87.3 / 86.9c | — |
| Dec 26 | 90–92c | green / not green | 9 / 21 | 2 / 3 | 77.8% / 85.7% | 90.8 / 91.3c | — |
| Dec 26 | 93–95c | green / not green | 10 / 19 | 1 / 2 | 90.0% / 89.5% | 94.6 / 93.6c | — |
| Dec 26 | 96c+ | any | 36 | 0 | 100% | 97.7c | — |

Pooled, Dec 21–26:

| Cell | Legs | Misses | Hit | Ask | Hit − ask | ± |
|---|---|---|---|---|---|---|
| `*PROT` YES 85–95c, all | 429 | 64 | 85.1% | 90.3c | −5.2 | 1.9 |
| … green | 147 | 19 | 87.1% | 90.8c | −3.8 | 2.8 |
| … not green | 257 | 37 | 85.6% | 89.9c | −4.3 | 2.2 |
| … short history | 25 | 8 | 68.0% | 90.4c | −22.4 | 13.2 |
| `*PROT` YES 90–95c, green | 101 | 10 | 90.1% | 92.5c | −2.4 | 3.0 |
| `*PROT` YES 90–95c, not green | 148 | 23 | 84.5% | 92.3c | −7.8 | 3.0 |
| `*PROT` YES 96c+ | 79 | 0 | 100% | 97.6c | +2.4 | — |

What this shows:

- **The light does not separate protected floors once 85–89c is included.** At 85–95c the difference is 0.5 pp. At 90–95c the 5.4-point split CLA-279 reported is all from the 90–92c Dec 21–25 cell: 95.3% vs 77.8%. In the 93–95c cell the order reverses (87.2% vs 91.1%), and on Dec 26 green trails in two of three bands. A real feature does not flip with a 3c price change.
- **Even the best green cell sits under its ask** (−2.4 ± 3.0 at 90–95c). Re-admitting green sub-96c floors would add legs that are, at best, no better than the ask. That gives no gain in hit probability and adds one more fragile leg.
- **The protected drag ratio.** Over all 429 sub-96c floors, ln(hit) / ln(ask) = 1.58, so hit ≈ ask^1.58. CLA-369 found r ≈ 1.0 (hit ≈ ask²) at 90–95c alone. The 85–89c legs (hit at their ask on not-green) pull the pooled ratio down. Either way, a 93c protected floor is worth about 0.93^1.58 = 89.2c.
- **96c+ is clean:** 79 of 79, asks averaging 97.6c, 0.14 chance of a clean sweep if each leg won exactly at its ask. This matches CLA-357 (69 of 69) and CLA-279 (39 of 39) on overlapping subsets.

**Rule consequence.** V2 stands with no exception: protected YES floors are admitted only at an ask of 96c or above. Multiple-testing ledger: two contrasts (H1 green vs not green at 85–95c; H2 at 90–95c), neither near t = 3.

### 4.2 Short history across sources (P3)

Tight legs priced 90–98c, by number of prior games at the time of the leg:

| Source | Window | Prior games | Legs | Misses | Hit | Price | Hit − price |
|---|---|---|---|---|---|---|---|
| Tracked (mid) | Dec 3–25 | 10+ | 3,023 | 192 | 93.6% | 93.2c | +0.4 ± 0.5 |
| Tracked | Dec 3–25 | 5–9 | 98 | 14 | 85.7% | 92.9c | −7.1 ± 4.1 |
| Tracked | Dec 3–25 | 1–4 | 30 | 2 | 93.3% | 93.5c | −0.2 |
| Tracked | Dec 26 | 5–9 | 7 | 1 | 85.7% | 92.8c | −7.1 |
| Placed standard (ask) | Dec 1–25 | 10+ | 981 | 82 | 91.6% | 92.7c | −1.0 ± 0.7 |
| Placed standard | Dec 1–25 | 5–9 | 43 | 1 | 97.7% | 92.0c | +5.6 |
| Placed standard | Dec 1–25 | 1–4 | 9 | 2 | 77.8% | 92.3c | −14.6 |
| Placed standard | Dec 1–25 | 0 | 18 | 1 | 94.4% | 94.4c | 0.0 |
| Placed `*PROT` | Dec 21–26 | 10+ | 304 | 33 | 89.1% | 93.2c | −4.1 |
| Placed `*PROT` | Dec 21–26 | under 10 (0–9) | 19 | 5 | 73.7% | 93.2c | −19.5 |

Short history hurts tracked legs with 5–9 games and protected floors. It helps placed standard legs with 5–9 games, and is neutral for tracked legs with 1–4 games. There is no consistent sign, so it is not a veto on standard legs. On protected floors it is subsumed by V2: every short-history protected miss was under 96c, and the 4 short-history protected floors at 96c+ all hit. It stays a shadow flag (G11-S) and is ledgered as H3–H5.

### 4.3 Ladder capacity on a real pool (P4, P5, P7)

The Dec 27 08:53 PT pool, read for **prices only**:

| Sport : leg type | Legs | 96c+ | 90–95c | 85–89c | Width > 5c | Games |
|---|---|---|---|---|---|---|
| NBA `*PROT` YES floor | 317 | 34 | 126 | 85 | 26 | 12 |
| NFL `*PROT` YES floor | 151 | 4 | 39 | 70 | 42 | 10 |
| NBA spread NO | 24 | 23 | 0 | 1 | 0 | 12 |
| NFL spread NO | 20 | 3 | 15 | 1 | 0 | 10 |
| NHL spread NO | 15 | 0 | 2 | 8 | 0 | 13 |
| NBA / NFL / NHL team total YES | 12 / 10 / 6 | 7 / 10 / 0 | 5 / 0 / 2 | 0 / 0 / 4 | 0 | — |
| NBA / NFL / NHL team total NO | 8 / 4 / 11 | 5 / 4 / 4 | 3 / 0 / 7 | 0 | 0 / 0 / 4 | — |
| NBA / NFL tail total NO | 3 / 4 | 0 | 3 / 4 | 0 | 0 | — |
| **NHL game tail total NO (e.g. Over 9.5)** | **0** | — | — | — | — | — |
| NCAAF spread NO / team total YES | 3 / 2 | 0 / 1 | 2 / 1 | 1 / 0 | 0 | 2 |

Capacity is Σ c(leg) over admitted legs: one leg per entity (the one with the largest c), tight, 85–97c, and `*PROT` YES only at 96c+.

| Rule set | Legs | ln capacity | Fair multiplier |
|---|---|---|---|
| `*PROT` YES 96c+ only | 31 | 0.98 | 2.7x |
| Game legs 85–98c only | 104 | 6.31 | 550x |
| Strict set, no per-game cap | 103 entities | 6.64 | 766x |
| Strict set, ≤ 1 leg per game | 35 | 3.30 | 27x |
| Strict set, ≤ 2 legs per game | ≤ 70 | 5.15 | 173x |
| **Strict set, ≤ 3 legs per game** | **86** | **6.08** | **437x** |
| (for contrast) `*PROT` YES at any 85c+ price, vetoes ignored | 178 | 20.5 | — |

Per sport at ≤ 3 per game: NHL 2.41, NFL 1.69, NBA 1.69, NCAAF 0.29.

Needs per rung: ln(fair) = 4.94 (100x posted), 5.99 (250x), 6.91 (500x), 8.01 (1000x).

- **100x** fits, with 1.14 to spare, enough to vary players across two or three tickets.
- **250x** uses 98.5% of the pool at three legs per game: one ticket, no swaps.
- **500x and 1000x do not fit.** A 1000x posting from today's compliant legs is impossible; it needs about 1.9 more ln units than the pool holds.
- The only way to "find" that multiplier is sub-96c protected floors (20.5 ln units on offer). Those are the legs N1–N3 show run 5 pp under their ask. A 1000x ticket filled with them carries about 8 expected misses at fair prices plus 0.05 extra per protected leg.

This reproduces CLA-363's finding that 500X fits on no slate at ≤ 3 per game, and CLA-358's "strict pool about 23x" at one per game, on an independent day. It is the most decision-relevant output of this brief: **the ladder must be cut to what compliant legs support, not filled by relaxing vetoes.**

Two feed gaps show in the same table:

- The pool carries **no NHL game tail-total legs**. The standing NHL NO Over 9.5 booster cannot be built from it.
- **26 NBA and 42 NFL protected floors are wider than 5c.**

### 4.4 Sharp-book probability against the Kalshi ask (P6)

There are 100 pool legs with a sharp probability (91 "sharp" tier, median quote age 18.6 min):

| Sharp p − ask | Legs | Where |
|---|---|---|
| ≥ +3c | 4 | NBA spread NO 1, NHL spread NO 3 |
| 0 to +3c | 40 | NBA spread NO 20, NHL team totals 10, NBA/NFL tail NO 7, NHL spread NO 3 |
| −3c to 0 | 38 | NFL spread NO 14, NBA team totals 9, NFL team totals 6, others |
| < −3c | 18 | NBA team totals 11, NFL spread NO 5, NCAAF 2 |

The 3–6c "sharp discount" pocket in the handoff's priority list exists on about 4% of game legs on a 38-game morning. It cannot be graded here (all on-disk pools are Dec 27+ slates). The other tail (sharp ≤ ask − 3c, 18 legs, mostly team totals) is a candidate premium veto. Both go to forward test F3.

---

## 5. The rules

Each rule gives the exact feature, the threshold, the action and the evidence. "Existing" means the rule is already in a standing order or an earlier promoted audit check and is restated here so the gap list cannot weaken it. No rule here changes live behaviour while the research hold is in force.

### 5.1 Standing-rule checks (hard; block the ticket in pre-bet audit)

| ID | Feature | Threshold | Action |
|---|---|---|---|
| S1 | `sport` | not in {NBA, NFL, NHL, NCAAB, NCAAF, MLB} | veto leg |
| S2 | `sport` on a Kalshi ticket | NCAAB | veto leg (no `--include-ncaab`) |
| S3 | YES player prop with `protected = false` | any | veto leg; take the `*PROT` twin |
| S4 | ticket Protected Picks flag | off | block ticket |
| D7 | Dabble slip length | ≠ 16 | block slip; replace, do not drop |

### 5.2 Leg vetoes (Kalshi)

| ID | Feature (exact) | Threshold | Evidence | Status |
|---|---|---|---|---|
| V1 | `side_ask` | < 0.85 | outside the 85%+ mandate | existing |
| **V2** | `protected and side == "yes" and side_ask` | < 0.96 | 429 legs −5.2 ± 1.9 pp; hit ≈ ask^1.58; light gives no rescue (N1); 96c+ 79/79 (N2); CLA-369 r ≈ 1; CLA-364 largest leak (116 vs 73.6 expected misses) | existing; **reinforced** |
| V3 | `side_ask`, any leg | ≥ 0.98 | efficiency −1.08 on standard legs (CLA-363); c < 0.02 adds almost no multiplier, so applying it to 98c+ protected floors too costs nothing (P7 does) | existing for standard legs; extended here for capacity parity |
| **V4** | `width = side_ask − side_bid`; also no bid | > 0.05, or bid missing | 8c+ legs 61.5% vs 95.5c; mid fair to 7c; worst_ask = bid + 0.05 (gap 10; CLA-279, CLA-363) | existing; restated |
| **V5** | quote age at placement (min since last Kalshi book read) | > 10 → re-quote and re-check V1–V4; never select **on** the move | gap 8: the last mid is calibrated after 3+ point moves, the first is not (CLA-189) | threshold is a design value |
| V6 | fewer than 10 prior games on a `*PROT` floor | — | subsumed by V2 (every short-history protected miss was under 96c) | none needed |

### 5.3 Independence and exposure caps

| ID | Feature | Threshold | Evidence | Status |
|---|---|---|---|---|
| **I1** | entity = game + player (props); game + market family + team (game legs) | ≤ 1 leg per entity per ticket | same-entity residual correlation 0.166 vs 0.005 elsewhere in the game; 27 vs 7.1 double misses (CLA-362) | existing |
| I2 | legs per game | ≤ 3 per ticket | the game cap rests on RFQ price and capacity, not accuracy; within-game co-miss 1.21x but unstable by half (CLA-363) | existing |
| I3 | NHL teammates on one ticket | ≤ 2 per team | residual correlation 0.046 ± 0.015 (CLA-362) | shadow |
| **X1** | entity appearances across one wave | ≤ 2 tickets per entity per wave; at the cap **switch player** at the same or a safer price; never a tighter rung on the same player | standing order; CLA-361 reused legs −2.9 pp lead; CLA-306 switch-player beats tighter rung | cap value is a design value |
| X2 | dollars on any one entity per wave | ≤ 2 × ticket stake (e.g. $5.00 of a 5 × $2.50 wave) | follows from X1 | design value |

### 5.4 Ticket feasibility (new)

| ID | Feature | Threshold | Action |
|---|---|---|---|
| **L1** | `C3` = ln capacity of V/S/I-compliant legs on the slate at ≤ 3 per game (P7) | build rung R only if `C3 ≥ ln(fair_R) + 0.5`, with fair_R = 140 / 400 / 1000 / 3000 for 100x / 250x / 500x / 1000x | skip the rung and report "not buildable from compliant legs". **Never relax V2/V4/I1 to reach it** |
| L2 | ticket drag efficiency ē = Σ ln(fair_leg / ask) / ln M (CLA-357) | ē < −0.14 | block ticket (existing CLA-357 bound) |
| L3 | expected misses at mid, Σ(1 − mid) | report only | ≈ ln M at fair prices: 4.9 / 6.0 / 6.9 / 8.0 by rung. Shows Blaine the true odds: P(win) ≈ 1 / fair_R (0.71% at 100x) |

The 0.5 margin in L1 leaves room for at least one player swap per game across two waves. It is a design value and has not been tuned on outcomes. Ledger it before it is changed.

### 5.5 Shadow flags (log only; $0)

| ID | Feature (exact) | Threshold | Proposed action if promoted | Evidence now |
|---|---|---|---|---|
| G11 | `l10` = share of the player's last 10 games before the slate in which this leg would have won; standard legs with mid ≥ 0.90 | ≤ 0.8 (red) | swap to a green (10/10) leg on a different player in a different game at mid ≥ this leg's mid | +5.8 / +0.8 / −4.2 by period (CLA-279); Dec 26 red +2.6 |
| G11-S | `n_prior` < 10 on any 90c+ leg | — | log | N4: mixed sign |
| G2 | NHL `team_total_no` leg on team T's goals; `p_n1_start` of T's **opponent's** No.1 goalie, from the CLA-279 Stage E cells | < 0.30 and starter not confirmed | wait for confirmation (about 2:30 PM PT); if still backup-likely, price the tail at mid-implied tail × 1.17 (17.6 / 15.0) and re-check V1 | 5+ goals-against 17.6% vs 12.2% (z 2.2, both seasons). No priced team-goals leg graded yet |
| G2-T | NHL **game-total** NO Over (9.5 or higher) and goalie uncertainty | — | **no veto** | 10+ total 6.8% vs 6.9% by starter band (CLA-189); NHL prior P(total ≥ 10) 7.5%, NO Over 9.5 ≈ 0.925 (CLA-364) |
| GS | `sharp_p − side_ask` on game legs with `sharp_tier = sharp` and `sharp_age_min ≤ 30` | ≥ +0.03 tie-break up; ≤ −0.03 premium-veto lead | as named | inventory only (N6); book props lose to the mid (CLA-284) |
| G5 | NB2 inversion from the near-even tight rung, dispersion × 0.5 | used only where no tight quote exists (Dabble alt lines, unquoted rungs) | price stand-in; a leg priced only this way is never a Kalshi leg (V4 already vetoes it) | 1.67-point gap on 71 Dec 26 rungs; Brier 0.004 worse than quotes |

### 5.6 Dabble 16-leg rules

Dabble has no bid/ask, so the gap-list items that matter are the ranking anchor, the light and independence.

| ID | Rule | Evidence | Status |
|---|---|---|---|
| D1 | Rank candidates by no-vig probability. Tie-break by min(model, no-vig) | top-16 by no-vig: 216 hits vs 211.3 expected on 19 slates; tie-break 76 vs 68 on 6 choice slates (CLA-369) | D1 ranking existing; tie-break shadow |
| D2 | ≤ 1 leg per player | same-player correlation 0.384 (CLA-362) | existing |
| D3 | ≤ 1 leg per NHL game per side of the puck (opponents in one game) | 0.144 lead (CLA-362) | shadow |
| D4 | Red last-10 (≤ 4 of 10 at the Dabble line) → replace with the next-ranked leg on another player | 24 legs, 41.7% vs 56.8% implied (−15 ± 11) (CLA-189) | shadow |
| D5 | Green (≥ 8 of 10) earns no inclusion credit | 28 legs, −4.4 ± 9.8 | rule: no credit |
| D6 | NHL slates: finalise after goalie and injury reports (about 2:30 PM PT) | standing order; G2 | existing |
| D7 | Exactly 16 legs; a vetoed leg is replaced, never dropped | standing order | existing |
| D8 | Alt-line legs with no main-line twin: G5 inversion price as cross-check only | CLA-279 | shadow |

Expected outcome under D1: about 11.4 hits per 16-leg slip (216 / 19). Zero of 19 slates went 16 for 16. Blaine places Dabble slips himself; these rules only shape the candidate list.

---

## 6. Worked examples

All dollar figures are illustrative. No ticket below was placed or quoted.

### 6.1 Protected floor at 93c, green light (V2 vs G11)

Candidate: Player A `*PROT` 6+ rebounds YES, ask 93c, bid 91c, last 10: 10 of 10.

- V2 vetoes it (93c < 96c). The light cannot re-admit it (N1: green 90–95c −2.4 ± 3.0).
- Estimated true hit: 0.93^1.58 = 89.2%, an expected miss of 10.8%.
- Its multiplier share is c = −ln 0.93 = 0.0726. Replacement keeping the multiplier:
  - Player B (different game) `*PROT` 3+ rebounds YES at 97c, c = 0.0305;
  - plus an NBA spread NO at 96c in a third game, c = 0.0408.
  - Together that is 0.0713, about the same multiplier.
- Expected misses: 0.03 + 0.04 = 0.07 against 0.108. The ticket keeps its rung and loses about 0.04 expected misses, at the cost of one more leg.

### 6.2 Safer rung at its exposure cap (X1)

Wave of five $2.50 tickets. Player C `*PROT` 4+ rebounds YES at 97c is already on 2 of 5 tickets: X1's cap, $5.00 of exposure.

- **Wrong:** Player C `*PROT` 6+ rebounds YES at 92c. It is a tighter rung on the same player, and V2 vetoes it anyway.
- **Right:** Player D `*PROT` 4+ rebounds YES at 96–97c in a different game, or the next-ranked compliant game leg.
- If nothing compliant is left, the ticket drops to a lower rung (L1). It does not take the tighter rung.

### 6.3 NHL tail booster with an uncertain starter (G2-T, G2)

NHL game, both No.1 goalies unconfirmed at 1:00 PM PT. Team E's model P(No.1 starts) = 0.25.

- Game total NO Over 9.5 at 92c, tight: **admit** on V1–V4. Goalie uncertainty does not move the 10+ total tail (6.8% vs 6.9%). The ask sits under the 0.925 base-rate prior, so the price is not rich.
- Team F (Team E's opponent) "scores 5+ goals" NO at 90c: **G2 shadow flag.** The 5+ goals-against tail runs 17.6% vs a 15% base when the No.1 is unlikely. A 90c NO implies a 10% tail at the mid. Scaled by 1.17 that is 11.7%, so the fair NO is about 88.3c. That is still above V1's 85c floor, but 1.7c under the 90c mid, so the leg overpays at the ask until the starter is known. Wait for confirmation. Log, $0.
- Practical note: the Dec 27 morning pool held **no** NHL game tail-total legs (4.3). The builder needs that series before this example is reachable.

### 6.4 Which rungs a Dec 27-sized slate supports (L1)

Pool capacity at ≤ 3 legs per game: C3 = 6.08.

| Rung (posted) | Fair (CLA-369) | ln fair + 0.5 | Buildable? | Expected misses at fair | P(win) ≈ |
|---|---|---|---|---|---|
| 100x | 140 | 5.44 | **yes** (spare 0.64) | 4.9 | 0.71% |
| 250x | 400 | 6.49 | no (needs 0.41 more) | 6.0 | 0.25% |
| 500x | 1000 | 7.41 | no | 6.9 | 0.10% |
| 1000x | 3000 | 8.51 | no | 8.0 | 0.03% |

A $2.50 100x ticket built at fair prices has an expected return of about $2.50 × 100 / 140 = $1.79 (credit 0.71, CLA-362/369). The rules choose which legs carry that ticket. They do not make the rung itself pay more than its RFQ credit.

### 6.5 Dabble slip: red leg replacement (D4, D7)

The 16-leg candidate list ranked by no-vig has, at rank 9, Player G Over 22.5 points (no-vig 0.60), last 10 at that line: 3 of 10 (red).

- In shadow, log D4.
- If D4 were promoted, rank 17 (Player H, another game, no-vig 0.59) would come in. Player G goes out. The slip stays at 16.
- Expected hits change by −0.01 at the no-vig. The red-light lead (−15 pp on 24 legs) would be worth about +0.14 hits if it held.

---

## 7. Prototype

### 7.1 Pseudocode (per slate)

```
legs     = prewarm pool (Kalshi) + Dabble candidates
for leg in legs:
    r = leg_rules(leg)                    # S1-S3, V1-V5 verdicts, shadow flags G11/G11-S/G2/GS, fair price, worst ask
admitted = [leg for leg if r.admit]
C3       = capacity(admitted, one per entity, <= 3 per game)
rungs_ok = {R: ln(fair_R) + 0.5 <= C3}
for each requested rung R in rungs_ok (largest first is NOT required; build 100x first):
    ticket = greedy fill from admitted, largest c first among legs with mid >= Blaine's floor,
             enforcing I1, I2, X1 across the wave, until ln(prod 1/ask) >= ln(fair_R)
    audit  = ticket_audit(ticket)         # S4, I1, I2, X1, vetoed legs, ln multiplier, expected misses at mid
for rungs not ok: report "not buildable from compliant legs" (never relax a veto)
dabble   = dabble_slip_rules(candidates) # D1, D2, D4 shadow, D7
write shadow rows; nothing above blocks, re-ranks or sizes a live ticket while the hold is in force
after settlement: grade the shadow rows for F1-F4
```

### 7.2 Python

`research/claude_architect/reports/CLA-377_scripts/cla377_leg_rules.py` (standard library) implements `leg_rules`, `capacity`, `feasible_rungs`, `ticket_audit` and `dabble_slip_rules` with the thresholds above as named constants. **Not executed.** `python3` is refused in this runner. The jq programs P5/P7 are the reference for capacity. Run `python3 -I` against the Dec 27 pool and check that `capacity()` returns ln 6.081 on 35 games before trusting the port.

---

## 8. Shadow-output schema

`cla377.leg_rule.v1`, one row per candidate leg:

```json
{"schema":"cla377.leg_rule.v1","slate":"2026-12-28","ticker":"KXNBAREBPROT-...","side":"yes",
 "sport":"NBA","entity":"26DEC28XXXYYY|Player Name","ask":0.97,"bid":0.95,"width":0.02,
 "fair_price":0.96,"worst_ask":1.0,"c_ask":0.0305,"admit":true,"vetoes":[],
 "shadow_flags":["G11_PROT_SHORT_HISTORY"],"l10":0.9,"n_prior":8,"sharp_p":null,
 "p_n1_start_opp":null,"quote_age_min":4.2,"action":"log_only","shadow_stake_usd":0,"y":null}
```

`cla377.ticket_rule.v1`, one row per candidate ticket: `ticket_id, wave_label, rung, stake_usd, n_legs, ln_mult_at_ask, fair_mult_at_ask, exp_miss_at_mid, p_win_at_mid, vetoed_legs[], flags[] (S4 / I1 / I2 / X1 / V_LEG_VETOED), action, shadow_stake_usd, result`.

`cla377.slate_capacity.v1`, one row per slate build: `slate, generated_pt, games, entities, C1, C2, C3, C_all, by_sport{}, rungs_ok{100,250,500,1000}, nhl_tail_total_legs, wide_prot_legs`.

`cla377.dabble_slip.v1`: `slate, n_legs, ok_16, legs[], exp_hits, shadow_red_light_swaps[], action, shadow_stake_usd, hits`.

Consumers:

- The parlay builder logs `admit`, `vetoes` and `shadow_flags` beside each chosen leg.
- The pre-bet audit prints S/V/I/X flags. S1–S4 and D7 restate standing orders and may block on the audit's own authority.
- The post-mortem grades `y` / `result` and feeds F1–F4.

---

## 9. Promotion criteria and forward tests

The bar for every test:

- walk-forward, out of sample, from the first slate after Blaine's approval to start it;
- cluster-robust t ≥ 3.0 (player-slate for legs, slate for tickets);
- logged in the multiple-testing ledger;
- paper-tested on 1-contract singles;
- the Dec 28 – Feb 25 final holdout untouched.

| Test | Hypothesis | Promote when | Drop when |
|---|---|---|---|
| F1 (V2 boundary) | 96–97c `*PROT` YES floors hit at or above ask | Not a promotion: V2 already holds. Re-examine V2 only if 300+ new 96c+ floors run ≥ 1.5 pp under the ask (t ≤ −3) | — |
| F2 (L1 margin) | Tickets built with C3 − ln(fair) ≥ 0.5 have fewer vetoed-leg substitutions and equal or better (hit − mid) per leg than tickets built at the edge | 40+ shadow tickets per arm, per-leg (hit − mid) difference ≥ 1 pp at t ≥ 3 | difference < 0.3 pp after 80 per arm |
| F3 (GS) | Game legs with sharp ≥ ask + 3c out-hit their mid; legs with sharp ≤ ask − 3c under-hit | 200+ legs per tail; (hit − mid) ≥ +2 pp (discount) or ≤ −2 pp (premium) at t ≥ 3 | |gap| < 0.5 pp after 300 per tail |
| F4 (G2) | NHL team-goals NO legs with the opponent's P(No.1) < 0.30 hit ≥ 3 pp under their mid | 200+ such legs, t ≥ 3 | gap > −1 pp after 300 |
| carried | CLA-189 red light (450 red legs, ≤ −1.5); CLA-279 protected-floor light (now moot under V2 unless V2 changes); Dabble red light (100 new red legs ≤ −8 pp) | as registered | as registered |

**Multiple-testing ledger entries from this brief** (none promoted):

- H1: protected light at 85–95c, +0.5 pp, t 0.1.
- H2: protected light at 90–95c, +5.4 pp, t 1.3, sign reverses by sub-band.
- H3: protected short history, −22 pp, n 25.
- H4: tracked short history 5–9 games, −7.1 ± 4.1.
- H5: placed standard short history 5–9 games, +5.6, n 43.

Capacity and sharp inventory (P4–P7) are descriptive and not ledgered.

---

## 10. What this means for the six priority areas

| Area | Result |
|---|---|
| Protected star floors | 96c+ only (V2), now with 79/79 at 96c+ and no feature from the gap list that rescues 85–95c floors. Prefer star floors at the safest rung that prices 96c+; switch player at the cap |
| Right-tail breakouts | No gap-list item helps. NO vs YES at the tail is a coin flip by half (gap 7). No NO-ceiling traps (standing order) |
| Independent extreme tail-total / spread boosters | NHL game-total NO boosters need **no** goalie veto (G2-T), but the pool carries **no NHL tail-total legs**: a feed gap to fix before the booster rule is usable. Spread NO legs are the only place the sharp-discount pocket showed up (4 legs). Team-level tails remain the best lead (+4.1 pp, CLA-364) |
| Dabble 16-leg accuracy | Rank by no-vig (D1). One per player (D2). Red-light replacement in shadow (D4). Always 16 |
| Combo multiplier efficiency | The binding constraint is capacity, not leg choice. Compliant legs supply about 437x fair at ≤ 3 per game on a 38-game slate: 100x yes, 250x at the edge, 500x and 1000x no (L1). Filling higher rungs with sub-96c protected floors costs about 0.05 expected misses per leg over the ask |
| Pre-bet / post-mortem audit | Three new shadow schemas (leg rule, ticket rule, slate capacity) plus the Dabble slip row. S1–S4 / D7 restate standing orders. L1 and the capacity row tell Blaine before placement which rungs cannot be built cleanly |

---

## 11. Limits

- Leg-level evidence is NBA props plus one morning pool. The protected-floor sample is five slates of the builder's own picks, priced at the ask with no bid.
- Capacity was measured on one pool snapshot (Dec 27 08:53 PT, 38 games). A 10-game weekday slate will have far less; a Saturday with NCAAF bowls may have more. Run the capacity row on every build.
- The 0.5 ln margin, the 10-minute quote-age bound and the 2-tickets-per-entity wave cap are design values, untested on outcomes.
- The RFQ fair map (140 / 400 / 1000 / 3000) is CLA-369's median posted/fair ratio. Individual RFQs vary widely, and max posted was 1,429x.
- Gaps 3 and 6 were not tested. Gap 7's maker question needs fills; this desk may not send orders or RFQs.
- No Dabble leg has been graded since CLA-189, so the Dabble rules carry no new evidence.
- The Python prototype is unexecuted.

---

## 12. Files

- Report: `research/claude_architect/reports/cla-377_leg_selection_rules_top_gaps_we_are_not_doing_yet_prioritize.md` (this file).
- `research/claude_architect/reports/CLA-377_scripts/README.md`: programs P1–P7 as run, with check values.
- `research/claude_architect/reports/CLA-377_scripts/cla377_leg_rules.py`: unexecuted standard-library prototype of sections 5 and 8.
- Inputs read: the gap audit (lines 21–58); `CLA-279_scripts/out_{trk,d26,placed,tl26}.jsonl`; `data/prewarm_pool/pool_20261227T0853.json` (prices only). Earlier results quoted: CLA-104, 120, 188, 189, 279, 281, 284, 306, 357, 358, 361, 362, 363, 364, 369.
