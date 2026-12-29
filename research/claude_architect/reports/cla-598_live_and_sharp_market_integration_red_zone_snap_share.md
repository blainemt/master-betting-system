# CLA-598: Live and sharp-market integration for red-zone snap share

**Worker:** Claude Architect, worker 5 · **Written:** 2026-12-28 PT · **Catalog item:** NFL-08 red-zone snap share (`research/discovery/niche_micro_stats_catalog.md`) · **Status:** research, spec and shadow prototype only. No bets, RFQs, production edits, daemon changes or commits. No SQLite file was opened. The Dec 27 research-only hold applies.

This is the sixth brief on NFL-08. The earlier five were CLA-134 (red-zone touches, null), CLA-224 (snap-share prototype, null on Brier), CLA-319 (leg rules and the passing-TD floor table), CLA-413 (post-mortem: TD misses were banned leg types) and CLA-505 (cross-sport transfer, null). None of them could test the **sharp-market** side. CLA-591 has since found a jq-readable copy of the Odds API historical NFL open/close lines (10 books including Pinnacle, 2020-09 to 2024-02). This brief joins those lines to the red-zone, snap-share and touchdown extracts and asks four questions:

1. Does a line move (open to close) predict touchdown-family legs beyond a model priced at the close? Does it interact with snap or red-zone role?
2. How much does pricing off a **stale** line cost? This is tested on player anytime-TD legs and on the leg that actually reaches 85%+ in this family, the team/QB **1+ passing-TD floor** (`KXNFLPASSTDSPROT` YES 1+).
3. Injury news: when the lead RB, WR or TE is inactive, how far does the replacement's snap share jump, does the model miss it, and does the market move?
4. Live state: how fresh is the NFL in-game tape's red-zone and possession state?

The answers feed a gate spec (§4), a prototype (`CLA-598_scripts/rz_live_gate.py`, **not executed**), a shadow schema (§6) and promotion criteria (§7).

Tags: **[M]** measured here by a jq program in `CLA-598_scripts/README.md`; **[P]** from a prior report; **[J]** my judgement.

---

## 1. Bottom line

1. **Steam adds nothing to player touchdown legs beyond the close [M].** On 7,700 RB/WR/TE anytime-TD legs (2022–2023, 1,120 team-games), the walk-forward TD model's hit − p is −0.8 ± 1.0 pp after an implied-team-total (ITT) drop of 1 point or more, −0.8 ± 0.5 when flat and +0.9 ± 1.2 after a rise. No snap-tercile × move or position × move cell clears 2 SE (largest: high-snap × rise +4.1 ± 2.2, RB × rise +4.3 ± 2.5).
2. **A stale line barely matters for player TD legs, but it does matter for the passing-TD floor [M].** Re-pricing the TD model at the open ITT instead of the close moves Brier by +0.0002 (0.1637 → 0.1639). For the team passing-TD floor, the band rate taken at the open line has Brier 0.1646, against 0.1630 at the close (+0.0016, same sign in both seasons: +0.0003 and +0.0029). **35% of team-games (395 of 1,120) change ITT band between the open and the close**, and a band is worth 3–6 pp of floor probability. The practical rule: always look the floor up at the placement-time consensus line.
3. **The passing-TD floor runs ahead of the close after an upward move [M]. Shadow lead only.** After the ITT rises 1 point or more, the floor hit 85.5% against a close-band rate of 79.4% (+6.1 ± 2.9 pp, 145 team-games). The direction holds in both seasons (+2.6, +8.7) and with Pinnacle alone (+7.1, 163). In a continuous logistic the move coefficient is positive in both folds (+0.08 and +0.22 per ITT point), **but out-of-sample Brier improves in one fold and gets worse in the other** (−0.0009 and +0.0013). The pass-heavy × rise cell (+12.6 ± 4.1, 48 team-games) is the CLA-319 rushing-tilt tag again. It fails a correction for about 95 looks.
4. **Injury news: a lead skill-player scratch is the event the market prices and the snap model misses [M].** When the previous game's lead RB (snap share ≥ 50%) did not play, the replacement RBs' snap share rose by **+10.2 points** (0.343 → 0.445). The figure is +16.7 for TEs and +5.9 for WRs; non-beneficiaries rose by about 0. The team's ITT moved **−0.38 ± 0.13** open to close, against −0.08 ± 0.03 otherwise (82 team-games, z ≈ −2.4). Beneficiaries' TD legs ran +2.3 ± 2.4 pp over the model (RB +3.9 ± 4.0, 101 legs). That is null, but the stale-feature problem is mechanical: an as-of snap or red-zone share is **wrong by construction** for a promoted backup. So the gate marks the model UNVERIFIED and prices off the mid.
5. **Low-snap YES anytime-TD legs are overpriced by the model; this is pre-game, not live [M].** For players with a last-4 snap share under 0.40, the TD rate was 13.1% against 16.4% predicted (2,031 legs). The miss is negative in all six season × position cells (−1.1 to −5.7 pp). The pooled cell is −3.3 ± 0.8 pp (clustered by 997 team-games, z −4.4), which survives the multiple-testing count. It agrees with CLA-224's positive snap coefficient in all 16 fits [P]. These legs never reach the 85% target, so the practical use is a **veto on YES anytime-TD at sn4 < 0.40**, and a calibration note for the model.
6. **In-game stays a hard BLOCK, and the NFL tape needs its own staleness test [M].** NFL legs placed after kickoff hit 67.8% against an average ask of 78.9% (CLA-406 [P]). The tape (`live_state_v1`, Dec 10–26, 23 NFL games, 4,737 in-play rows) refreshes every 46 s at the median, but **has no `last_play_age_s` for NFL**. Outside halftime, runs with an unchanged `lastPlay.id` last a median 88 s, p90 140 s, and 52 of 747 runs (7.0%) exceed 180 s. `isRedZone` is present on 4,736 of 4,737 rows. `possession` is missing on 15% of rows.
7. **The touchdown family is mostly already handled by standing rules [P].** CLA-413 found 131 of 141 TD-leg misses were non-PROT YES TD or player NO-TD ceilings, both now banned. `KXNFLPASSTDSPROT` YES 1+ at 87–90c sat on 12 of 28 tickets on the Dec 27 slate (CLA-319 pre-bet [P]). The 96c floor on `*PROT` YES blocks those prices. The band table supports 87–90c only at ITT 27+ (band 7: 88.6%) [M].

