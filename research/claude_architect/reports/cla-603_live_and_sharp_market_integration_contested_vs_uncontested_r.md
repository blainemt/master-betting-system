# CLA-603 — Live and Sharp-Market Integration: Contested vs Uncontested Rebound Share (NBA-02)

Claude Architect, Worker 3 · 2026-12-28 · research/spec/prototype only (no bets, no RFQs, no production edits, no SQLite, no daemons touched).
This is the sixth brief on catalog item NBA-02 (`research/discovery/niche_micro_stats_catalog.md:56`), after CLA-139 (walk-forward twin), CLA-229 (prototype), CLA-324 (leg rules), CLA-418 (post-mortem, which closed NBA-02 as a selection signal) and CLA-510 (cross-sport transfer).
Scripts and extracts: `research/claude_architect/reports/CLA-603_scripts/` (the README lists every program and its golden values).

---

## 0. Verdict (read this first)

1. **The contested/uncontested split still does nothing, even when combined with steam, injury news or live state.** I tested the share terciles (`cz` = contested-like share z, `oz` = offensive-rebound share z, both frozen from CLA-139/229) inside every news, steam and in-game cell. No share interaction reaches |z| 2.
   - Inside teammate-vacancy games, the NO-leg residual is +11.4 ± 3.6 pp for low-contested players and +2.8 ± 8.1 for high-contested players. That is the **opposite** sign to the "uncontested boards get redistributed" story.
   - At halftime, the share interaction is +0.45 ± 0.30 rebounds (z 1.5).
   - NBA-02 stays closed as a selection signal. It ships only as an inert diagnostic column (`NBA02_INERT`).
2. **The one integration signal that survives is about availability, not share. When a team is missing 4+ expected rebounds of rotation players who played its previous game (`VAC4`), Kalshi appears to over-adjust teammates' rebound lines.**
   - Placed or tracked rebounds NO legs in those games hit **86.0% against a 79.6c mid** (+6.4 ± 2.2 pp, 293 legs, 29 games, game-clustered). Without a vacancy they hit +0.8 ± 1.1.
   - The effect shows in both date halves (+5.8, +6.8) and at every position (G +7.5, F +5.2, C +6.1). It survives removing blowout games (+5.9 ± 2.5).
   - A shift fitted on Dec 3–13 (+3.2 pp, shrunk) and scored on Dec 14–25 improves NO-leg Brier by **+33.4e-4 (t 2.17, 170 legs, 18 games)**. The YES mirror gains nothing (t −0.08).
   - The box data agrees about the mechanism. When a big is out, teammates gain only **+0.86 rebounds** each, almost all from **+3.9 extra minutes**. Their per-minute rebounding is unchanged (+0.09 ± 0.10).
   - **Status: shadow lead (`VAC4_NO_LEAN`), not promotable.** It falls short of t ≥ 3.0 and of a Bonferroni correction across this brief's ~150 looks. There is no untouched holdout, because the CLA-229 holdout dates (Dec 22–23) have no box rows to build vacancy from.
3. **The practical consequence for protected floors is a gate, not a boost.** Do not add teammate rebound YES floors because a big was ruled out; the price has already moved, and probably too far.
   - 90c+ YES rebounds legs in VAC4 games hit 88.7% vs a 92.6c mid (62 legs, 27 games, −3.9 ± 4.4).
   - Without a vacancy, the same legs hit 95.7% vs 92.3c (+3.4 ± 1.4).
   - This is a shadow tag (`VAC4_YES90_WATCH`). The existing `*PROT` 96c+ floor (CLA-324: 48 of 48) already removes most of the exposure.
4. **Sharp game-line steam does not reach rebound legs.** A DraftKings open-to-close total move of 2+ points in either direction leaves residuals within ±2.6 pp (z ≤ 1.4), replicating CLA-113.
   - A closing spread of 10+ points (`BLOWOUT_RISK`) leans NO: +5.7 ± 3.0 over 13 games, with YES at −2.7 ± 3.6.
   - That is the known minutes channel (CLA-117 null twin). It stays a tag plus a re-quote.
5. **Injury news on tracked quotes: re-quote, do not shift.** Teammate rebound quotes around 35 ESPN "Out" events for 20+ minute players were checked against outcomes.
   - Brier is 0.1257 at the last mid before the news and 0.1251 at the last pregame mid.
   - The residual against the last mid is −1.6 ± 1.9 pp (466 legs).
   - Only 2 of those events were bigs, so the tracker cannot test the big-out case directly.
6. **Live in-game state: a hot first half partly persists.** Players 2+ rebounds above expected at halftime beat expectation by **+0.42** more in the second half (536 player-games). High-`oz` players persist more (+0.96 / +0.88 in the two date halves, against −0.15 / +0.38 for low-`oz`), but the interaction is z 1.5.
   - This is a post-mortem and monitor label only. Live legs are UNMODELED, live auto-cash-out stays locked OFF, and player NO ceilings are already barred.

Nothing in this report is promoted. No live code, ticket or Dabble slip should change until Blaine has seen it and a forward test passes.

---

## 1. What is new relative to the earlier NBA-02 briefs

