# FBQ-821: Kalshi Combo Multiplier Mechanics and Near-Guaranteed Leg Efficiency Across All Sports

**Date:** 2026-12-26
**Status:** Research only. No bets, no RFQs created, no live order endpoints called, no databases written.
**Script / data:** `research/freebuff_runs/fbq821_work/fbq821_analyze.py` → `research/freebuff_runs/fbq821_work/fbq821_summary.json` (compact JSON only; no raw prediction dumps created).

---

## 1. Bottom line

- **How a combo multiplier is set:** for each RFQ, every maker posts a buyer YES price `q_m` (from `no_bid`: `q_m = 1 − no_bid`). The best quote is the lowest YES price across makers: `q* = min_m q_m`, and the ticket multiplier is `M* = 1 / q*`. The multiplier is **not** a fixed product of leg odds; it is the best maker's price.
- **Estimated formula:** let `a_i` be the ask of each leg's chosen side (YES ask or NO ask), `P = ∏ (1/a_i)` (the "posted product"). Empirically `M* ≈ c_ticket × P`, where `c_ticket ≈ 1.00` for independent near-guaranteed legs in short tickets, `≈ 0.94` per added same-game leg, and falls sharply for long, same-game-heavy tickets (`≈ 0.58` median in archived fills; `0.17–0.80` by posted-product bucket in the 47–99-leg evening RFQs).
- **H1 (independent legs paid ~full standalone odds): supported.** Single-leg additions at 85–99¢ from another sport or another game returned **median credit 0.997** (n=19; mean 0.995; range 0.945–1.057). A 94¢ independent leg added **+6.2%** multiplier (naive 1/0.94 = +6.4%); a 99¢ leg added **+1.0%** (naive +1.0%). Three stacked independent NHL NO Over 9.5 legs returned **100.7%** (R1) and **99.6%** (R2) of the naive product.
- **H2 (same-game legs are haircut; an added leg can lower the quote): supported.** Same-game additions returned **median credit 0.940** (n=12; mean 0.928; range 0.747–1.007). Two additions cut the best quote below the base: same-game Claxton 2+ reb *PROT YES at 99¢ gave **0.894×** the base, and a 100¢ cross-game spread leg gave **0.945×** because the best maker (`3bfc7aa4`) did not quote.
- **H3 (makers differ systematically): supported.** In the live sample `3bfc7aa4` was best on 23 of 34 variants and passed independent legs at ~product. `6105863f` quoted **exactly 0.797 (1.255×)** on all six Round-1 NHL-addition tickets (zero credit for the added leg), then tracked added legs in other sports. `1768041e` always quoted, at a capped high price (0.80–0.974; median 0.943 → ~1.06×). `1a8d2a90` posted a near-1.0 placeholder (median 0.999 → ~1.001×). `91e827a3` and `c1789477` appeared only on selected tickets and were often best there; on 47–99-leg evening RFQs `c1789477` was best 10 times, `1768041e` 8, `91e827a3` 5.
- **Long tickets (250× / 500× / 1000×):** the posted product overstates the quote. Archived fills show median all-in multiplier **0.61×** posted at 250× targets, **0.45×** at 500×, **0.47×** at 1000×. For the same-game-heavy 47–99-leg evening RFQs the best quote was **0.80×** posted below 100× product, **0.64×** at 100–500×, **0.34×** at 500–2000×, **0.17×** above 2000×. Independent legs spread across many games keep ~full value; concentration in a few games collapses it.
- **Tick rounding:** live quotes sit on a **0.1¢ grid** at normal YES prices, and switch to a **0.01¢ grid** at tiny YES prices (19 of 20 quotes with YES < 0.5¢). At 250×/500×/1000× a 0.01¢ tick is 2.5% / 5% / 10% of the multiplier, so rounding matters for target sizing but there is no free positive rounding cliff observed.

---

## 2. Counterargument first: drift, one evening, one base ticket

The live experiment is **one 4-leg base ticket on one evening** (Dec 26 2026, 5:06–5:19 PM PT), so the added-leg effect had to be separated from drift.

