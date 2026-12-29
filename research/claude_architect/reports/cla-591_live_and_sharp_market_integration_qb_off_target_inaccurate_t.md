# CLA-591: Live and sharp-market integration for QB off-target / inaccurate throw %

**Worker:** Claude Architect, worker 8 · **Written:** 2026-12-28 PT · **Catalog item:** NFL-01 (`research/discovery/niche_micro_stats_catalog.md:39`) · **Status:** research, spec and shadow prototype only. No bets, RFQs, production edits, daemon changes or commits. No SQLite file was opened.

This is the sixth brief on NFL-01. Earlier ones: CLA-127 (walk-forward null), CLA-217 (shadow prototype), CLA-312 (leg rules, same-QB dependence), CLA-406 (post-mortem), CLA-498 (cross-sport transfer). None of them could measure the **sharp-market** side, because the Odds API parquet could not be read in this runner. This brief found a **jq-readable** copy of the Odds API historical NFL featured odds (`data/odds_api_historical/nfl_open_afl14/*.json`: weekly open snapshots and per-kickoff close snapshots from 10 books including Pinnacle, Sept 2020 to Feb 2024). I used it to ask:

1. Does the sharp market move on QB accuracy between the open and the close?
2. Does a move predict QB and receiver floor legs beyond the model?
3. Does pricing off a stale (open) line rather than the close cost calibration?
4. Can steam detect the QB-change news that actually matters, and how stale are the sharp lines at the moment we would check them?

The answers feed a concrete gate spec (§4), a prototype (`CLA-591_scripts/qb_offtarget_live_gate.py`, **not executed**), a shadow schema (§6) and promotion criteria (§7).

Tags: **[M]** measured here by a jq program in `CLA-591_scripts/README.md`; **[P]** from a prior report; **[J]** my judgement.

---

## 1. Bottom line

