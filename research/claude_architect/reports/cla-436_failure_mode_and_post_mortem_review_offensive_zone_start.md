# CLA-436 — Failure-Mode and Post-Mortem Review: Offensive-Zone Start % (NHL-09)

**Author:** Claude Architect, Worker 3 · **Written:** December 27, 2026, 10:16–10:50 PM PT · **Status:** research, shadow and spec only. No bets, RFQs, production edits, daemon restarts or commits.
**Personas:** Devon (Builder) wrote the vetoes and the prototype. Maya (Red-Team Auditor) wrote the "Maya" notes, which list what breaks each claim.
**Sport scope:** NHL only. Offensive-zone start % is an NHL-only statistic (catalog row NHL-09, `research/discovery/niche_micro_stats_catalog.md:79`). No other sport appears in this review.
**Holdout:** every graded game is dated December 26, 2026 or earlier. No result from December 27 onward was opened.

---

## 0. Verdict (read this first)

1. **Offensive-zone deployment did not cause the failures on our placed NHL legs.** Across 1,084 unique placed NHL player NO legs, the as-of zone-start tier has no gradient against the ask. Results minus the ask, in points:

   | Tier | Gap vs ask | Legs |
   |---|---|---|
   | Low | +2.3 ± 2.3 | 191 |
   | Middle | +0.8 ± 1.8 | 389 |
   | High | +1.2 ± 1.9 | 504 |

   Errors are clustered by game. The ask is calibrated in every tier; the Brier score of the ask is 0.1057. [V]

2. **No zone-start veto would have helped much, and no fix is promoted.** The two-sided counterfactual swaps each flagged leg for a different player whose hit chance equals that leg's ask. Across 259 placed tickets carrying NHL legs ($346.77 staked, 4 won, $45.62 returned), the best veto adds 0.90 expected ticket wins (about $19). All of that comes from one $2.50 ticket.

   The broadest veto, dropping every high-tier player NO leg, *loses* 0.37 expected wins and $3.94. Every walk-forward calibration correction made the Brier score worse or left it flat. [V]

3. **The realised deployment shows no miss mechanism either.** The pre-game index correlates only 0.36 with the zone share a forward actually got in the game. Even after the fact, NO legs on forwards who got heavy offensive-zone use (share ≥ 0.70) *hit more often* than their ask: 91.8% against 84.1c (73 legs). Of 41 graded NO misses with enough zone data, **zero** were a "deployment surge" (a low- or middle-tier skater suddenly used offensively). [V]

4. **What did kill these tickets was ticket size and leg reuse, not zone deployment.** The median ticket had 32 legs, and 255 of 259 tickets lost. Of the 18 tickets that NHL legs alone sank with two or fewer misses:
   - 5 died on the same pair of Dec 3 legs: M. Bourque 2+ points NO and V. Dunn 2+ points NO, both at 88c and both middle-tier.
   - Only 1 of the 18 killing player legs was low-tier, against a 20% low-tier share of placed legs.

   The existing leg-reuse and wave-overlap rules already target this (the CLA-410 and CLA-424 post-mortems). [V]

5. **Three leads stay on the watch list, log only:**
   - **High-tier forwards on assist or goal NO ceilings:** −2.1 ± 3.3 against +5.5 ± 2.6 for low-tier forwards. The difference has z ≈ −1.8, and the walk-forward correction made Brier worse.
   - **Low-tier forwards at 85c+ on the tracked points universe:** −7.5 points, binomial z ≈ −2.3. This is the same in-sample window that produced CLA-157/247's S1 hypothesis, so it is not new evidence.
   - **Dabble "less" legs on high-tier skaters:** −8.9 ± 3.9 against the model. All of it comes from the October–November model (−13.1); December reads −1.1.

   None is near the forward t ≥ 3.0 promotion bar.

6. **Standing-order effects: none.**
   - Protected Picks stays on every Kalshi parlay, and *PROT stays mandatory on every YES player prop. Kalshi lists no NHL `*PROT` series (CLA-342), so NHL player YES legs remain off live tickets; the 116 historical NHL points YES ticket-legs analysed here are pre-rule history.
   - Dabble slips stay exactly 16 legs.
   - If a safer rung is at its exposure cap, switch to a different player; never drop to a tighter rung.
   - `prob_delta` stays 0 on every shadow row.

Evidence tags: **[V]** verified by a jq pass whose output is saved in `CLA-436_scripts/`; **[P]** prior-report figure, not recomputed; **[I]** inference.

---

## 1. Scope, data and leakage controls

### 1.1 Sources (all read-only, no SQLite)

