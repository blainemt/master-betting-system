# CLA-450: Failure-mode and post-mortem review of "1. What can go into a Kalshi combo right now"

**Worker:** Claude Architect, Worker 3. **Written:** Sunday, December 27, 2026, 22:37 to about 23:05 PT.
**Status:** research, spec and shadow prototype only. No bet, RFQ, order, live-code change, daemon restart, commit or push was made. No SQLite database (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal`/`-shm`) was opened. No result for a game on or after December 27 was read. The Dec 28 shadow file holds quotes only.
**Scope:** core six sports only. Placed tickets contain NBA, NHL, NFL, NCAAF and NCAAB legs; MLB has no December legs. No soccer, tennis or UFC rows are used, although the GB-145 collection lists some (section 2).
**Reference input:** `research/discovery/all_sport_booster_universe.md` (GB-145, Dec 26, 5:00 PM PT snapshot), section 1.
**Scripts and outputs:** `research/claude_architect/reports/CLA-450_scripts/`. Every number below comes from the single-line `jq` programs in that folder's `README.md`. The runner refused Python, so the Python port `cla450_combo_elig_lint.py` has **not been executed**.

---

## 0. Bottom line

1. **Only 7.6% of placed ticket-legs would pass today's combo rules.** I checked 277 placed tickets (Dec 3–26, 10,953 ticket-legs, $661.14 staked, 4 winners, −$512.13 P&L) against the GB-145 eligibility facts plus Blaine's standing orders. Just 834 ticket-legs pass. Those 834 missed 9.6% of the time, against 15.5% for the rest. The clean set covers: `*PROT` YES floors at 96¢ or more, tail-total NO, team-total and total floors, alt-spread NO, and moneylines at 80¢ or more. Among the near-miss tickets (1–2 misses), 37 of 38 lost only on legs that today's rules or the proposed gate would have removed.
2. **The strongest eligibility failure is `*PROT` YES floors priced under 96¢.** Over 690 unique legs, they hit 81.0% against a mean ask of 87.5% (−6.5 pp). They were below the ask on 5 of the 6 slates where protected legs were placed. Dropping them rescues 23 lost tickets, which is **3.9×** what a random drop of the same number of legs would rescue (5.85). It costs none of the 4 winners. At 96¢ and up, protected floors went 94 for 94 (31 games), and 207 placed ticket-legs carried them with zero misses. This independently confirms CLA-394/CLA-296. It is the one candidate here that is ready for a forward test.
3. **Unprotected YES props were still placed through Dec 26, even where a `*PROT` twin existed.** There were 1,285 such ticket-legs, including 138 on the Dec 26 slate. They ran −2.4 pp against the ask (645 unique legs, z −2.05). The same rule already bans them. The fix is enforcement, not research: a pre-bet hard block (T1/H2 in section 7).
4. **Player NO ceilings are not a calibration failure.** They hit 88.5% against an 88.1% ask over 2,360 unique legs, and the unselected universe (5,600+ legs at 80¢ and up) is on the mid. Removing them rescues tickets only at the random rate (1.24×). Replacing them with other eligible legs at the same price lowers expected wins (2.95 vs 3.35). The standing order "no player NO ceiling traps" is Blaine's call. The data supports reading it narrowly: as the tighter-rung and switch-player rule, not a ban on the class. That is a question for Blaine; nothing here changes the order.
5. **Two smaller eligible-class signals for the booster list:**
   - Tail-total NO beat its ask: +7.2 pp on 127 unique legs in 67 games (game-clustered z 2.8), positive in both halves of December.
   - Alt-spread NO under 90¢ fell short: 78.1% vs 84.6% on 105 legs. At 90¢ and up it was on the ask (26 legs).
6. **Same-game stacking.** Same-game extra legs ran −1.7 pp (3,546 unique, z −1.89). Misses cluster within a game: given one miss in a 5+-leg game block, 52% of blocks had two or more. Big tickets also fill far below their posted multiple (filled ÷ posted averaged 0.656 on 33 matched tickets). After controlling for size, though, same-game share explains none of that fill gap (coefficient −0.07 ± 0.68). The fill loss is about ticket size: −0.169 log-units per log-unit of posted multiple, SE 0.051.
7. **Walk-forward, class offsets barely move Brier overall:** −0.00031 (SE 0.00033) on 4,266 legs over 16 dates. The two classes that help out of sample are protected floors under 96¢ (−0.00203, SE 0.00138) and tail-total NO (−0.00245, SE 0.00136). Neither reaches the t ≥ 3 promotion bar yet.
8. **Shadow run on tonight's Dec 28 pool** (78 legs, 14 games, generated 22:38 PT). The live rules let all 78 through. The shadow gates demote 35: 28 protected floors under 96¢ and 7 alt-spread NO legs under 90¢. Only 5 protected floors reach 96¢, all in one game. The binding constraint for a gated ticket is supply, not accuracy.

---

## 1. Data and method

| Source | Rows | Use |
|---|---:|---|
| `CLA-439_scripts/legs439.jsonl` | 10,953 ticket-legs, 277 tickets, slates Dec 3–26 | the post-mortem panel: ask at placement `a` (null on 1,472), graded result `y`, class `cls`, game, ticket |
| `CLA-441_scripts/tk441.jsonl` | 277 tickets | stake, contracts (payout if won), won flag |
| `CLA-306_scripts/replay_asof_v2.jsonl` | 18,607 unselected tracker prop legs | universe ("passed") calibration, priced 30 min before the slate's first tip, graded Dec 3–26 |
| `data/real_kalshi_combos.jsonl` `combo_fill` rows | 62 with posted and filled multiples, 33 joined to the panel | multiplier efficiency |
| `data/prewarm_pool/placer_compat_pool.json` | 78 legs | Dec 28 shadow lint, quotes only |

Definitions used throughout:
- **Unique leg:** ticker + side. Its ask is averaged over copies.
- **Ticket-leg:** one leg on one ticket. A leg reused on 12 tickets counts 12 times.
- **Leg-level calibration** uses unique legs, so reuse cannot inflate it. **Ticket-level counterfactuals** use ticket-legs.
- Tickets settle all-or-nothing in this sample: all 16 one-miss tickets lost. "Protected Picks" here means `*PROT` markets, not a one-miss collection.
- **z:** date-clustered unless marked `zg` (game-clustered).
- **kappa:** κ = ln(hit) ÷ mean ln(ask), the log of hit probability spent per log-unit of multiple. A leg class with κ < 1 pays more than it risks. A ticket built at multiple M from one class wins with probability about M^(−κ).
- **Walk-forward:** every estimate used for a slate is built from strictly earlier slates (P6, P12). Dec 27+ results stay sealed.

---

## 2. What can go into a Kalshi combo right now: the rule set tested

These eligibility facts come from GB-145 section 1, as of Dec 26:
- The five cross-category collections hold 1,836 events in 187 series.
- Core-sport legs exist for NBA, NHL, NFL and NCAAF. NCAAB is in the collection but excluded by Blaine's rule.
- NBA game, 1H, 1Q and race markets are YES-only.
- **No NHL `*PROT` series exists.** Protected prop series exist only for NBA (10 families) and NFL (8 families).

Combined with the standing orders, that gives the hard rules below. The table also includes three research gates and two warnings, each tested as a post-mortem flag.

| Flag | Rule | Basis | Live status today |
|---|---|---|---|
| E1 | NCAAB leg | standing order: no CBB on live tickets | hard rule; placer excludes NCAAB by default |
| E2 | YES player prop **without** `*PROT` where a protected twin exists | standing order: `*PROT` mandatory on YES props | hard rule |
| E3 | YES player prop with **no** protected series at all (all NHL YES props) | same order plus GB-145 "no NHL `*PROT`" | hard rule (cannot be protected, so cannot be used) |
| E4 | player NO ceiling | standing order: "no player NO ceiling traps" | hard rule as written; tested here for accuracy |
| E5 | ask under 80¢ | placer `--min-price` default 0.80; GB-145 booster band is 80–98¢ | default filter |
| E6 | `*PROT` YES floor under 96¢ | research gate (CLA-394 G1, CLA-296) | **not live**; shadow only |
| E7 | second or later leg from a game already on the ticket | GB-145 RFQ haircut (92–96% credit) | practical rule, not enforced |
| E8 | ask 99¢ or more | GB-145 finding 3 (maker can stop quoting) | warning: re-quote |
| E9 | ask missing in the ledger | pre-bet audit standing order | audit gap |

Two GB-145 facts never showed up as failures. No NO side of a YES-only event (NBA moneyline NO) was placed: every `MONEYLINE_NO` leg is NHL, NFL or NCAAB, where both sides are allowed. And no non-core sport leg was placed.

---

## 3. How much of what was placed is eligible today

### 3.1 Flag counts (ticket-legs, `p7_by_date.jsonl`, `p10_clean_share_reuse.json`)

| Flag | Ticket-legs | Share of 10,953 |
|---|---:|---:|
| E1 NCAAB | 1,162 | 10.6% |
| E2 unprotected YES with a twin | 1,285 | 11.7% |
| E3 YES with no protected series | 33 | 0.3% |
| E4 player NO ceiling | 4,922 | 44.9% |
| E5 ask under 80¢ | 981 | 9.0% |
| E6 `*PROT` YES under 96¢ | 1,877 | 17.1% |
| E7 same-game extra | 7,944 | 72.5% |
| E8 ask 99¢+ | 146 | 1.3% |
| E9 no ask logged | 1,472 | 13.4% |
| **Clean (none of E1–E6, E8, E9)** | **834** | **7.6%** |

The clean ticket-legs missed 80 times, which is 4.9% of all 1,648 misses, against a 7.6% share of legs.

| Clean class | Ticket-legs | Misses |
|---|---:|---:|
| NBA `*PROT` floors at 96¢+ | 185 | 0 |
| NFL `*PROT` floors at 96¢+ | 22 | 0 |
| NHL tail-total NO | 72 | 3 |
| NBA tail-total NO | 141 | 9 |
| NFL tail-total NO | 13 | 0 |
| NBA total floor YES | 83 | 13 |
| NHL total floor YES | 44 | 5 |
| NBA alt-spread NO | 145 | 24 |
| NHL alt-spread NO | 68 | 15 |
| NFL alt-spread NO | 16 | 4 |

### 3.2 By slate: enforcement gaps

- **NCAAB** legs were on tickets through Dec 23 (4 legs that day), and none on Dec 24–26.
- **Unprotected YES props with a protected twin** appeared on every slate with props through the end of the sample: 129 ticket-legs on Dec 25 and 138 on Dec 26. They still appeared after protected markets came into use (from Dec 20; the Dec 20 protected legs have no logged ask).
- **NHL YES props**, which can never be protected, were placed on Dec 22 (30 ticket-legs) and Dec 25 (2).
- **Missing asks:** whole slates carry no ask (Dec 6, 7, 14, 15, 19, and 216 of 226 legs on Dec 20). A missing ask means the immutable pre-bet snapshot either did not capture the price or was not written to the ledger, so those tickets cannot be audited after the fact.
- **Same-game stacking** grew through the month. Mean legs per ticket-game rose from 1.7–1.9 in early December to 6.1 on Dec 25–26. The largest single game block on one ticket was 46 legs (Dec 22).

---

## 4. Leg-level failure modes

### 4.1 Calibration by rule (unique legs, `p1_rule_cells_unique.jsonl`)

| Flag | Unique legs | Hit | Mean ask | Gap | z (date) | H1 (≤ Dec 15) gap | H2 gap | Brier vs ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 NCAAB | 550 | 82.7% | 85.4% | −2.6 | −1.18 | −2.2 | −3.9 | 0.1353 |
| E2 unprotected YES, twin exists | 645 | 84.3% | 86.8% | −2.4 | **−2.05** | −2.1 | −2.6 | 0.1262 |
| E3 YES, no protected series | 2 | 100% | 92.5% | | | | | |
| E4 player NO ceiling | 2,360 | 88.5% | 88.1% | +0.5 | +0.80 | −0.8 | +1.1 | 0.0973 |
| E5 ask under 80¢ | 517 | 69.8% | 73.1% | −3.3 | −1.23 | −4.2 | −2.8 | 0.2081 |
| E6 `*PROT` YES under 96¢ | 690 | 81.0% | 87.5% | **−6.5** | −1.75 | (none) | −6.5 | 0.1536 |
| E7 same-game extra | 3,546 | 85.9% | 87.6% | −1.7 | −1.89 | −1.4 | −1.8 | 0.1166 |
| E8 ask 99¢+ | 70 | 100% | 98.7% | +1.3 | +1.46 | | | 0.0002 |
| Clean (E1–E6, E8 none) | 427 | 89.0% | 88.1% | +0.9 | +0.54 | +7.1 | +0.1 | 0.0937 |
| All priced legs | 4,751 | 86.1% | 87.4% | −1.3 | −1.79 | | | 0.1140 |

E6's date-clustered z rests on only 6 slates (protected legs were first placed Dec 21), so it understates the per-slate consistency. By slate (unique legs at 80–96¢, game-clustered):

| Slate | Legs | Games | Hit | Mean ask | Gap | zg |
|---|---:|---:|---:|---:|---:|---:|
| Dec 21 | 249 | 11 | 82.7% | 88.1% | −5.3 | −1.53 |
| Dec 22 | 18 | 1 | 88.9% | 86.5% | +2.4 | |
| Dec 23 | 141 | 14 | 81.6% | 89.2% | −7.6 | −1.79 |
| Dec 24 | 2 | 1 | 50.0% | 81.5% | | |
| Dec 25 | 72 | 7 | 81.9% | 87.5% | −5.5 | −0.81 |
| Dec 26 | 157 | 9 | 81.5% | 88.6% | −7.0 | −2.15 |

Protected floors at 96¢+ went 7/7, 33/33, 7/7 and 47/47 on the four slates that had them (94 legs, 31 games, mean ask 97.5%). The universe of protected legs at placement (CLA-261 `replay_prot`, 506 pre-tip legs in 34 games) shows the same step: 80–90¢ 191/234 (81.6%), 90–94¢ 125/144 (86.8%), 94–96¢ 56/63 (88.9%), 96¢+ 35/35.

### 4.2 Band-matched comparison (`p5_band_cells.jsonl`)

To check that each flag's gap is not just a price-mix effect, here is hit rate at matched ask bands (unique legs):

| Band | Clean (E4 allowed) | E2 unprotected YES | E4 NO ceiling | E6 `*PROT` under 96¢ | E1 NCAAB | E7 same-game extra |
|---|---|---|---|---|---|---|
| 80–85¢ | 82.7% (405) | 78.4% (111) | 84.0% (275) | **74.0% (150)** | 74.6% (63) | 78.0% (555) |
| 85–90¢ | 88.4% (869) | 85.9% (213) | 88.3% (735) | **83.2% (208)** | 86.8% (144) | 86.5% (1,190) |
| 90–94¢ | 91.9% (829) | 90.2% (215) | 91.7% (751) | **84.8% (217)** | 89.7% (155) | 89.9% (1,093) |
| 94–96¢ | 94.8% (250) | 90.0% (40) | 94.8% (233) | **89.1% (64)** | 89.4% (47) | 93.4% (229) |
| 96–98¢ | 95.6% (113) | 100% (6) | 92.3% (65) | | 100% (10) | 95.7% (93) |
| 98¢+ | 100% (57) | | 100% (74) | | 100% (1) | 100% (79) |

The mean ask in every cell is within 0.4¢ of the band's mean, so the columns compare at the same price.
- Protected floors under 96¢ trail clean legs by 5–9 pp in every band.
- Unprotected YES trails by 2–5 pp.
- NO ceilings match the clean set.
- Same-game extras trail by 1–5 pp below 96¢ and match it above.

### 4.3 Kelly-free efficiency (κ) by eligible class (`p2_class_cells.json`)

| Class (unique legs) | n | Hit | Ask | κ | P(win) at 100x if built from this class alone |
|---|---:|---:|---:|---:|---:|
| NHL tail-total NO | 34 | 97.1% | 89.3% | 0.26 | 0.30 |
| NBA tail-total NO | 85 | 92.9% | 86.5% | 0.50 | 0.10 |
| NHL total floor YES | 20 | 90.0% | 86.2% | 0.71 | 0.039 |
| Player NO ceiling, all sports, 90–96¢ | 984 | 92.5% | 92.3% | 0.97 | 0.012 |
| Player NO ceiling, 80–90¢ | 1,237 | 84.5% | 83.7% | 0.93 | 0.014 |
| NBA total floor YES | 61 | 83.6% | 86.7% | 1.25 | 0.003 |
| NBA alt-spread NO | 92 | 82.6% | 86.1% | 1.27 | 0.003 |
| NHL alt-spread NO | 30 | 80.0% | 87.7% | 1.68 | 0.0004 |
| `*PROT` YES 80–90¢ | 358 | 79.3% | 85.1% | 1.43 | 0.0014 |
| `*PROT` YES 90–94¢ | 217 | 84.8% | 91.7% | 1.90 | 0.0002 |
| `*PROT` YES 94–96¢ | 64 | 89.1% | 94.4% | 2.03 | 0.0001 |
| `*PROT` YES 96¢+ | 94 | 100% | 97.5% | (no miss) | |

A fair leg has κ = 1. The protected 90–96¢ floors spent about twice their multiple in hit probability. That is the single worst efficiency on the menu, and those floors made up most of the late-December protected supply.

### 4.4 Universe calibration: the passed side (`p13_universe_bands.jsonl`)

These are unselected tracker legs with tight quotes, priced 30 minutes before the slate's first tip, scored against the mid:

| Class, band | Legs | Games | Hit | Mid | Brier vs mid |
|---|---:|---:|---:|---:|---:|
| NBA standard YES, 80–90¢ | 2,034 | 117 | 85.5% | 85.0% | 0.1228 |
| NBA standard YES, 90–96¢ | 850 | 117 | 91.5% | 92.1% | 0.0774 |
| NBA standard YES, 96¢+ | 61 | 53 | 98.4% | 96.6% | 0.0166 |
| NBA NO ceiling, 80–90¢ | 3,433 | 117 | 85.0% | 85.2% | 0.1260 |
| NBA NO ceiling, 90–96¢ | 2,134 | 117 | 93.6% | 92.6% | 0.0597 |
| NBA NO ceiling, 96¢+ | 477 | 114 | 96.0% | 96.7% | 0.0383 |
| NHL NO ceiling, 80–90¢ | 896 | 106 | 87.5% | 85.3% | 0.1107 |
| NHL NO ceiling, 90–96¢ | 520 | 104 | 92.7% | 92.1% | 0.0680 |

Passed winners matter for E4. Under a strict reading of the NO-ceiling ban, 2,654 NBA and NHL NO-ceiling legs at 90–96¢ (Dec 3–26) hitting about 93.4% leave the menu. Compare the protected supply: on Dec 27 only 48 of 535 protected floors reached 96¢ (CLA-306), and the Dec 28 pool has 5 (section 10.6). On the YES side, standard props are on the mid. So the placed-ticket E2 gap (−2.4 pp) is a selection effect in the placed sample, not a market-wide mispricing. Routing those legs to their protected twins does not raise accuracy either, because protected 90–96¢ floors are worse still. The protected route is about settlement protection, not hit rate.

---

## 5. Ticket-level two-sided counterfactuals

### 5.1 Drop the flagged legs (`p3_ticket_counterfactuals.jsonl`, `p4_rescue_vs_random.jsonl`)

**Method:**
- Each flagged leg is removed from each ticket. A lost ticket is **rescued** if at least two legs remain and all of them hit.
- **Winners hurt** counts winning tickets that lose multiple because a flagged leg (one that hit) is removed. That is the passed-winner cost at ticket level.
- **Random-drop null:** for each lost ticket with n legs, m misses and k flagged legs, a random drop of k legs rescues it with probability C(n−m, k−m)/C(n, k). The sum over lost tickets is the rescue count expected by chance. Any rule that drops legs rescues some tickets; only the excess over this null shows selection.
- Counterfactual P&L keeps the filled multiple and divides out the dropped legs' asks. Tickets left with fewer than two legs are voided at $0.

| Policy | Tickets affected | Rescued | Random-drop expectation | Ratio | Winners hurt | Dropped ticket-legs: misses / expected at ask | Kept ticket-legs: misses / expected | P&L actual → counterfactual |
|---|---:|---:|---:|---:|---:|---|---|---|
| E1 NCAAB | 104 | 4 | 3.80 | 1.05 | 1 | 183 / 159 | 1,465 / 1,217 | −$512 → −$489 |
| E2 unprotected YES with twin | 132 | 6 | 4.19 | 1.43 | 0 | 260 / 185 | 1,388 / 1,191 | −$512 → −$75 |
| E3 YES, no protected series | 7 | 0 | | | 0 | 7 / 5 | | −$512 → −$511 |
| E4 player NO ceiling | 218 | 32 | 25.72 | 1.24 | 4 | 612 / 614 | 1,036 / 762 | −$512 → −$418 |
| E5 ask under 80¢ | 91 | 7 | 6.24 | 1.12 | 0 | 315 / 258 | 1,333 / 1,118 | −$512 → −$489 |
| **E6 `*PROT` under 96¢** | 85 | **23** | 5.85 | **3.93** | **0** | **337 / 207** | 1,311 / 1,169 | −$512 → **−$359** |
| E7 same-game extra | 265 | 106 | 63.54 | 1.67 | 4 | 1,208 / 996 | 440 / 380 | (one outlier, see below) |
| E8 ask 99¢+ | 16 | 0 | | | 0 | 0 / 1 | | unchanged |
| Hard rules E1+E2+E3 | 190 | 10 | 8.70 | 1.15 | 1 | 450 / 349 | 1,198 / 1,027 | −$512 → −$51 |
| Hard rules + E4 | 242 | 35 | 26.99 | 1.30 | 4 | 1,062 / 963 | 586 / 413 | −$512 → −$267 |
| Gates E5+E6 | 160 | 31 | 13.44 | 2.31 | 0 | 623 / 449 | 1,025 / 927 | −$512 → −$383 |
| Hard rules + E5 + E6 | 252 | 43 | 23.07 | 1.86 | 1 | 936 / 699 | 712 / 676 | −$512 → +$90 |
| Everything except E7 | 267 | 59 | 39.63 | 1.49 | 4 | 1,421 / 1,191 | 227 / 184 | −$512 → −$172 |

**Reading the table:**
- **E6 is the only single rule far above chance.** Its dropped legs missed 337 times against 207 expected (+63%), and it rescues 3.9× the random count without touching a winner. The rescued tickets are small, though: the median counterfactual multiple is 12.7x and the gross return on the 23 rescues is $144. So the P&L gain is +$153, not a transformation.
- **E2's P&L line is dominated by one ticket.** `S2026PLB6LPQUB3LUUT64` becomes a 126x winner worth $296 gross. Without it, E2's counterfactual is about −$371 against −$512. Its rescue ratio (1.43) is modest.
- **E4 removes 612 misses but also 4,310 hits.** Its misses match the ask exactly (612 vs 614), and it hurts all 4 winners.
- **E7's +$15,834 counterfactual is one 1,869x ticket** (`S2026XYWTSLAVQZEQ55T5`) that would have hit with one leg per game. It is a hindsight artifact and is not quoted as evidence. E7's real signal is the 1.67 ratio and the +21% excess misses on dropped legs.
- **Kept legs on every policy still miss 6–30% more than their asks.** Removing flagged legs does not fix the remaining selection, which still ran about 1 pp under the ask.

### 5.2 Substitution at the same multiple, walk-forward (`p6_substitution_asof.jsonl`)

Dropping legs shrinks the multiple, so it is not the decision Blaine faces. He would replace a flagged leg with an eligible leg at the same price. For each ticket on slate D, each flagged leg is replaced by a same-band leg whose hit probability is that band's rate among legs **graded before D**:
- In the *eligible* version, the rate comes only from legs the policy allows.
- In the *any* (null) version, it comes from all legs.

Rates are shrunk toward the band's ask with weight 10. Kept legs keep their realized results, and the payout keeps the filled multiple. The sample is the 274 tickets with a logged payout: 4 actual wins, −$497.

| Policy | Expected wins, eligible substitute | Expected wins, any substitute (null) | Selection value | Expected P&L, eligible / null | Same with multiples capped at 500x |
|---|---:|---:|---:|---|---|
| E1 | 5.28 | 5.21 | +0.07 | −$470 / −$471 | −$470 / −$471 |
| E2 | 5.74 | 5.72 | +0.02 | +$329 / +$328 | −$116 / −$117 |
| E4 | **2.95** | 3.35 | **−0.40** | −$483 / −$428 | −$484 / −$429 |
| E6 | 7.88 | 7.68 | +0.20 | −$364 / −$383 | −$368 / −$385 |
| E5+E6 | 7.87 | 7.52 | +0.35 | −$361 / −$406 | −$372 / −$410 |
| E7 (one leg per game) | 6.55 | 5.16 | **+1.39** | +$36 / −$166 | −$9 / −$205 |
| E1+E2+E3 | 7.36 | 6.97 | +0.39 | +$385 / +$374 | −$63 / −$74 |
| E1+E2+E3+E5+E6 | 11.69 | 10.60 | +1.09 | +$580 / +$474 | +$116 / +$22 |

**Two separate effects:**
- **Actual against null** (for example 4 → 7.68 for E6): the flagged legs realized worse than their own as-of band rate. Part of that is hindsight luck and part is real underperformance. It cannot be claimed as a forward edge.
- **Eligible against null:** whether the evidence *available at the time* would have chosen better replacements.

On the second effect:
- E7's +1.39 is the largest. Legs that were the first leg from their game had been out-hitting later same-game legs at the same price, as of every date.
- E6's +0.20 is small because the as-of eligible pool at 80–96¢ is mostly NO ceilings and spreads. Those hit about the same as the overall band rate. The E6 problem is that protected floors are *worse* than their band, not that the alternatives are much better.
- **E4's −0.40 is the clearest two-sided result in this review.** Replacing NO ceilings with other eligible legs at the same price would have *lowered* expected wins.

The substitution assumes a same-band eligible leg exists. The Dec 28 pool (section 8) shows that supply above 96¢ is thin, so this is an upper bound.

---

## 6. Near-miss autopsy and leg reuse

### 6.1 Tickets that lost by one or two legs (`p9_near_miss.json`)

There were 38 such tickets: 16 with one miss and 22 with two, carrying 76 misses in all.

| Flags on the missed leg | Misses |
|---|---:|
| E4 player NO ceiling | 34 |
| E4 + E5 (NO ceiling under 80¢) | 4 |
| E6 `*PROT` under 96¢ | 7 |
| E1 NCAAB | 4 |
| E2 unprotected YES with twin | 4 |
| E9 no ask | 3 |
| E2 + E9, E4 + E9 | 1 each |
| **Clean** | **2** |

37 of the 38 tickets lost only on flagged legs. But flagged legs are 92.4% of the panel, so that share alone shows little. The informative cut is the one-miss tickets:
- Four of the 16 (`D25_50`, `D25_100`, `D25_500`, `D25_1000`) died on the **same** leg: `KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8` at 90¢, a protected floor under 96¢. A fifth (`D25A_50`) died on a protected 80¢ OKC points floor. So 5 of the 16 one-miss tickets fall to E6.
- Five more died on a NO ceiling, two on NCAAB, three on unprotected YES props (one of them unpriced, a standard OKC points leg whose protected twin missed on `D25A_50`), and one on an unpriced NBA moneyline.
- E6 is the only flag whose one-miss share (5 of 16) clearly exceeds its share of ticket-legs (17%).

### 6.2 Leg reuse (`p10_clean_share_reuse.json`)

662 unique legs sat on 4 or more tickets. Their misses account for 642 of the 1,648 missed ticket-legs (39%).

| Most-reused missed leg | Tickets | Flag |
|---|---:|---|
| LAC Ingram 2+ ast `*PROT`, Dec 26 | 16 | E6 |
| MEM Boozer 2+ ast `*PROT`, Dec 26 | 13 | E6 |
| LAC Ingram 2+ reb `*PROT`, Dec 26 | 13 | E6 |
| EDM McDavid NO 3+ pts, Dec 3 | 13 | E4 + E5 |
| WAS Diggs 2+ rec `*PROT`, Dec 26 | 12 | E6 |

Four of the five most-reused missed legs are protected floors under 96¢. Reuse turns one bad leg into a whole wave of losses, which is why the exposure cap (rule R5 below) pairs with E6.

### 6.3 Same-game clustering

| Legs from one game on one ticket | Ticket-game blocks | P(at least one miss) | Misses per leg | P(2+ misses given one) |
|---|---:|---:|---:|---:|
| 1 | 1,218 | 19.2% | 19.2% | 0 |
| 2 | 534 | 30.5% | 17.8% | 16.6% |
| 3–4 | 454 | 39.0% | 14.3% | 24.9% |
| 5+ | 803 | 66.1% | 14.1% | 51.6% |

Misses cluster within a game. For an all-or-nothing ticket, positive correlation at a fixed per-leg rate actually *raises* P(all hit) slightly. So the cost of stacking is not clustering itself. It is the per-leg accuracy shortfall of the extras (−1.1 pp for the first leg in a game, −2.5 to −2.9 pp for the second and later, ticket-leg basis), plus the RFQ haircut GB-145 measured (92–96% credit per same-game leg).

---

## 7. Combo multiplier efficiency (`p8_fill_efficiency.json`)

33 placed tickets from Dec 23, 25 and 26 have both a posted and a filled multiple and join to the leg panel. Filled ÷ posted averaged **0.656**.

| Same-game share of legs | Tickets | Filled ÷ posted | Median posted multiple | Median legs |
|---|---:|---:|---:|---:|
| under 0.40 | 1 | 0.975 | 5x | 14 |
| 0.40–0.70 | 4 | 1.009 | 5x | 13 |
| 0.70–0.85 | 13 | 0.625 | 95x | 25 |
| 0.85+ | 15 | 0.569 | 194x | 42 |

The raw pattern looks like a same-game penalty. But same-game share and ticket size are correlated at 0.70. A two-variable OLS on the log ratio gives:
- log posted multiple: −0.169 (SE 0.051)
- same-game share: −0.068 (SE 0.684)

On this sample, the fill shortfall is a **size** effect: about 16% of the multiple is lost per e-fold of posted multiple. Same-game share adds nothing measurable once size is in. That fits CLA-290 (big tickets return about $0.40 per $1).

Tickets containing a 99¢+ leg filled at 0.879 against 0.596 without one. Those were mostly smaller tickets, so this is not evidence for or against GB-145's maker-flight warning.

---

## 8. Walk-forward Brier and team-level classes

### 8.1 Class offsets, expanding window (`p12_walkforward_brier.json`)

For each slate from Dec 8, a per-class offset is fitted on earlier slates only: mean(y − ask), shrunk with 50 pseudo-legs. The prediction is ask + offset. The result: 4,266 unique legs on 16 slates. Brier is 0.11162 at the ask and 0.11131 with offsets, a difference of −0.00031 (date-clustered SE 0.00033). Offsets beat the ask on 9 of 16 slates.

| Class | Legs | Hit | Ask | Prediction | Brier difference | SE |
|---|---:|---:|---:|---:|---:|---:|
| `*PROT` under 96¢ (E6) | 684 | 80.8% | 87.4% | 83.8% | **−0.00203** | 0.00138 |
| Tail-total NO | 139 | 92.8% | 86.3% | 88.6% | **−0.00245** | 0.00136 |
| `*PROT` 96¢+ | 94 | 100% | 97.5% | 98.2% | −0.00034 | 0.00023 |
| Standard YES props (E2/E3) | 599 | 84.6% | 86.9% | 85.2% | −0.00027 | 0.00037 |
| NO ceilings (E4) | 2,094 | 89.3% | 88.7% | 88.4% | +0.00009 | 0.00009 |
| NCAAB (E1) | 379 | 82.1% | 86.5% | 86.0% | +0.00019 | 0.00084 |
| Alt-spread NO | 147 | 80.3% | 84.8% | 86.2% | +0.00221 | 0.00362 |

E6 and tail-total NO help out of sample, at t ≈ −1.5 and −1.8. Neither reaches the t ≥ 3 promotion bar. The alt-spread offset went the wrong way: early-December alt spreads were 16 of 16, which taught a positive offset that the late-December misses then punished.

### 8.2 Team-level classes, game-clustered (`p11_team_classes_and_prot_dates.json`; NCAAB excluded)

| Class (80¢+) | Unique legs | Games | Hit | Ask | Gap | zg | H1 gap | H2 gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tail-total NO | 127 | 67 | 94.5% | 87.3% | **+7.2** | **2.80** | +5.8 | +7.6 |
| — 80–90¢ | 82 | | 92.7% | 84.6% | +8.1 | | | |
| — 90–96¢ | 43 | | 97.7% | 92.1% | +5.6 | | | |
| Alt-spread NO | 133 | 69 | 81.2% | 86.3% | −5.1 | −1.29 | +9.3 | −7.1 |
| — 80–90¢ | 105 | | 78.1% | 84.6% | **−6.5** | | | |
| — 90–96¢ | 26 | | 92.3% | 92.2% | +0.1 | | | |
| Total / team-total floor YES | 89 | 46 | 85.4% | 86.6% | −1.2 | −0.22 | | |
| `*PROT` YES 96¢+ | 94 | 31 | 100% | 97.5% | +2.5 | (all residuals positive) | | |

By series, tail-total NO was strongest in NBA team totals (23 for 23 at 88.2¢), NBA full-game totals (91.9% at 85.6¢, 62 legs) and NHL full-game totals (92.3% at 86.5¢, 39 legs). NHL team-total NO was 3 for 4. This matches the standing order's emphasis on vetted extreme tail-total boosters and CLA-397's finding that totals NO, not spreads, carries the edge.

---

## 9. Dabble 16-leg note

Dabble eligibility differs: there is no `*PROT` and no RFQ haircut, and a slip is always exactly 16 legs. This panel has no Dabble legs, so no new Dabble test was run. What carries over from Kalshi:
- The NO-ceiling class is calibrated at 90–96¢ in the universe (93.6% NBA, 92.7% NHL against mids of 92.6% and 92.1%). It remains the deepest source of 90%+ legs for a 16-leg slip.
- Tail-total NO is the most efficient class per log-multiple.

CLA-306's as-of 16-leg list filled on 13 of 19 slates at 95.6% per leg, and CLA-393 found Dabble legs at a mid of 0.965 or more hitting about 95%. At 95.6% per leg, a 16-leg slip clears all 16 only about 49% of the time (0.956^16). Per-leg accuracy, not eligibility, is the Dabble constraint.

---

## 10. Fixes: exact definitions, thresholds, pseudocode, schema, promotion

None of these changes live behaviour. Items marked **enforce** restate existing standing orders as hard pre-bet checks. Items marked **shadow** are log-only until Blaine signs off.

### 10.1 Leg rules

| ID | Type | Definition | Action |
|---|---|---|---|
| H1 | enforce | `sport == "ncaab"` | block |
| H2 | enforce | `side == "yes"` and the market is a player prop and its series does not end in `PROT` | block; route to the twin only if the twin passes G1 |
| H3 | enforce | `sport == "nhl"` and `side == "yes"` and player prop | block (no protected series exists) |
| H5 | enforce | `ask < 0.80` | block (placer default) |
| A1 | enforce | ask missing at the pre-bet snapshot | block the ticket (cannot audit) |
| G1 | shadow | protected YES floor with `ask < 0.96` | demote; prefer a different player's 96¢+ floor or a tail-total NO in another game |
| G2 | shadow | alt-spread NO with `ask < 0.90` | demote |
| R5 | shadow | the same ticker+side already on 3 tickets in the wave | demote (exposure cap; switch player, never a tighter rung) |
| W1 | warn | `ask >= 0.99` | re-quote; keep only if the best maker still quotes |
| W2 | warn | second or later leg from a game already on the ticket | allowed; log the haircut credit from the RFQ |
| W3 | warn | bid-ask width over 5¢ | use the mid, not the ask, as the probability |

No rule demotes player NO ceilings beyond the existing standing order and switch-player rule. The data in sections 4.4 and 5.2 argues against a blanket class ban, but changing the order is Blaine's decision.

### 10.2 Ticket rules

| ID | Definition |
|---|---|
| T1 | `T1_audit_block = any leg has no ask in the pre-bet snapshot` |
| T2 | verdict = `block` if any H-flag; `shadow_demote` if any G-flag or R5; else `pass` |
| T3 | log `posted_mult_naive = Π 1/ask`, `exp_miss_at_ask = Σ (1 − ask)`, same-game extras, max legs in one game |
| T4 | log the expected fill: `ln(filled/posted) ≈ −0.517 − 0.169 × (ln posted − 4.406)` (fitted on 33 tickets, same-game term dropped; for monitoring only). At a posted 25x this gives about 0.73; at 200x, about 0.51 |

### 10.3 Pseudocode (the full port is `CLA-450_scripts/cla450_combo_elig_lint.py`, unexecuted)

```
for each candidate ticket:
    rank legs within each game by ask, descending
    for each leg:
        hard = H1..H5 checks;  soft = G1, G2, R5, W1..W3 checks
    if any leg has no snapshot ask: verdict = block (T1)
    elif any hard: verdict = block
    elif any G or R5: verdict = shadow_demote   # live: still allowed, logged only
    else: verdict = pass
    write one cla450.combo_elig_ticket.v1 row and one cla450.combo_elig_shadow.v1 row per leg
```

### 10.4 Shadow-output schema (`cla450.combo_elig_shadow.v1`, one row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla450.combo_elig_shadow.v1` |
| `pool_generated_pt` | string | pool timestamp (Pacific) |
| `ticker`, `side`, `sport`, `leg_type`, `game` | string | leg identity |
| `protected` | bool | protected market |
| `ask`, `bid`, `width` | number | quote at lint time |
| `start_utc` | string | game start |
| `sharp_p` | number or null | pool's book-consensus probability, logged only |
| `hard` | list | H-flags |
| `soft` | list | G, W flags |
| `live_action` | `block` / `eligible` | today's rules |
| `shadow_action` | `block` / `shadow_demote` / `eligible` | with research gates |
| `graded`, `outcome` | bool, 0/1 | filled in after settlement by a later job |

The ticket row (`cla450.combo_elig_ticket.v1`) has: `n_legs`, `n_games`, `same_game_extra`, `max_legs_one_game`, `no_ask_legs`, `posted_mult_naive`, `exp_miss_at_ask`, `hard_flags`, `gate_flags`, `over_exposure_cap`, `T1_audit_block`, `T2_shadow_verdict`.

### 10.5 Promotion criteria (all must hold; Blaine approves)

1. **G1:** forward, untouched unique protected YES floors at 80–96¢ from slates after Dec 26. The game-clustered t-statistic of (hit − ask) must be ≤ −3.0, and the gap must be negative in at least 70% of slates with 10+ such legs. If the gap holds near −6.5 pp, about 325 independent legs give t = 3 (per-leg SD about 0.39). Game clustering inflates that, so plan on 350–500 forward unique legs.
   - Also required: protected 96¢+ floors stay within 1.5 pp of their ask, so the gate is not just pushing supply onto an equally bad bucket.
   - Kill G1 if the forward gap is above −2 pp after 350 legs.
2. **G2:** forward alt-spread NO at 80–90¢: t ≤ −3.0 with 150+ unique legs in 60+ games. Kill if the gap is above −2 pp at that size.
3. **Tail-total NO** as a preferred booster (not a gate): forward t ≥ +3.0 with 150+ legs.
4. **Every version counted.** Each tested version (E1–E9 singles and the five bundles here: 14 tests, plus the G1/G2 thresholds) goes in the multiple-testing ledger, under a family-wise bar of t ≥ 3.0. One holdout stays untouched: odd-numbered slate days in January.
5. **Paper-test on single contracts first.** No change reaches a live parlay, Dabble slip or model code until Blaine has seen it and said yes.

### 10.6 Today's shadow (`shadow_cla450_pool_20261228.jsonl`, Dec 28 slate, quotes only)

The pool was generated at 22:38 PT Dec 27: 78 legs in 14 games, all pregame, no NCAAB.

| | Legs |
|---|---:|
| Live-eligible (no hard flag) | 78 |
| Shadow-eligible | 43 |
| Shadow-demoted | 35 (G1 protected under 96¢: 28; G2 alt-spread NO under 90¢: 7) |
| Ask 99¢+ (re-quote) | 1 |
| Wide quotes (over 5¢) | 20 |
| Protected floors at 96¢+ | 5, all in one game |

Shadow-eligible legs by type:

| Sport and type | Legs | Mean ask |
|---|---:|---:|
| NHL team-total NO | 7 | 95.3¢ |
| NHL team-total YES | 7 | 87.0¢ |
| NBA alt-spread NO | 8 | 97.5¢ |
| NBA team-total YES | 4 | 96.3¢ |
| NBA team-total NO | 2 | 97.5¢ |
| NBA protected floors | 5 | 96.6¢ |
| NCAAF | 5 | |
| NFL | 4 | |
| NHL alt-spread NO | 1 | 90.0¢ |

A gated ticket on this pool would be built mainly from team totals and spreads across 14 games, with one protected game. This file is the registered forward test for G1/G2. It must be graded only by a later job permitted to read Dec 28 results.

---

## 11. Maya's red-team notes (what could make this wrong)

1. **Hindsight in the drop counterfactual.** Removing legs after seeing results always rescues tickets. That is why every rescue count is set against the hypergeometric random-drop null, and why the P&L lines are labelled. Only E6 (3.9×) and the E5+E6 bundle (2.3×) clear the null by a wide margin.
2. **Few slates for E6.** All protected legs are from Dec 21–26, with only six slates and 4 of them substantial. Unique-leg date-clustered z is −1.75. The per-slate consistency (5 of 6 negative, the exception being an 18-leg single game) is the stronger evidence. Treat the gate as unproven until forward data reaches t ≤ −3.
3. **Confounding with price drift.** The protected under-96¢ bucket could simply be stale-quote legs. CLA-394 found the same gap in matched standard YES floors (+0.4 pp difference), so the gap is shared by YES floors rather than caused by the protected label. Section 4.2 shows standard YES props at 90–96¢ also trail clean legs, by 2–4 pp. Either way, the actionable rule ("don't pay under 96¢ for a YES floor") is the same.
4. **Missing asks.** 13% of ticket-legs have no ask. They sit outside every calibration cell, and they count as 85¢ legs in the ticket expectations. If they were mostly low-priced legs, the "kept legs still miss more than expected" line overstates the shortfall.
5. **Fill-ratio sample.** 33 tickets on 3 slates, with size and same-game share collinear at r = 0.70. The "size not same-game" conclusion is a single regression on that sample. It needs the CLA-311/CLA-290 fill table to confirm.
6. **Reuse inflates ticket-leg counts.** Ticket-level excess misses (for example E6's 337 vs 207) are driven by a few reused legs. The unique-leg gap (−6.5 pp on 690 legs) is the honest per-leg number.
7. **Multiple testing.** 14 rule tests plus bundles were run on one panel. E2's z of −2.05 does not survive a 14-test Bonferroni correction (about 2.9 needed). That is acceptable only because E2 is already a standing order and needs enforcement, not promotion.

---

## 12. Sora's note: one non-consensus angle worth a later slot

The κ table shows a skewed menu. Tail-total NO (κ 0.26–0.50) is two to four times more efficient than any player class, yet outside NCAAB it made up only 2.7% of placed ticket-legs (291 of 10,953). A ticket design that fixes the *target multiple* and fills it from the lowest-κ classes first, sorted across games, is a portfolio problem: a knapsack on −ln(ask) with weight −ln(hit). It would replace leg-count targets. That belongs in a Devon prototype with κ estimated walk-forward, and Maya would need to audit κ shrinkage on classes with very few misses (NHL tail-total NO had one miss in 34).

---

## 13. Reproduction and limits

- Programs: `CLA-450_scripts/README.md`, one block per output, with golden values. Run from the repo root.
- Not executed: `cla450_combo_elig_lint.py`. Run `python3 cla450_combo_elig_lint.py --selftest`, then `flags ../CLA-439_scripts/legs439.jsonl` and compare its `f` field with `legs450.jsonl`.
- Inputs are earlier reports' extracts. Placed-leg classes (`cls`) come from CLA-269/CLA-439. Unique-leg asks are averaged over copies, because the same leg sometimes filled at different asks on different tickets.
- No MLB legs exist in December. NCAAF has 13 legs in total, so no NCAAF-specific conclusion is drawn.
- Dec 27+ results were not opened. The Dec 28 shadow file carries no outcomes.
