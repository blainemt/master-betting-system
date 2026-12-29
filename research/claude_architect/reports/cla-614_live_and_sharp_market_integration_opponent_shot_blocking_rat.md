# CLA-614: Live and sharp-market integration of opponent shot-blocking rate (catalog NHL-02)

Claude Architect, worker 3. Built 2026-12-28 PT. Research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no git commit or push. No SQLite database was opened. No outcome dated 2026-12-27 or later was read: the Dec 27 rows in the tracker quote paths were dropped before any join to results. Personas: Devon built the tests, Maya red-teamed them (section 8) and Sora ran the open angle (section 9).

Scripts, extracts and result files: `research/claude_architect/reports/CLA-614_scripts/` (README has every program as run). Quantitative work used inline `jq` only, because `python3` is refused in this runner. The Python prototype `cla614_block_live_gate.py` was **never executed**.

---

## 0. Verdict

This is the seventh brief on NHL-02. The six before it were CLA-150, 240, 335, 429, 520 and 521. Those briefs found that, as a pre-game leg selector, the topic is null at 85c+ and 90c+ in every core sport. CLA-429 already recommended retiring it from leg selection. This brief asked a different question: does the topic become useful once it is combined with live in-game state, pre-game steam and injury or lineup news?

It does not. **There are 0 promotions, 0 live gates and 0 live boosts.** In detail:

1. **Live NHL state (section 3.1).**
   - On 1,191 team-games, high block share in periods 1–2 goes with *more* period-3 shot attempts, not fewer. Within P1–P2 attempt terciles the excess is +0.7 to +2.8 attempts.
   - Within the same game, the block share itself carries over to period 3 at only about 0.1 of the P1–P2 gap.
   - The score at the second intermission explains this. On 65 tape-joined games, trailing teams had a P1–P2 block share of 0.263 against 0.236 for leading teams. Among trailing teams, high and low block share gave the same P3 attempts (21.3 vs 21.4) and the same P3 goals (0.88 vs 0.91).
   - So realised blocks are a symptom of score state. A live re-price that already uses score and time gains nothing from them.
2. **Pre-game steam, NHL (section 3.2).**
   - Sample: 2,261 Kalshi `KXNHLPTS` legs, Dec 3–26. Over the last 6 hours, 92% of them move less than 2c.
   - Mean move is −0.2c in every block tercile, so books and makers do not trade the block index.
   - Points NO at 85c+ minus the late mid: high-block defences +1.0 ± 1.6 pp, low-block −0.8 ± 2.0 pp. The gap is +1.8 ± 2.6, which is null.
   - Steam × block cells hold only 4–23 legs each.
3. **Lineup news, NHL (section 3.3).**
   - A team dressing without one of its two top shot-blockers, after he played its previous game, happened in 57 of 880 team-games.
   - The team still blocked its expected number of shots: realised minus as-of expectation was +0.15 ± 0.62, and the rate was 0.247 against 0.244 otherwise. Opposing shooters got the same shots on goal (27.4 vs 27.6) and fewer goals (3.00 vs 3.22).
   - Blocking is a team-system trait, and the replacement absorbs the role. No news gate is warranted.
4. **NBA lead F521-1 under steam and live state (sections 3.4–3.5).** F521-1 (from CLA-521) is: assists NO legs at a mid of 0.90+ against low-block opponents under-hit.
   - Reproduced: 88.9% hit on 162 low-block legs, residual −5.0 ± 2.1; 98.1% on 161 high-block legs, +4.2 ± 1.0.
   - Kalshi quotes do **not** move toward it before tip. The move is +0.3c in each tercile, and the gap against the late mid is still 9.2 ± 2.5 pp.
   - At halftime it **vanishes**. Re-pricing by Poisson on the remaining mean, legs still at p_live ≥ 0.90 show low −0.6 ± 1.1 against high +0.5 ± 1.0. The gap is 1.1 ± 1.5, which is null.
   - The effect sits in first-half assists against low-block opponents: +0.21 ± 0.09 per player-game in H1 against −0.02 ± 0.07 in H2. Once H1 has been observed, the tercile adds nothing.
   - F521-1 is therefore a pre-game-only annotation. It must not feed any live or halftime gate.