| Extract | Rows | Origin | Use |
|---|---|---|---|
| `CLA-429_scripts/legs429.jsonl` | 3,754 | Every NHL ticket-leg on the 568 graded tickets of `CLA-295_scripts/full_audit_graded.jsonl` (259 tickets carry NHL legs) | Placed legs: ticker, side, ask, outcome, game, teams, placement epoch |
| `CLA-247_scripts/idx247.jsonl` | 21,600 | As-of zone-start index replay for every skater-game Sep 29–Dec 22 (index computed from strictly prior games) | Player index `i`, position group, realised zone counts `R` |
| `CLA-247_scripts/kl247_hist.jsonl`, `kl247_dec26.jsonl` | 2,136 + 299 | Kalshi `KXNHLPTS` tracker legs with last pre-game quote and grade | Ticker-token → player id; passed-leg universe |
| `CLA-157_scripts/gm157.jsonl` | 600 | Game table with as-of team zone features (`toz`, `ooz`) | Team zone-share edge for game legs ≤ Dec 22 |
| `CLA-247_scripts/state247_20261226.jsonl` | 1,052 | As-of state at cutoff Dec 26 (data through Dec 22) | Team zone share for Dec 26 game legs (marked stale) |
| `research/nhl/cos050_cos051_2026-12-22/phys/box/*.json` | 600 games | NHL box scores | Fallback token map (team + initial + surname + jersey) for 427 of 440 legs the tracker map missed |
| `CLA-157_scripts/dab157.jsonl` | 451 (411 graded with tier) | Dabble NHL legs Oct 28–Dec 17 with model probability `pf` | Dabble 16-leg review |
| `CLA-295_scripts/full_audit_graded.jsonl` | 568 tickets | Graded ticket audit | Per-ticket miss counts (all sports) |
| `data/real_kalshi_combos.jsonl` | 604 tickets | Combo ledger | Cost (`actual_allin_cost`/`cost`) and potential payout (`contracts`) per ticket |

### 1.2 Leakage controls

- The player index on a leg is the value **before** that game. It is `idx247.i` for a same-date row (`zst = SAME`, 3,064 ticket-legs), or the last earlier row when the game date has no play-by-play (`zst = STALE`, 57 ticket-legs, including the 21 Dec 26 player legs).
- Team edge uses `gm157` as-of fields (at least 5 prior games per team), or the Dec 22 state for Dec 26.
- The realised zone counts `zR` are used **only** in the post-mortem classes (§7), never in a pre-bet flag.
- Tercile cuts (−0.033, +0.057) and the ±0.03 team-edge band are the frozen CLA-157/247/342 values; nothing was re-tuned here.
- Walk-forward corrections use only legs on strictly earlier game dates.

### 1.3 Coverage

| Status | Ticket-legs |
|---|---|
| Player leg with same-date index (`SAME`) | 3,064 |
| Player leg with stale index (`STALE`) | 57 |
| Player leg, token not mapped (`NO_TOKEN`) | 13 (6 unique tokens) |
| Player leg, mapped but no index row (`NO_IDX`) | 1 |
| Game leg (`GAME`) | 619 |
| Team edge available (any leg) | 3,724 of 3,754 |

Validation: across 515 games, the home team edge (`toz − ooz`) correlates +0.24 with the home goal margin, with SD 0.057. That matches CLA-342's SD and confirms the sign. [V]

---

## 2. Feature definitions (exact)

| Feature | Definition |
|---|---|
| `ozs_idx` | CLA-247 index. A skater's 5-on-5 offensive-zone share comes from the "twin": end-zone faceoffs after which the skater is named in an event within 40 s, with the zone flipped to the skater's team. The as-of league position mean is subtracted, and the result is shrunk toward last season's MoneyPuck share minus its mean with K = 30: `idx = n/(n+30)·(twin − μ_pos) + 30/(n+30)·(prior − μ_prior)`, using strictly earlier games only. |
| `ozs_tier` | 0 if `idx < −0.033`, 1 if `idx < +0.057`, else 2 (unrounded index). |
| `pos_group` | `F` or `D` from the index row. |
| `team_edge` | The team's as-of offensive share of its own end-zone faceoffs minus the opponent's (≥ 5 prior games each). For a leg on team X: `te = edge_home` if X is home, else `−edge_home`. |
| `needed_edge` | Team legs only (`KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTEAMTOTAL`): `te` for YES, `−te` for NO. That is the edge of the side the leg needs. |
| `edge_label` | `AGAINST_EDGE` if `needed_edge ≤ −0.03`, `WITH_EDGE` if `≥ +0.03`, else `FLAT`; `na` for totals and player legs. |
| `rs` (post-mortem only) | Realised offensive share in that game, `zR[0] / (zR[0] + zR[1])`, needing at least 5 end-zone credits. |

---

## 3. Failure inventory (placed NHL ticket-legs)

