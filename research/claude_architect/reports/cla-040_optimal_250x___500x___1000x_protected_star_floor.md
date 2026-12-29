# CLA-040 — Optimal 250x / 500x / 1000x Protected Star-Floor Ticket Construction

## Executive summary

1. **A ticket's hit chance at a fixed payout depends on one number per leg: `κ = ln(1/p_true) ÷ ln(1/ask)`.** For any mix of legs, `P(hit) = exp(−κ̄ · L)`, where `L` is the log of the ask-product multiple the ticket must assemble and `κ̄` is the average κ weighted by each leg's share of `L`. Leg count drops out. Thirty legs at 80c and 113 legs at 94c have the same hit chance if their κ is the same.
2. **The maker's quote has an additive floor of about 0.06 cents per contract.** Fitted on seven Dec 26 fills: `net multiple ≈ 1 ÷ (1.07 × (Π ask + 0.0006))`. So a 250x ticket must assemble about 319x of ask-product, a 500x about 788x, and a 1000x about 2,989x (2,300–4,260x across the fitted range). The ceiling is about 1,560x; the best fill seen is 1,168x.
3. **Leg count is `n = L ÷ ln(1/ā)`.** At a mean ask of 0.94 that is 93 / 108 / 129 legs for 250x / 500x / 1000x; at 0.90 it is 55 / 63 / 76; at 0.80 it is 26 / 30 / 36.
4. **The three tickets placed today (`D26_PROT_250X/500X/1000X`, 99 / 113 / 126 legs) are long because 28–31 of their legs are priced 0.97 or higher.** Those legs supply 5.5–8.5% of the log-multiple and about a quarter of the leg count. At market mids the three tickets hit about 1 in 3,875 / 22,987 / 308,888 if legs are independent, and 1 in 1,914 / 9,190 / 85,741 under the mid same-game copula scenario. Expected return is 9–17 cents, 3–8 cents and 0.4–1.4 cents per dollar.
5. **Same-game correlation helps a single ticket, and by a lot at 15–18 legs per game.** The copula lifts today's tickets by 2.0× / 2.5× / 3.6× in the mid scenario and 4.8× / 7.5× / 15.8× in the high one. If teammates are negatively dependent, as the repo's main-line estimate says, the same stacking cuts them to 0.64× / 0.56× / 0.44×. The sign is not known at floor rungs, so the per-game cap is a risk control and not a probability gain.
6. **Protected Picks matter far more on these tickets than on a 12-leg booster block.** With 60–70 distinct players, the chance that no in-game exit kills the ticket is 47–53% standard against 83–85% Protected (exit rate 0.8% per player), a 1.6–1.8× survival gain. Whether that beats the Protected price premium depends on what the combo maker actually charges, which is not measured.
7. **Recipe.** Core anchors at 0.72–0.88 ask carry the log-multiple; boosters are Protected star floors at 0.90–0.96 ask; nothing at 0.97 or higher is used as filler. On a 7-game slate: 49 boosters plus 10 / 14 / 20 core legs, for 59 / 63 / 69 legs. Caps: one leg per player per ticket, 7 boosters per game, 4 per team, 5 core legs per game, each family and each player on at most 2 of the 3 tickets, never a tighter rung.
8. **What the recipe is worth.** If every leg hits at its ask: 1 in 319 / 788 / 2,989. If legs hit at their mids: about 1 in 1,360 / 3,670 / 16,300. If boosters are certified 95% legs bought at 93c and core legs beat their ask by 2 points: 1 in 90 / 198 / 654. At December's realised Protected rate (88.4%): 1 in 7,480 / 23,600 / 133,000.
9. **The 1000x target is structurally the worst of the three.** It needs 3.8× the ask-product of the 500x for 2× the payout. Break-even needs legs whose κ averages 0.86, against 0.93 at 500x and 0.96 at 250x.
10. **Not verified.** No Monte Carlo was run: Python was not permitted in this session, so every joint probability is a deterministic quadrature or closed form computed in `jq`. The correlation at floor rungs, the exit rates, the combo premium for Protected, and all true hit rates are assumptions or exploratory counts from other reports (§12).

---

## 0. Scope, labels and limits

**Status.** Spec only. Nothing was placed, wired or committed. Files written: this report and two helper files under `CLA-040_scripts/`.

| Label | Meaning |
|---|---|
| **[V]** | Read from the cited file in this session |
| **[C]** | Computed in this session from stated inputs (formula or quadrature) |
| **[X]** | Exploratory number quoted from another report; not out-of-sample |
| **[H]** | Design choice or hypothesis to be validated (§11) |
| **[P]** | Prior, not checked against data |

**Data read.** The three receipts `data/real_bets/2026-12-26_D26_PROT_{250X,500X,1000X}.json`, `data/real_kalshi_combos.jsonl` (fill fields only), `scripts/place_combo.py:1046-1147`, `BLAINE_STANDING_ORDERS.md:455-515`, and reports CLA-002, CLA-007, CLA-037. No database, WAL, service or trading API was touched. No environment variable was read.

**Session limits.**

- `python3` and `awk` were refused by the runner, and `jq -f` was refused as well. All numbers come from inline `jq` programs. The numeric core was checked against CLA-002 Appendix B before use: Φ⁻¹(0.90) = 1.2816, two-leg block at p = 0.90, ρ = 0.25 = 0.8193, one-factor ratio at p = 0.90, n = 25, ρ = 0.02 = 1.228. All three match.
- `CLA-040_scripts/q01_ticket_dump.py` was written and never run. `q01_ticket_summary.jq` holds the ticket summary program that was run inline.
- The three tickets were open when read. Nothing here grades them.

---

## 1. What was placed on Dec 26

All fields [V] from the receipts; products and ratios [C].