5. **Side lead S614-1, not about blocks (section 3.2).**
   - On 47 NHL points legs whose mid *rose* 2c or more in the last 6 hours, the leg beat even the late mid by +10.9 ± 5.0 pp (z 2.2). Against the early mid the residual was +18.6 ± 5.7.
   - Down-moves (n 140) were noise: +3.1 ± 3.1 against the late mid and −0.1 ± 3.3 against the early mid.
   - It is logged as a forward-test lead only. It is one look among about 55, so it does not survive a multiple-testing correction.

What to do:
- Keep NHL-02 retired from selection, gating and boosting in every live and pre-game path.
- Keep F521-1 as a pre-game Dabble ordering annotation in shadow, dropped at halftime.
- Run the shadow schema in section 6 only as a post-mortem logger. It costs zero Odds API credits, because no block field needs a new fetch.

---

## 1. Scope, data and leakage control

| Input | Rows used | Window | Notes |
|---|---:|---|---|
| `CLA-150_scripts/tg150.jsonl` | 600 games, 1,200 team sides | Sep 29 – Dec 22 | Per shooting side: SOG `s`, misses `m`, opponent blocks `b`, by strength; `p12_*` = periods 1–2. P3+OT = full − p12 |
| `research/live_game/capture/2026-12-09 … 12-23.jsonl` (NHL rows) | 79 games, 65 with a clean P2-end score | Dec 9 – Dec 23 | `live_state_v1`: score, period, clock, play age, sb-vs-pbp mismatch. **No shot or block fields** |
| `research/forward_tracker/log.jsonl` (NHL rows) | 2,624 legs → `nhl_mv614.jsonl` | Dec 3 – Dec 27 quotes | First quote inside T−6h (`me`), last pre-tip quote (`ml`). Dec 27 legs never joined to any result |
| `CLA-240_scripts/kl240.jsonl` | 2,261 joined graded legs | Dec 3 – Dec 26 | Result `w`, as-of block index `idx` (K 1200), shots-allowed `sfa` |
| `CLA-240_scripts/stage_a_games.jsonl` | 600 games, every dressed skater | to Dec 22 | Per skater blocks made `bm`; source for the top-blocker absence table |
| `CLA-521_scripts/nba_legs521b.jsonl` | 1,362 assists NO legs | Dec 3 – Dec 25 | As-of opponent blocks per opponent 2PA `odbr`; CLA-521 tercile cuts 0.09567 / 0.10540 |
| `CLA-610_scripts/mv610.jsonl`, `lv.jsonl` | 1,362 joined | Dec 3 – Dec 25 | NBA pre-tip quote path; halftime split `h1`, `h2`, model mean |

Leakage control:
- Every feature is as-of: the block index is built from strictly prior dates (CLA-240 stage B), and top-blocker ranks come from strictly prior games.
- Live features use only P1–P2 counts and the intermission score.
- Quotes are taken before tip. Tercile cuts for NBA come from CLA-521 and were fixed before this brief.
- The NHL tercile cuts (0.978 / 1.022) are full-panel quantiles of the as-of index. That only sorts legs and fits nothing, but it is flagged in section 8.
- The Dec 27+ holdout stays sealed.

Clustering: NHL standard errors cluster by date, NBA by game.

---

## 2. Feature definitions (exact)

| Name | Definition | Available |
|---|---|---|
| `blk_idx` | `((bk + K·b_lg)/(af + K))/b_lg`, K = 1200, using strictly prior-date opponent blocks `bk` and attempts faced `af` for the defence; `b_lg` = league rate from the same prior state (CLA-240) | Pre-game, refreshed after each night's finals |
| `bs12` | P1–P2 opponent blocks / (P1–P2 SOG + misses + opponent blocks) for one shooting side | Second intermission |
| `lead2` | Shooting side's goal margin at the start of P3 (first `status == in` snap with `period == 3`, accepted only if equal to the last P2 snap) | Second intermission |
| `fout` | As-of top-2 skaters of the defence by blocks per game (≥ 10 games for the team and the player) who dressed in the team's previous game and are absent today | Lineup lock (warm-ups, about T−20 min) |
| `mv` | `ml − me`: late pre-tip mid minus first mid inside T−6h; buckets up ≥ +2c, down ≤ −2c, flat otherwise | Continuous pre-game |
| `odbr` | NBA opponent blocks per opponent two-point attempt, as-of (CLA-521) | Pre-game |
| `p_live` | NBA assists NO at halftime: `P(H2 assists < thr − h1)` with Poisson mean `mean × 0.4805` (CLA-610 second-half share for assists) | Halftime |

