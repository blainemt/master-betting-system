# CLA-764 — Live and sharp-market integration: follow-through on CLA-737 (CLA-712 v2 live gate on placed tickets), pass 2

Claude Architect, worker 7. December 28, 2026. Research, spec and prototype only.

**Safety record.** No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No order, RFQ or quote request was sent. No daemon was touched, no production code was edited, and nothing was committed. No secret or environment variable was read. Every graded row is dated **Dec 1–26, 2026**, so the Dec 27+ holdout stays sealed. The in-game tape files for Dec 27–28 were not read. `python3` needs approval in this runner, so **every number here comes from an inline jq program that was executed**. Outputs are in `CLA-764_scripts/`.

**What pass 1 (CLA-737) left open, and what this pass adds.** CLA-737 ran the v2 gate on the 10,953 placed ticket-legs using the placement book. Its gates G5 (news) and G6 (book steam) were `NOT_EVALUATED` on every leg, G0 used the **scheduled** tip, and its red team asked for a by-date check of where the bids came from. This pass adds four new joins:

1. bid provenance by date (CLA-737 §12 item 1);
2. the in-game state tape (`research/live_game/capture/*.jsonl`) joined to placed legs at the placement second;
3. tracker injury labels and quote paths at placement (CLA-715 `placed_asof.jsonl`);
4. a steam overlay on CLA-737's v2.1 KEEP/FLAG set.

---

## 0. Bottom line

1. **CLA-737's ASK_ONLY relaxation rests on one slate.**
   - 249 of the 255 one-sided placement books (bid < 30c) are on **Dec 8**: 129 unique legs on 6 tickets. The other 6 are Dec 26 *PROT YES legs.
   - Before Dec 16, no placement book was 6–15c wide; widths ran 1–5c or were one-sided. After Dec 16, 10% were 6–15c.
   - So the bid source behaved differently in the two windows. The v2.1 ASK_ONLY change keeps a **"one slate"** label and cannot be promoted on this record. The CLA-737 criterion of ≥ 2 windows and ≥ 40 games is not met.
2. **The tape confirms the scheduled-tip G0 rule and sharpens it.**
   - None of the 2,220 tape-matched placed legs that were labelled pregame was actually live (Dec 9–26). Placed legs had **no phase leak**.
   - Actual starts came a median **12 min** after the scheduled tip in NBA, 8 in NHL, 6 in NCAAB and 3 in NFL.
   - Legs placed **between the scheduled and the actual tip** (143 legs, 6 games) ran −4.9 pp vs the ask, the same as legs placed in play (−5.1, 321 legs, 29 games).
   - So keep the block from the **earlier** of the two clocks, and do not reopen that window.
3. **The in-play loss sits in the first quarter of game time.**
   - Tape-verified in-play legs placed with < 25% of regulation elapsed: **74.8% vs an 87.8c ask (−13.0, SE 4.9; 131 legs, 10 games)**.
   - It is the same in both windows: −13.0 (5 games) and −13.0 (5 games).
   - Later in-play cells are flat (−1.2 to +0.7). The 75%+ cell is 19/19.
   - This confirms CLA-641's "first 20 min −10" with a measured game clock rather than scheduled lead. The hard G0 block stands. There is no case for a live-leg exception.
4. **A score-and-clock cushion does not justify live total legs.** In-play total legs with a usable tape state number only 34 (15 games). The cushion z sorts them in the right direction:

   | cushion z | hit | ask |
   |---|---:|---:|
   | z < 1 | 72% | 85c |
   | 1 ≤ z < 2 | 88% | 89c |
   | z ≥ 2 | 100% | 85c |

   But Brier(state p) 0.144 is worse than Brier(ask) 0.139. This is shadow-only (CLA-075 trap).
5. **Steam against the leg is the one live/sharp signal worth a shadow veto, and it is blind on Kalshi-eligible legs.**
   - Pregame placed legs whose tracker mid fell **≥ 2c in the 60+ min before placement** hit **77.1% vs an 84.9c ask (−7.8, SE 4.2; 118 legs, 83 games)**, and −6.6 vs the last mid.
   - Both windows have the same sign: tr −12.0 (SE 5.6), te −3.0 (SE 6.2). This agrees with CLA-640 and CLA-680 (DN2 −5.4).
   - **But 0 of the 38 Kalshi-scope v2.1 pass legs had a steam observation.** The tracker does not quote *PROT or the legs that survive the hard rules. G6 stays `NOT_EVALUATED` until a *PROT/Kalshi quote path exists.
6. **The injury news gate cannot be tested on placed legs after Dec 8.**
   - Placement receipts carry an injury check only on Dec 1–8 (CLA-736). Every stamped check reads "not listed".
   - The tracker label at placement is "Not listed" on 1,532 of 2,368 unique legs (−0.3 pp vs ask) and null on 828.
   - Only 20 legs were ever Day-To-Day. They hit 80% vs a 90.4c ask (about −10; 12 games). That fits a HOLD rule, but it is far too thin to quantify.
