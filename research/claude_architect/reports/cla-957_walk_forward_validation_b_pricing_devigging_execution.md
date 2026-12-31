# CLA-957: Walk-forward validation, B. Pricing, Devigging & Execution (pass 4)

**Claude Architect, Worker 3 · 2026-12-30 · research, spec and shadow prototype only.**

- No bets were placed. No RFQs were created or accepted. No production code was edited, no daemon was touched, and nothing was committed or pushed.
- No SQLite database, `-wal`/`-shm` file or parquet file was opened.
- Every graded row is from a game on or before December 26, 2026. The December 27+ holdout stays sealed: the forward file in section 8 was built from pre-game quotes only and carries no results.
- `python3`, `duckdb` and `jq -f` all need approval in this runner, so every number comes from inline `jq`. The prototype `CLA-957_scripts/cla957_ladder_price_shadow.py` is **unexecuted**.
- No heavy compute was needed (each pass ran in under a minute), so nothing was offloaded.

Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "B. Pricing, Devigging & Execution" (items 5–8).

Earlier passes on this topic, none repeated here: CLA-191 (walk-forward, pass 1), CLA-281 (prototype), CLA-379 (leg rules), CLA-470 (post-mortem), CLA-562 (cross-sport), CLA-655 (live and sharp), CLA-687 (pass 2), CLA-723, CLA-785 (pass 3).

---

## 1. Verdict

**Reject every change to the leg probability. Promote nothing.** The tight Kalshi mid stays the leg probability. This pass adds 328 looks and 0 promotions; the CLA-655 → CLA-785 ledger for this topic now stands at 1,238 looks and 0 promotions.

What is new in this pass:

1. **A third graded panel.** Earlier passes used the tracker (NBA props, NHL points, NCAAB lines) and placed legs. This pass uses Kalshi **period markets** (NBA quarter and half totals, spreads and team totals; NHL period totals and spreads): 83,621 markets, 343 NBA and 350 NHL games, November 6 to December 26, each with a YES bid and ask taken 2 hours or more before the start. It is the first graded source on disk with **complete Kalshi ladders** (13 to 19 total rungs per game and period).
2. **A test earlier passes could not run.** Gap-audit item 5 says to fit a distribution to the market and price the alternate rungs from it. Earlier passes re-priced an outer rung from the single rung nearest 50%. Here each rung is re-priced from the rest of its own ladder, four ways, never using its own quote.

| # | Question | Test | Result on legs rated 90%+ | Verdict |
|---|---|---|---|---|
| 1 | Does a ladder-fitted price beat the rung's own tight mid? (item 5) | 9,756 tight NBA period legs with four leave-one-out ladder arms; walk-forward blend on 8,390 test legs, 38 dates | Own mid: hit 92.45% vs 92.70% claimed (−0.26 pp, SE 0.41). Best walk-forward blend changes Brier by −0.46 ×10⁻⁴ (SE 0.37); the four-neighbour arm by −0.15 (0.12) | **Reject** on tight quotes |
| 2 | Same question when the rung's own quote is 6c or wider | 3,432 wide legs; walk-forward blend on 2,310 test legs, 33 dates | Own mid is still calibrated (+0.09 pp, SE 0.49). The walk-forward weight on the four-neighbour ladder fit goes to 1.0 and Brier improves by −3.00 ×10⁻⁴ (SE 1.41, t −2.1) | **Shadow lead S957-1**, not promotable: t 2.1, one of 12 blend looks, and 80% of wide legs are from November |
| 3 | Is the main line a median that a symmetric model mis-prices at the tails? (item 5) | Centre-fit normal vs own mid on NBA period totals; implied ladder shape on 1,849 ladders | Kalshi ladders already price the shape: in quarters and first halves both tails are 3–8% thinner than a normal fitted to the centre, and the low side is thinner than the high side in 75–83% of quarter ladders. The normal under-claims ceilings by 0.5 pp and floors by 0.9 pp | **Reject.** The error has the opposite sign to MLB and NFL game totals, so do not transfer a median-to-mean correction |
| 4 | Which devig of a two-sided quote? | Ask, proportional, power and mid on 9,778 tight and 3,972 wide NBA legs | Tight: mid −0.26 (0.41), power −1.09 (0.42), proportional +0.97 (0.40), ask −1.75 (0.43). Wide: mid +0.16 (0.48), power −2.28, proportional +3.04, ask −3.48 | **Mid confirmed** on a third panel; a fitted bid weight converges to 0.52 on wide quotes |
| 5 | Maker "optimism tax" by side (item 7) | Tight NBA period legs by side | NO −0.41 (0.47), YES +0.22 (0.91) at the mid. Legs hit 1.4–1.9 pp under the ask and 1.1–1.8 pp over the bid | **Reject** a side effect. The tax is the half-spread |
| 6 | Walk-forward side, class and band shifts | Expanding window, 8,407 test legs | All three are worse than the mid: +1.04 (0.70), +0.79 (1.27), +0.32 (0.60) ×10⁻⁴ | **Reject** |
| 7 | Ladder arm on tracker prop ladders (protected-floor and NO-ceiling classes) | 3,555 tracker legs at 90%+ in ladders of 3+ rungs, Dec 3–26 | NBA NO ceilings: mid −0.14 (1.14), ladder arms tie. NBA YES floors: mid +0.40 (1.50); a linear ladder arm under-claims by 3.5 pp and a square-root one over-claims by 1.5 pp | **Reject.** The ladder answer depends on the curve chosen; the mid does not |

What this means for winning each leg:

- **90%+ legs.** The own tight mid is calibrated on a third independent panel. No devig choice, ladder fit, side shift, class shift or band shift improves it.
- **Protected star floors.** Nothing here changes them. `*PROT` stays mandatory on every YES player prop. No graded `*PROT` quote history exists on disk, so the leg probability remains the standard twin's tight mid and the 96c rule from CLA-785 stands. Re-deriving a floor from the rest of the ladder is worse than its own mid.
- **NO ceilings.** Calibrated at the mid (740 tracker legs, −0.14 pp). No ladder arm beats it.
- **Tail-total boosters.** NBA period total NO-over legs at 90%+ hit 93.18% against a 92.37% mid (+0.81 pp, SE 0.61) and a 93.96% ask (−0.79). A normal model centred on the main line would have rated them 91.87%. The mid is the better number.
- **Dabble 16-leg slips.** No test was possible: the graded Dabble extracts of CLA-055, CLA-088 and CLA-111 are no longer on disk. No change; slips stay at exactly 16 legs.
- **Combo multiplier efficiency.** The spread is the cost. Sixteen tight period legs bought at the ask pay 0.77–0.78 of the same legs at the mid; sixteen wide ones pay 0.54. On a $10 ticket of sixteen legs at the tight averages (mid 92.70c, ask 94.19c) that is $26.06 against $33.63.
- **Pre-bet and post-mortem audit.** One schema (`cla957.pricing_ladder_shadow.v1`), six flags (four of them apply to the period file), 2,583 sealed forward rows.

