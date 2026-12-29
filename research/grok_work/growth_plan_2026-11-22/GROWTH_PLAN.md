# $12.73 → $1M: staged bankroll-growth plan (written Sun Nov 22 2026, ~11:30 PM PT)

Paper only. No orders, deposits or withdrawals. Databases were opened read-only (`snapshots.db` with `mode=ro`), and nothing outside this folder was written except one line in `research/codex_buckwild_2026-11-17/NEXT_FOCUS.md`.
Code and raw outputs are in this folder:
- `measure_edges.py`, `measure_depth.py`, `measure_haircut.py` → `edges_measured.json`, `depth_measured.json`, `haircut_measured.json`
- `sim_growth.py` → `sim_results.json` and `sim_results.md` (116 configs × 100,000 paths)
- `sim_gated_variants.py` → `gated_variants.md` (24 configs × 100,000 paths)
- `capacity.py` → `capacity.json`
- `combo_breakeven.py` → `combo_breakeven.json`

## 0. Bottom line (honest)
1. **$1M is not reachable on current evidence.** Across 140 sim configs (14M paths in all), every strategy, sizing rule and edge assumption gave **0 paths that reached $1M** by Feb 2029. The same holds for **$100k**. Even the best case for $10k is about 2%, and that takes reckless full Kelly with no allowance for edge uncertainty.
2. **The binding constraints, in order:**
   - (a) We have no proven edge yet.
   - (b) We have too few independent bets per week. NFL-only means about 32 bets a week for about 22 weeks a year.
   - (c) Order-book depth. Median top-of-book NO depth on NFL 15–60c prop rungs is **$232**, and NBA/NHL are 10–20× thinner.
   - Kelly fraction matters much less, and at $12 the minimum order size dominates everything.
3. **What we do have:** one positive lead. NFL prop NO at 15–60c (the "overs are overpriced" lead) shows hit − cost = **+2.87 pp** (game-clustered SE 2.04, 90% LCB +0.26 pp), n=3,701, 39 games. It is retro-only and post-hoc. The Nov 13+ holdout is weaker: +1.85 pp, 90% LCB −1.16.
4. **What loses:**
   - Deep-NO 90–98c legs: NFL −0.72 pp/leg. NBA and NHL are −3 to −4 pp.
   - Every deep-NO combo tier is −EV at our measured leg edge.
   - Long tickets are badly hurt by the **measured RFQ fill haircut**. Fills come in at about 98% of posted at 4x, about 77% at 10x, about 50% at 50x and about 43% at 90x (27 real fills).
   - The current mix of 3 × ~4x plus 3 × ~500x tickets per slate takes the bankroll to about **$4 within two weeks** in the median sim path, under every edge assumption.
5. **Recommended:** stop longshot combos. Run a cheap real-fill probe on the one positive lead, which is 1-contract NO singles. Unlock sizing only on forward evidence. Spend research time on the things that raise the ceiling: more independent +EV bets per week, maker execution, and depth. Section 5 has the 2-week plan.

## 1. Starting point (from files, not memory)
- **Balance:** <redacted> (live at ~8:53 PM PT Nov 22, from the parent brief).
- **Nov 22 tickets** (`data/real_bets/kalshi_nov22_T*_receipt_2026-11-22.json`): 6 tickets staked $8.78 in total. T2 paid $6.23 and T3 paid $6.49; T1 and T4–T6 lost. Net +$3.94.
- **Fill quality on Nov 22:**
  - T2 and T3 were 22-leg, ~4.2x, cross-game tickets and filled at 98–99% of posted.
  - T4–T6 were 68–76 legs. They were posted at 2,097–5,441x and filled at only 519–668x, which is 12–26% of posted.
- **Legacy ledger** `data/iteration/real_kalshi.json` (Oct 21 – Nov 3, plus 6 Nov 21 entries still marked pending):
  - 50 settled tickets, $137.99 staked, $35.16 returned (one 3.6x win and one scalar). That is a **−74.5% ROI**.
  - **Ledger gap:** Nov 4 – Nov 22 settlements are not in that file. Receipts exist in `data/real_bets/`, but outcomes are not recorded there.
