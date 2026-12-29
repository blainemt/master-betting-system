# CLA-379 — Leg-Selection Rules: B. Pricing, Devigging & Execution

Brief: turn gap-audit section B (`research/discovery/external_models_gap_audit_2026-12-23.md:29-33`, items 5–8) into explicit leg-selection rules for Kalshi Protected combos (100x/250x/500x/1000x) and Dabble 16-leg slips. Research/spec/prototype only. Written Dec 27, 2026, 20:44–21:40 PT.

## Executive summary

1. **The leg probability is the tight Kalshi mid.** Two-sided additive devig equals Shin equals the mid on a Kalshi quote. In the Dec 17–25 test window the mid is calibrated in every band (−0.2 / +0.0 / +0.5 / −0.3 pp at 85–90 / 90–95 / 95–98 / 98c+, n 4,043). The ask runs 0.3 to 2.2 pp high, power devig 0.2 to 1.2 pp high, and proportional devig 0.4 to 1.3 pp low. No devig arm and no fitted bid-weight beats the mid. Production `cal_p` loses to the mid by 23×10⁻⁴ Brier (z −2.8).
2. **Most of the leg's cost is the price paid, not the hit rate.** The new rule P6 keeps fillers only when κ = ln(ask)/ln(p_leg) ≥ 0.90. That works as a combined width and price-level screen. Legs that pass hit −0.1 pp against their ask (test, n 2,299). The 4,214 legs it rejects hit −2.3 pp against their ask. Asks of 98c+ (−2.5 pp) and widths over 5c (−5.5 pp) are vetoed outright.
3. **`*PROT` YES under 96c is still the worst leg class.** Placed legs at 90–95c hit 85.2% against a 92.3c ask (Dec 22–26, n 182). That is hit ≈ ask², so the leg costs twice its price. At 96c+ they went 85/85. Rule P3 admits `*PROT` YES only at 96c+ with width ≤3c, and these legs serve as capped anchors.
4. **Execution sets the ceiling on every rung.** RFQ posted multiples run 0.78×, 0.63×, 0.46× and 0.18× of the fair multiple at the ask for fair sizes 100–400x, 400–1,000x, 1,000–2,000x and 2,000x+ (test window). So posted 100x / 250x / 500x / 1000x need about 128x / 321x / 800x / 5,600x fair. With calibrated 87c legs, the expected return per $1 staked is about $0.64 / $0.61 / $0.47 / $0.13. Rule E1 has the builder refuse a ticket that cannot reach its rung. E2 rejects an RFQ quote below 85% of the bucket median.
5. **Tail-total boosters:**
   - MLB NO-over ceilings: the fixed-SD normal in `prewarm_pool.py:893` overstates them by 2.6–2.7 pp (n ≈ 8,700 per half). The line-relative table is calibrated (+0.2/+0.3).
   - NBA alt spreads: the normal overstates them by 1.4–4.4 pp.
   - NHL NO-over ceilings: overstated by both arms. Over 9.5 hit 87.2% on 94 games against 92.8% normal and 89.5% table.
   - Rule P5 sets booster p = min(mid, table, normal) and applies the κ screen. Most NHL NO Over 9.5 boosters fail it unless the ask is ≤ 88c.
6. **Dabble:** rank by tight mid, or else by power-devigged book price. Use exactly 16 legs, one per player, at most 2 per game. Report P(16/16) = Πp. The top 16 by no-vig hit 216 against 211.3 expected on 19 slates, and 0 of 19 slips went 16/16 against 0.45 expected.
7. **No rule here is promoted.** Every threshold comes with a sealed forward test (section 9). Each test needs forward t ≥ 3.0 and Blaine's approval before it touches a live ticket.

---

## 1. Scope, data and method

**Standing rules applied throughout:**
- Core 6 sports only.
- No NCAAB on live tickets. NCAAB is scored for research only.
- Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
- Dabble is always exactly 16 legs.
- A capped safer rung means switch player, never move to a tighter rung.
- Dollars, not units.
- Nothing after Dec 26 was opened. The Dec 27+ results stay sealed for the forward tests.

**Inputs.** All are JSONL extracts written by earlier briefs. No database, `-wal` or `-shm` file was opened, and no recursive scan of `data/` was run.

