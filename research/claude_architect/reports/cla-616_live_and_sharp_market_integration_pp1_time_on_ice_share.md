# CLA-616 — Live and sharp-market integration: PP1 time-on-ice share (catalog NHL-04)

Claude, Chief Quant and Pre-Live Auditor. Written 2026-12-28 (PT). This is research, spec and prototype work only. No bet was placed, no RFQ was sent, no production code was edited, no daemon was touched, no SQLite database was opened, and nothing was committed. No outcome for a game on or after 2026-12-27 was read; the newest graded slate is 2026-12-26.

## Executive summary

1. **The last pre-tip Kalshi mid already prices PP1 status.** On 2,122 graded Kalshi NHL player NO legs (107 games, Dec 3–26), PP1 legs hit 82.3% against a mean mid of 81.2% (residual +1.1 ± 1.7 pp). Brier is 0.138. PP2 and no-PP legs are also within 2 pp of the mid. **The leg probability stays the last fresh mid.**
2. **News and steam from the Odds API 5M feed should trigger a re-quote, never a probability shift.**
   - Kalshi mid moves since T-6h pass through one for one (a moved-down leg is −2.1 against the T-6h mid and +0.7 against the last mid).
   - A PP1 unit-mate scratch looked like an edge in-sample but flips sign out of sample (walk-forward t −2.82).
   - PP role up/down is priced.
3. **One shadow lead: the DraftKings total moves up while the Kalshi prop stays flat.** On those games PP1 NO ceilings hit 68.9% against a 79.9% mid (151 legs, 18 games).
   - It is concentrated: 6 games carry about 95% of the shortfall.
   - The test half has only 3 games, so walk-forward cannot confirm it (t −1.08).
   - It is logged as a note and used only to rank down Dabble "Less" picks.
4. **Live state.** A Poisson re-price of the remaining time, seeded from the pregame mid, is calibrated at both intermissions (P1: 86.1 hit vs 85.5 rated on 1,691 open legs; P2: 91.3 vs 91.2 on 1,594).
   - Penalties do not persist within a game: P1–P2 power-play opportunities correlate −0.035 with P3 opportunities.
   - A "PP-aware" re-price adds nothing (Brier gain t 0.3). It is a sound audit and post-mortem reference. Cash-out stays locked OFF.
5. **What the topic can do on Kalshi:**
   - NHL has no `*PROT` series, so every NHL YES player prop is vetoed.
   - Player NO ceilings are shadow-only on Kalshi tickets.
   - That leaves an **exposure group per PP1 unit**, booster context (no tail-total signal), Dabble ranking and post-mortem attribution.
6. **Nothing is promoted.** I looked at about 210 cells. The prototype gate (`cla616_pp1_live_gate.py`) ran on the full panel: 10 unit tests pass and the live re-price matches the analysis exactly.

---

## 1. Data and joins (all strictly as-of; files in `CLA-616_scripts/`)

| Step | Source (read-only, derived files) | Output | Rows |
|---|---|---|---:|
| PP class per leg | `CLA-242_scripts/shadow_legs_all.jsonl`. As-of 10-game PP share, team rank, `pp_class`, `pp_role_change`, `pp1_unit_key` (rule at `CLA-242_scripts/pp1_toi_share.py:37,394-399`: PP1 = team top-5 and `sh10 ≥ 0.45`; PP2 = `sh10 ≥ 0.15`) | `j616.jsonl` | 2,871 graded legs (all ≤ Dec 26) |
| Kalshi quote path | `CLA-114_scripts/ft.jsonl`, NHL rows with `t < tip`. Fields: last mid, ask, bid, width, mid at T-6h and T-2h, first mid, quote age | `j616.path` | 2,515 legs |
| Sharp book | `CLA-113_scripts/games_nhl.jsonl`: DraftKings open/close effective total and no-vig moneyline, 139 games, Nov 27–Dec 21 | `j616.dk` | 2,146 legs |
| In-game state | `data/raw/grading/espn_nhl_<gid>.json`, opened **only** for the 317 allowlisted games in `CLA-242_scripts/stage_a_games.jsonl`. Per period: player points, PP points, team goals and PP goals, net PP opportunities (coincidental penalties cancel; misconducts and fights excluded), and PP seconds carried from P2 into P3 | `g616.jsonl`, `j616.st` | 317 games; 2,192 legs with state |
| Intermission rows | NO points legs still open at the end of P1 and of P2 | `live616.jsonl` | 3,285 |

**Analysis panel.** Tracked legs (`trk_dec03_21` and `ft_dec26`) that have a quote path: 2,166 legs (2,122 NO and 44 YES), 107 games, 15 slate dates. Placed legs are de-duplicated and kept as a separate ask-referenced panel (348 unique).