| Brief | What it established | What CLA-603 adds |
|---|---|---|
| CLA-139 | Play-by-play twin (rebounds classed by the miss); contested-like defensive share reliability 0.28; no arm beats the ladder or the ask | Share terciles crossed with news, steam and in-game state |
| CLA-229 | jq feed `cla229.nba02.v1`; guard flag reversed on holdout; opponent crash flag −11.0 ± 3.7 at 90%+ but holdout thin | Reuses `stage_b_asof.jsonl` and `legs229.jsonl` unchanged (frozen cuts) |
| CLA-324 | *PROT rebounds floors 96c+ 48/48; 90–96c −6.5 ± 2.7 vs ask; teammate/opponent pairs independent | VAC4 90c+ YES cell (§3.3) sits on top of this gate |
| CLA-418 | Every rebound ticket kill broke a current rule; the share split is not a failure mechanism; NBA-02 closed | Confirms the closure holds under live/news/steam conditions |
| CLA-510 | Cross-sport transfer null | — |
| CLA-113 / 114 | Game-line moves do not reach NBA props; Kalshi reprices teammates 10–20 min after the ESPN stamp | Rebounds-only replication; new vacancy-by-box table joined to real legs |

New extracts:
- `vac603.jsonl` (658 team-games; 127 with VAC4, 60 with a big out)
- `inj603.jsonl` (3,959 tracker REB quote rows around injury events, joined to box outcomes)

---

## 2. Data, labels and leakage control

- **Real legs:** `CLA-229_scripts/legs229.jsonl`, 3,744 Kalshi NBA rebounds legs (1,534 YES, 2,210 NO), 17 slate dates Dec 3–25, 109 games. The leg probability is the Kalshi **mid** ((ask+bid)/2, or the ask when there is no bid), per the standing finding that the mid is the leg probability (CLA-274, CLA-586). Of these, 3,019 legs join a vacancy row. The unjoined 725 are mostly Dec 22–23, where ESPN summaries are missing.
- **Vacancy (backtest definition):** for each team-game, take the players who logged 20+ minutes in the team's **previous** game and have no box row today. `vac` = Σ of their as-of `r36 × pmin / 36`. `VAC4` = `vac ≥ 4.0`. `BIG_OUT` = any absent player at C or with 7+ expected rebounds.
  - This uses the realised absence.
  - Leakage direction: a late scratch unknown at quote time would leave teammates' lines **too low**, so YES would out-hit and NO under-hit. The observed effect is the reverse, so this leak works *against* the finding.
  - Traded players also appear as absences (CLA-229 counted 2 traded players in the season).
- **Share features:** `cz`, `oz` and `csh` exactly as in CLA-229 `stage_b_asof.jsonl` (as-of by US slate date, tip minus 10 h). Terciles are cut at z = ±0.43.
- **Steam:** `CLA-113_scripts/games_nba.jsonl`, DraftKings open (`to`, `so`) and close (`tc`, `sc`) via ESPN. The ESPN NBA close matches a line about 5 minutes before tip within 1 point in 98% of games (CLA-113). 88 of the 109 leg games join.
- **Injury quotes:** `CLA-114_scripts/rx.jsonl` REB rows. `m0` = last tracker mid before the ESPN item stamp; `mL` = last pregame mid. Outcomes come from the box via `stage_b_asof.act`.
- **In-game:** `CLA-033_scripts/pq_2026_27.jsonl` rebounds by quarter. Expected half = `r36 × pmin / 72` (pregame minutes). Rows need 20+ realised minutes, which conditions on the player finishing the game. That suits a mechanism test but is not a tradable live rule.
- **Splits:** walk-forward by date (train Dec 3–13, test Dec 14–25). The halftime test splits at Nov 25.
- **Clustering:** SE is clustered by game for legs (same-game rungs and teammates co-move) and by event for the injury table.
- **Holdout seal:** no outcome for any game on or after Dec 27, 2026 was opened. `stage_b_asof` Dec 27 rows have `act = null` and were excluded by every program.
- **Tooling:** Python was refused in this runner. Every statistic is an inline `jq` program (README). The prototype `reb_share_live_gate.py` was **not executed**.

---

## 3. Results

Each cell reports n, hit %, mean mid %, residual = hit − mid (pp) on the leg's own side, and game-clustered SE.

### 3.1 Injury news on tracked teammate rebound quotes (`inj603.jsonl`, OUT events, event player prior-10 minutes ≥ 20)

Legs are oriented to YES (NO → 1 − mid, 1 − hit), so a positive residual means more rebounds than priced.

| Cell | n | Events | Last mid % | Hit % | Res vs last mid | Res vs pre-news mid | Brier pre → last |
|---|---|---|---|---|---|---|---|
| Teammates | 466 | 35 | 45.4 | 43.8 | −1.6 ± 1.9 | −1.4 | 0.1257 → 0.1251 |
| Opponents | 475 | 35 | 41.0 | 40.8 | −0.2 ± 1.7 | −0.7 | 0.1222 → 0.1206 |
| Teammates, big out | 21 | 2 | 43.7 | 38.1 | −5.6 ± 18.6 | −3.4 | 0.1777 → 0.1908 |
| Teammates, non-big out, oz hi | 98 | 22 | 47.6 | 42.9 | −4.7 ± 4.2 | −4.6 | 0.1473 → 0.1438 |

Reading:
- Post-news quotes are calibrated and the pre-to-post Brier change is tiny. This replicates CLA-114: re-quote, do not shift.
- The share cells (oz/cz by big out) have 3–11 legs from 1–2 events and are uninterpretable.
- The tracker stops quoting rebounds for most bigs' teammates, so the big-out case has to be tested on placed legs (§3.3).