---

## 3. Results

### 3.1 Live NHL: does realised P1–P2 blocking change period 3?

**Mechanism on 1,191 team-games** (`res_l1_mech.json`; sides with at least 20 P1–P2 attempts). The block-share terciles are formed inside P1–P2 attempt terciles so that pace is held fixed.

| P1–P2 attempts tercile | bs12 tercile | n | bs12 | P3 attempts | P3 SOG | P3 block share | P3 SOG / attempts |
|---|---|---:|---:|---:|---:|---:|---:|
| low | low | 125 | 0.154 | 17.71 ± 0.52 | 8.81 ± 0.32 | 0.250 | 0.497 |
| low | high | 137 | 0.321 | 19.23 ± 0.53 | 9.20 ± 0.28 | 0.260 | 0.479 |
| middle | low | 122 | 0.166 | 17.73 ± 0.56 | 8.85 ± 0.30 | 0.244 | 0.499 |
| middle | high | 126 | 0.333 | 20.52 ± 0.48 | 10.14 ± 0.28 | 0.252 | 0.494 |
| high | low | 140 | 0.174 | 18.26 ± 0.56 | 9.28 ± 0.31 | 0.233 | 0.508 |
| high | high | 146 | 0.326 | 18.95 ± 0.49 | 9.03 ± 0.25 | 0.257 | 0.477 |

The middle terciles are in the saved file and lie between these rows.

What the table shows:
- P1–P2 block share differs by about 16 pp between the low and high terciles. In P3 the gap is only 1.0, 0.8 and 2.4 pp, so in-game persistence is about 0.1.
- High-share sides take *more* P3 attempts and about the same shots on goal.
- Conversion falls by 0.5–3 pp, the same direction as CLA-520's "blocked share" component. But because high-share sides take more attempts, they end up with the same SOG volume.

**Score state on the 65 tape-joined games** (`res_l1_goals.json`; 130 sides, P3 regulation goals from the live tape):

| State at P2 end | n | bs12 | P3 attempts | P3 goals |
|---|---:|---:|---:|---:|
| leading | 55 | 0.236 ± 0.005 | 15.5 ± 0.5 | 1.09 ± 0.13 |
| tied | 20 | 0.228 ± 0.020 | 19.6 ± 0.6 | 0.90 ± 0.20 |
| trailing | 55 | 0.263 ± 0.012 | 21.3 ± 0.6 | 0.89 ± 0.08 |

The same games split by block share within each score state (high means bs12 ≥ 0.24):

| Cell | n | P3 attempts | P3 goals |
|---|---:|---:|---:|
| trailing, low bs12 | 22 | 21.4 ± 1.5 | 0.91 ± 0.13 |
| trailing, high bs12 | 33 | 21.3 ± 1.0 | 0.88 ± 0.13 |
| leading, low bs12 | 28 | 14.9 ± 0.6 | 1.25 ± 0.14 |
| leading, high bs12 | 27 | 16.2 ± 1.2 | 0.93 ± 0.22 |
| tied (low / high) | 12 / 8 | 20.0 / 18.9 | 0.75 / 1.13 |

Reading:
- Trailing teams shoot more, and their attempts get blocked more often (score effects). Inside the trailing state, block share predicts nothing about P3.
- The leading-state difference (1.25 vs 0.93 goals) has a z of about 1.2 on 55 sides and changes sign in the tied state.
- **A live NHL re-price should use score, time and strength. Realised blocks add nothing.** The sample of goal outcomes is small (65 games), so this is a "no evidence of value" result, backed by the 1,191-side shots mechanism. It is not a tight null on goals.

### 3.2 Pre-game steam, NHL points legs

`res_t2_steam.json`: 2,261 graded `KXNHLPTS` legs, Dec 3–26, with a quote inside T−6h. 277 of them are from Dec 26. Median last quote 78 minutes before tip; median 4 quotes per leg. Cuts on `blk_idx`: 0.978 / 1.022.

| Block tercile | n | Mean move (c) | Up ≥ 2c | Down ≤ −2c |
|---|---:|---:|---:|---:|
| low | 747 | −0.2 ± 0.1 | 15 | 45 |
| middle | 760 | −0.1 ± 0.2 | 20 | 56 |
| high | 754 | −0.2 ± 0.0 | 12 | 39 |

Points NO legs at a late mid ≥ 0.85, residual = hit − mid, in pp:

| Block tercile | n | vs late mid | vs early mid |
|---|---:|---:|---:|
| low | 343 | −0.8 ± 2.0 | −0.8 ± 2.0 |
| middle | 348 | +1.5 ± 2.1 | +1.8 ± 2.4 |
| high | 330 | +1.0 ± 1.6 | +1.0 ± 1.6 |

What the steam data shows:
- The market neither trades the block index nor leaves a gap at 85c+. The high-minus-low gap is +1.8 ± 2.6 pp, the same faded lean as CLA-150's +5.7, CLA-335's +1.9 and CLA-429's +5.9 (with walk-forward null).
- Steam × block cells (`cells_no85`) hold 4–23 legs and are not interpretable.

**Pass-through, all sides** (side lead S614-1, not about blocks):

| Move | n | Mean move (c) | Residual vs late mid | Residual vs early mid |
|---|---:|---:|---:|---:|
| down ≤ −2c | 140 | −3.2 ± 0.3 | +3.1 ± 3.1 | −0.1 ± 3.3 |
| up ≥ +2c | 47 | +7.7 ± 3.0 | +10.9 ± 5.0 | +18.6 ± 5.7 |

Reading:
- NHL points down-moves look like noise or maker inventory: the early mid was already right.
- Up-moves under-react (z 2.2). This is the opposite of CLA-113's one-for-one pass-through on NBA. It is one look of about 55, n is 47, and it is clustered on few dates.
- Forward test only: S614-1 needs at least 150 up-moves at a forward t ≥ 3.0.

### 3.3 Lineup news: the opponent's top shot-blocker is scratched

`res_t3_news.json`, `nhl_blkout614.jsonl`. The panel is 880 defence team-games where the team had at least 10 games and two qualified top blockers. Fresh absences of a top-2 blocker: 57 (0 with both missing).

| Defence state | n | Realised blocks | As-of expectation | Realised − expected | Block rate | Shooter SOG | Shooter goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| top blocker dressed | 823 | 13.48 ± 0.13 | 13.98 | −0.50 ± 0.14 | 0.244 | 27.55 ± 0.17 | 3.22 ± 0.06 |
| top blocker freshly out | 57 | 13.81 ± 0.63 | 13.65 | +0.15 ± 0.62 | 0.247 | 27.39 ± 0.67 | 3.00 ± 0.18 |

The top-2 blockers make about 3.5 blocks per game together, roughly 26% of the team's total. Even so, the team's total does not fall when one of them sits. Blocking belongs to the defensive system and to score effects, not to one player.

Kalshi points legs facing these defences (date-clustered):

| Cell | n (games) | Hit | Mid | Residual |
|---|---:|---:|---:|---:|
| NO, mid ≥ 0.85, top blocker dressed | 898 (183) | 89.3 | 89.8 | −0.5 ± 1.1 |
| NO, mid ≥ 0.85, top blocker out | 69 (15) | 94.2 | 89.5 | +4.7 ± 3.2 |
| NO, mid < 0.85, dressed | 1,040 | 76.3 | 75.1 | +1.2 ± 1.6 |
| NO, mid < 0.85, out | 75 | 81.3 | 76.3 | +5.0 ± 2.9 |

The scratch leans toward *fewer* opponent points, which is the opposite of the "boost overs" hypothesis. It rests on 15 games and has no mechanism (realised blocks unchanged). It is null and is not logged as a lead.

### 3.4 NBA F521-1 against pre-game steam

`res_nba_f521.json`: 1,362 assists NO legs, of which 451 have a mid ≥ 0.90. All joined to the CLA-610 quote path.

| Opponent block tercile | n (mid ≥ .90) | Hit | Residual vs mid | Early mid | Late mid | Move (c) | Residual vs late | Residual vs early |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| low | 162 / 153 with path | 88.9 | −5.0 ± 2.1 | 93.6 | 93.9 | +0.3 ± 0.1 | −5.0 ± 2.2 | −4.7 ± 2.2 |
| middle | 128 / 119 | 93.0 | −0.5 ± 2.3 | 92.9 | 93.4 | +0.5 ± 0.2 | −1.0 ± 2.5 | −0.4 ± 2.5 |
| high | 161 / 155 | 98.1 | +4.2 ± 1.0 | 93.5 | 93.9 | +0.3 ± 0.1 | +4.2 ± 1.1 | +4.5 ± 1.1 |