**Checks** (`p2_checks.py`):
- The parsed points equal the box G+A on 2,192 of 2,192 player-games.
- The graded result agrees with the box on 2,109 of 2,110.
- `mid_last` equals the CLA-242 mid on 2,164 of 2,166.
- PP opportunities average 2.77 per team-game with 23.0% conversion. By period they average 0.90, 1.07 and 0.80 (P1, P2, P3), so referees call fewer penalties in the third.

**Leakage notes.**
- PP class uses games strictly before the slate date (CLA-242).
- "Unit mate not dressed" uses the realised dressed roster. That is knowable at warm-ups and line rushes (about T-30 to T-60) but not at T-6h. Treat it as **lineup news**, not a pregame feature.
- The DraftKings "close" is a near-tip snapshot (CLA-113), so it is an upper bound on what is knowable at placement.
- Intermission features use events from completed periods only.

---

## 2. Calibration of the last mid by PP class (`res616.json → cal`)

| Side \| class | Legs | Games | Hit % | Mid % | Residual ± SE (pp) | Brier |
|---|---:|---:|---:|---:|---:|---:|
| NO \| PP1 | 1,105 | 107 | 82.3 | 81.2 | +1.1 ± 1.7 | 0.1377 |
| NO \| PP2 | 696 | 107 | 84.8 | 84.3 | +0.5 ± 1.5 | 0.1189 |
| NO \| noPP | 264 | 90 | 82.2 | 80.4 | +1.8 ± 2.4 | 0.1363 |
| NO \| unknown | 57 | 45 | 78.9 | 80.0 | −1.1 ± 5.5 | 0.1341 |
| NO \| all | 2,122 | 107 | 83.0 | 82.1 | +0.9 ± 1.1 | 0.1313 |
| YES \| PP1 | 43 | 30 | 81.4 | 74.1 | +7.3 ± 5.5 | 0.1561 |

SE is clustered by game.

**NO legs by price band.** The 0.80–0.85 band runs above the mid for PP1 (+6.9 ± 2.1, 280 legs) and for other classes (+4.4 ± 3.1). This is a price-band effect, not a PP effect. Walk-forward it gives t 0.3 for PP1 and 0.66 for all legs: the shift is positive in both halves but too noisy to help Brier. The 0.90–0.95 band is −1.1 for PP1 and +2.1 for others; 0.95+ has 29 legs. The PP1 class adds nothing to calibration. This is the seventh NHL-04 brief to find that (after CLA-152, 242, 337, 338, 431 and 432).

---

## 3. Pass A — Kalshi steam × PP class

Move = last mid − mid at T-6h (first mid if no T-6h quote). Up means ≥ +2c and down means ≤ −2c on the NO side.

| Class | Down: n / residual vs last mid | Flat | Up |
|---|---|---|---|
| PP1 | 116 / +2.0 ± 3.9 | 971 / +0.8 ± 1.7 | 18 / +7.3 ± 6.0 |
| PP2 | 69 / −2.3 ± 5.5 | 614 / +0.5 ± 1.6 | 13 / +15.3 ± 3.0 |
| noPP | 20 / −4.5 ± 8.6 | 235 / +2.3 ± 2.7 | 9 / +3.4 ± 9.5 |

**Pass-through.** On the 129 legs whose NO mid fell 2c+:
- The T-6h mid would have been −2.1 ± 3.9 too high.
- The last mid is +0.7 ± 3.8.

Brier over all 1,686 legs that have both quotes: 0.1282 for the last mid against 0.1285 for the T-6h mid. **Kalshi moves pass through one for one (agrees with CLA-113 and CLA-608). Do not chase or fade them.** Walk-forward on "PP1 NO, mid fell 2c+": t 0.12.

---

## 4. Pass B — sharp-book (DraftKings) total and moneyline moves × PP class

The total move uses the effective total from CLA-113: up means ≥ +0.10 goals open-to-close. The team probability move uses the no-vig win probability: up means ≥ +2 pp.

| Cell | Legs | Games | Hit | Mid | Residual |
|---|---:|---:|---:|---:|---:|
| **PP1 \| total up** | 218 | 21 | 70.6 | 79.8 | **−9.2 ± 4.1** |
| PP1 \| total flat | 445 | 44 | 84.0 | 81.3 | +2.7 ± 2.4 |
| PP1 \| total down | 232 | 23 | 84.5 | 81.2 | +3.3 ± 4.0 |
| other \| total up | 203 | 21 | 81.8 | 83.2 | −1.4 ± 3.6 |
| PP1 \| team prob up | 146 | 29 | 74.0 | 80.6 | −6.7 ± 4.6 |
| other \| team prob up | 153 | 29 | 85.0 | 82.6 | +2.3 ± 3.2 |