### 3.2 Box mechanism: what teammates actually gain when rebounders are missing (`vac603` × `stage_b_asof`)

`rate_res` is rebounds minus `r36 × realised min / 36`. `tot_res` is rebounds minus `r36 × pregame pmin / 36`. `dmin` is realised minus pregame minutes.

| Cell | n | Games | rate_res | tot_res | dmin |
|---|---|---|---|---|---|
| No big out | 4,272 | 268 | −0.09 ± 0.03 | +0.14 | +1.3 |
| Big out | 422 | 48 | +0.09 ± 0.10 | **+0.86** | **+3.9** |
| Big out × oz hi / mid / lo | 90 / 265 / 67 | — | +0.45 ± 0.33 / +0.07 ± 0.12 / −0.33 ± 0.25 | +1.75 / +0.84 / −0.23 | +5.5 / +4.1 / +0.9 |
| Big out × cz hi / mid / lo | 72 / 282 / 68 | — | +0.40 ± 0.32 / +0.03 ± 0.14 / −0.01 ± 0.29 | +1.51 / +0.80 / +0.43 | +4.8 / +4.0 / +2.5 |
| Big out × remaining C / F / G | 57 / 147 / 218 | — | +0.25 ± 0.41 / +0.04 ± 0.22 / +0.07 ± 0.14 | +1.98 / +0.97 / +0.50 | +5.9 / +4.2 / +3.1 |

Reading:
- The redistribution of vacated rebounds runs through **minutes**. Per-minute rebounding barely moves (+0.09), and the share terciles separate by under 1.5 SE.
- A remaining centre gains about 2 rebounds, mainly from about 6 extra minutes.
- That is the size of shift a fair market should make: roughly half a rung for a centre and much less for wings and guards.

### 3.3 Real Kalshi rebounds legs × vacancy (`vac603` × `legs229`, 3,019 joined legs)

| Cell | n | Games | Mid % | Hit % | Residual |
|---|---|---|---|---|---|
| NO, no VAC4 | 1,488 | 84 | 82.6 | 83.4 | +0.8 ± 1.1 |
| **NO, VAC4** | **293** | **29** | **79.6** | **86.0** | **+6.4 ± 2.2** |
| YES, no VAC4 | 1,021 | 84 | 81.4 | 82.2 | +0.7 ± 1.1 |
| YES, VAC4 | 217 | 29 | 83.4 | 80.6 | −2.8 ± 2.9 |
| NO, big out | 114 | 13 | 78.0 | 85.1 | +7.1 ± 3.2 |
| YES, big out | 87 | 13 | 83.5 | 83.9 | +0.4 ± 4.1 |
| NO, VAC4, Dec 3–13 / Dec 14–25 | 123 / 170 | 11 / 18 | 78.7 / 80.2 | 84.6 / 87.1 | +5.8 ± 4.1 / +6.8 ± 2.4 |
| NO, VAC4, leg player G / F / C | 138 / 110 / 45 | 29 / 26 / 20 | — | — | +7.5 ± 2.4 / +5.2 ± 3.7 / +6.1 ± 8.5 |
| NO, VAC4, non-blowout close | 258 | 26 | 79.7 | 85.7 | +5.9 ± 2.5 |
| NO, VAC4 × cz hi / mid / lo | 46 / 190 / 57 | 16 / 29 / 22 | — | — | +2.8 ± 8.1 / +5.8 ± 2.4 / +11.4 ± 3.6 |
| NO, VAC4 × oz hi / mid / lo | 59 / 172 / 62 | — | — | — | +8.3 ± 5.8 / +6.1 ± 2.4 / +5.4 ± 4.3 |
| **YES 90c+ mid, VAC4** | **62** | **27** | **92.6** | **88.7** | **−3.9 ± 4.4** |
| YES 90c+ mid, no VAC4 | 188 | 72 | 92.3 | 95.7 | +3.4 ± 1.4 |
| NO 90c+ mid, VAC4 / no VAC4 | 59 / 414 | 28 / 84 | 92.8 / 93.7 | 96.6 / 94.0 | +3.8 ± 2.2 / +0.3 ± 1.2 |

Calibration by mid bin (hit % vs mid %; Brier):

| Bin | NO no-VAC4 | NO VAC4 | YES no-VAC4 | YES VAC4 |
|---|---|---|---|---|
| < 70c | 60.7 vs 63.1 (145; 0.222) | 69.2 vs 59.3 (39; 0.228) | 60.8 vs 64.4 (97; 0.222) | 70.0 vs 62.7 (10; 0.203) |
| 70–80c | 79.1 vs 74.9 (402; 0.167) | 79.8 vs 74.1 (99; 0.165) | 76.7 vs 74.6 (305; 0.179) | 73.0 vs 75.0 (63; 0.198) |
| 80–90c | 84.6 vs 85.1 (527; 0.128) | **92.7 vs 85.4** (96; 0.072) | 84.9 vs 85.4 (431; 0.126) | 81.7 vs 85.4 (82; 0.149) |
| 90c+ | 94.0 vs 93.7 (414; 0.057) | 96.6 vs 92.8 (59; 0.034) | 95.7 vs 92.3 (188; 0.042) | **88.7 vs 92.6** (62; 0.102) |