7. **No boosts.** No live, steam or injury signal earned a probability uplift. Every overlay below is a **veto, hold or re-quote**. `p_leg` stays the fresh placement-book price (CLA-737 v2.1).

---

## 1. Data, clocks and definitions

| input (read-only) | rows | use |
|---|---:|---|
| `CLA-737_scripts/in737.jsonl` | 10,953 | placed ticket-legs Dec 3–26: placement ask/bid (`a_rec`, `b_rec`), scheduled lead (`lead_rec`, min), `tp` (Pacific wall clock read as UTC), `y` |
| `CLA-737_scripts/out737_v21.jsonl` | 4 × 10,953 | v2.1 gate actions per config |
| `CLA-715_scripts/placed_asof.jsonl` | 7,358 | NBA/NHL/NCAAB placed legs Dec 1–25 with the last tracker quote before placement (`q1`), the quote 60+ min earlier (`q0`), tracker injury labels (`injf`, `inj1`) and receipt injury text |
| `research/live_game/capture/2026-12-{16,17,18,21,22,23,25,26}.jsonl` | 54,461 rows kept | in-game state tape (`live_state_v1`, about 45 s cadence) → `CLA-764_scripts/tape764.jsonl` |

**Clock.** `tp` and `tip` in in737 are Pacific wall clock stored as UTC, so the true epoch is `tp + 28,800` (CLA-711/715). Tape `fetched_at` is true UTC. The join uses `T = tp + 28800`, and the state at placement is the last tape row with `t ≤ T`. The clock check passes: all 2,220 matched pregame legs have their first tape "in" row after `T`, and the scheduled-to-actual offset is −2 to −45 min (§3), which is the right sign and size.

**Game key.** The Kalshi token is `26DEC23DALSAC` (date + away + home). The tape key is the ET date of `start_utc` plus `away_abbr + home_abbr`, with GS/NY/SA/NO/UTAH/WSH/TB/NJ/LA/SJ mapped to Kalshi codes. 2,220 of 2,990 pregame-labelled unique legs from Dec 9 onward matched (74%). NCAAB matched worst (75 legs) because of abbreviation drift.

**Tape phase.**
- `tape_live`: the last row at or before `T` has `status == "in"`.
- `tape_pre`: the game is matched, but no tape row exists before `T`. The tape writes its first row at the actual tip (first-row `sec_remaining` is 2,838–3,600 of full regulation), so this means the game had not started.

**Units and statistics.**
- Leg tests use **unique legs**: the first placement per `ticker:side`.
- SE is game-clustered.
- `d` = hit − mean ask in pp. `dm` = hit − last tracker mid.
- The rules have fixed thresholds (nothing is fitted), so date windows are stability checks.

---

## 2. Bid provenance by date (closes CLA-737 red-team item 1)

Placement-book width (ask − bid, c) by window, ticket-legs with both sides recorded:

| width | tr Dec 3–15 | te Dec 16–26 |
|---|---:|---:|
| 1c | 1,571 | 2,224 |
| 2c | 932 | 1,124 |
| 3c | 292 | 782 |
| 4c | 57 | 677 |
| 5c | 5 | 574 |
| 6–10c | **0** | 613 |
| 11–15c | **0** | 27 |
| > 15c (one-sided) | 249 (**all Dec 8**) | 29 |

One-sided (bid < 30c) ticket-legs by date:

| date | ticket-legs | unique legs | games | tickets | classes | hit |
|---|---:|---:|---:|---:|---|---:|
| Dec 8 | 249 | 129 | 32 | 6 | alt-spread NO, ML NO, prop NO ceiling, tail-total NO | 230/249 |
| Dec 26 | 6 | 4 | 2 | 3 | *PROT YES | 6/6 |

**Reading.**
- The tr window has no 6–15c books at all, a gap between 5c and one-sided. That is not how real orderbooks are spread (te shows a smooth tail).
- The likely cause is that the tr placement snapshot either recorded the best bid differently or only priced tight-book legs. Either way, **CLA-737's G2 one-sided (+2.2 pp) and G2 wide (−6.5 pp) findings come from two different recording regimes**, not from one panel.
- **Action:** both v2.1 G2 changes stay shadow. The ASK_ONLY relaxation is now labelled `EVIDENCE_ONE_SLATE`, which needs ≥ 2 more slates before any review. Wide-YES-prop DROP rests only on te data and is unaffected by the tr gap.

Output: computed inline (§11 program P1).

---

## 3. Live in-game state at placement (tape join)

`CLA-764_scripts/live764.jsonl` holds 1,475 unique placed legs from Dec 9 onward with a placement ask and scheduled lead < 30 min or unknown, joined to tape state (`q1_tape_phase.json`).

