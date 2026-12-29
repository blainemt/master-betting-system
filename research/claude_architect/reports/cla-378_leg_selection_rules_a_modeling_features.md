# CLA-378 — Leg-selection rules: A. Modeling & Features

Written December 27, 2026, 8:39–9:15 PM PT, by Claude Architect (worker 4). Research, spec and prototype only. No bets, RFQs, databases, production code, daemons, commits or pushes. No result for a game on December 27, 2026 or later was opened.

Topic source: "A. Modeling & Features" in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 23–27). It lists four external-model ideas: per-stat decay half-lives (DARKO), an NHL starting-goalie probability (MoneyPuck), shooting-talent-adjusted xG (MoneyPuck), and team-total anchoring with usage-surge recalibration (Dimers). This brief turns what is known about those four into leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1,000x) and Dabble 16-leg slips.

## Executive summary

1. **None of the four features may set a leg's probability, rank a leg, or veto a leg on a live ticket.** CLA-189 and CLA-280 already showed this (walk-forward ties or losses against the Kalshi mid). This brief adds three new walk-forward checks on 5,810 tight NBA legs at mid 0.85–0.985 (Dec 3–25, 17 slates) and reaches the same verdict:
   - **As a tie-breaker** between legs in the same date, side and price band, the top half by every feature hit no better than the bottom half (§2.1). The largest pooled split was +1.3 ± 1.0 pp (last-10 share), and it was +2.5 in the first half and 0.0 in the second. Three of the five features changed sign between halves.
   - **As a veto**, no candidate flag reached |z| ≥ 2 pooled with the same sign in both halves (§2.3).
   - **On right-tail breakout rungs**, ladder mids are calibrated: YES rungs priced 5–12c hit 8.1% against 8.4c (n 2,339), and 88–95c rungs hit 91.4% against 90.8c (n 1,183) (§2.2). The model's 3–5.5 pp overconfidence at the far tail (CLA-280) is the model's error, not the market's.
2. **So the leg probability is the two-sided mid on a tight quote, everywhere.** This brief's rules are about what the features can still do: display, data-gap warnings, a goalie-confirmation trigger for NHL team-goals legs, and forward shadow logging.
3. **The binding rules for winning legs come from the standing orders and the construction studies, not from topic A.** They are restated in §3 as one ordered rule set so a builder can apply topic-A shadow fields without breaking them:
   - `*PROT` YES only, at an ask of 96c or more (CLA-359/360/369: 93–96c `*PROT` YES under-hit by 9.3 pp; 96c+ hit 93 of 93).
   - Width 5c or less (anchors 2c or less). Veto 98c+.
   - One leg per player per ticket, at most 3 legs per game, at most one booster per game, and no other leg from a booster's game.
   - Rank admitted legs by κ = ln(ask)/ln(mid), not by probability.
   - If a safer rung of a player is at its exposure cap, switch players; never take a tighter rung of the same player.
4. **Two shadow leads, neither usable on Kalshi tickets now.** Both concern NO legs on player "X+" rungs, which are player NO ceilings and are already banned on tickets. They are relevant only to Dabble "Less" picks:
   - When the as-of 2-game minutes projection is 3+ minutes below the flat average, NO legs hit 3.4 ± 1.8 pp above the mid (n 88; +3.1 and +3.6 by half).
   - When the per-stat model is 10+ pp below the mid on a NO leg, it hit 2.3 ± 2.0 pp under (n 298; −2.3 and −2.2 by half).
5. **The ladders lose money in expectation whatever the legs.** With calibrated mid legs and the CLA-369 RFQ rung map, a $2.50 ticket at a posted 250x built from 92c legs needs about 72 legs, expects 6.4 misses, wins about 0.12% of the time, and is worth about −$1.74 in expectation (§4.1). Topic A does not change that. The rules raise the chance that each leg wins and stop avoidable leaks; they do not create an edge.
6. **Dabble 16.** Keep exactly 16 legs, ranked by two-sided no-vig probability (CLA-369), one per player and at most 2 per game, with NHL legs finalised after the ~2:30 PM PT goalie reports. Topic-A features annotate slips only. The CLA-280 model could not rank Dabble legs (its four lowest-ranked legs per slip out-hit the rest, 64% against 60%).
7. **Multiple-testing ledger for this brief: 22 new looks, 0 promotions** (§8). The CLA-280 count was 31 looks with 0 promotions, and CLA-189 also promoted nothing.

## 1. Scope, inputs and prior verdicts

### 1.1 Safety and scope

- **Read only:** jq-readable extracts already in `research/claude_architect/reports/`, the gap audit file, sibling reports and memory notes. No `master.db`, `pm.db`, `snapshots.db`, other SQLite file, `-wal`/`-shm` file or the `:8787` app was opened, and `data/` was not scanned.
- **Sports:** the rules cover only the core six (NBA, NFL, NHL, NCAAB, NCAAF, MLB). The executed checks are NBA, because that is where the topic-A features exist as walk-forward extracts. NHL comes from CLA-189/280 goalie work. NFL, NCAAF and MLB rules here are the topic-independent construction rules. NCAAB stays off live Kalshi tickets under the standing order.
- **Written:** this report and `research/claude_architect/reports/CLA-378_scripts/` (`README.md` with programs Q1–Q5 and check values, and `legs_j.jsonl`).
- **Tools:** `python3` was refused in this session, so every pass is a single-line `jq` program. The Python in §5 is a specification and was not executed.