| Series | Side | Ticket-legs | Misses | Miss rate |
|---|---|---|---|---|
| KXNHLPTS | NO | 1,723 | 257 | 14.9% |
| KXNHLPTS | YES | 116 | 39 | 33.6% |
| KXNHLGOAL | NO | 1,028 | 107 | 10.4% |
| KXNHLAST | NO | 266 | 43 | 16.2% |
| KXNHLSPREAD | NO | 231 | 53 | 22.9% |
| KXNHLTOTAL | NO / YES | 162 / 100 | 26 / 11 | 16.0% / 11.0% |
| KXNHLGAME | YES / NO | 92 / 5 | 38 / 0 | 41.3% / 0% |
| KXNHLTEAMTOTAL | YES / NO | 17 / 12 | 3 / 1 | 17.6% / 8.3% |
| KXNHLGOAL | YES | 2 | 2 | 100% |

Totals: 3,754 ticket-legs on 259 tickets, with 3,135 hits, 580 misses and 39 voids. The tickets cost $346.77; 4 won and returned $45.62. The median ticket had 32 legs. Tickets by number of misses (all sports): 0: 4 · 1: 10 · 2: 23 · 3: 21 · 4: 43 · 5+: 158. Of the 10 one-miss tickets, 6 were sunk by an NHL leg. [V] (`res_E_counterfactual.json`, `res_K_near_miss.json`)

---

## 4. Tier panels: placed legs against the ask

Unique legs (`group_by(ticker)`, ask averaged across tickets). Gap = hit rate − mean ask, in points. Errors are game-clustered (cluster = game date + both teams). File: `res_A_tier_panels.json`, `res_B_pooled_no.json`. [V]

### 4.1 By series × side × position (unique legs)

| Cell | All | Tier 0 (low) | Tier 1 | Tier 2 (high) |
|---|---|---|---|---|
| PTS NO · F | 677: +2.7 ± 1.6 | 97: +2.4 ± 3.7 | 248: +1.5 ± 2.4 | 332: +3.6 ± 2.2 |
| PTS NO · D | 138: −3.6 ± 3.2 | 21: +2.0 ± 6.4 | 51: −5.4 ± 5.1 | 66: −4.0 ± 4.8 |
| GOAL NO · F | 132: +5.1 ± 2.0 | 39: +5.2 ± 3.0 | 44: +7.6 ± 2.9 | 49: +2.9 ± 3.8 |
| GOAL NO · D | 68: −2.3 ± 4.1 | 24: −1.1 ± 6.0 | 25: +0.2 ± 4.5 | 19: −7.1 ± 11.2 |
| AST NO · F | 52: −6.8 ± 5.0 | 5: +7.7 | 14: −5.6 ± 7.8 | 33: −9.4 ± 5.8 |
| AST NO · D | 17: −8.6 ± 7.6 | 5 | 7 | 5 |
| PTS YES · F | 41: −5.3 ± 7.3 | 1 | 14: +13.8 ± 10.3 | 26: −16.0 ± 10.8 |
| PTS YES · D | 8: +31.8 | 2 | 3 | 3 |

### 4.2 Pooled player NO legs

| Slice | All | Tier 0 | Tier 1 | Tier 2 |
|---|---|---|---|---|
| All NO (F + D) | 1,084: +1.2 ± 1.3 | 191: +2.3 ± 2.3 | 389: +0.8 ± 1.8 | 504: +1.2 ± 1.9 |
| Forwards | 861: +2.5 ± 1.3 | 141: +3.4 ± 2.6 | 306: +2.1 ± 2.0 | 414: +2.5 ± 1.9 |
| Forwards, ask ≥ 90c | 258: +2.3 ± 1.5 | 52: +0.1 ± 3.5 | 84: +4.1 ± 2.1 | 122: +1.9 ± 2.1 |
| Forwards, ask 85–90c | 307: +3.3 ± 1.6 | 57: +2.1 ± 4.9 | 124: +5.4 ± 2.3 | 126: +1.7 ± 2.6 |
| **S1** (PTS NO, F, ask ≥ 90c) | 162: +3.2 ± 1.7 | **27: −2.8 ± 6.0** | 57: +4.6 ± 2.5 | 78: +4.3 ± 2.7 |
| AST + GOAL NO, F | 184: +1.8 ± 2.3 | 44: +5.5 ± 2.6 | 58: +4.4 ± 2.8 | **82: −2.1 ± 3.3** |

### 4.3 Date blocks, forwards NO (the CLA-157 fading-week check)

| Block | All | Tier 0 | Tier 1 | Tier 2 |
|---|---|---|---|---|
| Oct–Nov | 339: +4.3 ± 1.9 | 50: +8.8 ± 2.8 | 125: −0.5 ± 3.7 | 164: +6.5 ± 2.4 |
| Dec 1–9 | 239: +0.2 ± 3.4 | 34: −0.6 ± 6.9 | 89: +1.9 ± 3.9 | 116: −0.8 ± 4.6 |
| Dec 10–21 | 243: +2.0 ± 1.5 | 49: −0.3 ± 4.6 | 82: +5.4 ± 2.2 | 112: +0.4 ± 3.2 |
| Dec 22–26 | 40: +3.9 ± 2.1 | 8: +8.6 | 10: +7.6 | 22: +0.5 ± 3.7 |