---

## 2. Data, method and leakage control

### 2.1 Sources

| Source | Rows used | Window | Contents |
|---|---|---|---|
| `CLA-939_scripts/per939_raw.jsonl` (built by CLA-939 from `research/strategy_lab/leg_selection_grid_data/periods/`) | 83,621 period markets; 74,395 on ladders (totals, spreads, team totals) | Game dates Nov 6–Dec 26, 49 dates | YES bid and ask = close of the last hourly candle at or before start − 2 h; settlement |
| `CLA-957_scripts/lf957.jsonl` (this pass) | 49,635 two-sided legs with own mid ≥ 0.70 | same | Each leg with four leave-one-out ladder probabilities |
| `CLA-809_scripts/lad_pav.jsonl` → `CLA-957_scripts/lk957.jsonl` | 9,326 tracker legs in ladders of 3+ same-snapshot rungs; 3,555 at 90–99c | Dec 3–26 (NCAAB to Dec 23) | NBA props, NCAAB totals and spreads; quote at tip − 30 min |
| `periods/snapshots.json`, Dec 27–29 tickers | 2,583 legs at mid 80–99c | Dec 27–29 | **Quotes only.** Section 8 |

Sports. NBA and NHL carry the period panel; NBA and NCAAB carry the tracker ladders. NCAAB is reported for research only. No graded Kalshi ladder history exists on disk for NFL, NCAAF or MLB (the sibling brief CLA-955 read one quote-only snapshot of NFL total ladders for 11 games this morning), so item 5 in those sports still rests on the book-line tests of CLA-191, CLA-562, CLA-874 and CLA-955. Soccer, tennis and UFC appear in no input.

### 2.2 Legs and ladders

- **Leg.** The high side of a market: YES if the YES mid is 0.50 or more, otherwise NO. `p` is the own-side mid, `ask` and `bid` the own-side quote. One-sided books (YES bid ≤ 0.1c or YES ask ≥ 99.9c) cannot be bought on the high side and are excluded as targets.
- **Classes.** Total NO-over (the tail-total booster), total YES-over (a floor), spread NO (a team does not win the period by more than the strike), team-total NO-over and YES-over.
- **Ladder.** All rungs of one game, period and market type. A spread ladder joins both teams on one margin axis.
- **Width.** "Tight" is 5c or less, "wide" is 6c or more.

### 2.3 Ladder arms (never use the target's own quote)

Rungs usable in a fit are two-sided, 6c wide or less, with P(over) between 2% and 98%. Each is mapped to z = Φ⁻¹(P(over)) and a straight line is fitted against the strike.

| Arm | Rungs used | What it stands for |
|---|---|---|
| `p2` | the 2 nearest other rungs | neighbour interpolation |
| `p4` | the 4 nearest other rungs | local ladder smoothing |
| `pg` | every other rung | one normal fitted to the whole market (the Unabated idea in full) |
| `pc` | other rungs with P(over) 20–80% | a symmetric normal anchored on the centre: the "main line plus one SD" shape that `normal_tail_under` uses |

### 2.4 Walk-forward and errors

- The ladder arms have no fitted parameter: each uses only quotes from the same pre-game snapshot.
- Blends and shifts are expanding-window walk-forward with a 10-date burn-in: every weight or offset for a test date comes from strictly earlier dates.
- Metrics: hit rate, mean claimed probability, gap (hit − claim, pp), Brier, paired Brier difference (×10⁻⁴; negative favours the first-named arm), sample size.
- Standard errors are clustered by slate date (48 dates), which also covers the fact that one game result settles every rung of a ladder.

---

## 3. Period panel: does a ladder-fitted price beat the own mid?

### 3.1 By quote width and price band (NBA, all four arms present)

| Width | Band | Legs | Hit % | Mid % | Ask % | Hit − mid (SE) | Hit − ask | `p4` − mid Brier (SE) | `pg` − mid (SE) | `pc` − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1–3c | 80–85 | 4,049 | 82.59 | 82.43 | 83.44 | +0.15 (0.77) | −0.85 | +0.29 (0.73) | +0.29 (0.96) | +1.50 (0.74) |
| 1–3c | 85–90 | 4,778 | 87.69 | 87.47 | 88.51 | +0.22 (0.69) | −0.82 | −0.08 (0.56) | −0.18 (0.66) | +0.02 (1.02) |
| 1–3c | 90–93 | 3,709 | 91.59 | 91.53 | 92.56 | +0.06 (0.57) | −0.97 | +0.39 (0.53) | −0.17 (0.56) | −0.26 (0.81) |
| 1–3c | 93–96 | 2,125 | 94.54 | 94.29 | 95.37 | +0.25 (0.49) | −0.83 | −0.62 (0.59) | −0.46 (0.60) | +0.42 (0.89) |
| 1–3c | 96–99 | 293 | 94.20 | 96.43 | 97.51 | −2.23 (1.46) | −3.31 | −0.56 (1.96) | −1.01 (1.98) | −1.40 (2.35) |
| 4–5c | 80–85 | 2,097 | 82.74 | 82.38 | 84.62 | +0.35 (0.77) | −1.88 | −1.12 (0.97) | −1.00 (1.11) | −2.44 (1.32) |
| 4–5c | 85–90 | 2,551 | 88.91 | 87.35 | 89.60 | +1.55 (0.57) | −0.69 | −0.19 (0.81) | −0.16 (0.75) | +1.53 (1.37) |
| 4–5c | 90–93 | 2,329 | 91.16 | 91.60 | 93.82 | −0.45 (0.66) | −2.66 | −0.60 (0.69) | −0.53 (0.85) | +0.30 (1.48) |
| 4–5c | 93–96 | 1,093 | 93.23 | 94.27 | 96.55 | −1.04 (0.86) | −3.32 | +0.17 (1.01) | −1.04 (1.46) | −0.77 (2.52) |
| 4–5c | 96–99 | 207 | 94.20 | 96.25 | 98.34 | −2.05 (1.66) | −4.14 | −0.97 (2.55) | −2.20 (2.31) | −3.08 (3.22) |
| 6–10c | 80–85 | 1,352 | 82.25 | 82.38 | 85.77 | −0.13 (1.15) | −3.52 | +0.42 (2.98) | +0.26 (2.50) | +0.06 (2.92) |
| 6–10c | 85–90 | 2,023 | 87.59 | 87.30 | 90.63 | +0.29 (0.81) | −3.04 | +1.56 (1.28) | +3.16 (1.28) | +2.48 (2.10) |
| 6–10c | 90–93 | 2,071 | 91.55 | 91.62 | 94.92 | −0.07 (0.58) | −3.37 | −2.11 (1.28) | −1.63 (1.27) | −2.71 (2.08) |
| 6–10c | 93–96 | 1,211 | 94.47 | 94.24 | 97.80 | +0.23 (0.71) | −3.33 | −3.46 (1.42) | −2.50 (1.51) | −2.08 (1.81) |
| 6–10c | 96–99 | 51 | 96.08 | 96.00 | 99.00 | +0.08 (2.89) | −2.92 | −2.08 (3.65) | −4.85 (9.06) | −5.75 (13.26) |
| 11c+ | 80–85 | 115 | 86.09 | 82.24 | 91.03 | +3.85 (3.29) | −4.95 | −13.8 (12.9) | −15.0 (13.2) | −16.2 (13.9) |
| 11c+ | 85–90 | 122 | 87.70 | 87.35 | 94.98 | +0.36 (3.37) | −7.27 | +14.4 (24.5) | +12.4 (25.9) | +17.4 (29.4) |
| 11c+ | 90–93 | 83 | 92.77 | 91.83 | 98.24 | +0.95 (2.61) | −5.47 | +11.1 (9.9) | +13.1 (10.1) | +12.9 (11.3) |

