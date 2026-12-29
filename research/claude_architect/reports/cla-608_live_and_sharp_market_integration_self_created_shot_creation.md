# CLA-608 — Live and sharp-market integration: self-created shot creation and efficiency (catalog NBA-07)

Claude Architect, Worker 3. Written 2026-12-28 (PT). Research, spec and prototype only: no bet placed, no RFQ, no production code edited, no daemon touched, no SQLite database opened, nothing committed or pushed. No outcome for a game on or after 2026-12-27 was read; the newest graded game is 2026-12-25.

Personas: **Devon** built the joins, cells and gate. **Maya** wrote the red-team section (§9). Every number below was computed with inline `jq` over files in `research/claude_architect/reports/CLA-608_scripts/` (see its README for the programs). The Python gate was written but **not executed**, because python3 needs approval in this runner.

---

## 0. Bottom line

1. **Steam, line moves and creator-out news do not change the probability of a self-creation-tiered NBA points leg beyond what the last Kalshi mid already says.** On 2,563 graded Kalshi points legs (88 games, Dec 3–25), the last pre-tip mid is calibrated on both sides (YES 79.4 hit vs 80.0 mid; NO 82.3 vs 82.1). Kalshi 2c moves since T-6h, DraftKings total and spread moves, and Out news on the team's top self-creator all leave the residual against the last mid within about 1–2 standard errors. **Rule: news and steam trigger a re-quote and never a probability shift.** This agrees with CLA-113, CLA-602 and CLA-329/330.
2. **The useful part of the topic is timing and gating, not boosting.** Three gates are worth wiring as shadow vetoes:
   - **Stale quote.** If the last quote is more than 6 hours before tip, re-quote. In-sample these legs ran −2.3 pp versus the mid; in the Dec 15–25 test half they ran −12 pp (65.7 hit vs 77.7 mid, 35 legs).
   - **News after quote.** If a teammate's Out was stamped after the last quote (or within 20 minutes of it), re-quote.
   - **Wide quote.** If the width is over 5c, veto (CLA-125 rule; reconfirmed here).
3. **One consistent shadow lead, which does not meet the promotion bar.** *Low-creator NO ceilings are under-priced* (`LC_NO`: players with `sc36 < 2.6`, i.e. finishers and role scorers). They beat their reference in every context tested:
   - pregame: +2.6 ± 1.3 pp, 659 legs, 93 players; +1.6 in the early half, +3.8 in the late half
   - creator out: +6.7 ± 3.1 pp
   - halftime: +2.2 ± 1.1 pp against our model
   - trailing by 15+ at halftime: +7.1 ± 1.7 pp

   Walk-forward t is 1.6 pregame, 2.37 at halftime and 2.55 for trailing by 15+. **None reach t ≥ 3.** Kalshi bans player NO ceilings, so even if promoted this lead could only be used as **(a) a Dabble "Less" ranking input** and **(b) a veto on right-tail YES breakout legs for low creators** ("finishers do not inherit vacated creation"). Mechanism: CLA-330 showed that low-creation teammates score only +0.07 points when the primary creator sits, while high/mid creators gain +2.3 to +3.0.
4. **Live state.** A simple normal second-half re-price is calibrated for points: YES 69.7 rated vs 69.6 hit (608 open legs), NO 82.8 vs 83.4 (1,642). It is a sound base for live auditing and post-mortems. The cash-out lock stays OFF. One script cell was large in-sample but did not survive walk-forward: high-creator YES floors when their team leads by 15+ at the half hit 53.1% vs 72.4% rated (−19.2 ± 7.9, 32 legs). The test half points the same way (55.6 vs 72.5, 18 legs), but shrinkage leaves t 1.2. It is logged as `STAR_BLOWOUT_SIT_RISK`.
5. **Nothing is promoted.** About 200 cells were looked at; at |z| ≥ 2, chance alone would produce about 10 of them. Every lead goes to the shadow feed, schema `cla608.nba07.live.v1`. §8 has the promotion criteria.

---

## 1. Data and joins (everything strictly as-of)