For assist and goal NO on forwards, high-tier players trail low-tier players in every block with more than 20 legs. In Dec 10–21 the high tier reads −0.2 ± 4.1 (63 legs) against +8.0 ± 2.6 (32). Dec 1–9 has only 20 such legs, nearly all in one game cluster, so its error is not estimable.

**Maya:**
- The cleanest-looking contrast is high- minus low-tier forwards on assist and goal NO: −7.6 points with an error of about 4.2, so z ≈ −1.8.
- It was chosen after looking at 16 cells, so its honest family-wise z is far below 1.8.
- The opposite-signed cell is points NO on forwards, where the high tier is the *best* (+3.6). That makes a single "high-tier players score more" story unlikely. The ask already prices deployment.

---

## 5. Calibration, Brier and walk-forward

### 5.1 Calibration by ask band × tier (unique player NO legs, 1,084) — `res_L_calibration.json` [V]

| Ask band | Tier 0: n, hit / ask, Brier | Tier 1 | Tier 2 |
|---|---|---|---|
| < 80c | 17: 76.5 / 73.4, 0.159 | 56: 66.1 / 74.0, 0.239 | 105: 75.2 / 73.9, 0.180 |
| 80–85c | 24: 95.8 / 82.6, 0.057 | 61: 83.6 / 82.3, 0.136 | 89: 84.3 / 82.2, 0.131 |
| 85–90c | 67: 89.6 / 87.3, 0.094 | 146: 89.0 / 87.4, 0.099 | 152: 87.5 / 87.2, 0.109 |
| 90–95c | 69: 91.3 / 91.9, 0.079 | 105: 96.2 / 92.0, 0.039 | 141: 93.6 / 92.0, 0.061 |
| 95c+ | 14: 92.9 / 95.6, 0.068 | 21: 95.2 / 95.7, 0.046 | 17: 94.1 / 95.6, 0.056 |

Overall Brier of the ask: 0.1057. The tier-0 90–95c cell is the only 85c+ cell below its ask (−0.6 points on 69 legs), which is noise-sized.

### 5.2 Walk-forward shift (CLA-240 rule) — `res_F_walkforward.json` [V]

For each game date, the rule takes the flagged legs on strictly earlier dates and computes `shift = logit((hits + 2)/(n + 4)) − logit(mean ask)`. The shift is zero until 20 prior legs exist; then `p = expit(logit(ask) + shift)`. ΔBrier = corrected − ask, over legs that received a non-zero shift (negative is better).

| Cell | Unique legs | Scored | Hit / ask | ΔBrier (± SE) | Verdict |
|---|---|---|---|---|---|
| W1 = S1 (PTS NO, F, tier 0, ask ≥ 90c) | 27 | 3 | 88.9 / 91.7 | +0.0292 ± 0.0032 | Worse (3 legs) |
| W2 (all player NO, F, tier 0) | 141 | 120 | 90.8 / 87.4 | −0.0003 ± 0.0023 | Flat |
| W3 (AST + GOAL NO, F, tier 2) | 82 | 50 | 86.6 / 88.7 | +0.0055 ± 0.0104 | Worse |
| W4 (all player NO, tier 2) | 504 | 453 | 86.3 / 85.2 | +0.0016 ± 0.0010 | Worse |
| W6 (PTS YES, F, tier 2) | 26 | 0 | 46.2 / 62.2 | — | Never reaches 20 prior legs |
| Control (all player NO, F, tier 1) | 306 | 270 | 87.9 / 85.9 | +0.0001 ± 0.0004 | Flat |

No cell improves on the ask.

---

## 6. Game legs and team zone-share edge — `res_D_game_edge.json` [V]

Unique game legs, game-clustered errors.

| Series · side | All | Against edge | Flat | With edge |
|---|---|---|---|---|
| SPREAD NO | 76: −5.6 ± 4.8 | 19: −11.8 ± 9.7 | 31: −1.4 ± 6.3 | 26: −6.0 ± 9.9 |
| GAME YES | 18: −10.8 ± 11.9 | 3 | 6 | 9: +8.4 ± 14.4 |
| Pooled team legs | — | 24: −9.5 ± 9.3 | 43: −4.9 ± 4.7 | 41: −3.7 ± 9.9 |
| TOTAL NO (by abs edge) | 72: −2.3 ± 5.0 | — | < 0.03: 30, −4.0 ± 7.7 | ≥ 0.03: 42, −1.1 ± 6.6 |
| TOTAL YES (by abs edge) | 55: +4.9 ± 5.0 | — | < 0.03: 21, +5.2 | ≥ 0.03: 34, +4.7 |

