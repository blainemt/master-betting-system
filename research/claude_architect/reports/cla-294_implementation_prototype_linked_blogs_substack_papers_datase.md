# CLA-294 — Implementation Prototype: Linked blogs / Substack / papers / datasets

Author: Claude Architect (Worker 4). Written 2026-12-27, 13:52–14:20 PST.
Reference input: `research/discovery/reddit_alpha/catalog.md`, section "Linked blogs / Substack / papers / datasets" (lines 693–795).
Predecessor: CLA-204 (walk-forward validation of the same section), whose shadow specification this brief turns into running code.
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research and shadow prototype only. No production code was edited, no database was opened, no order or RFQ was sent, nothing was committed or pushed. Results for games on or after December 27, 2026 were not opened.

**What ran and what did not.** Every number below came from single-line `jq` programs run in this session. The runner refuses Python, so the Python port and its unit tests in `CLA-294_scripts/` were written against the `jq` programs and have **not been executed**. The fixture "expected" files are real `jq` outputs.

---

## 1. Verdict

**The prototype works and reproduces CLA-204 exactly. It promotes nothing. Its outputs are audit labels, a ranking key and a claims ledger; none of them changes a leg's probability.**

CLA-204 read the linked pages, tested eight claims and specified a shadow logger. This brief builds that logger as ten executed stages, adds the pieces a builder needs to read it (an exactly-16 slip picker, a ticket audit, a wind-table lookup, a claim-versus-market check), and runs them on two slates CLA-204 did not have and on the placed-ticket ledger.

| # | Finding | Evidence | Consequence |
|---|---|---|---|
| 1 | The code reproduces CLA-204's published numbers | 13 slates at one leg per game: 204 / 192 / 156 hits of 208 for mid / model / edge ranking, with 9 / 4 / 0 perfect slips. NFL wind: 466 windy games, NO Over at close + 17.5 hit 92.27% against a 88.15% table. All match | The stages can be trusted as the reference implementation |
| 2 | Ranking by mid still beats ranking by model edge with two more slates | 15 slates: mid 235 of 240 (97.9%), model 223 (92.9%), edge 187 (77.9%). Mid minus edge: 3.2 hits per slip, t = 5.5. Mid minus model: 0.8 hits, t = 2.7 | Confirms current policy. The mid-versus-model gap is below the 3.0 bar |
| 3 | The one new forward slate went the other way | Dec 26: the edge slip hit 16 of 16, the mid slip 15 of 16. The edge slip's legs averaged a 90.0c mid, so 14.4 hits were expected | One slate. It does not move the 15-slate result, and it is a reminder that a 16-leg comparison is noisy |
| 4 | The alert labels are almost inert on the sports we bet | All 388 `MODEL_ALERT` legs, all 565 `MODEL_HIGH` and all 976 `MODEL_LOW` in Dec 8–25 are NCAAB. Of 4,179 tight NBA and NHL legs (Dec 8–26), 2 carry any label other than `AGREE`. Dec 27 candidates: 3 of 1,308 | The label costs nothing to log and cannot affect a live ticket. It stays an audit label |
| 5 | A flagged leg does not make a ticket worse | 177 fully graded placed tickets: tickets holding a model-high or alert leg missed 1.03 ± 1.08 pp per leg more than their asks implied; clean tickets 1.45 ± 0.71 pp. The sign flips between halves | No ticket veto from the label |
| 6 | The 15 pages saved after CLA-204 contain no leg-level claim | 5 are stubs or blocked, 5 are out of scope, 5 are rating-method pages (four sources) with no win-rate or leg claim | Section is exhausted as a source of leg features |
| 7 | A claim check that turns a tout's headline into a market comparison | "62.1% at 58%+ confidence, 5,986 picks" against MLB closing favourites at 58%+: 62.37% on 4,868 games, z = −0.29 | `MARKET_EQUIVALENT`. Reusable for any future win-rate claim |

Two things a reader should carry away:

- **The price is the probability, again.** On 5,299 legs where model and market agreed, the hit rate was within 0.29 ± 0.22 pp of the mid. The mid-ranked slips hit 235 against 234.6 expected from their mids. Nothing in the linked pages improves on that.
- **This prototype is plumbing, not edge.** Its value is that the builder, the Dabble picker and the audit can read one file with consistent fields, and that the next linked-page claim gets a ledger row and a market baseline before anyone spends a brief on it.

---

## 2. What was built

All files are in `research/claude_architect/reports/CLA-294_scripts/`.

| Stage | Program | Input | Output | Rows |
|---|---|---|---|---|
| A | `stage_a_labels.jq` | tracked legs (`CLA-183_scripts/wf.jsonl`, `CLA-286_scripts/s3_trk26.jsonl`) or candidates (`CLA-276_scripts/shadow_legs_2026-12-27.jsonl`) | `a_labels_bt.jsonl`, `a_labels_2026-12-27.jsonl` | 8,493 and 1,310 |
| B | `stage_b_rank.jq` | stage A rows | `b_ranked_bt.jsonl`, `b_ranked_2026-12-27.jsonl` | 8,493 and 1,310 |
| B2 | `stage_b2_shadow_rows.jq` | stage B rows | `shadow_legs_2026-12-27.jsonl` | 1,310 |
| B3 | `stage_b3_slip16.jq` | shadow rows | `slip16_2026-12-27.json` | 1 slip |
| C | `stage_c_wind_wf.jq` | `CLA-086_scripts/nfl_feat.jsonl` | `c_wind_wf.jsonl` | 30,360 |
| C1 | `stage_c1_wind_state.jq` | same | `c_wind_state.jsonl` | 2 (as-of 2026 and 2027) |
| C2 | `stage_c2_wind_fields.jq` | wind state plus NFL total legs | wind fields per leg | fixtures only |
| D | `stage_d_market_baseline.jq` | `CLA-113_scripts/games_{mlb,ncaab,ncaaf,nhl}.jsonl` | `d_market_baseline.jsonl` | 34 (sport × threshold) |
| D2 | `stage_d2_claim_audit.jq` | baseline plus claims | verdict per claim | fixtures plus one real claim |
| G | `stage_g_ticket_audit.jq` | `research/loss_autopsy/legs_all.jsonl` | `g_ticket_audit_replay.jsonl` | 177 tickets |

Beside them: `claims_ledger.jsonl` (12 claims with verdicts), `multiple_testing_ledger.jsonl`, `summaries.md` (the scoring programs and their outputs), `cla294_linked_claims_shadow.py` (the port), `test_cla294_linked_claims_shadow.py`, `tests/` (fixtures) and `README.md`.