The lead reproduces CLA-521 exactly. Kalshi drifts all three terciles up by the same +0.3c, so late quotes do not absorb it. Moves of 2c or more are rare (11 up and 0 down in the low tercile). **A pre-game staleness re-check therefore cannot change the F521-1 annotation.** Only injury news can change it, through the opponent's rim protector (section 4.2).

### 3.5 NBA F521-1 at halftime

Mechanism (`mech_all_no`; unique player-games, assists per player-game):

| Opponent block tercile | n | Full − mean | H1 − 0.5·mean | H2 − 0.48·mean |
|---|---:|---:|---:|---:|
| low | 330 | +0.13 ± 0.12 | +0.21 ± 0.09 | −0.02 ± 0.07 |
| middle | 291 | −0.11 ± 0.11 | +0.01 ± 0.07 | −0.05 ± 0.08 |
| high | 287 | −0.00 ± 0.13 | −0.02 ± 0.07 | +0.08 ± 0.09 |

Halftime re-price (`res_nba_half.json`; legs with need ≥ 1 at half and no overtime; 1,297 legs):

| Tercile | Legs with p_live ≥ 0.90 (games) | Hit | Mean p_live | Residual vs p_live | Brier vs p_live | Brier vs pre-game mid |
|---|---:|---:|---:|---:|---:|---:|
| low | 292 (54) | 96.2 | 96.8 | −0.6 ± 1.1 | 0.0353 | 0.0519 |
| middle | 256 (46) | 95.7 | 96.8 | −1.1 ± 1.2 | 0.0395 | 0.0578 |
| high | 282 (46) | 97.5 | 97.0 | +0.5 ± 1.0 | 0.0238 | 0.0359 |

Halftime results:
- The low-minus-high gap at halftime is −1.1 ± 1.5, null. By date half, the low tercile was −0.4 ± 1.6 (Dec 3–14) and −0.8 ± 1.5 (Dec 15–25).
- Among legs priced at 0.90+ pre-game, a "hot" first half (H1 ≥ half the mean + 1) happened on 22% of low-block legs against 13% of high-block legs. That is where the pre-game gap comes from.
- Once H1 is known, the tercile has no further effect. Hot-H1 low-block legs hit 66.7% against p_live 74.5 (n 36, −7.8 ± 6.4). Hot-H1 high-block legs hit 85.0% against 78.1 (n 20). Both are inside noise.
- The plain halftime Poisson re-price is calibrated in every tercile. All-band residuals are −1.7 / +0.1 / −0.9 ± 1.3–1.8, matching CLA-608's finding for points.

**Consequence: F521-1 is a pre-game-only annotation. Any live or halftime gate must use `p_live` and ignore the block tercile.**

### 3.6 Other core sports and booster uses (from earlier executed briefs; not re-run)

| Use | Evidence | Status |
|---|---|---|
| NHL tail totals and margins vs block index | CLA-150 (324 games) null; CLA-335 one 10+ cell z 2.3, November-only | null |
| NHL live P3 total (this brief) | Block share adds nothing once score state is known | null |
| Protected star floors | NHL has no `*PROT` YES player venue; NBA YES floors by opponent block tercile null (CLA-521, CLA-150) | no role |
| Dabble 16-leg NHL shots | CLA-240: legs agreeing with the block lean 60.0% vs 64.8% opposing (n 45/54), wrong sign | no role |
| NFL passes defended, NCAAB, NCAAF block analogues | CLA-521: trait persists, legs null or wrong sign | null |
| NCAAB defensive block rate, fewer 15+ unders | CLA-520 z 1.9, partly in-sample; separate family | separate shadow |
| MLB | No block analogue (no shot-blocking concept) | out of scope |

---

## 4. Integration spec: timing, staleness, gate and boost actions

### 4.1 Timeline

