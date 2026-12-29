# CLA-626: Live and sharp-market integration of tempo suppression and pace control (NCAAB-04)

**Worker:** Claude Architect, Worker 7 · **Date:** 2026-12-28 PT (05:37–about 06:05) · **Catalog row:** NCAAB-04 "Tempo suppression and pace control" (`research/discovery/niche_micro_stats_catalog.md:89`), extended to the NBA and NHL pace analogues.
**Status:** research and shadow spec only. Nothing here changes live code, tickets or Dabble slips. The Dec 27 hard override (research only) applies.
**Engine:** inline `jq`. `python3` needed approval and was not run, so `CLA-626_scripts/tempo_live_gate.py` is a prototype that has **not been executed**. No SQLite, parquet or `-wal`/`-shm` file was opened. No game dated 2026-12-27 PT or later was used: the live capture stops at the Dec 26 PT file, and the NHL ESPN extract drops Dec 27+ at read time. The Dec 27 holdout stays sealed.

**Relation to earlier tempo briefs.** CLA-162, CLA-252, CLA-347 and CLA-348 tested tempo as a pre-game leg feature. Pace was null on real NBA legs, even with hindsight. Pace adds no same-game dependence, and the close predicts realised possessions better than our feed does. Those briefs did not test three things, and this brief does:
1. Whether the sharp open-to-close move absorbs pace (steam integration).
2. Whether in-game pace-so-far carries forward, judged both without the market and against the in-game Kalshi mid.
3. Whether the NCAAB "suppression" mechanism (the slower team sets the tempo) exists at all.

---

## 0. Answer first

1. **Pace gates nothing and boosts nothing.** No pre-game or in-game pace feature shifts `p`, vetoes a leg or fails closed. Every leg stays anchored to the re-quoted Kalshi mid (`min(model, mid)`).
2. **Pre-game, pace is in the line, and in two of three sports it arrives between the open and the close.**
   - **NBA:** expected pace does not move the line (−0.24 pts per pace unit, t −1.08). It leaves nothing after the close (−1.40, t −1.19). 220 games.
   - **NCAAB:** expected tempo moves the total toward itself, +0.127 pts per possession (t 2.46). That is only 0.17 pts per SD. It leaves nothing after the close (−0.12, t −0.37). 1,426 games.
   - **NHL:** expected shot-attempt pace moves the total +0.026 goals per attempt (t 2.87), which is 0.076 goals per SD. The leftover after the close is +0.068 per attempt (t 0.88), not significant. 113 games.
   - **Integration rule:** re-quote at placement and never price off the open. Placing after the goalie and injury check (about 2:30 PM PT on NHL slates) already captures the move. The NHL move is worth at most about 0.6 pp per SD on NO Over 9.5 and about 1.2 pp on Over 6.5.
3. **"Tempo suppression" is backwards in NCAAB, and the leftover it leaves does not survive testing.**
   - Mismatched-tempo games play *faster* than the mean of the two tempos: +0.27 possessions per possession of mismatch (t 3.18). That shrinks to +0.09 (t 0.96) once the closing total is controlled for.
   - They also finish over the close: +0.57 pts per possession of mismatch (date-clustered t 2.14, with controls for spread, total and tempo). The top tercile finishes +1.79 against −0.54 for the rest.
   - Walk-forward, the mismatch cell barely improves the Brier score for YES Over (close − 15): 0.15349 → 0.15281, t 1.06, 12 of 23 dates better. It does nothing for NO Over (close + 15).
   - On **3,202 real Kalshi NCAAB total legs** it has no consistent sign against the mid. High-mismatch NO Over legs *beat* the mid by +2.2 pp (SE 1.7), which is the wrong way for the mechanism.
   - **Verdict: shadow note only.** NCAAB also stays excluded from live tickets.
4. **In-game pace does not carry forward, and the in-game Kalshi mid already behaves that way.**
   - **NBA, no market (70 games, Dec 10–25):** possessions beyond the close-implied rate do not persist. H1 → H2 r = 0.03 (t 0.22); Q1 → rest r = 0.04.
   - Remaining points follow the close-implied rate × time left. A pace surplus adds −0.02 pts per point (t −0.14), and an efficiency surplus adds +0.02 (t 0.22).
   - **Against the Kalshi in-game total mid (20 games, 3,027 rung rows):** pace slope −0.7 pp per 10 pts (t −0.70); efficiency +0.2 pp (t 0.37).
   - **NHL:** first-period shot attempts → later goals −0.001 per attempt (t −0.08). Against the in-game mid, +2.7 pp per z (t 0.64, 15 games).
   - **There is no live pace rule.** A fast first half is neither a breakout signal for `*PROT` floors nor a reason to fade a NO Over.
