# Dabble payout mechanics and feed-field audit

Written Oct 21, 2026 (PT). Config: `dabble_payouts.py` (single source of truth). The tables themselves are stored in `data/dabble_payouts.json`; edit that file if Dabble changes them.

## Sources (Dabble Fantasy US help center, fetched Oct 21, 2026)
- Payout tables: https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks. Payouts are **fixed multipliers set by leg count**. They are not products of per-leg prices. A void moves the entry to the table for the remaining leg count. A push stays in the entry but no longer counts toward the result. Below two valid legs the entry is refunded.
- Adjusted Picks (⚡Boosts / 🛡️Shields): https://help.dabblefantasy.com/en/articles/12007118-adjusted-picks-boosts-and-shields. These change the entry multiplier for each leg; the help page's example is a 6x play that becomes 8.7x when boosted or 2.7x when shielded. Entries whose picks are too closely linked (same team or game) cannot be placed as boosted/shielded. The adjusted multiplier appears only in the app's Play section and on the bet slip.
- Standard picks are 1.0x: https://help.dabblefantasy.com/en/articles/17182592-20-000x-payouts-faq, per `docs/DABBLE_PRICING.md`.
- Same-game picks get a reduced entry-level multiplier, so the multiplier on the bet slip always overrides the table.

## US payout tables and per-leg break-evens (independent legs, standard picks)

| Legs | All-In | All-In break-even | Hedge (all win / 1 / 2 / 3 / 4 / 5 / 6 lose) | Hedge break-even |
|---|---|---|---|---|
| 2 | 3x | 57.74% | not offered | — |
| 3 | 6x | 55.03% | 2.5x / 1.25x | 57.43% |
| 4 | 10x | 56.23% | 5x / 1.5x | 56.89% |
| 5 | 20x | 54.93% | 10x / 1.5x / 0.4x | 55.83% |
| 6 | 40x | 54.07% | 25x / 1.5x / 0.4x | 54.92% |
| 7 | 80x | 53.47% | 35x / 2.5x / 1x | 55.36% |
| 8 | 150x | 53.46% | 50x / 5x / 1.5x | 55.66% |
| 9 | 275x | 53.58% | 50x / 10x / 2x / 0.4x | 56.15% |
| 10 | 500x | 53.72% | 75x / 15x / 4x / 0.4x | 56.06% |
| 11 | 1000x | 53.37% | 125x / 20x / 5x / 1x | 56.52% |
| 12 | 1500x | 54.37% | 250x / 40x / 7.5x / 1x | 56.07% |
| 13 | — | — | 500x / 100x / 25x / 3x / 0.5x | 52.76% |
| 14 | — | — | 1000x / 100x / 25x / 5x / 1.5x / 0.5x | 53.38% |
| 15 | — | — | 2500x / 200x / 50x / 5x / 2x / 0.5x | 53.10% |
| 16 | — | — | 10000x / 250x / 20x / 8x / 3x / 1x / 0.5x | 52.92% |

The 2-pick All-In break-even is √(1/3) = **57.74%**. It is the default everywhere: `top_lists` / Top 50 break-even and gap columns, and the `paper:pinnacle_vs_dabble` go rule. A ticket-style chip such as "Dabble 6-pick All-In (54.1%)" re-prices standard Dabble rows at that entry size.

## What the recorder's Dabble "price" fields are

- Endpoint: `api.dabble.com/frontend-api/competitions/<id>/sport-fixtures`, read from the raw payloads stored in `snapshots.db raw_blob` (7 Dabble blobs on Oct 21).
- Price records contain only `id, fixtureId, selectionId, marketId, price, created, updated`. `price` is a decimal odds number (e.g. 1.96), and `feeds/parsers.py` stores it as American odds.
- Market records contain `isAllIn, isDfsAllowed, isSgmAllowed, isSrmAllowed, isSingleAllowed, allowMulti, expectedWinners, resultingType, ...`. Selections contain `winDeduction`/`placeDeduction` (null; these are racing fields).
- A key search of every Dabble payload found **no field mentioning boost, shield, multiplier, adjust, payout, factor or promo**.
- The two-sided prices carry essentially no vig: the mean overround across 1,005 captured two-sided legs is −0.18% (range −6.9% to +7.9%). The most common pairs are ±120 (246 legs) and near-even pairs (e.g. +104/−103). A two-sided book making money would not look like this. That fits fair "display odds" that Dabble probably uses internally to grade picks and set Adjusted-Pick multipliers. **This mapping is not documented; it is an inference, medium confidence.**