**Recommendations (none promotable today; research-only hold in force):**

| Rule | Status | Evidence |
|---|---|---|
| Look up the passing-TD floor at the **placement-time** consensus ITT. Re-price any red-zone-family model whose stored ITT is ≥ 1 point from the current line | Spec → candidate (operational) | Open-line Brier +0.0016, 35% band churn [M] |
| **BLOCK** YES anytime-TD when the player's last-4 snap share is < 0.40 | Shadow → candidate | −3.3 pp, 6/6 cells negative, 2,031 legs [M] |
| **UNVERIFIED** (price off the mid only) for any RB/WR/TE leg whose same-position lead teammate is inactive. **BLOCK** the inactive player's own legs | Spec | Snap +10 to +17 points for replacements; model blind [M] |
| **BLOCK** QB-dependent YES (passing-TD floor, own receivers, own TD) when the ITT has dropped ≥ 2.5 and the starter is unconfirmed; FLAG at ≥ 1.5 | Shadow, from CLA-591 [P] | 69% starter-change precision |
| **BLOCK** for 20 minutes after a fresh skill-player or QB injury stamp, then re-quote; no probability shift | Shadow, CLA-114 [P] | Kalshi reprices 10–20 min after ESPN |
| **UNVERIFIED** if the odds snapshot is > 30 min old, there are < 4 books, or the snap feature's last week ≠ the team's previous game; FLAG if Pinnacle is > 20 min old inside T−3 h | Spec | CLA-591 staleness baselines [P]; CLA-224 missing-week trap [P] |
| **BLOCK** all NFL in-game legs; tape logged for post-mortem only | Existing (UNMODELED) | −11.1 pp vs ask [P] |
| Passing-TD floor **boost** after an ITT rise | Shadow lead only | +6.1 ± 2.9; Brier mixed across folds |
| Teammate-out TD **boost** (+3 pp) | Shadow lead only | +2.3 ± 2.4 |
| Any red-zone-share or snap-share × steam interaction | **Do not build** | No cell beyond 2 SE across 18 interaction cells |

---

## 2. Data, scope and leakage controls

| Item | Value |
|---|---|
| Sharp lines | CLA-591 `glx.jsonl`: Odds API consensus (median of up to 10 books) and Pinnacle ITT at the open (latest snapshot 2–8 days before kickoff) and close (latest ≤ 30 min before, median 9 min), 2021–2023 [P] |
| Player TD legs | CLA-134 `tdpred.jsonl`: walk-forward anytime-TD logistic (features: last-8 TDs, carries, targets, yards, **closing** ITT; position dummies), 2022–2023 test seasons. The outcome `y` is a count; hit = `y ≥ 1` [P] |
| Passing-TD floor | CLA-319 `team_passtd_wf.jsonl`: team caught ≥ 1 TD pass (stand-in for the QB 1+ passing-TD market), walk-forward 2-point ITT band rate `p0`, rushing share of last-8 TDs `rsh` [P] |
| Snap share | CLA-224 `sn.jsonl` weekly offensive snap share; `sn4` = strictly-prior mean of the last 4 games (same or previous season) [M, P1] |
| Teammate-out | Previous team game's top-snap player at RB/WR/TE (share ≥ 0.50) has no snap row in this game [M, P1]. Pre-game knowable from the T−90 inactive list; the archive has no news timestamp |
| Joined | 8,908 TD rows (8,770 with moves, 8,889 with `sn4`); 7,700 RB/WR/TE with moves. 1,120 passing-TD team-games with open and close bands |
| Join check | TD-model ITT (nflverse close) vs Odds API close ITT: mean absolute difference 0.14 points [M] |
| Live tape | `research/live_game/capture/2026-12-10…26.jsonl`, NFL rows only |
| Sports | NFL only for measurement. NCAAF has no Kalshi player props, and CLA-505 closed the NBA/NHL zone-share transfer [P]. MLB stays a spec (§5.7) |
| Holdout | Sharp-line rows end 2024-02; tape read stops at the Dec 26 file. No game on or after 2026-12-27 is read |
| Leakage | Every model input is strictly prior, except the close line, which is a pre-kickoff number. The teammate-out flag is a box proxy for the inactive list. The **ex post** snap jump is used only to describe the mechanism, never as a feature |