**Reading (Devon).** The mechanism makes sense:
- PP1 skaters take 35% of their points on the power play. PP2 skaters take 18% and no-PP skaters 5% (`F.pp_point_share_by_class`). So PP1 skaters carry the most exposure to team scoring.
- When DraftKings moves the total up, the team really did score more: 4.14 goals per game against 3.20 in other games.
- The Kalshi prop mid stayed flat on 184 of 218 of these legs. It moved down on 31 and up on 3. The Kalshi prop book is not following the game-line move.
- The cell is the same whether the last Kalshi quote was fresh (≤ 60 min: −10.2 ± 4.1) or older (−7.4 ± 6.1).
- By rung: rung 2 is −7.1 ± 3.9 (169 legs) and rung 3 is −15.5 ± 8.0 (46 legs).

**Reading (Maya).**
- **Concentration.** 6 of the 21 games carry about 95% of the shortfall; the residual sum is about −20 legs, and those six give −19.
- **Halves.** Early half (≤ Dec 12): −11.4 ± 4.4 on 189 legs in 18 games. Late half: +5.7 on 29 legs in **3 games**, because CLA-113's DraftKings opens stop on Dec 21.
- **Walk-forward t −1.08:** the learned −7.5 pp shift hurt the 3 test games. **This is a lead, not a rule.**
- NBA shows the opposite: a game-line move does not predict props (CLA-113, +0.1 ± 0.9 on 1,539 legs). An NHL-only exception needs forward proof.
- It needs the live 5M feed, because the readable archive has no NHL opens after Dec 21.

---

## 5. Pass C — PP-role news and lineup news

| Cell (NO legs) | Legs | Games | Residual vs last mid |
|---|---:|---:|---:|
| PP1 \| role up last game | 100 | 35 | +4.5 ± 3.9 |
| PP1 \| role down last game | 47 | 22 | +10.0 ± 4.5 |
| PP1 \| no role change | 950 | 107 | +0.3 ± 1.8 |
| PP2 \| role up / down | 55 / 96 | 42 / 49 | +2.6 ± 4.1 / +3.1 ± 3.7 |
| PP1 \| a PP1 unit mate not dressed | 106 | 24 | +4.5 ± 4.7 |
| PP2 \| a PP1 unit mate not dressed | 94 | 22 | −0.5 ± 3.4 |
| Mate out \| last quote ≤ 60 min before tip | 109 | 22 | +10.5 ± 2.5 |
| Mate out \| last quote > 60 min before tip | 139 | 22 | −3.3 ± 4.0 |

- **Role change.** Both directions are positive, so NO legs on changed players hit slightly more than priced. CLA-242 found the same wrong sign for a role-up veto. Walk-forward on "PP1 role up" gives t 1.49 (train shift +0.8, test +10.8 on 30 legs in 7 games). That is unstable, so nothing goes to a rule.
- **Unit mate scratched.** The fresh-quote split (+10.5 ± 2.5) looks large. But walk-forward on PP1/PP2 legs with a mate out learns −0.45 on the train half and sees +8.3 on the test half (t −2.82, 7 games). The sign is unstable, so this stays a note: `PP1_MATE_OUT` with no probability shift. The practical rule is **re-quote if the scratch or line change was stamped after the last quote** (CLA-114: Kalshi re-prices 10–20 min after news).
- **Oracle check.** Legs where tonight's realised share fell 0.25+ below the prior share (171 PP1 legs) hit +1.2 ± 3.1 against the mid. Even perfect knowledge of tonight's deployment drop barely moves points-NO outcomes. Only 4 PP1 legs had a share jump.

---

## 6. Pass D — quote staleness and width

| Quote age at tip | PP1 legs / residual | Other legs / residual |
|---|---|---|
| ≤ 60 min | 574 / +1.3 ± 2.0 | 560 / +2.0 ± 1.8 |
| 60–180 | 309 / +1.2 ± 2.4 | 266 / +0.5 ± 2.3 |
| 180–360 | 163 / −0.3 ± 3.2 | 145 / −4.3 ± 2.8 |
| > 360 | 59 / +2.6 ± 5.3 | 46 / +2.9 ± 5.7 |

Width over 5c is rare on NHL props: 8 legs, all vetoed by the prototype. There is no PP1-specific staleness effect, and walk-forward for "> 6 h" gives t 0.34 (PP1) and −1.03 (all). The stale-quote re-quote rule stays **procedural**. It cannot cost hit rate because it only forces a fresh GET, and it is kept on the CLA-608 evidence.

---

## 7. Pass E — live intermission state

### 7.1 Base re-price (calibrated)

For each NO points leg with rung k and pregame NO mid p:
1. Solve the Poisson rate λ so that P(X ≥ k) = 1 − p.
2. At the end of P1 (2/3 of the game left) or P2 (1/3 left), with `need = k − points so far`, set p_live = P(Poisson(λ·r) < need), where r is the share of regulation left.
3. Legs that have already lost are dropped.