| | `D26_PROT_250X` | `D26_PROT_500X` | `D26_PROT_1000X` |
|---|---|---|---|
| Legs / distinct players / games | 99 / 68 / 9 | 113 / 75 / 9 | 126 / 80 / 9 |
| All legs `*PROT`, side YES | yes | yes | yes |
| Stake (fee) | $4.99 ($0.33) | $4.97 ($0.32) | $4.76 ($0.31) |
| Price per contract, before fee | 0.0028 | 0.0013 | 0.0008 |
| Net multiple | 333.8x | 719.0x | 1,168.3x |
| Ask-product multiple (1 ÷ Π ask) | 424x | 1,279x | 6,589x |
| Fill ÷ ask-product | 0.788 | 0.562 | 0.177 |
| Mid-product multiple (1 ÷ Π mid) | 3,875x | 22,987x | 308,888x |
| Geometric mean ask / mid | 0.9407 / 0.9199 | 0.9387 / 0.9150 | 0.9326 / 0.9045 |
| Mean bid-ask spread | 4.2c | 4.7c | 5.4c |
| Per-leg hit rate the price paid implies | 0.9430 | 0.9435 | 0.9455 |
| NBA / NFL legs | 90 / 9 | 100 / 13 | 107 / 19 |
| Rebounds / assists / threes / points legs | 45 / 19 / 12 / 12 | 49 / 20 / 14 / 13 | 52 / 21 / 15 / 14 |
| Largest game block | 17 legs (TOR@ORL) | 18 | 18 (three games) |
| Players with 2 / 3 legs | 15 / 8 | 18 / 10 | 22 / 12 |
| Legs in games already live at fill | 19 | 28 | 29 |

Where the log-multiple came from:

| Ask band | 250X legs / share of log-multiple | 500X | 1000X |
|---|---|---|---|
| 0.87–0.89 | 1 / 2.3% | 6 / 10.4% | 19 / 27.1% |
| 0.90–0.92 | 38 / 57.6% | 40 / 52.0% | 41 / 43.0% |
| 0.93–0.94 | 17 / 19.5% | 20 / 19.1% | 18 / 14.1% |
| 0.95–0.96 | 15 / 12.0% | 16 / 10.7% | 19 / 10.3% |
| 0.97 and up | 28 / 8.5% | 31 / 7.8% | 29 / 5.5% |

Three readings:

- **The price paid is above the ask on every leg.** The 250X price implies 0.9430 per leg against a mean ask of 0.9407 and a mean mid of 0.9199. To break even the legs must truly average 94.3–94.6%.
- **The 28 legs at 0.97+ on the 250X multiply the payout by 1.68 in total.** If those legs truly hit 96% each, they multiply the hit chance by 0.32. Five legs at 0.90 buy the same payout.
- **Only 12–14 legs per ticket are points floors.** The tickets are mostly rebounds floors, which is the better Protected family in December's placed-leg counts (90.7% against 79.4% for points at ask 0.90+, CLA-037 §2.2 [X]).

---

## 2. The pricing law and the leg-count function

### 2.1 Maker floor [C from V]

Gross price minus ask product, on seven Dec 26 fills at 100x and above:

| Ticket | Legs | Π ask | Gross price | Difference |
|---|---|---|---|---|
| `D26_80_100X` | 27 | 0.00942 | 0.0100 | 0.00058 |
| `D26_80_250X` | 27 | 0.00403 | 0.0047 | 0.00067 |
| `D26_PROT_250X` | 99 | 0.00236 | 0.0028 | 0.00044 |
| `D26_80_500X` | 24 | 0.00166 | 0.0023 | 0.00064 |
| `D26_PROT_500X` | 113 | 0.00078 | 0.0013 | 0.00052 |
| `D26_80_1000X` | 27 | 0.00082 | 0.0014 | 0.00058 |
| `D26_PROT_1000X` | 126 | 0.00015 | 0.0008 | 0.00065 |

The difference is roughly constant at 0.0004–0.0007 across a 60-fold range of ask products and across 24 to 126 legs. It does not depend on leg count. The fee adds 7% of the price at these levels (0.3247 ÷ 4.6428 on the 500X).

```
net_multiple  ≈  1 / ( 1.07 × ( Π ask + c ) )         c = 0.0006   (range 0.0004–0.0007)   [C, one day of fills]
F_required(M) =  1 / ( 1/(1.07·M) − c )                the ask-product multiple to assemble
L(M)          =  ln F_required(M)
```

The price moves in steps of 0.0001. Net 250x needs a gross price of 0.0037 or less, 500x needs 0.0018, 1000x needs 0.0009.

### 2.2 Required ask-product and leg count [C]

| Target | c | F required | L | Fill ÷ fair | Break-even κ̄ |
|---|---|---|---|---|---|
| 250x | 0.0006 | 319x | 5.764 | 0.785 | 0.958 |
| 500x | 0.0006 | 788x | 6.669 | 0.635 | 0.932 |
| 1000x | 0.0005 | 2,301x | 7.741 | 0.435 | 0.892 |
| 1000x | 0.0006 | 2,989x | 8.003 | 0.335 | 0.863 |
| 1000x | 0.0007 | 4,263x | 8.358 | 0.235 | 0.827 |

For 250x and 500x the result barely moves with c (F = 309–329 and 730–855). For 1000x it moves a lot, because the target price is only 0.0003 above the floor.

**Leg count `n = L ÷ ln(1/ā)`**, with ā the geometric mean ask (c = 0.0006):

| Mean ask ā | 250x | 500x | 1000x |
|---|---|---|---|
| 0.80 | 26 | 30 | 36 |
| 0.85 | 36 | 41 | 49 |
| 0.88 | 45 | 52 | 63 |
| 0.90 | 55 | 63 | 76 |
| 0.92 | 69 | 80 | 96 |
| 0.93 | 79 | 92 | 110 |
| 0.94 | 93 | 108 | 129 |
| 0.95 | 112 | 130 | 156 |
| 0.96 | 141 | 163 | 196 |
| 0.97 | 189 | 219 | 263 |