### 1.2 What topic A already established (not re-derived here)

| Gap item | Best walk-forward result | Source | Verdict for leg selection |
|---|---|---|---|
| A1 per-stat half-lives (DARKO) | Minutes want a 2–3-game half-life (RMSE 6.15 vs 6.44 flat, z −5.9); per-minute rates want 40 games or flat. On 90c+ YES floors the per-stat projection beats a global one (Brier −0.0013, z −3.2) but still loses to the mid (+0.0052). | CLA-189 | Better model internals, no leg-selection value |
| A1 as leg probability (NB2 + Platt + tilt) | At mid ≥ 0.85 (4,783 legs) calibrated model Brier 0.08175 against mid 0.07839 (worse by 0.0034 ± 0.0005); blend ties (+0.00007 ± 0.00004). Raw model rated 0.96–0.98 hit 91.5% (n 543), 0.98+ hit 95.4% (n 349). | CLA-280 | Never use the model as the leg probability |
| A2 NHL starting-goalie prior | Brier 0.195–0.203 against 0.243–0.248 base rate. Likely backup (p < 0.30) raises team 5+ goals against to 18.0% vs 13.7% (n 700). No effect on NHL NO Over 9.5: 93.0% / 92.4% / 94.8% with 0 / 1 / 2 likely-backup sides. | CLA-189, CLA-280 | Goalie-confirmation trigger on team-goals legs only; never a booster filter |
| A3 talent-adjusted xG | Not built: no shot-level NHL table is readable. CLA-120 found the existing xG twin fails on tail totals. | CLA-280, CLA-120 | Not verified; no rule |
| A4 team-total anchor and minutes budget | Market team total beats summed player projections (RMSE 10.8 vs 11.7), but anchoring changes nothing on points legs (tilt +0.00046 ± 0.00026 Brier, worse). The 240-minute budget makes minutes worse (5.79 → 6.62 RMSE) because production rosters list default 12-minute players. | CLA-189, CLA-280 | Data-quality warning only |
| Veto flags `MODEL_DISSENT`, `MINUTES_SURGE`, `ROTATION_CROWDED` | First half −4.9 / −2.9 / +1.3 pp, holdout +2.6 / +2.5 / −0.1 pp | CLA-280 | Failed holdout; do not veto |

## 2. New walk-forward checks in this brief

**Panel.** `CLA-378_scripts/legs_j.jsonl` (README Q1): 5,810 Kalshi NBA tracker legs from `CLA-189_scripts/legs_feat.jsonl` with width < 0.055 and 0.85 ≤ mid ≤ 0.985. They cover 17 slate dates, Dec 3–25: 1,733 YES and 4,077 NO; 1,381 points, 1,661 rebounds, 1,272 assists and 1,496 threes. They hit 91.27% against a mean mid of 90.56%. As-of minutes from `ew_rows.jsonl` (prior games only) joined on 4,701 legs.

**Features tested** (all strictly pre-game; `s = +1` for YES and −1 for NO):

| Name | Definition | Topic-A item |
|---|---|---|
| `fps` | `s · (pp − mean)/sd`: per-stat half-life projection minus production mean, in production SDs | A1 |
| `qd` | `qp − mid`: per-stat-model leg probability minus mid ("model dissent") | A1 |
| `cz` | `s · (pp − thr + 0.5)/sd`: per-stat cushion over the rung, in SDs | A1 |
| `mtr` | `s · (m2 − mf)`: 2-game half-life minutes minus flat minutes (positive = trend favours the leg) | A1 minutes |
| `ftl` | `l10 − mid`: last-10 clearance share minus mid ("traffic light") | gap item 11, a display feature |

**Split.** First half = Dec 3–14, second half = Dec 15–25. Every test has zero fitted parameters (median splits and fixed thresholds), so the halves are honest out-of-sample replications of each other. Standard errors are clustered by slate date.

### 2.1 Tie-breaker test: top half against bottom half within the same cell

Cell = slate date × side × mid band (0.85–0.90, 0.90–0.95, 0.95–0.985), with at least 4 legs. Legs at the cell median are dropped. Each value is hit − mid in percentage points (README Q2).

| Feature | Top half | Bottom half | Top − bottom (± SE) | First half | Second half | YES only | NO only |
|---|---|---|---|---|---|---|---|
| `fps` (n 2,322 / 2,322) | +0.7 | +1.2 | −0.5 ± 0.9 | +0.6 ± 1.1 | −1.7 ± 1.2 | −1.2 ± 1.4 | −0.1 ± 0.9 |
| `qd` (2,322 / 2,322) | +1.0 | +1.0 | −0.0 ± 1.3 | +2.4 ± 1.3 | −2.9 ± 1.8 | −1.7 ± 1.9 | +0.7 ± 1.2 |
| `cz` (2,322 / 2,322) | +0.6 | +1.2 | −0.6 ± 1.1 | +1.3 ± 1.3 | −2.9 ± 1.4 | −1.7 ± 1.5 | −0.1 ± 1.1 |
| `mtr` (2,281 / 2,291) | +1.4 | +0.3 | +1.0 ± 1.0 | +1.4 ± 1.0 | +0.6 ± 2.0 | −0.4 ± 1.5 | +1.6 ± 1.1 |
| `ftl` (1,567 / 1,563) | +1.4 | +0.1 | +1.3 ± 1.0 | +2.5 ± 1.4 | −0.0 ± 1.3 | +1.0 ± 1.1 | +1.5 ± 1.3 |