(Sixteen legs at 11c+ and 93–96c all hit; that cell is omitted.)

Readings:

- **The own mid is calibrated at every width through 10c.** Of 14 cells at 10c or tighter with 200+ legs, one exceeds 2 SE (4–5c, 85–90: +1.55, SE 0.57), which is about what chance gives.
- **The ask over-claims by half the width**: about 0.9 pp at 1–3c, 2.7–3.3 pp at 4–5c, 3.0–3.5 pp at 6–10c and 5–7 pp beyond.
- **No ladder arm beats the mid on tight quotes.** For the three arms shown, differences are within 1.1 SE in every 1–5c cell at 90–96c. The two-neighbour arm (not shown) is worse than the mid by 2.3 SE in one of those cells (4–5c, 93–96c: +2.35, SE 1.02).
- **On 6–10c quotes at 90–96c the neighbour arms lead** (−2.11 and −3.46, 1.6 and 2.4 SE). Section 4 tests this walk-forward.
- **96–99c.** Tight legs hit 94.2% against a 96.3–96.4% mid in both tight width classes (500 legs together). Section 3.3 splits it by month.

### 3.2 By class, 90–99c (NBA, all four arms present)

| Class | Width | Legs | Hit % | Mid % | Ask % | `pc` % | Hit − mid (SE) | Hit − ask (SE) | `pc` − mid Brier (SE) | `pg` − mid (SE) | `p4` − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Spread NO | tight | 5,106 | 92.03 | 93.02 | 94.42 | 92.68 | −0.99 (0.64) | −2.39 (0.65) | −1.25 (0.87) | −0.63 (0.45) | −0.21 (0.35) |
| Spread NO | wide | 1,984 | 93.65 | 92.78 | 96.24 | 92.34 | +0.87 (0.59) | −2.59 (0.60) | −1.81 (1.27) | −1.26 (0.82) | −1.59 (1.07) |
| Total NO-over | tight | 2,198 | 93.18 | 92.37 | 93.96 | 91.87 | +0.81 (0.61) | −0.79 (0.61) | +2.41 (1.42) | +0.27 (0.72) | +0.43 (0.57) |
| Total NO-over | wide | 639 | 92.02 | 92.55 | 96.03 | 92.07 | −0.53 (1.33) | −4.01 (1.33) | +4.54 (3.00) | +1.12 (2.60) | −3.05 (3.35) |
| Total YES-over | tight | 2,173 | 92.50 | 92.50 | 94.08 | 91.56 | 0.00 (0.96) | −1.58 (0.97) | −0.21 (2.36) | −0.84 (1.30) | −0.12 (0.64) |
| Total YES-over | wide | 694 | 90.92 | 92.47 | 95.84 | 91.11 | −1.55 (1.65) | −4.92 (1.64) | −7.59 (6.00) | −4.78 (4.33) | −3.01 (3.22) |
| Team-total NO-over | tight | 125 | 92.80 | 90.96 | 92.54 | 91.03 | +1.84 (2.35) | +0.26 (2.30) | −2.07 (1.69) | −4.39 (1.73) | −6.59 (2.39) |
| Team-total YES-over | tight | 154 | 94.81 | 91.18 | 92.64 | 90.77 | +3.63 (1.90) | +2.16 (1.90) | +3.61 (2.47) | +2.02 (2.33) | −1.34 (2.07) |
| **All** | **tight** | **9,756** | **92.45** | **92.70** | **94.19** | **92.20** | **−0.26 (0.41)** | **−1.74 (0.43)** | −0.13 (0.76) | −0.48 (0.43) | −0.15 (0.28) |
| **All** | **wide** | **3,432** | **92.72** | **92.62** | **96.09** | **91.96** | **+0.09 (0.49)** | **−3.38 (0.49)** | −2.13 (1.80) | −1.60 (1.25) | −2.23 (1.18) |

(Wide team-total cells hold 74 and 41 legs and are omitted. The two-neighbour arm `p2` is +0.43 (0.31) on tight legs and −0.56 (1.41) on wide.)

Readings:

- **Tail-total boosters (total NO-over).** At the mid they run +0.81 pp (SE 0.61). The centre-fit normal rates them 0.5 pp lower than the mid and scores worse (+2.41 ×10⁻⁴, 1.7 SE). A symmetric model from the main line is the wrong tool here.
- **Total YES-over floors** sit exactly on the mid (0.00, SE 0.96). The normal rates them 0.9 pp lower.
- **Spread NO** runs −0.99 pp (SE 0.64) on tight quotes and +0.87 (0.59) on wide. The signs disagree, so there is no class effect to act on. On tight quotes it is the worst class against the ask (−2.39 pp, against −0.79 and −1.58 for the two total classes), which matches the negative alt-spread value CLA-470 measured on placed legs.
- **Team totals** are small (125 and 154 legs). The YES-over cell (+3.63, SE 1.90) is the same lead CLA-939 logged as S939-2.

### 3.3 Stability by month (tight, 90–99c, NBA, all two-sided legs)

| Class | Nov 6–30: legs, hit − mid (SE) | Dec 1–26: legs, hit − mid (SE) |
|---|---|---|
| Spread NO | 1,989, **−1.99 (0.90)** | 3,124, −0.37 (0.88) |
| Total NO-over | 959, +1.71 (0.90) | 1,245, +0.15 (0.80) |
| Total YES-over | 915, −1.29 (1.48) | 1,265, +0.90 (1.23) |
| Team-total NO-over | 25, +1.18 (4.18) | 102, +2.14 (2.72) |
| Team-total YES-over | 22, +0.14 (6.68) | 132, +4.21 (1.91) |
| 96–99c band, all classes | 223, **−3.55 (1.58)** | 277, −1.03 (1.67) |