| Time (PT) | NHL action for this topic | NBA action for this topic |
|---|---|---|
| Overnight, after the last final | Rebuild `blk_idx` from finals (box `blockedShots` matches play-by-play opponent blocks on 932 of 964 team-games) | Rebuild `odbr` from ESPN summaries |
| Pool build (prewarm, every 15 min) | Attach `blk_idx` as **annotation only**. No gate, no boost | Attach `odbr` tercile; set `F521_TAG` on assists NO legs at mid ≥ 0.90 |
| Injury and news check (NBA 5:00 PM ET report, NHL ~2:30 PM PT goalie reports) | Nothing. A scratched top blocker changes nothing (section 3.3). Log `fout` for post-mortem | If the opponent's top rim protector (≥ 25% of team blocks, as-of) goes Out, recompute `odbr` without him and re-tag (`F521_RIM_OUT`, shadow; untested) |
| T−30 to T−0 | No re-check needed: quotes do not trade this (section 3.2) | No re-check needed (section 3.4) |
| Second intermission (NHL) or halftime (NBA) | Live re-price uses score, time and strength only; block share is **excluded** | `p_live` only; `F521_TAG` is dropped |
| Post-game | Write `cla614.blk_pm.v1` (section 6.2) | Same |

### 4.2 What each betting format does with this topic

| Format | Action |
|---|---|
| Kalshi parlays (Protected Picks on, `*PROT` on every YES player prop) | None. No veto, no boost, no rung change. The NHL-02 points-NO lean has failed walk-forward four times; F521-1 sits on player NO ceilings, which are banned on live tickets |
| Ceiling exposure cap | If any future rule used this topic to pick a NO rung and the safer rung were capped, switch player, never tighten the rung (standing rule). Today no rule uses it |
| Dabble (always exactly 16 legs; Blaine places) | Shadow ordering only: among otherwise equal assists-under candidates, prefer a high-block opponent over a low-block one. Never fill a slot because of the tag, and never on NHL shots |
| Tail-total and spread boosters | None. NHL tail-total NO boosters keep their goalie, xG and referee filters; block index is not added |
| Combo multiplier efficiency | None |
| Pre-bet audit | Lint only. Note in the snapshot when an NBA assists NO leg at 0.90+ faces a low-block opponent (`F521_TAG = lo`) |
| Post-mortem | Record realised blocks, `bs12`, `lead2`, `fout` and `F521_TAG` so the lead can be graded forward |

### 4.3 Odds API 5M budget

**0 credits.** Blocks are not quoted by sportsbooks, and the topic needs no sharp-book line. NHL and NBA player-prop steam for the side lead S614-1 should reuse quotes already pulled for other lanes. Do not schedule pulls for this topic.

The live tape (`live_state_v1`) carries score, period and clock but **no shot or block counts**. If someone wants `bs12` live, it needs the NHL `gamecenter/{id}/right-rail` `teamGameStats.blockedShots` (free API, no Odds API credits). This brief recommends **not** building it, because section 3.1 shows no value.

Tape quality for any NHL live input (`res_tape.json`, Dec 9–23):
- 79 games; median 186 in-play snaps per game.
- Median per-game play age about 79 s.
- Scoreboard vs play-by-play score mismatch on 0.7% of snaps; no game above 10%.
- 14 of 79 games had an inconsistent P2-to-P3 score (a goal fell in a capture gap).

Staleness rule for any live NHL read: require the last P2 snap and the first P3 snap to agree on score, play age < 120 s and no scoreboard/play-by-play mismatch; otherwise skip the read.

---

## 5. Pseudocode and prototype

Prototype file: `CLA-614_scripts/cla614_block_live_gate.py` (**unexecuted**; run `--selftest` first). Core logic:

```python
def nhl_block_annotation(leg, asof):              # pre-game, NHL
    d = asof.get((leg.date, leg.opp))
    if d is None or (leg.date - d.asof_date).days > 2:
        return {"blk_idx": None, "stale": True, "action": "none"}
    return {"blk_idx": d.idx_k1200, "blk_tercile": tercile(d.idx_k1200, 0.978, 1.022),
            "stale": False, "action": "none"}     # never gate, never boost

def nhl_live_block_feature(snaps):                # second intermission, NHL
    l2, f3 = last(snaps, period=2), first(snaps, period=3)
    if l2 is None or f3 is None or (l2.hs, l2.as_) != (f3.hs, f3.as_) \
       or f3.age_s > 120 or f3.mismatch:
        return {"usable": False}
    return {"usable": True, "lead2": ..., "bs12": None,   # bs12 deliberately not used
            "action": "none"}                     # live re-price uses score/time only

def f521_tag(leg, odbr_asof, injuries):           # pre-game, NBA assists NO
    if leg.market != "player_assists" or leg.side != "no" or leg.mid < 0.90:
        return None
    r = odbr_asof[(leg.date, leg.opp)]
    rim = top_rim_protector(leg.opp)
    if rim and injuries.status(rim.id) == "Out" and rim.share >= 0.25:
        r = recompute_without(leg.opp, rim.id)    # shadow F521_RIM_OUT, untested
    return {"F521_TAG": tercile(r, 0.09567, 0.10540), "use": "dabble_order_shadow"}

def at_halftime(leg, h1):                         # NBA live
    leg.tags.pop("F521_TAG", None)                # section 3.5: tercile adds nothing
    return poisson_no_prob(leg.thr - h1, leg.mean * 0.4805)
```

