# CLA-037 — Time-Staggered Correlated Core + Protected Star-Floor Booster Engine (spec)

## Executive summary

1. **The structure is sound; the booster block as bought on Dec 26 is not yet a 95% block.** Blaine's 32-leg ticket `5VBCUX` ($14.88 → $2,173.91, 146.09×) is about 20 NFL yardage legs in two games (the core: 19 open plus one already won when I read it) plus 12 NBA Protected points legs in five later games (the boosters). The 12 boosters were priced 0.85–0.93 (mean 0.897), so the market itself rates the booster block a 27% parlay, not a near-lock.
2. **No Protected YES bucket in the repo has realised 95%.** On unique placed NBA Protected YES legs (Dec 21–25), ask 0.90–0.99 hit 220/249 = 88.4% (Wilson 83.8–91.8%) and ask 0.80–0.89 hit 189/226 = 83.6%. Protected points, the family all 12 boosters come from, was the worst: 27/34 = 79.4% at ask 0.90+ and 40/54 = 74.1% at 0.80–0.89. "Unbreakable star floor" is a hypothesis to certify, not an observed class.
3. **Protected Picks cut injury wipe-outs by a factor of about 3.5, and that is all they do.** For 32 star-floor legs, the chance that an in-game exit kills the ticket falls from 15.7% to 4.2% (star-starter prior) or from 39.5% to 11.8% (the repo's market-population rate). Protection covers a first-half exit only. It does not lower the line, cover a second-half exit, cover a blowout benching, or cover a receiver whose quarterback leaves.
4. **Protection is priced above its value for sturdy stars.** Measured Protected-minus-standard basis is +1.7c on the ask and +0.5c on the mid, against a fair value of about 1.06c at the population exit rate and about 0.37c for a healthy star. Protection is worth most on exactly the players a star-floor whitelist excludes. Route each booster to Protected only when the quoted premium is at or below a cap (§8).
5. **The ticket's price already charges for the core's correlation.** The fill price was 0.68% per contract against an independent product of leg mids of 0.25–0.34%, so the maker charged 2.0–2.7× the independent product. My rough estimate of the true dependence lift for this stack is 1.3–1.6×. At market-calibrated legs the ticket is likely negative EV; the break-even condition is that the boosters truly hit 92–97% each (§1.4). That is the quantitative meaning of "95%+ boosters".
6. **Hardest-first ordering is correct and costs nothing.** 78% of this ticket's log-risk sits in the NFL core, which settles first. If the core clears, the ticket is worth about $587 at market prices (39× stake) with only high-probability legs left; in the reverse order the mid-slate value would be about $20. Ordering does not change EV; it creates a sellable state.
7. **When to sell at that checkpoint has a closed form.** Sell beats hold in EV when the bid exceeds Π(p_true/p_market) of fair value: 58% of fair if the boosters behave like December's Protected YES legs, never if they are truly 96% legs priced at 93c. On a ~$580 bankroll, log utility sells most of the position unless the boosters are certified (§7.4).
8. **Whitelist (§6):** three tiers gated on role, health, a floor ratio, a 24-minute blowout test, foul rate, free-throw/rim share, stat family, market price and Protected basis. L30 hit history enters only as a shrunk estimate: 30/30 alone has a 95% lower bound of 88.6%. Under the proposed price gates, today's 12 boosters are 0 Tier S, 8 Tier A and 4 in the trap band.
9. **Ship order:** shadow-log the whitelist and the Protected/standard quote basis first (no money, no production change), certify Tier S at N ≥ 300 graded legs with a Wilson lower bound ≥ 93%, then allow Tier S into live boosters. Until then, cap boosters at 6 per ticket and size at or below quarter-Kelly.
10. **Not verified:** the ticket was still open when this was written; no script could be executed in this session, so there is no copula simulation and every probability is closed-form or hand arithmetic; injury exit rates for stars, NFL Protected rules, and how a scalar-settled leg flows through a combo payout are unconfirmed (§13).

---

## 0. Scope, labels and session limits

**Author and date.** Claude Architect (Worker 2), 2026-12-26 PT, brief CLA-037.

**Status.** Spec only. Nothing is wired, placed, sold or committed. The only files written are this report and one unused helper script under `CLA-037_scripts/`.

**Evidence labels.**

| Label | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file in this session |
| **[X]** | Exploratory count I made in this session on a derived file other studies have already examined. Descriptive, not out-of-sample |
| **[C]** | Closed-form arithmetic from stated inputs |
| **[H]** | Hypothesis or design choice that must pass §10 before it is trusted |
| **[P]** | Prior from general knowledge, not checked against repo data |

**Data used.** `research/live_tracker/latest.json` (ticket legs and live mids, snapshot read about 2:08 PM PT Dec 26), `research/results_grading/dec25_final_postmortem.md`, `research/freebuff_runs/fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no.md`, `research/loss_autopsy/legs_all.jsonl` (placed ticket-legs with grades), `research/slate_planner/2026-12-26_leg_pool.csv` (tip times), CLA-001, CLA-002, CLA-003, CLA-005, CLA-007 and `research/MODEL_BLUEPRINT.md`. No database, WAL or snapshot was opened. No service, monitor or trading API was touched. No environment variable was read.

**Limits and disclosures.**

- **No script execution.** Python and awk commands were not permitted in this session. Counts come from `grep`/`sort`/`uniq` pipelines; products and powers come from shell integer arithmetic and hand logarithms, each cross-checked once against the other (Appendix B). I could not run a copula, a bootstrap, or any join that needs code. `CLA-037_scripts/extract_ticket.py` was written and never run.
- **One early search was broader than it should have been.** A recursive filename-filtered `grep` from the repository root (extensions `.md .json .py .txt .yaml .yml` only) traversed `data/` and returned receipt JSON names. The extension filter means no database file was opened. All later reads were single files.
- **The ticket is open.** Every number about `5VBCUX` is a pre-settlement snapshot. The live tracker file is rewritten every few minutes and two reads of it disagreed slightly (§1.1).
- **Player names and teams** are quoted exactly as they appear in the tickers and titles.

---

## 1. The Dec 26 ticket, decomposed

### 1.1 Facts [V]

| Field | Value |
|---|---|
| Combo ticker | `KXMVECROSSCATEGORY-S20266GDIXDF7GUCE33G6-VKA5VBCUX` |
| Filled | 2026-12-26 21:47:40Z (1:47 PM PT), manual (no receipt, no order id in the tracker) |
| Stake | $14.8808 including a $0.9678 fee |
| Contracts / maximum payout | 2,173.91 / $2,173.91 (146.09×) |
| Price per contract | 0.6845c with fee, 0.6400c before fee [C] |
| Legs | 32; all 31 listed open legs are YES |
| Tracker state | One record showed 32 open and `hit_pct` 0.3357% (EV $7.30). A second record, read minutes later, showed 31 open and 1 won, `hit` 0.2502% |

The product of the 31 open leg mids I read is 0.2502% [C], which reproduces the second record exactly. The leg that had already won is not named in the open list; it is presumably a CIN@IND leg because that game was in progress (Samaje Perine 80+ rushing yards showed a live mid of 0.995).

### 1.2 The three blocks [V for legs and mids, C for products]

| Block | Legs | Series | Live mids | Mean mid | Product of mids | Share of ticket log-risk |
|---|---|---|---|---|---|---|
| Core 1: CIN@IND, in progress by the 2:08 PM read and, by inference, at the fill | 8 open (+1 presumed won) | Standard `KXNFLPASSYDS`, `KXNFLRECYDS`, `KXNFLRSHYDS` | 0.615–0.995 | 0.793 | 14.37% | 32.4% |
| Core 2: WAS@MIN | 11 | Protected `KXNFL*PROT` | 0.73–0.85 | 0.780 | 6.45% | 45.8% |
| Boosters: 5 NBA games tipping 2:00, 3:00, 4:00, 5:00, 7:30 PM PT | 12 | Protected `KXNBAPTSPROT` | 0.85–0.93 | 0.897 | 27.01% | 21.9% |
| All 31 open legs | 31 | | | | 0.2502% | 100% |

Log-risk share is −ln(block product) ÷ −ln(ticket product). The two NFL games carry 78.1% of it.

Core legs:

- CIN@IND (standard): Joe Burrow 200+ pass yds 0.775; Anthony Richardson Sr. 150+ pass yds 0.785; Ja'Marr Chase 50+ rec yds 0.705; Mike Gesicki 15+ rec yds 0.715; Tee Higgins 40+ rec yds 0.615; Tyler Warren 30+ rec yds 0.865; Samaje Perine 80+ rush yds 0.995; Jonathan Taylor 40+ rush yds 0.885.
- WAS@MIN (Protected): Kirk Cousins 200+ pass yds 0.785; Jayden Daniels 150+ pass yds 0.74; Justin Jefferson 50+ rec yds 0.785; T.J. Hockenson 25+ rec yds 0.80; Antonio Williams 20+ rec yds 0.795; Chig Okonkwo 15+ rec yds 0.775; Stefon Diggs 25+ rec yds 0.73; Aaron Jones Sr. 20+ rush yds 0.765; Jordan Mason 25+ rush yds 0.78; Jacory Croskey-Merritt 30+ rush yds 0.775; Jayden Daniels 10+ rush yds 0.85.

Booster legs (all Protected YES points):

| Game (tip PT) | Leg | Live mid |
|---|---|---|
| IND@UTA (2:00 PM) | Pascal Siakam 15+ | 0.855 |
| IND@UTA | Keyonte George 10+ | 0.915 |
| IND@UTA | Lauri Markkanen 10+ | 0.90 |
| NOP@BKN (3:00 PM) | Trey Murphy III 10+ | 0.865 |
| NOP@BKN | Michael Porter Jr. 10+ | 0.905 |
| TOR@ORL (4:00 PM) | Desmond Bane 10+ | 0.93 |
| TOR@ORL | RJ Barrett 10+ | 0.93 |
| PHX@DAL (5:00 PM) | Cooper Flagg 20+ | 0.905 |
| PHX@DAL | Devin Booker 20+ | 0.875 |
| PHX@DAL | Miles Bridges 10+ | 0.85 |
| MEM@LAC (7:30 PM) | Brandon Ingram 10+ | 0.905 |
| MEM@LAC | Cedric Coward 10+ | 0.93 |

The three IND@UTA mids were read about eight minutes after tip, so they are in-game prices. None of the 12 has a mid of 0.94 or higher.

### 1.3 The price already includes a correlation charge [C]

| Quantity | Value |
|---|---|
| Fill price, with fee | 0.6845% |
| Independent product of leg mids (two tracker reads) | 0.2502% to 0.3357% |
| Fill price ÷ independent product | 2.0× to 2.7× |
| Tracker EV at independence | $5.44 to $7.30 on $14.88 |

A same-game yardage stack is positively dependent, so the independent product understates its joint probability; CLA-001 finding 6 records the same weakness in the tracker's `hit_pct`. The maker knows this and charged for it. The ticket is positive EV only if the true joint probability is above 0.6845%, which means dependence (or leg mispricing in Blaine's favour) must lift the joint by 2.0–2.7× over the independent product.