For a two-block ticket: `n_core · ln(1/ā_core) + n_boost · ln(1/ā_boost) = L`. One core leg at 0.80 replaces 3.1 boosters at 0.93 or 7.3 at 0.97.

---

## 3. Leg efficiency and minimum hit-rate thresholds

### 3.1 The invariance [C]

`P(hit) = Π pᵢ` and `Π askᵢ = 1/F`. Writing `pᵢ = askᵢ^κᵢ`:

```
P(hit) = exp( − Σ κᵢ · ln(1/askᵢ) ) = F^(−κ̄)          κ̄ = Σ κᵢ·ln(1/askᵢ) ÷ L
EV per $1 = M · F^(−κ̄)                                 break-even:  κ̄ = ln M ÷ ln F
```

κ = 1 means the leg hits at its ask. κ < 1 means it is truer than its price. Maximising hit chance at a fixed payout means minimising κ̄. This is a statement about hit probability, not about an EV floor: no leg is dropped to make a ticket smaller, and the target multiple is always met.

| κ̄ | 250x hit / EV per $1 | 500x | 1000x |
|---|---|---|---|
| 0.8 | 0.994% / 2.49 | 0.482% / 2.41 | 0.166% / 1.66 |
| 0.9 | 0.559% / 1.40 | 0.247% / 1.24 | 0.075% / 0.75 |
| 1.0 | 0.314% / 0.79 | 0.127% / 0.64 | 0.034% / 0.34 |
| 1.1 | 0.176% / 0.44 | 0.065% / 0.33 | 0.015% / 0.15 |
| 1.2 | 0.099% / 0.25 | 0.033% / 0.17 | 0.007% / 0.07 |
| 1.35 | 0.042% / 0.10 | 0.012% / 0.06 | 0.002% / 0.02 |
| 1.5 | 0.018% / 0.04 | 0.005% / 0.02 | 0.001% / 0.01 |

A move of 0.1 in κ̄ roughly halves or doubles the hit chance. That is the size of the prize for more accurate legs.

### 3.2 What κ has been, by band [C from X]

| Leg class | Hit | Mean ask | κ | Source |
|---|---|---|---|---|
| NO, ask 0.70–0.75 | 72.5% | 0.722 | 0.99 | CLA-007 §2.2(a) |
| NO, ask 0.75–0.80 | 78.8% | 0.771 | 0.92 | same |
| NO, ask 0.80–0.85 | 79.6% | 0.821 | 1.16 | same |
| NO, ask 0.85–0.90 | 86.1% | 0.871 | 1.08 | same |
| NO, ask 0.90–0.95 | 92.1% | 0.920 | 0.99 | same |
| NO, ask 0.95–1.00 | 94.7% | 0.966 | 1.57 | same |
| NO, ask 0.96–0.99 | 96.2% | 0.977 | 1.66 | CLA-007 §2.2(h) |
| YES, ask 0.90–0.96, pooled | 91.1% | 0.921 | 1.14 | CLA-007 §2.2(h), pooled here |
| Dec 25 Protected YES props, unique | 85.7% | 0.885 | 1.26 | CLA-037 §2.2 |
| Protected rebounds YES, ask 0.90–0.99 | 90.7% | about 0.93 | about 1.3 | CLA-037 §2.2; mean ask assumed |
| All NBA Protected YES, ask 0.90–0.99 | 88.4% | about 0.93 | about 1.7 | same |
| Protected points YES, ask 0.90–0.99 | 79.4% (n = 34) | about 0.93 | about 3.2 | same |
| Today's tickets if mids are true | — | 0.933–0.941 | 1.37–1.44 | §1 |

Two things stand out. The band above 0.95 is the least efficient place to buy payout in every panel. And a wide Protected spread is itself a κ penalty: paying 2c over the mid costs κ ≈ 1.68 at an ask of 0.97, 1.26 at 0.92 and 1.11 at 0.80 [C]. The same 2c buys far less payout on a chalk leg.

### 3.3 Minimum floor hit rates [C for break-even, H for the gates]

True hit rate a leg needs so that a ticket made of such legs breaks even (`ask^κ_BE`):

| Leg ask | 250x | 500x | 1000x |
|---|---|---|---|
| 0.80 | 80.8% | 81.2% | 82.5% |
| 0.90 | 90.4% | 90.7% | 91.3% |
| 0.93 | 93.3% | 93.5% | 93.9% |
| 0.95 | 95.2% | 95.3% | 95.7% |

Builder gates, applied to the conservative probability `p_cons` (CLA-037 `p_boost` for boosters, CLA-007 `p_surv` for core legs):

| Gate | 250x | 500x | 1000x |
|---|---|---|---|
| Booster: `p_cons` at least | 0.92 | 0.93 | 0.94 |
| Booster: κ on `p_cons` at most | 1.20 | 1.15 | 1.10 |
| Core: `p_cons` at least | 0.72 | 0.74 | 0.76 |
| Core: κ on `p_cons` at most | 1.15 | 1.10 | 1.05 |
| Ask band, boosters | 0.90–0.96 | 0.90–0.96 | 0.90–0.96 |
| Ask band, core | 0.72–0.88 | 0.72–0.88 | 0.72–0.88 |
| Spread, any leg | ≤ 5c | ≤ 5c | ≤ 4c |

`p_cons` sits below the mid by construction, so κ on it is above 1 for most legs; the caps say how far above. The gates tighten with the multiple because the break-even κ̄ falls. They are starting values.

**Safest rung, restated.** Within a family the builder takes the safest rung whose ask is 0.96 or lower. A rung at 0.97–0.99 is safer per leg and worse per unit of payout, and at a fixed target it forces more legs onto the ticket. If the only rung in band is tighter than a rung of that family already on the wave, the player is skipped (§6).

---

## 4. Same-game correlation

### 4.1 Model [H, structure from CLA-002 §5]