---

## 6. Shadow-output schemas

### 6.1 `cla614.blk_live.v1`: one row per leg per read (pre-game, lineup lock, intermission or halftime)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla614.blk_live.v1` |
| `read_ts` | ISO-8601 UTC | Read time |
| `phase` | enum | `pool`, `lineup`, `p2_int`, `half` |
| `sport` | enum | `nhl`, `nba` |
| `leg` | str | `ticker:side` |
| `mid`, `ask`, `bid` | float | Quote at read |
| `me`, `mv` | float | First mid inside T−6h, move to this read |
| `blk_idx` / `odbr` | float | As-of defence feature |
| `blk_tercile` | enum | `lo`, `mid`, `hi` |
| `asof_date` | date | Last date included in the feature |
| `stale` | bool | `asof_date` older than slate date − 2 |
| `fout` | list[str] | NHL fresh-absent top blockers |
| `rim_out` | bool | NBA opponent rim protector Out |
| `lead2`, `bs12`, `p_live` | float | Live state (logged; `bs12` never used) |
| `tape_ok` | bool | Section 4.3 staleness rule passed |
| `F521_TAG` | enum/null | Pre-game only; null at `half` |
| `action` | enum | Always `none` (annotation) |

### 6.2 `cla614.blk_pm.v1`: one row per graded leg

| Field | Meaning |
|---|---|
| `leg`, `slate_date`, `result` | Identity and outcome (written only after settlement; never for sealed dates in research) |
| `real_blocks_against`, `real_block_rate` | Realised opponent blocks on the leg's team |
| `own_goals`, `lead2` | Own-team goals; score at P2 end (CLA-429 showed misses are own-goal bursts) |
| `F521_TAG`, `hot_h1` | NBA: tag and whether H1 assists ≥ 0.5·mean + 1 |
| `mv_bucket` | `up`, `down`, `flat` (S614-1 grading) |
| `miss_attr` | `score_state`, `burst`, `blocks`, `other` |

---

## 7. Promotion criteria and ledger

### 7.1 Leads

| ID | Statement | Current evidence | Use if it passes |
|---|---|---|---|
| F521-1 (carried) | NBA assists NO at mid ≥ 0.90 vs low-block opponent under-hits the mid | Gap 9.2 ± 2.5 pp pre-game, survives late quotes; **null at halftime** | Pre-game Dabble ordering only |
| S614-1 (new) | NHL points legs whose mid rose ≥ 2c inside T−6h beat the late mid | +10.9 ± 5.0 pp, n 47, z 2.2, one look of ~55 | Pre-bet lint: do not fade late up-moves |
| NHL-02 (all uses) | Block index or live block share as gate or boost | 7 briefs null | Retired |

### 7.2 Size needed and thresholds

- F521-1: at least 150 forward legs per tercile (low and high), placed or tracked after Dec 27 and graded after Blaine unseals. Forward Brier gain vs the mid with a game-clustered t ≥ 3.0. Paper single contracts only ($0 real money). It must also show the gap is **not** absorbed by the T−30 min mid.
- S614-1: at least 150 forward up-moves, t ≥ 3.0 on hit − late mid, and positive on both sides (YES and NO) separately.
- Both need Blaine's sign-off before touching live tickets, Dabble slips or model code. One untouched holdout is kept: Dec 27 onward stays sealed for research.

### 7.3 Multiple-testing ledger (this brief)

| Block | Looks |
|---|---:|
| NHL live mechanism (3 × 3 cells × 4 outcomes, reported as one family) | 9 |
| NHL score-state split | 9 |
| NHL steam by tercile, NO 85c+, cells, pass-through | 17 |
| NHL scratch mechanism and legs | 6 |
| NBA F521-1 steam | 3 |
| NBA halftime (mechanism, live residual, date halves, hot-H1) | 15 |
| **Total** | **≈ 59** |