| File | Rows | Used for |
|---|---|---|
| `reports/CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked Kalshi legs, Dec 3–26 (NBA, NHL props; NCAAB lines), last pre-game bid/ask/mid, `cal_p` | anchor arms, width, κ |
| `reports/CLA-281_scripts/out/stage_a_panel.jsonl` | 32,368 graded tracked legs with ticker, series, side, kind | combined admission replay, Dec 26 shadow |
| `reports/CLA-281_scripts/out/tail_{sport}.jsonl` | 195,714 walk-forward tail-total / alt-spread legs (`pn` line-centred normal, `pt` earlier-games line-relative table) | boosters |
| `reports/CLA-191_scripts/mlb_nb_wf3.jsonl` | 77,976 MLB rung legs 2022–2025, four NB arms fit on earlier seasons | median-to-mean (item 5) |
| `reports/CLA-359_scripts/placed_legs_d26.jsonl` | 10,217 unique placed legs | leg classes, `*PROT` YES |
| `reports/CLA-361_scripts/tickets.jsonl` | 162 graded placed tickets (5,784 ticket-legs) | lint replay, misses by rung |
| `reports/CLA-181_scripts/fills_sp.jsonl` | 227 combo fills: fill price `P`, product of asks `A`, `F` = 1/A | RFQ execution map |
| `reports/CLA-274_scripts/dabble_gap_legs_graded.jsonl` | 962 graded Dabble slip legs, 39 slates | Dabble |

**Splits.**
- Kalshi tracker legs are chronological: TRAIN Dec 3–16 (thresholds fitted or chosen here), TEST Dec 17–25 (scored once), HOLD Dec 26 (one date, descriptive only, no SE).
- Tail panels are walk-forward by construction: tables use strictly earlier games. They are split into early and late halves by date.
- MLB uses season-ahead folds (2022–2025).
- RFQ fills split into fills up to Dec 16 and Dec 17–26.

**Statistics.**
- Hit rate, mean claimed probability, gap (hit − p, pp), date-clustered SE (binomial SE as a floor), Brier.
- Paired Brier differences with date-clustered SE, scored on a common leg set.

**Code.**
- `CLA-379_scripts/analysis.py`, `analysis2.py`, `run_shadow.py` (all executed; outputs in `results.json`, `results2.json`, `run_shadow_summary.json`, `shadow_legs_dec26.jsonl`, `shadow_tickets_dec26.json`).
- `cla379_leg_rules.py` is the rule engine, with `test_cla379_leg_rules.py` (26 tests, all pass).

**Live-code facts re-read this session (21:3x PT Dec 27):**
- `research/live_snipe/prewarm_pool.py:622-624`: `_devig_two_way` is proportional devig on decimal odds.
- `prewarm_pool.py:863-864`: fixed SDs. `TOTAL_SD` is NHL 2.2, MLB 4.3, NBA 18; `MARGIN_SD` is NCAAB 11.
- `prewarm_pool.py:893-897`: `normal_tail_under` is a line-centred normal.
- `research/live_snipe/preplacement_gate.py:107`: `OOS_MAX_SPREAD = 0.04`.
- `research/live_snipe/fast_parlay_placer.py:1063`: `--min-price` default 0.80.
- I did not read these files' git history: a `git log` run after a `cd` was refused in this session. Other agents edit these files, so re-check the line numbers before acting on them.

---

## 2. What items 5–8 mean for leg selection

| Gap-audit item | Leg-selection reading | Verdict (evidence) | Rule |
|---|---|---|---|
| 5. Median-to-mean inversion (Unabated) | Alt-rung tail probabilities depend on whether the main line is a median or a mean | **Matters only for MLB totals.** MLB final minus closing total: mean +0.42, median −0.12 (CLA-191). Line-as-mean NB overstates MLB NO-over ceilings by 2.31 pp (SE 0.34, n 9,758). The price-anchored arm is calibrated (−0.02). min(line-as-mean, price-anchored) is calibrated on both sides (ceilings −0.03, floors +0.15). Gaps elsewhere are under 0.03 SD, and the NBA outer-rung inversion loses to the rung's own mid (CLA-191). | P5 (MLB arm), P1 |
| 6. Recency-of-move book weighting | Weight moved books more when building a fair price | **Null.** Best moved-book weight 0.69 (SE 0.25); the walk-forward squared-error change nets to zero (CLA-191). Kalshi quotes unmoved for 6+ h are as calibrated as moved ones. | P4: equal-weight consensus, used only when there is no tight Kalshi quote |
| 7. Maker "optimism tax" | Takers overpay, worst in the tails | **Holds as a price-level effect on our own legs.** κ_real (log-multiplier earned per unit paid) is 0.90–0.96 at 80–94c, 0.64–0.80 at 95–97c and 0.51–0.58 at 98–99c (§4.3). Resting maker orders are out of scope: combos fill by RFQ, and research workers may not send RFQs (GB-145). | P6, P7, E2 |
| 8. Win-chance-point moves | Flag 3+ point moves, especially no-news moves | **The last mid after a move is calibrated** (CLA-191). NBA no-news falls reverted +3.95 (SE 3.70, 65 legs) and news falls continued −2.70 (SE 3.42, 162 legs), 1.3 SE apart. Kalshi lags ESPN by 10–20 minutes (CLA-114). | M1 (re-quote and news check), M2 lead stays shadow |

---

## 3. The rules (spec)

Status labels: **SPEC** means ready to implement as a shadow lint now. Turning it into a live veto still needs Blaine's yes. **STANDING** means a standing order, enforced as-is. **LEAD** means shadow-only: report it, never act on it.

### 3.1 Leg probability (pricing and devig)

**P1 Leg probability = tight Kalshi mid** (SPEC)
- Definition: `p_leg = (yes_ask + yes_bid)/2` on the leg's own side. For a NO leg: `(no_ask + no_bid)/2 = 1 − YES mid`.
- Two-sided additive devig and Shin both reduce to this. CLA-188 found a maximum difference of 1e-15 on 22,573 rows.
- Use the mid for ranking, floors and P(win). Use the ask only for cost: log-multiplier and κ.
- Never use `cal_p` or the model to raise a probability. A model may only lower it (booster `min`, §P5).
- Fail closed: no bid → `V_NO_BID`; ask < bid or a price outside (0,1) → `V_BAD_QUOTE`.
  - This closes the gap CLA-125 found. The gate's width check runs only when a bid is supplied.

**P2 Width veto and wide budget** (SPEC)
- `width_c = round(100 × (ask − bid))`.
- Over 5c: veto `V_WIDTH_GT5`.
- 4–5c: flag `WIDE_4_5C`. At most 2 such legs per ticket, and never a `*PROT` leg (`V_PROT_WIDE`).
- At ≤3c the mid is used unchanged.
- Note: the gate's own cap is 4c (`preplacement_gate.py:107`). P2 is the research spec and does not change the gate.

**P3 `*PROT` YES admission** (SPEC; strengthens STANDING)
- Every YES player prop must be a `*PROT` market (`V_STD_YES_PROP` otherwise).
- A `*PROT` YES leg is admitted only at ask ≥ 0.96 with width ≤ 3c, as role `anchor`. Below that: `V_PROT_YES_LT96`.
- Do not tighten the rung to reach 96c. Switch to a player whose `*PROT` floor already prices 96c+ (X6).

**P4 Sportsbook devig when no tight Kalshi quote exists** (SPEC)
- This applies to Dabble legs and to cross-checks.
- Use power devig on each book's two-way implied probabilities, then take an equal-weight mean across available books.
- Never proportional for favourites. CLA-188: NCAAB DraftKings favourites at 0.90+ ran proportional +2.86, additive +1.52, power +0.53, raw −0.04 (n 646).
- No recency-of-move weights (item 6 null).
- When both a tight Kalshi mid and a book price exist, the leg probability is the Kalshi mid. Flag `BOOK_DISAGREE` if they differ by more than 5 pp, with no automatic action (CLA-284: the book loses to the mid).

**P5 Tail-total / alt-spread booster probability** (SPEC)
- `p_booster = min(p_table, p_normal)`, where `p_table` comes from strictly earlier games with at least 40 in the cell, otherwise `V_TABLE_THIN`. Then `p_leg = min(kalshi_mid, p_booster)`.
- Sport overrides:
  - **MLB NO-over ceilings**: use `p_table` or price-anchored NB, never the line-centred normal.
  - **MLB YES-over floors**: use `min(line-as-mean NB, price-anchored NB)`.
  - **NHL NO-over ceilings**: apply `p_booster − 2.5 pp` and flag `NHL_CEIL_HAIRCUT` until the forward test F5 clears.
- The booster must then pass P6 like any filler. This is what removes most NHL NO Over 9.5 boosters priced at 90c+ (worked example 5.3).
- A booster must also come from a game with no YES player leg on the same ticket (X3).

### 3.2 Admission screens

**P6 Multiplier efficiency** (SPEC)
- Definition: `κ_est = ln(ask) / ln(p_leg)`, the share of the leg's paid log-multiplier that its win chance earns back.
- Fillers and boosters need `κ_est ≥ 0.90`, otherwise `V_KAPPA`.
- Because p_leg is the mid, this screen is effectively a width test that tightens as the price rises:

  | Ask | Widest quote that passes κ ≥ 0.90 |
  |---|---|
  | 0.90 | about 2c |
  | 0.95 | about 1c |
  | 0.97 | none |

- Anchors (`*PROT` YES at 96c+) are exempt. They are counted instead: at most 6 per ticket, and at most 25% of a ticket's legs (`P6_ANCHOR_SHARE`).

**P7 98c+ veto** (SPEC)
- Ask ≥ 0.98 gives `V_98C` for every role except anchors.
- Test window: such legs hit 95.97% against a 98.51c ask (n 993). Each one costs 2.5 pp of win chance for 1.5% of multiplier.

**Floor** (STANDING)
- `p_leg ≥` Blaine's requested probability floor (default 0.85). Checked on the mid, not the ask.
- The placer's `--min-price` filters on the ask only (`fast_parlay_placer.py:1063`), so the floor has to be checked separately.

### 3.3 Exposure caps and independence

| Rule | Definition | Evidence |
|---|---|---|
| X1 one leg per player per ticket | No two legs with the same player on a ticket | Same-player same-side co-miss is 2–3× and same ladder about 5× (CLA-356). Same-entity double misses 3.8× (CLA-362). |
| X2 ≤ 3 legs per game | Count every leg, boosters included | Different-player same-game co-miss is unstable: 1.21× pooled, failing by half across windows (CLA-363). The cap rests on the RFQ same-game haircut (CLA-356: 4–8%). |
| X3 booster/script independence | A NO-over total or underdog-cap spread booster may not share a game with any YES player leg on the ticket | Hypothesis with mechanism: low-scoring scripts win NO-over and lose YES floors, so the pair is negatively dependent. CLA-321 found floors are script legs. Not separately measured here. |
| X4 copy caps | Each exact leg at most once per wave (same rung, same request) and at most twice per slate | Reused legs −2.9 pp (SE 1.7, lead; CLA-361). Copy cap 1 beats 4 (CLA-269). The standing order says vary players across tickets. |
| X5 dollar exposure | Dollars staked on tickets holding one leg ≤ 20% of the slate's total dollar stake | Example: 10 tickets × $2.50 = $25 slate stake, so one leg may sit on tickets worth at most $5, which is two $2.50 tickets. |
| X6 capped rung → switch player | If any rung of a player is at an X4/X5 cap, every rung of that player is blocked on that ticket. The builder moves to a different player. | Standing order. Swap beats tighter rung by 13 pp (CLA-262). The safest rung is +14.6 pp (CLA-305). |

### 3.4 Execution

**E1 Rung map**
- RFQ posted multiple ≈ ρ(F) × F, where F = Π(1/ask). Values of ρ from the Dec 17–26 test window:

  | Fair at ask F | ρ |
  |---|---|
  | < 25x | 1.02 |
  | 25–100x | 0.84 |
  | 100–400x | 0.78 |
  | 400–1,000x | 0.625 |
  | 1,000–2,000x | 0.455 |
  | 2,000x+ | 0.18 |

- Fair needed per rung:

  | Posted rung | Fair at ask needed |
  |---|---|
  | 100x | ≈ 128x |
  | 250x | ≈ 321x |
  | 500x | ≈ 800x |
  | 1000x | ≈ 5,600x |

- The largest posted multiple seen is 1,429x (CLA-369).
- The builder flags `E1_POOL_SHORT` when the admitted pool cannot reach the needed fair multiple. A pool-short ticket is **not placed at the requested rung**: report it to Blaine instead of padding it with vetoed legs.

**E2 Worst-acceptable RFQ quote**
- Reject a quote whose posted multiple is below `0.85 × ρ(F) × F`.
- Before retrying, apply the re-quote guard (CLA-268) and check existing orders and fills (runbook).

**E3 Rung choice**
- Expected return per $1 staked is about posted × Πp_leg = ρ × Π(p_leg/ask). With calibrated legs it falls by rung: about $0.64 / $0.61 / $0.47 / $0.13 per $1 at 100x / 250x / 500x / 1000x (87c legs, §5.2).
- When Blaine leaves the rung open, default to 100x or 250x. When he asks for 1000x, place it as asked and report the expected return.

**M1 Placement-time re-quote and news check** (SPEC)
- Recompute P1–P7 on a quote no older than 2 minutes.
- A leg whose player has an ESPN status change in the previous 30 minutes gets `NEWS_PENDING`. It is held out until the Kalshi quote has moved or 20 minutes have passed, because Kalshi lags ESPN by 10–20 minutes (CLA-114).

**M2 No momentum or reversion credit** (LEAD)
- After a 3+ point move, use the last mid unchanged.
- "No-news fall reverts" and "news fall continues" stay shadow-only (z ≈ 1.3).

### 3.5 Dabble

**D1** (STANDING + SPEC)
- Exactly 16 legs. Core 6 sports only. One per player, at most 2 per game.
- Rank by p_leg: tight Kalshi mid where a matching quote exists, else the P4 power-devig book consensus.
- Output P(16/16) = Πp and expected hits. Flag `LOW_P16` when P(16/16) < 5%. Blaine still gets a 16-leg slip, with the number shown.
- A pool of fewer than 16 eligible legs gives `SHORT_POOL_DO_NOT_SUBMIT`.

**D2** (STANDING)
- On NHL slates, finalize after goalie and injury reports (about 2:30 PM PT).
- Blaine places Dabble slips himself.

**D3** (LEAD)
- min(model, no-vig) as a tie-break: 76 vs 68 hits on 6 choice slates (CLA-369). Shadow only.
- Early-slate `p_model` can look like the other side's probability (CLA-369 trap), so check the side before using it.

---

## 4. Evidence

### 4.1 Which probability anchor? (tracker legs, mid ≥ 0.85, width ≤ 5c)

Gap = hit − arm (pp). The test window is Dec 17–25 (n 4,043 legs, 7 dates).

| Arm \ band (by that arm) | 85–90 | 90–95 | 95–98 | 98+ |
|---|---|---|---|---|
| **mid** | −0.17 (SE 0.86, n 1,477) | +0.02 (0.66, 1,633) | +0.52 (0.67, 789) | −0.30 (1.10, 144) |
| ask | −0.86 | −0.31 | −2.16 | −1.14 |
| power devig | −0.52 | −0.23 | −0.60 | −1.15 |
| proportional devig | +0.97 | +0.59 | +1.26 | +0.39 |
| bid + λ·width, λ = 0.62 fit on train | −0.38 | −0.25 | +0.33 | −0.49 |

In the train window (Dec 3–16, n 9,143) the mid gaps were +0.65 / −0.28 / +0.38 / +0.51.

Paired Brier on the common set (×10⁻⁴; negative means the mid is better):

| Comparison | Train | Test |
|---|---|---|
| mid − ask | −0.74 (z −0.9) | −1.60 (z −1.9) |
| mid − power | −0.10 (−0.3) | −0.58 (−1.3) |
| mid − proportional | −1.52 (−2.7) | −0.38 (−0.7) |
| mid − bid | −2.20 (−3.0) | −0.63 (−0.9) |
| mid − λ-weighted | +0.09 (+0.5) | −0.18 (−0.9) |
| mid − production `cal_p` | −24.3 (−4.7) | −23.3 (−2.8) |

Holdout Dec 26 (one date, 581 legs, no SE): mid gaps +0.65 / +1.91 / −0.23.

**Reading.** The mid is never beaten. The fitted bid weight (0.62, near the 0.5 of the mid) does not beat it out of sample. This repeats CLA-103/188/281 on a fresh split.

### 4.2 Width (ask ≥ 0.85)

| Width | Train hit − mid / hit − ask (n) | Test hit − mid / hit − ask (n) |
|---|---|---|
| 1c | +0.27 / −0.23 (3,476) | −0.27 / −0.77 (1,760) |
| 2c | −0.60 / −1.60 (3,094) | +0.94 / −0.06 (1,676) |
| 3c | +0.40 / −1.10 (1,979) | −0.83 / −2.33 (655) |
| 4–5c | +1.53 / −0.61 (1,309) | **−3.86 / −6.02 (302, SE 1.70)** |
| > 5c (stage-A panel) | +1.64 / **−9.42** (1,045) | +1.22 / **−5.45** (1,020) |

The `panel_trk26` extract holds almost no legs over 5c. Its builder appears to have filtered them out; this is not verified. The over-5c row therefore comes from the stage-A panel, which keeps them.

**Reading.** At over 5c the mid stays calibrated, but the ask you pay is 5–9 pp above the truth, so the veto is about price, not about the probability. The 4–5c sign flips between windows, so it is budgeted (P2) rather than vetoed.

### 4.3 Multiplier efficiency by ask band (tight ≤ 5c)

κ_real = mean ln(ask) / ln(hit).

| Ask band | Train κ (n) | Test κ (n) | Legs for 100x fair | Test P(win) at 100x fair, at the realized hit |
|---|---|---|---|---|
| 80–84 | 0.938 (2,449) | 0.946 (1,168) | 23 | 0.77% |
| 85–89 | 0.952 (3,245) | 0.895 (1,439) | 33 | 0.58% |
| 90–94 | 0.895 (3,739) | 0.962 (1,681) | 55 | 0.83% |
| 95–97 | 0.801 (1,722) | **0.644** (761) | 112 | 0.08% |
| 98–99 | 0.505 (1,152) | **0.580** (512) | 286 | 0.04% |

**Reading.** Cheap legs carry the multiplier. Above 95c the leg's real win chance falls faster than its price implies, and 100+ legs at that price can never be safer than 33 legs at 87c.

### 4.4 Combined price-rule admission (P1, P2, P6, P7, floor 0.85; stage-A panel, all sports)

| Window | Admitted: n, hit, ask, mid (hit − ask) | κ-vetoed: n, hit − ask | 98c-vetoed: n, hit − ask | > 5c-vetoed: n, hit − ask |
|---|---|---|---|---|
| Train | 3,923 · 88.94 · 89.51 · 88.87 (−0.57) | 7,275 · −2.15 | 1,643 · −3.07 | 1,045 · −9.42 |
| Test | 2,299 · 89.69 · 89.82 · 89.18 (**−0.12**) | 4,214 · **−2.26** | 993 · −2.54 | 1,020 · −5.45 |
| Hold Dec 26 | 320 · 89.38 · 89.91 · 89.27 (−0.53) | 308 · +0.52 | 25 · −2.28 | 27 · −5.19 |

Admitted legs by band in the test window: 85–90 hit 87.89 against a mid of 87.41 (n 1,478); 90–95 hit 92.94 against 92.36 (n 821).

**Reading.** The screens do not find legs that beat the mid; nothing in this program has. They find the legs where the price paid is close to the true chance, and that is what decides P(all legs hit) for a given posted multiplier.

### 4.5 Placed legs by class (Dec 1–26, unique legs, ask ≤ 0.99)

| Class, ask band | Dec 1–21: n, hit vs ask | Dec 22–26: n, hit vs ask (SE) | Drag ratio r = ln(hit/ask)/ln(ask) |
|---|---|---|---|
| `*PROT` YES 90–95c | 104, 84.6 vs 92.3 (one date) | 182, **85.2 vs 92.3** (1.97) | 1.10 / 1.01 |
| `*PROT` YES 85–89c | 82, 81.7 vs 87.0 (one date) | 124, 85.5 vs 87.0 (3.0) | 0.45 / 0.13 |
| `*PROT` YES 96c+ | — | 85, 100 vs 97.6 | — |
| player NO 90–95c | 774, 92.6 vs 92.2 | 252, 92.9 vs 92.3 | ≈ 0 |
| player NO 85–89c | 585, 88.7 vs 87.3 | 175, 87.4 vs 87.1 | ≈ 0 |
| standard YES prop 90–95c | 261, 90.0 vs 91.8 | 40, 90.0 vs 92.3 | 0.23 / 0.31 |
| game YES 90–95c | 110, 86.4 vs 92.4 (SE 3.4) | 20, 90.0 vs 92.4 | 0.85 / 0.32 |

**Reading.**
- r ≈ 1 means a `*PROT` YES leg at 90–95c costs as much win chance as two such legs should. That is why P3 is a hard veto and not a haircut.
- Game-line YES at 90–95c is a second weak class (CLA-363 game-total YES −5 pp). It is a lead, not a rule.

### 4.6 Lint replay on the 162 placed tickets (5,784 ticket-legs, legs repeat across tickets)

| Set | n | Hit | Ask | Hit − ask |
|---|---|---|---|---|
| All | 5,784 | 84.44 | 86.15 | −1.71 |
| Pass every leg lint (P3, P7, std-YES, < 85c) | 3,162 | 89.69 | 90.12 | **−0.43** |
| Fail any | 2,622 | 78.11 | 81.38 | −3.27 |
| `*PROT` YES < 96c | 614 | 81.11 | 88.06 | **−6.95** |
| ask < 85c | 1,675 | 72.66 | 76.23 | −3.58 |
| standard (non-PROT) YES prop | 810 | 80.12 | 83.08 | −2.95 |

Only 11 of 162 tickets passed every leg lint.

Ticket misses against the ask expectation, by recorded target:

| Target | Tickets | Expected misses at ask | Realized misses | Wins |
|---|---|---|---|---|
| < 100x | 63 | 3.88 | 3.87 | 1 |
| 100x | 16 | 4.84 | 5.88 | 0 |
| 250x | 24 | 5.38 | 6.00 | 0 |
| 500x | 30 | 5.62 | 6.60 | 1 |
| 1000x | 29 | 6.25 | 7.59 | 0 |

Total staked across the 162 tickets: $218.29. Caveat: the `target` field is unreliable on some rows; one "1000x" ticket filled at about 22x.

### 4.7 Boosters (walk-forward tables; gap = hit − arm, pp; date-clustered SE)

| Sport, family, legs at arm ≥ 0.90 | Normal (early / late) | Table (early / late) | Rule |
|---|---|---|---|
| MLB NO-over ceiling (n ≈ 8,700 / 5,400) | −2.58 / −2.74 (SE 0.4) | **+0.30 / +0.22** | table only |
| MLB YES-over floor | +3.74 / +3.96 (normal conservative) | −0.09 / +0.26 | min(arms) is fine; table calibrated |
| NBA favourite-cap alt spread | −4.43 / −2.28 | −0.22 / +0.60 | min = table |
| NBA dog-cap alt spread | −3.76 / −1.41 | −0.91 / +1.73 | min = table |
| NBA totals (ceiling / floor) | ±2.6 | ±3.0 | either arm; min |
| NCAAB favourite-cap (research only) | −0.93 / −2.12 | +0.18 / −0.89 | min |
| NFL ceilings | +0.36 / −1.48 | +0.40 / −1.25 | min |
| NCAAF (n 31–396) | small n; mostly positive | | min |
| NHL NO-over ceiling (86/73 legs, 7 dates each half) | **−11.05 / −2.72** | **−7.02 / +1.17** | min − 2.5 pp, then κ screen |
| NHL YES-over floor | +3.07 / −2.25 | +4.78 / −2.04 | min |

MLB median versus mean (CLA-191 arms, scored here, ≥ 0.90):

| Arm | Ceilings | Floors |
|---|---|---|
| line-as-mean | −2.31 (SE 0.34, n 9,758); −1.9 to −2.6 in each season | +0.15 (8,026); seasons +1.26 / −1.77 / +1.36 / −0.95 |
| price-anchored | −0.02 (4,887) | −1.16 |
| mean offset | −0.43 | −1.00 |
| bias-corrected price | −0.62 | −0.76 |
| **min(line-as-mean, price-anchored)** | **−0.03** | **+0.15** |

NHL NO-over by threshold (94-game Dec panel, mean line 6.25):

| Threshold | Games | Hit | Normal | Table |
|---|---|---|---|---|
| Over 8.5 | 94 | 79.8% | 84.4 | 80.2 |
| Over 9.5 | 94 | 87.2% | 92.8 | 89.5 |
| Over 10.5 | 69 | 88.4% | 96.7 | 92.2 |

**Unverified:** these rates are low against NHL history (CLA-364 used a 0.925 prior at 9.5). I could not check how this panel counts the shootout goal. Treat the haircut as a warning sign until forward test F5 settles it.

### 4.8 Execution: RFQ posted ÷ fair at ask (median; `F` = Π 1/ask)

| Fair bucket | Fills to Dec 16: n, ratio | Dec 17–26: n, ratio | Wins |
|---|---|---|---|
| < 25x | 19, 1.00 | 5, 1.02 | 2 / 0 |
| 25–100x | 24, 0.71 | 20, 0.84 | 0 / 0 |
| 100–400x | 40, 0.69 | 23, 0.78 | 0 / 0 |
| 400–1,000x | 26, 0.625 | 9, 0.625 | 0 / 0 |
| 1,000–2,000x | 13, 0.55 | 18, 0.455 | 0 / 0 |
| 2,000x+ | 12, 0.135 | 18, 0.18 | 0 / 0 |

Bucket sizes are 5–40. Ratios moved by up to 0.13 between windows. E1 uses the test-window column, and §9 F4 re-fits it on Dec 27+ fills.

### 4.9 Dabble (no-vig anchor; 962 graded legs, 39 slates)

- **Calibration by no-vig band, slates to Dec 5:**

  | No-vig band | Legs | Hit | No-vig mean |
  |---|---|---|---|
  | 90+ | 43 | 97.7% | 91.2% |
  | 80–90 | 56 | 87.5% | 85.0% |
  | 70–80 | 101 | 76.2% | 76.7% |
  | < 70 | 86 | 53.5% | 63.8% |

  After Dec 5 the priced legs are almost all under 70: 275 legs hit 64.7% against 58.2%.
- **Top-16 by no-vig per slate:**
  - 19 slates: 216 hits against 211.3 expected; 0 of 19 slips went 16/16 against 0.45 expected.
  - With D1 caps (one per player, ≤ 2 per game), only 9 slates could fill 16 legs: 107 hits against 104.3.

**Reading.** Dabble accuracy is limited by the pool, not by the ranking. With a mean leg p of about 0.66, P(16/16) is about 10⁻³. P(16/16) passes 5% only when the average leg is about 0.83, and passes 44% at about 0.95.

### 4.10 Dec 26 shadow replay (holdout; NBA/NHL; NCAAB excluded as on a live ticket)

- The tracker holds no `*PROT` books. For this replay only, standard YES floors at 96c+ with width ≤ 3c stood in as anchors (flag `PROT_ANCHOR_PROXY`).
- 1,265 tracker legs gave 250 admitted legs across 19 games, including 4 anchor proxies.
- The admitted legs hit 91.6% against a mean p_leg of 89.4% (one date, descriptive).
- Builder results (`shadow_tickets_dec26.json`):

| Rung, copy | Legs | Fair at ask | Posted est. | P(win) | Expected return per $1 | Realized misses | Note |
|---|---|---|---|---|---|---|---|
| 100x #1 | 38 | 138 | 108 | 0.57% | 0.61 | 7 | |
| 100x #2 | 45 | 134 | 105 | 0.57% | 0.60 | 3 | X6 switched 38 players |
| 250x #1 | 47 | 345 | 269 | 0.22% | 0.58 | 7 | |
| 250x #2 | 51 | 325 | 253 | 0.21% | 0.54 | 4 | X6 switched 47 |
| 500x #1 | 55 | 334 | 261 | 0.19% | 0.49 | 4 | **E1_POOL_SHORT** |
| 500x #2, 1000x #1–2 | 21–46 | 8–87 | — | — | — | 0–3 | **E1_POOL_SHORT**, do not place |

**Reading.** Under P1–P7 and X1–X6, a 19-game NBA/NHL slate supports about four distinct tickets at 100x–250x. After that the 500x and 1000x rungs cannot be built from admitted legs. The builder's honest output at that point is "pool short", not a padded ticket. This matches CLA-356, CLA-360 and CLA-363: 1,000x rungs are cap-dominated, and 500x fits rarely.

---

## 5. Worked examples

All numbers come from the rule engine (`cla379_leg_rules.py`) or the tables above.

**5.1 Admitting a filler (NBA points NO, ask 0.91, bid 0.90)**
- Width 1c, so p_leg = mid = 0.905.
- κ = ln 0.91 / ln 0.905 = 0.0943 / 0.0998 = 0.945 ≥ 0.90. Not 98c+. p_leg 0.905 ≥ floor 0.85. **Admit**, role filler.
- The same leg quoted 0.91 / 0.87: width 4c, p_leg = 0.89, κ = 0.0943 / 0.1165 = 0.81. **`V_KAPPA`**: you would pay for 91% and get 89%.

**5.2 Rung table (tight 1c quotes, p_leg = ask − 0.005, test-window ρ)**

| Ask | Rung | Fair needed | Legs | P(win) | Posted est. | Expected return per $1 |
|---|---|---|---|---|---|---|
| 0.87 | 100x | 128 | 35 | 0.63% | 102 | **0.64** |
| 0.87 | 250x | 321 | 42 | 0.23% | 271 | 0.61 |
| 0.87 | 500x | 800 | 49 | 0.08% | 575 | 0.47 |
| 0.87 | 1000x | 5,556 | 62 | 0.012% | 1,012 | **0.13** |
| 0.92 | 100x | 128 | 59 | 0.53% | 107 | 0.57 |
| 0.92 | 1000x | 5,556 | 104 | 0.010% | 1,050 | 0.10 |
| 0.97 | 100x | 128 | 160 | 0.33% | 102 | 0.34 |

- In dollars: a $2.50 ticket at 100x built from 87c legs has a 0.63% chance to pay about $255. Its expected return is about $1.60.
- The same $2.50 at 1000x has a 0.012% chance to pay about $2,530. Its expected return is about $0.31.
- These are calibrated-leg expectations, not forecasts of profit. With calibrated legs every rung returns less than its stake, and the RFQ haircut is the cause.

**5.3 NHL NO Over 9.5 booster at ask 0.91, bid 0.90 (mid 0.905)**
- Table p 0.895, normal p 0.928, so p_booster = min = 0.895. Then −2.5 pp gives 0.870, and p_leg = min(0.905, 0.870) = 0.870.
- κ = ln 0.91 / ln 0.87 = 0.0943 / 0.1393 = 0.68. **`V_KAPPA`, not admitted.**
- At ask 0.86, bid 0.85 the booster would pass. p_leg = min(mid 0.855, 0.870) = 0.855, so κ = 0.1508 / 0.1567 = 0.96. Admitting it still needs a game with no YES player leg on the ticket (X3), plus the goalie, xG and referee filters from the standing orders.

**5.4 `*PROT` YES star floor**
- Ask 0.93 → `V_PROT_YES_LT96`. Placed history: 85% hit, about ask².
- Fix: use the same player's safer (lower-threshold) `*PROT` floor rung if it prices 0.96+ at width ≤ 3c. If it does not, use a different star whose `*PROT` floor does.
- Never move to a tighter rung. The leg is admitted as an anchor (at most 6 per ticket).

**5.5 Capped safer rung**
- Player A's 90c NO rung is already on 2 tickets this slate (X4 cap).
- Player A's 86c rung is blocked as well (X6), and the builder takes player B's 88c NO instead. Unit test `test_builder_switches_player_when_safer_rung_capped` covers this case.

**5.6 Exposure in dollars**
- Blaine asks for 8 tickets at $2.50, so the slate stake is $20 and the X5 cap per leg is $4.00.
- A leg already on one $2.50 ticket cannot go on a second ($5.00 > $4.00). The builder switches players.

**5.7 RFQ worst-acceptable quote**
- A ticket at fair 300x (at ask) has ρ = 0.78, so the median posted is 234x and the worst acceptable is 0.85 × 234 = 199x.
- A quote of 185x is rejected (E2). Re-quote once under the CLA-268 guard; never retry blind after a timeout.

**5.8 Dabble 16**
- Sixteen legs averaging p 0.93 give P(16/16) = 0.93¹⁶ = 31%. Averaging 0.85 gives 7.4%, and 0.75 gives 1.0% (`LOW_P16`).
- The slip is still 16 legs: report the number, never pad with or drop to fewer legs.

---

## 6. Shadow-output schemas

**Leg row `cla379.leg_rule.v1`** (one per candidate leg per evaluation; written by `admit_leg`)

| Field | Type | Definition |
|---|---|---|
| `schema`, `shadow_only` | str, bool | always `cla379.leg_rule.v1`, `true` |
| `leg_id` | str | `TICKER:side` |
| `sport`, `series`, `side`, `kind` | str | `kind` ∈ prop/game/tail |
| `role` | str | filler / anchor / booster |
| `is_prot` | bool | `*PROT` series |
| `player`, `game` | str | entity keys for X1–X3 |
| `ask`, `bid`, `width_c` | num | own-side quote at evaluation |
| `p_leg`, `p_src` | num, str | P1/P4/P5 probability and source (`kalshi_mid_tight`, `kalshi_mid_4_5c`, `kalshi_mid_wide`, `no_bid`, `book_power`, `booster_min`) |
| `kappa_est`, `log_mult` | num | ln(ask)/ln(p_leg), −ln(ask) |
| `vetoes` | list | `V_*` codes: NO_BID, BAD_QUOTE, WIDTH_GT5, STD_YES_PROP, PROT_YES_LT96, PROT_WIDE, BOOSTER_UNPRICED, 98C, BELOW_FLOOR, KAPPA, NCAAB_LIVE, NOT_CORE_SPORT |
| `flags` | list | WIDE_4_5C, BOOSTER_MODEL_BELOW_MID, NHL_CEIL_HAIRCUT, BOOK_DISAGREE, NEWS_PENDING, PROT_ANCHOR_PROXY |
| `admit` | bool | no vetoes |
| `quote_ts`, `eval_ts` | ISO time | to add on integration (M1 freshness) |
| `result` | 0/1/null | filled only after settlement |

**Ticket row `cla379.ticket_rule.v1`**: `ticket_tag`, `slate`, `wave`, `target_posted`, `legs[]` (leg ids), plus the `ticket_math` fields (`n_legs`, `fair_at_ask`, `fair_at_mid`, `posted_est`, `p_win`, `ev_per_dollar`, `exp_misses`). It also carries `notes[]` (E1_POOL_SHORT, E1_TARGET_ABOVE_RFQ_RANGE, X6_SWITCHED_PLAYERS:n, FINAL_*), `stake_usd`, `rfq_posted` and `rfq_ok` (E2), and post-settlement `misses` and `won`.

**Dabble row `cla379.dabble16.v1`**: `slate`, `legs[]` (16), `n`, `status`, `p_16_of_16`, `exp_hits`, `flags`, plus per-leg `p_src`.

---

## 7. Pseudocode (implemented in `cla379_leg_rules.py`)

```
for each candidate leg L at placement time (quote age <= 2 min):
    p, src, f = mid(L) if bid present else FAIL(V_NO_BID)
    if width > 5c: veto; if 4-5c: flag WIDE
    if YES prop and not *PROT: veto
    if *PROT YES: admit as ANCHOR only if ask >= 0.96 and width <= 3c
    if tail booster: p = min(p, table, normal) [MLB ceilings: table; NHL ceilings: -2.5pp]
    if ask >= 0.98 and not anchor: veto
    if p < floor: veto
    if not anchor and ln(ask)/ln(p) < 0.90: veto