- Spread NO legs as a whole under-hit their ask by 5.6 points across all edge labels, so the shortfall is not about zone edge.
- Against-edge team legs read worst, but with 24 legs and an error of 9.3, the result is within noise.
- CLA-342 found the edge correlates 0.60 with the moneyline [P], and its residual favourite lead failed walk-forward.
- **Tail-total boosters:** the absolute team edge sorts nothing on totals (−1.1 against −4.0 on NO). This repeats CLA-157's null [P].

---

## 7. Mechanism: did realised deployment cause misses? — `res_H_miss_attr.json`, `res_C_mechanism.json` [V]

This section uses realised zone counts, so it is a post-mortem only: nothing here is available before the bet. Sample: unique priced player NO legs with ≥ 5 realised end-zone credits, Oct 13–Dec 22 (305 legs, 41 misses).

| Realised split | Legs | Hit rate | Mean ask |
|---|---|---|---|
| Realised offensive share ≥ 0.70 | 73 | **91.8%** | 84.1c |
| Share < 0.70 | 232 | 84.9% | 84.8c |
| Share < 0.40 | 70 | 82.9% | 85.6c |
| "Deployment surge" (share ≥ 0.70 and as-of tier 0–1) | 33 | **100%** | 85.2c |

**Miss classes for the 41 misses:**

| Class | Misses |
|---|---|
| `DEPLOYMENT_SURGE` | 0 |
| `SHELTERED_AS_EXPECTED` (tier 2, share ≥ 0.60) | 12 |
| `DEFENSIVE_DEPLOYMENT` (share < 0.40) | 12 |
| Neutral | 17 |

- Heavy realised offensive deployment goes with *more* NO-leg hits, not fewer.
- A plausible reason [I]: offensive-zone draws pile up when a team is chasing the game. Its depth skaters then get end-zone credit without scoring, while skaters on the leading team defend.
- The as-of index explains little of the realised share: r = 0.36 on 469 forward legs.
- Sensitivity: with a looser filter (≥ 3 credits, including unpriced legs; `res_C`), forward misses averaged a realised share of 0.596 against 0.555 for hits. That points the other way, so the realised-share direction is **not robust** in either sign.

On the ticket-leg basis (shadow rows, all 3,754 legs), the deployment-surge class missed 3 of 96 legs (3.1%), against a 14.5% miss rate for all player legs.

**Conclusion:** zone deployment is not the miss mechanism on our legs.

---

## 8. Two-sided ticket counterfactuals (dollars) — `res_E_counterfactual.json` [V]

**Method.**
- Each flagged leg is replaced by a different player whose hit chance equals the flagged leg's ask: a market-calibrated substitute, never a tighter rung on the same player.
- A ticket's new win chance is 0 if it has any unflagged miss (in any sport); otherwise it is the product of the flagged legs' asks.
- ΔEV(win) = Σ (new − old). Dollar Δ = Σ (new − old) × potential payout (`contracts`).
- This is two-sided: winners that carried a flagged leg lose (1 − p) of their payout.

| Veto | Tickets touched | Flagged ticket-legs | Of which missed | Winners touched | Lost tickets rescuable | ΔE[wins] | Δ$ (net) |
|---|---|---|---|---|---|---|---|
| V1 = S1: PTS NO, F, tier 0, ask ≥ 90c | 22 | 36 | 4 | 0 | 1 | +0.90 | **+$19.06** |
| V2: all player NO, F, tier 0 | 127 | 443 | 40 | 0 | 1 | +0.67 | +$14.26 |
| V3: AST + GOAL NO, F, tier 2 | 63 | 338 | 49 | 0 | 0 | 0.00 | $0.00 |
| V4: all player NO, tier 2 | 164 | 1,257 | 174 | 1 | 2 | **−0.37** | **−$3.94** |
| V5: team leg against edge | 49 | 69 | 22 | 1 | 1 | +0.60 | +$20.93 |
| V6: PTS YES, F, tier 2 | 17 | 65 | 28 | 0 | 1 | +0.06 | +$6.22 |

**Where the dollars come from:**
- **V1 and V2:** one ticket, `…VLX4FP3PG` (Dec 16, 19 legs, $2.50 cost, $21.18 payout). Its only miss was N. Roy (COL) 2+ points NO at 90c, index −0.135.
- **V5:** one ticket, `…I3VUA7QYZ` (Oct 15, $2.35 cost, $26.39 payout). Its killing leg, `KXNHLSPREAD-26OCT15UTAEDM-UTA2` NO, has **no recorded ask**, so the prototype imputed 0.90. The rescue rests on an imputed price on the second week of the season. On the other side, V5 costs winning ticket `…LNKOA6JIM` 0.21 of a $2.14 payout.
- **V4:** the cost is one winner, `…EF3OT736F` ($1.40 cost, $31.91 payout), which carried 7 high-tier NO legs. It falls to a 0.478 survival chance.

**Maya:** every positive line is a single ticket. A veto that "earns" $19 on one rescued $2.50 ticket out of 259 is anecdote, not evidence. None of the vetoes touches a meaningful share of the $346.77 staked.

