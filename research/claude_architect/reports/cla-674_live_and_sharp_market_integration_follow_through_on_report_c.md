# CLA-674 — Live and Sharp-Market Integration: follow-through on CLA-650 ("Not found")

Claude Architect, worker 2 · 2026-12-28, about 06:54–07:40 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no commits.

**What this follows.** CLA-650 read "Not found" as *missing evidence at placement*: a leg with no ask, no fill row, no tracker quote before placement, no model probability or no injury status. It found that missing evidence is not a probability signal, and that the live and sharp gates are blind on about half of NBA/NHL pregame legs and on every NFL leg. It proposed a FOUND × FRESH evidence gate (`cla650.found_live.v1`, rules G1–G11) and left one open lead, **S650-1 "shallow quote history"** (−9.1 pp against price, n 167). This follow-through does four things:

- tests whether S650-1 is real;
- replays the proposed gate on the Dec 3–26 placed legs, to see what it would have blocked and whether the blocked legs were losers;
- re-checks CLA-650's code-audit claims against the current files;
- turns the result into a v2 integration spec with explicit timing for Odds API steam, injury news and in-game state.

**Holdout.** The input is `CLA-650_scripts/j650.jsonl`: 10,953 placed legs from games dated Dec 3–26, 2026. No Dec 27+ result was opened.

**Method.** Every figure comes from a one-line inline `jq` program (bodies in `CLA-674_scripts/README.md`). Residuals are hit minus price (`y − p2`), where `p2` is placer mid → placer ask → tracker mid. SEs are clustered by game. `CLA-674_scripts/cla674_found_live_v2.py` is an **unexecuted** stdlib prototype (`python3 script.py` is refused in this runner).

---

## 1. Executive summary

1. **S650-1 is retired.** A "shallow history" leg is exactly a leg whose only tracker quote before placement came in the last 60 minutes. 63 of its 170 legs (37%) come from one game, Dec 11 SAS–BOS: 22 contracts on 18 tickets, 18 misses. Without that game it is −4.7 pp (SE 4.8, z −0.99). Counting each contract once it is −4.7 (SE 3.6, z −1.29). A walk-forward offset test (Dec 12–26, n 99, 26 games) gives **ΔBrier −0.00026, z −0.03**. It is not a signal.
2. **The proposed hard blocks do not select losing legs.** Replaying CLA-650's G3 (pregame prop with no model row), G4 (in-play leg with no ask) and G10 (no model p) on 6,504 placed legs priced 85–97¢:
   - G3 blocked legs: **+0.3 pp** against price (n 244);
   - G4: **+0.8** (n 132);
   - G10: **+1.8** (n 401);
   - kept legs: **−0.8 to −1.0**.

   At 90–97¢, G10 blocked legs hit **96.2% at a mean price of 92.0¢** (n 186, 37 games). That is a striking raw cell, but within date × sport × class strata it is +2.9 pp (SE 2.9), so it is class mix, not information. Blocking these legs costs leg supply and buys no accuracy. Their only justification is protection against voids and scratches, and auditability.