| Step | Source (read-only) | Output | Rows |
|---|---|---|---:|
| Kalshi points quote paths | CLA-114 `ft.jsonl` (`m == "player_points"`, `t < tip`) | `mvp.jsonl` | 6,568 contract-sides |
| Graded legs + self-creation features | CLA-145 `legs145.jsonl` (standard series, `feat145` as-of features: `sc36` self-created attempts/36, `scs` self-created share, `um` unassisted make share, `m20`, `lsd`) | `j1.jsonl` | 2,563 (YES 900, NO 1,663), 88 games |
| DraftKings open/close | CLA-113 `games_nba.jsonl`, orientation CLA-602 `gm.jsonl` | `j2.jsonl` | 2,563 (home share 1,284 = 50.1%) |
| Injury news | CLA-114 `ev.jsonl` Out stamps before tip, held (realised 0 minutes), prior-10 minutes ≥ 20 | `j3.jsonl` | 1,373 legs with ≥1 teammate Out; 368 with a creator Out (`outmaxsc ≥ 6`) |
| Halftime state | CLA-033 `pq_2026_27.jsonl` per-quarter points/fouls; team via CLA-234 `pg234` | `j4_half.jsonl` | 608 open YES, 1,642 live NO, 292 YES already cashed by half (all 292 hit — join check) |

Join check: the graded ask equals the last tracker ask on 2,563 of 2,563 legs, so "last mid" is exactly the quote the leg would have been bought at.

**Creation tier.** `H` if `sc36 ≥ 5.2`, `L` if `sc36 < 2.6`, otherwise `M`. These are the 33rd/67th percentiles of the 1,190 feature rows dated **before** Dec 3, so the cut points do not use the graded window.

**Leakage notes.**
- Out stamps are filtered on realised 0 minutes, so only stamps that held are kept. The live version must use the report status at evaluation time.
- The absent player's creation volume uses the last feature row strictly before the slate date.
- Halftime features use first-half events only.
- DraftKings closing lines are a pre-tip snapshot. A live gate can only use the line at evaluation time, so "close" here is an upper bound on what is knowable.

---

## 2. Pass A — Kalshi steam × creation tier

Residual = hit − last mid, in pp. SE is game-clustered. Move = last mid − first mid inside T-6h.

| Side | Cell | n | Games | Hit | Mid | Resid ± SE |
|---|---|---:|---:|---:|---:|---:|
| NO | all | 1,663 | 88 | 82.3 | 82.1 | +0.2 ± 0.9 |
| NO | tier H | 527 | 88 | 79.3 | 80.1 | −0.7 ± 2.2 |
| NO | **tier L** | 659 | 87 | 86.6 | 84.0 | **+2.6 ± 1.3** |
| NO | tier M | 477 | 87 | 79.7 | 81.8 | −2.2 ± 2.0 |
| NO | moved down 2c+ | 104 | 41 | 75.0 | 76.0 | −1.0 ± 4.5 |
| NO | moved up 2c+ | 134 | 53 | 84.3 | 81.8 | +2.5 ± 3.1 |
| NO | no quote inside T-6h | 117 | 43 | 70.9 | 72.7 | −1.7 ± 3.3 |
| YES | all | 900 | 88 | 79.4 | 80.0 | −0.6 ± 1.3 |
| YES | tier H | 382 | 88 | 81.4 | 82.0 | −0.6 ± 2.2 |
| YES | tier L | 264 | 83 | 75.8 | 77.7 | −1.9 ± 2.6 |
| YES | tier M | 254 | 86 | 80.3 | 79.5 | +0.8 ± 2.5 |
| YES | moved down 2c+ | 64 | 39 | 79.7 | 76.5 | +3.2 ± 4.2 |
| YES | moved up 2c+ | 58 | 30 | 75.9 | 80.3 | −4.4 ± 4.9 |
| YES | no quote inside T-6h | 78 | 38 | 73.1 | 76.4 | −3.3 ± 5.2 |

Tier × move cells (12; `pA_steam_tier.json`): the largest are YES L × up (−15.6 ± 10.0, 22 legs) and YES M × down (+16.6 ± 5.0, 20 legs). The signs are scattered with no tier pattern, which is what noise at n ≈ 20 looks like. **Kalshi moves pass through one for one (CLA-113). Do not chase or fade them on points legs.**