## Policy implemented

- **Break-even.** Always computed from the fixed leg-count table (`dabble_payouts.break_even(n, mode)`). Per-leg prices are never used as a payout.
- **Adjusted legs.** The feed cannot identify boosted or shielded legs, so an adjusted break-even **cannot be computed**. The repo's conservative standard-pick proxy (`picks.dabble_pricing`) treats a leg as standard only if both sides are within 0.05 of 2.00 decimal. Every other leg is flagged as `non-standard price (possible boost/shield; multiplier unknown)`.
  - Top lists show that leg with no break-even ("adjusted?") and keep it out of gap statistics.
  - The paper angle freezes it with the flag and excludes it from go-rule statistics; it is still reported separately.
- **Same game.** Go-rule statistics count only **cross-game-eligible** legs: at least one other qualifying leg on a different event on the same PT slate-day.
- **Go rule** (`paper:pinnacle_vs_dabble`): the standard paper rule **and** a game-clustered hit-rate CI lower bound above the entry size's break-even (default 2-pick All-In, 57.74%).

## Consequence on day one (strongest counterargument)

All **74** legs frozen on Oct 21 (Pinnacle fair ≥ 58%) fail the near-even standard proxy: Dabble's own price was lopsided as well, e.g. goals under 0.5 at −385. So in 74 of 74 cases Dabble's internal odds agreed with Pinnacle, and those legs are likely shielded (lower multiplier).
- Under the current proxy, the go-rule sample is **0**. The angle can only work where Dabble shows a near-even price while Pinnacle is at 58% or higher, and on day one that never happened.
- The angle keeps freezing every leg with its status, so the analysis can be redone if the price-to-multiplier mapping becomes known (for example by reading a bet slip by hand).

Confidence: tables and break-evens, high (copied verbatim from the help page, which matches the JSON already in the repo). Interpretation of the per-leg prices, medium. Same-game reduction size, unknown (not published).

## Update Oct 21, 2026, 1:17 PM PT: real slips establish per-pick multipliers

Blaine's US-app slips from Oct 21, about 1:15 PM PT:
- **Slip A:** Franz Wagner 21.5 pts More + Tyler Herro 22.5 pts More, 2-pick All-In. Paid **3x** (standard).
- **Slip B:** Franz Wagner 21.5 More + Anthony Davis (WAS) 20.5 pts Less. AD Less carried a ⚡ **boost 1.1x** badge and AD More showed a 🛡️ **shield 0.9x** badge. Paid **3.3x**, with the notice "payout may be different than the standard payout as a result of this combination of picks".

**Payout rule (high confidence):** entry payout = base table multiplier × product of per-pick multipliers. Here 3 × 1.1 = 3.3.

**Recorder prices for these picks (Dabble, 10:00 AM PT capture; nothing was captured nearer 1:15 PM):**

| Pick | Over | Under | Slip status |
|---|---|---|---|
| AD 20.5 pts | −120 | +120 | Under (+120) boosted 1.1x, Over (−120) shielded 0.9x |
| Franz Wagner 21.5 | +112 | −111 | Standard |
| Tyler Herro 22.5 | +102 | −101 | Standard |

**Inferred mapping (medium confidence, 2 slips):** a stepped tier, not a continuous formula.
- Near-even prices (both sides |American| ≤ 115) are standard 1.0x.
- Exactly +120 / −120 is the 1.1x boost / 0.9x shield tier. This fits the large ±120 spike in captured prices (318 of 1,210 over-side rows); a continuous de-vig would not produce that spike.
- Arithmetically, AD's decimal ÷ 2 gives 2.2/2 = 1.1 and 1.833/2 = 0.917 ≈ 0.9. A continuous "decimal/2" rule cannot be ruled out, but it would make Franz (+112) about 1.06x, while Slip A paid exactly 3x (with the caveat that Franz's price was captured three hours before the slip).
- Larger tiers (e.g. +140, goals around −385) are **unobserved** and stay "multiplier unknown": excluded from go-rule stats and flagged.