How much lift is plausible? I could not simulate, so this is a first-order estimate, labelled [H]:

- The stack has nine quarterback-to-own-receiver pairs (Burrow with Chase, Gesicki, Higgins; Richardson with Warren; Cousins with Jefferson, Hockenson; Daniels with Williams, Okonkwo, Diggs). CLA-002 Appendix C carries an unmeasured prior of +0.35 ± 0.15 latent correlation for that pair type, and its §1.2 table gives joint ÷ product of 1.033 at ρ = 0.25 and 1.089 at ρ = 0.58 for two legs at p = 0.80. Interpolating to about 1.048 per pair, nine pairs give roughly 1.5×.
- Offsetting pairs exist: two Minnesota backs on the same ticket (Jones and Mason share carries), and same-team rush-yards legs alongside pass-yards legs (opposite game scripts).
- Net plausible lift: 1.3–1.6×, against the 2.0–2.7× required.

At market-calibrated legs the ticket therefore returns roughly 50–80 cents per dollar. The caveats are material: the mids were read 20 minutes after the fill while one game was live, the 0.35 prior is unmeasured, and pair effects do not multiply exactly.

### 1.4 What the boosters must truly be for break-even [C]

Hold the NFL legs at their mids (19 open legs, independent product 0.9265%) and apply a dependence lift u to the core. Break-even needs P(core) × P(boosters) ≥ 0.6845%.