- **Leg-level real record:** Nov 21 real legs went 78/96, with ROI at ask + fee of −4.9% (`research/grok_work/2026-11-22_coach.md`).

## 2. Measured inputs (all from our data; recomputed in this folder)
| Input | Value | Source |
|---|---|---|
| NFL deep-NO 0.90–0.98, per leg | hit − cost −0.72 pp (n=1,922; 90% LCB −1.78); hit/ask r=0.9966, SE ≈0.0088 | NO_COMBO_SCALEUP.md (my re-run on a broader filter: −0.45 pp, n=2,543) |
| NBA / NHL deep-NO | −3.81 / −3.12 pp per leg (n=5,481 / 4,446) | edges_measured.json |
| **NFL prop NO 0.15–0.60** | **+2.87 pp** (SE 2.04, 90% LCB +0.26), ROI at ask+fee **+7.1%**, n=3,701, 39 games | edges_measured.json |
| ...receptions / rec yds | +3.16 / +3.00 pp (90% LCB +0.13 / +0.16) | same |
| ...discovery (<Nov 13) / holdout (≥Nov 13) | +4.51 (LCB −0.39) / **+1.85 (LCB −1.16)** | same |
| ...per Sunday slate ROI | Nov 1 +8.5%, Nov 15 +6.0%, Nov 22 +0.9% (Nov 8 missing) | same |
| Mirror: NFL prop YES 0.40–0.85 (taker over) | −6.94 pp, ROI −11.1% | same |
| NBA / NHL NO 0.15–0.60 | −4.33 / −4.66 pp | same (**the lead does not transfer**) |
| Within-game correlation of band rungs | design effect 6.3 → ρ≈0.056 → game shock SD τ≈11.7 pp on hit prob | derived from clustered vs iid SE |
| Top-of-book NO depth (= yes_bid_size × no_ask), last pregame quote ≤6h | NFL NO15–60: p25 $59 / **median $232** / p75 $783. NFL NO90–98: median $229. NBA NO15–60 median **$13**; NHL **$24** | depth_measured.json (no_ask_size is never recorded; the yes_bid side is used) |
| RFQ combo fill / posted (fee-inclusive) | log ratio = 0.360 − 0.271·log(posted). Implied: 4x 0.98, 10x 0.77, 25x 0.60, 100x 0.41, 1000x 0.22 (n=27 real fills, resid SD 0.65) | haircut_measured.json |
| Fees | taker 0.07·P·(1−P). Maker 0.0175·P·(1−P) only on listed series. The NFL/NBA/NHL **prop** series were not on the maker-fee lists (Kalshi schedule 7/7/26; Pondletter 8/18/26 sweep; Totalis 11/11/26), so maker = $0 on props. **Verify before relying on it.** | web |
| Maker vs taker | Kalshi overall: makers −9.6% vs takers −31.5% (Bürgi/Deng/Whelan). Sports: about 2 pts maker edge (Chowdhury 2026) | LIT_REVIEW F7/F8 |

## 3. Simulation design (`sim_growth.py`)
- **Paths and start:** 100,000 per config, seeded. Starting bankroll <redacted>.
- **Calendar (ASSUMPTION, approximate):** NFL weeks only.
  - Nov 26 2026 – Jan 2027: 6 regular weeks at ~15–16 games, then playoff weeks with 6/4/2/1 games.
  - Full 2027–28 and 2028–29 seasons: 18 weeks × 15 games, plus playoffs.
  - That gives **54 betting weeks to Feb 10 2029**. Nothing is bet in the offseason.
- **Truth scenarios.** The bettor always sizes on the retro estimate; the truth varies:
  - **E0:** market is fair at the ask, so we lose only the fee (NO15–60 → −1.66 pp; deep-NO r=1).
  - **MEAS:** each path draws its true edge from N(+2.87, 2.04) pp, and r from N(0.9966, 0.0088). This is "our measured edge with its uncertainty", so some paths have a negative true edge.
  - **HOLD:** N(+1.85, 2.35), the holdout-only estimate.
  - **OPT:** +4.91 pp fixed (point + 1 SE); deep-NO r=1.0117 (the receptions subgroup).