5. **What to wire, in shadow only:**
   - the `cla626.tempo_live.leg.v1` row (§4.3);
   - a box-sanity staleness check on the live possession estimate. One stale ESPN box under-counted possessions by 52 and alone produced a spurious Q3 → Q4 correlation of −0.65 (§3.4);
   - a monthly **pace-absorption monitor** (§6.2) that reopens the family only if the open-to-close move stops absorbing pace.

Stakes: this brief proposes no stake changes. Every shadow row carries `stake_delta_usd = 0`.

---

## 1. Prior evidence used (not re-derived)

| Brief | Finding |
|---|---|
| CLA-119 | The as-of KenPom tempo/efficiency twin carries no NCAAB tail-total signal. 56 walk-forward rung × feature tests found nothing beyond chance. Source of the 6,137 real Kalshi NCAAB total legs (`kal_tot2.jsonl`). |
| CLA-162 / CLA-252 | NCAAB suppression split is rejected. No feature predicts the size of the miss against the close. NFL plays-per-game pace is priced (residual r −0.006, 1,585 games); NCAAF is null (158 games). |
| CLA-347 | NBA YES floors by as-of pace third: 90.5 / 89.0 / 88.2% against mids near 89c. Walk-forward pace offset is worse than the mid. NHL NO Over 9.5 is flat by shot-event third (433 games). Shadow leads: pace-mismatch YES floors (z −2.3, 1 of 14 contrasts) and the NBA close-spread under tail. |
| CLA-348 | Same-game NBA player legs are independent against the mid, and removing realised pace changes nothing. Realised pace surprise explains 18% (NBA) and 14% (NCAAB) of the total's miss against the close. |
| CLA-113 / CLA-114 | Steam of 2pp+ passes through about one for one. Kalshi reprices 10–20 min after an ESPN Out stamp. Re-quote; never shift `p` by hand. |
| CLA-075 | In-game Kalshi 90–99c asks are well calibrated. A confident state model was wrong whenever it disagreed with the ask. |
| CLA-612 / CLA-620 | Template for this family. The sharp close absorbs referee crews, and live whistle is null against the in-game mid. Source of the NBA state join and the NHL `j620`/`l620` tables reused here. |

---

## 2. Data and leakage controls

| Input | Rows | Window (PT) | Notes |
|---|---:|---|---|
| `CLA-085_scripts/nba_feat.jsonl` | 220 used (344) | Nov 4 – Dec 25 | DK open `ouo`, close `ou`, final, regulation total, as-of team pace `H/A.pace` (strictly prior games), league pace `lgp`. Both teams have ≥ 8 prior games. |
| `CLA-044_scripts/analysis_2027.jsonl` | 1,426 used (2,757) | Nov 20 – Dec 23 | NCAAB lined D1 games: DK `tot_open`, close `ou`, final, as-of `tempo_h/a`, `lg_pace`, realised `pace40`. Rows where a tempo still equals the league default are dropped. |
| `CLA-119_scripts/kal_tot2.jsonl` | 3,202 legs used | Dec 3 – 23 | Real Kalshi NCAAB total legs: last pre-tip mid 85–97c, side, offset from the close, result. |
| `live_game/capture/2026-12-09..26.jsonl` → `CLA-626_scripts/st626.jsonl` | 15,347 states, 109 games | Dec 9 – 26 | `live_state_v1` NBA rows: `poss_est_total` (FGA + 0.44 FTA − OREB + TOV, both teams), score, `sec_remaining` (**game** seconds), last-play age, score mismatch. |
| `CLA-626_scripts/ck626.jsonl` | 195 checkpoints (169 after the sanity filter) | Dec 10 – 25 | Nearest state within 60 s of end-Q1 / half / end-Q3, joined to the close and the regulation final. |
| `CLA-626_scripts/lq626.jsonl` | 7,470 rung rows, 24 games | Dec 10, 12, 13 | CLA-075 `kq_join.jsonl` NBA TOTAL quotes joined to the state at exactly `t − lag` (no look-ahead). |
| `data/raw/grading/espn_nhl_*.json` → `CLA-626_scripts/nhl_shots626.jsonl` | 317 games | Oct 28 – Dec 26 | Regulation shot attempts (Shot, Missed, Blocked, Goal) with game clock and team. 111.7 attempts/game, 36.9 in P1. |
| `CLA-620_scripts/j620.jsonl`, `gp620.jsonl`, `l620.jsonl` | 251 games; 849 in-game rungs | Oct 28 – Dec 26; Dec 9 – 11 | NHL DK open/close Poisson-implied means `mo`/`mc`, per-period goals, in-game `KXNHLTOTAL` rungs. |