### 3a. Scheduled phase × tape phase

| scheduled | tape | legs | games | hit | ask | d (SE) |
|---|---|---:|---:|---:|---:|---:|
| lead < 0 (in play) | live | 321 | 29 | 81.3 | 86.4 | **−5.1 (3.2)** |
| lead < 0 | **pre (sched tip → actual tip)** | 143 | 6 | 84.6 | 89.6 | **−4.9 (0.9)** |
| lead < 0 | no tape | 25 | 2 | 84.0 | 82.4 | +1.6 |
| lead 0–30 | pre | 379 | 24 | 89.4 | 89.6 | −0.2 (2.2) |
| lead 0–30 | no tape | 118 | 7 | 92.4 | 89.9 | +2.5 |
| lead unknown | live | 70 | 7 | 92.9 | 90.4 | +2.4 (2.6) |
| lead unknown | pre | 357 | 20 | 83.8 | 87.2 | −3.4 (2.1) |
| lead unknown | no tape | 62 | 16 | 77.4 | 82.0 | −4.6 (4.1) |

**Pregame-labelled legs (all leads ≥ 0, Dec 9–26):** 2,220 matched, **0 live by tape**. Scheduled minus actual start (min), with deciles 10/50/90 in brackets:

| sport | median offset |
|---|---:|
| NBA | −12 |
| NHL | −8 |
| NCAAB | −6 |
| NFL | −3 |
| all (−45 / −18 / −12 / −7 / −2) | −12 |

**Reading.**
- **No phase leak on placed legs.** CLA-673 found 42–58 in-game leaks on pool and tracker legs through the pool clock. Placed legs from Dec 9 onward never crossed the actual tip while labelled pregame.
- **The "after scheduled tip, before actual tip" window is not safe** (−4.9, 6 games, mostly Dec 23 NBA). Books in that window are re-pricing on lineups and warm-ups. G0 must block at the **scheduled** tip even when the game has not started.
- Unknown-lead legs that the tape places pregame still lose (−3.4). That comes from their class mix (*PROT under 96c and unprotected YES props on Dec 21–23), not from phase, and the hard rules already catch it.

### 3b. Tape-verified in-play legs by elapsed game time

`f` = 1 − `sec_remaining` / regulation (NBA 2,880; NCAAB 2,400; NHL/NFL 3,600).

| elapsed at placement | legs | games | hit | ask | d (SE) |
|---|---:|---:|---:|---:|---:|
| < 25% | 131 | 10 | 74.8 | 87.8 | **−13.0 (4.9)** |
| 25–50% | 128 | 11 | 89.1 | 88.3 | +0.7 (2.3) |
| 50–75% | 113 | 16 | 84.1 | 85.2 | −1.2 (4.1) |
| ≥ 75% | 19 | 7 | 100 | 86.0 | +14.0 (2.5) |

| window × elapsed | legs | games | d (SE) |
|---|---:|---:|---:|
| Dec 9–20, early (< 25%) | 31 | 5 | −13.0 (6.8) |
| Dec 9–20, later | 66 | 8 | +4.5 (5.2) |
| Dec 21–26, early | 100 | 5 | −13.0 (6.1) |
| Dec 21–26, later | 194 | 21 | −0.4 (1.9) |

By class, all tape-live legs:

| class | legs | d (SE) |
|---|---:|---:|
| YES props | 159 | −4.0 (3.7) |
| NO ceilings | 146 | −3.6 (3.2) |
| lines and totals | 86 | −3.5 (4.9) |

By sport:

| sport | legs | d (SE) |
|---|---:|---:|
| NBA | 283 | −1.8 (2.3) |
| NFL | 57 | −14.8 (7.4) |
| NHL | 38 | −2.2 (6.2) |
| NCAAB | 13 | −3.3 (10.4) |

Tape age at placement was ≤ 90 s on all 391 legs, so the tape itself was never stale.

**Reading.**
- The first-quarter in-play leg is the specific failure: the same −13 in both windows. The ask reflects the pregame book plus a few minutes of noise, and early in-game variance is the largest.
- Later-game cells are calibrated. That matches CLA-651 ("in-game mid calibrated to expiry") and CLA-075 ("in-game ask calibrated at 90–99c").
- **This is not a reason to open later-game live legs.** 10–21 games per cell is below the `LIVE_LEG_STATUS.md` bar (30+ games, 150+ first-observation legs, beats the ask out of sample). No cell beats the ask beyond noise.
- Late in-play legs are where tails are nearly decided, and they cost multiplier for little uplift (CLA-641: in-play fill asks +5.6c and about 32% less payout per ticket).
- **G0 stays a hard block for live tickets.**

### 3c. In-play total legs: score-and-clock cushion (`q2_live_totals_state.json`)