Every class gap of about 2 SE in November shrinks to within 1 SE in December. The market tightened over the same period: NBA legs 6c or wider at mid 80c+ number 7,291 in November and 1,605 in December. The 96–99c shortfall and the spread-NO shortfall are November effects that have faded. They are logged as watch items W957-2 and W957-1 and are not rules.

By class in the 96–99c band (tight): spread NO 411 legs −2.21 (1.37); total YES-over 46 legs −7.18 (4.57); total NO-over 43 of 43 hit.

NHL period legs (tight, 90–99c, 1,171 legs) run −1.80 pp (SE 0.85) against the mid, the shortfall CLA-939 already reported as fading. NHL ladders hold 2–3 rungs, so no ladder arm can be fitted there.

---

## 4. Walk-forward: blending a ladder arm with the mid

Prediction = mid + w × (arm − mid). The weight w is refit for each test date from all earlier dates (same width class, mid 90c+), clipped to 0–1.

| Width | Arm | Test legs | Dates | Weight, first → last fold | Raw weight range | Blend − mid Brier ×10⁻⁴ (SE) | t |
|---|---|---|---|---|---|---|---|
| Tight | `p2` | 8,390 | 38 | 0.56 → 0.17 | −0.18 to 0.56 | +0.10 (0.06) | +1.7 |
| Tight | `p4` | 8,390 | 38 | 0.29 → 0.74 | 0.19 to 0.74 | −0.15 (0.12) | −1.3 |
| Tight | `pg` | 8,390 | 38 | 0.00 → 1.00 | −0.13 to 1.50 | −0.46 (0.37) | −1.2 |
| Tight | `pc` | 8,390 | 38 | 0.00 → 0.55 | −0.53 to 0.76 | −0.22 (0.35) | −0.6 |
| Tight | bid weight λ | 8,390 | 38 | 0.59 → 0.39 | 0.22 to 0.59 | +0.16 (0.46) | +0.3 |
| Wide | `p2` | 2,310 | 33 | 0.00 → 0.66 | −0.19 to 0.71 | −0.87 (0.57) | −1.5 |
| Wide | **`p4`** | 2,310 | 33 | 0.69 → 1.00 | 0.69 to 2.19 | **−3.00 (1.41)** | **−2.1** |
| Wide | `pg` | 2,310 | 33 | 0.78 → 1.00 | 0.78 to 1.91 | −2.07 (1.53) | −1.4 |
| Wide | `pc` | 2,310 | 33 | 1.00 → 1.00 | 0.93 to 1.56 | −2.40 (2.19) | −1.1 |
| Wide | bid weight λ | 2,310 | 33 | 0.66 → 0.52 | 0.52 to 0.66 | +0.90 (0.70) | +1.3 |

Test-set hit rate and mid: tight 92.37% vs 92.69%; wide 92.29% vs 92.66%.

Readings:

- **Tight quotes: no gain.** The best arm moves Brier by under half a unit in the fourth decimal place, at 1.2–1.3 SE.
- **Wide quotes: the data prefer the ladder to the rung's own mid.** The fitted weight on the four-neighbour arm is at or above 1.0 in every fold, and the walk-forward Brier improves at 2.1 SE. This is the one new lead of the pass (**S957-1**). It does not reach the promotion bar (forward t ≥ 3.0), it is the best of 12 blend looks, and its sample is mostly November.
- **A fitted bid weight** (λ = 0.5 is the mid) ends at 0.39 on tight quotes and 0.52 on wide, and is no better than the mid in either. The mid, not the ask and not the bid, is the right point of a wide two-sided quote as well.

### 4.1 Ladder disagreement as a gate

A leg is "rich versus its ladder" when its own mid is 1.5 pp or more above the four-neighbour value, and "cheap" when 1.5 pp or more below.

| Width | Flag | Legs | Hit % | Mid % | `p4` % | Hit − mid (SE) | Nov 6–30 | Dec 1–26 |
|---|---|---|---|---|---|---|---|---|
| Tight | in line | 9,495 | 92.39 | 92.70 | 92.62 | −0.31 (0.41) | −1.02 (0.64) | +0.14 (0.53) |
| Tight | rich | 214 | 93.93 | 92.99 | 91.06 | +0.94 (1.79) | +0.63 (2.13) | +2.17 (2.84) |
| Tight | cheap | 67 | 95.52 | 92.37 | 94.20 | +3.15 (2.60) | +4.76 (2.73) | +1.03 (4.88) |
| Wide | in line | 3,226 | 93.06 | 92.65 | 92.57 | +0.41 (0.50) | +1.01 (0.54) | −1.99 (0.92) |
| Wide | rich | 241 | 88.38 | 92.16 | 89.77 | −3.78 (2.47) | −5.45 (2.60), 195 legs | +3.33 (4.52), 46 legs |
| Wide | cheap | 107 | 93.46 | 92.46 | 94.51 | +1.00 (2.56) | +4.09 (1.85) | −11.69 (10.28), 21 legs |

On tight quotes a leg whose mid sits above its ladder hits at its mid, so the flag vetoes nothing. On wide quotes the flagged legs point the expected way in November and the other way in December. **Rejected as a gate.** The flags are logged in shadow only.

---

## 5. Item 5 at the Kalshi price: shape of the ladder

### 5.1 What the market's own ladders imply (NBA period totals)

Probit slopes were fitted on three parts of each total ladder: the centre (P(over) 20–80%), the low strikes (P(over) above 60%, the floor side) and the high strikes (P(over) below 40%, the ceiling side). The implied SD is 1 ÷ |slope|.

| Period | Ladders | Implied SD, centre | Floor side | Ceiling side | Floor ÷ centre | Ceiling ÷ centre | Ladders where the ceiling side is thinner than the floor side |
|---|---|---|---|---|---|---|---|
| 1Q | 343 | 8.51 | 7.90 | 8.25 | 0.930 | 0.970 | 22% |
| 2Q | 341 | 8.40 | 7.78 | 8.06 | 0.927 | 0.961 | 25% |
| 3Q | 322 | 8.40 | 7.74 | 8.05 | 0.923 | 0.960 | 23% |
| 4Q | 310 | 8.65 | 7.97 | 8.37 | 0.923 | 0.970 | 17% |
| 1H | 343 | 12.16 | 11.39 | 11.53 | 0.938 | 0.949 | 43% |
| 2H | 190 | 12.49 | 11.99 | 13.44 | 0.960 | 1.076 | 10% |

Readings:

- Kalshi's ladders are **not** a normal read off the main line. In quarters and first halves both tails are priced thinner than the centre implies, by 3–8%. In second halves the floor side is 4% thinner and the ceiling side 8% fatter (190 ladders).
- The low side is thinner than the high side in 75–83% of quarter ladders (57% in first halves, 90% in second halves). That is a right skew, already in the prices.
- So the question CLA-874 left open, whether the Kalshi mid already prices the tail asymmetry, is answered for NBA period totals: it does.

