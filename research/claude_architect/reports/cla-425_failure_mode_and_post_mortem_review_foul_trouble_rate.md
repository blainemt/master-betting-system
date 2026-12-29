# CLA-425: Failure-mode and post-mortem review of the foul-trouble rate

**Worker:** Claude Architect, worker 6
**Written:** 2026-12-27, 21:57–22:25 PT
**Catalog item:** NBA-09 (`research/discovery/niche_micro_stats_catalog.md:63`)

**Status: research only.**
- Nothing here is promoted.
- No bets, RFQs, production edits, daemon restarts, commits or pushes were made.
- No SQLite database was opened, and no result for a game on or after Dec 27 was opened.

**Scripts and extracts** are in `research/claude_architect/reports/CLA-425_scripts/`.
- `README.md` holds every program as it was run.
- `ledger_entry_cla425.json` lists all 73 tested versions.
- `cla425_foul_pm.py` is a port that was **never executed**, because `python3` is refused in this runner. Every executed step is inline `jq`.

**Persona split used in this brief:**
- Devon proposed the flag rules and the tagger.
- Maya's checks appear as "Audit" paragraphs.
- No exploration slot was used.

---

## 0. Bottom line

1. **Foul trouble did not lose a single ticket.** I joined 2,062 of the 2,764 distinct NBA player legs placed on Kalshi tickets from Dec 1 to Dec 25 to the play-by-play foul states built by CLA-236. Picture an oracle that had known, before tip, every leg that would miss *and* have a foul-trouble state: 2+ fouls in Q1, 3+ by half, 4+ through Q3, or 5+. Deleting those legs removes 75 ticket-leg misses on 59 tickets and turns **0 of the 220 lost tickets** into winners. Every one of those tickets also missed on something else. On Dec 26, none of the four foul rules flips any of the 38 tickets either.
2. **Foul trouble is not what makes placed legs miss.** Placed legs whose player had any foul-trouble state missed 12.0% of the time (41 of 341). Legs without one missed 13.9% (239 of 1,721). The foul-state players are the heavy-minute starters, and they hit their floors anyway.
   - YES-floor misses where the player had a foul state and *also* lost minutes: 5 of 153 (3.3%).
   - Add 3 foul-outs that cost no minutes: 8 of 153.
   - Minutes shortfalls with no foul trouble account for 42 of 153.
   - On NO ceilings, foul trouble helps: the 26 NO legs whose player was benched for fouls all hit.
3. **The one in-sample pattern fails forward.** On placed *PROT YES floors, foul-prone players (as-of rate ≥ 0.15) beat the ask by 8.4 pp (SE 3.9). Low-rate players (< 0.08) fell 15.2 pp short (SE 5.9).
   - At the player level, 27 of 29 foul-prone players hit every leg, against 50 of 78 others. Minutes and price band do not explain it.
   - But it rests on what is effectively one slate: Dec 21 holds 248 of the 278 legs, because Dec 22–23 have no box scores on disk.
   - On the Dec 26 forward day the gradient vanished: foul-prone 0.0 pp, low-rate −0.9 pp.
   - A shift fit on Dec 21 made the Dec 26 Brier score *worse*: 0.1050 → 0.1143 on 144 legs.
   - **Rejected.** It is kept only as a log-only watch field.
4. **The production post-mortem mislabels foul trouble.** `research/loss_autopsy/pm_counterfactual.py:46` tags `foul_trouble` whenever the box shows 5+ fouls, on either side, and files the miss under root cause `ref_goalie_pace`.
   - Of 31 missed YES legs with real early foul trouble, it tagged 3.
   - Of the 29 rows it did tag, 22 had no early trouble, and 12 were NO ceilings, where fouls help the leg.
   - The fix (section 6) is post-mortem only. It cannot raise a hit rate, but it stops the loss ledger from pointing research at whistles.
5. **The fixes that would have raised ticket hit rates are not foul fixes.**
   - The only real-ticket flip that a foul rule found (D25A_50) is the same flip the existing *PROT 96c+ gate gives (CLA-394 G1). It died on Bennett Stirtz PTS 5+ *PROT at 80c.
   - Ticket losses here come from leg count and reuse (CLA-410, CLA-417), not from foul trouble.
   - **Recommendation:** keep NBA-09 at explicit neutrality (CLA-331). Adopt the corrected post-mortem tag in shadow. Close the catalog item for selection purposes.