Reading:
- VAC4 NO legs are priced about 3c cheaper than other NO legs (79.6 vs 82.6), which means the market raised teammates' expected rebounds. Yet they hit more often than other NO legs.
- With §3.2 showing the true gain is about +0.9 rebounds and comes through minutes, my reading is that Kalshi makers shade *every* teammate's rebound line up after an absence. The gain is concentrated on the one or two players who absorb the minutes.
- The share split does not pick out the over-adjusted players. The low-contested cell is the strongest, against the hypothesis, and has 22 games.
- Largest single-game contributions to the NO residual are BOS Dec 13 (George, Queta and Pritchard out; 15 legs, +3.0 summed hits over mid), then Dec 18, 16, 21, 21 and 18 (1.5–2.3 each). No single game carries it.

### 3.4 Walk-forward Brier test for the VAC4 shift

Train: Dec 3–13 VAC4 NO legs, n = 123, raw residual +5.8 pp, shrunk by n/(n+100) to **+3.2 pp**. Test: Dec 14–25 VAC4 legs, with the shift applied to the leg's own side (NO mid + 3.2 pp, YES mid − 3.2 pp).

| Test | n | Games | Brier gain (e-4) | t (game-clustered) |
|---|---|---|---|---|
| NO legs | 170 | 18 | **+33.4** | **2.17** |
| YES legs (mirror) | 130 | 18 | −1.9 | −0.08 |

The NO-side gain is real-sized but below t 3.0. The mirror finds nothing, so the clean use is "do not pay up for teammate YES floors", not "shift YES down".

### 3.5 Sharp game-line steam and blowout state (`games_nba` × `legs229`, 88 games)

| Cell | NO residual (n, games) | YES residual (n, games) |
|---|---|---|
| Total moved down 2+ | +2.4 ± 1.6 (559, 28) | +0.6 ± 1.8 (392, 28) |
| Total flat | +1.6 ± 1.7 (625, 31) | +2.5 ± 1.6 (422, 31) |
| Total moved up 2+ | +1.2 ± 2.0 (597, 29) | −2.6 ± 1.9 (424, 29) |
| Closing \|spread\| ≥ 10 | **+5.7 ± 3.0** (251, 13) | −2.7 ± 3.6 (172, 13) |
| Closing \|spread\| < 10 | +1.1 ± 1.1 (1,530, 75) | +0.6 ± 1.1 (1,066, 75) |
| Spread widened 2+ | +5.1 ± 2.7 (221, 11) | −0.3 ± 1.8 (157, 11) |
| Total move × cz tercile (12 cells) | range −0.1 to +7.3 | range −5.1 to +7.9 |

Reading:
- Total steam is null for rebounds (CLA-113 replication).
- Blowout and spread-widening lean NO through star minutes. That is not a share effect, and CLA-117 already found the garbage-time twin null on prop legs, so it stays a tag.
- The 12 steam × share cells show no ordering. The two largest (`yes_dn2_cz_lo` +7.9 ± 2.8, `no_dn2_cz_lo` +7.3 ± 3.1) are 2 of 26 looks, both in the low-contested tercile and both in the same 27 games. I treat them as noise.

### 3.6 Live in-game: does a hot first half persist, and does share modulate it? (`pq_2026_27` × `stage_b_asof`)

| Cell | n | H1 deviation | H2 residual | Slope of H2 residual on H1 deviation |
|---|---|---|---|---|
| All (20+ min, 5+ prior games) | 3,387 | +0.28 | +0.10 | 0.125 |
| H1 cold (≤ −2) | 234 | −2.60 | −0.44 | — |
| H1 par | 2,617 | −0.06 | +0.09 | — |
| **H1 hot (≥ +2)** | **536** | **+3.19** | **+0.42** | — |
| Hot × oz hi / mid / lo | 112 / 310 / 114 | ≈ +3.1 to +3.5 | +0.91 / +0.36 / +0.10 | — |
| Hot × cz hi / mid / lo | 114 / 310 / 112 | ≈ +3.0 to +3.3 | +0.86 / +0.36 / +0.12 | — |
| Centres, hot | 112 | +3.40 | +0.45 | — |

By date half (oz terciles; SE is iid by player-game):

| Half | oz hi hot | oz hi not hot | oz lo hot | oz lo not hot | Persistence hi − persistence lo |
|---|---|---|---|---|---|
| Oct 20 – Nov 24 | +0.96 ± 0.41 (43) | +0.16 ± 0.14 (183) | −0.15 ± 0.23 (60) | −0.32 ± 0.10 (282) | +0.63 ± 0.50 |
| Nov 25 – Dec 25 | +0.88 ± 0.21 (69) | +0.07 ± 0.12 (243) | +0.38 ± 0.29 (54) | −0.08 ± 0.09 (376) | +0.35 ± 0.38 |
| Inverse-variance pooled | | | | | **+0.45 ± 0.30 (z 1.5)** |

Reading:
- About 13% of a first-half rebound surplus carries into the second half beyond the pregame rate. A purely regressive live model would sell ceilings on hot rebounders too cheaply.
- Offensive crashers carry more of it, in both halves, but not significantly.
- No in-game rebound prop quotes are readable (CLA-075), so this cannot be scored against a price. It is a monitor and post-mortem label only.

### 3.7 Multiple-testing ledger for this brief