- **Base-leg asks drifted during the session:** Powell 10+ pts 94→95→95→97→99→99¢; Flagg 4+ reb 90→91→91→92→93→93¢; Hockenson 2+ rec 95→96→96→92→87→89¢; Coward 10+ pts 95¢ throughout. The best base multiplier moved **1.307× → 1.350× → 1.335× → 1.307× → 1.312× → 1.282×** across the six base RFQs; posted product moved 1.310→1.282→1.268→1.282→1.314→1.285.
- **Time interpolation was applied.** Every variant was compared with the base best YES price interpolated linearly in time between the bracketing base RFQs. If the round-start base were used instead of interpolation, single-leg credits shift by **−2.67pp to +2.07pp** (mean absolute shift 1.45pp, sign flips between R1 and R2). Drift alone cannot produce the independent-vs-same-game gap (~5.6pp between medians; worst same-game −25pp).
- **Drift-robust check:** compare the best quote with the **posted product of current leg asks at the variant time** (no base interpolation). Median `best_mult / posted_mult` = **0.998** for independent additions vs **0.948–0.955** for same-game additions. This uses the drifted asks directly and gives the same answer.
- **Still limited:** 1 base ticket, 31 single-leg + 3 multi-leg variants, 1–2 observations per leg sub-type, 2 rounds. Treat all credits as directional until repeated across more bases and slates. The 47–99-leg evening files and archived receipts are used as independent cross-checks, not as substitutes for a wider live sample.

---

## 3. Data and method