Leakage rules:
- Every pre-game pace feature uses only games on **strictly earlier dates**. The NHL as-of rates are built date by date, with same-day games updated only after all of that day's features were taken.
- Live features use only the state stamped at or before the quote, at `t − lag`.
- Outcomes are final totals. NBA market-free tests use the regulation total, so overtime does not leak in.
- Walk-forward thresholds (tercile cuts and cell rates) are refit each date from earlier dates only.

Definitions used throughout:
- `ppp = 1.1075`: sample points per possession at checkpoints. It is a scale constant only.
- `nx(el) = close / ppp × el / 2880`: close-implied possessions by elapsed second `el`.
- **Pace surplus** `a = (poss − nx) × ppp`, in points.
- **Efficiency surplus** `b = (points − close × el/2880) − a`, in points.
- The two add up to the points surplus the scoreboard shows.

---

## 3. Results

### 3.1 T1: does the sharp total absorb pre-game pace? (steam integration)

| Sport | Feature (as-of) | n | → open | → open-to-close move | → final − close | → final − open |
|---|---|---:|---|---|---|---|
| NBA | mean team pace − league | 220 | — | −0.241 pts/unit (t −1.08) | −1.397 (t −1.19) | −1.638 (t −1.36) |
| NBA | pace mismatch | 220 | — | +0.224 (t 1.22) | −0.154 (t −0.16) | — |
| NCAAB | mean tempo − league (SD 1.35 poss) | 1,426 | — | **+0.127 pts/poss (t 2.46)** | −0.123 (t −0.37) | — |
| NCAAB | tempo mismatch | 1,426 | — | +0.065 (t 1.39) | +0.566 (t 1.89); see §3.2 | — |
| NHL | mean team shot attempts (SD 2.94) | 113 | +0.0106 goals/att (t 1.05) | **+0.0257 (t 2.87)** | +0.0678 (t 0.88) | +0.0934 (t 1.20) |

NHL check: the as-of attempt rate predicts realised attempts one for one (slope 1.03, t 2.72), so the feature is live.

My reading:
- **NBA** pace is fully in the opening number. Nothing moves and nothing is left over; the late-December split agrees (t −1.44, wrong sign for an edge).
- **NCAAB and NHL** openers under-weight pace, and the close corrects most of it. In NHL the open carries only about 30% of the pace effect the close carries (0.0106 of 0.0106 + 0.0257 = 0.0363 goals per attempt); the move adds the other 70%. For NCAAB only the move was measured, so the open's share is unknown. The leftover after the close is positive but not significant, with a 95% interval of about −0.08 to +0.22 goals per attempt.
- In leg terms the absorbed NHL move is 0.076 goals per SD of pace. That is ≤ 0.6 pp per SD on NO Over 9.5 (dP/dμ ≤ 0.082, Poisson upper bound from CLA-620) and about 1.2 pp on Over 6.5. The NCAAB move is 0.17 pts per SD, under 0.2 pp on a 90c tail leg.
- **Integration rule: re-quote at placement. Pace adds nothing on top of a fresh price.** A pace-favoured Over at the open is mildly mispriced, but our objective is the leg's hit rate at the price we pay. Paying the open price on a high-pace NHL NO Over takes a stale quote that has not yet moved against us. That is exactly the staleness check in §5.

### 3.2 T2: the NCAAB "suppression" mechanism, and whether its leftover is real

Does the slower team set the tempo? Regress realised `pace40` minus the mean of the two as-of tempos on the mismatch:
- Raw: **+0.268 possessions per possession of mismatch (t 3.18)**. Mismatched games run *faster* than the average, not slower. The faster team imposes its tempo; nobody suppresses it.
- Controlling for the closing total, spread and tempo level: +0.087 (t 0.96). The close already expects it.

Does mismatch leave a total residual after the close? OLS of final − close with standard errors clustered on 34 dates:

| Regressor | b | t |
|---|---:|---:|
| tempo mismatch (poss) | **+0.574** | **2.14** |
| abs(close spread) | −0.034 | −0.79 |
| close − 145 | +0.049 | 0.67 |
| mean tempo − league | −0.470 | −0.89 |

The mismatch coefficient is +0.50 (t 1.65) on Nov 20 – Dec 7 dates and +0.74 (t 1.77) on Dec 8 – 23 dates.

By mismatch tercile (cuts 1.08 and 2.27 possessions):

| Tercile | Games | Final − close | ≥ close + 15 | ≤ close − 15 | Mean abs spread |
|---|---:|---:|---:|---:|---:|
| Low | 476 | −0.63 | 16.2% | 21.4% | 11.3 |
| Mid | 476 | −0.45 | 16.0% | 19.3% | 9.8 |
| High | 477 | **+1.79** | 19.5% | **14.7%** | 11.0 |