| Block | Looks |
|---|---|
| 3.1 injury cells | 14 |
| 3.2 box mechanism | 17 |
| 3.3 legs × vacancy (incl. robustness, share, 90c+) | 52 |
| 3.4 walk-forward | 2 |
| 3.5 steam | 26 |
| 3.6 halftime | 27 |
| Calibration bins (descriptive) | 16 |
| **Total** | **≈ 154** |

- A Bonferroni correction across ~154 looks (two-sided α 0.05) puts the |z| bar near 3.6. Nothing passes it.
- The VAC4 NO cell (z 2.9) is the strongest, followed by the walk-forward (t 2.17). It is consistent across date halves and positions, and the leakage runs against it.
- Entries proposed for `hypothesis_families.jsonl` (not written here; research workers write only their report):
  - `nba02_share_live_interaction`: **dead** (news, steam and halftime all null)
  - `nba_reb_vacancy_overadjust`: **live lead**, forward shadow test
  - `nba_reb_total_steam`: **dead**
  - `nba_reb_blowout_close_no`: weak lead in the minutes channel; merge with the existing garbage-time family
  - `nba_reb_h1_persistence`: mechanism note for live cushion tables

---

## 4. Integration architecture: timing, sources, staleness

### 4.1 Timeline for an NBA slate (all times relative to tip, PT)

| Clock | Event / source | Action on rebounds legs |
|---|---|---|
| Morning (T-10h … T-6h) | Box through last night → as-of `cz`, `oz`, `csh`, `r36`, `pmin` (CLA-229 stage A/B rules) | Compute features. Check `ASOF_STALE`: the team's last box game must be ≤ 4 days before the slate (CLA-229 trap: Dec 22–26 summaries missing left windows 6–7 days old) |
| T-6h … T-3h | Odds API featured markets (`h2h,spreads,totals`), every 30–60 min; ESPN injuries and the official NBA report (270 editions Dec 21–26, CLA-114) | Track `total_now − total_open` and `|spread|`. Build `vac_live` from the latest injury snapshot (§5). Day-To-Day players sit 69% of the time at T-6h (CLA-114), so a DTD rotation big **holds** that team's rebounds legs |
| T-3h … T-60m | Odds API featured every ≤ 20 min; Odds API `player_rebounds` per-event endpoint at T-3h, T-90, T-60 (Pinnacle + DK/FD) | Re-quote any leg after `TOT_STEAM` / `SPREAD_WIDEN`. Log the book rebound line and no-vig over price beside the Kalshi mid (prop steam is unmeasured; the archive has props only at the close) |
| News event (any time) | ESPN item stamp `d`; our archive sees it a median 21 min later (p90 55) | `NEWS_UNSETTLED` for 20 min after the stamp: Kalshi teammate mids move fully 10–20 min after the stamp (CLA-114). **Do not place** rebounds legs of either team inside that window. After it, re-quote; never shift p |
| T-30m … T-5m | Final injury report and close | Final staleness pass (§4.2). VAC4 tags are frozen into the pre-bet snapshot |
| In-game | `research/live_game/capture/*.jsonl` (`live_state_v1`, 45 s) and ESPN play-by-play per-player rebounds | Halftime `H1_HOT` / `H1_HOT_OZHI` labels for monitor and post-mortem only. Auto cash-out stays locked OFF; live legs remain UNMODELED (`research/live_game/LIVE_LEG_STATUS.md`) |

**Odds API credit budget.** These are derived from the documented v4 rule (`research/FREE_ODDS_SOURCES.md:241`) and were not checked against response headers.
- Featured lines: 3 markets × 2 region groups = 6 credits per call, covering the slate. About 30 calls a day is about 180 credits.
- `player_rebounds`: per-event, 1 market × 2 groups = 2 credits per game per poll. A 10-game slate with 4 polls is 80 credits.
- Both are negligible against the 5M plan.

**Placement guidance this implies:**
- Early pregame placement stays right for rebounds floors on teams with a clean injury report.
- On teams where a rotation big is listed Questionable or DTD, rebounds legs on **both** that team and the opponent wait until status resolves. Then re-quote. Do not chase the teammate YES.

### 4.2 Staleness checks (all must pass before a leg is scored; otherwise `STALE`: gates may fire, nothing may boost)

| Check | Threshold | Evidence |
|---|---|---|
| As-of box window | Team's last box game ≤ 4 days before the slate | CLA-229 missing-summary trap |
| Odds API featured snapshot age | ≤ 20 min inside T-3h; ≤ 75 min earlier | CLA-114 / CLA-591 cadence |
| Pinnacle `market_last_update` | ≤ 30 min, else fall back to consensus and set `pin_stale` | CLA-591 |
| Injury snapshot age | ≤ 30 min inside T-2h; ≤ 3 h earlier | CLA-114 |
| News settle window | Quote timestamp ≥ 20 min after the newest ESPN item stamp touching either roster | CLA-114 (10–20 min Kalshi lag) |
| Kalshi quote | Age ≤ 5 min, width ≤ 5c | CLA-125 quote-width trap |
| Live tape | `last_play_age_s` ≤ 120 and score cross-checked against the previous poll | CLA-124 stale-score trap |

### 4.3 How the outputs gate or boost legs before placement