**Reading.**

- No feature separates legs at the same price. The per-stat model signals (`fps`, `qd`, `cz`) point the right way in the first half and the wrong way in the second (`cz` second half −2.9 ± 1.4, z −2.1, the wrong sign). Using any of them as a tie-breaker would have been worse than random in the second half.
- `mtr` is the only feature with the same sign in both halves, and its pooled z is 1.0. On YES legs it is −0.4. It is not a YES-floor tie-breaker.
- `ftl` repeats CLA-189's finding (green lights out-hit the mid in the first half only).
- **Rule consequence:** among admitted legs, rank by κ (§3.5). Topic-A features are never tie-breakers.

### 2.2 Right-tail breakouts and floors: ladder rung calibration

Each value is the YES-probability mid `q` against the realised YES rate, on all tight rungs of 4,790 NBA ladders (README Q3).

| Rung band (YES mid) | n | Mean mid | Hit | Hit − mid (± SE) | First half | Second half |
|---|---|---|---|---|---|---|
| 0–5c (extreme breakout) | 662 | 3.6 | 3.5 | −0.2 ± 0.7 | +1.2 | −1.2 |
| 5–12c (breakout) | 2,339 | 8.4 | 8.1 | −0.3 ± 0.6 | +1.2 | −1.6 |
| 12–20c | 2,436 | 15.7 | 16.1 | +0.4 ± 0.6 | +0.6 | +0.2 |
| 80–88c | 1,489 | 83.9 | 84.2 | +0.3 ± 0.8 | +0.6 | +0.1 |
| 88–95c (floor) | 1,183 | 90.8 | 91.4 | +0.6 ± 0.8 | +0.6 | +0.6 |
| 95c+ (deep floor) | 94 | 96.1 | 94.7 | −1.5 ± 2.2 | +1.6 | −4.3 |

By series, one cell of 24 stands out: rebounds at 88–95c, +2.0 ± 0.8 pp (n 483). With 24 cells, one |z| ≈ 2.5 is about what chance produces, so it is a forward-test candidate only (§7, F4).

**Reading.**

- The market prices right-tail breakouts fairly. A model that calls a 5–12c breakout "underpriced" has no support here. The earlier in-sample gap in CLA-189's 295-rung subset (ceilings at mid 7.3%, realised 3.4%) does not survive on the full rung set.
- Floors at 88–95c are calibrated to within 1 pp. That is the evidence behind admitting legs on the mid.
- **Rule consequence:** no YES breakout rungs (below 85c) on protected ladders. This follows from the construction order (anchor with high-conviction winning-side legs). The legs are priced fair, so the order costs nothing in expectation and keeps leg hit rates high. Breakout information is never used to buy the opposite side either: a NO on a player "X+" rung is a player NO ceiling, which is banned.

### 2.3 Candidate vetoes

Each value is hit − mid in pp with a date-cluster SE (README Q4). The YES baseline is +1.1 ± 0.8 (n 1,733) and the NO baseline is +0.5 ± 0.5 (n 4,077).

| Candidate flag | n | Mean mid | Hit | Hit − mid (± SE) | First half | Second half | Verdict |
|---|---|---|---|---|---|---|---|
| YES, 2-game minutes 3+ below flat (`MINUTES_DROP`) | 35 | 89.2 | 85.7 | −3.5 ± 5.4 | +5.9 (17) | −12.3 (18) | Too rare; sign flips |
| YES, per-stat model 10+ pp under mid | 153 | 89.6 | 90.8 | +1.2 ± 3.0 | −2.5 | +8.7 | Fails; repeats CLA-280 `MODEL_DISSENT` |
| YES, last-10 share ≤ 0.7 | 91 | 88.2 | 89.0 | +0.9 ± 3.2 | −0.2 | +2.2 | Null |
| YES, last-10 share = 1.0 (green) | 393 | 90.6 | 91.6 | +1.0 ± 1.1 | +1.2 | +0.8 | Same as YES baseline |
| NO, 2-game minutes 3+ below flat | 88 | 90.9 | 94.3 | +3.4 ± 1.8 | +3.1 (33) | +3.6 (55) | Shadow lead (Dabble "Less" only) |
| NO, per-stat model 10+ pp under mid | 298 | 88.8 | 86.6 | −2.3 ± 2.0 | −2.3 | −2.2 | Shadow lead (Dabble "Less" only) |

**Reading.**

- Nothing here meets the CLA-280 veto bar: |pp| ≥ 3, t ≤ −3, n ≥ 150, and the same sign in both halves.
- A YES floor is not vetoed for a short-term minutes dip, a model dissent or a weak last-10. The injury and status checks the runbook already requires remain the only pre-game reasons to pull a YES floor.
- The two NO-side leads are consistent across halves. They concern NO on player "X+" rungs, which are banned on Kalshi tickets. Their only possible use is Dabble "Less" picks, and that use is forward-test only (§7, F3).

## 3. The rule set

Rules are applied in this order. **G** marks a hard gate (fail means the leg or ticket is rejected). **S** marks shadow or display only. Every threshold comes from a cited walk-forward result or a standing order. Thresholds labelled "convention" are untested defaults.

### 3.1 G0 — Standing-order gates (ticket fails the pre-bet audit if any is broken)