---

## 9. Passed winners: the tracked universe — `res_G_universe.json` [V]

The universe is the `KXNHLPTS` tracker legs (Dec 3–21 and Dec 26) with a quote under 5c wide: 2,368 legs, 370 of them placed. The mid is (ask + bid)/2. Errors are binomial (not clustered), so treat them as lower bounds.

| Forwards, NO | Tier 0: placed / passed | Tier 1: placed / passed | Tier 2: placed / passed |
|---|---|---|---|
| Mid ≥ 90c | 3 legs, all hit / 70: 87.1 vs 92.0 (−4.8 ± 4.0) | 10, all hit / 109: −1.3 ± 2.8 | 10: 90.0 vs 91.9 / 123: +1.7 ± 2.2 |
| Mid 85–90c | 20: 70.0 vs 88.1 (−18.1 ± 10.2) / 53: −8.1 ± 5.6 | 41: +7.6 ± 3.4 / 105: −3.8 ± 3.6 | 42: −4.1 ± 5.8 / **138: +5.4 ± 2.2** |

- **Missed losers.** Across all 146 tracked low-tier forward NO legs at 85c+, the hit rate is 82.2% against a mean mid of 89.7c: −7.5 points, binomial z ≈ −2.3.
  - This is CLA-157/247's S1 lead, measured on the window that generated it (Dec 3–21).
  - On Dec 26, the first unseen slate, CLA-247 read +1.3 (15 of 16) [P].
  - The *placed* subset at 90c+ (3 legs) never showed the problem.
- **Passed winners.** High-tier forwards at 85–90c that we passed hit 92.8% against an 87.4c mid (+5.4 ± 2.2, 138 legs). Our placed high-tier legs at 85–90c read −4.1 ± 5.8. That gap belongs to the placer's selection, which uses kappa/waste ranking, and not to zone deployment. Inverting it would be a multiple-testing artefact on one window. [I]

---

## 10. Near-miss post-mortem: tickets that NHL legs alone sank — `res_K_near_miss.json` [V]

There are 18 tickets with two or fewer misses where every miss was an NHL leg. They contain 21 unique killing legs.

| Killing-leg tier (player legs) | Count | Share | Share of all placed player ticket-legs |
|---|---|---|---|
| Tier 0 | 1 (N. Roy) | 6% | 20% |
| Tier 1 | 9 | 50% | 37% |
| Tier 2 | 8 | 44% | 43% |

- **Leg reuse.** The same two Dec 3 legs killed five tickets: M. Bourque 2+ points NO (NSH, 88c, index +0.029) and V. Dunn 2+ points NO (SEA, 88c, +0.024). Together those tickets cost $4.95 and would have paid $145.13. Both legs are middle-tier and team-edge flat.
- **Stacked points NO on defencemen.** A. Fox and L. Hutson, both high-tier defencemen at 77–82c, killed `…KBA27V3MC` ($123.25 payout).
- **The rest.** Game legs (two spread NO, one total NO) and longshot goal YES legs.

**Conclusion:** zone tier is not over-represented among killing legs. The repeated failure is one leg pair spread across many tickets. That is a wave-overlap problem, already covered by the CLA-410/CLA-424 findings and the wave overlap cap in the leg-selection index.

---

## 11. Dabble 16-leg accuracy — `res_I_dabble.json`, `res_J_dabble_wf.json` [V]

Sample: 411 graded Dabble NHL legs with a tier (Oct 28–Dec 17, 31 dates; 372 were in 16-leg slips). Dabble prices are absent, so the comparison is against the model probability `pf`.

| Slice | Tier 0 | Tier 1 | Tier 2 |
|---|---|---|---|
| All "less" legs | 61: 70.5 vs 74.4 (−3.9 ± 5.8) | 119: +0.7 ± 4.0 | **150: 62.7 vs 71.6 (−8.9 ± 3.9)** |
| "Less" legs, model ≥ 0.90 | 8: all hit | 13: all hit | 9: all hit |
| Points less · F | 5 | 13: −5.4 | 35: −15.3 ± 8.4 |
| Shots less · F | 14: +4.6 | 28: −3.1 | 47: −9.9 ± 7.2 |

- **Split by period:** the tier-2 "less" gap is the October–November model (98 legs: 63.3 vs 76.4, −13.1). December (52 legs) reads 61.5 vs 62.6, −1.1.
- **Walk-forward:** the correction on tier-2 "less" legs makes Brier worse (+0.0134 ± 0.0152).
- **Takeaway:** this was early-season model over-confidence on sheltered scorers, already fixed in the current model. It is not a zone-start rule.
- **The legs Dabble actually depends on (model ≥ 0.90 "less" legs)** went 30 for 30 across all tiers. Keep exactly 16 legs and rank by probability, per CLA-392 [P].

---

## 12. Impact on the brief's priority areas