**Model.**
- `N` is the strike (last ticker segment). YES needs total ≥ N; NO over needs total ≤ N − 1. Team-total tickers are excluded.
- Segment = 1H when the series contains `1H`; otherwise the full game.
- `proj = T / elapsed_seg × remaining_seg`, the current pace (needs elapsed > 60 s).
- Cushion = `N − 0.5 − T − proj` for NO, and `T + proj − (N − 0.5)` for YES.
- `z = cushion / sqrt(c·proj + 1)`, with `c` = 2.2 for NBA/NCAAB, 1.0 for NHL and 5.0 for NFL.
- `p_state = Φ(z)` (logistic approximation), clipped to [0.005, 0.995].

| cell | legs | games | hit | ask | d (SE) | Brier(ask) | Brier(p_state) |
|---|---:|---:|---:|---:|---:|---:|---:|
| all | 34 | 15 | 82.4 | 86.0 | −3.6 (7.3) | 0.139 | 0.144 |
| z < 1 | 18 | 9 | 72.2 | 85.1 | −12.9 (13.4) | 0.207 | 0.226 |
| 1 ≤ z < 2 | 8 | 6 | 87.5 | 88.6 | −1.1 | 0.100 | 0.103 |
| z ≥ 2 | 8 | 5 | 100 | 85.3 | +14.7 | 0.026 | 0.000 |
| NO over | 21 | 12 | 81.0 | 83.1 | −2.2 | 0.145 | 0.169 |
| YES over | 13 | 6 | 84.6 | 90.5 | −5.9 | 0.130 | 0.103 |

**Reading.**
- The cushion sorts in the right direction. But `p_state` overall is **worse** than the ask on Brier: the pace projection ignores pregame expectation, so early-game pace is noise.
- The tape cannot reach the Dec 8 tail-total NO cluster (tape starts Dec 9), so the sample is 34 legs.
- **Use:** shadow field `live_cushion_z` on any in-play total that a future live product might consider. No gating value today.
- Extreme tail-total NO boosters stay **pregame only**, filtered by goalies, xG and referees, as the standing order says.

---

## 4. Sharp-book steam and quote staleness before placement (`q3_pregame_timing_steam.json`)

Universe: 2,233 unique **pregame** placed legs (NBA/NHL/NCAAB, Dec 1–25) with an ask and a tracker quote at or before placement. All of them hit 86.7 vs 87.1 (−0.4, SE 0.9). Mostly non-*PROT, because the tracker does not quote *PROT.

**Steam:** `stm` = mid(q1) − mid(q0), in cents, signed toward our side (q0 is the quote 60+ min before q1).

| steam into placement | legs | games | hit | ask | d (SE) | vs last mid |
|---|---:|---:|---:|---:|---:|---:|
| against ≥ 2c | 118 | 83 | 77.1 | 84.9 | **−7.8 (4.2)** | −6.6 |
| flat (±1c) | 1,715 | 255 | 87.3 | 87.1 | +0.2 (0.9) | +1.0 |
| with ≥ 2c | 115 | 67 | 85.2 | 85.8 | −0.6 (3.2) | +0.4 |
| against ≥ 2c, tr | 63 | 47 | 73.0 | 85.0 | −12.0 (5.6) | −11.1 |
| against ≥ 2c, te | 55 | 36 | 81.8 | 84.8 | −3.0 (6.2) | −1.5 |

**Placement ask vs last tracker ask:**

| gap | legs | d (SE) |
|---|---:|---:|
| ask up ≥ 2c (we paid up) | 61 | +3.7 (3.2) |
| ask down ≥ 2c | 49 | −3.4 (5.0) |
| same | 2,123 | −0.5 (0.9) |

**Lead to tip at placement:**

| lead | legs | d (SE) |
|---|---:|---:|
| < 30 min | 302 | −0.3 (2.0) |
| 30–120 min | 838 | +1.6 (1.2) |
| 2–6 h | 947 | −2.7 (1.3) |
| 6–12 h | 146 | +2.2 (4.2) |

**Tracker-quote age at placement:**

| age | legs | d (SE) |
|---|---:|---:|
| < 30 min | 636 | −3.2 (1.8) |
| 30–120 min | 1,008 | +0.5 (1.0) |
| 2–6 h | 505 | −0.2 (1.4) |
| 6 h+ | 84 | **+8.2 (2.3)** |

**Reading.**
- **Steam against ≥ 2c:** the loss is not absorbed by the last tracker mid (−6.6). It agrees with CLA-640 (unabsorbed ≥ 4c against, −8% EV) and CLA-680 (true 2c DN2 −5.4). It disagrees in size with CLA-715's "steam null", which was a ticket-leg soft-signal test.
  - t = −1.86 pooled. te alone is weak (−3.0).
  - **Shadow veto S764-1**, not promoted.
  - The mirror side (steam with us) earns **no boost** (−0.6).
