# CLA-457 — Failure-Mode and Post-Mortem Review: "Practical rule from the experiments"

**Worker:** Claude Architect, Worker 8 · **Written:** 2026-12-27, 10:42–11:15 PM PT · **Mode:** research, spec and prototype only
**Rule under review:** `research/discovery/all_sport_booster_universe.md` lines 124–129, "Practical rule from the experiments" (four bullets written after the Dec 26 quote experiments).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis or UFC rows are in any table. MLB has no placed legs in the window.
**Holdout:** every graded number uses games through **Dec 26, 2026**. No Dec 27+ result, `missed_legs`, `leg_grades` or leg status was opened. The only ledger fields read were fill-time fields (fill price, posted and filled multiple, Protected Picks flag, quote list) for tickets in the Dec 3–26 panel.
**Safety:** no database opened (no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, nor `odds_hist.db`). No RFQ, order, production edit, daemon action, commit or push. Python was refused in this runner (`python3 -c "print(1)"` needed approval). Every number below comes from inline `jq` runs; the programs are saved in `CLA-457_scripts/README.md`.

---

## 0. Verdict

The four bullets were checked against **277 placed Kalshi tickets (Dec 3–26; 10,953 ticket-legs; $661.14 staked)**. For each bullet I asked three things: which placed-ticket failures it explains, what the fix it implies would have changed (missed legs removed and winners given up), and whether that holds in both date folds (Dec 3–17 and Dec 18–26).

| Bullet | What the placed tickets did | Failure it explains | Verdict |
|---|---|---|---|
| 1. Stack **independent** legs | Legs in different games and sports really are independent: ρ −0.031 (SE 0.030) within a sport, +0.004 (0.034) across sports. But **the same player under two stats is not**: ρ **0.317** (date-clustered SE 0.090), with 38 joint misses against 9.6 expected. In the later fold alone it is 0.246 (0.063). 1,127 placed ticket-legs were a second leg on a player already on the ticket. | Same-player clusters. The secondary legs hit **−5.8 pp** against their ask (SE 1.1; −9.4 in fold A, −5.1 in fold B). Without sub-96¢ `*PROT` legs the gap is −3.7 (2.5). | **Keep, and tighten:** at most one leg per player per ticket (P1). The rule's wording ("other games") is too loose. The real dependence is the same player, not the same game. |
| 2. Avoid same-game add-ons | 72.5% of placed ticket-legs (7,944) were same-game add-ons. Once sub-96¢ `*PROT` and same-player legs are taken out, the other-player add-ons hit −0.5 pp against ask (0.7) and first legs −0.1 (1.0). Pair correlation is 0.003 (0.011). | **No accuracy failure.** Dropping all add-ons "rescues" 108 tickets, but dropping the same number of lowest-ask legs rescues 101. That is ticket length, not same-game risk. On price, the same-game share costs fill efficiency (−0.23 per unit share, SE 0.14; −0.47, SE 0.17, with leg count held fixed). | **Reject as an accuracy rule.** Keep a quote-time price check in shadow (P4). Do not block other-player same-game legs. |
| 3. Re-quote; confirm the best maker, especially at 99–100¢ | 146 ticket-legs were at 98.5¢+ (79 unique). All 79 hit; each adds about 0.9% of payout. Leg count adds no fill haircut at a fixed fair multiple (+0.003 per leg, SE 0.002). | **No failure on disk.** The ledger cannot test maker presence. 67 of 75 December fills logged only the quote that was taken, and quote rows carry no maker identity. | **Untestable.** Ship a quote collector (P8) before anyone cites this bullet. Padding is harmless on this panel. |
| 4. `*PROT` on every YES player prop; Protected Picks on | 584 ticket-legs (240 unique, Dec 20–26) were **standard YES player props from a stat family that had a `*PROT` series on the slate**. 75 of them sat on 17 Dec 23 tickets that logged Protected Picks as on. They hit −4.6 pp against ask (1.8). The Protected Picks flag is logged true on only **47 of 277** tickets; the other 230 are absent or null. | A compliance gap. Separately, sub-96¢ `*PROT` YES legs (959 unique) hit **−6.7 pp** (0.9). That drop **rescues 26 tickets against 9.2 for an equal-size random drop**, the only flag that clearly beats its control. | **Enforce as lint (P2, P6). The 96¢ floor (P3) is already queued elsewhere and is confirmed here.** |

**What actually lost the tickets is not in the rule.** Of the 232 fully priced tickets, 222 carried two or more expected misses at the ask. They went **0 clean against 2.69 expected**. The ten shorter tickets went 1 clean against 3.13. The 232 overall: **1 clean against 5.83 expected**, and 14 with at most one miss against 19.3. Fill efficiency also collapses above about 100× fair: median filled/fair is 1.02 under 25×, 0.69 at 100–1,000× and 0.41 above 1,000×. Held to settlement, the 277 tickets returned about **$22.70 on $661.14** at their logged fill multiples (cash-outs excluded). The fixes that would have raised ticket hit rates, in order of size:

1. **Expected-miss budget** (P5: P(clean at mid) ≥ 0.35, fair multiple ≤ 100×). This is outside the four bullets, but it accounts for nearly all of the losses.
2. **96¢ floor on `*PROT` YES** (P3): 26 tickets rescued against 9.2 random.
3. **Standard YES → `*PROT`** (P2): 7 rescued against 4.4 random; compliance first.
4. **One leg per player** (P1): 1 rescued. Its value is accuracy and concentration, not rescues, because tickets carried 6+ misses.
5. **Wave reuse cap** (P7): 53% of missed ticket-legs came from legs copied onto 3+ tickets the same day. This does not change expected clean tickets. It stops a whole wave dying together.

No rule promotes. A walk-forward leg-offset model built from the flags scores Brier 0.11235, against 0.11239 for one global offset and 0.11259 for the plain ask (paired z 0.15, 15 test days). The flags work as **construction vetoes and lint**, not as probability adjustments. Everything stays shadow-only under the Dec 27 research hold.

---

## 1. Data and definitions

### 1.1 Sources (all read-only, all through Dec 26)