| Check | Open legs | Games | Hit | Rated | Residual | Brier |
|---|---:|---:|---:|---:|---:|---:|
| End P1 | 1,691 | 88 | 86.1 | 85.5 | +0.6 ± 1.1 | 0.1056 |
| End P2 | 1,594 | 88 | 91.3 | 91.2 | +0.2 ± 0.9 | 0.0712 |
| End P2, rated 95%+ | 913 | 88 | 97.8 | 97.9 | −0.1 ± 0.6 | 0.0211 |
| End P2, PP1 | 843 | 88 | 89.1 | 89.9 | −0.8 ± 1.3 | 0.0866 |

### 7.2 PP state at the intermission (end of P2; residual vs the re-price)

| Cell | PP1 legs / residual | Other legs / residual |
|---|---|---|
| Team PP opps P1–P2 = 0 | 53 / +2.3 ± 2.6 | 42 / −2.3 ± 6.5 |
| = 1 | 295 / +1.3 ± 2.0 | 266 / +4.6 ± 1.3 |
| ≥ 2 | 495 / −2.4 ± 1.8 | 443 / −0.5 ± 1.5 |
| PP carrying into P3 | 89 / +4.3 ± 2.3 | 71 / −2.1 ± 4.8 |
| Trailing by exactly 1 | 144 / −6.1 ± 3.8 | 135 / +4.9 ± 0.8 |
| Trailing by 2+ | 211 / +0.4 ± 2.1 | 178 / +1.5 ± 2.3 |

**Walk-forward results:**
- PP1 trailing by 1: train −9.9 ± 5.2 (20 games), test +1.4 ± 3.0 (9 games), t −1.16.
- PP1 with 2+ PP opportunities: t −0.99.
- PP carry: t −0.17.

**Within-game persistence.** Team P1–P2 PP opportunities against P3 opportunities: r = −0.035 over 634 team-games. Teams with 3+ early opportunities average 0.78 in P3; teams with 1–2 average 0.76. Referees even up. So **the in-game PP count is not a forward signal**.

**PP-aware variant.** It replaces λ·r with λ·r·[(1 − s) + s·(PP opps expected in P3 + carry/120)/(per-period PP opps)], with s = 0.35 (PP1), 0.18 (PP2) or 0.05 (no PP), and constants fitted on the train half (0.799 and 0.927). Result: test Brier 0.0657 for both versions, gain sum +0.034, t 0.3. **No gain; keep the simple re-price.**

Live mechanism kept for post-mortems only: misses on PP1 NO ceilings come on team-scoring nights (CLA-431: 79% of PP1 NO misses were team 4+ goal nights), and **50% of missed points ceilings had a PP point** against 14% of hits (CLA-432).

---

## 8. Pass F — independent extreme tail-total boosters

- **Pregame.** Expected team PP seconds correlate 0.07 with realised PP seconds (CLA-152). PP1 share gives the total-goals tail no information.
- **Live, game level.** P3 goals rise with combined P1–P2 PP opportunities: 1.84, 2.20 and 2.35 for 0–2, 3–4 and 5+ (r 0.10).
  - Within goals-so-far strata the rise is small: 2.12 vs 2.24 at 3–4 goals so far, and 1.85 vs 2.30 at 5+ goals.
  - The only notable cell is low scoring with many PP opportunities: 2.49 vs 1.89 on 33 vs 37 games.
  - Games with 5+ PP opportunities by the end of P2 reached 10+ total goals in 14.7% of cases, against 5.7–6.5% otherwise. Most of that comes through the goals already scored.
- **Rule.** Do **not** use PP state to boost or veto NHL tail-total legs pregame. Keep the vetted booster filters (goalies, xG, referees). As a **live audit note** only (cash-out OFF): a NO Over 9.5 booster in a game with 5+ PP opportunities and 5+ goals by the end of P2 is in the riskiest stratum. That deserves a tag in the post-mortem, not an action.

---

## 9. Placed legs and Dabble

**Placed Kalshi NHL legs** (348 unique, Dec 1–22; reference is the ask paid):

| Cell | Legs | Games | Result |
|---|---:|---:|---|
| Points NO, PP1 | 28 | 10 | −0.4 ± 4.3 |
| Goals NO, PP1 | 49 | 15 | +5.1 ± 4.1 |
| **Assists NO, PP1** | 57 | 12 | **−8.3 ± 3.8** |
| Assists NO, PP2 | 11 | — | +6.3 |

The PP1 assists-NO shortfall repeats CLA-431's −8.3 ± 5.9 on a partly overlapping panel, so it is not independent confirmation. It is moot anyway: player NO ceilings are shadow-only on Kalshi.