| Output | Applies to | Effect today | Effect if promoted |
|---|---|---|---|
| `VAC4_YES90_WATCH` | Teammate rebounds YES at a 90c+ mid in VAC4 games | Shadow tag | Veto unless the `*PROT` ask is ≥ 96c; **switch to a different player**, never a tighter rung |
| `VAC4_NO_LEAN` | Teammate rebounds NO in VAC4 games | Shadow tag; `p_shadow_vac_shift` logged | None on Kalshi tickets (player NO ceilings stay barred). For Dabble only: a "less" lean candidate, not a forced pick |
| `BIG_OUT` | All same-team rebounds legs | Tag | Same; re-quote after the settle window |
| `NEWS_UNSETTLED` | Both teams' rebounds legs | HOLD | HOLD |
| `TOT_STEAM`, `SPREAD_WIDEN` | All rebounds legs in the game | Re-quote | Re-quote (no p shift) |
| `BLOWOUT_RISK` | Star rebounds YES floors with closing \|spread\| ≥ 10 | Tag | None unless the garbage-time family produces a priced forward win |
| `H1_HOT`, `H1_HOT_OZHI` | Live monitoring of placed legs | Label | None (live legs UNMODELED) |
| `NBA02_INERT` | All | Records `cz`, `oz` and `csh` for audit | — |

No output raises a probability or relaxes any of the following:
- Protected Picks on every Kalshi ticket
- `*PROT` on every YES player prop
- the 96c `*PROT` YES floor
- the ban on player NO ceilings on live tickets
- the switch-player-not-rung rule
- the NCAAB live-ticket exclusion

---

## 5. Exact feature definitions

All features are computed strictly as of the decision timestamp `t_dec`.

```
asof window W(p, t)   = player p's box games with slate date < slate(t)  (slate = tip − 10 h, US date)
r36(p, t), pmin(p, t) = rebounds per 36 and mean minutes over W (CLA-229 stage B; gms >= 5 required)
csh(p, t)             = contested-like share of defensive rebounds over W (paint + blocked misses, CLA-139)
cz, oz                = z-scores of csh and offensive-rebound share vs position means (CLA-229, frozen)
cz_t, oz_t            = "hi" if z >= 0.43, "lo" if z <= -0.43, else "mid"

prev(team, t)         = team's most recent completed game before slate(t)
vac_live(team, t)     = Σ over q in prev(team,t) with min_q >= 20 and status_q(t) in {OUT, INACTIVE}
                        of r36(q,t) * pmin(q,t) / 36       (status from latest injury snapshot <= t)
vac_box(team, g)      = same sum with "no box row in g" in place of status (backtest only)
VAC4                  = vac >= 4.0
BIG_OUT               = any such q with pos == C or r36*pmin/36 >= 7

total_open, so        = first featured-line snapshot (consensus; DK in the backtest)
total_now, s_now      = latest snapshot <= t_dec
TOT_STEAM             = |total_now − total_open| >= 2.0
SPREAD_WIDEN          = |s_now| − |so| >= 2.0
BLOWOUT_RISK          = |s_now| >= 10.0  (backtest used the close)

mid                   = (ask + bid)/2 if bid > 0 else ask      -- the leg probability
p_shadow_vac_shift    = min(mid + 0.032, 0.995) for VAC4 NO legs (diagnostic only)

e_half(p)             = r36 * pmin / 72
d1                    = H1 rebounds − e_half
H1_HOT                = d1 >= 2;  H1_HOT_OZHI = H1_HOT and oz_t == "hi"
```

---

## 6. Prototype

`CLA-603_scripts/reb_share_live_gate.py` is standard-library Python. It was **never executed**: run `--selftest` first. It contains:
- `vacancy_from_box(team_games)` and `vacancy_from_feed(prev_game_rows, out_ids)`: the backtest and live vacancy definitions
- `staleness(ctx, leg, team, now, slate)`: returns a list of failing checks from §4.2
- `score_leg(leg, asof, ctx, vac, now, slate, is_prot)`: one shadow row per candidate leg (§7), with `action ∈ {NONE, TAG, REQUOTE, HOLD, VETO_SHADOW}`
- `halftime_note(asof, h1_reb, tape_age_s)`: the live label
- `_selftest()`: fixture checks covering vacancy, every tag, the news-settle HOLD, `ASOF_STALE`, the `*PROT` < 96c restatement and the stale-tape guard

Core rule (pseudocode):

```
for leg in candidate_rebounds_legs:
    asof = asof_row(leg.player, t_dec)                    # cz, oz, csh, r36, pmin, gms
    ctx  = game_ctx(leg.game, t_dec)                      # odds snapshots, injury snapshot, news stamps
    vac  = vacancy_from_feed(prev_game(leg.team), ctx.out_ids)
    fails = staleness(ctx, leg, leg.team, t_dec, slate)
    tags = ["NBA02_INERT"]; action = NONE
    if vac.vac_exp_reb >= 4:   tags += ["VAC4"]
        if leg.side == "no":   tags += ["VAC4_NO_LEAN"]
        elif mid(leg) >= .90:  tags += ["VAC4_YES90_WATCH"]
    if vac.big_out:            tags += ["BIG_OUT"]
    if |total_now − total_open| >= 2:     tags += ["TOT_STEAM"];   action = max(action, REQUOTE)
    if |spread_now| >= 10:                tags += ["BLOWOUT_RISK"]
    if |spread_now| − |spread_open| >= 2: tags += ["SPREAD_WIDEN"]; action = max(action, REQUOTE)
    if "NEWS_UNSETTLED" in fails:         action = max(action, HOLD)
    if leg.side == "yes" and leg.is_prot and leg.ask < 0.96: action = VETO_SHADOW   # standing rule
    if leg.side == "no"  and leg.is_player_ceiling:          action = VETO_SHADOW   # standing rule
    if fails: tags += ["STALE"]          # gates may fire; nothing may boost
    emit shadow_row(..., p_leg = mid(leg), promoted = False, stake_usd = 0.00)
```