- **Singles (NO 15–60c, avg ask 0.388, cost 0.405 with fee):**
  - 2 legs per game on distinct players. Game-level shock τ=11.7 pp.
  - **Liquidity:** fills at the ask up to the median top-of-book depth ($232 per rung). Sensitivity ×5 (walking the book / refills, ASSUMPTION).
  - **Minimum order:** 1 whole contract, placed only if it is ≤5% of bankroll (ASSUMPTION).
  - **Exposure cap:** 60% of bankroll per week, or 30–50% for gated configs.
  - **Kelly sizing:** f = fraction × e/(1−c). The edge e is shrunk by e²/(e²+SE²) = 0.66 (Baker–McHale-style edge-uncertainty shrink) unless a config says "no-unc-adj".
- **Maker variant:** 50% of orders fill (ASSUMPTION). Filled contracts earn +2 pp (lit, ASSUMPTION that it transfers). No maker fee on props.
- **Combos:**
  - Deep-NO legs at avg ask 0.938. Win prob = (0.938·r)^k × corr_lift, with corr_lift = 1 (ASSUMPTION: no correlation benefit is measured yet).
  - Payout = posted × fitted fill ratio.
  - Ticket counts: 10-leg (2 tickets per week, ~1.9x), 22-leg (1 per week, ~4x), 36-leg (1 per week, ~10x, needs 3 legs per game).
  - **Minimum ticket:** $1 if it is ≤20% of bankroll (ASSUMPTION; our smallest real ticket was ~$0.90). **Maximum:** $250 per ticket (ASSUMPTION; it never binds).
- **Barbell:** a base strategy plus 1% of bankroll per week on a 61-leg (~50x posted, ~25x after haircut) ticket.
- **Current practice:** each NFL week, 3 × 22-leg tickets plus 3 × 70-leg tickets at $1.45 each, while the bankroll can fund them. This understates what happened in reality, which also included daily NBA/NHL tickets that are more negative.
- **GATED plan:**
  - The forward test watches every band rung each week, with game-clustered noise SD 12.7 pp/√games.
  - **Stage 0:** 1-contract probes on 0, 4 or 8 legs per week.
  - **Unlock:** at least 40 forward games AND forward 90% LCB > 0. After that, Kelly 0.25 or 0.5 on the shrunk forward estimate. At $1k with ≥100 forward games, add maker orders and go to 4 legs per game.
- **Ruin and stalling:** ruin means a bankroll below $1. In practice, paths **stall** before ruin. Below about $8.10, one contract is more than 5% of bankroll, so singles stop. Below about $5–10, combos stop for the same reason. So "ruin" in the tables is close to 0, but p10 bankrolls of $4–7 mean half or more of the seed is gone.
- **Not modelled:** edge decay as others find it, price impact beyond the top of book, taxes, the correlation between our bets and the forward evidence, platform risk (for example the Rule 5.11 combo cancellations), and daily NBA/NHL play.

## 4. Results (100k paths each; full tables in `sim_results.md` and `gated_variants.md`)
Bankroll is shown as p10 / median / p90 at Feb 10 2029. P(reach) means the bankroll touched that level at any point before Feb 10 2029.