Latent Gaussian copula, block-diagonal by game. Every leg in a game loads on one game factor with pairwise correlation ρ_g. Legs on the same player share a further player factor, giving pairwise ρ_p. Conditional on the factors legs are independent, so each game block is a nested one-dimensional integral (33 × 25 trapezoid nodes).

| Scenario | ρ_g (different players, same game) | ρ_p (same player, different stat) | Basis |
|---|---|---|---|
| Low | −0.04 | +0.15 | NBA teammates same stat −0.039 at main lines (CLA-002 §5.1 [X]). First-order pair expansion only |
| Mid | +0.03 | +0.257 | Teammates 0.03–0.04 on fair ≥ 0.80 pools (FBQ-287 via CLA-002 §6.1 [X]); same player 0.257 |
| High | +0.10 | +0.35 | Blowout and minutes tail prior [P] |

No estimate exists for YES floors at p ≈ 0.93. Opponent pairs are near zero at main lines, so applying ρ_g to both teams overstates the mid and high lifts somewhat.

### 4.2 Block lift, joint ÷ independent product [C]

| p per leg | ρ | 2 legs | 4 | 6 | 8 | 12 | 16 |
|---|---|---|---|---|---|---|---|
| 0.90 | 0.03 | 1.001 | 1.007 | 1.017 | 1.032 | 1.074 | 1.133 |
| 0.90 | 0.10 | 1.004 | 1.024 | 1.057 | 1.103 | 1.234 | 1.422 |
| 0.93 | 0.03 | 1.001 | 1.004 | 1.009 | 1.017 | 1.041 | 1.073 |
| 0.93 | 0.10 | 1.002 | 1.013 | 1.032 | 1.058 | 1.130 | 1.231 |
| 0.93 | 0.257 | 1.007 | 1.037 | 1.084 | 1.147 | 1.314 | 1.541 |
| 0.95 | 0.03 | 1.000 | 1.002 | 1.005 | 1.010 | 1.023 | 1.042 |
| 0.95 | 0.10 | 1.001 | 1.008 | 1.019 | 1.034 | 1.076 | 1.133 |

### 4.3 The placed tickets under the copula [C]

Marginals are the leg mids.

| | 250X | 500X | 1000X |
|---|---|---|---|
| Independent: hit 1 in | 3,875 | 22,987 | 308,888 |
| Low scenario lift | 0.64× | 0.56× | 0.44× |
| Mid scenario lift / hit 1 in | 2.03× / 1,914 | 2.50× / 9,190 | 3.60× / 85,741 |
| High scenario lift / hit 1 in | 4.82× / 804 | 7.52× / 3,056 | 15.8× / 19,555 |
| EV per $1: independent / mid / high | 0.086 / 0.174 / 0.415 | 0.031 / 0.078 / 0.235 | 0.004 / 0.014 / 0.060 |

The first-order expansion reproduces the mid quadrature within 9% (2.06 / 2.59 / 3.92), so it is a fair guide to the low scenario's direction and a rough guide to its size.

Readings:

- With 15–18 legs a game, correlation is no longer second-order. The range from low to high is 7.5× on the 250X and 36× on the 1000X.
- Even the high scenario leaves all three tickets under 42 cents per dollar at mid marginals. Correlation does not rescue a ticket whose legs cost 2c over the mid 99 times.
- The maker sees the same stacking. The price paid implies 0.943–0.946 per leg, above the ask, so some of the lift is already charged.

### 4.4 Caps [H]

| Cap | Value | Reason |
|---|---|---|
| Legs per player per ticket | 1 | Removes same-player dependence, which the maker prices and which doubles one player's injury and minutes risk |
| Boosters per game | 7 | Holds the unknown-sign block effect to about −2% (low) to +5% (high) per game, against about −10% to +23% for a 16-leg block at p = 0.93 |
| Boosters per team | 4 | Teammate usage is the one measured negative cell; a blowout benches one team's starters first |
| Core legs per game | 5 | CLA-037 rule C1 (one quarterback tree of at most 5) |
| Share of ticket log-multiple in one game | ≤ 20% | One misjudged game cannot decide the ticket |
| Games with boosters | ≥ 5 | Follows from 7 per game and the block size |
| Favourite spread for a game holding boosters | ≤ 12.5 | CLA-037 gate G7 (MIA@BOS blowout) |
| Legs in a game already in progress | 0 | CLA-037 rule C7; 19–29 such legs were on today's tickets |
| Booster stat mix | at most half points until certified | CLA-037 decision 3 |

For 7 boosters in one game at p = 0.93 the lift is about 0.98–0.99 (low; 0.98 if the negative ρ applies to all 21 pairs, 0.99 if only to the roughly 9 teammate pairs), 1.013 (mid) and 1.045 (high). Over seven games: 0.89–0.95, 1.09, 1.36.

---

## 5. Injury exits, with and without Protected Picks

### 5.1 Model [C, parameters from CLA-037 §3]

Mechanics [V via CLA-037 §2.1]: a Protected leg settles at the pregame fair price only if the player enters in the first half and does not return after halftime without having reached the line. A did-not-play settles at fair price on both series. Per distinct player: π₁ = first-half exit before the line, π₂ = π₁ ÷ 3 = second-half exit before the line [P].

```
P(no exit kills the ticket):   standard  = Π (1 − π₁ − π₂)        Protected = Π (1 − π₂)
P(at least one fair-price settlement on a Protected ticket) = 1 − Π (1 − π₁)
```

Each fair-price settlement multiplies the payout by about 0.93 (assumed; unconfirmed for combos, CLA-037 §13).

### 5.2 Result by number of distinct players [C]