Promotions: **0**. Bonferroni at 59 looks needs |z| ≥ 3.3, so S614-1 (z 2.2) fails. F521-1 had already counted 27 looks in CLA-521 before this brief.

---

## 8. Maya's red-team notes

1. **NHL tercile cuts are full-panel quantiles.** They only sort legs, and the result is null with symmetric errors, so the bias cannot create a false null of this size. Even so, do not reuse these cuts for any walk-forward claim.
2. **The 65-game goal sample is thin.** The P3 goal conclusion leans on the 1,191-side shots mechanism. Goals by period are not stored anywhere readable in this runner: raw play-by-play was archived and the box score has no periods.
3. **Capture gaps.** 14 of 79 games failed the P2/P3 score check. Excluding them could bias the sample toward games with fewer late-P2 goals. The effect is small next to the null.
4. **The S614-1 up-move sample mixes sides.** An "up" mid on a NO leg means the NO became likelier. The 47 legs come from a few dates (the SE is date-clustered, but the clusters are few). Treat it as a hypothesis.
5. **The F521-1 halftime null could be a power issue.** The halftime gap SE is 1.5 pp, against a 9.2 pp pre-game gap, so a gap of about 3 pp or more would have shown. The mechanism table puts the excess in H1 (+0.21 assists), which explains why the pre-game gap exists and why it disappears at half.
6. **The scratch test conditions on "played last game".** That excludes long-term injuries, which are already in the as-of rate. Trades look like absences for one game and are rare.
7. **The box `bm` field includes some teammate blocks.** CLA-150 found 8.3% of play-by-play blocked events were teammate blocks. That shifts levels, not the absence contrast.

---

## 9. EE² and Sora's contrarian angle

EE² axes:
- **Horizontal.** NHL, NBA, NCAAB, NFL and NCAAF were covered here or in CLA-521 and CLA-520. MLB has no shot-block analogue.
- **Vertical.** Data (box and play-by-play parity), simulation (P3 mechanism), calibration (halftime re-price), pricing (steam), audit (shadow schema).
- **Mirror.** The inverse of "blocks suppress shooters" is "blocked teams are trailing teams that shoot more". That is what the data shows, so block share is a proxy for score state.
- **Book reaction.** Books and Kalshi makers do not price blocks at all, and they are right not to.
- **Automation.** The shadow logger carries `lead2` and own-goal strata, so any future defence-proxy brief starts from score state.

Sora's three non-consensus hypotheses (for `research/dreamer/CONTRARIAN_BACKLOG.md`):
1. **Game-state hazard for NHL player NO ceilings.** A leg's miss hazard after the second intermission depends on the *own* team's goal deficit, through pulled-goalie extra-attacker minutes, not on the opponent's defence. Test a survival model on P3 point events by `lead2` and empty-net seconds (CLA-157 extracts).
2. **First-half concentration as a calibration fault.** F521-1 lives in H1. If the model's assists mean is too low for early rotations against switch-heavy, low-rim-protection defences, a pre-game H1 share by opponent scheme would fix the model rather than add a veto. Test on 1Q assists Kalshi markets if any exist.
3. **Up-move under-reaction as RFQ microstructure.** Up-moves on NHL points legs may reflect one informed maker repricing a single rung while the others lag. Check whether up-moves on rung k predict later moves on rung k+1 for the same player (lead-lag across the ladder).

---

## 10. Reproducibility and limitations

Golden values:

| Check | Value |
|---|---|
| NHL mechanism sides (a12 ≥ 20) | 1,191 |
| Tape games / clean P2→P3 | 79 / 65 |
| NHL quote paths / joined graded legs / Dec 26 | 2,624 / 2,261 / 277 |
| `blk_idx` cuts | 0.97786 / 1.02240 |
| Scratch panel / fresh absences | 880 / 57 |
| NBA assists NO joined / mid ≥ 0.90 | 1,362 / 451 |
| NBA halftime legs / p_live ≥ 0.90 | 1,297 / 830 |

Limitations:
- One season.
- NHL quotes end Dec 26 for grading.
- NHL play-by-play on disk ends Dec 22; raw play-by-play has since been archived, so everything used CLA-150 and CLA-240 extracts.
- Only Kalshi quotes were tested: no sportsbook prop paths for NHL points were joined. The Odds API history is in zstd parquet, unreadable in this runner.
- Every program is in `CLA-614_scripts/README.md`.