**Implemented** in `dabble_payouts.py`:
- `leg_multiplier(price, opposite)`, with the configurable `TIER_MULTIPLIERS = {+120: 1.1, −120: 0.9}`.
- `leg_break_even(n, mode, m)`: All-In = (1/base_n)^(1/n) / m. So 2-pick boosted = 52.49%, 2-pick shielded = 64.15%. Hedge uses table break-even ÷ m as an approximation.
- Legs are labeled `inferred Dabble multiplier (2 slips, Oct 21 2026) - confirm with more slips`.

The paper-angle review now counts standard, boosted and shielded cross-game legs, each against its own break-even. The go gate is the CI lower bound of mean(hit − own break-even) > 0.

**Re-run of the 79 legs frozen so far:**
- 1 boosted, at 52.5% break-even. Its Pinnacle fair is above that, so it is +EV under the inferred mapping.
- 13 shielded, at 64.2% break-even. None has Pinnacle fair at or above 64.2%.
- 65 are in unknown tiers.
- 0 standard.

Ask: more slips at other price tiers (e.g. +140, −150, lopsided goals) would confirm or extend the table.

## Update Oct 21, 2026, 1:22 PM PT: multipliers combine; full tier set

**Slip C:** Franz Wagner More 21.5 pts (standard) + Anthony Davis Less 11.5 rebounds, shown with a 🛡️ 0.9x badge (More showed ⚡ 1.1x). Paid **2.7x = 3x × 0.9**.
- The recorder had AD rebounds 11.5 at over **+120** / under **−120**: the second confirmation that ±120 maps to 1.1x / 0.9x.
- Entry payout = base_n × ∏ m_i is **confirmed**.

**Tiers:**

| Tier | Multiplier | Status | Recorder price |
|---|---|---|---|
| Boost | 1.1x | confirmed (slips B, C) | +120 |
| Boost | 1.2x | reported by user | unknown |
| Shield | 0.9x | confirmed (slips B, C) | −120 |
| Shield | 0.7x | reported by user | unknown |
| Shield | 0.6x | reported by user | unknown |
| Shield | 0.5x | reported by user, "sometimes" | unknown |

The opposite side of a boosted pick carries the shield.

**Price → deeper tiers: left unknown.** Beyond ±120, captured pairs form a near-continuum with no clean spike: (−139/+140) ×9, (−143/+140) ×9, (−145/+146) ×6, (−133/+135) ×6, and so on, compared with ±120 ×305. A guess such as −140 = 0.7x is not supported, so those legs stay "multiplier unknown": excluded from go-rule stats and given no break-even.

**Joint math, now in `dabble_payouts.py`:**
- `entry_payout(n, mode, multipliers)` = base_n × ∏ m_i.
- `entry_ev(probs, multipliers)` = ∏ p_i × base_n × ∏ m_i − 1 (independent legs).
- `entry_break_even_product` = 1 / payout.
- `leg_break_even(..., others=[(p_j, m_j)])` gives one leg's break-even given its actual partners. Without partners it falls back to a reference partner at the standard break-even, i.e. (1/base)^(1/n) / m.
- `leg_is_positive(p, m)` requires p·m > the standard per-leg break-even. At 0.6x, for example, a leg needs p > 96%, so 0.5x/0.6x picks can't show positive unless the joint math clears.
- The top lists use the leg multiplier; unknown tiers keep "adjusted?" with no break-even.
- The paper review adds a greedy cross-game pair diagnostic: pair EV from Pinnacle fair probabilities, and realized pair hits against the required product.

## Update Oct 21, 2026, 1:33 PM PT: boosts multiply fully, shields hit a 2-pick floor of 2.1x

Slips (2-pick All-In, base 3x; partner Franz Wagner More 21.5 pts, standard), with recorder Dabble prices captured about 3–4 h earlier:

| Leg | Badge (opposite side) | Paid | Recorder price (More / Less) |
|---|---|---|---|
| Zach Benson Less 0.5 goals | 0.5x (More 1.5x) | 2.1x | +276 / −270 (Pinnacle +270 / −425) |
| Zach Benson **More** 0.5 goals | **1.5x boost** | **4.5x** | +276 |
| Noah Ostlund Less 0.5 assists | 0.6x (More 1.2x) | 2.1x | +229 / −227 (Pinnacle +185 / −256) |
| Kyle Kuzma Less 4.5 reb | 0.7x (More 1.1x) | 2.1x | +131 / −130 |
| Tyler Herro More 4.5 reb | 1.2x boost (Less 0.7x) | 3.6x | +140 / −143 |