| Area | Finding | Action |
|---|---|---|
| Protected star floors (90%+ YES) | No NHL `*PROT` series on Kalshi [P]. 64% of NHL YES floor candidates are tier 2 [P], so the index cannot rank them. Historical points YES legs: tier 2 at −16.0 ± 10.8 on 26 legs (pre-rule history; walk-forward never armed) | None. *PROT stays mandatory on every YES player prop; NHL player YES legs stay off live tickets until a protected series exists |
| Right-tail breakouts | The realised surge class hit 100% on NO legs (§7). The index has no right-tail content [P CLA-157] | None |
| Independent extreme tail-total / spread boosters | Absolute team edge null on totals (§6). Against-edge spread NO legs −11.8 ± 9.7 on 19 legs, noise-sized | Log `edge_label` on every team leg (W5 watch) |
| Dabble 16-leg accuracy | Tier-2 "less" gap was an early-model artefact; walk-forward worse (§11) | None; slips stay exactly 16 legs |
| Combo multiplier efficiency | No veto moves more than one expected ticket win. The broad high-tier veto destroys a winner (§8) | None |
| Pre-bet / post-mortem auditing | Adopt the `cla436.ozs.leg.v1` shadow row (§13) so W1–W6 build forward evidence | Shadow only; `prob_delta = 0` |

**Fixes that would actually have raised hit rates on these tickets.** These are not zone-start fixes; they are listed so nobody credits zone start for them.
1. **Fewer legs per ticket.** The median was 32, and 255 of 259 tickets lost. A 32-leg ticket at an 87% mean leg rate wins about 1.2% of the time.
2. **Cross-ticket leg reuse.** One Dec 3 leg pair sank 5 tickets (§10).
3. **Points NO on defencemen** read −3.6 ± 3.2 on 138 unique legs (all tiers), and stacked same-slate defencemen killed a $123 ticket. Worth a dedicated position audit, not a zone rule [I].

---

## 13. Shadow-output schema: `cla436.ozs.leg.v1`

One row per proposed or placed NHL leg. It is written by the pre-bet audit and graded by the post-mortem. Example output for all 3,754 historical ticket-legs: `CLA-436_scripts/shadow_cla436_legs.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla436.ozs.leg.v1"` |
| `ticket`, `slate_date`, `game_date`, `leg_ticker`, `series`, `side`, `ask` | str / float | Identity and price at build time |
| `player_id`, `pos_group` | int / `F`,`D` | Null on game legs |
| `ozs_idx`, `ozs_tier` | float / 0–2 | As-of index and tier (§2) |
| `ozs_status` | enum | `SAME` (play-by-play through the prior day), `STALE` (last as-of value older than the prior game), `NO_TOKEN`, `NO_IDX`, `GAME` |
| `team_edge`, `needed_edge`, `edge_label` | float / float / enum | §2 |
| `watch` | object of 6 booleans | `W1_low_ozs_fwd_pts_no_90`, `W2_low_ozs_fwd_no`, `W3_high_ozs_fwd_ast_goal_no`, `W4_high_ozs_player_no`, `W5_team_leg_against_edge`, `W6_high_ozs_fwd_pts_yes` |
| `any_watch` | bool | Any watch set |
| `prob_delta` | float | **Always 0.0** until promotion |
| `action` | str | **Always `"none"`** until promotion |
| `outcome` | `hit`/`miss`/`void`/null | Filled by the post-mortem |
| `pm_class` | enum | Post-mortem only: `DEPLOYMENT_SURGE`, `SHELTERED_AS_EXPECTED`, `DEFENSIVE_DEPLOYMENT`, `NEUTRAL_DEPLOYMENT`, `THIN_REALISED_ZONE` (< 5 credits), `NO_REALISED_ZONE`, `GAME_LEG`, `VOID` |

**Historical shadow summary** (3,754 ticket-legs):
- Watch counts: W1 36 · W2 454 · W3 342 · W4 1,270 · W5 69 · W6 65.
- Miss `pm_class`: thin 294 · neutral 76 · sheltered 38 · defensive 35 · surge 3 · game 132 · no-zone 2.
- Hit `pm_class`: thin 1,861 · neutral 303 · defensive 187 · sheltered 172 · surge 93 · game 487 · no-zone 32.

## 14. Pseudocode and prototype

```
for leg in proposed_or_placed_nhl_legs(slate):
    p      = token_to_player(leg.ticker)          # tracker map, then box-score map (team+initial+surname+jersey, accents folded,
                                                  # Kalshi codes LA/NJ/SJ/TB <-> LAK/NJD/SJS/TBL)
    idx    = asof_index(p, before=leg.game_start) # strictly prior games; status SAME/STALE/NO_IDX
    tier   = 0 if idx < -0.033 else 1 if idx < 0.057 else 2
    edge   = asof_team_share(team) - asof_team_share(opp)          # >= 5 prior games each
    need   = (edge if side == "yes" else -edge) if series in TEAM_SERIES else None
    row    = {..., watch: W1..W6(leg, tier, need), prob_delta: 0.0, action: "none"}
    emit(row)                                     # shadow file only; never read by placer, gate or Dabble engine
after settlement:
    row.outcome  = grade(leg)
    row.pm_class = classify(realised_zone_counts(p, game), tier)   # post-mortem only
    append to forward ledger; re-score W1..W6 weekly (section 15)
```