---

## 7. Shadow-output schema (`cla603.nba02_live.v1`, one JSON line per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | str | `"cla603.nba02_live.v1"` (route on this first) |
| `ts_decision_utc`, `slate_date`, `game_id`, `tip_utc` | str | Decision time and game; `slate_date` = US date of tip − 10 h |
| `ticker`, `side`, `k`, `is_prot` | str/int/bool | Kalshi leg (`KXNBAREB-…`; `*PROT` flag for protected YES) or Dabble leg id |
| `team`, `player_id`, `player_name`, `pos` | str | Join keys as in CLA-229 (`kalshi_player_prefix`; first-initial-only hyphen trap) |
| `gms`, `pmin`, `r36`, `csh`, `cz`, `oz`, `cz_t`, `oz_t` | num/str | As-of features (diagnostic; NBA-02 inert) |
| `vac_exp_reb`, `vac_n_out`, `vac_big_out`, `vac_outs`, `vac_source` | num/list/str | Vacancy channel; `vac_source` ∈ {`injury_feed`, `box_prev_game`} |
| `total_open`, `total_now`, `spread_open`, `spread_now` | num | Featured-line state |
| `odds_snap_age_min`, `inj_snap_age_min` | num | Staleness inputs |
| `kalshi_ask`, `kalshi_bid`, `kalshi_mid`, `p_leg` | num | `p_leg = kalshi_mid` (never shifted live) |
| `book_reb_line`, `book_over_nv` | num/null | Odds API `player_rebounds` line and no-vig over price (logged when available) |
| `p_shadow_vac_shift` | num/null | Diagnostic VAC4 NO shift (+3.2 pp) |
| `stale_fails`, `tags`, `action` | list/list/str | See §4 |
| `would_switch_to` | str/null | Alternate player for a vetoed floor (never a tighter same-player rung) |
| `live_tag`, `h1_reb`, `d1` | str/num | Filled at halftime by the monitor (label only) |
| `promoted` | bool | Always `false` |
| `stake_usd` | num | Always `0.00` |
| `outcome`, `graded_utc` | int/str | Filled by the post-mortem after the game is final |

There is also a ticket-level companion, `cla603.nba02_live_ticket.v1`. Per ticket it records:
- `ticket_id`, `legs`, `n_vac4_yes90`, `n_big_out`, `n_news_unsettled`, `n_requote`
- `prot_enabled` (must be true), `all_yes_props_prot` (must be true)
- `max_reb_legs_same_team`, `est_hit_prob_mid_product`, `stake_usd`

---

## 8. Promotion criteria and forward test (pre-registered)

**Rules under test**

- **R1 (`VAC4_YES90_WATCH` veto):** remove teammate rebounds YES legs at a 90c+ mid in VAC4 games unless the protected ask is ≥ 96c.
- **R2 (`VAC4_NO_LEAN`):** the +3.2 pp NO shift, diagnostic only. It can never add a Kalshi leg, because player NO ceilings are barred. It could only inform a Dabble "less" choice after its own forward pass.

**Forward test design**

- **Forward window:** the shadow feed runs on every NBA slate from the date Blaine unseals Dec 27+ outcomes for research. Until then rows are written and sealed, not scored. Scoring runs to the end of February 2027.
- **Holdout:** the last 3 weeks of the window are an untouched holdout, scored once.
- **Sunset:** end of February 2027 if R1 has fewer than 60 flagged legs.
- **Metric 1, priced residual:** hit − Kalshi mid on flagged legs, game-clustered.
  - R1 is promoted only if the forward residual is ≤ −4 pp with t ≤ −3.0.
  - R2 needs ≥ +4 pp with t ≥ 3.0.
- **Metric 2, Brier:** mid → mid ± fitted shift on flagged legs, t ≥ 3.0, and positive in at least 2 of 3 monthly blocks.
- **Identity check:** `vac_live` (from injury snapshots) must agree with `vac_box` (realised) on ≥ 90% of team-games. Otherwise the live definition is the failure, not the market.
- **Counting:** count every variant in the multiple-testing ledger. That includes the threshold (4 vs 6 expected rebounds), the big-only version and the 90c vs 85c cut. This brief already used about 154 looks.
- **After promotion:** R1 may only remove legs and must route to a different player. Neither rule may raise a p, relax `*PROT`, or lower a rung.
- **Kill rule:** close `nba_reb_vacancy_overadjust` if, after 60 flagged legs, the R1 residual is ≥ 0 or the R2 residual is ≤ +1 pp.

---

## 9. Impact by pipeline