| Core dependence lift u | P(core) | Booster block must hit | Per booster (12 legs) |
|---|---|---|---|
| 1.0 (independent) | 0.93% | 73.9% | 97.5% |
| 1.5 | 1.39% | 49.3% | 94.3% |
| 2.0 | 1.85% | 36.9% | 92.0% |
| 2.74 | 2.54% | 27.0% | 89.7% (the market's own price) |

This is the design target in one table. With a realistic lift of 1.5, the ticket breaks even only if each booster is a true 94% leg bought at about 90c. A booster block that behaves like December's Protected YES legs (§2.2) loses the ticket's edge several times over.

---

## 2. What the repo's evidence says about Protected YES

### 2.1 Contract mechanics [V]

From `dec25_final_postmortem.md:52-60, 92`:

- A Protected player prop resolves to the pregame fair price **only if the player enters in the first half and does not enter after halftime, unless the player has already hit the number.**
- An inactive player, or an active player who never takes the court, settles at a fair price on the standard market too (Rui Hachimura 25+ points, standard series, settled at scalar 0.09).
- Protection does not lower the stat line. Stephen Curry played 30 minutes and finished at 28 PRA; his Protected 30+ PRA YES lost. Kenrich Williams played 28 minutes and scored 2; his Protected 5+ points YES lost.

So the only event where Protected and standard differ is a **first-half exit before the line is reached**. A did-not-play is a fair-price settlement on both.

### 2.2 Realised hit rates

**Unique placed Protected YES legs, Dec 21–25 [X].** Source `research/loss_autopsy/legs_all.jsonl`, deduplicated on (ticker, ask band, result). These legs were selected by the bot's gates or by hand, on four to five slates, with heavy game clustering.

| Family | Ask 0.80–0.89 | Ask 0.90–0.99 |
|---|---|---|
| Points `KXNBAPTSPROT` | 40/54 = 74.1% | 27/34 = 79.4% (Wilson 63.2–89.7%) |
| Rebounds `KXNBAREBPROT` | 63/72 = 87.5% | 107/118 = 90.7% (Wilson 84.1–94.7%) |
| Assists `KXNBAASTPROT` | 32/36 = 88.9% | 43/50 = 86.0% |
| Threes `KXNBA3PTPROT` | 48/55 = 87.3% | 38/41 = 92.7% |
| PRA `KXNBAPRAPROT` | 6/9 | 5/6 |
| **All NBA Protected YES** | **189/226 = 83.6%** | **220/249 = 88.4% (Wilson 83.8–91.8%)** |
| Voids (excluded) | 2 | 6 |

Ask 0.70–0.79: 19/30 = 63.3%. NFL Protected YES, all asks: 37/52 = 71.2% (pass yards 7/10, receiving yards 15/20, receptions 7/11, rush yards 5/6, pass TDs 1/3, TDs 2/2).

**Corroboration from other studies [V].**

| Finding | Source |
|---|---|
| Protected YES at ask 0.90–0.95: taker ROI −8.27% (CI −14.6% to −2.3%, n = 185, 3 dates). Ask 0.80–0.95: −6.84% (n = 403) | FBQ-626 §5, cells A09, A10 |
| Same result excluding MIA@BOS: −7.88% (n = 188) | FBQ-626 §8, cell C01 |
| Dec 25 Protected YES props: 181/218 slots = 83.0% vs ask 88.0%; unique 90/105 = 85.7% vs 88.5% | post-mortem line 111 |
| Dec 25 NBA points (all tiers): 87/107 slots = 81.3% vs ask 83.7%; unique 25/32 = 78.1% vs 84.9% | post-mortem line 152 |
| YES legs at ask 0.90–0.96, any series: 90.0–92.1% hit vs 91.4–92.4% ask | CLA-007 §2.2(h) |
| The best NBA prop legs in the tracker realise 92–95% | CLA-007 summary item 6 |

Reading: the 80–89c Protected band is a trap, as the brief says. The 90–99c band is better and still below its price. Nothing in the data is a 95%+ Protected YES class, and Protected points is the weakest family on both bands.

### 2.3 Pricing basis: Protected versus standard [V]

FBQ-626 §2–§4, 506 paired legs on 4 dates:

| Quantity | Value |
|---|---|
| Ask basis, Protected minus standard twin | +1.70c (CI 1.32–2.35); +1.79c in ask 0.80–0.95 |
| Mid basis in ask 0.80–0.95 | +0.53c (CI 0.07–1.37) |
| Spread | 4.90c Protected vs 2.29c standard |
| Break-even value of the first-half protection | 1.01–1.02c |
| Net routing advantage of the standard twin | 0.76c (CI 0.33–1.49) |
| P(first-half-only settlement), 60,000 finalised NBA Protected markets, 43 dates | 1.173% |
| P(did not play), same population | 4.008% |
| Local placed Protected legs: first-half settlements | 5 of 472 = 1.06%; plus 3 cancellations |

At single-leg taker prices the Protected leg costs about 0.76c more than the protection is worth. Inside an RFQ combo the maker sets the price and the premium actually paid is unknown; §8 specifies how to measure it.

### 2.4 The names on today's ticket [X]

Seven of today's twelve player-lines also appear in the Dec 21–25 placed set. Booker 20+ hit twice (asks 0.87–0.90), Flagg 20+ twice (0.83, 0.90), Bane 10+ (0.94), Coward 10+ (0.94–0.96), Bridges 10+ (0.85) and Siakam 15+ (0.85) once each. **Brandon Ingram 10+ points Protected missed on Dec 21 at asks of 0.93–0.95.** Eight hits in nine player-games is an anecdote, not a rate.

Other 10+ and 15+ Protected points misses at asks of 0.90 or more in the same five days: Ayo Dosunmu 10+ (0.92–0.95), Julius Randle 15+ (0.92–0.93), Deni Avdija 15+ (0.93), Yaxel Lendeborg 10+ (0.92–0.93), Jaden McDaniels 10+ (0.90) and Paul George 10+ (0.94; 6 points in 25 minutes). These are the same kind of leg as today's boosters: a 10+ or 15+ points floor on a starter, priced 90–95c.

---

## 3. Injury wipe-out math: 32 legs with and without Protected Picks

### 3.1 Model [C]

For one leg on one player-game:

| Symbol | Meaning |
|---|---|
| d | P(player does not play). Fair-price settlement on both series; not a wipe-out |
| π₁ | P(player exits in the first half, does not return, and had not yet reached the line). This is the event Protected converts from a loss to a fair-price settlement |
| π₂ | P(player exits for good in the second half before reaching the line). A loss on both series |
| m | P(plays a normal game and finishes short). A loss on both series |
| f | Pregame fair price of the leg |

Injury-loss hazard per leg: **h_STD = π₁ + π₂** on standard, **h_PROT = π₂** on Protected.

For n legs on distinct players with independent exits:

- P(injury wipe-out) = W = 1 − Π(1 − hᵢ)
- Survival ratio, Protected over standard = Π(1 − π₂ᵢ)/(1 − π₁ᵢ − π₂ᵢ) ≈ exp(Σ π₁ᵢ)
- P(at least one protected settlement) = 1 − Π(1 − π₁ᵢ). Each one pays the leg at f instead of 1.

### 3.2 Parameters

| Parameter | Value | Label | Basis |
|---|---|---|---|
| π₁, market population | 1.17% | [V] | FBQ-626 §2: 1.173% of 60,000 finalised NBA Protected markets settled first-half-only. Includes bench players and coach's decisions |
| π₁, healthy star starter | 0.4% | [P] | My prior. Not measured for any whitelist |
| π₁, midpoint | 0.8% | [P] | |
| π₂ for a star-floor line | π₁ ÷ 3 | [P] | Assumes second-half exits are as frequent as first-half exits and the line is already reached in 70% of them (10% at a first-half exit) |
| π₂ for a core line (QB 200+, WR 50+) | 0.67 × π₁ | [P] | Same assumption with the line reached in only 35% of second-half exits |

Only the first row comes from data. The comparison between Protected and standard is robust to the level of π₁; the absolute numbers are not.

### 3.3 Result: 32 star-floor legs [C]

| π₁ | h_STD | h_PROT | Wipe-out, all standard | Wipe-out, all Protected | Reduction | P(≥1 protected settlement) |
|---|---|---|---|---|---|---|
| 0.4% | 0.533% | 0.133% | **15.7%** | **4.2%** | ÷3.8 | 12.0% |
| 0.8% | 1.067% | 0.267% | **29.1%** | **8.2%** | ÷3.5 | 22.7% |
| 1.17% | 1.56% | 0.39% | **39.5%** | **11.8%** | ÷3.4 | 31.4% |

The same for a 12-leg booster block:

| π₁ | Wipe-out, 12 standard | Wipe-out, 12 Protected | Survival ratio |
|---|---|---|---|
| 0.4% | 6.2% | 1.6% | 1.049 |
| 0.8% | 12.1% | 3.2% | 1.101 |
| 1.17% | 17.2% | 4.6% | 1.152 |

Reading: on a 32-leg ticket, Protected Picks remove about three quarters of the in-game injury wipe-out risk. In absolute terms that is 11 to 28 points of ticket survival, depending on which exit rate is right. The price is a 12–31% chance that at least one leg settles at about 0.90 instead of 1, which trims the payout by about 10% each time.

### 3.4 Blaine's actual mix [C]

12 NBA Protected star-floor legs, 11 NFL Protected core legs, 9 NFL standard core legs, all at π₁ = 0.8% (NFL skill-position exit rates are probably higher; this understates the NFL share):

| Version of the same 32 legs | Injury wipe-out |
|---|---|
| All standard | 32.8% |
| As bought (23 Protected, 9 standard) | 19.1% |
| All Protected | 13.0% |

The nine standard CIN@IND legs carry 57% of the remaining hazard. That game was already in progress, which shortens their exposure, so 19.1% is an upper figure for this particular ticket. Daniels' two legs are treated as independent; that overstates the count slightly.

### 3.5 What protection costs [C from V inputs]

Fair value of protection on one leg = π₁ × f.

| Player type | π₁ | f | Fair value | Measured ask basis | Measured mid basis |
|---|---|---|---|---|---|
| Market population | 1.17% | 0.90 | 1.06c | 1.70–1.79c | 0.53c |
| Healthy star starter | 0.4% | 0.93 | 0.37c | 1.70–1.79c | 0.53c |

Effect on the EV of a 12-booster block, Protected relative to standard, per leg (1 + π₁)/(1 + δ/f) with f = 0.92:

| Premium δ paid | π₁ = 0.4% | π₁ = 1.17% |
|---|---|---|
| 1.79c (single-leg ask basis) | 0.832 (−16.8%) | 0.912 (−8.8%) |
| 0.53c (mid basis) | 0.979 (−2.1%) | 1.073 (+7.3%) |

Protection is a survival purchase. It is roughly fair at the mid basis and expensive at the ask basis, and it is worth least on the sturdy players a star-floor whitelist selects. The justification for buying it anyway is not EV. It is that a ticket still alive at the mid-slate checkpoint is worth 39× the stake and can be sold (§7), whereas a ticket killed by a first-quarter ankle is worth nothing.

### 3.6 What protection does not cover

| Failure | Covered? | Evidence |
|---|---|---|
| First-half exit before the line | Yes, at fair price | rule text [V] |
| Second-half exit before the line | No | rule text [V] |
| Blowout benching | No | Dec 25 MIA@BOS 85–131: Giannis 8+ rebounds Protected missed with 7 in 28 minutes on 10 tickets; Klay Thompson 19 minutes [V] |
| Low minutes or a cold night | No | Bennett Stirtz, 18 minutes, missed on seven markets; Paul George 10+ at 0.94 scored 6 [V] |
| A teammate's exit | No | A quarterback leaving early settles his own Protected leg at fair price. His receivers' legs stay live at a fraction of their probability |

The last row matters most for the core. With four quarterbacks in the stack and a per-start early-exit rate near 2.5% [P], P(at least one quarterback leaves) = 1 − 0.975⁴ = 9.6% [C]. If six in ten of those cost at least one receiver leg [P], that is an unprotectable 5.8% hit, about the size of the whole protected residual. Cap the number of quarterback trees per ticket (§5.3).

---

## 4. Architecture

```
candidate legs (pool CSV + Protected/standard twins + quotes at T−60 min)
        │
        ├─► Module A  Correlated core builder      → core block, P_core band, correlation capture ratio
        ├─► Module B  Star-floor booster whitelist → tier S / A / trap, p_boost, star-floor rank
        ├─► Module D  Protection router            → Protected or standard per leg, premium paid
        │
        └─► Module C  Time-stagger scheduler       → leg order, checkpoints T1..Tk, value path, sell thresholds
                                │
                                ▼
        ticket plan JSON + report card (§9)  →  existing preplacement gate (unchanged)  →  placement
                                │
                                ▼
        shadow tape: per-checkpoint leg prices, sell quotes, outcomes  →  §10 validation
```

Everything is additive and read-only with respect to production. Proposed home: `parlay_lab/star_floor/` (`core.py`, `whitelist.py`, `stagger.py`, `protect.py`, `plan.py`, `shadow.py`). It consumes the CLA-002 joint engine for P_core when that exists and falls back to the pair-product approximation in §5.2 until then. It honours the CLA-007 family cap and safest-rung rule unchanged.

One quantity ranks tickets: **booster-adjusted survival** `P_ticket = P_core(low band) × Π p_boost,i`, reported next to the price paid. One quantity ranks boosters: `p_boost` (§6.3).

---

## 5. Module A — correlated core builder

### 5.1 What a core is

A core is one or two **quarterback trees** in games that end before most boosters tip. A tree is a quarterback passing-yards floor plus floors for his WR1, WR2 and tight end. Legs in a tree share one physical driver (pass volume), so in hit orientation they are positively dependent.

### 5.2 Joint probability [C, formula from CLA-002 Appendix A]

One factor per tree, Zᵢ = √ρ·F + √(1−ρ)·eᵢ:

`P(tree) = ∫ Πᵢ Φ((Φ⁻¹(pᵢ) − √ρ·f)/√(1−ρ)) φ(f) df`

Until the CLA-002 engine exists, report the first-order pair product, and label it an approximation:

`P(tree) ≈ Π pᵢ × Π_{i<j} (1 + φᵢⱼ·√((1−pᵢ)(1−pⱼ)/(pᵢpⱼ)))`

with φ taken from the latent ρ of the pair type. Per CLA-002 §5.3 the gating value uses the **low end** of the ρ band; the high end is reported and never gated on.

| Pair type | Latent ρ, hit orientation | Status |
|---|---|---|
| Quarterback pass yards with own receiver yards | +0.35 ± 0.15 | [P], CLA-002 Appendix C. Gate at +0.20 |
| Same player, different stat (NFL) | +0.583 | measured in aggregate (CLA-002 §5.1); the quarterback pass-with-rush sign is not verified |
| Game total with a player over (NFL) | +0.094 (0.06–0.12) | measured |
| Teammates, same stat (NFL) | −0.003 | measured; two backs in one backfield are likely negative and unmeasured |
| Different games | 0 | measured within ±0.02 |

### 5.3 Core rules

| # | Rule | Reason |
|---|---|---|
| C1 | At most 2 quarterback trees per ticket, at most 5 legs per tree | Caps the unprotectable quarterback-exit hazard (§3.6) and the maker's stacking charge |
| C2 | Never two running backs from one backfield | They split one pool of carries. `5VBCUX` holds Jones 20+ and Mason 25+ |
| C3 | A same-team rush-yards YES may sit with that team's pass-yards YES only if its own price is ≥ 0.90 | Opposite game scripts |
| C4 | One rung per player-stat family | CLA-007 family cap [V] |
| C5 | Every core leg ≥ 0.70; mean core price ≥ 0.78 | Below this the core's own hit rate makes the checkpoint too rare to matter (§7.2) |
| C6 | Rush-yards legs are capped at 1 per tree until re-tested | Dec 25: rush yards 16/22 slots and 9/13 unique against ~88c asks; receiving yards 82/82 and passing yards 19/20 [V]. One slate, low confidence |
| C7 | No leg in a game that has already started | Dec 25 live-priced legs hit 15/18 = 83.3% vs an 88.2% ask [V], small sample. `5VBCUX` appears to have been filled with CIN@IND in progress (inferred from the 0.995 mid and the already-won leg; kickoff time not checked) |
| C8 | **Correlation capture ratio ≥ 1.0** | See below |

**Correlation capture ratio.** `CCR = (P_ticket,low ÷ Π pᵢ) ÷ (price paid ÷ Π askᵢ)`. The numerator is our conservative dependence lift; the denominator is the maker's. Below 1.0 the maker has charged more for the correlation than we can defend. For `5VBCUX` the denominator is 2.0–2.7 and my numerator is 1.3–1.6, so CCR ≈ 0.5–0.8: fail.

**Quote probe.** Before placing, request three quotes back to back: core only, boosters only, full ticket. `M_full ÷ (M_core × M_boost)` shows what the maker charges for combining blocks. Re-quote the core without each C2/C3 leg; if dropping a leg raises fill-to-fair, drop it.

---

## 6. Module B — star-floor booster whitelist

### 6.1 Honest starting point

A leg that is truly 95–98% is normally priced 95–98c. The brief asks for 90–98% boosters; the data say legs priced 90–95c hit 85–92%. So the whitelist has two jobs: find legs whose **price** is already ≥ 0.94 and confirm nothing is wrong with them (Tier S), and find the minority of 90–94c legs that are underpriced floors (Tier A), which is the harder and unproven claim.

### 6.2 Hard gates [H; thresholds are starting values]

| Gate | Tier S "unbreakable" | Tier A "floor" | Evidence or reason |
|---|---|---|---|
| G1 Role | Started ≥ 9 of last 10; L10 mean minutes ≥ 30; L10 minimum ≥ 24 | Started ≥ 8 of 10; L10 mean ≥ 28 | Low-minute and bench YES legs missed together on Dec 25 [V] |
| G2 Health | No tag on the latest official report; ≥ 5 games since any absence of 3+ games; no minutes restriction | Same | Return-ramp half-life 3.0 games, 61% of the deficit closed by game 5 (CLA-003 [V]) |
| G3 Floor ratio | Line ≤ 0.50 × L30 mean (points); margin z ≥ 2.0 | Line ≤ 0.60 × L30 mean; z ≥ 1.6 | z = (L30 mean − (line − 0.5)) ÷ L30 sd, on non-injury games |
| G4 History | L30 non-injury 30/30, or 29/30 with the miss outside the last 10; L10 = 10/10 | ≥ 28/30; L10 ≥ 9/10 | §6.4: history is a screen and a shrunk input, never the probability |
| G5 Scoring floor (points only) | FTA per 36 ≥ 4.0 or rim-and-paint share of FGA ≥ 40%; threes ≤ 45% of points | One of the two | Free throws and rim attempts vary less than jump shots [P]. Data source not located (§13) |
| G6 Fouls | PF per 36 ≤ 3.5; ≤ 2 games with 5+ fouls in L30; none fouled out | PF per 36 ≤ 4.0 | Foul trouble cuts minutes |
| G7 Blowout immunity | **24-minute test:** L30 per-minute rate × 24 ≥ 1.25 × line. Spread ≤ 12.5 | **30-minute test:** rate × 30 ≥ 1.25 × line. Spread ≤ 9.5 | Dec 25 MIA@BOS [V] |
| G8 Price | Standard-twin mid ≥ 0.94; ask ≤ 0.98; spread ≤ 4c | Standard-twin mid 0.90–0.94 | §2.2 |
| G9 No steam | Ask has not fallen ≥ 4c since the pool snapshot | Same | CLA-007 hole 3 [V] |
| G10 Model agreement | Calibrated model within 4 points of the price; model ≥ 0.90 | Same | A model 5+ points above the price is an overconfidence signal (CLA-007 [V]) |
| G11 Stat family | Points; rebounds 4+ for a centre averaging ≥ 9; assists 2+ for a lead guard averaging ≥ 6 | Same | §2.2. Threes, steals, blocks and PRA are excluded |

What G7 implies for the brief's examples:

| Example | Needs | Verdict |
|---|---|---|
| 10+ points on an 18–25 ppg starter | 24-minute test needs ≥ 0.52 points per minute, about 17.7 ppg in 34 minutes | Tier S eligible |
| 15+ points | 24-minute test needs about 26.6 ppg; 30-minute test about 21.3 ppg | Tier A for most players |
| 20+ points on a superstar | 24-minute test needs about 35 ppg; 30-minute test about 28.3 ppg | Tier A at best, and only for ≥ 28 ppg scorers in close games |
| 4+ rebounds on a centre | 24-minute test needs about 7.1 rebounds in 34 minutes | Tier S eligible at ≥ 9 |
| 2+ assists on a lead guard | 24-minute test needs about 3.5 assists in 34 minutes | Tier S eligible at ≥ 6 |

### 6.3 The booster probability and the rank

`p_boost = min( p_market − b_band ,  p_hist ,  p_model )`

- `p_market` = standard-twin mid. `b_band` = measured band bias; start at 1.9 points for mids ≥ 0.95 and 1.0 point for 0.90–0.95 (CLA-007 §2.2(a) and (h), [X]).
- `p_hist` = (hits + κ·p₀) ÷ (n + κ) on L30 non-injury games, κ = 60, p₀ = the certified hit rate of the leg's tier, or `p_market − b_band` until the tier is certified.
- `p_model` = calibrated model probability, capped at the price plus 2 points.

Tier S requires `p_boost ≥ 0.95`; Tier A requires ≥ 0.92.

Rank within a tier, in order: `p_boost` descending; 24-minute test margin; free-throw and rim share; foul index ascending; absolute spread ascending. This is lexicographic on purpose: there is no data yet to fit weights.

### 6.4 Why 29/30 and 30/30 cannot certify a leg alone [C]

| L30 record | Wilson 95% interval | Shrunk p_hist at p₀ = 0.93, κ = 60 |
|---|---|---|
| 30/30 | 88.6% – 100% | 95.3% |
| 29/30 | 83.3% – 99.4% | 94.2% |
| 28/30 | 78.7% – 98.2% | 93.1% |

Thirty clean games are consistent with a true 89% leg. The repo has also tested recent hit history as a probability twice and it made scores worse both times (W43; CLA-007 §2.2(e) [V]). So history is a gate and a shrunk input. Certification is done on the **pooled tier**, per `MODEL_BLUEPRINT.md` Layer 3:

| To certify the tier at | Needs |
|---|---|
| 95% with a Wilson lower bound ≥ 93% | N ≥ 300 graded legs at ≥ 96.0% observed, or N ≥ 500 at ≥ 95.4% |

At about 30 shadow candidates per slate that is 10 to 17 slates.

### 6.5 Trap list: automatic exclusions

| Trap | Evidence |
|---|---|
| Any Protected YES with a standard-twin mid below 0.90 | 83.6% on 226 unique legs at 0.80–0.89; 63.3% at 0.70–0.79 [X] |
| Protected points below 0.94 as a "lock" | 79.4% at 0.90–0.99, 74.1% at 0.80–0.89 [X] |
| Bench players, or L5 minutes below 26 | Stirtz, Bassey, Kenrich Williams on Dec 25 [V] |
| Threes, steals, blocks, PRA at or above 60% of the mean | Dec 25 threes 79.0% of slots, steals 75.0% [V] |
| Favoured side with spread above 12.5 unless the 24-minute test passes | MIA@BOS [V] |
| Assists for a non-primary handler | Davion Mitchell 4+ assists Protected at 0.95 finished with 2 [V] |
| Model 5+ points above the price | CLA-007 trap flag [V] |
| Player back fewer than 5 games from an absence | CLA-003 [V] |
| Any leg whose miss in the last 5 slates came at an ask of 0.93 or more | Ingram 10+ on Dec 21 [X]. Screen only; small-sample by nature |
| "It's Protected" used as the reason | Protection is not a lower line [V] |

### 6.6 Today's boosters under the price gate alone [C]

| Class | Count | Legs |
|---|---|---|
| Tier S price (mid ≥ 0.94) | 0 | |
| Tier A price (0.90–0.94) | 8 | Bane, Barrett, Coward 0.93; George 0.915; Porter, Flagg, Ingram 0.905; Markkanen 0.90 |
| Trap band (< 0.90) | 4 | Booker 20+ 0.875; Murphy 0.865; Siakam 15+ 0.855; Bridges 0.85 |

The other gates could not be evaluated: no game logs were read. Three of these prices were in-game.

### 6.7 What the booster block is worth [C]

Probability that all k boosters hit:

| True per-leg hit rate | k = 10 | k = 12 | k = 18 |
|---|---|---|---|
| 0.794 (Protected points at 0.90+, realised) | 10.0% | 6.3% | 1.6% |
| 0.85 | 19.7% | 14.2% | 5.4% |
| 0.884 (all NBA Protected YES at 0.90+, realised) | 29.1% | 22.8% | 10.9% |
| 0.92 | 43.4% | 36.8% | 22.3% |
| 0.95 | 59.9% | 54.0% | 39.7% |
| 0.97 | 73.7% | 69.4% | 57.8% |
| 0.98 | 81.7% | 78.5% | 69.5% |

EV multiple of a 12-booster block, (p ÷ ask)¹²:

| True p | Mean ask | Block EV multiple |
|---|---|---|
| 0.96 | 0.93 | 1.46 |
| 0.884 | 0.925 | 0.58 |
| 0.794 | 0.925 | 0.16 |

Boosters are the largest lever on the ticket in both directions. Twelve certified 96% legs bought at 93c multiply EV by 1.46. Twelve December-typical Protected YES legs multiply it by 0.58, and twelve December-typical Protected points legs by 0.16. Until a tier is certified, **cap boosters at 6** (0.884⁶ = 47.7%, EV multiple 0.76) and prefer rebounds floors over points floors.

---

## 7. Module C — time-stagger scheduler and cash-out checkpoints

### 7.1 Rules

| # | Rule |
|---|---|
| S1 | At least 70% of ticket log-risk, Σ −ln pᵢ, settles before checkpoint T1 (the end of the last core game). `5VBCUX`: 78.1% |
| S2 | At least 75% of booster legs tip after the core's scheduled halftime, and at least half after T1 |
| S3 | Boosters span ≥ 4 games, ≤ 3 per game, in ≥ 2 tip windows after T1. `5VBCUX`: 5 games, at most 3, tips from 2:00 to 7:30 PM PT |
| S4 | Within the boosters, the lowest `p_boost` legs go in the earliest games and the highest in the latest |
| S5 | Nothing is placed into a game that has started (rule C7) |
| S6 | Checkpoints: T0 placement; T1 core final; T2..Tk each booster game's halftime and final. At each one the shadow tape records every open leg's price and any sell quote |

### 7.2 Why hardest-first [C]

Let the ticket pay N on a stake s, with an early block of probability P_E and a late block of probability P_L. At the checkpoint between them:

| Order | P(reach checkpoint alive) | Fair value there | As a multiple of stake |
|---|---|---|---|
| Hardest first (as bought): core, then boosters | 0.93% × u | N × 0.2701 = **$587** | 39.5× |
| Easiest first: boosters, then core | 27.0% | N × 0.0093 = **$20** | 1.4× |

Expected value is the same in both rows; price paths are martingales and the maker quotes the same multiple either way. The difference is what can be done at the checkpoint:

1. **There is something to sell.** A $587 position against a ~$580 bankroll is one a log-utility bettor wants to reduce. A $20 position is not.
2. **What is left is the block the market overprices, if December is a guide.** A sell quote is built from market leg prices. If the remaining legs hit less often than they are priced, selling hands that error back to the market.
3. **Failures are fast.** A dead core is known by late afternoon, before the evening slate, and the stake is not tied up in a ticket that was already lost.

### 7.3 Sell or hold at T1, in EV terms [C]

With c the sell quote as a fraction of market-fair value:

`sell beats hold  ⇔  c > Πᵢ (p_true,i ÷ p_market,i)` over the open legs.

| Remaining 12 boosters behave like | Π(p_true ÷ p_market) | Action in EV terms |
|---|---|---|
| December Protected points (0.794 vs 0.925) | 0.16 | Sell at almost any quote |
| December NBA Protected YES (0.884 vs 0.925) | 0.58 | Sell if the quote is ≥ 58% of market-fair |
| Market-calibrated | 1.00 | Indifferent before the haircut; hold in EV, see §7.4 |
| Certified Tier S (0.96 vs 0.93) | 1.46 | Hold in EV; partial sale by §7.4 |

Dec 25 is one example of the second row: three tickets were sold before settlement for $549.71, and each would have settled at zero on a single missed leg [V]. One slate is an illustration, not a rate.

### 7.4 Sell or hold at T1, by log utility [C]

Bankroll B, N contracts, sell quote b per contract, true probability P that the remaining block hits. The fraction of contracts to sell that maximises expected log wealth is

`s* = [ (1 − P)·b·N − B·(P − b) ] ÷ [ b·N·(1 − b) ]`, clipped to [0, 1]; s* = 1 whenever b ≥ P.

Worked at B = $581.87 (the Dec 25 closing cash [V]; illustrative), N = 2,173.91, market-fair 27.0c, quote 90% of that so b = 24.3c:

| Belief about the booster block, P | s* | Sell | Keep riding |
|---|---|---|---|
| 22.8% (December-typical) | 100% | $528 | 0 contracts |
| 27.0% (market is right) | 92.5% | $489 | 163 contracts |
| 54.0% (certified 95% legs) | 17.5% | $93 | 1,793 contracts |

Certainty-equivalent value of holding everything, as a share of its EV, at the same bankroll:

| P | EV of holding | Certainty equivalent | Sell everything if the quote exceeds |
|---|---|---|---|
| 14% | $304 | $142 | 47% of fair |
| 27% | $587 | $304 | 52% of fair |
| 54% | $1,174 | $766 | 65% of fair |
| 69% | $1,500 | $1,120 | 75% of fair |

These numbers are advisory. Live automated cash-out is locked and stays locked: CLA-001 returned NO-GO and CLA-005 requires gates G0–G8 before it could be proposed. The formula is consistent with CLA-005's middle zone (a Kelly-sized partial sale once the offer is above 25% of the payout). It should be displayed to Blaine at each checkpoint, not acted on by a bot.

### 7.5 Later checkpoints

A YES-on-N+ leg wins the moment the stat is reached, so star-floor boosters usually clear before their games end. Recompute `Π p_open`, s* and the hold certainty equivalent at each T2..Tk. The bid haircut matters less as legs clear, so the sell threshold falls toward the EV rule in §7.3.

---

## 8. Module D — protection router

For each booster and each core leg with a Protected twin:

1. **Estimate the exit hazard** π₁ for the player: a tier default (0.4% Tier S, 0.8% Tier A, 1.17% otherwise) until §10 V3 replaces it with a measured rate.
2. **Fair value of protection** = π₁ × f.
3. **Premium actually paid.** Single-leg: Protected ask minus standard ask at the same timestamp. In a combo: quote the same ticket twice, once with the k candidate legs Protected and once standard; `premium per leg = f × ((M_STD ÷ M_PROT)^(1/k) − 1)`.
4. **Route to Protected if** `premium ≤ π₁ × f + survival allowance`, with a survival allowance of 0.5c per leg on tickets of 20+ legs and 0 otherwise. Else route to standard.
5. **Always standard** when the Protected spread is above 5c or the twin snapshot is more than 15 minutes old.

Starting caps this implies: Tier S booster ≤ 0.9c; Tier A ≤ 1.2c; core skill-position leg ≤ 1.6c. At the measured single-leg ask basis of 1.7–1.8c most star boosters route to standard; at the measured mid basis of 0.5c all of them route to Protected. The combo quote decides.

**Conflict with a standing order.** `BLAINE_STANDING_ORDERS.md:467` and `:515` record "Protected Picks on for eligible pregame YES props" as Blaine's default. This router would sometimes turn it off. Until the owner decides (§12), the router runs in shadow and only reports the premium.

---

## 9. Ticket report card, worked on `5VBCUX`

Every plan prints this before placement:

| Check | Threshold | `5VBCUX` | Result |
|---|---|---|---|
| Log-risk settled before T1 (S1) | ≥ 70% | 78.1% | Pass |
| Booster games and tip windows (S3) | ≥ 4 games, ≤ 3 per game | 5 games, max 3 | Pass |
| No in-progress game (C7, S5) | 0 | CIN@IND live (inferred); IND@UTA tipped 13 minutes after the fill | Fail on CIN@IND |
| Quarterback trees (C1) | ≤ 2, ≤ 5 legs each | 4 quarterbacks, 20 NFL legs | Fail |
| Same-backfield backs (C2) | 0 | Jones and Mason | Fail |
| Rush-yards legs (C6) | ≤ 1 per tree | 6 | Fail |
| Booster tiers (§6.6) | All Tier S once certified; ≤ 6 boosters before | 0 Tier S, 8 Tier A, 4 trap band; 12 boosters | Fail |
| Correlation capture ratio (C8) | ≥ 1.0 | ≈ 0.5–0.8 | Fail |
| Injury wipe-out (§3.4) | Report | 19.1% as bought; 32.8% if all standard | Reported |
| Break-even booster quality (§1.4) | Report | 94.3% per leg at lift 1.5 | Reported |
| Checkpoint value if the core clears | Report | $587 at market, 39.5× stake | Reported |
| Stake vs Kelly | ≤ quarter-Kelly | Full Kelly is 0 at the market view; $1.26 if the true joint were 0.90% | Fail |

Stake arithmetic [C]: full Kelly on a 146.09× ticket is f* = (p·M − 1) ÷ (M − 1). At p = 0.90% this is 0.217% of bankroll, $1.26 on $581.87. `MODEL_BLUEPRINT.md` Layer 6 asks for "a fixed small fraction of bankroll" on big parlays; $14.88 is 2.6%.

The card is not a verdict on the idea. The architecture passes the two checks that define it (hardest-first, staggered boosters). It fails on leg selection and price, which is what the modules exist to fix.

**A ticket that would pass, in outline:** one or two quarterback trees of 4–5 legs in the early window (pass floor, WR1, WR2, tight end), every leg ≥ 0.75; six boosters at standard-twin mid ≥ 0.94 across four evening games, rebounds and points floors that pass the 24-minute test; Protected only where the quoted premium is under the cap. At core legs of 0.80 with a 1.5 lift and boosters of 0.95: P_core for two 4-leg trees ≈ 0.80⁸ × 1.5 = 25.2%, boosters 0.95⁶ = 73.5%, ticket 18.5%, fair multiple about 5.4×. That is a far smaller multiplier than 146×. Reaching 100×+ with certified legs requires more trees or lower core rungs, and the correlation capture ratio then decides whether the maker's price leaves anything.

---

## 10. Walk-forward validation

All designs are shadow-only, time-ordered by ET slate date, with features frozen at T−60 minutes. Dec 21–25 placed-leg data has been looked at here and in FBQ-626 and may not be reused for certification.

| ID | Question | Design | Pre-registered endpoint | Kill rule |
|---|---|---|---|---|
| V1 | Does Tier S realise 95%? | Log every candidate with all gate values each slate; grade from Kalshi results. Control arm: Protected YES at mid ≥ 0.90 that fails the whitelist | Tier S pooled hit ≥ 95% with Wilson lower bound ≥ 93%, N ≥ 300, ≥ 10 slates; Tier S minus control ≥ +3 points with a date-clustered CI above 0 | Stop at N = 150 if Tier S hit < 91% |
| V2 | Does Tier A beat its price? | Same tape | Hit minus mean mid ≥ +2 points, date-clustered CI above 0, N ≥ 400 | Stop at N = 200 if hit minus mid < −2 |
| V3 | What is π₁ for whitelisted players? | From finalised Protected market results for whitelist players, and from historical box scores if a first-half-minutes field can be found | π₁ with a 95% interval narrower than ±0.3 points | None; descriptive |
| V4 | What premium does a combo charge for Protected? | 30+ paired quotes, same legs, Protected vs standard, alternating order within 60 seconds | Median per-leg premium and its interquartile range | None; descriptive |
| V5 | What is the quarterback-receiver correlation? | Estimate latent ρ on NFL history at the rungs actually bought (floors at 0.70–0.90), game-clustered bootstrap | 95% interval narrower than ±0.10; joint Brier no worse than independence out of sample | If the interval includes 0, set the gating ρ to 0 |
| V6 | Does the sell rule add log-wealth? | Shadow tape of checkpoint prices and sell quotes; replay hold, sell-all-at-T1, s*, and CLA-005's OV-1 | s* beats hold on mean Δlog W at bankrolls $250–$1,000 over ≥ 20 tickets that reached T1 | None before 20 tickets |
| V7 | Does the capture ratio predict realised return? | For every placed staggered ticket, record CCR at placement and the outcome | Tickets with CCR ≥ 1 return more than those below, 50+ tickets | None before 50 tickets |

Power note for V1: at a true 95% hit rate, 300 legs give a standard error of 1.26 points, so an observed 96% has a lower bound of 93.1%. If the truth is 92%, the expected observation fails the endpoint with room to spare.

Multiple looks: V1 and V2 each get one interim look (at the kill-rule N) and one final look.

---

## 11. Implementation tickets

**Freebuff (data and backtests; read-only).**

| ID | Task | Output |
|---|---|---|
| F1 | Build the booster feature table at T−60: role, minutes, L30 non-injury record, floor ratio, margin z, per-minute rate, PF per 36, spread, tags, standard and Protected twin quotes | `research/star_floor/features_<date>.parquet` |
| F2 | Locate a source for FTA per 36 and rim or paint share. Report coverage. If none, drop gate G5 and say so | note in `research/star_floor/README.md` |
| F3 | Historical replay of gates G1–G4, G6, G7, G11 on NBA props 2023–26 against closing consensus (FBQ-626's 73,146-row panel). Report the hit rate of legs that pass, by gate and by tier | `research/star_floor/replay_hist.md` |
| F4 | π₁ by player class from finalised Protected markets (V3) | table in the same report |
| F5 | Quarterback-receiver latent ρ at floor rungs (V5) | `research/star_floor/qb_rec_rho.md` |
| F6 | Log-risk and stagger audit of every 20+ leg ticket since Dec 1: share settled before the last game, result, cash-out if any | `research/star_floor/stagger_audit.md` |

**OpenCode (implementation; UNWIRED → SHADOW_PAPER only).**

| ID | Task | Acceptance |
|---|---|---|
| O1 | `whitelist.py`: gates, `p_boost`, tiers, trap list. Pure functions over the F1 table | Unit tests reproduce §6.2's five worked examples and §6.6's classification of today's prices |
| O2 | `protect.py`: fair value, premium from paired quotes, routing decision | Reproduces §3.3 and §3.5 tables to three decimals |
| O3 | `core.py`: tree builder, rules C1–C8, pair-product joint with low and high ρ, capture ratio | Reproduces the CLA-002 Appendix B pair values; flags `5VBCUX` on C1, C2, C6 |
| O4 | `stagger.py`: log-risk shares, S1–S6, checkpoint schedule, value path, s* | Reproduces §7.2 and §7.4 tables |
| O5 | `plan.py` and `shadow.py`: report card JSON, shadow tape writer at each checkpoint. No order, sell or quote-accept call exists in the package | Static check: no import of the placement or sell helpers |

Rollout: UNWIRED until F1–F3 exist; SHADOW_PAPER until V1 passes; then Tier S boosters may be offered to the existing ticket builder as a tagged pool. The preplacement gate is not edited by this spec.

---

## 12. Conflicts and decisions for the owner

| # | Issue | Options | Recommendation |
|---|---|---|---|
| 1 | Protected Picks default on (standing orders `:467`, `:515`) versus a router that sometimes prefers standard | Keep default on; or let the router decide | Keep default on for now. Run the router in shadow, report the premium on every ticket, decide after V4 |
| 2 | The brief calls 90–98% Protected legs boosters; the data put 90–94c Protected YES at 85–88% | Accept Tier A as boosters now; or wait for certification | Cap at 6 boosters, Tier A allowed, until V1 and V2 report |
| 3 | Protected points is the weakest Protected family in December and all 12 of today's boosters are points | Keep points; or tilt to rebounds floors | Tilt: at most half the boosters from points until V1 separates them |
| 4 | Manual tickets leave no model fields or asks (Dec 25: 3 manual tickets, −$56.43; today's ticket has no receipt) | Leave as is; or log manual tickets through the same report card | Log them. The card needs only tickers and prices |
| 5 | Stake of $14.88 against a quarter-Kelly figure near zero | Fixed small stake; or Kelly-capped | $1–$5 on staggered big tickets until the capture ratio passes on a placed ticket |

---

## 13. Not verified, and risks

- **Outcome.** `5VBCUX` had not settled. Nothing here is a grade of it.
- **No simulation.** The dependence lift of 1.3–1.6× and every quarterback-tree number come from a pair-product approximation and an unmeasured prior. A copula run could move them materially.
- **Snapshot timing.** Leg mids were read about 20 minutes after the fill, with one game live and one leg already won. The 2.0–2.7× price-to-product ratio mixes the maker's correlation charge with price movement since the fill.
- **Exit rates.** Only the 1.17% market-population rate is from data, and it includes bench players and coach's decisions. The 0.4% star prior, the second-half share, and the "line already reached" fractions are assumptions.
- **Scalar legs in a combo.** I assumed a leg that settles at a fair price multiplies the combo payout by that price. The post-mortem lists such legs as voids on tickets that lost anyway, so the repo has no winning example. Confirm against the contract terms before relying on §3.
- **NFL Protected rules.** The rule text I read is quoted in an NBA context. Whether NFL Protected markets use the same first-half test was not checked.
- **Selection in the hit-rate table.** §2.2's counts are placed legs, chosen by gates that favour legs where the model was above the price, on four or five slates. They agree in direction with FBQ-626 and the post-mortem, which use overlapping data. They are not a population estimate, and they are not independent confirmations of each other.
- **Gate data.** I did not locate free-throw or rim-share data, or first-half minutes, in any derived file. Gates G5 and study V3 may need a new source.
- **Thresholds.** Every number in §6.2, §5.3, §7.1 and §8 is a starting value chosen by judgment. None has been fitted or tested.
- **Blowout test.** The 24-minute test uses the mean per-minute rate. It ignores that stars score at a lower rate in games that become blowouts early.
- **One slate.** The NFL family split in rule C6 and the live-leg result in C7 each rest on Dec 25 alone.

---

## Appendix A — thresholds in one place

| Item | Value | Section |
|---|---|---|
| Quarterback trees per ticket / legs per tree | ≤ 2 / ≤ 5 | 5.3 |
| Core leg floor / mean | ≥ 0.70 / ≥ 0.78 | 5.3 |
| Gating ρ for quarterback-receiver | +0.20 (low end of 0.35 ± 0.15) | 5.2 |
| Correlation capture ratio | ≥ 1.0 | 5.3 |
| Tier S price / p_boost | standard-twin mid ≥ 0.94 / ≥ 0.95 | 6.2, 6.3 |
| Tier A price / p_boost | 0.90–0.94 / ≥ 0.92 | 6.2, 6.3 |
| Floor ratio, points | ≤ 0.50 (S), ≤ 0.60 (A) | 6.2 |
| Blowout test | 24 × rate ≥ 1.25 × line (S); 30 × rate (A) | 6.2 |
| History shrink κ | 60 | 6.3 |
| Band bias b | 1.9 points at ≥ 0.95; 1.0 at 0.90–0.95 | 6.3 |
| Boosters before certification | ≤ 6, at most half points | 6.7, 12 |
| Certification | N ≥ 300 at ≥ 96.0%, or N ≥ 500 at ≥ 95.4% | 6.4 |
| Log-risk before T1 | ≥ 70% | 7.1 |
| Booster spread | ≥ 4 games, ≤ 3 per game, ≥ 2 tip windows after T1 | 7.1 |
| Protection premium caps | 0.9c Tier S, 1.2c Tier A, 1.6c core | 8 |
| Stake | ≤ quarter-Kelly; $1–$5 until CCR passes | 9, 12 |

## Appendix B — how the numbers were produced

- **Ticket legs and mids:** `sed`/`grep` over the `5VBCUX` record in `research/live_tracker/latest.json`. 31 open legs listed; products by shell integer arithmetic: NBA 0.270064, CIN@IND 0.143656, WAS@MIN 0.064495, all 31 0.0025022. Price per contract: 14.8808 ÷ 2173.91 = 0.0068452; before fee 0.0064000.
- **Protected hit-rate table:** `grep 'PROT-' legs_all.jsonl`, extract (ticker, side, market, first decimal of ask, result), `sort -u`, drop the ticker, `uniq -c`. A leg placed at two asks in different bands counts once in each band. A second extraction that added minutes and L10 fields came out misaligned because those fields are missing on older rows; it was used only to read individual (ticker, ask, result) triples for §2.4.
- **Wipe-out probabilities:** (1 − h)ⁿ = exp(n·ln(1 − h)) by hand. Cross-check by 32-fold integer multiplication: 0.9952³² = 0.857298 and 0.9988³² = 0.962306, matching the hand values 0.85730 and 0.96231.
- **Booster powers:** 0.85¹² = 0.142242, 0.884¹² = 0.227734, 0.794¹² = 0.062784, 0.95¹² = 0.540360, 0.97¹² = 0.693842 by integer arithmetic; the other cells by hand.
- **Wilson intervals, Kelly fraction, certainty equivalents and s\*:** by hand from the formulas shown, z = 1.96, ln(1 + 2173.91 ÷ 581.87) = 1.5552.
- **Tip times:** first matching row per game in `research/slate_planner/2026-12-26_leg_pool.csv`.

## Appendix C — schemas

Booster candidate (one row per leg per slate, written at T−60):

```json
{
  "slate_date_et": "2026-12-26", "asof_utc": "2026-12-26T21:00:00Z",
  "ticker_prot": "KXNBAPTSPROT-...", "ticker_std": "KXNBAPTS-...",
  "player": "", "team": "", "stat": "pts", "line": 10,
  "std_mid": 0.0, "std_ask": 0.0, "prot_ask": 0.0, "prot_spread": 0.0, "basis_ask": 0.0,
  "starts_l10": 0, "min_l10_mean": 0.0, "min_l10_min": 0.0,
  "l30_games": 0, "l30_hits": 0, "l30_mean": 0.0, "l30_sd": 0.0, "rate_per_min": 0.0,
  "floor_ratio": 0.0, "margin_z": 0.0, "test24": false, "test30": false,
  "fta_per36": null, "rim_share": null, "three_share_pts": null,
  "pf_per36": 0.0, "games_5pf_l30": 0, "spread_abs": 0.0,
  "injury_tag": null, "games_since_return": null, "ask_move_since_pool": 0.0,
  "p_market_adj": 0.0, "p_hist": 0.0, "p_model": 0.0, "p_boost": 0.0,
  "gates_failed": [], "tier": "S|A|TRAP", "pi1": 0.0, "prot_fair_value": 0.0,
  "route": "PROT|STD", "result": null, "settle_type": null
}
```

Ticket plan (one per ticket, written before placement and updated at each checkpoint):

```json
{
  "plan_id": "", "created_utc": "", "stake": 0.0, "contracts": 0.0, "price_paid": 0.0,
  "core": [{"tree": "QB name", "legs": [], "p_indep": 0.0, "p_low": 0.0, "p_high": 0.0}],
  "boosters": [{"ticker": "", "tier": "", "p_boost": 0.0, "tip_utc": "", "route": ""}],
  "p_ticket_low": 0.0, "ccr": 0.0, "log_risk_before_t1": 0.0,
  "injury_wipeout": {"as_built": 0.0, "all_std": 0.0, "all_prot": 0.0},
  "breakeven_booster_p": 0.0, "kelly_fraction": 0.0, "rules_failed": [],
  "checkpoints": [{"name": "T1", "utc": "", "open_legs": 0, "prod_open_mid": 0.0,
                   "fair_value": 0.0, "sell_quote": null, "s_star": null, "ce_hold": null}]
}
```