| π₁ | Series | 30 players | 45 | 60 | 70 | 80 | 100 |
|---|---|---|---|---|---|---|---|
| 0.4% (healthy star, [P]) | Standard | 85.2% | 78.6% | 72.6% | 68.8% | 65.2% | 58.6% |
| | Protected | 96.1% | 94.2% | 92.3% | 91.1% | 89.9% | 87.5% |
| 0.8% (midpoint, [P]) | Standard | 72.5% | 61.7% | 52.5% | 47.2% | 42.4% | 34.2% |
| | Protected | 92.3% | 88.7% | 85.2% | 83.0% | 80.8% | 76.6% |
| 1.17% (all Protected markets, [X]) | Standard | 62.4% | 49.3% | 38.9% | 33.3% | 28.4% | 20.8% |
| | Protected | 88.9% | 83.9% | 79.1% | 76.1% | 73.2% | 67.7% |
| P(≥ 1 fair-price settlement) at 0.8% | Protected | 21.4% | 30.3% | 38.2% | 43.0% | 47.4% | 55.2% |

Today's tickets have 68–80 distinct players. At π₁ = 0.8%, an all-standard version would lose 52–58% of the time to an in-game exit alone; the Protected version loses 17–19%.

These factors are **not** to be multiplied onto §4.3 or §7. A market price already contains exit risk. The table compares the two series on the same legs: the ratio Protected ÷ standard is 1.27–1.32× (π₁ = 0.4%), 1.62–1.76× (0.8%) and 2.0–2.3× (1.17%) for 60–70 players.

### 5.3 Does protection raise the hit chance at a fixed payout? [C]

A Protected ask is higher, so each leg buys less payout and the ticket needs more legs. For 49 boosters at a standard ask of 0.913:

| Premium per leg | Payout lost | Extra boosters to restore it | Hit-chance cost (true 0.93) | Survival gain, π₁ 0.4% / 0.8% / 1.17% | Net |
|---|---|---|---|---|---|
| 1.7c (single-leg ask basis, FBQ-626 [X]) | ×0.40 | 12.5 | ×0.40 | ×1.22 / ×1.48 / ×1.77 | 0.49 / 0.59 / 0.71: worse |
| 0.53c (mid basis) | ×0.75 | 3.9 | ×0.75 | same | 0.92 / 1.12 / 1.34: about even to better |

The survival gain here is exp(49 · π₁), for 49 booster players. Protection pays for itself only if the combo maker charges nearer the mid basis than the single-leg ask basis. That number is unmeasured (CLA-037 study V4). **The builder keeps Protected on for every YES leg, as the standing order requires (`BLAINE_STANDING_ORDERS.md:467`, `:515`; `place_combo.py:1092`), and logs the paired quote so the premium becomes known.**

---

## 6. The recipe

### 6.1 Blocks and ordering

| Block | Legs | Ask band | Job |
|---|---|---|---|
| Core anchors | High-conviction NFL/NBA YES (yardage floors, lowered alt rungs), Protected where a twin exists | 0.72–0.88 | Carry the log-multiple with the fewest legs |
| Boosters | NBA star floors: points 10+ on starters, 20+ on top scorers; rebounds 4+ on centres; assists 2+ on lead guards (CLA-037 gates G1–G11) | 0.90–0.96 | Add payout at the lowest κ available |
| Excluded | Any leg at 0.97+; threes, steals, blocks, PRA; bench players; live games | — | §3.2, CLA-037 §6.5 |

Order of selection: core first, then boosters in ascending κ until `L` is reached. Order in time: at least 60% of the ticket's log-multiple should sit in games that tip before the median booster tip, so a surviving ticket reaches a sellable state early (CLA-037 §7; its 70% rule is relaxed because the core here is smaller).

### 6.2 Reference recipes, 7-game NBA slate [C]

Core at a geometric mean ask of 0.80, boosters at 0.93:

| Target | L | Core legs (log-multiple) | Boosters (log-multiple) | Total legs | Share of log-multiple in core |
|---|---|---|---|---|---|
| 250x | 5.764 | 10 (2.231) | 49 (3.556) | 59 | 39% |
| 500x | 6.669 | 14 (3.124) | 49 (3.556) | 63 | 47% |
| 1000x | 8.003 | 20 (4.463) | 49 (3.556) | 69 | 56% |

Against today's 99 / 113 / 126 legs this removes about 40% of the legs and assembles the multiple each target actually needs (319x / 788x / 2,989x) instead of 424x / 1,279x / 6,589x.

**When the slate is smaller.** Booster capacity is `B = min(7 × games, eligible players)`. Then `n_core = ceil( (L − B · ln(1/ā_boost)) ÷ ln(1/ā_core) )`. With 4 games (28 boosters): 17 / 21 / 27 core legs. If the core pool cannot supply that many legs inside the gates, the builder returns `NO_TICKET` with the shortfall. It does not reach for 0.97+ filler or sub-0.72 legs.

**Shifting the split.** If the booster pool's measured κ is below the core's, raise boosters toward capacity; if above, add core legs. The rule is one line: fill `L` in ascending κ across both blocks, subject to the caps.

### 6.3 Exposure across the three tickets

| Rule | Value | Source |
|---|---|---|
| Family (player, stat, side) across all rungs | at most 2 of the 3 tickets | CLA-007 §8.1 rule 1 |
| Player across all families | at most 2 of the 3 tickets | Tighter than CLA-007 §8.3 (3), because there are only 3 tickets [H] |
| Rung | One rung per family per slate, fixed at build time: the safest in band | CLA-007 §8.1 rule 3 |
| Never tighter | If a family's rung is capped out, the **player is skipped**. No tighter rung, no second family as a substitute on that ticket | Owner rule; CLA-007 §8.1 rule 2 |
| Rotation | Split the booster pool into thirds A, B, C by rank (1→A, 2→B, 3→C, …). 250x takes A+B, 500x takes B+C, 1000x takes A+C | [H] |
| Core | Each core leg on at most 2 tickets; the 1000x's extra core legs are its own | [H] |

A pool of 74 eligible booster players fills 49 per ticket. A smaller pool gives `floor(2 · pool ÷ 3)` boosters per ticket and the core makes up the rest. The rotation means no single player's miss can take down all three tickets.