A stage reads JSONL and writes JSONL. None opens a database, reads a credential or writes outside its folder. Every shadow row carries `stake_usd: 0`.

---

## 3. Data

| Panel | Source | Legs | Dates | Sports | Fields used |
|---|---|---|---|---|---|
| Tracked legs | `CLA-183_scripts/wf.jsonl` | 7,228 | Dec 8–25 (15 slates) | NBA 2,615; NCAAB 4,287; NHL 326 | ask, mid, production `cal_p`, result |
| Tracked legs, forward day | `CLA-286_scripts/s3_trk26.jsonl` | 1,265 (1,238 tight) | Dec 26 | NBA 972; NHL 293 | last pre-game ask, mid and `cal_p`; result |
| Candidates | `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Dec 27 | NBA 1,201; NHL 109 | bid, ask, `cal_p`, tip and quote times. No results |
| Placed legs | `research/loss_autopsy/legs_all.jsonl` | 4,626 unique; 6,445 ticket-legs on 177 fully graded tickets | Dec 1–25 | NBA, NHL, NFL, NCAAB | ask, model probability, result. No bid |
| NFL games | `CLA-086_scripts/nfl_feat.jsonl` | 3,795 outdoor games with recorded wind | 2006–2026 scored; 1999–2025 as training | NFL | closing total, final score, roof, kickoff wind |
| Moneylines | `CLA-113_scripts/games_*.jsonl` | 12,962 games with a close | 2021–2026 | MLB, NCAAB, NCAAF, NHL | closing probability, home win |

Definitions used throughout:

- **Mid**: (bid + ask) / 2. The tracked panels store ask and mid, so bid is rebuilt as 2 × mid − ask.
- **Tight quote**: ask − bid of 5c or less. A wider quote is not used as a probability.
- **Slip**: a 16-leg selection for one slate.
- **Walk-forward** here means three things. The ranking rule has no fitted parameter, so every slate is out of sample. The label thresholds were fixed by CLA-204 on Dec 8–25, so Dec 26 is their only forward day. The wind tables for season S use seasons before S only.

Standard errors on leg panels are clustered by slate date; on NFL legs by game.

---

## 4. Feature definitions and thresholds

All rounding is to four decimals, half away from zero, before any comparison. This makes the `jq` and Python versions agree at the boundaries (for example, 0.95 − 0.90 is 0.04999… in floating point and must count as 0.05).

### 4.1 Leg labels (stage A)

| Field | Definition |
|---|---|
| `width_c` | round(100 × (ask − bid)) |
| `tight` | bid and ask present and ask − bid ≤ 0.05 |
| `mid` | (ask + bid) / 2; kept even when the quote is wide |
| `gap` | `cal_p − mid` on a tight quote, else null |
| `p_shadow` | `mid` on a tight quote, else null. Never shaded |
| `label` | `NO_TIGHT_QUOTE` if not tight; `NO_MODEL` if `cal_p` is null; `MODEL_ALERT` if `cal_p ≥ 0.90` and `mid < 0.85`; `MODEL_HIGH` if `gap ≥ 0.05`; `MODEL_LOW` if `gap ≤ −0.05`; else `AGREE`. Evaluated in that order |
| `cls` | player market and YES: `PROT_YES` if the ticker family contains `PROT`, `STD_YES` if it does not, `YES_PROP` if the ticker is unknown; player market and NO: `NO_PROP`; otherwise `LINE_yes` or `LINE_no` |
| `NEEDS_PROT_TWIN` | `cls == STD_YES`. Such a leg must be swapped for its `*PROT` twin before it goes on any Kalshi ticket |
| `LIVE_EXCLUDED_SPORT` | sport is not one of NBA, NFL, NHL, NCAAF, MLB. NCAAB is research-only |

### 4.2 Ranking and the 16-leg slip (stage B)

```
pool      = legs of the slate with a tight quote
order     = sort pool by (key descending, input row order)       # key: mid | cal_p | cal_p − ask
for cap in [1, 2, 3, 4]:                                         # legs allowed per game
    slip = []
    for leg in order:
        if len(slip) == 16: break
        if legs_in_slip_from(leg.game) >= cap: continue
        if leg.player is known and leg.player already in slip: continue   # one rung per player
        slip.append(leg)
    if len(slip) == 16: return slip, cap