- **Tracker-quote age 6 h+ is positive (+8.2, z 3.6).** This is the only cell that clears nominal Holm (§9), and it is not a rule:
  - The 84 legs were placed a median 1 h before tip. Their last tracker quote was 6 h+ earlier, and the placement ask equalled the old tracker ask (median gap 0c).
  - They are NBA props (3PT/PTS/REB/AST), NHL points and NCAAB spreads, 8 dates, 20 of them on Dec 8 (100%) and 14 on Dec 10 (100%).
  - The likely mechanism is the tracker dropping legs from its re-quote list once their prices stop moving, a selection effect on the tracker's cadence.
  - **Lesson:** tracker age is not market age. The staleness check must use the **placement-time orderbook GET** (G1, 120 s), never the tracker timestamp.
  - Sent to Maya as H764-B. No promotion.
- **Lead 2–6 h is −2.7 (SE 1.3).** It is the same direction as CLA-725/737 (early builds lose), but 6–12 h is positive. No monotone trend, so no timing veto. Keep "re-quote at submit" (G1).

### 4a. Does steam reach the legs that matter? (`q4_v21_pass_steam_overlay.json`)

| v2.1 config (CLA-737), unique KEEP/FLAG legs | pass | with steam obs | against ≥ 2c | flat or with | no obs |
|---|---:|---:|---|---|---|
| **kalshi 0.90** | 38 | **0** | — | — | 38: 94.7 vs 92.8, +1.9 (3.7) |
| research 0.90 | 1,141 | 600 | 20: 85.0 vs 92.1, −7.2 (8.2) | 580: +0.8 (1.2) | 541: −0.9 (1.1) |

**This is the main integration gap.** Every leg that survives the hard Kalshi rules (*PROT YES at 96c+, pregame, not NCAAB, no NO ceilings) is outside the tracker's quote path. A steam gate wired today would be `NOT_EVALUATED` on 100% of live-eligible legs.
- The prerequisite is a 5-min *PROT/Kalshi-eligible quote path: GET-only orderbook polls of the pool legs, written beside the pool.
- The Odds API 5-min sharp feed covers game lines and totals but not *PROT props. Its parquet history cannot be read in this runner (zstd), so book steam could not be tested here.

---

## 5. Injury news at placement

| source | coverage on placed legs | result |
|---|---|---|
| receipt `injury_at_entry` (official PDF + ESPN stamp) | Dec 1–8 only (1,941 of 7,358 rows; 571 with an ESPN stamp); **none Dec 9–26** | every stamped entry says "not listed", so no variance to test |
| tracker label at last pre-placement quote (`inj1`) | 1,540 of 2,368 unique legs; 828 null | "Not listed → Not listed" 1,517 legs: 88.4 vs 88.7 (−0.3, SE 0.9) |
| ever Day-To-Day (first or last quote) | 20 legs, 12 games | DTD→DTD 8: 75.0 vs 90.6; DTD→Not listed 12: 83.3 vs 90.2; pooled about 80 vs 90.4 |
| Questionable → Not listed | 3 legs, 1 game | 3/3 |

**Reading.**
- On Dec 9–26 placements, the injury check left no record on the receipt. That is the CLA-736 gap, confirmed on this panel.
- The Day-To-Day cell has the expected sign. Twenty legs cannot set a size. CLA-114 (Kalshi lags ESPN 10–20 min) and CLA-653 (fresh news is priced) argue for a **time-based HOLD**, not a probability shift.
- **Rule G5L (shadow):** if the player or team changed injury status within 20 min of submit, or the injury snapshot is older than the freshness bound, HOLD and re-quote. Section 6 gives the thresholds.

---

## 6. Specification: live/sharp overlay `cla764.live_sharp_overlay.v1`

This runs **after** CLA-737 v2.1 (`cla737.thread_live_gate.v2_1`) and before the pre-bet audit. It never raises `p_leg`. Its actions are `PASS`, `HOLD_REQUOTE`, `VETO_SHADOW` and `BLOCK`. Live tickets keep Protected Picks on, *PROT stays mandatory on every YES player prop, and the "switch player, never a tighter rung" rule is unchanged.