**Walk-forward** (Dec 1 – 23; cut and cell rates refit each date from earlier dates; cell rate shrunk to the pool with weight 20; 931 games, 355 in the high cell, 23 dates):

| Leg | Hit, high cell | Hit, rest | Brier, pool | Brier, cell | Date-clustered t of the gain | Dates better |
|---|---:|---:|---:|---:|---:|---:|
| YES Over (close − 15) | 84.8% | 78.8% | 0.15349 | 0.15281 | 1.06 | 12 / 23 |
| NO Over (close + 15) | 81.7% | 85.2% | 0.13576 | 0.13580 | −0.11 | 11 / 23 |

**Against real Kalshi NCAAB total legs** (last pre-tip mid 85–97c; 3,202 legs, 629 games, Dec 3 – 23; overall 90.3% hit against a 90.6 mid):

| Leg direction | Low mismatch | Mid | High |
|---|---|---|---|
| NO Over, rung above the close | 503 legs: 90.7 vs 90.6 (SE 2.3) | 504: 89.5 vs 90.3 (2.2) | 590: **92.5 vs 90.3** (1.7) |
| YES Over, rung below the close | 477: **86.4 vs 90.5** (2.3) | 500: 90.6 vs 90.7 (2.0) | 628: 91.1 vs 90.9 (1.9) |

Each cell shows hit % against mid %, with the game-clustered SE of the residual in pp.

My reading:
- The mismatch-to-over tilt is real in the raw game table and in both date halves.
- It is weak walk-forward (t 1.06), and the real Kalshi legs do not show it. High-mismatch NO Over legs should under-hit if the tilt were tradeable; they *out*-hit the mid by 2.2 pp. The only cell pointing the predicted way is low-mismatch YES Over (−4.2, SE 2.3), one of six.
- This matches CLA-119 (tempo mismatch null on tail totals) and CLA-162 (no feature predicts the size of the miss).
- **Verdict: no NCAAB tempo rule.** It is logged as a shadow note, not a lead. NCAAB legs stay off live tickets by standing order whatever this shows.

### 3.3 T3a: does in-game NBA pace carry forward? (no market)

Checkpoints are end-Q1, half and end-Q3, each taken from the state within 60 s of the boundary. Box-sanity filter: points per possession at the state 0.85–1.35, |pace surplus| ≤ 22 pts, no score mismatch. 169 rows on 70 games are kept.

**Pace persistence** (possessions above the close-implied rate so far → above-rate possessions in the rest of regulation):

| From → to | Games | r | t |
|---|---:|---:|---:|
| Q1 → Q2–Q4 | 50 | +0.039 | 0.27 |
| H1 → H2 | 61 | +0.029 | 0.22 |
| Q1–Q3 → Q4 | 49 | −0.186 | −1.30 |

**Remaining regulation points beyond the close-implied rate** (OLS on the pace and efficiency surpluses, game-clustered SE):

| Sample | Rows / games | Pace surplus b (t) | Efficiency surplus b (t) |
|---|---:|---|---|
| Pooled | 169 / 70 | −0.022 (−0.14) | +0.023 (0.22) |
| End Q1 | 53 | −0.460 (−0.96) | +0.206 (0.63) |
| Half | 64 | +0.325 (1.30) | +0.077 (0.42) |
| End Q3 | 52 | −0.154 (−1.26) | −0.043 (−0.59) |
| Dec 10 – 17 | 116 / 45 | −0.151 (−0.92) | +0.135 (1.05) |
| Dec 18 – 25 | 53 / 25 | +0.566 (1.61) | −0.281 (−2.18) |

My reading:
- Relative to the pace the close already implies, **neither a fast start nor hot shooting carries into the rest of the game.** Remaining points track the close rate × time left. The best single forecast of the second half is the pregame close, scaled.
- The signs flip between checkpoints and between date halves. This is noise around zero, not a hidden effect.
- **Live player floors:** a player's second-half opportunity is not lifted by a fast first half. Project remaining counts at pregame per-minute rates × remaining minutes, never at first-half pace.

### 3.4 Staleness artifact found on the way (pre-bet audit)

Without the box-sanity filter, the Q3 → Q4 persistence was **r −0.65 (t −6.3)**, and the market-free Q3 pace slope was −0.44 (t −2.85). Both came from one ESPN box (event 401910130): its Q3 possession estimate was 52 short of the close-implied rate, followed by a 93-possession "fourth quarter".
- Possession estimates come from the box. The box can lag the play-by-play while score and clock stay current.
- **Any live pace or possession feature must pass the sanity check before use.** The check is points per possession 0.85–1.35 and possessions within 22 points-equivalent of the close-implied rate. Otherwise it produces confident, wrong signals.
- Eleven of 70 halftime states also showed a last-play age over 120 s. That is normal at intermission and must not be read as staleness at a period break.