## 3. Pass B — DraftKings total/spread moves × tier

| Side | Cell | n | Games | Resid ± SE |
|---|---|---:|---:|---:|
| YES | total down ≥ 2 | 299 | 28 | **−4.4 ± 2.1** |
| YES | total up ≥ 2 | 296 | 29 | +0.9 ± 2.6 |
| YES | team fav by 10+ | 74 | 13 | +5.5 ± 4.5 |
| YES | team dog by 10+ | 47 | 13 | −8.9 ± 7.0 |
| YES | spread moved toward team ≥ 1.5 | 148 | 29 | −3.9 ± 3.0 |
| NO | every cell | 96–602 | 5–33 | −0.9 to +2.6, all within 1 SE |

Tier splits (48 cells): the only ones near 2 SE and also mechanistically sensible are YES H × fav 10+ (+9.5 ± 4.0, 35 legs; the same direction as CLA-330 lead F1, star creators as big favourites) and NO L × spread toward team (+7.9 ± 2.9, 105 legs). Walk-forward t: total down → YES 1.87; H fav 10+ YES 1.35; L spread-toward NO 1.9. **All shadow only.** With only 28–33 games per cell, one slate can swing a whole cell.

## 4. Pass C — creator-out injury news and quote staleness

`CO6` = a teammate with ≥ 6 as-of self-created attempts per game is Out (a primary creator).

| Side | Cell | n | Games | Hit | Mid | Resid ± SE |
|---|---|---:|---:|---:|---:|---:|
| YES | CO6 | 129 | 25 | 78.3 | 81.2 | −2.9 ± 2.8 |
| YES | other Out | 297 | 49 | 81.1 | 80.5 | +0.6 ± 2.8 |
| YES | no Out | 474 | 70 | 78.7 | 79.4 | −0.7 ± 1.8 |
| YES | CO6 × H | 44 | 22 | 86.4 | 82.8 | +3.6 ± 5.1 |
| YES | CO6 × L | 42 | 22 | 73.8 | 78.7 | −4.9 ± 6.3 |
| NO | CO6 | 239 | 25 | 81.2 | 80.1 | +1.1 ± 3.0 |
| NO | **CO6 × L** | 98 | 25 | 89.8 | 83.1 | **+6.7 ± 3.1** |
| NO | CO6 × M | 77 | 21 | 74.0 | 79.0 | −5.0 ± 6.2 |

Reading: the sign pattern fits the CLA-330 box mechanism. When the creator sits, high creators absorb the extra creation (their YES legs edge up) and low-creation finishers do not (their NO ceilings hold). The market moves both groups similarly. In-sample this is z 2.2 on the L × NO cell; walk-forward train +7.7 on 70 legs, test 85.7 vs 81.7 on 28 legs, **t 0.32** after shrinkage. The sample is too thin.

**News after the last quote.** Only 26 NO and 8 YES legs had a creator-level Out stamped after the last quote. That cannot be tested; the YES eight all hit. This brief leaves the latency question with CLA-114: Kalshi lags ESPN by 10–20 minutes. The rule is mechanical: **any Out stamped after (or within 20 minutes before) the leg's last quote forces a re-quote before placement.**

## 5. Pass D — quote age, width, price band

| Side | Last quote before tip | n | Resid ± SE | Brier (mid) |
|---|---|---:|---:|---:|
| NO | ≤ 30 min | 354 | +1.7 ± 1.3 | 0.118 |
| NO | 30–120 min | 954 | −0.1 ± 1.2 | 0.132 |
| NO | 2–6 h | 238 | −0.1 ± 2.6 | 0.143 |
| NO | > 6 h | 117 | −1.7 ± 3.3 | 0.183 |
| YES | ≤ 30 min | 168 | +3.9 ± 2.9 | 0.131 |
| YES | 30–120 min | 483 | −2.0 ± 1.7 | 0.161 |
| YES | 2–6 h | 171 | +0.1 ± 3.4 | 0.150 |
| YES | > 6 h | 78 | −3.3 ± 5.2 | 0.201 |