**Definitions.** ITT = total/2 − s·spread/2 with the Odds API home spread (negative for a home favourite), s = +1 home, −1 away. `mv` = ITT(close) − ITT(open). Move bins: dn `mv ≤ −1`, up `mv ≥ 1`, else flat. Snap terciles: lo `sn4 < 0.40`, mid 0.40–0.70, hi ≥ 0.70. Band = clamp(floor((ITT − 13)/2), 0, 8).

---

## 3. Results

### 3.1 Player anytime-TD legs × line move × snap share [M]

Hit − p, SE clustered by team-game. RB/WR/TE, 2022–2023.

| Cell | Legs | Team-games | Hit | Model p | Hit − p (pp) | SE |
|---|---:|---:|---:|---:|---:|---:|
| ITT drop ≥ 1 | 1,298 | 192 | 21.2% | 22.0% | −0.8 | 1.0 |
| flat | 5,395 | 783 | 22.8% | 23.6% | −0.8 | 0.5 |
| ITT rise ≥ 1 | 1,007 | 145 | 25.9% | 25.0% | +0.9 | 1.2 |
| drop ≥ 1.5 | 496 | 73 | 18.6% | 20.6% | −2.0 | 1.7 |
| rise ≥ 1.5 | 451 | 65 | 25.7% | 24.9% | +0.9 | 1.6 |
| hi snap / dn · flat · up | 440 · 1,890 · 364 | | 28.2 · 29.3 · 34.1% | 26.7 · 28.4 · 30.0% | +1.4 · +0.9 · +4.1 | 2.2 · 1.0 · 2.2 |
| mid snap / dn · flat · up | 482 · 2,126 · 378 | | 21.8 · 23.2 · 25.9% | 22.8 · 23.9 · 25.9% | −1.0 · −0.6 · 0.0 | 1.8 · 0.9 · 2.0 |
| **lo snap** / dn · flat · up | 375 · 1,365 · 261 | | 12.3 · 13.1 · 14.6% | 15.6 · 16.6 · 16.7% | **−3.3 · −3.5 · −2.2** | 1.7 · 0.9 · 2.4 |
| RB / dn · flat · up | 431 · 1,711 · 331 | | 24.8 · 27.2 · 33.5% | 25.8 · 27.8 · 29.3% | −1.0 · −0.6 · +4.3 | 1.8 · 1.1 · 2.5 |
| TE / dn · flat · up | 249 · 1,084 · 192 | | 14.9 · 18.1 · 22.9% | 18.1 · 19.6 · 20.7% | −3.2 · −1.5 · +2.2 | 2.3 · 1.1 · 2.9 |
| WR / dn · flat · up | 618 · 2,600 · 484 | | 21.2 · 21.9 · 21.9% | 21.0 · 22.5 · 23.8% | +0.2 · −0.6 · −1.9 | 1.6 · 0.8 · 1.7 |
| YES pool p ≥ 0.45 / dn · flat · up | 64 · 309 · 80 | | 51.6 · 48.5 · 56.3% | 52.7 · 52.2 · 52.5% | −1.2 · −3.6 · +3.7 | 6.4 · 2.8 · 5.0 |
| Low-p pool p ≤ 0.15 / dn · flat · up | 363 · 1,134 · 187 | | 9.4 · 10.1 · 11.8% | 12.2 · 12.8 · 12.8% | −2.9 · −2.6 · −1.0 | 1.5 · 0.9 · 2.6 |

**Stale-line cost** (TD model re-priced at the open ITT with its own fold coefficient, 0.239 / 0.231 per 5 ITT points): Brier 0.1637 at the close, 0.1639 at the open. By season: 2022 0.16661 vs 0.16659, 2023 0.16086 vs 0.16117.

**Low snap by season × position:** 2022 RB −3.1 (591), TE −1.1 (118), WR −2.0 (296); 2023 RB −3.3 (561), TE −5.7 (124), WR −4.6 (341). Pooled: 2,031 legs on 997 team-games, 13.1% vs 16.4%, −3.3 ± 0.8 pp (z −4.4). Restricted to p ≥ 0.20: 389 legs, 22.4% vs 25.5%.

Reading [J]:
- The move rows are ordered dn < flat < up by about 1.7 pp end to end. That is the size you would expect if the close under-reacts slightly, but none of the rows separates from the others by 2 SE. A model priced at the close needs no steam term for TD legs.
- The snap-level effect is the real result. The TD model uses opportunities (carries, targets), not snaps, so it treats a low-snap player who is used heavily in short-yardage the same as a starter with the same touch counts. This is a model fix and a YES-veto. It is not a live signal, and it does not depend on the move.
- The low-p pool hitting below the model on TDs means the NO side would have won *more* often than modelled. That is irrelevant to placement, because player NO-TD legs are banned ceiling traps [P].

### 3.2 Injury news: lead skill-player out [M]

| Position of the inactive lead | Team-games | ITT move (SE) | Share with drop ≥ 1 | Total move |
|---|---:|---:|---:|---:|
| RB | 82 | **−0.383 (0.127)** | 26.8% | −0.345 |
| WR | 69 | −0.232 (0.158) | 21.7% | −0.304 |
| TE | 61 | −0.078 (0.136) | 18.0% | −0.127 |
| none | 1,466 | −0.075 (0.026) | 16.3% | −0.182 |