| File | Rows | Used for |
|---|---:|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 | Every leg of the 277 placed tickets: ticker, side, ask `a`, outcome `y`, class, game, unit (`game|player` or `game|spread` etc.), ladder |
| `CLA-206_scripts/tl2.jsonl` | 18,202 | Stage within game (`solo`/`first`/`added`), rank within game; joined on ticket + ticker + side. All 10,953 rows joined |
| `data/real_kalshi_combos.jsonl` | fill-time fields only | Fill YES price, posted and filled multiple, Protected Picks flag, quote list. 520 rows matched to a ticket id; 171 of the 277 tickets have a fill row and 99 a fill price |
| `CLA-055_scripts/legs_graded.jsonl` | 704 | Dabble slip legs, Nov 28 – Dec 11, with event, team, Dabble mid `pm` and outcome |

Panel: 277 tickets on 21 slate dates, Dec 3–26. Ticket-legs by sport: NBA 6,903, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13, MLB 0. 232 tickets are fully priced (every leg has an ask); 1,472 ticket-legs have no ask. NCAAB is now excluded from live tickets. Its rows stay in the panel as history, and none of the rules below depends on them.

Cross-checks against earlier briefs: 232 fully priced tickets, 1 clean against 5.83 expected, and 1,374 misses against 1,155.0 expected all match CLA-296 exactly. The 7,944 `GAME_ADD` flags equal the 7,944 `added` rows of CLA-206.

### 1.2 Flags (exact definitions, computed per ticket)

Legs on a ticket are ranked inside their **unit** and inside their **game** by ask, highest first; a null ask ranks last.

| Flag | Definition | Ticket-legs | Unique legs (priced) |
|---|---|---:|---:|
| `UNIT_DUP` | Not the highest-ask leg of its unit on this ticket (same player, or the same team-level market such as another alt-spread rung) | 1,198 | 511 |
| `PLAYER_DUP` | `UNIT_DUP` and the unit is a player | 1,127 | 475 |
| `GAME_ADD` | Not the highest-ask leg of its game on this ticket (identical to CLA-206 `added`) | 7,944 | 4,091 |
| `GAME_ADD3` | Rank 3+ inside its game | 6,153 | 2,966 |
| `PAD985` | Ask ≥ 0.985 | 146 | 79 |
| `STDYES_TWIN` | Class `STD_PROP_YES`, leg date ≥ Dec 20, and series in `KXNBA{3PT,AST,PRA,PTS,REB}` or `KXNFL{PASSYDS,PASSTDS,REC,RECYDS,RSHYDS,TD}`. These are the families with a `*PROT` series on the same slates | 584 | 240 |
| `PROT_LT96` | Class `PROT_FLOOR_YES`, ask not null and < 0.96 | 1,877 | 959 |

"Unique legs" means unique by ticker and flag set. A leg that is first on one ticket and an add-on on another appears once in each cell. That is intended, because the flags describe a leg's role on a ticket.

Fold A = slate dates Dec 3–17 (133 tickets); fold B = Dec 18–26 (144 tickets). `*PROT` series start on Dec 20, so `PROT_LT96` and `STDYES_TWIN` exist only in fold B.

### 1.3 Statistics

- **Hit − ask** is the mean of `y − a` over unique priced legs. Its SE is clustered by slate date: `sqrt(D/(D−1) · Σ_d u_d²) / n`, with `u_d` the date sum of centred residuals.
- **Pair correlation** is the mean of `(y₁−a₁)(y₂−a₂) / sqrt(a₁(1−a₁)a₂(1−a₂))` over unique leg pairs on the same ticket. Legs priced 0.03–0.995 only. The SE is clustered by date where stated; otherwise it is naive and understated.
- **Ticket counterfactual.** Drop every leg carrying the flag, then count:
  - *rescued*: tickets that lost, but whose misses were all dropped legs;
  - *≤1 miss after*;
  - *passed winners*: winning legs dropped;
  - *expected misses of the dropped legs* at their ask;
  - *log multiple forgone*: Σ −ln a over dropped priced legs.
- **Controls.** Drop the same number of legs per ticket either in pseudo-random order (5 seeds) or lowest ask first. A rule is credited only with the rescues above its control.
- **Fill efficiency** = `ln(1/fill_yes_price) − Σ ln(1/a)`, which is log filled multiple minus log fair-at-ask. It is fitted by OLS with HC0 errors on the 82 fully priced tickets that have a fill price.

---

## 2. Where the placed tickets broke the rule

| Bullet | Measure | Count |
|---|---|---|
| 1, 2 | Same-game add-ons | 7,944 of 10,953 ticket-legs (72.5%); 6,153 are third or later in their game |
| 1 | Second leg on a unit already on the ticket | 1,198 ticket-legs (1,127 player, 71 team-level). Of 629 unique same-player pairs, 614 are different stats and 15 are two rungs of the same stat |
| 3 | 98.5¢+ legs | 146 ticket-legs, 79 unique, 0 misses |
| 3 | Quote logging | 75 December fill rows with a quote object; 67 logged one quote (the one taken), 8 logged 2–7. The quote objects carry the RFQ creator (our account) but **no maker id** |
| 4 | Standard YES props in a `*PROT` stat family, Dec 20–26 | 584 ticket-legs on 62 tickets (Dec 20: 87 legs on 4 tickets; Dec 21: 86 on 8; Dec 22: 12 on 5; Dec 23: 117 on 17; Dec 25: 122 on 9; Dec 26: 138 on 19) |
| 4 | Of those, on tickets that logged Protected Picks = true | 75 (all Dec 23) |
| 4 | Protected Picks flag in the ledger | true 47 (Dec 23–26 only), null 106, absent 124; never logged false for this panel |
| 4 | `*PROT` YES under 96¢ | 1,877 ticket-legs, 959 unique |

Standard YES series by family, Dec 20–26 (ticket-legs, unique legs, hit, mean ask):