### 5.2 Does a symmetric model from the centre do better than the mid? No

From section 3.2, tight quotes at 90–99c:

| Side | Legs | Hit % | Own mid % | Centre-fit normal % | Hit − mid (SE) | Hit − normal (SE) | Normal − mid Brier (SE) |
|---|---|---|---|---|---|---|---|
| Total NO-over (ceiling) | 2,198 | 93.18 | 92.37 | 91.87 | +0.81 (0.61) | +1.31 (0.65) | +2.41 (1.42) |
| Total YES-over (floor) | 2,173 | 92.50 | 92.50 | 91.56 | 0.00 (0.96) | +0.94 (0.96) | −0.21 (2.36) |

The normal is too cautious on both tails. That is the **opposite** sign to MLB and NFL game totals, where a line-centred normal over-claims NO-over ceilings by 2.3–2.7 pp (CLA-191, CLA-281) and 0.9 pp (CLA-874). A median-to-mean or side correction learned on MLB or NFL book lines must not be carried to NBA period totals, and on any market that has a Kalshi ladder the rung's own mid already holds the shape.

A sibling brief finished this morning supports the same reading from the other direction. CLA-955 found, from quotes alone, that 11 Kalshi NFL total ladders price the fat upper tail of NFL totals at about its historical size, while the production sharp price (a symmetric normal) does not. I did not re-derive that result. Taken with the graded NBA result here, the shape error sits in our symmetric model price, not in the Kalshi mid, and its sign differs by product.

### 5.3 Side offsets (item 7) and other shifts, walk-forward

Tight NBA period legs at 90–99c, by side:

| Side | Legs | Hit % | Mid % | Ask % | Bid % | Hit − mid (SE) | Hit − ask (SE) | Hit − bid (SE) |
|---|---|---|---|---|---|---|---|---|
| NO | 7,444 | 92.38 | 92.79 | 94.25 | 91.33 | −0.41 (0.47) | −1.87 (0.48) | +1.05 (0.47) |
| YES | 2,334 | 92.63 | 92.41 | 93.99 | 90.83 | +0.22 (0.91) | −1.36 (0.93) | +1.80 (0.90) |

Walk-forward shift added to the mid (earlier-date mean of hit − mid, shrunk by n ÷ (n + 200)); 8,407 test legs on 38 dates:

| Shift | Shifted − mid Brier ×10⁻⁴ (SE) |
|---|---|
| By side | +1.04 (0.70) |
| By class (market × side) | +0.79 (1.27) |
| By price band | +0.32 (0.60) |
| Band shift, scored on the 96–99c band only (401 legs) | −2.14 (5.53) |

Every shift is worse than the plain mid or indistinguishable from it. There is no side effect to harvest, and the "optimism tax" is the half-spread on this panel too, as CLA-191 found on the tracker.

---

## 6. Devig arms on a third panel, and what the spread costs

### 6.1 Which devig of a two-sided quote (90–99c)

| Panel | Width | Legs | Hit % | Mid | Ask | Proportional | Power | Hit − mid (SE) | Hit − ask | Hit − prop. | Hit − power | Ask − mid Brier (SE) | Prop. − mid (SE) | Power − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA periods | tight | 9,778 | 92.44 | 92.70 | 94.19 | 91.47 | 93.53 | −0.26 (0.41) | −1.75 | +0.97 | −1.09 | +3.72 (1.31) | +0.90 (1.00) | +1.52 (0.73) |
| NBA periods | wide | 3,972 | 92.72 | 92.56 | 96.20 | 89.68 | 95.00 | +0.16 (0.48) | −3.48 | +3.04 | −2.28 | +12.76 (3.37) | +9.80 (2.62) | +6.07 (2.25) |
| NHL periods | tight | 1,171 | 89.67 | 91.47 | 92.79 | 90.41 | 92.13 | −1.80 (0.85) | −3.12 | −0.74 | −2.47 | +6.11 (2.43) | −1.98 (1.91) | +2.53 (1.22) |

(Additive and Shin devigs of a two-sided Kalshi quote both equal the mid. Eighteen wide NHL legs are omitted.)

- The mid is the only arm within 1 SE of the hit rate on NBA legs at both widths.
- The wider the quote, the more the other arms fail: on wide quotes proportional devig is 3.0 pp low and power devig 2.3 pp high.
- This repeats CLA-281, CLA-379 and CLA-562 on a different product, with one difference: on the tracker the power devig matched the mid; here it runs about 1 pp high even on tight quotes.

### 6.2 Spread cost per leg and per sixteen legs

| Panel | Width | Band | Legs | Mean width | ln(ask ÷ mid) per leg | 16-leg payout kept | Share of the leg's log-multiple lost |
|---|---|---|---|---|---|---|---|
| NBA periods | tight | 90–93 | 6,058 | 2.98c | 0.0161 | 0.773 | 18% |
| NBA periods | tight | 93–96 | 3,220 | 2.96c | 0.0156 | 0.779 | 27% |
| NBA periods | tight | 96–99 | 500 | 3.00c | 0.0154 | 0.781 | 42% |
| NBA periods | wide | 90–93 | 2,557 | 7.30c | 0.0390 | 0.535 | 45% |
| NBA periods | wide | 93–96 | 1,364 | 7.30c | 0.0380 | 0.544 | 64% |
| NHL periods | tight | 90–93 | 1,062 | 2.65c | 0.0144 | 0.794 | 16% |

In dollars, at the 90–99c class averages of section 3.2:

- Sixteen tight legs (mid 92.70c, ask 94.19c): a $10 ticket pays $33.63 at the mids and $26.06 at the asks.
- Sixteen wide legs (mid 92.62c, ask 96.09c): $34.10 at the mids and $18.93 at the asks.

These are price costs before any RFQ haircut. They are reported in the audit and never used as a leg probability. The period books here are about 3c wide, against about 2c on tracker props (CLA-191 measured 0.84–0.87 kept over sixteen legs there), so period boosters cost more per leg than prop legs.

Forward, prices only: on the December 27–29 quotes the 1,037 tight legs at 90%+ average a 92.40c mid and a 93.60c ask. Sixteen such legs keep 0.814 of the mid payout. The books are still tightening.

---

## 7. Tracker ladders: protected-floor and NO-ceiling classes

The tracker logs only rungs the model rated 0.70 or higher, so a prop ladder there has its two tails and no centre. The same leave-one-out fit was run on ladders of 3+ rungs quoted at one snapshot (tip − 30 min). `q2` is a line through the 2 nearest other rungs in the threshold; `qs` is the same in the square root of the threshold; `qa` uses every other rung.

### 7.1 Legs with own mid 90–99c