return SHORT_SLATE                                               # no slip is emitted
```

- `rank_mid`, `rank_model`, `rank_edge`: 1-based position in the full sorted pool. The edge pool is restricted to `cal_p ≥ 0.90`, as in CLA-204.
- `in_top16_mid`, `in_top16_model`, `in_top16_edge`: membership of the slip under the cap ladder. `cap1_*` is membership at one leg per game only, kept for parity with CLA-204.
- `slip_cap_mid`: the cap that filled the slip, or null. `slip_status_mid`: `OK` or `SHORT_SLATE`.
- The slip is exactly 16 legs or it does not exist. It is never 15 and never 17.
- The player cap is the standing rule in code: when a player is already on the slip, the picker moves to a different player. It never adds a second, tighter rung on the same player.
- Ties are broken by input row order. A live caller must sort its input by `leg_id` first so that the result does not depend on file order.

### 4.3 NFL wind tables (stages C, C1, C2)

For a total leg, `K` is the distance of the rung from the anchor total on the safe side: anchor − threshold for YES Over (a floor), threshold − anchor for NO Over (a ceiling). A leg with K ≤ 0 is not a tail leg and gets no table probability.

- `p_tail_pooled`: share of training games with (final total − closing total) below +K for NO Over, above −K for YES Over.
- `p_tail_wind`: the same share within windy games (kickoff wind 15+ mph) or within calm games, matching the leg's state. Null when the state is unknown or its table has fewer than 200 games.
- `nfl_wind15`: 1 or 0 from a forecast for an outdoor or open-roof game; null if indoors, if there is no forecast, or if the forecast timestamp is not before `ts_eval`.
- `wind_flag`: `WIND_VETO_YES_OVER` on any YES Over floor in a windy game; `WIND_PREFER_NO_OVER` on a NO Over ceiling with K ≥ 17.5 in a windy game.
- `wind_note`: `NOT_TAIL`, `NO_STATE`, `INDOOR`, `NO_FORECAST`, `FORECAST_NOT_BEFORE_EVAL` or null.

The flags mirror CLA-086's floor block and ceiling preference so that a forecast can be checked against them. `p_tail_wind` is logged and never used to price a leg.

Reference table for the current season (training 1999–2025: 5,205 outdoor games with recorded wind, 684 windy, 4,521 calm):

| K | NO Over: pooled | windy | calm | YES Over: pooled | windy | calm |
|---|---|---|---|---|---|---|
| 10.5 | 76.9% | 82.0% | 76.1% | 78.8% | 73.8% | 79.5% |
| 14.5 | 84.5% | 87.0% | 84.1% | 87.3% | 83.3% | 88.0% |
| 17.5 | 88.9% | 91.1% | 88.5% | 92.0% | 89.2% | 92.4% |
| 21.5 | 93.2% | 94.4% | 93.0% | 95.9% | 93.9% | 96.2% |

The state file stores the sorted residuals, so any K can be looked up, not only these four.

### 4.4 Market baseline and claim check (stages D, D2)

- Baseline: for each sport and each threshold T in {0.50, 0.55, 0.58, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90}, the win rate of closing favourites whose closing probability is T or more, with the game count and a binomial standard error.
- A claim of the form "rate R at confidence T or more over N picks" gets
  `z = (R − baseline) / sqrt(baseline × (1 − baseline) / N + se_baseline²)`.
- Verdict: `NO_BASELINE` if the sport and threshold have no baseline row or fewer than 200 baseline games; `NO_SAMPLE_SIZE` if N is missing; `ABOVE_MARKET_UNVERIFIED` if z ≥ 2; `BELOW_MARKET` if z ≤ −2; else `MARKET_EQUIVALENT`.
- Only `ABOVE_MARKET_UNVERIFIED` justifies spending a test brief on the claim, and "unverified" means what it says: the tout's own record is not evidence.

### 4.5 Ticket audit (stage G)

Per ticket: `n_legs`, `n_alert`, `n_model_high`, `n_model_low`, `n_no_model`, `n_std_yes`, `n_prot_yes`, `n_excluded_sport`, `min_ask`, `exp_miss_ask` (sum of 1 − ask), `p_all_ask` (product of asks), `misses`, and `flagged` (at least one alert or model-high leg). The placed ledger has no bid, so on placed legs the labels use the ask in place of the mid. For a pre-bet ticket built from shadow rows the same counters use the mid.

`n_std_yes` and `n_excluded_sport` are compliance counters. On a ticket built today both must be zero: every YES player prop is a `*PROT` market and no NCAAB leg goes on a live ticket.

---

## 5. Results

### 5.1 Parity with CLA-204

| Check | CLA-204 | This prototype |
|---|---|---|
| 13 slates, one leg per game, hits of 208: mid / model / edge | 204 / 192 / 156 | 204 / 192 / 156 |
| Perfect slips: mid / model / edge | 9 / 4 / 0 | 9 / 4 / 0 |
| Alert legs (model 90%+, mid under 85c) | 388, hit 74.0% | 388, hit 73.97% |
| Outdoor NFL games scored / windy | 3,795 / 466 | 3,795 / 466 |
| Windy NO Over at K 17.5: hit / pooled table | 92.27% / 88.15% | 92.27% / 88.15% |
| Windy YES Over at K 17.5: hit / pooled table | 88.84% / 92.01% | 88.84% / 92.01% |
| MLB closing favourites at 58%+ | 62.4% of 4,868 | 62.37% of 4,868 |

Rounding the thresholds to four decimals changed none of these counts.

### 5.2 Labels: hit rate, calibration and Brier score

Tight tracked legs, Dec 8–25 (7,228 legs, 15 slates). "Hit − mid" is the calibration error of the mid; its standard error is clustered by date.

| Label | Legs | Dates | Hit | Mean mid | Mean model | Hit − mid (pp) | SE (pp) | Brier, mid | Brier, model |
|---|---|---|---|---|---|---|---|---|---|
| `AGREE` | 5,299 | 15 | 93.70% | 93.40% | 93.85% | +0.29 | 0.22 | 0.0585 | 0.0586 |
| `MODEL_ALERT` | 388 | 14 | 73.97% | 77.52% | 92.92% | −3.56 | 2.04 | 0.1850 | 0.2293 |
| `MODEL_HIGH` | 565 | 14 | 87.61% | 89.18% | 96.57% | −1.57 | 1.23 | 0.1058 | 0.1153 |
| `MODEL_LOW` | 976 | 14 | 94.06% | 94.29% | 83.41% | −0.24 | 0.61 | 0.0553 | 0.0691 |

At a mid of 90c or more:

| Label | Legs | Hit | Mean mid | Hit − mid (pp) | SE (pp) |
|---|---|---|---|---|---|
| `AGREE` | 4,864 | 93.87% | 93.81% | +0.06 | 0.22 |
| `MODEL_HIGH` | 276 | 93.84% | 91.59% | +2.26 | 1.28 |
| `MODEL_LOW` | 976 | 94.06% | 94.29% | −0.24 | 0.61 |

Reading:

- Where model and market disagree, the mid has the lower Brier score in every row. The model is 19 pp too high on alert legs and 11 pp too low on model-low legs.
- Alert legs hit 3.6 pp under their mid, 1.7 standard errors. CLA-204 already showed that shading them below the mid adds nothing walk-forward (Brier change −0.00006 ± 0.00019).
- `MODEL_HIGH` is 1.6 pp under the mid over all bands and 2.3 pp over it at 90c+. A label whose sign depends on the band is not a rule.
- **Every non-`AGREE` leg in this panel is NCAAB.** The NBA and NHL rows (2,941 legs) are all `AGREE`: the production `cal_p` sits within 5 pp of the mid on every one.

Forward day, Dec 26 (1,238 tight legs, NBA and NHL; one date, so the errors shown are binomial):

| Cut | Legs | Hit | Mean mid | Mean model | Hit − mid (pp) | SE (pp) | Brier, mid | Brier, model |
|---|---|---|---|---|---|---|---|---|
| `AGREE`, all | 1,236 | 84.22% | 82.80% | 83.53% | +1.43 | 1.07 | 0.1270 | 0.1266 |
| `AGREE`, mid 90c+ | 330 | 94.55% | 93.10% | 93.64% | +1.45 | 1.40 | 0.0517 | 0.0513 |
| `NO_PROP`, mid 90c+ | 263 | 95.06% | 93.27% | 93.85% | +1.79 | 1.54 | 0.0475 | 0.0471 |
| `STD_YES`, mid 90c+ | 67 | 92.54% | 92.43% | 92.81% | +0.10 | 3.23 | 0.0680 | 0.0677 |
| `MODEL_HIGH` | 2 | 0 of 2 | 62.3% | 67.4% | — | — | — | — |
| `MODEL_ALERT` | 0 | — | — | — | — | — | — | — |

Dec 26 offers no test of the alert label: it never fired. The mid was calibrated within about one standard error.

By class at a mid of 90c or more, Dec 8–25:

| Class | Legs | Hit | Mean mid | Hit − mid (pp) | SE (pp) |
|---|---|---|---|---|---|
| `LINE_no` | 2,349 | 94.72% | 94.64% | +0.09 | 0.59 |
| `LINE_yes` | 1,087 | 94.02% | 93.60% | +0.42 | 0.85 |
| `NO_PROP` | 2,096 | 93.56% | 93.30% | +0.26 | 0.64 |
| `YES_PROP` | 584 | 91.61% | 92.49% | −0.88 | 0.60 |

YES player props are the only class under their mid (1.5 standard errors). That agrees in sign with the protected-floor shortfall earlier briefs measured and is not new.

### 5.3 The 16-leg slip: 15 slates

One slip per rule per slate. "Expected" is the sum of the slip's mids. "Π ask" is the product of the slip's posted asks.

| Slate | Games | Cap used | Mid rule | Model rule | Edge rule | Expected, mid rule | Expected, edge rule | Π ask, mid rule | Π ask, edge rule |
|---|---|---|---|---|---|---|---|---|---|
| Dec 08 | 54 | 1 | 16 | 13 | 12 | 15.67 | 12.79 | 0.809 | 0.031 |
| Dec 09 | 41 | 1 | 16 | 15 | 12 | 15.64 | 12.14 | 0.818 | 0.012 |
| Dec 10 | 40 | 1 | 15 | 16 | 14 | 15.66 | 13.13 | 0.818 | 0.045 |
| Dec 11 | 20 | 1 | 16 | 14 | 12 | 15.56 | 13.22 | 0.746 | 0.049 |
| Dec 12 | 109 | 1 | 16 | 14 | 9 | 15.76 | 11.63 | 0.852 | 0.007 |
| Dec 13 | 33 | 1 | 16 | 15 | 9 | 15.71 | 11.91 | 0.852 | 0.009 |
| Dec 14 | 7 | none | no slip (`SHORT_SLATE`: 16 legs in 7 games) | | | | | | |
| Dec 16 | 60 | 1 | 16 | 14 | 12 | 15.71 | 12.06 | 0.852 | 0.012 |
| Dec 17 | 26 | 1 | 16 | 16 | 11 | 15.62 | 13.46 | 0.785 | 0.067 |
| Dec 18 | 44 | 1 | 15 | 15 | 12 | 15.69 | 12.15 | 0.843 | 0.013 |
| Dec 19 | 27 | 1 | 16 | 16 | 12 | 15.56 | 13.15 | 0.769 | 0.044 |
| Dec 21 | 49 | 1 | 16 | 16 | 14 | 15.68 | 12.34 | 0.834 | 0.015 |
| Dec 22 | 77 | 1 | 15 | 13 | 13 | 15.76 | 11.30 | 0.852 | 0.004 |
| Dec 23 | 24 | 1 | 15 | 15 | 14 | 15.66 | 13.36 | 0.818 | 0.060 |
| **Dec 25** (new) | 5 | 4 | 16 | 16 | 15 | 15.54 | 14.54 | 0.709 | 0.241 |
| **Dec 26** (new, forward) | 19 | 1 | 15 | 15 | 16 | 15.46 | 14.40 | 0.680 | 0.214 |

Totals over 15 slates, 240 legs per rule:

| Rule | Hits | Hit rate | Perfect slips | Mean mid of chosen legs | Mean model | Brier, mid | Brier, model |
|---|---|---|---|---|---|---|---|
| Mid | 235 | 97.9% | 10 | 97.8% | 95.5% | 0.0205 | 0.0239 |
| Model | 223 | 92.9% | 5 | 93.4% | 98.3% | 0.0635 | 0.0692 |
| Edge (model − ask, model 90%+) | 187 | 77.9% | 1 | 79.8% | 92.6% | 0.1568 | 0.1919 |

Paired by slate:

| Contrast | Mean (hits per slip) | SD | t (15 slates) |
|---|---|---|---|
| Mid − edge | +3.20 | 2.24 | 5.53 |
| Mid − model | +0.80 | 1.15 | 2.70 |
| Mid − its own expectation | +0.03 | 0.50 | 0.20 |
| Edge − its own expectation (by mid) | −0.30 | 1.54 | −0.76 |

Reading:

- Each rule lands on what its mids said: 235 against 234.6 for the mid rule, 187 against 191.5 for the edge rule. The ranking rule chooses the price level; the price then tells the truth.
- The cap ladder added Dec 25, a five-game slate where one leg per game cannot make 16. It filled at four legs per game and went 16 of 16.
- Dec 26 is the only slate dated after CLA-204's sample. The edge slip won it 16 to 15. The mid slip's miss was a 98c NO (`KXNBAREB-26DEC26PORWAS-PORJMORANT1-8`). At a 97.5c mid such a miss is expected about once in 40 legs.
- Dollar reference only: $10 per slip priced at the product of posted Kalshi asks returns $125.06 on $150 staked for the mid rule and $46.79 on $150 for the edge rule. Both lose. A Dabble slip pays on its own schedule, not on this product, so this is a pricing reference and not a Dabble result. The mid rule is an accuracy result, not a profit result.

### 5.4 Placed legs and the ticket audit

Placed legs, Dec 1–25, one row per leg per slate (4,626 legs). The ledger has no bid, so labels use the ask.

| Label (by ask) | Legs | Dates | Hit | Mean ask | Hit − ask (pp) | SE (pp) |
|---|---|---|---|---|---|---|
| `AGREE` | 3,724 | 15 | 86.92% | 87.57% | −0.65 | 0.65 |
| `MODEL_ALERT` | 13 | 4 | 92.31% | 81.00% | +11.31 | 7.33 |
| `MODEL_HIGH` | 171 | 7 | 71.35% | 74.64% | −3.30 | 6.13 |
| `MODEL_LOW` | 249 | 8 | 89.56% | 90.45% | −0.89 | 1.53 |
| `NO_MODEL` | 469 | 5 | 84.22% | 83.82% | +0.40 | 0.79 |

At an ask of 90c or more:

| Label (by ask) | Legs | Hit | Mean ask | Hit − ask (pp) | SE (pp) |
|---|---|---|---|---|---|
| `AGREE` | 1,694 | 91.38% | 92.74% | −1.36 | 0.57 |
| `MODEL_HIGH` | 13 | 69.23% | 91.38% | −22.15 | 14.05 |
| `MODEL_LOW` | 163 | 93.25% | 92.86% | +0.39 | 0.86 |
| `NO_MODEL` | 173 | 94.22% | 92.71% | +1.51 | 1.40 |

- Placed `AGREE` legs at 90c+ hit 1.4 pp under the ask (z = −2.4), in both halves (−0.5 pp before Dec 14, −1.7 pp after). This is the known ask-above-mid gap, not a finding about labels.
- `MODEL_HIGH` at 90c+ is 9 of 13, with 12 of the 13 on three dates before Dec 14. Too few to act on, and in the direction the price anchor already covers.
- On placed legs the labels do occur outside NCAAB (model-high: 52 NBA, 27 NHL, 5 NFL, 87 NCAAB), because early-December model probabilities sat further from the price.

Ticket audit replay. 177 placed tickets had every leg graded (16 dates; 6,445 ticket-legs; 2 to 150 legs per ticket, median 34). "Excess" is misses minus the misses the asks implied, per leg.

| Group | Tickets | Dates | Ticket-legs | Expected misses at ask | Actual misses | Excess per leg (pp) | SE (pp) |
|---|---|---|---|---|---|---|---|
| All | 177 | 16 | 6,445 | 855.2 | 939 | +1.30 | 0.71 |
| Flagged (an alert or model-high leg) | 71 | 6 | 2,264 | 352.6 | 376 | +1.03 | 1.08 |
| Clean | 106 | 15 | 4,181 | 502.6 | 563 | +1.45 | 0.71 |
| Holding a standard YES prop | 134 | 13 | 4,898 | — | — | +1.16 | 0.72 |
| No standard YES prop | 43 | 8 | 1,547 | — | — | +1.75 | 1.07 |

| Half | Flagged: expected / actual | Clean: expected / actual |
|---|---|---|
| Dec 1–13 | 265.1 / 297 (54 tickets) | 145.4 / 149 (38 tickets) |
| Dec 14–25 | 87.5 / 79 (17 tickets) | 357.1 / 414 (68 tickets) |

- Flagged tickets were no worse than clean ones, and the contrast changes sign between halves. The label is not a ticket veto.
- All tickets together missed 1.3 pp per leg more than their asks implied. Under independence at the asks, 6.5 of the 177 tickets should have had every leg hit; one did. Tickets share legs, so 177 is not 177 independent results.
- Compliance counters over the replay: 1,352 ticket-legs were standard YES player props and 1,041 were in an excluded sport. Both would be blocked today. They are reported so the audit's counters are tested on real violations.

### 5.5 NFL wind tables

Walk-forward, 2006–2026, tables from earlier seasons only. Windy games: 466. Brier change is wind table minus pooled table on the windy legs; the standard error is clustered by game.

| Side | K | Hit | Pooled table | Wind table | Brier change | SE |
|---|---|---|---|---|---|---|
| NO Over | 10.5 | 83.48% | 76.00% | 80.63% | −0.00423 | 0.00164 |
| NO Over | 14.5 | 88.84% | 83.66% | 85.40% | −0.00124 | 0.00057 |
| NO Over | 17.5 | 92.27% | 88.15% | 90.19% | −0.00108 | 0.00054 |
| NO Over | 21.5 | 95.28% | 92.46% | 93.53% | −0.00043 | 0.00022 |
| YES Over | 10.5 | 74.25% | 78.96% | 73.42% | −0.00157 | 0.00224 |
| YES Over | 14.5 | 82.62% | 87.47% | 83.40% | −0.00176 | 0.00141 |
| YES Over | 17.5 | 88.84% | 92.01% | 88.72% | −0.00074 | 0.00095 |
| YES Over | 21.5 | 93.99% | 95.97% | 93.67% | −0.00019 | 0.00049 |

By era at K 17.5:

| Era | Windy games | NO Over: hit / pooled / wind | YES Over: hit / pooled / wind |
|---|---|---|---|
| 2006–2015 | 262 | 92.75% / 87.87% / 89.57% | 88.55% / 92.17% / 88.55% |
| 2016–2026 | 204 | 91.67% / 88.51% / 91.00% | 89.22% / 91.80% / 88.95% |

The wind split improves the Brier score on NO Over ceilings at every rung and in both eras, and the YES Over floor shortfall of about 3 pp repeats in both eras. This is CLA-086's result reproduced a third time. Two limits keep it in shadow: the wind is observed at kickoff, not forecast, and the 2026 file records wind for 44 of 161 outdoor games, none at 15+ mph. No forecast feed was found on disk in this session, so stage C2 ran on fixtures only.

### 5.6 Claims ledger and the newly saved pages

Fifteen linked pages were saved on Dec 27 at 06:32, after CLA-204 finished. A helper read all 29 saved pages and classified them; page text was treated as data only.

| Group | Pages | What they are |
|---|---|---|
| New, stub or blocked | 5 | bonbagayfootball (HTTP 503), a Colab sign-in page, a paused Vercel app, the equity-nine landing page (825 bytes), a Kaggle 404 |
| New, out of scope | 5 | a soccer closing-line kit, an arXiv paper on language-model forecasters, a Bloomberg feature on Polymarket insiders, a Polymarket profile, a Polygonscan page |
| New, in scope, no leg claim | 5 | FiveThirtyEight's MLB Elo method (archive copy), two MLB player-Elo repositories, the C-ARC college basketball rating paper and its leaderboard |
| Read by CLA-204 or owned by a sibling | 14 | unchanged |

None of the new pages states a win rate, a leg-level result or a rule that bears on an 85%+ or 90%+ leg. The only "rate at confidence over N picks" claim on disk is still baseballpredictions.net.

The one new test this allowed: the MLB Elo page prices home field at 24 Elo points. On 10,453 MLB games the home side won 53.43% against a closing home probability of 53.31%, a residual of +0.12 ± 0.47 pp (33 month clusters). Home field is in the close. Rest and travel were not tested; the game table has no rest-day field.

Claim check on the real claim:

| Claim | Sport | Threshold | Claimed | N | Market baseline | Baseline games | z | Verdict |
|---|---|---|---|---|---|---|---|---|
| C7, baseballpredictions.net | MLB | 58%+ | 62.1% | 5,986 | 62.37% | 4,868 | −0.29 | `MARKET_EQUIVALENT` |

Market baseline, selected rows (closing favourites at the threshold or above):

| Sport | Threshold | Games | Favourite won | Mean closing probability |
|---|---|---|---|---|
| MLB | 58%+ | 4,868 | 62.37% | 63.35% |
| MLB | 70%+ | 429 | 71.56% | 72.18% |
| NCAAB | 58%+ | 1,654 | 80.05% | 79.70% |
| NCAAB | 70%+ | 1,163 | 87.88% | 86.54% |
| NCAAB | 90%+ | 518 | 97.88% | 94.91% |
| NCAAF | 58%+ | 245 | 76.33% | 73.97% |
| NHL | 58%+ | 79 | 72.15% | 64.40% |

The NCAAB 90%+ row (favourites won 3 pp more often than the closing probability) is a by-product, not a result. The closing probability comes from the CLA-113 table's de-vig, and a proportional de-vig is known to understate heavy favourites; I did not check which method that table used. NCAAB is research-only in any case. NBA and NFL have no moneyline baseline in these tables, so a claim about either returns `NO_BASELINE`.

The full ledger (12 claims, C1–C12, with source file, test, result, verdict and action) is `claims_ledger.jsonl`.

### 5.7 Forward seed for December 27 (ungraded)

Built from candidate quotes captured between 6:08 and 9:05 AM PT, before the first tip at 12:00 PM PT. No result for this slate was opened. Nothing was placed from it.

| Item | Value |
|---|---|
| Candidate legs | 1,310 (NBA 1,201; NHL 109; 19 games) |
| Tight quotes | 1,308 |
| Labels | `AGREE` 1,305; `MODEL_HIGH` 3 (NHL NO points legs at asks of 57c, 75c and 76c); `NO_TIGHT_QUOTE` 2; `MODEL_ALERT` 0 |
| Class | `NO_PROP` 861; `STD_YES` 449, all flagged `NEEDS_PROT_TWIN` |
| Legs at a mid of 90c+ | 296 (203 `NO_PROP`, 93 `STD_YES`) |
| Shadow slip by mid | 16 legs, 16 games, 16 players, cap 1; 12 NBA and 4 NHL; 13 `NO_PROP` and 3 `STD_YES`; mean mid 95.97%, lowest 93.5% |
| Slip expectation by mids | 0.645 misses; 51.7% chance of 16 of 16 if legs were independent |
| Edge-ranked slip, for comparison | mean mid 89.94%; 1.61 expected misses; 18.3% chance of 16 of 16; no leg in common with the mid slip |

The slip is in `slip16_2026-12-27.json` and the 1,310 rows in `shadow_legs_2026-12-27.jsonl`, with `result` null. Grading them is the first forward test of this prototype: record hits for both slips and add the slate to the table in 5.3.

The shadow slip is a comparison object. It is not a Kalshi ticket: it is mostly player NO ceilings, which the standing construction rule keeps off Kalshi parlays, and its three YES props are standard markets that would need their `*PROT` twins.

---

## 6. Shadow-output schemas

### 6.1 Leg row — `cla294.linked_claims.leg.v1`

One JSON object per leg per evaluation. Proposed live path: `research/claude_architect/shadow/cla294_linked_claims_legs_<slate>.jsonl` (not created).

| Field | Type | Meaning |
|---|---|---|
| `schema`, `shadow_only`, `stake_usd` | string, true, 0 | Constant. Stake is always $0 |
| `slate_date` | string | Slate date |
| `ts_eval` | ISO-8601 | When the row's quote was taken; must precede `tip_ts` |
| `sport` | enum of six | `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb` |
| `event_id`, `ticker`, `side`, `leg_id` | string | `leg_id` is `ticker:side` |
| `player`, `market` | string or null | Player and market type |
| `leg_class` | string | `PROT_YES`, `STD_YES`, `YES_PROP`, `NO_PROP`, `LINE_yes`, `LINE_no` |
| `is_prot` | boolean or null | Ticker family contains `PROT` |
| `bid`, `ask`, `mid`, `width_c`, `tight_quote` | number, boolean | Section 4.1 |
| `quote_ts`, `tip_ts` | ISO-8601 | Quote time and game start |
| `cal_p` | number or null | Production calibrated probability |
| `gap_model_mid` | number or null | `cal_p − mid` |
| `alert_label` | string | `AGREE`, `MODEL_HIGH`, `MODEL_LOW`, `MODEL_ALERT`, `NO_MODEL`, `NO_TIGHT_QUOTE` |
| `p_shadow`, `p_shadow_src` | number or null, `"mid"` | The leg probability this prototype reports |
| `rank_mid`, `rank_model`, `rank_edge` | integer or null | Position in the slate's sorted pool |
| `in_top16_mid`, `in_top16_model`, `in_top16_edge` | boolean | Slip membership |
| `slip_cap_mid`, `slip_status_mid` | integer or null, string | Cap that filled the mid slip; `OK` or `SHORT_SLATE` |
| `NEEDS_PROT_TWIN`, `LIVE_EXCLUDED_SPORT` | boolean | Section 4.1 |
| `nfl_wind15`, `wind_mph_forecast`, `wind_forecast_ts`, `wind_source` | 0/1/null, number, string, string | Forecast and its provenance |
| `tail_K`, `p_tail_pooled`, `p_tail_wind`, `wind_flag` | number or null, string or null | Section 4.3 |
| `consumers` | object | `{parlay_builder: "log_only", dabble16: "log_only", prebet_audit: "label_only"}` |
| `result`, `graded_ts` | 0/1/null, ISO-8601 or null | Filled by the post-mortem |

### 6.2 Slip row — `cla294.linked_claims.slip16.v1`

`slate_date`, `rule` (`mid`), `n` (16), `cap_used`, `status`, `p_all_mid`, `exp_miss_mid`, `n_needs_prot_twin`, `ts_eval_max`, `legs` (16 objects: `leg_id`, `sport`, `player`, `market`, `leg_class`, `ask`, `mid`, `rank_mid`), `stake_usd` 0. When the slate is short no slip row is written.

### 6.3 Ticket row — `cla294.linked_claims.ticket.v1`

`ticket_id`, `tag`, `slate_date`, `n_legs`, `n_alert`, `n_model_high`, `n_model_low`, `n_no_model`, `n_std_yes`, `n_prot_yes`, `n_excluded_sport`, `min_ask`, `exp_miss_ask`, `p_all_ask`, `misses` (null before grading), `flagged`.

### 6.4 Wind state — `cla294.linked_claims.wind_state.v1`

`asof_season`, `wind_cut_mph` (15), `min_games` (200), `n_pooled`, `n_windy`, `n_calm`, `last_train_season`, `res_pooled`, `res_windy`, `res_calm` (sorted residual arrays).

### 6.5 Claim row — `cla294.linked_claims.claim.v1`

`claim_id`, `source_file`, `source`, `sport`, `family`, `statement`, `claimed` (`rate`, `thr`, `n` or null), `test` (`stage`, `input`, `metric`), `result`, `verdict`, `action`, `first_tested`, `retested`.

---

## 7. How each consumer reads the output

| Consumer | Reads | Does | Must not do |
|---|---|---|---|
| Kalshi parlay builder | leg rows | Logs `p_shadow`, `alert_label` and ranks beside its own choice. Treats `NEEDS_PROT_TWIN` as "swap for the `*PROT` twin or drop" and `LIVE_EXCLUDED_SPORT` as "drop". Keeps Protected Picks on for every ticket | Re-price a leg from this file; place a standard YES player prop; move to a tighter rung on the same player when a safer rung is capped (the picker switches player instead) |
| Dabble 16-leg builder | slip row | Compares its own 16 against the mid slip and logs the overlap. Uses the slip only when `status` is `OK` and `n` is 16 | Emit a slip of any other length; rank by `cal_p − ask` |
| Pre-bet audit | ticket row, leg rows | Prints the counters. Fails a ticket when `n_std_yes > 0` or `n_excluded_sport > 0`. Shows `n_alert` and `n_model_high` as information | Block a ticket because of an alert or model-high leg (section 5.4 found no support) |
| Post-mortem | leg rows | Fills `result` and `graded_ts`; reruns the scorecards in `summaries.md` by label and class; adds each new slate to the slip table | Count a cashed-out ticket as a win; use closing-line figures from the biased pipeline CLA-098 described |
| Claims intake | claim rows | Adds a row for any new external claim, runs stage D2 when it is a win-rate claim, and opens a test brief only on `ABOVE_MARKET_UNVERIFIED` or on a mechanism not already in the ledger | Open a brief on a section heading or a list of links |

Stakes in any of these files are in dollars and are always $0 in shadow.

---

## 8. Unit tests and fixtures

Fixture inputs are in `tests/`; every `*_expected` file is the output of the saved `jq` stage on its input.

| Fixture | Rows | What it exercises |
|---|---|---|
| `fx_wind_in.jsonl` → `fx_wind_expected.jsonl` | 11 | Windy floor (veto), windy ceiling at K 18 (prefer) and at K 14 (no flag), dome, calm, open roof at exactly 15 mph and K exactly 17.5 (prefer), a rung on the wrong side of the anchor (`NOT_TAIL`), a forecast stamped after evaluation, a missing forecast, a season with no state, 14.9 mph against the 2027 state |
| `fx_claims_in.jsonl` → `fx_claims_expected.jsonl` | 7 | The real claim (z −0.29, `MARKET_EQUIVALENT`), a high claim (z 3.36, `ABOVE_MARKET_UNVERIFIED`), a low claim (z −5.74, `BELOW_MARKET`), a missing N with the threshold written as `0.70`, a sport with no table, a baseline under 200 games, a threshold off the grid |
| `fx_a_in.jsonl` → `fx_a_expected.jsonl` | 24 | The three input shapes; width 5c and 6c; null bid; null model; gap +0.05, −0.05 and 0.0499; model 0.90 at mid 0.845; model 0.8999 at mid 0.84; mid exactly 0.85; NCAAB; a `PROT` ticker; a standard YES prop; a line market |
| `fx_b_in.jsonl` → `fx_b_expected.jsonl` | 89 | Four slates: 18 games (fills at cap 1, ties by row order), 5 games × 5 legs (fills at cap 4), 3 games × 3 legs (`SHORT_SLATE`), and a slate where two legs share a player (the second is skipped and the slip fills at cap 2) |
| `fx_b2_*`, `fx_b3_*` | 24; 18 → 1 slip | Schema rows and the slip object |
| `fx_c1_in.jsonl` → `fx_c_expected.jsonl`, `fx_c1_expected.jsonl` | 11 games → 48 legs, 2 states | Walk-forward legs and state rows on a small game set, including tables under 200 games (null) |
| `fx_d_in.jsonl` → `fx_d_expected.jsonl` | 12 → 16 | Baseline rows by sport and threshold |
| `fx_g_in.jsonl` → `fx_g_expected.jsonl` | 14 → 2 | One flagged ticket, one clean ticket with every leg hit, and three tickets that must be dropped (void or null-ask legs, null ticket id, null leg count) |

Worked examples from the wind fixture (as-of 2026 state):

| Leg | K | Wind | `p_tail_pooled` | `p_tail_wind` | Flag |
|---|---|---|---|---|---|
| YES Over 30.5, anchor 44.5, outdoors, forecast 18 mph | 14 | 1 | 0.8621 | 0.8173 | `WIND_VETO_YES_OVER` |
| NO Over 62.5, anchor 44.5, outdoors, forecast 18 mph | 18 | 1 | 0.8939 | 0.9167 | `WIND_PREFER_NO_OVER` |
| NO Over 58.5, anchor 44.5, outdoors, forecast 18 mph | 14 | 1 | 0.8375 | 0.8655 | none |
| NO Over 62.5, anchor 44.5, dome | 18 | null | 0.8939 | null | none (`INDOOR`) |
| YES Over 30.5, forecast stamped after evaluation | 14 | null | 0.8621 | null | none (`FORECAST_NOT_BEFORE_EVAL`) |

The Python port is 646 lines of standard library only, with one subcommand per stage. The test file has 32 tests: parity with every fixture above (numbers to 1e-9), the threshold boundaries, a check that the module imports nothing outside the standard library, and the golden values of section 5.1 on the real files (skipped when a file is absent). Neither file has been run. When Python is allowed:

```
python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-294_scripts/test_cla294_linked_claims_shadow.py
```

What was checked after the stage files were saved:

- Stages A and G were re-run from their saved text on the real inputs; the outputs were byte-identical to `a_labels_bt.jsonl` and `g_ticket_audit_replay.jsonl`. Stages C2 and D2 were re-run on their fixtures. Stages B, B2, B3, C, C1 and D were re-run on fixtures only; their saved text is the text that produced the real outputs.
- The desk-check of the port against the `jq` found one real defect, in the `jq`, and it is fixed. Stage D2 first keyed the baseline on the threshold's text, and this `jq` keeps a number's literal text, so a claim written with `0.70` missed the baseline row `0.7` and came back `NO_BASELINE`. Both versions now key on round(threshold × 1000). The fixture claim with `0.70` returns `NO_SAMPLE_SIZE` with its baseline, as it should.
- Three corner cases where the port is stricter than the `jq`, none of which occurs in the data: a non-string game id anywhere in the pool raises an error; building a slip object from an empty selection raises; an ask or mid of exactly zero raises.
- I read the port's label, class, rounding and slip-picker functions against stages A and B and found no difference.

---

## 9. Promotion criteria

Nothing in this brief is proposed for a live parlay, a Dabble slip or live model code. Each item below states what would have to be true before it is put to Blaine. Every bar is a forward test on slates after the item was written down, with the standing rule of a forward t-statistic of 3.0 or more and one untouched holdout.

| Item | Status | Bar |
|---|---|---|
| Rank by mid | Already policy | No bar. Stop reporting after 30 further slates if the mid and model rankings no longer differ |
| Mid ranking in place of a model ranking, wherever a builder still ranks by model probability | Shadow | Paired difference in hits per 16-leg slip with t ≥ 3.0 on forward slates only (Dec 26 onward; one so far, and it was a tie at 15). At the 15-slate effect size (0.8 hits, SD 1.15) that needs about 19 forward slates. Same sign in both halves |
| `alert_label` as a probability change | Not a candidate | Revisit only if alert legs with a tight quote hit 3+ pp under their mid on 500+ new legs over 15+ slates and in both halves. At the observed rate (all NCAAB, about 28 a slate) that is 18 NCAAB slates; on NBA and NHL the label has not fired in 4,179 legs |
| Label as a ticket veto | Rejected here | Reopen only if 150+ flagged tickets over 15+ dates miss 2+ pp per leg more than clean tickets, date-clustered z ≥ 3, same sign in both halves |
| Cap ladder for a short slate | Shadow | 20 forward slates that needed a cap above 1, with slip hits within one standard error of the sum of mids. One so far (Dec 25) |
| Wind flags | Owned by CLA-086 | Unchanged from CLA-204 section 7.4. First requirement is a forecast feed stamped at least 3 hours before kickoff; this prototype provides the hook (`stage_c2_wind_fields.jq`) |
| Claim check | Process tool | No probability bar. Adopt as the intake rule in section 7 if Blaine wants it |

If any item reaches its bar, the next step is a paper test on single contracts, then Blaine's decision. Any eventual use is a leg swap inside an existing ticket at the same dollar stake, with Protected Picks on.

---

## 10. Multiple-testing ledger

Counted in `multiple_testing_ledger.jsonl`: 8 families, 62 cells, 0 promotions.

| Family | Cells | New or replication | Nominally significant |
|---|---|---|---|
| Label scorecard, Dec 8–25 | 12 | Replication of CLA-204 | 0 |
| Label scorecard, Dec 26 | 5 | New forward day | 0 |
| Slip rules | 6 | 13 slates replicate; 2 new | 1 (mid over edge, already policy) |
| Placed legs by ask label | 17 | New cut | 1 (ask 90c+ legs under the ask; known) |
| Ticket contrasts | 8 | New | 0 |
| NFL wind | 12 | Replication | 4 (NO Over rungs; CLA-086's rule) |
| MLB home residual | 1 | New | 0 |
| Claim against market | 1 | Replication as a function | 0 |

With 62 cells, three nominal hits at the 5% level are expected by chance. The six seen are all restatements of results earlier briefs had already recorded.

---

## 11. Limitations

- **Not independent of CLA-204.** Thirteen of the 15 slates are the ones it used. The new evidence is two slates and the placed-ticket replay.
- **One month, three sports.** Leg panels cover December 2026 in NBA, NHL and NCAAB. NFL enters through game tables only; there are no NCAAF or MLB legs.
- **The mid slip is an accuracy object.** It picks 96c to 99c legs and hits at its price. Priced at the product of asks it returned $125.06 on $150.
- **Player cap untested on Dec 8–25.** That extract carries no ticker or player, so only the game cap applied there. The player cap ran on Dec 26 and Dec 27.
- **Tie order.** Ties in the sort key fall back to input row order. That reproduces CLA-204 but is arbitrary; a live caller must sort by `leg_id` first.
- **Quote timing.** Dec 26 uses the last pre-game quote of each leg. The Dec 8–25 extract's quote timing is whatever CLA-183 used; I did not re-derive it. Bid is rebuilt from ask and mid.
- **Placed-ledger labels use the ask**, because that ledger has no bid. They are not the same labels as on the tracked panel.
- **Tickets share legs.** Errors are clustered by date, which helps, but six dates carry all 71 flagged tickets.
- **Wind is observed, not forecast**, and mostly missing for 2026. Stage C2 has run on fixtures only.
- **Market baseline errors are binomial**, not clustered, and the closing probabilities carry the CLA-113 table's de-vig.
- **Pages.** The 15 new pages were classified from saved text by a helper; five are stubs. Some source addresses were inferred from page links. Landing pages may not reflect the articles behind them.
- **Python not executed.** The port and its tests are desk-checked only. The `jq` stages are the reference.
- **Thresholds chosen earlier and reused**: 5c width, 85c and 90%, 5 pp gap, 15 mph, K 17.5, 200 games. None was tuned in this brief.

---

## 12. Files

All under `research/claude_architect/reports/CLA-294_scripts/`.

| File | Rows | Contents |
|---|---|---|
| `stage_*.jq` | — | The ten stage programs, each as run |
| `summaries.md` | — | Scoring programs and their printed outputs |
| `a_labels_bt.jsonl`, `b_ranked_bt.jsonl` | 8,493 each | Labelled and ranked tracked legs, Dec 8–26, with results |
| `a_labels_2026-12-27.jsonl`, `b_ranked_2026-12-27.jsonl`, `shadow_legs_2026-12-27.jsonl` | 1,310 each | Dec 27 candidates: labels, ranks, schema rows. Ungraded |
| `slip16_2026-12-27.json` | 1 | The Dec 27 shadow slip by mid |
| `c_wind_wf.jsonl` | 30,360 | Walk-forward NFL tail legs with pooled and wind-table probabilities and flags |
| `c_wind_state.jsonl` | 2 | Wind state as of the 2026 and 2027 seasons |
| `d_market_baseline.jsonl` | 34 | Closing-favourite win rates by sport and threshold |
| `g_ticket_audit_replay.jsonl` | 177 | Ticket audit rows for fully graded placed tickets |
| `claims_ledger.jsonl` | 12 | Claims C1–C12 |
| `multiple_testing_ledger.jsonl` | 9 | Eight families and a total |
| `cla294_linked_claims_shadow.py`, `test_cla294_linked_claims_shadow.py` | — | Standard-library port and unit tests. Not executed |
| `tests/` | — | Fixture inputs and `jq` expected outputs |
| `README.md` | — | Stage order, field definitions, how to run |

No production file is cited by line number in this report.