| Series | n | unique | hit | ask | `*PROT` twin: n, hit, ask |
|---|---:|---:|---:|---:|---|
| KXNBAREB | 147 | 63 | 87.8 | 86.9 | 902, 90.2, 91.6 |
| KXNBA3PT | 103 | 44 | 83.5 | 84.0 | 355, 87.3, 89.3 |
| KXNBAPTS | 76 | 51 | 76.3 | 86.5 | 435, 81.1, 88.7 |
| KXNBAAST | 55 | 32 | 85.5 | 85.4 | 415, 79.3, 91.0 |
| KXNBAPRA | 42 | 28 | 71.4 | 83.8 | 193, 82.4, 87.8 |
| KXNFLRECYDS | 68 | 48 | 69.1 | 74.5 | 117, 73.5, 86.4 |
| KXNFLTD | 38 | 20 | 50.0 | 60.6 | 2, —, — |
| KXNFLRSHYDS | 21 | 19 | 90.5 | 89.0 | 38, 89.5, 87.3 |
| KXNFLPASSYDS | 17 | 14 | 64.7 | 87.5 | 56, 71.4, 89.8 |
| KXNFLREC | 17 | 10 | 100 | 75.9 | 98, 77.6, 90.2 |
| KXNHLPTS | 30 | 21 | 76.7 | 96.0 | no `*PROT` series; not flagged |