The Python prototype is `CLA-436_scripts/cla436_ozs_postmortem.py`:
- `--selftest` runs 21 assertions on the pure functions.
- `replay` recomputes §4, §5.2 and §8 from the saved extracts.
- `annotate` emits shadow rows.

**It was not executed.** This runner allowed `python3 --version` but refused running the script. The jq passes recorded in `CLA-436_scripts/README.md` are the reference, and `shadow_cla436_legs.jsonl` was produced by the jq equivalent of `annotate`. Run `python3 cla436_ozs_postmortem.py --selftest` and the `replay` command before relying on the port.

## 15. Promotion and kill criteria

These apply only to forward data: game dates on or after the sealed December 27 holdout opens to research, scored after Backtest 05. Every look is counted in the multiple-testing ledger.

| Watch | Promote to a *veto with switch to another player* only if all hold | Kill if |
|---|---|---|
| W1 / W2 (low-tier forward NO) | ≥ 300 unique flagged legs at ask ≥ 85c on ≥ 25 forward dates; gap ≤ −3.0 with game-clustered **t ≤ −3.0**; negative in ≥ 3 of 4 consecutive date blocks; walk-forward ΔBrier < 0 with paired z ≤ −2; two-sided ticket counterfactual positive in dollars with ≥ 3 distinct rescued tickets; Blaine sign-off | Gap ≥ 0 after 150 forward legs |
| W3 (high-tier forward AST/GOAL NO) | Same thresholds | Gap ≥ 0 after 150 forward legs, or a tier-2-minus-tier-0 contrast of ≥ 0 |
| W5 (team leg against edge) | ≥ 200 unique team legs against edge; same t / Brier / counterfactual tests; the residual after a moneyline control must carry the effect | Gap ≥ −1 after 120 legs |
| W4, W6 | Not candidates (W4 hurts in the counterfactual; W6 is off-ticket under *PROT rules). Log only | — |

Sizing if anything is ever promoted: the existing rule in dollars, with Protected Picks on and *PROT YES only. A vetoed leg is replaced by a **different player**, never a tighter rung on the same player.

**Multiple-testing ledger entry (this brief):** about 35 looks.

| Looks | What |
|---|---|
| 16 | Tier cells (§4) |
| 6 | Walk-forward tests |
| 6 | Counterfactual vetoes |
| 5 | Game-edge cells |
| 6 | Universe cells |
| 4 | Dabble cells |
| 3 | Ex-post mechanism splits |

Best |z|: Dabble tier-2 "less" 2.3, universe tier-0 at 85c+ 2.3 (binomial), AST/GOAL tier-2 minus tier-0 1.8. The Bonferroni threshold at 35 looks is |z| ≈ 3.2, so **no finding survives.**

## 16. Limitations

- One season and 41 graded dates. 259 tickets, but only 4 winners, so ticket-level counterfactuals are anecdotal by construction.
- Play-by-play ends Dec 22. The 57 `STALE` legs (including all 21 Dec 26 player legs) use the last pre-Dec 22 index, which shifts by a few thousandths per missing game [P CLA-247].
- 13 ticket-legs (6 tokens: B. Jones CGY, F. Hallander EDM, D. Jiricek PHI, D. But UTA, C. Reinhardt VAN, J. Quillan VAN) are unmapped.
- The universe table uses binomial errors; tracker legs on the same game are correlated, so its true errors are larger.
- Ticket costs take the maximum of `actual_allin_cost` and `cost` across ledger rows, and payouts are `contracts` × $1 before fees.
- The Python prototype is unexecuted (§14).

## 17. Files (`research/claude_architect/reports/CLA-436_scripts/`)

| File | Content |
|---|---|
| `legs436.jsonl` | 3,754 placed NHL ticket-legs with `p`, `zi`, `zt`, `pg`, `zst`, `zR`, `eh`, `te` (build program in README) |
| `boxtok.json` | Ticker-token → player id from 600 box scores |
| `tk436.jsonl` | 568 graded tickets: misses, voids, ask product |
| `cost436.jsonl` | 604 ledger tickets: cost, potential payout |
| `res_A_tier_panels.json` … `res_L_calibration.json` | One file per analysis pass (§4–§11) |
| `shadow_cla436_legs.jsonl` | `cla436.ozs.leg.v1` rows for every historical leg |
| `cla436_ozs_postmortem.py` | Prototype (unexecuted) |
| `README.md` | Exact programs and definitions |