---

## 1. Scope, data and leakage controls

**Sport scope.** Foul trouble is a basketball mechanism, so this review covers:
- **NBA:** placed legs, tracker legs, Dabble and the post-mortem ledger.
- **NCAAB:** prior results only. NCAAB is retired from live tickets, and CLA-331 and CLA-344 already built and tested the twin tables.
- **NHL:** the penalty analogue was covered by CLA-340 (no selector).
- **NFL, NCAAF, MLB:** no foul-trouble mechanism that changes a player's minutes.

No soccer, tennis or UFC data was touched.

| Source | What it gave | Rows used |
|---|---|---|
| `CLA-417_scripts/t_la.jsonl` (from `research/loss_autopsy/legs_all.jsonl`) | every placed ticket-leg, Dec 1–25 | 8,440 ticket-legs, 222 tickets; 2,764 unique NBA player legs |
| `CLA-417_scripts/t_d26.jsonl` (from `data/real_kalshi_combos.jsonl` `leg_grades`) | Dec 26 tickets. Any ticket with a Dec 27+ leg is dropped by **ticker date token** | 1,727 ticket-legs, 38 tickets |
| `CLA-236_scripts/stage_b_asof.jsonl` | realised foul states per player-game, plus strictly-earlier features | 7,578 player-games, Oct 20–Dec 25 |
| `CLA-236_scripts/fwd26_legs.jsonl` + `fwd26_asof.jsonl` | Dec 26 unique legs, with as-of features built from games through Dec 25 | 328 legs, 265 matched |
| `CLA-236_scripts/legs236.jsonl` | tracker legs with features (the passed-winner side) | 13,215 legs; 4,906 after filters |
| `research/loss_autopsy/counterfactuals_all.jsonl` | the production post-mortem's missed legs and tags | 416 unique NBA player-prop misses matched |
| `CLA-055_scripts/legs_graded.jsonl` | graded Dabble NBA legs, Oct 21–Dec 11 | 291 priced, 273 matched |

**Join.** Each placed leg is matched to a player-game in one of two ways:
- by ESPN player id where the ledger carries one (1,754 legs);
- otherwise by a ticker name key: first initial plus surname letters, unique on that slate (308 legs).

I checked the join against the box score. For every leg whose market and rung can be read from the box, I asked whether the box stat clears the rung and compared that with the graded outcome:
- name route: 232 of 232 consistent;
- id route: 1,259 of 1,262 consistent.

**Coverage.** 2,062 of 2,764 unique placed legs (74.6%) matched.
- Dec 22 and 23 have no box on disk (599 legs).
- Dec 25 matched 101 of 162.
- All other slates matched 97–100%.
- Placed *PROT legs with a box exist on **only Dec 21 (248) and Dec 25 (30)**.

**Leakage controls.**
- Features come only from games before the leg's slate, using CLA-236's stage B rule.
- Outcomes are used only to grade.
- The flag cuts are frozen from CLA-236 section 2.3; no cut was tuned here.
- The miss-tag thresholds (minutes < 0.8 × the 10-game mean, and the foul states) come from CLA-236 stage D and the production rule for reduced minutes.
- Dec 26 is a forward day but not a clean holdout, because CLA-236 and CLA-331 already looked at `FT_HI` there.
- Dec 27+ stays sealed.

**Audit (Maya).** Most of this panel is the same 15–17 slate dates that CLA-146, CLA-236 and CLA-331 used. Section 4.1 is therefore a replication with a new outcome: placed legs and tickets instead of tracker legs. What is genuinely new is:
- the ticket-level oracle (section 3);
- the realised-state decomposition of placed misses (section 2);
- the *PROT forward check (section 4.2);
- the production tag audit (section 6).

---

## 2. Failure inventory: what foul trouble did to placed legs

### 2.1 Definitions (realised, from play-by-play; CLA-236 stage A)