3. **The injury-source choice is the biggest design decision.** Taking "injury NOT_FOUND" from ESPN tracker labels (CLA-650's `fI`) would flag **26.3% of 85–97¢ legs** (all NBA pregame props without a label). Those legs show no accuracy difference: −1.8 pp vs −0.4, SE 1.3. The model-file player row flags 3.8%. **v2 judges injury NOT_FOUND by the model-file row plus any official report row, never by tracker labels.**
4. **Blindness is still free in accuracy.** In the 85–97¢ band, 55.9% of placed legs had no tracker quote before placement (G8 NOT_EVALUATED). They hit −1.0 pp against price, against −0.5 for evaluated legs. The exception is NFL, which is blind on every leg: −5.3 pregame (n 280, 6 games) and −12.5 in play (n 55, 3 games). That is the known NFL in-play and floor problem (CLA-105/641), not the blindness.
5. **Phase goes stale between pool build and placement.** 294 placed legs (3.7% of the 8,020 priced legs with a start time) went in during the first 15 minutes after start. That is the window in which a 15-minute-old pool still says `phase: "pregame"`. They hit −1.9 pp (SE 2.7). NFL accounts for 57 legs on 2 games at −14.5. Accuracy here is not a disaster; the point is gate correctness. The code state that causes it is unchanged since CLA-650 (§3).
6. **The ticket level has no power.** The panel's ticket keys average 39.5 distinct legs. Only 1 of 232 fully priced keys won against 4.7 price-implied wins, so a ticket-level replay cannot tell gates apart. All decisions here rest on leg-level calibration.
7. **Deliverable: `cla674.found_live.v2`** (§8), with five changes from v1:
   - injury source fixed;
   - prop blocks become **REPLACE** (switch player, never a tighter rung);
   - G10 for non-prop classes becomes a shadow note with p = mid;
   - a new **G12 news re-quote rule** (injury news less than 20 minutes old triggers a fresh orderbook GET; the leg is priced at the post-news mid and replaced if the player's own downgrade is not yet absorbed);
   - phase is recomputed at placement.

   **Evidence state never raises p and never boosts a leg.** **Promotion: none.** The audit changes need 3 shadow slates and Blaine's sign-off. The research-only hold of Dec 27 applies.

---

## 2. Scope and inputs

| Input | Rows | Fields used |
|---|---|---|
| `CLA-650_scripts/j650.jsonl` | 10,953 placed legs, 277 ticket keys, Dec 3–26 | `y`, `p2`, `cls`, `sd`, `sport`, `game`, `d`, `ts`, `tag`, `lead` (minutes to start), `nq` (tracker quotes before placement), `m60` (mid 60 min earlier), `age` (minutes since last pre-placement quote), `qc` (quote class), flags `fA` (no ask), `fM` (no model p), `fI` (no tracker injury label), `pp`, `np` (prior class legs) |
| `research/live_snipe/prewarm_pool.py`, `preplacement_gate.py`, `fast_parlay_placer.py` | code, read-only | Re-check of CLA-650 audit lines |

Sports present: NBA, NHL, NFL, NCAAB, NCAAF. No MLB legs fall in the window. NCAAB rows appear in descriptive tables only, because NCAAB is excluded from live tickets by standing order.

---

## 3. Code state re-check (read-only, files as of 07:2x AM PT Dec 28)

Modification times: `prewarm_pool.py` Dec 26 20:42, `fast_parlay_placer.py` Dec 26 20:45, `preplacement_gate.py` Dec 27 14:09. None has changed since CLA-650 was written.

| CLA-650 claim | Current line | Status |
|---|---|---|
| The injury gate drops only Out / IR / Suspended; `None` passes | `prewarm_pool.py:1177` | **Unchanged.** `injury_status` is set at `:556` as `status or None`, so a player missing from the model file passes. |
| The probability gate fails open on `best_p is None` | `prewarm_pool.py:1183–1188` | **Unchanged.** `if bp is not None and bp < min_best_p` → else keep. |
| `sharp_age_min` is cache-file mtime; prop caches are accepted to 720 min | `prewarm_pool.py:577, 606` | **Unchanged.** |
| Pool writes `phase`; `preplacement_gate.leg_is_live` reads only `is_live` / `live` | gate `:482–487`; pool `:266, :1164` | **Unchanged.** |
| *(new)* Phase is computed at **pool build** (`st <= now`, `now` = build time) | `prewarm_pool.py:1164` | Placer `count_live_games` (`fast_parlay_placer.py:514–525`) trusts that stored phase and does not recompute it at placement. So a leg built pregame and placed after start counts as pregame in **both** the placer and the gate. |

---

## 4. S650-1 retired

### 4.1 What the flag is

Filter: `np > 29`, `p2` present, at least one tracker quote before placement (n 3,457).

| Group | n | Games | Hit % | Mean price % | Residual pp (SE) |
|---|---|---|---|---|---|
| ≥ 1 quote 60 min earlier | 3,287 | 251 | 85.9 | 86.2 | −0.3 (1.3) |
| **S650-1: no quote 60 min earlier** | 170 | 32 | 79.4 | 88.2 | **−8.8 (4.0)** |
| — all S650-1 legs have `nq` = 1 | | | | | |
| `nq` = 1 and that quote is > 60 min old | 262 | 66 | 89.7 | — | +0.9 (2.1) |

So S650-1 means "the single pre-placement tracker quote is at most 60 minutes old": the contract entered the tracker just before placement.

### 4.2 Concentration and robustness

| Cut | n | Games | Residual pp (SE) | z |
|---|---|---|---|---|
| All S650-1 | 170 | 32 | −8.8 (4.0) | −2.2 |
| Game 26DEC11SASBOS alone | 63 legs, 22 contracts, 18 tickets | 1 | −15.7 | — |
| **Without SAS–BOS** | 107 | 31 | **−4.7 (4.8)** | −0.99 |
| Contract level (first placement) | 119 | 32 | −4.7 (3.6) | −1.29 |
| Contract level without SAS–BOS | 97 | 31 | −3.6 (4.3) | −0.82 |
| Unflagged, contract level | 2,046 | 251 | +0.3 (0.9) | 0.4 |
| Leave-one-game-out range | | | −10.0 to −4.7 | |

The SAS–BOS legs are Dec 11 NBA 3PT / AST / PTS ceilings (NO) and standard YES props, many of which pre-date the *PROT rule. Inside S650-1, TIGHT quotes are −7.1 (SE 3.5, n 152, 25 games), but that cell contains the same game.

### 4.3 Walk-forward

The test dates are Dec 12–26, which keeps Dec 11 in training only. The offset is δ = Σ(y − p2)/(n + 50) over S650-1 legs on strictly earlier dates, and the test compares p2 with clip(p2 + δ).

| n test | Games | Brier p2 | Brier p2 + δ | ΔBrier | z | δ range |
|---|---|---|---|---|---|---|
| 99 | 26 | 0.1221 | 0.1224 | **−0.00026** | **−0.03** | −0.089 to −0.060 |

The test legs hit 84.8% at a mean price of 89.1%, which looks like −4.3. The learned haircut still adds nothing, because the miss pattern does not follow the flag. **S650-1 is closed: no tag and no shadow lead.**

---

## 5. Gate replay: what v1 would have blocked

Proxies on placed legs:
- G2 = `STD_PROP_YES` (a YES prop that is not *PROT);
- G3 = player prop, pregame, `fM` (no model row, hence no `injury_status`);
- G3e = the same, sourced from ESPN tracker labels (`fI`, NBA);
- G4 = in play and `fA` (no ask; a lower bound for "ask not fresh within 60 s");
- G10 = `fM`;
- G8 = no tracker quote before placement.

### 5.1 All prices (n 9,764)

| Rule | Share of legs | Blocked n / hit / mean price / residual (SE) | Kept residual (SE) |
|---|---|---|---|
| G2 YES prop not *PROT | 11.2% | 1,093 / 81.5 / 84.9 / **−3.4 (2.7)** | +0.4 (1.0) |
| G3 injury (model-file source) | 4.3% | 422 / 84.1 / 78.7 / +5.4 (7.4) | −0.3 (0.9) |
| G3e injury (ESPN-label source) | **24.5%** | 2,397 / 86.5 / 88.0 / −1.4 (1.4) | +0.4 (1.1) |
| G4 in play, no ask | 1.7% | 162 / 88.9 / 87.1 / +1.8 (2.5) | −0.1 (0.9) |
| G10 no model p | 8.5% | 827 / 85.0 / 77.4 / +7.6 (4.6) | −0.7 (0.9) |
| G8 not evaluated | 55.2% | 5,390 / 85.9 / 85.8 / +0.1 (1.3) | −0.2 (1.3) |
| G3, G4 or G10 (no G2) | 9.0% | 882 / 85.7 / 78.5 / +7.2 (4.4) | −0.4 (0.9) |

The all-price residuals for G3 and G10 come from cheap and empty-book prices (mean 77–79¢), the CLA-557 artefact. **The research band below is the cleaner read.**

### 5.2 Research band 85–97¢ (n 6,504)

| Rule | Share | Blocked n / hit / mean price / residual (SE) / Brier | Kept residual (SE) / Brier |
|---|---|---|---|
| G2 | 10.0% | 651 / 90.3 / 89.5 / +0.9 (1.6) / 0.087 | −1.0 (0.9) / 0.098 |
| G3 | 3.8% | 244 / 89.8 / 89.5 / +0.3 (1.4) / 0.091 | −0.8 (0.9) / 0.097 |
| G3e | **26.3%** | 1,713 / 88.6 / 90.3 / −1.8 (1.3) / 0.100 | −0.4 (1.1) / 0.096 |
| G4 | 2.0% | 132 / 90.2 / 89.3 / +0.8 (3.2) / 0.088 | −0.8 (0.9) / 0.097 |
| G10 | 6.2% | 401 / 91.3 / 89.4 / +1.8 (2.1) / 0.079 | −1.0 (0.9) / 0.098 |
| G8 | 55.9% | 3,633 / 88.9 / 89.9 / −1.0 (1.1) / 0.097 | −0.5 (1.4) / 0.098 |

Read:
1. In band, *PROT-less YES props (G2) are not losers against their own price (+0.9). The *PROT standing order is a payout rule (protection), not a calibration rule. It stays absolute.
2. G3/G4/G10 blocked legs are at or above price. They cost about 9% of in-band leg supply and buy no accuracy.
3. G3e would cost 26% of supply for a −1.4 pp difference that is inside 1 SE.

### 5.3 The 90–97¢ G10 cell (the one Holm-relevant number)

| Cut | n | Games | Hit % | Mean price % | Residual pp (SE) |
|---|---|---|---|---|---|
| G10 blocked, raw | 186 | 37 | 96.2 | 92.0 | **+4.2 (1.3)**, z 3.2 |
| G10 contract level | 104 | 37 | 95.2 | 91.9 | +3.3 (1.6) |
| **Stratified within date × sport × class** (10 strata, 109 vs 689) | | | | | **+2.9 (2.9)** |
| No rule fires | 1,094 | 189 | 91.1 | 91.9 | −0.8 (1.9) |
| G3 | 107 | 23 | 93.5 | 92.3 | +1.2 (1.6) |
| G4 | 57 | 15 | 94.7 | 91.5 | +3.2 (3.3) |
| G8 | 1,854 | 107 | 92.0 | 92.3 | −0.3 (1.2) |

Composition of the G10 90¢+ legs:
- Wave tags: 83 of 186 are `D26LIVE` (Dec 26 in-play), 34 are `D16` and 26 are `D25W4`.
- Classes: NBA PROT_FLOOR_YES 59 (+1.8), NBA PROP_CEILING_NO 37 (+0.5), and many small TAIL_TOTAL_NO / MONEYLINE / ALT_SPREAD cells that went 100%. The NHL TAIL_TOTAL_NO cell is 14 legs on 5 games.

Raw z 3.2 (p ≈ 0.0012) fails Holm across this brief's 53 tests (needs p < 0.00094), and the stratified estimate is null. **Conclusion: a missing model p in the 90¢+ band does not predict a loss. Prices without a model are calibrated, or slightly conservative, because these legs are high-mid structural classes.** That supports CLA-274/586 (the mid is the leg probability). It is a reason not to *penalise* missing model p; it is **not** a reason to boost it.

### 5.4 G8 blindness by sport × phase (85–97¢)

| Sport | Phase | Evaluated: n / residual (SE) | Blind (G8): n / residual (SE) |
|---|---|---|---|
| NBA | pre | 1,637 / +1.2 (1.7) | 2,226 / −1.1 (1.2) |
| NBA | live | 329 / −1.7 (2.2) | 185 / −1.9 (1.8) |
| NHL | pre | 287 / 0.0 (3.4) | 821 / +0.7 (3.2) |
| NHL | live | 13 / −20.8 (6.2), 2 games | 11 / +11.4 (1.2), 3 games |
| NFL | pre | 0 | 280 / **−5.3 (4.6)**, 6 games |
| NFL | live | 0 | 55 / **−12.5 (4.8)**, 3 games |
| NCAAB* | pre | 583 / −4.7 (4.0) | 44 / +10.9 (0.9) |

\* Excluded from live tickets; shown for completeness.

Within NBA and NHL, being blind costs about 0–2 pp, inside 1 SE. NFL cannot be split because no NFL leg is ever tracked. Its in-play losses match CLA-641 (−4.1 against the ask in play) and CLA-650 §5 (NFL in-play *PROT floors 2 for 8). v2 therefore adds **G4n: no NFL in-play legs** as a separate rule. The evidence is thin (3 games), so the rule is justified by markup plus blindness, not by the residual alone.

---

## 6. Phase staleness between pool build and placement

| Lead at placement (min to start) | n | Games | Hit % | Mean price % | Residual pp (SE) |
|---|---|---|---|---|---|
| > 15 | 6,603 | 293 | 85.5 | 85.4 | 0.0 (1.1) |
| 0 to 15 | 410 | 37 | 90.0 | 85.0 | +5.0 (2.4) |
| **−15 to 0 (just started; a 15-min pool still says pregame)** | 294 | 19 | 83.0 | 84.9 | −1.9 (2.7) |
| −30 to −15 | 150 | 30 | 86.0 | 85.7 | +0.3 (4.0) |
| < −30 | 563 | 57 | 84.0 | 81.2 | +2.8 (2.8) |

Early-live by sport: NBA 222 legs at −0.4 (SE 1.0; waves D23 / D23L / D23N / GB); NFL 57 legs on 2 games at −14.5 (D17 / D21); NHL 9; NCAAB 6.

**Timing implication.** With `prewarm_pool.py --loop --interval-min 15`, every leg placed in the first 15 minutes after start can carry `phase: "pregame"` into the placer and the gate. The pregame-only rules (G3, G6 goalie) then run, and the live rules (G4 fresh-ask, live leg cap, live-model-source check at `preplacement_gate.py:547`) do not. The accuracy cost is small except in NFL. The audit cost is that in-play fills are logged as pregame. Fix: **`phase_place` is recomputed at `t_place`** from `start_utc` (Odds API `commence_time`), written as `phase` and `is_live`, and the flip is logged.

---

## 7. Ticket-level replay (no power)

| Group | Ticket keys | Won | Price-implied wins | Mean distinct legs |
|---|---|---|---|---|
| All fully priced | 232 | 1 | 4.7 | 40.9 |
| Contains a G3/G4/G10 leg | 43 | 1 | 0.6 | 47.1 |
| No G3/G4/G10 leg | 189 | 0 | 4.1 | 39.4 |
| Contains a G2 leg | 113 | 0 | 1.1 | 40.5 |
| `pp` true / false / absent on fills | 44 / 26 / 162 | 0 / 0 / 1 | 1.4 / 0.5 / 2.8 | — |

This grading ignores protected-leg voids, so "won" means every leg hit. With 0–5 expected wins, no gate effect can be detected at the ticket level. **The `pp` row repeats CLA-465's audit defect: Protected Picks is absent on the fill rows for 162 of 232 keys.** A G1 check that reads fill rows would block about 80% of historical tickets for the wrong reason. G1 must read the **order request payload** (`protected_picks` sent to Kalshi) and write it to the pre-bet snapshot.

---

## 8. Specification: `cla674.found_live.v2`

### 8.1 Integration timeline (T = Odds API `commence_time`, all checks at `t_place`)

| Window | Source | Check | Action |
|---|---|---|---|
| T − 6 h … T − 90 min | Pool build (prewarm) | Evidence snapshot: model-file row, Odds API game/prop payload (our fetch time), Kalshi ask/bid | Build candidates. `phase_build` recorded. |
| T − 90 min … T | Model file + official report | `injury` FOUND_FRESH = player row found and report ≤ 120 min old | NOT_FOUND on a prop → **REPLACE** (switch player) |
| any time pregame | Odds API game payload | Booster (`TAIL_TOTAL_NO`, `ALT_SPREAD_NO`): payload fetched ≤ 30 min before `t_place` | Stale → **re-fetch once**; still stale → BLOCK booster (G5) |
| any time pregame | Odds API prop payload | Fetched ≤ 60 min → FRESH; ≤ 720 → STALE (logged only) | No p change (CLA-284: book loses to mid) |
| last 20 min before placement | Injury feed (ESPN / official) | Any status change for the leg's player or a same-team starter with `age_min ≤ 20` (Kalshi lags 10–20 min, CLA-114) | **G12 REQUOTE**: fresh orderbook GET. p = post-news mid (CLA-645). Own-player downgrade and mid moved < 3¢ against → **REPLACE** (news not absorbed) |
| `t_place` | Kalshi orderbook GET (mandatory, replaces the G8 blind state) | Ask ≤ 300 s old pregame, ≤ 60 s in play. Bid ≥ 0.30 | Missing fresh ask in play → BLOCK (G4) |
| `t_place` | Tracker `log.jsonl` | `steam60` computable | ≤ −4¢ with sharp not moved the same way → BLOCK (G7). Not computable → note G8, **no block, no p change** |
| `t_place` ≥ T | Recomputed `phase_place` | Live leg | Live rules apply. **NFL in play → BLOCK (G4n).** NHL in play needs a fresh ask. NCAAB never on live tickets. |
| NHL pregame | Goalie confirmations | Both CONFIRMED | Otherwise BLOCK (G6; BP-85 behaviour). Dabble NHL: wait for the ~2:30 PM PT report |

### 8.2 Rules

| Rule | Condition | v1 | **v2** |
|---|---|---|---|
| G0 | Sport not in {NBA, NFL, NHL, NCAAB, NCAAF, MLB} | — | BLOCK |
| G1 | Protected Picks not true in the **request payload** | BLOCK (source unclear) | BLOCK ticket. Source = request payload, copied into the pre-bet snapshot |
| G2 | YES player prop whose series does not end in PROT | BLOCK | BLOCK (standing order) |
| R96 | *PROT YES mid < 0.96 | — | Note (existing research rule CLA-276/296; unchanged) |
| G3 | Prop, pregame, no model-file row **and** no report row | BLOCK | **REPLACE** (switch player). ESPN tracker label is not a source |
| G4 | In play, ask not FRESH (60 s) | BLOCK | BLOCK |
| G4n | NFL in play | — | **BLOCK** |
| G5 | Booster with game payload not FRESH (30 min) after one re-fetch | BLOCK if NOT_FOUND | BLOCK if not FRESH |
| G6 | NHL pregame, goalie not confirmed | BLOCK | BLOCK |
| G7 | `steam60` ≤ −0.04, sharp not the same way | BLOCK | BLOCK |
| G8 | `steam60` not computable | NOT_EVALUATED | NOT_EVALUATED; the orderbook GET is mandatory |
| G9 / S650-1 | Shallow history | shadow tag | **Removed** (§4) |
| G10 | `model_p` missing | BLOCK all | Prop → **REPLACE**; non-prop → note `G10s` only, p = mid (**shadow; needs Blaine's yes before any live change, because the placer fails closed today**) |
| G11 | Any other NOT_FOUND / STALE | p = mid | p = mid |
| G12 | Injury news ≤ 20 min old for the player or a same-team starter | — | REQUOTE; p = post-news mid; own-player downgrade not absorbed → REPLACE |
| PH | `phase_build` ≠ `phase_place` | — | Note; rules run on `phase_place` |

**No boost from evidence.** Fully FOUND_FRESH evidence never raises p, the rung or the stake. The leg probability is the (post-re-quote) mid in every branch.

**Ceiling rule.** When G3, G10 or G12 replaces player X's safer ceiling rung, or that rung is at its exposure cap, take the same rung on a **different player**. Never move to a tighter rung on X (CLA-306).

### 8.3 Pseudocode

```
for leg in ticket.legs:
    leg.phase_place = "live" if leg.start_utc and leg.start_utc <= t_place else "pregame"
    leg.is_live = leg.phase_place == "live"            # write both keys for preplacement_gate.leg_is_live
    book = orderbook_get(leg) if leg.book_age_s(t_place) > (60 if leg.is_live else 300) else leg.book
    ev = evidence(leg, t_place, book, model_row(leg.player), report_row(leg.player), sharp_payload(leg.game))
    news = latest_injury_change(leg.team, since=t_place - 20min)   # player or same-team starter
    book_after = orderbook_get(leg) if news else None
    dec = decide(leg, ticket, t_place, ev, news, book_after)       # rules table in section 8.2
    if dec.decision == "REPLACE":
        leg = next_ranked(pool, same_rung=True, different_player=True, exposure_ok=True)  # never a tighter rung
    emit_shadow_row(leg, ev, dec)                                   # p_leg = mid or post-news mid
if ticket.request.protected_picks is not True: block_ticket("G1_pp_not_requested")
```

The runnable form is `CLA-674_scripts/cla674_found_live_v2.py`. It has `evidence()`, `decide()` and `shadow_row()`, and three assertions:
1. A no-model *PROT prop → REPLACE.
2. An NHL tail-total NO with no model p and a fresh sharp payload → PASS with note `G10s`.
3. An own-player downgrade 8 minutes old with the mid unmoved → REPLACE (`G12_news_not_absorbed`).

### 8.4 Shadow output schema (`cla674.found_live.v2`, one JSONL row per candidate leg)

```
{
  "schema": "cla674.found_live.v2", "run_id": str, "t_place_utc": str, "ticket_label": str|null,
  "ticker": str, "side": "yes"|"no", "sport": "nba"|"nfl"|"nhl"|"ncaab"|"ncaaf"|"mlb",
  "cls": str, "game_key": str, "player": str|null,
  "phase_build": "pregame"|"live"|null, "phase_place": "pregame"|"live",
  "minutes_to_start": float|null, "start_source": "odds_api_commence"|"kalshi_occurrence_datetime(unreliable)",
  "mid": float|null, "ask": float|null, "bid": float|null,
  "evidence": {"ask"|"bid"|"injury"|"sharp_game"|"model_p": {"state": "FOUND_FRESH"|"FOUND_STALE"|"NOT_FOUND",
               "age_s": float|null, "source": "orderbook_get"|"model_file"|"report"|"odds_api_fetch"|"pool"|null}},
  "steam60": float|null,
  "blocks": [str], "notes": [str],
  "decision": "PASS"|"BLOCK"|"REPLACE",
  "replacement_for": str|null,
  "p_leg": float|null, "p_source": "mid"|"mid_post_requote",
  "graded": null          // post-mortem join fills {"y": 0|1, "graded_at": str}
}
```

### 8.5 Dabble (always exactly 16 legs)

Apply G0, G3, G6 and G12 to every Dabble candidate. G1, G2, G4 and G7 are Kalshi-ticket rules. A REPLACE takes the next-ranked leg that passes, so the slip stays at **exactly 16**. The leg probability for ranking is the Kalshi mid of the matching contract where one exists. On NHL slates, finalize only after the ~2:30 PM PT goalie / injury report.

---

## 9. Promotion criteria and multiple testing

**Ledger (`CLA-674_scripts/multiple_testing_ledger.jsonl`).** 53 tests in 8 families; 122 cumulative with CLA-650. The smallest p is the G10 90¢+ raw cell (p ≈ 0.0012), which fails Holm (0.05/53 ≈ 0.00094) and is null once stratified. **0 promotions.**

**Probability use (any flag offset or haircut).** The standing bar applies:
- paper test on single contracts;
- forward walk-forward ΔBrier > 0 with game-clustered z ≥ 3.0 on post-Dec 27 data, after the Backtest 05 sequence opens the sealed holdout;
- at least 300 forward legs and 40 games;
- Holm across the cumulative ledger;
- Blaine's sign-off.

Nothing in this brief is a probability candidate. S650-1 is closed.

**Audit-gate changes (G1 source, G3 source and REPLACE, G4n, G10 split, G12, PH recompute).** These are correctness fixes, not alpha. Shadow for 3 slates and report:
- (a) block and replace rate per sport × phase. The target is ≤ 5% of placer-path legs in 85–97¢, against 9% for the v1 proxies (§5.2).
- (b) The hit residual of REPLACE'd legs against their replacements. The expectation is about 0; a replaced pool worse by more than 2 pp at n ≥ 300 would argue for dropping the rule.
- (c) The G12 trigger count and the post-news mid move.
- (d) The phase-flip count.
- (e) Zero change in `p_leg` except post-news re-quotes.

Then Blaine decides. The G10 non-prop relaxation changes an existing fail-closed placer check and needs his explicit yes.

---

## 10. Impact on winning each parlay leg

| Lane | Effect |
|---|---|
| Protected star floors (*PROT YES) | G3 → REPLACE removes floors on players absent from the model file (2 of 126 props in the Dec 28 pool, per CLA-650). G12 protects floors from a minutes downgrade the mid has not yet absorbed. The 96¢ PROT rule remains the main accuracy lever. |
| Right-tail breakouts | No change. Missing evidence is not a tail signal. G12 re-quote applies when a same-team starter is ruled out (CLA-646: scratches lift teammate floors). The mid after the re-quote is the probability. |
| Tail-total / spread boosters | G5 is tightened from NOT_FOUND to not-FRESH (30 min, one re-fetch). G10 no longer blocks boosters that only lack model p: in band they hit at or above price (§5.3). That raises booster supply without lowering calibration. |
| Dabble 16 | REPLACE keeps exactly 16 legs. The accuracy change is about 0; the gain is fewer scratch voids. |
| Combo multiplier efficiency | v1 hard blocks would remove about 9% of in-band legs that hit at or above price. v2 REPLACE keeps leg count and rung structure, and only NFL in-play legs are removed outright. |
| Pre-bet / post-mortem audit | Main gain. G1 reads the request payload (fixing the 162-of-232 absent `pp`). `phase_place` and the flip note fix in-play legs being logged as pregame. Every row says which gates ran, were blind or re-quoted. |

---

## 11. Limitations

- The proxies are approximate. G4 uses "no ask" as a lower bound for "ask not fresh within 60 s". G3 uses "no model p" as a proxy for "no model-file row". Neither the Odds API bookmaker update time nor injury-report timestamps are stored in any readable extract, so G5's fetch-age rule and G12 are specified, not backtested. G12 rests on CLA-114 (10–20 min lag) and CLA-645 (post-steam legs are calibrated to the current mid, −5.4 pp against the screen ask).
- The panel is placed legs only (selection by the waves that ran Dec 3–26), with placement-level rows; several tickets can share a contract. Contract-level checks (§4.2, §5.3) gave the same signs.
- NFL cells rest on 2–6 games. MLB has no legs in the window.
- The ticket keys average about 40 legs, so ticket-level outcomes have no power (§7).
- No Python ran. Every figure is reproducible from the inline `jq` bodies in `CLA-674_scripts/README.md`.