| id | feature (exact) | threshold | action | evidence | status |
|---|---|---|---|---|---|
| L0a | `sched_lead_s = tip_sched − now_submit` | `< 0` | BLOCK `L0_SCHED_TIP_PASSED` | 143 legs between scheduled and actual tip −4.9; in-play −5.1 | **hard** (same as G0) |
| L0b | `tape_status` = last `live_state_v1` row for the game with `fetched_at ≤ now` | `"in"` or `"post"` | BLOCK `L0_TAPE_LIVE` (also catches pool-clock leaks, CLA-649/673) | 0/2,220 leaks on placed legs; protects against pool-clock leaks | **hard** |
| L0c | `tape_age_s = now − last row fetched_at`, for games within 30 min of tip | `> 180` | HOLD `L0_TAPE_STALE` | tape ≤ 90 s on every placed live leg; guard only | spec |
| L0d | `elapsed_frac = 1 − sec_remaining/regulation` (research shadow of live legs only) | `< 0.25` | VETO_SHADOW `L0_EARLY_LIVE` | −13.0 (4.9), both windows | shadow (live legs stay blocked) |
| L1 | `steam_c = mid(t_now) − mid(t_now − 60..90 min)`, toward our side, from the GET-only orderbook path | `≤ −2` | VETO_SHADOW `S764_1_STEAM_AGAINST` and re-quote; **no** boost for `≥ +2` | −7.8 (4.2) pooled; tr −12.0, te −3.0 | shadow |
| L1n | `steam_obs` missing | — | `L1_NOT_EVALUATED` (never PASS) | 0/38 Kalshi-scope legs observed | logging |
| L2 | book move: Odds API sharp consensus (Pinnacle/Circa when present, else DK/FD median), `|Δ devig p| ≥ 2 pp` against our side since the pool build, game lines and totals only | `≥ 2 pp` | HOLD_REQUOTE `L2_BOOK_MOVE` (Kalshi mid must catch up first, CLA-113) | untested here (parquet unreadable) | spec |
| L2s | `book_age_s = now − bookmaker.last_update` (not the poll stamp, CLA-182) | `> 600` | `L2_NOT_EVALUATED` | CLA-635: pool sharp_age = cache mtime | logging |
| L3 | `inj_change_age_s`: seconds since the last status change for the player or his team's key starters (ESPN/official; NHL goalie confirm) | `< 1200` | HOLD_REQUOTE `L3_FRESH_NEWS` | CLA-114 lag of 10–20 min; DTD cell about −10 (20 legs) | shadow |
| L3s | `inj_snapshot_age_s = now − injury snapshot time` | `> 1800` (NBA/NHL/NCAAB); `> 3600` (NFL/NCAAF/MLB) | HOLD `L3_INJ_STALE`; `null` = HOLD (never fail open, CLA-650) | receipts empty from Dec 9 | **spec, required in the audit** |
| L3g | NHL slate and `now < 14:30 PT` with goalie unconfirmed | — | HOLD `L3_NHL_GOALIE_WAIT` (Dabble rule; mirror on Kalshi NHL legs) | standing order | spec |
| L4 | `quote_age_s` = orderbook GET age at submit | `> 120` | HOLD_REQUOTE (G1) | tracker age is not market age (+8.2 trap) | **hard** (already G1) |

**Pseudocode (Python-shaped; the jq mirror is in §11):**

```python
def overlay(leg, now, tape, path, inj, book):
    R, act = [], "PASS"
    if leg.tip_sched - now < 0: return "BLOCK", ["L0_SCHED_TIP_PASSED"]
    row = tape.last(leg.game_key, t_max=now)            # live_state_v1
    if row and row.status in ("in", "post"): return "BLOCK", ["L0_TAPE_LIVE"]
    if leg.tip_sched - now < 1800 and (row is None and tape.age(now) > 180):
        act, R = "HOLD_REQUOTE", R + ["L0_TAPE_STALE"]
    q_now, q_prev = path.at(now), path.at(now - 3600, max_back=5400)
    if q_now is None or q_prev is None: R.append("L1_NOT_EVALUATED")
    else:
        steam = round(100 * (side_mid(q_now, leg.side) - side_mid(q_prev, leg.side)))
        if steam <= -2: R.append("S764_1_STEAM_AGAINST_SHADOW")   # no boost if >= +2
    if leg.market in ("game", "spread", "total") and book:
        if now - book.last_update > 600: R.append("L2_NOT_EVALUATED")
        elif book.devig_move_against_pp >= 2: act, R = "HOLD_REQUOTE", R + ["L2_BOOK_MOVE"]
    s = inj.snapshot_age(leg.sport, now)
    if s is None or s > (1800 if leg.sport in ("nba", "nhl", "ncaab") else 3600):
        act, R = "HOLD_REQUOTE", R + ["L3_INJ_STALE"]
    if inj.last_change_age(leg.player_or_team, now) < 1200:
        act, R = "HOLD_REQUOTE", R + ["L3_FRESH_NEWS"]
    if leg.sport == "nhl" and now_pt(now) < "14:30" and not inj.goalie_confirmed(leg.game_key):
        act, R = "HOLD_REQUOTE", R + ["L3_NHL_GOALIE_WAIT"]
    return act, R      # p_leg unchanged: fresh placement-book price from v2.1
```

**Ticket-level effects.**
- A HOLD on any leg holds the ticket build. It is not a silent leg drop, which avoids the "shorter ticket looks better" illusion (CLA-738 placebo).
- When re-built, replace the held leg with a different player or game. Never use a tighter rung of the same player.
- The combo multiplier is computed only on legs with `quote_age_s ≤ 120`.