| Strategy | Truth | Median after 2 wks | Feb 2027 median | Feb 2029 p10 / med / p90 | P $100 | P $1k | P $10k | P $1M |
|---|---|---|---|---|---|---|---|---|
| **Current practice** (3×4x + 3×~550x per wk @$1.45) | E0 | $4.03 | $4.03 | 1.13 / 4.03 / 4.04 | 1.4% | 0 | 0 | 0 |
| | MEAS | $4.03 | $4.03 | 1.13 / 4.03 / 4.04 | 2.6% | 0.002% | 0 | 0 |
| | OPT | $6.93 | $4.03 | 1.13 / 4.03 / 79.9 | 12.8% | 0 | 0 | 0 |
| 4x deep-NO combo, 5%/wk | MEAS | 10.73 | 10.73 | 4.73 / 4.74 / 25.8 | 0.15% | 0 | 0 | 0 |
| | OPT | 14.73 | 14.73 | 4.73 / 21.9 / 44.9 | 0.7% | 0 | 0 | 0 |
| 10x deep-NO combo, 10%/wk | MEAS | 10.31 | 6.28 | 4.15 / 4.28 / 5.97 | 1.8% | 0.07% | 0.001% | 0 |
| 1.9x deep-NO combos ×2, 5%/wk | MEAS | 12.45 | 11.88 | 3.50 / 6.79 / 22.7 | 0 | 0 | 0 | 0 |
| Barbell: NO15–60 singles K0.25 + 1%/wk ~50x | MEAS | 13.75 | 16.44 | 6.85 / 41.0 / 81.1 | 4.4% | 0 | 0 | 0 |
| NO15–60 singles, taker, Kelly 0.25 (unc-adj) | E0 | 11.97 | 8.96 | 5.87 / 7.36 / 8.04 | 0 | 0 | 0 | 0 |
| | MEAS | 13.75 | 16.41 | 6.85 / 41.5 / 89.9 | 6.1% | 0 | 0 | 0 |
| | HOLD | 13.16 | 14.75 | 6.57 / 20.0 / 80.3 | 3.9% | 0 | 0 | 0 |
| | OPT | 14.54 | 19.93 | 7.94 / 73.6 / 98.7 | 10.3% | 0 | 0 | 0 |
| ...Kelly 0.1 | MEAS | same result as K0.25 at this bankroll, because the 1-contract minimum dominates | | | | | | |
| ...fixed 1% per bet | MEAS | 13.75 | 16.41 | 6.85 / 41.5 / 95.3 | 9.5% | 0 | 0 | 0 |
| ...Kelly 0.5, no unc-adj | MEAS | 13.75 | 16.41 | 6.84 / 38.6 / 335 | 32% | 2.7% | 0.03% | 0 |
| ...**FULL Kelly, no unc-adj (reckless)** | E0 | 11.46 | 7.82 | 5.14 / 7.08 / 7.99 | 0.4% | 0.001% | 0 | 0 |
| | MEAS | 14.25 | 15.96 | 6.20 / 29.0 / 1,278 | 43% | 13.9% | **2.0%** | 0 |
| | OPT | 15.25 | 22.38 | 7.44 / 332 / 2,811 | 79% | 31% | 2.1% | 0 |
| ...fixed 2% per bet | MEAS | 13.75 | 16.41 | 6.85 / 38.2 / 259 | 28% | 1.6% | 0.01% | 0 |
| ...6 legs/game, depth ×5, K0.25 | MEAS | 14.04 | 18.38 | 6.32 / 71.1 / 580 | 43% | 5.5% | 0.10% | 0 |
| ...MAKER (50% fill, +2 pp), K0.25 | MEAS | 13.63 | 16.01 | 7.75 / 41.1 / 66.9 | 0.2% | 0 | 0 | 0 |
| **GATED** (stage0 = 4 probes, K0.25, cap 30%) | E0 | 12.49 | 12.35 | 7.06 / 7.91 / 18.7 | 0 | 0 | 0 | 0 |
| | MEAS | 12.49 | 14.35 | 7.44 / 25.3 / 80.1 | 7.5% | 0.01% | 0 | 0 |
| **GATED, recommended** (stage0 = 8 probes, then K0.5 of shrunk forward edge, cap 50%) | E0 | 12.25 | 11.39 | 6.54 / 7.77 / 17.9 | 0 | 0 | 0 | 0 |
| | MEAS | 13.25 | 15.25 | 7.06 / 31.4 / 202 | 24% | 1.65% | 0.01% | 0 |
| | HOLD | 13.25 | 14.39 | 6.92 / 18.3 / 133 | 16% | 1.1% | 0 | 0 |
| | OPT | 13.25 | 17.51 | 7.77 / 91.5 / 401 | 56% | 2.3% | 0 | 0 |
| GATED with stage0 = 0 (paper only until the gate) | E0 | 12.73 | 12.73 | 12.73 / 12.73 / 12.73 | 0 | 0 | 0 | 0 |
| | MEAS | 12.73 | 13.20 | 7.24 / 28.8 / 190 | 23% | 1.5% | 0 | 0 |
| HYPOTHETICAL: same edge found **year-round across sports**, 50 games/wk, depth ×5, gated K0.25 | MEAS | 13.04 | 15.79 | 7.30 / 68.7 / 837 | 45% | 9.0% | 0.09% | 0 |
| | OPT | 13.44 | 19.63 | 7.89 / 383 / 1,367 | 84% | 21% | 0.007% | 0 |