Brier worsens steadily with quote age on both sides. Part of that is composition: stale quotes sit on lower-priced and wider books. Walk-forward, a "stale > 6h" shift has train −0.3 and test −12.0 (35 legs, 13 games), t 2.0. That is unstable, but the gate is a **re-quote requirement, not a probability model**, so it does not need the t ≥ 3 bar to be safe. It cannot cost hit rate; it only delays placement.

Width: NO 3–5c −1.3 ± 1.5, > 5c 0.0 ± 4.2 (82 legs); YES > 5c +11.4 ± 8.3 (30 legs). The CLA-125 rule (filter under 5c width) stays, because wide books make the mid itself unreliable.

**85c+ legs** (the parlay-relevant band):

| Side × tier | n | Hit | Mid | Resid ± SE |
|---|---:|---:|---:|---:|
| YES H | 152 | 91.4 | 89.0 | +2.4 ± 2.3 |
| YES M | 64 | 87.5 | 89.1 | −1.6 ± 4.1 |
| YES L | 28 | 96.4 | 87.8 | +8.6 ± 3.6 |
| NO H | 206 | 88.3 | 89.1 | −0.8 ± 2.4 |
| NO L | 363 | 93.1 | 91.4 | +1.7 ± 1.3 |

At 85c+, the walk-forward of the L-tier NO lead is t 0.2 (test 92.9 vs 91.8). The lead lives mostly in the 75–85c band, which is useless for Kalshi parlays and only mildly useful for Dabble.

## 6. Pass E — live halftime state

Model (no fitted parameters): second-half mean `mu = 0.5 × m20 × (0.85 if first-half fouls ≥ 3)`, SD `max(2, lsd/√2)`, YES `p = 1 − Φ((need − 0.5 − mu)/SD)`, NO `p = Φ(·)`.

| Side | Model band | n | Hit | Rated | Resid ± SE |
|---|---|---:|---:|---:|---:|
| YES | all open | 608 | 69.6 | 69.7 | −0.1 ± 1.9 |
| YES | 90+ | 63 | 96.8 | 93.0 | +3.8 ± 2.2 |
| YES | 80–90 | 150 | 83.3 | 84.4 | −1.1 ± 3.0 |
| YES | 60–80 | 236 | 74.6 | 70.9 | +3.7 ± 3.0 |
| YES | < 60 | 159 | 38.4 | 44.9 | −6.5 ± 4.5 |
| NO | all live | 1,642 | 83.4 | 82.8 | +0.6 ± 0.8 |
| NO | 90+ | 858 | 96.4 | 96.4 | 0.0 ± 0.8 |

Brier: YES 0.1705, NO 0.0955. Test half (Dec 15–25): YES 67.5 hit vs 69.7 rated, Brier 0.185; NO 84.6 vs 83.1, Brier 0.094. The model is slightly too wide in the tails (under-confident at 90+ and over-confident under 60), the same shape CLA-602 found for rebounds.

Script × tier cells:

| Side | Cell | n | Games | Hit | Rated | Resid ± SE | WF t |
|---|---|---:|---:|---:|---:|---:|---:|
| YES | H tier, team leads by 15+ | 32 | 16 | 53.1 | 72.4 | **−19.2 ± 7.9** | 1.2 (test 55.6 vs 72.5, 18) |
| YES | any tier, leads by 15+ | 71 | 23 | 69.0 | 74.3 | −5.3 ± 4.8 | −0.34 |
| YES | L tier, trails by 15+ | 29 | 17 | 48.3 | 60.8 | −12.5 ± 7.1 | — |
| NO | **L tier, trails by 15+** | 73 | 21 | 97.3 | 90.1 | **+7.1 ± 1.7** | **2.55** (test 35/35 vs 89.1) |
| NO | L tier, all | 651 | 87 | 87.7 | 85.5 | +2.2 ± 1.1 | 2.37 |
| YES | 3+ first-half fouls | 53 | 37 | 62.3 | 57.1 | +5.1 ± 6.1 | — |

