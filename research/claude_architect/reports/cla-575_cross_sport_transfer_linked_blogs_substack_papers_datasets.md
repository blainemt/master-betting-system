# CLA-575 — Cross-Sport Transfer: Linked blogs / Substack / papers / datasets

**Worker:** Claude Architect, Worker 7 · **Written:** Mon Dec 28, 2026, 02:39–03:05 AM PT · **Mode:** research, spec and shadow prototype only
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No database of any kind was opened. No production code was edited. No order or RFQ was sent. Nothing was committed or pushed. The Dec 27+ holdout stayed sealed: every row used is dated Dec 26, 2026 or earlier.
**Tools:** `python3` needed approval in this runner, so every number below came from inline `jq` over sibling extracts. The Python port beside this report has **not** been executed.
**Artifacts:** `research/claude_architect/reports/CLA-575_scripts/` (README with programs and golden values, 8 tables, 1 shadow output, claims ledger, multiple-testing ledger, jq stage, unexecuted Python port).

---

## 0. Bottom line

1. **The catalog heading is a list of 100 URLs, not a hypothesis.** CLA-204 turned the in-scope pages into 12 testable claims and CLA-294 built a prototype for them. This brief takes the **eight claims that can move between sports** and tests each one in all six sports. Results are in one verdict grid (§2).
2. **No claim produces a new way to pick legs in any sport. Promotions: 0. Tests counted: 141.**
3. **"The price is the probability" holds in every sport we can test.** On tight tracked legs at 85c+, the Kalshi mid is calibrated within one standard error in NBA, NCAAB and NHL. The worst band is NHL 90–95c at +2.35 ± 1.88 pp, which is in our favour. The model loses to the mid on Brier score in NCAAB (+0.0037 to +0.0146 per band) and ties it in NBA and NHL. On placed legs at the ask, the only shortfalls below the price are in the **80–85c band**: NCAAB −8.5 ± 2.6 pp and NFL −5.0 ± 2.1 pp. The NFL loss comes from rushing NO ceilings and from `*PROT` legs under 96c. Both are already blocked by existing rules (CLA-321, CLA-559).
4. **Ranking by "model edge" loses legs wherever the model disagrees with the market.** In NCAAB it loses 1.77 hits per 8-leg slip versus ranking by mid (t 6.9, 13 slates; 12 perfect slips by mid against 1 by edge). In NHL it loses 0.71 per 4-leg slip (t 2.0). In NBA it ties, because production `cal_p` sits on the mid there. The rule stays as it is: **rank by mid.**
5. **"Due" (gambler's-fallacy) claims fail in all six sports.** The test asks whether teams on a run of unders against the close go over next game. The slope of the next residual on the last-3 mean residual is about zero in every market-lined sport: MLB +0.017 (z 0.7), NBA +0.09 (z 0.6), NCAAB +0.03 (z 0.5), NFL −0.036 (z −0.9). Where anything shows up, it is **momentum, not dueness**: NCAAF +0.48 (z 3.9, but only 92 games) and NHL +0.085 (z 2.35, measured against a league-mean line, not a market). Player streaks give the same answer. MLB strikeout rungs that went cold against a Poisson baseline kept missing (YES −11.0 pp, NO −6.2 pp), and NHL points NO legs on a hot streak matched the mid exactly (−0.04 pp, n 717).
6. **Home field is priced in every sport with a closing line.** Home result minus the close: NFL +0.03 ± 0.19 points (4,399 games, both eras inside 1 SE), NBA −0.10 ± 0.77, NCAAB −0.07 ± 0.29 (non-neutral), NCAAF −0.91 ± 1.22, MLB +0.12 ± 0.47 pp on the moneyline.
7. **"Track record" claims need a market-favourite benchmark for each sport.** The table is in §5.6. A tout's "X% at Y% confidence" is only evidence if it beats the closing favourite's win rate in the same band and sport.
8. **Two new shadow leads, neither promotable:** S575-1 (NCAAF total momentum, 92 games) and S575-2 (NHL cold-pair NO Over tail, measured against a non-market line). Both have exact test plans in §7.
9. **What to implement:** one audit card per leg, `cla575.xsport_claim_card.v1`, plus a per-sport ledger of claim verdicts, `cla575.xsport_claim.v1`. These make every future external claim go through the same baseline check in each sport before anyone spends compute on it (§6). The card is log-only. It ran on the Dec 26 slate (1,238 cards).

---

## 1. What the "idea" is, and which parts can transfer

The catalog section (`research/discovery/reddit_alpha/catalog.md`, the last heading, about 100 URLs) mixes blogs, Substack posts, one arXiv paper and two Kaggle datasets. The in-scope pages were read and graded in CLA-204 and CLA-294 (`CLA-294_scripts/claims_ledger.jsonl`, C1–C12). Per CLA-294, the 15 pages saved after CLA-204 hold no leg-level claim, so I did not re-read them.

The claims in that ledger that can move between sports:

| ID | Source page (CLA-294 ledger) | Claim | Transferable mechanism |
|---|---|---|---|
| C1 | picks-chat | A big model-versus-market gap is an alert, not a discount | Model-minus-mid gap label in any sport with a model |
| C2 | Lakeshore Edge | Parlay finders that rank by model edge pick losing legs | Rank rule for 85%+ legs in any sport |
| C3 | Signal & Noise ("can you beat Polymarket") | The market price is the best probability | Mid/ask calibration in the 85–90/90–95/95+ bands, by sport |
| C4 | Lakeshore Edge | The close beats the open | Open vs close accuracy, by sport |
| C5 | Lakeshore Edge | Wind kills NFL overs | Weather → tail totals (outdoor sports only) |
| C6/C9 | Lakeshore Edge, FiveThirtyEight MLB method | Home field is changing or worth a fixed constant | Home residual against the close, by sport |
| C7 | baseballpredictions.net | 62.1% at 58%+ confidence | Tout record against the market-favourite benchmark, by sport |
| C8 | thehomeruns.org | Players and teams are "due" after cold spells | Residual-streak reversal, team totals and player rungs |

C10/C11 (player rating systems, no leg claim) and C12 (the arXiv Polymarket insider paper, about markets outside our sports) do not transfer to leg selection.

---

## 2. Verdict grid (claims × sports)

Cells: **C** confirmed (already policy), **P** priced/null, **R** rejected, **I** inert (never fires), **L** audit label only, **U** untestable on disk, **—** no analog.

| Claim | NBA | NFL | NHL | NCAAB | NCAAF | MLB | Leg-selection impact |
|---|---|---|---|---|---|---|---|
| C1 model-gap alert | I (0 labels / 3,227) | U | I (0 / 496) | L (1,734 labels; model loses Brier) | U | U | None; keep as audit label |
| C2 edge ranking loses | tie (0.0) | U | C (−0.71/slip, t 2.0) | C (−1.77/slip, t 6.9) | U | U | Rank by mid (already policy) |
| C3 price = probability | C | C at 85c+ (80–85c −5.0) | C | C at mid (ask 80–85c −8.5) | thin (45) | C (game ML, CLA-558) | Mid stays the leg probability |
| C4 close beats open | C (totals) | U | C | C | null (small) | C | Re-price at latest quote |
| C5 wind | — | C (CLA-086) | — | — | U | see CLA-538 | No new rule |
| C6/C9 home field | P | P | U | P | P | P | No home adjustment |
| C7 track record | bench | bench | bench (n 79) | bench | bench | bench | Benchmark table (§5.6) |
| C8 dueness | R | R | R (momentum vs non-market) | R | R (momentum lead) | R (momentum vs baseline) | Never use streaks to pick "due" legs |

---

## 3. Data used, by sport

| Sport | Kalshi tracked legs (mid + model) | Placed contracts with ask | Game lines with result | Player streak panel |
|---|---|---|---|---|
| NBA | 3,587 (Dec 8–26) | 4,776 (Oct 21–Dec 25) | 344 games 2026-27 (open + close spread/total) | CLA-204 (NO ceilings) |
| NFL | none | 845 (Oct 29–Dec 25) | 4,399 games 2010–2026 (close spread/total) | 238 placed legs |
| NHL | 619 (Dec 8–26) | 1,322 (Oct 28–Dec 22) | 4,535 finals 2023–2026, **no close** | 1,314 tight-mid points legs |
| NCAAB | 4,287 (Dec 8–23) | 680 (Nov 3–Dec 21) | 2,233 games 2026-27 | none (no player legs) |
| NCAAF | none | 53 | 311 games 2026 | none |
| MLB | none | rows have no ask | 6,352 games 2023–Aug 2025 (+10,453 ML 2021–2025) | 30,514 K rungs vs Poisson baseline |

Source files and field conventions: `CLA-575_scripts/README.md`. All are sibling extracts. None came from a database.

---

## 4. Methods

- **Hit minus price.** For each cell: mean(y − p) in pp, SE clustered by date: sqrt(Σ_d (Σ_{i∈d}(y_i − p_i) − n_d·m)²)/N.
- **Brier difference.** Mean of (model − y)² − (mid − y)², date-clustered SE. Positive means the model is worse.
- **Rank replay.** Pool = tight tracked legs with mid ≥ 0.80. For each sport and date with at least k distinct games, take the top k legs by key, at most one per game (k = 8; NHL k = 4 because NHL slates are small). Keys: mid, model `c`, edge = c − ask. Paired by slate, t on the per-slate difference in hits.
- **Team streak (dueness).** For each game: residual r = final total − closing total. NHL has no close on disk, so its line is the running league mean of totals over prior games, rounded to the half goal, with a burn-in of 200 games. Each team keeps its last 10 residuals. Features: `oh/uh/oa/ua` = overs/unders in each team's last 3; `m3` = mean of those 6 residuals; σ = expanding SD of r over prior games (burn-in 100). **Team state is updated only after a whole date has been scored**, so a game never sees same-day results. States: cold = at least 5 of the 6 team-games under; hot = at least 5 of 6 over; mid otherwise. Tail legs: NO Over at L + 1.5σ (hit when r < 1.5σ), NO Under at L − 1.5σ. Slope of r on m3 with date-clustered sandwich SE.
- **Player streak.** `h5` = times the same side at the same rung hit in the player's last 5 games (CLA-564 `props_xs`). Cold = h5 ≤ 2, hot = 5, mid = 3–4. Compared with the anchor: tight mid for NHL, placed ask for NFL, a Poisson rate baseline for MLB (not a market).
- **Walk-forward status.** Every rule tested here has no fitted parameters: thresholds were fixed before the look, and features use only earlier dates. So the full sample is out of sample for the rule itself, but it is **not** a forward test in the promotion sense. The sealed Dec 27+ holdout is the forward test (§8).

---

## 5. Results

### 5.1 C3 — the price is the probability (Signal & Noise)

**Tracked tight legs, hit minus mid** (`t2_mid_bands_by_sport.jsonl`):

| Sport | Band | n | Dates | Mid | Model | Hit | Hit − mid (pp) | Brier model − mid | Non-AGREE labels |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 85–90 | 362 | 13 | .882 | .891 | .890 | +0.72 ± 0.80 | −0.0001 ± 0.0002 | 0 |
| NBA | 90–95 | 1,999 | 13 | .922 | .926 | .921 | −0.08 ± 0.52 | 0.0000 ± 0.0001 | 0 |
| NBA | 95+ | 700 | 13 | .961 | .966 | .961 | 0.00 ± 0.57 | 0.0000 ± 0.0001 | 0 |
| NCAAB | 80–85 | 193 | 14 | .826 | .933 | .829 | +0.34 ± 2.79 | **+0.0146 ± 0.0063** | 193 |
| NCAAB | 85–90 | 463 | 14 | .875 | .938 | .866 | −0.86 ± 1.40 | **+0.0091 ± 0.0024** | 289 |
| NCAAB | 90–95 | 1,840 | 13 | .922 | .899 | .919 | −0.29 ± 0.54 | **+0.0049 ± 0.0007** | 823 |
| NCAAB | 95+ | 1,596 | 14 | .968 | .940 | .975 | +0.75 ± 0.51 | **+0.0037 ± 0.0005** | 429 |
| NHL | 85–90 | 150 | 10 | .883 | .900 | .887 | +0.38 ± 1.27 | +0.0007 ± 0.0006 | 0 |
| NHL | 90–95 | 287 | 10 | .921 | .931 | .944 | +2.35 ± 1.88 | −0.0004 ± 0.0005 | 0 |
| NHL | 95+ | 24 | 7 | .956 | .960 | .958 | +0.23 ± 4.51 | −0.0001 ± 0.0002 | 0 |

(The NBA and NHL 80–85 bands each fall on a single date, n 166 and 35, and are not shown.)

**Placed contracts, hit minus ask** (`t1_ask_bands_by_sport.jsonl`):

| Sport | 80–85 | 85–90 | 90–95 | 95+ |
|---|---|---|---|---|
| NBA | −2.10 ± 1.85 (731) | +1.19 ± 0.69 (1,283) | −0.85 ± 0.79 (1,629) | 0.00 ± 0.61 (436) |
| NFL | **−5.02 ± 2.08 (165)** | −2.12 ± 3.63 (158) | −1.20 ± 2.59 (132) | +0.65 ± 1.28 (96) |
| NHL | +0.80 ± 3.62 (229) | +1.40 ± 1.31 (403) | +1.05 ± 1.15 (329) | −1.31 ± 2.09 (70) |
| NCAAB | **−8.49 ± 2.60 (68)** | −1.32 ± 2.24 (179) | −1.87 ± 1.04 (247) | +0.74 ± 3.79 (29) |
| NCAAF | — | +4.3 (15, 1 date) | −8.3 ± 5.0 (30, 3 dates) | — |
| MLB | no ask in extract | | | |

The NFL 80–90c loss comes from two series. `KXNFLRSHYDS` NO hit 63.0% at an 83.9c ask (n 27); this is the CLA-321 rushing-ceiling finding. `KXNFLRECYDSPROT` YES hit 64.3% at 83.7c (n 14); this is the CLA-559 finding that `*PROT` under 96c fails. Both rules already exist. NCAAB is excluded from live tickets.

**Transfer verdict.** The claim holds in every sport we can test. Calibration of 85%+ and 90%+ legs depends on the price, not the sport. NFL, NCAAF and MLB have no tracked mid panel; the ask panel stands in for NFL. MLB has only game-line calibration (CLA-558: close slope 0.93 ± 0.08 on 10,453 games).

### 5.2 C1 — the model-gap label

The label fires only in NCAAB: 1,734 of 4,092 tight 80c+ legs, against 0 of 3,227 in NBA and 0 of 496 in NHL. In NCAAB the model is worse than the mid in every band, and the gap is largest where the model is most confident (80–85c mid with a model at 93.3%: Brier +0.0146). This matches CLA-294 and CLA-555 (model overconfidence at 90%+ is NCAAB-only). For NFL, NCAAF and MLB there is no tracked production model with a Kalshi mid on disk, so the label cannot be tested there. **Keep it as an audit label. It must never discount a leg and never veto one.**

### 5.3 C2 — ranking rules by sport (`t3_rank_rules_by_sport.json`)

| Sport | k | Slates | Hits by mid | by model | by edge | Expected at mid | Perfect slips (mid/model/edge) | Mid − edge per slip | Mid − model |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| NBA | 8 | 7 | 53/56 | 53 | 53 | 54.6 | 4 / 4 / 5 | 0.00 (t 0) | 0.00 |
| NCAAB | 8 | 13 | **103/104** | 99 | **80** | 102.1 | 12 / 9 / 1 | **+1.77 (t 6.88)** | +0.31 (t 1.48) |
| NHL | 4 | 7 | 27/28 | 27 | 22 | 26.5 | 6 / 6 / 2 | +0.71 (t 1.99) | 0.00 |

Ranking by edge picks the legs where the model sits furthest above the ask, which are the legs the market prices lowest. Where the model is good (NBA), edge ranking is harmless noise. Where the model is overconfident (NCAAB), it is very costly. NHL sits in between. For Dabble's 16-leg slips this is the difference between a perfect slip being routine (NCAAB mid: 12 of 13 eight-leg slips perfect) and rare (edge: 1 of 13). **Rank by mid in every sport.** On Dec 26 alone, the 16 legs that only the edge rule picked all hit (shadow card, §6). That single date is why CLA-294 required paired-slate evidence rather than one-day results.

### 5.4 C4 — open vs close (NBA added)

NBA 2026-27 (344 games, `oc_nba.jsonl`): total absolute error open minus close +0.32 ± 0.16 points (z 2.0); squared error +16.0 ± 7.6; the total moved toward the result in 56.3% of the 295 games where it moved. Spread absolute error 0.00 ± 0.11; squared +4.3 ± 2.8. MLB, NCAAB and NHL were already confirmed (CLA-204, CLA-558, CLA-566). NCAAF was null in a small sample (CLA-558). NFL has no open on disk. **Impact:** build legs from the latest quote. Prewarm pools older than the last line move are stale. This is already in the runbook.

### 5.5 C6/C9 — home field (`t6_*.json`)

| Sport | Games | Home result − close | Home cover rate (no pushes) |
|---|---:|---|---|
| NFL 2010–17 | 2,048 | +0.19 ± 0.28 pts | 49.5% |
| NFL 2018–26 | 2,351 | −0.11 ± 0.27 pts | 48.6% |
| NBA 2026-27 | 344 | −0.10 ± 0.77 pts | 46.2% ± 2.8 |
| NCAAB (non-neutral) | 1,869 | −0.07 ± 0.29 pts | 48.5% |
| NCAAB (neutral) | 364 | −0.59 ± 0.57 pts | 47.3% |
| NCAAF (non-neutral) | 287 | −0.91 ± 1.22 pts | 48.4% |
| MLB 2021–25 (ML) | 10,453 | +0.12 ± 0.47 pp | — |
| NHL | — | untestable (no closing moneyline beyond 139 games) | — |

NFL home field did shrink: the mean home closing spread fell from 2.28 to 1.63 points and the mean home margin from 2.48 to 1.52. The close followed it. A "home field is dying" story was true but already priced. **No sport gets a home adjustment.**

### 5.6 C7 — market-favourite benchmarks for track-record claims

Closing-favourite win rate (from CLA-294 `d_market_baseline.jsonl` plus `t6_nfl_home_fav.json` and `t6_nba_home_fav.json`):

| Sport | Benchmark at 58%+ implied | 70%+ | 80%+ | 90%+ | By closing spread: 0.5–3 / 3.5–6.5 / 7–9.5 / 10+ |
|---|---|---|---|---|---|
| MLB | 62.4% (4,868) | 71.6% (429) | — | — | — |
| NCAAB | 80.1% (1,654) | 87.9% (1,163) | 93.5% (820) | 97.9% (518) | — |
| NCAAF | 76.3% (245) | 82.6% (149) | 83.5% (79) | 88.9% (18) | — |
| NHL | 72.2% (79) | — | — | — | — |
| NFL | — | — | — | — | 55.4 / 67.1 / 75.8 / 86.2% (1,637 / 1,493 / 732 / 533) |
| NBA | — | — | — | — | 53.5 / 66.4 / 70.7 / 91.4% (86 / 125 / 75 / 58) |

**Rule.** Treat any external record such as "X% at Y% confidence" as equivalent to the market until it beats the matching benchmark cell by at least 2 SE on the source's own sample. baseballpredictions.net's 62.1% at 58%+ (C7) equals the MLB benchmark (62.4%, z −0.29).

### 5.7 C8 — dueness

**Team totals** (`t4_team_dueness_by_sport.json`). Slope of the next game's residual on the last-3 mean residual of both teams:

| Sport | Line | Games | Slope (pts per pt) | z | Over rate cold / mid / hot | NO Over +1.5σ cold / mid / hot | NO Under −1.5σ cold / mid / hot |
|---|---|---:|---|---:|---|---|---|
| MLB | close | 6,242 | +0.017 ± 0.025 | 0.68 | 47.6 / 48.4 / 52.6 | 91.6 / 91.4 / 91.8 | 98.2 / 98.0 / 97.1 |
| NBA | close | 237 | +0.090 ± 0.160 | 0.56 | 65.0 / 48.4 / 61.3 (n 20/186/31) | 95.0 / 95.2 / 93.5 | 100 / 96.2 / 96.8 |
| NCAAB | close | 1,614 | +0.032 ± 0.066 | 0.48 | 49.7 / 51.2 / 48.1 | 94.6 / 92.7 / 93.9 | 94.1 / 94.2 / 93.9 |
| NFL | close | 4,287 | −0.036 ± 0.039 | −0.93 | 49.2 / 50.2 / 46.4 | 93.2 / 92.0 / 90.5 | 95.9 / 94.9 / 93.0 |
| NCAAF | close | 92 | **+0.483 ± 0.123** | **3.91** | 46.7 / 59.7 / 80.0 (n 15/67/10) | 93.3 / 91.0 / 90.0 | 100 / 97.0 / 100 |
| NHL | league mean | 4,225 | +0.085 ± 0.036 | 2.35 | 43.2 / 50.3 / 54.7 | **95.8** / 92.6 / 92.6 | 94.3 / 96.3 / 96.1 |

The dueness claim predicts a negative slope, with cold teams going over. No sport shows one. NFL has the only negative point estimate, at −0.9 SE. Against a market close the slope is zero in MLB, NBA, NCAAB and NFL. The two positive slopes are momentum. In NHL the "line" is a league mean, so the slope just says good-scoring teams keep scoring, which a market line already contains. NCAAF's z 3.9 rests on 92 late-season and bowl games. It survives a Bonferroni correction over these six slopes (critical z 2.64), but not the sample-size bar.

**Player rungs** (`t5_player_dueness_by_sport.json`), hit minus anchor in pp:

| Sport/side | Anchor | All | Cold (h5 ≤ 2) | Mid (3–4) | Hot (5) |
|---|---|---|---|---|---|
| NHL points NO | tight mid | +1.62 ± 1.04 (1,311) | +4.35 ± 8.93 (24) | **+3.60 ± 1.25 (570)** | −0.04 ± 1.51 (717) |
| NFL placed NO | ask | −1.30 ± 1.89 (159) | n 3 | −7.06 ± 6.11 (53) | +1.30 ± 2.99 (103) |
| NFL placed YES | ask | −4.87 ± 4.02 (79) | n 4 | −8.64 ± 6.85 (36) | −2.56 ± 3.17 (39) |
| MLB K NO | Poisson | −1.17 ± 0.31 (18,871) | −6.18 ± 3.40 (199) | −1.90 ± 0.49 | −0.63 ± 0.36 |
| MLB K YES | Poisson | −2.34 ± 0.35 (11,643) | **−11.02 ± 3.32 (185)** | −2.99 ± 0.57 | −1.62 ± 0.45 |

Cold players do not bounce back. Against a non-market baseline (MLB), cold players keep missing, which is persistence of a player's level that the baseline does not capture. Against the mid (NHL), the hot cell matches the price exactly. The NHL mid-cell gain (+3.6 ± 1.25) replicates CLA-564's "NHL light inverted" finding (S564-1), which is already shadow-only and failed walk-forward. It is not new. NBA: CLA-204 found NO ceilings that held 20 of 20 hit 95.4% against a 94.4% mid (n 591). **Dueness is rejected in all six sports.** No streak feature may select or veto a leg.

### 5.8 C5 — wind

NFL wind 15+ mph is replicated (CLA-086, CLA-204: NO Over close + 17.5 hit 92.3% against 88.2% pooled). MLB wind is covered by CLA-538 (barrel/park/wind; NFL wind main effect stable, S538-1 shadow). NCAAF has no weather on disk (CLA-086 gap). NBA, NCAAB and NHL are indoor sports with no analog. Nothing new to transfer.

---

## 6. Implementable output

### 6.1 Feature definitions (exact)

| Feature | Definition | Sport scope | Use |
|---|---|---|---|
| `p_leg` | Kalshi mid when the quote is tight (both sides present and ask − bid ≤ 5c, CLA-294 `tight`), else ask | all | Leg probability (unchanged policy) |
| `rank_key` | `"mid"` | all | Slip and ticket ordering (unchanged policy) |
| `edge` | model `cal_p` − ask | NBA, NHL, NCAAB | Logged only |
| `EDGE_ONLY_PICK` | Leg in the edge rule's top 16 and not in the mid rule's top 16 for the slate | all | Audit flag |
| `MODEL_GAP_LABEL` | CLA-294 label ≠ AGREE (model ≥ 0.90 with mid < 0.85, or a gap of 5 pp or more either way) | NCAAB in practice | Audit flag |
| `team_m3` | Mean of each team's last 3 (total − close) residuals, both teams, from dates strictly before the game | all six | Logged only (dueness null) |
| `team_state` | cold if ≥ 5 of 6 under, hot if ≥ 5 of 6 over, else mid; null unless both teams have 3+ prior games | all six | Logged; S575-1/S575-2 shadow |
| `player_h5` | Hits at the same rung and side in the last 5 games | NHL, NFL, MLB, NBA | Logged only |
| `fav_bench` | Benchmark cell from §5.6 for the sport and band | all six | External-claim intake |

### 6.2 Shadow schemas

`cla575.xsport_claim_card.v1` (one per candidate leg, log only):

```json
{"schema":"cla575.xsport_claim_card.v1","d":"2026-12-26","sp":"nba","g":"401937xxx",
 "ty":"player_points","sd":"no","mid":0.92,"model":0.925,"ask":0.93,"p_leg":0.92,
 "rank_key":"mid","rank_mid":12,"rank_edge":140,"in_top16_mid":true,"in_top16_edge":false,
 "alert_label":"AGREE","flags":["BELOW_85"|"EDGE_ONLY_PICK"|"MODEL_GAP_LABEL"|"LIVE_EXCLUDED_SPORT"],
 "claims":["C1","C2","C3","C8"],"action":"LOG_ONLY","y":null}
```

`cla575.xsport_claim.v1` (one per external claim; cells for all six sports): see `claims_xsport_ledger.jsonl`. Required fields: `claim_id`, `family`, `statement`, `cells.{nba,nfl,nhl,ncaab,ncaaf,mlb}.status` ∈ {CONFIRMED, PRICED, REJECTED, INERT, LABEL_ONLY, UNTESTABLE, NO_ANALOG, THIN, SHADOW_LEAD}, the test statistic and n for each cell, `verdict`, and `promote` (bool, always false until §8 is met).

`cla575.team_streak.v1`: `{sp,d,h,a,L,mkt,T,r,sg,nh,na,oh,uh,oa,ua,m3}`. See `d1_team_streak_rows.jsonl` and the Python port.

### 6.3 Shadow run (executed, Dec 26 tracked slate)

`stage_claim_card.jq` on `b_ranked_bt.jsonl` produced 1,238 cards (NBA 951, NHL 287). Flags: BELOW_85 657, EDGE_ONLY_PICK 16, MODEL_GAP_LABEL 2. The 16 edge-only legs all hit (mean mid 0.900). The mid top 16 went 15 of 16. This one-date reversal is the same one CLA-294 reported and does not change the paired 15-slate result (mid − edge 3.2 hits per 16-leg slip, t 5.5).

### 6.4 External-claim intake pseudocode (for any future linked page, in any sport)

```
for claim in new_pages.claims:
    if claim.sport not in CORE6: drop
    fam = classify(claim)            # gap | ranking | price | open_close | weather | home | record | streak | other
    if fam in CLOSED_FAMILIES (C1..C8 ledger verdicts): attach ledger row, stop   # no compute spent
    for sp in CORE6:
        anchor = mid if tracked_panel(sp) else ask if placed_panel(sp) else close_line(sp)
        cell = test(claim, sp, anchor, rows dated < SEAL_DATE, date-clustered SE)
        record cell in cla575.xsport_claim.v1; count looks in the multiple-testing ledger
    if any cell |z| >= 3 against a market anchor with n >= 300 and >= 20 dates:
        open shadow S-id; paper-test single contracts; wait for the forward holdout
```

`CLOSED_FAMILIES` after this brief: model-gap discounting, edge ranking, home constants, dueness/streak reversal, tout records at or below benchmark, and weather for indoor sports.

### 6.5 Prototype code

`cla575_xsport_claims_shadow.py` (unexecuted) ports the team-streak builder, the clustered slope, the per-sport rank replay and the claim card. Parity targets: `t3_rank_rules_by_sport.json`, `t4_team_dueness_by_sport.json`, `shadow_claim_cards_2026-12-26.jsonl`, and the golden values in the README.

---

## 7. Per-sport transfer sheet (analog, data, expected leg effect, test plan)

**NBA.** *Analog:* player prop rungs and team tail totals. *Data:* tracked mid + model 3,587 legs; 4,776 placed contracts; 344 games with open and close. *Expected leg effect:* none. The mid is calibrated (85c+ bands within 0.8 pp), the model equals the mid, edge ranking ties, home is priced, the team-streak slope is null, and player dueness was rejected by CLA-204. Protected `*PROT` floors: the price holds at 85c+, and the CLA-559 `*PROT` < 96c rule stands. *Test plan:* re-run t2/t3 on the forward window after Blaine unseals Dec 27+; the pass condition is that mid − edge stays ≥ 0.

**NFL.** *Analog:* placed prop legs, game tail totals, wind. *Data:* 845 placed contracts, 4,399 games; no tracked mid, no open. *Expected leg effect:* at 85c+ the ask is calibrated. The 80–85c loss (−5.0 pp) is already handled by the rushing-ceiling and `*PROT` < 96c rules. Team-total dueness is null, and so is home field. *Test plan:* capture an NFL tracked mid panel (a gap noted by CLA-557: 0% NFL tracker coverage) so that C1 and C2 can be tested on NFL; until then, NFL cells stay at U.

**NHL.** *Analog:* points NO legs and tail totals. *Data:* 619 tracked legs, 1,322 placed, 4,535 finals with no close. *Expected leg effect:* the mid is calibrated. Edge ranking costs 0.71 legs per 4-leg slip (t 2.0). **S575-2:** when both teams are cold (≥ 5 of 6 recent team-games under a league-mean line), NO Over at +1.5σ hit 95.8% against 92.6% in mid-state games (n 334, about +3.2 pp, z ≈ 2.9). The anchor is not a market, so this probably just restates team scoring level, which Kalshi NHL totals price. *Test plan:* join `team_state` to Kalshi `KXNHLTOTAL` mids (or the approved read-only `odds_hist.db` NHL closes in a session allowed to open it). Promote only if hit − mid ≥ +2 pp with z ≥ 3.0 on the forward window. Interaction with the CLA-550 tail-total NO lead (F550-1): S575-2 must beat F550-1 alone, not stack on top of it.

**NCAAB.** *Analog:* game lines and totals (no player legs). *Data:* 4,287 tracked, 680 placed, 2,233 games. *Expected leg effect:* none for live play, because NCAAB legs stay excluded from live tickets. The research findings are the strongest model-gap and edge-ranking evidence in this brief, and the 80–85c ask band is −8.5 pp. *Test plan:* none needed. Keep it as the reference sport for model-gap audits.

**NCAAF.** *Analog:* game totals, spreads, team totals. *Data:* 311 games, 53 placed contracts. *Expected leg effect:* unknown. **S575-1:** next-game total residual rises 0.48 points per point of the last-3 mean residual (z 3.9, n 92 games from Nov 21 to Dec 26). This is the opposite of dueness. Hot pairs went over 8 of 10 times. In a booster context it argues against NO Over tails on hot-pair games, but n = 10. Bowl games add layoffs and opt-outs, which the close prices (CLA-531), so the slope may be a bowl artefact. *Test plan:* rebuild on a full prior regular season (2025 ESPN summaries, if they are fetched) with the same leak-free state builder. The lead survives only if the slope z ≥ 3 on 500+ games and the tail-leg cell beats the close by 2+ pp.

**MLB.** *Analog:* team totals, strikeout floors. *Data:* 6,352 games with close totals, 10,453 moneylines, 30,514 K rungs against a Poisson baseline; no Kalshi asks. *Expected leg effect:* none from these claims. The close is calibrated, home is priced, and the team-streak slope is null. Cold K rungs keep missing their baseline (−11 pp YES). That is a defect in the Poisson baseline, not dueness, and it adds nothing beyond CLA-564's finding that the L20 rate beats the baseline (S564-2). *Test plan:* in season, compare any streak or L20 feature against Kalshi K mids, not the Poisson baseline.

---

## 8. Promotion criteria (unchanged house rules, made specific)

A claim cell can be promoted only if **all** of these hold:

1. It is measured against a **market anchor** (tight mid, otherwise ask) in that sport, never against a model or a league mean.
2. It shows hit − anchor ≥ +2.0 pp (or a Brier gain ≥ 0.0005) with a date-clustered z ≥ 3.0, on n ≥ 300 legs over ≥ 20 dates.
3. The same sign holds in both chronological halves and in a walk-forward refit, if the rule has any parameter.
4. It beats the strongest existing rule it overlaps with (for S575-2, that is F550-1).
5. It holds on a forward paper test of single contracts that Blaine has unsealed (Dec 27+ stays sealed until he says otherwise). Each tested version is counted in the multiple-testing ledger (this brief: 141 looks).
6. Blaine has reviewed it and said yes. Until then, nothing reaches live parlays, Dabble slips or production code.

Standing constraints that every future implementation must keep: Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop (and `*PROT` YES at 96c+ per CLA-559); Dabble slips are exactly 16 legs; no NCAAB legs on live tickets; no player NO ceiling traps; when the safer rung is at its exposure cap, switch to a different player rather than a tighter rung; stakes in dollars.

---

## 9. Impact on the six leg-winning priorities

| Priority | What this brief changes |
|---|---|
| Protected star floors | Nothing new. The price is calibrated at 85c+ in NBA and NFL, and `*PROT` < 96c stays blocked (the NFL `*PROT` rec yds YES at about 84c hit 64%, n 14). |
| Right-tail breakouts | Hot streaks do not carry against the mid (NHL hot = −0.04 pp). Do not chase streaks. |
| Tail-total/spread boosters | No dueness boosters. Shadow only: S575-2 (NHL cold-pair NO Over) and S575-1 (NCAAF hot-pair caution). Wind stays NFL-only, per CLA-086. |
| Dabble 16-leg accuracy | Rank by mid. Edge ranking loses 1.77 of 8 legs per slip in NCAAB, which is research-only, and 0.71 of 4 in NHL. |
| Combo multiplier efficiency | Edge ranking buys cheap legs that miss. The mid rule's expected-hit count matched realised hits (NCAAB 102.1 expected vs 103 realised). |
| Pre-bet / post-mortem audit | Add the `cla575.xsport_claim_card.v1` flags, `EDGE_ONLY_PICK` and `MODEL_GAP_LABEL`, to the audit log. Use the §5.6 benchmark table to triage any external tout claim. |

---

## 10. Red-team notes (Maya)

- **Hidden leak checked:** team state is updated after each date, never inside it, and σ and the NHL league mean use only earlier dates. MLB team ids carry the last 3 games across season boundaries (a small effect, which would bias toward finding persistence, and none was found).
- **Proxy-price trap:** MLB player cells and every NHL team cell use non-market anchors. Their apparent effects (momentum) are what you would expect when a baseline omits a team's or player's level. They are reported as such and none is called an edge.
- **Small samples:** the NBA rank replay has 7 slates, NHL 7, NCAAF 92 games. NBA and NHL 80–85c mid bands fall on one date each and are excluded.
- **Multiple testing:** 141 looks. The only |z| ≥ 3 cells are NCAAB model-versus-mid Brier (already known), NCAAB edge ranking (already policy), NCAAF momentum (n 92) and the NCAAB 80–85c ask (z −3.3, an excluded sport). None is a new live edge.
- **Sign conventions:** NBA, NCAAB and NCAAF spreads are book convention (home −x favoured); NFL `S` is nflverse convention (positive = home favoured). Getting one wrong turns a −0.10 home residual into +2.67 (README trap list).

---

## 11. Exploration log stub (Sora)

- Dueness is the most common retail claim on the linked pages, and across six sports it fails in the same way: against a market line the next residual has zero slope on the recent run.
- Where streaks look predictive, the anchor is a non-market baseline, which is the giveaway that the "signal" is level persistence.
- NCAAF late-season momentum (S575-1) is the one surprising cell, and it has 92 games. It is worth one rebuild on a prior full season, not more.
- No linked page claims anything about `*PROT`, RFQ pricing or Dabble structure. Future page harvests should target those (for example, prediction-market microstructure papers), not tout records.

---

## Appendix A — team streak builder (as run)

Run as `cat P/CLA-564_scripts/g_nba.jsonl … g_nhl.jsonl | jq -s -c '<body>' > d1_team_streak_rows.jsonl`:

```
def lst3($x): $x[(($x|length)-3):]; map(select(.d < "2026-12-27" and .T != null)) | group_by(.sp) | map(sort_by(.d) | group_by(.d) | reduce .[] as $day ({tm:{}, n:0, s1:0, s2:0, nt:0, st:0, out:[]}; . as $st | ($day | map(. as $g | (if $g.L != null then $g.L elif $st.nt >= 200 then (($st.st/$st.nt)*2|round/2) else null end) as $LL | select($LL != null) | ($st.tm[$g.h] // []) as $H | ($st.tm[$g.a] // []) as $A | {sp:$g.sp, d:$g.d, h:$g.h, a:$g.a, L:$LL, mkt:($g.L != null), T:$g.T, r:($g.T - $LL), sg:(if $st.n >= 100 then (($st.s2/$st.n) - ($st.s1/$st.n)*($st.s1/$st.n))|sqrt else null end), nh:($H|length), na:($A|length), oh:(lst3($H)|map(select(. > 0))|length), uh:(lst3($H)|map(select(. < 0))|length), oa:(lst3($A)|map(select(. > 0))|length), ua:(lst3($A)|map(select(. < 0))|length), m3:(((lst3($H)+lst3($A))|if length > 0 then add/length else null end))})) as $rows | .out += $rows | reduce $rows[] as $x (.; .n += 1 | .s1 += $x.r | .s2 += ($x.r*$x.r) | .tm[$x.h] = ((.tm[$x.h] // []) + [$x.r])[-10:] | .tm[$x.a] = ((.tm[$x.a] // []) + [$x.r])[-10:]) | reduce $day[] as $g (.; .nt += 1 | .st += $g.T)) | .out[]) | .[]
```

Note: `lst3` of a list shorter than 3 uses a negative start index, which jq counts from the end, so a 2-item list returns only its last item. Rows used in the aggregates require `nh ≥ 3` and `na ≥ 3`, so this does not affect any reported number. The Python port uses `H[-3:]`, which returns the whole short list; the two differ only on rows the aggregates drop.

The per-sport rank replay in §5.3 differs from CLA-294's `rank_edge`: here the pool is tight legs with mid ≥ 0.80 and edge = `c − a` with no `c ≥ 0.90` restriction, k = 8 (NHL 4), one leg per game.

## Appendix B — files

See `CLA-575_scripts/README.md` for inputs, outputs, programs, golden values and traps.