| Id | Rule | Source |
|---|---|---|
| G0.1 | Sport in {NBA, NFL, NHL, NCAAB, NCAAF, MLB}. NCAAB only on Dabble or research, never a live Kalshi leg unless Blaine changes it. | Standing orders |
| G0.2 | Every Kalshi parlay has Protected Picks enabled. | Standing orders (Dec 25, Dec 27) |
| G0.3 | Every YES player prop is a `*PROT` market designated as protected. An unprotected YES player prop is never substituted. | Standing orders |
| G0.4 | No player NO ceiling legs (NO on a player "X+" rung). | Standing orders |
| G0.5 | If the safer rung of a player is at its exposure cap, switch to a different player; never take a tighter rung of the same player. | Standing orders; CLA-306 |
| G0.6 | Dabble slips have exactly 16 legs. | Standing orders |
| G0.7 | Stake in dollars, passed explicitly with `--stake`. No `--skip-audit`. | Runbook |
| G0.8 | Pregame only for the ladder build. Injury and lineup check done; NHL goalies confirmed or the leg is not an NHL team-goals leg. | Runbook; §3.4 |

### 3.2 G1 — Leg probability and admission

```
mid        = (yes_bid + yes_ask)/2 for YES legs; for NO legs use the NO-side bid and ask
width      = ask − bid (same side)
p_leg      = mid                      # never the model, never min(model, mid), never the ask
```

| Id | Rule | Threshold | Evidence |
|---|---|---|---|
| G1.1 | Admit on the mid | mid ≥ the ladder's band floor (§3.5) | Mid calibrated within 0.4 pp by band in the test window (CLA-369); within 1 pp at 0.90+ (CLA-280); ladder floors 88–95c +0.6 ± 0.8 (§2.2) |
| G1.2 | Width | anchor legs ≤ 2c; core legs ≤ 5c; veto at 6c or more | Width > 5c: 77.4% against 91.4c (CLA-363); 3–5c: −2.9 pp under ask (CLA-369) |
| G1.3 | `*PROT` YES price floor | ask ≥ 0.96 | 93–96c −9.3 pp, 96c+ 93 of 93 (CLA-360); 90–95c hit ≈ ask² (CLA-369) |
| G1.4 | Deep-favourite veto | ask ≥ 0.98 vetoed | Efficiency −1.08 (CLA-363); κ 0.31 at 98c+ (CLA-361) |
| G1.5 | Model never admits | `p_model` may not lift a leg over a band floor | Model +5 pp over the mid still hits at the mid (CLA-369 rule 2) |
| G1.6 | Model never vetoes | `p_model` below the mid is not a reason to drop | §2.3; CLA-280 §4.3 |

### 3.3 G2 — Exposure caps and independence

| Id | Rule | Threshold | Evidence |
|---|---|---|---|
| G2.1 | One leg per player per ticket | 1 | Same-player same-side co-miss 2–3×, same ladder ~5× (CLA-356); same-entity double misses 3.8× (CLA-362) |
| G2.2 | Legs per game | ≤ 3 | Different-player same-game co-miss 1.21× pooled but unstable by half (CLA-363). The cap rests on the same-game RFQ haircut of 4–8% (CLA-356), not accuracy. |
| G2.3 | Booster isolation | ≤ 1 booster per game, and no other leg from a booster's game | Convention. A tail-total NO and player floors in one game are negatively linked (a low-scoring game hurts floors). Not measured here. |
| G2.4 | Wave exposure | One player's floor appears on at most half of the tickets in a wave; vary players across tickets | Convention; CLA-293 found wave duplicate exposure. A sibling ticket's miss then does not take the whole wave. |
| G2.5 | Dominated rung | Do not post a rung whose fill is at or below the next-lower rung's fill | CLA-360 `DOMINATED_RUNG` (Dec 27 1,000x tickets paid ≤ their 500x sibling) |
| G2.6 | Late-added legs | A leg first added at the fourth rung or later is flagged for review | −3.3 pp against ask (CLA-360); a lead, not a gate |

### 3.4 G3 — Topic-A-specific rules

These are the only places topic-A features touch selection. Each is either a data-gap trigger (which sends the leg to the existing manual check) or display-only.

| Id | Feature | Rule | Type | Why |
|---|---|---|---|---|
| G3.1 | NHL starter prior `p_n1` (CLA-280 F4) | If a ticket holds an NHL **team-goals** leg (team total, team to score N, opponent-scoring) for a team whose `p_n1 < 0.30` or `0.30 ≤ p_n1 < 0.70`, the goalie must be **confirmed** before placement; otherwise drop the leg. | G (trigger) | 5+ goals against 18.0% vs 13.7% when a backup is likely (z ≈ 3, n 700, two seasons). The trigger enforces the runbook's existing goalie check; it does not price the leg. |
| G3.2 | NHL starter prior | **Not** used to admit, reject or rank NHL NO Over 9.5 (or any game-total) boosters. | S | NO Over 9.5 hit 93.0 / 92.4 / 94.8% with 0 / 1 / 2 likely-backup sides (CLA-280). |
| G3.3 | Box history (`n_prior`, `box_through`) | If `n_prior < 5` or the newest box game is more than 7 days before the slate, flag `DATA_GAP` and route the leg to the manual injury and role check. Keep the leg if it passes; the model is not consulted. | G (trigger) | CLA-280 shadow run: a 98c `*PROT` leg with `box_through` six days stale. A gap is a status question (injury, suspension), not a model signal. |
| G3.4 | Per-stat half-life projection (`pp`, minutes HL 2–3, rates flat/40) | Display beside the mid; log to shadow. | S | §2.1, §2.3; CLA-189/280 |
| G3.5 | Team-total anchor ratio `r` and minutes budget `c` | Display only. Flag `ROTATION_CROWDED` (`c < 0.85`) as a roster-data warning. | S | Budget raises minutes error (CLA-280); anchor null on points legs (CLA-189) |
| G3.6 | Last-10 share | Display as "L10 7/10" beside the mid, never as a probability. | S | Raw shares are not calibrated (gap audit item 11); §2.1 sign-flips |
| G3.7 | Talent-adjusted xG | No rule. | — | Not built (§1.2) |