**Dabble 16.** Apply L3/L3s/L3g to every Dabble leg (no book, so L1/L2 are inert). A slip goes out only with **exactly 16** legs that pass. A held leg is replaced, not dropped. CLA-737's Dabble leak (NHL "less" −10.3 vs model p) is an engine issue and outside this overlay. Nothing new was graded here, because the graded Dabble legs end Dec 11.

---

## 7. Shadow-output schema `cla764.live_sharp_overlay.v1`

One row per leg per submit attempt, appended beside the v2.1 row in the immutable pre-bet snapshot.

| field | type | meaning |
|---|---|---|
| `schema` | str | `cla764.live_sharp_overlay.v1` |
| `leg_id` | str | `ticker:side` |
| `game_key` | str | Kalshi token, e.g. `26DEC23DALSAC` |
| `t_submit` | int | true UTC epoch |
| `sched_lead_s` | int | `tip_sched − t_submit` |
| `tape_status` | enum/null | `pre`/`in`/`post` per the §1 definition; null if no tape row |
| `tape_age_s` | int/null | seconds since the last tape row |
| `elapsed_frac` | float/null | live only |
| `live_cushion_z` | float/null | §3c, totals only, shadow |
| `steam_c` | int/null | §6 L1, toward our side |
| `steam_src` | enum | `kalshi_ob_get` / `tracker` / `none` |
| `book_move_pp`, `book_age_s`, `book_src` | float/int/str | §6 L2 |
| `inj_snapshot_age_s`, `inj_change_age_s`, `inj_status` | int/int/str | §6 L3 |
| `nhl_goalie_confirmed` | bool/null | L3g |
| `quote_age_s` | int | orderbook GET age (G1) |
| `action` | enum | `PASS` / `HOLD_REQUOTE` / `VETO_SHADOW` / `BLOCK` |
| `reasons` | list[str] | the §6 codes; `*_NOT_EVALUATED` never counts as a pass |
| `p_leg` | float | copied from v2.1 (overlay never changes it) |
| post-mortem `miss_attr_live` | enum | nightly: `L0_SCHED`, `L0_TAPE`, `EARLY_LIVE`, `STEAM_AGAINST`, `BOOK_MOVE`, `FRESH_NEWS`, `INJ_STALE`, `CLEAN` (first match wins), then CLA-737's `miss_attr` |

---

## 8. Promotion criteria

Nothing in this report is promoted. All rules need Blaine's sign-off before touching the placer, prewarm, Dabble slips or live tickets. Dec 27+ results stay sealed for research. Forward shadow rows start on the first slate after sign-off.

| rule | criterion to promote |
|---|---|
| L0a/L0b hard blocks | Already standing orders (G0). Wire L0b as a fail-closed tape check. Promotion = fixture parity plus 7 slates with 0 false BLOCKs on legs that the tape and the schedule both call pregame. |
| L3s injury freshness | Audit-completeness rule: receipts must carry `inj_snapshot_age_s` on 100% of legs for 7 slates. It is not a hit-rate claim. |
| S764-1 steam against | ≥ 300 unique legs over ≥ 100 games and ≥ 3 weekly windows, **with Kalshi-eligible coverage ≥ 50%** of pass legs. Forward d ≤ −3 pp vs the placement ask with game-clustered t ≤ −3.0, and same sign in every window. Brier(ask) on the vetoed set must be worse than on the kept set. |
| L0d early-live | Only relevant if Blaine ever opens live legs: then t ≤ −3.0 forward on ≥ 30 games. Until then, logging only. |
| L2 book move | First make the Odds API sharp history readable (Agent37/DAEX job, GET-only, the approved `odds_hist.db` read-only path, or a CSV export), then the same bar as S764-1. |
| v2.1 ASK_ONLY (CLA-737) | Now needs ≥ 3 slates with one-sided books besides Dec 8, plus CLA-737's existing criteria. |

**Multiple-testing ledger (this brief): 61 cells in 6 families.**

| family | cells | best \|z\| | survives Holm (about 3.35 at 61)? |
|---|---:|---:|---|
| F1 bid provenance | 2 | descriptive | n/a |
| F2 tape phase cells | 8 | 5.4 (sched-to-actual −4.9/0.9, 6 games) | nominal only; clustered SE with 6 games is unreliable |
| F3 tape elapsed, class, sport, date, window | 23 | 2.7 (early −13.0/4.9) | no |
| F4 live totals cushion | 9 | 5.3 (z ≥ 2, n = 8) | no; degenerate SE |
| F5 pregame steam, gap, lead, quote age, injury | 21 | **3.6 (quote age 6 h+, +8.2)** | nominally yes; **explained as tracker-cadence selection, not a rule** (H764-B) |
| F6 overlay on v2.1 pass | 4 | 0.9 | no |