| Class | Width | Legs | Dates | Hit % | Mid % | `q2` % | `qs` % | Hit − mid (SE) | Hit − `q2` (SE) | Hit − `qs` (SE) | `q2` − mid Brier (SE) | `qs` − mid (SE) | `qa` − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA prop NO ceiling | tight | 740 | 18 | 93.24 | 93.38 | 94.98 | 92.74 | −0.14 (1.14) | −1.74 (1.10) | +0.50 (1.12) | −0.77 (3.86) | −1.47 (1.86) | −0.78 (4.10) |
| NBA prop YES floor | tight | 277 | 17 | 92.78 | 92.38 | 89.26 | 94.28 | +0.40 (1.50) | +3.52 (1.60) | −1.50 (1.51) | +28.4 (22.2) | +2.37 (6.12) | +28.6 (21.8) |
| NCAAB total NO | tight | 639 | 19 | 93.43 | 92.91 | 92.95 | 92.86 | +0.52 (1.48) | +0.48 (1.46) | +0.57 (1.46) | −1.70 (2.06) | −0.82 (2.09) | −2.07 (2.27) |
| NCAAB total YES | tight | 689 | 18 | 91.87 | 92.70 | 92.51 | 92.62 | −0.83 (1.52) | −0.64 (1.49) | −0.74 (1.50) | +1.95 (1.28) | +2.31 (1.25) | +0.25 (2.38) |
| NCAAB spread NO | tight | 794 | 19 | 93.95 | 94.87 | 94.89 | 94.39 | −0.91 (0.82) | −0.93 (0.82) | −0.43 (0.88) | −2.24 (1.03) | +5.78 (4.25) | −1.86 (1.39) |
| NCAAB spread YES | tight | 155 | 18 | 97.42 | 94.63 | 93.98 | 95.40 | +2.79 (1.94) | +3.43 (1.97) | +2.02 (2.02) | +11.2 (9.8) | −0.91 (8.51) | +8.77 (12.5) |
| NCAAB spread NO | wide | 98 | 9 | 85.71 | 94.19 | 94.96 | 93.48 | **−8.48 (2.39)** | −9.25 (2.53) | −7.77 (2.52) | +22.5 (8.2) | −48.1 (14.9) | +12.8 (6.6) |
| NCAAB total NO | wide | 73 | 12 | 89.04 | 92.81 | 92.15 | 92.04 | −3.77 (3.16) | −3.11 (3.24) | −3.00 (3.23) | +103 (52) | +97 (49) | +107 (59) |
| NCAAB total YES | wide | 70 | 10 | 91.43 | 92.88 | 92.42 | 92.57 | −1.45 (3.19) | −0.99 (3.28) | −1.14 (3.26) | +9.2 (9.7) | +5.3 (8.2) | +0.6 (8.1) |

(Wide NBA prop cells hold 5 and 2 legs. NCAAB is research only.)

### 7.2 Legs with own mid 80–90c

| Class (tight) | Legs | Hit % | Mid % | `q2` % | Hit − mid (SE) | Hit − `q2` (SE) | `q2` − mid Brier (SE) |
|---|---|---|---|---|---|---|---|
| NBA prop NO ceiling | 757 | 85.07 | 85.02 | 85.31 | +0.05 (1.06) | −0.24 (1.00) | +7.8 (11.7) |
| NBA prop YES floor | 605 | 86.12 | 85.11 | 77.18 | +1.00 (1.51) | **+8.94 (1.59)** | +90.4 (34.3) |
| NCAAB total NO | 745 | 86.17 | 85.68 | 85.68 | +0.49 (1.73) | +0.50 (1.78) | +10.4 (6.4) |
| NCAAB total YES | 675 | 83.56 | 85.05 | 84.99 | −1.49 (1.71) | −1.44 (1.73) | +7.2 (3.5) |
| NCAAB spread NO | 390 | 85.13 | 85.11 | 85.05 | +0.02 (1.90) | +0.07 (1.92) | +15.1 (11.4) |

Readings:

- **NBA NO ceilings.** The own mid is calibrated (−0.14 pp at 90%+, +0.05 at 80–90c). Ladder arms tie it; none is better at even 1 SE.
- **NBA YES floors (the protected-floor class, scored on the standard twin).** The own mid is calibrated (+0.40 and +1.00 pp). A ladder arm straight in the threshold under-claims the floor by 3.5 pp at 90%+ and 8.9 pp at 80–90c. The square-root variant over-claims by 1.5 pp. The sign of the ladder's error depends on the curve chosen, so a floor cannot be re-derived from the other rungs. This repeats CLA-191 section 3.4 and CLA-562 with a different construction.
- **NCAAB lines.** On tight quotes the ladder arms tie the mid (best cell: spread NO `q2`, 2.2 SE, one of 75 looks). On wide spread-NO quotes the mid over-claims by 8.5 pp (98 legs, 9 dates) and no ladder arm repairs it: their claims are 93.5–95.0% against an 85.7% hit rate. The square-root arm does score better than the mid on those 98 legs (−48.1, SE 14.9, 3.2 SE) while the straight arm scores worse on the same legs (+22.5, SE 8.2); the pair cancels and the cell is below the Holm bar. This is the known tracker width trap (CLA-701), and it is the opposite of the period panel, where wide mids are calibrated. **The S957-1 lead therefore does not transfer to the tracker**, which is a second reason it stays in shadow.
- `*PROT` quotes are not in the tracker. The rule in force is unchanged: buy the `*PROT` market, rate the leg at the standard twin's tight mid, and admit a `*PROT` YES only at 96c or more (CLA-785: 85 of 85 at 96c+, −7.2 pp at 90–96c).

---

## 8. Sealed forward file (December 27–29, quotes only)

`CLA-957_scripts/shadow_fwd_dec27_29.jsonl` holds 2,583 period legs at mid 80–99c from `periods/snapshots.json`, with the frozen leg probability (mid), the four-neighbour ladder value and the flags of section 9.2. Every quote is 2 hours or more before the start, and `result` is null on every row. No settlement file was read for these tickers; the strike is parsed from the ticker.

Rows by slate: December 27, 1,198; December 28, 436; December 29, 949.

| Legs at mid 90–99c (1,046) | Count |
|---|---|
| Tight / wide | 1,037 / 9 |
| NBA spread NO / total NO-over / total YES-over | 526 / 202 / 216 |
| NBA team-total NO-over / YES-over | 11 / 18 |
| NHL spread NO / total YES-over | 44 / 29 |

Flags over all 2,583 rows: top band 96c+ 33, rich versus ladder 14, cheap versus ladder 16.

Registered tests, to be scored only after Blaine opens the December 27+ holdout:

| Test | Statement fixed now | Pass | Fail |
|---|---|---|---|
| R1 | Tight legs at 90–99c hit at their mid | \|hit − mid\| ≤ 2 date-clustered SE, and hit − ask ≤ 0 | Otherwise: re-open the anchor question |
| R2 (S957-1) | On wide legs the four-neighbour value has the lower Brier | Needs 2,000 graded wide legs on 20+ new dates and t ≤ −3.0 | Fewer than 300 wide legs in 30 slates: retire for lack of supply (3 slates gave 9) |
| R3 (W957-2) | 96–99c tight legs are short of their mid | Escalate to an audit WARN if hit − mid ≤ −2.0 pp at 2 SE on 400 new legs | Retire if hit − mid ≥ −1.0 pp on 400 new legs |
| R4 (W957-1) | NBA period spread NO is short of its mid | Same thresholds on 2,000 new legs | Retire if within ±1.0 pp (December 1–26 was −0.37) |

---

## 9. Implementable specification (shadow only)

Prototype: `CLA-957_scripts/cla957_ladder_price_shadow.py` (standard library; **unexecuted**; its self-test asserts the golden value in 9.3).

### 9.1 Feature definitions

| Field | Definition | Timing |
|---|---|---|
| `p_leg` | (own-side ask + own-side bid) ÷ 2 when the book is two-sided. Null when the own-side bid is under 30c or absent | The quote read at build time |
| `width_c`, `quote_class` | round(100 × (ask − bid)); `tight` ≤ 5c, `wide` ≥ 6c, `one_sided` when there is no probability | same |
| `p_ladder4` | Ladder value from the 4 nearest other rungs of the same ladder at the same snapshot: each usable rung (two-sided, ≤ 6c wide, P(over) 2–98%) gives z = Φ⁻¹(P(over)); least-squares line of z on strike; Φ(a + b × target strike), clipped to 0.3–99.7%, converted to the leg's side. Null with fewer than 3 usable rungs | same |
| `spread_retention` (ticket) | Π(p_leg ÷ ask) over priced legs | at ticket build |
| `spread_cost_dollars` (ticket) | stake × (1 ÷ Π p_leg − 1 ÷ Π ask) | at ticket build |

### 9.2 Flags and thresholds

| Flag | Condition | Shadow action |
|---|---|---|
| `UNPRICED_ONE_SIDED` | own-side bid < 0.30 or absent | No probability; the leg does not count toward a probability floor. Never substitute the ask |
| `WIDE_QUOTE` | `width_c` ≥ 6 | Keep `p_leg` = mid; log `p_ladder4` beside it (S957-1) |
| `TOP_BAND_96` | `p_leg` ≥ 0.96 | Log only (W957-2) |
| `RICH_VS_LADDER` / `CHEAP_VS_LADDER` | `p_leg` − `p_ladder4` ≥ +0.015 / ≤ −0.015 | Log only; rejected as a gate (4.1) |
| `YES_PROP_NOT_PROT` | a YES player prop that is not a `*PROT` market | Ticket-level block (standing rule, already enforced by the placer) |

None of these changes a leg probability or a ticket.

### 9.3 Pseudocode

```
for leg in candidates:                                  # after the existing gate, before the RFQ
    require leg.sport in {nba, nfl, nhl, ncaab, ncaaf, mlb}
    if leg.is_yes_player_prop and not leg.is_prot: flag YES_PROP_NOT_PROT
    if leg.bid is None or leg.bid < 0.30:
        flag UNPRICED_ONE_SIDED; p_leg = None; continue
    width_c = round(100 * (leg.ask - leg.bid))
    p_leg   = (leg.ask + leg.bid) / 2                   # the only probability used anywhere
    if width_c >= 6: flag WIDE_QUOTE
    if p_leg >= 0.96: flag TOP_BAND_96
    others = usable rungs of the same ladder and snapshot, target removed
    if len(others) >= 3:
        a, b      = least_squares(z = probit(P_over), x = strike, on the 4 nearest by |strike - target|)
        p_ladder4 = side_adjust(clip(Phi(a + b * target_strike), 0.003, 0.997))
        if p_leg - p_ladder4 >= 0.015: flag RICH_VS_LADDER
        if p_leg - p_ladder4 <= -0.015: flag CHEAP_VS_LADDER
    write leg row

ticket.spread_retention    = prod(p_leg / ask over priced legs)
ticket.spread_cost_dollars = stake * (1 / prod(p_leg) - 1 / prod(ask))     # reported, never acted on
```

Golden example (`KXNBA1HTOTAL-26DEC01ATLMIA-138`, NO Over 137.5 in the first half): own-side bid 0.90, ask 0.94, so `p_leg` 0.92 and `width_c` 4. The four nearest rungs (135.5, 139.5, 133.5, 131.5) give `p_ladder4` 0.9245; no flag. The centre-fit normal gives 0.9092. The leg won.

Ordering and construction rules from earlier passes are unchanged and assumed: sort by mid band first (R785-2); if a safer ceiling rung is at its exposure cap, switch to a different player, never a tighter rung (CLA-723 N2); Protected Picks on every Kalshi parlay; Dabble slips of exactly 16 legs.

### 9.4 Shadow-output schema `cla957.pricing_ladder_shadow.v1`

