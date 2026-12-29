# CLA-690: Walk-forward follow-through on CLA-661 (X handles × live/sharp integration), pass 2

**Run:** 2026-12-28, 07:17–07:35 PT. **Type:** research, walk-forward replay and shadow prototype.

**What I did not do:** change a production file, place a bet, send or accept an RFQ, open any SQLite database, touch a daemon, or run any git command that writes.

**Holdout:** I opened no result for any game on or after December 27, 2026. Every leg table ends on December 26, and the filter is applied again in code.

**Evidence tags:** [M] measured here from files on disk · [R] taken from a named earlier report · [P] proposed, not tested.

## Executive summary

1. **No new X data since CLA-661.** `seen_posts.json` was last written Dec 26 19:16 PT and `live_hits.md` Dec 27 03:15 PT. The listener is still paused. The fourth live-list task (Polymarket price-band P&L) has a finished output that CLA-661 did not read: no edge in 565 variants. So all four live-list hits are now closed with no leg effect. [M]
2. **The new test:** CLA-661's hold gate cannot be scored on X posts, because the stream holds no game news. So I replayed it with a perfect proxy: ESPN NBA Out events stand in for a news-tier X account, with a simulated capture lag L. The replay runs over 2,751 graded 90c+ NBA legs (87 games, Dec 3–26). [M]
3. **By construction, the gate holds nothing when L ≥ 20 minutes**, because its 20-minute release window has already passed by the time the post is captured. The daily scan captures 4 of 1,157 posts within 20 minutes. Across all logged posts it is 14 of 2,038 (0.7%). [M]
4. **Even a 0–1 minute channel does not raise hit rate.** It holds 58 legs (2.1%, 11 games). They hit 87.9% against a mid of 93.0 (−5.0 pp, SE 6.8, t −0.74). The 85–90c band goes the other way: +8.1 pp on 44 legs. Pooled 85c+, held legs hit +0.6 pp over mid (SE 4.4). Kept-set Brier moves by −0.0010 at 90c+ and +0.0010 at 85–90c. **Walk-forward never selects a hold window:** 9 of 9 test dates fall back to no gate. [M]
5. **Re-quoting after news does not improve calibration.** On 307 legs whose teammate went Out between the first and the last quote, the post-news mid is slightly worse than the pre-news mid (ΔBrier +0.00086 vs no-news legs, t 0.97). On real placed NBA legs, the 29 placed 0–20 minutes after a teammate Out hit at their ask (89.7 vs 89.6). [M]
6. **Dabble 16, tail-total and spread boosters, NHL, *PROT 96c+:** the gate swaps 2 legs in 7 slates and changes 0 hits. Boosters and NHL have no news proxy, so they are NOT_EVALUATED; their 90c+ mids are calibrated (NCAAB total NO 93.4 vs 93.2, n 1,106). The *PROT-proxy YES 96c+ legs hit 97.6% (n 42), and the gate holds 2 of them, both hits. [M]
7. **Running the CLA-661 prototype found 8 defects.** Probes include CLA-661's own synthetic case; Python now runs in this session. One defect is look-ahead in replay. One is surname substring matching: "Ball" matches "football". One is a news regex that fires on "from scratch". v2 fixes all 8, with 15 passing tests. [M]
8. **Leads.** One by-product lead turned up, and it points the opposite way from the gate's design. **S690-2:** YES floors whose 20+ minute teammate was ruled Out **3–6 hours** before the quote hit 78.8% against a mid of 90.0 (−11.2 pp, t −2.88, 99 legs, 19 games). Both halves are negative, and the walk-forward offset improves Brier 0.1732 → 0.1674. But it is post-hoc and fails Holm, and the neighbouring cells flip sign. It is an ESPN-feed question, not an X one. A second lead, **S690-1** (any side, Out 1–6 hours earlier, 90c+), is weaker: −2.8 pp, t −1.49.

**Verdict: REJECT promotion of any X-news hold, gate or boost. Keep the v2 logger in shadow. Log S690-2 as a shadow veto lead for forward testing. 0 of 53 ledger cells promoted.**

---

## 1. What pass 2 adds to CLA-661

CLA-661 measured latency (median capture 81 h), content (0 of 1,511 posts are game news) and handle status. It wrote a hold-only gate spec and a prototype it could not run. Its central claim was that a faster news source "has not been shown to change whether a leg hits." That rests on two reused results: CLA-114 (pre-news mid has the same Brier as the last mid) and CLA-653 (0–20-minute legs at +1.8 pp, 85c+ any-team news).

This pass tests that claim directly. It also scores the exact rule CLA-661 wrote:

| Question | CLA-661 | CLA-690 (this pass) |
|---|---|---|
| Does the X stream carry game news? | No (0 of 1,511) | No new posts since. Fourth live-list task closed (§2) |
| How many legs would the gate hold at the channel's lag? | Not computed | 0 at any lag ≥ 20 min, by construction. Measured lag shares in §3 |
| If a perfect channel existed, would held legs under-hit? | Assumed no, from reused results | Replayed at 11 lags × 5 leg classes, game-clustered (§4) |
| Can a hold window be chosen without look-ahead? | n/a | Walk-forward over 9 test dates (§5) |
| Does re-quoting after news improve calibration? | Assumed (re-quote = the gate's mechanism) | Diff-in-diff on 307 news-between legs (§6) |
| Real tickets, Dabble, boosters | Spec only | Placed-leg join (§7), Dabble 16 replay (§8), booster coverage (§9) |
| Prototype | Not executed | Executed: 8 defects; v2 with 15 passing tests (§11) |

## 2. Status of the X stream since CLA-661 [M]

- `research/discovery/x_research/seen_posts.json` mtime: 2026-12-26 19:16 PT. `tracked_authors.json` has the same mtime and contains neither MoneyPuck nor EvolvingHockey (grep count 0). No scan has run since. The CLA-661 handle recommendations have not been acted on.
- `live_hits.md` still lists the same 4 hits, the last at 2026-12-27 03:15 PT. The listener is paused with Grok's routines until the Dec 29 7:37 PM PT reset.
- **XRES-LIVE-2137144555770396715 (Polymarket price-band P&L) is now closed.** It ran on Agent37 at 2026-12-27 16:40 UTC. Its output is `research/freebuff_runs/xres_live_2137144555770396715_work/a37_out/000/output/price_band_ladder_results.json`. It reports `edge_gate.edge = false` with 0 edge candidates. Its edge criterion was fill-conditional maker ROI > 0 with a game- and date-clustered 95% CI above 0. It tested 565 variants (39 at BH q ≤ 0.05, but none passed the edge gate). CLA-661 listed this task as "work directory only, no verdict". The verdict was on disk; it had simply not reached `MASTER_FINDINGS.md`. I did not audit that study's internals.

All four live-list hits are now closed: one promotion harness and three NO EDGE results. None changes a leg.

## 3. Latency and the 20-minute release window [M]

CLA-661 §9.3 holds a leg only while `now < post_created + 20 min` (`cla661_xhandle_gate_proto.py:159,169`). A post captured L minutes after it was written can therefore hold a leg for at most 20 − L minutes. For any L ≥ 20 it can never hold. The channel rule (p90 ≤ 15 min) is what gives the gate a window of at least 5 minutes on 90% of posts.

Share of CLA-661's 2,038 logged posts captured within 15 or 20 minutes of creation (`posts661.jsonl`, `lag_h`):

| Channel | n | ≤ 15 min | ≤ 20 min |
|---|---:|---:|---:|
| Daily scan (`scan`) | 1,157 | 3 | 4 (0.35%) |
| `evening_2026-12-26` (fastest scan pass, p50 6 h) | 96 | 0 | 2 |
| Private list morning pass (`LIST`) | 43 | 0 | 1 |
| `tracked_harness` | 25 | 2 | 4 |
| All logged posts | 2,038 | 8 | 14 (0.69%) |
| Live-list listener | 4 | 3 (1, 3, 7 min) | 4 (8 min) |

At the measured scan lags, the expected number of gate holds is effectively zero even if the posts were news. Only the listener is fast enough, and it is paused.

## 4. Gate replay with a perfect proxy news channel

### 4.1 Design [M]

- **Legs:** `CLA-645_scripts/e645.jsonl`, 32,356 graded Kalshi tracker legs, Dec 3–26 (NBA 15,312; NCAAB 14,615; NHL 2,429). I score at the last pre-tip quote `t1`, which stands in for placement, using its mid `m1`. A leg must have a clean last book: width ≤ 5c, bid ≥ 0.30, ask ≤ 0.99. NBA legs must be in one of the 87 of 117 games that `ev.jsonl` covers. This avoids the CLA-653 trap where "no news" really means "unknown".
- **Proxy news posts:** `CLA-114_scripts/ev.jsonl`. An event is a status change to Out (from not-Out), stamped at ESPN's item time `d` (true UTC). There are 331 such events. I also use 231 new GTD/Day-To-Day events in a wide variant. Clocks: e645 + 28,800 s = true UTC (CLA-653 README).
- **Relations:**
  - **Own:** the ticker player segment, minus team and jersey, equals the first initial plus surname letters. This gives 66 player pairs with 0 team mismatches. Examples: `CLEJHARDEN1` ↔ James Harden, `NYKKTOWNS32` ↔ Karl-Anthony Towns.
  - **Teammate:** same team, 20+ minutes over the last 10 games.
  - **Opp:** other team, 20+ minutes. Opp is reported, but the gate ignores it, as the spec does.
- **Rule:** the CLA-661 §9.3 rule, evaluated at `t1` for a channel with lag L:
  - The event counts as seen if `d + L ≤ t1`.
  - Ignore it if its age is over 360 min.
  - The hold lapses if age > 30 min and our ESPN archive did not see it within 30 min of `d`. That archive capture stands in for "confirmed".
  - HOLD if age < 20 min.
  - A held leg is dropped. This is the same as swapping in a different player with the same expected hit rate.
- **Scoring:** for held legs, hit rate against mid with a game-clustered SE. For the panel, hit rate and Brier of the kept set against the full panel.

### 4.2 Held legs by channel lag [M]

`replay690_out.json` → `B_gate_by_lag`. Residual = hit − mid, in pp. The SE is clustered by game.

**90c+ NBA, all props** (baseline 2,751 legs: hit 93.42, mid 93.22, Brier 0.06127)

| Lag L | Held n (games) | Held hit / mid | Residual (SE) | t | Kept Δhit | Kept ΔBrier |
|---|---|---|---|---|---|---|
| 0–1 min | 58 (11) | 87.9 / 93.0 | −5.0 (6.8) | −0.74 | +0.12 | −0.00104 |
| 5 min | 43 (9) | 93.0 / 92.9 | +0.1 (5.6) | 0.01 | +0.01 | −0.00006 |
| 8 min (listener) | 29 (8) | 89.7 / 93.4 | −3.7 (7.4) | −0.50 | +0.04 | −0.00034 |
| 15 min | 5 (3) | 80.0 / 92.3 | −12.3 (24.9) | −0.49 | +0.03 | −0.00020 |
| 20, 30, 60, 180, 360, 4,848 (81 h) min | **0** | n/a | n/a | n/a | 0 | 0 |
| Wide (Out + GTD, 60-min window, no confirm), L 0 | 254 (29) | 92.1 / 92.9 | −0.8 (2.0) | −0.41 | n/a | n/a |
| Wide, L 15 | 215 (24) | 93.5 / 92.8 | +0.7 (1.6) | 0.41 | n/a | n/a |

**By leg class at L 0–1 min**

| Class | Panel n | Panel hit / mid | Held n (games) | Held hit / mid | Residual (SE) | Kept ΔBrier |
|---|---|---|---|---|---|---|
| YES floors 90c+ (protected-floor proxy) | 649 | 92.45 / 92.41 | 22 (7) | 90.9 / 92.9 | −2.0 (9.0) | −0.00048 |
| YES floors 96c+ (*PROT 96c+ proxy) | 42 | 97.62 / 96.79 | 2 (2) | 100 / 96.3 | +3.8 | +0.00111 |
| NO ceilings 90c+ | 2,102 | 93.72 / 93.46 | 36 (11) | 86.1 / 93.0 | −6.9 (9.8) | −0.00117 |
| 85–90c, all | 2,353 | 88.65 / 87.42 | 44 (9) | 95.5 / 87.4 | **+8.1 (3.0)** | +0.00099 |
| **85c+ pooled** | 5,104 | n/a | 102 (12) | 91.2 / 90.6 | **+0.6 (4.4)** | ≈ 0 |

How to read this:

- The 90c+ shortfall rests on **two games in the 0–5 minute bucket**: 15 legs at 73% (§4.3). At L = 5 min the held set is exactly calibrated (+0.1).
- In the 85–90c band, held legs *beat* their mid by 8 pp. A real "fresh news" mechanism would not reverse sign across a 5c price boundary, so this is game-clustered noise at 9–12 games.
- Dropping the largest held game (401910135, 14 legs, all hit) moves the 90c+ residual to −9.2 (SE 7.4). The pooled 85c+ residual moves to −1.0 (SE 5.5). Neither is near t = 3.
- *PROT note: e645 has no `*PROT` tickers. I use standard YES floors as the proxy, because the *PROT mid equals the standard mid [R CLA-303]. The 96c+ cell is tiny (42 legs). The gate's only effect there is to drop 2 legs that hit.

### 4.3 Accuracy by news age at the quote (no lag assumption) [M]

This is the gate's raw material: 90c+ NBA legs bucketed by the age of the most recent own or teammate Out at `t1`.

| Age of news at quote | n | Games | Hit | Mid | Residual (SE) | Brier |
|---|---:|---:|---:|---:|---|---:|
| None in game | 1,762 | 73 | 94.15 | 93.28 | +0.9 (0.6) | 0.0549 |
| News came after the quote (before tip) | 74 | 19 | 94.59 | 93.34 | +1.3 (1.9) | 0.0507 |
| 0–5 min | 15 | 2 | 73.33 | 93.03 | −19.7 (10.4) | 0.2386 |
| 5–10 min | 22 | 3 | 100.0 | 92.89 | +7.1 (0.8) | 0.0054 |
| 10–20 min | 21 | 6 | 85.71 | 93.00 | −7.3 (10.3) | 0.1270 |
| 20–60 min | 193 | 19 | 93.26 | 92.91 | +0.4 (1.5) | 0.0623 |
| 60–360 min | 209 | 25 | 90.91 | 93.07 | −2.2 (2.0) | 0.0840 |
| 360+ min | 455 | 31 | 92.31 | 93.17 | −0.9 (1.2) | 0.0708 |

Chronological halves for the 0–20 minute cells:
- Dec 3–13: 10–20 min −17.8 (12 legs).
- Dec 14–26: 0–5 min −19.7 (15 legs, 2 games); 10–20 min +6.7 (9 legs, 1 game).

None of the 0–20 cells carries more than 6 games, and the signs alternate between adjacent 5-minute bins. CLA-653's broader screen (85c+, news from either team, 244 legs, 13 games) gave +1.8 pp for 0–20 minutes [R]. **There is no stable evidence that legs quoted in the first 20 minutes after news under-hit.** The gate's premise is unsupported, not refuted. The cells are simply too thin.

The mirror case is news that arrives after the quote but before tip, which no channel can prevent: +1.3 pp (74 legs). Late news did not hurt these legs either.

## 5. Walk-forward choice of the hold window [M]

At L = 0, before each test date from Dec 10 on, I choose the window W ∈ {5, 10, 20, 30, 60, 120, 360} minutes. A window qualifies only if, on earlier dates, its held set has n ≥ 20 and t ≤ −2. Among qualifiers, I pick the one with the most negative t; if none qualifies, there is no gate. The chosen W is then applied to the test date.

| Test dates | Dates with a qualifying W | Test legs | Kept-set Brier vs no gate |
|---|---|---|---|
| 9 (Dec 10–25) | **0** | 2,138 | Identical (no gate on every date) |

Full-sample held cells, for reference. Walk-forward could not see these.

| W | 5 | 10 | 20 | 30 | 60 | 120 | 360 |
|---|---|---|---|---|---|---|---|
| Held n | 15 | 37 | 58 | 89 | 213 | 249 | 253 |
| Residual pp (t) | −19.7 (−1.9) | −3.8 (−0.4) | −5.0 (−0.7) | −2.0 (−0.4) | −0.4 (−0.2) | −0.5 (−0.2) | −0.4 (−0.2) |

The only cell near significance is W = 5 at 2 games. Walk-forward correctly refuses it.

## 6. Does re-quoting after news improve calibration? [M]

The gate's mechanism is "wait, then use the fresh mid unchanged." Test: take 90c+ legs whose first quote preceded an own or teammate Out and whose last quote followed it, and compare the Brier of the pre-news mid `m0` with the post-news mid `m1`. Legs with no news between the quotes are the control.

| Set | n | Hit | m0 | m1 | Brier(m0) | Brier(m1) | ΔBrier m1 − m0 (SE) |
|---|---:|---:|---:|---:|---:|---:|---|
| News between quotes | 307 (29 games) | 92.51 | 93.22 | 92.57 | 0.06937 | 0.07015 | +0.00078 (0.00087) |
| No news | 1,934 | 93.38 | 93.20 | 93.22 | 0.06128 | 0.06120 | −0.00008 (0.00017) |
| **Diff-in-diff** | | | | | | | **+0.00086 (0.00089), t 0.97** |
| News between, Dec 3–13 | 160 | | | | | | +0.00021 (0.00162) |
| News between, Dec 14–26 | 147 | | | | | | +0.00140 (0.00051) |
| YES only, news between | 67 | 89.55 | 92.37 | 92.51 | 0.09541 | 0.09725 | +0.00184 |
| NO only, news between | 240 | 93.33 | 93.46 | 92.58 | 0.06210 | 0.06258 | +0.00048 |

The mid moves about 0.65c toward the news, and the hit rate lands between the two mids. Re-quoting does not improve Brier. In the second half it is slightly worse, which matches CLA-653's finding that news-explained moves overshoot (+4.1 pp) [R]. This agrees with CLA-114: the pre-news mid has the same Brier as the last mid [R]. So the hold-and-re-quote mechanism cannot raise leg accuracy even when the news is real and fast.

## 7. Real placed NBA legs [M]

Source: `research/loss_autopsy/legs_all.jsonl`, graded NBA legs placed Dec 1–26 with a full placement timestamp: 4,276 legs, 2,529 of them in games covered by `ev.jsonl`. The covered legs run Dec 1–21, because `ev.jsonl` has no rows for the Dec 22, 23 and 26 panel games [R CLA-653 trap]. Each leg is joined to own or teammate (20+ min) Out events by name or ticker key. Residual = hit − ask, so expect about −1 to −2 pp from the ask markup.

| News age at placement | All asks: n (games) | Hit / ask | Residual (SE) | 90c+ ask: n (games) | Hit / ask | Residual (SE) |
|---|---|---|---|---|---|---|
| None in game | 1,704 (70) | 84.7 / 86.5 | −1.8 (1.8) | 735 (65) | 92.2 / 92.1 | +0.2 (2.0) |
| News after placement, before tip | 43 (5) | 86.0 / 87.2 | −1.2 (9.8) | 26 (4) | 80.8 / 91.8 | −11.0 (13.8) |
| **0–20 min (would be held)** | **29 (4)** | **89.7 / 89.6** | **+0.1 (8.2)** | **14 (4)** | **92.9 / 92.1** | **+0.7 (7.8)** |
| 20–60 min | 72 (9) | 88.9 / 87.2 | +1.7 (3.2) | 46 (8) | 91.3 / 92.4 | −1.0 (4.6) |
| 60–360 min | 316 (22) | 88.3 / 87.2 | +1.1 (2.4) | 134 (18) | 87.3 / 92.2 | −4.9 (2.6) |
| 360+ min | 365 (32) | 86.0 / 86.6 | −0.6 (2.2) | 170 (27) | 91.8 / 92.5 | −0.7 (2.7) |

A perfect channel with CLA-661's rule would have held 29 real legs, all on Dec 16 slates. They hit at their ask. Holding them would have cost stake placement and saved no misses.

The legs actually hurt by news are the 26 90c+ legs where news arrived *after* placement (−11 pp, 4 games). Only placement timing reaches those. A faster news feed does not, because the leg was already filled. This supports the standing order to place pregame tickets early *after* injury checks. Note: `legs_all.jsonl` `combo` values look like collection ids shared across many tickets, so I report legs and games, not tickets.

## 8. Dabble 16-leg replay [M]

For each NBA slate with at least 16 clean 90c+ legs, I took the top 16 by `m1` (one per player, at most 2 per game). I compared that slip with one built after removing legs the L = 1 gate would hold, refilled from the same pool so the slip stays at exactly 16.

| Slates | Pool legs held per slate | Slip legs swapped | Hits, base | Hits, gated | Expected hits, base → gated |
|---|---|---|---|---|---|
| 7 (Dec 10–26) | 0–17 | 2 in total | 108 / 112 | 108 / 112 | 108.65 → 108.64 |

The top of the pool sits above 96c, and fresh-news legs rarely reach it. The gate has no effect on Dabble accuracy.

## 9. Tail-total and spread boosters, NHL, combo efficiency [M]

The proxy news channel exists only for the NBA (`ev.jsonl`). For NCAAB totals and spreads and NHL legs, the X gate is **NOT_EVALUATED**, not PASS. Their 90c+ last-mid calibration is below; the gate would have to beat it.

| Class (90c+, clean, Dec 3–26) | n | Games | Hit | Mid | Residual (SE) | Brier |
|---|---:|---:|---:|---:|---|---:|
| NCAAB total NO (tail-total booster) | 1,106 | 519 | 93.40 | 93.18 | +0.2 (1.3) | 0.0615 |
| NCAAB spread NO (spread booster) | 2,744 | 676 | 95.48 | 95.23 | +0.3 (0.5) | 0.0424 |
| NCAAB total YES | 1,225 | 633 | 92.65 | 92.83 | −0.2 (1.1) | 0.0675 |
| NHL player points NO | 547 | 108 | 93.05 | 92.29 | +0.8 (1.3) | 0.0648 |

NCAAB legs stay off live tickets under the standing order. They are listed only because the booster family is defined on them in research.

The NHL goalie hold remains untested: I found no timestamped goalie-confirmation feed on disk outside the databases. Related evidence: the starter-prior tercile on NO Over 9.5 [R CLA-197] and the goalie window on points [R CLA-653] are both null.

**Combo multiplier efficiency:** the gate never changes rung choice. Its only ticket effect is to remove about 2% of 90c+ legs (at L ≤ 1 min) that hit at their price. Removing a leg that hits at its price lowers neither the miss rate nor the payout per dollar. The effect is nil.

## 10. By-product leads (for Maya) [M]

The age table (§4.3) showed −2.2 pp at 60–360 minutes, and the placed table showed −4.9 pp at 90c+. So I split that region. The split is post-hoc: every cell is in the ledger.

**S690-1.** 90c+ legs, any side, quoted 60–360 min after a 20+ minute teammate Out.

| Cut | n (games) | Hit / mid | Residual (SE) | t |
|---|---|---|---|---|
| All | 235 (27) | 90.2 / 93.0 | −2.8 (1.9) | −1.49 |
| Dec 3–13 / Dec 14–26 | 61 / 174 | n/a | −4.6 / −2.2 | −1.3 / −1.0 |
| YES / NO | 75 / 160 | n/a | −5.8 / −1.4 | −1.45 / −0.68 |
| Walk-forward offset, k = 200 (222 test legs) | n/a | n/a | Brier 0.08605 vs 0.08626 | 5 of 8 days better |
| Walk-forward offset, k = 0 | n/a | n/a | Brier 0.08683 (worse) | n/a |

**Split by age band, side and price band** (`lead690b_out.json`). Residual in pp, with n:

| | 60–180 min, YES | 60–180 min, NO | 180–360 min, YES | 180–360 min, NO |
|---|---|---|---|---|
| 85–90c | +6.1 (30) | +2.2 (58) | **−9.6 (50)** | +6.6 (68) |
| 90c+ | +7.6 (26) | −5.3 (68) | **−12.9 (49)** | +0.9 (100) |

**S690-2.** YES floors at 85c+ quoted 180–360 min after a 20+ minute teammate Out.

| Cut | n (games) | Hit / mid | Residual (SE) | t |
|---|---|---|---|---|
| All | 99 (19) | 78.8 / 90.0 | **−11.2 (3.9)** | **−2.88** |
| Dec 3–13 / Dec 14–26 | 28 (5) / 71 (14) | 82.1 / 77.5 | −8.5 / −12.3 | −0.95 / −2.78 |
| Without the largest game | 88 (18) | 78.4 / 90.0 | −11.6 (4.4) | −2.65 |
| Assists / points / rebounds | 25 / 20 / 40 | n/a | −18.9 / −14.9 / −12.6 | n/a |
| Threes | 14 | n/a | +11.9 | n/a |
| Games below expectation | 11 of 19 | n/a | n/a | n/a |
| Walk-forward offset (89 test legs) | n/a | n/a | Brier 0.17318 → 0.16953 (k 0), 0.16736 (k 50), 0.17022 (k 200) | 3–4 of 7 days better |

**Maya's audit:**

- **Post-hoc.** S690-2 was found after slicing 8 age × side × band cells.
- **Fails Holm.** With 53 ledger cells, Holm needs about |t| ≥ 3.3 for the leading cell. t −2.88 fails.
- **Neighbours flip sign.** The adjacent 60–180-minute YES cells are +6 to +8 pp.
- **Earlier screens disagree.** CLA-653's same-team table has 60–180 min YES at +6.8 (56 legs, 85c+) and 180+ min YES at −2.2 (337 legs) [R]. CLA-609 found the mid *under*-applies creator usage after big outs, which points the other way for points legs [R].
- **Mechanism.** CLA-602 found vacated rebound chances are not inherited [R], which fits the rebound cell. Overall the mechanism is plausible but unproven: books lift teammates' YES floors on a usage heuristic when the Out posts, and the realised boost falls short.
- **Not an X question.** The news is 3–6 hours old, so the ESPN feed already sees it. No X handle is needed.

Disposition: S690-1 is noise unless it replicates forward. S690-2 is a **shadow veto lead**. It is never a boost and never live without §13.

## 11. Executing the CLA-661 prototype [M]

`test_cla661_proto.py` imports `CLA-661_scripts/cla661_xhandle_gate_proto.py` read-only and runs 14 probes (`proto_probe_results.json`). 6 PASS and 8 DEFECT. The self-check returns HOLD_REQUOTE / teammate, and the snowflake decode matches CLA-661's `tc` on 2,038 of 2,038 rows.

| # | Defect | Evidence | Fix in v2 |
|---|---|---|---|
| D1 | `GLN_RE` fires on method posts. Matters if a method author is ever mis-tiered `news` | 10 of 1,511 logged texts match: "scratch" 8 (from scratch), "injury report" 1, "out tonight" 1 (`proto:33-37`) | Status phrases only, with `(?<!from )scratched` / "late scratch". v2: 0 of 1,511 |
| D2 | `mentions()` matches surname substrings after stripping spaces | "Ball" in "football", "Love" in "lovely", "Green" in "Greenland" all count as mentions (`proto:102-106`) | Whole-word token match |
| D3 | Shared surnames: a post about Jaren Jackson Jr. holds a Reggie Jackson leg, and the "Jr." surname never matches | Probe output (`proto:105`) | Full-name match first. Surname only when unique on the slate or the author's team matches. Suffixes stripped |
| D4 | **Look-ahead in replay:** a post captured after `now_s` still holds a leg | Captured 55 min after now → HOLD_REQUOTE (`proto:137-141`; `captured_s` is never read) | Skip posts with `captured_s > now_s` |
| D5 | A negative post age (clock error, or a post created after now) holds a leg | Age −5 min → HOLD_REQUOTE | Skip age < 0 |
| D6 | An unconfirmed post 20–30 min old passes with the reason "re-quoted…" | Reason string at `proto:174` | Reason says "unconfirmed" |
| D7 | `ignored_channel` is never emitted, though the schema lists it | Slow-channel news post → route `gate`, `post_id` null (`proto:140-141`) | Row logged with route `ignored_channel`, decision PASS |
| D8 | Non-core-sport legs return no row, so there is no audit trail | `proto:135-136` returns `[]` | NOT_EVALUATED row with route `out_of_scope` |

The structural point (§3) is a design property, not a code defect. With `ABSORB_WAIT_MIN = 20`, a channel lag of 20 minutes or more yields zero holds, so the p90 ≤ 15 rule is necessary but leaves at most 5–19 minutes of hold.

`cla690_xgate_v2.py` fixes D1–D8 and adds the S690-2 shadow field. `test_cla690_v2.py` has 15 unittest cases, all passing (`python3 -I …/test_cla690_v2.py`: "Ran 15 tests … OK"). The cases cover:
- each defect;
- in-play NOT_EVALUATED;
- no hold at lags of 20, 30 and 4,860 min;
- an NHL goalie hold on totals only, never on player points;
- an unabsorbed-steam block;
- the mid never changing.

v2 is a research file. Nothing imports it.

## 12. Specification v2 (shadow only)

### 12.1 Feature definitions and thresholds

These carry over from CLA-661 §9.2, with these changes:

| Feature | Definition | Threshold | Basis |
|---|---|---|---|
| `captured_s ≤ now_s` | Post must already be captured | Else skip | D4 |
| `post_age_min ≥ 0` | Snowflake time not after now | Else skip | D5 |
| `relation` | Full-name token match, or a unique-on-slate surname, or a surname plus a matching `team_hint` | Required | D2, D3 |
| `gln` | v2 `GLN_RE` and tier `news` | Required | D1 |
| `hold_window_min` | `ABSORB_WAIT_MIN − capture_lag_min` | Log it. If ≤ 0, the post cannot hold | §3 |
| `s690_tm_out_60_360` | Any 20+ min teammate Out 60–360 min before now (ESPN feed) | Log only | S690-1 |
| `s690_2_yes_tm_out_180_360` [P] | YES floor leg, 85c+ mid, 20+ min teammate Out 180–360 min before the quote (ESPN stamp, not X) | Log only. Candidate veto | S690-2 |

### 12.2 Pseudocode (delta from CLA-661 §9.3)

```
for post in posts:
    if post.captured_s > now or snowflake(post.id) > now: continue        # D4, D5
    route = research_only | ignored_channel | gate                         # D1 regex; D7 logs ignored_channel rows
for leg in candidate_legs (build and submit):
    if leg.sport not in CORE6: log NOT_EVALUATED(out_of_scope); continue   # D8
    ... CLA-661 rule unchanged (in_play -> NOT_EVALUATED; >6 h -> PASS; unconfirmed >30 min -> PASS(unconfirmed);
        unabsorbed steam -> BLOCK; age < 20 min or quote > 90 min -> HOLD_REQUOTE; else PASS) ...
    shadow.s690_2 = leg.side == yes and leg.mid >= 0.85 and any(tm_out with 180 <= age_min < 360 and b10 >= 20)
    # SHADOW ONLY: production decision, p, rank and $ stake unchanged. *PROT stays on every YES prop.
    # If S690-2 is ever promoted: veto the leg and switch to a different player at the same safe rung,
    # never a tighter rung on the same player; Dabble refills from the vetted pool to exactly 16.
```

### 12.3 Shadow-output schema additions

These go in the CLA-661 §9.4 rows, at `research/x_gate_shadow/<slate_date>.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `sport` | string | Present on every row, including `out_of_scope` |
| `route` | enum | Adds `out_of_scope`. `ignored_channel` now emitted |
| `hold_window_min` | number | 20 − capture lag. ≤ 0 means the post could never hold |
| `s690_tm_out_60_360` | bool | S690-1 flag |
| `s690_2_yes_tm_out_180_360` | bool | S690-2 flag |
| `tm_out_ages_min` | array | Ages of qualifying teammate Outs at evaluation (ESPN stamp) |
| `proxy_source` | `x` / `espn` | Which feed produced the news row. Backtests use `espn` |

## 13. Promotion criteria and verdict

**X-news hold gate.** Keep CLA-661 §9.6 criteria 1–5, and add:

6. **Proxy precondition.** Before any live X channel is evaluated, the ESPN-proxy replay at the channel's measured lag must show held legs under-hitting the pre-hold mid by at least 3 pp, at game-clustered t ≤ −3, on at least 30 games. **Today: −5.0 pp, t −0.74, 11 games at 90c+; +0.6 pp pooled at 85c+. FAIL.**
7. **Lag consistency.** Channel p90 lag must be below `ABSORB_WAIT_MIN` (20 min), and `hold_window_min` must be logged on every row.

**S690-2 shadow veto.** All of the following, on unsealed forward dates only:
- at least 150 flagged legs across at least 30 games;
- residual ≤ −5 pp against the last mid at game-clustered t ≤ −3, Holm-adjusted across the teammate-Out-age family in `multiple_testing_ledger.jsonl`;
- the walk-forward offset beats the mid on Brier on at least 60% of slates;
- same sign in both forward halves;
- no market (assists, points, rebounds, threes) with the opposite sign at |t| ≥ 2;
- the XRES-LIVE-2136465547822838217 anytime-valid stick-or-switch rule for nightly looks, with one untouched holdout;
- Blaine has seen it and said yes.

Power: at a true −5 pp with SE about 3.9 × √(99/n), t = 3 needs about **540 flagged legs**, which is roughly 45 NBA slates at the observed 12 legs per slate.

**Verdict.**

| Item | Verdict |
|---|---|
| X posts as a boost (p, rank, $ stake) | **REJECT** (CLA-661, unchanged) |
| X-news hold gate, live | **REJECT**. Proxy replay null, walk-forward selects no window, re-quote does not improve Brier, real held legs hit at their ask |
| v2 shadow logger | **KEEP in shadow** (fixes D1–D8) |
| MoneyPuck / EvolvingHockey / brand handles | Unchanged from CLA-661 (`method` tier at most; not yet added) |
| S690-1 | Logged. Treat as noise |
| S690-2 | **Shadow veto lead only.** Fails Holm, post-hoc |
| Ledger | 53 cells, 0 promoted |

## 14. Limits

- **The proxy is ESPN, not X.** A real news-tier account could post before ESPN's stamp. If so, the 0–5 minute bucket understates its reach. But the market moves 10–20 minutes after the ESPN stamp [R CLA-114], so an earlier post sits further *before* the absorption, which is the case CLA-114 found already calibrated at the pre-news mid.
- **The last tracker quote stands in for placement.** The real placed-leg table (§7) is the check on that, and it agrees.
- **"Confirmed" means our ESPN archive saw the item within 30 minutes.** Our archive median is 21 minutes [R CLA-114], so about 40% of events lapse after 30 minutes. A real confirm source could be faster.
- **Own-player legs are a selected sample.** The tracker stops quoting a player within about 15 minutes of his Out [R CLA-114], so own relations appear only at 360+ min (12 legs).
- **Cells are thin.** Every 0–20 minute cell has 6 or fewer games. Game-clustered SEs with G under 10 are unreliable, and a t of 8.7 on a 3-game cell is an artefact of near-zero within-cluster variance.
- **No NHL goalie, NFL, NCAAF or MLB news proxy on disk** outside the protected databases.
- **I did not audit the price-band study.** I report its own gate fields only.
- **A file in my scripts folder shadows the standard library.** `CLA-690_scripts/inspect.py` shadows Python's `inspect` module; the rename was refused. Run those scripts with `python3 -I` (README).
- **Line numbers** refer to `cla661_xhandle_gate_proto.py` as of 2026-12-28 06:44 PT, its only version.

## 15. Files

All under `research/claude_architect/reports/`:

| Path | What |
|---|---|
| `cla-690_walk_forward_validation_follow_through_on_report_cla_661_liv.md` | This report |
| `CLA-690_scripts/README.md` | Inputs, scripts, check values |
| `CLA-690_scripts/replay690.py`, `replay690_out.json` | Gate replay (A–F) |
| `CLA-690_scripts/extra690.py`, `extra690_out.json`, `placed690.json` | Diff-in-diff, held games, name audit, capture shares, placed legs, price-band verdict |
| `CLA-690_scripts/lead690.py`, `lead690b.py`, `lead690c.py` and their `_out.json` files | S690-1 / S690-2 |
| `CLA-690_scripts/test_cla661_proto.py`, `proto_probe_results.json` | CLA-661 prototype probes |
| `CLA-690_scripts/cla690_xgate_v2.py`, `test_cla690_v2.py` | v2 shadow gate and 15 tests |
| `CLA-690_scripts/multiple_testing_ledger.jsonl` | 53 cells |