### 3.5 T3b: in-game NBA pace against the Kalshi total mid

`lq626.jsonl`: 3,027 rung rows with a mid of 3–97c, Q2–Q4, `sec_remaining` 120–2,280, box-sane; 20 games on Dec 10, 12 and 13. The residual is outcome − mid.

| Feature | Rows | Games | Slope | t (game-clustered) |
|---|---:|---:|---:|---:|
| Pace surplus, per 10 pts | 3,027 | 20 | −0.7 pp | −0.70 |
| Efficiency surplus, per 10 pts | 3,027 | 20 | +0.2 pp | 0.37 |
| Pace, Q2 / Q3 / Q4 | 1,532 / 833 / 377 | 20 / 15 / 14 | −1.0 / −0.4 / −1.1 pp | −0.97 / −0.43 / −0.94 |

First observation of each 85–97c side leg. "With" means the pace surplus points the naive way for the leg: a fast pace for YES Over, a slow pace for NO Over.

| Bucket | Legs | Games | Hit % | Mid % | Ask % | Brier at mid | Game-clustered SE (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pace with (≥ +5 pts) | 53 | 9 | 84.9 | 89.9 | 90.8 | 0.1323 | 9.9 |
| Neutral | 306 | 19 | 92.5 | 91.1 | 92.0 | 0.0685 | 2.6 |
| Pace against (≤ −5 pts) | 36 | 8 | 100.0 | 89.1 | 89.9 | 0.0130 | 4.5 |
| Efficiency with (≥ +8) | 89 | 12 | 96.6 | 90.6 | 91.4 | 0.0352 | 2.5 |
| Efficiency against (≤ −8) | 24 | 7 | 75.0 | 89.0 | 90.7 | 0.2152 | 23 |
| **All** | **395** | **20** | **92.2** | **90.8** | 91.7 | **0.0720** | 2.5 |

My reading:
- **The in-game mid is calibrated with respect to pace and efficiency.** The pooled slopes are inside one SE.
- The "pace with" bucket's −5 pp is −0.5 SE after clustering, and two games carry most of it (events 401937110 and 401937112).
- The efficiency buckets point the opposite way to pace, as expected from noise across 7–12 games.
- The market-free result in §3.3 says a tighter test could not find a usable edge: the mechanism itself is about zero.

### 3.6 T3c: NHL in-game shot pace

- **No market (251 games):** P1 shot attempts → P2+P3 goals beyond 0.673 × the close mean: −0.0014 goals per attempt (t −0.08). P1 goals: +0.111 (t 1.29). Attempt persistence P1 → P2+P3: r 0.094 (t 1.48).
  - Shot pace carries a little, but it does not turn into goals beyond the close.
- **Against the in-game `KXNHLTOTAL` mid** (849 rungs, 15 games, Dec 9–11): +2.7 pp per z of attempts so far (SE 4.3, t 0.64). Here `z = (attempts − 111.67·el/3600)/sqrt(·)`.
  - First-observation 85–97c legs: 108 legs at 94.4% against a 91.0 mid.
  - "Pace with" (z ≥ 1): 22 legs, 100% against 90.0.
  - "Pace against": 14 legs, 85.7% against 92.8 (SE 9.1).
  - The sign is the reverse of NBA's, which again points to noise.

**There is no NHL live pace rule.**

### 3.7 Timing, steam and injury news

| Check | Result | Rule |
|---|---|---|
| Pace in the open vs the close | NBA: in the open. NHL: about 70% of the close's pace effect is added between open and close. NCAAB: a significant move toward tempo, share unmeasured (§3.1). | Price only off a fresh quote. |
| Odds API 5M intraday path | Not readable here for NBA/NHL/NCAAB, so the intraday timing of the pace move is untested. CLA-594 holds NFL paths only. | Use the 5M snapshot ≤ 10 min old. Treat the earliest snapshot of the day as the "open" reference. |
| NHL goalie wait | The pace-absorbing move is in the close. Placement after the ~2:30 PM PT goalie and injury check already sits near the close. | No extra wait for pace. |
| Injury news × tempo | Untested here. Pace is a slow team-level rate. Injury effects act through minutes and usage and pass through the price one for one (CLA-113/114, CLA-607). | `HOLD_REQUOTE` while a material Out is under 20 min old. Never adjust pace by hand for an absence. |
| Live state | The box possession estimate can be stale while score and clock are current (§3.4). The state must be ≤ 120 s old outside intermissions, with no score mismatch. | `LIVE_STALE` tag; the pace feature is not used. |

### 3.8 Impact by leg family

| Leg family | Pre-game pace | Pace + steam | Live pace | Action |
|---|---|---|---|---|
| Protected star floors (`*PROT` YES) | Null by pace third (CLA-347: 90.5 / 89.0 / 88.2% against about 89c mids). The pace-mismatch lead is z −2.3, 1 of 14 looks. | NBA pace not moved by the market; already in the open. | Pace does not persist (r 0.03); no player-opportunity lift. | None. `*PROT` stays mandatory on every YES prop; Protected Picks stay on; the 96c+ `*PROT` floor (CLA-276/296) is unchanged. |
| Right-tail breakouts (YES ceilings, Dabble) | Null (CLA-347) | — | A fast first half is not a breakout signal (§3.3). | None |
| Independent extreme tail-total boosters (NHL NO Over 9.5, NBA YES Over − 25 / NO Over + 25) | NHL flat by event third (CLA-347). NBA overtime is the possession tail (CLA-347/348). | NHL pace absorbed open → close (t 2.87); leftover t 0.88. | Null (NHL t 0.64; NBA t −0.70). | Re-quote, never veto. If a booster game is capped or removed, **switch game, never a tighter rung**. |
| Spreads | No directional pace mechanism (pace is not team-signed on the margin) | — | — | None |
| Dabble 16-leg accuracy | Null on Dabble NBA legs (CLA-162) | — | — | Last tie-break only, between candidates whose mids are within 1c. Never a reason to drop a leg. Slips stay exactly 16 legs, finalised after the NHL goalie check. |
| Combo multiplier efficiency | No supply cut | — | — | Pace data must not change leg count or rung. |
| Pre-bet audit | Feed staleness (as-of rates) | 5M snapshot age | Box possession sanity, state age | Flags in §5. |
| Post-mortem | Realised pace shock explains 18% (NBA) / 14% (NCAAB) of the total's miss against the close (CLA-348) | — | Realised pace surplus | Tags `pace_short` / `pace_long` / `ot_tail` for attribution only. |

NFL, NCAAF and MLB:
- NFL plays-per-game pace is priced (CLA-162, 1,585 games). NCAAF is null (158 games). MLB run totals have no possession clock, so "pace" has no scoring mechanism.
- No in-game Kalshi NFL, NCAAF or MLB total tape is in the readable join (CLA-075 has NBA and NHL only), so their live pace integration is untested.
- The order of checks below applies to them unchanged, with no pace term.

---

## 4. Integration spec

### 4.1 Order of checks before placement

The pseudocode is reference logic; `tempo_live_gate.py` implements it but has not been executed. Only steps 2–3 can change what is placed, and they act through a re-quote, never a hand shift of `p`.

```
for leg in candidate_pool:                        # pregame unless Blaine approves in-game legs
    # 1. Price anchor (standing rule)
    p = min(model_p, kalshi_mid); flag WIDE if ask - bid > 5c                # CLA-125
    # 2. Injury / goalie news (dominant)
    if material_out_or_goalie_change_age_min < 20:  action = HOLD_REQUOTE    # CLA-114
    # 3. Sharp steam (Odds API 5M)
    if steam_snapshot_age_min > 10: re-pull; steam_fresh = false
    elif 100*(p_open - p_now) >= 2:  action = REQUOTE                        # take the new mid
    # 3b. Pace-aware staleness (this brief): the open under-weights pace in NHL/NCAAB
    if sport in (NHL, NCAAB) and abs(pace_exp_z) >= 1 and quote_is_pre_steam: action = REQUOTE
    # 4. Pace tags (never shift p, never veto, never fail closed)
    tag(pace_bucket, pace_direction, mismatch_bucket)
    # 5. Live state (only for Blaine-approved in-game legs)
    if in_play:
        if state_age_s > 120 and not intermission or score_mismatch or not box_sane: tag LIVE_STALE
        else: tag live_pace_surplus bucket and live_eff_surplus bucket
    # 6. Write the shadow row. Ticket rules unchanged: Protected Picks on; *PROT on every YES prop;
    #    switch player/game rather than a tighter rung when a safer rung is capped; NCAAB off live tickets.
```

### 4.2 Exact feature definitions

| Field | Definition |
|---|---|
| `pace_exp` | NBA: (H.pace + A.pace)/2 − league pace, from strictly earlier games, both teams with ≥ 8 games. NCAAB: (tempo_h + tempo_a)/2 − lg_pace, from strictly earlier games; MISSING while either equals the league default. NHL: mean of the two teams' as-of regulation shot attempts per game (Shot + Missed + Blocked + Goal, both sides of each game), ≥ 8 earlier games each. |
| `pace_exp_z` | `pace_exp` / its as-of SD across the current season's games (sample values: NCAAB 1.35 poss, NHL 2.94 attempts). |
| `pace_bucket` | FAST if z ≥ 1, SLOW if z ≤ −1, else MID. MISSING / STALE per §5. |
| `mismatch` | abs(team A as-of pace − team B as-of pace). Bucket HIGH at or above the as-of 2/3 quantile (NCAAB sample cut 2.27 poss). |
| `pace_direction` | FAST is tailwind for YES game/team Overs and headwind for NO Over tails; SLOW the reverse; spreads `n/a`. |
| `steam_pp_against` | 100 × (p_open − p_now) for the leg's side at its rung. A line change is converted through the implied mean (NBA/NCAAB normal, NHL Poisson; CLA-113 trap). |
| `steam_fresh` | 5M snapshot ≤ 10 min old, and the comparison does not cross the start time. |
| `quote_is_pre_steam` | The Kalshi quote being priced is older than the latest 5M snapshot that moved the total by ≥ 0.5 pts (NBA/NCAAB) or ≥ 0.05 goals (NHL), or it was taken before 2 h pre-start. |
| `live_el` | Regulation game seconds elapsed: NBA 2880 − `sec_remaining` (game seconds); NHL from period and clock (the ESPN NHL clock counts up). |
| `live_poss_exp` | NBA: close / 1.1075 × el / 2880. NHL attempts: 111.67 × el / 3600 (refit monthly). |
| `live_pace_surplus` | NBA: (`poss_est_total` − `live_poss_exp`) × 1.1075, in points. NHL: z = (attempts − exp)/sqrt(exp). |
| `live_eff_surplus` | NBA: (points − close × el/2880) − `live_pace_surplus`. |
| `box_sane` | NBA: 0.85 ≤ points / `poss_est_total` ≤ 1.35, and abs(`live_pace_surplus`) ≤ 22. |
| `live_tag` | PREGAME; LIVE_STALE (state age > 120 s outside intermission, score mismatch, or not `box_sane`); LIVE_PACE_FAST (≥ +5 pts / z ≥ 1); LIVE_PACE_SLOW (≤ −5 / z ≤ −1); LIVE_NEUTRAL. |

### 4.3 Shadow output schema `cla626.tempo_live.leg.v1` (one JSONL row per leg evaluation)

```
{schema, leg_id, ticker, side: yes|no, sport: NBA|NHL|NCAAB|NFL|NCAAF|MLB,
 market: TOTAL|TEAMTOTAL|SPREAD|PLAYER_PROP, leg_class: prot_floor|tail_total|team_total|spread|ceiling|dabble,
 ts_utc, kalshi_mid, kalshi_ask, kalshi_bid, p_leg, p_shift: 0.0, stake_delta_usd: 0.0,
 pace_exp, pace_exp_z, pace_bucket: FAST|MID|SLOW|MISSING|STALE, mismatch, mismatch_bucket: HIGH|REST|MISSING,
 pace_direction: tailwind|headwind|neutral|n/a, feed_asof_date,
 steam_pp_against, steam_fresh: bool, quote_is_pre_steam: bool, open_to_now_move,
 live_el, live_pace_surplus, live_eff_surplus, box_sane: bool|null,
 live_tag: PREGAME|LIVE_NEUTRAL|LIVE_PACE_FAST|LIVE_PACE_SLOW|LIVE_STALE,
 action: SHADOW_TAG_ONLY|REQUOTE|HOLD_REQUOTE, reasons: [str],
 # appended at grading:
 outcome: 0|1|null, realised_pace_dev, ot: bool|null, miss_cause: pace_short|pace_long|ot_tail|other|null}
```

Suggested path: `research/claude_architect/reports/CLA-626_scripts/shadow/<slate>.jsonl`. It would be written by a research worker from pool files only (no orders, no RFQs).

`miss_cause` (attribution only):
- `ot_tail`: a NO Over game total missed in an overtime game.
- `pace_long`: a NO Over leg missed and realised possessions (or attempts) exceeded the close-implied count by ≥ 1 SD (NBA about 5.6 possessions per half; NHL about 10 attempts).
- `pace_short`: a YES Over leg missed and realised possessions or attempts fell ≥ 1 SD short.

---

## 5. Staleness checks (pre-bet audit)

1. **As-of pace feed.**
   - STALE if the feed is dated on or after the slate, or more than 3 days before it.
   - MISSING while a team's rate still equals the league default (early-season NCAAB) or it has fewer than 8 games.
2. **Open vs current.** Never price a NHL or NCAAB total off the ESPN or Odds API open: in NHL about 70% of the pace effect arrives after it, and NCAAB moves toward tempo too (§3.1). The day's first 5M snapshot is the move reference; the current mid is the price.
3. **5M snapshot age** ≤ 10 min inside T−90 min, and never compared across the start time.
4. **Live box sanity.** `box_sane` must pass. One stale box created a t −6.3 artifact (§3.4).
5. **Live state age.** ≤ 120 s outside intermissions. The quote is joined to the state at `t − lag`, never to the nearest state after the quote.
6. **Score mismatch.** Scoreboard vs play-by-play mismatch → LIVE_STALE (7 of 60 end-Q3 states in the sample).

---

## 6. Promotion criteria and forward monitor

### 6.1 For any pace leg rule

A rule may leave shadow only if **all** of these hold:
1. It is registered in the multiple-testing ledger before its forward window opens. This brief adds **about 72 looks** to the tempo/pace family, which now stands at roughly 250+ looks across CLA-119, 162, 163, 164, 252, 253, 254, 347, 348 and 626.
2. It is forward-tested on data opened only after Blaine approves: ≥ 30 games and ≥ 150 first-observation legs. It must beat the **Kalshi mid** (not the ask) on Brier at **forward t ≥ 3.0**, with game-clustered SE.
3. The effect is ≥ 1.0 pp of hit rate at the leg's price band, with the same sign in every chronological fold and on real Kalshi legs (not only on the DK game table).
4. It uses only pre-start data, or live data that passes §5.
5. Blaine sees it and says yes.

**Current status:** no candidate meets 2 or 3. The NCAAB mismatch tilt fails 2 (walk-forward t 1.06) and 3 (wrong sign on real Kalshi NO Over legs), and NCAAB is excluded from live tickets anyway.

### 6.2 Pace-absorption monitor (EE² second-order and self-compounding axes; zero Grok)

The family could become useful only if the market **stops** absorbing pace. Register a monthly monitor:
- **M626-ABSORB:** NHL and NCAAB slope of the DK open → close move on `pace_exp`, alongside the slope of `pace_exp` on realised pace.
- **Healthy (no action):** the open + move covers ≥ 70% of the realised-pace mechanism, and final − close on `pace_exp` has |t| < 2.
- **Re-open trigger:** across ≥ 150 games, final − close on `pace_exp` reaches t ≥ 2.5 with the same sign in both halves. Only then would a pre-bet pace rule have leftover to capture, and it would still need §6.1.
- **M626-LIVE:** after each month with ≥ 20 tape games, the in-game residual slope on `live_pace_surplus`. Re-open if |t| ≥ 2.5 in two consecutive months.

Inputs:
- ESPN grading summaries;
- `live_game/capture` states;
- the CLA-075-style quote join;
- the jq programs in `CLA-626_scripts/README.md`.

It needs no database and no credentials.

---

## 7. Verdict, limits and family status

- **Pre-game + steam:** NBA pace is in the open. In NCAAB and NHL the close absorbs pace (t 2.46 and 2.87), and the leftover is null (t −0.37 and 0.88). The NCAAB "suppression" mechanism runs the other way: the fast team imposes its tempo. The total tilt it leaves fails walk-forward and on real Kalshi legs.
- **Live:** NBA and NHL pace-so-far do not carry beyond the close-implied rate. They are null against the in-game Kalshi mid (t −0.70 and 0.64).
- **Gate or boost:** none. Re-quote is the whole integration.
- **Queue guidance:** queue no further tempo/pace briefs in any core sport. The exceptions are:
  - an M626 re-open trigger;
  - a readable in-game NCAAB Kalshi tape, with the NCAAB exclusion lifted by Blaine;
  - an Odds API 5M intraday path for NHL/NCAAB totals, which would only refine the timing of the re-quote, not add an edge.
- **Limits:**
  - The live NBA tape is 20 games on 3 dates, and the NHL tape 15 games on 3 dates. Those results mean "no evidence", backed by a market-free mechanism that is itself about zero.
  - The NHL pre-game test has 113 games, because 8+ prior games per team are needed in a season that starts on Oct 28 in the extract.
  - The ESPN open has no timestamp.
  - NBA possessions are a box estimate.
  - Injury × tempo and NFL/NCAAF/MLB live were not tested (§3.7, §3.8).

Files in `CLA-626_scripts/`:
- `results.json`: every number above.
- `README.md`: programs, definitions and traps.
- `st626.jsonl`, `ck626.jsonl`, `half626.json`, `hj626.json`, `lq626.jsonl`, `nhl_shots626.jsonl`, `res_mf_nba.json`, `res_live_nba.json`, `res_nhl.json`, `res_live_nhl.json`.
- `tempo_live_gate.py`: prototype, not executed.