| Source | What it is | Count | Read-only use |
|---|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_round1_results.json`, `rfq_round2_results.json` | Live RFQs, base + 1-leg / 3-leg variants, all quotes, leg asks at request time; RFQs deleted after ~12 s | 21 + 19 = 40 RFQs (6 bases, 34 variants) | Parsed directly |
| `/workspace/gb144_prot_eve/*_quotes.json` | Earlier evening RFQ quote files (4:31–4:43 PM PT), 47–99 legs in 4–5 games, per-maker quotes | 29 files, 23 with quotes (6 with zero quotes) | Parsed directly |
| `data/real_kalshi_combos.jsonl` | Archived Kalshi combo receipts / grading rows with inline legs, side asks, posted multipliers, fill prices | 1,969 records; 876 with inline legs; 267 with posted product; 691 with all leg asks | Parsed directly (never opened as SQLite) |
| `research/discovery/all_sport_booster_universe.md` | Booster universe + GB-145 narrative reference | — | Cross-reference |

**Computations:**
1. For every quote: `yes_price = 1 − no_bid_dollars`; keep the best quote per maker; best quote = lowest YES price. `multiplier = 1 / yes_price`.
2. For each variant: classify each added leg as cross-sport, cross-game same sport, same-game *PROT YES, or same-game NO; compute `naive_ratio = ∏ (1/ask_added)`; compute `marginal_mult_ratio = base_interp_yes_px / best_yes_px`; **credit = marginal_mult_ratio ÷ naive_ratio** (100% = added leg paid at full standalone odds).
3. Posted-product validation: for receipts with a `posted_mult` field and leg asks, product of leg asks matched the field in **245 / 245** checked tickets (0 mismatches).
4. Receipts: `ratio_raw = (1/fill_yes_price) / posted_product` (fee excluded); `ratio_allin = filled_allin_mult / posted_product` (fee included; ~6–7% lower). 111 unique tickets have raw ratio; 192 have all-in ratio.

---

## 4. Estimated multiplier formula

Let:
- `a_i` = ask of leg `i` on the chosen side (YES ask for YES legs, NO ask for NO legs), assumed 0 < `a_i` < 1.
- `P = ∏_i (1 / a_i)` = posted product (full-odds product of the legs).
- `q_m` = maker `m`'s buyer YES quote for the ticket; `M_m = 1 / q_m`.
- `M* = max_m M_m = 1 / min_m q_m`.

**Empirical formula:**

```
M*  ≈  c_ticket × P          (equivalently  q* ≈ 1 / (c_ticket × P))
```

where `c_ticket` is a ticket-level credit factor estimated from the data:

| Ticket shape | `c_ticket` (median vs posted product) | Evidence |
|---|---|---|
| Short ticket, independent legs only (1–4 legs) | ~1.00 (best quote within ±5% of posted; base best/posted = 0.998–1.053) | Live RFQ bases and independent variants; receipts no-same-game raw median 1.039 (n=4) |
| Adding one independent near-guaranteed leg | per-leg credit ~1.00 (0.997 median) | Live single-leg variants, n=19 |
| Adding one same-game leg | per-leg credit ~0.94 (0.940 median) | Live single-leg variants, n=12 |
| Long ticket, same-game concentration | 0.58 median all-in (0.66 raw), 192 receipts; falls with target multiple and legs per game | Archived fills: 250× 0.61, 500× 0.45, 1000× 0.47; 8+ legs/game 0.38 |
| 47–99 legs stacked into 4–5 games | 0.80 (<100× P), 0.64 (100–500×), 0.34 (500–2000×), 0.17 (>2000×) | 23 quoted GB-144 evening RFQs |
| Flat-pricing maker only | `M_m` ≈ constant (no credit for added legs) | `6105863f` = 1.255× on 6 NHL-addition tickets; `1768041e` median 1.06×; `1a8d2a90` ≈ 1.001× |

**Marginal effect of adding one leg with ask `a`:**

```
M_new / M_old  ≈  (1 / a)^credit
```

Examples from the live sample: independent 94¢ → measured **1.062** (naive 1.064); independent 99¢ → **1.007** (naive 1.010); same-game *PROT YES 93¢ → **1.012** (naive 1.075); same-game NO 98¢ → **0.986** (naive 1.020); same-game *PROT YES 99¢ → **0.894** (best maker absent). Use `credit ≈ 1.00` for independent legs and `≈ 0.93–0.95` for same-game legs, then verify with an actual RFQ.

**Practical sizing form for a target multiplier `T`:**
- Required posted product `P ≈ T / c_ticket`.
- For an independent-only ticket `c_ticket ≈ 1.0`, so `P ≈ T`.
- For a same-game-heavy 250× target, `c_ticket ≈ 0.6` → build `P ≈ 400×`; for 500× → `P ≈ 1100×`; for 1000× → `P ≈ 2100×`. Observed cap: no ticket exceeded ~1335× all-in; the largest posted product (97,792×, 150 legs in 8 games) filled at 935× all-in (**0.0096×** posted).

---

## 5. Credit by leg type and price band (live RFQ, single added leg, n=31)

### By leg type

| Added-leg type | n | Credit median | Credit mean | Min–max | Best quote vs posted (median) | Reading |
|---|---|---|---|---|---|---|
| **Independent combined** (cross-sport + cross-game same sport) | 19 | **0.997** | 0.995 | 0.945–1.057 | 0.998 | Paid at ~full standalone odds |
| Cross-sport (NHL, NCAAF, soccer) | 14 | **0.999** | 1.001 | 0.968–1.057 | 0.998 | Full pass-through |
| Cross-game same sport (other NBA game) | 5 | **0.967** | 0.976 | 0.945–1.005 | 0.998 | ~Full, with one abstention case |
| Same-game *PROT YES (DETCHI) | 6 | **0.938** | 0.940 | 0.885–1.007 | 0.948 | ~6% haircut |
| Same-game NO (DETCHI) | 6 | **0.944** | 0.916 | 0.747–0.966 | 0.955 | ~6–8% haircut, can collapse when best maker abstains |

Representative rows (from `fbq821_summary.json`):

| Variant | Added leg (side, ask) | Base YES px | Best YES px | Best maker | Marginal mult | Naive 1/ask | Credit |
|---|---|---|---|---|---|---|---|
| R1 NHL PIT@CAR NO Over 9.5 | cross-sport, NO, 94¢ | 0.7638 | 0.719 | 3bfc7aa4 | 1.0623 | 1.0638 | 0.9986 |
| R1 NHL NYI@BOS NO Over 9.5 | cross-sport, NO, 85¢ | 0.7614 | 0.642 | 91e827a3 | 1.1860 | 1.1765 | 1.0081 |
| R1 NCAAF Minnesota NO wins by 17.5+ | cross-sport, NO, 94¢ | 0.7567 | 0.704 | 3bfc7aa4 | 1.0748 | 1.0638 | 1.0103 |
| R1 EPL Coventry NO wins by 2.5+ | cross-sport, NO, 98¢ | 0.7555 | 0.734 | 3bfc7aa4 | 1.0293 | 1.0204 | 1.0087 |
| R1 NBA NOP NO wins by 11.5+ | cross-game NBA, NO, 100¢ | 0.7506 | 0.794 | 6105863f | **0.9454** | 1.0000 | 0.9454 |
| R1 DETCHI Ausar Thompson 4+ reb *PROT YES | same-game, YES, 93¢ | 0.7495 | 0.741 | 3bfc7aa4 | 1.0115 | 1.0753 | 0.9407 |
| R1 DETCHI Tre Jones NO 20+ pts | same-game, NO, 96¢ | 0.7459 | 0.959 | 1768041e (only 2 quotes) | **0.7778** | 1.0417 | 0.7467 |
| R2 DETCHI Nic Claxton 2+ reb *PROT YES | same-game, YES, 99¢ | 0.7535 | 0.843 | 6105863f (3bfc absent) | **0.8938** | 1.0101 | 0.8849 |
| R2 DETCHI NO Over 254.5 | same-game, NO, 96¢ | 0.7604 | 0.782 | 3bfc7aa4 | 0.9724 | 1.0417 | 0.9335 |

### Multi-leg stacks

| Variant | Added legs | Naive ratio | Marginal mult ratio | Credit |
|---|---|---|---|---|
| R1 BASE+3×NHL_NO95 | 96¢, 100¢, 91¢ | 1.1447 | 1.1526 | **1.0069** |
| R2 R2_BASE+3×NHL_NO95 | 98¢, 78¢, 92¢ | 1.4220 | 1.4166 | **0.9962** |
| R2 R2_BASE+nhl_pitcar+epl_cov25 | 98¢, 98¢ | 1.0412 | 1.0214 | **0.9809** |

### By price band (single-leg variants)

| Ask band | n | Credit median | Credit mean | Min–max | Notes |
|---|---|---|---|---|---|
| 85–89¢ | 3 | 0.935 | 0.955 | 0.921–1.008 | 2 same-game (0.92–0.94), 1 independent 85¢ (1.008) |
| 90–95¢ | 7 | 0.992 | 0.979 | 0.941–1.010 | Mostly independent; 1 same-game 93¢ at 0.941 |
| 96¢ | 5 | 0.940 | 0.916 | 0.747–1.000 | Mostly same-game; includes Tre Jones R1 disaster |
| 97–99¢ | 14 | 0.993 | 0.981 | 0.885–1.009 | Independent ~1.00; same-game 99¢ Claxton 0.885, 99¢ Thompson 0.954 |
| 100¢ | 1 | 0.945 | 0.945 | — | NOP spread NO; best maker absent |
| <85¢ (78¢) | 1 | 1.057 | 1.057 | — | CBJ@WSH R2, 91e827a3 best |

**Band conclusion:** price band alone does not drive the credit; **leg type does**. Independent legs pay ~100% from 85¢ to 99¢ (a 94¢ leg adds ~+6%, 97¢ ~+3%, 99¢ ~+1%). Same-game legs pay ~92–96% at 85–99¢ and 100¢ same-game legs are not worth adding. The 100¢ row is a cross-game independent leg whose only penalty came from the best maker abstaining.

---

## 6. Maker table

### Live RFQ sample (40 RFQs: 6 base, 34 variants; maker IDs are first 8 hex chars)

| Maker | Quotes / 40 | Best quotes | Mean credit on variants | Median credit | Abstain rate* | Typical YES price | Behavior |
|---|---|---|---|---|---|---|---|
| **3bfc7aa4** | 28 | **23** | 0.980 | 0.987 | 17.6% (6/34) | 0.549–0.782 (med 0.741) | Aggressive; tracks the product of leg asks; best quote on most tickets |
| **1768041e** | 34 | 1 | 0.968 | 0.976 | 0% | 0.800–0.974 (med 0.943) | Always quotes; caps at long odds (~1.03–1.25×) |
| **6105863f** | 32 | 4 | 0.967 | 0.996 | 5.9% (2/34) | 0.710–0.886 (med 0.796) | **Flat on R1 NHL additions**: exact 0.797 (1.255×) on all 6; tracks NCAAF/EPL/NBA/same-game additions |
| **1a8d2a90** | 33 | 0 | 0.946 | 0.960 | 2.9% (1/34) | 0.924–0.999 (med **0.999**) | Near-1.0 placeholder (~1.001–1.08×); never best |
| **c1789477** | 12 | 0 | 0.976 | 0.975 | 40.0% (6/15) | 0.739–0.852 (med 0.800) | Mid-priced on short tickets; becomes top long-parlay maker |
| **<redacted>** | 6 | 0 | 0.975 | 0.977 | 68.4% (13/19) | 0.706–0.794 | Occasional mid quote |
| **e71b6228** | 6 | 0 | 0.995 | 0.994 | 76.0% (19/25) | 0.668–0.778 | Occasional quote, near full pass-through |
| **91e827a3** | 5 | **5** | — (never on base) | — | n/a | 0.542–0.736 (med 0.642) | Appears only on specific variants and is best each time (85¢ NYI@BOS, Claxton R1, 78¢ CBJ@WSH R2, both 3×NHL stacks) |
| **20e81f32** | 5 | 0 | 0.917 | 0.965 | 60% | 0.909–0.977 (med 0.977) | High-price placeholder |
| **c71ab349** | 4 | 0 | — | — | n/a | 0.748–0.943 | Occasional |
| **0cb887a8** | 3 | 1 | — | — | n/a | 0.717–0.787 | Best on R2 Thompson ticket |
| **8bab7f66** | 3 | 0 | — | — | n/a | 0.594–0.811 | Occasional |
| **501d2fb3** | 2 | 0 | — | — | n/a | 0.856–0.913 | Occasional high price |
| **2c6d4b7b**, **ab9dea67** | 1 each | 0 | — | — | n/a | 0.863 / 0.813 | One quote each |

\* Abstain rate = missing on a variant when the maker quoted at least one of the two nearest base RFQs. Makers marked "never on base" quoted only on variant RFQs.

**Best-maker abstentions that hurt the ticket:**
- `3bfc7aa4` was absent on 6 variants: NOP spread NO at 100¢ (best became `6105863f` at 1.259×, **0.945× base**), Claxton 2+ reb *PROT YES at 99¢ in both R1 and R2 (R2 best 0.894× base), Tre Jones NO 20+ pts R1 (best was `1768041e` at 0.959 → **0.778× base** with only 2 quotes), Jenkins 1+ 3PM R1, and 3×NHL R1.
- On R1 NHL additions, `6105863f` quoted a constant 0.797 (1.255×) while `3bfc7aa4` quoted lower (1.33–1.54×); the best quote still moved with the added leg only because `3bfc7aa4` quoted the added leg's odds.

### Long-parlay evening RFQs (23 quoted files, 47–99 legs, 4–5 games)

| Maker | Quotes / 23 | Best quotes | Mean ratio quote/posted | Median ratio | Typical YES price |
|---|---|---|---|---|---|
| **c1789477** | 15 | **10** | 0.452 | 0.383 | 0.0016–0.022 |
| **1768041e** | 23 | **8** | 0.330 | 0.328 | 0.0007–0.072 |
| **91e827a3** | 23 | **5** | 0.352 | 0.142 | 0.0029–0.032 |
| **6105863f** | 23 | 0 | 0.046 | 0.022 | 0.030–0.178 |
| **0cb887a8** | 12 | 0 | 0.041 | 0.018 | 0.050–0.138 |
| **1a8d2a90** | 22 | 0 | 0.007 | 0.003 | 0.289–0.779 |
| **<redacted>** | 1 | 0 | 0.293 | 0.293 | 0.085 |

- `3bfc7aa4`, the dominant short-ticket maker, did **not quote any** of the 29 long-parlay evening RFQs. Best long-parlay pricing shifts to `c1789477` / `1768041e` / `91e827a3`, and the top lowball makers (`6105863f`, `0cb887a8`, `1a8d2a90`) are never best.
- 6 of 29 evening RFQs received **no quotes at all** (80–99-leg tickets; `n80`, `n250`, `n500`, `n800`, `t250`, `tmax`) — a reminder that very long tickets can get zero maker interest.

---

## 7. Tick granularity and rounding

| Source | Quotes / fills | Grid observed |
|---|---|---|
| GB-145 live RFQs (all YES ≥ 0.05) | 206 / 206 | **0.1¢ grid** (multiples of 0.001; all quotes shown with 4 decimals ending in 0) |
| GB-144 evening RFQs — YES ≥ 5¢ | 53 | 0.1¢ grid (53 / 53) |
| GB-144 evening RFQs — YES 0.5–5¢ | 46 | 32 on 0.1¢ grid, **14 on 0.01¢ grid** |
| GB-144 evening RFQs — YES < 0.5¢ | 20 | 1 on 0.1¢ grid, **19 on 0.01¢ grid** |
| Archived fill prices | 419 | 181 on 0.1¢ grid, **238 on 0.01¢ grid** (e.g., 0.0027, 0.0059, 0.0004) |

- Kalshi uses **0.01¢ (0.0001) price steps near the edges** and 0.1¢ steps at ordinary prices. Observed minimum fill price 0.0004 (2,500× raw).
- Relative multiplier step from a price tick `Δp` is `ΔM/M ≈ Δp / p`:
  - at p = 0.75 (1.33×): 0.1¢ tick = **0.13%** — not material.
  - at p = 0.004 (250×): 0.1¢ = 25%, 0.01¢ = **2.5%**.
  - at p = 0.002 (500×): 0.1¢ = 50%, 0.01¢ = **5%**.
  - at p = 0.001 (1000×): 0.1¢ = 100%, 0.01¢ = **10%**.
  - at p = 0.0005 (2000×): 0.01¢ = **20%**.
- **Rounding conclusion:** at 250×–1000×, a 0.01¢ tick is 2.5–10% of the multiplier (and 0.1¢ is 25–100%). Target sizing must account for which tick the maker actually uses; 1000× (p = 0.0010) sits on the grid, its neighbours are 0.0009 (1111×) and 0.0011 (909×). There is **no systematic free rounding cliff**: the best quote is chosen by makers on the grid and the residual is symmetric; build to the tick and re-quote.

---

## 8. Archived receipts: do fills show the same pattern?

**Coverage (read-only):** 1,969 records; 876 contain inline legs; 691 have all leg asks; **267** have a posted product (245/245 verified against leg asks); **111** unique tickets have a raw fill price + all asks; **192** have an all-in multiplier + all asks. Ticket `posted_mult` matches the product of leg side asks.

**Headline receipt ratios (quote multiplier ÷ posted product):**

| Group | n | All-in median | All-in mean | Raw median | Raw mean |
|---|---|---|---|---|---|
| All tickets | 192 / 111 | **0.587** | 0.589 | **0.662** | 0.692 |
| No same-game legs (all independent games) | 8 / 4 | **0.805** | 0.795 | **1.039** | 0.923 |
| Has ≥1 same-game leg (duplicate game) | 184 / 108 | **0.583** | 0.580 | **0.646** | 0.683 |
| Has NHL NO Over 9.5 leg | 21 / 6 | **0.443** | 0.457 | **0.453** | 0.508 |
| No NHL NO Over 9.5 leg | 171 / 106 | 0.605 | 0.605 | 0.698 | 0.702 |

All-in is ~6–7% below raw because it includes fees (e.g., FW1: raw 27.03×, all-in 25.32×).

**By target multiple (all-in; raw in parentheses):**

| Target | n | All-in median | Raw median |
|---|---|---|---|
| 25× | 6 | 0.741 | — |
| 50× | 18 | 0.715 | 0.790 |
| 100× | 23 | 0.688 | 0.673 |
| 250× | 26 | **0.606** | 0.651 |
| 500× | 38 | **0.446** | 0.465 |
| 750× | 3 | 0.791 | 0.846 |
| 1000× | 35 | **0.470** | 0.583 |

**By leg count and legs per game (all-in):**

| Legs | n | All-in median | Legs per game | n | All-in median |
|---|---|---|---|---|---|
| 1–4 | 1 | 0.985 | ≤2 | 52 | **0.673** |
| 5–8 | 1 | 1.036 | 2–4 | 74 | **0.582** |
| 9–12 | 4 | 0.869 | 4–8 | 44 | **0.569** |
| 13–16 | 10 | 0.815 | 8+ | 22 | **0.381** |
| 17–20 | 17 | 0.582 | | | |
| 21+ | 156 | **0.575** | | | |

**Tickets with NHL NO Over 9.5 legs (21 unique fills):** all are same-game-heavy tickets (6–28 games; 34–150 legs), with 1–5 NHL NO Over 9.5 legs each at 82–96¢. Representative fills:

| Tag | Legs | Games | NHL NO 9.5 legs (asks) | Posted product | All-in mult | All-in / posted |
|---|---|---|---|---|---|---|
| FW1 | 42 | 6 | 1 × 90¢ | 90.0× | 25.3× | 0.281 |
| FX1 | 77 | 28 | 5 × (96, 96, 91, 87, 85¢) | 768× | 334× | 0.435 |
| GB250b | 50 | 15 | 1 × 92¢ | 275× | 153× | 0.557 |
| GB500 | 53 | 16 | 1 × 93¢ | 538× | 246× | 0.457 |
| GB250c | 69 | 16 | 3 × (93, 93, 92¢) | 517× | 176× | 0.341 |
| GB1000b | 90 | 16 | 4 × (93, 93, 92, 92¢) | 2,381× | 445× | 0.187 |
| GB750 | 97 | 16 | 4 × (93, 93, 92, 92¢) | 4,618× | 719× | 0.156 |
| GB1650 | 111 | 16 | 4 × (93, 93, 92, 92¢) | 41,196× | 935× | 0.023 |
| D16_LIVE_40P | 37 | 6 | 1 × 82¢ | 5,118× | 322× | 0.063 |
| D21_P90_YN_1000 | 150 | 8 | 2 × (92, 93¢) | 97,792× | 935× | 0.010 |

**Reading the receipts:**
1. **Direction matches the live RFQ.** Tickets with no same-game legs kept roughly full posted value (raw median 1.039×, all-in 0.805×; n=8/4 only — small), while same-game tickets filled at ~0.58–0.65× posted.
2. **More concentration → lower ratio.** Legs per game >8 gives median 0.38× posted; 21+ legs gives 0.57×.
3. **Long-ticket haircut rises with target.** Median all-in ratio falls from 0.74× at 25× to 0.45× at 500× and 0.47× at 1000×; the absolute all-in multiplier saturates near ~935–1,335× even when the posted product is 41,196× or 97,792×. Filled targets: median all-in multiplier 222.6× at 250× target, 407.2× at 500×, 519.3× at 1000×.
4. **NHL NO Over 9.5 tickets:** the lower median ratio (0.443 vs 0.605) is a **confound of ticket shape**, not evidence that the NHL leg is penalized: every such fill is a 34–150-leg, same-game-heavy ticket (many targeting 500×–1000×). The NHL NO Over 9.5 legs themselves sit at 82–96¢ inside the posted product; the fill discount is ticket-level. No receipt-level test can isolate one leg's marginal credit — the live RFQ is the cleaner test, and it shows cross-sport independent legs at ~100% credit.
5. **Caveat:** receipts span dates, sports, target multiples and some grading rows duplicate placement rows (deduped by tag+timestamp). The no-same-game receipt group is only 4–8 tickets. Treat receipt ratios as corroboration, not a precise per-leg estimate.

---

## 9. Rules for stacking near-guaranteed legs on protected 250× / 500× / 1000× tickets

1. **Treat the posted product as a ceiling, not a promise.** Expected quoted multiplier ≈ `c_ticket × ∏(1/ask)`. Use `c_ticket ≈ 1.00` for short independent tickets, `≈ 0.94` per same-game leg, and plan cuts for long tickets: ~0.6× at 250×, ~0.45–0.5× at 500–1000× when legs are concentrated in a few games.
2. **Stack independent legs first — 85–99¢, different sport or different game.** They pay ~full standalone odds (credit 0.997 median). Prefer 85–94¢ legs for the largest payout lift per leg (90¢ adds +11%, 94¢ +6%, 97¢ +3%, 99¢ +1%); use 97–99¢ only when you need a small top-up.
3. **Cap legs per game.** Keep to ≤4 legs per game for ~full value. Receipts: 8+ legs/game filled at 0.38× posted (GB-144: 15–18 legs/game 0.23×, 18+ legs/game 0.08×). On long tickets, add **more games** rather than more props from the same game.
4. **Do not add same-game legs to raise a target.** They return ~0.94× of face, and a 99–100¢ same-game leg can lower the best quote (observed 0.894× base on 99¢ Claxton R2, 0.945× base on a 100¢ leg when the best maker abstained).
5. **Always RFQ and read every quote; never assume the posted product.** The best maker on short tickets (`3bfc7aa4`) passed independent legs at ~full product but abstained on 6/34 variants. If the best maker is absent, remaining quotes can be flat or low: `6105863f` exactly 1.255× on six R1 NHL-addition tickets (zero credit), `1768041e` ~1.03–1.25×, `1a8d2a90` ~1.00×. Re-quote after every addition and confirm the best multiplier went up.
6. **Size targets with the haircut and tick grid.** At 250× (p = 0.004), 0.01¢ = 2.5% steps; 500× (p = 0.002), 5%; 1000× (p = 0.001), 10%. For independent-only tickets, `∏(1/ask) = target`; for same-game-heavy tickets build `∏(1/ask) ≈ 1.7× target` (250×), `≈ 2.2× target` (500–1000×). Recent fills: median all-in multiplier 223× on 250× targets, 407× on 500×, 519× on 1000×; observed max all-in ~1,335× (raw max fill 2,500×). Do not assume a 1000× target can be reached by adding same-game legs.
7. **Long-ticket construction:** if a 1000× target is built from 90¢ independent legs it needs ~66 legs (at 94¢ ~112 legs; at 97¢ ~227 legs). Spread those legs across as many distinct games as possible (legs per game ≤2–4). If the available slate cannot supply enough independent games, lower the target or accept a much lower quote; do not pile the gap into one game. 6 of 29 evening 80–99-leg same-game RFQs received no quotes at all.
8. **Protected Picks and hard rules:** keep **\*PROT on for every Kalshi parlay**, and \*PROT **mandatory on YES player props**. There is **no NHL \*PROT series**, so NHL near-guaranteed legs are totals/spreads/props NO legs (e.g., NO Over 9.5, NO extreme spreads), not protected props. **No NCAAB** in Kalshi parlays. Dabble slips stay exactly **16 legs**. Never recommend cashing out big-upside tickets early.
9. **Leg-type check before adding:** classify the leg as independent (different sport, or same sport different game) vs same-game (*PROT YES / NO), check its side exists (some events are YES-only, per `all_sport_booster_universe.md`), and estimate `ΔM ≈ (1/ask)^credit`. Add only if the quoted best multiplier actually rises; drop any leg that does not move the best quote.

---

## 10. Caveats and counterarguments

- **Live sample scope:** one 4-leg base ticket (3 NBA *PROT YES props + 1 NFL *PROT YES prop), one evening, 31 single-leg + 3 multi-leg variants, 1–2 observations per leg sub-type. Base leg asks drifted up to 5¢; time interpolation was required and changes individual credits by up to 2.7pp. Treat live percentages as directional.
- **Evening RFQ files** are all mega-parlays built from 4–5 games (47–99 legs); they measure same-game concentration and long-ticket haircuts, not independent long parlays. They are earlier (4:31–4:43 PM PT) than the live RFQs and separate tickets.
- **Receipts** mix sports, dates, target multiples and fee conventions (raw vs all-in); only 8 all-in tickets (4 raw) have no same-game legs; `target_multiple` is recorded inconsistently (numeric, string, missing). Receipt ratios are panel-level, not causal per-leg estimates.
- **No claim about NCAAB** is made for recommendations; receipts include CBB tickets (e.g., FW1) only as historical pricing evidence, and the **no NCAAB** rule stands for all Kalshi parlay recommendations.
- **No EDGE / ROI / betting claim:** this is a pricing-mechanics study of RFQ quotes and archived fills. No synthetic-ask ROI claims, no maker adverse-selection ROI claim, no live RFQs or orders. Nothing in `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, recorders, port 8787, or live processes was touched.
- **Rounding:** no evidence of a free positive rounding cliff; long-quote grid steps are 2.5–10% at 250×–1000× and should be treated as quantization noise, not edge.

---

## 11. Artifacts

- `research/freebuff_runs/fbq821_kalshi_combo_multiplier_near_guaranteed_legs_report.md` (this report)
- `research/freebuff_runs/fbq821_work/fbq821_analyze.py` (reproducible analysis script; read-only inputs)
- `research/freebuff_runs/fbq821_work/fbq821_summary.json` (compact JSON: base drift, all 34 variants, credit by leg type/band, maker tables, tick grids, receipts groups and NHL NO 9.5 detail)
- No raw prediction CSV/parquet dumps were created; no existing study report or database was modified.