### 3.5 G4 — Ladder construction (100x, 250x, 500x, 1,000x)

**Band floors per rung.** Posted rungs need more fair multiple than they post. CLA-369's RFQ rung map gives posted 100 / 250 / 500 / 1,000 ≈ fair 140 / 400 / 1,000 / 3,000+, and CLA-360 measured marginal RFQ credit of 90% below 300x, 73% at 300–1,000x and 61% at 1–3k. CLA-360 also found that a 90% floor with sub-96c `*PROT` vetoed reached only about 28x on the Dec 27 11:57 pool, and that 100x needed an 85% floor. So:

| Posted rung | Needed fair (≈) | Admission floor on mid | Expected leg count at 88–92c | Notes |
|---|---|---|---|---|
| 100x | 140x | 0.85 | 39–60 | Feasible on most NBA+NHL slates at ≤ 3 per game (CLA-363 Table 7) |
| 250x | 400x | 0.85 | 47–72 | |
| 500x | 1,000x | 0.85 | 55–83 | CLA-363: did not fit any slate at T1 caps |
| 1,000x | 3,000x | 0.85 | 63–97 | Apply G2.5 first; CLA-360 found the Dec 27 1,000x rungs dominated |

**Rank by κ.** After G0–G3, rank admitted legs by

```
κ = ln(ask) / ln(mid)          # higher is better; κ = 1 for a leg priced at its probability,
                               # κ < 1 means the leg costs more log win probability than it adds log multiple
```

and fill greedily, highest κ first, until `Π (1/ask) ≥ needed fair`, respecting G2. CLA-356 showed P(all legs hit) = R/M with R = Π(mid/ask). Ranking by κ reached 100x on 11 of 19 slates with R 0.80, against 0 of 19 for ranking by p under the same caps. CLA-360 confirmed it: 34 legs and 4.15 expected misses for κ against 85 legs and 7.4 for p.

**Booster slots.** Independent extreme tail-total or spread boosters are admitted under the same mid and width gates, plus:

- NHL NO Over 9.5: base-rate prior 0.925 (CLA-364, n 592). Admit when the ask is 94c or less and the goalies, xG notes and referees have been checked (standing order). Do not filter on the goalie prior (G3.2).
- Team-level tails other than NCAAB were the only GB-145 blueprint component that beat the ask (+4.1 ± 2.3 pp, n 173; CLA-364). That is a lead and does not raise any booster's probability above its mid.
- G2.3 isolation applies.

### 3.6 G5 — Dabble 16-leg slips

| Id | Rule | Evidence |
|---|---|---|
| D1 | Exactly 16 legs (hard). | Standing order |
| D2 | Leg probability = two-sided no-vig probability; rank by it. | Top 16 by no-vig: 216 hits against 211.3 expected over 19 slates (CLA-369) |
| D3 | One leg per player; at most 2 per game. | CLA-356 D1 replay: legs 96.9% against p 96.5% |
| D4 | NHL legs finalised after the ~2:30 PM PT goalie and injury reports. | Standing order |
| D5 | Topic-A features annotate only. The model is not a ranker or tie-breaker. | CLA-280 §4.4: lowest-ranked legs out-hit the rest |
| D6 | `min(model, no-vig)` tie-break: shadow only. | CLA-369 lead (76 vs 68 on 6 slates, about 100 legs) |
| D7 | "Less" picks with the minutes-down or model-dissent leads (§2.3): shadow only. | §2.3; F3 |

**Why accuracy per leg matters so much on Dabble:** with 16 independent legs, P(16 of 16) is 0.185 at p = 0.90, 0.440 at 0.95, 0.566 at 0.965 and 0.724 at 0.98. P(15 or more) is 0.515, 0.811, 0.894 and 0.960. Moving the average leg from 0.95 to 0.965 lifts a clean sweep by 29% relative. That is why D2 ranks by the best calibrated probability rather than by price or payout.

### 3.7 G6 — Pre-bet audit and post-mortem

**Pre-bet (immutable snapshot, every ticket and slip):** for each leg, record `ticker, side, ask, bid, mid, width, is_prot, κ, n_prior, box_through, p_n1 (NHL), flags[]` and the topic-A shadow fields (§6). Fail the ticket on any G0 or G1 violation. Show G3 flags. The leg's probability is the mid.

**Post-mortem (after settlement, never before):**

1. Grade each leg, and attribute each ticket miss to a leg class: standard YES floor, `*PROT` YES by ask band, team tail, game-total booster, or other.
2. Score topic-A shadow fields against outcomes for the forward tests in §7 only. Do not tune thresholds on the same data.
3. Do not count cash-outs as wins (CLA-098 / loss-autopsy trap).
4. Log every leg in the multiple-testing ledger under its forward-test id.