**Confirmed:**
- Boosts multiply fully: 1.1x, 1.2x and 1.5x.
- Shields 0.9x and 0.7x apply as shown.
- 0.6x and 0.5x both paid 2.1x, so a 2-pick All-In has a **payout floor of 2.1x**: payout = max(2.1, 3 × ∏m).
- Boost/shield pairs are asymmetric: 1.1/0.9, 1.1/0.7, 1.2/0.7, 1.2/0.6, 1.5/0.5.

**Unknown:**
- The floor for other leg counts. None is applied; flagged.
- Whether the floor holds when **both** picks are shielded. Assumed yes; flagged `two-shield floor unconfirmed`.

**Inferred price → tier bands** (LOW confidence except ±120, which has 2 slips; prices predate the slips). Bands use the larger |American| of the two sides; the plus side gets the boost and the minus side the shield:

| Larger abs(American) of the two sides | Boost / shield |
|---|---|
| ≤ 115 (both sides) | standard 1.0 |
| 116–125 | 1.1 / 0.9 |
| 126–135 | 1.1 / 0.7 |
| 136–199 | 1.2 / 0.7 |
| 200–259 | 1.2 / 0.6 |
| ≥ 260 | 1.5 / 0.5 |

Implemented in `dabble_payouts.leg_tier`, `entry_payout` (with floor) and `floor_lifted`.

**Floor value (`paper:dabble_floor`).** Legs whose shield is lifted by the floor are priced with the Pinnacle fair probability, paired across different events, and logged when the joint EV with Pinnacle fair probabilities is > 0.

Day one: 14 such pairs, joint EV +20% to +50%. Example: McLeod goals U0.5 (Pinnacle 83.4%) + Giroux goals U0.5 (85.7%) at 2.1x.

**All 14 are two-shield pairs.** With a standard ~55% partner, a single floor-lifted leg is negative EV (0.78 × 0.55 × 2.1 ≈ 0.90). So the whole angle rests on (1) the floor applying when both picks are shielded and (2) the low-confidence price bands. **One real two-shield slip settles (1).**

## Correction (Oct 21 2026, 1:38 PM PT): no simple floor; shielded combos are payout-unknown
New slip: Zach Benson Less 0.5 goals (0.5x) + Stephen Halliday Less 0.5 points (0.6x; More 1.2x), different games
(PHI@BUF, FLA@OTT), 2-pick All-In paid **1.6x**. Plain 3 x 0.5 x 0.6 = 0.9, so the `max(2.1, base*prod(m))` floor
above is WITHDRAWN, and shield payouts are not simply multiplicative.

Observed 2-pick All-In payouts (data points; `dabble_payouts.OBSERVED_2PICK`):

| Combination | Paid |
|---|---|
| std + std | 3.0x |
| std + 1.1x | 3.3x |
| std + 1.2x | 3.6x |
| std + 1.5x | 4.5x |
| std + 0.9x | 2.7x |
| std + 0.7x | 2.1x |
| std + 0.6x | 2.1x |
| std + 0.5x | 2.1x |
| 0.5x + 0.6x | 1.6x |

Policy now in code:
- Boosts with a standard partner: confirmed multiplicative (`base*prod(m)`); boost+boost assumed multiplicative (unconfirmed).
- Any combination containing a shield: payout = observed value if that exact combination is in the table, else **unknown** (None). Any entry size other than 2 with a shield: unknown.
- Go-rule stats (`paper:pinnacle_vs_dabble` review): a shielded leg counts only when its combination type (std partner + that shield) has an observed payout; it is judged against its own break-even from that payout. Otherwise flagged and excluded.
- `paper:dabble_floor` angle DROPPED: generator is a no-op and the tag is removed from PAPER_ANGLES. The 28 legs it logged earlier today remain in pick_log (append-only) tagged `paper:dabble_floor`; ignore them — they were built on the withdrawn floor.
- "Dabble floor value" list chip removed.