Median dates of reaching a level, among the paths that reach it: recommended GATED/MEAS reaches $100 around Nov 2028. Full-Kelly/MEAS reaches $100 around Dec 2027, $1k around Nov 2028 and $10k around Dec 2028.

**Reading the table:**
- **Combos and longshots never help.** Deep-NO legs are −EV or roughly fair, and the fill haircut is measured. Under that, every combo tier loses most of the bankroll in the median path. The barbell's longshot sleeve lowers P($100) relative to plain singles (4.4% vs 6.1%).
- **Current practice is the worst option.** It spends about 70% of the bankroll per NFL Sunday on tickets with EV of about −9% (4x) and about −60% (~500x).
- **Gating costs almost nothing when we are wrong.** Under E0 with paper-only stage 0, the gate never unlocks and the $12.73 is kept intact. When the edge is real, gating keeps most of the upside: MEAS median $29–31 vs $38–41 ungated.
- **Kelly choice is irrelevant below about $100.** The 1-contract minimum sets the bet size. Above that, more aggressive sizing raises P($1k) but not the median, because uncertainty about the edge hurts the median.

### 4a. Capacity: why $1M is out of reach even with a real edge (`capacity.json`)
These are analytic figures for the NO15–60 edge. Bets are treated as independent, which is optimistic.

| Edge | Full-Kelly growth/wk, 32 bets (NFL wks to $1M, uncapped) | 96 bets/wk | Profit ceiling at depth: 32 bets × $232 | 96 bets × 5× depth | 96 bets × 20× depth |
|---|---|---|---|---|---|
| HOLD +1.85 pp (ROI 4.6%) | 2.2% (503 wks) | 6.7% (168) | $7.5k/season → 134 seasons | $112k/season → 8.9 seasons | $448k → 2.2 seasons |
| MEAS +2.87 pp (ROI 7.1%) | 5.4% (210 wks ≈ 9.5 seasons) | 16% (70) | $11.6k/season → 86 seasons | $174k → **5.8 seasons** | $694k → 1.4 seasons |
| OPT +4.91 pp (ROI 12.1%) | 15.6% (72) | 47% (24) | $19.8k → 51 seasons | $297k → 3.4 seasons | $1.19M → 0.8 seasons |

A season here is about 22 NFL weeks. **So $1M needs three things together:** an edge of about 3–5 pp that survives forward testing, about 100 or more independent +EV bets every week, and about $100k–$450k of fillable depth per week without moving prices. NFL props alone provide about $7k of top-of-book depth per week at 2 legs per game.

### 4b. Combo break-even (`combo_breakeven.json`)
EV per $1 = r^k × fill ratio × correlation lift.

| Legs (posted) | Fill ratio | EV at fair legs | EV at measured r | Correlation lift needed to break even (measured r) |
|---|---|---|---|---|
| 10 (1.9x) | 0.98 | −2% | −5% | 1.06 |
| 22 (4.1x) | 0.98 | −2% | −9% | **1.10** |
| 36 (10x) | 0.77 | −23% | −32% | 1.47 |
| 61 (50x) | 0.50 | −50% | −60% | 2.47 |
| 70 (88x) | 0.43 | −57% | −67% | 2.98 |

Combos only become +EV in two cases:
- The legs carry real edge (r>1), in which case parlaying multiplies it.
- Makers under-price the positive correlation between NO legs (H-LIT-25), by at least about 10% on a 22-leg ticket.