Leg row (one JSON line per candidate):

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla957.pricing_ladder_shadow.v1` |
| `ticker`, `sport`, `side` | string | Leg identity; `*PROT` tickers kept as placed |
| `slate`, `period`, `market`, `strike` | string / number | Where the market has them |
| `quote_ts`, `start_ts` | integer | Quote time and scheduled start (epoch seconds) |
| `ask`, `bid` | number or null | Own-side quote |
| `width_c`, `quote_class` | integer, string | 9.1 |
| `p_leg` | number or null | The leg probability (mid) |
| `p_ladder4` | number or null | Ladder cross-check |
| `flags` | list of strings | 9.2 |
| `action` | string | Always `shadow_only` |
| `result` | 0, 1 or null | Filled by the post-mortem join after settlement |

Ticket row: `ticket_id`, `stake_dollars`, `n_legs`, `n_priced`, `n_wide`, `n_unpriced`, `yes_prop_not_prot`, `p_all_hit_at_mid`, `spread_retention`, `spread_cost_dollars`, `action`.

Post-mortem use: join `result`, then report hit − `p_leg` by `quote_class` and by flag, and Brier(`p_ladder4`) − Brier(`p_leg`) on `WIDE_QUOTE` legs, per week, with date-clustered errors.

### 9.5 Promotion criteria

| Item | Status now | Promote to an audit WARN when | Retire when |
|---|---|---|---|
| `p_leg` = tight mid | In force (research standard since CLA-281) | n/a | R1 fails on the sealed file |
| S957-1: ladder value for wide two-sided quotes | Shadow lead | R2: 2,000 graded wide legs on 20+ new dates, walk-forward t ≤ −3.0, and the same sign on a second product (tracker or `*PROT` quotes). Then paper-test on single contracts, count in the ledger, and Blaine's yes | Under 300 wide legs in 30 slates, or the tracker sign stays opposite |
| W957-1: NBA period spread NO | Watch | R4 | R4 |
| W957-2: 96–99c band | Watch | R3 | R3 |
| Ladder-disagreement gate, side shift, class shift, band shift, centre-fit normal, proportional and power devig | **Rejected** | — | — |

General: every version is counted in the ledger, one holdout stays untouched (December 27+), nothing reaches a live ticket, Dabble slip or model without Blaine's explicit yes, and the research-only hold of December 27 applies.

---

## 10. Effect on the brief's priorities

| Priority | Result of this pass | Basis |
|---|---|---|
| 90%+ legs | Own tight mid calibrated: −0.26 pp (SE 0.41) on 9,756 NBA period legs | 3.2 |
| Protected star floors | No change. Ladder re-pricing of YES floors is wrong by +3.5 or −1.5 pp depending on the curve; the mid is +0.40 | 7.1 |
| NO ceilings | No change. Mid −0.14 pp on 740 legs; ladder arms tie | 7.1 |
| Tail-total boosters | Use the rung's own mid. NBA period NO-over: +0.81 pp vs mid, −0.79 vs ask. A line-centred normal is 0.5 pp too low here, the reverse of MLB and NFL | 3.2, 5.2 |
| Independent spread boosters | Period spread NO is the weakest class against the ask (−2.4 pp). November shortfall vs mid has faded (−0.37 in December) | 3.2, 3.3 |
| Dabble 16-leg accuracy | Not testable this pass (graded extracts gone). No change | — |
| Combo multiplier efficiency | Per-leg spread cost 0.016 log on tight period books, 0.039 on wide: sixteen legs keep 0.77–0.78 or 0.54 | 6.2 |
| Pre-bet and post-mortem audit | One schema, six flags, 2,583 sealed rows, four registered tests | 8, 9 |

---

## 11. Multiple-testing ledger

`CLA-957_scripts/multiple_testing_ledger.jsonl`:

| Family | Looks | Largest \|z\| | What it is | Promoted |
|---|---|---|---|---|
| F1 ladder arms and ask by width × band | 95 | 3.03 | The ask losing to the mid; best ladder cell −2.44 | No |
| F2 mid and ask by class × band | 36 | 3.54 | The ask over-claiming; best mid cell −2.07 (NHL spread NO) | No |
| F3 arms by class × width | 60 | 3.03 | The ask losing; best ladder cell −2.76 on 125 legs | No |
| F4 walk-forward blends | 12 | 2.13 | S957-1 | No (shadow) |
| F5 devig arms | 12 | 3.79 | Ask, proportional and power losing to the mid | No |
| F6 ladder-disagreement gate | 18 | 2.21 | Signs flip by month | No |
| F7 top band and class by month | 14 | 2.25 | November only | No (watch) |
| F8 side and walk-forward shifts | 6 | 1.49 | All worse than the mid | No |
| F9 tracker ladder arms | 75 | 5.73 | A ladder arm failing on YES floors. Best ladder cells: −3.2 and −3.1 on 98 and 37 wide NCAAB spread legs (9 and 3 dates), where the sister arm on the same legs is worse; best tight cell −2.17 | No |
| **Total** | **328** | Holm 5% bar ≈ 3.8 | Every cell above the bar is an arm being **rejected**. The largest cells in favour of any arm are the two small NCAAB cells in F9 (3.2, 3.1) and, on core Kalshi classes, 2.8 | **0** |

---

## 12. Red team (Maya) and limitations

1. **The period quotes are hourly-candle closes 2 hours or more before the start**, not order-book reads at placement. Widths nearer the start are probably tighter, and a candle close can be a few minutes stale against its neighbours.
2. **One sport carries the ladder test.** NHL period ladders are too short to fit, and NFL, NCAAF and MLB have no graded Kalshi ladder history on disk. For those three, item 5 still rests on book-line models scored against outcomes, plus CLA-955's quote-only NFL ladder snapshot, not on a graded Kalshi price.
3. **Rungs are nested.** One period score settles up to 19 legs. Date clustering (48 dates) covers it, but the independent sample is nearer 343 games × 6 periods than 13,000 legs.
4. **S957-1 is weak evidence.** t 2.1, the best of 12 blend looks, 80% of wide legs from November, the gate version flips sign in December, the tracker's wide NCAAB cells point the other way, and three forward slates supplied 9 wide legs. It is logged because the weight estimate is stable (at or above 1.0 in every fold), not because it is established.
5. **The probit line is a modelling choice.** On props the straight and square-root versions err in opposite directions, which is the main reason to reject ladder re-pricing there. A logit link was not tried.
6. **Tracker ladders have no centre** (the logger keeps model ≥ 0.70 only), so every prop fit is an extrapolation across the missing middle.
7. **No `*PROT` quote history is graded on disk.** Protected floors are scored only through the standard twin.
8. **All-hit cells have degenerate standard errors** (43 of 43 total NO-over at 96c+; 16 of 16 at 11c+). They are reported as counts and left out of the ledger.
9. **November and December differ.** Class gaps of about 2 SE in November are within 1 SE in December. Pooled figures average two regimes; the December figures are the better guide to current books.
10. **Product class, not sport, is the unit.** NHL period legs run −1.8 pp against the mid while NHL tracker points NO legs run positive (CLA-939). Nothing here should be read as an NBA or NHL offset.
11. **The Python port is unexecuted.** Its logic mirrors the jq; Python's `NormalDist.inv_cdf` replaces the Acklam approximation, a difference below 10⁻⁶.
12. **No Dabble data and no fills were scored.** Execution beyond the spread (RFQ haircut, same-game stacking) was covered on unseen December 27–30 fills by CLA-941, CLA-943, CLA-944 and CLA-950 this morning and is not repeated.
13. **A reporting slip was caught in-run.** My first class table labelled every row "ALL" because of jq operator precedence; the rows were re-read in group order and cross-checked against the pooled totals (README, traps).

---

## 13. Files

- Report: `research/claude_architect/reports/cla-957_walk_forward_validation_b_pricing_devigging_execution.md`
- `research/claude_architect/reports/CLA-957_scripts/`:
  - `README.md`: definitions, scoring functions, golden values, traps
  - `s1_ladder_fit.jq`: stage 1 program
  - `lf957.jsonl`: 49,635 period legs with ladder arms
  - `lk957.jsonl`: 9,326 tracker ladder legs with ladder arms
  - `shadow_fwd_dec27_29.jsonl`: 2,583 sealed forward rows
  - `multiple_testing_ledger.jsonl`: 328 looks, 0 promoted
  - `cla957_ladder_price_shadow.py`: shadow layer, unexecuted
  - `envcheck.py`: import check the runner refused to run

No production code was edited, no database was opened, nothing was committed or pushed, and no order or RFQ was created.