ticket for posted target T:
    F_need = T / rho(F)  (E1); if unreachable: report, do not build
    capped_players = players with any leg at copy/wave/$ cap   # X6
    take anchors (<= 6, <= 25% of legs) then fillers by kappa desc, p desc
        skipping capped players, same player (X1), game >= 3 (X2),
        booster sharing a game with a YES player leg (X3), > 2 WIDE legs
    stop when prod(1/ask) >= F_need; else E1_POOL_SHORT -> report, do not place
    RFQ: accept quote only if posted >= 0.85 * rho(F) * F (E2)
dabble: rank core-sport legs by p (mid, else power devig), one per player, <= 2 per game, exactly 16
```

---

## 8. Pre-bet and post-mortem audit

**Pre-bet (each ticket, immutable snapshot before the order)**
- Every leg row as in §6, with `quote_ts`.
- Ticket lint result (`lint_ticket` returns `[]`).
- Protected Picks on. `*PROT` on every YES prop. No NCAAB leg. Core sports only.
- E1 reachability and E2 acceptance.
- Duplicate check against existing tickets: exact leg id and player across waves.
- Never `--skip-audit`.

**Post-mortem (each settled slate)**
- Per role and veto class: hit − p_leg, hit − ask, Brier, n, date-clustered SE.
- Per ticket:
  - misses against the expected misses Σ(1 − p_leg);
  - drag Σ ln(hit_class/ask);
  - posted/fair ratio against ρ(F).
- Miss attribution: was the missed leg admitted, flagged, or would it have been vetoed?
- Do not use the cash-out-as-win ledger (`legs_all.jsonl` trap, see loss-autopsy notes). Do not use CLV as the main metric: it is biased (CLA-098).

---

## 9. Promotion criteria and sealed forward tests

Standing promotion bar:
- forward t ≥ 3.0 on data from Dec 27, 2026 onward;
- one untouched holdout;
- every tested version counted in the ledger below;
- Blaine has seen it and said yes.

Nothing below has opened any Dec 27+ result.

| Test | Hypothesis | Pass condition (forward, date-clustered) |
|---|---|---|
| F1 mid anchor | Admitted legs' hit − mid within ±1.0 pp per band, and the mid beats the ask on paired Brier | t(mid vs ask Brier) ≤ −3.0, or a pooled 3-week result with every band within ±1 pp |
| F2 κ screen | κ-vetoed legs hit below their ask by more than admitted legs do | difference in (hit − ask) ≥ 1.0 pp with t ≥ 3.0 |
| F3 `*PROT` YES < 96c | Hit − ask ≤ −4 pp | t ≤ −3.0 on at least 150 legs over at least 5 dates |
| F4 RFQ ρ map | Re-fitted medians within ±0.15 of the E1 table per bucket | at least 10 fills per bucket; a failure re-fits E1, not the leg rules |
| F5 NHL ceiling haircut | NO-over (line + 3 or more) hits below min(table, normal) | gap ≤ −2.5 pp with t ≥ 3.0 on at least 150 games; else remove the haircut |
| F6 MLB booster arm | min(line-as-mean, price-anchored) within ±1 pp at 0.90+ | first 2027 MLB month |
| F7 builder | Tickets from admitted legs have realized misses ≤ expected misses + 0.3 | at least 40 tickets |
| F8 Dabble D1 | Top-16 hits within ±2% of Σp | at least 20 slates |

**Multiple-testing ledger (this brief).**
- Anchor arms: 6 arms × 4 bands × 3 windows.
- Width buckets: 6.
- κ bands: 5 × 2 windows. κ_min was chosen at 0.90 a priori from CLA-356/361 (0.93–0.97 at 85–94c), not fitted. λ (bid weight) was fitted on train only.
- Booster arms: 3 arms × 6 sports × 4 families × 2 halves × 3 thresholds.
- MLB arms: 5 × 2 families × 5 season cells.
- Placed classes: 9.
- Lint codes: 5.
- RFQ buckets: 6 × 2 windows.
- Dabble bands: 4 × 2 windows.
- About 26 distinct rule versions in total (P1 to P7 with alternatives, X1 to X6, E1 and E2, D1).
- The NHL −2.5 pp haircut and the 4–5c budget of 2 were set by judgment from these tables. Count them as fitted on all pre-Dec 27 data.

---

## 10. Verified facts, hypotheses and gaps

**Verified this session (executed code, outputs saved):**
- every number in §4 and §5;
- the prototype's 26 unit tests;
- the live-code line facts in §1.

**Taken from earlier briefs and not re-run here:**
- CLA-188: Shin equals additive; sportsbook favourite devig ordering.
- CLA-191: line-move and book-weight results; MLB mean-median gap.
- CLA-114: ESPN latency.
- CLA-356/362/363: co-miss multipliers.
- CLA-369: max posted 1,429x.
- CLA-262/305: swap versus tighter rung.

**Hypotheses (no direct test here):**
- X3 booster/script independence (mechanism only).
- M1 news hold window (from latency, not from leg outcomes).
- The X5 20% dollar share.
- The anchor caps (6, 25%).

**Could not verify:**
- How the NHL tail panel counts shootout goals (§4.7).
- How `panel_trk26` was filtered at over 5c.
- `*PROT` book behaviour beyond placed legs: the tracker has no `*PROT` series, so §4.10 used proxies.
- Whether "Protected Picks" changes settlement value. Not documented in the files I read.
- RFQ ratios rest on 5–40 fills per bucket.
- The `target` labels in the ticket extract are unreliable.
- `git log` on the live files was refused, so file edit times are unknown.

**Blocked in this session:**
- One `ls` call that combined several directories with a `../logs` listing.
- One `cd … && sed … && git log` call.
- Both were refused as needing approval. I worked around them with single-path reads and did not retry.

---

## 11. Files

`research/claude_architect/reports/CLA-379_scripts/`:
- `analysis.py`: anchors, width, sport/side, tails, MLB arms, placed classes, RFQ, tickets, Dabble.
- `analysis2.py`: κ by band, lint replay.
- `run_shadow.py`: combined admission walk-forward, Dec 26 builds, rung table.
- `cla379_leg_rules.py`: rule engine (shadow only; no network, orders or RFQs).
- `test_cla379_leg_rules.py`: 26 tests, all pass with `python3 -I test_cla379_leg_rules.py`.
- `results.json`, `results2.json`, `run_shadow_summary.json`, `shadow_legs_dec26.jsonl`, `shadow_tickets_dec26.json`.
- `peek.py`: schema dump of the inputs.