(These are ticket-leg counts. A missing ask lowers the ask column's sample; `na` counts are in `CLA-457_scripts/README.md`.) The standard and protected versions miss their asks by similar amounts in most families, so the protected wrapper is not what makes the protected legs weak (CLA-394 found the same, +0.4 pp matched). The standing order requires `*PROT` regardless. The point here is that the ledger shows it was not always followed, and the pre-bet audit did not catch it.

---

## 3. Leg-level failures by flag (unique priced legs)

### 3.1 Hit rate against ask, both folds

| Flag | Fold | n | days | ask | hit | hit − ask (SE) | not-flagged hit − ask (SE) |
|---|---|---:|---:|---:|---:|---|---|
| `UNIT_DUP` | A | 85 | 3 | 88.2 | 78.8 | −9.4 (3.5) | −0.7 (0.8) |
| | B | 426 | 5 | 86.6 | 81.5 | −5.1 (1.2) | −1.7 (0.8) |
| | all | 511 | 8 | 86.8 | 81.0 | **−5.8 (1.1)** | −1.3 (0.6) |
| `GAME_ADD` | A | 1,524 | 8 | 87.1 | 85.8 | −1.3 (0.8) | −0.6 (1.5) |
| | B | 2,567 | 9 | 88.0 | 85.3 | −2.7 (0.7) | −0.3 (1.1) |
| | all | 4,091 | 17 | 87.6 | 85.5 | −2.2 (0.6) | −0.4 (1.0) |
| `GAME_ADD3` | all | 2,966 | 16 | 87.5 | 85.5 | −2.1 (0.6) | −1.3 (0.8) |
| `PAD985` | all | 79 | 3 | 99.1 | 100 | +0.9 (0.1) | −1.7 (0.6) |
| `STDYES_TWIN` | B | 240 | 6 | 83.8 | 79.2 | **−4.6 (1.8)** | −2.0 (0.8) |
| `PROT_LT96` | B | 959 | 6 | 88.1 | 81.4 | **−6.7 (0.9)** | −0.3 (0.7) |

### 3.2 Separating the flags (they overlap)

| Cell | n | days | ask | hit | hit − ask (SE) |
|---|---:|---:|---:|---:|---|
| Same-game add-on, not `UNIT_DUP`, not `PROT_LT96` | 3,034 | 17 | 87.7 | 87.2 | **−0.5 (0.7)** |
| First or solo in game, not `PROT_LT96` | 1,531 | 18 | 87.0 | 86.9 | −0.1 (1.0) |
| `UNIT_DUP`, not `PROT_LT96` | 303 | 8 | 86.9 | 83.2 | −3.7 (2.5) |
| `UNIT_DUP` and `PROT_LT96` | 208 | 5 | 86.8 | 77.9 | −8.9 (3.8) |
| `PROT_LT96`, not `UNIT_DUP` | 812 | 6 | 88.7 | 82.0 | −6.6 (0.4) |
| `UNIT_DUP`, different stat of the same player | 496 | 8 | 86.9 | 80.6 | −6.3 (1.0) |
| `UNIT_DUP`, same stat (tighter rung) | 15 | 3 | 84.7 | 93.3 | +8.7 (6.4) |
| Top leg of a duplicated unit, not `PROT_LT96` | 311 | 8 | 91.0 | 89.4 | −1.6 (2.1) |
| Single-leg unit, not `PROT_LT96` | 4,254 | 18 | 87.2 | 86.9 | −0.3 (0.7) |

By class, `UNIT_DUP` legs:

| Class | n | hit − ask (SE) |
|---|---:|---|
| `PROT_FLOOR_YES` | 216 | −8.5 (4.0) |
| `STD_PROP_YES` | 52 | −11.5 (5.2) |
| `PROP_CEILING_NO` | 207 | −3.0 (3.3) |
| Team-level classes | 36 | mixed, n too small |

By sport:

| Sport | n | hit − ask (SE) |
|---|---:|---|
| NBA | 425 | −5.5 (1.1) |
| NFL | 77 | −7.1 (5.2) |
| NHL | 9 | −8.7 (6.4) |

Reading:

- **Bullet 2 is wrong on accuracy.** A same-game leg on a different player hits at its ask (−0.5 against −0.1). The raw `GAME_ADD` gap (−2.2) comes entirely from sub-96¢ `*PROT` and same-player legs riding inside it. This matches CLA-178 (−0.4, SE 1.9) and CLA-206 (−0.1, SE 0.7) on other cuts.
- **Same-player clusters are weak as a group.** The secondary leg runs −6.3 when it is another stat. The top leg of such a player runs −1.6 even without sub-96¢ `*PROT`. Players carried at two or more stats are where the selector's overconfidence piles up. Only the secondary-leg cell including `*PROT` clears two SE in both folds. Without `*PROT` it is z 1.5 on 8 days, which is a lead, not a proof.
- **Sub-96¢ `*PROT`** is the largest and cleanest leg failure on the panel (−6.7, SE 0.9, 959 legs). It confirms CLA-296 (−6.1), CLA-299 (−4.5 to −7.0 by date) and CLA-424.
- **98.5¢+ padding** never missed (79 of 79).

### 3.3 Walk-forward calibration (Brier)

Rows: the 5,767 unique priced legs in date order. From the fourth slate date on, each date is predicted from earlier dates only, using `ask + offset(class)`. The classes are `PROT_LT96` › `STDYES_TWIN` › `UNIT_DUP` › other, and each offset is shrunk as Σ(y−a)/(n+50). Predictions are clamped to [0.01, 0.995].

| Predictor | Brier (4,759 test legs, 15 dates) |
|---|---|
| Ask | 0.11259 |
| Ask + one global offset | 0.11239 |
| Ask + flag-class offsets | **0.11235** |
| Paired gain, class over global | 0.213 total, positive on 8 of 15 dates, **z 0.15** |

| Class (test rows) | n | hit | ask | Brier ask → class |
|---|---:|---:|---:|---|
| `PROT_LT96` | 959 | 81.4 | 88.1 | 0.1517 → 0.1502 |
| `STDYES_TWIN` | 240 | 79.2 | 83.8 | 0.1590 → 0.1578 |
| `UNIT_DUP` | 217 | 85.7 | 88.0 | 0.1247 → **0.1258** (worse) |
| other | 3,343 | 88.4 | 88.4 | 0.0973 → 0.0974 |

The offsets do not beat a single global shift. The `*PROT` offset helps a little on its own rows, but it only exists from Dec 20, so the walk-forward learns it late. The flags are therefore useful as **vetoes on construction**, not as probability corrections, which is how section 6 specifies them.

---

## 4. Dependence: what "independent" should mean

### 4.1 Pair correlations on placed tickets (unique pairs)

| Pair kind | Pairs | Legs | ρ (SE) | Joint misses / expected at ask |
|---|---:|---:|---|---|
| Different game, same sport (adjacent pairs) | 1,249 | — | −0.031 (0.030 naive) | 26 / 25.5 |
| Different sport (adjacent pairs) | 750 | — | +0.004 (0.034 naive) | 22 / 21.1 |
| Same game, team-level market involved | 2,780 | — | −0.016 (0.017 naive) | 50 / 41.4 |
| Same game, two different players | 15,504 | 3,574 | **+0.003 (0.011 date)**; A +0.042 (0.019), B −0.016 (0.009) | 260 / 207.8 |
| Same player, different stat | 629 | 810 | **+0.317 (0.090 date)**; A +0.726 (0.471), B +0.246 (0.063) | **38 / 9.6** |
| Same player, same stat (two rungs) | 15 | — | −0.011 (0.100) | 0 / 0.3 |
| Teammates, both YES | 2,075 | 1,132 | +0.087 (0.063 date); A −0.017 (0.081), B +0.097 (0.072) | 85 / 31.8 |
| Opponents, both NO | 4,131 | — | +0.041 (0.020 naive) | 66 / 49.6 |

The "joint misses / expected" column runs above 1 in most rows because the placed legs as a whole hit 1.5 pp under their asks. Read the ρ column for dependence and the ratio column for size.

- **Independent across games and sports.** Bullet 1's premise holds.
- **The same game is not the unit of dependence; the same player is.** This replicates CLA-178 (0.133, SE 0.024 on Nov–Dec tracked legs) and CLA-268 (+5.2 pp for a same-player add-on when the base hit, −3.9 when it lost), at a larger size on placed legs.
- **Teammate YES–YES** pairs look elevated (2.7× joint misses), but ρ is z 1.4 with date clustering and null in fold A. This is a lead only (game-script or blowout benching). Section 5.3 shows the Dabble version of it.

### 4.2 Why same-player dependence matters even though positive correlation helps "all legs hit"

For a pair that must both hit, positive correlation raises P(both hit) above the product of the marginals. So dependence alone does not lower a clean ticket's chance. It hurts in two other ways:

1. **Protected Picks payout terms.** If a ticket pays with one miss allowed, correlated misses push P(≤1 miss) down. Those terms are not on disk (CLA-296), so report both P(clean) and P(≤1 miss).
2. **The selection is the failure.** Players taken at two or more stats hit below their asks on both legs (−1.6 top, −6.3 secondary). The dependence means one bad read on a player costs two legs at once. The fix is the same as the standing switch-player rule: spread exposure across players.

### 4.3 Wave-level dependence: leg reuse across a day's tickets

Every day's tickets were built from one pool, so a missed leg kills every ticket it sits on.

| | Value |
|---|---|
| Unique legs (summed by day) / ticket-legs | 5,535 / 10,953 |
| Missed unique legs / missed ticket-legs | 808 / 1,648 |
| Missed ticket-legs from legs on 3+ tickets that day | **879 (53.3%)** |
| Missed legs sitting on ≥25% of that day's tickets (days with ≥4 tickets) | 76 |
| Legs above a 40% wave cap (days with ≥5 tickets) | 113 |
| Dec 26 example | 38 tickets; one missed leg on 16 of them; 204 of 248 missed ticket-legs came from 3+-copy legs |

Reuse does not change any one ticket's chance. Expected clean tickets are the same. What it changes is how correlated the wave is: the chance that a whole wave dies together, and so the variance of daily P&L. That makes it a portfolio form of bullet 1, and it backs the wave cap CLA-410 proposed (R3: a leg on at most 40% of a wave).

---

## 5. Two-sided ticket counterfactuals

### 5.1 Drop every flagged leg (all 277 tickets; 20 had ≤1 miss and 4 were clean as placed)

| Rule (drop) | Legs dropped | Misses dropped | **Winners dropped** | Expected misses of dropped (priced) | Unpriced dropped | **Rescued** | Random control (5 seeds) | Lowest-ask control | ≤1 miss after | Mean log multiple forgone |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| `UNIT_DUP` | 1,198 | 226 | 972 | 118.8 | 258 | 1 | 0,0,0,0,0 | 1 | 28 | 0.47 |
| `GAME_ADD` | 7,944 | 1,223 | 6,721 | 835.5 | 1,071 | 108 | 84,90,64,70,59 (73.4) | **101** | 171 (low-ask 178) | 3.28 |
| `GAME_ADD3` | 6,153 | 932 | 5,221 | 644.0 | 855 | 44 | 41,39,22,24,19 (29.0) | **51** | 109 (low-ask 126) | 2.52 |
| `PAD985` | 146 | 0 | 146 | 1.4 | 0 | 0 | — | — | 20 | 0.00 |
| `STDYES_TWIN` | 584 | 121 | 463 | 62.0 | 195 | 7 | 5,4,3,6,4 (4.4) | 5 | 27 | 0.25 |
| `PROT_LT96` | 1,877 | 337 | 1,540 | 207.3 | 0 | **26** | 11,10,12,7,6 (**9.2**) | 18 | 46 (random 35.8) | 0.80 |
| `UNIT_DUP` + `PROT_LT96` | 2,576 | 458 | 2,118 | 265.8 | 258 | 27 | — | — | 54 | 1.03 |
| `UNIT_DUP` + `PAD985` + `STDYES_TWIN` + `PROT_LT96` | 3,233 | 555 | 2,678 | 318.0 | 435 | 36 | — | — | 64 | 1.24 |
| `GAME_ADD` + `PROT_LT96` | 8,179 | 1,250 | 6,929 | 856.4 | 1,071 | 117 | — | — | 178 | 3.36 |

By fold (rescued; ≤1 miss before → after):

| Rule | Fold A (133 tickets) | Fold B (144 tickets) |
|---|---|---|
| `UNIT_DUP` | 1; 13 → 16 | 0; 7 → 12 |
| `GAME_ADD` | 24; 13 → 63 | 84; 7 → 108 |
| `STDYES_TWIN` | 0; 13 → 13 | 7; 7 → 14 |
| `PROT_LT96` | — | 26; 7 → 33 |
| Four-flag combination | 1; 13 → 16 | 35; 7 → 48 |

How to read it:

- **Passed winners dominate every rule.** Even `PROT_LT96`, the best of them, throws away 1,540 winning ticket-legs to remove 337 misses. Its misses run 130 above what the asks implied (337 against 207.3), and that excess is the real gain.
- **`GAME_ADD` is length, not a same-game failure.** Dropping the same number of legs lowest-ask-first rescues 101 tickets and leaves 178 with ≤1 miss, against the rule's 108 and 171. It also forgoes 3.28 nats of multiple per ticket (about 27×), so the rescued tickets would have paid far less.
- **`PROT_LT96` beats both controls**: 26 rescued against 9.2 random and 18 lowest-ask. It is the only flag whose drop is worth more than shortening the ticket.
- **`UNIT_DUP` rescues one ticket.** Tickets carried a median of six misses, so removing 0.8 misses per ticket rarely finishes the job. Its value is in sections 3–4 (accuracy and concentration), not here.
- **Rescued dollars.** These are hindsight figures: the posted or filled multiple times the product of the dropped asks, held to settlement.
  - `PROT_LT96`: 26 tickets, $74.13 staked, about $157.11 back.
  - Four-flag combination: 36 tickets, $125.15 staked, about $325.11.
  - `GAME_ADD`'s $2,923 on $293 is an **upper bound to discard**: its 1,071 unpriced dropped legs count as price 1.00.
  - As placed, the 277 tickets returned about $22.70 on $661.14 (4 clean tickets: $11.86, $7.33, $2.37, $1.14).

### 5.2 The failure the rule does not name: expected misses and big multiples

Ticket calibration at the ask (232 fully priced tickets; Poisson-binomial over the ask of each leg):

| Expected misses at ask | Tickets | Mean expected / actual misses | Expected clean / actual | Expected ≤1 miss / actual |
|---|---:|---|---|---|
| < 1 | 3 | 0.60 / 1.00 | 1.63 / 0 | 2.64 / 3 |
| 1–2 | 7 | 1.51 / 2.00 | 1.50 / 1 | 3.86 / 3 |
| 2–4 | 53 | 3.23 / 3.62 | 2.09 / 0 | 8.83 / 6 |
| ≥ 4 | 169 | 5.75 / 6.89 | 0.60 / 0 | 4.01 / 2 |
| **All** | 232 | — | **5.83 / 1** | **19.3 / 14** |

Brier at the ask: P(clean) 0.00757, P(≤1 miss) 0.03173.

Fill efficiency (82 fully priced tickets with a logged fill price):

| Fair multiple at ask | Tickets | Median filled ÷ fair | Mean (geometric) | Posted ÷ fair | Mean legs per game | Mean add-on share |
|---|---:|---:|---:|---:|---:|---:|
| < 25× | 6 | 1.017 | 1.020 | 1.000 | 2.5 | 52% |
| 25–100× | 22 | 0.923 | 0.766 | 1.017 | 4.0 | 61% |
| 100–1,000× | 36 | 0.692 | 0.677 | 1.024 | 3.5 | 49% |
| ≥ 1,000× | 18 | 0.406 | 0.285 | 1.019 | 7.1 | 69% |

OLS of log filled÷fair (HC0 SE):

| Model | Coefficients (SE) |
|---|---|
| m1: 1, ln fair, add share | 0.966 (0.224), −0.244 (0.036), −0.286 (0.161) |
| m4: 1, ln fair, (ln fair − ln 100)⁺, add share | 0.044 (0.116), **−0.013 (0.028)**, **−0.329 (0.060)**, −0.229 (0.138) |
| m5: m4 without add share, plus leg count | …, −0.024 (0.029), −0.346 (0.062), **+0.0029 (0.0020)** per leg |
| m6: m5 plus add share | …, −0.037 (0.030), −0.333 (0.057), +0.0062 (0.0025), **−0.468 (0.170)** |
| m2: m1 plus duplicate-unit share | dup share +0.512 (0.699), null |
| m3: ln fair, legs per game | legs per game −0.006 (0.008), null |

Reading:

- Below about 100× fair, fills pay their fair multiple. Above it, each nat costs 0.33 nats of fill (about −53% per tenfold).
- The posted multiple is fair at the ask (×1.00–1.02). The haircut is between posted and filled.
- Leg count itself costs nothing at a fixed fair multiple, so 98.5¢ padding is not penalised on price on this panel.
- The add-on share is the one price term with signal: −0.23 to −0.47 per unit share, z 1.7–2.8 depending on whether leg count is held fixed. At the median 50% share that is 11–21% of payout. It is in the direction of bullet 2's "92–96% of face", but it is specification-sensitive and below z 3. It stays a shadow price check.

So the tickets lost because they were built to need 3–7 misses not to happen, at multiples where the fill also gave back 30–70%. The rule's bullets explain only a small part of the losses. The expected-miss budget (P5) is the fix that would actually have raised ticket hit rates, and it agrees with CLA-299: 379 tickets with 2+ expected misses returned $0 on $673.00.

### 5.3 Dabble (16-leg slips): the same-team analog

Source: 40 graded Dabble slips, Nov 28 – Dec 11 (704 legs, 559 "less" and 145 "more"; mean 7.8 events per slip). **Only 24 of the 40 slips are exactly 16 legs.** The rest hold 1–20 legs: earlier builds broke the 16-leg rule, and a pre-delivery lint should have caught them. Dependence by pair kind, against the Dabble mid `pm`:

| Pair kind | Pairs | ρ (naive SE) | Joint misses / expected |
|---|---:|---|---|
| Different event | 3,570 | +0.075 (0.021) | 587 / 414.7 |
| Same event, same team | 176 | **+0.193 (0.094)** | 32 / 23.3 |
| Same event, opposing teams | 265 | −0.043 (0.068) | 40 / 35.7 |

| Most legs from one team on a slip (slips with 12+ legs) | Slips | Misses / expected |
|---|---:|---|
| 1 | 5 | 23 / 23.8 |
| 2 | 23 | 140 / 119.9 |
| 3 | 7 | 58 / 36.9 |
| 4–5 | 3 | 14 / 17.9 |

The cross-event +0.075 is a slate-level effect: days on which the whole board missed its mids, which is a calibration drift and not pair dependence. Teammate "less" legs co-miss when a game runs hot. This is a lead (z ≈ 2, naive SE, 2 weeks): shadow a cap of two legs per team per 16-leg slip (P9) and test it forward.

---

## 6. Fixes: specification

Every item is **shadow-only**. Nothing changes the placer, the pre-bet gate, Dabble delivery or the live model until Blaine has seen it and said yes.

### 6.1 Rules

| Id | Rule | Exact test | Evidence here | Status |
|---|---|---|---|---|
| **P1** | One leg per player per ticket | `count(legs where unit == u) ≤ 1` for every player unit `u`. If the player's safest rung is at its exposure cap, **switch to a different player**; never add a tighter rung or a second stat on the same player | ρ 0.317 (0.090); secondary legs −5.8 (1.1), both folds; without `*PROT` −3.7 (2.5) | Shadow veto; lead for promotion |
| **P2** | YES player prop must be `*PROT` | Block when `side == yes`, the market is a player prop, and the series lacks `PROT` while a `*PROT` series for that stat exists on the slate | 584 placed ticket-legs violated it; −4.6 (1.8); 7 rescues against 4.4 random | **Lint now (standing order)** |
| **P3** | `*PROT` YES counts as a 90%+ leg only at 96¢+ | `PROT_FLOOR_YES` with ask < 0.96 → not a core leg (CLA-394's G1 gate) | −6.7 (0.9) on 959 legs; 26 rescues against 9.2 random, 18 lowest-ask | Already queued elsewhere; confirmed |
| **P4** | Same-game add-on price check | At quote time, `log(quoted multiple) − Σ −ln(mid)` for the ticket with and without the add-on. Flag `ADDON_PRICE_HAIRCUT` if the add-on returns < 0.92 of its own fair multiple | Accuracy null (−0.5 against −0.1); price −0.23 to −0.47 per unit share (z 1.7–2.8) | Shadow telemetry; **do not block** other-player same-game legs |
| **P5** | Expected-miss budget | `P_clean_mid = Π mid_i ≥ 0.35` **and** `fair_mult = 1/Π ask_i ≤ 100`. Above 100×, report predicted fill efficiency `exp(−0.33 · ln(fair/100))` and $ back per $1 at mid | 222 tickets with ≥2 expected misses: 0 clean against 2.69; fills 0.41 at 1,000×+ | Shadow; biggest lever for ticket hit rate |
| **P6** | Protected Picks must be logged | Pre-bet audit returns `BLOCK_PROTECTED_PICKS_UNKNOWN` unless the request payload has Protected Picks on and the fill row records `protected_picks: true` | 230 of 277 tickets lack a true flag | **Lint now (standing order)** |
| **P7** | Wave reuse cap | Within one wave (one `--label`), a leg sits on at most `max(1, floor(0.4 · tickets))` tickets | 53.3% of missed ticket-legs from 3+-copy legs; 113 legs over a 40% cap | Shadow (backs CLA-410 R3) |
| **P8** | Quote collector for bullet 3 | Log **every** quote per RFQ and per re-quote: quote id, created time, yes bid, contracts, and the maker identity if the API exposes it (if not, a quote-id lineage). Also log the re-quote after each leg addition | Untestable today: 67 of 75 fills logged one quote, and no maker id is stored | Collector spec; no betting change |
| **P9** | Dabble team cap (lead) | At most 2 legs per team per 16-leg slip; the slip must stay exactly 16 legs. Fill a freed slot from a different event | Teammate ρ 0.193 (0.094); 3-per-team slips 58 misses against 36.9 | Shadow only |

Rejected as accuracy rules:

- "Avoid same-game legs" for different players: null.
- Dropping 98.5¢+ legs: 79 of 79 hit and there is no per-leg fill penalty.
- Leg-level flag offsets: walk-forward Brier z 0.15.

### 6.2 Pre-bet audit order (pseudocode)

```
for ticket in candidate_tickets:                 # pre-bet, quotes only, no outcomes
    legs = ticket.legs                           # each: ticker, side, series, unit, stat, cls, bid, ask
    reasons = []
    if not ticket.protected_picks_requested:     reasons.append("BLOCK_PROTECTED_PICKS_OFF")            # P6
    for leg in legs:
        if leg.is_player_prop and leg.side == "yes" and "PROT" not in leg.series and prot_twin_exists(leg):
            reasons.append("BLOCK_STD_YES_PROT_TWIN:" + leg.ticker)                                      # P2
        if leg.cls == "PROT_FLOOR_YES" and leg.ask is not None and leg.ask < 0.96:
            reasons.append("WARN_PROT_LT96_NOT_CORE:" + leg.ticker)                                      # P3
    for unit, group in group_by(legs, "unit"):
        if unit_is_player(unit) and len(group) > 1:
            reasons.append("BLOCK_PLAYER_DUP:" + unit)                                                   # P1 (shadow)
    mid = [(l.bid + l.ask) / 2 for l in legs if l.bid is not None and l.ask is not None]
    p_clean_mid = prod(mid); fair_mult = 1 / prod(l.ask for l in legs)
    if p_clean_mid < 0.35: reasons.append("WARN_EXP_MISS_BUDGET")                                         # P5
    if fair_mult > 100:    reasons.append("WARN_FILL_HAIRCUT:%.2f" % exp(-0.33 * log(fair_mult / 100)))   # P5
    for leg in legs:
        if wave_copies(leg) > max(1, floor(0.4 * wave_size)): reasons.append("WARN_WAVE_REUSE:" + leg.ticker)  # P7
    emit shadow row (6.4) with verdict = BLOCK if any BLOCK_* else (WARN if any WARN_* else PASS)
```

### 6.3 Prototype (Python, standard library; **not executed**: Python is refused in this runner)

```python
# cla457_practical_rule_audit.py — shadow audit for the practical-rule post-mortem (CLA-457).
# Pure function; no network, no database, no orders. Unexecuted in the CLA-457 runner.
import math
from collections import Counter, defaultdict

PROT_TWIN_FAMILIES = {
    "KXNBA3PT", "KXNBAAST", "KXNBAPRA", "KXNBAPTS", "KXNBAREB",
    "KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLTD",
}
TEAM_UNITS = ("spread", "game_total", "team_total", "moneyline", "ml", "total")

def series_of(ticker):
    return ticker.split("-")[0]

def is_player_unit(unit):
    part = unit.split("|")[1] if "|" in unit else unit
    return not part.startswith(TEAM_UNITS)

def audit_ticket(ticket, wave_copies=None, wave_size=1, p_clean_floor=0.35, fair_cap=100.0):
    legs = ticket["legs"]
    reasons = []
    if ticket.get("protected_picks") is not True:
        reasons.append("BLOCK_PROTECTED_PICKS_UNKNOWN")
    for lg in legs:
        ser = series_of(lg["ticker"])
        if lg["cls"] == "STD_PROP_YES" and lg["side"] == "yes" and ser in PROT_TWIN_FAMILIES:
            reasons.append("BLOCK_STD_YES_PROT_TWIN:" + lg["ticker"])
        if lg["cls"] == "PROT_FLOOR_YES" and lg.get("ask") is not None and lg["ask"] < 0.96:
            reasons.append("WARN_PROT_LT96_NOT_CORE:" + lg["ticker"])
    units = Counter(lg["unit"] for lg in legs)
    dup_units = sorted(u for u, n in units.items() if n > 1 and is_player_unit(u))
    reasons += ["BLOCK_PLAYER_DUP:" + u for u in dup_units]
    asks = [lg["ask"] for lg in legs if lg.get("ask") is not None]
    mids = [(lg["bid"] + lg["ask"]) / 2 for lg in legs if lg.get("ask") is not None and lg.get("bid") is not None]
    priced = len(asks) == len(legs)
    fair_mult = (1.0 / math.prod(asks)) if priced and asks else None
    p_clean_mid = math.prod(mids) if len(mids) == len(legs) and mids else None
    exp_miss_mid = sum(1 - m for m in mids) if len(mids) == len(legs) else None
    if p_clean_mid is None:
        reasons.append("WARN_UNPRICED_LEG")
    elif p_clean_mid < p_clean_floor:
        reasons.append("WARN_EXP_MISS_BUDGET")
    fill_eff = None
    if fair_mult is not None:
        fill_eff = math.exp(-0.33 * max(0.0, math.log(fair_mult / fair_cap)))
        if fair_mult > fair_cap:
            reasons.append("WARN_FILL_HAIRCUT")
    cap = max(1, math.floor(0.4 * wave_size))
    if wave_copies:
        reasons += ["WARN_WAVE_REUSE:" + lg["ticker"] for lg in legs if wave_copies.get(lg["ticker"], 0) > cap]
    games = defaultdict(int)
    for lg in legs:
        games[lg["game"]] += 1
    verdict = "BLOCK" if any(r.startswith("BLOCK") for r in reasons) else ("WARN" if reasons else "PASS")
    return {
        "schema": "cla457.practical_rule.postmortem.v1",
        "ticket": ticket.get("ticket"), "label": ticket.get("label"), "slate_date": ticket.get("slate_date"),
        "n_legs": len(legs), "n_games": len(games), "max_legs_per_game": max(games.values()) if games else 0,
        "n_player_dup_legs": sum(units[u] - 1 for u in dup_units),
        "n_std_yes_prot_twin": sum(1 for r in reasons if r.startswith("BLOCK_STD_YES")),
        "n_prot_lt96": sum(1 for r in reasons if r.startswith("WARN_PROT_LT96")),
        "n_pad985": sum(1 for a in asks if a >= 0.985),
        "fair_mult_ask": fair_mult, "p_clean_mid": p_clean_mid, "exp_miss_mid": exp_miss_mid,
        "pred_fill_eff": fill_eff,
        "dollars_back_per_1_at_mid": (fill_eff * fair_mult * p_clean_mid) if None not in (fill_eff, fair_mult, p_clean_mid) else None,
        "protected_picks": ticket.get("protected_picks"),
        "reasons": reasons, "verdict": verdict, "shadow_only": True,
    }
```

A jq rendering of the flag logic, which did run, is the ticket stage in `CLA-457_scripts/README.md` (pass 3). The Python above should reproduce its flag counts on `tk457.jsonl`:

| Flag | Count |
|---|---:|
| `UNIT_DUP` | 1,198 |
| `PLAYER_DUP` | 1,127 |
| `GAME_ADD` | 7,944 |
| `PAD985` | 146 |
| `STDYES_TWIN` | 584 |
| `PROT_LT96` | 1,877 |

That parity check is the first test to run once Python is available.

### 6.4 Shadow output schema `cla457.practical_rule.postmortem.v1` (one row per candidate ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla457.practical_rule.postmortem.v1` |
| `ticket`, `label`, `slate_date` | string | Ticket id (or candidate id), wave label, slate date |
| `n_legs`, `n_games`, `max_legs_per_game` | int | Structure |
| `n_player_dup_legs` | int | Legs beyond the first on any player unit (P1) |
| `n_std_yes_prot_twin` | int | Standard YES props with a `*PROT` family on the slate (P2) |
| `n_prot_lt96` | int | `*PROT` YES legs asked under 96¢ (P3) |
| `n_pad985` | int | Legs asked 98.5¢+ |
| `fair_mult_ask` | float | 1 / Π ask |
| `p_clean_mid`, `exp_miss_mid` | float | Π mid and Σ(1 − mid) |
| `p_le1_miss_mid` | float | Poisson-binomial P(≤ 1 miss) at mid (for Protected Picks terms) |
| `pred_fill_eff` | float | exp(−0.33 · (ln fair − ln 100)⁺) |
| `dollars_back_per_1_at_mid` | float | pred_fill_eff × fair_mult × p_clean_mid |
| `addon_price_ratio` | float or null | P4: quoted multiple with the add-on ÷ (without × the add-on's 1/mid); null until the collector exists |
| `wave_max_copies` | int | Highest copy count of any leg in this wave (P7) |
| `protected_picks` | bool or null | As sent in the request |
| `quotes_seen` | int or null | P8 collector |
| `reasons` | array | Codes from 6.2 |
| `verdict` | string | `PASS` / `WARN` / `BLOCK` (shadow) |
| `shadow_only` | bool | always true |

Per-leg companion row `cla457.practical_rule.leg.v1`: `ticket, ticker, side, cls, unit, game, ask, bid, mid, rank_in_unit, rank_in_game, flags[]`. Outcomes are joined only after settlement, and only for slates Blaine has released for research.

---

## 7. Promotion criteria

Under the standing orders, nothing goes live until Blaine has seen it and said yes. On top of that:

1. **Lint items (P2, P6).** These enforce existing standing orders and need no edge test. They need Blaine's yes to wire into the pre-bet audit, a replay showing they flag exactly the 584 / 230 cases above, and zero false blocks on the 47 tickets logged with Protected Picks on and no standard YES.
2. **Construction vetoes (P1, P7, P9)** each need all of:
   - (a) forward data from slates **after Blaine releases them**, not Dec 27+ under the current seal;
   - (b) on unique legs, the vetoed group's hit − mid gap against the kept group at **date-clustered t ≥ 3.0**, the same sign in both forward halves, and at least 300 vetoed legs on 10+ dates;
   - (c) a **passed-winner check**: winners removed ÷ misses removed must beat the same ratio for an equal-size lowest-ask drop on the same tickets;
   - (d) for P1, a ticket-level P(≤1 miss) gain over the switch-player alternative;
   - (e) one untouched holdout block of slates before any sign-off.
3. **Budget item (P5).** Forward ticket calibration at the mid in P(clean) bands, with observed ÷ expected clean in [0.7, 1.3] on at least 60 tickets. Realised $ back per $1 must be no worse than the as-placed tickets of the same waves. Paper-test on single contracts and small tickets first.
4. **Price check (P4).** A collector-based test with at least 50 paired quotes (with and without the add-on) and t ≥ 3.0 on the log ratio before the 0.92 threshold means anything.
5. **Multiple-testing ledger.** This brief made about 40 looks:
   - 7 flags × 3 folds of leg cells;
   - 9 control cells;
   - 11 ticket rules with 3 controls;
   - 9 pair kinds × 3 folds;
   - 6 fill models;
   - 1 walk-forward;
   - 2 Dabble tables.

   Enter them all. Only two cells clear 3 in-sample, and both were found after earlier briefs pointed at them:
   - the `UNIT_DUP` secondary-leg gap including `*PROT` legs (z 5.3 overall, z 4.3 in fold B; without sub-96¢ `*PROT` it is only z 1.5);
   - the `PROT_LT96` gap.

   The same-player correlation clears 3 (ρ 0.317, z 3.5; fold B z 3.9).

---

## 8. Caveats

- **Thin and late.** `*PROT` exists only from Dec 20, so P2 and P3 rest on 6 slate dates (fold B), and duplicate-unit legs on 8. NCAAF has 13 ticket-legs and MLB none: "not shown" there, not "passed".
- **Unpriced legs.** 1,472 ticket-legs have no ask. Leg tables use priced legs only, and calibration uses the 232 fully priced tickets. Rescue counts include unpriced legs as outcomes but cannot price them.
- **Fill price** is logged on only 99 of 277 tickets, and 82 of those are fully priced. The fill model's coefficients are in-sample on 82 tickets.
- **Timing.** Some placed legs were bought in-game (CLA-410 found 14% of NFL misses above ask came from in-game buys). The panel does not mark timing for all sports, so a few "pre-game" cells include live buys.
- **Team inference** for teammate pairs uses the ticker prefix (team code at the start of the player token). It can misassign two-letter against three-letter codes in a few NFL games.
- **Dabble sample** is two weeks (Nov 28 – Dec 11), with naive SE.
- **Cash-outs** are excluded from all returns (see the `legs_all.jsonl` trap); returns are held to settlement at the logged fill multiple.
- **The Dec 27 shadow files** registered by CLA-268 and CLA-299 stay ungraded under the holdout seal.

---

## 9. Reproduction

All extracts and outputs are in `research/claude_architect/reports/CLA-457_scripts/`. `README.md` there lists every jq program body in run order.

| File | Rows | Content |
|---|---:|---|
| `legs457.jsonl` | 10,953 | Placed ticket-legs (CLA-269 audit rows + CLA-206 stage fields + `pl`, `stat`) |
| `fills_raw.jsonl` | 520 | Fill-time ledger fields per matched row (no outcome fields) |
| `fills_by_ticket.jsonl` | one per ticket id | First non-null fill price, posted and filled multiple, Protected Picks flag |
| `tk457.jsonl` | 277 | Ticket rows with legs, ranks and flags (the shadow-row precursor) |
| `p1_ticket_cf.json` | 33 | Ticket counterfactuals by rule and fold |
| `p2_flag_cells.json` | 21 | Leg cells by flag and fold |
| `p3_dup_controls.json` | 1 | Duplicate-unit control cells |
| `p4_pair_corr.json`, `p9_kalshi_teammates.json`, `p10_corr_folds.json` | — | Pair dependence |
| `p5_rescue_controls.json` | 5 | Random and lowest-ask controls |
| `p6_fill_eff.json` | 82 rows | Fill efficiency rows and bands |
| `p7_reuse.json` | 21 days | Wave reuse |
| `p8_dabble_pairs.json`, `p13_dabble_team_conc.json` | — | Dabble |
| `p11_walkforward.json` | 1 | Walk-forward Brier |
| `p12_ticket_calib.json` | 1 | Ticket calibration |

Related briefs:

- CLA-178 / CLA-211: walk-forward of the same rule.
- CLA-206: stage telemetry.
- CLA-268 / CLA-299: prototype and sequencer.
- CLA-296: ticket status row and holdout lock.
- CLA-394: 96¢ gate.
- CLA-410 / CLA-424: leg reuse.