## 4. Worked examples

### 4.1 Ladder arithmetic with calibrated legs (README Q5)

Leg mid = ask − 0.009 (CLA-280: the ask runs about 0.9 pp over the hit rate at mid ≥ 0.85). `n` = legs needed to reach the fair multiple. Expected value is for a $2.50 stake.

| Posted | Fair | Leg ask | n legs | Expected misses | P(win) | EV per $2.50 |
|---|---|---|---|---|---|---|
| 100x | 140x | 0.88 | 39 | 5.03 | 0.46% | −$1.36 |
| 100x | 140x | 0.92 | 60 | 5.34 | 0.37% | −$1.57 |
| 100x | 140x | 0.95 | 97 | 5.72 | 0.27% | −$1.81 |
| 250x | 400x | 0.88 | 47 | 6.06 | 0.15% | −$1.55 |
| 250x | 400x | 0.92 | 72 | 6.41 | 0.12% | −$1.74 |
| 500x | 1,000x | 0.88 | 55 | 7.10 | 0.05% | −$1.87 |
| 500x | 1,000x | 0.92 | 83 | 7.39 | 0.04% | −$1.95 |
| 1,000x | 3,000x | 0.88 | 63 | 8.13 | 0.02% | −$2.08 |
| 1,000x | 3,000x | 0.92 | 97 | 8.63 | 0.01% | −$2.20 |

**Reading.**

- Expected misses grow like ln(fair multiple) (CLA-357: misses ≈ ln M), and they grow faster at higher leg prices because each leg's half-spread is a larger share of what it buys. That is the κ effect: at a constant 0.9c over the mid, 88c legs reach a rung with fewer misses than 95c legs.
- The loss per ticket comes from the RFQ haircut (posted/fair) and the ask-over-mid spread. No leg rule can remove either.
- A model-driven leg choice would add risk without information (§2).

### 4.2 Building one 250x ticket (illustrative legs; mechanics only, not a recommendation)

Suppose a pool has these candidate NBA and NHL legs (illustrative prices):