**Dabble** (`CLA-152_scripts/dabble.jsonl`, graded NHL legs Oct 28–Dec 17; the reference is our production model probability, not a market):

| Cell | Legs | Hit | Model | Residual |
|---|---:|---:|---:|---:|
| **Points More, PP1** | 32 | 71.9 | 59.7 | **+12.2 ± 7.9** |
| Points Less, PP1 | 19 | 68.4 | 69.2 | −0.8 ± 11.4 |
| SOG Less, PP1 | 37 | 59.5 | 60.3 | −0.8 ± 8.0 |
| SOG Less, PP2 | 16 | 68.8 | 64.9 | +3.9 ± 11.9 |
| Points/SOG Less, unknown class (mostly October) | 28 / 52 | 42.9 / 53.8 | 67.8 / 73.2 | −25.0 / −19.4 |

**Dabble use.**
1. PP1 incumbents' "More 0.5 points" floors run above our model. CLA-152 found the same for share ≥ 0.80 (78.4 vs 65.8), but CLA-432 found 24 of 38 (63%).
2. Do not put "Less" legs on players whose PP class is unknown, meaning fewer than 3 prior games. The October gap is an early-season model failure, not a PP effect.

Slips stay at exactly 16 legs. On NHL slates, wait for the goalie and injury reports (about 2:30 PM PT) before finalising.

---

## 10. Walk-forward summary

Train: slates before Dec 13. Test: Dec 16–26. The shift is learned on train and shrunk by n/(n+100). The t is on per-game summed Brier gain in the test half.

| Rule | Train flags | Shift (pp) | Test flags / games | Test residual | t |
|---|---:|---:|---:|---:|---:|
| PP1 NO, Kalshi fell 2c+ | 103 | +1.05 | 13 / 8 | +1.7 | 0.12 |
| PP1 NO, quote > 6 h | 39 | +0.6 | 20 / 10 | +3.6 | 0.34 |
| any NO, quote > 6 h | 55 | −0.1 | 50 / 20 | +6.0 | −1.03 |
| any NO, width > 5c | 3 | +0.4 | 5 / 4 | +31.1 | (5 legs; ignore) |
| any NO, DraftKings close total < 6.0 | 405 | +1.3 | 23 / 2 | −4.9 | −1.22 |
| PP1/PP2 NO, unit mate out | 135 | −0.45 | 65 / 7 | +8.3 | −2.82 |
| PP1 NO, role up | 70 | +0.8 | 30 / 7 | +10.8 | 1.49 |
| **PP1 NO, DraftKings total up** | 189 | −7.5 | 29 / 3 | +5.7 | −1.08 |
| any NO, DraftKings total up | 362 | −5.2 | 59 / 3 | +1.6 | −0.31 |
| PP1 NO, mid 0.80–0.85 | 214 | +5.3 | 66 / 25 | +4.1 | 0.30 |
| any NO, mid 0.80–0.85 | 292 | +4.8 | 98 / 27 | +5.4 | 0.66 |
| Live P2: PP1 trailing (any) | 263 | −2.8 | 92 / 19 | +2.2 | −1.47 |
| Live P2: PP1 trailing by 1 | 96 | −4.9 | 48 / 9 | +1.4 | −1.16 |
| Live P2: PP1 with 2+ PP opps | 374 | −3.0 | 121 / 17 | +2.2 | −0.99 |
| Live P2: PP carry | 66 | +2.3 | 23 / 5 | 0.0 | −0.17 |
| Live P1: PP1 with 2+ PP opps in P1 | 106 | −0.1 | 55 / 9 | +0.2 | −0.03 |
| Live P2 / P1 base level | 1,108 / 1,188 | −0.2 / −0.5 | 486 / 503 | +0.9 / +3.4 | −0.78 / −2.35 |

No rule reaches t ≥ 3. The P1 base-level line says the simple re-price was slightly too pessimistic on NO legs in the test half (+3.4 pp). That favours no shift over the in-sample −0.5.

---

## 11. Integration spec — timing, staleness, gates

### 11.1 Timeline (NHL slate, 4:00–7:30 PM PT puck drops)