No rule in §6 rests on a cell that clears Holm. The hard rules rest on standing orders plus CLA-641/644/673/715. S764-1 rests on agreement with CLA-640/680.

---

## 9. Red team (Maya)

- **H764-A, Dec 8 dependence.**
  - The one-sided cell is one slate on 6 tickets.
  - The tr steam-against loss (−12.0) includes Dec 8. Re-run S764-1 without Dec 8 once forward rows exist.
  - The live-totals tape cannot see Dec 8 at all.
- **H764-B, tracker cadence selection.** The +8.2 "stale quote" cell probably means the tracker stopped re-quoting stable legs. If this is right, any tracker-age staleness veto would cut winners. Check the tracker's re-quote selection logic (read-only) before anyone builds a tracker-age rule.
- **Tape match rate is 74%,** and NCAAB matched worst. The early-live cell has only 10 games, and its SE (4.9) uses 10 clusters, so treat t ≈ −2.7 as roughly −2.
- **The sched-to-actual window is one slate.** Five of its 6 games are Dec 23 NBA. Its SE (0.9) is not credible with 6 clusters. The rule stands on mechanism (books re-price at tip) and on agreeing with the in-play cell.
- **Steam signal source.** The tracker mid path is Kalshi-only, at 60–137 min cadence (CLA-668). True 5-min steam would be sharper and could shrink or grow S764-1. No Odds API book steam was tested.
- **Ticket overlap.** Every leg test is on unique legs. No ticket-level A/E is claimed. CLA-737 §6 remains the ticket baseline.
- **Injury coverage.** The Day-To-Day cell is 20 legs in 12 games. The L3 rules are hold and freshness rules justified by latency (CLA-114), not by this cell.

## 10. EE² notes

- **Horizontal.** NFL in-play −14.8 (4 games) and NFL kickoff offset −3 min: the same blocks apply. NCAAF and MLB have no placed live legs. They join the shadow at season start or once the Dec 27+ seal lifts.
- **Vertical.** Tape → L0b → audit snapshot → nightly `miss_attr_live` → waterfall. The KPI is the share of excess misses attributed to L-codes, plus the `*_NOT_EVALUATED` rate on Kalshi-eligible legs. That rate is 100% today, and the target is < 10%.
- **Mirror.** Steam with us earns no boost (−0.6), and a late-game live cushion earns no uplift on Brier. The inverse of "block early live" is not "buy late live".
- **Second-order effects.** If makers see us re-quote on steam-against legs, they can widen exactly those books. Log the ask change between the HOLD and the re-quote.
- **Automation.** The tape join and the steam overlay are single inline jq programs (below). They can run nightly on Freebuff or DAEX with no Grok usage.

## 11. Files and programs

All under `research/claude_architect/reports/CLA-764_scripts/`:

| file | contents | executed? |
|---|---|---|
| `tape764.jsonl` | 54,461 compact tape rows (Dec 16–26 files; `e, lg, dk, ab, t, st, per, rem, tot, mh`) | yes |
| `live764.jsonl` | 1,475 unique placed legs from Dec 9 onward joined to tape state at the placement second | yes |
| `q1_tape_phase.json` | §3a/§3b tables | yes |
| `q2_live_totals_state.json` | §3c cushion table plus per-leg rows | yes |
| `q3_pregame_timing_steam.json` | §4 tables | yes |
| `q4_v21_pass_steam_overlay.json` | §4a | yes |

**Programs** (paste inline; `jq -f` is refused in this runner):
- **P1, bid provenance:** `jq -s` over `in737.jsonl`, grouped by window and `round(100·(a_rec − b_rec))`; one-sided = `b_rec < 0.30`, grouped by `d`.
- **P2, tape extract:** `cat capture/<dates>.jsonl | jq -c -R 'fromjson? | select(.schema=="live_state_v1") | {e, lg, dk: ET date of start_utc as %y%b%d, ab: away+home mapped, t: fetched_at epoch, st, per, rem, tot, mh}'`.
- **P3, join:** `cat tape764.jsonl in737.jsonl | jq -n 'reduce inputs …'`, which builds per-game sorted rows, takes the first placement per `ticker+side`, uses `T = tp + 28800`, and keeps the last row with `t ≤ T`. This is the exact program run for `live764.jsonl`.
- **P4, steam:** `placed_asof.jsonl`, pregame (`tip > pt`), unique by `l`, `stm = round(100·((a1+b1) − (a0+b0))/2)`, requiring `b1, b0 > 0`.
- **Cell function** (shared): game-clustered SE `sqrt(Σ_g (Σ_i (r_i − r̄))²) / n`.

The Python port of §6 is unexecuted (python approval is not available here). The jq programs above are the reference implementation for fixture parity.