| Field | Definition |
|---|---|
| `ev.f` | 2+ personal fouls in Q1, or 3+ by halftime (the catalog's foul-trouble game) |
| `ev.q3` | 4+ personal fouls through Q3 |
| `ev.p5` | 5+ fouls (box) |
| `ev.fo` | fouled out (6) |
| foul state `fs` | `ev.f or ev.q3 or ev.p5` |
| minutes short `ms` | realised minutes < 0.8 × the mean of the last 10 played games (`b10`, as-of) |

### 2.2 Miss rate with and without a realised foul state (unique placed legs, Dec 1–25, matched)

| Class | Legs | Misses | With `ev.f`: legs / missed (rate) | Without `ev.f`: rate | Any `fs`: legs / missed (rate) | Without `fs`: rate | Excess misses from `fs` | 4+ through Q3: legs / missed | Fouled out: legs / missed |
|---|---|---|---|---|---|---|---|---|---|
| *PROT YES | 278 | 51 | 28 / 5 (17.9%) | 18.4% | 46 / 9 (19.6%) | 18.1% | +0.7 | 25 / 7 (28%) | 7 / 2 |
| std YES | 662 | 102 | 65 / 8 (12.3%) | 15.7% | 102 / 13 (12.7%) | 15.9% | −3.2 | 29 / 4 | 6 / 1 |
| std NO | 1,122 | 127 | 124 / 13 (10.5%) | 11.4% | 193 / 19 (9.8%) | 11.6% | −3.4 | 71 / 5 | 12 / 0 |
| All | 2,062 | 280 | 217 / 26 (12.0%) | 13.8% | 341 / 41 (12.0%) | 13.9% | **−6.4** | 125 / 16 | 25 / 3 |

"Excess misses" is the number of misses on foul-state legs minus what the no-foul-state miss rate predicts for that many legs.

Reading:
- In aggregate, foul trouble removes misses rather than adding them. The foul-state players are high-minute starters: the more a player plays, the more fouls he can collect.
- The one positive cell is *PROT YES with 4+ fouls through Q3: 7 of 25 missed against 18% for the class. This is the late-game foul limit, not the early-trouble event the catalog defines. It has 25 legs on two slates.
- **Minutes cost.** For legs whose player had `ev.f`, minutes ran 2.1 below `b10` on *PROT YES (−0.7 without), 0.8 below on std YES (+0.4 without), and level on NO (+0.6 without). These match CLA-146's 1.3–1.8 minutes per event.

### 2.3 Why each placed leg missed: corrected post-mortem tags

The tags are tested in this order, and the first match wins:
1. `FOUL_BENCH` = `fs` and `ms`
2. `FOUL_OUT_NO_SHORT` = fouled out, minutes not short
3. `FOUL_NO_LOSS` = `fs`, minutes not short
4. `MIN_SHORT_NO_FOUL` = `ms` without `fs`
5. `OTHER`

| Class | Misses | FOUL_BENCH | FOUL_OUT_NO_SHORT | FOUL_NO_LOSS | MIN_SHORT_NO_FOUL | OTHER |
|---|---|---|---|---|---|---|
| *PROT YES | 51 (ticket-legs 119) | 2 (5) | 2 (6) | 5 (11) | 17 (44) | 25 (53) |
| std YES | 102 (183) | 3 (6) | 1 (1) | 9 (9) | 25 (49) | 64 (118) |
| std NO | 127 (212) | 0 | 0 | 19 (37) | 5 (9) | 103 (166) |

Hit rates inside the foul tags:

| Class | FOUL_BENCH legs | hit | MIN_SHORT_NO_FOUL legs | hit |
|---|---|---|---|---|
| *PROT YES | 7 | 5 | 51 | 34 |
| std YES | 11 | 8 | 70 | 45 |
| std NO | 26 | **26** | 117 | 112 |

What this means:
- Lost minutes are the real floor killer (CLA-331 found the same: 74 of 81 minutes shortfalls had no foul event). Foul benching is a small slice of it: 5 legs and 11 ticket-legs out of 153 YES misses.
- On NO ceilings, every foul-benched leg hit. Its counterfactual is a **passed-winner** class: had we vetoed foul-prone players on NO ceilings, we would have given up legs that foul trouble actually protects.

### 2.4 Calibration and Brier score of placed legs (ask as the forecast)

| Class | Foul class | n | Hit | Ask | Brier |
|---|---|---|---|---|---|
| *PROT YES | all | 278 | 0.817 | 0.870 | 0.1479 |
| | as-of `FT_HI` | 72 | 0.958 | 0.874 | 0.0487 |
| | as-of `FT_LO` | 97 | 0.722 | 0.874 | 0.2101 |
| | realised `fs` | 46 | 0.804 | 0.873 | 0.1627 |
| std YES | all | 662 | 0.846 | 0.849 | 0.1224 |
| | `FT_HI` | 179 | 0.827 | 0.852 | 0.1294 |
| | `FT_LO` | 227 | 0.872 | 0.848 | 0.1018 |
| std NO | all | 1,122 | 0.887 | 0.878 | 0.0964 |
| | realised `fs` | 193 | 0.902 | 0.879 | 0.0852 |

On *PROT YES the foul-class split goes one way; on standard YES floors it goes the other way. Section 4 shows why neither survives.

---

## 3. Ticket-level two-sided counterfactual

### 3.1 Dec 1–25 drop replay (222 tickets, 2 won)

A rule drops each flagged leg from its ticket. A ticket "flips" when it lost and has no miss left after the drop. "Hits given up" are the passed-winner side of the counterfactual.

| Rule | Tickets touched | Ticket-legs dropped | Hits given up | Misses removed | Flips |
|---|---|---|---|---|---|
| none | – | – | – | – | 0 |
| `FT_HI` on YES (as-of rate ≥ 0.15, 8+ games) | 102 | 428 | 361 | 67 | 0 |
| `PFT17` on YES (fitted p ≥ 0.17) | 71 | 216 | 181 | 35 | 0 |
| `P5_HI` on YES (5+ foul rate ≥ 0.12) | 87 | 337 | 295 | 42 | 1 (Dec 1 T1a, a 2× ticket) |
| `LEASH_SHORT` on YES | 92 | 252 | 201 | 51 | 0 |
| `FT_LO` on *PROT YES | 37 | 253 | 192 | 61 | 1 (D25A_50, 95× → 76×) |
| **Oracle:** drop every miss with `ev.f` | 38 | 44 | 0 | 44 | **0** |
| **Oracle:** drop every miss with any `fs` | 59 | 75 | 0 | 75 | **0** |
| Oracle: drop every leg with `ev.f` | 103 | 301 | 257 | 44 | 0 |

- **Perfect foreknowledge of foul trouble flips no ticket.** Lost tickets averaged about 5.5 misses (1,203 misses over 220 lost tickets, CLA-417). The most that foul-state misses take out of any one ticket is a small share of that.
- **Pre-bet flags are worse than useless at ticket level.** `FT_HI` on YES gives up 5.4 winning ticket-legs for each miss it removes. The flagged legs missed at 15.7% (67 of 428), about what their asks implied. Dropping them only shortens tickets and cuts the multiplier.
- **The two flips are not foul effects.**
  - T1a on Dec 1 was a 6-leg, roughly 2× ticket. Its single miss happened to be a `P5_HI` player.
  - D25A_50 died on one leg, Bennett Stirtz PTS 5+ *PROT at 80c. That leg is also below the 96c *PROT gate (CLA-394 G1; CLA-276, CLA-296), which flips the same ticket without any foul feature.

### 3.2 Dec 26 drop replay (38 tickets, 0 won)

| Rule | Touched | Dropped | Hits given up | Misses removed | Flips | Fewest misses left on a ticket |
|---|---|---|---|---|---|---|
| `FT_HI` YES | 30 | 155 | 149 | 6 | 0 | 1 |
| `PFT17` YES | 22 | 55 | 53 | 2 | 0 | 1 |
| `P5_HI` YES | 32 | 169 | 160 | 9 | 0 | 1 |
| `FT_LO` *PROT YES | 20 | 336 | 293 | 43 | 0 | 1 |

There are no realised Dec 26 foul states on disk (no summaries), so the oracle rows cannot be built for that day.

### 3.3 In dollars

For a $5 ticket, the oracle's ticket-level value is **$0**: it flips nothing, so no ticket P&L changes.

For single legs, CLA-236 sized the channel (flag raises the event rate by about 10 points; event costs a 90c+ YES leg about 2.7 points) at roughly **$0.29 per $100 staked** on a 92c leg. That is far inside the standard error of any test available.

---

## 4. Pre-bet flags: replication and the one *PROT pattern

### 4.1 Frozen CLA-236 flags on placed legs (hit − ask, pp, game-clustered SE)

| Flag | *PROT YES: flagged n / gap (SE) | *PROT YES: rest gap | std YES: flagged n / gap (SE) | std YES: rest gap | std NO: flagged n / gap (SE) | std NO: rest gap |
|---|---|---|---|---|---|---|
| `FT_HI` | 72 / **+8.4** (3.9) | −10.1 (3.8) | 179 / −2.5 (3.0) | +0.6 | 281 / +0.4 (1.8) | +1.1 |
| `FT_LO` | 97 / **−15.2** (5.9) | 0.0 (3.3) | 227 / +2.4 (2.8) | −1.6 | 408 / +1.3 (2.2) | +0.7 |
| `BIG_FT_HI` | 21 / +7.7 (4.3) | −6.4 | 35 / −7.7 (7.4) | +0.2 | 52 / −0.3 (4.7) | +1.0 |
| `PF36_HI` | 63 / +0.2 (6.9) | −6.9 | 155 / +0.4 (2.7) | −0.5 | 277 / −0.4 (1.7) | +1.3 |
| `P5_HI` | 71 / −2.4 (3.3) | −6.3 | 128 / +2.6 (2.8) | −0.9 | 218 / −0.6 (2.2) | +1.3 |
| `LEASH_SHORT` | 48 / −4.0 (5.4) | −5.6 | 93 / −4.5 (3.8) | +0.4 | 153 / +0.2 (2.8) | +1.0 |
| `BENCH_COST_HI` | 3 / – | – | 5 / – | – | 4 / – | – |
| `OPP_DRAW_HI` | 52 / +5.9 (3.9) | −7.9 | 189 / +2.9 (2.1) | −1.5 | 260 / +1.4 (3.2) | +0.8 |
| `WHISTLE_HI` | 39 / −3.7 (5.8) | −5.6 | 201 / +3.8 (2.0) | −2.0 | 240 / +1.4 (3.0) | +0.8 |
| `PFT17` | 38 / **+9.4** (2.6) | −7.6 (3.4) | 86 / −6.7 (5.0) | +0.7 | 137 / −1.1 (2.5) | +1.2 |

On standard legs, nothing reaches |z| 2.5. That is consistent with CLA-146, CLA-236 and CLA-331. On standard YES floors, `PFT17` has the "veto" sign (−6.7, SE 5.0), but the larger tracker panel (section 5) and CLA-236's 804 legs do not support it.

### 4.2 The *PROT YES gradient: where it comes from and why it fails

**By series.** Foul-prone (`hi`) players beat the ask by 4.5–11.8 pp in every series:

| Series | hi gap | lo gap |
|---|---|---|
| REB | +11.8 | −5.2 |
| 3PT | +11.8 | −18.8 |
| PTS | +7.2 | −30.0 |
| AST | +4.5 | −9.3 |

**By protected-ask band.**

| Band | lo | mid | hi |
|---|---|---|---|
| 90–96c | −7.2 (n 40) | −10.0 (40) | +4.1 (25) |
| < 90c | −22.2 (54) | −3.2 (67) | +11.3 (43) |
| 96c+ | 9 legs, all hit | | |

**By minutes bucket (`b10`).** Mean `b10` is the same in both groups (lo 29.4, hi 30.4), so minutes do not explain the gradient.

| `b10` | lo | mid | hi |
|---|---|---|---|
| 26–32 | −6.1 | +3.9 | +12.5 |
| 32+ | −16.2 | −13.3 | +2.6 |
| < 26 | −25.3 | +0.9 | +5.7 |

**By player.** Hi: 29 players, 27 hit every leg. Lo: 23 of 38. Mid: 27 of 40. A two-proportion z for hi against the rest is about 3.0, but this is post hoc.

**By date.** Dec 21: lo −15.4 (85 legs) against rest −1.3. Dec 25: lo −13.6 (12 legs) against rest +12.0 (18 legs).

**Forward (Dec 26, 144 matched *PROT YES legs with 8+ games):**

| Class | n | Hit | Ask | Gap |
|---|---|---|---|---|
| hi | 27 | 0.926 | 0.926 | 0.0 (5.1) |
| mid | 45 | 0.822 | 0.913 | −9.1 (5.6) |
| lo | 72 | 0.889 | 0.898 | −0.9 (3.1) |
| `pft ≥ 0.17` | 9 | 1.000 | 0.938 | +6.2 |

**Chronological test.** I fit the class shifts on Dec 21 (241 legs): hi +8.1, mid −5.4, lo −15.5. I then added them to the ask on later slates:
- Dec 25 (30 legs): Brier 0.0810 → 0.0790.
- **Dec 26 (144 legs): Brier 0.1050 → 0.1143, worse.**

Standard YES floors show no such gradient. If anything they run the other way: in the 32+ minutes bucket, lo +8.0 (SE 3.0) against hi +1.0.

**Audit (Maya).**
- This is a one-slate result: Dec 21 is 87% of the legs, and 12 games are each counted in every group.
- It was found after searching 30 placed cells, plus three CLA-236/331 looks on these slates.
- The protected product carries no foul-related settlement: CLA-331 read the rule text, and fair-price settlement applies only when a player enters in the first half and never after it.
- I can find no mechanism that would make foul-prone players safer floors only when the leg is protected.
- The forward day reverses most of it.

**Verdict: rejected.** `PROT_FT_LO_WATCH` is logged, with no action, so the next unseen slates can settle it (section 8).

---

## 5. Passed winners: tracker legs we did not place

Tracker legs from `legs236.jsonl`, filtered to: pre-tip, ask ≥ 0.85, quote width under 5c, player with 8+ earlier games. 4,906 legs in total, of which 985 were placed. Gaps are hit − ask in pp, with date-clustered SE.

| Side | Passed `FT_LO` | Passed mid | Passed `FT_HI` | Placed `FT_LO` | Placed `FT_HI` |
|---|---|---|---|---|---|
| NO (3,422) | 1,070 / −0.9 (0.9) | 978 / −1.0 (1.1) | 720 / −1.9 (1.6) | 269 / +2.9 (1.7) | 167 / +2.0 (1.6) |
| YES (1,484) | 454 / −0.2 (2.0) | 418 / +1.0 (2.0) | 281 / +1.3 (1.7) | 117 / +5.2 (0.7) | 92 / −1.9 (3.0) |

Within minutes buckets, every passed and placed foul-class gap lies within ±3 pp, except one 47-leg cell (YES, `b10` < 24, `FT_HI` +8.8).

**There is no foul class of passed winners.** A rule built on foul rate would have added legs that hit at their ask, so it adds nothing. This rejects the opposite strategy too: "prefer low-foul players on YES floors" (passed `FT_LO` −0.2).

---

## 6. Post-mortem auditing: the production tag is wrong

The production rule, from `research/loss_autopsy/pm_counterfactual.py:46-47`:

```python
if 'foul_trouble' in tags or (l['sport']=='nba' and (num(l.get('fouls')) or 0)>=5):
    cats['ref_goalie_pace'].append('foul_trouble')
```

The root-cause order at line 92 is `injury > blowout_benching > ref_goalie_pace > projection_error > variance > model_market_disagreement`. Any 5-foul game therefore claims the miss for "ref/goalie/pace" ahead of projection error and variance.

**Audit against play-by-play** (416 unique missed NBA player legs matched; `a7_pipeline_tag_audit.json`):

| | YES misses (261) | NO misses (155) |
|---|---|---|
| Tagged `foul_trouble` | 17 | 12 |
| …with real early trouble (`ev.f`) | 3 | 4 |
| …5+ late only | 14 | 8 |
| Early trouble present but untagged | **28 of 31** | 10 of 14 |
| Early trouble with minutes short | 2 (both untagged) | 0 |
| Root cause given to tagged rows | `ref_goalie_pace` 17 of 17 | `ref_goalie_pace` 12 of 12 |

The tag misses the event it is named for, and it fires on the wrong side. A NO-ceiling bust from a player with 5 fouls was a miss *despite* the fouls. The free-text lessons in `research/loss_autopsy/LESSONS.md` repeat the stock phrase "foul trouble risk" on legs with no foul event at all. Examples: the Dec 25 Jaylen Brown and Ziaire Williams rows, both blowout-minutes misses. That phrase is risk language, not evidence.

**Fix (post-mortem only; schema `cla425.nba09.pm.v1`; spec in section 7.2):**
1. Replace the box ≥ 5 rule with the play-by-play states (`ev.f`, `ev.q3`, `ev.p5`, `ev.fo`), and require minutes short for a causal tag.
2. File `FOUL_BENCH` under a new `minutes_loss` cause, next to `blowout_benching`, not under `ref_goalie_pace`.
3. Add `foul_direction`. A NO-side miss carrying a foul state is `for_leg`, so the fouls never count as its cause.
4. Keep the legacy flag in a separate field (`legacy_foul_trouble`) for one release, so the two can be compared.

This does not raise any hit rate. It keeps the miss ledger from inflating whistle-driven causes. CLA-410 and CLA-417 show that ledger is read to set research priorities.

---

## 7. Implementable output

### 7.1 Feature definitions (as-of, strictly earlier games; frozen from CLA-236)

| Field | Definition |
|---|---|
| `n` | earlier games played this season |
| `b10` | mean minutes of the last 10 played (null under 5 games) |
| `ftr` | `(earlier foul-trouble games + 10 × p0) / (n + 10)`, where `p0 = (prior-season events + 20 × 0.0910) / (prior-season games + 20)` |
| `pft` | `clip(a0 + b × ftr, 0.02, 0.40)`; least squares on earlier slates (Dec 27: `0.0398 + 0.641 × ftr`) |
| `p5r` | `(earlier 5+ foul games + 10 × league 5+ rate) / (n + 10)` |
| `PROT_FT_LO_WATCH` | *PROT YES leg, `n ≥ 8` and `ftr < 0.08` (log only) |
| `LATE_FOUL_LIMIT_WATCH` | YES leg, `n ≥ 8` and `p5r ≥ 0.12` (log only; section 2.2's 4+ through Q3 cell) |

### 7.2 Post-mortem tag (pseudocode; port in `cla425_foul_pm.py`, never executed)

```
fs  = ev.f or ev.q3 or ev.p5
ms  = b10 != null and min < 0.8 * b10
tag = FOUL_BENCH         if fs and ms
      FOUL_OUT_NO_SHORT  elif ev.fo
      FOUL_NO_LOSS       elif fs
      MIN_SHORT_NO_FOUL  elif ms
      OTHER
foul_direction = null if not fs else ("against_leg" if side == "yes" else "for_leg")
root_cause: FOUL_BENCH -> minutes_loss; never ref_goalie_pace; for_leg -> not a cause
```

### 7.3 Shadow schemas

`cla425.nba09.prebet.v1`, one row per candidate NBA player leg, written at pool build:

```json
{"schema":"cla425.nba09.prebet.v1","slate":"YYYY-MM-DD","generated_at":"ISO8601",
 "ticker":"KXNBAREBPROT-...","side":"yes","leg_class":"PYES","ask":0.93,
 "player_id":"...","games_asof":17,"ftr":0.161,"p_ft_tonight":0.143,"p5_rate":0.059,
 "flags":["FT_HI","LATE_FOUL_LIMIT_WATCH"],"prob_adjustment":0.0,
 "consumer":{"parlay_builder":"ignore","dabble_builder":"ignore","prebet_audit":"log_only"}}
```

`cla425.nba09.pm.v1`, one row per settled leg. Fields: `slate, ticker, side, leg_class, ask, hit, tickets_carrying, sole_miss_tickets, matched, pf_by_period, ev, min, min10, foul_direction, pm_tag, legacy_foul_trouble`.

**Ticket lint.** Per ticket, record `yes_ft_hi` and `prot_ft_lo_watch` counts, with `action: "none"`.

**Consumer rules:**
- No consumer may change a probability or drop a leg because of these fields.
- No consumer may relax Protected Picks or *PROT on a YES player prop.
- If a flag is ever promoted, the only permitted action is to **switch to a different player** in the same leg class. A consumer may never move to a tighter rung. If the safer ceiling rung is at its exposure cap, the builder still switches player. A Dabble swap keeps the slip at exactly 16 legs.

### 7.4 Two-sided counterfactual job (runs after settlement, research side)

For each slate:
1. Build `p425`-style unique legs.
2. Tag misses (7.2).
3. Run the drop replay for each watch flag and for the oracles.
4. Log, per rule: flips, hits given up, misses removed.
5. Track, per rule, the cumulative count of flips minus the flips the 96c *PROT gate alone would give. A foul rule earns attention only if that net count is above zero.

---

## 8. Promotion criteria (none met)

A foul-trouble feature may enter a live parlay, Dabble slip or live model only if **all** of the following hold, and only after Blaine has seen the result and said yes:
1. It is pre-registered: definition, cut and side are written before any new slate is opened. The cuts in 7.1 are fixed now.
2. It is tested forward on slates opened only after approval. Dec 27+ stays sealed as the untouched holdout until then.
3. It is tested on single contracts first, with at least 150 forward legs in the target class over at least 8 slate dates.
4. Date-clustered forward t ≥ 3.0 on hit − ask.
5. Brier improvement over the ask of at least 2 SE.
6. At least one net ticket flip in the replay beyond what the 96c *PROT gate gives, with no rise in hits given up per miss removed above the class's ask-implied ratio.
7. Every version is counted in the multiple-testing ledger. This brief adds 73 (`ledger_entry_cla425.json`), on top of CLA-146, CLA-236 and CLA-331.

**Current standing:**
- `PROT_FT_LO_WATCH`: in-sample z ≈ 2.6 on one slate; forward Brier worse. Fails 2–5.
- `LATE_FOUL_LIMIT_WATCH`: 25 legs. Fails 3.
- Everything else: null.

---

## 9. Other sports and products

- **Dabble (16-leg accuracy).** 291 priced NBA Dabble legs (249 of them "less"). Foul-state players helped "less" legs, as expected (−2.0 pp vs mid, against −6.1 without a foul state). As-of flag cells hold 7–16 legs, so no Dabble rule is possible. Slips stay at exactly 16 legs, and no foul field enters Dabble selection.
- **Tail totals, spreads and boosters (NBA).**
  - Game whistle index ≥ +1.5, from any matched player's team and opponent context: 20 of 143 placed NBA game-line legs, with 2 misses. One was a single YES Over total. Too small for a booster rule.
  - CLA-146 and CLA-344 found nothing for NBA tail totals.
  - The NCAAB whistle lead (high expected whistle, NO Over at close + 20, z 2.4, CLA-344) stays shadow-only. NCAAB legs are excluded from live tickets in any case.
- **NCAAB player floors.** CLA-331's twin table found two first-half fouls cost 2.3 minutes, and the event is twice as common as in the NBA. The as-of flag moves a synthetic floor only −1.7 ± 1.2. Not re-run here: NCAAB is retired from live tickets.
- **NHL.** The penalty analogue (CLA-340) has no selector, and same-unit pairs correlate 0.21. That is exposure, not foul trouble.
- **NFL, NCAAF, MLB.** No foul-trouble mechanism changes a player's minutes; out of scope.

---

## 10. What would have raised ticket hit rates (ranked; none is a foul feature)

1. **The *PROT 96c+ gate (CLA-394 G1; already specified).** It flips D25A_50, the only real ticket a foul rule touched.
2. **Fewer legs and less leg reuse per wave (CLA-410, CLA-417).** Lost tickets carried about 5 misses each. No single-mechanism veto flips them; shorter tickets do.
3. **Minutes-shortfall risk, not foul risk, on YES floors.** `MIN_SHORT_NO_FOUL` covers 42 of 153 YES misses, against 5 for `FOUL_BENCH`. Earlier minutes-shock work (CLA-058) found flagged legs still beat their ask, so this is a research pointer, not a rule.
4. **The corrected post-mortem tag (section 6).** No hit-rate effect, but it removes a misleading cause from the loss ledger.

---

## Appendix A: reproduction

Every number above comes from a program in `CLA-425_scripts/README.md`:

| Section | Programs and outputs |
|---|---|
| 1 | E1, V1 |
| 2.2 | A1 |
| 2.3 | A8 (`a8_miss_tags.json`) |
| 2.4 | the Brier pass in README A3/A10 |
| 3 | A4 and A9 (`a4_ticket_replay.jsonl`, `a9_dec26_replay.jsonl`) |
| 4.1 | A3 (`a3_flags_placed.jsonl`) |
| 4.2 | A3b–d, A5, A10 |
| 5 | A6 |
| 6 | A7 |
| 9 | the Dabble and team-line passes |

The line numbers for `pm_counterfactual.py` refer to the file as read at 22:02 PT on Dec 27.