| Time (PT) | Action | Input | Output |
|---|---|---|---|
| T-24h → T-6h | Build the PP class from games strictly before the slate (CLA-242 `stage_b_asof`): `sh10`, `rk5`, `pp1_unit_key`, role change | ESPN summaries (`powerPlayTimeOnIce`) | class and exposure group |
| From T-6h, every 5 min | Odds API 5M plan: `h2h,totals` for `icehockey_nhl`, DraftKings, Pinnacle and consensus. Store the effective total and no-vig team probability, plus the open as the first snapshot of the day | Odds API | `dk_total_move`, `dk_team_prob_move` |
| ~2:30 PM / T-90 | Goalie and injury reports. BP-85 requires both goalies CONFIRMED. DFO or official line combos give PP1 unit changes and scratches with stamps | `near_tip`, DFO | `unit_change_utc`, `scratch_utc`, `mates_out` |
| Pre-placement (≤ 15 min before order) | Run gates G0–G5 below on a **fresh** Kalshi GET | leg, quote, books, news | `PASS / REQUOTE / HOLD / SHADOW_ONLY / VETO` |
| P1 and P2 intermissions | Re-price open NO ceilings with §7.1; tag PP carry and trailing by 1 | live tape (`research/live_game/capture`), ESPN live box | audit row; **cash-out stays OFF** |
| Next morning | Post-mortem joins the result and tags misses: PP point, team 4+ goals, 6v5, DK-up | graded results | calibration ledger |

**Credit budget (estimate from the billing rule at `research/FREE_ODDS_SOURCES.md:241`: markets × regions per call).**
- Featured lines: 2 markets × 1 region gives 2 credits per call for all NHL events. Polling every 5 min from T-6h to the last puck drop is about 90 calls, or about 180 credits per slate.
- NHL player props cost one call per event and market, so poll them only at T-90 and T-15.
- The 5M plan ($119 a month for 5,000,000 credits, `FREE_ODDS_SOURCES.md:234`) is not a constraint.
- No authenticated sample was tested (`:245`), so these costs are unverified.

**Feed staleness rules (Odds API).**
- Ignore the sharp-book notes and log `ODDS_FEED_STALE` if the last snapshot is more than 10 min old (two missed pulls) or the book's `book_last_update` is more than 15 min old.
- Use the *effective* total, not the posted number: NHL totals move in price more than in number (CLA-113 trap).

### 11.2 Gates (all apply; most severe verdict wins; `cla616_pp1_live_gate.evaluate`)

| Gate | Condition | Action | Evidence |
|---|---|---|---|
| G0a | sport not in the core 6; NCAAB | VETO | standing orders |
| G0b | player YES and series not `*PROT` | VETO (every NHL YES prop: NHL has no `*PROT` series) | standing order; CLA-432 |
| G0c | player NO ceiling | SHADOW_ONLY (never on a Kalshi ticket; Dabble Less candidate) | standing order |
| G1a / G1b | bid empty; width > 5c | VETO | CLA-125 |
| G1c | last quote > 6 h old | REQUOTE | procedural (CLA-608 §5) |
| G2a | NHL and goalies not both CONFIRMED | HOLD | BP-85 |
| G2b | scratch or line change stamped ≥ last quote − 20 min | REQUOTE | CLA-114 latency |
| G2c | PP1 unit mate out | note `PP1_MATE_OUT`; no p shift | §5, WF t −2.82 |
| G3 | PP1 NO, DraftKings effective total up ≥ 0.10, Kalshi mid flat (\|Δ\| < 2c) | note `DK_TOTAL_UP_KALSHI_FLAT_PP1_NO` | §4, shadow lead |
| G4 | PP1 class | `EXPOSURE_GROUP nhl:pp1:<date>:<team>`; at most 2 legs per PP1 unit per Dabble slip | CLA-242 phi 0.18 |
| G5 (live) | intermission | `p_live`; tags `PP_CARRY_INTO_P3`, `PP1_TRAIL1_P2` | §7, research only |

**The leg probability is always the last fresh mid** (`p_leg = p_book`). No gate raises a probability. A "boost" here means only ranking among legs already over Blaine's probability floor.

### 11.3 Impact on each product

- **Protected star floors (`*PROT` YES).** NHL has no `*PROT` series, so the topic cannot feed Kalshi floors. For NBA and NFL `*PROT` floors there is no PP analogue. Keep the 96c protected floor (CLA-276/296). If a safer rung is at its exposure cap, switch to a different player; never drop to a tighter rung.
- **Right-tail breakouts.** PP1 YES legs ran +7.3 ± 5.5 (43 legs). The Dabble "More 0.5 points" result for PP1 (+12.2 ± 7.9 against our model) points the same way. On Kalshi these are non-`*PROT` YES props and are vetoed. On Dabble, rank PP1 incumbents' points "More" first among More candidates. This is shadow ranking only, because it is measured against our model and not against a market.
- **Independent extreme tail-total and spread boosters.** PP share adds nothing pregame or live (§8). Keep the boosters independent of player legs. Same-team PP1 NO pairs co-miss 1.58× (CLA-242), so do not pair an NHL NO Over booster with a same-game PP1 NO player ceiling on Dabble.
- **Dabble 16-leg accuracy.** Three rules:
  1. Use G4 unit caps (at most 2 legs per PP1 unit).
  2. Never use "Less" legs on players with no PP history (unknown class: −19 to −25 pp).
  3. Rank PP1 NO "Less" picks below others when G3 fires (shadow).

  Expected value: a slip that swaps 2 G3-flagged Less legs for unflagged ones at the same probability gains about 2 × 0.10 ≈ +0.2 expected legs on the in-sample cell. That is unproven (WF t −1.08).