| Pipeline | Impact |
|---|---|
| Protected star floors (`*PROT` YES) | No relaxation. Keep the 96c+ `*PROT` YES floor (CLA-324: 48/48; 90–96c −6.5 pp). New shadow gate: teammate floors in VAC4 games at 90c+ ran −3.9 pp vs +3.4 pp elsewhere. Do not reach for a teammate's rebounds floor because the starting big sat; if the safer rung is capped, switch players |
| Right-tail breakouts | Rebound breakouts (high-rung YES) on the player absorbing a big's minutes are the one place the box gain is real (remaining C +2.0 rebounds). The market's blanket shade means it is likely priced or over-priced for everyone else. No breakout boost |
| Extreme tail-total / spread boosters | Nothing new. Total steam is null on rebound legs, and team rebound share was null on tail totals (CLA-139). The `BLOWOUT_RISK` tag mirrors the spread booster: when we hold a big-spread booster, do not stack the favourite's star rebounds floor on the same ticket |
| Dabble 16-leg | Shadow lean: in VAC4 games, teammates' rebounds "less" picks ran +6.4 pp on Kalshi prices. Dabble lines are untested here (no readable Dabble line moves after Nov 14). Slips stay exactly 16 legs; this could only change which 16 |
| Combo multiplier efficiency | VAC4 YES legs are priced about 2c richer than other YES legs (83.4 vs 81.4 mid) and hit less (80.6 vs 82.2). Dropping them buys multiplier at lower cost. Stakes are unchanged (for example, a $2.50 ticket stays $2.50) |
| Pre-bet audit | Add `vac_exp_reb`, `vac_outs`, `news_settle_min`, `total_move`, `spread_now` and the staleness fields to the immutable pre-bet snapshot. A ticket with `NEWS_UNSETTLED` on any rebounds leg should fail the audit (HOLD) |
| Post-mortem | Label each missed rebounds leg with `vac`, `BLOWOUT_RISK`, the halftime `d1` and the share terciles. CLA-418 found the share split explains no misses; the vacancy and halftime labels are what the next post-mortem should test |

---

## 10. Red team (Maya)

1. **Selection of the vacancy cell.** VAC4 was one of several vacancy definitions I could have chosen; I used one fixed threshold (4.0) and one big definition, set before looking at legs. The cell is the strongest of about 154 looks (z 2.9), and the walk-forward t is 2.17. Without a forward pass, this is a lead.
2. **No untouched holdout.** The CLA-229 holdout (Dec 22–23) cannot be scored because no box rows exist for those dates to build vacancy from. Only 8 VAC4 legs fall outside `in139`.
3. **Who placed these legs.** `legs229` mixes placed and tracked legs. Bot-selected NO legs carry a +0.8 pp baseline selection edge, which is small next to +6.4, but the VAC4 subset may have been selected differently, for example by a model that also saw the absence.
4. **Quote timing is unknown.** I see the mid at the time the leg was recorded, not before and after the news. "Over-adjustment" is inferred from the 3c cheaper NO mids, not observed as a line move. The tracker news table (§3.1) has only 2 big-out events and shows no over-adjustment for non-bigs (−1.6 ± 1.9 oriented to YES, consistent in sign but small).
5. **Realised-absence leakage.** `vac_box` knows who actually sat. A late scratch biases toward YES out-hitting, the opposite of the finding. A trade looks like an absence (rare).
6. **Clustered teams.** BOS Dec 13 (3 absences) carries 15 legs. No game contributes more than about 1/6 of the summed residual, and 29 games cluster the SE.
7. **The share split was retested and failed again.** It must not be resurrected through the vacancy story: the low-contested tercile was strongest, against the hypothesis.
8. **Halftime result is not tradable.** It conditions on 20+ realised minutes, has no price to beat, and the interaction is z 1.5.

---

## 11. Limitations and what was not done

- True NBA tracking contested rebounds (NBA Stats `leaguedashptstats`, `PtMeasureType=Rebounding`) are still not on disk. Every share number is the CLA-139 play-by-play twin.
- The Odds API parquet (zstd) and `player_rebounds` history are unreadable here. Prop steam on rebounds lines was **not** measured; only game-line steam was.
- The DraftKings open/close comes from ESPN summaries, which have no intraday timestamps, so steam timing relative to leg quotes is unknown.
- Python was unavailable. All statistics are inline `jq` (README), cross-checked on group counts. The prototype was not executed.
- No outcome dated Dec 27, 2026 or later was opened, and no SQLite database was touched.
- No exploration slot was used in this brief.

## 12. Files

- `CLA-603_scripts/rx_reb.jsonl`, `inj603.jsonl` (3,959), `vac603.jsonl` (658)
- `CLA-603_scripts/reb_share_live_gate.py` (prototype, not executed), `README.md` (programs and golden values)
- Reused inputs: `CLA-229_scripts/stage_b_asof.jsonl`, `legs229.jsonl`; `CLA-113_scripts/games_nba.jsonl`; `CLA-114_scripts/rx.jsonl`; `CLA-033_scripts/pq_2026_27.jsonl`

## Appendix: cell-statistics helper (jq, as used in P2–P7)

```
def st: (length) as $n | (map(.r)|add/$n) as $m | (group_by(.g) | map(map(.r - $m)|add)) as $c
  | {n:$n, gm:(map(.g)|unique|length), p:(map(.p)|add/$n*1000|round/10), y:(map(.y)|add/$n*1000|round/10),
     res:($m*1000|round/10), se:((($c|map(.*.)|add)|sqrt)/$n*1000|round/10)};
```