| Replacement (same position, lead out) | Legs | `sn4` | Realised snap (ex post) | Jump | Model p | TD hit | Hit − p (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| RB | 103 (101 with move) | 0.343 | 0.445 | **+0.102** | 21.8% | 26.2% | +3.9 (4.0) |
| TE | 38 (35) | 0.474 | 0.641 | **+0.167** | 16.6% | 21.1% | +3.7 (6.9) |
| WR | 115 (117) | 0.583 | 0.642 | +0.059 | 20.0% | 20.9% | +0.6 (3.6) |
| Non-beneficiaries | 7,545 | — | — | −0.005 to +0.004 | 23.6% | 23.0% | −0.7 (0.4) |
| All beneficiaries | 253 | | | | 20.2% | 22.5% | +2.3 (2.4) |

Ex post, replacements whose snap share actually jumped ≥ 20 points (80 legs) scored at 28.8% against 17.4%. That subset is **selected on the outcome-adjacent variable**. It is an upper bound on what a perfect pre-game role forecast could recover, not a rule.

Reading [J]: a lead-RB scratch is a priced event. The line moves about 0.3 points beyond the base drift, which is roughly what the market charges for an RB1 at the ITT level. The leg-level miss is not significant. The case for the gate is mechanical: the as-of features that NFL-08 relies on (snap share, red-zone share, `rz_snap_est`) describe last week's depth chart. When the depth chart changes, the model has no input for the new role, so `min(model, mid)` should fall back to the mid.

### 3.3 Passing-TD floor (team caught ≥ 1 TD pass) × line [M]

1,120 team-games, 2022–2023. `pc` = walk-forward band rate at the Odds API close; `po` = at the open.

| Measure | Value |
|---|---|
| Brier: band at nflverse close / Odds close / **open** | 0.16307 / 0.16300 / **0.16460** |
| Brier by season, close vs open | 2022: 0.17097 vs 0.17127 · 2023: 0.15509 vs 0.15798 |
| Team-games whose band differs open vs close | **395 (35%)** |
| 85%+ pool at the close | 158: hit 90.5% vs 88.2% (+2.3 ± 2.4) |
| 85%+ pool at the open | 161: hit 88.2% vs 88.2% (0.0 ± 2.6) |
| In the pool at the close only / at the open only | 21: hit 95.2% · 24: hit 79.2% (close band 81.9%) |

| Cell (priced at `pc`) | Team-games | Hit | Band p | Hit − p (pp) | SE |
|---|---:|---:|---:|---:|---:|
| ITT drop ≥ 1 | 192 | 71.9% | 72.9% | −1.0 | 3.2 |
| flat | 783 | 78.4% | 76.8% | +1.6 | 1.4 |
| **ITT rise ≥ 1** | 145 | 85.5% | 79.4% | **+6.1** | 2.9 |
| rise ≥ 1, by season | 61 · 84 | 83.6 · 86.9% | 81.0 · 78.2% | +2.6 · +8.7 | |
| drop ≥ 1, by season | 92 · 100 | 77.2 · 67.0% | 73.2 · 72.6% | +4.0 · −5.6 | |
| Pinnacle rise ≥ 1 / drop ≥ 1 | 163 / 193 | 85.9 / 70.5% | 78.8 / 73.8% | +7.1 / −3.3 | |
| 85%+ pool: dn · flat · up | 16 · 110 · 32 | 87.5 · 90.0 · 93.8% | 87.6 · 88.2 · 88.6% | −0.1 · +1.8 · +5.1 | 8.8 · 2.9 · 4.4 |
| Steam alarm (drop ≥ 2.5) | 19 | 79.0% | 67.4% (open band 74.5%) | +11.5 | 9.4 |
| Starter change (`ok = 0`) / same | 142 / 978 | 70.4 / 79.4% | 72.4 / 77.1% | −2.0 / +2.3 | 3.9 / 1.3 |
| Pass-heavy (`rsh` < 0.35) / dn · flat · up | 63 · 283 · 48 | 71.4 · 82.0 · 91.7% | 74.8 · 77.1 · 79.0% | −3.4 · +4.9 · **+12.6** | 5.5 · 2.2 · 4.1 |
| Pass-heavy × up, by season | 20 · 28 | 95.0 · 89.3% | 81.4 · 77.4% | +13.6 · +11.9 | |
| Mixed / dn · flat · up | 77 · 276 · 51 | | | +0.6 · −2.9 · +7.0 | 5.1 · 2.6 · 4.7 |
| Run-heavy (`rsh` ≥ 0.45) / dn · flat · up | 52 · 224 · 46 | | | −0.5 · +2.9 · −1.6 | 6.1 · 2.7 · 6.1 |
| Lead RB / WR / TE out | 50 / 35 / 36 | 78.0 / 71.4 / 77.8% | | +4.0 / −5.5 / +2.4 | 5.8 / 7.8 / 7.2 |

**Cross-season logistic (train one season, score the other):**

| Train → test | `[1, ITT_close]` | `[1, ITT_open]` | `+ mv` | `+ mv + pass tilt` | Band (walk-forward) | `mv` coefficient |
|---|---:|---:|---:|---:|---:|---:|
| 2022 → 2023 | 0.15513 | 0.15776 | 0.15419 | 0.15414 | 0.15509 | +0.080 |
| 2023 → 2022 | 0.17220 | 0.17216 | 0.17350 | 0.17311 | 0.17097 | +0.220 |

Reading [J]:
- **Stale line.** For the passing-TD floor, the stale-line cost is real and in a consistent direction (both band seasons, one of two logistic folds). It also matters at the leg level: a third of teams change band, and the 85%+ pool membership churns by about 45 team-games out of 160. The fix is free: compute the band from the line at placement.
- **Steam.** The upward move effect points the same way in every split, but it does not improve out-of-sample Brier consistently. The plain band, fitted walk-forward on more history, beats every two-season logistic. A team whose total rose after the open scores more often than even its closing number implies. That fits the close being slightly sticky. It is a shadow lead, not a boost.
- **Red-zone tilt.** Pass-heavy scoring teams (`rsh` < 0.35) beat the band in both seasons (+3.6, +5.3) [M], which repeats CLA-319's z 2.3 tag [P]. The rise interaction (+12.6, n 48) is the largest cell in this brief, with z 3.1 against a Bonferroni bar of about 3.3 for about 95 looks. It is not promotable.
- **Identity.** Starter change shows −4.3 pp against same-starter (SE ≈ 4.1). The direction fits CLA-591's identity alarm, but the cell is null on its own.

### 3.4 NFL live tape freshness [M]

| Measure (Dec 10–26 files, NFL `status = in`) | Value |
|---|---|
| Rows / games | 4,737 / 23 |
| `sb_situation.isRedZone` present / true | 4,736 / 1,161 (24.5%) |
| `sb_situation.possession` present | 4,028 (85%) |
| `last_play_age_s` present on NFL rows | **0** |
| Gap between consecutive captures | median 46 s, p90 47 s, p99 168 s; 104 of 4,714 gaps > 120 s |
| Runs with unchanged `lastPlay.id`, halftime excluded | 747 runs; median 88 s, p90 140 s; **52 (7.0%) > 180 s** |

Reading [J]: the tape is fresh enough to log red-zone state for post-mortems, but not to trade on. A 140-second p90 between plays is normal NFL pacing (huddle, clock, breaks). The > 180 s runs are reviews, injuries and TV breaks, and that is exactly when Kalshi in-game books jump. With in-game NFL measured at −11.1 pp against ask [P], and no readable in-game NFL prop quotes on disk [P], the in-game red-zone branch stays a logged field only.

---

## 4. Integration spec: timing, staleness, gate and boost

### 4.1 Timeline for an NFL Sunday slate (Pacific Time) [J]

| Time | Action | Data | Output |
|---|---|---|---|
| Tue 07:00 | Record the open consensus and Pinnacle spread/total; store `itt_open` immutably | Odds API featured odds (`h2h,spreads,totals`, regions `us,eu`) | `itt_open` |
| Tue–Wed | Rebuild NFL-08 as-of rows: `sn4`, red-zone shares, `rz_snap_est`, `rsh8`. Assert `sn_lastw` = each team's previous game week | nflverse snaps, ESPN summaries | G2 snap freshness |
| Wed–Fri, every 6 h | Featured odds refresh; injury report practice status for every lead RB/WR/TE and QB | Odds API; injury archive | `steam_flag`, `lead_questionable` |
| Fri ≈ 13:30 | Final injury designations. A lead skill player tagged Out sets `lead_out` now; Doubtful or Questionable sets `lead_q` | Injury archive | G5 early |
| Sun from T−3 h, every 15 min | Featured odds + Pinnacle `market_last_update`; per-event props `player_anytime_td`, `player_pass_tds` for TD-family candidates | Odds API (5M plan) | G2, G3, G4 |
| T−90 min | Inactive lists: confirm the QB starter and lead skill players; set `starter_confirmed` and `lead_out` | ESPN / team reports | G4, G5 final |
| Placement (Blaine's request only) | Run the gate; write an immutable shadow row; look up the passing-TD floor band at **now**; `p_used = min(model, band, mid)` | All of the above | PASS / FLAG / UNVERIFIED / BLOCK |
| Kickoff onward | No NFL legs. Tape red-zone state and possession logged for post-mortem | `live_state_v1` | BLOCK |
| T+1 day | Post-mortem join: realised snap share, red-zone touches, TD outcome, gate verdict, minutes to kickoff at placement | nflverse, ESPN | §5.6 rows |

**Early placement and the T−90 list.** Blaine prefers early pregame tickets. The conflict is resolved per leg, not per ticket. A TD-family or QB-dependent leg may go out early only if none of the player, his same-position lead and his QB carries a Questionable or worse designation. Otherwise wait for the inactive list or switch to a different player.

**Credit budget [J, not verified against live headers].** Under the official v4 rule quoted in `research/FREE_ODDS_SOURCES.md:241`, featured odds cost markets × regions per call (3 × 2 = 6 credits per call for all games). Per-event props cost markets × regions per event (2 × 2 = 4). A 14-game Sunday at 12 refreshes inside T−3 h is about 12 × (6 + 14 × 4) ≈ 750 credits, which is negligible against 5,000,000 a month. The market keys `player_anytime_td` and `player_pass_tds` are the documented NFL names. They were not tested with an authenticated call in this session.

### 4.2 Staleness checks (G2)

| Check | Threshold | Verdict |
|---|---|---|
| Featured-odds snapshot age | > 30 min | UNVERIFIED |
| Books quoting the game | < 4 | UNVERIFIED |
| Pinnacle `market_last_update`, inside T−3 h | > 20 min | FLAG |
| Kickoff | use the latest `commence_time` for the event (CLA-591 trap) | — |
| Snap / red-zone feature | `sn_lastw` ≠ the team's previous game week (CLA-224: week 15 missing for 15 of 16 games) | UNVERIFIED |
| Model's stored ITT vs current consensus | ≥ 1.0 point apart | UNVERIFIED (re-price before use) |
| Injury row for the player, his lead teammate or his QB | < 20 min old and unconfirmed | BLOCK, then re-quote |
| In-game tape (logging only) | `lastPlay.id` unchanged > 180 s outside halftime, or a capture gap > 120 s | `LOG_TAPE_STALE` |

### 4.3 Gate and boost table (per leg)

| Gate | Applies to | Condition | Verdict | Effect on p |
|---|---|---|---|---|
| G0 standing rules | YES player props | not `*PROT` | BLOCK | — |
| G0 | player NO-TD | any (player NO ceiling) | BLOCK | — |
| G0 | `KXNFLPASSTDSPROT` YES | ask < 96c | BLOCK | — |
| G1 in-game | all NFL legs | at or after kickoff | BLOCK | — |
| G2 staleness | all NFL legs | §4.2 | UNVERIFIED / FLAG | — |
| G3 current line | passing-TD floor | always | — | `band_p = rate[band(ITT_now)]` |
| G3 re-price | any model using ITT | model ITT ≠ now by ≥ 1 | UNVERIFIED | model dropped, mid only |
| G4 steam alarm | QB-dependent YES | `itt_move` ≤ −2.5, starter unconfirmed | BLOCK | — |
| G4 steam watch | same | `itt_move` ≤ −1.5, starter unconfirmed | FLAG | — |
| G4 fresh news | player, lead teammate or QB | injury stamp < 20 min, unconfirmed | BLOCK → re-quote | none |
| G5 player out | the inactive player's own legs | `lead_out` = this player | BLOCK | — |
| G5 teammate out | same-position teammates' TD / yardage legs | lead out | UNVERIFIED | model dropped, mid only; `shadow_p_adj = p + 0.03` logged, **not used** |
| G6 low snap | YES anytime-TD | `sn4` < 0.40 | BLOCK | — |
| G7 dependence | passing-TD floor + same-game NO-Over tail booster | same event | FLAG (residual correlation −0.17, CLA-319 [P]) | — |
| G7 duplicate | two passing-TD floors on one team, or the same `*PROT` TD leg on more than one ticket in a wave beyond the exposure cap | — | BLOCK / switch player | — |
| Shadow | passing-TD floor after ITT rise ≥ 1 | — | log `shadow_p_adj = band_p + 0.04`, **not used** | shadow only |
| Log only | red-zone share, `rz_snap_est`, tilt, move × snap tercile | any | no action | none |

`p_used = min(model_p, band_p, mid)` (CLA-184 anchor [P]), with the model dropped whenever G3 or G5 marks it stale. This brief adds **no positive probability term**.

### 4.4 Pseudocode

```
for leg in nfl_candidates:
    g, t = game_state[leg.event], team_state[leg.team]
    v = PASS
    G0: PROT on YES props; no player NO-TD; PASSTDSPROT YES needs ask >= 0.96
    G1: if now >= g.kickoff: BLOCK (log tape red-zone/possession, stale-play run)
    G2: odds snapshot > 30 min | books < 4 -> UNVERIFIED
        inside T-3h and Pinnacle age > 20 min -> FLAG
        leg.sn_lastw != t.prev_week -> UNVERIFIED
    itt_now = consensus ITT now; mv = itt_now - itt_open
    G3: if leg.family == passtd_floor: band_p = RATE[band(itt_now)]
        if |itt_now - leg.model_itt| >= 1: model stale -> UNVERIFIED
    G4: if qb-dependent and not t.starter_confirmed:
            mv <= -2.5 -> BLOCK ; mv <= -1.5 -> FLAG
        fresh injury stamp (< 20 min) on player / lead / QB -> BLOCK, re-quote later
    G5: if t.lead_out[leg.pos] == leg.player -> BLOCK
        elif t.lead_out[leg.pos] -> UNVERIFIED, model stale
    G6: td_yes and sn4 < 0.40 -> BLOCK
    G7: same-game NO-Over with a passing-TD floor -> FLAG; duplicate passing-TD floor -> BLOCK
    p_used = min(model (unless stale), band_p, mid)
    append immutable shadow row (schema section 6)
```

The prototype is `CLA-598_scripts/rz_live_gate.py`. It is **not executed**. Its band table is the exact pre-2026 lookup read by jq: 0.610, 0.657, 0.668, 0.730, 0.792, 0.821, 0.865, 0.886, 0.922 for bands 0–8 [M]. Tests must be written and run before any use.

---

## 5. Impact by product

### 5.1 Protected star floors (`*PROT` YES)
- **Passing-TD 1+ `*PROT` YES.** This is the only touchdown-family leg that reaches 85%+, and only at ITT 25+ at the **current** line (bands 6–8: 86.5 / 88.6 / 92.2%). The existing 96c floor on `*PROT` YES means a leg must be quoted at 96c+ to pass G0. The band table supports 96c nowhere (the top band is 92.2%). So under current rules the leg should rarely if ever be placed. CLA-413's 3/9 on these legs at 85–90c asks against ITT 22–24 [P] is the cost of ignoring this. Research consequence: do not try to rescue this leg with steam. If Blaine ever lowers the floor for this market, require `band_p(ITT_now) ≥ ask + 2c` and no G4/G5 flag.
- **Receiving or rushing yardage `*PROT` YES floors** for a replacement after a lead scratch: UNVERIFIED (mid only), not blocked. CLA-591 measured receiver floors +4.1 ± 1.8 after a QB change [P], and this brief measured a +10 to +17 snap-point jump for replacements [M]. Neither supports a veto.

### 5.2 Right-tail breakouts
- The breakout mechanism this topic can supply is the **promoted backup**: snap share up 10–17 points with an as-of model that does not see it. The leg-level effect is +2.3 ± 2.4 on TDs, which is null. The ex post upper bound (+11.4 on players whose snaps really jumped) shows the value is in forecasting the role, not in steam. Log `shadow_p_adj` and a role-forecast field. Never take a tighter ceiling rung on the same player when the safer rung is capped; switch players.

### 5.3 Independent extreme tail-total / spread boosters
- A lead-RB scratch moves the game total −0.35 open to close [M]. A NO-Over tail booster set off the open is the stale-line case. Always re-read the current consensus total at placement (G2/G3).
- Do not pair a passing-TD floor with a same-game NO-Over tail booster (−0.17 residual correlation [P]); use cross-game boosters.

### 5.4 Dabble 16-leg accuracy
- Slips are exactly 16 legs and Blaine places them himself. Touchdown-family legs are poor Dabble material: the best YES anytime-TD legs hit about 50–56% (§3.1). Passing-TD 1+ is usable only at ITT 29+ at the current line (92.2%) and with a confirmed starter after the inactive list.
- Pre-slip checks from this gate: no leg on a player whose lead teammate or QB is Questionable or worse before T−90; no leg priced off a line ≥ 1 point stale. Swap to a different player in another game, not a tighter rung.

### 5.5 Combo multiplier efficiency
- Every BLOCK removes a leg priced near its ask. This gate blocks only where the leg is **mispriced by construction**: identity change, stale line, low-snap TD YES, or a banned type. It never blocks on red-zone share, which has six nulls behind it. G6 removes legs at 13–22% true probability that no 85%+ ticket should hold anyway. Its multiplier cost on real tickets is about zero.

### 5.6 Pre-bet and post-mortem auditing
- Pre-bet pillar mapping (spec only; no production edit): G2/G3 → `probability_sharp`; G4/G5 → `availability_context`; G6 → `probability_model`; G7 → `microstructure_portfolio`; G0 → `standing_rules`.
- Post-mortem row per leg: realised snap share and red-zone touches, `sn4`, lead-out status at placement, `itt_open`, `itt_at_placement`, `itt_close`, band at each, gate verdict, minutes to kickoff. This attributes each TD-family miss to one cause: identity (G4/G5), stale line (G3), role misread (snap jump), banned type (G0) or variance. It also lets the passing-TD rise lead and the teammate-out lead be re-tested forward without a new extract.

### 5.7 Other core sports (spec only) [J]
The gate skeleton transfers without new measurement. Each sport has its own identity event: NHL goalie confirmation (morning skate, about 10:30 AM PT, then 2:30 PM PT report), NBA starting lineups (T−30 min), MLB lineup cards (T−3 to −4 h). The zone-share features themselves stay closed there (NBA rim share and NHL PP share null, CLA-505 [P]). NCAAF has no Kalshi player props.

---

## 6. Shadow-output schema (`cla598.rz_live.v1`)

One JSONL row per candidate NFL leg per gate run. Proposed path: `research/claude_architect/reports/CLA-598_scripts/shadow_out/<slate_date>.jsonl`, append-only.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `run_ts_utc` | string, ISO | `cla598.rz_live.v1`; gate run time |
| `ticker`, `side`, `family` | string | `family` ∈ td_yes, td_no, passtd_floor, recv_floor, rush_floor, team_total, game_total_tail, other |
| `event_id`, `team`, `player_key`, `pos` | string | joins; `player_key` = Kalshi player code (team + initial + surname, CLA-413 rule [P]) |
| `minutes_to_kick` | float | from the latest `commence_time` |
| `ask`, `mid`, `model_p`, `band_p`, `p_used`, `edge_vs_ask` | float | `p_used = min(model (unless stale), band_p, mid)` |
| `shadow_p_adj` | float or null | teammate-out or rising-line shadow boost; **never used** |
| `sn4`, `sn_lastw`, `rz_share8`, `rz_snap_est`, `rsh8` | float / int | NFL-08 as-of fields, **log only** |
| `itt_open`, `itt_now`, `itt_move`, `model_itt` | float | consensus lines |
| `snapshot_age_min`, `pinnacle_age_min`, `n_books` | float / int | staleness |
| `starter_confirmed`, `lead_out`, `lead_q`, `injury_age_min` | bool / object / float | identity and news |
| `in_game`, `tape_unchanged_play_s`, `tape_is_red_zone`, `tape_possession` | bool / float / bool / string | live tape, logged only |
| `verdict`, `reasons` | enum, list | PASS / FLAG / UNVERIFIED / BLOCK and gate codes |
| `would_change_ticket` | bool or null | filled by a post-placement replay |
| *(T+1)* `y`, `realised_snap`, `rz_touches`, `itt_close`, `void` | int / float / int / float / bool | grading fields |

---

## 7. Promotion criteria

Nothing goes live until Blaine sees it and says yes. Every threshold tried goes in the multiple-testing ledger. 2023 stays the untouched check for any re-fit, and Dec 27, 2026 onward stays sealed.

| Item | Required before promotion |
|---|---|
| G3 current-line band lookup | Operational. Promote when a forward shadow shows band-at-placement Brier ≤ band-at-open Brier on ≥ 150 team-games, and the pre-bet replay shows no ticket changed for a reason other than band churn |
| G6 low-snap TD YES veto | Forward: ≥ 300 legs with sn4 < 0.40 at hit − **mid** ≤ −3 pp, t ≥ 3.0 clustered by team-game, and no season-half sign flip. It must beat the **mid**, not the model, because production anchors on `min(model, mid)` |
| G5 teammate-out UNVERIFIED | Operational (it only drops the model). Track the realised snap jump; keep it if the forward jump for replacements is ≥ +5 points on ≥ 50 team-games |
| G4 steam alarm / fresh news | As CLA-591 §7 [P]: ≥ 15 alarm team-games, ≥ 60% precision, blocked legs ≥ 5 pp under ask, t ≥ 3.0 |
| Passing-TD rise boost | 2026–27 forward: ≥ 300 team-games with an ITT rise ≥ 1, hit − band ≥ +3 pp at t ≥ 3.0, and an out-of-sample Brier gain in **both** season halves. Paper-test on single contracts first |
| Teammate-out TD boost | ≥ 400 replacement legs, hit − mid ≥ +3 pp at t ≥ 3.0 |
| Any red-zone-share or snap × steam rule | **Not eligible.** Six briefs, no surviving cell. Reopen only if exact red-zone snap counts (participation data) become readable and beat `sn4` alone walk-forward |

---

## 8. Red-team (Maya) and limitations

- **Sample.** The sharp-line join covers 2022–2023 only (1,120 team-games, 7,700 RB/WR/TE legs). Every cell under about 150 legs is inside its noise.
- **Proxy outcome.** The passing-TD floor uses "team caught a TD pass", not the QB's Kalshi settlement. They differ on trick plays and backup-QB snaps. CLA-319 found the stand-in calibrated [P]; a wildcat-heavy team would break it.
- **The TD model is priced at the close.** The move test asks whether the move adds information beyond the close. The stale-line test re-prices with the model's own ITT coefficient, which assumes the coefficient is right. The coefficient is the same across folds (0.231–0.250) [M].
- **Teammate-out is a box proxy.** "No snap row" includes in-week injuries known Friday and late scratches known at T−90. The archive cannot separate them, so the line-move figure mixes both. Trades and releases can also look like an "out"; they are rare in the regular season.
- **The low-snap result is about the model, not the market.** No Kalshi `KXNFLTD` asks exist before 2026 on disk [P]. It is not known whether the mid already discounts low-snap players. Hence the forward criterion is set against the mid.
- **Multiple testing.** About 95 looks: about 40 TD cells, 7 snap-jump cells, 4 line-move groups, about 32 passing-TD cells, 8 logistic runs and 4 tape measures. Bonferroni at α = 0.05 needs |z| ≈ 3.3. Only the low-snap cell clears it (z −4.4). The next largest, pass-heavy × rise (z 3.1, n 48), does not.
- **Tape.** 23 NFL games over 17 days. `isRedZone` at 24.5% of in-play rows looks high for a field-position flag; it may stay true across breaks and kicks. Verify it against play-by-play before using it in any post-mortem.
- **No production check.** No production file was read or edited for this brief. The pillar names in §5.6 are taken from CLA-217/CLA-591 [P] and may have changed since.

## 9. Exploration note (Sora)

- Hypothesis for Maya: "the close is sticky upward" for team-scoring floors. If a +1 ITT rise predicts the passing-TD floor beyond the close, it should also predict team-total YES floors and the NO side of Under tail rungs. CLA-591's `ev_lines.jsonl` and the CLA-086 tail-total extracts can test that without new data.
- Hypothesis: a role forecast for promoted backups (prior-season snap share as the lead's replacement, depth-chart rank, practice reps) might recover part of the +11 pp ex post bound. It needs a dated depth-chart source, which is not on disk.
- Dead end: red-zone share × steam. The market's NFL moves are about identity and totals, not red-zone roles, and the TD model at the close leaves nothing for the move to explain.

---

## Files

- `CLA-598_scripts/README.md`: inputs, outputs, programs as run, traps
- `CLA-598_scripts/snasof.jsonl`, `td_mv.jsonl`, `ptd_mv.jsonl`: reusable extracts (2020–2023; no 2026-12-27+ rows)
- `CLA-598_scripts/out_a1_td_moves.json`, `out_a2_passtd_moves.json`: result dumps
- `CLA-598_scripts/rz_live_gate.py`: prototype gate (not executed)