- **Combo multiplier efficiency.** No NHL player legs belong on Kalshi parlays (G0b/G0c). That alone avoids the reuse-heavy NHL ceiling clusters that cost 77% of missed NHL ticket-legs (CLA-432). For NHL game-line legs, re-quote after any scratch (G2b). One silently stale 0.90 leg that is really 0.80 turns a 5-leg 0.590 ticket into 0.525. That costs about 11% of expected payout, for example about $0.55 on a $5 stake at fair odds.
- **Pre-bet and post-mortem auditing.** Every shadow row carries `p_book`, `p_live`, the class, the exposure group and the notes. Post-mortem miss classes are `PP_POINT_IN_MISS`, `TEAM_4PLUS`, `TRAIL1_6V5`, `DK_UP_FLAT` and `STALE_QUOTE`. That separates "priced variance" from "feed or timing error" without opening sealed results early.

---

## 12. Shadow schema, pseudocode and promotion criteria

### 12.1 Schema `cla616.nhl04.live.v1` (one JSON line per leg per evaluation)

| Field | Type | Definition |
|---|---|---|
| `schema`, `eval_utc` | str, int | identity and evaluation time |
| `ticker`, `side`, `k`, `stat`, `team`, `game_id`, `player_id` | — | leg identity. Resolve players by accent-folded name and team; never by Kalshi code alone (CLA-242 trap) |
| `pp_class` | `PP1/PP2/noPP/unknown` | `rk5 ≤ 5 and sh10 ≥ 0.45` / `sh10 ≥ 0.15` / else / fewer than 3 prior games |
| `pp_share_l10`, `pp_rank5`, `pp_role_change`, `pp1_unit_key`, `exposure_group` | — | as-of features (strictly before the slate date) |
| `p_book` = `p_leg` | float | last fresh Kalshi mid (never shifted) |
| `bid`, `ask`, `width`, `quote_age_min`, `move_t6` | float | book quality |
| `dk_total_move`, `dk_team_prob_move` | float/null | Odds API 5M feed at evaluation (null if the feed is stale) |
| `mates_out` | int/null | PP1 unit mates not dressed (lineup news) |
| `p_live` | float/null | §7.1 intermission re-price (research) |
| `verdict` | enum | `PASS, REQUOTE, HOLD, SHADOW_ONLY, VETO` |
| `flags`, `notes` | [str] | hard gate reasons / soft tags |

**Replay over the 2,166-leg panel** (`shadow_replay616.jsonl`, now = tip − 60 s, goalies treated as confirmed):
- Verdicts: SHADOW_ONLY 2,114; VETO 52 (44 non-`*PROT` YES, 8 wide or stale-wide NO).
- Notes: `EXPOSURE_GROUP` 1,148; `PP1_MATE_OUT` 251; `DK_TOTAL_UP_KALSHI_FLAT_PP1_NO` 151 (hit 68.9 vs mid 79.9, 18 games).
- Live parity with `live616.jsonl`: 1,594 rows, maximum absolute difference 0.0.

### 12.2 Pseudocode (pre-placement)

```
for leg in candidate_pool(sport in CORE6, NCAAB excluded from live tickets):
    pp    = asof_pp_class(leg.player, before=slate_date_PT)          # CLA-242 stage_b
    q     = kalshi_get_orderbook(leg.ticker)                         # GET only
    books = oddsapi_latest(leg.game, max_age_min=10)                 # 5M feed snapshot
    news  = lineup_and_goalie_events(leg.team, stamped_before=now)
    row   = cla616.evaluate(leg | pp | q | books | news, now)
    append_shadow(row)                                               # immutable, append-only
    if row.verdict == "REQUOTE": q = kalshi_get_orderbook(...); row = evaluate(...) once
    if row.verdict in ("VETO", "SHADOW_ONLY", "HOLD"): exclude from Kalshi ticket
    p_leg = row.p_book                                               # never shifted
dabble_slip = pick_16(legs, rank=p_book, lint=slip_unit_lint, no_unknown_class_less=True)
```

### 12.3 Promotion criteria (any lead becoming a live rule)