Neither is shown yet. Caveat: part of the haircut on heavy same-game stacks may be makers pricing real correlation correctly, so the true joint probability could exceed the product. H-LIT-25 is the test for that.

## 5. Staged plan
Stage gates require **both** a bankroll level **and** forward out-of-sample evidence. Bankroll alone never unlocks a stage.

| Stage | Bankroll | Unlock evidence (forward only, game-clustered, at real fills) | What we bet | Sizing | Kill / step-down |
|---|---|---|---|---|---|
| **0: Prove** | $12.73 now | none | Paper: P4 (deep-NO), **new P5 (NFL prop NO 15–60c)**, maker paper-fills, combo pair lift. Real: **1-contract NO singles, 15–60c, NFL props, model-selected, ≤2 per game, distinct players, ≤8 per week** (≈$3.20/week; prefer receptions / rec yds; skip pass yds). **No longshot combos.** Optional "fun" ticket ≤$1/week (4x, cross-game, NO 0.90–0.95, no YES legs), labelled entertainment. | 1 contract; weekly exposure ≤25% of bankroll | If the bankroll falls below $8.10, go paper-only |
| **1: Small real** | $8–$100 | P5: ≥40 forward games (≈3 Sundays + primetime), ≥200 legs, ROI at ask+fee > 0, 90% LCB of (hit − cost) > 0; real fills within 1c of snapshot ask | Same singles, up to 2 per game | Half Kelly on the **shrunk forward** edge, e_hat × e²/(e²+SE²); weekly exposure ≤50% | Forward mean < 0 after ≥80 games, or a 50% drawdown from peak → back to Stage 0 |
| **2: Scale bets per week** | $100–$1k | ≥100 forward games with LCB > 0; the edge holds for the 3rd and 4th pick per game (rank-ordered test); maker paper/real test shows filled-maker hit − cost ≥ taker on ≥100 fills | Up to 4 legs per game; maker limit orders first (1–2c inside), taker remainder. Combos only if H-LIT-25 forward lift ≥ break-even (1.10 at 22 legs) on ≥30 paper tickets | Kelly 0.35–0.5 shrunk; per-order ≤50% of displayed depth | Same kill rule; any 4-week rolling ROI < −10% → halve stakes |
| **3: Second edge** | $1k–$10k | A **second, independent** edge passes the same forward gate (another sport, game lines or market family). NFL-only cannot get much past ~$10k a season, per 4a. | NFL singles + the second edge; portfolio Kelly over correlated bets | Simultaneous-Kelly with game/slate correlation; cap 50% | Edge-decay monitor: 8-week rolling CLV and hit − cost |
| **4: Liquidity-bound** | $10k–$100k | Measured slippage ≤ modelled when walking the book; depth beyond top of book recorded | Resting maker ladders; multiple sports, game lines (deeper); RFQ only where measured lift > haircut | Per-rung cap = min(Kelly, 50% of depth, impact budget) | If realized slippage > 1c per contract → shrink size |
| **5: $1M** | $100k+ | Proven edges with a combined capacity of ≥$100k fillable per week | Market-making style | Fractional Kelly ≤0.5 | Not planned in detail: no current evidence that this capacity exists |

### Next 2 weeks (Mon Nov 23 – Sun Dec 6 2026, PT)
1. **Stop** the ~500x tickets and stacked 4x tickets as a growth strategy. In the sims, current practice falls to about $4 within the first NFL week in the median path.
2. **Preregister P5 before the Thanksgiving games (Thu Nov 26):**
   - Cohort: NFL prop ladder NO, last pregame ask in [0.15, 0.60], quote ≤6h before kickoff, kickoff ≥ Nov 26.
   - Primary metric: hit − (ask + fee), game-clustered. Secondary: receptions / rec yds.
   - Go rule: same as P4 (n ≥ 200, ≥3 Sunday slates, ROI > 0, 90% LCB > 0).
   - Grade it alongside P4 using `grade_forward.py`-style public settlement pulls.