| # | Leg | Side | Ask | Bid | Mid | Width | Notes |
|---|---|---|---|---|---|---|---|
| 1 | Star A PTS 15+ `*PROT` | YES | 0.97 | 0.96 | 0.965 | 1c | Protected, 96c+ |
| 2 | Star A PTS 20+ `*PROT` | YES | 0.93 | 0.92 | 0.925 | 1c | Same player, tighter rung |
| 3 | Star B REB 6+ `*PROT` | YES | 0.94 | 0.93 | 0.935 | 1c | Protected, under 96c |
| 4 | Star B REB 4+ `*PROT` | YES | 0.97 | 0.96 | 0.965 | 1c | Protected, 96c+ |
| 5 | Player C AST 4+ (standard) | YES | 0.91 | 0.90 | 0.905 | 1c | Not `*PROT` |
| 6 | Team D wins | YES | 0.88 | 0.86 | 0.870 | 2c | Winning-side anchor |
| 7 | NHL game E total ≥ 10 | NO | 0.93 | 0.91 | 0.920 | 2c | Booster; prior 0.925 |
| 8 | Player F PTS 10+ `*PROT` (game E's sport, other game) | YES | 0.99 | 0.97 | 0.980 | 2c | 98c+ |
| 9 | Player G 3PT 1+ `*PROT` | YES | 0.96 | 0.92 | 0.940 | 4c | Width 4c |
| 10 | Player H PTS 25+ | NO | 0.90 | 0.88 | 0.890 | 2c | Player NO ceiling |

Applying the rules:

- **#10 rejected (G0.4):** a player NO ceiling is banned.
- **#5 rejected (G0.3):** a YES player prop that is not `*PROT`. It is not swapped for an unprotected equivalent.
- **#2 and #3 rejected (G1.3):** `*PROT` YES under 96c. For Star B the safer rung #4 is admitted instead. For Star A, #1 is already the safer rung. If #1 were at its wave exposure cap (G2.4), the builder would switch to another player, never to #2 (G0.5).
- **#8 rejected (G1.4):** 98c+ ask.
- **#9 admitted as a core leg only (G1.2):** width 4c is within 5c but not anchor-grade.
- **#7 admitted as a booster** (ask 0.93 ≤ 0.94, goalies and referees checked). Game E then hosts no other leg (G2.3). Its goalie prior is ignored (G3.2).
- **#6 admitted as an anchor** (width 2c).
- **κ ranking** of the survivors (higher first): #6 ln(0.88)/ln(0.870) = 0.918; #7 ln(0.93)/ln(0.92) = 0.870; #1 and #4 ln(0.97)/ln(0.965) = 0.854; #9 ln(0.96)/ln(0.94) = 0.660. Order: #6, #7, #1/#4, then #9 last (its 4c width costs it the most multiple per unit of win probability). The builder keeps adding legs from other games until Π(1/ask) reaches about 400x (fair for a posted 250x), then requests the RFQ.
- **Topic-A shadow fields** (`qd`, `mtr`, `l10`, `p_n1`) are written to the snapshot for all ten candidates, including the rejected ones, so the forward tests can score them without selection bias.

### 4.3 What a sub-96c `*PROT` leg costs

A placed `*PROT` YES at 93c hits about ask², 0.865 (CLA-369), where a calibrated 93c leg hits about 0.921. Each one multiplies the ticket's win probability by 0.865/0.921 = 0.939 at the same multiple. Ten of them multiply it by 0.534, roughly halving the ticket's chance. This is the largest leak found on real tickets (CLA-364: 116 misses against 73.6 expected), and it is why G1.3 is a hard gate rather than a ranking penalty.

### 4.4 NHL goalie trigger (G3.1)

On a ticket with "Team J to score 3+" (YES, mid 0.88), the opponent's `p_n1 = 0.22` means its backup is likely. The rule does not raise the leg's probability. It requires the starter to be confirmed before placement. If confirmation is not out by the build time, the leg is dropped and the builder takes the next κ-ranked leg from a different game. A Team J game NO Over 9.5 booster on the same night is unaffected (G3.2).

### 4.5 Dabble slip

A 19-leg NBA+NHL candidate list at 12:30 PM PT: rank by no-vig, keep one per player and at most 2 per game, and hold the 5 NHL candidates until the ~2:30 PM goalie reports. After the reports, re-rank and take exactly 16. If an NHL leg's goalie flips to a backup and the leg is a team-goals or opponent-scoring leg, drop it and promote the 17th-ranked leg so the count stays 16. Topic-A fields appear on the slip as annotations ("L10 9/10", "min trend −1.2") and change nothing.

## 5. Prototype (Python specification; not executed in this session)

`python3` was refused here, so this is a reference for the builder and audit owners. It matches the jq rules in §3, but it has not been run or desk-checked against fixtures.

```python
import math

CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
FAIR_FOR_POSTED = {100: 140, 250: 400, 500: 1000, 1000: 3000}   # CLA-369 rung map

def mid(leg):
    return (leg["bid"] + leg["ask"]) / 2.0

def gate(leg, role, live_kalshi=True):
    """Return a list of failure codes; an empty list means admitted. role is 'anchor' | 'core' | 'booster'."""
    f = []
    if leg["sport"] not in CORE: f.append("G0.1_SPORT")
    if live_kalshi and leg["sport"] == "NCAAB": f.append("G0.1_NCAAB_LIVE")
    if leg["is_player_prop"] and leg["side"] == "yes" and not leg["is_prot"]: f.append("G0.3_PROT_REQUIRED")
    if leg["is_player_prop"] and leg["side"] == "no" and leg["rung_kind"] == "at_least": f.append("G0.4_NO_CEILING")
    w = leg["ask"] - leg["bid"]
    if w >= 0.055: f.append("G1.2_WIDE")                       # 6c or more (float-safe at 5c)
    if role == "anchor" and w > 0.025: f.append("G1.2_ANCHOR_WIDTH")
    if leg["is_prot"] and leg["side"] == "yes" and leg["ask"] < 0.96 - 1e-9: f.append("G1.3_PROT_UNDER_96")
    if leg["ask"] >= 0.98 - 1e-9: f.append("G1.4_98C")
    if mid(leg) < 0.85: f.append("G1.1_BELOW_BAND")
    if leg["sport"] == "NHL" and leg.get("team_goals_leg") and leg.get("p_n1", 1.0) < 0.70 \
            and not leg.get("goalie_confirmed"):
        f.append("G3.1_GOALIE_UNCONFIRMED")
    return f

def kappa(leg):
    m = mid(leg)
    return math.log(leg["ask"]) / math.log(m)

def build_ticket(pool, posted, used_players_in_wave, wave_size):
    need = FAIR_FOR_POSTED[posted]
    ok = [l for l in pool if not gate(l, l["role"])]
    ok.sort(key=kappa, reverse=True)                                             # highest κ first
    t, players, per_game, booster_games, mult = [], set(), {}, set(), 1.0
    for l in ok:
        g, p = l["game"], l.get("player")
        if p and p in players: continue                                          # G2.1
        if p and used_players_in_wave.get(p, 0) >= wave_size / 2: continue       # G2.4, then switch players (G0.5)
        if per_game.get(g, 0) >= 3: continue                                     # G2.2
        if g in booster_games: continue                                          # G2.3
        if l["role"] == "booster" and per_game.get(g, 0) > 0: continue           # G2.3
        t.append(l); mult /= l["ask"]
        per_game[g] = per_game.get(g, 0) + 1
        if p: players.add(p)
        if l["role"] == "booster": booster_games.add(g)
        if mult >= need: break
    return t if mult >= need else None        # infeasible: report it; never relax G0/G1 to reach the rung
```

Two notes on the code:

- G0.5 is enforced by construction: the builder never looks at a tighter rung of a player who was skipped for exposure, because each player's candidate is pre-reduced to its safest admitted rung before ranking (the `pool` contract).
- Topic-A fields never enter `gate`, `kappa` or `build_ticket`. They are only written to the snapshot (§6).

## 6. Shadow-output schema

One JSONL record per candidate leg per build, including rejected legs. It extends `cla280.modeling_features.leg.v1` (CLA-280 §5.1) and joins on `leg_id = TICKER:side`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | `"cla378.legsel.leg.v1"` | |
| `shadow_only`, `promotion_state` | `true`, `"shadow"` | Consumers must stay `log_only` |
| `built_at`, `slate_date`, `venue`, `sport` | ISO-UTC, date, `kalshi`/`dabble`, core six | |
| `leg_id`, `ticker`, `side`, `role` | str, str, `yes`/`no`/`more`/`less`, `anchor`/`core`/`booster` | |
| `player_key`, `game_key`, `is_player_prop`, `is_prot`, `rung_kind` | | `rung_kind` ∈ {`at_least`, `team_total`, `game_total`, `spread`, `moneyline`} |
| `ask`, `bid`, `mid`, `width`, `kappa` | float | Same-side quote at build |
| `gate_fail` | list of codes from §5 | Empty means admitted |
| `selected`, `ticket_label`, `rung_posted` | bool, str, int | |
| `feat.fps`, `feat.qd`, `feat.cz`, `feat.mtr`, `feat.l10`, `feat.n_prior`, `feat.box_through` | numbers or null | Definitions in §2 |
| `feat.p_n1`, `feat.goalie_confirmed` | float, bool (NHL only) | CLA-280 F4 |
| `flags` | subset of {`DATA_GAP`, `ROTATION_CROWDED`, `GOALIE_LIKELY_BACKUP`, `GOALIE_START_UNCERTAIN`, `MIN_DOWN`, `MODEL_DISSENT`} | `MIN_DOWN` = `m2 < mf − 3` |
| `y`, `graded_at` | null until settlement | Filled by the post-mortem only |

Validation rules: reject any record whose sport is outside the core six, whose `promotion_state` is not `"shadow"` while any consumer is not `log_only`, or whose `gate_fail` contains an unknown code.

## 7. Promotion criteria and sealed forward tests

Nothing in this brief is promoted. These tests use legs from Dec 27, 2026 onward and are scored once, after settlement. The thresholds below are fixed now and must not be tuned on the test data.

| Id | Hypothesis | Population | Pass bar |
|---|---|---|---|
| F1 | `mtr` top-half beats bottom-half within cells (§2.1) | Tight NBA legs at mid ≥ 0.85, 10+ new slates | top − bottom ≥ +1.5 pp, t ≥ 3.0, same sign both halves, n ≥ 1,500 per arm |
| F2 | `*PROT` YES under 96c keeps under-hitting (re-confirms G1.3) | Placed or tracked `*PROT` YES, 90–96c | hit − mid ≤ −3 pp with t ≤ −3. If it fails, G1.3 is reviewed with Blaine, not relaxed automatically. |
| F3 | Dabble "Less" leads (§2.3) | Graded Dabble NBA Less legs with `MIN_DOWN` or `qd ≤ −0.10` | Paper-tested on single legs first: hit − no-vig ≥ +3 pp, t ≥ 3, n ≥ 150 |
| F4 | Rebound floors at 88–95c out-hit the mid (§2.2) | NBA REB YES rungs at 88–95c, tight | hit − mid ≥ +1.5 pp, t ≥ 3, n ≥ 500 |
| F5 | NHL goalie trigger reduces team-goals misses | NHL team-goals legs with `p_n1 < 0.70` | Unconfirmed-goalie legs hit ≥ 3 pp under the mid, t ≥ 3 |
| F6 | Per-stat model as a leg probability (CLA-280 promotion rule) | As CLA-280 §7.1 | Forward paired Brier `p_blend − mid` with t ≤ −3.0 |

**General promotion requirements (all needed):**

- A forward t-stat of at least 3.0 on data not used to set the threshold.
- One untouched holdout block.
- A paper test on single contracts first.
- Every look recorded in the multiple-testing ledger.
- Blaine's explicit yes before any live parlay, Dabble slip or live model change.

## 8. Multiple-testing ledger (this brief)

| Look | Count | Promoted |
|---|---|---|
| §2.1 median splits: 5 features × (pooled, two halves, YES, NO) | 5 (one per feature; halves and sides are diagnostics of the same look) | 0 |
| §2.2 ladder bands: 6 bands, plus 24 series × band cells reported as diagnostics | 6 | 0 |
| §2.3 candidate flags | 6 | 0 |
| §4 worked arithmetic | 0 (no hypothesis) | — |
| Rule thresholds taken from earlier briefs (not refit here) | 0 new | — |
| Forward tests F1–F6 registered | 5 new (F6 is CLA-280's) | — |
| **Total new looks** | **22** (17 tested + 5 registered) | **0** |

## 9. Verified, hypotheses and not verified

- **Verified (re-runnable programs and check values in `CLA-378_scripts/README.md`):**
  - Every number in §2 and §4.1.
  - The panel join (5,810 legs, 4,701 with minutes features).
  - The Dabble 16-leg arithmetic.
- **Taken from earlier briefs, not re-run here:** every value cited to CLA-189, 280, 356, 357, 359, 360, 361, 362, 363, 364 and 369, including the RFQ rung map, the `*PROT` hit rates, the κ replays and the NHL goalie prior.
- **Hypotheses (untested conventions):**
  - G2.3 booster isolation.
  - G2.4's one-half wave share.
  - G3.3's 7-day box-staleness trigger.
  - The `ROTATION_CROWDED` threshold as a roster-data warning.
- **Not verified:**
  - Topic-A features on `*PROT` legs. The NBA tracker panel has no `*PROT` tickers (CLA-189 trap), so §2 covers standard legs only. The `*PROT` evidence comes from placed-leg ledgers in other briefs.
  - Topic-A features for NFL, NCAAF and MLB.
  - Talent-adjusted xG (A3).
  - The §5 Python, which was not executed.
- **Data caveats:**
  - `legs_feat.jsonl` NO rows are player NO on "X+" rungs, which are banned on tickets. The NO-side results inform Dabble "Less" picks and calibration only.
  - Box rows skip Nov 18–30 (CLA-189), so half-lives in "games" skip those games.