1. **The sharp market does not trade QB accuracy between the open and the close [M].** The mean open-to-close move in the team implied total (ITT) is +0.01 ± 0.05 points behind an "accurate" expected starter and −0.13 ± 0.05 behind an "inaccurate" one (difference −0.14, z ≈ −1.9). For the worst-tenth starters it is −0.14 ± 0.09, and for no-history starters −0.08 ± 0.10. Whatever accuracy information exists is already in the Tuesday open. So there is no "accuracy steam" to chase or wait for.
2. **What moves NFL lines is a starter change [M].** When the listed starter differs from the expected starter (the previous game's primary passer; 211 of 1,674 team-games, 12.6%), the ITT moves −0.39 ± 0.11 against −0.05 ± 0.02 otherwise. It drops 1.5 points or more 18.0% of the time, against 5.5%. A drop of **2.5 points or more** (32 team-games, 1.9%) was a starter change **22 times out of 32 (69%)**. A drop of 1.5 or more was a starter change 38 of 118 times (32%). Most starter changes are already priced by the open: only 54 of 211 (26%) moved down by a point or more after it.
3. **Line moves do not predict floor legs beyond the model [M].** Receiver floors at 85%+ (1,919 legs, 2022–2023, model priced at the close) sit at hit − p = 0.0 ± 1.9 pp after an ITT drop of 1 point or more, +1.0 ± 0.9 when flat and 0.0 ± 1.8 after a rise. QB passing-yard floors (638 legs; this model ignores the line) sit at −0.3 ± 2.8, +0.9 ± 1.2 and +0.5 ± 2.9. The accuracy × move cells are all inside 2 SE.
4. **A stale (open) line costs nothing measurable at NFL move sizes [M].** Re-pricing floors with an ITT term walk-forward, the open-line version and the close-line version have the same Brier to within 0.0004 in all four fold × family runs. Both versions are worse than the unadjusted model (QB floors: 0.0901 against 0.0888 trained on 2022; 0.0475–0.0479 against 0.0453 trained on 2023). The typical move (SD 1.0–1.1 points of ITT) is too small to matter for a 90% floor. The exception is the starter-change case in point 2, which is a news event, not a price drift.
5. **Sharp lines are fresh at the close; staleness is a feed problem, not a market one [M].** At the close snapshot (median 9 minutes before kickoff) Pinnacle's `market_last_update` was a median 9–10 minutes old, with p90 10–15 minutes; only 2 of 1,674 were older than 20 minutes. A Pinnacle line older than 20 minutes in the last three hours before kickoff therefore means our capture or the book's listing is broken. In that case, treat the leg as UNVERIFIED, not as a priced leg.
6. **Starter change is the one place where QB context changes leg outcomes, and it helps receivers [M].** Receiver floors behind a changed starter hit **93.1%** against model 89.0% (+4.1 ± 1.8 pp, 189 legs, 118 team-games), against +0.3 ± 0.8 otherwise. This is the same direction as CLA-127's post hoc "no-history starter" finding [P], so it is not an independent replication. It is a **shadow lead only**. It also contradicts the instinct to veto receivers after QB injury news.
7. **The in-game gate stays a hard BLOCK [P].** CLA-406 measured NFL legs placed after kickoff at 67.8% hit against an average ask of 78.9% (−11.1 pp, 87 legs). `LIVE_LEG_STATUS.md` lists NFL in-game as UNMODELED. The live tape carries NFL down and distance but no passer accuracy, so no live off-target signal can be built from files on disk.

**Recommendations (none promotable today; research-only hold in force):**

| Rule | Status | Why |
|---|---|---|
| No accuracy-based probability shift, veto or boost on any NFL leg, pre-game or live | **Do not build** | Sixth null on NFL-01; the market does not move on it either |
| **BLOCK** QB-dependent YES legs when the ITT has dropped ≥ 2.5 since the open and the starter is not confirmed on the inactive list | Shadow → candidate | 69% precision as a QB-change detector; very low volume (1.9% of team-games) |
| **FLAG** at a drop of ≥ 1.5 with an unconfirmed starter | Shadow | 32% precision |
| **BLOCK** for 20 minutes after a fresh QB injury stamp, then re-quote; no probability shift | Shadow, consistent with CLA-114 [P] | Kalshi reprices 10–20 minutes after the ESPN stamp; re-quote rather than adjust |
| **UNVERIFIED** if our sharp snapshot is older than 30 minutes, Pinnacle is older than 20 minutes inside T−3h, or fewer than 4 books quote the game | Spec | Close data show fresh lines are the norm |
| **BLOCK** all in-game NFL legs | Existing (UNMODELED) | −11.1 pp vs ask [P] |
| *PROT ≥ 96c on QB passing YES; ≤ 2 QB-linked YES legs per passer per ticket | Existing / lint [P] | CLA-406 |
| Receiver floor *boost* after a confirmed starter change | Shadow lead only | +4.1 ± 1.8; needs forward t ≥ 3 |

---

## 2. Data, scope and leakage controls

| Item | Value |
|---|---|
| Sharp lines | `data/odds_api_historical/nfl_open_afl14/open_*.json` (103 Tuesday 15:00Z snapshots) and `close_*.json` (518 per-slot snapshots), 139,236 home-spread / Over-total rows, 10 books: betmgm, betonlineag, betrivers, bovada, draftkings, fanduel, lowvig, mybookieag, **pinnacle**, williamhill_us [M] |
| Event table | 1,451 events; "open" = latest open snapshot 2–8 days before kickoff; "close" = latest close snapshot ≤ 30 minutes before kickoff (median 9 minutes) [M] |
| Line used | Median across books ("consensus"); Pinnacle kept separately (`mvp`); 1,553 of 1,674 team-games have both Pinnacle snapshots |
| Validation | Closing ITT matches the nflverse closing ITT to a mean absolute 0.18 / 0.16 / 0.12 points in 2021 / 2022 / 2023 [M] |
| QB context | CLA-217 `tgp.jsonl`: expected starter (previous game's primary passer), strictly-prior last-8 CPOE-based inaccuracy window and bucket, worst-tenth flag, no-history flag [P]. `ok` = expected = listed starter, from CLA-312 `ctx.json` [P] |
| Team-games joined | **1,674** with `ok` known (2021: 554, 2022: 558, 2023: 562) |
| Legs | QB passing-yard floors from CLA-312 `ql.jsonl` (638 in 2022–2023, line-agnostic ratio model) and receiver floors at the tightest rung ≥ 0.85 from CLA-312 `fl_all.jsonl` (1,919 after one leg per player; CLA-081 M2 model, which uses the closing spread and total) [P] |
| Sports | NFL only. NFL-01 has no direct analogue elsewhere; CLA-498 closed the cross-sport transfer [P]. NCAAF passer accuracy is the only reliable one (split-half r 0.43), but there are no NCAAF Odds API open/close files in this folder |
| Holdout | Odds snapshots end 2024-02-11. One stray open file dated 2026-12-22 has no close and drops out. No game on or after 2026-12-27 is read |
| Leakage | Accuracy windows are strictly prior. Leg models are walk-forward [P]. The close line is a pre-kickoff number (median 9 minutes before). Using it as a feature is legitimate only for legs placed at or after the close; §3.3 measures the cost of using the open instead |

**Definitions**
- *ITT* = total/2 − s·spread/2, with the Odds API home spread (negative for a home favourite), s = +1 for home and −1 for away.
- *Move* `mv` = ITT(close) − ITT(open). `tlmv` = total(close) − total(open).
- *Accuracy bucket* (`bk`): `accurate` / `mid` / `inaccurate` / `uncut` / `nohist` from CLA-217. "Inaccurate" in §3 = `bk = inaccurate` or worst-tenth.
- *Starter change*: `ok = 0`, i.e. the listed starter is not the previous game's primary passer.

---

## 3. Results

### 3.1 What moves the line between the open and the close [M]

| Group | Team-games | Mean ITT move | SE | Drop ≥ 1.5 | Rise ≥ 1.5 |
|---|---:|---:|---:|---:|---:|
| All | 1,674 | −0.094 | 0.025 | 7.0% | 5.7% |
| Accurate starter | 284 | +0.013 | 0.054 | 3.9% | 4.2% |
| Mid | 351 | −0.095 | 0.053 | 7.1% | 6.6% |
| Inaccurate | 401 | −0.126 | 0.048 | 6.7% | 6.2% |
| Uncut (small window) | 515 | −0.131 | 0.051 | 8.3% | 5.6% |
| No history | 123 | −0.075 | 0.101 | 9.8% | 5.7% |
| Worst tenth | 142 | −0.138 | 0.088 | 7.0% | 9.2% |
| **Starter change (`ok = 0`)** | **211** | **−0.392** | **0.107** | **18.0%** | 7.6% |
| Same starter | 1,463 | −0.051 | 0.024 | 5.5% | 5.5% |
| Starter change, Pinnacle only | 180 | −0.365 | 0.121 | 18.9% | 8.9% |
| Starter change, game total move | 211 | −0.511 | 0.117 | 25.1% (total) | 10.0% |

Reading [J]: accuracy buckets differ by at most 0.14 points, about 0.6% of a typical 22-point ITT. Starter changes move the total as well as the side, which fits an offence-quality repricing. Pinnacle and consensus agree, so this is not a soft-book artefact.

### 3.2 Do moves predict floor legs beyond the model? [M]

Hit − p, with standard errors clustered by team-game.

| Panel | Cell | Legs | Team-games | Hit | Model p | Hit − p (pp) | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| QB yds floor | ITT drop ≥ 1 | 95 | 95 | 91.6% | 91.9% | −0.3 | 2.8 |
| QB yds floor | flat | 462 | 462 | 92.9% | 92.0% | +0.9 | 1.2 |
| QB yds floor | ITT rise ≥ 1 | 81 | 81 | 92.6% | 92.1% | +0.5 | 2.9 |
| QB yds floor | drop ≥ 1.5 | 30 | 30 | 86.7% | 91.7% | −5.0 | ≈ 6 |
| Receiver floor | ITT drop ≥ 1 | 291 | 168 | 89.0% | 89.0% | 0.0 | 1.9 |
| Receiver floor | flat | 1,341 | 727 | 89.9% | 89.0% | +1.0 | 0.9 |
| Receiver floor | ITT rise ≥ 1 | 287 | 140 | 88.9% | 88.9% | 0.0 | 1.8 |
| Receiver floor | drop ≥ 1.5 | 97 | 56 | 84.5% | 88.8% | −4.3 | ≈ 4 |
| Receiver floor | total drop ≥ 1.5 | 308 | 180 | 89.0% | 88.9% | +0.1 | — |
| Receiver floor | **starter change** | 189 | 118 | **93.1%** | 89.0% | **+4.1** | 1.8 |
| Receiver floor | same starter | 1,730 | 917 | 89.2% | 88.9% | +0.3 | 0.8 |
| Receiver, inaccurate QB | drop ≥ 1 / flat / rise ≥ 1 | 108 / 427 / 101 | 70 / 259 / 50 | 88.9 / 86.4 / 85.1% | 88.8–88.9% | 0.0 / −2.4 / −3.6 | 3.1 / 1.7 / 3.1 |
| Receiver, accurate QB | drop ≥ 1 / flat / rise ≥ 1 | 66 / 422 / 92 | 34 / 202 / 41 | 90.9 / 92.2 / 88.0% | 88.9–89.1% | +1.8 / +3.0 / −0.8 | 3.4 / 1.4 / 3.4 |

Overall calibration of the two panels [M]: QB floors 92.6% hit against 92.0% (Brier 0.0680; 88–92% bin 91.0 vs 91.1; 92–95% bin 94.7 vs 93.0). Receiver floors 89.6% against 88.9% (Brier 0.0918; under 88%: 86.6 vs 86.9; 88–92%: 91.4 vs 90.3; 92–95%: 95.6 vs 92.5).

Reading [J]:
- No move cell clears 2 SE. The "drop ≥ 1.5" cells point the expected way (−4 to −5 pp) but have 30 and 97 legs. They overlap heavily with starter changes, and for receivers the starter-change effect is positive. So I do not read them as a steam veto.
- The accurate/inaccurate receiver contrast in the flat cell (+3.0 against −2.4) is the same pattern CLA-312 found and rejected: negative in all seasons but mostly 2022, with no cell at |z| 1.96 across 24 cells [P]. It is not new evidence.
- The walk-forward recalibration over 18 accuracy × move × starter cells (train 2022, test 2023) gave receiver Brier 0.08668 → 0.08667 and QB Brier 0.08875 → 0.08922 [M]. That is zero lift for receivers and harm for QB floors.

### 3.3 Cost of a stale line: open vs close [M]

Offset logistic `logit(q) = logit(p) + b0 + b1·(ITT − 22)/4`, fitted on one season and scored on the other.

| Panel | Train → test | Line | b1 per 4 ITT pts (SE) | Test Brier, model | Test Brier, fitted |
|---|---|---|---:|---:|---:|
| QB floor | 2022 → 2023 | close | 0.335 (0.330) | 0.08875 | 0.09011 |
| QB floor | 2022 → 2023 | open | 0.419 (0.328) | 0.08875 | 0.09011 |
| QB floor | 2023 → 2022 | close | 0.807 (0.242) | 0.04528 | 0.04794 |
| QB floor | 2023 → 2022 | open | 0.760 (0.247) | 0.04528 | 0.04753 |
| Receiver | 2022 → 2023 | close | 0.222 (0.119) | 0.08668 | 0.08691 |
| Receiver | 2022 → 2023 | open | 0.190 (0.121) | 0.08668 | 0.08680 |
| Receiver | 2023 → 2022 | close | 0.107 (0.122) | 0.09702 | 0.09703 |
| Receiver | 2023 → 2022 | open | 0.122 (0.125) | 0.09702 | 0.09707 |

Also [M]: QB floors (line-agnostic model) hit 97.0% against 92.1% when the close ITT is 24.5 or more (235 legs), 90.2% against 92.0% for 20.5–24.5 (266), and 89.8% against 91.8% under 20.5 (137).

Reading [J]: the QB yardage model under-uses the game line. That is a known result (CLA-406: the line carries the off-target forecast) [P], and production already anchors on `min(model, mid)` (CLA-184) [P]. A learned intercept does not carry across seasons (b0 +0.52 one way, −0.25 the other), so a fitted correction loses walk-forward. The stale-line question has a clean answer: **open and close give the same Brier**. For a pregame NFL floor, a few hours of line drift is not a hit-rate risk. The risk is a QB identity change that the leg was priced without.

### 3.4 Steam as a QB-change detector, and staleness baselines [M]

| Signal (ITT move open → close) | Team-games | Starter changes | Precision | Share of all starter changes |
|---|---:|---:|---:|---:|
| Drop ≥ 2.5 | 32 | 22 | **69%** | 10% (22/211) |
| Drop ≥ 1.5 | 118 | 38 | 32% | 18% |
| \|move\| ≥ 1 | 503 | 85 | 17% | 40% |
| Drop ≥ 1 | 284 | 54 | 19% | 26% |

| Staleness measure (close snapshot) | Value |
|---|---|
| Snapshot age before kickoff | 5 min (383), 9 min (854), 10 min (373); 26 rows at 11–25 min |
| Pinnacle `market_last_update` age | median 9–10 min by season; p90 10–15 min |
| Pinnacle older than 20 / 60 min | 2 / 0 of 1,674 |
| Rescheduled-event trap | 14 team-games carry rows that disagree on `commence_time` (negative "ages" down to −196 min) |

Reading [J]: steam is a **high-specificity, low-recall** alarm. It catches the late QB changes the market had not priced by Tuesday (the open already holds most of them). Its use is to stop a ticket going out on a stale identity assumption, not to move probabilities. The direct signal is the inactive list and injury report; steam is the backstop for when that feed lags. CLA-114 measured our injury archive at a median 21 minutes behind the ESPN stamp (p90 55) [P].

---

## 4. Integration spec: timing, staleness, gate and boost

### 4.1 Timeline for an NFL slate (Pacific Time) [J, from §3 and P sources]

| Time | Action | Data | Gate output |
|---|---|---|---|
| Tue 07:00 (T−4 to −6 days) | Record **open** consensus + Pinnacle spread/total per game (featured odds, `us` + `eu` regions or a `bookmakers` list ≤ 10) | Odds API `/v4/sports/americanfootball_nfl/odds` | `itt_open` stored, immutable |
| Wed–Sat, every 6 h | Refresh featured odds; recompute `itt_move`. Refresh the QB context row (expected starter, last-8 window; accuracy fields informational only) | Odds API featured; nflverse weekly | `steam_flag` ∈ {none, watch, alarm} |
| Game day, from T−3 h, every 15 min | Featured odds + Pinnacle `market_last_update`; ESPN/official injury rows with stamps | Odds API; injury archive | Staleness checks (§4.2) |
| T−90 min | Inactive lists: set `starter_confirmed` | ESPN / team reports | Clears G4 watch/alarm if the expected starter is active |
| Placement (Blaine's request only) | Run gate; write immutable shadow row; pre-bet audit pillar `availability_context` gets G4 outcome; `probability_sharp` gets G2/G3 | All above | PASS / FLAG / UNVERIFIED / BLOCK |
| Kickoff onward | No NFL legs (G1 BLOCK) | `live_state_v1` tape logged for post-mortem only | BLOCK |
| T+1 day | Post-mortem join: realized CPOE of each passer, starter identity, `itt_move`, verdicts | nflverse weekly | §5.6 audit rows |

**Credit budget [J]:** current featured odds cost markets × regions per call (official v4 rule as quoted in `research/FREE_ODDS_SOURCES.md:241`). Three markets × two regions = 6 credits per NFL call covering every game. Even 96 calls per game day plus 4 per weekday is under 1,000 credits per week, which is negligible against the 5M plan. Props use the per-event endpoint; this gate needs none, because prop moves are a different study (CLA-113 found game-line moves do not predict NBA prop legs [P]). These cost figures are derived from the documented rule and were **not verified against live response headers** in this session.

### 4.2 Staleness checks (G2)

| Check | Threshold | Verdict if failed |
|---|---|---|
| Our featured-odds snapshot age | > 30 min | UNVERIFIED |
| Books quoting the game | < 4 | UNVERIFIED |
| Pinnacle `market_last_update` age, inside T−3 h | > 20 min (observed p90 10–15) | FLAG |
| Event kickoff | take the **latest** `commence_time` for the event | — (trap fix) |
| Open snapshot age | must be 48–192 h before kickoff, else `itt_open = null` and G3 is skipped | — |
| Injury archive lag | if the newest QB status row is < 20 min old and the starter is not confirmed | BLOCK, then re-quote |

### 4.3 Gate and boost table (per leg)

| Gate | Applies to | Condition | Verdict | Effect on p |
|---|---|---|---|---|
| G0 standing rules | YES player props | not `*PROT`; QB passing *PROT YES ask < 96c | BLOCK | — |
| G1 in-game | all NFL legs | minutes to kickoff ≤ 0 | BLOCK | — |
| G2 staleness | all NFL legs | §4.2 | UNVERIFIED / FLAG | — |
| G3 steam alarm | QB-dependent YES (QB, own receivers, own TD, own team total, own side) | `itt_move` ≤ −2.5 and starter not confirmed | BLOCK | — |
| G3 steam watch | same | `itt_move` ≤ −1.5 and starter not confirmed | FLAG | — |
| G4 identity | QB passing legs | listed starter ≠ the leg's player | BLOCK (void/DNP risk) | — |
| G4 news | QB-dependent legs | QB injury stamp < 20 min old, unconfirmed | BLOCK → re-quote | none (re-quote, don't shift; CLA-114) |
| G4 inactives | QB-dependent legs | inside T−90 and starter not confirmed | UNVERIFIED | — |
| G5 exposure | QB-linked YES on one ticket | > 2 behind one passer; same-player duplicates | FLAG | — |
| Accuracy bucket | any | any value | **no action**; logged only | none |
| Shadow boost | receiver floors | confirmed starter change and receiver priced off the old starter | log `shadow_p_adj = p + 0.03`, **not used** | shadow only |

`p_used` stays `min(model, mid)` (CLA-184 [P]); this brief adds no probability term.

### 4.4 Pseudocode

```
for leg in candidate_legs (NFL only):
    ctx  = qb_context[leg.team]                # expected/listed starter, accuracy fields (log only)
    now_line, open_line = featured_odds[event] # consensus median + Pinnacle
    verdict = PASS; reasons = []
    G0: standing rules (PROT, 96c on QB YES)
    G1: if now >= kickoff: BLOCK
    G2: staleness thresholds -> UNVERIFIED/FLAG
    if leg depends on own passer:
        mv = ITT(now) - ITT(open)
        if mv <= -2.5 and not ctx.starter_confirmed: BLOCK "steam alarm"
        elif mv <= -1.5 and not ctx.starter_confirmed: FLAG "steam watch"
        if fresh QB injury stamp (<20 min) and not confirmed: BLOCK "re-quote"
        if leg.family == qb_pass and ctx.listed != leg.player: BLOCK
        if minutes_to_kick < 90 and not confirmed: UNVERIFIED
        if passer_yes_count_on_ticket >= 2: FLAG
    p_used = min(model_p, ask_or_mid)
    write immutable shadow row (schema §6)
```

The full prototype is `CLA-591_scripts/qb_offtarget_live_gate.py`. It is **not executed**, because Python is refused in this runner. Its doctests cover the ITT sign convention only; unit tests for every gate must be written and run before any use.

---

## 5. Impact by product

### 5.1 Protected star floors (`*PROT` YES)
- QB passing *PROT YES: keep the 96c floor [P]. G3 and G4 matter most here, because a QB floor on a player who does not start is a void or a loss, not a calibrated miss. At 69% precision, the −2.5 alarm would have touched 32 of 1,674 team-games (1.9%) [M]. Expected cost: the QB-dependent legs of about 2 in every 100 team-games. On a $5 ticket a void typically wastes multiplier rather than stake (CLA-398 [P]), so the block is cheap insurance.
- Receiver *PROT YES floors: no accuracy veto, and no steam veto (§3.2). After a confirmed starter change, do not cut them; the measured direction is positive (+4.1 ± 1.8) [M].

### 5.2 Right-tail breakouts
- There is no measured link between QB accuracy and receiver right tails (CLA-127: 70 receiver-rung tests, none at t ≥ 1.96 [P]). The market does not move on accuracy (§3.1). So no breakout boost. The no-history-starter "receiver compression" CLA-127 noted post hoc [P] points the other way from the +4.1 floor result and stays a log-only field.

### 5.3 Independent extreme tail-total / spread boosters
- A same-game NO-Over booster is negatively tied to same-game passing floors (−0.080 QB, −0.048 receiver) [P, CLA-312]. G5 should FLAG a NO-Over tail-total booster on a ticket that already holds a passing cluster in the same game. Use cross-game boosters instead; the cross-game correlation is +0.003 ± 0.003 [P].
- Steam on the **total** after a starter change (25.1% of changes drop it by 1.5+) [M] is the case where a tail-total NO-Under or NO-Over set off a stale open is most mispriced. Rule: never set a tail-total rung off the open; re-read the current consensus total at placement.

### 5.4 Dabble 16-leg accuracy
- Blaine places Dabble slips himself; each slip is exactly 16 legs. The gate adds one pre-slip check: no NFL QB-dependent leg whose team is in G3 alarm or G4 unconfirmed after the 2:30 PM PT-style report window (the NFL analogue is the T−90 inactive list). With 16 legs, a single voided or wrong-identity leg costs the slip. Per §5.1 the alarm touches about 2% of team-games, so it will seldom bind. When it does, swap to a different player in another game, not a tighter rung on the same player.

### 5.5 Combo multiplier efficiency
- Every BLOCK removes a leg that was priced near its ask. The efficiency cost is the multiplier of the dropped leg. That is why the gate blocks only identity risk (where the leg is mispriced) and not accuracy (where it is not). CLA-406 measured that an accuracy veto would drop 158 winning ticket-legs to save 37 misses and flip 0 tickets [P].

### 5.6 Pre-bet and post-mortem auditing
- Pre-bet (`research/preflight/prebet_audit.py` pillars as read in CLA-217 [P]): G2/G3 → `probability_sharp`; G4 → `availability_context`; G5 → `microstructure_portfolio`; G0 → `standing_rules`. Statuses map 1:1 to PASS/FLAG/BLOCK/UNVERIFIED. **Spec only; no production edit.**
- Post-mortem row per leg: realized passer CPOE (bottom-20% flag ≤ −6.46, per CLA-406 [P]), realized starter, `itt_move`, gate verdict at placement, minutes to kickoff at placement. That attributes each miss to identity, steam, in-game timing or ordinary variance. The accuracy field is kept so the sixth null can be re-checked on forward data without a new extract.

---

## 6. Shadow-output schema

One JSONL row per candidate NFL leg per gate run, appended to `research/claude_architect/reports/CLA-591_scripts/shadow_out/<slate_date>.jsonl` (proposed path; append-only, never rewritten).

| Field | Type | Meaning |
|---|---|---|
| `run_ts_utc` | ISO string | gate run time |
| `leg_id`, `ticker`, `side`, `family` | string | leg identity; `family` ∈ qb_pass, recv, td, team_total, side, game_total, other |
| `player_id`, `team`, `passer_id`, `event_id` | string | joins; `passer_id` = own-team QB for dependent legs |
| `kickoff_utc`, `minutes_to_kick` | ISO, float | from the latest `commence_time` |
| `ask`, `model_p`, `p_used` | float | `p_used = min(model, ask/mid)` |
| `acc_bucket`, `acc_w10`, `acc_nohist`, `inacc_shrunk` | string/int/float | CLA-217 as-of fields, **log only** |
| `expected_starter`, `listed_starter`, `starter_confirmed`, `starter_change` | string/bool | identity |
| `itt_open`, `itt_now`, `itt_move`, `tl_move` | float | consensus lines |
| `sharp_book`, `sharp_age_min`, `snapshot_age_min`, `n_books` | string/float/int | staleness |
| `steam_flag` | enum | none / watch / alarm |
| `injury_event`, `injury_stamp_utc`, `injury_age_min` | string/ISO/float | newest QB status row |
| `in_game`, `tape_age_s`, `tape_mismatch` | bool/float/bool | live tape (logged only; tape stale-score trap per CLA-124 [P]) |
| `verdict`, `reasons` | enum, list | PASS / FLAG / UNVERIFIED / BLOCK and gate codes |
| `shadow_p_adj` | float or null | receiver starter-change shadow boost, never used live |
| `would_change_ticket` | bool or null | filled by the post-placement replay |
| *(post-mortem, T+1)* `y`, `realized_cpoe`, `realized_starter`, `void` | int/float/string/bool | graded fields |

---

## 7. Promotion criteria

Nothing here goes live until Blaine sees it and says yes. The CLAUDE.md research-only hold of Dec 27 applies on top.

| Item | Required before promotion |
|---|---|
| G3 steam alarm (−2.5) | Forward shadow: at least 15 alarm team-games; precision for "starter not the expected one, or the leg voided/missed" ≥ 60%; and the blocked legs' realized hit rate at least 5 pp below their ask, with t ≥ 3.0 on leg-level hit − ask, clustered by team-game. Count every threshold tried in the ledger |
| G4 fresh-news BLOCK | Forward: legs quoted within 20 minutes of a QB stamp show hit − ask ≤ −3 pp at t ≥ 3.0 against legs quoted later in the same games |
| G2 staleness | Operational, not statistical: promote when the shadow shows the UNVERIFIED rate under 5% of NFL legs on normal days (meaning the feed is healthy) |
| Receiver starter-change shadow boost | 2026–27 forward: ≥ 300 legs behind confirmed changes, hit − p ≥ +3 pp at t ≥ 3.0, no season-half sign flip. Paper-test on single contracts first |
| Any accuracy-based rule | **Not eligible.** Six briefs and several hundred looks (CLA-127 alone made 154, CLA-498 about 185), with no surviving cell. Reopen only if a charted inaccuracy source (FTN, PFR bad-throw, true PFF as-of) becomes readable and shows split-half reliability ≥ 0.4 |
| Holdout | Keep the 2023 season as the untouched check for any re-fit of these thresholds; Dec 27, 2026 onward stays sealed |

---

## 8. Red-team (Maya) and limitations

- **Sample.** The sharp-line data cover 2021–2023 only. The leg panels cover 2022–2023. Every cell under 100 legs is inside its noise.
- **The starter-change label is ex post.** `ok` compares the listed starter (known before kickoff from the inactive list) with the previous game's passer. It is available pre-kickoff in practice, but the archive has no timestamp for when it became known. So "steam detects 22 of 32" mixes news known by Wednesday with news known on Sunday. The 69% precision is a property of the **close-minus-open** move, not of a T−3 h live check. A forward shadow is needed to measure the live version.
- **The receiver legs are priced at the close.** The CLA-081 M2 model uses the closing spread and total, so §3.2's receiver result tests whether the move adds information *beyond the close*, and it does not. The QB model is line-agnostic, which is the clean stale-price test; it also shows no move effect.
- **The consensus median mixes soft and sharp books.** Pinnacle-only moves give the same starter-change result (−0.37 ± 0.12) [M].
- **No Kalshi NFL prop asks over time are on disk**, so the Kalshi-lag version (does Kalshi lag Pinnacle on NFL QB news?) is untestable here. CLA-114's 10–20 minute NBA lag [P] is the working assumption.
- **No in-game NFL passer accuracy exists in the tape**, so the "live off-target in the first half" idea is unbuilt. NFL in-game stays BLOCK.
- **Multiple testing.** This brief made about 70 looks: 14 move-group means, 30 leg cells, 2 cell recalibrations, 8 logistic runs, 3 ITT bins, about 8 detection and staleness cuts, and 5 big-move subsets. No result is promotable. The +4.1 receiver starter-change cell is the only one with |z| > 2 (z ≈ 2.3), and it is not independent of CLA-127.

## 9. Exploration note (Sora)

- The Odds API open/close JSON in `nfl_open_afl14` is the first jq-readable sharp-book NFL open-to-close source. CLA-113 had only 35 ESPN NFL opens [P]. It unlocks NFL versions of the steam-to-leg study for side and total tail legs.
- Hypothesis for Maya: the same "steam = identity alarm" pattern should hold for NHL goalies (backup confirmations move totals) and MLB openers. Test it on those sports' open/close files before building another accuracy feature.
- Dead end: an accuracy × steam interaction. The market does not move on accuracy, so there is nothing to interact with.

---

## Files

- `CLA-591_scripts/README.md`: inputs, outputs, programs as run, traps
- `CLA-591_scripts/raw_lines.jsonl`, `ev_lines.jsonl`, `gl.jsonl`, `glx.jsonl`, `legs_mv.jsonl`: reusable extracts
- `CLA-591_scripts/qb_offtarget_live_gate.py`: prototype gate (not executed)