---

## 7. Simulated hit probability of the recipes [C]

Independent legs, four assumptions about true hit rates:

| Assumption | Core true | Booster true | 250x: hit 1 in / EV per $1 | 500x | 1000x |
|---|---|---|---|---|---|
| A. Legs hit at their ask (κ = 1) | 0.80 | 0.93 | 319 / 0.79 | 788 / 0.64 | 2,989 / 0.34 |
| B. Legs hit at their mid (2c under) | 0.78 | 0.908 | 1,359 / 0.18 | 3,665 / 0.14 | 16,290 / 0.06 |
| C. Certified floors, accurate core | 0.82 | 0.95 | 90 / 2.78 | 198 / 2.52 | 654 / 1.53 |
| D. December Protected rates | 0.75 | 0.884 | 7,480 / 0.03 | 23,600 / 0.02 | 133,000 / 0.01 |

Same-game adjustment for the booster block (7 per game, one leg per player): multiply by 0.89–0.95 (low), 1.09 (mid) or 1.36 (high). A positively dependent quarterback tree in the core adds its own lift, roughly 1.15–1.25 for four legs at 0.80 under CLA-002's unmeasured +0.35 prior; it is not included.

Injury view, 59–69 distinct players, π₁ = 0.8%: built from standard legs the same tickets survive in-game exits 47–53% of the time; built Protected, 83–85%; a fair-price settlement trims the payout by about 7% in roughly 38–43% of tickets (§5.2).

The recipe against today's construction, both at mid marginals and independent: 250x moves from 1 in 3,875 to 1 in 1,359; 500x from 1 in 22,987 to 1 in 3,665; 1000x from 1 in 308,888 to 1 in 16,290. Today's tickets pay more (334x / 719x / 1,168x), so in EV per dollar the change is 0.086 → 0.18, 0.031 → 0.14 and 0.004 → 0.06. Part of today's shortfall is offset by its larger correlation lift (§4.3), which the recipe gives up on purpose.

Row C is what "more accurate high-probability legs" is worth: the same structure goes from 18 cents to $2.78 per dollar at 250x when boosters are true 95% legs bought at 93c. Row D is what the uncertified pool has delivered so far.

---

## 8. Deterministic builder spec

### 8.1 Inputs