3. **Real probe, if Blaine wants real action** (Thanksgiving, Sun Nov 29 + MNF, TNF Dec 3, Sun Dec 6):
   - 1 contract on ≤8 model-selected NO legs per week in the band, about $3.20 per week at risk.
   - Log each probe's real fill price vs the snapshot ask.
   - Expected cost if there is no edge: about −$0.13 per week (fee). The 2-week median bankroll is about $12.25–13.25 across E0 and MEAS.
4. **Maker test on paper:** for the same cohort, record a hypothetical resting NO bid 1c inside the ask. Mark it filled if a later snapshot shows no_ask ≤ our price before kickoff. Compare filled-order hit − cost with taker.
5. **Fix the ledger:** add settlements for Nov 4–22 to the real ledger from receipts plus public settlement, so real ROI can be tracked in one place.
6. **Expected state on Dec 6:** about 25–30 forward games (2 Sundays + TNF/MNF + Thanksgiving). That is short of the 40-game gate, so **no sizing change before about Dec 13–14**, and only then if the LCB is above 0.

## 6. Research priorities, ranked by effect on P($1M)
1. **More independent +EV bets per week.** This is the biggest lever: 32 → 96 bets triples the growth rate (4a). It needs:
   - (a) A test of whether the NO15–60 edge holds beyond the top 2 picks per game.
   - (b) Model work so NBA and NHL props beat the market. Today they are −3 to −5 pp in both bands, so the model has to select, not the band.
   - (c) Game-line models (H-LIT priority #2 in NEXT_FOCUS), which have deeper books.
2. **P5 forward validation of the over-premium.** This is our only positive lead, and the holdout is weak, so everything else depends on it.
3. **Maker execution (H-LIT-19 / 23).** Literature suggests about +2 pp per filled contract, and props appear to carry no maker fee. That could turn a marginal edge into a real one. Fill rate and adverse selection must be measured.
4. **Depth and impact.** The recorder stores only top-of-book, and NO-side ask size is always null. We need the depth curve and refill rate to know the real capacity. Fixing this needs a recorder change, which is out of scope here and should be flagged to Blaine. Until then, use `yes_bid_size`.
5. **Model-vs-market disagreement calibration.** Selecting within the band could lift the edge from about 2.9 pp toward 5 pp, which is the OPT row. That roughly doubles growth rate and capacity.
6. **Combo correlation lift (H-LIT-25 / 13 / 14).** This is the only route by which combos become +EV. The bar is a 1.06–1.10 lift at 10–22 legs, and above 1.4 for 10x or longer.
7. **Edge-decay monitoring.** Known biases fade (lit F-series), so re-estimate rolling every week.
8. **Ledger completeness and real-fill logging.**

## 7. Assumptions (labeled; change them in `sim_growth.py`)
- **A1:** NFL calendar and games per week are approximate. No offseason betting.
- **A2:** 2 legs per game on distinct players. Game-level shock τ≈11.7 pp is derived from all band rungs, so it is conservative for distinct players.
- **A3:** Taker fills at the last pregame ask up to the median top-of-book depth ($232). There is no impact cost; ×5 and ×20 are sensitivities, not measurements.
- **A4:** Minimum orders: 1 contract (singles) if ≤5% of bankroll; $1 combo if ≤20%.
- **A5:** The combo stake cap of $250 is unmeasured.
- **A6:** Maker: 50% fill and +2 pp are literature-based, not measured on our data. Prop maker fee $0 (verify).
- **A7:** The combo fill haircut is fitted on 27 fills; correlation lift = 1.
- **A8:** Ruin is a bankroll under $1. Stalling is described in the text.
- **A9:** Edges are stationary (no decay). No deposits or withdrawals. No taxes.
- **A10:** E0 means fair at the ask.
- **A11:** Sizing uses the retro estimate shrunk ×0.66. The gated plan sizes on the forward estimate only.
- **A12:** Forward evidence noise SD is 12.7 pp/√games (cluster-derived) and is treated as independent of our bet outcomes.
- **A13:** Exposure caps: 60% (ungated) and 30–50% (gated).