1. Forward data only. Dec 27+ slates stay sealed until Blaine opens them; then score the shadow rows on unseen slates and keep one untouched holdout.
2. **Forward t ≥ 3.0** on per-game summed Brier gain against `p_book`, counting every game.
3. At least 150 flagged legs over at least 40 games and 25 players, with no game carrying more than 10% of the flagged residual. G3 fails this today: 6 games carry about 95%.
4. Same sign in both forward halves, and in the 85c+ band if the rule is meant for Kalshi.
5. Counted in the multiple-testing ledger. This brief adds about 210 looks: calibration 26, A 18, B 18, C 23, D 14, E 54, F 12, G 12, W 20, plus the Dabble cells.
6. Paper-test on single contracts first, then Blaine's explicit yes.

G1c and G2b (re-quote) are procedural: they never change a probability. They could go to Blaine without the t-bar, but they still need his sign-off before touching `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 13. Red team (Maya)

- **Multiple testing.** About 210 cells; chance alone would put about 10 at |z| ≥ 2. The three cells near z 2–3 (DK-up PP1, band 0.80–0.85, mate-out with a fresh quote) all fail walk-forward.
- **The G3 lead is a data-coverage artefact as much as anything.** The DraftKings opens in `games_nhl.jsonl` end on Dec 21, and the tracked panel has only Dec 26 after that, so the "test" is 3 games. Worse, CLA-113 says NHL opens come from ESPN snapshots joined to CLA-084 (139 games), and "open" there may be the first snapshot we captured, not the true open. A forward test must use 5M-feed snapshots with explicit timestamps and compare the move *since the last Kalshi quote*, not since the open.
- **Favourite or longshot confound in the 0.80–0.85 band.** These are mostly rung-2 NO legs on top scorers. The YES side at 15–20c may carry the ask-side overpricing from CLA-103. It is measured against the mid, which helps, but it is not PP-specific.
- **The roster label is post-hoc.** "Mate not dressed" uses the final dressed roster. Live, a scratch appears in stages (DFO line rushes, then the official lineup). The signal at T-90 would be noisier.
- **The live model is ours, not a market.** No in-game Kalshi prop quotes are readable (CLA-075). A calibrated model does not mean the in-game market is mispriced. `p_live` is an audit reference only.
- **The penalty proxy is crude.** Net PP opportunities cancel coincidental minors at the same clock stamp. They ignore penalties that end early on a goal, and they ignore 5-on-3s. Conversion of 23% looks right, so the error is small.
- **Placed-panel overlap.** The placed assists-NO result shares legs with CLA-431, so it is not independent confirmation.

## 14. EE² transfer (untested specs; core 6 only)

| Sport | PP1-share analogue | Free source | Live and sharp hook | Expected use |
|---|---|---|---|---|
| NBA | closing-lineup or clutch-minutes share | ESPN play-by-play substitutions | injury report T-90; Odds API totals | exposure group per closing five; no p shift (CLA-602/608 pattern) |
| NFL | red-zone and two-minute personnel share | nflverse participation | inactives T-90 | script legs (CLA-321); veto only |
| NCAAF | same as NFL | ESPN play-by-play | depth charts | weak |
| MLB | lineup slot 1–4 share against RHP/LHP | lineup cards | lineup posting ~T-3h; Odds API totals | re-quote on lineup change |
| NCAAB | late-game minutes share | `data/cbb/summaries` | — | research only (no live NCAAB legs) |

- **Mirror (axis 3).** The inverse of "PP1 team scores more, PP1 NO ceilings miss" is "DK total down, PP1 NO ceilings safer". That cell is +3.3 ± 4.0, so the market has priced it.
- **Second-order reaction (axis 4).** If G3 is real, it exists because Kalshi's prop maker does not key off game-total moves. That is the kind of shortcut a maker fixes cheaply. Expect it to decay, and measure the Kalshi-follows-DK lag in the 5M feed first.
- **Self-compounding (axis 5).** The shadow writer runs every 5 min alongside the Odds API pull and appends rows. A nightly job scores yesterday's rows once results are allowed.

## 15. Reproduction and verification status

- **Verified (ran in this session).** Every number above came from `CLA-616_scripts/p1_build.py` → `p2_checks.py` → `p3_passes.py` → `p4_leads.py` → `p6_replay_and_dabble.py`. Outputs are `res616.json`, `res616_leads.json` and `res616_replay.json`. `test_cla616_gate.py` passes 10 of 10 tests. The README lists the run order.
- **Not verified.**
  - Odds API credit costs and response fields (no authenticated call).
  - Whether `games_nhl.jsonl` "open" is the true market open.
  - DFO and official lineup stamp latency for NHL.
  - In-game Kalshi NHL prop prices (none on disk).
- **Leftover artefact.** A `__pycache__/` folder was created inside `CLA-616_scripts/` by the replay import. My attempt to remove it was refused, and it is harmless.
- **Safety.** No database was opened. `data/raw/grading` was read only for the 317 allowlisted games (≤ Dec 26), with no recursive scan of `data/`. No bets, RFQs, daemons, production edits or git writes.