`pool[]` of candidate legs with: `ticker` (standard), `prot_ticker` (or null), `side`, `player_id`, `team`, `game_id`, `tip_utc`, `stat`, `line`, `family_key`, `yes_bid`, `yes_ask` on the series to be bought, `std_mid`, `p_cons`, `tier` (S, A, core), `flags`, `quote_ts`. `wave_exposure` (families and players already on today's tickets, with rung). `targets = [250, 500, 1000]`. `cfg` (Appendix A). All sorts break ties on `ticker` ascending, so the same inputs give the same tickets.

### 8.2 Pseudocode

```
def build_wave(pool, wave_exposure, targets, cfg):
    legs = [x for x in pool if eligible(x, cfg)]            # gates of §3.3, §4.4, CLA-037 §6.2/§6.5
    legs = collapse_to_safest_rung(legs, wave_exposure, cfg)
    for x in legs:
        x.ask   = x.prot_ask if x.side == YES else x.ask    # Protected is the series bought for YES
        x.l     = -ln(x.ask)
        x.kappa = ln(x.p_cons) / ln(x.ask)
    core     = sort([x for x in legs if x.tier == CORE],     key=(kappa, -p_cons, ticker))
    boosters = sort([x for x in legs if x.tier in (S, A)],   key=(kappa, -p_cons, ticker))
    thirds   = {A: boosters[0::3], B: boosters[1::3], C: boosters[2::3]}
    plan     = {250: thirds.A + thirds.B, 500: thirds.B + thirds.C, 1000: thirds.A + thirds.C}

    tickets = {}
    for M in targets:                                        # ascending
        L = ln( 1 / (1/(1.07*M) - cfg.c_floor) )
        t = Ticket(M)
        for x in core:                                       # 1. core anchors
            if t.n_core >= cfg.core_start[M]: break
            try_add(t, x, wave_exposure, cfg)
        for x in sort(plan[M], key=(kappa, -p_cons, ticker)):   # 2. boosters
            if t.L >= L: break
            try_add(t, x, wave_exposure, cfg)
        for x in core:                                       # 3. top up with core, never with 0.97+ filler
            if t.L >= L: break
            try_add(t, x, wave_exposure, cfg)
        if t.L < L:
            tickets[M] = NO_TICKET(shortfall = L - t.L); continue
        trim_overshoot(t, L)                                 # drop the highest-kappa booster while t.L - x.l >= L
        commit_exposure(t, wave_exposure)
        tickets[M] = t
    return tickets

def collapse_to_safest_rung(legs, wave_exposure, cfg):
    out = []
    for fam, rungs in group_by(legs, family_key):
        in_band = [r for r in rungs if band_lo(r.tier) <= r.ask <= band_hi(r.tier)]
        if not in_band: continue
        r = safest(in_band)                                  # YES: lowest line
        anchor = wave_exposure.safest_rung(fam)
        if anchor is not None and r is tighter than anchor:  # never tighter: skip the player
            log("skip_family_never_tighter", fam); continue
        out.append(r)
    return out

def try_add(t, x, wave_exposure, cfg):
    if x.player_id in t.players:                              return False   # one leg per player
    if wave_exposure.family_count(x.family_key) >= 2:         return False   # player is skipped, no tighter rung
    if wave_exposure.player_count(x.player_id)  >= 2:         return False
    if x.tier != CORE and t.boosters_in_game(x.game_id) >= 7: return False
    if x.tier != CORE and t.boosters_on_team(x.team)   >= 4:  return False
    if x.tier == CORE and t.core_in_game(x.game_id)    >= 5:  return False
    if x.tier != CORE and x.stat == POINTS and t.points_boosters >= cfg.max_points_share * cfg.boosters_ref: return False
    t.add(x); return True
```

After the loop, the 20% per-game share of log-multiple is checked; a ticket that breaks it has its highest-κ leg in that game removed and step 2 or 3 resumes.

### 8.3 Validation checks before placement

Every check is fail-closed. A failed check stops the ticket and writes the reason.

| # | Check | Pass condition |
|---|---|---|
| P1 | Protected series on every YES leg | The ticker's series ends in `PROT` and `prot_underlying_series(series)` is not None (`place_combo.py:1053`). A YES leg with no Protected twin is removed at build time; it is never sent as standard |
| P2 | Protected rule text | The market's `rules_secondary` contains "designated as protected" for every YES leg, read from market metadata fetched in the last 15 minutes |
| P3 | Combo legs before accepting a quote | The combo market's `mve_selected_legs` equals the intended set of (ticker, side) exactly: same count, every YES ticker `*PROT`, no extra and no missing leg |
| P4 | Combo legs after the fill | P3 repeated on the filled market; receipt written with `protected_picks: true` and `prot_legs == number of YES legs` |
| P5 | NO legs | Left unchanged by the Protected default (`place_combo.py:1091`); this recipe has none, so `n_no == 0` |
| P6 | Quote meets the target | `net_multiple ≥ M` at the quoted price; otherwise re-quote, then log an explicit `under_target` exception (`BLAINE_STANDING_ORDERS.md:515`). No silent floor relaxation |
| P7 | Assembled multiple | `F_required(M) ≤ 1/Π ask ≤ 1.25 × F_required(M)`. Above that the ticket carries legs it is not paid for |
| P8 | Bands and filler | No leg with ask ≥ 0.97; every booster 0.90–0.96; every core leg 0.72–0.88; spread within the cap |
| P9 | Structure | One leg per player; ≤ 7 boosters per game; ≤ 4 per team; ≤ 5 core per game; ≤ 20% of log-multiple per game; ≥ 5 booster games |
| P10 | Exposure | Family ≤ 2 tickets across rungs; player ≤ 2 tickets; no rung tighter than the wave's rung for that family |
| P11 | Timing and news | No leg in a started game; late injury report and NHL goalie gates passed (BP-85); no leg whose ask fell ≥ 4c since the pool snapshot (CLA-007 §7.2) |
| P12 | Report card printed | `n`, `Π ask`, `Π mid`, `Π p_cons`, κ̄, hit chance under A/B and the copula band, players, expected fair-price settlements, premium from the paired quote if taken |

P1–P4 are the Protected verification the brief asks for. GB-141 already did P2 and P4 by hand on today's tickets (receipt field `protection_note`); this makes them mandatory and adds the pre-accept check P3.

---

## 9. Conflicts with standing orders, and decisions for the owner

| # | Issue | Recommendation |
|---|---|---|
| 1 | "Safest floor rungs" against the 0.96 ask cap. Rungs at 0.97–0.99 are the safest per leg and the least efficient per unit of payout (κ 1.6–1.7) | Keep the cap. It is what turns 99–126 legs into 59–69 for the same target. Lift it for any tier that certifies at κ ≤ 1.1 |
| 2 | Protected always on, against an unmeasured combo premium | Keep it on. Take one paired quote per wave (same legs, standard) and log the difference |
| 3 | 1000x target | Build it when asked. Show on the report card that it needs 3.8× the ask-product of the 500x for 2× the payout |
| 4 | No per-game cap in the live gate (Rule 7) against 7 boosters and 5 core per game | Apply inside this builder only. The gate is not edited |
| 5 | Player on at most 2 of 3 tickets, tighter than CLA-007's proposal of 3 | Adopt for this wave type |
| 6 | Overshoot. Today's tickets assembled 1.3× / 1.6× / 2.2× the ask-product their targets needed | Adopt check P7 |

Not changed: the $5 stake, Protected as default, the requested multiples, and the never-tighter rule.

---

## 10. Implementation tickets

| ID | Tier | Deliverable | Acceptance |
|---|---|---|---|
| F-1 | Freebuff | Fit `c` and the fee on every combo fill since Dec 1 from `data/real_kalshi_combos.jsonl`; test dependence on leg count, sport mix and Protected share | `c` with a date-clustered interval; residual plot; §2.1 table reproduced |
| F-2 | Freebuff | κ by ask band × series (standard, Protected) × stat on the forward tracker, with date-clustered intervals | §3.2 table with intervals and exact mean asks |
| F-3 | Freebuff | Latent ρ for YES floor pairs at p ≥ 0.90: teammates, opponents, same player | Interval narrower than ±0.03 for ρ_g; sign decided or declared unknown |
| F-4 | Freebuff | Monte Carlo replication of §4.2, §4.3 and §7 (Gaussian and grouped-t, 200,000 draws) | Agreement with the quadrature within 3 standard errors |
| F-5 | Freebuff | Paired Protected-versus-standard combo quotes (CLA-037 V4) | Median per-leg premium |
| O-1 | OpenCode | `star_floor/builder.py` per §8.2, pure functions, no order code | Same inputs give byte-identical tickets; fixtures for never-tighter, rotation, `NO_TICKET`, the 20% share |
| O-2 | OpenCode | `star_floor/validate.py` per §8.3 | A fixture with one standard YES leg fails P1; a fixture with a swapped combo leg fails P3; today's three receipts pass P1 and P4 and fail P7, P8, P9, P11 |
| O-3 | OpenCode | `star_floor/math.py`: `F_required`, leg count, κ, block quadrature | Reproduces §2.2, §3.1, §4.2 and CLA-002 Appendix B |

Rollout: UNWIRED → SHADOW_PAPER (report card printed beside each owner-requested wave) → live use only for P1–P4 and P6, which protect an existing owner rule and need unit tests, not a backtest.

---

## 11. Validation

| ID | Question | Endpoint | Kill rule |
|---|---|---|---|
| E1 | Does the pricing law hold out of sample? | Predicted net multiple within ±10% on 30 new fills | Refit; if the error exceeds 25%, stop using `F_required` and probe by quote |
| E2 | Is booster κ at or below 1.15 for legs passing the gates? | Pooled κ with a date-clustered upper bound ≤ 1.25, N ≥ 400 legs, ≥ 10 slates | Stop at N = 200 if κ > 1.5 |
| E3 | Is the 0.97+ band really worse per unit of payout? | κ(0.97+) − κ(0.90–0.96) > 0 with an interval above 0 | If not, lift the 0.96 cap |
| E4 | Sign of ρ_g at floor rungs | Ticket F-3 | Unknown sign keeps the caps |
| E5 | Recipe against today's construction on the same pools, shadow | Π `p_cons` and realised misses per ticket, paired by slate, ≥ 20 slates | None before 20 |

Ticket wins cannot validate anything here: at 1 in 300 to 1 in 3,000 a season of slates yields none or one. Validation rests on leg-level κ and misses per ticket.

---

## 12. Not verified, and risks

- **No Monte Carlo.** Joint probabilities are quadrature on a nested one-factor model. The grouped-t stress of CLA-002 §5.3 was not run.
- **The pricing law rests on one day** and ten fills. The maker may quote differently on other days, at other sizes, or for other leg mixes.
- **Every true hit rate is an assumption or an exploratory count.** Rows A–D of §7 span an 80-fold range at 250x and a 200-fold range at 1000x; the data cannot yet say which row is right. κ values in §3.2 use approximate mean asks for the Protected rows.
- **Correlation at floor rungs is unmeasured**, including its sign. §4.3 applied ρ_g to opponents as well as teammates.
- **Exit rates.** Only the 1.17% population rate is from data. π₂ = π₁ ÷ 3 is a prior.
- **Fair-price settlement inside a combo** is assumed to scale the payout by the fair price.
- **Did-not-play** was not simulated; it settles at fair price on both series and so does not separate them.
- **Maximum legs per combo** on Kalshi is unknown; 126 were accepted today.
- **Mids as marginals.** With 4–5c Protected spreads the mid is a weak estimate of the fair price; the standard twin's mid would be better and was not in the receipts.
- **Pool depth.** Whether a slate holds 49–74 players who pass CLA-037's gates was not checked; no game logs were read.
- **Session.** One helper script was never run. The report was written close to the run's time limit. The hand arithmetic in §3.2, §3.3, §5.3 and §7 was re-derived once after drafting and six figures were corrected; it has not been machine-checked, which is ticket O-3's first acceptance test.

---

## Appendix A — thresholds in one place

| Item | Value | Section | Status |
|---|---|---|---|
| Maker floor `c` / fee factor | 0.0006 / 1.07 | 2.1 | [C], one day |
| `F_required` 250x / 500x / 1000x | 319 / 788 / 2,989 | 2.2 | [C] |
| Booster ask band / core ask band | 0.90–0.96 / 0.72–0.88 | 3.3 | [H] |
| Booster `p_cons` floor | 0.92 / 0.93 / 0.94 | 3.3 | [H] |
| Booster κ cap | 1.20 / 1.15 / 1.10 | 3.3 | [H] |
| Core `p_cons` floor / κ cap | 0.72, 0.74, 0.76 / 1.15, 1.10, 1.05 | 3.3 | [H] |
| Spread cap | 5c (4c at 1000x) | 3.3 | [H] |
| Legs per player per ticket | 1 | 4.4 | [H] |
| Boosters per game / per team | 7 / 4 | 4.4 | [H] |
| Core legs per game | 5 | 4.4 | CLA-037 C1 |
| Log-multiple share per game | ≤ 20% | 4.4 | [H] |
| Reference core counts (`core_start`) | 10 / 14 / 20 | 6.2 | [C] |
| Reference boosters (`boosters_ref`) | 49 | 6.2 | [C] |
| Points share of boosters | ≤ 50% | 4.4 | CLA-037 |
| Family cap / player cap | 2 of 3 tickets / 2 of 3 tickets | 6.3 | CLA-007 / [H] |
| Assembled-multiple overshoot | ≤ 1.25 × `F_required` | 8.3 | [H] |
| Correlation scenarios (ρ_g, ρ_p) | (−0.04, 0.15), (0.03, 0.257), (0.10, 0.35) | 4.1 | [X] / [P] |
| Exit rates π₁; π₂ | 0.4%, 0.8%, 1.17%; π₁ ÷ 3 | 5.1 | [P] / [X] |

## Appendix B — how the numbers were produced

- **Ticket facts (§1):** inline `jq` over the three receipts; the program is saved as `CLA-040_scripts/q01_ticket_summary.jq`. Mid = (yes_bid + side_ask) ÷ 2 per leg.
- **Pricing law (§2.1):** `fair_mult` and `fill_multiple_net` from `data/real_kalshi_combos.jsonl`; gross price = 1 ÷ (1.07 × net multiple), rounded to the 0.0001 step; difference from Π ask by hand.
- **Tables §2.2, §3.1, §4.2, §5.2:** one inline `jq -n` program. Φ by Abramowitz–Stegun 26.2.17, Φ⁻¹ by Acklam's rational approximation, block integral by a 161-node trapezoid on [−8, 8].
- **Placed tickets under the copula (§4.3):** inline `jq` over the receipts; legs grouped by game then player; nested trapezoid (33 game-factor nodes × 25 player-factor nodes). Low scenario: exp(Σ over pairs of ρ · wᵢ · wⱼ) with w = φ(Φ⁻¹(p)) ÷ p.
- **By hand:** κ values in §3.2, break-even rates in §3.3, §5.3, and the recipe rows of §7 (sums of n · ln p).