Mechanism (Sora's reading, not tested beyond this): stars sit in fourth-quarter blowouts, and self-creators are the stars. Low creators on a team trailing by 15+ lose their touches to bench units and do not get the garbage-time usage that high-usage bench creators get.

---

## 7. Integration spec — timing, staleness, gate and boost

### 7.1 Timeline (all PT; NBA slate with 4:00–7:30 PM tips)

| Time | Action | Input | Output |
|---|---|---|---|
| T-24h → T-6h | Build tier from `feat145`-style as-of features (last 20 games, ≥ 8 games, ≥ 15 min) | ESPN play-by-play summaries | `tier`, `sc36`, `m20`, `lsd` per player |
| ~2:30 PM / T-90 min | Pull injury report + ESPN status; mark `CREATOR_OUT` (Out teammate with as-of self-created attempts ≥ 6/game) | ESPN injuries, Odds API events | news flags |
| Every 5 min (Odds API 5M feed) | Log DK/consensus total & spread move since open; Kalshi mid move since T-6h | Odds API, Kalshi GET | notes only; **never a p shift** |
| Pre-placement (≤ 15 min before order) | Gate G0–G4 (below) | leg, quote, news | `PASS / REQUOTE / VETO / SHADOW_ONLY` |
| Halftime (+0–3 min after Q2 horn) | Re-price open legs with §6 model; tag blowout × tier | live box | audit/post-mortem row; **cash-out locked OFF** |
| Next morning | Post-mortem joins realised result to shadow row | graded results | calibration ledger |

### 7.2 Gates (evaluated in order, first hard failure wins)

| Gate | Condition | Action | Evidence |
|---|---|---|---|
| G0a | `side == "yes"` and series not `*PROT` | **VETO** | standing order |
| G0b | `side == "no"` (player ceiling) | **SHADOW_ONLY** (never on a Kalshi ticket; Dabble Less candidate only) | standing order |
| G0c | `*PROT` YES ask < 0.96 | note `PROT_YES_UNDER_96C` (feed to CLA-296 rule) | CLA-276/296 |
| G1a | bid null/0 | VETO `EMPTY_BOOK` | CLA-329 |
| G1b | ask − bid > 0.05 | VETO `WIDE_QUOTE` | CLA-125, §5 |
| G1c | last quote > 6 h old (now or vs tip) | **REQUOTE** | §5 Brier 0.18–0.20 vs 0.12–0.16 |
| G2a | teammate Out stamped ≥ last quote − 20 min | **REQUOTE** | CLA-114 latency |
| G2b | creator Out (`outmaxsc ≥ 6`) | flag only; **no p shift** | §4: −2.9 ± 2.8 YES, priced |
| G3 | DK total move ≤ −2, star-creator fav 10+, Kalshi 2c move | notes only | §2–3, WF t < 2 |
| G4 | L tier NO; L tier + CO6 YES | notes `LC_NO_LEAD`, `LC_YES_NO_INHERIT` | §2, §4 |
| G5 (live) | H tier YES & lead ≥ 15 at half; L tier NO & trail ≥ 15 | `STAR_BLOWOUT_SIT_RISK`, `LC_TRAIL15_NO` | §6 |

**The leg probability is always the last fresh mid** (`p_book`). No gate raises a leg's probability. "Boost" here means only *ranking* priority among legs already at the probability floor.

### 7.3 Impact on each product

- **Protected star floors (`*PROT` YES points).** Creation tier adds nothing to calibration (§2, §5; fifth brief to say so). Keep the CLA-329 SD cushion `z = (m20 − k + 0.5)/max(sd20, 0.30·m20)` to *label*, keep the mid as *p*, and keep the 96c protected floor. New: when an H-tier star is on a team that is a 10+ favourite, the Kalshi ticket carries a blowout-sit risk. Pregame this is +9.5 in-sample (the stars hit); live at halftime it reverses (−19 when the lead is already 15+). The safe pregame reading is **no change**. Do not tighten rungs on star favourites. If a star's safer rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung (standing rule).
- **Right-tail breakouts (YES ceilings / high rungs).** On creator-out news, do not breakout-tag L-tier finishers (`LC_YES_NO_INHERIT`). Their YES legs ran −4.9 ± 6.3 under CO6, and the box mechanism gives them +0.07 points. If anyone is tagged, tag H/M-tier teammates (+2.3 to +3.0 points per CLA-330); they are priced (§4, +3.6 ± 5.1), so this is a ranking choice and not an edge.
- **Independent extreme tail-total/spread boosters.** Self-creation does not feed game-total tails. DK total-down cells moved player YES floors (−4.4 ± 2.1) but not the total itself in any testable way here. Keep boosters on their own vetted families (NHL NO Over 9.5 etc.). Booster independence holds: points floors on different players are independent (CLA-329/330, r ≈ −0.02 to −0.04).
- **Dabble 16-leg accuracy.** The `LC_NO` lead is the only directly usable output: among "Less" candidates of equal mid, rank L-tier players' points Less above H/M-tier ones (+2.6 pp pregame, +6.7 with creator out). Expected effect per 16-leg slip if 4 Less legs switch from M to L tier: roughly +4 × 0.03 ≈ +0.12 expected legs hit. That is small and unproven (t 1.6), so it is shadow ranking only. Slips stay at exactly 16 legs, and on NHL slates wait for goalie confirmations.
- **Combo multiplier efficiency.** Nothing here raises leg p, so the efficiency gain comes from avoiding stale or wide quotes, which are the legs most likely to be mispriced, and from not paying for news-moved legs. Concretely: re-quoting a stale > 6h leg costs no stake and protects against the test-half −12 pp. On a $5 ticket with five 0.90 legs, one silently stale leg at a true 0.78 cuts true win probability from 0.590 to 0.512. That is about **13% of the ticket's expected payout** (for example $5 stake at fair odds: $5.00 expected return falls to about $4.33).
- **Pre-bet / post-mortem auditing.** The halftime model (§6) is a calibrated live reference. Post-mortem rows record `p_book`, `p_half` and the tags, so a miss can be attributed to "script (blowout sit)" vs "creation-out" vs "stale quote" without opening results before grading.

---

## 8. Shadow-output schema and promotion criteria

### 8.1 Schema `cla608.nba07.live.v1` (one JSON line per leg per evaluation)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla608.nba07.live.v1"` |
| `eval_utc` | int | evaluation time |
| `ticker`, `side`, `k`, `player_id`, `team`, `game_id` | — | leg identity (resolve players by name + team; Kalshi tokens collide, CLA-329) |
| `tier` | `H/M/L/NA` | `sc36 ≥ 5.2` / `< 2.6` / else; as-of strictly before slate date |
| `sc36`, `scs`, `um`, `m20`, `lsd` | float | as-of features |
| `p_book` | float | last mid at evaluation (the leg probability) |
| `ask`, `bid`, `width`, `quote_age_min`, `quote_to_tip_min` | float | book quality |
| `move_t6h` | float/null | mid − first mid inside T-6h |
| `dk_total_move`, `dk_team_spread`, `dk_spread_move` | float/null | Odds API 5M feed at evaluation |
| `outmaxsc`, `nout`, `news_after_quote` | float/int/bool | injury state |
| `p_half`, `h1_pts`, `h1_fouls`, `margin_half` | float/int/null | live state (research only) |
| `verdict` | enum | `PASS`, `REQUOTE`, `VETO`, `SHADOW_ONLY` |
| `flags` | [str] | hard gate reasons (G0–G2) |
| `notes` | [str] | soft tags (G3–G5) |

Prototype: `CLA-608_scripts/cla608_selfcreation_live_gate.py` (`evaluate(leg, hist, news, now_utc, live, books)`), **not executed**. Its thresholds match the jq passes. Before any use it needs a unittest that checks parity with `j3.jsonl` / `j4_half.jsonl` rows.

### 8.2 Pseudocode (pre-placement)

```
for leg in candidate_pool (NBA points; NCAAB excluded from live tickets):
    hist  = asof_features(leg.player, before=slate_date_PT)        # >= 8 games
    q     = kalshi_get_orderbook(leg.ticker)                      # GET only
    news  = injury_events(team=leg.team, stamped_before=now)
    row   = evaluate(leg, hist, news, now, books=oddsapi_snapshot(leg.game))
    write_shadow(row)                                             # append-only
    if row.verdict == "REQUOTE": q = kalshi_get_orderbook(...); re-evaluate once
    if row.verdict in ("VETO","SHADOW_ONLY"): drop from Kalshi ticket
    p_leg = row.p_book                                            # never shifted
```

### 8.3 Promotion criteria (any lead to a live rule)

1. Forward data only. Slates from Dec 27 onward stay sealed until Blaine approves opening them; after that, the shadow rows are scored on unseen slates.
2. **Forward t ≥ 3.0** on per-game summed Brier gain against `p_book`, counting every game.
3. ≥ 150 flagged legs over ≥ 40 games and ≥ 25 players, with no player carrying more than 10% of the flagged legs.
4. Same sign in both forward halves, and in the 85c+ band if the rule is meant for Kalshi.
5. Counted in the multiple-testing ledger: this brief adds about 200 looks (A 26, B 64, C 28, D 28, E 44, W 15). One untouched holdout is kept.
6. Paper-test on single contracts first, then Blaine's explicit yes.

Hard gates G1c and G2a (re-quote) are **procedural**. They do not change any leg's probability or selection beyond requiring a fresh quote, so they could be proposed to Blaine without the t-bar. They still need his sign-off before they touch `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 9. Red team (Maya)

- **Multiple testing.** About 200 cells; chance alone would put about 10 of them at |z| ≥ 2. The headline L-tier NO lead survives partly because it recurs in three contexts, but those contexts share legs (the same L-tier NO legs appear pregame and at halftime). It is one lead, not three.
- **Tier cut chosen on a different window.** The cut points are honest (pre-Dec 3). But `sc36` and "points mean" are correlated, so L tier ≈ low scorers. Low-scorer NO ceilings at 15–20 point rungs could just be the ask-side haircut on long-shot YES that CLA-103 found (asks ~1 pp high). The residual is against the **mid**, not the ask, which helps. However, 313 of 659 legs are 15+ rungs on low scorers: a favourite-longshot effect rather than a creation effect. **Next check:** match on `m20` and rung distance (`z` cushion), then compare L vs M tier.
- **Standard series only.** These legs are non-protected. CLA-303 found the protected mid equals the standard mid, but not for NO.
- **Halftime "rated" is our model, not a market.** A live Kalshi halftime quote may already price blowouts. No live halftime quotes exist on disk for this test.
- **News cells.** Realised-absence filtering (min == 0) removes the Outs that were reversed, which flatters any creator-out effect. Live data will be noisier.
- **DK total-down YES −4.4.** It sits on 28 games; one slate with three blowouts would explain it.

## 10. EE² — horizontal transfer specs (untested; core 6 only)

| Sport | "Self-created" analogue | Free source | Live/sharp hook | Expected use |
|---|---|---|---|---|
| NCAAB | unassisted made-FG share (ESPN play-by-play "assisted by" text) | `data/cbb/summaries/*.json` | creator-out via ESPN status | research only. **No NCAAB live legs** (standing exclusion) |
| NFL | QB scramble yards / designed-run share; RB yards after contact share | nflverse play-by-play | inactive list 90 min pre-kick | rushing floors are script legs (CLA-321); tier as veto only |
| NHL | individual rush/rebound ixG share (MoneyPuck) | MoneyPuck skater files | goalie/line confirmations ~2:30 PM PT | SOG floors; creation null expected (CLA-120) |
| NCAAF | QB designed-run share | ESPN play-by-play | depth-chart news | none promising |
| MLB | no meaningful analogue (batter outcomes are pitcher-driven) | — | lineup cards | skip |

Mirror check (EE² axis 3): the inverse of "creator out → teammates up" is "creator back → finishers' ceilings safer". That was not testable (returns are not flagged in `ev.jsonl` with enough rows). Spec: `ty == "clr"` events whose `fr` starts with `Out`.

Second-order book reaction (axis 4): Kalshi already re-quotes on news within 10–20 minutes (CLA-114). The only exploitable window is the stale quote, and that is exactly the window the gates refuse to buy into.

## 11. Reproduction

All programs are in `CLA-608_scripts/README.md` (inline `jq`, run from `research/claude_architect/reports/`). Input extracts come from CLA-033, CLA-113, CLA-114, CLA-145, CLA-234 and CLA-602 script folders. No network access and no database were used.
